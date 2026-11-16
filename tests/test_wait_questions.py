"""U4, the cheap half (the usability round, 2026-10-05): a wait that returns says the question the
delegate is waiting on.

`routemark wait --wait-up-to` and `delegate --wait-up-to` on the launcher path return at their bound
with one line of facts and the `routemark wait` line. Codex's probe
(`bounded_wait_with_unanswered_question`) gave that line a run whose delegate had asked and was
waiting for an answer: the question was not said, and the Controller was told to wait again while
its delegate waited on it.

Now each question not yet answered is said the way `progress` says it, in its words
(`progress.question_said`, the one place a question is put into words), with `routemark answer`
filled in; a folder that holds more than is read is said as `progress` says it too. The
`routemark wait` line stays the LAST line printed: both Controller skills say to run the line
printed last. Nothing else changed then: no new exit code, `--json` key, stop or setting, and the
wait did not end early for a question. Since the round after the MacBook trial of 0.1.0b25 (the
founder, 2026-10-09) it does, for a question asked while it waits, and since his A of 2026-10-13 for
any question no earlier return has printed: `tests/test_after_b25_q_wait.py`. Every question below
is there BEFORE its wait begins and none has been printed, so each of these waits returns for it.

The end of a run, since the fix pass of 0.1.0b25: a sandboxed delegate is now told to ask about a
denial and carry on meanwhile, so a run can END with a question nobody saw. `delegate` and `wait`
said nothing of one when the run had ended (`waiting.ended_said` gave what was asked through the
harness only). They say each question still open now, in the sentence `progress` says for it, with
the command that carries the run on with the answer. An answered one is not said again.

A run that was STOPPED BY HAND has words of its own in `wait`, which never came through
`waiting.ended_said`; since the round after (2026-10-09) `wait` says its open questions after them,
from the same one place (`waiting.unanswered_said`): `tests/test_after_b25_w.py`.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from routemark import cli, progress, waiting
from test_ask import A_QUESTION, SYNTHETIC_KEY, _the_ask_folder_once_made, a_question_planted
from test_delegate import contract, go, ready, record_of  # noqa: F401  (fixture)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_launcher import WITHIN, _record, _until, agent, project_here, short  # noqa: F401  (fixtures)
from test_progress import fake_conf, running  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)


def _waited(run_id: str, capsys, up_to: str = "1s") -> tuple[int, list[str]]:
    code = cli.main(["wait", "--run", run_id, "--wait-up-to", up_to])
    return code, capsys.readouterr().out.strip().splitlines()


def _what_progress_says(run_id: str) -> list[str]:
    return progress.said(progress.read(run_id))


def test_a_bounded_wait_says_the_question_its_delegate_waits_on_and_how_to_answer_it(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    code, lines = _waited(run_id, capsys)
    assert code == 3, lines
    (said,) = [line for line in lines if "question 1" in line]
    assert A_QUESTION in said and "not yet answered" in said, said
    assert f'routemark answer --run {run_id} --question 1 --answer "$ANSWER_FILE"' in said, said
    assert progress.ANSWER_FILE_SAID in said, said
    # In `progress`'s own words: the one place a question is put into words.
    assert said in _what_progress_says(run_id), said
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to 1s", lines


def test_a_question_already_answered_is_not_said_by_the_wait(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    (a_question_planted(folder) / "answer.txt").write_text("The ledger one.\n")
    a_question_planted(folder, "2", "And the second one?")
    code, lines = _waited(run_id, capsys)
    assert code == 3, lines
    assert not any("question 1" in line for line in lines), lines
    assert any("question 2" in line and "And the second one?" in line for line in lines), lines
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to 1s", lines


def test_a_wait_on_a_run_that_asked_nothing_says_what_it_always_said(ready, running, capsys):
    _, run_id = running()
    code, lines = _waited(run_id, capsys)
    assert code == 3, lines
    assert len(lines) == 2 and f"Run {run_id} has not ended after 1s of waiting." in lines[0], lines
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to 1s", lines


def test_a_folder_holding_more_than_is_read_is_said_as_progress_says_it(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    a_question_planted(folder)
    a_question_planted(folder, "x", "not a question: its folder is not a number")
    code, lines = _waited(run_id, capsys)
    assert code == 3, lines
    (unread,) = [line for line in lines if "not read" in line]
    assert "1 other name(s)" in unread, unread
    assert unread in _what_progress_says(run_id), unread
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to 1s", lines


def test_a_credential_in_the_question_does_not_come_out_of_the_wait_whole(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id), text=f"{A_QUESTION} {SYNTHETIC_KEY}")
    code, lines = _waited(run_id, capsys)
    assert code == 3, lines
    shown = "\n".join(lines)
    assert A_QUESTION in shown, "the question was never said, so nothing was looked at"
    assert SYNTHETIC_KEY not in shown, shown


def test_the_json_form_is_as_it_was_and_carries_the_questions_it_always_carried(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    code = cli.main(["wait", "--run", run_id, "--wait-up-to", "1s", "--json"])
    printed = json.loads(capsys.readouterr().out)
    assert code == 3
    assert set(printed) == set(progress.read(run_id)) | {"next"}, "a key was added to `wait --json`"
    assert printed["questions"][0]["question"] == A_QUESTION
    assert printed["next"] == f"routemark wait --run {run_id} --wait-up-to 1s"


# --- the launcher's path: `delegate --wait-up-to` ---------------------------------------------------


def test_delegate_wait_up_to_says_the_question_its_delegate_waits_on_and_the_wait_line_last(agent, project_here):
    """The bound is long. Until 2026-10-09 this test sent a tool's SIGTERM to end the wait once the
    question was there; since then the wait returns for the question by itself
    (`tests/test_after_b25_q_wait.py` pins its sentence), so no signal is sent: one that landed as
    the command was already printing would end it mid-line. The question is said without its
    credential, and the wait line is last: nothing here rests on how fast anything is. A command
    that is still waiting once the question has been there for `WITHIN` seconds is this test's own
    failure, said as that, and the command is ended below, by its pid."""
    _, home, _ = agent
    short = home.parent
    fake_conf(short, ask=f"{A_QUESTION} {SYNTHETIC_KEY}", askwait="60")
    process = subprocess.Popen(
        [sys.executable, "-m", "routemark", "delegate", "--project", str(project_here), "--task",
         str(contract(short)), "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model",
         "--wait-up-to", "10m"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    run_id = None
    try:
        record = _until(lambda: next((home / "runs").glob("*/run.json"), None), "no run was kept")
        run_id = record.parent.name
        asked = home / "work" / f"{run_id}.ask" / "1" / "question.txt"
        _until(asked.is_file, "the delegate never asked")
        try:
            out, err = process.communicate(timeout=WITHIN)
        except subprocess.TimeoutExpired:
            raise AssertionError(
                f"`delegate --wait-up-to 10m` through the launcher was still waiting {WITHIN}s after its "
                "delegate asked a question: it did not return for the question") from None
        assert process.returncode == 3, out + err
        lines = out.strip().splitlines()
        (said,) = [line for line in lines if "question 1" in line]
        assert A_QUESTION in said and f"routemark answer --run {run_id} --question 1" in said, said
        assert SYNTHETIC_KEY not in out + err, "a credential in the question came out whole"
        assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to 10m", lines
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=WITHIN)
        if run_id is not None:  # answered, so the fake delegate carries on and ends within its test
            answer = home / "work" / f"{run_id}.ask" / "1" / "answer.txt"
            if answer.parent.is_dir():
                answer.write_text("Go on.\n")
            _until(lambda: _record(home, run_id).get("ended"), "the run never ended once it was answered")


# --- the end of a run: a question nobody answered is said by `delegate` and `wait` alike ------------


def _ended_having_asked(ready, **facts) -> tuple[str, dict, dict]:
    """A run whose delegate asked through its ask folder, gave up waiting and ended: (run id, record, told).

    `facts` are laid over its record first, the way a run that ended another way has them.
    """
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    where = machine / "state" / "runs" / account["run"] / "run.json"
    record = {**record_of(machine, account["run"]), **facts}
    where.write_text(json.dumps(record))
    return account["run"], record, progress.read(account["run"])


def _about_question_1(lines: list[str]) -> list[str]:
    return [line for line in lines if "question 1" in line]


def test_a_question_nobody_answered_is_said_when_its_run_has_ended_in_the_sentence_progress_says(ready):
    run_id, record, told = _ended_having_asked(ready)
    lines, command = waiting.ended_said(record, told)
    about = _about_question_1(lines)
    assert len(about) == 1, f"the question still open is not said once when the run has ended: {lines}"
    said = about[0]
    assert said == progress.question_said(told["questions"][0], run_id, waiting=False, project=record["project"],
                               record=told)
    assert A_QUESTION in said, said
    assert "; not yet answered, and the run has ended, so nobody is waiting. Carry it on with your answer: " in said
    assert f'--after {run_id} --instruction "$ANSWER_FILE"`' in said and progress.ANSWER_FILE_SAID in said, said
    assert said in progress.said(told), "the one place a question is put into words says it differently"
    assert command == f"routemark judge --run {run_id}", "the one next command is as it was"


HELD = {"held": {"at": "2026-10-08T10:19:00+00:00", "budget": 42000, "step": 3, "usage": {}}}


@pytest.mark.parametrize(("ended_how", "facts", "then"), [
    ("finished", {}, "routemark judge --run {run}"),
    ("held at its budget", HELD, "routemark judge --run {run}"),
    ("failed having done work", {"exit_code": 1}, "routemark judge --run {run}"),
    ("failed having done none", {"exit_code": 1, "session": None, "usage": None}, None),
])
def test_it_is_said_whichever_way_the_run_ended(ready, ended_how, facts, then):
    run_id, record, told = _ended_having_asked(ready, **facts)
    lines, command = waiting.ended_said(record, told)
    assert command == (then.format(run=run_id) if then else None), f"this is not a run that {ended_how}"
    assert _about_question_1(lines) == [
        progress.question_said(told["questions"][0], run_id, waiting=False, project=record["project"],
                               record=told)], lines


def test_a_question_that_was_answered_is_not_said_again_at_the_end(ready):
    run_id, record, _ = _ended_having_asked(ready)
    answered = {**record["questions"][0], "answered_at": "2026-10-08T10:19:30+00:00", "answer": "The ledger one."}
    (ready[0] / "state" / "runs" / run_id / "run.json").write_text(json.dumps({**record, "questions": [answered]}))
    told = progress.read(run_id)
    lines, _ = waiting.ended_said({**record, "questions": [answered]}, told)
    assert _about_question_1(lines) == [], lines
    assert any("question 1" in line and "answered at" in line for line in progress.said(told)), "it is on the run still"


def test_a_run_that_asked_nothing_ends_as_it_always_did(ready):
    account, _ = go(ready)
    lines, _ = waiting.ended_said(record_of(ready[0], account["run"]), progress.read(account["run"]))
    assert not any("It asked" in line for line in lines), lines


def test_wait_on_a_run_that_has_ended_prints_the_question_still_open(ready, capsys):
    run_id, record, told = _ended_having_asked(ready)
    capsys.readouterr()
    assert cli.main(["wait", "--run", run_id, "--no-judge"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert _about_question_1(lines) == [
        progress.question_said(told["questions"][0], run_id, waiting=False, project=record["project"],
                               record=told)], lines
    assert lines[-1] == f"routemark judge --run {run_id}", "the one next command is still the last line"


def test_a_credential_in_a_question_does_not_come_out_whole_at_the_end_of_its_run(ready, capsys):
    machine, _ = ready
    fake_conf(machine, ask=f"{A_QUESTION} {SYNTHETIC_KEY}", askwait="1")
    account, _ = go(ready)
    capsys.readouterr()
    assert cli.main(["wait", "--run", account["run"], "--no-judge"]) == 0
    shown = capsys.readouterr().out
    assert A_QUESTION in shown, "the question was never said, so nothing was looked at"
    assert SYNTHETIC_KEY not in shown, shown
