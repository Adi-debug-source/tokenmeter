"""Claude Code transcripts. Verified.

Claude Code writes one JSONL transcript per session under its projects folder,
one line per event. Lines that carry an API response have a `message` with an
`id`, a `model` and Anthropic's own `usage` block, which is the shape the
engine prices natively, so nothing here translates tokens.

Verified against real transcripts and against Claude Code's own
`total_cost_usd` to ten decimal places. The test suite guards every way this
reader has been wrong before.
"""

from __future__ import annotations

import glob
import json
import math
import os
import re

from .common import home_note, left_out, other_homes, parse_time

NAME = "claude-code"
LABEL = "Claude Code"
STATUS = "verified"
PROVIDER = "anthropic"
FILES = "transcripts"
FILE = "transcript"


CONFIG_ENV = "CLAUDE_CONFIG_DIR"
DEFAULT_CONFIG = "~/.claude"


def _unfollowed():
    """CLAUDE_CONFIG_DIR's value when it is set but not an absolute path,
    else None.

    Claude Code takes the value as given, empty included: its configuration
    home is `(process.env.CLAUDE_CONFIG_DIR ?? join(homedir(),
    ".claude")).normalize("NFC")` ("??", not "||") and its projects folder
    `join(configHome, "projects")`, with no ~ expansion and no resolving
    against a fixed folder (names de-minified, from the published
    @anthropic-ai/claude-code 2.1.316 of 31 October 2026, its linux-x64
    build, read 2 November 2026). So an empty, relative or ~ value is
    relative to the folder Claude Code is working in: the one it was
    started in, or a worktree it has since moved into (it changes folder
    with process.chdir()), which Tokenmeter cannot know. Claude Code itself
    flags such a value ("the configuration home (CLAUDE_CONFIG_DIR) is not
    an absolute path")."""
    value = os.environ.get(CONFIG_ENV)
    return value if value is not None and not os.path.isabs(value) else None


def default_roots() -> list:
    """Claude Code's projects folder: $CLAUDE_CONFIG_DIR/projects when the
    value is an absolute path, else ~/.claude/projects. The override is
    documented by Claude Code and moves everything it writes, transcripts
    included. A value Claude Code reads relative to the folder it is
    working in (_unfollowed()) cannot be followed, so the default folder is
    read and notes() says so. A CLAUDE_CONFIG_DIR set in Claude Code's own
    settings files rather than the environment is not followed."""
    base = os.environ.get(CONFIG_ENV)
    if base is not None and _unfollowed() is None:
        return [os.path.join(base, "projects")]
    return [os.path.join(os.path.expanduser(h), "projects") for h in [DEFAULT_CONFIG] + homes()]


def homes() -> list:
    """The configuration folders of further accounts, as "~/.claude-work":
    Claude Code's documentation has each account given a CLAUDE_CONFIG_DIR of
    its own, named so. An account keeps its .claude.json in that folder, and a
    copy of ~/.claude has none. Only the one the variable names, when it names
    one of them."""
    found, base = other_homes(DEFAULT_CONFIG, "projects", ".claude.json"), os.environ.get(CONFIG_ENV)
    if base is None or _unfollowed() is not None:
        return found
    return [h for h in found if os.path.expanduser(h) == os.path.normpath(base)]


# Whether this scan read a transcript inside the default projects folder,
# and whether it read one outside it, for notes(). Cleared by reset(), which
# the engine calls as each scan starts.
_READ = {"default": False, "other": False}


def _default_projects() -> str:
    return os.path.normpath(os.path.join(os.path.expanduser(DEFAULT_CONFIG), "projects"))


def notes() -> list:
    """What the report must say about where Claude Code's transcripts were
    looked for. An unfollowed CLAUDE_CONFIG_DIR is named unless this scan's
    transcripts all came from other folders (--projects-dir or
    TOKENMETER_CLAUDE_PROJECTS), where the default folder was not read and
    saying it was would be wrong. A scan that read none is still told, as the
    transcripts it missed may be the very ones the variable moved."""
    value = _unfollowed()
    if value is None or (_READ["other"] and not _READ["default"]):
        return []
    return [home_note(CONFIG_ENV, value, LABEL, DEFAULT_CONFIG + "/projects", FILES)]


def reset() -> None:
    _READ.update(default=False, other=False)


