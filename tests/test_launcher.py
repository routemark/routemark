"""DELEG-10 (ROU-67): a delegate is not the Controller's child.

Routemark starts a delegate from a component of its own -- a small per-user
launchd agent, registered once at a consented install step, listening on a
unix socket under the state home with owner-only permission -- so the
delegate's parent is that agent and not the Controller's process (Option B of
docs/decisions/launcher-boundary.md, agreed 2026-09-23).

Every test here keeps its scratch under rm-0924/ in the short scratch directory
(`scratch.SHORT`: /private/tmp on macOS, /tmp elsewhere), never the real
~/.routemark and never the real ~/Library/LaunchAgents entry: a unix socket's
path holds 104 characters, and pytest's own temporary directories are longer
than that before anything is added. The tests that register a REAL launchd
agent skip when `launchctl` is absent or the session is not a GUI one, and boot
their agent out in teardown even on failure.

The sandbox and socket tests VERIFY THAT ROUTEMARK'S OWN CONTAINMENT HOLDS:
that a sandboxed delegate cannot reach the launcher's socket (so it cannot
start a sibling), and that an ordinary process of the same user can.

Waiting is always for a condition with a bound, never a bare sleep.
"""

from __future__ import annotations

import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from platforms import needs_launchd, needs_macos_own_programs, needs_proc_environ
from scratch import SHORT

SCRATCH = SHORT / "rm-0924"
WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
CODEX = shutil.which("codex")  # looked for on the real PATH, before a pretend machine replaces it
NODE = shutil.which("node")    # what `codex` itself runs on


@pytest.fixture
def short(monkeypatch):
    """A pretend machine whose paths are short enough for a unix socket.

    Its own HOME (so ~/Library/LaunchAgents and ~/Library/Logs are pretend
    ones), its own state home, and a bin directory first on the PATH.
    """
    SCRATCH.mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="t", dir=SCRATCH))
    for name in ("h", "s", "bin"):
        (root / name).mkdir()
    monkeypatch.setenv("HOME", str(root / "h"))
    monkeypatch.setenv("ROUTEMARK_HOME", str(root / "s"))
    monkeypatch.setenv("PATH", f"{root / 'bin'}:/usr/bin:/bin")
    try:
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


def routemark(*args, stdin=None, env=None):
    """The command line, as a person runs it. `stdin` is what they type, or None for a closed input."""
    return subprocess.run([sys.executable, "-m", "routemark", *args],
                          input=stdin if stdin is not None else None,
                          stdin=subprocess.DEVNULL if stdin is None else None,
                          capture_output=True, text=True, env=env, timeout=WITHIN)


# --- 1. install and remove: shown first, asked, never automatic --------------


@needs_launchd
def test_install_with_standard_input_closed_creates_nothing_and_says_so(short):
    from routemark import launcher

    home = short / "s"
    done = routemark("launcher", "install")
    said = done.stdout + done.stderr
    assert done.returncode != 0, f"install did nothing and reported success: {said}"
    plist = launcher.plist_of(home)
    assert not plist.exists(), "a launchd agent was installed with nobody to agree to it"
    assert not launcher.log_of(home).parent.exists(), "the log folder was made with nobody agreeing"
    # What it WOULD create, shown before anything is: the plist, the socket, the log.
    for shown in (str(plist), str(launcher.socket_of(home)), str(launcher.log_of(home))):
        assert shown in said, f"install did not show {shown} before asking: {said}"
    # The exact command, filled in: the user never works out a command.
    assert f"launchctl bootstrap gui/{os.getuid()} {plist}" in said, said
    assert "Nothing was installed" in said, said


def test_install_answered_no_creates_nothing(short):
    from routemark import launcher

    done = routemark("launcher", "install", stdin="n\n")
    assert done.returncode != 0, done.stdout + done.stderr
    assert not launcher.plist_of(short / "s").exists()
    assert "Nothing was installed" in done.stdout + done.stderr


def test_the_plist_records_the_absolute_interpreter_and_the_package_that_installed_it(short):
    """A launchd agent has no PATH worth having: it runs exactly what installed it."""
    import routemark as package
    from routemark import launcher

    home = short / "s"
    written = plistlib.loads(launcher.plist_text(home))
    assert written["Label"] == launcher.label(home)
    program = written["ProgramArguments"]
    assert program[0] == sys.executable and Path(program[0]).is_absolute(), program
    assert program[1:] == ["-m", "routemark", "launcher", "serve"], program
    environment = written["EnvironmentVariables"]
    assert environment["ROUTEMARK_HOME"] == str(home)
    assert environment["HOME"] == str(short / "h"), "the agent would read and write the REAL home"
    assert environment["PYTHONPATH"] == str(Path(package.__file__).resolve().parent.parent)
    assert written["StandardErrorPath"] == str(launcher.log_of(home))
    assert not str(launcher.log_of(home)).startswith(str(home)), "the log is kept OUTSIDE the state home"
    assert written.get("AbandonProcessGroup") is True, "a bootout would take running delegates with it"


def test_each_state_home_has_its_own_label_and_the_default_home_is_not_a_tests(short):
    from routemark import launcher

    one, two = launcher.label(short / "s"), launcher.label(short / "other")
    assert one != two
    assert one.startswith("co.saar.routemark.launcher")


def test_remove_with_nothing_installed_says_so_and_touches_nothing(short):
    done = routemark("launcher", "remove", stdin="y\n")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "not installed" in done.stdout + done.stderr


def test_remove_with_standard_input_closed_removes_nothing(short):
    from routemark import launcher

    home = short / "s"
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(home))
    done = routemark("launcher", "remove")
    said = done.stdout + done.stderr
    assert done.returncode != 0, f"remove did nothing and reported success: {said}"
    assert plist.exists(), "remove took the agent away with nobody agreeing"
    assert f"launchctl bootout gui/{os.getuid()}/{launcher.label(home)}" in said, said
    assert "Nothing was removed" in said, said


