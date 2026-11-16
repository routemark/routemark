"""A check that did not pass is accepted on the merge (MERGE-2 and JUDGE-4 as the founder reworded them, 2026-10-08).

His decision (4 B): "the code is made true". The setup skill had the Controller tell the user "so a
change that breaks a test never merges" while a merge read the review only, and a merge went through
that day with every check red. So: a check that did not exit 0 on the judged result is accepted on the
merge, with a reason, as a finding is, and until each one is nothing merges. One that could not run at
all is accepted the same way (5 A), and his own waiver of a review does not cover one (6 A).

The guarantee itself is held in `tests/charter/test_merge_2_failed_check_guarantees.py`, through the
command line. These are the words and the edges, driven the way `tests/test_merge.py` drives the module
and `tests/test_r1005_a2.py` tests a printed command: every sentence here was shown to him and agreed
(`docs/requirements.md`, "The failed check's own sentences"), so the words are asserted word for word.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from routemark import cli, credentials, judge, merge as merge_module
from routemark.errors import Problem, Refusal
from test_delegate import A_REVIEWING_HARNESS, A_REVIEWING_MODEL, go, hidden_file, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixture)
from test_judge import set_checks
from test_merge import SYNTHETIC_KEY, attempt, git, kept, merged
from test_project import repo  # noqa: F401  (fixture)
from test_r1005_a2 import assert_it_pastes, commands_in, pasted

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

PASSES = "test -f delegate-output.txt"
DOES_NOT_PASS = "test -f nobody-wrote-this.txt"
NOR_DOES_THIS = "test -f nor-this-one.txt"

THE_RULE = ("A run merges only after a review has passed the result that was judged and every finding it raised "
            "has been accepted, or after the user has waived the review in person; and, either way, only after "
            "every check that did not pass has been accepted with a reason.")


def with_checks(ready, commands, **given):
    """One run on a project with these checks, delegated, judged and reviewed. (account, judgement, said)."""
    _, repo = ready
    set_checks(repo, commands)
    return attempt(ready, **given)


def stopped(run_id, **given) -> Refusal:
    with pytest.raises(Refusal) as raised:
        merged(run_id, **given)
    assert raised.value.requirement == "MERGE-2"
    return raised.value


# --- the stop's words, as they were shown to the founder ---------------------------------------------


def test_the_stop_names_each_check_nobody_accepted_and_fills_in_the_merge(ready):
    machine, repo = ready
    account, found, _ = with_checks(ready, [DOES_NOT_PASS, PASSES, NOR_DOES_THIS])
    run = account["run"]

    stop = stopped(run)

    assert stop.message == (
        f"run {run} cannot merge because 2 of its checks did not pass on the judged result and have not been "
        f"accepted: 1 (`{DOES_NOT_PASS}`, exit code 1), 3 (`{NOR_DOES_THIS}`, exit code 1). Nothing was merged. "
        + THE_RULE)
    assert stop.next_action == (
        "Accept each one on the merge, by the number the judgement gave it: "
        f'`routemark merge --run {run} --accept-check 1:"$WHY_CHECK_1" --accept-check 3:"$WHY_CHECK_3"`, '
        "where each $WHY_CHECK stands for why that check not passing is acceptable, in your words.")
    (command,) = commands_in(stop.next_action)
    assert_it_pastes(command)
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert "merge" not in kept(machine, run)


def test_one_check_is_said_in_the_singular_and_the_command_pasted_merges(ready):
    machine, _ = ready
    account, _, _ = with_checks(ready, [PASSES, DOES_NOT_PASS])
    run = account["run"]

    stop = stopped(run)

    assert stop.message.startswith(
        f"run {run} cannot merge because 1 of its checks did not pass on the judged result and has not been "
        f"accepted: 2 (`{DOES_NOT_PASS}`, exit code 1). Nothing was merged. ")
    assert stop.next_action == (
        "Accept it on the merge, by the number the judgement gave it: "
        f'`routemark merge --run {run} --accept-check 2:"$WHY_CHECK_2"`, '
        "where $WHY_CHECK_2 stands for why that check not passing is acceptable, in your words.")
    (command,) = commands_in(stop.next_action)
    done = pasted(command, WHY_CHECK_2="that file is made by the release, not by this task")
    assert done.returncode == 0, done.stdout + done.stderr
    (accepted,) = kept(machine, run)["merge"]["accepted_checks"]
    assert (accepted["check"], accepted["reason"]) == (2, "that file is made by the release, not by this task")


def test_a_check_that_could_not_run_is_said_as_that_and_accepted_the_same_way(ready, monkeypatch):
    """The founder's 5 A: it has no exit code, and it is not exempt."""
    machine, repo = ready
    set_checks(repo, ["exec sleep 30"])
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 0.5)
    account, found, _ = attempt(ready)
    assert found["checks"][0]["exit_code"] is None, "the check ran after all, so this proves nothing"
    run = account["run"]

    stop = stopped(run)

    assert "1 (`exec sleep 30`, could not run)" in stop.message, stop.message
    record, said = merged(run, accept_check=[(1, "it hangs on this machine and passes in CI")])
    assert [entry["check"] for entry in record["accepted_checks"]] == [1]
    assert "Check 1 (`exec sleep 30`, could not run) accepted -- it hangs on this machine and passes in CI" in said


