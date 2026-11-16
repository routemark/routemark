"""OBS-6: a run the Controller lost can be stopped, at a person's word.

`routemark stop --run <id>` signals ONLY the `routemark delegate` process
Routemark started, and only when it can prove that process is still this
attempt's (`progress._is_alive` True, the one rule progress already uses).
Where it cannot prove that, it signals nothing and says so as a `Problem`
(never a new `Refusal`: that count is the founder's). Routemark never stops a
run on its own -- no timeout, no threshold -- so nothing here loops, polls or
times anything that decides to stop. The one bounded wait below is for a
process this command already signalled to be gone, and it asserts nothing
about how long that takes.

Waiting is always waiting for a condition with a bound, never a bare sleep.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from routemark import cli, stop
from routemark.errors import Problem


def _quiet(*_args, **_kwargs):
    pass

# Reuse the delegation-in-flight machinery Track 1a already proved.
from test_delegate import ready  # noqa: F401  (fixture)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)
from test_progress import (  # noqa: F401
    WITHIN,
    Delegating,
    facts,
    fake_conf,
    kept_log,
    only_where_processes_can_be_looked_at,
    running,
    until,
)

RECORD_ID = "20260101T000000-abcdef"


def _record(machine, account, run_id=RECORD_ID) -> str:
    """A run record written by hand, for the cases that need no live process."""
    from routemark import state

    state.open_home()  # marks the state home so it reads as Routemark's
    where = machine / "state" / "runs" / run_id
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, **account}))
    return run_id


def _kept(machine, run_id) -> dict:
    return json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())


def _harness_still_running(machine) -> bool:
    done = subprocess.run(["pgrep", "-f", str(machine / "bin" / "opencode")],
                          capture_output=True, text=True)
    return done.returncode == 0 and bool(done.stdout.strip())


def _stop_a_live_run(going, run_id, *extra):
    """Run `routemark stop` on a live delegation and reap the delegate as it dies.

    `stop` signals the `routemark delegate` process, which is THIS pytest
    process's child. Once it is signalled it exits, and `stop`'s own
    "is it gone yet" turns False only after the child is reaped -- so the test
    reaps it (`going.ended()`) while `stop` waits, exactly as the real parent
    of a backgrounded delegate would. `stop` is a sibling; it never reaps.
    """
    stopper = subprocess.Popen(
        [sys.executable, "-m", "routemark", "stop", "--run", run_id, *extra],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    going.ended()  # the delegate exits under stop's SIGTERM; reap so stop sees it gone
    out, err = stopper.communicate(timeout=WITHIN)
    return stopper.returncode, out, err


# --- the one case that signals: a live delegation, stopped by a person -------


def test_a_live_delegation_is_stopped_and_the_fact_is_recorded(running):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    assert _harness_still_running(going.machine), "the harness was not running to begin with"

    code, out, err = _stop_a_live_run(going, run_id, "--by", "Sam")
    said = out + err

    assert code == 0, f"a delivered, recorded stop exits 0; got {code}: {said}"
    until(lambda: not _harness_still_running(going.machine),
          "the fake harness outlived the stop")
    kept = _kept(going.machine, run_id)
    assert kept.get("interrupted"), "the delegate did not record it was interrupted"
    stopped = kept.get("stopped")
    assert stopped, "the run does not carry the fact that it was stopped"
    assert stopped["by"] == "Sam", stopped
    assert stopped["signal"] == "SIGTERM", stopped
    assert stopped["at"], "the stop was recorded without a time"
    assert isinstance(stopped["pid"], int) and stopped["pid"] > 0, stopped
    # The output names judge or abandon exactly as `diagnose.did_work` reads the
    # kept record: judge when the interrupted attempt did work, abandon when not.
    from routemark import diagnose
    verb = "judge" if diagnose.did_work(kept) else "abandon"
    assert f"routemark {verb} --run {run_id}" in said, said
    # progress afterwards reports the interruption as a fact.
    told = facts(going.machine, run_id)
    assert told["interrupted"], told


def test_json_puts_one_document_on_stdout(running):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="a little")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")

    code, out, err = _stop_a_live_run(going, run_id, "--by", "Sam", "--json")

    assert code == 0, err
    document = json.loads(out)  # exactly one document, and nothing else, on stdout
    assert document["run"] == run_id
    assert document["signalled"] is True
    assert document["stopped"]["by"] == "Sam"
    from routemark import diagnose
    assert document["did_work"] == diagnose.did_work(_kept(going.machine, run_id))
    assert document["next"].endswith(run_id)
    assert ("judge" if document["did_work"] else "abandon") in document["next"]
    assert isinstance(document["pid"], int)


# --- the cases that signal nothing -------------------------------------------


def test_a_finished_run_is_not_signalled(machine):
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00",
                               "ended": "2026-01-01T00:05:00+00:00", "harness": "opencode",
                               "delegate_process": {"pid": os.getpid(), "since": "now"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    assert "ended" in str(raised.value.message).lower()
    assert "stopped" not in _kept(machine, run_id), "a finished run had a stop written onto it"


def test_a_finished_run_through_the_command_line_exits_two(machine, capsys):
    """The wiring: a Problem leaves through `main` as exit 2, with nothing signalled."""
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00",
                               "ended": "2026-01-01T00:05:00+00:00", "harness": "opencode"})
    assert cli.main(["stop", "--run", run_id]) == 2
    assert "stopped" not in _kept(machine, run_id)


def test_a_direct_run_names_direct_end(machine):
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": None,
                               "direct": {"controller": "Claude", "began": "2026-01-01T00:00:00+00:00"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    assert "direct end" in raised.value.next_action, raised.value.next_action
    assert "stopped" not in _kept(machine, run_id)


def test_a_record_with_no_process_cannot_tell(machine):
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode"})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    message = raised.value.message.lower()
    assert "cannot tell" in message or "cannot prove" in message, raised.value.message
    assert "stopped" not in _kept(machine, run_id)


def test_a_pid_that_now_belongs_to_somebody_else_is_never_signalled(running):
    """The test process's OWN pid, with a wrong start time: `stop` must not signal it."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="a little")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    record = going.machine / "state" / "runs" / run_id / "run.json"
    account = json.loads(record.read_text())
    account["delegate_process"] = {"pid": os.getpid(), "since": "Mon Jan  1 00:00:00 2001"}
    record.write_text(json.dumps(account))

    with pytest.raises(Problem):
        stop.stop(run_id, say=_quiet)
    # If we get here the test process was not signalled: proof it never signals
    # a process it did not start.
    assert "stopped" not in json.loads(record.read_text())


