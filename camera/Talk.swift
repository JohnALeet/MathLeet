import Foundation

/// What Ava says when it would otherwise be the same words every time.
/// She likes the math, is patient, and is dry about herself: she's a voice looking through a laptop. Never about the student (REQ-505).
/// Every line says only what is true at that moment. She hasn't judged anything yet, so none hints at the result.
enum Talk: String, CaseIterable {
    case check, part, beside, unseen, wait, hello, found

    var lines: [String] {
        switch self {
        case .check: return [
            "Okay. Checking your page.", "Ooh, let's see what you've got.", "On it. Give me a moment with this one.",
            "Got it. Let me get my glasses. Kidding, I'm a camera.", "All right, let me follow your thinking.",
            "Nice, math. My favorite.", "I heard that. Reading now.", "Okay, line by line. Here I go.",
            "Hang on, I want to read this properly.", "Let's have a look, shall we?", "Good timing. I was getting bored.",
            "Mmm, symbols. Give me a second.",
            "I'm curious. Let's see.", "Math. My kind of paperwork.", "I'd lean closer if I could. Reading.",
            "Let me trace it through.", "Okay, I'm looking.", "Let me see how that goes."]
        case .part: return [
            "Okay, that part.", "Just that bit? You got it.", "Zooming in on that piece.", "Ah, that one. Let me look.",
            "Right there. Got it.", "Okay, only that part. I'll ignore the rest."]
        case .beside: return [
            "I felt that tap, but to me it landed off the page. Try the line once more?",
            "Hmm, I lost track of the edge of your page. Tap that line again for me?",
            "I caught the tap, but not the line. That's on me. One more time?",
            "That looked like the desk from here, and I don't check desks. Tap the line again?"]
        case .unseen: return [
            "I caught your tap, but I can't find the page. Can you show me all its edges?",
            "I heard you, but I've lost the paper. Show me the whole page?",
            "Tap received, page missing. Slide it back where I can see it?",
            "I know you tapped. I just can't see any paper. Can you move it into view?"]
        case .wait: return [
            "Still reading. I'd rather be right than fast.", "Still with you. Just being careful.",
            "Not done yet. I'm going over it properly.", "Bear with me, I'm on the small symbols.",
            "Still here. This one deserves a proper look."]
        case .hello: return [   // followed by how to ask for a check
            "Hi, it's Ava. I'm in the laptop, as usual.", "Hey. I was hoping for some math today.",
            "Hello again. You bring the pencil, I'll bring the opinions.", "Hi there. Shall we?",
            "Hey, it's Ava. My pencil is strictly imaginary, so you write."]
        case .found: return [
            "That's good, I can see your page now.", "There it is. Hello, page.", "Much better. I can see all of it.",
            "Perfect, there's the page."]
        }
    }

    private static var decks: [Talk: [String]] = [:], last: [Talk: String] = [:]   // main thread only
    /// Goes through all of them in a random order before any comes back, and never the same one twice in a row.
    func next() -> String {
        var deck = Self.decks[self] ?? []
        if deck.isEmpty {
            deck = lines.shuffled()
            if deck.last == Self.last[self] { deck.swapAt(0, deck.count - 1) }
        }
        let line = deck.removeLast()
        (Self.decks[self], Self.last[self]) = (deck, line)
        return line
    }
}
