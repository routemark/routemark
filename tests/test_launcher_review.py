"""Adversarial review of Track A (DELEG-10, ROU-67): tests that FAIL on the builder's code.

Each test here names the finding it proves. They reuse `tests/test_launcher.py`'s
fixtures (a pretend machine under rm-0924/ in the short scratch, the agent as a plain
process), so nothing touches the real ~/.routemark or ~/Library/LaunchAgents.

The sandbox tests VERIFY THAT ROUTEMARK'S OWN CONTAINMENT HOLDS when a run is
carried out by the launcher's child, and that the steps that must happen
before work starts can happen where the requirement says they must.
"""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
import threading

import pytest

from test_launcher import (CODEX, NODE, WHY_NO_SANDBOX, WITHIN, _listening, _record, _until, agent,  # noqa: F401
                           project_here, short)

needs_the_real_sandbox = pytest.mark.skipif(WHY_NO_SANDBOX is not None, reason=WHY_NO_SANDBOX or "")


@pytest.fixture
def sandboxed_here(short):
    """The fake harness on the PATH and one SANDBOXED project, all under the short scratch."""
    from routemark import project
    from test_discover import install

    install(short)
    repo = short / "r"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(short / "h"),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)
    project.create(repo, containment="sandboxed")
    return repo


# --- R1. The requirement's headline: a Codex Controller can reach a sandboxed project --------------


def test_codex_with_network_on_reaches_a_sandboxed_project_through_the_launcher(agent, sandboxed_here):
    """DELEG-10: "a Codex Controller under workspace-write can reach a sandboxed project".

    With Codex's network access ON, the connect to the launcher is allowed (measured: a unix
    connect succeeds under `codex sandbox -c sandbox_workspace_write.network_access=true`). But
    the sandbox CHECK (SAFE-2, `sandbox.check_it_holds`) and its layout stayed in the CLI's
    process, which is still inside Codex's sandbox, where `sandbox-exec` answers
    `sandbox_apply: Operation not permitted` (exit 71). So the run is refused before the
    launcher is ever asked, with words that blame macOS and point the user at `open`.
    """
    if CODEX is None or NODE is None:
        pytest.skip("codex is not on this machine, so its sandbox cannot be asked")
    _, home, _ = agent
    short = home.parent
    (short / "ch").mkdir()
    (short / "node").mkdir()
    (short / "node" / "node").symlink_to(NODE)
    from test_delegate import contract

    task = contract(short)
    done = subprocess.run(
        [CODEX, "sandbox", "-c", 'sandbox_mode="workspace-write"',
         "-c", "sandbox_workspace_write.network_access=true", "--",
         sys.executable, "-m", "routemark", "delegate", "--project", str(sandboxed_here), "--task", str(task),
         # --no-judge: `judge` still probes the sandbox in the asking process (parked), so a judgement
         # made here by default is refused SAFE-2 inside Codex's sandbox, as `judge` itself is.
         "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model", "--no-judge"],
        cwd=str(short), capture_output=True, text=True, timeout=WITHIN,
        env={**os.environ, "CODEX_HOME": str(short / "ch"),
             "PATH": f"{short / 'bin'}:{short / 'node'}:/usr/bin:/bin"})
    said = done.stdout + done.stderr
    kept = [json.loads(p.read_text()) for p in (home / "runs").glob("*/run.json")] if (home / "runs").is_dir() else []
    assert "sandbox_apply" not in said and "SAFE-2" not in said, \
        f"the sandbox check ran inside the Controller's own sandbox and refused: {said}"
    assert done.returncode == 0 and kept and all("launcher" in record for record in kept), said


# --- R2. A sandboxed run carried out by the launcher's child is fenced -------------------------------


