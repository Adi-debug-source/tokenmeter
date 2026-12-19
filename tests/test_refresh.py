"""The menu bar's refresh: --summary-json from the saved settled tally, held to
the full count of every log and the whole ledger that the reports still make.
"""

import json
import math
import os
import random
import time
import unittest
import unittest.mock

from helpers import Base, cli, lay_out_three_harnesses, record, slurp, tm, usage

DAY = 86400


class Refreshes(Base):
    def setUp(self):
        super().setUp()
        self.n = 0

    def old(self, path, days=3):
        """Put a file's last write back, past SETTLE_HOURS."""
        then = time.time() - days * DAY
        os.utime(path, (then, then))
        return path

    def more(self, path, *lines):
        with open(path, "a") as f:
            f.write("\n".join(lines) + "\n")

    def refresh(self):
        """(--summary-json as a new process prints it, whether every log was
        counted again)."""
        with unittest.mock.patch.object(tm, "_recount", side_effect=tm._recount) as full:
            return json.loads(cli("--summary-json")), bool(full.called)

    def full_count(self):
        """The same answer from collect(), which every report uses."""
        with unittest.mock.patch.object(tm, "settled_tally",
                                        lambda paths: tm.collect_views(paths, split=False)[0]):
            return json.loads(cli("--summary-json"))

    def same(self, got, want, at=""):
        """Equal, but for the last digits of a float."""
        if isinstance(want, dict):
            self.assertEqual(set(got), set(want), at)
            for k in want:
                if k != "generated":
                    self.same(got[k], want[k], f"{at}/{k}")
        elif isinstance(want, list):
            self.assertEqual(len(got), len(want), at)
            for i, pair in enumerate(zip(got, want)):
                self.same(*pair, f"{at}/{i}")
        elif isinstance(want, float):
            self.assertTrue(math.isclose(got, want, rel_tol=1e-12, abs_tol=1e-12), f"{at}: {got} {want}")
        else:
            self.assertEqual(got, want, at)

    def check(self, counted_again):
        got, full = self.refresh()
        self.same(got, self.full_count())
        self.assertEqual(full, counted_again, "counted every log again" if full else "used the saved tally")
        return got

    def settle(self):
        """Refresh until the saved tally is in use, which takes two full
        counts at most: the first can still be writing settled calls to the
        ledger."""
        for _ in range(3):
            if not self.refresh()[1]:
                return
        self.fail("the saved tally is never used")

    def history(self):
        """Settled and open transcripts, a call only the ledger holds, and one
        of everything a tally keeps apart."""
        gone = self.write("gone.jsonl", record("msg_gone", ts="2026-08-01T12:00:00Z", out=700))
        self.refresh()
        os.remove(gone)
        self.a = self.old(self.write(
            "a.jsonl", record("msg_a1", inp=100, out=4, read=9000, w1=300),
            record("msg_a1", inp=100, out=800, read=9000, w1=300),
            record("msg_a2", model="claude-sonnet-5-5", ts="2026-11-30T23:30:00Z", out=50, searches=2),
            record("msg_a3", model="claude-opus-9", out=60), record("msg_a4", ts="", out=70, speed="fast"),
            json.dumps({"type": "assistant", "message": {"id": "x", "model": 5, "usage": usage(out=1)}})))
        self.b = self.old(self.write("b.jsonl", record("msg_b1", out=10), record("msg_b2", w5=500, think=3)))
        self.live = self.write("live.jsonl", record("msg_l1", out=20))


