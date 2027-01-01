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
    // Practice waits here between its introduction and the first cue, even with voice off.
    var framingDeadline = Date.distantPast
    var sayingWords: Bool { synth.isSpeaking }
    var speaking: Bool { sayingWords || Date() < framingDeadline }
}

final class Director: NSObject, NSApplicationDelegate, NSWindowDelegate, AVCaptureVideoDataOutputSampleBufferDelegate {
    private let session: AVCaptureSession, voice: Voice
    private let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 880, height: 770), styleMask: [.titled, .closable], backing: .buffered, defer: false)
    private let picture = NSView(), advice = NSTextField(labelWithString: "Looking for your page…")
    private let banner = NSTextField(labelWithString: "")
    private let receipt = NSSound(named: "Tink")
    private let reader = DispatchQueue(label: "deskshot.page"), readerEvener = Evener()
    private let receiptDelivered = DispatchGroup()
    private let readerFree = DispatchSemaphore(value: 1)
    private var latestGesture = 0.0                       // guarded by lock; an old decision must not rearm a new check
    private let voiceButton = NSButton(title: "", target: nil, action: nil)
    private let wishes = ["answer", "explain", "reps", "flashcard"]
    private let wish = NSSegmentedControl(labels: ["Answer (1)", "I’ll explain (2)", "Reps (3)", "Flashcard (4)"], trackingMode: .selectOne, target: nil, action: nil)
    private let wishLabel = NSTextField(labelWithString: "After a drag:")
    private var done = false, force = false, spacePressed = false              // main thread only
    private var problem = "", problemSince = Date()      // main thread only
    private var steadySince: Date?, lastCrop = CGRect.zero, wasPointing = false
    private var lastLook = Date.distantPast, lastShown = Date.distantPast, taps = configuredHands()   // camera queue only
    private let lock = NSLock()
    private var waitingForTap: Bool                      // read on the camera queue, so guarded by lock
    private var lastFrame = 0.0                          // camera queue only
    private let evener = Evener()                        // camera queue only
    private var place: PagePlace?, placed = -100.0       // camera queue only; where the page is, and when that was last checked
    private let finder = DispatchQueue(label: "deskshot.finder", qos: .utility), finderEvener = Evener()
    private var finding = false
    private var gap = false                              // camera queue only; desk shows between the page and the laptop, so a touch below the picture is on the laptop
    private var found: (place: PagePlace?, turned: Bool, sideways: Bool, gap: Bool, at: Double)?   // passed from finder to the camera queue, so guarded by lock
    var onSpace: (() -> Void)?, onClose: (() -> Void)?   // while practicing
    private let turner = Turner()                        // camera queue only
    private var sideways = false, triedTurning = 0.0     // camera queue only; the page needs a quarter turn, and when that was last tried
    private var turned = deskView, aim: CGPoint?   // camera queue only; which way up the page was, and where it was tapped, as fractions
    private var turnedKnown = deskView                   // camera queue only; Desk View always faces the writer, another camera has to read a page first
    private var usual: Bool? { turnedKnown ? turned : nil }
    private var gestureTime: Double?                      // camera queue only; tags frames sent to the main thread
    private var count = 0, lastHand = Date()             // main thread only
    private static let sameX = 0.045, sameY = 0.03      // fractions of the picture; repeated taps on film landed within 0.03 and 0.01
    private var lastTap: (p: CGPoint, n: Int, first: Int, at: Date)?   // main thread only
    private var asked = false, tapSpot: CGPoint?, slideEnd: CGPoint?   // main thread only; fractions of the camera's picture

    // Only verified, owned pixels may survive a frame (REQ-117). The camera and Evener both reuse buffers.
    private struct Candidate { let seen: Look, score: Double, why: String, at: Double }
    private var best: Candidate?, tapTime = 0.0, decisionTime = 0.0, lastScore = 0.0, lastWhy = "no_frame", refusal = Director.needPage
    private var laptopNow = false
    private static let laptop: CGFloat = 0.06   // Desk View: below this part of the picture lies the laptop's own edge
    private var view = "", viewTime = -1.0
    private var handTime = 0.0   // under the lock: seconds of hand on the page since the last picture. Comparing ink alone mistakes a shifted notebook for new writing
    private var handAt = 0.0, aheadAt = -1000.0, aheadCount = 0   // handAt: frames only. aheadAt: under the lock. aheadCount: finder only
    private static let movePage = "Tilt the screen down a little, or slide your page toward you."
    private static let bottom = "Bottom edge cut off. " + movePage
    private static let recovered = "That's good, I can see your page now."
    private var outlineStatus = "", missingSince: Double?, warned = 0, lastWarning = -100.0
    private var warningText = "", startedPracticeSetup = false

    private var checkingShot: (number: Int, sent: Double)?, nextCheckPoll = 0.0

    // Camera queue. Weak tips can describe framing without becoming tap candidates.
    private struct Visits {
        var first = -100.0, last = -100.0
        mutating func see(_ now: Double) {
            if now - last > 2 { first = now }
            last = now
        }
        func repeated(_ now: Double) -> Bool { now - last < 2 && last - first >= 0.35 }
    }
    private var lowHand = Visits(), edgeTip = Visits()
    private static let needPage = "I can't see any paper. Put your page in view, with its edges showing."

    init(session: AVCaptureSession, voice: Voice, tapMode: Bool) {
        (self.session, self.voice) = (session, voice)
        waitingForTap = tapMode
        super.init()
        if practice == nil { receipt?.volume = 0.25 }
        picture.frame = NSRect(x: 0, y: 110, width: 880, height: 660)
        wishLabel.frame = NSRect(x: 20, y: 74, width: 100, height: 22)
        wish.frame = NSRect(x: 120, y: 70, width: 500, height: 28)
        wish.selectedSegment = 0
        wishLabel.isHidden = !tapMode || trigger != .tap; wish.isHidden = wishLabel.isHidden
        picture.wantsLayer = true
        picture.layer?.backgroundColor = NSColor.black.cgColor
        picture.layer?.contentsGravity = .resizeAspect
        advice.frame = NSRect(x: 20, y: 2, width: 710, height: 68)
        advice.font = .systemFont(ofSize: 22, weight: .semibold)
        advice.maximumNumberOfLines = 3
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

    /// A large status line over the picture, also used for practice cues.
    func prompt(_ text: String) {
        if practice != nil, deskView, !startedPracticeSetup {
            startedPracticeSetup = true
            voice.framingDeadline = Date().addingTimeInterval(rehearsal == nil ? 30 : 0.6)
        }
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
        // The Dock icon comes after the window: an app that starts with one takes the keyboard.
        NSApp.applicationIconImage = Self.icon
        if hidden {}   // a rehearsal: everything runs, and nothing appears
        else if waitingForTap { window.orderFrontRegardless(); NSApp.setActivationPolicy(.regular) }
        else { window.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true) }
        // A quiet way out if the page is never judged readable. Your arms may cross the page, so it waits 3 seconds.
        // In tap mode keys count only after a click in the window, so typing meant for another app can't take a photo.
        var clicked = !waitingForTap
        NSEvent.addLocalMonitorForEvents(matching: .leftMouseDown) { event in if event.window === self.window { clicked = true }; return event }
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { event in
            guard clicked else { return nil }
            if let onSpace = self.onSpace { if event.charactersIgnoringModifiers == " ", !event.isARepeat { onSpace() }; return nil }
            if !self.wish.isHidden, let n = Int(event.charactersIgnoringModifiers ?? ""), (1...4).contains(n) { self.wish.selectedSegment = n - 1; return nil }
            guard event.charactersIgnoringModifiers == " ", !event.isARepeat else { return event }
            if tapMode && trigger == .palm { return nil }
            self.spacePressed = true
            self.setWaiting(false)
            self.advice.stringValue = "Taking it in 3 seconds…"
            DispatchQueue.main.asyncAfter(deadline: .now() + 3) { if self.spacePressed { self.force = true } }
            return nil
        }
        if !again, practice == nil { voice.say(waitingForTap ? Talk.hello.next() + " " + Self.instruction : "Let's take a look at your page.") }
        if waitingForTap { advice.stringValue = Self.ready; tapState("Watching") }
        // Never leave the camera on by accident.
        if stay {
            let file = outputURL.appendingPathComponent("refused.txt")
            if !FileManager.default.fileExists(atPath: file.path), !FileManager.default.createFile(atPath: file.path, contents: nil) { fail("could not create refused.txt") }
            if viewTime < 0 { publishView(Self.needPage) }
            // An hour without seeing a hand, however long the session has been.
            Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { _ in 
                let away = Date().timeIntervalSince(self.lastHand)
                if away > 3600 { fail("closed after a long wait without seeing a hand", code: 6) }
            }
        } else {
            DispatchQueue.main.asyncAfter(deadline: .now() + (waitingForTap ? 3600 : 300)) { if !self.done { fail("closed after a long wait without a photo", code: 6) } }
        }
    }
    /// Clicking the Dock icon brings the window back from behind the others.
    func applicationShouldHandleReopen(_ app: NSApplication, hasVisibleWindows: Bool) -> Bool { window.makeKeyAndOrderFront(nil); return false }
    /// A white camera on blue, drawn here so there is no picture file to install.
    private static let icon = NSImage(size: NSSize(width: 256, height: 256), flipped: false) { all in
        NSColor.systemBlue.setFill()
        NSBezierPath(roundedRect: all.insetBy(dx: 24, dy: 24), xRadius: 46, yRadius: 46).fill()
        let look = NSImage.SymbolConfiguration(pointSize: 100, weight: .medium).applying(.init(paletteColors: [.white]))
        if let camera = NSImage(systemSymbolName: "camera.fill", accessibilityDescription: "Camera")?.withSymbolConfiguration(look) {
            let s = camera.size
            camera.draw(in: NSRect(x: 128 - s.width / 2, y: 128 - s.height / 2, width: s.width, height: s.height))
        }
        return true
    }
    func windowWillClose(_ n: Notification) { if let onClose { return onClose() }; if !done { session.stopRunning(); fail(count > 0 ? "window closed" : "window closed without taking a photo", code: 6) } }
    @objc private func toggleVoice() { voice.on.toggle(); voiceButton.title = voice.on ? "Voice on (V)" : "Voice off (V)" }

    private static let instruction: String = {
        switch trigger {
        case .tap: return palmChecks ? "Double-tap your page or hold up an open palm for two seconds to ask for a check." : "Double-tap your page with a finger to ask for a check."
        case .palm: return "Hold up an open palm for two seconds to ask for a check."
        case .key: return "Click the camera window, then press the Space bar to ask for a check."
        }
    }()
    private static let ready = instruction + (trigger == .tap ? " To choose a part, double-tap, slide and hold still." : "")

    private func setWaiting(_ on: Bool) { lock.lock(); waitingForTap = on; lock.unlock() }

    private func tapState(_ text: String) {
        guard tapMode, trigger == .tap, practice == nil else { return }
        prompt(text)
        banner.frame = NSRect(x: 0, y: 680, width: 880, height: 90)
        banner.maximumNumberOfLines = 2
        banner.lineBreakMode = .byWordWrapping
    }

    private func receivedTap(quietly: Bool) {
        tapState("Got your tap")
        if voice.on, rehearsal == nil, !quietly { receipt?.play() }
        advice.stringValue = "Slide to pick a part, or move your hand away."
        note("received tap \(ProcessInfo.processInfo.systemUptime)")
    }

    /// Follows the fingertip on every frame, which is quick, and leaves reading the page until it's asked for.
    private func watchForTap(_ pixels: CVPixelBuffer, _ fingers: (CVPixelBuffer) -> [Tip], waiting: Bool) {
        let now = ProcessInfo.processInfo.systemUptime
        if waiting { (aim, gestureTime) = (nil, nil) }
        let seen = fingers(pixels), tips = seen.filter { $0.sure > 0.35 }
        logTips(seen, at: now)
        if now - lastFrame > 0.5 { taps.startOver() }   // a photo was being taken in between
        let step = min(0.2, max(0, now - lastFrame))
        lastFrame = now
        let onLaptop = pointerIdle() < 1.2   // the trackpad, a mouse or the keyboard was just used. Fingers on it look like taps at the edge of the picture
        if practice != nil, onLaptop != laptopNow { laptopNow = onLaptop; note("pointer \(now) \(onLaptop ? "used" : "idle")") }   // so a recording shows what the trackpad rule knew
        if seen.contains(where: { $0.sure > 0.1 && !(deskView && $0.p.y < Self.laptop) }) { handAt = now }
        if !onLaptop, tips.contains(where: { !deskView || $0.p.y >= Self.laptop }) { lock.lock(); handTime += step; lock.unlock() }
        if deskView, !onLaptop {
            for tip in seen where tip.sure > 0.1 && tip.p.y <= 0.5 {
                lowHand.see(now)
                if tip.p.y <= 0.012 { edgeTip.see(now) }
            }
        }
        taps.up = deskView && turned ? 1 : nil   // facing the camera across the page, a lifted finger moves up the picture. Seen from above it can go either way
        let before = taps.undecided, gesture = taps.add(tips, at: now) { spot in
            if onLaptop, !deskView || spot.y < 0.15 { note("laptop \(now)"); return false }
            // Don't reject a shaded Desk View tap before its frame gets an outline check.
            if deskView { return !self.turned || (0.004...0.5).contains(spot.y) && !(self.gap && spot.y <= 0.004) }
            return looksLikePaper(pixels, at: spot, page: self.place, facing: false)
        }
        // A normal drag enters undecided at its double tap. A light drag can resolve directly.
        if practice == nil, !before, taps.undecided || (gesture != nil && gesture != .palm) {
            receiptDelivered.enter()
            let sure = !deskView || !tips.contains { $0.p.y < Self.laptop }   // a finger at the laptop's edge gets no sound until a page is found
            DispatchQueue.main.async { self.receivedTap(quietly: !sure); self.receiptDelivered.leave() }
        }
        if before, !taps.undecided, gesture == nil {
            DispatchQueue.main.async {
                self.tapState(self.asked ? "Checking" : "Watching")
                if !self.asked, practice == nil { self.advice.stringValue = Self.ready }
            }
        }
        if let gesture, practice != nil {
            switch gesture { case .tap(let p): note("saw \(now) tap \(p.x) \(p.y)"); case .drag(let a, let b): note("saw \(now) drag \(a.x) \(a.y) \(b.x) \(b.y)"); case .palm: note("saw \(now) palm") }
        } else if let gesture {
            if !waiting, !stay {   // A one-photo invocation cannot write a second output file.
                DispatchQueue.main.async { self.tapState("Refused: already checking the first tap") }
                return readWhileWatching(pixels, tips, first: false)
            }
            gestureTime = now
            lock.lock(); (latestGesture, aheadAt) = (now, now); waitingForTap = false; lock.unlock()
            switch gesture { case .tap(let p), .drag(let p, _): aim = p; case .palm: aim = nil }
            DispatchQueue.main.async { self.startCheck(gesture, at: now) }
            if aim != nil { return readWhileWatching(pixels, tips, first: true) }
            return checkPage(pixels) { _ in tips }
        }
        if !waiting { return readWhileWatching(pixels, tips, first: false) }
        if !taps.undecided { findPage(pixels, now) }
        guard Date().timeIntervalSince(lastShown) > 0.12 else { return }
        lastShown = Date()
        // A recording session asks for a photo by the clock with a file named "take". It goes on watching if no page is found.
        if stay, trigger == .tap, (try? FileManager.default.removeItem(at: outputURL.appendingPathComponent("take"))) != nil {
            setWaiting(false)
            DispatchQueue.main.async {
                self.force = true
                DispatchQueue.main.asyncAfter(deadline: .now() + 4) { if self.force, !self.asked { self.goBack(Self.needPage) } }
            }
            return
        }
        if !tips.isEmpty {
            DispatchQueue.main.async {
                self.lastHand = Date()
            }
        }
        let working = lowHand.repeated(now), edge = edgeTip.repeated(now), lastEdge = edgeTip.last
        var image = CIImage(cvPixelBuffer: pixels)
        let whole = image.extent
        for tip in tips where trigger == .tap {   // a dot on the fingertip shows that the hand is being followed
            let at = CIVector(x: tip.p.x * whole.width, y: tip.p.y * whole.height), r = whole.width / 70
            if let dot = CIFilter(name: "CIRadialGradient", parameters: ["inputCenter": at, "inputRadius0": r, "inputRadius1": r + 2,
                "inputColor0": CIColor(red: 1, green: 0.2, blue: 0.6), "inputColor1": CIColor.clear])?.outputImage { image = dot.composited(over: image).cropped(to: whole) }
        }
        let shown = ciContext.createCGImage(image, from: whole)
        DispatchQueue.main.async {
            self.picture.layer?.contents = shown
            if deskView { self.frameAdvice(now, working: working, edge: edge, lastEdge: lastEdge) }
        }
    }

    // Settle the previous request against its own frames before starting the new one.
    // This never applies an old tap to a later page or saves two photos for one receipt.
    private func startCheck(_ gesture: Gesture, at now: Double) {
        if asked { endGesture() }
        (asked, tapTime, steadySince) = (true, now, nil)
        (best, lastScore, lastWhy, refusal) = (nil, 0, "no_frame", Self.needPage)
        switch gesture {
        case .tap(let p): tapSpot = p
        case .drag(let a, let b): (tapSpot, slideEnd) = (a, b)
        case .palm: break
        }
        tapState("Checking")
        advice.stringValue = "Move your hand away so I can see the page."
        DispatchQueue.main.asyncAfter(deadline: .now() + 5) {
            if self.asked, !self.done, self.tapTime == now { self.endGesture() }
        }
    }

    /// Every so often, finds the page without disturbing anything or saving anything, so taps are judged by where it is now.
    private func findPage(_ pixels: CVPixelBuffer, _ now: Double) {
        lock.lock(); let news = found; found = nil; lock.unlock()
        if let news, news.at == placed {
            if news.sideways { sideways.toggle(); place = nil; placed = -100; taps.startOver(); return }
            place = news.place
            gap = news.gap
            if place != nil { (turned, turnedKnown) = (news.turned, true) }
        }
        let interval: Double = stay || deskView ? 3 : (place != nil ? 25 : 5)
        guard now - placed > interval else { return }
        lock.lock(); let busy = finding; lock.unlock()
        guard !busy else { return }   // don't queue up copies while Vision is busy
        placed = now
        let live = CIImage(cvPixelBuffer: pixels)
        guard let copy = ciContext.createCGImage(live, from: live.extent) else { return }
        lock.lock(); finding = true; let calm = waitingForTap && now - handAt >= 3 && now - aheadAt >= (ahead ?? .infinity) && handTime >= min(10, (ahead ?? 0) / 5); lock.unlock()
        let usual = usual
        finder.async {
            let raw = CIImage(cgImage: copy), image = self.finderEvener.even(raw, width: raw.extent.width).map { CIImage(cvPixelBuffer: $0) } ?? raw
            var seen = look(at: image, turned: usual, raw: raw), place: PagePlace?, gap = false
            let turn = liesSideways(image, seen, raw: raw)
            if !turn {
                let page = outline(seen, tap: nil).page, status = Self.viewOf(seen, page)
                DispatchQueue.main.async { self.setView(status, at: now, missing: page == nil) }
                if let page {
                    let all = seen.upright.extent, near = seen.flipped ? all.maxY - page.crop.maxY : page.crop.minY - all.minY
                    gap = near > max(page.crop.width * 0.04, penReach * all.height)   // farther than a tap may miss the page by
                    if calm { self.readAhead(seen, page, raw: raw, at: now) }
                    seen.crop = page.crop; place = PagePlace(seen, raw: raw)
                }
            }
            self.lock.lock(); self.found = (place, seen.flipped, turn, gap, now); self.finding = false; self.lock.unlock()
        }
    }

    /// With --ahead: the hand has left the page and there is new writing, so a picture is kept for the coach to read before anybody asks.
    /// Nothing is said or shown. A dark shirt with light printing has an outline and writing too, so the picture must also be mostly plain paper.
    /// A tap isn't held to that: refusing a real page would be worse there.
    private func readAhead(_ seen: Look, _ page: PageOutline, raw: CIImage, at now: Double) {
        guard !seen.pointing, !seen.mayClear, seen.text.contains(where: { page.crop.intersects($0) }) else { return }
        let plain = plainness(page, in: seen, raw: raw)
        guard plain >= 0.7 else { note(String(format: "read ahead refused %.3f plain_%.2f", now, plain)); return }
        guard let shown = ciContext.createCGImage(seen.upright, from: seen.upright.extent),
              let copy = Self.pageCopy(shown, extent: seen.upright.extent, page: page) else { return }
        let paper = copy.cropped(to: page.crop.integral)
        lock.lock(); aheadAt = now; lock.unlock()
        if case .nothing = aheadMemory.compare(paper) {
            lock.lock(); if aheadAt == now, let ahead { aheadAt = now - ahead + min(ahead, 15) }; lock.unlock()   // look again soon, but not every time: comparing is work
            return
        }
        lock.lock(); handTime = 0; lock.unlock()
        aheadCount += 1
        let file = aheadFolder.appendingPathComponent("\(aheadCount).jpg"), zoom = max(1, min(2, 2400 / max(paper.extent.width, paper.extent.height)))
        do {
            try aheadMemory.remember(paper)
            try writeJPEG(paper.applyingFilter("CILanczosScaleTransform", parameters: ["inputScale": zoom]), to: file)
            try "\(file.path)\nread ahead: nobody asked for a check, so say nothing".write(to: aheadFolder.appendingPathComponent("\(aheadCount).txt"), atomically: true, encoding: .utf8)
            note("read ahead \(now) \(aheadCount)")
        } catch { note("read ahead failed") }   // a check still works without it
    }

    func captureOutput(_ o: AVCaptureOutput, didOutput buffer: CMSampleBuffer, from c: AVCaptureConnection) {
        if let pixels = CMSampleBufferGetImageBuffer(buffer) { frame(pixels, fingers: fingertips) }
    }

    func frame(_ camera: CVPixelBuffer, fingers: (CVPixelBuffer) -> [Tip]) {
        let pixels = turner.ready(camera, sideways: sideways)
        lock.lock(); let waiting = waitingForTap; lock.unlock()
        if waiting || (aim != nil && gestureTime != nil) { return watchForTap(pixels, fingers, waiting: waiting) }
        guard Date().timeIntervalSince(lastLook) > 0.15 else { return }
        checkPage(pixels, fingers)
    }

    private func checkPage(_ pixels: CVPixelBuffer, _ fingers: (CVPixelBuffer) -> [Tip]) {
        let now = ProcessInfo.processInfo.systemUptime
        lastLook = Date()
        inspect(CIImage(cvPixelBuffer: pixels), now, aim, usual, gestureTime, queued: false) { fingers(pixels) }
    }

    // Keep at most one owned frame in flight. Drop page samples, not fingertip samples, if OCR is slow.
    private func readWhileWatching(_ pixels: CVPixelBuffer, _ tips: [Tip], first: Bool) {
        guard first || Date().timeIntervalSince(lastLook) > 0.15 else { return }
        // Give a direct gesture its receipt before even copying the frame. Never block capture on a busy UI.
        guard receiptDelivered.wait(timeout: first ? .now() + .milliseconds(33) : .now()) == .success,
              readerFree.wait(timeout: .now()) == .success else { return }
        let raw = CIImage(cvPixelBuffer: pixels), now = ProcessInfo.processInfo.systemUptime
        guard let copy = ciContext.createCGImage(raw, from: raw.extent, format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!, deferred: false) else {
            readerFree.signal(); return
        }
        lastLook = Date()
        // FIFO behind receivedTap/startCheck on main, even for a drag resolved in one frame.
        DispatchQueue.main.async { [aim, usual, gestureTime] in
            guard self.asked, self.tapTime == gestureTime else { self.readerFree.signal(); return }
            self.reader.async {
                self.inspect(CIImage(cgImage: copy), now, aim, usual, gestureTime, queued: true) { tips }
                self.readerFree.signal()
            }
        }
    }

    private func inspect(_ raw: CIImage, _ now: Double, _ aim: CGPoint?, _ turned: Bool?, _ gesture: Double?, queued: Bool, fingers: () -> [Tip]) {
        let light = queued ? readerEvener : evener
        let image = light.even(raw, width: raw.extent.width).map { CIImage(cvPixelBuffer: $0) } ?? raw, size = image.extent.size
        var seen = look(at: image, tap: aim.map { CGPoint(x: $0.x * size.width, y: $0.y * size.height) }, turned: turned, raw: raw)
        if !queued, !deskView, aim == nil, ProcessInfo.processInfo.systemUptime - triedTurning > 2 {
            triedTurning = ProcessInfo.processInfo.systemUptime
            if liesSideways(image, seen, raw: raw) { sideways.toggle(); return }
        }
        // Tap and outline use upright pixels. No local brightness test: the finger may have landed in shade.
        func upright(_ p: CGPoint) -> CGPoint {
            CGPoint(x: (seen.flipped ? 1 - p.x : p.x) * size.width, y: (seen.flipped ? 1 - p.y : p.y) * size.height)
        }
        let spot = aim.map(upright), result = outline(seen, tap: spot), status = Self.viewOf(seen, result.page)
        let shown = ciContext.createCGImage(seen.upright, from: seen.upright.extent, format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!, deferred: false)
        var candidate: Candidate?, why = result.why, message = status
        if let page = result.page {
            seen.crop = page.crop
            if !queued, let found = PagePlace(seen, raw: raw) { (self.turned, self.turnedKnown, place, placed) = (seen.flipped, true, found, now) }
            let finger = max(page.crop.width * 0.04, penReach * size.height)
            let edge = page.shape.copy(strokingWithWidth: 2 * finger, lineCap: .round, lineJoin: .round, miterLimit: 1)
            if let spot, !page.shape.contains(spot), !edge.contains(spot) {
                (why, message) = ("beside", "That looked like a tap beside the page. Double-tap the line you want me to check.")
            } else if let shown, let owned = Self.pageCopy(shown, extent: seen.upright.extent, page: page) {
                let hand = fingers().contains { $0.sure > 0.35 && page.shape.contains(upright($0.p)) }
                seen.pointing = seen.pointing || hand
                seen.upright = owned
                candidate = Candidate(seen: seen, score: page.score, why: page.why, at: now)
            } else { (why, message) = ("copy", "I couldn't copy that page. Please try again.") }
        }
        DispatchQueue.main.async {
            self.setView(status, at: now, missing: result.page == nil)
            self.update(candidate, shown, gesture: gesture, why: why, score: result.page?.score ?? 0, message: message)
        }
    }

    // Keep the coordinate system used by the tap ring and drag band. All pixels outside the outline are white,
    // including in the close-up and the small page retained for comparison by finish().
    private static func pageCopy(_ frame: CGImage, extent: CGRect, page: PageOutline) -> CIImage? {
        let crop = page.crop.integral
        guard !crop.isEmpty, extent.contains(crop), !page.shape.isEmpty,
              let ctx = CGContext(data: nil, width: Int(crop.width), height: Int(crop.height), bitsPerComponent: 8, bytesPerRow: 0,
                                  space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return nil }
        ctx.translateBy(x: -crop.minX, y: -crop.minY)
        ctx.setFillColor(CGColor(gray: 1, alpha: 1)); ctx.fill(crop)
        ctx.saveGState(); ctx.addPath(page.shape); ctx.clip(); ctx.draw(frame, in: extent); ctx.restoreGState()
        // The page's own dark rim would pass for writing when two photos are compared.
        ctx.addPath(page.shape); ctx.setStrokeColor(CGColor(gray: 1, alpha: 1)); ctx.setLineWidth(12); ctx.strokePath()
        guard let copy = ctx.makeImage() else { return nil }
        return CIImage(cgImage: copy).transformed(by: CGAffineTransform(translationX: crop.minX, y: crop.minY))
            .composited(over: CIImage(color: .white).cropped(to: extent))
    }

    private static func viewOf(_ seen: Look, _ page: PageOutline?) -> String {
        guard let page else {
            if let problem = seen.problem, problem.contains("face") || problem.contains("dark") { return problem }
            return needPage
        }
        let frame = seen.upright.extent
        // The window shows the raw camera image, not the rotated page used by OCR.
        let bottomGap = seen.flipped ? frame.maxY - page.crop.maxY : page.crop.minY - frame.minY
        let rawBottomCut = seen.flipped ? "The top of your page is cut off." : "The bottom of your writing is cut off."
        if deskView, bottomGap <= frame.height * 0.01 || seen.problem?.hasPrefix(rawBottomCut) == true { return bottom }
        if let problem = seen.problem, problem.contains("cut off") { return problem }
        if !seen.upright.extent.insetBy(dx: 1, dy: 1).contains(page.crop) { return "Part of your page may be out of view. Move it until all its edges show." }
        return "whole"
    }

    private func setView(_ status: String, at time: Double, missing: Bool) {
        guard time >= viewTime else { return }   // ignore stale finder results
        (viewTime, outlineStatus) = (time, status)
        missingSince = missing ? (missingSince ?? time) : nil
        lock.lock(); let waiting = waitingForTap; lock.unlock()
        if !waiting || warned == 0 { publishView(status) }
    }

    // Capture resumes while Facet checks the saved shot. Read the coach's stage only
    // when about to speak, at most once a second. Facet expires unanswered shots after 240 s.
    /// Reading takes a while. One word halfway, so the silence doesn't feel like she left.
    private func keepCompany(_ number: Int) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 20) {
            guard self.checkingShot?.number == number, !self.asked, !self.voice.sayingWords,
                  self.coachBusy(ProcessInfo.processInfo.systemUptime) else { return }
            self.voice.say(Talk.wait.next())
        }
    }

    private func coachBusy(_ now: Double) -> Bool {
        guard let shot = checkingShot else { return false }
        if now - shot.sent >= 240 { checkingShot = nil; return false }
        if now < nextCheckPoll { return true }
        nextCheckPoll = now + 1
        if let bytes = try? Data(contentsOf: data.appendingPathComponent("checking.json")),
           let object = try? JSONSerialization.jsonObject(with: bytes), let live = object as? [String: Any],
           live["shot"] as? String == "\(outputURL.lastPathComponent)/\(shot.number)" {
            if live["stage"] as? String != "done" { return true }
        } else { return true }
        checkingShot = nil
        return false
    }

    // Main thread, at preview rate. Only a fresh whole outline can clear a warning.
    private func frameAdvice(_ now: Double, working: Bool, edge: Bool, lastEdge: Double) {
        lock.lock(); let waiting = waitingForTap; lock.unlock()
        guard waiting, !asked, !done else { return }
        let setup = practice != nil && Date() < voice.framingDeadline
        if practice != nil, !startedPracticeSetup { return }   // let the introduction go first
        let missing = missingSince.map { now - $0 >= 3 && working } ?? false
        let setupProblem = setup && viewTime > 0 && outlineStatus != "whole"
        let level = edge ? 2 : (outlineStatus == Self.bottom || missing || setupProblem ? 1 : 0)
        if level > 0 {
            let reason = edge ? "Fingertips at bottom edge. " : "Page not in view. "
            let otherEdge = setupProblem && missingSince == nil && outlineStatus != Self.bottom && !edge
            let text = otherEdge ? outlineStatus : (outlineStatus == Self.bottom ? Self.bottom : reason + Self.movePage)
            advice.stringValue = text
            publishView(text)
            // Only the window shows this while somebody works: the page matters when they ask for a check, and then a refusal says why.
            if level > warned || now - lastWarning >= 60 {
                guard !voice.sayingWords, !coachBusy(now) else { return }   // retry after the introduction
                if setup { voice.say(otherEdge ? outlineStatus : Self.movePage, now: true); note("said framing") }
                (warned, lastWarning) = (max(warned, level), now)
                note("framing \(now) \(level)")
            }
            warningText = text
        } else if outlineStatus == "whole", viewTime > lastEdge {
            if warned > 0 {
                guard !voice.sayingWords, !coachBusy(now) else { return }
                advice.stringValue = Self.recovered
                if setup { voice.say(Talk.found.next(), now: true); note("said framing") }
                note("framing \(now) 0")
            }
            (warned, warningText) = (0, "")
            publishView("whole")
            if setup { voice.framingDeadline = .distantPast }
        } else if warned > 0 { advice.stringValue = warningText }
    }

    private func publishView(_ status: String) {
        guard stay else { return }
        guard view != status else { return }
        do { try (status + "\n").write(to: outputURL.appendingPathComponent("view.txt"), atomically: true, encoding: .utf8); view = status }
        catch { fail("could not write view.txt") }
    }

    private func update(_ candidate: Candidate?, _ shown: CGImage?, gesture: Double?, why: String, score: Double, message: String) {
        lock.lock(); let waiting = waitingForTap; lock.unlock()
        guard !done, !waiting, gesture == (asked ? tapTime : nil) else { return }
        picture.layer?.contents = shown
        if asked {
            (lastWhy, lastScore, refusal) = (why, score, message)
            if candidate != nil, best == nil { voice.say((slideEnd != nil ? Talk.part : .check).next(), now: true) }   // not before a page was really there
            if let candidate, best.map({ Self.prefer(candidate, to: $0) }) ?? true { best = candidate }
        }
        guard let seen = candidate?.seen else {
            steadySince = nil
            if !asked { advice.stringValue = message; voice.say(message) }
            return
        }
        if force { if asked { endGesture() } else { take(seen) }; return }
        if asked, seen.pointing || seen.mayClear { steadySince = nil; return }
        // No need to wait for a steadier page when it is whole and the tap itself lies on readable writing.
        if asked, let spot = tapSpot, slideEnd == nil, message == "whole", seen.problem == nil {
            let size = seen.upright.extent.size
            let p = CGPoint(x: (seen.flipped ? 1 - spot.x : spot.x) * size.width, y: (seen.flipped ? 1 - spot.y : spot.y) * size.height)
            if seen.text.contains(where: { seen.crop.contains($0) && $0.contains(p) }) { best = candidate; return endGesture() }
        }
        if !asked, let p = seen.problem {
            steadySince = nil
            if p != problem { (problem, problemSince) = (p, Date()) }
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
        if Date().timeIntervalSince(steadySince!) > (seen.pointing ? 2.5 : asked ? 0.35 : 1.2) {
            if asked { endGesture() } else { take(seen) }
        }
    }

    private static func prefer(_ a: Candidate, to b: Candidate) -> Bool {
        if a.seen.pointing != b.seen.pointing { return !a.seen.pointing }
        if a.seen.mayClear != b.seen.mayClear { return !a.seen.mayClear }
        if a.score != b.score { return a.score > b.score }
        return a.seen.score > b.seen.score
    }

    private func endGesture() {
        guard asked, !done else { return }
        decisionTime = ProcessInfo.processInfo.systemUptime
        if let best { return take(best.seen) }
        logDecision("refused")
        // Out loud, because they look at the paper and not at the window. But a finger at the laptop's edge with no page there was no tap.
        if deskView, let spot = tapSpot, spot.y < Self.laptop { note("silent refusal") } else { voice.say(lastWhy == "beside" ? Talk.beside.next() : refusal == Self.needPage ? Talk.unseen.next() : refusal, now: true) }
        if stay {
            do {
                let file = try FileHandle(forWritingTo: outputURL.appendingPathComponent("refused.txt"))
                defer { try? file.close() }
                try file.seekToEnd()
                try file.write(contentsOf: Data("\(Date().timeIntervalSince1970)\t\(refusal)\n".utf8))
            } catch { fail("could not append to refused.txt") }
        }
        tapState("Refused: " + (refusal.components(separatedBy: ". ").first ?? refusal))
        goBack(refusal)
    }

    // Uptime at recognition, chosen frame, decision; page and writing scores, last page score, chosen/last reasons, outcome.
    private func logDecision(_ decision: String) {
        guard asked else { return }
        note("gesture \(tapTime) \(best?.at ?? 0) \(decisionTime) \(best?.score ?? 0) \(best?.seen.score ?? 0) \(lastScore) \(best?.why ?? "none") \(lastWhy) \(decision)")
    }

    private func goBack(_ message: String) {
        spacePressed = false
        (asked, tapSpot, slideEnd, steadySince, force, problem) = (false, nil, nil, nil, false, "")
        best = nil
        advice.stringValue = message
        lock.lock(); if latestGesture == tapTime { waitingForTap = true }; lock.unlock()
        let previous = tapTime
        DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
            if !self.asked, self.tapTime == previous, self.banner.stringValue != "Got your tap" { self.tapState("Watching") }
        }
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
            let page = seen.crop
            func inside(_ p: CGPoint) -> CGPoint { CGPoint(x: min(max(p.x, page.minX + 1), page.maxX - 1), y: min(max(p.y, page.minY + 1), page.maxY - 1)) }
            // A tap keeps its place, also just off the page. Moved to the nearest corner, it would mark another problem.
            (seen.tap, seen.slide) = slideEnd.map { (inside(place(spot)), inside(place($0))) } ?? (place(spot), nil)
            if slideEnd != nil, wish.selectedSegment > 0 { seen.wish = wishes[wish.selectedSegment] }
        }
        seen.all = asked && tapSpot == nil
        let how = "taken by: \(!asked ? "the Space bar" : tapSpot == nil ? "a raised palm" : slideEnd == nil ? "a double tap" : "a drag")"
        if stay {
            count += 1
            lastHand = Date()
            let sent = finish(seen, to: outputURL.appendingPathComponent("\(count).jpg"))
            if ahead != nil, !seen.pointing { try? aheadMemory.remember(seen.upright.cropped(to: seen.crop)) }   // this will be read now
            var note = sent.note + "\n" + how
            if asked { note += "\ntapped at: \(Date().timeIntervalSince1970 - (ProcessInfo.processInfo.systemUptime - tapTime))" }
            let again = sameSpot(seen, sent.newInk, otherPage: sent.otherPage)
            if let again { note += "\n" + again }
            if asked {
                checkingShot = (count, ProcessInfo.processInfo.systemUptime)
                keepCompany(count)
            }
            // Facet comes up at once and says the page is being read.
            if asked || spacePressed, rehearsal == nil { try? pages("--busy", !asked ? "key" : tapSpot == nil ? "palm" : slideEnd == nil ? "tap" : "drag", outputURL.appendingPathComponent("\(count).jpg").path) }
            // The note comes last, so whoever waits for it finds the photo complete.
            do { try note.write(to: outputURL.appendingPathComponent("\(count).txt"), atomically: true, encoding: .utf8) } catch { fail("could not write in \(outputURL.path)") }
            logDecision("saved")
            wish.selectedSegment = 0
            tapState("Saved")
            return goBack("Saved: number \(count). \(Self.instruction)")
        }
        done = true
        session.stopRunning()
        advice.stringValue = "Got it."
        // After a tap Ava has already answered, and more talk would only delay the check.
        if !asked { voice.say(seen.pointing ? "Got it. I'll look where you're pointing." : "Got it.", now: true) }
        print(finish(seen, to: outputURL).note)
        logDecision("saved")
        tapState("Saved")
        if tapMode { print(how) }
        fflush(stdout)
        func leave() { if !voice.speaking { exit(0) }; DispatchQueue.main.asyncAfter(deadline: .now() + 0.2, execute: leave) }
        DispatchQueue.main.asyncAfter(deadline: .now() + (asked ? 0.1 : 0.6), execute: leave)
    }
}
