"""Subscriptions: each plan's limits as its own tool reports them, beside what
its week would have cost at API rates (limits.py, and subscriptions() in
tokenmeter.py)."""

import datetime as dt
import json
import os
import shutil
import stat
import subprocess
import sys
import threading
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
        self.assertEqual([(x["name"], x["percent"]) for x in one["limits"]][0], ("5h", 38))
        self.assertRegex(one["limits"][0]["when"], r"^\d\d:\d\d$")

    def test_a_reset_is_given_as_the_time_it_comes(self):
        """The five hours said how long was left, "1h 48m left", which was out of date as soon as it was read and
        left the time itself to be worked out. A second short of the minute is that minute, not the one before."""
        self.addCleanup(time.tzset)
        # 1,800,000,000 is Friday 15 January 2027, 08:00:00 UTC, and 13:45 in Kathmandu.
        for zone, name, at, want in (("UTC0", "5h", 1_800_000_000, "08:00"), ("UTC0", "5h", 1_799_999_999.4, "08:00"),
                                     ("UTC0", "5h", 1_800_034_800, "17:40"), ("UTC0", "Week", 1_800_000_000, "Fri 08:00"),
                                     ("UTC0", "5h", None, ""), ("Asia/Kathmandu", "5h", 1_800_000_000, "13:45"),
                                     ("Asia/Kathmandu", "Week", 1_800_057_600, "Sat 05:45")):
            with unittest.mock.patch.dict(os.environ, {"TZ": zone}):
                time.tzset()
                self.assertEqual(tm.reset_text(name, at), want, zone)

    def test_one_percent_is_of_claude_codes_own_part(self):
        """Chats use the weekly limit and leave no log, so dividing by the
        whole percentage would make a plan look dearer to use up."""
        self.write("a.jsonl", self.call("m1", 60))
        self.signed_in(answer(self.now, week=61, own=50))
        self.assertAlmostEqual(self.found()[0]["week"]["per_percent"], self.cost() / 50)
        self.signed_in(answer(self.now, week=61, own=2))
        self.assertIsNone(self.found()[0]["week"]["per_percent"])

    def test_one_percent_counts_only_what_the_percentage_had_seen(self):
        """A percentage read twelve hours ago was set against spend made
        since, which showed $50 where $5 was right."""
        self.write("a.jsonl", self.call("m1", 13 * 3600), self.call("m2", 60, out=9000))
        self.now -= 12 * 3600
        self.signed_in(answer(self.now, own=5))
        self.now += 12 * 3600
        week = self.found()[0]["week"]
        self.assertAlmostEqual(week["total"], self.cost(10000))
        self.assertAlmostEqual(week["per_percent"], self.cost() / 5)

    def test_a_price_that_is_not_known_is_said_to_be(self):
        """A guessed price stood on the card as a real one."""
        self.write("a.jsonl", self.call("m1", 60), self.call("m2", 60, model="claude-nova-9"))
        self.signed_in(answer(self.now))
        plan, = self.found()
        self.assertEqual({m["name"]: m["price"] for m in plan["week"]["models"]},
                         {"claude-opus-5": "table", "claude-nova-9": "estimated"})
        self.assertEqual(plan["week"]["notes"], ["Includes estimated prices"])
        shown = cli("--subscriptions")
        self.assertIn("Includes estimated prices", shown)

    def test_a_limit_with_no_reset_time_goes_out_of_date(self):
        """A 90-day-old log still showed 96% of the five hours as used."""
        self.write("a.jsonl", self.call("m1", 60))
        rates = answer(self.now)
        for row in rates["limits"]:
            row["resets_at"] = None
        self.signed_in(rates)
        self.assertEqual([x["name"] for x in self.found()[0]["limits"]], ["5h", "Week"])
        self.now += 6 * 3600
        self.assertEqual([x["name"] for x in self.found()[0]["limits"]], ["Week"])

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
        self.signed_in(answer(self.now))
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

    def test_a_plan_in_use_is_not_hidden_by_how_its_folders_stand(self):
        """One login in two folders was judged by the first one's reading alone, so a fresh one in the
        second showed no plan. A second Codex account went at the end of its week, and the first stayed."""
        def one(asof, who="", home=""):
            return {"reading": asof and {"plan": "", "asof": asof, "own_percent": None, "limits": [
                {"name": "Week", "percent": 5, "resets_at": asof + 60, "span": WEEK}]}, "who": who, "weeks": [], "home": home}
        old, fresh = self.now - 40 * 86400, self.now - 30
        for first in (None, old):
            got, = tm.subscriptions({}, {"claude-code": one(first, "a"), "claude-code:~/.claude-work": one(fresh, "a", "~/.claude-work")}, self.now)
            self.assertEqual((got["id"], got["asof"]), ("claude-code", fresh))
        work, week = "codex:~/.codex-work", {"codex:~/.codex-work": one(self.now - 9 * 86400, home="~/.codex-work")}
        used = {((self.now - 9 * 86400) // tm.SLOT_SECONDS, work, "gpt-6-astra", "table"): 1.0}
        self.assertEqual([x["id"] for x in tm.subscriptions(used, week, self.now)], [work])
        self.assertEqual(tm.subscriptions({}, week, self.now), [])  # a copy, with no call of its own

    def test_a_copy_of_the_folder_takes_nothing_from_the_plan(self):
        """A backup of ~/.claude ends sooner than the session carried on since,
        so it was given the calls both hold: $50 of a $75 week."""
        home = self.second()
        work = os.path.join(home, ".claude-work")
        for name, calls in ((".claude", [("m1", 120), ("m2", 60)]), (".claude-work", [("m1", 120)])):
            with open(os.path.join(home, name, "projects", "-p", "a.jsonl"), "w") as f:
                f.write("".join(self.call(mid, ago) + "\n" for mid, ago in calls))
        self.assertAlmostEqual(self.found()[0]["week"]["total"], 2 * self.cost())
        # An account with nothing used this week still has its limits.
        self.assertEqual([one["id"] for one in self.found()], ["claude-code", "claude-code:~/.claude-work"])
        os.remove(os.path.join(work, ".claude.json"))
        self.assertEqual(tm.claude_code.homes(), [])

    def test_a_shell_set_to_one_account_shows_that_one(self):
        """CLAUDE_CONFIG_DIR naming the second account filed its calls as the
        first one's, and its saved weeks were dropped with the first's."""
        home = self.second()
        for name, mid, out in ((".claude", "m1", 1000), (".claude-work", "m2", 50)):
            with open(os.path.join(home, name, "projects", "-p", "a.jsonl"), "w") as f:
                f.write(self.call(mid, 60, out=out) + "\n")
        both = self.found()
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": os.path.join(home, ".claude-work")}):
            tm._ROOTS[:] = tm.claude_code.default_roots()
            self.assertEqual(self.found(), both[1:])
        self.assertEqual(set(json.loads(slurp(tm.LIMITS_CACHE))), {one["id"] for one in both})

    def test_an_account_that_was_not_read_is_not_shown_as_free(self):
        """With the folders to read named, an account outside them stood there
        with its limits and $0.00."""
        home = self.second()
        tm._ROOTS[:] = [os.path.join(home, ".claude", "projects")]
        self.assertEqual([one["id"] for one in self.found()], ["claude-code"])

    def test_one_damaged_entry_costs_no_other_its_weeks(self):
        """The weeks are written down nowhere else, and one bad entry, or a
        file cut short, had them all written over."""
        self.write("a.jsonl", self.call("m1", 60))
        self.signed_in(answer(self.now, week=90))
        self.found()
        kept = json.loads(slurp(tm.LIMITS_CACHE))
        with open(tm.LIMITS_CACHE, "w") as f:
            json.dump({"x": 5, "y": {"weeks": 3}, "claude-code": dict(
                kept["claude-code"], reading={"limits": 3}, weeks=[None] + kept["claude-code"]["weeks"])}, f)
        self.signed_in(answer(self.now, week=1, ends=WEEK - 3600))
        self.assertEqual([w["percent"] for w in self.found()[0]["weeks"]], [90])
        with open(tm.LIMITS_CACHE, "w") as f:
            f.write('{"claude-code": {"rea')
        self.found()
        self.assertEqual(slurp(tm.LIMITS_CACHE + ".damaged"), '{"claude-code": {"rea')

    def test_two_accounts_in_one_folder_are_said_to_be_mixed(self):
        """An app that swaps the login leaves both accounts' calls in one
        folder, where nothing says whose is whose. The limits shown are only
        ever those of the one signed in."""
        self.write("a.jsonl", self.call("m1", 60))
        self.signed_in(answer(self.now, week=90))
        self.assertFalse(self.found()[0]["shared"])
        self.signed_in(answer(self.now, week=30, own=30), who="two")
        one, = self.found()
        self.assertTrue(one["shared"])
        self.assertIsNone(one["week"]["per_percent"])
        self.assertEqual([x["percent"] for x in one["limits"]], [38, 30])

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

    def test_only_a_plan_whose_limit_was_read_is_listed(self):
        """OpenRouter had a logo beside the plans, with an empty ring: it is
        paid by the call, so nothing says how much of it is left. So is a
        Claude folder used with an API key."""
        path = os.path.join(self.tmp, "calls.jsonl")
        with open(path, "w") as f:
            for provider, model in (("openrouter", "moonshotai/kimi-k3"), ("xai", "grok-4.7")):
                f.write(json.dumps({"id": provider, "timestamp": iso(self.now - 60), "provider": provider,
                                    "model": model, "input": 1000, "output": 500}) + "\n")
        self.write("a.jsonl", self.call("m1", 60))
        self.assertEqual(json.loads(cli("--summary-json", "--import", path))["subscriptions"], [])
        self.signed_in(answer(self.now))
        self.assertEqual([one["id"] for one in self.found()], ["claude-code"])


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
        """The request is undocumented, so any part of the answer can change. A plan already read keeps
        its place when it does."""
        self.write("a.jsonl", self.call("m1", 60))
        for rates in (None, [], {"limits": 5}, {"limits": [None, {"kind": []}, {"kind": "session", "percent": "9"}]},
                      answer(self.now, limits=[{"kind": "weekly_scoped", "percent": 1, "scope": {"model": "x"}}]),
                      answer(self.now, seven_day_breakdown={"rows": 3})):
            self.signed_in(rates)
            self.assertEqual(self.found(), [], rates)
        for rates in (answer(self.now, limits=[{"kind": "weekly_all", "percent": 5, "resets_at": "9999-12-31T23:59:59Z"}]),
                      None):
            self.signed_in(rates)
            self.assertAlmostEqual(self.found()[0]["week"]["total"], self.cost(), msg=str(rates))

    def test_a_reset_time_that_is_no_date_costs_only_itself(self):
        """One in milliseconds, as another tool writes them, ended the whole
        run, and every figure in the menu bar with it."""
        path = os.path.join(self.tmp, "rollout.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"timestamp": iso(self.now), "payload": {"rate_limits": {"primary": {
                "used_percent": 5, "window_minutes": 10080, "resets_at": self.now * 1000}}}}) + "\n")
        limit, = limits.codex_logged([self.tmp])["limits"]
        self.assertEqual((limit["percent"], limit["resets_at"]), (5, None))

    def test_a_claude_code_that_is_gone_or_hangs(self):
        """A link left behind by a removed version hid every plan's limits,
        and each copy that hung held the menu bar up for 20 seconds."""
        gone = os.path.join(self.tmp, "claude")
        os.symlink(os.path.join(self.tmp, "removed"), gone)
        with unittest.mock.patch.object(limits, "CLAUDE_PLACES", (gone,)), \
                unittest.mock.patch.object(limits.shutil, "which", return_value=None):
            self.assertEqual(limits.claude_programs(), [])
        hang = limits.subprocess.TimeoutExpired("claude", limits.ASK_SECONDS)
        with unittest.mock.patch.object(limits, "claude_programs", return_value=["a", "b"]), \
                unittest.mock.patch.object(limits.subprocess, "run", side_effect=hang) as run:
            self.assertIsNone(limits.claude_asked())
        self.assertEqual(run.call_count, 1)

    def test_codex_limits_come_from_its_newest_session(self):
        """Read from the token_count lines Codex writes them on. The three
        files last written to are read, and a fresh checkout has them all
        written at once, so which three was chance on GitHub."""
        for i, name in enumerate(["remote_compaction"] * 3 + ["gen3_turn_context"]):
            path = os.path.join(self.tmp, f"{i}.jsonl")
            shutil.copy(os.path.join(FIXTURES, "codex", name + ".jsonl"), path)
            os.utime(path, (self.now + i,) * 2)
        got = limits.codex_logged([self.tmp])
        self.assertEqual(got["plan"], "Plus")
        self.assertEqual([(x["name"], x["percent"]) for x in got["limits"]], [("5h", 6.2), ("Week", 1.4)])


