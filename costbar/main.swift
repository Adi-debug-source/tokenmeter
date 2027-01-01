// Tokenmeter: a menu bar readout of what your AI coding would have cost at
// API rates. On a subscription this is the counterfactual, not a bill.
//
// All the arithmetic lives in ~/.claude/tools/tokenmeter/tokenmeter.py, where
// install.sh puts it. This is only a face for it, so there is one price table
// and not two.

import AppKit
import Foundation

// TOKENMETER_ENGINE names another, to try an app and an engine that are not
// installed yet.
let engine = ProcessInfo.processInfo.environment["TOKENMETER_ENGINE"]
    ?? ("~/.claude/tools/tokenmeter/tokenmeter.py" as NSString).expandingTildeInPath
// Each refresh runs the engine, about half a second on a large history and 9
// when it counts everything (measured 19 December 2026); Refresh Now gives a
// fresh figure at once.
let refreshSeconds: TimeInterval = 90
// An engine that never answers is stopped after this long; the figure stayed
// as it was until the app was started again. The first count of a history of
// several gigabytes takes about a minute.
let engineLimit: TimeInterval = 600

// Which currencies exist, in what order and what they look like is
// tokenmeter.py's business, not this file's. These are only what shows before
// the first load returns; a list kept here once offered four currencies while
// the dashboard offered seven.
var currencyOrder = ["USD", "GBP", "EUR", "INR"]
var currencySymbols: [String: String] = ["GBP": "\u{00A3}", "USD": "$"]

// Everything is held in dollars. Only display converts.
var displayCurrency = UserDefaults.standard.string(forKey: "currency") ?? "USD"
var displayRates: [String: Double] = ["USD": 1.0]

func rate(_ code: String) -> Double { displayRates[code] ?? 1.0 }

// What the user pays a month for a plan, "25 GBP", typed in Preferences and
// given to the engine as it is, or "" for none, as is anything else saved.
var planPrice = savedPlan()

func savedPlan() -> String {
    let saved = UserDefaults.standard.string(forKey: "plan") ?? ""
    let wanted = #"^\d{1,6}(\.\d{1,2})? [A-Z]{3}$"#
    return saved.range(of: wanted, options: .regularExpression) == nil ? "" : saved
}

struct Window {
    var total = 0.0, calls = 0
    var input = 0.0, cacheWrite = 0.0, cacheRead = 0.0, output = 0.0
    // Billed per request, not per token. Zero for most people, but leaving it
    // out of the breakdown made the four lines fail to add up to the total.
    var webSearch = 0.0
    // The window's total tokens, the engine's one definition (token_totals()),
    // for the title and the window's row when Show tokens is on.
    var tokens = 0.0
}

struct Snapshot {
    var today = Window(), week = Window(), month = Window(), all = Window()
    var models: [(String, Double, Int)] = []
    var withoutCache = 0.0
    // The engine works these out (caching_summary()); the menu only shows them.
    var savedPct = 0.0
    var multiple = 0.0
    // What the plan is worth this month (plan_value()), when one is set.
    var plan: (paid: Double, used: Double, multiple: Double)?
    var rateWhen = ""
    var rateLive = true
    var covered = ""
    // Only filled when harnesses or providers are mixed. One harness on one
    // provider sees the menu it always had.
    var multi = false
    var harnesses: [(label: String, status: String, total: Double, calls: Int)] = []
    var providers: [(label: String, measured: Bool, total: Double, calls: Int,
                     models: [(String, Double, Int)])] = []
    // What the engine says must be shown beside the figures: when each price
    // table was checked, and any warning about how far to trust a number.
    var notes: [(level: String, text: String, attention: Bool)] = []
    var found: [Subscription] = []
    /// From before 2.3.0, so it lists only what it would show.
    var isOldEngine = false
    var failed: String?
}

// A fixed locale and separators, not the Mac's own: with a German locale this
// printed 1.234,50 while the sub-penny branch below, the terminal and the
// dashboard all print 1,234.50.
let groupedTwoDP: NumberFormatter = {
    let f = NumberFormatter()
    f.locale = Locale(identifier: "en_US_POSIX")
    f.numberStyle = .decimal
    f.usesGroupingSeparator = true
    f.groupingSeparator = ","
    f.groupingSize = 3
    f.decimalSeparator = "."
    f.minimumFractionDigits = 2
    f.maximumFractionDigits = 2
    return f
}()

func money(_ usd: Double) -> String {
    let x = usd * rate(displayCurrency)
    let s = currencySymbols[displayCurrency] ?? "$"
    // Same rule as money() in tokenmeter.py, so the menu bar and the terminal
    // never disagree about the same figure. Two decimals, thousands separated;
    // four only for a non-zero amount under a penny, so one cheap call reads as
    // 0.0290 and not as free. Rounding thousands to whole units used to make
    // this menu contradict itself, with Saved and With not adding up to
    // Without on screen even though the figures behind them agreed exactly.
    // A negative amount takes its minus before the symbol, -$0.10, not $-0.10.
    if x == 0 { return s + "0.00" }
    let sign = x < 0 ? "-" : "", a = abs(x)
    // Real money below the smallest printable figure. "0.0000" would read as
    // nothing at all, which is the thing being fixed here.
    if a < 0.00005 { return sign + "<" + s + "0.0001" }
    if a < 0.01 { return sign + s + String(format: "%.4f", a) }
    return sign + s + (groupedTwoDP.string(from: NSNumber(value: a)) ?? String(format: "%.2f", a))
}

// A token count as toks() in tokenmeter.py writes it: 999, 1.0k, 1.00M,
// 1.00B. String(format:) rounds the same double the same way Python does.
func toks(_ n: Double) -> String {
    if n >= 1_000_000_000 { return String(format: "%.2fB", n / 1_000_000_000) }
    if n >= 1_000_000 { return String(format: "%.2fM", n / 1_000_000) }
    if n >= 1000 { return String(format: "%.1fk", n / 1000) }
    return String(Int(n))
}

func shownDifference(_ big: Double, _ small: Double) -> Double {
    // A difference that still adds up once both sides have been rounded.
    // With, without and saved were each rounded to the penny on their own, and
    // three roundings of exact figures can leave the column a penny out. The
    // arithmetic behind them is exact; it was the printing that disagreed.
    // Mirrors shown_difference() in tokenmeter.py.
    let r = rate(displayCurrency)
    guard r != 0 else { return big - small }
    return (((big * r * 100).rounded() - (small * r * 100).rounded()) / 100) / r
}

// True when caching cost more than it saved: cache writes that cost more
// than the reads they made possible saved. With nothing cached the two totals
// differ only in the last bit, which is not a cost. Mirrors caching_dearer()
// in tokenmeter.py.
func cachingDearer(_ withoutCache: Double, _ withCache: Double) -> Bool {
    withCache - withoutCache > 1e-9 * max(withCache, withoutCache)
}

