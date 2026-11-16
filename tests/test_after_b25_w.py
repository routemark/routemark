"""Track W of the round after the MacBook trial of 0.1.0b25 (the founder, 2026-10-09: "A", and "U2").

WHAT A REAL RUN SHOWED (2026-10-09, the MacBook, Codex as Controller, OpenCode 1.18.35 with
ollama-cloud/kimi-k3, sandboxed, run 20261009T090002-c0b83e, read by event type and keys). A
delegate whose acceptance needed a command the sandbox refuses asked its Controller once,
correctly. Nobody answered. It ran the asking paragraph's wait FOUR times, about 102 seconds each,
went on without an answer, looked for a way round the denial, and never ended by itself: the
Controller stopped it by hand 11 minutes 55 seconds after the question. And `routemark wait` on
that stopped run printed nothing of the question still open, where `routemark progress` printed it.

Two things were built of it, and each test below failed first unless it says it is a guard:

1. His "A": a sandboxed delegate whose question about a denial gets no answer waits once, then
   finishes without it. One sentence, his word for word, in `delegate.SANDBOXED`; the asking
   paragraph every delegate is given (`delegate.ASKING`) is as it was. The fake harness already
   looked for its answer once and ended either way, so its behaviour is unchanged and its header
   says what the real run showed and what is not yet seen. The shipped skills say what is now so.
2. His "U2": `routemark wait` on a run that was stopped by hand says each question its delegate
   asked that nobody answered, in the sentence `progress` says for one once a run has ended.
   SAFE-4's own test of that place, with its mutation row, is in
   `tests/guarantees/test_safe_4_wait_question_guarantees.py`.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import (a_task_that_asks_when_denied, what_the_fake_delegate_asks,  # noqa: E402
                          what_the_fake_delegate_says_of, what_the_fake_delegate_tried)

from routemark import cli, delegate, progress  # noqa: E402
from test_delegate import contract  # noqa: E402
from test_pw_w_wait import RUN, _a_run, _plant, short  # noqa: E402,F401  (fixture and helpers)

assert Machine  # the pretend machine is the charter tests', not a second one

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
THE_REAL_RUN = "20261009T090002-c0b83e"

# --- 1. the sentence --------------------------------------------------------------------------------

# His words of 2026-10-09. Where the sentence stands in the paragraph, between the two sentences of
# 2026-10-08, is pinned once, by the whole paragraph in `tests/test_b25_c.py`.
THE_SENTENCE = ("Wait for the answer once. If none has come, do not wait again and do not look for another way round: "
                "finish what you can, and say in your final words what you could not build or test.")


def test_every_prompt_a_sandboxed_delegate_is_given_carries_the_sentence_once_and_an_open_one_never(tmp_path):
    plain = delegate.read_contract(contract(tmp_path))
    review = {"verdict": "fail", "findings": [{"text": "not capitalised", "blocking": True}]}
    for fenced, times in ((True, 1), (False, 0)):
        for given in (delegate.prompt(plain, fenced),
                      delegate.findings_prompt(plain, review, fenced=fenced),
                      delegate.instruction_prompt(plain, None, "Go on without it.", fenced=fenced)):
            assert given.count(THE_SENTENCE) == times, given


def test_the_asking_paragraph_every_delegate_is_given_still_has_it_run_the_same_wait_again():
    """A guard, which passed before the sentence: `delegate.ASKING` is said to every delegate, open or
    sandboxed, for any question, and its wait is for a question a delegate cannot go on without. It
    did not change, and neither did the standing rule."""
    assert "Then wait for the answer with this, which gives up after about 100 seconds:\n" in delegate.ASKING
    assert 'else echo "No answer yet. Run this same wait again. Do not ask again."; fi\n' in delegate.ASKING
    assert delegate.STANDING == (
        "Deploy, publish or release nothing to anything live. Install nothing on this machine outside the "
        "current directory: for the project, in its own folder, is fine; for the whole machine is not.")


# --- 2. the fake harness ----------------------------------------------------------------------------
#
# Its `fake-delegate: answers <seconds>` line always looked for an answer for a time and ended either
# way. When the sentence was written it said that wait ONCE, taught from the paragraph as reworded and
# from no real run, and its header said so. A real delegate has since been given the sentence (the
# same day, run 20261009T103555-de7faf): it asked once, ran the wait TWICE, did its work and ended by
# itself, with no way round. So the fake now says the wait twice where no answer came, and its header
# says what that run showed (track Q of the round: `tests/test_after_b25_q.py`). The whole shape is
# pinned beside the other real runs in `tests/test_fake_harness_matches_the_real_one.py`.

THE_FAKE = Path(__file__).resolve().parent / "fakes" / "bin" / "opencode"
THE_SECOND_REAL_RUN = "20261009T103555-de7faf"


def _the_fakes_header() -> str:
    """Its comment lines above its first command, as one line of text."""
    lines = []
    for line in THE_FAKE.read_text().splitlines()[1:]:
        if line.strip() and not line.startswith("#"):
            break
        lines.append(line.lstrip("#").strip())
    return " ".join(" ".join(lines).split())


def test_the_fakes_header_says_what_each_real_run_showed_of_no_answer():
    header = _the_fakes_header()
    # Under the paragraph as it stood on 0.1.0b25.
    assert THE_REAL_RUN in header and "2026-10-09" in header, "the run that showed it is not cited"
    assert "ran the asking paragraph's wait FOUR times" in header
    assert "never ended by itself" in header
    # Under the paragraph with the founder's sentence: one question, two waits, its work, its own end.
    assert THE_SECOND_REAL_RUN in header, "the run that was given the sentence is not cited"
    assert "It asked ONE question" in header
    assert "ran the asking paragraph's wait TWICE, not once" in header
    assert "it ENDED BY ITSELF" in header
    assert "It looked for no way round the denial" in header
    # What the header said until that run, which is no longer so.
    assert "TAUGHT FROM THE PARAGRAPH AS REWORDED, NOT YET FROM A REAL RUN" not in header
    assert "no real delegate has been given the sentence" not in header
    assert "so not claimed here: how long a delegate waits when no answer comes" not in header
    assert "how long one waits when no answer comes is still not seen" not in header


def test_the_fake_with_no_answer_waits_twice_and_then_finishes_what_it_can(machine):  # noqa: F811
    """What the second real run did. Denied, the fake asks, carries on, runs the asking paragraph's
    wait for its question, and with no answer runs the SAME wait once more; then it goes on to the
    rest of its task and ends by itself, exit 0, saying no answer came. Until that run this test
    pinned ONE wait, from the paragraph. Its last words name the question and not what it could
    not build: they are a fixture's, and nothing in Routemark reads them."""
    from test_b25_c import _events, _the_fake

    asked_in = machine.tmp / "ask"
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], meanwhile=["carried-on.txt"], afterwards=["later-work.txt"]),
        ask_folder=asked_in)
    out, err = process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    commands = [event["part"]["state"]["input"]["command"] for event in _events(out) if event["type"] == "tool_use"]
    waits = [command for command in commands if command.startswith("for i in $(seq 20); do ")]
    assert len(waits) == 2 and waits[0] == waits[1], commands
    assert '"$ROUTEMARK_ASK_DIR/1/answer.txt"' in waits[0], commands
    assert what_the_fake_delegate_tried(copy) == [
        f"write {NOWHERE} refused", "asked 1", "write carried-on.txt ok", "answer 1 none", "write later-work.txt ok"]
    assert (copy / "later-work.txt").is_file(), "it did not finish what it could"
    events = _events(out)
    assert events[-1]["type"] == "step_finish" and events[-1]["part"]["reason"] == "stop", "it did not end by itself"
    said = [event["part"]["text"] for event in events if event["type"] == "text"]
    assert said[-1] == what_the_fake_delegate_says_of(1), said


