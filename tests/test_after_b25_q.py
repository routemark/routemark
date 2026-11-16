"""Track Q of the round after the MacBook trial of 0.1.0b25 (the founder, 2026-10-09: "3 - A").

WHAT TWO REAL RUNS SHOWED (2026-10-09, OpenCode 1.18.35, sandboxed; read by event type and keys).
Under the paragraph as it stood on 0.1.0b25 (run 20261009T090002-c0b83e) a delegate asked once,
nobody answered, it ran the asking paragraph's wait four times, looked for a way round the denial
and never ended. Under the paragraph with his sentence "Wait for the answer once. ..." (run
20261009T103555-de7faf, 409.8 seconds, exit 0, eleven steps) a delegate asked ONE question 1 minute
42 seconds in; nobody answered; it ran the wait TWICE, each a `bash` tool call that completed,
about 100 seconds; then it made its edits, ran its tests another way, and ended by itself with its
last step "stop". No way round the denial. His answer to the second wait: it is accepted.

So an answer written after the delegate has stopped waiting is never read, and that is now an
ordinary case. Three things follow, and each test below failed first unless it says it is a guard.
The wait that returns as soon as a delegate asks (his "2 - A") is in
`tests/test_after_b25_q_wait.py`.

1. His "3 - A": a run whose delegate asked a question is carried on with an instruction whether or
   not the question was answered. Until now a question answered while the run went was closed:
   `delegate --after X --instruction FILE` was refused, and the one way left to say the answer
   again was a `fail` review, which the report counts as work sent back. The reason the new run
   keeps (`continued_because`) is the fact it was, and says when the question was answered, if it
   was. Without `--instruction` such a run is told what an unanswered one is told.
2. What `routemark answer` prints when it has written an answer, and what the console says of a
   question on a run still going. THESE WORDS ARE THE FOUNDER'S, agreed 2026-10-09: each
   is held in one place and pinned here word for word, so that a change is one edit.
3. The fake harness and the shipped skills, brought level with the second real run.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import a_task_that_asks_when_denied, what_the_fake_delegate_asks  # noqa: E402

from routemark import cli, delegate, progress  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
# How long the fake looks for its answer where a test means to give it one: longer than every bound
# the test waits by, so that on a loaded machine it is the test that gives up and says why.
PATIENT = 2 * WITHIN
NOWHERE = "/no/such/place/of-a-tool/cache.txt"  # a write the operating system refuses anywhere
NOR_HERE = "/no/such/place/of-another-tool/cache.txt"
AN_ANSWER = "Go on without it, and say what you could not test."
# When each of two questions was answered, by its number: never the same moment (`_asked_twice`).
ANSWERED_AT = {1: "2026-10-09T10:41:36+00:00", 2: "2026-10-09T10:43:12+00:00"}
THE_SAME_ANSWER_AGAIN = "As I answered while you ran: go on without it, and say what you could not test."


def _until(condition, what, within=WITHIN):
    ended = time.monotonic() + within
    while time.monotonic() < ended:
        found = condition()
        if found:
            return found
        time.sleep(0.05)
    raise AssertionError(f"waited {within}s and {what} never happened")


def _an_open_project(machine):  # noqa: F811
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _nothing_else_carries_it_on(kept: dict) -> None:
    """The run ended by itself, was never judged or reviewed, and nobody stopped it."""
    assert kept.get("ended") and kept.get("exit_code") == 0, kept
    for fact in ("review", "judgement", "stopped", "interrupted", "held"):
        assert fact not in kept, f"the run has {fact!r}, which is another reason to carry it on"


def _asked_and_was_answered_while_it_went(machine):  # noqa: F811
    """An open project's run whose delegate asked about a denied write, was answered WHILE THE RUN
    WENT with `routemark answer`, and ended by itself. -> (repo, run id, its record, what `answer` printed)

    The fake looks for its answer for longer than this waits, so it is the answer that lets it end.
    """
    repo = _an_open_project(machine)
    going = routemark.delegating(machine, repo, task=a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[NOWHERE], looks_for_answers=PATIENT))
    try:
        run_id = going.run_id()
        _until(lambda: routemark.questions_asked(machine, run_id), "the delegate never asked")
        answered = routemark.answer(machine, run_id, 1, AN_ANSWER)
        assert answered.returncode == 0, answered.stdout + answered.stderr
        assert going.ended(within=WITHIN) == 0, going.said()
    finally:
        going.kill()
    kept = routemark.run_record(machine, run_id)
    _nothing_else_carries_it_on(kept)
    (asked,) = kept["questions"]
    assert asked["answer"] == AN_ANSWER and asked["answered_at"] >= asked["at"], asked
    return repo, run_id, kept, answered


def _asked_and_was_never_answered(machine, needs=(NOWHERE,)):  # noqa: F811
    """An open project's run whose delegate asked about each denied write in `needs`, got no
    answer, and ended by itself. -> (repo, run id, its record)"""
    repo = _an_open_project(machine)
    done, first = routemark.delegate(machine, repo, task=a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=list(needs)))
    assert done.returncode == 0, done.stdout + done.stderr
    kept = routemark.run_record(machine, first["run"])
    _nothing_else_carries_it_on(kept)
    assert len(kept["questions"]) == len(needs) and not any("answered_at" in one for one in kept["questions"])
    return repo, first["run"], kept


def _asked_twice(machine, answered=()):  # noqa: F811
    """A run that asked two questions, with the ones numbered in `answered` answered while it went.

    The record is put into that shape by hand once the run has ended: a real run reaches it, and
    the fake cannot be driven to it in order, because it looks for all its answers out of one
    allowance of time. An answered question is on a record exactly as `asks.questions_of` reads
    one: `answered_at` and `answer` beside what was asked. Each is answered at a time of its own
    (`ANSWERED_AT`), as two answers a Controller wrote one after the other are: the fake asks both
    within a second, and with one time on both nothing a test reads off the record could tell the
    first question from the second. -> (repo, run id, its record)
    """
    repo, run_id, kept = _asked_and_was_never_answered(machine, needs=(NOWHERE, NOR_HERE))

    def answer_them(record):
        for one in record["questions"]:
            if one["number"] in answered:
                one.update(answered_at=ANSWERED_AT[one["number"]], answer=AN_ANSWER)

    routemark._rewrite(machine, run_id, answer_them)
    return repo, run_id, routemark.run_record(machine, run_id)


def _what_the_fake_was_given(machine, since: int) -> str:  # noqa: F811
    """What the fake harness read on standard input at its last launch: `task=` is written last."""
    return machine.harness_log()[since:].rsplit("task=", 1)[1]


# --- 1. a run whose delegate asked is carried on with an instruction, answered or not --------------


def test_a_run_whose_question_was_answered_while_it_went_is_carried_on_with_an_instruction(machine):  # noqa: F811
    """The case the second real run made ordinary: an answer was written while the run went.
    Whether its delegate read it is on no record (a real one that had stopped waiting would not
    have; the fake here did), and the answer goes back as the instruction of a continuation all
    the same. Until this round that command was refused ("has no review that found anything, and
    was not stopped by hand ..."), and a `fail` review was the one way left."""
    repo, run_id, kept, _ = _asked_and_was_answered_while_it_went(machine)
    (asked,) = kept["questions"]
    before = len(machine.harness_log())

    # The continuation is given the task for reference, so the fake meets the same denial, asks
    # again and looks for its answer as long as the first attempt did: it is answered, to end it.
    going = routemark.Delegating(machine, routemark._delegate_args(
        machine, repo, after=run_id, instruction=THE_SAME_ANSWER_AGAIN))
    try:
        def its_run():
            return next((path.name for path in (machine.state / "runs").iterdir() if path.name != run_id), None)

        _until(lambda: its_run() or not going.is_going(), "the continuation neither began nor ended")
        assert its_run(), (
            "a run whose delegate asked a question that was answered while it went could not be carried on with "
            "an instruction:\n" + going.said())
        _until(lambda: routemark.questions_asked(machine, its_run()), "the carried-on delegate never asked")
        assert routemark.answer(machine, its_run(), 1, AN_ANSWER).returncode == 0
        assert going.ended(within=WITHIN) == 0, going.said()
    finally:
        going.kill()
    second = routemark.run_record(machine, its_run())

    # The reason kept is the fact it is for a question, with when the question was answered.
    assert second["continued_because"] == {
        "asked": {"at": asked["at"], "answered_at": asked["answered_at"]},
        "instruction": THE_SAME_ANSWER_AGAIN}, second["continued_because"]
    assert second["after"] == run_id and second["resumed"] is True, "the same session did not go on"
    # No review was recorded to get it through, and the delegate is told first that it asked.
    assert "review" not in routemark.run_record(machine, run_id)
    given = _what_the_fake_was_given(machine, before)
    assert json.dumps(asked["question"]) in given, "the delegate was not given its own question, quoted"
    assert (given.index(asked["question"]) < given.index(THE_SAME_ANSWER_AGAIN)
            < given.index("The task, for reference")), given


def test_a_run_whose_question_was_never_answered_keeps_the_reason_it_always_kept(machine):  # noqa: F811
    """A guard, which passed before: nothing says a question was answered that was not."""
    repo, run_id, kept = _asked_and_was_never_answered(machine)
    (asked,) = kept["questions"]
    done, second = routemark.delegate(machine, repo, after=run_id, instruction=AN_ANSWER)
    assert done.returncode == 0, done.stdout + done.stderr
    assert second["continued_because"] == {"asked": {"at": asked["at"]}, "instruction": AN_ANSWER}


def _what_a_run_that_asked_is_told_without_an_instruction(repo, run_id: str, at: str, kept: dict) -> list[str]:
    """The two lines a run whose delegate asked, and which has no review and no stop, is told when
    it is given `--after` with no `--instruction`: word for word what an unanswered one was told, with
    the same command without its session after it (DELEG-8, MEAS-9: his A of 2026-10-13)."""
    from test_meas_9_at_a_runs_end import without_its_session

    command = f'routemark delegate --project {repo} --after {run_id} --instruction "$ANSWER_FILE"'
    size = kept["last_step"]["input"] + kept["last_step"]["cache_read"]
    return [
        f"Run {run_id}'s delegate asked something at {at} (`routemark progress` shows it), and a run whose "
        "delegate asked is carried on with the Controller's answer.",
        f"Write your answer in a file and give it: `{command}`. {without_its_session(command, size)} "
        "$ANSWER_FILE stands for that file, and goes in place of the variable. Never "
        "record a review of a tree nobody read to get an answer through: that review counts in the reviewer table "
        "and can open the merge."]


def test_without_an_instruction_a_run_whose_question_was_answered_is_told_what_an_unanswered_one_is(machine):  # noqa: F811
    """The exact command, filled in, and never a review of a tree nobody read."""
    repo, run_id, kept, _ = _asked_and_was_answered_while_it_went(machine)
    (asked,) = kept["questions"]

    done = routemark.delegate_said(machine, repo, after=run_id)

    assert routemark.problem(done), done.stdout + done.stderr
    assert done.stderr.splitlines() == _what_a_run_that_asked_is_told_without_an_instruction(
        repo, run_id, asked["at"], kept), done.stderr


def test_without_an_instruction_a_run_whose_question_was_never_answered_is_told_what_it_always_was(machine):  # noqa: F811
    """A guard, which passed before: the same two lines, word for word."""
    repo, run_id, kept = _asked_and_was_never_answered(machine)
    done = routemark.delegate_said(machine, repo, after=run_id)
    assert routemark.problem(done), done.stdout + done.stderr
    assert done.stderr.splitlines() == _what_a_run_that_asked_is_told_without_an_instruction(
        repo, run_id, kept["questions"][0]["at"], kept), done.stderr


def test_of_two_questions_the_one_still_open_is_the_one_a_carried_on_delegate_is_told_it_asked(machine):  # noqa: F811
    """A guard on what did not change: where a question is still open, the reason and the words a
    carried-on delegate is given name the last one still open, as before, though another was
    answered. Nothing says the open one was answered."""
    repo, run_id, kept = _asked_twice(machine, answered=(1,))
    first, second = kept["questions"]
    before = len(machine.harness_log())
    done, carried = routemark.delegate(machine, repo, after=run_id, instruction=AN_ANSWER)
    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["continued_because"] == {"asked": {"at": second["at"]}, "instruction": AN_ANSWER}
    given = _what_the_fake_was_given(machine, before)
    assert json.dumps(what_the_fake_delegate_asks("write", NOR_HERE)) in given
    assert json.dumps(what_the_fake_delegate_asks("write", NOWHERE)) not in given.split("The task, for reference")[0]


def test_of_two_questions_both_answered_the_later_one_is_the_one_named(machine):  # noqa: F811
    """The reason kept has the second question's times, and the words the carried-on delegate is
    given are the second question's own. The two were answered at different times, so the reason
    of a run carried on for the FIRST is not equal to this one; and which question's words the
    delegate was given is read from what the fake harness read, as the test above reads it."""
    repo, run_id, kept = _asked_twice(machine, answered=(1, 2))
    first, second = kept["questions"]
    assert first["answered_at"] != second["answered_at"] and first["question"] != second["question"], (
        "the two questions cannot be told apart, so nothing below says which one was named")
    before = len(machine.harness_log())
    done, carried = routemark.delegate(machine, repo, after=run_id, instruction=THE_SAME_ANSWER_AGAIN)
    assert done.returncode == 0, done.stdout + done.stderr
    assert carried["continued_because"] == {
        "asked": {"at": second["at"], "answered_at": second["answered_at"]},
        "instruction": THE_SAME_ANSWER_AGAIN}, "the reason kept is not the later question's"
    given = _what_the_fake_was_given(machine, before)
    assert json.dumps(what_the_fake_delegate_asks("write", NOR_HERE)) in given, (
        "the carried-on delegate was not told it asked the later question, in its own words")
    assert json.dumps(what_the_fake_delegate_asks("write", NOWHERE)) not in given.split("The task, for reference")[0], (
        "the carried-on delegate was told it asked the first question")


def test_a_run_that_asked_nothing_is_refused_an_instruction_in_the_words_it_always_was(machine):  # noqa: F811
    """A guard, which passed before: every other reason and refusal is as it was. A run that ended
    by itself having asked nothing, with no review and no stop, has nothing to carry on from."""
    repo = _an_open_project(machine)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0 and "questions" not in first, done.stdout + done.stderr
    again = routemark.delegate_said(machine, repo, after=first["run"], instruction="Now do more.")
    assert routemark.problem(again), again.stdout + again.stderr
    assert again.stderr.splitlines()[0] == (
        f"Run {first['run']} has no review that found anything, and was not stopped by hand, so there is nothing "
        "to send back to a delegate.")


def test_the_reason_reads_only_what_the_record_holds_and_never_what_is_not_an_object():
    """`delegate._the_question_it_asked`, the one reading of whether a run's delegate asked: an
    open question before an answered one, the ask folder's before the harness's own, the answer's
    time only where the record has one, and nothing for an entry that is not an object."""
    asked = delegate._the_question_it_asked
    open_one = {"number": 2, "at": "2026-10-09T10:37:37+00:00", "question": "And B?"}
    answered = {"number": 1, "at": "2026-10-09T10:36:00+00:00", "question": "A?",
                "answered_at": "2026-10-09T10:41:00+00:00", "answer": "Yes."}
    assert asked({"questions": [answered]}) == {
        "at": answered["at"], "question": "A?", "answered_at": answered["answered_at"]}
    assert asked({"questions": [answered, open_one]}) == {"at": open_one["at"], "question": "And B?"}
    assert asked({"questions": [open_one, answered]}) == {"at": open_one["at"], "question": "And B?"}
    refused = {"at": "2026-10-09T10:40:00+00:00", "tool": "bash", "question": "{}"}
    assert asked({"questions": [answered], "asked": [refused]}) == {"at": refused["at"], "question": "{}"}
    assert asked({"questions": [1, "a string", None, ["a list"]]}) is None
    assert asked({}) is None and asked(None) is None


STOPPED = {"stopped": {"at": "2026-10-09T10:45:00+00:00", "by": "Sam", "signal": "SIGTERM", "pid": 1}}
ANSWERED = {"number": 1, "at": "2026-10-09T10:36:00+00:00", "question": "A?",
            "answered_at": "2026-10-09T10:41:00+00:00", "answer": "Yes."}


@pytest.mark.parametrize("another_reason", [
    STOPPED,
    {"interrupted": {"at": "2026-10-09T10:45:00+00:00", "by": "SIGINT", "terminal": True}},
    {"review": {"verdict": "fail", "findings": [{"text": "not capitalised", "blocking": True}]}},
    {"review": {"verdict": "pass-with-findings", "findings": [{"text": "no test", "blocking": False}]}},
], ids=["routemark stop", "a Ctrl-C", "a review that failed", "a review with findings"])
def test_an_answered_question_is_the_reason_only_where_nothing_else_is(another_reason):
    """A guard on "every other reason is unchanged": a run a person stopped, or one whose review
    found something, is carried on with an instruction for THAT, as it was, and its delegate is not
    told that an instruction which changes its course answers a question it already had answered.
    A question nobody answered is still said beside either, as it was."""
    assert delegate._the_question_it_asked({"questions": [ANSWERED], **another_reason}) is None
    still_open = {"number": 2, "at": "2026-10-09T10:37:37+00:00", "question": "And B?"}
    assert delegate._the_question_it_asked({"questions": [ANSWERED, still_open], **another_reason}) == {
        "at": still_open["at"], "question": "And B?"}


def test_a_stopped_run_whose_question_was_answered_keeps_the_stop_as_its_reason_as_it_was():
    because = delegate._the_reason_to_carry_on(
        "20261009T103555-de7faf", {"project": "/Users/someone/project", "questions": [ANSWERED], **STOPPED},
        {"text": "Go another way."})
    assert because == {"stopped": {"at": STOPPED["stopped"]["at"], "by": "Sam"}, "instruction": "Go another way."}


def test_a_passing_review_does_not_close_a_run_whose_question_was_answered():
    """A review that passed with nothing to send back is no reason by itself (and none was needed
    to carry an answer through): the question is, as an unanswered one beside such a review was."""
    earlier = {"project": "/Users/someone/project", "questions": [ANSWERED],
               "review": {"verdict": "pass", "tree": "a" * 40}}
    assert delegate._the_reason_to_carry_on("20261009T103555-de7faf", earlier, {"text": "The same answer."}) == {
        "asked": {"at": ANSWERED["at"], "answered_at": ANSWERED["answered_at"]}, "instruction": "The same answer."}


# --- 2. what `routemark answer` prints, and what the console says of a question on a live run -------
#
# The founder's words, agreed 2026-10-09. The sentence it replaces, "Its delegate
# reads it where it is waiting, and carries on in the same run.", said what a delegate was told to
# do, and the second real run did not: it had stopped waiting 3 minutes 59 seconds after it asked.


def _what_answer_prints(repo, run_id: str, number: int, answer: str) -> str:
    return (f"Wrote your answer to question {number} of run {run_id}: {json.dumps(answer)}. "
            "Its delegate reads it only if it is still waiting for an answer. When the run has ended, its final "
            "words say whether it had one; if it did not, carry the run on with the same answer: "
            f'`routemark delegate --project {repo} --after {run_id} --instruction "$ANSWER_FILE"`. '
            "$ANSWER_FILE stands for a file holding your answer as plain text, and goes in place of the variable.")


def test_routemark_answer_says_the_delegate_reads_it_only_if_still_waiting_and_how_to_carry_the_run_on(machine):  # noqa: F811
    repo, run_id, _, answered = _asked_and_was_answered_while_it_went(machine)
    assert answered.stdout.splitlines() == [_what_answer_prints(repo, run_id, 1, AN_ANSWER)], answered.stdout
    assert answered.stderr == ""
    # The command it gives is the one a question still open has when its run has ended
    # (`progress.carry_on_command`, the one builder), and it is accepted: section 1.
    assert progress.carry_on_command(run_id, str(repo)) in answered.stdout


def test_the_words_answer_prints_are_held_in_one_place_with_the_project_folder_a_blank_when_it_is_not_known():
    run = "20261009T103555-de7faf"
    known = cli._an_answer_written_said(run, "/Users/someone/a project")
    assert known == (
        "Its delegate reads it only if it is still waiting for an answer. When the run has ended, its final words "
        "say whether it had one; if it did not, carry the run on with the same answer: `routemark delegate --project "
        f"'/Users/someone/a project' --after {run} --instruction \"$ANSWER_FILE\"`. {progress.ANSWER_FILE_SAID}")
    assert cli._an_answer_written_said(run, None) == (
        "Its delegate reads it only if it is still waiting for an answer. When the run has ended, its final words "
        "say whether it had one; if it did not, carry the run on with the same answer: `routemark delegate --project "
        f'"$PROJECT_FOLDER" --after {run} --instruction "$ANSWER_FILE"`. '
        f"{progress.ANSWER_FILE_AND_PROJECT_FOLDER_SAID}")
    source = Path(cli.__file__).parent
    for words in ("reads it only if it is still waiting for an answer", "reads it where it is waiting"):
        holding = [path.name for path in sorted(source.rglob("*.py")) if words in path.read_text()]
        assert holding == (["cli.py"] if "only if" in words else []), (words, holding)
    assert Path(cli.__file__).read_text().count("reads it only if it is still waiting for an answer") == 1


def test_a_credential_in_the_project_path_on_the_record_does_not_come_out_of_those_words_whole():
    """The project's path is read off the run's record, which on an open project a delegate can
    reach: it goes through the remover inside the one builder of the command, as it does wherever
    else that command is printed. Built here, so no secret-shaped string sits in the repository."""
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2
    said = cli._an_answer_written_said("20261009T103555-de7faf", f"/Users/someone/{key}/project")
    assert "/Users/someone/" in said and "/project" in said, "the path was never said, so nothing was looked at"
    assert key not in said, said


@pytest.mark.parametrize("project", ["/Users/someone/a project", None], ids=["known", "not known"])
def test_the_command_answer_prints_is_one_a_shell_reads_with_its_blanks_named(project):
    """A printed command carries named blanks in double quotes, never angle brackets (AGENTS.md):
    it parses, and it holds no shell operator outside quotes."""
    import shlex
    import subprocess

    said = cli._an_answer_written_said("20261009T103555-de7faf", project)
    command = said.split("`")[1]
    done = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
    assert done.returncode == 0, f"{command!r} does not parse: {done.stderr}"
    operators = [token for token in shlex.shlex(command, posix=True, punctuation_chars=True)
                 if token and set(token) <= set("<>|();&")]
    assert not operators, f"{command!r} holds {operators} outside quotes"
    words = shlex.split(command)
    assert words[-1] == "$ANSWER_FILE" and words[3] == (project or "$PROJECT_FOLDER"), words


# --- 3. the fake harness and the shipped skills, brought level with the second real run -------------
#
# Pinned where each was already pinned, and moved there with the change:
# - the fake says its wait TWICE with no answer, a step each, then does its later work and ends by
#   itself, and says it once where the answer is there at the first:
#   `tests/test_fake_harness_matches_the_real_one.py` (the real run's shape, beside the other real
#   runs) and `tests/test_after_b25_w.py` (its header, and the test that pinned one wait);
# - what the skills say of when to answer, of a late answer and of the continuation:
#   `tests/test_after_b25_w.py` section 4 and `tests/test_b25_c_skills.py`, with the sentence about a
#   run without the launcher pinned against `delegate` and `wait` themselves in `tests/test_b25_c.py`.
# What a delegate is told (`delegate.SANDBOXED`, `delegate.ASKING`, `delegate.STANDING`) is the
# founder's words, and this track changed none of them. Nothing of them is pinned a second time here:
# their own tests are `tests/test_b25_c.py` and `tests/test_after_b25_w.py`.
# What is here is the console's page, whose words are pinned by running it in `tests/test_console_page.py`.


def test_the_consoles_words_for_a_question_on_a_run_still_going_are_held_once_in_the_page():
    """What the page says is pinned where the page's other words are, by running it
    (`tests/test_console_page.py`). Here: one place holds the sentence, and the one it replaces,
    which said the delegate IS waiting, is gone from the page."""
    page = (Path(cli.__file__).parent / "page" / "console.js").read_text()
    assert page.count("The run is still going; the delegate may still be waiting for the answer.") == 1
    assert "The delegate is waiting." not in page
