# Changelog

## 2.4.2, unreleased

- **OpenRouter's logo stays when it cannot be reached.** One failed try
  could put a Claude or Codex account's figures, or none at all, in place of
  the credit last read. With no credit read yet, it was then an hour before it
  was asked for again; now it is five minutes when the network, a proxy or
  OpenRouter itself is down. A wrong figure saved that way is dropped.
- **A plan's five-hour limit says when it resets, as 17:40**, in the widget
  and in `--subscriptions`. It said how long was left, which was out of date
  as soon as it was read.

## 2.4.1, 2 January 2027

- **Xiaomi MiMo's prices are checked against its live page again.** Xiaomi
  moved the copy Tokenmeter reads, so the daily check failed and would have
  warned anyone using MiMo that the page could not be read. No price has
  changed.

## 2.4.0, 2 January 2027

- **Models on OpenRouter and Nous Portal have prices.** One that no table and
  no LiteLLM entry covered was counted at $0.00 under a 'no price' warning.
  Its price now comes from the host's own public list, long prompts and
  cheaper hours included, and is labelled as looked up. If you use either,
  your total may rise. OpenRouter's automatic routers, which have no price of
  their own, and a few entries with a fee for each request or several
  long-prompt prices keep the warning.
- **A free model is said to be free**, and no longer warned about. A free route
  to an open-weight model whose maker has a table, as `z-ai/glm-5.3:free`, is
  priced at the maker's rate, as its paid route always was.
- **Another maker's model called through Claude Code is priced as itself**,
  from the maker (`glm-5.3`) when a table has it, or from a host
  (`z-ai/glm-5.3`) when a table or OpenRouter's list does. It was charged at
  Claude's flagship rate, so if you point Claude Code at another service your
  total may fall. Any other still is, and is flagged.
- **Open-weight models on Nous Portal are priced at their maker's rate**, as
  OpenRouter's are.
- Prices looked up online share one note for each list they came from. Those
  from a host's own list no longer ask for attention in the menu.
- A looked-up price whose cache write, long-prompt or hourly part changes is
  updated at its weekly check, from that day on. Only changes to input, output
  and cache reads were noticed.
- `grok-5-beta` is in xAI's table, at the half price it has during its beta.

## 2.3.1, 1 January 2027

- **Grok's weekly limit is up to date.** It came only from the log the `grok`
  command writes when it runs, so use of the plan elsewhere, as in Hermes Agent
  or the Grok Build app, was missing until the next run. `grok` is now asked
  every five minutes while the logos are shown, and by `--subscriptions`, with
  no prompt and none of the limit used. When it cannot answer, the log's last
  figure is shown with its age, as before, and after a day it is asked hourly.
- Switching xAI off in Preferences stops this.

## 2.3.0, 31 December 2026

- **You choose which plans have a logo at the screen's edge.** Preferences
  lists every plan, account and prepaid credit found on your Mac, each with
  its folder, how much of it is used or left, and a switch. Right-click a logo
  to hide it, or use VoiceOver's actions on it. If you change nothing, nothing
  changes.
- **What was left out in silence is listed with its reason**, and can be
  switched on: a second Codex folder nothing has been run from, which may be a
  copy or an account not used yet; a plan not read for over a month, which
  then says when it last was; and a provider with nothing left to read, which
  shows its cost of the last 7 days and a broken ring.
- A choice changes only the logos. Every total, every report, `--subscriptions`
  and the ledger are as they were.
- **OpenRouter switched off is no longer asked for.** Hermes Agent was started
  for it every five minutes while the logos were shown.
- Choices are kept with the app's other settings on your Mac, by folder and
  never by account name. They outlast an update and an account that goes away
  and comes back.
- `--summary-json` gains `widget`, everything found, beside `subscriptions`.

## 2.2.0, 31 December 2026

- **Grok Build is counted.** The `grok` command's calls are read one by one
  from `~/.grok/logs/unified.jsonl` and priced at xAI's rates, the higher
  rate from 200K prompt tokens included. On 14 short real sessions the calls,
  tokens and cost all matched Grok's own totals exactly. It is still marked
  unverified: subagents, resumed sessions and long prompts have not been
  checked.
- Grok trims that log as it grows, so calls it trimmed before Tokenmeter
  first ran are not counted.
- **Hermes Agent is counted.** Its main calls, background reviews and side
  questions are read one by one from `~/.hermes/logs/agent.log`, in every
  profile, whatever model they went to. On 7 real sessions every token
  matched Hermes's own totals. It is unverified too: no bill has been
  compared.
- Hermes's log rotates, so only the calls it still holds when Tokenmeter
  first reads it are counted; from then on the ledger keeps them. Titles,
  compression and other helper calls never reach that log.
- **Grok's weekly limit is shown as Claude's is**, on the xAI card at the
  screen's edge and in `--subscriptions`: the plan, how much is used, when it
  starts again, and what the same week would have cost, Grok's calls in Hermes
  included. Grok writes the figure to its log only when it runs, so the card
  says how old it is, and drops the figure once that week is over.
- `grok-4.7-build-fast` is priced at twice `grok-4.7`, as Grok's own model
  list says.
- **The card at the screen's edge is one shape.** The black tab grows into the
  card round its logos, where the card used to hang off the tab by a join
  that pinched when the two were nearly the same height. The logos stay
  where they were, and the ones not open are dimmed.
- **Only what can be read as left has a logo there**, and a place in
  `--subscriptions`: a plan with a limit, or OpenRouter's credit. Other hosts
  paid by the call and API-key use have nothing left to show, so they are gone
  from both; their cost is in every report as before.
- A plan keeps its logo for a month after its limit was last read, unless you
  sign out of it. When the
  limit has started again and nothing has been read since, the card says so
  and the ring is broken, so it is not taken for 0% used. `--summary-json`
  gains a `waiting` key for it under `subscriptions`.
- On the card, 1% used shows as a dot where it could not be seen, a long
  model name no longer runs into its percentage, and new figures arriving
  while the card opens no longer make it jump.
- **OpenRouter's credit is shown at the screen's edge** and in
  `--subscriptions`: how much is left, in dollars as OpenRouter bills it, with
  the last 7 days' API price by model below. Hermes Agent is asked for it, so
  it needs Hermes set up with an OpenRouter key; the key is never read here.
- A key can have a limit of its own, which is not the account's credit. The
  credit is set against a total, with a ring, only where the two agree; a
  tighter limit is given its own line; with no total the ring is broken.
- `--summary-json` gains a `credit` key under `subscriptions`.
- **It is a new request**, made by Hermes to OpenRouter with your key, at most
  every five minutes and only while the logos are shown or `--subscriptions`
  runs. `--offline` stops it.
- **Qwen 4 has a checked price table**: `qwen4-35b-a3b` and `qwen4-max`, at
  Alibaba's international rates. `qwen/qwen4-35b-a3b` on OpenRouter, Hermes
  Agent's calls included, was counted as $0 with a note to add a price; it is
  now priced at its maker's rate, as other open-weight models are, whichever
  host served it. Other Qwen models are still looked up online, and one the
  lookup cannot price is counted at `qwen4-max`'s rate and marked estimated.

## 2.0.0, 26 December 2026

- **Your plans at the edge of the screen.** A small logo for each plan in use,
  on whichever edge you drag it to, with a ring that fills as its tightest
  limit does. Point at one and a card opens: how much of each limit is used and
  when it starts again, what this week would have cost at API rates by model,
  what 1% of the week comes to, and how last week ended. It is off until you
  switch on Show Plans at the Screen's Edge in Preferences.
- **`--subscriptions`** gives the same in the terminal, with every week seen so
  far, and `--subscriptions --json` gives it to a script. `--summary-json` gains
  a `subscriptions` key.
- **Asking for the limits is the one new thing that reaches the network**, and
  only while the logos are shown or `--subscriptions` runs: your own Claude
  Code is started with no prompt and asks Anthropic, signed in as you. It uses
  none of your limits, and `--offline` stops it. Tokenmeter never sees the
  login.
- **A second account's calls are counted.** Folders named `~/.claude-*` and
  `~/.codex-*` are read beside the usual ones, as Claude Code's documentation
  has each account keep its own. If you have one, your totals go up by what was
  used in it. A Claude folder counts as an account when it holds its own
  `.claude.json`, so a plain copy of `~/.claude` is left alone.
- Codex's limits are read from its logs and, like its reader, are not yet
  checked against real ones.
- The first refresh after updating counts everything again, once.

## 1.6.0, 26 December 2026

- **An all-time report and the dashboard open in about a third of a second**
  where they took 7 and 9 seconds, and in 70 MB of memory where they took 600,
  on a real history of 156,000 calls. They start from the count the menu bar
  keeps and add only what is new, as the menu bar has since 1.5.0. The first
  report of a day still counts everything, unless the menu bar already has, and
  so does one with a window or a filter. Every figure was the same on that
  history, but for the last digits of a fraction of a cent.
- The tests keep what guards the figures, the ledger, private files and the
  network: 212, down from 771.

## 1.5.1, 26 December 2026

For anyone sending a change. Nothing in the tool itself is different, and no
figure moves.

- The contributing guide says what a change is judged on: the least code that
  does the job, every line explained, and no test removed or loosened to get
  a pass.
- A pull request opens with a short form: what it fixes or adds, how it was
  tested, and which tests changed and why.

## 1.5.0, 22 December 2026

- **The menu bar refreshes in about half a second instead of 8**, and in 65
  MB of memory instead of 800, on a real history of 151,000 calls. It keeps
  the total of every call that can no longer change and adds only the rest;
  anything that could change an old call, and each new day, still counts
  everything. Every figure, note and ledger row was the same on that history.
- **Is my plan worth it?** Type what you pay a month in the menu bar's
  Preferences and the menu shows this month's use at API rates beside it, and
  how many times over it is. `--plan 30`, or `--plan '25 GBP'`, adds the same
  to the report and to `--json`.
