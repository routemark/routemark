"""DELEG-10, the founder's answer of 2026-09-29: a launcher left on an old version replaces itself.

"The launcher replaces itself when a newer Routemark asks: when the version on
disk differs from the one it runs and equals the asker's, it finishes what is in
flight and exits, launchd starts it on the new code, and the asker waits,
bounded, for it to answer with the right version; never when the disk version
is not the asker's (no restart loop), and it says so with the command.
`launcher install` and `remove` check what they did and never report success
when they did nothing; a mismatch is said at `report` and `skills install`."

A pretend install is a `routemark-<version>.dist-info` folder first on the
agent's PYTHONPATH, renamed the way a package manager replaces one (the pattern
of `test_launcher_review.py`'s R4). Where launchd is not needed, a small stand-in
plays its one part here: when the agent exits, start it again with the same
environment, and only after the old one has gone. The one test that uses the
REAL launchd registers under the pretend machine's HOME with this state home's
own label, and its teardown boots it out even on failure.
"""

from __future__ import annotations

import json
import os
import plistlib
import socket as sockets
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from platforms import needs_launchd

from test_launcher import (WHY_NO_LAUNCHD, WITHIN, _is_registered, _until, agent,  # noqa: F401
                           registered, routemark, short)

needs_launchd = pytest.mark.skipif(WHY_NO_LAUNCHD is not None, reason=WHY_NO_LAUNCHD or "")
SOURCE = str(Path(__file__).resolve().parent.parent / "src")


def _pretend_install(short, version: str) -> Path:
    site = short / "site"
    made = site / f"routemark-{version}.dist-info"
    made.mkdir(parents=True)
    (made / "METADATA").write_text(f"Metadata-Version: 2.1\nName: routemark\nVersion: {version}\n")
    return site


def _upgrade(site: Path, before: str, after: str) -> None:
    """As a package manager does it: the old metadata goes, the new one comes."""
    moved = site / f"routemark-{after}.dist-info"
    (site / f"routemark-{before}.dist-info").rename(moved)
    (moved / "METADATA").write_text(f"Metadata-Version: 2.1\nName: routemark\nVersion: {after}\n")


class Agent:
    """The launcher's agent on a pretend install, and, when asked, launchd's one part: start it again."""

    def __init__(self, short, site: Path, keep_alive: bool = False):
        from routemark import launcher

        self.home = short / "s"
        self.home.mkdir(exist_ok=True)
        self.log = short / "agent.log"
        self.environment = {**os.environ, "PYTHONPATH": f"{site}:{SOURCE}"}
        self.processes: list[subprocess.Popen] = []
        self.keep_alive = keep_alive
        self.done = threading.Event()
        self.starting = threading.Lock()
        self._start()
        # Its facts, not its socket: the socket's file is there before it listens and before it has
        # read which version it is, and a pretend upgrade in that moment would be read as its own.
        _until(lambda: launcher.facts_of(self.home).exists() or self.process.poll() is not None,
               "the agent never said it was listening")
        assert self.process.poll() is None, self.log.read_text()
        if keep_alive:
            threading.Thread(target=self._keep_alive, daemon=True).start()

    @property
    def process(self) -> subprocess.Popen:
        return self.processes[-1]

    def _start(self):
        with self.starting:  # never a new one once `stop` has begun
            if self.done.is_set():
                return
            with open(self.log, "a") as written:
                self.processes.append(subprocess.Popen(
                    [sys.executable, "-m", "routemark", "launcher", "serve"], stdin=subprocess.DEVNULL,
                    stdout=written, stderr=written, env=self.environment))

    def _keep_alive(self):
        # launchd's KeepAlive: a job is started again once its process has EXITED, never beside it.
        while not self.done.is_set():
            self.process.wait()
            if not self.done.is_set():
                self._start()

    def hello(self, version: str) -> dict:
        from routemark import launcher

        return _ask(launcher.socket_of(self.home), json.dumps({"version": version}).encode() + b"\n")

    def stop(self):
        with self.starting:
            self.done.set()
        for process in self.processes:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=WITHIN)


def _ask(where: Path, sent: bytes) -> dict:
    with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as client:
        client.settimeout(WITHIN)
        client.connect(str(where))
        client.sendall(sent)
        received = b""
        while not received.endswith(b"\n"):
            chunk = client.recv(65536)
            if not chunk:
                break
            received += chunk
    return json.loads(received)


