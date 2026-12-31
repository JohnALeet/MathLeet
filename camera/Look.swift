// Looks at one camera frame: which way up the page is, where the writing is, and what is stopping it being read.
import CoreImage
import Vision

let ciContext = CIContext()

private struct Bitmap {
    let w: Int, h: Int
    var rgba: [UInt8]

    init(_ image: CIImage, scale: CGFloat = 1) {
        let moved = image.transformed(by: CGAffineTransform(translationX: -image.extent.minX, y: -image.extent.minY))
            .transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        w = max(1, Int((image.extent.width * scale).rounded(.down)))
        h = max(1, Int((image.extent.height * scale).rounded(.down)))
        rgba = [UInt8](repeating: 0, count: w * h * 4)
        ciContext.render(moved, toBitmap: &rgba, rowBytes: w * 4, bounds: CGRect(x: 0, y: 0, width: w, height: h),
                         format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
    }
}

struct Gray {
    let w: Int, h: Int
    var px: [UInt8]
    init(w: Int, h: Int, px: [UInt8]) { self.w = w; self.h = h; self.px = px }

    init(_ image: CIImage, scale: CGFloat = 1) {
        let map = Bitmap(image, scale: scale), rgba = map.rgba
        (w, h) = (map.w, map.h)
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
    var faces: [CGRect]? = nil   // padded upright boxes; nil if Vision could not check this frame
    var paper = 0.0              // how bright the page is
    var flipped = false           // upright was turned around
    var tap: CGPoint?             // where the page was tapped, in upright's coordinates
    var slide: CGPoint?           // where a drag that began at tap ended
    var edgeless = false          // paper runs past every side of the picture, and several lines of handwriting are on it
    var all = false               // the user asked for the whole page to be checked without tapping a place
    var wish: String?             // what the user chose to do with a drag, if not a check
    var text: [CGRect] = []       // the lines of writing that were recognized
    var cropText: [CGRect] = []   // every recognized box the original webcam crop would show, including separate notes
    var pointing = false          // a hand is on the page
    var score = 0.0              // how much writing was read, and how surely
    var mayClear = false          // the problem is blur or darkness, which can pass by itself; a cut-off page stays cut off
    var sheet: CGPath?            // webcam or phone: the light sheet that everything else was painted over around, in upright's coordinates
    var elsewhere = false         // letters were read outside the crop too, so they may have decided which way up the picture is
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
/// turned says which way up the page was the last time it could be read, or nil when nothing is known about that.
/// raw is the picture before its light was evened out.
func look(at frame: CIImage, tap: CGPoint? = nil, turned: Bool? = nil, raw: CIImage? = nil) -> Look {
    var first = readPage(frame, tap: tap, turned: turned)
    guard !deskView, let faces = first.faces else { return first }
    // A webcam or a phone sees more than the desk. The clearest letters can be on a shirt or a chair, while the light washes out the writing on the
    // page, and a face may be in view. So unless what was read is plainly a page, look for a light sheet and at nothing else.
    let raw = raw ?? frame, size = frame.extent.size, all = CGRect(origin: .zero, size: size)
    func turn(_ r: CGRect) -> CGRect { first.flipped ? CGRect(x: size.width - r.maxX, y: size.height - r.maxY, width: r.width, height: r.height) : r }
    let words = first.text.map(turn), crop = turn(first.crop)
    let plain = first.crop.isEmpty ? 0 : plainness(PageOutline(crop: first.crop, shape: CGPath(rect: first.crop, transform: nil), score: 0, why: ""), in: first, raw: raw)
    let light = lightSheets(raw, faces: faces.map(turn)), sheets = light.filter { !$0.covered }.map(\.path)
    func held(_ s: CGPath) -> Int { words.filter { s.contains(CGPoint(x: $0.midX, y: $0.midY)) }.count }
    if !first.crop.isEmpty, !words.isEmpty {   // no face in the way, and something was read
        let home = sheets.max { held($0) < held($1) }
        if let home, 2 * held(home) > words.count, first.problem != nil { return first }   // it was read on the sheet, so what is wrong is wrong with the page
        if first.problem == nil, plain >= 0.7 {
            // In deep shade only the lit part of a page is a light sheet. Then what was read around the writing is better.
            let onPage = words + first.cropText.map(turn)
            // Letters elsewhere can turn the picture the wrong way up or narrow the crop. The sheet alone is better then, if it has all the writing.
            let whole = first.elsewhere && home.map { h in onPage.allSatisfy { h.contains(CGPoint(x: $0.midX, y: $0.midY)) } } == true
            let same = sheets.contains { let b = $0.boundingBoxOfPath, both = b.intersection(crop); return both.width * both.height > 0.3 * b.width * b.height }
            // Words on another light sheet, such as a white shirt, aren't on this page. Words just past the page's edge are.
            let apart = home.map { h in held(h) > 0 && words.contains { let p = CGPoint(x: $0.midX, y: $0.midY); return !h.contains(p) && light.contains { $0.path.contains(p) } } } ?? false
            if !whole, !apart, same || sheets.isEmpty { return first }
        }
    }
    // White and cream pages in drawings were a "document" with 0.35 or more. Shirts, walls, an empty notebook and one bright yellow page had 0.22 or less.
    let pages = sheets.compactMap { s -> (path: CGPath, near: Bool, sure: Float)? in
        let sure = labels(raw, in: s.boundingBoxOfPath.integral.intersection(all))?.filter { ["document", "handwriting"].contains($0.name) }.map(\.sure).max() ?? 0
        return sure >= 0.3 ? (s, tap.map { t in s.contains(t) } ?? false, sure) : nil
    }
    guard let page = pages.max(by: { $0.near != $1.near ? $1.near : $0.sure < $1.sure })?.path else {
        if first.problem == nil, plain < 0.35 {   // letters on something dark, and no page anywhere (REQ-117)
            first.crop = .zero; first.problem = "I can't see a page. Put it in view, with its edges showing."
        }
        return first
    }
    // Everything around the sheet is painted over, so nothing else can be read, taken for the page or saved.
    let gray = CGColorSpaceCreateDeviceGray()
    guard let ctx = CGContext(data: nil, width: Int(size.width), height: Int(size.height), bitsPerComponent: 8, bytesPerRow: 0, space: gray, bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return first }
    ctx.setFillColor(CGColor(gray: 1, alpha: 1)); ctx.addPath(page); ctx.fillPath()
    guard let mask = ctx.makeImage() else { return first }
    let alone = frame.applyingFilter("CIBlendWithMask", parameters: [kCIInputBackgroundImageKey: CIImage(color: CIColor(red: 0.2, green: 0.2, blue: 0.2)).cropped(to: all), kCIInputMaskImageKey: CIImage(cgImage: mask)]).cropped(to: all)
    var second = readPage(alone, tap: tap, turned: turned, painted: true)
    guard second.faces?.isEmpty == true else { return first }
    if second.text.isEmpty {   // too faint for this reader, but not for the coach
        second = Look(upright: turned == true ? alone.oriented(.down) : alone)
        (second.flipped, second.faces) = (turned == true, [])
        let light = Gray(raw.cropped(to: page.boundingBoxOfPath.integral.intersection(all)), scale: 0.1).px.sorted()
        second.paper = light.isEmpty ? 0 : Double(light[light.count * 8 / 10])
    }
    var over = CGAffineTransform(a: -1, b: 0, c: 0, d: -1, tx: size.width, ty: size.height)
    guard let shape = second.flipped ? page.copy(using: &over) : page else { return first }
    second.sheet = shape
    second.crop = shape.boundingBoxOfPath.integral.intersection(all)
    second.cropText = second.text
    return second
}

/// A face that the tests say is there, as fractions of the picture. No test has a picture of a person.
var testFace: CGRect?

private func readPage(_ frame: CIImage, tap: CGPoint?, turned: Bool?, painted: Bool = false) -> Look {
    let size = frame.extent.size, straight = Gray(frame), around = Gray(w: straight.w, h: straight.h, px: straight.px.reversed())
    let whole = CGRect(origin: .zero, size: size), views = [(straight, frame, CGImagePropertyOrientation.up), (around, frame.oriented(.down), .up)]
    func pixels(_ r: CGRect) -> CGRect { CGRect(x: r.minX * size.width, y: r.minY * size.height, width: r.width * size.width, height: r.height * size.height) }

    func faceBoxes(flipped: Bool) -> [CGRect]? {
        let request = VNDetectFaceRectanglesRequest()
        do { try VNImageRequestHandler(ciImage: frame, options: [.ciContext: ciContext]).perform([request]) }
        catch { return nil }
        return ((request.results ?? []).map(\.boundingBox) + (painted ? [] : [testFace].compactMap { $0 })).map {
            let r = pixels($0).insetBy(dx: -40, dy: -40)
            return flipped ? CGRect(x: size.width - r.maxX, y: size.height - r.maxY, width: r.width, height: r.height) : r
        }
    }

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
    // Faint writing gives a few wrong letters both ways up. So a page is only taken to have been turned around since the last time when that is clear.
    if let turned, flipped != turned, total(best[flipped ? 1 : 0]) < 1.5 * total(best[turned ? 1 : 0]) + 12 { flipped = turned }
    func seenFrom(_ p: CGPoint) -> CGPoint { flipped ? CGPoint(x: size.width - p.x, y: size.height - p.y) : p }
    let text = mainGroup(best[flipped ? 1 : 0], near: tap.map(seenFrom))
    func writingInCrop(_ view: Look) -> [CGRect] {
        guard !deskView else { return [] }
        return ways[view.flipped ? 1 : 0].map { $0.box.intersection(view.crop) }.filter { !$0.isEmpty }
    }
    if let tap, let page = barePage(straight, at: tap), text.isEmpty || !text.reduce(CGRect.null, { $0.union($1) }).insetBy(dx: -300, dy: -300).contains(seenFrom(tap)) {
        // Paper was tapped, but no writing near it could be read. Send the page anyway: the coach may read more than this can.
        flipped = turned == true
        var result = Look(upright: flipped ? frame.oriented(.down) : frame)
        (result.flipped, result.paper) = (flipped, page.level)
        result.crop = (flipped ? CGRect(x: size.width - page.area.maxX, y: size.height - page.area.maxY, width: page.area.width, height: page.area.height) : page.area).integral
        result.problem = advice("I can see your page, but the writing is hard to read. Bring it closer to the laptop.", else: "I can see your page, but the writing is hard to read. Move the camera closer.")
        result.faces = faceBoxes(flipped: flipped)
        if result.faces?.contains(where: { $0.intersects(result.crop) }) != false { (result.crop, result.problem) = (.zero, advice("Your face is in the picture. Tilt the lid down a little.", else: "Your face is in the picture. Point the camera at the page only.")) }
        result.cropText = writingInCrop(result)
        return result
    }
    let gray = flipped ? around : straight, upright = flipped ? frame.oriented(.down) : frame
    var result = Look(upright: upright)
    (result.flipped, result.score) = (flipped, total(best[flipped ? 1 : 0]))

    let hands = VNDetectHumanHandPoseRequest()
    try? VNImageRequestHandler(ciImage: upright, options: [.ciContext: ciContext]).perform([hands])
    result.faces = faceBoxes(flipped: flipped)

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
    guard let faces = result.faces else { result.crop = .zero; result.problem = "I couldn't check the page. Hold still for a moment."; return result }
    for box in faces {
        if result.crop.intersects(box) { result.crop = textArea.insetBy(dx: -60, dy: -60) }
        if result.crop.intersects(box) {
            result.problem = advice("Your face is in the picture. Tilt the lid down a little.", else: "Your face is in the picture. Point the camera at the page only.")
            result.crop = .zero   // nothing here may be saved, even if the photo is forced
            return result
        }
    }
    result.crop = result.crop.intersection(upright.extent).integral

    result.cropText = writingInCrop(result)
    result.elsewhere = result.cropText.count < ways[flipped ? 1 : 0].count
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

/// REQ-117. Both the crop and the closed outline use upright pixels, not camera fractions.
struct PageOutline {
    var crop: CGRect
    var shape: CGPath
    var score: Double
    var why: String
}

/// Measure *across* each proposed edge. Compare the paper on its inside with the desk
/// outside. Along the inside, look for lines or fine ink separated by areas of plain paper.
private func pageSigns(_ map: Bitmap, in frame: CGRect, corners: [CGPoint]) -> (edges: Int, paper: Int, ruled: Int, rules: Int, ink: Int, gutter: Bool) {
    func mix(_ a: CGPoint, _ b: CGPoint, _ t: CGFloat) -> CGPoint {
        CGPoint(x: a.x + t * (b.x - a.x), y: a.y + t * (b.y - a.y))
    }
    func sample(_ u: CGFloat, _ v: CGFloat) -> (light: Int, color: Int)? {
        let p = mix(mix(corners[0], corners[1], u), mix(corners[3], corners[2], u), v)
        guard frame.contains(p) else { return nil }
        let x = min(map.w - 1, Int((p.x - frame.minX) / frame.width * CGFloat(map.w)))
        let y = min(map.h - 1, Int((frame.maxY - p.y) / frame.height * CGFloat(map.h)))
        let i = 4 * (y * map.w + x), r = Int(map.rgba[i]), g = Int(map.rgba[i + 1]), b = Int(map.rgba[i + 2])
        return ((r + 2 * g + b) / 4, max(r, g, b) - min(r, g, b))
    }
    var edges = 0
    for side in 0..<4 {
        var contrast = 0
        for k in 1...11 {
            let t = CGFloat(k) / 12
            func sideAt(_ d: CGFloat) -> (light: Int, color: Int)? {
                switch side {
                case 0: return sample(t, d)
                case 1: return sample(1 - d, t)
                case 2: return sample(t, 1 - d)
                default: return sample(d, t)
                }
            }
            if let a = sideAt(0.025), let b = sideAt(-0.025), a.light - b.light > 12 || b.color - a.color > 16 { contrast += 1 }
        }
        if contrast >= 6 { edges += 1 }
    }
    // Work in the quadrilateral, so lines foreshortened by the low camera still run
    // roughly along a row. A gutter is one dark valley that persists down the spread.
    var neutral = 0, ruled = 0, rules = 0, lastRule = -2, ink = 0, valleys = [Int](repeating: 0, count: 49)
    for j in 1...64 {
        let v = CGFloat(j) / 65
        var across = 0, strokes = 0
        for i in 1...48 {
            let u = CGFloat(i) / 49
            guard let a = sample(u, v) else { continue }
            if a.light > 82 && a.color < max(34, a.light / 4) { neutral += 1 }
            func dip(_ du: CGFloat, _ dv: CGFloat, _ depth: Int) -> Bool {
                guard let l = sample(u - du, v - dv), let r = sample(u + du, v + dv) else { return false }
                return min(l.light, r.light) - a.light > depth
            }
            if dip(0, 0.012, 14) { across += 1 }
            if dip(0.008, 0, 32) { strokes += 1 }
            if (14...35).contains(i), dip(0.045, 0, 18) { valleys[i] += 1 }
        }
        if across >= 15 { ruled += 1 }
        if across >= 28 {   // count separate long rules, not adjacent samples of one stripe
            if j - lastRule >= 2 { rules += 1 }; lastRule = j
        }
        if (2...18).contains(strokes) { ink += 1 }
    }
    return (edges, neutral * 100 / (64 * 48), ruled, rules, ink, valleys.max()! >= 42)
}

/// Look for a short contact between two substantial silhouettes. Use the outer spans,
/// not counts of pale cells: a line of ink inside the page is not a cut in its outline.
private func tappedLobe(_ part: [Int], width: Int, depth: Int, at touch: Int, minimum: Int, tone: (Int, Bool) -> Int) -> [Int] {
    for sideways in [true, false] {
        func axis(_ i: Int) -> Int { sideways ? i % width : i / width }
        let n = sideways ? width : depth
        var low = [Int](repeating: max(width, depth), count: n), high = [Int](repeating: -1, count: n)
        for i in part {
            let x = axis(i), y = sideways ? i / width : i % width
            low[x] = min(low[x], y); high[x] = max(high[x], y)
        }
        guard n > 10 else { continue }
        for x in 5..<(n - 5) where abs(axis(touch) - x) > 4 {
            let a = x - 4, b = x + 4, left = high[a] - low[a] + 1, right = high[b] - low[b] + 1
            let small = min(left, right), overlap = min(high[a], high[b]) - max(low[a], low[b]) + 1
            let contact = min(high[x - 1], high[x]) - max(low[x - 1], low[x]) + 1
            // Aligned leaves (or one interrupted by a hand or pen) have similar outlines
            // either side of the gap. Require an offset neighbor or a much smaller object.
            guard small >= 8, contact > 0 else { continue }
            let neck = 4 * contact <= small && (3 * overlap < small || 2 * small < max(left, right))
            if !neck {
                // A wider seam counts only between offset silhouettes, with a sharp,
                // consistent change in paper tone (not the dark center of a gutter).
                guard overlap >= 6, 3 * overlap < 2 * small else { continue }
                func step(tint: Bool) -> Bool {
                    var up = 0, down = 0
                    for y in max(low[a], low[b])...min(high[a], high[b]) {
                        func value(_ u: Int) -> Int { tone(sideways ? y * width + u : u * width + y, tint) }
                        let l = value(a), r = value(b)
                        if abs(value(x - 1) - l) < 12 && abs(value(x) - r) < 12 {
                            if r - l > 30 { up += 1 }; if l - r > 30 { down += 1 }
                        }
                    }
                    return max(up, down) * 4 >= 3 * overlap
                }
                guard step(tint: true) || step(tint: false) else { continue }
            }
            let before = part.filter { axis($0) < x }, after = part.filter { axis($0) >= x }
            guard min(before.count, after.count) >= minimum else { continue }
            // A hand can distort a few adjacent columns. If the full lobes still line
            // up like notebook leaves, leave the original component alone.
            guard let lo1 = low[..<x].min(), let lo2 = low[x...].min(),
                  let hi1 = high[..<x].max(), let hi2 = high[x...].max() else { continue }
            let shorter = min(hi1 - lo1, hi2 - lo2)
            if 3 * (min(hi1, hi2) - max(lo1, lo2)) < 2 * shorter || 2 * shorter < max(hi1 - lo1, hi2 - lo2) {
                return axis(touch) < x ? before : after
            }
        }
    }
    return part
}

/// The sheet lying on the desk, found by its color: white and yellow paper have about as much red as green, and wood, skin and most cloth have more red.
/// On film a real notebook and a yellow pad at a low angle, with hands on them, have no straight outline that Vision can find.
private func paleSheet(_ seen: Look, tap: CGPoint?) -> (page: PageOutline?, why: String) {
    let frame = seen.upright.extent, cell: CGFloat = 8, map = Bitmap(seen.upright, scale: 1 / cell), w = map.w, deep = min(map.h, Int(0.38 * Double(map.h)))
    // Row 0 is the top of the picture. The desk is at the top when the picture was turned around.
    let first = seen.flipped ? 0 : map.h - deep
    var light = [Int](repeating: 0, count: w * deep)
    for i in 0..<(w * deep) {
        let k = 4 * (i + first * w), r = Int(map.rgba[k]), g = Int(map.rgba[k + 1]), b = Int(map.rgba[k + 2])
        if 100 * (r - g) <= 9 * r, 100 * (b - g) <= 9 * max(b, 1), 10 * b > 4 * g { light[i] = (r + 2 * g + b) / 4 }
    }
    let lit = light.filter { $0 > 0 }.sorted()
    guard lit.count > w * deep / 50, case let level = lit[lit.count * 9 / 10], level > 90 else { return (nil, "pale_dark") }
    let pale = light.map { 100 * $0 > 55 * level }
    // Take one cell off all around, so a thin bright line doesn't join the page to something else.
    var open = pale
    for y in 0..<deep { for x in 0..<w where pale[y * w + x] {
        if x == 0 || x == w - 1 || !pale[y * w + x - 1] || !pale[y * w + x + 1] || y > 0 && !pale[(y - 1) * w + x] || y < deep - 1 && !pale[(y + 1) * w + x] { open[y * w + x] = false }
    } }
    var sheets: [[Int]] = [], done = [Bool](repeating: false, count: w * deep)
    for start in open.indices where open[start] && !done[start] {
        var part = [start], at = 0
        done[start] = true
        while at < part.count {
            let i = part[at], x = i % w; at += 1
            for n in [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w] where n >= 0 && n < open.count && open[n] && !done[n] { done[n] = true; part.append(n) }
        }
        if part.count * 100 >= map.w * map.h { sheets.append(part) }   // at least 1 % of the picture
    }
    func spot(_ i: Int) -> CGPoint { CGPoint(x: frame.minX + (CGFloat(i % w) + 0.5) * cell, y: frame.maxY - (CGFloat(i / w + first) + 0.5) * cell) }
    func away(_ part: [Int]) -> CGFloat { tap.map { t in part.map { hypot(spot($0).x - t.x, spot($0).y - t.y) }.min()! } ?? 0 }
    // The page reaches down near the laptop. A shirt behind the desk doesn't.
    sheets = sheets.filter { part in part.contains { seen.flipped ? $0 / w < deep * 55 / 100 : $0 / w > deep * 45 / 100 } }
    guard var part = sheets.min(by: { let (a, b) = (away($0), away($1)); return abs(a - b) > cell ? a < b : $0.count > $1.count }) else { return (nil, "pale_none") }
    // Only cut a bounded object under the finger, never turn a wall or desk running
    // out of the search band into a bounded sheet by throwing away its other half.
    if let tap, let touch = part.first(where: { hypot(spot($0).x - tap.x, spot($0).y - tap.y) <= 2 * cell }),
       !part.contains(where: { $0 % w < 3 || $0 % w >= w - 3 || (seen.flipped ? $0 / w >= deep - 2 : $0 / w < 2) }) {
        part = tappedLobe(part, width: w, depth: deep, at: touch, minimum: map.w * map.h / 100) { i, tint in
            let k = 4 * (i + first * w)
            let r = Int(map.rgba[k]), b = Int(map.rgba[k + 2])
            return tint ? r - b : (r + 2 * Int(map.rgba[k + 1]) + b) / 4
        }
    }
    // Its outline, with straight lines across whatever a hand hides.
    let points = part.map(spot).sorted { $0.x != $1.x ? $0.x < $1.x : $0.y < $1.y }
    func half(_ p: [CGPoint]) -> [CGPoint] {
        var out: [CGPoint] = []
        for q in p {
            while out.count > 1, case let (a, b) = (out[out.count - 2], out[out.count - 1]), (b.x - a.x) * (q.y - a.y) - (b.y - a.y) * (q.x - a.x) <= 0 { out.removeLast() }
            out.append(q)
        }
        return Array(out.dropLast())
    }
    let corners = half(points) + half(points.reversed())
    guard corners.count > 2 else { return (nil, "pale_line") }
    let hull = CGMutablePath(); hull.addLines(between: corners); hull.closeSubpath()
    var area: CGFloat = 0
    for (a, b) in zip(corners, corners.dropFirst() + corners.prefix(1)) { area += (a.x * b.y - b.x * a.y) / 2 }
    let solid = CGFloat(part.count) * cell * cell / max(area, 1), box = hull.boundingBoxOfPath
    let code = String(format: "pale_%.0f_%.2f", away(part), solid)
    // A desk or a wall of this color goes on past both sides, so it has no edges to go by.
    guard solid > 0.45, !(box.minX < frame.minX + 3 * cell && box.maxX > frame.maxX - 3 * cell) else { return (nil, code) }
    // Cloth and walls go on past the far side of the desk. A page ends before it.
    let far = seen.flipped ? deep - 1 : 0, beyond = part.filter { abs($0 / w - far) <= 1 }.map { $0 % w }
    guard CGFloat(Set(beyond).count) * cell < 0.3 * box.width else { return (nil, code + "_beyond") }
    // Follow the page's own curved edge, and the straight line only where something as large as a hand hides it.
    var low = [Int: CGFloat](), high = [Int: CGFloat]()
    for i in part { let y = spot(i).y, x = i % w; low[x] = min(low[x] ?? y, y); high[x] = max(high[x] ?? y, y) }
    func line(_ x: CGFloat) -> (CGFloat, CGFloat) {
        var (a, b) = (CGFloat.infinity, -CGFloat.infinity)
        for (p, q) in zip(corners, corners.dropFirst() + corners.prefix(1)) where min(p.x, q.x) <= x && x <= max(p.x, q.x) {
            for y in p.x == q.x ? [p.y, q.y] : [p.y + (q.y - p.y) * (x - p.x) / (q.x - p.x)] { (a, b) = (min(a, y), max(b, y)) }
        }
        return (a, b)
    }
    var under: [CGPoint] = [], over: [CGPoint] = []
    for column in Int(box.minX - frame.minX) / Int(cell)...Int(box.maxX - frame.minX) / Int(cell) {
        let x = spot(column).x
        guard x >= box.minX, x <= box.maxX, case let (a, b) = line(x), a <= b else { continue }
        under.append(CGPoint(x: x, y: low[column].map { $0 - a < 40 ? $0 : a } ?? a)); over.append(CGPoint(x: x, y: high[column].map { b - $0 < 40 ? $0 : b } ?? b))
    }
    guard under.count > 2 else { return (nil, "pale_line") }
    let page = CGMutablePath(); page.addLines(between: under + over.reversed()); page.closeSubpath()
    let shape = page.union(page.copy(strokingWithWidth: 2 * cell, lineCap: .round, lineJoin: .round, miterLimit: 1))   // the cell taken off above
    let desk = CGRect(x: frame.minX, y: seen.flipped ? frame.maxY - CGFloat(deep) * cell : frame.minY, width: frame.width, height: CGFloat(deep) * cell)
    return (PageOutline(crop: shape.boundingBoxOfPath.integral.intersection(desk), shape: shape, score: 0.6 + 0.3 * Double(min(1, solid)), why: code), code)
}

/// What Vision takes a part of the picture for, with how sure it is. Nil when it can't say.
private func labels(_ image: CIImage, in part: CGRect) -> [(name: String, sure: Float)]? {
    let request = VNClassifyImageRequest()
    do { try VNImageRequestHandler(ciImage: image.cropped(to: part).transformed(by: CGAffineTransform(translationX: -part.minX, y: -part.minY)), options: [.ciContext: ciContext]).perform([request]) } catch { return nil }
    return request.results?.map { ($0.identifier.lowercased(), $0.confidence) }
}

/// tap is in upright pixels. It chooses between verified leaves; it cannot verify one.
func outline(_ seen: Look, tap: CGPoint?) -> (page: PageOutline?, why: String) {
    let image = seen.upright, frame = image.extent
    if let sheet = seen.sheet { return (PageOutline(crop: seen.crop, shape: sheet, score: 1, why: "sheet_1"), "sheet_1") }
    guard let faces = seen.faces else { return (nil, "face_check_0") }
    let band = CGRect(x: frame.minX, y: seen.flipped ? frame.midY : frame.minY, width: frame.width, height: frame.height / 2)
    let middle = CGPoint(x: seen.crop.midX, y: seen.crop.midY)
    let spots = seen.text.isEmpty ? [middle] : seen.text.map { CGPoint(x: $0.midX, y: $0.midY) }
    if deskView {
        let sheet = paleSheet(seen, tap: tap)
        // Real pages on film were a "document" with 0.74 or more. A mug, a sleeve, a keyboard and a blank white thing were not.
        if let page = sheet.page, !faces.contains(where: { $0.intersects(page.crop) }),
           labels(image, in: page.crop)?.contains(where: { ["document", "handwriting"].contains($0.name) && $0.sure > 0.5 }) == true { return sheet }
    }
    var choices: [(page: PageOutline, near: Bool)] = [], why = "no_outline_0", peak: Float = 0
    var clipped: CGRect?   // a verified patch of paper running into the far edge of the desk band
    // The old close-up test for webcams and phones has no assumptions about where the desk is.
    func rectangle(_ score: Double, _ why: String) -> PageOutline {
        PageOutline(crop: seen.crop, shape: CGPath(rect: seen.crop, transform: nil), score: score, why: why)
    }
    if !deskView {
        guard !seen.crop.isEmpty, !faces.contains(where: { $0.intersects(seen.crop) }) else { return (nil, "no_crop_0") }
        if seen.edgeless { return (rectangle(1, "lines_1"), "lines_1") }
    }
    var bitmap: Bitmap?
    func consider(_ o: VNRectangleObservation, in part: CGRect, document: Bool) {
        if document { peak = max(peak, o.confidence) }
        let corners = [o.topLeft, o.topRight, o.bottomRight, o.bottomLeft].map { CGPoint(x: part.minX + $0.x * part.width, y: part.minY + $0.y * part.height) }
        // A side along our own search cut is not a page edge. A side along the
        // camera frame may be clipped, provided the page has two edges of its own.
        func along(_ r: CGRect) -> [Bool] {
            let inner = r.insetBy(dx: r.width * 0.03, dy: r.height * 0.03)
            return (0..<4).map { i in
                let p = corners[i], q = corners[(i + 1) % 4]
                return max(p.x, q.x) < inner.minX || min(p.x, q.x) > inner.maxX || max(p.y, q.y) < inner.minY || min(p.y, q.y) > inner.maxY
            }
        }
        let outer = along(frame), cut = along(part)
        let ranPastCut = zip(cut, outer).contains(where: { $0 && !$1 })
        guard outer.filter({ !$0 }).count >= 2 else { return }
        let shape = CGMutablePath()
        shape.addLines(between: corners); shape.closeSubpath()
        let crop = shape.boundingBoxOfPath.integral.intersection(frame), strong = document && o.confidence > 0.8
        let centered = 2 * spots.filter { shape.contains($0) }.count > spots.count
        // OCR boxes are upright, axis-aligned bounds. Check all four corners, not just the center.
        func holds(_ r: CGRect) -> Bool {
            [r.minX, r.maxX].allSatisfy { x in [r.minY, r.maxY].allSatisfy { y in shape.contains(CGPoint(x: x, y: y)) } }
        }
        if !deskView {
            if strong && centered && !ranPastCut {
                let code = String(format: "doc_%.2f", o.confidence)
                // pageCopy paints six pixels inside the rim white. Leave a little paper beyond that.
                let rim = shape.copy(strokingWithWidth: 16, lineCap: .round, lineJoin: .round, miterLimit: 1)
                let mask = shape.union(rim), box = mask.boundingBoxOfPath.integral.intersection(frame)
                let page = seen.cropText.allSatisfy(holds) && !faces.contains(where: { $0.intersects(box) })
                    ? PageOutline(crop: box, shape: mask, score: Double(o.confidence), why: code)
                    : rectangle(Double(o.confidence), code)
                choices.append((page, false))
            }
            return
        }
        guard crop.width >= frame.width * 0.10, crop.height >= frame.height * 0.045 else { return }
        if part != band {   // only finish the SAME sheet that ran into the cut; never start a search in the room
            guard let seed = clipped, strong, centered, !ranPastCut else { return }
            let inside = crop.intersection(band), shared = inside.intersection(seed)
            guard !shared.isEmpty, shared.width * shared.height >= 0.80 * max(seed.width * seed.height, inside.width * inside.height) else { return }
        }
        guard !faces.contains(where: { $0.intersects(crop) }) else { why = "face_1"; return }
        if bitmap == nil { bitmap = Bitmap(image, scale: min(1, 960 / frame.width)) }
        let s = pageSigns(bitmap!, in: frame, corners: corners)
        let code = String(format: "%@_%.2f_%d_%d_%d_%d_%d", document ? "doc" : "leaf", o.confidence, s.edges, s.paper, s.ruled, s.ink, s.gutter ? 1 : 0)
        // A rectangle on a laptop or a shirt is not evidence of a page by itself.
        // Below 0.80 require corroborated edges AND marks on a mostly pale, neutral surface.
        let marks = s.gutter || s.ruled >= 2 || s.ink >= 3
        let usual = s.paper >= 60 && ((strong && (marks || centered && !seen.text.isEmpty) && s.edges >= 1) || (strong && s.paper >= 90 && s.edges >= 2) || (marks && s.edges >= 2))
        if !usual {
            // Same-color desks hide edges; tinted stock fails the neutral test. Require a
            // segmented document with lines on it AND a positive classification of the crop.
            let words = seen.text.filter(holds)
            guard strong, (s.rules >= 3 || lineCount(words, words.map(\.height).max() ?? 0) >= 2),
                  labels(image, in: crop)?.contains(where: { ["document", "handwriting"].contains($0.name) && $0.sure > 0.5 }) == true else { why = code; return }
        }
        if ranPastCut {
            if part == band, seen.crop.height > band.height, crop.height > band.height / 3,
               crop.width * crop.height > (clipped?.width ?? 0) * (clipped?.height ?? 0) { clipped = crop }
            return   // the cut itself must never be returned as the page outline
        }
        let near = tap.map { shape.contains($0) || shape.copy(strokingWithWidth: frame.height * 0.10, lineCap: .round, lineJoin: .round, miterLimit: 1).contains($0) } ?? false
        let score = (strong ? 0.80 : 0.52) + Double(s.edges) * 0.025 + Double(s.paper) * 0.0005 + (s.gutter ? 0.035 : 0) + Double(min(8, s.ink + s.ruled)) * 0.001
        choices.append((PageOutline(crop: crop, shape: shape, score: usual ? score : 0.5, why: code), near))
    }
    func search(_ part: CGRect, leaves: Bool) {
        guard !part.isEmpty else { return }
        let cut = image.cropped(to: part).transformed(by: CGAffineTransform(translationX: -part.minX, y: -part.minY))
        let handler = VNImageRequestHandler(ciImage: cut, options: [.ciContext: ciContext]), doc = VNDetectDocumentSegmentationRequest()
        try? handler.perform([doc])
        for o in doc.results ?? [] { consider(o, in: part, document: true) }
        if leaves {   // either leaf can have straighter edges than the whole open book
            let rects = VNDetectRectanglesRequest()
            rects.minimumAspectRatio = 0.12; rects.minimumSize = 0.07; rects.maximumObservations = 12; rects.quadratureTolerance = 45
            try? handler.perform([rects])
            for o in rects.results ?? [] { consider(o, in: part, document: false) }
        }
    }
    if deskView {
        search(band, leaves: true)
        if let seed = clipped {
            // A close-up sheet can span both halves. Trace it to its far edge in
            // a narrow strip around the sides already found, with the strong model only.
            let room = frame.width * 0.07
            search(CGRect(x: seed.minX - room, y: frame.minY, width: seed.width + 2 * room, height: frame.height).intersection(frame), leaves: false)
        }
    } else {
        search(frame, leaves: false)
        if choices.isEmpty { search(seen.crop.insetBy(dx: -0.15 * seen.crop.width, dy: -0.15 * seen.crop.height).intersection(frame).integral, leaves: false) }
    }
    for choice in choices.sorted(by: { $0.near != $1.near ? $0.near : $0.page.score > $1.page.score }) {
        let best = choice.page
        if deskView {
            // A pale keyboard has straight edges and fine dark marks too. Give the
            // object recognizer the rim of the object, not the student or the room.
            let context = best.crop.insetBy(dx: -best.crop.width * 0.06, dy: -best.crop.height * 0.06).intersection(frame)
            guard let names = labels(image, in: context) else { return (nil, "class_check_0") }
            let objects = ["laptop", "keyboard", "computer", "monitor", "screen", "shirt", "sweater", "clothing", "wall", "desk", "table"]
            if let other = names.first(where: { o in o.sure > 0.65 && objects.contains(where: { o.name.contains($0) }) }) { why = String(format: "nonpaper_%.2f", other.sure); continue }
        }
        return (best, best.why)
    }
    return (nil, why + String(format: "_%.2f", peak))
}

func onSheet(_ seen: Look) -> Bool { outline(seen, tap: seen.tap).page != nil }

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
    if facing, p.y > 0.5 || p.y < (deskView ? 0.004 : 0.03) { return false }   // low Desk View taps on the notebook reached 0.013 on film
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

/// How much of what lies inside the outline is light and plain, from 0 to 1, measured in the picture before its light was evened out:
/// evening makes a dark shirt as light as a page. Paper is as light as the brightest thing near it nearly everywhere, also in dim light and
/// on both sides of a shadow's edge. Cloth with light printing on it is dark right beside the printing.
func plainness(_ page: PageOutline, in seen: Look, raw: CIImage) -> Double {
    let size = raw.extent.size, c = page.crop.intersection(CGRect(origin: .zero, size: size)).integral
    guard c.width >= 64, c.height >= 64 else { return 0 }
    let upright = seen.flipped ? raw.oriented(.down) : raw, gray = Gray(upright.cropped(to: c), scale: 0.5)
    let room = Gray(raw, scale: 0.1).px.sorted(), bright = Double(room[room.count * 95 / 100])
    // The bright level of each square of 64 pixels, counting only what is inside the outline.
    let side = 32, across = (gray.w + side - 1) / side, down = (gray.h + side - 1) / side
    var squares = [[UInt8]](repeating: [], count: across * down)
    for y in stride(from: 0, to: gray.h, by: 2) { for x in stride(from: 0, to: gray.w, by: 2)
        where page.shape.contains(CGPoint(x: c.minX + 2 * CGFloat(x) + 1, y: c.maxY - 2 * CGFloat(y) - 1)) {
        squares[y / side * across + x / side].append(gray.px[y * gray.w + x])
    } }
    let level = squares.map { l in l.count < 16 ? 0 : Double(l.sorted()[l.count * 95 / 100]) }
    var plain = 0, all = 0
    for j in 0..<down { for i in 0..<across {
        var near = 0.0
        for b in max(0, j - 2)...min(down - 1, j + 2) { for a in max(0, i - 2)...min(across - 1, i + 2) { near = max(near, level[b * across + a]) } }
        let enough = max(0.55 * near, 0.2 * bright), square = squares[j * across + i]
        plain += square.filter { Double($0) >= enough }.count; all += square.count
    } }
    return all == 0 ? 0 : Double(plain) / Double(all)
}

/// The light sheets in a webcam's or a phone's picture, wherever they lie: areas about as light as the lightest thing there, with an edge around them.
/// Found by their light alone, because writing that the light washes out can't be read, while a shirt or a chair behind the desk may have clear letters.
/// A face is never part of one, and covered says that a face hides much of it, so it can't be the page. The paths are in the picture's own pixels.
func lightSheets(_ raw: CIImage, faces: [CGRect]) -> [(path: CGPath, covered: Bool)] {
    let cell: CGFloat = 8, map = Bitmap(raw, scale: 1 / cell), w = map.w, h = map.h, frame = raw.extent
    var light = [Int](repeating: 0, count: w * h)
    for i in 0..<(w * h) {
        let r = Int(map.rgba[4 * i]), g = Int(map.rgba[4 * i + 1]), b = Int(map.rgba[4 * i + 2])
        if 100 * (r - g) <= 14 * r, 100 * (b - g) <= 9 * max(b, 1), 10 * b > 4 * g { light[i] = (r + 2 * g + b) / 4 }
    }
    let lit = light.filter { $0 > 0 }.sorted()
    guard lit.count > w * h / 50, case let level = lit[lit.count * 97 / 100], level > 40 else { return [] }
    func spot(_ x: Int, _ y: Int) -> CGPoint { CGPoint(x: frame.minX + CGFloat(x) * cell, y: frame.maxY - CGFloat(y) * cell) }
    var found: [(path: CGPath, covered: Bool)] = []
    // A wall or a pale desk joins up with the page at the low levels and not at the high one.
    for part in [82, 68, 52] {
        let pale = light.map { 100 * $0 > part * level }
        // One cell off all around, so a thin bright line doesn't join the page to something else.
        let open = pale.indices.map { i in
            let x = i % w, y = i / w
            return pale[i] && (x == 0 || pale[i - 1]) && (x == w - 1 || pale[i + 1]) && (y == 0 || pale[i - w]) && (y == h - 1 || pale[i + w])
        }
        var done = [Bool](repeating: false, count: w * h)
        for start in open.indices where open[start] && !done[start] {
            var cells = [start], at = 0
            done[start] = true
            while at < cells.count {
                let i = cells[at], x = i % w; at += 1
                for n in [x > 0 ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w] where n >= 0 && n < open.count && open[n] && !done[n] { done[n] = true; cells.append(n) }
            }
            guard cells.count * 100 >= 2 * w * h else { continue }
            // Straight across whatever a hand or the writing hides: the hull of the corners of its cells, with the cell taken off above.
            var points: [CGPoint] = []
            for (y, row) in Dictionary(grouping: cells, by: { $0 / w }) {
                let x0 = row.min()! % w - 1, x1 = row.max()! % w + 2
                for x in [x0, x1] { for z in [y - 1, y + 2] { points.append(spot(min(w, max(0, x)), min(h, max(0, z)))) } }
            }
            points.sort { $0.x != $1.x ? $0.x < $1.x : $0.y < $1.y }
            let corners = hullHalf(points) + hullHalf(points.reversed())
            guard corners.count > 2 else { continue }
            var area: CGFloat = 0
            for (a, b) in zip(corners, corners.dropFirst() + corners.prefix(1)) { area += (a.x * b.y - b.x * a.y) / 2 }
            let hull = CGMutablePath(); hull.addLines(between: corners); hull.closeSubpath()
            let box = hull.boundingBoxOfPath, sides = [box.minX < frame.minX + 2 * cell, box.maxX > frame.maxX - 2 * cell, box.minY < frame.minY + 2 * cell, box.maxY > frame.maxY - 2 * cell]
            // A wall, a desk or a window runs out of the picture on opposite sides. Clothes and lamps aren't as solid as a sheet.
            guard CGFloat(cells.count) * cell * cell > 0.6 * area, !(sides[0] && sides[1]), !(sides[2] && sides[3]) else { continue }
            guard !found.contains(where: { let b = $0.path.boundingBoxOfPath, both = b.intersection(box); return both.width * both.height > 0.85 * max(b.width * b.height, box.width * box.height) }) else { continue }
            // A face at the rim is cut away. One over the page hides writing, and a page with a hole in it isn't what the student wrote.
            var shape: CGPath = hull
            let over = faces.map { $0.intersection(box) }.filter { !$0.isEmpty }
            let covered = over.map { $0.width * $0.height }.reduce(0, +) >= 0.08 * area
            for face in over { shape = shape.subtracting(CGPath(rect: face, transform: nil)) }
            if !shape.isEmpty { found.append((shape, covered)) }
        }
    }
    return found
}

/// Half of the hull around points sorted from one side to the other.
private func hullHalf(_ points: [CGPoint]) -> [CGPoint] {
    var out: [CGPoint] = []
    for q in points {
        while out.count > 1, case let (a, b) = (out[out.count - 2], out[out.count - 1]), (b.x - a.x) * (q.y - a.y) - (b.y - a.y) * (q.x - a.x) <= 0 { out.removeLast() }
        out.append(q)
    }
    return Array(out.dropLast())
}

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
