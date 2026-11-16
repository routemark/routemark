"""FIX-4: a small "reply OK" call, for when the user or the Controller asks for it.

**Nothing requires it.** Nothing else in Routemark calls it, no run, project or
merge waits on it, and FIX-1 stands: there is no check that must pass before a
run on an open project. It is a command a person runs.

What it is for. A provider and model name is something somebody typed, or read
off a list, and Routemark's own code concludes nothing from a harness's list of
models -- so the only honest way to find out whether a name works is to use it.
The second MacBook pilot (2026-09-20) showed the cost of finding out late: a
delegation that ran for four minutes before anything said the name was wrong.
This is the cheap way to ask first.

**It keeps no record.** A trial is not work: it builds nothing and merges
nothing, so it writes nothing to the state home and never joins the machine's
memory of what did REAL work here (DISC-2). It prints what it found and ends.
It does READ that memory, on the failure path only, because that is what makes
a failure here read exactly as a failed delegation does.

**It is cheap by construction.** One short prompt (`ASK`), one word back.
There is nothing in it that could grow into a task, and the command's own help
says plainly that running it calls the provider.

**It happens in a directory thrown away afterwards** -- never a project, never
the state home. The harness is told it is there in both the senses a harness
may look at (see `_started_in`).

**It says what it saw and names no cause** (FIX-2, reworded by the founder on
2026-09-24). An exit code of 0 is not an answer: one real harness exits 0 on a
provider failure, and this command once printed "answered in 16.6s: 404 model
... not found". So what the harness answered is said as the facts it is: its
exit code, whether it did work (`diagnose.did_work`, the one answer to that,
read off what its adapter found in its machine-readable output), and its own
last words, redacted and quoted as data. The command exits 0 only when the
facts say the model answered: an exit code of 0, work done, AND a last call
that did not end in the harness's own reported error. What the words
mean is the Controller's to read; the routemark-fix skill lists the usual causes.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import tempfile
import time
from pathlib import Path

from . import credentials, diagnose, discover, harnesses
from .errors import Problem

# The most of a harness's own words a trial hands back. They are printed, so
# they are kept to what a person reads in one look; the kept log of a real
# delegation is where a whole transcript lives.
SAID = 2000

# The whole of what a trial asks for. One sentence, one word back: what it
# costs is the floor of what any call to this provider costs, and there is
# nothing here that a model could read as an invitation to do work.
ASK = "Reply with the single word OK and nothing else. Do not read, write or run anything."


def _adapter(name: str):
    """The adapter for a harness this machine has a skill for.

    The name comes back through the remover before it is said: it is text
    somebody typed, a key lands where a name belongs often enough, and this
    line is printed to a terminal and a shell history (SAFE-4). A real harness
    name is unchanged by it.
    """
    known = {adapter.NAME: adapter for adapter in harnesses.adapters()}
    if name not in known:
        raise Problem(
            f"Routemark has no skill for a harness called {credentials.redact(str(name))!r}.",
            f"Use one of: {', '.join(sorted(known))}. Another harness is added by adding its skill.")
    return known[name]


def _started_in(where: Path) -> dict[str, str]:
    """The harness's environment: the user's own, except that it says the harness is in the throwaway.

    The same rule as a delegation's launch, and for the same reason (DELEG-2):
    `cwd=` moves the process but leaves the inherited `PWD` naming where the
    user was, and the first real delegation showed a harness believing `PWD`
    and editing the user's real repository. A trial asks for one word and
    should touch nothing at all, which is exactly why the one place it could
    touch must be the directory that is about to be thrown away.

    Every inherited `GIT_*` goes with `OLDPWD`, by the same rule as
    `copy._environment` and a delegation's launch: git reads `GIT_DIR`,
    `GIT_WORK_TREE` and `GIT_INDEX_FILE` before the directory it is standing
    in, so they reach past `cwd=` exactly as `PWD` does.
    """
    environment = {name: value for name, value in os.environ.items()
                   if name != "OLDPWD" and not name.startswith("GIT_")}
    environment["PWD"] = str(where)
    return environment


def _ask(argv: list[str], feeding: str | None, where: Path,
         environment: dict[str, str] | None = None) -> tuple[int | None, str]:
    """Run the harness once and hand back how it ended and everything it said.

    `feeding` is what the adapter says goes on the harness's standard input --
    the question itself, where the harness takes it there rather than on its
    command line (see routemark.harnesses). It is written and the handle
    closed, in one call that reads both streams at the same time, so a question
    larger than a pipe's buffer cannot deadlock against a harness that has not
    started reading. A harness that takes nothing that way says so with None
    and is given /dev/null, as before.

    Not the delegation's launch. There is no run to keep, nothing to stream and
    no log to write, so this is the plain waiting call it looks like. Both
    streams come back together, in the order a reader meets them, because a
    harness may say why it failed on either one.

    There is no time limit, for the same reason a delegation has none: a limit
    would be a point past which Routemark threw away what the harness had said.
    This runs in the foreground of a command a person typed, and their own stop
    ends it.

    An exit code of None is a harness that could not be started at all, and the
    words are the operating system's reason.

    `environment` is the launch environment when the trial goes through Routemark's proxy
    (`_the_way_laid`); otherwise it is `_started_in`'s, as it always was.
    """
    environment = environment if environment is not None else _started_in(where)
    try:
        done = (subprocess.run(argv, cwd=where, env=environment, input=feeding,
                               capture_output=True, text=True)
                if feeding is not None else
                subprocess.run(argv, cwd=where, env=environment, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True))
    except OSError as error:
        return None, str(error)
    return done.returncode, done.stdout + "\n" + done.stderr


def _last_words(adapter, output: str) -> str | None:
    """The harness's own last words: what its adapter read as its final message, else its last lines.

    A harness that fails before it speaks its machine-readable language (a
    login it has not got, a binary that will not start) says why in plain
    lines, and those are its words too. Redacted, and cut to `SAID`: they are
    printed, and anything a model or a tool wrote can be in them (SAFE-4).
    """
    words = adapter.read(output).get("message")
    if not (isinstance(words, str) and words.strip()):
        lines = [line for line in output.splitlines() if line.strip()]
        words = "\n".join(lines[-5:]) if lines else None
    return credentials.redact(words)[:SAID] if words else None


# --- through Routemark's proxy, on a project that is not open (the founder's 2 A of 2026-10-30) ---------------
#
# His words: "`routemark try` on a sandboxed or image project runs through the proxy and says whether the request
# came through it". The same proxy and the same way as the project's delegation (`delegate._the_key_kept_outside`):
# the pass under the key's variable, the provider's address given the way the harness's adapter says, in a private
# home laid out as a sandboxed delegate's is (the adapter's own answer, its links and its variables), so that what
# the harness reads is what it reads in the delegation and not the user's own logins. The trial is not run inside
# the fence: it asks for one word, as on an open project. On an open project nothing changes.

# Why a trial on a project that is not open did not use the proxy, each a clause of `proxy_said`'s sentence.
_NOT_USED = {
    "cannot": "{harness} cannot run on a sandboxed project yet",
    "not covered": "it does not carry {provider}'s key for {harness}",
    "unset": "{variable} is not exported",
    "taken first": "your {name} is set, and {harness} takes it before {variable}",
    "would replace": "your {name} is set, and the proxy would have to replace it",
    "did not start": "it could not start ({error})",
}


@contextlib.contextmanager
def _the_way_laid(adapter, provider: str, found: dict, where: Path, account: dict):
    """(the launch environment, more arguments for `command`) for a trial through the proxy, for as long as the
    block runs, or (None, {}) where the trial goes as today; the proxy is stopped when the block ends.

    `account` is given `proxy`, the count (`delegate._the_proxy_kept`), once the block ends, or `proxy_not_used`,
    why, with what its sentence names (`_NOT_USED`). Nothing here reads a key: `proxy` does.
    """
    from . import delegate, proxy, sandbox

    asks = getattr(adapter, "inside_a_sandbox", None)
    reach = asks(found["executable"]) if asks else None
    way = delegate._the_way_through_the_proxy(adapter, provider) if reach is not None else None
    why = "cannot" if reach is None else "not covered" if way is None else None
    named: dict = {}
    if why is None:
        held = delegate._what_keeps_the_key_inside(way)
        if held == "unset":
            why = "unset"
        elif held is not None:
            why, named = ("would replace" if held in way.get("environment", {}) else "taken first"), {"name": held}
    made = None
    if why is None:
        try:
            made = proxy.start(way["variable"], way["upstream"], way["header"], way["prefix"])
            if made is not None:
                home, tmp = where / "home", where / "tmp"
                home.mkdir()
                tmp.mkdir()
                for inside, real in reach.get("links", {}).items():
                    sandbox._ours(home, Path(inside).parent, link=(Path(inside).name, str(real)))
                address = made.address + way["path"]
                if "file" in way:
                    sandbox.a_file_of_ours(home, way["file"], way["text"](address))
                made.point({name: give(address) for name, give in way.get("environment", {}).items()})
        except (OSError, ValueError) as error:
            if made is not None:
                made.stop()
            made, why, named = None, "did not start", {"error": credentials.redact(str(error))}
    if made is None:
        account["proxy_not_used"] = {"why": why, **named, **({"variable": way["variable"]} if way else {})}
        yield None, {}
        return
    try:
        # The private home a sandboxed delegate is given, by the one rule (`sandbox.Sandbox.environment`), and the
        # pass and the address laid over it last, as `delegate._launch` lays them.
        private = sandbox.Sandbox(profile=where, write_root=where, home=where / "home", tmp=where / "tmp",
                                  adds=dict(reach.get("environment", {})))  # no profile: nothing is fenced here
        yield made.laid_over(private.environment(_started_in(where))), (
            {"sandboxed": True} if reach.get("standalone") else {})
    finally:
        made.stop()
        account["proxy"] = delegate._the_proxy_kept(made, way)


def proxy_said(account: dict) -> str | None:
    """Whether a trial's request came through Routemark's proxy, in one sentence; None where it was not asked (an
    open project). The founder's 2 A of 2026-10-30: "says whether the request came through it"."""
    kept, not_used = account.get("proxy"), account.get("proxy_not_used")
    if isinstance(kept, dict):
        carried, refused, host = kept["carried"], kept["refused"], kept["host"]
        if carried:
            return f"The request came through Routemark's proxy: {carried} request(s) reached it and went to {host}."
        return "The request did not come through Routemark's proxy: " + (
            f"{refused} request(s) reached it and were not sent on to {host}." if refused else "no request reached it.")
    if isinstance(not_used, dict):
        reason = _NOT_USED[not_used["why"]].format(harness=account["harness"], provider=account["provider"],
                                                   **{key: value for key, value in not_used.items() if key != "why"})
        return f"The request did not come through Routemark's proxy, which this trial did not use: {reason}."
    return None


