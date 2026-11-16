"""The final pass of M6's package half (2026-10-13, UTC): two more moments a waiting line is sent.

The founder's "A" of 2026-10-13, after the two reviews (`docs/reviews/team-edition-m6/FINAL-PACKAGE.md`,
item 1). TEAM-1 now reads: "A line is sent when a judgement ends, when a command returns for a question,
when a question is answered and when a task is carried on, the way a finished task's row is, and nothing
waits for it (TEAM-4)."

* **When a task is carried on.** The two reviewers' tests of it (`m6/package-review-a` and
  `m6/package-review-b`, each its finding 2) are tests of this branch now. Both were red on the fixed
  commit `dd678c98` before the send was built, on their own last assertions; each says where it differs
  from what its reviewer wrote.
* **When any command returns for a question.** `delegate` on the launcher's path returns for one as
  `wait` does, and the one place both commands say a return with the run still going
  (`cli._still_running`) starts the send. The tests of it here are of that place and of the launcher's
  own wait, in this process on a record written by hand, as `tests/test_after_b25_q_wait.py` tests that
  loop; the guarantee test drives the whole command against a launcher served by hand
  (`tests/guarantees/test_team_1_format_4_guarantees.py`).

No request leaves: where a machine is connected the sender's process is a stand-in that sends nothing,
with the organisation's lock held; the tests of the one place count calls of the sender's start and
connect nothing. Nobody here is real.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))     # the pretend machine, the founder's
sys.path.insert(0, str(REPO / "tests" / "guarantees"))  # the format-4 file's own helpers

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
import test_team_1_format_4_guarantees as g  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture)
from test_ask import a_question_planted  # noqa: E402
from test_launcher import short  # noqa: E402,F401  (fixture)
from test_team_1_format_4_guarantees import sends  # noqa: E402,F401  (fixture)

from routemark import cli, delegate, organisations as orgs, runs as the_runs, summary, waiting  # noqa: E402

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)


# --- 1. A task carried on: the earlier attempt's line leaves the document, and a send starts then -------
#
# TEAM-15: "It counts a task's latest attempt alone." A run that ended with its question open cannot be
# answered (`routemark answer` says to carry it on), so carrying it on IS how its question is answered.
# The earlier attempt's line leaves the document the moment the new attempt's record is first written;
# until this pass no send started there, and the organisation's queue went on showing the earlier run as
# waiting for the whole length of the new attempt.


def test_a_line_that_went_because_its_task_was_carried_on_is_not_left_at_the_service(machine, sends):
    """Review A's finding 2, its test. As the reviewer wrote it, the watcher counted the senders the
    moment it saw the line gone; the sender is started by the statement after the one that writes the
    record, so the watcher, having seen the line gone, now gives that statement its turn (a bound, not
    a speed) before it counts. Otherwise as written."""
    repo = g._ours(machine)
    still_going = machine.tmp / "the-carry-on-is-still-going"
    seen: dict = {}
    with g._connected(), routemark.in_this_process():
        # The first attempt asks, waits a second for an answer nobody gives, and ends.
        fake_harness.takes_its_time(machine, asks=g.QUESTION, waits_for_its_answer="1")
        started, first = routemark.delegate(machine, repo)
        assert started.returncode == 0, started.stdout + started.stderr
        assert [(line["run"], line["waits_on"]) for line in g._document(machine)["waiting"]] == [
            (first["run"], "answer")], "the first attempt is not waiting on an answer, so nothing was looked at"

        still_going.write_text("")
        fake_harness.takes_its_time(machine, while_this_is_there=still_going)
        before = len(sends.at)

        def look_while_it_runs():
            """Once the new attempt's record is there, what the document holds and how many sends have
            started since the carry-on began; then the new attempt is let finish."""
            try:
                ends = time.monotonic() + WITHIN
                while time.monotonic() < ends:
                    lines = [line["run"] for line in summary.document(g.ORG)["waiting"]]
                    if first["run"] not in lines and len(list((machine.state / "runs").iterdir())) >= 2:
                        while len(sends.at) == before and time.monotonic() < ends:
                            time.sleep(0.05)
                        seen["lines"], seen["sends"] = lines, len(sends.at) - before
                        break
                    time.sleep(0.05)
            finally:
                still_going.unlink()

        watcher = threading.Thread(target=look_while_it_runs)
        watcher.start()
        try:
            carried, _ = routemark.delegate(machine, repo, after=first["run"], instruction=g.ANSWER)
        finally:
            watcher.join(WITHIN)
        assert carried.returncode == 0, carried.stdout + carried.stderr
    assert seen.get("lines") == [], (
        f"the earlier attempt's line had not left the document while the new one ran, so nothing was looked at: {seen}")
    assert seen["sends"] >= 1, (
        "the earlier attempt's line left the document when its task was carried on, and no send was started: "
        "the service's queue shows that run as waiting on an answer until the new attempt ends")


def test_a_line_that_goes_when_its_task_is_carried_on_is_sent_while_the_next_attempt_is_still_going(
        machine, sends):
    """Review B's finding 2, its test, as written but for its name, which said what was wrong ("... is
    not sent until the next attempt has ended"): what each sender started during the carry-on would
    find, as how many runs are still going at its start."""
    repo = g._ours(machine)
    fake_harness.takes_its_time(machine, asks=g.QUESTION, waits_for_its_answer="1")
    with g._connected():
        with routemark.in_this_process():
            started, first = routemark.delegate(machine, repo)
            assert started.returncode == 0, started.stdout + started.stderr
            assert [(line["run"], line["waits_on"]) for line in g._document(machine)["waiting"]] == [
                (first["run"], "answer")], "the run did not end with its question open, so nothing was looked at"
            machine.install_fake_harness()  # the attempt that carries it on asks nothing
            # What each sender started from here on would find: how many runs are still going.
            sends.then = lambda: len(the_runs.unfinished()[0])
            before = len(sends.seen)
            carried, _ = routemark.delegate(machine, repo, after=first["run"], instruction=g.ANSWER)
            assert carried.returncode == 0, carried.stdout + carried.stderr
            during = sends.seen[before:]
            assert [line for line in g._document(machine)["waiting"] if line["run"] == first["run"]] == [], (
                "the earlier attempt still has its line, so nothing was looked at")
    assert during, "the carried-on attempt started no sender at all, so nothing was looked at"
    assert any(still_going for still_going in during), (
        "the question's line went when its task was carried on, and no send was started until the "
        f"carried-on attempt had ended (runs still going at each sender's start: {during}): for the whole "
        "of that attempt the organisation's queue shows a run waiting on an answer that was given")


def test_a_first_attempt_starts_no_send_before_its_end(machine, sends):
    """A pin, written with the code: a FIRST attempt carries nothing on, so the one send it starts is its
    end's own (M4b), and none starts when its record is first written."""
    repo = g._ours(machine)
    with g._connected(), routemark.in_this_process():
        sends.then = lambda: len(the_runs.unfinished()[0])
        before = len(sends.seen)
        started, _ = routemark.delegate(machine, repo)
        assert started.returncode == 0, started.stdout + started.stderr
        during = sends.seen[before:]
    assert during == [0], (
        f"a first attempt started a send other than its end's own (runs still going at each sender's start: {during})")


