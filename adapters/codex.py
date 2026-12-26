"""OpenAI Codex CLI sessions. Unverified.

Built from the published source of openai/codex (read at commit e72da2b, 26
September 2026, rechecked at commit a098129, 1 November 2026, at commit
c725e47, 2 November 2026, for remote compactions and CODEX_HOME, and at tags
rust-v0.30.0 to rust-v0.45.0) and checked against the Codex parser in
ccusage. It has not yet been run against real session files, so every report
that uses it says so. If a figure looks wrong, please open an issue with a
sample.

What Codex writes, and what this reader does with it:

  - Sessions live in $CODEX_HOME/sessions/YYYY/MM/DD/rollout-*.jsonl, and in
    $CODEX_HOME/archived_sessions/. CODEX_HOME is one path, read as written,
    and defaults to ~/.codex when unset or empty; a relative one is not
    followed (see default_roots()).
  - Each line is {"timestamp", "type", "payload"}. Usage arrives as an
    event_msg whose payload type is "token_count", carrying the last
    response's usage and the thread's running total.
  - The same token_count is re-sent whenever rate limits refresh, with an
    unchanged total, and sometimes with "info": null. A token_count counts only
    when the running total has moved.
  - Since e72da2b, a response that ends incomplete (response.incomplete) has
    its usage added to the running total, and its own token_count follows at
    once (core/src/session/turn.rs, compact.rs, compact_remote_v2.rs), but
    that token_count's last_token_usage is still the one before. So when
    last_token_usage repeats the previous token_count's, the call is the
    total's move since that token_count, which is always one response; when
    it is new, it is the call.
  - The first token_count in a file has no previous one to compare with, and
    a forked or sub-agent thread starts from its parent's figures without its
    parent's lines. There the token_usage_record written just before (one per
    response, with the usage the total gained) says which response it was.
    When nothing can say, the call is not counted and the report says how
    many such counts there were, rather than count the earlier response twice
    or a sum of calls as one.
  - Current versions also write a token_usage_record for every response, with
    the same numbers. Only one stream may be counted, or every figure doubles;
    this reader counts token_count, the stream every generation has, and
    reads token_usage_record only to tell a file's first call, as above.
  - A remote compaction (compact_remote_v2.rs) is a request that no
    token_count carries. Read at c725e47 (in brackets, the line at 00df7f6
    where it moved), in codex-rs/core/src: its response.completed writes a
    token_usage_record (compact_remote_v2.rs:445 [441], through
    record_observed_response_completed and record_response_token_usage,
    session/mod.rs:5361 and 5381), exact for that one request, but never
    reaches the running total: only record_token_usage_info (mod.rs:5405)
    adds to it, and this path does not call it. After the compacted line,
    recompute_token_usage (compact_remote_v2_installation.rs:282 [277],
    mod.rs:5485) re-sends the same total with last_token_usage zeroed. A
    remote compaction is told by a compacted line whose compaction_response_id
    names a token_usage_record that no move of the total has followed; a
    local compaction's total moves first (compact.rs:900 to 911), so it is
    counted as a call already.
    A TokenUsageRecord has no model (codex-rs/protocol/src/protocol.rs:2522),
    so the model is read as for every token_count, from the lines around it,
    and only where they cannot be wrong. The request runs on its step's
    settings (compact_remote_v2.rs:296 to 310), which are the turn's own,
    except the compaction Codex runs on the PREVIOUS model when a turn
    switches model (session/turn.rs:1502 to 1573, skipped when the model is
    unchanged, turn.rs:1516), retried on the new one when that fails
    (compact_remote_v2_installation.rs:139; only when the two differ,
    compact_model_fallback.rs:21), a fallback Codex sends only to telemetry.
    Every change of model, provider or tier is written as a
    thread_settings_applied line: at a turn's start (turn_input.rs:199), from
    a standalone or mid-turn update (session/thread_settings.rs:163,
    session/handlers.rs:653; the running turn keeps its own settings,
    session/turn_input.rs:221) and on
    resume (session/mod.rs:1766). So a remote compaction is counted at the
    settings the last turn_context line left when no thread_settings_applied
    since that line has named other ones; otherwise, or with no turn_context
    in the file, it is not counted and the report says how many. The one
    exception, a mid-turn model switch that writes no line
    (session/step_activation.rs:381), sits behind the step_model_switching
    feature, under development and off by default
    (codex-rs/features/src/lib.rs:2240), and would mislabel every call after
    it, not only these. (A settings line is not written before the file
    exists, session/mod.rs:2761, but then no turn_context is in it either.)
    Keyed codex:<root>:compaction:<response id>, so a copy in
    archived_sessions counts once. A remote compaction run in the background
    (compact_remote_v2.rs:438) writes no usage at all, so nothing says it
    happened. One that ends incomplete is added to the total (mod.rs:5315)
    and counted as any incomplete response is.
  - Codex follows OpenAI's convention: input_tokens INCLUDES cached reads and
    cache writes, and output_tokens INCLUDES reasoning. Uncached input is
    input minus both, which is what the engine calls input.
  - The model comes from the latest turn_context line (Codex 0.36 and later),
    else from thread_settings_applied. Sessions from before 0.36 record no
    model at all; they are priced as gpt-5, Codex's default at the time, and
    the report says how many calls that applies to.
  - Fast mode ("priority" or "fast" service tier) is state carried forward from
    thread_settings_applied events, not recorded per call.
  - Codex compresses sessions older than seven days to .jsonl.zst. Python has
    no zstd reader before 3.14, so those are read with the `zstd` command or
    the `zstandard` package when either is installed, and counted and reported
    when neither is. The command is looked for on PATH and then where Homebrew
    puts it (ZSTD_PATHS), because the menu bar runs under launchd, whose PATH
    has no Homebrew folder. A compressed file that will not decode, because it
    is cut short or corrupt (Codex may still be compressing it), is skipped
    and reported as possibly damaged rather than ending the run. The ledger
    keeps every call it has already seen, so a session read before it was
    compressed is never lost.
"""

