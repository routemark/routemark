---
name: routemark-opencode
description: Use when setting OpenCode up as a delegate, or after a run with it failed.
---

# OpenCode

This skill is for the Controller: the powerful model holding the work, with
the user beside it. It is not for a delegate, even where OpenCode itself is
the subject -- if you are a delegate reading this, stop, it is not your work.

OpenCode is a coding-agent CLI. This skill is what the Controller needs to set
it up, recognise what Routemark runs, and repair it with the user.
Read [REPORT.md](REPORT.md) before recommending OpenCode for a task
-- it says what OpenCode is good and bad at, and what is not known yet.

Every step below says what it does before doing it. Nothing here is silent.

## Install

Only with the user's agreement, and only after telling them exactly what will
run. OpenCode ships three real install paths; use whichever the user already
has tooling for, and say so:

- `npm install -g opencode-ai` (or `pnpm add -g opencode-ai`, `bun install -g
  opencode-ai`).
- `curl -fsSL https://opencode.ai/install | bash` -- OpenCode's own installer
  script, for a machine with no Node toolchain. Read the script or point the
  user at it before running a pipe-to-shell install; do not just paste it in.
- `brew install sst/tap/opencode` on a Mac with Homebrew already set up.

The first two work on macOS and Linux alike. On Linux the installer script
unpacks with `tar` and needs `curl`; on macOS it unpacks with `unzip`.

**OpenCode's own installer may leave it on nobody's PATH.** It puts OpenCode in
`~/.opencode/bin` and adds that folder to the shell's start-up file, if it
finds one. On a fresh account it may find none, and then says so:

```
No config file found for zsh. You may need to manually add to PATH:
  export PATH=/Users/<name>/.opencode/bin:$PATH
```

Then `opencode` is not found and `routemark discover` says no harness was
found. With the user's agreement, add the line to **both** of zsh's start-up
files, `~/.zshrc` and `~/.zprofile`, and say which files you changed:

```
printf '\nexport PATH="$HOME/.opencode/bin:$PATH"\n' >> ~/.zshrc
printf '\nexport PATH="$HOME/.opencode/bin:$PATH"\n' >> ~/.zprofile
```

Both, because a login shell that is not interactive reads `~/.zprofile` and
not `~/.zshrc`. Measured: REPORT.md, "Moved from the skill: what was measured". A program that runs
commands without a terminal, a Controller's shell tool among them, may start
its shell either way. So when the installer
DID add its line somewhere, check that `~/.zprofile` has it too.

**With bash, the usual shell on Linux**, the installer adds its line to the
first file of its own list that exists, and to that one alone: `~/.bashrc`,
`~/.bash_profile`, `~/.profile`, then two files under `$XDG_CONFIG_HOME/bash/`
(it says `No config file found for bash` when there is none). A login shell
that is not interactive reads the first of `~/.bash_profile`, `~/.bash_login`
and `~/.profile` that exists, and not `~/.bashrc`. Measured: REPORT.md, "Moved
from the skill: what was measured". So, with the user's
agreement, add it to `~/.profile` (to the first of `~/.bash_profile` and
`~/.bash_login` that exists instead, since bash then reads it and not
`~/.profile`), and to `~/.bashrc` when the installer found no file at all, and
say which files you changed:

```
printf '\nexport PATH="$HOME/.opencode/bin:$PATH"\n' >> ~/.profile
```

Then ask the user to open a new terminal and to quit and restart you, so the
commands you run see the new PATH.

After install, confirm it worked with `opencode --version` (record what it says,
never compare it to anything). OpenCode keeps its files in the same places on
macOS and Linux: its settings under `~/.config/opencode`, and its data under
`~/.local/share/opencode`. Nothing records the install itself: what is installed
is discoverable from the machine, and what did real work is remembered as a
`used` entry (DISC-2; `routemark discover`).

## Configure a provider (a guarantee)

Run `opencode auth login`. This is interactive **in OpenCode's own terminal
session**, not through Routemark: it lists providers, and depending on the
one chosen either opens a browser for an existing subscription's OAuth login
or prompts for an API key to be typed directly into OpenCode's own prompt.

**Never** ask the user for a key or token in chat, and never put one in a
Routemark file, a task contract, an environment variable Routemark sets, or
anywhere else Routemark's own process would see it. If a provider needs an
API key, tell the user to run `opencode auth login` themselves (or hand them
the command to run in their own terminal) and answer OpenCode's own prompt.
Routemark's job ends at "run this command"; the credential's value never
passes through the Controller.

