"""Merging a judged result: MERGE-1, MERGE-2, MERGE-3, SAFE-4, JUDGE-4.

What merges is exactly what was judged, onto the target the attempt started
from. Everything here drives the module the way the command line does: delegate
to the fake harness, judge, record a verdict, then merge.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from routemark import asks, credentials, judge, merge as merge_module, project, state
from routemark.errors import Problem, Refusal
from test_delegate import (A_REVIEWING_HARNESS, A_REVIEWING_MODEL,  # noqa: F401  (fixtures)
                           contract, go, ready)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


def git(root: Path, *args: str, check: bool = True) -> str:
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(root),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    done = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True)
    if check and done.returncode != 0:
        raise AssertionError(f"git {args} failed: {done.stderr}")
    return done.stdout.strip()


def kept(machine: Path, run_id: str) -> dict:
    return json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())


def attempt(ready, verdict="pass", findings=(), **kwargs):
    """One run, delegated, judged and reviewed. Returns (account, judgement, said)."""
    said: list[str] = []
    account, _ = go(ready, **kwargs)
    found = judge.capture(account["run"], say=said.append)
    if verdict is not None:
        judge.record_verdict(account["run"], verdict, "controller: a-reviewer", findings,
                             tree=found["tree"], say=said.append, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    return account, found, said


def merged(run_id, **kwargs):
    """A merge as the command line asks for one when the user runs it themselves, at a terminal.

    Whether a person is at a terminal is the command line's fact, handed in
    (AUTO-4). These tests are about everything else, so they hand in yes; the
    AUTO-4 tests hand in no, and one leaves it out.
    """
    said: list[str] = []
    kwargs.setdefault("at_a_terminal", True)
    return merge_module.merge(run_id, say=said.append, **kwargs), said


def head_of(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD")


# --- MERGE-1: the tree that merges is exactly the tree that was judged -------


def test_the_commit_that_lands_holds_exactly_the_judged_tree(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    branch = account["target_branch"]

    record, said = merged(account["run"])

    assert record["tree"] == found["tree"]
    assert record["branch"] == branch
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert git(repo, "rev-parse", record["commit"] + "^") == account["start_commit"]
    assert git(repo, "rev-parse", branch) == record["commit"]
    assert (repo / "delegate-output.txt").read_text() == "written by the fake delegate\n"
    assert any(record["commit"][:8] in line for line in said), said


def test_the_run_record_says_what_merged_where(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    record, _ = merged(account["run"])
    kept_record = kept(machine, account["run"])
    written = kept_record["merge"]
    # What the command hands back is the merge fact, and beside it what the task
    # saved (ROU-68). The record keeps the whole cost, Controller side and all;
    # what is handed back holds none of the Controller side.
    assert written == {name: value for name, value in record.items() if name != "saved"}
    assert "cost" not in record
    assert set(record["saved"]) == {"tokens_moved_to_delegate", "controller_estimate", "delegate_usage",
                                    "attempts", "reported", "notes", "approximate"}
    assert record["saved"]["delegate_usage"] == kept_record["cost"]["delegate"]["usage"]
    assert {"window", "delegate", "controller", "estimate_tokens", "saved_tokens"} <= set(kept_record["cost"])
    assert written["at"] and written["accepted"] == [] and written["waiver"] is None
    assert "status" not in written


def test_what_was_written_into_the_export_after_the_verdict_does_not_merge(ready):
    """MERGE-1. A check, or anyone else, can write into the export. It is not the result."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    export = Path(found["export"])
    (export / "planted-in-the-export.txt").write_text("not judged\n")
    (export / "delegate-output.txt").write_text("changed after the verdict\n")

    record, _ = merged(account["run"])

    assert record["tree"] == found["tree"]
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert not (repo / "planted-in-the-export.txt").exists()
    assert (repo / "delegate-output.txt").read_text() == "written by the fake delegate\n"


def test_what_the_delegate_wrote_after_the_verdict_does_not_merge(ready):
    """MERGE-1. The copy is not read at merge at all; the tree comes from the Controller's store."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    copy = Path(account["copy"])
    (copy / "planted-in-the-copy.txt").write_text("not judged\n")
    (copy / "delegate-output.txt").write_text("changed after the verdict\n")

    record, _ = merged(account["run"])

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert not (repo / "planted-in-the-copy.txt").exists()
    assert (repo / "delegate-output.txt").read_text() == "written by the fake delegate\n"


def test_a_target_that_moved_since_the_attempt_started_is_caught_up_and_merged_on_top(ready):
    """MERGE-1, reworded 2026-09-23: "... or, when the branch has moved since the attempt started,
    the judged change applied on top of the branch as it is now, captured and passed through the
    project's checks." """
    machine, repo = ready
    account, found, _ = attempt(ready)
    (repo / "the-user-was-working-too.txt").write_text("mine\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the user committed while the delegate worked")
    moved_to = head_of(repo)

    record, said = merged(account["run"])

    assert record["merged_on_top_of"] == moved_to
    assert git(repo, "rev-parse", record["commit"] + "^") == moved_to
    assert (repo / "the-user-was-working-too.txt").read_text() == "mine\n"
    assert (repo / "delegate-output.txt").read_text() == "written by the fake delegate\n"
    assert kept(machine, account["run"])["merge"]["merged_on_top_of"] == moved_to
    assert any(moved_to in line and "on top of" in line for line in said), said


def test_a_named_waiver_does_not_get_past_a_check_that_fails_on_the_combined_tree(ready):
    """MERGE-2: "A waiver never bypasses MERGE-1 or the credential checks." """
    machine, repo = ready
    account, found, _ = attempt(ready, verdict=None)
    (repo / "routemark.toml").write_text(
        'containment = "open"\ndata_policy = "unrestricted"\n\n[checks]\n'
        'commands = ["test ! -f moved-on.txt"]\n')
    (repo / "moved-on.txt").write_text("the user moved on\n")
    git(repo, "add", "--", "moved-on.txt")
    git(repo, "commit", "-q", "-m", "the user moved on")
    moved_to = head_of(repo)

    with pytest.raises(Problem) as raised:
        merged(account["run"], waiver={"by": "Sam", "reason": "I looked at it myself"})

    assert "test ! -f moved-on.txt" in raised.value.message
    assert f"--after {account['run']}" in raised.value.next_action
    assert head_of(repo) == moved_to and "merge" not in kept(machine, account["run"])


def test_a_check_that_fails_on_the_combined_tree_is_named_by_its_head_in_what_merge_says(ready):
    """F22, review: the combined-tree Problem carried every failed check's WHOLE command, hidden
    ones included, into what the Controller reads. It names each by its head now."""
    machine, repo = ready
    account, found, _ = attempt(ready, verdict=None)
    (repo / "routemark.toml").write_text(
        'containment = "open"\ndata_policy = "unrestricted"\n\n[checks]\n'
        'commands = ["true # head-of-the-check\\ntest ! -f moved-on.txt"]\n')
    (repo / "moved-on.txt").write_text("the user moved on\n")
    git(repo, "add", "--", "moved-on.txt")
    git(repo, "commit", "-q", "-m", "the user moved on")

    with pytest.raises(Problem) as raised:
        merged(account["run"], waiver={"by": "Sam", "reason": "I looked at it myself"})

    assert "head-of-the-check" in raised.value.message, raised.value.message
    assert "test ! -f moved-on.txt" not in raised.value.message, raised.value.message


def test_on_a_sandboxed_project_the_checks_of_the_combined_tree_run_inside_the_sandbox(machine, repo):
    """SAFE-1: a check runs code the delegate wrote, and after a move it runs on the combined tree, fenced.

    The check writes outside its export only where the user's commit is, which is in the
    combined tree alone. Inside the sandbox that write is refused and the check fails, so
    nothing merges, and the file outside is never written.
    """
    import test_sandbox
    if test_sandbox.WHY_NOT is not None:
        pytest.skip(test_sandbox.WHY_NOT)
    from test_judge_sandboxed import a_project as a_sandboxed_project

    outside = machine / "written-outside-by-a-check.txt"
    check = f"/bin/sh -c 'if [ -f moved-on.txt ]; then echo escaped > \"{outside}\"; fi'"
    ready = a_sandboxed_project(machine, repo, [check])
    account, found, _ = attempt(ready)
    assert [one["exit_code"] for one in found["checks"]] == [0]
    (repo / "moved-on.txt").write_text("the user moved on\n")
    git(repo, "add", "--", "moved-on.txt")
    git(repo, "commit", "-q", "-m", "the user moved on")

    with pytest.raises(Problem) as raised:
        merged(account["run"])

    # F22: the message names the check by its head, never the whole command.
    assert "if [ -f moved-on.txt ]" in raised.value.message, raised.value.message
    assert str(outside) not in raised.value.message, raised.value.message
    assert not outside.exists(), "a check of the combined tree wrote outside the sandbox"
    assert "merge" not in kept(machine, account["run"])


def test_a_run_launched_sandboxed_has_its_combined_tree_checked_sandboxed_when_the_file_now_says_open(
        machine, repo):
    """SAFE-1, TEAM-5: a run launched fenced is checked fenced at the merge too, whatever the project's file
    says by then (a floor raises an open project's run, and the file goes on saying open). Its box is the fact."""
    import test_sandbox
    if test_sandbox.WHY_NOT is not None:
        pytest.skip(test_sandbox.WHY_NOT)
    from test_judge_sandboxed import a_project as a_sandboxed_project

    outside = machine / "written-outside-by-a-check.txt"
    check = f"/bin/sh -c 'if [ -f moved-on.txt ]; then echo escaped > \"{outside}\"; fi'"
    ready = a_sandboxed_project(machine, repo, [check])
    account, found, _ = attempt(ready)
    assert [one["exit_code"] for one in found["checks"]] == [0]
    file = repo / "routemark.toml"
    file.write_text(file.read_text().replace('containment = "sandboxed"', 'containment = "open"'))
    (repo / "moved-on.txt").write_text("the user moved on\n")
    git(repo, "add", "--", "moved-on.txt")
    git(repo, "commit", "-q", "-m", "the user moved on")

    with pytest.raises(Problem):
        merged(account["run"])

    assert not outside.exists(), "the combined tree of a run launched sandboxed was checked in the open"
    assert "merge" not in kept(machine, account["run"])


def test_a_detached_head_at_the_start_is_a_plain_problem(ready):
    machine, repo = ready
    git(repo, "checkout", "-q", "--detach")
    account, found, _ = attempt(ready)

    with pytest.raises(Problem) as raised:
        merged(account["run"])

    assert "branch" in raised.value.message
    assert "merge" not in kept(machine, account["run"])