from __future__ import annotations

import glob
import io
import json
import os
import shutil
import subprocess

from .claude_code import project_matches
from .common import left_out, other_homes, parse_time, texts, usage, whole

NAME = "codex"
LABEL = "Codex"
STATUS = "unverified"
PROVIDER = "openai"
FILES = "sessions"
FILE = "session"

# Codex before 0.36 recorded no model. Its default then was gpt-5.
LEGACY_MODEL = "gpt-5"

# Provider ids Codex records, mapped to Tokenmeter's price tables. Anything
# else is passed through as written, and priced only if a table or the online
# lookup knows it; a local model (ollama, lmstudio) is not a billed API call.
PROVIDERS = {"openai": "openai"}

# Where Homebrew puts the zstd command, on Apple silicon and on Intel. The menu
# bar runs under launchd, whose PATH has neither, so PATH alone is not enough.
ZSTD_PATHS = ("/opt/homebrew/bin/zstd", "/usr/local/bin/zstd")

# Per run. "guessed" holds the keys of calls priced as LEGACY_MODEL, so a
# call read from both sessions/ and archived_sessions/ is counted once.
_STATE = {"guessed": set(), "compressed_unread": 0, "compressed_damaged": 0}

# Per run: the keys of token_counts that moved the running total when nothing
# said which response moved it, kept as a set for the same reason.
_UNATTRIBUTED = set()

# Per run: the keys of remote compactions that ran while the settings were
# changing, whose tokens Codex records without the model that ran them and
# never adds to the running total, so they are not counted. A set for the
# same reason.
_COMPACTIONS = set()


def _unfollowed_home() -> str:
    """CODEX_HOME when it is set to a path Codex resolves against the folder
    it was started in, else ""."""
    home = os.environ.get("CODEX_HOME", "")
    return home if home and not os.path.isabs(home) else ""


def default_roots() -> list:
    """$CODEX_HOME/sessions and $CODEX_HOME/archived_sessions.

    Codex takes CODEX_HOME as one path, commas, colons and all, and an empty
    value as unset (find_codex_home in codex-rs/utils/home-dir/src/lib.rs,
    lines 13 to 63 at c725e47). Any other value that is not absolute,
    including one starting with ~, which Codex does not expand, it resolves
    against the folder it was started in. Tokenmeter cannot know that folder,
    so it reads ~/.codex instead and notes() names the value.
    """
    home = os.environ.get("CODEX_HOME", "")
    found = [home] if home and not _unfollowed_home() else ["~/.codex"] + homes()
    return [os.path.join(os.path.expanduser(h), d) for h in found for d in ("sessions", "archived_sessions")]


