"""The daily price check: each provider's live pricing page reread at most
once a day, after the report is out, and the note that says when the page
last agreed with the table, or warns when it stopped agreeing.

Every table here is a fake built in the test, so nothing depends on the
figures in pricing/, and every fetch is faked: urlopen itself is refused
wherever a run could reach it.
"""

import contextlib
import datetime as dt
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import types
import unittest.mock

from helpers import Base, cli, record, tm


REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = dt.date.today()


def pretty(day):
    return day.strftime("%d %b %Y").lstrip("0")


def row(inp, out, cached=0.1, frm=""):
    return {"from": frm, "in": inp, "out": out, "cache_read_mult": cached, "fast": None}


def fake_table(key, name, prices, retired=None, verified=None, measured=False, reader=True):
    """A price table shaped as pricing/ shapes one, whose page is the JSON
    text its fetch returns for its SOURCE: {"rates": ..., "unlisted": ...}."""
    t = types.SimpleNamespace(
        NAME=name, SOURCE=f"https://pricing.example/{key}", MEASURED=measured,
        VERIFIED_ON=(verified or TODAY - dt.timedelta(days=10)).isoformat(),
        CACHE_WRITE_5M_MULT=1.25, CACHE_WRITE_1H_MULT=2.0, SNAPSHOT=r"-\d{8}$",
        PRICES=prices, RETIRED=retired or {})
    if reader:
        def page_rates(fetch, tables, want=None):
            page = json.loads(fetch(t.SOURCE))
            return page["rates"], page.get("unlisted", [])
        t.page_rates = page_rates
    return t


def page(rates, unlisted=()):
    return json.dumps({"rates": rates, "unlisted": list(unlisted)})


ALPHA = {"alpha-big": [row(3, 15)]}
ALPHA_PAGE = page({"alpha-big": {"in": 3, "out": 15, "cached": 0.3}})


class Pages(Base):
    """A run whose tables are the test's own fakes and whose fetch answers
    from self.pages (an exception there is raised), recording each address."""

    def setUp(self):
        super().setUp()
        self.pages = {}
        self.fetched = []
        tables = unittest.mock.patch.dict(tm.TABLES, {"alpha": fake_table("alpha", "Alphaco", ALPHA)},
                                          clear=True)
        tables.start()
        self.addCleanup(tables.stop)
        self.pages["https://pricing.example/alpha"] = ALPHA_PAGE

        def refuse(*args, **kw):
            raise AssertionError("urlopen was reached: a fetch that was not faked")
        net = unittest.mock.patch("urllib.request.urlopen", refuse)
        net.start()
        self.addCleanup(net.stop)

    def fetch(self, url):
        self.fetched.append(url)
        got = self.pages.get(url, OSError(f"no page at {url}"))
        if isinstance(got, Exception):
            raise got
        return got

    def state(self, provider="alpha"):
        with open(tm.PRICE_CACHE) as f:
            return json.load(f)[tm.DAILY_CHECK_KEY][provider]

    def note(self, provider="alpha", used=("alpha-big",)):
        tm._PRICE_STATE["loaded"] = False
        name = tm.TABLES[provider].NAME
        groups = {"provider": {provider: {}}, "provider_model": {(provider, model): {} for model in used}}
        found = [n for n in tm.report_notes(groups, []) if name in n[1]]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def save_state(self, **state):
        full = {"tried": "", "matched": "", "differs": [], "unlisted": [], "differs_since": "",
                "error": "", "failures": 0, "failing_since": ""}
        full.update(state)
        with open(tm.PRICE_CACHE, "w") as f:
            json.dump({"fetched": {}, "misses": {}, tm.DAILY_CHECK_KEY: {"alpha": full}}, f)
        tm._PRICE_STATE["loaded"] = False


