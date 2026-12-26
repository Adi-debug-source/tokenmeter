"""The dashboard (--html): one self-contained page that fetches nothing when
opened and writes every name it is given as text.
"""

import json
import os
import re
import shutil
import unittest.mock

from helpers import Base, lay_out_three_harnesses, payload_of, record, slurp, tm


class TestDashboard(Base):
    """The dashboard has to be one self-contained file that works offline."""

    def render(self):
        self.write("a.jsonl", record("msg_1", out=900, read=50000, w1=2000))
        out = os.path.join(self.tmp, "d.html")
        overall, groups, meta, unknown = tm.collect(tm.transcripts(), ledger=False)
        tm.render_html(overall, groups, meta, unknown, "all time", out, covered="a window")
        return slurp(out, encoding="utf-8")

    def test_the_page_is_its_owners_alone(self):
        """The dashboard names projects, sessions, models and spend, as the ledger does, but was
        written with the umask, 0644 on a Mac, while the ledger and every cache are 0600: any
        account could read a page saved outside a private folder."""
        import stat
        self.addCleanup(os.umask, os.umask(0o022))
        out = os.path.join(self.tmp, "d.html")
        with open(out, "w") as f:
            f.write("an older page")
        os.chmod(out, 0o644)
        self.render()
        self.assertEqual(stat.S_IMODE(os.stat(out).st_mode), 0o600)

    def test_fetches_nothing_when_opened(self):
        """A file on disk must not depend on a network that may not be there."""
        page = self.render()
        self.assertNotIn("fonts.googleapis", page)
        self.assertNotIn("cdn.", page)
        self.assertNotIn("<script src", page)
        self.assertNotIn("<link rel=\"stylesheet\"", page)

    def test_a_providers_name_cannot_write_markup(self):
        """Provider names come from import files, OpenCode and Codex logs."""
        hostile = ['</script><img src=x>', '"><img src=x onerror=alert(1)>']
        p = os.path.join(self.tmp, "events.jsonl")
        with open(p, "w") as f:
            for i, provider in enumerate(hostile + ["openai"]):
                f.write(json.dumps({"id": f"e{i}", "timestamp": "2026-09-20T10:00:00Z",
                                    "provider": provider, "model": "gpt-5",
                                    "input": 1000, "output": 500}) + "\n")
        tm._IMPORTS[:] = [p]
        tm._ONLY[:] = ["import"]
        out = os.path.join(self.tmp, "d.html")
        overall, groups, meta, unknown = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(set(groups["provider"]), set(hostile) | {"openai"})
        tm.render_html(overall, groups, meta, unknown, "all time", out)
        page = slurp(out, encoding="utf-8")
        for raw in ("</script><img", 'data-series=""><img', "<img"):
            self.assertFalse(raw in page, raw)
        self.assertEqual(page.count("</script>"), 1)        # the dashboard's own
        self.assertIn('data-series="&quot;&gt;&lt;img src=x onerror=alert(1)&gt;"', page)
        series = payload_of(page)["views"]["all"]["series"]
        self.assertEqual({s["name"] for s in series}, set(hostile) | {"openai"})
        self.assertEqual({s["label"] for s in series} - {"OpenAI"}, set(hostile))

    def test_the_script_escapes_what_it_writes_as_markup(self):
        """The chart's tooltip put each series' label into innerHTML as it was."""
        js = tm.dashboard_asset("dashboard.js")
        self.assertIn("const esc = ", js)
        tip = js[js.index("const tip = host.querySelector('.tip');"):js.index("tip.classList.add('on')")]
        for raw in ("'<i>' + d.full", "+ s.label", "d.tokShort + ' tokens</i>"):
            self.assertNotIn(raw, tip)
        for escaped in ("esc(d.full)", "esc(s.label + ", "' · ' + d.tokShort + ' tokens')"):
            self.assertIn(escaped, tip)
        self.assertIn("pageId = esc(ACTIVE)", js)
        self.assertIn("esc(d.short)", js)


