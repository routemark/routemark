"""The review of track A, the round of 2026-10-08: a fresh attempt starts with the judged result's files (DELEG-8).

Two things, each written as the CORRECT behaviour.

RED on the builder's commit (aabe104a), green once fixed:

* `test_a_judged_tree_no_snapshot_could_have_made_leaves_the_attempt_as_it_always_was`. The builder's
  writer refuses a tree "no snapshot could have recorded" by its NAMES (`..`, `.`, an empty one, a
  `.git`) and the attempt then goes ahead as it always did. Two other shapes of such a tree are not an
  `OSError` and not a `Problem`, so they go past `_a_fresh_copy_of_the_judged_result`'s one `except` as
  a traceback, and the copy made for the attempt is left in the working area with a record that never
  ends. Nothing is written outside the copy by either.

GREEN on the builder's commit, RED with one line of it reverted (the revert is in the review's report):

* `test_a_fresh_copy_that_holds_the_judged_result_keeps_the_branch_the_work_started_from`. The builder's
  own assertion of this (`second["target_branch"] == first["target_branch"]`, tests/test_delegate.py) is
  made on a project that never leaves its branch, where it is true with or without the override that
  keeps the branch: the whole suite passes with the override taken out. This one moves the project to
  another branch between the two attempts, which is the only case the override is for.

In-process, against the fake harness, on the pretend machine `tests/test_delegate.py` uses. Every tree
planted here is a harmless one, written into the pretend machine's own store.
"""

from __future__ import annotations

import hashlib
import subprocess
import zlib
from pathlib import Path

import pytest

from routemark import judge
from test_delegate import (again, as_a_fresh_copy_was_always_said, edit_record, fake_conf,  # noqa: F401
                           ready, record_of, reviewed)
from test_discover import machine  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)


def _an_object(store: Path, kind: bytes, body: bytes) -> str:
    """One loose object written into a store as git would read it back, whatever git's own commands refuse."""
    whole = kind + b" %d\0" % len(body) + body
    name = hashlib.sha1(whole).hexdigest()
    where = store / "objects" / name[:2] / name[2:]
    where.parent.mkdir(parents=True, exist_ok=True)
    if not where.exists():
        where.write_bytes(zlib.compress(whole))
    return name


def _a_tree(store: Path, *entries: tuple[bytes, bytes, str]) -> str:
    """A tree of (mode, name, object id) entries, in the order given."""
    return _an_object(store, b"tree", b"".join(mode + b" " + name + b"\0" + bytes.fromhex(holds)
                                               for mode, name, holds in entries))


def one_name_for_a_file_and_for_a_directory(store: Path) -> str:
    blob = _an_object(store, b"blob", b"harmless\n")
    inside = _a_tree(store, (b"100644", b"x.txt", blob))
    return _a_tree(store, (b"100644", b"d", blob), (b"40000", b"d", inside))


def a_link_whose_text_holds_a_nul(store: Path) -> str:
    return _a_tree(store, (b"120000", b"link", _an_object(store, b"blob", b"a\0b")))


@pytest.mark.xfail(strict=True, reason=(
    "the round of 2026-10-08, track A's review, P3, parked (docs/parking-lot.md, 2026-10-08): "
    "a judged tree no snapshot could have made ends the attempt in a traceback"))
@pytest.mark.parametrize("planted", [one_name_for_a_file_and_for_a_directory, a_link_whose_text_holds_a_nul])
def test_a_judged_tree_no_snapshot_could_have_made_leaves_the_attempt_as_it_always_was(ready, planted):
    """The brief's point 4, and `_a_fresh_copy_of_the_judged_result`'s own words: "None is never a
    stop ... a result that could not be written out: each leaves nothing of this behind, and the
    attempt goes ahead as it did before there was this, in a copy without that work, and is told so."
    """
    machine, _ = ready
    fake_conf(machine, writes="first.txt")
    first = reviewed(ready)
    run = first["run"]
    kept = record_of(machine, run)
    kept["judgement"]["tree"] = planted(machine / "state" / "work" / f"{run}.git")
    edit_record(machine, run, session=None, judgement=kept["judgement"])
    fake_conf(machine, writes="second.txt")

    ended, second, said = None, None, []
    try:
        second, said = again(ready, first)
    except Exception as error:  # noqa: BLE001 -- a stop of any kind, or a traceback, is what must not happen
        ended = error

    assert ended is None, ("a judged tree that could not be written out ended the attempt, where it was to go "
                           f"ahead in a fresh copy without that work: {type(ended).__name__}: {ended}")
    assert second["resumed"] is False and second["exit_code"] == 0
    assert as_a_fresh_copy_was_always_said(run) in said, said
    copies = sorted(path.name for path in (machine / "state" / "work").iterdir()
                    if path.is_dir() and judge.RUN_ID.fullmatch(path.name))
    assert copies == sorted([run, second["run"]]), f"a copy that could not be finished was left: {copies}"


def test_a_fresh_copy_that_holds_the_judged_result_keeps_the_branch_the_work_started_from(ready):
    """ "Handed back with the start commit and the branch a carried-on copy is handed back with"
    (`_a_fresh_copy_of_the_judged_result`): the result in it is a change against the commit the work
    started from, on the branch it started from, and merges there (MERGE-1), wherever the project's
    HEAD happens to be when the next attempt is delegated."""
    machine, repo = ready
    fake_conf(machine, writes="first.txt")
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(machine), "GIT_CONFIG_GLOBAL": "/dev/null"}
    subprocess.run(["git", "switch", "-q", "-c", "elsewhere"], cwd=repo, env=env, check=True, capture_output=True)

    second, _ = again(ready, first)

    assert second["resumed"] is False
    assert (Path(second["copy"]) / "first.txt").is_file(), "the fresh copy does not hold the judged result"
    assert first["target_branch"] and second["target_branch"] == first["target_branch"], \
        "the fresh attempt would merge onto the branch the project happens to be on, not the one the work started from"