func loadSnapshot(plan: String, limits: Bool, credit: Bool, grok: Bool) -> Snapshot {
    var snap = Snapshot()

    guard FileManager.default.fileExists(atPath: engine) else {
        snap.failed = "tokenmeter.py not found; run install.sh"
        return snap
    }

    let task = Process()
    task.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    task.arguments = [engine, "--summary-json"] + (plan.isEmpty ? [] : ["--plan", plan])
        + (limits ? ["--limits"] : []) + (credit ? [] : ["--no-credit"]) + (grok ? [] : ["--no-grok"])
    let pipe = Pipe()
    task.standardOutput = pipe
    // Not a Pipe, which nobody reads: one left unread holds the engine up for
    // good once it has written 64 KB of warnings.
    task.standardError = FileHandle.nullDevice

    do { try task.run() } catch {
        snap.failed = "could not run python3"
        return snap
    }
    let stop = DispatchWorkItem { task.terminate() }
    DispatchQueue.global().asyncAfter(deadline: .now() + engineLimit, execute: stop)
    let out = pipe.fileHandleForReading.readDataToEndOfFile()
    task.waitUntilExit()
    stop.cancel()

    if task.terminationReason == .uncaughtSignal {
        snap.failed = "the engine was stopped before it answered"
        return snap
    }
    guard let root = (try? JSONSerialization.jsonObject(with: out)) as? [String: Any] else {
        // One from before 2.3.0 refuses --no-credit, and one from before
        // 2.3.1 --no-grok. It would ask for what is switched off, so it is
        // left to ask for nothing.
        if !credit || !grok { return loadSnapshot(plan: plan, limits: false, credit: true, grok: true) }
        // An engine that refuses the price, an older one among them, must not
        // cost the menu its figures.
        if !plan.isEmpty { return loadSnapshot(plan: "", limits: limits, credit: credit, grok: grok) }
        snap.failed = "no readable output"
        return snap
    }

    func window(_ key: String) -> Window {
        var w = Window()
        guard let d = root[key] as? [String: Any] else { return w }
        w.total = d["total"] as? Double ?? 0
        w.calls = d["calls"] as? Int ?? 0
        w.input = d["input"] as? Double ?? 0
        w.cacheWrite = d["cache_write"] as? Double ?? 0
        w.cacheRead = d["cache_read"] as? Double ?? 0
        w.output = d["output"] as? Double ?? 0
        w.webSearch = d["web_search"] as? Double ?? 0
        w.tokens = (d["tokens"] as? [String: Any])?["total"] as? Double ?? 0
        return w
    }

    snap.today = window("today")
    snap.week = window("week")
    snap.month = window("month")
    snap.all = window("all")
    snap.withoutCache = root["without_cache"] as? Double ?? 0
    snap.savedPct = root["saved_pct"] as? Double ?? 0
    snap.multiple = root["multiple"] as? Double ?? 0
    if let p = root["plan"] as? [String: Double], let paid = p["paid"], let used = p["used"] {
        snap.plan = (paid, used, p["multiple"] ?? 0)
    }
    snap.covered = root["covered"] as? String ?? ""
    snap.rateWhen = root["rate_when"] as? String ?? ""
    snap.rateLive = root["rate_live"] as? Bool ?? true
    if let r = root["rates"] as? [String: Double] {
        displayRates = r
        displayRates["USD"] = 1.0
    }
    if let cur = root["currencies"] as? [String: [String: String]] {
        for (code, info) in cur where info["symbol"] != nil {
            currencySymbols[code] = info["symbol"]!
        }
    }
    if let order = root["currency_order"] as? [String], !order.isEmpty {
        currencyOrder = order
    }
    if let ms = root["models"] as? [[String: Any]] {
        snap.models = ms.map { (($0["name"] as? String) ?? "?",
                                ($0["total"] as? Double) ?? 0,
                                ($0["calls"] as? Int) ?? 0) }
    }
    snap.multi = root["multi"] as? Bool ?? false
    if let hs = root["harnesses"] as? [[String: Any]] {
        snap.harnesses = hs.map { (($0["label"] as? String) ?? "?", ($0["status"] as? String) ?? "",
                                   ($0["total"] as? Double) ?? 0, ($0["calls"] as? Int) ?? 0) }
    }
    if let ps = root["providers"] as? [[String: Any]] {
        snap.providers = ps.map { p in
            let ms = (p["models"] as? [[String: Any]] ?? []).map {
                (($0["name"] as? String) ?? "?", ($0["total"] as? Double) ?? 0, ($0["calls"] as? Int) ?? 0)
            }
            return ((p["label"] as? String) ?? "?", (p["measured"] as? Bool) ?? false,
                    (p["total"] as? Double) ?? 0, (p["calls"] as? Int) ?? 0, ms)
        }
    }
    if let ns = root["notes"] as? [[String: Any]] {
        // The engine says which notes need attention. One from before 1.3.6
        // does not, and its warnings are taken to.
        snap.notes = ns.map {
            let level = ($0["level"] as? String) ?? "info"
            return (level, ($0["text"] as? String) ?? "",
                    ($0["attention"] as? Bool) ?? (level == "warn"))
        }
    }
    snap.isOldEngine = root["widget"] == nil
    snap.found = ((root["widget"] ?? root["subscriptions"]) as? [[String: Any]] ?? []).compactMap(Subscription.init)
    return snap
}

// The rows of the menu, copied from Bytemeter's Sources/Bytemeter/MenuRows.swift
// so the two apps' menus share one set of measurements, and adapted to this
// one-file build.
//
// The rows that only inform are drawn by views: AppKit draws a disabled menu
// item grey whatever colour its attributed title asks for, and these rows
// must stay disabled, or they would highlight on hover and look clickable. A
// view is drawn exactly as it is.
//
// The four period rows are standard items, because they are chosen, and
// AppKit gives a view item no key events, so Return cannot choose one
// (tested on macOS 27): as standard items Return, the tick, the highlight and
// VoiceOver are AppKit's own. Their figures sit at right tab stops, and the
// views draw to the same edge, so every figure lines up.
enum MenuRows {

    /// Where a standard item's title starts. Measured on macOS 27: AppKit pads
    /// a titled item by 34 points in all, and while any item shows a tick it
    /// adds a 14 point column on the left. The period rows always carry a
    /// tick, so the column is always there.
    static let inset: CGFloat = 17 + 14
    /// Where a submenu's rows start: it has no ticks, so no tick column.
    static let plainInset: CGFloat = 17
    /// The right edge of the figures, measured from the text start. AppKit
    /// keeps its shortcut column, about 47 points, to the right of a standard
    /// item's title, so this makes the menu 316 points wide.
    static let figureColumn: CGFloat = 235
    /// How wide a sentence may run before it wraps: to the shortcuts' right
    /// edge, past the figures, since a sentence has no figure to line up.
    static let textColumn: CGFloat = 268
    /// The notes are long sentences, so their submenu is wider.
    static let noteColumn: CGFloat = 360
    static let trailingInset: CGFloat = 17
    /// The height AppKit gives a standard item here, so the rows keep the
    /// same rhythm as the commands below them.
    static let rowHeight: CGFloat = 24
    /// Between a figure and the grey one beside it.
    static let gap: CGFloat = 12

    /// One size for every row, AppKit's own menu size, so the rows read at
    /// the same size as the commands; 11 points for headers.
    static let textFont = NSFont.systemFont(ofSize: NSFont.systemFontSize)
    static let figureFont = NSFont.monospacedDigitSystemFont(ofSize: NSFont.systemFontSize, weight: .regular)
    static let headerFont = NSFont.systemFont(ofSize: NSFont.smallSystemFontSize, weight: .semibold)

    /// The parts of a bill in the dashboard's colours, --s1 to --s5 in
    /// dashboard/dashboard.css, which a test holds these to. The only colour
    /// in the menu.
    static let cacheReadColour = colour(0xd97757)
    static let cacheWriteColour = colour(0x5b9dd9)
    static let outputColour = colour(0xd4a03c)
    static let inputColour = colour(0x9085e9)
    static let webSearchColour = colour(0x1aa382)

    static func colour(_ hex: Int) -> NSColor {
        NSColor(srgbRed: CGFloat((hex >> 16) & 0xff) / 255, green: CGFloat((hex >> 8) & 0xff) / 255,
                blue: CGFloat(hex & 0xff) / 255, alpha: 1)
    }

    static func width(inset: CGFloat) -> CGFloat { inset + textColumn + trailingInset }

    /// The widest of these figures, so a column of them can be lined up.
    static func figureWidth(_ texts: [String]) -> CGFloat {
        texts.map { ceil(($0 as NSString).size(withAttributes: [.font: figureFont]).width) }.max() ?? 0
    }

    // MARK: - Items

    static func header(_ text: String, inset: CGFloat = inset, width: CGFloat? = nil) -> NSMenuItem {
        let view = MenuRowView(content: .header(text), inset: inset, height: rowHeight, width: width)
        view.setAccessibilityLabel(text)
        return item(view)
    }

