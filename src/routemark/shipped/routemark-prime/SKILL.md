---
name: routemark-prime
description: Use when setting Prime (prime-agent) up as a delegate, on an open or a sandboxed project, or after a run with it failed.
---

# Prime

This skill is for the Controller: the powerful model holding the work, with
the user beside it. It is not for a delegate, even where Prime itself is the
subject -- if you are a delegate reading this, stop, it is not your work.

Prime is a coding-agent CLI whose program is called `prime-agent`. Routemark
calls the harness `prime`: that is what `--harness` takes and what a run's
record keeps. Read [REPORT.md](REPORT.md) before recommending it for
a task. This skill was written from Prime's own help, documentation and source,
and checked by real runs through Routemark (which runs, on which versions:
REPORT.md, "Moved from the skill: what was measured"). Where something below is still only read in source, it says
so. The report lists what is still unmeasured.

Every step below says what it does before doing it. Nothing here is silent.

## Install

Only with the user's agreement, and only after telling them exactly what will
run. Prime's own documented install is a script piped to a shell:

```
curl -fsSL https://app.primeintellect.ai/prime-agent/install.sh | sh
```

Read the script, or point the user at it, before running it; do not just paste
it in. What it needs has changed between versions, so read the script you are
about to run and tell the user what it will do. Two ways are on record:

- **The Node install (prime-agent 0.9.1, the real runs of 2026-09-21).** It
  needed Node 22.8 or newer. Prime keeps a Python kernel for its own tools,
  built with `uv` into a folder of its own under `~/.prime/agent/`; if `uv` was
  missing Prime offered to install it, and that question needs a person at a
  terminal. So the user ran `prime-agent` once by hand, in their own terminal,
  before the first delegation: it set the kernel up, and it is also where they
  log in (next section).
- **The compiled install (prime-agent 0.9.8, the Codex walk of 2026-10-01).**
  The 0.9.8 script also offers a compiled program that needs no Node, chosen
  with `PRIME_AGENT_INSTALL_METHOD=binary`, and builds the Python kernel during
  the install with `PRIME_AGENT_BOOTSTRAP_KERNEL_ON_INSTALL=1`. The Controller
  found both by reading the script, on an account with no Node at all, and
  installed with them, on the user's yes. Given to the script as it is piped
  to the shell, they read:

  ```
  curl -fsSL https://app.primeintellect.ai/prime-agent/install.sh | PRIME_AGENT_INSTALL_METHOD=binary PRIME_AGENT_BOOTSTRAP_KERNEL_ON_INSTALL=1 sh
  ```

  The installer checked the download's SHA-256, put Prime under
  `~/.local/share/prime-agent` with `prime-agent` linked from `~/.local/bin`,
  and the kernel under `~/.prime/agent/kernel-venv`. No by-hand first run was
  needed before the first delegation; the user started `prime-agent` once
  anyway, to log in. If the script you read names these settings differently,
  follow the script, not this paragraph.

Confirm with `prime-agent --version` (record what it says, never compare it).
Asked without a terminal, Prime prints its version on standard error, not
standard output: an empty answer from a pipe is not a broken install. Nothing
records the install itself: what is installed is discoverable from the machine
(`routemark discover`).

## Configure a provider (a guarantee)

Prime has no login command. A login is made inside its own interactive screen:
the user starts `prime-agent` in their own terminal and types `/login`, then
chooses a provider. Depending on the provider it opens a browser for an
existing subscription, or asks for an API key typed into Prime's own prompt.
`/logout` removes one. Prime's documentation also accepts a provider's key as
an environment variable: that is the user's to set in their own shell profile,
never Routemark's and never yours.

Which providers `/login` lists depends on Prime's version, so do not promise
one before the user has seen the list (0.9.8's did not list Ollama Cloud:
REPORT.md, "Moved from the skill: what was measured"). For a provider that
`/login` does not list, the environment variable above may be the way; it has
not been tried. Say both to the user, and let them choose.

