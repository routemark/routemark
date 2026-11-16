"""Track B2 of the round of 2026-10-04: the "delegate again" lines left in the launcher, and the skills note.

The founder's decision 7 of 2026-10-03, A, and his rule for printed lines (2026-10-01): the user never
has to work out a command; Routemark prints the exact one, filled in. Each launcher test runs to the
stop and reads the whole sentence the asking command prints, with a `--project` path that has a space:
"delegate again" is the `routemark delegate` command as typed, put in by `cli._as_said`, and an
abandon the asking side already prints is never said twice.

The launcher's replies cross a socket. Here the agent's own `_answer` stands at the other end of it,
in this process, and what it answers is sent through JSON both ways as the socket sends it. The
marker for the same command must never reach the agent's log or a run's record unfilled.
"""

from __future__ import annotations

import io
import json
import os
import shlex
import socket
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from routemark import cli, judge, launcher, state
from routemark.errors import Problem
from test_launcher import short  # noqa: F401  (fixture)
from test_x_exact_commands import _as_run, _delegate, _only_record, spaced  # noqa: F401  (fixture)

KEPT = "the same `routemark delegate` command again"
A_RUN = "20261004T000000-b2b2b2"


def _the_agent_in_this_process(monkeypatch, before=lambda request: None, patches=()):
    """The launcher's agent answering `delegate` from this process; what it logs, in a list."""
    logged: list[str] = []
    monkeypatch.setattr(launcher, "reachable", lambda say=print: Path("/nonexistent/launcher.sock"))
    monkeypatch.setattr(launcher, "_log", logged.append)

    def exchange(where, request, within=60):
        request = json.loads(json.dumps(request))
        before(request)
        with pytest.MonkeyPatch.context() as during:
            for target, name, value in patches:
                during.setattr(target, name, value)
            reply = launcher._answer(json.dumps(request).encode())
        return json.loads(json.dumps(reply))

    monkeypatch.setattr(launcher, "_exchange", exchange)
    return logged


def _nothing_unfilled(logged, short):
    assert not any("\x00" in line for line in logged), logged
    kept = _only_record(short)["before_the_harness"]
    assert "\x00" not in kept and KEPT in kept, kept


def _abandon_said_once(said: str, run_id: str) -> None:
    assert said.count(f"routemark abandon --run {run_id}") == 1, said


# --- 1. the agent's replies to a `run` request ----------------------------------------------------


def test_a_request_not_in_a_form_the_launcher_reads_prints_the_delegate_command(spaced, short, capsys,
                                                                               monkeypatch):
    repo, task = spaced

    def misshapen(request):
        if "run" in request:
            request["arguments"] = "not a list"

    logged = _the_agent_in_this_process(monkeypatch, before=misshapen)
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    run_id = _only_record(short)["run"]
    assert "in a form this launcher reads" in said, said
    assert f"`routemark abandon --run {run_id}` reclaims the prepared run. Then, run {_as_run(typed)}." in said, said
    _abandon_said_once(said, run_id)
    _nothing_unfilled(logged, short)


def test_a_record_the_launcher_cannot_read_prints_the_delegate_command(spaced, short, capsys, monkeypatch):
    repo, task = spaced

    def unreadable(request):
        if "run" in request:
            (judge.where_a_run_is_kept(request["run"]) / launcher.LAUNCH).write_text("[]\n")

    logged = _the_agent_in_this_process(monkeypatch, before=unreadable)
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    run_id = _only_record(short)["run"]
    assert "record cannot be read" in said, said
    assert f"`routemark abandon --run {run_id}` reclaims the prepared run. Then, run {_as_run(typed)}." in said, said
    _abandon_said_once(said, run_id)
    _nothing_unfilled(logged, short)