# --- 2. Any command that returns for a question starts a send, and one place decides it ----------------
#
# `delegate` on the launcher's path waits on a run it did not start (`delegate._wait_for_the_launched_run`)
# and returns for a question as `wait` does; with the launcher that is how a Controller first learns of
# one. Until this pass it started no send: with no console open the next send was the answer's own, by
# which time the line was gone, so that question never reached the queue (the builder's note 20). Both
# commands say a return with the run still going through `cli._still_running`, which is where the send
# now starts, for a return for a question and for no other.


@pytest.fixture
def started(monkeypatch):
    """Each start of the sender, counted where every moment asks for it (`organisations.trigger`)."""
    calls: list = []
    monkeypatch.setattr(orgs, "trigger", lambda: calls.append(time.monotonic()))
    return calls


def _a_run_whose_delegate_asks_after_the_first_look(monkeypatch):
    """A run as it stands while its delegate goes, written by hand, whose delegate asks a question
    straight after the first look anything takes at its ask folder: so the question is new to whatever
    wait is on the run, whatever the machine's load (`tests/test_after_b25_q_wait.py`). The run, its
    record's directory and the list every look is counted in."""
    from routemark import state
    from test_after_b25_q_wait import _after_the_waits_first_look
    from test_pw_w_wait import RUN, _a_run, _plant

    kept = _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None}, session="ses_1",
                         usage={"steps": 1, "output": 10}))
    folder = state.open_home() / "work" / f"{RUN}.ask"
    folder.mkdir(parents=True)
    return RUN, kept, _after_the_waits_first_look(monkeypatch, lambda: a_question_planted(folder))