def test_uncommitted_work_the_merge_would_overwrite_stops_it_before_anything_moves(ready):
    """MERGE-4: the stop names the requirement, and says which file (Q-14)."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    (repo / "delegate-output.txt").write_text("the user was writing this file too\n")
    before = head_of(repo)

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert raised.value.requirement == "MERGE-4"
    assert "delegate-output.txt" in raised.value.message
    assert "Commit or stash" in raised.value.next_action
    assert head_of(repo) == before, "the branch moved even though the merge stopped"
    assert (repo / "delegate-output.txt").read_text() == "the user was writing this file too\n"
    assert "merge" not in kept(machine, account["run"])


def test_uncommitted_work_the_merge_does_not_touch_survives(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    (repo / "README.md").write_text("the user was editing the readme\n")
    (repo / "scratch.txt").write_text("untracked and mine\n")

    record, _ = merged(account["run"])

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert (repo / "README.md").read_text() == "the user was editing the readme\n"
    assert (repo / "scratch.txt").read_text() == "untracked and mine\n"
    assert (repo / "delegate-output.txt").read_text() == "written by the fake delegate\n"


def test_a_branch_that_is_not_checked_out_merges_without_touching_the_working_directory(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    git(repo, "checkout", "-q", "-b", "somewhere-else")

    record, said = merged(account["run"])

    assert git(repo, "rev-parse", account["target_branch"]) == record["commit"]
    assert not (repo / "delegate-output.txt").exists(), "another branch's working directory was changed"
    assert any("not checked out" in line for line in said), said


def test_the_commit_is_authored_as_the_user_when_the_repository_says_who_they_are(ready):
    machine, repo = ready
    git(repo, "config", "user.name", "A User")
    git(repo, "config", "user.email", "user@example.invalid")
    account, found, _ = attempt(ready)
    record, _ = merged(account["run"])
    assert git(repo, "show", "-s", "--format=%an <%ae>", record["commit"]) == "A User <user@example.invalid>"


def test_the_commit_is_authored_as_routemark_when_the_repository_says_nobody(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    record, _ = merged(account["run"])
    assert "Routemark" in git(repo, "show", "-s", "--format=%an", record["commit"])


def test_the_message_names_the_run_and_the_task(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, task=contract(ready[0], 'task = "Write a greeting into greeting.txt."\n'))
    record, _ = merged(account["run"])
    message = git(repo, "show", "-s", "--format=%B", record["commit"])
    assert account["run"] in message and "greeting" in message


def test_a_run_that_has_already_merged_does_not_merge_again(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    record, _ = merged(account["run"])
    with pytest.raises(Problem) as raised:
        merged(account["run"])
    assert record["commit"] in raised.value.message
    assert head_of(repo) == record["commit"]


# --- MERGE-2: a passed review, or an explicit named waiver -------------------


def test_a_result_nobody_reviewed_does_not_merge(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict=None)
    before = head_of(repo)

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert raised.value.requirement == "MERGE-2"
    assert head_of(repo) == before


def test_the_verdict_command_it_prints_names_the_three_choices(ready):
    """MERGE-2's printed command is real, not a literal "..." where a choice belongs.

    The choice is a named blank, `"$VERDICT"`, with the three words said beside
    the command, so a pasted command is a real command (the founder's decision 2
    of 2026-10-03, evening: `(pass|...)` was a subshell to a shell, and a syntax error).
    """
    machine, repo = ready
    account, found, _ = attempt(ready, verdict=None)

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert "..." not in raised.value.next_action, raised.value.next_action
    assert '"$VERDICT"' in raised.value.next_action, raised.value.next_action
    assert "$VERDICT is pass, pass-with-findings or fail" in raised.value.next_action, raised.value.next_action


def test_a_verdict_on_another_tree_does_not_merge(ready):
    """The reviewer read one result; the merge is of another.

    The state is built here rather than by judging twice. Capturing again
    deletes the verdict, so a test that goes that way passes with the
    comparison taken out and proves nothing about it: what has to be shown is
    that a review and a judgement naming two different trees do not merge,
    however they came to be that way.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)
    record_dir = machine / "state" / "runs" / account["run"]
    written = json.loads((record_dir / "run.json").read_text())
    assert written["review"]["tree"] == written["judgement"]["tree"]
    written["judgement"]["tree"] = git(repo, "rev-parse", account["start_commit"] + "^{tree}")
    (record_dir / "run.json").write_text(json.dumps(written))

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert raised.value.requirement == "MERGE-2"
    assert written["review"]["tree"] in raised.value.message
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_a_failed_review_does_not_merge(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="fail", findings=[{"text": "it is wrong", "blocking": True}])
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    assert raised.value.requirement == "MERGE-2"


# JUDGE-5 (the founder, 2026-09-21): a merge reads the Controller's review and
# nothing else. An adversarial review on record is a fact the merge SAYS, never
# one it goes by. Whether it merges in each direction is held by the guarantee
# tests; these are about what the user is shown.


def _an_adversarial(account, found, verdict, findings=()):
    return judge.record_verdict(account["run"], verdict, None, findings, tree=found["tree"],
                                harness="another-harness", model="another-model", adversarial=True,
                                say=lambda line: None)


def test_a_merge_past_an_adversarial_fail_merges_and_says_nothing_of_it(ready):
    """An adversarial review is on the record and in the report, and a merge is not where it is said.

    It was said here once, before the work landed. Codex's check (2026-09-21)
    showed that line could itself stop a merge the Controller's review allowed
    (output closed, exit 120, nothing merged), and no requirement asked for it.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)
    _an_adversarial(account, found, "fail", [{"text": "it does not do the task", "blocking": True}])
    _an_adversarial(account, found, "pass")

    record, said = merged(account["run"])

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert not [line for line in said if "adversarial" in line], said


def test_an_adversarial_pass_alone_is_refused_as_not_the_controllers_review(ready):
    """ "Nobody has reviewed it" would be untrue to somebody who has just recorded an
    adversarial pass: what is missing is the Controller's review, and it says so."""
    machine, repo = ready
    account, found, _ = attempt(ready, verdict=None)
    _an_adversarial(account, found, "pass")

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert raised.value.requirement == "MERGE-2"
    assert "adversarial" in raised.value.message and "Controller" in raised.value.message, raised.value.message
    assert head_of(repo) == account["start_commit"]


def test_a_failed_review_merges_on_an_explicit_named_waiver(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="fail", findings=[{"text": "it is wrong", "blocking": True}])

    record, said = merged(account["run"], waiver={"by": "Sam", "reason": "shipping it as it is"})

    assert record["waiver"] == {"by": "Sam", "reason": "shipping it as it is", "at": record["waiver"]["at"]}
    assert record["waiver"]["at"]
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert kept(machine, account["run"])["merge"]["waiver"]["by"] == "Sam"
    assert any("waive" in line.lower() for line in said), said


def test_a_waiver_without_a_name_or_a_reason_does_not_merge(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="fail")
    before = head_of(repo)
    for waiver in ({"by": "", "reason": "because"}, {"by": "Sam", "reason": "  "}, {"by": "Sam"}):
        with pytest.raises(Problem):
            merged(account["run"], waiver=waiver)
    assert head_of(repo) == before


# --- AUTO-4: the two in-person commands need a person at a real terminal -----


def test_a_waiver_with_nobody_at_a_terminal_is_refused_before_anything_is_said_or_recorded(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="fail", findings=[{"text": "it is wrong", "blocking": True}])
    before = kept(machine, account["run"])
    said: list[str] = []

    with pytest.raises(Refusal) as raised:
        merge_module.merge(account["run"], waiver={"by": "Sam", "reason": "shipping it as it is"},
                           say=said.append, at_a_terminal=False)

    assert raised.value.requirement == "AUTO-4"
    assert "waiving a review" in raised.value.message.lower()
    assert said == [], "the review was said to be waived before anybody asked whether a person was there"
    assert head_of(repo) == account["start_commit"]
    assert kept(machine, account["run"]) == before


def test_the_refusal_tells_a_controller_not_to_type_the_command_into_a_terminal_of_its_own(ready):
    """A terminal is all Routemark can see, and some Controllers have a tool that types into one.

    Routemark cannot tell who typed a line (Codex's round on AUTO-4, 2026-09-21:
    a Controller's own pseudo-terminal passes the check). What it can do is say,
    at the moment the Controller is refused, that doing so is making the user's
    waiver without the user.
    """
    account, _, _ = attempt(ready, verdict="fail", findings=[{"text": "it is wrong", "blocking": True}])

    with pytest.raises(Refusal) as raised:
        merge_module.merge(account["run"], waiver={"by": "Sam", "reason": "shipping it as it is"},
                           say=lambda _line: None, at_a_terminal=False)

    told = " ".join(raised.value.next_action.split()).lower()
    assert "do not run it yourself" in told
    assert "terminal tool" in told and "pseudo-terminal" in told


def test_a_clearing_with_nobody_at_a_terminal_is_refused_before_anything_is_said_or_recorded(ready):
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    before = kept(machine, account["run"])
    said: list[str] = []

    with pytest.raises(Refusal) as raised:
        merge_module.merge(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by="Sam",
                           tree=found["tree"], say=said.append, at_a_terminal=False)

    assert raised.value.requirement == "AUTO-4"
    assert "clearing a credential finding" in raised.value.message.lower()
    assert said == [], "a finding was said to be cleared before anybody asked whether a person was there"
    assert head_of(repo) == account["start_commit"]
    assert kept(machine, account["run"]) == before


def test_a_caller_that_does_not_say_a_person_is_at_a_terminal_is_taken_to_have_nobody_there(ready):
    """The fact is the command line's to establish. Left out, the answer is no, never yes."""
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="fail")

    with pytest.raises(Refusal) as raised:
        merge_module.merge(account["run"], waiver={"by": "Sam", "reason": "I read it"}, say=lambda _: None)

    assert raised.value.requirement == "AUTO-4"
    assert head_of(repo) == account["start_commit"]


def test_an_ordinary_merge_and_an_acceptance_need_nobody_at_a_terminal(ready):
    """The Controller runs these itself. AUTO-4 is the waiver and the clearing, and nothing else."""
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="pass-with-findings",
                                findings=[{"text": "the name could be better", "blocking": False}])

    record, _ = merged(account["run"], accept=[(1, "fine for now")], at_a_terminal=False)

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]


def test_a_waiver_that_is_not_one_is_said_before_anybody_is_sent_to_the_user_with_it(ready):
    """What is handed over is a command that is whole: the user never has to work one out."""
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="fail")
    with pytest.raises(Problem):
        merged(account["run"], waiver={"by": "", "reason": "because"}, at_a_terminal=False)
    with pytest.raises(Problem):  # no tree
        merged(account["run"], cleared=[(1, "a fixture")], cleared_by="Sam", at_a_terminal=False)


def _handed_over(refusal: Refusal) -> str:
    """The one command under the hand-over line, marked the way the shipped skills mark one."""
    from routemark import skills

    lines = refusal.next_action.split("\n")
    assert lines[-5:-3] == [skills.HANDOVER, ""] and (lines[-3], lines[-1]) == ("```", "```"), \
        refusal.next_action
    return lines[-2]


def test_the_command_handed_over_is_the_one_that_was_given_filled_in(ready):
    """Read back through the real command line, it asks for exactly what was asked for."""
    import shlex

    from routemark import cli

    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    with pytest.raises(Refusal) as raised:
        merged(account["run"], at_a_terminal=False,
               accept=[(1, 'the "empty" case can\'t happen here')],
               cleared=[(1, "our own fixture; $HOME is not read"), (2, "the same line")],
               cleared_by="Sam C", tree=found["tree"],
               waiver={"by": "Sam C", "reason": "it's mine to waive"})

    words = shlex.split(_handed_over(raised.value))
    assert words[0] == "routemark"
    asked = cli._parser().parse_args(words[1:])
    assert asked.run is cli._merge and asked.run_id == account["run"]
    assert asked.accept == ['1:the "empty" case can\'t happen here']
    assert asked.clear_credential == ["1:our own fixture; $HOME is not read", "2:the same line"]
    assert (asked.cleared_by, asked.tree) == ("Sam C", found["tree"])
    assert (asked.waive_review, asked.waived_by, asked.reason) == (True, "Sam C", "it's mine to waive")
    assert not asked.json, "the user reads what happened in words"
    assert "clearing a credential finding and waiving a review" in raised.value.message.lower()


def test_the_command_handed_over_never_says_a_credential_back(ready):
    """A key on the clipboard lands in a reason, or where the tree belongs, often enough (U2)."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    with pytest.raises(Refusal) as raised:
        merged(account["run"], at_a_terminal=False,
               accept=[(1, f"see {SYNTHETIC_KEY}")],
               cleared=[(1, f"our fixture {SYNTHETIC_KEY}"), (2, "the same")], cleared_by="Sam",
               tree=SYNTHETIC_KEY,
               waiver={"by": "Sam", "reason": f"the key {SYNTHETIC_KEY} is a fixture"})

    assert SYNTHETIC_KEY not in raised.value.message + raised.value.next_action
    assert _handed_over(raised.value).startswith("routemark merge --run ")


# --- JUDGE-4: findings that do not block, accepted one by one at merge -------


def test_a_pass_with_findings_does_not_merge_until_every_finding_is_accepted(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="pass-with-findings", findings=[
        {"text": "the name could be better", "blocking": False},
        {"text": "no test for the empty case", "blocking": False},
    ])

    with pytest.raises(Refusal) as raised:
        merged(account["run"], accept=[(1, "renaming it is a separate job")])
    assert raised.value.requirement == "MERGE-2"
    assert "2" in raised.value.message

    record, _ = merged(account["run"], accept=[(1, "renaming it is a separate job"),
                                               (2, "the empty case cannot happen here")])
    assert [entry["finding"] for entry in record["accepted"]] == [1, 2]
    assert record["accepted"][0]["reason"] == "renaming it is a separate job"
    assert record["accepted"][0]["text"] == "the name could be better"
    assert record["accepted"][1]["at"]
    assert kept(machine, account["run"])["merge"]["accepted"] == record["accepted"]


def test_an_acceptance_needs_a_finding_that_exists_and_a_reason(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="pass-with-findings",
                                findings=[{"text": "small thing", "blocking": False}])
    for accept in ([(2, "a reason")], [(1, "   ")], [("first", "a reason")]):
        with pytest.raises(Problem):
            merged(account["run"], accept=accept)
    assert "merge" not in kept(machine, account["run"])


def test_a_blocking_finding_cannot_be_accepted_at_merge(ready):
    """AUTO-4 and the charter's never-automatic list: accepting a blocking finding is not this."""
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="pass-with-findings",
                                findings=[{"text": "it loses data", "blocking": True}])
    with pytest.raises(Problem) as raised:
        merged(account["run"], accept=[(1, "I will fix it later")])
    assert "blocks a merge" in raised.value.message
    assert "merge" not in kept(machine, account["run"])


