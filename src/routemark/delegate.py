"""Delegate: hand one task to a harness in a private copy, and record what was used (DELEG-1..4).

A second attempt (DELEG-7) is the same thing again with the review's findings
in front of the task. Where the harness can continue the session the first
attempt started, it does, in the copy that attempt worked in, so the delegate
keeps what it has already read; every step of the continued session sends all
of that again, and the size it stands at is said at each attempt's end
(DELEG-8, MEAS-9). Where it cannot, the new attempt gets a fresh copy that
starts with the files of the last attempt's judged result, as that attempt
left them, on the commit that attempt
started from (the founder, 2026-10-07). Nothing is committed into it, so the
next judgement reads the whole result against that same commit. Where there is
no judged result to read, the fresh copy is of the project's current HEAD and
the delegate is told only which paths the last attempt changed. Either way the
user is told which happened and why, because a fresh attempt costs more
(charter principle 3).

The copy is shared by the whole chain and never moves. A harness session
belongs to the directory it was created in: a real delegation on 2026-09-19
found a harness refusing to continue its own session in the same copy under a
different name, and continuing normally again once the original name was back
(the harness's own report, under "Known traps"). Every harness we know of keys
its sessions by working directory, so this is treated as true of all of them.
The chain's copy therefore lives, for the whole chain, at the working area plus
the FIRST run's id, and every run of the chain records that id as `copy_of`.
The path is always derived from `copy_of`; a path written in a record is never
acted on.

The earlier run says who carried it on, so it cannot be judged or merged on its
own afterwards. Whether the last attempt may be carried on is read again with
that run's lock held, because waiting for a lock is time in which it can have
been merged, abandoned or carried on by somebody else. Under the lock the
earlier run is told first and the successor claims the copy second, so that no
two runs ever both claim it: a crash between the two leaves a copy nobody
claims, which nothing removes, and abandoning the successor gives it back whole.

Attempts on one project run side by side, each in its own private copy
(DELEG-3). Nothing about a project is locked: a result merged after its branch
has moved is brought up to date, never refused for having had company. A
result that passed its review, whose branch moved while it was worked on, is
carried on for that reason (DELEG-8): the commit the branch moved to is brought
into the copy, and the delegate is told what landed and how to bring its work
up to date on top of it.

A run is on record from the moment it has an id, before there is a copy for it
to own. `clean-up` takes back a working area no run record owns, so a copy made
before its record exists is a copy a delegate is about to be handed and
`clean-up` is about to delete (MERGE-3, DELEG-2). A record with `started`
and no `ended` is a run that has not ended; there is no status field for it.

The hidden half of acceptance carries down a chain and is only ever added to
(JUDGE-2). An earlier run whose record says it had some and cannot produce it
now stops the continuation: carrying on would judge this attempt against less
than the last one.

An attempt ends one of four ways. The harness finishes, with the exit code it
gave. A person stops it (`routemark stop`, or a Ctrl-C or `kill` at the
`routemark delegate` in front of them): `interrupted`, a fact with a time. A
signal with no terminal behind it reaches the command: the same fact, with
`terminal: false`. Or the run passes the budget the Controller gave it
(`--budget`, in the delegate's own tokens; without it nothing holds) and is
HELD, never killed (DELEG-11): at the first harness event whose cumulative
usage, as the adapter reads it, passes the budget, the harness is stopped the
way a person's stop reaches it (`_Hold`, through the one helper a person's stop
uses), the copy and the session are kept, the facts are read once as for any
ended attempt, and `held` -- when, the budget, the usage then, the step -- is a
fact with a time on the record, never a status. The command returns with exit 3
and the three commands: `judge`, "approve more" (`--after RUN --budget M`, the
same session in the same copy, the budget read against that attempt's own log
from zero), and "stop with a reason" (`attribute`, then `abandon`). The
overshoot is at most one harness step. Nothing of the hold deletes anything.
"""

from __future__ import annotations

import codecs
import contextlib
import dataclasses
import errno
import inspect
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from . import (asks, copy, credentials, diagnose, discover, harnesses, image, launcher, measure, progress, project,
               proxy, sandbox, state)
from .errors import Held, Problem, filled_in, the_same_command

# Which of the harness's two streams a line came from. A fact kept beside each
# line, so the one reader that needs a stream by itself can have it, and so
# that what is scanned is everything the harness said in the order it said it.
STDOUT, STDERR = "stdout", "stderr"

# DELEG-11: what `_launch`'s `stopped` list carries for a hold, where a person's stop carries the
# signal's name. One list, so a hold and a person's stop in the same instant are one fact: whichever
# came first.
HELD = "held"

WORK = "work"  # private copies and locks: a working area, reclaimed, not a record

HIDDEN = "hidden.toml"  # JUDGE-2: the half of acceptance the delegate is not given

# DELEG-10: what Routemark said while the launcher's child carried a run out, one line each, in the
# run's own directory, for the command that asked to pass on as it arrives. Lines already fit to say.
SAID = "said.log"

# FIX-6: the four things a failed attempt is attributed to, and no fifth. Taken
# from the record's own declaration rather than written out again here.
ATTRIBUTIONS = state.RECORD_KINDS["runs"]["attribution"]
CATEGORIES = state.RECORD_KINDS["runs"]["category"]  # TEAM-1 format 5: the Controller's word at `attribute`

# A review that found nothing has nothing to send back to a delegate.
SENDS_SOMETHING_BACK = ("fail", "pass-with-findings")

OPEN_PROJECT_HIDDEN_NOTE = (
    "The hidden acceptance is kept with the run, never in the copy or the prompt: on an open project "
    "that is out of the way, not out of reach."
)


def _a_contract_by_another_name(text: str) -> bool:
    """True when plain text parses as TOML holding a string `task`: a contract saved under a name not ending `.toml`."""
    try:
        return isinstance(tomllib.loads(text).get("task"), str)
    except tomllib.TOMLDecodeError:
        return False


def read_contract(path: Path) -> dict:
    """The task the Controller wrote (DELEG-1), by the one rule `--hidden` follows (the founder, 2026-09-30).

    A file whose name ends `.toml` is the contract: `task` required, and `scope`, `acceptance` and
    `allowed` when the Controller wants them. Any other name is the task itself, in the Controller's
    own words, as UTF-8 text. Such a file that is really a contract is refused, the way `--hidden`
    refuses a checks file under the wrong name: read as prose, its `scope` and `allowed` would reach
    the delegate as the task's words rather than as what they are.
    """
    # A file that cannot be opened is often a mistyped path, and the same command meets the same stop.
    unopened = (f"Fix the file, then run {the_same_command()}, which works as printed once a file is at that "
                "path; if the path was mistyped, give `--task` the right one instead.")
    if Path(path).name.endswith(".toml"):  # `a_hidden_script`'s rule: `.toml` is TOML, any other name is not
        try:
            data = tomllib.loads(Path(path).read_text())
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise Problem(f"The task contract {path} could not be read: {error}.",
                          unopened if isinstance(error, OSError)
                          else f"Fix the file, then run {the_same_command()}.") from None
    else:
        why: tuple[str, str] | None = None
        try:
            # `utf-8-sig`: a byte-order mark an editor put first is not part of the task's words, and
            # a contract saved with one is still a contract (`tomllib` rejects the mark).
            text = Path(path).read_bytes().decode("utf-8-sig")
        except OSError as error:
            why = (f"The task {path} could not be read: {error}.", unopened)
        except UnicodeDecodeError:
            why = (f"The task {path} is not UTF-8 text, so Routemark cannot read what it asks for.",
                   "Rewrite the task in that file as plain UTF-8 text, in your own words, then run "
                   f"{the_same_command()}; to write it in a new file instead, give `--task` that file's path.")
        else:
            if _a_contract_by_another_name(text):
                why = (f"The task {path} is really a contract: it holds task = \"...\" in the shape a "
                       "contract is written in, and its name does not end in .toml.",
                       "Name it `.toml` and delegate again. A task in your own words goes in a file of "
                       "any other name.")
        if why is not None:
            raise Problem(*why)
        data = {"task": text}
    if not isinstance(data.get("task"), str) or not data["task"].strip():
        raise Problem(f"The task contract {path} does not say what to do.",
                      'Write the task in it, or, in a .toml contract, add a line such as task = "..." .')
    return {
        "task": data["task"].strip(),
        "scope": list(data.get("scope", [])),  # intended scope: a finding for the reviewer, never a refusal (DELEG-5)
        "acceptance": list(data.get("acceptance", [])),  # the visible part only (JUDGE-2)
        "allowed": str(data.get("allowed", "")),
    }


def a_hidden_script(path: Path) -> bool:
    """The one rule for which shape `--hidden` is: a file whose name ends in `.toml` is TOML, any other is a script."""
    return not Path(path).name.endswith(".toml")


def _commands_in(data: dict) -> list[str] | None:
    """The hidden commands a TOML file holds, or None when a `commands` list is not a list of commands.

    Two shapes, taken together in this order, each command once: a top-level `commands`, and the
    project file's own shape, `commands` under `[checks]` (both Sonnet Controllers of 2026-09-26
    wrote that one, and `--hidden` stopped them).
    """
    lists = [data.get("commands")]
    checks = data.get("checks")
    if isinstance(checks, dict):
        lists.append(checks.get("commands"))
    found: list[str] = []
    for commands in lists:
        if commands is None:
            continue
        if not isinstance(commands, list) or not all(isinstance(c, str) and c.strip() for c in commands):
            return None
        found += [command.strip() for command in commands]
    return list(dict.fromkeys(found))


def _the_hidden_toml(path: Path) -> dict:
    try:
        return tomllib.loads(Path(path).read_text())
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise Problem(f"The hidden acceptance {path} could not be read: {error}.",
                      'Fix the file (it holds one line: commands = ["..."]), then run '
                      f"{the_same_command()}.") from None


def read_hidden(path: Path) -> list[str]:
    """The hidden half of acceptance (JUDGE-2), from a TOML file: shell commands, run when the result is judged.

    It is read here so a file that says nothing runnable is loud now, before a
    delegate spends anything, rather than at judgement.
    """
    commands = _commands_in(_the_hidden_toml(path))
    if not commands:
        raise Problem(f"The hidden acceptance {path} does not say what to run.",
                      'Add a line such as commands = ["pytest -q tests/hidden"], or put it under [checks] '
                      "as the project file does. A script is given as itself, under any name not ending "
                      "in .toml.")
    return commands


HIDDEN_SCRIPTS = "hidden"  # <record dir>/hidden/<n>-<name>: the hidden scripts, kept with the run (JUDGE-2)
HIDDEN_SCRIPT_CAP = 1024 * 1024
_KEPT_SCRIPT = re.compile(r"[1-9][0-9]{0,3}-[A-Za-z0-9._-]{1,64}")


_SHELLS = ("sh", "bash", "zsh")
_A_PYTHON = re.compile(r"python[0-9.]*")
# A shell is given this as its command and the script on standard input. It reads the WHOLE script
# first and then runs it with nothing on standard input: under a plain `sh -s` a program the script
# starts that reads standard input (delegate-written code, a test runner) would read the rest of the
# script instead, and the hidden check would end early on whatever that program said.
_READ_WHOLE_THEN_RUN = 'hidden=$(/bin/cat) && exec </dev/null && eval "$hidden"'
# What reads no file before the script's first line that an earlier check could have written (the
# checks' private HOME is inside their write root, and their working directory is the delegate's
# tree): bash sources the file BASH_ENV names and an interactive sh the one ENV names, a relative
# name read from the working directory, so the interpreter is started without either.
_WITHOUT_A_STARTUP_FILE = ["/usr/bin/env", "-u", "BASH_ENV", "-u", "ENV"]


def how_a_script_is_fed(name: str, script: bytes) -> tuple[str, list[str]]:
    """The one rule (JUDGE-2): a hidden script is fed on standard input to the sh, bash, zsh or python its `#!` line names, else python3 for a `.py` and /bin/sh for the rest, started so that it reads no startup file a check could have written: zsh with `-f`, python with `-I`, and none of them with BASH_ENV or ENV.

    Never written anywhere a check could reach it, and nothing the checks can write is read
    before it: zsh sources `$HOME/.zshenv` even for `-c`, python loads `usercustomize` from the
    user site under `$HOME` and puts the working directory first on its path, and the checks'
    HOME and working directory are both theirs to write. A `#!` line is honoured with its
    options, after Routemark's, the interpreter named by an absolute path or through `env`; any
    other `#!` raises OSError, which `delegate` turns into a Problem before a delegate is
    started. Hands back the interpreter as it is said, and what is started.
    """
    if not script.startswith(b"#!"):
        interpreter, options = (["python3"] if name.endswith(".py") else ["/bin/sh"]), []
    else:
        try:
            words = script[2:].split(b"\n", 1)[0].decode("ascii").split()
        except UnicodeDecodeError:
            words = []
        through_env = len(words) > 1 and words[0].startswith("/") and Path(words[0]).name == "env"
        interpreter = words[:2] if through_env else words[:1]
        options = words[len(interpreter):]
        named = Path(interpreter[-1]).name if interpreter else "nothing"
        if (not words or not words[0].startswith("/") or not all(o.startswith("-") for o in options)
                or not (named in _SHELLS or _A_PYTHON.fullmatch(named))):
            raise OSError(f"its #! line names {credentials.redact(named)!r}, and a hidden script's #! line "
                          "may name only sh, bash, zsh or python (by absolute path, or through env, with "
                          "options). Without a #! line a .py runs with python3 and anything else with /bin/sh")
    said = " ".join(interpreter + options)
    named = Path(interpreter[-1]).name
    if named in _SHELLS:
        ours, then = (["-f"] if named == "zsh" else []), ["-c", _READ_WHOLE_THEN_RUN]
    else:
        ours, then = ["-I"], ["-"]  # python reads its whole script before it runs any of it
    return said, _WITHOUT_A_STARTUP_FILE + interpreter + ours + options + then


def _the_checks_it_holds(script: bytes) -> list[str] | None:
    """None unless `script` is really a checks file saved under the wrong name (the founder's added
    default, the paperwork round's report, 2026-09-27): a `#!` first line is never parsed as TOML at
    all; otherwise it is one when it parses as TOML AND holds a checks shape. A `commands` key that
    is a LIST, whatever it holds, top-level or under `[checks]`, IS a checks shape (the founder,
    2026-09-27): a list of blank strings is still a checks file saved under the wrong name, not a
    real script's own variable of that name. `commands = 1` is not a list and is not a checks shape;
    a `#!` first line is still a script, whatever follows it. When the list itself is a valid checks
    list (`_commands_in`'s two shapes, taken the way `read_hidden` takes them), that is what is
    reported; otherwise the raw entries of the list(s) found are, so a file rejected for holding a
    list still says how many entries it held. An EMPTY `commands` list is a checks shape with nothing
    in it, and answers the empty list: a `.toml` holding it is refused as saying nothing to run, so
    it is never taken for a script."""
    if script.startswith(b"#!"):
        return None
    try:
        data = tomllib.loads(script.decode("utf-8-sig"))  # a byte-order mark first does not hide a checks file
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    checks = data.get("checks")
    lists = [data.get("commands"), checks.get("commands") if isinstance(checks, dict) else None]
    if not any(isinstance(one, list) for one in lists):
        return None
    commands = _commands_in(data)
    return commands if commands is not None else [item for one in lists if isinstance(one, list) for item in one]


def read_hidden_script(path: Path, delegate_again: str | None = None, and_then: str = "") -> bytes:
    """A hidden script as given (JUDGE-2): a plain file of at most `HIDDEN_SCRIPT_CAP` bytes, read now.

    The added default of the paperwork round's report (2026-09-27): a file that does not end
    `.toml` but is really a checks file (`_the_checks_it_holds`) is refused HERE, before any run
    record or copy is made, rather than late, run as a script and found out only when the result is
    judged. `delegate_again` is the caller's own command with everything it already knows filled in,
    shown as the fix when it is in reach, and `and_then` after it (the same without its session,
    `progress.and_without_its_session`); the plain sentence otherwise. No new raise site: this is
    the one `read_hidden_script` already had, carrying the extra reason the way others in this
    module carry several behind one raise.
    """
    why: tuple[str, str] | None = None
    try:
        facts = Path(path).stat()
        if not stat.S_ISREG(facts.st_mode):
            raise OSError("it is not a plain file")
        if not 0 < facts.st_size <= HIDDEN_SCRIPT_CAP:
            raise OSError(f"it is empty or over {HIDDEN_SCRIPT_CAP // 1024} KiB")
        script = Path(path).read_bytes()
        commands = _the_checks_it_holds(script)
        if commands is not None:
            fix = f": `{delegate_again}`.{and_then}" if delegate_again else "."
            why = (f"The hidden script {path} is a checks file saved under the wrong name: it holds "
                   f"{len(commands)} command(s) in the shape a hidden acceptance is written in "
                   "(commands = [...], at the top level or under [checks]).",
                   f"Rename it to end in .toml and delegate again{fix}")
        else:
            how_a_script_is_fed(Path(path).name, script)
            return script
    except OSError as error:
        why = (f"The hidden script {path} cannot be used: {error.strerror or error}.",
               f"Make it a plain file holding a script Routemark can run, then run {the_same_command()}.")
    raise Problem(*why)


