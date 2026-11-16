"""Pi (`pi`): where it is, what it says about itself, and how to run a task.

Everything below says what it is grounded in. A version is a fact to record and is never compared
(DISC-4): each reading names the version it came from, and nothing in the code below asks.

READ IN THE REAL 1.3.0 SOURCE AND DOCS, 2026-10-18 (`~/Development/Pi-Harness/pi`,
`packages/coding-agent/src/` and `docs/`), on this machine, where 1.3.0 is installed:

- `-p --mode json` runs the prompts and exits (`modes/print-mode.ts`); with standard input not a
  terminal Pi reads it WHOLE and prepends it to the first prompt (`readPipedStdin`, `main.ts`), so
  the task goes there with no positional message. The stream is strict JSON lines on standard
  output, everything else on standard error (`docs/json.md`).
- The first line is the session header, written before anything is asked of a provider; its `cwd`
  is `process.cwd()`, the REAL directory, whatever `PWD` says (`main.ts`). A session is kept at
  `~/.pi/agent/sessions/--<that directory, / made ->--/<time>_<id>.jsonl` (`session-manager.ts`,
  `getDefaultSessionDirPath`), or under `PI_CODING_AGENT_DIR` / `PI_CODING_AGENT_SESSION_DIR` when
  the user set either.
- A finished model call is a `message_end` whose message has the role `assistant`, with `usage`
  for THAT call (`input`, `output`, `cacheRead`, `cacheWrite`, `totalTokens`, a `cost` object;
  `reasoning`, when present, is already inside `output`), a `stopReason` (`stop`, `length`,
  `toolUse`, `error`, `aborted`), `errorMessage` when it failed and `thinkingLevel`, the level that
  response was asked at (`docs/message-types.md`). `turn_end` and `agent_end` repeat it. A
  `message_update` is DELTA-ONLY on the wire: its piece in `assistantMessageEvent` and the
  response's CUMULATIVE usage so far at the top, never the message (`docs/json.md`), so the stream
  grows linearly and nothing of it needs dropping (no repeated copy to cut, as Prime's has).
- **A provider failure in JSON mode exits 0.** `print-mode.ts` sets the exit code to 1 for
  `error`, `aborted` and `length` only inside `if (mode === "text")`. Pi retries some failures on
  its own (`auto_retry_start`, then `auto_retry_end` with `success` and, on the last failure,
  `finalError`). `agent_end` can be followed by a retry, a compaction or queued work;
  `agent_settled` is the end (`docs/json.md`).
- `--thinking <level>` sets the level, clamped to the model's (`agent-session.ts`,
  `setThinkingLevel`; `sdk.ts`). The level a run STARTS at is applied before the stream is
  subscribed to, so a `thinking_level_changed` event is written only for a later change; the
  assistant message's own `thinkingLevel` says the level each response was asked at.
- A `--session <id>` found under ANOTHER directory prints `Session found in different project:
  <where>` on standard OUTPUT and asks `Fork this session into current directory? [y/N]` by reading
  a line of standard input (`promptConfirm`, `main.ts`), BEFORE the task is read from it. Routemark
  keeps a chain in one copy (`copy_of`), so it never asks; the real runs say what it does if it did.
- No permission is asked before a tool call and there is no sandbox of its own (`docs/security.md`).
  Commands its `bash` tool runs get `PI_SESSION_ID`, `PI_SESSION_FILE`, `PI_PROVIDER`, `PI_MODEL`,
  `PI_REASONING_LEVEL`, and every child `AI_AGENT=pi` and `PI_CODING_AGENT=true`
  (`docs/environment-variables.md`).
- With no terminal, a project's `.pi/` resources are skipped unless a trust decision was saved for
  that directory or a parent, `defaultProjectTrust` is `always`, or `--approve` is passed
  (`docs/security.md`). A private copy at another path has no saved decision. `AGENTS.md` and
  `CLAUDE.md` load regardless. Routemark passes neither `--approve` nor `--no-approve` (the founder,
  2026-10-18, 2 A).
- `pi --list-models` prints a table `provider model context max-out thinking images` of the models
  whose provider has a credential (`cli/list-models.ts`, `getAvailable`); `pi auth check --provider
  NAME --json --no-refresh` answers `{"status":"ready",...}` with exit 0, or not_ready / invalid with
  1 or 2, and with `--no-refresh` never renews (so never writes) a token. Its option that adds the
  credential to the answer, and its two subcommands that print one, are never asked (DISC-5, SETUP-2).

RUN FOR REAL through this adapter, 2026-10-18, Pi 1.3.0 on this machine, provider `openrouter`,
models `~deepseek/deepseek-flash-latest` (a virtual model: its answers named
`deepseek/deepseek-v4.1-flash-1017` as `responseModel`) and `deepseek/deepseek-chat`, on a scratch
project and a scratch `ROUTEMARK_HOME` (`docs/reviews/pi-round-2026-10-18/REAL-RUNS-PI.md` is the
record; `shipped/routemark-pi/REPORT.md` names each run):

- The command line below ran a delegation with the task on standard input alone, and it was judged
  and merged; `--session <id>` from the same copy continued the session (same id, `resumed`). `ps`
  shows the process as `pi` and nothing more: Pi sets its own process title.
- `--version` and `--list-models` answer on standard output with no terminal (433 rows, four
  providers); each `auth check` took about 0.14 s.
- No `thinking_level_changed` is written for `--thinking`: the level is on every assistant
  `message_end` as `thinkingLevel` (`high` asked -> `high`; `max` on a model without reasoning ->
  `off`; an unknown word -> a warning on standard error, exit 0, the default level).
- A model the provider does not have: a warning on standard error, ONE refused call (every counter
  0, `stopReason` "error", the provider's words in `errorMessage`), no retry, `agent_settled`,
  exit 0. Through openrouter a `message_update`'s usage stayed 0 until a part's `*_end`.
- A stop (the hold's, or `routemark stop`) is SIGTERM: exit 143, nothing on standard error, nothing
  of Pi left running. The hold held at the end of the first call, one step past an 800-token budget.
- The system message (the user's whole prompt, skills and tool declarations: 142,695 characters
  here) is written three times, in `message_start`, `message_end` and `agent_end`: a kept log is at
  least about 430 KB, most of it that.
- Inside Routemark's sandbox with `inside_a_sandbox`'s answer and none of the user's logins, Pi
  started, wrote its sessions and a fresh credential store of its own in the PRIVATE agent
  directory, tried to take a lock in its install directory (refused, and it carried on), and
  stopped with `No API key found for openrouter.`, exit 1, before any call.
"""

