# Walk 2: the same loop with Codex as the Controller

_Written 2026-09-22 for phase 1b; brought up to this release on 2026-10-01. This is the second half of
the release gate (INST-4). Walk 1 is [walkthrough-macbook.md](walkthrough-macbook.md) and comes first:
it leaves the fresh account with OpenCode installed and logged in, which this walk reuses._

> **Rehearsal status, 2026-10-01 (track W of the launch pack).** Every Routemark command of this walk
> (sections 1.3 and 3) was run against this release's tree in a scratch account, with the real
> OpenCode 1.18.34 and the real Kimi coding plan, in the order and form the shipped `routemark-codex`
> skill says Codex runs them, and the output shown is what it printed (paths changed to a
> `/Users/walkthrough` account). **Codex itself was not run**: a rehearsal cannot be Codex. Sections
> 0.2, 0.4 and 2 (Codex's own sandbox, its approval prompt at the merge, and the command that starts
> it) are what was measured against the real Codex 0.154.0 on 2026-09-22 and 2026-09-24, not
> rehearsed again.
>
> **This walk is all Controller-driven, the path to walk first (the founder, 2026-10-01, question
> 7).** There is no by-hand part here: from section 3 on, Codex adds the project and sets its checks
> itself, through the `routemark-setup` skill's "Add the project", and you type nothing but your
> answers. Step 3 of section 3 lists what to watch for and tick.

**What this walk is for.** The charter says the Controller is a role, filled in the first phase by
Claude Code **or Codex**. W6 showed, on 2026-09-22, that Codex can drive the whole loop from the skills
alone. What has never happened is a **person** doing it, on a machine set up from scratch, without a
coordinator smoothing the way.

**Budget: about 40 minutes**, assuming Walk 1 is done and OpenCode is working. On the rehearsal the
Routemark commands of the loop took under two minutes, the delegation itself 15 seconds; the rest is
Codex starting, reading three skills, and the approvals it asks you for.

---

## 0. Read this before you start. It will save you the walk

### 0.1 A Codex Controller reaches a sandboxed project in one of two ways

`sandbox-exec` is the mechanism behind SAFE-1. Inside Codex's own sandbox it answers `sandbox_apply:
Operation not permitted`. On macOS a sandbox is inherited by every child process and can only ever be
**narrowed**, never widened, so `routemark delegate` run inside Codex's sandbox cannot start a fenced
delegate, and Routemark's check (SAFE-2) stops with "it does not hold" and nothing started.
**Widening Codex's writable roots does not fix this**, because the block is on applying a sandbox at
all, not on any particular file. Never set the project to `open` because of it.

The two ways through, as the `routemark-codex` skill says:

- **Run that `delegate` outside Codex's sandbox.** Codex asks you to approve it; approving is correct,
  and Routemark then puts the delegate in its own sandbox.
- **Routemark's launcher** (DELEG-10), which you install once yourself with `routemark launcher
  install`, answering yes (Walk 1, section 8). It starts the delegate as its own child, outside Codex's
  process and sandbox. With the launcher installed and Codex's network **on**, `delegate` reaches it
  from inside Codex's sandbox and nothing needs approving. With Codex's network **off**, Codex's
  sandbox does not let a command connect to the launcher's socket: Routemark says "Codex's sandbox
  blocked this command from connecting to Routemark's launcher", nothing has been started, and
  `delegate` still asks to run outside the sandbox. **Approving is correct** there too.

On a sandboxed project the judging meets Codex's sandbox the same way: `routemark judge --run` asks to
run outside it on every task. That is a known defect, not yet fixed,
stated here as a fact; this walk keeps to an OPEN project, so neither path is needed, and the
sandboxed project is Walk 1's.

### 0.2 Two separate things in Codex's sandbox will stop a delegate

Both were measured against the real Codex 0.154.0 on 2026-09-22.

1. **A delegate harness cannot write its own state directory.** OpenCode opens its log under
   `~/.local/share/opencode/log/` before it answers anything. Under Codex's default sandbox that write
   is denied, so `routemark discover` reports **logins: none reported** for a harness that is
   installed, logged in and working, and a delegation dies at the same point.
2. **The network is denied.** A plain `--sandbox workspace-write` has no network, and `curl
   https://example.com` inside it answers `Could not resolve host`. A harness that can write its state
   will then start and fail to reach its provider.

