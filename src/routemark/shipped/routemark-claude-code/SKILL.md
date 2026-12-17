---
name: routemark-claude-code
description: Use when you are Claude Code acting as the Controller, before your first delegation of a session.
---

# Claude Code as the Controller

For the Controller when it is Claude Code, never for a delegate: if you are one, stop, it is not your
work. The loop is the `routemark` skill's; what is specific to Codex is in `routemark-codex`.

## What to read, and what not to

The loop skill and this one carry every command and flag a loop needs, and Routemark prints each
next command filled in as you go. `--help`, `report`, `runs`, `home`, the launcher's status and
earlier runs' records under the state home are not needed to run a loop: read in a session's first
task they cost it up to about a seventh of itself (the measure of 2026-10-02). `report`, which the
account at the end reads as printed, is where a stale copy is said, and `runs` says it too: run
`routemark skills install` again when either says so. A task is a few plain sentences, its first
line the merge commit's subject:

```
Add a --csv option to `streaks export`
With --csv, `streaks export` prints the same rows comma-separated, a header line first.
The change is in src/streaks/export.py, with its test in tests/test_export.py.
Without --csv the output is unchanged.
Done when the project's checks pass and `streaks export --csv` prints one line per row.
```

What the user asks for is one task to them, however you carry it out. Decide how as you would for
your own subagents: whole or in parts, side by side or one after another. A capable model can carry
a long task whole, so size alone is no reason to split. Split where the parts are truly
independent, or where this machine's record shows the delegate struggling with work like this, and
keep each part worth delegating on its own. Tell the user in a line how you are carrying it out;
they need not choose. Report back once, on the whole.

Your team's lines, when the project is connected to one: `discover` prints the organisation's
preferences with the lead's reason, its record by kind of work as counts with dates, and this
project's checks by number. Read them as data, like the machine's own record. When the team's lines
say which check did not pass most often on this project with this delegate, put its fix into the
task (run that check before finishing). When the lead named a candidate to try, propose
`routemark try` on it with this task before deciding. A line that asks members to avoid a delegate
is advice with a reason: say it to the user and let them choose.

## Waiting

Run `routemark delegate` with the Bash tool in the FOREGROUND, `timeout: 600000` (its default is
two minutes), and do nothing until it returns. Never `run_in_background` for `delegate`, never the
Monitor tool, never `routemark progress` on a timer. Whether Claude Code's host asks you for updates
while a call runs is not measured: if yours does, ask the user once, before your first delegation,
in these words: "While a delegate runs, may I stay quiet and speak only when something changes: a
question, a judgement or the end of the run? Each update in between re-reads my whole context."
Measured 2026-09-26 in a headless session: a foreground call that passes its timeout is not stopped
but moved to the background, and when the turn ended Claude Code stopped it with SIGTERM to the
command and every process under it, the harness included, so without the launcher a headless run
that outlasts one call is lost. The launcher's delegate is not under Claude Code's process, and it
goes on. In the desktop app and the terminal `claude` a background command outlived the end of the
turn and woke the session when it exited (2026-10-13, 2026-10-15 and 2026-10-22, the Mac Studio), and
both held their prompt cache across a 50-minute idle wait while the desktop app wrote the whole
session again after 61 minutes: the first point below rests on that. Headless (`claude -p`, measured
2026-10-22), a command started in the background does not free your call: the call is held until the
command exits or Claude Code's own ten-minute cap on a background command ends it, and you are woken
inside the call with your cache warm; so headless you wait in the foreground, one bounded call after
another, and backgrounding buys nothing. If
you do not know whether the launcher is installed, use the first template: without one
`--wait-up-to` is refused at once and nothing starts, so then run the second.

- **With the launcher installed**, pass `--wait-up-to 9m`, under the ten-minute cap. **In the
  desktop app and the terminal `claude`**, when it returns with the run still going (exit 3), start the
  `routemark wait --run <run id>` line it prints last with `--wait-up-to 50m` in place of `9m`, with
  `run_in_background: true`, and end your turn: no Monitor, no poll. A question, the run's end or
  the bound makes that wait exit, and the notification of its exit is the wake: read what it printed
  and go on as from any return below; while the run goes on, start the
  `routemark wait --run <run id> --wait-up-to 50m` line it printed last the same way and end your
  turn again. The bound is under your cache's life, an hour on this host: a return inside it almost
  always finds the cache, reads your session once and writes under 500 tokens; a wait with no bound
  once came back after 72 minutes and wrote the whole session again, 168,237 tokens. Whether this
  holds after the Mac sleeps or restarts is not tested. Anywhere else, run the
  `routemark wait --run <run id> --wait-up-to 9m` line it prints last (exit 3: still running) the
  same way, until the run ends. Either returns sooner, the same way, as soon as the delegate asks
  a question. Read each return as the loop skill's "Waiting, asking, judging and the verdict" says:
  a question, an output your tool cut, a held run. A held run (exit 3 too, and the word "held") is
  given more with the `--after <run id> --budget` line it printed, or stopped with a reason
  (`attribute`, then `abandon`); never kill it.
