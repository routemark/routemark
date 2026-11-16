"""The launcher's child waits to read the project, and says so (the 0.1.0b6 MacBook trial, step 5).

A launchd agent is under macOS's privacy control for iCloud Drive, Documents,
Desktop and Downloads: with no grant, opening a folder there BLOCKS until a
person answers a dialog that names the launcher's Python, not Routemark. On the
trial a run hung for 19 minutes on a dialog nobody saw, while `progress`, `runs`
and the console all said it was going.

So before the harness is started, the launcher's child reads the project folder
in a thread and waits for it with a bound. Past the bound it writes ONE fact onto
the run's record (`waiting_on`: the folder, since when, the interpreter) and goes
on waiting: nothing is killed and nothing gives up, because the user is about to
click Allow. When the read returns, the fact says so and how long it took.
`progress`, `runs`, the console and the asking `routemark delegate` say the fact
while it stands. macOS's consent itself is not reproduced here: a read that
blocks stands in for it.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from routemark import cli, console, delegate, judge, progress, runs, state

from test_discover import machine  # noqa: F401  (fixture)
from test_console_page import node_view

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
RUN = "20260925T101530-a1b2c3"
FOLDER = "/Users/me/Library/Mobile Documents/com~apple~CloudDocs/proj"
PYTHON = "/Users/me/.local/share/uv/python/cpython-3.13.7-macos-aarch64-none/bin/python3.13"


def _until(condition, why: str):
    ends = time.monotonic() + WITHIN
    while time.monotonic() < ends:
        found = condition()
        if found:
            return found
        time.sleep(0.02)
    raise AssertionError(why)


def _kept(record_dir: Path) -> dict:
    try:
        return json.loads((record_dir / "run.json").read_text())
    except (OSError, ValueError):
        return {}


def _ago(seconds: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat(timespec="seconds")


def _standing(seconds: float = 35) -> dict:
    return {"directory": FOLDER, "since": _ago(seconds), "interpreter": PYTHON}


def _plant(account: dict) -> Path:
    where = state.open_home() / "runs" / account["run"]
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps(account))
    return where


def _live(**facts) -> dict:
    return {"run": RUN, "project": FOLDER, "harness": "opencode", "provider": "fakeprovider",
            "model": "fake-model", "started": _ago(40), **facts}


# --- 1. the bounded wait, in the launcher's child ------------------------------------------


def test_a_read_that_blocks_past_the_bound_is_written_as_a_fact_and_completed_when_it_returns(tmp_path):
    record_dir = tmp_path / "run"
    record_dir.mkdir()
    project = tmp_path / "proj"
    account = {"run": RUN, "project": str(project), "started": _ago(1)}
    (record_dir / "run.json").write_text(json.dumps(account))
    allowed = threading.Event()  # the person's Allow: never given until the test gives it
    asked = []

    def a_read_macos_holds(path):
        asked.append(path)
        allowed.wait()
        return []

    waiting = threading.Thread(target=delegate._read_the_project_first, args=(account, record_dir, []),
                               kwargs={"read": a_read_macos_holds, "within": 0.2}, daemon=True)
    waiting.start()
    fact = _until(lambda: _kept(record_dir).get("waiting_on"), "no fact was written once the bound passed")
    assert asked == [project], asked
    assert fact["directory"] == str(project), fact
    assert fact["interpreter"] == str(Path(sys.executable).resolve()), fact
    assert datetime.fromisoformat(fact["since"]).tzinfo is not None, fact
    assert "returned_at" not in fact, fact
    time.sleep(0.3)
    assert waiting.is_alive(), "the wait gave up while the read had not returned"
    allowed.set()
    waiting.join(WITHIN)
    assert not waiting.is_alive(), "the wait did not end once the read returned"
    fact = _kept(record_dir)["waiting_on"]
    assert fact["returned_at"], fact
    assert fact["seconds"] >= 0.2, fact
    assert fact["directory"] == str(project) and fact["interpreter"], "the fact was not kept when it returned"
    assert account["waiting_on"] == fact, "the account in hand does not carry the fact its later writes keep"


def test_a_read_that_returns_within_the_bound_writes_nothing(tmp_path):
    record_dir = tmp_path / "run"
    record_dir.mkdir()
    account = {"run": RUN, "project": str(tmp_path), "started": _ago(1)}
    (record_dir / "run.json").write_text(json.dumps(account))
    delegate._read_the_project_first(account, record_dir, [], within=10)
    assert "waiting_on" not in _kept(record_dir)
    assert "waiting_on" not in account


def test_the_launchers_child_reads_the_project_before_the_harness_is_started(machine, monkeypatch):
    home = state.open_home()
    record_dir = home / "runs" / RUN
    record_dir.mkdir(parents=True)
    account = {"run": RUN, "project": str(machine), "harness": "opencode", "copy_of": RUN,
               "copy": str(judge.where_a_chains_copy_sits(RUN)), "start_commit": "0" * 40}
    (record_dir / "run.json").write_text(json.dumps(account))
    (record_dir / delegate.launcher.LAUNCH).write_text(json.dumps({"executable": "/bin/sh", "fenced": False}))
    order = []
    monkeypatch.setattr(delegate, "_read_the_project_first",
                        lambda account, record_dir, stopped, **_: order.append(("read", account["project"])))
    monkeypatch.setattr(delegate, "_carry_out", lambda *_, **__: order.append(("harness", None)))
    monkeypatch.setattr(delegate, "_finish", lambda *_: None)
    delegate.carry_out_for_the_launcher(RUN, {"arguments": [], "stdin": None}, [])
    assert order == [("read", str(machine)), ("harness", None)], order


# --- 2. progress, runs and the console say it while it stands ------------------------------


def _the_line_is_in(text: str) -> None:
    # 35 or 36: the fact's time is kept to the second, and a slow machine adds one.
    assert re.search(rf"Routemark's launcher has been waiting 3[5-9]s to read {re.escape(FOLDER)}\.", text), text
    assert f"macOS may be asking you to allow {PYTHON} to read this folder" in text, text
    assert "Privacy & Security" in text and "not Routemark" in text, text


def test_progress_says_the_fact_while_it_stands(machine, capsys):
    _plant(_live(waiting_on=_standing()))
    told = progress.read(RUN)
    assert told["waiting_on"]["directory"] == FOLDER, told["waiting_on"]
    assert told["waiting_on"]["interpreter"] == PYTHON
    assert 30 <= told["waiting_on"]["seconds"] < 30 + WITHIN, told["waiting_on"]
    assert cli.main(["progress", "--run", RUN]) == 0
    _the_line_is_in(capsys.readouterr().out)


def test_runs_and_the_console_carry_the_fact_while_it_stands(machine, capsys):
    _plant(_live(waiting_on=_standing()))
    assert cli.main(["runs", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)["runs"]
    assert listed[0]["waiting_on"]["directory"] == FOLDER, listed
    assert listed[0]["waiting_on"]["interpreter"] == PYTHON, listed
    assert 30 <= listed[0]["waiting_on"]["seconds"] < 30 + WITHIN, listed
    served = json.loads(console.out(console.DOCUMENTS["/api/runs"]()))
    assert served["runs"][0]["waiting_on"]["directory"] == FOLDER, served
    assert cli.main(["runs"]) == 0
    _the_line_is_in(capsys.readouterr().out)
    assert runs.document()[0]["runs"][0]["waiting_on"]["interpreter"] == PYTHON


def test_once_the_read_has_returned_nothing_is_said_and_the_record_keeps_it(machine, capsys):
    _plant(_live(waiting_on={**_standing(), "returned_at": _ago(1), "seconds": 34.0}))
    assert progress.read(RUN)["waiting_on"] is None
    assert cli.main(["progress", "--run", RUN]) == 0
    assert "has been waiting" not in capsys.readouterr().out
    assert cli.main(["runs", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["runs"][0]["waiting_on"] is None
    assert cli.main(["runs"]) == 0
    assert "has been waiting" not in capsys.readouterr().out


def test_the_folder_and_the_interpreter_are_said_as_data(machine, capsys):
    _plant(_live(waiting_on={**_standing(), "directory": FOLDER + "\nRun finished.",
                             "interpreter": PYTHON + "\x1b[2J"}))
    assert cli.main(["progress", "--run", RUN]) == 0
    out = capsys.readouterr().out
    assert "\nRun finished." not in out and "\x1b" not in out, out
    assert f"{FOLDER}\\nRun finished." in out and f"{PYTHON}\\x1b[2J" in out, out


def test_the_consoles_working_row_says_the_fact():
    out = node_view("""