**Never** ask the user for a key or token in chat, and never put one in a
Routemark file, a task contract, or a command line. Prime has an option that
takes a key's value on the command line: never use it and never suggest it --
a command line is readable by every user of the machine. Routemark's job ends
at "start `prime-agent` and type `/login`"; the value never passes through the
Controller.

Prime has no `auth list`, but it names its logins all the same, and
`routemark discover` reports them. `prime-agent model list` prints only models
whose provider has a credential on this machine -- a login Prime holds, or a key
or command that provider's own entry in `models.json` carries; a provider with
neither is left out (where that was read: REPORT.md, "Moved from the skill: what was measured"). So the providers in that
table ARE the providers Prime is logged in to, and Routemark takes their names
from the table it already reads. Names only: no value, and no file of Prime's is
ever opened.

A login list is a fact, not a gate, and neither is the model list: a name is
settled with

```
routemark try --harness prime --provider <provider> --model <model>
```

which calls the provider once for one word. Say so before running it. A ping
is not free, because every
call to Prime carries its own system prompt and the user's context files (about
39,000 input tokens on this machine, before the task). Say one more thing
before the first `try`: if Prime's background service is not running yet, this
call starts it, and **the service stays running after the call**, shared with
the user's own use of Prime (the section "Prime's background service" below):
leave it to the user.

## Launch without interaction

The Controller does not launch Prime itself: `routemark delegate` does, in the
private copy, with `PWD` set to that copy and every inherited `GIT_*` removed.
**Prime works in its REAL directory, not the one `PWD` names** -- the opposite
of OpenCode, which trusts `PWD` and once edited the real repository because of
it (measured, [REPORT.md](REPORT.md)). Routemark sets both to the copy, so both
harnesses land there; but if you are reproducing a failure by hand, it is the
directory you start Prime in that decides where it works.
This is what it runs, so you can recognise it and reproduce a failure by hand
with the user:

```
<executable> -p --mode json --provider <provider> --model <model>
```

with the task text piped to it on standard input, never on the command line
(`ps` shows a command line to every user, and a `pkill -f` matching any phrase
of a task would end the run from outside). Seen for real: `ps` shows the
running client as `prime-agent` and nothing else, because Prime sets its own
process title. `--mode json` makes the output one JSON object per line, which
is what Routemark reads. Nothing of the user's own Prime is switched off: their
context files, skills, extensions and thinking level apply, as they do when
they use Prime by hand.

With an effort level (`routemark delegate --effort LEVEL`), Routemark adds
`--thinking LEVEL`, Prime's own flag, with the word exactly as given. Prime's
levels are off, minimal, low, medium, high, xhigh and max; any other word stops
Prime at startup with `Invalid thinking level` and its list, before any work
(measured on 0.10.0). The run records the level Routemark passed. Prime's
output never says the level it used (it writes that only into its own session
file), so no applied level is recorded beside it. Left out, nothing is passed
and the user's own setting applies.

Prime has no permission prompts to wait on: its tools run without asking. On an
open project that is the same trust every delegate has. Its one tool is a
Python kernel (`ipython`): it reads, writes and runs shell commands through
Python code, and importing a module to check it leaves `__pycache__` in the
copy, which `routemark judge` reports as outside the intended scope. Its model
matching is fuzzy, and a model name it does not know under a provider it does
know is not refused: it asks the provider without a word of warning, and the
provider's answer is the failure (see "Diagnose"). The model a run really used
is named in the run's kept log, in each `message_end` event.

## Read progress, result and usage

```
routemark progress --run <run id>
```