def homes() -> list:
    """The folders of further accounts beside ~/.codex, as "~/.codex-work".
    Only the one CODEX_HOME names, when it names one of them."""
    found, home = other_homes("~/.codex", "sessions"), os.environ.get("CODEX_HOME")
    if not home or _unfollowed_home():
        return found
    return [h for h in found if os.path.expanduser(h) == os.path.normpath(home)]


def _first_meta(path: str) -> dict:
    for obj in _lines(path, limit=5):
        if obj.get("type") == "session_meta":
            return obj.get("payload") or {}
    return {}


def files(roots: list, project: str = "", session: str = "") -> list:
    paths = []
    for root in roots:
        for pattern in ("*.jsonl", "*.jsonl.zst"):
            paths.extend(glob.glob(os.path.join(root, "**", pattern), recursive=True))
    if session:
        paths = [p for p in paths if session in os.path.basename(p)]
    if project:
        paths = [p for p in paths if project_matches(project, _first_meta(p).get("cwd") or "")]
    return sorted(paths)


def looks_like(line: str) -> bool:
    return '"payload"' in line and ('"session_meta"' in line or '"turn_context"' in line
                                    or '"token_count"' in line)


def notes() -> list:
    """What the report must say about this run's Codex figures."""
    out = []
    if _STATE["guessed"]:
        n = len(_STATE["guessed"])
        out.append(f"{n:,} Codex call{'' if n == 1 else 's'} came from sessions older than "
                   f"Codex 0.36, which record no model, and {'was' if n == 1 else 'were'} "
                   f"priced as {LEGACY_MODEL}, Codex's default at the time")
    if _UNATTRIBUTED:
        n = len(_UNATTRIBUTED)
        out.append(f"{n:,} Codex token count{'' if n == 1 else 's'} moved the running total "
                   f"without saying which response did it, so {'its' if n == 1 else 'their'} "
                   "tokens are not counted")
    if _COMPACTIONS:
        n = len(_COMPACTIONS)
        out.append(f"{n:,} Codex remote compaction{'' if n == 1 else 's'} "
                   f"{'is' if n == 1 else 'are'} not counted: Codex records "
                   f"{'its' if n == 1 else 'their'} tokens without the model that ran "
                   f"{'it' if n == 1 else 'them'}, and the settings changed around "
                   f"{'it' if n == 1 else 'them'}")
    if _unfollowed_home():
        out.append(f"CODEX_HOME is {_unfollowed_home()!r}, a path Codex resolves against the "
                   "folder it was started in, which Tokenmeter cannot know, so Codex "
                   "sessions were read from ~/.codex and any kept elsewhere are missing")
    if _STATE["compressed_unread"]:
        n = _STATE["compressed_unread"]
        out.append(f"{n:,} compressed Codex session{'' if n == 1 else 's'} (.jsonl.zst) could "
                   "not be read. Install zstd (brew install zstd) to include them")
    if _STATE["compressed_damaged"]:
        n = _STATE["compressed_damaged"]
        out.append(f"{n:,} compressed Codex session{'' if n == 1 else 's'} (.jsonl.zst) could "
                   f"not be read; the file{'' if n == 1 else 's'} may be damaged or still "
                   "being compressed")
    return out


def reset() -> None:
    _STATE.update(guessed=set(), compressed_unread=0, compressed_damaged=0)
    _UNATTRIBUTED.clear()
    _COMPACTIONS.clear()


def _zstd_tool():
    """The zstd command: the one on PATH, else the first of ZSTD_PATHS that
    can be run, else None."""
    tool = shutil.which("zstd")
    if tool:
        return tool
    for path in ZSTD_PATHS:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


class _Damaged(Exception):
    """A .jsonl.zst that a zstd decoder could not read: cut short, corrupt, or
    still being written."""


