"""The three parked wording rows of 2026-10-09, closed in the speed round of 2026-10-14 (the founder's 4 B).

Row 1. `delegate`'s own closing words after a stop by hand, or a hold at its budget, say each
question its delegate asked that nobody answered, a line each, in the sentence `wait` and
`progress` say for one (`waiting.unanswered_said`, the one builder). The SAFE-4 guarantee for the
new place those words are printed is `tests/guarantees/test_safe_4_delegate_stop_question_guarantees.py`.

Row 2. On a merge after the branch moved, a check that failed on the combined tree is said before
the stop: its head, its exit code, what it printed (cut as `judge` cuts a failed check's output)
and what the sandbox refused (`judge.sandbox_said`). And `progress` shows the combined tree's
checks beside the judged tree's, each entry saying which tree it ran on.

Row 3. After a merge, or an abandonment, has taken a sandboxed run's working area back, or a later
attempt that was abandoned took the chain's copy with it, `progress` prints no command for the
harness's own record of the session (it lived in the box, which is gone) and says so instead. An
open run keeps its command: the harness's session lives in the user's own home.
"""

from __future__ import annotations

import json
import os
import stat

import pytest

import test_sandbox
from routemark import delegate, judge, merge as merge_module, progress, sandbox, stop
from routemark.errors import Problem
from test_b25_refusals_kept import _the_measurements_own_example
from test_delegate import contract, go, ready, record_of  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_judge_sandboxed import a_project
from test_merge import attempt, git, kept
from test_progress import fake_conf
from test_project import repo  # noqa: F401  (fixture)

A_QUESTION = "Which of the two databases is the one to migrate?"
THE_CHECK_SAID = "THE-CHECK-SAID-THIS-ON-THE-COMBINED-TREE"


def _record_dir(machine, run_id):
    return machine / "state" / "runs" / run_id / "run.json"


def _plant(machine, run_id, **facts) -> dict:
    record = {**record_of(machine, run_id), **facts}
    _record_dir(machine, run_id).write_text(json.dumps(record))
    return record


# --- row 1: the delegate's own closing words carry each question nobody answered -----------------------------


def _ended_having_asked(ready) -> dict:
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    return account


def _the_question_line(run_id: str, record: dict) -> str:
    told = progress.read(run_id)
    return progress.question_said(told["questions"][0], run_id, waiting=False, project=record["project"], record=told)


def test_the_stop_by_hands_own_words_say_the_question_still_open_in_the_sentence_wait_says(ready):
    machine, _ = ready
    account = _ended_having_asked(ready)
    stopped = {"at": "2026-10-14T10:00:00+00:00", "by": "SIGINT"}
    record = _plant(machine, account["run"], interrupted=stopped)
    message, next_action = delegate._what_a_stop_by_hand_says(record)
    lines = message.splitlines()
    assert lines[0].startswith(f"Run {account['run']} was stopped by hand at "), lines
    assert [line for line in lines if "question 1" in line] == [_the_question_line(account["run"], record)], lines
    assert "question" not in next_action


def test_the_holds_own_words_say_the_question_still_open_in_the_sentence_wait_says(ready):
    machine, _ = ready
    account = _ended_having_asked(ready)
    held = {"at": "2026-10-14T10:00:00+00:00", "budget": 42000, "step": 3, "usage": {}}
    record = _plant(machine, account["run"], held=held)
    message, next_action = delegate._what_a_hold_says(record)
    lines = message.splitlines()
    assert lines[0].startswith(f"Run {account['run']} was held"), lines
    assert [line for line in lines if "question 1" in line] == [_the_question_line(account["run"], record)], lines
    assert "question" not in next_action


def test_a_question_already_answered_is_not_said_by_the_stops_own_words(ready):
    machine, _ = ready
    account = _ended_having_asked(ready)
    answered = {**record_of(machine, account["run"])["questions"][0], "answered_at": "2026-10-14T10:00:30+00:00",
                "answer": "The ledger one."}
    record = _plant(machine, account["run"], questions=[answered],
                    interrupted={"at": "2026-10-14T10:00:00+00:00", "by": "SIGINT"})
    message, _ = delegate._what_a_stop_by_hand_says(record)
    assert "question" not in message, message