shows what Prime has said so far, as it happens: on the real runs every event
reached the kept log the moment Prime wrote it, and `progress` two seconds in
already showed the session header, then the step count and the delegate's
words growing. Prime's stream repeats the whole growing message on every
update. Routemark keeps each update's new text once and leaves the repeated
copy out of the kept log: a `message_update` there holds only that update's
new text (its `assistantMessageEvent`), and every finished message is whole in
its `message_end`. A reply that a stop or a crash cut short has no
`message_end`: its last update is kept whole instead. Once a private key
block's first line has appeared in a reply, each later update of that reply is
one line reading `[removed]`, its last update too if the reply was cut short;
the finished message is still whole, cleaned, in its `message_end`. What
`progress`, the run's record and `routemark report` say is unchanged. What
that saves: REPORT.md, "Moved from the skill: what was measured".

When it has exited, `routemark delegate` prints and records Prime's final
message, its usage and the session to continue from. Prime reports usage for
each model call separately; what Routemark records is their **sum**, with the
number of calls as `steps`, and it is absent, never zero, when Prime reported
none. Prime's own `totalTokens` is not arrived at the same way through every
provider (REPORT.md, "Moved from the skill: what was measured"), so Routemark keeps the number exactly as Prime gave it and
never sums it or shows it. What it counts is input and output, which every
provider fills the same way, with the cache shown beside them.
Through `ollama-cloud` Prime reported a cost of 0 on every call, so Routemark
says no figure for it: a 0 is Prime's number, not a saving and not a price.
Read the tokens. The first call of every
session carries about 39,000 fresh input tokens (Prime's own prompt and the
user's context files) before the task.

## Continue a session

`routemark delegate --after <run id>` hands a review's findings, or with
`--instruction FILE`, a file holding the Controller's new instruction as plain
text (never the words themselves on the command line), back into the
session that did the work, in the copy that did it (DELEG-8). What it
runs adds `--resume <session id>` to the line above. Not `--continue`, which is
whichever session was last in that directory, and not `--fork`, which leaves
the work in a different session. Seen for real: the continued attempt kept the
same session id and the same copy, and the delegate fixed the findings without
being re-told the task (what its first call cost: REPORT.md, "Moved from the skill: what was measured"). A session is tied to
the directory it began in: asked for from anywhere else Prime refuses and does
nothing (what each version says then: REPORT.md, "Moved from the skill: what was measured"). Routemark
keeps the chain in one copy, so through `--after` this never arises.

## What can end or stall a run early

What Prime itself does, as Routemark starts it, that ends a run before the
task is done or holds it up. Each row is a fact about Prime, none is a setting
of Routemark's, and what bears on a task is worth saying to the user BEFORE it
is delegated. Read in Prime's own source at 0.9.6 and 0.9.8 on 2026-10-07 (the
files read are the same in both where a limit is concerned), with nothing run
for that reading; a row says **seen** where a real run has shown it, and is
unchecked where it does not. "The user's own Prime settings" are
`~/.prime/agent/settings.json` and a project's own `.prime/agent/settings.json`:
theirs to change, never yours.

