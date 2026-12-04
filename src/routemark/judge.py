"""Judging a result: one exact tree, every check on it, and a verdict on that tree.

`capture` takes what the delegate produced as a git tree, writes that tree out
into a fresh directory of the Controller's, and from then on looks at nothing
else. The copy is read once, by `copy.snapshot`, which never lets git near it
(SAFE-5); after that the delegate can keep working and it cannot change what is
being judged (JUDGE-1). The export is hashed back to the tree before anything
runs on it, so "exactly what was judged" is checked rather than assumed.

`capture` decides nothing. It reports facts -- what changed, what is outside
the intended scope, what the credential scan found, what each check exited with
or why it could not run -- and a reviewer gives the verdict through
`record_verdict`. A check that could not run is not the delegate's failure
(JUDGE-7), so it carries no exit code and says why; capture it again when the
reason is gone.

What the Controller owns is not the delegate's to change. `routemark.toml` in
the result is compared with the one the start commit had, and any difference is
refused (DELEG-6); when the start commit had none, the delegate was never given
one and any is refused. A change outside the contract's scope is not: it is a
finding the reviewer sees (DELEG-5).
"""

from __future__ import annotations

import contextlib
import errno
import fcntl
import hashlib
import json
import os
import re
import secrets
import shlex
import unicodedata
import shutil
import stat
import subprocess
import time
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from pathlib import Path
from typing import NamedTuple

from . import copy, credentials, delegate, image, measure, project, sandbox, state
from .errors import Problem, Refusal, the_same_command
# stop imports nothing of Routemark's at its top but errors: no cycle
from .stop import after_a_copy_gone, copy_gone, over_already

# One of these three, and nothing else (JUDGE-4). Declared in state.RECORD_KINDS.
VERDICTS = ("pass", "pass-with-findings", "fail")

# Generous: a project's own checks may build and test. A check that outlasts it
# has not failed, it has not finished, and that is JUDGE-7's distinction.
CHECK_TIMEOUT_SECONDS = 1800

JUDGED = ".judged"  # <state home>/work/<run id>.judged: the export, outside the copy
OBJECTS = ".git"    # <state home>/work/<run id>.git: the Controller's store for the tree
BUILDING = ".building"  # the next export, beside the one in use until it is whole
REPLACED = ".replaced"  # the one it takes over from, on its way out

# On a SANDBOXED project (SAFE-1) a sandbox has ONE writable place, and what is worked on is a
# directory of its own inside it, with the private home and the short temporary directory the
# sandbox module makes beside it. So the chain's copy is not `work/<first run's id>` there:
BOX = ".box"   # <state home>/work/<first run's id>.box: a sandboxed chain's one writable place
COPY = "copy"  # <that>/copy: the private copy. `home` and `t` beside it are the sandbox module's
# The checks run code the delegate wrote, so on a sandboxed project they run inside a sandbox too,
# with a writable place of their OWN: never the delegate's, where something it left running could
# rewrite the export under a check (JUDGE-1).
CHECKS = ".checks"  # <state home>/work/<run id>.checks: the one writable place of a run's checks
EXPORT = "export"   # <that>/export: the judged tree, written out. `home` and `t` beside it again
CHECKS_PROFILE = "checks"  # <state home>/runs/<run id>/checks: their profile, with the run's record
# <that write root>/hidden-<random>: ONE hidden check's own home and temporary directory, made
# empty just before it starts and taken away when it ends (JUDGE-2, the founder, 2026-09-27).
HIDDEN_HOME = "hidden-"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# The only shape a run id has: `delegate` makes it and nothing else does.
RUN_ID = re.compile(r"[0-9]{8}T[0-9]{6}-[0-9a-f]{6}")


def a_run_id(run_id) -> str:
    """The run id, checked before it is ever part of a path.

    Everything the judge and the merge do to a run is done by path built from
    its id: the copy to read, the store, the export, the lock, the record. A
    name that walks out of the working area walks into the records that are the
    track record, so a name that is not a run id is not a run at all.
    """
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise Problem(
            f"Routemark has no run called {run_id!r}.",
            "Check the run id from when the task was delegated: it looks like 20260919T101530-4f21ab.",
        )
    return run_id


def gave_its_work_back(run_id, records: dict | None = None) -> bool:
    """Whether the attempt that carried a run on has given the work back to it.

    It has when it was abandoned AND its working area has been taken away (so nothing of the abandoned
    attempt is left in a copy for the earlier run to be judged from), AND the same is true of whatever
    carried IT on in turn: in a chain A -> B -> C, abandoning B gives A nothing while C is still working
    in the chain's copy. Anything unreadable is "no". A chain is walked at most as far as it is long.

    The one rule, and the one place it is applied: the `--after` gate reads each record of the chain
    from disk as it is asked; a reader that has every record in hand already (`records`, as
    `progress._records_that_read` returns them, one read for the whole document) hands them in and the
    walk reads those instead. A record missing from them is unreadable, so "no".
    """
    def from_disk(run_id):
        return json.loads((where_a_run_is_kept(a_run_id(run_id)) / "run.json").read_text())

    read = from_disk if records is None else records.__getitem__
    seen = set()
    while run_id and run_id not in seen:
        seen.add(run_id)
        try:
            account = read(run_id)
        except (Problem, OSError, ValueError, KeyError):
            return False
        if "abandoned" not in account or "reclaimed" not in account:
            return False
        run_id = account.get("resumed_as")
    return True


def _the_chains_copy(run_id: str, account: dict) -> str:
    """The id whose directory holds this chain's copy, out of the run's own `copy_of`.

    A chain of attempts shares one private copy, and that copy keeps the id of
    the FIRST attempt for the whole chain and is never renamed: a harness
    session belongs to the directory it was created in, so a copy a session is
    to be continued in must keep its path (a real delegation on 2026-09-19, and
    the harness's own report). `copy_of` is the fact on the run that says which
    id that is; the path is always derived from it, and a path written in a
    record is never acted on (U1).

    `copy_of` comes out of a record, which on an open project is a file a
    delegate can reach, and the path built from it is one this module reads and
    `merge` deletes. So it is confined cheaply: it is a run id, there is a run
    of that id, and that run worked on this project. A record somebody
    deliberately rewrote is out of scope on an open project -- the charter's
    last paragraph -- and the sandbox is where that is answered.
    """
    chain = account.get("copy_of")
    if chain is None or chain == run_id:
        return a_run_id(run_id)  # a first attempt's copy is its own
    chain = a_run_id(chain)
    _, held = _read(chain)
    if held.get("project") != account.get("project"):
        raise Problem(
            f"Run {run_id} says the private copy it worked in is run {credentials.redact(chain)}'s, but "
            f"that run was an attempt on {credentials.redact(str(held.get('project')))} and this one on "
            f"{credentials.redact(str(account.get('project')))}.",
            f"Look at the record of run {run_id}: a chain of attempts is one project's work. Delegate "
            "the task afresh if it cannot be trusted.",
        )
    return chain


def a_copy_of_its_own(run_id: str, account: dict) -> str:
    """The id whose directory in the working area holds this run's private copy.

    One copy is worked in by one run at a time. An attempt that carried
    another's delegate session on works in the chain's copy and holds its
    session (DELEG-8), so the run it carried on from has nothing of its own
    left: judging it would capture the newer attempt's work as if it were its
    own, and merging it would put a tree nobody is working on any more over the
    chain that is still going. Both say so and name the run that has the work,
    rather than half doing either.
    """
    later = account.get("resumed_as")
    if later and not gave_its_work_back(later):  # an abandoned, reclaimed successor gives the work back
        later = credentials.redact(str(later))  # out of a record: said, so redacted before it is
        raise Problem(
            f"Run {run_id} is being carried on by run {later}, which is working in the chain's private "
            f"copy and holds its delegate session, so there is nothing of run {run_id} left to work on "
            "by itself.",
            f"Judge and merge run {later}: it holds this work, and it merges onto where run {run_id} "
            "started.",
        )
    return _the_chains_copy(run_id, account)


def where_the_copy_is(run_id, account: dict) -> Path | None:
    """The directory holding this run's private copy right now, or None when it has none.

    The one place anything asks "does this run still have its copy?". It is no
    longer "work/<its own id> is there": down a chain the one copy keeps the
    first attempt's id, and the run working in it is the last of the chain.

    None, never a raise, for a run a later attempt is still carrying on (the
    copy is that attempt's), for a `copy_of` that does not confine, for a
    machine with no working area, and for a copy that is simply gone. A link
    standing where the copy should be is not the copy and is never followed.
    """
    try:
        where = where_a_chains_copy_sits(a_copy_of_its_own(a_run_id(run_id), account))
    except Problem:
        return None
    return None if where.is_symlink() or not where.is_dir() else where


def the_box_of(chain: str) -> Path:
    """A sandboxed chain's one writable place (SAFE-1): the state home, the first run's id, `.box`."""
    return the_working_area() / (a_run_id(chain) + BOX)


def where_a_chains_copy_sits(chain: str) -> Path:
    """Where the private copy of the chain of that id is, or would be: derived, never recorded.

    `work/<id>` for a chain that began on an open project, `work/<id>.box/copy` for one that began
    on a sandboxed one. Which of the two is read off the working area itself: a chain has a box
    from before its copy exists until both are taken back together, and only Routemark can make
    something in the working area of a sandboxed project, because a sandboxed delegate can write
    inside its own box and nowhere else. A link standing where the box should be is not one.
    """
    box = the_box_of(chain)
    return box / COPY if box.is_dir() and not box.is_symlink() else the_working_area() / a_run_id(chain)


def checked_fenced(chosen: project.Project, run_id: str, account: dict) -> bool:
    """Whether a run's result is checked inside the sandbox (SAFE-1): the project says sandboxed now, or the
    run was launched fenced.

    A run launched fenced is judged fenced, whatever the project's own file says: a floor its organisation
    pinned raises an open project's run (TEAM-5), and the file then still says open. Whether it was is read
    off the working area as `where_a_chains_copy_sits` reads it, never off the record: the chain has a box.
    """
    if chosen.containment == "sandboxed":
        return True
    box = the_box_of(_the_chains_copy(run_id, account))
    return box.is_dir() and not box.is_symlink()


def not_a_link(where: Path) -> Path:
    """`where`, as long as it is Routemark's own and not a link left in its place.

    On an open project a delegate can reach the state home. Everything below
    this opens, reads, sizes and removes by path, so a link standing where
    `runs`, `work`, a run's own record or its `run.json` should be is never
    followed: it is said, and nothing happens. What a link points at is
    whatever its author chose -- a directory to delete, or a record holding
    whatever they wanted a reader to print back.
    """
    if where.is_symlink():
        raise Problem(
            f"{where} is a link, not something Routemark wrote in its own state home, so nothing "
            "was read or removed through it.",
            f"Look at what {where} points at and move it out of the way, then run the command again.",
        )
    return where