class TestSettledTally(Refreshes):
    def test_a_refresh_gives_the_full_counts_figures(self):
        """Every refresh merged, priced and added up the whole history again:
        8 seconds and 800 MB every 90 seconds on 150,000 calls. One that
        starts from the saved tally must give every figure, note and count a
        full count gives, as the session in use grows, a reply is completed,
        a session starts and an open one is deleted."""
        self.history()
        self.settle()
        before = self.check(counted_again=False)
        self.more(self.live, record("msg_l2", out=3))
        self.check(counted_again=False)
        self.more(self.live, record("msg_l2", out=900, read=50))
        grown = self.check(counted_again=False)
        self.assertEqual(grown["all"]["calls"], before["all"]["calls"] + 1)
        self.assertGreater(grown["all"]["total"], before["all"]["total"])
        new = self.write("new.jsonl", record("msg_n1", model="claude-haiku-5-5", inp=5000, out=5))
        self.check(counted_again=False)
        os.remove(new)
        self.check(counted_again=False)
        rows = [json.loads(line) for line in slurp(self.ledger).splitlines()]
        self.assertEqual(max(r["o"] for r in rows if r["i"] == "msg_l2"), 900)

    def test_a_change_to_what_is_settled_is_counted_in_full(self):
        """Guards a settled call's old figures staying in the totals: each of
        these changes what the saved tally was made from, so the next refresh
        counts everything, and the one after uses a new tally."""
        def priced_meanwhile():
            with open(tm.PRICE_CACHE, "w") as f:
                json.dump({"fetched": {"anthropic:claude-opus-9": {
                    "rows": [{"from": "", "in": 9.0, "out": 99.0, "cache_read_mult": 0.1, "fast": None}],
                    "via": "a page", "url": "", "checked": "2026-12-19", "first": "2026-12-19"}}}, f)

        def rewrite(change):
            text = change(slurp(self.ledger))
            with open(self.ledger, "w") as f:
                f.write(text)

        row = {"i": "msg_b1", "t": "2026-09-01T12:00:00Z", "m": "claude-opus-5", "p": "-proj", "c": "b", "o": 5000}
        cases = {
            "a settled session resumed": lambda: self.more(self.a, record("msg_a5", out=9)),
            "its calls copied into a new one": lambda: self.write(
                "resumed.jsonl", record("msg_b1", out=10), record("msg_b2", w5=500, out=90), record("msg_r", out=1)),
            "a settled transcript deleted": lambda: os.remove(self.b),
            "a larger copy of a settled call in the ledger": lambda: self.more(self.ledger, json.dumps(row)),
            "the ledger cut short": lambda: rewrite(lambda text: text[:text.index("\n") + 1]),
            "a ledger row edited in place": lambda: rewrite(lambda text: text.replace('"o":700', '"o":701')),
            "a price looked up by another run": priced_meanwhile,
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.tearDown()
                self.setUp()
                self.history()
                self.settle()
                change()
                self.check(counted_again=True)
                self.settle()
                self.check(counted_again=False)

    def test_a_call_the_ledger_could_not_take_is_written_later(self):
        """A ledger that could not be written to when the tally was saved
        never got the settled calls it was owed, since no refresh looks at
        them again: once Claude Code deleted the transcript they were lost."""
        self.history()
        late = self.old(self.write("late.jsonl", record("msg_late", out=77)))
        os.chmod(self.ledger, 0o400)
        self.check(counted_again=True)
        self.assertNotIn("msg_late", slurp(self.ledger))
        os.chmod(self.ledger, 0o600)
        self.refresh()
        self.assertIn("msg_late", slurp(self.ledger))
        os.remove(late)
        self.settle()
        self.check(counted_again=False)

    def test_a_ledger_row_that_was_refused_is_still_known(self):
        """A row whose model is not text is left out of the count and noted.
        The call turning up in a transcript settles that, as it does in a
        full count: one ledger entry for it, and no note."""
        self.history()
        self.more(self.ledger, json.dumps({"i": "msg_odd", "m": 5, "o": 10}))
        self.settle()
        self.more(self.live, record("msg_odd", out=10))
        self.check(counted_again=True)
        self.check(counted_again=False)

    def test_the_tally_stands_for_the_tables_that_priced_it(self):
        """A price table edited, or an update installed, while a count was
        running was stamped as what it had priced by, so the next refresh
        served the old price under the new table."""
        stamps = tm._settled_under()[0]
        self.assertIn(tm.scan_stamp(tm.TABLES["zai"].__file__), stamps)
        with unittest.mock.patch.object(tm, "scan_stamp", return_value="edited since"):
            self.assertEqual(tm._settled_under()[0], stamps)

    def test_a_folder_named_twice_still_uses_the_tally(self):
        """Two roots that overlap list a transcript twice, which read as a
        settled file gone missing, so every refresh was a full count."""
        self.history()
        tm._ROOTS[:] = [tm._ROOTS[0]] * 2
        self.settle()
        self.check(counted_again=False)

    def test_another_day_or_time_zone_is_counted_in_full(self):
        """A settled tally files calls by local day and prices a call with no
        time at today's rate, so it stands for one day in one zone."""
        self.history()
        self.settle()
        self.assertIn(tm.dt.date.today().isoformat(), tm._settled_under())
        with unittest.mock.patch.dict(os.environ, {"TZ": "Pacific/Auckland"}):
            time.tzset()
            try:
                self.check(counted_again=True)
            finally:
                os.environ.pop("TZ")
                time.tzset()

    def test_a_settled_file_sharing_a_call_with_an_open_one_stays_open(self):
        """A resumed session copies its calls from the old one. With the old
        file settled and the new one open, the call would be counted in both,
        or on the new copy's day, or every refresh would be a full count for
        as long as it is in use. The old file's record that was left out is
        still one record."""
        self.history()
        now = tm.dt.datetime.now(tm.dt.timezone.utc)
        ago = (now - tm.dt.timedelta(days=10)).isoformat()
        self.old(self.write("c.jsonl", record("msg_c1", ts=ago, out=400)))
        self.more(self.live, record("msg_a1", inp=100, out=800, read=9000, w1=300),
                  record("msg_c1", ts=now.isoformat(), out=400))
        got = self.check(counted_again=True)
        self.assertEqual((got["today"]["calls"], got["week"]["calls"]), (0, 0))
        self.settle()
        self.check(counted_again=False)
        self.more(self.live, record("msg_l3", out=33), record("msg_a1", inp=100, out=850, read=9000, w1=300))
        self.check(counted_again=False)

    def test_other_harnesses_and_their_notes_are_the_same(self):
        """The other readers count for their notes as they read, so their
        files are read on every refresh and never settled: one of Gemini
        CLI's with an unreadable record must go on being noted."""
        chats = os.path.dirname(next(p for p in lay_out_three_harnesses(self) if "gemini-home" in p))
        with open(os.path.join(chats, "session-bad.jsonl"), "w") as f:
            f.write(json.dumps({"projectHash": "h", "sessionId": 5}) + "\n")
        for path in tm.transcripts():
            self.old(path)
        self.history()
        self.settle()
        got = self.check(counted_again=False)
        self.assertEqual({s["name"] for s in got["sources"]}, {"claude-code", "codex", "gemini-cli"})
        self.assertTrue([n for n in got["notes"] if n["text"].startswith("1 record in Gemini CLI")])

    def test_a_damaged_tally_is_counted_in_full(self):
        """The saved tally is a cache: one that cannot be read costs a full
        count, never a figure."""
        self.history()
        for column, junk in (("state", b"junk"), ("state", tm.zlib.compress(b"[")), ("state", None),
                             ("state", tm.zlib.compress(b"[]")), ("state", tm.zlib.compress(b"{}")), ("keys", None)):
            with self.subTest(column=column, junk=junk):
                self.settle()
                tm._scan_db().execute(f"UPDATE settled SET {column} = ?", (junk,))
                self.check(counted_again=True)

    def test_any_run_of_changes_gives_the_full_counts_figures(self):
        """A seeded walk through what happens to a history between refreshes,
        in an order nobody chose, checked against the full count at each
        step. Most steps must not need one."""
        pick = random.Random(19122026)
        self.history()
        self.settle()
        ids, full = ["msg_a1", "msg_b1", "msg_l1", "msg_gone"], 0

        def line():
            if pick.random() < 0.2:
                mid = pick.choice(ids)
            else:
                mid = f"msg_w{len(ids)}"
                ids.append(mid)
            return record(mid, model=pick.choice(("claude-opus-5-5", "claude-haiku-5-5", "claude-opus-9")),
                          ts=pick.choice(("2026-09-03T01:00:00Z", "2026-12-18T12:00:00Z", "")),
                          out=pick.randrange(2000), read=pick.randrange(90000), w5=pick.randrange(3) * 100)

        steps = 30
        for step in range(steps):
            files = sorted(os.listdir(self.projects))
            path = os.path.join(self.projects, pick.choice(files))
            act = pick.random()
            if act < 0.6:
                self.more(self.live, line())
            elif act < 0.75:
                self.write(f"s{step}.jsonl", line(), line())
            elif act < 0.83:
                self.more(path, line())
            elif act < 0.92:
                self.old(path)
            elif path != self.live:
                os.remove(path)
            with self.subTest(step=step):
                got, again = self.refresh()
                full += again
                self.same(got, self.full_count())
        self.assertLess(full, steps * 0.7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
