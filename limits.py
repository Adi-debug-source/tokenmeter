"""How much of each subscription is used, as its own tool reports it.

Reads only, as the adapters do: it returns what a tool said, and
subscriptions() in tokenmeter.py sets the spend beside it. Nothing here opens
a login, a token or a cookie.

Claude: Claude Code answers for itself. It is started with no prompt, asked
for its usage over the control channel its SDK uses (get_usage), and answers
in about half a second without calling a model (2.1.358, 26 December 2026).
The request is not in Claude Code's documentation, so an update can change
it: whatever does not have the expected shape is left out. When Claude Code
cannot be asked, the copy it keeps in .claude.json is used, with its age.
The status line is sent the same limits, but it does not run in the Claude
desktop app.

Codex: its sessions carry rate_limits on their token_count lines
(adapters/codex.py). Unverified, as that reader is.
"""

from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import shutil
import subprocess

from adapters.common import parse_time

ASK_SECONDS = 20
# The menu bar runs under launchd, whose PATH has none of these.
CLAUDE_PLACES = ("~/.local/bin/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude",
                 "~/.claude/local/claude",
                 "~/Library/Application Support/Claude/claude-code/*/*/claude.app/Contents/MacOS/claude",
                 "~/Library/Application Support/Claude/claude-code/*/claude.app/Contents/MacOS/claude")
CLAUDE_ASK = ["-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
              "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config"]


def _number(v):
    """v when it is a finite number from 0 up, else None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
        return None
    return float(v)


def moment(v):
    """v when it can be a time in seconds, 2001 to 2286, else None: one in
    milliseconds is no date that can be shown."""
    return v if _number(v) is not None and 1e9 < v < 1e10 else None


def _epoch(text):
    when = parse_time(text) if isinstance(text, str) else None
    return when.timestamp() if when else None


def _limit(name, percent, resets_at, span=None):
    """span is how long the limit's window is, in seconds. Claude does not
    say, but has only the five hours and weeks."""
    return {"name": name, "percent": percent, "resets_at": moment(resets_at),
            "span": span or (5 * 3600 if name == "5h" else 7 * 86400)}


def kept(reading) -> dict | None:
    """A saved reading, or None when it is not one."""
    try:
        found = [_limit(str(x["name"]), _number(x["percent"]), x["resets_at"], _number(x["span"]))
                 for x in reading["limits"]]
        if moment(reading["asof"]) is None or any(x["percent"] is None for x in found):
            return None
        return {"plan": str(reading["plan"]), "asof": reading["asof"], "limits": found,
                "own_percent": _number(reading["own_percent"])}
    except (KeyError, TypeError):
        return None


def _written(path) -> float:
    """When a file was last written; 0 for one that has gone, or a link to it."""
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def _claude_reading(rates, plan, asof) -> dict | None:
    """Claude's own answer as a reading, or None when it holds no limit or is
    not in the shape it had."""
    try:
        return _claude_limits(rates, plan, asof)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def _claude_limits(rates, plan, asof) -> dict | None:
    limits = []
    for row in rates.get("limits") or []:
        name = {"session": "5h", "weekly_all": "Week"}.get(row.get("kind"))
        if row.get("kind") == "weekly_scoped":
            name = str(row["scope"]["model"]["display_name"])
        percent = _number(row.get("percent"))
        if name and percent is not None:
            limits.append(_limit(name, percent, _epoch(row.get("resets_at"))))
    if not limits:
        for key, name in (("five_hour", "5h"), ("seven_day", "Week")):
            row = rates.get(key) or {}
            percent = _number(row.get("utilization"))
            if percent is not None:
                limits.append(_limit(name, percent, _epoch(row.get("resets_at"))))
    if not limits:
        return None
    # Chats and Cowork use the same weekly limit and leave no log to price, so
    # Claude Code's own part of it is kept apart.
    own = None
    for row in (rates.get("seven_day_breakdown") or {}).get("rows") or []:
        if row.get("key") == "claude_code":
            own = _number(row.get("percent_of_limit"))
    return {"plan": plan, "asof": asof, "limits": limits, "own_percent": own}


def _plan(name) -> str:
    return name.replace("claude_", "").replace("_", " ").capitalize() if isinstance(name, str) else ""


def _claude_config(home: str) -> dict:
    """.claude.json, which Claude Code keeps in CLAUDE_CONFIG_DIR, or in the
    home folder when that is not set."""
    folder = home or os.environ.get("CLAUDE_CONFIG_DIR") or "~"
    try:
        with open(os.path.join(os.path.expanduser(folder), ".claude.json"), encoding="utf-8") as f:
            config = json.load(f)
    except (OSError, ValueError):
        return {}
    return config if isinstance(config, dict) else {}


def digest(account: str) -> str:
    """Tells one account from another and cannot be turned back into it."""
    return hashlib.pbkdf2_hmac("sha256", account.encode("utf-8"), b"tokenmeter", 100_000).hex()[:12]


def claude_account(home: str = "") -> str:
    """A short digest that differs between accounts, "" when signed out. The
    account's own id, name and address are never kept."""
    account = _claude_config(home).get("oauthAccount")
    uuid = account.get("accountUuid") if isinstance(account, dict) else None
    return digest(uuid) if isinstance(uuid, str) and uuid else ""


