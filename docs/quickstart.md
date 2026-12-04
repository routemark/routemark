# Quickstart: your first delegation

## The short way: ask your Controller

Open Claude Code or Codex in the folder you want to use Routemark in, and paste
this:

> Help me install Routemark and use it in this folder. Install it with
> `uv tool install routemark`; if `uv` is not on this machine, ask me before you
> install it. Run `routemark skills install` and show me what it would link;
> link it when I say yes. Then read two of its skills,
> routemark-setup and routemark: `routemark home` prints Routemark's folder, and
> both are in `skills/shipped/` under it. Follow the setup skill to set up a
> delegate and add this folder as a project. Run every command yourself and tell
> me what it printed. Ask me only the real choices, and ask before you install
> anything else.

It does the work of sections 1 to 4 below for you, on your folder rather than a
scratch one; then ask it for a first task, as section 8 says. What stays yours, in person: logging in to
the delegate's harness in your own terminal (section 3), and on a Mac, typing yes to
`routemark launcher install` yourself if you want the launcher. It is optional:
what it changes is in the table at routemark.ai/docs.html#launcher. Later, if they come up, waiving a review and clearing a
credential finding are yours too: your Controller hands you those commands.

The session you paste this into was open before the skills were linked, so it
may not list them: that is why the request names the files. A new session finds
them. Codex may ask your approval for some steps, the install among them,
because they reach outside its own sandbox; approving is correct.

The rest of this page is the same path by hand, every command visible.

## The long way, by hand

For a Mac or a Linux machine with Claude Code or Codex on it and nothing else
(on Linux, open and image projects: the sandbox is macOS today, and an image
project runs wherever `docker` answers, measured for real on macOS only). It takes a few minutes
of commands, plus installing a delegate, logging in to it, and the delegate's own
time on the task. Every command below is
complete: paste it as it stands. The commands name Pi and the Kimi coding
plan; with another harness, provider or model, put your own names in the three
flags, as section 3 says. Where a value is only known on the day (a run id, a
tree), the step before prints it and you carry it in a shell variable.

## 1. What you need first

Your Controller (Claude Code or Codex), installed and **run once**: running it is
what creates `~/.claude` or `~/.codex`, and that is how Routemark finds it. Then
git, and `uv`:

```
git --version
```

If that offers to install the command line tools, let it. On Linux, if `git` or
`curl` is not found, install it with your system's package manager (on Debian or
Ubuntu: `sudo apt-get update`, then `sudo apt-get install git curl`). Then:

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

and open a new terminal window.

## 2. Install Routemark and link its skills

**The ordering rule: install or upgrade Routemark, then `routemark skills
install`, and only then open a Controller session.** The Controller reads a copy
of the skills that `skills install` makes; an upgrade leaves the old copy in place
until you run it again.

```
uv tool install routemark
```

or `pipx install routemark`. uv brings its own Python; pipx needs Python 3.11 or
later (on a Mac, the stock `/usr/bin/python3` is 3.9).

```
routemark --version
```

```
routemark skills install
```

This refreshes Routemark's own copy of the skills, shows the plan, and asks
before it links anything into your Controller: answer `n` the first time, and
read the plan. You should see your Controller named, and ten skills to link:

```
Routemark keeps one copy of each skill and links it into every Controller it can see on this machine. This is what that would do:
Routemark's shipped skills were brought up to this version (10 skill(s)).

Claude Code, which reads its skills from /Users/you/.claude/skills:
  link /Users/you/.claude/skills/routemark  ->  /Users/you/.routemark/skills/shipped/routemark
  ...
Make the link(s)? [y/N] n
Nothing was linked. Run `routemark skills install --yes` to make the link(s) above.
```

If it says it could not see Claude Code or Codex, run your Controller once and
try again. When the plan looks right:

```
routemark skills install --yes
```

To upgrade, when no delegate is running:

```
uv tool upgrade routemark
```

(or `pipx upgrade routemark`), then `routemark skills install --yes`, then a new
Controller session. If you installed a version by its number, install the new one
by its number: `uv tool install --force routemark==VERSION`. On a Mac with the
launcher, it restarts itself on the new version the first time a command asks it.

## 3. Get a delegate onto the machine

```
routemark discover
```

On a machine with no delegate yet it says so, and points you at the setup skill:

```
No delegate harness was found on this machine. Setting one up is the next step: the routemark-setup skill says how. ...
```

Open a **new** Controller session and say:

> I have just installed Routemark. Read the `routemark` and `routemark-setup`
> skills and set up a delegate with me.

