// Reads a finished film of the desk with the webcam rules, and writes the log that --tap-log writes from a live camera, for tuning. No window, camera or sound.
import AVFoundation
import CoreImage

/// OUT gets "time x y confidence reach" for each frame, in clock time (Unix seconds), and lines with # for what the detector said.
/// frames.txt beside the film has "seconds in the film, clock time" for each frame. fingers: "seconds x y" lines used in place of the hands in the film, for the tests.
func readFilm(_ film: URL, fingers: URL?) {
    let started = Date(), asset = AVURLAsset(url: film), ready = DispatchSemaphore(value: 0)
    var found: AVAssetTrack?
    Task.detached { found = try? await asset.loadTracks(withMediaType: .video).first; ready.signal() }
    ready.wait()
    guard let track = found, let reader = try? AVAssetReader(asset: asset) else { fail("could not open \(film.path). Turn an .mkv into .mp4 first: see docs/04-qa.md", code: 2) }
    // The pixel format that a camera gives.
    let output = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange, kCVPixelBufferIOSurfacePropertiesKey as String: [:] as [String: Any]])
    output.alwaysCopiesSampleData = false
    reader.add(output)

    func rows(_ file: URL) -> [[Double]]? { (try? String(contentsOf: file, encoding: .utf8))?.split(separator: "\n").map { $0.split(separator: " ").compactMap { Double($0) } } }
    // The last row can be cut short when the filming is stopped.
    let clock = (rows(film.deletingLastPathComponent().appendingPathComponent("frames.txt")) ?? []).filter { $0.count == 2 && $0[1] > 1e9 }
    guard !clock.isEmpty else { fail("frames.txt must be beside the film, with seconds in the film and clock time for each frame", code: 2) }
    var faked: [[Double]]?
    if let fingers { faked = rows(fingers)?.filter { !$0.isEmpty }; if faked == nil { fail("could not open \(fingers.path)", code: 2) } }

    var row = 0, unmatched = 0
    /// The clock time of the frame, from the row nearest to it.
    func clockTime(_ t: Double) -> Double {
        while row + 1 < clock.count, abs(clock[row + 1][0] - t) <= abs(clock[row][0] - t) { row += 1 }
        if abs(clock[row][0] - t) > 0.02 { unmatched += 1 }
        return t + clock[row][1] - clock[row][0]
    }
    var fake = 0
    func fakeTips(_ rows: [[Double]], at t: Double) -> [Tip] {
        while fake + 1 < rows.count, abs(rows[fake + 1][0] - t) <= abs(rows[fake][0] - t) { fake += 1 }
        guard fake < rows.count, rows[fake].count == 3, abs(rows[fake][0] - t) < 0.02 else { return [] }
        return [Tip(p: CGPoint(x: rows[fake][1], y: rows[fake][2]))]
    }

    // What Director does with each frame while it waits, with film time in place of the time now.
    let turner = Turner(), evener = Evener(), finder = DispatchQueue(label: "deskshot.finder"), finding = DispatchGroup()
    var taps = configuredHands(), last = -100.0, place: PagePlace?, sideways = false, looked = -100.0
    taps.fingerTaps = true   // as in practice, whatever the student chose
    var news: (place: PagePlace?, sideways: Bool)?, waiting = false
    func findPage(_ pixels: CVPixelBuffer, _ now: Double) {
        // Always used at the next look, however long reading took, so that a film always gives the same log.
        if waiting, now - looked > 3 {
            finding.wait(); waiting = false
            if news!.sideways { sideways.toggle(); place = nil; looked = -100; taps.startOver(); return }
            place = news!.place
        }
        guard !waiting, now - looked > 3 else { return }
        (looked, waiting) = (now, true)
        finder.async(group: finding) { autoreleasepool {
            let raw = CIImage(cvPixelBuffer: pixels), image = evener.even(raw, width: raw.extent.width).map { CIImage(cvPixelBuffer: $0) } ?? raw
            var seen = look(at: image, raw: raw), place: PagePlace?
            let turn = liesSideways(image, seen, raw: raw)
            if !turn, let page = outline(seen, tap: nil).page { seen.crop = page.crop; place = PagePlace(seen, raw: raw) }
            news = (place, turn)
        } }
    }

    var frames = 0, hands = 0, gestures = 0, first: Double?, now = 0.0
    note("film \(film.lastPathComponent) clock time in Unix seconds, webcam rules")
    guard reader.startReading() else { fail("could not read \(film.path)") }
    var more = true
    while more { autoreleasepool {
        // Hands are looked for in a few frames at once. The detector then gets them in order.
        var batch: [(pixels: CVPixelBuffer, t: Double, tips: [Tip])] = []
        while batch.count < 4 {
            guard let sample = output.copyNextSampleBuffer() else { more = false; break }
            guard let camera = CMSampleBufferGetImageBuffer(sample) else { continue }
            let at = CMSampleBufferGetPresentationTimeStamp(sample).seconds
            if first == nil { first = at - clock[0][0] }   // some films don't start at 0
            let t = at - first!, pixels = turner.ready(camera, sideways: sideways)
            batch.append((pixels, t, faked.map { fakeTips($0, at: t) } ?? []))
        }
        if faked == nil {
            let lock = NSLock(), pictures = batch.map(\.pixels)
            DispatchQueue.concurrentPerform(iterations: pictures.count) { i in autoreleasepool {
                let tips = fingertips(pictures[i])
                lock.lock(); batch[i].tips = tips; lock.unlock()
            } }
        }
        for (pixels, t, seen) in batch {
            now = max(now + 0.0001, clockTime(t))   // never backward, also when the computer's clock was set meanwhile
            frames += 1; if !seen.isEmpty { hands += 1 }
            logTips(seen, at: now)
            if now - last > 0.5 { taps.startOver() }
            last = now
            let before = taps.undecided
            let gesture = taps.add(seen.filter { $0.sure > 0.35 }, at: now) { looksLikePaper(pixels, at: $0, page: place, facing: false) }
            if !before, taps.undecided || (gesture != nil && gesture != .palm) { note("received tap \(now)") }
            if let gesture {
                gestures += 1
                switch gesture { case .tap(let p): note("gesture \(now) tap \(p.x) \(p.y)"); case .drag(let a, let b): note("gesture \(now) drag \(a.x) \(a.y) \(b.x) \(b.y)"); case .palm: note("gesture \(now) palm") }
            }
            if !taps.undecided { findPage(pixels, now) }
        }
    } }
    finding.wait()
    if reader.status == .failed { fail("the film can't be read after \(frames) frames: \(reader.error?.localizedDescription ?? "unknown reason")") }
    print("\(frames) frames, \(hands) with a hand, \(gestures) gestures, in \(Int(Date().timeIntervalSince(started).rounded())) seconds")
    if unmatched > 0 || frames != clock.count { print("warning: frames.txt has \(clock.count) rows, and \(unmatched) frames had none within 0.02 s. Their clock time is worked out from the nearest row") }
}