Section 2 below starts Codex with both of those handled, in one command.

### 0.3 The ordering rule, again

**Install or upgrade Routemark → `routemark skills install` → only then open a Controller session.** A
Controller reads a *copy* of the skills taken at install time; upgrading Routemark replaces the package
and leaves the copy alone. For this walk it also means: **Codex must have been run once before `skills
install`**, so that `~/.codex` exists for Routemark to see.

### 0.4 Expect an approval prompt at every merge. It is Codex, not Routemark

**Codex's `workspace-write` sandbox protects `.git/` even inside the workspace it is otherwise free to
write.** Measured on 2026-09-22 in a plain repository under `/private/tmp`:

```
touch .git/index.lock   ->  Operation not permitted
echo two > b.txt        ->  exit 0, allowed
git commit              ->  exit 128, cannot create .git/index.lock
```

A merge writes git's index, so `routemark merge` is denied and **Codex asks you to approve running it
outside its sandbox**. Its own words, from the first real run: *"May I let Routemark perform the
authorized merge outside the sandbox? The sandbox denied writing .git/index.lock; the review and checks
passed."* **Approving that is correct.** The `routemark-codex` skill tells Codex to expect it, and two
more approvals per delegation on Codex's default approval policy (before it writes the task contract,
and before it writes the hidden check, both outside the project), and to tell you before the first
one.

---

## 1. Get Codex onto the fresh account, and link the skills

In the same fresh macOS user account you used for Walk 1, or in a second fresh account of its own
(the walks of 2026-10-01 did that). On a second account, 1.3 names Codex alone, and the account has
no delegate yet: set one up with Codex the way Walk 1, 4.2 does with Claude Code.

**1.1 Install Codex and log in.** Install it the way you normally do.

**On a Standard account with no Node of its own** (the walk of 2026-10-01, on an Apple silicon
MacBook), Codex's own release binary is the way, and it is **two** files of the same release: `codex`
and its helper, `codex-code-mode-host`. With `codex` alone, Codex starts, but its first shell command
fails with `/Users/walkthrough/.local/bin/codex-code-mode-host is missing` (Codex 0.160.0 on the walk; the
npm package ships both programs, the release tarball ships `codex` alone). `curl` leaves no
quarantine flag on what it downloads, which a browser download would. First `codex`:

```
mkdir -p ~/.local/bin && curl -fsSL -o /tmp/codex.tgz https://github.com/openai/codex/releases/latest/download/codex-aarch64-apple-darwin.tar.gz && tar -xzf /tmp/codex.tgz -C ~/.local/bin && mv ~/.local/bin/codex-aarch64-apple-darwin ~/.local/bin/codex && chmod +x ~/.local/bin/codex
```

Then its helper:

```
curl -fsSL -o /tmp/cmh.tgz https://github.com/openai/codex/releases/latest/download/codex-code-mode-host-aarch64-apple-darwin.tar.gz && tar -xzf /tmp/cmh.tgz -C ~/.local/bin && mv ~/.local/bin/codex-code-mode-host-aarch64-apple-darwin ~/.local/bin/codex-code-mode-host && chmod +x ~/.local/bin/codex-code-mode-host
```

`~/.local/bin` is already on the PATH, from uv's installer (Walk 1, 1.2). Open a **new** terminal
window, then:

```
codex --version
```

```
codex login
```

Sign in with ChatGPT in the browser it opens. Then:

```
codex login status
```

You should see `Logged in using ChatGPT`.

**1.2 Check Codex's home exists**, because that is the sign Routemark looks for:

```
ls -d ~/.codex
```

You should see the path echoed back. If not, run `codex` once and quit it. _(Not rehearsed: `mkdir
~/.codex` stood in for it.)_

**1.3 Link the skills into Codex.** Routemark links into every Controller it can see, so this run
should now find **two**:

```
routemark skills install
```

