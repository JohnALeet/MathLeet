// Recognizes a double tap (a fingertip that bobs twice in one place) and a drag (a double tap that slides on, then holds still).
import CoreGraphics
import Vision

enum Gesture: Equatable { case tap(CGPoint), drag(CGPoint, CGPoint), palm }

// Keep the full excursion for gesture recognition, but only ask about paper at a visible pixel.
private func visibleContact(_ p: CGPoint) -> CGPoint {
    (-0.08..<0.004).contains(p.y) ? CGPoint(x: p.x, y: 0.004) : p
}

struct TapDetector {
    private typealias Spot = (t: Double, p: CGPoint)
    private var track: [Spot] = [], trail: [Spot] = []   // trail is longer, for light drags
    private var knuckles: [Spot] = []
    private var quietUntil = 0.0
    private(set) var restedUntil = -1.0   // the cooldown belonging to a tap that ended with a still finger
    private var spot: CGPoint?, tapped = 0.0, height: CGFloat = 0, sliding = false, certain = false   // a double tap that may still become a drag
    var undecided: Bool { spot != nil }
    var up: CGFloat?   // which way a lifted finger moves in the picture, 1 or -1, once that is known
    private static let short: CGFloat = 0.026   // the shortest slide after two clear touches
    var pointing = true   // the index finger is out in front, as when tapping; a hand that holds a pen or rests never taps
    var onPaper: ((CGPoint) -> Bool)?   // hands move above the page, too; only touches over paper count
    /// Frames were skipped, so what came before says nothing about what comes next.
    mutating func startOver() { (track, trail, knuckles, spot) = ([], [], [], nil) }

    /// Clear reversals of vertical movement, ignoring anything smaller than step.
    private func turns(_ track: [Spot], step: CGFloat) -> [(t: Double, y: CGFloat)] {
        var found: [(t: Double, y: CGFloat)] = [], low = track[0], high = track[0], going = 0
        for s in track {
            // A turn is timed from the last moment at that height, or a resting finger's jitter would date it too early.
            if s.p.y > high.p.y - 0.004 { high = (s.t, CGPoint(x: s.p.x, y: max(s.p.y, high.p.y))) }
            if s.p.y < low.p.y + 0.004 { low = (s.t, CGPoint(x: s.p.x, y: min(s.p.y, low.p.y))) }
            if going >= 0, high.p.y - s.p.y > step { found.append((high.t, high.p.y)); going = -1; low = s }
            else if going <= 0, s.p.y - low.p.y > step { found.append((low.t, low.p.y)); going = 1; high = s }
        }
        return found
    }

    // When the fingertip is clipped, require a descent, a lift, and a second descent of the
    // visible index knuckle. Both contacts must be at about the same height and x position.
    private func clippedStrike(_ seen: Tip?, at t: Double) -> CGPoint? {
        guard let seen, seen.knuckleOnly, inPicture(seen.p), knuckles.count >= 2,
              abs(knuckles.last!.p.y - knuckles[knuckles.count - 2].p.y) < 0.012 else { return nil }
        let peaks = turns(knuckles, step: 0.025)
        guard peaks.count >= 3 else { return nil }
        let (start, low, high) = (peaks[peaks.count - 3], peaks[peaks.count - 2], peaks[peaks.count - 1])
        guard start.y - low.y > 0.025, high.y - low.y > 0.025, abs(knuckles.last!.p.y - low.y) < 0.018,
              low.t - start.t > 0.04, low.t - start.t < 0.5, high.t - low.t > 0.04, high.t - low.t < 0.45,
              t - high.t > 0.04, t - high.t < 0.45 else { return nil }
        let taps = knuckles.filter { $0.t >= low.t }, xs = taps.map(\.p.x)
        guard xs.max()! - xs.min()! < 0.02, taps.indices.dropFirst().allSatisfy({ taps[$0].t - taps[$0 - 1].t < 0.14 }) else { return nil }
        return seen.p
    }