def files(roots: list, project: str = "", session: str = "") -> list:
    """Every transcript under the given folders, at any depth.

    The single place that knows the on-disk layout. Subagent transcripts live
    in <session>/subagents/agent-*.jsonl, a level deeper than the session
    files, and workflow agents' in <session>/subagents/workflows/<id>/, so a
    "*/*.jsonl" glob silently drops every agent's tokens, which are real API
    calls and real money.
    """
    paths = []
    for root in roots:
        paths.extend(glob.glob(os.path.join(root, "**", "*.jsonl"), recursive=True))
    if session:
        # The session's own transcript, plus the agents it started.
        paths = [p for p in paths
                 if os.path.basename(p).startswith(session)
                 or f"{os.sep}{session}" in p and f"{os.sep}subagents{os.sep}" in p]
    if project:
        paths = [p for p in paths if project_matches(project, _where(p)[0])]
    return paths


def slug(text: str) -> str:
    """A working directory as Claude Code names its project folder: every
    character that is not a letter or digit becomes "-", so /Users/sam/code/My
    App becomes -Users-sam-code-My-App."""
    return re.sub(r"[^A-Za-z0-9]", "-", text)


def project_matches(wanted: str, project: str, cwd: str = "", under: bool = False) -> bool:
    """Whether --project's text names this project, ignoring case: found in
    it as written, or its slug found in the project's slug.

    Claude Code records a project as its folder's slug and every other source
    as a real path, so the folder's own name ("My App"), its full path, the
    slug and any part of these each find the project whichever way it was
    recorded. Matching the text alone found nothing for a folder whose name
    has a space or punctuation, or for a full path.

    With under=True, wanted is a folder (--project ., the current one) and the
    project matches only if it is that folder or one inside it: a worktree or
    a scratch folder under it counts, a sibling that merely starts with its
    name (app-v2 beside app) does not. The call's own working folder, cwd,
    decides where a transcript recorded one; a call that only the ledger
    holds has no cwd, and its project's slug stands in, where a slash and a
    hyphen read alike. Finding the folder's slug anywhere in the project's,
    as the plain match does, took the sibling and anything named like it.
    """
    wanted, project = wanted.lower(), project.lower()
    if not under:
        return wanted in project or slug(wanted) in slug(project)
    folder = wanted.rstrip(os.sep) or os.sep
    if cwd:
        cwd = cwd.lower()
        return cwd == folder or cwd.startswith(folder.rstrip(os.sep) + os.sep)
    if project == folder or project.startswith(folder.rstrip(os.sep) + os.sep):
        return True
    return slug(project) == slug(folder) or slug(project).startswith(slug(folder) + "-")


def session_files(path: str) -> list:
    """One session's transcript followed by the transcripts of every agent it
    started, at any depth below <folder>/<stem>/.

    Subagents write to <stem>/subagents/agent-*.jsonl and workflow agents to
    <stem>/subagents/workflows/<id>/agent-*.jsonl, beside the session's own
    <stem>.jsonl. Their calls are made for that session, so its cost includes
    them. An agent's own transcript stands for its session, so the session's
    transcript and every agent's come back for it too, the session's left out
    once it is no longer on disk; reading the agent's file alone priced part
    of a session under the session's name. A session that started no agents
    is its transcript alone.
    """
    folder = _session_folder(path)
    stem = folder or os.path.splitext(path)[0]
    own = stem + ".jsonl" if folder else path
    agents = glob.glob(os.path.join(glob.escape(stem), "**", "*.jsonl"), recursive=True)
    return ([own] if own == path or os.path.isfile(own) else []) + sorted(agents)


def looks_like(line: str) -> bool:
    """Whether a line from an unknown file is a Claude Code transcript line."""
    return '"sessionId"' in line or ('"message"' in line and '"payload"' not in line)


def dedup_key(msg: dict, record: dict):
    """One API response can be written to disk many times, once per content
    block and again whenever a session is resumed. The message id is what
    identifies the response itself."""
    return msg.get("id") or f"{record.get('requestId')}|{record.get('uuid')}"


# Every count the engine reads from a usage block with int(), by the block
# it sits in (None for the usage block itself).
COUNTS = {None: ("input_tokens", "output_tokens", "cache_read_input_tokens",
                 "cache_creation_input_tokens"),
          "cache_creation": ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens"),
          "output_tokens_details": ("thinking_tokens",),
          "server_tool_use": ("web_search_requests",)}


