"""Track Q of the round after the MacBook trial of 0.1.0b25, the wait (the founder, 2026-10-09: "2 - A").

A Controller's wait returns as soon as the delegate asks a question, with the question and its
answer line.

WHAT TWO REAL RUNS SHOWED (2026-10-09, OpenCode 1.18.35, sandboxed; read by event type and keys).
Under the paragraph as it stood on 0.1.0b25 (run 20261009T090002-c0b83e) a delegate asked once,
nobody answered, and it never ended. Under the paragraph with his sentence "Wait for the answer
once. ..." (run 20261009T103555-de7faf) a delegate asked one question 1 minute 42 seconds in,
nobody answered, it ran the wait twice (the first ended 1 minute 54 seconds after the question, the
second 2 minutes 5 seconds after that), then did its work and ended by itself. Until this round a
Controller's wait left its loop only when the run ended, its process was gone, its bound passed or
a signal came, so a question asked early in a nine-minute wait was first printed after the
delegate had stopped waiting for its answer.

WHAT IS PINNED HERE. A wait is also over when the run's delegate has asked a question, through its
ask folder, that has no answer and that NO EARLIER RETURN HAS PRINTED (the founder's A of
2026-10-13, which replaced "new since this wait began": W03's question 2, asked three seconds after
one wait returned and three before the next began, was printed nine minutes later). The command
that printed a return marks the questions it printed, in a file of Routemark's own beside the
run's record (`cli._still_running`, the one place); the wait only reads that mark. A question
printed and left unanswered does not end a later wait (a Controller that saw a question and chose
to wait again must not be handed the same return at once); it is still said at the bound, as it
was, and a return at the bound with nothing new says so in one sentence of his. Both things that
wait go through it: `routemark wait --run X`, with a bound and without, and `routemark delegate`
through the launcher, whose own first wait is the first on its run and so has nothing printed.

THE FIRST SENTENCE of what a wait says when it returned for this is the founder's, agreed
2026-10-09. It is held in one place (`waiting.still_said`), and pinned here word for word so that a
change to it is one edit and one failing test. Everything after that sentence is as it was: the
work and log facts, each open question's line with its `routemark answer` command, the wait line
LAST, and exit 3.

HOW THE ORDER IS MADE CERTAIN. A question asked WHILE a wait waits needs something to happen after
the wait's first look at the ask folder and before its next. A wait prints nothing and writes nothing
until it returns, so from outside there is no telling when that first look was. The tests of
`routemark wait` therefore run it in this process on a run the fake harness keeps going, and have
what they plant made straight after the wait's first look, inside that look
(`_after_the_waits_first_look`). The look is the one `progress.read` makes
(`progress._the_questions`): a wait that read the folder any other way would never plant anything,
and these tests would say so. `delegate`'s own first wait needs none of that, because any question
is new to it: those tests are subprocesses through the launcher, the fake asking by itself.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from routemark import cli, delegate, judge, progress, waiting
from test_ask import A_QUESTION, AN_ANSWER, _the_ask_folder_once_made, a_question_planted
from test_delegate import contract, ready  # noqa: F401  (fixture)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_launcher import WITHIN, _record, _until, agent, project_here, short  # noqa: F401  (fixtures)
from test_progress import fake_conf, running  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)

# A bound on waiting that asserts nothing about speed (AGENTS.md): a wait that should return for a
# question is given this long, and one that does not return for it says the other sentence.
BOUND = "60s"
ANOTHER_QUESTION = "And should the old importer be kept?"


def _returned_for_a_question(run_id: str, up_to: str | None) -> str:
    """The agreed first sentence, word for word."""
    if up_to is None:
        return f"Run {run_id} has not ended: its delegate asked a question, so this wait returned."
    return (f"Run {run_id} has not ended: its delegate asked a question, so this wait returned before its "
            f"{up_to} were up.")


def _the_bound_passed(run_id: str, up_to: str) -> str:
    """The first sentence of a wait that ran to its bound, as it always was."""
    return f"Run {run_id} has not ended after {up_to} of waiting."


def _after_the_waits_first_look(monkeypatch, then) -> list:
    """Has `then()` run straight after the wait's FIRST look at the run's ask folder, inside that look.

    So what `then` plants was not there when the wait began and is there at its next look, whatever
    the machine's load. -> the list every look is counted in.
    """
    real, looks = progress._the_questions, []

    def looking(run_id, account):
        found = real(run_id, account)
        looks.append(run_id)
        if len(looks) == 1:
            then()
        return found

    monkeypatch.setattr(progress, "_the_questions", looking)
    return looks


class _AClockThatMovesOnlyWhenTheWaitSleeps:
    """Stands where a wait keeps its clock: the name `time` in the module that waits.

    It moves only when the wait sleeps. So which pass of a wait's loop its look at the ask folder
    and its bound fall at is certain, whatever the machine's load: both are counted on it from the
    one moment the wait began, and nothing the machine does in between moves it.
    """

    def __init__(self):
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _an_answer_written(where: Path, text: str = AN_ANSWER) -> None:
    """As `routemark answer` writes one: under a name of its own, renamed onto `answer.txt`."""
    (where / "answer.tmp").write_text(text + "\n")
    (where / "answer.tmp").rename(where / "answer.txt")


def _waited(capsys, run_id: str, up_to: str | None = BOUND, *more) -> tuple[int, list[str]]:
    capsys.readouterr()
    code = cli.main(["wait", "--run", run_id, *(["--wait-up-to", up_to] if up_to else []), *more])
    return code, capsys.readouterr().out.strip().splitlines()


def _printed_by_an_earlier_return(capsys, run_id: str) -> None:
    """A wait that returns at once for every question open and not yet printed, as a Controller's
    earlier wait did: what it printed is then marked, and the Controller chose to wait again."""
    code, lines = _waited(capsys, run_id)
    assert code == 3 and lines[0].startswith(_returned_for_a_question(run_id, BOUND) + " "), lines


NOTHING_NEW = "Nothing new since this wait began: no new question and no end."


def _the_question_line(lines: list[str], run_id: str, number: int = 1) -> str:
    (said,) = [line for line in lines if f"It asked question {number} " in line]
    assert f'routemark answer --run {run_id} --question {number} --answer "$ANSWER_FILE"' in said, said
    assert "not yet answered" in said and progress.ANSWER_FILE_SAID in said, said
    return said


# --- 1. `routemark wait`: a question asked while it waits ends it -----------------------------------


def test_a_question_asked_during_a_bounded_wait_ends_it_before_its_bound_with_the_question_and_its_answer_line(
        ready, running, capsys, monkeypatch):
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))

    code, lines = _waited(capsys, run_id)

    assert code == 3, lines
    assert lines[0].startswith(_returned_for_a_question(run_id, BOUND) + " "), (
        "the wait did not return for the question its delegate asked while it waited:\n" + "\n".join(lines))
    # Everything after that sentence is as it was: the facts, then each open question, the wait line last.
    assert " It did " in lines[0] and "process is alive" in lines[0], lines[0]
    said = _the_question_line(lines, run_id)
    assert A_QUESTION in said, said
    assert said in progress.said(progress.read(run_id)), "the one place a question is put into words says it differently"
    assert lines == [lines[0], said, f"routemark wait --run {run_id} --wait-up-to {BOUND}"], lines


def test_with_no_bound_the_sentence_says_only_that_the_wait_returned(ready, running, capsys, monkeypatch):
    """With no bound, a wait that did not return for the question waits for the run's end (the
    fake lets go by itself within a minute) and then says an ended run: this test's own failure."""
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))

    code, lines = _waited(capsys, run_id, None, "--no-judge")

    assert code == 3 and lines[0].startswith(_returned_for_a_question(run_id, None) + " "), (
        "an unbounded wait did not return for the question its delegate asked while it waited:\n" + "\n".join(lines))
    said = _the_question_line(lines, run_id)
    assert lines == [lines[0], said, f"routemark wait --run {run_id}"], lines


