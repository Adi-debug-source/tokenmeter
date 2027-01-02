// The beads: a logo for each subscription in use, on a small black tab that
// joins the edge of the screen and grows into a card round them on touch.
// Every figure and every time on the card is the engine's (subscriptions() in
// tokenmeter.py); this file places and draws them.
//
// Positions along an edge are written in two numbers, whichever edge it is:
// u, how far in from the edge, and v, how far along it, from the top or from
// the left. Only Place.point() knows which way round that is on the screen.

import AppKit

struct Subscription {
    struct Limit { let name: String; let percent: Int; let when: String }
    /// Money paid in; the percentage used is there only where a total is known.
    struct Credit { let name, text: String; let percent: Int? }
    struct Model { let name: String; let total: Double; let share: Double; let isPriced: Bool }

    let id, name, logo, plan, account, asOf: String
    /// "plan", "credit" or "call", what tells it from another of its kind, and
    /// why it is not shown until it is chosen ("" when it is).
    let kind, about, leftOut: String
    let limits: [Limit]
    let credit: [Credit]
    /// Said in place of limits that have all ended with nothing read since.
    let waiting: String
    let models: [Model]
    let total: Double
    let isPriced: Bool
    /// What must be said about the prices, such as that some are estimated.
    let notes: [String]
    let perPercent: Double?
    let followsReset: Bool
    let lastWeek: (total: Double, percent: Int)?
    let shared: Bool

    /// The limit nearest to running out, which is what the ring shows.
    var tightest: Int? { (limits.map(\.percent) + credit.compactMap(\.percent)).max() }

    init?(_ json: [String: Any]) {
        guard let id = json["id"] as? String, let name = json["name"] as? String,
              let week = json["week"] as? [String: Any] else { return nil }
        self.id = id
        self.name = name
        logo = json["logo"] as? String ?? ""
        plan = json["plan"] as? String ?? ""
        account = json["account"] as? String ?? ""
        asOf = json["as_of"] as? String ?? ""
        waiting = json["waiting"] as? String ?? ""
        kind = json["kind"] as? String ?? "plan"
        about = json["about"] as? String ?? ""
        leftOut = json["left_out"] as? String ?? ""
        limits = (json["limits"] as? [[String: Any]] ?? []).map {
            Limit(name: $0["name"] as? String ?? "", percent: $0["percent"] as? Int ?? 0, when: $0["when"] as? String ?? "")
        }
        credit = (json["credit"] as? [[String: Any]] ?? []).map {
            Credit(name: $0["name"] as? String ?? "", text: $0["text"] as? String ?? "", percent: $0["percent"] as? Int)
        }
        models = (week["top"] as? [[String: Any]] ?? []).map {
            Model(name: $0["name"] as? String ?? "", total: $0["total"] as? Double ?? 0, share: $0["share"] as? Double ?? 0,
                  isPriced: $0["price"] as? String != "none")
        }
        total = week["total"] as? Double ?? 0
        isPriced = week["priced"] as? Bool ?? true
        notes = week["notes"] as? [String] ?? []
        perPercent = week["per_percent"] as? Double
        followsReset = week["end"] is Double
        lastWeek = (json["weeks"] as? [[String: Any]])?.first.map {
            ($0["total"] as? Double ?? 0, $0["percent"] as? Int ?? 0)
        }
        shared = json["shared"] as? Bool ?? false
    }
}

/// Which logos the user has switched on or off, by id. Only what was chosen is
/// kept, so everything else goes by the engine's rule, and an account that
/// goes away and comes back finds its choice. A test runs this part alone
/// (TestTheWidgetsList), so it uses nothing but Foundation.
struct Choices {
    static let key = "beadsChosen"
    private(set) var saved: [String: Bool]

    /// As it was saved. Anything in it that is not a yes or a no is dropped.
    init(_ stored: Any?) {
        saved = (stored as? [String: Any] ?? [:]).compactMapValues { $0 as? Bool }
    }

    func shows(_ id: String, leftOut: String) -> Bool { saved[id] ?? leftOut.isEmpty }

    /// Off is always kept. On is kept only where the engine leaves it out:
    /// kept for a plan in use, it would hold it there long after it had ended.
    mutating func choose(_ id: String, _ on: Bool, leftOut: String) {
        saved[id] = on && leftOut.isEmpty ? nil : on
    }

    /// Drops the "on" of any that the engine no longer leaves out, for the
    /// same reason.
    mutating func settle(_ found: [(id: String, leftOut: String)]) {
        for one in found where one.leftOut.isEmpty && saved[one.id] == true { saved[one.id] = nil }
    }
}

// MARK: - Where they are

enum Edge: String {
    case left, right, top, bottom
    var isUpright: Bool { self == .left || self == .right }
}

/// An edge of a screen and how far along it, 0 to 1.
struct Place {
    var edge = Edge.right
    /// A quarter of the way up from the bottom.
    var along: CGFloat = 0.75

    /// The part of a screen the beads may use: clear of the menu bar and of a
    /// Dock that is showing. A hidden Dock keeps a few points for itself,
    /// which would leave the tab hanging off nothing.
    static func area(of screen: NSScreen) -> NSRect {
        let full = screen.frame, free = screen.visibleFrame
        let left = free.minX - full.minX < 10 ? full.minX : free.minX
        let right = full.maxX - free.maxX < 10 ? full.maxX : free.maxX
        let bottom = free.minY - full.minY < 10 ? full.minY : free.minY
        return NSRect(x: left, y: bottom, width: right - left, height: free.maxY - bottom)
    }