    /// Feed one fingertip per frame (fractions of the picture), or nil when no hand is seen. Returns a gesture once it is over.
    mutating func add(_ tip: CGPoint?, at t: Double, seen: Tip? = nil) -> Gesture? {
        knuckles.removeAll { t - $0.t >= 1.2 }
        if let joint = seen?.knuckle {
            if let last = knuckles.last, t - last.t > 0.2 { knuckles = [] }
            knuckles.append((t, joint))
        }
        if let drag = lightDrag(tip, at: t), pointing, case .drag(let from, _) = drag, onPaper?(from) != false {
            (spot, track, trail, quietUntil) = (nil, [], [], t + 2)
            return drag
        }
        if let spot {
            // Two clear touches somewhere else: the first pair was the hand arriving.
            if tip != nil, pointing, let touch = strikes(at: t), hypot(touch.x - spot.x, touch.y - spot.y) > 0.04, onPaper?(touch) != false {
                (self.spot, height, track, tapped, sliding, certain) = (touch, 0.03, [(t, touch)], t, false, true)
                return nil
            }
            return follow(tip, from: spot, at: t)
        }
        if t > quietUntil, let touch = clippedStrike(seen, at: t), onPaper?(touch) != false {
            // Without a fingertip there is no observed slide origin. Report only a tap.
            (track, trail, knuckles, quietUntil) = ([], [], [], t + 2)
            return .tap(touch)
        }
        if t > quietUntil, tip != nil, pointing, let touch = strikes(at: t) {
            (spot, height, track, tapped, sliding, certain) = (touch, 0.03, [(t, touch)], t, false, true)
            if onPaper?(touch) == false { (spot, quietUntil) = (nil, t + 0.3) }
            return nil
        }
        guard let tip else { if let last = track.last, t - last.t > 0.3 { track = [] }; return nil }
        track.append((t, tip))
        track.removeAll { t - $0.t > 1.3 }
        // After a held tap, track contains only fresh frames. The longer trail used by strikes and drags still waits.
        guard t > quietUntil || restedUntil == quietUntil, pointing, track.count >= 7 else { return nil }
        // Two taps give a peak, a dip and a peak of about the same height, starting from the height of the dip.
        // Which way is up depends on which side of the page the camera is, so everything is measured from the dip.
        let all = turns(track, step: 0.015)
        guard all.count >= 3 else { return nil }
        let (first, dip, second) = (all[all.count - 3], all[all.count - 2], all[all.count - 1])
        let up: CGFloat = second.y > dip.y ? 1 : -1, rise = min((first.y - dip.y) * up, (second.y - dip.y) * up), tall = max((first.y - dip.y) * up, (second.y - dip.y) * up)
        guard rise > 0.015, tall < 3 * rise, let start = track.last(where: { $0.t < first.t && ($0.p.y - dip.y) * up < 0.35 * rise }) else { return nil }
        guard [first.t - start.t, dip.t - first.t, second.t - dip.t].allSatisfy({ $0 > 0.04 && $0 < 0.34 }) else { return nil }
        // Writing keeps going: a stroke like these just before them means this isn't a tap. A hand arriving moves much further.
        if all.count >= 5, case let before = all[all.count - 5], start.t - before.t < 0.4, abs(before.y - dip.y) < 3 * tall { return nil }
        // Writing drifts sideways. A tap comes back to where it started.
        let taps = track.filter { $0.t >= start.t }, xs = taps.map(\.p.x).sorted(), ys = taps.map(\.p.y).sorted()
        guard xs.last! - xs[0] < 0.05, ys.last! - ys[0] < 0.16 else { return nil }
        guard inPicture(CGPoint(x: xs[xs.count / 2], y: ys[ys.count / 2])) else { return nil }
        let place = CGPoint(x: xs[xs.count / 2], y: ys[ys.count / 2])
        guard onPaper?(place) != false else { return nil }
        (spot, height) = (place, rise)
        (track, tapped, sliding, certain) = ([(t, tip)], t, false, false)
        return nil
    }