- The menu's warning about a price page appears only when the page differs for
  a model in your history. A provider listing a model you have never called
  no longer shows '1 Note Needs Attention'; the note is still under the
  report and on the dashboard.
- The menu bar no longer freezes when the engine gets stuck or prints a great
  many warnings: it stops waiting after ten minutes and tries again.
- The installer writes Claude Code's `settings.json` beside the old one and
  swaps it in, so an install cut short cannot leave it damaged, and settings
  it cannot change no longer stop an install or an uninstall halfway.
- **GPT-5.6 Sol is back at $5 in and $30 out per million tokens from 1
  December 2026**, when OpenAI's promotional price ended. Calls since then
  were priced at $4 and $20.
- **Gemini 2.5 Pro is priced at Gemini 3.8 Flash's rates from 1 December
  2026**, which is what Google has billed its requests at since then. Calls
  since then were priced at 2.5 Pro's own, higher rates.
- Cached input on Mistral Small 4, the three Ministral 3 models and Codestral
  costs the same as input from 27 November 2026, when Mistral's page stopped
  printing a lower price.
- New models: Claude Opus 5.6 and Sonnet 5.6, GPT-6.3 Astra, GPT-6.3 Astra for
  Law, GPT-6.2 Cyber and OpenAI's seven Healthcare configurations, Kimi K3.2 Flash,
  Gemini Helium, GLM-5.4, MiniMax-M4 and M4-Highspeed, Mistral 5 Nano and 5
  Flash, and GLM-5.4, GLM 5.3 Flash and DeepSeek V4.1 Flash as Mistral hosts
  them. From 12 January 2027 cache writes on the Gemini 4 models cost 1.25
  times input, as Google has announced.
- Claude Sonnet 4.5 is counted as retired, from 30 November 2026. Ten more
  models are no longer on their makers' price pages and are counted as
  retired, so older usage is still priced: GPT-5, 5 mini, 5 nano and 5 pro,
  o3 and o3-pro, Gemini 4 Argon, 2.5 Pro and 2.5 Flash, and Codestral, which
  Mistral switches off on 31 December 2026.
- `--check-prices` and the daily check read Google's, Mistral's and MiniMax's
  pages again. All three had changed their layout. Mistral's check now also
  names a model the table lacks.
- A MiniMax model nobody has priced is charged at MiniMax-M4's rate as the
  stand-in, where it was M3's.

## 1.4.2, 21 November 2026

A wording release: the help text, the docs and one stricter test. No figure
moves.

- `--help` says what repeating `--projects-dir` does: 'repeat it, this
  Mac's folder included, to count them as one history', where it said 'to
  combine machines'.
- The docs say Mac where they said 'the machine', and put quoted words in
  single quotes. They count all 11 retired Anthropic models, the accuracy
  page says ten decimal places as the README does, and they describe the
  90-second refresh and the currency in the Preferences window. The README
  ends with a link to Bytemeter.
- The online lookup's test answers only the exact Anthropic page the lookup
  reads, so it also pins which page is fetched. This clears a CodeQL alert,
  and only the test changed.
- For contributors: a verify skill, `.claude/skills/verify/SKILL.md`,
  smoke-tests the engine, the dashboard and the menu bar app on invented
  data before a commit, and 'Releasing a change' in MAINTENANCE.md gains
  the release page step.

## 1.4.1, 21 November 2026

The menu bar refreshes every 90 seconds rather than every minute. Each
refresh runs the engine, about 4 seconds of one core on a large history, so
this costs a third less battery. Refresh Now (Cmd+R) still gives a fresh
figure at once. No figure moves.

## 1.4.0, 21 November 2026

The menu bar's menu is short again: about twelve rows, where it was about
40 lines and taller than a 13-inch screen. It follows the same pattern as
Bytemeter's menu. No figure moves.

### Menu bar

- **Four period rows**, Today, Last 7 days, Last 30 days and All time, the
  cost in full contrast and, with Show Tokens on, the tokens grey beside it.
  Click one, or reach it with the arrow keys and Return, to put it in the
  menu bar.
- **One line on caching**: "Caching saved $744.38 all time, 5.9x", or what
  it cost when caching was dearer. The With and Without cache reads rows,
  the percentage cheaper, the cache hit line and the text sparkline leave
  the menu; the dashboard and the terminal report still give them.
- **A warning row only when a note needs attention**, with every note in
  its submenu. The Notes item goes; the dashboard's footer has every note.
- **Where Today Went** follows the ticked period ("Where 7 Days Went") and
  holds its cost split, with a bar in the dashboard's colours, then the
  all-time breakdown by model. **Break Down By** moves inside it and still
  switches between model, harness and provider.
- **Preferences** (Cmd+comma, or a click) opens a small window with
  Currency and Show Tokens. Your choices carry over. Command-T, which
  flipped Show Tokens while the menu was open, goes with the switch.
- Commands are in title case: Open Dashboard (Cmd+D, new), Refresh Now,
  Quit Tokenmeter.

### Screenshots

- `docs/screenshots/menu_shot.swift` takes the menu's picture from the demo
  history unaided, with the app's new `--open-menu`. Every README image and
  the social preview are retaken from one demo, made on 21 November 2026.
- `make_demo.py` always gives the `--now` day some work, even at a weekend,
  so a capture made on a Saturday no longer shows Today at nothing. No other
  day of the history changes.

### Tests

- 744, two of them new: the bar's colours match the dashboard's, and the
  capture script and the app agree on `--open-menu` and the settings' names.
  The tests that read the old menu's source now read the new one.

## 1.3.6, 21 November 2026

The menu bar's menu fits the screen again. It printed every note whole on
every open, so on a 900 point screen a day with nothing wrong pushed
Currency and Show tokens off the bottom. No figure moves.

### Menu bar

- Every note is now one row away, under **Notes**. The menu itself keeps
  only a note that needs attention: a price page that no longer matches or
  cannot be read, a model with no price or a looked-up one, records left
  out, and unverified readers once they carry 1% or more of the total.
  Unverified readers under that share, and the "rates checked" lines, are
  under Notes. The terminal report and the dashboard print every note as
  before.

### For scripts

- Each note in `--summary-json` gains `attention`, true or false, after
  `level` and `text`. `--json` is unchanged.

### Tests

- 742, three of them new.

## 1.3.5, 20 November 2026

A security review and a tidier front door. The review read every path that
touches the network, files, the shell and the login item, and scanned the
whole history for secrets. It found nothing that sends usage off the Mac,
runs a command or puts markup in the dashboard; what it did find, crafted
or damaged input that could stop a report or waste memory, is fixed below.
No figure moves: every report on the demo history is what it was.

### Hardening

- A ledger line that is valid JSON but not a row (`[1]`, `7`, a row whose id
  is a list, a count that is text) ended every report, the menu bar's
  included, until the line was removed by hand. Such a line is now skipped
  like any other damaged one. A `.fetched_prices.json` that is not an object
  did the same and is now started afresh.
- OpenCode's and Kilo Code's databases are opened read-only by a proper file
  address. A `#`, `?` or `%` in the data folder's path cut the address
  short, so SQLite made an empty database beside the real one and that
  harness counted as nothing.
- A compressed Codex session is decompressed to at most 512 MiB; a larger
  one is reported as damaged. A file of a few kilobytes could ask for all
  the Mac's memory.
- A fetched page or price list is read to at most 32 MiB, six times the
  largest real reply.
- A reply giving any exchange rate more than three times away from the
  built-in estimate is refused whole. Any positive number was accepted and
  labelled live.
- Mistral's page reader drops script and style blocks in one pass. Its
  pattern slowed quadratically on a hostile page, past the daily check's
  deadline.
- The dashboard page is written for its owner alone (0600), as the ledger
  and caches are.
- The status line prints only the printable characters of the model name
  Claude Code sends, and no longer stops on input that is not an object.
- Text-direction characters are removed from names, as other control
  characters are, so a name cannot reverse the figures printed after it.
- The workflow's checkouts keep no credentials, and Dependabot proposes
  updates to the two pinned actions monthly.

### Documents

- README: opens on the dashboard as a short clip, says what it is in four
  lines, then install. Each face has an image or a clip, and a Privacy
  section says what is read, written and sent.
- Every image is retaken from an invented history made on 20 November 2026,
  and `docs/screenshots/clip.py` records the two clips from it.
- MAINTENANCE.md: the same facts and commands under a contents list, with
  procedures as numbered steps.
- CONTRIBUTING.md and two issue forms, for a figure that looks wrong and a
  price that is wrong or missing.

### Code

- The engine's own folder is one constant, `HERE`, where it was spelt out
  five times; three aliases nothing read and one unreachable branch in the
  status line are gone.

### Tests

- 739, eleven of them new, each failing on the code before its fix.

## 1.3.4, 20 November 2026

Two price gaps closed. Calls to OpenCode Zen's free GLM-5.3-Flash were
priced at nothing under a "no price table" warning, and are now priced at
Z.ai's rate. xAI's page no longer lists `grok-build-0.1`, which made
`--check-prices` and the daily check fail from 20 November 2026; the model
keeps its last published price as a retired one. No other figure moves.

### Prices

- OpenCode Zen's `glm-5.3-flash-free`, recorded under provider `opencode`,
  is priced as Z.ai's `glm-5.3-flash`: $0.15 in, $0.03 cached and $0.50 out
  per million tokens. It is the same open-weight model served free, so it is
  priced at its maker's API rate like any other: models.dev, the catalogue
  OpenCode reads, gives its base model as `zhipuai/glm-5.3-flash` on "the
  same Zen upstreams", and Zen's documentation names it "GLM-5.3-Flash
  Free", deprecated on 18 November 2026. Read on 20 November 2026. Calls
  already in the ledger are priced the same way from the next run, since
  the ledger keeps the id as recorded. Zen's other ids are not mapped yet.