class _CommandOutput(io.RawIOBase):
    """What a command writes to standard output, as a binary stream that is
    read as it is produced. Closed before the end, as a read of a few lines
    is, the command is stopped; read to the end, a failing exit is raised,
    as a damaged file must be."""

    def __init__(self, args):
        super().__init__()
        self.proc = subprocess.Popen(args, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)

    def readable(self):
        return True

    def readinto(self, buffer):
        n = self.proc.stdout.readinto(buffer)
        if not n:
            code = self.proc.wait(timeout=30)
            if code:
                raise subprocess.CalledProcessError(code, self.proc.args)
        return n

    def close(self):
        if not self.closed:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.stdout.close()
            self.proc.wait()
        super().close()


class _ReaderStream(io.RawIOBase):
    """A zstandard stream reader over a file, both closed together."""

    def __init__(self, reader, source):
        super().__init__()
        self.reader, self.source = reader, source

    def readable(self):
        return True

    def readinto(self, buffer):
        data = self.reader.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)

    def close(self):
        if not self.closed:
            self.reader.close()
            self.source.close()
        super().close()


def _decoder():
    """A function from a .zst file's path to a binary stream over its
    contents, or None when this machine has no zstd decoder: Python's own
    (3.14 and later), the zstandard package, or the zstd command, in that
    order. _decompress() reads the stream whole and _head() only its first
    lines, so a file is decompressed only as far as it is read."""
    try:
        from compression import zstd  # Python 3.14 and later
    except ImportError:
        pass
    else:
        return lambda path: zstd.open(path, "rb")
    try:
        import zstandard
    except ImportError:
        pass
    else:
        def open_(path):
            source = open(path, "rb")
            return _ReaderStream(zstandard.ZstdDecompressor().stream_reader(source), source)
        return open_
    tool = _zstd_tool()
    if tool:
        return lambda path: _CommandOutput([tool, "-dc", path])
    return None


# The most a .jsonl.zst is decompressed to. It is read whole, and a few
# kilobytes of zstd can expand to gigabytes. Set above the largest real session.
MAX_DECOMPRESSED = 512 << 20


def _decompress(path: str):
    """The text of a .jsonl.zst file, or None when nothing here can read it.

    Raises _Damaged when a decoder exists but the file will not decode, which
    is not the same problem: installing zstd would not help.
    """
    open_ = _decoder()
    if open_ is None:
        return None
    try:
        with open_(path) as f:
            buffered = f if isinstance(f, io.BufferedIOBase) else io.BufferedReader(f)
            data = buffered.read(MAX_DECOMPRESSED + 1)
        if len(data) > MAX_DECOMPRESSED:
            raise ValueError(f"larger than {MAX_DECOMPRESSED} bytes decompressed")
        return data.decode("utf-8", "ignore")
    except Exception as e:  # EOFError, ZstdError, OSError, a failed zstd command
        raise _Damaged(path) from e


def _head(path: str, limit: int):
    """The first `limit` lines of a .jsonl.zst, decompressed only that far,
    or None when nothing here can read it or it will not decode. For the
    project check on each file, which needs its first line: decompressing
    the whole file for that, and again to read its calls, cost every
    compressed session two decompressions under --project."""
    open_ = _decoder()
    if open_ is None:
        return None
    try:
        with open_(path) as f:
            buffered = f if isinstance(f, io.BufferedIOBase) else io.BufferedReader(f)
            lines = []
            for line in io.TextIOWrapper(buffered, encoding="utf-8", errors="ignore"):
                lines.append(line)
                if len(lines) >= limit:
                    break
            return "".join(lines)
    except Exception:
        return None


def _lines(path: str, limit: int = 0, text: str | None = None):
    """Parsed JSON objects from a session file, compressed or not.

    A caller that has already decompressed a .jsonl.zst passes its text, so it
    is decompressed once; one that wants only the first `limit` lines of one
    has it decompressed only that far. The text is split into lines exactly
    as a plain file is read: str.splitlines() would also split at a raw
    U+2028 inside a JSON string, which Codex writes unescaped.
    """
    if text is None and path.endswith(".zst"):
        if limit:
            text = _head(path, limit)
        else:
            try:
                text = _decompress(path)
            except _Damaged:
                return
        if text is None:
            return
    if text is not None:
        source = io.StringIO(text, newline=None)
    else:
        try:
            source = open(path, "r", encoding="utf-8", errors="ignore")
        except OSError:
            return
    try:
        for n, line in enumerate(source):
            if limit and n >= limit:
                break
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict):
                yield obj
    finally:
        source.close()


