"""OpenCode: where it is, what it says about itself, and how to run a task.

`command`, `read` and `read_command` are grounded in OpenCode 1.18's own source
(`opencode run --help`, and the CLI's `--format json` event emitter, read
directly from the installed build since no real run is executed here):

- `run [message..] --model provider/model --format json` prints one JSON
  object per line, each `{"type", "timestamp", "sessionID", ...}`. A finished
  text reply is a `"text"` event carrying `part.text`; a finished turn is a
  `"step_finish"` event carrying `part.tokens` (`input`, `output`, `reasoning`,
  `cache: {read, write}`) and `part.cost`; a provider failure surfaces as an
  `"error"` event carrying `error.name` and, often, `error.data.message`. An
  error event carries a `sessionID` like any other, but a session that was
  only opened is not work, so `read` does not take the session from one.
  OpenCode 1.18.25 also carries a `total` among them, seen on the MacBook pilot
  (2026-09-21): {"total": 98712, "input": 44673, "output": 279, "reasoning": 0,
  "cache": {"write": 0, "read": 53760}}, where 44673 + 279 + 53760 == 98712 --
  OpenCode's own total INCLUDES the cache reads. It is kept on the record
  exactly as reported, summed step to step the way every counter here is, and
  left out of what Routemark works out and says (`measure.delegate_tokens`,
  `measure.delegate_beside`): showing it beside the others would print it as
  one more thing on top of counters it is already the sum of. `reasoning` is
  filled from the provider's reasoning detail beside its output count, which is
  part of that output count, so it is never added to output either
  (`measure.delegate_tokens`).
- Without `--auto`, an unanswered permission request is auto-rejected rather
  than waited on, so `run` never blocks on a terminal that is not there. The
  refused tool call's own `tool_use` event then carries `state.status` "error"
  and OpenCode's fixed "The user rejected permission to use this specific tool
  call." (seen on real runs), which `read` records as the delegate having
  ASKED (OBS-4). `run` also denies OpenCode's own `question` tool for pattern
  "*", which takes it out of the model's list altogether (run.ts and
  `Permission.disabled`, 1.18.25 and 1.18.30 alike), so a delegate under `run`
  cannot put a question that way; `read` still reads that tool's shape.
- `run`'s handler, read out of the installed 1.18.30 build, does
  `let p = process.stdin.isTTY ? void 0 : await Bun.stdin.text()` and combines
  that with any positional message before its "You must provide a message"
  guard. So when its standard input is not a terminal OpenCode reads ALL of it
  and takes it as the message. Confirmed here without spending anything
  (2026-09-20, a bogus model in a throwaway home): with the task piped in and
  NO positional message it gets past that guard and opens a session, failing
  only on the model; with empty standard input and no message it prints
  "You must provide a message or a command" and exits 1. It reads to the end,
  so whoever writes it must close the pipe.
- A failure OpenCode itself reports arrives as its `error` event: a name
  (`APIError`, `ProviderAuthError`, `UnknownError`, ...) and `data`, where an
  `APIError` carries `statusCode` and the provider's words
  (packages/schema/src/v1/session.ts). `read` records that name, code and
  words as the fact they are and concludes nothing from them: which cause a
  code means is the provider's to say (Kimi sends 403 for a used-up quota), and
  the Controller's to read (FIX-2, the founder, 2026-09-24).
"""

from __future__ import annotations

import copy
import json
import re
import shlex
import shutil
from datetime import datetime, timezone

from .. import credentials
from . import ask, lines_of

NAME = "opencode"
# The recipes Routemark ships (`shipped/recipes`) install this harness and no other: said where an image from one of
# them holds no command of another harness's name (the founder's K2 of 2026-11-10).
IN_THE_RECIPES = True


# F36, found by real runs: a command that NAMED a path outside the project ended a run unattended
# twice (`cp` to /tmp, the streaks trial, 2026-09-23; `cd /private/tmp` after nine minutes of good
# work, Codex's settle delegate). Read in OpenCode's source (the 1.18.25 checkout,
# packages/opencode/src/tool/shell.ts): the shell tool resolves the literal paths given to cd, rm, cp,
# mv, mkdir, touch, chmod, chown and cat, and asks `external_directory` for one outside the project,
# as it does for a command whose working directory is outside it; read, write, edit, glob and grep
# ask the same (tool/external-directory.ts). `ls`, a redirect and an argument with a `$` in it are
# not looked at. Unattended, `opencode run` answers no, and the refusal ends the run
# (session/processor.ts). The ask folder is written through its variable for that reason.
_TOLD = (
    "Your harness refuses, without asking anyone, any path outside the current directory (other than one "
    "your user has allowed for you, which your task names if so) named to cd, "
    "cp, mv, mkdir, rm, touch, chmod or cat in a command, or given to its own file tools (read, write, "
    "edit, glob, grep) -- /tmp and your temporary folder included -- and that refusal ends your run on the "
    "spot, with your work unfinished. To work from another directory, make one inside the current "
    "directory (mkdir -p work && cd work), keep scratch files there, and remove it when you have finished "
    "with it. The one exception is the ask folder named below, which you always write as "
    "\"$ROUTEMARK_ASK_DIR\", never as a path."
)


def told_to_the_delegate() -> str:
    """What OpenCode does to a delegate that names a path outside its copy: said to every delegate (F36)."""
    return _TOLD


# OpenCode 2.0's `auth list` (2.0.31, measured 2026-10-17: docs/reviews/night-2026-10-18/MEASURE-PA.md):
# a plain table, a provider's name, then a label or a variable's NAME, then how the login is kept
# (`stored`, `environment`), padded with spaces, with no header and no path; or this one sentence.
_NO_LOGINS = "No authenticated integrations"
_COLUMNS = re.compile(r"\s{2,}")
_A_PROVIDERS_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()+-]{0,79}")
_HOW_IT_IS_KEPT = re.compile(r"[a-z][a-z_-]{0,39}")


