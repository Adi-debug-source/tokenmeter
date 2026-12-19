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
import shlex
import shutil
import subprocess
import sys
import time
import unittest.mock

from helpers import (ANTHROPIC_PAGE, FIXTURES, GOOD_IMPORT, Base, as_a_new_run, cli,
                     lay_out_three_harnesses, noon, payload_of, record, slurp, terminal, tm, usage)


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

    def test_a_name_a_path_and_dot_each_find_it(self):
        self.assertEqual(tm.claude_code.slug(self.WHERE), "-Users-sam-code-My-App")
        cli("--json")                              # all four now in the ledger too
        # A name or a path finds every project whose path contains it: the
        # project, the sibling named after it and the scratch folder inside it.
        for wanted in ("My App", "my app", self.WHERE, "code-My-App", "-Users-sam-code-My-App"):
            for ledger in ([], ["--no-ledger"]):
                with self.subTest(project=wanted, ledger=ledger), \
                        unittest.mock.patch("os.getcwd", return_value=self.WHERE):
                    self.assertEqual(self.calls("--project=" + wanted, *ledger), 3)
        with self.assertRaises(SystemExit):
            self.calls("--project", "No Such App")

    def test_dot_is_this_folder_and_those_under_it(self):
        """--project . matched any project whose slug contained the current
        folder's, so from My App it also counted My App-v2, a sibling that
        starts with the same name. It now means the current folder and the
        folders under it, as a worktree or a scratch folder of this project
        is, decided by the working folder each transcript records."""
        for ledger in ([], ["--no-ledger"]):
            with self.subTest(ledger=ledger), \
                    unittest.mock.patch("os.getcwd", return_value=self.WHERE):
                got = json.loads(cli("--json", "--project", ".", "--by", "project", *ledger))
            self.assertEqual(got["calls"], 2)
            self.assertEqual(sorted(g["key"] for g in got["groups"]),
                             ["-Users-sam-code-My-App", "-Users-sam-code-My-App-scratch"])

    def test_the_rule_for_dot_on_its_own(self):
        """project_matches() with under=True, for a call with a working
        folder and for one the ledger alone holds, which has none and goes
        by its slug, where a slash and a hyphen read alike."""
        match = tm.claude_code.project_matches
        here = "/Users/sam/code/app"
        for cwd, want in (("/Users/sam/code/app", True), ("/Users/sam/code/APP", True),
                          ("/Users/sam/code/app/.claude/worktrees/x", True),
                          ("/Users/sam/code/app-v2", False), ("/Users/sam/code/myapp", False),
                          ("/Users/sam/code", False), ("/Users/sam/code/apple", False)):
            with self.subTest(cwd=cwd):
                self.assertIs(match(here, "-whatever", cwd, under=True), want)
        for project, want in (("-Users-sam-code-app", True), ("-Users-sam-code-app-x", True),
                              ("-Users-sam-code-apple", False), ("-Users-sam-code", False),
                              ("/Users/sam/code/app", True), ("/Users/sam/code/app/x", True),
                              ("/Users/sam/code/apple", False)):
            with self.subTest(project=project):
                self.assertIs(match(here, project, "", under=True), want)
        # The plain match is what it was.
        self.assertTrue(match("app", "-Users-sam-code-app-v2"))
        self.assertTrue(match(here, "-Users-sam-code-app-v2"))

    def test_the_current_folder_is_named_in_the_label(self):
        with unittest.mock.patch("os.getcwd", return_value=self.WHERE), \
                unittest.mock.patch.dict(os.environ, {"HOME": "/Users/sam"}):
            label = json.loads(cli("--json", "--project", ".", "--no-ledger"))["label"]
        self.assertEqual(label, "all time \u00b7 code/My App")
        # Run from the home folder, which holds every project.
        with unittest.mock.patch("os.getcwd", return_value="/Users/sam"), \
                unittest.mock.patch.dict(os.environ, {"HOME": "/Users/sam"}):
            got = json.loads(cli("--json", "--project", ".", "--no-ledger"))
        self.assertEqual((got["label"], got["calls"]), ("all time \u00b7 ~", 4))

    def test_an_imports_real_path_still_matches(self):
        trial = os.path.join(self.tmp, "trial.jsonl")
        with open(trial, "w") as f:
            f.write(json.dumps(dict(GOOD_IMPORT, project=self.WHERE)) + "\n")
        for wanted in ("My App", self.WHERE, "-Users-sam-code-My-App"):
            with self.subTest(project=wanted):
                self.assertEqual(self.calls("--project=" + wanted, "--adapter", "import",
                                            "--import", trial, "--no-ledger"), 1)

    def test_a_codex_session_is_found_by_its_folders_slug(self):
        day = os.path.join(self.tmp, "codex-home", "sessions", "2026", "09", "24")
        os.makedirs(day)
        shutil.copy(os.path.join(FIXTURES, "codex", "gen4_current_paginated.jsonl"),
                    os.path.join(day, "rollout-2026-09-24T14-07-33-"
                                      "0198f3c1-6d2a-7b41-9e05-3c8d5a27b110.jsonl"))
        tm.ADAPTER_ROOTS["codex"] = [os.path.join(self.tmp, "codex-home", "sessions")]
        # The fixture's working folder is /Users/example/code/demo.
        for wanted in ("code/demo", "code-demo"):
            with self.subTest(project=wanted):
                self.assertEqual(self.calls("--project", wanted, "--adapter", "codex",
                                            "--no-ledger"), 3)


class TestSummaryJson(Base):
    """--summary-json was answered before any option was applied, from a
    summary() that always used the ledger: a trial import with --no-ledger was
    written to the ledger for good, and --since 1h --project zzz returned the
    whole history without saying so."""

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

    def test_a_window_or_a_filter_is_refused(self):
        for flags in (["--since", "1h"], ["--until", "2026-10-01"], ["--period", "today"],
                      ["--project", "zzz"], ["--session", "abc"]):
            with self.subTest(flags=flags):
                with self.assertRaises(SystemExit) as e:
                    cli("--summary-json", *flags)
                message = str(e.exception.code)
                self.assertIn("always covers today, the last 7 and 30 days and all time", message)
                self.assertIn(f"run it without {flags[0]}", message)
        self.assertFalse(os.path.exists(self.ledger))

    def test_adapter_and_import_are_honoured(self):
        self.write("a.jsonl", record("msg_1", out=10))
        got = json.loads(cli("--adapter", "import", "--import", self.trial(),
                             "--no-ledger", "--summary-json"))
        self.assertEqual(got["all"]["calls"], 1)
        self.assertEqual([s["name"] for s in got["sources"]], ["import"])

    def test_a_mistyped_currency_cannot_blank_the_menu_bar(self):
        """The menu bar passes no --currency, so TOKENMETER_CURRENCY=GPB made
        every refresh exit with an error and the menu read "no readable output"."""
        import contextlib, io
        from unittest import mock
        self.write("a.jsonl", record("msg_1", out=10))
        buf = io.StringIO()
        with mock.patch.object(tm, "DEFAULT_CURRENCY", "GPB"), as_a_new_run(), \
                contextlib.redirect_stdout(buf):
            tm.main(["--summary-json"])
        self.assertEqual(json.loads(buf.getvalue())["all"]["calls"], 1)

    def lay_out_a_month(self):
        """Calls today, 3, 20 and 45 days ago, all in the ledger, then the
        3-day-old one's transcript deleted."""
        today = dt.date.today()

        def noon(days_ago):
            local = dt.datetime.combine(today - dt.timedelta(days=days_ago), dt.time(12)).astimezone()
            return local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

        self.write("a.jsonl", record("msg_1", ts=noon(0), inp=10, out=1000, think=300, read=50000),
                   record("msg_3", ts=noon(20), out=500, read=9000, w1=700),
                   record("msg_4", ts=noon(45), out=100, w5=40, searches=2))
        gone = self.write("b.jsonl", record("msg_2", ts=noon(3), inp=5, out=2000, w5=4000))
        tm.collect(tm.transcripts(), ledger=True)
        os.remove(gone)

    def test_the_tokens_add_up_and_every_old_key_keeps_its_value(self):
        """The menu bar had money and calls for each window and no tokens.
        Each window and all time gain a tokens object by token_totals(), and
        all time the on-disk split; nothing it read before moves."""
        self.lay_out_a_month()
        got = json.loads(cli("--summary-json"))
        overall, groups, _meta, _unknown = tm.collect(tm.transcripts(), ledger=True)
        windows = tm.rolling_windows(groups, dt.date.today())
        kinds = ["input", "cache_write", "cache_read", "output", "thinking", "total", "fresh"]
        for k in ("today", "week", "month"):
            with self.subTest(window=k):
                self.assertEqual(list(got[k]), list(tm.COMPONENTS) + ["total", "calls", "tokens"])
                self.assertEqual({key: got[k][key] for key in got[k] if key != "tokens"},
                                 {key: windows[k][key] for key in windows[k] if key != "tokens"})
        self.assertEqual(list(got["all"]), list(tm.COMPONENTS) + [
            "total", "calls", "tokens", "tokens_on_disk", "tokens_ledger_only"])
        self.assertAlmostEqual(got["all"]["total"], overall["total"], places=12)
        self.assertEqual(got["all"]["calls"], 4)
        self.assertEqual(got["tokens"], overall["tokens"])     # unchanged, searches and all
        self.assertNotIn("total", got["tokens"])
        for k in ("today", "week", "month", "all"):
            with self.subTest(period=k):
                t = got[k]["tokens"]
                self.assertEqual(list(t), kinds)
                self.assertEqual(t["total"], t["input"] + t["cache_write"] + t["cache_read"]
                                 + t["output"])
                self.assertEqual(t["fresh"], t["total"] - t["cache_read"])
        self.assertEqual([got[k]["tokens"]["total"] for k in ("today", "week", "month", "all")],
                         [51010, 57015, 67215, 67355])
        self.assertEqual(got["all"]["tokens"]["thinking"], 300)
        self.assertEqual({k: got["all"]["tokens"][k] for k in kinds[:5]},
                         {k: got["tokens"][k] for k in kinds[:5]})
        self.assertEqual((got["all"]["tokens_on_disk"], got["all"]["tokens_ledger_only"]),
                         (61350, 6005))
        self.assertEqual(got["all"]["tokens_on_disk"] + got["all"]["tokens_ledger_only"],
                         got["all"]["tokens"]["total"])

    def test_no_ledger_gives_the_on_disk_figure(self):
        """--summary-json once ignored --no-ledger, which would have made its
        on-disk figure the ledger's. Without the ledger, all time is what the
        transcripts hold, none of it is ledger only, and the ledger is left
        as it was."""
        self.lay_out_a_month()
        before = slurp(self.ledger, mode="rb")
        kept = json.loads(cli("--summary-json"))["all"]
        on_disk = json.loads(cli("--summary-json", "--no-ledger"))["all"]
        self.assertEqual(on_disk["tokens"]["total"], kept["tokens_on_disk"])
        self.assertEqual((on_disk["tokens_on_disk"], on_disk["tokens_ledger_only"]),
                         (on_disk["tokens"]["total"], 0))
        self.assertEqual(on_disk["calls"], kept["calls"] - 1)
        self.assertEqual(slurp(self.ledger, mode="rb"), before)

    def test_days_are_the_last_30_calendar_days(self):
        """The menu bar's "Daily spend, last 30 days" sparkline was sent the
        last 30 days that had calls, so after any quiet spell it reached back
        further than 30 days and drew the days either side of a gap as
        neighbours."""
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

    def test_this_month_starts_on_the_first(self):
        since, until = tm.period_range("month")
        self.assertEqual(since.day, 1)
        self.assertIsNone(until)

    def test_weeks_start_monday(self):
        since, until = tm.period_range("lastweek")
        self.assertEqual(since.weekday(), 0)
        self.assertEqual((until.date() - since.date()).days, 7)

    def test_unknown_period_exits(self):
        with self.assertRaises(SystemExit):
            tm.period_range("fortnight")

    def test_until_bounds_the_far_end(self):
        self.write("a.jsonl", record("msg_1", ts="2026-08-01T12:00:00.000Z", out=100))
        self.write("b.jsonl", record("msg_2", ts="2026-09-05T12:00:00.000Z", out=100))
        cutoff = dt.datetime(2026, 9, 1, tzinfo=dt.timezone.utc)
        evs = list(tm.iter_events(tm.transcripts(), ledger=False, until=cutoff))
        self.assertEqual(len(evs), 1)