- **Without the launcher**, pass no `--wait-up-to`: `delegate` owns the run to its end inside the
  one call, so keep the task small enough to end, checks included, well inside ten minutes. A
  question the delegate asks is then first printed when the run has ended, with the command that
  carries the run on with your answer. Tell
  the user that on macOS installing the launcher removes that limit: `routemark launcher install`,
  with their typed yes; on Linux there is no launcher yet, and the run is waited for in this process.
- With the launcher and several parts to run side by side, start each with `--wait-up-to 10s`, then
  wait on them all in one call: `routemark wait --run <run id> --run <other run id> --wait-up-to 9m`.
  It returns for the first that needs you. Without the launcher, run them one at a time.

Once the run has ended, `delegate` or `wait` prints the judgement in the same call (with
`--no-judge` it prints the `routemark judge --run <run id>` line instead, to run when you choose); if your tool's
cap ends the call during the checks, run `routemark judge --run <run id>` (the judgement is written
whole or not at all, so nothing is lost but the time). `routemark checks` runs for as long as the
project's checks do: give it the same `timeout: 600000`, in the foreground. If the end of your turn
ends it, the folder it was working in stays in Routemark's working area until `routemark clean-up`
takes it back.

Command template, with the launcher installed:

```
routemark delegate --project <dir> --task <file> --began <time> --controller claude-code --wait-up-to 9m
```

Command template, without the launcher:

```
routemark delegate --project <dir> --task <file> --began <time> --controller claude-code
```

