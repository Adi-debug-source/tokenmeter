"""Money: how an amount is written on every face, and what caching was worth.

The menu bar and the dashboard keep their own copies of money(), in Swift
and JavaScript; the tests here that read their source hold all three to the
one rule.
"""

import datetime as dt
import os
import re
import unittest

from helpers import FIXTURES, Base, record, slurp, terminal, tm


class TestMoney(Base):
    def test_every_bracket(self):
        """Zero read as $0.0000, 48 pence as $0.4800, a sub-penny call as free, and a saving below zero as $-0.10."""
        for amount, text in ((0, "$0.00"), (0.48, "$0.48"), (508.17, "$508.17"), (1000, "$1,000.00"),
                             (2533.428, "$2,533.43"), (0.0029, "$0.0029"), (0.0000004, "<$0.0001"),
                             (-0.1, "-$0.10"), (-2533.428, "-$2,533.43"), (-0.0029, "-$0.0029"),
                             (-0.0000004, "-<$0.0001")):
            self.assertEqual(tm.money(amount), text)
        self.assertEqual(tm.unit_money(0.47612), "$0.4761")
        tm.DISPLAY.update(code="GBP", symbol="£", rate=0.5)
        self.assertEqual((tm.money(100), tm.money(-100)), ("£50.00", "-£50.00"))


class TestMoneyOnEveryFace(Base):
    """The menu bar and the dashboard each carry their own copy of money(), in Swift and
    JavaScript."""

    def swift(self):
        return slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"),
                     encoding="utf-8")

    def test_separators_do_not_follow_the_macs_language(self):
        """The menu bar's NumberFormatter and the dashboard's toLocaleString(undefined) took the
        system's locale, so on a Mac set to German they printed 1.234,50 beside a sub-penny 0.0042
        and a terminal printing 1,234.50."""
        swift = self.swift()
        formatter = swift[swift.index("let groupedTwoDP"):swift.index("}()", swift.index("let groupedTwoDP"))]
        for line in ('f.locale = Locale(identifier: "en_US_POSIX")', 'f.groupingSeparator = ","',
                     'f.decimalSeparator = "."', "f.usesGroupingSeparator = true"):
            self.assertIn(line, formatter)
        calls = re.findall(r"toLocaleString\(([^)]*)\)", tm.dashboard_asset("dashboard.js"))
        self.assertTrue(calls)
        for args in calls:
            self.assertTrue(args.startswith("'en-US'"), args)

    def test_every_copy_puts_the_minus_first(self):
        """$-0.10 was printed by all three copies; changing one alone would
        make the same saving read two ways."""
        swift = self.swift()
        money_swift = swift[swift.index("func money("):swift.index("func shownDifference")]
        js = tm.dashboard_asset("dashboard.js")
        fmt_js = js[js.index("function fmt("):js.index("let CUR")]
        for body in (money_swift, fmt_js):
            signed = body[re.search(r"(let|const) sign", body).start():body.index("\n}")]
            returns = re.findall(r"return (.*)", signed)
            self.assertEqual(len(returns), 3, returns)
            for line in returns:
                self.assertRegex(line, r"^sign \+ (['\"]<['\"] \+ )?s \+ ")


class TestReportWording(Base):
    """The terminal report's words, where they once said something wrong."""

    def report(self, by=""):
        overall, groups, meta, unknown = tm.collect(tm.transcripts(), ledger=False)
        return terminal(overall, groups, meta, unknown, by, "all time")

    def test_the_dollar_bracket_follows_moneys_rule(self):
        """Beside another currency the dollar figure had its own two-decimal
        rule, so a sub-penny total read "£0.0056 ($0.01)"."""
        self.write("a.jsonl", record("msg_1", out=300))      # $0.0075
        tm.DISPLAY.update(code="GBP", symbol="£", rate=0.75)
        head = self.report().splitlines()[3]
        self.assertIn("£0.0056", head)
        self.assertIn("($0.0075)", head)
        self.assertEqual(tm.format_money(2533.428, "$"), "$2,533.43")
        self.assertEqual(tm.format_money(-0.1, "€"), "-€0.10")


