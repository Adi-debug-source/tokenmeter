"""The ledger and de-duplication: each call counted once, kept after its
transcript is swept, never rewritten, and never lost by a rebuild.
"""

import datetime as dt
import json
import os
import stat
import unittest

from helpers import GOOD_IMPORT, Base, cli, cost_of, noon, record, slurp, tm, usage


class TestDeduplication(Base):
    def test_same_call_in_two_files_counts_once(self):
        """Resuming a session copies earlier messages into a new transcript."""
        self.write("a.jsonl", record("msg_1", out=100))
        self.write("b.jsonl", record("msg_1", out=100))
        evs = list(tm.iter_events(tm.transcripts(), ledger=False))
        self.assertEqual(len(evs), 1)

    def test_streaming_partials_take_the_complete_copy(self):
        """Keeping the first copy priced a finished answer at four tokens in."""
        self.write("a.jsonl",
                   record("msg_1", out=4),
                   record("msg_1", out=4),
                   record("msg_1", out=1160))
        evs = list(tm.iter_events(tm.transcripts(), ledger=False))
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0]["cost"]["_tokens"]["output"], 1160)

    def test_attribution_does_not_depend_on_the_order_files_are_read(self):
        """merge() kept the first sighting's time, session and project, and Claude Code's files
        arrive in whatever order the filesystem lists them, so a call copied into a resumed session
        was filed under either session depending on the machine."""
        early = self.write("sess-a.jsonl", record("msg_1", ts="2026-09-01T12:00:00.000Z", out=4))
        fork = os.path.join(self.tmp, "projects", "-fork")
        os.makedirs(fork)
        late = os.path.join(fork, "sess-b.jsonl")
        with open(late, "w") as f:
            f.write(record("msg_1", ts="2026-09-03T08:00:00.000Z", out=1160) + "\n")
        for order in ([early, late], [late, early]):
            with self.subTest(first=os.path.basename(order[0])):
                ev = tm.scan_transcripts(order)["msg_1"]
                self.assertEqual(ev["session"], "sess-a")
                self.assertEqual(ev["project"], "-proj")
                self.assertEqual(ev["when"], dt.datetime(2026, 9, 1, 12, tzinfo=dt.timezone.utc))
                # The complete usage block still wins, wherever it was written.
                self.assertEqual(ev["_usage"]["output_tokens"], 1160)
                _, groups, *_ = tm.collect(order, ledger=False)
                self.assertEqual(set(groups["session"]), {"sess-a"})

    def test_a_resumed_sessions_copies_stay_with_the_session_that_made_them(self):
        """A resumed session copies the calls of the one it resumes, with their timestamps, so
        every copy ties on time."""
        first, second = "2026-09-01T12:00:00.000Z", "2026-09-01T12:05:00.000Z"
        # sess-b made msg_1 and msg_2; sess-a, which sorts first, resumed it
        # the next day and made msg_3.
        original = self.write("sess-b.jsonl", record("msg_1", ts=first, out=10),
                              record("msg_2", ts=second, out=10))
        resumed = self.write("sess-a.jsonl", record("msg_1", ts=first, out=10),
                             record("msg_2", ts=second, out=10),
                             record("msg_3", ts="2026-09-02T09:00:00.000Z", out=10))
        for order in ([original, resumed], [resumed, original]):
            with self.subTest(first=os.path.basename(order[0])):
                best = tm.scan_transcripts(order)
                self.assertEqual({k: ev["session"] for k, ev in best.items()},
                                 {"msg_1": "sess-b", "msg_2": "sess-b", "msg_3": "sess-a"})
                _, groups, *_ = tm.collect(order, ledger=False)
                self.assertEqual(groups["session"]["sess-b"]["calls"], 2)
                self.assertEqual(groups["session"]["sess-a"]["calls"], 1)

    def test_a_tie_the_transcripts_cannot_settle_goes_to_the_same_copy_whatever_the_order(self):
        """Copies made at the same moment in transcripts that end at the same moment, so nothing
        says which came first: the copy whose project and session sort first keeps the call, read
        in any order, rather than the first copy read."""
        same = "2026-09-01T12:00:00.000Z"
        a = self.write("sess-a.jsonl", record("msg_1", ts=same, out=10))
        b = self.write("sess-b.jsonl", record("msg_1", ts=same, out=10))
        other = os.path.join(self.tmp, "projects", "-aaa")
        os.makedirs(other)
        c = os.path.join(other, "sess-c.jsonl")
        with open(c, "w") as f:
            f.write(record("msg_1", ts=same, out=10) + "\n")
        for order in ([a, b], [b, a]):
            with self.subTest(first=os.path.basename(order[0])):
                self.assertEqual(tm.scan_transcripts(order)["msg_1"]["session"], "sess-a")
        # The project sorts before the session.
        for order in ([a, b, c], [c, b, a], [b, c, a]):
            with self.subTest(order=[os.path.basename(p) for p in order]):
                ev = tm.scan_transcripts(order)["msg_1"]
                self.assertEqual((ev["project"], ev["session"]), ("-aaa", "sess-c"))

    def test_synthetic_records_are_not_billed(self):
        self.write("a.jsonl", record("msg_1", model="<synthetic>", out=500))
        self.assertEqual(list(tm.iter_events(tm.transcripts(), ledger=False)), [])

    def test_subagent_transcripts_are_counted(self):
        """A */*.jsonl glob silently dropped every subagent's tokens."""
        sub = os.path.join(self.projects, "sess", "subagents")
        os.makedirs(sub)
        with open(os.path.join(sub, "agent-x.jsonl"), "w") as f:
            f.write(record("msg_sub", out=50) + "\n")
        self.assertEqual(len(list(tm.iter_events(tm.transcripts(), ledger=False))), 1)

    def test_a_dated_copy_beats_an_undated_one(self):
        b = self.write("sess-b.jsonl", record("msg_1", ts="2026-09-01T12:00:00.000Z", out=10))
        line = json.loads(record("msg_1", out=10))
        del line["timestamp"]
        undated = self.write("sess-a.jsonl", json.dumps(line))
        for order in ([undated, b], [b, undated]):
            with self.subTest(first=os.path.basename(order[0])):
                self.assertEqual(tm.scan_transcripts(order)["msg_1"]["session"], "sess-b")


