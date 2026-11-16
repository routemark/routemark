"""Routemark's own post-run phase: after the harness has ended, before the record ends (0.1.0b10).

The MacBook trial of 2026-09-29: after every web run Routemark spent five minutes on its own
checks of the copy, `progress` said "Nothing has been said for 3 min", and the Controller sent
`routemark stop` twice. The suspicion this file was written to prove or disprove first: without
the launcher, a stop that lands in that phase kills `routemark delegate` before the harness's
session and usage are written, so the run reads as one that did no work, and `stop` offers
`abandon`, which reclaims the copy holding the delegate's work.

The phase is made to last by a test-only wrapper around `credentials.scan` in the `routemark
delegate` process itself (a `python -c` that wraps the function and then runs the command line as
`python -m routemark` would): the scan begins by leaving a marker and then waits, bounded, while a
hold file exists. No production hook. Waiting is always for a condition with a bound.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from routemark import diagnose
from routemark.errors import Problem
from test_delegate import contract, ready  # noqa: F401  (fixtures)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_progress import WITHIN, only_where_processes_can_be_looked_at, until
from test_project import repo  # noqa: F401  (fixture)

# Runs `routemark` as `python -m routemark` does, with `credentials.scan` held: it leaves the
# marker named in B10_SCAN_BEGAN and then waits while the file named in B10_SCAN_HOLD exists
# (60 s at most, so nothing outlives its test).
_HELD_SCAN = """
import os, sys, time
from routemark import credentials
real = credentials.scan
def held(*args, **kwargs):
    open(os.environ["B10_SCAN_BEGAN"], "a").close()
    ends = time.monotonic() + 60
    while os.path.exists(os.environ["B10_SCAN_HOLD"]) and time.monotonic() < ends:
        time.sleep(0.02)
    return real(*args, **kwargs)
credentials.scan = held
from routemark.cli import main
sys.exit(main(sys.argv[1:]))
"""


# The same, holding instead the harness adapter's `read`: in the `routemark delegate` process it is
# called only between the harness ending and the first write of its facts (Codex's round on
# 0.1.0b10: two stops in that window ended the process before the facts were kept).
_HELD_READ = """
import os, sys, time
from routemark.harnesses import opencode
real = opencode.read
def held(*args, **kwargs):
    open(os.environ["B10_SCAN_BEGAN"], "a").close()
    ends = time.monotonic() + 60
    while os.path.exists(os.environ["B10_SCAN_HOLD"]) and time.monotonic() < ends:
        time.sleep(0.02)
    return real(*args, **kwargs)
