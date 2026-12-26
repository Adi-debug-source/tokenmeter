"""Reports and the command line: windows and periods, filters and labels,
notes, several harnesses side by side, --summary-json for the menu bar,
--json and plain text for scripts and pipes, opening the dashboard, what a
first run and a filter that matches nothing say, the installer's check of
the Python the menu bar runs, the one version every part names, and a run
starting afresh.
"""

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unittest.mock

from helpers import (FIXTURES, GOOD_IMPORT, Base, as_a_new_run, cli,
                     lay_out_three_harnesses, noon, payload_of, record, slurp, terminal,
                     tm, usage)


class TestProjectNames(Base):
    """--project matched its text against Claude Code's folder slug, in which
    every character that is not a letter or digit is "-", so a folder's real
    name with a space or punctuation, its full path and "." found nothing."""

    WHERE = "/Users/sam/code/My App"

    # Each project's folder slug, its message and the working folder its
    # transcript records. Beside the project are a sibling whose name starts
    # with its own, and a scratch folder inside it.
    PROJECTS = (("-Users-sam-code-My-App", "msg_mine", "/Users/sam/code/My App"),
                ("-Users-sam-code-Other", "msg_other", "/Users/sam/code/Other"),
                ("-Users-sam-code-My-App-v2", "msg_v2", "/Users/sam/code/My App-v2"),
                ("-Users-sam-code-My-App-scratch", "msg_scratch", "/Users/sam/code/My App/scratch"))

    def setUp(self):
        super().setUp()
        for slug, mid, cwd in self.PROJECTS:
            folder = os.path.join(self.tmp, "projects", slug)
            os.makedirs(folder)
            line = json.loads(record(mid, out=100))
            line["cwd"] = cwd
            with open(os.path.join(folder, "sess-" + mid + ".jsonl"), "w") as f:
                f.write(json.dumps(line) + "\n")

    def calls(self, *argv):
        return json.loads(cli("--json", *argv))["calls"]

    def test_dot_is_this_folder_and_those_under_it(self):
        """--project . matched any project whose slug contained the current folder's, so from My
        App it also counted My App-v2, a sibling that starts with the same name."""
        for ledger in ([], ["--no-ledger"]):
            with self.subTest(ledger=ledger), \
                    unittest.mock.patch("os.getcwd", return_value=self.WHERE):
                got = json.loads(cli("--json", "--project", ".", "--by", "project", *ledger))
            self.assertEqual(got["calls"], 2)
            self.assertEqual(sorted(g["key"] for g in got["groups"]),
                             ["-Users-sam-code-My-App", "-Users-sam-code-My-App-scratch"])


class TestSummaryJson(Base):
    """--summary-json was answered before any option was applied, from a summary() that always used
    the ledger: a trial import with --no-ledger was written to the ledger for good, and --since 1h
    --project zzz returned the whole history without saying so."""

    def trial(self):
        p = os.path.join(self.tmp, "trial.jsonl")
        with open(p, "w") as f:
            f.write(json.dumps(GOOD_IMPORT) + "\n")
        return p

    def test_no_ledger_leaves_an_absent_ledger_absent(self):
        self.write("a.jsonl", record("msg_1", out=10))
        got = json.loads(cli("--import", self.trial(), "--no-ledger", "--summary-json"))
        self.assertEqual(got["all"]["calls"], 2)
        self.assertFalse(os.path.exists(self.ledger))

    def test_no_ledger_leaves_the_ledger_as_it_was(self):
        """The trial import was still counted by every later run."""
        self.write("a.jsonl", record("msg_1", out=10))
        tm.collect(tm.transcripts(), ledger=True)
        before = slurp(self.ledger, mode="rb")
        cli("--import", self.trial(), "--no-ledger", "--summary-json")
        self.assertEqual(slurp(self.ledger, mode="rb"), before)
        self.assertEqual(json.loads(cli("--summary-json"))["all"]["calls"], 1)

    def test_days_are_the_last_30_calendar_days(self):
        """The menu bar's "Daily spend, last 30 days" sparkline was sent the last 30 days that had
        calls, so after any quiet spell it reached back further than 30 days and drew the days
        either side of a gap as neighbours."""
        today = dt.date.today()

        def noon(days_ago):
            local = dt.datetime.combine(today - dt.timedelta(days=days_ago), dt.time(12)).astimezone()
            return local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

        self.write("a.jsonl", record("msg_1", ts=noon(0), out=1000),
                   record("msg_2", ts=noon(3), out=2000), record("msg_3", ts=noon(45), out=500))
        days = tm.summary(ledger=False)["days"]
        self.assertEqual([d["day"] for d in days],
                         [(today - dt.timedelta(days=n)).isoformat() for n in range(29, -1, -1)])
        self.assertAlmostEqual(days[-1]["total"], 1000 * 25 / 1e6, places=12)
        self.assertAlmostEqual(days[-4]["total"], 2000 * 25 / 1e6, places=12)
        self.assertEqual(days[-2]["total"], 0.0)                 # a day with no calls
        self.assertEqual(sum(1 for d in days if d["total"]), 2)  # 45 days ago is not in it


