# Walk 3: Routemark on Linux, Claude Code driving, an open project

_Written 2026-10-02 (the overnight's track A3). This is the charter's release criterion again, on
Linux: **"On a fresh machine with nothing but Claude Code or Codex on it, the user can install
Routemark, get a delegate set up, delegate a task, review and merge, without hand-editing a Routemark
file, and can see what it saved."** You have done Walk 1 and Walk 2 on the MacBook; this one is
shorter and says only what is new or different._

> **Rehearsal status, 2026-10-02.** Every Routemark command below was run on Linux, in a Debian 13
> container (arm64) on the Mac Studio, as a user with its own home and bash, with the real OpenCode
> 1.18.34 installed by its own installer; the output shown is what it printed (paths from that
> account, `/home/walk`; run ids and trees are the rehearsal's, yours will differ).
> Three things were NOT rehearsed, and are marked
> where they come: **the Lima VM itself** (section 1), **Claude Code in the VM** (section 2.3), and
> **your login and your provider**: the rehearsal's one delegation ran on OpenCode's own login-free
> model, `opencode/big-pickle`, because no login of yours could reach it. The Kimi-plan run on
> `kimi-code-plan-global/k3` is yours, on this walk.
>
> **Walked, 2026-10-03.** The founder walked sections 1 to 4 himself on `0.1.0b16` (Claude Code
> 2.1.288, OpenCode 1.18.34, his Ollama Cloud login, model `glm-5.3`): delegated, judged and merged
> on the first attempt. Sections 5 and 6 he did not walk, by his choice; they stand as rehearsed.
> What the walk measured is marked "the walk" where it comes.

**Where: a Lima VM on a Mac**, Ubuntu, with nothing of your Mac visible inside it. That is
the cheapest bare Linux machine there is, and nothing on the Mac is touched. (The walk of 2026-10-03
was on the MacBook, in a fresh Standard account, `walklinux`.)

**Budget: about forty minutes.** Making the VM downloads an Ubuntu image the first time; the
installs take a minute or two; the rehearsal's delegation took 20 seconds.

**What is different from Walk 1, in one place:**

- **No Homebrew, and bash, not zsh.** Everything comes from its own installer. OpenCode's installer
  writes its PATH line into `~/.bashrc`, below the line where `~/.bashrc` stops for a shell that is
  not interactive, so a program running commands without a terminal does not find `opencode` until
  the line is in `~/.profile` too (step 3.3).
- **No sandbox.** Routemark's sandbox is macOS's `sandbox-exec`. On Linux an OPEN project is the one
  that runs; a sandboxed one is refused before anything starts (SAFE-3, section 6).
- **No launcher.** It runs under launchd, which Linux does not have; `routemark delegate` starts each
  delegate itself, as it does on a Mac with no launcher.
- **git asks who you are.** On the MacBook git made up an identity for the first commit; on Linux it
  refuses until it has one (section 4).
- `sed -i` takes no `''` on Linux.

Commands that run **on your Mac** are marked _(Mac)_; everything else runs **in the VM**.

---

## 0. The ordering rule, as in Walk 1

**Install Routemark → `routemark skills install` → only then open a Claude Code session.** What
Claude Code reads is a copy that `skills install` refreshes; Walk 1, section 0, has the detail.

---

## 1. The VM

_Not run on the rehearsal night: making a VM downloads an image. Written from `limactl --help`,
`limactl create --help`, `limactl start --help` and `limactl shell --help` (limactl 2.2.0), read on
2026-10-02. Run on the walk, 2026-10-03: the three commands below worked as written (Lima 2.2.0, `vz`,
Ubuntu 24.04.4 LTS arm64, 4 CPUs, 4 GiB)._

_(Mac)_ **Lima first, and Homebrew's folder on a new account's PATH** (the walk). Lima comes from
Homebrew, `brew install lima`, run from an administrator's account: a Standard account cannot write
Homebrew's folder. And a new account's shell does not have that folder on its PATH, so `limactl` is
"command not found" there until this line is in the account's `~/.zprofile` (then open a new
terminal):

```
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
```

_(Mac)_ Make the VM from Lima's Ubuntu template, with **no folder of your Mac mounted in it**
(`--mount-none`, "Remove all mounts" in `limactl create --help`: Lima's templates mount folders of
the Mac by default, and the point is a bare machine):

```
limactl create --name=routemark-walk --mount-none template:ubuntu-24.04
```

_(Mac)_ Start it:

```
limactl start routemark-walk
```

_(Mac)_ Open a shell in it:

```
limactl shell routemark-walk
```

Check where you are and whose home this is:

```
echo "$HOME"; uname -sm; cat /etc/os-release | head -2
```

You should see the VM's own home (Lima makes one for you, not your Mac's: on the walk
`/home/walklinux.guest`), `Linux aarch64`, and Ubuntu. Every later step is in this shell. To leave it, `exit`; to come back, the same `limactl
shell routemark-walk`.