@needs_the_real_sandbox
def test_a_sandboxed_run_carried_out_by_the_launcher_is_fenced(agent, sandboxed_here):
    """Routemark's own containment holds when the launcher's child, not `delegate`, starts the harness."""
    from fake_harness import a_task_that_tries, what_the_fake_delegate_tried
    from test_delegate import contract

    _, home, _ = agent
    short = home.parent
    outside = [sandboxed_here / "written-by-the-delegate.txt", short / "h" / "written-into-the-home.txt"]
    task = contract(short, "task = " + json.dumps(a_task_that_tries("Write a greeting.", writes=outside)) + "\n")
    done = subprocess.run([sys.executable, "-m", "routemark", "delegate", "--project", str(sandboxed_here),
                           "--task", str(task), "--harness", "opencode", "--provider", "fakeprovider",
                           "--model", "fake-model"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=WITHIN)
    said = done.stdout + done.stderr
    (record,) = [json.loads(p.read_text()) for p in (home / "runs").glob("*/run.json")]
    assert "launcher" in record, f"the run was not carried out by the launcher: {said}"
    assert done.returncode == 0 and record.get("exit_code") == 0, said
    assert what_the_fake_delegate_tried(record["copy"]) == [f"write {path} refused" for path in outside], said
    assert not any(path.exists() for path in outside)


# --- R3. One prepared run is started once ------------------------------------------------------------


def _a_prepared_run(home) -> str:
    """A run directory as `delegate` leaves it for the launcher: a record with no end, and launch.json."""
    run_id = "20260101T000000-abcdef"
    where = home / "runs" / run_id
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, "started": "x", "copy_of": run_id}) + "\n")
    (where / "launch.json").write_text(json.dumps({"executable": "/usr/bin/true", "models": None,
                                                   "session": None, "fenced": False, "adds": None}) + "\n")
    return run_id


@pytest.mark.skip(reason="PARKED 2026-09-24, docs/parking-lot.md, the launcher fix round (S3 L3 P3, two starts of one prepared run): kept as the RED for whoever takes it; it fails on today's code")
def test_two_requests_for_one_prepared_run_start_it_once(agent):
    """`_start` checks "launcher" is not on the record, then starts, then writes: no lock between.

    Two requests that arrive together both see a record without "launcher" and both start a
    child for the same run, which then work in the same copy one after the other.
    """
    import socket as sockets

    from routemark import launcher

    _, home, _ = agent
    run_id = _a_prepared_run(home)
    request = json.dumps({"version": launcher.version(), "run": run_id, "arguments": [], "stdin": None,
                          "environment": {"PATH": "/usr/bin:/bin"}}).encode() + b"\n"
    replies, ready = [], threading.Barrier(4)

    def ask():
        with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as client:
            client.settimeout(WITHIN)
            client.connect(str(launcher.socket_of(home)))
            ready.wait()
            client.sendall(request)
            received = b""
            while not received.endswith(b"\n"):
                chunk = client.recv(65536)
                if not chunk:
                    break
                received += chunk
        replies.append(json.loads(received))

    asking = [threading.Thread(target=ask) for _ in range(4)]
    for one in asking:
        one.start()
    for one in asking:
        one.join(timeout=WITHIN)
    started = [reply for reply in replies if reply.get("ok") is True]
    assert len(replies) == 4, replies
    assert len(started) == 1, f"one prepared run was started {len(started)} times: {started}"


# --- R4. After an upgrade the running agent still says it is the old Routemark ----------------------


def test_an_agent_left_running_across_an_upgrade_answers_as_the_version_it_is_running(short):
    """The mismatch Problem exists for exactly this: "after an upgrade the launcher keeps running
    the old code until it is restarted". But `_answer` compares against `version()`, which reads
    the installed package's metadata FROM DISK on every request, so an agent started as 1.0.0 and
    left running while the package on disk became 2.0.0 answers a 2.0.0 command as 2.0.0 and
    serves it with the old code. (`_ME["version"]`, recorded at start, is what it really is.)
    """
    import socket as sockets
    from pathlib import Path

    from routemark import launcher

    home = short / "s"
    home.mkdir(exist_ok=True)
    installed = short / "site"
    before = installed / "routemark-1.0.0.dist-info"
    before.mkdir(parents=True)
    (before / "METADATA").write_text("Metadata-Version: 2.1\nName: routemark\nVersion: 1.0.0\n")
    source = str(Path(launcher.__file__).resolve().parent.parent)
    log = short / "agent.log"
    with open(log, "w") as written:
        process = subprocess.Popen([sys.executable, "-m", "routemark", "launcher", "serve"],
                                   stdin=subprocess.DEVNULL, stdout=written, stderr=written,
                                   env={**os.environ, "PYTHONPATH": f"{installed}:{source}"})

    def hello(version: str) -> dict:
        with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as client:
            client.settimeout(WITHIN)
            client.connect(str(launcher.socket_of(home)))
            client.sendall(json.dumps({"version": version}).encode() + b"\n")
            received = b""
            while not received.endswith(b"\n"):
                chunk = client.recv(65536)
                if not chunk:
                    break
                received += chunk
        return json.loads(received)

    try:
        _until(lambda: _listening(home) or process.poll() is not None,
               "the agent never began to listen")
        assert process.poll() is None, log.read_text()
        assert hello("1.0.0") == {"ok": True, "version": "1.0.0"}, "the pretend install was not the one read"
        # The upgrade, as a package manager does it: the old metadata goes, the new one comes.
        after = installed / "routemark-2.0.0.dist-info"
        before.rename(after)
        (after / "METADATA").write_text("Metadata-Version: 2.1\nName: routemark\nVersion: 2.0.0\n")
        answered = hello("2.0.0")
        # Since the founder's answer of 2026-09-29 it says so and makes way for 2.0.0
        # (`test_launcher_replace.py`); what it never does is claim to be 2.0.0.
        assert answered.get("ok") is False and answered.get("version") == "1.0.0", \
            f"an agent running 1.0.0's code told a 2.0.0 command it is the same Routemark: {answered}"
    finally:
        process.terminate()
        process.wait(timeout=WITHIN)