`opencode auth list` shows which providers have credentials and of what kind
(subscription vs. API key), never the value; `routemark discover` reads this
same listing. A login this lists is not a promise it still works: a token can
expire or be revoked between the listing and the run, and the run then fails
with OpenCode's own words saying it is not logged in -- that is the real
answer, not a bug in what discovery said.
`opencode auth logout [provider]` removes one. On OpenCode 2.0 the listing is a
table (a name, a label, then `stored` or `environment`), and asking it starts
OpenCode's background service, which is left running (`opencode service
status` says where).

## What else OpenCode has configured, and how to see it

What the harness has configured, its delegate has: its tools, its command-line
tools and its MCP servers are OpenCode's own configuration and the user's, and
Routemark neither reads them nor passes them anywhere. If the task in front of
you needs one, settle it with the user **before** the work is delegated, not
after a wasted attempt (the founder, 2026-09-21). To see what is there:

```
opencode mcp list
```

It names the MCP servers OpenCode has, local and remote, and whether each is
enabled. `~/.config/opencode/opencode.json` is where they and the user's own
`permission` limits live; it is the user's file to change, never yours, and it
can hold keys, so do not open it to read one back to them. A delegate carries
those same permission limits: on the first real sandboxed run the user's own
`permission` block rejected a write before the sandbox was even reached.

## Launch without interaction

The Controller does not launch OpenCode itself: `routemark delegate` does, in
the private copy, with `PWD` set to that copy (see the traps in
[REPORT.md](REPORT.md): OpenCode trusts `PWD` over its real directory, and a
session belongs to the directory it was created in). This is what it runs, so
you can recognise it and reproduce a failure by hand with the user. The task
goes on standard input, not the command line (2026-09-20 pilot 2, finding N:
a task on the argv is readable by every user of the machine through `ps`, and
a `pkill -f` matching any phrase of it ends the run from outside its own
process tree with nothing said):

```
<executable> run --model <provider>/<model> --format json --thinking
```

with the task text piped to it on standard input. `--format json` makes the
run's output a stream of JSON objects, one per line, which is what Routemark
reads. `--thinking` only has OpenCode print the model's thinking, as
`reasoning` events; it changes nothing in what is asked of the model (read in
OpenCode's source at 1.18.32, `cli/cmd/run.ts`).

Routemark always passes `--thinking`, which OpenCode has had since 1.1.50. On
an older OpenCode every run ends at once with OpenCode's own error, which
Routemark quotes; the answer is to update OpenCode.

**An effort level** (`routemark delegate --effort <level>`, and `routemark try
--effort <level>` to try one first) reaches OpenCode as the `#variant` suffix of
its model, `--model <provider>/<model>#<level>`: 2.0 has no `--variant` flag, and
its own help says "Model to use in the format provider/model#variant". OpenCode
keeps a table of the levels each model has and checks the level against it
before any provider is called. Measured on 2.0.31 (2026-10-18): `low`, `high`
and `max` on most models tried, `gpt-oss:20b` without `max`, and none with
`none`, `minimal`, `medium` or `xhigh`; Routemark lists none of this and passes
any word. A level the model does not have ends the run at once: exit 1, no work,
and OpenCode's own error `provider.no-route` "Variant unavailable for
<provider>/<model>: <level>", which `delegate` prints. Routemark names no cause:
the attempt did no work, and you name whose that was with `routemark attribute`
(by the founder's rule of 2026-10-08 an attempt refused before any work, over a
level, is the environment's, not the delegate's). Then run it again without
`--effort`, or with a level the model has. A level it has runs as the
model does. Nothing OpenCode prints says which level it used, so the run records
only the level passed (`effort`) and never `effort_applied`; the reasoning count
does not settle it either (one free model's rose with the level, from 81 tokens
at `low` to 382 at `max`; `glm-5.3-flash` through `ollama-cloud` reported 0 at
every level). A high level costs the delegate's own tokens and time: asked for
hard arithmetic at `max`, the same free model spent 66,761 reasoning tokens over
seven minutes, its first step ending `length` (see the table below).

Without `--auto`, a permission OpenCode would otherwise ask about is rejected
rather than waited on, so a run does not hang on a missing terminal. In the
kept log its notice is one line that is not JSON, such as `permission
requested: read (secrets.env); auto-rejecting`: it names the PERMISSION and the
pattern asked about; the `tool_use` event names only the tool. By default that
refusal ENDS the run: the refused tool call is followed by one finished step
and nothing more, and the run exits 0 (seen: REPORT.md, "Moved from the skill: what was measured"). So a task that needs such a permission
comes back having done less than asked, often stopped partway, which is a
finding for the reviewer to see, and the user's own `permission`
block is part of what decides that. "What can end or stall a run early",
below, says what is asked about and what changes it. (Read in the same source
and not seen: one ask is never answered and waits with no time limit, the one
made by a sub-agent of an EARLIER run that a continued run resumes by its id.)