def test_a_plain_pass_merges_with_nothing_accepted(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    record, _ = merged(account["run"])
    assert record["accepted"] == []


# --- SAFE-4: a hit blocks the merge until the user clears it in person -------


def with_a_credential(ready, verdict="pass", text=None, also=None):
    """One run whose judged result holds a credential, reviewed and otherwise ready to merge.

    `API_KEY=<a key>` is two findings on one line, not one: the value is a
    provider key and it is also assigned to something named like a key. Two is
    what makes "one finding at a time" worth testing.
    """
    account, _ = go(ready)
    copy = Path(account["copy"])
    (copy / "leak.env").write_text(text or f"API_KEY={SYNTHETIC_KEY}\n")
    if also is not None:
        also(copy)
    said: list[str] = []
    found = judge.capture(account["run"], say=said.append)
    if verdict is not None:
        judge.record_verdict(account["run"], verdict, "controller: a-reviewer", tree=found["tree"],
                             say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    return account, found, said


def test_a_credential_in_the_judged_tree_blocks_the_merge(ready):
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    before = head_of(repo)

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert raised.value.requirement == "SAFE-4"
    assert SYNTHETIC_KEY not in raised.value.message + raised.value.next_action
    assert head_of(repo) == before
    assert not (repo / "leak.env").exists()
    assert SYNTHETIC_KEY not in json.dumps(kept(machine, account["run"]))


def test_a_named_waiver_never_clears_a_credential_finding(ready):
    """SAFE-4: "never by a review waiver". A waiver is of the review and of nothing else."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready, verdict=None)

    with pytest.raises(Refusal) as raised:
        merged(account["run"], waiver={"by": "Sam", "reason": "it is only a test fixture"})

    assert raised.value.requirement == "SAFE-4"
    assert head_of(repo) == account["start_commit"]


def test_the_credential_stop_never_names_the_removed_autonomy_setting(ready):
    """The autonomy setting went on 2026-09-21. A reader sent looking for it finds nothing (ROU-69)."""
    account, _, _ = with_a_credential(ready)

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert "autonomy" not in raised.value.message + raised.value.next_action
    assert "neither does a verdict." in raised.value.next_action


def test_judging_numbers_every_credential_finding_so_the_user_knows_what_to_clear(ready):
    """SAFE-4: a finding is cleared by number, so the number has to be said where it is found.

    This is about `judge`'s output and lives here because the number it prints
    is the number `merge --clear-credential` takes: the two are one mechanism.
    """
    machine, repo = ready
    account, found, said = with_a_credential(ready)
    scan = found["credential_scan"]
    assert len(scan["hits"]) == 2 and scan["unscanned"] == []

    numbered = [line for line in said if line.strip().startswith(("1.", "2."))]
    assert len(numbered) == 2, said
    assert "1. provider API key at leak.env line 1" in numbered[0]
    assert "2. API key assignment (the name rule, on the name API_KEY) at leak.env line 1" in numbered[1]
    assert SYNTHETIC_KEY not in " ".join(said)


def test_every_finding_cleared_in_person_with_a_reason_merges_and_is_recorded(ready):
    """SAFE-4: "blocks the merge until the user, named and in person, clears that finding"."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready)

    record, said = merged(account["run"],
                          cleared=[(1, "the fixture our own tests are built on"),
                                   (2, "the same line, same fixture")],
                          cleared_by="Sam", tree=found["tree"])

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert [one["number"] for one in record["cleared"]] == [1, 2]
    assert record["cleared"][0] == {
        "number": 1, "kind": "provider API key", "path": "leak.env", "line": 1,
        "why": "the fixture our own tests are built on", "by": "Sam", "tree": found["tree"],
    }
    # The enclosing merge record already says when. One time on one merge is enough.
    assert "at" not in record["cleared"][0] and record["at"]
    assert kept(machine, account["run"])["merge"]["cleared"] == record["cleared"]
    # Clearing a finding is the user saying it is not a credential, so the file
    # merges as it is. Nothing was taken out of the result to let it through.
    assert (repo / "leak.env").read_text() == f"API_KEY={SYNTHETIC_KEY}\n"
    # Said before the merge is said, so a person reading the terminal sees what
    # they let through before they see that it went through (principle 3).
    cleared_at = [i for i, line in enumerate(said) if "cleared by sam" in line.lower()]
    merged_at = [i for i, line in enumerate(said) if "merged as" in line]
    assert cleared_at and merged_at and max(cleared_at) < min(merged_at), said
    assert any("the fixture our own tests are built on" in line for line in said), said


def test_a_clearing_says_which_captured_result_its_numbers_were_read_from(ready):
    """A number means nothing without the capture it was read on, so the tree comes with it.

    Asked for by name, not by whatever the comparison further in happens to
    say: with no tree at all, "the result was captured again" would be untrue
    and would send the user looking for a capture that never happened.
    """
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    with pytest.raises(Problem) as raised:
        merged(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by="Sam")
    assert "needs the tree" in raised.value.message, raised.value.message
    assert found["tree"] not in raised.value.message, "it says the result is now another tree; it is not"
    assert "--tree" in raised.value.next_action
    assert "merge" not in kept(machine, account["run"])


def test_a_tree_with_nothing_cleared_is_a_problem_rather_than_a_quiet_merge(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    with pytest.raises(Problem):
        merged(account["run"], tree=found["tree"])
    assert "merge" not in kept(machine, account["run"])


def test_numbers_read_on_one_capture_never_clear_the_findings_of_another(ready):
    """The renumbering trap: a result captured again has its own findings, in its own order.

    The user reads capture A, where finding 1 is the harmless fixture. The
    delegate writes a real credential, the result is captured again, and
    finding 1 is now that. The command they prepared for A clears nothing.
    """
    machine, repo = ready
    account, _ = go(ready)
    copy = Path(account["copy"])
    (copy / "zz-fixture.txt").write_text(f"our own fixture {SYNTHETIC_KEY}\n")
    first = judge.capture(account["run"], say=lambda _: None)
    assert [hit["path"] for hit in first["credential_scan"]["hits"]] == ["zz-fixture.txt"]

    (copy / "aa-real.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    second = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass", "controller: a-reviewer", tree=second["tree"],
                         say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert second["tree"] != first["tree"]
    assert second["credential_scan"]["hits"][0]["path"] == "aa-real.env", "the numbering did not move"

    with pytest.raises(Problem) as raised:
        merged(account["run"], cleared=[(1, "the fixture in zz-fixture.txt")], cleared_by="Sam",
               tree=first["tree"])

    assert second["tree"] in raised.value.message + raised.value.next_action
    assert "captured again" in raised.value.message
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_the_refusal_says_the_tree_the_numbers_it_prints_belong_to(ready):
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    assert f"--tree {found['tree']}" in raised.value.next_action


def test_clearing_some_of_the_findings_still_refuses_and_says_which_are_open(ready):
    machine, repo = ready
    account, found, _ = with_a_credential(ready)

    with pytest.raises(Refusal) as raised:
        merged(account["run"], cleared=[(1, "the fixture our own tests are built on")],
               cleared_by="Sam", tree=found["tree"])

    assert raised.value.requirement == "SAFE-4"
    assert "2" in raised.value.message and "still open" in raised.value.message.lower()
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_clearing_a_finding_without_a_name_does_not_merge(ready):
    """SAFE-4: "the user, named and in person". A reason with nobody behind it is not that."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    for name in (None, "", "   "):
        with pytest.raises(Problem) as raised:
            merged(account["run"], cleared=[(1, "a"), (2, "b")], cleared_by=name,
                   tree=found["tree"])
        assert "name" in raised.value.message.lower() or "name" in raised.value.next_action.lower()
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_a_name_with_nothing_cleared_is_a_problem_rather_than_a_quiet_merge(ready):
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    with pytest.raises(Problem):
        merged(account["run"], cleared=(), cleared_by="Sam")
    assert "merge" not in kept(machine, account["run"])


def test_a_clearing_that_is_not_one_is_loud_and_never_a_silent_skip(ready):
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    for cleared in ([(3, "there is no third finding")], [(0, "nor a nought")],
                    [(1, "twice"), (1, "over")], [(1, "   "), (2, "b")],
                    [("first", "not a number")], [(1,)], ["1:not a pair"],
                    [(1, None), (2, "b")], [(1, 7), (2, "b")], [(1, ["a reason"]), (2, "b")],
                    [(True, "a boolean is not a finding")]):
        with pytest.raises(Problem):
            merged(account["run"], cleared=cleared, cleared_by="Sam", tree=found["tree"])
    for name in (7, ["Sam"], object()):
        with pytest.raises(Problem):
            merged(account["run"], cleared=[(1, "a"), (2, "b")], cleared_by=name,
                   tree=found["tree"])
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_a_name_or_a_reason_that_is_nothing_but_a_credential_is_neither(ready):
    """The remover leaves "[removed]". A person's name is not that, and neither is a reason."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready)

    for name in (SYNTHETIC_KEY, f"  {SYNTHETIC_KEY}  ", f"{SYNTHETIC_KEY} / {SYNTHETIC_KEY}", "-- ..."):
        with pytest.raises(Problem) as raised:
            merged(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by=name,
                   tree=found["tree"])
        assert SYNTHETIC_KEY not in raised.value.message + raised.value.next_action
    # "Bearer <a key>" is not here: the remover leaves "Bearer", which is a
    # word the user wrote. Only what leaves nothing of theirs behind is refused.
    for why in (SYNTHETIC_KEY, f"{SYNTHETIC_KEY}, {SYNTHETIC_KEY}", "***"):
        with pytest.raises(Problem) as raised:
            merged(account["run"], cleared=[(1, why), (2, "a fixture")], cleared_by="Sam",
                   tree=found["tree"])
        assert SYNTHETIC_KEY not in raised.value.message + raised.value.next_action

    # A name or a reason that still says something of its own goes through.
    record, _ = merged(account["run"], cleared_by=f"Sam (Bearer {SYNTHETIC_KEY})",
                       cleared=[(1, f"our fixture {SYNTHETIC_KEY}"), (2, "the same")],
                       tree=found["tree"])
    assert record["cleared"][0]["by"].startswith("Sam")


def test_clearing_every_credential_finding_is_never_a_review(ready):
    """SAFE-4 and MERGE-2 are two checks, and neither stands in for the other."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready, verdict=None)

    with pytest.raises(Refusal) as raised:
        merged(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by="Sam",
               tree=found["tree"])

    assert raised.value.requirement == "MERGE-2", "clearing a credential finding reviewed the work"
    assert head_of(repo) == account["start_commit"]


def test_what_is_said_after_a_clearing_never_claims_a_record_a_stopped_merge_does_not_write(ready):
    """ROU-69: the clearings go on the run with the merge. Said before MERGE-2 stops it, "the run
    records who cleared each finding" was untrue, and nothing said they had to be given again."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready, verdict=None)
    said: list[str] = []

    with pytest.raises(Refusal) as raised:
        merge_module.merge(account["run"], say=said.append, at_a_terminal=True,
                           cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by="Sam",
                           tree=found["tree"])

    assert raised.value.requirement == "MERGE-2"
    assert "cleared" not in json.dumps(kept(machine, account["run"]))
    everything = " ".join(said)
    assert "the run records who cleared" not in everything
    assert "written on the run when it merges, not before" in everything
    assert "clear them again on the next attempt" in everything


def test_the_review_stop_after_a_clearing_says_the_clearing_goes_in_again(ready):
    """ROU-69: "then merge again" alone sent the founder round the same clearing twice."""
    account, found, _ = with_a_credential(ready, verdict=None)

    with pytest.raises(Refusal) as raised:
        merged(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by="Sam",
               tree=found["tree"])

    assert raised.value.requirement == "MERGE-2"
    assert ("The credential findings you cleared in this command are not kept: give the same "
            "`--clear-credential`, `--cleared-by` and `--tree` again on that merge.") in raised.value.next_action


def test_the_review_stop_says_nothing_of_clearing_when_none_was_given(ready):
    account, _, _ = attempt(ready, verdict=None)

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert raised.value.requirement == "MERGE-2"
    assert "clear" not in raised.value.next_action


def test_a_clearing_belongs_to_the_merge_it_was_given_to_and_is_never_stored(ready):
    """A clearing is an argument of one merge call. Nothing keeps it, so nothing has to invalidate it.

    The merge is taken past SAFE-4 by the clearings and then refused for
    another reason: its review failed. Judging again makes a new scan, and the
    findings it holds have never been cleared by anybody.
    """
    machine, repo = ready
    account, found, _ = with_a_credential(ready, verdict="fail")

    with pytest.raises(Refusal) as raised:
        merged(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by="Sam",
               tree=found["tree"])
    assert raised.value.requirement == "MERGE-2", "the clearings did not get the merge past SAFE-4"
    assert "cleared" not in json.dumps(kept(machine, account["run"]))

    again = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass", "controller: a-reviewer", tree=again["tree"],
                         say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    assert raised.value.requirement == "SAFE-4"
    assert "cleared" not in json.dumps(kept(machine, account["run"]))


def test_something_that_could_not_be_scanned_is_numbered_after_the_hits_and_cleared_the_same_way(ready):
    """SAFE-4: "or a file that could not be scanned". One list: the hits, then these."""
    machine, repo = ready

    def a_file_too_large_to_scan(copy: Path) -> None:
        (copy / "big.bin").write_bytes(b"0" * (credentials.MAX_SCAN_BYTES + 1))

    account, found, said = with_a_credential(ready, also=a_file_too_large_to_scan)
    scan = found["credential_scan"]
    assert len(scan["hits"]) == 2 and [one["path"] for one in scan["unscanned"]] == ["big.bin"]
    assert any(line.strip().startswith("3. big.bin could not be scanned") for line in said), said

    record, _ = merged(account["run"],
                       cleared=[(1, "a fixture"), (2, "a fixture"), (3, "a 5 MB asset, not a key")],
                       cleared_by="Sam", tree=found["tree"])

    assert record["cleared"][2] == {
        "number": 3, "reason-unscanned": scan["unscanned"][0]["reason"], "path": "big.bin",
        "why": "a 5 MB asset, not a key", "by": "Sam", "tree": found["tree"],
    }
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]


def test_a_scan_of_a_shape_the_scanner_never_wrote_cannot_be_cleared_at_all(ready):
    """A record that says nothing about the result holds no findings, so there is nothing to clear."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    for scan in ({"complete": True, "hits": []},
                 {"complete": "yes", "hits": [], "unscanned": []},
                 {"complete": True, "hits": [{"kind": "provider API key"}], "unscanned": []},
                 {"complete": True, "hits": [], "unscanned": [{"path": "big.bin", "reason": "large"}]},
                 {"complete": True, "hits": [{"kind": "", "path": "a", "line": 1}], "unscanned": []},
                 {"complete": True, "hits": [{"kind": "k", "path": "a", "line": -1}], "unscanned": []},
                 {"complete": True, "hits": [{"kind": "k", "path": "a", "line": "1"}], "unscanned": []},
                 {"complete": True, "hits": [{"kind": "k", "path": 7, "line": 1}], "unscanned": []},
                 {"complete": False, "hits": [], "unscanned": [{"path": "", "reason": "large"}]},
                 {"complete": False, "hits": [], "unscanned": [{"path": "big.bin", "reason": ""}]},
                 {}):
        a_scan_of(machine, account["run"], scan)
        with pytest.raises(Refusal) as raised:
            merged(account["run"], cleared=[(1, "clear it anyway")], cleared_by="Sam",
                   tree=found["tree"])
        assert raised.value.requirement == "SAFE-4", scan
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_a_cleared_merge_that_landed_without_being_recorded_is_finished_by_clearing_it_again(
        ready, monkeypatch):
    """U5, after the founder's answer: the credential check comes first, so the retry clears again.

    The branch moved and the power went off before the record was written.
    SAFE-4 is asked before anything else, and nothing of the first call was
    kept, so the retry has to say who is clearing what all over again. Adds no
    behaviour of its own: it pins how the two mechanisms meet.
    """
    machine, repo = ready
    account, found, _ = with_a_credential(ready)
    written = merge_module._write
    calls = []

    def once(where, body):
        calls.append(where)
        if len(calls) == 1:
            raise OSError("the power went off")
        return written(where, body)

    # Put back by hand, never with monkeypatch.undo(): that would also undo the
    # pretend machine's HOME and reach the state home the person really has.
    monkeypatch.setattr(merge_module, "_write", once)
    with pytest.raises(OSError):
        merged(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")], cleared_by="Sam",
               tree=found["tree"])
    monkeypatch.setattr(merge_module, "_write", written)

    landed = head_of(repo)
    assert landed != account["start_commit"], "this proves nothing unless the merge really landed"

    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    assert raised.value.requirement == "SAFE-4"
    assert "--clear-credential" in raised.value.next_action, "the way to finish is not said"

    record, _ = merged(account["run"], cleared=[(1, "a fixture"), (2, "a fixture")],
                       cleared_by="Sam", tree=found["tree"])
    assert record["commit"] == landed
    assert [one["number"] for one in record["cleared"]] == [1, 2]
    assert head_of(repo) == landed, "a second commit was made for one merge"


def test_a_credential_left_in_a_scan_record_is_never_printed_back(ready):
    """Whatever is in the record, the remover runs where a finding is printed.

    The scanner never writes a value into a scan and `judge` redacts the whole
    judgement before keeping it, so this record could only have been edited by
    hand. Printing is cheap to make safe, and it is printing that puts a
    credential in a terminal and a log.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)
    a_scan_of(machine, account["run"], {
        "complete": False,
        "hits": [{"kind": f"provider API key ({SYNTHETIC_KEY})", "path": f"{SYNTHETIC_KEY}.env",
                  "line": 1}],
        "unscanned": [{"path": "big.bin", "reason": f"could not read {SYNTHETIC_KEY}"}]})

    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    assert raised.value.requirement == "SAFE-4"
    assert SYNTHETIC_KEY not in raised.value.message + raised.value.next_action
    assert "[removed]" in raised.value.message

    record, said = merged(account["run"], cleared=[(1, "ours"), (2, "ours")], cleared_by="Sam",
                          tree=found["tree"])
    assert SYNTHETIC_KEY not in " ".join(said)
    assert "[removed]" in " ".join(said)
    # The planted judgement still holds what was planted; what the merge writes
    # out of it does not.
    assert SYNTHETIC_KEY not in json.dumps(kept(machine, account["run"])["merge"])
    assert "[removed]" in json.dumps(kept(machine, account["run"])["merge"]["cleared"])


def test_the_line_judge_prints_for_a_finding_never_carries_a_value(ready):
    """The same printer `judge` lists its numbered findings with, asked directly."""
    for finding, where in (({"number": 1, "kind": f"a key ({SYNTHETIC_KEY})", "path": "a", "line": 1},
                            "the kind"),
                           ({"number": 1, "kind": "a key", "path": f"{SYNTHETIC_KEY}.env", "line": 1},
                            "the path"),
                           ({"number": 2, "reason-unscanned": f"read {SYNTHETIC_KEY}", "path": "b"},
                            "the reason")):
        said = judge.how_a_finding_reads(finding)
        assert SYNTHETIC_KEY not in said, where
        assert "[removed]" in said, where


def test_a_credential_pasted_into_a_clearing_never_reaches_output_or_the_record(ready):
    """U2: what a person types at the merge goes through the remover as it comes in."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready)

    record, said = merged(account["run"],
                          cleared=[(1, f"the fixture {SYNTHETIC_KEY} of ours"), (2, "the same")],
                          cleared_by=f"Sam (Bearer {SYNTHETIC_KEY})", tree=found["tree"])

    assert SYNTHETIC_KEY not in " ".join(said)
    assert SYNTHETIC_KEY not in json.dumps(record)
    assert SYNTHETIC_KEY not in json.dumps(kept(machine, account["run"]))
    assert SYNTHETIC_KEY not in git(repo, "log", "-1", "--format=%B", record["commit"])
    assert "[removed]" in record["cleared"][0]["why"] and "[removed]" in record["cleared"][0]["by"]


def test_a_scan_that_could_not_finish_blocks_the_merge(ready):
    """SAFE-4: "A scan that could not finish is not a clean scan." """
    machine, repo = ready
    account, found, _ = attempt(ready)
    record_dir = machine / "state" / "runs" / account["run"]
    written = json.loads((record_dir / "run.json").read_text())
    written["judgement"]["credential_scan"] = {
        "complete": False, "hits": [],
        "unscanned": [{"path": "big.bin", "reason": "the file is larger than 5000000 bytes; not scanned"}],
    }
    (record_dir / "run.json").write_text(json.dumps(written))

    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    assert raised.value.requirement == "SAFE-4"
    assert "big.bin" in raised.value.message


# --- MERGE-3: reclaimed after a merge or an abandoned attempt ----------------


def test_a_merge_reclaims_the_copy_the_store_and_the_export(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    copy, export = Path(account["copy"]), Path(found["export"])
    store = copy.parent / (account["run"] + judge.OBJECTS)
    assert copy.is_dir() and export.is_dir() and store.is_dir()

    record, said = merged(account["run"])

    assert not copy.exists() and not export.exists() and not store.exists()
    assert (machine / "state" / "runs" / account["run"] / "run.json").is_file(), "the track record went too"
    assert kept(machine, account["run"])["reclaimed"]["at"]
    assert any("reclaim" in line.lower() for line in said), said


def test_the_copy_is_scanned_once_more_before_it_is_removed(ready):
    """SAFE-4: "...when it is cleaned up." """
    machine, repo = ready
    account, found, _ = attempt(ready)
    (Path(account["copy"]) / "late-leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")

    record, said = merged(account["run"])

    scan = kept(machine, account["run"])["reclaimed"]["credential_scan"]
    assert {hit['path'] for hit in scan['hits']} == {'late-leak.env'}
    assert SYNTHETIC_KEY not in json.dumps(kept(machine, account["run"]))
    assert SYNTHETIC_KEY not in " ".join(said)
    assert any("credential" in line.lower() for line in said), said


def an_ignored_venv(repo: Path) -> None:
    """The project's own rules leave a `.venv/` out, as every real Python project's do."""
    (repo / ".gitignore").write_text(".venv/\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-q", "-m", "ignore the venv")


def fill_a_venv(copy: Path, how_many: int) -> None:
    """What `uv sync` leaves in the copy: third-party source full of ordinary `token = ` lines."""
    where = copy / ".venv" / "lib" / "python3.13" / "site-packages"
    where.mkdir(parents=True, exist_ok=True)
    for n in range(how_many):
        (where / f"library{n}.py").write_text(f'token = "a1B2c3D4e5F6g7H8i9J0k{n:03d}"\n')


def test_at_a_reclaim_what_the_projects_own_rules_leave_out_is_not_scanned(ready):
    """SAFE-4 as the founder reworded it (2026-09-29): what can merge is scanned when it is cleaned up.

    Pilot 2: one merge printed 70.2 KB of credential warnings, all of them about a `.venv/`; the
    MacBook trial's clean-up walked `node_modules` again for minutes. None of it could ever merge.
    """
    machine, repo = ready
    an_ignored_venv(repo)
    account, found, _ = attempt(ready)
    fill_a_venv(Path(account["copy"]), 12)

    record, said = merged(account["run"])

    assert not [line for line in said if "A credential may be in what run" in line], said
    assert not any(".venv" in line for line in said), said
    scan = kept(machine, account["run"])["reclaimed"]["credential_scan"]
    assert scan["hits"] == [] and scan["complete"] is True, scan


def test_at_a_reclaim_a_finding_in_what_can_merge_keeps_its_own_line(ready):
    machine, repo = ready
    an_ignored_venv(repo)
    account, found, _ = attempt(ready)
    fill_a_venv(Path(account["copy"]), 12)
    (Path(account["copy"]) / "late-leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")

    record, said = merged(account["run"])

    one_by_one = [line for line in said if "A credential may be in what run" in line]
    # Two rules match that one line -- the key's own shape and the assignment
    # around it -- and both are said, as they were before any of this.
    assert one_by_one and all("late-leak.env" in line for line in one_by_one), one_by_one
    assert SYNTHETIC_KEY not in " ".join(said)
    scan = kept(machine, account["run"])["reclaimed"]["credential_scan"]
    assert len(scan["hits"]) == len(one_by_one)
    assert {hit["path"] for hit in scan["hits"]} == {"late-leak.env"}


def test_an_abandoned_attempt_is_recorded_and_reclaimed(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict=None)
    copy = Path(account["copy"])

    record, said = merge_module.abandon(account["run"], say=lambda _: None), None

    assert record["at"]
    assert not copy.exists()
    written = kept(machine, account["run"])
    assert written["abandoned"]["at"] and written["reclaimed"]["at"]
    assert head_of(repo) == account["start_commit"], "abandoning changed the real repository"


def test_an_abandoned_attempt_does_not_merge(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    merge_module.abandon(account["run"], say=lambda _: None)
    with pytest.raises(Problem):
        merged(account["run"])


def test_reclaiming_twice_is_safe(ready):
    """A reclaim that stopped part-way must be safe to finish later, and to run over again."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    merged(account["run"])
    before = kept(machine, account["run"])["reclaimed"]
    merge_module.clean_up(say=lambda _: None)
    after = kept(machine, account["run"])["reclaimed"]
    assert after["at"] and after["removed"] == before["removed"]
    assert (machine / "state" / "runs" / account["run"] / "run.json").is_file()


def test_there_is_no_way_to_ask_for_a_live_runs_working_area_to_be_reclaimed(ready):
    """Only a merge, an abandonment and clean-up reach a reclaim, and each checks the record first."""
    assert not [name for name in dir(merge_module)
                if "reclaim" in name and not name.startswith("_")], dir(merge_module)


def test_clean_up_takes_what_a_merge_left_and_leaves_a_live_run_alone(ready):
    machine, repo = ready
    finished, found, _ = attempt(ready)
    live, _ = go(ready)
    work = machine / "state" / "work"
    # A merge that stopped before it could reclaim: the record says merged, the copy is still there.
    record, _ = merged(finished["run"])
    (work / finished["run"]).mkdir()
    (work / finished["run"] / "left-behind.txt").write_text("bulk\n")
    orphan = work / "20200101T000000-abcdef"
    orphan.mkdir()
    (orphan / "nobody-owns-this.txt").write_text("bulk\n")

    done, said = merge_module.clean_up(say=lambda _: None), None

    assert not (work / finished["run"]).exists()
    assert not orphan.exists()
    assert Path(live["copy"]).is_dir(), "clean-up took the working area of a run still in flight"


def test_clean_up_scans_a_working_area_no_run_owns_before_it_takes_it_away(ready):
    """SAFE-4: "...and when it is cleaned up." Report only: it never stops or skips a removal.

    A finished run's working area is scanned by the reclaim and the finding goes
    on that run. An orphan has no run to put one on, which is what makes it an
    orphan, so what is found is said and handed back beside what was removed.
    """
    machine, repo = ready
    go(ready)  # a run in flight, so there is a state home and something to leave alone
    work = machine / "state" / "work"
    orphan = work / "20200101T000000-abcdef"
    orphan.mkdir()
    (orphan / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")

    said = []
    done = merge_module.clean_up(say=said.append)

    assert not orphan.exists(), "what the scan found stopped or skipped the removal"
    assert str(orphan) in done["removed"]
    (report,) = done["found"]
    assert report["path"] == str(orphan)
    assert [(hit["kind"], hit["path"], hit["line"]) for hit in report["hits"]] == [
        ("provider API key", "leak.env", 1),
        ("API key assignment (the name rule, on the name API_KEY)", "leak.env", 1)]
    assert report["complete"] is True
    spoken = "\n".join(said)
    assert "leak.env" in spoken and "provider API key" in spoken
    assert SYNTHETIC_KEY not in spoken and SYNTHETIC_KEY not in json.dumps(done)


def test_a_clean_up_scan_that_cannot_finish_is_said_and_stops_nothing(ready, monkeypatch):
    """SAFE-4: "A scan that could not finish is not a clean scan" -- and is still not a stop here.

    There is nothing to block: the working area is going, and nothing of it
    merges. What SAFE-4 asks is that the user is told.
    """
    machine, repo = ready
    go(ready)  # a run in flight, so there is a state home and something to leave alone
    work = machine / "state" / "work"
    orphan = work / "20200101T000000-abcdef"
    orphan.mkdir()
    (orphan / "bulk.bin").write_text("bulk\n")

    def cannot(_root):
        raise OSError("the scanner fell over")

    monkeypatch.setattr(credentials, "scan", cannot)
    said = []
    done = merge_module.clean_up(say=said.append)

    assert not orphan.exists(), "a scan that could not finish stopped the clean-up"
    (report,) = done["found"]
    assert report["complete"] is False and report["unscanned"]
    assert any("not complete" in line for line in said), said


def test_a_clean_up_scan_of_a_shape_nobody_expected_still_removes_the_area(ready, monkeypatch):
    """The report is a report. Nothing in making it is a reason to leave the area behind.

    A scanner that came back with something of the wrong shape is a fault in
    Routemark, not a finding about the user's work, and MERGE-3 says the area
    goes. It is said once, plainly, and the report says the scan did not
    finish, which is the truth about it.
    """
    machine, repo = ready
    go(ready)
    work = machine / "state" / "work"
    orphan = work / "20200101T000000-abcdef"
    orphan.mkdir()
    (orphan / "bulk.bin").write_text("bulk\n")

    monkeypatch.setattr(credentials, "scan", lambda _root: {"nothing": "of the right shape"})
    said = []
    done = merge_module.clean_up(say=said.append)

    assert not orphan.exists(), "a scan of the wrong shape stopped the clean-up"
    assert str(orphan) in done["removed"]
    (report,) = done["found"]
    assert report["complete"] is False and report["unscanned"]
    assert any("not complete" in line for line in said), said


def test_clean_up_leaves_the_lock_of_a_run_in_flight_alone(ready):
    """A run's lock is how two commands do not judge or merge one run at once."""
    machine, repo = ready
    account, _, _ = attempt(ready)
    work = machine / "state" / "work"
    locks = [path.name for path in work.iterdir() if path.suffix == ".lock"]
    assert locks == [f"{account['run']}.lock"], "judging the run took no lock on it"
    merge_module.clean_up(say=lambda _: None)
    assert [path.name for path in work.iterdir() if path.suffix == ".lock"] == locks


def test_disk_use_is_reported_per_project(ready):
    machine, repo = ready
    account, found, _ = attempt(ready)
    (rows) = merge_module.disk()
    mine = [row for row in rows if row["project"] == str(repo.resolve())]
    assert len(mine) == 1
    assert mine[0]["runs"] == 1
    assert mine[0]["bytes"] > 0
    after_merge = dict(mine[0])
    merged(account["run"])
    now = [row for row in merge_module.disk() if row["project"] == str(repo.resolve())][0]
    assert now["bytes"] < after_merge["bytes"], "reclaiming freed nothing"


# --- the run has to have been judged at all ----------------------------------


def test_a_run_that_was_never_judged_does_not_merge(ready):
    machine, repo = ready
    account, _ = go(ready)
    with pytest.raises(Problem) as raised:
        merged(account["run"])
    assert "judge" in raised.value.next_action.lower()


def test_a_run_nobody_has_heard_of_is_a_plain_problem(ready):
    with pytest.raises(Problem):
        merged("20200101T000000-abcdef")


# --- the tree is exact, not a set of additions -------------------------------


def test_a_file_the_delegate_removed_is_removed_by_the_merge(ready):
    """MERGE-1. What merges is the tree, so a deletion in it is a deletion."""
    machine, repo = ready
    account, _ = go(ready)
    (Path(account["copy"]) / "README.md").unlink()
    found = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass", "controller: a-reviewer", tree=found["tree"],
                         say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)

    record, _ = merged(account["run"])

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert not (repo / "README.md").exists()
    assert git(repo, "ls-tree", "--name-only", record["commit"]).splitlines() == ["delegate-output.txt"]


def test_a_link_in_the_result_merges_as_a_link_and_nothing_is_written_through_it(ready):
    """A link is part of the result and merges as one. It is never followed."""
    machine, repo = ready
    outside = machine / "outside"
    outside.mkdir()
    (outside / "precious.txt").write_text("the user's own file, outside the project\n")
    account, _ = go(ready)
    (Path(account["copy"]) / "pointer").symlink_to(outside)
    found = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass", "controller: a-reviewer", tree=found["tree"],
                         say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)

    record, _ = merged(account["run"])

    assert (repo / "pointer").is_symlink()
    assert sorted(path.name for path in outside.iterdir()) == ["precious.txt"]
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]


