"""Every printed merge command carries every acceptance and clearing that merge still needs: `runs`, `progress`, the console.

The round that becomes 0.1.0b25, track A. Two things, both the founder's of 2026-10-08:

- a check that did not pass is accepted on the merge (MERGE-2, JUDGE-4), so the merge line `runs` and
  `progress` print, the waiver line, and the console's commands each carry a blank for each one, unless the
  branch is known to have moved, where the checks that count are the combined tree's;
- `routemark runs`, for a judged run with an open credential finding (his yes; ROU-104): in place of "To
  merge it (the Controller's)", the two sentences he agreed, with the user's own in-person command carrying
  the clearing and every acceptance the review still needs. The console's entry already knew that state, and
  `runs` reads it with the same reading (`runs.the_credential_findings_in_force`), never a second one.

One builder spells all of those words, `merge.the_words_of_a_merge`. Driven through the command line on a
pretend machine whose project path has a space, and in-process over planted records for the console.
"""

from __future__ import annotations

import json
import os
import pty
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import cli, console, merge, runs

from test_console import (CLEAN, ONE_HIT, TWO_REVIEW_FINDINGS, by_run, caught_up, git, judged,  # noqa: F401
                          land_something, on_the_repository, plant, review, rid)
from test_discover import machine  # noqa: F401  (fixture)
from test_open_runs import KEYS, block_of, pasted, progress_tail, runs_said, waiting
from test_project import repo  # noqa: F401  (fixture)
from test_r1005_b import pastes

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

PASSES = "test -f delegate-output.txt"
DOES_NOT_PASS = "test -f nobody-wrote-this.txt"
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository

HOLDS = "A credential finding the delegate brought in holds this merge until you clear it, in person and with a reason."
A_CHECKS_BLANK = ("stands for why that check not passing is acceptable, in your words, and goes in place of the "
                  "variable.")


@pytest.fixture
def ready(tmp_path):
    """A pretend machine with the fake harness and one project whose path has a space."""
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name="my project")
    assert routemark.add_project(machine, repo).returncode == 0
    return machine, repo