def _a_kept_script(where: Path) -> bytes:
    """A kept hidden script, read narrowly: not through a link, a plain file, within the cap."""
    handle = os.open(where, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(handle, "rb") as kept:
        facts = os.fstat(kept.fileno())
        if not stat.S_ISREG(facts.st_mode) or not 0 < facts.st_size <= HIDDEN_SCRIPT_CAP:
            raise OSError(f"it is not a plain file of at most {HIDDEN_SCRIPT_CAP // 1024} KiB")
        return kept.read(HIDDEN_SCRIPT_CAP + 1)[:HIDDEN_SCRIPT_CAP]


def a_kept_script_name(given: str, number: int) -> str:
    """What a hidden script is kept as: its place in the chain's list, then its name in plain characters."""
    return f"{number}-" + (re.sub(r"[^A-Za-z0-9._-]", "_", given)[-64:] or "script")


def read_kept_hidden(record_dir: Path) -> tuple[list[str], list[tuple[str, bytes]]]:
    """A run's kept hidden half: its commands, and each script as (its kept name, its bytes), read now.

    Read narrowly: a name is only ever one this module made (`a_kept_script_name`), and the file
    it names must be a plain file in the run's own directory, opened without following a link,
    within the cap, and one `how_a_script_is_fed` takes. `record_dir` is always one a caller
    derived from the state home and a checked run id, never a path out of a record.
    """
    where = Path(record_dir) / HIDDEN
    if not where.is_file():
        return [], []
    data = _the_hidden_toml(where)
    commands = _commands_in(data)
    scripts = data.get("scripts", [])
    if commands is None or not isinstance(scripts, list) or not all(
            isinstance(name, str) and _KEPT_SCRIPT.fullmatch(name) for name in scripts):
        raise Problem(f"The hidden acceptance kept at {where} is not in the shape Routemark writes.",
                      "Put it back as it was, or start a new task with the acceptance you want.")
    read: list[tuple[str, bytes]] = []
    for name in scripts:
        kept = Path(record_dir) / HIDDEN_SCRIPTS / name
        try:
            script = _a_kept_script(kept)
            how_a_script_is_fed(name, script)
        except OSError as error:
            raise Problem(f"The hidden script {name} kept with the run cannot be used at {kept}: "
                          f"{error.strerror or error}.",
                          "Put it back as it was, or start a new task with the acceptance you want.") from None
        read.append((name, script))
    return commands, read


def _hidden_toml(commands: list[str], scripts: list[str] = ()) -> str:
    """The hidden half written out as the file the judgement reads back (JUDGE-2).

    Written rather than the given file copied: down a chain it is every
    attempt's commands together, and what the record holds should be exactly
    what will run. JSON's string escaping is TOML's for a basic string, so
    `json.dumps` spells one, and `read_hidden` reads back what went in.
    """
    written = "commands = [\n" + "".join(f"  {json.dumps(command)},\n" for command in commands) + "]\n"
    if scripts:
        written += "scripts = [" + ", ".join(json.dumps(name) for name in scripts) + "]\n"
    return written


def check_the_hidden_half_is_out_of_the_copy(project_root: Path, hidden: Path) -> None:
    """JUDGE-2: hidden means the delegate's copy does not have it.

    A file inside the project directory is in the copy if it is tracked, and is
    in the delegate's way whether or not it is; either way it is not hidden.
    Both paths are resolved first, so a name from outside that leads back in
    does not get round it. The Controller wrote this line and can write another,
    so it is loud and retryable, not a hard stop.
    """
    root, where = Path(project_root).resolve(), Path(hidden).resolve()
    if where == root or root in where.parents:
        raise Problem(
            f"The hidden acceptance {hidden} is inside the project directory {root}, so the "
            "delegate's copy can hold it and it would not be hidden.",
            "Move the hidden acceptance outside the project directory (where is yours to choose), then run "
            f"{the_same_command()} with its --hidden naming where it is now.",
        )


# What a SANDBOXED delegate is told about where it is (the founder, the 1b sitting, question 1; the
# sentences from "If a denial leaves you" on are his 1 A of 2026-10-08, and the one that begins
# "Wait for the answer once" his A of 2026-10-09, each agreed word for word; `tests/test_b25_c.py`
# pins the paragraph whole). A sandbox is fixed when the process starts and a denial signals
# nobody, so nothing can be GRANTED mid-run, and an answer opens no path. What the delegate is told
# is WHEN to speak up: a denial that leaves it unable to build or test its work it asks about
# mid-run, through ASKING below, once for each thing it needs, and carries on meanwhile; anything
# else it needed outside it says in its final words. And how long to wait for THAT answer: once.
# With none it is told not to wait again and not to look for another way round, but to finish what
# it can and say what it could not build or test. On the MacBook trial of 0.1.0b25 (2026-10-09, run
# 20261009T090002-c0b83e) a delegate that nobody answered ran ASKING's wait four times, as that
# wait's own last words told it to, then looked for a way round the denial, and never ended by
# itself. ASKING is not changed by this: it is said to every delegate, for a question it cannot go
# on without, and its wait still says to run the same wait again. A real delegate given the
# sentence (the same day, run 20261009T103555-de7faf) asked once, ran the wait TWICE, about 100
# seconds each, then did its work and ended by itself, with no way round; the founder accepted the
# second wait, and nothing is built to make it one. So an answer can come too late to be read:
# a Controller's wait returns as soon as its delegate asks (`waiting.watch`), and a run whose
# question was answered is carried on with an instruction all the same
# (`_the_question_it_asked`). What a Controller can answer is skill text (the loop
# skill's REFERENCE.md, section 5a), not code. Anything that changes the fence is the user's
# (AUTO-4): on their yes the same session goes on (`--after RUN`) under a sandbox rebuilt from the
# project's list as it stands then. There is no second kind of grant, and ports stay closed (his
# answers of 2026-10-08).
SANDBOXED = (
    "You are working inside a sandbox. You can read and change only the current directory, which is your own "
    "private copy of the project, and you have a private home and temporary folder. The internet and this "
    "machine's localhost are open to you. Nothing else of the user's is: not their files, not their other "
    "projects, not their logins. You cannot listen on a port, so you cannot start a server. If something you "
    "try is denied (\"Operation not permitted\"), only that action fails, not your task: do not look for "
    "another way round it, and carry on with everything that does not need it. If a denial leaves you unable "
    "to build or test your work, ask your Controller now, the way described below, once for each thing you "
    "need: say EXACTLY what was denied (the full path, or the tool), whether it needed to read or to write "
    "there, and why you need it. Carry on meanwhile with whatever does not need it. Wait for the answer once. "
    "If none has come, do not wait again and do not look for another way round: finish what you can, and say "
    "in your final words what you could not build or test. Anything else you needed "
    "outside the sandbox, say the same way in your final words, so that the user can be asked to allow it."
)


# What an image project's delegate is told in SANDBOXED's place (ROU-200): it is in a container, not a sandbox, so
# a port it listens on inside is its own and nothing is "Operation not permitted"; what it lacks is a tool the
# image does not have, which it asks for the way a sandboxed delegate asks about a denial.
IMAGE_TOLD = (
    "You are working inside a container. You can change only the current directory, which is your own private "
    "copy of the project, and you have a private home. The internet is open to you. Nothing else of the user's "
    "is: not their files, not their other projects, not their logins. A tool the container does not have is "
    "missing, not denied: if you cannot build or test your work without it, ask your Controller now, the way "
    "described below, saying EXACTLY which tool and why you need it, and carry on meanwhile with whatever does "
    "not need it. Anything else you needed from outside the container, say in your final words, so that the "
    "user can be asked."
)


# OBS-4, the asking half (docs/decisions/delegate-questions.md, option A): how a delegate asks its
# Controller something and waits for the answer, said to EVERY delegate, open or sandboxed, the way
# the words above are said to a sandboxed one. `asks.py` is the other side of it.
#
# The folder is always written "$ROUTEMARK_ASK_DIR" and never spelt out as a path, on purpose. The
# shipped delegate harness asks the user's permission for a path NAMED outside the project in a
# file command (cd, cp, mv, mkdir, cat and the like) and, with nobody there, refuses it, which ends
# the run on the spot (the round 1 dogfood, 2026-09-23). An argument with a "$" in it is not
# resolved and so is not asked about; the source line is cited in that harness's own skill. The
# ask folder is outside the copy on every project, so a spelt-out path would end the run. The wait
# is bounded to stay under a shell tool's two-minute limit, and says what to do when it runs out:
# the same wait again, never the same question again.
#
# The question is written with `printf`, never a here-document (F37, the 0.1.0b6 trial): zsh makes a
# temporary file for a here-document, under `/tmp` unless TMPPREFIX says otherwise, and inside the
# sandbox that was refused and left every question EMPTY. `printf` with a redirect needs no
# temporary file in any shell. `tests/test_sandbox.py` runs these exact lines under the real sandbox.
ASKING = (
    "If you need a decision that is not yours to make and you cannot go on without it, ask instead of "
    "guessing or ending your turn. Your Controller reads the question and answers it while you wait. Use "
    "the next number for N (1 for your first question, then 2, and so on), put your question in place of "
    "the example, between its single quotes and with no single quote of its own (an apostrophe would end "
    "it early), and run:\n"
    'mkdir -p "$ROUTEMARK_ASK_DIR/N"\n'
    "printf '%s\\n' 'Which of the two databases should the importer write to?' "
    '> "$ROUTEMARK_ASK_DIR/N/question.tmp"\n'
    'mv "$ROUTEMARK_ASK_DIR/N/question.tmp" "$ROUTEMARK_ASK_DIR/N/question.txt"\n'
    "Then wait for the answer with this, which gives up after about 100 seconds:\n"
    'for i in $(seq 20); do [ -f "$ROUTEMARK_ASK_DIR/N/answer.txt" ] && break; sleep 5; done; '
    'if [ -f "$ROUTEMARK_ASK_DIR/N/answer.txt" ]; then cat "$ROUTEMARK_ASK_DIR/N/answer.txt"; '
    'else echo "No answer yet. Run this same wait again. Do not ask again."; fi\n'
    "What it prints is your Controller's answer. Always write the folder as \"$ROUTEMARK_ASK_DIR\", exactly "
    "as above, and use these shell commands, not a file tool, for these two files. That folder is the one "
    "place outside the current directory you may write, and only your question goes there."
)


# DELEG-9 and the standing rule on installing, said by Routemark itself to EVERY delegate, open or
# sandboxed, after the contract's own parts (the founder, 2026-09-30, decision 2 option A). The loop
# skill used to tell the Controller to write these into `allowed`; `allowed` is now for what is
# specific to the task, and is still said as well. Scratch files need no line of their own: "Work
# only in the current directory" is said to every delegate below, and a sandboxed one is told it has
# a private temporary folder.
STANDING = (
    "Deploy, publish or release nothing to anything live. Install nothing on this machine outside the "
    "current directory: for the project, in its own folder, is fine; for the whole machine is not."
)


def prompt(contract: dict, fenced: bool = False, *, adapter=None) -> str:
    """What the delegate is given. `fenced` is a sandboxed project's: an open run's is as it always was,
    apart from STANDING and ASKING, which every delegate is given (DELEG-9, OBS-4).

    `adapter` is the run's harness adapter. What it says a delegate must be told about the harness
    itself (`told_to_the_delegate`, F36) is given just before ASKING, in its own words: harness
    knowledge lives in the adapter, and this module never names a harness."""
    parts = [contract["task"]]
    if contract["scope"]:
        parts.append("Intended scope: " + ", ".join(contract["scope"]) + ".")
    if contract["acceptance"]:
        parts.append("The work is accepted when:\n" + "\n".join(f"- {line}" for line in contract["acceptance"]))
    if contract["allowed"]:
        parts.append("Allowed: " + contract["allowed"])
    parts.append(STANDING)
    if fenced:
        # `fenced` is True on a sandboxed project, "image" on an image one (ROU-200).
        parts.append(IMAGE_TOLD if fenced == "image" else SANDBOXED)
    told = getattr(adapter, "told_to_the_delegate", None)
    said = told() if callable(told) else None
    if said:
        parts.append(said)
    parts.append(ASKING)
    parts.append("Work only in the current directory. When you have finished, say what you did.")
    return "\n\n".join(parts)


def findings_prompt(contract: dict, review: dict, changed: list[str] | None = None,
                    fenced: bool = False, *, adapter=None, in_the_copy: bool = False) -> str:
    """What a second attempt is given: the review's findings first, the task for reference (DELEG-7).

    Numbered, so a person and a delegate can name the same one, and a finding
    that blocks a merge says so. Every string here goes through the redactor on
    its way in: a reviewer can paste a credential into a finding, and this is
    the one place a finding is handed straight back to a delegate.

    `changed` is what the last attempt changed, given only when this attempt
    starts from a fresh copy and so has none of the last one's memory (DELEG-8).
    It is the list of paths the judgement recorded, not a diff. `in_the_copy`
    says the fresh copy was made holding the judged result
    (`_a_fresh_copy_of_the_judged_result`): the files are there as the last
    attempt left them, and the delegate is told so. Without it the copy has none
    of that work and the paths are all the delegate is given.

    `fenced` is a sandboxed project's: the task for reference carries the same
    words about the sandbox.
    """
    parts = _what_the_review_found(review)
    if changed:
        parts.append(_what_the_last_attempt_changed(changed, in_the_copy))
    parts.append("The task, for reference:\n" + prompt(contract, fenced, adapter=adapter))
    return "\n\n".join(parts)


def _what_the_last_attempt_changed(changed: list[str], in_the_copy: bool) -> str:
    """The paths the last attempt changed, redacted, and whether this copy starts with that work (DELEG-8).

    The three prompts a fresh copy's attempt can be given say it in these words.
    """
    return (f"What your last attempt changed, which this copy {'starts with' if in_the_copy else 'does not have'}:\n"
            + "\n".join(f"- {credentials.redact(str(path))}" for path in changed))


def _what_the_review_found(review: dict) -> list[str]:
    """The review's verdict and numbered findings, redacted: `findings_prompt`'s words, shared (DELEG-8)."""
    findings = review.get("findings") or []
    parts = [f"Your last attempt was reviewed: {credentials.redact(str(review.get('verdict')))}."]
    if findings:
        parts.append("What the review found:\n" + "\n".join(
            f"{number}. {'[blocks the merge] ' if finding.get('blocking') else ''}"
            f"{credentials.redact(str(finding.get('text')))}"
            for number, finding in enumerate(findings, start=1)))
    else:
        parts.append("The review wrote no finding down. Read the task again and say what you think went "
                     "wrong before you change anything.")
    return parts


# DELEG-8: the most an instruction for a stopped run may hold. It goes to a delegate and onto a record,
# so it is read as narrowly as anything else Routemark reads at a path somebody typed.
INSTRUCTION_CAP = 64 * 1024


def read_instruction(path: Path) -> dict:
    """The Controller's new instruction for a run stopped by hand, or why it cannot be used (DELEG-8).

    A file, never text on the command line: a command line is readable by every
    user of the machine through `ps` and matched by `pkill -f` (pilot 2, finding
    N), which is why the task goes to a harness on standard input too. It is
    opened without following a link, only as a plain file, and no more of it than
    the cap is read, then it must be UTF-8 text with something in it.

    It does not raise. The instruction IS the reason a stopped run is carried
    on, and whether there is a reason is answered in one place,
    `_the_reason_to_carry_on`, before the lock and again under it; an
    instruction that cannot be used is no reason, and is said there.

    What it hands back is `path` and either `text` or `fault`, the words; with
    `fault`, `not_a_plain_file` is True when the path is a link or not a plain
    file (a directory, say), the two faults that the same path always has again.
    Nothing of it is kept on a record but the text.
    """
    told = {"path": str(path)}
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        # `not_a_plain_file`: the path is a link (O_NOFOLLOW refuses it with ELOOP) or, below, something
        # other than a plain file. Writing the text again at that path cannot help, so the caller's
        # retry names a file of its own rather than the path typed.
        a_link = {"not_a_plain_file": True} if error.errno == errno.ELOOP else {}
        return {**told, "fault": f"it could not be opened ({error.strerror or type(error).__name__}; a link is "
                                 "not followed)", **a_link}
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return {**told, "fault": "it is not a plain file", "not_a_plain_file": True}
        held = b""
        while len(held) <= INSTRUCTION_CAP:
            more = os.read(descriptor, INSTRUCTION_CAP + 1 - len(held))
            if not more:
                break
            held += more
    except OSError as error:
        return {**told, "fault": f"it could not be read ({error.strerror or type(error).__name__})"}
    finally:
        os.close(descriptor)
    if len(held) > INSTRUCTION_CAP:
        return {**told, "fault": f"it is larger than {INSTRUCTION_CAP // 1024} KiB"}
    try:
        text = held.decode("utf-8").strip()
    except UnicodeDecodeError:
        return {**told, "fault": "it is not UTF-8 text"}
    if not text:
        return {**told, "fault": "it is empty"}
    return {**told, "text": text}


def instruction_prompt(contract: dict, stopped: dict | None, instruction: str,
                       changed: list[str] | None = None, fenced: bool = False, review: dict | None = None,
                       asked: dict | None = None, *, adapter=None, in_the_copy: bool = False) -> str:
    """What an attempt carried on with the Controller's new instruction is given (DELEG-8).

    In this order: why there is another attempt when a person stopped the last
    one (`stopped`, whichever of `routemark stop`'s fact or the delegate's own
    `interrupted` the record holds: its time, and whose stop or which signal),
    then what the Controller now wants, then -- when the run also has a review
    that found something -- the review's findings exactly as `findings_prompt`
    words them, then what the last attempt changed when this attempt starts
    from a fresh copy and that is known (and, with `in_the_copy`, that the copy
    starts with it), then the task for reference. Every
    string goes through the redactor: the stop, the findings and the paths come
    out of a record, and the instruction is text a person typed.

    `asked` is the last thing the delegate asked ({at, question}), when the run
    is carried on because it asked (OBS-4): it is told first that it asked, with
    its own words quoted as its own, and the instruction is then its
    Controller's answer.
    """
    lead = "What to do now:"
    if asked is not None:
        words = asked.get("question")
        lead = (f"In your last attempt you asked, at {credentials.redact(str(asked.get('at')))}"
                + (f", in your own words: {json.dumps(credentials.redact(words))}" if isinstance(words, str) else "")
                + ". Your Controller's answer, which is what to do now:")
    if stopped is not None:
        if stopped.get("terminal") is False:
            lead = (f"Your last attempt was stopped at {credentials.redact(str(stopped.get('at')))}: the command "
                    f"that ran it was signalled ({credentials.redact(str(stopped.get('by')))}), without a "
                    f"terminal, before it had finished. {lead}")
        else:
            lead = (f"Your last attempt was stopped by hand at {credentials.redact(str(stopped.get('at')))} "
                    f"({credentials.redact(str(stopped.get('by')))}), before it had finished. {lead}")
    parts = [lead, credentials.redact(instruction)]
    if review is not None:
        parts.extend(_what_the_review_found(review))
    if changed:
        parts.append(_what_the_last_attempt_changed(changed, in_the_copy))
    parts.append("The task, for reference:\n" + prompt(contract, fenced, adapter=adapter))
    return "\n\n".join(parts)


def _held_lead(held: dict, budget) -> str:
    """What a delegate carried on after a hold is told first (DELEG-11): it was held, at what, and may go on.

    Every value comes off a record, so each goes through the remover; the budget is the one typed.
    """
    spent = progress.tokens_of(held.get("usage"))
    return (f"Your last attempt was held at {credentials.redact(str(spent))} tokens (input, output and "
            f"reasoning), past the budget of {credentials.redact(str(held.get('budget')))} it was given, "
            f"after {credentials.redact(str(held.get('step')))} step(s), at "
            f"{credentials.redact(str(held.get('at')))}. Your Controller has approved a budget of "
            f"{credentials.redact(str(budget))} tokens for this attempt, so you may go on with the task "
            "where you left off.")


def hold_prompt(contract: dict, held: dict, budget, instruction: str | None = None,
                changed: list[str] | None = None, fenced: bool = False, review: dict | None = None,
                *, adapter=None, in_the_copy: bool = False) -> str:
    """What an attempt carried on after a hold is given (DELEG-11).

    In this order: that it was held, at what, and that it may go on with the budget its
    Controller approved (`_held_lead`); the Controller's instruction when one goes with it; the
    review's findings when the run also has a review that found something, exactly as
    `findings_prompt` words them; what the last attempt changed when this attempt starts from a
    fresh copy and that is known; then the task for reference. No instruction is needed: the
    delegate's own session carries what it was doing.
    """
    lead = _held_lead(held, budget)
    parts = [lead + (" What to do now:" if instruction else "")]
    if instruction:
        parts.append(credentials.redact(instruction))
    if review is not None:
        parts.extend(_what_the_review_found(review))
    if changed:
        parts.append(_what_the_last_attempt_changed(changed, in_the_copy))
    parts.append("The task, for reference:\n" + prompt(contract, fenced, adapter=adapter))
    return "\n\n".join(parts)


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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _started_in(copy_dir) -> dict[str, str]:
    """The harness's environment: the user's own, except that it says the harness is in the copy.

    `cwd=` moves the process but leaves the inherited PWD naming where the user was. The first real
    delegation showed a harness believing PWD and editing the real repository (DELEG-2), so PWD is
    the copy and OLDPWD, which would name the real place, is not passed on.

    Every inherited `GIT_*` goes the same way, by the same rule and for the same reason as
    `copy._environment`: git reads `GIT_DIR`, `GIT_WORK_TREE` and `GIT_INDEX_FILE` before it looks
    at the directory it is standing in, so a delegate doing nothing more unusual than `git add` and
    `git commit` in its private copy commits into the USER'S repository while they are set -- and a
    user has them set without knowing it inside a git hook, under `git rebase --exec`, from a `!`
    alias, or from a shell that exported them. Dropping the prefix covers those and the ones we
    have not thought of.
    """
    environment = {name: value for name, value in os.environ.items()
                   if name != "OLDPWD" and not name.startswith("GIT_")}
    environment["PWD"] = str(copy_dir)
    return environment


def _drain(handle, into) -> None:
    """One of the harness's streams, read as it arrives and written out redacted.

    `os.read` hands back whatever has arrived rather than waiting for a full
    buffer or a newline, which is what makes this a stream at all: a harness
    that writes half a line and pauses is seen doing it. Both streams are
    drained at once, from a thread each, because a reader that finishes one
    before starting the other waits forever on a harness that fills the pipe it
    is not reading (a pipe holds about 64 kB).

    `into` is the redactor. The harness's own words go from there into what the
    writer keeps in memory for the credential scan; only the redacted ones
    reach the disk.
    """
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    try:
        while True:
            try:
                arrived = os.read(handle.fileno(), 65536)
            except (OSError, ValueError):
                break
            if not arrived:
                break
            text = decoder.decode(arrived)
            if text:
                into.wrote(text)
        last = decoder.decode(b"", True)
        if last:
            into.wrote(last)
    finally:
        into.ended()
        with contextlib.suppress(OSError, ValueError):
            handle.close()


def _hand_over(handle, task: str) -> None:
    """Write the task to the harness's standard input and close it. From a thread of its own.

    Closing is half the point: a harness that reads its input to the end has
    nothing to work on until the pipe is closed. The thread is the other half. A
    pipe holds about 64 kB and a contract is easily bigger, and the harness does
    not read until it has started; writing from the thread that then drains the
    harness's output would leave Routemark waiting on a pipe nobody is emptying
    and the harness waiting on the output nobody is reading.

    A harness that has already gone takes the write down with a broken pipe.
    That is not a failure to report from here: its exit code and everything it
    said already say what happened.
    """
    with contextlib.suppress(OSError, ValueError):
        with handle:
            handle.write(task.encode())


@contextlib.contextmanager
def _while_a_person_can_stop_it(answer):
    """Ctrl-C and `kill` on `routemark delegate` go to `answer` while this is held.

    A person's stop is carried through to the harness rather than left to kill
    the Controller's process and leave a delegate writing into a copy nobody is
    watching (Q-16: stopping by hand must leave a truthful record). The handlers
    are put back afterwards, because `run` is a function somebody else's program
    calls, not a program. A caller on another thread cannot have handlers at
    all; the stop then reaches the main thread as it always did.
    """
    before = {}
    try:
        for number in (signal.SIGINT, signal.SIGTERM):
            before[number] = signal.signal(number, answer)
    except ValueError:
        pass  # not the main thread: nothing to install and nothing to put back
    try:
        yield
    finally:
        for number, was in before.items():
            with contextlib.suppress(ValueError, TypeError):
                signal.signal(number, was)


def _end_what_the_harness_left(pgid: int, signal_number: int) -> None:
    """Send a person's stop, or the hold's, to everything in the harness's process group.

    Nothing ends that group except a person, or the budget the Controller gave
    the run (DELEG-11, `_Hold`: the same signal, the way a person's stop
    reaches it). A delegate that leaves something behind on an ordinary run is
    a delegate still working, which is what JUDGE-1 is about; a stop reaches
    everything the delegate started, because otherwise it leaves a delegate
    writing into a copy nobody is watching.
    """
    with contextlib.suppress(OSError):
        os.killpg(pgid, signal_number)


def _still_this_delegations_group(harness, readers) -> bool:
    """Whether the harness's process group is still this delegation's to signal.

    A group's id is its leader's pid, and a pid can be given to somebody else
    once nothing is left holding it. So the group is only ever signalled while
    something of this delegation is demonstrably in it: the leader is still
    running, or a reader is still reading, which means something still has the
    harness's streams open and is therefore still in that group.

    The second half is what matters. When the leader has exited and left a
    child holding those streams, `delegate` waits with no limit for the end of
    them -- and that is exactly where a person's stop has to work, because it
    is the only place the waiting is unbounded.

    What is left: the instant between a reader reaching the end of its stream
    and its thread finishing. The group is empty then, and signalling it
    reaches nothing unless the machine has already given that pid to a new
    process that is ALSO a group leader. Nothing smaller than that is
    available without asking the machine to list its processes, which it may
    refuse to do.
    """
    return harness.poll() is None or any(reader.is_alive() for reader in readers)


def _a_person_stopped_it(pgid: int, harness, readers, stopped: list[str], number: int) -> None:
    """What Ctrl-C or `kill` on `routemark delegate` does (Q-16).

    To the whole group, not to the one process: a delegate that started
    something else must not outlive the stop. A second stop is a person saying
    it again, and SIGKILL cannot be ignored. The stop is recorded whether or
    not there is anything left to send it to, because a person did stop this.
    """
    stopped.append(signal.Signals(number).name)
    if _still_this_delegations_group(harness, readers):
        _end_what_the_harness_left(pgid, signal.SIGKILL if len(stopped) > 1 else signal.SIGTERM)


class _Hold:
    """DELEG-11: the budget in the delegate's own tokens, read against the adapter's own figure as the run goes.

    `kept(which, raw)` is `progress.Writing`'s `after_a_line`: called once a kept line is written,
    on that stream's drain thread, outside the writer's lock. Every line of the harness's standard
    output is fed to the adapter's resumable reading (`adapter.reading()`, which IS `adapter.read`
    one line at a time), and at each line the adapter says carries usage (`adapter.carries_usage`:
    the adapter names the event, nothing here knows one) the cumulative figure is that reading's
    `usage`, compared with the budget as "tokens moved to the delegate" counts it
    (`progress.tokens_of`: input, output and reasoning; cache reads never). Never a counter of this
    module's own, never a Prime update's snapshot (its `read` counts a finished call once).

    The first figure past the budget is the hold, once: `HELD` goes onto `stopped`, the list a
    person's stop goes onto, and the harness's group is ended through the ONE helper a person's
    stop uses (`_end_what_the_harness_left`, only while `_still_this_delegations_group` says the
    group is still this delegation's), with SIGTERM. No second path to the group, no signal to a
    pid. The group is `_launch`'s to say, set before its readers start, so no line can arrive
    before it is known. The overshoot is therefore at most one harness step: the step whose
    reported usage passed the budget is already over when it is read.

    A hold and a person's stop in the same instant: `stopped` is one list, whichever came first is
    the fact the record keeps (`held`, or `interrupted`), and the hold does nothing once anything
    is on it. Its own facts -- when, the budget, the usage then, the step -- are `held`, read by
    `_carry_out` onto the record. The fact is recorded whether or not there was still a group to
    signal, as a person's stop is.
    """

    def __init__(self, budget: int, adapter, stopped: list[str]):
        self.budget, self.adapter, self.stopped = budget, adapter, stopped
        self.reading = adapter.reading()
        self.group: tuple | None = None  # (pgid, harness, readers), once the harness is started
        self.held: dict | None = None
        self.and_then = None  # on an image run, what stops its container once the group is ended (ROU-200)

    def kept(self, which: str, raw: str) -> None:
        if which != STDOUT or self.held is not None:
            return
        self.reading.line(raw)
        if not self.adapter.carries_usage(raw) or self.stopped:
            return
        usage = self.reading.so_far()["usage"]
        spent = progress.tokens_of(usage)
        if spent is None or spent <= self.budget or self.stopped:
            return
        self.stopped.append(HELD)
        self.held = {"at": _now(), "budget": self.budget, "usage": usage, "step": (usage or {}).get("steps")}
        if self.group is not None:
            pgid, harness, readers = self.group
            if _still_this_delegations_group(harness, readers):
                _end_what_the_harness_left(pgid, signal.SIGTERM)
            if self.and_then is not None:
                self.and_then()


def _launch(argv: list[str], feeding: str | None, copy_dir, where: Path,
            say, fence=None, stopped: list[str] | None = None,
            asking: Path | None = None, kept_of_a_stream=None,
            holding: _Hold | None = None, harness_name: str | None = None,
            keyed: "proxy.Proxy | None" = None,
            facts: dict | None = None) -> tuple[int | None, str, str, str, str | None]:
    """Run the harness, writing what it says into the run's log as it says it.

    `harness_name` is the harness's name as the record has it (`_carry_out`'s `account['harness']`),
    for the one line this says of a hold: never `argv[0]`, which is the executable's path.

    `fence` is the checked sandbox of a sandboxed project, and None on an open one. With it the
    same argv is started INSIDE (SAFE-1), and so is everything the harness starts, with the launch
    environment the sandbox module measured laid over `_started_in`: a private HOME and TMPDIR,
    and `PWD` still the copy. A harness that cannot be started inside is the same start failure as
    one that cannot be started at all: there is no stop of its own for it.

    Returns its exit code; everything it said, raw and in arrival order, for
    the credential scan; its stdout alone, for the one reader that needs a
    stream by itself; its stderr alone; and the name of the signal a person
    stopped it with, or None. The harness's raw words are the return value and
    never a file: every byte that reaches the disk has been through the
    redactor first (SAFE-4), and there is no temporary file holding the other
    kind.

    `feeding` is what the adapter says goes on the harness's STANDARD INPUT: the
    task, for a harness that takes it there, and None for one that does not,
    which keeps /dev/null and pays nothing for this. It goes over a pipe from a
    thread of its own (`_hand_over`) and never through a file, for the same
    SAFE-4 reason the words above never do. It is not on the command line
    because pilot 2 showed what that costs (finding N): `ps` shows a command
    line to every user of the machine, and a `pkill -f` matching any phrase of
    the contract ends the harness from outside its own process tree, exit -15
    and nothing said.

    The harness is started in its OWN process group, so a person's stop reaches
    everything it started and not only the one process Routemark can see: a
    real run left a descendant still writing into the copy after the harness
    had gone. Routemark never ends that group itself, on any ordinary exit: a
    delegate that leaves something behind is a delegate still working, and
    JUDGE-1 turns on its being allowed to. Only a person's stop ends it, or
    the budget the Controller gave the run (DELEG-11, `holding`).

    So the waiting for the last of the harness's words has no limit, and a
    delegate that outlived its harness can keep this waiting indefinitely.
    That is the answer, not a fault: what is still arriving is still the
    delegate talking, `progress` says exactly that while it goes on, and a
    person's stop -- which works for the whole of this, including that wait --
    is what ends it.

    An exit code that is negative is the signal the harness died of, recorded as
    the fact it is. It is not a category and nobody's failure.

    `asking` is the run's ask folder (OBS-4), made before this is called, and
    handed to the harness as ROUTEMARK_ASK_DIR: every contract tells the
    delegate how to ask through it (ASKING). Routemark's launcher's child comes
    here too, with the asker's own environment in place of its own, so the one
    variable reaches the harness whichever process starts it.

    `kept_of_a_stream` is the adapter's function of that name, when it has one:
    what of each line the harness writes is kept at all (`progress.Writing`).
    Everything said above of what the harness said is said of what is kept: it
    is what goes through the redactor into the log, and what is handed back.

    `holding` is the hold (DELEG-11), on an attempt given a budget: it reads
    each kept line after the writer has kept it, and ends the group through the
    helper a person's stop uses when the budget is passed. Its `stopped` is this
    one; what it leaves there is `HELD`, said below in place of a signal's name.

    `keyed` is the attempt's proxy for API keys (SETUP-2's one exception, ROU-186;
    `_the_key_kept_outside`), on a sandboxed attempt that has one: laid over the
    launch environment LAST, after the sandbox's own names, so the key's variable
    holds this attempt's pass and the real key is not in it, and loopback is kept
    off any proxy of the user's.

    On an image project (ROU-200) `fence` is the checked container (`image.Image`): the
    harness's command is started in a container of the image, and the runtime's own
    command keeps this machine's environment while the container is given only what
    its arguments name; what the proxy lays over goes in by NAME. A person's stop, or
    the hold, also stops the container by its name (4 A of 2026-10-30), from a thread
    of its own, and what the runtime answered is `facts["container"]`.
    """
    writing = progress.Writing(where / progress.LOG, kept_of_a_stream,
                               after_a_line=holding.kept if holding is not None else None)
    stopped = [] if stopped is None else stopped
    environment = _started_in(copy_dir)
    if asking is not None:
        # OBS-4: the one thing added, a path and nothing secret, after the `GIT_*` filter and
        # before a sandbox's own names are laid over it (which keep it).
        environment[asks.VARIABLE] = str(asking)
    imaged = isinstance(fence, image.Image)
    if imaged:
        # ROU-200: the runtime's command keeps this machine's environment; the container gets what is named.
        on_this_machine = fence.environment(environment)
        laid = keyed.laid_over(on_this_machine) if keyed is not None else dict(on_this_machine)
        given = [name for name in laid if laid.get(name) != on_this_machine.get(name)
                 and name not in ("NO_PROXY", "no_proxy")]
        argv, environment = fence.argv(argv, on_this_machine, given), laid
    elif fence is not None:
        argv, environment = fence.argv(argv), fence.environment(environment)
        if keyed is not None:
            environment = keyed.laid_over(environment)
    facts = {} if facts is None else facts
    stopping: list[threading.Thread] = []

    def the_container_stopped() -> None:
        # Once, from a thread of its own: a signal handler must not wait on the runtime (4 A of 2026-10-30).
        if imaged and not stopping:
            def stop_it():
                facts["container"] = fence.stop_container()
            stopping.append(threading.Thread(target=stop_it, daemon=True))
            stopping[0].start()

    if holding is not None and imaged:
        holding.and_then = the_container_stopped
    # What the stop acts on, once there is something: the harness's group, the
    # harness and its readers. Empty until the harness has been started.
    held: dict = {}

    def a_person_stopped_it(number, _frame):
        if held:
            _a_person_stopped_it(held["pgid"], held["harness"], held["readers"], stopped, number)
            the_container_stopped()
        else:
            stopped.append(signal.Signals(number).name)  # before the harness exists: it is never started

    try:
        # A person's stop is theirs to make for the whole of this, not only
        # while the leader happens to be alive, and from BEFORE the harness is
        # started: a stop that landed between the start and the handler used to
        # kill this process by default and leave the harness running in a group
        # of its own, with nobody reading it (parking lot, 2026-09-23). The
        # waiting below has no limit, so putting the handlers back before it
        # would leave the one unbounded wait as the one place a stop did not work.
        with _while_a_person_can_stop_it(a_person_stopped_it):
            if stopped:
                say(f"Stopping: {stopped[0]}. It came before the harness was started, so it never was.")
                return None, writing.transcript(), "", writing.of(STDERR), stopped[0]
            try:
                harness = subprocess.Popen(argv, cwd=copy_dir, env=environment,
                                           stdin=subprocess.PIPE if feeding is not None else subprocess.DEVNULL,
                                           stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, start_new_session=True)
            except OSError as error:
                failed = writing.stream(STDERR)
                failed.wrote(str(error))
                failed.ended()
                return None, writing.transcript(), "", writing.of(STDERR), None

            pgid = harness.pid  # started in its own session: the group's id is the leader's pid
            readers = [threading.Thread(target=_drain, args=(handle, writing.stream(which)), daemon=True)
                       for handle, which in ((harness.stdout, STDOUT), (harness.stderr, STDERR))]
            held.update(pgid=pgid, harness=harness, readers=readers)
            if holding is not None:
                holding.group = (pgid, harness, readers)  # before the readers start: no line comes first
            if stopped:
                # The stop arrived while the harness was being started: carried to it now.
                _end_what_the_harness_left(pgid, signal.SIGTERM)
                the_container_stopped()
            for reader in readers:
                reader.start()
            if feeding is not None:
                # After the readers, so the harness's first words have somewhere to go
                # the moment it has its task. Daemon, like them: a person's stop must
                # not be held up by a write to a harness that has stopped reading.
                threading.Thread(target=_hand_over, args=(harness.stdin, feeding), daemon=True).start()
            exit_code = harness.wait()
            # To the END of both streams, with no limit on the waiting. What is
            # still arriving is still the delegate talking -- a harness that
            # leaves something behind holding its output open is a delegate
            # that has not finished (JUDGE-1) -- and every word of it belongs in
            # the log. A limit here would be a cutoff after which Routemark
            # threw away what the delegate said; the answer to a run that goes
            # on too long is a person, and `progress` is what tells them (Q-16).
            for reader in readers:
                reader.join()
            for stopper in stopping:
                stopper.join(timeout=image.STOPPED_WITHIN + 2 * image.ASKED_WITHIN)
        if stopped and stopped[0] == HELD and holding is not None and holding.held is not None:
            # DELEG-11: a hold, not a person's stop. The same line `progress` will say of the fact.
            say(f"Held: {progress.hold_said(holding.held, harness_name)}")
        elif stopped:
            say(f"Stopping: {stopped[0]}. The harness was stopped with it, and everything it had "
                "started, and what it said up to then is kept."
                + (f" Its container, {fence.name}, was stopped too." if imaged and (facts.get("container") or {}).get(
                    "stopped") else ""))
        return (exit_code, writing.transcript(), writing.of(STDOUT), writing.of(STDERR),
                stopped[0] if stopped else None)
    finally:
        writing.close()


def what_can_merge(root: Path, project_root, start_commit: str | None) -> frozenset[str] | None:
    """The files and links under `root` that the project would take in, or None when that cannot be told.

    By the rule `judge`'s capture uses and nothing else (`copy._what_is_there`, `copy.rules_at`):
    the ignore rules of the commit the attempt started from, read out of the REAL repository, a
    directory they exclude pruned without being entered unless the start tracked something in it,
    and a path the start tracked never left out (SAFE-4 as the founder reworded it, 2026-09-29).
    Named as a hit names a path. Git is never pointed at the copy (SAFE-5): only names cross.

    None -- no project or start commit to read the rules from, a repository gone since, a copy
    that is a link or cannot be walked, anything that is not a file, a directory or a link -- and
    the caller scans the whole copy, as it always did: never less without a rule to read.
    """
    if not project_root or not isinstance(start_commit, str) or not start_commit:
        return None
    root = Path(root)
    try:
        if root.is_symlink() or not root.is_dir():
            return None
        with copy.rules_at(Path(project_root), start_commit) as rules:
            files, links = copy._what_is_there(root, rules)
    except Exception:  # noqa: BLE001 -- not told what can merge is scanned whole, never a crash
        return None
    return frozenset(os.fsdecode(relative) for relative, _ in files + links)


WHOLE_COPY_SCANNED = ("What can merge could not be told from the start commit's ignore rules, so the whole "
                      "of the attempt's copy was scanned for credentials.")


def scan_what_can_merge(root: Path, project_root, start_commit: str | None, say) -> tuple[dict, bool]:
    """SAFE-4's scan of an attempt's copy when it stops and when it is cleaned up: what can merge.

    `what_can_merge` says which paths; `scan_against_the_start` scans them and compares each hit
    with the start commit, as `judge`'s scan of its export is compared. Returns the scan, and
    whether it was of what can merge (False: that could not be told, and the whole copy was
    scanned, which is said once when anything was found).
    """
    only = what_can_merge(root, project_root, start_commit)
    scan = scan_against_the_start(root, project_root, start_commit, say, only=only)
    if only is None and scan["hits"]:
        say(WHOLE_COPY_SCANNED)
    return scan, only is not None


def scan_against_the_start(root: Path, project_root, start_commit: str | None, say, only=None) -> dict:
    """SAFE-4's scan of `root`, each hit sorted against what the start commit held at its path.

    The one place SAFE-4's scans of an attempt (when it stops, when it is judged, when it is
    cleaned up) are compared with the start: `credentials.scan` holds the rule,
    `copy.AtTheStart` reads the start out of the REAL repository, and this puts them together.
    Of the three only `judge`'s decides anything: its scan of the tree it captured is the merge
    gate. The other two are recorded and said. `only` is `credentials.scan`'s: the paths to read.
    When the start cannot be read at all -- no project or start
    commit on the record, a repository gone since, a commit git cannot list --
    nothing is compared, every hit counts as brought in, and when there is a
    hit that is said in one line.
    """
    try:
        if not project_root or not isinstance(start_commit, str) or not start_commit:
            raise LookupError("the run does not say where it started")
        start = copy.AtTheStart(Path(project_root), start_commit, most=credentials.MAX_SCAN_BYTES)
    except (Problem, LookupError, OSError) as error:
        scan = credentials.scan(root, only=only)
        if scan["hits"]:
            why = credentials.redact(error.message if isinstance(error, Problem) else str(error))
            say(f"The start commit could not be read to compare with ({why}), so every credential-shaped "
                "string found counts as brought in by this attempt.")
        return scan
    with start:
        return credentials.scan(root, before=start, only=only)


def already_there_in_words(scan, start_commit) -> str | None:
    """The one line that says a scan's hits already in the start commit, or None when there are none.

    A fact, never a finding: how many, in how many files, and which (a handful,
    then how many more). They take no number and nothing clears them, because
    nothing about them blocks. Everything in the line came out of a record and
    goes through the remover. A list that is not the shape the scanner writes
    says nothing: it never decided what blocks, so saying nothing loses nothing.
    """
    there = scan.get("already_there") if isinstance(scan, dict) else None
    if not isinstance(there, list) or not there or not all(
            isinstance(one, dict) and isinstance(one.get("path"), str) for one in there):
        return None
    files = list(dict.fromkeys(credentials.redact(one["path"]) for one in there))
    named = ", ".join(files[:5]) + (f" and {len(files) - 5} more" if len(files) > 5 else "")
    count, one = len(there), len(there) == 1
    commit = credentials.redact(str(start_commit or "the start commit"))
    commit = commit[:7] if re.fullmatch(r"[0-9a-f]{7,64}", commit) else commit
    return (f"{count} credential-shaped string{'' if one else 's'} {'was' if one else 'were'} already in "
            f"{commit}, unchanged, in {len(files)} "
            f"file{'' if len(files) == 1 else 's'} ({named}); {'it is' if one else 'they are'} not what this "
            f"attempt brought in, and {'it does' if one else 'they do'} not block.")


def _lines_in_words(lines: list[int]) -> str:
    """`line 12`, or `lines 12, 40 and 88`."""
    if len(lines) == 1:
        return f"line {lines[0]}"
    return "lines " + ", ".join(str(line) for line in lines[:-1]) + f" and {lines[-1]}"


def _scan(copy_dir: Path, output: str, say, session: str | None = None,
          project_root=None, start_commit: str | None = None) -> dict:
    """SAFE-4: scanned when an attempt stops. What is found is recorded and said; its value never is.

    What is scanned is what can merge (SAFE-4 as the founder reworded it,
    2026-09-29): `project_root` and `start_commit` are what the ignore rules are
    read from, by the rule `judge`'s capture uses (`what_can_merge`). A path
    those rules leave out can never merge and is deleted with the copy, so it is
    not read at all; on the MacBook trial reading it was five minutes after
    every web run. Without them, or when they cannot be read, the whole copy is.

    `session` is this run's own session id, when the harness reported one --
    the caller reads it before this is called, from the same output. A hit
    found here may equally be sitting in the harness's own session log, which
    Routemark neither reads nor cleans: when there is one, and something was
    found, that is said too, redacted, alongside where Routemark's own view of
    it is (Q-12, `routemark disk --sessions`).

    What a hit in the RESULT and a hit in the OUTPUT mean are two different
    things, and each is said as what it is (the founder, 2026-09-21). This scan
    decides nothing: the merge gate is `judge`, and `judge` reads a fresh scan of
    the tree it captured. A value that was only ever in what the harness said is
    not in that tree and can never get into it. Three cases, and the same lines
    say all of them:

    * in what can merge: said, with what is true of it -- `judge` scans what can
      merge again, and a finding it makes there holds the merge until the user
      clears it in person.
    * in both: the same, because of the FILE. The output hit is said beside it
      as the separate thing it is.
    * in the output alone: said, and said not to stop a merge by itself.

    A hit that the start commit already held, unchanged, in the same file and no
    more often, was not brought in by the attempt (SAFE-4, reworded 2026-09-23):
    it is recorded beside the others as what it is, and the lot are said in one
    line as a fact, never one by one.

    The value itself is gone from everything Routemark keeps: the run's log went
    through the redactor line by line as it arrived (`progress.Writing._wrote`),
    and a hit carries a kind and a line number and never the text that matched.
    """
    scan, of_what_can_merge = scan_what_can_merge(copy_dir, project_root, start_commit, say)
    in_the_result = list(scan["hits"])
    from_the_output = [{"path": "(the harness's output)", **hit} for hit in credentials.scan_text(output)]
    scan["hits"] += from_the_output
    where = "what can merge" if of_what_can_merge else "the attempt's copy"
    for hit in in_the_result:
        say(f"A credential may be in {where}: {hit['kind']} at {hit['path']} line {hit['line']}. "
            "`routemark judge` scans what can merge again, and a finding it makes there holds the merge "
            "until the user clears it in person.")
    already = already_there_in_words(scan, start_commit)
    if already:
        say(already)
    lines_of: dict[str, list[int]] = {}  # once per kind, with every line (b7's F39: ten lines for one kind)
    for hit in from_the_output:
        lines_of.setdefault(hit["kind"], []).append(hit["line"])
    for kind, lines in lines_of.items():
        say(f"A credential may be in what the harness said: {kind} on {_lines_in_words(lines)} of its "
            f"output. Routemark's own log of this run holds {credentials.REMOVED} where the value was.")
    if from_the_output and not in_the_result:
        say("None of that is in the result itself, so on its own it does not block a merge: "
            "`routemark judge` scans what can merge.")
    for missed in scan["unscanned"]:
        say(f"Could not scan {missed['path']} for credentials: {missed['reason']}. The scan is not complete.")
    if scan["hits"] and session:
        say(f"The harness's own session {credentials.redact(session)} may hold the same value: that is "
            "the harness's own log, not Routemark's, and Routemark never reads or clears it. "
            "`routemark disk --sessions` shows the sessions Routemark started.")
    return scan


def _the_stop_by_hand(earlier: dict | None) -> tuple[str, dict] | None:
    """Which fact on the record says a person stopped this run, and that fact; None when none does (DELEG-8).

    There are two ways a person stops a run, and both are a stop by hand.
    `routemark stop` writes `stopped` (whose stop, when, the signal). A Ctrl-C
    or a `kill` at the `routemark delegate` in front of them is recorded by the
    delegate itself as `interrupted` (when, and the signal's name), written only
    after the harness has exited; a `routemark stop` leaves that too, because it
    signals the delegate. Where both are there, `stopped` is the one named: it
    says whose stop it was. Nothing is guessed: the fact is what the record holds.

    Under Prime, `interrupted` means the same thing to a continuation -- the
    person's stop reached the Prime client Routemark started, and the client
    ended -- but not that Prime's work ended: that is done by a worker of the
    user's own background service, which outlives the run. The worker went with
    the client when that was measured (`harnesses/prime.py`); Routemark does
    not check it each time (R1-A-7, parked).
    """
    for key in ("stopped", "interrupted"):
        fact = (earlier or {}).get(key)
        if isinstance(fact, dict):
            return key, fact
    return None


def _the_question_it_asked(earlier: dict | None) -> dict | None:
    """The question this run's delegate asked that a continuation is carried on for: {at, question},
    with `answered_at` when it was answered while the run went; None when there is none (OBS-4).

    Either way a delegate asks is one: through its ask folder (`questions`,
    recorded when its harness had gone), or through its harness's own events
    (`asked`, OBS-4's reading of a permission the harness answered no to, which
    ends an unattended run, so it is never answered). A question nobody
    answered is named first, the last of them, and the ask folder's before the
    harness's: it is the delegate's own question, in its own words.

    Where every question was answered while the run went, the last of those is
    the one, with when it was answered (the founder's "3 - A" of 2026-10-09).
    Until then such a run was closed to an instruction: the delegate had its
    answer and carried on, it was said, and the run needed a review like any
    other. A real run that day showed otherwise (20261009T103555-de7faf): a
    delegate waits for its answer about 100 seconds, once or twice, and an
    answer written after that is never read, so the same answer has to be able
    to go back as the instruction of a continuation, without a `fail` review
    made only to carry it. Whether the delegate read its answer is not on any
    record, so nothing here says it did or did not. An answered question is
    the reason only where nothing else is: a run a person stopped, or one with
    a review that found something, is carried on with an instruction for that,
    as it always was, and the delegate is not told that an instruction which
    changes its course is the answer to a question it had answered.

    Nothing is guessed: the fact is what the record holds, and a question asked
    only in a delegate's last words is never one (Routemark never reads a
    question out of what a model wrote).
    """
    for key in ("questions", "asked"):
        told = [one for one in (earlier or {}).get(key) or [] if isinstance(one, dict)
                and "answered_at" not in one]
        if told:
            return {"at": told[-1].get("at"), "question": told[-1].get("question")}
    review = (earlier or {}).get("review")
    if _the_stop_by_hand(earlier) is not None or (
            isinstance(review, dict) and review.get("verdict") in SENDS_SOMETHING_BACK):
        return None
    answered = [one for one in (earlier or {}).get("questions") or [] if isinstance(one, dict)
                and "answered_at" in one]
    if answered:
        return {"at": answered[-1].get("at"), "question": answered[-1].get("question"),
                "answered_at": answered[-1].get("answered_at")}
    return None


# DELEG-8's second reason is given only to a result that could merge as it stands: the verdicts the
# merge itself lets through (MERGE-2), on the tree that was judged.
WOULD_MERGE = ("pass", "pass-with-findings")


def _the_branch_moved(run_id: str | None, earlier: dict | None) -> dict | None:
    """Where the branch a result that could merge started from has moved to since, or None (DELEG-8).

    The second of DELEG-8's stated reasons, "the branch moved, bring the work up
    to date". It is given only to a result that could merge as it stands: it
    was judged, and the Controller's review of that exact tree is `pass` or
    `pass-with-findings`. A `fail` goes back with its findings, as it always has.

    The branch is the record's `target_branch`, and where it is now is read from
    the REAL repository with Routemark's own git, by the same two readings the
    merge makes (MERGE-1). None when it is still at the run's start commit, when
    the run names no branch, and when the branch is gone or cannot be read:
    there is then no tip to bring the work up to date on, and nothing is
    guessed. The answer is two commit ids, and nothing anybody typed.
    """
    from . import merge  # merge imports this module: asked for here, where the cycle cannot close

    earlier = earlier or {}
    judgement, review, start = earlier.get("judgement"), earlier.get("review"), earlier.get("start_commit")
    if not (isinstance(judgement, dict) and isinstance(review, dict) and review.get("verdict") in WOULD_MERGE
            and review.get("tree") == judgement.get("tree") and isinstance(start, str)
            and isinstance(earlier.get("project"), str)):
        return None
    try:
        at = merge._where_the_branch_is(Path(earlier["project"]), merge._the_branch(earlier, str(run_id)))
    except Problem:
        return None
    return {"from": start, "to": at} if at and at != start else None


# How many commits of what landed a delegate is told of, and twice as many paths.
LANDED_MOST = 20


def _what_landed(project_root, start: str, to: str) -> dict:
    """What landed on a branch between `start` and `to`: commit subjects, and the paths that differ.

    Read out of the REAL repository with Routemark's own git, which reads it and
    writes nothing (plumbing only, so no pager, no signature check and no
    external diff the repository names is run). The commits are those `to` has
    and `start` has not, newest first; the paths are those whose contents differ
    between the two. Both are capped, with how many more there were, because
    this is read to a delegate and a long history would crowd out its task.
    Nothing here is redacted: `catch_up_prompt` says it, and redacts every string.
    """
    root = Path(project_root)
    commits = copy.said(copy.git(["rev-list", "--no-commit-header", "--format=%h %s", f"--max-count={LANDED_MOST}",
                                  to, f"^{start}"], cwd=root)).splitlines()
    counted = int(copy.said(copy.git(["rev-list", "--count", to, f"^{start}"], cwd=root)) or 0)
    paths = [os.fsdecode(path) for path in copy.git(["diff-tree", "-r", "-z", "--name-only", "--no-renames",
                                                     start, to], cwd=root).stdout.split(b"\0") if path]
    return {"commits": commits, "more_commits": max(counted - len(commits), 0),
            "paths": paths[:LANDED_MOST * 2], "more_paths": max(len(paths) - LANDED_MOST * 2, 0)}


def catch_up_prompt(contract: dict, moved: dict, landed: dict, branch, *, fresh: bool,
                    instruction: str | None = None, review: dict | None = None,
                    changed: list[str] | None = None, fenced: bool = False, adapter=None,
                    in_the_copy: bool = False) -> str:
    """What an attempt carried on because its branch moved is given (DELEG-8's second reason).

    In this order: that the branch it started from moved from one commit to
    another while it worked; what landed (`_what_landed`: the commits' subjects
    and the paths they changed); how to bring its work up to date on top of
    that; then the Controller's instruction, when one went with it; then the
    review's findings, when the review had any, exactly as `findings_prompt`
    words them; then what the last attempt changed, when this copy is a fresh
    one; then the task for reference.

    `fresh` is a copy made from where the branch is now, which already holds
    what landed and not the last attempt's work. Otherwise the copy holds that
    work and the commit the branch moved to has been brought into it as
    `copy.MOVED_TO`: the chain's own copy, or a fresh one that starts with the
    judged result (`in_the_copy`, said with `changed`). Every string goes
    through the redactor: the commits, the
    paths and the branch come out of the user's repository, the findings and
    the paths changed out of a record, and the instruction is text a person typed.
    """
    said_branch = (credentials.redact(branch.removeprefix("refs/heads/")) if isinstance(branch, str)
                   else "the branch")
    start, to = credentials.redact(str(moved["from"])), credentials.redact(str(moved["to"]))
    parts = [f"The branch you started from, {said_branch}, moved while you worked: from {start} to {to}. "
             "Your work has to be brought up to date on top of it before it can merge."]
    what = ["What landed on it:"] + [f"- {credentials.redact(line)}" for line in landed["commits"]]
    if landed["more_commits"]:
        what.append(f"- and {landed['more_commits']} more commit(s)")
    if landed["paths"]:
        what.append("The paths it changed: " + ", ".join(credentials.redact(path) for path in landed["paths"])
                    + (f", and {landed['more_paths']} more" if landed["more_paths"] else "") + ".")
    parts.append("\n".join(what))
    if fresh:
        parts.append(f"This copy was made from {to}, so it already holds what landed, and the work of your "
                     "last attempt is not in it. Do that work again on top of it, keeping to what landed, "
                     "and run the checks.")
    else:
        parts.append(f"{to} is in this copy as {copy.MOVED_TO}. Bring your work up to date on top of it: "
                     "commit your own work in this copy first (git add -A, then git commit), then rebase it "
                     f"onto {copy.MOVED_TO} (git rebase {copy.MOVED_TO}), or merge that in. Resolve any "
                     "conflict so that what landed and what you did both keep their intent, finishing the "
                     "rebase with git -c core.editor=true rebase --continue (there is no editor here, so a "
                     "bare git rebase --continue fails), and run the checks again.")
    if instruction:
        parts += ["What to do now, as well:", credentials.redact(instruction)]
    if review is not None:
        parts.extend(_what_the_review_found(review))
    if changed:
        parts.append(_what_the_last_attempt_changed(changed, in_the_copy))
    parts.append("The task, for reference:\n" + prompt(contract, fenced, adapter=adapter))
    return "\n\n".join(parts)


def _the_reason_to_carry_on(run_id: str | None, earlier: dict | None, instruction: dict | None,
                            budget: int | None = None) -> dict | None:
    """What makes this attempt a continuation of `earlier`, or a Problem saying there is nothing (DELEG-8).

    A run that was HELD at its budget (DELEG-11) is carried on with a budget (`--budget`, read
    against this attempt's own log from zero: the founder's 8 A) or stopped with a reason, and
    nothing else: given `--after` without `--budget` it is told so in one line, with both commands.
    With a budget the answer records the hold as the run keeps it and the new budget,
    `{"held": ..., "budget": M}`, the review's verdict when it found something, the branch when
    it moved, and an instruction when one goes with it; the delegate needs no instruction to go
    on, and is told it was held and may.

    A continuation carries either review findings or a stated reason. Findings
    are on the earlier run's review, which the new run's `after` already names,
    so a findings continuation with no instruction records nothing new and the
    answer is None. A run a person stopped (`_the_stop_by_hand`: `routemark
    stop`, or a Ctrl-C at the delegate) has no review of its own making, and is
    carried on with the Controller's new instruction. An instruction may go
    with a review's findings too, stopped or not: the delegate is then given the
    instruction first and the findings after it. Whenever there is an
    instruction, the answer is the fact the new run records: the instruction,
    and what made the run one to carry on -- the stop, whichever fact holds it,
    and the review's verdict when it found something -- all redacted. The
    instruction is kept whole, and the file's cap bounds it.

    The other stated reason is the branch having moved under a result that
    could merge as it stands (`_the_branch_moved`). It needs no instruction,
    and one may go with it. The answer is then `branch_moved`, where from and
    where to, with the review's verdict when that review found something and
    the instruction when there is one.

    A run whose delegate ASKED (`_the_question_it_asked`: through its ask folder,
    or through its harness's own events, OBS-4) is carried on the same way, the
    instruction being the Controller's answer, and the fact records when it
    asked. That is what lets an answer reach a run that ended after asking
    without a review of a tree nobody read. It is so whether or not the
    question was answered while the run went (the founder, 2026-10-09: an
    answer written after the delegate stopped waiting is never read): the
    fact then also records when it was answered, `answered_at`, the key the
    question itself carries on the run, and without `--instruction` such a
    run is told what an unanswered one is told.

    Every way there is no reason ends at the one `raise` below, so the answer
    before the lock and under it is the same answer: neither a review that
    found something, nor a stop by hand, nor a branch that moved, nor a
    question its delegate asked, nor a hold; a stop or a question with no
    review and no instruction (the exact command is printed); a held run with
    no budget; an instruction with no run to carry on, which `run` asks with
    `earlier` None; an instruction that cannot be read.
    """
    stop = _the_stop_by_hand(earlier)
    held = (earlier or {}).get("held")
    held = held if isinstance(held, dict) else None  # DELEG-11: the run was held at its budget
    asked = _the_question_it_asked(earlier)  # OBS-4: a delegate that asked is carried on with the answer
    review = (earlier or {}).get("review")
    review = review if isinstance(review, dict) and review.get("verdict") in SENDS_SOMETHING_BACK else None
    moved = _the_branch_moved(run_id, earlier)  # DELEG-8's other reason: the branch moved, catch up
    project_dir = (earlier or {}).get("project")
    known = isinstance(project_dir, str) and bool(project_dir)
    # A value only the Controller can choose is a named blank in double quotes, said beside the
    # command (the founder's decision 2 of 2026-10-03, evening); what Routemark knows is filled in.
    project_dir = shlex.quote(credentials.redact(project_dir)) if known else '"$PROJECT_FOLDER"'
    carry_on = f"routemark delegate --project {project_dir} --after {run_id}"
    # Each carry-on printed below is followed by the same without its session, where its size is known
    # (DELEG-8, MEAS-9: `progress.without_its_session_said`, the one place that line is worded).
    answering = f'{carry_on} --instruction "$ANSWER_FILE"'
    instructing = f'{carry_on} --instruction "$INSTRUCTION_FILE"'
    folder = "" if known else " and $PROJECT_FOLDER for the project's folder"
    each = "goes in place of the variable" if known else "each goes in place of its variable"
    if earlier is None and instruction is not None:
        why = ("An instruction carries on an earlier run, and this attempt names no run to carry on.",
               "Give --after with that run's id, or leave --instruction out to start a new task.")
    elif held is not None and budget is None:
        # DELEG-11: one line, both ways on. No instruction is asked for: the delegate needs none.
        why = (f"Run {run_id} was {progress.hold_said(held, (earlier or {}).get('harness'))} A held run is "
               "carried on with a budget or stopped with a reason.",
               " ".join(progress.hold_next_said(run_id, (earlier or {}).get("project"), earlier)))
    elif held is not None and (instruction is None or "text" in instruction):
        because = {"held": credentials.redact_all_said(held), "budget": budget}
        if moved is not None:
            because["branch_moved"] = moved
        if review is not None:
            because["review"] = {"verdict": credentials.redact(str(review.get("verdict")))}
        if instruction is not None:
            because["instruction"] = credentials.redact(instruction["text"])
        return because
    elif moved is not None and (instruction is None or "text" in instruction):
        # The branch moved under a result that could merge: the new run records where from and where
        # to, the review's verdict when it found something, and the instruction when one went with it.
        because = {"branch_moved": moved}
        if review is not None:
            because["review"] = {"verdict": credentials.redact(str(review.get("verdict")))}
        if instruction is not None:
            because["instruction"] = credentials.redact(instruction["text"])
        return because
    elif review is None and stop is None and moved is None and asked is None and held is None:
        why = (f"Run {run_id} has no review that found anything, and was not stopped by hand, so there is "
               "nothing to send back to a delegate.",
               f"Capture and review it first (`routemark judge --run {run_id}`, then `routemark verdict "
               f'--run {run_id} fail --harness "$REVIEWER_HARNESS" --model "$REVIEWER_MODEL" --tree '
               '"$JUDGED_TREE" --blocking "$WHAT_BLOCKS"`). $REVIEWER_HARNESS and $REVIEWER_MODEL stand for '
               "the harness your review ran in and the model that reviewed, $JUDGED_TREE for the tree `judge` "
               "reports and $WHAT_BLOCKS for what blocks the result, and each goes in place of its variable. "
               "A second attempt is the findings; without them it is only the same task again.")
    elif instruction is None and review is None and stop is None:
        why = (f"Run {run_id}'s delegate asked something at {credentials.redact(str(asked.get('at')))} "
               "(`routemark progress` shows it), and a run whose delegate asked is carried on with the "
               "Controller's answer.",
               f"Write your answer in a file and give it: `{answering}`."
               f"{progress.and_without_its_session(earlier, answering)} "
               f"$ANSWER_FILE stands for that file{folder}, and {each}. Never record a review of a tree "
               "nobody read to get an answer through: that review counts in the reviewer table and can open "
               "the merge.")
    elif instruction is None:
        if review is not None:
            return None
        _, stopped = stop
        why = (f"Run {run_id} {_how_it_was_stopped(stopped)}, and a run stopped that way is carried on "
               "with the Controller's new instruction.",
               f"Write the new instruction in a file and give it: `{instructing}`."
               f"{progress.and_without_its_session(earlier, instructing)} "
               f"$INSTRUCTION_FILE stands for that file{folder}, and {each}. Never record a review of a tree "
               "nobody read to get it through: that review counts in the reviewer table and can open the merge.")
    elif "text" not in instruction:
        cap = f"(not a link, at most {INSTRUCTION_CAP // 1024} KiB)"
        said = f"The instruction {credentials.redact(instruction['path'])} cannot be used: {instruction['fault']}."
        if instruction.get("not_a_plain_file"):
            # A link or a directory is the same fault every time it is given: the retry names a file of
            # its own, the named blank, never the path typed.
            why = (said, f"Write the new instruction as plain text in a file of its own {cap}, and give it: "
                         f"`{instructing}`.{progress.and_without_its_session(earlier, instructing)} "
                         f"$INSTRUCTION_FILE stands for that file{folder}, and {each}.")
        else:
            # The file typed is the one the retry rewrites, so the exact command names it.
            retyped = f"{carry_on} --instruction {shlex.quote(credentials.redact(instruction['path']))}"
            why = (said, f"Write the new instruction as plain text in that file, a plain file of its own {cap}, "
                         f"and give it again: `{retyped}`.{progress.and_without_its_session(earlier, retyped)}"
                         + ("" if known else " $PROJECT_FOLDER stands for the project's folder, and goes in "
                                             "place of the variable."))
    else:
        because: dict = {}
        if stop is not None:
            key, stopped = stop
            because[key] = {"at": credentials.redact(str(stopped.get("at"))),
                            "by": credentials.redact(str(stopped.get("by")))}
            if isinstance(stopped.get("terminal"), bool):
                because[key]["terminal"] = stopped["terminal"]  # decision A: a person's stop or a tool's signal
        if review is not None:
            because["review"] = {"verdict": credentials.redact(str(review.get("verdict")))}
        if asked is not None:
            because["asked"] = {"at": credentials.redact(str(asked.get("at")))}
            if "answered_at" in asked:  # answered while the run went: a fact with its time, as on the run
                because["asked"]["answered_at"] = credentials.redact(str(asked["answered_at"]))
        because["instruction"] = credentials.redact(instruction["text"])
        return because
    raise Problem(*why)


def _the_attempt_to_carry_on_from(run_id: str, chosen, judge, instruction: dict | None = None,
                                  budget: int | None = None) -> tuple[Path, dict]:
    """The attempt this one continues: it exists, it has a reason to go on, and it is still in flight.

    The reason is a review that found something or, with `instruction`, a stop
    by hand (`_the_reason_to_carry_on`). It is asked after the run is known to
    be still in flight, so a run that merged or was abandoned is told so
    whatever reason is given.

    `run_id` is the id the user gave, already checked to be one. Nothing below
    takes an id out of the record it reads: a record is a file a delegate on an
    open project can reach, and one that claims to be another run would
    otherwise move that run's private copy out from under it (U1).
    """
    where, earlier = judge._read(run_id)
    measure.not_a_delegation(run_id, earlier, "carry on")
    if "copy" not in earlier or not earlier.get("start_commit"):
        raise Problem(
            f"Run {run_id} never handed anything to a delegate, so there is no attempt to carry on.",
            "Look at what its record says went wrong, fix that, and delegate the task again.",
        )
    if "merge" in earlier:
        raise Problem(
            f"Run {run_id} merged already, as {earlier['merge']['commit']}, so it is not being worked on.",
            "Delegate the next piece of work as a new attempt, without --after.",
        )
    if "abandoned" in earlier:
        raise Problem(
            f"Run {run_id} was abandoned at {earlier['abandoned']['at']}, and its working area with it.",
            "Delegate the task again as a new attempt, without --after.",
        )
    if earlier.get("resumed_as") and not judge.gave_its_work_back(earlier["resumed_as"]):
        later = credentials.redact(str(earlier["resumed_as"]))
        raise Problem(
            f"Run {run_id} is already being carried on by run {later}, which is working in the chain's "
            "private copy and holds its delegate session.",
            f"Continue from that one instead: give `--after {later}` in place of `--after {run_id}`. If it will not "
            f"go anywhere, abandon it first (`routemark abandon --run {later}`) and this run can be "
            "carried on again.",
        )
    here, there = str(Path(chosen.root).resolve()), earlier.get("project")
    if here != there:
        raise Problem(
            f"Run {run_id} was an attempt on {there}, not on {here}, so its findings are not about this "
            "project.",
            f"Give --project {there} to carry it on, or leave --after out to start here afresh.",
        )
    _the_reason_to_carry_on(run_id, earlier, instruction, budget)
    return where, earlier


def _can_continue_a_session(adapter) -> bool:
    """SETUP-3: a harness that cannot continue a session says so by not taking the argument."""
    return "session" in inspect.signature(adapter.command).parameters


def the_level_asked(adapter, effort: str | None, said_harness: str) -> dict:
    """What `command()` is given of a level (DELEG-4): nothing when none was asked, else the level as typed.

    Passed only when one was given, so an adapter whose `command` does not take the argument still
    runs with no level, exactly as before. A level asked of such an adapter is a Problem, loud and
    retryable, raised before anything is kept: its skill does not say where that harness takes one
    yet. Never a check of the level itself: Routemark names no levels, and the harness or its
    provider accepts, changes or refuses one, which is then stated with the run's other facts.
    """
    if effort is None:
        return {}
    if "effort" not in inspect.signature(adapter.command).parameters:
        raise Problem(f"Routemark's skill for {said_harness} does not pass an effort level to it yet, so "
                      f"`--effort {credentials.redact(str(effort))}` cannot reach it. Nothing was started.",
                      f"Run {the_same_command(without='--effort')}: {said_harness} then uses the level its "
                      "own settings give.")
    return {"effort": effort}


def _why_a_fresh_copy(earlier_id: str, earlier: dict, adapter, harness: str,
                      where: Path | None, fenced: bool | None = None, in_a_box: bool = False,
                      new_session: bool = False) -> str | None:
    """Why this attempt cannot carry the last one's session on, or None when it can (DELEG-8).

    With `new_session` (`delegate --after RUN --new-session`, the founder's A of 2026-10-13) the
    question is only whether this attempt can work in the chain's copy: no session goes on, so
    none need be kept and the harness need not be able to continue one. The copy, the harness
    and the sandbox are asked as they always are.

    `where` is `judge.where_the_copy_is` for the earlier run: the chain's copy
    when that run still has one, and None when it has not -- because it is
    gone, because a link stands in its place, or because a later attempt is
    already working in it.

    `fenced` is whether the project is sandboxed NOW, and `in_a_box` whether the
    chain's copy was laid out for a sandbox. A chain's copy is laid out for one
    or the other from its first attempt (SAFE-1): a copy made while the
    project was open has no write root around it to run a sandbox in, and a
    session begun inside a sandbox is kept in that sandbox's private home,
    where a harness started outside it will not find it.
    """
    session = earlier.get("session")
    if not new_session and (not isinstance(session, str) or not session.strip()):
        return f"run {earlier_id} kept no session id to continue"
    if harness != earlier.get("harness"):
        return (f"this attempt goes to {harness} and run {earlier_id} went to "
                f"{earlier.get('harness')}, which is a different delegate's memory")
    if not new_session and not _can_continue_a_session(adapter):
        return f"{harness} cannot continue a session"
    if where is None:
        return f"the private copy run {earlier_id} worked in is no longer there"
    if fenced is not None and fenced != in_a_box:
        return (f"this project is sandboxed now, and run {earlier_id} worked in a copy made while it was "
                "open, which has no sandbox around it to run in" if fenced else
                f"this project is open now, and run {earlier_id} ran inside a sandbox, where its delegate "
                "session is kept")
    return None


def _a_fresh_copy_of_the_judged_result(earlier_id: str, earlier: dict, project_root: Path, destination: Path,
                                       moved: dict | None, judge) -> dict | None:
    """A fresh copy that starts with what run `earlier_id` was last judged as, or None when it cannot (DELEG-8).

    The founder's answer of 2026-10-07: "the fresh copy starts with the judged
    result's files in it, as the last attempt left them." It is made to hold
    what the chain's own copy would: made from the commit the earlier run
    started from, the judged tree written over it out of that run's own store
    (`copy.lay_over`), nothing committed, and handed back with the start commit
    and the branch a carried-on copy is handed back with. So the next judgement
    reads the whole result against the same start: a credential the last
    attempt brought in is found again as brought in, and a merge after the
    branch has moved is DELEG-3's, as for any chain. With `moved`, the commit
    the branch moved to is brought in exactly as it is into the chain's copy.

    The tree's id and the start commit come out of a record, so each is checked
    to be an id before git is handed it. The store is derived from the state
    home and the run's id, never from the record, and a link standing where it
    should be is not it.

    None is never a stop. A run that was never judged, a store or a start commit
    that can no longer be read, a result that could not be written out: each
    leaves nothing of this behind, and the attempt goes ahead as it did before
    there was this, in a copy without that work, and is told so.
    """
    judgement, start = earlier.get("judgement"), earlier.get("start_commit")
    tree = judgement.get("tree") if isinstance(judgement, dict) else None
    store = judge.the_working_area() / (earlier_id + judge.OBJECTS)
    if (not all(isinstance(one, str) and judge._A_COMMIT.fullmatch(one) for one in (tree, start))
            or store.is_symlink() or not store.is_dir()):
        return None
    try:
        made = copy.make(project_root, destination, at=start)
    except Problem:
        return None  # nothing of it is left: `make` takes back a copy it could not finish
    try:
        copy.lay_over(made["copy"], store, tree)
        if moved is not None:
            copy.bring_in_where_the_branch_moved(project_root, made["copy"], start, moved["to"])
    except (Problem, OSError):
        shutil.rmtree(made["copy"], ignore_errors=True)  # this call's own, and half written: never handed over
        return None
    return {**made, "start_commit": moved["to"] if moved else start, "target_branch": earlier.get("target_branch")}


def _the_same_copy_or_a_fresh_one(earlier_id: str, adapter, harness: str, run_id: str, work: Path,
                                  chosen, say, judge, fence=None, instruction: dict | None = None,
                                  moved: dict | None = None, budget: int | None = None,
                                  new_session: bool = False) -> tuple[dict, str | None, dict, str, object, bool, bool]:
    """DELEG-8: carry on in the copy the chain has worked in, or say plainly why we cannot.

    Returns what `copy.make` would have returned, the session to continue or
    None, the earlier run's record as it was read here, the id whose
    directory holds the copy this attempt will work in, the checked
    sandbox it will run in (None on an open project), whether the copy holds
    the last attempt's work for a delegate that does not remember it (a fresh
    copy that starts with the earlier run's judged result,
    `_a_fresh_copy_of_the_judged_result`, or the chain's own copy with a new
    session), and whether this attempt starts a new session in the chain's
    copy because it was asked to.

    `new_session` is the Controller's ask (`--new-session`, the founder's A of
    2026-10-13): the chain's copy is taken over exactly as for a resumed
    session, and no session is handed back, so the harness starts a new one
    there. Where the chain's copy cannot be used, the fresh copy is made as
    always and says why.

    `fence` is given on a sandboxed project only: `fence(chain id, whether the
    chain is new)` lays that chain's one writable place out and checks the
    sandbox (`_fenced_in`). A chain carried on keeps the first attempt's write
    root, copy and private home, because the harness keeps its session in that
    private home (measured, docs/sandbox-launch-measurements-2026-09-21.md).

    `moved` is DELEG-8's second reason, when it is the one: the branch moved
    from the earlier run's start commit to another, and this attempt starts
    from that other. In the chain's copy the commit it moved to is brought in
    first (`copy.bring_in_where_the_branch_moved`), and so it is in a fresh
    copy that starts with the judged result; a fresh copy without that result
    is made from it. Either way, what this attempt is judged against is where
    the branch is.

    The earlier run is read and checked AGAIN inside its own lock. Everything
    decided before the lock -- that it has not merged, not been abandoned, not
    already been carried on, and still has a reason to go on, the same one for
    the same `instruction` -- may have stopped being true while this attempt
    waited for it. Without this, two attempts told to carry the same run on
    would both go ahead, the second quietly paying for a fresh copy instead of
    being told that the first took the work.

    Nothing is renamed. The chain's copy keeps the first attempt's id and its
    path, because a harness session cannot be continued anywhere else, and this
    attempt records that id as its own `copy_of`. What the earlier run's lock
    is still for is this: writing `resumed_as` on it is a read-modify-write of
    its record, and it is the one token that makes a take-over exclusive.
    That write happens BEFORE this attempt claims the copy in its own record,
    so at no moment do two runs both claim it.
    """
    with judge._locked(earlier_id, say):
        _, earlier = _the_attempt_to_carry_on_from(earlier_id, chosen, judge, instruction, budget)
        # What the delegate is given, for both lines below: a held run carried on with no instruction
        # has no findings, only its own work (DELEG-11; his yes of 2026-10-13 to triage 1).
        given = ("what landed" if moved else "the new instruction" if instruction
                 else "its own work so far" if isinstance(earlier.get("held"), dict) else "the findings")
        where = judge.where_the_copy_is(earlier_id, earlier)
        # `where` is there, so this does not raise: the same question was just answered.
        chain = judge.a_copy_of_its_own(earlier_id, earlier) if where is not None else None
        why = _why_a_fresh_copy(earlier_id, earlier, adapter, harness, where, fence is not None,
                                where is not None and where.parent == judge.the_box_of(chain), new_session)
        if why is None:
            # SAFE-2, SAFE-3: checked BEFORE the earlier run is told anything, so an attempt the
            # sandbox refuses leaves that run exactly as it was, still there to be carried on.
            fenced_in = fence(chain, False) if fence else None
            if moved is not None:
                # DELEG-8: before the earlier run is told anything too, for the same reason.
                copy.bring_in_where_the_branch_moved(chosen.root, where, earlier["start_commit"], moved["to"])
                say(f"The branch run {earlier_id} started from moved to {moved['to']} while it was worked "
                    f"on. That commit is brought into the chain's private copy as {copy.MOVED_TO}, for "
                    "the delegate to bring its work up to date on.")
            record_dir, kept = judge._read(earlier_id)
            kept["resumed_as"] = run_id
            judge._write(record_dir, kept)
            if new_session:
                say(f"Carrying run {earlier_id} on in a new session, in the chain's private copy at {where}, "
                    f"as asked. The delegate is given {given} and what the last attempt changed, and reads "
                    "the task again.")
            else:
                # The session id comes out of a record and is about to be printed.
                say(f"Continuing run {earlier_id}'s session "
                    f"{credentials.redact(earlier['session'].strip())} in the chain's private copy at "
                    f"{where}, which is where that session began and so the only place it can go on. The "
                    "delegate keeps what it has already read; every step of this attempt sends all of that "
                    "again (DELEG-8).")
            return ({"copy": where.resolve(), "start_commit": moved["to"] if moved else earlier["start_commit"],
                     "target_branch": earlier.get("target_branch")},
                    None if new_session else earlier["session"].strip(), earlier, chain, fenced_in,
                    new_session, new_session)
    after = getattr(fence, "after_the_copy", False)  # an image chain's: checked on the copy once it is made
    fenced_in = fence(run_id, True) if fence and not after else None
    if after:
        judge.the_box_of(run_id).parent.mkdir(exist_ok=True)
        judge.the_box_of(run_id).mkdir(exist_ok=True)
    destination = judge.the_box_of(run_id) / judge.COPY if fence else work / run_id
    made = _a_fresh_copy_of_the_judged_result(earlier_id, earlier, chosen.root, destination, moved, judge)
    holds = made is not None
    if holds:
        made_from = f"the commit run {earlier_id} started from"
    elif moved is None:
        made_from = "the project's current HEAD"
        made = copy.make(chosen.root, destination)
    else:
        # Made from where the branch is now, and still onto the branch the chain started from (MERGE-1).
        made_from = f"{moved['to']}, where the branch is now"
        made = {**copy.make(chosen.root, destination, at=moved["to"]), "target_branch": earlier.get("target_branch")}
    if after:
        fenced_in = fence(run_id, True)  # SAFE-2: the container checked on the copy it will work in (3 A)
    # Said once the copy is made, so that what it says of the copy is what the copy holds.
    say(f"A fresh private copy of {made_from}, because {why}. "
        + ("It starts with the files of that run's judged result in it, as the last attempt left them. "
           if holds else "")
        + f"A fresh attempt costs more: the delegate is given {given} and what the last attempt changed, and "
        "pays again to learn the rest of the task.")
    if holds and moved is not None:
        say(f"The branch run {earlier_id} started from moved to {moved['to']} while it was worked on. That "
            f"commit is brought into the fresh private copy as {copy.MOVED_TO}, for the delegate to bring its "
            "work up to date on.")
    return made, None, earlier, run_id, fenced_in, holds, False


def _the_name_inside(found: dict | None) -> str | None:
    """The harness's name inside an image: the name its executable has here, the one `image.Image.argv` starts."""
    executable = (found or {}).get("executable")
    return os.path.basename(executable) if isinstance(executable, str) and executable else None


def _the_image_chains_fence(record_dir: Path, reach: dict, judge, reads, via, because, resolved, chosen,
                            held: dict, harness: str | None = None, said: str | None = None, keys_named=None,
                            without_typed=None):
    """`fence(chain id, whether the chain is new)` for an image chain carried on (ROU-200): `_imaged_in`, called
    by `_the_same_copy_or_a_fresh_one` once the copy it checks is there (`after_the_copy`)."""
    def fence(chain, new):
        return _imaged_in(chain, new, record_dir, reach, judge, reads, via, because, resolved, chosen, held,
                          harness=harness, said=said, keys_named=keys_named, without_typed=without_typed)

    fence.after_the_copy = True
    return fence


def _the_session_carried_on_said(earlier: dict) -> list[str]:
    """MEAS-9: the size of the session an attempt carries on, in one sentence, or nothing at all.

    Said straight after the sentence that announces the continuation and before the harness starts
    (the founder, 2026-10-11). The sentence and its number are `progress.used_said`'s, the one place
    it is worded: what the EARLIER attempt's harness reported its last step was sent. Off that
    attempt's record, as it was read under its lock, and off nothing else. Where the record has no
    size (it was written before the adapters read the pair) nothing is said: its kept log is NOT
    read to find one. It was, as first built, and the founder took that out ("A", 2026-10-11, to
    Codex's finding): a log is a path anything can stand at, the read of it has no bound, and here
    it would come before a harness starts, so a pipe left in a log's place held `delegate --after`
    for good. The attempt this one starts says the size at its own end.

    An alert and never a point of failure: whatever goes wrong here, nothing is said and nothing is
    raised. By the time this is asked the earlier run has been told this attempt carries it on, so
    a failure let out of here would leave a chain claimed by an attempt that never started.
    """
    try:
        return list(progress.used_said(earlier, carried_on=True))
    except Exception:  # noqa: BLE001 -- an alert, never a point of failure: anything at all is "left out"
        return []


def _what_a_sandboxed_harness_must_reach(adapter, said_harness: str, chosen,
                                        because: str | None = None) -> tuple[dict | None, dict | None]:
    """The harness as this machine has it, and what its adapter says it must reach from inside (SAFE-1).

    Asked BEFORE anything is kept: an adapter with no answer is known before there is a state
    home, a record or a copy to take back. It is loud and retryable, not a stop: the task can go
    to another harness this minute, and no guarantee is at risk from a harness that never starts.
    A harness that is not on this machine at all is not this function's to say: that is the same
    fact it is on an open project (`harness_not_found`). `because`, when a floor raised this run (TEAM-5,
    `_raised_by_a_floor`), takes the place of the sentence that offers to make the project open: the
    project's file does not lower a floor.
    """
    asks = getattr(adapter, "inside_a_sandbox", None)
    found = adapter.look() if asks else None
    if asks and found is None:
        return None, None
    reach = asks(found["executable"]) if asks else None
    # The same answer is asked for an image project's container (ROU-200), and the words name the fence it is on.
    on, inside, fence, can = (("an image project", "a container", "the container", "in a container")
                              if getattr(chosen, "containment", None) == "image" else
                              ("a sandboxed project", "a sandbox", "the sandbox", "sandboxed"))
    if reach is None:
        # What the harness's own commands printed, in shape, and the one the user can run to see it
        # (ROU-181: a stop says which command ran, what it printed, what was needed and the way through).
        unread = getattr(adapter, "no_sandbox_answer", None) if asks else None
        said, command = unread(found["executable"]) if unread else (None, None)
        raise Problem(
            f"{said_harness} cannot run on {on} yet: "
            + (f"{said}, because" if said else
               ("its own commands did not say where it keeps its login and its settings" if asks
                else f"Routemark's skill for it does not yet say what it must reach from inside {inside}")
               + ", and")
            + f" inside {inside} it has a private home, so it would start logged out or not at all. "
            "Nothing was started.",
            # Opening a sandboxed project changes its policy, which waits for the user in every mode (the
            # charter's list; the founder, 2026-10-07). A Controller is told to do what Routemark prints,
            # so this says whose decision it is rather than telling its reader to set it.
            (f"Run `{command}` yourself, in your own terminal, and read what it says. If it names those "
             f"directories, run {the_same_command()}. " if command else "")
            + f"Give this task to a harness that can run {can} (`routemark discover` says what is on this "
            'machine, and marks a harness that cannot "open projects only").'
            + (f" {because}" if because else
               f" Or, if this work does not need {fence}, the project can be made open: that changes "
               "the project's policy, so it is the user's own decision, in every mode a Controller works in. It "
               f'is done by setting containment = "open" in {chosen.root / project.FILE}, and it means an open '
               "delegate can see what the user can see, their files and their network alike."),
        )
    return found, reach


# --- the proxy for API keys: SETUP-2's one exception, on a sandboxed project (ROU-186) ------------------------
#
# The founder's words (SETUP-2 as reworded, 2026-10-19): "on a sandboxed project, Routemark's proxy reads an API
# key the user exported and puts it on a delegate's request as the request leaves, only when the request goes
# to that key's own provider, so the key never enters the sandbox." His design answers: 1 A, the address
# written into the models file in the delegate's PRIVATE home, the address only, rewritten for each attempt;
# 2 A, the providers the harness's adapter covers, any other as today and one line says so; 3 A, every other
# key left as today and the same line says so. Anything else goes exactly as today: never a stop.

KEY_STAYS_OUTSIDE = ("Your {variable} stays outside the sandbox: Routemark's proxy, on this machine, puts it on the "
                     "delegate's requests to {host} as they leave, and the delegate is given a stand-in that works "
                     "only for this run. Any other key you exported is inside the sandbox, as before.")
KEY_WOULD_STAY_OUTSIDE = ("Exported, your {variable} would stay outside the sandbox: Routemark's proxy would put it "
                          "on the delegate's requests to {host} as they leave. Any other key you exported is inside "
                          "the sandbox, as before.")
KEY_TAKEN_FIRST = ("Your {first} is set, and {harness} takes it before {variable}, so Routemark's proxy is not used "
                   "for this run: both are inside the sandbox with the rest of your environment, as before.")
KEY_NOT_CARRIED = ("Any key you exported, {provider}'s included, is inside the sandbox with the rest of your "
                   "environment: Routemark's proxy does not carry {provider}'s key for {harness}.")
PROXY_DID_NOT_START = ("Routemark's proxy could not start ({why}), so your {variable} is inside the sandbox for this "
                       "run, with the rest of your environment, as before.")
# A way by a variable (the image round, ROU-200): a variable the user exported already is never replaced (his 3 A
# of 2026-10-19: every other variable stays as it was), so the run goes as today and this says why.
KEY_WOULD_REPLACE = ("Your {name} is set, and Routemark's proxy would have to replace it to point {harness} at "
                     "itself, so the proxy is not used for this run: your {variable} is inside the sandbox with the "
                     "rest of your environment, as before.")


def _the_way_through_the_proxy(adapter, provider: str) -> dict | None:
    """The adapter's `through_the_proxy` answer for this provider, or None where it covers none (SETUP-3)."""
    asks = getattr(adapter, "through_the_proxy", None)
    return asks(provider) if asks else None


def _what_keeps_the_key_inside(way: dict) -> str | None:
    """None when the proxy can carry the key; "unset" when its variable is not exported; otherwise the name of a
    variable the harness takes before it, or of one the way would have to replace, which is set. Read by `proxy`,
    the one file that reads an exported key: names only, never a value."""
    if not proxy.exported(way["variable"]):
        return "unset"
    first = proxy.exported_of([*way["taken_first"], *way.get("environment", {})])
    return first[0] if first else None


def _the_address_inside(fence, made: "proxy.Proxy") -> str:
    """The proxy's origin as the delegate reaches it: this machine's loopback, unless the fence says it reaches
    the proxy another way (a container, by `host.docker.internal`: the founder's 4 A of 2026-10-30)."""
    by = getattr(fence, "seen_from_inside", None)
    return by(made.address) if by is not None else made.address


def _the_proxy_kept(made: "proxy.Proxy", way: dict) -> dict:
    """What the record keeps of an attempt's proxy at its end (the founder's 2 A of 2026-10-30): its count, the
    upstream's host it went to, and the harness's version the way was measured on, where the adapter names one."""
    return {**made.counted(), "host": made.host,
            **({"measured_on": way["measured_on"]} if way.get("measured_on") else {})}


def _the_key_said(adapter, said_harness: str, provider: str) -> tuple[bool, str]:
    """(whether the key stays outside, the one line that says where it goes) for a sandboxed run."""
    way = _the_way_through_the_proxy(adapter, provider)
    if way is None:
        return False, KEY_NOT_CARRIED.format(provider=provider, harness=said_harness)
    host = urlsplit(way["upstream"]).hostname
    why = _what_keeps_the_key_inside(way)
    if why is None:
        return True, KEY_STAYS_OUTSIDE.format(variable=way["variable"], host=host)
    if why == "unset":
        return False, KEY_WOULD_STAY_OUTSIDE.format(variable=way["variable"], host=host)
    if why in way.get("environment", {}):
        return False, KEY_WOULD_REPLACE.format(name=why, harness=said_harness, variable=way["variable"])
    return False, KEY_TAKEN_FIRST.format(first=why, harness=said_harness, variable=way["variable"])


@contextlib.contextmanager
def _the_key_kept_outside(adapter, provider: str, fence, say):
    """This attempt's proxy for API keys, for as long as the block runs; None where the attempt goes as today.

    On a sandboxed attempt (`fence`) whose harness's adapter covers `provider` and whose key is exported: the
    proxy started, listening on 127.0.0.1, and the provider's address given to the harness the way its adapter
    says: written into its models file in the private home, anchored to one open descriptor
    (`sandbox.a_file_of_ours`), or put in the variables its adapter names (`Proxy.point`), which `_launch` lays
    over the delegate's environment with the pass. The address is the one the delegate reaches the proxy by
    (`_the_address_inside`). The proxy is stopped when the block ends, however it ends, a person's stop and a
    hold included, and its count stays readable (`_the_proxy_kept`). Anything else yields None: an open
    attempt, a provider not covered, the key not exported, a variable the harness takes first or one the way
    would replace, a proxy that could not start. An address an earlier attempt of the chain left in the models
    file is taken away then, so the harness is not sent to a proxy that has stopped; only a proxy that could
    not start is said here, the rest was said when the run was announced.
    """
    way = _the_way_through_the_proxy(adapter, provider) if fence is not None else None
    if way is None:
        yield None
        return
    made, why = None, None
    imaged = isinstance(fence, image.Image)
    # In a container nothing is inherited, so a variable the harness takes first is not inside either (ROU-200).
    if (proxy.exported(way["variable"]) if imaged else _what_keeps_the_key_inside(way) is None):
        try:
            made = proxy.start(way["variable"], way["upstream"], way["header"], way["prefix"])
            if made is not None:
                # From inside a container the proxy on this machine's loopback is the host's name (4 A).
                address = _the_address_inside(fence, made) + way["path"]
                if "file" in way:
                    sandbox.a_file_of_ours(fence.home, way["file"], way["text"](address))
                made.point({name: give(address) for name, give in way.get("environment", {}).items()})
        except (OSError, ValueError) as error:
            if made is not None:
                made.stop()
            made, why = None, error
    if made is None:
        if "file" in way:
            with contextlib.suppress(OSError):
                sandbox.no_file_of_ours(fence.home, way["file"])
        if why is not None:
            say((image.KEY_PROXY_DID_NOT_START if imaged else PROXY_DID_NOT_START).format(
                why=credentials.redact(str(why)), variable=way["variable"]))
        yield None
        return
    try:
        yield made
    finally:
        made.stop()


def _fenced_in(chain: str, new: bool, record_dir: Path, found: dict, reach: dict, judge, reads=(), via=None,
               because: str | None = None):
    """The chain's one writable place laid out, and the sandbox CHECKED, before anything is started (SAFE-2).

    Every path is the state home plus a validated run id: the write root is the chain's box, the
    profile is kept with THIS attempt's record, outside anything a delegate can write. Nothing has
    been started and no copy handed over when this runs, so an attempt it ends has not begun: what
    this attempt made is taken back, its record included, and the refusal or the problem is all
    that is left of it. A chain's box is somebody else's and is left alone.

    `via`, the launcher's socket when it answered: the check's probes are then made by the
    launcher, where the delegate will be started and outside any sandbox this command is in
    (DELEG-10). The stop, when they fail, is SAFE-2's own, raised here as ever. `because` is the one
    sentence SAFE-3's words gain when a floor raised this run (TEAM-5, `_raised_by_a_floor`).
    """
    box = judge.the_box_of(chain)
    probed_by = None
    if via is not None:
        def probed_by(_profile, _write_root, _outside):
            return launcher.check(via, record_dir.name, chain)
    try:
        if new:
            box.parent.mkdir(exist_ok=True)  # the working area itself, on a machine's first delegation
            box.mkdir()
        return sandbox.prepare(box, record_dir, executable=found["executable"], reach=reach, reads=reads,
                               probed_by=probed_by, because=because)
    except BaseException as error:
        if new:
            shutil.rmtree(box, ignore_errors=True)
        shutil.rmtree(record_dir, ignore_errors=True)
        if isinstance(error, OSError):
            raise Problem(
                f"The sandbox for this attempt could not be set up: {credentials.redact(str(error))}. "
                "Nothing was started.",
                "Fix what that names (it is usually a full disk, or permissions on Routemark's state "
                f"home) and run {the_same_command()}.",
            ) from None
        raise


def _imaged_in(chain: str, new: bool, record_dir: Path, reach: dict, judge, reads, via, because: str | None,
               resolved: dict, chosen, held: dict, harness: str | None = None, said: str | None = None,
               keys_named=None, without_typed=None):
    """An image chain's place laid out, its copy there, and the container fence CHECKED, before anything is started.

    The image's `_fenced_in` (ROU-200): the same box a sandboxed chain has (`judge.the_box_of`), its private home
    beside the copy, and the copy made here when it is not there yet, because the self-check reads a known file
    of it from inside (3 A of 2026-10-30), and this attempt's ask folder (OBS-4) made here too, so the throwaway
    container is given every mount the run's is (3 A of 2026-10-31). The fence is written beside THIS attempt's
    record (`image.lay_out`) and checked in a throwaway container from the image, by the launcher where it answers
    (DELEG-10). Refused, this
    attempt never began: what it made is taken back, its record included, as `_fenced_in` does. `held` is handed
    back what the check could not check (`unchecked`), the version the harness INSIDE the image said (`version`,
    5 A of 2026-10-31; `harness` is its name) and the copy made here (`made`), for the caller. An image that holds
    no command of that name is taken back the same way (the founder's K2 of 2026-11-10; `said` is the harness as
    Routemark names it). `keys_named` is the adapter's reading of its settings files, for the key files they name
    (the founder's K1 of 2026-11-10), which `image.lay_out` masks; `without_typed` the adapter's reading of one as it
    goes in, a copy with the typed values taken out (ROU-213), which `image.lay_out` writes in this attempt's own
    folder of the box and which is taken back with its ask folder.
    """
    box = judge.the_box_of(chain)
    probed_by, asking = None, None
    if via is not None:
        def probed_by(_fence, _outside):
            return launcher.check_image(via, record_dir.name, chain)
    try:
        if new:
            box.parent.mkdir(exist_ok=True)  # the working area itself, on a machine's first delegation
            box.mkdir(exist_ok=True)
        sandbox._ours(box.resolve(), sandbox.HOME)
        if not (box / judge.COPY).exists():
            held["made"] = copy.make(chosen.root, box / judge.COPY)
        # OBS-4's ask folder, made BEFORE the check, so the container checked is given it as the run's is (the
        # founder's 3 A of 2026-10-31); `_launch` finds it made.
        asking = asks.made_in_the_box(box.resolve(), record_dir.name)
        fence = image.lay_out(record_dir.name, record_dir, box.resolve(), reach, reads, resolved, harness=harness,
                              keys_named=keys_named, without_typed=without_typed)
        held["unchecked"] = image.check_it_holds(fence, record_dir, probed_by=probed_by, because=because, told=held,
                                                 said=said)
        return fence
    except BaseException as error:
        if new:
            shutil.rmtree(box, ignore_errors=True)
        elif asking is not None:
            shutil.rmtree(asking, ignore_errors=True)  # this attempt's own, made here
            shutil.rmtree(image._the_copies_of(box.resolve(), record_dir.name), ignore_errors=True)  # so are these
        shutil.rmtree(record_dir, ignore_errors=True)
        if isinstance(error, OSError):
            raise Problem(
                f"The container for this attempt could not be set up: {credentials.redact(str(error))}. "
                "Nothing was started.",
                "Fix what that names (it is usually a full disk, or permissions on Routemark's state "
                f"home) and run {the_same_command()}.",
            ) from None
        raise


def _raised_to_image(chosen, team, say):
    """A run an image floor raises (ROU-200; TEAM-5 as the founder's 0 A of 2026-10-29 has it: "a team floor pins it
    the way the sandboxed floor pins `sandboxed`"): the project as this run treats it, the sentence SAFE-3's words
    gain under it, and the floor (whose image, by name and digest, is the run's where it names one); `(chosen,
    None, None)` where no image floor is in scope. Raised and said, never a stop: what cannot be read raises nothing."""
    from . import floors, organisations

    if team is None:
        return chosen, None, None
    try:
        floor = floors.image_required(organisations.floors_in(team[0]), chosen.name or chosen.root.resolve().name)
        if floor is None:
            return chosen, None, None
        because = floors.raised_to_image_where_it_cannot_run(chosen.org, floor)
        line = floors.raised_to_image_said(chosen.org, floor, chosen.containment)
    except Exception:  # noqa: BLE001 -- a team fact is never a reason to stop a run
        return chosen, None, None
    if chosen.containment != "image":
        say(line)
    return dataclasses.replace(chosen, containment="image"), because, floor


def _prepare_for_the_launcher(record_dir: Path, found: dict, argv: list[str], session: str | None,
                              fence, budget: int | None = None, claims_a_chain: bool = False) -> None:
    """What the launcher's child reads back from this run's own directory, and nothing it is told.

    The executable is the one THIS process resolved, on the user's own PATH: a
    launchd agent has no PATH worth having, and the `node` lesson says a bare
    name can find a different copy. Its sandbox is derived again by the child
    from the state home and the run id; only the adapter's environment
    additions -- paths, never values -- come from here. Owner-only, and made
    once: a file already in its place is not this run's.
    """
    if not argv or argv[0] != found["executable"]:
        # The same command only on a fresh copy: an attempt holding a chain's copy is written onto
        # the run it carries on (`resumed_as`), and the same `--after` would meet that run's own stop.
        raise Problem("The harness's command does not start with the harness this machine has, so it was "
                      "not handed to the launcher.",
                      ("Delegate again" if session or claims_a_chain else f"Run {the_same_command()}")
                      + "; if it happens again, say which harness it was.")
    imaged = isinstance(fence, image.Image)  # ROU-200: the child reads the container's fence from `image.KEPT`
    launch = {"executable": found["executable"], "session": session,
              "fenced": fence is not None and not imaged,
              "adds": dict(fence.adds) if fence is not None and not imaged else None,
              **({"image": True} if imaged else {}),
              "budget": budget}  # DELEG-11: the launcher's child holds the same way
    made = os.open(record_dir / launcher.LAUNCH, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(made, "w") as handle:
        handle.write(json.dumps(launch) + "\n")


def _handed_to_the_launcher(via, run_id: str, record_dir: Path, argv: list[str], feeding: str | None,
                            say, up_to: int | None = None, up_to_said: str | None = None,
                            wake_asked: dict | None = None, wake_why: str | None = None) -> dict:
    """Ask the launcher to start this run's delegate, then wait for it the way `progress` reads it.

    What the delegate is handed that is not a path -- its arguments after the
    executable, its standard input, and the environment of whoever asked --
    goes over the socket and is never written down: the task is the
    Controller's contract as written, and an environment holds keys.

    With `wake_asked` (OBS-9) the launcher is asked to set the wake up in the same request. Set up, this
    returns at once, by `waiting.StillRunning` with `woken` and no bound: nothing is waited on. Not set
    up, its one line, and the wait as without it. `wake_why` is why the asking command did not ask (a fact
    it lacks): said here too, once the launcher has answered.
    """
    from .waiting import StillRunning

    started = launcher.start(via, run_id, argv[1:], feeding, dict(os.environ), wake_asked=wake_asked)
    answer = started.get("wake") if wake_asked is not None else None
    if answer is not None and answer["set_up"] is True:
        say(f"Handed to Routemark's launcher (pid {started['launcher']}): the delegate is process {started['pid']}, "
            "the launcher's child and not this command's.")
        raise StillRunning(run_id, None, woken=True)
    say(f"Handed to Routemark's launcher (pid {started['launcher']}): the delegate is process {started['pid']}, "
        "the launcher's child and not this command's. This command waits for it and says what it says.")
    why = answer["why"] if answer is not None else wake_why
    if why is not None:
        from . import wake as the_wake

        say(the_wake.not_set_up_said(why))
    return _wait_for_the_launched_run(run_id, record_dir, say, up_to=up_to, up_to_said=up_to_said)


def _read_the_record(record_dir: Path) -> dict | None:
    try:
        return json.loads((record_dir / "run.json").read_text())
    except (OSError, ValueError):
        return None


def _pass_on(said: Path, offset: int, say) -> int:
    """Say every whole line the launcher's child has written since `offset`; return the new offset."""
    try:
        with open(said, "rb") as handle:
            handle.seek(offset)
            arrived = handle.read()
    except OSError:
        return offset
    whole = arrived.rfind(b"\n") + 1
    for line in arrived[:whole].decode("utf-8", "replace").splitlines():
        say(line)
    return offset + whole


def _a_terminal_on_standard_input() -> bool:
    """Whether a terminal is on this process's standard input: what tells a person's stop from a tool's.

    The founder's decision A (2026-09-26). Measured that day inside Claude Code: its Bash tool's
    stop sends SIGTERM to the command and to every descendant, one in a session of its own
    included, and standard input was never a terminal, in the foreground or the background.
    """
    try:
        return sys.stdin is not None and sys.stdin.isatty()
    except (OSError, ValueError):
        return False


def _wait_for_the_launched_run(run_id: str, record_dir: Path, say, up_to: int | None = None,
                               up_to_said: str | None = None) -> dict:
    """Wait for the launched attempt's end, passing on what it says; with no limit unless `up_to` gives one.

    Watched through the record, exactly as `progress` reads it: the delegate is
    not this process's child, so there is nothing here to wait on but facts. A
    person's Ctrl-C or `kill` of this command, with a terminal on its standard
    input, is carried to the delegate's process as the same signal -- only while
    `progress._is_alive` says it is still the process this run recorded -- so
    stopping `routemark delegate` still stops the run, as it always did. A
    delegate process that is gone with no end recorded is said, never waited on
    for ever.

    With NO terminal on standard input a SIGINT or SIGTERM is a tool's (the
    founder's decision A, 2026-09-26): it ends this wait, nothing is carried to
    the delegate, and the run goes on. So does the bound, `up_to` seconds. And
    so does a question the delegate asks through its ask folder (the founder,
    2026-10-09), whether or not a bound was given: this is the first wait there
    is on the run, so any question with no answer is new to it
    (`waiting.open_questions`, the reading `waiting.watch` makes, once a
    second, after the bound has had its say). Every one of those ways
    `waiting.StillRunning` leaves here, and the command says the facts and the
    `routemark wait` line.
    """
    from .waiting import StillRunning, open_questions

    ended_by: list[str] = []

    def carry_the_stop(number, _frame):
        if not _a_terminal_on_standard_input():
            ended_by.append(signal.Signals(number).name)  # a tool's signal: the wait ends, the run goes on
            return
        process = (_read_the_record(record_dir) or {}).get("delegate_process")
        if progress._is_alive(process) is True:
            with contextlib.suppress(OSError):
                os.kill(process["pid"], number)

    offset, asked, waited, began = 0, 0.0, False, time.monotonic()
    with _while_a_person_can_stop_it(carry_the_stop):
        while True:
            offset = _pass_on(record_dir / SAID, offset, say)
            account = _read_the_record(record_dir)
            if account is not None and account.get("ended"):
                _pass_on(record_dir / SAID, offset, say)
                return account
            if ended_by:
                raise StillRunning(run_id, up_to_said, ended_by[0])
            if up_to is not None and time.monotonic() - began >= up_to:
                raise StillRunning(run_id, up_to_said)
            # Said once, when it appears: at the start of the run, while macOS's dialog is on screen.
            waiting = progress.waiting_now(account) if isinstance(account, dict) and not waited else None
            if waiting is not None:
                waited = True
                say(progress.waiting_said(waiting))
            if time.monotonic() - asked >= 1:
                asked = time.monotonic()
                if progress._is_alive((account or {}).get("delegate_process")) is False:
                    account = _read_the_record(record_dir)
                    if account is None or not account.get("ended"):
                        offset = _pass_on(record_dir / SAID, offset, say)
                        raise Problem(
                            f"The delegate process of run {run_id} ended without recording how the run "
                            "ended, so this command has nothing more to wait for.",
                            f"See what it got to with `routemark progress --run {run_id}`. Then either "
                            f"`routemark judge --run {run_id}` if it did enough to be worth reading, or "
                            f"`routemark abandon --run {run_id}` and run {the_same_command()}.")
                    continue
                if account is not None and open_questions(run_id, account):
                    raise StillRunning(run_id, up_to_said, asked=True)  # the delegate asked: the run goes on
            time.sleep(0.1)


def carry_out_for_the_launcher(run_id: str, hand: dict, stopped: list[str]) -> None:
    """The launcher's child: carry out one run `run` prepared, and finish its record (DELEG-10).

    Every path is the state home plus the validated run id: the record, what
    `run` wrote beside it, the chain's copy (derived from `copy_of`, never read
    as a path) and, on a sandboxed project, the box and the profile checked
    when the run was prepared. A copy that is not where the chain's copy sits,
    or a sandboxed run whose profile is not there, is never run unfenced: it is
    said, and the record is left without an end for `progress` to show.
    """
    from . import judge  # judge imports this module: asked for here, where the cycle cannot close

    record_dir, account = judge._read(run_id)
    written = record_dir / SAID

    def say(line: str) -> None:
        with open(written, "a") as handle:
            handle.write(f"{line}\n")

    try:
        launch = json.loads((record_dir / launcher.LAUNCH).read_text())
        chain = judge.a_run_id(account.get("copy_of"))
        copy_dir = judge.where_a_chains_copy_sits(chain)
        if not account.get("copy") or Path(account["copy"]).resolve() != copy_dir.resolve():
            raise Problem(f"Run {run_id}'s copy is not where its chain's copy sits, so nothing was started.",
                          f"Abandon it (`routemark abandon --run {run_id}`) and run {the_same_command()}.")
        fence = None
        if launch.get("fenced") is True:
            box = judge.the_box_of(chain).resolve()
            profile = (record_dir / sandbox.PROFILE).resolve()
            if copy_dir.resolve().parent != box or not profile.is_file():
                raise Problem(f"Run {run_id} is sandboxed and its sandbox is not where it was checked, so "
                              "nothing was started.",
                              f"Abandon it (`routemark abandon --run {run_id}`) and run {the_same_command()}.")
            fence = sandbox.Sandbox(profile=profile, write_root=box, home=box / sandbox.HOME,
                                    tmp=box / sandbox.TMP, adds=dict(launch.get("adds") or {}))
        elif launch.get("image") is True:
            # ROU-200: the container's fence as `image.lay_out` wrote it beside this run's record, read to its shape.
            box = judge.the_box_of(chain).resolve()
            fence = image.kept(run_id, record_dir, box) if copy_dir.resolve().parent == box else None
            if fence is None:
                raise Problem(f"Run {run_id} runs in a container and its container's fence is not where it was "
                              "checked, so nothing was started.",
                              f"Abandon it (`routemark abandon --run {run_id}`) and run {the_same_command()}.")
        executable = launch.get("executable")
        if not isinstance(executable, str) or not os.path.isabs(executable) or not os.path.isfile(executable):
            raise Problem(f"Run {run_id} names no harness this machine has, so nothing was started.",
                          f"Abandon it (`routemark abandon --run {run_id}`) and run {the_same_command()}.")
        adapter = _adapter(account.get("harness"))
        made = {"copy": copy_dir, "start_commit": account.get("start_commit")}
        # DELEG-11: the budget the asking command wrote in its hand, read as narrowly as it can be.
        budget = launch.get("budget")
        budget = budget if isinstance(budget, int) and not isinstance(budget, bool) and budget > 0 else None
        _read_the_project_first(account, record_dir, stopped)
        _carry_out(account, record_dir, made, [executable, *hand["arguments"]], hand["stdin"], adapter,
                   launch.get("session"), say, fence=fence, stopped=stopped, budget=budget)
        _finish(account, record_dir, say)
    except Problem as problem:
        say(credentials.redact(filled_in(f"{problem.message}\n{problem.next_action}", _the_same_delegate_command)))
        # The asking command reads the ended record and prints `evidence_said`, which carries the
        # attribute line (F43a); the launcher logs only the message. Nothing here is printed to anyone.
        _ended_before_the_harness(account, record_dir, problem)
        raise


WAIT_TO_READ = 10.0  # seconds the launcher's child waits to read the project before it says it is waiting


def _read_the_project_first(account: dict, record_dir: Path, stopped: list[str], read=None,
                            within: float = WAIT_TO_READ) -> None:
    """The launcher's child reads the REAL project folder before the harness starts, and says if it waits.

    The 0.1.0b6 MacBook trial, step 5: a launchd agent is under macOS's privacy control for iCloud
    Drive, Documents, Desktop and Downloads, and with no grant, opening a folder there BLOCKS until
    a person answers a dialog that names this interpreter, not Routemark. The run hung 19 minutes
    on one nobody saw. So the folder is read here, first, in a thread, while the user is still at
    the start of the run; past `within` one fact is written onto the record, `waiting_on` (the
    folder, since when, and the interpreter the dialog names), and the wait goes on. Nothing is
    killed and nothing gives up: the user is about to click Allow. When the read returns, the fact
    keeps when and how long. A fact with times, never a status; a refusal is an answer too, and git
    says what it says when it reaches the folder. Only a person's stop ends the wait early.
    """
    folder = Path(account["project"])
    read = os.listdir if read is None else read
    done = threading.Event()

    def reading():
        try:
            read(folder)
        except OSError:
            pass
        finally:
            done.set()

    began, since = time.monotonic(), _now()
    threading.Thread(target=reading, daemon=True).start()
    if done.wait(within):
        return
    # Through the remover, as every other fact a `--json` prints as it is: the record never
    # holds a credential-shaped path here, whatever the folder or the interpreter is called.
    account["waiting_on"] = {"directory": credentials.redact(str(folder)), "since": since,
                             "interpreter": credentials.redact(str(Path(sys.executable).resolve()))}
    _write(record_dir, account)
    while not done.wait(0.5):
        if stopped:
            return  # carried out at once, as a stop that comes before the harness always is
    account["waiting_on"] = {**account["waiting_on"], "returned_at": _now(),
                             "seconds": round(time.monotonic() - began, 1)}
    _write(record_dir, account)


def remembered_said(default: dict) -> str:
    """The combination `discover.default_combination` chose and where the choice came from, in the one
    wording both places that say it carry: the first line of a `delegate` given none of
    --harness/--provider/--model, and the next-to-last line of `routemark discover --project` (ROU-94), the
    line before the pick's own record, which
    says it before anything is launched. One wording, so the two never name it differently.

    What is read off a used-combination file is somebody's own typing (a name, and a run id off a
    record) and is said as data, the same way `progress._as_data` writes everything else off a
    record: never trusted to be one line, or to hold no credential. `run` is said only when it has
    the shape of a run id (`judge.RUN_ID`, the fix round, 2026-09-27): a file that does not have one
    is stated as it is and nothing after it is guessed to be a run.
    """
    from . import judge  # judge imports this module: asked for here, where the cycle cannot close

    shown_run = default.get("run")
    named = (f" (run {progress._as_data(shown_run, 40)})"
             if isinstance(shown_run, str) and judge.RUN_ID.fullmatch(shown_run) else "")
    level = (f" at effort level {progress._as_data(str(default['effort']), 60)}"
             if default.get("effort") is not None else "")
    return (" / ".join(progress._as_data(str(default[name]), 60) for name in ("harness", "provider", "model"))
            + f"{level}, the last combination that worked on {default['origin']}{named}")


def _the_briefing_within_the_bound(org: str):
    """`org`'s briefing read live within `delegate`'s bound, `organisations.BRIEFING_BOUND`, through
    `organisations.within_the_bound`, which `discover` and `skills install` read it through as well, for the
    longer bound of the commands that only plan (the founder's yes of 2026-10-19)."""
    from . import organisations

    return organisations.within_the_bound(org, organisations.BRIEFING_BOUND)


def _the_team_lines(chosen, provider: str, model: str, say) -> tuple[dict | None, object] | None:
    """The organisation's briefing, read live within its bound, else the copy kept on this machine; one line
    saying which and the time it is as of; and one line for each of its lines asking members to avoid the
    provider and model this run was given (the founder's decisions 1 A and 1c of 2026-10-17).

    "No command waits on the network, and a send that fails stops nothing: that principle holds and
    supersedes. But if the network is available, we ping and apply intelligence." So the live read waits
    `organisations.BRIEFING_BOUND` seconds at most, a briefing read just now is kept, and nothing here is a
    stop: no `Refusal`, no `Problem`, no exit code. A project that names no organisation, or one this
    machine is not connected to, hears nothing. Whatever goes wrong here is said as nothing at all, and the
    run goes on exactly as it would have.

    Hands back what it read and how, `(document, how)`, for the floors that read rides on (TEAM-5,
    `_raised_by_a_floor`); None where it read nothing.
    """
    from . import organisations

    try:
        org = chosen.org
        if org is None or organisations.connection(org) is None:
            return
        answer = _the_briefing_within_the_bound(org)
        if isinstance(answer, dict):
            document, how = answer, organisations.LIVE
        else:
            document = organisations.briefing(org)
            how = answer  # NEWER_FORMAT, TIMED_OUT, NO_ANSWER or NOT_ASKED: the line says which
        # This project as the summary names it: the name its own file gives it, else its last folder.
        name = chosen.name or chosen.root.resolve().name
        lines = [organisations.briefing_said(org, how, document)]
        lines += organisations.avoided_said(org, document, provider, model, name)
    except Exception:  # noqa: BLE001 -- a team fact is never a reason to stop a run
        return
    for line in lines:
        say(line)
    return document, how


def _raised_by_a_floor(chosen, team, say):
    """An open project's run raised to sandboxed by a floor its organisation pinned (TEAM-5; the founder's
    6.2 "A" of 2026-10-18): the project as this run treats it, and the sentence SAFE-3's words gain when
    there is no sandbox here; `(chosen, None)` where no floor raises it.

    `team` is what `_the_team_lines` read. The project's own file is not touched: the raise is this run's,
    its record and its private copy then follow as for a sandboxed project, and one line says why in the
    organisation's words. Raised and said, never a stop: whatever cannot be read here raises nothing.
    `readable` stays the member's own list (the founder, 2026-10-07).
    """
    from . import floors, organisations

    if team is None or chosen.containment != "open":
        return chosen, None
    try:
        floor = floors.sandboxed_required(organisations.floors_in(team[0]), chosen.name or chosen.root.resolve().name)
        if floor is None:
            return chosen, None
        line, because = floors.raised_said(chosen.org, floor), floors.raised_where_there_is_no_sandbox(chosen.org, floor)
    except Exception:  # noqa: BLE001 -- a team fact is never a reason to stop a run
        return chosen, None
    say(line)
    return dataclasses.replace(chosen, containment="sandboxed"), because


def run(project_root: Path, contract_path: Path | None = None, harness: str | None = None,
        provider: str | None = None, model: str | None = None, say=print,
        hidden: Path | None = None, after: str | None = None,
        began=None, estimate=None, kind=None, controller: str | None = None,
        instruction: Path | None = None, wait_up_to: str | None = None,
        budget: int | None = None, new_session: bool = False, wake: bool = False,
        effort: str | None = None) -> dict:
    """One attempt. Returns the account of it, which is also what is kept under runs/.

    With `after`, it is the next attempt on the run of that id: the delegate is
    given that review's findings, and the harness, provider and model are that
    run's unless this call names others (DECIDE-4: the choice is per task).
    With `instruction` as well, a file holding the Controller's new instruction,
    it carries on a run a person stopped, and is given that instead (DELEG-8).
    With `new_session` as well (the founder's A of 2026-10-13), the attempt starts
    a new harness session in the chain's copy instead of resuming the last one,
    and is given what the last attempt changed; `new_session` on the record says
    which was taken. Without `after` it carries nothing on and is not read.

    `began`, `estimate` and `kind` are the task's marks (MEAS-7, Q-17), and
    belong to a FIRST attempt: when the Controller started on this task, what it
    reckoned doing the task itself would cost in its own tokens, and a label for
    the kind of work. A chain reads them off its first attempt, so a
    continuation that is given them is told so and carries on.

    `controller` is the name of the Controller that started this run (OBS-7),
    recorded as a fact on the first attempt beside the harness, provider and
    model, and on a continuation only when given (a different Controller can
    carry a chain on). Left out, a first attempt records None, "not known", and
    a continuation records nothing and is read off its chain: never a guess.

    `wait_up_to` is a bound on the WAITING, as typed (`waiting.duration` reads it), never on the
    run, and only with Routemark's launcher: this process then returns at the bound by raising
    `waiting.StillRunning`, and the launcher's child carries the run on. With the launcher it
    returns the same way, bound or none, as soon as the delegate asks a question through its ask
    folder (`_wait_for_the_launched_run`). Without the launcher this
    process owns the harness's pipes, the credential scan and the record's end, so it must wait
    to the end: the bound is then a Problem, raised before anything is kept.

    `budget` is a budget in the delegate's own tokens (DELEG-11), a whole number above zero and
    no default: without it nothing holds. On the record from the start, so `progress` can say it
    before anything is reported. Carried to `_carry_out` here, and to the launcher's child through
    the hand, so both hold the same way. With `after`, it is what carries a held run on.

    `wake` (OBS-9, the founder's answers of 2026-10-16) asks Routemark's launcher, in the same request
    that starts the run, to send one message into the asking Codex chat when the delegate asks a
    question or the run ends. Set up, this process returns at once by raising `waiting.StillRunning`
    with `woken`. Never refused (his answer 6): a fact it needs that is missing, the launcher's own
    answer included, is said in one line (`wake.not_set_up_said`), and the command goes on exactly as
    it does without the flag.

    `effort` (DELEG-4) is the level, the fourth part of the delegate's name, passed to the harness's
    own flag as typed (`the_level_asked`) and kept on the record as `effort`. Left out, nothing is
    passed and nothing is kept; with `after`, that run's, unless given again; with none of the three
    names, the default combination's, unless given, when it applies to that combination. Where the
    harness's own events say the level it used, its adapter's `read` says so and the record keeps
    that as `effort_applied`, beside it. Neither is a status.
    """
    from . import judge, waiting  # judge imports this module: asked for here, where the cycle cannot close

    # First, before the project file, the state home or a copy: a mark or a bound that does
    # not parse is the Controller's typing, and nothing has been spent yet.
    bound = waiting.duration(wait_up_to) if wait_up_to is not None else None
    if budget is not None and (isinstance(budget, bool) or not isinstance(budget, int) or budget < 1):
        raise Problem(f"`--budget {progress._as_data(str(budget), 20)}` is not a budget: a budget is the "
                      "delegate's own tokens, a whole number above zero. Nothing was started.",
                      f"Give a whole number above zero, and run {the_same_command()}; or leave --budget "
                      "out, and nothing holds.")
    if after is None:
        marks = measure.task_marks(began, estimate, kind)
    else:
        marks = None
        if began is not None or estimate is not None or kind is not None:
            measure.marks_belong_to_the_first_attempt(say)

    chosen = project.load(Path(project_root))
    project.usable_in_this_phase(chosen)
    # What a sandboxed delegate may READ outside its copy: the REAL project's own list, as it is
    # now, asked before anything is kept. Nothing at all on an open project.
    readable = project.agreed_reads(chosen)
    if hidden is not None:
        # Before the state home, the run's directory or the copy exists: a
        # hidden half that was never hidden is caught with nothing to undo.
        check_the_hidden_half_is_out_of_the_copy(chosen.root, Path(hidden))

    # Checked before it is ever part of a path, and used in place of anything
    # the earlier run's record calls itself from here on (U1).
    earlier_id = judge.a_run_id(after) if after is not None else None
    # DELEG-8: read before anything is kept, and judged as a reason to carry on with the rest.
    told = read_instruction(Path(instruction)) if instruction is not None else None
    if told is not None and earlier_id is None:
        _the_reason_to_carry_on(None, None, told)  # an instruction with no run to carry on is said there
    earlier_dir, earlier = (_the_attempt_to_carry_on_from(earlier_id, chosen, judge, told, budget) if earlier_id
                            else (None, None))
    if earlier is not None:
        harness, provider, model = (harness or earlier.get("harness"), provider or earlier.get("provider"),
                                    model or earlier.get("model"))
        if effort is None and isinstance(earlier.get("effort"), str):
            effort = earlier["effort"]  # DELEG-4: the run's level, as its other names are, unless given again
        contract = read_contract(contract_path) if contract_path else earlier["contract"]
    else:
        if contract_path is None:
            raise Problem("This attempt has no task contract, and no earlier run to take one from.",
                          "Give --task: a plain-text file holding the task in your own words, or a .toml "
                          'contract with at least task = "..." (DELEG-1).')
        contract = read_contract(contract_path)
        # Track D (the paperwork round, 2026-09-26; the founder's decision 5): "discover need not
        # run every time -- the provider and model that worked here are known; ask once whether to
        # use them." A FIRST attempt given none of --harness/--provider/--model takes the last
        # combination that worked (DISC-2's one meaning of "worked", `discover.remember`) on THIS
        # project, else the last that worked on this machine, and says so in the FIRST line of
        # output. Giving only some of the three is never guessed apart -- a Problem names both
        # complete forms. This is a default, not a Refusal or a required setting, and it reads no
        # harness's list of models and concludes nothing from one (the founder, 2026-09-20).
        given_count = sum(1 for value in (harness, provider, model) if value)
        if given_count == 0:
            # The default's announcement must be the FIRST line `delegate` prints (the fix round,
            # 2026-09-27): a used-combination file `default_combination` had to skip is said only
            # AFTER it, never before, so a note about someone else's damaged file never displaces
            # the one thing this attempt is doing.
            skipped: list[str] = []
            default = discover.default_combination(str(chosen.root.resolve()), say=skipped.append)
            if default is None:
                for line in skipped:
                    say(line)
                raise Problem(
                    "This attempt does not say which harness, provider or model to use, and none has "
                    "worked here or on this machine before.",
                    "Run `routemark discover` to see what is on this machine, settle a combination with "
                    '`routemark try --harness "$HARNESS" --provider "$PROVIDER" --model "$MODEL"`, then give '
                    "--harness/--provider/--model here. $HARNESS, $PROVIDER and $MODEL stand for the harness, "
                    "the provider and the model you choose from what `routemark discover` shows, and each "
                    "goes in place of its variable.")
            harness, provider, model = default["harness"], default["provider"], default["model"]
            say(f"No --harness/--provider/--model given: using {remembered_said(default)}.")
            if effort is None:
                effort = default.get("effort")  # DELEG-4: the level is part of the combination that worked
            elif effort != default.get("effort"):
                say("The effort level is the one this command gives: "
                    f"{progress._as_data(credentials.redact(str(effort)), 60)}.")
            for line in skipped:
                say(line)
        elif given_count < 3:
            def typed(value) -> str:
                return shlex.quote(credentials.redact(str(value)))

            # A first attempt always has its task here (no task and no earlier run is the Problem
            # above). What was typed is filled in; what was not is a named blank, said beside it.
            task_part = f" --task {typed(contract_path)}"
            three = (("harness", harness), ("provider", provider), ("model", model))
            all_three = (f"routemark delegate --project {typed(project_root)}{task_part} "
                         + " ".join(f"--{name} {typed(value)}" if value else f'--{name} "${name.upper()}"'
                                    for name, value in three))
            missing = [name for name, value in three if not value]
            blanks = " and ".join(f"${name.upper()}" for name in missing)
            stand = (f"stands for the {missing[0]} to use, and goes in place of the variable" if len(missing) == 1
                     else f"stand for the {' and the '.join(missing)} to use, and each goes in place of its variable")
            none_of_them = f"routemark delegate --project {typed(project_root)}{task_part}"
            raise Problem(
                "This attempt gives only some of --harness/--provider/--model.",
                f"Give all three: `{all_three}`. {blanks} {stand}. Or give none of them to use the last "
                f"combination that worked here (DISC-2): `{none_of_them}`.")
    for name, given in (("harness", harness), ("provider", provider), ("model", model)):
        if not given:
            raise Problem(f"This attempt does not say which {name} to use.",
                          f"Give --{name}, or --after a run whose {name} it should keep (DECIDE-4).")

    # SAFE-4. These three are text somebody typed, and a key lands where a
    # provider's name belongs often enough. The RAW values are what the harness
    # is actually looked up and run with, because that is what was asked for;
    # everything Routemark KEEPS or SAYS is the removed one, the same way the
    # contract and the task's kind already are. A real harness, provider or
    # model name holds no credential and comes back unchanged, so nothing that
    # works today changes: what changes is that a pasted key never reaches the
    # record, and so never reaches `progress`, `report` or anything else that
    # reads one.
    said_harness, said_provider, said_model = (
        credentials.redact(harness), credentials.redact(provider), credentials.redact(model))
    # The team's lines (the founder's 1 A and 1c of 2026-10-17): once the provider and model are settled,
    # and before anything is kept, on the launcher's path and without it alike. Stated; nothing stops.
    team = _the_team_lines(chosen, said_provider, said_model, say)
    # TEAM-5: an image floor in scope raises an open or sandboxed project's run to the image (ROU-200), and a
    # sandboxed floor an open project's run to sandboxed, before containment is read below.
    chosen, raised_to_image, image_floor = _raised_to_image(chosen, team, say)
    chosen, raised = _raised_by_a_floor(chosen, team, say)
    raised = raised_to_image or raised
    if raised is not None:
        readable = project.agreed_reads(chosen)  # the project's own list, as for any sandboxed project

    # JUDGE-2: the hidden half carries across a chain, and a continuation only
    # ever adds to it. A run that had some and cannot produce it now is a
    # Problem, not "none": carrying on would judge this attempt against less
    # than the last one was, which is the acceptance quietly leaving. There is
    # deliberately no way to drop a carried command; to change what a result is
    # judged against, the Controller starts a new task.
    carried: list[str] = []
    scripts: list[tuple[str, bytes]] = []  # (kept name, the script), in the chain's order
    if earlier_dir is not None:
        where = earlier_dir / HIDDEN
        if where.is_file():
            carried, scripts = read_kept_hidden(earlier_dir)  # unreadable or unparseable is loud, here
        elif earlier.get("hidden"):
            raise Problem(
                f"The hidden acceptance of run {earlier_id} cannot be read at {where}, and its record "
                f"says it had {earlier['hidden']} command(s). Carrying the task on without it would "
                "judge this attempt against less than the last one.",
                "Put that file back, or leave --after out and start a new task with the acceptance you "
                "want.",
            )
    given_script = hidden is not None and a_hidden_script(Path(hidden))
    hidden_commands = list(dict.fromkeys(carried + (read_hidden(Path(hidden)) if hidden and not given_script
                                                    else [])))
    carried_count = len(carried) + len(scripts)
    if given_script:
        def _typed(value) -> str:
            return shlex.quote(credentials.redact(str(value)))

        renamed = Path(hidden).with_name(Path(hidden).name + ".toml")
        # The command as it was typed, the hidden file renamed: a continuation keeps its --after, its
        # --instruction and its --new-session, and gives --task only when one was typed (it takes the
        # earlier one's). Without --new-session the same without its session follows it, where the
        # session's size is known (DELEG-8, MEAS-9; triage 18 of round 0.1.0b33).
        delegate_again = (f"routemark delegate --project {_typed(project_root)}"
                          + (f" --after {earlier_id}" if earlier_id else "")
                          + (f" --instruction {_typed(instruction)}" if instruction is not None else "")
                          + (f" --task {_typed(contract_path)}" if contract_path else "")
                          + f" --harness {_typed(harness)} --provider {_typed(provider)} "
                          f"--model {_typed(model)}"
                          + (f" --effort {_typed(effort)}" if effort is not None else "")
                          + f" --hidden {_typed(renamed)}"
                          + (" --new-session" if new_session else ""))
        and_then = "" if new_session else progress.and_without_its_session(earlier, delegate_again)
        # A script the chain already has, byte for byte, is not added twice.
        script = read_hidden_script(Path(hidden), delegate_again, and_then)
        if all(script != kept for _, kept in scripts):
            scripts.append((a_kept_script_name(Path(hidden).name, len(scripts) + 1), script))
    # DELEG-12, before anything is kept or looked for: the commit this attempt's change will be read against
    # holds no submodule entry. HEAD for a first attempt; down a chain the commit the chain started from, or
    # the one its branch moved to when it is carried on to catch up (DELEG-8). An id off a record is checked
    # to be one before git is handed it.
    went_to = _the_branch_moved(earlier_id, earlier) if earlier is not None else None
    read_against = went_to["to"] if went_to else (earlier or {}).get("start_commit")
    copy.no_submodule_to_lose(chosen.root, read_against if isinstance(read_against, str)
                              and judge._A_COMMIT.fullmatch(read_against) else None)
    adapter = _adapter(harness)
    # DELEG-4: whether this harness's adapter takes a level, asked before anything is kept.
    level = the_level_asked(adapter, effort, said_harness)
    # SAFE-1. An open project never gets past this line's `if`: it is not asked whether there is a
    # sandbox, not laid out differently and not said anything new to.
    fenced = chosen.containment == "sandboxed"
    # ROU-200: `image` is a third case beside `sandboxed`, and what `sandboxed` does is unchanged. The harness's own
    # files are asked of it as for a sandboxed run; the runtime and the image are found before anything is kept,
    # and a missing one is SAFE-3's stop (6 A of 2026-10-29).
    imaged = chosen.containment == "image"
    told_fence = "image" if imaged else fenced  # what the delegate is told (`prompt`)
    found, reach = (_what_a_sandboxed_harness_must_reach(adapter, said_harness, chosen, because=raised)
                    if fenced or imaged else (None, None))
    resolved = image.resolve(chosen, image_floor, because=raised) if imaged else None
    # DELEG-10: whether Routemark's launcher answers, and is the same Routemark. Asked before anything
    # is kept, so a launcher of another version, or one this process's own sandbox will not let it
    # reach, is loud with nothing to undo. None: no launcher here, and this process starts the
    # delegate as its own child, exactly as before.
    via = launcher.reachable(say)
    if bound is not None and via is None:
        raise Problem("`--wait-up-to` works only with Routemark's launcher, and no launcher answers here. "
                      "Nothing was started.",
                      f"Run {the_same_command(without='--wait-up-to')}: it then waits until the run ends. "
                      "On macOS the user can instead install the launcher in their own "
                      "terminal (it asks them first): `routemark launcher install`; there is no launcher "
                      "for Linux yet.")
    # OBS-9: what the launcher would need to set the wake up, gathered here, before anything is kept. A
    # fact missing is one line and never a stop: the command goes on as it does without `--wake`. The line
    # is said once the launcher has answered, or, with none, just before this command starts the delegate
    # itself (TRIAGE-BUILD row 6): after `--wait-up-to`'s own refusal, which comes first, as without it.
    wake_asked = wake_why = None
    if wake:
        from . import wake as the_wake

        wake_asked, wake_why = ((None, "No launcher answers here.") if via is None
                                else the_wake.asked_for(controller))
    home = state.open_home()

    run_id, record_dir = state.new_run(home)  # the first write: a home that cannot be written is said there
    if hidden_commands or scripts:
        # Written where the judgement will look for it, and nowhere else. The
        # prompt is built from the contract alone, so nothing here reaches the
        # delegate. Before the record, so that a record saying this attempt has
        # some is never on disk without the file it names.
        for name, script in scripts:
            (record_dir / HIDDEN_SCRIPTS).mkdir(exist_ok=True)
            (record_dir / HIDDEN_SCRIPTS / name).write_bytes(script)
        (record_dir / HIDDEN).write_text(_hidden_toml(hidden_commands, [name for name, _ in scripts]))
    kept_contract = {name: [credentials.redact(v) for v in value] if isinstance(value, list) else credentials.redact(value)
                     for name, value in contract.items()}  # the delegate gets the contract as written; the record does not
    account = {"run": run_id, "project": str(chosen.root.resolve()), "contract": kept_contract,
               # What is kept, not what is run with: see `said_harness` above (SAFE-4).
               "harness": said_harness, "version": None, "provider": said_provider,
               "model": said_model,
               # How much hidden acceptance this attempt has (JUDGE-2). A count, so a later
               # attempt can tell "this run had none" from "this run's has gone missing".
               "hidden": len(hidden_commands) + len(scripts),
               # Which run's directory in the working area holds the private copy this
               # attempt works in. Its own, until it turns out to be carrying a chain on,
               # and then the FIRST run of that chain's -- because a harness session
               # belongs to the directory it began in, and that directory is never renamed.
               "copy_of": run_id, "started": _now(),
               # OBS-1: which process this attempt is, and when that process started, so
               # anybody reading progress can tell whether it is still there without
               # trusting a bare pid, which is reused. Two facts, not a status: what is
               # derived from them, at read time, is whether the attempt is running.
               "delegate_process": progress.this_process()}
    if earlier is None:
        # TEAM-1: the name the project's own file gives it and the organisation it names, as the file
        # stood now, beside the project's path. Facts on the FIRST attempt, where the task is
        # delegated; neither is written where its line is absent or is not a plain word. Nothing in
        # the loop reads them: `project.org_and_name` does, once the project's folder is gone.
        account.update(project.on_record(chosen))
        from . import organisations

        organisations.record_at_start(account)
    if effort is not None:
        # DELEG-4: the level passed to the harness, a fact through the remover as the other names are
        # (SAFE-4). Never a status, and not the level the harness used: that is `effort_applied`, which
        # only the harness's own event can say (its adapter's `read`), written with its other facts.
        account["effort"] = credentials.redact(effort)
    # TEAM-1 format 5 (the founder's yes of 2026-10-18): the containment this attempt was started with,
    # after a floor's raise (TEAM-5), so a run a floor raised says sandboxed. A fact from the start, read
    # by the summary alone; `judge` still goes by the launch's own `fenced`. Records before it hold none.
    account["containment"] = chosen.containment
    if resolved is not None:
        # ROU-200, item 9: the image and the runtime this attempt was started with, facts from the start.
        account["image"] = {"reference": credentials.redact(resolved["reference"]), "id": resolved["id"]}
        # A fact on the record, never run from it (`judge` finds the runtime again): the path redacted, as printed.
        account["runtime"] = {**resolved["runtime"], "command": credentials.redact(resolved["runtime"]["command"])}
    if readable:
        # What this attempt could READ outside its copy, as the project's list stood when it was
        # started: a fact, so that what a past run could reach is on its record. Nothing reads it.
        account["readable"] = [credentials.redact(path) for path in readable]
    if budget is not None:
        # DELEG-11: the budget this attempt holds against, in the delegate's own tokens. A fact
        # on the record from the start, never a status; absent on an attempt given none.
        account["budget"] = budget
    if marks:
        # MEAS-7, Q-17: when the Controller started on this task, what it
        # reckoned doing it itself would cost, and a label for the kind of work.
        # Facts on the FIRST attempt of a chain; every later attempt reads them
        # from there, and nothing here is a status or a value from a fixed list.
        account["task"] = marks
    # OBS-7: the Controller that started this run, recorded the moment it starts so
    # the run can be traced end to end after the session that would otherwise name
    # it is gone. The one source is the Controller saying who it is (`--controller`,
    # which a skill passes); it is never guessed off whichever session file was
    # written last (the founder's decision A, 2026-09-24). Free text (redacted, since
    # a key can be pasted into any flag a person types), never a value from a fixed
    # list, so it is a plain fact and not a status.
    named = controller.strip() if controller and controller.strip() else None
    if earlier is None:
        # On a first attempt the key is always present, so a run that recorded "not
        # known" (None) is told apart from an older record with no field.
        account["controller"] = credentials.redact(named) if named is not None else None
        # Beside the name, the session the one finder names at this moment (`measure.session_at`: by
        # directory, then by time), a fact so that the report need not search later (the founder's yes
        # of 2026-10-08, 9 A). Written only when exactly one is found and spent; `_a_session_to_read`'s
        # checks apply to it when it is read, as to any path on a record. Not looked for on a run
        # delegated by hand, with neither --began nor --estimate: nothing on such a run says a
        # Controller drove it, and the merge charges it nothing (`measure._delegated_by_hand`, the
        # same discriminator); a session written on it would be read at report time.
        # Before the finder, what the Controller told this command (`measure.session_told`; MEAS-7,
        # the founder, 2026-10-10): each Controller names the session that started a command in that
        # command's environment, and it is believed only for the Controller `--controller` names.
        # Where nothing was told, or what was told is not believed or names no file, the finder
        # runs exactly as it did. A told session is said to be one (`controller_session_told`, a
        # fact beside it): the merge reads that session in place of its two rules
        # (`measure._told_session`), where one the finder named here is read as it was before.
        if marks and (marks.get("began") or marks.get("estimate_tokens") is not None):
            found_session = measure.session_told(named)
            if found_session is not None:
                account["controller_session_told"] = True
            else:
                found_session = measure.session_at(chosen.root.resolve(), marks.get("began") or account["started"], named)
            if found_session is not None:
                account["controller_session"] = found_session
    elif named is not None:
        # A continuation records a Controller only when it is told one: a different
        # Controller can carry a chain on (Codex continuing Claude Code's). Told none,
        # it stamps nothing and is read off its chain (`progress._who_started_it`,
        # which finds the nearest attempt that recorded a name).
        account["controller"] = credentials.redact(named)
    if earlier is not None:
        # Facts about this attempt, not statuses: which run it carries on from,
        # and whether it kept that run's session or paid to start again.
        account["after"] = earlier_id
        account["resumed"] = False
        account["new_session"] = False  # DELEG-8: true only when this attempt took a new session as asked
        # DELEG-8: why this is a continuation when it is not a review's findings -- a stop by
        # hand, whose and when, and the instruction. A fact, never a status: the findings of a
        # review need no such line, because `after` names the run whose review holds them.
        because = _the_reason_to_carry_on(earlier_id, earlier, told, budget)
        if because is not None:
            account["continued_because"] = because
    # DELEG-8's second reason: where the branch moved, and what landed on it, read out of the REAL
    # repository before anything is kept, so a repository that cannot say leaves nothing to undo.
    moved = (account.get("continued_because") or {}).get("branch_moved")
    landed = _what_landed(chosen.root, moved["from"], moved["to"]) if moved else None
    # On record before there is a copy to own, and before the earlier run is
    # told anything. Until this exists, the working area this run is about to
    # make belongs, as far as `clean-up` can tell, to no run at all, and
    # `clean-up` takes back what no run owns -- which would be the copy a
    # delegate is working in (MERGE-3, DELEG-2). A record with `started` and no
    # `ended` is a run that has not ended; there is no status field saying so.
    _write(record_dir, account)
    if earlier is not None:
        _the_task_is_carried_on()
    try:
        fenced_in, imaged_in = None, {}
        if imaged and found is not None and earlier is None:
            # ROU-200: the image's place laid out, the copy made in it, and the container checked here, where a
            # sandboxed run's sandbox is, before the run is announced (SAFE-2, 4 A; 3 A of 2026-10-30).
            fenced_in = _imaged_in(run_id, True, record_dir, reach, judge, readable, via, raised, resolved, chosen,
                                   imaged_in, harness=_the_name_inside(found), said=said_harness,
                                   keys_named=getattr(adapter, "keys_named", None),
                                   without_typed=getattr(adapter, "settings_without_typed_values", None))
        if fenced and found is not None and earlier is None:
            # SAFE-2, SAFE-3: a first attempt's sandbox is laid out and CHECKED here, after the record
            # that owns its write root exists and before the run is announced, a copy made or
            # anything started. Refused, this attempt never began and leaves nothing. (A chain
            # carried on is checked under the lock below, where its write root is this attempt's
            # alone to touch.)
            fenced_in = _fenced_in(run_id, True, record_dir, found, reach, judge, readable, via, raised)
        # The first thing said, and only once the record it names is on disk: the
        # Controller runs this in the background, so the id has to reach whoever
        # started it before anything is spent, and `progress` has to answer from
        # this moment on (OBS-1).
        say(f"Run {run_id}. While it is going: `routemark progress --run {run_id}`.")
        if hidden_commands or scripts:
            say(OPEN_PROJECT_HIDDEN_NOTE if chosen.containment == "open" else
                "The hidden acceptance is kept with the run, never in the copy or the prompt.")
        if carried_count:
            added = len(hidden_commands) + len(scripts) - carried_count
            say(f"The hidden acceptance of run {earlier_id} carries across to this attempt: {carried_count} "
                f"command(s)" + (f", with {added} more added here" if added else "") + ". A continuation "
                "adds to it and never drops it; to change what a result is judged against, start a new task.")

        # OBS-8: which other runs are live on this project, who started them, what merged meanwhile
        # and where this task's intended scope overlaps theirs -- worked out from the contracts,
        # said before anything is copied or started. A fact: never a wait, never a stop, and it
        # changes nothing else about the run, which goes ahead beside the others (DELEG-3).
        # Whatever goes wrong while working it out is said in one line, and the run carries on
        # exactly as it would have: a fact that cannot be told must not become the stop OBS-8
        # says it never is.
        leave_out = [known for known in (run_id, earlier_id, (earlier or {}).get("copy_of"))
                     if isinstance(known, str)]
        try:
            live = progress.live_said(progress.live_here(account["project"], contract["scope"],
                                                         leave_out=leave_out))
        except Exception as error:  # noqa: BLE001 -- any failure here is said, never raised
            live = [progress.could_not_say(error)]
        for line in live:
            say(line)

        if not (fenced or imaged):
            found = adapter.look()  # a sandboxed project's harness was looked at above, before anything was kept
        if found is None:
            # FIX-2: a fact Routemark reads exactly -- the harness is not on this machine's PATH --
            # and nothing more. What that means and what to do is said where it is printed
            # (`progress.evidence_said`), with DISC-2's memory of when it last worked here.
            account["harness_not_found"] = True
        else:
            account["version"] = found["version"]  # a fact about this run; never compared (DISC-4)
            work = home / WORK
            work.mkdir(exist_ok=True)
            session = None
            if earlier is None:
                # On a sandboxed project the copy is a directory INSIDE the write root, never the
                # write root itself: the private home beside it must not become part of the result.
                made = (imaged_in["made"] if imaged else
                        copy.make(chosen.root, judge.the_box_of(run_id) / judge.COPY if fenced else work / run_id))
                message = prompt(contract, told_fence, adapter=adapter)
            else:
                # `earlier` is replaced by what that read under the lock found:
                # the findings this attempt is given are the ones on record now.
                made, session, earlier, chain, fenced_in, in_the_copy, took_a_new_session = \
                    _the_same_copy_or_a_fresh_one(
                        earlier_id, adapter, harness, run_id, work, chosen, say, judge,
                        fence=(lambda chain, new: _fenced_in(chain, new, record_dir, found, reach, judge,
                                                             readable, via, raised))
                        if fenced else _the_image_chains_fence(record_dir, reach, judge, readable, via, raised,
                                                               resolved, chosen, imaged_in,
                                                               harness=_the_name_inside(found),
                                                               said=said_harness,
                                                               keys_named=getattr(adapter, "keys_named", None),
                                                               without_typed=getattr(
                                                                   adapter, "settings_without_typed_values", None))
                        if imaged else None, instruction=told, moved=moved, budget=budget,
                        new_session=new_session)
                if session is not None:
                    # MEAS-9: the size of the session carried on, said straight after the sentence
                    # that announced it (the last thing said above) and before the harness starts.
                    # Outside the earlier run's lock: nothing here needs it. Never raises.
                    for line in _the_session_carried_on_said(earlier):
                        say(line)
                account["resumed"] = session is not None
                account["new_session"] = took_a_new_session
                account["copy_of"] = chain  # after the earlier run was told: never two claims at once
                # A delegate in a new session has none of the last attempt's memory, so it is told which
                # paths that attempt changed, and whether its copy starts with them (`in_the_copy`).
                changed = None if session else earlier.get("judgement", {}).get("changed")
                review = earlier.get("review")
                review = review if isinstance(review, dict) and review.get("verdict") in SENDS_SOMETHING_BACK else None
                because = account.get("continued_because") or {}
                told_text = (told or {}).get("text")
                if "held" in because and moved is not None:
                    # DELEG-11 and DELEG-8 together: the catch-up is what matters to the work, and
                    # the hold is said first in the instruction's place, with the instruction after it.
                    told_text = _held_lead(because["held"], budget) + (f"\n\n{told_text}" if told_text else "")
                if moved is not None:
                    message = catch_up_prompt(contract, moved, landed, earlier.get("target_branch"),
                                              fresh=session is None and not in_the_copy,
                                              instruction=told_text, review=review, changed=changed,
                                              fenced=told_fence, adapter=adapter, in_the_copy=in_the_copy)
                elif "held" in because:
                    # DELEG-11: told it was held and may go on; no instruction is needed.
                    message = hold_prompt(contract, because["held"], budget, told_text, changed, told_fence,
                                          review=review, adapter=adapter, in_the_copy=in_the_copy)
                elif "continued_because" in account:
                    # Read off the record as it stands under the lock, the same one just checked.
                    stop = _the_stop_by_hand(earlier)
                    message = instruction_prompt(
                        contract, stop[1] if stop else None, told["text"], changed, told_fence, review=review,
                        asked=_the_question_it_asked(earlier), adapter=adapter, in_the_copy=in_the_copy)
                else:
                    message = findings_prompt(contract, earlier["review"], changed, told_fence, adapter=adapter,
                                              in_the_copy=in_the_copy)
            if imaged:
                # The founder's 5 A of 2026-10-31: on an image run the version recorded is the harness's INSIDE the
                # image, as its self-check's container read it, in place of the Mac's; None where it did not say.
                account["version"] = imaged_in.get("version")
            account.update(copy=str(made["copy"]), start_commit=made["start_commit"],
                           # MERGE-1: the branch in the REAL repository this attempt started from, which
                           # the merge must find still at start_commit. The copy's own branch name is
                           # not it -- a detached HEAD here still gets one -- and is not kept at all:
                           # nothing in Routemark ever read it (founder, 2026-09-21). Down a chain
                           # these are the FIRST attempt's: that is where the work started from --
                           # save that an attempt carried on because the branch moved starts from
                           # where it moved to, which is what its change is read against. A fresh
                           # copy that starts with the judged result keeps them as the chain's copy
                           # would: the result in it is a change against that start.
                           target_branch=made["target_branch"])
            _write(record_dir, account)  # the copy exists: the record says which one, before work starts
            say(f"Handing the task to {said_harness} ({said_provider}/{said_model}) in a private "
                f"copy at {made['copy']}.")
            if fenced:
                # Charter principle 3, briefly: what this sandbox does and does not cover, from
                # the one place the words are held. Never said on an open project.
                for line in sandbox.what_is_said({said_harness: reach}, readable=readable, starting=said_harness):
                    say(line)
                for sentence in reach.get("said") or []:
                    # The adapter's own sentences (the contract's "said"): what of the user's the harness also
                    # reads that the sandbox does not show, and whose decision it is. Facts, through the remover.
                    say(credentials.redact(str(sentence)))
                # SETUP-2's one exception (ROU-186): where the run's key goes, in one line. When the proxy keeps
                # it outside, that line is said in place of ROU-181's, whose way through it already is.
                outside, where_the_key_goes = _the_key_said(adapter, said_harness, said_provider)
                if outside:
                    say(where_the_key_goes)
                elif not reach.get("login"):
                    # ROU-181: no login is granted (the harness named no file): said, never a stop. The way
                    # through is the provider's own variable, which the delegate is given with the rest of
                    # the environment (`_started_in`; SHEET 4 of 2026-10-18, words only).
                    say(f"{said_harness}'s own commands named no login file, so the delegate runs with none of "
                        "your saved logins. A login reaches it as the provider's environment variable you export "
                        "yourself (the harness's skill names the variable for each provider) in the shell you start your "
                        "Controller from: the delegate is given the environment Routemark runs in. Without one, a "
                        "model that needs a login will fail as not logged in.")
                if not outside:
                    say(where_the_key_goes)
                if chosen.readable_under_checks:
                    say(f"Note: {chosen.root / project.FILE} has a `{project.READABLE}` list under [checks], "
                        "where Routemark does not read it, so it grants nothing. Move that line above the "
                        "[checks] line.")
            elif imaged:
                # ROU-200 (5 A of 2026-10-30): "Every image run prints what went in, as `sandbox.what_is_said` does
                # for the Mac fence." One line, the key's sentence in it; nothing is inherited, so no key is inside
                # unless the proxy carries it.
                way = _the_way_through_the_proxy(adapter, said_provider)
                key = image.key_said(way, way is not None and proxy.exported(way["variable"]), said_provider,
                                     said_harness)
                for line in image.what_is_said(said_harness, fenced_in, readable, key,
                                               imaged_in.get("unchecked") or [], imaged_in.get("version")):
                    say(line)
                if chosen.readable_under_checks:
                    say(f"Note: {chosen.root / project.FILE} has a `{project.READABLE}` list under [checks], "
                        "where Routemark does not read it, so it grants nothing. Move that line above the "
                        "[checks] line.")
            # A fenced run is said so to the adapter where its answer says the harness has a private server
            # for one run (`standalone`, asked of the harness's own help, never of its version); only a
            # harness that can run sandboxed gets this far fenced (`_what_a_sandboxed_harness_must_reach`).
            private = fenced and bool(reach.get("standalone"))
            private = private or (imaged and bool(reach.get("standalone")))  # a container's run too (ROU-200)
            asked = {**({"session": session} if session else {}), **({"sandboxed": True} if private else {}),
                     **level}
            argv, feeding = adapter.command(found["executable"], message, provider, model, **asked)
            if via is None:
                # No launcher: this process carries the attempt out itself, as it always has.
                if wake_why is not None:
                    from . import wake as the_wake

                    say(the_wake.not_set_up_said(wake_why))
                _carry_out(account, record_dir, made, argv, feeding, adapter, session, say, fence=fenced_in,
                           budget=budget)
                if "interrupted" in account:
                    # The founder's decision A (2026-09-26): whether a terminal was on this command's
                    # standard input is the fact that tells a person's stop from a tool's signal. A plain
                    # key inside the fact, written by this path alone: a stop the launcher's child
                    # carries out was carried to it on purpose (`routemark stop`, or a terminal's Ctrl-C).
                    account["interrupted"]["terminal"] = _a_terminal_on_standard_input()
            else:
                _prepare_for_the_launcher(record_dir, found, argv, session, fenced_in, budget,
                                          claims_a_chain=_claims_a_chain(account))
                account = _handed_to_the_launcher(via, run_id, record_dir, argv, feeding, say,
                                                  up_to=bound, up_to_said=wait_up_to, wake_asked=wake_asked,
                                                  wake_why=wake_why)

    except Problem as problem:
        # The record exists and no harness has run: this attempt ends here, as Routemark's own
        # failure, so that `report` counts it and `attribute` takes it (the trial of 2026-09-23).
        if _ended_before_the_harness(account, record_dir, problem):
            problem = Problem(problem.message, f"{problem.next_action} {progress.attribute_line(run_id)}")
        raise problem

    if via is None or found is None:
        _finish(account, record_dir, say)  # a launched attempt was finished by the launcher's child
    if "held" in account:
        # DELEG-11: the record is whole first, and only then does this attempt end with the hold's
        # words and exit 3 (`errors.Held`, a Problem of its own kind: `main` gives it that code).
        # Not judged in place: a held run is the Controller's to judge, carry on or stop.
        raise Held(*_what_a_hold_says(account), account=account)
    if "interrupted" in account:
        # The record is whole first, and only then does this attempt end
        # loudly. Nothing here is a hard stop: the task can be delegated again,
        # which is what makes it a Problem and not a Refusal.
        raise Problem(*_what_a_stop_by_hand_says(account))
    return account


def _how_it_was_stopped(stopped: dict) -> str:
    """How a run was stopped, in words that follow "Run X": a person's stop, or a signal with no terminal.

    `terminal` False is the founder's decision A (2026-09-26): a signal that reached the
    `routemark delegate` command while its standard input was not a terminal is stated as that, and
    never called a person's. A fact with no `terminal` key (`routemark stop`'s `stopped`, a stop the
    launcher's child carried out, a record from before) reads as it always did.
    """
    at, by = credentials.redact(str(stopped.get("at"))), credentials.redact(str(stopped.get("by")))
    if stopped.get("terminal") is False:
        return f"was ended when its `routemark delegate` command was signalled ({by}) at {at}, without a terminal"
    return f"was stopped by hand at {at} ({by})"


def _what_a_stop_by_hand_says(account: dict) -> tuple[str, str]:
    """The delegate's own closing words after a person stopped it: what happened, and the next step.

    The same rule `routemark stop` follows, from the same helpers: a run that
    did work (`diagnose.did_work`, the one answer) is offered `judge` and the
    continuation that changes its course, filled in, and never `abandon`; a run
    that did no work is offered `abandon` and delegating the task again. A
    Ctrl-C at the delegate is as much a stop by hand as `routemark stop` is
    (DELEG-8).

    After the stop's own sentence, a line each, what an attempt that did work used (MEAS-9, the
    founder, 2026-10-11): `progress.used_said`'s sentences, the one place they are worded, as a
    hold's words carry them (`_what_a_hold_says`). Then each question its delegate asked through
    its ask folder that nobody answered, a line each (`_what_it_asked_that_nobody_answered`), as
    `wait` says them after the stop's own words. They are part of the stop's message, so they go
    out through the one place a stop is put into words (`cli._as_said`) and no other. A sentence
    that cannot be worked out is left out, on its own, and it never raises: the stop's own words
    are exactly what they were. A run that did no work is said nothing new of its usage.
    """
    from .stop import _a_change_of_course, _next_after_a_run_that_is_over, _the_blanks_in_a_change_of_course

    run_id, stopped = account["run"], account["interrupted"]
    next_command = _next_after_a_run_that_is_over(run_id, account)
    if diagnose.did_work(account):
        change = _a_change_of_course(run_id, account)
        then = (f"Then `{next_command}` to read what it did. To change its course instead: `{change}`."
                f"{progress.and_without_its_session(account, change)} {_the_blanks_in_a_change_of_course(account)}")
        used = progress.used_said(account)
    else:
        then = f"It did no work, so `{next_command}` and run {the_same_command()}."
        used = []
    return ("\n".join([f"Run {run_id} {_how_it_was_stopped(stopped)}. {account['harness']} was "
                       "stopped with it, and what it said up to then is kept.", *used,
                       *_what_it_asked_that_nobody_answered(account)]),
            f"See what it got to with `routemark progress --run {run_id}`. {then}")


def _what_it_asked_that_nobody_answered(account: dict) -> list[str]:
    """Each question the delegate asked through its ask folder that nobody answered, a line each, for
    the delegate's own closing words after a stop by hand or a hold.

    The parked row of 2026-10-09, closed in the speed round of 2026-10-14 (the founder's 4 B): those
    words said nothing of a question still open, where `wait` and `progress` did. The SAME builder
    `wait` says them by after the stop's own words, and `waiting.ended_said` for a run that ended by
    itself or was held (`waiting.unanswered_said`), over the RECORD this command holds: the questions
    as `progress.read` adds them (`progress._the_questions`, off the record once the run has ended),
    the record's project and session, and no kept log parsed again for it (the speed round's review,
    2026-10-15). The sentence is `progress.question_said`'s, with the continuation that carries the
    run on with the answer, and a question already answered is not said. The words are the
    delegate's own, quoted as data there, and they leave through the one place a stop is put into
    words (`cli._as_said`): a new place they are printed, with a guarantee test and a mutation row
    of its own (`tests/guarantees/test_safe_4_delegate_stop_question_guarantees.py`).

    NEVER A POINT OF FAILURE, as MEAS-9's sentences are not: an entry of the record's list that is
    not an object is passed over there, and whatever else goes wrong reading the run leaves these
    lines out, with the stop's or the hold's own words exactly what they were. Nothing is raised.
    """
    from . import waiting  # waiting reaches progress and diagnose, never this module

    try:
        told = {**account, **progress._the_questions(account["run"], account)}
        return waiting.unanswered_said(account["run"], told)
    except Exception:  # noqa: BLE001 -- an alert, never a point of failure: anything at all is "left out"
        return []


def _what_a_hold_says(account: dict) -> tuple[str, str]:
    """The delegate's own closing words after a hold (DELEG-11): what happened, and the three ways on.

    The fact as `progress` says it (`progress.hold_said`, the one place), then `judge` for a run that
    did work (`diagnose.did_work`, the one answer, through `stop._next_after_a_run_that_is_over`,
    the one answer to what is next), not run here; then "approve more" and "stop with a reason",
    each filled in with its blanks said beside it (`progress.hold_next_said`).

    After the hold's own sentence, a line each, what the attempt used (MEAS-9, the founder,
    2026-10-11): `progress.used_said`'s sentences, the one place they are worded, as `wait` says them
    of a held run through `waiting.ended_said`. These words never came through there. Then each
    question its delegate asked that nobody answered, a line each, as `waiting.ended_said` says them
    of a held run (`_what_it_asked_that_nobody_answered`, the same builder). A sentence that cannot
    be worked out is left out, on its own, and it never raises: the hold's own words are exactly
    what they were.
    """
    from .stop import _next_after_a_run_that_is_over

    run_id = account["run"]
    next_command = _next_after_a_run_that_is_over(run_id, account)
    if diagnose.did_work(account):
        then = f"It did work: `{next_command}` reads what it did, and is not run here. "
    else:
        then = f"It did no work, so `{next_command}`. "
    return ("\n".join([f"Run {run_id} was {progress.hold_said(account['held'], account['harness'])}",
                       *progress.used_said(account), *_what_it_asked_that_nobody_answered(account)]),
            f"See what it got to with `routemark progress --run {run_id}`. {then}"
            + " ".join(progress.hold_next_said(run_id, account.get("project"), account)))


def _claims_a_chain(account: dict) -> bool:
    """Whether this attempt took over the chain's copy (`copy_of` names another run), session or none.

    Such an attempt is written onto the run it carries on (`resumed_as`), so the same `--after` would
    meet that run's own stop: a new session in the chain's copy (`--new-session`) is one, as a
    resumed session is.
    """
    return isinstance(account.get("copy_of"), str) and account.get("copy_of") != account.get("run")


def _carry_out(account: dict, record_dir: Path, made: dict, argv: list[str], feeding: str | None, adapter,
               session: str | None, say, fence=None, stopped: list[str] | None = None,
               budget: int | None = None) -> None:
    """Launch, drain, scan and read one prepared attempt, onto `account` (DELEG-10's split).

    Everything before this -- the project file, the record, the copy, the
    sandbox checked, the harness found on the user's own PATH -- is done by
    `run`, in the process of whoever asked. This is the rest, and it runs in
    one of two places: in that same process when no launcher answers, exactly
    as it always has, or in the process Routemark's launcher starts as its own
    child (`carry_out_for_the_launcher`), so that the delegate is not the
    Controller's descendant. Either way the words it says, the record it
    leaves and the one rule for a failure are the same.

    `stopped` is a stop that came before this was reached, if any. `budget` is the attempt's
    budget in the delegate's own tokens (DELEG-11), or None: with one, `_Hold` reads the run as
    it goes and ends the harness the way a person's stop does when it is passed.
    """
    run_id, earlier_id = account["run"], account.get("after")
    said_harness, said_provider, said_model = account["harness"], account["provider"], account["model"]
    # OBS-4: the folder the delegate asks its Controller through, owner-only, made before the harness
    # starts and named to it in one variable. Derived from the state home and this run's id, beside
    # the copy and never in it. A folder that cannot be made is as loud as a copy that cannot be.
    try:
        asking = asks.made_for(run_id, account)
    except OSError as error:
        # The same command only on a fresh copy, as for the launcher (`_prepare_for_the_launcher`).
        raise Problem(
            f"The folder run {run_id}'s delegate would ask its questions through could not be made: "
            f"{credentials.redact(str(error))}. Nothing was started.",
            "Fix what that names (it is usually a full disk, or permissions on Routemark's state home) and "
            + ("delegate the task again." if session or _claims_a_chain(account)
               else f"run {the_same_command()}.")) from None
    began = time.monotonic()
    stopped = [] if stopped is None else stopped
    # Held from before the harness starts until Routemark's own checks are done, so that no instant
    # between the two is left to Python's default, which would end this process before the
    # harness's facts are on the record. `_launch` puts its own in place while the harness runs.
    finishing = _Finishing(stopped, say)
    holding = _Hold(budget, adapter, stopped) if budget is not None else None
    with _while_a_person_can_stop_it(finishing.answer), _the_sandbox_watched(fence) as watch:
        # What the harness says goes into the run's log AS IT ARRIVES, redacted
        # on the way (SAFE-4, OBS-1). That file is the progress readout while the
        # run is going and the log that is kept afterwards: there is only one,
        # and nothing raw is ever written anywhere. A harness whose stream repeats
        # itself says, through its adapter, what of each line is kept at all; the
        # log, the facts read below and the scan are all of what is kept.
        # SETUP-2's one exception (ROU-186): on a sandboxed attempt whose harness covers this provider, the key
        # stays outside and the proxy carries it, for the harness's lifetime and not a moment after, however
        # the harness ends. Anything else goes exactly as it always has.
        launched: dict = {}  # on an image run, what the runtime answered when its container was stopped
        with _the_key_kept_outside(adapter, account["provider"], fence, say) as keyed:
            exit_code, whole, output, errors, stopped_by = _launch(
                argv, feeding, made["copy"], record_dir, say, **({"fence": fence} if fence is not None else {}),
                stopped=stopped, asking=asking, kept_of_a_stream=getattr(adapter, "kept_of_a_stream", None),
                holding=holding, harness_name=account["harness"], keyed=keyed, facts=launched)
        if keyed is not None:
            # The founder's 2 A of 2026-10-30: the proxy's count, a fact of the run beside its others, written
            # with them below; the Controller names the cause of a zero.
            account["proxy"] = _the_proxy_kept(keyed, _the_way_through_the_proxy(adapter, account["provider"]))
        finishing.harness_ended = True
        # The harness's facts go onto the record THE MOMENT IT ENDS, before anything of Routemark's
        # own (the MacBook trial of 2026-09-29, and its P0: a stop that landed in the five minutes of
        # Routemark's own checks after a web run ended `routemark delegate` before these were
        # written, so `diagnose.did_work` -- the one answer -- read the run as one that did nothing,
        # and `stop` offered `abandon`, which reclaims the copy holding the delegate's work).
        # `harness_ended` is when it ended, a fact with a time and never a status, taken here, first:
        # while it stands and the record has no `ended`, Routemark is finishing its own checks of the
        # copy, and `progress`, `wait` and `stop` say so.
        harness_ended = _now()
        account["seconds"] = round(time.monotonic() - began, 1)
        account["exit_code"] = exit_code
        if stopped_by == HELD and holding is not None and holding.held is not None:
            # DELEG-11: the run was held at its budget. A fact with a time -- when, the budget,
            # the usage then, the step -- the way a stop by hand is, never a status, and not
            # `interrupted`: nobody stopped it. Not a failure (`diagnose.failed`), and not counted.
            # Through the remover as the record's other structures are (SAFE-4).
            account["held"] = credentials.redact_all_said(holding.held)
        elif stopped_by is not None:
            # Q-16: a person stopped this. A fact with a time, the way a merge
            # or an abandonment is, and not a status: nothing reads it to decide
            # anything. It is not sorted into a failure category and it is
            # nobody's fault: it is not a failure (`diagnose.failed`) and nobody attributes it.
            account["interrupted"] = {"at": harness_ended, "by": stopped_by}
        if "container" in launched:
            # ROU-200 (4 A of 2026-10-30): the container stopped by its name, as the runtime answered. A fact.
            (account.get("interrupted") or account.get("held") or account)["container"] = launched["container"]
        # The harness's own words, read ONCE, on the raw text: the session, the usage, `last_step`,
        # `harness_error` and the final message, what `diagnose.did_work` reads; the session also
        # names this run's own in the scan below. What the record keeps of them goes through the
        # remover as what it is, a small structure (SAFE-4), each of its words in the form the stream
        # carried them (`redact_said`), so the record keeps what it kept when they were read off the
        # redacted stream (the round's second fix pass). The output itself is never put through
        # it a second time (the founder, 2026-10-06: "exit facts first then the redaction"): every
        # line already went through it as it arrived, and nothing kept or shown reads the output
        # after this. On a real Prime run's 374 MB log that second pass put these facts on the record
        # 24 minutes after the harness had ended. Nothing delays the write now but this one read.
        read = adapter.read(output)
        this_run_session = read.get("session")
        said = credentials.redact_all_said(read)
        if "effort" not in account:
            # DELEG-4 as the founder accepted it (the Pi round): "Left out, nothing is passed and nothing is
            # recorded." A harness that names the level of every answer (Pi does) says one whether a level
            # was asked or not; it is kept only BESIDE a level that was passed.
            said.pop("effort_applied", None)
        account.update(said)
        if stopped_by is None and (
                exit_code != 0 or not diagnose.did_work(account) or diagnose.ended_in_error(account)):
            # What the harness said last on its standard error, kept with the other facts of a
            # failure (below, where the rest of it is said), quoted as data and never read for a cause.
            # Cut from standard error redacted WHOLE, not redacted after the cut: a key block's body
            # lines say nothing of being one on their own, its header is many lines up, and the last
            # few lines of a block were kept whole when they were redacted alone (the F2 round's
            # test). Standard error is small (23 lines on the 374 MB Prime run); the output is not.
            said_last = _the_last_lines(credentials.redact(errors))
            if said_last:
                account["said_on_stderr"] = said_last
        account["harness_ended"] = harness_ended
        if isinstance(fence, image.Image):
            # ROU-200, item 7 (7 A of 2026-10-30): which of the user's MCP servers the harness's own log says it
            # connected, by server name, read by the adapter from the private home (never a tool's content).
            # Only the logs written since this attempt's record began are its own (a continuation's private home
            # keeps the earlier attempts' logs too).
            try:
                began_at = datetime.fromisoformat(account["started"]).timestamp()
            except (KeyError, TypeError, ValueError):
                began_at = None
            found_servers = image.mcp_servers(fence.home, getattr(adapter, "mcp_log", None), since=began_at)
            if found_servers is not None:
                account["mcp_servers"] = found_servers
        _write(record_dir, account)
        finishing.facts_are_kept()
        _what_the_sandbox_refused(account, record_dir, watch, fence, made["copy"])
        _check_what_the_attempt_left(account, made, whole, this_run_session, say)
    if "interrupted" not in account and "held" not in account and (
            exit_code != 0 or not diagnose.did_work(account) or diagnose.ended_in_error(account)):
        # This attempt failed: its exit code said so, or it did no work, or its last call ended in
        # the harness's own error (`diagnose.failed`, the one reading, once the record has ended;
        # these are its three halves). FIX-2 as the founder reworded it on
        # 2026-09-24: "When a run fails, or ends having done no work, Routemark states what it
        # saw and names no cause". Until then this was also where a cause was picked, by
        # matching words anywhere in what the harness printed; the night's quota was called
        # "not logged in" off words inside a file the delegate had read. Nothing is picked
        # now and no words decide anything: the facts are on the record (the exit code, the
        # adapter's `harness_error` and `last_step`, the kept log) and the Controller names
        # the cause. What the harness said last on its standard error is kept beside them,
        # quoted as data: for a harness that fails before it has any event to report, it is
        # the only thing it said about why (`said_on_stderr`, written with the facts above).
        if session and not diagnose.did_work(account):
            # DELEG-8, principle 3: this attempt was to carry a session on and did nothing,
            # so what to do next is not "retry". Only when this attempt DID NOTHING
            # (`diagnose.did_work`, the one answer): a continuation that worked and then
            # failed -- a provider's quota after 43 steps, the rounds 2 and 3 dogfood -- has
            # its work in the chain's copy, and abandoning takes that copy with it. Such a
            # run is offered `judge` first, `stop`'s one rule, by what the command prints.
            say(f"This attempt was to carry on run {earlier_id}'s {said_harness} session "
                f"{credentials.redact(session)}, and it did no work. Nothing of the chain is lost: the "
                f"private copy at {made['copy']} is as run {earlier_id} left it. If {said_harness} cannot "
                f"carry that session on, abandon this attempt (`routemark abandon --run {run_id}`) and "
                f"then delegate again with `--after {earlier_id}`, which makes a FRESH attempt -- give "
                "it a different --harness if this one cannot carry the session. Until this attempt is "
                f"abandoned, run {earlier_id} is the one it is carrying on and cannot be carried on again.")


@contextlib.contextmanager
def _the_sandbox_watched(fence):
    """macOS's record of what `fence` refuses, read from before the harness starts (root cause 4).

    Yields the watch (`sandbox.watching`: what it keeps is the one rule's, a check's and a
    delegate's alike), or None on an open project, which has no sandbox and is given nothing new.
    Its reader is stopped on the way out however this ends, so it never outlives the run; and it
    never outlives THIS process either, however that ends (`sandbox._LIFELINE`).
    """
    watch = None if fence is None or isinstance(fence, image.Image) else sandbox.watching(fence)
    try:
        yield watch
    finally:
        if watch is not None:
            watch.ended(read=False)  # after a read, nothing more


def _what_the_sandbox_refused(account: dict, record_dir: Path, watch, fence, copy_dir) -> None:
    """On a sandboxed project, the sandbox's facts beside an attempt's exit code (root cause 4).

    For EVERY attempt (the founder's 2 A, 2026-10-08): what macOS recorded the sandbox refusing
    while the harness ran, as macOS wrote it (`refused_by_the_sandbox`). For one that FAILED, also
    which entries of the harness's PATH are under the user's real home, where the sandbox reads
    only what the project lists as `readable` (`path_under_your_home`). Plain facts with no
    status, written the moment they are read. Failure is `diagnose.failed`'s one reading, of the
    record as it will end; a run a person stopped, or one held at its budget, did not fail.
    Routemark names no cause, and an open project's attempt is given neither.
    """
    if watch is None:
        return
    account["refused_by_the_sandbox"] = watch.ended(read=True)
    if diagnose.failed({**account, "ended": account["harness_ended"]}):
        account["path_under_your_home"] = sandbox.under_the_home(
            fence.environment(_started_in(copy_dir)).get("PATH"))
    _write(record_dir, account)


class _Finishing:
    """What Ctrl-C or `kill` on the process carrying an attempt out does OUTSIDE `_launch`'s own handler.

    Before the harness has ended (the instant before `_launch` puts its handler in place, and the
    instant after it takes it away) a stop goes onto `stopped`, the list `_launch` reads, exactly
    as the launcher's child's early handler does. Once the harness has ended, Routemark is
    finishing its own checks of the copy and there is no harness left to carry a stop to: the
    first is noted and nothing more, so the record ends whole; a second is a person saying it
    again, and ends this process the way a stop always could, but never before the harness's facts
    are on the record. They are written the moment it ends, with nothing before the write but the
    adapter's one read of what it said (`_carry_out`, the F2 round: until then the whole output
    went through the remover first, 24 minutes on a 374 MB log); a second stop that comes sooner
    waits for them (`facts_are_kept`), so what `diagnose.did_work` reads is right.

    The first is answered with one line, `FINISHING_SAID`, so a person at the terminal is not left
    wondering why nothing happened. It is said from a signal handler: a line that cannot be said
    then (a print already under way on the same stream, a closed log) is let go, never raised.
    """

    def __init__(self, stopped: list[str], say=lambda _line: None):
        self.stopped, self.after, self.harness_ended, self.say = stopped, [], False, say
        self.facts_kept = False

    def answer(self, number, _frame) -> None:
        name = signal.Signals(number).name
        if not self.harness_ended:
            self.stopped.append(name)
            return
        self.after.append(name)
        # A second stop ends this process only once the harness's facts are on the record: before
        # that, ending it would lose them, and `diagnose.did_work` would read a run that did work as
        # one that did nothing (Codex's round on 0.1.0b10: two stops between the harness ending and
        # the first write). One that came too early is honoured by `facts_are_kept`.
        if len(self.after) > 1 and self.facts_kept:
            self._end(number)
        with contextlib.suppress(RuntimeError, OSError, ValueError):
            self.say(FINISHING_SAID.format(name=name))

    def facts_are_kept(self) -> None:
        """Called the moment the harness's facts are written: a second stop that already came ends it now."""
        self.facts_kept = True
        if len(self.after) > 1:
            self._end(signal.Signals[self.after[-1]])

    @staticmethod
    def _end(number) -> None:
        signal.signal(number, signal.SIG_DFL)
        os.kill(os.getpid(), number)


FINISHING_SAID = ("{name}: the harness has ended, so there is nothing left to stop; Routemark is finishing its "
                  "own checks of the copy, and the run's record ends when they do.")


def _check_what_the_attempt_left(account: dict, made: dict, whole: str, this_run_session: str | None,
                                 say) -> None:
    """Routemark's own checks once the harness has ended: SAFE-4's scan, and what the delegate asked."""
    run_id = account["run"]
    # `whole` and not the two streams side by side: what is scanned is what
    # WOULD have been kept had nothing been removed, in the order it arrived.
    # A value made of one stream's last words and the next stream's first is
    # in neither stream on its own, and a scan of each would call it clean.
    account["credential_scan"] = _scan(made["copy"], whole, say, this_run_session,
                                       project_root=account["project"],
                                       start_commit=made["start_commit"])
    # OBS-4: what the delegate asked through its folder, and each answer it was given, as the folder
    # holds them now the harness has gone. Facts with times, redacted and capped as they are read;
    # never a status, and not declared in `state.RECORD_KINDS`. Only a run that asked carries it.
    questions = asks.questions_of(run_id, account)["questions"]
    if questions:
        account["questions"] = questions


_STDERR_LINES, _STDERR_CAP = 5, 300  # the most of a harness's standard error a record keeps: a few lines


def _the_last_lines(errors: str) -> list[str]:
    """The last few non-empty lines of what the harness said on standard error, already redacted, each cut short.

    Words, kept as data and never read for a cause (FIX-2). The whole of it is in the kept log.
    """
    lines = [line.strip() for line in (errors or "").splitlines() if line.strip()][-_STDERR_LINES:]
    return [line if len(line) <= _STDERR_CAP else f"{line[:_STDERR_CAP]} ..." for line in lines]


def _ended_before_the_harness(account: dict, record_dir: Path, problem: Problem) -> bool:
    """A Problem once the record exists and before any harness ran: the record ends, with Routemark's own words.

    The MacBook trial of 2026-09-23: an attempt whose clone failed had a record and nothing else,
    so Routemark's own failure was neither counted nor attributable, and the charter's share of
    failures that were Routemark's read 0.0% with one of Routemark's among them. The record now
    ends, with no exit code (no harness ran to give one), so `diagnose.failed` reads it as a
    failure, `report` counts it and `attribute` takes it. What Routemark said is kept as the fact
    it is, `before_the_harness`. Whose failure it was is the Controller's to record (FIX-6): a full
    disk is the environment's, not Routemark's. A harness that ran keeps its own ending.

    Returns whether this call is the one that ended the record (F43a): the caller then owes the
    Controller the same attribute line `evidence_said` would now give for it, on the Problem it
    raises, so the two can never read differently.

    Decided on the record AS IT IS ON DISK, read here and now (the round of 2026-10-04, F1): the
    caller's `account` can be stale. Once the launcher has been asked, its agent writes the
    delegate's process and its own facts onto the record, and the launcher's child the harness's.
    A record that has ended, has an exit code or did work is left exactly as it is. So is one that
    names another process as its delegate which the one liveness rule does not say is gone: that
    process owns the record and will end it. Ended here, it is the record from disk with the two
    facts added, so nothing another process wrote is lost.
    """
    if "ended" in account or "exit_code" in account or diagnose.did_work(account):
        return False
    on_disk = _read_the_record(record_dir)
    if not isinstance(on_disk, dict):
        return False  # the attempt left nothing (a sandbox that could not be laid out): nothing to end
    if "ended" in on_disk or "exit_code" in on_disk or diagnose.did_work(on_disk):
        return False
    process = on_disk.get("delegate_process")
    if ("delegate_process" in on_disk and not _this_process_is(process)
            and progress._is_alive(process) is not False):
        return False
    # What only the caller knew so far (the Routemark version, between the harness being found and the
    # next write) is kept; wherever the disk holds a fact too, the disk's is the one kept.
    on_disk = {**account, **on_disk}
    on_disk["before_the_harness"] = credentials.redact(
        filled_in(f"{problem.message} {problem.next_action}", _the_same_delegate_command))
    on_disk["ended"] = _now()
    _write(record_dir, on_disk)
    _the_end_is_on_the_record()
    return True


def _the_end_is_on_the_record() -> None:
    """An attempt's end is on its record: its numbers go now, the way a finished task's row goes (TEAM-1,
    reworded for M4b; TEAM-4). The sender is started as `merge`'s is (`organisations.trigger`): after the
    record is written and never before, printing nothing and waiting for nothing; with no organisation
    connected it starts nothing. Every way an attempt ends comes through here: its ordinary end, a hold, a
    stop by hand and the launcher's child all end in `_finish`, and an attempt Routemark ended before its
    harness ran in `_ended_before_the_harness`.
    """
    from . import organisations

    organisations.trigger()


def _the_task_is_carried_on() -> None:
    """The record of an attempt that carries a task on is written: the attempt before it is no longer the
    task's latest, so whatever line it had (a review it waits on, a question nobody answered) has left
    what an organisation is sent, and the document goes now (TEAM-1, the founder's A of 2026-10-13;
    TEAM-4). Until then the organisation's queue showed the earlier run as waiting for the whole length
    of the new attempt, and carrying a run on is the only way to answer a question once its run has
    ended. The sender is started as an attempt's end starts it, by the same call
    (`organisations.trigger`): once the record is first written and never before, printing nothing and
    waiting for nothing; with no organisation connected it starts nothing, and nothing it does can stop
    or slow the attempt. A first attempt carries nothing on and starts none here.
    """
    from . import organisations

    organisations.trigger()


def _this_process_is(process) -> bool:
    """Whether a record's delegate process is the process asking: the command that owns the record, ending it."""
    return isinstance(process, dict) and process.get("pid") == os.getpid()


def _the_same_delegate_command(without: str | None) -> str:
    """A stop's place for the same command (`errors.the_same_command`), in what a run keeps or its launcher says.

    Kept words are read later, by `progress`, where "the same command" is no longer `delegate`; and
    neither a record nor the launcher's child has the command line as it was typed (a record gets no
    field for it). So the place names the command in words.
    """
    return "the same `routemark delegate` command again" + (f" without `{without}`" if without else "")


def _finish(account: dict, record_dir: Path, say=lambda _line: None) -> None:
    """The attempt's end, written whole: when, and what did real work here (DISC-2).

    No attribution is written here (FIX-6: "Routemark attributes nothing by itself"). A failure is
    the Controller's to attribute, with `routemark attribute`, and until then it is unattributed.

    `discover.remember` is asked BEFORE the record is written, so a run that did real work gets
    its `ended` fact and exit code whatever `remember` does (the fix round, 2026-09-27: invalid
    UTF-8 in a used file once raised THROUGH here and left the record unfinished, a run that
    plainly succeeded looking like one still in progress). Nothing it can raise is let stop that
    write: it is caught, said once as what it is, and the record still ends.
    """
    account["ended"] = _now()
    if diagnose.did_work(account) and "interrupted" not in account and "held" not in account:
        # DISC-2: real work is a run that did work (`diagnose.did_work`, the one answer) and that
        # nobody stopped, and that was not held at its budget (DELEG-11: the same rule, for the
        # same reason) -- never "a run nobody found a cause for". The removed names again:
        # `used` is a record Routemark keeps and `routemark discover` prints back, so a pasted
        # key must not reach it either. A real name is unchanged, so what this machine remembers
        # about what worked is exactly what it was.
        try:
            discover.remember(account["harness"], account["provider"], account["model"],
                              project=account.get("project"), run=account.get("run"),
                              effort=account.get("effort"))
        except Exception as error:  # noqa: BLE001 -- this run's own ending facts must still be written
            say(f"What this machine remembers about what worked here could not be updated: "
                f"{credentials.redact(str(error))}. The run itself still ended normally.")
    _write(record_dir, account)
    _the_end_is_on_the_record()


def attribute(run_id: str, to: str, reason: str, by: str = "the Controller", say=print,
              category: str | None = None) -> dict:
    """FIX-6: whose failure a failed attempt was, read off the evidence and recorded.

    Routemark attributes nothing by itself. The Controller, or the user, reads
    what Routemark states about the attempt (`routemark progress`) and the full
    record where it needs to, and records whose failure it was, and why. It may
    correct an earlier attribution; the record keeps the latest, with who said
    so and why.

    `category` is the one finding category the Controller may name with it
    (TEAM-1 format 5, the founder's yes of 2026-10-18): one of `CATEGORIES`,
    which the command line holds it to, kept in `attributed` beside the reason
    and absent when none was given. The summary sends the word; the reason
    stays on the machine.

    Nothing reads it. No merge, no retry, no recommendation and no check is
    permitted or refused by an attribution: it is the track record MEAS-1 keeps,
    and what nobody can attribute simply never gets one.
    """
    from . import judge  # judge imports this module: asked for here, where the cycle cannot close

    if to not in ATTRIBUTIONS:
        raise Problem(f"{to!r} is not one of the things a failed attempt is attributed to.",
                      f"Use one of: {', '.join(ATTRIBUTIONS)}.")
    # Redacted here, where they come in: both are said as this happens, before
    # anything is written down, and a person pastes what they were reading.
    why, said_by = credentials.redact(str(reason)).strip(), credentials.redact(str(by)).strip()
    if not why:
        raise Problem("An attribution says why.",
                      'Give --reason, for example --reason "it ignored the visible acceptance".')
    if not said_by:
        raise Problem("An attribution says who read the output and decided.",
                      f"Give your name: `routemark attribute --run {run_id} {shlex.quote(to)} --reason "
                      f'{shlex.quote(why)} --by "$YOUR_NAME"`. $YOUR_NAME stands for the name of whoever read '
                      "the output and decided, and goes in place of the variable. Or leave --by out and it is "
                      "the Controller.")
    with judge._locked(run_id, say):
        record_dir, account = judge._read(run_id)  # inside the lock: nothing read here is already stale
        # FIX-6 is about a delegate's failure. Work the Controller did itself is
        # a run (Q-17), so this command meets one, and the share of failures
        # that were Routemark's is over delegations only.
        measure.not_a_delegation(run_id, account, "attribute")
        # DELEG-11: a run held at its budget is stopped with a reason this way too (the founder's
        # shape: "kill it with reason", the attribution recorded today). It is not a failure, and the
        # report does not count it; the reason is the track record's.
        if (not diagnose.failed(account) and "held" not in account
                and (account.get("review") or {}).get("verdict") != "fail"):
            raise Problem(
                f"Run {run_id} has no failed attempt to attribute: it neither failed (a non-zero exit "
                "code, no work done, or a last call that ended in the harness's own error), nor failed "
                "a review, nor was held at its budget.",
                "Attribute a failed attempt, one its review sent back, or a held one to stop it with a "
                "reason. A run that passed, or one still being worked on, has nothing to blame.",
            )
        account["attribution"] = to
        account["attributed"] = {"by": said_by, "why": why, "at": _now()}
        if category in CATEGORIES:
            account["attributed"]["category"] = category
        judge._write(record_dir, account)
    ended = "" if why.endswith((".", "!", "?")) else "."  # F11: a reason that ends its own sentence
    # TEAM-1 format 5: the category, where one was given, said beside whose it was.
    said_to = f"{to}, in the finding category {category}" if category in CATEGORIES else to
    if "held" in account and not diagnose.failed(account) and (account.get("review") or {}).get("verdict") != "fail":
        # DELEG-11's "stop with a reason": the run was held at its budget and did not fail, so the words say
        # that and never "the failure" (Codex's round of 2026-10-09). The report counts no failure for it.
        say(f"Run {run_id} was held at its budget and is stopped with a reason, attributed to the {said_to}, by "
            f"{said_by} -- {why}{ended} This permits and refuses nothing; it is what the track record says, and "
            "the report counts no failure for it (FIX-6, MEAS-1, DELEG-11).")
        return {"attribution": to, **account["attributed"]}
    from . import report  # report reads what this module writes: asked for here, as judge is above

    if report._failed_or_sent_back(account) == "sent_back":
        # The founder's 1 A of 2026-10-08: an attempt its own review sent back is not a failure. Accepted here
        # as it always was; only the words say what the report now calls it.
        say(f"Run {run_id} was sent back by its review, and that is attributed to the {said_to}, by {said_by} -- "
            f"{why}{ended} This permits and refuses nothing; it is what the track record says, and the report "
            "counts it as sent back, not as a failure (FIX-6, MEAS-1).")
        return {"attribution": to, **account["attributed"]}
    say(f"Run {run_id}: the failure is attributed to the {said_to}, by {said_by} -- {why}{ended} This permits and "
        "refuses nothing; it is what the track record says (FIX-6, MEAS-1).")
    return {"attribution": to, **account["attributed"]}


def _write(where: Path, account: dict) -> None:
    """The run's record, written whole or not at all.

    Everything after this reads it, and the judge decides what to look at from
    it. A write interrupted part way through would leave a file that parses as
    a run that never happened, so it is written beside itself and renamed.
    """
    beside = where / "run.json.writing"
    with open(beside, "w") as handle:
        handle.write(json.dumps(account, indent=2) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(beside, where / "run.json")