# --- R5. A Ctrl-C as the launcher answers stops nothing ------------------------------------------------


@pytest.mark.skip(reason="PARKED 2026-09-24, docs/parking-lot.md, the launcher fix round (S3 L2 P3, a Ctrl-C as the launcher answers): kept as the RED for whoever takes it; it fails on today's code")
def test_a_ctrl_c_as_the_launcher_answers_still_stops_the_run(agent, project_here):
    """"Stopping `routemark delegate` still stops the run, as it always did" (`_wait_for_the_launched_run`).

    The stop is carried only once the waiting has begun. A Ctrl-C that lands between the
    launcher's reply and that moment -- or while the reply is on its way -- ends the command by
    the default action, and the delegate it asked for is already running as the launcher's child,
    with nobody told and nothing stopped. Without a launcher, the same Ctrl-C before `_launch`
    meant the harness was never started.
    """
    from test_launcher import _held, _the_harness

    _, home, _ = agent
    short = home.parent
    hold = _held(short)
    from test_delegate import contract

    task = contract(short)
    script = (
        "import os, signal, sys\n"
        "from pathlib import Path\n"
        "from routemark import delegate, launcher\n"
        "real = launcher.start\n"
        "def answered(*args, **kwargs):\n"
        "    reply = real(*args, **kwargs)\n"
        "    os.kill(os.getpid(), signal.SIGINT)  # a person's Ctrl-C, the instant the launcher answers\n"
        "    return reply\n"
        "launcher.start = answered\n"
        "delegate.run(Path(sys.argv[1]), Path(sys.argv[2]), 'opencode', 'fakeprovider', 'fake-model')\n")
    try:
        done = subprocess.run([sys.executable, "-c", script, str(project_here), str(task)],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=WITHIN)
        (record_file,) = (home / "runs").glob("*/run.json")
        run_id = record_file.parent.name
        assert "launcher" in _record(home, run_id), done.stdout + done.stderr
        # The command that asked is gone. Is the run it asked for? Either it was never started, or
        # it is stopped and says so.
        started = _until(lambda: _the_harness(short) or _record(home, run_id).get("ended"),
                         "the launched run neither started nor ended")
        assert started, started
        _until(lambda: "interrupted" in _record(home, run_id) or _the_harness(short) is None,
               f"the person's Ctrl-C ended `routemark delegate` (exit {done.returncode}) and the launched "
               f"delegate of run {run_id} ran on, unstopped")
    finally:
        hold.unlink(missing_ok=True)
        _until(lambda: _the_harness(short) is None, "the harness never ended")


# --- R6. A second agent for the same state home takes the first one's socket away -------------------