def where_a_run_is_kept(run_id: str) -> Path:
    """The record directory of a run that exists. The id is checked before any path is built.

    A record that is a LINK, or whose `run.json` is one, is not followed. On an
    open project a delegate can reach the state home, and a link named like a
    run id leads wherever its author chose: reading through one reads a file
    nobody put in the home, and everything downstream -- `progress`, `report`,
    the judge -- then prints whatever is in it. `not_a_link` already says this
    of `runs` itself; this is the same rule one level down, where every reader
    of a record goes through.
    """
    run_id = a_run_id(run_id)
    home = state.existing_home()
    where = (not_a_link(home / "runs") / run_id) if home else None
    if where is None or not (where / "run.json").is_file():
        raise Problem(
            f"Routemark has no run called {run_id!r}.",
            "Check the run id from when the task was delegated.",
        )
    not_a_link(where)  # the record's own directory
    not_a_link(where / "run.json")  # and the file inside it
    return where


def the_working_area() -> Path:
    """`<state home>/work`: the private copies, stores and exports. Derived, never recorded."""
    home = state.existing_home()
    if home is None:
        raise Problem("Routemark has kept nothing on this machine yet, so there is no work to look at.",
                      "Delegate a task first.")
    return not_a_link(home / delegate.WORK)


def _record_dir(run_id: str) -> Path:
    return where_a_run_is_kept(run_id)