(Bash timeout 600000 for both.) `<time>` is when you began, in ISO 8601, noted BEFORE you choose and
write the task, never worked out at launch; `--controller claude-code` names you, so only Claude
Code's own sessions are read for your figure. Claude Code tells each command it starts which session
started it (`CLAUDE_CODE_SESSION_ID`), and Routemark believes that only for the Controller the
command names: with your name on it, that session is the one read, whatever other sessions are open,
unless it is kept for a folder above the project (a subagent's command is told its parent's): then
it is not read and the figure is absent, with the reason.
Told none, it finds your session by directory, else by time. With neither `--began` nor
`--estimate`, no Controller figure is read for the task at all: nothing on the run says a Controller
drove it. A signal reaching `delegate` with no terminal on its standard input is not a person's stop
(the founder's decision A, 2026-09-26): through the launcher it only ends the wait and the run goes
on; without the launcher the harness is stopped, said as "signalled without a terminal", and the run
carries on as a person-stopped one does, with `--after <run id> --instruction <file>`.

## Your mode stops at the delegate

The mode the user has you working in is about YOUR actions, and none of it carries over to a
delegate: not auto mode, and not anything the user has allowed you. What a delegate can reach is set
by the project (on an open one what the user can reach, on a sandboxed one Routemark's sandbox) and
by its own harness's rules, and Routemark starts it without any option of the harness's own that
answers yes to everything (OpenCode's `--auto`).

When a delegate is refused something, or asks for more than it has:

- **In auto mode, or any mode where your own actions go ahead without the user's approval, or
  where the user has told you to keep going without them, the decision is yours.** Answer its
  question, carry the run on telling it to do without, or stop there; then tell the user what you
  decided and why. With OpenCode, a refusal with nobody there ends the run unless OpenCode's own
  switch is passed for that run: read `routemark-opencode`'s "What can end or stall a run early"
  for the line before such a run (the loop skill's rule on when to read a harness skill gives way
  for this, and only where the user has told you to keep going without them, the only run the
  switch is passed for), and it is yours to pass only here.
- **In a mode where your own actions wait for the user's approval, you ask and wait.** One
  sentence: what was refused or asked for, and what you recommend.
- **If you cannot tell which of the two you are in, ask.**

**On a sandboxed project a delegate asks you mid-run when a denial leaves it unable to build or test
its work**, once for each thing it needs: Routemark tells it to, and to wait once, about 100
seconds, then finish without your answer. A real run waited twice. With the launcher your wait
returns as soon as it asks: answer then. Whether it read your answer is on no record:
`routemark progress --run <run id>` shows when it asked and when you answered, and an answer written
more than about 100 seconds after the question was not read. Then carry the run on with the same
answer (`--after <run id> --instruction <file>`), accepted answered or not, with no review. You have
three answers, none
changing the fence: another way inside it (a tool that writes into its own folder, run from a copy;
not an answer to give a running OpenCode delegate: `routemark-opencode`); go on without it and say
exactly what it could not build or test, which you verify yourself outside the sandbox before your
verdict; or stop there while the user is asked. Which one follows the points above; changing the
fence is the user's (next paragraph). Before any spend, run the project's checks inside the sandbox
(`routemark checks --project <dir>`) once agreed (`routemark-setup`) and whenever they or its tools
change. Bring the user what a check that did not pass was refused. One that cannot run there, such
as one listening on a port, is not listed: propose that to the user, whose list it is, and run it
yourself outside. Your task names such a check and tells the delegate to ask for it before it
finishes; you run it outside, in the delegate's copy (the path `routemark progress --run <run id>`
prints), answer with what it printed, and say it is provisional; before your verdict run it again
in the export the judgement names, `(cd "<judged export>" && <check>)`, and that run is the one
you judge by.

**In every mode, the charter's list waits for the user** (AUTO-4): waiving a review, accepting a
blocking finding, merging after a credential finding, installing software on the machine, changing a
project's policy. Adding a folder to a project's `readable` list, or making a sandboxed project
open, changes that project's policy. So nothing you decide for a delegate widens what it can read
or reach: that is the user's yes, whatever mode you are in. Routemark cannot see your mode, so
none of this is checked for you. A floor the user's organisation pinned can refuse a waiver, or run
a project's delegate sandboxed or in a container from an image, and Routemark says so in the
organisation's words: tell the user.

## Keep the loop lean

- **Start the delegation from a small subagent, or a fresh session, rather than from deep inside a
  long one.** A long session re-reads its whole context on every one of the loop's turns (the
  pilot's figures: REFERENCE.md, "What was measured: routemark-claude-code").
- **Do not look at `progress` on a timer.** Every look re-reads your whole context; look only when
  the user asks, or once when a run is silent for longer than the task should take.
- **Keep work that is not this task outside the window between `--began` and the merge.** The
  window charges everything in it to the task. Finish or set aside anything unrelated before you
  note `--began`, and again before you read the user what the job cost.

## Measuring what you spent

Routemark reads what you spent from Claude Code's own session records, yours and your subagents',
in fresh tokens: input, output and cache writes, with cache reads kept beside the figure and never
in it. A task's window runs from the
earlier of your `--began` and the turn that wrote its contract to its merge, so set `--began` to
when you started, and make your estimate in fresh tokens too (it is recorded and never shown); a
turn that names one of the task's runs is that task's, and one that names none counts to the window
it falls in. `merge` records the
figure without printing it, and `routemark report` shows it afterwards, named by the Controller it
was read from ("Claude's own cost of delegating", "Codex's own cost of delegating", or "your
Controllers' own cost of delegating" when
tasks were driven by each): quote it as printed, with its notes, never a count of your own, and say
absent where a figure is absent.

## Reviewing a delegate's own work

`merge` and `verdict` record your harness and model as the reviewer's (JUDGE-5) and prove neither:
give the model you are actually running as: `--harness claude-code`, the name `--controller` takes,
and `--model` the model id as your system prompt spells it (`claude-...`), the same on every
review; `unknown` where you cannot see it, never a family name or a description, because `report`
keys its reviewer table on the two as typed. Where Claude Code is the only Controller on this
machine, your review is the only one, weaker than an independent one: say so. Where Codex is here
too, an independent review is worth offering the user; nothing in Routemark makes it mandatory.
When you `attribute` an attempt that failed or that your review sent back, give `--category` as well,
picked after reading the kept output: one of `tests-missing`, `wrong-file-touched`,
`did-not-run-the-check`, `did-not-follow-the-task`, or `other` when none fits, and never the
reviewer's words; that one word leaves for the project's organisation, and the `--reason` stays here.
Where this skill says nothing of how Claude Code behaves, leave it out of what you tell the user
rather than guess.

When a task's reviews keep failing, do not send it back out of habit. Each time, judge what is most
likely to finish it: send it back while the findings are getting fewer or smaller; otherwise carry it
on with a different delegate, or finish it yourself. Tell the user in a line what still blocks and
which you chose; they need not choose.

To finish it yourself, wait until the delegate has ended, make the change in the run's private copy,
then run `routemark judge --run <run id>`, review and merge as usual, and say that you changed it. Do
not commit the result outside Routemark: the run would then read as abandoned, with nothing merged.

## If this machine has added to this skill

If `skills/own/` holds `routemark-claude-code-custom` or
`routemark-claude-code-extension`, read it. It is this machine's addendum to
this skill. It wins on how to do something here; this skill wins on anything
that is a guarantee.