    /// Where the period rows' costs and tokens end: at the figure column, the
    /// costs set in by the widest token count, unless the widest label and
    /// cost need more, as a large total in yen or rupees can. A cost that ran
    /// past its tab stop would jump to the next one and break both columns.
    static func periodEdges(labels: [String], costs: [String], tokens: [String]?) -> (cost: CGFloat, tokens: CGFloat) {
        let label = labels.map { ceil(($0 as NSString).size(withAttributes: [.font: textFont]).width) }.max() ?? 0
        let needed = label + 16 + figureWidth(costs)
        guard let tokens = tokens else { return (max(figureColumn, needed), 0) }
        let tokensWidth = figureWidth(tokens)
        let cost = max(figureColumn - tokensWidth - gap, needed)
        return (cost, cost + gap + tokensWidth)
    }

    /// One of the four periods the menu bar can show: the cost in full
    /// contrast and, with Show Tokens on, the tokens grey beside it, ticked
    /// when it is the one showing, and chosen with a click, Return or
    /// VoiceOver, which send the item's action. `edges` come from
    /// `periodEdges`, the same for all four, so the columns line up.
    static func period(_ label: String, cost: String, tokens: String?, edges: (cost: CGFloat, tokens: CGFloat),
                       chosen: Bool, toolTip: String?, action: Selector, target: AnyObject,
                       representedObject: Any) -> NSMenuItem {
        let style = NSMutableParagraphStyle()
        style.tabStops = [NSTextTab(textAlignment: .right, location: edges.cost)]
            + (tokens == nil ? [] : [NSTextTab(textAlignment: .right, location: edges.tokens)])
        // No colour on the label or the cost, so AppKit draws them in its
        // own, white while highlighted.
        let title = NSMutableAttributedString(string: label + "\t", attributes: [.font: textFont, .paragraphStyle: style])
        title.append(NSAttributedString(string: cost, attributes: [.font: figureFont, .paragraphStyle: style]))
        if let tokens = tokens {
            title.append(NSAttributedString(string: "\t" + tokens, attributes: [
                .font: figureFont, .paragraphStyle: style, .foregroundColor: NSColor.secondaryLabelColor]))
        }
        let row = NSMenuItem(title: label, action: action, keyEquivalent: "")
        row.attributedTitle = title
        row.target = target
        row.representedObject = representedObject
        row.state = chosen ? .on : .off
        row.toolTip = toolTip
        return row
    }

    /// A sentence, grey unless it is news. One wider than its column wraps
    /// rather than widening the menu.
    static func text(_ text: String, inset: CGFloat = inset, column: CGFloat = textColumn,
                     colour: NSColor = .secondaryLabelColor, toolTip: String? = nil) -> NSMenuItem {
        let wraps = (text as NSString).size(withAttributes: [.font: textFont]).width > column
        let height = wraps ? wrappedHeight(text, column: column) : rowHeight
        let view = MenuRowView(content: .text(text, column: column, wraps: wraps, colour: colour), inset: inset,
                               height: height, width: inset + column + trailingInset)
        view.setAccessibilityLabel(text)
        view.toolTip = toolTip
        let row = item(view)
        row.toolTip = toolTip
        return row
    }

    /// The widths of a breakdown's columns, the widest of each, so that every
    /// row of the submenu lines up whatever its section.
    struct Columns {
        var label: CGFloat = 0, amount: CGFloat = 0, detail: CGFloat = 0
        static let dot: CGFloat = 14, indent: CGFloat = 12, labelGap: CGFloat = 20

        mutating func fit(_ label: String, dot: Bool, indent: Bool, amount: String, detail: String) {
            let name = ceil((label as NSString).size(withAttributes: [.font: MenuRows.textFont]).width)
            self.label = max(self.label, name + (dot ? Columns.dot : 0) + (indent ? Columns.indent : 0))
            self.amount = max(self.amount, MenuRows.figureWidth([amount]))
            self.detail = max(self.detail, MenuRows.figureWidth([detail]))
        }

        var width: CGFloat {
            max(MenuRows.width(inset: MenuRows.plainInset),
                MenuRows.plainInset + label + Columns.labelGap + amount + MenuRows.gap + detail + MenuRows.trailingInset)
        }
    }

    /// One row of a breakdown: a dot in its colour if it has one, the name,
    /// the amount, and grey at the edge its share or its calls.
    static func part(_ label: String, dot: NSColor?, indent: Bool = false, amount: String, detail: String,
                     columns: Columns, toolTip: String? = nil) -> NSMenuItem {
        let view = MenuRowView(content: .part(label: label, dot: dot, indent: indent, amount: amount, detail: detail,
                                              detailWidth: columns.detail),
                               inset: plainInset, height: rowHeight, width: columns.width)
        view.setAccessibilityLabel("\(label): \(amount), \(detail)")
        view.toolTip = toolTip
        let row = item(view)
        row.toolTip = toolTip
        return row
    }

    /// One bar split into the parts, each its share of the whole.
    static func split(_ parts: [(share: Double, colour: NSColor)], width: CGFloat) -> NSMenuItem {
        let view = MenuRowView(content: .split(parts), inset: plainInset, height: 14, width: width)
        view.setAccessibilityElement(false)
        return item(view)
    }

    /// The warning row's title: a yellow triangle, then the words.
    static func warningTitle(_ text: String) -> NSAttributedString {
        let title = NSMutableAttributedString()
        if let symbol = NSImage(systemSymbolName: "exclamationmark.triangle", accessibilityDescription: "Warning")?
            .withSymbolConfiguration(NSImage.SymbolConfiguration(paletteColors: [.systemYellow])) {
            let mark = NSTextAttachment()
            mark.image = symbol
            mark.bounds = NSRect(x: 0, y: -2, width: symbol.size.width, height: symbol.size.height)
            title.append(NSAttributedString(attachment: mark))
            title.append(NSAttributedString(string: " "))
        }
        title.append(NSAttributedString(string: text))
        title.addAttribute(.font, value: textFont, range: NSRange(location: 0, length: title.length))
        return title
    }

    private static func item(_ view: MenuRowView) -> NSMenuItem {
        let item = NSMenuItem(title: "", action: nil, keyEquivalent: "")
        item.isEnabled = false
        item.view = view
        return item
    }

    private static func wrappedHeight(_ text: String, column: CGFloat) -> CGFloat {
        let bounds = (text as NSString).boundingRect(
            with: NSSize(width: column, height: .greatestFiniteMagnitude),
            options: [.usesLineFragmentOrigin, .usesFontLeading],
            attributes: [.font: textFont])
        return max(rowHeight, ceil(bounds.height) + 8)
    }
}

final class MenuRowView: NSView {

    enum Content {
        case header(String)
        case text(String, column: CGFloat, wraps: Bool, colour: NSColor)
        case part(label: String, dot: NSColor?, indent: Bool, amount: String, detail: String, detailWidth: CGFloat)
        case split([(share: Double, colour: NSColor)])
    }

    private let content: Content
    private let inset: CGFloat

    init(content: Content, inset: CGFloat, height: CGFloat, width: CGFloat? = nil) {
        self.content = content
        self.inset = inset
        super.init(frame: NSRect(x: 0, y: 0, width: width ?? MenuRows.width(inset: inset), height: height))
        // The menu may be wider than this row, for a long command title; the
        // row stretches, and the figures keep to its right edge.
        autoresizingMask = [.width]
        setAccessibilityElement(true)
        setAccessibilityRole(.staticText)
    }

    required init?(coder: NSCoder) { fatalError("not used") }

    override var isFlipped: Bool { true }

    private var right: CGFloat { bounds.width - MenuRows.trailingInset }

    private static func lineHeight(_ font: NSFont) -> CGFloat { ceil(font.ascender - font.descender) }