class TestWeeksAndMonths(Base):
    """--by offered days but not weeks or months, so a month's figure meant
    adding up a column of days by hand. Both are summed from the day rows,
    listed oldest first as days are, in the terminal and in --json.

    The calls are at local noon, so the local days are the ones written in
    every time zone."""

    def rows(self, by):
        got = json.loads(cli("--json", "--by", by, "--no-ledger"))
        return got, [(r["key"], r["calls"]) for r in got["groups"]]

    def table(self, by):
        text = cli("--by", by, "--no-ledger")
        return [line.split()[0] for line in
                text.split(f"by {by}\n", 1)[1].split("\n\n", 1)[0].splitlines()]

    def test_months_across_a_boundary_add_up_to_the_whole(self):
        self.write("a.jsonl", record("m1", ts=noon("2026-09-30").isoformat(), out=1000),
                   record("m2", ts=noon("2026-10-01").isoformat(), out=2000, read=4000))
        self.write("b.jsonl", record("m3", ts=noon("2026-10-02").isoformat(), inp=300, out=500))
        got, rows = self.rows("month")
        self.assertEqual(rows, [("2026-09", 1), ("2026-10", 2)])
        self.assertAlmostEqual(sum(r["total_usd"] for r in got["groups"]), got["total_usd"],
                               places=9)
        self.assertEqual(self.table("month"), ["2026-09", "2026-10"])

        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=False)
        months = dict(tm.grouped(groups, "month"))
        self.assertAlmostEqual(sum(v["total"] for v in months.values()), overall["total"],
                               places=12)
        october = [groups["day"]["2026-10-01"], groups["day"]["2026-10-02"]]
        for k in tm.COMPONENTS + ("total", "no_cache", "calls"):
            self.assertEqual(months["2026-10"][k], october[0][k] + october[1][k], k)
        for k in overall["tokens"]:
            self.assertEqual(sum(v["tokens"][k] for v in months.values()), overall["tokens"][k])

    def test_weeks_are_iso_weeks_from_monday(self):
        self.assertEqual(tm.week_of("2026-12-31"), "2026-W53")
        self.assertEqual(tm.week_of("2027-01-01"), "2026-W53")
        self.assertEqual(tm.week_of("2026-12-27"), "2026-W52")   # a Sunday
        self.assertEqual(tm.week_of("2026-12-28"), "2026-W53")   # the Monday after it
        self.assertEqual(tm.week_of("2027-01-04"), "2027-W01")
        # --period week starts on the Monday of the week today is in.
        today = dt.date.today()
        monday = tm.period_range("week")[0].date()
        self.assertEqual(tm.week_of(monday.isoformat()), tm.week_of(today.isoformat()))
        self.assertNotEqual(tm.week_of((monday - dt.timedelta(days=1)).isoformat()),
                            tm.week_of(today.isoformat()))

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
    def test_relative_forms(self):
        for s in ("24h", "7d", "2w"):
            self.assertIsNotNone(tm.parse_since(s))

    def test_absolute_date(self):
        self.assertEqual(tm.parse_since("2026-09-01").date(), dt.date(2026, 9, 1))

    def test_nonsense_exits(self):
        with self.assertRaises(SystemExit):
            tm.parse_since("soonish")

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
        """A date was taken as midnight UTC, away from the local day
        boundaries --period and the day buckets use: in London in summer,
        --since 2026-10-01 began an hour into the day."""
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

    def test_a_value_too_large_exits_naming_its_flag(self):
        """'--since 99999999d' ended in an OverflowError traceback."""
        for s in ("99999999d", "-99999999d", "1e400w", "nanh", "2026-13-01"):
            for flag in ("--since", "--until"):
                with self.subTest(value=s, flag=flag):
                    with self.assertRaises(SystemExit) as cm:
                        tm.parse_since(s, flag)
                    self.assertIn(f"could not read {flag} {s!r}", str(cm.exception.code))
        self.write("a.jsonl", record("msg_1", out=100))
        with self.assertRaises(SystemExit) as cm:
            cli("--until", "99999999d", "--no-ledger")
        self.assertIn("could not read --until '99999999d'", str(cm.exception.code))

    def test_until_alone_is_labelled_until(self):
        """A run with --until and no --since was labelled 'all time'."""
        self.write("a.jsonl", record("msg_1", ts="2026-09-01T12:00:00.000Z", out=100),
                   record("msg_2", ts="2026-09-05T12:00:00.000Z", out=100))
        got = json.loads(cli("--json", "--until", "2026-09-03", "--no-ledger"))
        self.assertEqual((got["label"], got["calls"]), ("until 2026-09-03", 1))
        got = json.loads(cli("--json", "--since", "2026-09-01T00:00Z",
                             "--until", "2026-09-03T00:00Z", "--no-ledger"))
        self.assertEqual((got["label"], got["calls"]),
                         ("2026-09-01T00:00Z to 2026-09-03T00:00Z", 1))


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

    def test_every_report_says_when_its_rates_were_checked(self):
        self.write("a.jsonl", record("msg_1", out=100))
        overall, groups, _, unknown = tm.collect(tm.transcripts(), ledger=False)
        info = [t for level, t in tm.report_notes(groups, unknown) if level == "info"]
        self.assertTrue(any(t.startswith("Anthropic rates checked") for t in info))

    def test_dollars_need_no_exchange_rate(self):
        """The status line runs on every prompt; in dollars it must not fetch."""
        called = []
        real = tm.fx_rates
        tm.fx_rates = lambda: called.append(1) or ({}, "", True)
        try:
            tm.set_currency("USD")
        finally:
            tm.fx_rates = real
        self.assertEqual(called, [])


class TestReportsSayItOnce(Base):
    """How reports read with several harnesses: found by a clean-room run of
    1.0.0 on a home with four of them."""

    def several_harnesses(self):
        paths = lay_out_three_harnesses(self)
        return paths, tm.collect(paths, ledger=False)

    def test_unverified_harnesses_share_one_note(self):
        """Every report said "X figures are unverified" once per harness."""
        _, (overall, groups, _, unknown) = self.several_harnesses()
        notes = [t for _, t in tm.report_notes(groups, unknown) if "unverified" in t]
        self.assertEqual(len(notes), 1, notes)
        self.assertTrue(notes[0].startswith("Codex and Gemini CLI figures, "), notes[0])
        share = (groups["source"]["codex"]["total"]
                 + groups["source"]["gemini-cli"]["total"]) / overall["total"]
        self.assertIn(f"{share * 100:.1f}% of this total", notes[0])

    def test_one_harness_alone_gives_no_share(self):
        """Alone, "100% of this total" would say nothing worth reading."""
        self.several_harnesses()
        tm._ONLY[:] = ["codex"]
        _, groups, _, unknown = tm.collect(tm.transcripts(), ledger=False)
        notes = [t for _, t in tm.report_notes(groups, unknown) if "unverified" in t]
        self.assertEqual(len(notes), 1, notes)
        self.assertTrue(notes[0].startswith("Codex figures are unverified"), notes[0])

    def test_the_covered_line_reads_as_a_sentence(self):
        """It read "170 Claude Code transcripts and 2 Codex sessions and
        1 Gemini CLI sessions and 1 OpenCode databases"."""
        paths, (_, groups, _, _) = self.several_harnesses()
        self.assertIn("1 Claude Code transcript, 1 Codex session and 1 Gemini CLI session",
                      tm.covered_span(groups, paths))
        tm._OWNER.update({"a": "claude-code", "b": "claude-code", "c": "opencode", "d": "import"})
        self.assertIn("2 Claude Code transcripts, 1 import file and 1 OpenCode database",
                      tm.covered_span(groups, ["a", "b", "c", "d"]))

    def test_a_first_run_counts_what_it_just_wrote(self):
        """A first run said "ledger holds 0" having just written every call."""
        self.write("a.jsonl", record("msg_1", out=10), record("msg_2", out=20))
        paths = tm.transcripts()
        _, groups, *_ = tm.collect(paths)
        self.assertIn("ledger holds 2", tm.covered_span(groups, paths))
        # A second run writes nothing new, and a bigger copy of a call already
        # held supersedes it rather than adding a third.
        self.write("b.jsonl", record("msg_1", out=5000))
        paths = tm.transcripts()
        _, groups, *_ = tm.collect(paths)
        self.assertIn("ledger holds 2", tm.covered_span(groups, paths))

    def notes_for(self, model, fetch):
        """The notes naming a model, after a run whose every fetch is `fetch`."""
        self.write("a.jsonl", record("msg_1", model=model, out=100))
        tm.ONLINE_LOOKUP[0] = True
        real = tm.fetch_text
        tm.fetch_text = lambda url, timeout=8: fetch(url)
        try:
            _, groups, _, unknown = tm.collect(tm.transcripts(), ledger=False)
        finally:
            tm.fetch_text = real
            tm.ONLINE_LOOKUP[0] = False
        return [t for _, t in tm.report_notes(groups, unknown) if model in t]

    def test_a_model_found_nowhere_gets_one_note(self):
        """It had two: "looked up X online and found no published price" and
        "no price on file for X", about the same model."""
        def fetch(url):
            if url == tm.LITELLM_URL:
                return json.dumps({"claude-something-else": {}})
            return ANTHROPIC_PAGE
        notes = self.notes_for("claude-nothing-1", fetch)
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("no price on file for claude-nothing-1, and none published online either",
                      notes[0])

    def test_an_unreachable_lookup_says_so(self):
        """With the network down, a model was reported as having no price
        published anywhere, which nobody had found out."""
        def fetch(url):
            raise OSError("offline in tests")
        notes = self.notes_for("claude-nothing-1", fetch)
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("no price on file for claude-nothing-1, and the online lookup could not "
                      "reach its price lists (offline?)", notes[0])
        self.assertNotIn("none published", notes[0])

    def test_found_nowhere_and_unreachable_are_told_apart(self):
        """Each model in one note says which of the two happened to it."""
        self.write("a.jsonl", record("msg_1", model="claude-nothing-1", out=100),
                   record("msg_2", model="claude-nothing-2", out=100),
                   record("msg_3", model="claude-nothing-3", out=100))
        _, groups, _, unknown = tm.collect(tm.transcripts(), ledger=False)
        tm.LOOKUPS[:] = [
            {"provider": "anthropic", "model": "claude-nothing-1", "found": False, "error": False},
            {"provider": "anthropic", "model": "claude-nothing-2", "found": False, "error": True}]
        note = next(t for _, t in tm.report_notes(groups, unknown) if "no price on file" in t)
        self.assertIn("no price on file for claude-nothing-1, claude-nothing-2 and "
                      "claude-nothing-3 (and none published online for claude-nothing-1; "
                      "the online lookup could not reach its price lists for "
                      "claude-nothing-2). ", note)