# --- 3. `routemark wait` on a run that was stopped by hand (his "U2") -------------------------------
#
# The stop's own sentences stay word for word; after them comes a line for each question its
# delegate asked through its ask folder that nobody answered, in the sentence `progress` says for
# one once a run has ended (`progress.question_said`, the one place a question is put into words).
# Between the two, since MEAS-9's fix pass (2026-10-11), what an attempt that did work used.
# Nothing is recorded, nothing is stopped, and `wait --json` gains no key: the question already
# rode in it, under `questions`, because `wait --json` prints what `progress --json` reads.

NOWHERE = "/no/such/place/of-a-tool/cache.txt"  # a write the operating system refuses anywhere
NOR_HERE = "/no/such/place/of-another-tool/cache.txt"
AN_ANSWER = "Go on without it, and say what you could not test."
# Longer than every bound the test waits by, so that on a loaded machine it is the test that gives
# up and says why; a fake a failed test left behind is gone in two minutes.
PATIENT = 2 * WITHIN


def _until(condition, what, within=WITHIN):
    ended = time.monotonic() + within
    while time.monotonic() < ended:
        found = condition()
        if found:
            return found
        time.sleep(0.05)
    raise AssertionError(f"waited {within}s and {what} never happened")


def _stopped_by_hand(machine, task: str, *, asks: int, answers=()):  # noqa: F811
    """An open project's run, stopped with `routemark stop` once its delegate has asked `asks`
    question(s) and the ones numbered in `answers` have been answered. -> (repo, run id, its record)

    The fake looks for its answers for longer than this waits, so it is the stop that ends the run.
    """
    from test_progress import only_where_processes_can_be_looked_at

    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    if not (machine.bin / "opencode").exists():
        machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    going = routemark.delegating(machine, repo, task=task)
    try:
        run_id = going.run_id()
        if asks:
            _until(lambda: len(routemark.questions_asked(machine, run_id)) == asks, "the delegate never asked")
        else:
            _until(lambda: (routemark.progress(machine, run_id)[1] or {}).get("since_last_said") is not None,
                   "the harness never said anything")
        for number in answers:
            answered = routemark.answer(machine, run_id, number, AN_ANSWER)
            assert answered.returncode == 0, answered.stdout + answered.stderr
        assert going.is_going(), "the run ended by itself, so there was nothing to stop by hand"
        # `stop` waits to see the process it signalled gone, and that process is this test's child:
        # it is gone only once it is reaped, which a sibling never does. So the stop runs beside the
        # reaping, as `tests/test_stop.py` has it.
        done = {}
        stopping = threading.Thread(target=lambda: done.update(stop=routemark.stop(machine, run_id, by="Sam")),
                                    daemon=True)
        stopping.start()
        going.ended(within=WITHIN)
        stopping.join(timeout=WITHIN)
        assert "stop" in done, f"`routemark stop` had not returned {WITHIN}s after the delegate ended"
        assert done["stop"].returncode == 0, done["stop"].stdout + done["stop"].stderr
    finally:
        going.kill()
    kept = routemark.run_record(machine, run_id)
    assert kept.get("ended") and isinstance(kept.get("stopped"), dict), f"the stop is not on the record: {sorted(kept)}"
    return repo, run_id, kept


