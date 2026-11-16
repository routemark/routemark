# Pi: the harness report

This is advice, kept per machine, and updated as more is learned
here. It never permits or refuses a run -- `routemark.harnesses.pi` gates
nothing on it. Fitness for the work only: no opinion on Pi's maker,
on any model family it can reach, or on where a model is hosted.

## The two things every harness report must state from a real run

Measured on 2026-10-18, Pi 1.3.0, macOS 27.0 (Darwin 27.0.0, arm64), through
`openrouter`, on a scratch project with a scratch `ROUTEMARK_HOME`, in real
runs through Routemark that evening (the runs' kept logs are the record; each
line below names its run).

- **Pi believes its REAL directory, not `PWD`.** Started in one scratch
  directory with `PWD` naming another, Pi put the real one in its session
  header (`"cwd"`), its `bash` tool's `pwd` and `$PWD` both said the real one,
  and the file it was asked to write landed there; the directory `PWD` named
  stayed empty (run R-PWD). Through Routemark, where the two agree, every edit
  landed in the private copy (runs a, b1, b2, c).
- **A session continues from the directory it began in.** `routemark delegate
  --after` carried a failed review into the same session (same id, `resumed`
  on the record) in the same copy, and the delegate made the fix without being
  re-told the task: 942 fresh input tokens against 2,365 for the attempt before
  it, with 145,792 read from the cache (run b2). **Whether a session survives
  its directory being moved is NOT measured.** Read in Pi's source
  (`main.ts`, 1.3.0) and not run: `--session <id>` found only under another
  directory prints `Session found in different project: <where it began>` and
  `Fork this session into current directory? [y/N]` on standard output and
  reads the answer from standard input before the task is read. Routemark
  keeps a chain of attempts in one copy at the first attempt's path, so it
  never asks it.

## Basis for what follows

- **2026-10-18, Pi 1.3.0, through this machine's own Pi and the user's own
  OpenRouter login**, which Pi read itself and nothing else did: a `routemark
  try`, five delegations (one judged and merged; one sent back and continued
  with `--after`, then merged; one held at a budget; one against a model the
  provider does not have; one stopped by hand), two sandboxed delegations with
  none of the user's logins, and four direct calls to settle the effort level
  and `PWD`. Models `~deepseek/deepseek-flash-latest` (a virtual model; its
  answers named `deepseek/deepseek-v4.1-flash-1017`) and
  `deepseek/deepseek-chat`. About 0.033 US dollars by Pi's own price list,
  which is Pi's sum and not a bill.
- **Pi's own source and docs, 1.3.0, read on 2026-10-18**
  (`packages/coding-agent/docs/` and `src/` in its repository). Anything below
  marked "read in source" comes from there and was not run.

## How to use it

See [SKILL.md](SKILL.md). Routemark launches `pi -p --mode json --provider
<provider> --model <model>` with the task on standard input, adds `--session
<session id>` to continue a session and `--thinking <level>` when a level is
given, and passes nothing else.

## What it is good at (seen on the real runs)

- **It takes the task on standard input** and `ps` shows the process as `pi`
  and nothing more: Pi sets its own process title (run e).
- **Small edits are fast.** Adding a function and a test file: five model
  calls, 12.7 seconds, judged and merged as delegated (run a).
- **A continued session is cheap.** The `--after` attempt above sent 942 fresh
  tokens (run b2).
- **Its stream says what Routemark needs.** One JSON object per line, delta-only
  updates (the stream grows linearly), a session header first, every finished
  model call a `message_end` with its own usage, and `agent_settled` last
  (runs a, b1, b2, c).
- **It says the effort level each answer was asked at**, on every answer's
  `message_end` as `thinkingLevel`, after clamping it to the model: `--thinking
  high` on a reasoning model said `high`; `--thinking max` on a model without
  reasoning said `off` (R-LEVEL). It writes no `thinking_level_changed` event
  for a level given on the command line.

## What it is bad at, or where we do not know yet

- **A provider failure in JSON mode exits 0.** A model the provider does not
  have: `Warning: Model "<model>" not found for provider "<provider>". Using
  custom model id.` on standard error, one refused call with every counter 0 and
  the provider's own words in `errorMessage` (`400: ... is not a valid model
  ID`), no retry, and exit 0 after 2.5 seconds (run d). Routemark calls such a
  run one that did no work and failed (`diagnose.failed`), whatever the exit
  code. Read in source: the exit code is set to 1 for an error only in text
  mode.
- **An unknown effort level is not refused.** `--thinking Not-A-Level` printed
  `Warning: Invalid thinking level "Not-A-Level". Valid values: off, minimal,
  low, medium, high, xhigh, max` on standard error and ran at the default level,
  exit 0 (R-LEVEL). The level each answer was asked at is on the record as
  `effort_applied`.
- **No permission is asked before a tool call**, and there is no sandbox of its
  own (its `docs/security.md`). On an open project nothing stands between a
  command and its effect.
- **Every run writes the user's whole system prompt three times** (the
  system message's `message_start` and `message_end`, and `agent_end`): 142,695
  characters each on this machine, so every kept log is at least about 430 KB,
  most of it that (runs a, d).
- **Not measured:** a run longer than a minute or past a compaction; usage on a
  provider that reports it only at the end (through openrouter a `message_update`'s
  usage stayed 0 until a part ended); a provider Pi does not know; a login that
  renews its token.

## Known traps, seen for real on 2026-10-18

- **Pi says the level of every answer, a level given or not**, its user's own
  default included (`high` on this machine, runs a to e). Routemark keeps
  `effort_applied` only beside a passed `effort` (left out, nothing is
  recorded), so a run with no level given has neither on its record.
- **A stop is SIGTERM, exit 143, with nothing on standard error**, and nothing
  of Pi is left running: Pi has no background service (runs c2 and e).
- **The hold is compared at the end of each model call.** A budget of 800 held
  at the end of the first call, at 34,954 tokens, because one call sent the
  whole system prompt fresh: the overshoot is one call (run c2). With the
  provider's cache warm the same task sent 3,283 fresh tokens in four calls and
  never reached a budget of 35,500 (run c).
- **Sessions are kept in the user's own Pi**, under
  `~/.pi/agent/sessions/--<the copy's path, / made ->--/`, one folder per
  private copy (runs a to e). Pi has no command that deletes one: its file is
  deleted by hand.

## Inside a sandbox (measured 2026-10-18; the run on a login is the user's)

- Pi's agent directory stays PRIVATE: the private home's `~/.pi/agent`. Pi
  wrote its sessions and a fresh, empty credential store of its own there at
  start, nothing of the user's (the sandbox step).
- The user's `settings.json`, model catalogue (`models-store.json`),
  `extensions` and `skills` are linked into it, read-only, so a sandboxed Pi is
  the user's own Pi. `models.json` is NOT linked: it can carry a key.
- Pi's code is read where its launcher keeps it (`~/.pi/agent/install` for the
  managed install), and the `node` its launcher finds first on the PATH is
  granted too: without it a sandboxed Pi ran on another `node` further down the
  PATH (v24.19.0 inside against v22.23.1 outside).
- At start Pi tried to create a lock in its install directory
  (`install/update.lock`), was refused, and carried on.
- With none of the user's logins it started, reached the provider and stopped
  with `No API key found for openrouter.`, exit 1, before any call (the sandbox
  step). HTTPS from the sandboxed `node` reached openrouter (a public list,
  status 200).
- **Unchecked:** a sandboxed run on a real login. That run is the user's: a
  login reaches a sandboxed Pi only as the provider's environment variable the
  user exports in the shell their Controller starts from.