class TestOneHarnessSeesNoChange(Base):
    """One harness on one provider must see exactly what it always did: the
    views for mixing tools appear only when tools are mixed."""

    def setUp(self):
        super().setUp()
        self.write("a.jsonl", record("msg_1", out=1000, read=5000),
                   record("msg_2", ts="2026-09-02T09:00:00.000Z", out=200))
        self.paths = tm.transcripts()
        whole, self.parts = tm.collect_views(self.paths, ledger=False)
        self.result = whole.result()

    def test_the_dashboard_has_none_of_the_new_sections(self):
        out = os.path.join(self.tmp, "d.html")
        tm.render_html(*self.result, "all time", out,
                       views=tm.harness_pages(self.parts, self.paths))
        page = slurp(out, encoding="utf-8")
        for mark in ('class="hsel"', "How far to trust this", 'class="slegend"',
                     'class="grp"', "By harness", 'data-view="claude-code"', 'class="chip"'):
            self.assertNotIn(mark, page)
        self.assertEqual(list(payload_of(page)["views"]), ["all"])
        self.assertNotIn("series", payload_of(page)["views"]["all"])

    def test_the_terminal_adds_nothing(self):
        out = terminal(*self.result, "", "all time")
        self.assertNotIn("by harness", out)
        self.assertNotIn("by provider", out)

    def test_the_menu_bar_is_told_not_to_change(self):
        s = tm.summary()
        self.assertFalse(s["multi"])
        self.assertEqual(len(s["harnesses"]), 1)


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

    def test_trust_shares_add_up_and_name_the_unverified(self):
        ts = tm.trust_summary(self.groups, self.unknown)
        self.assertAlmostEqual(sum(ts["read"].values()), 1.0, places=12)
        self.assertAlmostEqual(sum(ts["price"].values()), 1.0, places=12)
        self.assertEqual(ts["unverified"], ["codex", "gemini-cli"])
        want = (self.groups["source"]["codex"]["total"]
                + self.groups["source"]["gemini-cli"]["total"]) / self.overall["total"]
        self.assertAlmostEqual(ts["unverified_share"], want, places=12)

    def test_models_are_grouped_under_their_provider(self):
        provs = {p["name"]: p for p in tm.models_by_provider(self.groups, self.unknown)}
        self.assertEqual(set(provs), {"anthropic", "openai", "google"})
        for p in provs.values():
            self.assertAlmostEqual(p["total"], self.groups["provider"][p["name"]]["total"], places=12)
        opus = [x for x in provs["anthropic"]["models"] if x["model"] == "claude-opus-5"][0]
        self.assertEqual(opus["harnesses"], ["Claude Code"])

    def test_the_terminal_compares_harnesses_only_when_asked(self):
        plain = terminal(self.overall, self.groups, self.meta, self.unknown, "", "all time")
        self.assertNotIn("by harness", plain)
        asked = terminal(self.overall, self.groups, self.meta, self.unknown, "source", "all time")
        self.assertIn("by harness", asked)
        self.assertIn("from cache", asked)
        self.assertIn("unverified", asked)

    def test_the_menu_bar_is_sent_what_mixing_needs(self):
        s = tm.summary()
        self.assertTrue(s["multi"])
        totals = [h["total"] for h in s["harnesses"]]
        self.assertEqual(len(totals), 3)
        self.assertEqual(totals, sorted(totals, reverse=True))   # dearest first
        self.assertEqual({p["name"] for p in s["providers"]}, {"anthropic", "openai", "google"})
        self.assertTrue(all("provider" in m for m in s["models"]))
        self.assertGreater(s["unverified_share"], 0)

    def test_your_own_imports_are_not_called_unverified(self):
        """An import is the user's own data: neither a verified reader nor an
        unverified one, and never counted as the second."""
        path = os.path.join(self.tmp, "events.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"id": "e1", "timestamp": "2026-09-20T10:00:00Z", "provider": "openai",
                                "model": "gpt-6-sol", "input": 1000, "output": 500}) + "\n")
        tm._IMPORTS[:] = [path]
        tm._ONLY[:] = ["claude-code", "import"]
        _, groups, _, unknown = tm.collect(tm.transcripts(), ledger=False)
        ts = tm.trust_summary(groups, unknown)
        self.assertEqual(ts["unverified"], [])
        self.assertEqual(ts["read"]["unverified"], 0.0)
        self.assertGreater(ts["read"]["imported"], 0.0)
        self.assertAlmostEqual(ts["read"]["imported"] + ts["read"]["verified"], 1.0, places=12)

    def test_shares_never_read_as_none_or_all_when_they_are_not(self):
        self.assertEqual(tm.share_text(0.0000004), "under 0.1%")
        self.assertEqual(tm.share_text(0.9999996), "over 99.9%")
        self.assertEqual(tm.share_text(1.0), "100.0%")
        self.assertEqual(tm.share_text(0.1234), "12.3%")


class TestMenuBarCurrencies(Base):
    def test_the_menu_is_sent_every_currency_in_order(self):
        """The menu offered four currencies from a list of its own; the
        dashboard offered seven."""
        self.write("a.jsonl", record("msg_1", out=10))
        s = tm.summary()
        self.assertEqual(s["currency_order"], list(tm.CURRENCIES))
        self.assertEqual(set(s["currency_order"]), set(s["currencies"]))
        self.assertGreaterEqual(len(s["currency_order"]), 7)

    def test_the_menu_takes_its_list_from_the_engine(self):
        swift = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"))
        self.assertIn('root["currency_order"]', swift)


class TestMenuBarFailure(Base):
    def test_a_failed_read_shows_a_hyphen(self):
        """The menu bar's title after a failed read was two spaces and an en
        dash, the last dash character in the project. It is a hyphen; what went
        wrong is still in the tooltip and the menu."""
        swift = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"),
                      encoding="utf-8")
        failed = swift[swift.index("if let err = snap.failed {"):]
        failed = failed[:failed.index("} else {")]
        self.assertIn('item.button?.title = "  -"', failed)
        self.assertIn("item.button?.toolTip = err", failed)
        self.assertIn('add(menu, "Could not read usage: \\(err)")', swift)
        for dash in (chr(0x2013), chr(0x2014)):
            self.assertNotIn(dash, swift)


class TestMenuBarRows(Base):
    """The menu's rows copy two things from elsewhere in the repository,
    which no Python test can run, so these read the sources."""

    def root(self):
        return os.path.join(os.path.dirname(FIXTURES), "..")

    def test_the_bar_takes_the_dashboards_colours(self):
        """The cost split's bar and dots are the dashboard's colours for the
        parts of a bill, typed into the app because it cannot read the
        stylesheet. Change one there and this fails until the menu follows,
        or the menu and the dashboard colour the same part differently."""
        css = slurp(os.path.join(self.root(), "dashboard", "dashboard.css"), encoding="utf-8")
        named = dict(re.findall(r"--([a-z0-9]+):\s*([^;]+);", css))

        def resolve(value):
            while value.startswith("var(--"):
                value = named[value[6:-1]]
            return value.lower()

        swift = slurp(os.path.join(self.root(), "costbar", "main.swift"), encoding="utf-8")
        typed = dict(re.findall(r"static let (\w+)Colour = colour\(0x([0-9a-f]{6})\)", swift))
        parts = {"cacheRead": "s1", "cacheWrite": "s2", "output": "s3", "input": "s4", "webSearch": "s5"}
        self.assertEqual(set(typed), set(parts))
        for part, slot in parts.items():
            self.assertEqual("#" + typed[part], resolve(named[slot]), part)

    def test_the_menu_shot_script_opens_the_menu_the_app_way(self):
        """docs/screenshots/menu_shot.swift starts the app with --open-menu
        and its settings as -key value pairs in the argument domain, which
        the app must read by those same names, or the capture waits for a
        menu that never opens, or shows the installed app's own settings."""
        swift = slurp(os.path.join(self.root(), "costbar", "main.swift"), encoding="utf-8")
        shot = slurp(os.path.join(self.root(), "docs", "screenshots", "menu_shot.swift"), encoding="utf-8")
        self.assertIn('var menuToOpen = CommandLine.arguments.contains("--open-menu")', swift)
        self.assertIn('demo.arguments = ["--open-menu"]', shot)
        keys = re.search(r'var settings = \[(.*)\]', shot).group(1)
        for key in re.findall(r'"(\w+)": ', keys):
            self.assertRegex(swift, r'UserDefaults\.standard\.\w+\(forKey: "%s"\)' % key)


class TestVersion(Base):
    def test_the_engine_the_app_and_the_changelog_name_one_version(self):
        """A version is stated in three places, each set by hand at a release:
        __version__ in the engine, the menu bar app's Info.plist and the
        CHANGELOG's newest version heading. Setting two and missing the third
        would ship an app or a changelog that names another version."""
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


class TestMenuBarNotes(Base):
    """The menu printed every note whole, on every open: on a 900 point
    screen a day with nothing wrong pushed Currency and Show tokens off the
    bottom under three paragraphs of provenance. The engine now says which
    notes need attention, the menu keeps those in view, and every note is
    one row away under Notes."""

    def test_the_engine_says_which_notes_need_attention(self):
        """A warning needs attention and provenance does not, with one
        exception each way: unverified readers carrying under 1% of the
        total are provenance, and the first-run note is the whole menu."""
        unverified = "OpenCode figures, under 0.1% of this total, are " + tm.UNVERIFIED_NOTE
        notes = [("warn", unverified), ("warn", "no price on file for x"),
                 ("info", "Anthropic rates checked 19 Nov 2026")]
        quiet = tm.menu_notes(notes, 0.0004)
        self.assertEqual([n["attention"] for n in quiet], [False, True, False])
        self.assertEqual([(n["level"], n["text"]) for n in quiet], notes)
        self.assertEqual(list(quiet[0]), ["level", "text", "attention"])
        loud = tm.menu_notes(notes, tm.MENU_QUIET_SHARE)
        self.assertEqual([n["attention"] for n in loud], [True, True, False])

    def test_the_summary_carries_it_and_a_first_run_is_in_view(self):
        """--summary-json is what the menu reads, so each of its notes has
        the answer; with nothing found, the note saying where it looked
        stays in the menu itself."""
        notes = tm.summary()["notes"]
        self.assertTrue(notes and all(isinstance(n["attention"], bool) for n in notes))
        self.assertTrue(notes[0]["attention"], notes[0])

    def test_the_menu_keeps_what_needs_attention_and_folds_the_rest(self):
        """No Python test can run the app, so this reads its source: it takes
        each note's answer from the engine, falling back to the level for an
        engine that does not send one. One warning row appears only when a
        note needs attention, and every note is in its submenu; with nothing
        to act on, the notes are left to the dashboard's footer."""
        swift = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"),
                      encoding="utf-8")
        self.assertIn('($0["attention"] as? Bool) ?? (level == "warn")', swift)
        menu = swift[swift.index("func buildMenu()"):swift.index("func whereMenu()")]
        self.assertIn("let attention = snap.notes.filter { $0.attention }.count\n"
                      "        if attention > 0 {", menu)
        warning = menu[menu.index("if attention > 0 {"):menu.index("row.submenu = notes")]
        self.assertIn("for note in snap.notes {", warning)
        self.assertEqual(menu.count("snap.notes"), 2)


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

    def test_what_it_cannot_compare_it_refuses(self):
        """A window or a filter would set part of the month's use against the
        whole price, and an amount that cannot be read must not pass for no
        plan."""
        self.history()
        for flag in (["--since", "7d"], ["--period", "lastmonth"], ["--project", "x"], ["--adapter", "claude-code"]):
            with self.subTest(flag=flag), self.assertRaisesRegex(SystemExit, "run it without " + flag[0]):
                cli("--plan", "5", *flag)
        for amount in ("0", "-5", "five", "5 XXX", "1e3", "nan", "5 5"):
            with self.subTest(amount=amount), self.assertRaisesRegex(SystemExit, "what you pay a month"):
                cli(f"--plan={amount}")

    def test_the_menu_shows_the_engines_figures_for_a_saved_plan(self):
        """No Python test can run the app, so this reads its source: the
        price goes to the engine, and one the engine refuses, as an older
        engine refuses any, is dropped rather than leave the menu with no
        figures; and the menu works nothing out itself."""
        swift = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"), encoding="utf-8")
        self.assertIn('[engine, "--summary-json"] + (plan.isEmpty ? [] : ["--plan", plan])', swift)
        self.assertIn('if !plan.isEmpty { return loadSnapshot(plan: "") }', swift)
        wanted = re.search(r'let wanted = #"(.+?)"#', swift).group(1)
        self.history()
        for price in ("30 USD", "25.50 GBP", "999999.99 JPY"):
            with self.subTest(price=price):
                self.assertTrue(re.search(wanted, price))
                self.assertTrue(json.loads(cli("--summary-json", "--plan", price))["plan"])
        for price in ("30", "x USD", "-1 USD", "30 usd", "1,000 USD"):
            self.assertFalse(re.search(wanted, price), price)
        menu = swift[swift.index("func buildMenu()"):swift.index("func whereMenu()")]
        self.assertIn('"This month \\(money(p.used)) on a \\(money(p.paid)) plan, "', menu)
        self.assertIn('String(format: "%.1fx", p.multiple)', menu)