opencode.read = held
from routemark.cli import main
sys.exit(main(sys.argv[1:]))
"""


class _HeldInItsOwnChecks:
    """`routemark delegate` without the launcher, whose check of the copy waits for the test."""

    def __init__(self, machine, repo, script=_HELD_SCAN):
        self.machine = machine
        self.hold = machine / "scan-hold"
        self.began = machine / "scan-began"
        self.hold.write_text("while this is here Routemark's scan of the copy waits\n")
        environment = {**os.environ, "B10_SCAN_HOLD": str(self.hold), "B10_SCAN_BEGAN": str(self.began)}
        self.process = subprocess.Popen(
            [sys.executable, "-c", script, "delegate", "--project", str(repo),
             "--task", str(contract(machine)), "--harness", "opencode", "--provider", "fakeprovider",
             "--model", "fake-model"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env=environment)
        self._said: list[str] = []
        self._readers = [threading.Thread(target=self._drain, args=(handle,), daemon=True)
                         for handle in (self.process.stdout, self.process.stderr)]
        for reader in self._readers:
            reader.start()
        # Reaped the moment it ends, as the real parent of a delegate would: `stop` waits for the
        # process to be gone, and a zombie is still there to `ps`.
        self._reaper = threading.Thread(target=self.process.wait, daemon=True)
        self._reaper.start()

    def _drain(self, handle):
        for line in handle:
            self._said.append(line)

    def run_id(self):
        from routemark.judge import RUN_ID

        def arrived():
            found = RUN_ID.search("".join(self._said))
            return found.group(0) if found else None

        return until(arrived, "the run id never arrived")

    def release(self):
        self.hold.unlink(missing_ok=True)

    def ended(self):
        self.release()
        self._reaper.join(timeout=WITHIN * 3)
        for reader in self._readers:
            reader.join(timeout=WITHIN)
        return self.process.returncode

    def said(self):
        return "".join(self._said)


def _kept(machine, run_id) -> dict:
    return json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())


def _routemark(*argv, within=WITHIN * 3):
    done = subprocess.run([sys.executable, "-m", "routemark", *argv], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=within)
    return done.returncode, done.stdout + done.stderr


# --- STEP 0: the suspected P0 -------------------------------------------------------------------


def test_a_stop_while_routemark_checks_the_copy_keeps_the_work_and_never_offers_abandon(ready):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    machine, repo = ready
    going = _HeldInItsOwnChecks(machine, repo)
    try:
        run_id = going.run_id()
        until(going.began.exists, "Routemark never began its own check of the copy")

        code, said = _routemark("stop", "--run", run_id)
        going.release()
        going.ended()

        kept = _kept(machine, run_id)
        assert diagnose.did_work(kept), (
            "the harness reported a session and a finished step, and after a stop in Routemark's own "
            f"checks the record says it did no work: {sorted(kept)}")
        assert "abandon" not in said, f"stop offered abandon for a run that did work: {said}"
    finally:
        going.release()
        if going.process.poll() is None:
            going.process.kill()


# --- the harness's facts are on the record the moment it ends -----------------------------------


def _held(ready):
    """A delegation held inside Routemark's own checks: (going, run_id)."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    machine, repo = ready
    going = _HeldInItsOwnChecks(machine, repo)
    run_id = going.run_id()
    until(going.began.exists, "Routemark never began its own check of the copy")
    return going, run_id


def test_the_harnesss_facts_are_on_the_record_before_routemark_checks_the_copy(ready):
    going, run_id = _held(ready)
    try:
        kept = _kept(going.machine, run_id)
        assert "ended" not in kept, "the record ended before Routemark's own checks were done"
        assert kept.get("session") and kept.get("usage"), f"the harness's facts are not on the record: {sorted(kept)}"
        assert kept.get("exit_code") == 0, kept.get("exit_code")
        assert kept.get("harness_ended"), "the record does not say when the harness ended"
        assert diagnose.did_work(kept)
    finally:
        going.ended()
    kept = _kept(going.machine, run_id)
    assert kept.get("ended") and "credential_scan" in kept, "the record did not end whole afterwards"


def test_a_stop_while_routemark_checks_the_copy_signals_nothing_and_says_what_is_true(ready):
    going, run_id = _held(ready)
    try:
        code, said = _routemark("stop", "--run", run_id)
        assert code != 0, f"a stop that stopped nothing exited as if it had: {said}"
        assert "harness ended at" in said, said
        assert "finishing its own checks of the copy (the credential scans of what can merge and of what the harness said)" in said, said
        assert f"routemark wait --run {run_id}" in said, said
        assert "SIGKILL" not in said and "send it again" not in said.lower(), said
        assert going.process.poll() is None, "the stop ended the process doing Routemark's own checks"
    finally:
        going.ended()
    kept = _kept(going.machine, run_id)
    assert kept.get("ended") and "credential_scan" in kept, "the record did not end whole"
    assert "stopped" not in kept and "interrupted" not in kept, \
        f"a stop that stopped nothing was recorded: {kept.get('stopped') or kept.get('interrupted')}"


def test_one_sigterm_while_routemark_checks_the_copy_lets_the_record_end_whole(ready):
    """What the end of a Claude Code turn sends: the harness has ended, so the checks finish."""
    going, run_id = _held(ready)
    try:
        going.process.send_signal(signal.SIGTERM)
        # Only the checks are held: once they are let go, the process ends of its own accord.
    finally:
        code = going.ended()
    kept = _kept(going.machine, run_id)
    assert code == 0, f"the process died of the signal (exit {code}) instead of finishing its checks"
    assert kept.get("ended") and "credential_scan" in kept, "the record did not end whole"
    assert "interrupted" not in kept, "a harness that had ended on its own was recorded as interrupted"
    assert diagnose.did_work(kept)