    func length(in area: NSRect) -> CGFloat { edge.isUpright ? area.height : area.width }

    func point(_ u: CGFloat, _ v: CGFloat, in area: NSRect) -> CGPoint {
        switch edge {
        case .right: return CGPoint(x: area.maxX - u, y: area.maxY - v)
        case .left: return CGPoint(x: area.minX + u, y: area.maxY - v)
        case .top: return CGPoint(x: area.minX + v, y: area.maxY - u)
        case .bottom: return CGPoint(x: area.minX + v, y: area.minY + u)
        }
    }

    /// The way back: (u, v) of a point on the screen.
    func position(of p: CGPoint, in area: NSRect) -> (u: CGFloat, v: CGFloat) {
        switch edge {
        case .right: return (area.maxX - p.x, area.maxY - p.y)
        case .left: return (p.x - area.minX, area.maxY - p.y)
        case .top: return (area.maxY - p.y, p.x - area.minX)
        case .bottom: return (p.y - area.minY, p.x - area.minX)
        }
    }

    func rect(u: ClosedRange<CGFloat>, v: ClosedRange<CGFloat>, in area: NSRect) -> NSRect {
        let a = point(u.lowerBound, v.lowerBound, in: area), b = point(u.upperBound, v.upperBound, in: area)
        return NSRect(x: min(a.x, b.x), y: min(a.y, b.y), width: abs(a.x - b.x), height: abs(a.y - b.y))
    }

    /// The nearest edge of an area to a point on it, and how far along.
    static func nearest(to p: CGPoint, in area: NSRect) -> Place {
        let distances: [(Edge, CGFloat)] = [(.right, area.maxX - p.x), (.left, p.x - area.minX),
                                            (.top, area.maxY - p.y), (.bottom, p.y - area.minY)]
        var place = Place(edge: distances.min { $0.1 < $1.1 }!.0)
        place.along = min(1, max(0, place.position(of: p, in: area).v / place.length(in: area)))
        return place
    }
}

/// The one black shape, tab or card: it runs from v0 to v1 along the edge and
/// reaches in to `deep`. An open card is the tab grown larger, with the beads
/// inside it, so no join between the two can pinch at some height of card.
/// flare is how far it spreads where it meets the edge; below zero the corners
/// turn the other way and it is a loose pill, as while it is dragged.
struct Outline {
    var deep, v0, v1, flare: CGFloat

    /// A bead's radius and the room round it, so the tab's end follows the ring.
    static let corner: CGFloat = BeadLayer.size / 2 + BeadsView.pad

    func path(_ place: Place, in area: NSRect, origin: CGPoint) -> CGPath {
        func at(_ u: CGFloat, _ v: CGFloat) -> CGPoint {
            let p = place.point(u, v, in: area)
            return CGPoint(x: p.x - origin.x, y: p.y - origin.y)
        }
        let path = CGMutablePath()
        /// A quarter turn round `corner`. At k = 0.55 it is part of a circle; a
        /// larger k eases into it, as the system's own corners do.
        func turn(_ start: CGPoint, _ corner: CGPoint, _ end: CGPoint, _ k: CGFloat) {
            path.addLine(to: start)
            path.addCurve(to: end,
                          control1: CGPoint(x: start.x + (corner.x - start.x) * k, y: start.y + (corner.y - start.y) * k),
                          control2: CGPoint(x: end.x + (corner.x - end.x) * k, y: end.y + (corner.y - end.y) * k))
        }
        let foot = abs(flare), footTurn: CGFloat = flare > 0 ? 0.75 : 0.5523
        // An eased corner of radius r starts 1.34 r away. Where there is less
        // room it starts nearer and is rounder, and still cuts the corner off
        // at the same place.
        let reach = max(1, min(Self.corner * 1.34, deep - foot, (v1 - v0) / 2))
        let k = (4 - 2.343 * min(1, Self.corner / reach)) / 3
        path.move(to: at(0, v0 - flare))
        turn(at(0, v0 - flare), at(0, v0), at(foot, v0), footTurn)
        turn(at(deep - reach, v0), at(deep, v0), at(deep, v0 + reach), k)
        turn(at(deep, v1 - reach), at(deep, v1), at(deep - reach, v1), k)
        turn(at(foot, v1), at(0, v1), at(0, v1 + flare), footTurn)
        path.closeSubpath()
        return path
    }
}

/// An outline on its way to another. Each number moves on a spring that
/// settles in under half a second with almost no overshoot, and a change part
/// way through carries on from where the last had got to, at its speed.
struct OutlineMotion {
    static let stiffness: CGFloat = 187, damping: CGFloat = 24.6
    private static let length = 0.7, frames = 42
    private static let numbers: [WritableKeyPath<Outline, CGFloat>] = [\.deep, \.v0, \.v1, \.flare]

    private var from: Outline, speed: Outline
    let to: Outline
    private let start = CACurrentMediaTime()

    init(at outline: Outline) {
        from = outline
        to = outline
        speed = Outline(deep: 0, v0: 0, v1: 0, flare: 0)
    }

    init(from last: OutlineMotion, to goal: Outline) {
        (from, speed) = last.state(after: CACurrentMediaTime() - last.start)
        to = goal
    }