def a_judged_run(machine, repo, checks=(), verdict="pass", findings=(), leak=False):
    """One run on a project with these checks, judged and reviewed; `leak` leaves a credential in its result."""
    if checks:
        routemark.set_checks(repo, list(checks))
    done, account = routemark.delegate(machine, repo)
    assert account is not None, done.stdout + done.stderr
    if leak:
        (Path(account["copy"]) / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    if verdict is not None:
        done, _ = routemark.verdict(machine, account["run"], verdict, tree=found["tree"], findings=findings)
        assert done.returncode == 0, done.stdout + done.stderr
    return account["run"], found["tree"]


def pasted_in_person(machine, command: str, **variables) -> subprocess.CompletedProcess:
    """A printed command pasted by the user at a terminal of their own (AUTO-4), `routemark` being this checkout's."""
    pastes(command)
    env = {**machine.env(), **variables, "THE_PYTHON": sys.executable}
    if os.environ.get("PYTHONPATH"):
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    script = 'routemark() { "$THE_PYTHON" -m routemark "$@"; }\n' + command + "\n"
    ours, theirs = pty.openpty()
    try:
        return subprocess.run(["sh", "-c", script], env=env, cwd=machine.tmp, capture_output=True, text=True,
                              stdin=theirs, timeout=120)
    finally:
        os.close(theirs)
        os.close(ours)


# --- `runs` and `progress`: a check that did not pass ------------------------------------------------


def test_the_merge_line_of_a_passed_run_has_a_blank_for_each_check_that_did_not_pass_and_merges(ready):
    machine, repo = ready
    run_id, _ = a_judged_run(machine, repo, checks=[PASSES, DOES_NOT_PASS])

    (entry,) = waiting(machine)
    merge_line = f'routemark merge --run {run_id} --accept-check 2:"$WHY_CHECK_2"'
    assert entry["fact"] == "pass" and entry["controller_command"] == merge_line
    block = block_of(runs_said(machine), run_id)
    assert f"To merge it (the Controller's): {merge_line}\n    $WHY_CHECK_2 {A_CHECKS_BLANK}" in block, block
    assert progress_tail(machine, run_id, 3)[:2] == [f"To merge it (the Controller's): {merge_line}",
                                                     f"  $WHY_CHECK_2 {A_CHECKS_BLANK}"]

    done = pasted(machine, merge_line, WHY_CHECK_2="that file is made by the release")
    assert done.returncode == 0, "the merge line `runs` printed met a stop:\n" + done.stdout + done.stderr
    assert [one["check"] for one in routemark.run_record(machine, run_id)["merge"]["accepted_checks"]] == [2]


def test_the_waiver_line_of_a_run_nobody_reviewed_has_a_blank_for_each_check_too(ready):
    """His 6 A: a waiver does not cover a check, so the user's own command carries one as well."""
    machine, repo = ready
    run_id, tree = a_judged_run(machine, repo, checks=[DOES_NOT_PASS], verdict=None)

    (entry,) = waiting(machine)
    waiver_line = (f'routemark merge --run {run_id} --accept-check 1:"$WHY_CHECK_1" --waive-review '
                   '--waived-by "$YOUR_NAME" --reason "$WHY"')
    assert entry["fact"] == "no review" and entry["waiver_command"] == waiver_line
    assert entry["controller_command"].startswith(f'routemark verdict --run {run_id} "$VERDICT"')
    block = block_of(runs_said(machine), run_id)
    assert f"To merge it without a review (yours, in person): {waiver_line}" in block, block
    assert f"    $WHY_CHECK_1 {A_CHECKS_BLANK}" in block, block

    done = pasted_in_person(machine, waiver_line, YOUR_NAME="Sam Example", WHY="I read the patch myself",
                            WHY_CHECK_1="that file is made by the release")
    assert done.returncode == 0, "the waiver line `runs` printed met a stop:\n" + done.stdout + done.stderr
    assert routemark.run_record(machine, run_id)["merge"]["waiver"]["by"] == "Sam Example"


def test_after_the_branch_moved_the_merge_line_asks_for_no_check_to_be_accepted(ready):
    """The checks that count are then the combined tree's, and this one passes there."""
    machine, repo = ready
    run_id, _ = a_judged_run(machine, repo, checks=["test -f landed.txt"])
    assert routemark.run_record(machine, run_id)["judgement"]["checks"][0]["exit_code"] == 1
    (Path(repo) / "landed.txt").write_text("the user's own work\n")
    git(Path(repo), "add", "--", "landed.txt")
    git(Path(repo), "commit", "-q", "-m", "landed meanwhile")

    (entry,) = waiting(machine)
    assert entry["controller_command"] == f"routemark merge --run {run_id}"
    done = pasted(machine, entry["controller_command"])
    assert done.returncode == 0, done.stdout + done.stderr


# --- `runs` and `progress`: a judged run with an open credential finding (ROU-104) --------------------


def test_a_passed_run_with_an_open_credential_finding_is_the_users_to_clear_in_person(ready):
    machine, repo = ready
    run_id, tree = a_judged_run(machine, repo, checks=[DOES_NOT_PASS], verdict="pass-with-findings",
                                findings=["the error message could be clearer"], leak=True)

    (entry,) = waiting(machine)
    clearing = (f'routemark merge --run {run_id} --accept 1:"$WHY_1" --accept-check 1:"$WHY_CHECK_1" '
                '--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" --clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2" '
                f'--cleared-by "$YOUR_NAME" --tree {tree}')
    assert entry["fact"] == "pass-with-findings"
    assert entry["controller_command"] is None, "the Controller cannot clear a credential finding"
    assert entry["clearing_command"] == clearing

    lines = [line.strip() for line in block_of(runs_said(machine), run_id).splitlines()]
    at = lines.index(HOLDS)
    assert lines[at - 1].startswith("Its review said pass with findings, recorded ")
    assert lines[at + 1] == f"To clear it and merge (yours, in person): {clearing}"
    assert lines[at + 2:at + 5] == [
        "$WHY_1 stands for why that finding of the review does not block, in your words, and goes in place of "
        "the variable.",
        f"$WHY_CHECK_1 {A_CHECKS_BLANK}",
        "$WHY_NOT_A_CREDENTIAL_1 and $WHY_NOT_A_CREDENTIAL_2 stand for your reason each of those findings is not "
        "a credential, and $YOUR_NAME for your own name. Each goes in place of its variable."]
    assert lines[-1] == f"To abandon it (the Controller's): routemark abandon --run {run_id}"
    assert not any(line.startswith("To merge it (the Controller's)") for line in lines), lines
    assert [line.strip() for line in progress_tail(machine, run_id, len(lines) - 2)] == lines[2:], \
        "`progress` ends on the same lines"

    done = pasted_in_person(machine, clearing, YOUR_NAME="Sam Example", WHY_1="it reads well enough",
                            WHY_CHECK_1="that file is made by the release",
                            WHY_NOT_A_CREDENTIAL_1="a test fixture, not a key",
                            WHY_NOT_A_CREDENTIAL_2="the same fixture")
    assert done.returncode == 0, "the clearing line `runs` printed met a stop:\n" + done.stdout + done.stderr
    assert [one["number"] for one in routemark.run_record(machine, run_id)["merge"]["cleared"]] == [1, 2]


def test_every_entry_has_the_clearing_command_key_and_it_is_null_where_nothing_is_cleared(ready):
    machine, repo = ready
    a_judged_run(machine, repo)
    (entry,) = waiting(machine)  # `waiting` asserts the keys are exactly KEYS
    assert "clearing_command" in KEYS
    assert entry["clearing_command"] is None and entry["controller_command"].startswith("routemark merge --run ")


def test_runs_reads_an_open_credential_finding_with_the_consoles_own_reading(machine, repo, capsys):  # noqa: F811
    """Not moved: the clearing, in person. Moved with no catch-up, or a tip that cannot be read: the plain merge."""
    held = on_the_repository(repo, given_review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS))
    plant(rid(1), held)
    plant(rid(2), judged(scan=ONE_HIT, review=review("pass"), project="/nowhere/at/all",
                         target_branch="refs/heads/main"))
    told = console.attention()
    listed = by_run(runs.waiting_for_a_decision())
    credential = by_run(told["credential_findings"])
    assert credential[rid(1)]["whose"] == console.IN_PERSON
    assert listed[rid(1)]["clearing_command"] == credential[rid(1)]["command"], "one reading, one command"
    assert listed[rid(1)]["controller_command"] is None
    assert credential[rid(2)]["whose"] == console.THE_CONTROLLERS, "a tip that cannot be read is not 'not moved'"
    assert listed[rid(2)]["clearing_command"] is None
    assert listed[rid(2)]["controller_command"] == credential[rid(2)]["command"] == f"routemark merge --run {rid(2)}"
    assert by_run(told["review"]) == listed, "the console's review list is the entry `runs` lists"

    land_something(repo)
    moved = by_run(runs.waiting_for_a_decision())[rid(1)]
    assert moved["clearing_command"] is None, "a clearing naming the judged tree would be refused after a move"
    assert moved["controller_command"] == by_run(console.attention()["credential_findings"])[rid(1)]["command"]


