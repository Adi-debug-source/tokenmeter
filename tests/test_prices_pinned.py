"""Every published rate, one line each in pinned_rates.txt.

A figure there is what the provider's own page prints, never a copy of the
table, so a slip in either one fails. pricing/<provider>.py says which page
and which day. A rate change is a new dated row in the table and a new line
there; see pricing/README.md.
"""

import datetime as dt
import os
import unittest

from helpers import Base, noon, slurp, tm, usage

M = 1_000_000
PINS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pinned_rates.txt")
PEAK = dt.datetime(2026, 9, 2, 8, tzinfo=dt.timezone.utc)   # a Wednesday, in DeepSeek's peak
OFF_PEAK = PEAK.replace(hour=12)


def pins():
    """(provider, model, first day, {"standard" or "fast": [(over, rates)]},
    retirement day, other names) for each line of pinned_rates.txt."""
    for line in slurp(PINS).splitlines():
        if not line or line.startswith("#"):
            continue
        provider, model, start, *rest = line.split()
        tiers, retired, names = {"standard": [], "fast": []}, None, []
        for word in rest:
            key, _, value = word.partition("=")
            if key == "retired":
                retired = value
            elif key == "aka":
                names = value.split(",")
            else:
                speed, _, over = key.partition(">")
                tiers[speed].append((int(over or 0), [float(x) for x in value.split("/")]))
        yield provider, model, start.strip("-"), tiers, retired, names


