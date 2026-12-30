"""xAI's Grok Build, the `grok` command. Unverified.

Built from the logs of grok 1.0.122 on macOS (30 December 2026), a closed
binary, and the user guide it installs. On those logs, 14 short sessions on
one model, the calls read here added up to Grok's own total for every turn,
in calls, input, cached input, output and reasoning, and their price to its
own costUsdTicks. They held no subagent, no resumed or forked session, no
compaction, no web search and no prompt near 200K tokens.

What Grok writes, and what this reader does with it:

  - One process log for every session, $GROK_HOME/logs/unified.jsonl
    (~/.grok by default), with a "shell.turn.inference_done" line for each
    API call: prompt_tokens, cached_prompt_tokens, completion_tokens and
    reasoning_tokens. A request that failed and was retried is one line, with
    its count of attempts, and Grok's totals count it once too.
  - prompt_tokens includes cached_prompt_tokens, and completion_tokens
    includes reasoning_tokens: Grok's own cost comes out only when each is
    read that way.
  - The line names no model. It is the one last named for the session when
    the request began (the line's time less model_elapsed_ms), by a "model changed" line in the same log or by a
    "turn_started" line in the session's events.jsonl, which is still there
    when Grok has trimmed the first. Both give the id that was picked
    (grok-4.7), where usage.json gives the one that served it
    (grok-4.7-build); pricing/names.py maps the served ids. A call with no
    model named before it is not counted, and the report says how many.
  - A model whose id does not start with "grok-" is one the user configured
    from another provider. The log names no provider for it and records no
    cache write, so it cannot be priced exactly: it is not counted, and the
    report says how many.
  - "-build-fast" on an id is the fast variant, "2x the price" in Grok's own
    model list, which is the table's fast rate.
  - usage.json and the "turn_completed" lines in updates.jsonl are not read.
    They are totals over a turn's calls, so the higher rate from 200K prompt
    tokens cannot be applied to them, and by the user guide a turn's total
    includes its subagents' calls and a fork's its parent's.
  - Grok trims unified.jsonl as it grows, at a size it does not document, so
    a call is counted only if a run reads the log before then. After that the
    ledger keeps it.
  - The folder is the one in the session's summary.json.
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os

from .common import home_note, left_out, parse_time, texts, usage, whole

NAME = "grok-build"
LABEL = "Grok Build"
STATUS = "unverified"
PROVIDER = "xai"
FILES = "logs"
FILE = "log"

HOME_ENV = "GROK_HOME"
DEFAULT_HOME = "~/.grok"
LOG = "unified.jsonl"
CALL = "shell.turn.inference_done"
MODEL = "model changed"

# Per run: calls not counted, by why.
_STATE = {"no_model": 0, "other_maker": 0}


def _unfollowed() -> str:
    """A GROK_HOME that is relative to a folder Grok ran in, or ""."""
    home = os.environ.get(HOME_ENV) or ""
    return "" if os.path.isabs(home) else home


def default_roots() -> list:
    home = "" if _unfollowed() else os.environ.get(HOME_ENV)
    return [os.path.join(home or os.path.expanduser(DEFAULT_HOME), "logs")]


def files(roots: list, project: str = "", session: str = "") -> list:
    paths = [os.path.join(root, LOG) for root in roots]
    return [p for p in paths if os.path.isfile(p)]


def looks_like(line: str) -> bool:
    return all(f'"{k}":' in line for k in ("ts", "src", "pid", "ver", "lvl", "msg"))


def notes() -> list:
    out = []
    if _unfollowed():
        out.append(home_note(HOME_ENV, _unfollowed(), LABEL, DEFAULT_HOME, FILES))
    for why, text in (("no_model", "had no model recorded before {it} and {was} not counted"),
                      ("other_maker", "to a model that is not Grok {was} not counted: the log "
                                      "records neither its provider nor what it wrote to a cache")):
        n = _STATE[why]
        if n:
            out.append(f"{n:,} Grok Build call{'' if n == 1 else 's'} " + text.format(
                it="it" if n == 1 else "them", was="was" if n == 1 else "were"))
    return out


def reset() -> None:
    _STATE.update(no_model=0, other_maker=0)


def _lines(path: str, *holding: str):
    """The JSON objects on the lines of a file that hold any of these."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if any(h in line for h in holding):
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue       # a line still being written
                    if isinstance(obj, dict):
                        yield obj
    except OSError:
        return


def _cwd(session_dir: str) -> str:
    try:
        with open(os.path.join(session_dir, "summary.json"), encoding="utf-8") as f:
            cwd = json.load(f)["info"]["cwd"]
        return cwd if isinstance(cwd, str) else ""
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def records(path: str):
    calls, models = {}, {}             # session -> its calls; its (time, model)s
    for rec in _lines(path, CALL, MODEL):
        ctx, when = rec.get("ctx"), parse_time(rec.get("ts"))
        if rec.get("msg") not in (CALL, MODEL) or not isinstance(ctx, dict) or when is None:
            continue
        if not rec.get("sid") or not texts(rec, "sid") or not texts(ctx, "model"):
            left_out(NAME)
        elif rec["msg"] == CALL:
            calls.setdefault(rec["sid"], []).append((when, rec["ts"], ctx))
        else:
            models.setdefault(rec["sid"], []).append((when, ctx.get("model") or ""))

    home = os.path.dirname(os.path.dirname(path))
    folders = {os.path.basename(d): d for d in
               glob.glob(os.path.join(glob.escape(home), "sessions", "*", "*"))}
    for sid, made in calls.items():
        folder = folders.get(sid, "")
        named = models.get(sid, [])
        for rec in _lines(os.path.join(folder, "events.jsonl"), "turn_started") if folder else ():
            when = parse_time(rec.get("ts"))
            if rec.get("type") == "turn_started" and when and isinstance(rec.get("model_id"), str):
                named.append((when, rec["model_id"]))
        named.sort(key=lambda n: n[0])
        cwd = _cwd(folder) if folder else ""
        for when, ts, ctx in made:
            prompt, cached, out, thinking = (whole(ctx.get(k)) for k in (
                "prompt_tokens", "cached_prompt_tokens", "completion_tokens", "reasoning_tokens"))
            if not (prompt or out):
                continue               # the provider sent no usage
            took = min(max(0, whole(ctx.get("model_elapsed_ms"))), 86_400_000)
            began = when - dt.timedelta(milliseconds=took)
            model = next((m for at, m in reversed(named) if at <= began and m), "")
            if not model.startswith("grok-"):
                _STATE["other_maker" if model else "no_model"] += 1
                continue
            yield f"{NAME}:{sid}:{ts}:{whole(ctx.get('loop_index'))}", {
                "when": when,
                "model": model,
                "provider": PROVIDER,
                "project": cwd,
                "session": sid,
                "cwd": cwd,
                "sidechain": False,
                "source": NAME,
                "_usage": usage(input=max(0, prompt - cached), output=out, cache_read=cached,
                                thinking=thinking,
                                speed="fast" if model.endswith("-build-fast") else "standard"),
            }
