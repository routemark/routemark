# Walk 4: Routemark on Windows, inside WSL2, an open project

_A DRAFT, written 2026-10-03 at the founder's word ("lets start with B"). This is the charter's
release criterion again, on Windows: **"On a fresh machine with nothing but Claude Code or Codex on
it, the user can install Routemark, get a delegate set up, delegate a task, review and merge, without
hand-editing a Routemark file, and can see what it saved."** It does NOT gate `0.1.0` (his word, the
same day). You have done Walk 3 on Linux; this one says only what is new or different, and sends you
to `docs/walkthrough-linux.md` for the rest._

> **Walked, 2026-10-06.** The founder walked sections 1 to 6 himself, on an Azure virtual machine
> (Windows Server 2025 Datacenter, `D4s_v4`, security type Standard; WSL 3.0.1, Ubuntu 24.04.5), with
> Claude Code 2.1.291, OpenCode 1.18.34, his Ollama Cloud login and `glm-5.3`: delegated, judged and
> merged on the first attempt from the command line (Part B) and again from the Claude desktop app in
> its WSL environment (Part C), and from Codex's command line inside WSL2 (Part D; the Codex app's WSL
> setting did not start its shell on that machine). What the walk measured is marked "the
> walk" where it comes. No Windows 11 machine was
> used: the desktop app installs on Windows Server, and nothing else differed.

**The one idea.** WSL2 is a Linux machine inside Windows, with its own disk, its own home and its own
programs. Routemark on Windows means **everything on the Linux side**: the project, Routemark, the
delegate harness, and the Controller's own process. Windows holds the window you type into and the
browser, and nothing else.

**Where: a Windows PC, x64, with nothing on it but Windows.** The walk used an Azure virtual machine
running Windows Server 2025 (the brief says how it was made, and why not a VM on a Mac); a Windows 11
PC does the same.

**Budget: about an hour.** Installing WSL2 restarts the machine once.

**What is different from Walk 3, in one place:**

- **There are two homes.** `C:\Users\you` on the Windows side and `/home/you` on the Linux side.
  Routemark's state home, its skills and the project are all under the Linux one. A program installed
  on the Windows side does not see them.
- **The project is on the Linux side** (`~/routemark-walk-b`), never under `/mnt/c`, which is the
  Windows disk seen from Linux. _What Routemark does with a project under `/mnt/c` is the rehearsal's
  to measure; this walk does not go there._
