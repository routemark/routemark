"""What a run has said so far, and how long it has been saying it (OBS-1, OBS-2).

Two halves of one thing. `Writing` is what `delegate` appends the harness's
words through while the run is going; `read` is what anybody asks afterwards,
or in the middle.

**One file.** The words are appended to `output.log` in the run's own record
directory, redacted before they touch the disk, and that same file is what is
kept when the run is over. There is no second file and nothing is moved at the
end: a progress file that became the log would be one more thing to learn and
one more moment to get wrong (charter principle 9), and a log written only at
exit is what OBS-1 was asking to be rid of. The record directory is made before
the harness is launched and the reclaim never touches it (MERGE-3), so the file
is there from the first moment and stays afterwards.

**Nothing raw, ever.** `credentials.RedactedAsItArrives` sits between the
harness and the file: every line goes through the remover on its way, so there
is no instant at which the harness's own words are on disk, and no temporary
file beside it either (SAFE-4). What is kept in memory is the raw text, for
exactly as long as the credential scan that runs when the attempt stops needs
it.

**`read` states facts and nothing else** (Q-16, the founder: facts only,
nothing stops). Whether an attempt is running or finished is DERIVED here, at
read time, from facts on the record and the state of the process; it is not a
value anybody wrote down. It takes no lock, changes nothing, and never signals
the run: reading how something is going must not be able to get in its way.
There is no threshold here, no opinion and no recommendation. "Nothing has been
said for N seconds" is a fact; "it looks stuck" is the Controller's to say to
the user, not Routemark's.
"""

from __future__ import annotations

import bisect
import json
import math
import os
import re
import shlex
import stat
import subprocess
import sys
import threading
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import asks, credentials, diagnose, harnesses, state
from .errors import Problem

LOG = "output.log"  # in the run's record directory: appended as it arrives, kept afterwards


