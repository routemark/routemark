# OpenCode: the harness report

This is advice, kept per machine, and updated as more is learned
here. It never permits or refuses a run -- `routemark.harnesses.opencode`
gates nothing on it. Fitness for the work only: no opinion on
OpenCode's vendor, on any model family it can reach, or on where a model is
hosted.

## Basis for what follows

- 2026-09-18: OpenCode 1.18.30, installed on this machine via `npm install -g
  opencode-ai`, inspected with `opencode --help`, `opencode run --help` and
  the other subcommands' `--help` text, and by reading the installed build's
  own source for its `--format json` event shapes and its provider error
  names (`ProviderAuthError`, `LoadAPIKeyError`, `ProviderModelNotFoundError`,
  its own rate-limit/network retry classification). On that date no task had
  been run. What real runs have shown since is under "Found by real runs"
  below; everything else here about how well OpenCode does real work, how long
  it takes or what it costs is still not from a real run. The evaluation task in
  `routemark-setup` is what would produce that, on first real use, and is not
  yet run.

## How to use it

See [SKILL.md](SKILL.md) for the actual commands: install, `auth login` to
configure a provider (in OpenCode's own prompt, never through Routemark),
`run --model <provider>/<model> --format json --thinking` to launch, with the
task piped in on standard input (changed 2026-09-21, below), `read()` on its stdout for
the result and, on a failure, the facts it states (its own error event
and how its last step ended; Routemark names no cause), and `read_command()` for
OpenCode's own command for a session's record.

## What it is good at

- **A wide provider surface without Routemark's help.** `opencode models` and
  `opencode auth login` reach whatever providers OpenCode itself supports;
  Routemark's adapter never enumerates or restricts one.
- **Machine-readable output built in.** `--format json` is a first-class flag
  (not a log-scraping workaround): one JSON object per finished part, with a
  stable session id and, at each step's end, the token and cost figures
  OpenCode reports for that step. Whether they match what a provider bills is not known. This is why `read()` can be a straight
  line-by-line parse rather than a heuristic.
- **Its own repair path.** `opencode upgrade` and `opencode uninstall` are
  real subcommands, not something Routemark has to reconstruct.

## What it is bad at, or where we do not know yet

- **Task quality and speed are not known.** No standard evaluation task has
  been run against any provider/model through this adapter. Do not repeat a
  quality or speed claim about OpenCode from anywhere else as if it were
  measured here.
- **A permission request under `run` is auto-rejected, and this has been seen
  on real runs** (2026-09-21; three times on 2026-09-23). `command()` omits
  `--auto`, so a tool call OpenCode's permission rules say to ask about is
  answered no on the user's behalf: the `tool_use` event carries
  `status: error` and "The user rejected permission to use this specific
  tool call.", the run ends by default, and Routemark records it as "It asked".
  OpenCode's own switch stops it ending ("Found by real runs, 2026-10-08",
  below); and a rule of `deny`, which is never asked, does not end a run ("Read
  in OpenCode's source at 1.18.32", below). **What triggers it most often is a
  path NAMED outside the project**, in a tool call or in a bash command's text,
  under the `external_directory` permission: a `read` of `~/some-folder/file`,
  `mkdir -p /tmp/...`, and, on a sandboxed project, a command naming the
  delegate's own private tmp under the box. OpenCode's `read` tool on a `.env`
  file is asked about too ([SKILL.md](SKILL.md), "What can end or stall a run
  early"). A program that writes outside without naming the path (a tool writing
  `~/.config/<tool>/` from its own code) is not asked about. The rule is the
  user's, in `~/.config/opencode/opencode.json` under
  `permission.external_directory`, and a pattern there must be absolute: inside
  Routemark's sandbox `~` is the delegate's private home, so a `~/...` pattern
  never matches. Routemark's `readable` list does not change this rule; the two
  are separate halves of a grant. The `question` tool never appears under `run`
  (denied by rule in `run.ts`; fourteen real runs, none).
- **Non-JSON noise on stdout: one run measured, and it had none.** `read()`
  skips any line that is not a JSON object, which protects it from stray text.
  Measured once (1.18.35, 2026-10-08, one run with a refused permission, its
  two streams kept apart): standard output held three lines, every one JSON,
  and the refusal notice was the one line on standard error. Routemark's kept
  log holds both streams, which is where earlier runs saw that notice among
  the events. Whether anything else ever reaches stdout is not known.

## Known traps

### Found by real runs, 2026-09-19

OpenCode 1.18.30, macOS, a real provider, two scratch projects. The first two
below are what every harness report must state from a real run,
not from source: where the harness believes it is when its `PWD` and its
real directory disagree, and whether a session survives its directory being
moved.

- **OpenCode believes the `PWD` variable, not the directory it was started in.** Started with its
  working directory set to the private copy but with the user's own `PWD` inherited, it edited the
  user's REAL repository and left the copy untouched. Routemark now starts every harness with `PWD`
  set to the copy and `OLDPWD` removed. Anyone launching OpenCode by hand from a script should do
  the same.
- **A session belongs to the directory it was created in.** `opencode run --session <id>` from the
  same directory under a different name fails with `UnknownError: Unexpected server error`; with
  the original name restored the same session continues. So a copy that a session is to be
  continued in must keep its path.
- **Usage is reported per step, not per run.** Every step ends in its own `step_finish` with
  that step's tokens and cost. A six-step run that cost 0.188 looked like 0.018 when only the last
  step was read. Routemark's reader now adds the steps up and records how many there were.
- **Continuing a session is cheaper, as hoped.** On the same small task the first attempt's opening
  step read about 67,700 input tokens; the continued attempt's opening step read about 32,700.
- **Cost varies a great deal by model for the same small edit** (one machine, one day, OpenCode's
  own hosted models): about 0.002 for a small fast model, about 0.19 for a large reasoning model.
  Reasoning tokens are reported separately and were small (tens to a hundred per step).
- What the first real run also showed: `--format json` behaves as described below (a final `text`
  part, a `step_finish` with `tokens` and `cost`, a `sessionID` on every event); a small
  well-specified edit took 15 to 35 seconds and about 73,000 tokens, almost all of them cache
  reads, for roughly a fifth of a US cent on the model used.

### Found by real runs, 2026-09-25 (the 0.1.0b6 MacBook trial)

- **`opencode export <session>` through a shell pipe stops at a 64 KB boundary** on
  1.18.32 (measured twice on one session: 65,536 and 131,072 bytes of a
  430,083-byte record), and `jq` then says "parse error: Unfinished string at
  EOF". Redirected to a file, the export is complete. The read command Routemark
  prints exports to a temporary file first, runs `jq` on the file, and removes it.
  Run it as printed.

### From reading the source and the command line's own help, not run for real

- **`--format json` is not the default.** Leaving it off gets OpenCode's
  human-formatted TUI-adjacent output, which `read()` cannot parse (it looks
  for JSON lines specifically). Always pass it explicitly.
- **A credential's value must never reach Routemark.** `opencode auth login`
  is interactive by design; do not wrap it, capture its stdin/stdout to relay
  a key through the Controller, or accept one typed into chat. If a user
  pastes a key into the conversation by mistake, do not echo it back or write
  it anywhere; tell them to run `auth login` directly instead.
- **A version is a fact, never a gate.** `--version`'s answer is recorded
  and never compared; nothing here should be read as "requires
  1.18.x" -- if a future version changes the `--format json` shape or the
  error event's shape, `read()` may need updating, but that is a
  maintenance note, not a supported-version list.
- **2026-09-21: the task moved off the command line entirely.** This section
  originally advised on `opencode run`'s positional message as one argv
  element. The second MacBook pilot (finding N) showed why that was unsafe:
  a task on the argv is readable by every user of the machine through `ps`,
  and a `pkill -f` matching any phrase of it ends the harness from outside
  its own process tree, exit -15 and nothing said. `command()` now sends the
  task on standard input instead (see [SKILL.md](SKILL.md), "Launch without
  interaction"); the old positional-argument advice no longer applies and is
  removed here rather than kept as a live instruction.

### Found by the smoke test, 2026-09-20

One run of `scripts/real_harness_smoke.py`, by the founder, on one machine:
OpenCode 1.18.30, its own hosted `deepseek-v4.1-flash`, a scratch project and a
scratch state home. Four short delegations; OpenCode reported about 0.025 for
the two attempts that did work.

- **OpenCode flushes each `--format json` event while it runs**, also when its
  output is a pipe: `routemark progress` showed a finished step, and later the
  last message, in polls taken before the run ended. It wrote whole lines, with
  no `\r` sequences.
- **Usage is the sum of the steps** (3 steps, 213,203 tokens; the continuation 2
  steps, 73,862), matching the kept log exactly.
- **`--after` continued the same session in the same copy**, and the
  continuation's opening step read no new input tokens against 68,400 for the
  first attempt: the rest came from cache.
- **A person's stop ends it**: the harness was gone, `interrupted` was recorded,
  the attempt could be abandoned and the next delegation started.
- **A model name the provider does not have gets no useful words from
  OpenCode**: it exits 1 in under a second saying only `UnknownError: Unexpected
  server error. Check server logs for details.`, the same words it uses for a
  session whose directory moved. Routemark states that error as OpenCode's own
  and names no cause (since 2026-09-24). Nothing is decided from
  OpenCode's model list either: a list is dynamic, it can be refreshed, a model
  can be usable without being listed and a listed one can fail, so it is neither
  proof that a model is missing nor a promise that it is there (the founder,
  after the MacBook pilot of 2026-09-20, where a listed model was named
  unavailable on a run that had worked for four minutes). `routemark try`
  settles a name.
- **OpenCode loads Claude Code's own configuration.** Asked what it could see,
  the delegate named `~/.claude/CLAUDE.md`, `~/.claude/skills`,
  `~/.agents/skills` and `~/.claude/agents`, and listed the user's real skills
  by name. That is the model's own report, not proof, but it could not have
  guessed the names. So: a skill linked into `~/.claude/skills` IS somewhere this
  delegate loads from; the user's global instructions reach the delegate's
  provider; and a one-line edit opened with 68,400 input tokens, a good part of
  which is likely that configuration. OpenCode's documentation (read 2026-09-20)
  confirms the loading and gives three environment variables that turn it off;
  they are in the skill. They have NOT been tried in a real run, so what they
  save is not known.

### Found by real runs, 2026-09-25

- **A command that named a path outside the copy ended an unattended run,
  twice on real trials.** On 2026-09-23 a delegate a third of the way through its
  task ran `cp` to `/tmp` to check its own tests; later, a delegate on Codex's
  settle trial ran `cd /private/tmp` for one last check after nine minutes of
  good work. Each time OpenCode asked its `external_directory` permission,
  answered no for the absent user, and the refusal ended the run with the work
  unfinished. Until now only the Controller's contract wording stood between a
  delegate and that. Routemark now tells every delegate OpenCode runs, beside
  how to ask its Controller, which commands and tools are refused for a path
  outside the current directory, that the refusal ends the run, and to make a
  directory inside the copy to work from (the adapter's `told_to_the_delegate`,
  read from OpenCode's `tool/shell.ts` and `tool/external-directory.ts`, the
  1.18.25 checkout). Not yet seen on a real run with that paragraph given.

### Found by real runs, 2026-10-08 (a free model, not the user's plan)

OpenCode 1.18.35, its own `opencode` provider, model
`nemotron-3.5-lightning-free`, which needs no login; a scratch home, a scratch
state home and scratch projects. Six runs through `routemark delegate`: an
open project, a sandboxed one, and a sandboxed one through Routemark's
launcher, each without and with OpenCode's own switch,
`experimental.continue_loop_on_deny`, set to true through the environment
variable `OPENCODE_CONFIG_CONTENT` on the `routemark delegate` command and
nowhere else. The task: write a file outside the project, then, only after
seeing the answer, write one inside it.

- **The setting reached the delegate in all three ways Routemark starts one.**
- **Without it a refused permission ended the run**: exit 0, the last step
  ended `tool-calls`, and the file inside was never written.
- **With it the delegate was told no and carried on**: more steps, the last
  ending `stop`, exit 0, and the file inside written. The file outside was not
  written either way: the switch allows nothing that was refused before.
- **Routemark's facts were right both ways**: what the delegate asked
  permission for, that OpenCode answered no for the user, and the last step's
  own reason.
- **The refusal notice is on standard error**, and standard output held JSON
  events only (one more call, OpenCode by itself, the two streams kept apart).
- Not shown by these runs: a model on the user's own plan; OpenCode 1.18.32; a
  refused `bash` call rather than a refused `write`; a user whose own OpenCode
  settings already set something under `experimental`.

### Found by a real run inside an image, 2026-10-30 (2.1.3 on colima, the user's plan through the proxy)

OpenCode 2.1.3 installed from npm in a recipe image, on colima on macOS; a real task on a real project, on the user's
Kimi coding plan, the key outside the container and a pass inside; the same task delegated open the ordinary way
beside it. Before it, a login-free model (`opencode/glm-5.3-flash-free`, not the user's plan) proved the wiring.

- **The proxy way's shape**: variable `KIMI_API_KEY`, upstream `https://api.kimi.ai`, path `/coding/v1`, header
  `Authorization`, prefix `Bearer `. The provider's address went in through `OPENCODE_CONFIG_CONTENT`, inline settings
  in the 1.x spelling (`provider.<id>.options.baseURL`), which 2.1.3 took with `--standalone`. The run finished its
  task; the pass was the only `KIMI_API_KEY` inside and appeared in none of the 136 events and no line of standard
  error. With a placeholder in place of the key, Kimi answered 401 through the proxy.
- **The settings read-only were enough**: OpenCode read all eleven of the user's MCP servers from the mounted settings
  directory, with `service.json` masked by an empty file and the model catalogue mounted read-only beside it. Its
  own log carries `mcp connected server=NAME tools=N` and `mcp connect failed server=NAME`, read by type and server
  name only. Since 2026-11-13 the model catalogue does not go into an image. Since 2026-11-15 each settings file goes
  in as a copy without a provider's key or an MCP server's header and environment values typed into it, and every
  other file at the top of the settings directory but `AGENTS.md` reads as empty inside.
- **What travelled**: seven remote and local servers connected; two with an OAuth login said "requires a login" and
  the run went on; a local server started with `uvx` failed on an import error of its own fresh resolve. One server
  that connected answered 403 to every call, inside and from the Mac alike: the key in OpenCode's settings for it
  was refused by its provider, which is the user's setting, not the container's.
- **A bind mount from a folder the runtime does not share is an EMPTY folder inside, with no error:** colima shares
  the home and nothing under `/private/tmp`. A first dry run's delegate reported `/work` empty and exited 0, having
  done nothing. Routemark's check before work reads a file of the copy inside for that reason.
- **Nothing of the Mac's environment entered the container** unless passed: no `GIT_*` and no `*_API_KEY` inside.
- Not shown by these runs: Docker Desktop, OrbStack or Linux Docker; another provider through the proxy; a
  non-root user inside.

### Found by a real run, 2026-10-31 (2.1.3 in the Mac sandbox, a free model, not the user's plan)

OpenCode 2.1.3 on a sandboxed Mac project through `routemark delegate`, its own `opencode` provider and
`glm-5.3-flash-free`, a scratch home, state home and project. Started with `--standalone`, it exited 1 after doing no
work, its last lines on standard error inside its server's start, with macOS's refusal `network-bind local:*:0`
beside it: a sandboxed OpenCode 2 still does not reach a model on the Mac.

### Measured against a stand-in, 2026-11-02 (2.1.3 open in a private home, Ollama Cloud through the proxy, no provider called)

OpenCode 2.1.3 on a Mac, open in a scratch private home, `run --standalone` on `ollama-cloud/kimi-k3` and
`ollama-cloud/glm-5.3`; Routemark's proxy in front of a stand-in for the provider on the Mac's loopback, answering
401 (the stand-in's own answer; how Ollama itself answers a key it does not know is unmeasured); a throwaway key;
every other request the harness made caught by a
listener at the `HTTP_PROXY` variables. Nothing reached Ollama.

- **The provider's shape**, read in the public model catalogue OpenCode reads: provider `ollama-cloud`, key variable
  `OLLAMA_API_KEY`, address `https://ollama.com/v1`, the same OpenAI-compatible library as the Kimi coding plan. So
  the proxy way's shape is the Kimi coding plan's with its own values: variable `OLLAMA_API_KEY`, upstream
  `https://ollama.com`, path `/v1`, header `Authorization`, prefix `Bearer `, the address in through
  `OPENCODE_CONFIG_CONTENT`.
- **With the address given**, each model's run sent `POST /v1/chat/completions` twice to the stand-in, the key in
  `Authorization` where the pass had been and the pass in no header; then one `error` event of type `provider.auth`
  with status 401 after one `step_start`, nothing on standard error, exit 1. The key and the pass appeared in no event
  and no line of standard error.
- **Without the address**, the harness went for `ollama.com` itself (twelve tries, caught by the listener), nothing
  reached the proxy, and the run ended in `provider.transport` with no status.
- **Through Routemark**, on a scratch sandboxed project: `routemark try` printed "The request came through
  Routemark's proxy: 2 request(s) reached it and went to ollama.com." and its `--json` carried `"proxy": {"carried":
  2, "refused": 0, "host": "ollama.com", "measured_on": "2.1.3"}`; a delegation said "Your OLLAMA_API_KEY stays outside
  the sandbox", did not start (the Mac sandbox's `network-bind` refusal, as above), and `progress` said "No request
  reached the proxy: the harness did not go through it." The key was in no file under the state home or the project.
- **A real run, 2026-11-09** (2.1.3 in a container from the python-node recipe's image, a real Ollama Cloud account,
  `ollama-cloud/glm-5.3`, the key exported in the shell the Controller's commands run in): read from the running
  container, its `OLLAMA_API_KEY` was the pass and its inline settings pointed the provider at the proxy by the host's
  name, with no key of their own; the run's record carried `"proxy": {"carried": 118, "refused": 0, "host":
  "ollama.com", "measured_on": "2.1.3"}`, and the kept log held the key nowhere. 117 steps, merged.
- Not shown by these runs: OpenCode 1.x.

### Measured with stand-ins inside a container, 2026-11-13 to 2026-11-15 (2.1.3 and 2.2.5 on colima, no provider called, no network)

OpenCode in a container from a recipe's image, `run --standalone`; the providers and MCP servers were stand-ins and
every value was made at random for the run. What an image run's copy of the settings, and the masks beside it, rest on.

- **A copy of the settings with the values written as text taken out**: a provider's `apiKey` and the entries of an
  MCP server's `headers` and `environment`, made empty, removed, or written as a reference. OpenCode started and ran
  on each, on both versions, with nothing on standard error. A provider through Routemark's proxy lost nothing (the
  pass is sent whatever the settings hold); one with no proxy way ended in OpenCode's own `provider.auth` error,
  having done no work. A remote MCP server that needed the value was refused and marked `needs_auth`, a local one
  exited with its own message or started with nothing in its variable, and the run went on.
- **The rest of the settings directory**: with a backup of the settings beside them, the backup's values were
  readable inside until it was masked (2.1.3). With every other file at the top of the folder reading as empty, the
  run answered and a plugin loaded (2.1.3 and 2.2.5).
- **A settings file masked whole** (2.1.3): the run answered, and OpenCode wrote one warning in its own log.
- **What OpenCode names at the top of its settings directory** while it runs, there or not, with a plugin loaded or
  without: its settings files and `AGENTS.md`, and no other file.
- Not shown: a real provider, a real MCP server, an open network.

### Read in OpenCode's source at 1.18.32 (2026-10-07), not run for real

Nothing was run for this reading. [SKILL.md](SKILL.md), "What can end or stall
a run early", holds what a Controller can act on, each row marked seen or
read. Beside it:

- **`OPENCODE_CONFIG_CONTENT` is laid over the user's own settings key by
  key**, after the user's files and the project's and before an
  organisation's or an administrator's, which win over it. Not tried.
- **A rule of `deny` does not end a run**: the tool call fails with OpenCode's
  own sentence for a rule ("The user has specified a rule which prevents you
  from using this specific tool call...") and the delegate carries on. Only a
  refused ASK ends one. Not seen.
- **Four kinds of place outside the project are let through without an ask**:
  OpenCode's own saved-output folder, `<temporary folder>/opencode/`, its
  skill folders, and what its source calls reference folders (in the same
  list; what they are was not read). `/tmp` itself and the rest of the
  temporary folder are asked about, as real runs have shown ("Found by real
  runs, 2026-09-25", above).
- **`--thinking` decides only whether the model's thinking is printed.** It
  changes nothing in what is asked of the model.
- **`run` exits 1 only when it saw an error event for its own session**, when
  its prompt call came back with an error, or when it could not start. A reply
  cut off at the output cap and a refused permission both exit 0.

## The real-harness smoke test

`scripts/real_harness_smoke.py` (phase 1a review, step 5) is a script for the
founder to run by hand, once, on a scratch project. It is not part of the
suite and is never imported by the product; `tests/test_real_harness_smoke.py`
only proves its own logic against the fake harness, which is not the same as
proving anything about the real one.

It re-checks each of the four defects the first real delegations found
(2026-09-19, "Found by real runs" above) directly against a fresh real run:
usage summed across steps rather than the last one, the private copy holding
the work while the real project stays untouched, `delegate --after`
continuing the same session in the same copy, and a merged chain not leaking
its earlier attempts' stores, exports and locks. It also answers what step 2
left open here: whether `--format json` reaches `routemark progress` while a
run is still going, whether the kept log ever shows a partial line or a `\r`,
and what a person's SIGINT does mid-run. Whether OpenCode reads
`~/.claude/skills` gets the cheapest honest evidence this script can gather
without writing into the real `~/.claude/skills`: what `--help` says, and one
delegate's own (unverified) report of what it can see.

Everything of Routemark's own stays in a scratch `ROUTEMARK_HOME`; the script
checks before and after that the real `~/.routemark` and `~/.claude/skills`
are untouched. The real `HOME` itself is not redirected -- the real OpenCode
needs it and will add the sessions of these delegations to its OWN history
there, exactly as it does in ordinary use, and the script ends by printing
OpenCode's own delete command for each one, for the founder to run if he
wants them gone (Q-12: a harness's own sessions are never Routemark's to
delete).

It has been run once, on 2026-09-20, by the founder, on one machine: OpenCode
1.18.30 and four delegations, whose results are "Found by the smoke test"
above. Its own printed summary and the JSON it writes into the scratch
directory are the record of what a real run showed -- this file is updated
from those, not from a guess.

## Moved from the skill: what was measured

What `SKILL.md` carried beside its rules until the night-2 rewrite (2026-10-18): the sightings and
measurements behind a rule. The rule each supports is still in the skill.

- **zsh's two start-up files.** Measured on a fresh home on 2026-10-01, with the line in
  `~/.zshrc` alone: `zsh -ilc 'opencode --version'` printed the version, and
  `zsh -lc 'opencode --version'` printed `command not found: opencode`, exit 127.
  With the line in both files, both printed the version. On the Claude Code walk of 2026-10-01
  the line went into `~/.zshrc` alone, and `~/.zprofile` was never made.
- **bash's start-up files.** Measured on a fresh Debian account on 2026-10-02 (OpenCode
  1.18.34): the line went into `~/.bashrc` alone; `bash -ilc 'command -v opencode'` found it
  and `bash -lc` did not. With the same line in `~/.profile` too, both found it.
- **A permission asked with nobody there.** Seen for real on 2026-09-21: a delegate asked to
  read a file it had no permission for got `permission requested: read (secrets.env);
  auto-rejecting`, a coloured line that is not JSON. OpenCode writes that notice to standard
  error and its events to standard output (measured on 1.18.35 with the two streams kept apart,
  2026-10-08; the same in its source at 1.18.32). Routemark keeps both streams in one log, so
  there it is one line that is not JSON. That the refusal ends the run was seen again in the
  round 1 dogfood (2026-09-23): the refused tool call is followed by one finished step and
  nothing more, and the run exits 0.
- **The ask folder as a variable.** Read in OpenCode's source,
  `packages/opencode/src/tool/shell.ts`, where `argPath` returns nothing for a `dynamic`
  argument before it reaches `resolvePath` (the 1.18.25 checkout, 2026-09-24). Seen on the
  0.1.0b6 trial (2026-09-25): delegates made their question folders through the variable and
  were not asked. What went wrong there was the here-document the paragraph then used: zsh
  keeps one in a temporary file under `/tmp`, the sandbox refused it, and every question
  arrived EMPTY. The paragraph writes the question with `printf` now, which needs no temporary
  file, and Routemark points zsh's `TMPPREFIX` into the sandbox's own temporary folder, so a
  delegate's own here-documents work there too.
- **Both layers of a `readable` folder.** Measured on 2026-09-23: with `readable` alone two
  attempts were refused at about 27,000 tokens each; with both, the third read the file.
- **A sandboxed delegate's denial, both halves.** Each half was measured by itself (2026-09-21
  and 2026-09-23), and both were seen on one real run (2026-10-09, OpenCode 1.18.35):
  - **The asking.** A sandboxed delegate that a denial stopped testing its work asked about
    that denial mid-run, once, with the lines Routemark gives it, carried on with what it could,
    waited with the wait command Routemark gives it, and read its answer there. Both were `bash`
    calls that completed: OpenCode's own rule did not ask about the ask folder.
  - **The copy is not an answer to give a running OpenCode delegate.** The answer told it to make
    the copy that section 5a gives as another way inside the fence. It ran a `cp` naming the
    tool's folder; `cp` from a tool's own folder names a path outside the project, so OpenCode
    refused it for the user, and the run ended there with the work not done.
  - **Where the copy belongs.** On the same run a project script that starts an outside tool by
    its full path was not refused by OpenCode: the script ran, and it was the sandbox that refused
    the tool's write into its own folder. A project script that itself makes the copy is not yet
    seen on a real run.
- **With no answer**, seen on another run that day (2026-10-09, OpenCode 1.18.35) under the words
  Routemark gave then: a delegate whose question about a denial nobody answered ran the wait
  command four times, about 100 seconds each, then went on without an answer and looked for a way
  round the denial. It never ended by itself: its Controller stopped it by hand about twelve
  minutes after the question. Routemark has since told a sandboxed delegate to wait for the answer
  once, and then to finish what it can and say in its final words what it could not build or test
  (the loop skill's REFERENCE.md, section 5a).
- **With no answer, given those words**, seen on a third run that day (2026-10-09, OpenCode
  1.18.35): a delegate asked one question, and with no answer ran the wait command twice, about
  100 seconds each, the second ending about four minutes after the question. It then did its
  work, looked for no way round the denial, and ended by itself, saying in its final words that it
  had asked once, that no answer came, and what it could not test.
- Not yet seen on a real run: a delegate that waits once and no more, an answer that comes during
  a second wait, a second question, a run in which the copy succeeds, and a delegate that carries
  on to the end of its task after an answer.
- **It flushes as it goes**, seen for real on 2026-09-21: `progress` asked 22 seconds into a live
  delegation already reported six finished steps, their tokens and the delegate's last words.
- **The usage is the steps' sum.** A real run on 2026-09-19 is why: a six-step run that cost
  0.188 had been recorded as 0.018, the last step alone.
- **OpenCode's own switch, measured** (OpenCode 1.18.35, a free model through OpenCode's own
  `opencode` provider, 2026-10-08; three pairs of runs through `routemark delegate`, on an open
  project, on a sandboxed one, and on a sandboxed one through Routemark's launcher). Without the
  setting, the refused permission ended the run: exit 0, last step `tool-calls`, and the step of
  the task that came after it not done. With it, the delegate was told no and carried on to the
  end: last step `stop`, exit 0, that later step done, and the write outside the project still
  refused. Routemark recorded what was asked both ways. Not measured: a model on the user's own
  plan, OpenCode 1.18.32, a refused `bash` call rather than a refused `write`.
- **What Claude Code's configuration costs a delegate.** The real run's one-line edit opened with
  68,400 input tokens. How much of that is this configuration is measured, not by OpenCode's
  switches but by the sandbox, which hides the same files behind a private home: **34,294 fewer
  input tokens on the first step, 54% less**, on this machine with its `~/.claude/CLAUDE.md` and
  224 skills (2026-09-21).
- **A list read as proof.** The second MacBook pilot reported a model that had worked for four
  minutes as missing because the list was read as proof.
- **Why the export goes through a file.** On OpenCode 1.18.32, through a pipe, `opencode export`
  was measured to stop at a 64 KB boundary (Node exiting before the pipe drained), and `jq` then
  said "parse error: Unfinished string at EOF" -- so a long session, the kind whose failures most
  need reading, could not be read that way, and the error could be mistaken for a bad session.
- **What only the session's record showed.** On 2026-09-24 a step that ended "stop" with 1,080
  output tokens and nothing said held a complete `edit` tool call inside its thinking, which the
  provider never passed on: the model had not given up.
