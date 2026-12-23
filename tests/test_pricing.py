"""Pricing: the rate a call is charged, from the tables and the rules
around them: dated rows, today's rates, long context, fast mode, reading a
dollar figure off a provider's page, the rules each provider's table models,
web search rates, and the name translation that prices a host's or a
harness's spelling of a model at its maker's id.
"""

import datetime as dt
import json
import os
import re
import types
import unittest
import unittest.mock

from helpers import FIXTURES, Base, cli, cost_of, slurp, tm, usage


UTC = dt.timezone.utc


M = 1_000_000


class TestPricing(Base):

    def test_dated_snapshot_suffix(self):
        """claude-haiku-4-5-20251001 fell through to Opus, 5x the true rate."""
        row, ok = tm.lookup("claude-haiku-4-5-20251001")
        self.assertTrue(ok)
        self.assertEqual(row["in"], 1.0)

    def test_a_newer_model_is_never_priced_as_the_older_one(self):
        """The bug the menu bar exposed on 26 September 2026. lookup() used to fall back to "the
        longest known id this one starts with". claude-opus-5-5 starts with claude-opus-5, so a new
        and cheaper model was billed at the old one's rates and reported as recognised, so no
        warning fired."""
        for unknown in ("claude-opus-6", "claude-sonnet-5-7", "claude-haiku-9"):
            with self.subTest(model=unknown):
                _, known = tm.lookup(unknown)
                self.assertFalse(known, f"{unknown} was silently prefix-matched")

    def test_rate_in_force_at_the_time(self):
        """A flat table reprices every past call the day a rate moves."""
        tm.PRICES["test-model"] = [
            {"from": "", "in": 1.0, "out": 1.0, "cache_read_mult": 0.1, "fast": None},
            {"from": "2026-09-01", "in": 10.0, "out": 10.0, "cache_read_mult": 0.1, "fast": None},
        ]
        try:
            before = dt.datetime(2026, 8, 15, tzinfo=dt.timezone.utc)
            after = dt.datetime(2026, 9, 15, tzinfo=dt.timezone.utc)
            self.assertEqual(tm.lookup("test-model", before)[0]["in"], 1.0)
            self.assertEqual(tm.lookup("test-model", after)[0]["in"], 10.0)
            tm.CURRENT_RATES.append(True)
            self.assertEqual(tm.lookup("test-model", before)[0]["in"], 10.0)
        finally:
            del tm.PRICES["test-model"]

    def test_no_cache_counterfactual_pays_for_web_search(self):
        """Leaving searches out understated "saved" by the search bill."""
        c = tm.price_record("claude-opus-5", usage(inp=1000, out=100, searches=10))
        self.assertGreater(c["_no_cache"], 0)
        self.assertAlmostEqual(c["_no_cache"] - c["web_search"],
                               1000 * 5.0 / 1e6 + 100 * 25.0 / 1e6, places=9)


class TestCurrentRates(Base):
    """--current-rates took each model's newest row, so it charged a price announced for a date
    still to come: a gemini-3.8-flash call of 1M in and 1M out cost $4.50 at its own date and $9.00
    "at today's rates", the price Google has set for 2027."""

    def setUp(self):
        super().setUp()
        prices = tm.TABLES["google"].PRICES
        rows = prices["gemini-3.8-flash"]
        # The table's own later row, kept a year ahead whatever day this runs.
        ahead = (dt.date.today() + dt.timedelta(days=365)).isoformat()
        prices["gemini-3.8-flash"] = [rows[0], dict(rows[1], **{"from": ahead})]
        self.addCleanup(prices.__setitem__, "gemini-3.8-flash", rows)
        self.rows = prices["gemini-3.8-flash"]
        self.trial = os.path.join(self.tmp, "trial.jsonl")
        with open(self.trial, "w") as f:
            f.write(json.dumps({"id": "g1", "timestamp": "2026-10-01T10:00:00Z",
                                "provider": "google", "model": "gemini-3.8-flash",
                                "input": 1_000_000, "output": 1_000_000}) + "\n")

    def total(self, *flags):
        return json.loads(cli("--json", "--adapter", "import", "--import", self.trial,
                              "--no-ledger", *flags))["total_usd"]

    def test_todays_rates_are_the_ones_in_force_today(self):
        self.assertEqual((self.rows[0]["in"], self.rows[0]["out"]), (0.75, 3.75))
        self.assertAlmostEqual(self.total(), 4.5, places=9)
        self.assertAlmostEqual(self.total("--current-rates"), 4.5, places=9)

    def test_a_call_with_no_date_is_priced_as_of_today(self):
        self.assertIs(tm.rate_on(self.rows), self.rows[0])
        later = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=400)
        self.assertIs(tm.rate_on(self.rows, later), self.rows[1])
        tm.CURRENT_RATES.append(True)
        self.assertIs(tm.rate_on(self.rows, later), self.rows[0])