def test_a_wait_begun_with_a_question_open_that_no_return_has_printed_returns_for_it_at_once(
        ready, running, capsys):
    """W03's question 2: asked between two waits, it is printed by the next one at once, not at its bound."""
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))

    began = time.monotonic()
    code, lines = _waited(capsys, run_id)
    took = time.monotonic() - began

    assert code == 3 and lines[0].startswith(_returned_for_a_question(run_id, BOUND) + " "), (
        f"a wait begun with a question nobody had been shown took {took:.1f}s and said:\n" + "\n".join(lines))
    assert took < waiting.duration(BOUND), f"{took:.1f}s: the wait ran to its bound"
    assert A_QUESTION in _the_question_line(lines, run_id)
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to {BOUND}", lines


def test_a_wait_begun_with_the_question_already_printed_runs_to_its_bound_and_says_nothing_new(
        ready, running, capsys):
    """A Controller that saw a question and chose to wait again is not handed the same return at once."""
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    _printed_by_an_earlier_return(capsys, run_id)

    code, lines = _waited(capsys, run_id, "3s")

    assert code == 3, lines
    assert lines[0].startswith(_the_bound_passed(run_id, "3s") + " "), lines
    assert "asked a question" not in lines[0], lines[0]
    assert lines[0].endswith(" " + NOTHING_NEW), lines[0]
    _the_question_line(lines, run_id)  # still said at the bound, as it was
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to 3s", lines


