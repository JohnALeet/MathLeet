// The live window. Ava says how to line the page up, and the photo is taken once the writing is readable.
// In tap mode the window waits while the user works, and a double tap on the page asks for a look.
// Sliding on from the double tap picks out part of the page instead.
import AppKit
import AVFoundation
import CoreImage

let projectFolder = (Bundle.main.executableURL ?? URL(fileURLWithPath: CommandLine.arguments[0])).resolvingSymlinksInPath().deletingLastPathComponent().deletingLastPathComponent()

final class Voice {
    private let synth = AVSpeechSynthesizer()
    private let setting: URL
    private var last = "", lastTime = Date.distantPast
    var on: Bool {
        didSet {
            try? FileManager.default.createDirectory(at: setting.deletingLastPathComponent(), withIntermediateDirectories: true)
            try? (on ? "on\n" : "off\n").write(to: setting, atomically: true, encoding: .utf8)
            if !on { synth.stopSpeaking(at: .immediate) }
        }
    }

    init(setting: URL) {
        self.setting = setting
        on = (try? String(contentsOf: setting, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) != "off"
    }

    /// Doesn't talk over itself, and repeats an instruction only after a pause.
    func say(_ text: String, now: Bool = false) {
        guard on else { return }
        if now { synth.stopSpeaking(at: .immediate) }
        else if synth.isSpeaking || (text == last && Date().timeIntervalSince(lastTime) < 9) { return }
        let words = AVSpeechUtterance(string: text)
        words.voice = AVSpeechSynthesisVoice(identifier: "com.apple.voice.premium.en-US.Ava") ?? AVSpeechSynthesisVoice(language: "en-US")
        (words.pitchMultiplier, words.rate) = (0.89, 0.45)   // lower and slower than Ava's default: warmer
        synth.speak(words)
        (last, lastTime) = (text, Date())
    }
    var speaking: Bool { synth.isSpeaking }

    // Said the moment a tap is seen, so they are short, and they never guess how the work went.
    static let look = ["Let's see what you've got.", "Ooh, let me look.", "On it. Reading your page.", "I see your tap.", "Let me have a look.", "Taking a look at the page.", "Looking now.",
                       "Let's have a look at this.", "Coming right up.", "I'm on it.", "Right, let me read this one.", "Taking a look."]
    static let part = ["That part? Let's open it up.", "Good spot to ask about.", "Let me work through that bit.", "That part, coming up."]
    private var before: [String] = []

    /// One of these lines, and not one of the last few.
    func pick(_ lines: [String]) -> String {
        let line = lines.filter { !before.contains($0) }.randomElement() ?? lines[0]
        before = (before + [line]).suffix(3)
        return line
    }
}

final class Director: NSObject, NSApplicationDelegate, NSWindowDelegate, AVCaptureVideoDataOutputSampleBufferDelegate {
    private let session: AVCaptureSession, voice: Voice
    private let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 880, height: 770), styleMask: [.titled, .closable], backing: .buffered, defer: false)
    private let picture = NSView(), advice = NSTextField(labelWithString: "Looking for your page…")
    private let banner = NSTextField(labelWithString: "")
    private let voiceButton = NSButton(title: "", target: nil, action: nil)
    private let wishes = ["answer", "explain", "reps", "flashcard"]
    private let wish = NSSegmentedControl(labels: ["Answer (1)", "I’ll explain (2)", "Reps (3)", "Flashcard (4)"], trackingMode: .selectOne, target: nil, action: nil)
    private let wishLabel = NSTextField(labelWithString: "After a drag:")
    private var done = false, force = false              // main thread only
    private var problem = "", problemSince = Date()      // main thread only
    private var steadySince: Date?, lastCrop = CGRect.zero, wasPointing = false
    private var lastLook = Date.distantPast, lastShown = Date.distantPast, taps = Hands()   // camera queue only
    private let lock = NSLock()
    private var waitingForTap: Bool                      // read on the camera queue, so guarded by lock
    private var lastFrame = 0.0                          // camera queue only
    private let evener = Evener()                        // camera queue only
    private var place: PagePlace?, placed = -100.0       // camera queue only; where the page is, and when that was last checked
    private let finder = DispatchQueue(label: "deskshot.finder", qos: .utility), finderEvener = Evener()
    private var found: (place: PagePlace?, turned: Bool)?   // passed from finder to the camera queue, so guarded by lock
    var onSpace: (() -> Void)?, onClose: (() -> Void)?   // while practicing
    private let turner = Turner()                        // camera queue only
    private var sideways = false, triedTurning = 0.0     // camera queue only; the page needs a quarter turn, and when that was last tried
    private var turned = deskView, aim: CGPoint?   // camera queue only; which way up the page was, and where it was tapped, as fractions
    private var count = 0, lastHand = Date()             // main thread only
    private static let sameX = 0.045, sameY = 0.03      // fractions of the picture; repeated taps on film landed within 0.03 and 0.01
    private var lastTap: (p: CGPoint, n: Int, first: Int, at: Date)?   // main thread only
    private var asked = false, tapSpot: CGPoint?, slideEnd: CGPoint?, tapTime = Date.distantPast   // main thread only; fractions of the camera's picture

    init(session: AVCaptureSession, voice: Voice, tapMode: Bool) {
        (self.session, self.voice) = (session, voice)
        waitingForTap = tapMode
        super.init()
        taps.palms = Self.palms
        picture.frame = NSRect(x: 0, y: 110, width: 880, height: 660)
        wishLabel.frame = NSRect(x: 20, y: 74, width: 100, height: 22)
        wish.frame = NSRect(x: 120, y: 70, width: 500, height: 28)
        wish.selectedSegment = 0
        wishLabel.isHidden = !tapMode; wish.isHidden = !tapMode
        picture.wantsLayer = true
        picture.layer?.backgroundColor = NSColor.black.cgColor
        picture.layer?.contentsGravity = .resizeAspect
        advice.frame = NSRect(x: 20, y: 12, width: 700, height: 46)
        advice.font = .systemFont(ofSize: 17, weight: .semibold)
        advice.maximumNumberOfLines = 2
        advice.lineBreakMode = .byWordWrapping
        voiceButton.frame = NSRect(x: 742, y: 18, width: 124, height: 34)
        voiceButton.keyEquivalent = "v"
        voiceButton.target = self; voiceButton.action = #selector(toggleVoice)
        voiceButton.bezelStyle = .rounded
        voiceButton.title = voice.on ? "Voice on (V)" : "Voice off (V)"
        window.title = "MathLeet"
        for v in [picture, advice, voiceButton, wishLabel, wish] as [NSView] { window.contentView?.addSubview(v) }
        window.delegate = self
        window.center()
    }

    /// A line over the picture, for practice.
    func prompt(_ text: String) {
        if banner.superview == nil {
            banner.frame = NSRect(x: 0, y: 700, width: 880, height: 70)
            banner.font = .systemFont(ofSize: 30, weight: .bold)
            (banner.alignment, banner.textColor, banner.backgroundColor, banner.drawsBackground) = (.center, .white, NSColor.black.withAlphaComponent(0.75), true)
            window.contentView?.addSubview(banner)
        }
        banner.stringValue = text
    }

    func applicationDidFinishLaunching(_ n: Notification) {
        // While waiting for a tap it opens by itself, so it must not take the keyboard: a space typed elsewhere would take a photo.
        if waitingForTap { window.orderFrontRegardless() }
        else { window.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true) }
        // A quiet way out if the page is never judged readable. Your arms may cross the page, so it waits 3 seconds.
        // In tap mode keys count only after a click in the window, so typing meant for another app can't take a photo.
        var clicked = !waitingForTap
        NSEvent.addLocalMonitorForEvents(matching: .leftMouseDown) { event in clicked = true; return event }
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { event in
            guard clicked else { return nil }
            if let onSpace = self.onSpace { if event.charactersIgnoringModifiers == " ", !event.isARepeat { onSpace() }; return nil }
            if !self.wish.isHidden, let n = Int(event.charactersIgnoringModifiers ?? ""), (1...4).contains(n) { self.wish.selectedSegment = n - 1; return nil }
            guard event.charactersIgnoringModifiers == " ", !event.isARepeat else { return event }
            self.setWaiting(false)
            self.advice.stringValue = "Taking it in 3 seconds…"
            DispatchQueue.main.asyncAfter(deadline: .now() + 3) { self.force = true }
            return nil
        }
        if !again { voice.say(waitingForTap ? "I'm here. Double tap your page whenever you want a second pair of eyes. Write help on it to hear what else I can do." : "Let's take a look at your page.") }
        if waitingForTap { advice.stringValue = Self.ready }
        // Never leave the camera on by accident.
        if stay {   // an hour without seeing a hand, however long the session has been
            Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { _ in 
                let away = Date().timeIntervalSince(self.lastHand)
                if away > 3600 { fail("closed after a long wait without seeing a hand", code: 6) }
            }
        } else {
            DispatchQueue.main.asyncAfter(deadline: .now() + (waitingForTap ? 3600 : 300)) { if !self.done { fail("closed after a long wait without a photo", code: 6) } }
        }
    }
    func windowWillClose(_ n: Notification) { if let onClose { return onClose() }; if !done { session.stopRunning(); fail(count > 0 ? "window closed" : "window closed without taking a photo", code: 6) } }
    @objc private func toggleVoice() { voice.on.toggle(); voiceButton.title = voice.on ? "Voice on (V)" : "Voice off (V)" }

    /// A raised palm is easy to do by accident, reaching over the page, so it only counts when it has been turned on.
    private static let palms = practice != nil || (try? String(contentsOf: palmSetting, encoding: .utf8))?.hasPrefix("on") == true
    private static let ready = "Double-tap with a finger\(palms ? ", or hold up your palm" : ""): check every step. Double-tap, slide, hold still: get the answer."

    private func setWaiting(_ on: Bool) { lock.lock(); waitingForTap = on; lock.unlock() }

    /// Follows the fingertip on every frame, which is quick, and leaves reading the page until it's asked for.
    private func watchForTap(_ pixels: CVPixelBuffer, _ fingers: (CVPixelBuffer) -> [Tip]) {
        let now = ProcessInfo.processInfo.systemUptime
        aim = nil
        let seen = fingers(pixels), tips = seen.filter { $0.sure > 0.35 }
        tapLog?.write(Data((["\(now)"] + seen.map { String(format: "%.4f %.4f %.2f %.2f", $0.p.x, $0.p.y, $0.sure, $0.reach) }).joined(separator: " ").appending("\n").utf8))
        if now - lastFrame > 0.5 { taps.startOver() }   // a photo was being taken in between
        lastFrame = now
        findPage(pixels, now)
        taps.up = deskView && turned ? 1 : nil   // facing the camera across the page, a lifted finger moves up the picture. Seen from above it can go either way
        let before = taps.undecided, gesture = taps.add(tips, at: now) { looksLikePaper(pixels, at: $0, page: self.place, facing: deskView && self.turned) }
        if taps.undecided, !before { DispatchQueue.main.async { self.advice.stringValue = "Got your tap. Slide to pick a part and hold still, or move your hand away." } }
        if before, !taps.undecided, gesture == nil { DispatchQueue.main.async { self.advice.stringValue = Self.ready } }   // it was writing
        if let gesture, practice != nil {   // only written down: an answer would change what the person does next
            switch gesture { case .tap(let p): note("saw \(now) tap \(p.x) \(p.y)"); case .drag(let a, let b): note("saw \(now) drag \(a.x) \(a.y) \(b.x) \(b.y)"); case .palm: note("saw \(now) palm") }
        } else if let gesture {
            setWaiting(false)
            switch gesture { case .tap(let p), .drag(let p, _): aim = p; case .palm: break }
            DispatchQueue.main.async {
                (self.asked, self.tapTime, self.steadySince) = (true, Date(), nil)
                switch gesture {
                case .tap(let p): self.tapSpot = p
                case .drag(let a, let b): (self.tapSpot, self.slideEnd) = (a, b)
                case .palm: break
                }
                self.advice.stringValue = self.slideEnd == nil ? "Checking every step. Move your hand away…" : "Got that part. Move your hand away…"
                self.voice.say(self.voice.pick(self.slideEnd != nil ? Voice.part : Voice.look), now: true)
            }
        }
        guard Date().timeIntervalSince(lastShown) > 0.12 else { return }
        lastShown = Date()
        if !tips.isEmpty {
            DispatchQueue.main.async {
                self.lastHand = Date()
            }
        }
        var image = CIImage(cvPixelBuffer: pixels)
        let whole = image.extent
        for tip in tips {   // a dot on the fingertip shows that the hand is being followed
            let at = CIVector(x: tip.p.x * whole.width, y: tip.p.y * whole.height), r = whole.width / 70
            if let dot = CIFilter(name: "CIRadialGradient", parameters: ["inputCenter": at, "inputRadius0": r, "inputRadius1": r + 2,
                "inputColor0": CIColor(red: 1, green: 0.2, blue: 0.6), "inputColor1": CIColor.clear])?.outputImage { image = dot.composited(over: image).cropped(to: whole) }
        }
        let shown = ciContext.createCGImage(image, from: whole)
        DispatchQueue.main.async { self.picture.layer?.contents = shown }
    }

    /// Every so often, finds the page without disturbing anything or saving anything, so taps are judged by where it is now.
    private func findPage(_ pixels: CVPixelBuffer, _ now: Double) {
        lock.lock(); let news = found; found = nil; lock.unlock()
        if let news {
            if let there = news.place { (place, turned) = (there, news.turned) }
            else { sideways.toggle(); place = nil; placed = -100; taps.startOver(); return }   // the next frame comes the right way up
        }
        guard now - placed > (deskView || place != nil ? 25 : 5) else { return }
        placed = now
        let live = CIImage(cvPixelBuffer: pixels)
        guard let copy = ciContext.createCGImage(live, from: live.extent) else { return }   // the camera reuses its own buffer
        finder.async {
            let raw = CIImage(cgImage: copy), image = self.finderEvener.even(raw, width: raw.extent.width).map { CIImage(cvPixelBuffer: $0) } ?? raw
            let seen = look(at: image)
            if liesSideways(image, seen) { note("sideways"); self.lock.lock(); self.found = (nil, false); self.lock.unlock(); return }
            guard let place = PagePlace(seen, raw: raw) else { return }
            note("page \(place.area) \(place.shaded ? "shaded" : "even light")")
            self.lock.lock(); self.found = (place, seen.flipped); self.lock.unlock()
        }
    }

    func captureOutput(_ o: AVCaptureOutput, didOutput buffer: CMSampleBuffer, from c: AVCaptureConnection) {
        if let pixels = CMSampleBufferGetImageBuffer(buffer) { frame(pixels, fingers: fingertips) }
    }

    func frame(_ camera: CVPixelBuffer, fingers: (CVPixelBuffer) -> [Tip]) {
        let pixels = turner.ready(camera, sideways: sideways)
        lock.lock(); let waiting = waitingForTap; lock.unlock()
        if waiting { return watchForTap(pixels, fingers) }
        guard Date().timeIntervalSince(lastLook) > 0.15 else { return }
        let raw = CIImage(cvPixelBuffer: pixels), image = evener.even(raw, width: raw.extent.width).map { CIImage(cvPixelBuffer: $0) } ?? raw, size = image.extent.size
        let seen = look(at: image, tap: aim.map { CGPoint(x: $0.x * size.width, y: $0.y * size.height) }, turned: turned)
        if !deskView, aim == nil, ProcessInfo.processInfo.systemUptime - triedTurning > 2 {
            triedTurning = ProcessInfo.processInfo.systemUptime
            if liesSideways(image, seen) { sideways.toggle(); return }
        }
        if let found = PagePlace(seen, raw: raw) { (turned, place, placed) = (seen.flipped, found, ProcessInfo.processInfo.systemUptime) }
        lastLook = Date()
        let shown = ciContext.createCGImage(seen.upright, from: seen.upright.extent)
        DispatchQueue.main.async { self.update(seen, shown) }
    }

    private func update(_ seen: Look, _ shown: CGImage?) {
        lock.lock(); let waiting = waitingForTap; lock.unlock()
        guard !done, !waiting else { return }   // a frame read before the last photo can arrive after it
        picture.layer?.contents = shown
        if force, !seen.crop.isEmpty { return take(seen) }
        // After a tap, wait for the tapping hand to leave so it doesn't hide the line.
        if asked, seen.pointing, Date().timeIntervalSince(tapTime) < (tapSpot == nil ? 12 : 4) { steadySince = nil; return }
        // After a tap, a page that is only cut off or far away is photographed as it is, with a warning.
        if let p = seen.problem, !asked || seen.mayClear || seen.crop.isEmpty {
            steadySince = nil
            // A tap always gets an answer: a photo with a warning, or a word about why there isn't one.
            if asked, Date().timeIntervalSince(tapTime) > 3 {
                if !seen.crop.isEmpty { return take(seen) }
                voice.say(p)
                note("no photo: \(p)")
                return goBack("I saw you, but: " + p)
            }
            if p != problem { (problem, problemSince) = (p, Date()) }
            // Wait until a problem lasts, so passing movements aren't narrated.
            if Date().timeIntervalSince(problemSince) > 1 { advice.stringValue = p; voice.say(p) }
            return
        }
        problem = ""
        let a = seen.crop, b = lastCrop
        let moved = max(abs(a.minX - b.minX), abs(a.maxX - b.maxX), abs(a.minY - b.minY), abs(a.maxY - b.maxY)) > 60 || seen.pointing != wasPointing
        (lastCrop, wasPointing) = (seen.crop, seen.pointing)
        if moved || steadySince == nil { steadySince = Date() }
        advice.stringValue = seen.pointing ? "I see your hand. Hold still if you're pointing at a line." : "I can read that. Hold still…"
        // A hand might be passing through, so it has to stay longer to count as pointing.
        if Date().timeIntervalSince(steadySince!) > (seen.pointing ? 2.5 : asked ? 0.35 : 1.2) { take(seen) }
    }

    private func goBack(_ message: String) {
        (asked, tapSpot, slideEnd, steadySince, force, problem) = (false, nil, nil, nil, false, "")
        advice.stringValue = message
        setWaiting(true)
    }

    /// Every double tap asks for a new check. This only tells the coach that the spot is the same as before. It never shows a hint: one changed digit can go unnoticed here, and then the hint would be about a line that is fixed.
    private func sameSpot(_ seen: Look, _ newInk: Bool?, otherPage: Bool) -> String? {
        guard slideEnd == nil, let tap = seen.tap else { lastTap = nil; return nil }
        let size = seen.upright.extent.size, spot = CGPoint(x: tap.x / size.width, y: tap.y / size.height), before = lastTap
        lastTap = (spot, count, before?.first ?? count, Date())
        guard let before, abs(before.p.x - spot.x) < Self.sameX, abs(before.p.y - spot.y) < Self.sameY, Date().timeIntervalSince(before.at) < 900 else { lastTap?.first = count; return nil }
        let line = "same spot as gesture \(before.first)"
        // The page was turned, so the last check was about another problem.
        if otherPage { lastTap?.first = count; return line + ", but the page looks different: check which problem it is" }
        lastTap?.first = count
        return line + (newInk == true ? ", with new writing on the page: check it again" : ": check it again. No change was noticed, but a small one can be missed, so compare every line with the last check")
    }

    private func pages(_ arguments: String...) throws {
        let run = Process()
        run.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        run.arguments = ["python3", projectFolder.appendingPathComponent("app/server.py").path] + arguments
        try run.run()
    }

    private func take(_ original: Look) {
        var seen = original
        if let spot = tapSpot {
            let size = seen.upright.extent.size
            func place(_ s: CGPoint) -> CGPoint { seen.flipped ? CGPoint(x: (1 - s.x) * size.width, y: (1 - s.y) * size.height) : CGPoint(x: s.x * size.width, y: s.y * size.height) }
            // A hand moving beside the page can look like a tap. Go back to waiting instead of taking a photo nobody asked for.
            let page = seen.crop, slack = page.width * 0.04
            // A gesture that runs slightly over the edge still counts.
            func inside(_ p: CGPoint) -> CGPoint { CGPoint(x: min(max(p.x, page.minX + 1), page.maxX - 1), y: min(max(p.y, page.minY + 1), page.maxY - 1)) }
            guard force || (page.insetBy(dx: -slack, dy: -max(slack, penReach * size.height)).contains(place(spot)) && paperAt(inside(place(spot)), in: seen)) else {
                note("not on paper: \(place(spot)), page \(page)")
                return goBack("That looked like a tap beside the page. Still waiting: " + Self.ready)
            }
            (seen.tap, seen.slide) = (inside(place(spot)), slideEnd.map { inside(place($0)) })
            if slideEnd != nil, wish.selectedSegment > 0 { seen.wish = wishes[wish.selectedSegment] }
        }
        seen.all = asked && tapSpot == nil
        let how = "taken by: \(!asked ? "the Space bar" : tapSpot == nil ? "a raised palm" : slideEnd == nil ? "a double tap" : "a drag")"
        if stay {
            count += 1
            lastHand = Date()
            let sent = finish(seen, to: outputURL.appendingPathComponent("\(count).jpg"))
            var note = sent.note + "\n" + how
            let again = sameSpot(seen, sent.newInk, otherPage: sent.otherPage)
            if let again { note += "\n" + again }
            // Facet comes up at once and says the page is being read.
            if asked, rehearsal == nil { try? pages("--busy", tapSpot == nil ? "palm" : slideEnd == nil ? "tap" : "drag", outputURL.appendingPathComponent("\(count).jpg").path) }
            // The note comes last, so whoever waits for it finds the photo complete.
            do { try note.write(to: outputURL.appendingPathComponent("\(count).txt"), atomically: true, encoding: .utf8) } catch { fail("could not write in \(outputURL.path)") }
            wish.selectedSegment = 0
            return goBack("Got it: number \(count). Still watching, so tap again whenever you like.")
        }
        done = true
        session.stopRunning()
        advice.stringValue = "Got it."
        // After a tap Ava has already answered, and more talk would only delay the check.
        if !asked { voice.say(seen.pointing ? "Got it. I'll look where you're pointing." : "Got it.", now: true) }
        print(finish(seen, to: outputURL).note)
        if tapMode { print(how) }
        fflush(stdout)
        func leave() { if !voice.speaking { exit(0) }; DispatchQueue.main.asyncAfter(deadline: .now() + 0.2, execute: leave) }
        DispatchQueue.main.asyncAfter(deadline: .now() + (asked ? 0.1 : 0.6), execute: leave)
    }
}