    private func state(after time: Double) -> (Outline, Outline) {
        var place = to, pace = speed
        let decay = Self.damping / 2, turn = (Self.stiffness - decay * decay).squareRoot()
        let t = CGFloat(time), left = exp(-decay * t), c = cos(turn * t), s = sin(turn * t)
        for number in Self.numbers {
            let a = from[keyPath: number] - to[keyPath: number], b = (speed[keyPath: number] + decay * a) / turn
            place[keyPath: number] += left * (a * c + b * s)
            pace[keyPath: number] = left * ((turn * b - decay * a) * c - (turn * a + decay * b) * s)
        }
        return (place, pace)
    }

    /// The outline drawn afresh for each frame. Left to turn one path into
    /// another, Core Animation moves each corner straight to its new place,
    /// and the rounding is lost on the way.
    func animation(_ path: (Outline) -> CGPath) -> CAKeyframeAnimation {
        let animation = CAKeyframeAnimation(keyPath: "path")
        animation.values = (0...Self.frames).map { path(state(after: Self.length * Double($0) / Double(Self.frames)).0) }
        animation.duration = Self.length
        return animation
    }
}

// MARK: - What is drawn

enum BeadStyle {
    static let ink = NSColor.white
    static let dim = NSColor(white: 1, alpha: 0.62)
    static let faint = NSColor(white: 1, alpha: 0.16)
    static let warm = MenuRows.outputColour
    static let hot = NSColor(srgbRed: 0.93, green: 0.42, blue: 0.39, alpha: 1)

    static func colour(of logo: String) -> NSColor {
        switch logo {
        case "claude", "anthropic": return MenuRows.cacheReadColour
        case "openai": return ink
        default: return MenuRows.inputColour
        }
    }

    static func colour(at percent: Int, of logo: String) -> NSColor {
        percent >= 90 ? hot : percent >= 75 ? warm : colour(of: logo)
    }

    /// The icon of the maker's own app when it is on this Mac, so no logo is
    /// shipped with this one; else a plain symbol or the name's first letter.
    static func mark(for one: Subscription, size: CGFloat) -> NSImage {
        let apps = ["claude": ["com.anthropic.claudefordesktop"], "openai": ["com.openai.codex", "com.openai.chat"]]
        for id in apps[one.logo] ?? [] {
            guard let app = NSWorkspace.shared.urlForApplication(withBundleIdentifier: id) else { continue }
            let icon = NSWorkspace.shared.icon(forFile: app.path)
            return NSImage(size: NSSize(width: size, height: size), flipped: false) { box in
                // An icon keeps a margin of about a tenth inside its image.
                NSBezierPath(ovalIn: box).addClip()
                icon.draw(in: box.insetBy(dx: -size * 0.14, dy: -size * 0.14))
                return true
            }
        }
        let tint = colour(of: one.logo)
        let symbols = ["claude": "asterisk", "openai": "terminal", "openrouter": "arrow.triangle.branch"]
        if let name = symbols[one.logo],
           let symbol = NSImage(systemSymbolName: name, accessibilityDescription: nil)?
               .withSymbolConfiguration(.init(pointSize: size * 0.66, weight: .semibold)) {
            return NSImage(size: NSSize(width: size, height: size), flipped: false) { box in
                let s = symbol.size
                let spot = NSRect(x: box.midX - s.width / 2, y: box.midY - s.height / 2, width: s.width, height: s.height)
                symbol.draw(in: spot)
                tint.set()
                spot.fill(using: .sourceAtop)
                return true
            }
        }
        let letter = NSAttributedString(string: String(one.name.prefix(1)), attributes: [
            .font: NSFont.systemFont(ofSize: size * 0.68, weight: .bold), .foregroundColor: tint])
        return NSImage(size: NSSize(width: size, height: size), flipped: false) { box in
            let s = letter.size()
            letter.draw(at: NSPoint(x: box.midX - s.width / 2, y: box.midY - s.height / 2))
            return true
        }
    }

    /// The mark on a black disc, as it looks at the edge, for the list of them.
    static func disc(for one: Subscription, size: CGFloat) -> NSImage {
        let mark = mark(for: one, size: size * 0.64)
        return NSImage(size: NSSize(width: size, height: size), flipped: false) { box in
            NSColor.black.setFill()
            NSBezierPath(ovalIn: box).fill()
            mark.draw(in: box.insetBy(dx: size * 0.18, dy: size * 0.18))
            return true
        }
    }
}

/// One subscription's figures. As tall as what it has to say.
final class CardView: NSView {
    static let width: CGFloat = 250
    private static let margin = NSEdgeInsets(top: 13, left: 16, bottom: 13, right: 16)
    private static let row: CGFloat = 18

    private enum Line {
        case title(String, String)
        case limit(Subscription.Limit, NSColor)
        /// What is left of a credit, and a bar under it where there is a total.
        case credit(String, String)
        case bar(Int, NSColor)
        case rule
        /// What it is, a share of the whole, an amount, and whether it leads.
        case amount(String, String, String, Bool)
        case note(String)

        var height: CGFloat {
            switch self {
            case .title: return 23
            case .rule: return 11
            case .bar: return 10
            default: return CardView.row
            }
        }
    }

    private let lines: [Line]