    /// At the very edge only part of the hand is seen, and the fingertip is a guess. That's also where the keyboard is.
    private func inPicture(_ p: CGPoint) -> Bool {
        let bottom: CGFloat = up == 1 || !knuckles.isEmpty ? -0.08 : 0.03
        return (0.03...0.97).contains(p.x) && (bottom...0.97).contains(p.y)
    }

    /// Two touches as most people make them: the hand swings in, touches, lifts clear, and touches the same place again.
    /// Unlike the small bobs above, the finger isn't resting there first, and afterwards it may stay down or leave at once.
    /// A clear lift is enough by itself. A slight one looks like the start of writing, so the finger must also rest afterwards.
    private func strikes(at t: Double) -> CGPoint? {
        strikes(at: t, lift: 0.03, close: 0.018, rest: 0.085) ?? strikes(at: t, lift: 0.013, close: 0.007, rest: 0.3)
    }

    private func strikes(at t: Double, lift least: CGFloat, close: CGFloat, rest: Double) -> CGPoint? {
        guard trail.count > 8, let recent = trail.firstIndex(where: { t - $0.t <= max(0.3, rest) }) else { return nil }
        let soft = least < 0.02
        for side: CGFloat in [1, -1] where up == nil || up == side {   // which way is up depends on where the camera is
            guard let b = trail[recent...].indices.min(by: { trail[$0].p.y * side < trail[$1].p.y * side }) else { continue }
            let touch = trail[b].p, last = trail[trail.count - 1].p
            func above(_ s: Spot) -> CGFloat { (s.p.y - touch.y) * side }
            func near(_ s: Spot) -> Bool { abs(s.p.x - touch.x) < 0.04 && abs(above(s)) < close }
            let end = trail.filter { t - $0.t <= rest }
            let rested = end.count >= 3 && t - trail[b].t < max(0.3, rest) && end.allSatisfy { abs($0.p.x - touch.x) < 0.014 && above($0) < min(0.012, close) }
            let rose = !soft && above(trail[trail.count - 1]) > 0.012 && abs(last.x - touch.x) < 0.06 && t - trail[b].t < 0.2
            guard rested || rose, inPicture(touch), !soft || touch.y >= 0.004 else { continue }
            // Back from the second touch: the lift, then the first touch, then the hand coming in from the side it lifted to.
            var i = b
            while i >= 0, near(trail[i]) { i -= 1 }
            guard i >= 0, trail[b].t - trail[i].t < max(0.3, rest + 0.1) else { continue }   // resting here for a while already
            let landed = trail[i].t
            let up = i   // the last moment of the lift
            var lift: CGFloat = 0, clean = true
            while i >= 0, !near(trail[i]) {
                if above(trail[i]) <= 0 || abs(trail[i].p.x - touch.x) > (soft ? 0.025 : 0.08) || landed - trail[i].t > (soft ? 0.5 : 1) { clean = false; break }
                lift = max(lift, above(trail[i])); i -= 1
            }
            guard clean, i >= 0, lift > least, landed - trail[i].t > 0.03 else { continue }
            // A pen's strokes look like a lift that crawls, or that drops and jumps up again on its way. Real ones on film were quick and smooth.
            if !soft {
                if Double(lift) / (landed - trail[i].t) < 0.09 { continue }
                if up - i >= 3, (i + 1...up - 2).contains(where: { above(trail[$0]) - above(trail[$0 + 1]) > 0.025 && above(trail[$0 + 2]) - above(trail[$0 + 1]) > 0.025 }) { continue }
            }
            let left = trail[i].t
            while i >= 0, near(trail[i]) { i -= 1 }
            guard i >= 0, left - trail[i].t < (soft ? 0.6 : 1) else { continue }
            let came = trail[...i].filter { trail[i].t - $0.t < 0.4 }.map(above)
            if came.max()! > 0.035, came.min()! > 0 { return touch }
        }
        return nil
    }

