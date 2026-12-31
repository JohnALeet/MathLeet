// Which camera watches the page: Desk View, a webcam or a phone. Also turns its picture so a page seen sideways is the right way up.
import AVFoundation
import CoreImage

/// Desk View looks at the desk from the laptop, so the page is low in the picture and advice can mention the laptop. Other cameras can be anywhere.
var deskView = true
func advice(_ desk: String, else other: String) -> String { deskView ? desk : other }

enum Cameras {
    static let setting = data.appendingPathComponent("camera")
    enum Kind: String { case desk = "desk view", webcam = "webcam", phone = "phone", builtIn = "built in, faces you" }

    static func kind(_ d: AVCaptureDevice) -> Kind {
        switch d.deviceType {
        case .deskViewCamera: return .desk
        case .continuityCamera: return .phone
        case .builtInWideAngleCamera: return .builtIn
        default: return .webcam
        }
    }
    static func all() -> [AVCaptureDevice] {
        AVCaptureDevice.DiscoverySession(deviceTypes: [.deskViewCamera, .external, .continuityCamera, .builtInWideAngleCamera], mediaType: .video, position: .unspecified).devices
    }
    /// The chosen camera: its id, then its name.
    static var chosen: (id: String, name: String)? {
        guard let lines = (try? String(contentsOf: setting, encoding: .utf8))?.split(separator: "\n").map(String.init), lines.count == 2 else { return nil }
        return (lines[0], lines[1])
    }
    static func list() -> String {
        let found = all(), use = try? pick(from: found).get()
        return found.isEmpty ? "no cameras found" : found.map { "\($0.localizedName)  [\(kind($0).rawValue)]\($0 == use ? "  <- in use" : "")" }.joined(separator: "\n")
    }

    /// The same list for the Settings panel.
    static func json() -> String {
        let found = all(), use = try? pick(from: found).get()
        let rows = found.map { ["id": $0.uniqueID, "name": $0.localizedName, "kind": kind($0).rawValue, "used": $0 == use] as [String: Any] }
        return (try? JSONSerialization.data(withJSONObject: rows)).flatMap { String(data: $0, encoding: .utf8) } ?? "[]"
    }

    struct Trouble: Error { let text: String }
    /// The one the user chose, or else Desk View, or else the only webcam. A phone or a camera facing the user is never turned on unless it was chosen.
    static func pick(from found: [AVCaptureDevice]) -> Result<AVCaptureDevice, Trouble> {
        if let chosen {
            if let d = found.first(where: { $0.uniqueID == chosen.id }) ?? found.first(where: { $0.localizedName == chosen.name }) { return .success(d) }
            return .failure(Trouble(text: "\(chosen.name) isn't connected. Connect it, or choose another camera with --camera."))
        }
        if let desk = found.first(where: { kind($0) == .desk }) { return .success(desk) }
        let webcams = found.filter { kind($0) == .webcam }
        if webcams.count == 1 { return .success(webcams[0]) }
        return .failure(Trouble(text: webcams.isEmpty ? "no camera that can see the desk. If this Mac has Desk View, open the lid. Otherwise connect a webcam, or choose a phone with --camera."
                                                      : "there is more than one webcam. Choose one with --camera."))
    }
    /// A phone can take a few seconds to show up.
    static func find() -> AVCaptureDevice {
        let until = Date().addingTimeInterval(chosen == nil ? 0 : 6)
        while true {
            switch pick(from: all()) {
            case .success(let d): deskView = kind(d) == .desk; return d
            case .failure(let trouble): if Date() > until { fail(trouble.text + "\n" + list(), code: 4) }
            }
            RunLoop.current.run(until: Date().addingTimeInterval(0.25))
        }
    }
    static func choose(_ name: String) {
        if name == "auto" { try? FileManager.default.removeItem(at: setting); print("camera: chosen by itself\n" + list()); return }
        let found = all(), exact = found.filter { $0.uniqueID == name || $0.localizedName.lowercased() == name.lowercased() }
        let match = exact.isEmpty ? found.filter { $0.localizedName.lowercased().contains(name.lowercased()) } : exact
        guard match.count == 1 else { fail((match.isEmpty ? "no camera is called \(name)" : "more than one camera matches \(name)") + "\n" + list(), code: 2) }
        do {
            try FileManager.default.createDirectory(at: data, withIntermediateDirectories: true)
            try "\(match[0].uniqueID)\n\(match[0].localizedName)\n".write(to: setting, atomically: true, encoding: .utf8)
        } catch { fail("could not save the setting") }
        print(list())
    }
}

/// Makes any camera's picture like Desk View's: no larger than it needs to be, and turned a quarter when the page lies sideways.
final class Turner {
    static let widest: CGFloat = 1920   // as Desk View. The sizes in Look.swift are in pixels, so a much larger picture would throw them off
    private var pool: CVPixelBufferPool?, size = CGSize.zero
    static func ready(_ image: CIImage, sideways: Bool) -> CIImage {
        var i = sideways ? image.oriented(.right) : image
        let scale = widest / max(i.extent.width, i.extent.height)
        if scale < 1 { i = i.applyingFilter("CILanczosScaleTransform", parameters: ["inputScale": scale]) }
        i = i.transformed(by: CGAffineTransform(translationX: -i.extent.minX, y: -i.extent.minY))
        return i.cropped(to: CGRect(x: 0, y: 0, width: i.extent.width.rounded(.down), height: i.extent.height.rounded(.down)))
    }
    func ready(_ pixels: CVPixelBuffer, sideways: Bool) -> CVPixelBuffer {
        if !sideways, CGFloat(max(CVPixelBufferGetWidth(pixels), CVPixelBufferGetHeight(pixels))) <= Self.widest { return pixels }
        let image = Self.ready(CIImage(cvPixelBuffer: pixels), sideways: sideways)
        if pool == nil || size != image.extent.size {
            size = image.extent.size; pool = nil
            CVPixelBufferPoolCreate(nil, nil, [kCVPixelBufferPixelFormatTypeKey: kCVPixelFormatType_32BGRA, kCVPixelBufferWidthKey: Int(size.width), kCVPixelBufferHeightKey: Int(size.height),
                                               kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &pool)
        }
        var made: CVPixelBuffer?
        if let pool { CVPixelBufferPoolCreatePixelBuffer(nil, pool, &made) }
        guard let made else { return pixels }
        ciContext.render(image, to: made)
        return made
    }
}

/// Whether the page is easier to read after a quarter turn. look() already tries upside down, so one turn covers both sides.
func liesSideways(_ image: CIImage, _ seen: Look, raw: CIImage) -> Bool {
    guard !deskView, seen.score < 60 else { return false }
    return look(at: Turner.ready(image, sideways: true), raw: Turner.ready(raw, sideways: true)).score > max(12, 1.5 * seen.score)
}