def test_a_stop_while_routemark_checks_the_copy_is_answered_with_one_line_that_says_what_is_happening(ready):
    """A person at the terminal who presses Ctrl-C then is told why nothing seems to happen."""
    going, run_id = _held(ready)
    try:
        before = going.said()
        going.process.send_signal(signal.SIGINT)
        until(lambda: "finishing its own checks" in going.said()[len(before):],
              "nothing was said when the stop arrived")
    finally:
        going.ended()
    answered = [line for line in going.said()[len(before):].splitlines() if "finishing its own checks" in line]
    assert len(answered) == 1, answered
    assert "harness has ended" in answered[0] and "record ends when they do" in answered[0], answered


def test_a_second_sigterm_while_routemark_checks_the_copy_ends_it_with_the_facts_kept(ready):
    """A person saying it again ends the process, as a second stop always could."""
    going, run_id = _held(ready)

    def said_again():
        # Apart, as a person says it: two signals that arrive together are one to a handler.
        going.process.send_signal(signal.SIGTERM)
        time.sleep(0.2)
        return going.process.returncode is not None

    try:
        until(said_again, "saying it again did not end the process")
    finally:
        going.ended()
    kept = _kept(going.machine, run_id)
    assert diagnose.did_work(kept), "the harness's facts were lost with the process"
    assert "ended" not in kept


def test_two_stops_before_the_harnesss_facts_are_written_never_lose_them(ready):
    """Codex's round on 0.1.0b10: the harness has ended, its facts are not yet on the record, and a
    person stops twice. The second stop may end Routemark only once the facts are kept."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    machine, repo = ready
    going = _HeldInItsOwnChecks(machine, repo, script=_HELD_READ)
    try:
        run_id = going.run_id()
        until(going.began.exists, "Routemark never began reading what the harness said")
        going.process.send_signal(signal.SIGTERM)
        time.sleep(0.3)  # apart, as a person says it: two signals together are one to a handler
        going.process.send_signal(signal.SIGTERM)
        time.sleep(0.3)
    finally:
        going.ended()
    kept = _kept(machine, run_id)
    assert diagnose.did_work(kept), (
        f"two stops before the harness's facts were written lost them: {sorted(kept)}")
    code, said = _routemark("stop", "--run", run_id)
    assert "abandon" not in said, f"stop offered abandon for a run that did work: {said}"


def test_progress_says_routemark_is_finishing_its_own_checks_not_that_nothing_has_been_said(ready):
    going, run_id = _held(ready)
    try:
        code, said = _routemark("progress", "--run", run_id)
        assert code == 0, said
        assert "Nothing has been said for" not in said, said
        assert "Routemark has been finishing its own checks of the copy (the credential scans of what can merge and of what the harness said)" in said, said
        assert "ended at" in said, said
        code, told = _routemark("progress", "--run", run_id, "--json")
        finishing = json.loads(told)["finishing"]
        assert finishing and finishing["harness_ended"] == _kept(going.machine, run_id)["harness_ended"], finishing
    finally:
        going.ended()
    code, told = _routemark("progress", "--run", run_id, "--json")
    assert json.loads(told)["finishing"] is None, "a run whose record has ended is still said to be finishing"


def test_wait_at_its_bound_says_routemark_is_finishing_its_own_checks(ready):
    going, run_id = _held(ready)
    try:
        code, said = _routemark("wait", "--run", run_id, "--wait-up-to", "1")
        assert "Routemark has been finishing its own checks of the copy (the credential scans of what can merge and of what the harness said)" in said, said
        assert "Its log last grew" not in said, said
        assert "It did work." in said, said
    finally:
        going.ended()


# --- stop's words when the harness ends while the stop is on its way -----------------------------


RECORD_ID = "20260101T000000-abcdef"


def _record(machine, account, run_id=RECORD_ID) -> Path:
    from routemark import state

    state.open_home()
    where = machine / "state" / "runs" / run_id
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, "harness": "opencode", **account}))
    return where


@pytest.fixture
def a_process_that_ignores_sigterm():
    held = subprocess.Popen([sys.executable, "-c", "import signal, time; "
                             "signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); "
                             "time.sleep(120)"], stdout=subprocess.PIPE, text=True)
    held.stdout.readline()
    yield held
    held.kill()
    held.wait(timeout=WITHIN)


def test_a_stop_that_times_out_on_routemarks_own_checks_never_says_send_it_again(
        machine, a_process_that_ignores_sigterm, monkeypatch):
    """The launcher's child swallows a stop once its harness has ended: the 30 s bound runs out."""
    from routemark import progress, stop

    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    pid = a_process_that_ignores_sigterm.pid
    where = _record(machine, {"started": "2026-01-01T00:00:00+00:00",
                              "delegate_process": {"pid": pid, "since": progress._started_at(pid)}})

    def the_harness_ends_meanwhile(_process, _progress):
        kept = json.loads((where / "run.json").read_text())
        kept.update(harness_ended="2026-01-01T00:05:00+00:00", session="ses_1", usage={"steps": 1})
        (where / "run.json").write_text(json.dumps(kept))
        return False

    monkeypatch.setattr(stop, "_gone", the_harness_ends_meanwhile)
    with pytest.raises(Problem) as raised:
        stop.stop(RECORD_ID, say=lambda _line: None)
    said = f"{raised.value.message}\n{raised.value.next_action}"
    assert "SIGKILL" not in said and "Send it again" not in said, said
    assert "finishing its own checks" in said, said
    assert f"routemark wait --run {RECORD_ID}" in said, said
    assert "stopped" not in json.loads((where / "run.json").read_text())