**Why the contract names the ask folder only as `$ROUTEMARK_ASK_DIR`.** Routemark
tells every delegate how to ask its Controller something (the loop skill's
REFERENCE.md, section 5b): write a question file in the run's ask folder and wait for the
answer beside it, with `mkdir`, `printf`, `mv` and `cat`. That folder is outside the copy.
OpenCode's shell tool looks at the paths a file command (`cd`, `cp`, `mv`,
`mkdir`, `cat` and the like) names, and asks the user's `external_directory`
permission for one outside the project, which unattended is a no that by
default ends the run. An argument with a `$` in it is not resolved and so is
not asked about, so the paragraph always
writes the folder as `"$ROUTEMARK_ASK_DIR"`, and a delegate that spelt the path
out would be refused (where that was read, and what the 0.1.0b6 trial showed:
REPORT.md, "Moved from the skill: what was measured").

**A `readable` folder needs the user's allow in OpenCode's settings as well.**
`readable` in the project's `routemark.toml` opens Routemark's fence and nothing
else. Unattended, OpenCode still refuses a read of that folder, or a command
that names it, under `external_directory`, whatever `readable` says. So when
you ask the user for a `readable` folder, ask in the same sentence for the
other half: an allow for that folder in the `permission` block of their own
`~/.config/opencode/opencode.json`, which they write and never Routemark:

```json
"permission": {
  "external_directory": {
    "/Users/<them>/that-folder/**": "allow"
  }
}
```

**With the absolute path**: inside the sandbox `~` is the delegate's private
home beside its copy, so a `~/...` pattern never matches the user's folder.
Show them the lines, wait for them to say it is saved, and check with
`grep -c external_directory ~/.config/opencode/opencode.json` before the
continuation: a count, never a line of a file that can hold keys (measured:
REPORT.md, "Moved from the skill: what was measured"). Routemark's own checks are not under OpenCode's rule and read a `readable`
folder as soon as it is listed.

## Inside a sandbox

**Pi and Prime are the harnesses that run on sandboxed projects. OpenCode 2.0
runs on open projects and, in a container, on image projects; on a sandboxed
project it does not, until OpenCode offers a way to run without a
listener**: it starts a server that listens on a port, which the sandbox does
not allow (measured, below). Measured again on 2.1.3 (2026-10-31, a login-free
model): with `--standalone` its server's bind was refused and the run did no
work. For a sandboxed project's task, offer the user Pi or Prime (`routemark-pi`,
`routemark-prime`), or ask whether the project should be open or an image
project, where OpenCode runs in a container ("Inside an image", below), which is
theirs to decide. An older OpenCode 1.x still runs sandboxed,
as follows. On 2.0 a delegate paid by a subscription login (a plan's browser
sign-in through `opencode auth login`) runs on open projects only, as every 2.0
delegate does; an OpenCode 1.x is given the login file it names (below), a
subscription's included. Routemark's proxy keeps an exported key outside the
fence for the Kimi coding plan and Ollama Cloud on OpenCode (`KIMI_API_KEY`,
`OLLAMA_API_KEY`, "Inside an image" below), as it does for OpenRouter,
Anthropic and OpenAI on Pi and Prime; any
other provider's key is given to a sandboxed OpenCode delegate itself, where it
can read it.

On a sandboxed project OpenCode runs with a **private home** beside its copy.
Routemark asks the adapter what OpenCode must still reach from in there and
grants exactly that, by path, never opening any of it: the login file
`opencode auth list` itself names, and the settings directory, all but the
background service's `service.json`, which the sandbox denies.

**OpenCode 2.0 names no login file**: its `auth list` is a table with no path,
and it keeps its logins in its own database, which a private home does not
share. On 2.0 the sandboxed delegate runs with none of the user's saved logins,
and Routemark says so when the run starts. A login reaches it as the provider's
environment variable the user exports themselves (`OLLAMA_API_KEY`,
`MOONSHOT_API_KEY`, `OPENCODE_API_KEY`, ...): the delegate is given the
environment Routemark runs in, and `opencode auth list` shows such a login as
"environment". Without one, a model that needs a login fails as not logged in.
**On 2.0.31 a sandboxed OpenCode did not reach a model at all**
(measured 2026-10-17): it starts a server and listens on a port, and the
sandbox does not allow that, so the run ends at once with macOS's
`network-bind` refusal beside it. Tell the user plainly; whether the project
is made open is theirs to decide. Where the harness's `run --help` names
`--standalone`, a sandboxed run is started with it, a private server of its
own that ends with the run, so it never starts or holds the user's own
background service.

Three things to tell the user once:

- **The delegate can read the harness's own login file.** Any answer that lets
  a sandboxed harness call a provider has that property, and an open project
  already allows it (the founder, 2026-09-21). Results still go through the
  credential scan.
- **Those grants are read-only.** So a login that renews its own token cannot
  save the new one from inside the sandbox: an `oauth` login may work for the
  run and still be un-renewed afterwards. This has not been measured on a real
  `oauth` login yet. Write access outside the copy is not on offer -- it would
  let a delegate replace or delete the user's logins.
- **None of the user's global material loads.** A private home means no
  `~/.claude/CLAUDE.md` and no skills from `~/.claude/skills`. Measured on the
  same task, seconds apart: **29,428 input tokens on the first step sandboxed
  against 63,722 open**, 54% less, and the whole delegation cost 43% less. That
  is a real figure from this machine, not a rule; say it as what was measured.