def _logins(listing: str | None) -> list[str] | None:
    """Names from `opencode auth list`, in either shape it has had; None when its shape was not read.

    It prints a name and a kind per login, never a value (DISC-5). 1.x: a `┌  Credentials` block
    with a `●` line per login. 2.0: the table above. A 2.0 name is taken only in the narrow shape a
    provider's name has, and only when the credential remover leaves it as it is (SAFE-4): a row
    that is anything else makes the whole answer unread, which `look` says, rather than a list
    with something missing from it. An empty answer is an answer, and says there are none.
    """
    lines = (listing or "").splitlines()
    if any(line.startswith("┌") for line in lines):
        names, in_credentials = [], False
        for line in lines:
            if line.startswith("┌"):
                in_credentials = "Credentials" in line
            elif in_credentials and line.startswith("●"):
                words = line.lstrip("● ").split()
                names.append(" ".join(words[:-1]) or words[0])
        return names
    rows = [line.strip() for line in lines if line.strip()]
    if not rows or rows == [_NO_LOGINS]:
        return []  # an empty answer is an answer: no logins (as it always was read)
    names = []
    for row in rows:
        columns = _COLUMNS.split(row)
        if not (len(columns) >= 2 and _HOW_IT_IS_KEPT.fullmatch(columns[-1])
                and _A_PROVIDERS_NAME.fullmatch(columns[0]) and credentials.redact(columns[0]) == columns[0]):
            return None
        names.append(columns[0])
    return names


def look() -> dict | None:
    executable = shutil.which(NAME)
    if executable is None:
        return None
    version = ask([executable, "--version"])
    models = ask([executable, "models"])
    logins = ask([executable, "auth", "list"])
    names = _logins(logins) if logins is not None else None
    found = {
        "name": NAME,
        "executable": executable,
        "version": version.strip() if version else None,  # a fact to record, never compared (DISC-4)
        "models": models.split() if models else [],
        "logins": names or [],
    }
    if version is None:
        found["problem"] = f"{executable} is there but did not answer `--version`. It may be broken."
    elif unanswered := [name for name, answer in (("models", models), ("auth list", logins))
                        if answer is None]:
        # A question that FAILED is not a harness with nothing on it. OpenCode
        # opens its own log file for writing before it answers either of these,
        # so a sandbox that denies that write -- Codex's own, found in the first
        # real Codex session, 2026-09-22 -- makes both fail, and an empty list
        # then reads exactly like a harness with no logins and no models. Say
        # which question went unanswered instead. This decides nothing: the
        # lists stay as they are, and Routemark still concludes nothing from
        # them (the founder, 2026-09-20).
        #
        # Said as what was read, what was not, and the one thing the user can do (the sweep,
        # item 4): the Codex walk of 2026-10-01 was told "the models and logins above" when
        # nothing was printed above. A sandbox is said as a possibility, never as the cause.
        words = {"auth list": ("its logins", f"its logins (`{NAME} auth list`)"),
                 "models": ("its list of models", f"its list of models (`{NAME} models`)")}
        read = [words[name][0] for name in words if name not in unanswered]
        unread = [words[name][1] for name in words if name in unanswered]
        found["problem"] = (
            f"Routemark read {NAME}'s version" + "".join(f" and {part}" for part in read)
            + f", but could not read {' or '.join(unread)}."
            + (' So "logins: none reported" above means they could not be read, not that there are none.'
               if "auth list" in unanswered else "")
            + " To see what is there, run `routemark discover` yourself, in your own terminal: if your "
            "Controller runs Routemark inside its own sandbox, that sandbox may be what stopped the read. If you "
            "ran this in your own terminal already, run the harness's command named above to see what it says."
        )
    elif names is None:
        # It ANSWERED, in a shape this adapter does not read (2.0 changed it once already, ROU-181). An
        # answer read as nothing is not a harness with no logins: said as unread, never as none.
        found["problem"] = (
            f"Routemark read {NAME}'s version and its list of models, but `{NAME} auth list` answered in a "
            "shape Routemark does not read, so \"logins: none reported\" above means they could not be read, "
            f"not that there are none. To see them yourself, run `{NAME} auth list` in your own terminal."
        )
    return found


def _places(listing: str | None) -> dict[str, str]:
    """`opencode debug paths`: a name, then a path, on each line (home, data, cache, config, ...)."""
    places = {}
    for line in (listing or "").splitlines():
        name, _, path = line.strip().partition(" ")
        if path.strip():
            places[name] = path.strip()
    return places


def _login_file(listing: str | None, home: str | None) -> str | None:
    """The login file's path, from the first line of `opencode auth list`, which names it.

    The harness writes it with `~` when it is under the home and as an absolute
    path when it is not. Only the path is taken. The file is never opened here
    or anywhere in Routemark (SETUP-2), and its name is not in this source: it
    is whatever the harness says it is. OpenCode 2.0 prints no such line (its
    table names no file), and the answer is then None.
    """
    for line in (listing or "").splitlines():
        if line.startswith("┌") and "Credentials" in line:
            path = line.split("Credentials", 1)[1].strip()
            if path.startswith("~/") and home:
                path = home.rstrip("/") + path[1:]
            return path if path.startswith("/") else None
    return None