def test_a_stop_that_reaches_a_run_whose_harness_had_already_ended_records_no_stop(
        machine, a_process_that_ignores_sigterm, monkeypatch):
    from routemark import progress, stop

    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    pid = a_process_that_ignores_sigterm.pid
    where = _record(machine, {"started": "2026-01-01T00:00:00+00:00",
                              "delegate_process": {"pid": pid, "since": progress._started_at(pid)}})

    def it_finished_on_its_own(_process, _progress):
        kept = json.loads((where / "run.json").read_text())
        kept.update(harness_ended="2026-01-01T00:05:00+00:00", ended="2026-01-01T00:05:01+00:00",
                    exit_code=1, session="ses_1", usage={"steps": 1})
        (where / "run.json").write_text(json.dumps(kept))
        return True

    monkeypatch.setattr(stop, "_gone", it_finished_on_its_own)
    with pytest.raises(Problem) as raised:
        stop.stop(RECORD_ID, say=lambda _line: None)
    said = f"{raised.value.message}\n{raised.value.next_action}"
    kept = json.loads((where / "run.json").read_text())
    assert "stopped" not in kept, "a stop that stopped nothing was recorded, and hides a failed run"
    assert diagnose.failed(kept), "the run that exited 1 no longer counts as failed"
    assert "had already ended" in said and "Nothing was stopped" in said, said
    assert f"routemark judge --run {RECORD_ID}" in said and "abandon" not in said, said


# --- what the scans read: `credentials.scan`'s walk, given what can merge -----------------------


def _a_tree(root: Path) -> None:
    (root / "src").mkdir(parents=True)
    (root / "src" / "app.py").write_text("print('hello')\n")
    (root / "node_modules" / "pkg").mkdir(parents=True)
    (root / "node_modules" / "pkg" / "index.js").write_text(f'token = "{"a1B2c3D4e5F6g7H8i9J0k" + "001"}"\n')


def test_a_scan_given_what_to_read_reads_nothing_else(tmp_path):
    from routemark import credentials

    _a_tree(tmp_path)
    (tmp_path / "src" / "settings.env").write_text(f'API_KEY="{"a1B2c3D4e5F6g7H8i9J0k" + "002"}"\n')

    scan = credentials.scan(tmp_path, only={"src/app.py", "src/settings.env"})

    assert {hit["path"] for hit in scan["hits"]} == {"src/settings.env"}, scan
    assert scan["complete"] is True