- xAI's `grok-build-0.1` is recorded as retired, kept at $1.00 in, $0.20
  cached and $2.00 out, twice that from 200,000 prompt tokens, with its
  `grok-code-fast` aliases. xAI published no notice: its pricing page listed
  the model on 19 November 2026 and not on the 20th, and the model's own
  page now redirects to the models list. The date, 20 November 2026, is the
  first day the page was read without it, not a shutdown xAI announced. The
  price is as the Internet Archive's copy of xAI's page printed it on 14
  November 2026. `--check-prices` passes again.
- xAI's page was read again on 20 November 2026: its other seven models,
  web search and the priority multiple are unchanged.

## 1.3.3, 20 November 2026

No figure changes. Tokenmeter is three to four times faster on a large
history, because a transcript that has not changed is no longer read again,
and the README is rewritten around what the tool does, with its reference
sections moved into pages under `docs/`.

### Speed

- A Claude Code transcript no run has read since it last changed is read
  once and what it held is kept in a scan cache, `.scan_cache.db` beside the
  engine (`TOKENMETER_SCAN_CACHE` moves it). A transcript is opened again
  only when its size, the time it was last written or the time its inode
  last changed has moved. The cache holds calls exactly as they were read,
  before merging, pricing and the ledger, so it cannot change a figure. A
  run is only given entries its own version, on its own Python, wrote; the
  cache drops transcripts that have gone and can be deleted at any time. A
  damaged cache is replaced, and one that cannot be written to is ignored.
- The Claude Code reader tests each line for a usage block as bytes and
  decodes only the lines that have one. Two lines in three are tool output
  and were decoded to be skipped.
- The tally adds each call into its rows without a loop per figure, a
  model with one price is not dated on every call, and a host's spelling of
  a model is worked out once a run. The order of every addition is
  unchanged.
- Measured on a copy of one real history, 2,422 transcripts holding 3 GB:
  the menu bar's refresh went from 14.7 seconds to 4.4 on Python 3.9, which
  the menu bar runs, and from 12.1 to 3.0 on Python 3.15. Fourteen runs of
  the command line, the dashboard's page, the status line and the ledger's
  bytes were the same before and after, with the cache and without it.
- `python3 tests/bench.py` times each face as a fresh process on an
  invented history of that shape, and compares two sets of figures.

### Documents

- README leads with what Tokenmeter does, how to install it and what each
  of its four faces looks like, then why its numbers can be trusted and how
  it works. The detail it carried is in `docs/how-it-works.md`,
  `docs/harnesses.md` and `docs/accuracy.md`, word for word.
- A test follows every link between the documents to a file and a heading
  that exist.
- `docs/github/` holds a suggested description, topics and social preview
  image for the repository's page, with the Swift source that draws the
  image. Nothing on GitHub is changed by them.
- `docs/screenshots/shoot.py` also takes the status line's two lines as an
  image, `status-line.png`.

## 1.3.2, 19 November 2026

No figure changes. Three rates in Anthropic's table that had been taken from
its pricing page alone are now measured against the cost Claude Code records
in its own transcripts: the 5-minute cache write, Haiku 5.5 at both tiers
and Sonnet 5.5's cheaper cache reads. The documents say what was measured in
place of calling the first an assumption. The same check found calls Claude
Code bills and keeps no record of, which the README now lists.

### Prices

- The 5-minute cache write at 1.25x is measured. It was the one figure
  described as an assumption, because Claude Code gives no way to force such
  a write. In 53 sessions that made them, on Opus 5.5, Sonnet 5.5, Fable 5.2
  and Opus 4.8, 29 with no other kind of cache write, the multiplier Claude
  Code's recorded cost implies is 1.25 to thirteen decimal places.
- Haiku 5.5 is measured at both of its tiers: 61 calls under 100,000 tokens
  in 24 sessions, and 26 calls of 102,109 to 160,911 tokens in five more,
  which show its higher tier on cache reads, 5-minute writes and output.
  Each session equals Claude Code's cost to seven decimal places, in those
  five with the web calls it keeps no record of priced at base rates.
- Sonnet 5.5's cache reads at 0.05x, in force since 7 October 2026, are
  measured in 16 sessions. README's count of models measured against Claude
  Code goes from eight to nine.

### Documents

- README's limits name Claude Code's WebSearch calls and some of its
  WebFetch calls: it runs them through a second, smaller model and keeps
  them only in a session's running cost total, so they are not counted.
  They came to under 1% of the cost recorded on the history measured.
- MAINTENANCE.md says how to repeat the check from a transcript's
  `cost-state` lines, and when a session's summary cannot be used for it.

## 1.3.1, 19 November 2026

Claude Fable 5.2 and Mythos 5.2, the models OpenAI and Google have released
since 1.3.0, and readers for the pricing pages OpenAI and Moonshot rebuilt,
which had every online user warned daily about rates that had not moved. A
page a reader can no longer see now fails the check where it used to pass.
Fixes from a security audit: the ledger and caches are their owner's alone,
names are printable, a looked-up rate is checked before it is trusted, and
one badly shaped log line no longer ends every report.

### Prices

- Prices: Claude Fable 5.2 and Claude Mythos 5.2 ($8 in, $40 out, cache hits
  $0.20, which is 0.025x input, cache writes $10 and $16, fast mode $16 in
  and $80 out). Read off Anthropic's page on 19 November 2026 and pinned in
  the tests. Fable 5.2 also matched the cost Claude Code records for it in
  16 sessions, to the seven places it writes. Until now both were priced by
  the online lookup and labelled as such, or at the Opus 5 stand-in rate
  with no connection.
- Anthropic's page no longer prints Claude Haiku 3.5, retired since 19
  February 2026. Its row stays at the price the page gave on 27 October
  2026, and `--check-prices` counts it among the retired models.
- `--check-prices` reads all 21 models on Anthropic's page as matching, so
  the table is marked verified on 19 November 2026.
- Fixed: since OpenAI rebuilt its pricing page in November 2026,
  `--check-prices` and the daily check warned that gpt-5.3-codex differs
  ($3.50 in, $28 out): the reader took the specialised models' Fast table
  for their Standard one. Each table now takes its tier from the tab label
  the page prints above it, and the Specialized models table's
  "(short context)" and "(long context)" rows are read into the standard
  and long-context figures, so all 11 models the table prices from it are
  read; eight of them had been named as not found on the page. The Fast
  tables' cached and long-context columns are now compared too.
- Prices: OpenAI's gpt-6.2-astra ($8 in, $40 out, cached $0.40, fast $16 /
  $80), gpt-6.2-sol ($2, $10, $0.10, fast $4 / $20), gpt-6-cyber ($20,
  $100, $2) and gpt-6.2-astra-law ($8, $40, $0.40), each with 30-minute
  and 12-hour cache writes and the 272K long-context tier, read off the page
  on 19 November 2026 and pinned in the tests.
- gpt-6-rosalind is $10 in and $50 out from 19 November 2026, the day the
  cut was first read (it was $15 and $75); the page calls it promotional,
  "at least through December 31, 2026". Earlier calls keep the old rate.
- OpenAI's page now prints gpt-5.5-cyber as gpt-5.5-cyber-preview, at the
  same price. The row takes the new name, and a call logged under the old
  one is still priced by it.
- gpt-6-astra-law pays the long-context row OpenAI's page now prints for
  it ($20 in, $75 out and $2 cached over 272K) from 19 November 2026, the
  day it was first read. Earlier calls keep the flat rate.
- `--check-prices` reads all 40 models on OpenAI's page as matching, so the
  table is marked verified on 19 November 2026.
- `--check-prices` now fails (exit 1) when a current model in a table is not
  found on its provider's page, and the daily check warns about that model
  instead of recording the page as matched. Before, the model was listed in
  grey and the check still said `Everything matches`, so a table the reader
  could no longer see passed. A retired model missing from the page still
  passes.
- Fixed: since Moonshot rebuilt its Kimi pricing page in November 2026,
  `--check-prices` and the daily check said the page was read but no rates
  were found. The figures now sit in the page's embedded manifest rather
  than in Next.js script chunks, and the K2 rows name their model without a
  link; the reader takes them from there, so all six models are found again.
- `--check-prices` reads all 6 models on Moonshot's page as matching, with
  no rate changed, so the table is marked verified on 19 November 2026.
- Prices: Google's Gemini 4 Carbon ($2 in, $10 out, cached $0.10, Priority
  $3.60 / $18 through 30 November 2026, then $4, $20, $0.20 and $7.20 / $36
  from 1 December), Gemini 4 Neon ($3, $15, $0.15, Priority $5.40 / $27)
  and Gemini 4 Hydrogen ($1.50, $7.50, $0.075, Priority $2.70 / $13.50),
  each caching at 0.05x input with no long-context tier. Read off Google's
  page on 19 November 2026 and pinned in the tests. Until now they were
  priced by the online lookup and labelled as such.
- `--check-prices` reads all 13 current models on Google's page as
  matching, with no other rate changed, so the table is marked verified on
  19 November 2026.
### Security

- Fixed: the ledger, the backup a rebuild keeps, the exchange-rate and
  price caches and the status line's day total were written readable by
  every account on the Mac (0644), though they name projects, sessions,
  models and spend. Each is now its owner's alone (0600); a file an older
  version left readable is tightened the next time it is written, and
  `install.sh` tightens those already there.
- Fixed: a model, project or session name read from a log, an import file
  or the ledger reached the terminal with its control characters, so a
  crafted name could retitle the window or recolour the report. The same
  went for the model ids and error text from a provider's pricing page and
  for the exchange rate's date. They are now removed as each name comes in,
  so the terminal, `--json`, `--summary-json` and the dashboard show the
  same printable name; a clean name is unchanged.
- Fixed: a rate looked up online was saved for seven days whatever its
  figures, so a NaN, an infinite or a negative figure in LiteLLM's list or
  on a provider's page priced every call to that model as NaN, infinity or
  a refund. Such a rate is now refused whole and the model treated as found
  nowhere. A model a provider's page lists as free is still priced at
  nothing. A saved price cache or exchange-rate file holding NaN or
  Infinity is read as damaged.