@pytest.fixture
def pretend(short):
    made: list[Agent] = []

    def start(version: str = "1.0.0", keep_alive: bool = False) -> tuple[Agent, Path]:
        site = _pretend_install(short, version)
        one = Agent(short, site, keep_alive=keep_alive)
        made.append(one)
        return one, site

    yield start
    for one in made:
        one.stop()


# --- the agent's side -----------------------------------------------------------------------------


def test_asked_by_the_version_now_on_disk_the_launcher_says_it_is_replacing_itself_and_exits(pretend):
    first, site = pretend("1.0.0")
    assert first.hello("1.0.0") == {"ok": True, "version": "1.0.0"}, "the pretend install was not the one read"
    _upgrade(site, "1.0.0", "2.0.0")
    answered = first.hello("2.0.0")
    assert answered.get("ok") is False and answered.get("replacing") is True, answered
    assert answered.get("version") == "1.0.0", answered
    _until(lambda: first.process.poll() is not None, "the launcher running old code never made way for the new")
    assert first.process.returncode == 0, first.log.read_text()
    assert "replacing" in first.log.read_text(), "the agent's log does not say why it went"


def test_asked_by_a_version_that_is_not_on_disk_it_is_not_restarted_and_says_the_command(pretend):
    first, _ = pretend("1.0.0")
    answered = first.hello("2.0.0")  # nothing was upgraded where the launcher runs from
    assert answered.get("ok") is False and not answered.get("replacing"), answered
    assert "1.0.0" in answered["problem"] and "2.0.0" in answered["problem"], answered
    # A restart would run 1.0.0 again: the command is install's, which asks, and never remove-then-install.
    assert "routemark launcher install" in answered["next"], answered
    assert "routemark launcher remove" not in answered["next"], answered
    assert "not restarted" in answered["problem"], answered
    assert first.process.poll() is None, "a launcher that could not become the asker's version went anyway"
    assert first.hello("1.0.0") == {"ok": True, "version": "1.0.0"}


def test_a_launcher_replacing_itself_finishes_what_is_in_flight_and_starts_nothing_new(pretend):
    """A request already being read is answered before the agent goes; nothing new is started meanwhile."""
    from routemark import launcher

    first, site = pretend("1.0.0")
    slow = sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM)
    slow.settimeout(WITHIN)
    slow.connect(str(launcher.socket_of(first.home)))
    slow.sendall(b'{"version": "1.0.0"')  # in flight: the line is not finished yet
    keeping = threading.Event()

    def keep_talking():  # so the agent's own quiet limit never lets it go first
        while not keeping.wait(1):
            slow.sendall(b" ")

    threading.Thread(target=keep_talking, daemon=True).start()
    try:
        _upgrade(site, "1.0.0", "2.0.0")
        assert first.hello("2.0.0").get("replacing") is True
        assert first.process.poll() is None, "the agent went with a request still in flight"
        # Meanwhile, even its own version's start is answered "replacing", and nothing is started.
        meanwhile = first.hello("1.0.0")
        assert meanwhile.get("ok") is False and meanwhile.get("replacing") is True, meanwhile
        keeping.set()
        slow.sendall(b', "run": "20260101T000000-abcdef"}\n')
        received = b""
        while not received.endswith(b"\n"):
            chunk = slow.recv(65536)
            if not chunk:
                break
            received += chunk
        finished = json.loads(received)
        assert finished.get("replacing") is True and "pid" not in finished, finished
    finally:
        keeping.set()
        slow.close()
    _until(lambda: first.process.poll() is not None, "the agent never went once nothing was in flight")


def test_askers_that_keep_asking_do_not_keep_a_launcher_replacing_itself_from_going(pretend):
    """Found under the real launchd: the waiting asker's own hellos, each counted as in flight, held the
    old agent up for 43 seconds. What comes after the decision can start nothing, and is not waited for."""
    from routemark import launcher

    first, site = pretend("1.0.0")
    _upgrade(site, "1.0.0", "2.0.0")
    asking = threading.Event()

    def keep_asking():  # one asker after another, never a second apart, each taking a moment to say its line
        while not asking.wait(0.3):
            try:
                with sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM) as client:
                    client.settimeout(WITHIN)
                    client.connect(str(launcher.socket_of(first.home)))
                    asking.wait(0.1)
                    client.sendall(b'{"version": "2.0.0"}\n')
                    client.recv(65536)
            except OSError:
                pass

    assert first.hello("2.0.0").get("replacing") is True
    threading.Thread(target=keep_asking, daemon=True).start()
    try:
        first.process.wait(timeout=WITHIN)
    except subprocess.TimeoutExpired:
        pytest.fail(f"askers that kept asking held the old launcher up for {WITHIN}s")
    finally:
        asking.set()


