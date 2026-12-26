"""Subscriptions: each plan's limits as its own tool reports them, beside what
its week would have cost at API rates (limits.py, and subscriptions() in
tokenmeter.py)."""

import datetime as dt
import json
import os
import stat
import time
import unittest
import unittest.mock

from helpers import FIXTURES, Base, cli, cost_of, record, slurp, tm

import limits

WEEK = 7 * 86400


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def answer(now, week=61, own=54, ends=2 * 86400, session=38, **more):
    """What Claude Code answers, cut down to what is read."""
    return dict({"limits": [
        {"kind": "session", "percent": session, "resets_at": iso(now + 8040), "scope": None},
        {"kind": "weekly_all", "percent": week, "resets_at": iso(now + ends), "scope": None}],
        "seven_day_breakdown": {"rows": [{"key": "claude_code", "percent_of_limit": own},
                                         {"key": "chat", "percent_of_limit": week - own}]}}, **more)


class Subscriptions(Base):
    def setUp(self):
        super().setUp()
        # On a ten-minute mark, so a reset and the calls round it are exact.
        self.now = time.time() // 600 * 600
        clock = unittest.mock.patch.object(tm.time, "time", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.config = os.environ["CLAUDE_CONFIG_DIR"]

    def signed_in(self, rates, who="one", config=None, plan="claude_max"):
        config = config or self.config
        os.makedirs(config, exist_ok=True)
        with open(os.path.join(config, ".claude.json"), "w") as f:
            json.dump({"oauthAccount": {"accountUuid": who, "emailAddress": "sam@example.com",
                                        "organizationType": plan},
                       "cachedUsageUtilization": {"accountUuid": who, "fetchedAtMs": self.now * 1000,
                                                  "utilization": rates}}, f)

    def call(self, mid, ago, out=1000, **kw):
        return record(mid, ts=iso(self.now - ago), out=out, **kw)

    def found(self):
        return json.loads(cli("--summary-json"))["subscriptions"]

    def cost(self, out=1000):
        return cost_of(tm.price_record("claude-opus-5", {"output_tokens": out}, "standard",
                                       dt.datetime.fromtimestamp(self.now, dt.timezone.utc)))


class TestTheWeek(Subscriptions):
    def test_it_starts_at_the_reset_and_not_at_midnight(self):
        """A plan resets at a time of day, and a week counted in whole days
        takes in hours the percentage beside it does not."""
        start = 5 * 86400
        self.write("a.jsonl", self.call("m1", start + 600, out=9000), self.call("m2", start), self.call("m3", 60))
        self.signed_in(answer(self.now))
        one, = self.found()
        self.assertAlmostEqual(one["week"]["total"], 2 * self.cost())
        self.assertEqual((one["name"], one["plan"]), ("Claude", "Max"))
        self.assertEqual([(x["name"], x["percent"], x["when"][-4:]) for x in one["limits"]][0], ("5h", 38, "left"))
        self.assertEqual(one["limits"][0]["when"], "2h 14m left")

    def test_one_percent_is_of_claude_codes_own_part(self):
        """Chats use the weekly limit and leave no log, so dividing by the
        whole percentage would make a plan look dearer to use up."""
        self.write("a.jsonl", self.call("m1", 60))
        self.signed_in(answer(self.now, week=61, own=50))
        self.assertAlmostEqual(self.found()[0]["week"]["per_percent"], self.cost() / 50)
        self.signed_in(answer(self.now, week=61, own=2))
        self.assertIsNone(self.found()[0]["week"]["per_percent"])

    def test_an_early_reset_ends_the_week_before_it(self):
        """A reset used early starts a new window inside the old one, and a
        call counted in both would be shown twice."""
        self.write("a.jsonl", self.call("m1", 5 * 86400 - 600), self.call("m2", 60))
        self.signed_in(answer(self.now, week=90))
        self.found()
        self.signed_in(answer(self.now, week=1, ends=WEEK - 3600))
        one, = self.found()
        self.assertAlmostEqual(one["week"]["total"], self.cost())
        past, = one["weeks"]
        self.assertEqual((past["percent"], past["end"]), (90, one["week"]["start"]))
        self.assertAlmostEqual(past["total"], self.cost())

    def test_a_limit_that_has_reset_is_not_shown(self):
        """Limits last read before a reset say nothing about the window after
        it: neither the old figure nor 0 is known to be true."""
        self.write("a.jsonl", self.call("m1", 60))
        self.signed_in(answer(self.now))
        self.found()
        self.now += 3 * 86400
        one, = self.found()
        self.assertEqual(one["limits"], [])
        self.assertIsNone(one["week"]["end"])

    def test_the_saved_count_gives_the_same_weeks(self):
        """The menu bar starts from the settled tally, which must hold the
        spend by ten minutes as well as by day."""
        path = self.write("a.jsonl", self.call("m1", 4 * 86400), self.call("m2", 3 * 86400, out=70))
        os.utime(path, (self.now - 3 * 86400,) * 2)
        self.signed_in(answer(self.now))
        for _ in range(3):
            first = self.found()
        with unittest.mock.patch.object(tm, "_recount", side_effect=AssertionError("counted again")):
            self.assertEqual(self.found(), first)
        self.assertAlmostEqual(first[0]["week"]["total"], self.cost(1070))


    def test_the_cards_models_add_up_to_its_week(self):
        """A card has room for four models, and the ones left out were money
        missing from the total above them."""
        names = ["claude-opus-5", "claude-sonnet-5-5", "claude-haiku-4-5-20251001", "claude-opus-4-8", "claude-sonnet-5"]
        self.write("a.jsonl", *(self.call(f"m{i}", 60, model=m) for i, m in enumerate(names)))
        week = self.found()[0]["week"]
        self.assertEqual(len(week["top"]), 4)
        self.assertAlmostEqual(sum(m["total"] for m in week["top"]), week["total"])
        self.assertEqual([tm.short_model(m) for m in names[:3]], ["Opus 5", "Sonnet 5.5", "Haiku 4.5"])


class TestAccounts(Subscriptions):
    def second(self):
        """A home folder with ~/.claude and ~/.claude-work, both signed in."""
        home = os.path.join(self.tmp, "home")
        for name, who in ((".claude", "one"), (".claude-work", "two")):
            os.makedirs(os.path.join(home, name, "projects", "-p"))
            self.signed_in(answer(self.now), who=who, config=os.path.join(home, name))
        os.replace(os.path.join(home, ".claude", ".claude.json"), os.path.join(home, ".claude.json"))
        env = unittest.mock.patch.dict(os.environ, {"HOME": home})
        env.start()
        self.addCleanup(env.stop)
        del os.environ["CLAUDE_CONFIG_DIR"], os.environ[tm.PROJECTS_ENV]
        tm._ROOTS[:] = tm.claude_code.default_roots()
        return home

    def test_each_folder_is_an_account_with_its_own_spend(self):
        """Two accounts on one Mac were one history, so neither week could be
        set against its own limit. A call keeps its account in the ledger,
        since its transcript goes after 30 days."""
        home = self.second()
        for name, mid, out in ((".claude", "m1", 1000), (".claude-work", "m2", 50)):
            with open(os.path.join(home, name, "projects", "-p", "a.jsonl"), "w") as f:
                f.write(self.call(mid, 60, out=out) + "\n")
        want = [("claude-code", self.cost()), ("claude-code:~/.claude-work", self.cost(50))]
        for gone in (False, True):
            if gone:
                os.remove(os.path.join(home, ".claude-work", "projects", "-p", "a.jsonl"))
            got = [(s["id"], s["week"]["total"]) for s in self.found()]
            self.assertEqual([k for k, _ in got], [k for k, _ in want])
            for (_, a), (_, b) in zip(got, want):
                self.assertAlmostEqual(a, b)
        rows = [json.loads(line) for line in slurp(self.ledger).splitlines()]
        self.assertEqual([r.get("h") for r in sorted(rows, key=lambda r: r["i"])], [None, "~/.claude-work"])

    def test_a_copy_signed_in_to_the_same_account_is_not_a_second_one(self):
        """A backup of ~/.claude showed the same plan twice."""
        home = self.second()
        self.signed_in(answer(self.now), who="one", config=os.path.join(home, ".claude-work"))
        self.assertEqual([s["id"] for s in self.found()], ["claude-code"])

    def test_two_accounts_in_one_folder_are_said_to_be_mixed(self):
        """An app that swaps the login leaves both accounts' calls in one
        folder, where nothing says whose is whose. The limits shown are only
        ever those of the one signed in."""
        self.write("a.jsonl", self.call("m1", 60))
        self.signed_in(answer(self.now, week=90))
        self.assertFalse(self.found()[0]["shared"])
        self.signed_in(answer(self.now, week=3), who="two")
        one, = self.found()
        self.assertTrue(one["shared"])
        self.assertEqual([x["percent"] for x in one["limits"]], [38, 3])

    def test_what_is_kept_names_nobody(self):
        """The saved limits are the owner's alone, and hold no address or
        account id."""
        self.write("a.jsonl", self.call("m1", 60))
        self.signed_in(answer(self.now), who="0f8c-account")
        self.found()
        kept = slurp(tm.LIMITS_CACHE)
        self.assertIn('"weeks"', kept)
        self.assertNotIn("sam@example.com", kept)
        self.assertNotIn("0f8c-account", kept)
        self.assertEqual(stat.S_IMODE(os.stat(tm.LIMITS_CACHE).st_mode), 0o600)

    def test_a_host_is_listed_for_what_it_served(self):
        """OpenRouter's Kimi is priced as Moonshot's, but it is OpenRouter
        that was paid. It has no limits, so its week is the last 7 days."""
        path = os.path.join(self.tmp, "calls.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"id": "e1", "timestamp": iso(self.now - 60), "provider": "openrouter",
                                "model": "moonshotai/kimi-k3", "input": 1000, "output": 500}) + "\n")
        one, = json.loads(cli("--summary-json", "--import", path))["subscriptions"]
        self.assertEqual((one["name"], one["limits"], one["week"]["end"]), ("OpenRouter", [], None))
        self.assertGreater(one["week"]["total"], 0)


