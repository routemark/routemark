"""DELEG-11, the hold, beyond the guarantee tests: the continuation, what a held run reads as, the
same instant, the launcher's child, and what `progress`, `runs`, `wait` and the console say of it.

The guarantee tests (`tests/charter/test_deleg_11_hold_guarantees.py`) hold the hold itself and
SAFE-4 at its words. These are the ordinary tests around them.
"""

from __future__ import annotations

import json
import re
import signal
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from routemark import cli, console, delegate, diagnose, progress, runs, waiting  # noqa: E402
from routemark.harnesses import opencode, prime  # noqa: E402

assert Machine

A_STEP = 123 + 45  # the fake's fresh tokens a step
STEPS, SLOW = 12, "0.25"


def _slow_fake(machine, **more):
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + f"steps={STEPS}\nslow={SLOW}\n"
                    + "".join(f"{name}={value}\n" for name, value in more.items()))


def _held_run(machine, repo, budget=500):
    done = routemark.delegate_said(machine, repo, budget=budget)
    assert done.returncode == 3, done.stdout + done.stderr
    run_id = routemark.run_id_said(done)
    kept = routemark.run_record(machine, run_id)
    assert "held" in kept, kept
    return done, run_id, kept


@pytest.fixture
def held(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    _slow_fake(machine)
    done, run_id, kept = _held_run(machine, repo)
    return machine, repo, done, run_id, kept


# --- the continuation ------------------------------------------------------------------------------


def test_after_a_held_run_without_a_budget_is_told_in_one_line_what_a_held_run_takes(held):
    machine, repo, _, run_id, _ = held
    done = routemark.delegate_said(machine, repo, after=run_id)
    said = done.stdout + done.stderr
    assert done.returncode == 2, said
    assert "held run is carried on with a budget or stopped with a reason" in said, said
    assert f'--after {run_id} --budget "$NEW_BUDGET"' in said, said
    assert f'routemark attribute --run {run_id} "$WHOSE" --reason "$WHY"' in said, said
    assert f"routemark abandon --run {run_id}" in said, said
    assert "--instruction" not in said.split("held run")[1].split("\n")[0], "a held run is not told to bring an instruction"
    kept = routemark.run_record(machine, run_id)
    assert "resumed_as" not in kept, "a refused continuation claimed the run"


def test_the_holds_words_and_a_continuation_without_a_budget_say_the_same_without_its_session(held):
    """DELEG-8 and MEAS-9 (his A of 2026-10-13): "approve more" is followed by the same command with
    `--new-session`, beside the size the session stands at, in the hold's own words and when `--after`
    comes without a budget."""
    import shlex

    from test_meas_9_at_a_runs_end import without_its_session

    machine, repo, done, run_id, kept = held
    size = kept["last_step"]["input"] + kept["last_step"]["cache_read"]
    approve = f'routemark delegate --project {shlex.quote(str(repo))} --after {run_id} --budget "$NEW_BUDGET"'
    expected = f"To approve more: `{approve}`. {without_its_session(approve, size)} $NEW_BUDGET stands for"
    said = " ".join((done.stdout + done.stderr).split())
    assert expected in said, said
    assert said.count("--new-session") == 1, said
    again = routemark.delegate_said(machine, repo, after=run_id)
    said = " ".join((again.stdout + again.stderr).split())
    assert again.returncode == 2, said
    assert expected in said, said


def test_a_continuation_with_a_budget_carries_the_session_on_in_the_same_copy_and_holds_against_its_own_log(held):
    machine, repo, _, first, kept = held
    done = routemark.delegate_said(machine, repo, after=first, budget=400)
    said = done.stdout + done.stderr
    second = [one for one in dict.fromkeys(re.findall(r"\b[0-9]{8}T[0-9]{6}-[0-9a-f]{6}\b", said)) if one != first]
    assert len(second) == 1, said
    (second,) = second
    again = routemark.run_record(machine, second)
    assert done.returncode == 3, said
    assert again["after"] == first and again["resumed"] is True, again
    assert again["copy_of"] == kept["copy_of"] and again["copy"] == kept["copy"], "the chain's copy moved"
    assert again["continued_because"] == {"held": kept["held"], "budget": 400}, again["continued_because"]
    assert "instruction" not in again["continued_because"]
    assert again["budget"] == 400
    # Read against this attempt's own log from zero: 3 steps of 168 pass 400, whatever the chain spent.
    assert again["held"]["budget"] == 400 and again["held"]["step"] == 3, again["held"]
    assert again["held"]["usage"]["steps"] == 3, again["held"]
    assert "this attempt's" in said, said
    assert routemark.run_record(machine, first)["resumed_as"] == second
    # The delegate was told it was held, and that it may go on: the fake keeps the task it was given.
    told = machine.harness_log()
    assert f"held at {A_STEP * 3} tokens" in told and "budget of 400" in told, told
    assert "--session" in told or kept["session"] in told, "the session was not continued"


def test_a_held_run_carried_on_in_a_new_session_is_given_its_own_work_so_far(held):
    """Triage 1 of round 0.1.0b33, his yes: a held run has no findings; carried on with `--budget`,
    no instruction and `--new-session`, the line names what it is given as "its own work so far"."""
    machine, repo, _, first, _ = held
    done = routemark.delegate_said(machine, repo, after=first, budget=100_000, new_session=True)
    said = " ".join((done.stdout + done.stderr).split())
    assert done.returncode == 0, said
    assert (f"Carrying run {first} on in a new session, in the chain's private copy at ") in said, said
    assert "The delegate is given its own work so far and what the last attempt changed" in said, said
    assert "given the findings" not in said, said


def test_a_held_run_carried_on_in_a_fresh_copy_is_given_its_own_work_so_far(held):
    """The fresh-copy line chooses the same word, in the same one place (triage 1)."""
    import shutil

    machine, repo, _, first, kept = held
    shutil.rmtree(kept["copy"])
    done = routemark.delegate_said(machine, repo, after=first, budget=100_000)
    said = " ".join((done.stdout + done.stderr).split())
    assert done.returncode == 0, said
    assert "A fresh private copy of " in said, said
    assert ("A fresh attempt costs more: the delegate is given its own work so far and what the last attempt "
            "changed") in said, said
    assert "given the findings" not in said, said


def test_an_instruction_may_go_with_the_budget_on_a_held_run(held):
    machine, repo, _, first, kept = held
    done = routemark.delegate_said(machine, repo, after=first, budget=100_000, instruction="Finish the greeting.")
    assert done.returncode == 0, done.stdout + done.stderr
    second = [one for one in re.findall(r"\b[0-9]{8}T[0-9]{6}-[0-9a-f]{6}\b", done.stdout + done.stderr)
              if one != first][0]
    again = routemark.run_record(machine, second)
    assert again["continued_because"] == {"held": kept["held"], "budget": 100_000, "instruction": "Finish the greeting."}
    assert "held" not in again, "a budget the run never passed held it"
    told = machine.harness_log()
    assert "Finish the greeting." in told and "budget of 100000" in told, told


def test_a_budget_that_is_not_above_zero_is_a_plain_problem_before_anything_is_kept(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    for budget in (0, -5):
        done = routemark.delegate_said(machine, repo, budget=budget)
        assert done.returncode == 2, done.stdout + done.stderr
        assert "whole number above zero" in done.stdout + done.stderr
        assert routemark.run_id_said(done) is None, "a run was kept"
    assert not list((machine.state / "runs").glob("*")) if (machine.state / "runs").exists() else True


# --- what a held run reads as ------------------------------------------------------------------------


def test_a_held_run_is_not_failed_is_not_counted_and_stop_says_it_already_ended(held):
    machine, repo, _, run_id, kept = held
    assert diagnose.failed(kept) is False
    assert diagnose.did_work(kept) is True
    _, told = routemark.progress(machine, run_id)
    assert told["failed"] is False and told["did_work"] is True, told
    assert told["held"] == kept["held"] and told["budget"] == 500, told
    _, report = routemark.report(machine)
    assert report["failures"]["counted"] == 0, report["failures"]
    # Stopping a held run: nothing to stop, and said so (no change to `stop`).
    done = routemark.stop(machine, run_id)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "already ended" in done.stdout + done.stderr
    assert "stopped" not in routemark.run_record(machine, run_id)
    # Stopping it with a reason: the attribution recorded today, then abandon.
    done = routemark.attribute(machine, run_id, "delegate", "it went round in circles")
    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.run_record(machine, run_id)["attribution"] == "delegate"
    _, report = routemark.report(machine)
    assert report["failures"]["counted"] == 0, "an attributed hold is still not a failure"
    assert routemark.abandon(machine, run_id).returncode == 0


def test_a_held_run_attributed_with_a_category_sends_no_category_and_the_attribution_as_before(held):
    """TEAM-1 format 5 (the triage of Codex's review of night-2, row 2): a category leaves only on an attempt
    that failed or that its review sent back, the same reading `attribution` already takes there. A hold is
    neither, so whatever the record keeps, the summary's `category` is null. `attribute` itself is unchanged:
    it keeps what it was given."""
    machine, _, _, run_id, _ = held
    done = routemark.attribute(machine, run_id, "delegate", "it went round in circles", category="other")
    assert done.returncode == 0, done.stdout + done.stderr
    kept = routemark.run_record(machine, run_id)
    assert kept["attribution"] == "delegate" and kept["attributed"]["category"] == "other", kept.get("attributed")
    shown, document = routemark.summary(machine)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    [attempt] = [attempt for task in document["tasks"] for attempt in task["runs"] if attempt["run"] == run_id]
    assert attempt["category"] is None, f"a held run sends a finding category: {attempt}"
    assert (attempt["failed"], attempt["attribution"]) == (False, None), attempt


def test_delegate_json_prints_the_record_with_held_and_the_judge_line_as_next(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    _slow_fake(machine)
    done, printed = routemark.delegate(machine, repo, budget=500)
    assert done.returncode == 3, done.stderr
    assert printed["held"]["budget"] == 500 and printed["held"]["step"] == 3, printed
    assert printed["next"] == f"routemark judge --run {printed['run']}", printed
    assert "judgement" not in printed, "a held run was judged in place"
    assert printed["log"].endswith("output.log") and "read_command" in printed, printed


# --- a hold and a person's stop in the same instant --------------------------------------------------


class _AHarness:
    def poll(self):
        return None


class _AReader:
    def is_alive(self):
        return True


def _step_finish(number: int) -> str:
    return ('{"type":"step_finish","timestamp":1,"sessionID":"ses_x","part":{"id":"prt_3_%d","sessionID":"ses_x",'
            '"messageID":"msg_1","type":"step-finish","reason":"tool-calls","cost":0.0021,'
            '"tokens":{"total":838,"input":123,"output":45,"reasoning":0,"cache":{"read":600,"write":70}}}}'
            % number)


def test_a_persons_stop_that_came_first_is_the_one_fact_and_the_hold_signals_nothing(monkeypatch):
    sent = []
    monkeypatch.setattr(delegate, "_end_what_the_harness_left", lambda pgid, number: sent.append((pgid, number)))
    stopped = ["SIGINT"]
    hold = delegate._Hold(300, opencode, stopped)
    hold.group = (4242, _AHarness(), [_AReader()])
    for number in range(4):
        hold.kept(delegate.STDOUT, _step_finish(number))
    assert stopped == ["SIGINT"], stopped
    assert hold.held is None
    assert sent == []


def test_a_hold_signals_the_group_once_through_the_one_helper_and_a_later_stop_is_not_a_second_fact(monkeypatch):
    sent = []
    monkeypatch.setattr(delegate, "_end_what_the_harness_left", lambda pgid, number: sent.append((pgid, number)))
    stopped: list[str] = []
    hold = delegate._Hold(400, opencode, stopped)
    hold.group = (4242, _AHarness(), [_AReader()])
    hold.kept(delegate.STDERR, _step_finish(0))  # the other stream carries no event of the harness's
    hold.kept(delegate.STDOUT, _step_finish(0))
    hold.kept(delegate.STDOUT, _step_finish(1))  # 336, not past 400
    assert hold.held is None and sent == [], "held before the budget was passed"
    hold.kept(delegate.STDOUT, _step_finish(2))  # 504 > 400
    assert hold.held is not None and hold.held["step"] == 3 and hold.held["budget"] == 400, hold.held
    assert hold.held["usage"]["input"] == 369 and hold.held["at"], hold.held
    assert sent == [(4242, signal.SIGTERM)], sent
    assert stopped == [delegate.HELD]
    hold.kept(delegate.STDOUT, _step_finish(3))  # a line that still arrives after the signal
    assert sent == [(4242, signal.SIGTERM)] and hold.held["step"] == 3, "the hold signalled twice, or moved"
    delegate._a_person_stopped_it(4242, _AHarness(), [_AReader()], stopped, signal.SIGINT)
    assert stopped == [delegate.HELD, "SIGINT"], "whichever came first is the fact"
    assert stopped[0] == delegate.HELD


def test_the_hold_never_signals_a_group_that_is_no_longer_this_delegations(monkeypatch):
    sent = []
    monkeypatch.setattr(delegate, "_end_what_the_harness_left", lambda pgid, number: sent.append((pgid, number)))

    class Gone:
        def poll(self):
            return 0

    class Done:
        def is_alive(self):
            return False

    stopped: list[str] = []
    hold = delegate._Hold(100, opencode, stopped)
    hold.group = (4242, Gone(), [Done()])
    hold.kept(delegate.STDOUT, _step_finish(0))
    assert stopped == [delegate.HELD] and hold.held is not None, "the fact is recorded whatever is left to signal"
    assert sent == []


# --- the adapters name the event, and read resumably ------------------------------------------------


def test_each_adapter_names_the_line_that_carries_usage():
    assert opencode.carries_usage(_step_finish(0)) is True
    assert opencode.carries_usage('{"type":"step_start","part":{}}') is False
    assert opencode.carries_usage("not an event") is False
    assert prime.carries_usage('{"type":"message_end","message":{"role":"assistant"}}') is True
    assert prime.carries_usage('{"type":"message_update","message":{"role":"assistant"}}') is False
    assert prime.carries_usage('{"type":"turn_end","message":{}}') is False


def _opencode_stream() -> list[str]:
    lines = ['{"type":"step_start","timestamp":1,"sessionID":"ses_x","part":{"id":"p1","sessionID":"ses_x","messageID":"m1","type":"step-start"}}',
             'a line for a person',
             '{"type":"text","timestamp":1,"sessionID":"ses_x","part":{"id":"p2","sessionID":"ses_x","messageID":"m1","type":"text","text":"working"}}']
    for number in range(3):
        lines.append('{"type":"tool_use","timestamp":1,"sessionID":"ses_x","part":{"type":"tool","tool":"bash","callID":"c%d","state":{"status":"completed","input":{"command":"ls"},"output":"x"},"id":"pt%d","sessionID":"ses_x","messageID":"m1"}}' % (number, number))
        lines.append(_step_finish(number))
        lines.append('{"type":"step_start","timestamp":1,"sessionID":"ses_x","part":{"id":"p1","sessionID":"ses_x","messageID":"m1","type":"step-start"}}')
    lines.append('{"type":"reasoning","timestamp":1,"sessionID":"ses_x","part":{"id":"pr","sessionID":"ses_x","messageID":"m1","type":"reasoning","text":"hm"}}')
    lines.append('{"type":"text","timestamp":1,"sessionID":"ses_x","part":{"id":"p3","sessionID":"ses_x","messageID":"m1","type":"text","text":"done"}}')
    lines.append('{"type":"error","timestamp":1,"sessionID":"ses_x","error":{"name":"APIError","data":{"message":"quota","statusCode":403}}}')
    lines.append('{"type":"step_finish","broken json')
    return lines


def _prime_stream() -> list[str]:
    from test_prime_lean_log import _ended, _update, _written

    lines = ['{"type":"session","id":"sess-1","version":"1"}', '{"type":"turn_start"}',
             _update("wor", "wor"), _update("work", "k"),
             _written({"type": "message_end", "message": {"role": "assistant", "content": [
                 {"type": "text", "text": "working"}, {"type": "toolCall", "id": "c1", "name": "ipython", "arguments": {}}],
                 "usage": {"input": 10, "output": 5, "cacheRead": 1, "cacheWrite": 0, "totalTokens": 16},
                 "stopReason": "toolUse"}}),
             _written({"type": "message_end", "message": {"role": "toolResult", "toolCallId": "c1", "content": []}}),
             '{"type":"turn_start"}', _update("done", "done", "thinking"), _ended("all done"),
             '{"type":"agent_end","messages":[]}', '{"type":"message_end","broken']
    return lines


@pytest.mark.parametrize("adapter, lines", [(opencode, _opencode_stream()), (prime, _prime_stream())],
                         ids=["opencode", "prime"])
def test_the_resumable_reading_says_of_every_prefix_exactly_what_read_says(adapter, lines):
    """`read` is the resumable reading fed every line: one code path, so the hold's cumulative figure
    is `read`'s and nothing else, and `progress` (which reads the whole log) agrees with it line by line."""
    reading = adapter.reading()
    so_far = ""
    for line in lines:
        so_far += line + "\n"
        reading.line(line)
        assert reading.so_far() == adapter.read(so_far), f"after {line!r}"
    assert adapter.read(so_far)["usage"]["steps"] >= 2
    # A last line still arriving is nobody's event yet, in both forms.
    half = so_far + '{"type":"step_fin'
    arriving = adapter.reading()
    for line in lines:
        arriving.line(line)
    arriving.line('{"type":"step_fin', arriving=True)
    assert arriving.so_far() == adapter.read(half)