def test_a_directory_that_holds_nothing_to_read_is_never_entered(tmp_path):
    """Not entered: a directory it could not even list is not an incomplete scan, and no name in it is read."""
    from routemark import credentials

    _a_tree(tmp_path)
    locked = tmp_path / "node_modules" / "pkg"
    locked.chmod(0)
    try:
        scan = credentials.scan(tmp_path, only={"src/app.py"})
    finally:
        locked.chmod(0o755)
    assert scan == {"complete": True, "hits": [], "unscanned": []}, scan


def test_a_scan_given_nothing_to_leave_out_reads_everything_as_before(tmp_path):
    from routemark import credentials

    _a_tree(tmp_path)
    scan = credentials.scan(tmp_path)
    assert {hit["path"] for hit in scan["hits"]} == {"node_modules/pkg/index.js"}, scan


# --- the harness's facts first, then the redaction (the F2 round, ROU-95) -----------------------
#
# The founder, 2026-10-06: "exit facts first then the redaction." A real Prime run's 374 MB log
# went through the remover whole a second time BEFORE the harness's facts were written: they
# reached the record 24 minutes after the harness ended, and for those minutes `progress`, `wait`
# and `stop` said Routemark was finishing a scan that took a third of a second.

# Runs `routemark` as `python -m routemark` does, with `credentials.redact` and
# `credentials.scan_text` watched: the first time either is handed the harness's stream whole
# (more than one of its lines, a step's finish among them) -- not a line as it arrives, not a
# word of the record -- it copies the run's record as it is on disk at that instant into the
# file named in B10_FIRST_PASS_SAW, and then does what it always did.
_FIRST_WHOLE_PASS_WATCHED = """
import json, os, sys
from pathlib import Path
from routemark import credentials
seen = Path(os.environ["B10_FIRST_PASS_SAW"])
def watched(name, real):
    def first_pass(text, *args, **kwargs):
        if (not seen.exists() and isinstance(text, str) and text.count("\\n") > 1
                and '"type":"step_finish"' in text):
            records = sorted(Path(os.environ["B10_RUNS"]).glob("*/run.json"))
            record = json.loads(records[-1].read_text()) if records else None
            seen.write_text(json.dumps({"pass": name, "record": record}))
        return real(text, *args, **kwargs)
    return first_pass
credentials.redact = watched("credentials.redact", credentials.redact)
credentials.scan_text = watched("credentials.scan_text", credentials.scan_text)
from routemark.cli import main
sys.exit(main(sys.argv[1:]))
"""


def test_the_harnesss_facts_are_on_the_record_before_any_pass_over_its_whole_output(ready):
    """The time, the exit code, the session and the usage are on disk before the remover or the
    scanner reads what the harness said whole: what the record keeps of its words is redacted as
    what is kept (`credentials.redact_all` on the adapter's read), never by a pass over the output."""
    machine, repo = ready
    saw = machine / "first-whole-pass.json"
    environment = {**os.environ, "B10_FIRST_PASS_SAW": str(saw),
                   "B10_RUNS": str(machine / "state" / "runs")}
    done = subprocess.run(
        [sys.executable, "-c", _FIRST_WHOLE_PASS_WATCHED, "delegate", "--project", str(repo),
         "--task", str(contract(machine)), "--harness", "opencode", "--provider", "fakeprovider",
         "--model", "fake-model", "--no-judge", "--json"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, env=environment, timeout=WITHIN * 3)
    assert done.returncode == 0, done.stdout + done.stderr
    assert saw.exists(), "nothing ever read the harness's whole output: the scan of what it said is gone"
    first = json.loads(saw.read_text())
    kept = first["record"] or {}
    facts = {name: kept.get(name) for name in ("harness_ended", "exit_code", "session", "usage")}
    assert kept.get("harness_ended") and kept.get("exit_code") == 0 and diagnose.did_work(kept), (
        f"the record did not hold the harness's facts when the first pass over its whole output "
        f"began ({first['pass']}): {facts}")
    assert "ended" not in kept, "the record had ended before Routemark's own checks began"