def test_the_one_rule_sentence_is_said_for_every_reason_the_stop_gives(ready):
    nobody, _, _ = attempt(ready, verdict=None)
    assert stopped(nobody["run"]).message.endswith(". Nothing was merged. " + THE_RULE)
    failed, _, _ = attempt(ready, verdict="fail", findings=[{"text": "it is wrong", "blocking": True}])
    assert stopped(failed["run"]).message.endswith(". Nothing was merged. " + THE_RULE)
    open_findings, _, _ = attempt(ready, verdict="pass-with-findings",
                                  findings=[{"text": "a name could be clearer", "blocking": False}])
    assert stopped(open_findings["run"]).message.endswith(". Nothing was merged. " + THE_RULE)


# --- one stop at a time, and every command printed is all that merge needs ----------------------------


def test_under_the_reviews_stop_every_merge_command_has_a_blank_for_each_check(ready):
    """The review is asked first. Its commands carry the checks too, so following one meets no second stop."""
    machine, _ = ready
    account, found, _ = with_checks(ready, [PASSES, DOES_NOT_PASS], verdict=None)
    run = account["run"]

    stop = stopped(run)

    assert "nobody has reviewed it" in stop.message, "the review's part is asked first"
    said = stop.next_action
    verdict, accept, waive = commands_in(said)
    assert verdict.startswith(f"routemark verdict --run {run} ")
    assert accept == f'routemark merge --run {run} --accept 1:"$WHY_1" --accept-check 2:"$WHY_CHECK_2"'
    assert waive == (f'routemark merge --run {run} --accept-check 2:"$WHY_CHECK_2" --waive-review '
                     '--waived-by "$YOUR_NAME" --reason "$WHY"')
    assert said.endswith(
        f" 1 of its checks did not pass on the judged result: 2 (`{DOES_NOT_PASS}`, exit code 1). A merge needs "
        "it accepted with a reason, whatever the review says; each merge command here has a blank for it, "
        "where $WHY_CHECK_2 stands for why that check not passing is acceptable, in your words."), said
    for command in (verdict, accept, waive):
        assert_it_pastes(command)
    assert credentials.redact(said) == said, "the remover every printed line goes through changes the line"

    done = pasted(waive, YOUR_NAME="Sam Example", WHY="I read the patch myself",
                  WHY_CHECK_2="that file is made by the release")
    assert done.returncode == 0, "following the stop's own command met a second stop:\n" + done.stdout + done.stderr
    assert kept(machine, run)["merge"]["waiver"]["by"] == "Sam Example"


def test_under_the_reviews_stop_two_checks_are_said_in_the_plural(ready):
    account, _, _ = with_checks(ready, [DOES_NOT_PASS, NOR_DOES_THIS], verdict="pass-with-findings",
                                findings=[{"text": "a name could be clearer", "blocking": False}])
    run = account["run"]

    said = stopped(run).next_action

    assert (f'`routemark merge --run {run} --accept 1:"$WHY_1" --accept-check 1:"$WHY_CHECK_1" '
            '--accept-check 2:"$WHY_CHECK_2"`') in said, said
    assert said.endswith(
        f" 2 of its checks did not pass on the judged result: 1 (`{DOES_NOT_PASS}`, exit code 1) and "
        f"2 (`{NOR_DOES_THIS}`, exit code 1). A merge needs each one accepted with a reason, whatever the review "
        "says; each merge command here has a blank for each, where each $WHY_CHECK stands for why that check "
        "not passing is acceptable, in your words."), said