- Fixed: one log line of the wrong shape (an array, a model that is a
  number, an object where an id goes, a count written as text) ended every
  report in a traceback, in Claude Code's reader, in the Codex, Gemini CLI,
  Kimi Code, OpenCode and DeepSeek Harness readers, and, once written to
  the ledger, in every report after it. Such a record is left out, and the
  report's notes say how many were, per harness and for the ledger.
- `/tokenmeter` now runs without asking only for the report commands it
  lists, each exactly as written. Before, it pre-approved the engine with
  any arguments, `--rebuild-ledger` and `--html` to any file included; any
  other run now asks first.
- `SECURITY.md` names every request Tokenmeter makes, the daily reread of
  each provider's pricing page and the OpenAI lookup whose address names
  the model included, as the README already did.

### Project

- The test workflow runs with read-only permissions, and its actions are
  pinned by commit.

## 1.3.0, 3 November 2026

Every price page read again, two new tables (MiniMax and Xiaomi MiMo), and a
daily check that each table still matches its live page. New readers for
Kimi Code, DeepSeek Harness and Kilo Code 7, fixes to the Codex, OpenCode
and Gemini CLI readers, and written findings for the harnesses that cannot
be priced exactly.

### Prices

- **The live pricing pages are checked once a day.** After a report or the
  menu bar's run has written its output, each provider's page is reread at
  most once a local day and compared with its table, through the same
  comparison `--check-prices` prints. The pages are read side by side and
  the whole check gives up after 8 seconds. Each table's note now adds the
  day its live page last matched ("live page matched 2 Nov 2026"), and turns
  into a warning that says to run `--check-prices` when the page differs or
  lists a model the table lacks, or when it could not be read on two days in
  a row (one failed fetch warns of nothing). The outcome is kept in the
  price cache under a new key, and an older cache without it still loads.
  `VERIFIED_ON`, the day a person read the page, is never changed by it.
  `--offline`, `TOKENMETER_OFFLINE=1` and the status line make no request.
- **Host and harness spellings now price at the maker's rate.** A new
  `pricing/names.py` maps a host's or harness's spelling of a model to its
  maker's table and id, for exact matches of the same model only: Kimi
  Code's ids, and 24 open-weight models on OpenRouter (Moonshot, Z.ai,
  DeepSeek, Mistral, MiniMax and Xiaomi MiMo models). It is applied to fresh
  records and ledger rows alike, so a call prices the same either way, and
  the ledger keeps the recorded spelling. No call a table priced before
  moves. OpenRouter calls the online lookup priced at the host's rate now
  price at the maker's rate and group under the maker in `--by provider`:
  `moonshotai/kimi-k3` as Moonshot's `kimi-k3`, and `z-ai/glm-4.7-flash` as
  Z.ai's `glm-4.7-flash`, which Z.ai lists as free, so those calls now cost
  $0. Frontier models bought per token through OpenRouter keep the host's
  price through the lookup.
- **Web search can change price on a date.** A table may give dated web
  search rates, from an instant in UTC, and each call's searches are priced
  at the rate in force at its own time. DeepSeek's searches are $0.75 per
  1,000 from 16:00 UTC on 31 October 2026 (00:00 Beijing time on 1
  November), and free before it, as its page says.
- **Two new tables, MiniMax and Xiaomi MiMo,** read off each maker's own
  page on 2 November 2026 and pinned by tests; until now their calls were
  priced by the lookup. MiniMax: MiniMax-M3.1-Flash, and MiniMax-M3 with its
  Priority tier as the fast price and a long-context tier above 512,000
  input tokens. Xiaomi MiMo: mimo-v2.6-pro, mimo-v2.6-flash and
  mimo-v2.6-pro-ultraspeed, from the dollar section only. The older MiniMax
  M2 and MiMo v2 and v2.5 models have no row, as no current page prices
  them and no archive price was taken.
- **Anthropic**, checked 27 October 2026: 7 retired models added at the last
  price Anthropic's own page published for them, read from Internet Archive
  copies of it (Claude 2.0, 2.1, 3 Haiku, 3 Opus, 3 Sonnet, 3.5 Sonnet and
  3.7 Sonnet), and Haiku 3.5, Opus 4, Opus 4.1 and Sonnet 4 marked retired.
  No current rate moved.
- **OpenAI**, checked 27 October 2026: 7 current models added (chat-latest,
  gpt-5-search-api, gpt-5.5-cyber, gpt-5.6-cyber, gpt-6.1-terra,
  gpt-rosalind-discovery and gpt-rosalind-research), 25 retired models
  added, and 12 marked retired. gpt-6-rosalind and gpt-6-astra-law were
  added on 2 November 2026, read off the same page that day.
  The 12-hour cache write is a dated row from 20 October 2026. The GPT-5.6
  price cuts of 30 July and 21 August 2026 are dated rows, so a call before
  them now costs the launch price. The four Codex models' fast calls cost
  their fast rate: a million tokens in and out on gpt-5-codex, $11.25 before,
  $22.50 now.
- **Google**, checked 2 November 2026: the page moved to
  aistudio.google.com and is read from its markdown form, so
  `--check-prices` reads it again. 16 retired models added from archive
  copies of Google's page, and Priority rates added as the fast price.
- **DeepSeek**, checked 2 November 2026: web search as above. No token rate
  moved.
- **Mistral**, checked 2 November 2026: Mistral Large 4 added ($0.70 in,
  $0.07 cached, $2.10 out, also as mistral-large-4-0) and made the fallback,
  with its earlier prices from Internet Archive copies of the pricing page
  as dated rows: the launch sale ($0.68, $0.07, $2.09) to 20 October 2026,
  then $1.36, $0.14, $4.18 to 31 October 2026, $0.70 from 1 November 2026.
  Each change's day is approximate to the window between two captures.
  Mistral Large 3 (mistral-large-2512) and Mistral Medium 3.5
  (mistral-medium-3-5) left the page when Mistral deprecated them on 31
  October 2026, and are kept as retired at their last published price.
  Other makers' models that Mistral hosts (Z.ai GLM 5.3 Flash, DeepSeek
  V4.1 Flash) are not added.
- **Moonshot**, checked 27 October 2026: kimi-k3.1-pro and
  kimi-k3.1-pro-highspeed added.
- **Z.ai**, checked 27 October 2026: glm-5.3-flashx-legal added, and web
  search priced at $0.01 a search, where it was priced at nothing.

### New readers

- Kimi Code is read, from `~/.kimi-code/sessions` (or `$KIMI_CODE_HOME`):
  one `usage.record` per API call, with the model taken from the request it
  answers. Calls whose model, cached input or thinking tokens Kimi Code did
  not record are left out and counted in a note. Unverified, built from
  MoonshotAI/kimi-code at a2afdbc (30 October 2026). The older Python
  kimi-cli is not read: it records no model.
- DeepSeek Harness is read, from `~/.dsh/sessions` (or `$DSH_HOME`),
  compressed sessions included: one `assistant/message` per call, failed
  calls that reported usage, and compactions that were one call. Calls with
  no recorded usage, calls that wrote to a cache on a route other than
  DeepSeek's (the write's lifetime is not recorded) and compactions by
  another summariser are left out and counted in a note.
  Unverified, built from deepseek-ai/deepseek-harness at ce7073d (30
  October 2026).
- Kilo Code 7 is read (the VS Code extension, the JetBrains plugin and the
  CLI, which share one database), from `~/.local/share/kilo/kilo*.db` and
  `opencode-*.db` (or under `$XDG_DATA_HOME`, or `$KILO_DB`): one
  step-finish row per API call, with the model from its message, or from the
  row itself when a custom auto router sent the call on. A fork's or an
  imported session's copied calls count once with their originals. Calls
  from before 7.4.16 whose record does not say whether output includes
  reasoning are left out and counted in a note. Unverified, built from
  Kilo-Org/kilocode at e4833e5 (2 November 2026, 7.8.25).

### Reader fixes

- Codex: an incomplete response (new since the reader was built) adds its
  usage to the running total while the next `token_count` repeats the
  previous response. The previous response was counted twice and the
  incomplete one never; each is now counted once, and a move of the total
  that names no response is left out and counted in a note. Read again at
  openai/codex a098129 (1 November 2026).
- OpenCode: sessions moved to `session_v2`, so new calls had no folder; an
  upgrade copies each v1 turn into the v2 tables and keeps the original, so
  upgraded turns counted twice; a fork's copy of its parent's calls counted
  again; and calls through the new `claude-agent` provider, already in Claude
  Code's own log, counted twice. All four are fixed. Read again at
  anomalyco/opencode 8bca532 (1 November 2026).
- Gemini CLI read again at google-gemini/gemini-cli 6814e00 (30 October
  2026): nothing the reader uses has moved.
- Gemini CLI: sessions of a run with `GEMINI_CLI_HOME` set were missed, as
  the reader looked only under the home folder. Gemini CLI puts `.gemini`
  (and the macOS sandbox's `.cache/.gemini`) inside the folder that variable
  names, used as given, so the reader now looks there instead. Read at
  google-gemini/gemini-cli 6814e00. The other readers' folders were checked
  against their harnesses' variables on 2 November 2026 and were right.
- DeepSeek Harness, OpenCode and Kilo Code price a plan route that serves
  one maker's models by that maker's table: ChatGPT sign-in
  (`openai-codex`), the Kimi Code plan, MiniMax's and Z.ai's international
  plans and Xiaomi's MiMo routes outside China. These calls were priced at
  nothing offline. Routes that serve several makers, such as GitHub Copilot,
  and the makers' China platforms are unchanged; the Copilot and Kimi Code
  plan model ids are listed in `adapters/README.md` for the name
  translation. Read at deepseek-ai/deepseek-harness ce7073d, pi-ai 1.3.0,
  anomalyco/opencode d9184f2 and sst/models.dev 4201251 (2 November 2026).
- OpenCode no longer prices Zhipu's China platform (`zhipuai`, billed from a
  yuan list) by Z.ai's international table; it passes through like the other
  China routes.