    /// Colours are the dynamic system ones, resolved at draw time against the
    /// menu's own appearance, so light and dark menus both come out right.
    override func draw(_ dirtyRect: NSRect) {
        switch content {
        case let .header(text):
            drawLine(text, font: MenuRows.headerFont, colour: .secondaryLabelColor, x: inset, width: right - inset)

        case let .text(text, column, wraps, colour):
            let attributes: [NSAttributedString.Key: Any] = [.font: MenuRows.textFont, .foregroundColor: colour]
            if wraps {
                (text as NSString).draw(with: NSRect(x: inset, y: 4, width: column, height: bounds.height - 8),
                                        options: [.usesLineFragmentOrigin, .usesFontLeading], attributes: attributes)
            } else {
                drawLine(text, font: MenuRows.textFont, colour: colour, x: inset, width: column)
            }

        case let .part(label, dot, indent, amount, detail, detailWidth):
            drawRight(detail, colour: .secondaryLabelColor, right: right)
            let amountRight = right - detailWidth - MenuRows.gap
            let amountWidth = drawRight(amount, colour: .labelColor, right: amountRight)
            var x = inset + (indent ? MenuRows.Columns.indent : 0)
            if let dot = dot {
                dot.setFill()
                NSBezierPath(ovalIn: NSRect(x: x, y: (bounds.height - 8) / 2, width: 8, height: 8)).fill()
                x += MenuRows.Columns.dot
            }
            drawLine(label, font: MenuRows.textFont, colour: .labelColor, x: x,
                     width: amountRight - amountWidth - 8 - x)

        case let .split(parts):
            let track = NSRect(x: inset, y: (bounds.height - 6) / 2, width: right - inset, height: 6)
            NSGraphicsContext.saveGraphicsState()
            NSBezierPath(roundedRect: track, xRadius: 3, yRadius: 3).addClip()
            NSColor.quaternaryLabelColor.setFill()
            track.fill()
            var x = track.minX
            for part in parts where part.share > 0 {
                let width = track.width * CGFloat(min(1, part.share))
                part.colour.setFill()
                NSRect(x: x, y: track.minY, width: width, height: track.height).fill()
                x += width
            }
            NSGraphicsContext.restoreGraphicsState()
        }
    }

    /// One line from `x`, vertically centred, cut short with an ellipsis
    /// rather than overflowing.
    private func drawLine(_ text: String, font: NSFont, colour: NSColor, x: CGFloat, width: CGFloat) {
        let style = NSMutableParagraphStyle()
        style.lineBreakMode = .byTruncatingTail
        let lineHeight = Self.lineHeight(font)
        (text as NSString).draw(with: NSRect(x: x, y: (bounds.height - lineHeight) / 2, width: max(0, width),
                                             height: lineHeight),
                                options: [.usesLineFragmentOrigin, .truncatesLastVisibleLine],
                                attributes: [.font: font, .foregroundColor: colour, .paragraphStyle: style])
    }

    /// A figure right-aligned at `right`, vertically centred. Returns its width.
    @discardableResult
    private func drawRight(_ text: String, colour: NSColor, right: CGFloat) -> CGFloat {
        let attributes: [NSAttributedString.Key: Any] = [.font: MenuRows.figureFont, .foregroundColor: colour]
        let width = (text as NSString).size(withAttributes: attributes).width
        (text as NSString).draw(at: NSPoint(x: right - width, y: (bounds.height - Self.lineHeight(MenuRows.figureFont)) / 2),
                                withAttributes: attributes)
        return width
    }
}

// Preferences, a small window modelled on Bytemeter's
// Sources/Bytemeter/PreferencesWindow.swift. Plain controls, no tabs. A menu
// item cannot take Command-comma for a submenu, so this is a window, and
// there is only ever one: a second Command-comma brings it to the front.
final class PreferencesWindow: NSWindowController {

    private let controller: Controller
    private var currencyPopUp: NSPopUpButton!
    private var ratesNote: NSTextField!
    private var tokensSwitch: NSSwitch!
    private var beadsSwitch: NSSwitch!
    private var choices: ChoicesList!
    private var planField: NSTextField!
    private var planCode: NSTextField!

    private static let textWidth: CGFloat = 320

    init(controller: Controller) {
        self.controller = controller
        let window = PreferencesPanel(
            contentRect: NSRect(x: 0, y: 0, width: 368, height: 200),
            styleMask: [.titled, .closable],
            backing: .buffered, defer: false)
        window.title = "Tokenmeter Preferences"
        window.isReleasedWhenClosed = false
        super.init(window: window)
        buildContent()
        window.center()
    }

    required init?(coder: NSCoder) { fatalError("not used") }