def test_the_checks_stop_prints_the_merge_as_it_was_asked_with_a_blank_for_each_check_left(ready):
    """What was given is kept: an acceptance is this call's argument and nothing else keeps it."""
    machine, _ = ready
    account, _, _ = with_checks(ready, [DOES_NOT_PASS, NOR_DOES_THIS], verdict="pass-with-findings",
                                findings=[{"text": "a name could be clearer", "blocking": False}])
    run = account["run"]

    stop = stopped(run, accept=[(1, "renaming it is a separate job")],
                   accept_check=[(2, "that one is the release's")])

    assert "1 of its checks did not pass on the judged result and has not been accepted: 1 (" in stop.message
    (command,) = commands_in(stop.next_action)
    assert command == (f"routemark merge --run {run} --accept '1:renaming it is a separate job' "
                       "--accept-check '2:that one is the release'\"'\"'s' --accept-check 1:\"$WHY_CHECK_1\"")
    assert_it_pastes(command)
    done = pasted(command, WHY_CHECK_1="nor is this one in the task")
    assert done.returncode == 0, "following the stop's own command met a second stop:\n" + done.stdout + done.stderr
    record = kept(machine, run)["merge"]
    assert [(entry["finding"], entry["reason"]) for entry in record["accepted"]] == [
        (1, "renaming it is a separate job")]
    assert [(entry["check"], entry["reason"]) for entry in record["accepted_checks"]] == [
        (2, "that one is the release's"), (1, "nor is this one in the task")]


def test_a_waiver_does_not_cover_a_check_and_the_stop_keeps_the_waiver_that_was_given(ready):
    """The founder's 6 A. The waiver skips the review's part of the stop and not the checks' part."""
    machine, _ = ready
    account, _, _ = with_checks(ready, [DOES_NOT_PASS], verdict="fail",
                                findings=[{"text": "it is wrong", "blocking": True}])
    run = account["run"]

    stop = stopped(run, waiver={"by": "Sam", "reason": "I read it myself"})

    assert "1 of its checks did not pass on the judged result and has not been accepted" in stop.message
    (command,) = commands_in(stop.next_action)
    assert command == (f"routemark merge --run {run} --accept-check 1:\"$WHY_CHECK_1\" --waive-review "
                       "--waived-by Sam --reason 'I read it myself'")
    done = pasted(command, WHY_CHECK_1="that file is made by the release")
    assert done.returncode == 0, done.stdout + done.stderr
    assert kept(machine, run)["merge"]["waiver"]["by"] == "Sam"


# --- an acceptance of a check is shaped and checked as a finding's is ---------------------------------


@pytest.mark.parametrize(("accept_check", "says"), [
    ([(3, "a reason")], "There is no check 3 on the result judged for this run. It has 2."),
    ([(0, "a reason")], "There is no check 0 on the result judged for this run. It has 2."),
    ([("first", "a reason")], "There is no check 'first' on the result judged for this run. It has 2."),
    ([(2, "a reason"), (2, "the same again")], "Check 2 was accepted twice."),
    ([(1, "a reason")], "Check 1 passed on the judged result, so there is nothing of it to accept."),
    ([(2, "   ")], "Accepting check 2 needs a reason."),
])
def test_an_acceptance_that_is_not_one_of_a_check_that_did_not_pass_is_loud(ready, accept_check, says):
    machine, repo = ready
    account, _, _ = with_checks(ready, [PASSES, DOES_NOT_PASS])
    with pytest.raises(Problem) as raised:
        merged(account["run"], accept_check=accept_check)
    assert raised.value.message == says
    assert "merge" not in kept(machine, account["run"])
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]


