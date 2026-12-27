// Remembers the current page on this Mac, so a later photo sends only what is new.
import CoreImage
import Foundation
import simd

enum NewWork { case wholePage, rows(CGRect), nothing }

struct PageMemory {
    let file: URL
    private static let width: CGFloat = 1000

    func forget() { try? FileManager.default.removeItem(at: file) }

    /// Compares a page photo with the last one read. Unsure means the whole page: rereading is better than missing work.
    func compare(_ page: CIImage) -> NewWork {
        guard let old = CIImage(contentsOf: file) else { return .wholePage }
        let scale = Self.width / page.extent.width
        let new = shrink(page, scale)
        let na = Gray(new), nb = Gray(old)
        let a = ink(na), b = ink(nb), near = thicken(a, na.w, na.h, by: 5)
        var strokes: [SIMD2<Float>] = []   // old ink, origin bottom left
        for y in 0..<nb.h { for x in 0..<nb.w where b[y * nb.w + x] { strokes.append([Float(x), Float(nb.h - 1 - y)]) } }
        guard strokes.count > 200 else { return .wholePage }

        func place(_ p: SIMD2<Float>, _ m: simd_float3x3) -> Int? {
            let q = m * SIMD3(p.x, p.y, 1)
            let x = Int((q.x / q.z).rounded()), y = na.h - 1 - Int((q.y / q.z).rounded())
            return (0..<na.w).contains(x) && (0..<na.h).contains(y) ? y * na.w + x : nil
        }
        let tight = thicken(a, na.w, na.h, by: 1)
        func overlap(_ m: simd_float3x3, _ mask: [Bool]) -> Double {
            Double(strokes.reduce(0) { n, p in n + ((place(p, m).map { mask[$0] } ?? false) ? 1 : 0) }) / Double(strokes.count)
        }
        // Rough fit: slide, scale and slightly turn the old writing until most of it lands on the new.
        let sample = stride(from: 0, to: strokes.count, by: max(1, strokes.count / 700)).map { strokes[$0] }
        let wide = thicken(a, na.w, na.h, by: 4)
        var starts: [simd_float3x3] = []
        for turn in stride(from: Float(-0.06), through: 0.061, by: 0.02) {
        var fit = matrix_identity_float3x3, bestHits = -1
        for scale in stride(from: Float(0.9), through: 1.1, by: 0.02) {
            for dx in stride(from: Float(-120), through: 120, by: 6) {
                for dy in stride(from: Float(-120), through: 120, by: 6) {
                    var hits = 0
                    for p in sample {
                        let x = Int((p.x - turn * p.y) * scale + dx), y = na.h - 1 - Int((p.y + turn * p.x) * scale + dy)
                        if x >= 0, x < na.w, y >= 0, y < na.h, wide[y * na.w + x] { hits += 1 }
                    }
                    if hits > bestHits { bestHits = hits; fit = simd_float3x3(rows: [[scale, -turn * scale, dx], [turn * scale, scale, dy], [0, 0, 1]]) }
                }
            }
        }
        starts.append(fit)
        }
        // Fine fit: move each patch of writing onto its match, then find the one tilt that explains them all.
        var patches: [Int: [SIMD2<Float>]] = [:]
        for p in strokes { patches[Int(p.y) / 45 * 100 + Int(p.x) / 90, default: []].append(p) }
        func refine(_ start: simd_float3x3) -> simd_float3x3 {
        var fit = start
        for reach in [24, 12, 6] {
            var from: [SIMD2<Float>] = [], to: [SIMD2<Float>] = []
            for (_, patch) in patches where patch.count > 25 {
                let moved = patch.map { p -> SIMD2<Float> in let q = fit * SIMD3(p.x, p.y, 1); return [q.x / q.z, q.y / q.z] }
                var best = (hits: 0, cost: Int.max, dx: 0, dy: 0)
                for dy in -reach...reach {
                    for dx in -reach...reach {
                        var hits = 0
                        for q in moved {
                            let x = Int(q.x.rounded()) + dx, y = na.h - 1 - Int(q.y.rounded()) - dy
                            if x >= 0, x < na.w, y >= 0, y < na.h, a[y * na.w + x] { hits += 1 }
                        }
                        let cost = dx * dx + dy * dy
                        if hits > best.hits || (hits == best.hits && cost < best.cost) { best = (hits, cost, dx, dy) }
                    }
                }
                guard best.hits * 2 > patch.count else { continue }
                let middle = patch.reduce(SIMD2<Float>.zero, +) / Float(patch.count), landed = moved.reduce(SIMD2<Float>.zero, +) / Float(moved.count)
                from.append(middle); to.append(landed + [Float(best.dx), Float(best.dy)])
            }
            if let better = Self.tilt(from, to), overlap(better, tight) >= overlap(fit, tight) { fit = better }
        }
        return fit
        }
        var fit = matrix_identity_float3x3, closeness = -1.0
        for start in starts {
            let candidate = refine(start), s = overlap(candidate, tight)
            if s > closeness { (fit, closeness) = (candidate, s) }
        }
        let score = overlap(fit, near)
        if ProcessInfo.processInfo.environment["MATHLEET_DEBUG"] != nil { print("debug overlap", score, "tight", closeness) }
        // Most old ink must still be there, or this is another page.
        guard closeness > 0.8 else { return .wholePage }
        var known = [Bool](repeating: false, count: na.w * na.h)
        for p in strokes { if let i = place(p, fit) { known[i] = true } }
        known = thicken(known, na.w, na.h, by: 9)
        var perRow = [Int](repeating: 0, count: na.h)
        for y in 0..<na.h { for x in 0..<na.w where a[y * na.w + x] && !known[y * na.w + x] { perRow[y] += 1 } }
        // Add up neighbouring rows so that one short new symbol still counts but speckle doesn't.
        let sums = (0..<na.h).map { y in perRow[max(0, y - 8)...min(na.h - 1, y + 8)].reduce(0, +) }
        guard let first = sums.firstIndex(where: { $0 > 45 }), let last = sums.lastIndex(where: { $0 > 45 }) else { return .nothing }
        // Keep some of the line above, for context.
        let top = max(0, first - 70), bottom = min(na.h, last + 35)
        return .rows(CGRect(x: page.extent.minX, y: page.extent.minY + CGFloat(na.h - bottom) / scale,
                            width: page.extent.width, height: CGFloat(bottom - top) / scale))
    }