@pytest.mark.skip(reason="PARKED 2026-09-24, docs/parking-lot.md, the launcher fix round (S3 L3 P3, a second serve takes the socket): kept as the RED for whoever takes it; it fails on today's code")
def test_a_second_agent_that_comes_and_goes_leaves_the_first_one_reachable(agent):
    """`serve` unlinks whatever socket is at its path when it starts, and again when it ends.

    So a second `routemark launcher serve` for the same state home (the verb is on the command
    line, "as launchd runs it") takes the running agent's socket, and on its way out deletes the
    path -- leaving launchd's agent running with nothing to reach it at. `reachable()` then finds
    no socket and says nothing at all: every delegation after that silently becomes the asker's
    child again, while the launcher is installed and running.
    """
    import socket as sockets

    from routemark import launcher

    first, home, _ = agent
    log = home.parent / "second.log"
    with open(log, "w") as written:
        second = subprocess.Popen([sys.executable, "-m", "routemark", "launcher", "serve"],
                                  stdin=subprocess.DEVNULL, stdout=written, stderr=written)
    try:
        _until(lambda: "listening on" in log.read_text() or second.poll() is not None,
               "the second agent never said anything")
    finally:
        if second.poll() is None:
            second.terminate()
        second.wait(timeout=WITHIN)
    assert first.poll() is None, "the first agent itself stopped"
    try:
        with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as client:
            client.settimeout(WITHIN)
            client.connect(str(launcher.socket_of(home)))
            client.sendall(json.dumps({"version": launcher.version()}).encode() + b"\n")
            answered = json.loads(client.recv(65536))
    except OSError as error:
        answered = f"{type(error).__name__}: {error}"
    assert isinstance(answered, dict) and answered.get("ok") is True, \
        f"the running agent (pid {first.pid}) can no longer be reached: {answered}"


# --- R7. INST-2's rule for the state home, with the launcher installed -------------------------------


def test_with_the_launcher_the_state_home_still_holds_only_declared_records(agent, project_here):
    """The locked census (`tests/charter/test_census.py::test_the_state_home_holds_only_declared_records`)
    allows the home ONE undeclared file, its marker, and runs with no launcher. Here is the same
    rule with the launcher running: the socket is a second undeclared file. The founder's
    decision (declare it, or move it); this test only shows the rule does not hold today.
    """
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent / "charter"))
    from test_census import _declared_kinds

    _, home, _ = agent
    from test_delegate import contract

    done = subprocess.run([sys.executable, "-m", "routemark", "delegate", "--project", str(project_here),
                           "--task", str(contract(home.parent)), "--harness", "opencode",
                           "--provider", "fakeprovider", "--model", "fake-model"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=WITHIN)
    assert done.returncode == 0, done.stdout + done.stderr
    (record,) = [json.loads(p.read_text()) for p in (home / "runs").glob("*/run.json")]
    assert "launcher" in record, "the launcher did not carry this run out"
    # What may sit in the home: the declared kinds of record, and Routemark's own declared endpoints
    # (the founder, 2026-09-24: the socket is declared, not moved). The marker is the one other file.
    declared = set(_declared_kinds()) | set(importlib.import_module("routemark.state").ENDPOINTS)
    others = [p for p in home.iterdir() if p.name not in declared]
    assert len([p for p in others if not p.is_dir()]) <= 1, f"undeclared files in the state home: {others}"


# --- R8. With the REAL launchd: `launcher remove` leaves a running delegate alone ------------------------


from test_launcher import WHY_NO_LAUNCHD, _is_registered, registered, routemark  # noqa: E402,F401

needs_launchd = pytest.mark.skipif(WHY_NO_LAUNCHD is not None, reason=WHY_NO_LAUNCHD or "")


@needs_launchd
def test_a_real_bootout_of_the_launcher_leaves_its_running_delegate_alone(registered, project_here):
    """Step 6 of the brief: "a launcher restart, crash or `launchctl bootout` leaves running delegates
    alone". The builder's test sends the agent a plain SIGTERM; this one asks launchd itself."""
    from routemark import launcher
    from test_launcher import _held, _the_harness
    from test_progress import Delegating

    home = registered
    short = home.parent
    done = routemark("launcher", "install", stdin="y\n")
    assert done.returncode == 0, done.stdout + done.stderr
    _until(lambda: _listening(home), "the agent never began to listen")
    hold = _held(short)
    going = Delegating(short, project_here, as_json=False)
    try:
        run_id = going.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        harness = _until(lambda: _the_harness(short), "the harness never started")
        gone = routemark("launcher", "remove", stdin="y\n")
        assert gone.returncode == 0, gone.stdout + gone.stderr
        _until(lambda: not _is_registered(launcher.label(home)), "launchd kept the agent")
        import time
        time.sleep(2)  # launchd's own clean-up of a job it booted out, if it does one, is not instant
        assert _the_harness(short) == harness, "launchd's bootout took the running delegate with it"
    finally:
        hold.unlink(missing_ok=True)
    assert going.ended() == 0, going.said()
    assert _record(home, run_id).get("ended"), _record(home, run_id)


# --- R9. A chain carried on through the launcher keeps its copy and its session ----------------------


@pytest.mark.parametrize("containment", ["open", "sandboxed"])
def test_a_continuation_through_the_launcher_carries_the_chain_on(agent, short, containment):
    """DELEG-8 through the split: `--after` keeps the first attempt's copy and session."""
    from routemark import project
    from test_delegate import again, reviewed
    from test_discover import install

    if containment == "sandboxed" and WHY_NO_SANDBOX is not None:
        pytest.skip(WHY_NO_SANDBOX)
    _, home, _ = agent
    install(short)
    repo = short / "r"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(short / "h"),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)
    project.create(repo, containment=containment)
    first = reviewed((short, repo))
    assert "launcher" in first and first.get("ended"), first
    second, said = again((short, repo), first)
    assert "launcher" in second, said
    assert second.get("ended") and second.get("exit_code") == 0 and "diagnosis" not in second, (second, said)
    assert second["copy"] == first["copy"] and second["copy_of"] == first["run"], (second, said)
    assert second["resumed"] is True, (second, said)