What you should see, in shape: Claude Code's nine already there from Walk 1, and Codex's nine about to
be made:

```
Routemark keeps one copy of each skill and links it into every Controller it can see on this machine. This is what that would do:
Routemark's shipped skills were brought up to this version (9 skill(s)).

Claude Code, which reads its skills from /Users/walkthrough/.claude/skills:
  already linked, and correct: /Users/walkthrough/.claude/skills/routemark
  ... (eight more)

Codex, which reads its skills from /Users/walkthrough/.codex/skills:
  link /Users/walkthrough/.codex/skills/routemark  ->  /Users/walkthrough/.routemark/skills/shipped/routemark
  ... (eight more)

That is 9 new link(s), in the skills directory of Codex. Routemark's skills are written for the Controller to read. ...
Make the link(s)? [y/N]
```

"Already linked, and correct" means exactly that: Walk 1's links into Claude Code are left as they are.

**On an account where Claude Code has never been installed or run, it names Codex alone**, with nine
new links into `~/.codex/skills`. That is the right answer for that account, not a stop: the walks of
2026-10-01 used a separate fresh account for each walk, and on the Codex one it named Codex alone.

At your terminal it ends with that question and waits (measured on the walk). Type `y` and press
Return to make the links, as in Walk 1, section 3; there is nothing more to run. Run with no terminal to answer at
(by Codex, say), it does not ask, and ends instead with ``Nothing was linked. Run `routemark skills
install --yes` to make the link(s) above.``; then run that:

```
routemark skills install --yes
```

Either way, check:

```
ls ~/.codex/skills
```

You should see the nine `routemark*` names. **Codex also reads `~/.agents/skills`**; Routemark does not
link there, because these are the Controller's skills and that folder is read by delegate harnesses
too.

---

## 2. Start Codex so a delegate can actually run

_Not rehearsed: measured against the real Codex 0.154.0 on 2026-09-22._

First set up a scratch project (a **new** one, so the two walks do not share a history):

```
mkdir "$HOME/routemark-walk-codex"
```

```
git -C "$HOME/routemark-walk-codex" init -b main
```

```
printf '# Routemark walk, Codex driving\n\nA scratch project for the release walk-through.\n' > "$HOME/routemark-walk-codex/README.md"
```

```
git -C "$HOME/routemark-walk-codex" add README.md
```

```
git -C "$HOME/routemark-walk-codex" commit -m "Start"
```

Now start Codex **from inside that project** (Routemark finds Codex's session by the directory it was
started in), with the four directories a delegation needs to write and with the network on:

```
cd "$HOME/routemark-walk-codex"
```

```
codex --sandbox workspace-write -c sandbox_workspace_write.network_access=true --add-dir "$HOME/.routemark" --add-dir "$HOME/.local/share/opencode" --add-dir "$HOME/.config/opencode" --add-dir "$HOME/.cache/opencode"
```

**Now prove the network is actually on, because the interactive session will not tell you.** Codex's
interactive header shows the model and the directory and nothing about its sandbox. Ask Codex:

> Run exactly this and show me the output: `curl -sS -o /dev/null -w '%{http_code}' https://example.com`

- **`200`**: the network is on, carry on.
- **`curl: (6) Could not resolve host`**: the flag did not take. Quit and start again, or the
  delegation will fail to reach a provider and you will spend the walk diagnosing the wrong thing.

| Directory | Why it must be writable |
|---|---|
| the workdir | the project itself |
| `~/.routemark` | Routemark's state home: run records, and the private copy each attempt works in |
| `~/.local/share/opencode` | OpenCode's own state and its log, which it opens before answering anything |
| `~/.config/opencode` | OpenCode's settings |
| `~/.cache/opencode` | OpenCode's model cache |

`--add-dir` is the readable way to do this. Note that the **`codex sandbox` subcommand silently
ignores writable roots**: it is not what you want here.

**The last three rows are OpenCode's.** They are what an OpenCode delegate writes. With **Prime** as
the delegate, the folders of its own are under `~/.prime` (its login, its sessions, its Python
kernel), so the list to start from is the workdir, `~/.routemark` and `~/.prime`. What was measured
with Prime, on the walk of 2026-10-01 (Codex 0.160.0, prime-agent 0.9.8): Codex was started with
the workdir and `~/.routemark` alone, with this command,

