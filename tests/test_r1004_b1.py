"""Track B1 of the round of 2026-10-04: the lines left that said "delegate again", and `judge` on a run that is over.

The founder's rule for printed lines (2026-10-01): the user never has to work out a command;
Routemark prints the exact one, filled in. A stop leaves a place for the command that met it
(`errors.the_same_command`), and the one place a stop is put into words (`cli._as_said`) fills it with
the command as typed. Words a run KEEPS (its record, what the launcher's child says into `said`) read
"the same `routemark delegate` command again" there. The marker goes in only where the same command is
certainly the right next one.

And his decision 7 of 2026-10-03: `routemark judge --run ID` on a run that merged, or was abandoned,
says so from the record, as `routemark stop` does, instead of a raw errno line about a copy that is gone.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import asks, cli, copy, delegate, judge, launcher, progress, sandbox, state, stop
from routemark.errors import Problem
from test_launcher import short  # noqa: F401  (fixture)
from test_x_exact_commands import _as_run, _delegate, _only_record, spaced  # noqa: F401  (fixture)

KEPT = "the same `routemark delegate` command again"
RUN = "20261004T000000-b1b1b1"


def _said(stop_: Problem, typed: list[str]) -> str:
    """A stop as `main` says it, for the command `typed`."""
    return cli._as_said(stop_, cli._the_command_again(typed))


# --- 1.1 a task that is not UTF-8 text: the same command works once the file is rewritten ----------


def test_a_task_that_is_not_utf8_prints_the_same_command(spaced, capsys):
    repo, task = spaced
    task.write_bytes(b"\xff\xfe\x00W\x00r\x00i\x00t\x00e")
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    # The final pass (F1, item 5): the command names the file that was typed, so the task goes back into it.
    assert (f"Rewrite the task in that file as plain UTF-8 text, in your own words, then run {_as_run(typed)}; "
            "to write it in a new file instead, give `--task` that file's path.") in said, said


# --- 1.3 the launcher's child: its words are kept, so they name the delegate command in words -----


def _a_prepared_run(short, copy_at: Path, launch: dict) -> Path:
    home = state.open_home()
    record_dir = home / "runs" / RUN
    record_dir.mkdir(parents=True)
    (record_dir / "run.json").write_text(json.dumps({
        "run": RUN, "project": str(short), "harness": "opencode", "copy_of": RUN,
        "copy": str(copy_at), "start_commit": "0" * 40}))
    (record_dir / launcher.LAUNCH).write_text(json.dumps(launch))
    return record_dir


@pytest.mark.parametrize("case", ["copy elsewhere", "sandbox elsewhere", "no harness"])
def test_the_launchers_child_keeps_the_delegate_command_in_words_after_an_abandon(short, case):
    sits = judge.where_a_chains_copy_sits(RUN)
    copy_at = short / "elsewhere" if case == "copy elsewhere" else sits
    launch = {"executable": "/bin/sh", "fenced": case == "sandbox elsewhere"}
    if case == "no harness":
        launch["executable"] = str(short / "no such harness")
    record_dir = _a_prepared_run(short, copy_at, launch)
    with pytest.raises(Problem):
        delegate.carry_out_for_the_launcher(RUN, {"arguments": [], "stdin": None}, [])
    then = f"Abandon it (`routemark abandon --run {RUN}`) and run {KEPT}."
    said = (record_dir / delegate.SAID).read_text()
    kept = json.loads((record_dir / "run.json").read_text())["before_the_harness"]
    for words in (said, kept):
        assert then in words, words
        assert "\x00" not in words, words


# --- 1.4 a copy that still leads back: only `delegate` makes a copy --------------------------------


def test_a_copy_that_still_leads_back_prints_the_same_command_and_keeps_it_in_words(spaced, short, capsys,
                                                                                   monkeypatch):
    repo, task = spaced
    real = copy._run

    def a_remote_left(args, **kwargs):
        if args[:2] == ["remote", "remove"]:
            return subprocess.CompletedProcess(args, 0, b"", b"")
        return real(args, **kwargs)

    monkeypatch.setattr(copy, "_run", a_remote_left)
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert f"This is a fault in Routemark. Report it, and run {_as_run(typed)}." in said, said
    kept = _only_record(short)["before_the_harness"]
    assert f"Report it, and run {KEPT}." in kept and "\x00" not in kept, kept


# --- 1.5 the others of the same shape, where the same command is certainly right -------------------


def test_a_sandbox_that_could_not_be_set_up_prints_the_same_command(short, monkeypatch):
    def full(*_args, **_kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(sandbox, "prepare", full)
    state.open_home()
    record_dir = state.open_home() / "runs" / RUN
    record_dir.mkdir(parents=True)
    with pytest.raises(Problem) as raised:
        delegate._fenced_in(RUN, True, record_dir, {"executable": "/bin/sh"}, {}, judge)
    typed = ["delegate", "--project", str(short / "my project"), "--task", str(short / "my task.txt")]
    said = _said(raised.value, typed)
    assert f"home) and run {_as_run(typed)}." in said, said


@pytest.mark.parametrize("session", [None, "ses_carried_on"])
def test_a_harness_command_that_does_not_start_with_the_harness_prints_the_same_command_on_a_fresh_copy(
        short, session):
    """Only where this attempt holds no chain's session: one that does was written onto the run it
    carries on (`resumed_as`), and the same `--after` command would then meet that run's own stop."""
    record_dir = short / "record"
    record_dir.mkdir()
    with pytest.raises(Problem) as raised:
        delegate._prepare_for_the_launcher(record_dir, {"executable": "/bin/sh"}, ["/bin/zsh"], session, None)
    typed = ["delegate", "--project", str(short / "my project"), "--task", str(short / "my task.txt")]
    said = _said(raised.value, typed)
    if session is None:
        assert f"Run {_as_run(typed)}; if it happens again, say which harness it was." in said, said
    else:
        assert "Delegate again; if it happens again, say which harness it was." in said, said
        assert "routemark delegate" not in said, said


