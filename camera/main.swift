// deskshot: photograph the page on the desk with Desk View, a webcam or a phone.
import AppKit
import AVFoundation
import CoreImage

let usage = """
usage: deskshot OUTPUT.jpg [--whole]          guide the page into view, then save only the new work
       deskshot --tap OUTPUT.jpg              wait for the chosen check (double tap by default), then take the photo
                                              (add --again to skip the greeting)
                                              --ahead SECONDS: also save a picture in FOLDER/ahead when the hand has left the page and there is new writing,
                                              at most once in that time. Nothing is said about it
       deskshot --tap --stay FOLDER           stay on and save every gesture in FOLDER as 1.jpg, 2.jpg and so on
       deskshot --next FOLDER N               wait for gesture N from that camera, then print what it was
       deskshot --tap --stay --practice VIDEO.mov [--taps-only | --stress] FOLDER
                                              film what the camera sees, people included, while Ava asks for about 95 gestures in 8 parts (17 minutes), to improve the
                                              tap rules. Add --part N to start at part N. Space pauses, and closing the window keeps the film so far
       deskshot --film FILM.mp4 OUT.txt       find the hands and gestures in a film from another camera, for tuning (docs/04-qa.md)
       deskshot --file PHOTO.jpg OUTPUT.jpg   do the same with a saved photo from any phone or camera
       deskshot --trigger tap|palm|key        choose how to ask for a check: double tap (default), hold up a palm, or click the window and press Space
       deskshot --palm on|off                 in tap mode, also accept an open palm held up for two seconds (off by default)
       deskshot --new-page                    forget the current page
       deskshot --voice on|off                turn Ava's voice on or off
       deskshot --camera                      list the cameras without turning one on, and say which is used
       deskshot --camera NAME|auto            use this one from now on (part of its name is enough), or let deskshot choose: Desk View first, then a webcam
--whole saves the whole page, even the parts already read.
"""

func fail(_ message: String, code: Int32 = 1) -> Never {
    FileHandle.standardError.write(Data("deskshot: \(message)\n".utf8))
    exit(code)
}

let data = ProcessInfo.processInfo.environment["MATHLEET_DATA"].map { URL(fileURLWithPath: $0) }
    ?? (Bundle.main.executableURL ?? URL(fileURLWithPath: CommandLine.arguments[0]))
        .resolvingSymlinksInPath().deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("data")
let memory = PageMemory(file: data.appendingPathComponent("current-page.jpg"))
enum Trigger: String { case tap, palm, key }
let triggerSetting = data.appendingPathComponent("trigger")
let palmSetting = data.appendingPathComponent("palm")
let voice = Voice(setting: data.appendingPathComponent("voice"))