def test_a_delegate_the_launcher_could_not_start_prints_the_abandon_the_log_and_the_delegate_command_once_each(
        spaced, short, capsys, monkeypatch):
    repo, task = spaced

    def cannot_start(*_args, **_kwargs):
        raise OSError(2, "No such file or directory")

    logged = _the_agent_in_this_process(monkeypatch, patches=[(launcher, "subprocess", _starting_with(cannot_start))])
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    run_id = _only_record(short)["run"]
    log = launcher.log_of(state.home())
    assert " " in str(log), log
    assert (f"`routemark abandon --run {run_id}` reclaims the prepared run. Then, to read the launcher's log, "
            f"run:\n  tail -n 50 {shlex.quote(str(log))}\nThen run {_as_run(typed)}.") in said, said
    _abandon_said_once(said, run_id)
    assert "See the launcher's log" not in said, said
    _nothing_unfilled(logged, short)


def _starting_with(popen):
    """The launcher's own `subprocess`, with its `Popen` replaced: nothing else in this process is touched."""
    return SimpleNamespace(Popen=popen, PIPE=subprocess.PIPE)


class _AChildGivenNothing:
    """A stand-in for the delegate's process: started, and handed nothing."""

    pid = os.getpid()

    def __init__(self, *_args, **_kwargs):
        self.stdin = io.BytesIO()

    def wait(self):
        return 0


@pytest.mark.parametrize("as_json", [False, True])
def test_a_record_the_launcher_could_not_write_prints_the_delegate_command_and_the_abandon_once(
        spaced, short, capsys, monkeypatch, as_json):
    repo, task = spaced

    def cannot_write(*_args, **_kwargs):
        raise OSError(28, "No space left on device")

    logged = _the_agent_in_this_process(monkeypatch, patches=[(launcher, "subprocess", _starting_with(_AChildGivenNothing)),
                                                              (judge, "_write", cannot_write)])
    typed = _delegate(repo, task, *(["--json"] if as_json else []))
    assert cli.main(typed) == 2
    printed = capsys.readouterr()
    run_id = _only_record(short)["run"]
    assert "could not be written" in printed.err, printed.err
    assert f"`routemark abandon --run {run_id}` reclaims the prepared run. Then, run {_as_run(typed)}." in printed.err
    _abandon_said_once(printed.err, run_id)
    assert "\x00" not in printed.out and "\x00" not in printed.err
    _nothing_unfilled(logged, short)


# --- 2. the agent's reply to a `check` request, and the asking side of a check -------------------


def _put_into_words(problem: Problem, typed) -> str:
    return cli._as_said(problem, cli._the_command_again(typed))


def _a_run_laid_out_without_a_sandbox() -> None:
    where = state.open_home() / "runs" / A_RUN
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps({"run": A_RUN}))


def test_a_run_with_no_sandbox_laid_out_to_check_prints_the_delegate_command(spaced, monkeypatch):
    repo, task = spaced
    _a_run_laid_out_without_a_sandbox()
    logged: list[str] = []
    monkeypatch.setattr(launcher, "_log", logged.append)
    reply = json.loads(json.dumps(launcher._check({"check": A_RUN, "chain": A_RUN})))
    monkeypatch.setattr(launcher, "_exchange", lambda where, request, within=60: reply)
    with pytest.raises(Problem) as raised:
        launcher.check(Path("/nonexistent/launcher.sock"), A_RUN, A_RUN)
    typed = _delegate(repo, task)
    said = _put_into_words(raised.value, typed)
    assert "has no sandbox laid out to check" in said, said
    assert f"\nRun {_as_run(typed)}." in said, said
    assert not any("\x00" in line for line in logged), logged


def test_a_launcher_that_did_not_answer_while_it_checked_prints_the_delegate_command(spaced, monkeypatch):
    repo, task = spaced

    def silent(where, request, within=60):
        raise socket.timeout("timed out")

    monkeypatch.setattr(launcher, "_exchange", silent)
    with pytest.raises(Problem) as raised:
        launcher.check(Path("/nonexistent/launcher.sock"), A_RUN, A_RUN)
    typed = _delegate(repo, task)
    said = _put_into_words(raised.value, typed)
    assert (f"Run {_as_run(typed)}. If it happens again, restart the launcher: `routemark launcher remove`, "
            "then `routemark launcher install`.") in said, said