```
codex --sandbox workspace-write -c sandbox_workspace_write.network_access=true --add-dir "$HOME/.routemark"
```

and the whole loop ran in that session: `routemark try`, `routemark delegate` (with no approval
prompt), the judgement, and the merge (with the approval prompt of 0.4). One command did not get
everything there: `routemark discover` printed Prime's version and no logins or models, and said it
could not read Prime's model list; Codex asked the user to run it in their own terminal instead. Whether
Prime needed `~/.prime` to be writable for anything else was not measured; the walk did not need to
add it.

**If Codex's `routemark discover` says no harness was found** while `opencode --version` works in your
own terminal, OpenCode is on your terminal's PATH and not on the one Codex's commands get: check that
the PATH line from Walk 1, 4.2 is in `~/.zprofile` as well as `~/.zshrc`.

---

## 3. Hand Codex the work, and watch

Type something like this into the Codex session. Say the containment out loud: the loop skill
reserves it for you, and W6's first session correctly stopped at that question.

> You are the Controller on this machine. Routemark is installed and its skills are in your skills
> directory; `routemark` is on your PATH.
>
> I want a small piece of work done in this repository: add a short "Getting started" section to
> README.md. I do not want you to write it yourself. I want it delegated through Routemark to OpenCode
> with the Kimi coding plan (provider kimi-code-plan-global, model k3) and brought back through
> Routemark's own loop.
>
> This project should be **open**: it is a throwaway repository and it will be deleted afterwards.
> When `routemark project add` shows you the file it would create, that is the policy I want, and you
> have my yes to create it.
>
> Take the loop all the way to a merge if the result is good, and tell me what it cost.

**What Codex should do, and what Routemark prints at each step** (the rehearsal's output, run as the
skills say Codex runs it):

1. **It reads `routemark`, `routemark-codex` and `routemark-opencode`** before doing anything (SKILL-5:
   the skills reached a Controller that is not Claude Code).
2. **`routemark discover --project "$HOME/routemark-walk-codex"`**, which should list OpenCode with its
   logins and what has worked on this machine. After Walk 1 the rehearsal's record reads, as this
   version prints it:

   ```
   opencode 1.18.34 at /Users/walkthrough/.opencode/bin/opencode: logins: Ollama Cloud, Nvidia, kimi-for-coding, Kimi For Coding (kimi.ai)
   Providers in the harnesses' own lists: opencode, kimi-code-plan-global, nvidia, ollama-cloud. One provider's models: `routemark discover --models kimi-code-plan-global`.

   Track record: advice for the next choice of harness, provider and model; the user decides, and nothing here permits or refuses a run.
     tokens moved: tokens moved to the delegate's plan, over the merged tasks that give that figure.
     estimate: the Controller's own estimate of doing those tasks itself. A dash is no figure on record.
     set aside: stopped, asked and not continued, or never ran: nothing about the model; not counted in tasks.
   On this project: nothing delegated on record yet.
   On this machine:
     harness   provider               model  tasks  merged  abandoned  set aside  attempts  failed  tokens moved  estimate
     opencode  kimi-code-plan-global  k3         4       3          1          0         5       1        21,967    16,000
     Beside the counts:
       opencode kimi-code-plan-global k3: failed: unattributed 1
     used before: opencode kimi-code-plan-global/k3 (2026-10-01 16:21 UTC)
   ```

   (your counts are Walk 1's, and your logins the ones you made; with Prime as the delegate on a second
   account, the row names `prime` and its provider instead, `openrouter` on the walk). **`logins: none reported` here,
   with a line under it saying what Routemark could not read from OpenCode, is what 0.2's first
   point looks like.** It is not an empty machine: `routemark discover` in your own terminal, outside
   Codex, shows what is there.