def test_on_its_way_out_a_launcher_removes_only_the_socket_it_bound(pretend):
    """A socket at its path that another agent bound is that one's, and is left where it is."""
    from routemark import launcher

    first, _ = pretend("1.0.0")
    where = launcher.socket_of(first.home)
    os.unlink(where)
    newer = sockets.socket(sockets.AF_UNIX, sockets.SOCK_STREAM)
    newer.bind(str(where))
    try:
        first.process.terminate()
        first.process.wait(timeout=WITHIN)
        assert where.exists(), "the old agent's clean-up took away a socket it did not bind"
    finally:
        newer.close()


# --- the asker's side -------------------------------------------------------------------------------


def test_the_asker_waits_for_the_launcher_to_come_back_as_its_own_version(pretend, monkeypatch):
    from routemark import launcher

    first, site = pretend("1.0.0", keep_alive=True)
    before = first.process.pid
    _upgrade(site, "1.0.0", "2.0.0")
    monkeypatch.setattr(launcher, "version", lambda: "2.0.0")  # the command that asks is the new Routemark
    said: list[str] = []
    assert launcher.reachable(said.append) == launcher.socket_of(first.home)
    assert first.process.pid != before, "the launcher answering is still the one that ran the old code"
    assert first.hello("2.0.0") == {"ok": True, "version": "2.0.0"}
    assert any("1.0.0" in line and "2.0.0" in line and "restart" in line for line in said), said
    # The sweep (2026-10-01): what the user did, what the launcher is doing, and the wait, in that order.
    assert any(line.startswith("You installed Routemark 2.0.0. Your launcher was running 1.0.0 and is "
                               "restarting itself on the new version. Waiting up to")
               for line in said), said


def test_the_restart_said_after_an_upgrade_is_the_founders_shape(pretend, monkeypatch):
    """The founder had to read the old line twice (the walks, 2026-10-01). His shape, then the one fact kept."""
    from routemark import launcher

    first, site = pretend("1.0.0")
    _upgrade(site, "1.0.0", "2.0.0")
    monkeypatch.setattr(launcher, "version", lambda: "2.0.0")  # `skills install` of the new Routemark asks
    assert launcher.said_of_another_version() == (
        "You installed Routemark 2.0.0. Your launcher was running 1.0.0 and is restarting itself on the "
        "new version. Nothing to do. `routemark delegate` waits for the restart to finish.")


def test_an_asker_whose_launcher_never_comes_back_gets_a_problem_at_the_bound(pretend, monkeypatch):
    from routemark import launcher
    from routemark.errors import Problem

    first, site = pretend("1.0.0")  # nobody starts it again
    _upgrade(site, "1.0.0", "2.0.0")
    monkeypatch.setattr(launcher, "version", lambda: "2.0.0")
    monkeypatch.setattr(launcher, "REPLACED_WITHIN", 2)
    with pytest.raises(Problem) as raised:
        launcher.reachable(lambda _: None)
    assert "2.0.0" in raised.value.message, raised.value.message
    assert str(launcher.log_of(first.home)) in raised.value.next_action, raised.value.next_action
    assert "routemark launcher install" in raised.value.next_action


def test_a_delegate_of_another_version_names_install_never_remove(agent, monkeypatch):
    """The old advice, remove then install, re-registered what was there. Install alone now does what is needed."""
    from routemark import launcher
    from routemark.errors import Problem

    monkeypatch.setattr(launcher, "version", lambda: "0.0.0")  # neither the agent's nor what is on its disk
    with pytest.raises(Problem) as raised:
        launcher.reachable(lambda _: None)
    assert "routemark launcher install" in raised.value.next_action
    assert "routemark launcher remove" not in raised.value.next_action


# --- the REAL launchd: it starts the new one only after the old one has gone ----------------------