class TestMenuBarEngine(Base):
    def test_an_engine_that_hangs_or_floods_cannot_freeze_the_figure(self):
        """The menu bar waited for the engine with no limit and gave its
        errors a pipe nobody read, so an engine that never answered, or wrote
        over 64 KB of warnings, froze the figure until the app was started
        again. No Python test can run the app, so this reads its source."""
        swift = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"), encoding="utf-8")
        load = swift[swift.index("func loadSnapshot("):swift.index("enum MenuRows")]
        self.assertIn("task.standardError = FileHandle.nullDevice", load)
        self.assertLess(load.index("deadline: .now() + engineLimit, execute: stop"), load.index("readDataToEndOfFile"))


class TestMenuBarTokens(Base):
    """The menu bar can give each window's total tokens beside its cost, in
    its title and on every window row of its menu, from one Show tokens
    switch that is off until used and is kept the way its other choices are.
    No Python test can run the app, so these read its source, and check the
    summary it reads carries the figure."""

    def swift(self):
        return slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"),
                     encoding="utf-8")

    def test_the_switch_is_off_until_used_and_kept_like_the_other_choices(self):
        swift = self.swift()
        # bool(forKey:) is false for a key never set: off on every Mac until used.
        # The key is the one the checkmark item it replaced used, so a Mac that
        # switched it on then still has it on.
        self.assertIn('get { UserDefaults.standard.bool(forKey: "showTokens") }', swift)
        self.assertIn('set { UserDefaults.standard.set(newValue, forKey: "showTokens") }', swift)
        title = swift[swift.index("let w = current()\n            item.button?.title"):]
        title = title[:title.index("item.button?.toolTip")]
        self.assertIn('showTokens ? "  \\(money(w.total)) · \\(toks(w.tokens))"', title)
        self.assertIn(': "  \\(money(w.total))"', title)     # off: the title it always had

    def test_the_switch_is_in_a_preferences_window(self):
        """The switch was a view inside the menu, which AppKit gives no keys,
        so it needed Command-T of its own, and with Currency it pushed the
        menu past a 900 point screen. It is now a switch in one Preferences
        window, opened from the menu by a click or Command-comma, named for
        VoiceOver, with the tooltip's account of what the tokens are, and a
        second opening brings the same window forward."""
        swift = self.swift()
        joined = re.sub(r'"\s*\n\s*\+\s*"', "", swift)
        self.assertIn("Total tokens beside the cost, in the menu bar and on every period row: uncached "
                      "input, cache writes, cache reads and output.", joined)
        self.assertIn('add(menu, "Preferences\\u{2026}", #selector(openPreferences), key: ",")', swift)
        self.assertIn("if preferences == nil { preferences = PreferencesWindow(controller: self) }", swift)
        window = swift[swift.index("final class PreferencesWindow"):swift.index("final class Controller")]
        for line in ('window.title = "Tokenmeter Preferences"', "tokensSwitch = NSSwitch()",
                     'tokensSwitch.setAccessibilityLabel("Show Tokens")',
                     "tokensSwitch.state = controller.showTokens ? .on : .off",
                     "override func cancelOperation(_ sender: Any?) { close() }"):
            self.assertIn(line, window)
        for gone in ("SwitchRow", "toggleTokens", 'keyEquivalent: "t"'):
            self.assertNotIn(gone, swift)

    def test_every_period_row_gives_its_tokens_when_the_switch_is_on(self):
        """Each of the four rows gives its cost and, with the switch on, its
        total tokens in the title's shape, grey at the figure edge, the costs
        set in from it by the widest count so they line up, and further out
        when the widest label and cost need it, which a large yen total once
        did. Off, a row is the name and the cost at the edge."""
        swift = self.swift()
        self.assertIn('static let windowKeys = ["today", "week", "month", "all"]', swift)
        menu = swift[swift.index("func buildMenu()"):swift.index("func whereMenu()")]
        self.assertIn("tokens: showTokens ? tokens : nil)", menu)
        self.assertIn("windowName(key), cost: money(w.total), tokens: showTokens ? count : nil, "
                      "edges: edges", menu)
        edges = swift[swift.index("static func periodEdges("):swift.index("static func period(")]
        # A wide cost in yen or rupees once could run past its tab stop.
        self.assertIn("let needed = label + 16 + figureWidth(costs)", edges)
        self.assertIn("let cost = max(figureColumn - tokensWidth - gap, needed)", edges)
        period = swift[swift.index("static func period("):swift.index("static func text(")]
        self.assertIn(".foregroundColor: NSColor.secondaryLabelColor", period)

    def test_flipping_it_changes_the_menu_bar_at_once(self):
        """The switch changes the setting and, at once, the menu bar's figure
        and the period rows, which are built afresh for the next opening."""
        swift = self.swift()
        flip = swift[swift.index("@objc private func switchTokens()"):]
        flip = flip[:flip.index("}")]
        self.assertIn("controller.showTokens = tokensSwitch.state == .on\n        controller.render()", flip)
        render = swift[swift.index("    func render() {"):swift.index("    func showTitle()")]
        for step in ("showTitle()", "buildMenu()", "preferences?.refresh(snap)"):
            self.assertIn(step, render)

    def test_it_reads_each_windows_total_from_the_summary(self):
        swift = self.swift()
        self.assertIn('w.tokens = (d["tokens"] as? [String: Any])?["total"] as? Double ?? 0', swift)
        self.write("a.jsonl", record("msg_1", out=1500, read=4000))
        s = tm.summary(ledger=False)
        for key in ("today", "week", "month", "all"):
            self.assertEqual(s[key]["tokens"]["total"], tm.token_totals(s[key]["tokens"])["total"])
        self.assertEqual(s["all"]["tokens"]["total"], 5500)

    def test_it_writes_a_count_as_the_engines_toks_does(self):
        swift = self.swift()
        body = swift[swift.index("func toks(_ n: Double)"):swift.index("func shownDifference")]
        for size, places, unit in (("1_000_000_000", 2, "B"), ("1_000_000", 2, "M"), ("1000", 1, "k")):
            self.assertIn('if n >= %s { return String(format: "%%.%df%s", n / %s) }'
                          % (size, places, unit, size), body)
        self.assertIn("return String(Int(n))", body)
        self.assertEqual([tm.toks(n) for n in (999, 1000, 1_000_000, 1_000_000_000)],
                         ["999", "1.0k", "1.00M", "1.00B"])


class TestLoginItem(Base):
    """The menu bar app's LaunchAgent, which install-login-item.sh writes with
    __HOME__ filled in. Neither script is run by the tests."""

    def root(self):
        return os.path.join(os.path.dirname(FIXTURES), "..")

    def test_errors_go_to_the_users_own_logs_folder(self):
        """StandardErrorPath was /tmp/tokenmeter.err. /tmp is shared by every
        account on the Mac and anyone can leave a file or a symlink there, and
        launchd opens that path as this user without looking. The log now
        lives under the user's own Library/Logs, as Bytemeter's does, and the
        script that loads the agent makes the folder first, because launchd
        does not."""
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

    def test_settings_that_cannot_be_changed_do_not_stop_an_uninstall(self):
        """An error here ends install.sh, which runs under set -e, with the
        engine and the command still in place. A folder or a file that
        cannot be written to is left alone and said so."""
        saved = json.dumps({"statusLine": {"command": "python3 tokenmeter/statusline.py"}})
        for what in ("folder", "file"):
            with self.subTest(what=what):
                folder = os.path.join(self.tmp, "read-only-" + what)
                os.makedirs(folder)
                path = os.path.join(folder, "settings.json")
                with open(path, "w") as f:
                    f.write(saved)
                os.chmod(path if what == "file" else folder, 0o400 if what == "file" else 0o500)
                done = self.edit_settings(path, mode="remove")
                os.chmod(folder, 0o700)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("the status line was not removed from it; do that by hand", done.stdout)
                self.assertEqual(slurp(path), saved)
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