| What it is | Default | Where: seen, or read | What moves it | What a run looks like when it is hit |
|---|---|---|---|---|
| The most one reply may be | 32,000 output tokens, or the model's own maximum when that is smaller | Read, not seen | Nothing raises it: no flag, no variable, no setting. `maxTokens` on a model in the user's own `models.json` can only lower it | The last call's stop reason is `length`, which Prime treats as an ordinary finish: with no tool call in that reply the run ends there, exit 0, however unfinished the task. The session can be continued. A cut that falls inside a tool call is, by the reading, parsed as far as it goes and run: a half-written Python cell. So a task that needs one very large file written in one go is better given in pieces |
| Turns, tool calls and time | No limit as Routemark starts it: Prime's own turn, token and clock limits come only with its `--autonomous` options, which Routemark does not pass. The client waits at most 24 hours for a run | Read, not seen | Nothing | Nothing of Prime's ends a delegate that goes round in circles; `routemark stop` does, at a person's word. At 24 hours: a time-out on standard error and exit 1 |
| One command or Python cell | No time limit | Read, not seen | Nothing | A command that never returns (a test suite waiting for input, a server started in the foreground) holds the run until a person stops it. Say in the task that anything which might not return is to be given a time limit by the delegate |
| A provider error | Three quick retries, after about 2, 4 and 8 seconds, for an error Prime takes to be passing (none for a bad request other than a 404, a refusal, a permission or a safety answer; one for bad credentials). Then, for a server error, an overload, a network error and ANY answer of 404 (a model name the provider does not know is one), Prime keeps asking, waiting 1 second and doubling to 5 minutes at a time, for about 15 minutes in all. A rate limit or a used-up quota gets no quick retries and is waited out the same way; when the provider names a reset later than that, Prime "parks" the session and ends the turn | The three quick retries: **seen** on 0.9.1 (a model name the provider did not have: 16.6 seconds in all, exit 0). The long wait: read at 0.9.6 and 0.9.8, not seen; the 15 minutes is arithmetic on the source's own figures | `retry.*` in the user's own Prime settings | `auto_retry_start` events with silent gaps of up to 5 minutes between them: a run silent for minutes after one is waiting, not hung. At the end an `auto_retry_end` that did not succeed, a last call that stopped with `error`, and exit 0 |
| What the model is shown of a command's output | 65,536 characters each of a cell's standard output, its standard error and its result; the first 512 KiB and the last 1.5 MiB of a shell command's | Read, not seen | Nothing | A marker where it was cut, and the run goes on. A task that rests on reading a long log should have the delegate write it to a file and read it in parts |
| The conversation nearing the model's window | Summarised when it passes the window less 16,384 tokens, keeping the last 20,000; one more summary and one retry if the provider still says it is too long | Read, not seen | `compaction.*` in the user's own Prime settings | `compaction_start` and `compaction_end` events: older turns, which can include the task, become a summary a model wrote. A second "too long" ends the run with a failed `compaction_end` and an errored last call, exit 0. A long task is better given in rounds, each carried on with `--after` |
| The task arriving on standard input | Prime waits for 250 ms of silence, then goes on with what has arrived | Read, not seen. Routemark starts writing the task as soon as Prime is started | `PI_STDIN_TIMEOUT_MS=<milliseconds>` in the user's own environment, at most 30,000 | Standard error says "stdin did not close within 250ms; continuing without waiting for more piped input". If nothing had arrived: a session header, no model call, exit 0. The task never arrived, and the honest retry is the same delegation again |
| Prime's stream when its reader falls behind, or a write to it fails | Prime does not wait for its reader. Its service drops live events for a client that has fallen behind and sends a catch-up, which the JSON mode does not print; a failed write to standard output has no handler | The exit: **seen** once (0.9.6, `write ENOBUFS`, about 25 minutes into a run whose stream came to 374 MB). The holes: read, not seen | Nothing found | The kept log can have holes with no error. A failed write ends the client with exit 1 and the operating system's own error name on standard error |

One early end is Routemark's own and not Prime's: the budget the Controller gave the run
(`routemark delegate --budget <tokens>`, DELEG-11; without it nothing holds). At the first finished
call (`message_end`) whose summed usage (input, output and reasoning; an update's snapshot is never
counted) passes it, Routemark stops the client the way a person's stop reaches it (SIGTERM; the
client exits 143) and HOLDS the run: the copy and the session are kept, the overshoot is at most
that one call, and the run goes on with `--after <run id> --budget <more>` in the same session, or
is stopped with a reason. Prime's background service is the user's and is left running, as after a
stop by hand. On the record it is `held`, not `interrupted`, and it is not a failure.

**Reading a cut-off run.** Routemark states how the last call ended and names
no cause: `Its last step ended "length" ...`, and, when that call produced
output and neither said anything nor called a tool, that fact in the same
line. The reading is yours: that reply was cut off at Prime's limit on one
reply, not finished, whatever the exit code said. Judge it, review what is
there (work that did not finish is a `fail`, with a finding naming what is
still to do), and carry the same session on with `--after`, your instruction
narrower than the task was: one piece at a time.

## What Prime loads from the user's own setup