@needs_launchd
def test_under_launchd_the_launcher_restarts_itself_on_the_new_code(registered, monkeypatch):
    from routemark import launcher

    home = registered
    short = home.parent
    home.mkdir(exist_ok=True)
    site = _pretend_install(short, "1.0.0")
    written = plistlib.loads(launcher.plist_text(home))
    written["EnvironmentVariables"]["PYTHONPATH"] = f"{site}:{SOURCE}"
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True, exist_ok=True)
    launcher.log_of(home).parent.mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plistlib.dumps(written))
    done = subprocess.run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(plist)],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    where = launcher.socket_of(home)
    monkeypatch.setattr(launcher, "version", lambda: "1.0.0")
    _until(lambda: launcher.reachable(lambda _: None) == where, "launchd's agent never answered")
    before = json.loads(launcher.facts_of(home).read_text())["pid"]
    _upgrade(site, "1.0.0", "2.0.0")
    monkeypatch.setattr(launcher, "version", lambda: "2.0.0")
    said: list[str] = []
    assert launcher.reachable(said.append) == where, said
    after = _until(lambda: _facts(home, other_than=before), "the new agent never said which process it is")
    assert after["pid"] != before and after["version"] == "2.0.0", after
    assert where.exists(), "the old agent's exit took the new agent's socket away"
    assert _ask(where, b'{"version": "2.0.0"}\n') == {"ok": True, "version": "2.0.0"}


def _facts(home, other_than: int) -> dict | None:
    from routemark import launcher

    try:
        facts = json.loads(launcher.facts_of(home).read_text())
    except (OSError, ValueError):
        return None
    return facts if facts.get("pid") != other_than else None


# --- install and remove check what they did ----------------------------------------------------------


def _launchctl(short, bootstrap: int = 0, bootout: int = 0, registered: bool = False) -> Path:
    """A `launchctl` first on the PATH: notes each call and answers as told. `print` says whether it is loaded."""
    calls = short / "launchctl-calls"
    stand_in = short / "bin" / "launchctl"
    stand_in.write_text(
        "#!/bin/sh\n"
        f"echo \"$@\" >> {calls}\n"
        'case "$1" in\n'
        f"  print) exit {0 if registered else 113} ;;\n"
        f"  bootstrap) exit {bootstrap} ;;\n"
        f"  bootout) echo 'Boot-out failed: 5: Input/output error' >&2; exit {bootout} ;;\n"
        "esac\n")
    stand_in.chmod(0o755)
    return calls


def test_install_answered_no_does_not_report_success(short):
    from routemark import launcher

    _launchctl(short)
    done = routemark("launcher", "install", stdin="n\n")
    assert done.returncode != 0, f"install did nothing and reported success: {done.stdout + done.stderr}"
    assert "Nothing was installed" in done.stdout + done.stderr
    assert not launcher.plist_of(short / "s").exists()


def test_remove_answered_no_does_not_report_success(short):
    from routemark import launcher

    home = short / "s"
    calls = _launchctl(short, registered=True)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(home))
    done = routemark("launcher", "remove", stdin="n\n")
    assert done.returncode != 0, f"remove did nothing and reported success: {done.stdout + done.stderr}"
    assert "Nothing was removed" in done.stdout + done.stderr
    assert plist.exists()
    assert "bootout" not in (calls.read_text() if calls.exists() else "")


def test_remove_whose_bootout_failed_keeps_the_files_and_says_the_command(short):
    from routemark import launcher

    home = short / "s"
    _launchctl(short, bootout=5, registered=True)  # launchd still has it afterwards
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(home))
    launcher.log_of(home).parent.mkdir(parents=True)
    launcher.log_of(home).write_text("x\n")
    done = routemark("launcher", "remove", stdin="y\n")
    said = done.stdout + done.stderr
    assert done.returncode != 0, said
    assert "Removed" not in said, said
    assert plist.exists() and launcher.log_of(home).exists(), "remove deleted the files of an agent launchd still has"
    assert f"launchctl bootout gui/{os.getuid()}/{launcher.label(home)}" in said, said


@needs_launchd
def test_install_whose_launcher_never_answers_does_not_report_installed(short, monkeypatch):
    from routemark import launcher
    from routemark.errors import Problem

    calls = _launchctl(short)  # launchd takes the plist, and nothing ever answers on the socket
    monkeypatch.setattr(launcher, "REPLACED_WITHIN", 2)
    said: list[str] = []
    with pytest.raises(Problem) as raised:
        launcher.install(lambda _: "y", say=said.append)
    assert not any(line.startswith("Installed") for line in said), said
    assert "bootstrap" in calls.read_text()
    assert str(launcher.log_of(short / "s")) in raised.value.next_action, raised.value