class TestInstallerSystemPython(Base):
    """install.sh is never run by the tests. Its check of the Python the menu
    bar runs is cut out of it and run in bash under set -e, with stand-ins for
    that Python and for xcode-select."""

    def installer(self):
        return slurp(os.path.join(os.path.dirname(FIXTURES), "..", "install.sh"),
                     encoding="utf-8")

    def stand_in(self, version=None, fails=False):
        """A stand-in for /usr/bin/python3 that leaves a mark when run: this
        Python, reporting `version` when one is given, or a developer tools
        stub that only fails."""
        path, mark = os.path.join(self.tmp, "python3"), os.path.join(self.tmp, "ran")
        lines = ["#!/bin/sh", "touch %s" % shlex.quote(mark)]
        if fails:
            lines += ["echo 'xcode-select: note: No developer tools were found' >&2", "exit 1"]
        elif version:
            fake = os.path.join(self.tmp, "old.py")
            with open(fake, "w") as f:
                f.write("import sys\nsys.version_info = %r\nsys.version = %r\nexec(sys.argv[2])\n"
                        % (version, "%d.%d.%d (stand-in)" % version))
            lines.append('exec %s %s "$@"' % (shlex.quote(sys.executable), shlex.quote(fake)))
        else:
            lines.append('exec %s "$@"' % shlex.quote(sys.executable))
        with open(path, "w") as f:
            f.write("\n".join(lines) + "\n")
        os.chmod(path, 0o755)
        return path, mark

    def run_check(self, python, tools=True):
        """(exit status, output) of the check, with xcode-select answering as
        if the developer tools were installed or not."""
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        script = self.installer()
        say = re.search(r"^say\(\) \{.*\}$", script, re.M).group(0)
        start = script.index('if [ -x "$SYSTEM_PYTHON" ]')
        check = script[start:script.index("\n# 2.", start)]
        bin_dir = os.path.join(self.tmp, "bin")
        os.makedirs(bin_dir, exist_ok=True)
        tool = os.path.join(bin_dir, "xcode-select")
        with open(tool, "w") as f:
            f.write("#!/bin/sh\nexit %d\n" % (0 if tools else 2))
        os.chmod(tool, 0o755)
        env = {"PATH": bin_dir + os.pathsep + "/usr/bin:/bin", "SYSTEM_PYTHON": python}
        done = subprocess.run([bash, "-c", "set -e\n%s\n%s\necho finished\n" % (say, check)],
                              env=env, capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout

    def test_an_old_system_python_is_a_warning_not_a_failure(self):
        """The menu bar app runs /usr/bin/python3, but install.sh checked only
        the python3 on PATH, so a Mac whose /usr/bin/python3 was 3.8 installed
        cleanly and its menu bar could not run the engine. It now warns, names
        the fix and carries on."""
        python, mark = self.stand_in(version=(3, 8, 9))
        status, out = self.run_check(python)
        self.assertEqual(status, 0)
        self.assertTrue(os.path.exists(mark))
        self.assertIn("warning: the menu bar app runs %s, which is 3.8.9; it needs 3.9 or later."
                      % python, out)
        self.assertIn("softwareupdate --list, or xcode-select --install", out)
        self.assertTrue(out.endswith("finished\n"))

    def test_a_current_or_unusable_system_python_says_nothing(self):
        """No warning for 3.9 or later, for a stub that cannot run, for a
        missing path, or without developer tools, when the path is not run at
        all because it would only offer to install them. None stops the
        install."""
        for name, version, fails, tools, runs in (
                ("this python", None, False, True, True),
                ("3.9.0", (3, 9, 0), False, True, True),
                ("a failing stub", None, True, True, True),
                ("no developer tools", (3, 8, 9), False, False, False)):
            with self.subTest(name):
                python, mark = self.stand_in(version=version, fails=fails)
                if os.path.exists(mark):
                    os.remove(mark)
                self.assertEqual(self.run_check(python, tools=tools), (0, "finished\n"))
                self.assertEqual(os.path.exists(mark), runs)
        self.assertEqual(self.run_check(os.path.join(self.tmp, "missing")), (0, "finished\n"))

    def test_it_checks_the_python_the_menu_bar_runs(self):
        swift = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "main.swift"),
                      encoding="utf-8")
        path = re.search(r"^SYSTEM_PYTHON=(\S+)", self.installer(), re.M).group(1)
        self.assertIn('URL(fileURLWithPath: "%s")' % path, swift)
        self.assertNotIn("/usr/bin/python3", swift.replace('"%s"' % path, ""))


class TestCommandLine(Base):
    def test_main_takes_its_arguments(self):
        """main() read only sys.argv, so no test could drive the command line,
        and every mode it chooses between went untested."""
        self.write("a.jsonl", record("msg_1", out=1000), record("msg_2", out=500))
        got = json.loads(cli("--json", "--no-ledger"))
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(got["calls"], 2)
        self.assertEqual(got["currency"], "USD")
        self.assertAlmostEqual(got["total_usd"], round(overall["total"], 6), places=9)
        self.assertFalse(os.path.exists(self.ledger))

    def test_by_offers_every_grouping_the_tally_keeps(self):
        """--by's choices were a second, hand-copied list of the groupings
        _Tally builds. BY_CHOICES is the one list: every grouping of a single
        key, in _Tally's order, with the weeks and months summed from the
        days, and each one prints its table."""
        self.assertEqual(tuple(c for c in tm.BY_CHOICES if c not in tm.ROLLUPS),
                         tuple(g for g in tm._Tally().groups if "_" not in g))
        self.assertTrue(set(tm.ROLLUPS) <= set(tm.BY_CHOICES))
        self.write("a.jsonl", record("msg_1", out=1000))
        for choice in tm.BY_CHOICES:
            with self.subTest(by=choice):
                self.assertEqual(tm.build_parser().parse_args(["--by", choice]).by, choice)
                out = cli("--by", choice, "--no-ledger")
                self.assertIn("by harness" if choice == "source" else f"by {choice}", out)
        import contextlib, io
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            tm.build_parser().parse_args(["--by", "colour"])

    def test_the_label_says_what_the_run_covers(self):
        """report_label() builds every report's label from the parsed options:
        the window, then the session, "all time" for neither, then the
        project and today's rates. --until alone reads "until X", not "all
        time", and a window beside --session keeps the session in the label,
        which it once replaced."""
        def label(*argv, project="", session=""):
            return tm.report_label(tm.build_parser().parse_args(list(argv)), project, session)
        self.assertEqual(label(), "all time")
        self.assertEqual(label("--until", "2026-10-02"), "until 2026-10-02")
        self.assertEqual(label("--since", "7d"), "last 7d")
        self.assertEqual(label("--since", "2026-09-01", "--until", "2026-09-03"),
                         "2026-09-01 to 2026-09-03")
        self.assertEqual(label("--period", "lastmonth"), tm.period_label("lastmonth"))
        self.assertEqual(label(session="session abcdef12"), "session abcdef12")
        self.assertEqual(label("--since", "7d", session="session abcdef12"),
                         "last 7d · session abcdef12")
        self.assertEqual(label("--until", "2026-10-20", session="session abcdef12"),
                         "until 2026-10-20 · session abcdef12")
        project = "/Users/sam/code/app"
        self.assertEqual(label("--current-rates", project=project),
                         f"all time · {tm.project_name(project)} · at today's rates")

    def test_the_dashboard_is_written_and_opened(self):
        """--html had no test through the command line: it writes the page to
        the path given, says where, and asks the system to open it."""
        self.write("a.jsonl", record("msg_1", out=1000))
        out = os.path.join(self.tmp, "dash.html")
        with unittest.mock.patch.object(tm.subprocess, "run") as run, \
                unittest.mock.patch("sys.platform", "darwin"):
            printed = cli("--html", out, "--no-ledger")
        self.assertEqual(printed, f"wrote {out}\n")
        run.assert_called_once_with(["open", out], check=False)
        self.assertEqual(list(payload_of(slurp(out, encoding="utf-8"))["views"]), ["all"])

    def test_help_is_grouped_and_names_what_the_readme_uses(self):
        """--help printed the ledger's default with the username in it, gave
        --by no help, called --until's end nothing and --summary-json "today,
        week and all time". Its options now sit in named groups, the home folder
        is written as ~, every option the README's usage blocks use is in it,
        and its examples are commands the README shows."""
        import contextlib, io
        buf = io.StringIO()
        with unittest.mock.patch.dict(os.environ, {"COLUMNS": "200"}), as_a_new_run():
            with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as done:
                tm.main(["--help"])
        self.assertEqual(done.exception.code, 0)
        # Python 3.14 colours help written to a terminal.
        text = re.sub(r"\x1b\[[0-9;]*m", "", buf.getvalue())

        for title in ("About", "What to read", "Window", "Report", "Output",
                      "Prices and the ledger", "Examples"):
            self.assertIn("\n%s:\n" % title, text)
        self.assertNotIn("/Users/", text)
        home = os.path.expanduser("~").rstrip(os.sep)
        if home:
            self.assertNotIn(home + os.sep, text)
        self.assertIn("(default ~/.claude/cost-ledger.jsonl, or set TOKENMETER_LEDGER)", text)
        self.assertIn("--html [PATH]", text)
        self.assertIn("(default ~/Downloads/Tokenmeter.html)", text)
        self.assertIn("up to but not including", text)
        self.assertIn("today, the last 7 and 30 days, all time, models and notes", text)
        self.assertIn(", ".join(tm.BY_CHOICES[:-1]), text)

        readme = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "README.md"),
                       encoding="utf-8")
        commands = [line.split("#")[0].strip()
                    for block in re.findall(r"```bash\n(.*?)```", readme, re.S)
                    for line in block.splitlines() if re.match(r"tokenmeter( |$)", line)]
        options = {o for c in commands for o in re.findall(r"--[a-z][a-z-]*", c)}
        self.assertTrue({"--by", "--html", "--rebuild-ledger"} <= options, options)
        for option in sorted(options):
            with self.subTest(option=option):
                self.assertRegex(text, r"[\s\[]%s[\s\]]" % re.escape(option))
        examples = [re.split(r"\s{2,}", line.strip())[0]
                    for line in tm.HELP_EXAMPLES.splitlines() if line.startswith("  tokenmeter")]
        self.assertGreaterEqual(len(examples), 4)
        for example in examples:
            with self.subTest(example=example):
                self.assertIn(example, commands)

    def test_the_settings_table_names_every_variable(self):
        """README's Settings table left out TOKENMETER_PRICE_CACHE, which the
        engine read under its bare name. Every TOKENMETER_ variable now has a
        named constant, and the table has a row for each one."""
        readme = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "README.md"),
                       encoding="utf-8")
        table = readme.split("## Settings", 1)[1].split("\n## ", 1)[0]
        names = {v for k, v in vars(tm).items() if k.endswith("_ENV") and isinstance(v, str)}
        self.assertIn("TOKENMETER_PRICE_CACHE", names)
        # The status line's own setting, read only there. Its source is read
        # rather than imported, because importing it sets up a run.
        statusline = slurp(os.path.join(os.path.dirname(tm.__file__), "statusline.py"),
                           encoding="utf-8")
        own = set(re.findall(r'^[A-Z_]+_ENV = "(TOKENMETER_[A-Z_]+)"$', statusline, re.M))
        self.assertEqual(own, {"TOKENMETER_STATUS_TOKENS"})
        names |= own
        for name in sorted(names):
            with self.subTest(name=name):
                self.assertIn("| `%s` |" % name, table)
        for source in (slurp(tm.__file__, encoding="utf-8"), statusline):
            for name in re.findall(r"TOKENMETER_[A-Z_]+", source):
                self.assertIn(name, names)

    def test_every_link_between_the_documents_leads_somewhere(self):
        """Guards the links between README.md and the pages under docs/,
        which the README was split into: a page moved or a heading reworded
        leaves a link that opens nothing on GitHub. Every relative link in a
        document names a file in the repository, and one to a heading names a
        heading that file has, spelt as GitHub spells its anchor."""
        repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        pages = ["README.md", "MAINTENANCE.md", "SECURITY.md", "CONTRIBUTING.md", "adapters/README.md",
                 "pricing/README.md", "fonts/README.md"]
        pages += ["docs/" + f for f in sorted(os.listdir(os.path.join(repo, "docs")))
                  if f.endswith(".md")]
        pages += ["docs/github/about.md"]

        def anchors(path):
            text = re.sub(r"```.*?```", "", slurp(path, encoding="utf-8"), flags=re.S)
            return {re.sub(r"[^a-z0-9 _-]", "", title.strip().lower()).replace(" ", "-")
                    for title in re.findall(r"^#+ (.+)$", text, re.M)}

        seen = 0
        for page in pages:
            text = re.sub(r"```.*?```", "", slurp(os.path.join(repo, page), encoding="utf-8"),
                          flags=re.S)
            links = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'src="([^"]+)"', text)
            for link in links:
                if re.match(r"[a-z]+:", link):
                    continue
                seen += 1
                target, _, anchor = link.partition("#")
                path = os.path.normpath(os.path.join(repo, os.path.dirname(page), target)
                                        if target else os.path.join(repo, page))
                with self.subTest(page=page, link=link):
                    self.assertTrue(os.path.exists(path), f"{page} links to {link}")
                    if anchor and path.endswith(".md"):
                        self.assertIn(anchor, anchors(path))
        self.assertGreater(seen, 30)