class TestPeriods(Base):
    def test_last_month_is_the_whole_previous_month(self):
        since, until = tm.period_range("lastmonth")
        self.assertEqual(since.day, 1)
        self.assertEqual(until.day, 1)
        self.assertLess(since, until)
        # the gap must be a real month length, not a fixed 30
        self.assertIn((until.date() - since.date()).days, (28, 29, 30, 31))


class TestWeeksAndMonths(Base):
    """--by offered days but not weeks or months, so a month's figure meant adding up a column of
    days by hand."""

    def rows(self, by):
        got = json.loads(cli("--json", "--by", by, "--no-ledger"))
        return got, [(r["key"], r["calls"]) for r in got["groups"]]

    def table(self, by):
        text = cli("--by", by, "--no-ledger")
        return [line.split()[0] for line in
                text.split(f"by {by}\n", 1)[1].split("\n\n", 1)[0].splitlines()]

    def test_the_new_year_is_one_week_and_two_months(self):
        self.write("a.jsonl", record("y1", ts=noon("2026-12-31").isoformat(), out=1000),
                   record("y2", ts=noon("2027-01-01").isoformat(), out=2000))
        self.write("b.jsonl", record("y3", ts=noon("2027-01-04").isoformat(), out=500))
        got, rows = self.rows("week")
        self.assertEqual(rows, [("2026-W53", 2), ("2027-W01", 1)])
        self.assertEqual([r["label"] for r in got["groups"]], ["2026-W53", "2027-W01"])
        self.assertAlmostEqual(sum(r["total_usd"] for r in got["groups"]), got["total_usd"],
                               places=9)
        self.assertEqual(self.table("week"), ["2026-W53", "2027-W01"])
        self.assertEqual(self.rows("month")[1], [("2026-12", 1), ("2027-01", 2)])


class TestParseSince(Base):

    def test_a_timestamp_keeps_its_offset_and_its_z(self):
        """The text was lowercased before parsing, so '2026-10-01T10:00Z' was
        refused, and any offset was then replaced by UTC."""
        utc = dt.timezone.utc
        for flag in ("--since", "--until"):
            with self.subTest(flag=flag):
                self.assertEqual(tm.parse_since("2026-10-01T10:00Z", flag),
                                 dt.datetime(2026, 10, 1, 10, 0, tzinfo=utc))
                self.assertEqual(tm.parse_since("2026-10-01T11:00+02:00", flag),
                                 dt.datetime(2026, 10, 1, 9, 0, tzinfo=utc))
        self.assertEqual(tm.parse_since("2026-10-01 10:00:00+0100"),
                         dt.datetime(2026, 10, 1, 9, 0, tzinfo=utc))
        for s in ("7D", "24H", "2W"):
            self.assertIsNotNone(tm.parse_since(s))

    @unittest.skipUnless(hasattr(time, "tzset"), "needs time.tzset to change the zone")
    def test_a_date_is_local_midnight_and_a_bare_time_is_local(self):
        """A date was taken as midnight UTC, away from the local day boundaries --period and the
        day buckets use: in London in summer, --since 2026-10-01 began an hour into the day."""
        old = os.environ.get("TZ")
        os.environ["TZ"] = "Europe/London"
        time.tzset()
        try:
            utc = dt.timezone.utc
            day = tm.parse_since("2026-10-01")
            self.assertEqual(day, tm.local_midnight(dt.date(2026, 10, 1)))
            self.assertEqual(day, dt.datetime(2026, 9, 30, 23, 0, tzinfo=utc))
            self.assertEqual(tm.parse_since("2026-10-01T10:00", "--until"),
                             dt.datetime(2026, 10, 1, 9, 0, tzinfo=utc))
        finally:
            if old is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = old
            time.tzset()