from __future__ import annotations

import copy
import json
import os.path
import re
import shlex
import shutil

from .. import credentials
from . import ask, is_or_above, lines_of, safe_to_grant

NAME = "pi"  # Routemark's name for it: what --harness takes, and its skill is routemark-pi
EXECUTABLE = "pi"  # what it is called on the machine

_TOLD = (
    "Your harness, Pi, runs every tool call without asking anyone first: nothing stands between a "
    "command and its effect but you. It records this whole conversation, every command and its output "
    "included, in a session file outside the current directory, and gives every command you run its "
    "variables PI_SESSION_ID, PI_SESSION_FILE, PI_PROVIDER, PI_MODEL and PI_REASONING_LEVEL, and "
    "AI_AGENT=pi and PI_CODING_AGENT=true: a program you start can tell it runs inside Pi, and a "
    "permission it would ask a person for is never asked."
)


def told_to_the_delegate() -> str:
    """What Pi does to a delegate that it cannot see coming (read in `docs/security.md` and
    `docs/environment-variables.md`, 1.3.0): no permission before a tool call, its `PI_*`
    variables in the delegate's shell, and a session file the delegate does not see kept."""
    return _TOLD


# --- look ----------------------------------------------------------------------------------------------

# A provider's name as Pi's table prints it: a short word. Anything else is not passed to a command.
_A_PROVIDERS_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def _models(table: str) -> list[str]:
    """`provider/model` names from `pi --list-models`: a header line, then a row per model.

    Nothing is a row until the header has been seen, so a Pi with no login, which prints a sentence
    instead of a table, lists nothing. The list decides nothing anywhere in Routemark (the founder,
    2026-09-20): a name is settled with `routemark try`.
    """
    names, in_rows = [], False
    for line in table.splitlines():
        words = line.split()
        if words[:2] == ["provider", "model"]:
            in_rows = True
        elif in_rows and len(words) >= 2:
            names.append(f"{words[0]}/{words[1]}")
    return names