class TestLongContextAndSpeed(Base):

    def test_a_provider_with_no_table_is_counted_at_zero_and_flagged(self):
        c = tm.price_record("some-model", usage(inp=1000, out=1000), provider="nobody")
        self.assertEqual(cost_of(c), 0.0)
        self.assertTrue(c["_unknown_model"])
        self.assertEqual(c["_tokens"]["input"], 1000)


# Anthropic: the rules the table models. Its page reader, and the saved
# page that reader is tested on, are in test_lookup.py.


# OpenAI: the rules the table models. Its page reader, and the saved
# page that reader is tested on, are in test_lookup.py.


# Google (Gemini API): the rules the table models. Its page reader, and the saved
# page that reader is tested on, are in test_lookup.py.


# Moonshot (Kimi): the rules the table models. Its page reader, and the saved
# page that reader is tested on, are in test_lookup.py.


# Z.ai (GLM): the rules the table models. Its page reader, and the saved
# page that reader is tested on, are in test_lookup.py.


# MiniMax: the rules the table models. Its page reader, and the saved
# page that reader is tested on, are in test_lookup.py.


# Xiaomi MiMo: the rules the table models. Its page reader, and the saved
# page that reader is tested on, are in test_lookup.py.


# Two engine changes agreed on 2 November 2026: a web search rate that
# starts at a stated instant, and the Priority figures expected_rates() gives
# for a fast row.
#
# Every figure is invented for the test or read from a table; no real usage.

# DeepSeek starts billing Claude Code's searches at 00:00 Beijing time on
# 1 November 2026, which is this instant.
WEB_SEARCH_START = dt.datetime(2026, 10, 31, 16, 0, tzinfo=UTC)


def search_cost(when, provider="deepseek", model="deepseek-flash", searches=1):
    return tm.price_record(model, usage(inp=1, searches=searches), when=when,
                           provider=provider)


class TestDatedWebSearchRate(Base):
    """A table can say when its web search rate starts, and a call's searches
    are priced at the rate in force at the call's own timestamp."""

    def test_a_call_with_no_timestamp_and_current_rates_take_the_rate_now(self):
        """Guards that a call with no timestamp, and every call under
        --current-rates, takes the search rate in force now, as rate_on()
        does for token rates, rather than the oldest entry."""
        self.assertAlmostEqual(search_cost(None)["web_search"], 0.00075, places=12)
        tm.CURRENT_RATES.append(True)
        self.assertAlmostEqual(search_cost(WEB_SEARCH_START - dt.timedelta(days=30))["web_search"],
                               0.00075, places=12)

    def test_the_ledger_keeps_the_time_a_search_is_priced_by(self):
        """Guards that a call read back from the ledger prices its searches
        as it did when read fresh: the row keeps the call's full time."""
        for when in (WEB_SEARCH_START - dt.timedelta(seconds=1), WEB_SEARCH_START):
            row = tm.usage_to_row("m", when, "deepseek-flash", "p", "s",
                                  usage(inp=1, searches=3), provider="deepseek")
            again = tm.price_record("deepseek-flash", tm.row_to_usage(row),
                                    when=tm.parse_time(row["t"]), provider="deepseek")
            self.assertEqual(again["web_search"], search_cost(when, searches=3)["web_search"])

    def test_a_dated_list_starts_with_an_entry_for_always(self):
        """Guards web_search_per_1k() charging a rate before its own start: a call earlier than
        every start takes the first entry, so a list whose first entry was dated ahead (2027, say)
        charged 2026 searches at it."""
        dated = {p: t for p, t in tm.TABLES.items() if getattr(t, "WEB_SEARCH_RATES", None)}
        self.assertIn("deepseek", dated)
        for provider, table in dated.items():
            with self.subTest(provider=provider):
                froms = [r["from"] for r in table.WEB_SEARCH_RATES]
                self.assertEqual(froms[0], "")
                self.assertNotIn("", froms[1:])