    /// Least-squares perspective transform. Points are scaled to around 1 to keep the sums accurate.
    private static func tilt(_ from: [SIMD2<Float>], _ to: [SIMD2<Float>]) -> simd_float3x3? {
        guard from.count >= 6 else { return nil }
        let unit = 1 / Double(width)
        var m = [[Double]](repeating: [Double](repeating: 0, count: 9), count: 8)
        for (p, q) in zip(from, to) {
            let x = Double(p.x) * unit, y = Double(p.y) * unit, u = Double(q.x) * unit, v = Double(q.y) * unit
            for row in [[x, y, 1, 0, 0, 0, -u * x, -u * y, u], [0, 0, 0, x, y, 1, -v * x, -v * y, v]] {
                for i in 0..<8 { for k in 0..<9 { m[i][k] += row[i] * row[k] } }
            }
        }
        for i in 0..<8 { m[i][i] += 1e-9 }
        for i in 0..<8 {
            let pivot = (i..<8).max { abs(m[$0][i]) < abs(m[$1][i]) }!
            m.swapAt(i, pivot)
            guard abs(m[i][i]) > 1e-12 else { return nil }
            for r in 0..<8 where r != i { let f = m[r][i] / m[i][i]; for k in i..<9 { m[r][k] -= f * m[i][k] } }
        }
        let h = (0..<8).map { m[$0][8] / m[$0][$0] }, w = Double(width)
        // The same page only slides, turns and leans a little. A fit that squashes it flat puts any writing on any other.
        guard (0.7...1.4).contains(h[0]), (0.7...1.4).contains(h[4]), abs(h[1]) < 0.35, abs(h[3]) < 0.35, abs(h[6]) < 0.4, abs(h[7]) < 0.4 else { return nil }
        return simd_float3x3(rows: [[Float(h[0]), Float(h[1]), Float(h[2] * w)], [Float(h[3]), Float(h[4]), Float(h[5] * w)],
                                    [Float(h[6] / w), Float(h[7] / w), 1]])
    }