    init(_ one: Subscription) {
        var lines: [Line] = [.title(one.name, [one.plan, one.account].filter { !$0.isEmpty }.joined(separator: ", "))]
        lines += one.limits.map { .limit($0, BeadStyle.colour(at: $0.percent, of: one.logo)) }
        for part in one.credit {
            lines.append(.credit(part.name, part.text))
            if let used = part.percent { lines.append(.bar(used, BeadStyle.colour(at: used, of: one.logo))) }
        }
        if !one.asOf.isEmpty && !(one.limits.isEmpty && one.credit.isEmpty) { lines.append(.note("as of \(one.asOf)")) }
        if !one.waiting.isEmpty { lines.append(.note(one.waiting)) }
        if !(one.limits.isEmpty && one.credit.isEmpty && one.waiting.isEmpty) { lines.append(.rule) }
        lines.append(.amount(one.followsReset ? "API price, this week" : "API price, last 7 days", "", one.isPriced ? money(one.total) : "no price", true))
        lines += one.models.map {
            $0.isPriced ? .amount($0.name, String(format: "%.0f%%", $0.share * 100), money($0.total), false)
                : .amount($0.name, "", "no price", false)
        }
        lines += one.notes.map(Line.note)
        if let one = one.perPercent { lines.append(.amount("1% of the week", "", "\u{2248} \(money(one))", false)) }
        if let last = one.lastWeek { lines.append(.amount("Last week, \(last.percent)% used", "", money(last.total), false)) }
        if one.shared { lines.append(.note("Every account used in this folder")) }
        self.lines = lines
        super.init(frame: NSRect(x: 0, y: 0, width: Self.width,
                                 height: Self.margin.top + Self.margin.bottom + lines.reduce(0) { $0 + $1.height }))
        wantsLayer = true
    }

    required init?(coder: NSCoder) { fatalError("not used") }

    override var isFlipped: Bool { true }

    override func draw(_ dirtyRect: NSRect) {
        let left = Self.margin.left, right = bounds.width - Self.margin.right
        var y = Self.margin.top
        for line in lines {
            switch line {
            case let .title(name, plan):
                let end = text(name, at: left, y, size: 13, bold: true)
                text(plan, at: end + 6, y, size: 13, colour: BeadStyle.dim, upTo: right)
            case let .limit(limit, colour):
                text(limit.name, at: left, y, upTo: left + 42)
                text(limit.when, endingAt: right, y, colour: BeadStyle.dim)
                text("\(limit.percent)%", endingAt: right - 74, y, bold: true)
                bar(limit.percent, colour, in: NSRect(x: left + 44, y: y + 6, width: right - 74 - 34 - 6 - left - 44, height: 4))
            case let .credit(name, words):
                text(name, at: left, y, upTo: text(words, endingAt: right, y, bold: true) - 8)
            case let .bar(percent, colour):
                bar(percent, colour, in: NSRect(x: left, y: y + 3, width: right - left, height: 4))
            case .rule:
                BeadStyle.faint.setFill()
                NSRect(x: left, y: y + 4, width: right - left, height: 1).fill()
            case let .amount(what, share, amount, leads):
                let colour = leads ? BeadStyle.ink : BeadStyle.dim
                text(what, at: left, y, bold: leads, colour: colour, upTo: right - (share.isEmpty ? 76 : 114))
                text(share, endingAt: right - 72, y, colour: colour)
                text(amount, endingAt: right, y, bold: leads, colour: colour)
            case let .note(words):
                text(words, at: left, y, size: 11, colour: BeadStyle.dim, upTo: right)
            }
            y += line.height
        }
    }

    private func bar(_ percent: Int, _ colour: NSColor, in whole: NSRect) {
        BeadStyle.faint.setFill()
        NSBezierPath(roundedRect: whole, xRadius: 2, yRadius: 2).fill()
        colour.setFill()
        // Anything used at all is a dot at least, or 1% looks like none.
        let part = percent > 0 ? max(4, whole.width * CGFloat(min(100, percent)) / 100) : 0
        NSBezierPath(roundedRect: NSRect(x: whole.minX, y: whole.minY, width: part, height: 4), xRadius: 2, yRadius: 2).fill()
    }

    private func styled(_ words: String, _ size: CGFloat, _ bold: Bool, _ colour: NSColor) -> NSAttributedString {
        let cut = NSMutableParagraphStyle()
        cut.lineBreakMode = .byTruncatingTail
        return NSAttributedString(string: words, attributes: [
            .font: NSFont.monospacedDigitSystemFont(ofSize: size, weight: bold ? .semibold : .regular),
            .foregroundColor: colour, .paragraphStyle: cut])
    }

    /// Drawn from x, cut short at `limit`; gives where it ended.
    @discardableResult
    private func text(_ words: String, at x: CGFloat, _ y: CGFloat, size: CGFloat = 12, bold: Bool = false,
                      colour: NSColor = BeadStyle.ink, upTo limit: CGFloat = .infinity) -> CGFloat {
        let line = styled(words, size, bold, colour), natural = line.size()
        let width = min(ceil(natural.width), limit - x)
        if width > 0 { line.draw(in: NSRect(x: x, y: y, width: width, height: ceil(natural.height))) }
        return x + width
    }

    /// Drawn up to x; gives where it began.
    @discardableResult
    private func text(_ words: String, endingAt x: CGFloat, _ y: CGFloat, bold: Bool = false, colour: NSColor = BeadStyle.ink) -> CGFloat {
        let line = styled(words, 12, bold, colour), start = x - line.size().width
        line.draw(at: NSPoint(x: start, y: y))
        return start
    }
}

/// A logo inside a ring that fills as its tightest limit does.
final class BeadLayer: CALayer {
    static let size: CGFloat = 30

