"""DELEG-3, and DELEG-8's second reason: attempts side by side, and work brought up to date.

The founder's decision of the console sitting (2026-09-23, question 1: C, with
the checks re-run and the review kept). DELEG-3 now reads "Attempts on a project
run side by side, each in its own private copy", and DELEG-8 ends "A
continuation carries either review findings or a stated reason: stopped by
hand, with the Controller's new instruction; or the branch moved, bring the work
up to date. The reason is a fact on the run."

So a result that passed its review, whose branch has moved since the attempt
started, is carried on with `routemark delegate --after`: Routemark brings the
commit the branch moved to into the private copy with its own git, and tells the
delegate what landed and how to bring its work up to date on top of it. What is
judged next is the delegate's change against where the branch is now.

Driven the way a user does -- through the command line, on a pretend machine,
against the fake harness -- with the command line's shape kept in
`tests/support/routemark_driver.py`. The fake delegate's side of the catch-up is
`fake_harness.brings_its_work_up_to_date`, and it is not from a real run.
"""

from __future__ import annotations

import json
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import git, the_whole_repository, what_changed_between  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

# Built here, so no literal secret-shaped string sits in the repository.
SYNTHETIC_KEY = "sk-" + "q1W2e3R4t5Y6u7I8" * 2

MOVED_TO_REF = "refs/routemark/moved-to"
WITHIN = 60  # the bound on every wait below; nothing asserts how long anything takes

LANDED = "landed.txt"
LANDED_SUBJECT = "The user landed this while the delegate worked"


def within(condition, seconds: float = WITHIN) -> bool:
    ended = time.monotonic() + seconds
    while time.monotonic() < ended:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def a_passed_run(machine: Machine, repo: Path, verdict: str = "pass", findings=(), blocking=()):
    """One run, delegated to the fake harness, judged, and given the Controller's review."""
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, account["run"], verdict, None, found["tree"],
                                findings=findings, blocking=blocking)
    assert said.returncode == 0, said.stdout + said.stderr
    return account, found


def the_user_commits(repo: Path, name: str = LANDED, text: str = "the user's own work\n",
                     subject: str = LANDED_SUBJECT) -> str:
    """The user commits on the branch the attempt started from, while the delegate works."""
    (repo / name).write_text(text)
    git(repo, "add", "--", name)
    git(repo, "commit", "-q", "-m", subject)
    return git(repo, "rev-parse", "HEAD")


def told_at_the_last_launch(machine: Machine, before: int) -> str:
    """What the fake harness read on standard input at its last launch: `task=` is written last."""
    return machine.harness_log()[before:].rsplit("task=", 1)[1]


# --- DELEG-3: side by side ----------------------------------------------------


def test_two_attempts_on_one_project_run_at_the_same_time_and_neither_waits(machine):
    """DELEG-3: "Attempts on a project run side by side, each in its own private copy." """
    repo = a_project(machine)
    hold = machine.tmp / "hold"
    hold.write_text("both attempts keep running while this is here\n")
    fake_harness.takes_its_time(machine, while_this_is_there=hold)
    first, second = routemark.delegating(machine, repo), routemark.delegating(machine, repo)
    try:
        assert first.run_id() != second.run_id()
        launched = within(lambda: machine.harness_log().count("cwd=") == 2)
        where = [line for line in machine.harness_log().splitlines() if line.startswith("cwd=")]
        assert launched, f"the second attempt was not started while the first was running: {where}"
        assert first.is_going() and second.is_going()
        assert len(set(where)) == 2, "the two attempts did not each have a private copy of their own"
    finally:
        hold.unlink(missing_ok=True)
        ended = [first.ended(WITHIN), second.ended(WITHIN)]
    assert ended == [0, 0], first.said() + second.said()
    assert "Waiting" not in first.said() + second.said()


# --- DELEG-8's second reason: the branch moved --------------------------------