def _launchctl_that_notes_its_calls(short) -> Path:
    """A `launchctl` first on the PATH that records what it was asked and does nothing.

    Asked to `print` a service, it says it has none (the real one's exit 113), as launchd does once
    a bootout has taken the agent away.
    """
    calls = short / "launchctl-calls"
    stand_in = short / "bin" / "launchctl"
    stand_in.write_text(f"#!/bin/sh\necho \"$@\" >> {calls}\n[ \"$1\" = print ] && exit 113\nexit 0\n")
    stand_in.chmod(0o755)
    return calls


def _somebody_elses_plist() -> bytes:
    return plistlib.dumps({"Label": "com.example.theirs", "ProgramArguments": ["/usr/bin/true"]})


def test_launcher_remove_does_not_delete_a_plist_it_did_not_install(short):
    """`remove` deletes what install made, and only that (the brief; the user's work is never lost).

    A file at the plist's path that Routemark's install did not write -- another
    label, another program, another state home -- is left as it is, with the
    log and facts beside it, and nothing is booted out. Verification round
    2026-09-24, finding 2 (S1/L3/P1).
    """
    from routemark import launcher

    home = short / "s"
    calls = _launchctl_that_notes_its_calls(short)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    theirs = _somebody_elses_plist()
    plist.write_bytes(theirs)
    beside = [launcher.log_of(home), launcher.facts_of(home)]
    beside[0].parent.mkdir(parents=True)
    for made in beside:
        made.write_text("the user's own\n")
    done = routemark("launcher", "remove", stdin="y\n")
    said = done.stdout + done.stderr
    assert plist.read_bytes() == theirs, f"remove deleted a plist it did not install: {said}"
    for made in beside:
        assert made.read_text() == "the user's own\n", f"remove deleted {made}, which it cannot vouch for: {said}"
    assert not calls.exists(), f"remove booted out an agent it cannot vouch for: {calls.read_text()}"
    assert str(plist) in said, said


def test_a_plist_written_for_another_state_home_is_not_this_homes_to_remove(short):
    """Routemark's own plist, but for another state home, is not this one's install."""
    from routemark import launcher

    home = short / "s"
    calls = _launchctl_that_notes_its_calls(short)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    theirs = launcher.plist_text(short / "another")
    plist.write_bytes(theirs)
    done = routemark("launcher", "remove", stdin="y\n")
    assert plist.read_bytes() == theirs, done.stdout + done.stderr
    assert not calls.exists()


def test_a_link_at_the_plist_path_is_never_followed_or_removed(short):
    from routemark import launcher

    home = short / "s"
    calls = _launchctl_that_notes_its_calls(short)
    target = short / "h" / "a-plist-of-theirs.plist"
    target.write_bytes(launcher.plist_text(home))  # even with Routemark's own words in it
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.symlink_to(target)
    done = routemark("launcher", "remove", stdin="y\n")
    assert plist.is_symlink() and target.is_file(), done.stdout + done.stderr
    assert not calls.exists()


def test_remove_of_its_own_install_boots_it_out_and_deletes_what_install_made(short):
    """The other side of the check above: a plist Routemark wrote for this home IS removed."""
    from routemark import launcher

    home = short / "s"
    calls = _launchctl_that_notes_its_calls(short)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(home))
    launcher.log_of(home).parent.mkdir(parents=True)
    for made in (launcher.log_of(home), launcher.facts_of(home)):
        made.write_text("x\n")
    done = routemark("launcher", "remove", stdin="y\n")
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    assert not plist.exists(), said
    assert not launcher.log_of(home).exists() and not launcher.facts_of(home).exists(), said
    assert f"bootout gui/{os.getuid()}/{launcher.label(home)}" in calls.read_text()


def _why_launchd_cannot_be_used() -> str | None:
    if not shutil.which("launchctl"):
        return "this machine has no launchctl, so a launchd agent cannot be registered"
    looked = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}"], capture_output=True, text=True)
    if looked.returncode != 0:
        return "this is not a GUI session, so there is no per-user launchd domain to register in"
    return None


WHY_NO_LAUNCHD = _why_launchd_cannot_be_used()
needs_launchd = pytest.mark.skipif(WHY_NO_LAUNCHD is not None, reason=WHY_NO_LAUNCHD or "")


@pytest.fixture
def registered(short):
    """Teardown that boots out and deletes whatever a test registered, even when it failed."""
    from routemark import launcher

    home = short / "s"
    yield home
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{launcher.label(home)}"],
                   capture_output=True, text=True)
    launcher.plist_of(home).unlink(missing_ok=True)


def _is_registered(label: str) -> bool:
    return subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{label}"],
                          capture_output=True, text=True).returncode == 0


@needs_launchd
def test_install_answered_yes_registers_the_agent_and_remove_takes_it_all_away(registered):
    from routemark import launcher

    home = registered
    label = launcher.label(home)
    assert label != "co.saar.routemark.launcher", "a test must never use the real agent's label"
    done = routemark("launcher", "install", stdin="y\n")
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    assert launcher.plist_of(home).is_file(), said
    assert _is_registered(label), f"launchd does not know {label}: {said}"
    from test_progress import until
    until(lambda: launcher.socket_of(home).exists(), "the agent never opened its socket", within=WITHIN)
    assert oct(launcher.socket_of(home).stat().st_mode & 0o777) == oct(0o600), "the socket is not owner-only"

    gone = routemark("launcher", "remove", stdin="y\n")
    said = gone.stdout + gone.stderr
    assert gone.returncode == 0, said
    until(lambda: not _is_registered(label), f"launchd still has {label}: {said}", within=WITHIN)
    assert not launcher.plist_of(home).exists(), said
    until(lambda: not launcher.socket_of(home).exists(), "the socket outlived the agent", within=WITHIN)
    assert not launcher.log_of(home).exists(), "remove left the log install made"


