"""Track W, the founder's decision A (2026-09-26): a signal with no terminal behind it is a tool's.

Measured in this round inside Claude Code: its Bash tool, stopping a command (TaskStop, and the end
of a headless session), sends SIGTERM to the command AND to every descendant, a child started in a
session of its own included, and the lot are gone within about two seconds. Standard input was
never a terminal, in the foreground or the background. So a SIGINT or SIGTERM reaching `routemark
delegate` while its standard input is not a terminal is not a person's stop:

* on the LAUNCHER path it ends the wait and the run goes on untouched, and the command says the
  `routemark wait` line if it can;
* on the DIRECT path the harness is stopped as today (this process owns its pipes), and the record
  states the fact: the delegate command was signalled, without a terminal, with the signal's name
  and the time. Never "stopped by hand", never a person's stop.

With a terminal on standard input, today's behaviour and wording stand. The fact lives inside the
existing `interrupted` fact, as a plain key (`terminal`), never a status or a kind of record.
"""

from __future__ import annotations

import signal

import pytest

from routemark import delegate, progress, report
from routemark.errors import Problem
from test_launcher import (_record, _the_harness, _until, agent,  # noqa: F401  (fixtures)
                           project_here, short)
from test_progress import Delegating, fake_conf, until


def _held(short):
    """The fake harness, held running until the file goes, having said something first."""
    hold = short / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    fake_conf(short, until=str(hold), slow="0.05", midrun="part of the way")
    return hold


def _talking(run_id):
    """The harness has said something: it is running, and `delegate` is past looking it up."""
    until(lambda: progress.read(run_id)["since_last_said"] is not None, "the harness never said anything")


# --- the launcher path ----------------------------------------------------------------------------


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
def test_without_a_terminal_a_signal_ends_the_wait_and_the_launched_run_goes_on(agent, project_here, number):
    _, home, _ = agent
    short = home.parent
    hold = _held(short)
    asking = Delegating(short, project_here, as_json=False, at_a_terminal=False)
    try:
        run_id = asking.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        _talking(run_id)
        asking.stop(number)
        code = asking.ended()
        said = asking.said()
        assert code == 3, said
        assert said.strip().splitlines()[-1] == f"routemark wait --run {run_id}", said
        assert "stopped by hand" not in said, said
        assert _the_harness(short), "the launched run was stopped by a tool's signal"
        assert "interrupted" not in _record(home, run_id), _record(home, run_id)
    finally:
        hold.unlink(missing_ok=True)
        if asking.process.poll() is None:
            asking.process.kill()
            asking.ended()
    final = _until(lambda: _record(home, run_id).get("ended") and _record(home, run_id),
                   "the run never ended once it was let go")
    assert final["exit_code"] == 0 and "interrupted" not in final, final


def test_with_a_terminal_a_ctrl_c_still_stops_the_launched_run_as_it_always_did(agent, project_here):
    _, home, _ = agent
    short = home.parent
    hold = _held(short)
    asking = Delegating(short, project_here, as_json=False, at_a_terminal=True)
    try:
        run_id = asking.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        _talking(run_id)
        asking.stop(signal.SIGINT)
        code = asking.ended()
    finally:
        hold.unlink(missing_ok=True)
    said = asking.said()
    assert code == 2, said
    assert "stopped by hand" in said, said
    kept = _record(home, run_id)
    assert kept.get("interrupted", {}).get("by") == "SIGINT", kept
    _until(lambda: _the_harness(short) is None, "the harness outlived the stop")


# --- the direct path ------------------------------------------------------------------------------


def test_without_a_terminal_the_direct_path_stops_the_harness_and_records_the_signal_as_a_tools(
        short, project_here):
    hold = _held(short)
    asking = Delegating(short, project_here, as_json=False, at_a_terminal=False)
    try:
        run_id = asking.run_id()
        _talking(run_id)
        asking.stop(signal.SIGTERM)
        code = asking.ended()
    finally:
        hold.unlink(missing_ok=True)
    said = asking.said()
    assert code == 2, said
    assert "stopped by hand" not in said.lower(), said
    assert "signalled (SIGTERM)" in said and "without a terminal" in said, said
    kept = _record(short / "s", run_id)
    assert kept["interrupted"]["by"] == "SIGTERM" and kept["interrupted"]["at"], kept
    assert kept["interrupted"]["terminal"] is False, kept
    _until(lambda: _the_harness(short) is None, "the harness outlived the signal")
    told = "\n".join(progress.said(progress.read(run_id)))
    assert "without a terminal" in told and "by hand" not in told, told