The settings grant also means OpenCode starts the user's `local` MCP servers
inside each private home and downloads them fresh: on the machine this was
measured on, a chain's private home came to 326 MB. It is reclaimed with the
box on merge or abandon, but many short sandboxed chains pay it each time.

**What a sandboxed OpenCode delegate does about a denial depends on who denied
it.** The sandbox's own refusal is ordinary tool output (`Operation not
permitted`) and the run goes on: that is the denial Routemark tells a sandboxed
delegate to ask you about mid-run, when it stops the work being built or tested
(the loop skill's REFERENCE.md, section 5a). It asks as it asks anything,
through `$ROUTEMARK_ASK_DIR`, which OpenCode's own rule does not ask about
(above). OpenCode's OWN refusal, of a read or of a command that names a path
outside the project, comes before the sandbox is reached and by default ends
the run ("What can end or stall a run early", below): that delegate does not
get to ask through its folder, and `routemark progress` shows the refusal
itself as what it asked. Both were seen on real runs (REPORT.md, "Moved from the skill: what was measured").

- **The copy is not an answer to give a running OpenCode delegate.** `cp` from a
  tool's own folder names a path outside the project, so OpenCode refuses it for
  the user, and the run ends there with the work not done. Give that answer to a
  running delegate only when the user has already allowed the folder in their own
  OpenCode settings (above): that is theirs to decide, so ask them, and never
  write their settings yourself.
- **Where the copy belongs.** In a check command, which Routemark runs itself
  and OpenCode's rule does not reach, or in a script of the project's own that
  the delegate runs by name.

## Inside an image

On an image project OpenCode runs in a container from the project's image, the
one the recipe pins (2.2.5 in Routemark's recipes), or whatever an image named
by digest, tag or id holds instead, not the one on this machine. It is started
with `--standalone`, a private server for the run that listens inside the
container and is not reached from this machine (the loop skill's REFERENCE.md,
section 1b, says what goes in and what is not fenced). Whether to start it with
`--standalone`, and where its settings are, are still asked of the OpenCode on
this machine, so an image project needs OpenCode installed here as well. Its
settings directory goes in read-only, as on a sandboxed project, with the
background service's `service.json` masked. The catalogue file on this machine
does not go in. Each settings file goes in as a copy Routemark makes when the
run starts, with every value written into it as text in a provider's `apiKey`
or an MCP server's `headers` or `environment` left out; the user's own file is
never written. A settings file Routemark cannot read to its shape, or cannot
copy, reads as empty inside. Every other file at the top of the settings directory, all but
the settings files and `AGENTS.md`, reads as empty inside (a backup of the
settings, say); its folders go in as they are. The run's first line says each
file that reads as empty, by name. OpenCode's own logins never go in: its
database of them stays in its data directory, which is not mounted.

**Inside, OpenCode has the models built into its own build.** What `opencode
models` lists on this machine is not what the OpenCode in the image knows. A
model its build does not have ends the run in seconds with OpenCode's own
words, "Model unavailable: <provider>/<model>", no work done and, on the proxy
way, no request through the proxy. OpenCode also fetches the public catalogue
in the background after it starts, and a newer model starts only when that
fetch lands first: do not count on it. Measured on 2.1.3 with no catalogue file
inside and the network open: a model newer than the build was unavailable 9
times of 9 on an idle machine and started 3 times of 3 on a busy one. The run's
first line says which OpenCode is inside. `routemark try` asks the OpenCode on
this machine, never the one in the image, so on an image project a name is
settled by the delegation itself, and one that fails this way costs seconds. A
newer OpenCode in the image is the user's to build (the recipe's README, "A
model newer than this OpenCode"): tell them what OpenCode said, and ask.

On a sandboxed or image project never write a key, or a `{file:}` path to one,
into OpenCode's settings: where Routemark's proxy carries the provider (below),
the way is its variable, exported by the user in the shell they start you from;
for any other provider, tell the user it cannot be reached from inside and ask
what they want to do, since that choice is theirs.

**The Kimi coding plan goes through Routemark's proxy.** With `KIMI_API_KEY`
exported in the shell the user starts their Controller from, a delegate on the
plan's models (provider `kimi-code-plan-global`) is given a pass in that
variable, made for the run, which works nowhere else; the plan's address is
handed to OpenCode through `OPENCODE_CONFIG_CONTENT`, pointing it at the proxy
on this machine, and the proxy puts the real key on the requests to Kimi alone.
The same way serves a sandboxed project, where it reaches an OpenCode 1.x only
(above). Measured on OpenCode 2.1.3 (2026-10-30): the requests went from the
container through the proxy to Kimi and back for a whole task, and the pass was
in no event of the stream. At the run's end Routemark says both versions, side
by side, on every run that used the proxy way: "The proxy way for opencode was
measured on 2.1.3; this run's harness is opencode v2.1.3." On an image project
the second is the OpenCode inside the image, asked of it before the run starts;
where it did not say, the line says so. Routemark runs it on any version: the
key is never inside, so a change in the harness can only fail loudly, as the
provider's refusal of the pass, never leak the key.

**Ollama Cloud goes through Routemark's proxy the same way.** With
`OLLAMA_API_KEY` exported, a delegate on its models (provider `ollama-cloud`)
is given a pass in that variable, and the proxy puts the real key on the
requests to ollama.com alone. Measured on OpenCode 2.1.3 (2026-11-02) against
a stand-in for the provider, open in a private home: the requests reached the
stand-in with the key in the pass's place, and the key and the pass were in no
event of the stream. And on a real Ollama Cloud account inside a container
(2026-11-09): 118 requests reached the proxy and went on to ollama.com, none
refused, and the container held the pass, never the key.

**"No request reached the proxy" is a fact, not a cause.** At the run's end
Routemark says how many requests reached the proxy and went on to the
provider; zero is said in plain words and Routemark names no cause for it. You
name it from the run's other facts, and say it to the user: no work done and an
error on standard error point at the start; work done with no request through
the proxy means the harness reached a model some other way, a login-free one or
a key in a part of its settings the copy keeps as it is (a provider's
`options.headers`, say). Then
`routemark attribute`, as for any run.

Every other provider is as on a sandboxed project, but with nothing of the
user's environment inside: a provider Routemark has no proxy way for has none
of the user's exported keys in the container. A key file OpenCode's settings
name for it is masked inside and stays on this machine where Routemark can read
the settings file that names it; a key typed into the settings themselves is
left out of the copy that goes in, and the user's own file is untouched. The
run's first line says each, and names a settings file Routemark could not read,
which reads as empty inside. Without a key inside, its
model fails as not logged in. A login-free model needs none. Each further provider gets a proxy way
only once a real run has measured it.

**MCP servers.** OpenCode reads the user's servers from the copy of the
settings. On the measured run (eleven servers, before the copy) a remote server
with a key in the settings connected as on the Mac; a remote server with an
OAuth login said "requires a login" in OpenCode's own log and the run went on; a
local one ran only where its runtime was in the image. At the run's end
Routemark says which servers OpenCode's log says connected and which did not,
by name. A value written as text in a server's headers or environment is left
out of the copy: measured with stand-ins on 2.1.3 and 2.2.5, a remote server
that needed one was refused, a local one exited or started with nothing in its
variable, and the run went on. The run's first line names, in one sentence, the
servers whose headers or environment hold values written as text, and never a
value.

## Read progress, result and usage

Routemark reads OpenCode's `--format json` events as they arrive, so what
`routemark progress` reports while an attempt runs is what OpenCode has emitted
up to that moment (the loop skill says how to use it).

It does flush as it goes (seen: REPORT.md, "Moved from the skill: what was measured"), so what `progress` says is what has
happened, not what has been buffered. `opencode session list` separately shows
that the session exists.

When it has exited, `routemark delegate` prints and records the harness's final
message, its usage and the session to continue from. A run is several steps,
and OpenCode reports each step's tokens and cost separately, not as a running
total. The usage Routemark records is their **sum**, with the number of steps;
it is absent, never zero, when OpenCode reported none (why: [REPORT.md](REPORT.md)). `opencode stats [--days N] [--project
...]` separately shows OpenCode's own running totals across every session on
this machine, useful for a sanity check but not what gets recorded on one
run.

## Continue a session

`routemark delegate --after <run id>` hands a review's findings, or with
`--instruction FILE`, a file holding the Controller's new instruction as plain
text (never the words themselves on the command line), back into the
session that did the work, in the copy that did it, so the delegate keeps what
it has already read, and every step of that session sends all of it again
(DELEG-8). With `--new-session` it starts a new session in that same copy
instead, given what the last attempt changed, and is run without `--session`.
What it runs is
`<executable> run --session <id> --model <provider>/<model> --format json --thinking`,
with what the delegate is told piped to it on standard input, as the task is.
Not `--continue`, which picks up whichever session was last on this machine
rather than the one being carried on, and not `--fork`, which would branch the
session and leave the work in a different one. `opencode session list` /
`opencode session delete <id>` list and remove sessions.

## What can end or stall a run early

What OpenCode itself does, as Routemark starts it, that ends a run before the
task is done or holds it up. Each row is a fact about OpenCode, none is a
setting of Routemark's, and what bears on a task is worth saying to the user
BEFORE it is delegated. Read in OpenCode's own source at 1.18.32 on 2026-10-07,
with nothing run for that reading; a row says **seen** where a real run has
shown it, and is unchecked where it does not.

| What it is | Default | Where: seen, or read | What moves it | What a run looks like when it is hit |
|---|---|---|---|---|
| The most one reply may be | 32,000 output tokens, or the model's own output limit when that is lower (for the `openai` provider OpenCode sends no figure at all) | **Seen**: 3 of 18 runs on glm-5.3 and glm-5.3-flash through ollama-cloud, each at exactly 32,000 output tokens; none of 27 on DeepSeek or 12 on Kimi (one machine's records, 2026-10-07). The variable: read, not tried | `OPENCODE_EXPERIMENTAL_OUTPUT_TOKEN_MAX=<a whole number>` in the user's own environment replaces the 32,000, never above the model's own limit | Its last step ended `length`: exit 0, no `error` event. A model that counts its thinking in that figure can spend a whole reply thinking, so there are no words, no tool call and nothing written. OpenCode does not retry it; the session can be continued. On 2.0.31 such a step need not be the last: one run at `#max` (2026-10-18) thought 32,000 tokens away in its first step, then went on to a new step in the same run, did the work and exited 0 after seven minutes |
| A permission asked with nobody there | `opencode run` answers no, and the run ends when that step is over. With no settings of the user's, two things are asked about and end a run this way: a path outside the project; OpenCode's `read` tool on a file whose name ends `.env` or has `.env.` in it (one ending `.env.example` is allowed). A third is asked about too, the same tool call with the same input three times in one reply; by the same reading, with no line of source quoted for it and not seen, that refusal fails the model call itself, so the run ends with an `error` event and exit 1, and OpenCode's own switch does not change it. Everything else is allowed | **Seen**: 6 of 57 runs on one machine's records, and on 1.18.35 (2026-10-08). That a `deny` rule carries on: read, not seen | The user's own `permission` block: a rule of `allow` or `deny` is never asked, and a `deny` tells the delegate no without ending the run. OpenCode's own switch (below) | A `tool_use` whose `state.status` is `error`, carrying "The user rejected permission to use this specific tool call."; then that step's `step_finish`, reason `tool-calls`; then nothing. Exit 0, no `error` event. Routemark records it as "It asked" |
| Steps, tool calls, time and cost | No limit on any of them | Read; no run on those records ended on such a limit | `steps` on an agent in the user's own OpenCode settings (`agent.<name>.steps`) | Nothing of OpenCode's ends a delegate that goes round in circles; `routemark stop` does, at a person's word |
| One shell command | Killed after two minutes, unless the delegate gave that command a longer `timeout` of its own | Read, not seen | The delegate's own `timeout`; `OPENCODE_EXPERIMENTAL_BASH_DEFAULT_TIMEOUT_MS=<a whole number>` in the user's own environment | The run carries on: the command's output ends with OpenCode's note that it was terminated after its timeout. Say in the task when a command is expected to take longer, so the delegate asks for longer |
| A provider error: a rate limit, an overload, a 5xx answer, a network fault | Five retries by itself, waiting 2, 4, 8, 16 and 30 seconds, or as long as the provider's own `retry-after` says | Read, not seen | Nothing found | Nothing is printed while it waits, so a long silence in `routemark progress` can be this. When it gives up: its `error` event (`APIError`) and exit 1. The session can be continued |

