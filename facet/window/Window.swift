// One window that shows MathLeet pages from this Mac, and nothing from the internet. Used by Facet and by the MathLeet app.
import AppKit
import WebKit

func local(_ url: URL) -> Bool { url.isFileURL || (url.scheme == "http" && ["127.0.0.1", "localhost"].contains(url.host ?? "")) || url.scheme == "about" }

final class Window: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKDownloadDelegate, WKUIDelegate, WKScriptMessageHandler, NSWindowDelegate {
    var window: NSWindow!, web: WKWebView!
    let first: URL, shot: (file: String, width: CGFloat, js: String)?
    var saved: URL?   // the last file that was downloaded
    var name = "Facet", started: ((Window) -> Void)?
    init(_ first: URL, shot: (String, CGFloat, String)?) { (self.first, self.shot) = (first, shot.map { (file: $0.0, width: $0.1, js: $0.2) }) }

    func applicationDidFinishLaunching(_: Notification) {
        let setup = WKWebViewConfiguration()
        setup.mediaTypesRequiringUserActionForPlayback = []   // Ava may start by herself
        setup.websiteDataStore = started == nil ? .nonPersistent() : .default()   // the app keeps answers that couldn't be saved yet
        setup.userContentController.add(self, name: "front")
        let screen = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let size = shot.map { NSSize(width: $0.width, height: 900) } ?? NSSize(width: min(1320, screen.width * 0.9), height: screen.height * 0.94)
        web = WKWebView(frame: NSRect(origin: .zero, size: size), configuration: setup)
        if let look = ProcessInfo.processInfo.environment["FACET_LOOK"] { web.appearance = NSAppearance(named: look == "light" ? .aqua : .darkAqua) }   // pictures in either look
        web.navigationDelegate = self; web.uiDelegate = self
        window = NSWindow(contentRect: web.frame, styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = name
        window.contentView = web
        window.minSize = NSSize(width: 420, height: 400)
        window.delegate = self
        if shot == nil {
            window.center(); window.setFrameAutosaveName(name)
            menu(); front()
        }
        if let started { web.underPageBackgroundColor = .black; started(self) } else { go(first) }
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
        add(name, [("Hide \(name)", #selector(NSApplication.hide(_:)), "h"), ("Quit \(name)", #selector(NSApplication.terminate(_:)), "q")])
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
    // A file the page offers, such as cards to print, goes to Downloads, and Finder shows it.
    func webView(_: WKWebView, decidePolicyFor answer: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let head = (answer.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? ""
        decisionHandler(head.hasPrefix("attachment") ? .download : .allow)
    }
    func webView(_: WKWebView, navigationResponse _: WKNavigationResponse, didBecome download: WKDownload) { download.delegate = self }
    func webView(_: WKWebView, navigationAction _: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }
    func download(_: WKDownload, decideDestinationUsing _: URLResponse, suggestedFilename name: String, completionHandler: @escaping (URL?) -> Void) {
        let files = FileManager.default, given = ProcessInfo.processInfo.environment["FACET_DOWNLOADS"].map { URL(fileURLWithPath: $0) }   // for the tests
        guard let folder = given ?? files.urls(for: .downloadsDirectory, in: .userDomainMask).first else { return completionHandler(nil) }
        let plain = URL(fileURLWithPath: name).lastPathComponent as NSString
        var to = folder.appendingPathComponent(plain as String), n = 2
        while files.fileExists(atPath: to.path) { to = folder.appendingPathComponent("\(plain.deletingPathExtension) \(n).\(plain.pathExtension)"); n += 1 }   // never over another file
        saved = to
        completionHandler(to)
    }
    func downloadDidFinish(_: WKDownload) { if shot == nil, let saved { NSWorkspace.shared.activateFileViewerSelecting([saved]) } }
    func webView(_: WKWebView, createWebViewWith _: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures _: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url, local(url) { go(url) }   // links that want a new window stay in this one
        return nil
    }
    func applicationShouldTerminateAfterLastWindowClosed(_: NSApplication) -> Bool { true }

    func webView(_: WKWebView, didFail _: WKNavigation!, withError error: Error) { failed(error) }
    func webView(_: WKWebView, didFailProvisionalNavigation _: WKNavigation!, withError error: Error) { failed(error) }
    // 102: the page turned into a file to save, which isn't a failure. Leaving here would cut the download off.
    func failed(_ error: Error) { if shot != nil, (error as NSError).code != 102 { FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8)); exit(1) } }
    func webView(_: WKWebView, didFinish _: WKNavigation!) {
        guard let shot else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
            self.web.evaluateJavaScript(shot.js.isEmpty ? "''" : shot.js) { value, error in
                if let error { print("error: \((error as NSError).userInfo["WKJavaScriptExceptionMessage"] ?? error)") } else if let value, "\(value)" != "" { print(value) }
                self.web.evaluateJavaScript("document.documentElement.scrollHeight") { height, _ in
                    self.web.setFrameSize(NSSize(width: shot.width, height: min(9000, max(500, height as? CGFloat ?? 900))))
                    DispatchQueue.main.asyncAfter(deadline: .now() + (Double(ProcessInfo.processInfo.environment["FACET_WAIT"] ?? "") ?? 0.4)) {   // FACET_WAIT: seconds, for a page that is still busy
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
