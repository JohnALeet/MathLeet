// The MathLeet app: starts the page server, shows the menu in its own window, and brings the server back if it stops.
// launcher/install.sh writes into Info.plist where the project is, which Python to use, and which folders to look for programs in.
import AppKit
import WebKit

func setting(_ key: String) -> String { Bundle.main.object(forInfoDictionaryKey: key) as? String ?? "" }

final class Server {
    var base: URL?, missed = 0, starting = false
    unowned let window: Window
    init(_ window: Window) { self.window = window }

    /// server.py prints its address, also when it was running already. Then it stays until this program and the last session have ended.
    func start() {
        guard !starting else { return }
        starting = true
        DispatchQueue.global().async {
            let p = Process(), out = Pipe(), log = FileManager.default.temporaryDirectory.appendingPathComponent("mathleet-\(getpid()).txt")
            FileManager.default.createFile(atPath: log.path, contents: nil)
            p.executableURL = URL(fileURLWithPath: setting("MathLeetPython"))
            p.arguments = ["app/server.py", "--app", "\(getpid())"]
            p.currentDirectoryURL = URL(fileURLWithPath: setting("MathLeetRoot"))
            p.environment = ProcessInfo.processInfo.environment.merging(["PATH": setting("MathLeetPath")]) { $1 }
            p.standardOutput = out; p.standardError = FileHandle(forWritingAtPath: log.path); p.standardInput = FileHandle.nullDevice
            var said = "", why = ""
            do {
                try p.run()
                while !said.contains("\n") { let more = out.fileHandleForReading.availableData; if more.isEmpty { break }; said += String(decoding: more, as: UTF8.self) }
            } catch { why = error.localizedDescription }
            let found = URL(string: said.trimmingCharacters(in: .whitespacesAndNewlines)).flatMap { $0.scheme == "http" && local($0) ? $0 : nil }
            if found == nil, why.isEmpty { why = (try? String(contentsOf: log, encoding: .utf8)) ?? "" }
            try? FileManager.default.removeItem(at: log)
            DispatchQueue.main.async {
                self.starting = false; self.missed = 0
                guard let found else { return self.failed(why) }
                if found != self.base { self.base = found; self.window.go(found) }   // otherwise the open page just carries on
            }
        }
    }

    func failed(_ why: String) {
        let a = NSAlert()
        a.messageText = "MathLeet couldn’t start"
        a.informativeText = FileManager.default.fileExists(atPath: setting("MathLeetRoot") + "/app/server.py")
            ? "Your work is safe. The reason was:\n\n\(why.split(separator: "\n").last.map(String.init) ?? "Python gave no answer.")"
            : "Its folder isn’t where it was:\n\(setting("MathLeetRoot"))\n\nIf you moved it, open that folder in a terminal and type: make app"
        a.addButton(withTitle: "Try again"); a.addButton(withTitle: "Quit")
        if a.runModal() == .alertFirstButtonReturn { start() } else { NSApp.terminate(nil) }
    }

    func look() {
        guard let base, !starting else { return }
        var ask = URLRequest(url: base.appendingPathComponent("whoami")); ask.timeoutInterval = 3
        URLSession.shared.dataTask(with: ask) { _, answer, _ in
            DispatchQueue.main.async {
                if (answer as? HTTPURLResponse)?.statusCode == 200 { self.missed = 0; return }
                self.missed += 1
                if self.missed >= 2 { self.start() }
            }
        }.resume()
    }
}

let app = NSApplication.shared, delegate = Window(URL(string: "about:blank")!, shot: nil)
var server: Server!
delegate.name = "MathLeet"
delegate.started = { window in
    server = Server(window)
    server.start()
    Timer.scheduledTimer(withTimeInterval: 3, repeats: true) { _ in server.look() }
}
app.setActivationPolicy(.regular)
app.delegate = delegate
app.run()