class TestOpeningTheDashboard(Base):
    """--html ran macOS's open on every platform, so a machine without it
    wrote the page and then ended in a FileNotFoundError traceback, and
    nothing could write the page without showing it. open_file() uses open on
    macOS and xdg-open elsewhere, says nothing more when there is neither,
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

    def test_a_platform_with_no_opener_only_writes_the_page(self):
        """With PATH emptied there is no xdg-open to find, so nothing is run;
        on macOS, open is tried and cannot start. Either way the run ends
        with the one line saying where the page is."""
        with unittest.mock.patch.dict(os.environ, {"PATH": self.bin}):
            with unittest.mock.patch.object(tm.subprocess, "run", self.never_run), \
                    unittest.mock.patch("sys.platform", "linux"):
                self.assertEqual(cli("--html", self.out, "--no-ledger"), f"wrote {self.out}\n")
            os.remove(self.out)
            with unittest.mock.patch("sys.platform", "darwin"):
                self.assertEqual(cli("--html", self.out, "--no-ledger"), f"wrote {self.out}\n")
        self.assertTrue(os.path.isfile(self.out))
        failing = unittest.mock.Mock(side_effect=PermissionError("not allowed"))
        with unittest.mock.patch.object(tm.subprocess, "run", failing):
            tm.open_file(self.out)
        failing.assert_called_once()

    def test_xdg_open_is_used_where_there_is_one(self):
        opener = os.path.join(self.bin, "xdg-open")
        with open(opener, "w") as f:
            f.write("#!/bin/sh\nexit 0\n")
        os.chmod(opener, 0o755)
        with unittest.mock.patch.dict(os.environ, {"PATH": self.bin}), \
                unittest.mock.patch.object(tm.subprocess, "run") as run, \
                unittest.mock.patch("sys.platform", "linux"):
            self.assertEqual(cli("--html", self.out, "--no-ledger"), f"wrote {self.out}\n")
        run.assert_called_once_with([opener, self.out], check=False)

    def test_the_default_is_downloads_else_the_current_folder(self):
        home = os.path.join(self.tmp, "home")
        here = os.path.join(self.tmp, "here")
        os.makedirs(here)
        with unittest.mock.patch.dict(os.environ, {"HOME": home}), \
                unittest.mock.patch("os.getcwd", return_value=here):
            self.assertEqual(tm.default_dashboard_path(), os.path.join(here, "Tokenmeter.html"))
            os.makedirs(os.path.join(home, "Downloads"))
            self.assertEqual(tm.default_dashboard_path(),
                             os.path.join(home, "Downloads", "Tokenmeter.html"))
            printed = cli("--html", "--no-open", "--no-ledger")
        self.assertEqual(printed, "wrote %s\n" % os.path.join(home, "Downloads", "Tokenmeter.html"))
        self.assertTrue(os.path.isfile(os.path.join(home, "Downloads", "Tokenmeter.html")))


class TestEmptyAndNoMatch(Base):
    """A first run gave the menu bar a bare $0.00; a --project, --session or
    --adapter that matched nothing said "nothing to price. Looked for:" and
    listed folders full of logs; and three messages sent the installed
    engine, which has no docs/ folder, to docs/import-format.md."""

    def lay_out_projects(self, n=7):
        """n Claude Code projects under /Users/sam/code, one call each, a day
        apart, the last the latest."""
        for i in range(n):
            folder = os.path.join(self.tmp, "projects", "-Users-sam-code-p%d" % i)
            os.makedirs(folder)
            with open(os.path.join(folder, "sess-%d.jsonl" % i), "w") as f:
                f.write(record("msg_%d" % i, out=100, ts="2026-09-%02dT12:00:00Z" % (i + 1)) + "\n")

    def refused(self, *argv):
        """The one message a run exits with."""
        with self.assertRaises(SystemExit) as e:
            cli(*argv)
        return str(e.exception.code)

    def test_a_first_run_tells_the_menu_bar_where_it_looked(self):
        notes = json.loads(cli("--summary-json"))["notes"]
        self.assertEqual(notes[0]["level"], "info")
        text = notes[0]["text"]
        self.assertTrue(text.startswith("Nothing to price yet. Looked for Claude Code transcripts in "
                                        + os.path.join(self.tmp, "projects")), text)
        self.assertIn("Codex sessions in " + os.path.join(self.tmp, "no-codex"), text)
        self.assertIn("Run tokenmeter --list-adapters", text)
        self.assertEqual(sum("Nothing to price yet" in n["text"] for n in notes), 1)
        # One call, from a log or from the ledger alone, and the note goes.
        path = self.write("a.jsonl", record("msg_1", out=100))
        self.assertNotIn("Nothing to price yet", cli("--summary-json"))
        os.remove(path)
        summary = json.loads(cli("--summary-json"))
        self.assertEqual(summary["all"]["calls"], 1)
        self.assertNotIn("Nothing to price yet", json.dumps(summary["notes"]))

    def test_a_project_that_matches_nothing_names_projects_that_do(self):
        self.lay_out_projects()
        with unittest.mock.patch.dict(os.environ, {"HOME": "/Users/sam"}):
            cli("--json")                         # every call now in the ledger too
            os.remove(os.path.join(self.tmp, "projects", "-Users-sam-code-p6", "sess-6.jsonl"))
            with_ledger = self.refused("--project", "zzz")
            without = self.refused("--project", "zzz", "--no-ledger")
            windowed = self.refused("--project", "zzz", "--since", "7d")
            here = self.refused("--project", ".", "--no-ledger")
        self.assertEqual(with_ledger.splitlines(), [
            "no calls match --project zzz",
            "Projects with calls, latest first: code-p6, code-p5, code-p4, code-p3, code-p2 "
            "(and 2 more; --by project lists them all)"])
        # Without the ledger, the swept project is gone from the list too.
        self.assertEqual(without.splitlines()[1],
                         "Projects with calls, latest first: code-p5, code-p4, code-p3, code-p2, "
                         "code-p1 (and 1 more; --by project lists them all)")
        self.assertEqual(windowed.splitlines()[0], "no calls match --project zzz")
        self.assertTrue(here.startswith("no calls match --project . ("), here)
        for message in (with_ledger, without, windowed, here):
            self.assertNotIn("nothing to price", message)

    def test_session_and_adapter_name_their_flag(self):
        self.lay_out_projects(2)
        self.assertEqual(self.refused("--session", "nosuch"), "no calls match --session nosuch")
        self.assertEqual(self.refused("--session", "nosuch", "--no-ledger"),
                         "no calls match --session nosuch")
        self.assertEqual(self.refused("--adapter", "codex"), "no calls match --adapter codex")
        self.assertEqual(self.refused("--adapter", "gemini-cli", "--project", "p1"),
                         "no calls match --project p1 --adapter gemini-cli")
        # A few projects, all listed, with nothing more to say.
        self.assertEqual(self.refused("--project", "zzz", "--no-ledger").splitlines()[1],
                         "Projects with calls, latest first: %s, %s" % (
                             tm.project_name("-Users-sam-code-p1"),
                             tm.project_name("-Users-sam-code-p0")))

    def test_a_filter_that_matches_nothing_says_what_was_wrong_with_its_logs(self):
        """A filtered run whose logs were found but gave no usable call ended
        with "no calls match" alone, and the note every report prints about
        why, an import's skipped lines or a compressed session it could not
        read, was dropped. Without --adapter the same run prints both."""
        bad = os.path.join(self.tmp, "bad.jsonl")
        with open(bad, "w") as f:
            f.write('{"id": "e1", "timestamp": "never", "model": "m", "output": 5}\n{"id": "e2"\n')
        lines = self.refused("--no-ledger", "--adapter", "import", "--import", bad).splitlines()
        self.assertEqual(lines[0], "no calls match --adapter import")
        self.assertTrue(lines[1].startswith("note: 2 lines skipped in bad.jsonl: line 1: "), lines)
        self.assertEqual(len(lines), 2)

        day = os.path.join(self.tmp, "codex-home", "sessions", "2026", "09", "24")
        os.makedirs(day)
        with open(os.path.join(day, "rollout-2026-09-24T14-07-33-"
                                    "0198f3c1-0000-7000-8000-000000000003.jsonl.zst"), "wb") as f:
            f.write(b"not zstd at all\n")
        tm.ADAPTER_ROOTS["codex"] = [os.path.join(self.tmp, "codex-home", "sessions")]
        # Damaged, or nothing here to decompress it: either way it is said.
        said = "note: 1 compressed Codex session (.jsonl.zst) could not be read"
        message = self.refused("--adapter", "codex")
        self.assertEqual(message.splitlines()[0], "no calls match --adapter codex")
        self.assertIn(said, message)
        # --project scans every log for the projects it lists, and the notes
        # are still this run's own: the import it read, not the Codex session
        # it did not, whose folder cannot be read to match.
        self.lay_out_projects(1)
        lines = self.refused("--project", "zzz", "--import", bad, "--no-ledger").splitlines()
        self.assertEqual(lines[0], "no calls match --project zzz")
        self.assertTrue(lines[1].startswith("Projects with calls, latest first: "), lines)
        self.assertTrue(lines[2].startswith("note: 2 lines skipped in bad.jsonl: line 1: "), lines)
        self.assertEqual(len(lines), 3)
        self.assertNotIn("note:", self.refused("--adapter", "claude-code", "--project", "zzz"))

    def test_a_window_with_nothing_in_it_is_still_a_report(self):
        """The filter matches; only the window is empty, so the report is
        printed at zero, as before."""
        self.lay_out_projects(2)
        out = cli("--project", "p1", "--until", "2026-01-01", "--no-ledger")
        self.assertIn("0 API calls", out)
        # Matched only by the ledger, its transcript swept.
        cli("--json")
        os.remove(os.path.join(self.tmp, "projects", "-Users-sam-code-p1", "sess-1.jsonl"))
        self.assertIn("0 API calls", cli("--project", "p1", "--until", "2026-01-01"))
        self.assertIn("no calls match --project p1",
                      self.refused("--project", "p1", "--until", "2026-01-01", "--no-ledger"))

    def test_standard_input_is_read_once_however_often_a_run_looks(self):
        """A filtered run whose window keeps nothing looks again for any call
        its filters keep, and one whose filter keeps nothing scans every log
        for the projects to name. Standard input can be read only once, so
        with --import - each second look found it empty: a filter that
        matched said "no calls match" and exited 1, where the same import
        from a file printed the empty report, and the projects listed left
        out the import's. Without the ledger nothing covered it up."""
        import io
        line = json.dumps(dict(GOOD_IMPORT, project="/Users/sam/code/zeta")).encode() + b"\n"

        def from_stdin(*argv):
            stdin = io.TextIOWrapper(io.BytesIO(line), encoding="utf-8")
            with unittest.mock.patch.object(sys, "stdin", stdin):
                return cli("--import", "-", "--no-ledger", *argv)

        for argv in (("--adapter", "import"), ("--project", "zeta")):
            with self.subTest(argv=argv):
                self.assertIn("0 API calls", from_stdin("--since", "1h", *argv))
        with self.assertRaises(SystemExit) as e:
            from_stdin("--project", "zzz")
        self.assertEqual(str(e.exception.code).splitlines(), [
            "no calls match --project zzz",
            "Projects with calls, latest first: " + tm.project_name("/Users/sam/code/zeta")])

    def test_nothing_anywhere_still_says_where_it_looked(self):
        for argv in ((), ("--project", "zzz"), ("--session", "nosuch"), ("--adapter", "codex")):
            with self.subTest(argv=argv):
                self.assertTrue(self.refused(*argv).startswith("nothing to price. Looked for:"))

    def test_the_import_format_is_linked_not_a_file_the_install_lacks(self):
        import contextlib, io
        url = "https://github.com/Adi-debug-source/tokenmeter/blob/main/docs/import-format.md"
        self.assertEqual(tm.IMPORT_FORMAT_URL, url)
        # The page it links to is in the repository, at the same path.
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(tm.__file__),
                                                    url.split("/blob/main/")[1])))
        buf = io.StringIO()
        with unittest.mock.patch.dict(os.environ, {"COLUMNS": "80"}), as_a_new_run(), \
                contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            tm.main(["--help"])
        help_text = re.sub(r"\x1b\[[0-9;]*m", "", buf.getvalue())
        self.assertIn("  " + url + "\n", help_text)     # whole, on a line of its own
        self.assertIn("linked at the end of", help_text)
        for name, text in (("nothing_found", tm.nothing_found()),
                           ("list_adapters", cli("--list-adapters")), ("help", help_text)):
            with self.subTest(text=name):
                self.assertIn(url, text)
                self.assertEqual(text.count("docs/import-format.md"), text.count(url))