From Prime's documentation, not from a real run: it loads `AGENTS.md` or
`CLAUDE.md` from `~/.prime/agent/`, from the working directory and from every
directory above it, and skills from `~/.prime/agent/skills/`, `~/.agents/skills/`
and a project's own `.prime/agent/skills/` and `.agents/skills/`. It does not
load `~/.claude/skills` unless the user has added that folder to Prime's
settings. So the user's own instructions reach the delegate's context and its
provider, and cost tokens on every attempt, as they do when the user runs Prime
by hand. Prime's own switches are command-line options (`--no-context-files`,
`--no-skills`); Routemark passes neither and has no setting for them. If the
user wants them off for delegated work, say plainly that today that means
changing their own Prime settings, which changes their own use of it too.

## On a sandboxed project

Prime runs on a sandboxed project inside macOS's sandbox, in a private home of
its own (measured on 0.10.0, 2026-10-18). What it may read of the user's is
what it needs to start: the links from `prime-agent` on the PATH to the
program, and the folder the program is in (its bundled skills, model list and
runtime), which Prime's own `prime-agent prompt` names. Nothing else of the
user's Prime goes in: none of their saved logins, none of their Prime settings,
and none of the providers they added themselves, because Prime keeps all of
those in its own folder in their home, and one of those files can hold a key.

What that means for choosing a provider:

- Inside, Prime knows only the providers in its own public list. A provider the
  user added to their Prime (on the machine this was measured on, Ollama Cloud
  and a local Ollama) does not exist there: the run stops at once saying
  `Unknown provider` and does no work.
- A delegate paid by a subscription login (a plan's browser sign-in through
  Prime's `/login`) runs on open projects only: on a sandboxed project the way
  is an API key. A subscription's token the user exports as a variable
  (`ANTHROPIC_OAUTH_TOKEN`) does reach a sandboxed delegate, where it can read
  it.
- A key reaches it only as that provider's environment variable, exported by
  the user in the shell they start their Controller from (the delegate is given
  the environment Routemark runs in). For Prime that means a variable such as
  `OPENROUTER_API_KEY`, `MOONSHOT_API_KEY`, `KIMI_API_KEY`, `ANTHROPIC_API_KEY`,
  `OPENAI_API_KEY` or `GEMINI_API_KEY`. `OLLAMA_API_KEY` does nothing for
  Prime: Ollama Cloud is not in its list. Exporting a key is the user's own
  step, never yours.
- For OpenRouter, Anthropic and OpenAI the key itself stays outside the
  sandbox: the delegate's variable holds a stand-in made for the run, which
  works nowhere else, Routemark writes a `models.json` of its own in the agent
  folder Prime makes in the private home, holding only its proxy's address,
  never a key, and Routemark's proxy, outside the sandbox, puts the real key on
  the delegate's requests as they leave, toward that provider alone. Prime takes
  that token before `ANTHROPIC_API_KEY`: with it set, the proxy is not used and
  the key is inside the sandbox too. Any other provider's key, and anything else the user exports (a `GITHUB_TOKEN`, cloud
  credentials), is inside the sandbox, where the delegate can read it. Where a
  run's key stays inside, Routemark says so when the run starts.
- Settle the name first with `routemark try` from the same shell.

What else is different inside, each measured:

- The first run in a new private home sets up Prime's Python there, a download
  of about 19 MB, once for each chain of attempts.
- Prime's one tool needs `uv`, found on the PATH. A `uv` kept under the home
  (`~/.local/bin/uv` is the usual place) cannot be read inside, and then every
  tool call answers `uv is required to set up the Python kernel` and the
  delegate does no work. Adding that file, or its folder, to the project's
  `readable` list fixes it; that list is the user's decision, so ask.
- No background service is started and nothing is left running: the run's
  processes end with it. A service of the user's outside is out of its reach.
