"""The final pass of the round of 2026-10-04, F1: one record fix and the cheap findings of the reviews.

1. A stale record is never written over a launched run's record. `delegate._ended_before_the_harness`
   decides on the record AS IT IS ON DISK: a run whose record has ended, has an exit code or did work
   keeps its own ending (`diagnose.did_work`, the one answer); a record whose delegate process the one
   liveness rule (`progress._is_alive`) does not say is gone belongs to that process; and a record that
   is ended is written from disk with the two facts added, so nothing another process wrote is lost.
3. `routemark wait` on a run that merged or was abandoned says the one sentence `stop.over_already`
   gives, judges nothing and offers no command.
4. `routemark merge`'s last line names the project with `git -C`, so it works from any directory.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import socket
import subprocess
from pathlib import Path

import pytest

from routemark import cli, delegate, diagnose, judge, launcher, progress, stop
from routemark.errors import Problem
from test_launcher import short  # noqa: F401  (fixture)
from test_progress import only_where_processes_can_be_looked_at
from test_r1004_b1 import _a_run_that_is_over
from test_x_exact_commands import _delegate, _only_record, spaced  # noqa: F401  (fixture)

RUN = "20261004T000000-f1f1f1"
THE_LAUNCHER = {"pid": 4242, "since": "Sun Oct  4 00:00:00 2026", "version": "0.1.0b16"}


def _a_process_that_is_gone() -> dict:
    """A process that ran and was reaped: the one liveness rule reads it as gone."""
    done = subprocess.Popen(["/usr/bin/true"])
    done.wait()
    return {"pid": done.pid, "since": "Sun Oct  4 00:00:00 2026", "token": "0" * 32}


def _a_record_on_disk(where: Path, account: dict) -> Path:
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps(account, indent=2) + "\n")
    return where / "run.json"


def _the_asking_commands_copy() -> dict:
    """What the asking command wrote before it asked the launcher, and still holds in memory."""
    return {"run": RUN, "project": "/a/project", "harness": "opencode", "copy_of": RUN,
            "started": "2026-10-04T00:00:00+00:00", "delegate_process": progress.this_process()}


# --- 1. on the function -----------------------------------------------------------------------------


def test_a_record_on_disk_with_an_exit_code_and_work_is_left_exactly_as_it_is(short):
    on_disk = {**_the_asking_commands_copy(), "delegate_process": _a_process_that_is_gone(),
               "launcher": THE_LAUNCHER, "exit_code": 0, "session": "ses_the_harnesss",
               "usage": {"input": 10, "output": 2, "steps": 1}}
    record = _a_record_on_disk(short / "record", on_disk)
    before = record.read_bytes()
    ended = delegate._ended_before_the_harness(_the_asking_commands_copy(), short / "record",
                                               Problem("The delegate process ended.", "See progress."))
    assert ended is False
    assert record.read_bytes() == before, "the stale copy was written over the harness's facts"
    assert diagnose.did_work(json.loads(record.read_text()))


def test_a_record_on_disk_that_did_work_and_has_no_exit_code_yet_is_left_exactly_as_it_is(short):
    """The Codex round, 2026-10-04: with an exit code on the record above, the `did_work` arm could be
    taken out and that test still passed. A child that died while the harness was working leaves work
    and no exit code: the session alone is what says the run did work."""
    on_disk = {**_the_asking_commands_copy(), "delegate_process": _a_process_that_is_gone(),
               "launcher": THE_LAUNCHER, "session": "ses_the_harnesss"}
    record = _a_record_on_disk(short / "record", on_disk)
    before = record.read_bytes()
    ended = delegate._ended_before_the_harness(_the_asking_commands_copy(), short / "record",
                                               Problem("The delegate process ended.", "See progress."))
    assert ended is False
    assert record.read_bytes() == before, "a run that did work was ended as one that never reached the harness"


def test_a_launched_record_whose_process_is_gone_is_ended_and_keeps_what_the_launcher_wrote(short):
    gone = _a_process_that_is_gone()
    assert progress._is_alive(gone) is False
    record = _a_record_on_disk(short / "record", {**_the_asking_commands_copy(), "delegate_process": gone,
                                                 "launcher": THE_LAUNCHER})
    ended = delegate._ended_before_the_harness(_the_asking_commands_copy(), short / "record",
                                               Problem("The launcher did not answer.", "See progress."))
    assert ended is True
    kept = json.loads(record.read_text())
    assert kept["ended"] and kept["before_the_harness"] == "The launcher did not answer. See progress.", kept
    assert kept["delegate_process"] == gone, "the launcher's delegate process was lost"
    assert kept["launcher"] == THE_LAUNCHER, "the launcher's facts were lost"


@pytest.mark.parametrize("alive", [True, None], ids=["alive", "cannot tell"])
def test_a_launched_record_whose_process_is_not_said_to_be_gone_is_left_to_that_process(short, monkeypatch,
                                                                                       alive):
    record = _a_record_on_disk(short / "record", {**_the_asking_commands_copy(),
                                                 "delegate_process": _a_process_that_is_gone(),
                                                 "launcher": THE_LAUNCHER})
    before = record.read_bytes()
    monkeypatch.setattr(progress, "_is_alive", lambda process: alive)
    ended = delegate._ended_before_the_harness(_the_asking_commands_copy(), short / "record",
                                               Problem("The launcher did not answer.", "See progress."))
    assert ended is False
    assert record.read_bytes() == before, "a record a live delegate owns was ended under it"


def test_a_record_that_names_this_very_process_is_still_ended_by_it(short):
    """The ordinary path: the record names the command that is ending it, which owns it."""
    record = _a_record_on_disk(short / "record", _the_asking_commands_copy())
    assert delegate._ended_before_the_harness(_the_asking_commands_copy(), short / "record",
                                              Problem("Could not make the copy.", "Run it again.")) is True
    assert json.loads(record.read_text())["ended"]


def test_a_record_ended_here_keeps_what_only_the_asking_command_knew_and_the_disk_wins_the_rest(short):
    """F1's review, finding 4: between the harness being found and the next write, the Routemark version
    is in the asking command's memory alone. Ended here, the record keeps it, as it did before F1; and
    where the disk and the memory both hold a fact, the disk's is the one kept."""
    record = _a_record_on_disk(short / "record", {**_the_asking_commands_copy(), "harness": "what the disk says"})
    assert delegate._ended_before_the_harness(
        {**_the_asking_commands_copy(), "version": "0.1.0b16", "harness": "what the memory says"},
        short / "record", Problem("Could not make the copy.", "Run it again.")) is True
    kept = json.loads(record.read_text())
    assert kept["version"] == "0.1.0b16"
    assert kept["harness"] == "what the disk says"
    assert kept["ended"] and kept["before_the_harness"]