class TestLedger(Base):
    def test_row_round_trips(self):
        u = usage(inp=2, out=1160, read=44115, w1=1854, think=500, searches=3)
        when = dt.datetime(2026, 9, 1, 12, tzinfo=dt.timezone.utc)
        row = tm.usage_to_row("msg_1", when, "claude-opus-5", "-proj", "sess", u)
        back = tm.row_to_usage(row)
        a = tm.price_record("claude-opus-5", u)
        b = tm.price_record("claude-opus-5", back)
        for k in tm.COMPONENTS:
            self.assertAlmostEqual(a[k], b[k], places=12, msg=k)

    def test_survives_transcript_deletion(self):
        """The whole point: an all time that outlives cleanupPeriodDays."""
        self.write("a.jsonl", record("msg_1", out=1000))
        self.write("b.jsonl", record("msg_2", out=2000))
        before = sum(sum(e["cost"][k] for k in tm.COMPONENTS)
                     for e in tm.iter_events(tm.transcripts()))
        os.remove(os.path.join(self.projects, "a.jsonl"))
        after = sum(sum(e["cost"][k] for k in tm.COMPONENTS)
                    for e in tm.iter_events(tm.transcripts()))
        self.assertAlmostEqual(before, after, places=12)
        without = sum(sum(e["cost"][k] for k in tm.COMPONENTS)
                      for e in tm.iter_events(tm.transcripts(), ledger=False))
        self.assertLess(without, before)

    def test_append_only_never_rewrites(self):
        """It is versioned in git; a rewrite puts the file in every diff."""
        self.write("a.jsonl", record("msg_1", out=100))
        list(tm.iter_events(tm.transcripts()))
        first = slurp(self.ledger)
        self.write("b.jsonl", record("msg_2", out=200))
        list(tm.iter_events(tm.transcripts()))
        second = slurp(self.ledger)
        self.assertTrue(second.startswith(first), "existing lines were rewritten")

    def test_a_damaged_line_does_not_lose_the_history(self):
        self.write("a.jsonl", record("msg_1", out=100))
        list(tm.iter_events(tm.transcripts()))
        with open(self.ledger, "a") as f:
            f.write("this is not json\n")
        self.assertEqual(len(tm.read_ledger(self.ledger)), 1)

    def test_a_row_of_the_wrong_shape_does_not_end_every_report(self):
        """read_ledger() skipped a line that was not JSON but trusted the shape of one that was: a
        line that was a list, an id that was a list, or a count that was text or null ended every
        report, the menu bar's included, in a traceback until the line was removed by hand."""
        self.write("a.jsonl", record("msg_1", out=100))
        list(tm.iter_events(tm.transcripts()))
        with open(self.ledger, "a") as f:
            for bad in ([1], "x", {"i": ["m"], "o": 1}, {"i": "msg_2", "o": None},
                        {"i": "msg_3", "in": "lots"}, {"i": "msg_4", "th": "x"},
                        {"i": "msg_5", "o": True}, {"i": "msg_6", "o": 1e999}):
                f.write(json.dumps(bad) + "\n")
        self.assertEqual(set(tm.read_ledger(self.ledger)), {"msg_1"})
        self.assertEqual(sum(1 for _ in tm.iter_events(tm.transcripts())), 1)

    def test_a_price_cache_that_is_not_an_object_is_started_afresh(self):
        """A .fetched_prices.json holding [] is valid JSON, so it was taken as the cache, and
        data.setdefault() raised AttributeError in every report with a call to price."""
        for text in ("[]", "7", '"x"', "null", '{"fetched": [], "misses": 3}'):
            with open(tm.PRICE_CACHE, "w") as f:
                f.write(text)
            tm._PRICE_STATE["loaded"] = False
            tm._PRICE_STATE["data"] = {"fetched": {}, "misses": {}}
            cache = tm._price_cache()
            self.assertEqual((cache["fetched"], cache["misses"]), ({}, {}), text)

    def test_a_bigger_copy_supersedes(self):
        tm.append_ledger([tm.usage_to_row("m", None, "claude-opus-5", "p", "s", usage(out=4))])
        tm.append_ledger([tm.usage_to_row("m", None, "claude-opus-5", "p", "s", usage(out=1160))])
        got = tm.read_ledger(self.ledger)
        self.assertEqual(got["m"]["o"], 1160)