    private func buildContent() {
        let stack = NSStackView()
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 8
        stack.edgeInsets = NSEdgeInsets(top: 22, left: 24, bottom: 22, right: 24)
        stack.translatesAutoresizingMaskIntoConstraints = false

        currencyPopUp = NSPopUpButton(frame: .zero, pullsDown: false)
        currencyPopUp.target = self
        currencyPopUp.action = #selector(chooseCurrency)
        currencyPopUp.setAccessibilityLabel("Currency")
        stack.addArrangedSubview(labelled("Currency", currencyPopUp))
        ratesNote = caption("")
        stack.addArrangedSubview(ratesNote)

        stack.setCustomSpacing(16, after: ratesNote)
        stack.addArrangedSubview(divider())
        stack.setCustomSpacing(16, after: stack.arrangedSubviews.last!)

        planField = NSTextField(string: "")
        planField.placeholderString = "None"
        planField.alignment = .right
        planField.target = self
        planField.action = #selector(changePlan)
        planField.cell?.sendsActionOnEndEditing = true
        planField.setAccessibilityLabel("Monthly plan price")
        planField.widthAnchor.constraint(equalToConstant: 72).isActive = true
        planCode = NSTextField(labelWithString: "")
        planCode.textColor = .secondaryLabelColor
        let planRow = labelled("Monthly Plan", planField)
        planRow.addArrangedSubview(planCode)
        stack.addArrangedSubview(planRow)
        let planNote = caption("What you pay a month. The menu then shows what this month's use would "
                               + "have cost at API rates beside it. Leave it empty for none.")
        stack.addArrangedSubview(planNote)

        stack.setCustomSpacing(16, after: planNote)
        stack.addArrangedSubview(divider())
        stack.setCustomSpacing(16, after: stack.arrangedSubviews.last!)

        tokensSwitch = NSSwitch()
        tokensSwitch.target = self
        tokensSwitch.action = #selector(switchTokens)
        // The switch names itself; the label read out as well would say it twice.
        tokensSwitch.setAccessibilityLabel("Show Tokens")
        let tokensRow = labelled("Show Tokens", tokensSwitch)
        tokensRow.arrangedSubviews.first?.setAccessibilityElement(false)
        stack.addArrangedSubview(tokensRow)
        stack.addArrangedSubview(caption("Total tokens beside the cost, in the menu bar and on every period row: "
                                         + "uncached input, cache writes, cache reads and output."))

        stack.setCustomSpacing(16, after: stack.arrangedSubviews.last!)
        stack.addArrangedSubview(divider())
        stack.setCustomSpacing(16, after: stack.arrangedSubviews.last!)

        beadsSwitch = NSSwitch()
        beadsSwitch.target = self
        beadsSwitch.action = #selector(switchBeads)
        beadsSwitch.setAccessibilityLabel("Show Plans at the Screen\u{2019}s Edge")
        let beadsRow = labelled("Show Plans at the Screen\u{2019}s Edge", beadsSwitch)
        beadsRow.arrangedSubviews.first?.setAccessibilityElement(false)
        stack.addArrangedSubview(beadsRow)
        stack.addArrangedSubview(caption("Drag the logos to any edge; right-click one to hide it. Every five minutes this asks "
                                         + "Claude Code for your limits, using none, and, if on, Grok for xAI\u{2019}s and Hermes Agent "
                                         + "for OpenRouter\u{2019}s."))
        choices = ChoicesList(width: Self.textWidth) { [controller] in controller.choose($0, $1) }
        stack.setCustomSpacing(14, after: stack.arrangedSubviews.last!)
        stack.addArrangedSubview(choices)

        guard let window = window, let content = window.contentView else { return }
        content.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            stack.topAnchor.constraint(equalTo: content.topAnchor),
            stack.bottomAnchor.constraint(equalTo: content.bottomAnchor),
        ])
        window.initialFirstResponder = currencyPopUp
    }

    /// The controls from the settings and the latest figures: the currencies
    /// the engine offers, at its rates, and when those were fetched.
    /// The list is rebuilt only when it has changed, since a refresh comes
    /// every 90 seconds and may land while the list is open.
    func refresh(_ snap: Snapshot) {
        let titles = currencyOrder.map { code -> String in
            let sym = currencySymbols[code] ?? ""
            return code == "USD" ? "\(sym) USD  (billed)" : String(format: "%@ %@  %.4f", sym, code, rate(code))
        }
        if currencyPopUp.itemTitles != titles {
            currencyPopUp.removeAllItems()
            for (code, title) in zip(currencyOrder, titles) {
                currencyPopUp.addItem(withTitle: title)
                currencyPopUp.lastItem?.representedObject = code
            }
        }
        if let index = currencyOrder.firstIndex(of: displayCurrency) { currencyPopUp.selectItem(at: index) }
        // After a failed read there is no date to give; the last one stays.
        if snap.failed == nil {
            ratesNote.stringValue = snap.rateLive ? "Live rates, \(snap.rateWhen)" : "Rates: \(snap.rateWhen)"
        }
        tokensSwitch.state = controller.showTokens ? .on : .off
        beadsSwitch.state = controller.showBeads ? .on : .off
        let was = window?.frame.height
        choices.isHidden = !controller.showBeads
        // Until the limits have been asked for once, the list would say of a
        // plan that nothing says how much is left.
        choices.show(controller.hasAsked ? controller.found : nil, controller.choices, failed: snap.failed, isOldEngine: snap.isOldEngine)
        window?.layoutIfNeeded()
        if window?.frame.height != was { keepOnScreen() }
        showPlan()
    }

    /// The list grows the window downwards, which could take its end off the
    /// screen. Its top is what must stay in reach.
    private func keepOnScreen() {
        guard let window = window, let free = (window.screen ?? NSScreen.main)?.visibleFrame else { return }
        let low = max(window.frame.minY, free.minY)
        window.setFrameOrigin(NSPoint(x: window.frame.minX, y: min(low, free.maxY - window.frame.height)))
    }

    /// The saved plan, unless the field is being typed in. Its own currency
    /// stays beside it when the menu's changes: the price did not. With none
    /// saved, it is the menu's, and the next amount typed is in that.
    private func showPlan() {
        guard planField.currentEditor() == nil else { return }
        let parts = planPrice.split(separator: " ").map(String.init)
        planField.stringValue = parts.first ?? ""
        planCode.stringValue = parts.last ?? displayCurrency
    }

    func show(_ snap: Snapshot) {
        refresh(snap)
        NSApp.activate(ignoringOtherApps: true)
        window?.makeKeyAndOrderFront(nil)
    }

    // MARK: - Controls

    private func caption(_ text: String) -> NSTextField {
        let field = NSTextField(wrappingLabelWithString: text)
        field.font = NSFont.systemFont(ofSize: NSFont.smallSystemFontSize)
        field.textColor = .secondaryLabelColor
        field.translatesAutoresizingMaskIntoConstraints = false
        field.widthAnchor.constraint(equalToConstant: Self.textWidth).isActive = true
        return field
    }

    private func divider() -> NSView {
        let line = NSBox()
        line.boxType = .separator
        line.translatesAutoresizingMaskIntoConstraints = false
        line.widthAnchor.constraint(equalToConstant: Self.textWidth).isActive = true
        return line
    }

    private func labelled(_ title: String, _ control: NSView) -> NSStackView {
        let row = NSStackView(views: [NSTextField(labelWithString: title), control])
        row.orientation = .horizontal
        row.spacing = 10
        return row
    }

    // MARK: - Actions

    @objc private func chooseCurrency() {
        if let code = currencyPopUp.selectedItem?.representedObject as? String {
            controller.chooseCurrency(code)
        }
    }

    /// Enter, Tab, leaving the field or closing the window. An amount is in
    /// the currency shown beside it; one that cannot be read is put back.
    @objc private func changePlan() {
        let typed = planField.stringValue.trimmingCharacters(in: .whitespaces).replacingOccurrences(of: ",", with: ".")
        let was = planPrice.split(separator: " ").first.map(String.init) ?? ""
        if typed != was {
            if typed.isEmpty || typed.range(of: #"^\d{1,6}(\.\d{1,2})?$"#, options: .regularExpression) != nil {
                controller.choosePlan((Double(typed) ?? 0) > 0 ? "\(typed) \(planCode.stringValue)" : "")
            } else {
                NSSound.beep()
            }
        }
        // Before the field is left, which sends this action again.
        planField.stringValue = planPrice.split(separator: " ").first.map(String.init) ?? ""
        window?.makeFirstResponder(nil)
        showPlan()
    }

    @objc private func switchTokens() {
        controller.showTokens = tokensSwitch.state == .on
        controller.render()
    }

    @objc private func switchBeads() { controller.chooseBeads(beadsSwitch.state == .on) }
}

/// Every plan, account and credit the engine found, each with a switch for its
/// logo at the screen's edge. The engine says what each is and why it leaves
/// one out; the only words added here are for what the switches do.
final class ChoicesList: NSStackView {
    private static let groups = [("plan", "Plans"), ("credit", "Prepaid Credit"), ("call", "Cost Only")]
    /// Past this it scrolls, so the window still fits a small screen: the rest
    /// of it is about 540 points.
    private var tallest: CGFloat {
        min(280, max(120, ((window?.screen ?? NSScreen.main)?.visibleFrame.height ?? 0) - 540))
    }

    private let choose: (Subscription, Bool) -> Void
    private let wide: CGFloat
    private let scroll = NSScrollView(), rows = NSStackView()
    private var tall: NSLayoutConstraint!
    private var row: [String: ChoiceRow] = [:]
    private var laidOut: [String] = []
    private let said: NSTextField, only: NSTextField

    init(width: CGFloat, choose: @escaping (Subscription, Bool) -> Void) {
        self.choose = choose
        wide = width
        said = ChoiceRow.words("", small: true)
        only = ChoiceRow.words("These switches change only the screen\u{2019}s edge. Every cost, report and saved record still counts them all.", small: true)
        super.init(frame: .zero)
        orientation = .vertical
        alignment = .leading
        spacing = 10
        rows.orientation = .vertical
        rows.alignment = .leading
        rows.spacing = 6
        rows.translatesAutoresizingMaskIntoConstraints = false
        let top = FlippedClipView()
        top.drawsBackground = false
        scroll.contentView = top
        scroll.documentView = rows
        scroll.drawsBackground = false
        scroll.hasVerticalScroller = true
        scroll.scrollerStyle = .overlay
        scroll.translatesAutoresizingMaskIntoConstraints = false
        tall = scroll.heightAnchor.constraint(equalToConstant: 0)
        NSLayoutConstraint.activate([tall, scroll.widthAnchor.constraint(equalToConstant: width),
                                     rows.widthAnchor.constraint(equalToConstant: width),
                                     rows.topAnchor.constraint(equalTo: top.topAnchor),
                                     rows.leadingAnchor.constraint(equalTo: top.leadingAnchor),
                                     said.widthAnchor.constraint(equalToConstant: width),
                                     only.widthAnchor.constraint(equalToConstant: width)])
        [said, scroll, only].forEach(addArrangedSubview)
    }

    required init?(coder: NSCoder) { fatalError("not used") }