One early end is Routemark's own and not OpenCode's: the budget the Controller gave the run
(`routemark delegate --budget <tokens>`, DELEG-11; without it nothing holds). At the first
`step_finish` whose summed tokens (input, output and reasoning) pass it, Routemark stops OpenCode
the way a person's stop reaches it (SIGTERM to its process group) and HOLDS the run: the copy and
the session are kept, the overshoot is at most that one step, and the run goes on with
`--after <run id> --budget <more>` in the same session, or is stopped with a reason. In the log it
looks like a stop by hand (exit -15, no `error` event); on the record it is `held`, not
`interrupted`, and it is not a failure.

**Reading a cut-off run.** Routemark states how the last step ended and names
no cause: `Its last step ended "length" with 32000 output token(s). That step
produced output and neither said anything nor called a tool.` The reading is
yours: that reply was cut off at OpenCode's limit on one reply, not finished,
whatever the exit code said. Judge it, review what is there (work that did not
finish is a `fail`, with a finding naming what is still to do), and carry the
same session on with `--after`, your instruction narrower than the task was:
one piece at a time.

**OpenCode's own switch: a refusal that does not end the run.** OpenCode has a
setting of its own, `experimental.continue_loop_on_deny`. With it true, a
permission refused with nobody there does not end the run: the delegate is
told no and carries on. It allows nothing: what was refused stays refused.
Measured on three pairs of runs, and what was not: REPORT.md, "Moved from the
skill: what was measured".