var args = Array(CommandLine.arguments.dropFirst())
switch args.first {
case nil, "--help": print(usage); exit(args.isEmpty ? 2 : 0)
case "--list", "--camera":
    if args == ["--camera", "--json"] { print(Cameras.json()) }
    else if args.count > 1 { Cameras.choose(args.dropFirst().joined(separator: " ")) } else { print(Cameras.list()) }
    exit(0)
case "--lines":   // everything Ava picks from, twice through, for the tests and for anyone who writes more
    for kind in Talk.allCases { for _ in 0..<(2 * kind.lines.count) { print("\(kind.rawValue)\t\(kind.next())") } }
    exit(0)
case "--new-page": memory.forget(); print("ready for a new page"); exit(0)
case "--voice":
    guard args.count == 2, ["on", "off"].contains(args[1]) else { fail("use --voice on or --voice off", code: 2) }
    voice.on = args[1] == "on"; print("voice \(args[1])"); exit(0)
case "--trigger", "--palm":
    let setting: URL
    if args[0] == "--trigger" {
        guard args.count == 2, Trigger(rawValue: args[1]) != nil else { fail("use --trigger tap, palm or key", code: 2) }
        setting = triggerSetting
    } else {
        guard args.count == 2, ["on", "off"].contains(args[1]) else { fail("use --palm on or --palm off", code: 2) }
        setting = palmSetting
    }
    do { try FileManager.default.createDirectory(at: data, withIntermediateDirectories: true); try "\(args[1])\n".write(to: setting, atomically: true, encoding: .utf8) } catch { fail("could not save the setting") }
    print("\(setting.lastPathComponent) \(args[1]), from the next time the camera starts"); exit(0)
case "--next":
    guard args.count == 3, let n = Int(args[2]) else { fail("use --next FOLDER N", code: 2) }
    let folder = URL(fileURLWithPath: args[1]), started = Date()
    while true {
        // Look at the camera first, so a gesture saved just before it closed is still found.
        let pid = (try? String(contentsOf: folder.appendingPathComponent("pid"), encoding: .utf8)).flatMap { Int32($0) }
        let gone = pid.map { kill($0, 0) != 0 } ?? (Date().timeIntervalSince(started) > 60)   // no pid yet: still starting
        if let note = try? String(contentsOf: folder.appendingPathComponent("\(n).txt"), encoding: .utf8) { print(note); exit(0) }
        if gone { fail("the camera is off", code: 6) }
        Thread.sleep(forTimeInterval: 0.15)
    }
default: break
}
let whole = args.contains("--whole")
args.removeAll { $0 == "--whole" }
let again = args.contains("--again")   // the camera is coming back after a check, so it skips the greeting
args.removeAll { $0 == "--again" }
let tapMode = args.contains("--tap")
args.removeAll { $0 == "--tap" }
let stay = tapMode && args.contains("--stay")   // keep watching after each photo
args.removeAll { $0 == "--stay" }
var ahead: Double?   // seconds between pictures that the coach reads before anybody asks
if let i = args.firstIndex(of: "--ahead") {
    guard stay, i + 1 < args.count, let n = Double(args[i + 1]), n > 0 else { fail("use --tap --stay --ahead SECONDS FOLDER", code: 2) }
    ahead = n; args.removeSubrange(i...(i + 1))
}
// --webcam with --rehearse or --file means the picture isn't from Desk View.
if args.contains("--webcam") { deskView = false; args.removeAll { $0 == "--webcam" } }
// --face X Y W H, as fractions of the picture, says that a face is there, for the tests.
if let i = args.firstIndex(of: "--face"), i + 4 < args.count, case let n = args[(i + 1)...(i + 4)].compactMap({ Double($0) }), n.count == 4 {
    testFace = CGRect(x: n[0], y: n[1], width: n[2], height: n[3]); args.removeSubrange(i...(i + 4))
}
// --rehearse PHOTO shows a photo instead of the camera and reads "time x y" fingertip lines, for the tests. A line "page PHOTO" puts another photo of the same size in its place, and "pointer" means that the trackpad is used now.
var rehearsal: String?
// A rehearsal opens no window, so tests can run while somebody studies on this Mac. MATHLEET_SHOW=1 shows it.
var hidden: Bool { rehearsal != nil && ProcessInfo.processInfo.environment["MATHLEET_SHOW"] == nil }
if let i = args.firstIndex(of: "--rehearse"), i + 1 < args.count { rehearsal = args[i + 1]; args.removeSubrange(i...(i + 1)) }
// --tap-log FILE saves "time x y confidence reach" for each frame, with four more numbers for a second hand, numbers only, to find out why taps are missed.
// Lines starting with # say where the page was found and why a gesture was turned down.
var tapLog: FileHandle?
func note(_ s: String) { tapLog?.write(Data("# \(s)\n".utf8)) }
func logTips(_ seen: [Tip], at now: Double) {
    tapLog?.write(Data((["\(now)"] + seen.map { String(format: "%.4f %.4f %.2f %.2f", $0.p.x, $0.p.y, $0.sure, $0.reach) }).joined(separator: " ").appending("\n").utf8))
}
if let i = args.firstIndex(of: "--tap-log"), i + 1 < args.count {
    FileManager.default.createFile(atPath: args[i + 1], contents: nil)
    tapLog = FileHandle(forWritingAtPath: args[i + 1])
    args.removeSubrange(i...(i + 1))
}
var practice: URL?, firstPart = 1
let stressTest = args.contains("--stress")   // the practice with what has fooled the camera in real sessions
args.removeAll { $0 == "--stress" }
let shortPractice = args.contains("--taps-only")   // the practice with only double taps and writing
args.removeAll { $0 == "--taps-only" }
if let i = args.firstIndex(of: "--part"), i + 1 < args.count, let n = Int(args[i + 1]) { firstPart = n; args.removeSubrange(i...(i + 1)) }
if let i = args.firstIndex(of: "--practice"), i + 1 < args.count { practice = URL(fileURLWithPath: args[i + 1]); args.removeSubrange(i...(i + 1)) }
// Practice records all gestures regardless of the student's setting.
let savedTrigger = (try? String(contentsOf: triggerSetting, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines)
let trigger = practice != nil ? Trigger.tap : (Trigger(rawValue: savedTrigger ?? "") ?? .tap)
let palmChecks = trigger == .palm || (trigger == .tap && (practice != nil || (try? String(contentsOf: palmSetting, encoding: .utf8))?.hasPrefix("on") == true))
/// Seconds since the trackpad, mouse or keyboard was used. Only the time is asked for, never what was typed or clicked.
var pointerIdle: () -> Double = { CGEventSource.secondsSinceLastEventType(.combinedSessionState, eventType: CGEventType(rawValue: ~0)!) }
func configuredHands() -> Hands {
    var hands = Hands()
    hands.fingerTaps = trigger == .tap
    hands.palms = palmChecks
    return hands
}
if args.first == "--film" {   // --film FILM.mp4 OUT.txt [--fingers FILE]. See Film.swift
    guard args.count == 3 || (args.count == 5 && args[3] == "--fingers") else { fail("use --film FILM.mp4 OUT.txt", code: 2) }
    guard !FileManager.default.fileExists(atPath: args[2]) else { fail("\(args[2]) already exists; choose another name", code: 2) }
    guard FileManager.default.createFile(atPath: args[2], contents: nil) else { fail("could not write \(args[2])") }
    (deskView, tapLog) = (false, FileHandle(forWritingAtPath: args[2]))
    readFilm(URL(fileURLWithPath: args[1]), fingers: args.count == 5 ? URL(fileURLWithPath: args[4]) : nil)
    exit(0)
}
if args.first == "--tap-test" {   // reads "time x y" lines, with a second "x y" for a second hand, for the tests; "up" means the camera faces the user, as Desk View does.
    // With "posture" each hand has four numbers: x y reach palm (see Tip)
    var taps = args.contains("settings") ? configuredHands() : Hands()
    let facing = args.contains("up"), each = args.contains("posture") ? 4 : 2
    if facing { taps.up = 1 }
    while let line = readLine() {
        let n = line.split(separator: " ").compactMap { Double($0) }
        guard let t = n.first else { continue }
        let seen = taps.add(stride(from: 1, to: n.count - each + 1, by: each).map { Tip(p: CGPoint(x: n[$0], y: n[$0 + 1]), reach: each > 2 ? n[$0 + 2] : 1, palm: each > 2 && n[$0 + 3] > 0) }, at: t, onPaper: { !facing || $0.y < 0.5 })   // a time alone means no hand is seen
        if seen != nil { FileHandle.standardError.write(Data("\(t)\n".utf8)) }
        switch seen {
        case .tap(let p): print("tap", p.x, p.y)
        case .drag(let a, let b): print("drag", a.x, a.y, b.x, b.y)
        case .palm: print("palm")
        case nil: break
        }
    }
    exit(0)
}
var source: String?
var testTap: CGPoint?, testSlide: CGPoint?   // --file PHOTO OUTPUT X Y [X Y], as fractions of the upright picture
if args.count == 7, args[0] == "--file", let x = Double(args[5]), let y = Double(args[6]) { testSlide = CGPoint(x: x, y: y); args.removeLast(2) }
if args.count == 5, args[0] == "--file", let x = Double(args[3]), let y = Double(args[4]) { testTap = CGPoint(x: x, y: y); args.removeLast(2) }
if args.first == "--file", args.count == 3 { source = args[1]; args.removeFirst(2) }
guard args.count == 1, !args[0].hasPrefix("-") else { fail("bad arguments\n\(usage)", code: 2) }
let outputURL = URL(fileURLWithPath: args[0])
var isFolder: ObjCBool = false
if stay {
    guard FileManager.default.fileExists(atPath: outputURL.path, isDirectory: &isFolder), isFolder.boolValue else { fail("--stay needs a folder that exists", code: 2) }
    guard !FileManager.default.fileExists(atPath: outputURL.appendingPathComponent("pid").path) else { fail("that folder was already used; make a new one", code: 2) }
}
let aheadFolder = outputURL.appendingPathComponent("ahead"), aheadMemory = PageMemory(file: aheadFolder.appendingPathComponent("last.jpg"))
guard stay || !FileManager.default.fileExists(atPath: outputURL.path) else { fail("\(outputURL.path) already exists; choose another name", code: 2) }

/// Saves the part worth reading. Only the page is ever saved, never the rest of the room. Returns what to tell the coach, and whether there is
/// ink that wasn't in the last photo (nil when that can't be told), and whether this looks like another page than the last one.
func finish(_ seen: Look, to outputURL: URL) -> (note: String, newInk: Bool?, otherPage: Bool) {
    var newInk: Bool?, otherPage = false
    let page = seen.upright.cropped(to: seen.crop)
    var part = seen.crop, note = "whole page"
    // A pointing hand hides ink and looks like new ink, so send the page as it is and don't memorize it.
    if seen.pointing { note = "pointing: a hand is on the page; look for what it points at" }
    else {
        if !whole, seen.tap == nil, !seen.all {   // a tap asks about every step, and a drag needs the lines around it
            switch memory.compare(page) {
            case .wholePage: break
            case .rows(let r):
                part = r.intersection(seen.crop); note = "new work only, with the line above for context"
            case .nothing: note = "nothing new since the last photo; whole page saved"
            }
        }
        else if seen.tap != nil || seen.all {
            switch memory.compare(page) {
            case .wholePage: otherPage = true
            case .rows: newInk = true
            case .nothing: newInk = false; note += "; no new writing found since the last photo (a small change can be missed)"
            }
        }
        do { try memory.remember(page) } catch { note += " (could not remember this page)" }
    }
    // Enlarging helps small writing survive being read.
    let zoom = min(2, 2400 / max(part.width, part.height))
    var picture = seen.upright
    if let (area, sideways) = section(of: seen) {
        // Tinting keeps the ink readable.
        let band = CIImage(color: CIColor(red: 1, green: 0.62, blue: 0.84)).cropped(to: area)
            .applyingFilter("CIMultiplyCompositing", parameters: [kCIInputBackgroundImageKey: picture]).cropped(to: area)
        picture = band.composited(over: picture)
        if sideways, let a = seen.tap, let b = seen.slide {   // where the finger really went, in case the band picked a neighbouring line
            let path = CGRect(x: min(a.x, b.x), y: (a.y + b.y) / 2 - 2, width: abs(a.x - b.x), height: 4).intersection(picture.extent)
            picture = CIImage(color: CIColor(red: 0.75, green: 0, blue: 0.45)).cropped(to: path).composited(over: picture)
        }
        note += sideways ? "; dragged along a line: the pink band marks the piece, and the thin dark line is where the finger went" : "; dragged down the page: the pink band marks the steps"
    } else if let tap = seen.tap, part.contains(tap) {
        // A ring about one line high shows where the page was tapped. A larger one takes in the neighbors on a page that is written closely.
        let r = max(16, part.width / 76)
        func disc(_ radius: CGFloat) -> CIImage {
            CIFilter(name: "CIRadialGradient", parameters: ["inputCenter": CIVector(cgPoint: tap), "inputRadius0": radius, "inputRadius1": radius + 1,
                "inputColor0": CIColor.white, "inputColor1": CIColor.black])!.outputImage!.cropped(to: picture.extent)
        }
        let ring = disc(r).applyingFilter("CIDifferenceBlendMode", parameters: [kCIInputBackgroundImageKey: disc(r - 3)])
        // Tinted like a highlighter, so ink under the ring can still be read.
        picture = CIImage(color: CIColor(red: 1, green: 0.4, blue: 0.8)).cropped(to: picture.extent)
            .applyingFilter("CIMultiplyBlendMode", parameters: [kCIInputBackgroundImageKey: picture])
            .applyingFilter("CIBlendWithMask", parameters: [kCIInputBackgroundImageKey: picture, kCIInputMaskImageKey: ring])
        note += "; double tap: check every step so far (the small pink ring marks the spot)"
    } else if seen.tap != nil { note += "; double tap just off the edge of the page, so no ring: ask which problem they mean, unless there is only one" }
    if seen.all { note += "; raised palm: check every step so far" }
    let image = picture.cropped(to: part).applyingFilter("CILanczosScaleTransform", parameters: ["inputScale": max(1, zoom)])
    do { try writeJPEG(image, to: outputURL) } catch { fail("could not write \(outputURL.path)") }
    // A second picture for reading small, faint writing: only the part around the tap, enlarged, light on dark.
    if let tap = seen.tap {
        let spot = CGRect(x: tap.x, y: tap.y, width: 1, height: 1)
        let window = spot.insetBy(dx: -420, dy: -170)
        let boxes = seen.text.map { $0.intersection(seen.crop) }.filter { !$0.isEmpty }
        func distance(_ r: CGRect) -> CGFloat {
            let dx = max(0, r.minX - tap.x, tap.x - r.maxX), dy = max(0, r.minY - tap.y, tap.y - r.maxY)
            return dx * dx + dy * dy
        }
        /// Takes in piece after piece. Each is used once: a union can be rounded so that it doesn't quite contain its parts, and a loop that asks for that never ends.
        func joined(_ start: CGRect, _ pieces: [CGRect], _ near: (CGRect, CGRect) -> Bool) -> CGRect {
            var all = start, left = pieces
            while let i = left.firstIndex(where: { near(all, $0) }) { all = all.union(left.remove(at: i)) }
            return all
        }
        func wholeRow(_ seed: CGRect) -> CGRect {
            // Join OCR fragments before looking for neighbors: the next row may start under the last fragment.
            let pieces = boxes.filter { abs($0.midY - seed.midY) <= max(seed.height, $0.height) * 0.7 }
            return joined(seed, pieces) { $0.insetBy(dx: -200, dy: -seed.height).intersects($1) }
        }
        var area = window, height: CGFloat = 24   // no writing located: keep context around the finger
        if let line = boxes.filter({ window.intersects($0) }).min(by: { distance($0) < distance($1) }) {
            let row = wholeRow(line), h = row.height
            // The whole problem, line by line from the tapped one, as long as the writing stays large, so nobody has to enlarge the photo for a line farther up.
            let letter = boxes.map(\.height).sorted()[boxes.count / 2]
            var lines: [CGRect] = []   // from the top down. The parts of a fraction, with what stands beside it, are one line, but lines written close together are not
            for box in boxes.filter({ $0.maxX > row.minX - 4 * h && $0.minX < row.maxX + 4 * h }).sorted(by: { $0.midY > $1.midY }) {
                if let last = lines.last, last.minY - box.maxY < 0.35 * letter, last.maxY - box.minY < 4 * letter { lines[lines.count - 1] = last.union(box) } else { lines.append(box) }
            }
            let gaps = zip(lines, lines.dropFirst()).map { max(0, $0.minY - $1.maxY) }
            let usual = max(1.5 * letter, 1.8 * (gaps.isEmpty ? 0 : gaps.sorted()[(gaps.count - 1) * 3 / 5]))
            /// A free line below line i ends the problem, unless there is ink in it: then it is a line that couldn't be read.
            func ends(_ i: Int) -> Bool {
                guard gaps[i] > usual else { return gaps[i] > max(170, 5 * h) }
                guard gaps[i] < 2.5 * usual else { return true }
                let both = lines[i].union(lines[i + 1])
                let free = CGRect(x: both.minX, y: lines[i + 1].maxY, width: both.width, height: gaps[i]).insetBy(dx: 0, dy: letter * 0.2).intersection(seen.crop).integral
                guard free.width > max(20, letter), free.height > 4 else { return false }
                let gray = Gray(seen.upright.cropped(to: free)), side = max(3, Int(letter / 4)), paper = Int(gray.px.sorted()[gray.px.count * 7 / 10])
                var ink = 0   // printed rules don't count: they are as dark as what is beside them
                for y in 0..<gray.h { for x in side..<(gray.w - side) {
                    let i = y * gray.w + x
                    if (Int(min(gray.px[i - side], gray.px[i + side])) - Int(gray.px[i])) * 4 > paper { ink += 1 }
                } }
                return CGFloat(ink) < 2 * letter
            }
            /// With what stands beside these lines, such as "= 20" next to a fraction.
            func filled(_ area: CGRect) -> CGRect {
                joined(area, boxes) { $1.midY > $0.minY && $1.midY < $0.maxY && $1.maxX > $0.minX - 200 && $1.minX < $0.maxX + 200 }
            }
            let at = lines.firstIndex { line.midY >= $0.minY && line.midY <= $0.maxY } ?? 0
            var rows = filled(row.union(lines[at])), first = at, last = at
            while true {
                let more = [first > 0 && !ends(first - 1) ? first - 1 : nil, last < gaps.count && !ends(last) ? last : nil].compactMap { $0 }   // gaps to cross
                guard let gap = more.min(by: { gaps[$0] < gaps[$1] }) else { break }
                let next = gap < first ? gap : gap + 1, all = filled(rows.union(lines[next]))
                // The line above and the one below always come along.
                guard abs(next - at) == 1 || 2400 / max(all.width + 4 * h, all.height + 2 * h) >= min(6, max(1, 60 / letter)) else { break }
                rows = all; first = min(first, next); last = max(last, next)
            }
            area = rows.union(spot).insetBy(dx: -max(20, 2 * h), dy: -max(16, h)).integral
            height = h
        }
        let around = area.intersection(seen.crop), detail = seen.upright.cropped(to: around)
        let scale = min(6, max(1, 96 / max(1, height)), 2400 / max(1, around.width, around.height))
        // For tiny or unlocated text, invert without the document enhancer: keep narrow gaps in the strokes.
        let close = height <= 32 || scale < 1 ? detail.transformed(by: CGAffineTransform(translationX: -around.minX, y: -around.minY))
            .applyingFilter("CILanczosScaleTransform", parameters: ["inputScale": scale]).applyingFilter("CIColorInvert") : blackboard(detail, by: scale)
        let url = outputURL.deletingPathExtension().appendingPathExtension("close.jpg")
        if (try? writeJPEG(close, to: url)) != nil { note += "\nclose-up: \(url.path)" }
    }
    let lines = (["\(outputURL.path)", "sent: \(note)"] + (seen.wish.map { ["asked for: \($0)"] } ?? []) + (seen.problem.map { ["warning: \($0)"] } ?? [])).joined(separator: "\n")
    return (lines, newInk, otherPage)
}

if let source {
    // A phone notes which way it was held instead of turning the picture.
    guard let taken = CIImage(contentsOf: URL(fileURLWithPath: source), options: [.applyOrientationProperty: true]) else { fail("could not open \(source)", code: 2) }
    var photo = Turner.ready(taken, sideways: false)
    let evener = Evener(), image = evener.even(photo, width: photo.extent.width).map { CIImage(cvPixelBuffer: $0) } ?? photo
    var seen = look(at: image, raw: photo)
    if liesSideways(image, seen, raw: photo) { photo = Turner.ready(photo, sideways: true); seen = look(at: Turner.ready(image, sideways: true), raw: photo) }
    if let t = testTap { seen.tap = CGPoint(x: t.x * seen.upright.extent.width, y: t.y * seen.upright.extent.height) }
    if let t = testSlide { seen.slide = CGPoint(x: t.x * seen.upright.extent.width, y: t.y * seen.upright.extent.height) }
    if let p = seen.problem { fail(p, code: 7) }
    if let t = seen.tap, !paperAt(t, in: seen) { fail("that tap isn't on paper", code: 8) }
    print(finish(seen, to: outputURL).note)
    exit(0)
}

/// The gray copies are only for finding new writing while the camera is on. They go when it stops, also when its task is stopped.
var stopping: [DispatchSourceSignal] = []
func forgetAtTheEnd() {
    atexit { memory.forget(); aheadMemory.forget() }
    for s in [SIGTERM, SIGINT, SIGHUP] {
        signal(s, SIG_IGN)
        let source = DispatchSource.makeSignalSource(signal: s, queue: .global())
        source.setEventHandler { memory.forget(); aheadMemory.forget(); _exit(128 + s) }
        source.resume(); stopping.append(source)
    }
}

func show(_ director: Director) {
    if stay { forgetAtTheEnd() }
    let app = NSApplication.shared
    app.setActivationPolicy(hidden ? .prohibited : tapMode ? .accessory : .regular)   // an accessory doesn't come to the front by itself
    app.delegate = director
    if stay { do {
        if ahead != nil {
            try FileManager.default.createDirectory(at: aheadFolder, withIntermediateDirectories: true)
            try "\(getpid())".write(to: aheadFolder.appendingPathComponent("pid"), atomically: true, encoding: .utf8)
        }
        try "\(getpid())".write(to: outputURL.appendingPathComponent("pid"), atomically: true, encoding: .utf8)
    } catch { fail("could not write in \(outputURL.path)") } }
    withExtendedLifetime(director) { app.run() }   // both delegates are weak references
}

if let rehearsal {
    func picture(_ path: String) -> CVPixelBuffer {
        guard let image = CIImage(contentsOf: URL(fileURLWithPath: path)) else { fail("could not open \(path)", code: 2) }
        var made: CVPixelBuffer?
        CVPixelBufferCreate(nil, Int(image.extent.width), Int(image.extent.height), kCVPixelFormatType_32BGRA, [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &made)
        guard let pixels = made else { fail("could not prepare \(path)") }
        ciContext.render(image, to: pixels)
        return pixels
    }
    let first = picture(rehearsal)
    let awake = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .latencyCritical], reason: "rehearsal")   // macOS slows down programs without a window
    defer { ProcessInfo.processInfo.endActivity(awake) }
    let frames = DispatchQueue(label: "deskshot.frames"), director = Director(session: AVCaptureSession(), voice: voice, tapMode: tapMode)
    // Practice without a camera: nothing is filmed, and everything runs 50 times as fast.
    if let practice { let run = Practice(film: AVCaptureMovieFileOutput(), to: practice, director: director); run.pace = 0.02; run.begin(); show(director) }
    DispatchQueue(label: "deskshot.rehearsal").asyncAfter(deadline: .now() + 0.5) {
        let start = ProcessInfo.processInfo.systemUptime
        var pixels = first
        pointerIdle = { .infinity }   // whoever uses this Mac meanwhile doesn't count
        while let line = readLine() {
            if line.hasPrefix("page ") { pixels = picture(String(line.dropFirst(5))); continue }
            if line == "pointer" { let at = ProcessInfo.processInfo.systemUptime; frames.sync { pointerIdle = { ProcessInfo.processInfo.systemUptime - at } }; continue }
            let n = line.split(separator: " ").compactMap { Double($0) }
            guard let t = n.first else { continue }
            let wait = start + t - ProcessInfo.processInfo.systemUptime
            if wait > 0 { Thread.sleep(forTimeInterval: wait) } else if wait < -0.1 { continue }   // late frames are dropped, as the camera does
            frames.sync { director.frame(pixels) { _ in n.count == 3 ? [Tip(p: CGPoint(x: n[1], y: n[2]))] : [] } }
        }
        exit(0)
    }
    show(director)
    exit(0)
}

