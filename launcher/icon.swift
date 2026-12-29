// Draws the app's icon, 1024 pixels wide.   swift launcher/icon.swift OUT.png
// The M is one curve, y = 2x² − x⁴. The two dots are its peaks, x = ±1, and also a double tap.
// The hairline goes through the two points where the curve changes its bend, x = ±1/√3. It meets the curve again at x = ±√(5/3),
// and those four small rings cut it in the golden ratio. That is so for every such curve with two bends.
import AppKit
let map = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1024, pixelsHigh: 1024, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
func color(_ hex: Int, _ a: Double = 1) -> NSColor { NSColor(red: Double(hex >> 16) / 255, green: Double(hex >> 8 & 255) / 255, blue: Double(hex & 255) / 255, alpha: a) }
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: map)
let c = NSGraphicsContext.current!.cgContext, ink = 0xe9ebed, pen = 0xa3b8ff   // the inks of home/theme.css, in the dark
let box = NSRect(x: 100, y: 100, width: 824, height: 824), tile = NSBezierPath(roundedRect: box, xRadius: 186, yRadius: 186)
tile.addClip()
NSGradient(colors: [color(0x0b0c0e), color(0x15181b), color(0x23272d)])!.draw(in: tile, angle: 90)

let unit = 204.0, low = 402.0   // one unit of x, and where y = 0 is
func f(_ x: Double) -> Double { 2 * x * x - x * x * x * x }
func at(_ x: Double, _ y: Double) -> NSPoint { NSPoint(x: 512 + x * unit, y: low + y * unit * 1.45) }
func ring(_ p: NSPoint, _ r: Double) -> NSBezierPath { NSBezierPath(ovalIn: NSRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r)) }

// Graph paper, clearest in the middle
for i in -8...8 { for j in -8...8 {
    let p = NSPoint(x: 512 + Double(i) * unit / 4, y: 512 + Double(j) * unit / 4), far = hypot(p.x - 512, p.y - 512) / 430
    color(ink, max(0, 0.34 * (1 - far * far))).setFill(); ring(p, 2.6).fill()
} }

let glow = at(0, 1)
c.saveGState(); c.translateBy(x: glow.x, y: glow.y); c.scaleBy(x: 1.7, y: 1)
NSGradient(colors: [color(pen, 0.20), color(pen, 0)])!.draw(fromCenter: .zero, radius: 0, toCenter: .zero, radius: 230, options: [])
c.restoreGState()

// The line through both changes of bend
let bend = 1 / 3.0.squareRoot(), end = (5 / 3.0).squareRoot(), level = 5 / 9.0
let hair = NSBezierPath(); hair.move(to: at(-1.72, level)); hair.line(to: at(1.72, level)); hair.lineWidth = 3
color(pen, 0.55).setStroke(); hair.stroke()

// The curve, which leaves the paper softly at the bottom
let m = NSBezierPath(); m.lineWidth = 38; m.lineCapStyle = .round; m.lineJoinStyle = .round
for k in 0...400 { let x = -1.47 + 2.94 * Double(k) / 400, p = at(x, f(x)); k == 0 ? m.move(to: p) : m.line(to: p) }
c.saveGState(); c.addPath(m.cgPath); c.setLineWidth(38); c.setLineCap(.round); c.setLineJoin(.round); c.replacePathWithStrokedPath(); c.clip()
NSGradient(colorsAndLocations: (color(ink, 0.06), 0), (color(ink), 0.40), (color(0xffffff), 1))!.draw(in: NSRect(x: 100, y: at(0, f(1.47)).y - 24, width: 824, height: at(0, 1).y - at(0, f(1.47)).y + 48), angle: 90)
c.restoreGState()

for x in [-end, -bend, bend, end] { let r = ring(at(x, level), 8); color(0x15181b).setFill(); r.fill(); r.lineWidth = 3; color(0x5470d6).setStroke(); r.stroke() }
for x in [-1.0, 1.0] { color(0x15181b).setFill(); ring(at(x, 1), 35).fill(); color(pen).setFill(); ring(at(x, 1), 26).fill() }

// Light on the upper edge
let edge = NSBezierPath(roundedRect: box.insetBy(dx: 2, dy: 2), xRadius: 184, yRadius: 184); edge.lineWidth = 4
c.saveGState(); c.addPath(edge.cgPath); c.setLineWidth(4); c.replacePathWithStrokedPath(); c.clip()
NSGradient(colors: [color(ink, 0.04), color(ink, 0.30)])!.draw(in: box, angle: 90); c.restoreGState()
try! map.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