class TestCacheWrites(Base):
    """A usage block's cache writes were read three ways: price_record() took the lifetime
    breakdown, else the total when both parts were zero; usage_to_row() the breakdown, else the
    total only when it was missing; and usage_size() the total first."""

    BLOCKS = (
        # A zero breakdown beside a total: charged, but stored as nothing.
        ({"input_tokens": 10, "output_tokens": 20, "cache_creation_input_tokens": 1000,
          "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 0}},
         (1000, 0)),
        # A breakdown short of the total: the breakdown is what was billed.
        ({"input_tokens": 10, "output_tokens": 20, "cache_creation_input_tokens": 1000,
          "cache_creation": {"ephemeral_5m_input_tokens": 300, "ephemeral_1h_input_tokens": 200}},
         (300, 200)),
        # The total alone, as older records send it.
        ({"input_tokens": 10, "output_tokens": 20, "cache_creation_input_tokens": 1000},
         (1000, 0)),
    )

    def test_pricing_the_ledger_and_sizing_read_writes_alike(self):
        for u, (w5, w1) in self.BLOCKS:
            with self.subTest(usage=u):
                self.assertEqual(tm.cache_writes(u), (w5, w1))
                c = tm.price_record("claude-opus-5", u)
                self.assertEqual(c["_tokens"]["cache_write"], w5 + w1)
                self.assertAlmostEqual(c["cache_write"], (w5 * 1.25 + w1 * 2.0) * 5.0 / 1e6, places=12)
                row = tm.usage_to_row("m", None, "claude-opus-5", "p", "s", u)
                self.assertEqual((row.get("w5", 0), row.get("w1", 0)), (w5, w1))
                self.assertEqual(tm.usage_size(u), tm.row_size(row))

    def test_a_call_is_written_to_the_ledger_once(self):
        for i, (u, _) in enumerate(self.BLOCKS):
            self.write(f"s{i}.jsonl", json.dumps(
                {"type": "assistant", "timestamp": "2026-09-01T12:00:00.000Z", "uuid": f"m{i}",
                 "requestId": f"m{i}", "cwd": "/tmp",
                 "message": {"id": f"m{i}", "model": "claude-opus-5", "usage": u}}))
        for _ in range(3):
            tm.collect(tm.transcripts(), ledger=True)
        self.assertEqual(len(slurp(self.ledger).splitlines()), len(self.BLOCKS))


class TestFiltersReachTheLedger(Base):
    """Calls restored from the ledger have no file, so a filter applied only to
    files let them all back in: a one-session report with the ledger on showed
    the whole history, $1,079 where the session had cost $95."""

    def setUp(self):
        super().setUp()
        other = os.path.join(self.tmp, "projects", "-other")
        os.makedirs(other)
        self.write("sess-a.jsonl", record("msg_a", out=1000))
        with open(os.path.join(other, "sess-b.jsonl"), "w") as f:
            f.write(record("msg_b", out=5000) + "\n")
        tm.collect(tm.transcripts(), ledger=True)          # both now in the ledger

    def test_a_session_report_is_that_session_only(self):
        tm._SESSION[:] = ["sess-a"]
        try:
            overall, *_ = tm.collect(tm.transcripts(session="sess-a"), ledger=True)
        finally:
            tm._SESSION.clear()
        self.assertEqual(overall["calls"], 1)
        self.assertEqual(overall["tokens"]["output"], 1000)

    def test_an_adapter_report_is_that_adapter_only(self):
        tm._ONLY[:] = ["codex"]
        overall, *_ = tm.collect(tm.transcripts(), ledger=True)
        self.assertEqual(overall["calls"], 0)

    def test_a_project_report_is_that_project_only(self):
        tm._PROJECT[:] = ["other"]
        try:
            overall, *_ = tm.collect(tm.transcripts(project="other"), ledger=True)
        finally:
            tm._PROJECT.clear()
        self.assertEqual(overall["tokens"]["output"], 5000)


class TestTheRestoredCount(Base):
    """A --project alpha run said "ledger holds 5, 3 of them no longer in any
    transcript", and all three were in the other project's transcript, on
    disk: a filtered run never reads the other logs, so it cannot know."""

    def setUp(self):
        super().setUp()
        for project, session, mids in (("-alpha", "sess-a", ("a1", "a2")),
                                       ("-beta", "sess-b", ("b1", "b2", "b3"))):
            folder = os.path.join(self.tmp, "projects", project)
            os.makedirs(folder)
            with open(os.path.join(folder, session + ".jsonl"), "w") as f:
                f.write("".join(record(m, out=100) + "\n" for m in mids))
        cli("--json")                                      # every call now in the ledger

    def covered(self, *argv):
        lines = [line for line in cli(*argv).splitlines() if "ledger holds" in line]
        self.assertEqual(len(lines), 1, lines)
        return lines[0]

    def test_a_filtered_run_does_not_call_unread_logs_gone(self):
        trial = os.path.join(self.tmp, "trial.jsonl")
        with open(trial, "w") as f:
            f.write(json.dumps(GOOD_IMPORT) + "\n")
        for flags in (["--project", "alpha"], ["--session", "sess-a"],
                      ["--adapter", "import", "--import", trial]):
            with self.subTest(flags=flags):
                line = self.covered(*flags)
                self.assertIn("ledger holds", line)
                self.assertNotIn("no longer in any transcript", line)

    def test_a_run_that_reads_every_log_still_counts_them(self):
        os.remove(os.path.join(self.tmp, "projects", "-beta", "sess-b.jsonl"))
        self.assertIn("ledger holds 5, 3 of them no longer in any transcript", self.covered())
        # A time window still reads every log, so its count stands.
        self.assertIn("ledger holds 5, 3 of them no longer in any transcript",
                      self.covered("--since", "2026-08-01"))


class TestKeptAndOnDisk(Base):
    """Deleting a session deletes its transcript, so a total read from the transcripts goes
    down."""

    def setUp(self):
        super().setUp()
        # At local noon, so --since and --until, which read a date as local
        # midnight, split them the same way in every time zone.
        self.write("sess-a.jsonl", record("a1", ts=noon("2026-09-01").isoformat(), out=1000,
                                          read=4000))
        self.write("sess-b.jsonl",
                   record("b1", ts=noon("2026-09-02").isoformat(), out=2000, read=8000),
                   record("b2", ts=noon("2026-09-03").isoformat(), out=500, read=1500))
        self.before = cli()                               # every call now in the ledger
        os.remove(os.path.join(self.projects, "sess-b.jsonl"))

    @staticmethod
    def line(text, start):
        found = [ln.strip() for ln in text.splitlines() if ln.strip().startswith(start)]
        return found[0] if found else None

    def test_a_deleted_session_is_kept_and_no_longer_on_disk(self):
        """A ledger row with no transcript counts as kept and as ledger only, never as on disk."""
        self.assertEqual(self.line(self.before, "kept by"),
                         "kept by the ledger 17.0k · on disk now 17.0k")
        after = cli()
        self.assertEqual(self.line(after, "kept by"),
                         "kept by the ledger 17.0k · on disk now 5.0k"
                         " · 12.0k from 1 session whose transcripts are gone")
        self.assertEqual(self.line(after, "17.0k tokens"), "17.0k tokens   3 API calls")
        overall, groups, *_ = tm.collect(tm.transcripts(), ledger=True)
        self.assertEqual(tm.kept_and_on_disk(overall, groups),
                         {"kept": 17000, "on_disk": 5000, "ledger_only": 12000, "sessions": 1})

    def test_json_sends_the_same_split(self):
        got = json.loads(cli("--json"))
        self.assertEqual((got["tokens"]["total"], got["tokens_on_disk"], got["tokens_ledger_only"]),
                         (17000, 5000, 12000))
        got = json.loads(cli("--json", "--no-ledger"))
        self.assertEqual((got["tokens"]["total"], got["tokens_on_disk"], got["tokens_ledger_only"]),
                         (5000, 5000, 0))
        # Added after every key that was there before, the groups and sessions too.
        got = json.loads(cli("--json", "--by", "model", "--sessions"))
        self.assertEqual(list(got)[-4:], ["groups", "sessions", "tokens_on_disk", "tokens_ledger_only"])


class TestRebuildLedger(Base):
    """--rebuild-ledger --project alpha rebuilt a five-call ledger from the two calls that project
    could see, and the same command again overwrote .old, the only copy left of the other three."""

    def setUp(self):
        super().setUp()
        other = os.path.join(self.tmp, "projects", "-other")
        os.makedirs(other)
        self.write("sess-a.jsonl", record("msg_a", out=1000))
        with open(os.path.join(other, "sess-b.jsonl"), "w") as f:
            f.write(record("msg_b", out=5000) + "\n")
        tm.collect(tm.transcripts(), ledger=True)          # both now in the ledger

    def leftovers(self):
        """Every file a rebuild leaves beside the ledger, the ledger aside."""
        return sorted(f for f in os.listdir(self.tmp) if f.startswith("ledger.jsonl."))

    def test_a_filtered_rebuild_is_refused_and_touches_nothing(self):
        """A rebuild from a filtered run replaced the whole ledger with the
        part of it that run could see."""
        before = slurp(self.ledger, mode="rb")
        for flags in (["--project", "proj"], ["--session", "sess-a"],
                      ["--adapter", "claude-code"], ["--since", "7d"],
                      ["--until", "2026-10-01"], ["--period", "today"], ["--no-ledger"]):
            with self.subTest(flags=flags):
                with self.assertRaises(SystemExit) as e:
                    cli("--rebuild-ledger", *flags)
                self.assertIn(f"run it without {flags[0]}", str(e.exception.code))
                self.assertEqual(slurp(self.ledger, mode="rb"), before)
                self.assertEqual(self.leftovers(), [])

    def test_every_backup_is_kept(self):
        """A second rebuild overwrote the first one's .old."""
        first = slurp(self.ledger)
        cli("--rebuild-ledger")
        self.assertEqual(self.leftovers(), ["ledger.jsonl.old"])
        self.assertEqual(slurp(self.ledger + ".old"), first)
        self.write("sess-c.jsonl", record("msg_c", out=200))
        tm.collect(tm.transcripts(), ledger=True)
        second = slurp(self.ledger)
        self.assertNotEqual(second, first)
        cli("--rebuild-ledger")
        cli("--rebuild-ledger")                            # often within the same second
        names = self.leftovers()
        self.assertEqual(len(names), 3, names)
        self.assertEqual(names[0], "ledger.jsonl.old")
        self.assertEqual(slurp(self.ledger + ".old"), first)
        self.assertEqual(slurp(os.path.join(self.tmp, names[1])), second)
        for name in names[1:]:
            self.assertRegex(name, r"^ledger\.jsonl\.old-\d{8}-\d{6}(-\d+)?$")
        self.assertEqual(len(tm.read_ledger(self.ledger)), 3)

    def test_the_message_counts_and_names_what_was_lost(self):
        """It said "1 calls from 1 transcripts", printed the backup's full path
        with the username in it, and never said that lost imported calls come
        back by passing the same --import files again."""
        from unittest import mock
        trial = os.path.join(self.tmp, "trial.jsonl")
        with open(trial, "w") as f:
            f.write(json.dumps(GOOD_IMPORT) + "\n")
        cli("--import", trial)                             # now in the ledger too
        os.remove(os.path.join(self.projects, "sess-a.jsonl"))
        with mock.patch.dict(os.environ, {"HOME": self.tmp}):
            out = cli("--rebuild-ledger")
        self.assertIn("ledger rebuilt: 1 call from 1 transcript\n", out)
        self.assertIn("previous ledger held 3 calls, kept at ~/ledger.jsonl.old\n", out)
        self.assertIn("2 calls were in the old ledger and in no transcript.", out)
        self.assertIn("Restore from ~/ledger.jsonl.old to get them back.", out)
        self.assertIn("1 of them was imported: rebuild with the same --import files", out)


class TestLedgerProviders(Base):
    def test_rows_written_before_providers_existed_still_price_as_anthropic(self):
        """An old ledger has no pv or a field. Every row in it is Claude Code."""
        old = {"i": "msg_old", "t": "2026-08-01T12:00:00Z", "m": "claude-opus-5",
               "p": "-proj", "c": "sess", "in": 10, "o": 1000, "r": 50000}
        with open(self.ledger, "w") as f:
            f.write(json.dumps(old) + "\n")
        evs = list(tm.iter_events([], ledger=True))
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0]["provider"], "anthropic")
        self.assertEqual(evs[0]["source"], "claude-code")
        want = tm.price_record("claude-opus-5", usage(inp=10, out=1000, read=50000))
        self.assertAlmostEqual(cost_of(evs[0]["cost"]), cost_of(want), places=12)

    def test_a_row_whose_names_are_not_text_is_left_out(self):
        """A transcript line whose model was a number, or whose project or session was an object,
        reached the ledger before it ended the run, so every report after that ended in the same
        traceback."""
        good = {"i": "msg_ok", "t": "2026-08-01T12:00:00Z", "m": "claude-opus-5",
                "p": "-proj", "c": "sess", "o": 1000}
        bad = [dict(good, i="msg_m", m=5), dict(good, i="msg_p", p={"a": 1}),
               dict(good, i="msg_c", c=["s"]), dict(good, i="msg_pv", pv=7)]
        with open(self.ledger, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in [good] + bad))
        self.assertEqual(json.loads(cli("--json"))["calls"], 1)
        self.assertIn("1 API call", cli("--sessions", "--by", "project"))
        # Clean names come through exactly as they were written.
        evs = list(tm.iter_events([], ledger=True))
        self.assertEqual((evs[0]["model"], evs[0]["project"], evs[0]["session"]),
                         ("claude-opus-5", "-proj", "sess"))

    def test_claude_code_rows_keep_their_old_shape(self):
        """No new keys on a Claude Code row, so an existing ledger's diffs stay the same."""
        row = tm.usage_to_row("m", None, "claude-opus-5", "p", "s", usage(inp=5))
        self.assertNotIn("pv", row)
        self.assertNotIn("a", row)