def test_a_delegate_process_gone_without_an_end_prints_the_same_command_after_the_abandon(short, monkeypatch):
    record_dir = short / "record"
    record_dir.mkdir()
    (record_dir / "run.json").write_text(json.dumps({"run": RUN, "delegate_process": {"pid": 1, "since": "x"}}))
    monkeypatch.setattr(progress, "_is_alive", lambda process: False)
    with pytest.raises(Problem) as raised:
        delegate._wait_for_the_launched_run(RUN, record_dir, lambda line: None)
    typed = ["delegate", "--project", str(short / "my project"), "--task", str(short / "my task.txt")]
    said = _said(raised.value, typed)
    assert f"`routemark abandon --run {RUN}` and run {_as_run(typed)}." in said, said


def test_a_stop_by_hand_that_did_no_work_prints_the_same_command_after_the_abandon(short):
    account = {"run": RUN, "project": "/a/project", "harness": "opencode",
               "interrupted": {"at": "2026-10-04T00:00:00+00:00", "by": "SIGINT"}}
    typed = ["delegate", "--project", str(short / "my project"), "--task", str(short / "my task.txt")]
    said = _said(Problem(*delegate._what_a_stop_by_hand_says(account)), typed)
    assert f"It did no work, so `routemark abandon --run {RUN}` and run {_as_run(typed)}." in said, said


@pytest.mark.parametrize("session", [None, "ses_carried_on"])
def test_an_ask_folder_that_could_not_be_made_prints_the_same_command_on_a_fresh_copy(short, monkeypatch,
                                                                                     session):
    def full(_run_id, _account):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(asks, "made_for", full)
    account = {"run": RUN, "harness": "opencode", "provider": "p", "model": "m"}
    with pytest.raises(Problem) as raised:
        delegate._carry_out(account, short, {"copy": short}, ["/bin/sh"], None, None, session, lambda line: None)
    typed = ["delegate", "--project", str(short / "my project"), "--task", str(short / "my task.txt")]
    said = _said(raised.value, typed)
    if session is None:
        assert f"home) and run {_as_run(typed)}." in said, said
    else:
        assert "home) and delegate the task again." in said, said
        assert "routemark delegate" not in said, said


# --- 2. `judge` on a run that is over --------------------------------------------------------------


def _a_run_that_is_over(tmp_path, how: str):
    from test_pw_p_printed import Machine, routemark

    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name="my project")
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    run = account["run"]
    if how == "merged":
        done, found = routemark.judge(machine, run)
        done = routemark._run(machine, "merge", "--run", run, "--verdict", "pass",
                              "--harness", "claude-code", "--model", "m", "--tree", found["tree"])
    else:
        done = routemark._run(machine, "abandon", "--run", run)
    assert done.returncode == 0, done.stdout + done.stderr
    return machine, routemark, run


@pytest.mark.parametrize("how", ["merged", "abandoned"])
def test_judge_on_a_run_that_is_over_says_so_from_the_record_and_offers_no_command(tmp_path, how):
    machine, routemark, run = _a_run_that_is_over(tmp_path, how)
    record = json.loads((machine.state / "runs" / run / "run.json").read_text())
    done = routemark._run(machine, "judge", "--run", run)
    assert done.returncode == 2, done.stdout + done.stderr
    if how == "merged":
        assert f"Run {run} merged already, as {record['merge']['commit']}, so nothing more is needed." \
            in done.stderr, done.stderr
    else:
        assert f"Run {run} was abandoned at {record['abandoned']['at']}, so nothing more is needed." \
            in done.stderr, done.stderr
    assert "Errno" not in done.stderr and "judge it again" not in done.stderr, done.stderr
    assert "routemark " not in done.stderr, done.stderr  # no command offered
    assert stop.over_already(run, record) in done.stderr, done.stderr


def test_stop_and_judge_read_a_run_that_is_over_with_one_function():
    """One reading of the record, not two: `stop`'s next step on a merged run is `over_already`'s sentence."""
    account = {"merge": {"commit": "c0ffee"}}
    assert stop._next_after_a_run_that_is_over(RUN, account) == stop.over_already(RUN, account)
    assert stop.over_already(RUN, {"session": "ses_1"}) is None