def _ready(executable: str, provider: str) -> bool:
    """Whether Pi's own check says this provider is ready: its status, and exit 0. Never a value:
    the option that adds the credential is not asked, and `--no-refresh` keeps a check from renewing a token."""
    said = ask([executable, "auth", "check", "--provider", provider, "--json", "--no-refresh"])
    try:
        answer = json.loads(said) if said else None
    except json.JSONDecodeError:
        return False
    return isinstance(answer, dict) and answer.get("status") == "ready"


def _logins(executable: str, models: list[str]) -> list[str]:
    """The providers the table names whose check answers ready, each asked once, in the table's order.

    About 0.14 s a check on this machine (2026-10-18), four providers for 433 models: the table's
    distinct providers, never every name Pi knows. Names only (DISC-5), each in a provider name's
    narrow shape and left unchanged by the remover before it reaches a command line (SAFE-4).
    """
    seen: dict[str, None] = {}
    for name in models:
        seen.setdefault(name.split("/", 1)[0], None)
    return [provider for provider in seen
            if _A_PROVIDERS_NAME.fullmatch(provider) and credentials.redact(provider) == provider
            and _ready(executable, provider)]


def look() -> dict | None:
    executable = shutil.which(EXECUTABLE)
    if executable is None:
        return None
    version = ask([executable, "--version"])
    table = ask([executable, "--list-models"]) if version is not None else None
    listed = _models(table) if table else []
    first = (version or "").strip().splitlines()
    found = {
        "name": NAME,
        "executable": executable,
        "version": first[0].strip() if first else None,  # a fact to record, never compared (DISC-4)
        "models": listed,
        "logins": _logins(executable, listed),
    }
    if found["version"] is None:
        found["problem"] = f"{executable} is there but did not answer `--version`. It may be broken."
    elif table is None:
        # A question that FAILED is not a harness with nothing on it (as for every adapter): said as
        # what was read, what was not, and the one thing the user can do.
        found["problem"] = (
            f"Routemark read Pi's version, but could not read its list of models (`{EXECUTABLE} --list-models`). "
            "Pi's logins are checked for the providers that list names, so \"logins: none reported\" above means "
            "they could not be read, not that there are none. To see what is there, run `routemark discover` "
            "yourself, in your own terminal: if your Controller runs Routemark inside its own sandbox, that "
            "sandbox may be what stopped the read. If you ran this in your own terminal already, run the "
            "harness's command named above to see what it says."
        )
    return found


# --- inside a sandbox (SAFE-1) ---------------------------------------------------------------------------

# What of the user's own agent directory a sandboxed Pi reads to be their own Pi, by the names Pi gives
# them (`docs/settings.md`, `docs/extensions.md`, `docs/skills.md`; the catalogue `models-store.ts`).
_SETTINGS = ("settings.json", "models-store.json", "extensions", "skills")


def _agent_dir() -> str:
    """Pi's agent directory by Pi's own rule (`config.ts`, `getAgentDir`): `PI_CODING_AGENT_DIR` when
    the user set it, else `~/.pi/agent`."""
    named = os.environ.get("PI_CODING_AGENT_DIR")
    return os.path.expanduser(named) if named else os.path.expanduser("~/.pi/agent")


def _its_code(executable: str) -> str | None:
    """Where Pi's own code is, by its launcher's rule: the managed launcher at `<dir>/bin/pi` runs the
    release under `<dir>/install` (`~/.pi/agent/bin/pi`, read 2026-10-18); a package install runs
    the package its command links to. None when neither is what is there."""
    real = os.path.realpath(executable)
    above = os.path.dirname(os.path.dirname(real))
    if os.path.basename(os.path.dirname(real)) == "bin" and os.path.isdir(os.path.join(above, "install")):
        return os.path.join(above, "install")
    package = os.path.dirname(real)
    while package != os.path.dirname(package):
        if os.path.basename(package) == "pi-coding-agent":
            return package
        package = os.path.dirname(package)
    return None