    convenience init(_ one: Subscription, scale: CGFloat) {
        self.init()
        bounds = CGRect(x: 0, y: 0, width: Self.size, height: Self.size)
        let circle = CGMutablePath()
        circle.addArc(center: CGPoint(x: Self.size / 2, y: Self.size / 2), radius: Self.size / 2 - 2,
                      startAngle: .pi / 2, endAngle: -.pi * 1.5, clockwise: true)
        func ring(_ colour: NSColor, to end: CGFloat, dashes: [NSNumber]? = nil) {
            let ring = CAShapeLayer()
            ring.path = circle
            ring.fillColor = nil
            ring.lineWidth = 2
            ring.lineCap = .round
            ring.strokeColor = colour.cgColor
            ring.strokeEnd = end
            ring.lineDashPattern = dashes
            ring.contentsScale = scale
            addSublayer(ring)
        }
        // Broken when the share used is not known, so it is not taken for 0%.
        ring(BeadStyle.faint, to: 1, dashes: one.tightest == nil ? [1, 4.445] : nil)
        if let used = one.tightest, used > 0 {
            ring(BeadStyle.colour(at: used, of: one.logo), to: min(1, CGFloat(used) / 100))
        }
        let mark = CALayer(), side: CGFloat = 19
        mark.frame = CGRect(x: (Self.size - side) / 2, y: (Self.size - side) / 2, width: side, height: side)
        let image = BeadStyle.mark(for: one, size: side)
        // Drawn at the size a touched bead grows to, so it stays sharp there.
        mark.contentsScale = scale * 1.2
        mark.contents = image.layerContents(forContentsScale: scale * 1.2)
        mark.opacity = (one.tightest ?? 0) >= 100 ? 0.45 : 1
        addSublayer(mark)
    }
}

// MARK: - The panel

final class BeadsPanel: NSPanel {
    init() {
        super.init(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        isOpaque = false
        backgroundColor = .clear
        hasShadow = false
        level = .statusBar
        // Every space and full-screen apps, where the menu bar is hidden.
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
        hidesOnDeactivate = false
        isReleasedWhenClosed = false
        animationBehavior = .none
    }

    override var canBecomeKey: Bool { false }
    override func constrainFrameRect(_ frameRect: NSRect, to screen: NSScreen?) -> NSRect { frameRect }
}

/// The window is as large as the largest card needs and mostly clear, and a
/// clear part of a window lets clicks through to what is behind it. So
/// nothing is resized as the card opens, and Core Animation moves everything
/// with no work here for each frame.
final class BeadsView: NSView {
    private static let pitch = BeadLayer.size + 4
    /// From the edge to a bead, and round the beads.
    static let pad: CGFloat = 5
    static let depth = BeadLayer.size + pad * 2
    private static let flare: CGFloat = 14
    /// The least it may leave clear at the end of an edge, its flare included.
    private static let end = flare + 4
    /// Room for the shadow.
    private static let room: CGFloat = 32
    private static let openAfter = 0.09, switchAfter = 0.06, closeAfter = 0.38

    private let panel = BeadsPanel()
    private let shape = CAShapeLayer()
    private let clip = CAShapeLayer()
    private let cardsView = NSView()
    private let beadsView = NSView()
    private var subscriptions: [Subscription] = []
    private var cards: [CardView] = []
    private var beads: [BeadLayer] = []

    private var place = Place()
    private var area = NSRect.zero
    /// Where the place puts the window, which a drag moves it away from.
    private var home = CGPoint.zero
    private var chosen = 0
    private var isOpen = false
    private var motion = OutlineMotion(at: Outline(deep: 0, v0: 0, v1: 0, flare: 0))
    private var drag: (from: CGPoint, grip: CGVector, moving: Bool)?
    private var pending: (goal: Int?, work: DispatchWorkItem)?
    private var monitors: [Any] = []
    private var tracking: NSTrackingArea?
    private var menuIsOpen = false

    /// The menu of a right click: the one to hide, and the list of them all.
    var hide: (Subscription) -> Void = { _ in }
    var openList: () -> Void = {}

    init() {
        super.init(frame: .zero)
        wantsLayer = true
        shape.fillColor = NSColor.black.cgColor
        shape.strokeColor = NSColor(white: 1, alpha: 0.13).cgColor
        shape.lineWidth = 1
        shape.shadowOffset = CGSize(width: 0, height: -8)
        shape.shadowRadius = 14
        shape.shadowOpacity = 0
        layer?.addSublayer(shape)
        for view in [cardsView, beadsView] {
            view.wantsLayer = true
            addSubview(view)
        }
        cardsView.layer?.mask = clip
        panel.contentView = self
        setAccessibilityElement(true)
        setAccessibilityRole(.group)
        setAccessibilityLabel("Subscriptions")
        restorePlace()
        NotificationCenter.default.addObserver(self, selector: #selector(screensChanged),
                                               name: NSApplication.didChangeScreenParametersNotification, object: nil)
    }

    required init?(coder: NSCoder) { fatalError("not used") }

    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    // MARK: Showing

    /// The newest figures, or none, which takes the beads away.
    func show(_ found: [Subscription]) {
        let id = subscriptions.indices.contains(chosen) ? subscriptions[chosen].id : ""
        subscriptions = found
        let at = found.firstIndex { $0.id == id }
        chosen = at ?? 0
        if at == nil { isOpen = false }
        guard !found.isEmpty else {
            isOpen = false
            drag = nil
            stopWatching()
            panel.orderOut(nil)
            return
        }
        if drag?.moving == true { return }  // picked up again when it is let go
        rebuild()
        panel.orderFrontRegardless()
    }

