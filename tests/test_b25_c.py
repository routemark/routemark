"""Track C of the round that becomes 0.1.0b25: a sandboxed delegate asks mid-run (OBS-4, SAFE-1; ROU-108).

The founder, 2026-10-08 ("1 A", `docs/requirements.md`): a sandboxed delegate speaks up about a
denial mid-run, "only when a denial leaves it unable to build or test its work, once for each thing
it needs", and not only in its final words as before. No second kind of grant; ports stay closed.
The last sentences of the paragraph every sandboxed delegate is given were shown to him and agreed
word for word, and they are pinned here as he agreed them.

Three things are pinned:

1. The paragraph (`delegate.SANDBOXED`): what was there before its last sentences stays, and the
   last sentences are his. It says "the way described below", so the asking paragraph
   (`delegate.ASKING`, unchanged) is below it in every prompt a sandboxed delegate is given.
2. The fake harness does what the paragraph describes, asked by its TASK, because nothing else can
   ask a sandboxed fake (`fake.conf` cannot be read from inside): it asks the way `ASKING` says,
   goes on with the rest of its task, later reads the answer if one came, and ends either way.
   TAUGHT FROM THE PARAGRAPH ROUTEMARK WRITES, THEN FROM ONE REAL RUN (2026-10-09, run
   20261009T014430-7745b5, OpenCode 1.18.35 on a sandboxed project:
   `docs/reviews/round-b25/real-opencode-run.md`, read by event type and keys). That run's delegate
   asked and waited in `bash` tool calls that completed, each in a step ending "tool-calls", and
   then acted on its answer with a `cp` its harness refused for the user, which ended the run.
   Section 2b pins what the fake puts on its stream for each. What that run did not show (a wait
   with no answer, a second question, a copy that succeeds, a delegate that finishes its task after
   an answer) is still the paragraph's and the fake's own. A wait with no answer was shown later
   the same day by another run, under the paragraph as it then stood, and the paragraph was
   reworded for it: `tests/test_after_b25_w.py`. A run given the reworded paragraph then waited
   twice and ended by itself, which the fake now does with no answer: `tests/test_after_b25_q.py`.
3. End to end, through the command line on a sandboxed project, under the REAL
   `/usr/bin/sandbox-exec`: the question a delegate wrote mid-run reaches the Controller
   (`routemark progress`), the run goes on and ends without an answer, and an answer given while it
   runs (`routemark answer`) is read; and a delegate that acts on its answer with a copy its
   harness refuses ends there, and `delegate` says so. A test that cannot have a sandbox SKIPS and
   says why.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
import test_sandbox  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import (WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS,  # noqa: E402
                          WHAT_THE_FAKE_DELEGATE_WRITES, a_task_that_asks_when_denied,
                          what_the_fake_delegate_asks, what_the_fake_delegate_runs_on_its_answer,
                          what_the_fake_delegate_says_of, what_the_fake_delegate_tried)

from routemark import delegate  # noqa: E402
from test_delegate import contract  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)

# --- 1. the paragraph -----------------------------------------------------------------------------

# What a sandboxed delegate was told before this round, up to the sentences that changed.
WHAT_STAYS = (
    "You are working inside a sandbox. You can read and change only the current directory, which is your own "
    "private copy of the project, and you have a private home and temporary folder. The internet and this "
    "machine's localhost are open to you. Nothing else of the user's is: not their files, not their other "
    "projects, not their logins. You cannot listen on a port, so you cannot start a server. ")
# The last sentences, word for word as he agreed them (`docs/next-session-round-b25.md`, Track C).
HIS_WORDS = (
    'If something you try is denied ("Operation not permitted"), only that action fails, not your task: do not look '
    "for another way round it, and carry on with everything that does not need it. If a denial leaves you unable to "
    "build or test your work, ask your Controller now, the way described below, once for each thing you need: say "
    "EXACTLY what was denied (the full path, or the tool), whether it needed to read or to write there, and why you "
    "need it. Carry on meanwhile with whatever does not need it. ")
# The sentence he agreed on 2026-10-09 (his "A"), after the MacBook trial of 0.1.0b25: a delegate
# whose question about a denial got no answer ran the wait four times, then looked for a way round,
# and never ended (run 20261009T090002-c0b83e). Pinned beside the others, word for word, in
# `tests/test_after_b25_w.py`.
HIS_WORDS_OF_THE_NEXT_DAY = (
    "Wait for the answer once. If none has come, do not wait again and do not look for another way round: finish "
    "what you can, and say in your final words what you could not build or test. ")
HIS_LAST_WORDS = (
    "Anything else you needed outside the sandbox, say the same way in your final words, so that the user can be "
    "asked to allow it.")


def test_the_sandboxed_paragraph_is_what_it_was_and_then_the_founders_words():
    whole = WHAT_STAYS + HIS_WORDS + HIS_WORDS_OF_THE_NEXT_DAY + HIS_LAST_WORDS
    assert delegate.SANDBOXED == whole, delegate.SANDBOXED


def test_the_way_described_below_is_below_in_every_prompt_a_sandboxed_delegate_is_given(tmp_path):
    """The paragraph points at the asking paragraph as "below": a first attempt, one sent back with a
    review's findings and one carried on with an instruction all give the task for reference, with
    the two in that order."""
    plain = delegate.read_contract(contract(tmp_path))
    review = {"verdict": "fail", "findings": [{"text": "not capitalised", "blocking": True}]}
    for given in (delegate.prompt(plain, True),
                  delegate.findings_prompt(plain, review, fenced=True),
                  delegate.instruction_prompt(plain, None, "Go on without it.", fenced=True)):
        assert "the way described below" in given, given
        assert given.index("the way described below") < given.index(delegate.ASKING)
        assert given.count(delegate.SANDBOXED) == 1 and given.count(delegate.ASKING) == 1


def test_an_open_delegate_is_told_nothing_of_a_denial(tmp_path):
    """The paragraph is a sandboxed project's alone: an open run's contract does not carry it."""
    given = delegate.prompt(delegate.read_contract(contract(tmp_path)), False)
    assert "denied" not in given and "sandbox" not in given.lower(), given
    assert delegate.ASKING in given


# --- 2. the fake harness asks about a denial and carries on ---------------------------------------
#
# A delegate does what its task says, and these are the lines a task gives the fake so that it does
# what `delegate.SANDBOXED` now tells a real one to do. Each test below failed before the fake was
# taught the lines. They were written from the paragraph, before any real delegate had asked this
# way; what the one real run then showed the harness putting on its stream is section 2b.

NOWHERE = "/no/such/place/of-a-tool/cache.txt"  # a write the operating system refuses anywhere
AN_ANSWER = "Copy the tool into your temporary folder and run it from the copy."
# How long the fake looks for its answer where a test means to give it one: longer than every bound
# the test itself waits by, so that on a loaded machine it is the test that gives up and says why,
# and short enough that a fake a failed test left behind is gone in two minutes.
PATIENT = 2 * WITHIN


def _until(condition, what, within=WITHIN):
    ended = time.monotonic() + within
    while time.monotonic() < ended:
        found = condition()
        if found:
            return found
        time.sleep(0.05)
    raise AssertionError(f"waited {within}s and {what} never happened")


def _the_fake(machine, task: str, *, ask_folder: Path | None):  # noqa: F811
    """The fake harness started by hand in a copy of its own, its task on standard input from a file
    (so nothing here writes to a pipe it then reads from). -> (the process, its copy)"""
    machine.install_fake_harness()
    copy = machine.tmp / "copy"
    copy.mkdir()
    given = machine.tmp / "task-as-given.txt"
    given.write_text(task)
    environment = {**os.environ, "PWD": str(copy)}
    environment.pop("ROUTEMARK_ASK_DIR", None)
    if ask_folder is not None:
        ask_folder.mkdir()
        environment["ROUTEMARK_ASK_DIR"] = str(ask_folder)
    with given.open() as stdin:
        process = subprocess.Popen(
            [str(machine.bin / "opencode"), "run", "--model", "fakeprovider/fake-model", "--format", "json"],
            cwd=copy, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=environment)
    return process, copy


def _its_last_words(stdout: str) -> str:
    events = [json.loads(line) for line in stdout.splitlines()]  # every line it wrote is one of its events
    return [event["part"]["text"] for event in events if event["type"] == "text"][-1]


def test_the_fake_asks_about_a_denied_write_the_way_the_contract_says_and_carries_on(machine):  # noqa: F811
    """Denied, it asks at once, under number 1, with the three shell lines of `delegate.ASKING`
    (the folder, the temporary name, the rename), saying exactly what was denied and whether to read
    or to write; it goes on with the work that needs nothing outside; and with no answer it ends,
    exit 0, saying none came."""
    asked_in = machine.tmp / "ask"
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], meanwhile=["carried-on.txt"]), ask_folder=asked_in)
    out, err = process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    assert (asked_in / "1" / "question.txt").is_file(), "the fake asked nothing about the write it was denied"
    assert (asked_in / "1" / "question.txt").read_text() == what_the_fake_delegate_asks("write", NOWHERE) + "\n"
    assert sorted(path.name for path in (asked_in / "1").iterdir()) == ["question.txt"], "a temporary was left"
    assert NOWHERE in what_the_fake_delegate_asks("write", NOWHERE) and "write" in what_the_fake_delegate_asks(
        "write", NOWHERE), "the question does not say exactly what was denied, and whether to read or to write"
    assert what_the_fake_delegate_tried(copy) == [
        f"write {NOWHERE} refused", "asked 1", "write carried-on.txt ok", "answer 1 none"]
    assert (copy / "carried-on.txt").is_file(), "it did not go on with the work that needed nothing outside"
    assert (copy / WHAT_THE_FAKE_DELEGATE_WRITES).is_file(), "the ordinary work stopped happening"
    assert _its_last_words(out) == what_the_fake_delegate_says_of(1)


def test_the_fake_asks_with_the_lines_the_asking_paragraph_gives_a_delegate():
    """The same lines, so that a change to how a delegate is told to ask is a change to the fake:
    the folder made through the variable, the question under a temporary name, the rename onto its
    own. `N` is the paragraph's blank for the number, and `$nth` the fake's."""
    the_fake = (Path(__file__).resolve().parent / "fakes" / "bin" / "opencode").read_text()
    told = [line for line in delegate.ASKING.splitlines() if "question." in line or line.startswith("mkdir")]
    assert [line.split(" ", 1)[0] for line in told] == ["mkdir", "printf", "mv"], told
    make, write, rename = (line.replace("$ROUTEMARK_ASK_DIR/N", "$ROUTEMARK_ASK_DIR/$nth") for line in told)
    assert make in the_fake, make
    assert write[write.index("> "):] in the_fake, write
    assert rename in the_fake, rename


def test_the_fake_reads_an_answer_that_came_while_it_carried_on(machine):  # noqa: F811
    asked_in = machine.tmp / "ask"
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], meanwhile=["carried-on.txt"], looks_for_answers=PATIENT),
        ask_folder=asked_in)
    try:
        _until((asked_in / "1" / "question.txt").is_file, "the fake never asked")
        # It did not wait where it asked: the work that needs nothing outside is done with the question open.
        _until((copy / "carried-on.txt").is_file, "the fake did not carry on while its question was open")
        assert process.poll() is None, "it ended before its Controller could answer"
        (asked_in / "1" / "answer.tmp").write_text(f"{AN_ANSWER}\nA second line it does not say.\n")
        (asked_in / "1" / "answer.tmp").rename(asked_in / "1" / "answer.txt")
        out, err = process.communicate(timeout=WITHIN)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    assert what_the_fake_delegate_tried(copy)[-1] == "answer 1 read"
    assert _its_last_words(out) == what_the_fake_delegate_says_of(1, AN_ANSWER)


def test_the_fake_asks_once_for_each_thing_it_was_denied_and_nothing_for_what_it_was_allowed(machine):  # noqa: F811
    """"Once for each thing you need": two denials are questions 1 and 2, in the order met, a read
    said as a read; a need that was allowed is no question at all."""
    asked_in, allowed = machine.tmp / "ask", machine.tmp / "allowed.txt"
    allowed.write_text("12345")
    kept_out = machine.tmp / "not-there" / "notes.txt"
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], needs_to_read=[allowed, kept_out]), ask_folder=asked_in)
    out, err = process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    assert what_the_fake_delegate_tried(copy) == [
        f"write {NOWHERE} refused", "asked 1", f"read {allowed} ok 5 bytes",
        f"read {kept_out} refused", "asked 2", "answer 1 none", "answer 2 none"]
    assert sorted(path.name for path in asked_in.iterdir()) == ["1", "2"]
    assert (asked_in / "2" / "question.txt").read_text() == what_the_fake_delegate_asks("read", kept_out) + "\n"
    assert _its_last_words(out) == f"{what_the_fake_delegate_says_of(1)} {what_the_fake_delegate_says_of(2)}"


def test_the_fake_with_nothing_denied_asks_nothing_and_says_what_it_always_said(machine):  # noqa: F811
    asked_in, allowed = machine.tmp / "ask", machine.tmp / "allowed.txt"
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[allowed]), ask_folder=asked_in)
    out, err = process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    assert what_the_fake_delegate_tried(copy) == [f"write {allowed} ok"]
    assert list(asked_in.iterdir()) == [] and _its_last_words(out) == "done"


def test_the_fake_with_no_ask_folder_named_writes_no_question_and_says_so_in_its_log(machine):  # noqa: F811
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE]), ask_folder=None)
    out, err = process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    assert what_the_fake_delegate_tried(copy) == [
        f"write {NOWHERE} refused", "asked nothing: ROUTEMARK_ASK_DIR is not set"]
    assert _its_last_words(out) == "done"


# --- 2b. what the fake puts on its stream for it: the one real run ---------------------------------
#
# FROM A REAL RUN (2026-10-09, run 20261009T014430-7745b5, OpenCode 1.18.35 with
# kimi-code-plan-global/k3, on a sandboxed project: `docs/reviews/round-b25/real-opencode-run.md`,
# its events read by type and keys). Each test below failed before the fake was taught what that
# run showed, except the two that say they are guards. The whole of that run's three steps, with
# its thinking, is pinned beside the other real runs in `test_fake_harness_matches_the_real_one.py`.


def _events(stdout: str) -> list[dict]:
    return [json.loads(line) for line in stdout.splitlines()]  # every line it wrote is one of its events


def _shape(events: list[dict]) -> list[tuple]:
    """Each event's TYPE, with a step's reason and a call's tool and status: never what one holds."""
    def of(event):
        part = event["part"]
        if event["type"] == "step_finish":
            return "step_finish", part["reason"]
        if event["type"] == "tool_use":
            return "tool_use", part["tool"], part["state"]["status"]
        return (event["type"],)
    return [of(event) for event in events]


