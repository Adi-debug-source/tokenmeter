<div align="center">

<img src="docs/screenshots/icon.png" alt="The Tokenmeter icon" width="96">

# Tokenmeter

**What your AI coding would have cost at API rates.**

Tokenmeter reads the logs your coding agent already writes, prices every call at<br>
the provider's published rates, and keeps the answer in your menu bar.<br>
Nothing about your usage leaves your Mac.

[![tests](https://img.shields.io/github/actions/workflow/status/Adi-debug-source/tokenmeter/test.yml?branch=main&label=tests)](https://github.com/Adi-debug-source/tokenmeter/actions/workflows/test.yml)
[![release](https://img.shields.io/github/v/release/Adi-debug-source/tokenmeter?label=release&color=d97757)](https://github.com/Adi-debug-source/tokenmeter/releases/latest)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-d97757)](LICENSE)
[![macOS 12 or later](https://img.shields.io/badge/macOS-12%20or%20later-5c6371)](#install)
[![Python 3.9 or later, no packages](https://img.shields.io/badge/Python-3.9%2B%2C%20no%20packages-5c6371)](#install)

[Install](#install) · [What you get](#what-you-get) · [Why trust it](#why-the-numbers-can-be-trusted) · [How it works](#how-it-works) · [Harnesses](#supported-harnesses) · [Prices](#which-prices-are-confirmed) · [Privacy](#privacy)

</div>

![The dashboard opening: the chart, a day picked out, the currency switched, then each section](docs/screenshots/dashboard.gif)

On a subscription, a coding agent's usage is not billed per token, so you never see what it would cost. Tokenmeter works it out from the logs Claude Code, Codex, Gemini CLI and four other harnesses leave on disk. It is a counterfactual, not a bill.

<table>
<tr><td><b>Four ways to see it</b></td><td>A menu bar app that can also keep each plan's limits at the edge of the screen, a status line for Claude Code, a terminal report and an offline dashboard, all showing one engine's figures.</td></tr>
<tr><td><b>Numbers you can check</b></td><td>Claude Code's figures match its own <code>total_cost_usd</code> to ten decimal places. 260 tests, most guarding a bug that was once real.</td></tr>
<tr><td><b>Every rate from its maker</b></td><td>Eleven providers' price tables, each rate read from the provider's own page, dated, pinned by a test and compared with the live page daily.</td></tr>
<tr><td><b>Yours alone</b></td><td>Standard-library Python and a small Swift app. No packages, no account, no telemetry.</td></tr>
</table>

Everything shown on this page is an invented history, written by [`docs/screenshots/make_demo.py`](docs/screenshots/make_demo.py), not anyone's real usage.

## Install

```bash
git clone https://github.com/Adi-debug-source/tokenmeter.git
./tokenmeter/install.sh
```

Or with [Homebrew](https://brew.sh):

```bash
brew tap adi-debug-source/tokenmeter https://github.com/Adi-debug-source/tokenmeter
brew install adi-debug-source/tokenmeter/tokenmeter
tokenmeter-setup
```

Either way the same installer runs. It copies the engine to `~/.claude/tools/tokenmeter/`, builds the menu bar app into `~/Applications`, sets it to start at login, and, if you use Claude Code, adds the `/tokenmeter` command and the status line. If you already have a status line it is left alone; add `--statusline` to replace it, or `--no-app` to skip the menu bar app.

It needs macOS 12 or later, Python 3.9 or later with no packages to install, and, for the menu bar app, the Xcode Command Line Tools (`xcode-select --install`; Homebrew installs them for you). The menu bar app runs `/usr/bin/python3`, which those tools provide (3.9.6 in current versions).

<details>
<summary>Updating and removing</summary>

- **Updating.** Inside the clone, `git pull` and run `./install.sh` again. With Homebrew, `brew upgrade tokenmeter` and run `tokenmeter-setup` again: the formula lives in this repository, and Homebrew cannot write to your home folder itself, which is why setup is a separate step.
- **Removing.** `./install.sh --uninstall` inside the clone, or `tokenmeter-setup --uninstall` then `brew uninstall tokenmeter`. Your usage history is kept; the past weeks of your plans' limits go to the Bin with the engine, in `.limits.json`. Files are moved to the Bin rather than deleted, except the login item's generated plist, which is removed.

</details>

## What you get

One engine works everything out, and four faces show it.

### The menu bar app

<img src="docs/screenshots/menu-bar.png" alt="The menu bar app's menu" width="340" align="right">

The running figure, always visible, refreshed every 90 seconds. Click it for today, the last 7 days, the last 30 and all time, and tick the one to show.

- **Caching saved** says what caching was worth, all time.
- **What your plan is worth** sets this month's use at API rates against what you pay, once you type that in.
- **A warning row** appears only when a figure needs attention.
- **Where Today Went** splits the cost by cache writes, cache reads, output and input, then by model, harness or provider.
- **Preferences** holds the currency, one of seven, the switches, and which plans have a logo at the screen's edge.

<br clear="right">

### Your plans at the edge of the screen

<img src="docs/screenshots/beads.png" alt="A card open round two logos on the screen's edge: Claude's three limits, and what the week would have cost by model" width="340" align="right">

A small logo for each plan in use, on whichever edge you drag it to. The ring round it fills as that plan's tightest limit does. Point at one for its card:

- **How much of each limit is used**, and when it starts again.
- **What this week would have cost at API rates**, by model, and what 1% of the week comes to.
- **Every account**, each with a logo of its own.

Only what can be read exactly has a logo to begin with: a plan's limit, or the credit left on OpenRouter, which [Hermes Agent](https://github.com/NousResearch/hermes-agent) is asked for. Any other provider paid by the call has nothing left to show, so its cost is in the menu, the dashboard and the reports instead.

**You choose which are shown.** Preferences lists every plan, account and credit found on your Mac, each with a switch, and says why any is left out: a second Codex folder nothing has been run from, which may be a copy; a plan not read for a month; a provider with nothing left to read, which would show its cost only. Right-click a logo to hide it there and then. A choice changes only the logos, never a total, a report or the ledger.

It is off until you switch it on in Preferences. While it is on, Claude Code is asked for your limits every five minutes, which uses none of them ([what that sends](#privacy)). Codex's limits come from its logs and have not yet been checked against a real one. Grok's are asked of your own `grok` command, at the same times, or hourly once it has not answered for a day; when it cannot answer, the last figure in its log is shown with its age.

<br clear="right">

### The Claude Code status line and `/tokenmeter`

<img src="docs/screenshots/status-line.png" alt="The status line: model, context, this session's cost and today's" width="611">

Under every prompt: this session's cost, its agents included, today's cost across every project, and how full the context window is, as Claude Code reports it. Inside a conversation, `/tokenmeter` gives any report.

### The terminal report

![Two reports typed into a terminal: this week by day, then all time by model](docs/screenshots/terminal.gif)

```bash
tokenmeter                      # everything found, all time
tokenmeter --by model           # or project, day, week, month, session, hour and more
tokenmeter --since 30d          # a rolling window, or --period lastmonth for a calendar one
tokenmeter --sessions           # the dearest sessions
tokenmeter --html               # the dashboard, written to ~/Downloads and opened
tokenmeter --check-prices       # compare every price table with the provider's live page
```

Homebrew gives you the `tokenmeter` command; a clone needs [one alias](docs/commands-and-settings.md#every-command). [Commands and settings](docs/commands-and-settings.md) lists the rest. Every report names anything it had to estimate.

### The dashboard

`tokenmeter --html` writes one offline HTML page: spend over time, where the money goes, what caching was worth, the dearest sessions and when in the day the work happens, with a currency switcher and a page per harness when you use several. It prints every section on dark pages.

| Where the money goes | Harness by harness, and how far to trust it |
|---|---|
| ![Where the money goes, what caching is worth, and cost by model](docs/screenshots/dashboard-breakdown.jpg) | ![By harness, and how much of the total rests on verified readers and prices](docs/screenshots/dashboard-harnesses.jpg) |

## Why the numbers can be trusted

Tokenmeter's only claim is that its numbers are right, so most of the work in it is checking.

- **Checked against the harness's own figures.** Claude Code's match its own `total_cost_usd` to ten decimal places.
- **Every price in a table comes from its maker's own page**, read on a recorded date, pinned by a test and compared with the live page once a day. A model no table has is looked up online and labelled wherever it appears.
- **Each call is counted once.** Harnesses write the same response several times, so counting log lines overstates usage several times over.
- **History outlives the logs.** Claude Code deletes transcripts after 30 days by default. Tokenmeter keeps its own ledger of tokens, so 'all time' does not shrink.
- **Rates are dated.** A call is always priced at the rate in force on the day it was made.
- **Most of its tests guard a bug that was once real.** There are 254, with no network, run in CI on macOS and on Linux under four versions of Python.

## How it works

```mermaid
flowchart LR
    A["Harness logs<br>Claude Code, Codex, Gemini CLI,<br>OpenCode, Kilo Code, Kimi Code,<br>DeepSeek Harness, Grok Build,<br>Hermes Agent, --import"] --> B["Adapters<br>one reader per harness"]
    B --> C["Engine<br>de-duplicate, price, total"]
    P["Price tables<br>one per provider, dated rows"] --> C
    C <--> L[("Ledger<br>tokens per call,<br>append only")]
    C --> F1["Menu bar app"]
    C --> F2["Status line"]
    C --> F3["Terminal report"]
    C --> F4["Dashboard"]
```

All the arithmetic lives in `tokenmeter.py`, about 5,200 lines of standard-library Python. The adapters only read, the price tables only hold rates, and the four faces only display what the engine computes.

[How it works](docs/how-it-works.md) has the rest: the ledger, how total tokens are defined, rolling windows and calendar periods, what orchestration costs, and how it stays fast on a long history.

## Supported harnesses

Tokenmeter finds each harness's logs by itself. Each reader carries a verification status, and every report that uses an unverified one says so.

| Harness | Status | What it reads |
|---|---|---|
| Claude Code | **verified** | `~/.claude/projects`, and `~/.claude-*/projects` for further accounts, subagents and workflow agents included |
| OpenAI Codex CLI | unverified | `~/.codex/sessions` and `archived_sessions`, and the same in `~/.codex-*` |
| Gemini CLI | unverified | `~/.gemini/tmp/*/chats` |
| OpenCode | unverified | `~/.local/share/opencode/opencode*.db` |
| Kilo Code | unverified | `~/.local/share/kilo/kilo*.db`, from version 7.0 on |
| Kimi Code | unverified | `~/.kimi-code/sessions` |
| DeepSeek Harness | unverified | `~/.dsh/sessions` |
| Grok Build | unverified | `~/.grok/logs/unified.jsonl`; checked against 14 short real sessions so far |
| Hermes Agent | unverified | `~/.hermes/logs/agent.log` and its older copies, every profile included; only what that log still holds when Tokenmeter first reads it |
| Anything else | your data | `--import FILE`, in the [documented format](docs/import-format.md) |

**Verified** means checked against real logs and against the harness's own cost figures.

**Unverified** means built from the harness's published source code and tested against sample files made to that format, but not yet run against real logs. If you use one of these, please compare a figure against your own records and open an issue with a sample either way. One real sample is what it takes to promote an adapter to verified; see [adapters/README.md](adapters/README.md).

[docs/harnesses.md](docs/harnesses.md) has each reader's folders and the variables that move them, what each leaves out, how several harnesses are compared side by side, and the harnesses that have no reader and why.

## Which prices are confirmed

Eleven providers have a checked price table. Every report says how far each figure can be trusted:

1. **Confirmed against real usage:** Anthropic.
2. **Confirmed against the published page**, not yet against a real bill: OpenAI, Google, xAI, DeepSeek, Mistral, Moonshot, Z.ai, MiniMax, Xiaomi MiMo and Alibaba (Qwen).
3. **Looked up online**, and labelled so: every other provider, and other Qwen models.

[Every model and its rates](docs/prices.md) is generated from the tables. [How accurate it is](docs/accuracy.md) has the date each table was checked, what was measured and how, and what is not modelled. If you use a provider not yet compared with a real bill, please check a month against your invoice and open an issue whether it matches or not.

## Questions

- [What does 'all time' mean?](docs/questions.md#what-does-all-time-mean)
- [Why doesn't this match Claude Code's Stats tab?](docs/questions.md#why-doesnt-this-match-claude-codes-stats-tab)
- [Why doesn't this match the Claude app?](docs/questions.md#why-doesnt-this-match-the-claude-app)

## Limitations

- **macOS only, today.** The engine works as is on Linux; the menu bar app does not.
- **Only what is on this Mac.** Usage on a phone, in a browser or on another computer leaves no local log, unless you [import it](docs/import-format.md).
- **Some side calls leave no usable record**, so they are not counted. For Claude Code they came to under 1% of the cost, measured on 19 November 2026. [Every harness's are listed](docs/harnesses.md#what-a-reader-cannot-see).
- **Eight of nine harness readers are unverified:** only Claude Code's has been checked against real logs at length. Grok Build's matched Grok's own cost on 14 short sessions, and Hermes Agent's matched Hermes's own token totals on 7.
- **Not a bill.** Discounts, credits, taxes and failed requests are not in the logs.

## Privacy

Tokenmeter runs on your Mac and reports to nobody.

- **Reads:** the logs your harnesses already keep under your home folder and, for your plans' limits, the copy Claude Code keeps in `~/.claude.json` and which account it belongs to; nothing else in that file is used. Never a login, a token or a cookie.
- **Writes:** its ledger of token counts, `~/.claude/cost-ledger.jsonl`, a few caches beside the engine, and the dashboard page you ask for. The ledger holds tokens, never prompts, replies or money.
- **Sends:** nothing about you. It fetches public price lists, pricing pages and exchange rates; the one thing that ever names anything of yours is a lookup of an OpenAI model no table has, whose address carries the model's name. `--offline` or `TOKENMETER_OFFLINE=1` stops every request.
- **Asks Claude Code**, only while your plans are shown at the screen's edge or when you run `--subscriptions`: it starts your own Claude Code with no prompt, and that asks Anthropic for your limits, signed in as you, as its `/usage` screen does. Tokenmeter never sees the login. The two switches above stop this as well.
- **Asks Grok**, if you have used the `grok` command and at the same times: it starts your own `grok` with no prompt, and that asks xAI for your plan's limit, signed in as you. No session is made, Tokenmeter never sees the login, and the same two switches stop it. So does switching xAI off in Preferences, for the logos. Each time adds about 10 KB to grok's own log, which grok trims.
- **Asks Hermes Agent**, if you have it and at the same times: it runs `hermes usage --provider openrouter`, and Hermes asks OpenRouter for the credit left, with the key you gave Hermes. Tokenmeter never sees the key, and the same two switches stop it. So does switching OpenRouter off in Preferences, for the logos.
- **No account, no key, no telemetry.** There is nothing to sign in to.

[SECURITY.md](SECURITY.md) says exactly which requests are made and how to report a vulnerability privately.

## Contributing

The most useful contribution is a check against reality: a figure compared with your own records, or a price compared with an invoice. [CONTRIBUTING.md](CONTRIBUTING.md) says how, and what a pull request needs.

- A new harness: [adapters/README.md](adapters/README.md)
- A new or changed price: [pricing/README.md](pricing/README.md)
- Before anything else: `python3 tests/test_tokenmeter.py` (standard library only, about four seconds)
- How fast it is: `python3 tests/bench.py`
- How it is kept correct: [MAINTENANCE.md](MAINTENANCE.md)
- What changed in each version: [CHANGELOG.md](CHANGELOG.md)

## Licence

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 Aditya Kumar. The dashboard embeds Fraunces and Inter Tight under the SIL Open Font License; see [fonts/README.md](fonts/README.md).

Tokenmeter is an independent project. It is not affiliated with, endorsed by, or connected to Anthropic, OpenAI, Google, xAI, DeepSeek, Mistral, Moonshot AI, Z.ai or any other provider it prices, and model and product names belong to their owners.

Also by Aditya Kumar: [Bytemeter](https://github.com/Adi-debug-source/bytemeter), a macOS menu bar app that counts every byte your Mac sends and receives.
