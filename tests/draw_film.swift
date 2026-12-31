// Makes a test film from one picture: draw_film PICTURE OUT.mp4 SECONDS WIDTH HEIGHT. Frames are 30 to 37 ms apart, as from a webcam.
// Writes frames.txt beside it, as the program that films on Windows does. Clock time starts at 1800000000. A square runs along the top edge, so every frame differs.
import AVFoundation
import CoreImage

let a = CommandLine.arguments, out = URL(fileURLWithPath: a[2]), length = Double(a[3])!, w = Int(a[4])!, h = Int(a[5])!
let picture = CIImage(contentsOf: URL(fileURLWithPath: a[1]))!
let still = picture.transformed(by: CGAffineTransform(scaleX: CGFloat(w) / picture.extent.width, y: CGFloat(h) / picture.extent.height))
let writer = try AVAssetWriter(outputURL: out, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
    kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h, kCVPixelBufferIOSurfacePropertiesKey as String: [:] as [String: Any]])
input.mediaTimeScale = 1000
writer.add(input)
guard writer.startWriting() else { fatalError("\(writer.error!)") }
writer.startSession(atSourceTime: .zero)
let context = CIContext()
var ms = 0, n = 0, rows = ""
while Double(ms) < length * 1000 {
    autoreleasepool {
        while !input.isReadyForMoreMediaData { usleep(500) }
        var made: CVPixelBuffer?
        CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &made)
        let mark = CIImage(color: .red).cropped(to: CGRect(x: n * 7 % (w - 20), y: h - 20, width: 20, height: 20))
        context.render(mark.composited(over: still), to: made!)
        guard adaptor.append(made!, withPresentationTime: CMTime(value: CMTimeValue(ms), timescale: 1000)) else { fatalError("\(writer.error!)") }
    }
    rows += String(format: "%.3f %.3f\n", Double(ms) / 1000, 1_800_000_000 + Double(ms) / 1000)
    ms += [33, 30, 37, 33][n % 4]; n += 1
}
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
guard writer.status == .completed else { fatalError("\(writer.error!)") }
try rows.write(to: out.deletingLastPathComponent().appendingPathComponent("frames.txt"), atomically: true, encoding: .utf8)
