"""`routemark checks`: the project's own checks, run now, where a judgement will run them (SAFE-1, POL-5).

On a sandboxed project the first time the project's checks ran inside the sandbox was the first
`judge`, after a delegate had been paid: on run 20261007T190630-c3ff91 the check exited 127 because
`uv` is kept under the home, where the sandbox hides it. A Controller has no command of its own that
starts Routemark's sandbox, so this is one (the founder, 2026-10-07, "3 A"): the project's
`[checks] commands` as they stand, on the project's HEAD written out by the writer a judged result
is written out by, each through the ONE way a check is run (`judge._run_check`), inside the sandbox
`judge` lays out (`judge._the_checks_sandbox`) on a sandboxed project, each in a fresh container of
the project's image on an image project (`judge._the_checks_container`, the founder's 6 A of
2026-10-30), and in the open on an open one. Called, never copied. Hidden checks belong to a task, and none is run. What comes back is what
`judge` states of a check, and no cause is named; adding a folder to `readable` stays the user's
decision. Nothing requires this, nothing else calls it, and it has no stop of its own.

There is no run, so no record is written and nothing made here is kept. All of it is in ONE directory
of this call's own in the working area, named at random and derived from the state home alone:

    <state home>/work/checks-<16 hex>/    Routemark's own: made here, taken away when this ends
        checks/sandbox.sb                 a sandboxed project's profile, outside what a check can write
        w/                                the ONE place a check can write
            export/                       HEAD's files, written out: where every check starts
            home/, t/                     a sandboxed project's private home and temporary directory

Never under `runs/`: a directory there with no record in it is one `routemark runs` lists as a run it
cannot read. In the working area, what no run record owns is what `routemark clean-up` takes back and
`routemark disk` counts as that, which is the truth of it and the backstop for a command that was
killed. So that `clean-up` does not take it from under checks that are still running, the directory
is held under a lock for as long as this call lasts (`merge._held_now` is the other half); the
kernel lets go of the lock however this process ends.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import secrets
from pathlib import Path

from . import copy, credentials, delegate, judge, project, sandbox, state
from .errors import Problem

ITS_OWN = "checks-"  # <state home>/work/checks-<random>: everything one `routemark checks` makes
HELD = "w"           # <that>/w: the one place a check can write, laid out as a run's `.checks` is


def run(project_root: Path, say=print) -> dict:
    """Run the project's checks on its HEAD, and hand back what each did. Records nothing.

    `{"project", "containment", "commit", "checks"}`: a check is what `judge._run_check` hands back,
    and `commit` is None when the list is empty and nothing was run. Whether a check passed is not
    said here: its exit code is the fact, as in a judgement.
    """
    chosen = project.load(Path(project_root))  # the REAL project's file, as `judge` reads it
    readable = project.agreed_reads(chosen)  # loud before anything is made
    root = chosen.root.resolve()
    found = {"project": str(root), "containment": chosen.containment, "commit": None, "checks": []}
    if not chosen.checks:
        say(project.CHECKS_NOTE)
        return credentials.redact_all(found)
    inside = project.not_its_root(root)
    if inside is not None:
        raise Problem(*inside)  # as a delegation says it (`copy.make`): a project is a whole repository
    head = copy.said(copy.git(["rev-parse", "--verify", "HEAD^{commit}"], cwd=root))
    # The user's own repository, which `judge._write_export` reads and nothing here writes. Not
    # `judge._export`: that proves what it wrote against a tree id in a store of Routemark's own, and
    # HEAD's own tree can hold what a result's never does (a submodule entry), which it then refuses.
    repository = Path(copy.said(copy.git(["rev-parse", "--absolute-git-dir"], cwd=root)))
    fenced = chosen.containment == "sandboxed"
    in_an_image = chosen.containment == "image"  # each check in a fresh container of its image (6 A, 2026-10-30)

    home = state.open_home()
    work = judge.not_a_link(home / delegate.WORK)
    with state.a_first_write_in(home):  # the first things made: a home that cannot be written is said there
        work.mkdir(exist_ok=True)
    name = ITS_OWN + secrets.token_hex(8)
    own, held = work / name, work / name / HELD
    export = held / judge.EXPORT
    # The working area, opened ONCE as the directory itself and never through a link, before anything
    # is made. This call's directory is made in it and taken away from it by that one descriptor,
    # never by a path resolved again after a check has run where it can write.
    anchor, lock = os.open(work, sandbox._A_DIRECTORY_ITSELF), None
    try:
        with state.a_first_write_in(home):
            os.mkdir(name, 0o700, dir_fd=anchor)  # this call's own from here on, and nothing before it is
        try:
            # Held for as long as this call lasts: no run record owns this directory, and `clean-up`
            # takes back what no run record owns unless a command that is running holds it
            # (`merge._held_now`). Where the file system keeps no locks, nothing holds it.
            lock = os.open(name, sandbox._A_DIRECTORY_ITSELF, dir_fd=anchor)
            with contextlib.suppress(OSError):
                fcntl.flock(lock, fcntl.LOCK_EX)
            export.mkdir(parents=True)
            judge._write_export(repository, head, export)
            fence = (judge._the_checks_container(chosen, None, readable) if in_an_image
                     else judge._the_checks_sandbox(held, own, readable) if fenced else None)
            where = ("is an image project, so each of its {n} check(s) runs in a fresh container of its image"
                     if in_an_image else
                     "is sandboxed, so its {n} check(s) run inside Routemark's sandbox" if fenced else
                     "is open, so its {n} check(s) run in the open, with no sandbox").format(n=len(chosen.checks))
            say(f"This project {where}, as a judgement runs them on a result. They run on the project's "
                f"HEAD commit, {head}, as committed: work that is not committed is not in it.")
            found["commit"] = head
            # A check that could not run is said by this command's caller, in words of its own:
            # `judge`'s are about a delegate and an attempt, and here there is neither.
            found["checks"] = [judge._run_check(command, export, lambda _line: None, fence)
                               for command in chosen.checks]
        finally:
            # However this ended. Walked by descriptor, a tree a check left read-only included, and a
            # link a check left is removed as a link and never followed (`judge._take_away_in`). What
            # cannot be removed stays, for `clean-up` to take back.
            with contextlib.suppress(RecursionError):
                judge._take_away_in(anchor, name)
    finally:
        if lock is not None:
            os.close(lock)
        os.close(anchor)
    return credentials.redact_all(found)