def test_the_example_beside_a_number_that_is_no_check_is_a_real_reason_and_not_words_standing_for_one(ready):
    """A quoted placeholder runs as it is, and is then kept as the reason (the sweep of 2026-10-05)."""
    account, _, _ = with_checks(ready, [PASSES, DOES_NOT_PASS])
    with pytest.raises(Problem) as raised:
        merged(account["run"], accept_check=[(9, "a reason")])
    assert raised.value.next_action == (
        "Read what `routemark judge` numbered, and accept the checks that did not pass by those numbers, for "
        'example --accept-check 2:"it needs a port the sandbox keeps closed".')


def test_a_credential_pasted_into_a_checks_reason_never_reaches_output_or_the_record(ready):
    """U2: the reason is redacted where it comes in, long before anything is written down."""
    machine, _ = ready
    account, _, _ = with_checks(ready, [DOES_NOT_PASS])
    record, said = merged(account["run"], accept_check=[(1, f"it needs the key {SYNTHETIC_KEY} to run")])
    assert SYNTHETIC_KEY not in json.dumps(record) + "\n".join(said)
    assert SYNTHETIC_KEY not in json.dumps(kept(machine, account["run"]))
    assert record["accepted_checks"][0]["reason"].startswith("it needs the key ")


def test_each_accepted_check_is_said_as_it_is_accepted_and_kept_with_its_number_command_and_reason(ready):
    machine, _ = ready
    account, _, _ = with_checks(ready, [DOES_NOT_PASS, PASSES])
    record, said = merged(account["run"], accept_check=[(1, "that file is made by the release")])
    assert f"Check 1 (`{DOES_NOT_PASS}`, exit code 1) accepted -- that file is made by the release" in said
    (accepted,) = record["accepted_checks"]
    assert accepted == {"check": 1, "command": DOES_NOT_PASS, "reason": "that file is made by the release",
                        "at": accepted["at"]} and accepted["at"]
    assert kept(machine, account["run"])["merge"]["accepted_checks"] == [accepted]


def test_a_merge_with_no_check_to_accept_keeps_an_empty_list(ready):
    account, _, _ = with_checks(ready, [PASSES])
    record, _ = merged(account["run"])
    assert record["accepted_checks"] == []


def test_accepting_a_check_is_the_controllers_to_type_and_is_not_asked_whether_a_person_is_there(ready):
    """Not one of the two in-person commands (the founder, 2026-10-08: he will "keep an eye for now")."""
    account, _, _ = with_checks(ready, [DOES_NOT_PASS])
    record, _ = merged(account["run"], accept_check=[(1, "that file is made by the release")],
                       at_a_terminal=False)
    assert record["commit"]


def test_the_command_handed_over_for_the_user_carries_an_accept_check_that_was_typed(ready):
    """AUTO-4 hands over the merge that was asked for, whole."""
    account, _, _ = with_checks(ready, [DOES_NOT_PASS], verdict=None)
    with pytest.raises(Refusal) as raised:
        merged(account["run"], waiver={"by": "Sam", "reason": "I read it myself"},
               accept_check=[(1, "that file is made by the release")], at_a_terminal=False)
    assert raised.value.requirement == "AUTO-4"
    assert raised.value.next_action.rstrip("`\n").endswith(
        f"routemark merge --run {account['run']} --accept-check '1:that file is made by the release' "
        "--waive-review --waived-by Sam --reason 'I read it myself'"), raised.value.next_action


# --- after the branch moved, the combined tree's checks are the ones that count -----------------------


def test_an_accept_check_on_a_branch_that_moved_stops_nothing_and_is_not_recorded(ready):
    machine, repo = ready
    account, found, _ = with_checks(ready, ["test -f landed.txt"])
    assert found["checks"][0]["exit_code"] == 1, "the check passed on the judged tree, so this proves nothing"
    (repo / "landed.txt").write_text("the user's own work\n")
    git(repo, "add", "--", "landed.txt")
    git(repo, "commit", "-q", "-m", "the user landed work meanwhile")

    # A number that is no check at all, too: after a move nothing about it is asked.
    record, said = merged(account["run"], accept_check=[(1, "it will pass once that lands"), (9, "nor this")])

    assert record["merged_on_top_of"] == git(repo, "rev-parse", "HEAD^")
    assert record["accepted_checks"] == [], "an acceptance nobody needed was recorded as one"
    assert ("The --accept-check given on this merge is not needed: the branch moved, so the checks that count "
            "are the combined tree's, which must all pass. No check is recorded as accepted.") in said
    assert kept(machine, account["run"])["merge"]["accepted_checks"] == []