class TestPublishedRates(Base):
    def charges(self, provider, model, when, speed, prompt):
        """What a call of this many prompt tokens pays per million tokens:
        [input, output, cache read, 5-minute write, 1-hour write]."""
        part = prompt // 3
        got = []
        for write in ("w5", "w1"):
            c = tm.price_record(model, usage(inp=prompt - 2 * part, read=part, out=1000, **{write: part}),
                                speed, when=when, provider=provider)
            self.assertFalse(c["_unknown_model"], f"{model} falls back to another model's rates")
            got.append(c)
        c, other = got
        return [c["input"] / (prompt - 2 * part) * M, c["output"] * 1000, c["cache_read"] / part * M,
                c["cache_write"] / part * M, other["cache_write"] / part * M]

    def test_every_rate_is_charged_as_published(self):
        """A mistyped figure, a missing or extra model or dated row, a fast or
        long-context price the page does not print, a price change on the wrong
        day, or a threshold off by one token. Each line is priced through the
        engine, on the last day of its own row and on its first."""
        rows = list(pins())
        for provider, table in tm.TABLES.items():
            self.assertEqual({(m, r["from"]) for m, rs in table.PRICES.items() for r in rs},
                             {(p[1], p[2]) for p in rows if p[0] == provider}, provider)
        starts = {}
        for provider, model, start, *_ in rows:
            starts.setdefault((provider, model), []).append(start)
        for provider, model, start, tiers, _, names in rows:
            later = [s for s in starts[provider, model] if s > start]
            days = [noon(start)] if start else []
            days += [noon(later[0]) - dt.timedelta(days=1)] if later else [] if start else [PEAK]
            for speed in ("standard", "fast"):
                steps = tiers[speed] or tiers["standard"]
                for i, (over, want) in enumerate(steps):
                    top = steps[i + 1][0] if i + 1 < len(steps) else 3 * M
                    for prompt in {over + 1 if over else 3000, top}:
                        for day in days:
                            for name in [model, *names]:
                                with self.subTest(model=name, speed=speed, prompt=prompt, day=str(day)):
                                    got = self.charges(provider, name, day, speed, prompt)
                                    for g, w in zip(got, want):
                                        self.assertAlmostEqual(g, w, places=7)

    def test_retired_models_and_their_dates(self):
        """A retired model called current, or a current one retired."""
        want = {}
        for provider, model, _, _, retired, _ in pins():
            if retired:
                want.setdefault(provider, {})[model] = retired
        self.assertEqual({p: dict(t.RETIRED) for p, t in tm.TABLES.items()
                          if getattr(t, "RETIRED", None)}, want)

    def test_other_names_are_all_pinned(self):
        """An alias added or dropped without anyone checking its price."""
        want = {(p, a, m) for p, m, _, _, _, names in pins() for a in names}
        self.assertEqual({(p, a, m) for p, t in tm.TABLES.items()
                          for a, m in getattr(t, "ALIASES", {}).items()}, want)

    def test_an_unknown_model_is_priced_at_its_makers_fallback_and_flagged(self):
        """A model no table knows must not be free, nor priced at a retired or
        cheaper model than the maker's current one, nor go unmarked."""
        want = {"anthropic": "claude-opus-5", "openai": "gpt-6-astra", "google": "gemini-3.1-pro-preview",
                "xai": "grok-4.7", "deepseek": "deepseek-v4-pro", "mistral": "mistral-large-4",
                "moonshot": "kimi-k3", "zai": "glm-5.3", "minimax": "MiniMax-M4", "mimo": "mimo-v2.6-pro",
                "qwen": "qwen4-max"}
        u = usage(inp=1000, read=1000, out=1000)
        for provider in tm.TABLES:
            with self.subTest(provider=provider):
                got = tm.price_record("no-such-model", u, when=PEAK, provider=provider)
                known = tm.price_record(want[provider], u, when=PEAK, provider=provider)
                self.assertTrue(got["_unknown_model"])
                self.assertFalse(known["_unknown_model"])
                self.assertEqual([got[c] for c in tm.COMPONENTS], [known[c] for c in tm.COMPONENTS])

    def test_only_deepseek_is_cheaper_off_peak(self):
        """DeepSeek charges half outside 01:00 to 04:00 and 06:00 to 10:00 UTC,
        Monday to Friday. No other page prints a time-of-day price."""
        for provider, table in tm.TABLES.items():
            for model, rows in table.PRICES.items():
                self.assertEqual("off_peak" in rows[0], provider == "deepseek", model)
        u = usage(inp=M, read=M, out=M)
        day = dt.datetime(2026, 9, 2, tzinfo=dt.timezone.utc)
        full = tm.price_record("deepseek-flash", u, when=PEAK, provider="deepseek")
        for when, share in ((day.replace(hour=1), 1), (day.replace(hour=3, minute=59), 1),
                            (day.replace(hour=4), 0.5), (day.replace(hour=6), 1),
                            (day.replace(hour=10), 0.5), (day.replace(hour=0), 0.5),
                            (PEAK + dt.timedelta(days=3), 0.5), (PEAK + dt.timedelta(days=4), 0.5),
                            (PEAK + dt.timedelta(days=2), 1), (PEAK + dt.timedelta(days=5), 1)):
            with self.subTest(when=str(when)):
                c = tm.price_record("deepseek-flash", u, when=when, provider="deepseek")
                for part in ("input", "cache_read", "output"):
                    self.assertAlmostEqual(c[part], full[part] * share, places=9)

    def test_web_searches(self):
        """Dollars per 1,000 searches. DeepSeek gave them away until 00:00
        Beijing time on 1 November 2026, 16:00 UTC the day before."""
        want = {"anthropic": 10, "openai": 10, "google": 0, "xai": 5, "deepseek": 0.75, "mistral": 0,
                "moonshot": 0, "zai": 10, "minimax": 10, "mimo": 5, "qwen": 0}
        now = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
        self.assertEqual({p: tm.price_record(t.FALLBACK_MODEL, usage(searches=1000), when=now,
                                             provider=p)["web_search"] for p, t in tm.TABLES.items()}, want)
        start = dt.datetime(2026, 10, 31, 16, tzinfo=dt.timezone.utc)
        for when, cost in ((start - dt.timedelta(seconds=1), 0), (start, 0.75)):
            self.assertEqual(tm.price_record("deepseek-flash", usage(searches=1000), when=when,
                                             provider="deepseek")["web_search"], cost)


if __name__ == "__main__":
    unittest.main()
