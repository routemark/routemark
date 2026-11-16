"""The state home: the one directory where Routemark keeps what it knows (INST-2)."""

from __future__ import annotations

import contextlib
import os
import re
import secrets
import stat
from datetime import datetime, timezone
from pathlib import Path

from .errors import Problem, Refusal, the_same_command

MARKER = "routemark-home.toml"

# Kinds of record kept in the home -> {field with a fixed set of values: those values}.
# A kind is added here when the module that keeps it lands. The census pins the total.
RECORD_KINDS: dict[str, dict[str, tuple[str, ...]]] = {
    "used": {},  # DISC-2: what this machine has used for real work
    "runs": {  # MEAS-1: one directory per run: the contract, what was used, the output, how it ended
        # FIX-2 names no cause (the founder, 2026-09-24): a run states what it saw -- its exit code,
        # the harness's own error, how its last step ended -- as plain facts, and a record written
        # before then may still carry a `diagnosis`, which nothing reads.
        "attribution": ("delegate", "routemark", "contract", "environment"),  # FIX-6, the Controller's
        "verdict": ("pass", "pass-with-findings", "fail"),  # JUDGE-4
        # TEAM-1 format 5, the founder's yes of 2026-10-18: the finding category the Controller may name
        # for an attempt at `attribute` (FIX-6), one of five words and never free text; and the containment
        # the run was started with, after a floor's raise (TEAM-5), which the summary sends on a merge.
        "category": ("tests-missing", "wrong-file-touched", "did-not-run-the-check", "did-not-follow-the-task",
                     "other"),
        # The third, `image` (ROU-200; the founder's 0 A of 2026-10-29, the census line his).
        "containment": ("open", "sandboxed", "image"),
    },
    "skills": {},  # SKILL-5, SETUP-5: the skills kept on this machine, shipped and its own
    "organisations": {},  # TEAM-2: connections and confirmed delivery receipts
    # The index of closed tasks (the founder's 2 A of 2026-10-14; `closed`): one file, named as the kind
    # is, one line per closed task appended at the close, read with the open runs' records by the runs
    # document, the summary and the sender. Rebuildable from the records, which stay the truth.
    "closed": {},
    # OBS-9 (the founder's 5 A of 2026-10-16): the wake record, `wake.json`, beside each run's own record in
    # `runs/<run id>/`, written by Routemark's launcher and by nothing else: the Controller's chat it is bound
    # to, and each event's send and acceptance. It goes with the run's directory (`wake`).
    "wake": {},
}

# Routemark's own ENDPOINTS in the home: not records, never read back as facts, and named here so
# that what may sit in the home is declared in one place (INST-2). One today: the launcher's unix
# socket (DELEG-10), owner-only, which the founder chose to keep in the home rather than move
# (2026-09-24), because a socket path holds 104 bytes and the home is already out of a delegate's reach.
LAUNCHER_SOCKET = "launcher.sock"
ENDPOINTS: tuple[str, ...] = (LAUNCHER_SOCKET,)

# The machine's id (TEAM-1): "a stable random id of the Routemark home the row came from, so a ledger
# can say from how many machines a key sends and nothing else about the machine". Its own small file
# in the home, beside the marker, and NOT one of the endpoints above: that list is for things never
# read back as facts, and this is read back, as the `machine` fact of the summary. The founder's yes
# of 2026-10-10 (his 1 A): "made the first time a document for an organisation is asked for
# (`summary --json --org`, later the sender). It is made once and never rewritten, and a home that
# never names an organisation never has one." One line: the id, 32 hex characters (`machine_id`).
MACHINE_ID = "machine-id"
_AN_ID = re.compile(r"[0-9a-f]{32}")
_ID_FILE_CAP = 64  # bytes: an id and its line end are 33, and nothing larger is one

# Why a home has no id to give, where one was looked for: what was seen, for whoever says it
# (`summary`). Each goes with what the operating system said, where it said anything.
NO_HOME, NOT_MADE, NOT_READ = "no home", "not made", "not read"


def new_run_id() -> str:
    """The id of a new run: when it started, and enough randomness to be its own.

    Made here, beside the declaration of the records it names, because two
    things open a run -- a delegation, and the Controller recording work it does
    itself (Q-17) -- and one shape of id is what `judge.a_run_id` checks before
    the id is ever part of a path.
    """
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + secrets.token_hex(3)