def test_a_store_that_is_gone_does_not_merge_something_else(ready):
    """The judged tree comes from the Controller's store or it does not come at all."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    store = Path(account["copy"]).parent / (account["run"] + judge.OBJECTS)
    shutil.rmtree(store)

    with pytest.raises(Problem) as raised:
        merged(account["run"])

    assert found["tree"] in raised.value.message
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_clean_up_on_a_machine_that_has_kept_nothing_says_so(machine):
    said = []
    assert merge_module.clean_up(say=said.append) == {"reclaimed": [], "removed": [], "found": []}
    assert merge_module.disk() == []
    assert any("nothing" in line.lower() for line in said), said


def test_a_merge_that_landed_is_never_reported_as_a_failure_by_the_clean_up_after_it(ready, monkeypatch):
    """The merge is the irreversible part; taking the working area back is housekeeping.

    A reclaim that trips after the branch has moved must not raise, or a landed
    merge reads as a failed one and the next thing anybody does is try it again.
    The backstop is `clean-up`.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)

    def trips(_root):
        raise OSError("the copy could not be read")

    # Put back by hand, never with monkeypatch.undo(): that would also undo the
    # pretend machine's HOME and ROUTEMARK_HOME, and the clean-up below would
    # run against whatever state home the person running the tests really has.
    scanner = merge_module.credentials.scan
    monkeypatch.setattr(merge_module.credentials, "scan", trips)
    record, said = merged(account["run"])
    monkeypatch.setattr(merge_module.credentials, "scan", scanner)

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert kept(machine, account["run"])["merge"]["commit"] == record["commit"]
    assert any("clean-up" in line for line in said), said
    assert Path(account["copy"]).is_dir(), "this proves nothing unless the reclaim really did not finish"

    done = merge_module.clean_up(say=lambda _: None)
    assert done["reclaimed"] == [account["run"]]
    assert not Path(account["copy"]).exists()