def inside_a_sandbox(executable: str) -> dict | None:
    """What OpenCode must reach from inside a sandbox, with a private home, to stay the user's own.

    Measured against the real 1.18.30 (docs/sandbox-launch-measurements-2026-09-21.md, candidate
    b3), and every path is ASKED of the harness, never assumed (charter principle 4):

    - the login file, read-only, and a link to it where a private home's OpenCode looks for it.
      Nothing but `XDG_DATA_HOME` moves where it looks, and pointing that at the real data
      directory makes OpenCode die on its own log file; Seatbelt follows the link to the real path.
      The delegate can read this file too, and Routemark says so (the founder, 2026-09-21);
    - the settings directory, read-only, through `OPENCODE_CONFIG_DIR`: without it the sandboxed
      harness silently has none of the user's MCP servers and none of their `permission` block;
    - the model catalogue, read-only, through `OPENCODE_MODELS_PATH`: without it the first launch
      in a new private home knows only the models built into the binary. A 2.x inside a container
      reads this file IN PLACE OF its build's own list, and a 2.1.3 cannot read the shape a 2.2.5
      writes, so the file is not taken into an image (`"not_in_an_image"`; 2026-11-13,
      docs/reviews/rou-209-2026-11-13/MEASURE.md); a sandboxed run keeps it;
    - not readable, although it sits in the settings directory: `service.json`, where 2.0 keeps its
      background service's port and password (2.0.31, measured 2026-10-17). That service runs with the
      user's full access and the sandbox leaves localhost open, so the profile denies the file by name;
    - `standalone`, only when the harness's own `run --help` names `--standalone`: `command()` then
      starts a sandboxed run with a private server of its own (MEASURE-PA-2.md, question 3). An older
      harness whose help does not name it is started as before.

    No write anywhere: a login that renews its own token cannot save the new one (held read-only
    by the founder's decision). None when the harness did not name its data, settings and cache
    directories, or named a login file outside its data directory: `no_sandbox_answer` then says
    what it printed.

    OpenCode 2.0 names no login file (`auth list` is a table with no path) and keeps its logins in
    its own database, which it reads its old login file into only when that database was made by
    1.x, never a new one: a private home's database is always new (2.0.31, measured and read in its
    build on 2026-10-17, docs/reviews/night-2026-10-18/MEASURE-PA.md). So on 2.0 the answer grants
    no login at all ("login" empty): the delegate runs with none of the user's logins and
    `delegate` says so. Nothing here names the file (SETUP-2's census: a harness's credential store
    is never named in the package).
    """
    places = _places(ask([executable, "debug", "paths"]))
    data, config, cache = places.get("data"), places.get("config"), places.get("cache")
    if not (data and config and cache):
        return None
    login = _login_file(ask([executable, "auth", "list"]), places.get("home"))
    if login is not None and not login.startswith(data + "/"):
        return None
    catalogue = f"{cache}/models.json"
    # Whether this harness has a private server for one run, asked of its own help and never decided by
    # its version: the help text is matched and never said.
    private = "--standalone" in (ask([executable, "run", "--help"]) or "")
    # 2.0 keeps its background service's port and password in the settings directory (MEASURE-PA.md), and
    # that service runs with the user's full access: the directory is granted and that one file is not.
    answer = {"login": [], "settings": [config, catalogue], "links": {}, "unreadable": [f"{config}/service.json"],
              "environment": {"OPENCODE_CONFIG_DIR": config, "OPENCODE_MODELS_PATH": catalogue},
              **({"standalone": True} if private else {}),
              "settings_files": [f"{config}/{name}" for name in SETTINGS_FILES],
              # What OpenCode reads at the top of its settings folder (measured, ROU-213): an image run masks the rest.
              "read_at_the_top": {config: list(READ_AT_THE_TOP)},
              # Not taken into a container: the OpenCode inside reads it in place of its build's own list.
              "not_in_an_image": [catalogue]}
    if login is None:
        return answer
    # Where a PRIVATE home's OpenCode keeps its data: the default place, because Routemark pins the
    # four XDG directories to their defaults inside the private home (harnesses/__init__.py).
    private_data = f".local/share/{data.rsplit('/', 1)[-1]}"
    return {**answer, "login": [login], "links": {f"{private_data}/{login[len(data) + 1:]}": login}}


# --- the keys the settings name (the founder's K1 of 2026-11-10: "A, mask it") -------------------------------------
#
# OpenCode's settings may give a provider's key as `"apiKey": "{file:PATH}"`, and a Controller has written one to get
# round a missing proxy way (a real run of 2026-11-08). The settings directory goes into an image's container
# whole, so that file would go in with it: this says which files the settings name, and the image fence masks each one
# a mount carries (`image.lay_out`). Read in OpenCode's config loader: a `{file:}` path starting `~/` is the user's
# home, a relative one is from the settings file's own folder. Measured inside a container on 2.1.3
# (docs/reviews/key-round-2026-11-09/MEASURE-K1.md): with the file masked OpenCode starts and sends no key; an exported
# variable is sent before the file's key. Only a provider's `options.apiKey` is a key: a `{file:}` anywhere else (an
# agent's prompt, an instruction file) is left alone. This adapter opens no file (DISC-5): it says which settings files
# there are and how one reads, and Routemark reads them, narrowly (`image.keys_the_settings_name`). A key typed as
# plain text is noted by its provider's name, never kept, and no key file is opened by anyone. An MCP server whose
# `headers` or `environment` hold a value as plain text is noted the same way, by the server's name. Since ROU-213 (the
# founder's "C: keep them out" of 2026-11-13) neither goes into an image run: the settings go in as a copy without
# them (`settings_without_typed_values`), and each is said.
SETTINGS_FILES = ("config.json", "opencode.json", "opencode.jsonc")  # the global ones OpenCode merges, in its order
# The files OpenCode reads at the top of its settings folder: its settings files and `AGENTS.md`. Measured during
# `opencode run --standalone` on 2.1.3 and 2.2.5, with a plugin loaded and without (ROU-213,
# docs/reviews/rou-213-2026-11-13/MEASURE.md): it names these and no other FILE there. On an image project every other
# file at the top reads as empty inside (the founder's "B: mask the rest" of 2026-11-14); its folders go in as they are.
READ_AT_THE_TOP = (*SETTINGS_FILES, "AGENTS.md")
_A_FILE_REFERENCE = re.compile(r"\{file:([^}]+)\}")
_AN_ENV_REFERENCE = re.compile(r"\{env:[^}]+\}")
_A_PROVIDER_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")


def _written_as_text(value) -> bool:
    """Whether a setting's value holds text of its own: what is left once its `{file:}` and `{env:}` references are
    taken out."""
    return isinstance(value, str) and bool(_AN_ENV_REFERENCE.sub("", _A_FILE_REFERENCE.sub("", value)).strip())


def _a_name_to_print(name: str) -> str:
    """A provider's or an MCP server's name as it may be printed: a plain name the remover leaves unchanged, else ""."""
    return name if _A_PROVIDER_ID.fullmatch(name) and credentials.redact(name) == name else ""