    /// A drag along a short line, as people really make it: the hand comes down, the finger bobs very slightly, rests,
    /// slides sideways and rests again. The bob is too small to be a double tap by itself, so all of the parts must be there.
    private mutating func lightDrag(_ tip: CGPoint?, at t: Double) -> Gesture? {
        guard let tip else { if let last = trail.last, t - last.t > 0.3 { trail = [] }; return nil }
        trail.append((t, tip))
        trail.removeAll { t - $0.t > 5 }
        guard t > quietUntil, t - trail[0].t > 0.8 else { return nil }
        func middle(_ s: ArraySlice<Spot>) -> CGPoint { CGPoint(x: s.map(\.p.x).sorted()[s.count / 2], y: s.map(\.p.y).sorted()[s.count / 2]) }
        func resting(_ s: ArraySlice<Spot>, _ room: CGFloat) -> Bool {
            let xs = s.map(\.p.x), ys = s.map(\.p.y)
            return s.count >= 3 && xs.max()! - xs.min()! < room && ys.max()! - ys.min()! < room
        }
        guard let held = trail.firstIndex(where: { t - $0.t <= 0.17 }), resting(trail[held...], 0.01) else { return nil }
        let stop = middle(trail[held...])
        // The latest moment the finger was resting somewhere else is where the slide began.
        var i = held
        while i > 3 {
            i -= 1
            guard let from = trail.firstIndex(where: { trail[i].t - $0.t <= 0.14 }), from < i, resting(trail[from...i], 0.01) else { continue }
            let start = middle(trail[from...i]), dx = stop.x - start.x, dy = stop.y - start.y
            if abs(dx) < 0.032 { if hypot(dx, dy) < 0.02 { continue } else { return nil } }
            guard abs(dy) < 0.35 * abs(dx), trail[held].t - trail[i].t < 3 else { return nil }
            let slide = trail[i...held]
            guard slide.allSatisfy({ abs($0.p.y - start.y - dy * ($0.p.x - start.x) / dx) < max(0.01, 0.12 * abs(dx)) }) else { return nil }
            // Before it: the hand coming down, then the small bob. Someone in the middle of writing hasn't just arrived.
            let before = trail[...i].filter { trail[i].t - $0.t < 1.6 }
            guard before.count > 8 else { return nil }
            var landed = before.indices.last { j in
                guard let k = before.firstIndex(where: { before[j].t - $0.t <= 0.35 }) else { return false }
                return abs(before[j].p.y - before[k].p.y) > 0.035
            }
            // That is a little after touching down, so go back to the first moment at the resting height.
            while let l = landed, l > 0, abs(before[l - 1].p.y - start.y) < 0.02 { landed = l - 1 }
            guard let landed, landed + 3 < before.count else { return nil }
            var calm = Array(before[landed...])
            for k in 1..<(calm.count - 1) { calm[k].p.y = [before[landed + k - 1].p.y, before[landed + k].p.y, before[landed + k + 1].p.y].sorted()[1] }
            var bob = false, low = calm[0].p.y, high = low, up = false, down = false
            for s in calm {   // a small move that is then undone, measured from the last turn
                (low, high) = (min(low, s.p.y), max(high, s.p.y))
                if s.p.y - low > 0.003 { up = true; if down { bob = true }; (low, high) = (s.p.y, s.p.y) }
                else if high - s.p.y > 0.003 { down = true; if up { bob = true }; (low, high) = (s.p.y, s.p.y) }
            }
            return bob ? .drag(start, stop) : nil
        }
        return nil
    }