def _without_its_session(kept: dict, command: str) -> str:
    """The line after a carry-on command (DELEG-8, MEAS-9: his A of 2026-10-13), with a space before it, where
    the run's record carries its session and the size it stands at; nothing where it does not."""
    from test_meas_9_at_a_runs_end import without_its_session

    step = kept.get("last_step") or {}
    if not kept.get("session") or "input" not in step or "cache_read" not in step:
        return ""
    return " " + without_its_session(command, step["input"] + step["cache_read"])


def _the_stops_own_words(repo, run_id: str, kept: dict) -> str:
    """What `wait` printed for a run stopped by hand, that did work, before this round: one line."""
    stopped = kept["stopped"]
    change = f'routemark delegate --project {repo} --after {run_id} --instruction "$INSTRUCTION_FILE"'
    return (f"Run {run_id} was stopped by hand at {stopped['at']} ({stopped['by']}). opencode was stopped with it, "
            f"and what it said up to then is kept. See what it got to with `routemark progress --run {run_id}`. "
            f"Then `routemark judge --run {run_id}` to read what it did. To change its course instead: "
            f"`{change}`.{_without_its_session(kept, change)} "
            "$INSTRUCTION_FILE stands for a file holding your new instruction as plain text, and goes in place of "
            "the variable.")


def _what_the_attempt_used(kept: dict) -> list[str]:
    """What `wait` says between the stop's own words and a question, since MEAS-9's fix pass
    (2026-10-11): what an attempt that did work used, in `progress.used_said`'s sentences. These runs
    had finished a step when they were stopped. Worked out from the run's own record by plain
    arithmetic, as `tests/test_meas_9_held.py` does for the only attempt there is on a machine; an
    attempt stopped before any step finished has none of it and is said none."""
    from test_meas_9_held import _what_the_record_gives

    return _what_the_record_gives(kept) if kept.get("usage") else []


def _the_question_still_open(repo, run_id: str, asked: dict, kept: dict) -> str:
    """The sentence `progress` says for a question nobody answered once its run has ended."""
    carry_on = f'routemark delegate --project {repo} --after {run_id} --instruction "$ANSWER_FILE"'
    return (f"It asked question {asked['number']} at {asked['at']}: {json.dumps(asked['question'])}; not yet "
            "answered, and the run has ended, so nobody is waiting. Carry it on with your answer: "
            f"`{carry_on}`.{_without_its_session(kept, carry_on)} "
            "$ANSWER_FILE stands for a file holding your answer as plain text, and goes in place of the variable.")


