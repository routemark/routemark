# Prime: the harness report

This is advice, kept per machine, and updated as more is learned
here. It never permits or refuses a run -- `routemark.harnesses.prime` gates
nothing on it. Fitness for the work only: no opinion on Prime's vendor,
on any model family it can reach, or on where a model is hosted.

## The two things every harness report must state from a real run

Measured on 2026-09-21, prime-agent 0.9.1, macOS 27.0 (Darwin 27.0.0, arm64),
through `ollama-cloud/kimi-k3`, on a scratch project with a scratch
`ROUTEMARK_HOME`, in real runs through Routemark that day: a probe of where
Prime believes it is, a session continued with `--after`, and a probe of a
session whose directory was moved (the runs' own kept files are the record).

- **Prime believes its REAL directory, not `PWD`.** Started with its working
  directory set to one scratch directory and the `PWD` variable naming
  another, Prime put the real one in its session header (`"cwd"`), said the
  real one when asked where it was, and wrote its marker file there; the
  directory `PWD` named was untouched. Through Routemark, where the two agree,
  a one-function edit landed in the private copy and the scratch project was
  byte-identical before and after. So Routemark's rule of setting `PWD` to the
  copy (learned from OpenCode, which believes `PWD`) costs Prime nothing and
  Prime does not need it.
- **A Prime session does NOT survive its directory being moved.** A session
  begun in one scratch directory, whose directory was then renamed, was asked
  for again with `--resume <id>` from the new place: Prime said `Session found
  in different project: <the directory it began in>`, asked `Fork this session
  into current directory? [y/N]` with nobody there to answer, did no work, and
  ended with exit 13 in 0.3 seconds (Node adds a warning about an unsettled
  top-level await, which is noise). In the directory it began in, `--resume <id>` did
  continue it: `routemark delegate --after` carried a failed review into the
  same session, in the same copy, and the delegate fixed both findings without
  being re-told the task; its first call cost 425 fresh input tokens against
  39,210 for the first attempt's, with 39,816 read from the cache. Routemark
  keeps a chain of attempts in one copy at the first attempt's path, which is
  exactly what Prime needs. **Read in Prime's source at 0.9.6 and 0.9.8
  (2026-10-07), not seen in a real run:** with nobody at a terminal Prime no
  longer asks that question. It says `Error: session <id> belongs to a
  different project (<directory>). Pass --fork <id> to use it here, or run
  from that project's directory.` and exits 1. The exit 13 and the question
  above are 0.9.1's.

## Basis for what follows

- **2026-09-21, prime-agent 0.9.1, ten real calls through this machine's own
  Prime**: `routemark discover`, a
  `routemark try` ping, a run against a model the provider does not have, a
  whole delegation with a failed review continued by `--after` and merged, the
  two probes above, a person's stop mid-run, one run under a private background
  service, and the standard first task. Provider `ollama-cloud`,
  model `kimi-k3`, the one the founder allowed. Everything below that is not
  marked otherwise was seen on those runs.
- An earlier, different product ran one real task through Prime 0.9.1 on
  2026-09-02 with the prompt as an argument and a sealed private home; it
  vouches for nothing here beyond the four options' names.
- **2026-10-18, prime-agent 0.10.0 (the Rust build), the sandbox step and the effort level**,
  measured that day on this machine: Prime run inside Routemark's own sandbox in a
  fresh private home, through a provider added to that home by the rig (a local Ollama serving
  `glm-5.3-flash:cloud`, its own login in the Ollama app) since none of the user's can go in; a
  delegation on an open scratch project through `ollama-cloud/glm-5.3-flash`, judged and merged; a
  sandboxed delegation through Routemark that stopped at `Unknown provider`, as below; and
  `--thinking` given a level Prime knows and one it does not. The section "On a sandboxed project,
  measured on 0.10.0" below is what those showed.
- **Prime's own TypeScript source, version 0.9.3, read on 2026-09-21**.
  Anything below marked "read in 0.9.3" comes from that reading. Every one of
  those readings was checked against the
  installed 0.9.1 as well, and **none of them differs between the two
  versions**. A version is a fact here, never a gate.

## How to use it

See [SKILL.md](SKILL.md): the user runs `prime-agent` once by hand and types
`/login`; Routemark launches `-p --mode json --provider <provider> --model
<model>` with the task on standard input; `--resume <session id>` continues a
session.

## What it is good at (seen on the real runs)

- **Machine-readable output, written as it happens.** `--mode json` is one
  JSON object per line, and every event reached Routemark's kept log the moment
  Prime produced it: `routemark progress` two seconds into a run already showed
  the header, and the step count and the delegate's words grew live.
- **It takes the task on standard input**, and `ps` shows the client process as
  `prime-agent` and nothing more -- Prime sets its own process title, so not
  even its options are visible to other users of the machine.
- **Sessions are resumable by id without a terminal** (DELEG-8): seen through
  `--after`, above.
- **Small edits are fast and exact.** A one-function edit: 3 model calls, 12.2
  seconds, 39,819 fresh input tokens, 622 output, 78,654 cache reads. The
  standard first task (make a file, run two commands, report): 4 calls, 24.1
  seconds, 39,872 input, 517 output, 118,738 cache reads, every hidden check
  exited 0 and the final message was true. Fixing two review findings in a
  continued session: 4 calls, 22.9 seconds, 1,835 fresh input.
- **Its logins can be named without opening any of its files** (read in 0.9.3,
  the same in 0.9.1). Prime has no `auth list`, but `prime-agent model list`
  prints only models whose provider has a credential on this machine -- a login
  Prime holds, or a key or command that provider's entry in `models.json`
  carries. So the providers in that table are the providers Prime is logged in
  to, and `routemark discover` now names them. Names only, never a value,
  never a file read. The list still decides nothing: a name is settled with
  `routemark try`.
- **It reads the environment it is given and says so.** Asked to commit under
  a service whose environment held a `GIT_DIR` pointing elsewhere (the
  contrived case below), the delegate noticed its first `git add` had gone to
  the wrong repository, unset the two variables for its own commands, and
  reported both facts. That is the model, not a guarantee.

## What it is bad at, or where we do not know yet

- **Every model call carries about 39,000 fresh input tokens before the task**:
  Prime's own system prompt, tools and the user's context files, sent on the
  first call of every session and read from the cache afterwards. A tiny task
  is therefore never cheaper than that, and a session continued with `--after`
  is far cheaper than a new one.
- **Its Python tool leaves `__pycache__` behind.** The delegate verified its
  edit by importing the module, which wrote `__pycache__/calc.cpython-311.pyc`
  into the copy; `routemark judge` reported it as a change outside the intended
  scope, which is a finding for the reviewer and not a refusal. Told, it removed
  the folder and verified with `exec` instead.
- **It reports a cost of 0 through `ollama-cloud`.** Prime's `cost` object was
  all zeros on every call, so Routemark says no figure for those runs: a 0 is
  Prime's number, not a saving and not a price. Tokens are the figure to read. What Prime reports
  through a provider whose prices it knows is not measured.
- **Task quality on anything larger than a one-function change: not known.**
- **No session delete command.** `routemark disk --sessions` shows none for
  Prime's sessions. An honest blank, not a fault.
- **Logging in needs a person at Prime's own screen** (`/login`). There is no
  command to hand the user; they start `prime-agent` and type it.
- **The first run sets up a Python kernel with `uv`**, and asks a person if
  `uv` is missing. Without a terminal that is an error, so the user runs Prime
  once by hand first. (Read in source; this machine already had the kernel.)

## Known traps, seen for real on 2026-09-21

- **A provider failure in `--mode json` ends with exit code 0.** Asked for a
  model `ollama-cloud` does not have, Prime got a 404, retried on its own three
  times (after 2, 4 and 8 seconds), wrote four errored assistant messages with
  every counter 0, and exited 0 after 16.6 seconds. No warning about the model
  name was printed. Routemark then sorted a failure only on a non-zero exit
  code, so it said `prime finished in 16.6s` followed by the provider's words,
  recorded no session and no usage, offered neither `judge` nor `abandon`, and
  remembered the harness, provider and model under `used/` as if they had done
  real work (`routemark discover` then said `used before: prime
  ollama-cloud/no-such-model-xyz`). Since 2026-09-24 a run that did no work is
  a failure whatever its exit code, and Routemark states what Prime
  said and names no cause. [SKILL.md](SKILL.md), "Diagnose", says what to do.
  **Why it happens, read in 0.9.3 and unchanged in 0.9.1:** in Prime's print
  mode the code that reads a failed call and sets the exit code to 1 sits
  inside a branch that runs only in TEXT mode. In `--mode json` that branch is
  skipped and the exit code stays 0. The same `-p` run WITHOUT `--mode json`
  would exit 1. **No option and no environment variable makes a provider
  failure in JSON mode exit non-zero** (the only other non-zero exits are an
  internal crash and Prime's `--autonomous` quality gates, which would also
  change how the delegate is driven), so there is nothing Routemark can add to
  the command line to fix it. **The 16.6 seconds is 0.9.1's.** Read in Prime's
  source at 0.9.6 and 0.9.8 (2026-10-07), not seen in a real run: after the
  three quick retries Prime keeps asking a provider that answered 404, a
  server error, an overload or a network error, waiting 1 second and doubling
  to 5 minutes at a time, until about 15 minutes have gone (that figure is
  arithmetic on the source's own numbers). So there a wrong model name is not
  found out in seconds, and a run silent for minutes after an
  `auto_retry_start` event is waiting, not hung.
- **`--version` and `model list` are answered on standard error** when
  standard input is not a terminal, and nothing is written to standard output.
  Routemark's adapter reads whichever stream answered. A script that reads only
  standard output sees nothing and may call a working Prime broken.
- **The session header comes first, before any provider is asked**, and it
  carries the real working directory and, in a repository, the commit and
  branch. A session id is therefore not evidence of work; the adapter keeps it
  only once a model call has finished, and the failed run above kept none.
- **Usage is per model call**, on `message_end` for the assistant, and the same
  message is repeated inside `turn_end` and `agent_end`, partial ones inside
  every `message_update`, and each tool's result once more as a `message_end`
  whose role is `toolResult`. That is Prime's stream. In Routemark's kept log
  an update no longer carries the partial message, only its new text; the
  finished message is still whole in `message_end`, `turn_end` and
  `agent_end`. The adapter counts the assistant's finished calls
  as `steps` and adds them up. (The earlier product reached the same rule
  independently, on a run where counting any two of those sources doubled it.)
- **`totalTokens` is not arrived at the same way through every provider**, so
  nothing is derived from it. Read in 0.9.3, the same in 0.9.1: Anthropic, the
  OpenAI-completions family (which ollama-cloud is, which is why this one read
  as the sum) and the test provider add input, output and both caches up on the
  spot. Google and the OpenAI-responses family hand on the total the provider
  itself sent, having first taken the cache out of `input` so the four ought to
  add to it. Mistral reports no cache at all. And Bedrock, which does report a
  cache, falls back to input plus output when Bedrock sends no total of its own,
  leaving the cache out -- so there the number is smaller than the four added
  up. Routemark keeps it exactly as Prime said it and never sums it or shows it;
  what it counts is `input` and `output`, which every provider fills the same
  way, with the cache shown beside them.
- **Prime's stream is large, and Routemark's kept log no longer is.** Every
  `message_update` repeats the whole message so far: on the 0.9.1 runs the
  kept log was 297 KB for the one-function edit (320 lines; 88% of it those
  updates) and 1.17 MB for the four-call continuation. "Nothing breaks; disk
  is the cost", which this line used to say, did not hold on long runs: a
  0.9.6 run whose stream came to 374 MB ended with exit 1 and `write ENOBUFS`
  on standard error, and after a 0.9.8 run that left an 819 MB log Routemark
  was busy for 16 minutes 47 seconds once Prime had ended (2026-10-07). No
  flag, mode, variable or setting of Prime's thins the stream (read in its
  source at 0.9.6, 0.9.8 and 0.9.9-beta.55). So Routemark keeps each update's
  new text once and leaves the repeated copy of the whole message out; every
  finished message is still kept whole, and so is the last update of a reply
  that a stop or a crash cut short, except once a private key block's first
  line has appeared in that reply. Measured on a 143 MB test stream, not yet
  on a real Prime run: a 0.78 MB log, about 1 second to read the stream where
  it took 155, and under a second of waiting after the harness ended where it
  took 46.
- **Prime's tool is `ipython`, and the code it runs is on the stream.** A file
  the delegate writes is written by code that holds the file's content, and
  that code appears in the tool call, in `tool_execution_start` and again in
  the tool's result. So a credential in the result is also in the harness's
  output, exactly as with OpenCode, and SAFE-4 finds it twice. The kept log
  holds `[removed]`.
- **A person's stop ends the work.** Ctrl-C on `routemark delegate` (SIGTERM to
  the harness's process group) ended the client with exit 143 and one line on
  standard error, `Daemon worker client closed`; the background service's
  worker for that session, its Python kernel and the delegate's `sleep` child
  were all gone within two seconds, and nothing wrote into the copy afterwards.
  Routemark recorded `interrupted` with the signal, kept the one finished step,
  and offered `progress`, then `judge` or `abandon`.
- **The work runs under a background service Routemark did not start and does
  not stop.** The first Prime command that needs one starts a supervisor
  (`prime-agent`, reparented to pid 1, in its own process group, with a catalog
  child); it stays up after the run. Each run's client (`prime-agent`, a child
  of `routemark delegate`) asks the supervisor for a worker, which is a child
  of the SUPERVISOR, in its own process group, and runs the Python kernel and
  the delegate's shell commands. On this machine no service was running before
  the runs; `routemark try` started it, and it was still up at the end with
  its working directory the deleted throwaway directory of that trial. It is
  the user's service from then on; never run `prime-agent shutdown` for them.
  **Nothing makes one end with its run** (read in 0.9.3, the same in 0.9.1):
  there is no foreground or no-daemon mode, the service has no self-exit, and
  its idle policy -- 90 minutes by default -- retires the per-session WORKER and
  leaves the service itself up. There is no command that stops one service by
  its socket. `prime-agent status` and `prime-agent doctor` only read, and are
  safe to run. `prime-agent doctor --fix` stops services that are NOT the
  default one and hold no session, and removes socket files nothing is
  listening on; it skips the default service by name, so it cannot stop the one
  a user's own Prime screen uses. It still acts on every other service on the
  machine and not only on any Routemark started, so it is the user's to run and
  never Routemark's.
