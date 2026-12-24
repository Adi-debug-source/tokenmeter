"""Mistral's API rates, in dollars per million tokens. Standard tier.

Read off https://docs.mistral.ai/inference/pricing on 26 September 2026,
twice, independently, with every API id confirmed from its model card, and
re-read in full on 6 October 2026. Mistral Large 4 added from the page as
saved on 2 November 2026, its id mistral-large-4 (and the card's second
name, mistral-large-4-0) from its model card and Mistral's changelog.

On 19 December 2026 the page was read again in full. It names the models
afresh ("GLM 5.3" for "Z.ai GLM 5.3", "Ministral 3 (8B)") and splits each
figure from its "$", so the reader had found no rates since 25 November.
Mistral 5 Nano and 5 Flash (public preview, 17 December 2026, the changelog)
and three models of other makers that Mistral hosts were added, each id from
its model card: zai-glm-5-4, zai-glm-5-3-flash and deepseek-v4-1-flash-1017.

**Published, not measured.** Nobody has yet compared these with a real
Mistral bill. Please do, and open an issue either way.

Rules taken from the page and modelled here: cached input at the published
rate, no cache write charge, no long-context tier. A "-" for cached input is
no cached rate, so a cache hit costs its input price: Mistral Small 4, the
three Ministral 3 models and Codestral printed a tenth of input until the
archive copy of 24 November 2026 and "-" from that of 27 November, so each
has a dated row from that day. The "Priority" and "Batch" buttons swap the
figures in the browser; the page as served holds Standard, the tier priced
here. "-latest" aliases are not mapped, because the pages do not say which
model each points to today; a harness that records one is priced by the
online lookup and says so.

Mistral Large 4 has three dated rows, one for each price Mistral printed
for it. The live page prints only today's; the earlier two come from
Internet Archive copies of this same pricing page
(https://web.archive.org/web/<capture>/ followed by SOURCE), added on the
maintainer's decision of 2 November 2026 although the model is not
retired. Per million tokens:

- Launch sale, from launch. Mistral's changelog, 6 October 2026: "Launch
  pricing: 50% off for 2 weeks". The captures of 11, 17 and 19 October 2026
  print "Sale price" $0.68 in, $0.07 cached, $2.09 out, against "Original
  price" $1.36, $0.14 and $4.18.
- From 21 October 2026: $1.36 in, $0.14 cached, $4.18 out, in the captures
  of 21 and 29 October 2026.
- From 1 November 2026: $0.70 in, $0.07 cached, $2.10 out, in the capture
  of 1 November 2026 and on the live page of 2 November 2026.

Mistral printed neither change's day. Each row starts on the UTC date of the
first capture showing its price, so the day is approximate to the window
between that capture and the last one showing the price before; the comment
on each row names both. Each row has its own cache_read_mult, the cached
rate over input as the page prints them: 0.07/0.68 and 0.14/1.36 are about
0.103, not the tenth of every other model.

GLM-5.4's cached rate was $0.14 in the archive copies of 6 to 16 December 2026
and $0.18 on the live page of 18 December, so it has a dated row from then.

The page also prints Mistral 7B, Magistral Small and Magistral Medium, whose
API ids Mistral's models page (https://docs.mistral.ai/models/overview) lists
as retired by 31 July 2026. They are left out on purpose (LEFT_OUT).

FALLBACK_MODEL is mistral-large-4, the dearest of Mistral's own models the
page prices, and the model Mistral names as the replacement for both Mistral
Large 3 and Mistral Medium 3.5, the fallback until 2 November 2026, which
Mistral deprecated on 31 October 2026. Z.ai's GLM 5.3 and 5.4 cost more, but
they are another maker's models hosted by Mistral. The fallback is a choice for an id
the table does not know, flagged in every report, not a figure off the page.
"""

import html
import re

PROVIDER = "mistral"
NAME = "Mistral"
SOURCE = "https://docs.mistral.ai/inference/pricing"
VERIFIED_ON = "2026-12-19"
MEASURED = False

CACHE_WRITE_5M_MULT = 1.0
CACHE_WRITE_1H_MULT = 1.0
WEB_SEARCH_PER_1K = 0.0
SNAPSHOT = r"(?!)"