def test_a_result_that_changed_nothing_still_merges_as_the_tree_that_was_judged(ready):
    """Nothing has to come across, and the commit still carries exactly that tree."""
    machine, repo = ready
    account, _ = go(ready)
    (Path(account["copy"]) / "delegate-output.txt").unlink()  # back to what the attempt started from
    found = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass", "controller: a-reviewer", tree=found["tree"],
                         say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)

    record, _ = merged(account["run"])

    assert found["tree"] == git(repo, "rev-parse", account["start_commit"] + "^{tree}")
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert git(repo, "rev-parse", record["commit"] + "^") == account["start_commit"]
    assert git(repo, "status", "--porcelain") == "?? routemark.toml"


def test_the_commit_is_authored_as_the_user_when_their_own_git_identity_says_who_they_are(ready):
    """Almost nobody sets an identity per repository: it is in their own ~/.gitconfig."""
    machine, repo = ready
    (machine / ".gitconfig").write_text("[user]\n\tname = A User\n\temail = user@example.invalid\n")
    account, found, _ = attempt(ready)
    record, _ = merged(account["run"])
    assert git(repo, "show", "-s", "--format=%an <%ae>", record["commit"]) == "A User <user@example.invalid>"


def test_the_commit_message_is_the_run_and_the_task_and_nothing_else(ready):
    """D1. Who reviewed, what was waived and why are on the run record, not in the history.

    Anything a person typed is a place a credential can be, and a commit
    message is the one thing here that cannot be taken back.
    """
    machine, repo = ready
    task = contract(machine, 'task = "Write a greeting into greeting.txt."\n')
    account, found, _ = attempt(ready, verdict="fail", task=task)

    record, _ = merged(account["run"], waiver={"by": "Sam", "reason": "a reason of mine"})

    message = git(repo, "show", "-s", "--format=%B", record["commit"]).strip()
    assert message == f"Routemark run {account['run']}: Write a greeting into greeting.txt."
    for word in ("Sam", "a reason of mine", "waive", "a-reviewer", "fail"):
        assert word not in message, message


def test_a_long_task_is_cut_and_a_credential_in_it_never_reaches_the_history(ready):
    machine, repo = ready
    told = f"Use the key {SYNTHETIC_KEY} and then " + "go on and on " * 20
    task = contract(machine, f'task = "{told}"\n')
    account, found, _ = attempt(ready, task=task)
    record, _ = merged(account["run"])
    message = git(repo, "show", "-s", "--format=%B", record["commit"]).strip()
    assert SYNTHETIC_KEY not in message
    assert len(message) <= len(f"Routemark run {account['run']}: ") + 72


# --- U1: a run id is a run id, and every path comes from the state home ------