def test_however_many_waits_follow_a_printed_question_never_ends_one(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    _printed_by_an_earlier_return(capsys, run_id)

    for _ in range(2):
        code, lines = _waited(capsys, run_id, "1s")
        assert code == 3 and lines[0].startswith(_the_bound_passed(run_id, "1s") + " "), lines


def test_the_mark_holds_every_question_printed_and_only_those(ready, running, capsys):
    """Written by the command that printed, as a list of numbers, the union of what it held and what
    it printed. An empty question file is said as one, but is not a question yet: it is not marked,
    so its words end a later wait when they come."""
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    where = judge.where_a_run_is_kept(run_id) / waiting.PRINTED
    a_question_planted(folder)
    (folder / "2").mkdir()
    (folder / "2" / "question.txt").write_text("")
    assert not where.exists(), "a mark was there before anything was printed"

    _printed_by_an_earlier_return(capsys, run_id)
    assert json.loads(where.read_text()) == [1]

    a_question_planted(folder, "3", ANOTHER_QUESTION)
    _printed_by_an_earlier_return(capsys, run_id)
    assert json.loads(where.read_text()) == [1, 3]
    assert where.is_file() and not where.is_symlink()


def test_a_wait_that_returns_at_its_bound_with_nothing_open_marks_nothing(ready, running, capsys):
    _, run_id = running()
    code, lines = _waited(capsys, run_id, "1s")
    assert code == 3 and lines[0].endswith(" " + NOTHING_NEW), lines
    where = judge.where_a_run_is_kept(run_id) / waiting.PRINTED
    assert not where.exists(), "a return that printed no question wrote a mark"


@pytest.mark.parametrize("held", ["[1, true]", "{\"1\": 1}", "not json", "[1.0]", "[" + "1, " * 9000 + "1]",
                                  "[" * 5000 + "]" * 5000],
                         ids=["a true", "an object", "not json", "a fraction", "longer than its cap", "lists in lists"])
def test_a_mark_that_is_not_a_list_of_whole_numbers_is_read_as_nothing_printed(ready, running, capsys, held):
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    (judge.where_a_run_is_kept(run_id) / waiting.PRINTED).write_text(held)

    code, lines = _waited(capsys, run_id)

    assert code == 3 and lines[0].startswith(_returned_for_a_question(run_id, BOUND) + " "), lines


def test_wait_json_that_returned_for_a_question_marks_it_printed(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    capsys.readouterr()
    assert cli.main(["wait", "--run", run_id, "--wait-up-to", BOUND, "--json"]) == 3
    assert [one["question"] for one in json.loads(capsys.readouterr().out)["questions"]] == [A_QUESTION]

    code, lines = _waited(capsys, run_id, "1s")
    assert code == 3 and lines[0].startswith(_the_bound_passed(run_id, "1s") + " "), lines


def test_the_watcher_writes_nothing(ready, running):
    """`waiting.watch` only reads the mark: a wait that returns for a question has written nothing
    when `watch` hands back; the command that prints is what marks."""
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    asked: list = []
    waiting.watch(run_id, 60, [], asked)
    assert asked == [1]
    assert not (judge.where_a_run_is_kept(run_id) / waiting.PRINTED).exists()


def test_a_second_question_asked_during_that_wait_ends_it(ready, running, capsys, monkeypatch):
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    a_question_planted(folder)
    _printed_by_an_earlier_return(capsys, run_id)
    _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder, "2", ANOTHER_QUESTION))

    code, lines = _waited(capsys, run_id)

    assert code == 3 and lines[0].startswith(_returned_for_a_question(run_id, BOUND) + " "), (
        "a second question, asked while the wait waited, did not end it:\n" + "\n".join(lines))
    # Every question still open is said, the one that was already there with it.
    assert A_QUESTION in _the_question_line(lines, run_id, 1)
    assert ANOTHER_QUESTION in _the_question_line(lines, run_id, 2)
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to {BOUND}", lines


