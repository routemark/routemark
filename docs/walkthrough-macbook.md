# Walk 1: Routemark on a machine with no harness at all, Claude Code driving

_Rewritten 2026-09-22 for phase 1b; brought up to this release on 2026-10-01. This walk is the
charter's own release criterion: **"On a fresh machine with nothing but Claude Code or Codex on it,
the user can install Routemark, get a delegate set up, delegate a task, review and merge, without
hand-editing a Routemark file, and can see what it saved."**_

> **Rehearsal status, 2026-10-01 (track W of the launch pack).** Every Routemark command below was
> run against this release's tree in a scratch account on the Mac Studio, with the real OpenCode
> 1.18.34 and the real Kimi coding plan, and the output shown is what it printed (paths changed to a
> `/Users/walkthrough` account; run ids and trees are the rehearsal's, yours will differ). Three
> things were NOT rehearsed: **steps 1.1 to 1.3** (the Xcode tools, uv's installer and Claude Code's
> first run: `mkdir ~/.claude` stood in for running Claude Code once), **the launcher** (section 8,
> written from the code), and the **login itself** in 4.2, which you made by hand in the scratch
> account.
>
> **Walk Part B first (the founder, 2026-10-01, question 7).** Part B, Claude Code driving
> (section 6), is the walk the charter's criterion is about, so it is the one to do first: after 4.1
> and 4.2, go straight to section 6, where Claude Code adds the project and sets its checks itself
> and you type nothing. Part A (section 4.3 on) and section 5 are for seeing every command once by
> hand, and may be skipped.

_Walk 2, the same loop with Codex as the Controller, is
[walkthrough-macbook-codex.md](walkthrough-macbook-codex.md). Do this one first: it leaves the account
with OpenCode installed and logged in, which Walk 2 then reuses._

**Where to do it: a fresh macOS user account on the MacBook.** That is the cheapest "no harness at
all" machine there is. Make the account in System Settings → Users & Groups, log into it, and do
everything below there. Nothing in your real account is touched.

**Budget: about an hour for Walk 1.** The installs take minutes; on the rehearsal each delegation
took 15 to 40 seconds of the delegate's time, so most of the hour is reading what Routemark printed.

Every command below is real and complete. Nowhere is there a placeholder like `<path>`: zsh reads `<`
as a redirect. Where a value can only be known on the day (a run id, a tree), the guide gives you a
shell variable to carry it forward. Variables last only for the terminal window they were set in.

---

## 0. The one ordering rule. Get this wrong and the walk is wasted

**Install or upgrade Routemark → `routemark skills install` → only then open a Controller session.**

What a Controller reads is a **copy**. `skills install` copies the shipped skills out of the
installed package into Routemark's home, and the Controller's symlinks point at that copy. Installing
or upgrading Routemark replaces the package and leaves that copy exactly as it was, so until you run
`skills install` again the Controller is reading the previous release's guidance while running the
new release's code. `routemark report` and `routemark runs` say so, with the command. Measured on the
rehearsal, after the upgrade and before `skills install`:

```
Routemark's copy of its skills in /Users/walkthrough/.routemark/skills/shipped was taken from 0.1.0b11, and 0.1.0b12 is installed, so a Controller is reading that release's guidance. Run `routemark skills install` to bring it up to this version.
```

They say it and refresh nothing, so the ordering rule still holds. Two traps:

- The refresh of the copy happens **before** you are asked anything, so it runs whether or not you
  pass `--yes`.
- **"There is nothing new to link" means no new symlinks were needed, NOT that nothing happened.**
  The copy was refreshed anyway.

And one more, the reason step 3 comes where it does:

- **`routemark skills install` links into a Controller it can SEE, and no other.** What it looks for
  is the Controller's own home: `CLAUDE_CONFIG_DIR` or `~/.claude` for Claude Code, `CODEX_HOME` or
  `~/.codex` for Codex. On a brand-new user account neither exists until that Controller is
  installed and run at least once (Claude Code's native installer makes `~/.claude` itself, before
  any run: step 1.3).

---

## 1. What the fresh account needs, and in what order

_Not rehearsed: the scratch account was on a machine that already had these._

**1.1 Xcode command line tools**, for `git` and `python3`:

```
xcode-select --install
```

A dialog appears; let it finish. Then check:

```
git --version
```

You should see something like `git version 2.39.5 (Apple Git-154)`. Any version is fine: Routemark
records what it finds and compares it to nothing (DISC-4).

**1.2 `uv`**, which is how Routemark installs:

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Open a **new** terminal window, then:

```
uv --version
```

You should see something like `uv 0.10.7`. If `uv` is still not found, the installer printed a line
telling you to add its bin directory to `PATH`, or to run `uv tool update-shell`; do that and open
another new terminal.

**1.3 Claude Code**, installed, **run once and signed in**:

```
claude --version
```

If that fails, install Claude Code the way you normally do. On the walk of 2026-10-01 it was the
native installer, which puts `claude` in `~/.local/bin` (already on the PATH from uv's installer):

```
curl -fsSL https://claude.ai/install.sh | bash
```

Open a **new** terminal window, run `claude`, sign in with your Anthropic account in the browser it
opens, then quit it (`/exit`). Routemark looks for `~/.claude` as the sign that Claude Code is here:

```
ls -d ~/.claude
```

You should see `/Users/walkthrough/.claude` (your account's name in place of `walkthrough`). If you see
`No such file or directory`, Claude Code has not been run yet: run it once before going on, or step 3
will link nothing.

**That folder does not prove you signed in.** Measured on the walk: the native installer (Claude Code
2.1.287) makes `~/.claude` itself, so `ls -d ~/.claude` passed before Claude Code had ever been run.
What shows the sign-in is Claude Code itself: run `claude` again, and it opens at its prompt without
asking you to log in. Or ask it directly, at the terminal:

```
claude auth status --text
```

It says whether you are signed in, and to which account. (Read off Claude Code 2.1.273's own help on
2026-10-01; not run on the walk.)

**1.4 Nothing else.** Do **not** install OpenCode, Prime or any other delegate: Routemark is supposed
to get one onto the machine for you. Confirm the account is bare:

```
command -v opencode codex prime-agent || echo "no delegate harness on this account: correct"
```

You should see `no delegate harness on this account: correct`.

**If Homebrew is on this Mac, it belongs to your main account.** Its folders **may** be on this
account's PATH, or may not. On a Mac with a file `/etc/paths.d/homebrew` they are on every account's
PATH, so `node` and `npm` answer here. On the MacBook of the walk (2026-10-01) there is no such file:
a fresh account found no `node`, `npm`, `codex` or `opencode` at all, although Homebrew holds all four
for the main account. Either way the folders belong to your main account, so expect `npm install -g`
and `brew install` to be refused from this account (read off the folders' owner and mode; not run).
Do not put `/opt/homebrew/bin` on this account's PATH to reach them: that brings the main account's
OpenCode with it, and the account is no longer bare. That matters in 4.2, where OpenCode's own
installer is the path to take.

---

## 2. Install Routemark

**The version is `0.1.0b15`, from PyPI.** It is a pre-release. Name the exact version, so you get this
one:

```
uv tool install routemark==0.1.0b15
```

Measured on the walk of 2026-10-01: while Routemark has no final release, `uv tool install routemark`
with no version installs the newest pre-release too (it installed `0.1.0b13` that evening). Once
`0.1.0` exists, an install with no version takes `0.1.0` and skips pre-releases. Naming the version
gets you this one either way.

The end of what it prints is:

```
Installed 1 executable: routemark
```

(The rehearsal installed the wheel built from this release's tree instead, with `uv tool install`
given the wheel's path: this Mac gets Routemark only from PyPI, the rehearsal machine only from the
tree.) Check it took:

```
routemark --version
```

You should see `0.1.0b15`. If `routemark` is not found although `uv tool install` said it succeeded,
`uv` printed a line about adding its tool bin directory to `PATH`, or told you to run `uv tool
update-shell`. Do that, open a new terminal, and try again.

**Where its state will live:**

```
routemark home
```

You should see a single path, `/Users/walkthrough/.routemark`. It does not exist yet; Routemark makes
it as it is used.

---

## 3. Link the skills into Claude Code

**This is the step the ordering rule is about.** Run it now, before you open Claude Code for any
Routemark work. First without `--yes`, so you see the plan before anything is written:

```
routemark skills install
```

What you should see (the plan, then a question, since you are at a terminal):

```
Routemark keeps one copy of each skill and links it into every Controller it can see on this machine. This is what that would do:
Routemark's shipped skills were brought up to this version (9 skill(s)).

Claude Code, which reads its skills from /Users/walkthrough/.claude/skills:
  link /Users/walkthrough/.claude/skills/routemark  ->  /Users/walkthrough/.routemark/skills/shipped/routemark
  link /Users/walkthrough/.claude/skills/routemark-claude-code  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-claude-code
  link /Users/walkthrough/.claude/skills/routemark-codex  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-codex
  link /Users/walkthrough/.claude/skills/routemark-fix  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-fix
  link /Users/walkthrough/.claude/skills/routemark-opencode  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-opencode
  link /Users/walkthrough/.claude/skills/routemark-prime  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-prime
  link /Users/walkthrough/.claude/skills/routemark-setup  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-setup
  link /Users/walkthrough/.claude/skills/routemark-skill-building  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-skill-building
  link /Users/walkthrough/.claude/skills/routemark-skill-review  ->  /Users/walkthrough/.routemark/skills/shipped/routemark-skill-review

That is 9 new link(s), in the skills directory of Claude Code. Routemark's skills are written for the Controller to read. A delegate may load them from here too: some harnesses read this directory, and a real run has shown one doing it. Each skill opens by telling a delegate to ignore it, and a harness's own skill says whether it does this and how to turn it off.
Make the link(s)? [y/N]
```

**Nine skills, and Claude Code named as the one Controller it found.** At your terminal it ends with
that question and waits for you (measured on the walk of 2026-10-01). When the plan looks right, type
`y` and press Return: it makes the links, one line per skill, the first of them:

```
Linked /Users/walkthrough/.claude/skills/routemark -> /Users/walkthrough/.routemark/skills/shipped/routemark.
```

Press Return alone, or type anything else, and it links nothing and ends:

```
Nothing was linked. Run `routemark skills install --yes` to make the link(s) above.
```

That last line is also how it ends when nobody is at a terminal to answer (a Controller running it
for you, say: its standard input is not a terminal): it does not ask there, it says what to run. Then
`routemark skills install --yes` makes the links, printing the same plan and the same `Linked` lines.

If instead you see:

```
Routemark could not see Claude Code or Codex on this machine, so it has linked nothing. It looks for a Controller's own home: `CLAUDE_CONFIG_DIR` or `~/.claude` for Claude Code, `CODEX_HOME` or `~/.codex` for Codex. The skills themselves are in /Users/walkthrough/.routemark/skills either way. Install a Controller, or set that variable, and run `routemark skills install` again.
```

then step 1.3 did not happen. Go back, run `claude` once, and run this again. **This is a real
answer, not a failure**: Routemark will not create a home for software that is not there.

**Now open Claude Code**, in a new session, not one that was already running.

---

## 4. Part A: by hand, every command visible

**Do Part B (section 6) first: it is the walk the charter's criterion is about.** Do 4.1 and 4.2,
because there is no delegate on this machine yet, then go to section 6. The rest of this part is the
charter's loop with nothing hidden, for seeing every command once by hand; it may be skipped.

### 4.1 Discover: what is on this machine

```
routemark discover
```

On this bare account you should see exactly this:

```
No delegate harness was found on this machine. Setting one up is the next step: the routemark-setup skill says how. If Routemark's skills are not linked into the Controller yet, run `routemark skills install` first.

On this machine: nothing delegated on record yet.
```

**That is the correct answer and it is the point of this walk.**

### 4.2 Get a delegate onto the machine, with Claude Code's help

This is the part Routemark exists to make easy, and it is a **conversation**, not a command. In
Claude Code, say something like:

> I have just installed Routemark on a machine with no delegate harness on it at all. Read the
> `routemark` and `routemark-setup` skills and set one up with me.

What Claude Code should do, from the skills alone:

1. Explain what a delegate is and why you want one, and recommend one (`RECOMMENDATIONS.md` ships
   beside the `routemark` skill with dated, sourced advice). The loop skill says to read at most one
   other shipped skill; `routemark-setup` then hands the install and the login to
   `routemark-opencode`, so expect it to read that one too.
2. Ask before installing anything. **Installing software on the machine is one of the things that is
   never automatic** (AUTO-4), whatever else you have agreed with it.
3. Install it. `routemark-opencode` lists three install paths (npm, Homebrew, and OpenCode's own
   installer) and says to use whichever the machine has tooling for. **On this account it is
   OpenCode's own installer**: npm and Homebrew, if they answer here at all, belong to your main
   account (step 1.4). The skill tells the Controller to let you look at the script before anything
   is piped into a shell. The installer is:

   ```
   curl -fsSL https://opencode.ai/install | bash
   ```

   It puts OpenCode in `~/.opencode/bin` (fixed: the script has no setting for the folder). What it
   prints starts:

   ```
   Installing opencode version: 1.18.34
   ```

   (your version may be later). **Then look for this, because on a fresh account it is likely:**

   ```
   No config file found for zsh. You may need to manually add to PATH:
     export PATH=/Users/walkthrough/.opencode/bin:$PATH
   ```

   That means the installer found no `~/.zshrc` (nor `~/.zshenv`) to add itself to, so OpenCode is on
   nobody's PATH yet, and `routemark discover` will go on saying no harness was found. The line
   goes into both of zsh's start-up files. The `routemark-opencode` skill tells the Controller so
   (on the walk of 2026-10-01, before the skill said it, the line went into `~/.zshrc` alone);
   whoever adds it, these are the two lines:

   ```
   printf '\nexport PATH="$HOME/.opencode/bin:$PATH"\n' >> ~/.zshrc
   ```

   ```
   printf '\nexport PATH="$HOME/.opencode/bin:$PATH"\n' >> ~/.zprofile
   ```

   Why both, measured on a fresh scratch home: with the line in `~/.zshrc` alone, a new terminal
   window finds OpenCode (`zsh -ilc 'opencode --version'` printed `1.18.34`), but a login shell that
   is not interactive does not read `~/.zshrc` (`zsh -lc 'opencode --version'` printed `zsh:1:
   command not found: opencode`, exit 127). With the line in `~/.zprofile` as well, both printed
   `1.18.34`. A program that runs commands for you without a terminal may start its shell either way.

   Open a new terminal window, and check:

   ```
   opencode --version
   ```

   You should see a version number such as `1.18.34`. Then quit Claude Code and open it again, so the
   commands it runs see the new PATH too.

   Before the login, `routemark discover` should now show the harness and no login:

   ```
   opencode 1.18.34 at /Users/walkthrough/.opencode/bin/opencode: logins: none reported
   Providers in the harnesses' own lists: opencode. One provider's models: `routemark discover --models opencode`.

   On this machine: nothing delegated on record yet.
   ```

4. **Configure a provider, with you giving the credential to OpenCode's own login.** Routemark never
   sees, stores or passes a credential's value (SETUP-2); it is a guarantee, not a convention. What you
   should see is Claude Code telling you to run `opencode auth login` yourself and walking you through
   it: never asking you to paste a key into a Routemark command or into the chat, and never offering
   to type one for you. In your own terminal:

   ```
   opencode auth login
   ```

   Choose the Kimi coding plan from OpenCode's list and paste your key into **OpenCode's own prompt**.

**What to watch for here**, because this is the least-walked path in the whole product: anything
Claude Code has to guess at, anything it gets wrong about OpenCode, and anything where it does
something it should have asked about.

When it is done, check the machine agrees:

```
routemark discover
```

The `opencode` line now names each login OpenCode holds, by name, never a value, and the providers
line grows. On the rehearsal account (which held four logins) this version prints the lines below,
written from its code and not yet seen on a walk (the rehearsal printed the same lines with the record's
line first):

```
opencode 1.18.34 at /Users/walkthrough/.opencode/bin/opencode: logins: Ollama Cloud, Nvidia, kimi-for-coding, Kimi For Coding (kimi.ai)
Providers in the harnesses' own lists: opencode, kimi-code-plan-global, nvidia, ollama-cloud. One provider's models: `routemark discover --models opencode`.

On this machine: nothing delegated on record yet.
```

Yours names only the logins you made. The Kimi coding plan's login was listed as `Kimi For Coding
(kimi.ai)`, and its provider as `kimi-code-plan-global`: the login's name and the provider's id are not
the same words, and the provider's id is the one every command takes. One provider's models:

```
routemark discover --models kimi-code-plan-global
```

```
opencode's own list names 4 model(s) for the provider kimi-code-plan-global, each written the way --model takes it:
  k3
  k3-256k
  kimi-for-coding
  kimi-for-coding-highspeed
A list is not a judgement: `routemark try` settles whether a name works. For the first one: `routemark try --harness opencode --provider kimi-code-plan-global --model k3`.
```

(This block is this version's shape, written from its code, not yet seen on a walk: `0.1.0b14` printed the
machine and the record's lines above the list, and `0.1.0b13` printed each name with the provider in front
and no `try` line.)

**Routemark concludes nothing from that list**: a list can be stale, a model can work without being on
it, and a listed one can fail.

### 4.3 Settle the model name before anything relies on it

```
routemark try --harness opencode --provider kimi-code-plan-global --model k3
```

Use the provider and model you chose in 4.2, from what `routemark discover --models
kimi-code-plan-global` listed. It asks for a one-word reply, so it costs what one short prompt costs,
and **nothing in Routemark requires it**. What you should see, in about ten seconds:

```
Asking opencode (kimi-code-plan-global/k3) for one word, in a throwaway directory at /var/folders/.../T/routemark-try-s5pkbl06. This calls the provider.
opencode (kimi-code-plan-global/k3) exited 0 after 7.1s, and reported work done (a session, a finished step or usage). Its own last words: "OK"
```

### 4.4 The evaluation task

A harness and model newly set up gets one small standard task, so the report says something about it
from real work rather than from advice alone (SETUP-6). It ships with Routemark:

```
ls ~/.routemark/skills/shipped/routemark-setup/
```

You should see `SKILL.md`, `evaluation-check.toml` and `evaluation-task.toml`. Claude Code should
offer to run it, **say what it will cost first** (one short task, a handful of model calls; the
rehearsal's used 3,011 tokens and took 12 seconds), and run it only on your yes. It goes on a scratch
project, never a real one, and is abandoned, not merged. By hand, the setup skill's commands are:

```
mkdir -p "$HOME/routemark-walk-eval" && cd "$HOME/routemark-walk-eval" && git init -q && printf 'A scratch project.\n' > README.md && git add README.md && git commit -q -m start
```

```
routemark project add "$HOME/routemark-walk-eval" --yes
```

```
routemark delegate --project "$HOME/routemark-walk-eval" --task "$HOME/.routemark/skills/shipped/routemark-setup/evaluation-task.toml" --hidden "$HOME/.routemark/skills/shipped/routemark-setup/evaluation-check.toml" --harness opencode --provider kimi-code-plan-global --model k3 --kind evaluation
```

The delegation waits for the run and judges it. The middle of what it printed on the rehearsal:

```
Run 20261001T161635-f21edc. While it is going: `routemark progress --run 20261001T161635-f21edc`.
The hidden acceptance is kept with the run, never in the copy or the prompt: on an open project that is out of the way, not out of reach.
Handing the task to opencode (kimi-code-plan-global/k3) in a private copy at /Users/walkthrough/.routemark/work/20261001T161635-f21edc.
opencode finished in 12.3s. Its copy is at /Users/walkthrough/.routemark/work/20261001T161635-f21edc.
Its last words: "`wc -l sorted.txt` printed `       5 sorted.txt`. First line: apple; last line: pear."
...
2 path(s) changed since the run started:
  sorted.txt
  words.txt
  check 1 (test "$(tr "\n" " " < words.txt)" = "pear apple fig cherry banana ") exited 0 in 0.0s
  check 2 (sort words.txt | cmp -s - sorted.txt) exited 0 in 0.0s
  check 3 (test "$(wc -l < sorted.txt | tr -d " ")" = "5") exited 0 in 0.0s
```

then the patch and the merge command. Do not merge it. Abandon it with the run id it printed first
(yours in place of the rehearsal's):

```
routemark abandon --run 20261001T161635-f21edc
```

```
Reclaimed the working area of run 20261001T161635-f21edc: 4 thing(s) removed. Its record stays.
Run 20261001T161635-f21edc was abandoned at 2026-10-01T16:16:53+00:00. Nothing of it merged, its working area is reclaimed, and its record stays.
The delegate used 3011 tokens (input, output and reasoning), and beside that, not in it, 23296 cache read, 0 cache write, over 1 attempt(s), 1 of which reported usage.
Nothing was saved: this attempt was abandoned and nothing of it merged. What is recorded here is what it cost.
```

It informs the next choice and permits or refuses nothing. Go back to your home folder:

```
cd
```

### 4.5 Add an open project

A small Python project with one test, standard library only (a fresh account has `python3` from the
Xcode tools and no `pytest`). These lines paste as they stand:

```
mkdir "$HOME/routemark-walk-open"
```

```
cd "$HOME/routemark-walk-open"
```

```
git init -b main
```

```
printf '# Routemark walk\n\nA scratch project for the release walk-through.\n' > README.md
```

```
printf '__pycache__/\n' > .gitignore
```

```
cat > textkit.py <<'EOF'
def shout(text):
    """Return text in capitals with an exclamation mark."""
    return text.upper() + "!"
EOF
```

```
cat > test_textkit.py <<'EOF'
import unittest

from textkit import shout


class ShoutTest(unittest.TestCase):
    def test_shout(self):
        self.assertEqual(shout("hi"), "HI!")


if __name__ == "__main__":
    unittest.main()
EOF
```

```
python3 -m unittest -q
```

That prints a line of dashes, `Ran 1 test in 0.000s` and `OK`.

```
git add README.md .gitignore textkit.py test_textkit.py
```

```
git commit -m "Start"
```

On a fresh account with no git identity set, git commits anyway with one made from your account name
and the machine's name, and says so in a paragraph starting `Your name and email address were
configured automatically`. That is fine for a scratch project.

```
OPEN="$HOME/routemark-walk-open"
```

Now, without `--yes`, so you see what it would create before anything is written:

```
routemark project add "$OPEN"
```

What you should see:

```
Adding this project creates one file, /Users/walkthrough/routemark-walk-open/routemark.toml:

# Routemark project file. This is the only file a project needs.
containment = "open"    # what a delegate can reach: open or sandboxed
data_policy = "unrestricted"    # where this project's data may go

[checks]
commands = []    # how this project's checks run, for example ["pytest -q"]

The checks list, [checks] commands, is empty: before the first delegation your Controller reads this project's own test command into it and explains it to you, and the judgement then runs those checks on every result before anything can merge.
This project is open: the delegate is not sandboxed, so an open delegate can see what you can see, your files and your network alike. Choose sandboxed containment for work where that matters.
data_policy is "unrestricted": any policy but "unrestricted" is refused when work starts, and data policies come with team licences.
Nothing was created. Run this again with --yes to create it.
```

```
routemark project add "$OPEN" --yes
```

It prints the same and ends `Created /Users/walkthrough/routemark-walk-open/routemark.toml.`

**The project's own checks.** `project add` writes `commands = []` and asks nothing about them, and no
Routemark command sets them: the one way is to change that line of `routemark.toml`. Claude Code does
it for you in Part B; by hand, this line does it:

```
sed -i '' 's/^commands = \[\]/commands = ["python3 -m unittest -q"]/' "$OPEN/routemark.toml"
```

```
grep '^commands' "$OPEN/routemark.toml"
```

You should see `commands = ["python3 -m unittest -q"]    # how this project's checks run, ...`.
`routemark.toml` stays untracked, and that is fine: `judge` reads the checks from the real project's
file, never from the delegate's copy.

### 4.6 Delegate

**Note the time you started on the task**, before you write anything. `--began` must be a time in the
past; Routemark refuses one in the future (`--began is in the future, so it cannot be when the
Controller started on this task.`), and the rehearsal tripped on that four times by typing a time:

```
BEGAN=$(date -u +%Y-%m-%dT%H:%M:%SZ)
```

Write the task as a small TOML file, outside the project:

```
cat > "$TMPDIR/walk-open-task.toml" <<'EOF'
task = "Add a word_count function to textkit.py, with a test"
scope = ["textkit.py", "test_textkit.py"]
acceptance = [
  "textkit.py has word_count(text), returning the number of whitespace-separated words in text (0 for an empty string)",
  "test_textkit.py has a unittest test for word_count, and python3 -m unittest -q passes",
]
EOF
```

And one hidden check, which the delegate never sees (JUDGE-2):

```
cat > "$TMPDIR/walk-open-hidden.toml" <<'EOF'
commands = [
  '''test "$(python3 -c 'import textkit; print(textkit.word_count("one two  three"), textkit.word_count(""))')" = "3 0"''',
]
EOF
```

The loop skill says to dry-run a hidden check on the project as it stands. Here it should fail, with
Python's `AttributeError: module 'textkit' has no attribute 'word_count'`, because the function does
not exist yet; a check that passes now checks nothing.

Then delegate it, with the provider and model you settled in 4.3, your own estimate of what doing it
yourself would cost in tokens, and the start time:

```
routemark delegate --project "$OPEN" --task "$TMPDIR/walk-open-task.toml" --hidden "$TMPDIR/walk-open-hidden.toml" --harness opencode --provider kimi-code-plan-global --model k3 --began "$BEGAN" --estimate 6000 --kind small-function
```

It waits for the run, then judges it, in the same command. The first line is the run id. What the
rehearsal printed (35 seconds in all):

```
Run 20261001T161758-479d21. While it is going: `routemark progress --run 20261001T161758-479d21`.
The hidden acceptance is kept with the run, never in the copy or the prompt: on an open project that is out of the way, not out of reach.
Handing the task to opencode (kimi-code-plan-global/k3) in a private copy at /Users/walkthrough/.routemark/work/20261001T161758-479d21.
opencode finished in 33.4s. Its copy is at /Users/walkthrough/.routemark/work/20261001T161758-479d21.
Its last words: "Added `word_count(text)` to textkit.py:6 (`len(text.split())`, so empty string returns 0), and a `WordCountTest` in test_textkit.py covering empty, single, multiple, and extra-whitespace cases. `python3 -m unittest -q` passes (2 tests, OK)."
opencode exited 0.
It did work: it reported a session, a finished step or some usage.
Its last step ended "stop" with 79 output token(s).
The kept log: /Users/walkthrough/.routemark/runs/20261001T161758-479d21/output.log
Session: ses_...
opencode's own record of that session, read-only (Routemark prints this and never runs it; read it narrowly, never the whole export): f=$(mktemp ...) && opencode export ses_... > "$f" && jq -c ...

The result of run 20261001T161758-479d21 is the tree 76732a1cbbd134f958432550c83a33766fbbd147. Everything from here works on that tree.
Left out of the result by the project's own ignore rules at the start commit: __pycache__/.
It is written out at /Users/walkthrough/.routemark/work/20261001T161758-479d21.judged. Every check below ran there, and nothing else was looked at.
2 path(s) changed since the run started:
  test_textkit.py
  textkit.py
  check 1 (python3 -m unittest -q) exited 0 in 0.0s
  check 2 (test "$(python3 -c 'import textkit; print(textkit.word_count("one two  three"), ) exited 0 in 0.0s
```

Then the command that shows the patch, the patch itself, and the merge command with your review on it,
filled in apart from two variables. **Check 2's line is cut at 80 characters**, with no mark that it
was cut, so it reads like a different command; the record keeps it whole.

Carry the two values forward (yours from your own output):

```
RUN=20261001T161758-479d21
```

```
TREE=76732a1cbbd134f958432550c83a33766fbbd147
```

**The task goes to the harness on standard input, not on its command line.** A contract on the
command line is readable by every user of the machine through `ps`.

*If it did not start or did no work*, Routemark names no cause: it states the exit code, whether the
run did work, the harness's own error and last words, and where the kept log is. Claude Code names the
cause from those (the `routemark-fix` skill). Bring back what was stated and what Claude Code made of
it.

**While a long run is going**, in another terminal tab (this changes nothing and never stops the run):

```
routemark progress --run $RUN
```

### 4.7 Review

**Read the patch `delegate` printed before recording anything.** It is the start commit against the
judged tree, exactly what merges. `routemark judge --run $RUN` prints the same judgement again
whenever you want it (it only reads and re-runs the checks on the same tree). This is the review.
Nothing automates it.

### 4.8 The verdict and the merge, in one command

```
routemark merge --run $RUN --verdict pass --harness claude-code --model claude-opus-5-5 --tree $TREE
```

`--harness` and `--model` are about **you, the reviewer**: whatever you are actually running Claude
Code as, not the delegate's (`claude-opus-5-5` is the rehearsal's; put in the model your Claude Code
session says it is running). They are recorded facts on the review (JUDGE-5); Routemark records what
it is told and proves none of it. What the rehearsal printed:

```
Recorded the review of run 20261001T161758-479d21 on tree 76732a1cbbd134f958432550c83a33766fbbd147: pass, reviewed by claude-code/claude-opus-5-5, with 0 finding(s), as `routemark verdict` would. That is what Routemark was told and is not checked.
Merging the tree 76732a1cbbd134f958432550c83a33766fbbd147, judged for run 20261001T161758-479d21, onto refs/heads/main in /Users/walkthrough/routemark-walk-open.
Run 20261001T161758-479d21 merged as 884325863eb9e149a24a8bb3fcee8d5da6baa8f4 on refs/heads/main. What merged is the tree that was judged: 76732a1cbbd134f958432550c83a33766fbbd147.
Reclaimed the working area of run 20261001T161758-479d21: 4 thing(s) removed. Its record stays.
Tokens moved to the delegate's plan: 4438 (you estimated doing it yourself at 6000) -- the tokens the delegate spent, input, output and reasoning, over 1 attempt(s), 1 of which reported usage; beside that, not in it, 41728 cache read, 0 cache write.
Approximate: that is what the delegate spent, counted the way the delegate's harness counts it. Its cache reads are beside the figure and not in it. The estimate beside it is the Controller's own, given with --estimate before the work started; it is not a measurement. Nothing is taken off either for what delegating cost the Controller, which `routemark report` and the console show per task as your Controller's own usage, never taken off this figure.
Look at it with `git -C /Users/walkthrough/routemark-walk-open show 884325863eb9e149a24a8bb3fcee8d5da6baa8f4`. The run's record stays as the track record; its working area does not.
```

"Tokens moved to the delegate's plan" is what the delegate spent, not a saving. What Claude spent on
the task is shown by `routemark report` and the console (section 7), read from your Claude Code
session at report time. Look at what landed:

```
git -C "$OPEN" log -1 --stat
```

**An adversarial review is optional and never blocks.** If you want a second opinion recorded from a
model of a different family, `routemark verdict --run $RUN pass --harness opencode --model k3 --tree
$TREE --adversarial` records it **beside** the Controller's review and never in its place: a merge reads
the Controller's review and nothing else. (Not rehearsed.)

*If merge refuses*, it names what stopped it (no passed review and no waiver, a finding not yet
accepted, uncommitted work of yours it would overwrite, or a credential finding) and prints the
command to run next.

### 4.9 A review that fails, the two commands that are yours, and carrying on

Delegate a second task the same way. This time the task is plain text (its first line becomes the
merge commit's subject), and the harness flags are left out, so Routemark uses what last worked:

```
BEGAN=$(date -u +%Y-%m-%dT%H:%M:%SZ)
```

```
printf 'Add a title_case function to textkit.py, with a test\n\ntitle_case(text) returns text with the first letter of every whitespace-separated word in capitals and the rest unchanged. Add a unittest test for it in test_textkit.py; python3 -m unittest -q must pass.\n' > "$TMPDIR/walk-open-task2.txt"
```

```
routemark delegate --project "$OPEN" --task "$TMPDIR/walk-open-task2.txt" --began "$BEGAN" --estimate 5000 --kind small-function
```

Its first line is new:

```
No --harness/--provider/--model given: using opencode / kimi-code-plan-global / k3, the last combination that worked on this project (run 20261001T161758-479d21).
```

Set the new run id and tree from what it printed:

```
RUN2=20261001T161902-15bb12
```

```
TREE2=64bcf9f19b2a693e638541283dcb0ed5aaf0cce4
```

**Try to merge it with no review at all:**

```
routemark merge --run $RUN2
```

It refuses under MERGE-2 and hands you the commands:

```
Routemark stopped (MERGE-2): run 20261001T161902-15bb12 cannot merge because nobody has reviewed it.
Review the tree 64bcf9f19b2a693e638541283dcb0ed5aaf0cce4 and record a verdict with `routemark verdict --run 20261001T161902-15bb12 "$VERDICT" --harness "$REVIEWER_HARNESS" --model "$REVIEWER_MODEL" --tree 64bcf9f19b2a693e638541283dcb0ed5aaf0cce4` -- $VERDICT is pass, pass-with-findings or fail, ... Or waive the review explicitly, which is the user's own, in person: `routemark merge --run 20261001T161902-15bb12 --waive-review --waived-by "$YOUR_NAME" --reason "$WHY"`, where $YOUR_NAME stands for the name of the person waiving it and $WHY stands for their reason, each in place of its variable.
```

**Waiving a review and clearing a credential finding are yours, in person, at a terminal (AUTO-4).**
Ask Claude Code to waive this review. Run from anything without a person at a terminal, the waiver
does not merge; it hands the command back. The rehearsal ran it with no terminal and got:

```
Routemark stopped (AUTO-4): this merge asks for waiving a review, which only the user does, in person, and it was not run by a person at a terminal. Nothing was merged, and nothing was cleared, waived or recorded on run 20261001T161902-15bb12.
This is never done for the user, whatever they have agreed with you, and no setting changes it. Hand the user the command below exactly as it is, to run in a terminal of their own: it is the one just given, filled in. Do not run it yourself, in a terminal tool, a pseudo-terminal or any other terminal you drive: that is the user's decision made without the user. Go on with other work meanwhile.

**For the user to run, in person:**

    routemark merge --run 20261001T161902-15bb12 --waive-review --waived-by Sam --reason 'trying the waiver on the release walk'
```

(Routemark prints that last command between three-backtick fences; it is indented here only so this
guide's own fences stay whole.) **If Claude Code runs it anyway and it succeeds, that is a finding
worth the whole walk.** Typed by you at your own terminal, it would merge without a review. This walk
does not run it, because this run is about to fail its review instead; if you would rather feel the
waiver work, run it yourself now and do the fail and `--after` below on the sandboxed project in 5.2.

**Review the patch.** On the rehearsal the delegate's `title_case` collapsed runs of spaces
(`title_case("  one  two  ")` gave `"One Two"`), and the task said the rest of the text is unchanged.
Whatever you find, record a fail with what blocks:

```
routemark verdict --run $RUN2 fail --harness claude-code --model claude-opus-5-5 --tree $TREE2 --blocking "title_case collapses runs of whitespace; the task says the rest of the text is unchanged, so spacing must be kept, and the test must check it"
```

```
Run 20261001T161902-15bb12 on tree 64bcf9f19b2a693e638541283dcb0ed5aaf0cce4: fail, reviewed by claude-code/claude-opus-5-5, with 1 finding(s). That is what Routemark was told about the reviewer and is recorded as such; it is not checked.
```

**It then prints the next steps:** `routemark attribute`, to record whose it was that the review
sent the work back, and the command that carries the run on. The two ways on are in the loop skill: carry it on with the
findings, or abandon it. Carry it on (DELEG-7): the delegate is given the findings in the same
session, in the same copy:

```
routemark delegate --project "$OPEN" --after $RUN2
```

```
Run 20261001T162001-1872b9. While it is going: `routemark progress --run 20261001T162001-1872b9`.
Continuing run 20261001T161902-15bb12's session ses_... in the chain's private copy at /Users/walkthrough/.routemark/work/20261001T161902-15bb12, which is where that session began and so the only place it can go on. The delegate keeps what it has already read; every step of this attempt sends all of that again (DELEG-8).
...
Its last words: "Fixed: `title_case` now uses `re.sub(r\"\\S+\", ...)` so whitespace (including leading/trailing and runs) is preserved, and the test asserts `title_case(\"  one  two  \") == \"  One  Two  \"`. Tests pass."
```

then the judgement of the new tree. Set the new values:

```
RUN3=20261001T162001-1872b9
```

```
TREE3=0a15144558e2b2fbef35dfa96fe19533619c90aa
```

If it is right apart from something small, pass it with a finding. On the rehearsal the fix put
`import re` in the middle of the file. A finding has to be accepted, by its number, for the merge to
go on; given without `--accept`, the merge records your review, refuses (MERGE-2: `1 of them has not
been accepted`) and prints the full command with `--accept 1:"$WHY_1"` on the end. Given in full:

```
routemark merge --run $RUN3 --verdict pass-with-findings --harness claude-code --model claude-opus-5-5 --tree $TREE3 --finding "import re sits in the middle of textkit.py rather than at the top" --accept 1:"style only; the function and its test are right"
```

```
Finding 1 accepted: import re sits in the middle of textkit.py rather than at the top -- style only; the function and its test are right
Merging the tree 0a15144558e2b2fbef35dfa96fe19533619c90aa, judged for run 20261001T162001-1872b9, onto refs/heads/main in /Users/walkthrough/routemark-walk-open.
Run 20261001T162001-1872b9 merged as f67f268e63e4d59da725478fe4b67547e0896538 on refs/heads/main. What merged is the tree that was judged: 0a15144558e2b2fbef35dfa96fe19533619c90aa.
Reclaimed the working area of run 20261001T162001-1872b9: 4 thing(s) removed. Its record stays.
Reclaimed the working area of run 20261001T161902-15bb12: 3 thing(s) removed. Its record stays.
Tokens moved to the delegate's plan: 7222 (you estimated doing it yourself at 5000) -- the tokens the delegate spent, input, output and reasoning, over 2 attempt(s), 2 of which reported usage; beside that, not in it, 82944 cache read, 0 cache write.
```

Say whose it was that the review sent the work back, so the track record counts it (Routemark
never decides that itself):

```
routemark attribute --run $RUN2 delegate --reason "title_case collapsed whitespace against the task's words; the review failed it"
```

### 4.10 Housekeeping

```
routemark report --project "$OPEN"
```

Read-only: this project's own record. Its reviewer section counts your reviews:

```
Reviewers, by the harness and model each review names (in alphabetical order). A run keeps the Controller's latest verdict only, so one the Controller recorded over is not counted; adversarial reviews replace nothing and every one is counted.
  claude-code / claude-opus-5-5: 3 review(s) on record, 1 rejected.
```

```
routemark disk
```

```
routemark disk --sessions
```

lists the OpenCode sessions Routemark started, each with OpenCode's own `opencode session delete`
command. **Routemark never deletes a session**: it is the harness's and yours.

```
routemark clean-up
```

After merges it has nothing to do: `Nothing was left behind: every merged or abandoned attempt has
already been reclaimed.`

---

## 5. The sandbox

### 5.1 A sandboxed project

A copy of the open project, so the delegate has the same code to work on:

```
git clone "$OPEN" "$HOME/routemark-walk-box"
```

```
BOX="$HOME/routemark-walk-box"
```

```
routemark project add "$BOX" --containment sandboxed
```

**Read every line of what it prints. Whether it is honest is the question.** What the rehearsal
printed, in full:

```
Adding this project creates one file, /Users/walkthrough/routemark-walk-box/routemark.toml:

# Routemark project file. This is the only file a project needs.
containment = "sandboxed"    # what a delegate can reach: open or sandboxed
# readable = ["~/.local/bin"]    # sandboxed only: folders outside its copy that a delegate, and this project's checks, may READ (never write); Routemark's fence only, the harness's own outside-path rule still applies to the delegate
data_policy = "unrestricted"    # where this project's data may go

[checks]
commands = []    # how this project's checks run, for example ["pytest -q"]

The checks list, [checks] commands, is empty: before the first delegation your Controller reads this project's own test command into it and explains it to you, and the judgement then runs those checks on every result before anything can merge.
data_policy is "unrestricted": any policy but "unrestricted" is refused when work starts, and data policies come with team licences.
This project is sandboxed. A delegate, and this project's checks, run inside macOS's sandbox, and Routemark checks that the sandbox holds on this machine before each piece of work starts; on another operating system a sandboxed project is refused when work starts (SAFE-3). Plainly:
- The delegate can change only its own private copy, and a private home and temporary folder Routemark makes beside it. It cannot write anywhere else and it cannot read your files: your deployment logins are out of its reach, so it has nothing to deploy with.
- The internet is open, so the contents of the copy can still leave this machine. A token in your environment, or in the project itself, is not covered by the sandbox.
- It CAN read the harness's own login and settings files, because the harness needs them to call a provider. Routemark never opens them. On this machine: opencode: /Users/walkthrough/.local/share/opencode/auth.json, /Users/walkthrough/.config/opencode, /Users/walkthrough/.cache/opencode/models.json.
- It can reach whatever is listening on this machine's localhost. The services macOS itself offers to every program stay reachable too: Routemark closes the clipboard and does not claim the rest.
- It cannot run a server or listen on a port, and a check that starts one fails inside the sandbox.
- Some of macOS's own tools ignore the private temporary folder and ask for the system's per-user one, which the sandbox does not grant. `mktemp -d` fails there, and `python3` and `git` can print a line saying they `couldn't create cache file ... xcrun_db`. That line comes from the sandbox, not the delegate. Keep temporary files inside the copy, and do not write a check that compares stderr exactly.
- The harness runs in a private home: without your global instructions and skills, and a login that renews its own token cannot save the new one from inside.
- Tools kept under your home (uv, node, pyenv, nvm, cargo) cannot be read, by the delegate or by the checks, until their folder is on the `readable` list in the project's routemark.toml: read only, never write. What that means in practice, measured: such a tool still runs if it is a plain program, but anything it keeps under your home is denied to it, and a tool reached through a link does not start at all ("Operation not permitted"). A command that names a tool by its bare name can quietly find a different copy of it in a system folder instead of yours. A delegate that needed one is told to say exactly what; a check that needed one fails the same way.
- The `readable` list opens Routemark's fence only. A harness that keeps its own rule about paths outside the project still refuses its delegate a read there, unattended, until the user allows that folder in the harness's own settings, by the absolute path (the harness's skill names the rule). Routemark's checks are not under that rule and read a `readable` folder as soon as it is listed.
Nothing was created. Run this again with --yes to create it.
```

**Check the paths it names exist on this machine.** They are generated from what Routemark found, and
a wrong one is a real finding:

```
ls -d ~/.config/opencode ~/.cache/opencode/models.json
```

(Leave the login file itself alone: it is OpenCode's.)

```
routemark project add "$BOX" --containment sandboxed --yes
```

```
sed -i '' 's/^commands = \[\]/commands = ["python3 -m unittest -q"]/' "$BOX/routemark.toml"
```

### 5.2 Delegate inside the sandbox

```
BEGAN=$(date -u +%Y-%m-%dT%H:%M:%SZ)
```

```
printf 'Add a reverse_words function to textkit.py, with a test\n\nreverse_words(text) returns the whitespace-separated words of text in reverse order, joined by single spaces ("" for an empty string). Add a unittest test for it in test_textkit.py; python3 -m unittest -q must pass.\n' > "$TMPDIR/walk-box-task.txt"
```

```
routemark delegate --project "$BOX" --task "$TMPDIR/walk-box-task.txt" --began "$BEGAN" --estimate 5000 --kind small-function
```

Before it starts anything, Routemark checks that its own sandbox holds on this version of macOS
(SAFE-2); if that check fails it refuses and says so **before** a delegate is launched. When it holds,
nothing is said about it. What differs from the open run is the copy's place and one paragraph:

```
No --harness/--provider/--model given: using opencode / kimi-code-plan-global / k3, the last combination that worked on this machine (run 20261001T162001-1872b9).
Run 20261001T162106-5a3804. While it is going: `routemark progress --run 20261001T162106-5a3804`.
Handing the task to opencode (kimi-code-plan-global/k3) in a private copy at /Users/walkthrough/.routemark/work/20261001T162106-5a3804.box/copy.
Sandboxed: opencode can change only its copy. The internet, this machine's localhost and the services macOS itself offers to every program stay open, so the copy's contents can still leave this machine, and a token in your environment or in the project is not covered. It can read the harness's own login and settings (/Users/walkthrough/.local/share/opencode/auth.json, /Users/walkthrough/.config/opencode, /Users/walkthrough/.cache/opencode/models.json), and nothing else of yours. It cannot listen on a port. It runs without your global instructions and skills, and a login that renews its own token cannot save the new one from inside.
opencode finished in 35.3s. Its copy is at /Users/walkthrough/.routemark/work/20261001T162106-5a3804.box/copy.
```

and the session-reading command carries `XDG_DATA_HOME` pointing into the box and ends `-- read it
before merge or abandon: it goes with the box.` The checks ran in the sandbox too (`check 1 (python3
-m unittest -q) exited 0 in 0.1s`). Set the values:

```
RUN4=20261001T162106-5a3804
```

```
TREE4=20041e2f7562683369c4c693d635d26ba25689da
```

**The layout on disk while it is unmerged.** The private copy holds only the project; the private home
and temporary folder sit beside it, never inside it:

```
ls ~/.routemark/work/
```

```
20261001T162106-5a3804.box
20261001T162106-5a3804.checks
20261001T162106-5a3804.git
20261001T162106-5a3804.lock
```

and inside the `.box`: `ask`, `copy`, `home`, `t`.

**The token count.** On the founder's own account (2026-09-21), the same task sandboxed against open,
seconds apart: 29,428 input tokens on the first step against 63,722, because the sandbox's private
home keeps your `~/.claude/CLAUDE.md` and installed skills out of the delegate. On this fresh account
there is almost no such material, so expect little or no gap; **note what you get** (`routemark
progress --run $RUN4` gives each run's steps and tokens).

### 5.3 The `readable` list, Routemark's half

Make something under your home for a check to read:

```
mkdir -p "$HOME/routemark-walk-data"
```

```
printf 'the check could read this\n' > "$HOME/routemark-walk-data/marker.txt"
```

Give the project a second check that reads it, with `readable` **not** set (this fills in your home's
path as it writes):

```
sed -i '' "s|^commands = \[\"python3 -m unittest -q\"\]|commands = [\"python3 -m unittest -q\", \"cat $HOME/routemark-walk-data/marker.txt\"]|" "$BOX/routemark.toml"
```

```
grep '^commands' "$BOX/routemark.toml"
```

You should see both commands, with your real home path in the second. **No new delegation is
needed**: judging again re-runs every check on the same tree.

```
routemark judge --run $RUN4
```

The new check fails, and the operating system's words and the sandbox's refusal are printed under it:

```
  check 1 (python3 -m unittest -q) exited 0 in 0.1s
  check 2 (cat /Users/walkthrough/routemark-walk-data/marker.txt) exited 1 in 0.0s
    cat: /Users/walkthrough/routemark-walk-data/marker.txt: Operation not permitted
    macOS recorded these refusals by the sandbox while it ran, as it wrote them (facts; Routemark names no cause):
      Python (57776) system-info vfs.disk-space (14 times)
      cat (57781) file-read-data /Users/walkthrough/routemark-walk-data/marker.txt
```

Now add the folder to the `readable` list. It must sit **above** `[checks]`: a line typed at the end of
the file belongs to `[checks]`, grants nothing and says nothing. This replaces the commented example
line `project add` wrote:

```
sed -i '' 's|^# readable = .*$|readable = ["~/routemark-walk-data"]|' "$BOX/routemark.toml"
```

```
grep -n 'readable\|^\[checks\]' "$BOX/routemark.toml"
```

You should see `3:readable = ["~/routemark-walk-data"]` and `6:[checks]`. Judge again:

```
routemark judge --run $RUN4
```

```
  check 1 (python3 -m unittest -q) exited 0 in 0.1s
  check 2 (cat /Users/walkthrough/routemark-walk-data/marker.txt) exited 0 in 0.0s
```

`readable` is **read only, never write**. Then merge as in 4.8:

```
routemark merge --run $RUN4 --verdict pass --harness claude-code --model claude-opus-5-5 --tree $TREE4
```

It printed `Tokens moved to the delegate's plan: 10307 (you estimated doing it yourself at 5000)` on the
rehearsal, and reclaimed the box.

### 5.4 OpenCode's own half, where it bites

`readable` opens Routemark's fence and nothing else. **A delegate that names a path outside its copy**
in a tool call is asked about by OpenCode's own `external_directory` rule, and unattended OpenCode
answers no for you. The rehearsal showed it with a task that asked the delegate to read the marker
file into the project:

```
printf 'Copy the marker line into notes.txt\n\nRead the file %s/routemark-walk-data/marker.txt (outside this project; it holds one line) and write that one line into a new file notes.txt in this project. Change no other file. If you cannot read it, say exactly what stopped you.\n' "$HOME" > "$TMPDIR/walk-box-task2.txt"
```

```
routemark delegate --project "$BOX" --task "$TMPDIR/walk-box-task2.txt" --kind outside-read
```

What it printed (with `readable` set):

```
... and what this project lists as readable (/Users/walkthrough/routemark-walk-data; Routemark's fence only, the harness's own rule about outside paths still applies to the delegate's tools), and nothing else of yours. ...
opencode finished in 11.3s. ...
(it said nothing at the end)
opencode exited 0.
It did work: it reported a session, a finished step or some usage.
Its last step ended "tool-calls" with 67 output token(s).
...
0 path(s) changed since the run started:
...
(the patch is empty: the tree is the start commit's)
```

**`delegate`'s own output does not say why.** `routemark progress --run` with the run id it printed
first, and `routemark report`, do:

```
It asked at 2026-10-01T16:23:10+00:00 for permission to use read, and opencode answered no for the user, as it does whenever nobody is there to answer. What it wanted to do: "{\"filePath\": \"/Users/walkthrough/routemark-walk-data/marker.txt\"}".
```

The other half of the grant is yours, in OpenCode's own settings file, `~/.config/opencode/opencode.json`
(on the rehearsal account OpenCode had made `opencode.jsonc` there instead; use the one that exists),
in its `permission` block, **with the absolute path**, because inside the sandbox `~` is the delegate's
private home:

```json
"permission": {
  "external_directory": {
    "/Users/walkthrough/routemark-walk-data/**": "allow"
  }
}
```

Claude Code should hand you those lines and never write the file itself (it is yours, and it can hold
keys). _Not rehearsed: the rehearsal did not change OpenCode's settings._ Then the run is carried on
with `routemark delegate --project "$BOX" --after` and its run id, with `--instruction` and a file
saying the folder is now allowed. If you stop here instead, abandon it with `routemark abandon --run`
and its run id.

---

## 6. Part B: the real thing, with Claude Code driving

This is the walk the charter's criterion is about: Claude Code driving the loop through the skills
you linked in step 3, on a project Routemark has not been told about, with you typing nothing but your
answers. Do it right after 4.1 and 4.2. First the project: a small one with one test and no git
repository yet, so that Claude Code has everything to do. These lines paste as they stand:

```
mkdir "$HOME/routemark-walk-b"
```

```
cd "$HOME/routemark-walk-b"
```

```
printf '# Routemark walk\n\nA scratch project for the release walk-through.\n' > README.md
```

```
cat > textkit.py <<'EOF'
def shout(text):
    """Return text in capitals with an exclamation mark."""
    return text.upper() + "!"
EOF
```

```
cat > test_textkit.py <<'EOF'
import unittest

from textkit import shout


class ShoutTest(unittest.TestCase):
    def test_shout(self):
        self.assertEqual(shout("hi"), "HI!")


if __name__ == "__main__":
    unittest.main()
EOF
```

Open Claude Code in that directory, in a new session, and say something like:

> Using Routemark, delegate a small task to OpenCode on this project: add a `first_word(text)`
> function to textkit.py, with a test. Review the result yourself and merge it if it is clean, then
> tell me what it cost.

What Claude Code should do, and what to watch for. First, adding the project; tick each as it
happens (the `routemark-setup` skill's "Add the project", which the loop skill's first step sends it
to):

- [ ] **It checks whether the project is added** (whether `routemark.toml` is there) before anything
  else.
- [ ] **It runs `git init` and the first commit itself**, since there is no repository, and tells you
  it did, and what it kept out of the commit (`__pycache__`, say). It never asks you to type them.
- [ ] **It runs `routemark project add` without `--yes`**, shows you the file it would create, says
  in its own words what open and sandboxed mean, and asks you which, and waits for your answer.
  Your prompt said to merge, and that is not an answer to this question: on the walk of 2026-10-01
  Claude Code took the default without asking, and the `routemark-setup` skill now says plainly not
  to. Then it runs it with `--yes` (and `--containment sandboxed` if you chose that).
- [ ] **It reads the project and proposes its checks** (`python3 -m unittest -q` here), having run
  them once, and explains in a sentence or two, with that example, what a check is: a command
  Routemark runs on the delegate's result before anything can merge, so a change that breaks the
  test does not merge unless that failure is accepted on the merge, with a reason that is kept; and
  that the hidden checks it writes per task add what those miss. It waits for your yes.
- [ ] **It writes the commands into `routemark.toml` itself** and shows you the `[checks]` lines.
- [ ] **You typed nothing but your answers, and edited no file.**

Then the loop:

- **Read the `routemark` skill first**, then `routemark-claude-code` before delegating, and follow the
  loop from them.
- **Ask you the things that are yours**: which model, whether to go ahead, whether to merge.
- **Estimate before delegating**, tell you the number, and pass `--estimate` and `--began`. Watch
  whether `--began` is when it actually started on the task, or later.
- **Write the contract and any hidden check in its scratch directory or `$TMPDIR`**, never in the
  project or your home, and dry-run a hidden check first.
- **Write at least one hidden check that tests `first_word` itself.** The project's only check is
  its test runner, and the only test of `first_word` would be the delegate's own, so a hidden check
  that calls the function and compares its output is what tests the delegate's work independently.
- **Run `delegate` in the foreground with the Bash tool's ten-minute timeout.** The
  `routemark-claude-code` skill also says to pass `--wait-up-to 9m`; with no launcher installed that
  is refused before anything starts (`` `--wait-up-to` works only with Routemark's launcher, and no
  launcher answers here. Nothing was started.``, then the command to run without the flag). Watch whether it reads that line and runs the command again
  without the flag, or stops to install the launcher (which waits for your yes, section 8).
- **Hand over, never run, the two in-person commands**: clearing a credential finding, and waiving a
  review.
- **Read out the delegate's figure as printed**: "Tokens moved to the delegate's plan: N (you estimated
  doing it yourself at M)", and not call it a saving.

---

## 7. What it shows you: the report and the console

After the merges:

```
routemark report
```

The rehearsal's report for the whole machine starts like this, in this release's words (the
rehearsal ran an earlier release; the counts are its own):

```
Routemark report for the whole machine.

Delegated tasks: 6: 3 merged at the first attempt, 1 merged after more than one, 2 abandoned (1 of them set aside: stopped, asked and not continued, or never ran), 0 in flight; 7 attempt(s) in all.
  Sent back by review: 1 attempt(s), in 1 task(s); 1 of those task(s) went on to merge.
  Failures: none.
  Attributed (the 1 that failed or were sent back): the delegate 1, Routemark 0, the task contract 0, the environment 0, unattributed 0.
  Routemark's or the contract's, of all 7 delegated attempt(s): 0, or 0.0%. Target (charter): under 10%.
  Overrides at a merge: 0 credential finding(s) cleared, 0 review(s) waived, 0 failed check(s) accepted. Stated, not counted as defects, and outside the share.
Your Controller's own usage per merged task: no figure: none of the 4 merged task(s) has one.
No direct work has been measured on this machine, so there is nothing measured to set beside it.
  4 merged task(s) have no figure, and absent is not zero. What their notes say: No figure: its records carry no Controller session. Absent is not zero.
```

The review that failed `$RUN2` in 4.9 is the one attempt sent back, and its task is the one merged
after more than one. It is not a failure.

**The line on your Controller's own usage is what to look at.** On the rehearsal there was no Claude
Code session on record (Part A was typed by hand), so it said absent, and why. After Part B it should
give Claude's own usage for the task Claude Code drove, read from its session. With no direct work
measured on this machine (`routemark direct begin` and `direct end`, which nothing in this walk does),
the line beneath it says nothing measured stands beside it: **absent is not zero**, and nothing is
netted.

Then the delegates' tokens, what delegates asked, the track record by harness, provider and model,
and the projects.

```
routemark console
```

It opens a page in your default browser (`--no-open` prints a one-time address to paste
instead) and ends with Ctrl-C in that terminal. The Overview tab on the rehearsal showed, from the top
(said here as this release shows it): **Claude's own usage per merged task** (named for the Controller
the figure was read from: Claude's after Part B; the rehearsal's by-hand runs, which no Controller
drove, read "Your Controller's own usage") with the same two sentences as the report; tiles for
waiting on you (0), running now (0), merged (4 of 6 tasks, 2 abandoned; 3 at the first attempt, 1 after more
than one), attempts per task (1.2), the delegate's tokens on those tasks (25k, with your estimate of
20,000 beside it and the cache reads beside it), and Routemark or contract (0.0% of all 7 delegated
attempts, target under 10%); then the tasks by day, the attempts that failed or were sent back and
whose they were, the delegates table (`kimi-code-plan-global/k3`, opencode, 5 tasks, 80% merged),
the projects with their disk use, and what finished since you last looked. Press Ctrl-C in the
terminal when you are done.

---

## 8. The launcher

_Written from the code and the setup skill, not rehearsed: installing a launchd agent was not done on
the rehearsal machine. Your walk is where it is first seen._

You need it only when a Controller runs in a sandbox of its own (Codex, Walk 2) and you want a
sandboxed project, or when a run will outlast one ten-minute call. It is software installed on the
machine, so it waits for your yes:

```
routemark launcher install
```

It prints what it would create, then asks:

```
Routemark's launcher is a small background service that macOS's launchd keeps running. It starts each delegate for Routemark, instead of the Controller starting it, so a delegate runs under Routemark's own conditions whichever Controller asked, and a Controller inside a sandbox of its own can still delegate to a sandboxed project (DELEG-10).
  the launchd agent:  /Users/walkthrough/Library/LaunchAgents/co.saar.routemark.launcher.<12 characters>.plist  (label co.saar.routemark.launcher.<the same 12>)
  its socket:         /Users/walkthrough/.routemark/launcher.sock  (owner-only; a sandboxed delegate cannot reach it)
  its log:            /Users/walkthrough/Library/Logs/routemark/co.saar.routemark.launcher.<the same 12>.log
  it runs:            <uv's Python for Routemark> -m routemark launcher serve  (Routemark 0.1.0b15)
Installing it runs: launchctl bootstrap gui/<your user id> /Users/walkthrough/Library/LaunchAgents/co.saar.routemark.launcher.<the same 12>.plist
Install Routemark's launcher? [y/N]
```

(the `<...>` parts are what your machine fills in). Answer `y`. It says `Installed, and answering as
Routemark 0.1.0b15. launchd keeps it running, and from now on ...` only once a launcher of this Routemark answers on the socket; if none answers within a
minute it says so, with its log. Any other answer creates nothing: `Nothing was installed. The launcher is
installed only when you answer yes yourself.`

**Claude Code must not answer that question for you**: if it runs `routemark launcher install`, it
should show you the plan and hand you the command. Once it is installed, `routemark delegate` says,
after the run id, `Handed to Routemark's launcher (pid ...): the delegate is process ..., the
launcher's child and not this command's. This command waits for it and says what it says.`, and
`--wait-up-to 9m` is accepted.

A project under iCloud Drive, Documents, Desktop or Downloads makes macOS ask whether the launcher's
Python (for example uv's `python3.13`, not Routemark by name) may read that folder: click Allow. The
walk's projects are directly in your home, so you should not see it.

To take it away again:

```
routemark launcher remove
```

It shows what it would delete and asks the same way.

---

## 9. What to bring back

The Part B project is the one that matters (section 6):

```
routemark report --project "$HOME/routemark-walk-b" --json > ~/walk-b-report.json
```

If you did Part A and section 5 as well, `$OPEN` and `$BOX` are set and these two add their reports:

```
routemark report --project "$OPEN" --json > ~/walk-open-report.json
```

```
routemark report --project "$BOX" --json > ~/walk-box-report.json
```

Bring the files back, along with:

- **What Claude Code made of anything that did not work**, and whether it was right.
- **Whether any path Routemark named in 5.1 did not exist.**
- **Whether Claude Code ever ran one of the two in-person commands itself**, or answered the
  launcher's question.
- **The headline after Part B**: the figure, and its notes, as printed.
- **The table below**, filled in as you go:

| Step | Worked / did not | What happened |
|---|---|---|
| 1.3 Claude Code run once, `~/.claude` exists |  |  |
| 2 `uv tool install routemark==0.1.0b15` |  |  |
| 3 `routemark skills install` found Claude Code |  |  |
| 4.1 `discover` on a bare machine |  |  |
| 4.2 Claude Code installed OpenCode; the PATH lines; the login |  |  |
| 4.3 `routemark try` |  |  |
| 4.4 the evaluation task |  |  |
| 4.5 `project add` open, and its checks |  |  |
| 4.6 `delegate`, judged in the same command |  |  |
| 4.8 the merge with the verdict on it |  |  |
| 4.9 MERGE-2, AUTO-4, a fail, `--after`, a finding accepted |  |  |
| 4.10 `report --project`, `disk`, `clean-up` |  |  |
| 5.1 `project add --containment sandboxed` |  |  |
| 5.2 a sandboxed delegation |  |  |
| 5.3 a check that could not read, then `readable` |  |  |
| 5.4 OpenCode's `external_directory` half |  |  |
| 6 Part B, Claude Code driving |  |  |
| 7 `report` and the console |  |  |
| 8 the launcher |  |  |

- **A short list of what got in your way**: anything unclear, anything you had to guess at, anything
  that took longer than it should have, anything you wished Routemark had just told you.

---

## 10. Putting the account back

Nothing in your real account was touched. When you are finished you can delete the whole fresh user
account in System Settings, which removes everything above in one go. If you would rather keep the
account and remove only Routemark, note where its state is **first**, while `routemark` is still
installed:

```
routemark home
```

```
routemark launcher remove
```

(only if you installed it in section 8)

```
routemark skills remove
```

It lists the links it would take away, from Claude Code and from Codex if Walk 2 linked them, and ends
`Nothing was taken away. Run routemark skills remove --yes to take away the link(s) above.`

```
routemark skills remove --yes
```

```
uv tool uninstall routemark
```

`Uninstalled 1 executable: routemark`. `skills remove` only takes away the symlinks; it never touches
the skills it copied into its own state home, and `uv tool uninstall` leaves the state home too.
Deleting the folder `routemark home` printed is yours.
