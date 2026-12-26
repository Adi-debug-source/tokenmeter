// Takes the README's picture of the plans at the screen's edge, from the real
// app running on the demo history that make_demo.py writes:
//
//   swift docs/screenshots/beads_shot.swift <demo folder> <output.png> [--bead N]
//
// It starts the app built beside its source, costbar/costbar, on this
// repository's engine with the demo's environment, with bead N's card open
// (0, the first, unless told otherwise), has screencapture take that window
// alone, lays it on a drawn backdrop, ends the copy by its process id and
// makes the file plain sRGB with shoot.py --plain. The screen itself is never
// captured. The settings are given on the command line, which the app never
// saves, and nothing is dragged, so nobody's own are touched.
//
// Run it from the top of the repository, after building the app, within ten
// minutes of make_demo.py and with that minute as its --now: the card says
// 'as of' once its limits are older than that.
//   swiftc -O -o costbar/costbar costbar/main.swift costbar/beads.swift -framework AppKit

import AppKit

var demo: Process?
let whole = FileManager.default.temporaryDirectory.appendingPathComponent("tokenmeter_beads_\(UUID().uuidString).png")

func tidyUp() {
    demo?.terminate()
    try? FileManager.default.removeItem(at: whole)
}

func fail(_ message: String) -> Never {
    tidyUp()
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

func run(_ tool: String, _ arguments: [String]) {
    let process = Process()
    process.executableURL = URL(fileURLWithPath: tool)
    process.arguments = arguments
    do { try process.run() } catch { fail("Could not run \(tool): \(error)") }
    process.waitUntilExit()
    guard process.terminationStatus == 0 else { fail("\(tool) \(arguments.joined(separator: " ")) failed.") }
}

let usage = "Usage: swift docs/screenshots/beads_shot.swift <demo folder> <output.png> [--bead N]"
let words = Array(CommandLine.arguments.dropFirst())
guard words.count == 2 || (words.count == 4 && words[2] == "--bead" && Int(words[3]) != nil) else { fail(usage) }
let folder = URL(fileURLWithPath: words[0]), output = URL(fileURLWithPath: words[1])
let here = FileManager.default.currentDirectoryPath, binary = here + "/costbar/costbar"
guard FileManager.default.isExecutableFile(atPath: binary) else {
    fail("No build at \(binary). Run: swiftc -O -o costbar/costbar costbar/main.swift costbar/beads.swift -framework AppKit")
}

// env.sh is make_demo.py's own: one export KEY='value' a line.
guard let lines = try? String(contentsOf: folder.appendingPathComponent("env.sh"), encoding: .utf8) else {
    fail("No env.sh in \(folder.path). Write the demo first with docs/screenshots/make_demo.py.")
}
var environment: [String: String] = [:]
for line in lines.split(separator: "\n") where line.hasPrefix("export ") {
    let pair = line.dropFirst("export ".count).split(separator: "=", maxSplits: 1)
    if pair.count == 2 { environment[String(pair[0])] = pair[1].trimmingCharacters(in: ["'"]) }
}
guard environment["HOME"] != nil, environment["TOKENMETER_LEDGER"] != nil, environment["TOKENMETER_LIMITS_CACHE"] != nil else {
    fail("\(folder.path)/env.sh does not point Tokenmeter at a demo.")
}
environment["TOKENMETER_ENGINE"] = here + "/tokenmeter.py"
environment["TZ"] = ProcessInfo.processInfo.environment["TZ"]

let copy = Process()
copy.executableURL = URL(fileURLWithPath: binary)
copy.environment = environment
copy.arguments = ["--open-bead", words.count == 4 ? words[3] : "0", "-showBeads", "YES", "-currency", "USD",
                  "-beadsEdge", "right", "-beadsAlong", "0.5"]
do { try copy.run() } catch { fail("Could not start the demo copy: \(error)") }
demo = copy

/// The beads' window: the menu bar item is the copy's only other one, and is
/// no taller than the menu bar.
func beadsWindow() -> Int? {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
    return list.first {
        ($0[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value == copy.processIdentifier
            && (($0[kCGWindowBounds as String] as? [String: CGFloat])?["Height"] ?? 0) > 100
    }?[kCGWindowNumber as String] as? Int
}

var window: Int?
for _ in 0..<60 where window == nil {
    usleep(250_000)
    guard copy.isRunning else { fail("The demo copy did not stay running.") }
    window = beadsWindow()
}
guard let window = window else { fail("The beads did not appear.") }
usleep(600_000)  // for the card to be drawn
run("/usr/sbin/screencapture", ["-x", "-o", "-l", String(window), whole.path])
guard let beads = NSImage(contentsOf: whole)?.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    fail("screencapture wrote nothing. Allow this terminal to record the screen in System Settings, "
         + "Privacy & Security, Screen Recording.")
}

let size = CGSize(width: beads.width + 40, height: beads.height + 40)
guard let space = CGColorSpace(name: CGColorSpace.sRGB),
      let canvas = CGContext(data: nil, width: Int(size.width), height: Int(size.height), bitsPerComponent: 8,
                             bytesPerRow: 0, space: space, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue),
      let backdrop = CGGradient(colorsSpace: space, colors: [
          CGColor(srgbRed: 0.36, green: 0.43, blue: 0.55, alpha: 1),
          CGColor(srgbRed: 0.80, green: 0.62, blue: 0.55, alpha: 1)] as CFArray, locations: nil) else {
    fail("Could not draw the backdrop.")
}
canvas.drawLinearGradient(backdrop, start: CGPoint(x: 0, y: size.height), end: CGPoint(x: size.width, y: 0), options: [])
// Against the right side, which stands for the screen's edge.
canvas.draw(beads, in: CGRect(x: 40, y: 20, width: beads.width, height: beads.height))
guard let picture = canvas.makeImage(),
      let png = NSBitmapImageRep(cgImage: picture).representation(using: .png, properties: [:]),
      (try? png.write(to: output)) != nil else { fail("Could not write \(output.path).") }
tidyUp()
run("/usr/bin/python3", ["docs/screenshots/shoot.py", "--plain", output.path])
print("Wrote \(output.path).")