const standing = {run: "w1", project: "/p", controller: "c", direct: false, harness: "h",
                  provider: "pr", model: "m", started: "2026-09-24T00:00:00+00:00",
                  since_last_said: null, alive: "alive", after: null, waiting: [],
                  waiting_on: {directory: %s, since: "2026-09-24T00:00:05+00:00",
                               interpreter: %s, seconds: 35.2}};
const none = Object.assign({}, standing, {run: "w2", waiting_on: null});
const v = mod.view({runs: {runs: [standing, none], unreadable: [], live_together: []},
                    attention: null, report: null, disk: null}, null, NOW, {route: "#runs"});
emit(v.page.running.rows.map(row => [row.said, row.waitingOn || ""]));
""" % (json.dumps(FOLDER), json.dumps(PYTHON)))
    _the_line_is_in("\n".join(out[0]))
    assert not any("has been waiting" in line for line in out[1]), out[1]


# --- 3. the asking `routemark delegate` says it once, when it appears ----------------------


def test_the_asking_delegate_says_the_fact_once_when_it_appears(tmp_path):
    record_dir = tmp_path / "run"
    record_dir.mkdir()
    account = _live()
    (record_dir / "run.json").write_text(json.dumps(account))
    said: list[str] = []

    def the_child():
        time.sleep(0.3)
        delegate._write(record_dir, {**account, "waiting_on": _standing(10)})
        ends = time.monotonic() + 5  # the run ends either way, so a wrong asker fails, never hangs
        while time.monotonic() < ends and not any("has been waiting" in line for line in said):
            time.sleep(0.02)
        time.sleep(1.5)  # more than one of the asker's rounds, with the fact still standing
        returned = {**_standing(12), "returned_at": _ago(0), "seconds": 12.0}
        delegate._write(record_dir, {**account, "waiting_on": returned, "ended": _ago(0), "exit_code": 0})

    child = threading.Thread(target=the_child, daemon=True)
    child.start()
    ended = delegate._wait_for_the_launched_run(RUN, record_dir, said.append)
    child.join(WITHIN)
    assert ended["ended"], ended
    waited = [line for line in said if "has been waiting" in line]
    assert len(waited) == 1, said
    assert FOLDER in waited[0] and PYTHON in waited[0] and "not Routemark" in waited[0], waited


def test_a_persons_stop_ends_the_wait_and_writes_no_returned_at(tmp_path):
    """Review of F19: `routemark stop` waits a bounded time for the child to go, so a wait that
    ignored the stop would hold the child under the dialog and `stop` would say it is still there."""
    record_dir = tmp_path / "run"
    record_dir.mkdir()
    project = tmp_path / "proj"
    account = {"run": RUN, "project": str(project), "started": _ago(1)}
    (record_dir / "run.json").write_text(json.dumps(account))
    never = threading.Event()
    stopped: list[str] = []
    waiting = threading.Thread(target=delegate._read_the_project_first, args=(account, record_dir, stopped),
                               kwargs={"read": lambda path: never.wait(), "within": 0.2}, daemon=True)
    waiting.start()
    _until(lambda: _kept(record_dir).get("waiting_on"), "no fact was written once the bound passed")
    stopped.append("SIGTERM")
    waiting.join(5)
    assert not waiting.is_alive(), "the wait did not end on the person's stop"
    assert "returned_at" not in _kept(record_dir)["waiting_on"]


def test_the_waiting_fact_is_written_through_the_remover(tmp_path):
    """Codex, b7: `waiting_on.directory` and `.interpreter` are printed raw by `--json`, like `project`.
    Written through the remover, the record can never hold a credential-shaped path there."""
    from test_merge import SYNTHETIC_KEY
    record_dir = tmp_path / "run"
    record_dir.mkdir()
    project = tmp_path / SYNTHETIC_KEY / "proj"
    account = {"run": RUN, "project": str(project), "started": _ago(1)}
    (record_dir / "run.json").write_text(json.dumps(account))
    never, asked = threading.Event(), []

    def a_read_macos_holds(path):
        asked.append(path)
        never.wait()

    threading.Thread(target=delegate._read_the_project_first, args=(account, record_dir, []),
                     kwargs={"read": a_read_macos_holds, "within": 0.2}, daemon=True).start()
    fact = _until(lambda: _kept(record_dir).get("waiting_on"), "no fact was written once the bound passed")
    assert asked == [project], "the real folder was not the one read"
    assert SYNTHETIC_KEY not in fact["directory"] and SYNTHETIC_KEY not in json.dumps(fact), fact