def _admitted(agent: str, name: str) -> bool:
    """Whether this entry of the user's agent directory may be linked into the private one.

    The entry itself, and never a LINK in its place: the sandbox follows links, so `skills ->
    ~/.pi/agent` would hand the delegate the whole directory, its credential store included, while
    the answer still said no login (Codex's review of the Pi round, 2026-10-18, S1), and a link to a
    file elsewhere under the home would hand it that file. A folder a user keeps elsewhere and links
    here (their skills with their dotfiles) is not followed in: the skill says so, and the project's
    `readable` list is the user's way to open that folder, their decision. A link INSIDE a real entry
    is the sandbox's to judge, by the real path it leads to, as every file open is.
    """
    path = os.path.join(agent, name)
    return os.path.lexists(path) and not os.path.islink(path) and safe_to_grant(path)


def inside_a_sandbox(executable: str) -> dict | None:
    """What Pi must reach from inside a sandbox with a private home to stay the user's own (SAFE-1).

    MEASURED 2026-10-18 (REAL-RUNS-PI.md, the sandbox step). Pi's code is read where its launcher
    keeps it; its agent directory stays PRIVATE (the private home's `~/.pi/agent`), so its sessions,
    its settings lock and any trust decision are written there and nowhere else; the user's settings,
    model catalogue, extensions and skills are linked into it, read-only. No login is granted: the
    package never names Pi's credential store, and Pi prints no path for it, so `"login"` is empty and
    `delegate` says the delegate runs with none of the user's logins (ROU-181's words). None when Pi's
    code is not where its launcher's rule says.
    """
    code = _its_code(executable)
    agent = _agent_dir()
    # Pi's code is read where its launcher keeps it, which in the managed layout is INSIDE the agent
    # directory (`~/.pi/agent/install`). Never the agent directory itself or a folder above it: a
    # package directory that is the agent directory would be the credential store too (Codex's
    # re-check, finding B); and never the home or above, or directly under it (`safe_to_grant`).
    if code is None or not safe_to_grant(code):
        return None
    if is_or_above(code, agent):  # by identity, not spelling (Codex's third look, finding D)
        return None
    here = [name for name in _SETTINGS if _admitted(agent, name)]
    links = {f".pi/agent/{name}": os.path.join(agent, name) for name in here}
    # Pi's launcher runs its code on the node Pi installed for itself, `$XDG_DATA_HOME/pi-node`, else
    # the first `node` on the PATH. Inside, XDG_DATA_HOME is the private home's, so Pi's own node is
    # linked there; the PATH's is granted as it is. Without it a sandboxed Pi ran on another node
    # found further down the PATH, or would not start where there is none (measured 2026-10-18).
    own_node = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "pi-node")
    # Pi installs its node as a real directory; a LINK in its place is not followed (Codex's re-check,
    # finding A: a link there led to the home), and the rule above holds for it as for every grant.
    has_own_node = os.path.isdir(own_node) and not os.path.islink(own_node) and safe_to_grant(own_node)
    if has_own_node:
        links[".local/share/pi-node"] = own_node
    on_the_path = shutil.which("node")
    nodes = [own_node] if has_own_node else []
    nodes += [on_the_path] if on_the_path and safe_to_grant(on_the_path) else []
    # Pi's own two "where my files are" variables are REMOVED for the sandboxed copy (the contract's
    # None): left in, they point it at the user's real agent or session directory, which the fence
    # refuses, and the run can fail on its first write (Codex's review, finding 2). Inside, Pi then
    # uses the private home's `~/.pi/agent`, which is what the links above are laid into.
    answer = {"login": [], "settings": [code, *(os.path.join(agent, name) for name in here), *nodes],
              "links": links, "environment": {"PI_CODING_AGENT_DIR": None, "PI_CODING_AGENT_SESSION_DIR": None}}
    # Pi also reads skills from a folder other agents share (`docs/skills.md`). It is not shown to a
    # sandboxed delegate (two real runs: 24 refusals for it), and Pi, finding nothing there, cannot
    # know a skill is missing and cannot ask. So it is SAID at launch, with whose decision opening it
    # is (the founder's 5 C of 2026-10-19: "what happens if Pi needs them? Are we sure it will ask?").
    shared = os.path.expanduser("~/.agents/skills")
    if os.path.isdir(shared):
        answer["said"] = [f"Pi also reads skills from {shared}, which the sandbox does not show this delegate, "
                          "so a skill kept there is not followed inside and Pi cannot tell it is missing. If this "
                          "project's work depends on those skills, add that path to `readable` in the project file "
                          "(or put a skill's text into the task): that is your decision."]
    return answer