    /// After a double tap: a straight, unhurried slide that ends in a pause is a drag. A hand that rests, leaves or wanders
    /// means a plain double tap, which checks everything, so a drag that isn't understood loses nothing.
    /// After small bobs, more bobbing means writing. After two clear touches it was a tap, whatever comes next.
    private mutating func follow(_ tip: CGPoint?, from start: CGPoint, at t: Double) -> Gesture? {
        let doubt: Gesture? = certain ? .tap(start) : nil
        func end(_ g: Gesture?) -> Gesture? { (spot, track) = (nil, []); if g != nil { quietUntil = t + 2 }; return g }
        func far(_ a: CGPoint, _ b: CGPoint) -> CGFloat { hypot(a.x - b.x, a.y - b.y) }
        guard let tip else { return t - track.last!.t > 0.3 ? end(.tap(start)) : nil }
        track.append((t, tip))
        if turns(track, step: certain ? 0.02 : 0.008).count >= (sliding ? 4 : 3) { return end(doubt) }   // a curved slide has a few turns of its own
        let rest = track.filter { t - $0.t <= 0.4 }.map(\.p), xs = rest.map(\.x).sorted(), ys = rest.map(\.y).sorted()
        let still = max(xs.last! - xs[0], ys.last! - ys[0]) < max(0.009, 0.5 * height)   // quiet, compared with the taps themselves
        if !sliding {
            if far(tip, start) > (certain ? Self.short - 0.002 : 0.045) { sliding = true }
            else if t - tapped > (certain ? 1.1 : 0.7), still {   // some people rest before they slide
                restedUntil = t + 2
                return end(.tap(start))
            }
            else { return t - tapped > (certain ? 1.6 : 1.3) ? end(doubt) : nil }
        }
        // A hand being pulled away is quick.
        if let before = track.last(where: { t - $0.t >= 0.12 }), far(tip, before.p) / (t - before.t) > 0.9 { return end(.tap(start)) }
        if t - tapped > 8 { return end(doubt) }
        guard t - track[0].t > 0.5, rest.count >= 5, xs.last! - xs[0] < 0.022, ys.last! - ys[0] < 0.022 else { return nil }
        let stop = CGPoint(x: xs[xs.count / 2], y: ys[ys.count / 2]), length = far(stop, start), dx = abs(stop.x - start.x), dy = abs(stop.y - start.y)
        guard length > (certain && dx > 2.5 * dy ? Self.short : 0.045) else { return end(still || certain ? .tap(start) : nil) }
        // A hand going back to rest beside the page also moves and stops, but it goes at an angle, or quickly.
        let going = track.filter { far($0.p, start) > 0.02 && far($0.p, stop) > 0.02 }, took = (going.last?.t ?? t) - (going.first?.t ?? t)
        if dy > dx, height < 0.015 || took < 0.55 { return end(certain ? .tap(start) : nil) }
        if certain, min(dx, dy) > 0.45 * max(dx, dy) { return end(.tap(start)) }
        let bend = track.map { abs((stop.x - start.x) * ($0.p.y - start.y) - (stop.y - start.y) * ($0.p.x - start.x)) / length }.max()!
        return end(bend < max(0.04, 0.15 * length) ? .drag(start, stop) : .tap(start))
    }
}

/// One index fingertip, as a fraction of the picture from its bottom left. sure is the confidence of the landmark(s) used.
/// reach is how much farther from the wrist it is than the other fingertips, in palm lengths: over 1 when pointing, about 0 with a pen.
/// palm is set when the open hand is held up, fingers to the ceiling.
struct Tip {
    var p: CGPoint, sure: Float = 1, reach = 1.0, palm = false
    var knuckle: CGPoint? = nil, knuckleOnly = false
    var finger: CGPoint? { knuckleOnly ? nil : p }
}

