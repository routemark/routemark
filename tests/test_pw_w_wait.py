"""Track W of the paperwork round: the wait is the tool's, not the Controller's.

Two experiments (2026-09-25, 2026-09-26) saw every headless Controller that started
`routemark delegate` in the background and ended its turn kill its delegate. The founder: "The
waiting failure is the framework's fault. The solution is a mechanism, not skill text."

* `delegate --wait-up-to DURATION` (the LAUNCHER path only) returns at the bound with the facts
  -- did it do work (`diagnose.did_work`), when its log last grew, whether its process is alive
  (`progress._is_alive`) -- and the exact `routemark wait` line; the run goes on untouched.
* `routemark wait --run ID [--wait-up-to DURATION]` is the same wait on a run that exists. While
  it waits it reads, and nothing else: it signals nothing, locks nothing and writes nothing, and it
  prints nothing until it returns. (Since the one-command round, 2026-09-30, a run that has ENDED
  having done work is then judged unless `--no-judge`: `tests/test_delegate_one_command.py`.) Where the machine will not say whether a process is alive (Codex's
  sandbox), it says so and watches the record alone.
* There is no default bound. `--wait-up-to` on the direct path is a Problem raised before any
  record or copy is made, and its next step is `routemark launcher install`.
* Every plain end of `delegate --no-judge` prints the exact `routemark judge --run ID` line.

The launcher runs as a plain process here (`test_launcher.agent`); launchd is not needed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from routemark import cli, state
from routemark.errors import Problem
from test_launcher import (WITHIN, _held, _record, _the_harness, _until, agent,  # noqa: F401  (fixtures)
                           project_here, short)

RUN = "20260926T101530-a1b2c3"


def routemark(*args, timeout=WITHIN):
    return subprocess.run([sys.executable, "-m", "routemark", *args], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=timeout)


def _delegate_args(short, repo, *more):
    from test_delegate import contract

    return ["delegate", "--project", str(repo), "--task", str(contract(short)), "--harness", "opencode",
            "--provider", "fakeprovider", "--model", "fake-model", *more]


def _everything_under(home: Path) -> dict:
    """Every file under the home with its bytes and its modification time: what `wait` must not change."""
    found = {}
    for path in sorted(home.rglob("*")):
        if path.is_file() and not path.is_symlink():
            seen = path.stat()
            found[str(path)] = (path.read_bytes(), seen.st_mtime_ns)
    return found


# --- 1. the duration: one small parser, no default ----------------------------------------------


@pytest.mark.parametrize("given, seconds", [("9m", 540), ("540s", 540), ("540", 540), ("1h", 3600),
                                            ("2s", 2)])
def test_a_duration_is_a_number_of_seconds_minutes_or_hours(given, seconds):
    from routemark import waiting

    assert waiting.duration(given) == seconds


@pytest.mark.parametrize("given", ["", "0", "0s", "9x", "-1", "9 m", "m", "1.5.2m", "9M", "nine"])
def test_anything_else_is_a_problem_that_shows_the_forms_it_takes(given):
    from routemark import waiting

    with pytest.raises(Problem) as raised:
        waiting.duration(given)
    assert "9m" in raised.value.message + raised.value.next_action


def test_delegate_and_wait_have_no_default_bound():
    parsed = cli._parser().parse_args(["delegate", "--project", "p", "--task", "t"])
    assert parsed.wait_up_to is None
    parsed = cli._parser().parse_args(["wait", "--run", RUN])
    assert parsed.wait_up_to is None


# --- 2. on the direct path the bound is a Problem, and nothing is left behind ----------------


def test_wait_up_to_without_the_launcher_is_a_problem_before_anything_is_kept(short, project_here, capsys):
    home = short / "s"
    code = cli.main(_delegate_args(short, project_here, "--wait-up-to", "9m"))
    said = capsys.readouterr()
    assert code == 2, said
    assert "routemark launcher install" in said.out + said.err, said
    assert not (home / "runs").exists() or not any((home / "runs").iterdir()), "a run was kept anyway"
    assert not (home / "work").exists() or not any((home / "work").iterdir()), "a copy was made anyway"


def test_a_malformed_bound_is_a_problem_before_anything_is_kept(short, project_here, capsys):
    home = short / "s"
    code = cli.main(_delegate_args(short, project_here, "--wait-up-to", "soon"))
    assert code == 2, capsys.readouterr()
    assert not (home / "runs").exists() or not any((home / "runs").iterdir()), "a run was kept anyway"


# --- 3. every plain end of delegate --no-judge prints the judge line -------------------------


def test_a_delegation_that_finished_prints_the_judge_line_last(short, project_here, capsys):
    code = cli.main(_delegate_args(short, project_here, "--no-judge"))
    out = capsys.readouterr().out
    assert code == 0, out
    run_id = json.loads((next((short / "s" / "runs").glob("*/run.json"))).read_text())["run"]
    assert out.strip().splitlines()[-1] == f"routemark judge --run {run_id}", out


# --- 4. the bound, through the launcher --------------------------------------------------------


def test_the_bound_returns_with_the_facts_and_the_wait_line_and_the_run_goes_on(agent, project_here):
    _, home, _ = agent
    short = home.parent
    hold = _held(short)
    try:
        began = time.monotonic()
        done = routemark(*_delegate_args(short, project_here, "--wait-up-to", "2s"))
        waited = time.monotonic() - began
        said = done.stdout + done.stderr
        assert done.returncode == 3, said
        assert waited >= 2, f"it returned after {waited:.1f}s, before the bound"
        (record_file,) = (home / "runs").glob("*/run.json")
        run_id = record_file.parent.name
        lines = done.stdout.strip().splitlines()
        assert lines[-1] == f"routemark wait --run {run_id} --wait-up-to 2s", said
        assert f"Run {run_id} has not ended" in said, said
        assert "did no work so far" in said or "did work" in said, said
        assert "Its process is alive." in said, said
        assert _the_harness(short), "the run did not go on after the bound"
        kept = _record(home, run_id)
        assert "ended" not in kept and "interrupted" not in kept, kept
    finally:
        hold.unlink(missing_ok=True)
    _until(lambda: _record(home, run_id).get("ended"), "the run never ended once it was let go")
    ended = routemark("wait", "--run", run_id, "--no-judge")
    said = ended.stdout + ended.stderr
    assert ended.returncode == 0, said
    assert "opencode exited 0." in said and "It did work" in said, said
    assert ended.stdout.strip().splitlines()[-1] == f"routemark judge --run {run_id}", said


def test_a_run_that_ends_within_the_bound_is_said_as_delegate_always_says_it(agent, project_here):
    _, home, _ = agent
    short = home.parent
    done = routemark(*_delegate_args(short, project_here, "--wait-up-to", "60s", "--no-judge"))
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    (record_file,) = (home / "runs").glob("*/run.json")
    run_id = record_file.parent.name
    assert "opencode exited 0." in said and "It did work" in said, said
    assert done.stdout.strip().splitlines()[-1] == f"routemark judge --run {run_id}", said


# --- 5. routemark wait: read-only, silent until it returns ------------------------------------


def _plant(account: dict) -> Path:
    where = state.open_home() / "runs" / account["run"]
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps(account))
    return where


def _gone_process() -> dict:
    """A process of this user that has ended and been reaped: `_is_alive` reads it False."""
    from routemark import progress

    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], stdin=subprocess.DEVNULL)
    since = _until(lambda: progress._started_at(child.pid), "the process never said when it started")
    child.kill()
    child.wait(timeout=WITHIN)
    return {"pid": child.pid, "since": since}


def _a_run(**facts) -> dict:
    return {"run": RUN, "project": "/tmp/p", "harness": "opencode", "provider": "fakeprovider",
            "model": "fake-model", "started": "2026-09-26T10:15:30+00:00", "copy_of": RUN, **facts}


def test_wait_on_a_run_whose_process_is_gone_returns_at_once_with_the_facts(short, capsys):
    from test_progress import only_where_processes_can_be_looked_at

    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    _plant(_a_run(delegate_process=_gone_process()))
    began = time.monotonic()
    code = cli.main(["wait", "--run", RUN])
    out = capsys.readouterr().out
    assert time.monotonic() - began < WITHIN
    assert code == 1, out
    assert "process is not alive" in out and "recorded no end" in out, out
    assert "did no work" in out, out
    assert out.strip().splitlines()[-1] == f"routemark abandon --run {RUN}", out


def test_where_liveness_cannot_be_told_wait_says_so_and_watches_the_record_alone(short, capsys):
    """Codex's sandbox: `ps` cannot start and `os.kill` is EPERM, so `_is_alive` is None there."""
    # A process whose start time is not recorded: `_is_alive` answers "cannot tell" (None).
    _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None}))
    code = cli.main(["wait", "--run", RUN, "--wait-up-to", "1s"])
    out = capsys.readouterr().out
    assert code == 3, out
    assert "cannot be told" in out and "watched the run's record alone" in out, out
    assert out.strip().splitlines()[-1] == f"routemark wait --run {RUN} --wait-up-to 1s", out