# --- through Routemark's proxy for API keys (SETUP-2's exception; ROU-186) ------------------------------

# READ in 1.3.0's source (`packages/ai/src/providers/*.ts`, `env-api-keys.ts`) and MEASURED against the real
# 1.3.0 inside Routemark's sandbox with the proxy in front of a stand-in, 2026-10-19
# (`docs/reviews/proxy-round-2026-10-19/MEASURE-P.md`). Each:
# the key's variable, the provider's own origin, the header the key travels in and what stands before it, and
# the path of Pi's own default address. Pi takes no address from a variable or a flag; its models file in the
# agent directory, which inside the sandbox is the PRIVATE home's `~/.pi/agent` (`inside_a_sandbox` above:
# `PI_CODING_AGENT_DIR` is removed, and `models.json` is never linked in), sets one provider's `baseUrl` and
# keeps its built-in models and logins (`docs/models.md`, "To route a built-in provider through a proxy").
_THROUGH_THE_PROXY = {
    "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai", "Authorization", "Bearer ", "/api/v1", []),
    # `providers/anthropic.ts`: ANTHROPIC_AUTH_TOKEN (sent as a bearer token), then ANTHROPIC_OAUTH_TOKEN, are
    # taken before the key.
    "anthropic": ("ANTHROPIC_API_KEY", "https://api.anthropic.com", "x-api-key", "", "",
                  ["ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_OAUTH_TOKEN"]),
    "openai": ("OPENAI_API_KEY", "https://api.openai.com", "Authorization", "Bearer ", "/v1", []),
}


def through_the_proxy(provider: str) -> dict | None:
    """How a sandboxed Pi is pointed at Routemark's proxy for `provider`; None for a provider not covered."""
    if provider not in _THROUGH_THE_PROXY:
        return None
    variable, upstream, header, prefix, path, first = _THROUGH_THE_PROXY[provider]
    return {"variable": variable, "upstream": upstream, "header": header, "prefix": prefix, "path": path,
            "file": ".pi/agent/models.json", "taken_first": list(first),
            "text": lambda address: json.dumps({"providers": {provider: {"baseUrl": address}}})}


# --- command -------------------------------------------------------------------------------------------


def command(executable: str, task: str, provider: str, model: str,
            session: str | None = None, effort: str | None = None) -> tuple[list[str], str]:
    """The argv that runs `task` without interaction, and the task itself, for standard input.

    Only what Routemark has to say is said: print and exit, the JSON stream, the provider and model
    chosen. Nothing of the user's own Pi is switched off (its extensions, skills, MCP servers,
    context files, network: principle 6), no trust is decided for them (neither `--approve` nor
    `--no-approve`, his 2 A), no session is thrown away (DELEG-8) and no key is passed (SETUP-2).

    With `session`, `--session <id>` opens that session and appends the message. Not `--continue`
    (whichever was last here), not `--fork` (the work would be in another session), not
    `--session-id` (which makes one when it is missing).

    With `effort`, `--thinking <level>`, as the user spelled it: Pi clamps it to the model and says
    the level each answer was asked at (`read`'s `effort_applied`). Routemark maps nothing (DELEG-4).
    """
    resuming = ["--session", session] if session else []
    thinking = ["--thinking", effort] if effort is not None else []
    return [executable, "-p", "--mode", "json", "--provider", provider, "--model", model,
            *resuming, *thinking], task


# --- read ----------------------------------------------------------------------------------------------