/// Both hands at once. One often rests by the page while the other taps, so each has its own detector.
struct Hands {
    private struct Hand {
        var taps = TapDetector(), p: CGPoint, t: Double, reach: [(t: Double, far: Double, open: Bool)] = []
        /// Judged over a second and a half, because a moving hand is blurred.
        /// A flat, open hand is on its way to the laptop: in the practice films nobody ever tapped or dragged with one.
        mutating func saw(_ tip: Tip, at now: Double) {
            (p, t) = (tip.p, now)
            reach.append((now, tip.reach, tip.palm)); reach.removeAll { now - $0.t > 1.5 }
            // Only the last moment says how the finger is now. Judged over longer, or with less reach, a hand that is writing taps by accident.
            let lately = reach.filter { now - $0.t <= 0.8 }.map(\.far).sorted()
            taps.pointing = lately[lately.count / 2] > 0.95 && Double(reach.filter(\.open).count) < 0.4 * Double(reach.count)
        }
    }
    private var hands: [Hand] = []
    private var quietUntil = 0.0
    private var raised: [(t: Double, p: CGPoint?)] = [], lowered = true
    var fingerTaps = true
    var up: CGFloat?, palms = true   // palms: whether a raised palm means anything
    var undecided: Bool { hands.contains { $0.taps.undecided } }
    mutating func startOver() { hands = [] }

    /// One open hand held up and still for two seconds. It has to come down before it counts again.
    /// Arms reaching over the page to the laptop also point up the picture, but their fingertips are near its top edge, or there are two of them.
    private mutating func held(_ tips: [Tip], at t: Double) -> Bool {
        let open = tips.filter(\.palm)
        raised.append((t, open.count == 1 && open[0].p.y < 0.8 ? open[0].p : nil)); raised.removeAll { t - $0.t > 2.15 }
        let seen = raised.compactMap(\.p)
        if raised.allSatisfy({ t - $0.t > 0.4 || $0.p == nil }) { lowered = true }
        guard lowered, t > quietUntil, raised.count >= 16, t - raised[0].t > 2, Double(seen.count) > 0.8 * Double(raised.count) else { return false }
        let xs = seen.map(\.x), ys = seen.map(\.y)
        guard xs.max()! - xs.min()! < 0.05, ys.max()! - ys.min()! < 0.05 else { return false }
        lowered = false
        return true
    }

    /// Feed the fingertips seen in one frame, two at most. onPaper says whether a place in that frame is paper.
    mutating func add(_ tips: [Tip], at t: Double, onPaper: @escaping (CGPoint) -> Bool = { _ in true }) -> Gesture? {
        if !fingerTaps {
            guard palms, held(tips, at: t) else { return nil }
            quietUntil = t + 2
            return .palm
        }
        for h in hands.indices { hands[h].taps.onPaper = { onPaper(visibleContact($0)) }; hands[h].taps.up = up }
        defer { for h in hands.indices { hands[h].taps.onPaper = nil } }   // it holds on to the frame
        var left = Array(tips.prefix(2)), found: Gesture?
        // Pair each hand with the nearest fingertip, closest pair first.
        var waiting = Array(hands.indices), pairs: [Int: Tip] = [:]
        while let (h, k) = waiting.flatMap({ h in left.indices.map { (h, $0) } }).min(by: { far(hands[$0.0].p, left[$0.1].p) < far(hands[$1.0].p, left[$1.1].p) }) {
            if far(hands[h].p, left[k].p) > 0.3 { break }   // the other hand, not a jump
            pairs[h] = left.remove(at: k)
            waiting.removeAll { $0 == h }
        }
        for h in hands.indices {
            if let tip = pairs[h] { hands[h].saw(tip, at: t) }
            let rearmed = hands[h].taps.restedUntil == quietUntil   // only the hand that finished the last tap
            let gesture = hands[h].taps.add(pairs[h]?.finger, at: t, seen: pairs[h])
            if let gesture, found == nil, t > quietUntil || rearmed {
                switch gesture {
                case .tap(let p): if onPaper(visibleContact(p)) { found = .tap(visibleContact(p)) }
                case .drag(let a, let b): if onPaper(visibleContact(a)) { found = .drag(visibleContact(a), visibleContact(b)) }
                case .palm: break
                }
            }
        }
        hands.removeAll { t - $0.t > 0.5 && !$0.taps.undecided }
        for tip in left where hands.count < 2 {
            hands.append(Hand(p: tip.p, t: t))
            hands[hands.count - 1].saw(tip, at: t)
            _ = hands[hands.count - 1].taps.add(tip.finger, at: t, seen: tip)
        }
        if palms, held(tips, at: t) { (found, hands) = (.palm, []) }
        guard let found else { return nil }
        quietUntil = t + 2
        return found
    }
    private func far(_ a: CGPoint, _ b: CGPoint) -> CGFloat { hypot(a.x - b.x, a.y - b.y) }
}

