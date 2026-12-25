// Looks at one camera frame: which way up the page is, where the writing is, and what is stopping it being read.
import CoreImage
import Vision

let ciContext = CIContext()

struct Gray {
    let w: Int, h: Int
    var px: [UInt8]
    init(w: Int, h: Int, px: [UInt8]) { self.w = w; self.h = h; self.px = px }

    init(_ image: CIImage, scale: CGFloat = 1) {
        let moved = image.transformed(by: CGAffineTransform(translationX: -image.extent.minX, y: -image.extent.minY))
            .transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        w = max(1, Int((image.extent.width * scale).rounded(.down)))
        h = max(1, Int((image.extent.height * scale).rounded(.down)))
        var rgba = [UInt8](repeating: 0, count: w * h * 4)
        ciContext.render(moved, toBitmap: &rgba, rowBytes: w * 4, bounds: CGRect(x: 0, y: 0, width: w, height: h),
                         format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
        px = [UInt8](repeating: 0, count: w * h)
        for i in 0..<(w * h) {
            let r = Int(rgba[i * 4]) * 77, g = Int(rgba[i * 4 + 1]) * 150, b = Int(rgba[i * 4 + 2]) * 29
            px[i] = UInt8((r + g + b) >> 8)
        }
    }
}

struct Look {
    var upright: CIImage          // the frame turned so the writing reads normally, whichever side of the page the camera is on
    var crop = CGRect.zero        // the page, in upright's coordinates (origin bottom left)
    var paper = 0.0              // how bright the page is
    var flipped = false           // upright was turned around
    var tap: CGPoint?             // where the page was tapped, in upright's coordinates
    var slide: CGPoint?           // where a drag that began at tap ended
    var edgeless = false          // paper runs past every side of the picture, and several lines of handwriting are on it
    var all = false               // the user asked for the whole page to be checked without tapping a place
    var wish: String?             // what the user chose to do with a drag, if not a check
    var text: [CGRect] = []       // the lines of writing that were recognized
    var pointing = false          // a hand is on the page
    var score = 0.0              // how much writing was read, and how surely
    var mayClear = false          // the problem is blur or darkness, which can pass by itself; a cut-off page stays cut off
    var problem: String?          // what to fix, as something to say; nil when the writing is readable
}

private func readText(_ image: CIImage, _ orientation: CGImagePropertyOrientation) -> [VNRecognizedTextObservation] {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    try? VNImageRequestHandler(ciImage: image, orientation: orientation, options: [.ciContext: ciContext]).perform([request])
    // The reader also finds upside-down text, but marks it as running right to left.
    // Sideways writing is read too, so with a camera that can be anywhere, a line must also run across the picture (see liesSideways).
    let size = image.extent.size
    return (request.results ?? []).filter { $0.topRight.x > $0.topLeft.x && (deskView || abs($0.topRight.y - $0.topLeft.y) * size.height < ($0.topRight.x - $0.topLeft.x) * size.width) }
}

/// Brightness of the pixels in a rectangle, sorted. Rows run top to bottom in Gray, bottom to top in CIImage.
private func levels(_ gray: Gray, _ r: CGRect) -> [UInt8] {
    let x0 = max(0, Int(r.minX)), x1 = min(gray.w, Int(r.maxX)), y0 = max(0, gray.h - Int(r.maxY)), y1 = min(gray.h, gray.h - Int(r.minY))
    guard x1 > x0, y1 > y0 else { return [] }
    return (y0..<y1).flatMap { y in stride(from: x0, to: x1, by: 2).map { gray.px[y * gray.w + $0] } }.sorted()
}

private struct Words { let box: CGRect, light: [UInt8], score: Double }

/// tap is where the page was tapped, in the frame's own pixels. It says which page is meant, even when none of the writing can be read.
/// turned says which way up the page was the last time it could be read.
func look(at frame: CIImage, tap: CGPoint? = nil, turned: Bool = false) -> Look {
    let size = frame.extent.size, straight = Gray(frame), around = Gray(w: straight.w, h: straight.h, px: straight.px.reversed())
    let whole = CGRect(origin: .zero, size: size), views = [(straight, frame, CGImagePropertyOrientation.up), (around, frame.oriented(.down), .up)]
    func pixels(_ r: CGRect) -> CGRect { CGRect(x: r.minX * size.width, y: r.minY * size.height, width: r.width * size.width, height: r.height * size.height) }

    // Read it both ways up. Writing counts only when it is on something paper-bright, which drops most book covers and posters.
    // Both ways share one idea of bright, so a shirt that reads one way can't outvote the page, which reads the other.
    func read(_ part: CGRect) -> [[Words]] {
        views.map { gray, image, way in
            readText(image.cropped(to: part).transformed(by: CGAffineTransform(translationX: -part.minX, y: -part.minY)), way).map { o in
                let b = o.boundingBox, box = CGRect(x: part.minX + b.minX * part.width, y: part.minY + b.minY * part.height, width: b.width * part.width, height: b.height * part.height)
                return Words(box: box, light: levels(gray, box), score: Double(o.confidence) * Double(o.topCandidates(1).first?.string.count ?? 0))
            }.filter { !$0.light.isEmpty }
        }
    }
    func bright(_ l: [UInt8]) -> Double { Double(l[l.count * 8 / 10]) }
    // On paper, most of the box is bright. Pale letters printed on a shirt are bright only where the ink is, and much taller.
    func onPaper(_ ways: [[Words]]) -> (kept: [[Words]], brightest: Double) {
        let brightest = ways.joined().map { bright($0.light) }.max() ?? 0
        return (ways.map { all in
            let some = all.filter { bright($0.light) > 0.45 * brightest }, tall = some.map(\.box.height).sorted()
            return some.filter { Double($0.light[$0.light.count * 3 / 10]) > 0.66 * brightest && (some.count < 5 || $0.box.height < 4 * tall[tall.count / 2]) }
        }, brightest)
    }
    var ways = read(whole), (kept, brightest) = onPaper(ways)
    if kept.map(\.count).max()! < 4 {   // a page far away is missed in the whole picture, but not in half of it
        for half in [CGRect(x: 0, y: 0, width: size.width, height: size.height / 2), CGRect(x: 0, y: size.height / 2, width: size.width, height: size.height / 2)] {
            for (i, more) in read(half).enumerated() {
                ways[i] += more.filter { m in !ways[i].contains { $0.box.contains(CGPoint(x: m.box.midX, y: m.box.midY)) } }
            }
        }
        (kept, brightest) = onPaper(ways)
    }
    func total(_ way: [Words]) -> Double { way.reduce(0) { $0 + $1.score } }
    let best = kept.allSatisfy(\.isEmpty) ? ways : kept
    var flipped = total(best[1]) > total(best[0])
    func seenFrom(_ p: CGPoint) -> CGPoint { flipped ? CGPoint(x: size.width - p.x, y: size.height - p.y) : p }
    let text = mainGroup(best[flipped ? 1 : 0], near: tap.map(seenFrom))
    if let tap, let page = barePage(straight, at: tap), text.isEmpty || !text.reduce(CGRect.null, { $0.union($1) }).insetBy(dx: -300, dy: -300).contains(seenFrom(tap)) {
        // Paper was tapped, but no writing near it could be read. Send the page anyway: the coach may read more than this can.
        flipped = turned
        var result = Look(upright: flipped ? frame.oriented(.down) : frame)
        (result.flipped, result.paper) = (flipped, page.level)
        result.crop = (flipped ? CGRect(x: size.width - page.area.maxX, y: size.height - page.area.maxY, width: page.area.width, height: page.area.height) : page.area).integral
        result.problem = advice("I can see your page, but the writing is hard to read. Bring it closer to the laptop.", else: "I can see your page, but the writing is hard to read. Move the camera closer.")
        let faces = VNDetectFaceRectanglesRequest()
        try? VNImageRequestHandler(ciImage: frame, options: [.ciContext: ciContext]).perform([faces])
        if (faces.results ?? []).contains(where: { pixels($0.boundingBox).insetBy(dx: -40, dy: -40).intersects(page.area) }) { (result.crop, result.problem) = (.zero, advice("Your face is in the picture. Tilt the lid down a little.", else: "Your face is in the picture. Point the camera at the page only.")) }
        return result
    }
    let gray = flipped ? around : straight, upright = flipped ? frame.oriented(.down) : frame
    var result = Look(upright: upright)
    (result.flipped, result.score) = (flipped, total(best[flipped ? 1 : 0]))

    let hands = VNDetectHumanHandPoseRequest(), faces = VNDetectFaceRectanglesRequest()
    try? VNImageRequestHandler(ciImage: upright, options: [.ciContext: ciContext]).perform([hands])
    try? VNImageRequestHandler(ciImage: frame, options: [.ciContext: ciContext]).perform([faces])

    guard !text.isEmpty else {
        let middle = levels(gray, CGRect(x: size.width * 0.25, y: size.height * 0.25, width: size.width * 0.5, height: size.height * 0.5))
        result.problem = !middle.isEmpty && middle[middle.count * 9 / 10] < 70
            ? "It's too dark for me to see. Can you add some light?"
            : advice("I can't see any clear writing yet. Put your page flat, right in front of the laptop.", else: "I can't see any clear writing yet. Point the camera at your page.")
        return result
    }

    result.text = text
    result.paper = brightest
    let textArea = text.reduce(text[0]) { $0.union($1) }
    // White walls can join up with the page, so don't go far beyond the writing.
    let nearby = textArea.insetBy(dx: -360, dy: -300), heights = text.map(\.height).sorted(), height = heights[heights.count / 2]
    let spread = pageArea(gray, around: text, level: brightest)
    result.crop = spread.intersection(nearby).union(textArea.insetBy(dx: -60, dy: -60))
    // Paper that seems to go on past the top and a side may be a desk of the same color. If it goes on past every side, there are no edges to find.
    let top = size.height - 24, unsure = result.crop.maxY > top && spread.maxY > top && (spread.minX < 24 || spread.maxX > size.width - 48)
    let blended = unsure && fills(spread, size) || unsure && fills(pageArea(gray, around: text, level: brightest, fading: true), size)
    result.edgeless = (blended || fills(spread, size)) && height < size.height / 9 && lineCount(text, height) >= 3
    if blended {   // so keep to the writing, and to the tapped spot, with a few lines' room for symbols the reader missed
        let room = min(200, max(60, 3 * height))
        result.crop = textArea.insetBy(dx: -room, dy: -room)
        if let spot = tap.map(seenFrom), nearby.contains(spot) { result.crop = result.crop.union(CGRect(x: spot.x - 60, y: spot.y - 60, width: 120, height: 120)) }
    }
    // Never include a face: fall back to the writing itself, then trim.
    for face in faces.results ?? [] {
        var box = pixels(face.boundingBox).insetBy(dx: -40, dy: -40)
        if flipped { box = CGRect(x: size.width - box.maxX, y: size.height - box.maxY, width: box.width, height: box.height) }
        if result.crop.intersects(box) { result.crop = textArea.insetBy(dx: -60, dy: -60) }
        if result.crop.intersects(box) {
            result.problem = advice("Your face is in the picture. Tilt the lid down a little.", else: "Your face is in the picture. Point the camera at the page only.")
            result.crop = .zero   // nothing here may be saved, even if the photo is forced
            return result
        }
    }
    result.crop = result.crop.intersection(upright.extent).integral

    let edge: CGFloat = 14
    for hand in hands.results ?? [] where hand.confidence > 0.5 {
        if let tips = try? hand.recognizedPoints(.all).values.filter({ $0.confidence > 0.3 }),
           tips.contains(where: { result.crop.contains(CGPoint(x: $0.x * size.width, y: $0.y * size.height)) }) { result.pointing = true }
    }

    // Directions are the reader's own: the top of the page faces the laptop.
    if brightest < 70 { result.problem = "It's too dark. Can you add some light?"; result.mayClear = true }
    // With no edges to go by, a line can be missing above the writing without a trace if the space there is smaller than the space between the lines.
    else if unsure, textArea.maxY <= size.height - edge, !blended || size.height - textArea.maxY < spacing(text, height) - height && !inkAtTop(gray, over: textArea) { result.problem = "The top of your page looks cut off. Slide it toward you, or put something darker under it." }
    else if textArea.maxY > size.height - edge || (blended ? inkAtTop(gray, over: textArea) : result.crop.maxY > top) { result.problem = advice(flipped ? "The top of your page is cut off. Slide it away from the laptop, toward you." : "The top of your page is cut off. Slide it toward you.", else: "The top of your page is cut off. Slide it down, toward you.") }
    else if textArea.minY < edge { result.problem = advice("The bottom of your writing is cut off. Slide the page toward the laptop.", else: "The bottom of your writing is cut off. Slide the page up, away from you.") }
    else if textArea.minX < edge { result.problem = "The left side is cut off. Slide the page to your right." }
    else if textArea.maxX > size.width - edge { result.problem = "The right side is cut off. Slide the page to your left." }
    else if height < 15 { result.problem = advice("Your writing looks small from here. Bring the page closer to the laptop.", else: "Your writing looks small from here. Move the camera closer.") }
    else if blurred(gray, text) { result.problem = "It's a little blurry. Hold everything still for a moment."; result.mayClear = true }
    return result
}

/// The writing that belongs together: the group that was tapped, or else the largest. The rest is posters, labels and misreadings.
private func mainGroup(_ words: [Words], near tap: CGPoint?) -> [CGRect] {
    var left = words, groups: [[Words]] = []
    while let first = left.popLast() {
        var group = [first], i = 0
        while i < group.count {
            let reach = group[i].box.insetBy(dx: -200, dy: -110)
            group += left.filter { reach.intersects($0.box) }
            left.removeAll { reach.intersects($0.box) }
            i += 1
        }
        groups.append(group)
    }
    func area(_ g: [Words]) -> CGRect { g.reduce(CGRect.null) { $0.union($1.box) } }
    if let tap, let tapped = groups.filter({ area($0).insetBy(dx: -150, dy: -150).contains(tap) }).max(by: { $0.count < $1.count }) { return tapped.map(\.box) }
    return (groups.max { $0.reduce(0) { $0 + $1.score } < $1.reduce(0) { $0 + $1.score } } ?? []).map(\.box)
}

/// The sheet of paper around a point, found by brightness alone. Nil when that isn't paper.
private func barePage(_ gray: Gray, at p: CGPoint) -> (area: CGRect, level: Double)? {
    // The brightest patches nearby: the finger and its shadow may still cover the spot itself.
    let near = CGRect(x: p.x - 90, y: p.y - 60, width: 180, height: 120), l = levels(gray, near)
    guard !l.isEmpty, case let level = Double(l[l.count * 8 / 10]), level > 110, Double(l[l.count / 2]) > 0.7 * level else { return nil }
    let area = pageArea(gray, around: [CGRect(x: p.x - 12, y: p.y - 12, width: 24, height: 24)], level: level).intersection(CGRect(x: p.x - 900, y: p.y - 350, width: 1800, height: 700))
    return area.width > 250 && area.height > 100 ? (area, level) : nil
}

/// Whether an area found by pageArea reaches all four sides of the picture. Its cells can stop up to 24 short of the right and bottom.
private func fills(_ r: CGRect, _ size: CGSize) -> Bool { r.minX < 24 && r.minY < 48 && r.maxX > size.width - 48 && r.maxY > size.height - 24 }

/// The usual distance from one line of writing to the next.
private func spacing(_ text: [CGRect], _ height: CGFloat) -> CGFloat {
    let middles = text.map(\.midY).sorted(), gaps = zip(middles.dropFirst(), middles).map { $0 - $1 }.filter { $0 > height / 2 }.sorted()
    return gaps.isEmpty ? 2 * height : gaps[gaps.count / 2]
}

/// How many lines the writing is on. Words side by side are one line.
private func lineCount(_ text: [CGRect], _ height: CGFloat) -> Int {
    let middles = text.map(\.midY).sorted()
    return 1 + zip(middles.dropFirst(), middles).filter { $0 - $1 > height / 2 }.count
}

/// Whether the writing, or the tapped spot, is on a sheet of paper. Bright cloth with letters on it, a wall or a tabletop is not one.
/// On made pictures sheets scored 0.90 or more, also when cut off, in the dark or partly under a hand, and shirts and walls 0.65 or less.
func onSheet(_ seen: Look) -> Bool {
    let image = seen.upright
    guard !seen.crop.isEmpty else { return false }
    let middle = CGPoint(x: seen.crop.midX, y: seen.crop.midY), spots = seen.text.isEmpty ? [middle] : seen.text.map { CGPoint(x: $0.midX, y: $0.midY) }
    func found(in part: CGRect) -> Bool {
        let request = VNDetectDocumentSegmentationRequest()
        try? VNImageRequestHandler(ciImage: image.cropped(to: part).transformed(by: CGAffineTransform(translationX: -part.minX, y: -part.minY)), options: [.ciContext: ciContext]).perform([request])
        return (request.results ?? []).contains { o in
            note(String(format: "sheet %.2f in %.0f x %.0f", o.confidence, part.width, part.height))
            guard o.confidence > 0.8 else { return false }
            let corners = [o.topLeft, o.topRight, o.bottomRight, o.bottomLeft].map { CGPoint(x: part.minX + $0.x * part.width, y: part.minY + $0.y * part.height) }
            // A shape that ends where the picture ends has no edge of its own there, and a sheet shows at least two. One that runs into our own cut goes on past it.
            func along(_ r: CGRect) -> [Bool] {
                let inner = r.insetBy(dx: r.width * 0.03, dy: r.height * 0.03)
                return (0..<4).map { i in
                    let p = corners[i], q = corners[(i + 1) % 4]
                    return max(p.x, q.x) < inner.minX || min(p.x, q.x) > inner.maxX || max(p.y, q.y) < inner.minY || min(p.y, q.y) > inner.maxY
                }
            }
            let atPicture = along(image.extent), atPart = along(part)
            guard atPicture.filter({ !$0 }).count >= 2, !zip(atPart, atPicture).contains(where: { $0 && !$1 }) else { return false }
            let shape = CGMutablePath()
            shape.addLines(between: corners); shape.closeSubpath()
            return 2 * spots.filter { shape.contains($0) }.count > spots.count
        }
    }
    // Something else with straight edges, such as a laptop, can be found instead of the page. Then look again at only the part around the writing.
    return seen.edgeless || found(in: image.extent) || found(in: seen.crop.insetBy(dx: -0.15 * seen.crop.width, dy: -0.15 * seen.crop.height).intersection(image.extent).integral)
}

/// Whether a line of writing above the rest is cut through by the top of the picture: thin dark strokes there, with paper between them.
private func inkAtTop(_ gray: Gray, over text: CGRect) -> Bool {
    let l = levels(gray, CGRect(x: text.minX - 60, y: CGFloat(gray.h) - 6, width: text.width + 120, height: 6))
    guard !l.isEmpty else { return false }
    let paper = Double(l[l.count * 7 / 10])
    return Double(l[l.count / 100]) < 0.6 * paper && Double(l[l.count * 4 / 10]) > 0.8 * paper
}

/// Spreads out from the writing over paper-bright cells to find the page, so symbols the text reader misses are kept.
/// fading: follow light that falls off little by little too, and stop only where the brightness drops at once, as at the edge of a page.
private func pageArea(_ gray: Gray, around text: [CGRect], level: Double, fading: Bool = false) -> CGRect {
    let cell = 24, columns = gray.w / cell, rows = gray.h / cell
    var light = [Double](repeating: 0, count: columns * rows)
    for r in 0..<rows {
        for c in 0..<columns {
            var seen: [UInt8] = []
            for y in stride(from: r * cell, to: (r + 1) * cell, by: 4) {
                for x in stride(from: c * cell, to: (c + 1) * cell, by: 4) { seen.append(gray.px[y * gray.w + x]) }
            }
            // The typical brightness, not the brightest dot, or the search leaks across arms and sleeves beside the page.
            light[r * columns + c] = Double(seen.sorted()[seen.count / 2])
        }
    }
    var queue: [Int] = [], seen = Set<Int>()
    for box in text {
        let c = min(columns - 1, max(0, Int(box.midX) / cell)), r = min(rows - 1, max(0, (gray.h - Int(box.midY)) / cell))
        if seen.insert(r * columns + c).inserted { queue.append(r * columns + c) }
    }
    var area = CGRect.null
    while let i = queue.popLast() {
        let r = i / columns, c = i % columns
        area = area.union(CGRect(x: c * cell, y: gray.h - (r + 1) * cell, width: cell, height: cell))
        for (dr, dc) in [(0, 1), (0, -1), (1, 0), (-1, 0)] where (0..<rows).contains(r + dr) && (0..<columns).contains(c + dc) {
            let j = (r + dr) * columns + c + dc
            if light[j] > 0.8 * level || fading && light[j] > max(0.9 * light[i], 0.3 * level), seen.insert(j).inserted { queue.append(j) }
        }
    }
    return area
}

/// Sharp ink goes from paper to pen within a few pixels.
private func blurred(_ gray: Gray, _ text: [CGRect]) -> Bool {
    var widths: [Double] = []
    for box in text {
        let x0 = max(2, Int(box.minX)), x1 = min(gray.w - 2, Int(box.maxX)), y0 = max(0, gray.h - Int(box.maxY)), y1 = min(gray.h, gray.h - Int(box.minY))
        guard x1 - x0 > 8, y1 > y0 else { continue }
        var steepest: [Int] = [], low = 255, high = 0
        for y in y0..<y1 {
            var best = 0
            for x in x0..<x1 {
                let i = y * gray.w + x
                best = max(best, abs(Int(gray.px[i + 1]) - Int(gray.px[i - 1])))
                low = min(low, Int(gray.px[i])); high = max(high, Int(gray.px[i]))
            }
            steepest.append(best)
        }
        steepest.sort()
        widths.append(2 * Double(high - low) / Double(max(1, steepest[steepest.count * 3 / 4])))
    }
    widths.sort()
    return !widths.isEmpty && widths[widths.count / 2] > 7
}

/// Enlarged handwriting as chalk on a blackboard. On film of a real desk, cleaning the paper first let about a fifth more characters be read.
func blackboard(_ page: CIImage, by zoom: CGFloat) -> CIImage {
    let flat = page.transformed(by: CGAffineTransform(translationX: -page.extent.minX, y: -page.extent.minY))
    return flat.applyingFilter("CILanczosScaleTransform", parameters: ["inputScale": max(1, zoom)])
        .applyingFilter("CIDocumentEnhancer", parameters: ["inputAmount": 1.0]).applyingFilter("CIColorInvert")
}

/// Where the page was the last time it was read, in fractions of the camera's picture, and whether part of it was in shadow.
struct PagePlace {
    let area: CGRect, shaded: Bool
    /// raw is the picture before its light was evened out.
    init?(_ seen: Look, raw: CIImage) {
        let size = raw.extent.size, c = seen.crop
        guard !seen.text.isEmpty, c.width > 200, c.height > 100 else { return nil }
        let r = seen.flipped ? CGRect(x: size.width - c.maxX, y: size.height - c.maxY, width: c.width, height: c.height) : c
        let l = Gray(raw.cropped(to: r), scale: 0.05).px.sorted()
        // Seen at an angle, up to a third of this box is desk and hands, so anything darker beyond that is shade.
        shaded = Double(l[l.count * 45 / 100]) < 0.75 * Double(l[l.count * 9 / 10])
        area = CGRect(x: r.minX / size.width, y: r.minY / size.height, width: r.width / size.width, height: r.height / size.height)
    }
}

/// A quick guess while waiting: is there something as bright as paper here? p is a fraction of the picture.
/// The finger covers part of the page, and with a pen the fingertip is well above the pen's tip, so just above and below count too.
/// In uneven light brightness says little, so where the page was last read counts instead.
/// facing: the camera faces the user across the page, as Desk View does, so the page is low in the picture and a face or a shirt is high.
func looksLikePaper(_ pixels: CVPixelBuffer, at p: CGPoint, page: PagePlace?, facing: Bool) -> Bool {
    if facing, p.y > 0.5 || p.y < 0.03 { return false }   // below that is a hand on its way to the laptop; the farthest real tap on film was at 0.036
    if let page, page.shaded, page.area.contains(p) || page.area.contains(CGPoint(x: p.x, y: p.y - penReach)) { return true }
    let image = CIImage(cvPixelBuffer: pixels), size = image.extent.size
    let near = Gray(image.cropped(to: CGRect(x: 0, y: 0, width: size.width, height: facing ? size.height / 2 : size.height)), scale: 0.05).px.sorted(), level = Double(near[near.count * 85 / 100])
    return [0, -penReach, 0.04].contains { dy in
        let spot = CGRect(x: p.x * size.width - 90, y: (p.y + dy) * size.height - 60, width: 180, height: 120).intersection(image.extent).integral
        guard !spot.isEmpty else { return false }
        let l = Gray(image.cropped(to: spot), scale: 0.25).px.sorted()
        return Double(l[l.count * 7 / 10]) > 0.8 * level
    }
}
let penReach: CGFloat = 0.05   // how far a pen's tip can be from the fingertip, as a fraction of the picture's height

/// Whether there is paper at a point, so a hand moving over the desk, a keyboard or a shirt isn't taken for a tap.
func paperAt(_ p: CGPoint, in seen: Look) -> Bool {
    let r = seen.upright.extent.width / 60, spot = CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r).intersection(seen.upright.extent).integral
    guard !spot.isEmpty, seen.crop.contains(p) else { return false }
    let l = Gray(seen.upright.cropped(to: spot)).px.sorted()
    return !l.isEmpty && Double(l[l.count / 2]) > 0.6 * seen.paper
}