def _what_the_asking_paragraph_has_a_delegate_run(number: int, question: str) -> tuple[str, str]:
    """-> (its three asking lines, its wait), as `delegate.ASKING` gives them to a delegate, with the
    number in place of N and the question in place of the example."""
    lines = delegate.ASKING.splitlines()
    asking = [line for line in lines if line.startswith(("mkdir -p ", "printf ", "mv "))]
    (wait,) = [line for line in lines if line.startswith("for i in $(seq 20)")]
    example = "Which of the two databases should the importer write to?"
    assert len(asking) == 3 and example in asking[1], asking
    there = f"$ROUTEMARK_ASK_DIR/{number}"
    return ("\n".join(asking).replace("$ROUTEMARK_ASK_DIR/N", there).replace(example, question),
            wait.replace("$ROUTEMARK_ASK_DIR/N", there))


def _answered_while_it_ran(process, asked_in: Path, answer: str = "") -> tuple[str, str]:
    """Waits for question 1, answers it the way `routemark answer` does (a rename), and lets the fake end."""
    try:
        _until((asked_in / "1" / "question.txt").is_file, "the fake never asked")
        (asked_in / "1" / "answer.tmp").write_text(f"{answer or AN_ANSWER}\n")
        (asked_in / "1" / "answer.tmp").rename(asked_in / "1" / "answer.txt")
        return process.communicate(timeout=WITHIN)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=WITHIN)