def combination_said(account: dict) -> str:
    """The provider and model a trial asked for, and its level where one was given (DELEG-4, FIX-4), as
    every line about the trial names them: already through the remover, as `call` hands them back."""
    level = f", effort level {account['effort']}" if account.get("effort") is not None else ""
    return f"{account['provider']}/{account['model']}{level}"


def call(harness: str, provider: str, model: str, say=print, effort: str | None = None,
         project: Path | None = None) -> dict:
    """Ask `harness` for one word through `provider`/`model`, and say what came back.

    Returns what happened, for `--json` and for the command line to print: the
    harness, provider and model as they will be SAID (through the remover,
    SAFE-4), and whether the harness was `found`. When it was: where it ran,
    how long it took, its `exit_code` (None when it could not be started),
    whether it `did_work`, whether its last call `ended_in_error` by its own
    report, and its own last `words`. When it was not, when this
    machine last used it for real work (`last_used`, DISC-2), a fact and never
    a cause. Nothing here is kept: the caller prints it and it is gone.

    `effort` (FIX-4, the Pi round): a level, tried for this one short call the way a delegation passes
    it (`delegate.the_level_asked`), and handed back as `effort` through the remover. Left out,
    nothing is passed and the account has no `effort`.

    `project` (the founder's 2 A of 2026-10-30): a project whose file says it is not open has its trial
    go through Routemark's proxy (`_the_way_laid`), and the account then has `proxy`, its count, or
    `proxy_not_used`, why not (`proxy_said` words either). An open project's trial, or one with no
    project named, is exactly as it was.
    """
    from . import project as projects
    from .delegate import the_level_asked  # delegate is the heavier module: asked for only here

    contained = project is not None and projects.load(Path(project)).containment != "open"
    adapter = _adapter(harness)
    # SAFE-4, as a delegation does it: the raw text is what is looked up and
    # run with, because that is what was asked for, and the removed one is what
    # is handed back to be printed. A real name is unchanged by the remover.
    said_harness, said_provider, said_model = (
        credentials.redact(harness), credentials.redact(provider), credentials.redact(model))
    account = {"harness": said_harness, "provider": said_provider, "model": said_model}
    if effort is not None:
        account["effort"] = credentials.redact(effort)
    level = the_level_asked(adapter, effort, said_harness)

    found = adapter.look()
    account["found"] = found is not None
    if found is None:
        account["last_used"] = discover.last_used(said_harness)
        return account

    with tempfile.TemporaryDirectory(prefix="routemark-try-") as throwaway:
        where = Path(throwaway)
        account["where"] = str(where)
        say(f"Asking {said_harness} ({combination_said(account)}) for one word, in a throwaway "
            f"directory at {where}. This calls the provider.")
        began = time.monotonic()
        with (_the_way_laid(adapter, provider, found, where, account) if contained
              else contextlib.nullcontext((None, {}))) as (environment, private):
            # The one place this module builds a harness's command line.
            argv, feeding = adapter.command(found["executable"], ASK, provider, model, **level, **private)
            exit_code, output = _ask(argv, feeding, where, environment)
        account["seconds"] = round(time.monotonic() - began, 1)
    # The directory is gone from here on. `where` is kept as the fact it is:
    # where this ran, so a person can see it was neither their project nor the
    # state home.

    account["exit_code"] = exit_code
    output = credentials.redact(output)  # from here on nothing said carries a credential's value
    read = adapter.read(output)
    account["did_work"] = diagnose.did_work(read)
    # The harness's own field, as `diagnose.failed` reads it: its last call ended in its own error.
    account["ended_in_error"] = diagnose.ended_in_error(read)
    account["words"] = _last_words(adapter, output)
    return account


def answered(account: dict) -> bool:
    """Whether the model answered, by the three facts that can say so: exit code 0, work done, and
    a last call that did not end in the harness's own error.

    None alone is enough. A harness can exit 0 having done nothing (the one
    real harness on a provider failure), one can do work and then fail, and
    that same harness exits 0 when its last call was refused after work
    (`diagnose.ended_in_error`, Codex's review of the who-concludes round).
    """
    return (account.get("exit_code") == 0 and account.get("did_work") is True
            and account.get("ended_in_error") is not True)