class TestGrok(Subscriptions):
    """Grok's weekly limit, from the lines grok 1.0.122 logs it on, with invented figures."""

    def setUp(self):
        super().setUp()
        logs = os.path.join(self.tmp, "grok", "logs")
        os.makedirs(logs)
        tm.ADAPTER_ROOTS["grok-build"] = [logs]
        self.log = os.path.join(logs, "unified.jsonl")

    def line(self, ago, percent, ends=2 * 86400, days=7, **config):
        """One billing line, for a limit that starts again in ends seconds."""
        period = {"type": "USAGE_PERIOD_TYPE_WEEKLY", "start": iso(self.now + ends - days * 86400),
                  "end": iso(self.now + ends)}
        return json.dumps({"ts": iso(self.now - ago), "src": "shell", "pid": 1, "ver": "1.0.122", "lvl": "info",
                           "msg": "billing: fetched credits config",
                           "ctx": {"config": dict({"creditUsagePercent": percent, "currentPeriod": period}, **config),
                                   "subscriptionTier": "SuperGrok"}})

    def logged(self, *lines):
        with open(self.log, "w") as f:
            f.write("\n".join(lines) + "\n")

    def spent(self, *ago):
        """Grok calls that Hermes made, which draw on the same week."""
        home = os.path.join(self.tmp, "hermes")
        os.makedirs(os.path.join(home, "logs"), exist_ok=True)
        tm.ADAPTER_ROOTS["hermes-agent"] = [home]
        with open(os.path.join(home, "logs", "agent.log"), "w") as f:
            for n, t in enumerate(ago):
                when = dt.datetime.fromtimestamp(self.now - t).strftime("%Y-%m-%d %H:%M:%S,000")
                f.write(f"{when} INFO [s1] agent.conversation_loop: API call #{n}: model=grok-4.7 "
                        "provider=xai-oauth in=1000000 out=0 total=1000000 latency=1.0s id=r\n")

    def test_the_newest_reading_is_beside_all_of_xais_spend(self):
        """The card had xAI's spend and no limit. Its week is Grok's own and not the last 7 days, holds
        what other harnesses spent of it, and is one card, with the age of a figure that is old."""
        self.logged(self.line(7200, 20), self.line(90000, 10), "{not json")
        self.spent(3600, 10800, 6 * 86400)
        one, = self.found()
        self.assertEqual((one["id"], one["name"], one["plan"], one["home"]), ("host:xai", "xAI", "SuperGrok", ""))
        self.assertEqual([(x["name"], x["percent"], x["resets_at"]) for x in one["limits"]],
                         [("Week", 20, self.now + 2 * 86400)])
        self.assertEqual(one["as_of"], dt.datetime.fromtimestamp(self.now - 7200).strftime("%d %b %H:%M"))
        self.assertEqual(one["week"]["end"], self.now + 2 * 86400)
        self.assertAlmostEqual(one["week"]["total"], 8.0)
        self.assertAlmostEqual(one["week"]["per_percent"], 4.0 / 20)

    def test_a_week_that_has_ended_is_not_shown(self):
        """Grok writes the limit only when it runs, so the last one can be of a week long over. The
        plan keeps its place and says so, used since or not: its logo went at the reset and came
        back at the next run. After a month with no reading nothing shows it is still paid for."""
        self.logged(self.line(3 * 86400, 80, ends=-3600))
        unused, = self.found()
        self.assertEqual((unused["limits"], unused["waiting"]), ([], "Limit has reset, no new reading yet"))
        self.spent(1800)
        one, = self.found()
        self.assertEqual((one["limits"], one["week"]["end"], one["waiting"]), ([], None, unused["waiting"]))
        self.assertEqual([(w["percent"], w["total"]) for w in one["weeks"]], [(80, 0.0)])
        self.now += 29 * 86400
        self.assertEqual(self.found(), [])

    def test_the_reading_outlives_the_line(self):
        """Grok trims its log, and with it the only place the limit is written."""
        self.logged(self.line(60, 20))
        self.found()
        self.logged("")
        one, = self.found()
        self.assertEqual([x["percent"] for x in one["limits"]], [20])

    def test_a_line_of_another_shape_ends_nothing(self):
        """The line is undocumented. A figure that is missing is not 0% used."""
        for config in ({"creditUsagePercent": None}, {"creditUsagePercent": "9"}, {"creditUsagePercent": 10 ** 400}, {"currentPeriod": None},
                       {"currentPeriod": {"start": 5, "end": []}}):
            self.logged(self.line(60, 20, **config), json.dumps(
                {"ts": 5, "msg": "billing: fetched credits config", "ctx": [1]}))
            self.spent(60)
            self.assertEqual(self.found(), [], config)
            self.assertEqual(limits.grok_logged([self.log]), [], config)
        self.logged('{"msg": "billing: fetched credits config", "ctx": ' + "[" * 100000 + "]" * 100000 + "}", self.line(60, 20))
        self.assertEqual([x["percent"] for x in limits.grok_logged([self.log])[0]["limits"]], [20])

    def test_another_login_is_not_measured_against_the_last_ones_week(self):
        """The line names no account. A newer reading whose week ends sooner is another login's, and its
        1% was worked out from the first one's week and percentage."""
        self.logged(self.line(7200, 80, ends=5 * 86400))
        self.spent(3600)
        self.found()
        self.logged(self.line(60, 10, ends=2 * 86400))
        one, = self.found()
        self.assertEqual([x["percent"] for x in one["limits"]], [10])
        self.assertEqual((one["week"]["end"], one["week"]["per_percent"], one["weeks"]), (None, None, []))

    def test_a_week_that_ended_unseen_is_kept(self):
        """Only the newest line was read, so a week that began and ended between two runs was lost
        when Grok trimmed its log."""
        self.logged(self.line(3 * 86400, 80, ends=-2 * 86400), self.line(60, 5, ends=5 * 86400))
        self.spent(60, 4 * 86400)
        one, = self.found()
        self.assertEqual([(w["percent"], w["total"]) for w in one["weeks"]], [(80, 4.0)])
        self.assertEqual(self.found()[0]["weeks"], one["weeks"])

    def asked(self, percent, *flags, online=True, error=None, **config):
        """The card and every start of grok in a run. The stand-in answers as grok 1.0.122 does: a
        moment later, and not at all once its input has ended."""
        tm.ONLINE_LOOKUP[0] = online
        row = json.loads(self.line(0, percent, **config))["ctx"]
        answer = {"error": error} if error else {"result": {"config": row["config"], "subscription_tier": "SuperGrok"}}
        program, starts = os.path.join(self.tmp, "grok-program"), os.path.join(self.tmp, "starts")
        with open(program, "w") as f:
            f.write(f"""#!{sys.executable}
import json, select, sys
open({starts!r}, "a").write("x")
for line in iter(sys.stdin.readline, ""):
    asked = json.loads(line)
    print(json.dumps({{"id": 1, "result": {{}}}}), flush=True)
    if asked["method"] == "_x.ai/billing":
        if select.select([sys.stdin], [], [], 0.2)[0]:
            break
        print({json.dumps(dict(answer, jsonrpc="2.0", id=2))!r}, flush=True)
""")
        os.chmod(program, 0o755)
        open(starts, "w").close()
        with unittest.mock.patch.object(tm, "daily_price_check"), \
                unittest.mock.patch.object(tm, "resolve_prices", return_value=[]), \
                unittest.mock.patch.object(limits, "grok_programs", return_value=[program]):
            found = json.loads(cli("--summary-json", *flags))["subscriptions"]
        return [x["percent"] for one in found for x in one["limits"]], os.path.getsize(starts)

    def test_grok_is_asked_and_not_only_its_log(self):
        """The card said 1% two days after grok last ran, when the plan, used from Hermes and the Grok
        Build app, stood at 3% (1 January 2027). Asked only for the logos, every five minutes, never offline."""
        self.logged(self.line(2 * 86400, 1))
        self.assertEqual(self.asked(3), ([1], 0))
        self.assertEqual(self.asked(3, "--limits", online=False), ([1], 0))
        self.assertEqual(self.asked(3, "--limits"), ([3], 1))
        self.assertEqual(self.found()[0]["as_of"], "")
        self.assertEqual(self.asked(4, "--limits"), ([3], 0))
        self.now += tm.LIMITS_TTL
        self.assertEqual(self.asked(4, "--limits"), ([4], 1))

    def test_a_grok_that_does_not_answer_leaves_the_log_s_figure(self):
        """Signed out, or of another shape after an update: the last figure stays, and with none at
        all grok is not started again for an hour."""
        self.logged("")
        refused = {"code": -32000, "message": "Authentication required"}
        self.assertEqual(self.asked(3, "--limits", error=refused), ([], 1))
        self.assertEqual(self.asked(3, "--limits", error=refused), ([], 0))
        self.logged(self.line(60, 20))
        self.now += tm.CREDIT_RETRY
        self.assertEqual(self.asked(None, "--limits"), ([20], 1))

    def test_xai_switched_off_is_not_asked(self):
        self.logged(self.line(2 * 86400, 1))
        self.assertEqual(self.asked(3, "--limits", "--no-grok"), ([1], 0))
        self.assertEqual(self.asked(3, "--limits"), ([3], 1))

    def test_a_grok_that_hangs_or_prints_nonsense_is_given_up(self):
        """Only the program started is stopped at the limit: a child of it, as of a wrapper script, held its
        output open, and the menu lost every figure for as long as that ran. JSON nested too deep ended the reader."""
        self.logged(self.line(60, 20))
        program = os.path.join(self.tmp, "grok-program")
        deep = "print('{\"id\": 2, \"a\": ' + '[' * 100000 + ']' * 100000 + '}')"
        tm.ONLINE_LOOKUP[0] = True
        for script in ("#!/bin/sh\nsleep 12\nexit 0\n", f"#!{sys.executable}\n{deep}\n",
                       f"#!{sys.executable}\nprint('x' * 5000000)\n", "not a program"):
            with open(program, "w") as f:
                f.write(script)
            os.chmod(program, 0o755)
            self.now += tm.LIMITS_TTL
            began = time.monotonic()
            with unittest.mock.patch.object(limits, "grok_programs", return_value=[program]), \
                    unittest.mock.patch.object(limits, "ASK_SECONDS", 1), \
                    unittest.mock.patch.object(threading, "excepthook") as died:
                read = tm.read_limits(True, self.now)
            self.assertEqual(read["host:xai"]["reading"]["limits"][0]["percent"], 20, script[:40])
            self.assertEqual((read["host:xai"]["asked"], died.call_count), (self.now, 0), script[:40])
            self.assertLess(time.monotonic() - began, 9, script[:40])

    def test_a_plan_s_name_is_plain_text(self):
        """It is printed in the terminal, where control characters act."""
        row = json.loads(self.line(60, 20))
        row["ctx"]["subscriptionTier"] = "Super\x1b[31mGrok" + "k" * 99
        self.assertEqual(limits._grok_reading(json.dumps(row))["plan"], ("Super[31mGrok" + "k" * 99)[:40])

    def test_a_period_that_is_not_a_week_is_not_called_one(self):
        self.logged(self.line(60, 20, days=30))
        self.assertEqual([x["name"] for x in self.found()[0]["limits"]], ["30 days"])