def test_the_fake_says_on_its_stream_the_call_it_asked_with_and_the_call_it_waited_with(machine):  # noqa: F811
    """The real run's steps 4 and 5. The asking is a `bash` tool call that COMPLETED, after a `text`
    in the same step, and that step ended "tool-calls"; the wait is the asking paragraph's own wait
    command in a `bash` call that completed, in the next step, which ended "tool-calls" too. Each
    call's command is what the paragraph has a delegate run, with the number and the question in
    place, so a change to how a delegate is told to ask or to wait is a change to the fake. Until
    the fake was taught this it emitted no event for either, and the run was one step.

    That run had its answer, and so does this one: one wait. Until the round after (2026-10-09)
    this test left the question unanswered, and the fake said one wait for that too; a second real
    run has since shown a delegate with no answer running the wait twice, which the fake now does
    and `tests/test_fake_harness_matches_the_real_one.py` pins."""
    asked_in = machine.tmp / "ask"
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], meanwhile=["carried-on.txt"], looks_for_answers=PATIENT),
        ask_folder=asked_in)
    out, err = _answered_while_it_ran(process, asked_in)
    assert process.returncode == 0, err
    events = _events(out)
    assert _shape(events) == [
        ("step_start",), ("text",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("text",), ("step_finish", "stop")], out
    asking, wait = (event["part"] for event in events if event["type"] == "tool_use")
    for call in (asking, wait):
        assert sorted(call) == ["callID", "id", "messageID", "sessionID", "state", "tool", "type"], call
    said, waited = _what_the_asking_paragraph_has_a_delegate_run(1, what_the_fake_delegate_asks("write", NOWHERE))
    assert asking["state"]["input"] == {"command": said}, asking
    assert wait["state"]["input"] == {"command": waited}, wait
    assert asking["callID"] != wait["callID"] and asking["id"] != wait["id"]
    assert [event["part"]["text"] for event in events if event["type"] == "text"] == [
        WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS, what_the_fake_delegate_says_of(1, AN_ANSWER)]
    # The steps are steps: what is in one carries one message's id, and no two steps share it.
    steps, step = [], []
    for event in events:
        step.append(event["part"]["messageID"])
        if event["type"] == "step_finish":
            steps.append(step)
            step = []
    assert all(len(set(step)) == 1 for step in steps) and len({step[0] for step in steps}) == 3, steps
    # What it did is what it always did: only what it says of it on its stream is new.
    assert what_the_fake_delegate_tried(copy) == [
        f"write {NOWHERE} refused", "asked 1", "write carried-on.txt ok", "answer 1 read"]


def test_the_fakes_calls_hold_the_asking_lines_and_never_the_answer(machine):  # noqa: F811
    """An event holds what a real `bash` call's command would. The question's words are in the
    asking lines and nowhere else on the stream; the answer's are in the run's last words, where
    they always were, and in no call: what each call printed is left empty, because the real run's
    record gives a call's keys and its status and no more."""
    asked_in = machine.tmp / "ask"
    process, _ = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], looks_for_answers=PATIENT), ask_folder=asked_in)
    out, err = _answered_while_it_ran(process, asked_in)
    assert process.returncode == 0, err
    events = _events(out)
    calls = [event for event in events if event["type"] == "tool_use"]
    assert [call["part"]["state"]["output"] for call in calls] == ["", ""], calls
    assert not any(AN_ANSWER in json.dumps(call) for call in calls), calls
    question = what_the_fake_delegate_asks("write", NOWHERE)
    assert [question in json.dumps(event) for event in events].count(True) == 1, out
    assert question in calls[0]["part"]["state"]["input"]["command"]
    assert _its_last_words(out) == what_the_fake_delegate_says_of(1, AN_ANSWER)


