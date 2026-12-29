// Films what the camera sees while Ava asks for one gesture after another, so every movement in the film has a name.
// Ava's rules: one short request at a time; a soft sound means "go", and never before she has finished talking; the same quiet time after
// every "go", whether or not the gesture was seen; a rest and a title before each part; no answers during practice, because hearing
// "I missed that" would change how the person taps. Space pauses (after a click in the window). Closing the window keeps the film so far.
import AppKit
import AVFoundation

final class Practice: NSObject, AVCaptureFileOutputRecordingDelegate {
    /// What should be seen (tap, drag, none, or a hand shape being tried out), what to say, and how long to wait after "go".
    typealias Step = (want: String, say: String, wait: Double)
    static let parts: [(title: String, steps: [Step])] = [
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