# --- 1. through `delegate`, with a stand-in for the launcher's agent ------------------------------


def _a_launcher_that(monkeypatch, writes: dict, then):
    """The launcher's agent: it writes `writes` onto the run's record, as `launcher._start` does, then `then`."""
    monkeypatch.setattr(launcher, "reachable", lambda say=print: Path("/nonexistent/launcher.sock"))

    def exchange(where, request, within=60):
        kept = judge.where_a_run_is_kept(request["run"])
        account = json.loads((kept / "run.json").read_text())
        account.update(writes)
        judge._write(kept, account)
        return then()

    monkeypatch.setattr(launcher, "_exchange", exchange)


def _the_reply_is_lost():
    raise socket.timeout("timed out")


def test_a_child_that_died_after_the_harness_ran_keeps_the_harnesss_facts(spaced, short, capsys, monkeypatch):
    repo, task = spaced
    gone = _a_process_that_is_gone()
    _a_launcher_that(monkeypatch, {"delegate_process": gone, "launcher": THE_LAUNCHER, "exit_code": 0,
                                   "session": "ses_the_harnesss", "usage": {"input": 10, "output": 2, "steps": 1}},
                     lambda: {"ok": True, "version": launcher.version(), "launcher": THE_LAUNCHER["pid"],
                              "pid": gone["pid"], "since": gone["since"], "token": gone["token"]})
    assert cli.main(_delegate(repo, task)) == 2
    said = capsys.readouterr().err
    kept = _only_record(short)
    assert "ended without recording how the run ended" in said, said
    assert diagnose.did_work(kept), f"the harness's facts were lost: {sorted(kept)}"
    assert kept["exit_code"] == 0 and kept["delegate_process"] == gone and kept["launcher"] == THE_LAUNCHER
    assert "ended" not in kept and "before_the_harness" not in kept, kept
    assert "routemark attribute" not in said, "the attribute line was said for a record this call did not end"
    assert stop._next_after_a_run_that_is_over(kept["run"], kept) == f"routemark judge --run {kept['run']}"