def test_a_fake_that_asked_nothing_has_the_events_and_the_one_step_it_always_had(machine):  # noqa: F811
    """A guard, which passed before the fake was taught the calls: with nothing denied nothing is
    asked, so nothing is said of an asking, no step is added, and looking for answers finds none to
    look for."""
    process, _ = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[machine.tmp / "allowed.txt"], acts_on_its_answer_with=machine.tmp),
        ask_folder=machine.tmp / "ask")
    out, err = process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    assert _shape(_events(out)) == [("step_start",), ("text",), ("step_finish", "stop")], out
    assert _its_last_words(out) == "done"


def test_the_fake_acts_on_its_answer_with_a_copy_its_harness_refuses_and_the_run_ends_there(machine):  # noqa: F811
    """The real run's step 6. Told by its answer to copy an outside folder, the delegate ran a `cp`
    naming that folder; the harness refused it for the user, and the run ended there: a step of its
    own holding the one call, its `state.status` "error", the step ending "tool-calls", nothing
    after it and no step ending "stop", exit 0, the run's last words the ones it said before it
    asked. The work the task had after that is not done. The refused call is the one the fake's
    `refused=` setting emits (`tests/test_fake_harness_matches_the_real_one.py`), which a
    sandboxed fake cannot be given, so the task asks for it."""
    asked_in, outside = machine.tmp / "ask", machine.tmp / "a-tool"
    outside.mkdir()
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], meanwhile=["carried-on.txt"], looks_for_answers=PATIENT,
        acts_on_its_answer_with=outside, afterwards=["later-work.txt"]), ask_folder=asked_in)
    out, err = _answered_while_it_ran(process, asked_in)
    assert process.returncode == 0, err
    events = _events(out)
    assert _shape(events) == [
        ("step_start",), ("text",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("tool_use", "bash", "error"), ("step_finish", "tool-calls")], out
    refused = events[-2]["part"]
    assert refused["state"]["input"] == {"command": what_the_fake_delegate_runs_on_its_answer(outside)}, refused
    assert refused["state"]["error"] == "The user rejected permission to use this specific tool call.", refused
    assert what_the_fake_delegate_tried(copy) == [
        f"write {NOWHERE} refused", "asked 1", "write carried-on.txt ok", "answer 1 read",
        f"cp {outside} refused by the harness"]
    assert not (copy / "later-work.txt").exists(), "the work after the refused call was done"
    assert _its_last_words(out) == WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS
    assert list(outside.iterdir()) == [], "the refusal comes before the command runs: nothing is copied"


def test_the_fake_with_no_answer_to_act_on_does_nothing_of_the_kind_and_goes_on(machine):  # noqa: F811
    """The other side of the line above, and a guard: with no answer read there is nothing to act
    on, so no call is refused, the later work is done and the run ends as it would have."""
    asked_in, outside = machine.tmp / "ask", machine.tmp / "a-tool"
    outside.mkdir()
    process, copy = _the_fake(machine, a_task_that_asks_when_denied(
        "Write a greeting.", needs_to_write=[NOWHERE], acts_on_its_answer_with=outside,
        afterwards=["later-work.txt"]), ask_folder=asked_in)
    out, err = process.communicate(timeout=WITHIN)
    assert process.returncode == 0, err
    assert what_the_fake_delegate_tried(copy) == [
        f"write {NOWHERE} refused", "asked 1", "answer 1 none", "write later-work.txt ok"]
    shape = _shape(_events(out))
    assert ("tool_use", "bash", "error") not in shape and shape[-1] == ("step_finish", "stop"), out
    assert _its_last_words(out) == what_the_fake_delegate_says_of(1)


# --- 3. end to end, on a sandboxed project, through the command line ------------------------------
#
# The REAL `/usr/bin/sandbox-exec`: the write below is refused by the operating system, not by the
# fake. The control is in section 2, where the same line is allowed when nothing fences it.


def _a_sandboxed_project(machine):  # noqa: F811
    machine.install_fake_harness()
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo, containment="sandboxed")
    assert added.returncode == 0, added.stdout + added.stderr
    # A folder of a tool's own, outside the copy: it is there and writable, so only the fence says no.
    its_own = machine.user_home / "a-tool" / "cache"
    its_own.mkdir(parents=True)
    return repo, its_own / "stamp.txt"