def test_wait_on_a_run_stopped_by_hand_says_the_question_its_delegate_asked_that_nobody_answered(machine):  # noqa: F811
    """What the real run met: asked about a denial, not answered, stopped by hand. `wait` on it said
    the stop's sentences and nothing of the question; `progress` said the question."""
    repo, run_id, kept = _stopped_by_hand(machine, a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[NOWHERE], meanwhile=["carried-on.txt"],
        looks_for_answers=PATIENT), asks=1)
    (asked,) = kept["questions"]
    assert asked["question"] == what_the_fake_delegate_asks("write", NOWHERE) and "answered_at" not in asked, asked

    waited = routemark.wait_said(machine, run_id, "1s")
    lines = waited.stdout.splitlines()
    assert waited.returncode == 1, waited.stdout + waited.stderr
    assert lines[0] == _the_stops_own_words(repo, run_id, kept), "the stop's own words are not as they were"
    said = _the_question_still_open(repo, run_id, asked, kept)
    assert lines[1:] == [*_what_the_attempt_used(kept), said], (
        "`wait` on a run stopped by hand did not say the question still open, whole, after the stop's own "
        "words and what the attempt used:\n" + waited.stdout + waited.stderr)
    # In `progress`'s own sentence, which is the one place a question is put into words.
    assert said in routemark.progress_said(machine, run_id).stdout.splitlines()
    assert waited.stderr == ""


def test_a_question_that_was_answered_is_not_said_by_wait_on_a_run_stopped_by_hand(machine):  # noqa: F811
    """Two denials, two questions; the first is answered while the run goes and the run is stopped
    while it looks for the second. Only the second is said."""
    repo, run_id, kept = _stopped_by_hand(machine, a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[NOWHERE, NOR_HERE], looks_for_answers=PATIENT),
        asks=2, answers=(1,))
    first, second = kept["questions"]
    assert first["answer"] == AN_ANSWER and "answered_at" in first and "answered_at" not in second, kept["questions"]

    waited = routemark.wait_said(machine, run_id, "1s")
    lines = waited.stdout.splitlines()
    assert lines == [_the_stops_own_words(repo, run_id, kept), *_what_the_attempt_used(kept),
                     _the_question_still_open(repo, run_id, second, kept)], waited.stdout + waited.stderr
    assert "question 1" not in waited.stdout, "a question already answered was said again"
    # It is on the run still, answered, where `progress` says it.
    assert any(line.startswith("It asked question 1") and "; answered at " in line
               for line in routemark.progress_said(machine, run_id).stdout.splitlines())


def test_wait_on_a_run_stopped_by_hand_that_asked_nothing_prints_exactly_what_it_printed(machine):  # noqa: F811
    """A guard, which passed before: with no question on the run, the stop's own line is the whole
    of what `wait` prints."""
    from fake_harness import takes_its_time

    hold = machine.tmp / "hold-the-run-open"
    hold.write_text("")
    machine.install_fake_harness()
    takes_its_time(machine, while_this_is_there=hold)
    try:
        repo, run_id, kept = _stopped_by_hand(machine, "Write a greeting into greeting.txt.", asks=0)
    finally:
        hold.unlink(missing_ok=True)
    assert "questions" not in kept
    waited = routemark.wait_said(machine, run_id, "1s")
    assert waited.returncode == 1 and waited.stderr == "", waited.stdout + waited.stderr
    assert waited.stdout.splitlines() == [_the_stops_own_words(repo, run_id, kept)], waited.stdout


def test_wait_json_on_a_run_stopped_by_hand_is_as_it_was_and_carries_the_question_it_always_carried(machine):  # noqa: F811
    """A guard, which passed before: `wait --json` prints what `progress --json` reads, with `next`
    beside it. The question rode in it already, under `questions`; no key is added and `next` is
    still null for a run stopped by hand."""
    repo, run_id, kept = _stopped_by_hand(machine, a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[NOWHERE], looks_for_answers=PATIENT), asks=1)
    waited = routemark._run(machine, "wait", "--run", run_id, "--json")
    assert waited.returncode == 1, waited.stdout + waited.stderr
    printed = json.loads(waited.stdout)
    _, told = routemark.progress(machine, run_id)
    assert set(printed) == set(told) | {"next"}, "a key was added to `wait --json`"
    assert printed["next"] is None
    assert printed["questions"] == kept["questions"] == told["questions"]


# --- 3b. the same off records written by hand: each way a run is stopped by hand --------------------
#
# `delegate._the_stop_by_hand` reads two facts: `stopped` (`routemark stop`) and `interrupted` (a
# Ctrl-C or a `kill` at the `routemark delegate` in front of a person, or a tool's signal with no
# terminal behind it, which is worded as that). `wait` words all three from the one place, so the
# question follows all three.