@needs_launchd
def test_install_over_its_own_launcher_answering_this_version_changes_nothing_and_says_so(agent):
    from routemark import launcher

    _, home, _ = agent
    short = home.parent
    calls = _launchctl(short, registered=True)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(home))
    done = routemark("launcher", "install")
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    assert f"answering as Routemark {launcher.version()}" in said, said
    assert "bootstrap" not in (calls.read_text() if calls.exists() else ""), said


@needs_launchd
def test_install_over_a_registration_that_does_not_answer_asks_before_registering_it_again(short):
    from routemark import launcher

    home = short / "s"
    calls = _launchctl(short, registered=True)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(home))
    done = routemark("launcher", "install")  # standard input closed: no yes
    said = done.stdout + done.stderr
    assert done.returncode != 0, said
    assert "not answering" in said, said
    assert "Nothing was installed" in said, said
    assert not calls.exists() or "boot" not in calls.read_text(), calls.read_text()


@needs_launchd
def test_install_over_a_launcher_too_old_to_replace_itself_says_so_and_asks(pretend):
    """A launcher from before this change answers another version with a Problem and goes on running: the
    first upgrade past it is install's, on a yes."""
    from routemark import launcher

    first, _ = pretend("1.0.0")  # its registration is this Routemark's; what it runs says 1.0.0
    calls = _launchctl(first.home.parent, registered=True)
    plist = launcher.plist_of(first.home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(first.home))
    done = routemark("launcher", "install")  # standard input closed: no yes
    said = done.stdout + done.stderr
    assert done.returncode != 0, said
    assert f"not answering as Routemark {launcher.version()}" in said and "1.0.0" in said, said
    assert "Nothing was installed" in said, said
    assert not calls.exists() or "boot" not in calls.read_text(), calls.read_text()


@needs_launchd
def test_install_over_a_registration_for_another_python_shows_both_and_asks(short):
    """A stale registration (Routemark moved to another Python) stays install's job, with the user's yes."""
    from routemark import launcher

    home = short / "s"
    _launchctl(short, registered=True)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    stale = plistlib.loads(launcher.plist_text(home))
    stale["ProgramArguments"][0] = "/opt/elsewhere/bin/python3.11"
    plist.write_bytes(plistlib.dumps(stale))
    done = routemark("launcher", "install")
    said = done.stdout + done.stderr
    assert done.returncode != 0, said
    assert "/opt/elsewhere/bin/python3.11" in said and sys.executable in said, said
    assert plistlib.loads(plist.read_bytes()) == stale, "the registration was changed with nobody agreeing"


@needs_launchd
def test_install_over_a_registration_for_another_python_on_a_yes_registers_this_one(short, monkeypatch):
    from routemark import launcher
    from routemark.errors import Problem

    home = short / "s"
    calls = _launchctl(short)  # booted out at once; launchd takes the new plist; nothing answers
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    stale = plistlib.loads(launcher.plist_text(home))
    stale["ProgramArguments"][0] = "/opt/elsewhere/bin/python3.11"
    plist.write_bytes(plistlib.dumps(stale))
    monkeypatch.setattr(launcher, "REPLACED_WITHIN", 2)
    with pytest.raises(Problem):
        launcher.install(lambda _: "y", say=lambda _: None)
    made = calls.read_text().splitlines()
    assert [line.split()[0] for line in made if line.split()[0] != "print"] == ["bootout", "bootstrap"], made
    assert plist.read_bytes() == launcher.plist_text(home), "the new registration is not this Routemark's"


# --- a mismatch is said at report and skills install -------------------------------------------------


@pytest.mark.parametrize("command", [("report",), ("skills", "install")])
def test_a_launcher_of_another_version_is_said_at(pretend, command):
    first, _ = pretend("1.0.0")  # and the command that asks is this checkout's Routemark
    from routemark import launcher

    done = routemark(*command)
    said = done.stdout + done.stderr
    assert "launcher" in said and "1.0.0" in said and launcher.version() in said, said
    assert "routemark launcher install" in said, said
    # The sweep (2026-10-01): said once, as the user's launcher, and the command on a line of its own.
    assert f"Your launcher is running Routemark 1.0.0, and this command is Routemark {launcher.version()}." \
        in said, said
    assert "\n  routemark launcher install" in said and "Routemark's launcher: " not in said, said
    assert first.process.poll() is None


def test_nothing_is_said_of_a_launcher_of_this_version(agent):
    done = routemark("report")
    assert "launcher" not in done.stdout + done.stderr, done.stdout + done.stderr