The Controller explains what a delegate is, recommends one of the three Routemark
ships a skill for (OpenCode, Prime or Pi), says what
installing it involves, and **asks before installing anything**. For the login
it has you run the harness's own login yourself (for Pi, start `pi` in your own
terminal and type `/login`): Routemark never sees, stores or passes that login. Then:

```
routemark discover
```

now names the harness, its logins, the providers in its own list, and whether a
container runtime answers `docker`, then what this machine has on record (nothing yet; once tasks are delegated, a table of
them, one row per harness, provider and model):

```
pi 1.8.0 at /Users/you/.local/bin/pi: logins: ...
Providers in the harnesses' own lists: ... One provider's models: `routemark discover --models ...`.
No container runtime answers `docker` on this machine, so an image project cannot run here (Routemark installs none: Docker Desktop, colima and OrbStack each give one).

On this machine: nothing delegated on record yet.
```

That command, with a provider from the list, names its models. A list decides
nothing: a model can work without being on it. To check a name before relying on
it (this calls the provider, so it costs one short prompt):

```
routemark try --harness pi --provider kimi-coding --model k3.1-pro
```

**No plan yet?** OpenCode, another harness Routemark ships a skill for, lists a
few hosted models that need no login. With OpenCode installed, `routemark
discover --models opencode` names them. Put `opencode` in `--harness` and in
`PROVIDER`, and one of those names in `MODEL`, to see a first delegation through
with nothing to buy. They change, they can be slow, and your code goes to their
provider, so move to the plan you mean to use before real work.

Use your own provider and model there and below. `discover --models` names the
provider once, then prints each model the way `--model` takes it (`k3.1-pro`),
and ends with a `routemark try` line filled in for the first model on its list.
Carry them in two variables:

```
PROVIDER=kimi-coding
```

```
MODEL=k3.1-pro
```

## 4. Add a project

A scratch repository costs nothing, and nothing can go wrong in it:

```
mkdir "$HOME/routemark-first"
```

```
git -C "$HOME/routemark-first" init -b main
```

```
printf '# Routemark first run\n' > "$HOME/routemark-first/README.md"
```

```
git -C "$HOME/routemark-first" add README.md
```

```
git -C "$HOME/routemark-first" commit -m "Start"
```

If git stops there with "Please tell me who you are", run the two `git config
--global` lines it prints, with your own email and name, then the commit again.

```
routemark project add "$HOME/routemark-first"
```

In a terminal it asks what a delegate may reach (press Return for open), shows
the one file it would create, `routemark.toml`, and says what an open project
means: the delegate is not sandboxed, so it can see what you can see. Then it
asks `Create it? [y/N]`: answer `y`.

Or, without the questions:

```
routemark project add "$HOME/routemark-first" --yes
```

Routemark reads `routemark.toml` whether git tracks it or not; commit it as you
would any project configuration.

## 5. One delegation, by hand

Doing it once by hand shows you what your Controller will do for you. The task is
plain text in a file:

```
printf 'Add a short "Getting started" section to README.md.\n' > "$HOME/routemark-first-task.txt"
```

```
routemark delegate --project "$HOME/routemark-first" --task "$HOME/routemark-first-task.txt" --harness pi --provider "$PROVIDER" --model "$MODEL"
```

The first line is the run id; the delegate works in a private copy; when it ends,
Routemark judges the result in the same command:

```
Run 20261204T032455-d77719. While it is going: `routemark progress --run 20261204T032455-d77719`.
Handing the task to pi (kimi-coding/k3.1-pro) in a private copy at /Users/you/.routemark/work/20261204T032455-d77719.
pi finished in 51.6s. Its copy is at /Users/you/.routemark/work/20261204T032455-d77719.
This attempt: ... tokens moved to the delegate and ... cache reads, as pi counted them.
Its session now stands at ... tokens. Every further step in this session sends all of that again.
pi's own figure for this attempt is 0.02. That is pi's sum from its own price list, not your bill.
By the same figure, this task so far is 0.02 over 1 attempt, and this machine's last 24 hours are 0.02 over 1 attempt.
Its last words: "..."
pi exited 0.
It did work: it reported a session, a finished step or some usage.
Its last step ended "stop" with ... output token(s).
The kept log: /Users/you/.routemark/runs/20261204T032455-d77719/output.log
Session: 01a23f15-...
pi's own record of that session, read-only (Routemark prints this and never runs it; read it narrowly, never the whole export): ...

The result of run 20261204T032455-d77719 is the tree 4d6227e8b86ea86dfc59b98c22bd598ab612e8dc. Everything from here works on that tree.
```