- DeepSeek Harness reports how many subagent runs went to another agent's
  process. Claude Code subagents run with session saving off and Codex
  subagents in a throwaway thread, so their calls reach no log and are
  missing; the report now says so.
- Claude Code, Kimi Code, Codex and OpenCode: a folder variable the harness
  reads against the folder it is working in (an empty or relative
  `CLAUDE_CONFIG_DIR` or `KIMI_CODE_HOME`, a relative `CODEX_HOME` or
  OpenCode `XDG_DATA_HOME`, or one still starting with `~`) was read as
  unset, against Tokenmeter's own folder, or with the `~` expanded, with no
  word. The default folder is now read and the report names the variable and
  its value. An absolute value is followed as before, and `OPENCODE_DB`,
  which OpenCode resolves against its own data folder, is followed as
  OpenCode reads it. Read in @anthropic-ai/claude-code 2.1.316 (31 October
  2026), MoonshotAI/kimi-code fc3b521, openai/codex c725e47 and
  anomalyco/opencode d9184f2 (2 November 2026).
- Codex: `CODEX_HOME` was split at commas and colons, so a home whose path
  held either was missed; Codex reads it as one path, and so does the reader
  now.
- Codex: a remote compaction is a billed request whose tokens Codex records
  without the model that ran it and never adds to its running total, so it
  was left out without a word. It is now counted at the turn's model, read
  as for every Codex call, unless the settings changed since the turn began,
  when the model cannot be known and the report says how many were left out.
  Read at openai/codex c725e47 (2 November 2026).
- Kimi Code read again at MoonshotAI/kimi-code fc3b521 (2 November 2026): no
  usage is written to a session-level `wire.jsonl` or to nested agent
  folders, and a loop call cannot run without a turn, so the reader is
  unchanged there; its docstring now gives the source lines.

### Harnesses without a reader

- Aider, Cline, Crush, Goose, Hermes Agent and Qwen Code get no reader: none
  writes per-call counts that can be priced exactly. Each has a finding in
  `adapters/README.md` saying what it records and what a reader would need.
  T3 Code needs none: its turns are in the logs of the harnesses it drives.
- Roo Code gets no reader: its per-call records (`api_req_started` in
  `ui_messages.json`) name neither the model nor the provider, leave
  Gemini's thinking tokens out of output, and keep no counts for
  context-condensing calls; and its Claude Code provider ran the local
  `claude` from 3.21.4 to 3.36.10, calls a reader could not tell apart from
  Anthropic API calls. Read at RooCodeInc/Roo-Code b867ec9 (15 May 2026,
  the day the extension was shut down). The finding is in
  `adapters/README.md`.
- Continue gets no reader: its IDE extensions log only Continue's own
  tokenizer estimates (`~/.continue/dev_data`), and its CLI's session files
  keep the provider's usage per message but with no time or provider, and
  lose compacted, subagent and title calls. Read at continuedev/continue
  5522c6f (21 July 2026). The finding is in `adapters/README.md`.
- The Cline VS Code extension gets no reader: its per-call records
  (`api_req_started` in `ui_messages.json`) name the model and provider set
  when the record was made, not necessarily the one that answered, as a
  retry after a model switch shows; `tokensIn` means different things per
  provider and Gemini's thinking tokens are left out of output. Its
  SDK-based bundle writes the Cline CLI's session files instead. Read at
  cline/cline d19f176 and its `legacy-extension` branch at 7761370 (2
  November 2026).
- Kilo Code 5 and earlier (Kilo-Org/kilocode-legacy ae046ac) and Zoo Code
  (Zoo-Code-Org/Zoo-Code a4f774b, 2 November 2026) get no reader: like Roo
  Code, whose task format both keep, they save no model or provider with any
  API call. Each has a short finding in `adapters/README.md` saying what
  differs from Roo Code.
- Cursor CLI, GitHub Copilot CLI, Amp, Grok Build and Antigravity get no
  reader yet: each has a finding in `adapters/README.md` saying where its
  logs live, what each call records, whether exact per-call counts exist
  locally, and what a precise reader would need. Facts that rest on the
  CodeBurn parser alone are marked as such.
- The README's Limitations name the side calls no reader can count: T3
  Code's titles, branch names, commit messages, pull request text and
  review guides (pingdotgg/t3code 9bcf753), Gemini CLI's compression, model
  routing, loop checks, next speaker check and edit repair
  (google-gemini/gemini-cli 6814e00), and OpenCode's title and compaction
  calls (anomalyco/opencode cce323b), each checked against that source on 2
  November 2026.

### Project

- `AGENTS.md` gives agents working on the code its commands, layout,
  conventions and gotchas, imported by a one-line `CLAUDE.md`; the project's
  settings run the test suite before a turn can end.
- The tests seal `CLAUDE_CONFIG_DIR` off from the machine, as they already
  did every other reader's folder variable. No figure changes.

## 1.2.1, 16 October 2026

The menu bar app's log moves out of `/tmp`, the online lookup fetches a
model page only for an id shaped like a model id, Gemini 4 Argon is priced
from the table, and `--project .`, the Codex reader and the exchange rates
are tidied, after a review of 16 October 2026.

### Prices

- Gemini 4 Argon, Google's flagship reasoning model (GA 13 October 2026), is
  in the table, read off the pricing page on 16 October 2026: $2 in and $10
  out per million through 30 November 2026, $4 and $20 from 1 December, with
  cached input at $0.10 then $0.20 (0.05x input, where every other Gemini
  model is 0.1x) and no long-context tier. Until now its calls were priced
  by the online lookup and labelled as looked up. Google's table is marked
  verified on 16 October 2026.
- `--check-prices` flags any text model on Google's page that the table
  lacks, whatever its name. It named only ids shaped like pro, flash or
  flash-lite, so Gemini 4 Argon sat on the page unflagged for three days.

### Project

- A `SECURITY.md` says how to report a vulnerability, and what counts as
  one.
- The engine is tested on Python 3.15 as well as 3.9, 3.13 and 3.14.

### Fixes

- Under `--project`, a compressed Codex session is decompressed once. Its
  first line, read for the project check, now comes from a stream stopped
  after a few lines, where the whole file was decompressed for it and
  again for its calls.
- `--project .` means the current folder and the folders under it, such as
  a worktree or a scratch folder of this project, decided by the working
  folder each transcript records. It found every project whose folder slug
  contained this folder's, so from `app` it also counted `app-v2`. A call
  only the ledger holds has no working folder and goes by its slug, where a
  slash and a hyphen read alike. A name or a path still finds every project
  whose path contains it.
- `--html` with a path that cannot be written, such as a folder, stops with
  one line naming it, not a traceback.
- An exchange rate that is not a positive number, in the service's reply or
  in the saved file, is left out and its currency takes the built-in
  estimate. It reached the money formatting and ended the run.
- The online lookup fetches an OpenAI model's own page only for an id made of
  letters, digits, dots, hyphens and underscores. An id from a log or an
  import file went straight into the page's address.
- The menu bar app's error log is `~/Library/Logs/Tokenmeter/tokenmeter.err`,
  not `/tmp/tokenmeter.err`. `/tmp` is shared by every account on the Mac,
  and launchd opened whatever file or symlink was already there as you. The
  login item's installer makes the folder, and `--uninstall` says the log
  stays.

## 1.2.0, 16 October 2026

Total tokens on every face, by one definition, beside the money, and the
tokens the ledger has kept that the transcripts on disk no longer hold. Prices
read again on 15 October 2026, and fixes across the engine, the status line,
the dashboard and the menu bar.

### Prices

- `--check-prices` no longer names a retired model as missing from its page. A
  table can list models the provider has retired in `RETIRED`, with the date
  from the provider's own notice; they keep their last published price, so
  older usage is still priced, and the price list marks them. Four so far:
  `gemini-2.5-computer-use-preview-10-2025` (shut down 28 July 2026),
  `zai-glm-5-2` on Mistral (retires 31 October 2026, replaced by GLM 5.3 at
  the same price), and `gemini-3.5-flash` and `gemini-3.7-flash` (below).
  Google's and Mistral's tables were re-read in full and marked verified on 6
  October 2026.
- Claude Sonnet 5.5 cache reads cost $0.10 per million from 7 October 2026,
  0.05x input instead of 0.1x, per Anthropic's release notes of that day and
  the pricing page, read on 15 October 2026. Cache writes and every other
  price are unchanged. A call made before 7 October keeps the $0.20 it cost
  then; until now every Sonnet 5.5 cache read was priced at $0.20.
- Claude Haiku 5.5, launched on 7 October 2026 per Anthropic's release notes,
  is in the table, read off the pricing page on 15 October 2026. It is priced
  by prompt length: up to 100,000 tokens, $0.10 in, $0.50 out, $0.01 a cache
  hit, $0.125 and $0.20 for 5-minute and 1-hour cache writes; over 100,000
  tokens (cache reads and writes count towards it), five times each. Until
  now it was priced by the online lookup, and the status line, which never
  looks anything up, priced it at the Opus 5 stand-in rate until a report
  had saved a lookup.
- `--check-prices` reads a model the page lists as two prompt-length rows as
  one model, and checks every column of both tiers and the threshold.
  Anthropic's table is marked verified on 15 October 2026, all 20 models
  matching.
- `gemini-3.5-flash` and `gemini-3.7-flash` are retired as of 8 October 2026,
  when the Gemini API changelog deprecated them and began routing their
  requests to `gemini-3.6-flash` and `gemini-3.8-flash`; the pricing page no
  longer lists them. Both keep their last published price for older usage.
  Neither the changelog nor the deprecations page says what a routed call is
  billed at, which matters for 3.5 Flash, priced above 3.6 Flash. Google's
  table is marked verified on 15 October 2026.