    func remember(_ page: CIImage) throws {
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try writeJPEG(shrink(page, Self.width / page.extent.width).applyingFilter("CIColorControls", parameters: [kCIInputSaturationKey: 0]), to: file)   // gray, but no paler: a filter that fades ink makes old writing look new
    }

    private func shrink(_ image: CIImage, _ scale: CGFloat) -> CIImage {
        let small = image.transformed(by: CGAffineTransform(translationX: -image.extent.minX, y: -image.extent.minY))
            .transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        return small.cropped(to: CGRect(x: 0, y: 0, width: small.extent.width.rounded(.down), height: small.extent.height.rounded(.down)))
    }

    /// Pen strokes: thin marks darker than the paper on both sides. Page edges, shadows and faint ruled lines don't count.
    private func ink(_ g: Gray) -> [Bool] {
        let filled = spread(spread(g.px, g.w, g.h, 8, max), g.w, g.h, 8, min)
        // Treating everything outside the picture as dark keeps strips of desk at its edges from passing as strokes.
        var out = [Bool](repeating: false, count: g.px.count)
        guard g.w > 16, g.h > 16 else { return out }
        for y in 8..<(g.h - 8) {
            for x in 8..<(g.w - 8) {
                let i = y * g.w + x, paper = Int(filled[i])
                out[i] = paper > 80 && paper - Int(g.px[i]) > 38
            }
        }
        return out
    }

    /// Replaces each pixel with the largest (or smallest) within r pixels.
    private func spread(_ px: [UInt8], _ w: Int, _ h: Int, _ r: Int, _ pick: (UInt8, UInt8) -> UInt8) -> [UInt8] {
        var across = px, out = px
        for y in 0..<h { for x in 0..<w { var v = px[y * w + x]; for i in max(0, x - r)...min(w - 1, x + r) { v = pick(v, px[y * w + i]) }; across[y * w + x] = v } }
        for y in 0..<h { for x in 0..<w { var v = across[y * w + x]; for i in max(0, y - r)...min(h - 1, y + r) { v = pick(v, across[i * w + x]) }; out[y * w + x] = v } }
        return out
    }

    private func thicken(_ mask: [Bool], _ w: Int, _ h: Int, by r: Int) -> [Bool] {
        var across = [Bool](repeating: false, count: w * h), out = across
        for y in 0..<h { for x in 0..<w where mask[y * w + x] { for i in max(0, x - r)...min(w - 1, x + r) { across[y * w + i] = true } } }
        for y in 0..<h { for x in 0..<w where across[y * w + x] { for i in max(0, y - r)...min(h - 1, y + r) { out[i * w + x] = true } } }
        return out
    }
}

/// Writes a picture that only this user can read.
func writeJPEG(_ image: CIImage, to url: URL) throws {
    let quality = CIImageRepresentationOption(rawValue: kCGImageDestinationLossyCompressionQuality as String)
    guard let data = ciContext.jpegRepresentation(of: image, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!, options: [quality: 0.95]),
          FileManager.default.createFile(atPath: url.path, contents: data, attributes: [.posixPermissions: 0o600]) else {
        throw CocoaError(.fileWriteUnknown)
    }
}