    /// For docs/screenshots: opens one card without the mouse.
    func open(_ index: Int) {
        guard subscriptions.indices.contains(index) else { return }
        chosen = index
        isOpen = true
        settle(animated: false)
    }

    private func rebuild() {
        cards.forEach { $0.removeFromSuperview() }
        beads.forEach { $0.removeFromSuperlayer() }
        cards = subscriptions.map(CardView.init)
        cards.forEach(cardsView.addSubview)
        let scale = screen.backingScaleFactor
        beads = subscriptions.map { BeadLayer($0, scale: scale) }
        beads.forEach { beadsView.layer?.addSublayer($0) }
        layOut()
        // New figures can come while the card is still opening.
        settle(animated: false, shape: isOpen)
    }

    // MARK: Places

    private var screen: NSScreen {
        let name = UserDefaults.standard.string(forKey: "beadsScreen")
        return NSScreen.screens.first { $0.localizedName == name } ?? NSScreen.screens.first ?? NSScreen()
    }

    private func restorePlace() {
        let saved = UserDefaults.standard
        if let edge = Edge(rawValue: saved.string(forKey: "beadsEdge") ?? "") { place.edge = edge }
        if let along = saved.object(forKey: "beadsAlong") as? Double { place.along = min(1, max(0, along)) }
    }

    private func savePlace(on screen: NSScreen) {
        UserDefaults.standard.set(place.edge.rawValue, forKey: "beadsEdge")
        UserDefaults.standard.set(Double(place.along), forKey: "beadsAlong")
        UserDefaults.standard.set(screen.localizedName, forKey: "beadsScreen")
    }

    @objc private func screensChanged() {
        guard !subscriptions.isEmpty else { return }
        rebuild()
    }

    /// Along the edge: the beads' own run, kept on the screen.
    private var run: ClosedRange<CGFloat> {
        let length = CGFloat(subscriptions.count) * Self.pitch - 4, whole = place.length(in: area)
        let ends = Self.pad + Self.end
        let start = max(ends, min(whole * place.along - length / 2, whole - ends - length))
        return start...(start + length)
    }

    private var tab: ClosedRange<CGFloat> { (run.lowerBound - Self.pad)...(run.upperBound + Self.pad) }

    /// The open shape's run along the edge: as long as the card or the tab,
    /// about the beads' middle and kept on the screen.
    private func openRun(_ index: Int) -> ClosedRange<CGFloat> {
        let size = cards[index].frame.size
        let long = max(place.edge.isUpright ? size.height : size.width, tab.upperBound - tab.lowerBound)
        let middle = (tab.lowerBound + tab.upperBound) / 2
        let start = max(Self.end, min(middle - long / 2, place.length(in: area) - Self.end - long))
        return start...(start + long)
    }

    /// A card's u and v: past the beads, in the middle of the open shape.
    private func cardSpan(_ index: Int) -> (u: ClosedRange<CGFloat>, v: ClosedRange<CGFloat>) {
        let size = cards[index].frame.size, run = openRun(index)
        let long = place.edge.isUpright ? size.height : size.width, deep = place.edge.isUpright ? size.width : size.height
        let start = ((run.lowerBound + run.upperBound - long) / 2).rounded()
        return (Self.depth...(Self.depth + deep), start...(start + long))
    }

    private var outline: Outline {
        let isLoose = drag?.moving == true, run = isOpen && !isLoose ? openRun(chosen) : tab
        return Outline(deep: isOpen && !isLoose ? cardSpan(chosen).u.upperBound : Self.depth,
                       v0: run.lowerBound, v1: run.upperBound, flare: isLoose ? -Outline.corner : Self.flare)
    }

    /// Puts the window and everything in it where the place says, unmoving.
    private func layOut() {
        area = Place.area(of: screen)
        let spans = cards.indices.map(cardSpan)
        let deep = spans.map(\.u.upperBound).max() ?? Self.depth
        let runs = [tab] + cards.indices.map(openRun)
        let from = runs.map(\.lowerBound).min()! - Self.room, to = runs.map(\.upperBound).max()! + Self.room
        // Ends at the edge, which cuts the outline off there and leaves no line.
        let frame = place.rect(u: 0...(deep + Self.room), v: from...to, in: area)
        panel.setFrame(frame, display: false)
        home = frame.origin
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        for view in [cardsView, beadsView] { view.frame = bounds }
        for sub in [shape, clip] { sub.frame = bounds }
        for (card, span) in zip(cards, spans) {
            let spot = place.rect(u: span.u, v: span.v, in: area)
            card.setFrameOrigin(NSPoint(x: spot.minX - frame.minX, y: spot.minY - frame.minY))
        }
        for (i, bead) in beads.enumerated() {
            let p = place.point(Self.pad + BeadLayer.size / 2,
                                run.lowerBound + CGFloat(i) * Self.pitch + BeadLayer.size / 2, in: area)
            bead.position = CGPoint(x: p.x - frame.minX, y: p.y - frame.minY)
        }
        CATransaction.commit()
        if let tracking = tracking { removeTrackingArea(tracking) }
        let spot = place.rect(u: 0...Self.depth, v: tab, in: area).offsetBy(dx: -frame.minX, dy: -frame.minY)
        tracking = NSTrackingArea(rect: spot, options: [.activeAlways, .mouseEnteredAndExited], owner: self, userInfo: nil)
        addTrackingArea(tracking!)
        setAccessibilityChildren(zip(subscriptions, beads).map { one, bead in
            let element = NSAccessibilityElement()
            element.setAccessibilityRole(.staticText)
            element.setAccessibilityParent(self)
            element.setAccessibilityLabel([one.name, one.plan, one.account].filter { !$0.isEmpty }.joined(separator: " "))
            element.setAccessibilityValue((one.limits.map { "\($0.name) \($0.percent)% used" + ($0.when.isEmpty ? "" : ", resets \($0.when)") }
                + one.credit.map { "\($0.name) \($0.text)" } + (one.waiting.isEmpty ? [] : [one.waiting])
                + ["\(one.isPriced ? money(one.total) : "no price") at API rates \(one.followsReset ? "this week" : "in the last 7 days")"]
                + one.notes).joined(separator: "; "))
            element.setAccessibilityFrameInParentSpace(bead.frame)
            // What a right click does, for those who cannot make one.
            element.setAccessibilityCustomActions([NSAccessibilityCustomAction(name: Self.hiding(one)) { [weak self] in
                self?.hide(one)
                return true
            }])
            return element
        })
    }