def _read(run_id: str) -> tuple[Path, dict]:
    where = _record_dir(run_id)
    try:
        return where, json.loads((where / "run.json").read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise Problem(f"The record of run {run_id} could not be read: {error}.",
                      "Look at the file, or delegate the task again.") from None


def _write(where: Path, account: dict) -> None:
    """The run's record, replaced whole or not at all.

    Written beside itself and renamed: a write interrupted part way through
    would leave a record that parses as something that never happened, and
    every later command reads this file.
    """
    beside = where / "run.json.writing"
    with open(beside, "w") as handle:
        handle.write(json.dumps(account, indent=2) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(beside, where / "run.json")


@contextlib.contextmanager
def _locked(run_id: str, say, unwritable=None):
    """One command judges one run at a time. It waits; it is never refused.

    A run's object store, its export and its record are shared by everything
    that judges it. Two captures at once rebuild the export under each other's
    checks, and a capture and a verdict at once each write the whole record
    back, so the slower one puts its own stale copy of the run in place of what
    the other just recorded. Held for the whole of a capture and the whole of a
    verdict, and the record is read again inside it. It is a lock on one run,
    never on a project: attempts on one project run side by side (DELEG-3).

    The lock's file is the first thing these commands make in the home: `judge`,
    `verdict`, `merge`, `attribute`, `abandon`, `direct end`, `wait` and
    `clean-up` all come through here. So a home that cannot be written is said
    here, in the one place those words are (`state.a_first_write_in`; ROU-104),
    where it used to end in a Python error. Only the making of the lock is
    inside it: what a command does once it holds the lock is not the home
    refusing a first write. `unwritable` is `routemark stop`'s, which takes
    this lock after it has stopped a run and says its own sentence in that
    place (`a_first_write_in`'s `instead`).
    """
    _record_dir(run_id)  # a run nobody has heard of is loud before any lock file is made
    work = the_working_area()
    with state.a_first_write_in(work.parent, unwritable):  # `work` is the state home's own `work`
        work.mkdir(parents=True, exist_ok=True)
        lock = open(work / f"{run_id}.lock", "w")
    with lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            say(f"Something else is judging run {run_id}. Waiting for it to finish.")
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _text(path: bytes) -> str:
    return path.decode("utf-8", errors="replace")


# --- taking the result as one tree, and writing that tree back out -----------


def _write_export(store: Path, tree: str, destination: Path) -> None:
    """Write `tree` into `destination`, byte for byte, from the Controller's store.

    Our own writer rather than `git checkout-index` or `git archive`: both read
    the tree's own `.gitattributes`, which the delegate wrote. `export-ignore`
    would drop files from the export and an `eol` or `text` attribute would
    rewrite their bytes, either way making the directory the checks run on
    something other than the tree that was judged. `cat-file` applies nothing.
    """
    entries = copy.tree_entries(tree, cwd=store, GIT_DIR=str(store))
    bodies = copy.blobs([blob for _, blob in entries.values()], cwd=store, GIT_DIR=str(store))
    for relative, (mode, blob) in sorted(entries.items()):
        where = Path(os.fsdecode(os.fsencode(destination) + b"/" + relative))
        where.parent.mkdir(parents=True, exist_ok=True)
        if mode == b"120000":
            os.symlink(os.fsdecode(bodies[blob]), where)
        else:
            where.write_bytes(bodies[blob])
            where.chmod(0o755 if mode == b"100755" else 0o644)


def _export(store: Path, tree: str, destination: Path) -> None:
    """The export, proved to be the tree it claims to be before anything runs on it.

    Built beside where it is going and moved into place in one step. Clearing
    the old one first would mean that a capture which stops in the middle --
    refused, killed, out of disk -- leaves the last judgement and the verdict on
    it pointing at a directory that is neither tree. What is on disk after this
    is either the export that was there, whole, or this tree, whole.
    """
    building = destination.parent / (destination.name + BUILDING)
    replaced = destination.parent / (destination.name + REPLACED)
    _take_away(building)
    _take_away(replaced)
    building.mkdir(parents=True)
    try:
        _write_export(store, tree, building)
        again = copy.snapshot(building, store)
        if again != tree:
            raise Refusal(
                "JUDGE-1",
                f"the tree written out at {building} is {again}, not the tree {tree} that was "
                "captured, so a check or a reviewer would not be working on the result.",
                "This is a fault in Routemark. Report it, and judge the attempt again.",
            )
    except BaseException:
        _take_away(building)  # never leave half a result where a capture might find it
        raise
    if destination.is_symlink() or destination.exists():
        destination.rename(replaced)  # never write the tree out through somebody else's link
    building.rename(destination)
    _take_away(replaced)


def _take_away(path: Path) -> None:
    if path.is_symlink():
        path.unlink()
    shutil.rmtree(path, ignore_errors=True)


# --- what the Controller owns (DELEG-6) --------------------------------------


def _the_project_file(entries: dict) -> dict:
    """Every top-level entry that is the project file, as path -> (mode, blob).

    Ignoring case, because the file systems this runs on do. `Routemark.toml`
    merged onto macOS is read as `routemark.toml` and is then the project's
    policy and its acceptance, so it is the project file for this check.

    Unicode's case, not ASCII's: macOS folds `routemar<KELVIN SIGN>.toml` onto
    the same name too, and `casefold` is what knows that.
    """
    name = project.FILE.casefold()
    return {path: entry for path, entry in entries.items()
            if b"/" not in path and _text(path).casefold() == name}


def _check_the_project_file(where_it_started: dict, judged: dict, project_root: Path) -> None:
    """DELEG-6: acceptance and project policy are the Controller's, not the delegate's.

    The start commit's entry is what the result must hold, mode as well as
    bytes: a link whose target text hashes to the same blob, or a file that has
    become executable, is a different file and merges as one.

    When the start commit had no project file, the copy never had one either --
    it can live only in the user's working directory -- so the delegate was
    never given it. Anything in the result under that name is then the delegate
    writing the Controller's file, the same bytes included, and is refused.
    """
    started, now = _the_project_file(where_it_started), _the_project_file(judged)
    if now == started:
        return
    what = "wrote" if not started else ("removed" if not now else "changed")
    spelt = sorted(_text(path) for path in set(started) | set(now))
    as_well = f" (as {', '.join(spelt)})" if spelt != [project.FILE] else ""
    raise Refusal(
        "DELEG-6",
        f"the delegate {what} {project.FILE}{as_well} in {project_root}. A project's policy and its "
        "acceptance belong to the Controller, so this result is not judged.",
        f"Look at what the delegate did to {project.FILE}, and delegate the task again without it. "
        "Change the project's own file yourself if it needs changing.",
    )


# --- what changed, and what is outside the intended scope (DELEG-5) ----------


def _changed(before: dict, after: dict) -> list[str]:
    return sorted(_text(path) for path in set(before) | set(after) if before.get(path) != after.get(path))


def _outside(changed: list[str], scope: list[str]) -> list[str]:
    """An empty scope means the whole repository was the intended scope."""
    if not scope:
        return []
    return [path for path in changed if not any(_covers(pattern, path) for pattern in scope)]


def _covers(pattern: str, path: str) -> bool:
    pattern = pattern.strip().rstrip("/")
    return bool(pattern) and (fnmatchcase(path, pattern) or path.startswith(pattern + "/"))


def _links_out(judged: dict, store: Path) -> list[str]:
    """Links in the result that lead outside it. A finding, not a refusal.

    A link is part of the result and merges as one, so removing it would make
    the judged tree something other than what merges (MERGE-1). But a check
    that walks the tree would follow one out of the export -- into the copy the
    delegate is still writing, or anywhere else on the machine -- and then it
    is not working on the tree and nothing else. The reviewer is told.
    """
    links = {path: blob for path, (mode, blob) in judged.items() if mode == b"120000"}
    if not links:
        return []
    targets = copy.blobs(list(links.values()), cwd=store, GIT_DIR=str(store))
    out = []
    for path, blob in links.items():
        target = targets[blob]
        if target.startswith(b"/"):
            out.append(_text(path))
            continue
        depth = path.count(b"/")  # the link sits this far down inside the result
        for step in target.split(b"/"):
            depth += -1 if step == b".." else (0 if step in (b".", b"") else 1)
            if depth < 0:
                out.append(_text(path))
                break
    return sorted(out)


# --- what a result not brought up to date takes back (DELEG-8, round 2 review R2-2) ----

# How many of the paths are named when they are said. The record keeps them all.
TAKEN_BACK_SAID = 20
# A commit id as Routemark's own git writes one: nothing else is handed to git as a revision.
_A_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def taken_back(at_start: dict, moved_to: dict, judged: dict) -> list[str]:
    """Every path where what landed between two commits is TAKEN BACK by the judged tree.

    Three trees, as `copy.tree_entries` reads them: where the attempt first
    started, where the branch moved to, and what was judged. A path is taken
    back when it differs between the first two -- something landed there --
    and the judged tree holds exactly what the first had: the same mode and
    blob, or nothing when the start had nothing. Exact, and nothing guessed: a
    path the delegate changed again on top of what landed is its own change,
    and is not in the list.
    """
    return sorted(_text(path) for path in set(at_start) | set(moved_to)
                  if at_start.get(path) != moved_to.get(path) and judged.get(path) == at_start.get(path))


def _where_the_branch_moved_from(run_id: str, account: dict) -> str | None:
    """The commit a chain first started from, when the branch moved under it since, or None.

    A "branch moved" continuation starts at the tip the branch moved to, and
    records where from (`continued_because.branch_moved`). A later attempt of
    the same chain -- a findings continuation of that one -- keeps the same
    start commit and records no move of its own, so the `after` links are
    followed back while the start commit is the same, until the attempt that
    moved to it. Bounded by the ids already seen; a record that cannot be read,
    or an id that is not a commit, ends the walk with None: nothing is guessed.
    """
    start = account.get("start_commit")
    current, seen = account, {run_id}
    while isinstance(current, dict) and current.get("start_commit") == start:
        because = current.get("continued_because")
        moved = because.get("branch_moved") if isinstance(because, dict) else None
        if isinstance(moved, dict) and moved.get("to") == start:
            where_from = moved.get("from")
            return where_from if isinstance(where_from, str) and _A_COMMIT.fullmatch(where_from) else None
        after = current.get("after")
        if not isinstance(after, str) or not RUN_ID.fullmatch(after) or after in seen:
            return None
        seen.add(after)
        try:
            _, current = _read(after)
        except Problem:
            return None
    return None


def takes_back_in_words(paths: list[str], where_from: str | None = None) -> str:
    """The sentence naming what a result takes back, capped. Every path is redacted as it is said."""
    named = [credentials.redact(str(path)) for path in paths[:TAKEN_BACK_SAID]]
    listed = ", ".join(named) + (f" and {len(paths) - len(named)} more" if len(paths) > len(named) else "")
    back_to = f": back to how it was at {where_from[:7]}" if where_from else ""
    return (f"This result takes back {len(paths)} path{'' if len(paths) == 1 else 's'} that landed on the "
            f"branch since this attempt first started ({listed}{back_to}).")


# --- running a check on the export (JUDGE-7) ---------------------------------


def _environment() -> dict[str, str]:
    """The user's environment, without the git variables that would redirect a check."""
    return {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}


def _the_checks_sandbox(held: Path, record_dir: Path, readable: list[str]):
    """The sandbox a sandboxed project's checks run in, CHECKED before any of them starts (SAFE-1, SAFE-2).

    Its one writable place is `held`, which holds the export and the private home and temporary
    directory the sandbox module makes beside it. Its profile is kept in `record_dir`, outside
    anything a check can write: with the run's record, or, for `routemark checks`, which has no
    run, in that command's own directory. No harness and nothing a harness must reach: a check is
    not a harness, and gets none of its logins. What it may read beyond the system's own roots
    is `readable`, the project's own list (`project.agreed_reads`): the same answer, from the
    same function, that a delegate's launch is given.
    """
    outside = record_dir / CHECKS_PROFILE
    try:
        outside.mkdir(exist_ok=True)
        return sandbox.prepare(held, outside, reads=readable)
    except OSError as error:
        # `judge`, a merge catching up and `checks` all come here, so the words name none of them.
        raise Problem(
            f"The sandbox for these checks could not be set up: {credentials.redact(str(error))}. "
            "No check was started.",
            "Fix what that names (it is usually a full disk, or permissions on Routemark's state home) "
            f"and run {the_same_command()}.",
        ) from None


# --- the checks of an IMAGE project: each in a fresh container of the run's image ----------------
#
# The founder's 6 A of 2026-10-30: "`judge` on an image project runs each check in a fresh container of
# the same image, on the judged export; a check that fails inside is said with today's failed-check words
# and carried by the merge as today." So the checks run where the delegate ran, and the machine needs none
# of the project's tools. Each check, the project's own and the hidden ones alike, gets a container of its
# own: the export mounted read-write at `/work`, the project's `readable` folders read-only at their own
# paths, and nothing else of the machine. Its home is the container's own, fresh with it and gone with it
# (`--rm`): nothing of it is on the machine, so there is nothing to make empty, check or take away.

CHECK_CONTAINER = "routemark-check-"  # + 16 hex: the name a check's container is started under
_AN_IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")


class InAContainer(NamedTuple):
    """Where an image project's checks run: `runtime` (the command that answers `docker`), `image` (the id
    of the image a check's container is started from), `readable` (`project.agreed_reads`, the same answer
    the delegate's launch is given), and `not_startable`: why no container can be started, or None. `laid_over` is
    where the run's own fence mounted a mask or a copy (`_what_the_run_laid_over`), empty with no run."""
    runtime: str | None
    image: str | None
    readable: list[str]
    not_startable: str | None
    laid_over: tuple[str, ...] = ()


def _the_runtime() -> str | None:
    """The command that answers `docker` on this machine's PATH, as `image.runtime` finds it NOW, or None.

    Asked at judge time, never read from a record: Routemark acts on no path read from a record, so the
    runtime a run recorded is not the one started here."""
    found = image.runtime()
    return found["command"] if found is not None else None


def _the_image_of(chosen: project.Project, account: dict | None, runtime: str | None = None) -> str | None:
    """The image an image project's checks run in, by its id, or None where nothing names one.

    With a run, the id its record holds (`image.id`): the image the delegate ran in. With none (`routemark
    checks`), the image the project's `[image]` table names now (`image.the_image_named`), found by its id on
    `runtime` (`image.present`; the one `_the_runtime` finds, when none is given); a table that names one wrongly
    is that function's loud, retryable Problem."""
    if account is not None:
        recorded = account.get("image")
        found = recorded.get("id") if isinstance(recorded, dict) else None
        return found if isinstance(found, str) else None
    named = image.the_image_named(chosen)
    runtime = runtime if runtime is not None else _the_runtime() if named is not None else None
    if named is None or runtime is None:
        return None
    return image.present(runtime, named["reference"])


def checked_in_an_image(chosen: project.Project, account: dict) -> bool:
    """Whether a run's result is checked in containers of its image: the project says image now, or the
    run was launched in one (its record's `containment`, after a floor's raise: TEAM-5)."""
    return chosen.containment == "image" or account.get("containment") == "image"


def _the_checks_container(chosen: project.Project, account: dict | None, readable: list[str]) -> InAContainer:
    """Where an image project's checks run, asked of the runtime once, before any of them starts.

    The runtime is found on the PATH now, and the image is the run's; the runtime is asked whether it has
    that image (`image inspect`). When it cannot say yes, no container is started, and every check is one
    that could not run (JUDGE-7), with the reason: that is not the delegate's failure. The exit code is the
    fact said; what the runtime printed is not read. With no run, an image the project names that the runtime has
    not got is said by the name the file gives it, as data (the setup round's T1)."""
    from . import progress

    runtime = _the_runtime()
    found = _the_image_of(chosen, account, runtime)
    named = image.the_image_named(chosen) if account is None and runtime is not None and found is None else None
    if runtime is None:
        why = "no container runtime answers `docker` on this machine's PATH"
    elif named is not None:
        how = "prints the command that builds it" if "recipe" in named else "says how to get it"
        why = (f"the image {progress._as_data(named['reference'], None)} is not on this machine's runtime, and no "
               f"container was started; the first delegation {how}")
    elif found is None or not _AN_IMAGE_ID.fullmatch(found):
        why = "no image is named for these checks to run in"
    else:
        try:
            asked = subprocess.run([runtime, "image", "inspect", "--format", "{{.Id}}", found],
                                   stdin=subprocess.DEVNULL, capture_output=True, env=_environment(), timeout=120)
            why = None if asked.returncode == 0 else (
                f"`docker image inspect {found}` exited {asked.returncode}, and no container was started")
        except subprocess.TimeoutExpired:
            why = f"`docker image inspect {found}` had not answered after 120 seconds"
        except OSError as error:
            why = f"the container runtime could not be started ({credentials.redact(str(error))})"
    return InAContainer(runtime=runtime, image=found, readable=list(readable), not_startable=why,
                        laid_over=_what_the_run_laid_over(account) if account is not None else ())


def _what_the_run_laid_over(account: dict) -> tuple[str, ...]:
    """Every place the run's own container had masked or covered with a copy, read back from the fence `lay_out` wrote
    beside its record (`image.kept`, as the launcher's child reads it): a check's container reads each as empty where
    a `readable` path carries it (the founder's "A: same masks" of 2026-11-15). The record folder and the box derive
    from the state home and a checked run id. Where the fence cannot be read back, nothing: the container is as it
    was before (a known limit, told to him)."""
    try:
        run_id = a_run_id(account.get("run"))
        where = where_a_run_is_kept(run_id)
        box = the_box_of(_the_chains_copy(run_id, account))
    except (Problem, TypeError, ValueError):
        return ()
    fence = image.kept(run_id, where, box.resolve()) if box.is_dir() and not box.is_symlink() else None
    return fence.places_laid_over() if fence is not None else ()


def _stop_the_container(runtime: str, name: str) -> int | None:
    """A check's container that may still be running, stopped; `--rm` then takes it away. Quiet when it is gone.

    `docker kill NAME`'s exit code, read as the number it is (0: it was stopped), or None when the runtime did not
    answer (it could not be started, or had not answered after 60 seconds)."""
    try:
        return subprocess.run([runtime, "kill", name], stdin=subprocess.DEVNULL, capture_output=True,
                              env=_environment(), timeout=60).returncode
    except (OSError, subprocess.TimeoutExpired):
        return None


def check_head(command: str, limit: int = 80) -> str:
    """A check's command, cut to its first line and to `limit` characters, as data (F22).

    Printing a check's FULL command -- one that could be a 160-line inline
    program, and could be one of the HIDDEN ones -- feeds it back into
    whatever reads what Routemark prints, a premium Controller's own context
    among them. The head is enough to tell a reader which check it was; a
    command that is already one short line prints unchanged. The record and
    `--json` still carry the command whole: this is only what is PRINTED.
    """
    from . import progress
    first = command.splitlines()[0] if command else ""
    return progress._as_data(first, limit)


def check_said(output: str | None, limit: int = 20) -> list[str]:
    """The last `limit` lines of what a FAILED check said, each cut to size as data (F22).

    What it said, never its source (JUDGE-7's sibling rule for a failure): the
    command is printed once, as its head; this is what the check itself wrote
    to its stdout or stderr while it ran, off the record `_run_check` kept.
    """
    from . import progress
    lines = (output or "").splitlines()
    return [progress._as_data(line) for line in lines[-limit:]]


def _run_check(command, export: Path, say, fence=None, own_home_in: Path | None = None) -> dict:
    """One check (a command, or a `HiddenScript`). Facts only: what it was, what it exited with, how long, what it said.

    There is no field here that says "passed" or "failed". A run has three
    status fields and they are the founder's; an exit code is the fact, and the
    reviewer reads it.

    `fence` is the checked sandbox of a sandboxed project's checks, and None on an open one.
    With it the same shell, given the same command, is started INSIDE (SAFE-1): a check runs code
    the delegate wrote. Its environment is still `_environment()`, with the sandbox's private
    HOME and TMPDIR laid over it, and `PWD` naming the export: the caller's own directory, under the
    home, is refused to a shell that looks it up, and that refusal had nothing to do with the check.
    A check the sandbox denies something fails the way it fails: its exit code and the operating
    system's own words are the facts, and the reviewer reads them. What macOS recorded the sandbox
    refusing while it ran is one more, for every sandboxed check that started, and for one that
    failed its PATH entries under the home are another (`_what_the_sandbox_said`); the record is
    watched while the check runs, because macOS keeps none of it for later.

    On an IMAGE project `fence` is an `InAContainer`, and the same shell, given the same command, is
    started in a fresh container of the run's image (`docker run -i --rm --name routemark-check-...`):
    the export at `/work`, the `readable` folders read-only, nothing else of the machine, none of the
    environment. The facts are the same four. A container that may still be running when this ends
    however it ends (a check that outlasted its time) is stopped by its name. When no container can be
    started at all (`not_startable`), the check could not run, and that reason is the one said.

    A hidden script is started the same way, fence and environment and working directory, and
    is handed its bytes on standard input by `subprocess`'s own `input`, which writes them while
    it drains the output, so a script larger than a pipe holds cannot deadlock.

    `own_home_in` is `run_hidden_checks`'s, and nobody else's: the checks' write root, where this
    check's own directory is made. The write root is opened ONCE, confirmed to be the one Routemark
    keeps (`_the_write_root_itself`), and that one descriptor is the anchor for everything after:
    the directory is made, checked and taken away relative to it, never by a path resolved again.
    The home's variables (`sandbox.a_home_at`) are laid over the environment above, built from the
    write root's confirmed real path; the directory is checked to be a real, empty one immediately
    before the check starts, and taken away when the check ends, however it ends -- but only when
    this call made it. Anything in the way is a check that could not be started, said the way every
    other one is.
    """
    began = time.monotonic()
    fed = command if isinstance(command, HiddenScript) else None
    # The command runs as written and is recorded redacted: a check line that
    # carries a credential is still a credential in the record, and this record
    # is read, printed and shown.
    named = credentials.redact(fed.named if fed else command)
    # What `shell=True` starts, spelt out so that it can be started inside.
    argv = fed.argv if fed else ["/bin/sh", "-c", command]
    contained = fence if isinstance(fence, InAContainer) else None
    container = None if contained is None else CHECK_CONTAINER + secrets.token_hex(8)
    if contained is not None:
        # A fresh container of the image, named, gone when it ends. The runtime's own client is started with
        # the user's environment less `GIT_*`; the container is given none of it (`-e` names all it has).
        started, environment = ([contained.runtime or "docker", "run", "-i", "--rm", "--name", container,
                                 *image.check_arguments(export, contained.readable, contained.laid_over),
                                 contained.image or "", *argv], _environment())
    else:
        started, environment = (fed.argv if fed else command, _environment()) if fence is None else (
            fence.argv(argv), {**fence.environment(_environment()), "PWD": str(export)})
    how = {"input": fed.script} if fed else {"stdin": subprocess.DEVNULL, "text": True}
    own = None if own_home_in is None or contained is not None else HIDDEN_HOME + secrets.token_hex(8)
    anchor, made, watch, facts, done, stopped_here = None, False, None, {}, None, False
    try:
        if contained is not None and contained.not_startable is not None:
            raise OSError(contained.not_startable)
        if own is not None:
            anchor, real = _the_write_root_itself(own_home_in)
            os.mkdir(own, 0o700, dir_fd=anchor)
            made = True  # from here on it is this call's to take away, and nothing before it is
            _make_a_home(anchor, own)
            environment = {**environment, **sandbox.a_home_at(real / own / sandbox.HOME, real / own / sandbox.TMP)}
            _still_empty(anchor, own)
        watch = None if fence is None or contained is not None else sandbox.watching(fence)
        done = subprocess.run(started, shell=fence is None and fed is None, cwd=export, env=environment,
                              capture_output=True, timeout=CHECK_TIMEOUT_SECONDS, **how)
    except subprocess.TimeoutExpired:
        reason = f"it had not finished after {CHECK_TIMEOUT_SECONDS} seconds and was stopped"
        if container is not None:
            # Codex J, finding 1: "was stopped" only when the runtime's kill said so.
            killed, stopped_here = _stop_the_container(contained.runtime or "docker", container), True
            if killed != 0:
                reason = (f"it had not finished after {CHECK_TIMEOUT_SECONDS} seconds and could not be stopped "
                          + (f"(`docker kill {container}` exited {killed})" if isinstance(killed, int)
                             else f"(`docker kill {container}` did not answer)"))
        facts = _what_the_sandbox_said(watch, failed=True, environment=environment)
    except OSError as error:
        reason = (contained.not_startable if contained is not None and contained.not_startable is not None
                  else f"it could not be started ({credentials.redact(str(error))})")
    else:
        said = (done.stdout + done.stderr)
        said = (said.decode("utf-8", errors="replace") if fed else said).strip()
        return {"command": named, "exit_code": done.returncode,
                "seconds": round(time.monotonic() - began, 1),
                "output": credentials.redact(said),
                **_what_the_sandbox_said(watch, failed=done.returncode != 0, environment=environment)}
    finally:
        if container is not None and done is None and contained.not_startable is None and not stopped_here:
            _stop_the_container(contained.runtime or "docker", container)  # however this ended: none left running
        try:
            if made:
                _take_away_a_home(anchor, own)
        finally:
            if anchor is not None:
                os.close(anchor)
            if watch is not None:
                watch.ended(read=False)  # its reader stopped, however this ended; after a read, nothing more
    said = sandbox_said(facts)
    say(f"The check `{check_head(named)}` could not run: {reason}. That is not the delegate's failure; "
        "judge the attempt again once it can." + "".join(f"\n  {line}" for line in said))
    return {"command": named, "exit_code": None,
            "seconds": round(time.monotonic() - began, 1), "could_not_run": reason, **facts}


def _what_the_sandbox_said(watch, *, failed: bool, environment: dict) -> dict:
    """On a sandboxed project, the sandbox's facts beside a check's exit code (root cause 4).

    For EVERY check that ran (the founder's 2 A, 2026-10-08): what macOS recorded the sandbox
    refusing while it ran, as macOS wrote it (`sandbox.Watch`). For one that FAILED, also which
    entries of the check's PATH are under the user's real home, where the sandbox reads only what
    the project lists as `readable`. Routemark names no cause. An open project, which has no
    watch, is given neither.
    """
    if watch is None:
        return {}
    facts = {"refused_by_the_sandbox": watch.ended(read=True)}
    if failed:
        facts["path_under_your_home"] = sandbox.under_the_home(environment.get("PATH"))
    return facts


def sandbox_said(check: dict, run_id: str | None = None) -> list[str]:
    """What `_what_the_sandbox_said` put on a check, as it is printed under the check.

    One that did not exit 0, or could not run: a line for each refusal kept, and its PATH entries
    under the home. One that exited 0: one line, the count by kind, ending on the command that
    shows the kept ones when there is a `run_id` (a judged run's, where `routemark progress` shows
    them; `routemark checks` has no run). `sandbox.refusals_said` and `refusals_in_one_line` hold
    the words.
    """
    said = []
    if isinstance(check.get("refused_by_the_sandbox"), dict):
        said += (sandbox.refusals_in_one_line(check["refused_by_the_sandbox"], run_id) if check.get("exit_code") == 0
                 else sandbox.refusals_said(check["refused_by_the_sandbox"]))
    if check.get("path_under_your_home"):
        from . import progress
        said.append("Entries of this check's PATH under your home, which the sandbox reads only where the "
                    "project lists them as readable: "
                    + ", ".join(progress._as_data(str(entry)) for entry in check["path_under_your_home"]) + ".")
    return said


def run_hidden_checks(hidden: list, export: Path, say, fence) -> list[dict]:
    """Every hidden check; on a sandboxed project each in a fresh, EMPTY home of its own (JUDGE-2).

    The one place hidden checks are run: `judge` and merge's catch-up both call it. On a SANDBOXED
    project the project's own checks run first, share one private home between them and keep it
    between judgements, and they run code the delegate wrote, which could leave there what a hidden
    check's own `git` or `python3` reads first. So each hidden check -- a command or a script alike
    -- gets a directory of its own inside the sandbox's write root, named at random, holding its
    home and its temporary directory, and every variable a home is made of points into it. Nothing
    else of its environment changes, and the sandbox's profile is the same one: the directory is
    inside what it already lets a check write. One per hidden check, never one per judgement: a
    shared one would not be empty for the second. The cost is the founder's to take, and he took
    it (2026-09-27): a hidden check sees no cache a check filled.

    On an OPEN project (no fence) the checks never had a private home: they run in the user's own,
    and a hidden check runs exactly as it did before, with the environment an ordinary check has.
    An empty home there would take the user's own away -- modules installed with `pip install
    --user`, the git identity, uv's cache and Pythons -- and that cost was not the one accepted.

    On an IMAGE project (an `InAContainer` fence) every check, hidden or not, runs in a fresh container
    of its own (the founder's 6 A of 2026-10-30), whose home is the container's and goes with it: there
    is no directory on the machine to make for it, and none is.
    """
    root = None if fence is None or isinstance(fence, InAContainer) else fence.write_root
    return [_run_check(command, export, say, fence, own_home_in=root) for command in hidden]


# --- a check that rewrote what it was checking (JUDGE-1; the founder's 2 B and 7 A of 2026-12-02) ----------------

REWRITTEN_SAID = 5  # paths named in one line; the rest are counted


def rewritten_in_words(paths: list[str]) -> str:
    """`a, b and c`, or five of them and how many more. Each path as data (`progress._as_data`): redacted, escaped."""
    from . import progress

    named = [progress._as_data(str(path)) for path in paths[:REWRITTEN_SAID]]
    if len(paths) > len(named):
        return ", ".join(named) + f" and {len(paths) - len(named)} more"
    return named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]


def _a_directory_in(opened: dict, parent: bytes):
    """The descriptor of `parent` (a path inside the folder), opened one name at a time from the folder's own
    descriptor and never through a link; None when any part of it is not a real directory now."""
    if parent not in opened:
        above, _, name = parent.rpartition(b"/")
        holder = _a_directory_in(opened, above)
        try:
            opened[parent] = (None if holder is None
                              else os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=holder))
        except OSError:
            opened[parent] = None
    return opened[parent]