class TestCheckPricesOutput(Pages):
    """--check-prices, now that its comparison is shared with the daily check."""

    def setUp(self):
        super().setUp()
        tm.TABLES.update({
            "beta": fake_table("beta", "Betaco", {
                "beta-one": [row(1, 5)], "beta-two": [row(2, 8)], "beta-gone": [row(1, 1)],
                "beta-dated": [row(1, 2), row(1.5, 3, frm="2026-06-01")]}),
            "gamma": fake_table("gamma", "Gammaco", {"gamma-one": [row(1, 2)]}),
            "delta": fake_table("delta", "Deltaco", {"delta-one": [row(1, 2)]}),
            "omega": fake_table("omega", "Omegaco", {"omega-one": [row(1, 2)]}, reader=False),
        })
        tm.TABLES["alpha"].PRICES = dict(ALPHA, **{"alpha-old": [row(2, 10)]})
        tm.TABLES["alpha"].RETIRED = {"alpha-old": "2026-01-01"}
        self.pages.update({
            "https://pricing.example/beta": page({
                "beta-one": {"in": 1, "out": 6, "cached": 0.1},
                "beta-two": {"in": 2, "out": 8, "cached": 0.2},
                "beta-dated": {"in": 1.5, "out": 3, "cached": 0.15, "_history": [
                    {"from": "", "in": 1, "out": 2, "cached": 0.1},
                    {"from": "2026-06-01", "in": 1.5, "out": 3, "cached": 0.15},
                    {"from": "2026-09-01", "in": 2, "out": 4}]}},
                unlisted=["beta-new"]),
            "https://pricing.example/gamma": OSError("no network"),
            "https://pricing.example/delta": page({}),
        })

    def run_check(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = tm.check_prices(fetch=self.fetch)
        return code, buf.getvalue()

    def test_a_current_model_missing_from_the_page_fails_the_check(self):
        """A current model the page does not list was printed dim while the
        check exited 0, said "Everything matches" and recorded the day as
        matched, so a table the reader could no longer see passed quietly.
        It now exits 1 and the day is recorded as differing for that model,
        which the note warns whoever used it about; the retired alpha-old, also missing,
        still passes (test_a_clean_check_exits_0_with_its_closing_line)."""
        for key in ("beta", "gamma", "delta", "omega"):
            del tm.TABLES[key]
        tm.TABLES["alpha"].PRICES["alpha-small"] = [row(1, 2)]
        code, out = self.run_check()
        self.assertIn("not found on the page: alpha-small", out)
        self.assertEqual(code, 1)
        self.assertNotIn("Everything matches", out)
        state = self.state()
        self.assertEqual((state["matched"], state["differs"]), ("", ["alpha-small"]))
        level, text = self.note(used=("alpha-small",))
        self.assertEqual(level, "warn")
        self.assertIn("alpha-small", text)


class TestDailyCheck(Pages):
    """When the pages are read, and when they are not."""

    def setUp(self):
        super().setUp()
        tm.ONLINE_LOOKUP[0] = True
        real = tm.fetch_text
        tm.fetch_text = lambda url, timeout=20: self.fetch(url)
        self.addCleanup(setattr, tm, "fetch_text", real)

    def test_a_page_that_never_answers_does_not_hold_the_run(self):
        """A hung connection would hold the menu bar's run, which waits for the process to end."""
        gate = threading.Event()
        self.addCleanup(gate.set)

        def hang(url):
            gate.wait(30)
            return ALPHA_PAGE
        start = time.monotonic()
        tm.daily_price_check(fetch=hang, deadline=0.2)
        self.assertLess(time.monotonic() - start, 5)
        state = self.state()
        self.assertEqual(state["failures"], 1)
        self.assertIn("no answer within", state["error"])


class TestOffline(Pages):
    """--offline and TOKENMETER_OFFLINE=1 make no request at all."""

    def test_offline_makes_no_request(self):
        """With the lookup off the daily check returns before anything is fetched: the fetch fails
        the test if it is called, and so does urlopen, for every kind of report."""
        def forbidden(url, timeout=20):
            self.fail(f"fetched {url} while offline")
        real = tm.fetch_text
        tm.fetch_text = forbidden
        self.addCleanup(setattr, tm, "fetch_text", real)
        self.write("a.jsonl", record("msg_1", out=1000))
        for argv in ([], ["--json"], ["--summary-json"]):
            with unittest.mock.patch.dict(os.environ, {tm.OFFLINE_ENV: "1"}):
                tm.ONLINE_LOOKUP[0] = tm.online_by_default()
                cli(*argv)
            with unittest.mock.patch.dict(os.environ, {tm.OFFLINE_ENV: ""}):
                tm.ONLINE_LOOKUP[0] = tm.online_by_default()
                cli("--offline", *argv)
        self.assertEqual(tm.daily_price_check(fetch=forbidden), [])
        self.assertFalse(os.path.exists(tm.PRICE_CACHE))

    def run_engine(self, *argv, **env):
        """tokenmeter.py as its own process, sealed in the temp folder (a copy
        of the engine, so its exchange-rate file lands there too), through a
        wrapper that refuses every request and prints each address."""
        here = os.path.join(self.tmp, "engine")
        os.makedirs(here, exist_ok=True)
        shutil.copy(os.path.join(REPO, "tokenmeter.py"), here)
        with open(os.path.join(here, "counted.py"), "w") as f:
            f.write("import runpy, sys, urllib.request\n"
                    "def refuse(req, *args, **kw):\n"
                    "    sys.stderr.write('request: %s\\n' % getattr(req, 'full_url', req))\n"
                    "    raise OSError('no network in tests')\n"
                    "urllib.request.urlopen = refuse\n"
                    "sys.argv = sys.argv[1:]\n"
                    "runpy.run_path(sys.argv[0], run_name='__main__')\n")
        sealed = {k: v for k, v in os.environ.items()
                  if not k.startswith("TOKENMETER_")
                  and k not in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_DATA_HOME", "OPENCODE_DB")}
        sealed.update(HOME=self.tmp, PYTHONPATH=REPO,
                      TOKENMETER_CLAUDE_PROJECTS=os.path.join(self.tmp, "projects"),
                      TOKENMETER_LEDGER=self.ledger, TOKENMETER_PRICE_CACHE=tm.PRICE_CACHE,
                      TOKENMETER_CURRENCY="USD", CODEX_HOME=os.path.join(self.tmp, "no-codex"),
                      XDG_DATA_HOME=os.path.join(self.tmp, "no-xdg"))
        sealed.update(env)
        done = subprocess.run([sys.executable, os.path.join(here, "counted.py"),
                               os.path.join(here, "tokenmeter.py")] + list(argv),
                              capture_output=True, text=True, env=sealed, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        return [u for u in re.findall(r"request: (\S+)", done.stderr) if u != tm.FX_URL]

    def test_a_real_process_offline_makes_no_request(self):
        """The same as a new process sees it, with the real tables: no page
        request with TOKENMETER_OFFLINE=1 or with --offline, while the same
        run online asks for the pages once and, the same day, not again."""
        self.write("a.jsonl", record("msg_1", out=1000))
        self.assertEqual(self.run_engine("--summary-json", TOKENMETER_OFFLINE="1"), [])
        self.assertEqual(self.run_engine("--offline", TOKENMETER_OFFLINE=""), [])
        self.assertFalse(os.path.exists(tm.PRICE_CACHE))
        self.assertTrue(self.run_engine("--summary-json", TOKENMETER_OFFLINE=""))
        self.assertEqual(self.run_engine("--json", TOKENMETER_OFFLINE=""), [])


class TestTheNote(Pages):
    """What the note says in each state, with VERIFIED_ON's wording kept."""

    def base(self):
        return f"Alphaco rates checked {pretty(TODAY - dt.timedelta(days=10))} " \
               "(published rates, not yet checked against a real bill)"

    def setUp(self):
        super().setUp()
        tm.ONLINE_LOOKUP[0] = True

    def check(self, text):
        self.pages["https://pricing.example/alpha"] = text
        tm.daily_price_check(fetch=self.fetch)

    def test_a_difference_warns_and_names_the_models(self):
        """A page that stopped agreeing must not leave a calm "matched" line
        standing: the note becomes a warning naming what differs and what the
        table lacks, and says to run --check-prices."""
        self.check(ALPHA_PAGE)
        self.check_tomorrow(page({"alpha-big": {"in": 4, "out": 15, "cached": 0.4}},
                                 unlisted=["alpha-new"]))
        level, text = self.note()
        self.assertEqual(level, "warn")
        self.assertTrue(text.startswith(self.base()), text)
        self.assertEqual(text, f"{self.base()}; since {pretty(TODAY)} the live page differs for "
                               "alpha-big and lists alpha-new, which the table lacks; "
                               "run --check-prices")
        self.assertNotIn("matched", text)

    def check_tomorrow(self, text):
        """A check on the next day: the last one's date moved back a day."""
        with open(tm.PRICE_CACHE) as f:
            data = json.load(f)
        data[tm.DAILY_CHECK_KEY]["alpha"]["tried"] = (TODAY - dt.timedelta(days=1)).isoformat()
        with open(tm.PRICE_CACHE, "w") as f:
            json.dump(data, f)
        tm._PRICE_STATE["loaded"] = False
        self.check(text)

    def test_a_model_the_table_has_since_gained_is_not_said_to_be_missing(self):
        """An update that added grok-5-beta went on saying the table lacked it until the next day."""
        self.save_state(tried=TODAY.isoformat(), unlisted=["alpha-big"], differs_since=TODAY.isoformat())
        self.assertNotIn("lacks", self.note()[1])

    def test_an_unreadable_page_warns_whatever_it_listed_before(self):
        """The differences of the last good read are kept through failures.
        With one in a model nobody here used, the note stopped at that, as
        information, and never said the page had since been unreadable."""
        since = TODAY - dt.timedelta(days=20)
        self.save_state(tried=TODAY.isoformat(), unlisted=["alpha-new"], differs_since=since.isoformat(),
                        failures=20, failing_since=since.isoformat(), error="OSError: timed out")
        self.assertEqual(self.note(), ("warn", f"{self.base()}; since {pretty(since)} the live page lists "
                                               "alpha-new, which the table lacks; live page could not be read "
                                               f"since {pretty(since)}; run --check-prices"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