class TestAddToRow(Base):
    def test_every_component_and_every_kind_of_token_is_added(self):
        """Guards add_to_row(), which names each figure it adds instead of
        looping over them: a component added to COMPONENTS, or a kind of
        token price_record() starts to count, that it did not also name
        would be priced and then left out of every total."""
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
    """The report gave each kind of token a row of its own and never their
    sum, so the only token total anyone saw was one counted another way, by
    a tool that adds up every log line. Total tokens are now one definition,
    token_totals(): uncached input, cache writes, cache reads and output."""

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

    def test_three_partial_copies_of_a_streamed_reply_count_once(self):
        """A streamed reply is written once per content block, so one call
        leaves three usage lines; summed line by line they come to 16,172
        tokens, where the call itself is 6,160."""
        self.write("a.jsonl", record("msg_1", out=4, read=5000), record("msg_1", out=8, read=5000),
                   record("msg_1", out=1160, read=5000))
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(tm.token_totals(overall["tokens"])["total"], 6160)
        self.assertEqual(self.headline(self.report()), "  6.2k tokens   1 API call")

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
        """--by and --sessions gave each row its cost and calls but not its
        tokens. Each grouping is checked, not assumed: every row carries its
        total tokens, in one column."""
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

    def test_a_total_reads_as_the_rows_for_each_kind_do(self):
        """999, then 1.0k, 1.00M and 1.00B, as toks() writes the rows for
        each kind."""
        self.assertEqual([tm.toks(n) for n in (999, 1000, 1_000_000, 1_000_000_000)],
                         ["999", "1.0k", "1.00M", "1.00B"])
        for out, shown in ((999, "999"), (1000, "1.0k"), (1_000_000, "1.00M"),
                           (1_000_000_000, "1.00B")):
            with self.subTest(out=out):
                self.write("a.jsonl", record("msg_1", out=out))
                text = self.report()
                self.assertEqual(self.headline(text), f"  {shown} tokens   1 API call")
                self.assertRegex(text, rf"\n    output +{re.escape(shown)} ")


class TestPlainOutput(Base):
    """The report always carried colour codes, so a pipe, a file and Claude
    Code's /tokenmeter, which reads the output as text, got escape sequences
    among the figures. Only a terminal gets colour now; NO_COLOR turns it off,
    FORCE_COLOR or CLICOLOR_FORCE keep it in a pipe, and NO_COLOR wins."""

    COLOUR_VARS = ("NO_COLOR", "FORCE_COLOR", "CLICOLOR_FORCE")

    def report(self, stdout=None, **env):
        """main() with these colour settings alone (the environment running
        the tests may set any of them), printing into stdout, a pipe-like
        StringIO unless a test gives another."""
        import contextlib, io
        self.write("a.jsonl", record("msg_1", out=1000, read=5000))
        clean = {k: v for k, v in os.environ.items() if k not in self.COLOUR_VARS}
        clean.update(env)
        buf = io.StringIO() if stdout is None else stdout
        with unittest.mock.patch.dict(os.environ, clean, clear=True), as_a_new_run():
            with contextlib.redirect_stdout(buf):
                tm.main(["--no-ledger", "--currency", "USD", "--by", "model", "--sessions"])
        return buf.getvalue()

    def test_a_pipe_gets_plain_text(self):
        out = self.report()
        self.assertIn("1 API call", out)
        self.assertNotIn("\x1b", out)
        for var in ("FORCE_COLOR", "CLICOLOR_FORCE"):
            for value in ("", "0"):
                with self.subTest(**{var: value}):
                    self.assertNotIn("\x1b", self.report(**{var: value}))

    def test_a_terminal_gets_colour(self):
        import io

        class Terminal(io.StringIO):
            def isatty(self):
                return True
        self.assertIn("\x1b[1m", self.report(stdout=Terminal()))
        self.assertNotIn("\x1b", self.report(stdout=Terminal(), NO_COLOR="1"))

    def test_force_color_keeps_it_in_a_pipe(self):
        for var in ("FORCE_COLOR", "CLICOLOR_FORCE"):
            with self.subTest(var=var):
                out = self.report(**{var: "1"})
                self.assertIn("\x1b[1m", out)
                # The same report, colour aside.
                self.assertEqual(re.sub(r"\x1b\[[0-9;]*m", "", out), self.report())

    def test_no_color_wins(self):
        self.assertNotIn("\x1b", self.report(NO_COLOR="1", FORCE_COLOR="1"))
        self.assertNotIn("\x1b", self.report(NO_COLOR="1", CLICOLOR_FORCE="1"))
        # Set but empty is not set, as https://no-color.org has it.
        self.assertIn("\x1b[1m", self.report(NO_COLOR="", FORCE_COLOR="1"))

    def test_the_next_run_and_the_functions_have_it_back(self):
        """Blanked for one run, the codes come back with reset_run(), so a
        function called on its own still writes them."""
        import contextlib, io
        self.report()
        self.assertEqual(tm.BOLD, "")
        tm.reset_run()
        self.assertEqual((tm.BOLD, tm.DIM, tm.RESET, tm.CYAN, tm.GREEN, tm.YELLOW),
                         tm.COLOUR_CODES)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            tm.print_report(*tm.collect(tm.transcripts(), ledger=False), "", "all time")
        self.assertIn("\x1b[1m", buf.getvalue())


class TestJson(Base):
    """--json printed the same seven keys whatever was asked: no window, no
    covered line, no notes, and nothing of --by or --sessions, so a script
    had to read the terminal's text for them. The seven keep their values,
    and everything else is added after them."""

    OLD = ["total_usd", "total_display", "currency", "calls", "components", "tokens", "label"]

    def setUp(self):
        super().setUp()
        self.write("sess-a.jsonl", record("a1", ts="2026-09-01T12:00:00.000Z", out=1000, read=5000),
                   record("a2", ts="2026-09-02T12:00:00.000Z", out=2000, w5=3000))
        self.write("sess-b.jsonl", record("b1", ts="2026-09-02T13:00:00.000Z", inp=500, out=300))
        self.write("sess-c.jsonl", record("c1", model="claude-opus-9",
                                          ts="2026-09-03T12:00:00.000Z", out=10))

    def run_json(self, *argv):
        return json.loads(cli("--json", "--no-ledger", *argv))

    def test_the_old_keys_keep_their_values(self):
        got = self.run_json()
        overall, *_ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(list(got)[:len(self.OLD)], self.OLD)
        self.assertEqual(got["total_usd"], round(overall["total"], 6))
        self.assertEqual(got["total_display"], round(overall["total"], 6))
        self.assertEqual(got["currency"], "USD")
        self.assertEqual(got["calls"], 4)
        self.assertEqual(got["components"], {c: round(overall[c], 6) for c in tm.COMPONENTS})
        # The counts it always had, in their order, then total and fresh.
        self.assertEqual({k: got["tokens"][k] for k in overall["tokens"]}, overall["tokens"])
        self.assertEqual(list(got["tokens"]), list(overall["tokens"]) + ["total", "fresh"])
        self.assertEqual(got["label"], "all time")
        for argv in (["--by", "model"], ["--sessions"], ["--by", "day", "--sessions"]):
            with self.subTest(argv=argv):
                more = self.run_json(*argv)
                self.assertEqual({k: more[k] for k in self.OLD}, {k: got[k] for k in self.OLD})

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

    def test_by_sends_the_groups_in_the_terminals_order(self):
        other = os.path.join(self.tmp, "projects", "-other")
        os.makedirs(other)
        with open(os.path.join(other, "sess-d.jsonl"), "w") as f:
            f.write(record("d1", ts="2026-09-04T12:00:00.000Z", out=50000) + "\n")
        _, groups, *_ = tm.collect(tm.transcripts(), ledger=False)
        for by in tm.BY_CHOICES:
            with self.subTest(by=by):
                got = self.run_json("--by", by)
                rows = got["groups"]
                self.assertEqual([r["key"] for r in rows], [k for k, _ in tm.grouped(groups, by)])
                self.assertEqual([r["label"] for r in rows],
                                 [tm.display_name(by, r["key"]) for r in rows])
                self.assertEqual(list(rows[0]),
                                 ["key", "label", "total_usd", "calls", "components", "tokens"])
                self.assertAlmostEqual(sum(r["total_usd"] for r in rows), got["total_usd"],
                                       places=5)
                self.assertEqual(sum(r["calls"] for r in rows), got["calls"])
                for c in tm.COMPONENTS:
                    self.assertAlmostEqual(sum(r["components"][c] for r in rows),
                                           got["components"][c], places=5)
                for k in got["tokens"]:
                    self.assertEqual(sum(r["tokens"][k] for r in rows), got["tokens"][k])
                self.assertNotIn("sessions", got)
        # The same rows, in the same order, as the terminal's table.
        for by in ("project", "model", "day"):
            with self.subTest(terminal=by):
                text = cli("--by", by, "--no-ledger")
                table = text.split(f"by {by}\n", 1)[1].split("\n\n", 1)[0]
                self.assertEqual([line.split()[0] for line in table.splitlines()],
                                 [r["label"] for r in self.run_json("--by", by)["groups"]])
        self.assertEqual([r["label"] for r in self.run_json("--by", "project")["groups"]],
                         ["-other", "-proj"])

    def test_sessions_only_when_asked(self):
        for n in range(22):
            self.write(f"many-{n:02d}.jsonl",
                       record(f"m{n}", ts="2026-09-05T12:00:00.000Z", out=10000 * (n + 1)))
        self.assertNotIn("sessions", self.run_json())
        self.assertNotIn("sessions", self.run_json("--by", "model"))
        got = self.run_json("--sessions")
        self.assertNotIn("groups", got)
        rows = got["sessions"]
        _, groups, meta, _ = tm.collect(tm.transcripts(), ledger=False)
        self.assertEqual(len(rows), tm.SESSIONS_LISTED)
        self.assertEqual([r["id"] for r in rows],
                         [k for k, _ in tm.grouped(groups, "session")[:tm.SESSIONS_LISTED]])
        totals = [r["total_usd"] for r in rows]
        self.assertEqual(totals, sorted(totals, reverse=True))
        first = rows[0]
        self.assertEqual(list(first), ["id", "project", "last", "total_usd", "calls", "tokens"])
        self.assertEqual(first["id"], "many-21")
        self.assertEqual(first["project"], tm.project_name(meta["many-21"]["project"]))
        self.assertEqual(dt.datetime.fromisoformat(first["last"]),
                         dt.datetime(2026, 9, 5, 12, tzinfo=dt.timezone.utc))
        self.assertEqual((first["total_usd"], first["calls"]),
                         (round(groups["session"]["many-21"]["total"], 6), 1))
        self.assertEqual((first["tokens"]["total"], first["tokens"]["fresh"]), (220000, 220000))
        text = cli("--sessions", "--no-ledger")
        for r in rows:
            self.assertIn(r["id"][:8], text)