def _counts(u: dict) -> tuple:
    """(input, cached, cache write, output, reasoning) from a TokenUsage."""
    return tuple(whole(u.get(k)) for k in ("input_tokens", "cached_input_tokens",
                                            "cache_write_input_tokens", "output_tokens",
                                            "reasoning_output_tokens"))


def _minus(a: tuple, b: tuple) -> tuple:
    return tuple(max(0, x - y) for x, y in zip(a, b))


UNATTRIBUTED = "unattributed"


def _call(total, last, previous, previous_last, recorded):
    """The counts of the one response a token_count reports, None when it
    reports none, or UNATTRIBUTED when the total moved but nothing says by
    which response. `previous` and `previous_last` are the total and
    last_token_usage of the token_count before it in this file (None for the
    first); `recorded` the usage of each token_usage_record since then."""
    if last is None:
        return _minus(total, previous or (0,) * 5) if total is not None else None
    if total is None:
        return last
    if previous is not None and previous_last is not None:
        if last != previous_last:
            return last
        # An incomplete response: the total gained it, last_token_usage did
        # not. Its token_count is written at once, so the move is that one
        # response. A total that went down cannot be one response.
        if all(x >= y for x, y in zip(total, previous)):
            return _minus(total, previous)
        return UNATTRIBUTED
    # The first token_count in this file.
    if total == last:
        return last  # a thread's first response
    if not any(last):
        # A context estimate (not a call), unless a response was recorded:
        # then the total is that response only if the two are equal.
        if recorded:
            return recorded[0] if recorded == [total] else UNATTRIBUTED
        return None
    if not recorded or last in recorded:
        return last  # a response in a thread that began from its parent's figures
    if len(recorded) == 1:
        return recorded[0]  # an incomplete one: last_token_usage is the parent's
    return UNATTRIBUTED


def _event(when, settings: tuple, project: str, session: str, counts: tuple,
           searches: int) -> dict:
    """One response's event: settings is (model, provider, speed), counts as
    _counts() returns them."""
    model, provider, speed = settings
    inp, cached, written, out, reasoning = counts
    cached = min(cached, inp)
    written = min(written, inp - cached)
    return {
        "when": parse_time(when),
        "model": model,
        "provider": provider,
        "project": project,
        "session": session,
        "cwd": project,
        "sidechain": False,
        "source": NAME,
        "_usage": usage(input=inp - cached - written, output=out, cache_read=cached,
                        cache_write_5m=written, thinking=reasoning,
                        web_searches=searches, speed=speed),
    }