def keys_named(document: dict, folder: str, home: str) -> dict:
    """The keys one of OpenCode's settings files names, from its parsed `document` (a JSON object) in `folder`:
    {"key_files": the paths a provider's `apiKey` reads with `{file:}`, as OpenCode resolves them (`~/` the user's
    `home`, a relative path from `folder`); "typed_keys": the names of the providers whose `apiKey` holds text of its
    own; "mcp_values": the names of the MCP servers (the `mcp` object) whose `headers` or `environment` hold a value
    with text of its own (the founder's Q1 of 2026-11-12, "A, say them"); "" for a name Routemark does not print}.
    Paths and names only, never a value, a header's name or a variable's name."""
    files: list[str] = []
    typed: list[str] = []
    providers = document.get("provider")
    for provider, entry in (providers.items() if isinstance(providers, dict) else []):
        options = entry.get("options") if isinstance(entry, dict) else None
        key = options.get("apiKey") if isinstance(options, dict) else None
        if not isinstance(key, str):
            continue
        for named in _A_FILE_REFERENCE.findall(key):
            files.append(home.rstrip("/") + named[1:] if named.startswith("~/") else
                         named if named.startswith("/") else folder.rstrip("/") + "/" + named)
        if _written_as_text(key):
            typed.append(_a_name_to_print(provider))
    servers = document.get("mcp")
    written = [_a_name_to_print(server) for server, entry in (servers.items() if isinstance(servers, dict) else [])
               if isinstance(entry, dict) and any(
                   _written_as_text(value) for part in ("headers", "environment")
                   for value in (entry[part].values() if isinstance(entry.get(part), dict) else []))]
    return {"key_files": files, "typed_keys": typed, "mcp_values": written}


def settings_without_typed_values(document: dict) -> dict:
    """ONE parsed settings document (a JSON object) as it reads with each value written as text taken out (the
    founder's "C: keep them out" of 2026-11-13): a provider's `options.apiKey`, and each entry of an MCP server's
    `headers` and `environment`, whose value holds text of its own (`_written_as_text`, the rule `keys_named` uses, in
    the same places and no others) is removed, the entry and its value; everything else is as it was, a `{file:}` or
    `{env:}` reference included. A part that is not the shape expected is left as it is. A new document: the one
    handed in is not changed. It opens no file and keeps no value. Measured on 2.1.3 and 2.2.5 (MEASURE.md, ROU-213):
    OpenCode starts and runs on it, and a server it is sent is then sent nothing, never an empty value."""
    cleaned = copy.deepcopy(document)
    providers = cleaned.get("provider")
    for entry in (providers.values() if isinstance(providers, dict) else []):
        options = entry.get("options") if isinstance(entry, dict) else None
        if isinstance(options, dict) and _written_as_text(options.get("apiKey")):
            del options["apiKey"]
    servers = cleaned.get("mcp")
    for entry in (servers.values() if isinstance(servers, dict) else []):
        for part in ("headers", "environment"):
            values = entry.get(part) if isinstance(entry, dict) else None
            for name in [name for name, value in values.items() if _written_as_text(value)] if isinstance(
                    values, dict) else []:
                del values[name]
    return cleaned


# --- through Routemark's proxy for API keys (SETUP-2's exception; ROU-186, ROU-200) -----------------------

# The founder's 2 A of 2026-10-30: "the OpenCode proxy way for the Kimi coding plan, measured and never trusted";
# "Other providers one at a time, each with a real run." MEASURED against the real 2.1.3 on this Mac, 2026-10-31
# (docs/reviews/image-round-2026-10-31/MEASURE-P.md), the proxy in front of a stand-in answering 401, a throwaway
# key: open in a private home, and inside a container of the experiment's image, `run --standalone` with this
# variable set sent `POST <address>/chat/completions` with `Authorization: Bearer <KIMI_API_KEY>`, for `k3` and
# `kimi-for-coding` alike, and the stand-in received the key, never the pass. Without the variable the harness went
# straight for api.kimi.ai. OpenCode takes no address from a models file of its own: the address goes in the
# inline settings `OPENCODE_CONFIG_CONTENT` carries, in the spelling 2.1.3 merges over the user's own
# (`provider.<id>.options.baseURL`), and nothing else is set there. Each: the key's variable, the provider's own
# origin, the header and what stands before the key, the path of OpenCode's own default address (its catalogue's
# `api` for the provider), and the harness's version the way was measured on, recorded with it (DISC-4: a fact,
# never compared here).
# Ollama Cloud, the second provider (ROU-204): its catalogue entry, read 2026-11-02, names OLLAMA_API_KEY, the
# address https://ollama.com/v1 and the same OpenAI-compatible SDK as Kimi's. MEASURED the same way against the real
# 2.1.3 on this Mac, 2026-11-02 (docs/reviews/setup-round-2026-11-02/MEASURE-O.md), open in a private home: the
# variable set, `run --standalone` sent `POST <address>/chat/completions` with `Authorization: Bearer
# <OLLAMA_API_KEY>`, for `kimi-k3` and `glm-5.3` alike, and the stand-in received the key, never the pass; without
# it the harness went straight for ollama.com. Measured inside a container on a real account, 2026-11-09
# (docs/reviews/key-round-2026-11-09/WORDS-JOIN.md): the container held the pass, never the key.
_THROUGH_THE_PROXY = {
    "kimi-code-plan-global": ("KIMI_API_KEY", "https://api.kimi.ai", "Authorization", "Bearer ", "/coding/v1", "2.1.3"),
    "ollama-cloud": ("OLLAMA_API_KEY", "https://ollama.com", "Authorization", "Bearer ", "/v1", "2.1.3"),
}
_INLINE = "OPENCODE_CONFIG_CONTENT"


def through_the_proxy(provider: str) -> dict | None:
    """How OpenCode is pointed at Routemark's proxy for `provider`, by a variable; None for a provider not covered."""
    if provider not in _THROUGH_THE_PROXY:
        return None
    variable, upstream, header, prefix, path, measured_on = _THROUGH_THE_PROXY[provider]
    return {"variable": variable, "upstream": upstream, "header": header, "prefix": prefix, "path": path,
            "taken_first": [], "measured_on": measured_on,
            "environment": {_INLINE: lambda address: json.dumps({"provider": {provider: {"options": {
                "baseURL": address}}}})}}


# A name `opencode debug paths` gives a place: a short lower-case word (home, data, cache, ...).
_A_PLACES_NAME = re.compile(r"[a-z][a-z_-]{0,19}")
_NEEDED = {"data": "data", "config": "settings", "cache": "cache"}


