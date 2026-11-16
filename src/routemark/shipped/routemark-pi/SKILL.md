---
name: routemark-pi
description: Use when setting Pi (the `pi` coding agent) up as a delegate on an open or a sandboxed project, or after a run with it failed.
---

# Pi

This skill is for the Controller: the powerful model holding the work, with
the user beside it. It is not for a delegate, even where Pi itself is the
subject -- if you are a delegate reading this, stop, it is not your work.

Pi is a coding-agent CLI whose program is called `pi`. Routemark calls the
harness `pi`: that is what `--harness` takes and what a run's record keeps.
Read [REPORT.md](REPORT.md) before recommending it for a task. This
skill was written on 2026-10-18 from Pi's own help and documentation at 1.3.0,
and from its source where they did not settle a point, before Routemark's first
real runs with it. **Everything below is read, not seen, unless it says
otherwise**: what the real runs showed, and on which versions, is in REPORT.md,
and where the two disagree the report is right.

Every step below says what it does before doing it. Nothing here is silent.

## Install

Only with the user's agreement, and only after telling them exactly what will
run. Pi's documentation gives two ways. Its installer, a script piped to a
shell, which pins Pi's dependencies:

```
curl -fsSL https://pi.dev/install.sh | sh
```

Read the script, or point the user at it, before running it; do not just paste
it in. Or npm, which does not pin what Pi's dependencies depend on, and needs
Node.js 22.19 or newer:

```
npm install -g --ignore-scripts @earendil-works/pi-coding-agent
```

Confirm with `pi --version` (record what it says, never compare it).
`pi update` updates an installer or npm install. Nothing records the install
itself: what is installed is discoverable from the machine (`routemark
discover`).

## Configure a provider (a guarantee)

A login is made inside Pi's own screen: the user starts `pi` in their own
terminal and types `/login`, then chooses a provider; Pi runs that provider's
browser sign-in or asks for an API key typed into Pi's own prompt, and keeps it
in its own `auth.json`. `/logout` removes one. Pi also takes a provider's key
from that provider's environment variable (`OPENROUTER_API_KEY` for OpenRouter;
Pi's providers page lists the rest): that is the user's to set in their own
shell profile, never Routemark's and never yours.

**Never** ask the user for a key or token in chat, and never put one in a
Routemark file, a task contract, or a command line. Pi has four ways to show or
take a secret that are never used and never suggested: `pi auth` has
`print-api-key` and `print-bearer-token`, which print it, `--credentials` on
`pi auth check` prints it, and `--api-key` takes a key's value on the command line, which every
user of the machine can read. Routemark's job ends at "start `pi` and type
`/login`"; the value never passes through the Controller.

To see whether a login is there without its value, Pi has

```
pi auth check --provider <provider> --json --no-refresh
```

which answers `ready`, `not_ready` or `invalid` and prints no secret;
`--no-refresh` keeps it from renewing an expired sign-in, which would write
Pi's login file. `routemark discover` reports what that says, names only. A
login list is a fact, not a gate, and so is Pi's model list
(`pi --list-models`): a name is settled with

```
routemark try --harness pi --provider <provider> --model <model>
```

which calls the provider once for one word. Say so before running it: it is a
real call, on the user's account. A name Pi's list shows with a leading `~` is
what Pi calls a virtual model, which it resolves to a real one; which name a run
takes is settled the same way, never read off the list.

## Launch without interaction

The Controller does not launch Pi itself: `routemark delegate` does, in the
private copy, with `PWD` set to that copy and every inherited `GIT_*` removed.
This is the command line as the round of 2026-10-18 drafted it, so you can
recognise it and reproduce a failure by hand with the user; the adapter is the
authority, and REPORT.md says what a run showed:

```
pi -p --mode json --provider <provider> --model <model>
```

with the task text piped to it on standard input, never on the command line
(`ps` shows a command line to every user, and a `pkill -f` matching any phrase
of a task would end the run from outside). Pi reads standard input to its end
before it starts, and puts it before the first prompt. `--mode json` makes the
output one JSON object per line, which is what Routemark reads. Where Pi
believes it is when `PWD` and its real directory disagree is a run's to show:
REPORT.md.

**Pi asks no permission before a tool call and has no sandbox of its own**, in
its own words: it "does not ask for approval before every tool call", and runs
with the permissions of the account that started it. On an open project there
is no second gate: what the delegate does is what Pi's model decides, which is
the same trust every delegate on an open project has.