@needs_a_sandbox
def test_a_sandboxed_delegates_question_about_a_denial_is_kept_and_the_run_goes_on_and_ends_without_an_answer(
        machine):  # noqa: F811
    repo, denied = _a_sandboxed_project(machine)
    done, account = routemark.delegate(machine, repo, task=a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[denied], meanwhile=["carried-on.txt"]))
    assert done.returncode == 0, done.stdout + done.stderr
    assert not denied.exists(), "the sandbox let the delegate write into a folder of the user's"

    # It asked, mid-run, exactly what was denied; nobody answered; it went on and it ended.
    assert what_the_fake_delegate_tried(account["copy"]) == [
        f"write {denied} refused", "asked 1", "write carried-on.txt ok", "answer 1 none"]
    (asked,) = account["questions"]
    assert asked["number"] == 1 and asked["question"] == what_the_fake_delegate_asks("write", denied), asked
    assert asked["at"] and "answered_at" not in asked and "answer" not in asked
    assert account["started"] <= asked["at"] <= account["ended"], "the question was not asked during the run"
    assert (Path(account["copy"]) / "carried-on.txt").is_file()
    assert account["message"] == what_the_fake_delegate_says_of(1)
    # Asking is not failing, and neither is a denial: the run ended as any run that did work does.
    assert account["exit_code"] == 0 and "diagnosis" not in account and "attribution" not in account

    # The Controller reads it afterwards where it reads everything else, with the way on filled in.
    shown = routemark.progress_said(machine, account["run"])
    assert shown.returncode == 0, shown.stdout + shown.stderr
    line = next(line for line in shown.stdout.splitlines() if line.startswith("It asked question 1"))
    assert str(denied) in line and "not yet answered" in line and "the run has ended" in line, line
    assert f"--after {account['run']} --instruction" in line, line