/// The index fingertips of up to two hands.
func fingertips(_ pixels: CVPixelBuffer) -> [Tip] {
    let request = VNDetectHumanHandPoseRequest()
    request.maximumHandCount = 2
    try? VNImageRequestHandler(cvPixelBuffer: pixels).perform([request])
    let wide = Double(CVPixelBufferGetWidth(pixels)) / Double(max(1, CVPixelBufferGetHeight(pixels)))
    return (request.results ?? []).compactMap { hand in
        guard let joints = try? hand.recognizedPoints(.all), let wrist = joints[.wrist], let palm = joints[.middleMCP] else { return nil }
        let tip = joints[.indexTip], m = joints[.indexMCP], p = joints[.indexPIP], d = joints[.indexDIP]
        var point = tip?.location ?? .zero, sure = tip?.confidence ?? 0
        var knuckle: CGPoint?
        if let m, let p, m.confidence > 0.35, p.confidence > 0.1,
           m.location.y - p.location.y > abs(p.location.x - m.location.x) * wide {
            let near = d.map { $0.confidence > 0.1 && $0.location.y < min(0.08, p.location.y) } ?? false
            // Check lateral drift at the same joint whose x locates a hidden contact.
            if near || (sure > 0.1 && point.y < 0.04) { knuckle = CGPoint(x: p.location.x, y: m.location.y) }
        }
        // Vision can pin even a confident fingertip to the border. Extend the visible
        // shaft by one distal segment, only if the estimate is near the lower border.
        if let m, let d, min(m.confidence, d.confidence) > 0.35, d.location.y < m.location.y, sure <= 0.35 || point.y < 0.04 {
            let y = d.location.y + (d.location.y - m.location.y) / 3
            if (-0.08..<0.05).contains(y) {
                point = CGPoint(x: d.location.x + (d.location.x - m.location.x) / 3, y: y)
                sure = min(m.confidence, d.confidence)
            }
        }
        if sure <= 0.35, let knuckle, let m, let p {
            // Only a matching position and a knuckle sample, never a synthetic fingertip stroke.
            return Tip(p: CGPoint(x: p.location.x, y: 0.004), sure: m.confidence, reach: 0, knuckle: knuckle, knuckleOnly: true)
        }
        func distance(_ p: CGPoint) -> Double { hypot((p.x - wrist.location.x) * wide, p.y - wrist.location.y) }
        func far(_ j: VNRecognizedPoint) -> Double { distance(j.location) }
        let others = [VNHumanHandPoseObservation.JointName.middleTip, .ringTip, .littleTip].compactMap { joints[$0] }.filter { $0.confidence > 0.1 }.map(far)
        let size = max(far(palm), 0.03)
        // Fingers straight and pointing up. A hand laid on the page points down the picture instead.
        let open = [(VNHumanHandPoseObservation.JointName.indexTip, VNHumanHandPoseObservation.JointName.indexPIP), (.middleTip, .middlePIP), (.ringTip, .ringPIP), (.littleTip, .littlePIP)].allSatisfy { end, middle in
            guard let end = joints[end], let middle = joints[middle], end.confidence > 0.6 else { return false }
            return far(end) > 1.12 * far(middle) && end.location.y - wrist.location.y > 1.1 * size
        }
        let length = distance(point)
        return Tip(p: point, sure: sure, reach: (length - (others.max() ?? length)) / size, palm: open, knuckle: knuckle)
    }
}