class TestNamesAndNotes(Base):
    def test_project_names_drop_the_home_directory(self):
        home = os.path.expanduser("~")
        slug = re.sub(r"[^A-Za-z0-9]", "-", home)
        self.assertEqual(tm.project_name(slug + "-code-app"), "code-app")
        self.assertEqual(tm.project_name(os.path.join(home, "code", "app")), "code/app")
        self.assertEqual(tm.project_name("-srv-shared-app"), "-srv-shared-app")
        # The home directory itself came back whole, username and all.
        self.assertEqual(tm.project_name(home), "~")
        self.assertEqual(tm.project_name(slug), "~")

    def test_a_stale_table_is_flagged(self):
        real = tm._anthropic.VERIFIED_ON
        tm._anthropic.VERIFIED_ON = "2020-01-01"
        try:
            self.write("a.jsonl", record("msg_1", out=100))
            overall, groups, _, unknown = tm.collect(tm.transcripts(), ledger=False)
            warns = [t for level, t in tm.report_notes(groups, unknown) if level == "warn"]
        finally:
            tm._anthropic.VERIFIED_ON = real
        self.assertTrue(any("days ago" in t and "--check-prices" in t for t in warns))


class TestSeveralHarnesses(Base):
    """Harnesses mixed: every figure still comes from the one engine."""

    def setUp(self):
        super().setUp()
        self.paths = lay_out_three_harnesses(self)
        self.whole, self.parts = tm.collect_views(self.paths, ledger=False)
        self.overall, self.groups, self.meta, self.unknown = self.whole.result()

    def test_each_harness_page_is_exactly_its_share(self):
        """A harness's page is built from its own part of the same pass, so it
        must match the whole run's figure for that harness to the last bit."""
        self.assertEqual(set(self.parts), {"claude-code", "codex", "gemini-cli"})
        for source, part in self.parts.items():
            self.assertEqual(part.overall["total"], self.groups["source"][source]["total"])
            self.assertEqual(part.overall["calls"], self.groups["source"][source]["calls"])
        self.assertAlmostEqual(sum(p.overall["total"] for p in self.parts.values()),
                               self.overall["total"], places=12)

    def test_split_bars_add_up_to_each_day(self):
        out = os.path.join(self.tmp, "d.html")
        tm.render_html(self.overall, self.groups, self.meta, self.unknown, "all time", out,
                       views=tm.harness_pages(self.parts, self.paths))
        page = slurp(out, encoding="utf-8")
        data = payload_of(page)
        self.assertEqual(set(data["views"]), {"all", "claude-code", "codex", "gemini-cli"})
        allv = data["views"]["all"]
        self.assertEqual([s["name"] for s in allv["series"]], ["claude-code", "codex", "gemini-cli"])
        for d in allv["days"]:
            self.assertAlmostEqual(sum(d["by"].values()), d["total"], places=9)
            self.assertEqual(sum(d["byCalls"].values()), d["calls"])
        # Every harness page draws over the whole run's days.
        for key in ("claude-code", "codex", "gemini-cli"):
            self.assertEqual([d["full"] for d in data["views"][key]["days"]],
                             [d["full"] for d in allv["days"]])
        for mark in ('class="hsel"', "How far to trust this", "By harness", 'class="grp"'):
            self.assertIn(mark, page)
        self.assertNotIn("..</p>", page)