def test_an_accept_check_is_not_said_to_be_unneeded_one_line_before_that_check_stops_the_merge(ready):
    """A check red on both trees: after a move the acceptance is not unneeded, it cannot be given there.

    So the line is said only once the combined tree's checks have passed. Said before them, the
    user was told their acceptance was not needed and, one line on, that the same check stopped
    the merge (the reviews of b25).
    """
    machine, repo = ready
    account, found, _ = with_checks(ready, [DOES_NOT_PASS])
    assert found["checks"][0]["exit_code"] == 1
    (repo / "landed.txt").write_text("the user's own work\n")
    git(repo, "add", "--", "landed.txt")
    git(repo, "commit", "-q", "-m", "the user landed work meanwhile")
    moved_to = git(repo, "rev-parse", "HEAD")

    said: list[str] = []
    with pytest.raises(Problem) as raised:
        merge_module.merge(account["run"], say=said.append, at_a_terminal=True,
                           accept_check=[(1, "it cannot pass here")])

    assert "1 of the project's checks failed on it" in raised.value.message, raised.value.message
    assert f"`{DOES_NOT_PASS}`" in raised.value.message
    assert any("Running the project's checks on it" in line for line in said), "the branch did not move"
    assert not any("is not needed" in line for line in said), said
    assert git(repo, "rev-parse", "HEAD") == moved_to
    assert "merge" not in kept(machine, account["run"])


def test_a_check_that_fails_on_the_combined_tree_says_the_same_without_its_session_after_the_continuation(ready):
    """DELEG-8 and MEAS-9 (his A of 2026-10-13): the continuation is followed by the same command with
    `--new-session`, beside the size the session stands at."""
    from test_meas_9_at_a_runs_end import without_its_session

    machine, repo = ready
    account, _, _ = with_checks(ready, [DOES_NOT_PASS])
    (repo / "landed.txt").write_text("the user's own work\n")
    git(repo, "add", "--", "landed.txt")
    git(repo, "commit", "-q", "-m", "the user landed work meanwhile")
    with pytest.raises(Problem) as raised:
        merge_module.merge(account["run"], say=lambda _: None, at_a_terminal=True,
                           accept_check=[(1, "it cannot pass here")])
    assert "1 of the project's checks failed on it" in raised.value.message, raised.value.message
    record = kept(machine, account["run"])
    size = record["last_step"]["input"] + record["last_step"]["cache_read"]
    command = f"routemark delegate --project {account['project']} --after {account['run']}"
    assert f"`{command}`. {without_its_session(command, size)} Then judge" in raised.value.next_action, \
        raised.value.next_action


# --- SAFE-4's stop: the clearing command carries what the merge needs besides -------------------------


