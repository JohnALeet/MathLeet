// Turns a page of cards into a PDF, without a window: cardpress OUT.pdf < PAGE.html
// The page has to give two functions: sheets() lays the cards out and returns {w, h, pages, ...} in points, and turn(n) shows page n alone.
// Each page is drawn by WebKit at exactly w × h points, so text and math stay vectors, and no print dialog or driver changes the size.
// What sheets() returned is printed as JSON. Nothing is loaded from the internet.
import AppKit
import PDFKit
import WebKit

func fail(_ text: String) -> Never { FileHandle.standardError.write(Data((text + "\n").utf8)); exit(1) }

@MainActor final class Press: NSObject, WKNavigationDelegate {
    let web: WKWebView, out: URL
    init(_ html: String, _ out: URL) {
        let setup = WKWebViewConfiguration()
        setup.websiteDataStore = .nonPersistent()
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 612, height: 792), configuration: setup)
        web.appearance = NSAppearance(named: .aqua)   // paper is white, whatever the Mac looks like
        self.out = out
        super.init()
        web.navigationDelegate = self
        web.loadHTMLString(html, baseURL: nil)
    }
    func webView(_: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy { action.request.url?.scheme == "about" ? .allow : .cancel }
    func webView(_: WKWebView, didFailProvisionalNavigation _: WKNavigation!, withError error: Error) { fail(error.localizedDescription) }
    func webView(_: WKWebView, didFinish _: WKNavigation!) { Task { do { try await press() } catch { fail("\(error)") } } }

    func press() async throws {
        guard let plan = try await web.callAsyncJavaScript("return await sheets()", contentWorld: .page) as? [String: Any],
              let w = plan["w"] as? Double, let h = plan["h"] as? Double, let pages = plan["pages"] as? Int, pages > 0 else { fail("The page laid out no cards") }
        web.setFrameSize(NSSize(width: w, height: h))
        let book = PDFDocument()
        for n in 0..<pages {
            _ = try await web.callAsyncJavaScript("await turn(n)", arguments: ["n": n], contentWorld: .page)
            let setup = WKPDFConfiguration()
            setup.rect = CGRect(x: 0, y: 0, width: w, height: h)
            guard let page = PDFDocument(data: try await web.pdf(configuration: setup))?.page(at: 0) else { fail("Page \(n + 1) could not be drawn") }
            book.insert(page, at: n)
        }
        book.documentAttributes = [PDFDocumentAttribute.titleAttribute: "MathLeet cards", PDFDocumentAttribute.creatorAttribute: "MathLeet"]
        guard book.write(to: out) else { fail("The file could not be written") }
        FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: plan))
        exit(0)
    }
}

guard CommandLine.arguments.count == 2 else { fail("cardpress OUT.pdf < PAGE.html") }
let html = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)   // no window, no icon in the Dock
let press = MainActor.assumeIsolated { Press(html, URL(fileURLWithPath: CommandLine.arguments[1])) }
DispatchQueue.main.asyncAfter(deadline: .now() + 90) { fail("It took too long") }
app.run()