def _readable(usage: dict) -> bool:
    """Whether every count in a usage block is one the engine can add up:
    absent or empty, or a finite int or float. Text, a bool, Infinity, NaN
    or an integer too large for a float ended every report."""
    for block, keys in COUNTS.items():
        within = usage if block is None else usage.get(block)
        if not within:
            continue
        if not isinstance(within, dict):
            return False
        for k in keys:
            v = within.get(k)
            if not v:
                continue
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                return False
            try:
                if not math.isfinite(v):
                    return False
            except OverflowError:
                return False
    return True


def _session_folder(path: str) -> str:
    """The <project>/<session> folder an agent's transcript lies under, or ""
    for a session's own transcript.

    A subagent's transcript lies directly in <session>/subagents/, a workflow
    agent's in <session>/subagents/workflows/<id>/, and these two layouts are
    the only ones that mark an agent. Looking only at the file's own folder
    missed every workflow agent; looking for a folder named subagents at any
    depth would take one above the projects folder for an agent's too.
    """
    folder = os.path.dirname(path)
    if os.path.basename(folder) == "subagents":
        return os.path.dirname(folder)
    workflows = os.path.dirname(folder)
    subagents = os.path.dirname(workflows)
    if os.path.basename(workflows) == "workflows" and os.path.basename(subagents) == "subagents":
        return os.path.dirname(subagents)
    return ""


def _where(path: str) -> tuple:
    """(project, session, is_subagent) for one transcript, from where it lies.

    A session's own transcript is <project>/<session>.jsonl, and an agent's
    lies below <project>/<session>/ (_session_folder()). Taking the agent's
    own folder as the project filed every workflow agent's calls under a
    project named after its workflow and a session named after its file.
    """
    folder = _session_folder(path)
    if folder:
        return os.path.basename(os.path.dirname(folder)), os.path.basename(folder), True
    return os.path.basename(os.path.dirname(path)), os.path.basename(path)[:-6], False


def reading(path: str) -> None:
    """Note for notes() that this scan read a transcript, and whether it lies
    in the default projects folder. records() calls it; so does the engine
    when it takes an unchanged transcript's calls from its scan cache."""
    inside = os.path.normpath(path).startswith(_default_projects() + os.sep)
    _READ["default" if inside else "other"] = True


_USAGE = b'"usage"'


def _usage_lines(fh):
    """The lines of a transcript opened in binary that can carry a usage
    block, as text.

    Two lines in three carry none and are tool output, several kilobytes
    each, so the test is made on the bytes and only a line that passes is
    decoded. Decoding every line to test it as text was half of a scan's
    time. A line ends at \n, \r or \r\n, as it does for a file opened as
    text. The one difference from that: a line whose "usage" is broken up by
    bytes that are not UTF-8 is not seen, where decoding first dropped them
    and found it.
    """
    for raw in fh:
        if _USAGE not in raw:
            continue
        for line in raw.split(b"\r") if b"\r" in raw else (raw,):
            if _USAGE in line:
                yield line.decode("utf-8", "ignore")


def records(path: str):
    """Yield (key, event) for every line that carries an API response.

    The same key is yielded more than once when a response was written more
    than once. The engine keeps the earliest sighting's attribution and the
    largest usage block, because the early copies of a streamed reply carry an
    output count that is still climbing.
    """
    reading(path)
    project, session, is_subagent = _where(path)
    try:
        fh = open(path, "rb")
    except OSError:
        return
    with fh:
        for line in _usage_lines(fh):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            msg = d.get("message")
            if not isinstance(msg, dict):
                continue
            usage = msg.get("usage")
            if not isinstance(usage, dict):
                continue
            model = msg.get("model") or ""
            if isinstance(model, str) and (not model or model.startswith("<")):
                continue  # synthetic, no API call was made
            if (not isinstance(model, str) or not isinstance(msg.get("id") or "", str)
                    or not _readable(usage)):
                left_out(NAME)
                continue
            yield dedup_key(msg, d), {
                "when": parse_time(d.get("timestamp")),
                "model": model,
                "provider": PROVIDER,
                "project": project,
                "session": session,
                "cwd": d.get("cwd") or "",
                "sidechain": is_subagent or bool(d.get("isSidechain")),
                "source": NAME,
                "_usage": usage,
            }