class TestVersion(Base):
    def test_the_engine_the_app_and_the_changelog_name_one_version(self):
        """A version is stated in three places, each set by hand at a release: __version__ in the
        engine, the menu bar app's Info.plist and the CHANGELOG's newest version heading."""
        import plistlib
        root = os.path.join(os.path.dirname(FIXTURES), "..")
        self.assertRegex(tm.__version__, r"^\d+\.\d+\.\d+$")
        with open(os.path.join(root, "costbar", "Info.plist"), "rb") as fh:
            app = plistlib.load(fh)
        self.assertEqual(app["CFBundleShortVersionString"], tm.__version__)
        self.assertRegex(app["CFBundleVersion"], r"^\d+$")
        changelog = slurp(os.path.join(root, "CHANGELOG.md"), encoding="utf-8")
        newest = re.search(r"^## (\d+\.\d+\.\d+),", changelog, re.M)
        self.assertIsNotNone(newest)
        self.assertEqual(newest.group(1), tm.__version__)


class TestLoginItem(Base):
    """The menu bar app's LaunchAgent, which install-login-item.sh writes with
    __HOME__ filled in. Neither script is run by the tests."""

    def root(self):
        return os.path.join(os.path.dirname(FIXTURES), "..")

    def test_errors_go_to_the_users_own_logs_folder(self):
        """StandardErrorPath was /tmp/tokenmeter.err. /tmp is shared by every account on the Mac
        and anyone can leave a file or a symlink there, and launchd opens that path as this user
        without looking."""
        import plistlib
        with open(os.path.join(self.root(), "costbar",
                               "io.github.adi-debug-source.tokenmeter.plist"), "rb") as fh:
            agent = plistlib.load(fh)
        path = agent["StandardErrorPath"]
        self.assertTrue(path.startswith("__HOME__/Library/Logs/"), path)
        self.assertNotIn("/tmp/", path)
        folder = os.path.dirname(path).replace("__HOME__", "$HOME")
        script = slurp(os.path.join(self.root(), "costbar", "install-login-item.sh"),
                       encoding="utf-8")
        self.assertRegex(script, r'(?m)^mkdir -p .*"%s"' % re.escape(folder))
        self.assertLess(script.index("mkdir -p"), script.index("launchctl bootstrap"))


class TestOpeningTheDashboard(Base):
    """--html ran macOS's open on every platform, so a machine without it wrote the page and then
    ended in a FileNotFoundError traceback, and nothing could write the page without showing it.
    open_file() uses open on macOS and xdg-open elsewhere, says nothing more when there is neither,
    and --no-open opens nothing."""

    def setUp(self):
        super().setUp()
        self.write("a.jsonl", record("msg_1", out=1000))
        self.out = os.path.join(self.tmp, "dash.html")
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)

    def never_run(self, *args, **kw):
        raise AssertionError("ran %r" % (args,))

    def test_no_open_writes_the_page_and_opens_nothing(self):
        for platform in ("darwin", "linux"):
            with self.subTest(platform=platform), \
                    unittest.mock.patch.object(tm.subprocess, "run", self.never_run), \
                    unittest.mock.patch("sys.platform", platform):
                os.makedirs(os.path.join(self.tmp, platform))
                out = os.path.join(self.tmp, platform, "dash.html")
                self.assertEqual(cli("--html", out, "--no-open", "--no-ledger"), f"wrote {out}\n")
                self.assertIn("</html>", slurp(out, encoding="utf-8"))