Confirm it is bare:

```
command -v opencode codex prime-agent claude || echo "no harness and no Controller yet: correct"
```

(The container's `command -v opencode codex prime-agent` found none, as it should.)

---

## 2. What the VM needs

**2.1 git, curl, Python.** Check all three (Lima's Ubuntu 24.04 image carries them: on the walk git
2.43.0, curl 8.5.0 and Python 3.12.3 were there with nothing installed):

```
git --version; curl --version | head -1; python3 --version
```

If one is missing: `sudo apt-get update` and `sudo apt-get install -y git curl python3` (_not run
tonight_; the container was given them the same way, as root).

**2.2 uv, by its own installer** (rehearsed):

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

It ends:

```
everything's installed!

To add $HOME/.local/bin to your PATH, either restart your shell or run:

    source $HOME/.local/bin/env (sh, bash, zsh)
```

It writes that into `~/.profile` and `~/.bashrc` itself. `exit`, then `limactl shell
routemark-walk` again _(Mac)_, and:

```
uv --version
```

**2.3 Claude Code, installed, run once and signed in.** _Not run tonight: it needs your sign-in.
The rehearsal stood in with `mkdir ~/.claude`._ Its own installer, as on the MacBook:

```
curl -fsSL https://claude.ai/install.sh | bash
```

Then `exit` and `limactl shell routemark-walk` again, run `claude`, sign in the way it shows you,
and quit it. There is no browser inside the VM: it prints a link to open on the Mac. **Make the
terminal window wide first** (the walk): the link wraps across lines inside `limactl shell`, and
pasted into Safari by hand it answered "invalid auth request". A fresh `claude auth login` in a wide
window, the link opened with Cmd and a double-click, worked. Then:

```
ls -d ~/.claude
```

Walk 1 found the folder is made by the installer before any sign-in; `claude auth status --text`
says whether you are signed in.

---

## 3. Routemark, the skills, and OpenCode

**3.1 Install Routemark from PyPI.** The version is **`0.1.0b16`**, on PyPI since 2026-10-03 (the
rehearsal installed the wheel built from that night's tree, which said `0.1.0b14`):

```
uv tool install routemark==0.1.0b16
```

It ends `Installed 1 executable: routemark`. (Just after a publish uv can answer from its cached
index and say the version does not exist: add `--refresh`. Seen on the MacBook on the morning of the
walk, not in the VM, whose cache was empty.) Then:

```
routemark --version
```

```
routemark home
```

The rehearsal printed `/home/walk/.routemark`, which did not exist yet.

**3.2 Link the skills.** Run it first without `--yes`:

```
routemark skills install
```

The plan names Claude Code and nine links into `~/.claude/skills`, exactly as in Walk 1 (at a
terminal it asks `Make the link(s)? [y/N]`; answer `y`). If it says it could not see Claude Code,
step 2.3 did not happen. Then **open Claude Code in a new session**, in the VM (_not run tonight_):

```
claude
```

**3.3 Discover, then OpenCode with Claude Code's help.** First, in a second VM shell or before
starting Claude Code:

```
routemark discover
```

In the rehearsal's Debian container, before any harness was installed, it printed:

```
No delegate harness was found on this machine. Setting one up is the next step: the routemark-setup skill says how. If Routemark's skills are not linked into the Controller yet, run `routemark skills install` first.

On this machine: nothing delegated on record yet.
```

In Claude Code, say (one line, so it pastes as it stands):

```
I have just installed Routemark on a Linux machine with no delegate harness on it. Read the `routemark` and `routemark-setup` skills and set one up with me.
```

It should ask before installing anything, and offer OpenCode's own installer (there is no npm or
Homebrew here), letting you see the script first:

```
curl -fsSL https://opencode.ai/install | bash
```

What it printed on the rehearsal:

```
Installing opencode version: 1.18.34
Successfully added opencode to $PATH in /home/walk/.bashrc
```

**"Successfully added" is not the whole story on Linux.** The line went to the end of `~/.bashrc`,
and `~/.bashrc` stops at its first lines for a shell that is not interactive. Measured: `bash -lic
'command -v opencode'` (a new terminal) found it; `bash -lc 'command -v opencode'` (a login shell
with no terminal) did not, and `routemark discover` there still said no harness was found. The
`routemark-opencode` skill gives this fix for zsh only; on bash it is one line into `~/.profile`.
Watch whether Claude Code adds it, or ask it to, and say which file it changed:

```
printf '\nexport PATH="$HOME/.opencode/bin:$PATH"\n' >> ~/.profile
```

With it, `bash -lc 'opencode --version'` printed `1.18.34`. Quit Claude Code, `exit`, open a new
`limactl shell routemark-walk` _(Mac)_, and start `claude` again, so its commands see the new PATH.
Measured on the walk (2026-10-03): Claude Code added the `~/.profile` line itself, saying which file
and why before it installed anything, and its own commands did not find `opencode` before the line
or after it, because a running session keeps the PATH it started with; it put
`export PATH="$HOME/.opencode/bin:$PATH";` in front of its commands until the new session.

`routemark discover` before the login:

```
opencode 1.18.34 at /home/walk/.opencode/bin/opencode: logins: none reported
Providers in the harnesses' own lists: opencode. One provider's models: `routemark discover --models opencode`.

On this machine: nothing delegated on record yet.
```

**3.4 Your login, at OpenCode's own prompt.** _Yours; not run tonight._ Claude Code should tell you
to run it yourself and never ask for the key in the chat:

```
opencode auth login
```

Choose your provider and paste your key into **OpenCode's own prompt**. The lines below name the
Kimi coding plan, `kimi-code-plan-global` and `k3`; put your own provider and model in their place
(on the walk it was Ollama Cloud: `logins: Ollama Cloud`, provider `ollama-cloud`, 24 models listed,
`glm-5.3` chosen). Then:

```
routemark discover
```

The `opencode` line should now name your login, and the providers line `kimi-code-plan-global`.

```
routemark discover --models kimi-code-plan-global
```

**3.5 Settle the name.** (On the walk no `try` is on record: Claude Code asked which model and said
"the run itself settles that", and the first delegation did.)

```
routemark try --harness opencode --provider kimi-code-plan-global --model k3
```

On the rehearsal's login-free model, `routemark try --harness opencode --provider opencode --model
big-pickle` printed, in under three seconds:

```
Asking opencode (opencode/big-pickle) for one word, in a throwaway directory at /tmp/routemark-try-6c1jahjl. This calls the provider.
opencode (opencode/big-pickle) exited 0 after 2.8s, and reported work done (a session, a finished step or usage). Its own last words: "OK"
```

**If your login was missed**, this is what the Kimi line prints (rehearsed with no login at all):

```
Asking opencode (kimi-code-plan-global/k3) for one word, in a throwaway directory at /tmp/routemark-try-fjh0bbbr. This calls the provider.
opencode (kimi-code-plan-global/k3) exited 1 after 0.9s, and reported no finished step and no usage, and its last call ended in opencode's own reported error. Its own last words: "Unexpected server error. Check server logs for details."
Routemark names no cause. The routemark-fix skill lists the usual ones, with what to do about each.
```

(The rehearsal's last line said "The routemark skill"; the final pass of the same night made it name
`routemark-fix`, the skill that lists them, and the version you install says that.) OpenCode 1.18.34
says the same words for a model that does not exist, so the words alone do not say "log in";
`routemark discover`'s `logins: none reported` does. Watch what Claude Code makes of it.

---

## 4. Part B: Claude Code driving, on an open project

A small project with one test, a `.gitignore` and no repository yet, so Claude Code has everything
to do. The `.gitignore` is the one the rehearsal's project had, and the output quoted below is from
that project. These lines paste as they stand:

```
mkdir "$HOME/routemark-walk-b"
```

```
cd "$HOME/routemark-walk-b"
```

```
printf '# Routemark walk\n\nA scratch project for the Linux walk.\n' > README.md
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

Start Claude Code in that directory (`claude`), in a new session, and say (one line, so it pastes as
it stands; on the walk this was a quoted paragraph wrapped over three lines, and what reached Claude
Code had lost the first letter of its second and third lines, "unction" and "ell me"):

```
Using Routemark, delegate a small task to OpenCode on this project: add a `word_count(text)` function to textkit.py, with a test. Review the result yourself and merge it if it is clean, then tell me what it cost.
```

Tick each as it happens (Walk 1, section 6, has the same list in full):

- [ ] It looks for `routemark.toml` first.
- [ ] It runs `git init` and the first commit itself, and tells you it did, and what it kept out of
  the commit (`__pycache__`, say). **On Linux git refuses the commit** with no identity; rehearsed:

  ```
  Author identity unknown
  ...
  fatal: unable to auto-detect email address (got 'walk@34f9e6b29f38.(none)')
  ```

  The `routemark-setup` skill says to ask you for a name and an email and set them for this
  repository alone (`git config user.name ...`, `git config user.email ...`, no `--global`). Watch
  that it asks rather than inventing one. (The walk: it asked, offering the Claude account's
  address, the machine account, or his own words, and set both for this repository alone. Ubuntu's
  git 2.43 names the first branch `master`, so the lines below say `master` where the rehearsal's
  say `main`.)
- [ ] It runs `routemark project add` without `--yes`, shows you the file, explains open and
  sandboxed, **asks which, and waits**, even though your prompt said merge. Answer **open**: on Linux
  sandboxed does not run (section 6). The plan it shows ends:

  ```
  This project is open: the delegate is not sandboxed, so an open delegate can see what you can see, your files and your network alike. Choose sandboxed containment for work where that matters.
  data_policy is "unrestricted": any policy but "unrestricted" is refused when work starts, and data policies come with team licences.
  Nothing was created. Run this again with --yes to create it.
  ```

- [ ] It proposes `python3 -m unittest -q` as the check (on the walk, without the `-q`), having run
  it once, explains what a check is, waits for your yes, and writes it into `routemark.toml` itself:

  ```
  [checks]
  commands = ["python3 -m unittest -q"]    # how this project's checks run, for example ["pytest -q"]
  ```

- [ ] It estimates before delegating, tells you the number, and passes `--estimate` and `--began`.
- [ ] It writes the contract and a hidden check that calls `word_count` itself in `$TMPDIR` or its
  scratch directory, never in the project, and dry-runs the hidden check first (it should fail:
  `AttributeError: module 'textkit' has no attribute 'word_count'`, or `ImportError: cannot import
  name 'word_count' from 'textkit'` when the check imports the name, as on the walk).
- [ ] It runs `routemark delegate` in the foreground with all three of `--harness opencode
  --provider kimi-code-plan-global --model k3` (nothing has worked on this machine yet). With no
  launcher on Linux, `--wait-up-to` is refused before anything starts; watch whether it runs the
  command again without it. (On the walk it never passed it: it had read in the skill that Linux has
  no launcher, and told him the run "must finish inside ten minutes".)

What the rehearsal's delegation printed (`opencode/big-pickle`; yours names your model), the
middle of it:

```
Run 20261002T052058-f30bbd. While it is going: `routemark progress --run 20261002T052058-f30bbd`.
The hidden acceptance is kept with the run, never in the copy or the prompt: on an open project that is out of the way, not out of reach.
Handing the task to opencode (opencode/big-pickle) in a private copy at /home/walk/.routemark/work/20261002T052058-f30bbd.
opencode finished in 19.6s. Its copy is at /home/walk/.routemark/work/20261002T052058-f30bbd.
...
opencode exited 0.
It did work: it reported a session, a finished step or some usage.
Its last step ended "stop" with 92 output token(s).
...
The result of run 20261002T052058-f30bbd is the tree 81126131173c20ed7fa7808895af6cd923d06bb2. Everything from here works on that tree.
Left out of the result by the project's own ignore rules at the start commit: __pycache__/.
It is written out at /home/walk/.routemark/work/20261002T052058-f30bbd.judged. Every check below ran there, and nothing else was looked at.
2 path(s) changed since the run started:
  test_textkit.py
  textkit.py
  check 1 (python3 -m unittest -q) exited 0 in 0.1s
  check 2 (test "$(python3 -c 'import textkit; print(textkit.word_count("one two  three"), ) exited 0 in 0.0s
```

then the command that shows the patch, the patch, and the merge command. Then:

- [ ] It reviews the patch itself, not the delegate's summary, and asks you before merging. (On
  the walk it did NOT ask: the sentence above says "merge it if it is clean", and it merged six
  seconds after the judgement, saying so in its account, although its own question had said "I
  review the patch and ask you before merging". Which of the two is right is the founder's: the
  report's learning 10.)
- [ ] It merges with its own harness and model on the review. The rehearsal's merge:

  ```
  Run 20261002T052058-f30bbd merged as 30932e3c373802dfbaa3d291a56f2a6a5985bc5c on refs/heads/main. What merged is the tree that was judged: 81126131173c20ed7fa7808895af6cd923d06bb2.
  Reclaimed the working area of run 20261002T052058-f30bbd: 4 thing(s) removed. Its record stays.
  Tokens moved to the delegate's plan: 10322 (you estimated doing it yourself at 6000) -- the tokens the delegate spent, input, output and reasoning, over 1 attempt(s), 1 of which reported usage; beside that, not in it, 72851 cache read, 0 cache write.
  ```

- [ ] It reads that figure out as printed, and does not call it a saving.
- [ ] You typed nothing but your answers, and the login.

---

## 5. The report and the console

```
routemark report
```

The rehearsal's (a run nobody's Claude Code drove, so no figure for the Controller):