def test_an_odd_questions_entry_on_the_record_is_passed_over_and_the_stops_own_words_stand(ready):
    machine, _ = ready
    account = _ended_having_asked(ready)
    record = _plant(machine, account["run"], questions=["not an object", 7],
                    interrupted={"at": "2026-10-14T10:00:00+00:00", "by": "SIGINT"})
    message, _ = delegate._what_a_stop_by_hand_says(record)
    assert message.startswith(f"Run {account['run']} was stopped by hand at "), message
    assert "question" not in message, message


# --- row 2: what a check that failed on the combined tree said, and what the sandbox refused -----------------


def _the_branch_moves_under(ready, check: str):
    """A judged, passed attempt; then the project gets `check` and the user lands a commit (test_merge)."""
    machine, repo = ready
    account, _, _ = attempt(ready)
    (repo / "routemark.toml").write_text(
        'containment = "open"\ndata_policy = "unrestricted"\n\n[checks]\n'
        f"commands = [{json.dumps(check)}]\n")
    (repo / "moved-on.txt").write_text("the user moved on\n")
    git(repo, "add", "--", "moved-on.txt")
    git(repo, "commit", "-q", "-m", "the user moved on")
    return account, git(repo, "rev-parse", "HEAD")


def _merge_stopped(run_id) -> tuple[Problem, list[str]]:
    said: list[str] = []
    with pytest.raises(Problem) as raised:
        merge_module.merge(run_id, say=said.append, at_a_terminal=True)
    return raised.value, said


def test_a_check_that_fails_on_the_combined_tree_has_what_it_said_printed_before_the_stop(ready):
    check = f"/bin/sh -c 'echo {THE_CHECK_SAID} >&2; test ! -f moved-on.txt'"
    account, onto = _the_branch_moves_under(ready, check)

    stopped, said = _merge_stopped(account["run"])

    assert "1 of the project's checks failed on it" in stopped.message, stopped.message  # the stop's words stand
    about = [number for number, line in enumerate(said) if line.startswith("Check 1 (")]
    assert len(about) == 1, f"the failed check was not said once before the stop: {said}"
    header = said[about[0]]
    assert f"exited 1" in header and f"on top of {onto}" in header, header
    assert judge.check_head(check) in header and "test ! -f moved-on.txt" not in header, header  # its head, never whole
    assert said[about[0] + 1] == f"  {THE_CHECK_SAID}", said
    record = kept(ready[0], account["run"])
    assert record["judgement"]["caught_up"]["checks"][0]["output"] == THE_CHECK_SAID
    assert "merge" not in record


def test_a_check_that_fails_on_the_combined_tree_and_said_nothing_is_said_to_have_said_nothing(ready):
    account, _ = _the_branch_moves_under(ready, "test ! -f moved-on.txt")
    _, said = _merge_stopped(account["run"])
    at = next(number for number, line in enumerate(said) if line.startswith("Check 1 ("))
    assert said[at + 1] == "  It printed nothing.", said


def test_a_check_that_passes_on_the_combined_tree_is_not_said_that_way(ready):
    machine, repo = ready
    account, _, _ = attempt(ready)
    (repo / "the-user-was-working-too.txt").write_text("mine\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the user committed while the delegate worked")
    said: list[str] = []
    merge_module.merge(account["run"], say=said.append, at_a_terminal=True)
    assert not any(line.startswith("Check ") for line in said), said


@pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")
def test_on_a_sandboxed_project_what_the_sandbox_refused_a_failed_combined_check_is_said_under_it(machine, repo):
    outside = machine / "written-outside-by-a-check.txt"
    check = f"/bin/sh -c 'if [ -f moved-on.txt ]; then echo escaped > \"{outside}\"; fi'"
    ready = a_project(machine, repo, [check])
    account, found, _ = attempt(ready)
    assert [one["exit_code"] for one in found["checks"]] == [0]
    (repo / "moved-on.txt").write_text("the user moved on\n")
    git(repo, "add", "--", "moved-on.txt")
    git(repo, "commit", "-q", "-m", "the user moved on")

    _, said = _merge_stopped(account["run"])

    recorded = kept(machine, account["run"])["judgement"]["caught_up"]["checks"][0]
    assert recorded["exit_code"] not in (0, None) and "refused_by_the_sandbox" in recorded, recorded
    at = next(number for number, line in enumerate(said) if line.startswith("Check 1 ("))
    under = said[at + 1:]
    for line in judge.sandbox_said(recorded, account["run"]):
        assert f"  {line}" in under, (line, under)
    assert not outside.exists(), "a check of the combined tree wrote outside the sandbox"