class TestAddToRow(Base):
    def test_every_component_and_every_kind_of_token_is_added(self):
        """Guards add_to_row(), which names each figure it adds instead of looping over them: a
        component added to COMPONENTS, or a kind of token price_record() starts to count, that it
        did not also name would be priced and then left out of every total."""
        cost = tm.price_record("claude-opus-5-5", usage(inp=11, out=13, read=17, w5=19, w1=23,
                                                        think=5, searches=3))
        for c in tm.COMPONENTS:
            self.assertGreater(cost[c], 0, c)
        self.assertEqual(set(cost["_tokens"]), set(tm.empty_row()["tokens"]))
        self.assertTrue(all(cost["_tokens"].values()))
        row = tm.empty_row()
        for _ in range(2):
            tm.add_to_row(row, {"cost": cost})
        for c in tm.COMPONENTS:
            self.assertEqual(row[c], cost[c] + cost[c], c)
        total = 0.0
        for _ in range(2):
            for c in tm.COMPONENTS:
                total += cost[c]
        self.assertEqual(row["total"], total)
        self.assertEqual(row["no_cache"], cost["_no_cache"] * 2)
        self.assertEqual(row["calls"], 2)
        self.assertEqual(row["tokens"], {k: v * 2 for k, v in cost["_tokens"].items()})
        self.assertEqual(set(row), set(tm.COMPONENTS) | {"total", "no_cache", "calls", "tokens"})


class TestTokenTotals(Base):
    """The report gave each kind of token a row of its own and never their sum, so the only token
    total anyone saw was one counted another way, by a tool that adds up every log line."""

    def report(self, *argv):
        return cli(*argv)

    def headline(self, text):
        lines = text.splitlines()
        money = next(i for i, line in enumerate(lines) if "API call" in line)
        return lines[money + 1]

    def test_the_total_is_the_four_kinds_with_thinking_inside_output(self):
        """Thinking is part of output, so adding it again would count it
        twice, and web searches are billed per request, not as tokens."""
        self.write("a.jsonl", record("msg_1", inp=10, out=1000, think=400, read=5000,
                                     w5=300, w1=200, searches=3))
        overall, groups, meta, unknown = tm.collect(tm.transcripts(), ledger=False)
        got = tm.token_totals(overall["tokens"])
        self.assertEqual(got, {"input": 10, "cache_write": 500, "cache_read": 5000,
                               "output": 1000, "thinking": 400, "total": 6510, "fresh": 1510})
        self.assertEqual(list(got), ["input", "cache_write", "cache_read", "output",
                                     "thinking", "total", "fresh"])
        self.assertEqual(self.headline(self.report()), "  6.5k tokens   1 API call")
        # The dashboard's Tokens chart counts a day by the same definition.
        page = os.path.join(self.tmp, "d.html")
        tm.render_html(overall, groups, meta, unknown, "all time", page)
        days = payload_of(slurp(page, encoding="utf-8"))["views"]["all"]["days"]
        self.assertEqual([d["tokens"] for d in days], [6510])

    def test_fresh_tokens_leave_out_the_cache_reads(self):
        """Cache reads are the context read again on every turn and most of
        any total, so the total alone read as that much new text."""
        self.write("a.jsonl", record("msg_1", inp=1000, out=4000, read=95000, w5=0))
        text = self.report()
        lines = text.splitlines()
        at = lines.index(self.headline(text))
        self.assertEqual(lines[at], "  100.0k tokens   1 API call")
        self.assertEqual(lines[at + 1], "  of which fresh (excluding cache reads): 5.0k")
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        got = tm.token_totals(overall["tokens"])
        self.assertEqual(got["fresh"], got["total"] - got["cache_read"])
        # A window with nothing in it says nothing of fresh tokens.
        empty = cli("--no-ledger", "--until", "2026-01-01")
        self.assertIn("  0 tokens   0 API calls", empty)
        self.assertNotIn("fresh", empty)

    def test_every_grouping_and_the_sessions_list_give_tokens(self):
        """--by and --sessions gave each row its cost and calls but not its tokens."""
        self.write("sess-a.jsonl", record("a1", ts="2026-09-01T12:00:00.000Z", out=1000, read=5000),
                   record("a2", model="claude-sonnet-5", ts="2026-09-02T09:00:00.000Z",
                          out=20000, w5=300))
        self.write("sess-b.jsonl", record("b1", ts="2026-09-09T18:00:00.000Z", inp=40, out=500))
        _, groups, *_ = tm.collect(tm.transcripts(), ledger=False)

        def table(text, head):
            rows = text.split(head + "\n", 1)[1].split("\n\n", 1)[0].splitlines()
            self.assertEqual(len({row.index(" tokens") for row in rows}), 1, rows)
            return rows

        for by in tm.BY_CHOICES:
            with self.subTest(by=by):
                rows = table(cli("--by", by), "by harness" if by == "source" else f"by {by}")
                want = [tm.toks(tm.token_totals(v["tokens"])["total"]) for _, v in tm.grouped(groups, by)]
                self.assertEqual(len(rows), len(want))
                for row, shown in zip(rows, want):
                    self.assertRegex(row, rf" {re.escape(shown)} tokens ")
        rows = table(cli("--sessions"), "sessions, dearest first")
        self.assertEqual([row.split()[1] for row in rows], ["26.3k", "540"])