# --- 2. serve: one JSON line in, one JSON line out, and nothing crashes it ----


def _until(condition, what, within=WITHIN):
    from test_progress import until

    return until(condition, what, within=within)


def _listening(home) -> bool:
    """Whether the agent LISTENS: its facts are written after `listen()`, and the socket FILE is not
    the sign, since `serve` binds (the file appears), then chmods and lstats, and only then listens
    (a connect in that window is refused, and was, under load)."""
    from routemark import launcher

    try:
        return isinstance(json.loads(launcher.facts_of(home).read_text()), dict)
    except (OSError, ValueError):
        return False  # not there yet, or half written


@pytest.fixture
def agent(short):
    """The launcher's agent, started as a plain process (launchd is not needed to serve)."""
    from routemark import launcher

    home = short / "s"
    home.mkdir(exist_ok=True)
    log = short / "agent.log"
    with open(log, "w") as written:
        process = subprocess.Popen([sys.executable, "-m", "routemark", "launcher", "serve"],
                                   stdin=subprocess.DEVNULL, stdout=written, stderr=written)
    try:
        _until(lambda: _listening(home) or process.poll() is not None,
               "the agent never began to listen")
        assert process.poll() is None, log.read_text()
        yield process, home, log
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=WITHIN)


def _ask(home, sent: bytes, half_close=True) -> dict:
    """Send raw bytes to the agent, read its one line back."""
    import socket as sockets

    from routemark import launcher

    with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as client:
        client.settimeout(WITHIN)
        client.connect(str(launcher.socket_of(home)))
        client.sendall(sent)
        if half_close:
            client.shutdown(sockets.SHUT_WR)
        received = b""
        while not received.endswith(b"\n"):
            chunk = client.recv(65536)
            if not chunk:
                break
            received += chunk
    return json.loads(received)


def _hello(home) -> dict:
    from routemark import launcher

    return _ask(home, json.dumps({"version": launcher.version()}).encode() + b"\n")


def test_the_agent_answers_a_hello_with_its_version_and_records_which_process_it_is(agent):
    from routemark import launcher, progress

    process, home, _ = agent
    assert _hello(home) == {"ok": True, "version": launcher.version()}
    facts = json.loads(launcher.facts_of(home).read_text())
    assert facts["pid"] == process.pid
    assert progress._is_alive(facts) in (True, None), facts
    assert oct(launcher.socket_of(home).stat().st_mode & 0o777) == oct(0o600)


@pytest.mark.parametrize("sent, words", [
    (b"not json at all\n", "not one JSON line"),
    (b"\xff\xfe\xfd\n", "not one JSON line"),
    (b"[1, 2, 3]\n", "not a JSON object"),
    (b'{"run": "20260101T000000-abcdef"}\n', "version"),
    (b'{"version": 7}\n', "version"),
])
def test_a_request_it_cannot_read_is_answered_logged_and_the_agent_goes_on(agent, sent, words):
    process, home, log = agent
    reply = _ask(home, sent)
    assert reply["ok"] is False and words in reply["problem"], reply
    assert reply["next"], reply
    assert process.poll() is None, "one bad request ended the agent"
    assert _hello(home)["ok"] is True, "the agent stopped answering after a bad request"
    assert "problem:" in log.read_text(), "a request it could not act on was not logged"


def test_a_request_larger_than_the_limit_is_not_read_and_the_agent_goes_on(agent):
    from routemark import launcher

    process, home, _ = agent
    reply = _ask(home, b"x" * (launcher.REQUEST_LIMIT + 10), half_close=True)
    assert reply["ok"] is False and "longer than" in reply["problem"], reply
    assert process.poll() is None
    assert _hello(home)["ok"] is True


def test_a_client_that_says_nothing_does_not_hold_up_the_next(agent):
    import socket as sockets

    from routemark import launcher

    _, home, _ = agent
    with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as silent:
        silent.connect(str(launcher.socket_of(home)))
        assert _hello(home)["ok"] is True, "a silent client blocked the agent"


def test_a_different_version_is_a_problem_that_prints_the_command(agent):
    """Neither the agent's version nor the one installed where it runs from: it is not restarted (a restart
    would run the same code again), and install, which asks first, is the command (the founder, 2026-09-29)."""
    _, home, _ = agent
    reply = _ask(home, b'{"version": "0.0.0-not-this-one"}\n')
    assert reply["ok"] is False and not reply.get("replacing"), reply
    assert "0.0.0-not-this-one" in reply["problem"], reply
    assert "routemark launcher install" in reply["next"], reply


@pytest.mark.parametrize("run", ["../../../etc", "20260101T000000-abcdef/../x", 42, None, ""])
def test_a_start_for_something_that_is_not_a_run_id_starts_nothing(agent, run):
    from routemark import launcher

    process, home, log = agent
    reply = _ask(home, json.dumps({"version": launcher.version(), "run": run, "arguments": [],
                                   "stdin": None, "environment": {}}).encode() + b"\n")
    assert reply["ok"] is False, reply
    assert "pid" not in reply
    assert process.poll() is None


def test_a_start_for_a_run_nobody_prepared_starts_nothing(agent):
    from routemark import launcher, state

    _, home, _ = agent
    state.open_home()
    reply = _ask(home, json.dumps({"version": launcher.version(), "run": "20260101T000000-abcdef",
                                   "arguments": [], "stdin": None, "environment": {}}).encode() + b"\n")
    assert reply["ok"] is False, reply
    assert "pid" not in reply