    /// found is nil until the engine has answered once; failed is why it has not.
    func show(_ found: [Subscription]?, _ choices: Choices, failed: String?, isOldEngine: Bool) {
        let all = found ?? []
        var held: String?
        // Made again only when they are not the same ones, so a refresh does
        // not take a switch from under the pointer or the keys.
        if laidOut != all.map({ $0.kind + $0.id }) {
            laidOut = all.map { $0.kind + $0.id }
            held = row.first { $0.value.isHeld }?.key
            rows.arrangedSubviews.forEach { $0.removeFromSuperview() }
            row = [:]
            for (kind, title) in Self.groups {
                let mine = all.filter { $0.kind == kind }
                guard !mine.isEmpty else { continue }
                let heading = ChoiceRow.words(title, small: true)
                heading.font = .systemFont(ofSize: NSFont.smallSystemFontSize, weight: .semibold)
                if let last = rows.arrangedSubviews.last { rows.setCustomSpacing(12, after: last) }
                rows.addArrangedSubview(heading)
                for one in mine {
                    let view = ChoiceRow(width: wide, choose: choose)
                    row[one.id] = view
                    rows.addArrangedSubview(view)
                }
            }
        }
        for one in all { row[one.id]?.show(one, choices) }
        let shown = all.filter { choices.shows($0.id, leftOut: $0.leftOut) }.count
        said.stringValue = found == nil ? failed.map { "Your plans could not be read: \($0)." } ?? "Looking for your plans\u{2026}"
            : all.isEmpty ? isOldEngine ? "No plan could be listed." : "Nothing found yet. A plan is listed here once Claude Code, Codex, Grok or Hermes Agent has been used on this Mac."
            : "\(all.count) found, \(shown == 0 ? "none" : "\(shown)") shown at the screen\u{2019}s edge."
        said.stringValue += (found != nil && isOldEngine ? " Tokenmeter\u{2019}s engine is older than this app, so the list may be short and the limits old. Install it again to put that right." : "")
            + (found == nil || failed == nil ? "" : " The last reading failed, so this may be out of date.")
        scroll.isHidden = all.isEmpty
        only.isHidden = all.isEmpty
        rows.layoutSubtreeIfNeeded()
        let whole = rows.fittingSize.height, most = tallest
        // Cut through a row, so it is seen that there are more.
        let middles = rows.arrangedSubviews.map { rows.isFlipped ? $0.frame.midY : whole - $0.frame.midY }
        tall.constant = whole <= most ? whole : middles.last { $0 <= most } ?? most
        if let held = held {
            // In their places first, or it scrolls to where the row was.
            window?.layoutIfNeeded()
            row[held]?.hold()
        }
    }
}

final class FlippedClipView: NSClipView {
    override var isFlipped: Bool { true }
}

/// Brings its row into sight when the keys reach it.
final class RowSwitch: NSSwitch {
    override func becomeFirstResponder() -> Bool {
        guard super.becomeFirstResponder() else { return false }
        if let row = superview { row.scrollToVisible(row.bounds) }
        return true
    }
}

final class ChoiceRow: NSBox {
    private let choose: (Subscription, Bool) -> Void
    private let name = ChoiceRow.words("", small: false), about = ChoiceRow.words("", small: true), why = ChoiceRow.words("", small: true)
    private let flip = RowSwitch(), logo = NSImageView()
    private var one: Subscription?

    var isHeld: Bool { window != nil && window?.firstResponder === flip }
    func hold() { window?.makeFirstResponder(flip) }

    static func words(_ text: String, small: Bool) -> NSTextField {
        let field = NSTextField(wrappingLabelWithString: text)
        field.isSelectable = false
        if small {
            field.font = .systemFont(ofSize: NSFont.smallSystemFontSize)
            field.textColor = .secondaryLabelColor
        }
        return field
    }

    init(width: CGFloat, choose: @escaping (Subscription, Bool) -> Void) {
        self.choose = choose
        super.init(frame: .zero)
        boxType = .custom
        borderWidth = 0
        cornerRadius = 8
        fillColor = NSColor(name: nil) {
            NSColor(white: $0.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua ? 1 : 0, alpha: 0.06)
        }
        contentViewMargins = .zero
        translatesAutoresizingMaskIntoConstraints = false
        flip.controlSize = .small
        flip.target = self
        flip.action = #selector(flipped)
        let text = NSStackView(views: [name, about, why])
        text.orientation = .vertical
        text.alignment = .leading
        text.spacing = 2
        logo.setAccessibilityElement(false)
        for view in [logo, text, flip] as [NSView] {
            view.translatesAutoresizingMaskIntoConstraints = false
            contentView!.addSubview(view)
        }
        let room = contentView!
        NSLayoutConstraint.activate([
            widthAnchor.constraint(equalToConstant: width),
            logo.leadingAnchor.constraint(equalTo: room.leadingAnchor, constant: 10),
            logo.topAnchor.constraint(equalTo: room.topAnchor, constant: 10),
            logo.widthAnchor.constraint(equalToConstant: 26),
            logo.heightAnchor.constraint(equalToConstant: 26),
            text.leadingAnchor.constraint(equalTo: logo.trailingAnchor, constant: 9),
            text.topAnchor.constraint(equalTo: room.topAnchor, constant: 7),
            text.bottomAnchor.constraint(equalTo: room.bottomAnchor, constant: -7),
            text.widthAnchor.constraint(equalToConstant: width - 102),
            flip.trailingAnchor.constraint(equalTo: room.trailingAnchor, constant: -11),
            flip.centerYAnchor.constraint(equalTo: room.centerYAnchor)])
    }

    required init?(coder: NSCoder) { fatalError("not used") }

    func show(_ one: Subscription, _ choices: Choices) {
        if self.one?.logo != one.logo { logo.image = BeadStyle.disc(for: one, size: 26) }
        self.one = one
        let on = choices.shows(one.id, leftOut: one.leftOut)
        let title = NSMutableAttributedString(string: one.name, attributes: [
            .font: NSFont.systemFont(ofSize: NSFont.systemFontSize, weight: .semibold), .foregroundColor: NSColor.labelColor])
        if !one.plan.isEmpty {
            title.append(NSAttributedString(string: " " + one.plan, attributes: [
                .font: NSFont.systemFont(ofSize: NSFont.systemFontSize), .foregroundColor: NSColor.secondaryLabelColor]))
        }
        name.attributedStringValue = title
        let hasLevel = !(one.limits.isEmpty && one.credit.isEmpty && one.waiting.isEmpty)
        about.stringValue = [one.about, hasLevel ? "" : one.isPriced ? "\(money(one.total)) in the last 7 days" : "no price"]
            .filter { !$0.isEmpty }.joined(separator: " \u{00b7} ")
        let isUnasked = one.kind == "credit" && choices.saved[one.id] == false
        // Said on or off, so that no switch moves as it is pressed.
        why.stringValue = isUnasked ? "Not asked for while this is off."
            : one.kind == "credit" && one.leftOut.isEmpty ? "Your Hermes Agent app is asked for it." : one.leftOut
        why.isHidden = why.stringValue.isEmpty
        flip.state = on ? .on : .off
        flip.setAccessibilityLabel([one.name, one.plan, about.stringValue].filter { !$0.isEmpty }.joined(separator: " "))
        flip.setAccessibilityHelp(why.stringValue)
    }

    @objc private func flipped() {
        if let one = one { choose(one, flip.state == .on) }
    }
}

// The app has no menu bar of its own to carry Close, so the window answers
// Escape and Command-W itself.
final class PreferencesPanel: NSWindow {
    override func cancelOperation(_ sender: Any?) { close() }

    // An amount still being typed is saved, as every other setting is at once.
    override func close() {
        makeFirstResponder(nil)
        super.close()
    }

    override func performKeyEquivalent(with event: NSEvent) -> Bool {
        if event.modifierFlags.intersection(.deviceIndependentFlagsMask) == .command,
           event.charactersIgnoringModifiers == "w" {
            close()
            return true
        }
        return super.performKeyEquivalent(with: event)
    }
}

final class Controller: NSObject, NSApplicationDelegate {
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    var timer: Timer?
    var snap = Snapshot()
    var busy = false
    var preferences: PreferencesWindow?
    lazy var beads = BeadsView()
    // --open-menu opens the menu by itself once the figures are in, so a
    // script can take its picture (docs/screenshots/menu_shot.swift).
    var menuToOpen = CommandLine.arguments.contains("--open-menu")
    // --open-bead 0 does the same for a card (docs/screenshots/beads_shot.swift).
    var beadToOpen = CommandLine.arguments.firstIndex(of: "--open-bead")
        .flatMap { Int(CommandLine.arguments.dropFirst($0 + 1).first ?? "") }

    // --open-preferences does the same for that window, behind every other and
    // without coming to the front.
    var preferencesToOpen = CommandLine.arguments.contains("--open-preferences")

    /// What the engine last found; nil before it has answered. A failed read
    /// leaves it be, or the list would say that nothing was found.
    var found: [Subscription]?
    /// Whether a run that asked for the limits has answered.
    var hasAsked = false