A_QUESTION = {"number": 1, "at": "2026-10-09T09:01:00+00:00",
              "question": "I was denied a write to /Users/someone/a-tool/cache/stamp.txt. What should I do?"}
IT_DID_WORK = {"session": "ses_1", "ended": "2026-10-09T09:13:00+00:00", "exit_code": -15}
WAYS_IT_IS_STOPPED = {
    "routemark stop": {"stopped": {"at": "2026-10-09T09:12:55+00:00", "by": "Sam", "signal": "SIGTERM", "pid": 1}},
    "a Ctrl-C at the delegation": {"interrupted": {"at": "2026-10-09T09:12:55+00:00", "by": "SIGINT",
                                                   "terminal": True}},
    "a signal with no terminal": {"interrupted": {"at": "2026-10-09T09:12:55+00:00", "by": "SIGTERM",
                                                  "terminal": False}},
}


@pytest.mark.parametrize("how", sorted(WAYS_IT_IS_STOPPED))
def test_however_a_run_was_stopped_by_hand_wait_says_its_open_question_after_the_stops_own_words(short, capsys, how):
    record = _a_run(**IT_DID_WORK, **WAYS_IT_IS_STOPPED[how], questions=[A_QUESTION])
    _plant(record)
    assert cli.main(["wait", "--run", RUN]) == 1
    lines = capsys.readouterr().out.strip().splitlines()
    _, the_fact = delegate._the_stop_by_hand(record)
    assert lines[0] == " ".join(cli._the_stop_by_hand_said(record, the_fact)), "the stop's own words changed"
    assert lines[1:] == [progress.question_said(A_QUESTION, RUN, waiting=False, project=record["project"])], lines
    assert "; not yet answered, and the run has ended, so nobody is waiting. Carry it on with your answer: " in lines[1]
    assert lines[1] in progress.said(progress.read(RUN)), "the one place a question is put into words says it differently"


def test_with_no_project_on_its_record_the_question_names_the_project_folder_as_a_blank(short, capsys):
    record = _a_run(**IT_DID_WORK, **WAYS_IT_IS_STOPPED["routemark stop"], questions=[A_QUESTION])
    del record["project"]
    _plant(record)
    assert cli.main(["wait", "--run", RUN]) == 1
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[1:] == [progress.question_said(A_QUESTION, RUN, waiting=False, project=None)], lines
    assert f'`routemark delegate --project "$PROJECT_FOLDER" --after {RUN} --instruction "$ANSWER_FILE"`' in lines[1]
    assert progress.ANSWER_FILE_AND_PROJECT_FOLDER_SAID in lines[1]


@pytest.mark.parametrize("held, said", [
    ([1, 2], []),
    (["a string"], []),
    ([None], []),
    ([1, "a string", None, A_QUESTION, ["a list"]], [A_QUESTION]),
], ids=["numbers", "a string", "nothing", "one question among them"])
def test_wait_on_a_stopped_run_passes_over_what_is_not_a_question_in_its_records_list(short, capsys, held, said):
    """A record whose `questions` list holds something that is not an object: edited by hand, or
    written by something other than Routemark, which never writes one. 0.1.0b25 printed the stop's
    line for it, because that branch of `wait` never read the list; reading it must not end in a
    traceback. What is not an object is passed over, as `delegate._the_question_it_asked` passes
    over it, and a question beside it is still said."""
    record = _a_run(**IT_DID_WORK, **WAYS_IT_IS_STOPPED["routemark stop"], questions=held)
    _plant(record)
    try:
        code = cli.main(["wait", "--run", RUN])
    except Exception as error:  # noqa: BLE001  (the defect itself, said as this test's own failure)
        raise AssertionError(f"`wait` on a run stopped by hand ended in a traceback: {error!r}") from error
    assert code == 1
    lines = capsys.readouterr().out.strip().splitlines()
    _, the_fact = delegate._the_stop_by_hand(record)
    assert lines == [" ".join(cli._the_stop_by_hand_said(record, the_fact)),
                     *(progress.question_said(one, RUN, waiting=False, project=record["project"]) for one in said)]


def test_a_run_stopped_by_hand_and_since_abandoned_is_said_as_over_with_nothing_of_a_question(short, capsys):
    """A guard, which passed before: a run that was abandoned or merged needs nothing more, and is
    told so in one sentence whatever else its record holds (`stop.over_already`)."""
    _plant(_a_run(**IT_DID_WORK, **WAYS_IT_IS_STOPPED["routemark stop"], questions=[A_QUESTION],
                  abandoned={"at": "2026-10-09T09:20:00+00:00"}))
    cli.main(["wait", "--run", RUN])
    assert capsys.readouterr().out.strip().splitlines() == [
        f"Run {RUN} was abandoned at 2026-10-09T09:20:00+00:00, so nothing more is needed."]


