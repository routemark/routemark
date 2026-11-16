"""Adversarial review of Track R3 (OBS-4's asking half): tests that FAILED on c3f675e.

Each test says the behaviour it expects and why. The triage decided what
became a fix: the key after a colour code (P0) is fixed in the remover and its
test passes; the others are P3, marked xfail(strict) and wait for the
coordinator.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from routemark import cli, delegate, progress, report
from test_ask import (A_QUESTION, AN_ANSWER, SYNTHETIC_KEY, _the_ask_folder_once_made, a_file,
                      a_question_planted)
from test_delegate import again, edit_record, go, log_of, ready, record_of  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_progress import fake_conf, running  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)


def _answer(run_id, number, given: Path) -> int:
    return cli.main(["answer", "--run", run_id, "--question", str(number), "--answer", str(given)])


# --- 1. `routemark answer` meets something the delegate put in its own folder -----------------------


@pytest.mark.xfail(strict=True, reason=(
    "rounds 2-3 Track R3 review, P3, awaiting the coordinator: "
    "an OSError writing an answer reaches the user as a traceback"))
@pytest.mark.parametrize("what", ["answer.txt is a directory", "the question's folder is read-only"])
def test_what_a_delegate_leaves_in_its_folder_never_crashes_routemark_answer(ready, running, capsys, what):
    """`asks.answer` turns every OSError of the write into nothing: the rename onto a directory
    (IsADirectoryError) and the O_EXCL create in a folder the delegate made 0500 (PermissionError)
    reach the user as a Python traceback, not as a Problem with a next action."""
    machine, _ = ready
    _, run_id = running()
    where = a_question_planted(_the_ask_folder_once_made(machine, run_id))
    if what == "answer.txt is a directory":
        (where / "answer.txt").mkdir()
    else:
        os.chmod(where, 0o500)
    try:
        code = _answer(run_id, 1, a_file(machine, AN_ANSWER))
    finally:
        os.chmod(where, 0o700)
    assert code == 2, "expected a Problem"
    assert "routemark" in capsys.readouterr().err


# --- 2. the printed continuation of a run that asked and did not end cleanly -----------------------


def _a_dead_pid() -> int:
    done = subprocess.Popen(["/usr/bin/true"])
    done.wait()
    return done.pid


@pytest.mark.xfail(strict=True, reason=(
    "rounds 2-3 Track R3 review, P3, awaiting the coordinator: "
    "after a crashed delegate the printed continuation is refused"))
def test_the_continuation_answer_prints_for_a_run_that_is_not_running_is_accepted(ready, running, capsys):
    """A run whose `routemark delegate` was killed while its delegate waited (a crash at a bad moment)
    has a record with no `ended` and no `questions`: the questions are recorded only after the harness
    returns to `_carry_out`. `progress` and `runs` read the LIVE folder and say "Answer it"; `answer`
    says it is not running and prints `delegate --after R --instruction FILE`; and that printed
    command is refused, because `_the_question_it_asked` reads only the record. The user is left with
    the one way the skill forbids: a review of a tree nobody read."""
    machine, _ = ready
    going, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    going.process.kill()
    going.process.communicate(timeout=60)
    kept = record_of(machine, run_id)
    assert "ended" not in kept and "questions" not in kept
    # Its harness went with it: the recorded process is one that is not there any more.
    edit_record(machine, run_id, delegate_process={**(kept.get("delegate_process") or {}), "pid": _a_dead_pid()})
    assert progress.read(run_id)["running"] is False
    given = a_file(machine, AN_ANSWER)
    assert _answer(run_id, 1, given) == 2
    printed = capsys.readouterr().err
    assert f"--after {run_id} --instruction" in printed, printed
    # What was printed, done:
    first = record_of(machine, run_id)
    second, _ = again(ready, first, instruction=given)
    assert second["continued_because"].get("asked"), second.get("continued_because")


# --- 3. a delegate that asked two things --------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason=(
    "rounds 2-3 Track R3 review, P3, awaiting the coordinator: "
    "a continuation names only the last unanswered question"))
def test_a_carried_on_delegate_is_reminded_of_every_question_it_asked_and_was_not_answered(ready):
    """`_the_question_it_asked` keeps only the LAST unanswered question, so a delegate that asked 1 and
    then 2, and got neither, is told on the continuation only "you asked <2>", followed by an answer
    the Controller may have written to 1 (which `progress` showed it first)."""
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    first, _ = go(ready)
    (one,) = first["questions"]
    other = "Should the old importer be deleted too?"
    edit_record(machine, first["run"], questions=[one, {"number": 2, "at": one["at"], "question": other}])
    fake_conf(machine)
    before = len(log_of(machine))
    again(ready, record_of(machine, first["run"]), instruction=a_file(machine, "The ledger one; keep the old one."))
    given = log_of(machine)[before:].rsplit("task=", 1)[1]
    lead = given[:given.index("The task, for reference")]
    assert A_QUESTION in lead and other in lead, lead


# --- 4. the track record ------------------------------------------------------------------------------


def test_a_delegate_that_asked_got_no_answer_and_finished_the_task_on_its_own_is_counted(ready):
    """`report._set_aside` now sets aside every abandoned task whose delegate left a question unanswered.
    OBS-4's `asked` ENDS an OpenCode run, so "asked and not continued" meant the model never finished.
    A file question does not end anything: the delegate waits ~100 s and then carries on and finishes.
    Every contract now invites asking, and the skill tells the Controller not to poll `progress`, so an
    unanswered question will be common, and every such task's failure disappears from the track record."""
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    kept = record_of(machine, account["run"])
    assert kept["exit_code"] == 0 and kept.get("session") and "diagnosis" not in kept, "it finished its task"
    assert report._set_aside(kept) is False, "a finished attempt was set aside because it once asked"


# --- 5. a key in a question: the remover's gap (Track S's module) reached through this feature ----------


def test_a_key_right_after_a_colour_code_in_a_question_reaches_neither_the_record_nor_progress(ready):
    """Reported by the builder as the remover's own gap. Stated here as it reaches THIS feature: a
    question's words go to the record, to `progress`, to `report`, and back to the delegate on a
    continuation. `\\x1b[31msk-...` is not removed, because the `\\b` before `sk-` fails after `m`."""
    machine, _ = ready
    fake_conf(machine, ask=f"Use \x1b[31m{SYNTHETIC_KEY}\x1b[0m or not?", askwait="1")
    account, _ = go(ready)
    kept = json.dumps(record_of(machine, account["run"]))
    shown = "\n".join(progress.said(progress.read(account["run"])))
    assert SYNTHETIC_KEY not in kept, "the key is in the run's record"
    assert SYNTHETIC_KEY not in shown, "the key is printed by progress"


def test_the_contract_paragraph_is_unchanged_so_the_review_tests_its_real_text():
    """A guard, green: the paragraph the tests above rely on is the one the builder shipped."""
    assert 'mkdir -p "$ROUTEMARK_ASK_DIR/N"' in delegate.ASKING