def test_a_passed_result_whose_branch_moved_is_carried_on_to_be_brought_up_to_date(machine):
    repo = a_project(machine)
    fake_harness.brings_its_work_up_to_date(machine)
    account, _ = a_passed_run(machine, repo)
    start = account["start_commit"]
    moved_to = the_user_commits(repo)
    before = len(machine.harness_log())

    done, carried = routemark.delegate(machine, repo, after=account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["continued_because"] == {"branch_moved": {"from": start, "to": moved_to}}
    assert the_record_of(machine, carried["run"])["continued_because"] == carried["continued_because"]
    assert carried["start_commit"] == moved_to, "what is judged next is not read against where the branch is"
    assert carried["resumed"] is True, "the same session did not go on in the chain's copy"
    assert git(Path(carried["copy"]), "rev-parse", MOVED_TO_REF) == moved_to, \
        "the commit the branch moved to was not brought into the private copy"
    told = told_at_the_last_launch(machine, before)
    for words in (start, moved_to, LANDED_SUBJECT, LANDED, MOVED_TO_REF, "The task, for reference"):
        assert words in told, f"{words!r} is not in what the delegate was told:\n{told}"
    assert told.index(moved_to) < told.index(LANDED_SUBJECT) < told.index(MOVED_TO_REF) \
        < told.index("The task, for reference"), told

    judged, again = routemark.judge(machine, carried["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert again["changed"] == [WHAT_THE_FAKE_DELEGATE_WRITES], \
        "the result judged next is not the delegate's change on top of what landed"
    reviewed, _ = routemark.verdict(machine, carried["run"], "pass", None, again["tree"])
    assert reviewed.returncode == 0, reviewed.stdout + reviewed.stderr
    merged, record = routemark.merge(machine, carried["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert git(repo, "rev-parse", record["commit"] + "^") == moved_to
    assert (repo / LANDED).read_text() == "the user's own work\n"
    assert (repo / WHAT_THE_FAKE_DELEGATE_WRITES).is_file()


def test_the_delegate_is_given_the_command_that_finishes_a_rebase_with_no_editor():
    """A real run (2026-09-24, run 20260924T013743-c1d64d): inside the harness a bare
    `git rebase --continue` failed ("Terminal is dumb, but EDITOR unset"), because the
    harness is started without the Controller's GIT_* and there is no EDITOR. The
    sentence about resolving a conflict gives the form that asks for no editor."""
    from routemark import delegate
    given = delegate.catch_up_prompt(
        {"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""},
        {"from": "a" * 40, "to": "b" * 40},
        {"commits": ["bbbbbbb " + LANDED_SUBJECT], "more_commits": 0, "paths": [LANDED], "more_paths": 0},
        "refs/heads/main", fresh=False)
    resolving = next(sentence for sentence in given.split(". ") if "Resolve any conflict" in sentence)
    assert "git -c core.editor=true rebase --continue" in resolving, given


def test_where_the_chains_copy_is_gone_a_fresh_one_starts_with_the_judged_result_and_is_brought_up_to_date(machine):
    """DELEG-8 (the founder, 2026-10-07), where the branch moved as well. The fresh copy is given the
    state the chain's own copy would be in: the judged result's files on the commit the attempt
    started from, and the commit the branch moved to brought in beside it. Laid over where the branch
    is now, the result's whole files would take back what landed in them."""
    repo = a_project(machine)
    fake_harness.writes_its_one_line_into(machine, "first.txt")
    account, _ = a_passed_run(machine, repo)
    start = account["start_commit"]
    moved_to = the_user_commits(repo)
    shutil.rmtree(account["copy"])
    fake_harness.writes_its_one_line_into(machine, "second.txt")
    fake_harness.brings_its_work_up_to_date(machine)
    before = len(machine.harness_log())

    done, carried = routemark.delegate(machine, repo, after=account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["resumed"] is False
    assert carried["continued_because"] == {"branch_moved": {"from": start, "to": moved_to}}
    assert carried["start_commit"] == moved_to, "what is judged next is not read against where the branch is"
    assert git(Path(carried["copy"]), "rev-parse", MOVED_TO_REF) == moved_to, \
        "the commit the branch moved to was not brought into the fresh copy"
    run = account["run"]
    for line in (f"A fresh private copy of the commit run {run} started from, because the private copy run {run} "
                 "worked in is no longer there. It starts with the files of that run's judged result in it, as "
                 "the last attempt left them. A fresh attempt costs more: the delegate is given what landed and "
                 "what the last attempt changed, and pays again to learn the rest of the task.",
                 f"The branch run {run} started from moved to {moved_to} while it was worked on. That commit is "
                 f"brought into the fresh private copy as {MOVED_TO_REF}, for the delegate to bring its work up "
                 "to date on."):
        assert line in done.stderr, done.stderr
    told = told_at_the_last_launch(machine, before)
    for words in (start, moved_to, LANDED_SUBJECT, LANDED, f"{moved_to} is in this copy as {MOVED_TO_REF}",
                  "What your last attempt changed, which this copy starts with:\n- first.txt",
                  "The task, for reference"):
        assert words in told, f"{words!r} is not in what the delegate was told:\n{told}"
    assert "Do that work again" not in told, "a delegate whose copy holds the work was told to do it again"

    # The delegate did what it was told, in the copy it was given: its first attempt's work, which it
    # never wrote in this copy, is brought up to date with the rest.
    judged, again = routemark.judge(machine, carried["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert again["changed"] == ["first.txt", "second.txt"], \
        "the result judged next is not both attempts' work on top of what landed"
    reviewed, _ = routemark.verdict(machine, carried["run"], "pass", None, again["tree"])
    assert reviewed.returncode == 0, reviewed.stdout + reviewed.stderr
    merged, record = routemark.merge(machine, carried["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert git(repo, "rev-parse", record["commit"] + "^") == moved_to
    assert (repo / LANDED).read_text() == "the user's own work\n"
    assert (repo / "first.txt").is_file() and (repo / "second.txt").is_file()


def test_a_fresh_copy_whose_delegate_does_not_bring_its_work_up_to_date_is_told_what_it_takes_back(machine):
    """The same as for the chain's own copy: the fresh copy stands on the commit the attempt started
    from, so a delegate that leaves it there takes back what landed, and `judge` names every path."""
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    the_user_commits(repo)
    shutil.rmtree(account["copy"])

    done, carried = routemark.delegate(machine, repo, after=account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    judged, again = routemark.judge(machine, carried["run"])

    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert again["takes_back"] == [LANDED], again.get("takes_back")


def test_where_neither_the_copy_nor_the_judged_result_is_left_a_fresh_one_is_made_from_where_the_branch_is_now(
        machine):
    """As it always was for a fresh copy with nothing to start it with: here the chain's copy is gone
    and so is the judged result, out of Routemark's own store for the run."""
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    moved_to = the_user_commits(repo)
    shutil.rmtree(account["copy"])
    shutil.rmtree(Path(routemark.working_area_of(machine, account["run"])["store"]))
    before = len(machine.harness_log())

    done, carried = routemark.delegate(machine, repo, after=account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["resumed"] is False
    assert carried["start_commit"] == moved_to
    assert carried["continued_because"]["branch_moved"]["to"] == moved_to
    assert git(Path(carried["copy"]), "rev-parse", "HEAD") == moved_to, \
        "the fresh copy was not made from where the branch is now"
    told = told_at_the_last_launch(machine, before)
    assert LANDED_SUBJECT in told and moved_to in told
    assert WHAT_THE_FAKE_DELEGATE_WRITES in told, "a fresh copy was not told what the last attempt changed"
    assert "which this copy does not have:" in told
    assert MOVED_TO_REF not in told, "a copy made from the moved branch has nothing to bring up to date onto"


def test_an_instruction_can_go_with_a_moved_branch_and_is_given_after_how_to_catch_up(machine):
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    moved_to = the_user_commits(repo)
    before = len(machine.harness_log())
    instruction = "Keep the greeting in delegate-output.txt and nowhere else."

    done, carried = routemark.delegate(machine, repo, after=account["run"], instruction=instruction)

    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["continued_because"] == {
        "branch_moved": {"from": account["start_commit"], "to": moved_to}, "instruction": instruction}
    told = told_at_the_last_launch(machine, before)
    assert told.index(MOVED_TO_REF) < told.index(instruction) < told.index("The task, for reference")


def test_a_passed_review_with_findings_sends_them_after_how_to_catch_up(machine):
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo, verdict="pass-with-findings",
                              findings=["the greeting has no full stop"])
    moved_to = the_user_commits(repo)
    before = len(machine.harness_log())

    done, carried = routemark.delegate(machine, repo, after=account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["continued_because"] == {
        "branch_moved": {"from": account["start_commit"], "to": moved_to},
        "review": {"verdict": "pass-with-findings"}}
    told = told_at_the_last_launch(machine, before)
    assert told.index(MOVED_TO_REF) < told.index("the greeting has no full stop") \
        < told.index("The task, for reference")


def test_a_run_whose_review_failed_is_carried_on_with_its_findings_as_before(machine):
    """A `fail` review does not let the result merge, so the branch moving is not its reason."""
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo, verdict="fail", blocking=["it is wrong"])
    the_user_commits(repo)

    done, carried = routemark.delegate(machine, repo, after=account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert "continued_because" not in carried
    assert carried["start_commit"] == account["start_commit"]


def test_a_passed_result_whose_branch_has_not_moved_has_nothing_to_carry_on(machine):
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    runs = sorted(path.name for path in (machine.state / "runs").iterdir())

    done, carried = routemark.delegate(machine, repo, after=account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert carried is None
    assert sorted(path.name for path in (machine.state / "runs").iterdir()) == runs, \
        "a continuation with no reason left a record behind"


def test_what_landed_is_told_through_the_credential_remover(machine):
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    the_user_commits(repo, name=f"{SYNTHETIC_KEY}.txt", subject=f"Rotate the key {SYNTHETIC_KEY}")
    before = len(machine.harness_log())

    done, carried = routemark.delegate(machine, repo, after=account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    told = told_at_the_last_launch(machine, before)
    assert "Rotate the key" in told, "what landed was not told at all"
    assert SYNTHETIC_KEY not in told
    assert SYNTHETIC_KEY not in json.dumps(the_record_of(machine, carried["run"]))


@pytest.mark.parametrize("where", [".git/objects/pack", ".git/refs"])
def test_nothing_is_brought_into_the_copy_through_a_link_left_in_its_git_directory(machine, where):
    """SAFE-5: when Routemark writes into a delegate's copy, nothing in that copy redirects it."""
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    the_user_commits(repo)
    outside = machine.tmp / "outside-the-copy"
    outside.mkdir()
    planted = Path(account["copy"]) / where
    shutil.rmtree(planted)
    planted.symlink_to(outside, target_is_directory=True)

    done, _ = routemark.delegate(machine, repo, after=account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert list(outside.iterdir()) == [], "something was written through the link"
    assert "resumed_as" not in the_record_of(machine, account["run"]), \
        "the earlier run was told it had been carried on by an attempt that never started"


def test_the_check_under_the_lock_sees_a_branch_that_went_back(machine):
    """Read again under the earlier run's lock: a branch moved back to the start is no reason."""
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    start = account["start_commit"]
    the_user_commits(repo)
    lock = machine.state / "work" / f"{account['run']}.lock"
    held = threading.Event()
    release = threading.Event()

    def hold_the_lock():
        import fcntl
        with open(lock, "w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            held.set()
            release.wait(WITHIN)

    holder = threading.Thread(target=hold_the_lock)
    holder.start()
    assert held.wait(WITHIN)
    going = routemark.delegating(machine, repo, after=account["run"])
    try:
        assert within(lambda: "Waiting" in going.said()), going.said()
        git(repo, "reset", "-q", "--hard", start)
    finally:
        release.set()
        holder.join(WITHIN)
    assert going.ended(WITHIN) == routemark.PROBLEM, going.said()
    assert "resumed_as" not in the_record_of(machine, account["run"])


# --- a merge that cannot catch up names the continuation, and it is taken -------


def test_a_merge_that_conflicts_after_a_move_names_the_continuation_and_the_command_is_taken(machine):
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    moved_to = the_user_commits(repo, name=WHAT_THE_FAKE_DELEGATE_WRITES, text="the user wrote it first\n")
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    command = f"routemark delegate --project {account['project']} --after {account['run']}"
    assert command in done.stderr, done.stderr
    now = the_whole_repository(repo)
    assert now == before, "a merge that conflicted changed the repository: " + what_changed_between(before, now)
    assert "merge" not in the_record_of(machine, account["run"])

    carried_on, carried = routemark.delegate(machine, repo, after=account["run"])
    assert carried_on.returncode == 0, carried_on.stdout + carried_on.stderr
    assert carried["continued_because"]["branch_moved"] == {"from": account["start_commit"], "to": moved_to}


def test_a_merge_that_conflicts_after_a_move_says_the_same_without_its_session_after_the_continuation(machine):
    """DELEG-8 and MEAS-9 (his A of 2026-10-13): the continuation is followed by the same command with
    `--new-session`, beside the size the session stands at."""
    from test_meas_9_at_a_runs_end import without_its_session

    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    the_user_commits(repo, name=WHAT_THE_FAKE_DELEGATE_WRITES, text="the user wrote it first\n")
    done, _ = routemark.merge(machine, account["run"])
    assert routemark.problem(done), done.stdout + done.stderr
    kept = the_record_of(machine, account["run"])
    size = kept["last_step"]["input"] + kept["last_step"]["cache_read"]
    command = f"routemark delegate --project {account['project']} --after {account['run']}"
    said = " ".join(done.stderr.split())
    assert f"`{command}`. {without_its_session(command, size)} Then judge, review and merge" in said, said


def test_what_a_merge_on_top_of_a_moved_branch_prints(machine):
    """What the user reads: where the branch had moved to, the judged tree, and the tree that merged."""
    repo = a_project(machine)
    account, found = a_passed_run(machine, repo)
    moved_to = the_user_commits(repo)

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    said = done.stdout + done.stderr
    for fact in (moved_to, found["tree"], record["tree"], record["commit"]):
        assert fact in said, f"{fact} was not said:\n{said}"


def test_the_combined_tree_is_never_called_judged_when_it_merges(machine):
    """R2-O2: the tree a caught-up merge lands was caught up and checked, never judged."""
    repo = a_project(machine)
    account, found = a_passed_run(machine, repo)
    moved_to = the_user_commits(repo)

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert record["tree"] != found["tree"]
    said = done.stdout + done.stderr
    assert f"{record['tree']}, judged for run" not in said, said
    assert f"Merging the tree {record['tree']} (the judged change applied on top of {moved_to})" in said, said


# --- what a result that was not brought up to date takes back (round 2 review, R2-2) ----------
#
# A "branch moved" continuation starts at the tip the branch moved to, while the chain's copy is
# still on the old start with only the moved-to ref added. A delegate that does not rebase (the
# fake's ordinary mode) hands back a result that, judged against the new tip, takes back what
# landed. The review is the gate: judge names every such path as a finding for the reviewer and
# merge says it again, and nothing is refused.


def test_judge_names_what_a_result_that_was_not_brought_up_to_date_takes_back(machine):
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    start = account["start_commit"]
    the_user_commits(repo)
    done, carried = routemark.delegate(machine, repo, after=account["run"])
    assert done.returncode == 0, done.stdout + done.stderr

    judged, found = routemark.judge(machine, carried["run"])

    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert found["takes_back"] == [LANDED], found
    said = routemark.judge_said(machine, carried["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    assert (f"This result takes back 1 path that landed on the branch since this attempt first started "
            f"({LANDED}: back to how it was at {start[:7]}).") in said.stdout, said.stdout
    assert "That is a finding for the reviewer, not a refusal." in said.stdout
    assert the_record_of(machine, carried["run"])["judgement"]["takes_back"] == [LANDED]


def test_merge_says_again_what_it_takes_back_and_lands_it_all_the_same(machine):
    repo = a_project(machine)
    account, _ = a_passed_run(machine, repo)
    the_user_commits(repo)
    _, carried = routemark.delegate(machine, repo, after=account["run"])
    _, found = routemark.judge(machine, carried["run"])
    reviewed, _ = routemark.verdict(machine, carried["run"], "pass", None, found["tree"])
    assert reviewed.returncode == 0, reviewed.stdout + reviewed.stderr

    merged, record = routemark.merge(machine, carried["run"])

    assert merged.returncode == 0, merged.stdout + merged.stderr  # the review is the gate, not this
    assert f"takes back 1 path that landed on the branch" in merged.stderr, merged.stderr
    assert LANDED in merged.stderr.split("takes back", 1)[1]
    assert merged.stderr.index("takes back") < merged.stderr.index(f"merged as {record['commit']}")


def test_a_continuation_whose_delegate_brought_its_work_up_to_date_takes_nothing_back(machine):
    repo = a_project(machine)
    fake_harness.brings_its_work_up_to_date(machine)
    account, _ = a_passed_run(machine, repo)
    the_user_commits(repo)
    _, carried = routemark.delegate(machine, repo, after=account["run"])

    said = routemark.judge_said(machine, carried["run"])
    judged, found = routemark.judge(machine, carried["run"])

    assert said.returncode == 0 and judged.returncode == 0, said.stdout + judged.stderr
    assert found["takes_back"] == []
    assert "takes back" not in said.stdout + said.stderr + judged.stderr


def test_a_run_that_is_not_a_branch_moved_continuation_says_nothing_of_taking_back(machine):
    repo = a_project(machine)
    account, found = a_passed_run(machine, repo)
    assert "takes_back" not in found
    assert "takes back" not in routemark.judge_said(machine, account["run"]).stdout


def test_what_is_taken_back_is_read_exactly_from_the_three_trees():
    from routemark import judge
    one, two, three = ("100644", "1" * 40), ("100644", "2" * 40), ("100644", "3" * 40)
    at_start = {b"changed.txt": one, b"deleted.txt": one, b"kept.txt": one, b"redone.txt": one}
    moved_to = {b"changed.txt": two, b"added.txt": two, b"kept.txt": one, b"redone.txt": two}
    judged = {b"changed.txt": one,      # back to the start's version: taken back
              b"deleted.txt": one,      # what landed deleted it, and it is back: taken back
              # added.txt is absent, as it was at the start: taken back
              b"kept.txt": three,       # nothing landed here: the delegate's own change
              b"redone.txt": three}     # landed, then changed again: not the start's, not taken back
    assert judge.taken_back(at_start, moved_to, judged) == ["added.txt", "changed.txt", "deleted.txt"]
    assert judge.taken_back(at_start, moved_to, moved_to) == []


def test_a_run_carried_on_because_its_branch_moved_is_given_the_harness_paragraph(machine):
    """Review of F36: `catch_up_prompt` took the adapter untested; a continuation after a move must be
    told the harness's rule like a first attempt."""
    from routemark import delegate
    from routemark.harnesses import opencode
    repo = a_project(machine)
    fake_harness.brings_its_work_up_to_date(machine)
    account, _ = a_passed_run(machine, repo)
    the_user_commits(repo)
    before = len(machine.harness_log())
    done, _ = routemark.delegate(machine, repo, after=account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    told = told_at_the_last_launch(machine, before)
    said, asking = opencode.told_to_the_delegate(), delegate.ASKING
    reference = told.split("The task, for reference")[1]
    assert said in reference and reference.index(said) < reference.index(asking), reference[:400]