class TestWhenCachingCostsMore(Base):
    """One call that writes 20,000 tokens to the 1-hour cache and reads none costs more than the
    same tokens billed fresh."""

    def setUp(self):
        super().setUp()
        self.write("a.jsonl", record("msg_1", inp=5, out=10, w1=20000))
        self.result = tm.collect(tm.transcripts(), ledger=False)

    def test_the_terminal_names_it_a_cost(self):
        out = terminal(*self.result, "", "all time")
        self.assertRegex(out, r"\n    caching cost +\$0\.10   99\.7% dearer\n")
        for wrong in ("saved", "cheaper", "-$", "$-", "came from cache", "per million"):
            self.assertNotIn(wrong, out)

    def test_the_dashboard_names_it_a_cost(self):
        out = os.path.join(self.tmp, "d.html")
        tm.render_html(*self.result, "all time", out)
        page = slurp(out, encoding="utf-8")
        self.assertIn("<h3>Caching cost</h3>", page)
        self.assertIn("99.7% dearer. Writing to the cache cost more than reading from it saved.", page)
        # The positive difference, which the currency switcher recomputes.
        self.assertIn('data-usd-big="0.20027500" data-usd-small="0.10027500"', page)
        self.assertIn("0 of those prompt tokens were cache hits.</small>", page)
        for wrong in ("<h3>Saved</h3>", "less expensive", "cheaper", "per million", ">-$0"):
            self.assertFalse(wrong in page, wrong)

    def test_a_saving_still_reads_as_one(self):
        self.write("b.jsonl", record("msg_2", inp=5, out=10, read=800000))
        overall, *rest = tm.collect(tm.transcripts(), ledger=False)
        out = terminal(overall, *rest, "", "all time")
        self.assertRegex(out, r"\n    saved +\$\d+\.\d\d   \d+\.\d% cheaper, \d+\.\dx\n")
        self.assertIn("of prompt tokens came from cache at $0.5000 per million", out)
        self.assertNotIn("dearer", out)

    def test_nothing_cached_is_neither_a_cost_nor_below_zero(self):
        """The two totals add the same parts in a different order, so with nothing cached they can
        differ in the last bit; that is not a cost, and must not print "-0.0% cheaper"."""
        self.assertFalse(tm.caching_dearer(0.3, 0.1 + 0.2))
        self.assertFalse(tm.caching_dearer(1.0, 1.0 + 1e-16))
        self.assertTrue(tm.caching_dearer(0.100275, 0.200275))
        overall, *rest = tm.collect([], ledger=False)
        overall["tokens"]["input"] = 100
        overall["total"], overall["no_cache"] = 0.1 + 0.2, 0.3
        out = terminal(overall, *rest, "", "all time")
        self.assertIn("0.0% cheaper, 1.0x", out)
        self.assertNotIn("-0.0%", out)
        self.assertNotIn("came from cache", out)


class TestWindowsAndCaching(Base):
    """Each face worked out the rolling windows and what caching was worth for itself: the
    dashboard and summary() each walked the day groups, the terminal, the dashboard and summary()
    each divided out the saving, and the menu bar divided again in Swift, against the rule that
    arithmetic lives in the engine."""

    def setUp(self):
        super().setUp()
        today = dt.date.today()

        def noon(days_ago):
            local = dt.datetime.combine(today - dt.timedelta(days=days_ago), dt.time(12)).astimezone()
            return local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

        self.write("a.jsonl", record("msg_1", ts=noon(0), inp=10, out=1000, read=50000),
                   record("msg_2", ts=noon(3), out=2000, w5=4000),
                   record("msg_3", ts=noon(20), out=500, read=9000),
                   record("msg_4", ts=noon(45), out=100))
        self.result = tm.collect(tm.transcripts(), ledger=False)
        self.page = os.path.join(self.tmp, "d.html")
        tm.render_html(*self.result, "all time", self.page)

    def test_the_windows_count_today_and_reach_back_6_and_29_days(self):
        _, groups, *_ = self.result
        w = tm.rolling_windows(groups, dt.date.today())
        self.assertEqual([w[k]["calls"] for k in ("today", "week", "month")], [1, 2, 3])
        s = tm.summary(ledger=False)
        page = slurp(self.page, encoding="utf-8")
        for k in ("today", "week", "month"):
            self.assertEqual(list(w[k]), list(tm.COMPONENTS) + ["total", "calls", "tokens"])
            self.assertAlmostEqual(sum(w[k][c] for c in tm.COMPONENTS), w[k]["total"], places=12)
            self.assertEqual(s[k], w[k])
            self.assertIn(f'<div class="win-v"><span class="m" data-usd="{w[k]["total"]:.8f}"', page)


class TestReconciledColumn(Base):
    """with + saved must equal without as printed, in every currency."""

    def test_column_adds_up_after_rounding(self):
        """Three exact figures rounded separately left GBP a penny out."""
        for rate in (1.0, 0.739741, 95.0, 153.0, 1.38):
            with self.subTest(rate=rate):
                tm.DISPLAY.update(rate=rate, symbol="$")
                total, no_cache = 512.23107180, 2549.35816400
                shown = tm.shown_difference(no_cache, total)
                a = round(total * rate, 2)
                b = round(no_cache * rate, 2)
                self.assertAlmostEqual(a + round(shown * rate, 2), b, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