- The built-in exchange rates, used only when no rate can be fetched and none
  is saved, are refreshed from open.er-api.com as read on 15 October 2026.
  Four of them had drifted 3 to 4% low.

### Fixes

- `--rebuild-ledger` refuses `--project`, `--session`, `--adapter`, a window
  (`--since`, `--until`, `--period`) and `--no-ledger`, and touches nothing
  when it does. A rebuild from a filtered run replaced the whole ledger with
  the part of it that run could see.
- `--rebuild-ledger` never overwrites a backup. The old ledger goes to `.old`,
  or, when that exists, to `.old` stamped with the date and time; a second
  rebuild used to overwrite the first one's `.old`. Its message counts in
  correct plurals, prints paths with `~`, and says how many of the calls it
  could not keep were imported, which passing the same `--import` files keeps.
- `--summary-json` honours `--no-ledger`, so a trial import with it is no
  longer written to the ledger for good. It always covers today, the last 7
  and 30 days and all time, so it refuses `--since`, `--until`, `--period`,
  `--project` and `--session` instead of ignoring them; `--adapter` and
  `--import` still narrow or add to what it reads. A mistyped
  `TOKENMETER_CURRENCY` no longer stops it, so it cannot blank the menu bar.
- A report filtered with `--project`, `--session` or `--adapter` no longer
  says the ledger's other calls are "no longer in any transcript": that run
  never read the other logs, so it cannot know. It still says how many calls
  the ledger holds. Unfiltered and windowed reports, which read every log,
  count them as before.
- A usage block whose cache writes are given both as a total and split by
  lifetime, with the two disagreeing, is priced, written to the ledger and
  sized by one rule. Three rules applied: such a call was written to the
  ledger again on every run, and a zero split beside a total was stored as no
  writes at all, so once its transcript was gone it was priced without them.
  No such block has been seen in Claude Code's logs, so no total moves.
- A call written to several transcripts, as a resumed or forked session
  copies its earlier calls, is filed under its earliest copy's time, session
  and project, and copies made at the same moment, which a resume's always
  are, go to the copy in the transcript that ends first: a resume copies the
  calls of the session it resumes, so that one ends sooner. A tie left after
  that goes to the copy whose project and session sort first. It went to the
  first copy read, and the order files are listed in differs from one machine
  to the next, so now and then a resumed session took calls it only copied.
  No total moves.
- Calls made by workflow agents, whose transcripts lie in
  `<session>/subagents/workflows/<id>/`, are filed under the session that
  started them and its project, as subagents' calls are. They were filed under
  a project named after the workflow and a session named after the agent's own
  file, so `--session` and `--project` missed them. Calls the ledger already
  holds keep the project and session they were written with once their
  transcripts are swept, because the ledger is only ever added to.
- `--session` given a file reads it with the adapter its format belongs to
  and keeps the session ids its calls carry. It filtered on the file's name,
  which is not how Codex, Gemini CLI or a Claude Code agent's transcript names
  its session, so each of them found nothing; and a Gemini CLI file was read
  as Claude Code's. A Claude Code transcript now brings its agents' with it,
  an agent's transcript brings its whole session, so the figures are the same
  with or without the ledger, and the report is labelled with the session's
  id, after the window when there is one. `--session` with a Gemini CLI
  session's whole id finds its file, which is named after the id's first
  eight characters.
- `--project` finds a project by its folder's own name, its full path, or
  `.` for the current folder. Claude Code names a project's folder after its
  path with every character that is not a letter or digit turned into `-`,
  and the filter was matched against that alone, so a name with a space or
  punctuation, such as `My App`, or a full path found nothing. Every harness's
  projects are now matched both ways, ignoring case, and the report's label
  names the project without the home folder. A project in the home folder
  itself is named `~` there and in every table, rather than its full path or
  slug, username included.
- A `--project`, `--session` or `--adapter` that matches no call stops with
  "no calls match" and the filters as given, and for `--project` lists up to
  five projects that do have calls, latest first. Any warning the logs it read
  gave follows, such as an import's skipped lines or a compressed Codex
  session that could not be read, since that may be why. It said "nothing to
  price. Looked for:" and listed folders full of logs, or, where a reader
  cannot narrow its files by project, printed an empty report; `--session` had
  a message of its own. A window that leaves a matching filter with no calls
  still prints its empty report, and a machine with no logs and an empty
  ledger still says where it looked.
- `--since` and `--until` take a date as local midnight, as `--period` and
  the day buckets always have; it was midnight UTC. A time with no offset is
  local time, and an offset or a `Z` is kept: the whole value was lowercased,
  so `2026-10-01T10:00Z` was refused and an offset was read as UTC. A value
  too large to count back, such as `99999999d`, exits with a message naming
  the flag instead of a traceback, and a report with `--until` alone is
  labelled "until ..." rather than "all time".
- `--current-rates` prices every call at the rates in force today. It took
  each model's newest price even when that starts later: Gemini 3.6, 3.7 and
  3.8 Flash have a list price Google has set from 1 January 2027, twice their
  launch price, so their calls were charged double. A call with no timestamp
  is priced at today's rates the same way.
- `--offline` and `TOKENMETER_OFFLINE=1` now make no network requests at all.
  They used to stop only the price lookup, and exchange rates were still
  fetched. Offline, the last saved rate is used at any age and marked
  "cached" with its date; with none saved, the built-in estimate is used and
  labelled as one.
- A run asks for exchange rates once. The menu bar asked three times per
  refresh, and on a dead network each attempt sat through its timeout. A
  failed fetch is now recorded and not retried for an hour; the last saved
  rate, marked stale, or the estimate stands in meanwhile.
- The exchange-rate note says what it is once: it read
  "(OFFLINE ESTIMATE, offline estimate, no cached rate)".
- The online price lookup downloads each page at most once a run, so an
  unreachable source costs one timeout instead of one per model.
- A lookup that could not reach its price lists is no longer remembered for a
  day as found nowhere. It is tried again after ten minutes, and the report
  says the price lists could not be reached instead of that no price is
  published.
- A looked-up rate whose weekly recheck fails is kept and rechecked the next
  day. The recheck used to be downloaded again on every run.