def test_since_none_on_a_live_pid_cannot_tell(machine):
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                               "delegate_process": {"pid": os.getpid(), "since": None}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    assert "cannot tell" in raised.value.message.lower() or "cannot prove" in raised.value.message.lower()
    assert "stopped" not in _kept(machine, run_id)


def test_a_gone_process_says_nothing_to_stop_and_names_abandon(machine):
    """False: the process is not there any more. Nothing to stop; abandon (it did no work)."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                               "delegate_process": {"pid": os.getpid(),
                                                    "since": "Mon Jan  1 00:00:00 2001"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    # os.getpid() exists but wears a different start time -> not this attempt -> False.
    assert "abandon" in raised.value.next_action, raised.value.next_action
    assert "stopped" not in _kept(machine, run_id)


def test_a_gone_process_that_did_work_names_judge(machine):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                               "session": "some-session-id",
                               "delegate_process": {"pid": os.getpid(),
                                                    "since": "Mon Jan  1 00:00:00 2001"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    assert "judge" in raised.value.next_action, raised.value.next_action


# A run that is over and already merged or abandoned: `judge` there fails on a copy that is
# gone, a dead end (F2, item 1). Merged and abandoned are facts with times on the record; the
# stop says which in one plain sentence and offers no command.
_OVER_AND_DID_WORK = {"started": "2026-01-01T00:00:00+00:00", "ended": "2026-01-01T00:05:00+00:00",
                      "harness": "opencode", "session": "some-session-id"}


def test_a_finished_run_that_merged_says_so_and_offers_no_command(machine):
    run_id = _record(machine, {**_OVER_AND_DID_WORK,
                               "merge": {"commit": "abc1234", "branch": "main",
                                         "at": "2026-01-01T00:09:00+00:00"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    then = raised.value.next_action
    assert "routemark" not in then, f"a merged run was offered a command: {then}"
    assert f"Run {run_id} merged already, as abc1234" in then, then
    assert "nothing more is needed" in then, then


def test_a_finished_run_that_was_abandoned_says_so_and_offers_no_command(machine):
    run_id = _record(machine, {**_OVER_AND_DID_WORK,
                               "abandoned": {"at": "2026-01-01T00:09:00+00:00"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    then = raised.value.next_action
    assert "routemark" not in then, f"an abandoned run was offered a command: {then}"
    assert f"Run {run_id} was abandoned at 2026-01-01T00:09:00+00:00" in then, then
    assert "nothing more is needed" in then, then


def test_a_gone_process_whose_run_was_abandoned_offers_no_command(machine):
    """A hard-killed run writes no `ended`; abandoned afterwards, its process is simply gone."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                               "session": "some-session-id",
                               "abandoned": {"at": "2026-01-01T00:09:00+00:00"},
                               "delegate_process": {"pid": os.getpid(),
                                                    "since": "Mon Jan  1 00:00:00 2001"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    assert "routemark" not in raised.value.next_action, raised.value.next_action
    assert "was abandoned at" in raised.value.next_action, raised.value.next_action


def test_a_finished_run_that_did_work_and_is_neither_merged_nor_abandoned_keeps_judge(machine):
    run_id = _record(machine, dict(_OVER_AND_DID_WORK))
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    assert raised.value.next_action == f"routemark judge --run {run_id}", raised.value.next_action


def test_a_prime_run_leaves_the_service_and_says_so(machine):
    """Prime's work is a background service the USER owns: never stopped, never shut down."""
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "prime"})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    together = (raised.value.message + " " + raised.value.next_action)
    assert "prime-agent status" in together, together
    assert "prime-agent shutdown" in together, "the person must be told NOT to shut the service down"