def test_answering_the_question_that_was_open_does_not_end_the_wait(ready, running, capsys, monkeypatch):
    machine, _ = ready
    _, run_id = running()
    where = a_question_planted(_the_ask_folder_once_made(machine, run_id))
    _printed_by_an_earlier_return(capsys, run_id)
    _after_the_waits_first_look(monkeypatch, lambda: _an_answer_written(where))

    code, lines = _waited(capsys, run_id, "3s")

    assert code == 3 and lines[0].startswith(_the_bound_passed(run_id, "3s") + " "), lines
    assert not any("It asked question" in line for line in lines), "an answered question was said as open"
    assert lines == [lines[0], f"routemark wait --run {run_id} --wait-up-to 3s"], lines


def test_a_question_that_has_its_answer_when_the_wait_first_sees_it_does_not_end_it(
        ready, running, capsys, monkeypatch):
    """Asked and answered between two looks of the wait: nobody is waiting on anybody."""
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)

    def asked_and_answered():
        # Made under a name that is not a number, which nobody reads as a question, and renamed
        # into place: the question and its answer are there together from the first moment.
        made = a_question_planted(folder, "being-made")
        _an_answer_written(made)
        made.rename(folder / "1")

    _after_the_waits_first_look(monkeypatch, asked_and_answered)

    code, lines = _waited(capsys, run_id, "3s")

    assert code == 3 and lines[0].startswith(_the_bound_passed(run_id, "3s") + " "), lines
    assert any("question 1" in line and "answered at" in line for line in progress.said(progress.read(run_id))), \
        "the question was never there, so nothing was looked at"


def test_an_empty_question_file_is_not_what_a_wait_returns_for(ready, running, capsys, monkeypatch):
    """A question file with nothing in it is still being written, or a write that failed
    (`asks.questions_of`'s `empty`). It is said at the bound, as it was, and does not end a wait:
    a wait that returned for it would hand its Controller a question with no words."""
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    (folder / "1").mkdir()
    _after_the_waits_first_look(monkeypatch, lambda: (folder / "1" / "question.txt").write_text(""))

    code, lines = _waited(capsys, run_id, "3s")

    assert code == 3 and lines[0].startswith(_the_bound_passed(run_id, "3s") + " "), lines
    assert any(progress.empty_question_said(1) in line for line in lines), lines


def test_an_empty_question_file_that_gets_its_words_while_the_wait_waits_ends_it(ready, running, capsys, monkeypatch):
    """Once the file holds words it is a question, and one nobody has been shown: new to this wait,
    though its file was there, empty, when the wait began."""
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    (folder / "1").mkdir()
    (folder / "1" / "question.txt").write_text("")
    _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))

    code, lines = _waited(capsys, run_id)

    assert code == 3 and lines[0].startswith(_returned_for_a_question(run_id, BOUND) + " "), lines
    assert A_QUESTION in _the_question_line(lines, run_id)


def test_a_run_that_ends_while_it_is_waited_on_is_said_as_an_ended_run_as_it_was(ready, running, capsys):
    """A guard, which passed before: the end of the run is looked for first, and a run that ended
    is said as an ended run. The question that was open and printed when the wait began, and that
    nobody answered, is said in the sentence an ended run has, with the command that carries it on."""
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    _printed_by_an_earlier_return(capsys, run_id)
    # Let go a moment after the wait begins. Nothing rests on the moment: a run that had already
    # ended when the wait began is said the same way.
    letting_go = threading.Timer(1.0, lambda: (machine / "hold").unlink(missing_ok=True))
    letting_go.start()

    code, lines = _waited(capsys, run_id, BOUND, "--no-judge")
    letting_go.join()

    assert code == 0, lines
    assert not any("has not ended" in line for line in lines), lines
    assert any(line.startswith("opencode finished in ") for line in lines), lines
    (said,) = [line for line in lines if "It asked question 1 " in line]
    assert "; not yet answered, and the run has ended, so nobody is waiting. Carry it on with your answer: " in said
    assert lines[-1] == f"routemark judge --run {run_id}", lines