    // MARK: Moving

    /// Brings the drawing to what is open and chosen now, from wherever it is.
    /// shape says whether the black shape moves there, if not as the rest does.
    private func settle(animated: Bool, shape glides: Bool? = nil) {
        let still = NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
        let moves = animated && !still, flows = (glides ?? animated) && !still
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        let path = { [place, area, home] (outline: Outline) in outline.path(place, in: area, origin: home) }
        motion = flows ? OutlineMotion(from: motion, to: outline) : OutlineMotion(at: outline)
        for layer in [shape, clip] {
            layer.path = path(outline)
            if flows { add(motion.animation(path), to: layer, "path") } else { layer.removeAnimation(forKey: "path") }
        }
        change(shape, "shadowOpacity", to: isOpen ? 0.45 : 0, moves)
        for (i, bead) in beads.enumerated() {
            change(bead, "transform.scale", to: isOpen && i == chosen ? 1.1 : 1, moves)
            change(bead, "opacity", to: isOpen && i != chosen ? 0.6 : 1, moves)
        }
        for (i, card) in cards.enumerated() {
            guard let layer = card.layer else { continue }
            let on = isOpen && i == chosen
            // The words follow the shape in, and are gone before it closes.
            fade(layer, to: on ? 1 : 0, over: on ? 0.26 : 0.12, after: on ? 0.07 : 0, moves)
            let step: CGFloat = !isOpen || on ? 0 : i < chosen ? 10 : -10
            change(layer, place.edge.isUpright ? "transform.translation.y" : "transform.translation.x",
                   to: place.edge.isUpright ? step : -step, moves)
        }
        CATransaction.commit()
    }

    /// The outline's spring, for one number of a layer, started from where the
    /// layer is on the screen.
    private func change(_ layer: CALayer, _ key: String, to value: Any, _ moves: Bool) {
        let from = (layer.presentation() ?? layer).value(forKeyPath: key)
        layer.setValue(value, forKeyPath: key)
        guard moves else { return layer.removeAnimation(forKey: key) }
        let spring = CASpringAnimation(keyPath: key)
        spring.stiffness = OutlineMotion.stiffness
        spring.damping = OutlineMotion.damping
        spring.duration = spring.settlingDuration
        spring.fromValue = from
        add(spring, to: layer, key)
    }

    private func add(_ animation: CAAnimation, to layer: CALayer, _ key: String) {
        // Without this the layer can show where it is going for one frame
        // before it sets off.
        animation.fillMode = .backwards
        animation.preferredFrameRateRange = CAFrameRateRange(minimum: 60, maximum: 120, preferred: 120)
        layer.add(animation, forKey: key)
    }

    private func fade(_ layer: CALayer, to value: Float, over time: Double, after wait: Double, _ moves: Bool) {
        let from = (layer.presentation() ?? layer).opacity
        layer.opacity = value
        guard moves else { return layer.removeAnimation(forKey: "opacity") }
        guard from != value else { return }
        let fade = CABasicAnimation(keyPath: "opacity")
        fade.fromValue = from
        fade.beginTime = layer.convertTime(CACurrentMediaTime(), from: nil) + wait
        fade.duration = time
        fade.fillMode = .backwards
        layer.add(fade, forKey: "opacity")
    }

    // MARK: The mouse

    override func mouseEntered(with event: NSEvent) { watch() }

    /// Follows the pointer only while it is on the beads or a card is open.
    /// The views are not asked, because a card that shrinks as another is
    /// chosen would leave the pointer outside it, and shut.
    private func watch() {
        guard monitors.isEmpty else { return look() }
        let moved: NSEvent.EventTypeMask = [.mouseMoved]
        if let away = NSEvent.addGlobalMonitorForEvents(matching: moved, handler: { [weak self] _ in self?.look() }) {
            monitors.append(away)
        }
        if let here = NSEvent.addLocalMonitorForEvents(matching: moved, handler: { [weak self] event in
            self?.look()
            return event
        }) { monitors.append(here) }
        look()
    }

    private func stopWatching() {
        monitors.forEach(NSEvent.removeMonitor)
        monitors = []
        cancelPending()
    }

    private func cancelPending() {
        pending?.work.cancel()
        pending = nil
    }