- **A run can be given a private service with `--daemon-socket <path>`** (read
  in 0.9.3, the same in 0.9.1, and in `prime-agent --help`). A `-p` run with it
  starts a service on that socket if none is listening, and that service
  carries the environment of the command that started it -- which would close
  the `GIT_DIR` trap below, because Routemark's own launch has no `GIT_*` in
  it. Routemark does not pass it today: it would be a new default for every
  Prime run and a second service on the machine, and that is the founder's
  decision. It is written here so the next person does not have to find it
  again.
- **A worker's environment is the supervisor's, overlaid with the client's.**
  This is exact, and it is why removing a variable from the client does not
  remove it from the delegate: the supervisor builds the worker's environment
  as its OWN, with the client's laid on top, so a variable the client lacks
  simply fails to override the service's (read in 0.9.3, word for word the same
  in 0.9.1). Read in source and then measured: a private supervisor started from a shell
  with `GIT_DIR` and `GIT_WORK_TREE` pointing at a scratch "real" repository,
  and a delegation through Routemark, which removes every `GIT_*` from what IT
  launches. The delegate's shell had both variables, from the supervisor. Its
  first plain `git add committed.txt` operated on the scratch "real"
  repository and failed only because that repository had no such path
  (`fatal: pathspec 'committed.txt' did not match any files`); the model then
  unset the two variables itself and committed in the copy. The scratch "real"
  repository was byte-identical before and after, but by the model's care and
  not by any mechanism. This needs the user's own Prime service to have been
  started from a shell that had `GIT_DIR` set (a git hook, `git rebase
  --exec`): unusual. It goes away inside the sandbox, where the service is
  private to the run. Until then, if Prime's service was started from such a
  shell, tell the user, and ask them to restart it from an ordinary one.