def test_with_a_terminal_the_direct_path_says_stopped_by_hand_as_it_always_did(short, project_here):
    hold = _held(short)
    asking = Delegating(short, project_here, as_json=False, at_a_terminal=True)
    try:
        run_id = asking.run_id()
        _talking(run_id)
        asking.stop(signal.SIGINT)
        code = asking.ended()
    finally:
        hold.unlink(missing_ok=True)
    said = asking.said()
    assert code == 2, said
    assert "stopped by hand" in said, said
    kept = _record(short / "s", run_id)
    assert kept["interrupted"]["by"] == "SIGINT" and kept["interrupted"]["terminal"] is True, kept


# --- what reads `interrupted` says the true thing -------------------------------------------------

SIGNALLED = {"at": "2026-09-26T10:20:00+00:00", "by": "SIGTERM", "terminal": False}
BY_HAND = {"at": "2026-09-26T10:20:00+00:00", "by": "SIGINT"}


def _did_work(**facts) -> dict:
    return {"run": "20260926T101530-a1b2c3", "project": "/tmp/p", "harness": "opencode",
            "provider": "fakeprovider", "model": "fake-model", "session": "ses_1",
            "usage": {"steps": 2, "output": 10}, "ended": "2026-09-26T10:20:01+00:00", "exit_code": -15, **facts}


def test_the_delegates_closing_words_name_the_signal_and_no_person():
    message, next_action = delegate._what_a_stop_by_hand_says(_did_work(interrupted=SIGNALLED))
    assert "by hand" not in message, message
    assert "signalled (SIGTERM)" in message and "without a terminal" in message, message
    assert "routemark judge --run 20260926T101530-a1b2c3" in next_action, next_action
    message, _ = delegate._what_a_stop_by_hand_says(_did_work(interrupted=BY_HAND))
    assert "stopped by hand" in message, message


def test_a_run_signalled_without_a_terminal_carries_on_with_an_instruction_and_is_told_the_truth(tmp_path):
    from test_delegate import contract

    earlier = _did_work(interrupted=SIGNALLED)
    # With no instruction: the command that carries it on, and no claim that a person stopped it.
    with pytest.raises(Problem) as raised:
        delegate._the_reason_to_carry_on(earlier["run"], earlier, None)
    assert "by hand" not in raised.value.message and "without a terminal" in raised.value.message, \
        raised.value.message
    assert "--instruction" in raised.value.next_action, raised.value.next_action
    # With one: it carries on, and the fact carries the terminal key across.
    because = delegate._the_reason_to_carry_on(earlier["run"], earlier, {"text": "go on", "path": "f"})
    assert because["interrupted"]["terminal"] is False, because
    given = delegate.instruction_prompt(delegate.read_contract(contract(tmp_path)), because["interrupted"], "go on")
    assert "by hand" not in given and "without a terminal" in given, given


def test_the_report_neither_counts_it_a_failure_nor_calls_it_a_persons_stop():
    account = _did_work(interrupted=SIGNALLED)
    assert report._failed_or_sent_back(account) is None
    assert report._set_aside(account) is True
    assert "person" not in report.FAILED_ATTEMPT_DEFINITION.split("not counted")[-1] or \
        "signal" in report.FAILED_ATTEMPT_DEFINITION, report.FAILED_ATTEMPT_DEFINITION
    assert "no terminal" in report.FAILED_ATTEMPT_DEFINITION, report.FAILED_ATTEMPT_DEFINITION


def test_progress_says_a_signal_without_a_terminal_as_what_it_was():
    lines = progress.said({**{key: None for key in ("direct", "ended", "alive", "since_last_said", "steps",
                                                      "usage", "message", "waiting_on")},
                           "run": "r", "harness": "opencode", "started": "s", "seconds": 1.0,
                           "interrupted": SIGNALLED})
    said = "\n".join(lines)
    assert "without a terminal" in said and "SIGTERM" in said, said
