// Draws the app's icon, 1024 pixels wide: an integral sign, and the two rings of a double tap.   swift launcher/icon.swift OUT.png
import AppKit
let side = 1024.0, map = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1024, pixelsHigh: 1024, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
func color(_ hex: Int, _ a: Double = 1) -> NSColor { NSColor(red: Double(hex >> 16) / 255, green: Double(hex >> 8 & 255) / 255, blue: Double(hex & 255) / 255, alpha: a) }
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: map)
let tile = NSBezierPath(roundedRect: NSRect(x: 100, y: 100, width: 824, height: 824), xRadius: 186, yRadius: 186)
tile.addClip()
NSGradient(colors: [color(0x05050c), color(0x141334), color(0x4b2f72)])!.draw(in: tile, angle: 55)
let tap = NSPoint(x: 672, y: 356)
NSGradient(colors: [color(0xf0cb7e, 0.45), color(0xf0cb7e, 0)])!.draw(fromCenter: tap, radius: 0, toCenter: tap, radius: 260, options: [])
for (r, w, a) in [(84.0, 20.0, 1.0), (150.0, 14.0, 0.55)] {
    let ring = NSBezierPath(ovalIn: NSRect(x: tap.x - r, y: tap.y - r, width: 2 * r, height: 2 * r))
    ring.lineWidth = w; color(0xf0cb7e, a).setStroke(); ring.stroke()
}
color(0xf0cb7e).setFill(); NSBezierPath(ovalIn: NSRect(x: tap.x - 34, y: tap.y - 34, width: 68, height: 68)).fill()
let sign = NSAttributedString(string: "∫", attributes: [.font: NSFont(name: "STIXTwoMath-Regular", size: 640) ?? NSFont(name: "Times New Roman", size: 640)!, .foregroundColor: color(0xf3eee2)])
let line = CTLineCreateWithAttributedString(sign), box = CTLineGetImageBounds(line, NSGraphicsContext.current!.cgContext), grow = 610 / box.height
let c = NSGraphicsContext.current!.cgContext
c.translateBy(x: 430 - box.midX * grow, y: 512 - box.midY * grow); c.scaleBy(x: grow, y: grow); c.textPosition = .zero
CTLineDraw(line, c)
try! map.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