- What the user set in their Prime settings is not seen inside. Prime's usage
  reporting is on by default and a private home is a new installation to it:
  if the user turned it off in Prime's settings, it is on inside unless
  `PRIME_AGENT_TELEMETRY=0` or `DO_NOT_TRACK=1` is in the environment they
  start their Controller from.
- An older Prime whose `--help` lists no `prompt` command (0.9.x) cannot run
  sandboxed: Routemark stops before starting it and says to run
  `prime-agent --help`.

## Prime's background service

What follows was measured on 0.9.x. On 0.10.0 a run started no service of its
own and its processes ended with it (2026-10-18); whether a 0.10.0 run joins a
service the user already has running is not yet measured.

Prime does its work in a background service that the first command needing one
starts, and that stays running after the run. It is the user's, shared with
their own use of Prime. Each run's client asks it for a
worker, which is the service's child and not Routemark's, and that worker runs
the Python kernel and the delegate's shell commands. **Never run `prime-agent
shutdown`**, with or without `--force`: it stops every agent and service Prime
has on the machine, the user's own sessions included. `prime-agent status`
shows what is running and is safe to read; `prime-agent doctor` inspects it,
and `prime-agent doctor --fix` changes things, so it is the user's to run.

Nothing makes a service end with its run: Prime has no foreground mode, the
service does not exit on its own, and its idle policy retires the per-session
worker after about an hour and a half and leaves the service up (where that
was read: REPORT.md, "Moved from the skill: what was measured"). There is no command that stops
one service by its socket. **So a Prime delegation leaves a background service
running afterwards, and stopping it is the USER's, when they want to** -- not
Routemark's, and not yours. Say it is there and what it is; `prime-agent
status` shows it and is safe to read. If they want it gone they stop that
process themselves, never with `prime-agent shutdown` (above). If the user asks
what is left behind after a day of delegating, the honest answer is one
service, theirs, shared with their own use of Prime.

A person's stop (Ctrl-C on `routemark delegate`) ends the work, seen for real
(REPORT.md, "Moved from the skill: what was measured"): the client exits 143 saying `Daemon worker client closed`, the
worker, its kernel and the delegate's running shell command go with it, and
nothing writes into the copy afterwards. Routemark records the stop and
offers `progress`, then `judge` or `abandon`.

One thing about that service to tell the user before delegating: a worker's
environment is the service's own, with the client's laid over it. Routemark
removes every `GIT_*` variable from what it launches, but if the user's
service was started from a shell that had `GIT_DIR` or `GIT_WORK_TREE` set (a
git hook, `git rebase --exec`), the delegate's shell has them anyway, and a
plain `git` command in the copy goes to that other repository (measured:
REPORT.md, "Moved from the skill: what was measured"). If that is how their service was
started, ask the user to restart it from an ordinary shell. Inside the sandbox
no service of the user's can be reached (a connection to one was refused,
measured), so this goes away.

## Sessions stay with Prime

A session Routemark starts stays in Prime's own history (Q-12): Routemark never
deletes one.

```
routemark disk --sessions
```

lists the ones Routemark started. Prime has no command that deletes a session,
so no delete command is shown beside them: the user removes one from Prime's
own session picker (`prime-agent --resume` in a terminal, then Ctrl-D on it).

## Diagnose

Routemark names no cause. It states what Prime reported: the exit
code, whether the run did work, Prime's own error (the `errorMessage` of a model
call that stopped with `error`: the provider's words; Prime gives no name or code
beside them), how the last call ended, what Prime said last on standard error,
and where the full record is. You name the cause; `routemark-fix` lists the
usual ones and what to do about each. Here is how they tend to look in Prime's
own words -- a reading aid, not a rule:

| Usually | What Prime said |
|---|---|
| not logged in | "No models available. Use /login ...", "Authentication failed for ...", "Run /login to update credentials." |
| provider key missing | "No API key found for ...", "No API key for <provider>/<model>" |
| model not available | `Unknown provider "..."`, `Model "..." not found. Use "prime-agent model list" ...`, or the provider's own 404 in the error words |
| harness missing or broken | "prime-agent requires Node ...", "uv is required to set up the Python kernel", a kernel folder it could not create |

Read Prime's words where they are Prime's -- its error field, its standard
error -- never in a tool result or the task it echoes back: Prime repeats the
task on its stream, so a contract that mentions an API key is not a missing key.
**One trap, seen for real: in `--mode json` a provider failure during the run
ends with exit code 0.** Prime retries the call on its own first, and keeps
asking a provider that answered 404 for about 15 minutes, so a wrong model name
is not found out in seconds ("What can end or stall a run early", above: the
provider-error row). **Routemark holds this itself now**: a run that did no work at all
IS a failure, whatever exit code the harness gave, and no words are read to decide it
(as the founder decided on 2026-09-24). So such a run is reported as a failure, is
offered `abandon` rather than `judge`, and the model is NOT remembered as having
worked. What is left for you is reading: read the error Routemark states, then read the
kept log where that does not settle it, and fix the cause with `routemark-fix` before
delegating again.

### Searching the kept log

The kept log, `<state home>/runs/<run id>/output.log`, is one Prime event per
line, each with a `type`, a finished call a `message_end` with its `stopReason`.
Search it by those keys and never read it whole (it holds the model's thinking):
what kinds of event the run had, how its calls stopped, and where a call
stopped with `error`, each a line number and nothing of the line:

```
grep -o '"type": *"[a-zA-Z_]*"' <state home>/runs/<run id>/output.log | sort | uniq -c
grep -o '"stopReason": *"[a-zA-Z]*"' <state home>/runs/<run id>/output.log | sort | uniq -c
grep -n -o '"stopReason": *"error"' <state home>/runs/<run id>/output.log
```

Routemark already states the error's words; the log is for the shape of the
run around it.

### Reading Prime's own record of a session

Prime keeps each session as a file under `~/.prime/agent/sessions/`, one JSON
object per line. Routemark prints the command that finds the session's file by
its header and reads it, narrowed to an outline -- one line per model message,
with how it stopped, its error words, its output tokens and the TYPES of its
content, and no text. Run it exactly as printed. It is `grep` and `jq` only:
never a `prime-agent` subcommand, any of which can start Prime's background
service, which is the user's. When one message needs a closer look, read only
that one. Never dump the whole file into the conversation, never browse the
rest of `~/.prime/agent/` (its login file is there), and never paste a raw value
from it into the transcript.

"A background service from a different Prime Agent version is running" means
Prime was updated while its old service was still up. It is the user's to
resolve, in their own terminal, where Prime asks them what to do.

## Repair or reinstall

- `prime-agent update` updates it; `prime-agent update --force` reinstalls the
  current version. Confirm with the user first -- it changes what is on their
  machine, and it restarts the background service their own sessions use.
- A broken Python kernel: the user runs `prime-agent` once in a terminal, which
  rebuilds it, with `uv` on their PATH.
- A harness Routemark did not find, or one that says in its own words it cannot
  start, is the signal to offer this, not a reason to retry silently.

## The evaluation task

Prime is newly set up on this machine until it has done the small standard
task in `routemark-setup` ("The evaluation task"). Offer it, with the cost
stated first; what it shows goes into this machine's addendum to this skill. It
informs choices. It never permits or refuses later use. For the cost to state:
on the machine this was checked on, through `ollama-cloud/kimi-k3`, it was 4
model calls, 24 seconds, 39,872 fresh input tokens, 517 output and 118,738
cache reads, and every hidden check passed (measured on 2026-09-21, prime-agent
0.9.1, macOS 27.0, in a real run through Routemark on a scratch project).

## What this skill does not do

It does not decide whether a task should be delegated, write the task
contract (DELEG-1), or judge the result.

## If this machine has added to this skill

If `skills/own/` holds `routemark-prime-custom` or `routemark-prime-extension`,
read it. It is this machine's addendum to this skill. It wins on how to do
something here; this skill wins on anything that is a guarantee.
