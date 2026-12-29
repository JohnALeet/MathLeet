// The Facet window: shows MathLeet pages from this Mac, and nothing from the internet.
//   Facet URL                          open a page (http://127.0.0.1:… or a file)
//   Facet --shot URL OUT.png W [JS]    save a picture of the whole page, W points wide, after running JS (for the tests and for checking a page)
import AppKit

var args = Array(CommandLine.arguments.dropFirst()), shot: (String, CGFloat, String)?
if args.first == "--shot", args.count >= 4 { shot = (args[2], CGFloat(Double(args[3]) ?? 1200), args.count > 4 ? args[4] : ""); args = [args[1]] }
guard let text = args.first, let url = URL(string: text), local(url) else { FileHandle.standardError.write(Data("Facet opens pages on this Mac only\n".utf8)); exit(2) }
let app = NSApplication.shared, delegate = Window(url, shot: shot)
app.setActivationPolicy(shot == nil ? .regular : .prohibited)
app.delegate = delegate
app.run()