def _row(inp, out):
    return [{"from": "", "in": inp, "out": out, "cache_read_mult": 0.1, "fast": None}]


def _dated(frm, inp, out, cached):
    return {"from": frm, "in": inp, "out": out, "cache_read_mult": cached / inp, "fast": None}


def _cache_price_dropped(inp, out):
    return _row(inp, out) + [_dated("2026-11-27", inp, out, inp)]


PRICES = {
    "mistral-5-nano":  [_dated("", 0.105, 0.30, 0.0125)],
    "mistral-5-flash": [_dated("", 0.21, 0.60, 0.025)],
    "mistral-large-4": [
        # Launch sale, $0.68 in, $0.07 cached, $2.09 out, from launch on 6
        # October 2026. Last capture showing it:
        # https://web.archive.org/web/20261019141922/https://docs.mistral.ai/inference/pricing
        _dated("", 0.68, 2.09, 0.07),
        # $1.36 in, $0.14 cached, $4.18 out. The day is approximate to the
        # window between the last sale capture, 19 October 2026 14:19 UTC,
        # https://web.archive.org/web/20261019141922/https://docs.mistral.ai/inference/pricing
        # and the first showing this price, 21 October 2026 00:55 UTC,
        # https://web.archive.org/web/20261021005556/https://docs.mistral.ai/inference/pricing
        _dated("2026-10-21", 1.36, 4.18, 0.14),
        # $0.70 in, $0.07 cached, $2.10 out, the live page's price. The day
        # is approximate to the window between the last capture at $1.36,
        # 29 October 2026 02:59 UTC,
        # https://web.archive.org/web/20261029025927/https://docs.mistral.ai/inference/pricing
        # and the first at this price, 1 November 2026 13:01 UTC,
        # https://web.archive.org/web/20261101130106/https://docs.mistral.ai/inference/pricing
        # The figures are the single row's that stood here before, as
        # _row(0.70, 2.10) wrote it, with only the start added.
        {"from": "2026-11-01", "in": 0.70, "out": 2.10, "cache_read_mult": 0.1, "fast": None},
    ],
    "mistral-large-2512": _row(0.50, 1.50),
    "mistral-medium-3-5": _row(1.50, 7.50),
    "mistral-small-2603": _cache_price_dropped(0.15, 0.60),
    "ministral-14b-2512": _cache_price_dropped(0.20, 0.20),
    "ministral-8b-2512":  _cache_price_dropped(0.15, 0.15),
    "ministral-3b-2512":  _cache_price_dropped(0.10, 0.10),
    "codestral-2508":     _cache_price_dropped(0.30, 0.90),
    # Other makers' models, hosted and billed by Mistral at Mistral's own price.
    "zai-glm-5-4": [_dated("", 1.40, 4.40, 0.14), _dated("2026-12-18", 1.40, 4.40, 0.18)],
    "zai-glm-5-3-flash":  [_dated("", 0.15, 0.50, 0.03)],
    "deepseek-v4-1-flash-1017": [_dated("", 0.30, 1.20, 0.007)],
    "zai-glm-5-3":        _row(1.40, 4.40),
    "zai-glm-5-2":        _row(1.40, 4.40),
}

# Kept for older usage, at the last published price, though the pricing page
# no longer lists them. Model id: retirement date. Mistral's changelog, read
# 6 October 2026: GLM 5.2 deprecated 29 September, retires 31 October 2026,
# "Use Z.ai GLM 5.3 (zai-glm-5-3) instead, at the same price".
# Mistral Large 3 and Mistral Medium 3.5 left the pricing page when Mistral
# deprecated them on 31 October 2026. Notice: the table "Deprecated & retired
# models" at https://docs.mistral.ai/models/overview, read 2 November 2026,
# gives each "Deprecation 10/31/2026, Retirement 4/30/2027, Alternative
# Mistral Large 4", and each model card says "This model is deprecated. Use
# Mistral Large 4 for new integrations." The API answers to them until the
# retirement date, but no page prints a price for them any more, so calls
# made after 31 October 2026 are priced at the last published rate.
# Codestral: the same table, read 19 December 2026, "Nov 30, 2026 | Dec 31,
# 2026", with no alternative named, and the pricing page no longer lists it.
RETIRED = {
    "codestral-2508": "2026-12-31",
    "zai-glm-5-2": "2026-10-31",
    "mistral-large-2512": "2027-04-30",
    "mistral-medium-3-5": "2027-04-30",
}