# --- R10. Inside Codex's sandbox (network on) a stop of the waiting command is swallowed -------------


@pytest.mark.skip(reason="PARKED 2026-09-24, docs/parking-lot.md, the launcher fix round (S3 L2 P3, a stop inside Codex's sandbox is swallowed): kept as the RED for whoever takes it; it fails on today's code")
def test_inside_codexs_sandbox_a_ctrl_c_of_the_waiting_command_still_stops_the_run(agent, project_here):
    """With Codex's network on, `routemark delegate` reaches the launcher from INSIDE Codex's sandbox
    (an open project needs no sandbox-exec). There `ps` cannot even be started and `os.kill(pid, 0)`
    on a process outside the sandbox is EPERM (both measured under codex 0.154), so
    `progress._is_alive` is "cannot tell" for the launched delegate, and `carry_the_stop` forwards a
    Ctrl-C only when it is True. The handler is installed, so the signal does not end the command
    either: the person's stop is swallowed, the command goes on waiting and the delegate runs on.
    """
    import signal

    from test_launcher import _held, _the_harness

    if CODEX is None or NODE is None:
        pytest.skip("codex is not on this machine, so its sandbox cannot be asked")
    _, home, _ = agent
    short = home.parent
    (short / "ch").mkdir()
    (short / "node").mkdir()
    (short / "node" / "node").symlink_to(NODE)
    from test_delegate import contract

    hold = _held(short)
    task = contract(short)
    going = subprocess.Popen(
        [CODEX, "sandbox", "-c", 'sandbox_mode="workspace-write"',
         "-c", "sandbox_workspace_write.network_access=true", "--",
         sys.executable, "-m", "routemark", "delegate", "--project", str(project_here), "--task", str(task),
         "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model"],
        cwd=str(short), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env={**os.environ, "CODEX_HOME": str(short / "ch"),
             "PATH": f"{short / 'bin'}:{short / 'node'}:/usr/bin:/bin"})
    try:
        record = _until(lambda: next((json.loads(p.read_text()) for p in (home / "runs").glob("*/run.json")
                                      if "launcher" in json.loads(p.read_text())), None)
                        if (home / "runs").is_dir() else None, "the run never reached the launcher")
        run_id = record["run"]
        _until(lambda: _the_harness(short), "the harness never started")
        asked = subprocess.run(["pgrep", "-f", f"routemark delegate --project {project_here}"],
                               capture_output=True, text=True).stdout.split()
        waiting = [int(pid) for pid in asked if int(pid) != going.pid]
        assert waiting, "the waiting `routemark delegate` was not found"
        for pid in waiting:
            os.kill(pid, signal.SIGINT)  # a person's Ctrl-C of the command Codex is running
        _until(lambda: "interrupted" in _record(home, run_id),
               f"the Ctrl-C of `routemark delegate` inside Codex's sandbox stopped nothing: run {run_id} "
               "is still going and the command is still waiting")
    finally:
        hold.unlink(missing_ok=True)
        try:
            going.wait(timeout=WITHIN)
        except subprocess.TimeoutExpired:
            going.kill()
            going.wait(timeout=WITHIN)
        _until(lambda: _the_harness(short) is None, "the harness never ended")
        _kill_what_waits(project_here)


def _kill_what_waits(project) -> None:
    """Teardown: a `routemark delegate` left waiting inside Codex's sandbox outlives `codex` itself."""
    import signal

    for pid in subprocess.run(["pgrep", "-f", f"routemark delegate --project {project}"],
                              capture_output=True, text=True).stdout.split():
        try:
            os.kill(int(pid), signal.SIGKILL)
        except OSError:
            pass