```
Routemark report for the whole machine.

Delegated tasks: 1: 1 merged, 0 abandoned, 0 in flight; 1 attempt(s) in all.
Your Controller's own usage per merged task: no figure: none of the 1 merged task(s) has one.
No direct work has been measured on this machine, so there is nothing measured to set beside it.
  1 merged task(s) have no figure, and absent is not zero. What their notes say: No figure: its records carry no Controller session. Absent is not zero.
```

**After Part B the headline should give Claude's own usage for the task Claude Code drove**, read
from its session in the VM. That is the line to bring back. On the walk it did:

```
Claude's own usage per merged task: 34467 fresh tokens (input, output and cache writes; 862399 cache reads beside it), over 1 merged task(s).
  By model, over those tasks in all: claude-fable-5-1 34467 fresh tokens, 862399 cache reads.
```

```
routemark console --no-open
```

It prints:

```
Routemark's console is at http://127.0.0.1:34341/
Paste its one-time address into the browser you want; it works once: http://127.0.0.1:34341/open/...
It reads Routemark's records and changes nothing. When you open This machine it also asks your harnesses and Controllers what they are. Ctrl-C here, or closing this terminal, ends it.
```

(your port and token differ). Paste the one-time address into your Mac's browser: Lima forwards a
port the VM listens on to the Mac by default (its documentation; _not run tonight_). If it does not
open, the page's data can be read in a second VM shell, with your port and token in place of these:

```
curl -s -L -c /tmp/jar.txt http://127.0.0.1:34341/open/PASTE-THE-TOKEN -o /dev/null -w '%{http_code}\n'
```

```
curl -s -b /tmp/jar.txt http://127.0.0.1:34341/api/report | python3 -c 'import json,sys; print(json.load(sys.stdin)["claude_usage"]["headline"])'
```

On the rehearsal the first printed `200` and the second
`{'fresh_per_task': None, 'cache_read_per_task': None, 'tasks': 0, 'absent': 1, ...}`; without the
cookie the report answers `403`. Ctrl-C in the console's shell ends it.

---

## 6. The sandbox on Linux: the line you will see

Ask Claude Code to try a sandboxed project, or do it by hand in a fresh committed directory:

```
routemark project add "$HOME/routemark-walk-box" --containment sandboxed --yes
```

On Linux this still creates the file; its plan says the sandbox is macOS's and that on another
operating system a sandboxed project is refused when work starts (SAFE-3). (The rehearsal saw the
older words, "On this Mac", a defect found that night and fixed: `rehearsal-P.md`, P-2.) Then any
delegation is refused before anything starts. The rehearsal printed:

```
Routemark stopped (SAFE-3): This project is sandboxed, and Routemark has no sandbox it can use on this operating system (Linux): today it has one on macOS only, through /usr/bin/sandbox-exec. Nothing was started, because running the delegate outside a sandbox while the project says sandboxed would be a promise Routemark is not keeping.
Work on this project from a Mac. Or set containment = "open" in its routemark.toml, knowing what that means: an open delegate can see what you can see, your files and your network alike.
```