def _one_as_found(holder: int, name: bytes, id_length: int) -> tuple | None:
    """What one tracked path is now, in the terms the tree records it: a link and where it points, or a file,
    its blob id and whether it is executable. Nothing is followed, and a file is read only once it is opened
    without following a link and confirmed to be the regular file just looked at. None: it is gone."""
    try:
        seen = os.stat(name, dir_fd=holder, follow_symlinks=False)
    except OSError:
        return None
    if stat.S_ISLNK(seen.st_mode):
        try:
            return ("link", os.readlink(name, dir_fd=holder))
        except OSError:
            return ("unreadable",)
    if not stat.S_ISREG(seen.st_mode):
        return ("not a file",)
    try:
        held = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=holder)
    except OSError:
        return ("unreadable",)
    try:
        opened = os.fstat(held)
        if not stat.S_ISREG(opened.st_mode) or (opened.st_dev, opened.st_ino) != (seen.st_dev, seen.st_ino):
            return ("not a file",)
        digest = hashlib.sha1() if id_length == 40 else hashlib.sha256()
        digest.update(b"blob %d\0" % opened.st_size)
        while chunk := os.read(held, 1 << 20):
            digest.update(chunk)
        return ("file", digest.hexdigest(), bool(opened.st_mode & stat.S_IXUSR))
    except OSError:
        return ("unreadable",)
    finally:
        os.close(held)