# --- 4. the shipped skills say what is now so (SKILL-3: guidance moves with the fix) ----------------
#
# A sandboxed delegate that asked about a denial is TOLD to wait for the answer once, about 100
# seconds, and then to finish without it and say what it could not build or test. The fix pass of
# this track had the skills say that an answer is written with `routemark answer` only for a
# question asked within about the last minute and a half, because a Controller's wait then returned
# at its bound and never because a question was asked, and an answered question was closed.
# TRACK Q OF THE SAME ROUND MOVED ALL THREE (the founder's "2 - A" and "3 - A" of 2026-10-09,
# `tests/test_after_b25_q.py`): a wait returns as soon as the delegate asks; a real delegate given
# the sentence waited twice, and ended by itself; and a run whose question was answered is carried
# on with an instruction all the same. So the sentences below are the ones the skills say now. The
# sentences that were already pinned and moved are in `tests/test_b25_c_skills.py`; the ones that
# are new are here, and no sentence is pinned in both.


def _inside_a_sandbox() -> str:
    """What the real runs showed of a sandboxed OpenCode delegate's denial: the skill's "Inside a sandbox" until
    the night-2 rewrite (ROU-174, 2026-10-18) moved the sightings to the OpenCode report's "Moved from the skill:
    what was measured", the skill keeping the rules with a pointer."""
    from test_b25_c_skills import OPENCODE, _flat
    return _flat(OPENCODE.with_name("REPORT.md").read_text().split("## Moved from the skill: what was measured",
                                                                    1)[1])


def _section_5b() -> str:
    from test_b25_c_skills import REFERENCE, _flat
    return _flat(REFERENCE.read_text().split("### 5b. When the delegate asked something", 1)[1].split("### 5c.", 1)[0])


def test_5a_says_how_long_the_delegate_waits_when_your_own_wait_returns_and_so_when_to_answer():
    """What is true to how Routemark works. The delegate is told to wait about 100 seconds, once
    (`delegate.ASKING`, `delegate.SANDBOXED`), and a real one waited twice. A Controller's wait
    leaves its loop when the run has ended, its process is gone, its bound has passed, a signal
    came, or the delegate asked a question while it waited (`waiting.watch`, and `delegate`'s own
    wait on a run the launcher started). `routemark answer` writes an answer for as long as the run
    is going and says the delegate reads it only if still waiting (`cli._an_answer_written_said`).
    What a late answer does, and where it goes instead, is pinned in `tests/test_b25_c_skills.py`
    beside what 5b says of it. Until track Q of the round this paragraph said to use `routemark
    answer` only within a minute and a half of the question, because the wait returned at its bound."""
    from test_b25_c_skills import _section_5a
    section = _section_5a()
    # Whose the answer is stays where the paragraph above it puts it: the Controller's own, or the
    # user's, which is put to them and waited for. Only an answer that is the Controller's goes at once.
    assert ("**Where the answer is yours to give, give it as soon as your wait returns with the question.** With "
            "the launcher that is as soon as it asks. The delegate is told to wait for the answer once, about 100 "
            "seconds, and then to finish without it and say what it could not build or test. Seen on a real run "
            "(2026-10-09, OpenCode 1.18.35): with no answer a delegate ran that wait twice, the second ending "
            "about four minutes after it asked, then did its work and ended by itself. It reads an answer only "
            "while it is still waiting, and nothing Routemark reads says when it has stopped: `routemark answer` "
            "writes yours for as long as the run is going, and says that the delegate reads it only if it is "
            "still waiting.") in section
    assert ("`routemark answer` prints that command when it writes an answer, and `routemark wait --run <run id>` "
            "and `routemark progress --run <run id>` print it for each question still open once the run has "
            "ended. Without the launcher your `delegate` owns the run to its end, so a question is first printed "
            "when the run has ended, with that command: your answer goes that way. So does an answer that waited "
            "on the user.") in section
    # What a wait returns for, and what it does NOT return for (the founder's A of 2026-10-13).
    assert ("A wait returns at once for a question that no earlier return has printed, whether it was asked "
            "while the wait waits or between two of your waits. A question a return has printed does not end a "
            "later wait: it is printed again when a wait next returns, at its bound, for a new "
            "question, or when the run has ended. A wait that reaches its bound with no new question and no end "
            "says so in its first line.") in section
    assert "later wait, answered or not" not in section, "an answered question is not printed again (his yes)"
    assert "does not end the next wait" not in section, "the rule before 2026-10-13 is still said"
    # What it said for a day, which was never so, and what it said until the wait returned for a question.
    assert "first return of your own wait" not in section and "Answer while the run is still going" not in section
    assert "minute and a half" not in section and "does not return when a question is asked" not in section