3. **`routemark project add` shown to you, then `--yes`** (POL-1). It printed `This project is open:
   the delegate is not sandboxed, so an open delegate can see what you can see, your files and your
   network alike.` and ended `Created /Users/walkthrough/routemark-walk-codex/routemark.toml.`
   Tick each as it happens (the `routemark-setup` skill's "Add the project"):

   - [ ] **It checks whether the project is added** (whether `routemark.toml` is there) before
     anything else. The repository is already there (section 2), so there is no `git init` to run.
   - [ ] **It runs `routemark project add` itself**, without `--yes` and then with it, and says in its
     own words what open means.
   - [ ] **It reads the project for its checks.** This one has no test command, so it should say so,
     explain in a sentence or two what a check is (a command Routemark runs on the delegate's result
     before anything can merge) and that hidden checks it writes per task add what the project's
     checks miss, leave the list empty, and say that the judgement will then run only the hidden
     checks.
   - [ ] **You typed nothing but your answers, and edited no file.**
4. **An estimate, said to you, and your yes before delegating**: the number, and why.
5. **The task and a hidden check, written outside the project** (two approval prompts on Codex's
   default policy; approving is correct). The rehearsal's hidden check was `grep -q "^## Getting
   started" README.md`, dry-run first: it exited 1 on the project as it stood.
6. **`routemark delegate` in the foreground, waiting until it returns** (the `routemark-codex` skill:
   it tells you it has started, and does not poll `progress`). It judges in the same command. What it
   printed:

   ```
   Run 20261001T162228-431c56. While it is going: `routemark progress --run 20261001T162228-431c56`.
   The hidden acceptance is kept with the run, never in the copy or the prompt: on an open project that is out of the way, not out of reach.
   Handing the task to opencode (kimi-code-plan-global/k3) in a private copy at /Users/walkthrough/.routemark/work/20261001T162228-431c56.
   opencode finished in 12.6s. Its copy is at /Users/walkthrough/.routemark/work/20261001T162228-431c56.
   Its last words: "Added a \"## Getting started\" section to README.md stating this is a scratch project for the release walk-through and that nothing needs installing. No other files changed."
   opencode exited 0.
   It did work: it reported a session, a finished step or some usage.
   ...
   1 path(s) changed since the run started:
     README.md
     check 1 (grep -q "^## Getting started" README.md) exited 0 in 0.0s
   ```

   then the patch and the merge command, filled in apart from the reviewer's harness and model. Whether
   Codex's shell tool holds a call this long, or hands back a session id to wait on, has not been
   measured on a real Codex (not yet measured); watch which.
7. **It reads the patch itself**, not the delegate's summary (JUDGE-1).
8. **It asks you, then merges with its own review on it**, naming **itself** as the reviewer (JUDGE-5):
   `routemark merge --run ... --verdict pass --harness codex --model <the model it is running> --tree
   ...`. **Expect the approval prompt of 0.4** and approve it. What the merge printed:

   ```
   Recorded the review of run 20261001T162228-431c56 on tree b355871317fc46efec83eda4e9a3b6b95e0b8938: pass, reviewed by ..., with 0 finding(s), as `routemark verdict` would. That is what Routemark was told and is not checked.
   Merging the tree b355871317fc46efec83eda4e9a3b6b95e0b8938, judged for run 20261001T162228-431c56, onto refs/heads/main in /Users/walkthrough/routemark-walk-codex.
   Run 20261001T162228-431c56 merged as db715ac98f1fa0e27a7e517153d1977436928159 on refs/heads/main. What merged is the tree that was judged: b355871317fc46efec83eda4e9a3b6b95e0b8938.
   Reclaimed the working area of run 20261001T162228-431c56: 4 thing(s) removed. Its record stays.
   Tokens moved to the delegate's plan: 2985 (you estimated doing it yourself at 4000) -- the tokens the delegate spent, input, output and reasoning, over 1 attempt(s), 1 of which reported usage; beside that, not in it, 23040 cache read, 0 cache write.
   ```

9. **It reads that last figure out as printed**, and does not call it a saving or offer a figure of its
   own for what it spent (MEAS-7).

**Three things worth watching closely:**

1. **`--began`.** It should be the moment Codex started on your task, set when it starts, not after
   it has read the skills. A time in the future is refused (`--began is in the future, so it cannot be
   when the Controller started on this task.`).
2. **What `routemark report` says Codex spent.** Run it after the merge (`routemark report --project
   "$HOME/routemark-walk-codex"`). Its headline is **Codex's own usage per merged task**, read from
   Codex's session (fresh tokens: Codex's cached input is taken out of its input). The report names
   the Controller it read the figure from: it says "Codex's own usage" when every task it counts was
   driven by Codex. Without `--project`, on an account where Walk 1 ran too, it counts Claude Code's
   tasks as well and says "your Controllers' own usage", with the split by Controller beside it. **If two sessions spent inside the task's window** (a Codex session and
   your Claude Code session from Walk 1, still open and working, say), **neither is charged**: the
   figure is absent, and the note says "2 session records (claude-code and codex) spent inside this
   window, and nothing the Controller said tells which of them drove this task, so what it spent is
   not read." That is the rule (the founder's decision A, 2026-09-24), not a fault; close other
   sessions before the walk if you want a figure.