def _as_found(folder: Path, entries: dict) -> dict:
    """Every path of `entries` as it is in `folder` now (`_one_as_found`), and nothing else of the folder.

    The folder is opened once without following a link, and every read is made relative to that one
    descriptor: a path a check made can lead no read outside it. A folder that is no longer a real
    directory has every path gone.
    """
    try:
        root = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return dict.fromkeys(entries)
    opened = {b"": root}
    try:
        found = {}
        for path, (_mode, blob) in entries.items():
            parent, _, name = path.rpartition(b"/")
            holder = _a_directory_in(opened, parent)
            found[path] = None if holder is None else _one_as_found(holder, name, len(blob))
        return found
    finally:
        for descriptor in opened.values():
            if descriptor is not None:
                os.close(descriptor)


class Watched:
    """The folder the checks run in, looked at after each check against the tree written out into it.

    `each` hands the checks on one at a time and, after each, compares the folder's files that the tree
    holds with what they were before that check: bytes, kind (a file, a link, gone) and the executable bit.
    A file the tree does not hold (a build's output) is never looked at. A check that changed something is
    said at once, by its number, numbered across the project's checks and then the hidden ones as `judge`
    numbers them; a hidden check's command is never said. `put_back` writes the folder out again from the
    tree, once, after every check, only when one of them changed something, and hands back the paths: the
    one fact kept (`rewritten_by_checks`). No check's own record changes and nothing is stopped.
    """

    def __init__(self, store: Path, tree: str, folder: Path, say, checks: int, what_merges: str = "the judged tree",
                 so: str = ", so a review reads what merges."):
        self.store, self.tree, self.folder, self.say, self.so = store, tree, folder, say, so
        self.checks, self.what_merges, self.number, self.changed = checks, what_merges, 0, set()
        self.entries = copy.tree_entries(tree, cwd=store, GIT_DIR=str(store))
        links = copy.blobs([blob for mode, blob in self.entries.values() if mode == b"120000"],
                           cwd=store, GIT_DIR=str(store))
        self.last = {path: ("link", links[blob]) if mode == b"120000" else ("file", blob, mode == b"100755")
                     for path, (mode, blob) in self.entries.items()}

    def each(self, commands):
        for command in commands:
            yield command
            self.number += 1
            now = _as_found(self.folder, self.entries)
            changed = sorted(_text(path) for path in now if now[path] != self.last.get(path))
            self.last = now
            if changed:
                self.changed.update(changed)
                later = ("; a check after this one ran with the change in place" if self.number < self.checks else "")
                self.say(f"Check {self.number} changed {rewritten_in_words(changed)} in the folder the checks "
                         f"ran in. What merges is {self.what_merges}, not that change{later}.")

    def put_back(self) -> list[str]:
        rewritten = sorted(self.changed)
        if rewritten:
            _export(self.store, self.tree, self.folder)
            self.say(f"That folder has been written out again from {self.what_merges}{self.so}")
        return rewritten


# The name the checks' write root has: `<run id>.checks`, the run id's own shape and nothing else.
_A_CHECKS_ROOT = re.compile(RUN_ID.pattern + re.escape(CHECKS))


def _the_write_root_itself(root: Path) -> tuple[int, Path]:
    """The checks' write root, open as the directory itself, and its real path; or an `OSError`.

    The one anchor for a hidden check's own directory. A write root is somewhere a check that already
    ran could write, and a path is walked again each time it is used: `O_NOFOLLOW` refuses a link only
    as the LAST step, so a directory above the write root turned into a link would lead the next use
    somewhere else. So the root is opened once, without following a link, and confirmed to be the
    directory Routemark means: its real path must be `<the state home's real path>/work/<its name>`,
    derived from the state home and a name of a run id's shape, never taken from anywhere else, and
    the open directory must be the one found there. A link anywhere on its way makes them differ.
    The caller closes the descriptor.
    """
    name = Path(root).name
    if not _A_CHECKS_ROOT.fullmatch(name):
        raise OSError(errno.EINVAL, "the checks' write root is not named the way Routemark names it")
    meant = Path(os.path.realpath(state.home())) / delegate.WORK / name
    anchor = os.open(root, sandbox._A_DIRECTORY_ITSELF)
    try:
        real = Path(os.path.realpath(root))
        if real != meant or not os.path.samestat(os.fstat(anchor), os.stat(meant, follow_symlinks=False)):
            raise OSError(errno.ELOOP, "the checks' write root is not the directory Routemark keeps for "
                                       "them: a link stands somewhere on its way")
    except BaseException:
        os.close(anchor)
        raise
    return anchor, real


def _make_a_home(anchor: int, own: str) -> None:
    """`home` and `t` made 0700 in `own`, the hidden check's directory in the write root open as `anchor`.

    `own` is opened relative to the write root's descriptor, never following a link, and each is made
    relative to that. A link in the way, or a name already taken, is an `OSError`: the check is then
    one that could not be started.
    """
    mine = os.open(own, sandbox._A_DIRECTORY_ITSELF, dir_fd=anchor)
    try:
        for part in (sandbox.HOME, sandbox.TMP):
            os.mkdir(part, 0o700, dir_fd=mine)
    finally:
        os.close(mine)


def _take_away_a_home(anchor: int, own: str) -> None:
    """A hidden check's own directory and everything in it, a tree the check left read-only included.

    Walked by descriptor from `anchor`, the write root as it was opened and confirmed, never by a path
    resolved again: each directory is opened relative to the one above it without following a link,
    and each entry is removed relative to the directory it is in, so a link anywhere is removed as a
    link and never followed. Go's module cache is stored read-only, and a directory a check left
    without write or search permission cannot be emptied, so a DIRECTORY inside `own` (`own` itself
    included), and only a directory, is made the owner's to read, write and enter first. A file's mode
    is never touched: a hard link's other name, outside, shares it, and unlinking an entry needs only
    its directory writable. The write root itself is never changed. What still cannot be removed
    stays, as before: judging does not stop for it.
    """
    with contextlib.suppress(RecursionError):  # a tree deeper than Python's stack is left, not a crash
        _take_away_in(anchor, own)


def _take_away_in(parent: int, name: str) -> None:
    """`name` in the directory open as `parent`, removed; a directory emptied first. Quiet on failure."""
    with contextlib.suppress(OSError):
        if not stat.S_ISDIR(os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode):
            os.unlink(name, dir_fd=parent)  # a file, a link, anything that is not a directory: the name
            return
        inside = _a_directory_to_empty(parent, name)
        try:
            for entry in os.listdir(inside):
                _take_away_in(inside, entry)
        finally:
            os.close(inside)
        os.rmdir(name, dir_fd=parent)


def _a_directory_to_empty(parent: int, name: str) -> int:
    """`name` in `parent`, a real directory, opened and made the owner's to read, write and enter.

    Changed by its own descriptor once it is open. One the owner may not even read cannot be opened,
    so that one is changed by name in `parent` first, only when it is still a directory there and
    never through a link.
    """
    try:
        inside = os.open(name, sandbox._A_DIRECTORY_ITSELF, dir_fd=parent)
    except PermissionError:
        mode = os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode
        if not stat.S_ISDIR(mode):
            raise
        try:
            os.chmod(name, stat.S_IMODE(mode) | stat.S_IRWXU, dir_fd=parent, follow_symlinks=False)
        except NotImplementedError:  # no way to refuse a link here: left as it is
            raise OSError(errno.ENOTSUP, "a directory's mode cannot be changed without following a link") from None
        inside = os.open(name, sandbox._A_DIRECTORY_ITSELF, dir_fd=parent)
    try:
        mode = stat.S_IMODE(os.fstat(inside).st_mode)
        if mode & stat.S_IRWXU != stat.S_IRWXU:
            os.fchmod(inside, mode | stat.S_IRWXU)
    except BaseException:
        os.close(inside)
        raise
    return inside


def _still_empty(anchor: int, own: str) -> None:
    """`own` is a real directory holding its empty `home` and `t` and nothing else, or an `OSError`.

    Asked immediately before the hidden check starts, of the directories themselves, opened
    relative to the write root's descriptor without following a link.
    """
    mine = os.open(own, sandbox._A_DIRECTORY_ITSELF, dir_fd=anchor)
    try:
        empty = sorted(os.listdir(mine)) == sorted((sandbox.HOME, sandbox.TMP))
        for part in (sandbox.HOME, sandbox.TMP) if empty else ():
            inside = os.open(part, sandbox._A_DIRECTORY_ITSELF, dir_fd=mine)
            try:
                empty = empty and not os.listdir(inside)
            finally:
                os.close(inside)
    finally:
        os.close(mine)
    if not empty:
        raise OSError(errno.ENOTEMPTY, "the hidden check's own home was not empty when it was to start")


# --- SAFE-4: the scan's findings, numbered in one stable list ----------------


def _a_hit(one) -> bool:
    """The shape `credentials.scan` writes a hit in, and no other.

    A kind that says nothing, a line that is not a line, a path that is not
    text: none of them is a finding a person could be shown and asked about,
    so the scan holding one is not a scan anybody can act on.
    """
    return (isinstance(one, dict)
            and isinstance(one.get("kind"), str) and one["kind"].strip() != ""
            and isinstance(one.get("path"), str)
            and isinstance(one.get("line"), int) and not isinstance(one.get("line"), bool)
            and one["line"] >= 0)


def _something_unscanned(one) -> bool:
    return (isinstance(one, dict)
            and isinstance(one.get("path"), str) and one["path"].strip() != ""
            and isinstance(one.get("reason"), str) and one["reason"].strip() != "")


def the_findings_of(scan) -> list[dict] | None:
    """A credential scan's findings, numbered from 1: every hit, then everything unscanned.

    One list in one order, so a number means the same thing where it is printed
    and where it is typed back. SAFE-4 lets the user clear a finding in person,
    one at a time, by number, and this is the numbering.

    `hits` is what blocks: on a scan compared with the start commit it holds
    only what the attempt brought in, and what was already there is in a list
    beside it that this never reads. Nothing in that list can take a hit out of
    this one, so however it is written it cannot turn a finding into a fact.

    `None` when the record is not a scan Routemark's own scanner wrote: a wrong
    type, a missing key, or a `complete` that disagrees with what was left
    unscanned. Such a record says nothing about the result, so it holds no
    findings to print and none anybody can clear. It fails closed.
    """
    if not isinstance(scan, dict):
        return None
    hits, unscanned = scan.get("hits"), scan.get("unscanned")
    if not isinstance(hits, list) or not isinstance(unscanned, list):
        return None
    if scan.get("complete") is not (not unscanned):
        return None
    numbered: list[dict] = []
    for one in hits:
        if not _a_hit(one):
            return None
        numbered.append({"number": len(numbered) + 1, "kind": one["kind"],
                         "path": one["path"], "line": one["line"]})
    for one in unscanned:
        if not _something_unscanned(one):
            return None
        numbered.append({"number": len(numbered) + 1, "reason-unscanned": one["reason"],
                         "path": one["path"]})
    return numbered