def test_a_lost_reply_with_the_delegate_alive_leaves_the_record_to_it(spaced, short, capsys, monkeypatch):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", "1")
    repo, task = spaced
    # Started carrying its spawn token, as the launcher starts a delegate: on Linux the one liveness
    # rule reads the environment, and a process without the token its record names is not that run's.
    working = subprocess.Popen(["/bin/sleep", "60"], env={**os.environ, progress.SPAWN_TOKEN: "0" * 32})
    try:
        alive = {"pid": working.pid, "since": progress._started_at(working.pid), "token": "0" * 32}
        assert progress._is_alive(alive) is True
        _a_launcher_that(monkeypatch, {"delegate_process": alive, "launcher": THE_LAUNCHER}, _the_reply_is_lost)
        assert cli.main(_delegate(repo, task)) == 2
        said = capsys.readouterr().err
        kept = _only_record(short)
        assert "may or may not have started the delegate" in said, said
        assert "ended" not in kept and "before_the_harness" not in kept, kept
        assert kept["delegate_process"] == alive and kept["launcher"] == THE_LAUNCHER, kept
        assert "routemark attribute" not in said, said
    finally:
        working.kill()
        working.wait()


def test_a_lost_reply_with_the_delegate_gone_ends_the_record_and_keeps_the_launchers_facts(spaced, short, capsys,
                                                                                          monkeypatch):
    repo, task = spaced
    gone = _a_process_that_is_gone()
    _a_launcher_that(monkeypatch, {"delegate_process": gone, "launcher": THE_LAUNCHER}, _the_reply_is_lost)
    assert cli.main(_delegate(repo, task)) == 2
    said = capsys.readouterr().err
    kept = _only_record(short)
    assert kept["ended"] and "may or may not have started" in kept["before_the_harness"], kept
    assert kept["delegate_process"] == gone and kept["launcher"] == THE_LAUNCHER, kept
    assert f"routemark attribute --run {kept['run']} " in said, said


# --- 3. `wait` on a run that is over ---------------------------------------------------------------


@pytest.mark.parametrize("how", ["merged", "abandoned"])
def test_wait_on_a_run_that_is_over_says_so_and_offers_no_command(tmp_path, how):
    machine, routemark, run = _a_run_that_is_over(tmp_path, how)
    record = machine.state / "runs" / run / "run.json"
    before = record.read_bytes()
    done = routemark._run(machine, "wait", "--run", run)
    assert done.returncode == 0, done.stdout + done.stderr  # the run's outcome, as it always was
    assert done.stdout == stop.over_already(run, json.loads(before)) + "\n", done.stdout
    assert "Its copy is at" not in done.stdout and "routemark " not in done.stdout, done.stdout
    assert "is not judged" not in done.stderr, f"judging was tried: {done.stderr}"
    assert record.read_bytes() == before


@pytest.mark.parametrize("how", ["merged", "abandoned"])
def test_wait_json_on_a_run_that_is_over_has_no_next_command(tmp_path, how):
    machine, routemark, run = _a_run_that_is_over(tmp_path, how)
    done = routemark._run(machine, "wait", "--run", run, "--json")
    assert done.returncode == 0, done.stdout + done.stderr
    told = json.loads(done.stdout)
    assert told["next"] is None, told["next"]
    assert "judgement" not in told
    assert "is not judged" not in done.stderr, f"judging was tried: {done.stderr}"


# --- 4. `merge`'s last line ------------------------------------------------------------------------


def test_merges_last_line_names_the_project_and_works_from_another_directory(tmp_path):
    from test_pw_p_printed import Machine, routemark

    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name="my project")
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    run = account["run"]
    done, found = routemark.judge(machine, run)
    done = routemark._run(machine, "merge", "--run", run, "--verdict", "pass", "--harness", "claude-code",
                          "--model", "m", "--tree", found["tree"])
    assert done.returncode == 0, done.stdout + done.stderr
    commit = routemark.run_record(machine, run)["merge"]["commit"]
    project = routemark.run_record(machine, run)["project"]
    last = done.stdout.splitlines()[-1]
    (command,) = re.findall(r"`([^`]*)`", last)
    assert command == f"git -C {shlex.quote(project)} show {commit}", last
    elsewhere = tmp_path / "somewhere else"
    elsewhere.mkdir()
    shown = subprocess.run(["/bin/sh", "-c", command], cwd=elsewhere, env=machine.env(), capture_output=True,
                           text=True, timeout=60)
    assert shown.returncode == 0, shown.stderr
    assert shown.stdout.startswith(f"commit {commit}"), shown.stdout