def _a_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _step(reported) -> dict:
    """One model call's usage, in the words the rest of Routemark already reads (as Prime's: Pi's
    agent packages are the same). `totalTokens` is kept as Pi said it and never summed or shown
    (`measure._NOT_A_COUNTER`); whatever is not a number is left out, never guessed."""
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
    """Whether this line carries usage (DELEG-11): a `message_end`, the call's own final figure.

    A `message_update` carries the response's cumulative usage so far, and "it can remain zero until
    completion when a provider does not report usage while streaming" (`docs/json.md`): one reading,
    the finished calls, so the hold is compared at each call's end and a run goes at most one call
    past its budget. A search, not a parse: `Reading.line` parses once.
    """
    return '"message_end"' in raw


def reading() -> "Reading":
    """`read`, one line at a time, for a reader that has the stream as it arrives (the hold, DELEG-11)."""
    return Reading()


def read(output: str) -> dict:
    """The harness's final words, its token usage and its session id, from a `--mode json` stream.

    `Reading` fed every line: one reading and not two, so what the hold compares while the run goes is
    exactly what `progress` reads off the whole log and what the record keeps when the run ends.
    """
    told = Reading()
    for line, arriving in lines_of(output):
        told.line(line, arriving)
    return told.so_far()


# A level as Pi names one (`off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` in 1.3.0): a short
# word. Matched to that shape, never to the list: Routemark names no levels (DELEG-4).
_A_LEVEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}")


def _a_level(value) -> str | None:
    if not isinstance(value, str) or not _A_LEVEL.fullmatch(value):
        return None
    return value if credentials.redact_said(value) == value else None


class Reading:
    """What `read` says of the lines fed so far: `line(raw)` takes one, `so_far()` answers.

    Only a `message_end` whose message is the assistant's is a finished model call. Usage is the sum of
    those calls, with how many `steps` there were, or None when none was reported. The final message is
    the last one's text, or the error's own words when the last call failed. The session id is kept
    only once a call has FINISHED: a run whose only answer was the provider's refusal opened a session
    and did nothing in it (`diagnose.did_work`).

    How the run ENDED is the last call's alone. When its `stopReason` is "error", `ended_in_error` is
    True (Pi exits 0 all the same); "error" or "aborted" puts its `errorMessage` in `harness_error`.
    An `auto_retry_end` that did not succeed puts Pi's own `finalError` there. A finished call after a
    refusal is a run Pi carried on from: neither is set for it. `effort_applied` is the level Pi said
    it applied: the last `thinking_level_changed`, else the last assistant message's `thinkingLevel`.
    """

    def __init__(self):
        self._said_last: str | None = None
        self._refused: str | None = None
        self._usage: dict | None = None
        self._opened: str | None = None
        self._session: str | None = None
        self._harness_error: dict | None = None
        self._ended_in_error = False
        self._last_step: dict | None = None
        self._changed_to: str | None = None
        self._asked_at: str | None = None
        self._unreadable = 0

    def line(self, raw: str, arriving: bool = False) -> None:
        line = raw.strip()
        if not line.startswith("{"):
            return  # a line for a person, or the other stream's: not one of Pi's events
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            self._unreadable += 0 if arriving else 1
            return
        if not isinstance(event, dict):
            self._unreadable += 0 if arriving else 1
            return
        kind = event.get("type")
        if kind == "session" and isinstance(event.get("id"), str) and event["id"]:
            self._opened = event["id"]
            return
        if kind == "thinking_level_changed":
            self._changed_to = _a_level(event.get("level")) or self._changed_to
            return
        if kind == "auto_retry_end":
            if event.get("success") is False and isinstance(event.get("finalError"), str):
                self._harness_error = {"name": None, "status": None, "message": _cut(event["finalError"])}
            return
        said = event.get("message")
        if kind != "message_end" or not isinstance(said, dict) or said.get("role") != "assistant":
            return
        self._asked_at = _a_level(said.get("thinkingLevel")) or self._asked_at
        step = _step(said.get("usage"))
        parts = said.get("content") if isinstance(said.get("content"), list) else []
        sent_before = {name: value for name, value in (self._last_step or {}).items() if name in _SENT}
        self._last_step = _how_it_ended(said, parts)
        if said.get("stopReason") in ("error", "aborted"):
            self._refused = str(said.get("errorMessage") or f"The request was {said.get('stopReason')}.")
            self._ended_in_error = said.get("stopReason") == "error"
            self._harness_error = ({"name": None, "status": None, "message": _cut(said["errorMessage"])}
                                   if isinstance(said.get("errorMessage"), str) else None)
            if _reported_anything(step):
                self._usage = _added(self._usage or {}, step)
            else:
                # MEAS-9: a refused call's zeros are nothing reported, and never the size the session
                # stands at: the pair that was there stays, and where none was, none is.
                self._last_step = {**{name: value for name, value in self._last_step.items() if name not in _SENT},
                                   **sent_before}
            return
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
        applied = self._changed_to or self._asked_at
        if applied is not None:
            found["effort_applied"] = applied
        if self._unreadable:
            found["unreadable"] = self._unreadable
        return found