def records(path: str):
    """Yield (key, event) for every response in one session file."""
    text = None
    if path.endswith(".zst"):
        try:
            text = _decompress(path)
        except _Damaged:
            _STATE["compressed_damaged"] += 1
            return
        if text is None:
            _STATE["compressed_unread"] += 1
            return
    name = os.path.basename(path)
    # rollout-2026-01-19T11-02-14-<thread id>.jsonl: the 20 is the timestamp
    # and the hyphen after it, YYYY-MM-DDTHH-MM-SS-.
    thread = name.split(".")[0][len("rollout-") + 20:] if name.startswith("rollout-") else name
    session = root = thread
    project, model, provider, speed = "", "", PROVIDER, "standard"
    previous = None       # the running total at the last token_count
    previous_last = None  # last_token_usage at the last token_count
    recorded = []         # token_usage_record usage since the last token_count
    unsettled = {}        # response id -> (usage, time), recorded since the total last moved
    anchor = None         # (model, provider, speed) as the last turn_context left them
    switched = False      # a thread_settings_applied since then named other ones
    searches = 0          # web searches since the last counted response

    for obj in _lines(path, text=text):
        kind = obj.get("type")
        payload = obj.get("payload")
        if not isinstance(payload, dict):
            continue
        if kind == "session_meta":
            if not texts(payload, "id", "session_id", "cwd", "model_provider"):
                left_out(NAME)
                continue
            session = payload.get("id") or session
            root = payload.get("session_id") or session
            project = payload.get("cwd") or project
            if payload.get("model_provider"):
                provider = PROVIDERS.get(payload["model_provider"], payload["model_provider"])
        elif kind == "turn_context":
            if not texts(payload, "model", "cwd"):
                left_out(NAME)
                continue
            model = payload.get("model") or model
            project = payload.get("cwd") or project
            anchor = (payload["model"], provider, speed) if payload.get("model") else None
            switched = False
        elif kind == "token_usage_record":
            if not texts(payload, "response_id"):
                left_out(NAME)
                continue
            if isinstance(payload.get("usage"), dict):
                recorded.append(_counts(payload["usage"]))
                if payload.get("response_id") and any(recorded[-1]):
                    unsettled[payload["response_id"]] = (recorded[-1], obj.get("timestamp"))
        elif kind == "compacted":
            # A remote compaction's response is recorded and then installed
            # with no move in the running total; a local one's total has
            # moved by then, so its response is settled and counted. Taken
            # out of `recorded`, it cannot be read as a file's first call.
            if not texts(payload, "compaction_response_id"):
                left_out(NAME)
                continue
            response = payload.get("compaction_response_id")
            if response in unsettled:
                got, when = unsettled.pop(response)
                if got in recorded:
                    recorded.remove(got)
                key = f"codex:{root}:compaction:{response}"
                if anchor is None or switched:
                    _COMPACTIONS.add(key)  # the model may have changed: see the docstring
                elif any(got[:4]):
                    yield key, _event(when, anchor, project, session, got, 0)
        elif kind == "response_item":
            if payload.get("type") == "web_search_call" and payload.get("status", "completed") == "completed":
                searches += 1
        elif kind == "event_msg":
            ptype = payload.get("type")
            if ptype == "thread_settings_applied":
                ts = payload.get("thread_settings") or {}
                if not isinstance(ts, dict) or not texts(ts, "model", "model_provider_id"):
                    left_out(NAME)
                    continue
                model = ts.get("model") or model
                if ts.get("model_provider_id"):
                    provider = PROVIDERS.get(ts["model_provider_id"], ts["model_provider_id"])
                if "service_tier" in ts:
                    tier = str(ts.get("service_tier") or "").lower()
                    speed = "fast" if tier in ("fast", "priority") else "standard"
                if anchor is not None and (model, provider, speed) != anchor:
                    switched = True
            elif ptype == "token_count":
                info = payload.get("info")
                if not isinstance(info, dict):
                    continue  # a rate-limit refresh with no usage in it
                total = info.get("total_token_usage")
                last = info.get("last_token_usage")
                total_c = _counts(total) if isinstance(total, dict) else None
                last_c = _counts(last) if isinstance(last, dict) else None
                since, recorded = recorded, []
                if total_c is None or total_c != previous:
                    unsettled.clear()
                before_last = previous_last
                if last_c is not None:
                    # Kept even from a re-sent total: a context estimate
                    # changes last_token_usage and nothing else.
                    previous_last = last_c
                if total_c is not None and total_c == previous:
                    continue  # the same snapshot re-sent
                got = _call(total_c, last_c, previous, before_last, since)
                if total_c is not None:
                    previous = total_c
                if got is None:
                    continue
                if got == UNATTRIBUTED:
                    _UNATTRIBUTED.add(f"codex:{root}:{':'.join(map(str, total_c))}")
                    continue
                if not any(got[:4]):
                    continue
                # Keyed on the thread's root and the running total, so a
                # forked thread that replays its parent's totals, or a copy of
                # the same file in archived_sessions, counts once.
                key = f"codex:{root}:{':'.join(str(x) for x in (total_c or got))}"
                use_model = model
                if not use_model:
                    use_model = LEGACY_MODEL
                    _STATE["guessed"].add(key)
                yield key, _event(obj.get("timestamp"), (use_model, provider, speed),
                                  project, session, got, searches)
                searches = 0