- A model priced from its provider's page keeps the page's dated prices
  (Google's launch prices and the ones that follow them), its provider's
  long-context threshold (above 200,000 tokens for Google and 199,999 for
  xAI, where every looked-up model used OpenAI's 272,000) and a 1-hour cache
  write that differs from the table's default.
- The status line never makes a network request. Showing another currency,
  it fetched exchange rates once the saved rate was 12 hours old, and on
  every prompt while the network was down, each time holding the prompt up
  for as long as 8 seconds. It now uses the rate a report, the dashboard or
  the menu bar last saved.
- A mistyped `TOKENMETER_CURRENCY`, such as `GPB`, no longer stops the status
  line: it shows dollars instead of printing nothing. The command line still
  refuses an unknown code, and now says when it came from
  `TOKENMETER_CURRENCY` rather than from `--currency`.
- The status line's session cost includes the session's subagents and
  workflow agents. It priced the session's own transcript alone, which left
  out every call its agents made for it. The context figure is still the main
  conversation's.
- The status line's "today" starts at local midnight at that day's own UTC
  offset. It used the offset in force when it ran, so on the days the clocks
  change it started an hour late or early: in London it would have left out
  the first hour of 25 October 2026. Its saved total now carries its date, so
  for the first 90 seconds after midnight it no longer shows yesterday's total
  as today's.
- The status line takes the context window's size and how full it is from
  Claude Code, which sends both. It guessed them from the model's name (Haiku
  200k, anything else 1M), so a 200k model other than Haiku showed a fifth of
  its real percentage, and a Haiku with a 1M window read full at 200k. Claude
  Code builds that send neither still get the guess. A window other than 200k
  or 1M is shown at its size, for example 400.0k.
- A compressed Codex session (`.jsonl.zst`) that is cut short or corrupt, as
  one is while Codex is still compressing it, is skipped and reported as
  possibly damaged. On Python 3.14 it ended every run in a traceback, and on
  older versions the report said to install zstd when zstd was installed.
- The menu bar reads compressed Codex sessions when zstd came from Homebrew.
  It runs under launchd, whose PATH has no Homebrew folder, so it never found
  the command: it left out every Codex session older than a week until a
  terminal run had recorded it, and said to install zstd. The command is now
  also looked for in `/opt/homebrew/bin` and `/usr/local/bin`.
- Reading a compressed Codex session's calls decompresses it once, not
  twice; `--project` still decompresses it first, to match it by its opening
  lines. Its text is now split into lines as a plain session's is: a raw
  U+2028 character inside a line split it in two, and when that line named
  the model its calls were priced as gpt-5.
- The note on Codex calls priced as gpt-5 counts each call once. A session
  from before Codex 0.36 in both `sessions` and `archived_sessions` was
  counted twice in the note, though once in the figures.
- A token count of `Infinity` or `NaN` in a Codex, Gemini CLI or OpenCode
  log, both of which JSON readers accept, reads as none, where it could end
  the run in a traceback. The three readers now share one rule for a count.
- An import line with a count of `1e999`, `Infinity`, `NaN` or a number too
  large to price, or with a byte that is not UTF-8, is skipped and explained
  like any other bad line. One such line ended the whole run in a traceback,
  from a file or from standard input.
- An import file that starts with a byte order mark, which some Windows
  editors write, keeps its first line. It was skipped as not valid JSON.
- Import timestamps in the basic form (`20260920T100211Z`), with a comma
  before the fraction of a second, or with an offset written `+0100` or `+01`
  are read on every Python version. Python 3.9, which the menu bar runs,
  skipped them as unreadable while a newer Python in the terminal counted
  them, so the two disagreed.
- A negative amount puts its minus before the currency symbol, `-$0.10`, in
  the terminal, the dashboard and the menu bar alike. It printed `$-0.10`.
- The menu bar and the dashboard write `1,234.50` on a Mac set to any
  language, as the terminal does. They followed the system's locale, so on a
  Mac set to German the same figure read `1.234,50` there and `1,234.50` in
  the terminal, and the menu bar's own sub-penny amounts kept the full stop.
- One call is "1 API call" in the terminal's header and "1 call" in its
  `--by` tables, the dashboard's chart tooltip and the menu bar's tooltips,
  instead of "1 API calls" and "1 calls". The dollar figure printed beside
  another currency follows the rule every other amount does, so a sub-penny
  total reads `£0.0056 ($0.0075)` rather than `£0.0056 ($0.01)`.
- When caching cost more than it saved, as it does when cache writes are
  never read back, every face says so: the terminal and the menu bar read
  "caching cost $0.10, 99.7% dearer" and the dashboard's card is titled
  "Caching cost". They read "saved $-0.10, -99.7% cheaper, 0.5x" and
  "Caching made it 0.5x less expensive". With no cache reads at all, the
  terminal and the dashboard no longer quote a cache rate of $0.0000 per
  million.
- The dashboard writes a provider's name as text wherever it appears: in an
  attribute, in its data block and in the chart's tooltip. Provider names come
  from import files and from OpenCode's and Codex's logs, and one holding
  markup, such as `</script>` or a double quote, broke the page and ran as
  part of it when the page was opened.
- The dashboard's fourth window tile and the caption of "When the work
  happens" are named for the run's own window, such as "September 2026" for
  `--period lastmonth`. They always said "All time", though the tile showed
  that window's total and the section covered only that window.
- The dashboard's "Last seen" cell for a session with no time reads "?", as
  the terminal's sessions list does, instead of a dash.
- The Tokens view of the dashboard's Spend over time chart writes its
  running total as every other token count is written (`950.0k`,
  `1.62B`). Under half a million it read `0M tokens`, and above that it
  dropped the decimals the day's own count beside it has.
- `--html` opens the page with `open` on macOS and with `xdg-open`
  elsewhere, and where neither can be run it writes the page and says
  where, with no error. It ran `open` everywhere, so on Linux the run
  ended in a traceback after writing the page. With no `~/Downloads`
  folder, its default path is `Tokenmeter.html` in the current folder.
- The dashboard prints. Every section below the first screen waited at
  opacity 0 to be scrolled into view, so a print or a PDF of it was blank
  pages; a page printed straight after opening also caught the headline
  part way through counting up to its total. On paper every section,
  table row, bar and chart line is drawn as it ends, the headline shows its
  total, the currency and harness menus and the chart's toggles are left
  out, cards and table rows are not split across pages, and the page stays
  dark to its edges with no header or footer carrying the file's path.
- The menu bar's "Daily spend, last 30 days" sparkline covers the last 30
  calendar days, a day with no calls at zero. It drew the last 30 days that
  had any calls, so after a break it reached further back and drew the days
  either side of the gap as neighbours. `--summary-json`'s `days` now always
  holds those 30 days, oldest first.
- When the menu bar cannot read usage, its title is a hyphen instead of an en
  dash, and the reason is still in its tooltip and menu.
- The README describes `TOKENMETER_CLAUDE_PROJECTS` as it works: the Claude
  Code folders to read instead of the default, so `~/.claude/projects` must
  be one of them to count this Mac as well as a copied folder. It called them
  "extra" folders, and following it left this Mac's own transcripts out.
- "Nothing to price", `--list-adapters` and `--help` link to the import
  format on GitHub. They named `docs/import-format.md`, which the installer
  does not copy, so the installed engine pointed at a file it did not have.

### New

- The terminal report gives total tokens under the cost, in the same shape
  ("1.62B tokens   8,120 API calls"). Total tokens have one definition,
  stated in the README and used wherever a total is given: uncached input,
  cache writes, cache reads and output. Thinking is already inside output,
  so it is not added again, and web searches are not tokens. The report
  listed each kind of token but never their sum, so the only total anyone
  saw was one counted another way.
- Under the total, the report gives the fresh tokens: the total less cache
  reads ("of which fresh (excluding cache reads): 61.30M"). Cache reads are
  the context read again on every turn and most of any total, so the total
  alone read as that much new text.
- Beside the covered line's "ledger holds", the report splits the total by
  where its calls are now: "kept by the ledger 1.62B · on disk now 1.31B ·
  310.40M from 12 sessions whose transcripts are gone". Deleting a session
  deletes its transcript, so a total read from the transcripts goes down;
  the ledger's does not, and the report now says so in tokens as well as in
  calls. Windows and filters apply to all three figures as to the money.
  With `--no-ledger` the total says it covers the transcripts on disk only.
- `--summary-json` gives tokens: a `tokens` object (`input`, `cache_write`,
  `cache_read`, `output`, `thinking`, `total` and `fresh`) in `today`,
  `week`, `month` and `all`, and `tokens_on_disk` and `tokens_ledger_only`
  in `all`. `--json` adds `total` and `fresh` to each of its tokens objects,
  gives each listed session its tokens, and sends `tokens_on_disk` and
  `tokens_ledger_only`. Every key already there keeps its value.
- `--by`, in every grouping, and `--sessions` give each row its total tokens
  in a column of its own, beside its cost and calls.
- The dashboard gives total tokens in a tile beside the API calls, with the
  fresh tokens under it. When the ledger holds calls no transcript has any
  more, a note under the tiles gives the report's kept and on-disk split
  and the reason: deleted sessions take their transcripts with them, and
  Tokenmeter keeps the record. The tiles sit closer together so all five
  keep one line in a full-width card. The Tokens view of the Spend over
  time chart was checked and already counted each day by the same
  definition, the days only the ledger still has included.
- The status line can give today's total tokens beside today's cost,
  `$4.56 · 1.20M today`, when `TOKENMETER_STATUS_TOKENS` is set to
  `1`. It is off by default, and without it the line is byte for byte what
  it was. The tokens are the engine's total, counted in the same pass as
  today's cost and kept in the same 90-second cache.
- The menu bar can give each window's total tokens beside its cost, from one
  Show tokens switch in its menu: in the menu bar for the window shown,
  `$4.56 · 1.20M`, whichever window it is set to, and in the same shape
  on all four window rows of the menu, the columns lined up. Flipping the
  switch changes the menu bar and every row at once and leaves the menu
  open. From the keyboard, Command-T toggles it while the menu is open. It is off until
  switched on and is remembered as its currency is; off, the menu bar and
  the rows are exactly what they were. It reads each window's `tokens`
  object from `--summary-json`.
- The README answers "Why doesn't this match the Claude app?" in three
  points: the app's figure falls when sessions are deleted while the
  ledger keeps them, it appears to count partial copies of streamed
  replies that Tokenmeter counts once, and so for the same work
  Tokenmeter's total was the lower and does not go down. Each is put as
  what was observed, not as how the app works.
- `--help` groups its options under headings (what to read, the window, the
  report, the output, prices and the ledger) and ends with examples from the
  README. It says what `--by` groups by, that `--until` stops just before the
  moment it names, where `--html` writes by default and everything
  `--summary-json` carries, and it writes the ledger's default path with `~`
  rather than with the username in it.
- The command line prints plain text when its output is not a terminal, so a
  pipe, a file and Claude Code's `/tokenmeter` no longer get colour codes
  among the figures. `NO_COLOR` turns colour off anywhere, and `FORCE_COLOR`
  or `CLICOLOR_FORCE` keeps it in a pipe; `NO_COLOR` wins over both. The
  status line keeps its colours, which Claude Code shows.
- `--json` carries what the terminal says around the totals: the version,
  the window as ISO 8601 (`since` and `until`, null for an open end), the
  covered line, the notes, any model with no price and the cost without
  cache reads. With `--by` it adds the groups, and with `--sessions` the 20
  dearest sessions, in the terminal's order. It printed the same seven keys
  whatever was asked; those keep their values.
- `--by week` and `--by month` group a report by ISO week (`2026-W41`,
  Monday to Sunday, as `--period week` counts one) and by calendar month
  (`2026-10`), oldest first like `--by day`, in the terminal and in
  `--json`. Each is the sum of its local days, so they add up to the same
  total.
- `--no-open` writes the dashboard with `--html` and opens nothing, for a
  page made by a script or on a machine with no desktop.
- On a first run, with no logs and no calls, the menu bar says where
  Tokenmeter looked and to run `tokenmeter --list-adapters`, instead of a
  bare $0.00. `--summary-json` sends it as the first of its notes.
- The `/tokenmeter` command takes "this project" as `--project .` and "tokens"
  as the report, and shows its token lines as the script prints them.

### Project

- `--summary-json` sends `saved_pct` and `multiple`, the figures behind the
  menu bar's "N% cheaper, Nx" line, which the menu bar used to divide out for
  itself. Every other key keeps its value. The terminal, the dashboard and
  the summary now take their rolling windows and caching figures from one
  place in the engine each.
- The tests are split by area, one module each for money, pricing, the pinned
  published rates, the ledger, the adapters, the network lookups, reports, the
  dashboard and the status line, with what they share in `tests/helpers.py`.
  `python3 tests/test_tokenmeter.py` still runs them all, and one area runs on
  its own.
- The dashboard's stylesheet and script are files of their own,
  `dashboard/dashboard.css` and `dashboard/dashboard.js`, instead of about
  550 lines of strings inside the engine. They are read when a page is
  written, so the page is still one file that fetches nothing, and the
  status line never reads them. `install.sh` copies the folder; an install
  missing either file says so and to reinstall, rather than writing a page
  that does not work.
- CI uses `actions/checkout@v7` and `actions/setup-python@v7`, which run on
  Node 24; GitHub removed Node 20 from its runners on 23 September 2026. The
  engine is tested on Python 3.9, 3.13 and 3.14, the first with
  `compression.zstd`, which the Codex reader tries first. That job runs on
  `ubuntu-24.04` rather than `ubuntu-latest`, because Python 3.9 is not built
  for Ubuntu 26.04.
- CI also checks that every Python file compiles with warnings as errors,
  that the Homebrew formula and both property lists parse, and that the
  dashboard's script parses.
- `install.sh` warns when `/usr/bin/python3` is older than 3.9. The menu bar
  app runs that Python whatever your PATH says, while the installer checked
  only the `python3` on your PATH, so a Mac with older command line tools
  installed cleanly and then had a menu bar that could not run the engine.
  It is a warning, not a failure, and it says to update the command line
  tools.
- README's Settings table has a row for every variable the engine reads, and
  a test keeps it so: `TOKENMETER_PRICE_CACHE` (where looked-up prices are
  saved) and `OPENCODE_DB` are listed, and `TOKENMETER_CURRENCY` says it sets
  the terminal, the dashboard and the status line, while the menu bar keeps
  the choice made in its Currency menu.
- The README and the `/tokenmeter` command mention `--period yesterday` and
  `--by provider`, which both worked already, and the README's harness table
  names Gemini CLI's folder under the macOS sandbox, `~/.cache/.gemini/tmp`,
  which was already read.
- The README says the menu bar app runs `/usr/bin/python3`, which the Xcode
  command line tools provide, rather than that any Python 3.9 will do; that
  uninstalling removes the login item's plist rather than moving it to the
  Bin; and that variables set in that plist must be added again after an
  uninstall and reinstall, which writes it afresh.
- README's price table is checked against the tables by a test, row by row:
  each provider's models and any retired, the date its page was checked and
  whether it was measured against real bills, with the Anthropic count above
  it. It had drifted once, to 18 and 38 models checked on 26 September while
  the tables held more.
- The README's harness table includes workflow agents, says what Codex's
  compressed sessions need and names every OpenCode database it reads, and its
  usage block shows `--project` and `--session`. MAINTENANCE names every
  folder, the rule the three `money()` copies share and where a version is
  set.

## 1.1.2, 6 October 2026

- Prices: Claude Sonnet 5.5 ($2 in, $10 out, cache hits $0.20, no fast mode)
  and gpt-6.1-sol ($2 in, $10 out, cached input $0.10, which is 5% of input
  rather than the usual 10%; cache writes $2.50; long context and fast mode as
  on the page). Both were read off the providers' pages on 6 October 2026 and
  pinned in the tests. Sonnet 5.5 also matched Claude Code's own cost to ten
  decimal places. Until now both were priced by the online lookup and labelled
  as such.
- `--check-prices` reads every row of the Anthropic and OpenAI tables as
  matching, so both are marked verified on 6 October 2026.

## 1.1.1, 6 October 2026

- Homebrew: the formula now lives in this repository, at
  `Formula/tokenmeter.rb`, and the separate `homebrew-tokenmeter` tap is
  retired. Install with
  `brew tap adi-debug-source/tokenmeter https://github.com/Adi-debug-source/tokenmeter`,
  then `brew install adi-debug-source/tokenmeter/tokenmeter`. Anyone who
  tapped the old repository runs `brew untap adi-debug-source/tokenmeter`
  first.
- `fonts/` now carries the SIL Open Font License texts for Fraunces and Inter
  Tight, as Google Fonts publishes them, which the licence asks for.

## 1.1.0, 26 September 2026

### Several harnesses

When more than one harness or provider is in view, every face shows what
mixing tools needs. One harness on one provider sees exactly what it did.

- Dashboard: a Harness menu beside the currencies shows any one harness on a
  page of its own. Every page is built by the engine in the same pass, drawn
  over the same days, and nothing is recomputed in the browser.
- The spend chart splits each day by harness, with a legend to leave one out.
- By model groups models under the provider whose prices they were charged
  at, each naming the harnesses that used it, and flags any model priced from
  an online lookup or a stand-in rate.
- A By harness table compares calls, cost per call, cache use and the share of
  each harness's cost that is output.
- "How far to trust this" shows, as shares of the total, how much was read by
  verified readers and where each price came from.
- Projects name the harnesses that worked on them.
- Menu bar: By model stays the default. "Break down by" switches it to
  harnesses or to providers with their models, and remembers the choice.
- Terminal: `--by source` compares harnesses with cost per call and cache use.

### Look

- A new app icon: a T whose crossbar is a meter, on a graphite body, in the
  macOS 26 dark icon style. Its reading is the dashboard's clay accent. Every
  size is drawn at its own resolution, on whole pixels below 128px.
- The dashboard's "where the money goes" bar shows Output in gold and
  uncached input in violet. The old green and mustard were too close to tell
  apart even with full colour vision; the new four were checked as a set for
  colour-blind separation, and a thin gap now divides the parts.

### Fixes

Each found by a clean-room run of 1.0.0 on a home with four harnesses, and
each with a test.

- Reports said "X figures are unverified" once per harness. One note now names
  them all, and beside another source it says what share of the total they
  carry.
- The covered line read "2 Codex sessions and 1 Gemini CLI sessions and
  1 OpenCode databases". Adapters now have a singular name for what they read
  (`FILE`), and the list reads as a sentence.
- A first run said "ledger holds 0" having just written every call to it. The
  count is now taken after the run's own writes.
- A model looked up online and found nowhere got two notes saying so. It now
  gets one.
- The menu bar offered four currencies from a list of its own while the
  dashboard offered seven. The engine now sends the list, in order, and the
  menu shows all of it.
- An unused function was removed from the menu bar app.
- The dashboard's "where the money goes" left out web searches, so its parts
  did not add up to the total. They now have a part of their own when there
  are any.
- Dashboard notes that already ended in a full stop printed two.
- The spend chart's axis read $0.0 on every line when a page's figures were
  pennies. Small figures now get the decimals they need.

### Project

- Homebrew: `brew install adi-debug-source/tokenmeter/tokenmeter`, then
  `tokenmeter-setup`, which runs the same installer a clone does. The
  `tokenmeter` command runs the one installed engine, so the terminal, the
  menu bar and the status line cannot drift apart after an upgrade.
- `install.sh` says so when the menu bar app fails to build, rather than
  saying nothing.

## 1.0.0, 26 September 2026

First public release. The engine was built and used privately for Claude Code
in September 2026; this release makes it a standalone project that reads other
harnesses and prices other providers.

### Harnesses

- Claude Code, verified: every transcript, subagents included, checked
  against Claude Code's own `total_cost_usd` to ten decimal places.
- OpenAI Codex CLI, Gemini CLI and OpenCode, unverified: built from each
  harness's published source and tested against sample files in its format.
  Every report that uses one says so.
- `--import FILE` for any other harness, in a documented format
  (`docs/import-format.md`). Imports are de-duplicated and kept by the ledger.
- `--list-adapters` shows what was found and how far to trust it;
  `--adapter NAME` reads only one source; `--by source` and `--by provider`.

### Pricing

- Price tables for Anthropic, OpenAI, Google, xAI, DeepSeek, Mistral, Moonshot
  and Z.ai, 107 models, each read from the provider's own pricing page on
  26 September 2026 and pinned by a test.
- Rates are dated. A call is priced at the rate in force on the day it was
  made; `--current-rates` reprices history at today's rates instead.
- Modelled where published: cache reads, cache writes by lifetime,
  long-context surcharges, fast or priority tiers, dated price changes and
  time-of-day pricing.
- `--check-prices` fetches every provider's page and reports any difference.
  It never edits a table.
- `--list-prices` prints every model with its rates; `docs/prices.md` is
  generated from it, and a test fails if the two ever differ.
- A model no table has is looked up online at startup, from the provider's
  page where possible and LiteLLM's public price list otherwise, saved locally
  with its source and date, and labelled wherever it is used. `--offline`
  turns this off.
- Every report states when each table it used was last checked, and warns
  once that is more than 90 days ago.

### The history outlives the logs

- A ledger, `~/.claude/cost-ledger.jsonl`, holds one row per priced call, so
  "all time" survives Claude Code deleting transcripts after 30 days. It
  stores tokens, never money, so the whole history reprices when a table
  changes. Rows for other providers carry the provider and source; rows
  written before that are read as Claude Code and Anthropic, unchanged.
- `--rebuild-ledger`, `--no-ledger`, `--ledger FILE`.

### Correctness

Each of these was found by using the tool and not believing it, and each has
a test named after it.

- A streamed reply is written once per content block, and every copy but the
  last carries a partial usage block. Keeping the first copy priced a finished
  answer at the length it had four tokens in: 7% of all output missing.
- A `*/*.jsonl` glob silently skipped every subagent transcript.
- Dated model ids such as `claude-haiku-4-5-20251001` fell through to the
  fallback rate, five times Haiku's real price.
- A newer model was priced as an older one it happened to start with: Opus 5.5
  billed at Opus 5 rates, a third too high, and reported as recognised. Only a
  trailing date now means "the same model".
- With the ledger on, `--session` and `--project` reports also counted every
  call the ledger restored, so one session could show the whole history. The
  filters now apply to restored calls too.
- The no-cache counterfactual left out web searches, understating the saving.
- A synthetic record reset the status line's context size to zero.

### Presentation

- Money reads as money: two decimals, thousands separated, four only below a
  penny, `<$0.0001` below that. The "saved" figure is derived from the two
  rounded figures beside it, so the column adds up as printed in every
  currency, on every face.
- Dollars are the default currency; `TOKENMETER_CURRENCY` or `--currency`
  changes it, and no exchange rate is fetched when showing dollars.
- `--since` is rolling, `--period` is the calendar, `--until` closes a range.
- The dashboard is one self-contained file that fetches nothing when opened,
  with fonts embedded; its sections are numbered in page order.
- Paths print with `~` for the home folder, and project names drop it.
- The menu bar's columns line up (a width on `%@` in Swift's
  `String(format:)` is silently ignored, so they never had), and long notes
  wrap onto a second line instead of being cut off.

### Project

- `install.sh` works from any clone, never replaces an existing status line
  unless asked, and `--uninstall` moves files to the Bin rather than deleting.
- 108 tests, standard library only, no network. Past bugs were reintroduced
  deliberately, one at a time, to confirm each test catches its own.