def test_a_check_answer_that_names_no_next_step_prints_the_delegate_command(spaced, monkeypatch):
    repo, task = spaced
    monkeypatch.setattr(launcher, "_exchange",
                        lambda where, request, within=60: {"ok": False, "version": launcher.version()})
    with pytest.raises(Problem) as raised:
        launcher.check(Path("/nonexistent/launcher.sock"), A_RUN, A_RUN)
    typed = _delegate(repo, task)
    said = _put_into_words(raised.value, typed)
    assert said.endswith(f"\nRun {_as_run(typed)}."), said


# --- 3. the asking side of a `run` request: the launcher did not answer ---------------------------


def test_a_launcher_that_did_not_answer_about_a_run_prints_the_delegate_command_after_the_abandon(
        spaced, short, capsys, monkeypatch):
    repo, task = spaced
    monkeypatch.setattr(launcher, "reachable", lambda say=print: Path("/nonexistent/launcher.sock"))

    def silent(where, request, within=60):
        raise socket.timeout("timed out")

    monkeypatch.setattr(launcher, "_exchange", silent)
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    run_id = _only_record(short)["run"]
    # The final pass (F1, item 2): a run that did work is judged, never abandoned first.
    assert (f"See `routemark progress --run {run_id}`. If it is still running, `routemark wait --run {run_id}` "
            f"waits for it. If it is not running and did work, run `routemark judge --run {run_id}`. If it is not "
            f"running and did no work, run `routemark abandon --run {run_id}`, then {_as_run(typed)}. "
            "`routemark launcher remove` then `routemark launcher install` restarts the launcher.") in said, said
    kept = _only_record(short)["before_the_harness"]
    assert "\x00" not in kept and KEPT in kept, kept


# --- 4. `routemark skills install`: a link already at a skill's name ------------------------------


@pytest.fixture
def spaced_controller(tmp_path, monkeypatch):
    """Claude Code's skills folder under a home whose path has a space, the command line run in this process."""
    home = tmp_path / "my home"
    (home / ".claude").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: False)
    return home / ".claude" / "skills"


def test_a_link_that_is_not_routemarks_prints_how_to_move_it_aside_and_never_skills_remove(
        spaced_controller, tmp_path, capsys):
    spaced_controller.mkdir()
    somewhere = tmp_path / "somebody else's routemark"
    somewhere.mkdir()
    link = spaced_controller / "routemark"
    link.symlink_to(somewhere)
    assert cli.main(["skills", "install", "--yes"]) == 0
    said = capsys.readouterr().out
    (line,) = [one for one in said.splitlines() if f"left alone: {link}" in one]
    assert "it was left exactly as it is" in line, line
    assert f'`mv -n {shlex.quote(str(link))} "$SOMEWHERE_ELSE"`' in line, line
    assert "`routemark skills install`" in line, line
    assert "skills remove" not in line, line
    assert link.is_symlink() and link.readlink() == somewhere


def test_skills_remove_offers_no_command_for_a_link_that_has_nothing_to_do_with_routemark(
        spaced_controller, tmp_path, capsys):
    """`remove` lists every link in the folder that is not Routemark's: the user's own skills among them."""
    spaced_controller.mkdir()
    somewhere = tmp_path / "my own skill"
    somewhere.mkdir()
    link = spaced_controller / "my-own-skill"
    link.symlink_to(somewhere)
    assert cli.main(["skills", "remove", "--yes"]) == 0
    said = capsys.readouterr().out
    (line,) = [one for one in said.splitlines() if f"left alone: {link}" in one]
    assert "it was left exactly as it is" in line, line
    assert "mv -n" not in line and "Routemark's link there instead" not in line, line
    assert link.is_symlink() and link.readlink() == somewhere


def test_a_link_of_routemarks_to_its_other_folder_prints_remove_then_install(spaced_controller, capsys):
    from routemark import skills

    state.open_home()
    mine = skills.own_dir() / "routemark"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("---\nname: routemark\ndescription: mine\n---\n")
    spaced_controller.mkdir()
    link = spaced_controller / "routemark"
    link.symlink_to(mine)
    assert cli.main(["skills", "install", "--yes"]) == 0
    said = capsys.readouterr().out
    (line,) = [one for one in said.splitlines() if f"left alone: {link}" in one]
    assert "a link Routemark made" in line, line
    assert "run `routemark skills remove`, then `routemark skills install`" in line, line
    assert "mv -n" not in line, line