def how_a_finding_reads(finding: dict) -> str:
    """One numbered line for a person: its number, what it is and where. Never the value.

    Every part of it that came out of the scan record goes through the remover
    here, at the point of printing. The scanner never puts a value in a hit and
    the whole judgement is redacted before it is kept, so this is the last
    guard rather than the first -- but printing is what puts a credential in a
    terminal, a log and a scrollback, and it is the one place all three callers
    (`judge`'s list, the SAFE-4 refusal, the lines saying what was cleared) go
    through.
    """
    if "reason-unscanned" in finding:
        return (f"{finding['number']}. {credentials.redact(str(finding['path']))} could not be "
                f"scanned ({credentials.redact(str(finding['reason-unscanned']))})")
    return (f"{finding['number']}. {credentials.redact(str(finding['kind']))} at "
            f"{credentials.redact(str(finding['path']))} line {finding['line']}")


class HiddenScript(NamedTuple):
    """A hidden script as a check (JUDGE-2): what is recorded of it, what is started, and what it is fed."""
    named: str
    argv: list[str]
    script: bytes


def _hidden_commands(record_dir: Path) -> list:
    """The hidden half of acceptance (JUDGE-2), read from the run, never from the copy.

    Its commands, then each hidden script, read whole NOW, before any check runs, and later fed
    to its interpreter on standard input (`delegate.how_a_script_is_fed`). It is never written
    anywhere a check can reach: a check runs code the delegate wrote, and the checks' one writable
    place is the delegate's to plant a link in or to rewrite.
    """
    commands, scripts = delegate.read_kept_hidden(record_dir)
    return commands + [_fed(name, script) for name, script in scripts]


def _fed(name: str, script: bytes) -> HiddenScript:
    said, argv = delegate.how_a_script_is_fed(name, script)
    return HiddenScript(f"the hidden script {name}, fed to {said} on standard input", argv, script)


# --- capture -----------------------------------------------------------------


def capture(run_id: str, say=print) -> dict:
    """Take the result as one exact tree and put every check on it. Decides nothing."""
    with _locked(run_id, say):
        return _capture(run_id, say)


def _capture(run_id: str, say) -> dict:
    record_dir, account = _read(run_id)  # inside the lock: nothing read here is already stale
    measure.not_a_delegation(run_id, account, "judge")
    # A run that merged or was abandoned had its working area taken back then, and is said to be
    # over as `stop` says it, from the record (`stop.over_already`, the one reading): the founder's
    # decision 7 of 2026-10-03. A run whose copy went with a later attempt of its chain that gave the
    # work back says so from the records too (`stop.copy_gone`, the one reading; his decision 3 of
    # 2026-10-03, evening, B), and then the ways on (`stop.after_a_copy_gone`: carried on from what
    # was judged, in a fresh copy, or abandoned; abandon alone for a run never judged; his yes of
    # 2026-10-08). One raise, three reasons: no new stop.
    over = over_already(run_id, account)
    gone = copy_gone(run_id, account)  # None for a run that is over: that is `over_already`'s
    if over is not None:
        why = (f"Run {run_id} is over, so it is not judged.", over)
    elif gone is not None:
        why = (gone, after_a_copy_gone(run_id, account)[0])
    elif "copy" not in account:
        why = (f"Run {run_id} never handed anything to a delegate, so there is no result to judge.",
               "Look at what the record says went wrong, fix it, and delegate the task again.")
    else:
        why = None
    if why is not None:
        raise Problem(*why)
    project_root = Path(account["project"])
    chosen = project.load(project_root)  # the checks are the real project's, never the judged tree's
    readable = project.agreed_reads(chosen)  # and so is what a sandboxed check may read: loud early, too
    hidden = _hidden_commands(record_dir)  # read before anything runs, so a bad file is loud early
    # Derived from the state home and the run's id, never taken from the record:
    # a path in the record is a path whoever last wrote the record chose (U1).
    work = the_working_area()
    copy_dir = where_a_chains_copy_sits(a_copy_of_its_own(run_id, account))
    # SAFE-1: what the project says NOW decides where the checks run, and a run launched fenced is
    # judged fenced whatever it says (TEAM-5: a floor raised it). Fenced, the export is a directory
    # inside the checks' own write root; open, it is where it always was, and an open run goes
    # nowhere near the sandbox module.
    fenced = checked_fenced(chosen, run_id, account)
    # On an IMAGE project (or a run launched in one) each check runs in a fresh container of the run's
    # image instead, on the export written inside the checks' own area as a sandboxed one is (6 A).
    in_an_image = checked_in_an_image(chosen, account)
    held, in_the_open = work / (run_id + CHECKS), work / (run_id + JUDGED)
    store, export = work / (run_id + OBJECTS), (held / EXPORT if fenced or in_an_image else in_the_open)

    with copy.rules_at(project_root, account["start_commit"]) as rules:
        tree = copy.snapshot(copy_dir, store, ignore=rules)
        excluded = list(rules.excluded)
    say(f"The result of run {run_id} is the tree {tree}. Everything from here works on that tree.")

    if account.get("judgement", {}).get("tree") != tree:
        # The export is about to be rewritten, so the judgement kept here stops
        # being true of what is on disk now rather than when this call ends: a
        # refusal or a check that never returns must not leave a recorded
        # judgement, or the verdict on it, pointing at another tree's files.
        account.pop("judgement", None)
        # A verdict belongs to the tree it was given on: the Controller's
        # review and every adversarial one beside it (JUDGE-5) go together.
        account.pop("review", None)
        account.pop("adversarial_reviews", None)
        _write(record_dir, account)

    # Read out of the Controller's own store, so the copy is already behind us.
    at_start = copy.tree_entries(account["start_commit"], cwd=project_root)
    judged = copy.tree_entries(tree, cwd=store, GIT_DIR=str(store))
    _check_the_project_file(at_start, judged, project_root)
    _export(store, tree, export)  # only a result worth judging is ever written out
    _take_away(in_the_open if fenced or in_an_image else held)  # the containment changed since: one export
    fence = (_the_checks_container(chosen, account, readable) if in_an_image
             else _the_checks_sandbox(held, record_dir, readable) if fenced else None)

    # Every name below is the delegate's to choose, and a name can itself be a
    # credential. Redacted here, before it is said as well as before it is kept.
    changed = credentials.redact_all(_changed(at_start, judged))
    excluded = credentials.redact_all(excluded)
    outside = _outside(changed, account.get("contract", {}).get("scope", []))
    for left_out in excluded:
        say(f"Left out of the result by the project's own ignore rules at the start commit: {left_out}.")
    links_out = credentials.redact_all(_links_out(judged, store))
    for path in links_out:
        say(f"{path} is a link that leads outside the result. A check that follows it is not looking "
            "at the judged tree. That is a finding for the reviewer.")
    # DELEG-8: a continuation carried on because the branch moved is judged against where it moved
    # to, while its copy may still stand on where it first started. A delegate that did not bring
    # its work up to date then takes back what landed, and the reviewer is told which paths.
    moved_from = _where_the_branch_moved_from(run_id, account)
    takes_back = None
    if moved_from is not None:
        try:
            takes_back = credentials.redact_all(
                taken_back(copy.tree_entries(moved_from, cwd=project_root), at_start, judged))
        except Problem as problem:
            say(f"Whether this result takes back anything that landed on the branch since {moved_from[:7]} "
                f"could not be read: {credentials.redact(problem.message)}")
    if takes_back:
        say(takes_back_in_words(takes_back, moved_from) + " A delegate that did not bring its work up to "
            "date does this. That is a finding for the reviewer, not a refusal.")

    # SAFE-4: scanned when it is judged, and each hit sorted against the start
    # commit, read out of the real repository and never out of the export.
    scan = delegate.scan_against_the_start(export, project_root, account["start_commit"], say)
    # Numbered as they are said. A merge past any of them is the user clearing
    # each one in person, by number, so the number has to be where they are found.
    # Only what the attempt brought in is numbered: what was already there is a
    # fact, said once, and never a finding.
    findings = the_findings_of(scan) or []
    if findings:
        say(f"The credential scan of the result is not clean: {len(findings)} finding(s). Each one "
            "blocks the merge until the credential is out of the work, or until you clear that "
            "finding yourself, by its number, with a reason.")
    for finding in findings:
        say("  " + how_a_finding_reads(finding))
    already = delegate.already_there_in_words(scan, account["start_commit"])
    if already:
        say(already)

    seen = Watched(store, tree, export, say, len(chosen.checks) + len(hidden))
    judgement = {
        "tree": tree,
        "start_commit": account["start_commit"],  # what the reviewer reads the export against
        "judged": _now(),
        "export": str(export),
        "excluded": excluded,
        "changed": changed,
        "outside_scope": outside,
        "links_out": links_out,
        # On a continuation carried on because the branch moved: the paths where what landed is
        # taken back, as a plain list, empty when there are none. A fact for the reviewer.
        **({"takes_back": takes_back} if takes_back is not None else {}),
        # Scanned as the tree is, before any check writes its own artefacts into
        # the export: the result is what SAFE-4 is about, not a build's leavings.
        "credential_scan": scan,
        "checks": [_run_check(command, export, say, fence) for command in seen.each(chosen.checks)],
        "hidden_checks": run_hidden_checks(seen.each(hidden), export, say, fence),
        # What the checks could READ outside the export, as the project's list stood when they ran:
        # a fact, kept only when there was something. Nothing reads it.
        **({"readable": readable} if readable else {}),
    }
    # JUDGE-1 (the founder's 2 B and 7 A of 2026-12-02): a check that changed a file the judged tree holds
    # was said as the checks ran; the folder is written out again from the tree, so the review reads what
    # merges, and the paths are kept, only when there are some. No status, no stop.
    rewritten = seen.put_back()
    if rewritten:
        judgement["rewritten_by_checks"] = rewritten
    # Nothing of this is written or handed back until every string in it has
    # been through the scanner's own remover: the record is read, printed and
    # shown, and a credential in it is a credential in a log.
    judgement = credentials.redact_all(judgement)
    judgement["export"] = str(export)  # a path Routemark made, to be opened again: it is kept as it is
    account["judgement"] = judgement
    _write(record_dir, account)
    return judgement


# --- reading what was judged --------------------------------------------------


def _where_the_projects_objects_are(project_root: Path) -> Path:
    """The project's own object store, asked of git rather than guessed.

    `.git` is a file and the objects are somewhere else entirely in a linked
    worktree, and a path built by hand from the project root would be wrong
    there without saying so.
    """
    where = copy.said(copy.git(["rev-parse", "--git-path", "objects"], cwd=project_root))
    found = Path(where)
    return found if found.is_absolute() else project_root / found