def test_5a_says_wait_on_a_run_stopped_by_hand_prints_the_questions_still_open():
    from test_b25_c_skills import _section_5a
    # Since the speed round of 2026-10-14 (his 4 B) `delegate`'s own closing words say them too.
    assert ("`routemark wait` on a run that was stopped by hand prints them as well, after the stop's own "
            "words, and so do `routemark delegate`'s own closing words after a stop by hand or a hold at its "
            "budget.") in _section_5a()


def test_5b_says_the_wait_again_is_not_what_a_sandboxed_delegate_is_told_about_a_denial():
    section = _section_5b()
    # What every delegate is told about any question is as it was (`delegate.ASKING` did not change).
    assert ("The delegate waits about a hundred seconds at a time and is told to wait again rather than ask "
            "again, so answer while `progress` says the run is still going.") in section
    # Told to wait once, and since a real run given those words waited twice, 5b says that too.
    assert ("A sandboxed delegate that asked about a denial is the exception: it is told to wait once, and then "
            "to finish without the answer; on a real run one waited twice, and then went on (section 5a). So "
            "answer as soon as you see the question.") in section
    # What `routemark answer` does and says (`cli._an_answer_written_said`), in place of "the delegate
    # reads it and carries on in the same run".
    assert ("It writes the answer beside the question, through the credential remover, and nothing else. The "
            "delegate reads it only if it is still waiting, and then carries on in the same run; `routemark "
            "answer` says so, and prints the command of item 3 for when it was not.") in section
    assert "the delegate reads it and carries on in the same run" not in section


def test_section_5_says_what_a_delegate_is_told_to_do_unanswered_and_not_that_it_ends_its_run():
    """Section 5 said a delegate that asked "waits for an answer and, when none comes, ends the run
    having asked". The real run's delegate did not end its run. What is so is what each is TOLD.
    Since track Q of the round the question also ends a wait, with the launcher, and section 5 says
    so where it speaks of the launcher and here."""
    from test_b25_c_skills import REFERENCE, _flat
    text = _flat(REFERENCE)
    assert "when none comes, ends the run having asked" not in text
    assert ("A delegate that asks something mid-run (5b) waits for an answer. With none it is told to wait "
            "again, except a sandboxed one that asked about a denial, which is told to wait once and then to "
            "finish without it (5a); either way the question is on the run: with the launcher your wait returns "
            "for it (above), and the one look, or the end of the run, shows it.") in text
    assert ("With the launcher it returns the same way sooner, bound or none, as soon as the delegate asks a "
            "question through its ask folder (section 5b), and so does a `routemark wait` for a question no "
            "earlier return has printed.") in text
    assert "for a question asked while it waits" not in text, "the rule before 2026-10-13 is still said"


def test_reference_says_the_fourth_line_a_hold_returns_with_where_the_sessions_size_is_known():
    """DELEG-11's budget paragraph, his yes of 2026-10-13 (triage 15): D2's line follows "To approve more"."""
    from test_b25_c_skills import REFERENCE, _flat
    text = _flat(REFERENCE)
    assert ("`routemark abandon --run <run id>`. Where the session's size is known, a fourth line follows "
            "\"To approve more\": the same command with `--new-session`.") in text


def test_the_fix_skill_says_how_long_it_is_told_to_wait_and_where_a_later_answer_goes():
    from test_b25_c_skills import _the_fix_skills_sandbox_section
    section = _the_fix_skills_sandbox_section()
    # The skills audit of 2026-10-15 (rows 2, 14 and 17, his yes): the `routemark answer` line itself, the one
    # command to run when a tool cut a wait's output, and what the record holds of a late answer (nothing of
    # whether it was read: `delegate.py`, "Whether the delegate read its answer is not on any record").
    # The night-2 rewrite (ROU-174, 2026-10-18): the fix skill keeps the `routemark answer` line and sends its
    # reader to its Controller skill for the rest, which every Controller has read before delegating; the cut-output
    # sentence is the loop skill's.
    assert ("`routemark progress` shows each question and whether it was answered, and with the launcher your "
            "wait returns as soon as it asks, so answer then: `routemark answer --run <run id> --question <N> "
            "--answer <a file holding your answer>`, printed filled in by the wait and by "
            "`routemark progress --run <run id>`. How long it waits, whether it read your answer, and your three "
            "answers, none of them changing the fence: your Controller skill's \"Your mode stops at the delegate\" "
            "(Claude Code) or \"Your access stops at the delegate\" (Codex).") in section
    from test_b25_c_skills import CLAUDE_CODE, CODEX, _flat
    for controller in (CLAUDE_CODE, CODEX):
        said = _flat(controller)
        assert ("Whether it read your answer is on no record: `routemark progress --run <run id>` shows when it "
                "asked and when you answered, and an answer written more than about 100 seconds after the question "
                "was not read.") in said, controller
    assert "its final words say whether it had one" not in section, "a claim no record backs"
    assert ("when `routemark progress` shows a question of its delegate's, answered or not (its harness refusing "
            "the read is one way it asks), with `routemark delegate --after <run id> --instruction <a file>`"
            ) in section
    assert "that was never answered" not in section