- **Read in OpenCode's source at 1.18.32, not tried.** The environment
  variable `OPENCODE_CONFIG_CONTENT` holds a settings document, which OpenCode
  lays over the user's own OpenCode settings key by key for that run: a key
  it does not name keeps the user's value. An organisation's or an
  administrator's settings still win over it. The same key in the user's own
  `~/.config/opencode/opencode.json` would set it for every OpenCode run of
  theirs; that file is theirs to change, never yours.

Routemark's code sets none of this, and nothing in the user's
files changes. You pass it, for one run, and only where the user has told you
to keep going without them: in their own words, or by the mode they have you
working in (your own Controller skill says which counts). Where they have not,
do not pass it: a refusal then ends the run, and what to do about it is theirs
to say. Put the variable in front of the `routemark delegate` line the loop
skill gives, set for that one command and nothing else:

```
OPENCODE_CONFIG_CONTENT='{"experimental":{"continue_loop_on_deny":true}}' routemark delegate --project <dir> --task <contract> --began <time> --controller <you>
```

Pass the document as it is written here, that one key and nothing else: a
`permission` rule or any other setting passed this way would change what the
user set for their own OpenCode, and that is theirs to say in every mode.

A continuation with `--after` is a command of its own: it has the variable
only if you put it there again. Tell the user you passed it and what it does.
A run that carried on still shows what it asked (`routemark progress`): read
that before the verdict, because work done without the thing refused may be
less than the task.