def no_sandbox_answer(executable: str) -> tuple[str, str]:
    """When `inside_a_sandbox` has no answer: what OpenCode's own commands printed, in shape, and the
    one command the user can run to see it themselves (ROU-181).

    Said as which command ran, what it printed in shape and what Routemark needed; the names it
    printed are matched to the shape a place's name has and go through the remover, each on its own
    (SAFE-4). No path it printed is said.
    """
    from ..progress import _as_data  # the one door for a string said as data

    paths, logins = f"{NAME} debug paths", f"{NAME} auth list"
    needed = "Routemark needed its data directory and its settings directory"
    listing = ask([executable, "debug", "paths"])
    if listing is None:
        return f"Routemark ran `{paths}`, and it did not answer. {needed}", paths
    places = _places(listing)
    missing = [_NEEDED[name] for name in _NEEDED if not places.get(name)]
    if missing:
        named = [_as_data(name, 20) for name in places
                 if _A_PLACES_NAME.fullmatch(name) and credentials.redact(name) == name]
        what = f"it named {_listed(named)}" if named else "it named nothing Routemark could read"
        return f"Routemark ran `{paths}`, and {what}, but no {_listed(missing, 'or')} directory. {needed}", paths
    return (f"Routemark ran `{logins}`, and it named a login file outside the data directory that `{paths}` "
            "named. Routemark needed the login file inside its data directory, where a private home's "
            f"{NAME} looks for it", logins)


def _listed(words: list[str], joined: str = "and") -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} {joined} {words[-1]}"


def command(executable: str, task: str, provider: str, model: str,
            session: str | None = None, sandboxed: bool = False,
            effort: str | None = None) -> tuple[list[str], str]:
    """The argv that runs `task` without interaction, and the task itself, for standard input.

    The task is NOT on the command line. It was, until the second MacBook pilot
    (2026-09-20, finding N): the whole contract sat on `opencode.exe`'s command
    line, where every user of the machine could read it through `ps`, and where
    a `pkill -f` matching any phrase of it -- an acceptance line saying
    `uv run uvicorn streaks.main:app` is matched by `pkill -f "uvicorn streaks"` --
    ended the harness from outside its own process tree, exit -15 and nothing
    said. OpenCode takes the message on standard input instead (see the module's
    note above), so that is where it goes: a stream, with nothing to quote and
    nothing for another process to match on.

    No `--auto`: an unattended, unstopped run is an autonomy decision (SETUP-8,
    AUTO-3) this thin adapter does not make on its own; without it OpenCode
    auto-rejects a permission request rather than waiting on one, so this
    still never blocks on a missing terminal (charter principle 6: trust the
    delegate's own permission settings by default).

    With `session`, `opencode run --session <id>` appends the message to that
    session instead of starting one, so the delegate keeps everything it
    already learned (DELEG-8). Not `--continue`, which picks up whichever
    session was last on this machine rather than the one this run is a
    continuation of; and not `--fork`, which would branch the session and
    leave the work in a different one.

    `--thinking` puts the model's reasoning on the stream as `reasoning` events (run.ts: `run`
    emits them only when asked, and in JSON mode as `{"type": "reasoning", "part": {...}}`). The
    night of 2026-09-24 showed why: a step that produced 1,080 output tokens and said nothing held
    a complete tool call inside its thinking, which only OpenCode's own session store had. With it
    the kept log holds the thinking too, through the remover and the credential scan like
    everything else the harness says. `read` never takes it as the delegate's words.

    `sandboxed`: `--standalone`, a private server for this run alone, in place of the background
    service. Without it a sandboxed 2.0 run starts that service on the USER's fixed port with the
    user's own password, read from the granted settings directory, and the service outlives the run;
    with it the server listens on loopback on a port chosen at random, behind a password made for the
    run, and ends with it (2.0.31, docs/reviews/night-2026-10-18/MEASURE-PA-2.md, question 3). Open
    runs are as they were.

    `effort` (DELEG-4): the level, as the user typed it, put where 2.0 takes one: the `#variant`
    suffix of the model. `opencode run --help` on 2.0.31, read 2026-10-18: "--model, -m string
    Model to use in the format provider/model#variant" (1.x had a `--variant` flag; 2.0 has none).
    Nothing is mapped or checked here. 2.0.31 checks a variant against its own table for that model
    before any provider is called, and refuses one it does not have: exit 1, one `error` event
    (`provider.no-route`, "Variant unavailable for <provider>/<model>: <level>"), nothing on standard
    error (measured 2026-10-18, docs/reviews/pi-round-2026-10-18/REPORT-E.md). None is the argv
    exactly as it was before the argument existed. OpenCode's stream names no level it applied (no
    event of 2.0.31's `--format json` carries one, on the same runs), so `read` says none.
    """
    resuming = ["--session", session] if session else []
    private = ["--standalone"] if sandboxed else []
    named = f"{provider}/{model}" if effort is None else f"{provider}/{model}#{effort}"
    return [executable, "run", *private, *resuming, "--model", named, "--format", "json",
            "--thinking"], task


# FIX-2: the outline of a session `read_command` prints. One line per assistant message: how it
# finished, its output tokens, its error (name, status code, words) and the TYPES of its parts --
# never a part's text, a tool's input or output, or anything the user said. The whole export is
# large and raw (tool outputs Routemark's remover never saw), so what is printed reads the least
# that answers "how did it end". Checked against the export's own shape in
# packages/schema/src/v1/session.ts; `opencode export <id>` is in `opencode export --help`, 1.18.30.
_OUTLINE = ('.messages[] | select(.info.role == "assistant") | {finish: .info.finish, '
            'output: .info.tokens.output, error: (.info.error | if . then {name, status: '
            '.data.statusCode, message: .data.message} else null end), parts: [.parts[].type]}')