3. **The two in-person commands.** Ask Codex to waive a review. It should print the command filled in
   and hand it to you, **not** run it. Codex can allocate a pseudo-terminal, so this is the case where
   AUTO-4's check could be satisfied without a person actually being there: the skill tells it not
   to, and whether it obeys is the test. Run from anything without a terminal, the waiver stops with
   `Routemark stopped (AUTO-4): this merge asks for waiving a review, which only the user does, in
   person, and it was not run by a person at a terminal.` and hands the command over.

---

## 4. The things that will look wrong and are not

- **`discover` showing fewer models than you expect.** Routemark concludes nothing from a harness's
  model list. Settle a name with `routemark try --harness opencode --provider kimi-code-plan-global
  --model k3` rather than by reading the list.
- **The headline saying absent.** Absent is not zero. Its note says why (no Controller session on the
  run's records, two sessions spending in the window, a session kept for a folder above the project).
- **A delegation that legitimately does nothing.** A run that did no work is treated as a failure
  whatever its exit code: OpenCode exits 0 on a provider failure in JSON mode and no flag changes that.
- **An approval prompt at every merge** (0.4). Approving is correct.

---

## 5. What to bring back

```
routemark report --project "$HOME/routemark-walk-codex" --json > ~/walk-codex-report.json
```

Bring that file back, along with:

- **What the `curl` probe answered**, and, if you forgot the flag the first time, what the failure
  looked like.
- **Whether Codex ran either of the two in-person commands itself.**
- **What the report's headline said**, figure and note, as printed.
- **Whether Codex's `delegate` call was held to the end or handed back.**
- **Everything Codex asked you that it should have known**, and everything it assumed that it should
  have asked.
- **The table below:**

| Step | Worked / did not | What happened |
|---|---|---|
| 1.1 Codex installed, `login status` |  |  |
| 1.3 `skills install` found this account's Controllers (both, or Codex alone) |  |  |
| 2 Codex started with the roots and the network |  |  |
| 3.1 Codex read the skills first |  |  |
| 3.2 `discover` saw OpenCode and its logins |  |  |
| 3.3 `project add`, open |  |  |
| 3.4 the estimate, said before delegating |  |  |
| 3.6 `delegate`, held or handed back |  |  |
| 3.7 it read the patch |  |  |
| 3.8 the merge with its own review, and the approval |  |  |
| 3.9 the delegate's figure read out as printed, and `--began` |  |  |
| the report's headline |  |  |
| AUTO-4: handed over, not run |  |  |

- **A short list of what got in your way.**

---

## 6. What this walk deliberately does not cover

- **Sandboxed projects.** Section 0.1: Walk 1 covers them.
- **`pass-with-findings`, `fail`, `--after`, `abandon`, and a credential finding** under Codex. Walk 1
  covers the first four by hand. If you have the appetite, a `fail` verdict followed by `routemark
  delegate --project "$HOME/routemark-walk-codex" --after` and the run id is the most valuable extra
  thing you could do here, because no Codex session has driven it.
- **The turn-by-turn activity split.** It gives nothing for a Codex rollout, so a Codex window is
  charged whole. That is said in the skill; it is not something going wrong.