class TestTheWidgetsList(Subscriptions):
    """Everything the app's Preferences offers for the screen's edge ("widget" in --summary-json), and the
    choices made there (Choices in costbar/beads.swift)."""

    def one(self, age=30, home="", who="", week=12):
        asof = self.now - age
        return {"reading": week is not None and {"plan": "Plus", "asof": asof, "own_percent": None, "limits": [
            {"name": "Week", "percent": week, "resets_at": asof + 3 * 86400, "span": WEEK}]} or None,
                "who": who, "weeks": [], "home": home}

    def spent(self, *keys, ago=60):
        return {((self.now - ago) // tm.SLOT_SECONDS, key, "gpt-6-astra", "table"): 2.0 for key in keys}

    def test_what_is_left_out_is_listed_with_its_reason_and_what_it_would_show(self):
        """A second Codex account not used yet was taken for a copy and hidden, with nothing said. So were a plan
        not read for a month and an account with no limit. Shown, none may look like a plan with 0% used."""
        work, old = "codex:~/.codex-work", self.now - 40 * 86400
        accounts = {"claude-code": self.one(week=None), "codex": self.one(), work: self.one(home="~/.codex-work", week=3),
                    "host:xai": self.one(age=40 * 86400)}
        slots = self.spent("claude-code", "codex", "host:moonshotai")
        listed = {x["id"]: x for x in tm.widget_list(slots, accounts, self.now)}
        self.assertEqual(list(listed), ["claude-code", "codex", work, "host:xai", "host:moonshotai"])
        self.assertEqual({k: x["kind"] for k, x in listed.items()}, {
            "claude-code": "plan", "codex": "plan", work: "plan", "host:xai": "plan", "host:moonshotai": "call"})
        self.assertEqual([k for k, x in listed.items() if not x["left_out"]], ["codex"])
        self.assertIn("May be a copy", listed[work]["left_out"])
        self.assertEqual(([x["percent"] for x in listed[work]["limits"]], listed[work]["week"]["total"]), ([3], 0))
        self.assertIn("over a month", listed["host:xai"]["left_out"])
        self.assertEqual((listed["host:xai"]["limits"], listed["host:xai"]["waiting"]),
                         ([], "Last read " + dt.datetime.fromtimestamp(old).strftime("%d %b %Y")))
        for key in ("claude-code", "host:moonshotai"):
            one = listed[key]
            self.assertIn("Cost only", one["left_out"])
            self.assertEqual((one["limits"], one["credit"], one["waiting"], one["as_of"], one["asof"], one["week"]["total"]),
                             ([], [], "", "", None, 2.0))
        self.assertEqual(listed["host:xai"]["about"], listed["host:xai"]["waiting"].replace("Last", "last"))
        self.assertEqual([x["name"] for x in tm.widget_list(self.spent(*("host:" + h for h in ("github-copilot", "my-server", "moonshotai", "zai"))), {}, self.now)],
                         ["GitHub Copilot", "Moonshot AI", "My server", "Z.ai"])
        # What --subscriptions says is what it was.
        plain, = tm.subscriptions(slots, accounts, self.now)
        self.assertEqual(plain, {k: v for k, v in listed["codex"].items() if k not in ("kind", "about", "left_out")})

    def test_what_has_nothing_to_show_is_not_listed(self):
        """A provider last used in spring, or a folder never used, would fill the list with rows of $0.00."""
        self.assertEqual(tm.widget_list(self.spent("host:moonshotai", "", ago=40 * 86400), {"claude-code": self.one(week=None)}, self.now), [])
        self.assertEqual(tm.widget_list(self.spent(""), {}, self.now), [])  # on no known bill

    def test_two_accounts_of_one_kind_are_told_apart(self):
        home = {"HOME": self.tmp}
        with unittest.mock.patch.dict(os.environ, home):
            del os.environ["CLAUDE_CONFIG_DIR"]
            both = tm.widget_list({}, {"claude-code": self.one(who="a"), "claude-code:~/.claude-work": self.one(
                home="~/.claude-work", who="b", week=61)}, self.now)
        with unittest.mock.patch.dict(os.environ, {**home, "CLAUDE_CONFIG_DIR": os.path.join(self.tmp, "cc")}):
            one, = tm.widget_list({}, {"claude-code": self.one()}, self.now)
        # A picture of the list must not show the user's name.
        self.assertEqual(one["about"], "~/cc \u00b7 week 12% used")
        self.assertEqual([x["about"] for x in both], ["~/.claude \u00b7 week 12% used", "~/.claude-work \u00b7 week 61% used"])

    def test_the_apps_choices(self):
        """A choice must outlive an account that goes and comes back, one damaged entry must cost only itself, and
        a plan switched off and on again, or on while it was left out and in use since, must not be kept on for good
        once it is no longer read."""
        swiftc = sys.platform == "darwin" and shutil.which("swiftc")
        if not swiftc:
            self.skipTest("not a Mac with a Swift compiler")
        source = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "costbar", "beads.swift"), encoding="utf-8")
        start = source.index("struct Choices")
        main = os.path.join(self.tmp, "main.swift")
        with open(main, "w", encoding="utf-8") as f:
            f.write("import Foundation\n" + source[start:source.index("\n}\n", start) + 3] + """
func read(_ s: String) -> Any? { try? JSONSerialization.jsonObject(with: Data(s.utf8), options: .fragmentsAllowed) }
func say(_ c: Choices, _ ids: [(String, String)]) { print(ids.map { c.shows($0.0, leftOut: $0.1) ? "1" : "0" }.joined()) }
let both = [("new", ""), ("copy", "why")]
say(Choices(nil), both)
say(Choices(read("[1, 2]")), both)
say(Choices(read(#"{"new": "x", "copy": true, "gone": false}"#)), both)
var c = Choices(read(#"{"odd": [], "gone": false}"#))
c.choose("new", false, leftOut: ""); c.choose("copy", true, leftOut: "why")
say(c, both + [("gone", "")])
let again = Choices(try! JSONSerialization.jsonObject(with: JSONSerialization.data(withJSONObject: c.saved)))
say(again, both + [("gone", "")])
c.choose("new", true, leftOut: "")
say(c, both + [("new", "not read for a month")])
c.choose("copy", false, leftOut: "why")
say(c, both + [("copy", "")])
c.choose("copy", true, leftOut: "why"); c.choose("off", false, leftOut: "")
c.settle([("copy", "why"), ("off", "")]); say(c, both + [("off", "")])
c.settle([("copy", ""), ("off", "")]); say(c, [("copy", "not read for a month"), ("off", "")])
""")
        out = os.path.join(self.tmp, "choices")
        subprocess.run([swiftc, "-Onone", "-o", out, main], check=True, capture_output=True)
        said = subprocess.run([out], check=True, capture_output=True, encoding="utf-8").stdout.split()
        self.assertEqual(said, ["10", "10", "11", "010", "010", "110", "100", "110", "00"])