_KEPT = 500  # characters of Pi's error words kept on the record: a line, never a page


def _cut(value: str) -> str:
    value = credentials.redact_said(value)
    return value if len(value) <= _KEPT else f"{value[:_KEPT]} ... ({len(value) - _KEPT} more characters not kept)"


def _how_it_ended(said: dict, parts: list) -> dict:
    """How one finished model call ended (FIX-2), off Pi's own fields: facts, never a verdict.
    `reason` goes through the remover BEFORE it is cut to 40 characters."""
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
    """`{"input", "cache_read"}` for one finished call, or nothing at all (MEAS-9): what that call was
    sent fresh and what it re-read, the last call's own, never a sum; half a size is not a size."""
    fresh, reread = (reported.get("input"), reported.get("cacheRead")) if isinstance(reported, dict) else (None, None)
    return {"input": fresh, "cache_read": reread} if _a_number(fresh) and _a_number(reread) else {}


# --- what is kept of the stream (SAFE-4, ROU-110's rule) ---------------------------------------------


def kept_of_a_stream():
    """What Routemark keeps of one of Pi's streams: every line whole, but for a reply that holds a key.

    Pi sends a reply a PIECE at a time, each `message_update` holding its own piece alone, so a piece
    of a key block's body is a line of JSON with letters on their own, which no rule of the remover
    knows. The founder's answer of 2026-10-09: "Once a key block's first line has appeared in a reply,
    nothing more of that reply's pieces is kept; the whole reply is still kept, cleaned, at its end."
    So from the update on which a first line is first seen whole in a part of the reply, each update of
    that reply is kept without its `assistantMessageEvent` (the line's own characters with that member
    cut out); its `message_end`, the reply whole, is kept whole and goes through the remover as every
    line does. Every other line is kept whole, byte for byte.
    """
    return _KeptOfAStream()


class _KeptOfAStream:
    """One stream's lines, and what is remembered between them: each part of the reply so far, whether a
    key block's first line has appeared in it, and the line on which it first appeared.

    That line is handed back by `ended` for a reply that never ended, when it holds the first line
    whole by itself: the remover then writes `[removed]` for it and gives it to the scan, which finds
    the block there as it did before any piece was cut. A first line that arrived split over pieces
    was in no one line, and the scan never found it in the stream; nothing is lost for it.
    """

    def __init__(self):
        self._parts: dict = {}
        self._open = False
        self._first_seen: str | None = None

    def _reset(self) -> None:
        self._parts, self._open, self._first_seen = {}, False, None

    def line(self, raw: str) -> str:
        if '"message_' not in raw:
            return raw
        try:
            event = json.loads(raw)
        except (ValueError, RecursionError):
            return raw
        if not isinstance(event, dict):
            return raw
        kind = event.get("type")
        if kind in ("message_start", "message_end"):
            said = event.get("message")
            if isinstance(said, dict) and said.get("role") == "assistant":
                self._reset()  # a new reply, or the reply whole: kept whole either way
            return raw
        piece = event.get("assistantMessageEvent")
        if kind != "message_update" or not isinstance(piece, dict):
            return raw
        if not self._open:
            index = piece.get("contentIndex")
            for name in ("delta", "content", "toolCall"):
                value = piece.get(name)
                if isinstance(value, str):
                    self._parts[index] = (self._parts.get(index, "") + value) if name == "delta" else value
                elif value is not None:
                    self._parts[index] = json.dumps(value, ensure_ascii=False)
            if any(credentials._KEY_HEADER.search(part) for part in self._parts.values()):
                self._open, self._first_seen = True, raw
        if not self._open:
            return raw
        return _without(raw, "assistantMessageEvent")

    def ended(self) -> str | None:
        seen, unfinished = self._first_seen, self._open
        self._reset()
        return seen if unfinished and seen is not None and credentials._KEY_HEADER.search(seen) else None