    var choices: Choices { Choices(UserDefaults.standard.object(forKey: Choices.key)) }

    var mode: String {
        get { UserDefaults.standard.string(forKey: "mode") ?? "today" }
        set { UserDefaults.standard.set(newValue, forKey: "mode") }
    }

    // What the breakdown section shows when tools are mixed: model, harness
    // or provider. Model unless changed.
    var breakdown: String {
        get { UserDefaults.standard.string(forKey: "breakdown") ?? "model" }
        set { UserDefaults.standard.set(newValue, forKey: "breakdown") }
    }

    // Total tokens beside each cost, in the title and on every period row.
    // Off unless switched on in Preferences, so both are what they always
    // were. Kept under the key it had as a checkmark item, so a Mac that
    // turned it on then still has it on.
    var showTokens: Bool {
        get { UserDefaults.standard.bool(forKey: "showTokens") }
        set { UserDefaults.standard.set(newValue, forKey: "showTokens") }
    }

    /// The beads at the edge of the screen. Off unless switched on, so an
    /// update puts nothing on anyone's screen.
    var showBeads: Bool {
        get { UserDefaults.standard.bool(forKey: "showBeads") }
        set { UserDefaults.standard.set(newValue, forKey: "showBeads") }
    }

    func applicationDidFinishLaunching(_ note: Notification) {
        item.button?.font = NSFont.monospacedDigitSystemFont(ofSize: 12, weight: .regular)
        item.button?.title = "  ···"
        item.menu = NSMenu()
        beads.hide = { [weak self] in self?.choose($0, false) }
        beads.openList = { [weak self] in self?.openPreferences() }
        refresh()
        timer = Timer.scheduledTimer(withTimeInterval: refreshSeconds, repeats: true) { [weak self] _ in
            self?.refresh()
        }
    }

    func refresh() {
        if busy { return }
        busy = true
        let plan = planPrice, limits = showBeads, credit = choices.saved["host:openrouter"] != false
        let grok = choices.saved["host:xai"] != false
        DispatchQueue.global(qos: .utility).async {
            let s = loadSnapshot(plan: plan, limits: limits, credit: credit, grok: grok)
            DispatchQueue.main.async {
                self.snap = s
                if s.failed == nil {
                    self.found = s.found
                    if limits { self.hasAsked = true }
                    var chosen = self.choices
                    let was = chosen.saved
                    chosen.settle(s.found.map { ($0.id, $0.leftOut) })
                    if chosen.saved != was { UserDefaults.standard.set(chosen.saved, forKey: Choices.key) }
                }
                self.busy = false
                self.render()
                // Changed while this one was running: asked again at once.
                if plan != planPrice || limits != self.showBeads
                    || credit != (self.choices.saved["host:openrouter"] != false)
                    || grok != (self.choices.saved["host:xai"] != false) { self.refresh() }
            }
        }
    }

    // Every window named once. Three places used to spell these out
    // separately and a fourth window would have had to be added to each.
    // The place is what the submenu's title says went: "Where 7 Days Went".
    static let windowNames: [String: (long: String, place: String)] = [
        "today": ("Today", "Today"),
        "week":  ("Last 7 days", "7 Days"),
        "month": ("Last 30 days", "30 Days"),
        "all":   ("All time", "It All"),
    ]

    // In the order the menu lists them.
    static let windowKeys = ["today", "week", "month", "all"]

    func windowName(_ key: String) -> String {
        Controller.windowNames[key]?.long ?? "All time"
    }

    func windowPlace(_ key: String) -> String {
        Controller.windowNames[key]?.place ?? "It All"
    }

    func window(_ key: String) -> Window {
        switch key {
        case "week": return snap.week
        case "month": return snap.month
        case "all": return snap.all
        default: return snap.today
        }
    }

    func current() -> Window { window(mode) }

    func render() {
        showTitle()
        buildMenu()
        preferences?.refresh(snap)
        // After a failed read the last figures stay, as they are dated.
        let chosen = choices
        beads.show(showBeads ? (found ?? []).filter { chosen.shows($0.id, leftOut: $0.leftOut) } : [])
        if preferencesToOpen {
            preferencesToOpen = false
            preferences = PreferencesWindow(controller: self)
            preferences?.refresh(snap)
            preferences?.window?.orderBack(nil)
        }
        if let bead = beadToOpen, found?.isEmpty == false {
            beadToOpen = nil
            beads.open(bead)
        }
        if menuToOpen {
            menuToOpen = false
            // A moment for the status item to draw its figure first, so the
            // menu hangs from where it will be.
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { self.item.button?.performClick(nil) }
        }
    }

    func showTitle() {
        if let err = snap.failed {
            // A plain hyphen: the project writes no en or em dash anywhere.
            // What went wrong is in the tooltip and the menu.
            item.button?.title = "  -"
            item.button?.toolTip = err
        } else {
            // Just the amount, and its tokens only when switched on. Which
            // window it is was the user's own choice from this menu, so
            // prefixing it says something already known and costs width in a
            // crowded menu bar. The tooltip still says.
            let w = current()
            item.button?.title = showTokens ? "  \(money(w.total)) · \(toks(w.tokens))"
                                            : "  \(money(w.total))"
            item.button?.toolTip = "\(windowName(mode)), at API rates"
        }
    }

    @discardableResult
    func add(_ menu: NSMenu, _ title: String, _ action: Selector? = nil,
             key: String = "", enabled: Bool? = nil, state: Bool = false) -> NSMenuItem {
        let mi = NSMenuItem(title: title, action: action, keyEquivalent: key)
        mi.target = self
        mi.isEnabled = enabled ?? (action != nil)
        if state { mi.state = .on }
        menu.addItem(mi)
        return mi
    }