def how_to_read_the_diff(run_id: str, judgement: dict) -> str:
    """One command, filled in, that shows the base commit against the judged tree.

    The reviewer's job is to read the result, and until now they were told to
    and left to work out how: the export is a plain directory with no
    repository in it, so `git diff` there fails, and the tree exists nowhere
    the user would think to look. Principle 3 says Routemark prints the exact
    command.

    Git is pointed at the Controller's own bare store, the one place the judged
    tree is, and reads the project's objects through an alternate for the
    length of that one command. So:

    * nothing is written into the user's repository -- it is read from, never
      written to, and no object of an unmerged attempt reaches it (MERGE-4);
    * there is no work tree and no index on the store, so the opportunistic
      index refresh a `git diff` against a working copy can do has nothing to
      refresh;
    * both sides are trees, so what it shows is exactly what was judged and
      will merge (JUDGE-1), not the delegate's copy, which can change the
      moment the capture ends.

    Every path is quoted: a project's path may hold a space, and a command the
    user has to repair is not a command that was printed for them.
    """
    objects, store = _the_diffs_places(run_id)
    return ("GIT_ALTERNATE_OBJECT_DIRECTORIES=" + shlex.quote(str(objects))
            + " git --git-dir=" + shlex.quote(str(store))
            + " diff " + shlex.quote(judgement["start_commit"])
            + " " + shlex.quote(judgement["tree"]))


def _the_diffs_places(run_id: str) -> tuple[Path, Path]:
    """The project's own objects and the Controller's store: the two places the diff reads."""
    _, account = _read(run_id)
    store = the_working_area() / (a_run_id(run_id) + OBJECTS)
    return _where_the_projects_objects_are(Path(account["project"])), store


# How many lines of the patch `judge` prints before it says how many more there are.
PATCH_CAP = 400


# Every kind of escape sequence a terminal reads, raw or spelt out in text: CSI (with its
# one-byte C1 form), OSC to a BEL or an ST, DCS, SOS, PM and APC to an ST, a two-byte or
# intermediate-and-final escape, a lone C1 control, and the textual spellings a file may hold.
_AN_ESCAPE = re.compile(
    r"(?:\x1b\[|\x9b|\\(?:e|x1[bB]|u001[bB]|033|u\{0*1[bB]\}|U0000001[bB]|27)\[)[0-?]*[ -/]*[@-~]"
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?"
    r"|\x1b[PX^_][^\x1b]*(?:\x1b\\)?"
    r"|\x1b[ -/]*[0-~]"
    r"|[\x80-\x9f]")
# What can stand between two halves of a credential without being seen: format characters
# (a zero-width space, a joiner, a bidirectional override), controls (the tab and the carriage
# return among them), and combining marks (an accent, a variation selector).
_SPLITS_A_WORD = ("Cf", "Cc", "Mn", "Mc", "Me")


def _projection(line: str) -> str:
    """The line as the remover reads it: every escape sequence and every character that could split a credential taken out."""
    return "".join(char for char in _AN_ESCAPE.sub("", line) if unicodedata.category(char) not in _SPLITS_A_WORD)


def _printed(line: str, projection: str, names: tuple = ()) -> str:
    """One patch line as it is handed to the Controller; `projection` is `_projection(line)`.

    Codex's three looks, 2026-09-25 and 26: a colour code, then an OSC
    sequence, a zero-width space and a textual escape, then a combining
    accent, a carriage return, a tab and three more spellings of an escape,
    each split a key so the remover did not know it. So the remover reads a
    PROJECTION of the line with every such character taken out. A line the
    remover changed held a credential: that projection is what is printed,
    redacted, since nothing else on it matters. A line it left alone is
    printed as it was, with every control and format character written as a
    visible escape (`_made_visible`), so a character a delegate added on
    purpose is seen rather than dropped, and nothing can move the cursor.

    `names` are the files the line is a line of (`_with_its_files`), and
    which rules read the projection is `credentials.redact_a_line_of`'s to say
    from them: a code file's own, or, for every other line and for a line
    whose file could not be told, the remover's, as it was.

    A character the projection takes out can also stand BETWEEN a word and a
    value, as a tab does in a tab-separated file: `openai<TAB><key>` then
    reads as one longer word, no rule knows the key, and it was printed on a
    line the scan reports. The founder's decision 8 of the stream 3 build
    (2026-10-09) is to fix the tab and the form feed, so a line that holds
    such a character is read both ways, as its projection and as it is
    written, which is how the scan reads it, and what either reading finds is
    removed. Where only one finds something, that reading is printed, redacted.
    Where each finds something and they do not come to the same line, what is
    printed is what both leave (`_left_by_both`).
    """
    redacted = credentials.redact_a_line_of(names, projection)
    if projection == line:  # nothing in the line could split a value or part it from a word: one reading
        return _made_visible(redacted)
    as_written = credentials.redact_a_line_of(names, line)
    if as_written == line:
        return _made_visible(redacted if redacted != projection else line)
    if redacted == projection:
        return _made_visible(as_written)
    return _made_visible(_left_by_both(redacted, _projection(as_written)))


def _left_by_both(one: str, other: str) -> str:
    """What two redacted readings of one line both leave of it: where they differ, `[removed]` stands once.

    Each reading has taken out what it found, and neither knows what the
    other found. What both hold at the start of the line, and what both hold
    at its end, was found by neither; everything between is given up, which
    is strict: a key with a tab inside it can be half a key to one reading
    and whole to the other, and the half the first left must not be printed.
    """
    if one == other:
        return one
    start = len(os.path.commonprefix((one, other)))
    end = len(os.path.commonprefix((one[start:][::-1], other[start:][::-1])))
    return one[:start] + credentials.REMOVED + one[len(one) - end:]


# The header of one hunk: how many lines of the file as it was, and of the file as it is, follow it.
# A count left out is 1. git ends the header with a line of the file, which is not read here.
_A_HUNK = re.compile(r"@@ -[0-9]+(?:,([0-9]+))? \+[0-9]+(?:,([0-9]+))? @@")
_NO_FILE = object()  # the side of a change that `/dev/null` names: a file that was not there, or is gone
# The lines of a file's header that give a mode, and the two modes of a file with lines of its own.
# Any other is a link (120000), whose one line in a patch is its own text, or another repository's
# commit (160000).
_A_MODE = re.compile(r"(?:(?:new file|deleted file|old|new) mode|index [0-9a-f]+\.\.[0-9a-f]+) ([0-9]+)$")
_A_FILES_MODES = ("100644", "100755")
# Whose line a line of a patch is, for what is carried from one line of a file to the next
# (`_printed_by_file`). A patch shows two files at once: "-" is the file as it was, "+" the file as
# it is. A line of a file is told as `(the files it is a line of, where its own text starts in the
# line, whether it is the NEXT line of those files)`; a line of the diff's own is None, but for the
# one that starts another file.
_WAS, _IS, _BOTH = "-", "+", "-+"
_ANOTHER_FILE = object()


def _the_file_named(written: str, side: str):
    """The file one of a patch's two name lines names: its name, `_NO_FILE`, or None when it is not read back.

    git writes `a/` before the name a file had and `b/` before the name it has,
    ends a name that holds a space with a tab, and writes a name that holds
    anything beyond printable ASCII in quotes, with escapes. A name in quotes
    is not read back, and neither is one written any other way: the lines of
    that file are then lines of a file that cannot be told.
    """
    if written == "/dev/null":
        return _NO_FILE
    if written.endswith("\t"):
        written = written[:-1]
    return written[len(side):].rsplit("/", 1)[-1] if written.startswith(side) else None


def _with_its_files(lines):
    """Each line of a patch with the files it is a line of, and whose line it is: `(line, names, of)`.

    SAFE-4, the founder's answer of 2026-10-09: a line of the patch that
    belongs to a code file is cleaned with the rules the scan reads that file
    with. So which file a line belongs to has to be known, and it is told from
    the diff's own STRUCTURE, never from how a line looks. A line of a file can
    begin `++ b/` or `-- a/`, and with git's own sign before it it reads like
    one of the two lines that name a file. What says whose line it is is the
    hunk's header, which counts the lines of the file that follow it.

    Two readings of his answer, each confirmed by the founder on 2026-10-09
    (the stream 3 build's report, decisions 3 and 4). A renamed file: a removed
    line is a line of the file under the name it had, an added line of the file
    under the name it has, and an unchanged line stands in both, so it is read
    as a code file's only when both names are a code file's. The line of the
    file git quotes at the end of a hunk's header: it is a line of that file,
    standing in both as an unchanged line does, and is read by that file's
    rules, as the same line is in a hunk's body.

    `names` is empty for every line whose file cannot be told, and such a line
    is cleaned as every line was: the diff's own lines (the lines that name a
    file among them, and git's remark on a missing newline), the lines of a
    file whose name was not read back, and everything after a line this reader
    does not know. It does not find its place again: strict is the answer for
    every doubt, and git writes nothing that loses it.

    A link is no file with lines of its own, whatever it is called. Its one
    line in a patch is its own text, where it points, and the scan reads that
    with the rules for what is said (`credentials.scan`: a link merges as a
    link). So a file's lines are told only once its header has given a file's
    mode and no other.

    `of` says whose line it is whether or not its file's NAME could be told
    (`_WAS`, `_IS`, `_BOTH` above): a hunk's line by its sign, and the line a
    hunk's header quotes as a line of both that is not the next line of
    either, since it stands somewhere above the hunk. Once this reader has
    lost its place a line is taken by how it looks, which is all there is:
    one that begins with git's sign as a line of that side, any other as a
    line of both, whole.
    """
    was = now = None  # the file's two names; None while one is not known
    was_left = now_left = 0  # the lines of this hunk still to come, of the file as it was and as it is
    a_file = None  # whether the header gave a file's mode and no other; None until it gives one
    lost = False
    for line in lines:
        names, of = (), None
        if lost:
            pass
        elif was_left or now_left:  # a line of the hunk, by its header's count, whatever it reads like
            sign = line[:1]
            if sign == " ":
                was_left, now_left, names, of = was_left - 1, now_left - 1, (was, now), (_BOTH, 1, True)
            elif sign == "-":
                was_left, names, of = was_left - 1, (was,), (_WAS, 1, True)
            elif sign == "+":
                now_left, names, of = now_left - 1, (now,), (_IS, 1, True)
            elif sign != "\\":  # git's remark on the line before it is the one other thing a hunk holds
                lost = True
            if was_left < 0 or now_left < 0:
                lost = True
        elif line.startswith("diff --git "):
            was = now = a_file = None  # another file: nothing of it is known until its own header says it
            of = _ANOTHER_FILE
        elif line.startswith("--- "):
            was = _the_file_named(line[4:], "a/")
        elif line.startswith("+++ "):
            now = _the_file_named(line[4:], "b/")
        elif line[:1] in ("@", " ", "+", "-"):  # outside a hunk only a hunk's header starts like this
            hunk = _A_HUNK.match(line)
            if hunk is None:
                lost = True
            else:
                was_left, now_left = (1 if count is None else int(count) for count in hunk.groups())
                names, of = (was, now), (_BOTH, hunk.end(), False)
        else:
            mode = _A_MODE.match(line)
            if mode is not None:
                a_file = a_file is not False and mode.group(1) in _A_FILES_MODES
        if lost:
            hunk = _A_HUNK.match(line)
            of = (_BOTH, hunk.end(), False) if hunk else \
                ({"-": _WAS, "+": _IS}.get(line[:1], _BOTH), int(line[:1] in ("-", "+", " ")), True)
        names = tuple(name for name in names if name is not _NO_FILE)
        yield line, (() if lost or not a_file or None in names else names), of