def test_a_run_that_ends_in_the_check_to_kill_window_is_graceful_never_a_traceback(machine, monkeypatch):
    """B-review finding F1: os.kill was reached after the alive-check with no re-check
    and unwrapped. A run that finishes in that window (or, worse, a pid the machine has
    recycled) must give the graceful 'nothing to stop' Problem, never a ProcessLookupError
    traceback and never a signal to a process Routemark did not start.

    Modelled the way the reviewer proved it: `_is_alive` says True (alive an instant ago),
    the recorded pid is genuinely dead, so `os.kill` raises ProcessLookupError -- which the
    fix turns into the same graceful Problem as a process already gone.
    """
    from routemark import progress

    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()  # the pid is now dead; on this machine it is not yet reused
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                               "delegate_process": {"pid": child.pid, "since": "irrelevant"}})
    monkeypatch.setattr(progress, "_is_alive", lambda process: True)  # "it was alive when we looked"
    with pytest.raises(Problem) as raised:  # NOT ProcessLookupError, NOT a bare traceback
        stop.stop(run_id, say=_quiet)
    assert "nothing to stop" in raised.value.message.lower(), raised.value.message
    assert "stopped" not in _kept(machine, run_id)


def test_a_run_that_dies_between_the_two_checks_is_never_signalled(machine, monkeypatch):
    """B-review finding F1, the recycled-pid half: the re-check immediately before os.kill
    must catch a run that died in the window, so nothing is ever signalled. `_is_alive`
    returns True the first time (the gate) and False the second (the re-check), and no
    os.kill is reached at all -- proven by making os.kill fail the test if it is called.
    """
    from routemark import progress

    answers = iter([True, False])  # alive at the gate, gone at the re-check
    monkeypatch.setattr(progress, "_is_alive", lambda process: next(answers))
    signalled = []
    monkeypatch.setattr(stop.os, "kill", lambda *a: signalled.append(a))
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                               "delegate_process": {"pid": 424242, "since": "irrelevant"}})
    with pytest.raises(Problem):
        stop.stop(run_id, say=_quiet)
    assert signalled == [], "the run died between the checks; nothing must be signalled"
    assert "stopped" not in _kept(machine, run_id)


def test_a_signal_error_other_than_gone_is_a_graceful_problem_never_a_traceback(machine, monkeypatch):
    """Codex should-fix: os.kill can raise PermissionError (a reused pid now owned by
    another user) or another OSError. `main` catches only Problem/Refusal, so anything
    else would traceback after 'Stopping run...'. It must be a graceful Problem that does
    NOT claim the run was stopped and records no `stopped` fact.
    """
    from routemark import progress

    monkeypatch.setattr(progress, "_is_alive", lambda process: True)  # get past the gate

    def _permission_denied(pid, sig):
        raise PermissionError("Operation not permitted")

    monkeypatch.setattr(stop.os, "kill", _permission_denied)
    run_id = _record(machine, {"started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                               "delegate_process": {"pid": 4242, "since": "irrelevant"}})
    with pytest.raises(Problem) as raised:
        stop.stop(run_id, say=_quiet)
    assert "could not send the stop" in raised.value.message.lower(), raised.value.message
    assert "stopped" not in _kept(machine, run_id), "no stop must be recorded when it could not be sent"