def test_a_run_id_that_is_a_path_never_becomes_one(ready):
    """A run id is only ever what `delegate` made. Anything else is not a run.

    The id is what every path here is built from -- the copy to delete, the
    store to read, the lock to take -- so a name that walks out of the working
    area walks straight into the records that are the track record.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)
    record_dir = machine / "state" / "runs" / account["run"]
    walks_out = "../runs/" + account["run"]  # resolves to that very record, from work/

    for asked in (walks_out, "../../outside", "/etc", "20260919T101530-XXXXXX", "", None):
        for what in (merge_module.merge, merge_module.abandon, judge.capture):
            with pytest.raises(Problem) as raised:
                what(asked, say=lambda _: None)
            assert "no run called" in raised.value.message, (what, asked)

    assert (record_dir / "run.json").is_file(), "the run's own record was reached through its id"
    assert "abandoned" not in kept(machine, account["run"])


def test_nothing_acts_on_the_path_the_record_says_the_copy_is_at(ready):
    """U1: the copy, the store and the export are derived, never read out of the record.

    The record is a delegate-adjacent file on an open project. A path taken
    from it is a path chosen by whoever last wrote it, and this module deletes,
    sizes and opens by path.
    """
    machine, repo = ready
    decoy = machine / "decoy"
    decoy.mkdir()
    (decoy / "not-ours.txt").write_text("somebody else's work\n")
    account, found, _ = attempt(ready)
    record_dir = machine / "state" / "runs" / account["run"]
    written = json.loads((record_dir / "run.json").read_text())
    written["copy"] = str(decoy)
    (record_dir / "run.json").write_text(json.dumps(written))

    record, _ = merged(account["run"])

    assert decoy.is_dir() and (decoy / "not-ours.txt").is_file(), "a path out of the record was deleted"
    assert not (machine / "state" / "work" / account["run"]).exists(), "the real copy was not reclaimed"
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]


def test_judging_reads_the_copy_the_state_home_says_and_not_the_record(ready):
    machine, repo = ready
    account, _ = go(ready)
    decoy = machine / "decoy"
    decoy.mkdir()
    (decoy / "planted.txt").write_text("not the result\n")
    record_dir = machine / "state" / "runs" / account["run"]
    written = json.loads((record_dir / "run.json").read_text())
    written["copy"] = str(decoy)
    (record_dir / "run.json").write_text(json.dumps(written))

    found = judge.capture(account["run"], say=lambda _: None)

    assert "planted.txt" not in found["changed"]
    assert "delegate-output.txt" in found["changed"]


def test_a_link_where_the_working_area_should_be_is_not_followed(ready):
    """U1: a link in place of <state home>/work is not Routemark's directory."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    work = machine / "state" / "work"
    real, elsewhere = machine / "moved-aside", machine / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "precious.txt").write_text("the user's own file\n")
    work.rename(real)
    work.symlink_to(elsewhere)

    for what in (lambda: merged(account["run"]), lambda: merge_module.clean_up(say=lambda _: None),
                 merge_module.disk, lambda: judge.capture(account["run"], say=lambda _: None)):
        with pytest.raises(Problem) as raised:
            what()
        assert str(work) in raised.value.message, raised.value.message
    assert (elsewhere / "precious.txt").is_file()
    assert head_of(repo) == account["start_commit"]


def test_a_link_out_of_a_working_area_is_neither_followed_nor_counted(ready):
    """U1: deleting and sizing stop at a link. What it points at is not ours."""
    machine, repo = ready
    outside = machine / "outside"
    outside.mkdir()
    (outside / "precious.txt").write_bytes(b"0" * 100_000)
    account, found, _ = attempt(ready)
    (Path(machine / "state" / "work" / account["run"]) / "pointer").symlink_to(outside)

    before = [row for row in merge_module.disk() if row["project"] == str(repo.resolve())][0]
    assert before["bytes"] < 100_000, "a link was followed and what it points at was counted"

    record, _ = merged(account["run"])

    assert outside.is_dir() and (outside / "precious.txt").is_file(), "a reclaim followed a link out"
    assert not (machine / "state" / "work" / account["run"]).exists()


# --- U2: what a person typed at the merge is redacted before it is said ------


def test_a_credential_pasted_into_a_waiver_never_reaches_output_or_the_record(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="fail")

    record, said = merged(account["run"], waiver={"by": f"Sam (Bearer {SYNTHETIC_KEY})",
                                                  "reason": f"the key {SYNTHETIC_KEY} is only a fixture"})

    assert SYNTHETIC_KEY not in " ".join(said)
    assert SYNTHETIC_KEY not in json.dumps(record)
    assert SYNTHETIC_KEY not in json.dumps(kept(machine, account["run"]))
    assert SYNTHETIC_KEY not in git(repo, "log", "-p", "--all")
    assert "[removed]" in record["waiver"]["reason"] and "[removed]" in record["waiver"]["by"]


def test_a_credential_pasted_into_a_reason_for_accepting_a_finding_goes_the_same_way(ready):
    machine, repo = ready
    account, found, _ = attempt(ready, verdict="pass-with-findings",
                                findings=[{"text": "small thing", "blocking": False}])

    record, said = merged(account["run"], accept=[(1, f"it is the fixture {SYNTHETIC_KEY}")])

    assert SYNTHETIC_KEY not in " ".join(said)
    assert SYNTHETIC_KEY not in json.dumps(kept(machine, account["run"]))
    assert SYNTHETIC_KEY not in git(repo, "log", "-p", "--all")
    assert "[removed]" in record["accepted"][0]["reason"]


# --- U3: a scan is clean only when all three parts of it say so --------------


def a_scan_of(machine, run_id, scan):
    """Put a scan of this shape on the run's judgement, as a damaged record would hold."""
    record_dir = machine / "state" / "runs" / run_id
    written = json.loads((record_dir / "run.json").read_text())
    if scan is _NOTHING:
        written["judgement"].pop("credential_scan", None)
    else:
        written["judgement"]["credential_scan"] = scan
    (record_dir / "run.json").write_text(json.dumps(written))


_NOTHING = object()

NOT_A_CLEAN_SCAN = [
    {"complete": True, "hits": [], "unscanned": [{"path": "big.bin", "reason": "larger than 5000000 bytes"}]},
    {"complete": True, "hits": [{"kind": "", "path": "leak.env", "line": 1}], "unscanned": []},
    {"complete": True, "hits": [{"kind": "k", "path": "leak.env", "line": -1}], "unscanned": []},
    {"complete": False, "hits": [], "unscanned": [{"path": "big.bin", "reason": ""}]},
    {"complete": True, "hits": []},
    {"complete": True, "unscanned": []},
    {"complete": "yes", "hits": [], "unscanned": []},
    {"complete": 1, "hits": [], "unscanned": []},
    {"complete": True, "hits": "none", "unscanned": []},
    {"complete": True, "hits": [], "unscanned": "none"},
    {"complete": True, "hits": [{"kind": "provider API key", "path": "leak.env", "line": 1}], "unscanned": []},
    {},
    None,
    "clean",
    _NOTHING,
]


@pytest.mark.parametrize("scan", NOT_A_CLEAN_SCAN, ids=range(len(NOT_A_CLEAN_SCAN)))
def test_only_a_scan_that_is_complete_with_no_hits_and_nothing_unscanned_merges(ready, scan):
    """SAFE-4: "A scan that could not finish is not a clean scan." Nor is one of an odd shape."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    a_scan_of(machine, account["run"], scan)

    with pytest.raises(Refusal) as raised:
        merged(account["run"], waiver={"by": "Sam", "reason": "merge it anyway"})

    assert raised.value.requirement == "SAFE-4"
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


# --- U4: the target is a branch, named as one --------------------------------


NOT_A_BRANCH_REF = ["HEAD", "main", "refs/tags/v1", "refs/heads/../../evil", "refs/heads/x y",
                    "refs/heads/", "--all", "refs/heads/x..y", 7]


@pytest.mark.parametrize("named", NOT_A_BRANCH_REF, ids=[str(n) for n in NOT_A_BRANCH_REF])
def test_a_target_that_is_not_a_branch_ref_does_not_merge(ready, named):
    """`update-ref HEAD ...` moves whatever is current: the target has to be a branch, spelt in full."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    record_dir = machine / "state" / "runs" / account["run"]
    written = json.loads((record_dir / "run.json").read_text())
    written["target_branch"] = named
    (record_dir / "run.json").write_text(json.dumps(written))

    with pytest.raises(Problem) as raised:
        merged(account["run"])

    assert "branch" in raised.value.message
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


# --- U5: interruption --------------------------------------------------------


def trips(*_args, **_kwargs):
    raise OSError("the power went off")


def test_a_run_record_is_written_whole_or_not_at_all(ready, monkeypatch):
    """U5: a record half written is a record that says something that never happened."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    record_dir = machine / "state" / "runs" / account["run"]
    before = (record_dir / "run.json").read_text()

    monkeypatch.setattr(merge_module.os, "replace", trips)
    with pytest.raises(OSError):
        merge_module._write(record_dir, {"run": account["run"], "something": "else"})

    assert (record_dir / "run.json").read_text() == before
    assert json.loads(before)["run"] == account["run"]


def test_a_merge_that_landed_without_being_recorded_is_recognised_and_recorded(ready, monkeypatch):
    """U5: the branch moved, then the power went off before the record was written.

    Refusing the retry would leave the user with a merged branch, a record that
    says nothing merged, and no way through Routemark to put it right.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)
    written = merge_module._write
    calls = []

    def once(where, body):
        calls.append(where)
        if len(calls) == 1:
            raise OSError("the power went off")
        return written(where, body)

    monkeypatch.setattr(merge_module, "_write", once)
    with pytest.raises(OSError):
        merged(account["run"])
    monkeypatch.setattr(merge_module, "_write", written)

    landed = head_of(repo)
    assert landed != account["start_commit"], "this proves nothing unless the merge really landed"
    assert "merge" not in kept(machine, account["run"])

    record, said = merged(account["run"])

    assert record["commit"] == landed
    assert record["tree"] == found["tree"]
    assert kept(machine, account["run"])["merge"]["commit"] == landed
    assert kept(machine, account["run"])["reclaimed"]["at"]
    assert any("already" in line for line in said), said
    assert head_of(repo) == landed, "a second commit was made for one merge"


def test_a_merge_that_landed_without_being_recorded_cannot_be_abandoned(ready, monkeypatch):
    machine, repo = ready
    account, found, _ = attempt(ready)
    written = merge_module._write
    calls = []

    def once(where, body):
        calls.append(where)
        if len(calls) == 1:
            raise OSError("the power went off")
        return written(where, body)

    monkeypatch.setattr(merge_module, "_write", once)
    with pytest.raises(OSError):
        merged(account["run"])
    monkeypatch.setattr(merge_module, "_write", written)

    with pytest.raises(Problem) as raised:
        merge_module.abandon(account["run"], say=lambda _: None)

    assert "merge" in raised.value.next_action
    assert "abandoned" not in kept(machine, account["run"])
    assert Path(machine / "state" / "work" / account["run"]).is_dir(), "the working area went anyway"