# --- 3, 4. the split: prepared here, carried out by the agent's child -------


@pytest.fixture
def project_here(short):
    """The fake harness on the PATH and one project, all under the short scratch."""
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
    project.create(repo)
    return repo


def _record(home, run_id) -> dict:
    try:
        return json.loads((home / "runs" / run_id / "run.json").read_text())
    except (OSError, ValueError):
        return {}


def _ppid(pid: int) -> int | None:
    done = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True)
    return int(done.stdout.strip()) if done.stdout.strip() else None


def _environment_of(pid: int) -> list[str]:
    """The environment a process was started with: `ps -E` on macOS (BSD's spelling, which procps
    refuses), and on Linux the kernel's own copy of it, /proc/<pid>/environ."""
    started_with = Path(f"/proc/{pid}/environ")
    if sys.platform.startswith("linux") and started_with.exists():
        return started_with.read_bytes().decode(errors="replace").split("\0")
    done = subprocess.run(["ps", "-E", "-ww", "-o", "command=", "-p", str(pid)], capture_output=True, text=True)
    return done.stdout.split()


def _the_harness(short) -> int | None:
    done = subprocess.run(["pgrep", "-f", str(short / "bin" / "opencode")], capture_output=True, text=True)
    found = [int(pid) for pid in done.stdout.split()]
    return found[0] if found else None


def _held(short):
    from test_progress import fake_conf

    hold = short / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    fake_conf(short, until=str(hold))
    return hold


def test_a_delegation_through_the_launcher_is_the_agents_child_and_ends_as_it_always_did(
        agent, project_here, monkeypatch):
    import re

    from test_progress import Delegating

    process, home, _ = agent
    short = home.parent
    hold = _held(short)
    # The harness must run with the environment of the command that ASKED, not the launcher's (a
    # launchd agent's is bare). The fake keeps its log under $XDG_DATA_HOME when its own folder is
    # not writable, and only the asking command has this one: /bin/sh hides its environment from
    # `ps -E`, so the harness says where it was told to keep things instead.
    (short / "bin").chmod(0o555)
    monkeypatch.setenv("XDG_DATA_HOME", str(short / "asked"))
    going = Delegating(short, project_here, as_json=False)
    try:
        run_id = going.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        kept = _record(home, run_id)
        assert kept["launcher"]["pid"] == process.pid, kept["launcher"]
        assert kept["launcher"]["since"] and kept["launcher"]["version"], kept["launcher"]
        worker = kept["delegate_process"]["pid"]
        assert worker != going.process.pid, "the delegate is still the Controller's own process"
        assert _ppid(worker) == process.pid, "the delegate's parent is not the launcher"
        assert re.fullmatch(r"[0-9a-f]{32}", kept["delegate_process"]["token"]), kept["delegate_process"]
        assert f"ROUTEMARK_SPAWN_TOKEN={kept['delegate_process']['token']}" in _environment_of(worker)
        harness = _until(lambda: _the_harness(short), "the harness never started")
        assert _ppid(harness) == worker
    finally:
        hold.unlink(missing_ok=True)
        (short / "bin").chmod(0o755)
    assert going.ended() == 0, going.said()
    assert (short / "asked" / "opencode" / "harness.log").is_file(), "the harness lost the asker's environment"
    said = going.said()
    assert "opencode finished in" in said and f"Its copy is at {kept['copy']}" in said, said
    final = _record(home, run_id)
    assert final["ended"] and final["exit_code"] == 0, final
    assert final["launcher"] == kept["launcher"]
    assert final["credential_scan"]["complete"] is True


def test_without_the_launcher_the_delegate_is_the_commands_own_child_and_no_launcher_is_recorded(
        short, project_here):
    from routemark import delegate
    from test_delegate import contract

    said = []
    account = delegate.run(project_here, contract(short), "opencode", "fakeprovider", "fake-model",
                           say=said.append)
    assert "launcher" not in account
    assert account["delegate_process"]["pid"] == os.getpid()
    assert "token" not in account["delegate_process"]


def test_a_socket_nobody_answers_is_passed_by_and_said(short, project_here):
    import socket as sockets

    from routemark import delegate, launcher, state
    from test_delegate import contract

    state.open_home()
    left = sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM)
    left.bind(str(launcher.socket_of(short / "s")))
    left.close()  # the file stays; nothing listens: an agent that died
    said = []
    account = delegate.run(project_here, contract(short), "opencode", "fakeprovider", "fake-model",
                           say=said.append)
    assert "launcher" not in account and "ended" in account
    assert any("launcher" in line and "not answering" in line for line in said), said


def test_a_launcher_of_another_version_is_a_problem_before_anything_is_kept(agent, project_here, monkeypatch):
    from routemark import delegate, launcher
    from routemark.errors import Problem
    from test_delegate import contract

    _, home, _ = agent
    monkeypatch.setattr(launcher, "version", lambda: "0.0.0-not-the-agents")
    with pytest.raises(Problem) as raised:
        delegate.run(project_here, contract(home.parent), "opencode", "fakeprovider", "fake-model",
                     say=lambda _: None)
    assert "routemark launcher install" in raised.value.next_action
    assert not (home / "runs").exists() or not any((home / "runs").iterdir()), "a run was kept anyway"