class TestJson(Base):
    """--json printed the same seven keys whatever was asked: no window, no covered line, no notes,
    and nothing of --by or --sessions, so a script had to read the terminal's text for them."""

    def setUp(self):
        super().setUp()
        self.write("sess-a.jsonl", record("a1", ts="2026-09-01T12:00:00.000Z", out=1000, read=5000),
                   record("a2", ts="2026-09-02T12:00:00.000Z", out=2000, w5=3000))
        self.write("sess-b.jsonl", record("b1", ts="2026-09-02T13:00:00.000Z", inp=500, out=300))
        self.write("sess-c.jsonl", record("c1", model="claude-opus-9",
                                          ts="2026-09-03T12:00:00.000Z", out=10))

    def run_json(self, *argv):
        return json.loads(cli("--json", "--no-ledger", *argv))

    def test_it_says_what_the_terminal_says_around_the_totals(self):
        got = self.run_json()
        paths = tm.transcripts()
        overall, groups, _meta, unknown = tm.collect(paths, ledger=False)
        self.assertEqual(got["version"], tm.__version__)
        self.assertIsNone(got["since"])
        self.assertIsNone(got["until"])
        self.assertEqual(got["covered"], tm.covered_span(groups, paths))
        self.assertIn("3 transcripts", got["covered"])
        self.assertEqual(got["notes"], [{"level": level, "text": text}
                                        for level, text in tm.report_notes(groups, unknown)])
        self.assertIn("warn", [n["level"] for n in got["notes"]])
        self.assertEqual(got["unknown_models"], ["claude-opus-9"])
        self.assertEqual(got["without_cache_usd"],
                         round(tm.caching_summary(overall)["without_cache"], 6))
        self.assertGreater(got["without_cache_usd"], got["total_usd"])
        self.assertNotIn("groups", got)
        self.assertNotIn("sessions", got)

        got = self.run_json("--since", "2026-09-02T00:00Z", "--until", "2026-09-03T00:00+01:00")
        self.assertEqual(got["since"], "2026-09-02T00:00:00+00:00")
        self.assertEqual(got["until"], "2026-09-03T00:00:00+01:00")
        self.assertEqual(got["calls"], 2)
        got = self.run_json("--period", "lastmonth")
        self.assertEqual([got["since"], got["until"]],
                         [t.isoformat() for t in tm.period_range("lastmonth")])


