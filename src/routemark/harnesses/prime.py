"""Prime (`prime-agent`): where it is, what it says about itself, and how to run a task.

Everything below says what it is grounded in. Four kinds of ground, and they
are not equal.

RUN FOR REAL through this adapter, 2026-09-21, prime-agent 0.9.1 on this
machine (a version is a fact to record and is never compared, DISC-4), provider
`ollama-cloud`, model `kimi-k3`, ten calls on a scratch project with a scratch
home (`docs/real-runs-prime-2026-09-21.md`; the kept streams are the record):

- The command line below runs a task with the TASK ON STANDARD INPUT and no
  positional message; `ps` shows the client as `prime-agent` and nothing else
  (Prime sets its own process title). `--resume <id>` continued a session with
  the same id in the directory it began in (`delegate --after`, DELEG-8).
- **With standard input not a terminal, `--version` AND `model list` are
  answered on STANDARD ERROR and nothing is written to standard output.** Prime
  takes its standard output over for the JSON stream as soon as it sees no
  terminal. Routemark always asks without a terminal, so `look()` reads
  whichever stream answered; `harnesses.ask` reads standard output alone, which
  is what OpenCode uses. The table is a header `provider model context max-out
  thinking images` and one row per model: 603 rows over 16 providers here.
- `--mode json` writes one JSON object per line, flushed as it happens (a
  `progress` two seconds in saw the header; the step count grew live): first a
  session header `{"type":"session","id",...,"cwd","rlmDepth","git"}` whose
  `cwd` is Prime's REAL directory (with `PWD` naming another directory it
  worked and wrote in the real one: SETUP-5), then the session's events. A
  finished model call is a `message_end` whose message has the role `assistant`
  and carries `usage` for THAT call (`input`, `output`, `cacheRead`,
  `cacheWrite`, `totalTokens` -- which through ollama-cloud was the four added
  up, and is not arrived at that way on every provider: see the 0.9.3 reading
  below -- and `cost` as an object of
  amounts, every one 0 through ollama-cloud), a `stopReason` (`toolUse` on a
  tool-calling turn, `stop` on the last, `error` when the provider refused)
  and, when it failed, `errorMessage`. The same message is repeated inside
  `turn_end` and `agent_end`, partial ones inside every `message_update` (88%
  of a 297 KB log for a one-function edit), the task comes back as a
  `message_end` with the role `user`, and every tool result comes back as a
  `message_end` with the role `toolResult`. Prime's tool is `ipython`; its
  code, holding whatever it writes, is on the stream in the tool call, in
  `tool_execution_start` and in the result (SAFE-4 finds a written credential
  twice, as with OpenCode).
- The header is written before anything is asked of a provider: a run whose
  model the provider did not have has a header and no work. `read()` keeps the
  session only once a call has FINISHED, and that run's record holds none.
- **A provider failure during the run, in JSON mode, EXITS 0.** Prime retries
  three times on its own (`auto_retry_start` after 2, 4 and 8 s, then
  `auto_retry_end` with `success:false`), writes four errored assistant
  messages with every counter 0, and exits 0 after 16.6 s. No warning about the
  model's name is printed: an unknown MODEL under a known provider is simply
  asked for. `read()` reports the error's words as the message and no usage;
  what the rest of Routemark makes of an exit code of 0 is not this module's.
  It was the founder's finding: an attempt that ends having done no work
  failed, whatever the exit code was (`diagnose.failed`, FIX-2 as reworded on
  2026-09-24; no words are read to decide it). Nothing here changed for it, and
  nothing here should: an adapter reports, and whether an attempt failed is
  read off the record's facts, in one place. What this module DOES report is
  Prime's own field: when the last call's `stopReason` is "error", `read()` says
  `ended_in_error`, and `diagnose.failed` reads that too, because the same
  refusal after work also exits 0 (Codex's review of the who-concludes round).
- A session does NOT survive its directory being moved: `--resume <id>` from
  the new place says `Session found in different project: <where it began>`,
  asks `Fork this session into current directory? [y/N]`, does nothing and
  exits 13 (SETUP-5). Routemark keeps a chain in one copy, so it never asks.
- Prime does its work in a detached background service, started by the first
  command that needs one (`routemark try` started this machine's, and it was
  still up at the end, with the deleted throwaway directory as its cwd). Each
  run's worker is the SERVICE's child, in its own process group; the client is
  Routemark's. A person's stop (SIGTERM to the client's group) ended the client
  with exit 143 and `Daemon worker client closed` on standard error, and the
  worker, its kernel and the delegate's shell child were gone within 2 s.
- The worker's environment is the SERVICE's own overlaid with the client's
  (`{...process.env, ...launchEnv}` in its supervisor): a `GIT_DIR` the service
  was started with is in the delegate's shell even though Routemark removed it
  from the client. Measured with a private service at a private `TMPDIR`: the
  delegate's first `git add` went to the other repository and only a missing
  pathspec stopped it; the model then unset the variables itself. Its socket
  path is `$TMPDIR/prime-agent-<uid>/daemon.sock` (104 bytes at most), so a
  private `TMPDIR` reaches a private service with no change to the four-argument
  contract, which is what the sandbox (W1.3) will use; on an open project
  Routemark leaves `TMPDIR` alone and the user's own service is the one used.

READ IN THE REAL 0.9.3 TYPESCRIPT SOURCE, 2026-09-21 (`~/Development/PrimeAgent/
prime-agent`, the monorepo behind the published package;
`docs/prime-source-study-2026-09-21.md` is the study and cites every line). Every
finding here was checked against the INSTALLED 0.9.1 bundle as well and NONE of
them differs between the two versions. A version is a fact and is never compared
(DISC-4): this says which version a reading came from, and nothing in the code
below asks:

- **The exit code of a failed JSON run is 0 because the code that would make it
  1 is inside a text-mode branch.** `modes/print-mode.ts`: `if (mode ===
  "text")` wraps the ONLY place a `stopReason` of `error` or `aborted` sets the
  exit code to 1. In `--mode json` that branch never runs. The only other
  non-zero exits are a thrown error and the `--autonomous` quality gates, which
  would also change how the delegate is driven. **No flag and no environment
  variable makes a provider failure in JSON mode exit non-zero**, so there is
  nothing for `command()` to add: it is the founder's finding, not the
  adapter's to close (`docs/real-runs-prime-2026-09-21.md`, item 1 of the last
  section).
- **`totalTokens` is a number Prime passes on, not one definition.** Nine
  provider families fill it in `packages/ai/src/providers/`, in three ways.
  Anthropic, the OpenAI-completions family (which is what ollama-cloud is, and
  why the real run's read as a sum) and the test provider ADD `input`, `output`,
  `cacheRead` and `cacheWrite` up on the spot. Google and the OpenAI-responses
  family PASS THE PROVIDER'S OWN TOTAL THROUGH, having first subtracted the
  cache out of `input` so that the four ought to add to it -- ought, because
  Prime never compares its four counters with the total it was handed. Mistral pins both
  cache counters to 0. And Bedrock, which has real cache counters, falls back to
  `input + output` when Bedrock sends no total of its own, which leaves the
  cache OUT: there the number is smaller than the four added up. So it is
  neither reliably the sum nor reliably anything else. `_step` below keeps it on
  the record exactly as Prime said it, and Routemark never sums it or shows it
  (`measure._NOT_A_COUNTER`), which is right under every one of those meanings.
- **`model list` names Prime's logins** (`_logins` above says how, with the
  source it rests on). The adapter reports them; nothing gates on them.
- **The worker's environment is `{...process.env, ...launchEnv}` in the
  supervisor**, where `process.env` is the SERVICE's own and `launchEnv` is the
  whole of the client's, collected for a client-owned (print, JSON, RPC) worker.
  A variable the client does NOT have therefore does not remove the service's:
  it simply fails to override it, which is why a `GIT_DIR` the service was
  started with reached the delegate's shell even though Routemark strips every
  `GIT_*` from its client.
- **A client CAN have a private service, with a public flag and no change to the
  four-argument contract**: `--daemon-socket <path>`, which `cli/args.ts` parses
  and `--help` documents. A `-p` run with it spawns a detached supervisor on
  that socket if none is listening, with the CLIENT's environment. What
  `command()` cannot do is choose a path PER RUN: the contract gives it the
  executable, the task, the provider, the model and a session, and not the run
  or its copy. Naming one fixed Routemark-owned socket would be a new default
  for every Prime run, so it is the founder's decision and is NOT done here.
- **Nothing ends a service with its run.** There is no foreground or no-daemon
  mode (the `--no-daemon` wording left in Prime's interactive screen names a
  flag its parser no longer has), the supervisor has no self-exit, and idle
  eviction -- 90 minutes by default -- evicts WORKERS and leaves the supervisor
  up. `shutdown` stops every agent and service the user has, the user's own
  included, and nothing here ever runs it. `status` and `doctor` only read.
  `doctor --fix` shuts down non-default services that hold no session and
  removes orphaned socket files, and skips the DEFAULT one by name -- but it
  does that for every service on the machine and not only ours, so it is the
  user's command and not Routemark's.
- A startup failure (no login at all, an unknown PROVIDER, no key for the
  provider) is said on standard error and exits 1. Routemark names no cause
  from those words (FIX-2): the Controller reads them in the kept log. It has
  no command that deletes a session.
- `--resume` WITHOUT an id is refused when nobody is at a terminal.

READ IN SOURCE, 2026-10-07, at 0.9.6, 0.9.8 and 0.9.9-beta.55
(`docs/reviews/harness-limits-2026-10-07/prime.md`, section 3, which quotes every
line) and again in the 0.9.3 source on this machine; and MEASURED in the sizes of
two real runs' kept logs (373.6 MB at 0.9.6, 818.7 MB at 0.9.8), not yet in a
real stream read through `kept_of_a_stream` below, which is the founder's run:

- **Every `message_update` carries the whole message so far**, as its top-level
  `message`, beside the new text in `assistantMessageEvent` (a `text_delta`,
  `thinking_delta` or `toolcall_delta` with its `contentIndex` and `delta`; a
  `text_end`, `thinking_end` or `toolcall_end` with the finished PART, as
  `content` or `toolCall`). A long reply is therefore written quadratically:
  12,831 updates of about 63,000 characters each for deltas that came to
  190,172. The event's own nested copy (`partial`) is dropped by Prime's service
  before the line is written, so a line holds the message whole once. No flag,
  mode, environment variable or setting thins the stream. The client writes
  `type`, `message`, `assistantMessageEvent` in that order when it rebuilds an
  update from the service's compact form and `type`, `assistantMessageEvent`,
  `message` when it passes one through, and the Rust tag builds its line from a
  map: `_lean` below reads the member by its name, wherever it stands.
- **A message Prime streams ends in a `message_end`**, an aborted one included
  (`packages/agent/src/agent-loop.ts`, 0.9.3). One with no end is a client that
  was stopped or died mid-reply, or a stream that threw something other than an
  abort, which that loop rethrows without one.
- Prime writes its events without waiting for the reader and has no handler for
  a failed write (rows 18 and 19 of that file's table): a reader that falls
  behind is a hazard of its own, and the 0.9.6 run ended on `write ENOBUFS`.

MEASURED 2026-10-18 at 0.10.0, Prime's Rust build, inside Routemark's own profile and in scratch
homes outside it (docs/reviews/pi-round-2026-10-18/MEASURE-M.md); `inside_a_sandbox` below says what
a sandboxed run is given:

- **`-p --mode json` starts no background service at 0.10.0**: no socket was made in a private
  `TMPDIR`, inside the sandbox or outside it, and the client's children (`uv`, the Python kernel)
  were in its own process group and gone when it ended. What the notes above say of the service is
  0.9.x's (0.9.8, given a command it does not have, still started one). Whether 0.10.0's `-p`
  joins a service the user already has running was not measured.
- **`--thinking <level>`** takes off, minimal, low, medium, high, xhigh or max. Any other word stops
  it at startup: `Error: Invalid thinking level "<word>". Valid values: ...` on standard error, exit
  1, nothing on standard output. The level it used is written to the SESSION FILE as a
  `thinking_level_change` entry (`thinkingLevel`), and to nothing on the `--mode json` stream, which
  is all `read` is given: so `read` never says a level was applied (DELEG-4, C2 of the Pi round).

NOT YET KNOWN: what Prime reports as `cost` through a provider whose prices it
carries; whether `totalTokens` through such a provider reads as the sum or as
the provider's own total; a run longer than 55 seconds and five calls; a run
while the user's own screen is attached to the same service; the startup
failures above, which are read and not run.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shlex
import shutil
import subprocess

from .. import credentials
from . import _ANSI, lines_of, safe_to_grant

NAME = "prime"  # Routemark's name for it: what --harness takes, and its skill is routemark-prime
EXECUTABLE = "prime-agent"  # what it is called on the machine


def told_to_the_delegate() -> None:
    """Nothing (F36). Prime has no rule about paths outside the project: its tools run without asking
    (packages/coding-agent/src/core/tools/bash.ts refuses only a working directory that does not
    exist), so there is nothing it does to a delegate that the delegate must be told."""
    return None


def _asked(argv: list[str], timeout: float = 30) -> str | None:
    """What one of Prime's own commands printed, on whichever stream it used, or None.

    `harnesses.ask` with one difference: Prime answers on standard error when
    there is no terminal (see the module's note), so an empty standard output
    is not a harness that said nothing.
    """
    try:
        done = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return _ANSI.sub("", done.stdout or done.stderr) if done.returncode == 0 else None


def _models(table: str) -> list[str]:
    """`provider/model` names from `prime-agent model list`: a header line, then a row per model.

    Nothing is a row until the header has been seen, so a Prime with no login,
    which prints a sentence instead of a table, lists nothing. The list decides
    nothing anywhere in Routemark (the founder, 2026-09-20).
    """
    names, in_rows = [], False
    for line in table.splitlines():
        words = line.split()
        if words[:2] == ["provider", "model"]:
            in_rows = True
        elif in_rows and len(words) >= 2:
            names.append(f"{words[0]}/{words[1]}")
    return names


def _logins(models: list[str]) -> list[str]:
    """The providers named in that table, each once: Prime's logins, in Prime's own words.

    Prime has no `auth list`, but it does not need one. `model list` prints
    `refreshAvailableModels()`, which ends in `getAvailable()`, which keeps only
    a model whose `hasConfiguredAuth` is true -- `authStorage.hasAuth(provider)`
    or a key or command that provider's entry in `models.json` carries (read in
    the real 0.9.3 source, 2026-09-21; the same in 0.9.1). So a provider in that
    table HAS a credential on this machine, and its name is a login's name.

    A NAME, never a value, and nothing of Prime's is opened to get it (DISC-5,
    SETUP-2): these are the words Prime itself printed, which the adapter is
    already reading for `models`. It is stated and gates nothing, exactly as the
    model list does (the founder, 2026-09-20).
    """
    seen: dict[str, None] = {}
    for name in models:
        seen.setdefault(name.split("/", 1)[0], None)
    return list(seen)


def look() -> dict | None:
    executable = shutil.which(EXECUTABLE)
    if executable is None:
        return None
    version = _asked([executable, "--version"])
    models = _asked([executable, "model", "list"])
    listed = _models(models) if models else []
    found = {
        "name": NAME,
        "executable": executable,
        "version": version.strip() or None if version else None,  # a fact to record, never compared (DISC-4)
        "models": listed,
        # Prime has no `auth list`; its model table names its logins anyway, and
        # only their names (`_logins`, DISC-5, SETUP-2). No file of Prime's is
        # opened for this or for anything else.
        "logins": _logins(listed),
    }
    if found["version"] is None:
        found["problem"] = f"{executable} is there but did not answer `--version`. It may be broken."
    elif models is None:
        # A question that FAILED is not a harness with nothing on it. Prime
        # opens a file of its own before it answers this one, so a sandbox that
        # denies it its own state directory -- Codex's own, found in the first
        # real Codex session, 2026-09-22 -- makes it fail, and the empty list
        # then reads exactly like a harness with no models and no logins. This
        # decides nothing: Routemark still concludes nothing from the list
        # (the founder, 2026-09-20).
        #
        # Said as what was read, what was not, and the one thing the user can do (the sweep,
        # item 4): the Codex walk of 2026-10-01 was told "the models and logins above" when
        # nothing was printed above. A sandbox is said as a possibility, never as the cause.
        found["problem"] = (
            f"Routemark read Prime's version, but could not read its list of models "
            f"(`{EXECUTABLE} model list`). Prime's logins are read from that list, so "
            '"logins: none reported" above means they could not be read, not that there are none. '
            "To see what is there, run `routemark discover` yourself, in your own terminal: if your "
            "Controller runs Routemark inside its own sandbox, that sandbox may be what stopped the read. If you "
            "ran this in your own terminal already, run the harness's command named above to see what it says."
        )
    return found


def inside_a_sandbox(executable: str) -> dict | None:
    """What Prime must reach from inside a sandbox, with a private home, to be the user's own program.

    Measured against the real 0.10.0 inside Routemark's own profile on 2026-10-18
    (docs/reviews/pi-round-2026-10-18/MEASURE-M.md), every path asked of Prime or of the links that
    lead to it, never assumed:

    - every LINK on the way from the program on the PATH to the program itself. Prime's installer
      puts a link on the PATH to a link in Prime's own folder to the program in a release's folder,
      and with only the two ends granted `sandbox-exec` could not start it: following a link means
      reading it. Read with `readlink`, never opened;
    - the folder the program is in: Prime's bundled skills, its model catalogue and the runtime its
      Python tool installs from are there. Granted only when Prime's own `prompt` command names a
      file inside it (its bundled skills' `<location>`s), so a program sitting in a folder of other
      tools, the PATH's own, never makes that folder readable without Prime naming it. And `prompt`
      is asked only of a Prime whose `--help` lists it: 0.9.8 has no such command and took
      `prime-agent prompt` as a TASK, asked a model and started a background service (measured
      in a scratch home);
    - no login (`"login"` empty). Prime names no login file in anything it prints, and the folder
      in the home where it keeps its keys, its settings and the user's own providers is not its
      program's folder: a private home's Prime makes a new one of its own, knows only the providers
      in Prime's public catalogue, and takes a key from the provider's environment variable alone
      (the delegate is given the environment Routemark runs in). `delegate` says so when the run
      starts (ROU-181). Nothing here names a file in that folder (SETUP-2's census).

    Nothing else was needed: in a fresh private home Prime made its own folder there, downloaded its
    Python and built its kernel there, wrote nothing outside the write root, and started no
    background service (0.10.0 runs `-p` in the client's own process tree, which ended with the
    run). A service listening outside was refused to it (`connect EACCES`). Its Python tool needs
    `uv`, found on the PATH: one the sandbox cannot read (a `uv` under the home) leaves the delegate
    with no working tool, which the skill says.

    None when the links lead nowhere or Prime did not name its folder: `no_sandbox_answer` says
    which command ran and what it printed.
    """
    chain = _the_links_from(executable)
    folder = _the_folder_prime_runs_from(executable)[0] if chain is not None else None
    if folder is None:
        return None
    return {"login": [], "settings": [*chain[:-1], folder], "links": {}, "environment": {}}


def no_sandbox_answer(executable: str) -> tuple[str, str]:
    """When `inside_a_sandbox` has no answer: which of Prime's commands ran, what it printed in shape,
    what Routemark needed, and the one command the user can run to see it. No word of what Prime
    printed is said, so there is nothing for the remover to take out."""
    if _the_links_from(executable) is None:
        return (f"Routemark followed the links from `{EXECUTABLE}` on your PATH and did not reach the program they "
                "lead to. Routemark needed the folder Prime runs from", f'ls -l "$(command -v {EXECUTABLE})"')
    why = _the_folder_prime_runs_from(executable)[1]
    if why == "help":
        return (f"Routemark ran `{EXECUTABLE} --help`, and it lists no `prompt` command. Routemark needed the "
                "folder Prime runs from, which that command names", f"{EXECUTABLE} --help")
    if why == "silent":
        return (f"Routemark ran `{EXECUTABLE} prompt`, and it did not answer. Routemark needed the folder Prime "
                "runs from, which that command names", f"{EXECUTABLE} prompt")
    if why == "home":
        return (f"Routemark followed `{EXECUTABLE}` to the folder it runs from, and that folder is your home, a "
                "folder above it, or a folder directly under it, which Routemark never opens to a delegate. "
                "Routemark needed a folder of Prime's own, further down",
                f'ls -l "$(command -v {EXECUTABLE})"')
    return (f"Routemark ran `{EXECUTABLE} prompt`, and it named no file in the folder Prime's program is in. "
            "Routemark needed that folder, where Prime keeps its bundled skills", f"{EXECUTABLE} prompt")


_LINKS_FOLLOWED = 40  # a chain longer than this is a loop, and leads to no program


def _the_links_from(executable: str) -> list[str] | None:
    """Each path the links from `executable` lead through, the program itself last; None for a loop.

    `readlink` reads where a link points and opens nothing. The first link is the executable, which
    the sandbox grants already; every one after it must be readable too, or the chain stops there.
    """
    chain, at = [], executable
    for _ in range(_LINKS_FOLLOWED):
        try:
            target = os.readlink(at)
        except OSError:
            return chain or [at]
        at = os.path.normpath(os.path.join(os.path.dirname(at), target))
        chain.append(at)
    return None


_A_LOCATION = re.compile(r"<location>([^<>\n]+)</location>")
_A_COMMAND_NAMED_PROMPT = re.compile(r"^\s+prompt\s", re.M)


def _the_folder_prime_runs_from(executable: str) -> tuple[str | None, str]:
    """(the program's real folder, "") when Prime's own `prompt` names a file in it; else (None, why).

    `why` is "help" when Prime's `--help` lists no `prompt` command (and `prompt` is then never
    run: an older Prime takes it as a task), "silent" when `prompt` did not answer, and "elsewhere"
    when nothing it named is in that folder.
    """
    if not _A_COMMAND_NAMED_PROMPT.search(_asked([executable, "--help"]) or ""):
        return None, "help"
    said = _asked([executable, "prompt"])
    if said is None:
        return None, "silent"
    folder = os.path.dirname(os.path.realpath(executable))
    if not safe_to_grant(folder):
        # A program kept directly in the home, above it, or in a folder directly under it (its own
        # hidden folder, where its keys are): never granted however Prime names its skills there
        # (Codex's review of the Pi round, and its re-check's finding B).
        return None, "home"
    if any(os.path.realpath(named).startswith(folder + os.sep) for named in _A_LOCATION.findall(said)):
        return folder, ""
    return None, "elsewhere"


# Through Routemark's proxy for API keys (SETUP-2's exception; ROU-186). READ off the 0.10.0 program
# (`strings`: the variables it names, in the order it names them) and the design's runs against a local
# listener, then MEASURED against the real 0.10.0 inside Routemark's sandbox with the proxy in front of a stand-in
# (2026-10-19, `docs/reviews/proxy-round-2026-10-19/MEASURE-P.md`). Prime takes no address from a variable
# or a flag; its models file in the agent folder, which inside the sandbox is a NEW folder in the private home (`inside_a_sandbox` above), sets one
# provider's `baseUrl` and keeps Prime's built-in models. Each: the key's variable, the provider's own origin,
# the header the key travels in and what stands before it, the path of Prime's own default address, and what
# Prime takes before the key.
_THROUGH_THE_PROXY = {
    "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai", "Authorization", "Bearer ", "/api/v1", []),
    "anthropic": ("ANTHROPIC_API_KEY", "https://api.anthropic.com", "x-api-key", "", "", ["ANTHROPIC_OAUTH_TOKEN"]),
    "openai": ("OPENAI_API_KEY", "https://api.openai.com", "Authorization", "Bearer ", "/v1", []),
}


def through_the_proxy(provider: str) -> dict | None:
    """How a sandboxed Prime is pointed at Routemark's proxy for `provider`; None for a provider not covered."""
    if provider not in _THROUGH_THE_PROXY:
        return None
    variable, upstream, header, prefix, path, first = _THROUGH_THE_PROXY[provider]
    return {"variable": variable, "upstream": upstream, "header": header, "prefix": prefix, "path": path,
            "file": ".prime/agent/models.json", "taken_first": list(first),
            "text": lambda address: json.dumps({"providers": {provider: {"baseUrl": address}}})}


def command(executable: str, task: str, provider: str, model: str,
            session: str | None = None, effort: str | None = None) -> tuple[list[str], str]:
    """The argv that runs `task` without interaction, and the task itself, for standard input.

    Only what Routemark has to say is said: print and exit, the JSON stream,
    and the provider and model that were chosen. Nothing of the user's own Prime
    is switched off (its context files, skills, extensions, thinking level:
    principle 6), no session is thrown away (`--no-session` would end DELEG-8),
    no key is ever passed (Prime has an option for one; SETUP-2), and no
    background-service socket is named (the module's note says why).

    With `session`, `--resume <id>` opens that session and appends the message.
    Not `--continue`, which is whichever session was last in this directory,
    and not `--fork`, which leaves the work in a different one.

    With `effort`, the level the user gave goes to Prime's own `--thinking`, spelled as they spelled
    it (DELEG-4): Routemark names no levels and maps nothing. Prime refuses one it does not know at
    startup, in its own words, before any stream (0.10.0, measured 2026-10-18). Without one, nothing
    is added and Prime keeps its own setting.
    """
    resuming = ["--resume", session] if session else []
    thinking = ["--thinking", effort] if effort is not None else []
    return [executable, "-p", "--mode", "json", "--provider", provider, "--model", model,
            *thinking, *resuming], task


def _a_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _step(reported) -> dict:
    """One model call's usage, in the words the rest of Routemark already reads.

    The adapter contract names `input` and `output`. Beside them `measure` and
    `progress` read a nested `cache`, keep a `total` on the record and leave it
    out of what they SAY, and say a `cost` that is one number. Prime spells
    those `cacheRead`, `cacheWrite`, `totalTokens` and `cost.total`. Whatever is
    not a number is left out, never guessed at.

    `totalTokens` is passed through and never relied on. Prime's own providers
    do not agree on how it is arrived at (the 0.9.3 reading in the module's
    note): some add the four counters up, some hand on whatever total the
    provider sent, and one of those leaves the cache out of its fallback. A sum
    of it across calls would therefore be a sum of numbers that were not made
    the same way, so nothing sums it: `measure` counts `input` and `output`,
    which every provider fills the same way, and shows the cache beside them.
    """
    if not isinstance(reported, dict):
        return {}
    cost = reported.get("cost")
    flat = {"input": reported.get("input"), "output": reported.get("output"),
            "total": reported.get("totalTokens"),
            "cost": cost.get("total") if isinstance(cost, dict) else None}
    step: dict = {name: value for name, value in flat.items() if _a_number(value)}
    cache = {name: value for name, value in (("read", reported.get("cacheRead")),
                                             ("write", reported.get("cacheWrite"))) if _a_number(value)}
    if cache:
        step["cache"] = cache
    return step


def _added(total: dict, step: dict) -> dict:
    for name, value in step.items():
        total[name] = _added(dict(total.get(name) or {}), value) if isinstance(value, dict) \
            else total.get(name, 0) + value
    return total


def _reported_anything(step: dict) -> bool:
    return any(_reported_anything(value) if isinstance(value, dict) else bool(value) for value in step.values())


def carries_usage(raw: str) -> bool:
    """Whether this line of Prime's output carries usage (DELEG-11): a `message_end`.

    The adapter names the event, as `kept_of_a_stream` is the adapter's: nothing outside one knows
    a harness's event names. A `message_update` carries a snapshot of the message so far and is
    never counted (F1), so it is not named here. A search, not a parse: `Reading.line` parses once,
    and an end that is not the assistant's own finished call adds nothing there.
    """
    return '"message_end"' in raw


def reading() -> "Reading":
    """`read`, one line at a time, for a reader that has the stream as it arrives (the hold, DELEG-11)."""
    return Reading()


def read(output: str) -> dict:
    """The harness's final words, its token usage and its session id, from a `--mode json` stream.

    `Reading` fed every line: one reading and not two, so what the hold compares with the budget
    while the run goes (`Reading.so_far` after each line) is exactly what `progress` reads off the
    whole log and what the record keeps when the run ends. What it says is `Reading`'s.
    """
    told = Reading()
    for line, arriving in lines_of(output):
        told.line(line, arriving)
    return told.so_far()


class Reading:
    """What `read` says of the lines fed so far: `line(raw)` takes one, `so_far()` answers.

    Only a `message_end` whose message is the assistant's is a finished model
    call; everything else that carries a message repeats one or holds part of
    one. Usage is the sum of those calls, with how many `steps` there were, or
    None when none was reported. The final message is the last one's text, or
    the error's own words when the last call failed.

    The session id is in the header, which is written before anything is asked
    of a provider, so it is kept only once a call has FINISHED: a run whose only
    answer was the provider's refusal opened a session and did nothing in it,
    and must not read as a run that did work (`diagnose.did_work`). A call that
    failed is not a step, and its usage is added only if it reported any. Where it
    reported none, what `last_step` says a step was sent is left as it stood
    (MEAS-9): the call before's, or nothing at all, and never the refusal's zeros.

    How the run ENDED is the last call's alone (Codex's review of the
    who-concludes round, C4, C6 and W-O4). When the last call's `stopReason` is
    "error", `ended_in_error` is True and `harness_error` holds its
    `errorMessage`: Prime's own field, and Prime exits 0 all the same. A refused
    call that Prime retried and then carried on from -- a finished call after it
    -- is not how the run ended: neither is set for it, and the last words are
    the last text said, never the refusal's.

    `arriving` on a line is `lines_of`'s: the last line of a text that has not
    ended, which may be half an event and is not counted unreadable. `so_far`
    hands back copies: what a caller keeps of one answer is not changed by the
    next line.
    """

    def __init__(self):
        self._said_last: str | None = None  # the last non-empty text a finished call said
        self._refused: str | None = None  # the last call's own error words, while the last call is a refused one
        self._usage: dict | None = None
        self._opened: str | None = None
        self._session: str | None = None
        self._harness_error: dict | None = None
        self._ended_in_error = False
        self._last_step: dict | None = None
        self._unreadable = 0

    def line(self, raw: str, arriving: bool = False) -> None:
        line = raw.strip()
        if not line.startswith("{"):
            return  # a line for a person, or the other stream's: not one of Prime's events
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            self._unreadable += 0 if arriving else 1
            return
        if not isinstance(event, dict):
            self._unreadable += 0 if arriving else 1
            return
        if event.get("type") == "session" and isinstance(event.get("id"), str) and event["id"]:
            self._opened = event["id"]
            return
        said = event.get("message")
        if event.get("type") != "message_end" or not isinstance(said, dict) or said.get("role") != "assistant":
            return
        step = _step(said.get("usage"))
        parts = said.get("content") if isinstance(said.get("content"), list) else []
        sent_before = {name: value for name, value in (self._last_step or {}).items() if name in _SENT}
        self._last_step = _how_it_ended(said, parts)
        if said.get("stopReason") in ("error", "aborted"):
            self._refused = str(said.get("errorMessage") or f"The request was {said.get('stopReason')}.")
            self._ended_in_error = said.get("stopReason") == "error"
            # FIX-2: Prime's own report of the failure, off its own field. Prime gives no name
            # and no code beside it, so neither is guessed; the words are the provider's. The
            # LAST refused call's only: an earlier one's words are not this one's.
            self._harness_error = ({"name": None, "status": None, "message": _cut(said["errorMessage"])}
                                   if isinstance(said.get("errorMessage"), str) else None)
            if _reported_anything(step):
                self._usage = _added(self._usage or {}, step)
            else:
                # MEAS-9: Prime writes a refused call with every counter 0. Those zeros are nothing
                # reported, as they are for the usage just above, and read as what the call was sent
                # they would be said as a session of 0 tokens. A call that failed is not a step, so
                # the size is still what the harness reported its last step was sent: the pair that
                # was there stays where it was, as OpenCode's last finished step stands after an
                # error. Where nothing was there, nothing is: absent, never zero.
                self._last_step = {**{name: value for name, value in self._last_step.items() if name not in _SENT},
                                   **sent_before}
            return
        # A call that finished: whatever was refused before it, Prime carried on from (W-O4).
        self._refused, self._harness_error, self._ended_in_error = None, None, False
        self._session = self._opened
        text = "".join(part["text"] for part in parts
                       if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str))
        if text.strip():
            self._said_last = text.strip()
        if step:
            self._usage = _added(self._usage or {}, step)
            self._usage["steps"] = self._usage.get("steps", 0) + 1

    def so_far(self) -> dict:
        found = {"message": self._refused if self._refused is not None else self._said_last,
                 "usage": copy.deepcopy(self._usage), "session": self._session}
        if self._harness_error is not None:
            found["harness_error"] = dict(self._harness_error)
        if self._ended_in_error:
            found["ended_in_error"] = True
        if self._last_step is not None:
            found["last_step"] = dict(self._last_step)
        if self._unreadable:
            found["unreadable"] = self._unreadable
        return found


_KEPT = 500  # characters of Prime's error words kept on the record: a line, never a page


def _cut(value: str) -> str:
    value = credentials.redact_said(value)
    return value if len(value) <= _KEPT else f"{value[:_KEPT]} ... ({len(value) - _KEPT} more characters not kept)"


def _how_it_ended(said: dict, parts: list) -> dict:
    """How one finished model call ended (FIX-2), off Prime's own fields: facts, never a verdict.

    `reason` is its `stopReason`, `output` the output tokens it reported, and the rest whether its
    content held a non-empty `text` part, a `toolCall` or a `thinking` part (Prime's content types,
    docs/session-format.md in its source). `reason` goes through the remover BEFORE it is cut to 40
    characters, as `_cut` does: a cut that halves a key keeps a head no rule knows (the F2 round's review).
    In the form the stream carried it (`credentials.redact_said`), as every word the record keeps is.
    After them, where the call reported both as numbers, what it was sent (`_sent`, MEAS-9).
    """
    kinds = {part.get("type") for part in parts if isinstance(part, dict)}
    reason = said.get("stopReason")
    output = (said.get("usage") or {}).get("output") if isinstance(said.get("usage"), dict) else None
    return {"reason": credentials.redact_said(reason)[:40] if isinstance(reason, str) else None,
            "output": output if _a_number(output) else None,
            "said": any(isinstance(part, dict) and part.get("type") == "text"
                        and isinstance(part.get("text"), str) and part["text"].strip() for part in parts),
            "called_a_tool": "toolCall" in kinds,
            "thought": "thinking" in kinds,
            **_sent(said.get("usage"))}


_SENT = ("input", "cache_read")


def _sent(reported) -> dict:
    """`{"input", "cache_read"}` for one finished call, or nothing at all (MEAS-9).

    What that one call was sent, off its own `usage`: `input`, what it was sent fresh, and
    `cacheRead`, what it re-read. The two together are the size the session stands at, which every
    further call in it is sent again; they are the last call's own and never a sum over calls. A
    value that is not a number is left out, never guessed, and then so is the other: half a size
    is not a size. A refused call that reported nothing is not a step, and its zeros are not put
    in the place of what the call before it was sent (`Reading.line`).
    """
    fresh, reread = (reported.get("input"), reported.get("cacheRead")) if isinstance(reported, dict) else (None, None)
    return {"input": fresh, "cache_read": reread} if _a_number(fresh) and _a_number(reread) else {}


def kept_of_a_stream():
    """What Routemark keeps of one of Prime's streams (OBS-1, SAFE-4): each update's new text once.

    The founder's decision of 2026-10-07: "Routemark keeps each update's new text and drops the
    repeated copy of the whole message; every finished message is still kept whole." A
    `message_update` is kept without its top-level `message` member: what is left is its new text,
    in `assistantMessageEvent`. A `message_end`, and every other line, is kept whole, and so is
    any line that is not the shape expected (not one JSON object, a `type` or a `message` written
    twice, a `message` that is not an object, an update with no `assistantMessageEvent`).
    """
    return _KeptOfAStream()


class _KeptOfAStream:
    """One stream's lines, each as it is kept, and the one thing remembered between them.

    What is remembered is the last update's line, WHOLE, while its message has no end: a run
    stopped or dead mid-reply writes no `message_end`, and that line is then the only whole copy
    of what the delegate was saying. `ended` hands it back when the stream stops, so the scan sees
    no less of an unfinished message than it did when every update was kept whole. It is forgotten
    when the assistant's own `message_end` arrives (the line `read` takes for a finished call),
    which is kept whole itself, and replaced by each later update, so it is one line at a time.
    """

    def __init__(self):
        self._unfinished: str | None = None

    def line(self, raw: str) -> str:
        """What is kept of this line: the line, or an update's own characters less its `message`."""
        # Nearly every line is neither an update nor, with one remembered, an end: a search is all it costs.
        if '"message_update"' not in raw and (self._unfinished is None or '"message_end"' not in raw):
            return raw
        members = _members(raw) or []
        kind = [value for name, value, _, _ in members if name == "type"]
        said = [number for number, member in enumerate(members) if member[0] == "message"]
        if len(kind) != 1 or len(said) != 1 or not isinstance(members[said[0]][1], dict):
            return raw
        (number,) = said
        if kind[0] == "message_end" and members[number][1].get("role") == "assistant":
            self._unfinished = None
        if kind[0] != "message_update" or "assistantMessageEvent" not in (member[0] for member in members):
            return raw  # not an update, or one with no new text beside its message: kept whole
        self._unfinished = raw
        _, _, starts, ends = members[number]
        if number + 1 < len(members):
            ends = members[number + 1][2]  # with the comma after it, up to where the next member starts
        else:
            starts = members[number - 1][3]  # the last member: with the comma before it
        return raw[:starts] + raw[ends:]

    def ended(self) -> str | None:
        """The stream has stopped: the last update's whole line, for a message that never ended."""
        unfinished, self._unfinished = self._unfinished, None
        return unfinished


_READ = json.JSONDecoder().raw_decode  # one JSON value starting at a place in a text, and where it ends
_BLANKS = re.compile(r"[ \t\n\r]*")


def _members(line: str) -> list[tuple[str, object, int, int]] | None:
    """Each member of a line that is ONE JSON object and nothing else: (its name, its value, where
    its name starts in the line, where its value ends). None for any other line.

    The places are what this is for. What is kept of an update is the stream's own characters with
    one member cut out, so the remover sees the rest in the form the stream carried it (SAFE-4).
    Reading the line and writing it again would change its escapes, and a value one form catches
    and the other does not took the F2 round three fix passes. The values are read only to find
    where each ends and to know an update from every other event; nothing here is written back.
    """
    def past_blanks(at: int) -> int:
        return _BLANKS.match(line, at).end()

    at = past_blanks(0)
    if not line.startswith("{", at):
        return None
    members, at = [], past_blanks(at + 1)
    try:
        while True:
            starts = at
            name, at = _READ(line, at)
            at = past_blanks(at)
            if not isinstance(name, str) or not line.startswith(":", at):
                return None
            value, ends = _READ(line, past_blanks(at + 1))
            members.append((name, value, starts, ends))
            at = past_blanks(ends)
            if not line.startswith(",", at):
                break
            at = past_blanks(at + 1)
    except (ValueError, RecursionError):
        return None  # not JSON, or nested past what the reader follows: kept whole
    return members if line.startswith("}", at) and past_blanks(at + 1) == len(line) else None


# FIX-2: the outline of a session file `read_command` prints. One line per assistant message: how
# it stopped, its error words, its output tokens and the TYPES of its content -- never a text, a
# thought, a tool's arguments or result, or anything the user said. Prime keeps a session at
# `~/.prime/agent/sessions/<id>.jsonl`, the header naming the id (docs/session-format.md in its
# source, 0.9.3); the file is FOUND by that header, not by its name, and only read.
_OUTLINE = ('select(.type == "message" and .message.role == "assistant") | {stop: .message.stopReason, '
            'error: .message.errorMessage, output: .message.usage.output, parts: [.message.content[]?.type]}')


def read_command(session: str | None, home: str | None = None) -> str | None:
    """Prime's session file, read READ-ONLY and narrowed to an outline (FIX-2). Printed, never run.

    Not a `prime-agent` subcommand: any of them can start Prime's background service, which is
    the user's (the module's note). A grep for the session's header over the session files, and jq
    over the one it names. `home` moves where the files are looked for, for a chain whose Prime had
    a private home; None when there is no session.
    """
    if not isinstance(session, str) or not session.strip():
        return None
    where = f"{shlex.quote(home)}/.prime/agent/sessions" if home else "~/.prime/agent/sessions"
    header = shlex.quote(f'"id":"{session}"')
    return (f"jq -c {shlex.quote(_OUTLINE)} "
            f"\"$(grep -lF {header} {where}/*.jsonl | head -n 1)\"")