if AVCaptureDevice.authorizationStatus(for: .video) == .notDetermined {
    let answered = DispatchSemaphore(value: 0)
    AVCaptureDevice.requestAccess(for: .video) { _ in answered.signal() }
    guard answered.wait(timeout: .now() + 60) == .success else { fail("no answer to the camera permission prompt", code: 3) }
}
guard AVCaptureDevice.authorizationStatus(for: .video) == .authorized else {
    fail("camera access is off. Turn it on for your terminal app in System Settings > Privacy & Security > Camera, then reopen that app.", code: 3)
}
let camera = Cameras.find()
let session = AVCaptureSession(), output = AVCaptureVideoDataOutput()
guard let input = try? AVCaptureDeviceInput(device: camera), session.canAddInput(input), session.canAddOutput(output) else {
    fail("could not open \(camera.localizedName). Another app may be using it.")
}
session.addInput(input)
session.addOutput(output)
output.alwaysDiscardsLateVideoFrames = true
if !deskView, let line = output.connection(with: .video), line.isVideoMirroringSupported { (line.automaticallyAdjustsVideoMirroring, line.isVideoMirrored) = (false, false) }   // mirrored writing can't be read
let film = AVCaptureMovieFileOutput()
if practice != nil { guard session.canAddOutput(film) else { fail("this camera can't film") }; session.addOutput(film) }
let frames = DispatchQueue(label: "deskshot.frames"), director = Director(session: session, voice: voice, tapMode: tapMode)
output.setSampleBufferDelegate(director, queue: frames)
session.startRunning()
let filming = practice.map { Practice(film: film, to: $0, director: director) }
filming?.start()
show(director)