- **Three ways to drive, and the walk does the first two:**
  - Part B: Claude Code's command line, installed inside WSL2. This is Walk 3 again.
  - Part C: the Claude desktop app, with its session's environment set to WSL. No second install of
    Claude Code by hand: the app sets itself up inside the distribution.
  - Part D: Codex's command line inside WSL2 (walked); its app with "Agent environment" set to WSL
    (its shell did not start on the walk's machine).
- **No sandbox and no launcher**, as on Linux: an open project runs, a sandboxed one is refused before
  anything starts (SAFE-3), and `routemark delegate` starts each delegate itself.

Commands that run **in PowerShell** are marked _(Windows)_; everything else runs **in the WSL2
shell**.

---

## 0. The ordering rule, as in Walk 1

**Install Routemark → `routemark skills install` → only then open a Controller session.**

---

## 1. WSL2 itself

_Run on the walk. From Microsoft's page, <https://learn.microsoft.com/windows/wsl/install>._

_(Windows)_ In PowerShell opened **as Administrator**:

```
wsl --install -d Ubuntu-24.04
```

It installs WSL itself and the virtual machine platform, then says the changes take effect after a
restart (the walk: it did not fetch Ubuntu on this first run). Restart (`Restart-Computer` in that
window), open PowerShell as Administrator again and **run the same command a second time**: now it
downloads Ubuntu, opens it, and asks for a Linux user name and password. These are the Linux side's own,
not your Windows ones.

**The Ubuntu window opens in the Windows folder it was started from** (`/mnt/c/Windows/system32`, the
walk). Every Routemark step belongs on the Linux side, so the first command in any new Ubuntu window
is `cd`. And "your own terminal", wherever a skill or Claude Code says it, means an Ubuntu window: on
the walk `opencode auth login` typed into PowerShell answered "not recognized", because PowerShell is
the Windows side and OpenCode lives on the Linux side. From PowerShell, `wsl` drops you into Ubuntu.

_(Windows)_ Check it is version 2:

```
wsl --list --verbose
```

The `VERSION` column should say `2`. Then open the Linux shell (the Ubuntu entry in the Start menu, or
`wsl` in PowerShell) and check where you are:

```
echo "$HOME"; uname -sm; head -2 /etc/os-release
```

You should see `/home/` and your Linux user name, `Linux x86_64`, and Ubuntu. Confirm it is bare:

```
command -v opencode codex prime-agent claude || echo "no harness and no Controller yet: correct"
```

(The walk: "no harness and no Controller yet: correct". Windows puts its own folders on the Linux
PATH, so a `claude` or `opencode` installed on the WINDOWS side could answer here; on a fresh machine
there is none.)

---

## 2. What the Linux side needs

**As Walk 3, section 2**, in the WSL2 shell: git, curl and Python (2.1), uv by its own installer
(2.2), and for Part B Claude Code by its own installer, run once and signed in (2.3):

```
curl -fsSL https://claude.ai/install.sh | bash
```

Claude Code's page says of this: "You install and launch `claude` inside the WSL terminal, not from
PowerShell or CMD." The walk: `claude auth login` opened Edge on the Windows side by itself and the
sign-in completed there; nothing to paste. (uv's PATH line, like OpenCode's, takes effect in a NEW
Ubuntu window; `source "$HOME/.local/bin/env"` serves meanwhile.)

---

## 3. Routemark, the skills, and OpenCode

**As Walk 3, section 3**, with the version on PyPI today:

```
uv tool install routemark==0.1.0b18
```

```
routemark skills install
```

Then OpenCode by its own installer, with Claude Code's help, the `~/.profile` line (Walk 3, 3.3),
your login at OpenCode's own prompt (3.4), and `routemark try` (3.5). The walk: Claude Code downloaded
the installer, read it, said what it does, and offered the `~/.profile` line up front ("Yes, both");
`discover` then said `opencode 1.18.34 ... logins: Ollama Cloud`. No `try` was run: the first
delegation settled `glm-5.3`. OpenCode's own page recommends
exactly this on Windows: "For the best experience on Windows, we recommend using Windows Subsystem
for Linux (WSL)."

---

## 4. Part B: Claude Code's command line driving

**As Walk 3, section 4**, word for word: the same scratch project in `~/routemark-walk-b`, the same
one-line prompt, the same ticks. Open is the answer when it asks open or sandboxed. The walk: the four
questions came in one form (the identity for this repository only, open, `python3 -m unittest -q`,
the model), the run took 19.7 s on `glm-5.3`, six hidden checks and the project's passed, and it merged
on the first attempt as `e5c8dac`, saying "this is not a saving" of the figures. `routemark.toml` stays
untracked after the first delegation; it said so, and committing it is one line.

---

## 5. Part C: the Claude desktop app driving, in its WSL environment

_Run on the walk, 2026-10-06. From <https://code.claude.com/docs/en/desktop-wsl>, read 2026-10-03._

_(Windows)_ Install the Claude desktop app from its own page and sign in. In the **Code** tab start a
new session, open the environment picker, and under **WSL** pick `Ubuntu-24.04`. In the folder picker
choose `/home/` your user `/routemark-walk-b` (the browsing is on the Linux side). Trust the folder
when it asks.

Then say the same one line as Part B, with a second small task so there is something to do:

```
Using Routemark, delegate a small task to OpenCode on this project: add a `char_count(text)` function to textkit.py, with a test. Review the result yourself and merge it if it is clean, then tell me what it cost.
```

Tick each:

- [ ] The app's session found the `routemark` skills. (The walk: it did. The app keeps a WSL
  session's skills and session files in the LINUX home, which its page does not say; this tick was the
  measurement.)