def read_command(session: str | None, home: str | None = None) -> str | None:
    """OpenCode's own command for its record of one session, narrowed to an outline (FIX-2).

    Routemark PRINTS this and never runs it: the harness's record is the user's, read by the
    user's own agent with the user's own tool. `home` is a sandboxed chain's private home, where
    that chain's OpenCode kept its sessions; the command then points OpenCode's DATA directory
    there, and that record goes with the box when the chain is merged or abandoned. None when
    there is no session.

    Only `XDG_DATA_HOME`, never `HOME` or `XDG_CONFIG_HOME`: the Controller runs this OUTSIDE the
    sandbox, and OpenCode loads and runs plugins from `$HOME/.opencode` and from its config
    directory on every command, `export` among them. The delegate may write anywhere in its
    private home, so pointing either there would run the delegate's code unboxed.

    F30: on OpenCode 1.18.32, `opencode export <session> | jq ...` was measured to stop at a
    64 KB boundary through the pipe (Node exiting before the pipe drained), while a redirect to a
    file got the whole record -- so a long session, the kind whose failures most need reading,
    could not be read by the old piped command, and `jq` failed with "Unfinished string at EOF".
    The printed command now exports to a temporary file FIRST, in the user's own temp (`mktemp`,
    never the sandboxed home a merge or abandon reclaims), and only then runs `jq` on that file.
    The env prefix sits immediately before `opencode`, not before the `mktemp` step: `mktemp`
    itself is never sandboxed.
    """
    if not isinstance(session, str) or not session.strip():
        return None
    where = f"XDG_DATA_HOME={shlex.quote(home + '/.local/share')} " if home else ""
    export = f"{where}opencode export {shlex.quote(session)}"
    # `mktemp "<dir>/NAME.XXXXXX"` is the one spelling BSD and GNU mktemp share (`-t NAME` is BSD's
    # alone). The file is a COMPLETE, unredacted session record, so it is removed once `jq` has read
    # it, whatever `jq` exited; `;` rather than `&&` so a failing `jq` still leaves nothing behind.
    # The status kept in `s` is the export's or jq's, given back after the removal in a subshell
    # (`(exit $s)`), so a failed export is not read as success and an interactive shell stays open.
    return (f'f=$(mktemp "${{TMPDIR:-/tmp}}/routemark-export.XXXXXX") && {export} > "$f" && '
            f"jq -c {shlex.quote(_OUTLINE)} \"$f\"; s=$?; rm -f \"$f\"; (exit $s)")


def read_command_may_write() -> str:
    """What `read_command`'s command may do besides reading, said in the line Routemark prints it in.

    `opencode export` is not read-only (the row of 2026-09-24): it starts an instance of OpenCode,
    which makes directories, writes logs, touches `.opencode` folders that are there and may start a
    plugin install. So the line does not call it read-only, and says this instead (the founder's
    words, 2026-10-09). Whether a harness's command only reads is its adapter's to say.
    """
    return "it may write in OpenCode's own folders"


def _added(total: dict, step: dict) -> dict:
    """`total` plus `step`, number by number, through nested counters such as the cache's.

    Whatever does not add (a word where a number was, a counter that changed shape between steps) is
    left as it was: a reader never raises over what a harness reports, and never guesses.
    """
    for name, value in step.items():
        so_far = total.get(name)
        if isinstance(value, dict) and isinstance(so_far, (dict, type(None))):
            total[name] = _added(dict(so_far or {}), value)
        elif _a_number(value) and (so_far is None or _a_number(so_far)):
            total[name] = (so_far or 0) + value
    return total


def _a_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


# OBS-4. OpenCode's own fixed words for a permission its `run` auto-rejected on the user's behalf:
# `PermissionRejectedError`'s message (packages/core/src/v1/permission.ts), which the tool call's
# own `tool_use` event carries in `state.error`. Seen on real runs (docs/real-runs-2026-09-21.md
# path 9, docs/real-runs-sandbox-2026-09-21.md section 5). A rule the user wrote that refuses a
# call outright ("The user has specified a rule which prevents you ...") is not this: nobody
# was asked.
_PERMISSION_REFUSED = "The user rejected permission to use this specific tool call"
_QUESTION_TOOL = "question"
_KEPT = 500  # characters of what was asked kept on the record: a line, never a whole file


def _at(timestamp) -> str | None:
    """An event's own `timestamp` (milliseconds since the epoch, OpenCode's `Date.now()`), as the record writes times."""
    if not _a_number(timestamp):
        return None
    try:
        return datetime.fromtimestamp(timestamp / 1000, timezone.utc).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return None


def _asked(event: dict, part: dict) -> list[dict]:
    """What the delegate asked in this one `tool_use` event, if it asked anything (OBS-4).

    Read off the harness's own structured event and never off what the model
    wrote. Two shapes: a call of OpenCode's own `question` tool, one entry per
    question it carried (from its source only: 1.18's `run` denies the tool, so
    the model is never offered it), and a call of any other tool whose
    permission request `run` auto-rejected (seen on real runs). Each entry is
    `{at, tool, question}`: `tool` is the harness's own name for the tool, never
    a value Routemark chose, and `question` is the delegate's words, quoted as
    data -- for a permission, the input of the call it wanted to make, as
    OpenCode recorded it -- or None when the event does not hold them. The
    words go through the remover BEFORE they are cut to `_KEPT` (`_cut`): a cut
    that halves a key keeps a head no rule knows (the F2 round's review).

    A permission's input is written with `json.dumps` as it comes, and that is
    the ONE quoting its words get: `progress.asked_said` says what is kept as
    it stands while it still reads back as exactly what `json.dumps` writes
    (`progress._written_as_json`), and in quotes of its own otherwise, so a
    change to how it is written here is a change to the line that is said.
    The value is published as it is by `progress --json` and `report --json`.
    """
    state = part.get("state")
    tool = part.get("tool")
    if not isinstance(state, dict) or not isinstance(tool, str) or not tool:
        return []
    at = _at(event.get("timestamp"))
    tool_input = state.get("input")
    if tool == _QUESTION_TOOL:
        questions = tool_input.get("questions") if isinstance(tool_input, dict) else None
        words = [one.get("question") for one in questions if isinstance(one, dict)] \
            if isinstance(questions, list) else []
        words = [_cut(text, _KEPT) for text in words if isinstance(text, str) and text.strip()]
        return [{"at": at, "tool": tool, "question": text} for text in words] or \
            [{"at": at, "tool": tool, "question": None}]
    error = state.get("error")
    if state.get("status") == "error" and isinstance(error, str) and error.startswith(_PERMISSION_REFUSED):
        try:
            said = json.dumps(tool_input, sort_keys=True) if tool_input is not None else None
        except (TypeError, ValueError):
            said = None
        return [{"at": at, "tool": tool, "question": _cut(said, _KEPT) if said else None}]
    return []


