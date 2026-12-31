"""Nous Research's Hermes Agent. Unverified.

Built from the source of Hermes Agent 1.0.6 (d877855, the copy inside its Mac
app, read on 31 December 2026) and checked against one person's real logs of
12 to 31 December 2026: 70 calls in 9 sessions. In the 7 sessions the log
still held whole, the calls read here added up to state.db's own totals in
every count. No bill was compared.

What Hermes writes, and what this reader does with it:

  - logs/agent.log, one line for each reply the main loop, a background
    review or a side question got (record_response_usage(),
    agent/turn_usage.py):
      API call #3: model=... provider=... in=... out=... total=...
      latency=...s cache=<read>/<in> (..%) write=... id=... upstream=...
    in= is the whole prompt, cache reads and writes included; cache= and
    write= are there only when they are not 0; out= includes reasoning,
    which the line does not give apart.
  - The log is a diagnostic one and it rotates: 5 MB and three older files by
    default, shared with everything else Hermes logs. A call is counted only
    if a run reads it before it goes, and the ledger keeps it after that.
    Raise logging.level above INFO in Hermes and there is nothing to read.
  - state.db is not counted from. Its rows are totals over many calls, so
    neither the rate for a long prompt nor the day of a call can be told
    from them, and added to the log they would count the same calls twice. It
    is opened read-only for two facts about a session: its folder, and the
    cache lifetime below. A session with no folder, as a chat on a phone has
    none, is filed under Hermes's own home; under the main one when it is a
    profile's, since a profile can carry a person's name.
  - The line does not say how long a cache write lasts, and a Claude or Kimi
    write kept for an hour costs more than one kept for 5 minutes. Under Hermes's default
    a session starts on 5-minute writes, may move to 1-hour ones and never
    moves back (agent/prompt_cache_lifecycle/tier.py), and state.db keeps
    the lifetime its latest request asked for (prompt_cache_clock). So a
    call to either that wrote to a cache counts when that request was made
    at or after the call, to the same model, and asked for 5 minutes. Any
    other is not counted, and the report says how many. Another maker's write
    counts unless that request asked for the long kind (OpenAI's 12 hours).
  - The time has no zone. It is read as this Mac's own, which is right
    unless the Mac has changed zone since; the hour that repeats when the
    clocks go back is read as the first of the two.
  - A mixture-of-agents reply (provider moa) is one line holding every
    advisor's tokens under the name of a preset, so it cannot be priced: it
    is not counted, and the report says how many. So is a reply whose
    provider sent no usage (in=?).
  - Never in the log, so not counted: titles, compression, vision and the
    other helper calls, keep-alives that warm a cache, whether a call ran on
    a faster or dearer service tier, and Hermes's own attempts that failed.
  - Nothing is counted twice with another reader. A turn handed to Codex's
    app server is written to state.db and to Codex's own log, never to this
    one; Hermes calls Anthropic itself, not through Claude Code, even when
    it borrows Claude Code's login; and the agents it drives over ACP report
    no usage.
  - HERMES_HOME moves the home, ~/.hermes by default, with the text of
    HERMES_DATA_DIR_SUFFIX added to that default (hermes_constants.py). Each
    profile is a home of its own under profiles/, and all are read, whichever
    one HERMES_HOME names.
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
import shutil
import sqlite3

from .common import home_note, parse_time, usage
from .opencode import _connect

NAME = "hermes-agent"
LABEL = "Hermes Agent"
STATUS = "unverified"
FILES = "logs"
FILE = "log"

HOME_ENV = "HERMES_HOME"
SUFFIX_ENV = "HERMES_DATA_DIR_SUFFIX"

# Hermes's name for a route -> the table that prices it. One not here keeps
# its own name.
PROVIDERS = {"xai-oauth": "xai", "openai-codex": "openai", "gemini": "google",
             "kimi-coding": "moonshot", "minimax-oauth": "minimax", "xiaomi": "mimo"}

_CALL = re.compile(
    r"^(?P<ts>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}) [A-Z]+(?: \[(?P<sid>[^\]]*)\])? agent\.[\w.]+: "
    r"API call #(?P<n>\d+): model=(?P<model>.*?) provider=(?P<provider>.*?) "
    r"in=(?P<prompt>\d{1,15}|\?) out=(?P<out>\d{1,15}|\?) total=\S+ latency=(?P<took>\d{1,9}(?:\.\d+)?)s"
    r"(?P<rest>.*)$")
_READ = re.compile(r" cache=(\d{1,15})/")
_WRITE = re.compile(r" write=(\d{1,15}) ")
_ID = re.compile(r" id=(\S+)")

# Makers whose write has a price for each lifetime, whichever route serves it.
_TWO_PRICES = re.compile(r"claude|kimi|(^|/)k\d", re.IGNORECASE)

# Per run: calls not counted, by why.
_STATE = {"moa": 0, "no_usage": 0, "lifetime": 0}


def _default_home() -> str:
    return os.path.expanduser("~/.hermes") + os.environ.get(SUFFIX_ENV, "")


def _named_home() -> str:
    """HERMES_HOME as Hermes expands it, or ""."""
    return os.path.expanduser(os.path.expandvars(os.environ.get(HOME_ENV, "").strip()))


def default_roots() -> list:
    home, named = _default_home(), _named_home()
    if os.path.isabs(named):
        named = os.path.normpath(named)
        parent = os.path.dirname(named)
        home = os.path.dirname(parent) if os.path.basename(parent) == "profiles" else named
    return [home]


def files(roots: list, project: str = "", session: str = "") -> list:
    paths = []
    for root in map(glob.escape, roots):
        for home in (root, os.path.join(root, "profiles", "*")):
            paths.extend(glob.glob(os.path.join(home, "logs", "agent.log")))
            paths.extend(glob.glob(os.path.join(home, "logs", "agent.log.[0-9]*")))
    return sorted(paths)


def looks_like(line: str) -> bool:
    return bool(_CALL.match(line))


def notes() -> list:
    out = []
    named = _named_home()
    if named and not os.path.isabs(named):
        out.append(home_note(HOME_ENV, named, LABEL, "~/.hermes", FILES))
    for why, text in (
            ("lifetime", "that wrote to a cache {was} not counted: neither the log nor Hermes's "
                         "database says for certain how long the write lasts, which sets its price"),
            ("moa", "to a mixture of agents {was} not counted: the log adds up several models' "
                    "tokens under one name"),
            ("no_usage", "{was} not counted: the provider sent no token counts")):
        n = _STATE[why]
        if n:
            out.append(f"{n:,} Hermes Agent call{'' if n == 1 else 's'} "
                       + text.format(was="was" if n == 1 else "were"))
    return out


def reset() -> None:
    _STATE.update(moa=0, no_usage=0, lifetime=0)


def _sessions(db: str, wanted: set) -> dict:
    """session id -> (its folder, its latest request's cache clock)."""
    if not wanted or not os.path.isfile(db):
        return {}
    found, con, tmp = {}, None, None
    try:
        con, tmp = _connect(db)
        have = {r[1] for r in con.execute("PRAGMA table_info(sessions)")}
        columns = ", ".join(c if c in have else "NULL" for c in ("cwd", "prompt_cache_clock"))
        for sid in wanted:
            for cwd, clock in con.execute(f"SELECT {columns} FROM sessions WHERE id = ?", (sid,)):
                try:
                    clock = json.loads(clock)
                except (ValueError, TypeError):
                    clock = None
                found[sid] = (cwd if isinstance(cwd, str) else "",
                              clock if isinstance(clock, dict) else {})
    except (sqlite3.Error, OSError):
        pass
    finally:
        if con is not None:
            con.close()
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    return found


def _short_write(model: str, began: float, clock: dict) -> bool:
    """Whether a call's cache write is known to be the shorter, cheaper kind."""
    asked, sent, route = (clock.get(k) for k in ("requested_ttl", "sent_at", "route"))
    if not _TWO_PRICES.search(model):
        return asked not in ("1h", "12h")
    # sent_at is the moment the request left; the log's line gives it only to
    # a tenth of a second and is itself written a little after the reply.
    return (asked == "5m" and isinstance(sent, (int, float)) and sent >= began - 2
            and isinstance(route, list) and route[-1:] == [model])


def records(path: str):
    calls = []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                m = _CALL.match(line) if "API call #" in line else None
                if m:
                    calls.append(m)
    except OSError:
        return
    home = os.path.dirname(os.path.dirname(path))
    above = os.path.dirname(home)
    main = os.path.dirname(above) if os.path.basename(above) == "profiles" else home
    sessions = _sessions(os.path.join(home, "state.db"), {m["sid"] for m in calls if m["sid"]})
    for m in calls:
        when = parse_time(m["ts"].replace(",", "."), local=True)
        if when is None:
            continue
        if m["provider"] == "moa":
            _STATE["moa"] += 1
            continue
        if "?" in (m["prompt"], m["out"]):
            _STATE["no_usage"] += 1
            continue
        prompt, out = int(m["prompt"]), int(m["out"])
        read, write, rid = (r.group(1) if r else "" for r in (
            p.search(m["rest"] + " ") for p in (_READ, _WRITE, _ID)))
        read, write = int(read or 0), int(write or 0)
        if not (prompt or out):
            continue
        sid = m["sid"] or ""
        cwd, clock = sessions.get(sid, ("", {}))
        began = (when - dt.timedelta(seconds=min(float(m["took"]), 86_400))).timestamp()
        if write and not _short_write(m["model"], began, clock):
            _STATE["lifetime"] += 1
            continue
        yield f"{NAME}:{sid}:{m['ts']}:{m['n']}:{rid}", {
            "when": when,
            "model": m["model"],
            "provider": PROVIDERS.get(m["provider"], m["provider"]),
            "project": cwd or main,
            "session": sid,
            "cwd": cwd,
            "sidechain": False,
            "source": NAME,
            "_usage": usage(input=max(0, prompt - read - write), output=out, cache_read=read,
                            cache_write_5m=write),
        }