def test_a_question_first_seen_once_the_harness_has_ended_does_not_end_the_wait(short, capsys, monkeypatch):
    """Once the harness has ended nobody is waiting for an answer: Routemark is finishing its own
    checks of the copy, the run's record ends when they do, and the end of the run then says the
    question with the command that carries the run on. A wait that returned for it would hand its
    Controller a `routemark answer` line for a delegate that has gone. A record written by hand: a
    run in that state for long enough to wait on is a transcript of hundreds of megabytes."""
    import os

    from routemark import state
    from test_pw_w_wait import RUN, _a_run, _plant

    _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None},
                  harness_ended="2026-10-09T10:42:44+00:00", session="ses_1", usage={"steps": 11, "output": 10}))
    folder = state.open_home() / "work" / f"{RUN}.ask"
    folder.mkdir(parents=True)
    _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))

    code, lines = _waited(capsys, RUN, "3s")

    assert code == 3 and lines[0].startswith(_the_bound_passed(RUN, "3s") + " "), lines
    assert "Routemark has been finishing its own checks of the copy" in lines[0], lines[0]
    assert lines[-1] == f"routemark wait --run {RUN} --wait-up-to 3s", lines


def test_wait_json_gains_no_key_when_it_returns_for_a_question(ready, running, capsys, monkeypatch):
    """The key set, AND that this wait did return for the question: a wait that ran to its bound
    prints the same keys, so the keys alone say nothing of a return for a question. It returned
    with the run still going (exit 3, `ended` null) and no signal was sent, so the one other way
    out was its bound, and a wait cannot have returned at its bound in less time than the bound."""
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))
    capsys.readouterr()

    began = time.monotonic()
    code = cli.main(["wait", "--run", run_id, "--wait-up-to", BOUND, "--json"])
    took = time.monotonic() - began
    printed = json.loads(capsys.readouterr().out)

    assert code == 3
    assert took < waiting.duration(BOUND), (
        f"`wait --json` took {took:.1f}s, the whole of its {BOUND}: it returned at its bound and not for the "
        "question its delegate asked while it waited, so the keys below are not those of a return for a question")
    assert set(printed) == set(progress.read(run_id)) | {"next"}, "a key was added to `wait --json`"
    assert printed["next"] == f"routemark wait --run {run_id} --wait-up-to {BOUND}"
    assert [one["question"] for one in printed["questions"]] == [A_QUESTION]
    assert printed["ended"] is None, "the wait ran to the run's end, so it did not return for the question"


# --- 1b. the order: a bound that has passed has its say before the ask folder is looked at ----------
#
# A wait looks at the ask folder once a second, and asks about its bound at every pass of its loop.
# Where both fall at the same pass, the question is one the wait had not been shown and the bound's
# seconds are up, and the wait says its bound: "... so this wait returned before its 1s were up."
# would be untrue of it. Both clocks are the wait's own, so the tests below stand a clock in its
# place that moves only when the wait sleeps (`_AClockThatMovesOnlyWhenTheWaitSleeps`), and have the
# question made straight after the wait's first look. The first look is at the wait's beginning, so
# its next is due one second on, at the very pass a bound of one second has passed. Each is run
# with a bound of two seconds as well, which has a second to go at that look: there the wait
# returns for the question, which is what says the question was new at that look.


@pytest.mark.parametrize("seconds, says", [(1, _the_bound_passed), (2, _returned_for_a_question)],
                         ids=["the bound passes at that look", "the bound has a second to go at that look"])