def _judged(ready) -> str:
    """A judged run whose project has one check, `true` (the fake project has none of its own)."""
    _, repo = ready
    file = repo / "routemark.toml"
    file.write_text(file.read_text().replace("commands = []", 'commands = ["true"]'))
    account, _ = go(ready)
    judge.capture(account["run"], say=lambda _: None)
    return account["run"]


def test_progress_shows_the_combined_trees_checks_beside_the_judged_trees_saying_which_tree_each_ran_on(ready):
    machine, _ = ready
    run = _judged(ready)
    record = record_of(machine, run)
    judged = record["judgement"]["checks"]  # the fake project's one check, `true`
    judged[0]["refused_by_the_sandbox"] = _the_measurements_own_example()
    caught = {"onto": "abc123def", "tree": "0" * 40, "caught_up": "2026-10-14T10:00:00+00:00",
              "export": "/nowhere", "credential_scan": {}, "hidden_checks": [],
              "checks": [{"command": "exit 3", "exit_code": 3, "seconds": 0.1, "output": "",
                          "refused_by_the_sandbox": _the_measurements_own_example()}]}
    _record_dir(machine, run).write_text(json.dumps({**record, "judgement": {**record["judgement"], "caught_up": caught}}))

    told = progress.read(run)
    entries = told["checks_refused_by_the_sandbox"]
    assert [(one["check"], one["command"], one["tree"], one["onto"]) for one in entries] == [
        (1, "true", "judged", None), (1, "exit 3", "combined", "abc123def")], entries
    shown = progress.said(told)
    first = shown.index("Check 1 (true), when this run's result was judged:")
    second = shown.index("Check 1 (exit 3), when the judged change was checked on top of abc123def at the merge:")
    assert first < second, shown
    refusals = sandbox.refusals_said(_the_measurements_own_example())  # the words `judge` says for a check
    assert shown[first + 1:first + 1 + len(refusals)] == refusals, shown
    assert shown[second + 1:second + 1 + len(refusals)] == refusals, shown


def test_a_judgement_with_no_catch_up_shows_the_judged_trees_checks_as_it_did(ready):
    machine, _ = ready
    run = _judged(ready)
    record = record_of(machine, run)
    record["judgement"]["checks"][0]["refused_by_the_sandbox"] = _the_measurements_own_example()
    _record_dir(machine, run).write_text(json.dumps(record))
    told = progress.read(run)
    assert [(one["check"], one["tree"]) for one in told["checks_refused_by_the_sandbox"]] == [(1, "judged")]
    assert not any("at the merge" in line for line in progress.said(told))


# --- row 3: no read command for a session whose box is gone ------------------------------------------------------


def _sandboxed_by_its_record(machine, run_id) -> None:
    """A sandboxed delegation keeps its checked profile beside its record (`sandbox.prepare`)."""
    (machine / "state" / "runs" / run_id / sandbox.PROFILE).write_text("(version 1)\n")


def test_after_a_merge_took_a_sandboxed_runs_box_progress_prints_no_read_command_and_says_it_went(ready):
    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    _sandboxed_by_its_record(machine, run)
    record = _plant(machine, run, merge={"at": "2026-10-14T10:00:00+00:00", "commit": "a" * 40, "branch": "main"},
                    reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})
    assert not judge.the_box_of(run).exists()

    told = progress.read(run)
    assert told["read_command"] is None and told["record_goes_with_the_box"] is False, told
    assert told["read_command_gone"] == ("opencode's own record of that session went with the working area, so "
                                         "there is no command to read it."), told["read_command_gone"]
    assert stop.over_already(run, record) not in told["read_command_gone"], "said once, as the last line"
    shown = progress.said(told)
    assert told["read_command_gone"] in shown, shown
    assert not any("opencode export" in line for line in shown), shown


def test_after_an_abandonment_took_a_sandboxed_runs_box_progress_says_the_same(ready):
    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    _sandboxed_by_its_record(machine, run)
    record = _plant(machine, run, abandoned={"at": "2026-10-14T10:00:00+00:00", "by": "someone"},
                    reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})
    told = progress.read(run)
    assert told["read_command"] is None
    assert told["read_command_gone"] == ("opencode's own record of that session went with the working area, so "
                                         "there is no command to read it."), told["read_command_gone"]