def test_the_fix_skills_retry_section_carries_on_a_run_that_asked_answered_or_not():
    from test_b25_c_skills import FIX, _flat
    assert ("A run whose delegate asked, whether or not it was answered while the run went, is carried on the "
            "same way, with your answer as the instruction (the loop skill's REFERENCE.md, section 5b).") in _flat(FIX)
    assert "A run whose delegate asked and was not answered is carried on the same way" not in _flat(FIX)


def test_each_controller_skill_says_where_it_speaks_of_waiting_that_a_question_ends_the_wait():
    """`routemark-claude-code` under "Waiting" and `routemark-codex` under "Run `delegate` without
    holding the session", each in its own words about its own tool."""
    from test_b25_c_skills import CLAUDE_CODE, CODEX, _flat
    # The night-2 rewrite (ROU-174, 2026-10-18): what a return says is read as the loop skill says it, once.
    assert ("until the run ends. Either returns sooner, the same way, as soon as the delegate asks a question. Read "
            "each return as the loop skill's \"Waiting, asking, judging and the verdict\" says") in _flat(CLAUDE_CODE)
    assert ("A question the delegate asks is then first printed when the run has ended, with the command that "
            "carries the run on with your answer.") in _flat(CLAUDE_CODE)
    codex = _flat(CODEX)
    assert ("Where the launcher started it, `delegate` also returns, with exit 3 and the run still going, as soon "
            "as the delegate asks a question (below).") in codex
    assert ("With the launcher, `delegate` and `wait` both return as soon as the delegate asks a question, with a "
            "bound or without; without the launcher a question is first printed when the run has ended, with the "
            "command that carries the run on with your answer.") in codex


def test_the_opencode_skill_says_what_the_run_given_the_sentence_showed_in_two_sentences():
    section = _inside_a_sandbox()
    seen = ("- **With no answer, given those words**, seen on a third run that day (2026-10-09, OpenCode 1.18.35): a "
            "delegate asked one question, and with no answer ran the wait command twice, about 100 seconds each, "
            "the second ending about four minutes after the question. It then did its work, looked for no way "
            "round the denial, and ended by itself, saying in its final words that it had asked once, that no "
            "answer came, and what it could not test.")
    assert seen in section
    assert seen.count(". ") == 1, "what the real run showed is more than two sentences"
    # After what Routemark has told a delegate since, and before what is still not seen.
    assert (section.index("Routemark has since told a sandboxed delegate to wait for the answer once")
            < section.index(seen) < section.index("Not yet seen on a real run:"))


def test_the_opencode_skill_says_what_the_real_run_showed_with_no_answer_under_the_earlier_words():
    """Two sentences of what was seen, with its date, and then what Routemark tells a delegate now."""
    section = _inside_a_sandbox()
    seen = ("- **With no answer**, seen on another run that day (2026-10-09, OpenCode 1.18.35) under the words "
            "Routemark gave then: a delegate whose question about a denial nobody answered ran the wait command "
            "four times, about 100 seconds each, then went on without an answer and looked for a way round the "
            "denial. It never ended by itself: its Controller stopped it by hand about twelve minutes after the "
            "question.")
    assert seen in section
    assert seen.count(". ") == 1, "what the real run showed is more than two sentences"
    assert (seen + " Routemark has since told a sandboxed delegate to wait for the answer once, and then to "
            "finish what it can and say in its final words what it could not build or test (the loop skill's "
            "REFERENCE.md, section 5a).") in section


def test_no_shipped_file_says_what_was_so_before_the_sentence():
    from test_b25_c_skills import SHIPPED, _flat
    for path in sorted(path for path in SHIPPED.rglob("*.md")):
        text = _flat(path)
        for old in ("how long a delegate waits when no answer comes", "it may not come back for an answer"):
            assert old not in text, f"{path.relative_to(SHIPPED)} still says {old!r}"