    // Short on purpose, the same pattern as Bytemeter's: the four periods,
    // one line about caching, a warning only when a note needs attention,
    // where the ticked period went one level down, then the commands.
    // Everything else is on the dashboard. The menu this replaced was taller
    // than a 13-inch screen.
    func buildMenu() {
        let menu = NSMenu()
        menu.autoenablesItems = false

        if let err = snap.failed {
            add(menu, "Could not read usage: \(err)")
            menu.addItem(.separator())
            add(menu, "Refresh", #selector(doRefresh))
            add(menu, "Quit", #selector(doQuit), key: "q")
            item.menu = menu
            return
        }

        menu.addItem(MenuRows.header("At API rates"))
        let keys = Controller.windowKeys
        let tokens = keys.map { toks(window($0).tokens) }
        let edges = MenuRows.periodEdges(labels: keys.map(windowName), costs: keys.map { money(window($0).total) },
                                         tokens: showTokens ? tokens : nil)
        for (key, count) in zip(keys, tokens) {
            let w = window(key)
            let calls = "\(w.calls) API call" + (w.calls == 1 ? "" : "s")
            menu.addItem(MenuRows.period(
                windowName(key), cost: money(w.total), tokens: showTokens ? count : nil, edges: edges,
                chosen: mode == key,
                toolTip: key == "all" && !snap.covered.isEmpty
                    ? "\(calls), covering \(snap.covered). Show this one in the menu bar."
                    : "\(calls). Show this one in the menu bar.",
                action: #selector(setMode(_:)), target: self, representedObject: key))
        }

        var middle: [NSMenuItem] = []
        if snap.withoutCache > 0 && snap.all.total > 0 {
            // Saved is derived from the two rounded figures rather than
            // rounded on its own, so it is the difference of the totals as
            // the report and the dashboard print them. Rounding each
            // separately left the column a penny out in some currencies; the
            // figures behind them were always exact. When caching cost more
            // than it saved, that is named as a cost; a saving below zero
            // read "-99.7% cheaper, 0.5x".
            let dearer = cachingDearer(snap.withoutCache, snap.all.total)
            let shownSaved = dearer ? shownDifference(snap.all.total, snap.withoutCache)
                                    : shownDifference(snap.withoutCache, snap.all.total)
            middle.append(MenuRows.text(dearer
                ? "Caching cost \(money(shownSaved)) extra all time, " + String(format: "%.1f%% dearer", -snap.savedPct)
                : "Caching saved \(money(shownSaved)) all time, " + String(format: "%.1fx", snap.multiple)))
        }
        if let p = snap.plan {
            middle.append(MenuRows.text("This month \(money(p.used)) on a \(money(p.paid)) plan, "
                                        + String(format: "%.1fx", p.multiple)))
        }
        // A warning row only when a note needs attention, with every note
        // under it; the dashboard's footer carries them all as well. Every
        // note in the menu itself pushed the commands off a 900 point screen
        // on a day with nothing wrong.
        let attention = snap.notes.filter { $0.attention }.count
        if attention > 0 {
            let row = NSMenuItem(title: "", action: nil, keyEquivalent: "")
            row.attributedTitle = MenuRows.warningTitle(attention == 1 ? "1 Note Needs Attention"
                                                                       : "\(attention) Notes Need Attention")
            let notes = NSMenu()
            notes.autoenablesItems = false
            for note in snap.notes {
                let text = note.text.prefix(1).uppercased() + note.text.dropFirst()
                notes.addItem(MenuRows.text((note.attention ? "\u{26A0}\u{FE0E} " : "") + text,
                                            inset: MenuRows.plainInset, column: MenuRows.noteColumn,
                                            colour: note.attention ? .labelColor : .secondaryLabelColor))
            }
            row.submenu = notes
            middle.append(row)
        }
        if !middle.isEmpty {
            menu.addItem(.separator())
            middle.forEach(menu.addItem)
        }

        menu.addItem(.separator())
        let whereItem = NSMenuItem(title: "Where \(windowPlace(mode)) Went", action: nil, keyEquivalent: "")
        whereItem.submenu = whereMenu()
        menu.addItem(whereItem)
        add(menu, "Open Dashboard", #selector(openDashboard), key: "d")
        add(menu, "Refresh Now", #selector(doRefresh), key: "r")
        add(menu, "Preferences\u{2026}", #selector(openPreferences), key: ",")
        menu.addItem(.separator())
        add(menu, "Quit Tokenmeter", #selector(doQuit), key: "q")

        item.menu = menu
    }

    // Where the ticked period went: its cost in parts, in the dashboard's
    // colours, then the breakdown, which the engine sends for all time only.
    func whereMenu() -> NSMenu {
        let w = current()
        var parts: [(String, Double, NSColor)] = [("Cache writes", w.cacheWrite, MenuRows.cacheWriteColour),
                                                  ("Cache reads", w.cacheRead, MenuRows.cacheReadColour),
                                                  ("Output", w.output, MenuRows.outputColour),
                                                  ("Input, uncached", w.input, MenuRows.inputColour)]
        if w.webSearch > 0 { parts.append(("Web searches", w.webSearch, MenuRows.webSearchColour)) }
        let shares = parts.map { w.total > 0 ? $0.1 / w.total : 0 }

        func callsText(_ n: Int) -> String { "\(n) call" + (n == 1 ? "" : "s") }
        func short(_ name: String) -> String { name.replacingOccurrences(of: "claude-", with: "") }

        // By model is the breakdown that matters most and always the default.
        // Only when harnesses or providers are mixed can it be switched to
        // show those instead, from Break Down By below it.
        let choice = snap.multi ? breakdown : "model"
        var heading = "By model, all time"
        var rows: [(label: String, total: Double, calls: Int, indent: Bool, tip: String?)] = []
        if choice == "harness" && snap.harnesses.count > 1 {
            heading = "By harness, all time"
            rows = snap.harnesses.map { h in
                ((h.status == "verified" ? "\u{2713}" : "\u{25CB}") + " " + h.label, h.total, h.calls, false,
                 h.status == "verified" ? "Verified: checked against real logs"
                 : h.status == "yours" ? "Imported by you"
                 : "Unverified: built from the published log format")
            }
        } else if choice == "provider" && snap.providers.count > 1 {
            heading = "By provider, all time"
            for p in snap.providers {
                rows.append((p.label, p.total, p.calls, false,
                             p.measured ? "Rates checked against real usage" : "Published rates"))
                rows += p.models.prefix(4).map { (short($0.0), $0.1, $0.2, true, nil) }
            }
        } else {
            rows = snap.models.prefix(6).map { (short($0.0), $0.1, $0.2, false, nil) }
        }

        var columns = MenuRows.Columns()
        for (part, share) in zip(parts, shares) {
            columns.fit(part.0, dot: true, indent: false, amount: money(part.1),
                        detail: String(format: "%.1f%%", share * 100))
        }
        for row in rows {
            columns.fit(row.label, dot: false, indent: row.indent, amount: money(row.total), detail: callsText(row.calls))
        }

        let sub = NSMenu()
        sub.autoenablesItems = false
        sub.addItem(MenuRows.header("\(windowName(mode)), \(money(w.total))", inset: MenuRows.plainInset,
                                    width: columns.width))
        sub.addItem(MenuRows.split(zip(parts, shares).map { ($0.1, $0.0.2) }, width: columns.width))
        for (part, share) in zip(parts, shares) {
            sub.addItem(MenuRows.part(part.0, dot: part.2, amount: money(part.1),
                                      detail: String(format: "%.1f%%", share * 100), columns: columns))
        }
        if !rows.isEmpty {
            sub.addItem(.separator())
            sub.addItem(MenuRows.header(heading, inset: MenuRows.plainInset, width: columns.width))
            for row in rows {
                sub.addItem(MenuRows.part(row.label, dot: nil, indent: row.indent, amount: money(row.total),
                                          detail: callsText(row.calls), columns: columns, toolTip: row.tip))
            }
        }
        if snap.multi {
            let names = [("model", "Model"), ("harness", "Harness"), ("provider", "Provider")]
            let offered = names.filter { key, _ in
                key == "model" || (key == "harness" && snap.harnesses.count > 1)
                    || (key == "provider" && snap.providers.count > 1)
            }
            let byItem = NSMenuItem(title: "Break Down By", action: nil, keyEquivalent: "")
            let by = NSMenu()
            by.autoenablesItems = false
            for (key, label) in offered {
                add(by, label, #selector(setBreakdown(_:)), enabled: true,
                    state: key == choice).representedObject = key
            }
            byItem.submenu = by
            sub.addItem(.separator())
            sub.addItem(byItem)
        }
        return sub
    }

    @objc func setMode(_ sender: NSMenuItem) {
        if let key = sender.representedObject as? String { mode = key }
        render()
    }

    @objc func setBreakdown(_ sender: NSMenuItem) {
        if let key = sender.representedObject as? String { breakdown = key }
        render()
    }

    // From the Preferences window, which reads the codes from the engine.
    func chooseCurrency(_ code: String) {
        displayCurrency = code
        UserDefaults.standard.set(code, forKey: "currency")
        render()
    }

    // From the Preferences window: the amount with its currency, or "".
    func choosePlan(_ price: String) {
        planPrice = price
        UserDefaults.standard.set(price, forKey: "plan")
        snap.plan = nil
        render()
        refresh()
    }

    // From the Preferences window.
    func chooseBeads(_ on: Bool) {
        showBeads = on
        render()
        if on { refresh() }
    }

    // From the Preferences window, or the menu of a logo.
    func choose(_ one: Subscription, _ on: Bool) {
        var chosen = choices
        chosen.choose(one.id, on, leftOut: one.leftOut)
        UserDefaults.standard.set(chosen.saved, forKey: Choices.key)
        render()
        if one.kind == "credit" || one.id == "host:xai" { refresh() }
    }

    @objc func openPreferences() {
        if preferences == nil { preferences = PreferencesWindow(controller: self) }
        preferences?.show(snap)
    }

    @objc func doRefresh() { refresh() }

    @objc func openDashboard() {
        let out = ("~/Downloads/Tokenmeter.html" as NSString).expandingTildeInPath
        let task = Process()
        task.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        task.arguments = [engine, "--html", out]
        try? task.run()
    }

    @objc func doQuit() { NSApp.terminate(nil) }
}

let app = NSApplication.shared
let controller = Controller()
app.delegate = controller
app.setActivationPolicy(.accessory)
app.run()
