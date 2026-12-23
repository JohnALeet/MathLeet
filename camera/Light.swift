// Evens out the light, so a dim room or a shadow across the desk looks more like daylight to the hand tracker and the text reader.
import CoreImage
import CoreVideo

/// Brightens the dark parts of a picture and leaves the bright ones alone. Shrinking it first also averages away the grain a camera adds in the dark.
final class Evener {
    private var buffer: CVPixelBuffer?
    private let target = 150.0, most = 7.0, across = 24, down = 18

    /// A brighter copy, at most `width` pixels wide, or nil when the light is already good.
    func even(_ image: CIImage, width: CGFloat) -> CVPixelBuffer? {
        let scale = min(1, width / image.extent.width), w = Int(image.extent.width * scale), h = Int(image.extent.height * scale)
        if buffer == nil || CVPixelBufferGetWidth(buffer!) != w || CVPixelBufferGetHeight(buffer!) != h {
            buffer = nil
            CVPixelBufferCreate(nil, w, h, kCVPixelFormatType_32BGRA, [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &buffer)
        }
        guard let buffer else { return nil }
        let small = image.transformed(by: CGAffineTransform(translationX: -image.extent.minX, y: -image.extent.minY)).applyingFilter("CILanczosScaleTransform", parameters: ["inputScale": scale])
        ciContext.render(small, to: buffer, bounds: CGRect(x: 0, y: 0, width: w, height: h), colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
        CVPixelBufferLockBaseAddress(buffer, [])
        defer { CVPixelBufferUnlockBaseAddress(buffer, []) }
        let px = CVPixelBufferGetBaseAddress(buffer)!.assumingMemoryBound(to: UInt8.self), row = CVPixelBufferGetBytesPerRow(buffer)

        // How bright each part of the room is, from its lighter pixels, smoothed so no edges appear.
        var light = [Double](repeating: 0, count: across * down)
        for j in 0..<down { for i in 0..<across {
            var seen: [UInt8] = []
            for y in stride(from: j * h / down, to: (j + 1) * h / down, by: 4) { for x in stride(from: i * w / across, to: (i + 1) * w / across, by: 4) {
                let p = y * row + x * 4; seen.append(max(px[p], px[p + 1], px[p + 2]))
            } }
            light[j * across + i] = Double(seen.sorted()[seen.count * 3 / 4])
        } }
        for _ in 0..<2 {
            let old = light
            for j in 0..<down { for i in 0..<across {
                var sum = 0.0, n = 0.0
                for b in max(0, j - 1)...min(down - 1, j + 1) { for a in max(0, i - 1)...min(across - 1, i + 1) { sum += old[b * across + a]; n += 1 } }
                light[j * across + i] = sum / n
            } }
        }
        let gain = light.map { min(most, max(1, target / max($0, 1))) }
        guard gain.max()! > 1.25 else { return nil }
        for y in 0..<h {
            let v = min(Double(down) - 1.001, max(0, (Double(y) + 0.5) / Double(h) * Double(down) - 0.5)), j = Int(v), fy = v - Double(j)
            for x in 0..<w {
                let u = min(Double(across) - 1.001, max(0, (Double(x) + 0.5) / Double(w) * Double(across) - 0.5)), i = Int(u), fx = u - Double(i), k = j * across + i
                let g = (gain[k] * (1 - fx) + gain[k + 1] * fx) * (1 - fy) + (gain[k + across] * (1 - fx) + gain[k + across + 1] * fx) * fy
                if g < 1.02 { continue }
                let p = y * row + x * 4
                for c in 0..<3 { px[p + c] = UInt8(min(255, Double(px[p + c]) * g)) }
            }
        }
        return buffer
    }
}