class TestRunState(Base):
    """A run's options and findings are module globals, and nothing put them
    back between runs in one process: the tests reset thirteen of them by
    hand and missed the rest, and main() reset none."""

    def test_a_run_without_the_ledger_reports_none(self):
        """A collect with ledger=False after one with the ledger printed the
        earlier run's "ledger holds 2, 1 of them no longer in any transcript"
        for a ledger it never read. Run after TestLedger's deletion test, the
        covered line of a test that never used the ledger read that way."""
        self.write("a.jsonl", record("msg_1", out=1000))
        self.write("b.jsonl", record("msg_2", out=2000))
        tm.collect(tm.transcripts(), ledger=True)
        os.remove(os.path.join(self.projects, "a.jsonl"))
        paths = tm.transcripts()
        _, groups, *_ = tm.collect(paths, ledger=True)
        self.assertIn("ledger holds 2, 1 of them no longer in any transcript",
                      tm.covered_span(groups, paths))
        _, groups, *_ = tm.collect(paths, ledger=False)
        self.assertNotIn("ledger", tm.covered_span(groups, paths))
        tm.collect(paths, ledger=True)
        list(tm.iter_events(paths, ledger=False))
        self.assertEqual(tm.LEDGER_STATE, tm.LEDGER_UNUSED)

    def test_reset_run_puts_every_value_back(self):
        """Base.setUp missed LEDGER_STATE, FETCHED_USED and importer.PROBLEMS,
        so one test's ledger figures, looked-up models and skipped import
        lines reached the next. Every value goes back, in the same object,
        because the status line and other scripts import them by name."""
        names = ("_ROOTS", "ADAPTER_ROOTS", "_ONLY", "_IMPORTS", "_OWNER", "_PROJECT",
                 "_SESSION", "_LEDGER", "CURRENT_RATES", "ONLINE_LOOKUP", "DISPLAY",
                 "LEDGER_STATE", "_PRICE_STATE", "LOOKUPS", "FETCHED_USED", "_FX_MEMO")
        same = {name: getattr(tm, name) for name in names}
        for offline, online in (("1", False), ("", True), ("0", True)):
            with self.subTest(offline=offline):
                tm._ROOTS[:] = ["/Users/sam/old-mac/projects"]
                tm.ADAPTER_ROOTS["codex"] = ["/Users/sam/.codex/sessions"]
                tm._ONLY[:] = ["codex"]
                tm._IMPORTS[:] = ["/Users/sam/trial.jsonl"]
                tm._OWNER["/Users/sam/a.jsonl"] = "codex"
                tm._PROJECT[:] = ["app"]
                tm._SESSION[:] = ["abc"]
                tm._LEDGER[:] = ["/Users/sam/ledger.jsonl"]
                tm.CURRENT_RATES.append(True)
                tm.ONLINE_LOOKUP[0] = not online
                tm.DISPLAY.update(code="GBP", symbol="\u00a3", rate=0.5, when="cached", live=False)
                tm.LEDGER_STATE.update(written=1, restored=2, rows=3, used=True)
                tm._PRICE_STATE.update(loaded=True, data={"fetched": {"openai:x": {}}, "misses": {}})
                tm.LOOKUPS.append({"provider": "openai", "model": "x", "found": False})
                tm.FETCHED_USED[("openai", "x")] = "LiteLLM"
                tm._FX_MEMO.append(({"USD": 1.0}, "cached", False))
                tm.importer.PROBLEMS["/Users/sam/trial.jsonl"] = {"skipped": 1, "examples": []}
                tm.importer.STDIN["-"] = b"{}\n"
                tm.codex._STATE["guessed"].add("call")
                tm.codex._STATE["compressed_unread"] = 2
                tm.set_colour(False)
                with unittest.mock.patch.dict(os.environ, {tm.OFFLINE_ENV: offline}):
                    tm.reset_run()
                for name in names:
                    self.assertIs(getattr(tm, name), same[name], name)
                for box in (tm._ROOTS, tm.ADAPTER_ROOTS, tm._ONLY, tm._IMPORTS, tm._OWNER,
                            tm._PROJECT, tm._SESSION, tm._LEDGER, tm.CURRENT_RATES, tm.LOOKUPS,
                            tm.FETCHED_USED, tm._FX_MEMO, tm.importer.PROBLEMS,
                            tm.importer.STDIN):
                    self.assertFalse(box, box)
                self.assertEqual(tm.ONLINE_LOOKUP, [online])
                self.assertEqual(tm.DISPLAY, {"code": "USD", "symbol": "$", "rate": 1.0,
                                              "when": "", "live": True})
                self.assertEqual(tm.LEDGER_STATE, {"written": 0, "restored": 0, "rows": 0,
                                                   "used": False})
                self.assertEqual(tm._PRICE_STATE, {"loaded": False,
                                                   "data": {"fetched": {}, "misses": {}}})
                self.assertEqual(tm.codex._STATE, {"guessed": set(), "compressed_unread": 0,
                                                   "compressed_damaged": 0})
                self.assertEqual((tm.BOLD, tm.DIM, tm.RESET, tm.CYAN, tm.GREEN, tm.YELLOW),
                                 tm.COLOUR_CODES)

    def test_each_command_line_run_starts_afresh(self):
        """main() set these only from the options it was given, so in one
        process a run's --import and --session carried on into the next, and
        the tests' cli() cleared them by hand."""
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
    """An import line whose model was claude-x ESC ]0;PWNED BEL ESC [31m
    retitled the terminal and turned the report red: names read from a log,
    an import file or a provider's page reached the terminal with their
    control characters. They are stripped where the names come in, so the
    terminal, --json and the dashboard carry the same printable name; the
    report's own colours, and a name in any script, are untouched."""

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

    def test_a_name_cannot_turn_the_figures_after_it_around(self):
        """printable() removed C0 and C1 controls but not Unicode's direction
        overrides and isolates: a model named "x" + U+202E showed every figure
        after it on its line right to left, in a terminal that applies them."""
        self.assertEqual(tm.printable("a\u202eb\u2066c\u200fd\u061ce"), "abcde")

    def test_names_from_an_import_are_printable_everywhere(self):
        trial = os.path.join(self.tmp, "trial.jsonl")
        lines = [dict(GOOD_IMPORT, id="e1", model="gpt-6-sol\x1b]0;PWNED\x07\x1b[31m",
                      project="/Users/sam/café\x9b2J", session="s\x1b[2Jone"),
                 dict(GOOD_IMPORT, id="e2", provider="acme\x1b[5m", model="acme-1\x7f"),
                 dict(GOOD_IMPORT, id="e3", project="/Users/sam/日本語 app", session="two")]
        with open(trial, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(l) + "\n" for l in lines))
        for by in tm.BY_CHOICES:
            for colour in (False, True):
                with self.subTest(by=by, colour=colour):
                    out = self.raw("--import", trial, "--no-ledger", "--by", by, "--sessions",
                                   colour=colour)
                    self.assert_printable(out, colour)
        out = self.raw("--import", trial, "--no-ledger", "--by", "project")
        self.assertIn("/Users/sam/café2J", out)
        self.assertIn("/Users/sam/日本語 app", out)
        self.assertIn("gpt-6-sol]0;PWNED[31m", self.raw("--import", trial, "--no-ledger", "--by", "model"))
        self.assertIn("acme[5m", self.raw("--import", trial, "--no-ledger", "--by", "provider"))
        # --json, --summary-json and the dashboard carry the same names.
        for argv in (["--json", "--by", "model"], ["--json", "--sessions"], ["--summary-json"]):
            with self.subTest(argv=argv):
                text = self.raw("--import", trial, "--no-ledger", *argv)
                self.assertNotRegex(json.dumps(json.loads(text), ensure_ascii=False), self.CONTROL)
        page = os.path.join(self.tmp, "dash.html")
        cli("--html", page, "--no-open", "--no-ledger", "--import", trial)
        html = slurp(page, encoding="utf-8")
        self.assertNotRegex(json.dumps(payload_of(html), ensure_ascii=False), self.CONTROL)
        self.assertIn("gpt-6-sol]0;PWNED[31m", html)
        self.assertIn("日本語 app", html)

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

    def test_a_pages_model_ids_are_printable(self):
        import contextlib, io, types
        table = types.SimpleNamespace(
            NAME="Alphaco", SOURCE="https://pricing.example/alpha", MEASURED=False,
            VERIFIED_ON=(dt.date.today() - dt.timedelta(days=10)).isoformat(),
            CACHE_WRITE_5M_MULT=1.25, CACHE_WRITE_1H_MULT=2.0, SNAPSHOT=r"-\d{8}$", RETIRED={},
            PRICES={"alpha-big": [{"from": "", "in": 3, "out": 15, "cache_read_mult": 0.1,
                                   "fast": None}]})
        table.page_rates = lambda fetch, tables, want=None: (
            {"alpha-big": {"in": 3, "out": 15, "cached": 0.3}}, ["alpha-new\x1b]0;PWNED\x07"])

        def note():
            tm._PRICE_STATE["loaded"] = False
            return " ".join(t for _, t in tm.report_notes({"provider": {"alpha": {}}}, []))

        with unittest.mock.patch.dict(tm.TABLES, {"alpha": table}, clear=True):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                tm.check_prices(fetch=lambda url: "")
            self.assert_printable(buf.getvalue(), colour=True)
            self.assertIn("alpha-new]0;PWNED", buf.getvalue())
            self.assertIn("lists alpha-new]0;PWNED, which the table lacks", note())
            self.assertNotRegex(note(), self.CONTROL)
            # A state saved before the ids were cleaned.
            with open(tm.PRICE_CACHE) as f:
                saved = json.load(f)
            saved[tm.DAILY_CHECK_KEY]["alpha"]["unlisted"] = ["alpha-old\x1b[31m\x9b"]
            with open(tm.PRICE_CACHE, "w") as f:
                json.dump(saved, f)
            self.assertIn("lists alpha-old[31m, which the table lacks", note())
            # A failure's own words, which can carry a server's text.
            table.page_rates = unittest.mock.Mock(side_effect=ValueError("bad\x1b]0;PWNED\x07"))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                tm.check_prices(fetch=lambda url: "")
            self.assert_printable(buf.getvalue(), colour=True)
            self.assertIn("ValueError: bad]0;PWNED", buf.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