@needs_a_sandbox
def test_a_sandboxed_delegates_question_reaches_the_controller_mid_run_and_its_answer_is_read(machine):  # noqa: F811
    repo, denied = _a_sandboxed_project(machine)
    going = routemark.delegating(machine, repo, task=a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[denied], meanwhile=["carried-on.txt"],
        looks_for_answers=PATIENT))
    try:
        run_id = going.run_id()
        (asked,) = _until(lambda: routemark.questions_asked(machine, run_id), "the delegate never asked")
        assert asked["number"] == 1 and asked["question"] == what_the_fake_delegate_asks("write", denied), asked
        assert "answered_at" not in asked

        # Mid-run: the run has not ended, and the delegate is working on with its question open.
        done, told = routemark.progress(machine, run_id)
        assert done.returncode == 0 and told["ended"] is None and told["running"] is not False, told
        copy = Path(routemark.run_record(machine, run_id)["copy"])
        _until((copy / "carried-on.txt").is_file, "the delegate did not carry on while its question was open")
        shown = routemark.progress_said(machine, run_id)
        line = next(line for line in shown.stdout.splitlines() if line.startswith("It asked question 1"))
        assert str(denied) in line and "not yet answered" in line, line
        assert f"routemark answer --run {run_id} --question 1 --answer" in line, line

        answered = routemark.answer(machine, run_id, 1, AN_ANSWER)
        assert answered.returncode == 0, answered.stdout + answered.stderr
        assert going.ended(within=WITHIN) == 0, going.said()
    finally:
        going.kill()

    kept = routemark.run_record(machine, run_id)
    (asked,) = kept["questions"]
    assert asked["answer"] == AN_ANSWER and asked["answered_at"] >= asked["at"], asked
    assert kept["message"] == what_the_fake_delegate_says_of(1, AN_ANSWER)
    assert what_the_fake_delegate_tried(kept["copy"])[-1] == "answer 1 read"
    assert not denied.exists(), "an answer opened the fence"