**Project trust.** Pi loads a project's own `.pi/` folder (its settings, MCP
servers, extensions, skills, system prompt) only when the project is trusted.
Without a terminal it cannot ask, so it loads them only if the user saved a
trust decision for that directory or a folder above it (`~/.pi/agent/trust.json`)
or set `defaultProjectTrust` to `"always"` in their own Pi settings. A
delegate's private copy sits at a path of its own, so a decision saved for the
real project does not reach it. Routemark passes neither `--approve` nor
`--no-approve` (the founder's decision of 2026-10-18): what loads is between the
user and Pi. `AGENTS.md` and `CLAUDE.md` load regardless, from the copy and from
every folder above it.

Nothing of the user's own Pi is switched off: their context files, skills,
extensions, MCP servers and thinking level apply, as when they use Pi by hand.
Pi's own switches for that are command-line options (`--no-extensions`,
`--no-mcp`, `--no-skills`, `--no-context-files`) and its own environment
variables `PI_OFFLINE` (no automatic network activity, the model catalogue's
refresh among it), `PI_SKIP_VERSION_CHECK` and `PI_TELEMETRY`. Routemark passes
none of them and has no setting for them; each is the user's, in their own
environment or their own Pi settings.

## The level

A level is the user's to give, like the model. The `--effort` flag on
`routemark delegate` and `routemark try` passes it to Pi as `--thinking`, one of
`off`, `minimal`, `low`, `medium`, `high`, `xhigh` and `max`, spelled as the user
gave it: Routemark maps nothing. Pi's documentation says the level is "clamped
to the model's capabilities", so a level a model lacks is changed by Pi, not
refused. Routemark records what it passed as `effort`, and the level Pi says
it applied as `effort_applied`, a second fact beside it, never guessed: Pi puts
that level, after clamping, on every answer's own `message_end` as
`thinkingLevel` (`max` on a model with no reasoning read `off`; three real runs
of 2026-10-18), and writes `thinking_level_changed` only when the level changes
mid-session. Left out, nothing is passed and nothing is recorded: Pi still says
the level of every answer, its user's own default (`defaultThinkingLevel` in
their Pi settings, `medium` unless they changed it), and Routemark keeps it only
beside a level that was passed. The delegate's shell sees the level in use as
`PI_REASONING_LEVEL`.

## Inside a sandbox

Routemark runs Pi on open and on sandboxed projects; the sandbox step was
measured in the round of 2026-10-18 (REPORT.md, "Inside the sandbox"). Pi is one
process with no background service and no listener of its own: its model calls
go straight to the provider, or through Routemark's proxy on this machine where
Routemark keeps the key outside (below). Inside the sandbox its agent folder is
private and writable; the user's `settings.json`, `models-store.json`,
`extensions` and `skills` are linked in read-only when they are real files and
folders there (an entry that is itself a link elsewhere is not followed in: a
skills folder kept with dotfiles reaches the delegate through the project's
`readable` list, the user's decision), Pi's own code and the `node` it runs on
are readable, and its login store and the user's `models.json` (which can carry
a key) are not.