def test_ctrl_c_on_the_waiting_command_stops_the_launched_delegate_and_records_it(agent, project_here):
    import signal

    from test_progress import Delegating

    _, home, _ = agent
    short = home.parent
    hold = _held(short)
    # A person's Ctrl-C comes with a terminal in front of them (the founder's decision A, 2026-09-26):
    # without one the signal ends the wait and the run goes on (tests/test_pw_w_signals.py).
    going = Delegating(short, project_here, as_json=False, at_a_terminal=True)
    try:
        run_id = going.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        _until(lambda: _the_harness(short), "the harness never started")
        going.stop(signal.SIGINT)
        code = going.ended()
    finally:
        hold.unlink(missing_ok=True)
    said = going.said()
    assert code == 2, said
    assert "stopped by hand" in said, said
    kept = _record(home, run_id)
    assert kept.get("interrupted", {}).get("by") == "SIGINT", kept
    _until(lambda: _the_harness(short) is None, "the harness outlived the stop")


def test_a_launched_delegate_that_dies_unrecorded_does_not_leave_the_command_waiting(agent, project_here):
    import signal

    from test_progress import Delegating

    _, home, _ = agent
    short = home.parent
    hold = _held(short)
    going = Delegating(short, project_here, as_json=False)
    try:
        run_id = going.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        os.kill(_record(home, run_id)["delegate_process"]["pid"], signal.SIGKILL)
        code = going.ended()
    finally:
        hold.unlink(missing_ok=True)
    said = going.said()
    assert code == 2, said
    assert f"routemark progress --run {run_id}" in said, said


# --- 5. liveness reads the spawn token: the ONE rule, extended ---------------

A_TOKEN, ANOTHER_TOKEN = "a" * 32, "b" * 32


@pytest.fixture
def a_process():
    """A process of this user, started with whatever environment the test gives it."""
    started = []

    def start(argv=None, **environment):
        child = subprocess.Popen(argv or [sys.executable, "-c", "import time; time.sleep(120)"],
                                 env={"PATH": "/usr/bin:/bin", **environment}, stdin=subprocess.DEVNULL)
        started.append(child)
        from routemark import progress

        _until(lambda: progress._started_at(child.pid), "the process never said when it started")
        return {"pid": child.pid, "since": progress._started_at(child.pid)}

    yield start
    for child in started:
        child.kill()
        child.wait(timeout=WITHIN)


def _only_where_processes_can_be_looked_at():
    from test_progress import only_where_processes_can_be_looked_at

    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))


def test_a_process_carrying_the_recorded_token_is_this_run(a_process):
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(ROUTEMARK_SPAWN_TOKEN=A_TOKEN)
    assert progress._is_alive({**process, "token": A_TOKEN}) is True


def test_the_right_pid_and_start_with_another_token_is_not_this_run(a_process):
    """The pid-reuse residual (parking lot 2026-09-23): same pid, same second, somebody else's process."""
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(ROUTEMARK_SPAWN_TOKEN=ANOTHER_TOKEN)
    assert progress._is_alive({**process, "token": A_TOKEN}) is False


def test_the_right_pid_and_start_with_no_token_at_all_is_not_this_run(a_process):
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(SOMETHING_ELSE="shown")
    assert progress._is_alive({**process, "token": A_TOKEN}) is False


@needs_macos_own_programs
def test_a_process_whose_environment_the_machine_will_not_show_is_judged_as_before(a_process):
    """macOS's own binaries keep their environment from `ps -E`: that is not evidence either way."""
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(["/bin/sleep", "120"], ROUTEMARK_SPAWN_TOKEN=ANOTHER_TOKEN)
    assert progress._is_alive({**process, "token": A_TOKEN}) is True


# --- 5b. on Linux the start environment is /proc/<pid>/environ -----------------
#
# Linux shows a process of this user's its environment as it was started, NUL-separated, in
# /proc/<pid>/environ. The token is one whole entry there or it is not this run; a file that cannot
# be read is "cannot tell". The real-process tests run on Linux; the ones on a planted file run
# everywhere, with `_ENVIRONMENT_FILE` pointed at it.


@needs_proc_environ
def test_on_linux_a_system_program_started_with_another_token_is_not_this_run(a_process):
    """macOS's own programs hide their environment; Linux's do not, so absence is evidence there."""
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(["/bin/sleep", "120"], ROUTEMARK_SPAWN_TOKEN=ANOTHER_TOKEN)
    assert progress._is_alive({**process, "token": A_TOKEN}) is False


@needs_proc_environ
def test_on_linux_a_system_program_started_with_the_token_is_this_run(a_process):
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(["/bin/sleep", "120"], ROUTEMARK_SPAWN_TOKEN=A_TOKEN)
    assert progress._is_alive({**process, "token": A_TOKEN}) is True


@needs_proc_environ
@pytest.mark.parametrize("environment", [
    {"SOMETHING": f"ROUTEMARK_SPAWN_TOKEN={A_TOKEN}"},     # the entry inside another one's value
    {"ROUTEMARK_SPAWN_TOKEN": A_TOKEN + "0"},              # the token and something after it
    {"XROUTEMARK_SPAWN_TOKEN": A_TOKEN},                   # another name ending in the token's
])
def test_on_linux_the_token_counts_only_as_one_whole_entry(a_process, environment):
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(**environment)
    assert progress._carries(process["pid"], A_TOKEN) is False


@needs_proc_environ
def test_on_linux_a_process_that_is_gone_is_cannot_tell_from_the_file_never_a_crash():
    """`_is_alive` says "no" for a pid that is gone before it asks; the file alone says only what it can."""
    from routemark import progress

    child = subprocess.Popen(["/bin/true"], stdin=subprocess.DEVNULL)
    child.wait(timeout=WITHIN)
    assert progress._carries(child.pid, A_TOKEN) is None


def _planted(tmp_path, monkeypatch, contents):
    """A stand-in for /proc: `<tmp>/<pid>/environ` holding these bytes, and `_carries` pointed at it."""
    from routemark import progress

    pid = 4242
    where = tmp_path / str(pid)
    where.mkdir()
    if contents is not None:
        (where / "environ").write_bytes(contents)
    monkeypatch.setattr(progress, "_ENVIRONMENT_FILE", str(tmp_path) + "/{pid:d}/environ")
    return pid


