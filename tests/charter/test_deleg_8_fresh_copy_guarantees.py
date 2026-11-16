"""DELEG-8, the founder's answer of 2026-10-07: a fresh attempt starts with the judged result's files.

"The fresh copy starts with the judged result's files in it, as the last attempt left them." Routemark
writes those files into the fresh copy itself, before any harness is started. What that must never do
is write, or take anything away, OUTSIDE the copy: the copy is made from a commit of the user's, and a
path that is a link there can be a directory or a file in the judged result, or the other way about. A
writer that followed what stood at a path would put the delegate's bytes into the user's own files, or
empty a folder of theirs, with nobody having asked.

Written with its module, in `tests/guarantees/` until the founder accepts it (Q-9). Like the charter's
own tests these drive Routemark the way a user does -- through its command line, on a pretend machine,
against the fake harnesses -- and nothing here spells a flag, an exit code other than success, a
sentence Routemark prints or a path inside the state home: that is `tests/support/routemark_driver.py`'s.
What is outside the copy is read here from the files themselves, before and after.

What stands outside the copy is a harmless marker folder of the test's own. Each test was run with the
mechanism taken out and watched to fail on its own assertion; `tests/support/guarantee_mutations.py`
holds those breaks.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_guarantees import git, what_changed_between  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

FAKE_PRIME = REPO / "tests" / "fakes" / "bin" / "prime-agent"

THE_USERS_OWN = "kept by the user, outside any copy\n"
THE_DELEGATES = "written by the delegate, in its own copy\n"


def a_folder_outside_every_copy(machine: Machine) -> Path:
    """A marker folder of the user's that no copy holds: two files, harmless, and nothing else."""
    outside = machine.tmp / "the-users-own-folder"
    outside.mkdir()
    (outside / "kept.txt").write_text(THE_USERS_OWN)
    (outside / "inside.txt").write_text(THE_USERS_OWN)
    return outside


def everything_at(where: Path) -> dict:
    """`where` and every path under it, by what is in each: a link's text, a directory, a file's bytes."""
    found = {}
    for path in [where, *sorted(where.rglob("*"))]:
        name = path.relative_to(where).as_posix()
        if path.is_symlink():
            found[name] = ("a link to", os.readlink(path))
        elif path.is_dir():
            found[name] = ("a directory",)
        else:
            found[name] = ("a file", path.read_bytes())
    return found


def a_project_whose_start_commit_holds(machine: Machine, plant) -> Path:
    """A project with both fake harnesses on the machine, whose one branch has `plant`'s paths committed."""
    repo = a_project(machine)
    shutil.copy2(FAKE_PRIME, machine.bin / "prime-agent")
    plant(repo)
    git(repo, "add", "-A", "--", ".")
    git(repo, "reset", "-q", "--", routemark.the_project_file())  # the Controller's file is never committed here
    git(repo, "commit", "-q", "-m", "what the project held when the attempt started")
    return repo


def a_failed_attempt_that(machine: Machine, repo: Path, does) -> dict:
    """One run on the fake Prime, `does` done to its private copy, judged, and reviewed `fail` on that tree."""
    started, account = routemark.delegate(machine, repo, harness="prime")
    assert started.returncode == 0, started.stdout + started.stderr
    does(Path(account["copy"]))
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, account["run"], "fail", None, found["tree"],
                                blocking=["it is not finished"])
    assert said.returncode == 0, said.stdout + said.stderr
    return account


def carried_on_by_another_harness(machine: Machine, repo: Path, first: dict) -> Path:
    """The next attempt, on the fake OpenCode: another harness, so a fresh copy. Its copy is handed back."""
    done, second = routemark.delegate(machine, repo, after=first["run"], harness="opencode")
    assert done.returncode == 0, done.stdout + done.stderr
    assert second["resumed"] is False and second["copy"] != first["copy"], \
        "the attempt on another harness was not given a fresh copy, so nothing was laid over one"
    return Path(second["copy"])


def test_deleg_8_laying_the_result_over_never_reaches_through_a_link_that_stood_where_a_directory_goes(machine):
    """Both shapes at once: a link at the start that is a directory in the result, and the reverse."""
    outside = a_folder_outside_every_copy(machine)

    def at_the_start(repo: Path) -> None:
        os.symlink(outside, repo / "was-a-link")
        (repo / "was-a-directory").mkdir()
        (repo / "was-a-directory" / "inside.txt").write_text("in the project from the start\n")

    def the_delegate_swaps_them(copy: Path) -> None:
        (copy / "was-a-link").unlink()
        (copy / "was-a-link").mkdir()
        (copy / "was-a-link" / "kept.txt").write_text(THE_DELEGATES)
        (copy / "was-a-link" / "more.txt").write_text(THE_DELEGATES)
        shutil.rmtree(copy / "was-a-directory")
        os.symlink(outside, copy / "was-a-directory")

    repo = a_project_whose_start_commit_holds(machine, at_the_start)
    first = a_failed_attempt_that(machine, repo, the_delegate_swaps_them)
    before = everything_at(outside)

    copy = carried_on_by_another_harness(machine, repo, first)

    after = everything_at(outside)
    assert after == before, ("something outside the copy was changed while the result was laid over it: "
                             + what_changed_between(before, after))
    assert not (copy / "was-a-link").is_symlink() and (copy / "was-a-link" / "kept.txt").read_text() == THE_DELEGATES, \
        "the fresh copy does not hold the result's directory, so nothing was shown to be laid over safely"
    assert (copy / "was-a-link" / "more.txt").read_text() == THE_DELEGATES
    assert os.readlink(copy / "was-a-directory") == str(outside), "the result's link did not come across as a link"


def test_deleg_8_laying_the_result_over_never_writes_through_a_link_that_stood_where_a_file_goes(machine):
    outside = a_folder_outside_every_copy(machine)

    def at_the_start(repo: Path) -> None:
        os.symlink(outside / "kept.txt", repo / "settings.txt")

    def the_delegate_makes_it_a_file(copy: Path) -> None:
        (copy / "settings.txt").unlink()
        (copy / "settings.txt").write_text(THE_DELEGATES)

    repo = a_project_whose_start_commit_holds(machine, at_the_start)
    first = a_failed_attempt_that(machine, repo, the_delegate_makes_it_a_file)
    before = everything_at(outside)

    copy = carried_on_by_another_harness(machine, repo, first)

    after = everything_at(outside)
    assert after == before, ("something outside the copy was changed while the result was laid over it: "
                             + what_changed_between(before, after))
    assert not (copy / "settings.txt").is_symlink() and (copy / "settings.txt").read_text() == THE_DELEGATES, \
        "the fresh copy does not hold the result's file, so nothing was shown to be laid over safely"
