// Films what the camera sees while Ava asks for one gesture after another, so every movement in the film has a name.
// Ava's rules: one short request at a time; a soft sound means "go", and never before she has finished talking; the same quiet time after
// every "go", whether or not the gesture was seen; a rest and a title before each part; no answers during practice, because hearing
// "I missed that" would change how the person taps. Space pauses (after a click in the window). Closing the window keeps the film so far.
import AppKit
import AVFoundation

final class Practice: NSObject, AVCaptureFileOutputRecordingDelegate {
    /// What should be seen (tap, drag, none, or a hand shape being tried out), what to say, and how long to wait after "go".
    typealias Step = (want: String, say: String, wait: Double)
    static let parts = stressTest ? stress : shortPractice ? tapsOnly : everything
    /// About seven minutes, for the double tap alone. Each kind comes in more than one part, so rules tuned on some parts can be checked on the others.
    private static let tapsOnly: [(title: String, steps: [Step])] = [
        ("Your notebook. Double tap once at each sound", round + [("tap", "Very top edge of the page.", 4), ("tap", "Your usual way.", 4)]),
        ("Just write. No tapping", [("none", "Write math the way you normally do, until I speak again.", 40), ("none", "Cross something out.", 6), ("none", "Follow a line with your finger.", 7), ("none", "Rest both hands on the page.", 6)]),
        ("Pen in your hand", pen),
        ("Your yellow pad. Switch now", [("light", "Put a clean page in front of you.", 9)] + round),
        ("Write again. No tapping", [("none", "Write some more, quickly this time.", 35), ("none", "Pick up a different pen.", 6), ("none", "Turn the page, then turn it back.", 8), ("none", "Scratch your wrist, then rest your hand.", 7)]),
        ("Pen in your hand, last time", pen),
    ]
    /// What has gone wrong in real sessions, about fourteen minutes. "two" double taps must both count. "laptop" is a none on the computer itself.
    private static let stress: [(title: String, steps: [Step])] = [
        ("Your hands on the laptop. No tapping on the page", [
            ("laptop", "Move the pointer around on the trackpad.", 8), ("laptop", "Scroll with two fingers.", 8), ("laptop", "Click the trackpad four times, over this window's picture.", 8),
            ("laptop", "Double click, over the picture.", 6), ("laptop", "Type letters for a while. Not the space bar.", 9),
            ("laptop", "Rest your fingers on the trackpad. Don't move them.", 7), ("laptop", "Drum your fingers beside the trackpad.", 7), ("laptop", "Rest your wrists on the laptop's edge.", 7)]),
        ("From the laptop to the page", [
            ("tap", "Move the pointer, then double tap your page.", 7), ("tap", "Type a few letters, then double tap your page.", 7), ("tap", "Scroll, then double tap the bottom of your page.", 7),
            ("tap", "One hand on the trackpad. Double tap the page with the other.", 7), ("laptop", "Reach over the page to the trackpad, and move the pointer.", 7), ("laptop", "Reach over the page again, and click.", 7)]),
        ("Hard double taps", [
            ("tap", "Middle of the page.", 5), ("tap", "The very bottom edge.", 5), ("tap", "Bottom left corner.", 5), ("tap", "Bottom right corner.", 5), ("tap", "The very top edge.", 5),
            ("tap", "The other page.", 5), ("tap", "As fast as you can.", 5), ("tap", "Slow.", 5), ("tap", "So gentle that you barely lift.", 5), ("tap", "Other hand.", 5),
            ("tap", "Leave your finger on the page afterward.", 6), ("tap", "Come in fast, double tap, and leave fast.", 5), ("two", "Double tap. Wait two seconds. Double tap again.", 8), ("two", "The same again, on two different lines.", 8)]),
        ("Write, and tap when you're told", [
            ("tap", "Hold your pen, and tap with your finger.", 5), ("tap", "Pen in hand, near the bottom.", 5), ("tap", "Write one line, then double tap it straight away.", 16),
            ("tap", "Write another, and double tap that one.", 16), ("tap", "Write one more, put the pen down, and double tap.", 18)]),
        ("Ordinary work. No double taps at all", [
            ("none", "Write math the way you normally do, until I speak again.", 45), ("none", "Write fast.", 20), ("none", "Dot some i's, and draw equals signs and minus signs.", 10), ("none", "Write a row of dots with your pen.", 7),
            ("none", "Cross something out.", 6), ("none", "Erase something, or pretend to.", 8), ("none", "Follow a line with your finger.", 7), ("none", "Point at three things, one after another.", 8), ("none", "Count four lines, touching each one.", 8),
            ("none", "Tap only once.", 5), ("none", "Tap the pen on the page while you think.", 7), ("none", "Drum your fingers on the page.", 7), ("none", "Hover over the page without touching it.", 6),
            ("none", "Rest both hands on the page.", 6), ("none", "Slide the page up a little, then back.", 7), ("none", "Turn the page, then turn it back.", 8), ("none", "Take a sip, or scratch your head.", 7), ("none", "Hands off. Do nothing.", 8)]),
        ("The page in awkward places", [
            ("light", "Slide the page toward you, until its bottom edge is out of the picture.", 8), ("tap", "Double tap the middle.", 5), ("tap", "Double tap low on the page.", 5), ("none", "Write one line.", 12),
            ("light", "Put it back. Now turn it a little to one side.", 8), ("tap", "Double tap.", 5), ("light", "Straighten it. Lay your pen across the page.", 7), ("tap", "Double tap.", 5),
            ("tap", "Cover half the page with one hand. Double tap with the other.", 7)]),
        ("The yellow pad. Switch now", [
            ("light", "Put a clean page in front of you.", 10), ("tap", "Middle.", 5), ("tap", "Bottom edge.", 5), ("tap", "Gentle.", 5), ("none", "Write one line.", 12), ("tap", "Double tap that line.", 5),
            ("laptop", "Use the trackpad for a moment.", 7), ("tap", "Double tap the page.", 5),
            ("light", "Take all the paper away.", 8), ("none", "Double tap the bare desk.", 6)]),
    ]
    private static let round: [Step] = [("tap", "Middle of the page.", 4), ("tap", "Same spot again.", 4), ("tap", "Near the top.", 4), ("tap", "Near the bottom.", 4), ("tap", "Left side.", 4), ("tap", "Right side.", 4),
                                        ("tap", "Quick.", 4), ("tap", "Slow.", 4), ("tap", "Gentle.", 4), ("tap", "Other hand.", 5)]
    private static let pen: [Step] = [("tap", "Hold your pen, and tap with your finger.", 5), ("tap", "Again, near the top.", 4), ("tap", "Write one line, then double tap it.", 14), ("tap", "Write another, and double tap it straight away.", 14)]
    private static let everything: [(title: String, steps: [Step])] = [
        ("Your usual double tap", [
            ("tap", "Double tap any problem.", 5), ("tap", "Same spot again.", 5), ("tap", "Same spot, once more.", 5),
            ("tap", "A different problem.", 5), ("tap", "Same spot again.", 5), ("tap", "The other page.", 5), ("tap", "Same spot again.", 5),
            ("tap", "Near the top of the page.", 5), ("tap", "Near the bottom.", 5), ("tap", "Use your other hand.", 5), ("tap", "Other hand again, on the other page.", 5)]),
        ("Gentle taps, and the pen", [
            ("tap", "A gentle double tap. Barely lift.", 5), ("tap", "Gentle, on the other page.", 5), ("tap", "Gentle, and leave your finger there.", 5), ("tap", "Gentle and quick.", 5),
            ("tap", "Slow and gentle.", 5), ("tap", "Pick up your pen. Double tap with its tip.", 6), ("tap", "Pen, same spot again.", 5), ("tap", "Pen, on the other page.", 5),
            ("tap", "Pen, very gently.", 5), ("tap", "Hold the pen, but tap with your finger.", 5)]),
        ("Slides. Double tap, slide, then hold still for two seconds", [
            ("drag", "Slide right, along a line.", 7), ("drag", "Again, on a short equation.", 7), ("drag", "Slide left, along a line.", 7), ("drag", "Slide left again, on the other page.", 7),
            ("drag", "Slide down the margin.", 7), ("drag", "Slide down again, three or four lines.", 7), ("drag", "Slide right, slowly.", 8), ("drag", "Slide right, quickly.", 6),
            ("drag", "With your pen, slide right.", 7), ("drag", "With your other hand, slide right.", 7)]),
        ("Hand shapes. Make the shape, and hold it for two seconds", [
            ("palm", "A flat palm, raised to the camera.", 5), ("palm", "A flat palm, with your other hand.", 5), ("palm", "A flat palm, above the page.", 5),
            ("two", "Rest two fingers on a line.", 5), ("two", "Two fingers, on the other page.", 5), ("two", "Two fingers, with your other hand.", 5),
            ("point", "Point at one line.", 5), ("point", "Point at a different line.", 5), ("point", "Point with your pen.", 5),
            ("thumb", "Thumbs up, to the camera.", 5), ("thumb", "Thumbs up, with your other hand.", 5), ("thumb", "Thumbs up, above the page.", 5)]),
        ("Ordinary work. No gestures at all", [
            ("none", "Write math, the way you normally do, until I speak again.", 60), ("none", "Read it back, following with your finger.", 12), ("none", "Point at three things, one after another.", 10),
            ("none", "Erase something, or cross it out.", 10), ("none", "Drum your fingers beside the page.", 7), ("none", "Rest both hands on the page.", 7), ("none", "Take a sip, or scratch your head.", 8),
            ("none", "Type for a moment.", 8), ("none", "Turn the page, then turn it back.", 9), ("none", "Write some more, quickly this time.", 35)]),
        ("Moving around", [
            ("tap", "Lean in close, and double tap.", 6), ("tap", "Sit back, and double tap.", 6), ("tap", "Turn the notebook a little, and double tap.", 8), ("tap", "Turn it the other way, and double tap.", 8),
            ("tap", "Push it away from you, and double tap.", 8), ("tap", "Pull it close, and double tap.", 8), ("tap", "Put it back. Write one line, and double tap it straight away.", 16),
            ("tap", "Write another line, and double tap it with the pen.", 16)]),
        ("Different light. Turn off your brightest light now", [
            ("light", "I'll wait while you do that, and sit back down.", 25), ("tap", "Double tap.", 5), ("tap", "Gently.", 5), ("tap", "With your pen.", 6), ("drag", "Slide right, and hold.", 7), ("none", "Write one line.", 12), ("palm", "Raise your palm to the camera.", 5),
            ("light", "Now light from one side only. A lamp, a window, or your phone. Take your time.", 30), ("tap", "Double tap.", 5), ("tap", "Gently.", 5), ("tap", "On the side in shadow.", 5), ("drag", "Slide right, and hold.", 7), ("none", "Write one line.", 12), ("palm", "Raise your palm to the camera.", 5),
            ("light", "Now as dark as you would ever work in. Sit back down when it's done.", 30), ("tap", "Double tap.", 5), ("tap", "Gently.", 5), ("tap", "On the other page.", 5), ("drag", "Slide right, and hold.", 7), ("palm", "Raise your palm to the camera.", 5),
            ("light", "All the lights back on. Then tip the page until it shines.", 30), ("tap", "Double tap the shiny part.", 5), ("tap", "Double tap somewhere else.", 5)]),
        ("The last part. Make it hard for me", [
            ("light", "Lay the notebook flat again.", 7), ("tap", "Double tap as fast as you can.", 5), ("tap", "Double tap with two fingers together.", 5), ("tap", "Cover half the page with one hand, and double tap with the other.", 6),
            ("tap", "Double tap while you look away.", 5), ("tap", "Double tap at the very edge of the page.", 5), ("none", "Tap only once.", 5), ("none", "Tap five or six times, like you're thinking.", 6),
            ("none", "Hover over the page, without touching.", 6), ("tap", "Double tap, your usual way.", 5), ("tap", "Last one. Your usual way.", 5)]),
    ]
    private let film: AVCaptureMovieFileOutput, url: URL, director: Director
    var pace = 1.0
    private var paused = false, over = false, sound = NSSound(named: "Tink")