def test_wait_keeps_watching_the_record_until_it_ends(short, capsys):
    where = _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None}))

    def the_launchers_child_finishes():
        time.sleep(1.5)
        ended = {**json.loads((where / "run.json").read_text()), "ended": "2026-09-26T10:20:00+00:00",
                 "exit_code": 0, "session": "ses_1", "usage": {"steps": 1, "output": 10}, "seconds": 5.0,
                 "copy": "/tmp/copy"}
        (where / "run.json.tmp").write_text(json.dumps(ended))
        os.replace(where / "run.json.tmp", where / "run.json")

    threading.Thread(target=the_launchers_child_finishes, daemon=True).start()
    code = cli.main(["wait", "--run", RUN, "--wait-up-to", "60s"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert out.strip().splitlines()[-1] == f"routemark judge --run {RUN}", out


def test_wait_writes_nothing_and_signals_nothing(short, capsys, monkeypatch):
    home = short / "s"
    _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None}))
    _plant({**_a_run(), "run": "20260926T101531-a1b2c4", "ended": "2026-09-26T10:20:00+00:00",
            "exit_code": 0, "session": "ses_1", "usage": {"steps": 1}, "seconds": 5.0})
    before = _everything_under(home)
    signalled = []
    real_kill = os.kill
    # A probe with signal 0 asks whether a pid is there and sends nothing: that is `_is_alive`.
    monkeypatch.setattr(os, "kill", lambda pid, number: real_kill(pid, 0) if number == 0
                        else signalled.append((pid, number)))
    monkeypatch.setattr(os, "killpg", lambda *args: signalled.append(args))
    # Read-only up to the run's end, with no flag given: the bound passes first. A run that has ended
    # having done work is judged unless told not to, and a judgement writes (`judge`'s record and lock).
    assert cli.main(["wait", "--run", RUN, "--wait-up-to", "1s"]) == 3
    assert cli.main(["wait", "--run", "20260926T101531-a1b2c4", "--no-judge"]) == 0
    capsys.readouterr()
    assert _everything_under(home) == before, "wait changed something under the state home"
    assert signalled == [], signalled


def test_wait_prints_nothing_until_it_returns(short):
    _plant(_a_run(delegate_process={"pid": os.getpid(), "since": None}))
    arrived = []
    process = subprocess.Popen([sys.executable, "-m", "routemark", "wait", "--run", RUN, "--wait-up-to", "3s"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True)
    reader = threading.Thread(target=lambda: arrived.extend(process.stdout), daemon=True)
    reader.start()
    time.sleep(1.5)
    assert process.poll() is None, "wait returned before its bound"
    assert arrived == [], f"wait printed while it was waiting: {arrived}"
    assert process.wait(timeout=WITHIN) == 3
    reader.join(WITHIN)
    assert "".join(arrived).strip().splitlines()[-1] == f"routemark wait --run {RUN} --wait-up-to 3s"