# The name translation: host and harness spellings of a model priced at the
# maker's table and id (pricing/names.py, maker_name() in the engine).

NAMES_WHEN = "2026-10-20T10:00:00Z"


# One OpenRouter call to an open-weight model, in the import format.
OPENROUTER_K3 = {"id": "or-1", "timestamp": NAMES_WHEN, "provider": "openrouter",
                 "model": "moonshotai/kimi-k3", "input": 1000, "cache_read": 9000, "output": 500}


class NamesBase(Base):
    def imported(self, *calls):
        """An import file holding these calls, registered as --import would."""
        path = os.path.join(self.tmp, "calls.jsonl")
        with open(path, "w") as f:
            f.write("".join(json.dumps(c) + "\n" for c in calls))
        tm._IMPORTS.append(path)
        return path

    def events(self, ledger=False):
        return list(tm.iter_events(tm.transcripts(), ledger=ledger))

    def maker_cost(self, ev, provider, model):
        """What the event's tokens cost at this table and id, priced directly."""
        tokens = ev["cost"]["_tokens"]
        usage = {"input_tokens": tokens["input"], "output_tokens": tokens["output"],
                 "cache_read_input_tokens": tokens["cache_read"]}
        return tm.price_record(model, usage, "standard", ev["when"], provider)


class TestHostServedOpenWeights(NamesBase):
    def test_openrouter_kimi_k3_prices_at_moonshots_table(self):
        """Guards an open-weight model served by a host being priced at the host's rate, or at
        nothing, instead of its maker's."""
        self.imported(OPENROUTER_K3)
        [ev] = self.events()
        self.assertEqual((ev["provider"], ev["model"]), ("moonshot", "kimi-k3"))
        self.assertEqual(ev["source"], "import")
        self.assertTrue(tm.lookup("kimi-k3", ev["when"], "moonshot")[1])
        want = self.maker_cost(ev, "moonshot", "kimi-k3")
        self.assertGreater(cost_of(want), 0)
        self.assertEqual(ev["cost"], want)

    def test_opencode_zens_free_glm_5_3_flash_prices_at_zais_table(self):
        """Guards OpenCode Zen's free GLM-5.3-Flash being priced at nothing under a "no price
        table" warning, as it was until 1.3.4: OpenCode records it as glm-5.3-flash-free through
        provider opencode, and it is Z.ai's glm-5.3-flash served free, so it must price from Z.ai's
        table."""
        self.imported(dict(OPENROUTER_K3, provider="opencode", model="glm-5.3-flash-free"))
        [ev] = self.events()
        self.assertEqual((ev["provider"], ev["model"]), ("zai", "glm-5.3-flash"))
        self.assertTrue(tm.lookup("glm-5.3-flash", ev["when"], "zai")[1])
        # 1,000 input at $0.15, 9,000 cache reads at $0.03, 500 output at $0.50.
        self.assertAlmostEqual(cost_of(ev["cost"]), 0.00015 + 0.00027 + 0.00025, places=12)
        self.assertEqual(tm.maker_name("opencode", "opencode", "glm-5.3-flash-free"),
                         ("zai", "glm-5.3-flash"))
        self.assertEqual(tm.maker_name("opencode", "opencode", "big-pickle"),
                         ("opencode", "big-pickle"))

    def test_kimi_code_bare_k3_is_moonshots_kimi_k3_for_that_harness_only(self):
        """Guards Kimi Code's bare "k3" (the model as sent, never the alias kimi-code/k3) pricing
        at Moonshot's fallback as an unrecognised id, and guards the opposite mistake: another
        harness's "k3" being caught by a mapping that belongs to Kimi Code alone."""
        self.assertEqual(tm.maker_name("kimi-code", "moonshot", "k3"), ("moonshot", "kimi-k3"))
        self.assertEqual(tm.maker_name("import", "moonshot", "k3"), ("moonshot", "k3"))
        self.assertEqual(tm.maker_name("opencode", "moonshot", "k3"), ("moonshot", "k3"))
        self.assertFalse(tm.lookup("k3", None, "moonshot")[1])

    def test_status_line_session_cost_uses_the_makers_name_too(self):
        """Guards the status line's session cost (session_totals()) pricing a host's spelling
        differently from every report, which go through iter_events(): both must price OpenRouter's
        moonshotai/kimi-k3 as Moonshot's kimi-k3."""
        path = self.imported(OPENROUTER_K3)
        [ev] = self.events()
        tm.transcripts()
        total, _ = tm.session_totals(path)
        want = cost_of(self.maker_cost(ev, "moonshot", "kimi-k3"))
        self.assertGreater(want, 0)
        self.assertAlmostEqual(total, want, places=12)
        self.assertAlmostEqual(total, cost_of(ev["cost"]), places=12)