def carries_usage(raw: str) -> bool:
    """Whether this line of the harness's output carries usage (DELEG-11): a `step_finish` event.

    The adapter names the event, as `kept_of_a_stream` is the adapter's: nothing outside one knows
    a harness's event names. A search, not a parse: the line is parsed once, by `Reading.line`.
    """
    return '"step_finish"' in raw


def reading() -> "Reading":
    """`read`, one line at a time, for a reader that has the stream as it arrives (the hold, DELEG-11)."""
    return Reading()


def read(output: str) -> dict:
    """The harness's final words, its token usage and its session id, from a `--format json` stream.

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

    Each line is one JSON event. The last `"text"` part is the final message,
    unless a later `"error"` event has the true last word, in which case that
    is (a stopped run's message is still its message, MEAS-1/FIX-6 read the
    outcome and attribution separately). The session id is taken from any event
    that is NOT an `"error"`: an error event carries one too, but a harness that
    only opened a session did no work in it (the comment at the capture below).
    Nor is one kept when nothing but `"step_start"` events came before the
    harness's own error ended the stream, with no usage reported: 2.1.3's shape
    for a key its provider refused (`so_far`).
    A run is several steps, each ending in a `"step_finish"` with that step's
    own `tokens` and `cost`: usage is their sum, with how many `steps` there
    were, or `None` when the harness never reported one. (Seen on a real run,
    2026-09-19: the last step alone understated a six-step run's cost ten
    times over.) A line that is not a JSON object is not this harness's word
    for anything and is skipped, never guessed at.

    When the delegate ASKED something (OBS-4) -- a `tool_use` event of the two
    shapes `_asked` reads -- `asked` lists each time, in the order asked. It is
    a fact with a time, not a status, and it decides nothing: whether the run
    did work is still `diagnose.did_work` alone. A run that asked nothing has
    no `asked` key at all, so a record is unchanged in shape until it happens.

    `ended_in_error` is True when an `error` event is how the run ended: no
    step began after it (Codex's review of the who-concludes round, C4 and C6).
    OpenCode's own structured report, never words; `diagnose.failed` reads it,
    as it does Prime's. Absent otherwise, the same way.

    `arriving` on a line is `lines_of`'s: the last line of a text that has not
    ended, which may be half an event and is not counted unreadable. `so_far`
    hands back copies: what a caller keeps of one answer is not changed by the
    next line.
    """

    def __init__(self):
        self._message: str | None = None
        self._usage: dict | None = None
        self._session: str | None = None
        self._asked: list[dict] = []
        self._harness_error: dict | None = None
        self._ended_in_error = False
        self._last_step: dict | None = None
        self._this_step = _a_step()
        self._unreadable = 0
        self._beyond_a_start = False  # an event of any type but `step_start` and `error` was read

    def line(self, raw: str, arriving: bool = False) -> None:
        line = raw.strip()
        if not line.startswith("{"):
            return  # a line for a person, or the other stream's: not one of this harness's events
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            self._unreadable += 0 if arriving else 1
            return
        if not isinstance(event, dict):
            self._unreadable += 0 if arriving else 1
            return
        kind = event.get("type")
        session_id = event.get("sessionID")
        # Never off an `"error"` event. The real OpenCode answers a model name
        # the provider does not have with ONE error event, carrying a session
        # id, and exits 1 in under a second: nothing ran and nothing was
        # written. Taking the id off it made the run look as though it had
        # done work (`diagnose.did_work`), and a run that did literally
        # nothing was then told its copy might hold a result and to judge it
        # first. An error event's session id says the harness opened a
        # session, not that the delegate did anything in it. A run that DID
        # work and then failed has already had its session set by the
        # work-bearing events, because this walks the stream in order, so the
        # case that matters loses nothing.
        if isinstance(session_id, str) and session_id and kind != "error":
            self._session = session_id
        part = event.get("part")
        if kind not in ("step_start", "error"):
            self._beyond_a_start = True
        if kind == "step_start":
            self._this_step = _a_step()
            self._ended_in_error = False  # a step begun after an error is OpenCode carrying on from it
        elif kind == "text" and isinstance(part, dict):
            text = part.get("text")
            if isinstance(text, str) and text.strip():
                self._message = text.strip()
                self._this_step["said"] = True
        elif kind == "reasoning":
            # `--thinking` (see `command`). The model's reasoning is kept in the log like every
            # other word, and it is never its last words: a plan it did not carry out is not a
            # thing it said. It carries no tokens of its own, so usage is as it was.
            self._this_step["thought"] = True
        elif kind == "step_finish" and isinstance(part, dict):
            self._last_step = {**self._this_step, "reason": _cut(part.get("reason"), 40),
                               "output": _output_tokens(part.get("tokens")), **_sent(part.get("tokens"))}
            self._this_step = _a_step()
            if isinstance(part.get("tokens"), dict):
                # A run is several steps and each reports its own tokens and cost: the run's usage is their sum.
                step = dict(part["tokens"])
                if part.get("cost") is not None:
                    step["cost"] = part["cost"]
                self._usage = _added(self._usage or {}, step)
                self._usage["steps"] = self._usage.get("steps", 0) + 1
        elif kind == "tool_use" and isinstance(part, dict):
            self._this_step["called_a_tool"] = True
            self._asked.extend(_asked(event, part))
        elif kind == "error":
            error = event.get("error")
            if isinstance(error, dict):
                data = error.get("data")
                # 1.x's words are in `data.message`, 2.x's in `message` beside its `type` (the real 2.1.3's
                # refused key, 2026-10-31): read where each keeps them, as `_the_error` reads them.
                text = data.get("message") if isinstance(data, dict) else error.get("message")
                named = error.get("name") or error.get("type")
                self._message = str(text) if text else str(named) if named else self._message
                self._harness_error = _the_error(error)
                self._ended_in_error = True

    def so_far(self) -> dict:
        # OpenCode 2.1.3 with a key its provider refused opens a step, carrying the session id, and ends in its own
        # error with nothing between (MEASURE-P of the image round, 2026-10-31): a step that started and never
        # finished, with no usage reported and the stream ended in the harness's own error, is not a session that
        # did work. Read by the events' types alone, never their words.
        only_started = self._ended_in_error and self._usage is None and not self._beyond_a_start
        found = {"message": self._message, "usage": copy.deepcopy(self._usage),
                 "session": None if only_started else self._session}
        if self._asked:
            found["asked"] = copy.deepcopy(self._asked)
        if self._harness_error is not None:
            found["harness_error"] = dict(self._harness_error)
        if self._ended_in_error:
            found["ended_in_error"] = True
        if self._last_step is not None:
            found["last_step"] = {name: self._last_step[name] for name in (*_STEP, *_SENT) if name in self._last_step}
        if self._unreadable:
            found["unreadable"] = self._unreadable
        return found


