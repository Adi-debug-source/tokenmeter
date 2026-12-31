"""Alibaba's API rates for its Qwen 4 models, international, in dollars per
million tokens.

Read off https://www.alibabacloud.com/help/en/model-studio/model-pricing and
its markdown form (the same URL with .md) on 31 December 2026; the page said it
was last updated that day. The figures are the "International" rows, the
Singapore region. "Global" and mainland China rows of the same models are up to
about 6% lower and are not used, as a log does not say which region answered.

**Published, not measured.** Nobody has yet compared these with a real
Alibaba bill. Please do, and open an issue either way.

Only two models are here, because only a flat price can be held:

  - qwen4-35b-a3b (open weights, Qwen/Qwen4-35B-A3B on Hugging Face) and
    qwen4-max each have one row, "0<Token≤1M", for thinking and non-thinking
    calls alike: no rate depends on the size of the prompt.
  - Many older Qwen models are priced in several prompt-length tiers, and the
    engine holds one threshold. They have no row and go to the startup lookup,
    labelled as looked up.

Rules taken from the page and from its "Context cache" guide:

  - A cache write is 1.25 times input: "explicit cache creation is billed at
    125% of the standard input unit price".
  - A cache hit is 0.1 of input, the rate the maker publishes for an explicit
    cache. A hit the service finds by itself (an implicit one) is said only to
    be "not 20%" for these two models, with the figure in a console that needs
    an account. OpenRouter lists Alibaba's own route at 0.05. A log cannot tell
    the two kinds apart, so a hit is priced at the published figure, which may be
    twice what was charged.

What the page says and this table leaves out:

  - Batch calls at half price, on the mainland rows: no log records one.
  - "Promotional offers" shown only in the console.
  - Web search and other tools.
  - What another host charges for the open model. OpenRouter's routes to it ran
    from a third of these rates to twice them on the day they were read, and an
    open-weight model is priced at its maker's rate (docs/accuracy.md).

FALLBACK_MODEL is qwen4-max, the flagship: a flagged stand-in for an id
neither this table nor the lookup knows, not a figure off the page.
"""

import re

from .common import money

PROVIDER = "qwen"
NAME = "Alibaba (Qwen)"
SOURCE = "https://www.alibabacloud.com/help/en/model-studio/model-pricing"
SOURCE_MD = SOURCE + ".md"
VERIFIED_ON = "2026-12-31"
MEASURED = False

CACHE_WRITE_5M_MULT = 1.25
CACHE_WRITE_1H_MULT = 1.25
WEB_SEARCH_PER_1K = 0.0
SNAPSHOT = r"(?!)"

PRICES = {
    "qwen4-max":     [{"from": "", "in": 1.50, "out": 4.50, "cache_read_mult": 0.1, "fast": None}],
    "qwen4-35b-a3b": [{"from": "", "in": 0.06, "out": 0.36, "cache_read_mult": 0.1, "fast": None}],
}

FALLBACK_MODEL = "qwen4-max"

_ROW = re.compile(r"<tr>(.*?)</tr>", re.S)
_CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_FIGURE = re.compile(r"\$\d+(?:\.\d+)?")


def page_rates(fetch, tables, want=None):
    """Input and output of the models in PRICES, off the International rows of
    the page's markdown form, where the tables are HTML.

    The page lists many more models, most in tiers this file does not hold, so
    none is named as missing and the lookup is told of none (`want`). A model
    here whose row is no longer the one flat band, or no longer reads as two
    dollar figures, raises: it would be priced wrongly from then on."""
    rates = {}
    for row in _ROW.findall(fetch(SOURCE_MD)):
        cells = [c.replace("\\", "").strip() for c in _CELL.findall(row)]
        model = cells[0].split("\n")[0].strip() if cells else ""
        if model not in PRICES or len(cells) < 6 or cells[1] != "International":
            continue
        if cells[3] != "0<Token≤1M" or not all(_FIGURE.fullmatch(c) for c in cells[4:6]):
            raise ValueError(f"{model} is no longer one flat price on the page")
        rates[model] = {"in": money(cells[4]), "out": money(cells[5])}
    return rates, []
