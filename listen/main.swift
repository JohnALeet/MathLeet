// Listen: shows a question, writes down what you say, and saves the text. Speech never leaves this Mac.
// open -W -n bin/Listen.app --args OUTPUT.txt "Question"
// It is a real app because macOS gives microphone and speech permission to apps, not to scripts.
import AppKit
import AVFoundation
import CoreAudio
import Speech

/// The microphone chosen in Settings: its id, then its name. None means the one chosen in System Settings.
let chosenMic: (id: String, name: String)? = {
    let file = Bundle.main.bundleURL.resolvingSymlinksInPath().deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("data/mic")
    guard let lines = (try? String(contentsOf: file, encoding: .utf8))?.split(separator: "\n").map(String.init), lines.count == 2 else { return nil }
    return (lines[0], lines[1])
}()

/// The number macOS uses for a connected microphone with this id.
func audioDevice(_ id: String) -> AudioDeviceID? {
    var place = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyTranslateUIDToDevice, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
    var name = id as CFString, found = AudioDeviceID(kAudioObjectUnknown), size = UInt32(MemoryLayout<AudioDeviceID>.size)
    let result = withUnsafeMutablePointer(to: &name) { AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &place, UInt32(MemoryLayout<CFString>.size), $0, &size, &found) }
    return result == noErr && found != kAudioObjectUnknown ? found : nil
}

final class Listener: NSObject, NSApplicationDelegate, NSWindowDelegate {
    let output: URL, engine = AVAudioEngine(), request = SFSpeechAudioBufferRecognitionRequest()
    let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))
    let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 620, height: 380), styleMask: [.titled, .closable], backing: .buffered, defer: false)
    let words = NSTextView(), status = NSTextField(labelWithString: "Getting ready…"), done = NSButton(title: "Done", target: nil, action: nil)
    var task: SFSpeechRecognitionTask?, kept = "", current = "", saved = false

    init(output: URL, question: String) {
        self.output = output
        super.init()
        let title = NSTextField(wrappingLabelWithString: question)
        title.font = .systemFont(ofSize: 18, weight: .semibold)
        title.frame = NSRect(x: 20, y: 290, width: 580, height: 74)
        let scroll = NSScrollView(frame: NSRect(x: 20, y: 66, width: 580, height: 214))
        words.frame = scroll.bounds
        words.font = .systemFont(ofSize: 16)
        words.isEditable = false
        words.autoresizingMask = [.width]
        scroll.documentView = words
        scroll.hasVerticalScroller = true
        status.frame = NSRect(x: 20, y: 22, width: 460, height: 22)
        status.textColor = .secondaryLabelColor
        done.frame = NSRect(x: 490, y: 16, width: 110, height: 34)
        done.bezelStyle = .rounded
        done.keyEquivalent = "\r"
        done.target = self
        done.action = #selector(finish)
        for v in [title, scroll, status, done] as [NSView] { window.contentView?.addSubview(v) }
        window.title = "Explain it back"
        window.delegate = self
        window.center()
    }

    func applicationDidFinishLaunching(_ n: Notification) {
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        SFSpeechRecognizer.requestAuthorization { speech in
            AVCaptureDevice.requestAccess(for: .audio) { mic in
                DispatchQueue.main.async {
                    guard speech == .authorized, mic else { return self.stuck("Allow Listen under Microphone and Speech Recognition in System Settings > Privacy & Security.") }
                    self.start()
                }
            }
        }
    }

    func start() {
        guard let recognizer, recognizer.isAvailable, recognizer.supportsOnDeviceRecognition else {
            return stuck("On-device speech isn't available. Turn on Dictation in System Settings > Keyboard.")
        }
        request.requiresOnDeviceRecognition = true   // never sent to Apple
        request.shouldReportPartialResults = true
        request.addsPunctuation = true
        let mic = engine.inputNode
        if let chosenMic {
            guard let device = audioDevice(chosenMic.id) else { return stuck("\(chosenMic.name) isn't connected. Connect it, or choose another microphone in Settings on the main menu.") }
            do { try mic.auAudioUnit.setDeviceID(device) } catch { return stuck("\(chosenMic.name) couldn't be used: \(error.localizedDescription)") }
        }
        let format = mic.outputFormat(forBus: 0)
        guard format.sampleRate > 0 else { return stuck("No microphone found.") }
        mic.installTap(onBus: 0, bufferSize: 2048, format: format) { [request] buffer, _ in request.append(buffer) }
        do { try engine.start() } catch { return stuck("The microphone didn't start: \(error.localizedDescription)") }
        status.stringValue = "Listening. Press Return when you're done."
        task = recognizer.recognitionTask(with: request) { result, error in
            guard !self.saved else { return }
            if let result {
                let text = result.bestTranscription.formattedString
                // After a pause the recognizer may start over, so keep each finished stretch.
                if !text.isEmpty { self.current = text }
                if result.speechRecognitionMetadata != nil || result.isFinal { self.keep() }
                self.words.string = self.all
                self.words.scrollToEndOfDocument(nil)
            }
            if result?.isFinal == true || error != nil { if !self.engine.isRunning { self.save() } }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 300) { self.finish() }
    }

    var all: String { [kept, current].filter { !$0.isEmpty }.joined(separator: " ") }
    func keep() {
        kept = current.hasPrefix(kept) ? current : all
        current = ""
    }

    func stuck(_ message: String) {
        status.stringValue = message
        status.toolTip = message
        words.string = message
        try? "ERROR: \(message)\n".write(to: output, atomically: true, encoding: .utf8)
        saved = true
        done.title = "Close"
    }

    @objc func finish() {
        guard !saved else { exit(0) }
        engine.stop()
        engine.inputNode.removeTap(onBus: 0)
        request.endAudio()
        status.stringValue = "Finishing…"
        // The last words arrive a moment later.
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) { self.save() }
    }

    func save() {
        guard !saved else { return }
        saved = true
        try? (all + "\n").write(to: output, atomically: true, encoding: .utf8)
        exit(0)
    }

    func windowWillClose(_ n: Notification) { exit(0) }
}

let args = CommandLine.arguments
if args.contains("--status") {   // reports support without asking for permission or using the microphone
    print("on-device speech:", SFSpeechRecognizer(locale: Locale(identifier: "en-US"))?.supportsOnDeviceRecognition == true ? "supported" : "not supported")
    exit(0)
}
if args.contains("--mics") {   // lists microphones without using one, for Settings
    let found = AVCaptureDevice.DiscoverySession(deviceTypes: [.microphone, .external], mediaType: .audio, position: .unspecified).devices.map { ["id": $0.uniqueID, "name": $0.localizedName] }
    print((try? JSONSerialization.data(withJSONObject: found)).flatMap { String(data: $0, encoding: .utf8) } ?? "[]")
    exit(0)
}
guard args.count >= 2 else { print("usage: open -W -n bin/Listen.app --args OUTPUT.txt \"Question\""); exit(2) }
let listener = Listener(output: URL(fileURLWithPath: args[1]), question: args.count > 2 ? args[2] : "Explain this step in your own words.")
NSApplication.shared.setActivationPolicy(.regular)
NSApplication.shared.delegate = listener
withExtendedLifetime(listener) { NSApplication.shared.run() }
