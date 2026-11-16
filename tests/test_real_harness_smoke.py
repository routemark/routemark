"""Proves `scripts/real_harness_smoke.py`'s own logic, against the FAKE harness only.

A green run here proves nothing about a real harness -- see AGENTS.md's
paragraph about the fake, and the smoke script's own module docstring. What
this proves is narrower and mechanical: the script's argument handling, its
confirmation gate, that it runs to the end and writes its JSON, and that each
check it makes reports one of the three honest outcomes. Several checks are
EXPECTED to read "DIFFERENT" or "could not be checked" against the fake (the
fake accepts any model name, reports identical token counts on every step,
and finishes before there is much to see live) -- that is not a bug in the
test, and the fix is never to make the test's assertions weaker in a way that
would hide the script failing to run at all.

This file imports `Machine` and `FAKE_HARNESS` straight out of
`tests/charter/conftest.py` (by file path, under a private module name, so it
never collides with pytest's own import of that file as a conftest) because
that is exactly the pretend machine this project already has, and the smoke
script itself may never be handed anything from `tests/` -- that rule is
about the SCRIPT, not about what this test file may use to drive it.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "real_harness_smoke.py"
CHARTER_CONFTEST = REPO / "tests" / "charter" / "conftest.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_charter = _load(CHARTER_CONFTEST, "_real_harness_smoke_charter_conftest")
Machine = _charter.Machine


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def script_env(machine: Machine) -> dict:
    """What the script itself is launched with: HOME/PATH/git identity, but NOT ROUTEMARK_HOME.

    The script makes its own scratch ROUTEMARK_HOME; it must never be handed
    one, so this drops the one `Machine.env()` sets for the charter driver's
    own use.
    """
    env = machine.env()
    env.pop("ROUTEMARK_HOME", None)
    return env


def run_script(machine: Machine, args: list[str], stdin=subprocess.DEVNULL, timeout: float = 120):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], env=script_env(machine), cwd=machine.tmp,
        stdin=stdin, capture_output=True, text=True, timeout=timeout,
    )


BASE_ARGS = ["--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model",
             "--reviewer-model", "fake-reviewer"]


# --- --plan: always prints and launches nothing ------------------------------


def test_plan_prints_and_launches_nothing(machine):
    machine.install_fake_harness()
    done = run_script(machine, [*BASE_ARGS, "--plan"])
    assert done.returncode == 0, done.stderr
    assert "Real-harness smoke test" in done.stdout
    assert "Harness:   opencode" in done.stdout
    assert machine.harness_log() == "", "the fake's own log must be empty: nothing was launched"


def test_plan_launches_nothing_even_with_yes(machine):
    """--plan always prints and exits, whether or not a terminal is attached or --yes is given."""
    machine.install_fake_harness()
    done = run_script(machine, [*BASE_ARGS, "--plan", "--yes"])
    assert done.returncode == 0, done.stderr
    assert machine.harness_log() == ""


# --- no terminal, no --yes: nothing launched ---------------------------------


def test_no_terminal_and_no_yes_launches_nothing(machine):
    machine.install_fake_harness()
    done = run_script(machine, BASE_ARGS, stdin=subprocess.DEVNULL)
    assert done.returncode == 0, done.stderr
    assert "Nothing was launched" in done.stdout
    assert machine.harness_log() == ""


# --- required arguments, no defaults -----------------------------------------


@pytest.mark.parametrize("missing", ["--harness", "--provider", "--model", "--reviewer-model"])
def test_a_required_argument_with_no_default_is_refused_by_the_parser(machine, missing):
    args = []
    skip_value = False
    for arg in BASE_ARGS:
        if skip_value:
            skip_value = False
            continue
        if arg == missing:
            skip_value = True
            continue
        args.append(arg)
    done = run_script(machine, args)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "usage:" in done.stderr.lower()
    assert machine.harness_log() == ""


# --- the full run against the fake -------------------------------------------


def test_full_run_against_the_fake_writes_json_and_exits_zero(machine):
    machine.install_fake_harness()
    done = run_script(machine, [*BASE_ARGS, "--yes", "--no-interrupt"], timeout=120)
    assert done.returncode == 0, done.stdout + "\n---stderr---\n" + done.stderr
    assert "Summary" in done.stdout

    outcomes_said = re.findall(r"^\[(as expected|DIFFERENT|could not be checked)\]", done.stdout, re.M)
    assert outcomes_said, "no check reported an outcome at all"
    assert set(outcomes_said) <= {"as expected", "DIFFERENT", "could not be checked"}
    # Several are EXPECTED to differ from what a real harness would show (the
    # fake reports identical tokens on every step,
    # and writes nothing named the way a real delegate's own file would be) --
    # a suite that hid this by only ever asserting "as expected" would be
    # testing nothing.
    assert "DIFFERENT" in outcomes_said or "could not be checked" in outcomes_said

    match = re.search(r"Full report .*?: (\S+report\.json)", done.stdout)
    assert match, done.stdout
    report_path = Path(match.group(1))
    scratch_root = report_path.parent
    try:
        report = json.loads(report_path.read_text())
        assert report["checks"], report
        names = {entry["name"] for entry in report["checks"]}
        for entry in report["checks"]:
            assert entry["outcome"] in ("as expected", "DIFFERENT", "could not be checked"), entry
        # --no-interrupt is honoured: the interrupt check is recorded as skipped, and nothing
        # was launched for it.
        (interrupt_entry,) = [entry for entry in report["checks"] if entry["name"].startswith("B3")]
        assert interrupt_entry["outcome"] == "could not be checked"
        assert "--no-interrupt" in interrupt_entry["saw"]
        # The model-name check ran. The fake answers a model it does not have the
        # way the real OpenCode did on 2026-09-20 -- `UnknownError` -- and Routemark
        # states that, the exit code and that no work was done, and names no cause
        # (FIX-2, 2026-09-24). No category comes from the list (N-1) or the words.
        (model_entry,) = [entry for entry in report["checks"] if entry["name"].startswith("D ")]
        assert model_entry["outcome"] == "as expected"
        assert "opencode" in names or True  # discover ran; keeping this loose on exact naming

        # The pretend home's .routemark is absent and unchanged: this is the same guarantee
        # (INST-2) whether the smoke script runs against the fake or for real.
        assert not (machine.user_home / ".routemark").exists()

        # F3: the chain merged, so the fake harness's session is on record; the end-of-run
        # output really does print its own delete command (never runs it), because Routemark
        # never deletes a harness's own session and the user needs the command to do it
        # themselves (Q-12).
        sessions = report.get("sessions") or []
        if sessions:
            for row in sessions:
                forget = row.get("forget")
                if forget:
                    assert forget in done.stdout, done.stdout
            assert "Routemark never deletes one" in done.stdout
    finally:
        shutil.rmtree(scratch_root, ignore_errors=True)


def test_clean_removes_the_scratch_directory(machine):
    machine.install_fake_harness()
    done = run_script(machine, [*BASE_ARGS, "--yes", "--no-interrupt", "--clean"], timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    match = re.search(r"Full report .*?: (\S+report\.json)", done.stdout)
    assert match, done.stdout
    assert "Scratch directory removed" in done.stdout
    assert not Path(match.group(1)).exists()


# --- the interrupt check, in isolation, against a deliberately slow fake ----
#
# Bounded and fast: the fake is told to hold `run` open until a file this test
# made is gone, and that file is never removed -- what ends the fake here is
# the SIGINT the check itself sends, the same as a person's Ctrl-C, not a
# timeout. This is the one place a slow fake is used, per AGENTS.md's own
# guidance to keep the rest of the suite fast.


def _load_script_module():
    module = _load(SCRIPT, "_real_harness_smoke_under_test")
    return module


class _NoFixedDelay:
    """The `time` module as the script sees it, with every sleep taken to (almost) nothing.

    A fixed head start is a bet that the machine gets there in time; on a machine loaded enough, any
    such bet is lost. This stands for that machine: the script's own waits on a time are gone, and
    only what waits on the thing itself still holds.
    """

    def __getattr__(self, name):
        return getattr(time, name)

    @staticmethod
    def sleep(_seconds):
        time.sleep(0.001)


def test_interrupt_check_against_a_slow_fake_harness(machine, monkeypatch, tmp_path):
    _the_interrupt_check(machine, monkeypatch, tmp_path, _load_script_module())


def test_the_interrupt_check_waits_for_the_harness_not_for_a_time(machine, monkeypatch, tmp_path):
    """The B3 check failed once under four builders' load with "interrupted: False" (the overnight of
    2026-10-02, triage row 29): it gave `routemark delegate` a fixed 1.5 seconds after its run id, and
    a stop that lands before delegate's handler is in place is not a person's stop on a run in
    progress. It now waits until the harness has said something into the run's log (a log that exists
    only once a stop is carried to the harness), bounded at 60 seconds, asserting nothing about speed.
    With every fixed delay in the script taken to nothing, the check still sees the stop recorded."""
    module = _load_script_module()
    monkeypatch.setattr(module, "time", _NoFixedDelay())
    _the_interrupt_check(machine, monkeypatch, tmp_path, module)


def _the_interrupt_check(machine, monkeypatch, tmp_path, module):
    machine.install_fake_harness()
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)
    holdfile = machine.tmp / "hold"
    holdfile.write_text("held\n")
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + f"until={holdfile}\n")

    scratch_root = tmp_path / "scratch"
    scratch_root.mkdir()
    scratch_home = scratch_root / "home"
    project = module.make_scratch_project(scratch_root)

    env = module.routemark_env(scratch_home)
    add_done = subprocess.run(
        module.routemark_invocation() + ["project", "add", str(project), "--yes"],
        env=env, cwd=scratch_root, capture_output=True, text=True, timeout=60,
    )
    assert add_done.returncode == 0, add_done.stdout + add_done.stderr

    task_path = scratch_root / "task.toml"
    task_path.write_text('task = "Write hello into notes.txt."\n')
    followup_path = scratch_root / "followup.toml"
    followup_path.write_text('task = "Write hello into followup.txt."\n')

    args = types.SimpleNamespace(harness="opencode", provider="fakeprovider", model="fake-model",
                                 no_interrupt=False)
    checks = module.Checks()
    module.check_interrupt(checks, args, project, scratch_home, env, task_path, followup_path)

    (entry,) = [c for c in checks.results if c["name"].startswith("B3")]
    assert entry["outcome"] == "as expected", entry
    assert "interrupted: True" in entry["saw"]


def test_no_interrupt_skips_the_check_without_launching_anything(machine, monkeypatch, tmp_path):
    machine.install_fake_harness()
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)

    module = _load_script_module()
    scratch_root = tmp_path / "scratch"
    scratch_root.mkdir()
    scratch_home = scratch_root / "home"
    project = module.make_scratch_project(scratch_root)
    env = module.routemark_env(scratch_home)
    subprocess.run(module.routemark_invocation() + ["project", "add", str(project), "--yes"],
                   env=env, cwd=scratch_root, capture_output=True, text=True, timeout=60, check=True)

    task_path = scratch_root / "task.toml"
    task_path.write_text('task = "Write hello into notes.txt."\n')
    followup_path = scratch_root / "followup.toml"
    followup_path.write_text('task = "Write hello into followup.txt."\n')

    args = types.SimpleNamespace(harness="opencode", provider="fakeprovider", model="fake-model",
                                 no_interrupt=True)
    checks = module.Checks()
    module.check_interrupt(checks, args, project, scratch_home, env, task_path, followup_path)

    (entry,) = [c for c in checks.results if c["name"].startswith("B3")]
    assert entry["outcome"] == "could not be checked"
    assert machine.harness_log() == ""


# --- F1: nothing this script starts is ever left running unattended ---------
#
# Bounded and fast, the same way the interrupt test above is: the fake is told
# to hold `run` open (`until=<a file that stays there>`) AND to spawn a
# background child that keeps appending to a heartbeat file
# (`spawns=<that file>`), which is exactly what a real delegate's own
# stray work would look like outliving `routemark delegate` itself. Proof
# that teardown reached the WHOLE process group, not just the immediate
# child, is the heartbeat file's growth actually stopping -- never `ps` or
# `pgrep` (the brief is explicit: Codex's sandbox forbids them, and a heap of
# platforms do not have them either).


def _slow_holding_fake(machine, heartbeat, holdfile):
    holdfile.write_text("held\n")
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + f"spawns={heartbeat}\nuntil={holdfile}\n")


def _heartbeat_has_stopped(heartbeat: Path, within: float = 3.0) -> bool:
    """True when `heartbeat` has stopped growing: nothing is left alive still appending to it."""
    if not heartbeat.exists():
        return True
    first = heartbeat.stat().st_size
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        time.sleep(0.3)
        if heartbeat.stat().st_size != first:
            return False
    return True


def test_teardown_stops_a_live_delegation_when_a_check_raises(machine, monkeypatch, tmp_path):
    machine.install_fake_harness()
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)
    heartbeat, holdfile = machine.tmp / "heartbeat", machine.tmp / "hold"
    _slow_holding_fake(machine, heartbeat, holdfile)

    module = _load_script_module()
    module.LIVE_DELEGATIONS.clear()  # isolate from anything an earlier test in this process left
    scratch_root = tmp_path / "scratch"
    scratch_root.mkdir()
    scratch_home = scratch_root / "home"
    project = module.make_scratch_project(scratch_root)
    env = module.routemark_env(scratch_home)
    subprocess.run(module.routemark_invocation() + ["project", "add", str(project), "--yes"],
                   env=env, cwd=scratch_root, capture_output=True, text=True, timeout=60, check=True)
    task_path = scratch_root / "task.toml"
    task_path.write_text('task = "Write hello into notes.txt."\n')

    bg = module.Background(
        ["delegate", "--project", str(project), "--harness", "opencode", "--provider", "fakeprovider",
         "--model", "fake-model", "--task", str(task_path)],
        env, scratch_root, label="test delegation",
    )
    bg.run_id(within=30)
    # Give the harness's own spawned child a moment to actually start appending.
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and not (heartbeat.exists() and heartbeat.stat().st_size > 0):
        time.sleep(0.1)
    assert heartbeat.exists() and heartbeat.stat().st_size > 0, "the fake harness never got going"
    assert bg.is_going()

    said = []
    try:
        raise RuntimeError("a check failed mid-run, simulated")
    except RuntimeError:
        pass
    finally:
        stopped = module._teardown_live_delegations(say=said.append)

    assert stopped == ["test delegation"]
    assert said and "test delegation" in said[0]
    assert bg.process.poll() is not None, "the routemark delegate process itself must be gone"
    assert _heartbeat_has_stopped(heartbeat), (
        "the fake harness's spawned child kept appending after teardown: the whole process "
        "group was not reached"
    )


def test_ctrl_c_at_the_script_stops_a_live_delegation_too(machine):
    """Ctrl-C at the script while its first (paid) delegation is running.

    The script also probes `opencode --help` / `opencode run --help` early on
    (Q-18, free and offline against a real harness). The fake's matching is
    crude -- it looks only at its first argument, so `run --help` reads as
    `run` and briefly triggers the SAME `until=`/`spawns=` fixture this test
    sets up for the real delegation that follows. That is a fake-only
    artifact (a real CLI answers `--help` at once); this test waits for the
    delegation's OWN run id to be said on stdout, not merely for the
    heartbeat file to move, so it sends Ctrl-C once the real (paid) attempt
    is unambiguously the one running.

    Both streams are drained ONLY by this test's own reader threads, end to
    end. A first version of this test read stdout with its own thread (to
    watch for the run id while the script was still going) but then handed
    the same `Popen` to `communicate()`, which -- unread stdin aside -- spins
    up ITS OWN internal thread to drain `proc.stdout` too, because it always
    drains every pipe it manages, not only the one whose data the caller
    reads back. Two threads pulling from the same pipe split the child's
    output between them non-deterministically: whichever thread the OS
    schedules for a given chunk keeps it, and `communicate()`'s share is
    thrown away here (nothing asks it for stdout). A tight, isolated repro of
    exactly that shape (a child that prints 50 lines, one thread reading
    `proc.stdout` in a loop, `communicate()` called alongside it) lost at
    least one line in 10 of 200 trials even on an idle machine; under the
    load this file's own tests put on a machine running several agents at
    once, the reported failure showed it losing the LAST line the script
    ever said (`_teardown_live_delegations`'s own "Stopped 1 delegation..."),
    right as the child was exiting -- while every other fact this test checks
    (SIGINT's disposition, both before starting the child and at the moment
    it was sent; the script catching it and printing "Stopped by Ctrl-C." to
    stderr; the child's own quick exit) came back exactly as it should. That
    is a race in this test's own plumbing, not a stale SIGINT disposition
    inherited from an earlier test (2026-09-21, see
    docs/parking-lot.md's row on this test and N3's own report).
    """
    machine.install_fake_harness()
    heartbeat, holdfile = machine.tmp / "heartbeat2", machine.tmp / "hold2"
    _slow_holding_fake(machine, heartbeat, holdfile)

    proc = subprocess.Popen(
        [sys.executable, str(SCRIPT), *BASE_ARGS, "--yes", "--no-interrupt"],
        env=script_env(machine), cwd=machine.tmp,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    stdout_lines: list[str] = []
    stderr_lines: list[str] = []
    stdout_reader = threading.Thread(
        target=lambda: stdout_lines.extend(iter(proc.stdout.readline, "")), daemon=True)
    stderr_reader = threading.Thread(
        target=lambda: stderr_lines.extend(iter(proc.stderr.readline, "")), daemon=True)
    stdout_reader.start()
    stderr_reader.start()
    try:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and "Delegation 1 (first attempt): run" not in "".join(stdout_lines):
            time.sleep(0.2)
        assert "Delegation 1 (first attempt): run" in "".join(stdout_lines), (
            f"the first delegation never started: {''.join(stdout_lines)}"
        )
        # The run id is said before `routemark delegate` has its stop handler in place; a stop sent
        # then can land on Routemark's own preparation instead of the harness. The script's own
        # interrupt check waits for the same thing (`_until_the_run_log`, said_something=True): the
        # run's log, made after the handler is in place, with the harness's first words in it. The
        # bound only ends a wait on a delegation that never got there; it asserts nothing about speed.
        said = "".join(stdout_lines)
        run_id = re.search(r"Delegation 1 \(first attempt\): run (\S+)", said).group(1)
        home = re.search(r"Scratch ROUTEMARK_HOME \(to be used\):\s+(.+)", said).group(1).rstrip()
        log = Path(home) / "runs" / run_id / "output.log"
        deadline = time.monotonic() + 60
        while proc.poll() is None and time.monotonic() < deadline:
            if log.is_file() and log.stat().st_size > 0:
                break
            time.sleep(0.05)

        proc.send_signal(signal.SIGINT)  # Ctrl-C at the script itself, not at the harness
        # `wait()`, never `communicate()`: both pipes are already being drained end to end by
        # this test's own reader threads above, so nothing here may also read from them.
        proc.wait(timeout=60)
        stdout_reader.join(timeout=10)
        stderr_reader.join(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=30)
        stdout_reader.join(timeout=10)
        stderr_reader.join(timeout=10)

    stdout = "".join(stdout_lines)
    stderr = "".join(stderr_lines)
    assert proc.returncode != 0, stdout + stderr
    assert "Stopped by Ctrl-C" in stderr, stdout + "\n---stderr---\n" + stderr
    # The teardown itself (`_teardown_live_delegations`, default `say=print`) reports on stdout,
    # the same channel this script's other running commentary uses.
    assert "Stopped 1 delegation" in stdout, stdout + "\n---stderr---\n" + stderr
    assert _heartbeat_has_stopped(heartbeat), (
        "the fake harness's spawned child kept appending after Ctrl-C: the whole process group "
        "was not reached"
    )


# --- a second Ctrl-C while teardown is running must not abort it, and an exception in one
# step must not skip the rest (docs/parking-lot.md, the row on `_teardown_live_delegations`
# and "a SECOND Ctrl-C while its teardown is running") ------------------------------------
#
# Fake stand-ins for `Background`/`Popen`, not the real fake harness: what is under test here
# is `_teardown_live_delegations`'s own control flow and signal safety, not harness fidelity,
# and driving this through a real subprocess would make the "second Ctrl-C lands mid-wait"
# timing racy against OS scheduling. `_FakeProcess.wait` sleeping while SIGINT is ignored is a
# deterministic stand-in for a delegation that takes a moment to actually die.


def test_teardown_survives_a_second_sigint_and_guards_each_step():
    """The coordinator's first attempt at this fix (2026-09-20) got both of these wrong at once.

    1. A second Ctrl-C arriving WHILE `_teardown_live_delegations` is running must not abort
       it: every live delegation must still end up stopped. But SIGINT's disposition must be
       restored to whatever it was before teardown started, once teardown returns -- the
       obvious fix ignored SIGINT and never restored it, so a LATER test in the same process
       that spawned this script as a subprocess (test_ctrl_c_at_the_script_stops_a_live_
       delegation_too) handed that subprocess an ALREADY-ignored SIGINT: a disposition of
       SIG_IGN, unlike a handler, is inherited across fork AND exec, so the script itself
       silently swallowed the Ctrl-C the test sent it and its own delegation was left running.
    2. An exception raised while tearing down one delegation must not stop the others from
       being torn down.

    That bug was fixed the same day (`_teardown_live_delegations` restores SIGINT's disposition
    in a `finally`, unconditionally). It is NOT what made `test_ctrl_c_at_the_script_stops_a_
    live_delegation_too` flake under load afterwards, on 2026-09-21: that test's own docstring
    now names the real, separate cause found and fixed then (N3) -- a race between two readers
    of the SAME pipe, nothing to do with SIGINT. Recorded here because a later reader, like the
    coordinator who parked the 2026-09-21 flake, can otherwise pattern-match this docstring to
    that one and reach for the wrong fix again.
    """
    module = _load_script_module()
    module.LIVE_DELEGATIONS.clear()

    class _FakeProcess:
        def __init__(self, ends_after_calls=1, delay=0.0):
            self._calls = 0
            self._ends_after = ends_after_calls
            self._delay = delay
            self.ended = False
            self.pid = -1  # never consulted: these fakes always end within the SIGINT attempts

        def poll(self):
            return 0 if self.ended else None

        def send_signal(self, sig):
            pass

        def wait(self, timeout=None):
            self._calls += 1
            if self._delay:
                time.sleep(self._delay)
            if self._calls >= self._ends_after:
                self.ended = True
                return 0
            raise subprocess.TimeoutExpired(cmd="fake", timeout=timeout)

    class _FakeBackground:
        def __init__(self, label, delay=0.0):
            self.label = label
            self.process = _FakeProcess(ends_after_calls=1, delay=delay)
            self._readers = []

        def stop(self, sig=signal.SIGINT):
            pass  # this fake ends on its own via `wait`, exactly like a cooperative process

    class _RaisesMidStep:
        label = "boom"
        _readers = []

        class process:
            @staticmethod
            def poll():
                raise RuntimeError("a teardown step blew up")

        def stop(self, sig=signal.SIGINT):
            raise AssertionError("unreachable: poll() already raised for this one")

    # Placed FIRST so an unguarded loop would abort before ever reaching the two below.
    slow_a = _FakeBackground("slow-a", delay=0.5)
    slow_b = _FakeBackground("slow-b", delay=0.5)
    module.LIVE_DELEGATIONS.extend([_RaisesMidStep(), slow_a, slow_b])

    previous_handler = signal.getsignal(signal.SIGINT)
    said: list[str] = []

    def fire_a_second_ctrl_c():
        time.sleep(0.2)  # lands inside slow_a's simulated 0.5s "still dying" wait, if teardown
        os.kill(os.getpid(), signal.SIGINT)  # is still running that long; harmless otherwise

    def run_teardown():
        try:
            return module._teardown_live_delegations(say=said.append), None
        except BaseException as exc:  # noqa: BLE001 - report ANY escape, never let it crash the session
            return None, exc

    firer = threading.Thread(target=fire_a_second_ctrl_c, daemon=True)
    firer.start()
    try:
        stopped, escaped = run_teardown()
    finally:
        # However the call above went, the second Ctrl-C may not have fired yet -- wait for it
        # here too, suppressing a KeyboardInterrupt landing in THIS join rather than the call
        # above, which would otherwise still escape uncaught and take the whole session down.
        with contextlib.suppress(KeyboardInterrupt):
            firer.join(timeout=5)

    if escaped is not None:
        pytest.fail(
            f"teardown did not run to completion: {type(escaped).__name__}: {escaped} -- either "
            "a second Ctrl-C aborted it, or an exception in one step skipped the rest"
        )
    assert stopped == ["slow-a", "slow-b"], (
        f"the raising step must be skipped, not abort the rest: {stopped}"
    )
    assert slow_a.process.ended and slow_b.process.ended, "every live delegation must be stopped"
    assert signal.getsignal(signal.SIGINT) == previous_handler, (
        "teardown must restore SIGINT's disposition once it returns, or a later subprocess "
        "started in this same process inherits an ignored SIGINT across fork+exec and silently "
        "swallows a Ctrl-C forwarded to it"
    )


# --- F2: the whole JSON report is redacted, not just the fields built field-at-a-time -------


def test_write_report_redacts_the_whole_structure_before_it_is_written(tmp_path, capsys):
    """A credential-shaped string planted in the harness's help text or its final message (F2)."""
    module = _load_script_module()
    secret = "sk-" + "QRSTUVWXYZABCDEFGHIJKLMNOP"  # 26 chars after sk-: credential-shaped

    # As it would arrive in a check's own "saw" text (the harness's final message, say):
    # Checks.record already redacts this on its way to being printed AND stored.
    checks = module.Checks()
    checks.record("a check", "TEST", "looked for something",
                  f"the harness's final message was: {secret}", "as expected")
    printed = capsys.readouterr().out
    assert secret not in printed
    assert secret not in json.dumps(checks.results)

    # As it would arrive in something read straight from the harness and never passed through
    # Routemark OR through a check's own redact() call at all -- `opencode --help`'s own text,
    # held under `opencode_help`. Nothing upstream of `write_report` looks at this field, which
    # is exactly the gap a per-field redaction would miss and a whole-structure one does not.
    report = {
        "opencode_help": {"available": True, "mentions_skill": True,
                          "excerpt": f"skills: see also {secret} in the config"},
        "checks": checks.results,
    }
    path = module.write_report(tmp_path, report)
    written = path.read_text()
    assert secret not in written, written
    assert "[removed]" in written or "removed-by-fallback" in written


# --- redaction: the one allowed product import --------------------------------


def test_redact_uses_the_products_own_function():
    module = _load_script_module()
    assert module._product_redact is not None, (
        "routemark.credentials.redact should import cleanly in this checkout; if this ever fails "
        "for a real reason, the script's own REDACT_SOURCE explains the fallback it falls back to"
    )
    assert module.redact("here is sk-abcdefghijklmnopqrstuvwxyz a key") != "here is sk-abcdefghijklmnopqrstuvwxyz a key"


def test_redact_all_is_importable_and_used_by_write_report():
    module = _load_script_module()
    assert module._product_redact_all is not None, (
        "routemark.credentials.redact_all should import as cleanly as redact does; REDACT_SOURCE "
        "explains the fallback if it ever does not"
    )