class TestPrivateFiles(Base):
    """The ledger, the new one a rebuild writes and the backup it keeps were created with the
    process's umask, 0644 on a Mac, so any other account on it could read every project, session
    and token count."""

    def setUp(self):
        super().setUp()
        self.addCleanup(os.umask, os.umask(0o022))

    def mode(self, path):
        return stat.S_IMODE(os.stat(path).st_mode)

    def test_a_new_ledger_is_the_owners_alone(self):
        self.write("a.jsonl", record("msg_1", out=1000))
        tm.collect(tm.transcripts(), ledger=True)
        self.assertEqual(self.mode(self.ledger), 0o600)

    def test_a_readable_ledger_is_tightened_by_the_next_append(self):
        self.write("a.jsonl", record("msg_1", out=1000))
        tm.collect(tm.transcripts(), ledger=True)
        os.chmod(self.ledger, 0o644)
        self.write("b.jsonl", record("msg_2", out=1000))
        tm.collect(tm.transcripts(), ledger=True)
        self.assertEqual(len(tm.read_ledger(self.ledger)), 2)
        self.assertEqual(self.mode(self.ledger), 0o600)

    def test_a_rebuild_leaves_the_ledger_and_its_backup_private(self):
        self.write("a.jsonl", record("msg_1", out=1000))
        tm.collect(tm.transcripts(), ledger=True)
        os.chmod(self.ledger, 0o644)
        cli("--rebuild-ledger")
        self.assertEqual(self.mode(self.ledger), 0o600)
        self.assertEqual(self.mode(self.ledger + ".old"), 0o600)


if __name__ == "__main__":
    unittest.main(verbosity=2)