def test_a_bound_that_has_passed_at_the_look_that_would_first_see_a_new_question_is_said_as_the_bound(
        ready, running, capsys, monkeypatch, seconds, says):
    """`waiting.watch`: "before the look below: a wait whose bound has passed says so, whatever was asked"."""
    assert waiting._ASK == 1, "a wait no longer looks at the ask folder once a second: the bounds here rest on it"
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))
    monkeypatch.setattr(waiting, "time", _AClockThatMovesOnlyWhenTheWaitSleeps())
    bound = f"{seconds}s"

    code, lines = _waited(capsys, run_id, bound)

    assert code == 3, lines
    assert lines[0].startswith(says(run_id, bound) + " "), (
        f"at its look one second in, with a question asked since its first look, a wait bounded at {bound} said:\n"
        + "\n".join(lines))
    # Whichever sentence, the question was there with no answer when the wait returned, and is said.
    assert A_QUESTION in _the_question_line(lines, run_id)
    # A question asked since this wait began, and printed by it now, is something new.
    assert NOTHING_NEW not in lines[0], lines[0]
    assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to {bound}", lines


# --- 2. the words, in the one place they are held ---------------------------------------------------


def test_the_agreed_sentence_is_said_with_the_bound_as_it_was_given_and_without_one(ready, running):
    """`waiting.still_said` is the one place a wait that left its run going is put into words. The
    bound is said as the caller typed it, "9m" as "9m"."""
    _, run_id = running()
    told = progress.read(run_id)
    lines, command = waiting.still_said(told, "9m", None, asked=True)
    assert lines[0].startswith(
        f"Run {run_id} has not ended: its delegate asked a question, so this wait returned before its 9m were up. ")
    assert command == f"routemark wait --run {run_id} --wait-up-to 9m"
    lines, command = waiting.still_said(told, None, None, asked=True)
    assert lines[0].startswith(f"Run {run_id} has not ended: its delegate asked a question, so this wait returned. ")
    assert command == f"routemark wait --run {run_id}"
    # The other two ways out of a wait are worded as they were.
    assert waiting.still_said(told, "9m", None)[0][0].startswith(f"Run {run_id} has not ended after 9m of waiting. ")
    assert waiting.still_said(told, "9m", "SIGTERM", asked=True)[0][0].startswith(
        f"The wait on run {run_id} ended on SIGTERM; the run goes on. ")


def test_the_nothing_new_sentence_ends_the_first_line_of_a_return_at_the_bound_and_no_other(ready, running):
    """ROU-169's third item, the founder's A of 2026-10-13: one factual line when a wait returns with
    nothing new. Its words are his, held in `waiting.still_said` alone."""
    _, run_id = running()
    told = progress.read(run_id)
    first = waiting.still_said(told, "9m", None)[0][0]
    assert first.startswith(f"Run {run_id} has not ended after 9m of waiting. ") and first.endswith(" " + NOTHING_NEW)
    assert NOTHING_NEW not in waiting.still_said(told, "9m", None, asked=True)[0][0]
    assert NOTHING_NEW not in waiting.still_said(told, "9m", "SIGTERM")[0][0]
    assert NOTHING_NEW not in waiting.still_said(told, "9m", None, unprinted=True)[0][0]
    # Not said while the harness is finishing: the line already says it has ended (sheet item 1, his yes).
    finishing = dict(told, finishing={"harness_ended": "2026-10-13T09:00:00Z", "seconds": 12})
    assert "Nothing new since this wait began" not in waiting.still_said(finishing, "9m", None)[0][0]
    holding = [path.name for path in sorted(Path(waiting.__file__).parent.rglob("*.py"))
               if "Nothing new since this wait began" in path.read_text()]
    assert holding == ["waiting.py"], holding


def test_the_sentence_is_in_one_place_in_the_source():
    source = Path(waiting.__file__).parent
    holding = [path.name for path in sorted(source.rglob("*.py")) if "asked a question, so this wait returned" in
               path.read_text()]
    assert holding == ["waiting.py"], holding
    assert Path(waiting.__file__).read_text().count("asked a question, so this wait returned") == 1


# --- 3. `routemark delegate` through the launcher: its own first wait, where any question is new ----