def test_a_start_environment_holding_the_token_as_a_whole_entry_is_this_run(tmp_path, monkeypatch):
    from routemark import progress

    pid = _planted(tmp_path, monkeypatch,
                   b"PATH=/usr/bin:/bin\0ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode() + b"\0HOME=/h\0")
    assert progress._carries(pid, A_TOKEN) is True


def test_a_start_environment_whose_last_entry_is_the_token_is_this_run(tmp_path, monkeypatch):
    """The last entry ends in a NUL as Linux writes it; one without it is the same entry."""
    from routemark import progress

    pid = _planted(tmp_path, monkeypatch, b"PATH=/usr/bin\0ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode())
    assert progress._carries(pid, A_TOKEN) is True


@pytest.mark.parametrize("contents", [
    b"",                                                                      # nothing at all
    b"PATH=/usr/bin:/bin\0HOME=/h\0",                                         # no token
    b"ROUTEMARK_SPAWN_TOKEN=" + ANOTHER_TOKEN.encode() + b"\0",               # another token
    b"X=ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode() + b"\0",                   # inside another entry
    b"ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode() + b"0\0",                    # with more after it
    b"ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode() + b" \0",                    # with a space after it
    b"\xff\xfe\0ROUTEMARK_SPAWN_TOKEN=" + ANOTHER_TOKEN.encode() + b"\xff\0",  # bytes that are not text
], ids=["nothing", "no-token", "another-token", "inside-another-entry", "more-after-it",
        "a-space-after-it", "not-text"])
def test_a_start_environment_without_the_token_as_a_whole_entry_is_not_this_run(tmp_path, monkeypatch,
                                                                                  contents):
    from routemark import progress

    pid = _planted(tmp_path, monkeypatch, contents)
    assert progress._carries(pid, A_TOKEN) is False


def test_a_start_environment_that_is_not_there_is_cannot_tell(tmp_path, monkeypatch):
    from routemark import progress

    pid = _planted(tmp_path, monkeypatch, None)
    assert progress._carries(pid, A_TOKEN) is None


def test_a_start_environment_that_cannot_be_read_is_cannot_tell(tmp_path, monkeypatch):
    from routemark import progress

    pid = _planted(tmp_path, monkeypatch, None)
    (tmp_path / str(pid) / "environ").mkdir()  # reading a directory is an OSError, like a refusal
    assert progress._carries(pid, A_TOKEN) is None


def test_a_start_environment_larger_than_the_cap_is_cannot_tell(tmp_path, monkeypatch):
    """Read bounded: an environment is small, and one past the cap is not read to its end."""
    from routemark import progress

    entry = b"ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode() + b"\0"
    pid = _planted(tmp_path, monkeypatch, entry + b"F=" + b"x" * progress._ENVIRONMENT_CAP + b"\0")
    assert progress._carries(pid, A_TOKEN) is None


def test_a_start_environment_exactly_at_the_cap_is_read(tmp_path, monkeypatch):
    from routemark import progress

    entry = b"ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode() + b"\0"
    filler = b"F=" + b"x" * (progress._ENVIRONMENT_CAP - len(entry) - 3) + b"\0"
    contents = filler + entry
    assert len(contents) == progress._ENVIRONMENT_CAP
    pid = _planted(tmp_path, monkeypatch, contents)
    assert progress._carries(pid, A_TOKEN) is True


def test_what_the_start_environment_holds_never_leaves_the_function(tmp_path, monkeypatch, capsys):
    """An environment can hold a credential: the answer is True, False or None and nothing else."""
    from routemark import progress

    secret = b"SOME_API_KEY=sk-placeholder-not-a-real-key-0123456789"
    pid = _planted(tmp_path, monkeypatch, secret + b"\0ROUTEMARK_SPAWN_TOKEN=" + A_TOKEN.encode() + b"\0")
    answers = [progress._carries(pid, A_TOKEN), progress._carries(pid, ANOTHER_TOKEN)]
    assert answers == [True, False]
    said = capsys.readouterr()
    assert "placeholder" not in said.out + said.err


@pytest.mark.parametrize("token", [True, 7, "not-hex", "A" * 32, ["a" * 32]])
def test_a_token_that_is_not_one_is_cannot_tell_never_a_crash(a_process, token):
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(ROUTEMARK_SPAWN_TOKEN=A_TOKEN)
    assert progress._is_alive({**process, "token": token}) is None


def test_a_record_without_a_token_is_judged_exactly_as_before(a_process):
    from routemark import progress

    _only_where_processes_can_be_looked_at()
    process = a_process(ROUTEMARK_SPAWN_TOKEN=ANOTHER_TOKEN)
    assert progress._is_alive(process) is True


def test_stop_signals_a_launched_delegate_it_can_prove_and_records_the_stop(agent, project_here):
    from test_progress import Delegating

    _, home, _ = agent
    short = home.parent
    hold = _held(short)
    going = Delegating(short, project_here, as_json=False)
    try:
        run_id = going.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        _until(lambda: _the_harness(short), "the harness never started")
        stopped = routemark("stop", "--run", run_id, "--by", "a test")
        code = going.ended()
    finally:
        hold.unlink(missing_ok=True)
    assert stopped.returncode == 0, stopped.stdout + stopped.stderr
    assert code == 2, going.said()
    kept = _record(home, run_id)
    assert kept["stopped"]["by"] == "a test" and kept["interrupted"]["by"] == "SIGTERM", kept
    _until(lambda: _the_harness(short) is None, "the harness outlived the stop")


# --- 6. the delegate survives the agent; a stop never orphans the harness ----


def test_a_launched_delegate_outlives_its_launcher_and_finishes(agent, project_here):
    """A restart, crash or `launchctl bootout` of the agent leaves a running delegate alone."""
    from routemark import progress
    from test_progress import Delegating

    process, home, _ = agent
    short = home.parent
    hold = _held(short)
    going = Delegating(short, project_here, as_json=False)
    try:
        run_id = going.run_id()
        _until(lambda: "launcher" in _record(home, run_id), "the run never recorded the launcher")
        recorded = _record(home, run_id)["delegate_process"]
        assert os.getpgid(recorded["pid"]) == recorded["pid"], "the delegate is in the launcher's process group"
        _until(lambda: _the_harness(short), "the harness never started")
        process.terminate()  # what `launchctl bootout` sends the agent
        process.wait(timeout=WITHIN)
        assert progress._is_alive(recorded) is True, "the delegate died with its launcher"
        assert _the_harness(short), "the harness died with the launcher"
    finally:
        hold.unlink(missing_ok=True)
    assert going.ended() == 0, going.said()
    assert _record(home, run_id)["ended"]


def test_a_stop_that_lands_as_the_harness_starts_reaches_it_and_orphans_nothing(short):
    """The startup window (parking lot, 2026-09-23): the handler is in place BEFORE the harness exists.

    Before, a SIGTERM that arrived after the harness was started and before the
    handler was installed killed `routemark delegate` by default and left the
    harness running in a process group of its own, with nobody reading it.
    """
    marker = f"sleep 61.{os.getpid()}"
    script = (
        "import json, os, signal, subprocess, sys\n"
        "from pathlib import Path\n"
        "from routemark import delegate\n"
        "real = subprocess.Popen\n"
        "def starting(*args, **kwargs):\n"
        "    child = real(*args, **kwargs)\n"
        "    os.kill(os.getpid(), signal.SIGTERM)  # a person's stop, the instant the harness exists\n"
        "    return child\n"
        "delegate.subprocess.Popen = starting\n"
        "where = Path(sys.argv[1])\n"
        "where.mkdir(exist_ok=True)\n"
        "ended = delegate._launch(['/bin/sh', '-c', 'exec ' + sys.argv[2]], None, str(where), where, print)\n"
        "print(json.dumps({'exit': ended[0], 'stopped': ended[4]}))\n")
    try:
        done = subprocess.run([sys.executable, "-c", script, str(short / "run"), marker],
                              capture_output=True, text=True, timeout=WITHIN)
        assert done.returncode == 0, f"the stop killed the delegate process by default: {done.returncode} {done.stderr}"
        told = json.loads(done.stdout.strip().splitlines()[-1])
        assert told["stopped"] == "SIGTERM", told
        _until(lambda: subprocess.run(["pgrep", "-f", marker], capture_output=True).returncode != 0,
               "the harness was left running with nobody reading it")
    finally:
        subprocess.run(["pkill", "-f", marker], capture_output=True)


def test_a_stop_that_came_before_the_harness_means_it_is_never_started(short):
    from routemark import delegate

    started = []
    where = short / "run"
    where.mkdir()
    real = subprocess.Popen

    def watching(argv, **kwargs):
        started.append(argv)
        return real(argv, **kwargs)

    import unittest.mock

    with unittest.mock.patch.object(delegate.subprocess, "Popen", watching):
        ended = delegate._launch(["/bin/sleep", "30"], None, str(where), where, lambda _: None,
                                 stopped=["SIGTERM"])
    assert ended[0] is None and ended[4] == "SIGTERM", ended
    assert not started, "the harness was started after a person had already stopped the run"


# --- 7. Codex's fence gates the socket: said in Codex's terms, never a stop --


def _a_connect_this_process_is_not_permitted(monkeypatch):
    import errno
    import socket as sockets

    from routemark import launcher

    class Fenced(sockets.socket):
        def connect(self, address):
            raise PermissionError(errno.EPERM, "Operation not permitted")

    monkeypatch.setattr(launcher.socket, "socket", Fenced)


def test_a_connect_codexs_sandbox_refuses_with_the_agent_alive_is_said_in_codexs_terms(
        agent, project_here, monkeypatch):
    from routemark import delegate
    from routemark.errors import Problem
    from test_delegate import contract

    _, home, _ = agent
    monkeypatch.setenv("CODEX_SANDBOX", "seatbelt")
    _a_connect_this_process_is_not_permitted(monkeypatch)
    with pytest.raises(Problem) as raised:
        delegate.run(project_here, contract(home.parent), "opencode", "fakeprovider", "fake-model",
                     say=lambda _: None)
    said = raised.value.message + "\n" + raised.value.next_action
    assert "Codex" in said and "sandbox" in said, said
    assert "approv" in said.lower() and "routemark merge" in said, said
    assert not (home / "runs").exists() or not any((home / "runs").iterdir()), "a run was kept anyway"


def test_the_same_refusal_outside_codex_is_said_as_this_commands_own_sandbox(agent, project_here, monkeypatch):
    from routemark import delegate
    from routemark.errors import Problem
    from test_delegate import contract

    _, home, _ = agent
    monkeypatch.delenv("CODEX_SANDBOX", raising=False)
    _a_connect_this_process_is_not_permitted(monkeypatch)
    with pytest.raises(Problem) as raised:
        delegate.run(project_here, contract(home.parent), "opencode", "fakeprovider", "fake-model",
                     say=lambda _: None)
    assert "Codex" not in raised.value.message and "sandbox blocked" in raised.value.message


def test_a_refused_connect_with_the_agent_gone_starts_the_delegate_as_before(short, project_here, monkeypatch):
    import socket as sockets

    from routemark import delegate, launcher, state
    from test_delegate import contract

    state.open_home()
    left = sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM)
    left.bind(str(launcher.socket_of(short / "s")))
    left.close()
    facts = launcher.facts_of(short / "s")
    facts.parent.mkdir(parents=True)
    facts.write_text(json.dumps({"pid": 999999, "since": "Thu Jan  1 00:00:00 1970", "version": "x"}))
    monkeypatch.setenv("CODEX_SANDBOX", "seatbelt")
    _a_connect_this_process_is_not_permitted(monkeypatch)
    said = []
    account = delegate.run(project_here, contract(short), "opencode", "fakeprovider", "fake-model",
                           say=said.append)
    assert "launcher" not in account and account.get("ended"), account


def test_under_codexs_real_workspace_write_sandbox_the_connect_is_refused_and_said(agent, project_here):
    """Codex's own fence, with no model call: `codex sandbox` runs a command under a Codex turn's profile."""
    codex = CODEX
    if codex is None or NODE is None:
        pytest.skip("codex is not on this machine, so its sandbox cannot be asked")
    _, home, _ = agent
    short = home.parent
    (short / "ch").mkdir()
    # node alone, never the folder it came from: that folder can hold the REAL harness, and nothing
    # here may reach a provider. The fake is first on the PATH either way.
    (short / "node").mkdir()
    (short / "node" / "node").symlink_to(NODE)
    from test_delegate import contract

    task = contract(short)
    done = subprocess.run(
        [codex, "sandbox", "-c", 'sandbox_mode="workspace-write"', "--",
         sys.executable, "-m", "routemark", "delegate", "--project", str(project_here), "--task", str(task),
         "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model"],
        cwd=str(short), capture_output=True, text=True, timeout=WITHIN,
        env={**os.environ, "CODEX_HOME": str(short / "ch"),
             "PATH": f"{short / 'bin'}:{short / 'node'}:/usr/bin:/bin"})
    said = done.stdout + done.stderr
    kept = [json.loads(p.read_text()) for p in (home / "runs").glob("*/run.json")] if (home / "runs").is_dir() else []
    if done.returncode == 0 and kept and all("launcher" in record for record in kept):
        pytest.skip(f"this Codex let the connection through (network on), so there is nothing to say: {said}")
    assert done.returncode == 2, said
    assert "Codex's sandbox blocked" in said and "approv" in said.lower(), said
    assert not (home / "runs").exists() or not any((home / "runs").iterdir()), "a run was kept anyway"


# --- 8. both fences, with the real sandbox: Routemark's own containment holds -


def _why_the_real_sandbox_cannot_be_used() -> str | None:
    sandbox_exec = "/usr/bin/sandbox-exec"
    if not os.access(sandbox_exec, os.X_OK):
        return f"this machine has no {sandbox_exec}"
    tried = subprocess.run([sandbox_exec, "-p", "(version 1)(allow default)", "/usr/bin/true"],
                           capture_output=True, text=True)
    if tried.returncode != 0:
        return f"sandbox-exec cannot start anything here (exit {tried.returncode}): a sandbox around the tests"
    return None


WHY_NO_SANDBOX = _why_the_real_sandbox_cannot_be_used()
needs_the_real_sandbox = pytest.mark.skipif(WHY_NO_SANDBOX is not None, reason=WHY_NO_SANDBOX or "")


def _answering(where: Path):
    """A listener at `where` that answers every connection with one line, on a thread of its own."""
    import socket as sockets
    import threading

    listening = sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM)
    listening.bind(str(where))
    listening.listen(4)
    listening.settimeout(WITHIN)

    def serve():
        try:
            while True:
                client, _ = listening.accept()
                with client:
                    client.sendall(b"answered\n")
        except OSError:
            pass

    threading.Thread(target=serve, daemon=True).start()
    return listening