class Writing:
    """The run's log, appended to as the harness speaks, redacted on the way in.

    Both of a harness's streams go through this one writer, from a thread each,
    so neither can fill its pipe and stop the harness (a reader that finishes
    one stream before starting the other waits for ever on the one it is not
    reading). Each stream assembles its own line, because they are two writers;
    every line reaches the file whole, under a lock, ending in a newline. Two
    streams can therefore never put their words on the same line, and cannot
    between them make a value that neither of them said.

    It also keeps, in memory, what the harness said RAW, in the order it
    arrived and line by line, because that is the text SAFE-4's scan has to
    read when the attempt stops: scanning the two streams separately finds
    nothing in a value that crossed from one to the other. That text is never
    written down.

    `kept_of_a_stream` is the harness's adapter's own function of that name, or
    None for a harness that has none: what of each line is kept at all, asked
    once for each stream. What it leaves out reaches neither the file nor the
    memory, so a stream that repeats itself costs the reader, the disk and the
    scan what it says once (the founder, 2026-10-07; a real run's log was 819 MB).
    What it keeps reaches the memory always, and the file through the remover,
    but for one thing the remover does for such a stream (SAFE-4, the founder's
    answer of 2026-10-09; `credentials.RedactedAsItArrives`): once a private
    key block's first line has appeared in a reply, a piece of that reply is
    not written to the file, where one line reading `[removed]` stands for it.
    The reply's end is written, cleaned, as every line is.

    `after_a_line(which stream, the raw line)` is called once a kept line is
    written, on that stream's own drain thread and OUTSIDE the writer's lock,
    so it can neither take the lock twice nor hold up the other stream. It is
    how the hold reads the run as it goes (DELEG-11, `delegate._Hold`): the
    line it is handed is the line the memory just took, and the line the log
    took cleaned, or took `[removed]` for.
    """

    def __init__(self, where: Path, kept_of_a_stream=None, after_a_line=None):
        self._file = open(where, "a", buffering=1)  # line buffered: what is written is readable at once
        self._lock = threading.Lock()
        self._said: list[tuple[str, str]] = []  # (which stream, the raw line), in arrival order
        self._open = True
        self._kept_of_a_stream = kept_of_a_stream
        self._after_a_line = after_a_line

    def stream(self, which: str) -> credentials.RedactedAsItArrives:
        """A place for one of the harness's streams to write, with its own line to finish."""
        kept = self._kept_of_a_stream() if self._kept_of_a_stream is not None else None
        return credentials.RedactedAsItArrives(self._wrote, which, kept)

    def _wrote(self, which: str, raw: str, cleaned: str) -> None:
        with self._lock:
            self._said.append((which, raw))
            if self._open:
                self._file.write(cleaned)
        if self._after_a_line is not None:
            self._after_a_line(which, raw)  # after the line is kept, outside the lock

    def transcript(self) -> str:
        """Everything the harness said, raw, as it would have been kept had nothing been removed.

        What SAFE-4 scans when the attempt stops. It is the arrival order,
        which is what the log holds, so a value made of one stream's last words
        and the next stream's first is found here even though neither stream
        holds one.
        """
        with self._lock:
            return "".join(raw for _, raw in self._said)

    def of(self, which: str) -> str:
        """One stream's own raw words, for the one reader that needs a stream alone."""
        with self._lock:
            return "".join(raw for name, raw in self._said if name == which)

    def close(self) -> None:
        with self._lock:
            self._open = False
            self._file.close()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _when(said: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(said) if said else None
    except (TypeError, ValueError):
        return None


def this_process() -> dict:
    """Which process this is, and when it started: enough to know it again later.

    A pid on its own is not evidence. Pids are reused, and a record that named
    only one would read as alive as soon as anything else had been given that
    number -- so a run stopped by hand would look like a run still going. The
    process's own start time is what tells the two apart. Facts about this
    attempt, both of them; neither is a status.
    """
    pid = os.getpid()
    return {"pid": pid, "since": _started_at(pid)}


def _started_at(pid: int) -> str | None:
    """When the process with this pid started, as the machine says it. None when it will not say.

    None covers every way of not being told: the command is not there, the
    machine does not permit asking, or it does not answer. `progress` then says
    it cannot tell whether the attempt is alive, which is the truth.

    The bound below is on this question and on nothing else. It never shortens,
    stops or affects a run -- reading how a run is going does not touch it --
    and running out of it gives the same "cannot tell" as being refused. It is
    here because `progress` is the command a Controller reaches for while it is
    waiting, and a command that can hang is no use then.
    """
    try:
        done = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None


def _is_alive(process: dict | None) -> bool | None:
    """Whether the `routemark delegate` process a run recorded is still there.

    Three answers, and the third is one of them: yes, no, and CANNOT TELL.

    A pid with nothing to check it against is not evidence. Pids are reused, so
    a bare one read as "alive" says a run that was stopped by hand is still
    going -- which is the one thing observing a run must not do. It is read as
    "cannot tell" instead, and every reader of this says so rather than
    choosing an answer. That happens when the machine would not say when the
    process started (a sandbox that does not permit asking), and when the
    record says nothing about a process at all, which a record written before
    any of this existed does not.

    "No" is only ever said when the pid is gone, or when the process wearing it
    now started at a different time and so is not this attempt, or -- for a
    delegate Routemark's launcher started, whose record carries a spawn token --
    when the process wearing it shows an environment without that token.
    """
    if not isinstance(process, dict):
        return None
    pid = process.get("pid")
    # `bool` is an `int`, so a JSON `true` would otherwise be read as pid 1; a pid a
    # record made up can also be larger than the machine can be asked about. Neither
    # is a process we can evaluate, so both are "cannot tell", never a crash and never
    # a wrong "alive": one unreadable record must not abort a listing (OBS-5).
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False  # nothing has that pid: the process is gone, whatever else we cannot ask
    except PermissionError:
        pass  # it is there; it is somebody else's, which is itself a reason to check the start
    except (OverflowError, ValueError):
        return None  # a pid too large (or otherwise unrepresentable) to ask the machine about
    except OSError:
        return None
    since, now = process.get("since"), _started_at(pid)
    if since is None or now is None:
        return None  # a pid and nothing to tell it from the next process to be given it
    if now != since:
        return False
    if "token" not in process:
        return True  # a record from before the launcher, or a delegate started as the asker's own child
    # DELEG-10: a delegate Routemark's launcher started carries a spawn token in its ENVIRONMENT, and
    # the record carries the same token. A start time is read to the second, so the same pid given to
    # another process in the same second reads as this one; the token tells them apart (parking lot,
    # 2026-09-23). A token that is not one is a record nobody can evaluate: "cannot tell".
    token = process.get("token")
    if not isinstance(token, str) or not SPAWN_TOKEN_SHAPE.fullmatch(token):
        return None
    return _carries(pid, token)


SPAWN_TOKEN = "ROUTEMARK_SPAWN_TOKEN"  # in the launched delegate's environment, never on its command line
SPAWN_TOKEN_SHAPE = re.compile(r"[0-9a-f]{32}")
# Where Linux keeps a process's environment as it was started, NUL-separated `NAME=value` entries.
# None where there is no such file (macOS), and `ps -E` is asked instead.
_ENVIRONMENT_FILE = "/proc/{pid:d}/environ" if sys.platform.startswith("linux") else None
# What a process can be started with is bounded by the kernel (two megabytes by default, arguments
# and environment together); a file past this is not read to its end.
_ENVIRONMENT_CAP = 2 * 1024 * 1024


def _carries(pid: int, token: str) -> bool | None:
    """Whether the process with this pid was started carrying this spawn token. Part of `_is_alive`.

    Called only from `_is_alive`, with a pid it has already found to be a
    positive integer the machine answered about and a token of the right shape;
    the pid, formatted as an integer, is all of a record that goes into a path.

    On Linux the environment is read from `/proc/<pid>/environ`, as bytes and no
    more than `_ENVIRONMENT_CAP` of them: the block the process was started
    with, which `setenv` afterwards does not change (a program that writes over
    that memory itself can; Routemark's delegate does not). Three answers: the token is
    there as one whole `ROUTEMARK_SPAWN_TOKEN=<token>` entry, True; the file was
    read and it is not, False -- a process of this user's shows its environment
    there whatever program it runs, so absence is evidence, unlike on macOS
    below; the file cannot be read (a process that made itself non-dumpable
    answers EACCES, measured in a container), or is larger than the cap, None
    ("cannot tell"), never an exception. Nothing of what the file holds leaves this
    function: an environment can hold a credential.

    Elsewhere (macOS) the environment is read as the process was STARTED with
    it (`ps -E`), which nothing the process does afterwards changes. macOS's own
    programs keep their environment to themselves: when `ps -E` shows nothing
    beyond the command line, the token is no evidence either way and the start
    time alone decides, exactly as it does for a record with no token. The same
    bound as `_started_at`, for the same reason, and the same "cannot tell" when
    the machine will not answer.
    """
    if _ENVIRONMENT_FILE is not None:
        try:
            with open(_ENVIRONMENT_FILE.format(pid=pid), "rb",
                      opener=lambda path, flags: os.open(path, flags | os.O_NOFOLLOW)) as held:
                started = held.read(_ENVIRONMENT_CAP + 1)
        except OSError:
            return None
        if len(started) > _ENVIRONMENT_CAP:
            return None
        return f"{SPAWN_TOKEN}={token}".encode() in started.split(b"\0")

    def asked(*flags: str) -> str | None:
        try:
            done = subprocess.run(["ps", *flags, "-ww", "-o", "command=", "-p", str(pid)],
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout.strip() or None

    shown, plain = asked("-E"), asked()
    if shown is None or plain is None:
        return None
    if f"{SPAWN_TOKEN}={token}" in shown.split():
        return True
    return True if shown == plain else False


def read(run_id: str) -> dict:
    """The facts about one run: how it is going, or how it went. Reads; changes nothing.

    Safe at any moment, including the instant after the run id was said and
    before the harness has opened its mouth, and again after the working area
    has been reclaimed -- the record and the log are kept, and this reads only
    those two. Every path is the state home plus the validated run id; nothing
    is taken from inside a record.
    """
    from . import judge  # judge reaches delegate, which reaches here: asked for where the cycle cannot close

    where = judge.where_a_run_is_kept(run_id)  # a run nobody has heard of is loud, with what to do
    _, account = judge._read(run_id)
    said = _what_has_been_said(where)
    harness = account.get("harness")
    told = harnesses.reading(harness)(said) if said else {"message": None, "usage": None, "session": None}
    usage = told.get("usage") or None
    started, ended = _when(account.get("started")), _when(account.get("ended"))
    alive = _is_alive(account.get("delegate_process"))
    stopped = (ended or _now()) if started else None
    last = _when_it_last_said_something(where)
    return {
        "run": judge.a_run_id(run_id),
        "harness": harness,
        "started": account.get("started"),
        "ended": account.get("ended"),
        # Derived here, from facts, every time it is asked. Neither is written
        # down, and neither is ever guessed: a run whose process cannot be
        # asked about is not known to be running, and saying so is the answer.
        "running": False if ended is not None else alive,
        "alive": alive,
        "seconds": round((stopped - started).total_seconds(), 1) if started else None,
        # Nothing said yet IS no time since it was last said. One thing, not two.
        "since_last_said": round((_now() - last).total_seconds(), 1) if last else None,
        "steps": (usage or {}).get("steps"),
        "usage": usage,
        "message": told.get("message"),
        # A fact with a time, recorded when it happened, the way a merge or an
        # abandonment is. Not a status: a run is not "in the interrupted state".
        # A merge, an abandonment and a reclaim are facts on the run too, and
        # they are not here: OBS-1 and OBS-2 are about how an attempt is going,
        # and what became of its result afterwards is read where it is decided.
        "interrupted": account.get("interrupted"),
        # DELEG-11: the budget the Controller gave this attempt, in the delegate's own tokens, and
        # the hold when the run passed it (when, the budget, the usage then, the step). Facts, each
        # with a time or a number, recorded when they happened; a run is not "in the held state".
        "budget": account.get("budget"),
        "held": account.get("held"),
        # Q-17: which of the two kinds of worker this run had. Present, with the
        # Controller's name and when it began, on work the Controller did
        # itself; absent on a delegation. A fact, the same way, and here
        # because it says what there is to observe at all -- a direct run has no
        # harness, no copy and nothing in flight. What the task COST is not
        # here, for the same reason a merge and an abandonment are not: it is
        # what became of the work, read where it is decided.
        "direct": account.get("direct"),
        # OBS-4: what the delegate ASKED, read off the harness's own events in
        # the log, so it shows while the run is still going. A fact with a time
        # each, never a status. None when it asked nothing, and for a harness
        # whose reader does not look for asking.
        "asked": told.get("asked") or None,
        # OBS-4, the asking half: what the delegate asked through its ask folder, and any answer,
        # each a fact with times. Read LIVE from the folder while the run has not ended, so a
        # question shows while its delegate waits; once it has, from the record, which kept what
        # the folder held when the harness had gone. None when it asked nothing.
        **_the_questions(run_id, account),
        # The launcher's child waiting to read the project folder, while it waits (`waiting_now`).
        "waiting_on": waiting_now(account),
        # The harness has ended and Routemark is finishing its own checks of the copy (`finishing_now`).
        "finishing": finishing_now(account),
        "project": account.get("project"),
        # OBS-9: what the run's Controller was told through the wake, as the wake record keeps it (the chat,
        # each event's send and acceptance), read as narrowly as it can be; None with no wake record.
        "controller_told": _the_wake_told(run_id),
        # FIX-2: what Routemark saw of how the attempt ended, and where the full record is. Facts,
        # each read exactly, and command output (Q-21): nothing here is written onto the record.
        **_the_evidence(run_id, account, told, where),
    }


def _the_wake_told(run_id: str) -> dict | None:
    from . import wake  # wake reads through this module: asked for where the cycle cannot close

    return wake.told(run_id)


def finishing_now(account: dict) -> dict | None:
    """Routemark finishing its own checks of the copy after the harness has ended; None otherwise.

    `delegate._carry_out` takes `harness_ended` the moment the harness ends and writes it onto the
    record with the harness's facts, with nothing before that write but the adapter's one read of
    what the harness said (the F2 round, 2026-10-06: until then the whole output went through the
    remover first, and on a 374 MB log the moment was 24 minutes late). Then it scans what can
    merge and what the harness said, and reads what the delegate asked; the record's `ended`
    follows. While `harness_ended` stands and `ended` does not, that is where the
    run is (the MacBook trial of 2026-09-29: "Nothing has been said for 3 min" read as a hang).
    Handed back with `seconds` since the harness ended, worked out here. Whether the process doing
    it is still there is `_is_alive`'s to say, as for any run.
    """
    if not isinstance(account, dict) or account.get("ended"):
        return None
    since = account.get("harness_ended")
    at = _aware(since)
    if at is None:
        return None
    return {"harness_ended": since, "seconds": round(max(0.0, (_now() - at).total_seconds()), 1)}


def finishing_said(harness, finishing: dict) -> str:
    """The one line `progress` and `wait` say for `finishing_now`'s fact.

    It names both scans of the phase: the one of what can merge, and the one of what the harness
    said, which is the long one on a long transcript (403 s of a 374 MB Prime log, 2026-10-06).
    """
    return (f"{_as_data(str(harness), 40)} ended at {_as_data(finishing['harness_ended'], 40)}. Since then, "
            f"for {_how_long(finishing['seconds'])}, Routemark has been finishing its own checks of the "
            "copy (the credential scans of what can merge and of what the harness said); the run's record "
            "ends when they do.")


def waiting_now(account: dict) -> dict | None:
    """The launcher's child waiting to read the project folder, while the fact stands; None otherwise.

    `delegate._read_the_project_first` writes `waiting_on` when the read has not returned within
    its bound, and adds `returned_at` when it does. It stands until then, and never on a run that
    has ended. Handed back as the record holds it, with `seconds` since it began, worked out here.
    """
    fact = account.get("waiting_on")
    if account.get("ended") or not isinstance(fact, dict) or "returned_at" in fact:
        return None
    directory, interpreter, since = fact.get("directory"), fact.get("interpreter"), _aware(fact.get("since"))
    if not isinstance(directory, str) or not isinstance(interpreter, str) or since is None:
        return None
    return {"directory": directory, "since": fact["since"], "interpreter": interpreter,
            "seconds": round(max(0.0, (_now() - since).total_seconds()), 1)}


def waiting_said(waiting: dict) -> str:
    """The one line `progress`, `runs` and the asking `delegate` say for `waiting_now`'s fact.

    The console's Working row says the same words (`page/console.js`). The folder and the
    interpreter are data (`_as_data`).
    """
    return (f"Routemark's launcher has been waiting {_how_long(waiting['seconds'])} to read "
            f"{_as_data(waiting['directory'], None)}. macOS may be asking you to allow "
            f"{_as_data(waiting['interpreter'], None)} to read this folder (Privacy & Security, Files and "
            "Folders); the dialog names that program, not Routemark. Once it is allowed, the run carries on.")


def _the_evidence(run_id: str, account: dict, told: dict, where: Path) -> dict:
    """FIX-2's facts about one run, for `read` to hand back and `evidence_said` to say.

    `told` is the harness's own reading of the kept log (its adapter's `read`), so a run still
    going has these too. What the record holds that the log does not -- the exit code, the words
    on standard error, a harness that was never found, Routemark's own words when it stopped
    before any harness ran -- comes off the record. Nothing names a cause, and nothing is guessed:
    a fact that is not there is None.
    """
    session = told.get("session") or account.get("session")
    command, boxed, gone = read_command_of(run_id, account, session, where)
    return {
        "exit_code": account.get("exit_code"),
        "did_work": diagnose.did_work({"session": session, "usage": told.get("usage") or account.get("usage")}),
        "failed": diagnose.failed(account),
        "harness_not_found": bool(account.get("harness_not_found")),
        "before_the_harness": account.get("before_the_harness"),
        "harness_error": told.get("harness_error") or account.get("harness_error"),
        "last_step": told.get("last_step") or account.get("last_step"),
        "unreadable": told.get("unreadable"),
        "said_on_stderr": account.get("said_on_stderr"),
        # The proxy's count, where the run had one (the founder's 2 A of 2026-10-30): said by `proxy_said`.
        "proxy": account.get("proxy"),
        # The run's harness's version, said beside the version the proxy way was measured on (1 B of 2026-10-31).
        "version": account.get("version"),
        "refused_by_the_sandbox": account.get("refused_by_the_sandbox"),
        "path_under_your_home": account.get("path_under_your_home"),
        "checks_refused_by_the_sandbox": _what_its_checks_were_refused(account),
        "attribution": account.get("attribution") if account.get("attributed") else None,
        "log": str(where / LOG),
        "session": session,
        "read_command": command,
        "record_goes_with_the_box": boxed,
        # The sentence said in the command's place when the box the command pointed into is gone,
        # or None (`_the_record_that_went_with_the_box`). Command output (Q-21), as the command is.
        "read_command_gone": gone,
    }


def read_command_of(run_id: str, account: dict, session, where: Path) -> tuple[str | None, bool, str | None]:
    """The harness's own command to read a run's session, whether its record goes with the box, and the
    sentence said in the command's place once the box is gone: the ONE rule, read by `read` for the terminal
    and by the run's document for the console's page, so the two can never hand out different commands
    (the review of the speed round, 2026-10-15: the page still gave the command `progress` had stopped printing).

    `session` is the harness's own reading of the kept log where there is one, else the record's. The
    command is `read_command_for`'s; it is None, and `gone` the sentence, when the box the command
    pointed into went with the working area (`_the_record_that_went_with_the_box`).
    """
    command, boxed = read_command_for(account.get("harness"), session, account.get("copy_of") or run_id)
    gone = None if command is None or boxed else _the_record_that_went_with_the_box(run_id, account, where)
    if gone is not None:
        command = None  # the box it pointed into is gone: no command, and the sentence says why
    return command, boxed, gone


def _the_record_that_went_with_the_box(run_id: str, account: dict, where: Path) -> str | None:
    """The sentence `progress` says in place of the harness's own command for a sandboxed run's session
    once the box that session lived in is gone; None for any other run.

    The parked row of 2026-10-09 (the MacBook trial of `0.1.0b25`, T2), closed in the speed round of
    2026-10-14 (the founder's 4 B): after a merge had taken a sandboxed run's working area back,
    `progress` still printed the harness's own command for a session that went with it, pointed
    at the user's own home, which never had it. Two facts, and both must hold:

    - the run was SANDBOXED: its record directory holds the profile its sandbox was checked with
      (`sandbox.prepare` writes it beside the record, and a reclaim takes the working area, never
      the record). Looked at without following a link and never read: a link standing there, or
      anything but a regular file, is not that profile;
    - the box is GONE with its working area, by the record: the run merged or was abandoned
      (`stop.over_already`, the one reading), or its copy went with a later attempt of its chain
      that was abandoned (`stop.copy_gone`, the one reading).

    The sentence is this module's own, saying the harness's own record of the session went with the
    working area, and nothing of the reading's: `over_already`'s sentence is the last line `progress`
    ends on (`runs.what_is_next_said`) and `copy_gone`'s is said there too (`runs.decision_said`), so
    either would be said twice (the speed round's review, 2026-10-15). An OPEN run after a merge keeps
    its command: the harness's session lives in the user's own home and is still there. A sandboxed run whose box is still there keeps its command and "it goes with the
    box" (`read_command_said`). A sandboxed run whose box is gone for a reason the record does not
    state (a later attempt that merged, a clean-up by hand) is said nothing of here: Routemark
    concludes nothing a record does not state.
    """
    from . import sandbox, stop  # sandbox reaches here for `_as_data`

    try:
        profile = os.lstat(where / sandbox.PROFILE)
    except OSError:
        return None
    if not stat.S_ISREG(profile.st_mode):
        return None
    reading = stop.over_already(run_id, account)
    if reading is None:
        reading = stop.copy_gone(run_id, account)
    if reading is None:
        return None
    return (f"{_as_data(str(account.get('harness')), 40)}'s own record of that session went with the working "
            "area, so there is no command to read it.")


def read_command_for(harness: str | None, session: str | None, chain: str | None) -> tuple[str | None, bool]:
    """The harness's own command for its record of `session`, and whether it is in a box.

    Asked of the harness's adapter (`read_command`), the one place a harness's commands are
    spelled (SETUP-3); a harness with none, or no session, has None. On a sandboxed chain the
    harness kept that record in the chain's private home, inside the chain's box, so the command
    points there, and that record goes with the box at merge or abandon. Whether the chain has a
    box is read off the working area, the way `judge.where_a_chains_copy_sits` reads it; `chain`
    is a run id and is checked to be one before it is part of a path. Routemark prints the
    command and never runs it (FIX-2).
    """
    from . import judge, sandbox  # judge reaches delegate, which reaches here

    maker = next((getattr(adapter, "read_command", None) for adapter in harnesses.adapters()
                  if adapter.NAME == harness), None)
    if maker is None or not isinstance(session, str) or not session.strip():
        return None, False
    try:
        box = judge.the_box_of(chain)
    except Problem:
        return maker(session), False
    if box.is_dir() and not box.is_symlink():
        return maker(session, home=str(box / sandbox.HOME)), True
    return maker(session), False


def read_command_said(harness: str | None, command: str | None, boxed: bool) -> list[str]:
    """The read command in the words `progress` and `delegate` both use.

    Whether a harness's command only reads is its adapter's to say, never this module's (charter
    principle 5): an adapter whose command may write says so in its own words
    (`read_command_may_write`), and the line then says that and does not say "read-only" (the
    founder, 2026-10-09). No harness is named here.
    """
    if not command:
        return []
    named = _as_data(str(harness), 40)
    says = next((getattr(adapter, "read_command_may_write", None) for adapter in harnesses.adapters()
                 if adapter.NAME == harness), None)
    may_write = says() if says else None
    how, also = ("by its own command", f"{may_write}; ") if may_write else ("read-only", "")
    line = (f"{named}'s own record of that session, {how} (Routemark prints this and never runs it; "
            f"{also}read it narrowly, never the whole export): {_as_data(command, None)}")
    if boxed:
        line += " -- read it before merge or abandon: it goes with the box."
    return [line]


def attribute_command(run_id: str) -> str:
    """`routemark attribute`, filled in but for its two named blanks: one spelling, wherever it is printed."""
    return f'routemark attribute --run {run_id} "$WHOSE" --reason "$WHY"'


def attribute_line(run_id: str) -> str:
    """The one line asking the Controller to name a failed run's cause and run `attribute` (FIX-6).

    The single builder `evidence_said` uses for a failed, ended, unattributed run, and that a
    Problem which itself ends a run's record before any harness started (`delegate._ended_before_
    the_harness`) appends to its own next action -- so the two can never say it differently (F43a,
    the 0.1.0b6 MacBook trial: the Controller saw only the Problem's own words and never this line).
    """
    return ("Routemark names no cause. Name it from these facts and the full record, fix it with "
            "the user, then record whose failure it was: "
            f"`{attribute_command(run_id)}`. $WHOSE stands for whose "
            "failure it was, one of delegate, routemark, contract or environment, and $WHY for what the "
            f"facts and the record showed; each goes in place of its variable. {category_said()}")


def category_said() -> str:
    """The one sentence saying `attribute`'s finding category, wherever the attribute command is printed
    for a run to attribute (TEAM-1 format 5, the founder's yes of 2026-10-18): optional, one of five words."""
    *most, last = state.RECORD_KINDS["runs"]["category"]
    return ('To say what kind of miss it was as well, add `--category "$CATEGORY"`: $CATEGORY stands for one '
            f"of {', '.join(most)} or {last} (other when none fits), and goes in place of the variable. "
            "The category is sent to the project's organisation where its file names one; the reason is not.")


def tokens_of(usage) -> int | None:
    """The delegate's own tokens in a usage, counted as "tokens moved to the delegate" counts them (DELEG-11).

    Input, output and reasoning where the harness counted it apart; cache reads never. One
    counting, `measure.delegate_tokens`'s, so the figure the hold compares, the figure it is said
    at, and the figure a merge shows are the same number.
    """
    from . import measure  # measure reads records through here: asked for where the cycle cannot close

    return measure.delegate_tokens(usage)


def budget_said(budget, usage=None) -> str:
    """The one line for a run still going under a budget (DELEG-11): a fact, said before anything is reported.

    With the usage so far, it says how much of the budget is used (the founder's yes of 2026-10-08,
    ROU-104): the figure is `tokens_of`, the count the hold compares, so nobody adds the harness's
    counters up or reads its own total, cache reads included, against the budget (a Controller did
    both on a real project that day). `usage` is this attempt's own, read from its own log from
    zero, as the budget is. Where no usage is known yet, the sentence stands without it: an absent
    figure is never said as a zero.
    """
    used = tokens_of(usage)
    so_far = ("" if used is None else
              f", and {_as_data(str(used), 20)} of them are used so far (input, output and reasoning; cache "
              "reads are never counted)")
    return (f"A budget of {_as_data(str(budget), 20)} tokens, the delegate's (this attempt's), is on this "
            f"attempt{so_far}: at the first harness step past it the harness is stopped and the run is held, "
            "judgeable as it stands.")


def used_said(record, reading=None, carried_on: bool = False) -> list[str]:
    """MEAS-9: what a delegate's attempt used, in the founder's sentences: each that can be worked out.

    The ONE place they are worded (his "Yes" of 2026-10-11 to them shown in full; a change to one
    is a change here and nowhere else). At an attempt's end, four: the tokens moved to the delegate
    and the cache reads beside them; the size its session now stands at; the harness's own figure
    for the attempt; and that figure for the task so far and for this machine's last 24 hours,
    beside the most in any 24 hours before those. Where the harness reported no figure, a fifth in
    place of the third and the fourth (his "A, yes the fifth sentence as above" of 2026-10-13): the
    task so far by the first sentence's two counts. The fourth and the fifth are never both said.
    Until its record has ended, the first three and not the fourth or the fifth; and while its
    harness goes, the first and the third with "so far", by the one
    rule `said` drops those words by (`_so_far`): not once the harness has ended, while Routemark
    finishes its own checks of the copy. With `carried_on`, the one sentence said when a
    continuation is announced, of the EARLIER attempt handed here as `record`.

    EACH SENTENCE STANDS ON ITS OWN (his "2 A" of 2026-10-11: leave out only the sentence that
    cannot be worked out). It is said when everything IT needs can be worked out, and left out
    whole when not, whatever becomes of the others; none is reworded to fit a number it is missing.
    What each needs:

    - the first, both of its counts (`_what_an_attempt_counted`) and the harness's name;
    - the second, the session's size (`_what_the_last_step_was_sent`);
    - the third, the harness's own figure (`_a_figure`) and its name. Where the harness reported no
      figure, or 0, it is left out, and the fourth with it, which is said by that figure;
    - the fourth, that figure, a record that has ended, and BOTH of its totals
      (`_the_same_figure_beside`): with either not to be worked out it is left out whole. Its closing
      part, the most in any 24 hours before, is left out on its own where nothing is 24 hours back.
      Each count says "attempt" when it is one (his "1 A" of the same day);
    - the fifth, a record that has ended, no figure (`_a_figure` gives None), the harness's name, and
      both counts of this attempt and of every earlier attempt of its task by the same harness, found
      by the one walk the fourth's task total takes (`_the_tasks_earlier_attempts`): with any of
      them not to be worked out it is left out whole. "attempt" when it is one.

    `record` is a run's record, or what `read` hands back of one; `reading` is the adapter's own
    reading of its kept log, or None. The attempt's usage is the record's where it has one, and the
    reading's while the attempt has not ended and its record holds none yet (`_the_usage_of`). What
    its last step was sent is the record's where it carries the pair, and the reading's for a record
    written before the adapters read it.

    What each number is: `tokens_of` of the usage, the count a budget compares; the usage's
    `cache.read`; what the harness reported its last step was sent, fresh and re-read, of that one
    step and never a sum over steps; the usage's `cost` when it is a number greater than 0; and the
    totals of `_the_same_figure_beside`.

    Facts, and no word of judgement: Routemark states no rate and concludes nothing from any of
    it. The figure is said as the harness's own sum from its own price list and never as a bill.

    NARROW BY CONSTRUCTION. Every number printed is an `int` or a `float` that is not a `bool`,
    not a NaN and not an infinity (`_a_count`), formatted here with commas, the figure with two
    decimals. A string, a list or anything else in a number's place prints nothing. The harness's
    name goes through the one door for a record's text (`_as_data`). Nothing else off a record is
    printed.

    NEVER A POINT OF FAILURE (his condition: "none of this should become a point of failure or
    crash - it is an alert"). Each sentence is worked out apart from the others
    (`_each_on_its_own`): whatever goes wrong while one is worked out, that one is not said, the
    others are, and nothing is raised. The caller's own words are never touched. It stops nothing,
    holds nothing, waits for nothing and changes no exit code.

    Called where the lines are SAID (`waiting.ended_said`, `said` below, `delegate`'s and `wait`'s
    words for a stop by hand, `delegate`'s for a hold and for a continuation) and never from `read`:
    `runs` and the console ask that of every unfinished run each time they are asked, and the fourth
    sentence reads every run record there is.
    """

    def carried() -> str | None:
        size = _what_the_last_step_was_sent(record, reading)
        return None if size is None else (f"This carries on a session of {size:,} tokens. Every step of this "
                                          "attempt sends all of that again.")

    def moved() -> str | None:
        counted, named = _what_an_attempt_counted(_the_usage_of(record, reading)), _the_harness_named(record)
        if counted is None or named is None:
            return None
        tokens, reads = counted
        return (f"This attempt{_so_far(record)}: {tokens:,} tokens moved to the delegate and {reads:,} cache "
                f"reads, as {named} counted them.")

    def stands() -> str | None:
        size = _what_the_last_step_was_sent(record, reading)
        return None if size is None else (f"Its session now stands at {size:,} tokens. Every further step in "
                                          "this session sends all of that again.")

    def its_figure() -> str | None:
        figure, named = _a_figure(_the_usage_of(record, reading)), _the_harness_named(record)
        if figure is None or named is None:
            return None
        return (f"{named}'s own figure for this attempt{_so_far(record)} is {figure:,.2f}. That is {named}'s "
                "sum from its own price list, not your bill.")

    def beside_it() -> str | None:
        figure = _a_figure(_the_usage_of(record, reading))
        if figure is None or _the_harness_named(record) is None or not record.get("ended"):
            return None
        beside = _the_same_figure_beside(record.get("run"), record["harness"], figure, record["ended"])
        if beside is None:
            return None
        (task, attempts), (day, in_the_day), most = beside
        return (f"By the same figure, this task so far is {task:,.2f} over {attempts:,} "
                f"attempt{'' if attempts == 1 else 's'}, and this machine's last 24 hours are {day:,.2f} over "
                f"{in_the_day:,} attempt{'' if in_the_day == 1 else 's'}."
                + ("" if most is None else f" The most in any 24 hours before those was {most:,.2f}."))

    def by_the_same_count() -> str | None:
        usage = _the_usage_of(record, reading)
        counted = _what_an_attempt_counted(usage)
        if (_a_figure(usage) is not None or counted is None or _the_harness_named(record) is None
                or not record.get("ended")):
            return None
        earlier = _the_tasks_earlier_attempts(record.get("run"), record["harness"], _records_that_read())
        if earlier is None:
            return None
        counts = [counted, *(_what_an_attempt_counted(attempt.get("usage")) for attempt in earlier)]
        if any(count is None for count in counts):
            return None
        tokens, reads, attempts = sum(one for one, _ in counts), sum(two for _, two in counts), len(counts)
        return (f"By the same count, this task so far is {tokens:,} tokens moved to the delegate and {reads:,} "
                f"cache reads over {attempts:,} attempt{'' if attempts == 1 else 's'}.")

    return (_each_on_its_own(carried) if carried_on else
            _each_on_its_own(moved, stands, its_figure, beside_it, by_the_same_count))


def without_its_session_said(record, command) -> str | None:
    """The line after a command that carries a run on (DELEG-8, MEAS-9): the same command without its session.

    The founder's A of 2026-10-13 to a new session on a continuation: "the line that states the
    session's size is followed by the filled-in command that carries on without it". The ONE place
    it is worded. Each place that prints a command carrying a run on with `--after` says it straight
    after that command, from here and nowhere else; `command` is exactly the command printed beside
    it, and the line hands it back with `--new-session` on the end, which `delegate` takes on any
    continuation.

    The size is what MEAS-9's second sentence reads for that record (`_what_the_last_step_was_sent`,
    the record's own pair, and nothing read off a log here). None when the size cannot be worked out,
    when the record names no session to carry on (a continuation of such a run starts a new session
    whatever it is given), or when `command` is not a command that carries a run on.

    NEVER A POINT OF FAILURE, as MEAS-9's sentences are not (`_each_on_its_own`): whatever goes wrong
    in here, nothing is said and nothing is raised, and the caller's own words are what they were.
    A printed fact, never a stop, a hold or a setting; nothing of it is written onto any record or
    into any `--json` document.
    """
    try:
        if not isinstance(record, dict) or not isinstance(command, str) or " --after " not in command:
            return None
        session = record.get("session")
        if not isinstance(session, str) or not session.strip():
            return None
        size = _what_the_last_step_was_sent(record, None)
        if size is None:
            return None
        return f"The same without its session, which stands at {size:,} tokens: `{command} --new-session`."
    except Exception:  # noqa: BLE001 -- an alert, never a point of failure: anything at all is "left out"
        return None


def and_without_its_session(record, command) -> str:
    """`without_its_session_said`'s line with a space before it, to follow a sentence; "" when it is left out."""
    said = without_its_session_said(record, command)
    return "" if said is None else f" {said}"


def _each_on_its_own(*sentences) -> list[str]:
    """Those of MEAS-9's sentences that can be worked out, in the order given; the rest left out.

    Each of `sentences` works one out and hands it back, or None when something it needs cannot be
    worked out. They are asked one at a time and apart (the founder's "2 A" of 2026-10-11), so
    whatever goes wrong inside one (the walk over the run records raising, an earlier attempt that
    will not read, an odd value) costs that one sentence and never another. An alert, never a point
    of failure: nothing is raised from here, whatever was.
    """
    said = []
    for sentence in sentences:
        try:
            one = sentence()
        except Exception:  # noqa: BLE001 -- an alert, never a point of failure: anything at all is "left out"
            continue
        if isinstance(one, str):
            said.append(one)
    return said


def _the_usage_of(record, reading):
    """One attempt's usage (MEAS-9): its record's where it has one, and otherwise the adapter's reading's.

    The reading's is for an attempt that has not ended, whose record holds none yet.
    """
    usage = record.get("usage")
    return reading.get("usage") if usage is None and isinstance(reading, dict) else usage


def _the_harness_named(record) -> str | None:
    """The harness's name as `used_said` says it, or None where the record names none (MEAS-9).

    Through the one door for a record's text (`_as_data`). None for a name that is not a string or
    is empty: two of the sentences name the harness and the fourth counts that harness's attempts
    alone, so none of the three can be worked out without one.
    """
    harness = record.get("harness")
    return _as_data(harness, 40) if isinstance(harness, str) and harness else None


def _so_far(told) -> str:
    """ " so far", said of what a harness has done while it goes; nothing once it has ended.

    The ONE rule, for the line of the harness's own counters (`said`) and for what the attempt used
    (`used_said`), so the two cannot say it differently of one run: a harness that has ended did what
    it did. It has ended when the run's record has (`ended`), and in the time before that while
    Routemark finishes its own checks of the copy (`finishing_now`). `told` is a run's record, or
    what `read` hands back of one, which carries that second fact as `finishing`.
    """
    return "" if told.get("ended") or told.get("finishing") or finishing_now(told) else " so far"


def _a_count(value) -> bool:
    """Whether a value off a record is a number `used_said` will format and print (MEAS-9).

    An `int` or a `float`. Never a `bool`, which Python counts among the integers; never a NaN or an
    infinity, which JSON as Python reads it can hold and which are not amounts of anything.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return isinstance(value, int) or math.isfinite(value)


def _what_the_last_step_was_sent(record, reading) -> int | float | None:
    """The size a session stands at (MEAS-9): what the harness reported its LAST step was sent.

    `input` plus `cache_read` of `last_step`, the pair an adapter reads off the harness's own step
    event: of that one step, never a sum over steps. Off the record where its `last_step` carries
    either of the two; otherwise off the adapter's reading, which is how a record written before
    the adapters read them still has a size. None where neither gives one, and where either of the
    two is not a number (`_a_count`): half a size is not a size, and nothing is guessed.
    """
    for told in (record, reading):
        step = told.get("last_step") if isinstance(told, dict) else None
        if isinstance(step, dict) and ("input" in step or "cache_read" in step):
            fresh, reread = step.get("input"), step.get("cache_read")
            size = fresh + reread if _a_count(fresh) and _a_count(reread) else None
            return size if _a_count(size) else None
    return None


def _what_an_attempt_counted(usage) -> tuple | None:
    """(the tokens moved to the delegate, the cache reads) of one attempt's usage, or None (MEAS-9).

    The first is `tokens_of`, the count a budget compares and a merge shows, and no second counting;
    the second is the usage's `cache.read`. None unless both are numbers, and unless every counter
    the first is made of that the usage holds is one too: a count with a word in one of its places
    would be a smaller number said as the whole.
    """
    from . import measure  # measure reads records through here: asked for where the cycle cannot close

    if not isinstance(usage, dict):
        return None
    cache = usage.get("cache")
    moved, reads = tokens_of(usage), cache.get("read") if isinstance(cache, dict) else None
    made_of = [usage[name] for name in (*measure.DELEGATE_HEADLINE, "reasoning") if name in usage]
    return (moved, reads) if all(_a_count(value) for value in (*made_of, moved, reads)) else None


def _a_figure(usage) -> int | float | None:
    """The harness's own figure for one attempt (MEAS-9): its usage's `cost`, when that is a number greater than 0.

    None for anything else: no figure, a figure of 0, and a `cost` that is not a number. Routemark
    states no rate, so it cannot say what the figure is in; it is the harness's sum from its own
    price list.
    """
    cost = usage.get("cost") if isinstance(usage, dict) else None
    return cost if _a_count(cost) and cost > 0 else None


_A_DAY = timedelta(hours=24)


def _the_tasks_earlier_attempts(run_id, harness: str, records: dict) -> list | None:
    """The records of the attempts of `run_id`'s task before it, by the same harness (MEAS-9), or None.

    The ONE walk for "this task so far", asked by the fourth sentence's total and the fifth's alike:
    walked back from this attempt by the reading every task's cost is figured through
    (`measure._chain`), over `records` (`_records_that_read`). Another harness's attempt is not in it.
    None when this attempt's own record is not among `records`, or an earlier attempt of its task
    cannot be read, whose numbers would then be missing from a total said as whole.
    """
    from . import measure  # measure reads records through here: asked for where the cycle cannot close

    mine = records.get(run_id) if isinstance(run_id, str) else None
    if not isinstance(mine, dict):
        return None
    chain, missing = measure._chain(run_id, mine)
    earlier = [attempt for known, attempt in chain if known != run_id]
    if missing or not all(isinstance(attempt, dict) for attempt in earlier):
        return None
    return [attempt for attempt in earlier if attempt.get("harness") == harness]


def _the_same_figure_beside(run_id, harness: str, figure, ended) -> tuple | None:
    """MEAS-9's totals, by the harness's own figure, for the attempt `run_id` that ended at `ended`:
    ((this task so far, its attempts), (this machine's last 24 hours, their attempts), the most in
    any 24 hours before those, or None for that last where there is nothing 24 hours back).

    Only the SAME HARNESS's attempts are in any of them: Routemark does not know what unit another
    harness counts in. An attempt's figure is `_a_figure` of its usage; one that reported none is an
    attempt all the same and adds nothing. This attempt's own is `figure`, the one just said.

    - This task so far: this task's attempts, walked back from this one by the reading every
      task's cost is figured through (`measure._chain`, in `_the_tasks_earlier_attempts`), this one
      included.
    - This machine's last 24 hours: every attempt, in every project in this state home, that ended
      within the 24 hours up to and including this attempt's end. The walk is the one `runs` and
      `live_here` make (`_records_that_read`): a record that will not read is not in it.
    - The most before those: the highest such 24-hour total at the end of any attempt that ended at
      least 24 hours before this one.

    An attempt whose end is not a time with its offset cannot be placed in any 24 hours and is in
    none (`_aware`). None for the whole when either total cannot be worked out: this attempt's own
    record or end cannot be read, or an earlier attempt of its task cannot, whose figure would then
    be missing from a total said as whole. The fourth sentence is one sentence with its two totals,
    and is then left out whole; the first three do not come through here, and the fifth comes only
    through the walk of the task's attempts (`_the_tasks_earlier_attempts`).
    """
    end, records = _aware(ended), _records_that_read()
    earlier = _the_tasks_earlier_attempts(run_id, harness, records) if end is not None else None
    if earlier is None:
        return None
    of_the_task = [_a_figure(attempt.get("usage")) or 0 for attempt in earlier]

    placed = [(end, figure)]
    for known, attempt in records.items():
        when = _aware(attempt.get("ended"))
        if known != run_id and when is not None and attempt.get("harness") == harness:
            placed.append((when, _a_figure(attempt.get("usage")) or 0))
    placed.sort(key=lambda one: one[0])
    whens = [when for when, _ in placed]

    def a_day_before(at: datetime) -> int:
        """How many of the attempts ended 24 hours or more before `at`: where its 24 hours begin."""
        try:
            return bisect.bisect_right(whens, at - _A_DAY)
        except OverflowError:
            return 0  # within a day of the first date there is: nothing can be before it

    def in_the_day_up_to(at: datetime) -> tuple:
        first, last = a_day_before(at), bisect.bisect_right(whens, at)
        return math.fsum(own for _, own in placed[first:last]), last - first

    before = [in_the_day_up_to(when)[0] for when in whens[:a_day_before(end)]]
    return ((math.fsum([figure, *of_the_task]), 1 + len(of_the_task)), in_the_day_up_to(end),
            max(before) if before else None)


def hold_said(held: dict, harness) -> str:
    """The one sentence for the fact `held` (DELEG-11), after "Run X was" or "It was": `progress`, `wait`,
    `runs`, the console and `delegate`'s own closing words all say it from here.

    The usage at the hold, in the delegate's own tokens (`tokens_of`); the budget; the step; the time.
    Record text as data (`_as_data`). The overshoot is at most one harness step, and this says so.
    `harness` is the harness's name off the record; given none, the clause says "the harness", never
    "None" (the review of the round of 2026-10-09).
    """
    held = held if isinstance(held, dict) else {}
    spent = tokens_of(held.get("usage"))
    who = _as_data(str(harness), 40) if harness else "the harness"
    return (f"held at {_as_data(str(spent), 20)} tokens, the delegate's (this attempt's), past the budget of "
            f"{_as_data(str(held.get('budget')), 20)}, at step {_as_data(str(held.get('step')), 20)}, at "
            f"{_as_data(str(held.get('at')), 40)}: {who} was stopped and what it said "
            "up to then is kept. The overshoot is at most one harness step.")


def budget_command(run_id: str, project) -> str:
    """The continuation that approves more for a held run (DELEG-11): the same session in the same copy, with
    a budget the Controller names, a named blank in double quotes so the line pastes (decision 2 of 2026-10-03)."""
    import shlex as shells

    known = isinstance(project, str) and bool(project)
    where = shells.quote(credentials.redact(project)) if known else '"$PROJECT_FOLDER"'
    return f'routemark delegate --project {where} --after {run_id} --budget "$NEW_BUDGET"'


def hold_next_said(run_id: str, project, record=None) -> list[str]:
    """The two ways a held run goes on, each a filled-in command with its blanks said beside it (DELEG-11):
    approve more, or stop it with a reason. After the `judge` line, which the caller says first.

    `record` is the held run's record, given where it is at hand: "approve more" is then followed by
    the same command without its session (`without_its_session_said`) where its size is known."""
    known = isinstance(project, str) and bool(project)
    folder = "" if known else " and $PROJECT_FOLDER for the project's folder"
    each = "goes in place of the variable" if known else "each goes in place of its variable"
    approve = budget_command(run_id, project)
    return [f"To approve more: `{approve}`.{and_without_its_session(record, approve)} $NEW_BUDGET stands for "
            f"the new budget in the delegate's own tokens, read against that attempt's own log from zero{folder}, "
            f"and {each}.",
            f"To stop it with a reason: `{attribute_command(run_id)}` then `routemark abandon --run {run_id}`. "
            "$WHOSE stands for whose it was that the budget was passed, one of delegate, routemark, contract "
            "or environment, and $WHY for your reason; each goes in place of its variable."]


def evidence_said(told: dict, the_refusals_kept: bool = False) -> list[str]:
    """What Routemark saw of how an attempt ended, in plain lines, for `progress` and `delegate` (FIX-2).

    Facts, each quoted as data where it is somebody else's words (`_quoted`, `_as_data`): the
    exit code, whether it did work, the harness's own error, how its last step ended, what it
    said last on standard error, how many lines of the log could not be read, and where the full
    record is. No cause, no category, and no advice drawn from words: when the attempt failed,
    one line says the cause is the Controller's to name, and how to record whose it was (FIX-6).

    `the_refusals_kept` is `routemark progress`'s: a line for each refusal the sandbox's record
    kept, whether or not the attempt failed (`_what_the_sandbox_refused_said`).
    """
    harness = _as_data(str(told.get("harness")), 40)
    lines: list[str] = []
    ended = (told.get("ended") is not None and not told.get("interrupted") and not told.get("held")
             and not told.get("direct"))
    if ended:
        if told.get("harness_not_found"):
            lines.append(f"{harness} was not found on this machine's PATH, so nothing was started.")
            lines += _used_here_before(told.get("harness"))
            lines.append(f"`routemark discover` says what this machine has; the routemark-{harness} skill "
                         "says how to install it and log it in, with the user.")
        elif told.get("before_the_harness"):
            lines.append(f"It ended before {harness} was started. Routemark said: "
                         f"{_quoted(told['before_the_harness'])}")
        elif told.get("exit_code") is None:
            lines.append(f"{harness} could not be started, so it gave no exit code.")
        else:
            signalled = diagnose.ended_by_signal(told["exit_code"])
            lines.append(f"{harness} {signalled or 'exited ' + str(told['exit_code'])}.")
        lines.append("It did work: it reported a session, a finished step or some usage." if told.get("did_work")
                     else "It did no work: no session, no finished step and no usage were reported.")
    error = told.get("harness_error")
    if isinstance(error, dict):
        named = ", ".join(part for part in (
            _as_data(str(error["name"]), 80) if error.get("name") else None,
            f"status {_as_data(str(error['status']), 12)}" if error.get("status") is not None else None) if part)
        lines.append(f"{harness}'s own error: {named + ': ' if named else ''}{_quoted(error.get('message') or '')}")
    for said_last in (told.get("said_on_stderr") or [])[-5:]:
        lines.append(f"What it said last on standard error: {_quoted(said_last)}")
    lines += proxy_said(told.get("proxy"), told.get("harness"), told.get("version"))
    lines += _what_the_sandbox_refused_said(told, the_refusals_kept)
    from . import image  # image reaches here for `_as_data`

    # ROU-200, item 7: where an image run ran, the MCP servers its harness's own log names, its container's stop.
    # Facts read to their shapes; no cause. The proxy's count is `proxy_said`'s, above, on every kind of run.
    lines += image.facts_said(told)
    step = told.get("last_step")
    if isinstance(step, dict):
        output = step.get("output")
        reason = _quoted(step.get("reason")) if step.get("reason") else "with no reason given"
        lines.append(f"Its last step ended {reason}"
                     + (f" with {_as_data(str(output), 20)} output token(s)." if output is not None else "."))
        if isinstance(output, (int, float)) and output and not step.get("said") and not step.get("called_a_tool"):
            lines[-1] += " That step produced output and neither said anything nor called a tool."
            if step.get("thought"):
                lines[-1] += " It did think: its thinking is in the kept log."
    if told.get("unreadable"):
        lines.append(f"{told['unreadable']} line(s) of the kept log looked like {harness}'s events and could not "
                     "be read, so what they held is not in the facts above.")
    if told.get("log") and Path(told["log"]).is_file():  # a harness never started left no log to point at
        lines.append(f"The kept log: {_as_data(told['log'], None)}")
    if told.get("session"):
        lines.append(f"Session: {_as_data(str(told['session']), 120)}")
    if isinstance(told.get("read_command_gone"), str):
        # The box the command pointed into is gone: the sentence in its place (`_the_record_that_went_with_the_box`).
        lines.append(told["read_command_gone"])
    lines += read_command_said(told.get("harness"), told.get("read_command"), bool(told.get("record_goes_with_the_box")))
    if ended and told.get("failed") and not told.get("attribution"):
        lines.append(attribute_line(told["run"]))
    return lines


# A host as the record keeps the proxy's upstream: letters, digits, dots and hyphens (`delegate._the_proxy_kept`).
_A_HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")


def _requests(value) -> bool:
    """Whether a value off a record is a count of requests: a whole number, not below 0, never a `bool`."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def proxy_said(kept, harness=None, version=None) -> list[str]:
    """What an attempt's proxy for API keys counted, as the run's facts say it (the founder's 2 A of 2026-10-30:
    "the run states the count beside its other facts (zero said in plain words, the Controller names the cause)"),
    and, where the way names the version it was measured on, both version facts side by side, always (his 1 B of
    2026-10-31): "The proxy way for HARNESS was measured on NUMBER; this run's harness is HARNESS vNUMBER."

    Read off the record, as narrowly as it can be: two counts that are whole numbers and a host in a host's shape
    that the credential remover leaves as it is; anything else says nothing. Each version is the NUMBER in its
    first line (`summary._a_version`), else the run's is said as not said. The two are never compared (DISC-4).
    No cause is named.
    """
    if not isinstance(kept, dict):
        return []
    carried, refused, host = kept.get("carried"), kept.get("refused"), kept.get("host")
    if not (_requests(carried) and _requests(refused) and isinstance(host, str) and _A_HOST.fullmatch(host)
            and credentials.redact(host) == host):
        return []
    if not carried and not refused:
        lines = ["No request reached the proxy: the harness did not go through it."]
    else:
        lines = (([f"{carried} request(s) reached the proxy and went to {host}."] if carried else [])
                 + ([f"{refused} request(s) reached the proxy and were not sent on to {host}."] if refused else []))
    from .summary import _a_version  # summary reads through this module: asked where the cycle cannot close

    measured, named = _a_version(kept.get("measured_on")), _as_data(str(harness), 40)
    if measured is not None:
        number = _a_version(version)
        lines.append(f"The proxy way for {named} was measured on {measured}; this run's harness "
                     + (f"is {named} v{number}." if number else "did not say its version."))
    return lines


def _what_the_sandbox_refused_said(told: dict, the_refusals_kept: bool = False) -> list[str]:
    """A sandboxed attempt's facts from macOS and its PATH (root cause 4), as lines. No cause.

    What macOS recorded is written by `delegate._what_the_sandbox_refused` on every sandboxed
    attempt (the founder's 2 A, 2026-10-08), and the words are `sandbox`'s, the ones `judge` says
    for a check. An attempt that FAILED is given a line for each refusal kept; one that did not is
    given one line, the count by kind and the command that shows the kept ones, which is
    `routemark progress`: so `progress` asks for `the_refusals_kept` of any run. The PATH entries
    are a failed attempt's alone.
    """
    from . import sandbox  # sandbox reaches here for `_as_data`

    lines: list[str] = []
    refused = told.get("refused_by_the_sandbox")
    if isinstance(refused, dict):
        lines += (sandbox.refusals_said(refused) if the_refusals_kept or told.get("failed")
                  else sandbox.refusals_in_one_line(refused, told.get("run")))
    entries = told.get("path_under_your_home")
    if isinstance(entries, list) and entries:
        lines.append("Entries of the harness's PATH under your home, which the sandbox reads only where the "
                     "project lists them as readable: " + ", ".join(_as_data(str(entry)) for entry in entries) + ".")
    return lines


def _what_its_checks_were_refused(account: dict) -> list[dict] | None:
    """What macOS recorded the sandbox refusing each check of this run's judgement; None when there is none.

    `{"check", "command", "refused_by_the_sandbox", "tree", "onto"}` each: the number `judge` printed
    the check under (the project's first, then the hidden ones), its command's head as `judge` prints
    it (`judge.check_head`, never a hidden check's source), the record as the judgement keeps it,
    and which tree the check ran on: "judged" for the judgement's own checks, "combined" for those
    a merge after the branch moved ran on the judged change on top of where the branch was
    (`merge._catch_up` keeps them on the judgement as `caught_up`, numbered the same way from 1),
    with `onto`, that commit, for the combined ones and None for the judged ones. The judged tree's
    first, then the combined tree's (the parked row of 2026-10-09, T1, closed in the speed round of
    2026-10-14: `progress` showed only the judged tree's). Command output (Q-21): read off the
    judgement, and nothing is written.
    """
    from . import judge  # judge reaches delegate, which reaches here

    judgement = account.get("judgement")
    if not isinstance(judgement, dict):
        return None
    caught = judgement.get("caught_up")
    trees = [(judgement, "judged", None)]
    if isinstance(caught, dict):
        trees.append((caught, "combined", _as_data(str(caught.get("onto")), 40) if caught.get("onto") else None))
    found = []
    for checked, tree, onto in trees:
        ran = [check for kind in ("checks", "hidden_checks")
               for check in (checked.get(kind) if isinstance(checked.get(kind), list) else [])]
        found += [{"check": number, "command": judge.check_head(str(check.get("command") or "")),
                   "refused_by_the_sandbox": check["refused_by_the_sandbox"], "tree": tree, "onto": onto}
                  for number, check in enumerate(ran, start=1)
                  if isinstance(check, dict) and isinstance(check.get("refused_by_the_sandbox"), dict)]
    return found or None


def _what_its_checks_were_refused_said(told: dict) -> list[str]:
    """For `routemark progress`: under each check of the judgement, a line for each refusal kept.

    Where a passed check's one line points (`judge.sandbox_said`), so it shows them for every
    check that has a record, passed or not; a check the merge ran on the combined tree says so,
    with the commit the judged change was checked on top of (`_what_its_checks_were_refused`).
    """
    from . import sandbox  # sandbox reaches here for `_as_data`

    lines: list[str] = []
    for one in told.get("checks_refused_by_the_sandbox") or []:
        if one.get("tree") == "combined":
            lines.append(f"Check {one['check']} ({one['command']}), when the judged change was checked on top of "
                         f"{one['onto']} at the merge:")
        else:
            lines.append(f"Check {one['check']} ({one['command']}), when this run's result was judged:")
        lines += sandbox.refusals_said(one["refused_by_the_sandbox"])
    return lines


def _used_here_before(harness: str | None) -> list[str]:
    """DISC-2: when this machine last did real work with this harness, a fact out of Routemark's own memory."""
    from . import discover

    when = discover.last_used(harness) if isinstance(harness, str) else None
    if not when:
        return []
    return [f"This machine used {_as_data(harness, 40)} for real work before, last on {_as_data(str(when), 40)}."]


def _the_questions(run_id: str, account: dict) -> dict:
    """`questions`, and `questions_unread` when the folder held more than is read: what `read` adds (OBS-4).

    Never raises for what is in a delegate's folder (`asks.questions_of` reads
    it as narrowly as it can be read): a reader must not be stopped by it.
    """
    if account.get("ended") or account.get("direct"):
        kept = account.get("questions")
        return {"questions": kept if isinstance(kept, list) and kept else None, "questions_unread": None}
    found = asks.questions_of(run_id, account)
    unread = {key: found[key] for key in ("more", "ignored") if found[key]}
    return {"questions": found["questions"] or None, "questions_unread": unread or None}


# --- OBS-8: which runs are live on the same project --------------------------


def _records_that_read():
    """Every run record Routemark has and can read, as {id: account}. Never raises for a bad one.

    The same walk `runs.unfinished` makes, kept here beside the one liveness
    rule: ids are checked with `judge.RUN_ID`, each record is read through
    `judge._read` (the one door, where a link standing in a record's place is
    refused), and a record that will not read is skipped -- one bad record must
    not be able to stop a fact being said about the rest, least of all from
    inside `delegate`, where this is said before anything is spent.
    """
    from . import judge  # judge reaches delegate, which reaches here: asked for where the cycle cannot close

    home = state.existing_home()
    if home is None:
        return {}
    try:
        where = judge.not_a_link(home / "runs")
    except Problem:
        return {}
    if not where.is_dir():
        return {}
    records: dict[str, dict] = {}
    for entry in sorted(where.iterdir()):
        if not judge.RUN_ID.fullmatch(entry.name):
            continue
        try:
            _, account = judge._read(entry.name)
        except Problem:
            continue  # a run we have and cannot read says nothing, here as in `runs`
        if not isinstance(account, dict):
            continue  # it parsed, as a list or a string or a number: not a record, so nothing to say
        records[entry.name] = account
    return records


def _aware(said) -> datetime | None:
    """A time off a record, only when it carries its offset. Two times are compared only when both do.

    A time with no offset against one with an offset cannot be put in order
    without guessing which clock it was written in, and Python refuses the
    comparison outright. Such a time is read as no time at all, so the
    comparison it would have been part of is left out rather than guessed.
    """
    when = _when(said) if isinstance(said, str) else None
    return when if when is not None and when.tzinfo is not None else None


def could_not_say(error: BaseException | None, what: str = "what else is live on this project") -> str:
    """The one line when something could not be worked out: said, and the command carries on.

    OBS-8's by default; the console says `what` for each part of what it shows
    (CON-1). Only the kind of failure is named, never its words: they could
    carry anything a record held. With no error, `what` says why by itself.
    """
    kind = f" ({type(error).__name__})" if error is not None else ""
    return f"Routemark could not work out {what}{kind}, so it says nothing about it."


def _who_started_it(run_id: str, account: dict, records: dict) -> str:
    """The Controller nearest this run up its chain, or "not recorded". Never a guess.

    A continuation stamps a Controller of its own only when it is told one
    (`delegate --after ... --controller`, OBS-7); otherwise it carries the
    chain's, so the `after` links are followed back through the records already
    read and the first attempt that recorded a name answers. A visited set bounds the walk, because a loop in bad records
    is bad data, not a reason to hang. Anything short of a non-empty string at
    the end of the chain -- a missing record, a missing field, a blank -- is
    the plain words for "we do not know", the same answer `runs._controller`
    gives.
    """
    seen = {run_id}
    current = account
    while True:
        named = current.get("controller")
        if isinstance(named, str) and named.strip():
            return named
        after = current.get("after")
        if not isinstance(after, str) or after in seen or after not in records:
            return "not recorded"
        seen.add(after)
        current = records[after]


def _the_scope_of(account: dict) -> list[str]:
    """A record's intended scope, as the strings it names. Not a list reads as none at all."""
    contract = account.get("contract")
    scope = contract.get("scope") if isinstance(contract, dict) else None
    if not isinstance(scope, list):
        return []
    return [entry for entry in scope if isinstance(entry, str)]


def _normalised(entry: str) -> str:
    """One scope entry in the shape overlaps are worked out on: no padding, no leading `./`, no trailing `/`."""
    entry = entry.strip()
    if entry.startswith("./"):
        entry = entry[2:]
    if entry.endswith("/"):
        entry = entry[:-1]
    return entry


def _covers_the_whole_project(entries: list[str]) -> bool:
    """Whether a scope means the whole project: empty (as `judge._outside` reads it), or an entry that normalises to nothing."""
    return not entries or any(_normalised(entry) in ("", ".") for entry in entries)


def _shared_scope(theirs: list[str], ours: list[str]) -> tuple[bool, list[str]]:
    """Where two intended scopes overlap: (the whole project, the shared paths).

    An empty scope -- or one with an entry that normalises to "" or "." -- IS
    the whole project, and the whole project overlaps everything. Otherwise two
    entries overlap when they are equal or one is under the other, and the path
    reported is the deeper of the two, each reported once, sorted. Worked out
    on the FULL scopes: the caps are for what is returned, not for the working.
    """
    if _covers_the_whole_project(theirs) or _covers_the_whole_project(ours):
        return True, []
    shared = set()
    for one in (_normalised(entry) for entry in theirs):
        for other in (_normalised(entry) for entry in ours):
            if one == other:
                shared.add(one)
            elif one.startswith(other + "/"):
                shared.add(one)
            elif other.startswith(one + "/"):
                shared.add(other)
    return False, sorted(shared)


def _as_data(value: str, cap: int | None = 120) -> str:
    """Text off a record, made fit to print as data: redacted, cut to size, and every control character escaped.

    The ONE door for every string OBS-8 puts into a line it says: the project,
    Controller names, times, scope entries, overlap paths. Redacted first, on
    the whole value, so a key is found before anything is cut. Then cut, so an
    escape is never cut in half. Then every control character (C0, DEL and C1,
    carriage return, line feed and tab among them) and the two Unicode line
    and paragraph separators are written as a visible escape, `\\n` as the two
    characters backslash and n: a record's text can then never start a line of
    its own that reads as Routemark's, or move a terminal's cursor or colour.
    """
    cleaned = credentials.redact(value)
    if cap is not None:
        cleaned = cleaned[:cap]
    return "".join(char.encode("unicode_escape").decode("ascii")
                   if unicodedata.category(char) in ("Cc", "Zl", "Zp") else char
                   for char in cleaned)


def _cut(value, cap: int = 120) -> str | None:
    """A string from a record or a contract, as data (`_as_data`). Non-strings stay None."""
    if not isinstance(value, str):
        return None
    return _as_data(value, cap)


SHOWN = 5  # the most entries of any list read off records that OBS-8 shows; the rest are counted


def _capped(entries: list[str], cap: int = SHOWN) -> tuple[list[str], int]:
    """The first few of a list, as data (`_as_data`), and how many were not shown."""
    shown = [_as_data(entry) for entry in entries[:cap]]
    return shown, max(0, len(entries) - cap)


def _holds_the_chain(run_id: str, account: dict, judge, records: dict | None = None) -> bool:
    """Whether this later attempt stands for its chain, so the run it names as `after` is not said.

    It does while it holds the work. It no longer does once it has given the
    work back (`judge.gave_its_work_back`: abandoned and reclaimed, the one rule
    the `--after` gate uses), and it never did if it ended having done no work
    (`diagnose.did_work`, the one answer): such an attempt has no result of its
    own, so the chain's result is the one before it, and that run is what is
    said. It is also the run that stays said when the empty attempt is
    abandoned, which is what Routemark tells a run that did no work to do.

    A caller that has read every record already (`records`, as `_records_that_read`
    returns them) hands them in, and the chain is walked over those: one read of
    the records for a whole document, never one more per chained record. Without
    them the chain is read from disk, as the `--after` gate reads it.

    A record down the chain of a shape nobody wrote is read the way
    `gave_its_work_back` reads anything unreadable, "it did not", and never
    raises out of `live_here`.
    """
    if account.get("ended") is not None and not diagnose.did_work(account):
        return False
    try:
        return not judge.gave_its_work_back(run_id, records)
    except (TypeError, AttributeError):
        return True


def live_here(project, scope=None, leave_out=(), records: dict | None = None) -> dict:
    """OBS-8: which runs are live on this project, who started them, what merged, where scopes overlap.

    LIVE is exactly: the record reads and its id is a run id; it has `started`
    and is on this project; it has not merged and not been abandoned; it is not
    work the Controller did itself; no later attempt that still holds the chain
    names it as its `after` (`_holds_the_chain`: a chain is represented by its
    latest attempt that holds the work, so the earlier ones do not show up for
    ever, and a chain whose latest attempt gave the work back or did none is
    represented by the run before it); and neither it nor its chain's first run is in
    `leave_out` (the run being started, and the chain it carries on, are never
    told to themselves). A run that has finished WORKING but not yet merged or
    been abandoned still counts: its result has not landed, so its scope still
    matters -- unless it ENDED having done no work (`diagnose.did_work`, the
    one answer), because then there is no result to land. A run that has not
    ended counts whether or not it has done any work yet. "Still working" is said with the one liveness answer
    (`_is_alive`), never a second rule.

    Merged meanwhile: every run on the project whose merge landed LATER than
    the oldest live run started -- what changed under the live runs while they
    worked. Overlaps: this task's `scope` against each live run's, and the live
    runs against each other, worked out from the contracts alone.

    `project` is the project AS THE RECORDS HOLD IT (`delegate` records the
    resolved root, and hands the same string here). It is compared as a
    string and never resolved again: a path taken from a record is not acted
    on, and a repository moved since, with a link left at the old path, would
    otherwise match nothing and drop out silently.

    A fact, read from the records at the moment it is asked. Nothing here
    waits, stops, or raises for a record that will not read. A caller asking
    about more than one project (`runs.live_together`) reads the records once
    (`_records_that_read`) and hands them in as `records`; with none handed
    in they are read here.
    """
    from . import judge, runs  # both reach here: asked for where the cycle cannot close

    if records is None:
        records = _records_that_read()
    carried_on = {account["after"] for run_id, account in records.items()
                  if isinstance(account.get("after"), str) and _holds_the_chain(run_id, account, judge, records)}
    left_out = set(leave_out or ())

    live: list[tuple[str, dict]] = []
    for run_id, account in records.items():
        if account.get("started") is None:
            continue  # a record with no start is not a run that is under way
        if account.get("project") != project:
            continue  # live somewhere else
        if account.get("merge") is not None or account.get("abandoned") is not None:
            continue  # finished-with: its result has landed or never will
        if isinstance(account.get("direct"), dict):
            continue  # work the Controller is doing itself is not a delegation in flight
        if account.get("ended") is not None and not diagnose.did_work(account):
            continue  # it ended having done nothing: there is no result of its to land
        if run_id in carried_on:
            continue  # a later attempt represents it
        copy_of = account.get("copy_of")
        if run_id in left_out or (isinstance(copy_of, str) and copy_of in left_out):
            continue  # the run being started, and the chain it carries on
        live.append((run_id, account))
    live.sort(key=lambda item: (str(item[1].get("started") or ""), item[0]))  # oldest started first, then by id

    entries: list[dict] = []
    scopes: list[tuple[str, list[str]]] = []
    for run_id, account in live:
        full_scope = _the_scope_of(account)
        scopes.append((run_id, full_scope))
        shown, more = _capped(full_scope)
        entries.append({
            "run": run_id,
            "controller": _cut(_who_started_it(run_id, account, records)) or "not recorded",
            "started": _cut(account.get("started")),
            "ended": _cut(account.get("ended")),
            # None once it has finished working; before that, the one liveness answer.
            "working": None if account.get("ended") is not None
                       else runs.ALIVE[_is_alive(account.get("delegate_process"))],
            "scope": shown,
            "scope_more": more,
            # Read the same way the overlap working reads it, so the two can never disagree.
            "whole_project": _covers_the_whole_project(full_scope),
        })

    merged: list[dict] = []
    merged_more = 0
    if entries:
        merged, merged_more = merged_since(project, live[0][1].get("started"), records)  # live: oldest first

    overlaps: list[dict] = []
    if scope is not None and entries:
        ours = [entry for entry in scope if isinstance(entry, str)] if isinstance(scope, list) else []
        for (run_id, full_scope), entry in zip(scopes, entries):
            whole, paths = _shared_scope(full_scope, ours)
            if not whole and not paths:
                continue
            shown, more = _capped(paths)
            overlaps.append({"run": run_id, "whole_project": whole,
                             "paths": shown, "paths_more": more})

    between: list[dict] = []
    for first in range(len(scopes)):
        for second in range(first + 1, len(scopes)):
            whole, paths = _shared_scope(scopes[first][1], scopes[second][1])
            if not whole and not paths:
                continue
            shown, more = _capped(paths)
            between.append({"runs": [scopes[first][0], scopes[second][0]], "whole_project": whole,
                            "paths": shown, "paths_more": more})

    return {"project": _as_data(str(project), cap=None), "live": entries, "merged": merged,
            "merged_more": merged_more, "overlaps": overlaps, "between": between}


def merged_since(project, since, records: dict) -> tuple[list[dict], int]:
    """Every run on `project` whose merge landed later than `since`, oldest merge first: the first
    `SHOWN` as `{run, controller, merged}`, and how many more.

    The ONE reading of "what merged on this project since": `live_here` asks it from the oldest live
    run's start, and `runs._waits_on` from a failed review's `judged` time (ROU-199), so the two lists
    can never disagree. `project` is compared as the records hold it, as `live_here` compares it.
    Reads the records handed in; changes nothing.
    """
    cutoff = _aware(since)
    landed: list[tuple[str, dict, object]] = []
    for run_id, account in records.items():
        if account.get("project") != project:
            continue
        merge = account.get("merge")
        if not isinstance(merge, dict):
            continue
        when = _aware(merge.get("at"))
        # A merge with no readable time is included rather than dropped: it
        # happened, and saying less would hide it. One before the cut-off
        # predates everything it is asked for. A time with no offset, on
        # either side, is no time here: that comparison is left out, never
        # guessed.
        if when is not None and cutoff is not None and when <= cutoff:
            continue
        landed.append((run_id, account, when))
    landed.sort(key=lambda item: (item[2] is None, item[2] or _now(), item[0]))  # oldest merge first
    # Capped like the scopes: a run that did work and was never merged or abandoned stays
    # live, and every merge since it started would otherwise be said to every delegation.
    merged = [{"run": run_id,
               "controller": _cut(_who_started_it(run_id, account, records)) or "not recorded",
               "merged": _cut(account["merge"].get("at"))}
              for run_id, account, _ in landed[:SHOWN]]
    return merged, max(0, len(landed) - SHOWN)


def live_said(told: dict) -> list[str]:
    """What `live_here` worked out, as plain lines. Nothing at all when nothing is live.

    Said before an attempt starts and in `runs`: which runs are live, who
    started them, where this task's intended scope overlaps theirs, and what
    merged meanwhile. Facts only -- what to do about an overlap is the
    Controller's and the user's, and nothing here waits or stops.
    """
    if not told["live"]:
        return []
    lines = ["Also live on this project, worked out from the intended scopes the contracts name, "
             "not from what the delegates have touched:"]
    for run in told["live"]:
        if run["working"] is None:
            going = "finished working, not yet merged or abandoned"
        else:
            # "Has not ended" is all a missing `ended` says: a process that is
            # gone is not "still working", and this never calls it that.
            going = {"alive": "has not ended; its process is alive",
                     "not alive": "has not ended; its process is not alive",
                     "cannot tell": "has not ended; whether its process is alive cannot be told"}[run["working"]]
        if run["whole_project"]:
            scope = "the whole project"
        else:
            scope = ", ".join(run["scope"])
            if run["scope_more"]:
                scope += f" and {run['scope_more']} more"
        lines.append(f"Run {run['run']}, started by {run['controller']} at {run['started']}: {going}. "
                     f"Its intended scope is {scope}.")
    whole = {run["run"]: run["whole_project"] for run in told["live"]}
    for overlap in told["overlaps"]:
        if overlap["whole_project"]:
            # "Whole project" names a SIDE, and the wrong side reads as the other
            # one's scope: say whose it is.
            if whole.get(overlap["run"]):
                lines.append(f"Run {overlap['run']}'s intended scope is the whole project, so it "
                             "overlaps this task's.")
            else:
                lines.append(f"This task's intended scope is the whole project, so it overlaps run "
                             f"{overlap['run']}'s.")
        else:
            paths = ", ".join(overlap["paths"])
            if overlap["paths_more"]:
                paths += f" and {overlap['paths_more']} more"
            lines.append(f"Run {overlap['run']}'s intended scope overlaps this task's at {paths}.")
    if told["merged"]:
        lines.append("Merged on this project since the oldest of these started:")
        for merge in told["merged"]:
            lines.append(f"Run {merge['run']}, started by {merge['controller']}, merged at "
                         f"{merge['merged']}.")
        if told["merged_more"]:
            lines.append(f"And {told['merged_more']} more merged.")
    return lines


def _what_has_been_said(where: Path) -> str:
    """The redacted words of the harness so far. A log that is not there yet is nothing said."""
    try:
        return (where / LOG).read_text()
    except OSError:
        return ""


def _when_it_last_said_something(where: Path) -> datetime | None:
    try:
        seen = (where / LOG).stat()
    except OSError:
        return None
    if not seen.st_size:
        return None
    return datetime.fromtimestamp(seen.st_mtime, timezone.utc)


def _how_long(seconds: float | None) -> str:
    if seconds is None:
        return "no time at all"
    if seconds < 90:
        return f"{seconds:.0f}s"
    if seconds < 5400:
        return f"{seconds / 60:.0f} min"
    return f"{seconds / 3600:.1f} hours"


def said(told: dict) -> list[str]:
    """The same facts in plain lines, in the order a person reads them.

    Facts only. Nothing here says a run has gone on too long, is stalled, or
    should be stopped: whether this run is going anywhere is the Controller's
    judgement, and telling the user is the Controller's job (Q-16).
    """
    if told["direct"]:
        return _direct(told)
    if told["ended"]:
        first = (f"Run {told['run']} has finished. It ran for {_how_long(told['seconds'])}, "
                 f"from {told['started']} to {told['ended']}.")
    elif told["alive"] is True:
        first = (f"Run {told['run']} is still going. It started {told['started']} and has been "
                 f"running {_how_long(told['seconds'])}.")
    elif told["alive"] is False:
        first = (f"Run {told['run']} started {told['started']}, recorded no end, and its "
                 f"`routemark delegate` process is not there any more.")
    else:
        first = (f"Run {told['run']} started {told['started']} and recorded no end. Whether it is "
                 "still going cannot be told from this machine.")
    lines = [first]
    if told["interrupted"]:
        # The founder's decision A (2026-09-26): with no terminal on its standard input, the signal
        # that reached `routemark delegate` is said as that, never as a person's stop.
        lines.append(f"It was interrupted at {told['interrupted']['at']} "
                     f"({told['interrupted']['by']})"
                     + (": its `routemark delegate` command was signalled without a terminal."
                        if told["interrupted"].get("terminal") is False else "."))
    if told.get("held"):
        # DELEG-11: the hold is a fact with a time, said as a stop by hand is. What to do next is
        # `runs.what_is_next_said`'s, which `progress` ends on: the judge line and the two commands.
        lines.append(f"It was {hold_said(told['held'], told['harness'])}")
    elif told.get("budget") is not None and not told["ended"]:
        # With how much of it is used so far: this attempt's own usage, in the count the hold compares.
        lines.append(budget_said(told["budget"], told.get("usage")))
    lines.append({True: "Its `routemark delegate` process is alive.",
                  False: "Its `routemark delegate` process is not alive."}.get(
                      told["alive"],
                      "This machine would not say whether its `routemark delegate` process is "
                      "alive, so that cannot be told."))
    if told.get("waiting_on"):
        lines.append(waiting_said(told["waiting_on"]))
    so_far = _so_far(told)  # the one rule, which what the attempt used is said by too (`used_said`)
    if told.get("finishing"):
        # Not quiet and not hung: the harness has ended and Routemark is doing its own work.
        lines.append(finishing_said(told["harness"], told["finishing"]))
    if told["since_last_said"] is None:
        lines.append(f"{told['harness']} said nothing." if told.get("finishing")
                     else f"{told['harness']} has said nothing yet.")
    else:
        if not told["ended"] and not told.get("finishing"):
            # A finished run is not quiet, it is over: the steps and its last words follow.
            lines.append(f"Nothing has been said for {_how_long(told['since_last_said'])}.")
        if told["steps"] is not None:
            lines.append(f"{told['steps']} step(s) finished{so_far}: {_tokens(told['usage'])}, as "
                         f"{told['harness']} reported them.")
            # MEAS-9: what the attempt used, where "reported a cost of N, in its own unit" used to be
            # said. Worked out here, where it is said, and never in `read`; a sentence that cannot be
            # worked out is left out, on its own.
            lines += used_said(told)
        else:
            lines.append(f"No step has finished{so_far}, so there are no tokens to report.")
        # Quoted as data (FIX-2): a harness's last words can hold a newline and then a line that
        # reads as Routemark's own (Codex's review of the who-concludes round, C5).
        lines.append(f"The last thing {told['harness']} said: "
                     f"{_quoted(told['message'], LAST_WORDS, LAST_WORDS_CUT)}"
                     if told["message"] else
                     f"{told['harness']} has said something, but nothing that is a message.")
    lines += all_asked_said(told)
    for question in told.get("questions") or []:
        lines.append(question_said(question, told["run"], waiting=not told["ended"],
                                   project=told.get("project"), record=told))
    from . import wake  # OBS-9: what its Controller was told, in the one place it is put into words

    lines += wake.told_said(told.get("controller_told"))
    # `progress` is where the one line about the sandbox's refusals points, for an attempt and for a
    # check of its judgement alike: so here a line for each one kept, of any run.
    return (lines + questions_unread_said(told) + evidence_said(told, the_refusals_kept=True)
            + _what_its_checks_were_refused_said(told))


def questions_unread_said(told: dict) -> list[str]:
    """`questions_unread`, in one line or none: what `progress` and a bounded wait both say of it (OBS-4)."""
    unread = told.get("questions_unread") or {}
    if not unread:
        return []
    return [f"Its ask folder also holds {unread.get('more', 0)} more numbered question(s), not "
            f"read, and {unread.get('ignored', 0)} other name(s), which are not questions."]


# The most of a question or an answer one line shows. The record keeps up to `asks.CAP`.
QUOTED = 2000
# The most of the delegate's own closing summary a finished run shows (the founder, 2026-10-03, the
# overnight's measure: they averaged 1,668 characters a run and the loop skill says never to review on
# them). The whole is in the kept log, which the same lines name below.
LAST_WORDS = 300
LAST_WORDS_CUT = " (cut here: the whole is in the kept log, named below)"


def _quoted(value, at_most: int = QUOTED, cut: str = " (cut here)") -> str:
    """Words a delegate or a Controller wrote, as data: `_as_data`, in quotes nothing inside them can close."""
    text = credentials.redact(str(value))
    shown = _as_data(text.replace("\\", "\\\\").replace('"', '\\"'), at_most)
    return f'"{shown}"' + (cut if len(text) > at_most else "")


def empty_question_said(number) -> str:
    """What an EMPTY question file is (`asks.questions_of`'s `empty`), in the words every reader uses:
    `progress`, `report`, `runs` and the console (whose page says the same). Never a question "" (F37)."""
    return f"question {number}'s file is there and empty: still being written, or a write that failed"


def question_said(question: dict, run_id: str, waiting: bool = True, project: str | None = None,
                  record=None) -> str:
    """One question the delegate asked through its ask folder (OBS-4), in one line, with its times.

    The question and the answer are QUOTED as data (`_quoted`): the delegate's
    words can say anything, including things addressed to whoever reads them,
    and a control character in them is shown, never obeyed. A question not yet
    answered carries the exact next command, filled in: `routemark answer` while
    the delegate may still be waiting, and the continuation with the answer as
    its instruction once the run has ended (`waiting` False). Facts, and the
    command; what to answer is the Controller's. `record` is the run's record, or
    what `read` hands back of it, where the caller has it: the continuation is
    then followed by the same command without its session (`without_its_session_said`).
    """
    # The number and the times are read by Routemark itself from the folder; off a record they are
    # still text a record holds, so they go through the same door as everything else here.
    number, at = _as_data(str(question.get("number")), 12), _as_data(str(question.get("at")), 40)
    line = (f"It asked question {number} at {at}, and {empty_question_said(number)}" if question.get("empty")
            else f"It asked question {number} at {at}: {_quoted(question.get('question'))}")
    if question.get("cut"):
        line += f" (longer than {asks.CAP // 1024} KiB, so cut)"
    if "answered_at" in question:
        return (f"{line}; answered at {_as_data(str(question['answered_at']), 40)}: "
                f"{_quoted(question.get('answer'))}.")
    if waiting:
        return (f"{line}; not yet answered. Answer it: `{answer_command(run_id, number)}`. "
                f"{ANSWER_FILE_SAID}")
    known = isinstance(project, str) and bool(project)
    carry_on = carry_on_command(run_id, project)
    return (f"{line}; not yet answered, and the run has ended, so nobody is waiting. Carry it on with your "
            f"answer: `{carry_on}`.{and_without_its_session(record, carry_on)} "
            f"{ANSWER_FILE_SAID if known else ANSWER_FILE_AND_PROJECT_FOLDER_SAID}")


# The named blanks of the two commands below, said beside them (the founder's decision 2 of
# 2026-10-03, evening): a shell variable in double quotes pastes; English in angle brackets is a
# redirect to a shell. Whatever Routemark knows is filled in; these are the Controller's to choose.
ANSWER_FILE_SAID = ("$ANSWER_FILE stands for a file holding your answer as plain text, and goes in place of "
                    "the variable.")
ANSWER_FILE_AND_PROJECT_FOLDER_SAID = ("$ANSWER_FILE stands for a file holding your answer as plain text and "
                                       "$PROJECT_FOLDER for the project's folder, and each goes in place of its "
                                       "variable.")


def answer_command(run_id: str, number) -> str:
    """The command that answers a question while the delegate may still be waiting (OBS-4), filled in."""
    return f'routemark answer --run {run_id} --question {number} --answer "$ANSWER_FILE"'


def carry_on_command(run_id: str, project) -> str:
    """The continuation that carries an ended run on with the answer as its instruction (OBS-4, DELEG-8)."""
    where = (shlex.quote(credentials.redact(project)) if isinstance(project, str) and project
             else '"$PROJECT_FOLDER"')
    return f'routemark delegate --project {where} --after {run_id} --instruction "$ANSWER_FILE"'


def all_asked_said(told: dict) -> list[str]:
    """Everything a delegate asked through its harness (OBS-4), a line each, in the order asked.

    The one place `progress` and the ending lines of `delegate` and `wait` (`waiting.ended_said`)
    take them from, so the three can never say it differently (W-9, the second rehearsal).
    """
    return [asked_said(asked, told.get("harness")) for asked in told.get("asked") or []]


def asked_said(asked: dict, harness: str | None) -> str:
    """One thing a delegate asked (OBS-4), in one line: `progress` and `report` both say it this way.

    The delegate's words are QUOTED, and quoted ONCE, so where they begin and
    end is never in doubt and nothing in them reads as Routemark's own line.
    A question's words are written as a JSON string. A refused permission's
    are the input of the call it wanted to make, which the harness's reader has
    already written as JSON where it keeps them: said as they stand when they
    are still exactly that (`_written_as_json`), and as a JSON string when
    they are anything else. Both through the remover first.
    They are data for the Controller to read, never an instruction. A fact,
    with no advice: what to do about it is the Controller's (the loop skill).
    """
    when = f"at {asked.get('at')}" if asked.get("at") else "at a time the harness did not say"
    words = asked.get("question")
    cleaned = credentials.redact(words) if isinstance(words, str) else None
    quoted = json.dumps(cleaned) if cleaned is not None else None
    if asked.get("tool") == "question":
        return (f"It asked a question {when}: {quoted}" if quoted else
                f"It asked a question {when}, and {harness} did not keep its words.")
    if cleaned is not None and _written_as_json(cleaned):
        quoted = cleaned  # quoted once already, where it was kept: quoted again it read `"{\"command\": ...}"`
    return (f"It asked {when} for permission to use {asked.get('tool')}, and {harness} answered no "
            "for the user, as it does whenever nobody is there to answer"
            + (f". What it wanted to do: {quoted}" if quoted else "") + ".")


def _written_as_json(text: str) -> bool:
    """Whether a refused permission's kept words are the one line of JSON its harness's reader wrote.

    The reader keeps the input of the refused call as `json.dumps` writes it
    (the adapter's `_asked`, which says so too): one line of plain ASCII, every
    string in it in quotes, with its own quotes, backslashes, line breaks and
    control characters escaped. That is the delegate's words quoted once, and it is
    the only shape said as it stands. It is matched as narrowly as it can be,
    since it comes off a record: read back and written again it must be the
    same text to the character, which no line break, no character beyond
    ASCII and nothing before or after it passes; and it must be an object, a
    list or a string, each with an opening and a closing mark of its own.
    Words kept cut, words the remover took a piece of the JSON out of, and
    words no reader of Routemark's wrote are none of them that.
    """
    try:
        held = json.loads(text)
        return isinstance(held, (dict, list, str)) and json.dumps(held) == text
    except (ValueError, RecursionError):
        return False


def _direct(told: dict) -> list[str]:
    """Q-17: a run whose worker is the Controller. No harness, no copy, nothing to watch.

    Read through the same command as any other run, because it is one. What
    there is to observe is when it began and whether it has ended. What the work
    cost is said where it is worked out, by `direct end`, and kept on the
    record -- the same boundary a merge and an abandonment keep.
    """
    from . import measure  # here, so that reading a run never pulls in the measuring

    who = measure.named(told["direct"].get("controller"))
    lines = [f"Run {told['run']} is work the Controller ({who}) did itself, not a delegation. "
             f"It began {told['direct'].get('began')}."]
    if told["ended"]:
        lines.append(f"It ended {told['ended']}, after {_how_long(told['seconds'])}.")
    else:
        lines.append("It has not ended. Record the end with "
                     f"`routemark direct end --run {told['run']}`.")
    lines.append("There is no delegate, no private copy and no result to judge.")
    return lines


def _tokens(usage: dict | None) -> str:
    """Whatever the harness counted, in its own words. Nothing here is converted or compared.

    Cost is said apart from the token counts, because a number of tokens and a
    number of pounds side by side read as the same kind of thing and are not:
    it is `used_said`'s third sentence (MEAS-9), with two decimals, since printed
    as it came it read "0.14263800000000001" (F18).
    A counter that is not a plain number (a nested cache count, say) is left
    for `--json`: it is in the record either way, and this line is for reading.
    """
    if not usage:
        return "no tokens reported"
    counted = [f"{value} {name}" for name, value in sorted(usage.items())
               if name not in ("steps", "cost")
               and isinstance(value, (int, float)) and not isinstance(value, bool)]
    return ", ".join(counted) if counted else "no tokens reported"