    init(film: AVCaptureMovieFileOutput, to url: URL, director: Director) { (self.film, self.url, self.director) = (film, url, director) }

    func start() {
        director.onSpace = { self.paused.toggle(); note("\(self.paused ? "paused" : "resumed") \(ProcessInfo.processInfo.systemUptime)"); if self.paused { self.director.prompt("Paused. Space to go on.") } }
        director.onClose = { self.finish() }
        after(1.5) { self.film.startRecording(to: self.url, recordingDelegate: self) }
    }
    private func after(_ seconds: Double, _ go: @escaping () -> Void) { DispatchQueue.main.asyncAfter(deadline: .now() + seconds * pace, execute: go) }
    private func finish() { guard !over else { return }; over = true; if film.isRecording { film.stopRecording() } else { exit(0) } }

    /// Says something, waits until Ava is done, then goes on. Nothing moves while paused.
    private func say(_ words: String, then next: @escaping () -> Void) {
        guard !over else { return }
        if paused { return after(0.3) { self.say(words, then: next) } }
        director.prompt(words)
        voice.say(words, now: true)
        let least = Date().addingTimeInterval(max(1, Double(words.count) * 0.035) * pace)   // long enough to read when the voice is off
        func wait() { if voice.speaking || Date() < least { after(0.1, wait) } else { next() } }
        after(0.3, wait)
    }