class TestDashboardTokens(Base):
    """The dashboard gave each kind of token but never their total, nor how much of it the
    transcripts on disk still hold."""

    def setUp(self):
        super().setUp()
        self.write("sess-a.jsonl", record("a1", ts="2026-09-01T12:00:00.000Z",
                                          inp=100, out=1000, read=4000, think=200))
        self.gone = self.write("sess-b.jsonl",
                               record("b1", ts="2026-09-02T12:00:00.000Z", out=2000, read=8000, w1=900),
                               record("b2", ts="2026-09-03T12:00:00.000Z", out=500, read=1500))

    def page(self, ledger=True):
        out = os.path.join(self.tmp, "d.html")
        overall, groups, meta, unknown = tm.collect(tm.transcripts(), ledger=ledger)
        tm.render_html(overall, groups, meta, unknown, "all time", out)
        return slurp(out, encoding="utf-8")

    def test_the_tokens_chart_counts_the_same_total_ledger_only_days_included(self):
        """The Spend over time chart's Tokens view counts each day by token_totals() too, and a day
        whose transcript is gone is still a day of the chart, so its days add up to the tile."""
        self.page()
        os.remove(self.gone)
        days = payload_of(self.page())["views"]["all"]["days"]
        self.assertEqual([d["tokens"] for d in days], [5100, 10900, 2000])
        self.assertEqual(sum(d["tokens"] for d in days), 18000)
        days = payload_of(self.page(ledger=False))["views"]["all"]["days"]
        self.assertEqual([d["tokens"] for d in days], [5100])

    def test_the_charts_running_total_is_written_as_toks_writes_it(self):
        """In the Tokens view the tooltip's running total read "0M tokens" under half a million and
        dropped its decimals beside the day's own count, which the engine writes with toks()."""
        js = tm.dashboard_asset("dashboard.js")
        tip = js[js.index("function onMove("):js.index("tip.classList.add('on')")]
        self.assertIn("toks(cum[i]) + ' tokens'", tip)
        self.assertNotIn("Math.round(cum[i] / 1e6)", tip)
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        import subprocess
        counts = [0, 7, 999, 1000, 1049, 1050, 1250, 1350, 99_949, 99_950, 999_949, 999_950,
                  999_999, 1_000_000, 1_125_000, 1_135_000, 1_124_999, 1_015_000,
                  999_994_999, 999_995_000, 1_000_000_000, 1_125_000_000, 2_345_678_901]
        fn = js[js.index("function toks("):js.index("\n}\n", js.index("function toks(")) + 3]
        script = os.path.join(self.tmp, "toks.js")
        with open(script, "w", encoding="utf-8") as f:
            f.write(fn + "console.log(JSON.stringify(%s.map(toks)));\n" % json.dumps(counts))
        got = subprocess.run([node, script], capture_output=True, text=True, timeout=60)
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertEqual(json.loads(got.stdout), [tm.toks(n) for n in counts])

    def test_each_harness_page_gives_its_own_total(self):
        paths = lay_out_three_harnesses(self)
        whole, parts = tm.collect_views(paths, ledger=False)
        out = os.path.join(self.tmp, "d.html")
        tm.render_html(*whole.result(), "all time", out, views=tm.harness_pages(parts, paths))
        page = slurp(out, encoding="utf-8")
        views = re.findall(r'<div class="view" data-view="([^"]+)".*?<b>([^<]+)</b>'
                           r'<span>Total tokens</span><small>([^<]+) fresh</small>', page, re.S)
        want = {"all": whole.overall}
        want.update({name: part.overall for name, part in parts.items()})
        self.assertEqual(len(views), len(want))
        for name, total, fresh in views:
            with self.subTest(view=name):
                counted = tm.token_totals(want[name]["tokens"])
                self.assertEqual((total, fresh), (tm.toks(counted["total"]), tm.toks(counted["fresh"])))


if __name__ == "__main__":
    unittest.main(verbosity=2)