class TestRunState(Base):
    """A run's options and findings are module globals, and nothing put them
    back between runs in one process: the tests reset thirteen of them by
    hand and missed the rest, and main() reset none."""

    def test_each_command_line_run_starts_afresh(self):
        """main() set these only from the options it was given, so in one process a run's --import
        and --session carried on into the next, and the tests' cli() cleared them by hand."""
        self.write("sess-a.jsonl", record("a1", out=100))
        self.write("sess-b.jsonl", record("b1", out=100))
        trial = os.path.join(self.tmp, "trial.jsonl")
        with open(trial, "w") as f:
            f.write(json.dumps(GOOD_IMPORT) + "\n")

        def calls(*argv):
            return json.loads(cli("--json", "--no-ledger", *argv))["calls"]
        self.assertEqual(calls("--import", trial), 3)
        self.assertEqual(calls(), 2)
        self.assertEqual(calls("--session", "sess-a"), 1)
        self.assertEqual(calls(), 2)
        cli("--json")
        self.assertIn("ledger holds 2", cli())
        self.assertNotIn("ledger", cli("--no-ledger"))


class TestControlCharacters(Base):
    """An import line whose model was claude-x ESC ]0;PWNED BEL ESC [31m retitled the terminal and
    turned the report red: names read from a log, an import file or a provider's page reached the
    terminal with their control characters."""

    CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")    # every one but the newline
    SGR = re.compile(r"\x1b\[[0-9;]*m")

    def raw(self, *argv, colour=False):
        """main()'s output as printed, its colour codes kept when asked for."""
        import contextlib, io
        env = {k: v for k, v in os.environ.items()
               if k not in ("NO_COLOR", "FORCE_COLOR", "CLICOLOR_FORCE")}
        if colour:
            env["FORCE_COLOR"] = "1"
        buf = io.StringIO()
        with unittest.mock.patch.dict(os.environ, env, clear=True), as_a_new_run(), \
                contextlib.redirect_stdout(buf):
            tm.main([*argv, "--currency", "USD"])
        return buf.getvalue()

    def assert_printable(self, out, colour=False):
        if colour:
            self.assertIn("\x1b[1m", out)
            out = self.SGR.sub("", out)
        self.assertNotRegex(out, self.CONTROL)

    def test_names_from_a_transcript_and_its_folders_are_printable(self):
        folder = os.path.join(self.tmp, "projects", "-Users-sam-x\x1b]0;T\x07")
        os.makedirs(folder)
        with open(os.path.join(folder, "s\x1b[1m.jsonl"), "w") as f:
            f.write(record("msg_1", model="claude-opus-5\x1b[2J", out=1000) + "\n")
        for by in ("project", "model", "session"):
            with self.subTest(by=by):
                self.assert_printable(self.raw("--no-ledger", "--by", by, "--sessions"))
        self.assertIn("claude-opus-5[2J", self.raw("--no-ledger", "--by", "model"))
        # A ledger an older version wrote, with the names as they were read.
        shutil.rmtree(folder)
        with open(self.ledger, "w") as f:
            f.write(json.dumps({"i": "msg_old", "t": "2026-09-01T12:00:00Z", "m": "claude-x\x1b[2J",
                                "p": "-Users-sam-y\x1b]0;T\x07", "c": "s\x9bold", "o": 1000}) + "\n")
        for by in ("project", "model", "session"):
            with self.subTest(by=by, ledger=True):
                self.assert_printable(self.raw("--by", by, "--sessions"))