class TestCredit(Subscriptions):
    """What is left on OpenRouter, as Hermes Agent 1.0.6 answers for it, with invented figures."""

    def setUp(self):
        super().setUp()
        home = os.path.join(self.tmp, "hermes")
        os.makedirs(home)
        tm.ADAPTER_ROOTS["hermes-agent"] = [home]

    def said(self, balance="$7.50", cap="$7.50 of $20.00 remaining", **more):
        windows = [{"label": "API key quota", "used_percent": 1, "resets_at": None, "detail": cap}] if cap else []
        return dict({"provider": "openrouter", "source": "credits_api", "windows": windows,
                     "details": [f"Credits balance: {balance}", "API key usage: $12.50 total"]}, **more)

    def asked(self, answer, *flags, online=True, error=""):
        """Every start of a program in a run, with what Hermes prints."""
        tm.ONLINE_LOOKUP[0] = online
        printed = answer if isinstance(answer, str) else json.dumps(answer)
        done = unittest.mock.Mock(stdout=printed, returncode=0)

        def start(*_, stderr, **__):
            if isinstance(error, Exception):
                raise error
            stderr.write(error.encode("latin-1"))
            return done
        with unittest.mock.patch.object(tm, "daily_price_check"), \
                unittest.mock.patch.object(tm, "resolve_prices", return_value=[]), \
                unittest.mock.patch.object(limits, "hermes_programs", return_value=["/x/hermes"]), \
                unittest.mock.patch.object(limits.subprocess, "run", side_effect=start) as run:
            found = json.loads(cli("--summary-json", *flags))["subscriptions"]
        return found, run.call_count

    def test_a_key_s_cap_is_not_the_account_s_credit(self):
        """The two are apart: a key can have no cap, one that starts again, or one above or below what
        the account has left. A total is given only where one was read, and never a percentage without it."""
        for balance, cap, want in (
                ("$7.50", "$7.50 of $20.00 remaining", [("Credit", 62, "$7.50 of $20.00 left")]),
                ("$7.50", None, [("Credit", None, "$7.50 left")]),
                ("$7.50", "$9.00 of $20.00 remaining", [("Credit", None, "$7.50 left")]),
                ("$1234.50", "$1.00 of $4.00 remaining", [("Key limit", 75, "$1.00 of $4.00 left"), ("Credit", None, "$1,234.50 left")]),
                ("$7.50", "$7.50 of $20.00 remaining \u2022 resets weekly",
                 [("Weekly limit", 62, "$7.50 of $20.00 left"), ("Credit", None, "$7.50 left")]),
                ("$0.00", "$0.00 of $5.00 remaining", [("Credit", 100, "$0.00 left")]),
                ("$0.00", None, [("Credit", 100, "$0.00 left")])):
            self.now += tm.LIMITS_TTL
            (one,), _ = self.asked(self.said(balance, cap), "--limits")
            self.assertEqual([(x["name"], x["percent"], x["text"]) for x in one["credit"]], want)
            self.assertEqual((one["id"], one["name"], one["limits"], one["waiting"], one["week"]["end"]),
                             ("host:openrouter", "OpenRouter", [], "", None))

    def test_an_answer_that_is_not_the_one_known_shows_nothing(self):
        """The amounts are read out of words, so any change of wording must give no figure, never a wrong one."""
        for answer in ("", "not json", "[]", "null", self.said("$7,50"), self.said("7.50"), self.said("$-7.50"), self.said("$7.5"),
                       self.said("$nan"), self.said("$7.50 pending"), self.said("$" + "9" * 400 + ".00"), self.said(details=[]), self.said(details=5),
                       self.said(details=["Credits balance: $7.50", "Credits balance: $8.50"]), self.said(source="guess"),
                       self.said(provider="other"), self.said(windows={}), self.said(cap="$7.50 remaining"),
                       self.said(cap="$30.00 of $20.00 remaining"), self.said(cap="$0.00 of $0.00 remaining")):
            self.now += 86400
            self.assertEqual(self.asked(answer, "--limits"), ([], 1), answer)

    def test_hermes_is_started_only_when_wanted_and_never_offline(self):
        """Asking goes to OpenRouter with the user's own key, so it has the rules of asking Claude Code. Where it has
        found nothing, as with no key, it is tried again in an hour and not at each refresh."""
        self.assertEqual(self.asked(self.said()), ([], 0))
        self.assertEqual(self.asked(self.said(), "--limits", "--offline"), ([], 0))
        self.assertEqual(self.asked(self.said(), "--limits", online=False), ([], 0))
        self.assertEqual(self.asked("", "--limits"), ([], 1))
        self.now += tm.LIMITS_TTL
        self.assertEqual(self.asked(self.said(), "--limits"), ([], 0))
        self.now += tm.CREDIT_RETRY
        self.assertEqual(self.asked(self.said(), "--limits")[1], 1)
        self.assertEqual(self.asked(self.said(), "--limits")[1], 0)
        self.now += 3 * tm.LIMITS_TTL
        (one,), asked = self.asked("", "--limits")
        self.assertEqual((asked, one["credit"][0]["text"]), (1, "$7.50 of $20.00 left"))
        self.assertTrue(one["as_of"])  # the last reading stands, and says its age
        self.now += 86400
        self.assertEqual(self.asked("", "--limits")[1], 1)
        self.now += tm.LIMITS_TTL  # a key taken away was asked for every five minutes for good
        self.assertEqual(self.asked("", "--limits")[1], 0)

    def test_a_moment_without_a_network_does_not_hide_the_credit_for_an_hour(self):
        """With nothing read yet, one ask while the Mac was offline was taken for having no key, so OpenRouter's logo
        was gone for an hour. A key that is missing or refused still waits that long. Hermes 1.1.2's own words."""
        says = "No account usage available for provider 'openrouter': "
        for why, soon in (("the fetch failed: ConnectTimeout.", 1), ("the fetch failed: ConnectError.", 1),
                          ("the fetch failed: ProxyError.", 1), ("\xe9\nthe fetch failed: ConnectError.", 1),
                          (limits.subprocess.TimeoutExpired("hermes", 20), 1),
                          ("the fetch failed: HTTPStatusError: HTTP 503 Service Unavailable.", 1),
                          ("the fetch failed: HTTPStatusError: HTTP 401 Unauthorized.", 0),
                          ("no credential is configured for it.", 0)):
            if os.path.exists(tm.LIMITS_CACHE):
                os.remove(tm.LIMITS_CACHE)
            self.assertEqual(self.asked("", "--limits", error=says + why if isinstance(why, str) else why), ([], 1), why)
            self.now += tm.LIMITS_TTL - 60
            self.assertEqual(self.asked(self.said(), "--limits")[1], 0, why)
            self.now += 60
            found, asked = self.asked(self.said(), "--limits")
            self.assertEqual((len(found), asked), (soon, soon), why)

    def test_a_slow_answer_goes_to_the_credit_and_to_nothing_else(self):
        """Hermes answers while the Claude accounts are being read, and the name its answer was kept under had by then
        become theirs: one time out put a second Claude folder's empty reading in place of the credit, and the logo went."""
        self.asked(self.said(), "--limits")
        self.signed_in(answer(self.now))
        self.write("a.jsonl", self.call("m1", 60))
        reading, unreached = {"plan": "", "asof": self.now, "limits": [], "own_percent": None, "credit": {"left": 3.0, "cap": None}}, True
        for said, want in (((None, unreached), 7.5), ((None, False), 7.5), ((reading, False), 3.0)):
            self.now += tm.LIMITS_TTL
            reached, real = threading.Event(), limits.claude_saved

            def claude(home):
                reached.set()
                return real(home)

            def hermes(now):
                self.assertTrue(reached.wait(10))
                return said
            tm.ONLINE_LOOKUP[0] = True
            with unittest.mock.patch.object(limits, "claude_saved", claude), unittest.mock.patch.object(limits, "claude_asked", return_value=None), \
                    unittest.mock.patch.object(limits, "openrouter_asked", hermes):
                got = tm.read_limits(True, self.now)
            self.assertEqual(got["host:openrouter"]["reading"]["credit"]["left"], want)
            self.assertNotIn("credit", got["claude-code"]["reading"])
            self.assertEqual(json.loads(slurp(tm.LIMITS_CACHE))["host:openrouter"]["reading"]["credit"]["left"], want)

    def test_an_account_s_figures_saved_as_the_credit_are_dropped(self):
        """2.4.1 could save Claude's limits as OpenRouter's, and they were shown as its own until Hermes next answered."""
        self.asked(self.said(), "--limits")
        kept = json.loads(slurp(tm.LIMITS_CACHE))
        kept["host:openrouter"]["reading"] = {"plan": "Pro", "asof": self.now, "own_percent": None, "limits": [
            {"name": "5h", "percent": 38.0, "resets_at": self.now + 3600, "span": 18000}]}
        with open(tm.LIMITS_CACHE, "w") as f:
            json.dump(kept, f)
        self.assertEqual(self.found(), [])
        (one,), asked = self.asked(self.said(), "--limits")  # at once, not in an hour
        self.assertEqual((asked, one["limits"], one["credit"][0]["text"]), (1, [], "$7.50 of $20.00 left"))

    def test_what_hermes_complains_of_does_not_lose_its_answer(self):
        """Its warnings were read as strictly as its answer, and waited for: one stray byte, or a child of its own that
        kept them open, threw a good answer away. Run for real, as a stand-in cannot hold a stream open."""
        hermes = os.path.join(self.tmp, "hermes.sh")
        with open(hermes, "w") as f:
            f.write("#!/bin/sh\nprintf '\\351 warning\\n' >&2\nsleep 5 >/dev/null &\ncat <<'X'\n" + json.dumps(self.said()) + "\nX\n")
        os.chmod(hermes, 0o700)
        with unittest.mock.patch.object(limits, "hermes_programs", return_value=[hermes]), \
                unittest.mock.patch.object(limits, "ASK_SECONDS", 2):
            reading, unreached = limits.openrouter_asked(self.now)
        self.assertEqual((reading and reading["credit"]["left"], unreached), (7.5, False))

    def test_a_reading_turning_a_day_old_offline_is_still_asked_for(self):
        """An ask just short of a day after the last answer set the next an hour on, network or none."""
        self.asked(self.said(), "--limits")
        self.now += 86400 - 120
        down = "the fetch failed: ConnectError."
        self.assertEqual(self.asked("", "--limits", error=down)[1], 1)
        self.now += tm.LIMITS_TTL
        self.assertEqual(self.asked(self.said(), "--limits")[1], 1)

    def test_a_credit_switched_off_is_not_asked_for(self):
        """Hidden at the screen's edge, it was still asked for with the user's own key every five minutes. The
        choice is the widget's alone, so every other figure stays what it was."""
        self.write("a.jsonl", self.call("m1", 60))
        self.asked(self.said(), "--limits")
        self.now += 3 * tm.LIMITS_TTL
        self.assertEqual(self.asked(self.said("$1.00", None), "--limits", "--no-credit")[1], 0)
        tm.ONLINE_LOOKUP[0] = False
        off, on = (json.loads(cli("--summary-json", *flags)) for flags in (["--no-credit"], []))
        self.assertEqual({**off, "generated": ""}, {**on, "generated": ""})
        one, = [x for x in off["widget"] if x["kind"] == "credit"]
        self.assertTrue(one["about"].startswith("$7.50 of $20.00 left, as of "), one["about"])
        self.assertEqual(self.asked(self.said("$1.00", None), "--limits")[1], 1)

    def test_a_credit_switched_off_can_always_be_switched_on(self):
        """Never asked for, and with its last reading gone, it was in no list: nothing was left to switch it on by.
        Then its row went, or changed its heading, as it was switched on and Hermes had nothing to give."""
        self.assertEqual(self.asked(self.said(), "--limits", "--no-credit"), ([], 0))
        for flags in (["--no-credit"], []):
            self.assertEqual([(x["id"], x["kind"], x["left_out"]) for x in json.loads(cli("--summary-json", *flags))["widget"]],
                             [("host:openrouter", "credit", "No credit read yet.")])
        accounts = {"host:openrouter": {"reading": None, "who": "", "weeks": [], "home": ""}}
        slots = {(self.now // tm.SLOT_SECONDS, "host:openrouter", "kimi-k3", "table"): 1.0}
        self.assertEqual([x["kind"] for x in tm.widget_list(slots, accounts, self.now)], ["credit"])

    def test_a_damaged_saved_credit_costs_only_itself(self):
        self.asked(self.said(), "--limits")
        kept = json.loads(slurp(tm.LIMITS_CACHE))
        for cap in ({"left": 5, "of": 1e-320, "resets": ""}, {"left": 9, "of": 1, "resets": ""}, {"left": 5}, 7):
            kept["host:openrouter"]["reading"]["credit"]["cap"] = cap
            with open(tm.LIMITS_CACHE, "w") as f:
                json.dump(kept, f)
            self.assertEqual(self.found(), [], cap)


if __name__ == "__main__":
    unittest.main()