class TestUnmappedIds(NamesBase):
    def test_an_unmappable_id_stays_with_the_lookup(self):
        """Guards the translation guessing. OpenRouter's anthropic/claude-sonnet-4.5 is a frontier
        model bought per token through a host, which keeps the host's price: it is not in the map,
        so it passes through as recorded and is priced by the online lookup's saved rate, labelled
        as looked up."""
        self.assertEqual(tm.maker_name("import", "openrouter", "anthropic/claude-sonnet-4.5"),
                         ("openrouter", "anthropic/claude-sonnet-4.5"))
        with open(tm.PRICE_CACHE, "w") as f:
            json.dump({"fetched": {"openrouter:anthropic/claude-sonnet-4.5": {
                "rows": [{"from": "", "in": 3.0, "out": 15.0, "cache_read_mult": 0.1,
                          "fast": None}],
                "via": "a saved lookup", "checked": "2026-10-20"}}, "misses": {}}, f)
        self.imported(dict(OPENROUTER_K3, model="anthropic/claude-sonnet-4.5"))
        [ev] = self.events()
        self.assertEqual((ev["provider"], ev["model"]),
                         ("openrouter", "anthropic/claude-sonnet-4.5"))
        row, recognised = tm.lookup(ev["model"], ev["when"], ev["provider"])
        self.assertTrue(recognised)
        self.assertEqual(row["_via"], "a saved lookup")
        # 1,000 input at $3, 9,000 cache reads at $0.30, 500 output at $15.
        self.assertAlmostEqual(cost_of(ev["cost"]), 0.003 + 0.0027 + 0.0075, places=12)

    def test_an_id_its_recorded_table_lists_is_never_moved(self):
        """Guards the translation changing a price the engine already gets
        right: an id the recorded table lists (exactly, by alias or by
        snapshot) keeps that table's price even if a mapping names it."""
        bad = {("", "moonshot", "kimi-k3"): ("zai", "glm-5.3"),
               ("", "openai", "gpt-4-turbo"): ("zai", "glm-5.3")}
        with unittest.mock.patch.dict(tm.NAMES, bad):
            self.assertEqual(tm.maker_name("import", "moonshot", "kimi-k3"), ("moonshot", "kimi-k3"))
            self.assertEqual(tm.maker_name("codex", "openai", "gpt-4-turbo"),
                             ("openai", "gpt-4-turbo"))