# --- the console's commands -----------------------------------------------------------------------------


def with_a_check_that_did_not_pass(account: dict) -> dict:
    account["judgement"]["checks"] = [{"command": "pytest -q", "exit_code": 0, "seconds": 1.0, "output": ""}]
    account["judgement"]["hidden_checks"] = [{"command": "npm test", "exit_code": None, "seconds": 0.1,
                                              "could_not_run": "it could not be started"}]
    return account


def test_the_consoles_clearing_command_carries_a_blank_for_each_check_that_did_not_pass(machine, repo):  # noqa: F811
    plant(rid(1), with_a_check_that_did_not_pass(
        on_the_repository(repo, given_review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS[:1]))))
    entry = by_run(console.attention()["credential_findings"])[rid(1)]
    assert entry["command"] == (
        f'routemark merge --run {rid(1)} --accept 1:"$WHY_1" --accept-check 2:"$WHY_CHECK_2" '
        f'--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" --cleared-by "$YOUR_NAME" --tree {entry["tree"]}')
    pastes(entry["command"])


def test_the_consoles_commands_for_a_moved_branch_ask_for_no_check_to_be_accepted(machine, repo):  # noqa: F811
    """`branch_moved`, the moved credential entry and the review entry: the combined tree's checks count."""
    plant(rid(1), with_a_check_that_did_not_pass(on_the_repository(repo)))
    told = console.attention()
    assert by_run(told["credential_findings"])[rid(1)]["command"].startswith(
        f'routemark merge --run {rid(1)} --accept-check 2:"$WHY_CHECK_2" --clear-credential 1:')
    land_something(repo)
    told = console.attention()
    plain = f"routemark merge --run {rid(1)}"
    assert by_run(told["branch_moved"])[rid(1)]["command"] == plain
    assert by_run(told["credential_findings"])[rid(1)]["command"] == plain
    assert by_run(told["review"])[rid(1)]["controller_command"] == plain