Pi reports a cost figure, so two lines carry it: its own figure for the attempt (its sum from
its own price list, not your bill), and the same figure for the task and for this machine's
last 24 hours. Where a harness reports none, one line stands in their place: "By the same
count, this task so far is ... tokens moved to the delegate and ... cache reads over 1 attempt."

It then prints the files changed, the result of any check the project has, the exact diff that would merge,
and the merge command, filled in except for the reviewer's harness and model, which only you
know (step 6 gives them). **Read the diff: that is the review.** The rest
of what it prints is written for a Controller; a person can skip to the diff and
the merge line. Carry the run id and the tree it printed (yours, not these):

```
RUN=20261204T032455-d77719
```

```
TREE=4d6227e8b86ea86dfc59b98c22bd598ab612e8dc
```

## 6. Merge

If it is good, record your review and merge in one command. `--harness` and
`--model` name the reviewer, you here, not the delegate:

```
routemark merge --run "$RUN" --verdict pass --harness by-hand --model me --tree "$TREE"
```

```
Recorded the review of run 20261204T032455-d77719 on tree 4d6227e8...: pass, reviewed by by-hand/me, with 0 finding(s), as `routemark verdict` would. ...
Merging the tree 4d6227e8..., judged for run 20261204T032455-d77719, onto refs/heads/main in /Users/you/routemark-first.
Run 20261204T032455-d77719 merged as bc58b09b... on refs/heads/main. What merged is the tree that was judged: 4d6227e8...
Reclaimed the working area of run 20261204T032455-d77719: ... Its record stays.
Tokens moved to the delegate's plan: ...
Approximate: that is what the delegate spent, counted the way the delegate's harness counts it. ...
Look at it with `git -C /Users/you/routemark-first show bc58b09b...`. The run's record stays as the track record; its working area does not.
```

If it is not good: `routemark abandon --run "$RUN"`.

```
git -C "$HOME/routemark-first" log --oneline -2
```

## 7. See what it cost

```
routemark report
```

opens with your delegated tasks and, beneath them, the attempts: how many the review sent
back, how many failed, and how many were put down to Routemark or the task contract. Then
comes the Controller's own cost of delegating per merged task, named for the Controller it was
read from ("Claude's own cost of delegating", "Codex's own cost of delegating", or "your Controllers' own cost of delegating" when mixed). For a run you did by hand there is
no Controller session to read, unless one was working on this machine at that
moment, so it says `Your Controller's own cost of delegating per merged task: no figure`, and that absent is not zero. The delegate's tokens follow, then
the reviewers and the track record.

```
routemark console
```

opens the same in your browser. Ctrl-C ends it.

## 8. Now let your Controller drive

Open a new Controller session in your project and say, for example:

> Using Routemark, delegate a small task to Pi on this project: add a short
> "Getting started" section to README.md. Review the result yourself and merge
> it if it is clean, then tell me what it cost.

It reads the `routemark` skill, asks you what is yours to decide (the model,
whether to merge), and runs the same commands you just ran. Two commands it
is told always to hand to you instead of running: waiving a review, and clearing a
credential finding. Routemark refuses both when they are not run at a terminal.

**With Codex as the Controller**, two things to know. Codex's own sandbox stops a
delegate harness writing its state and reaching the network, so start it from the
project with both opened. The line below is for OpenCode as the delegate, the pair
that was measured; Codex with Pi has not been:

```
codex --sandbox workspace-write -c sandbox_workspace_write.network_access=true --add-dir "$HOME/.routemark" --add-dir "$HOME/.local/share/opencode" --add-dir "$HOME/.config/opencode" --add-dir "$HOME/.cache/opencode"
```

On a Mac, Codex asks your approval before every `routemark merge`, because its
sandbox protects `.git`; on Linux, before every Routemark command that writes.
Approving is correct. A sandboxed project needs Routemark's launcher
(`routemark launcher install`, which shows what it creates and asks first) or
your approval to run `routemark delegate` outside Codex's sandbox. Either way,
judging a sandboxed project runs outside Codex's sandbox, with your approval.

## 9. Removing it

On a Mac, first:

```
routemark launcher remove
```

It asks before it removes anything, and says so if no launcher was installed. Then:

```
routemark skills remove --yes
```

Before the uninstall, `routemark home` says where Routemark's state is; deleting it afterwards is yours.

```
uv tool uninstall routemark
```

Routemark removes only what it made: the delegate's harness and its login, `uv`,
and the `routemark.toml` in each project stay until you remove them.