class TestFreshAndLedger(NamesBase):
    def test_the_same_call_prices_the_same_fresh_and_from_the_ledger(self):
        """Guards a call costing one thing while its log exists and another once only the ledger
        holds it."""
        self.imported(OPENROUTER_K3)
        [fresh] = self.events(ledger=False)

        with open(self.ledger, "w") as f:
            f.write(json.dumps({"i": "or-1", "t": NAMES_WHEN, "m": "moonshotai/kimi-k3",
                                "pv": "openrouter", "a": "import",
                                "in": 1000, "r": 9000, "o": 500}) + "\n")
        tm._IMPORTS.clear()
        [restored] = self.events(ledger=True)
        self.assertTrue(restored.get("ledger_only"))
        self.assertEqual((restored["provider"], restored["model"]), ("moonshot", "kimi-k3"))
        self.assertEqual(restored["cost"], fresh["cost"])

    def test_the_ledger_keeps_the_spelling_as_recorded(self):
        """Guards the translation being written into the ledger, which would freeze today's map
        into history: a mapping corrected later could never reach rows already written."""
        self.imported(OPENROUTER_K3)
        self.events(ledger=True)
        [row] = tm.read_ledger().values()
        self.assertEqual((row["m"], row["pv"]), ("moonshotai/kimi-k3", "openrouter"))


class TestUnregisteredTables(NamesBase):
    def test_a_mapping_to_an_unregistered_table_passes_through(self):
        """Guards a spelling recorded before its table is registered (MiniMax and MiMo until 2
        November 2026) raising an error or pricing at another table: it passes through as recorded,
        without an error, and starts to map once the table is in TABLES."""
        spelling = ("", "openrouter", "example/open-model")
        with unittest.mock.patch.dict(tm.NAMES, {spelling: ("example", "open-model")}):
            self.assertNotIn("example", tm.TABLES)
            self.assertEqual(tm.maker_name("import", "openrouter", "example/open-model"),
                             ("openrouter", "example/open-model"))
            table = types.SimpleNamespace(
                PROVIDER="example", SNAPSHOT=r"(?!)",
                PRICES={"open-model": [{"from": "", "in": 1.0, "out": 2.0,
                                        "cache_read_mult": 0.1, "fast": None}]})
            with unittest.mock.patch.dict(tm.TABLES, {"example": table}):
                self.assertEqual(tm.maker_name("import", "openrouter", "example/open-model"),
                                 ("example", "open-model"))


class TestTheMap(unittest.TestCase):
    def test_every_entry_names_an_id_its_table_lists(self):
        """Guards a mapping that is silently skipped because its maker's table renamed or dropped
        the id it points at: every entry whose table is registered must point at an id that table
        lists, and no target may itself be a key, so translating twice changes nothing."""
        for key, (table, mid) in tm.NAMES.items():
            with self.subTest(key=key):
                self.assertEqual(len(key), 3)
                if table in tm.TABLES:
                    self.assertTrue(tm.table_name(tm.TABLES[table], mid), (table, mid))
                self.assertNotIn((key[0], table, mid), tm.NAMES)
                self.assertNotIn(("", table, mid), tm.NAMES)


def local(*parts):
    """A local wall-clock time as an aware datetime. Token rates change at
    the start of a row's day in local time (rate_on()), so the instants on
    either side of a cut-off are built here and hold in every time zone."""
    return dt.datetime(*parts).astimezone()