def test_an_open_run_keeps_its_read_command_after_a_merge(ready):
    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    _plant(machine, run, merge={"at": "2026-10-14T10:00:00+00:00", "commit": "a" * 40, "branch": "main"},
           reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})
    told = progress.read(run)
    assert told["read_command"] and "opencode export" in told["read_command"], told
    assert told["read_command_gone"] is None
    assert any("opencode export" in line for line in progress.said(told))


def _sessions_view_said(ready) -> str:
    """`routemark disk --sessions`, as a person meets it, over the rows `merge.sessions()` builds."""
    import contextlib
    import io

    from routemark import cli

    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        assert cli._disk_sessions(merge_module.sessions(), as_json=False) == 0
    return printed.getvalue()


def test_the_sessions_view_offers_no_delete_command_for_a_session_that_went_with_the_box(ready):
    """The skills audit of 2026-10-15 (row 28, reader 33, his yes): the view printed `forget it:` for a
    sandboxed chain's session after the merge had taken its box, and REFERENCE.md told the Controller to
    suppress the line by hand. The code has the fact, by the one rule `progress` reads
    (`progress.read_command_of`), so the line is not printed and one sentence says why in its place."""
    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    _sandboxed_by_its_record(machine, run)
    _plant(machine, run, merge={"at": "2026-10-14T10:00:00+00:00", "commit": "a" * 40, "branch": "main"},
           reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})
    assert not judge.the_box_of(run).exists()

    said = _sessions_view_said(ready)
    assert f"session {account['session']}" in said, said
    assert "forget it:" not in said, "a delete command for a session that went with the box:\n" + said
    assert "opencode export" not in said, "a read command pointed at a home that never had the session:\n" + said
    assert "  its session went with the box; nothing is left to delete" in said, said
    assert "will find nothing left to delete" not in said, "the closing words still describe a line not printed"


def test_the_sessions_view_still_offers_the_delete_command_for_an_open_runs_session_after_its_merge(ready):
    """An OPEN run's session lives in the user's own home and is still there after the merge: the
    harness's own delete command stands, for the user to run (Q-12)."""
    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    _plant(machine, run, merge={"at": "2026-10-14T10:00:00+00:00", "commit": "a" * 40, "branch": "main"},
           reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})

    said = _sessions_view_said(ready)
    assert f"forget it: opencode session delete {account['session']}" in said, said
    assert "went with the box" not in said.split("\n\n")[0], said


def test_a_sandboxed_run_not_yet_merged_still_prints_its_command_saying_it_goes_with_the_box(ready):
    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    _sandboxed_by_its_record(machine, run)
    judge.the_box_of(run).mkdir()
    told = progress.read(run)
    assert told["read_command"] and told["record_goes_with_the_box"] is True and told["read_command_gone"] is None
    assert any("read it before merge or abandon: it goes with the box" in line for line in progress.said(told))


def test_a_sandboxed_run_whose_copy_went_with_a_later_abandoned_attempt_prints_no_read_command(ready):
    machine, _ = ready
    first, _ = go(ready)
    later, _ = go(ready)
    _sandboxed_by_its_record(machine, first["run"])
    _plant(machine, later["run"], abandoned={"at": "2026-10-14T10:00:00+00:00", "by": "someone"},
           reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})
    record = _plant(machine, first["run"], resumed_as=later["run"])
    assert stop.copy_gone(first["run"], record) is not None

    told = progress.read(first["run"])
    assert told["read_command"] is None
    assert told["read_command_gone"] == ("opencode's own record of that session went with the working area, so "
                                         "there is no command to read it."), told["read_command_gone"]


def test_a_profile_that_is_a_link_does_not_make_an_open_run_a_sandboxed_one(ready):
    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    elsewhere = machine / "elsewhere.sb"
    elsewhere.write_text("(version 1)\n")
    os.symlink(elsewhere, machine / "state" / "runs" / run / sandbox.PROFILE)
    assert stat.S_ISLNK(os.lstat(machine / "state" / "runs" / run / sandbox.PROFILE).st_mode)
    _plant(machine, run, merge={"at": "2026-10-14T10:00:00+00:00", "commit": "a" * 40, "branch": "main"})
    told = progress.read(run)
    assert told["read_command"] and told["read_command_gone"] is None, told