def test_the_waiver_line_of_a_run_nobody_reviewed_is_the_same_in_the_console_and_in_runs_after_a_move(machine, repo):  # noqa: F811
    """The console reads where the branch is for a run whose waiver turns on it, as `runs` does: one entry."""
    nobody = with_a_check_that_did_not_pass(on_the_repository(repo, scan=CLEAN))
    del nobody["review"]
    plant(rid(1), nobody)
    waiver = f'routemark merge --run {rid(1)} --waive-review --waived-by "$YOUR_NAME" --reason "$WHY"'
    with_the_check = waiver.replace(" --waive-review", ' --accept-check 2:"$WHY_CHECK_2" --waive-review')
    assert by_run(console.attention()["review"])[rid(1)]["waiver_command"] == with_the_check
    assert by_run(runs.waiting_for_a_decision())[rid(1)]["waiver_command"] == with_the_check
    land_something(repo)
    assert by_run(runs.waiting_for_a_decision())[rid(1)]["waiver_command"] == waiver
    assert by_run(console.attention()["review"])[rid(1)]["waiver_command"] == waiver


def test_the_consoles_review_entry_reads_where_the_branch_is_once_with_the_other_lists(machine, repo, monkeypatch):  # noqa: F811
    plant(rid(1), with_a_check_that_did_not_pass(on_the_repository(repo)))
    asked = []
    reads = merge._where_the_branch_is

    def counted(root, branch):
        asked.append(branch)
        return reads(root, branch)

    monkeypatch.setattr(merge, "_where_the_branch_is", counted)
    told = console.attention()
    assert by_run(told["review"])[rid(1)]["clearing_command"] == by_run(told["credential_findings"])[rid(1)]["command"]
    assert len(asked) == 1, "where the branch is was read more than once for one run"


# --- the console's page: what each named blank stands for -----------------------------------------------


def test_the_page_says_what_a_checks_blank_stands_for_and_never_calls_it_a_finding():
    from test_open_runs import _entry, _the_page_on

    checks_only = 'routemark merge --run r3 --accept-check 2:"$WHY_CHECK_2"'
    both = 'routemark merge --run r4 --accept 1:"$WHY_1" --accept-check 2:"$WHY_CHECK_2"'
    waiver = 'routemark merge --run r5 --accept-check 1:"$WHY_CHECK_1" --waive-review'
    out = _the_page_on([_entry("r3", "pass", controller=checks_only),
                        _entry("r4", "pass-with-findings", controller=both),
                        _entry("r5", "no review", controller="routemark verdict --run r5", waiver=waiver),
                        _entry("r6", "pass", controller="routemark merge --run r6")])
    notes = {run: " ".join(detail["notes"]) for run, detail in out["details"].items()}
    a_check = ("Each check that did not pass is accepted on the merge, by the number the judgement gave it: each "
               "$WHY_CHECK stands for why that check not passing is acceptable, in your words, and goes in place "
               "of the variable.")
    a_finding = "Each finding of the review that does not block is accepted on the merge"
    assert a_check in notes["r3"] and a_finding not in notes["r3"], notes["r3"]
    assert a_check in notes["r4"] and a_finding in notes["r4"], notes["r4"]
    assert a_check in notes["r5"], notes["r5"]
    assert a_check not in notes["r6"] and a_finding not in notes["r6"], notes["r6"]


def test_the_page_shows_a_review_entrys_own_clearing_command_as_the_users_in_person():
    """Where the page has no credential entry to show in its place, the review entry still says whose it is."""
    from test_open_runs import _entry, _the_page_on

    clearing = ('routemark merge --run r7 --accept-check 1:"$WHY_CHECK_1" --clear-credential '
                '1:"$WHY_NOT_A_CREDENTIAL_1" --cleared-by "$YOUR_NAME" --tree 3f')
    out = _the_page_on([{**_entry("r7", "pass"), "clearing_command": clearing}])
    detail = out["details"]["r7"]
    assert [(command["text"], command["whose"]) for command in detail["commands"]] == [
        (clearing, "person"), ("routemark abandon --run r7", "controller")]
    assert detail["commands"][0]["label"].endswith(": clear it and merge"), detail["commands"][0]
    assert HOLDS in detail["notes"], detail["notes"]
    assert any("each $WHY_CHECK stands for" in note for note in detail["notes"]), detail["notes"]