## What OpenCode loads from Claude Code, and how the user can turn it off

OpenCode reads Claude Code's own configuration. Its documentation says so
(opencode.ai/docs/rules and /docs/skills, read 2026-09-20): `~/.claude/CLAUDE.md`
when it has no global `AGENTS.md` of its own, a project's `CLAUDE.md` when the
project has no `AGENTS.md`, and skills from `~/.claude/skills`, `~/.agents/skills`
and `~/.config/opencode/skills`. A real run on 2026-09-20 agrees: asked what it
could see, a delegate named the user's global `CLAUDE.md` and listed their
skills by name. Three things follow, and the user should hear them once, plainly
(principle 3):

- Skills linked into `~/.claude/skills`, Routemark's included, are loaded by an
  OpenCode delegate as well as by the Controller. That is why every Routemark
  skill opens by telling a delegate to ignore it.
- The user's global instructions go into the delegate's context, and so to the
  delegate's provider. Whether that is acceptable is theirs to decide; it is
  what OpenCode does whenever they use it by hand, too.
- It costs tokens on every attempt: the sandbox, which hides the same files
  behind a private home, measured it at 54% less on the first step ("Inside a
  sandbox", above). The switches below should save much the same; nobody has run
  with one set.

OpenCode has its own switches for this, as environment variables (same
documentation). They are the user's to set, in their shell profile, not
Routemark's: Routemark starts a harness with the user's own environment and
sets none of these.

- `OPENCODE_DISABLE_CLAUDE_CODE_PROMPT=1` stops it reading `~/.claude/CLAUDE.md`.
- `OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1` stops it reading `.claude/skills`.
- `OPENCODE_DISABLE_CLAUDE_CODE=1` turns off all of its `.claude` support,
  which includes a project's own `CLAUDE.md`: if that file is how the project
  tells an agent its conventions, the two narrower switches are the better
  choice.

None of them covers `~/.agents/skills` or `~/.config/opencode/skills`. If the
user sets one, their own use of OpenCode changes the same way. Say what each
does and what it might save, and let them choose. When they have tried it,
compare the opening step's input tokens before and after with `routemark
report`, and keep the figure as this machine's note.

## Sessions stay with OpenCode

A session Routemark starts on an OPEN project stays in OpenCode's own history,
exactly as one started by hand would (Q-12): Routemark never deletes it.
`routemark disk --sessions` lists the ones Routemark started, and for each
shows OpenCode's own `opencode session delete <id>` -- for the user to run
themselves, in their own terminal, if they want it gone.

**A SANDBOXED chain's session is different**, and the sessions view does not
yet say so. It was written into the private home beside the copy, not into the
user's own store, and it went with that box when the run was merged or
abandoned. `opencode session list` is answered per directory, and that
directory is gone, so the delete command offered for such a row will not find
anything. Tell the user that rather than handing them a command that errors.

## Diagnose

Routemark names no cause. It states what OpenCode reported: the exit
code, whether the run did work, OpenCode's own `error` event (its name, the
provider's status code, the provider's words), how the last step ended, what
OpenCode said last on standard error, and where the full record is. You name
the cause; `routemark-fix` lists the usual ones and what to do about each. Here
is how they tend to look in OpenCode's own words -- a reading aid, not a rule:

| Usually | What OpenCode said |
|---|---|
| not logged in | "not authenticated", points at `opencode auth login` |
| not logged in, on OpenCode 1.18.34 | only "Unexpected server error. Check server logs for details." on stdout, exit 1: the same words as for a model name that does not exist. `routemark discover`'s logins line is what tells the two apart (measured in a Debian container, 2026-10-02). For a hosted model that needs no login that line says none either way, so there a trial call settles the name (`routemark try`). |
| provider key missing or rejected | `ProviderAuthError`, `LoadAPIKeyError`, an API key named as missing or invalid |
| model not available | `ProviderModelNotFoundError`, `ProviderNoModelsError`, `ProviderNoProvidersError` |
| out of quota or rate limited | an `APIError` whose words say a usage limit or a rate limit; the CODE varies by provider (Kimi sends 403 for a used-up quota) |
| no network | `ENOTFOUND`, `ECONNREFUSED`, `getaddrinfo`, "fetch failed" and the like |
| harness missing or broken | "command not found", a crash, a corrupted binary; Routemark states that `opencode` was not found on the PATH when it was not |

Read the harness's words where they are OpenCode's -- its `error` event, its
standard error -- never in a tool's output or a file the delegate read. That
mistake called a used-up quota "not logged in" on 2026-09-24.

### Searching the kept log

The kept log, `<state home>/runs/<run id>/output.log`, is one OpenCode event
per line, each with a `type`. Search it by those keys and never read it whole
(it holds the model's thinking): what kinds of event the run had, and where its
`error` events are, each a line number and nothing of the line:

```
grep -o '"type": *"[a-z_]*"' <state home>/runs/<run id>/output.log | sort | uniq -c
grep -n -o '"type": *"error"' <state home>/runs/<run id>/output.log
```

Routemark already states the error's name, code and words; the log is for the
shape of the run around it.

Sometimes OpenCode's words settle nothing. A model name OpenCode's provider
does not have gets no useful words at all -- it exits 1 in under a second
saying only `UnknownError: Unexpected server error`, the same words it uses for
a session whose directory moved. Do not guess past that, and do not read the
model list as proof either way: a catalogue can lag the provider. Settle a name with a trial call
(`routemark try --harness opencode --provider <provider> --model <model>`),
never with the list. On an image project the trial asks the OpenCode on this
machine, not the one in the image ("Inside an image", above).

### Reading OpenCode's own record of a session

Routemark starts OpenCode with `--thinking`, so the model's thinking is in the
kept log. OpenCode's own session store holds more: every message, every tool
call and its full output, and its own retries. Routemark prints the command that
reads it, narrowed to an outline -- one line per model message, with how it
finished, its output tokens, its error and the TYPES of its parts, and no text:

```
f=$(mktemp "${TMPDIR:-/tmp}/routemark-export.XXXXXX") && opencode export <session> > "$f" && jq -c '.messages[] | select(.info.role == "assistant") | {finish: .info.finish, output: .info.tokens.output, error: ..., parts: [.parts[].type]}' "$f"; rm -f "$f"
```

That exports to a temporary file first and runs `jq` on the file, rather than
piping `export` straight into `jq`, which can stop part way through a long
session (REPORT.md, "Moved from the skill: what was measured"). Run the command
exactly as Routemark printed it. When one message needs a closer
look, read only that one, and only the part you need -- for example the length
of its reasoning first (`[.parts[] | select(.type == "reasoning") | .text |
length]` on that message), then a slice of it. A step that ended "stop" with
output and nothing said can hold a complete tool call inside its thinking, which
only this record shows.

- **Never dump the whole export** into the conversation: it is large and raw,
  and it holds tool outputs Routemark's remover never saw.
- **Never browse OpenCode's data folder** (`opencode debug paths` names it):
  its login files and token tables are there. The export command is the one way
  in.
- **Never paste a raw value** from it into the transcript or a record. If you
  see something credential-shaped, say that you did, not what it is.
- **On a sandboxed chain**, the record is in the chain's private home inside its
  box; Routemark's printed command points `XDG_DATA_HOME` there, and nothing
  else. Never add `HOME` or `XDG_CONFIG_HOME` pointing into the box: you run this
  outside the sandbox, and OpenCode runs plugins from its config folders, which
  the delegate could have written. Read it BEFORE merge or abandon: it goes with
  the box. Once the box is gone, `routemark progress` prints no command for
  that session and says its record went with the working area.

## Repair or reinstall

- `opencode upgrade` (or `opencode upgrade <version>`, or `--method
  <curl|npm|pnpm|bun|brew|choco|scoop>` to pin the channel) reinstalls the
  current or a named version through whichever channel it was installed with.
  Confirm with the user before running it -- it changes what is on their
  machine.
- `opencode uninstall` removes it (`--keep-config` / `--keep-data` to keep
  settings or session history, `--dry-run` to preview, `--force` to skip its
  own confirmation). Follow it with the install step above to put a clean
  copy back.
- A harness Routemark did not find, or one that crashes in its own words, is
  the signal to offer this, not a reason to retry silently.

## What this skill does not do

It does not decide whether a task should be delegated, does not
write the task contract (DELEG-1), does not judge the result, and
does not set tool limits, and how far a run goes without the user is not its
call. It is the thin, complete answer to one question: how do you install,
configure, run, read and fix OpenCode.

## If this machine has added to this skill

If `skills/own/` holds `routemark-opencode-custom` or
`routemark-opencode-extension`, read it. It is this machine's addendum to
this skill. It wins on how to do something here; this skill wins on anything
that is a guarantee.