# --- the fix pass of 2026-10-15: `over_already`'s sentence once; `onto` through `_as_data` --------------------


def test_progress_on_a_merged_sandboxed_run_says_over_alreadys_sentence_once(ready):
    """The W builder's own finding (TRIAGE #9): the gone line carried `over_already`'s sentence and
    `runs.what_is_next_said` ended on it too. The gone line carries only its own sentence."""
    from routemark import runs

    machine, _ = ready
    account, _ = go(ready)
    run = account["run"]
    _sandboxed_by_its_record(machine, run)
    record = _plant(machine, run, merge={"at": "2026-10-14T10:00:00+00:00", "commit": "a" * 40, "branch": "main"},
                    reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})
    told = progress.read(run)
    assert told["read_command_gone"] == ("opencode's own record of that session went with the working area, so "
                                         "there is no command to read it."), told["read_command_gone"]
    shown = progress.said(told) + runs.what_is_next_said(run)
    over = stop.over_already(run, record)
    assert [line for line in shown if over in line] == [over], shown
    assert told["read_command_gone"] in shown and told["read_command"] is None


def test_progress_on_a_run_whose_copy_went_with_a_later_attempt_says_copy_gones_sentence_once(ready):
    from routemark import runs

    machine, _ = ready
    first, _ = go(ready)
    later, _ = go(ready)
    _sandboxed_by_its_record(machine, first["run"])
    _plant(machine, later["run"], abandoned={"at": "2026-10-14T10:00:00+00:00", "by": "someone"},
           reclaimed={"at": "2026-10-14T10:00:01+00:00", "removed": []})
    record = _plant(machine, first["run"], resumed_as=later["run"])
    gone = stop.copy_gone(first["run"], record)
    told = progress.read(first["run"])
    shown = progress.said(told) + runs.what_is_next_said(first["run"])
    assert sum(gone in line for line in shown) == 1, shown
    assert told["read_command"] is None and "went with the working area" in told["read_command_gone"]


def test_the_merges_failed_check_block_reads_onto_as_data(capsys):
    """TRIAGE #10: `onto` read with `.get` and printed through `progress._as_data`, as `progress` prints it."""
    said: list[str] = []
    check = {"command": "pytest -q", "exit_code": 1, "seconds": 2.0, "output": "no\n"}
    merge_module._say_what_failed_on_the_combined_tree("20260924T151000-aa11bb", {"checks": [check]}, said.append)
    assert said[0].endswith("on top of None."), said
    said.clear()
    odd = "abc\x1bdef" + "x" * 60
    merge_module._say_what_failed_on_the_combined_tree("20260924T151000-aa11bb", {"checks": [check], "onto": odd},
                                                       said.append)
    assert said[0].endswith(f"on top of {progress._as_data(odd, 40)}."), said
    assert "\x1b" not in said[0] and "\\x1b" in said[0] and "x" * 60 not in said[0], said  # escaped, and cut to 40


def test_the_stops_own_words_take_the_questions_off_the_record_and_read_no_kept_log(ready, monkeypatch):
    """TRIAGE #11: the closing words re-parsed the whole kept log through `progress.read` to say questions
    already on the record. They are built from the record (`progress._the_questions`, the record's project
    and session), the same lines; `progress.read` is not asked."""
    machine, _ = ready
    account = _ended_having_asked(ready)
    record = _plant(machine, account["run"], interrupted={"at": "2026-10-14T10:00:00+00:00", "by": "SIGINT"})
    expected = _the_question_line(account["run"], record)

    def not_here(run_id):
        raise AssertionError("the kept log was parsed again")

    monkeypatch.setattr(progress, "read", not_here)
    message, _ = delegate._what_a_stop_by_hand_says(record)
    assert [line for line in message.splitlines() if "question 1" in line] == [expected], message
    held = {"at": "2026-10-14T10:00:00+00:00", "budget": 42000, "step": 3, "usage": {}}
    message, _ = delegate._what_a_hold_says(_plant(machine, account["run"], held=held))
    assert [line for line in message.splitlines() if "question 1" in line] == [expected], message