def _delegating(short, project_here, *more):
    return subprocess.Popen(
        [sys.executable, "-m", "routemark", "delegate", "--project", str(project_here), "--task",
         str(contract(short)), "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model",
         *more], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def _the_fake_is_answered_and_ends(home, process) -> None:
    """Whatever the test found, the fake delegate is answered so that it ends within its test."""
    if process.poll() is None:
        process.kill()
        process.communicate(timeout=WITHIN)
    record = next((home / "runs").glob("*/run.json"), None)
    if record is None:
        return
    run_id = record.parent.name
    asked = home / "work" / f"{run_id}.ask" / "1"
    if asked.is_dir() and not (asked / "answer.txt").exists():
        _an_answer_written(asked, "Go on.")
    _until(lambda: _record(home, run_id).get("ended"), "the run never ended once it was answered")


def _its_run(home) -> str:
    return _until(lambda: next((home / "runs").glob("*/run.json"), None), "no run was kept").parent.name


def test_delegate_wait_up_to_returns_when_its_delegate_asks_with_the_question_and_the_wait_line_last(
        agent, project_here):
    """The launcher's path: `delegate` waits on a run it did not start itself (`delegate.
    _wait_for_the_launched_run`), and that wait is the first there is, so any question is new."""
    _, home, _ = agent
    short = home.parent
    fake_conf(short, ask=A_QUESTION, askwait=str(2 * WITHIN))
    process = _delegating(short, project_here, "--wait-up-to", BOUND)
    try:
        out, err = process.communicate(timeout=2 * WITHIN)
        run_id = _its_run(home)
        assert process.returncode == 3, out + err
        lines = out.strip().splitlines()
        (first,) = [line for line in lines if line.startswith(f"Run {run_id} has not ended")]
        assert first.startswith(_returned_for_a_question(run_id, BOUND) + " "), (
            "`delegate --wait-up-to` did not return for the question its delegate asked:\n" + out + err)
        said = _the_question_line(lines, run_id)
        assert A_QUESTION in said, said
        assert lines[-3:] == [first, said, f"routemark wait --run {run_id} --wait-up-to {BOUND}"], lines
        assert "ended" not in _record(home, run_id), "the run was ended by the wait that returned"
    finally:
        _the_fake_is_answered_and_ends(home, process)


def test_delegate_through_the_launcher_with_no_bound_returns_when_its_delegate_asks(agent, project_here):
    _, home, _ = agent
    short = home.parent
    fake_conf(short, ask=A_QUESTION, askwait=str(2 * WITHIN))
    process = _delegating(short, project_here)
    try:
        try:
            out, err = process.communicate(timeout=WITHIN)
        except subprocess.TimeoutExpired:
            raise AssertionError(
                f"`delegate` through the launcher, with no bound, was still waiting {WITHIN}s after its "
                "delegate asked a question") from None
        run_id = _its_run(home)
        assert process.returncode == 3, out + err
        lines = out.strip().splitlines()
        (first,) = [line for line in lines if line.startswith(f"Run {run_id} has not ended")]
        assert first.startswith(_returned_for_a_question(run_id, None) + " "), out + err
        assert lines[-3:] == [first, _the_question_line(lines, run_id), f"routemark wait --run {run_id}"], lines
    finally:
        _the_fake_is_answered_and_ends(home, process)


def test_delegate_json_gains_no_key_when_its_wait_returns_for_a_question(agent, project_here):
    """The key set, AND that this wait did return for the question: `delegate --wait-up-to` that
    ran to its bound prints the same keys. The command's bound is counted from inside it, so one
    that was started and had ended in less time than its bound did not return at its bound; the
    run was still going (exit 3, `ended` null) and no signal was sent, which leaves the question."""
    _, home, _ = agent
    short = home.parent
    fake_conf(short, ask=A_QUESTION, askwait=str(2 * WITHIN))
    began = time.monotonic()
    process = _delegating(short, project_here, "--wait-up-to", BOUND, "--json")
    try:
        out, err = process.communicate(timeout=2 * WITHIN)
        took = time.monotonic() - began
        run_id = _its_run(home)
        assert process.returncode == 3, out + err
        assert took < waiting.duration(BOUND), (
            f"`delegate --wait-up-to {BOUND} --json` took {took:.1f}s from its start: it returned at its bound "
            "and not for the question its delegate asked, so the keys below are not those of a return for a "
            "question")
        printed = json.loads(out)
        assert printed["next"] == f"routemark wait --run {run_id} --wait-up-to {BOUND}"
        assert printed["ended"] is None, "the bound or the run's end returned it, not the question"
        asked = subprocess.run([sys.executable, "-m", "routemark", "progress", "--run", run_id, "--json"],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=WITHIN)
        assert set(printed) == set(json.loads(asked.stdout)) | {"next"}, "a key was added to `delegate --json`"
    finally:
        _the_fake_is_answered_and_ends(home, process)


def test_a_question_delegate_printed_through_the_launcher_is_marked_and_does_not_end_the_next_wait(
        agent, project_here):
    """`delegate`'s own wait on a launched run prints through `cli._still_running`, the one place a
    return is put into words, so what it printed is marked there too."""
    _, home, _ = agent
    short = home.parent
    fake_conf(short, ask=A_QUESTION, askwait=str(2 * WITHIN))
    process = _delegating(short, project_here, "--wait-up-to", BOUND)
    try:
        out, err = process.communicate(timeout=2 * WITHIN)
        run_id = _its_run(home)
        assert process.returncode == 3 and _returned_for_a_question(run_id, BOUND) in out, out + err
        assert json.loads((home / "runs" / run_id / waiting.PRINTED).read_text()) == [1]

        waited = subprocess.run([sys.executable, "-m", "routemark", "wait", "--run", run_id, "--wait-up-to", "2s"],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=WITHIN)
        assert waited.returncode == 3, waited.stdout + waited.stderr
        assert waited.stdout.startswith(_the_bound_passed(run_id, "2s") + " "), (
            "a question `delegate` printed ended the next wait again:\n" + waited.stdout + waited.stderr)
    finally:
        _the_fake_is_answered_and_ends(home, process)


@pytest.mark.parametrize("seconds, says", [(1, _the_bound_passed), (2, _returned_for_a_question)],
                         ids=["the bound passes at that look", "the bound has a second to go at that look"])
def test_the_launchers_own_wait_lets_a_bound_that_has_passed_have_its_say_before_it_looks_for_a_question(
        short, capsys, monkeypatch, seconds, says):
    """`delegate._wait_for_the_launched_run`: the question is looked for "after the bound has had
    its say". The order of section 1b, in the other loop that waits. The loop is run in this
    process on a record written by hand: a launched run cannot be made to ask at a chosen pass of
    the command that waits on it. Its clock is stood still but for its own sleeps, its first look
    is at its beginning, and the question is made straight after that look; what the command then
    says is what `delegate` says of the way the loop was left (`cli._still_running`)."""
    import os

    from routemark import state
    from test_pw_w_wait import RUN, _a_run, _plant

    kept = _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None}, session="ses_1",
                         usage={"steps": 1, "output": 10}))
    folder = state.open_home() / "work" / f"{RUN}.ask"
    folder.mkdir(parents=True)
    looks = _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))
    monkeypatch.setattr(delegate, "time", _AClockThatMovesOnlyWhenTheWaitSleeps())
    bound = f"{seconds}s"

    with pytest.raises(waiting.StillRunning) as left:
        delegate._wait_for_the_launched_run(RUN, kept, lambda line: None, up_to=seconds, up_to_said=bound)

    assert looks, "the loop never looked at the ask folder, so no question was made and nothing was looked at"
    capsys.readouterr()
    assert cli._still_running(left.value, False) == 3
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0].startswith(says(RUN, bound) + " "), (
        "at its look one second in, with a question asked since its first look, the launcher's wait bounded at "
        f"{bound} said:\n" + "\n".join(lines))
    assert A_QUESTION in _the_question_line(lines, RUN)
    assert lines[-1] == f"routemark wait --run {RUN} --wait-up-to {bound}", lines


def test_without_the_launcher_delegate_owns_the_run_and_says_a_question_when_the_run_has_ended(ready, capsys):
    """A guard, which passed before: with no launcher `delegate` holds the harness's pipes and
    writes the record's end, so it waits to the end, and a question is first printed then, with the
    command that carries the run on with the answer."""
    machine, repo = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    capsys.readouterr()
    code = cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)), "--harness", "opencode",
                     "--provider", "fakeprovider", "--model", "fake-model", "--no-judge"])
    lines = capsys.readouterr().out.strip().splitlines()
    assert code == 0, lines
    assert not any("has not ended" in line for line in lines), lines
    (said,) = [line for line in lines if "It asked question 1 " in line]
    assert "; not yet answered, and the run has ended, so nobody is waiting. Carry it on with your answer: " in said
    assert '--instruction "$ANSWER_FILE"`' in said, said