def test_the_clearing_command_carries_every_acceptance_the_merge_still_needs_and_merges_when_pasted(ready):
    """The row parked on 2026-10-08: the scan is checked before the review, so the printed clearing met MERGE-2 next."""
    machine, repo = ready
    set_checks(repo, [DOES_NOT_PASS])
    account, _ = go(ready)
    (Path(account["copy"]) / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    found = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass-with-findings", "controller: a-reviewer",
                         [{"text": "the error message could be clearer", "blocking": False}],
                         tree=found["tree"], say=lambda _: None,
                         harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    run = account["run"]

    with pytest.raises(Refusal) as raised:
        merged(run)

    assert raised.value.requirement == "SAFE-4"
    said = raised.value.next_action
    (command,) = [command for command in commands_in(said) if "--clear-credential" in command]
    assert command == (f'routemark merge --run {run} --accept 1:"$WHY_1" --accept-check 1:"$WHY_CHECK_1" '
                       '--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
                       '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2" '
                       f'--cleared-by "$YOUR_NAME" --tree {found["tree"]}')
    assert ("The command carries what this merge needs besides the clearing: $WHY_1 stands for why that finding "
            "of the review does not block, in your words, and goes in place of the variable. $WHY_CHECK_1 stands "
            "for why that check not passing is acceptable, in your words, and goes in place of the variable.") in said
    assert_it_pastes(command)
    assert credentials.redact(said) == said, "the remover every printed line goes through changes the line"
    done = pasted(command, YOUR_NAME="Sam Example", WHY_1="it reads well enough",
                  WHY_CHECK_1="that file is made by the release",
                  WHY_NOT_A_CREDENTIAL_1="a test fixture, not a key", WHY_NOT_A_CREDENTIAL_2="the same fixture")
    assert done.returncode == 0, "following SAFE-4's own command met a second stop:\n" + done.stdout + done.stderr
    assert "merge" in kept(machine, run)


def test_the_clearing_command_keeps_a_waiver_that_was_given_so_the_review_is_not_met_next(ready):
    """Nobody reviewed it and the user waived that in the same command: the clearing printed is still whole."""
    machine, repo = ready
    set_checks(repo, [DOES_NOT_PASS])
    account, _ = go(ready)
    (Path(account["copy"]) / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    found = judge.capture(account["run"], say=lambda _: None)
    run = account["run"]

    with pytest.raises(Refusal) as raised:
        merged(run, waiver={"by": "Sam", "reason": "I read it myself"})

    assert raised.value.requirement == "SAFE-4"
    (command,) = [command for command in commands_in(raised.value.next_action) if "--clear-credential" in command]
    assert command == (f'routemark merge --run {run} --accept-check 1:"$WHY_CHECK_1" '
                       '--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
                       '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2" '
                       f'--cleared-by "$YOUR_NAME" --tree {found["tree"]} '
                       "--waive-review --waived-by Sam --reason 'I read it myself'")
    done = pasted(command, YOUR_NAME="Sam", WHY_CHECK_1="that file is made by the release",
                  WHY_NOT_A_CREDENTIAL_1="a test fixture, not a key", WHY_NOT_A_CREDENTIAL_2="the same fixture")
    assert done.returncode == 0, "following SAFE-4's own command met a second stop:\n" + done.stdout + done.stderr
    assert kept(machine, run)["merge"]["waiver"]["by"] == "Sam"


def test_a_clean_plain_pass_adds_nothing_to_the_clearing_command(ready):
    """Nothing besides: the command is the one it always was, and no sentence is added."""
    from test_merge import with_a_credential

    account, found, _ = with_a_credential(ready)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    (command,) = [command for command in commands_in(raised.value.next_action) if "--clear-credential" in command]
    assert "--accept" not in command
    assert "needs besides" not in raised.value.next_action


# --- the sentence beside a command, read off the command itself --------------------------------------


def test_the_sentence_beside_a_merge_command_names_exactly_the_blanks_it_carries():
    assert merge_module.the_blanks_said("routemark merge --run X") == []
    assert merge_module.the_blanks_said('routemark merge --run X --accept-check 2:"$WHY_CHECK_2"') == [
        "$WHY_CHECK_2 stands for why that check not passing is acceptable, in your words, and goes in place of "
        "the variable."]
    assert merge_module.the_blanks_said(
        'routemark merge --run X --accept 1:"$WHY_1" --accept 2:"$WHY_2" --accept-check 1:"$WHY_CHECK_1" '
        '--accept-check 3:"$WHY_CHECK_3" --clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
        '--cleared-by "$YOUR_NAME" --tree abc') == [
        "$WHY_1 and $WHY_2 stand for why each of those findings of the review does not block, in your words. "
        "Each goes in place of its variable.",
        "$WHY_CHECK_1 and $WHY_CHECK_3 stand for why each of those checks not passing is acceptable, in your "
        "words. Each goes in place of its variable.",
        "$WHY_NOT_A_CREDENTIAL_1 stands for your reason that finding is not a credential, and $YOUR_NAME for "
        "your own name. Each goes in place of its variable."]


# --- the command line ---------------------------------------------------------------------------------


def a_judged_run(tmp_path, checks, hidden=None, verdict="pass", findings=()):
    """A pretend machine, a project with these checks, one run judged and reviewed through the command line."""
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    routemark.set_checks(repo, checks)
    hidden = routemark.hidden_acceptance(machine, hidden) if hidden else None
    done, account = routemark.delegate(machine, repo, hidden=hidden)
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    if verdict is not None:
        done, _ = routemark.verdict(machine, account["run"], verdict, tree=found["tree"], findings=findings)
        assert done.returncode == 0, done.stdout + done.stderr
    return machine, repo, account["run"], found["tree"]


def test_the_command_line_takes_accept_check_and_prints_the_accepted_checks(tmp_path):
    machine, _, run, _ = a_judged_run(tmp_path, [DOES_NOT_PASS])
    done = routemark._run(machine, "merge", "--run", run, "--accept-check",
                          "1:that file is made by the release", "--json")
    assert done.returncode == 0, done.stdout + done.stderr
    (accepted,) = json.loads(done.stdout)["accepted_checks"]
    assert (accepted["check"], accepted["command"], accepted["reason"]) == (
        1, DOES_NOT_PASS, "that file is made by the release")


def test_what_is_typed_where_a_checks_number_belongs_is_said_as_a_checks(tmp_path):
    machine, _, run, _ = a_judged_run(tmp_path, [DOES_NOT_PASS])
    done = routemark._run(machine, "merge", "--run", run, "--accept-check", "one:that file is made elsewhere")
    assert routemark.problem(done), done.stdout + done.stderr
    assert "--accept-check takes a check's number and a reason" in done.stderr, done.stderr
    assert "finding" not in done.stderr, done.stderr
    # SAFE-4: a key on the clipboard lands where a number belongs often enough. Never said back.
    done = routemark._run(machine, "merge", "--run", run, "--accept-check", f"{SYNTHETIC_KEY}:why")
    assert routemark.problem(done), done.stdout + done.stderr
    assert SYNTHETIC_KEY not in done.stdout + done.stderr, "the key was said back to the user"
    for not_a_number in ("01", "+1", "1.0", " 1"):
        done = routemark._run(machine, "merge", "--run", run, "--accept-check", f"{not_a_number}:why")
        assert routemark.problem(done), (not_a_number, done.stdout + done.stderr)
    assert "merge" not in routemark.run_record(machine, run)


def test_the_line_after_a_judgement_says_which_checks_did_not_pass_and_the_merge_line_has_a_blank_for_each(tmp_path):
    machine, _, run, tree = a_judged_run(tmp_path, [DOES_NOT_PASS, PASSES, NOR_DOES_THIS], verdict=None)
    said = routemark.judge_said(machine, run)
    assert said.returncode == 0, said.stdout + said.stderr
    lines = said.stdout.splitlines()
    (about,) = [number for number, line in enumerate(lines) if "checks did not pass on this result" in line]
    assert lines[about] == (
        f"2 of the 3 checks did not pass on this result: 1 (`{DOES_NOT_PASS}`, exit code 1) and "
        f"3 (`{NOR_DOES_THIS}`, exit code 1). A merge needs each one accepted with a reason, whatever the review "
        "says; the merge line below has a blank for each.")
    assert lines[about + 1].startswith("Once the user agrees, merge with your review: "), \
        "it is said one line before the merge line"
    merge_line = lines[about + 1]
    (command,) = [command for command in commands_in(merge_line) if command.startswith("routemark merge")]
    assert command == (f'routemark merge --run {run} --verdict pass --harness "$REVIEWER_HARNESS" '
                       f'--model "$REVIEWER_MODEL" --tree {tree} --accept-check 1:"$WHY_CHECK_1" '
                       '--accept-check 3:"$WHY_CHECK_3"')
    assert "each $WHY_CHECK stands for why that check not passing is acceptable, in your words" in merge_line
    assert_it_pastes(command)

    done = pasted_on(machine, command, REVIEWER_HARNESS="a-harness", REVIEWER_MODEL="a-model",
                     WHY_CHECK_1="that file is made by the release", WHY_CHECK_3="nor is this one in the task")
    assert done.returncode == 0, "the merge line under a judgement met a stop:\n" + done.stdout + done.stderr
    assert [entry["check"] for entry in routemark.run_record(machine, run)["merge"]["accepted_checks"]] == [1, 3]


def pasted_on(machine, command, **blanks):
    """A printed command pasted into a plain shell on the pretend machine, `routemark` being this checkout's."""
    import os
    import subprocess

    env = {**machine.env(), **blanks, "THE_PYTHON": sys.executable}
    if os.environ.get("PYTHONPATH"):
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    script = 'routemark() { "$THE_PYTHON" -m routemark "$@"; }\n' + command + "\n"
    return subprocess.run(["sh", "-c", script], env=env, cwd=machine.tmp, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=120)


def test_a_hidden_check_is_numbered_after_the_projects_own_and_one_check_is_said_in_the_singular(tmp_path):
    machine, _, run, tree = a_judged_run(tmp_path, [PASSES], hidden=[DOES_NOT_PASS], verdict=None)
    done = routemark.judge_said(machine, run)
    assert done.returncode == 0, done.stdout + done.stderr
    said = done.stdout
    assert (f"1 of the 2 checks did not pass on this result: 2 (`{DOES_NOT_PASS}`, exit code 1). A merge needs it "
            "accepted with a reason, whatever the review says; the merge line below has a blank for it.") in said
    assert f'--tree {tree} --accept-check 2:"$WHY_CHECK_2"`' in said
    assert "$WHY_CHECK_2 stands for why that check not passing is acceptable, in your words" in said


def test_a_judgement_whose_checks_all_passed_says_nothing_of_accepting_one(tmp_path):
    machine, _, run, _ = a_judged_run(tmp_path, [PASSES], verdict=None)
    done = routemark.judge_said(machine, run)
    assert done.returncode == 0, "a judge that ended early says nothing of anything:\n" + done.stdout + done.stderr
    said = done.stdout
    assert "did not pass on this result" not in said and "--accept-check" not in said, said


def test_the_merge_again_under_the_reviews_stop_keeps_an_accept_check_typed_and_adds_a_blank_for_the_rest(tmp_path):
    machine, _, run, tree = a_judged_run(tmp_path, [DOES_NOT_PASS, NOR_DOES_THIS], verdict="pass-with-findings",
                                         findings=["a wording nit"])
    done = routemark._run(machine, "merge", "--run", run, "--accept-check", "2:that one is the release's")
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    again = [line.strip() for line in done.stderr.splitlines()
             if line.strip().startswith(f"routemark merge --run {run}")]
    assert again == [f"routemark merge --run {run} --accept-check '2:that one is the release'\"'\"'s' "
                     '--accept 1:"$WHY_1" --accept-check 1:"$WHY_CHECK_1"'], done.stderr
    assert_it_pastes(again[0])
    done = pasted_on(machine, again[0], WHY_1="a nit", WHY_CHECK_1="that file is made by the release")
    assert done.returncode == 0, "the merge again met a second stop:\n" + done.stdout + done.stderr


def test_under_the_checks_stop_the_stops_own_command_is_the_merge_again_and_no_second_one_is_printed(tmp_path):
    """The review allowed it, so "once reviewed" would be untrue, and the stop's command is already whole."""
    machine, _, run, tree = a_judged_run(tmp_path, [DOES_NOT_PASS])
    done = routemark._run(machine, "merge", "--run", run)
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert "once reviewed" not in done.stderr, done.stderr
    assert commands_in(done.stderr) == [f'routemark merge --run {run} --accept-check 1:"$WHY_CHECK_1"'], done.stderr


def test_a_verdict_on_the_merge_with_a_fact_missing_prints_the_accept_check_back_with_the_rest(tmp_path):
    machine, _, run, tree = a_judged_run(tmp_path, [DOES_NOT_PASS], verdict=None)
    done = routemark._run(machine, "merge", "--run", run, "--verdict", "pass", "--harness", "a-harness",
                          "--tree", tree, "--accept-check", "1:that file is made by the release")
    assert routemark.problem(done), done.stdout + done.stderr
    assert (f"`routemark merge --run {run} --verdict pass --harness a-harness --model \"$REVIEWER_MODEL\" "
            f"--tree {tree} --accept-check '1:that file is made by the release'`") in done.stderr, done.stderr