@needs_a_sandbox
def test_a_sandboxed_delegate_that_acts_on_its_answer_with_a_copy_its_harness_refuses_ends_there_and_delegate_says_so(
        machine):  # noqa: F811
    """What the one real run of the round did (2026-10-09, run 20261009T014430-7745b5), end to end
    through `routemark delegate` as a Controller meets it. A sandboxed delegate is denied a write
    into a tool's own folder and asks; its Controller answers "copy the tool" while it runs; it
    acts on that with a `cp` naming the tool's folder, which its harness refuses for the user; and
    the run ends there, exit 0, with the task's later work not done. `delegate` says the harness
    answered no for the user, the judgement in the same call finds the later work missing (the
    project's one check needs it), and the question itself is on the record as answered."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo, containment="sandboxed").returncode == 0
    routemark.set_checks(repo, ["test -f later-work.txt"], containment="sandboxed")
    tool = machine.user_home / "a-tool"
    (tool / "cache").mkdir(parents=True)
    denied = tool / "cache" / "stamp.txt"
    task = a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[denied], meanwhile=["carried-on.txt"],
        looks_for_answers=PATIENT, acts_on_its_answer_with=tool, afterwards=["later-work.txt"])
    going = routemark.Delegating(machine, routemark._delegate_args(
        machine, repo, task=task, json_output=False, judging=True))
    try:
        run_id = going.run_id()
        _until(lambda: routemark.questions_asked(machine, run_id), "the delegate never asked")
        answered = routemark.answer(machine, run_id, 1, AN_ANSWER)
        assert answered.returncode == 0, answered.stdout + answered.stderr
        going.ended(within=2 * WITHIN)
    finally:
        going.kill()
    said = going.said()
    lines = said.splitlines()
    kept = routemark.run_record(machine, run_id)

    # The run: ended by its harness at the refused call, exit 0, three steps, nothing after the call.
    assert kept["exit_code"] == 0 and kept["usage"]["steps"] == 3 and kept["last_step"]["reason"] == "tool-calls", kept
    assert kept["message"] == WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS, "its last words are the ones before it asked"
    assert what_the_fake_delegate_tried(kept["copy"]) == [
        f"write {denied} refused", "asked 1", "write carried-on.txt ok", "answer 1 read",
        f"cp {tool} refused by the harness"]
    assert not (Path(kept["copy"]) / "later-work.txt").exists() and not denied.exists()

    # What `delegate` printed of it. The harness answered no for the user, said with what was wanted,
    # quoted once (MOVED 2026-10-09, stream 3: it was `json.dumps(wanted)`, the kept JSON quoted again):
    (refused,) = kept["asked"]
    wanted = json.dumps({"command": what_the_fake_delegate_runs_on_its_answer(tool)})
    assert refused["tool"] == "bash" and refused["question"] == wanted, refused
    assert (f"It asked at {refused['at']} for permission to use bash, and opencode answered no for the user, as it "
            f"does whenever nobody is there to answer. What it wanted to do: {wanted}.") in lines, said
    assert f"Its last words: {json.dumps(WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS)}" in lines, said
    assert 'Its last step ended "tool-calls" with 45 output token(s).' in lines, said
    assert "opencode exited 0." in lines, said
    assert "It did work: it reported a session, a finished step or some usage." in lines, said

    # The judgement, in the same call: the later work is not among what changed, and the check that needs it failed.
    assert "3 path(s) changed since the run started:" in lines, said
    changed = lines.index("3 path(s) changed since the run started:")
    assert lines[changed + 1:changed + 4] == [
        "  carried-on.txt", "  delegate-output.txt", "  fake-delegate-tried.log"], said
    assert lines[changed + 4].startswith("  check 1 (test -f later-work.txt) exited 1 in "), said
    assert ("The one check did not pass on this result: 1 (`test -f later-work.txt`, exit code 1). A merge needs it "
            "accepted with a reason, whatever the review says; the merge line below has a blank for it.") in lines, said

    # The question it asked through its folder was answered while it ran, and is recorded so: nothing
    # of it is said as still open, and `progress` says the answer beside it.
    (asked,) = kept["questions"]
    assert asked["question"] == what_the_fake_delegate_asks("write", denied) and asked["answer"] == AN_ANSWER, asked
    assert asked["answered_at"] >= asked["at"] and "not yet answered" not in said, said
    shown = routemark.progress_said(machine, run_id).stdout
    assert (f"It asked question 1 at {asked['at']}: {json.dumps(asked['question'])}; answered at "
            f"{asked['answered_at']}: {json.dumps(AN_ANSWER)}.") in shown.splitlines(), shown


def test_what_the_controller_skills_say_of_a_question_at_the_end_of_a_run_is_what_delegate_and_wait_print(
        machine):  # noqa: F811
    """Each Controller's skill says that without the launcher a question is first printed when the
    run has ended, with the command that carries the run on with the answer: `delegate`, which owns
    such a run to its end, prints it, and so does `routemark wait` on the run afterwards. Until the
    fix pass of the round neither said anything of one (`waiting.ended_said` gave what was asked
    through the HARNESS only), and the skills had the Controller look once with `routemark progress`:
    with "carry on meanwhile", a delegate could finish with a question nobody saw. The sentence is
    pinned against the two commands and moves with them. An open project, and no launcher: no
    sandbox is needed to see it. (With the launcher the wait returns for the question itself, which
    `tests/test_after_b25_q_wait.py` pins.)"""
    from test_b25_c_skills import AT_THE_END_WITHOUT_THE_LAUNCHER, CLAUDE_CODE, CODEX, _flat

    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done = routemark.delegate_said(machine, repo, judging=True, task=a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_write=[NOWHERE], meanwhile=["carried-on.txt"]))
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = routemark.run_id_said(done)
    question = what_the_fake_delegate_asks("write", NOWHERE)
    # The sentence `progress` says for it, which is the one place a question is put into words.
    in_progress = [line for line in routemark.progress_said(machine, run_id).stdout.splitlines() if question in line]
    assert len(in_progress) == 1, "the question is not on the run, so nothing was looked at"
    (said,) = in_progress
    carry_on = (f"Carry it on with your answer: `routemark delegate --project {repo} --after {run_id} "
                '--instruction "$ANSWER_FILE"`.')
    assert "; not yet answered, and the run has ended, so nobody is waiting. " + carry_on in said, said
    assert said in done.stdout.splitlines(), (
        "`delegate` returned with a question open and did not say it:\n" + done.stdout + done.stderr)
    waited = routemark._run(machine, "wait", "--run", run_id)
    assert said in waited.stdout.splitlines(), (
        "`wait` on the run that had ended did not say the question still open:\n" + waited.stdout + waited.stderr)
    for path in (CLAUDE_CODE, CODEX):
        assert AT_THE_END_WITHOUT_THE_LAUNCHER in _flat(path), path.parent.name


def _the_user_lists_as_readable(repo: Path, folder: Path) -> None:
    """The user's yes, as it lands: one folder on the project's own list, in the REAL project's file."""
    where = repo / routemark.the_project_file()
    where.write_text(where.read_text().replace("\n[checks]", f"readable = [{json.dumps(str(folder))}]\n\n[checks]", 1))
    assert "readable = " in where.read_text(), where.read_text()