def test_something_else_on_the_branch_is_not_taken_for_this_runs_merge(ready):
    """The control. Only a commit that is this run's merge, exactly, counts as one."""
    machine, repo = ready
    account, found, _ = attempt(ready)
    (repo / "the-user-was-working-too.txt").write_text("mine\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"Routemark run {account['run']}: not really")
    theirs = head_of(repo)

    record, _ = merged(account["run"])

    # Not recorded as this run's merge: caught up on, like any other commit that landed.
    assert record["commit"] != theirs and record["merged_on_top_of"] == theirs


def test_a_target_that_moves_between_the_check_and_the_swap_loses_nothing(ready, monkeypatch):
    """T2. The preliminary look at the target catches the ordinary case; this is the race.

    The user commits in the window between Routemark looking at the branch and
    moving it. Only the compare-and-swap can catch that, and what it protects
    is the user's commit: without it the merge would move the branch off it.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)
    asked = merge_module._who_the_commit_is_by

    def commits_underneath(root):
        (repo / "the-user-was-quick.txt").write_text("mine\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "the user committed in the window")
        monkeypatch.setattr(merge_module, "_who_the_commit_is_by", asked)
        return asked(root)

    monkeypatch.setattr(merge_module, "_who_the_commit_is_by", commits_underneath)

    with pytest.raises(Problem) as raised:
        merged(account["run"])

    # Never a refusal: the branch moved again, and the next merge catches up on it afresh.
    assert "moved again" in raised.value.message
    assert f"routemark merge --run {account['run']}" in raised.value.next_action
    assert git(repo, "log", "-1", "--format=%s") == "the user committed in the window"
    assert (repo / "the-user-was-quick.txt").is_file(), "the user's commit was lost"
    assert "merge" not in kept(machine, account["run"])


def test_a_git_operation_half_finished_in_the_project_stops_the_merge(ready):
    """A merge in progress ends by moving this very branch, which would carry ours off with it.

    The target has not moved, so MERGE-1 has nothing to say; what is wrong is
    that somebody else's operation owns the branch and the index right now.
    """
    machine, repo = ready
    account, found, _ = attempt(ready)
    branch = account["target_branch"].removeprefix("refs/heads/")
    git(repo, "checkout", "-q", "-b", "other", account["start_commit"])
    (repo / "README.md").write_text("what the other branch says\n")
    git(repo, "commit", "-qam", "the other branch")
    git(repo, "checkout", "-q", branch)
    git(repo, "merge", "--no-ff", "--no-commit", "other", check=False)
    assert (repo / ".git" / "MERGE_HEAD").exists(), "no operation was left half done"
    assert head_of(repo) == account["start_commit"], "the target moved, which is a different test"

    with pytest.raises(Problem) as raised:
        merged(account["run"])

    assert "half finished" in raised.value.message
    assert head_of(repo) == account["start_commit"]
    assert "merge" not in kept(machine, account["run"])


def test_a_record_that_names_another_run_cannot_make_its_clean_up_remove_that_runs_work(ready):
    """MERGE-3: what is reclaimed is the run that was asked for, whatever its record says inside."""
    machine, _ = ready
    first, _, _ = attempt(ready)
    second, _ = go(ready)  # a live run: delegated, neither merged nor abandoned
    live_copy = machine / "state" / "work" / second["run"]
    assert live_copy.is_dir()
    record = machine / "state" / "runs" / first["run"] / "run.json"
    account = json.loads(record.read_text())
    account["run"] = second["run"]
    record.write_text(json.dumps(account))
    merge_module.abandon(first["run"], say=lambda _: None)
    assert live_copy.is_dir(), "abandoning one run removed another run's private copy"
    assert not (machine / "state" / "work" / first["run"]).exists()


# --- DELEG-8: a chain merges once, onto where the FIRST attempt started ------


def chain(ready, verdict="pass", findings=()):
    """A first attempt reviewed with findings, and a second that carried its session on."""
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    found = judge.capture(second["run"], say=lambda _: None)
    judge.record_verdict(second["run"], verdict, "controller: a-reviewer",
                         [{"text": text, "blocking": blocking} for text, blocking in findings],
                         tree=found["tree"], say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    return first, second, found


def test_a_resumed_attempt_merges_onto_where_the_first_attempt_started(ready):
    """MERGE-1: "the target must still be where the attempt started" -- the first attempt."""
    machine, repo = ready
    first, second, found = chain(ready)
    record, _ = merged(second["run"])
    assert record["tree"] == found["tree"]
    assert record["branch"] == first["target_branch"]
    assert git(repo, "rev-parse", record["commit"] + "^") == first["start_commit"]
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert git(repo, "rev-parse", record["branch"]) == record["commit"]


def test_the_one_copy_of_a_chain_is_reclaimed_exactly_once(ready):
    """Merging the last run of a chain takes back the chain's copy and its OWN leavings."""
    machine, _ = ready
    first, second, _ = chain(ready)
    work = machine / "state" / "work"
    assert (work / first["run"]).is_dir(), "the chain's copy is not under the first run's id"
    merged(second["run"])
    assert not (work / first["run"]).exists() and not (work / second["run"]).exists()
    removed = kept(machine, second["run"])["reclaimed"]["removed"]
    # The chain's copy, under the FIRST run's id, and this run's own store and export.
    assert str(work / first["run"]) in removed
    assert str(work / (second["run"] + judge.OBJECTS)) in removed
    assert str(work / (second["run"] + judge.JUDGED)) in removed
    assert merge_module.clean_up(say=lambda _: None)["removed"] == [], "something was removed twice"
    # And the earlier run, already superseded, has no copy left to take back:
    # only its own store and export, which were never the chain's.
    merge_module.abandon(first["run"], say=lambda _: None)
    assert str(work / first["run"]) not in kept(machine, first["run"])["reclaimed"]["removed"]


def test_a_chain_of_three_has_one_copy_reclaimed_once_by_whichever_run_merges(ready):
    from test_delegate import again, reviewed as reviewed_once
    machine, _ = ready
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    found = judge.capture(second["run"], say=lambda _: None)
    judge.record_verdict(second["run"], "fail", "controller: a-reviewer",
                         [{"text": "still not right", "blocking": True}],
                         tree=found["tree"], say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    third, _ = again(ready, second)
    found = judge.capture(third["run"], say=lambda _: None)
    judge.record_verdict(third["run"], "pass", "controller: a-reviewer", tree=found["tree"],
                         say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    work = machine / "state" / "work"
    assert sorted(p.name for p in work.iterdir() if judge.RUN_ID.fullmatch(p.name)) == [first["run"]]

    merged(third["run"])

    assert not (work / first["run"]).exists()
    assert str(work / first["run"]) in kept(machine, third["run"])["reclaimed"]["removed"]
    assert merge_module.clean_up(say=lambda _: None)["removed"] == []


def test_abandoning_the_last_live_run_of_a_chain_reclaims_the_chains_copy(ready):
    """The copy holds whatever the LAST attempt left, and abandoning says that is not wanted.

    Nothing of the earlier run goes with it: its judged tree is the exact tree
    in its own store, which it still merges from.
    """
    from test_delegate import again, reviewed as reviewed_once
    machine, _ = ready
    first = reviewed_once(ready, verdict="pass-with-findings", findings=(("a nit", False),))
    second, _ = again(ready, first)
    work = machine / "state" / "work"

    merge_module.abandon(second["run"], say=lambda _: None)

    assert not (work / first["run"]).exists(), "the chain's copy outlived its last attempt"
    assert (work / (first["run"] + judge.OBJECTS)).is_dir(), "the earlier run's own store went too"
    # And the second run's own ask folder (OBS-4), which is its own and goes with it.
    assert kept(machine, second["run"])["reclaimed"]["removed"] == sorted(
        [str(work / first["run"]), str(work / (second["run"] + asks.ASK))])
    # Judging the earlier run again needs the copy that is gone: a plain Problem.
    with pytest.raises(Problem) as raised:
        judge.capture(first["run"], say=lambda _: None)
    assert not isinstance(raised.value, Refusal)
    # Merging it from its own store still works, which is the work that was not lost.
    record, _ = merged(first["run"], accept=[(1, "read it, it is fine")])
    assert record["tree"] == kept(machine, first["run"])["judgement"]["tree"]


def test_clean_up_never_takes_a_copy_a_live_run_points_at_through_copy_of(ready):
    """MERGE-3: the first run is finished, the chain is not, and the copy carries its id."""
    from test_delegate import again, reviewed as reviewed_once
    machine, _ = ready
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    merge_module.abandon(first["run"], say=lambda _: None)
    work = machine / "state" / "work"

    merge_module.clean_up(say=lambda _: None)
    assert (work / first["run"]).is_dir(), "clean-up took the copy the live run is working in"
    assert Path(second["copy"]).is_dir()

    # And once the whole chain is finished it does come back.
    merge_module.abandon(second["run"], say=lambda _: None)
    assert not (work / first["run"]).exists()
    assert merge_module.clean_up(say=lambda _: None)["removed"] == []


def test_clean_up_keeps_a_copy_a_live_run_claims_even_when_its_own_record_has_gone(ready):
    """MERGE-3: "no run record owns it" is `copy_of`, not the working area's names.

    The chain's copy carries the first run's id. If that record goes missing,
    the copy still belongs to the run that is working in it, and taking it
    would be taking a delegate's work in progress.
    """
    from test_delegate import again, reviewed as reviewed_once
    machine, _ = ready
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    shutil.rmtree(machine / "state" / "runs" / first["run"])

    done = merge_module.clean_up(say=lambda _: None)

    assert (machine / "state" / "work" / first["run"]).is_dir(), \
        "clean-up took the copy a live run is working in, because its name is another run's"
    assert str(machine / "state" / "work" / first["run"]) not in done["removed"]


def test_disk_counts_a_chains_one_copy_once_against_its_project(ready):
    """MERGE-3: the copy is one directory and is counted once, on the project's row."""
    from test_delegate import again, reviewed as reviewed_once
    machine, repo = ready
    first = reviewed_once(ready)
    alone = [row for row in merge_module.disk() if row["project"] == str(repo.resolve())][0]
    second, _ = again(ready, first)
    rows = merge_module.disk()
    assert [row["project"] for row in rows] == [str(repo.resolve())], rows
    assert rows[0]["runs"] == 2
    # Two runs, one copy: the row grew by the second run's record, not by a second copy.
    copy_bytes = sum(f.stat().st_size for f in (machine / "state" / "work" / first["run"]).rglob("*")
                     if f.is_file())
    assert rows[0]["bytes"] < alone["bytes"] + copy_bytes


def test_the_run_whose_copy_was_carried_on_cannot_be_merged_on_its_own(ready):
    """Even one that passed with findings: the later run holds the work now."""
    machine, _ = ready
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready, verdict="pass-with-findings", findings=(("a nit", False),))
    second, _ = again(ready, first)
    with pytest.raises(Problem) as raised:
        merged(first["run"], accept=[(1, "read it, it is fine")])
    assert second["run"] in raised.value.next_action
    assert "merge" not in kept(machine, first["run"])


def test_clean_up_leaves_a_live_resumed_runs_copy_alone(ready):
    """MERGE-3: never the working area of a run that is neither merged nor abandoned."""
    machine, _ = ready
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    merge_module.clean_up(say=lambda _: None)
    assert (machine / "state" / "work" / first["run"]).is_dir()
    assert Path(second["copy"]).is_dir()


def test_abandoning_the_run_that_was_carried_on_leaves_the_live_copy_alone(ready):
    """Its own leavings go; the copy that carries its id, and that a live run works in, does not."""
    machine, _ = ready
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    merge_module.abandon(first["run"], say=lambda _: None)
    assert (machine / "state" / "work" / first["run"]).is_dir(), "the live chain's copy was removed"
    assert Path(second["copy"]).is_dir()
    assert not (machine / "state" / "work" / (first["run"] + judge.JUDGED)).exists()
    # Only its own leavings, under its own id, and not the copy that carries it.
    assert kept(machine, first["run"])["reclaimed"]["removed"] == sorted(
        str(machine / "state" / "work" / (first["run"] + suffix))
        for suffix in (judge.OBJECTS, judge.JUDGED, asks.ASK))


def test_disk_counts_only_directories_that_are_runs(ready):
    machine, repo = ready
    go(ready)
    stray = machine / "state" / "runs" / "not-a-run"
    stray.mkdir()
    (stray / "run.json").write_text(json.dumps({"project": "/somewhere/else"}))
    assert [row["project"] for row in merge_module.disk()] == [str(repo.resolve())]


def test_a_run_gets_its_judged_tree_back_once_the_attempt_that_carried_it_on_is_abandoned(ready):
    """Principle 1: abandoning the second attempt must not strand the first's reviewed work."""
    machine, repo = ready
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready, verdict="pass-with-findings", findings=(("a nit", False),))
    judged_first = kept(machine, first["run"])["judgement"]["tree"]
    second, _ = again(ready, first)
    merge_module.abandon(second["run"], say=lambda _: None)
    record, _ = merged(first["run"], accept=[(1, "read it, it is fine")])
    assert record["tree"] == judged_first
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == judged_first


def test_the_refusal_hands_the_user_the_whole_command_with_every_open_number_filled_in(ready):
    """Founder, 2026-09-19: the user must never have to work out what to run or what to pass.
    Only the reasons and their own name are left for them to type."""
    machine, repo = ready
    account, found, _ = with_a_credential(ready)  # two findings
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    command = raised.value.next_action
    assert f"routemark merge --run {account['run']}" in command
    assert ('--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1"' in command
            and '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2"' in command)
    assert f"--tree {found['tree']}" in command and '--cleared-by "$YOUR_NAME"' in command

    with pytest.raises(Refusal) as raised:  # one cleared: only the open one is asked for again
        merged(account["run"], cleared=[(1, "the fixture our own tests are built on")],
               cleared_by="Sam", tree=found["tree"])
    assert '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2"' in raised.value.next_action


# --- Q-12, MERGE-3: a view over the harness's own sessions -------------------


def test_sessions_lists_a_runs_harness_project_and_the_adapters_delete_command(ready):
    machine, repo = ready
    account, _ = go(ready)
    rows = merge_module.sessions()
    assert len(rows) == 1
    row = rows[0]
    assert row["harness"] == "opencode"
    assert row["session"] == account["session"]
    assert row["project"] == str(repo.resolve())
    assert row["runs"] == [account["run"]]
    assert row["last_used"] == account["ended"]
    assert row["copy_gone"] is False
    assert row["forget"] == f"opencode session delete {account['session']}"


def test_a_run_with_no_session_is_not_listed(ready):
    from test_delegate import edit_record
    machine, _ = ready
    account, _ = go(ready)
    edit_record(machine, account["run"], session=None)
    assert merge_module.sessions() == []


def test_a_resumed_chain_of_sessions_is_one_row_with_both_run_ids_in_order(ready):
    """DELEG-8: continuing a session shares one session id, so it is one row, not two."""
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    assert second["resumed"] is True and second["session"] == first["session"]

    rows = merge_module.sessions()

    assert len(rows) == 1
    assert rows[0]["session"] == first["session"]
    assert rows[0]["runs"] == [first["run"], second["run"]]
    assert rows[0]["last_used"] == second["ended"]


def test_copy_gone_is_false_while_the_copy_exists_and_true_once_it_is_merged(ready):
    account, found, _ = attempt(ready)
    assert merge_module.sessions()[0]["copy_gone"] is False
    merged(account["run"])
    assert merge_module.sessions()[0]["copy_gone"] is True


def test_copy_gone_is_true_once_the_attempt_is_abandoned(ready):
    account, _ = go(ready)
    merge_module.abandon(account["run"], say=lambda _: None)
    assert merge_module.sessions()[0]["copy_gone"] is True


def test_copy_gone_is_false_for_a_resumed_chain_while_the_carried_on_copy_still_exists(ready):
    """DELEG-8 renames the copy to the new run's id: the earlier id's own directory is gone,
    but the session's copy -- now under the later id -- is not, so the row is not copy_gone."""
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    assert merge_module.sessions()[0]["copy_gone"] is False


def test_sessions_ignores_a_directory_under_runs_that_is_not_a_run_id(ready):
    machine, repo = ready
    go(ready)
    stray = machine / "state" / "runs" / "not-a-run"
    stray.mkdir()
    (stray / "run.json").write_text(json.dumps({"harness": "opencode", "session": "ses_stray"}))
    assert len(merge_module.sessions()) == 1


def test_sessions_skips_a_record_that_cannot_be_read(ready):
    machine, repo = ready
    account, _ = go(ready)
    broken = machine / "state" / "runs" / "20260101T000000-abcdef"
    broken.mkdir()
    (broken / "run.json").write_text("not json at all")
    rows = merge_module.sessions()
    assert [row["runs"] for row in rows] == [[account["run"]]]


def test_a_credential_shaped_session_or_project_does_not_come_back_out_of_sessions(ready):
    """Everything a run's record holds passes through the redactor before `sessions` returns it."""
    from test_delegate import edit_record
    machine, _ = ready
    account, _ = go(ready)
    edit_record(machine, account["run"], session=SYNTHETIC_KEY, project=SYNTHETIC_KEY)

    rows = merge_module.sessions()

    dumped = json.dumps(rows)
    assert SYNTHETIC_KEY not in dumped
    assert rows[0]["session"] != SYNTHETIC_KEY and rows[0]["project"] != SYNTHETIC_KEY
    assert SYNTHETIC_KEY not in (rows[0]["forget"] or "")


def test_sessions_on_a_machine_with_no_state_is_empty():
    assert merge_module.sessions() == []


def test_merge_never_names_a_harness_of_its_own():
    """SETUP-3: adding a harness is adding a skill and an adapter; nothing else changes."""
    import ast
    import inspect

    from routemark import harnesses

    tree = ast.parse(inspect.getsource(merge_module))
    literals = {node.value for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    assert not literals & {adapter.NAME for adapter in harnesses.adapters()}


# --- the command line: `routemark disk --sessions` ---------------------------


def test_the_command_line_shows_sessions_as_json(ready, capsys):
    from routemark import cli
    account, _ = go(ready)
    assert cli.main(["disk", "--sessions", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["session"] == account["session"]


def test_the_command_line_shows_sessions_as_text_and_says_they_are_the_harnesss_own(ready, capsys):
    """It used to say "Routemark never deletes one", which the sandbox made untrue: a sandboxed
    attempt's reclaim takes the private home its sessions live in (the first real runs inside the
    sandbox, 2026-09-21). What is still true is that Routemark never reaches into where the
    harness keeps them, and the view says where a sandboxed project's sessions are instead."""
    from routemark import cli
    account, _ = go(ready)
    assert cli.main(["disk", "--sessions"]) == 0
    out = capsys.readouterr().out
    assert account["session"] in out
    assert "opencode" in out
    assert f"opencode session delete {account['session']}" in out
    assert "never reaches into where the harness keeps them" in out
    assert "run it yourself" in out


def test_the_command_line_says_plainly_when_there_are_no_sessions(machine, capsys):
    from routemark import cli
    assert cli.main(["disk", "--sessions"]) == 0
    assert "no" in capsys.readouterr().out.lower()


def test_disk_sessions_never_runs_the_forget_command(ready):
    from test_delegate import log_of
    from routemark import cli
    machine, _ = ready
    go(ready)
    cli.main(["disk", "--sessions"])
    assert "session delete" not in log_of(machine)


def test_merging_a_chain_leaves_nothing_of_its_earlier_attempts_behind(ready):
    """MERGE-3, found by a real run (2026-09-19): the earlier attempt of a merged chain is neither
    merged nor abandoned, so nothing would ever take its store, export and lock back."""
    machine, _ = ready
    first, second, _ = chain(ready)
    work = machine / "state" / "work"
    assert any(path.name.startswith(first["run"] + ".") for path in work.iterdir()), "nothing to prove"
    merged(second["run"])
    left = sorted(path.name for path in work.iterdir() if path.name.startswith((first["run"], second["run"])))
    assert left == [], f"the merged chain left these behind: {left}"
    assert "reclaimed" in kept(machine, first["run"])
    assert merge_module.clean_up(say=lambda _: None)["removed"] == []


def test_abandoning_the_last_attempt_keeps_the_earlier_attempts_judged_tree(ready):
    """The other way round: an abandoned successor gives the work back, so the earlier store stays."""
    machine, _ = ready
    first, second, _ = chain(ready)
    merge_module.abandon(second["run"], say=lambda _: None)
    assert (machine / "state" / "work" / (first["run"] + ".git")).is_dir()


def _carried_on_twice(ready):
    """A -> B -> C: each reviewed as a fail and carried on, C live."""
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    found = judge.capture(second["run"], say=lambda _: None)
    judge.record_verdict(second["run"], "fail", "controller: a-reviewer",
                         [{"text": "still not right", "blocking": True}], tree=found["tree"], say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    third, _ = again(ready, second)
    return first, second, third


def test_abandoning_the_middle_of_a_chain_does_not_hand_the_first_attempt_a_copy_the_last_is_using(ready):
    """JUDGE-1: A -> B -> C with C live. Abandoning B must not let A judge, or take back, C's work."""
    machine, _ = ready
    first, second, third = _carried_on_twice(ready)
    live_copy = machine / "state" / "work" / first["run"]  # the chain's copy keeps the first id
    merge_module.abandon(second["run"], say=lambda _: None)
    assert live_copy.is_dir(), "abandoning the middle attempt removed the copy the last one is using"
    with pytest.raises(Problem):
        judge.capture(first["run"], say=lambda _: None)
    with pytest.raises(Problem):
        merged(first["run"], waiver={"by": "Sam", "reason": "testing"})
    assert live_copy.is_dir()
    assert judge.capture(third["run"], say=lambda _: None)["tree"]  # the live attempt is unaffected


def test_an_earlier_attempt_gets_its_work_back_only_once_the_abandoned_one_has_been_reclaimed(ready):
    """An attempt marked abandoned whose copy has not been taken away yet still holds the copy."""
    machine, _ = ready
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    record = machine / "state" / "runs" / second["run"] / "run.json"
    account = json.loads(record.read_text())
    account["abandoned"] = {"at": "2026-09-19T00:00:00+00:00"}  # marked, the reclaim not yet done
    record.write_text(json.dumps(account))
    with pytest.raises(Problem):
        judge.capture(first["run"], say=lambda _: None)


# --- Q-10: what walks `runs/` reads a record through the guarded reader -------
#
# `clean_up`, `disk` and `sessions` each walked `runs/` and read `run.json`
# themselves. On an open project a delegate can reach the state home, so a
# record directory can be a LINK to a file nobody put there, holding whatever
# its author wanted a reader to believe. `judge._read` refuses to follow one;
# these three did not, and the worst of it was clean-up believing a forged
# "direct" record and taking away a live delegate's private copy.


def _a_forged_record_in_place_of(machine, run_id: str, account: dict) -> Path:
    """Put a link to a record outside the home where `run_id`'s own record is."""
    outside = machine / "outside-the-home" / run_id
    outside.mkdir(parents=True, exist_ok=True)
    (outside / "run.json").write_text(json.dumps(account))
    where = machine / "state" / "runs" / run_id
    if where.exists():
        shutil.rmtree(where)
    where.parent.mkdir(parents=True, exist_ok=True)
    where.symlink_to(outside, target_is_directory=True)
    return where


def test_clean_up_keeps_a_live_runs_copy_when_its_record_is_one_it_cannot_read(ready):
    """MERGE-3: a working area is never taken away on the word of a record read unsafely."""
    machine, repo = ready
    live, _ = go(ready)
    copy_dir = Path(live["copy"])
    assert copy_dir.is_dir(), "the delegate's copy is not there to begin with"
    # Q-17's shape: a "direct" run owns nothing in the working area, so a
    # forged one makes clean-up think the copy belongs to nobody.
    _a_forged_record_in_place_of(machine, live["run"], {"direct": {"kind": "planted"}})

    merge_module.clean_up(say=lambda _: None)

    assert copy_dir.is_dir(), "clean-up removed a live run's copy on the word of a forged record"


def test_disk_does_not_print_a_project_out_of_a_record_it_cannot_read(ready):
    machine, repo = ready
    live, _ = go(ready)
    _a_forged_record_in_place_of(machine, live["run"],
                                 {"project": "/a/path/the/link/author/chose"})

    rows = merge_module.disk()

    assert not any(row["project"] == "/a/path/the/link/author/chose" for row in rows), rows


def test_sessions_leaves_out_a_record_it_cannot_read(ready):
    machine, repo = ready
    live, _ = go(ready)
    _a_forged_record_in_place_of(machine, live["run"],
                                 {"harness": "opencode", "session": "planted-session"})

    assert not [row for row in merge_module.sessions() if row["session"] == "planted-session"]


# --- what a refusal and the sessions view tell the user to run (the real runs, 2026-09-21) ---


def _options_under_their_command(said: str) -> list[tuple[str, str]]:
    """Every `--option` the text offers, paired with the routemark command it reads as belonging to.

    A reader takes an option to belong to the last command named before it. That is what a
    Controller did on the first real runs inside the sandbox.
    """
    import re

    pairs, command = [], None
    for found in re.finditer(r"routemark ([a-z-]+)|(--[a-z-]+)", said):
        if found.group(1):
            command = found.group(1)
        elif command is not None:
            pairs.append((command, found.group(2)))
    return pairs


def test_every_option_a_merge_refusal_offers_belongs_to_the_command_it_reads_as_being_on(ready):
    """The user should never have to work out a command: Routemark prints the exact one.

    The first real runs inside the sandbox (2026-09-21) followed the MERGE-2 refusal exactly and
    got `unrecognized arguments`: it offered `--accept <number>:<reason>` in the same breath as
    `routemark verdict`, where that option does not exist. It is on `routemark merge`.
    """
    from routemark import cli

    account, _, _ = attempt(ready, verdict=None)  # judged, no verdict: MERGE-2 refuses and says what to do
    with pytest.raises(Refusal) as raised:
        merged(account["run"])

    parser = cli._parser()
    takes = {name: {string for action in sub._actions for string in action.option_strings}
             for name, sub in parser._subparsers._group_actions[0].choices.items()}
    offered = _options_under_their_command(raised.value.next_action)
    assert offered, "the refusal offers no option at all: " + raised.value.next_action
    for command, option in offered:
        assert option in takes.get(command, set()), (
            f"the refusal offers `{option}` where it reads as being on `routemark {command}`, "
            f"which does not take it:\n{raised.value.next_action}")


def test_the_sessions_view_does_not_promise_a_session_routemark_itself_took_away(ready):
    """A sandboxed chain keeps its harness session in a private home inside the attempt's own work
    area, and reclaiming the attempt takes it. `disk --sessions` used to say Routemark never deletes
    one and offer a delete command for it (the first real runs inside the sandbox, 2026-09-21)."""
    from routemark import cli

    import contextlib
    import io

    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        cli._disk_sessions([{"harness": "opencode", "session": "ses_gone", "project": "/a/project",
                             "runs": ["20260922T000000-aaaaaa"], "last_used": "2026-09-22T00:00:00+00:00",
                             "copy_gone": True, "forget": "opencode session delete ses_gone"}], as_json=False)
    whole = printed.getvalue()
    assert "Routemark never deletes one" not in whole, \
        "it still promises what a sandboxed attempt's reclaim has already broken"
    assert "sandboxed" in whole.lower(), "it does not say where a sandboxed project's sessions go"


def test_the_verdict_command_carries_the_judged_tree_only_in_an_object_ids_shape():
    """The tree comes out of the run's record: printed in a runnable command only when it has the shape of a
    git object id, 40 or 64 hex characters; otherwise the command carries a named blank and says what it is."""
    for tree in ("a" * 40, "0123456789abcdef" * 4):
        said = merge_module.a_verdict_in_words("20261018T010203-abcdef", {"tree": tree})
        assert f"--tree {tree}`" in said and "$TREE" not in said, said
    for tree in ("a" * 39, "g" * 40, "a" * 40 + "; touch x", "a" * 50, None, 7):
        said = merge_module.a_verdict_in_words("20261018T010203-abcdef", {"tree": tree})
        assert '--tree "$TREE"`' in said, said
        assert "$TREE is the judged tree's id as `routemark judge` printed it" in said, said
        assert "touch x" not in said, said