def home() -> Path:
    """Where the state home is. The only place that decides."""
    chosen = os.environ.get("ROUTEMARK_HOME")
    return Path(chosen).expanduser() if chosen else Path.home() / ".routemark"


def is_ours(directory: Path) -> bool:
    """True when the directory is missing, empty, or already marked as Routemark's.

    Empty is asked first. Attempts run side by side (DELEG-3), so two can open
    a new home at once, and the marker is the first thing either puts in it:
    asked the other way round, the marker could land between the two questions
    and a home just made by Routemark would read as somebody else's.
    """
    if not directory.exists():
        return True
    if not directory.is_dir():
        return False
    return not any(directory.iterdir()) or (directory / MARKER).is_file()


def _not_ours(directory: Path) -> Refusal:
    return Refusal(
        "INST-2",
        f"{directory} already holds something that is not Routemark's state, so it was left alone.",
        "Choose where Routemark keeps its state by setting ROUTEMARK_HOME to an empty or new directory.",
    )


def existing_home() -> Path | None:
    """The state home if there is one, for reading. Never creates it."""
    directory = home()
    if not is_ours(directory):
        raise _not_ours(directory)
    return directory if directory.is_dir() else None


def open_home() -> Path:
    """The state home, created and marked on first use.

    A directory that holds something else is never read or written: on a
    machine that ran the earlier control plane, the default location is that
    plane's live state.

    A home that is new is made and marked here, the first things ever written in it, so one that
    cannot be made or marked is said here (`a_first_write_in`). One that is there and marked opens
    without a write: its marker is a name already there, which is not the home refusing anything.
    """
    directory = home()
    if not is_ours(directory):
        raise _not_ours(directory)
    with a_first_write_in(directory):
        directory.mkdir(parents=True, exist_ok=True)
        try:
            with open(directory / MARKER, "x") as marker:  # exclusive: never follows a link left in its place
                marker.write("# Routemark keeps its state in this directory.\nlayout = 1\n")
        except FileExistsError:
            pass
    return directory


@contextlib.contextmanager
def a_first_write_in(directory: Path, instead=None):
    """What a command first makes in the home is made inside this: a home that cannot be written is said plainly.

    A home that is there and marked opens without a write, so a home this process may not write is
    first met at the first thing a command makes in it. Under Codex on Linux the Controller's own
    sandbox makes the whole home read-only, and the operating system's refusal reached the user as a
    traceback (the Windows report's finding 3, 2026-10-06). It is a Problem in plain words instead:
    the home's path and the system's own words, as data, then what to do. No cause is named (FIX-2):
    Routemark cannot know that a sandbox is why, so the sandbox is an "if". Nothing has been kept by
    then, and the same command works wherever the home can be written. The ONE place those words are:
    the making and marking of a new home (`open_home`), a new run's directory (`new_run`), the one
    directory `routemark checks` makes and the lock a command takes on a run (`judge._locked`) are
    all made inside it, and nothing here removes anything from what is said, because the one remover
    every stop's words go through is `cli._as_said`.

    `instead` is for the one command whose first write comes after it has already done something:
    `routemark stop` takes the run's lock once its signal has been sent and the process has ended,
    and there "Nothing was started" would be untrue. It is called with the clause that says which
    home and what the operating system said, and raises that command's own Problem around it. The
    clause is built here and nowhere else, so the home is never said two ways.
    """
    try:
        yield
    except FileExistsError:
        raise  # a name already there is not the home refusing a write, and is not said as one
    except OSError as error:
        cannot = (f"Routemark's home at {directory} cannot be written from here (the operating system said: "
                  f"{error.strerror or error})")
        if instead is not None:
            instead(cannot)
        raise Problem(
            f"{cannot}. Nothing was started and nothing was recorded.",
            # The command comes last in its sentence: when it cannot be printed as it was typed, what
            # is said in its place is a clause of its own, and nothing is left trailing after it.
            "If the Controller ran this command inside its own sandbox, which can make Routemark's home "
            f"read-only, run it outside that sandbox: {the_same_command()}. Otherwise fix what the operating "
            "system said, and run it again.") from None