def _connect_with_nc(argv_of, where: Path, environment) -> subprocess.CompletedProcess:
    from routemark import launcher

    hello = json.dumps({"version": launcher.version()}) + "\n"
    return subprocess.run(argv_of(["/usr/bin/nc", "-U", str(where)]), input=hello, capture_output=True,
                          text=True, env=environment, timeout=WITHIN)


@needs_the_real_sandbox
def test_a_sandboxed_delegate_cannot_reach_the_launchers_socket(agent):
    """Routemark's own profile, laid out as a sandboxed run is, with its write root under the short scratch.

    The CONTROL is the same `nc`, under the same profile, reaching a socket
    inside its own write root: without it, "it could not connect" would be
    true of a tool that never ran.
    """
    from routemark import launcher, sandbox

    _, home, _ = agent
    run_id = "20260101T000000-abcdef"
    box = home / "work" / f"{run_id}.box"
    box.mkdir(parents=True)
    kept = home / "runs" / run_id
    kept.mkdir(parents=True)
    fence = sandbox.prepare(box, kept)
    environment = fence.environment({"PATH": "/usr/bin:/bin"})

    inside = _answering(box.resolve() / "c.sock")
    try:
        control = _connect_with_nc(fence.argv, box.resolve() / "c.sock", environment)
    finally:
        inside.close()
    assert "answered" in control.stdout, f"nc could not connect even inside its own write root: {control}"

    reached = _connect_with_nc(fence.argv, launcher.socket_of(home), environment)
    assert '"ok"' not in reached.stdout, f"a sandboxed process reached the launcher: {reached.stdout}"
    assert _hello(home)["ok"] is True, "the launcher itself had stopped answering, so the test proved nothing"


@needs_the_real_sandbox
def test_a_plain_process_of_the_same_user_does_reach_the_launchers_socket(agent):
    _, home, _ = agent
    from routemark import launcher

    reached = _connect_with_nc(lambda argv: argv, launcher.socket_of(home), {"PATH": "/usr/bin:/bin"})
    assert json.loads(reached.stdout)["ok"] is True, reached