def _no_key_block_open() -> dict:
    """A file as it was and a file as it is, with no key block open in either."""
    return {_WAS: credentials.KeyBlockAcrossLines(), _IS: credentials.KeyBlockAcrossLines()}


def _printed_by_file(lines) -> list[str]:
    """Every line of a patch as it is handed to the Controller, each read as a line of its own file.

    A key block added as separate lines of a file had its first line removed
    and every line of its body printed, in every kind of file: a line of a
    body is letters on their own. The founder's answer of 2026-10-09: "the
    patch printer carries 'a key block is open' from one line of a file to the
    next, as the log's remover does" (`credentials.KeyBlockAcrossLines`). So a
    line of an open block's body is printed as git's own sign and `[removed]`,
    one line for one line, in a code file, in any other, and in a file whose
    name could not be told.

    A patch shows two files, the file as it was and the file as it is, and
    each carries its own: a removed line is the next line of the first, an
    added line of the second, an unchanged line of both, and it is a line of a
    body when it is one in either. What is open runs on from one hunk of a
    file into the next, since what stands between them is not shown, and ends
    where another file begins. The line a hunk's header quotes can open a
    block and never closes one. A first line is looked for in the line as it
    is written and in its projection; a line of a body is told on the
    projection, which is only key material whenever the line as written is.
    """
    printed, open_in = [], _no_key_block_open()
    for line, names, of in _with_its_files(lines):
        as_read = _projection(line)
        if of is _ANOTHER_FILE:
            open_in = _no_key_block_open()
        sides, at, the_next_line = ("", 0, True) if of is None or of is _ANOTHER_FILE else of
        own = as_read[at:]  # the file's own text: no character before it is one the projection takes out
        if (the_next_line or own.strip()) and any(open_in[side].holds(own) for side in sides):
            printed.append(line[:at] + ("" if the_next_line else " ") + credentials.REMOVED)
            continue
        printed.append(_printed(line, as_read, names))
        for side in sides:
            open_in[side].after(line, as_read, closes=the_next_line)
    return printed


def _made_visible(line: str) -> str:
    """A line with every control and format character but the tab written as a visible escape.

    A carriage return or an erase-line code could move the cursor back and
    write over what Routemark said, so a line of the delegate's would read as
    Routemark's; a zero-width space would hide a change. Both are written the
    way `progress._as_data` writes them, `\\r` as the two characters. The tab
    stays: it moves nothing back, and code is full of it.
    """
    return "".join(char.encode("unicode_escape").decode("ascii")
                   if char != "\t" and unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp") else char
                   for char in line)


def the_patch(run_id: str, judgement: dict, cap: int = PATCH_CAP) -> dict:
    """What `how_to_read_the_diff` shows, run here: `{"diff": text, "diff_command": command}`.

    The founder, 2026-09-25: in a measured run the Controller spent four turns
    of 8,000 to 9,000 characters each assembling variants of the printed
    command. So `judge` runs that same command itself, through the scrubbed git
    every other call here goes through (no inherited GIT_*, no configuration),
    and hands back what it shows. It reads the store and the project's objects
    and writes nothing anywhere; the run's record is not touched. Both keys are
    command output, never fields on the record (Q-21).

    The patch is the delegate's text, so every line of it is cleaned before
    it is handed back, read as a projection with nothing that could split a
    credential in it (`_printed`): a code file's line with the rules the scan
    reads that file with, every other line with the remover, as all of them
    were until the founder's answer of 2026-10-09 (`_with_its_files`,
    `credentials.redact_a_line_of`). Past `cap` lines it stops, and
    one line says how many more there are and the command that shows the whole
    of it. The command is handed back beside it either way, so it can be run
    again. When git cannot show it, `diff` says so in one line and the command
    is still there: the judgement stands without it.
    """
    command = how_to_read_the_diff(run_id, judgement)
    objects, store = _the_diffs_places(run_id)
    try:
        done = copy.git(["--git-dir=" + str(store), "diff", judgement["start_commit"], judgement["tree"]],
                        cwd=store, GIT_ALTERNATE_OBJECT_DIRECTORIES=str(objects))
    except Problem as problem:
        return {"diff": f"The patch could not be read: {credentials.redact(problem.message)}",
                "diff_command": command}
    lines = _printed_by_file(done.stdout.decode("utf-8", errors="replace").split("\n"))
    if lines and lines[-1] == "":
        lines.pop()  # the newline that ends the last line, not a line of its own
    if len(lines) > cap:
        lines = [*lines[:cap], f"... {len(lines) - cap} more lines; the whole patch: {command}"]
    return {"diff": "\n".join(lines), "diff_command": command}


# --- the verdict (JUDGE-4, JUDGE-5) ------------------------------------------


def _said_plainly(given) -> str:
    """A fact about the reviewer as text, or "" when nothing was said."""
    return given.strip() if isinstance(given, str) else ""


def _or_a_variable(given: str, variable: str) -> str:
    """The fact as one shell word, or the variable standing in for what Routemark cannot know.

    A gap is a shell variable rather than English in angle brackets: a shell
    reads `<the` as "read from the file `the`", so a command printed with one in
    it cannot be pasted at all. Empty, the variable is the same missing fact,
    and the same Problem meets it.
    """
    said = credentials.redact(given) if given else ""
    return shlex.quote(said) if said else f'"${variable}"'


def record_verdict(run_id: str, verdict: str, reviewer=None, findings=(), *, tree: str,
                   harness=None, model=None, adversarial=False, say=print,
                   unless_reviewed=False) -> dict | None:
    """Record what reviewed the captured tree, what it decided, and what it found.

    `tree` is the tree the reviewer actually reviewed. Without it a verdict
    lands on whatever the run's judgement names now, which need not be what was
    read: a second capture replaces the export while the reviewer is reading
    it, and MERGE-1 would then merge work nobody saw.

    `harness` and `model` are the reviewer's, recorded as facts, the way a
    delegation records the delegate's (JUDGE-5, Q-13). `reviewer` is a free-text
    note beside them, and is kept only when there is one. Routemark records what
    it is told and proves none of it: nothing here should be read as saying that
    model reviewed anything.

    A verdict is the Controller's review unless it is given as `adversarial`
    (JUDGE-5, the founder, 2026-09-21). The Controller's is `review` on the run,
    the one a merge reads (MERGE-2), and its newer verdict replaces its older
    one. An adversarial verdict is added to `adversarial_reviews`, beside it:
    the same facts, on the same judged tree, several side by side in the order
    given. It never touches `review`, and a merge never reads it.

    `unless_reviewed` is `merge --verdict`'s (the founder, 2026-09-25): when the
    run already has the Controller's review on this tree, nothing is recorded
    and None comes back, so a verdict given on a merge never replaces one. It
    is read inside the lock, where the record is read.
    """
    with _locked(run_id, say):
        return _record_verdict(run_id, verdict, reviewer, findings, tree, harness, model, adversarial,
                               unless_reviewed)


def _record_verdict(run_id: str, verdict: str, reviewer, findings, tree: str,
                    harness=None, model=None, adversarial=False, unless_reviewed=False) -> dict | None:
    record_dir, account = _read(run_id)  # inside the lock: the tree is compared with what is there now
    measure.not_a_delegation(run_id, account, "record a verdict on")
    judgement = account.get("judgement")
    if not judgement:
        raise Problem(
            f"Run {run_id} has not been captured, so there is no tree to give a verdict on.",
            f"Run `routemark judge --run {run_id}` first: a verdict belongs to one exact tree.",
        )
    if tree != judgement["tree"]:
        raise Problem(
            f"The verdict is on the tree {tree}, but the result of run {run_id} was captured again "
            f"since and is now the tree {judgement['tree']}.",
            f"Review {judgement['tree']} -- its export is at {judgement['export']} -- and record the "
            "verdict on that one.",
        )
    if verdict not in VERDICTS:
        raise Problem(f"{verdict!r} is not a verdict.", f"Use one of: {', '.join(VERDICTS)}.")
    already = account.get("review")
    if unless_reviewed and not adversarial and isinstance(already, dict) and already.get("tree") == tree:
        return None
    # JUDGE-5: which harness and model reviewed are facts on the review, asked
    # for the way a delegation asks for the delegate's. Loud and retryable, not
    # a hard stop: nothing has happened, the reviewer is there, and the command
    # is one line away -- so the line is printed with everything already in it
    # and a gap only where the missing fact goes.
    harness, model = _said_plainly(harness), _said_plainly(model)
    if not harness or not model:
        missing = [name for name, fact in (("harness", harness), ("model", model)) if not fact]
        raise Problem(
            "A verdict records which harness and model reviewed the work, as a delegation records "
            f"the delegate's: the reviewer's {' and '.join(missing)} "
            f"{'is' if len(missing) == 1 else 'are'} missing.",
            # What the user typed comes back in the command so they only have
            # the gap to fill -- through the remover, because a key lands where
            # a name belongs often enough and this line is written to be
            # pasted, and quoted, because a model's name can hold a space and a
            # command the user has to repair is not a command that was printed
            # for them (principle 3).
            "Record it again with both: `routemark verdict --run " + run_id + " " + str(verdict)
            + " --harness " + _or_a_variable(harness, "REVIEWER_HARNESS")
            + " --model " + _or_a_variable(model, "REVIEWER_MODEL")
            + " --tree " + shlex.quote(str(tree))
            # Pasted without it, an adversarial verdict would be recorded as the
            # Controller's review, which is the one a merge goes by.
            + (" --adversarial" if adversarial else "")
            + "`. $REVIEWER_HARNESS and $REVIEWER_MODEL stand for the two things Routemark cannot "
            "know, the harness the review ran in and the model that reviewed: put those in place of "
            "the variables, or set the variables first. Routemark records what it is told and "
            "checks none of it.",
        )
    try:
        kept = [{"text": str(finding["text"]), "blocking": bool(finding["blocking"])} for finding in findings]
    except (KeyError, TypeError):
        raise Problem("A finding says what was found and whether it blocks a merge.",
                      'Give each one as {"text": "...", "blocking": true or false}.') from None
    if verdict == "pass" and any(finding["blocking"] for finding in kept):
        raise Problem(
            "A pass with a blocking finding is a contradiction.",
            "Record it as fail, or as pass-with-findings once the finding no longer blocks.",
        )
    if verdict == "pass" and kept:
        raise Problem(
            "A plain pass carries no findings: findings are accepted one by one when the result is merged.",
            "Record it as pass-with-findings, or leave the findings out.",
        )
    note = _said_plainly(reviewer)
    review = {
        "verdict": verdict,
        "tree": judgement["tree"],  # MERGE-1 merges exactly this tree
        # JUDGE-5: the two facts. The note beside them is kept only when there
        # is one: a key holding nothing is a field to read and answer for.
        "harness": harness,
        "model": model,
        **({"reviewer": note} if note else {}),
        "findings": kept,
        "recorded": _now(),
    }
    review = credentials.redact_all(review)  # a reviewer can paste one; a finding can quote one
    if adversarial:
        beside = account.get("adversarial_reviews")
        account["adversarial_reviews"] = [*(beside if isinstance(beside, list) else []), review]
    else:
        account["review"] = review
    _write(record_dir, account)
    return review