def new_run(directory: Path) -> tuple[str, Path]:
    """A new run's id and its directory in the opened home, made: the first thing a run writes, for
    both things that open one (`new_run_id`). A home that cannot be written is said there
    (`a_first_write_in`).
    """
    run_id = new_run_id()
    record_dir = directory / "runs" / run_id
    with a_first_write_in(directory):
        record_dir.mkdir(parents=True)
    return run_id, record_dir


# --- the machine's id (TEAM-1) ------------------------------------------------


def _the_id_in(held: int) -> str | None:
    """The id in the home held open, or None where its file is not there.

    Read the way anything at a fixed path in the home is: opened without following a link and
    without waiting on a pipe, a regular file, no larger than an id's file is, and matched to the
    one shape an id has before anything of it is used; then the remover must leave it as it is,
    because what is handed back is printed. Raises OSError where it cannot be opened or read, and
    ValueError where what is there is not one id. Neither is ever a stop: `machine_id` says it.
    """
    from . import credentials  # asked for here: nothing else in this module reads it

    try:
        descriptor = os.open(MACHINE_ID, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=held)
    except FileNotFoundError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("not a regular file")
        raw = os.read(descriptor, _ID_FILE_CAP + 1)
    finally:
        os.close(descriptor)
    found = raw.decode("ascii").removesuffix("\n")  # anything but ASCII is a ValueError too
    if len(raw) > _ID_FILE_CAP or not _AN_ID.fullmatch(found) or credentials.redact(found) != found:
        raise ValueError("not one id")
    return found


def _make_the_id_in(held: int) -> None:
    """Put a new id in the home held open, unless one is there by now.

    Made exclusively and owner-only, as the home's marker is made exclusively: written whole under
    a name of its own first, then given its name with a hard link, which never takes the place of
    a name that is there. So a reader never meets half an id, and where two commands make one at
    once the one that loses makes nothing over the other's (`machine_id` then reads the other's).
    Raises OSError where the home cannot be written.
    """
    writing = f".{MACHINE_ID}.{secrets.token_hex(8)}.tmp"
    descriptor = os.open(writing, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=held)
    try:
        with os.fdopen(descriptor, "w", encoding="ascii") as handle:
            handle.write(secrets.token_hex(16) + "\n")
        with contextlib.suppress(FileExistsError):  # another command's is there by now: it stands
            os.link(writing, MACHINE_ID, src_dir_fd=held, dst_dir_fd=held)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(writing, dir_fd=held)


def machine_id(make: bool = False) -> tuple[str | None, tuple[str, str | None] | None]:
    """This home's id; and, where one was looked for and there is none to give, why: what was seen
    (NO_HOME, NOT_MADE or NOT_READ) with what the operating system said, where it said anything.
    `(None, None)` where there is simply none yet and nobody asked for one to be made.

    `make` is for a document for an organisation that holds something and for nothing else (the
    founder's 1 A of 2026-10-10, and his yes of the same day for a name no project names;
    `summary.document` is the one place that decides it): the whole machine's document and the
    console read the id where it is there and never make it, so a home that never names an
    organisation never has one. It is made once and never rewritten: a file that is there and is
    not one id is left exactly as it is, and said.

    It never makes a home. A home is one Routemark has marked: a folder that is not there has no id,
    and neither has an empty one, where a file put in before the marker would make every later
    command read the folder as somebody else's (`is_ours`).

    Never raises (POL-4: a fact about the machine is never a reason to stop a document). Where the
    home cannot be written, as under a Controller's own sandbox, that is NOT_MADE and the system's
    own word for it; nothing here names the home's path, because what is said of this goes into a
    document that leaves the machine.
    """
    directory = home()
    try:
        if not (directory / MARKER).is_file():
            return None, ((NO_HOME, None) if make else None)
        held = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return None, (NOT_READ, None)
    try:
        found = _the_id_in(held)
        if found is None and make:
            try:
                _make_the_id_in(held)
            except OSError as error:
                return None, (NOT_MADE, error.strerror or type(error).__name__)
            found = _the_id_in(held)  # whichever command made it, what is said is what is there
    except (OSError, ValueError):
        return None, (NOT_READ, None)
    finally:
        os.close(held)
    return found, ((NOT_READ, None) if found is None and make else None)
