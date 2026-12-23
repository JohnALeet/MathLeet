// The Facet window: shows Math_Reps pages from this Mac, and nothing from the internet.
//   Facet URL                          open a page (http://127.0.0.1:… or a file)
//   Facet --shot URL OUT.png W [JS]    save a picture of the whole page, W points wide, after running JS (for the tests and for checking a page)
import AppKit
import WebKit

func local(_ url: URL) -> Bool { url.isFileURL || (url.scheme == "http" && ["127.0.0.1", "localhost"].contains(url.host ?? "")) || url.scheme == "about" }

final class Window: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler, NSWindowDelegate {
    var window: NSWindow!, web: WKWebView!
    let first: URL, shot: (file: String, width: CGFloat, js: String)?
    init(_ first: URL, shot: (String, CGFloat, String)?) { (self.first, self.shot) = (first, shot.map { (file: $0.0, width: $0.1, js: $0.2) }) }

    func applicationDidFinishLaunching(_: Notification) {
        let setup = WKWebViewConfiguration()
        setup.mediaTypesRequiringUserActionForPlayback = []   // Ava may start by herself
        setup.websiteDataStore = .nonPersistent()
        setup.userContentController.add(self, name: "front")
        let screen = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let size = shot.map { NSSize(width: $0.width, height: 900) } ?? NSSize(width: min(1320, screen.width * 0.9), height: screen.height * 0.94)
        web = WKWebView(frame: NSRect(origin: .zero, size: size), configuration: setup)
        if let look = ProcessInfo.processInfo.environment["FACET_LOOK"] { web.appearance = NSAppearance(named: look == "light" ? .aqua : .darkAqua) }   // pictures in either look
        web.navigationDelegate = self; web.uiDelegate = self
        window = NSWindow(contentRect: web.frame, styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "Facet"
        window.contentView = web
        window.minSize = NSSize(width: 420, height: 400)
        window.delegate = self
        if shot == nil {
            window.center(); window.setFrameAutosaveName("Facet")
            menu(); front()
        }
        go(first)
    }

    func go(_ url: URL) { if url.isFileURL { web.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()) } else { web.load(URLRequest(url: url)) } }
    func front() { window.makeKeyAndOrderFront(nil); window.orderFrontRegardless(); NSApp.activate(ignoringOtherApps: true) }

    func menu() {
        let bar = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String)]) {
            let top = NSMenuItem(), m = NSMenu(title: title)
            for (name, action, key) in items { m.addItem(withTitle: name, action: action, keyEquivalent: key) }
            top.submenu = m; bar.addItem(top)
        }
        add("Facet", [("Hide Facet", #selector(NSApplication.hide(_:)), "h"), ("Quit Facet", #selector(NSApplication.terminate(_:)), "q")])
        add("Edit", [("Copy", #selector(NSText.copy(_:)), "c"), ("Paste", #selector(NSText.paste(_:)), "v"), ("Select All", #selector(NSText.selectAll(_:)), "a")])
        add("View", [("Back", #selector(WKWebView.goBack(_:)), "["), ("Forward", #selector(WKWebView.goForward(_:)), "]"), ("Reload", #selector(WKWebView.reload(_:)), "r"), ("Larger", #selector(larger), "+"), ("Smaller", #selector(smaller), "-")])
        add("Window", [("Close", #selector(NSWindow.performClose(_:)), "w"), ("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m")])
        NSApp.mainMenu = bar
    }
    @objc func larger() { web.pageZoom = min(2.5, web.pageZoom + 0.1) }
    @objc func smaller() { web.pageZoom = max(0.6, web.pageZoom - 0.1) }

    // A page asks to come to the front when something new is ready in it.
    func userContentController(_: WKUserContentController, didReceive _: WKScriptMessage) { if shot == nil { front() } }
    func webView(_: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler(action.request.url.map(local) == true ? .allow : .cancel)
    }
    func webView(_: WKWebView, createWebViewWith _: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures _: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url, local(url) { go(url) }   // links that want a new window stay in this one
        return nil
    }
    func applicationShouldTerminateAfterLastWindowClosed(_: NSApplication) -> Bool { true }

    func webView(_: WKWebView, didFail _: WKNavigation!, withError error: Error) { failed(error) }
    func webView(_: WKWebView, didFailProvisionalNavigation _: WKNavigation!, withError error: Error) { failed(error) }
    func failed(_ error: Error) { if shot != nil { FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8)); exit(1) } }
    func webView(_: WKWebView, didFinish _: WKNavigation!) {
        guard let shot else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
            self.web.evaluateJavaScript(shot.js.isEmpty ? "''" : shot.js) { value, error in
                if let error { print("error: \((error as NSError).userInfo["WKJavaScriptExceptionMessage"] ?? error)") } else if let value, "\(value)" != "" { print(value) }
                self.web.evaluateJavaScript("document.documentElement.scrollHeight") { height, _ in
                    self.web.setFrameSize(NSSize(width: shot.width, height: min(9000, max(500, height as? CGFloat ?? 900))))
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) {
                        self.web.takeSnapshot(with: nil) { image, _ in
                            guard let tiff = image?.tiffRepresentation, let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]) else { exit(1) }
                            try? png.write(to: URL(fileURLWithPath: shot.file)); exit(0)
                        }
                    }
                }
            }
        }
    }
}

var args = Array(CommandLine.arguments.dropFirst()), shot: (String, CGFloat, String)?
if args.first == "--shot", args.count >= 4 { shot = (args[2], CGFloat(Double(args[3]) ?? 1200), args.count > 4 ? args[4] : ""); args = [args[1]] }
guard let text = args.first, let url = URL(string: text), local(url) else { FileHandle.standardError.write(Data("Facet opens pages on this Mac only\n".utf8)); exit(2) }
let app = NSApplication.shared, delegate = Window(url, shot: shot)
app.setActivationPolicy(shot == nil ? .regular : .prohibited)
app.delegate = delegate
app.run()