class TestMistralPageReader(unittest.TestCase):
    def test_stripping_scripts_takes_one_pass(self):
        """page_rates() dropped <script> and <style> blocks with
        re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S), which rescans to
        the end of the page from every <script with no closing tag: 280 KB of them took 35 seconds,
        and the daily check's deadline could not end the wait, as the pattern holds the interpreter
        lock. _drop_blocks() gives the same text in one pass."""
        import inspect
        from pricing import mistral
        pattern = r"<script.*?</script>|<style.*?</style>"
        for text in ("a<script>x</script>b<style>y</style>c", "<script>never closed<style>s</style>z",
                     "<style>a</style><script>b", "<scriptx</script><style</style>", "plain", "",
                     "<script><style></script></style>", "<style><script></style></script>"):
            self.assertEqual(mistral._drop_blocks(text), re.sub(pattern, " ", text, flags=re.S), text)
        hostile = "<script" * 200000
        self.assertEqual(mistral._drop_blocks(hostile), hostile)
        self.assertNotIn(".*?</script>", inspect.getsource(mistral))

    def test_a_far_tag_is_not_looked_for_again_at_every_block(self):
        """_drop_blocks() first searched for both tags afresh after every block it dropped, so a
        page of many <script> blocks with one <style at its end scanned to that <style once per
        block: the quadratic work the one pass was written to end."""
        from pricing import mistral

        class Counted(str):
            scanned = 0

            def find(self, sub, start=0):
                at = str.find(self, sub, start)
                Counted.scanned += (len(self) if at < 0 else at + len(sub)) - start
                return at

        page = Counted("<script>x</script>" * 5000 + "<style>y</style>")
        self.assertEqual(mistral._drop_blocks(page), " " * 5001)
        self.assertLess(Counted.scanned, 4 * len(page))


class TestPublishedPriceList(Base):
    def test_docs_prices_matches_the_tables(self):
        """docs/prices.md is generated; it must never drift from what prices."""
        path = os.path.join(os.path.dirname(FIXTURES), "..", "docs", "prices.md")
        self.assertEqual(slurp(path, encoding="utf-8"), tm.price_listing(markdown=True),
                         "regenerate: python3 tokenmeter.py --list-prices --markdown > docs/prices.md")

    def test_readme_price_table_matches_the_tables(self):
        """README's price table said 18 and 38 models, checked 26 Sep 2026, while the tables held
        19 and 39, checked on 6 October, and the sentence above it already said 19: nothing tied it
        to the tables."""
        readme = slurp(os.path.join(os.path.dirname(FIXTURES), "..", "README.md"),
                       encoding="utf-8")
        head = "| Provider | Models | Page checked | Against real bills |"
        self.assertIn(head, readme)
        rows = []
        for line in readme.split(head, 1)[1].splitlines()[2:]:
            if not line.startswith("|"):
                break
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        self.assertEqual(len(rows), len(tm.TABLES), "one row per price table")

        for row, (provider, table) in zip(rows, tm.TABLES.items()):
            v = tm.verification(provider)
            retired = len(getattr(table, "RETIRED", {}))
            models = (f"{len(table.PRICES)} ({retired} retired)" if retired
                      else str(len(table.PRICES)))
            want = [models, v["pretty"], "**yes**" if v["measured"] else "not yet"]
            self.assertTrue(row[0] == table.NAME or row[0].startswith(table.NAME + " ("),
                            f"README's row {row[0]!r} should be {table.NAME}'s")
            self.assertEqual(row[1:], want, f"README's {table.NAME} row")

        anthropic = f"Anthropic: all {len(tm.TABLES['anthropic'].PRICES)} models"
        self.assertTrue(anthropic in readme, f"README should say {anthropic!r}")
        names = [t.NAME for t in tm.TABLES.values() if not t.MEASURED]
        second = ", ".join(names[:-1]) + " and " + names[-1] + "."
        self.assertTrue(second in readme, f"README's second level should name {second!r}")


