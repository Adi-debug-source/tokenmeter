# Security

Tokenmeter reads the logs your coding harness writes on your Mac and prices
them. Nothing about your usage leaves your Mac. The only requests it makes
are these: exchange rates, which send only the string 'USD'; published price
lists for a model no table has, where an OpenAI model is looked up on its own
page, whose address names the model, the one case in which a model name is
sent; and each provider's pricing page, reread at most once a day after a
report to check it still agrees with the table. `--offline` or
`TOKENMETER_OFFLINE=1` stops all three (`--check-prices` still reads the pages
it is asked to check). A report that it sends anything else, fetches anything
else, or can be made to run something, is a security report.

Three things are asked through another program. While plans are shown at the
screen's edge, which is off by default, or when `--subscriptions` is run,
Tokenmeter starts the Claude Code already on the Mac, with no prompt, and
Claude Code asks Anthropic for the account's limits under its own login.
The same two switches stop it. Tokenmeter reads `.claude.json` for the copy of
the limits kept there and for which account it is, uses nothing else in it, and
keeps only a digest of the account. It never opens a login, token or cookie.

At the same times, and stopped by the same two switches, it starts `grok agent
stdio` if the `grok` command is on the Mac and has been used, sends it no
prompt, and asks it for the plan's billing. Grok asks xAI under its own login.
Tokenmeter reads only the percentage used, the period and the plan's name.
With xAI switched off in the app's Preferences, only `--subscriptions` runs it.

At the same times, and stopped by the same two switches, it runs `hermes usage
--provider openrouter --json` if Hermes Agent is on the Mac and has been used.
Hermes asks OpenRouter for the credit left, with the key it holds. Tokenmeter
reads only the amounts it prints, keeps the last of them beside the engine,
and never opens Hermes's settings or its keys. With OpenRouter switched
off in the app's Preferences, only `--subscriptions` runs it.

## Reporting a vulnerability

Please do not open a public issue for a vulnerability. Use GitHub's private
vulnerability reporting instead: on the repository's Security tab, choose
Report a vulnerability. That reaches the maintainer alone.

Say what you found, how to reproduce it (an invented log or import file is
ideal; never a real one), and which version (`tokenmeter --version`). You will
get a reply within a week, and a fix, when one is needed, in the next release,
with credit if you want it.

## What is in scope

- Anything that sends usage data, totals, project names or session ids off
  the Mac, or that fetches from an address other than the price lists and the
  exchange-rate service named in the README.
- A log line, an import file or a model name that runs script in the
  dashboard, breaks out of its HTML, or reaches a command.
- A way for another user account on the same Mac to read or change the
  ledger, the caches beside the engine or the dashboard.
- A crash or a wrong figure caused by crafted input: a damaged transcript, a
  compressed session, an import file, a price page, a rate response.

## Supported versions

The latest release only. Homebrew and a clone both install from source, so a
fix is available as soon as it is tagged and the formula points at it.