def claude_saved(home: str = "") -> dict | None:
    """The limits Claude Code last kept for itself, which can be hours old."""
    config = _claude_config(home)
    saved, account = config.get("cachedUsageUtilization"), config.get("oauthAccount")
    if not isinstance(saved, dict) or not isinstance(account, dict):
        return None
    asof = moment((_number(saved.get("fetchedAtMs")) or 0) / 1000)
    if asof is None or saved.get("accountUuid") != account.get("accountUuid"):
        return None
    return _claude_reading(saved.get("utilization"), _plan(account.get("organizationType")), asof)


def claude_programs() -> list:
    """Every Claude Code on this Mac, the one on PATH first and the desktop
    app's own copy last, its newest version first."""
    found = [shutil.which("claude")]
    for place in CLAUDE_PLACES:
        found += sorted(glob.glob(os.path.expanduser(place)), key=_written, reverse=True)
    return list(dict.fromkeys(p for p in found if p and os.access(p, os.X_OK)))


def claude_asked(home: str = "", now: float = 0.0) -> dict | None:
    """The limits as Claude Code gives them now, or None."""
    env = dict(os.environ, DISABLE_AUTOUPDATER="1")
    env["PATH"] = os.pathsep.join([env.get("PATH", ""), "/opt/homebrew/bin", "/usr/local/bin"])
    # With a key set it answers for the key, which has no limits.
    env.pop("ANTHROPIC_API_KEY", None)
    if home:
        env["CLAUDE_CONFIG_DIR"] = os.path.expanduser(home)
    ask = json.dumps({"type": "control_request", "request_id": "tokenmeter",
                      "request": {"subtype": "get_usage", "skip_behaviors": True}}) + "\n"
    for program in claude_programs():
        try:
            out = subprocess.run([program] + CLAUDE_ASK, input=ask, stdout=subprocess.PIPE, cwd="/", env=env,
                                 stderr=subprocess.DEVNULL, timeout=ASK_SECONDS, encoding="utf-8").stdout
        except subprocess.TimeoutExpired:
            return None  # the others would keep the menu bar waiting as long
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
        for line in out.splitlines():
            try:
                answer = json.loads(line)["response"]["response"]
                reading = _claude_reading(answer["rate_limits"], _plan(answer.get("subscription_type")), now)
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
            if reading:
                return reading
    return None


def codex_logged(roots: list) -> dict | None:
    """The limits on the newest token_count line that carries any, from the
    three sessions last written to under these folders."""
    paths = [p for root in roots for p in glob.glob(os.path.join(root, "**", "*.jsonl"), recursive=True)]
    newest = None
    for path in sorted(paths, key=_written)[-3:]:
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                lines = [line for line in f if '"rate_limits"' in line]
        except OSError:
            continue
        for line in reversed(lines):
            reading = _codex_reading(line)
            if reading:
                if newest is None or reading["asof"] > newest["asof"]:
                    newest = reading
                break
    return newest


def _codex_reading(line: str) -> dict | None:
    try:
        row = json.loads(line)
        rates, asof = row["payload"]["rate_limits"], _epoch(row["timestamp"])
        # One with a model of its own is that model's quota, not the plan's.
        if rates.get("normal_model_slug") or asof is None:
            return None
        limits = []
        for key in ("primary", "secondary"):
            window = rates.get(key) or {}
            percent, minutes = _number(window.get("used_percent")), _number(window.get("window_minutes"))
            if percent is None or not minutes:
                continue
            name = "Week" if minutes == 10080 else f"{minutes / 60:g}h" if minutes < 1440 else f"{minutes / 1440:g} days"
            limits.append(_limit(name, percent, _number(window.get("resets_at")), minutes * 60))
        plan = _plan(rates.get("plan_type"))
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    return {"plan": plan, "asof": asof, "limits": limits, "own_percent": None} if limits else None