class TestListPricesCacheWrites(Base):
    # A table whose defaults bill cache writes (1.25x for 5 minutes, 2x for
    # 1 hour, as Anthropic's do), with one row that has no cache discount and
    # one that has.
    TABLE = types.SimpleNamespace(
        NAME="Example", SOURCE="https://example.com/pricing", VERIFIED_ON="2026-11-01",
        MEASURED=False, CACHE_WRITE_5M_MULT=1.25, CACHE_WRITE_1H_MULT=2.0,
        PRICES={
            "no-discount-model": [{"from": "", "in": 3.0, "out": 15.0,
                                   "cache_read_mult": 1.0, "fast": None}],
            "discounted-model": [{"from": "", "in": 3.0, "out": 15.0,
                                  "cache_read_mult": 0.1, "fast": None}],
        })

    def rows(self, markdown):
        with unittest.mock.patch.dict(tm.TABLES, {"example": self.TABLE}, clear=True):
            text = tm.price_listing(markdown=markdown)
        return {name: next(line for line in text.splitlines() if name in line)
                for name in self.TABLE.PRICES}

    def test_a_row_with_no_cache_discount_lists_no_cache_writes(self):
        """Guards --list-prices (and so docs/prices.md) printing a 5-minute or 1-hour cache-write
        price the maker never published, taken from the table's default write multiples, for a row
        whose cache_read_mult is 1.0."""
        md = self.rows(markdown=True)
        cells = [c.strip() for c in md["no-discount-model"].strip("|").split("|")]
        self.assertEqual(cells[1:5], ["$3", "-", "-", "$15"])
        self.assertNotIn("cache write", cells[5])
        cells = [c.strip() for c in md["discounted-model"].strip("|").split("|")]
        self.assertEqual(cells[1:5], ["$3", "$0.30", "$3.75", "$15"])
        self.assertIn("1-hour cache write $6", cells[5])

        plain = self.rows(markdown=False)
        self.assertNotIn("cache write", plain["no-discount-model"])
        self.assertIn("1-hour cache write $6", plain["discounted-model"])

        row = self.TABLE.PRICES["no-discount-model"][0]
        self.assertEqual(tm.write_mults(row, self.TABLE), (1.25, 2.0))


class TestMistralLarge4DatedRows(Base):
    """Mistral Large 4's three prices, each from the day the table starts
    it: the launch sale, $1.36 from 21 October 2026, $0.70 from 1 November
    2026 (pricing/mistral.py gives the archive captures behind each day)."""

    NOW = (0.70, 2.10, 0.07)

    def cost(self, when, model="mistral-large-4"):
        return cost_of(tm.price_record(model, usage(inp=M, out=M, read=M), when=when,
                                       provider="mistral"))

    def test_a_call_with_no_timestamp_takes_todays_price(self):
        """Guards a call with no timestamp, or under --current-rates, being
        priced at the launch sale, the first row, rather than the price in
        force now."""
        self.assertAlmostEqual(self.cost(None), sum(self.NOW), places=9)
        tm.CURRENT_RATES.append(True)
        self.assertAlmostEqual(self.cost(local(2026, 10, 10, 12, 0)), sum(self.NOW), places=9)


class TestMoonshotRules(Base):
    def cost(self, model, when=None, **kw):
        return tm.price_record(model, usage(**kw), when=when, provider="moonshot")

    def test_one_output_price_whatever_the_thinking(self):
        """The page prints one output price per model, thinking or not, so
        thinking tokens must cost exactly what other output does."""
        plain = self.cost("kimi-k2.6", out=1_000_000)
        thinking = self.cost("kimi-k2.6", out=1_000_000, think=600_000)
        self.assertAlmostEqual(cost_of(plain), 4.00, places=9)
        self.assertAlmostEqual(cost_of(thinking), cost_of(plain), places=9)


class TestGoogleRules(Base):
    def test_aliases_and_snapshots_reach_their_rows(self):
        """Google spells some ids two ways, and stable versions carry -001.
        Each spelling must reach the same row, recognised; an unmatched one
        was priced at the fallback with a warning."""
        for alias, mid in (("gemini-3.1-pro-preview-customtools", "gemini-3.1-pro-preview"),
                           ("gemini-2.5-flash-preview-09-25", "gemini-2.5-flash-preview-09-2025"),
                           ("gemini-2.5-flash-lite-06-17", "gemini-2.5-flash-lite-preview-06-17"),
                           ("gemini-2.0-flash-001", "gemini-2.0-flash"),
                           ("gemini-2.0-flash-lite-001", "gemini-2.0-flash-lite"),
                           ("gemini-1.5-flash-8b-001", "gemini-1.5-flash-8b")):
            row, ok = tm.lookup(alias, provider="google")
            self.assertTrue(ok, alias)
            self.assertEqual(row, tm.TABLES["google"].PRICES[mid][-1], alias)


if __name__ == "__main__":
    unittest.main(verbosity=2)