/// The writing a drag picked out: a piece of one line if it went sideways, or whole lines if it went up or down.
func section(of seen: Look) -> (area: CGRect, sideways: Bool)? {
    guard let a = seen.tap, let b = seen.slide, seen.crop.contains(a), seen.crop.contains(b) else { return nil }
    let heights = seen.text.map(\.height).sorted(), line = heights.isEmpty ? 40 : heights[heights.count / 2]
    let low = min(a.y, b.y), high = max(a.y, b.y), left = min(a.x, b.x), right = max(a.x, b.x)
    if right - left < high - low {
        let lines = seen.text.filter { $0.midY > low - line * 0.4 && $0.midY < high + line * 0.4 }
        let all = lines.reduce(CGRect(x: seen.crop.minX, y: low, width: seen.crop.width, height: high - low)) { $0.union($1) }
        return (all.insetBy(dx: 0, dy: -line * 0.3).intersection(seen.crop), false)
    }
    // A fingertip sits on or just under what it follows, so the line above it is the likelier one, even a couple of lines up.
    let y = (a.y + b.y) / 2
    func distance(_ r: CGRect) -> CGFloat { y < r.minY ? r.minY - y : y <= r.maxY ? 0 : 2 * (y - r.maxY) }
    let near = seen.text.filter { $0.maxX > left && $0.minX < right && distance($0) < 3 * line }.min { distance($0) < distance($1) }
    var area = CGRect(x: left, y: near?.minY ?? y - line * 0.2, width: right - left, height: near?.height ?? line * 1.4).insetBy(dx: 0, dy: -line * 0.15)
    // Widen each end to a gap between symbols, so none is cut in half.
    let reach = line * 1.2, strip = CGRect(x: area.minX - reach, y: area.minY, width: area.width + 2 * reach, height: area.height).intersection(seen.crop).integral
    let gray = Gray(seen.upright.cropped(to: strip)), sorted = gray.px.sorted(), dark = Double(sorted[sorted.count * 8 / 10]) * 0.65
    func inked(_ x: Int) -> Bool { (0..<gray.h).contains { Double(gray.px[$0 * gray.w + x]) < dark } }
    var x0 = min(gray.w - 1, max(0, Int(area.minX - strip.minX))), x1 = min(gray.w - 1, max(0, Int(area.maxX - strip.minX)))
    while x0 > 0, inked(x0) { x0 -= 1 }
    while x1 < gray.w - 1, inked(x1) { x1 += 1 }
    area.origin.x = strip.minX + CGFloat(x0) - 4; area.size.width = CGFloat(x1 - x0) + 8
    return (area.intersection(seen.crop), true)
}