class TestPlanValue(Base):
    """--plan sets this calendar month's use at API rates against what the
    user pays a month. The price below is invented."""

    def history(self):
        """(a call this month, one the month before), each a dollar amount."""
        now = dt.datetime.now().astimezone()
        before = noon((now.date().replace(day=1) - dt.timedelta(days=1)).isoformat())
        self.write("a.jsonl", record("msg_now", ts=now.isoformat(), out=1_000_000),
                   record("msg_before", ts=before.isoformat(), out=3_000_000), record("msg_undated", ts="", out=5000))
        return tm.price_record("claude-opus-5", usage(out=1_000_000), when=now)["output"]

    def test_only_this_months_calls_count_towards_it(self):
        """Last month's use belongs to last month's payment, and an undated
        call to neither, so the multiple is this month's alone. Every face
        gets it from the one function, and none without a plan."""
        used = self.history()
        for argv in (["--json"], ["--summary-json"]):
            with self.subTest(argv=argv):
                got = json.loads(cli(*argv, "--plan", "5"))["plan"]
                self.assertEqual(set(got), {"paid", "used", "multiple"})
                self.assertAlmostEqual(got["used"], used, places=9)
                self.assertAlmostEqual(got["paid"], 5, places=9)
                self.assertAlmostEqual(got["multiple"], used / 5, places=9)
        text = cli("--plan", "5")
        self.assertRegex(text, r"this month so far +" + re.escape(tm.money(used)))
        self.assertRegex(text, r"you pay +\$5\.00 +%.1fx its price in use" % (used / 5))
        self.assertNotIn("your plan", cli())
        self.assertNotIn("plan", json.loads(cli("--json")))
        self.assertIsNone(json.loads(cli("--summary-json"))["plan"])

    def test_the_price_is_in_the_reports_currency_or_its_own(self):
        """25 pounds read as 25 dollars would make every multiple a third
        too high."""
        self.history()
        pounds = 25 / tm.FALLBACK_RATES["GBP"]
        for argv, paid in ((["--plan", "25 GBP"], pounds), (["--plan", "25gbp"], pounds),
                           (["--plan", "25", "--currency", "GBP"], pounds),
                           (["--plan", "25 USD", "--currency", "GBP"], 25.0)):
            with self.subTest(argv=argv):
                self.assertAlmostEqual(json.loads(cli("--json", *argv))["plan"]["paid"], paid, places=9)
        self.assertRegex(cli("--plan", "25", "--currency", "GBP"), r"you pay +£25\.00 ")


class TestInstallerSettings(Base):
    """install.sh is never run by the tests. The Python it edits Claude
    Code's settings.json with is cut out of it and run on one made here."""

    def edit_settings(self, path, before="", mode="set"):
        script = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "install.sh"), encoding="utf-8")
        start = script.index("<<'PY'\n") + len("<<'PY'\n")
        code = os.path.join(self.tmp, "edit.py")
        with open(code, "w") as f:
            f.write(script[start:script.index("\nPY\n", start)] + "\n")
        return subprocess.run(["/bin/sh", "-c", before + 'exec "$@"', "sh", sys.executable, "-B", code, path,
                               mode, "python3 tokenmeter/statusline.py"], capture_output=True, text=True, timeout=60)

    def test_a_write_cut_short_leaves_the_settings_as_they_were(self):
        """install.sh opened settings.json for writing and then wrote it, so
        a full disk or a crash between the two left Claude Code with an empty
        or half-written file. Here no file can be written to at all. Nothing
        is left behind, half a private file least of all, and the installer
        goes on."""
        folder = os.path.join(self.tmp, "claude")
        os.makedirs(folder)
        path = os.path.join(folder, "settings.json")
        with open(path, "w") as f:
            f.write('{"model": "opus"}\n')
        done = self.edit_settings(path, before="ulimit -f 0; ")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("so it was left alone", done.stdout)
        self.assertNotIn("status line added", done.stdout)
        self.assertEqual(slurp(path), '{"model": "opus"}\n')
        self.assertEqual(os.listdir(folder), ["settings.json"])

    def test_a_linked_settings_file_stays_linked_and_keeps_its_mode(self):
        """Swapping a new file in would replace the link a dotfiles folder
        uses, and open a private file to every account."""
        real, link = os.path.join(self.tmp, "real.json"), os.path.join(self.tmp, "settings.json")
        with open(real, "w") as f:
            f.write('{"model": "opus"}\n')
        os.chmod(real, 0o600)
        os.symlink(real, link)
        done = self.edit_settings(link)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.stat(real).st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(slurp(real)), {"model": "opus", "statusLine": {
            "type": "command", "command": "python3 tokenmeter/statusline.py", "padding": 0}})
        self.assertEqual([n for n in os.listdir(self.tmp) if n.startswith("settings.json.")], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