class TestAsking(Subscriptions):
    def asked(self, *flags, online=True):
        self.signed_in(answer(self.now))
        tm.ONLINE_LOOKUP[0] = online
        with unittest.mock.patch.object(tm, "daily_price_check"), \
                unittest.mock.patch.object(tm, "resolve_prices", return_value=[]), \
                unittest.mock.patch.object(limits, "claude_asked", return_value=None) as ask:
            cli("--summary-json", *flags)
        return ask.call_count

    def test_claude_code_is_started_only_when_wanted_and_never_offline(self):
        """Asking goes to Anthropic, so it is for the beads and
        --subscriptions alone, not for a run told to stay offline, and not
        for each refresh."""
        self.write("a.jsonl", self.call("m1", 60))
        self.assertEqual(self.asked(), 0)
        self.assertEqual(self.asked("--limits", "--offline"), 0)
        self.assertEqual(self.asked("--limits", online=False), 0)
        self.assertEqual(self.asked("--limits"), 1)
        self.assertEqual(self.asked("--limits"), 0)
        self.now += tm.LIMITS_TTL
        self.assertEqual(self.asked("--limits"), 1)

    def test_an_answer_of_another_shape_ends_nothing(self):
        """The request is undocumented, so any part of the answer can change."""
        self.write("a.jsonl", self.call("m1", 60))
        for rates in (None, [], {"limits": 5}, {"limits": [None, {"kind": []}, {"kind": "session", "percent": "9"}]},
                      answer(self.now, seven_day_breakdown={"rows": 3}), answer(self.now, limits=[
                          {"kind": "weekly_scoped", "percent": 1, "scope": {"model": "x"}}])):
            self.signed_in(rates)
            self.assertAlmostEqual(self.found()[0]["week"]["total"], self.cost(), msg=str(rates))

    def test_codex_limits_come_from_its_newest_session(self):
        """Read from the token_count lines Codex writes them on."""
        got = limits.codex_logged([os.path.join(FIXTURES, "codex")])
        self.assertEqual(got["plan"], "Plus")
        self.assertEqual([(x["name"], x["percent"]) for x in got["limits"]], [("5h", 6.2), ("Week", 1.4)])


if __name__ == "__main__":
    unittest.main()