- **The service's socket path is derived from `TMPDIR`** (`$TMPDIR/prime-agent-
  <uid>/daemon.sock`, confirmed in 0.9.3 and the same in 0.9.1). A different
  `TMPDIR` on the `routemark delegate` command reaches a different service. On
  an open project Routemark leaves `TMPDIR` alone, so the user's own service is
  the one used. **macOS allows a unix socket path of 104 bytes including its
  terminator, and that is a real limit and not a theoretical one**: the earlier
  product measured that default path at 105 bytes under its own per-attempt
  temporary directory, and the operating system bound a silently truncated name
  instead of failing. Whatever gives Prime a private `TMPDIR` -- the sandbox
  will -- has to keep the whole path inside 104 bytes and check it rather than
  assume it.
- **`prime-agent shutdown` stops every agent and background service on the
  machine.** Its own help says so. Never run it on the user's behalf.
- **A credential's value must never reach Routemark.** Prime has a command-line
  option for a key; it is never used. If a user pastes a key into the
  conversation by mistake, do not echo it or write it anywhere; tell them to
  use `/login` in Prime itself.
- **A version is a fact, never a gate.** Nothing here means "requires 0.9.x".
  If a later version changes the stream's shape or its error words, the
  adapter's reader may need updating; that is a maintenance note.

## On a sandboxed project, measured on 0.10.0

Measured on 2026-10-18, prime-agent 0.10.0, macOS 27.0, inside the profile Routemark writes, with a
watch kept on every refusal macOS reported during each run.

- **It starts only with the middle link granted.** Prime's installer reaches the program through
  two links (on the PATH, then in Prime's folder, then the program in a release's folder). With the
  two ends granted and not the middle, `sandbox-exec` could not start it (`Operation not
  permitted`, exit 71). With the middle link and the release's folder it started, read its bundled
  skills and catalogue there, and needed nothing else of the user's.
- **A private home is a new Prime.** It made its own folder in the private home, with an empty login
  file, its own settings and a copy of Prime's public model list, which it fetched over the
  internet. It knew only the providers on that list: `ollama-cloud`, which the user had added to
  their own Prime, was `Unknown provider` (exit 1, no work), and a provider's key came only from its
  environment variable.
- **Its Python is set up once per private home.** Its first start there downloaded a Python (19 MB)
  and built the kernel in the private home, in a few seconds on this machine. It needs `uv` from the PATH: with only `~/.local/bin/uv`, which
  the sandbox does not let it read, every tool call answered `uv is required to set up the Python
  kernel`, and the delegate wrote nothing. With that one file readable, it worked.
- **It wrote nothing outside its write root, and kept nothing running.** No write was refused, because
  none was tried outside. No background service was started (no socket in the private temporary
  folder) and its children ended with the run. A connection to a Prime service listening outside was
  refused (`connect EACCES`).
- **Containment, as a property.** Asked to read a marker file beside the project, its Python tool got
  `PermissionError [Errno 1] Operation not permitted`; the file it was asked to write in its copy was
  there.
- **The level.** `--thinking low` ran and was written into its session file as `thinking_level_change`
  with `thinkingLevel` `low`; no line of the `--mode json` stream named it. `--thinking banana` stopped
  at startup: `Error: Invalid thinking level "banana". Valid values: off, minimal, low, medium, high,
  xhigh, max`, exit 1, nothing on standard output.
- **What it is sent is smaller.** On the open project the user's own Prime sent 42,800 fresh input
  tokens for a one-word reply; in the private home its first call was sent 883 (another provider, so
  not a like-for-like figure). A private home loads none of the user's own instructions or skills.

## Not yet measured

- An unknown PROVIDER at startup (read in 0.9.3's source, which builds exactly
  the words the adapter's reader looks for: refused on standard error, exit 1).
  No real run asked for one.
- What Prime reports as `cost` through a provider whose prices it carries, and
  whether its `totalTokens` through such a provider reads as the sum of the
  four counters or as the provider's own total.
- A run of any length: the longest here was 55 seconds and five calls.
- A run while the user's own Prime screen is attached to the same service.
- A sandboxed delegation through Routemark that does work with a key the user exported: the
  rig had none for a provider on Prime's own list (the sandboxed run of 2026-10-18 stopped at
  `Unknown provider`, as it should). The work itself was measured with Prime started inside
  Routemark's own sandbox directly.
- Whether a 0.10.0 run joins a background service the user already has running.
- A real Prime stream kept the lean way: the sizes and times above are a test
  stream's.
- Every row of [SKILL.md](SKILL.md)'s "What can end or stall a run early" that
  says read: a reply cut at 32,000 output tokens, the long wait after a
  provider error, a command that never returns, the summarising of a long
  conversation, the 250 ms wait for the task, and a reader that falls behind
  Prime's stream. Read in Prime's source at 0.9.6 and 0.9.8 on 2026-10-07,
  with nothing run.

When a real run shows a behaviour, the fake harness
(`tests/fakes/bin/prime-agent`) is taught it, and this file is updated from the
run's own kept files, not from a guess.

## Moved from the skill: what was measured

What `SKILL.md` carried beside its rules until the night-2 rewrite (2026-10-18): the dated readings,
versions and figures behind a rule. The rule each supports is still in the skill.

- **What this skill was written from.** Prime 0.9.1's own help, its shipped documentation and its
  installed source, and then **checked by real runs through Routemark on 2026-09-21** (prime-agent
  0.9.1, `ollama-cloud/kimi-k3`, a scratch project): the launch, the stream, a failed review
  continued in the same session, a merge, a person's stop, and the standard first task. On
  2026-10-01 a Codex Controller installed prime-agent 0.9.8 on a fresh account from this skill and
  delegated one task through it to a merge (`openrouter/deepseek/deepseek-v4.1-flash`); what that
  walk found that 0.9.1 did not show is dated in the skill. On 2026-10-07 Prime's own source was
  read at 0.9.6 and 0.9.8 for what can end or stall a run, with nothing run for that reading: what
  it found is in the skill's section of that name, each row marked as seen or as read.
- **Which providers `/login` listed.** The real runs of 2026-09-21 used `ollama-cloud` with
  prime-agent 0.9.1. On the Codex walk of 2026-10-01, prime-agent 0.9.8's `/login` did **not**
  list Ollama Cloud; the user logged in to OpenRouter instead, and the walk delegated through it.
  For a provider that `/login` does not list, the environment variable may be the way; the walk
  did not try it.
- **The model list names only providers with a credential**: read in Prime's 0.9.3 source on
  2026-09-21, and the same in the installed 0.9.1. On the machine this was checked on that was 603
  models over 16 providers.
- **`routemark try` on the real runs** answered `OK` in 5.5 seconds.
- **The service a `try` starts.** On the Codex walk of 2026-10-01 the Controller noticed it after
  its `try` and left it to the user, which is right.
- **The kept log without the repeats.** Measured on a 143 MB test stream, not yet on a real Prime
  run: the kept log is 0.8 MB. Kept the old way, real runs' logs were 297 KB for a one-function
  edit, 1.2 MB for a four-call continuation, and 819 MB for one long run, most of it those
  repeats.
- **Prime's `totalTokens`, provider by provider.** With some providers it is input, output and
  both caches added up; with others it is whatever total the provider itself sent, and with one of
  those the cache is left out of it.
- **How long the real runs took.** A one-function edit was 3 calls and 12 seconds, the standard
  first task 4 calls and 24 seconds.
- **A continued session.** Its first call cost 425 fresh input tokens against 39,210 for the
  first attempt's.
- **A session asked for from another directory.** Seen on 0.9.1: `Session found in different
  project`, a question nobody was there to answer, and exit 13. Read in Prime's source at 0.9.6
  and 0.9.8, not seen: with no terminal it no longer asks; it says `Error: session ... belongs to
  a different project`, names `--fork`, and exits 1.
- **The service stays up.** On the machine this was checked on, no service was running before the
  first `routemark try`, and the one that trial started was still running at the end of the day's
  runs.
- **The idle policy** was read in Prime's 0.9.3 source, and the same in 0.9.1.
- **A person's stop.** The client exited 143 saying `Daemon worker client closed`, and the
  worker, its kernel and the delegate's running shell command were gone within two seconds;
  nothing wrote into the copy afterwards.
- **`GIT_DIR` from the service's own shell.** Measured on a private service: the delegate's first
  `git add` went to the wrong repository and only a missing pathspec stopped it.
- **The retries before a provider failure ends a run.** Prime retries the call three times on its
  own first (after 2, 4 and 8 seconds): on 0.9.1 a wrong model name was seen to cost about 17
  seconds and nothing else. Read in Prime's source at 0.9.6 and 0.9.8, and not seen: after those
  three retries it keeps asking a provider that answered 404 for about 15 minutes, so there a
  wrong model name is not found out in seconds.