# Other published names. Mistral Large 4's model card, read 2 November 2026,
# lists its API names as mistral-large-4 and mistral-large-4-0. They are the
# same model at the same price today, but not for good: Mistral's lifecycle
# page calls a model-name-major id such as mistral-large-4 an alias for the
# "Latest minor version of that major generation", warning that "Using an
# alias may expose you to silent updates in model behavior and pricing", and
# the major-minor id, mistral-large-4-0, the fixed version. If a later minor
# version (a Large 4.1) is priced differently, mistral-large-4 gets a dated
# row and mistral-large-4-0 leaves this map for a row of its own at the 4.0
# price, or its calls would move with the alias.
# Mistral 5 Nano's and 5 Flash's cards list their two names the same way.
ALIASES = {"mistral-large-4-0": "mistral-large-4", "mistral-5-0-nano": "mistral-5-nano",
           "mistral-5-0-flash": "mistral-5-flash"}

# How the page names each model.
PAGE_NAMES = {
    "Mistral 5 Nano": "mistral-5-nano", "Mistral 5 Flash": "mistral-5-flash",
    "Mistral Large 4": "mistral-large-4", "Mistral Small 4": "mistral-small-2603",
    "Ministral 3 (14B)": "ministral-14b-2512", "Ministral 3 (8B)": "ministral-8b-2512",
    "Ministral 3 (3B)": "ministral-3b-2512", "GLM-5.4": "zai-glm-5-4", "GLM 5.3": "zai-glm-5-3",
    "GLM 5.3 Flash": "zai-glm-5-3-flash", "DeepSeek V4.1 Flash 1017": "deepseek-v4-1-flash-1017",
}

# On the page and left out on purpose; see the docstring.
LEFT_OUT = {"Mistral 7B", "Magistral Small", "Magistral Medium"}

# A model's row in the page's text: name, input, cached input or "-", output.
# A price per page, minute or character has its unit after the figure, so
# only the models priced per token match.
_ROW = re.compile(r"\| ([^|$]+?) \| \$([\d.]+) \| (?:\$([\d.]+)|-) \| \$([\d.]+)(?= \|)")

FALLBACK_MODEL = "mistral-large-4"


def _drop_blocks(text: str) -> str:
    """text with each <script ...</script> and <style ...</style> block made a
    space, in one pass. A lazy pattern rescanned to the end of the page from
    every unclosed <script, which a hostile page made minutes of work. Each
    tag's next place is kept until the pass has gone by it, so no stretch of
    the page is searched again for the same tag."""
    out, i, nxt = [], 0, {"script": -1, "style": -1}
    while nxt:
        for t in [t for t, at in nxt.items() if at < i]:
            nxt[t] = text.find("<" + t, i)
            if nxt[t] < 0:
                del nxt[t]
        if not nxt:
            break
        j, t = min((at, t) for t, at in nxt.items())
        k = text.find("</" + t + ">", j + len(t) + 1)
        if k < 0:
            del nxt[t]  # no closing tag after this one, so none after a later one
            continue
        out.append(text[i:j] + " ")
        i = k + len(t) + 3
    out.append(text[i:])
    return "".join(out)


def page_rates(fetch, tables, want=None):
    """The page is read as text: each model's name followed by input, cached
    and output. A model priced there that neither PAGE_NAMES nor LEFT_OUT
    knows is named as the page writes it, since the page prints no API id.
    One printed twice at different figures fails the read."""
    # React puts an empty comment between a "$" and its figure.
    t = _drop_blocks(fetch(SOURCE)).replace("<!-- -->", "")
    text = re.sub(r"\s*\|[\s|]*", " | ", html.unescape(re.sub(r"<[^>]+>", "|", t)))
    rates, unlisted = {}, []
    for name, inp, cached, out in _ROW.findall(text):
        if name in PAGE_NAMES:
            r = {"in": float(inp), "cached": float(cached or inp), "out": float(out)}
            if rates.setdefault(PAGE_NAMES[name], r) != r:
                raise ValueError(f"{name}: the page prints two different prices")
        elif name not in LEFT_OUT:
            unlisted.append(name)
    return rates, sorted(unlisted)