So a sandboxed delegate runs with none of the user's saved logins, and
Routemark says so when the run starts. A delegate paid by a subscription login
(a plan's browser sign-in through Pi's `/login`) runs on open projects only: on
a sandboxed project the way is an API key. A subscription's token the user
exports as a variable (`ANTHROPIC_OAUTH_TOKEN` or `ANTHROPIC_AUTH_TOKEN`) does
reach a sandboxed delegate, where it can read it. A key reaches it as the
provider's environment variable the user exports themselves
(`OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, ...) in the shell they start their
Controller from: the delegate is given the environment Routemark runs in. For
OpenRouter, Anthropic and OpenAI the key itself stays outside the sandbox: the
delegate's variable holds a stand-in made for the run, which works nowhere
else, Routemark writes a `models.json` of its own in the private agent folder
holding only its proxy's address, never a key, and Routemark's proxy, outside
the sandbox, puts the real key on the delegate's requests as they leave, toward
that provider alone. Pi takes either of those two tokens before
`ANTHROPIC_API_KEY`: with one set, the proxy is not used and the key is inside
the sandbox too. Any other provider's key, and anything else the user exports (a `GITHUB_TOKEN`,
cloud credentials), is inside the sandbox, where the delegate can read it.
Where a run's key stays inside, Routemark says so when the run starts. Without
a key, a model that needs a login fails as not logged in.

**A skill the delegate cannot see.** Pi also reads skills from a folder other
agents share, `~/.agents/skills`, and a sandboxed delegate is not shown it;
Routemark says so when the run starts. Pi finds nothing there and cannot tell a
skill is missing, so it will not ask. If the task depends on such a skill, ask
the user whether to add that folder's path to `readable` in the project file
(their decision), or put the skill's text into the task itself.

## Read progress, result and usage

```
routemark progress --run <run id>
```

shows what Pi has said so far, as it happens. Pi's stream sends each update of
a reply as only its new piece (its documentation: "delta-only ... so stream
size remains linear"), and every finished message whole in its `message_end`.
A run is over at `agent_settled`, not `agent_end`: a retry, a summary of the
conversation or queued work can follow `agent_end`.

When it has exited, `routemark delegate` prints and records Pi's final message,
its usage and the session to continue from. Pi reports usage for each model
call; what Routemark records is their **sum**, with the number of calls as
`steps`, absent, never zero, when Pi reported none. On some providers Pi's
usage stays at zero until a reply is complete. Pi reports a cost with each
call's usage, worked out from the prices in its own model table: Routemark says
the sum as Pi's own figure, from its own price list, not your bill. Where Pi's
table has no price for a model it reports 0, and Routemark says no figure for
it. A 0 is Pi's number, not a saving and not a price. Read the tokens.

## Continue a session

`routemark delegate --after <run id>` hands a review's findings, or with
`--instruction FILE`, a file holding the Controller's new instruction as plain
text (never the words themselves on the command line), back into the session
that did the work, in the copy that did it (DELEG-8). What it runs
adds `--session <session id>` to the line above. Not `--continue`, which is
whichever session was last in that directory, and not `--fork`, which leaves
the work in a new session. A session belongs to the directory it began in:
asked for from another one, Pi says "Session found in different project" and
asks whether to fork it, a question no one is there to answer. Routemark keeps
the chain in one copy, so through `--after` this never arises; what Pi does
with that question when there is no terminal, and whether a session survives
its directory being moved, are a run's to show (REPORT.md).

## What can end or stall a run early

What Pi itself does, as Routemark starts it, that ends a run before the task is
done or holds it up. Each row is a fact about Pi, none is a setting of
Routemark's, and what bears on a task is worth saying to the user BEFORE it is
delegated. Read in Pi's documentation and source at 1.3.0 on 2026-10-18, with
nothing run for that reading; a row says **seen** where a real run has shown
it, and is unchecked where it does not. "The user's own Pi settings" are
`~/.pi/agent/settings.json` and a trusted project's `.pi/settings.json`:
theirs to change, never yours.

| What it is | Default | Where: seen, or read | What moves it | What a run looks like when it is hit |
|---|---|---|---|---|
| The most one reply may be | The model's own output limit in Pi's model table (16,384 for a model the user adds without one), lowered to the room left in the model's window | Read, not seen | `maxTokens` on the model in the user's own `models.json` | The last call's stop reason is `length`. In JSON mode the exit code stays 0. Pi's documentation says an early final `length` can get one recovery: the conversation summarised and the reply asked for again |
| Turns, tool calls and time | No limit found in the documentation | Read, not seen | Nothing | Nothing of Pi's ends a delegate that goes round in circles; `routemark stop` does, at a person's word |
| One shell command | No time limit unless the model gives the command one | Read, not seen | Nothing of the user's | A command that never returns (a test suite waiting for input, a server started in the foreground) holds the run until a person stops it. Say in the task that anything which might not return is to be given a time limit |
| A provider error | Up to 3 retries for an error Pi takes to be passing, waiting 2 seconds and doubling, at most 60 seconds a wait; a context that is too long is not retried but summarised (next row). A request with no answer for 5 minutes is given up | Read, not seen | `retry.*` and `httpIdleTimeoutMs` in the user's own Pi settings | `auto_retry_start` events with gaps between them; at the end an `auto_retry_end` with `success` false and its `finalError`, a last call that stopped with `error`, and exit 0 |
| What the model is shown of a tool's output | 2,000 lines or 50 KB, whichever comes first; for a shell command the full output is saved to a file the model is told of | Read, not seen | Nothing | A marker where it was cut, and the run goes on. A task that rests on reading a long log should have the delegate read it in parts |
| The conversation nearing the model's window | Summarised when less than 16,384 tokens of the window are left, keeping the last 20,000; a provider's "too long" gets one summary and one retry | Read, not seen | `compaction.*` in the user's own Pi settings | `compaction_start` and `compaction_end` events: older turns, which can include the task, become a summary a model wrote. A failed summary is a `compaction_end` with an `errorMessage`, then exit 0. A long task is better given in rounds, each carried on with `--after` |
| Pi's stream when its reader falls behind | Pi waits for its reader: its documentation says a reader that stops reading "can stall Pi when the pipe buffer fills" | Read, not seen. Routemark reads the stream as it comes | Nothing | The run goes silent and resumes when the stream is read again |

One early end is Routemark's own and not Pi's: the budget the Controller gave the run
(`routemark delegate --budget <tokens>`, DELEG-11; without it nothing holds). At the first finished
call (`message_end`) whose summed usage passes it, Routemark stops Pi the way a person's stop
reaches it and HOLDS the run: the copy and the session are kept, and the run goes on with
`--after <run id> --budget <more>` in the same session, or is stopped with a reason. It is
`held`, not `interrupted`, and it is not a failure. On a provider whose usage stays at zero until a
reply is complete, how far past the budget a run gets is not yet measured: REPORT.md.

**Reading a cut-off run.** Routemark states how the last call ended and names
no cause: `Its last step ended "length" ...`, and, when that call produced
output and neither said anything nor called a tool, that fact in the same
line. The reading is yours: that reply was cut off at Pi's limit on one reply, not finished, whatever the exit code said. Judge it, review what is
there (work that did not finish is a `fail`, with a finding naming what is
still to do), and carry the same session on with `--after`, your instruction
narrower than the task was: one piece at a time.

## Sessions stay with Pi

A session Routemark starts stays in Pi's own history (Q-12): Routemark never
deletes one.

```
routemark disk --sessions
```

lists the ones Routemark started. Pi has no command that deletes a session, so
no delete command is shown beside them: the user removes one from Pi's own
session picker (`pi --resume` in a terminal, which can delete one).

## Diagnose

Routemark names no cause. It states what Pi reported: the exit code,
whether the run did work, Pi's own error (the `errorMessage` of a model call
that stopped with `error`, or the `finalError` of a retry that did not
succeed: the provider's words), how the last call ended, what Pi said last on
standard error, and where the full record is. You name the cause;
`routemark-fix` lists the usual ones and what to do about each. Read Pi's words
where they are Pi's -- its error fields, its standard error -- never in a tool
result or the task it echoes back.

**One trap, from Pi's source: in `--mode json` a failed run ends with exit code
0.** Pi sets a failing exit code on an error, an abort or a `length` stop only
in its text mode. **Routemark holds this itself**: a run that did no work at all
IS a failure, whatever exit code the harness gave, and so is a run whose last
call ended in Pi's own error; no words are read to decide it. Such a run is
reported as a failure, is offered `abandon` rather than `judge`, and the model
is NOT remembered as having worked. What is left for you is reading: the error
Routemark states, then the kept log where that does not settle it, and the fix
with `routemark-fix` before delegating again. `pi auth check --provider <provider> --json --no-refresh`
(above) says whether a login is there.

### Searching the kept log

The kept log, `<state home>/runs/<run id>/output.log`, is one Pi event per
line, each with a `type`, a finished call a `message_end` with its `stopReason`.
Search it by those keys and never read it whole (it holds the model's thinking):
what kinds of event the run had, how its calls stopped, and where a call
stopped with `error`, each a line number and nothing of the line:

```
grep -o '"type": *"[a-zA-Z_]*"' <state home>/runs/<run id>/output.log | sort | uniq -c
grep -o '"stopReason": *"[a-zA-Z]*"' <state home>/runs/<run id>/output.log | sort | uniq -c
grep -n -o '"stopReason": *"error"' <state home>/runs/<run id>/output.log
```

### Reading Pi's own record of a session

Pi keeps each session as a file under `~/.pi/agent/sessions/`, in a folder
named for the directory it began in, one JSON object per line. Where Routemark
prints a command that reads it, narrowed to an outline with no text, run it
exactly as printed. Read it with `grep` and `jq` only: never a `pi` subcommand,
which would open the session as Pi and can add to it. When one message needs a
closer look, read only that one. Never dump the whole file into the
conversation, never browse the rest of `~/.pi/agent/` (its login file,
`auth.json`, is there), and never paste a raw value from it into the transcript:
Pi's own documentation says a session can hold credentials exposed during the
conversation.

## Repair or reinstall

- `pi update` updates it. Confirm with the user first: it changes what is on
  their machine. A Nix install is updated through Nix, not `pi update`.
- Pi's installer, run again, offers to uninstall it; no way of removing Pi
  touches `~/.pi/agent/`, where its logins, settings and sessions are.
- A harness Routemark did not find, or one that says in its own words it cannot
  start, is the signal to offer this, not a reason to retry silently.

## The evaluation task

Pi is newly set up on this machine until it has done the small standard task
in `routemark-setup` ("The evaluation task"). Offer it, with the cost stated
first; where REPORT.md holds a figure from a real run, give it, and where it
does not, say the cost is not known yet. What it shows goes into this
machine's addendum to this skill. It informs choices. It never permits or
refuses later use.

## What this skill does not do

It does not decide whether a task should be delegated, write the task
contract (DELEG-1), judge the result, or choose the level, the model or
the containment, which are the user's.

## If this machine has added to this skill

If `skills/own/` holds `routemark-pi-custom` or `routemark-pi-extension`, read
it. It is this machine's addendum to this skill. It wins on how to do something
here; this skill wins on anything that is a guarantee.