    /// Opens, switches or closes a moment from now, so that a pointer passing
    /// by, or slipping off for an instant, does nothing.
    private func plan(_ goal: Int?, after delay: Double) {
        if let pending = pending, pending.goal == goal { return }
        cancelPending()
        let work = DispatchWorkItem { [weak self] in
            guard let self = self else { return }
            self.pending = nil
            if let goal = goal, self.subscriptions.indices.contains(goal) { self.chosen = goal }
            self.isOpen = goal != nil
            self.settle(animated: true)
            if goal == nil { self.stopWatching() }
        }
        pending = (goal, work)
        DispatchQueue.main.asyncAfter(deadline: .now() + delay, execute: work)
    }

    private func look() {
        guard drag == nil, !menuIsOpen, !subscriptions.isEmpty else { return }
        let (u, v) = place.position(of: NSEvent.mouseLocation, in: area)
        let slack: CGFloat = isOpen ? 4 : 0
        if u > -2, u < Self.depth, v > tab.lowerBound - slack, v < tab.upperBound + slack {
            let bead = bead(at: v)
            if isOpen && bead == chosen { cancelPending() }
            else { plan(bead, after: isOpen ? Self.switchAfter : Self.openAfter) }
            return
        }
        guard isOpen else { return stopWatching() }
        let run = openRun(chosen), near: CGFloat = 14
        if u > -2, u < outline.deep + near, v > run.lowerBound - near, v < run.upperBound + near {
            cancelPending()
        } else {
            plan(nil, after: Self.closeAfter)
        }
    }

    private func bead(at v: CGFloat) -> Int { max(0, min(subscriptions.count - 1, Int((v - run.lowerBound + 2) / Self.pitch))) }

    private static func hiding(_ one: Subscription) -> String {
        "Hide \(one.name)" + (one.account.isEmpty ? "" : " (\(one.account))")
    }

    override func rightMouseDown(with event: NSEvent) {
        let (u, v) = place.position(of: panel.convertPoint(toScreen: event.locationInWindow), in: area)
        let isOnTab = u < Self.depth && tab.contains(v)
        guard drag == nil, isOnTab || isOpen, !subscriptions.isEmpty else { return }
        let one = subscriptions[isOnTab ? bead(at: v) : chosen]
        let menu = NSMenu()
        for (title, action) in [(Self.hiding(one), #selector(hideOne)), ("Choose What\u{2019}s Shown\u{2026}", #selector(chooseShown))] {
            let row = menu.addItem(withTitle: title, action: action, keyEquivalent: "")
            row.target = self
            row.representedObject = one
        }
        menu.insertItem(.separator(), at: 1)
        // The card stays as it is while the pointer is on the menu.
        cancelPending()
        menuIsOpen = true
        NSMenu.popUpContextMenu(menu, with: event, for: self)
        menuIsOpen = false
        look()
    }

    @objc private func hideOne(_ sender: NSMenuItem) {
        if let one = sender.representedObject as? Subscription { hide(one) }
    }

    @objc private func chooseShown() { openList() }

    // MARK: Dragging

    private var middle: CGPoint { place.point(Self.depth / 2, (run.lowerBound + run.upperBound) / 2, in: area) }

    override func mouseDown(with event: NSEvent) {
        if event.modifierFlags.contains(.control) { return rightMouseDown(with: event) }
        let p = NSEvent.mouseLocation, (u, v) = place.position(of: p, in: area)
        guard u < Self.depth, tab.contains(v) else { return }
        drag = (p, CGVector(dx: p.x - middle.x, dy: p.y - middle.y), false)
    }

    override func mouseDragged(with event: NSEvent) {
        guard var held = drag else { return }
        let p = NSEvent.mouseLocation
        if !held.moving {
            guard hypot(p.x - held.from.x, p.y - held.from.y) > 5 else { return }
            held.moving = true
            drag = held
            stopWatching()
            isOpen = false
            settle(animated: true)
        }
        let under = NSScreen.screens.first { $0.frame.contains(p) } ?? screen
        let spot = Place.nearest(to: p, in: Place.area(of: under))
        if spot.edge != place.edge {
            // Turned to lie along the edge they are nearest, under the pointer.
            held.grip = .zero
            drag = held
            place = spot
            layOut()
            settle(animated: false)
        }
        panel.setFrameOrigin(NSPoint(x: home.x + p.x - held.grip.dx - middle.x, y: home.y + p.y - held.grip.dy - middle.y))
    }

    override func mouseUp(with event: NSEvent) {
        guard let held = drag else { return }
        guard held.moving else {
            drag = nil
            return look()
        }
        let p = NSEvent.mouseLocation, from = CGPoint(x: p.x - held.grip.dx, y: p.y - held.grip.dy)
        let under = NSScreen.screens.first { $0.frame.contains(p) } ?? screen
        place = Place.nearest(to: p, in: Place.area(of: under))
        savePlace(on: under)
        rebuild()
        drag = nil
        // Let go where it was held, then slid to the edge.
        let rest = panel.frame
        panel.setFrameOrigin(NSPoint(x: home.x + from.x - middle.x, y: home.y + from.y - middle.y))
        settle(animated: true)
        NSAnimationContext.runAnimationGroup { context in
            context.duration = NSWorkspace.shared.accessibilityDisplayShouldReduceMotion ? 0 : 0.34
            context.timingFunction = CAMediaTimingFunction(controlPoints: 0.2, 0.9, 0.3, 1)
            panel.animator().setFrame(rest, display: false)
        }
    }
}