# FIX-2: how a step ended, in the order it is said. `reason` and `output` are the step's own
# `step-finish` part; `said`, `called_a_tool` and `thought` are whether a `text`, a `tool_use` or a
# `reasoning` event came between that step's start and its finish. Facts, never a verdict.
# After them, where the step reported both as numbers, what it was sent (`_SENT`, MEAS-9).
_STEP = ("reason", "output", "said", "called_a_tool", "thought")


def _a_step() -> dict:
    return {"said": False, "called_a_tool": False, "thought": False}


def _output_tokens(tokens) -> int | float | None:
    value = tokens.get("output") if isinstance(tokens, dict) else None
    return value if _a_number(value) else None


# MEAS-9: what that one step was SENT, beside how it ended, off the same `step-finish` part: its
# `tokens.input`, what it was sent fresh, and its `tokens.cache.read`, what it re-read. Read off the
# 23 kept logs of one real night (2026-10-10): the last step of its last attempt carried 1,554 and
# 702,680. The two together are the size the session stands at, which every further step in it is
# sent again; they are the last step's own and never a sum over steps.
_SENT = ("input", "cache_read")


def _sent(tokens) -> dict:
    """`{"input", "cache_read"}` for one step, or nothing at all (MEAS-9).

    A value that is not a number is left out, never guessed, and then so is the other: half a
    size is not a size, and a reader given one of the two would have to guess the rest.
    """
    cache = tokens.get("cache") if isinstance(tokens, dict) else None
    fresh = tokens.get("input") if isinstance(tokens, dict) else None
    reread = cache.get("read") if isinstance(cache, dict) else None
    return {"input": fresh, "cache_read": reread} if _a_number(fresh) and _a_number(reread) else {}


def _cut(value, cap: int) -> str | None:
    """A short string off an event, removed (SAFE-4) and kept short, or None for anything else.

    Removed in the form the stream carried it (`credentials.redact_said`), as every word the
    record keeps is, and before the cut: a cut that halves a key keeps a head no rule knows.
    """
    if not isinstance(value, str):
        return None
    value = credentials.redact_said(value)
    return value if len(value) <= cap else f"{value[:cap]} ... ({len(value) - cap} more characters not kept)"


def _the_error(error: dict) -> dict:
    """OpenCode's own error, off its `error` event and nothing else: its name, its status code, its words.

    The event is the harness's structured report of a failure (`session.error` in run.ts, the
    shapes in packages/schema/src/v1/session.ts: `APIError` carries `data.statusCode`, most others
    do not). Nothing here is read off a tool's output or the model's prose, where anything at all
    can be written, and nothing is concluded from it: the Controller names the cause (FIX-2).

    2.0 words the same event its own way: `type`, `message` and, where a provider answered, `status`,
    with no `name` and no `data` (2.0.31, measured 2026-10-18: `{"type": "provider.no-route",
    "message": "Variant unavailable for ..."}` for a level it does not have, and `provider.invalid-request`
    with `status` 404 for a model a provider withdrew; docs/reviews/pi-round-2026-10-18/REPORT-E.md).
    Read 1.x's keys first and 2.0's where 1.x's are absent: before this, every 2.0 error reached the
    record with no name and no words.
    """
    data = error.get("data") if isinstance(error.get("data"), dict) else {}
    status = data.get("statusCode") if "statusCode" in data else error.get("status")
    return {"name": _cut(error.get("name") if "name" in error else error.get("type"), 80),
            "status": status if _a_number(status) else None,
            "message": _cut(data.get("message") if "message" in data else error.get("message"), _KEPT)}


def forget_command(session: str) -> str:
    """OpenCode's own command for deleting one of its sessions (Q-12), for the user to run.

    Confirmed on this machine with `opencode session --help`: `session delete
    <id>` is the subcommand, and it takes the session id plainly, the same id
    `read()` reports. Routemark never runs this itself.
    """
    return f"opencode session delete {session}"


# --- the MCP servers a run connected, from the harness's own log (ROU-200, the image round's item 7) ----------
#
# The founder's 7 A of 2026-10-30: Routemark "states which of the user's servers the harness connected, by server
# name from the harness's own log". Measured on OpenCode 2.1.3 inside the image (RESULTS fact 10): the private
# home's `.local/share/opencode/log/` holds `opencode.log`, logfmt lines, and a server's connection is ONE line of
# a known message: `message="mcp connected" server=NAME tools=N`, or `message="mcp connect failed" server=NAME
# status.status=WORD`. Read by that message and the server's NAME (and the status word) only, never anything else
# of the line: what a tool returned is never read. This adapter opens no file (DISC-5): it says where the log is
# and how one line reads, and Routemark reads the file, narrowly (`image.mcp_servers`).

_MCP_LINE = re.compile(r'(?:^|\s)message="mcp (connected|connect failed)"\s(?:.*?\s)?server=([A-Za-z0-9._-]{1,64})'
                       r'(?=\s|$)(?:.*?\sstatus\.status=([a-z_]{1,20})(?=\s|$))?')


def _an_mcp_line(line: str) -> tuple[str, str, str | None] | None:
    """(`connected` or `not_connected`, the server's name, the status word or None) for one MCP line, else None."""
    found = _MCP_LINE.search(line)
    if found is None:
        return None
    return ("connected" if found.group(1) == "connected" else "not_connected", found.group(2), found.group(3))


def mcp_log() -> dict:
    """Where a run's own log is, relative to its private home, and how one of its lines reads (ROU-200)."""
    return {"directory": ".local/share/opencode/log", "line": _an_mcp_line}
