"""Track F of the round of 2026-10-08 (ROU-97, the Windows report's finding 3): one plain line when the
state home cannot be written.

Under Codex on Linux, and so on WSL2, the Controller's own sandbox makes the user's home read-only,
Routemark's state home with it. The first `routemark delegate` there died with a Python traceback ending
`OSError: [Errno 30] Read-only file system: '/home/someone/.routemark/runs/20261006T133247-e97a87'`, and
nothing was recorded (`docs/reviews/windows-wsl2/REPORT.md`, Walk 4). The founder, 2026-10-06: "into the
next round on `main`, with finding 4".

A home that is there and marked opens without a write, so the first thing a run writes is its own
directory. Where that is made (`state.new_run`, for a delegation and for work the Controller records
itself) the operating system's refusal is now a Problem in plain words: the home's path and the system's
own words, then what to do, with the command as it was typed. It names no sandbox as the cause, which
Routemark cannot know (FIX-2). Not a stop: nothing is kept, and the same command works where the home
can be written.

The home is made read-only here by taking every write permission off it, which a user who is not root is
held to (`scripts/suite_linux.sh` runs the suite as one), and the modes are put back so the temporary
directory can be removed.
"""

from __future__ import annotations

import contextlib
import re
import shlex
import stat
import sys
from pathlib import Path

import pytest

from routemark import state

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


@contextlib.contextmanager
def read_only(directory: Path):
    """Everything in `directory` with no write permission for anybody, as a sandbox that makes it read-only
    leaves it to the commands inside; put back afterwards."""
    modes = {path: stat.S_IMODE(path.lstat().st_mode)
             for path in (directory, *directory.rglob("*")) if not path.is_symlink()}
    try:
        for path, mode in modes.items():
            path.chmod(mode & ~0o222)
        yield
    finally:
        for path, mode in modes.items():
            path.chmod(mode)


def _a_project_and_a_home(machine):
    """A project, and a state home that is there and marked: made by Routemark, by an earlier run."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, _ = routemark.direct_begin(machine, repo)
    assert done.returncode == 0, done.stderr
    return repo


def _kept(machine) -> list[str]:
    return sorted(str(path.relative_to(machine.state)) for path in machine.state.rglob("*"))


def _said_plainly(machine, done) -> str:
    """The two lines of the Problem, and nothing of Python's."""
    assert routemark.problem(done), f"exit={done.returncode}\n{done.stdout}\n{done.stderr}"
    assert "Traceback" not in done.stderr + done.stdout and "Error" not in done.stderr, done.stderr
    first, second = done.stderr.splitlines()
    assert first == (f"Routemark's home at {machine.state} cannot be written from here (the operating system "
                     "said: Permission denied). Nothing was started and nothing was recorded."), first
    assert second.startswith("If the Controller ran this command inside its own sandbox, which can make "
                             "Routemark's home read-only, run it outside that sandbox: `routemark "), second
    assert second.endswith("`. Otherwise fix what the operating system said, and run it again."), second
    return second


def test_delegate_says_one_plain_problem_and_the_same_command_then_works_where_the_home_can_be_written(machine):
    repo = _a_project_and_a_home(machine)
    before = _kept(machine)
    with read_only(machine.state):
        done = routemark.delegate_said(machine, repo)
        second = _said_plainly(machine, done)
        assert _kept(machine) == before, "something was kept in a home that could not be written"
    assert machine.harness_log() == "", "the harness was started"
    assert done.stdout == "", done.stdout

    # The command it printed is the command as it was typed, and runs as printed.
    (again,) = re.findall(r"run it outside that sandbox: `(routemark [^`]*)`\. Otherwise", second)
    typed = ["routemark", *routemark._delegate_args(machine, repo, json_output=False)]
    assert shlex.split(again) == typed, again
    worked = routemark._run(machine, *shlex.split(again)[1:])
    assert worked.returncode == 0, worked.stdout + worked.stderr
    assert len(_kept(machine)) > len(before)


def test_work_the_controller_records_itself_says_the_same_plain_problem(machine):
    """`direct begin` opens a run where `delegate` does, so the one place says it for both."""
    repo = _a_project_and_a_home(machine)
    before = _kept(machine)
    with read_only(machine.state):
        done, _ = routemark.direct_begin(machine, repo)
        second = _said_plainly(machine, done)
        assert _kept(machine) == before
    assert done.stdout == "", done.stdout
    assert f"sandbox: `routemark direct begin --project {shlex.quote(str(repo))} --json`. Otherwise" in second, second


def test_what_stands_for_a_command_that_is_not_printed_as_typed_ends_its_sentence(machine):
    """A word typed in the shape of a credential is never printed back, so the command is shown with it
    removed and said not to be what was typed: a clause of its own, with "outside that sandbox" said before
    it and nothing left trailing after it."""
    repo = _a_project_and_a_home(machine)
    with read_only(machine.state):
        done = routemark.delegate_said(machine, repo, provider=KEY)
    assert routemark.problem(done) and "Traceback" not in done.stderr and KEY not in done.stderr, done.stderr
    second = done.stderr.splitlines()[1]
    assert "run it outside that sandbox: `routemark delegate " in second, second
    assert second.endswith("shaped like a credential). Otherwise fix what the operating system said, and run "
                           "it again."), second


def test_a_home_with_no_run_in_it_yet_says_the_same(machine):
    """Marked, and with no run in it yet: the first thing missing is the folder the runs are kept in, and
    it is the same line."""
    repo = _a_project_and_a_home(machine)
    for path in sorted((machine.state / "runs").rglob("*"), reverse=True):
        path.rmdir() if path.is_dir() else path.unlink()
    (machine.state / "runs").rmdir()
    with read_only(machine.state):
        _said_plainly(machine, routemark.delegate_said(machine, repo))
    assert not (machine.state / "runs").exists()


def test_a_run_id_already_taken_is_not_said_as_a_home_that_cannot_be_written(tmp_path, monkeypatch):
    """A directory already there is not the home refusing a write: it stays the error it is, and the user
    is not sent to look for a sandbox."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    home = state.open_home()
    run_id, record_dir = state.new_run(home)
    assert record_dir == home / "runs" / run_id and record_dir.is_dir()
    monkeypatch.setattr(state, "new_run_id", lambda: run_id)
    with pytest.raises(FileExistsError):
        state.new_run(home)
