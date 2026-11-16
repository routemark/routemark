"""The review of track C, the round of 2026-10-08: `routemark checks` (SAFE-1, POL-5).

Each test asserts what is CORRECT, so it is red on the builder's commit (`05b9b225`) and green once the
thing is closed. None needs a sandbox, a harness or a provider; the state home is the pretend
machine's. Three things, all of which the builder's own report names as not done:

1. With a state home that cannot be written (inside a Controller's own sandbox on Linux or WSL2, where
   every writing command meets it: the Windows report's finding 3, ROU-97), the command ends in a bare
   Python error that does not even name the state home. Track F closes that for `delegate` in one
   shared place; this command's first write is not under it.
2. A `readable` line typed under `[checks]` grants nothing, and only `delegate` says so. This is the
   command a `readable` entry is tried with, before any delegation, so here nobody has been told.
3. A SIGTERM while a check runs (what a Controller's shell tool sends when its turn ends) leaves the
   whole directory behind, owned by no run, until somebody runs `routemark clean-up`.
"""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import cli, judge, project  # noqa: E402
from test_discover import machine  # noqa: E402,F401  (fixture)
from test_project import repo  # noqa: E402,F401  (fixture)

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)


def _checks(repo) -> list[str]:
    return ["checks", "--project", str(repo)]


def _flat(text: str) -> str:
    return " ".join(text.split())


# --- 1. a state home that cannot be written -----------------------------------------------------------


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes through a read-only directory: nothing is refused")
def test_a_state_home_that_cannot_be_written_is_said_in_plain_words_and_never_as_a_python_error(
        machine, repo, capsys):
    """ROU-97's case, met by the new command: the home is there and cannot be written from here."""
    routemark.set_checks(repo, ["true"])
    typed = _checks(repo)
    assert cli.main(typed) == 0, capsys.readouterr()  # a first use: the state home and its working area exist
    capsys.readouterr()
    home = machine / "state"
    work = home / "work"
    work.chmod(0o500)
    home.chmod(0o500)
    try:
        try:
            code = cli.main(typed)
        except OSError as error:
            pytest.fail(f"a bare {type(error).__name__} reached the user where one plain line belongs: {error}")
        said = capsys.readouterr()
    finally:
        home.chmod(0o700)
        work.chmod(0o700)
    assert code == 2, f"loud and retryable, so a Problem's exit code: {code}"
    assert str(home) in said.err or str(home.resolve()) in said.err, \
        f"the words do not name Routemark's home, which is what cannot be written: {said.err}"
    assert shlex.join(["routemark", *typed]) in said.err, f"the same command is not printed, filled in: {said.err}"
    assert "Traceback" not in said.err and list(work.iterdir()) == []


# --- 2. a `readable` line Routemark does not read -----------------------------------------------------


@pytest.mark.xfail(strict=True, reason=(
    "the round of 2026-10-08, track C's review, P3, parked (docs/parking-lot.md, 2026-10-08): "
    "`routemark checks` does not say that a `readable` list under [checks] grants nothing"))
def test_a_readable_list_typed_under_checks_is_said_by_the_command_a_readable_entry_is_tried_with(
        machine, repo, capsys, monkeypatch):
    """`delegate` says it (ROU-69: "under [checks], where Routemark does not read it, so it grants
    nothing"). A Controller that appends the line to the end of the file and runs this command to try it
    sees the check fail the same way, and nothing says the line was never read."""
    (repo / project.FILE).write_text(
        'containment = "sandboxed"\ndata_policy = "unrestricted"\n\n[checks]\ncommands = ["a-tool"]\n'
        f'{project.READABLE} = ["~/.local/bin"]\n')
    assert project.load(repo).readable_under_checks, "the file is not the case this test is about"
    # What is SAID needs no real sandbox: the sandbox and the check are stood in for.
    monkeypatch.setattr(judge, "_the_checks_sandbox", lambda held, own, readable: object())
    monkeypatch.setattr(judge, "_run_check", lambda command, export, say, fence=None: {
        "command": command, "exit_code": 127, "seconds": 0.0, "output": "/bin/sh: a-tool: command not found"})
    assert cli.main(_checks(repo)) == 1
    said = capsys.readouterr()
    everything = _flat(said.out + said.err)
    assert "check 1 (a-tool) exited 127" in everything, "the check was never said, so nothing was looked at"
    assert f"`{project.READABLE}` list under [checks]" in everything and "grants nothing" in everything, \
        f"nothing says the `{project.READABLE}` line under [checks] is not read: {everything}"


# --- 3. the signal a Controller's shell tool sends when its turn ends -----------------------------------


def _until(condition, what: str) -> None:
    ends = time.monotonic() + WITHIN
    while time.monotonic() < ends:
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError(what)


@pytest.mark.xfail(strict=True, reason=(
    "the round of 2026-10-08, track C's review, P3, parked (docs/parking-lot.md, 2026-10-08): "
    "a SIGTERM while a check runs leaves the command's directory for `routemark clean-up`"))
def test_a_sigterm_while_a_check_runs_still_takes_away_what_the_command_made(tmp_path):
    """Claude Code's Bash tool moves a command past its timeout to the background and ends it with
    SIGTERM when the turn ends (AGENTS.md). `judge` stopped that way leaves a working area its run owns;
    this command has no run, so what it leaves is owned by nothing."""
    pretend = Machine(tmp_path)
    project_dir = pretend.new_repo()
    assert routemark.add_project(pretend, project_dir).returncode == 0
    started, its_pid = pretend.tmp / "started", pretend.tmp / "the-pid-of-the-check"
    # `exec`, so the pid written is the pid of what is left running if nothing ends it.
    routemark.set_checks(project_dir, [f'echo $$ > "{its_pid}"; touch "{started}"; exec sleep 50'])
    settings = pretend.env()
    if os.environ.get("PYTHONPATH"):
        settings["PYTHONPATH"] = os.environ["PYTHONPATH"]  # as the driver carries it: this source
    work = pretend.state / "work"
    with open(pretend.tmp / "said", "w") as written:
        running = subprocess.Popen([sys.executable, "-m", "routemark", "checks", "--project", str(project_dir)],
                                   env=settings, cwd=pretend.tmp, stdin=subprocess.DEVNULL, stdout=written,
                                   stderr=subprocess.STDOUT)
    try:
        _until(lambda: started.exists() or running.poll() is not None, "the check never started")
        assert running.poll() is None, (pretend.tmp / "said").read_text()
        assert len(list(work.iterdir())) == 1, "nothing had been made, so nothing could be left"
        running.send_signal(signal.SIGTERM)
        running.wait(timeout=WITHIN)
    finally:
        if running.poll() is None:
            running.kill()
            running.wait(timeout=WITHIN)
        if its_pid.exists() and its_pid.read_text().strip().isdigit():
            try:
                os.kill(int(its_pid.read_text()), signal.SIGKILL)  # the check, if it was left running
            except OSError:
                pass
    assert sorted(path.name for path in work.iterdir()) == [], \
        "a SIGTERM while a check ran left what the command made, owned by no run"