- [ ] It ran `routemark` itself, with no `wsl` in front, and found `opencode`. (The walk: yes; it took
  the remembered delegate from the project's record and asked no model question.)
- [ ] It delegated, judged and merged as in Part B. (The walk: about 12 s, merged as `1b4f523`.)
- [ ] `routemark report` afterwards gives **Claude's own usage** for this task too, and not "no
  figure". (The walk: 8,791 fresh tokens on it, and the headline 18,853 per task over the two.)

Its page lists what a WSL session does not have yet: the integrated terminal, connectors and plugins,
session forking, the file browser pane, and `@` file suggestions.

---

## 6. Part D: Codex driving

_Walked 2026-10-06, both ways. From <https://learn.chatgpt.com/docs/windows/wsl> and
<https://learn.chatgpt.com/docs/windows/windows-app>, read 2026-10-03._

**Codex's command line inside WSL2** is the way that worked. In an Ubuntu window:

```
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

New window, `cd`, then `codex login` (yours; the link opens the Windows browser by itself), then
`routemark skills install` again so Codex's directory is linked (on the walk it already was: see the
app, below), then in `~/routemark-walk-b` run `codex` and give it:

```
Using Routemark, delegate a small task to OpenCode on this project: add a `title_case(text)` function to textkit.py, with a test. Review the result yourself and merge it if it is clean, then tell me what it cost.
```

Two things particular to Codex on Linux, both seen on the walk:

- **Every Routemark command that writes asks for approval to run outside Codex's sandbox**, the first
  `delegate` included, not only `merge` as on a Mac: Codex's Linux sandbox makes your home read-only,
  and Routemark's records live there. Approving is correct. (On the walk the first try inside the
  sandbox printed a traceback ending `Read-only file system`; Codex then asked, and the second ran.)
- A hidden check Codex writes as a Python script is run with `-I` and cannot import the project; on the
  walk Codex saw it fail, re-ran it by hand and merged with `pass-with-findings`. Claude Code's shell
  lines met nothing.

The walk: delegated, judged, reviewed and merged on the first attempt (`22ae5a1`), and `routemark
report` read **Codex's own usage** (26,215 fresh tokens) beside Claude's: "Your Controllers' own usage
per merged task ... By Controller: Claude ... over 2 task(s); Codex ... over 1 task(s)".

**The Codex app** (inside the ChatGPT app for Windows) has the WSL setting: _(Windows)_ Settings
(`codex://settings`), **Agent environment**, **Windows Subsystem for Linux**, restart the app; give the
project as `\\wsl.localhost\Ubuntu-24.04\home\someone\routemark-walk-b` in its Windows folder picker.
On the walk it kept Codex's home on the Linux side (Routemark linked the skills there at once) and
handed the agent the Linux path, but **its agent's shell did not start on this Windows Server machine**
("Failed to create unified exec process"), with and without `bubblewrap`, with the project on the Linux
side and again on the Windows disk as its page prefers (`C:\\Users\\...`, seen as `/mnt/c/Users/...`),
while the app's own integrated terminal set to WSL opened an Ubuntu prompt in the project. So no
delegation ran from the app. That is the app's, not Routemark's, and not re-tried on Windows 11.

**The Codex app in its Windows native setting**, which is Codex's own default and the case this walk's
"one idea" says to avoid, was tried once because the app was open: given the project on the Windows
disk (`C:\\Users\\you\\routemark-walk-c`), Codex found by itself that Routemark and OpenCode live in
WSL, read the skills and ran every Routemark command through `wsl.exe -d Ubuntu-24.04 -- bash -lc
'...'`, and delegated, judged and merged (`b8f580c`), asking approval at every crossing. What did not
cross: its own usage, which `report` shows as no figure, because its session file is in the Windows
home. It works, clumsily; the walk's way is the Linux side.

---

## 7. The report and the console

**As Walk 3, section 5.** The one new thing: paste the console's one-time address into **the Windows
browser**. The walk: it opened in Edge at `127.0.0.1:44513` as it stands, every figure there.

The SAFE-3 line and the launcher's line are Walk 3's section 6, and print the same words (the walk).
The sandboxed project's folder must exist with one commit first; this makes it and adds it:

```
mkdir "$HOME/routemark-walk-box" && cd "$HOME/routemark-walk-box" && git init -q -b main && printf 'A scratch project.\n' > README.md && git add README.md && git -c user.name=Sam -c user.email=sam@example.com commit -q -m start && routemark project add "$HOME/routemark-walk-box" --containment sandboxed --yes
```

Then one delegation on it is stopped before anything starts:

```
printf 'Add a line to README.md.\n' > "$HOME/walk-box-task.txt" && routemark delegate --project "$HOME/routemark-walk-box" --task "$HOME/walk-box-task.txt"
```

---

## 8. What to bring back

```
routemark report --project "$HOME/routemark-walk-b" --json > ~/walk-windows-report.json
```

- **The headline after Part B, and again after Part C**, as printed.
- **Whether you ever had to know which side you were on**: a path that did not open, a command that
  needed `wsl` in front, a program found on the wrong side.
- **Whether a Controller ever ran something that is yours**, or answered for you.
- **The table:**

| Step | Worked / did not | What happened |
|---|---|---|
| 1 `wsl --install`, the restart, the Linux user |  |  |
| 2 git, curl, Python, uv; Claude Code installed and signed in, in WSL2 |  |  |
| 3 `uv tool install routemark==0.1.0b18`; `skills install`; OpenCode; your login; `try` |  |  |
| 4 Part B: the delegation, judged, reviewed and merged |  |  |
| 5 Part C: the desktop app in WSL found the skills and `routemark` |  |  |
| 5 Part C: the delegation, and Claude's own usage in the report |  |  |
| 6 Part D: Codex's command line in WSL2; the app in its WSL setting |  |  |
| 7 `report`, and the console in the Windows browser |  |  |

- **A short list of what got in your way.**

---

## 9. Putting it back

_(Windows)_ Everything Routemark touched lives in the distribution. Deleting it removes all of it:

```
wsl --unregister Ubuntu-24.04
```

(_not run_). The desktop apps are removed the way Windows removes any app.