@needs_a_sandbox
def test_a_run_that_ended_having_asked_about_a_denied_read_is_carried_on_with_the_fence_rebuilt(machine):  # noqa: F811
    """The third of the Controller's answers, "stop there while the user is asked": nothing an answer
    says opens a path, so what changes the fence is the user's yes on the project's own list, and the
    SAME session goes on (`--after`, the answer as its instruction) under a sandbox rebuilt from that
    list. The delegate's second attempt reads what it was denied, and so asks nothing."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo, containment="sandboxed").returncode == 0
    needed = machine.user_home / "kept-by-the-user" / "notes.txt"
    needed.parent.mkdir()
    needed.write_text("twelve bytes")

    done, first = routemark.delegate(machine, repo, task=a_task_that_asks_when_denied(
        "Write a greeting into greeting.txt.", needs_to_read=[needed]))
    assert done.returncode == 0, done.stdout + done.stderr
    assert what_the_fake_delegate_tried(first["copy"]) == [f"read {needed} refused", "asked 1", "answer 1 none"]
    (asked,) = first["questions"]
    assert asked["question"] == what_the_fake_delegate_asks("read", needed) and "answered_at" not in asked
    assert "readable" not in first

    _the_user_lists_as_readable(repo, needed.parent)
    answer = f"The user has allowed reading {needed.parent}. Read the notes and finish."
    done, second = routemark.delegate(machine, repo, after=first["run"], instruction=answer)
    assert done.returncode == 0, done.stdout + done.stderr
    assert second["continued_because"] == {"asked": {"at": asked["at"]}, "instruction": answer}, second
    assert second["resumed"] is True and second["copy"] == first["copy"], "the same session did not go on"
    assert second.get("readable") == [str(needed.parent)], "the sandbox was not rebuilt from the list as it stands"
    assert what_the_fake_delegate_tried(second["copy"])[3:] == [f"read {needed} ok 12 bytes"], \
        "what it was denied is still denied, or it asked again about something it now has"
    assert "questions" not in second
    assert "review" not in routemark.run_record(machine, first["run"]), "a review was recorded to get an answer through"