_READ = json.JSONDecoder().raw_decode
_BLANKS = re.compile(r"[ \t\n\r]*")


def _without(line: str, member: str) -> str:
    """The line's own characters with one top-level member cut out, comma and all, or the line itself
    when it is not ONE JSON object holding that member once. Never read and written again: the remover
    must see the form the stream carried (SAFE-4)."""
    def past_blanks(at: int) -> int:
        return _BLANKS.match(line, at).end()

    at = past_blanks(0)
    if not line.startswith("{", at):
        return line
    members, at = [], past_blanks(at + 1)
    try:
        while True:
            starts = at
            name, at = _READ(line, at)
            at = past_blanks(at)
            if not isinstance(name, str) or not line.startswith(":", at):
                return line
            _, ends = _READ(line, past_blanks(at + 1))
            members.append((name, starts, ends))
            at = past_blanks(ends)
            if not line.startswith(",", at):
                break
            at = past_blanks(at + 1)
    except (ValueError, RecursionError):
        return line
    if not (line.startswith("}", at) and past_blanks(at + 1) == len(line)):
        return line
    found = [number for number, (name, _, _) in enumerate(members) if name == member]
    if len(found) != 1 or len(members) < 2:
        return line
    (number,) = found
    _, starts, ends = members[number]
    if number + 1 < len(members):
        ends = members[number + 1][1]  # with the comma after it, up to where the next member starts
    else:
        starts = members[number - 1][2]  # the last member: with the comma before it
    return line[:starts] + line[ends:]


# --- what is printed for the user, never run ---------------------------------------------------------

# FIX-2: the outline of a session file `read_command` prints. One line per assistant message: how it
# stopped, its error words, its output tokens and the TYPES of its content -- never a text, a thought,
# a tool's arguments or result, or anything the user said (docs/session-format.md, 1.3.0).
_OUTLINE = ('select(.type == "message" and .message.role == "assistant") | {stop: .message.stopReason, '
            'error: .message.errorMessage, output: .message.usage.output, parts: [.message.content[]?.type]}')

# A session id as Pi makes one (a UUID) or takes one (`--session-id`): letters, digits and dashes.
_A_SESSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")


def _sessions(home: str | None) -> str:
    return f"{shlex.quote(home)}/.pi/agent/sessions" if home else "~/.pi/agent/sessions"


def read_command(session: str | None, home: str | None = None) -> str | None:
    """Pi's session file, read READ-ONLY and narrowed to an outline (FIX-2). Printed, never run.

    Pi's own way to show a session, `--export`, writes an HTML file; jq over the file reads only. The
    file is found by its name, which ends in the id. `home` moves where it is looked for, for a chain
    whose Pi had a private home; None when there is no session.
    """
    if not isinstance(session, str) or not _A_SESSION.fullmatch(session):
        return None
    return f"jq -c {shlex.quote(_OUTLINE)} {_sessions(home)}/*/*_{session}.jsonl"


def forget_command(session: str) -> str | None:
    """How one of Pi's sessions is deleted (Q-12), in words: Pi has no command for it, and its own docs
    say a session is removed by deleting its `.jsonl` file (docs/session-format.md). Never run."""
    if not isinstance(session, str) or not _A_SESSION.fullmatch(session):
        return None
    return (f"Pi has no command that deletes a session: delete its file, "
            f"~/.pi/agent/sessions/*/*_{session}.jsonl (`ls -l` it first to see which it is)")