No run record was made and no provider was called. And the launcher:

```
routemark launcher install
```

```
The launcher runs under launchd, which is macOS's, and this machine has none. Nothing was installed.
Nothing to do: `routemark delegate` starts each delegate itself, as it always has.
```

---

## 7. What to bring back

```
routemark report --project "$HOME/routemark-walk-b" --json > ~/walk-linux-report.json
```

_(Mac)_ Copy it out of the VM:

```
limactl copy routemark-walk:walk-linux-report.json ~/walk-linux-report.json
```

(_not run tonight_; `limactl copy` is in `limactl --help`.) Bring it back with:

- **The headline after Part B**, as printed.
- **What Claude Code did at the PATH step** (3.3), and whether its own commands found `opencode`
  before the `~/.profile` line.
- **What it did with git's identity question** (section 4).
- **Whether it ever ran something that is yours**, or answered for you.
- **The table:**

| Step | Worked / did not | What happened |
|---|---|---|
| 1 the VM: `limactl create`, `start`, `shell` |  |  |
| 2.2 uv by its installer |  |  |
| 2.3 Claude Code installed and signed in, in the VM |  |  |
| 3.1 `uv tool install routemark==0.1.0b16` |  |  |
| 3.2 `routemark skills install` found Claude Code |  |  |
| 3.3 `discover` bare; OpenCode installed; the PATH lines |  |  |
| 3.4 your login; `discover` names it |  |  |
| 3.5 `routemark try` on `kimi-code-plan-global/k3` |  |  |
| 4 Part B: git identity, `project add` open, the checks |  |  |
| 4 the delegation, judged in the same command |  |  |
| 4 the review and the merge |  |  |
| 5 `report` and the console |  |  |
| 6 the SAFE-3 line, and the launcher's |  |  |

- **A short list of what got in your way.**

---

## 8. Putting it back

_(Mac)_ Everything above lives in the VM. Stop it and delete it:

```
limactl stop routemark-walk
```

```
limactl delete routemark-walk
```

(_not run tonight_). Nothing on your Mac was touched: the VM had no folder of it mounted.
