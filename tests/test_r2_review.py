"""Adversarial review of Track R2 (rounds 2 and 3 of the console sitting).

Each test below fails on work/r2-catch-up as built. The triage found no P0 or
P1 among them, so each is kept as a strict xfail with its priority until the
coordinator decides: a fix makes it pass and the strict mark then fails, which
is the signal to take the mark off. Nothing here is the founder's.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_guarantees import git  # noqa: E402

assert Machine

LANDED = "landed.txt"
WAIVER = {"by": "Sam", "reason": "I read it myself"}


def a_judged_run(machine, repo, verdict=None, blocking=()):
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    if verdict is not None:
        said, _ = routemark.verdict(machine, account["run"], verdict, None, found["tree"], blocking=blocking)
        assert said.returncode == 0, said.stdout + said.stderr
    return account, found


def the_user_commits(repo: Path, name: str, text: str) -> str:
    (repo / name).write_text(text)
    git(repo, "add", "--", name)
    git(repo, "commit", "-q", "-m", "The user landed this while the delegate worked")
    return git(repo, "rev-parse", "HEAD")


# --- R2-1: the continuation a waived catch-up prints does not work --------------


@pytest.mark.xfail(strict=True, reason=(
    "rounds 2-3 Track R2 review, P3 (S3/L2), awaiting the coordinator: "
    "a waived, unreviewed catch-up that conflicts prints a continuation `delegate --after` then refuses"))
def test_a_waived_merge_that_conflicts_after_a_move_prints_a_continuation_that_works(machine):
    """The conflict Problem prints `routemark delegate --after <run>`; for a waived, unreviewed run it is refused.

    MERGE-2 lets the user's named waiver stand in for the review, and the
    catch-up honours it. But `_the_branch_moved` gives DELEG-8's second reason
    only to a `pass`/`pass-with-findings` review, so the exact command the
    Problem hands over ends in "has no review that found anything ... nothing to
    send back to a delegate".
    """
    repo = a_project(machine)
    account, _ = a_judged_run(machine, repo, verdict=None)
    the_user_commits(repo, WHAT_THE_FAKE_DELEGATE_WRITES, "the user wrote it first\n")

    done, _ = routemark.merge(machine, account["run"], waive=WAIVER)
    assert routemark.problem(done), done.stdout + done.stderr
    command = f"routemark delegate --project {account['project']} --after {account['run']}"
    assert command in done.stderr, done.stderr

    carried_on, _ = routemark.delegate(machine, repo, after=account["run"])
    assert carried_on.returncode == 0, (
        "the continuation the merge printed was refused:\n" + carried_on.stdout + carried_on.stderr)


@pytest.mark.xfail(strict=True, reason=(
    "rounds 2-3 Track R2 review, P3 (S3/L2), awaiting the coordinator: "
    "a waived fail review that conflicts after a move is continued from the old start, never told what landed"))
def test_a_waived_failed_review_that_conflicts_after_a_move_is_carried_on_with_what_landed(machine):
    """Same Problem, a `fail` review waived: the printed continuation runs, but never brings the work up to date.

    The merge says "Carry the attempt on to bring its work up to date with what
    landed". The continuation goes as a plain findings continuation from the
    OLD start commit: nothing is brought into the copy, the delegate is not told
    what landed, and its next result conflicts again at the next merge.
    """
    repo = a_project(machine)
    account, _ = a_judged_run(machine, repo, verdict="fail", blocking=["the reviewer disliked it"])
    moved_to = the_user_commits(repo, WHAT_THE_FAKE_DELEGATE_WRITES, "the user wrote it first\n")

    done, _ = routemark.merge(machine, account["run"], waive=WAIVER)
    assert routemark.problem(done), done.stdout + done.stderr
    assert "up to date with what landed" in done.stderr, done.stderr

    carried_on, carried = routemark.delegate(machine, repo, after=account["run"])
    assert carried_on.returncode == 0, carried_on.stdout + carried_on.stderr
    assert carried["start_commit"] == moved_to, (
        "the continuation the merge named to bring the work up to date started from the old commit, "
        f"not from {moved_to}; continued_because={carried.get('continued_because')!r}")


# --- R2-2: a continuation whose delegate did not catch up takes back what landed ----


@pytest.mark.xfail(strict=True, reason=(
    "rounds 2-3 Track R2 review, P3 (S3/L2), awaiting the coordinator: "
    "a moved continuation whose delegate did not rebase is judged against the moved tip as a revert of what landed"))
def test_a_catch_up_continuation_whose_delegate_did_not_rebase_does_not_take_back_what_landed(machine):
    """The moved continuation starts at the moved tip, so a delegate that never rebases is judged as a REVERT.

    `_the_same_copy_or_a_fresh_one` sets the continuation's start_commit to the
    commit the branch moved to, but the chain's copy still holds the old base:
    only `refs/routemark/moved-to` was added. A delegate that does its work and
    does not rebase (a rebase it aborted, a weak model) leaves a tree without
    what landed. That tree is judged against the moved tip, so what landed shows
    as deleted; a `pass` on it merges exactly that, as the branch has not moved
    since, and the user's landed commit is taken back by the next commit.
    Keeping the continuation's start at the old commit would let the merge's own
    catch-up apply the change three ways instead.
    """
    repo = a_project(machine)
    account, _ = a_judged_run(machine, repo, verdict="pass")
    moved_to = the_user_commits(repo, LANDED, "the user's own work\n")

    done, carried = routemark.delegate(machine, repo, after=account["run"])  # the plain fake: no rebase
    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["start_commit"] == moved_to
    judged, found = routemark.judge(machine, carried["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    reviewed, _ = routemark.verdict(machine, carried["run"], "pass", None, found["tree"])
    assert reviewed.returncode == 0, reviewed.stdout + reviewed.stderr

    merged, record = routemark.merge(machine, carried["run"])

    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert (repo / LANDED).is_file(), (
        f"the user's landed {LANDED} was deleted by merging the continuation's result "
        f"(judged changed={found['changed']!r}, merged as {record['commit']})")