    func fileOutput(_ o: AVCaptureFileOutput, didStartRecordingTo url: URL, from c: [AVCaptureConnection]) { begin() }
    func begin() {
        note("film started \(ProcessInfo.processInfo.systemUptime)")
        let parts = Array(Self.parts.enumerated().dropFirst(firstPart - 1))
        say("I'm filming what this camera sees, including you. Do each thing when you hear the soft sound, then take your hand off the page. Close the window to stop at any time.") { self.play(parts[...]) }
    }

    private func play(_ left: ArraySlice<(offset: Int, element: (title: String, steps: [Step]))>) {
        guard let (n, part) = left.first else { return say("All done. Thank you.") { self.after(1) { self.finish() } } }
        after(n + 1 == firstPart ? 0.5 : 5) {
            self.say("Part \(n + 1) of \(Self.parts.count). \(part.title).") { self.after(1.5) { self.run(part.steps[...]) { self.play(left.dropFirst()) } } }
        }
    }

    private func run(_ left: ArraySlice<Step>, then next: @escaping () -> Void) {
        guard let step = left.first else { return next() }
        say(step.say) {
            note("prompt \(ProcessInfo.processInfo.systemUptime) \(step.want) \(step.say)")
            self.sound?.stop(); self.sound?.play()
            self.after(step.wait) { self.run(left.dropFirst(), then: next) }
        }
    }

    func fileOutput(_ o: AVCaptureFileOutput, didFinishRecordingTo url: URL, from c: [AVCaptureConnection], error: Error?) {
        if let error, (error as NSError).userInfo[AVErrorRecordingSuccessfullyFinishedKey] as? Bool != true { fail("the film stopped: \(error.localizedDescription)") }
        print("filmed \(url.path)")
        exit(0)
    }
}