def _the_launchers_wait_left(monkeypatch, run, kept, seconds):
    """`delegate`'s own wait on a launched run, in this process, its clock stood still but for its own
    sleeps (so which pass its bound and its look fall at is certain): the way it was left."""
    from test_after_b25_q_wait import _AClockThatMovesOnlyWhenTheWaitSleeps

    monkeypatch.setattr(delegate, "time", _AClockThatMovesOnlyWhenTheWaitSleeps())
    with pytest.raises(waiting.StillRunning) as left:
        delegate._wait_for_the_launched_run(run, kept, lambda line: None, up_to=seconds, up_to_said=f"{seconds}s")
    return left.value


def test_delegates_wait_on_a_launched_run_that_returns_for_a_question_starts_a_send(
        short, capsys, monkeypatch, started):
    """The launcher's own wait, run in this process on a record written by hand (a launched run cannot
    be made to ask at a chosen pass of the command that waits on it), and what `delegate` then does
    with the way that wait was left."""
    run, kept, looks = _a_run_whose_delegate_asks_after_the_first_look(monkeypatch)
    left = _the_launchers_wait_left(monkeypatch, run, kept, 300)
    assert looks and left.asked, "the wait did not return for a question, so nothing was looked at"
    assert started == [], "a send started before the command had said anything"
    capsys.readouterr()
    assert cli._still_running(left, False) == waiting.EXIT_STILL_RUNNING
    said = capsys.readouterr().out
    assert "asked a question, so this wait returned" in said, said
    assert len(started) == 1, (
        f"`delegate` returned for a question its delegate asked, and started {len(started)} sends: the "
        "question's line reaches the organisation's queue only if something else sends it")


def test_delegates_wait_that_returns_at_its_bound_starts_no_send(short, capsys, monkeypatch, started):
    """A pin: a wait that ran to its bound did not return for a question, even with one asked since its
    first look (the builder's note 21, which is `wait`'s rule too)."""
    run, kept, looks = _a_run_whose_delegate_asks_after_the_first_look(monkeypatch)
    left = _the_launchers_wait_left(monkeypatch, run, kept, 1)
    assert looks and not left.asked, "the wait did not return at its bound, so nothing was looked at"
    capsys.readouterr()
    assert cli._still_running(left, False) == waiting.EXIT_STILL_RUNNING
    assert f"Run {run} has not ended after 1s of waiting." in capsys.readouterr().out
    assert started == [], "a wait that returned at its bound started a send"


def test_a_wait_that_returns_for_a_question_starts_one_send_and_not_two(short, capsys, monkeypatch, started):
    """`routemark wait` goes through the same place: the rule is written once, so a wait that returns
    for a question starts ONE send, once what it says is said."""
    run, _, looks = _a_run_whose_delegate_asks_after_the_first_look(monkeypatch)
    capsys.readouterr()
    assert cli.main(["wait", "--run", run, "--wait-up-to", "300s"]) == waiting.EXIT_STILL_RUNNING
    assert looks and "asked a question, so this wait returned" in capsys.readouterr().out
    assert len(started) == 1, f"a wait that returned for a question started {len(started)} sends"


def test_a_wait_ended_by_a_signal_or_its_bound_starts_no_send(short, capsys, started):
    """A pin of the one place: it starts a send for a return for a question, and for no other."""
    from test_pw_w_wait import RUN, _a_run, _plant

    _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None}, session="ses_1",
                  usage={"steps": 1, "output": 10}))
    for still in (waiting.StillRunning(RUN, "9m"), waiting.StillRunning(RUN, "9m", "SIGTERM")):
        for as_json in (False, True):
            assert cli._still_running(still, as_json) == waiting.EXIT_STILL_RUNNING
    capsys.readouterr()
    assert started == [], "a wait that did not return for a question started a send"
