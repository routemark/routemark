"""MERGE-2 and JUDGE-4, as the founder reworded them on 2026-10-08: a check that did not pass is accepted on the merge.

"A merge needs a passed review or the user's explicit, named waiver. A check
that did not exit 0 on the judged result is accepted on the merge, with a
reason, as a finding is (JUDGE-4): until each one is, nothing merges." And
JUDGE-4: "A check that did not exit 0 is accepted the same way, one by one, with
a reason." His two answers of the same day: a check that could not run at all,
which has no exit code, is accepted the same way; and his own waiver of a review
does not cover a check that did not pass. Hidden checks count the same as the
project's own. After the branch has moved, the checks that count are the
combined tree's, which MERGE-1 already requires to pass, so a check that was red
only on the judged tree needs no acceptance there.

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). Like the charter's own merge tests these drive Routemark the way a user
does -- through its command line, on a pretend machine, against the fake
harness -- and nothing here spells a flag, an exit code other than success, a
sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

Each test was run with the mechanism taken out and watched to fail on its own
assertion; `tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import git, the_whole_repository, what_changed_between  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

PASSES = f"test -f {WHAT_THE_FAKE_DELEGATE_WRITES}"
DOES_NOT_PASS = "test -f nobody-wrote-this.txt"
ALSO_DOES_NOT_PASS = "test -f nor-this-one.txt"
LANDED = "landed.txt"

# A check the operating system will not start at all, so it has no exit code: one command line
# longer than any of the machines this suite runs on lets a program be started with (macOS takes
# 1,048,576 bytes for the whole argument list, Linux 131,072 for one argument). Nothing here
# depends on the number: each test that uses it first asserts that the check did not run. It is
# no longer than it has to be, because every command after the judgement carries it in the record.
CANNOT_BE_STARTED = "true # " + "x" * 1_100_000


def a_judged_attempt(machine: Machine, repo: Path, verdict="pass", hidden=None):
    """One run, delegated to the fake harness, judged, and reviewed on the tree that was judged."""
    started, account = routemark.delegate(machine, repo, hidden=hidden)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    if verdict is not None:
        agreed, _ = routemark.verdict(machine, account["run"], verdict, None, found["tree"])
        assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    return account, found


def exit_codes(found: dict) -> list:
    """What every check of a judgement exited with, the project's first and then the hidden ones."""
    return [check["exit_code"] for check in found["checks"] + found["hidden_checks"]]


def nothing_merged(machine: Machine, repo: Path, account: dict, before: dict) -> None:
    now = the_whole_repository(repo)
    assert now == before, "a merge that stopped changed the repository: " + what_changed_between(before, now)
    assert "merge" not in the_record_of(machine, account["run"])


# --- nothing merges past a check that did not pass and was not accepted --------


def test_merge_2_a_passed_review_does_not_merge_past_a_check_that_did_not_pass(machine):
    repo = a_project(machine, checks=[PASSES, DOES_NOT_PASS])
    account, found = a_judged_attempt(machine, repo)
    assert exit_codes(found) == [0, 1], "the second check passed on the judged tree, so this proves nothing"
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert record is None
    nothing_merged(machine, repo, account, before)


def test_merge_2_the_users_waiver_of_the_review_does_not_cover_a_check_that_did_not_pass(machine):
    """His 6 A of 2026-10-08: a waiver is an exception to the review, and to nothing else."""
    repo = a_project(machine, checks=[DOES_NOT_PASS])
    account, found = a_judged_attempt(machine, repo, verdict=None)
    assert exit_codes(found) == [1]
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"], waive={"by": "Sam", "reason": "I read it myself"})

    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert record is None
    nothing_merged(machine, repo, account, before)

    # The control: the same waiver, with the check accepted, merges. A stop that nothing gets past
    # would satisfy everything above.
    done, record = routemark.merge(machine, account["run"], waive={"by": "Sam", "reason": "I read it myself"},
                                   accept_check=[(1, "that file is made by the release, not by this task")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert record["waiver"]["by"] == "Sam"
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]


def test_merge_2_a_check_that_could_not_run_at_all_is_not_merged_past_either(machine):
    """His 5 A of 2026-10-08: a check with no exit code is accepted the same way, not exempt."""
    repo = a_project(machine, checks=[CANNOT_BE_STARTED])
    account, found = a_judged_attempt(machine, repo)
    assert exit_codes(found) == [None], "the check ran after all, so this proves nothing"
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert record is None
    nothing_merged(machine, repo, account, before)

    done, record = routemark.merge(machine, account["run"],
                                   accept_check=[(1, "it cannot be started on this machine; it passes in CI")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]


def test_merge_2_a_hidden_check_that_did_not_pass_counts_the_same_as_the_projects_own(machine):
    """Numbered after the project's own, as the judgement numbers them: one project check, so it is 2."""
    repo = a_project(machine, checks=[PASSES])
    hidden = routemark.hidden_acceptance(machine, [DOES_NOT_PASS])
    account, found = a_judged_attempt(machine, repo, hidden=hidden)
    assert exit_codes(found) == [0, 1], "the hidden check passed on the judged tree, so this proves nothing"
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert record is None
    nothing_merged(machine, repo, account, before)

    done, record = routemark.merge(machine, account["run"],
                                   accept_check=[(2, "the hidden check asked for a file this task never names")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert [entry["check"] for entry in record["accepted_checks"]] == [2]


# --- every one accepted, one by one, with a reason kept on the run -------------


def test_judge_4_every_check_that_did_not_pass_accepted_with_a_reason_merges_and_the_run_keeps_each(machine):
    repo = a_project(machine, checks=[DOES_NOT_PASS, PASSES, ALSO_DOES_NOT_PASS])
    account, found = a_judged_attempt(machine, repo)
    assert exit_codes(found) == [1, 0, 1]
    before = the_whole_repository(repo)

    turned_down, _ = routemark.merge(machine, account["run"],
                                     accept_check=[(1, "that file is made by the release")])
    assert routemark.refused(turned_down) == "MERGE-2", turned_down.stdout + turned_down.stderr
    nothing_merged(machine, repo, account, before)

    done, record = routemark.merge(machine, account["run"], accept_check=[
        (1, "that file is made by the release"), (3, "nor is this one in the task")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert [(entry["check"], entry["command"], entry["reason"]) for entry in record["accepted_checks"]] == [
        (1, DOES_NOT_PASS, "that file is made by the release"),
        (3, ALSO_DOES_NOT_PASS, "nor is this one in the task")], \
        "the merge does not say which checks were accepted, and why"
    assert the_record_of(machine, account["run"])["merge"]["accepted_checks"] == record["accepted_checks"], \
        "the run's record does not keep each accepted check"


# --- after the branch moved, the checks that count are the combined tree's -----


def test_merge_2_after_a_move_a_check_red_only_on_the_judged_tree_needs_no_acceptance(machine):
    """The reading put to the founder on 2026-10-08 and not overruled: MERGE-1 already requires every
    check to pass on the combined tree, so nothing is left to accept."""
    repo = a_project(machine, checks=[f"test -f {LANDED}"])
    account, found = a_judged_attempt(machine, repo)
    assert exit_codes(found) == [1], "the check passed on the judged tree, so this proves nothing"
    (repo / LANDED).write_text("the user's own work\n")
    git(repo, "add", "--", LANDED)
    git(repo, "commit", "-q", "-m", "the user landed work meanwhile")
    onto = git(repo, "rev-parse", "HEAD")

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert record["merged_on_top_of"] == onto
    assert [check["exit_code"] for check in routemark.caught_up(machine, account["run"])["checks"]] == [0]
