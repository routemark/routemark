"""Track F of the overnight of 2026-10-03: the final pass over the cheap findings of phase 1's reviews.

Each stop here named a route without its exact command ("... and delegate again", "Read its log to
see what happened: PATH", "Run the same command again"). Track X's mechanism fills
`errors.the_same_command()` with the command as typed in the one place a stop is put into words
(`cli._as_said`); these tests run the command to the stop and read the exact command, shell-quoted,
in what was printed, with a space in every path that is in it.

What a run's record keeps cannot hold the typed command line (a record gets no new field, and no
command line off a terminal), so there the place reads "the same `routemark delegate` command again".
"""

from __future__ import annotations

import json
import re
import shlex
import socket
from pathlib import Path

import pytest

from routemark import cli, delegate, errors, judge, launcher, state
from routemark.errors import Problem
from test_launcher import short  # noqa: F401  (fixture)
from test_x_exact_commands import _as_run, _delegate, _only_record, spaced  # noqa: F401  (fixture)

KEPT = "the same `routemark delegate` command again"


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


# --- 1. the record's kept words name the delegate command ------------------------------------


def test_a_stop_before_the_harness_keeps_words_that_name_the_delegate_command(spaced, short, capsys,
                                                                              monkeypatch):
    repo, task = spaced
    monkeypatch.setitem(launcher._REPLACING, "with", "0.1.0b99")
    monkeypatch.setattr(launcher, "reachable", lambda say=print: Path("/nonexistent/launcher.sock"))
    monkeypatch.setattr(launcher, "_exchange", lambda where, request, within=60: launcher._replacing("0.1.0b98"))
    assert cli.main(_delegate(repo, task)) == 2
    capsys.readouterr()
    kept = _only_record(short)["before_the_harness"]
    assert KEPT in kept, kept
    assert "\x00" not in kept and "run the same command again" not in kept, kept


def test_the_launchers_child_says_the_delegate_command_where_it_cannot_say_the_typed_one(short, monkeypatch):
    run = "20261003T000000-a1b2c3"
    home = state.open_home()
    record_dir = home / "runs" / run
    record_dir.mkdir(parents=True)
    (record_dir / "run.json").write_text(json.dumps({
        "run": run, "project": str(short), "harness": "opencode", "copy_of": run,
        "copy": str(judge.where_a_chains_copy_sits(run)), "start_commit": "0" * 40}))
    (record_dir / launcher.LAUNCH).write_text(json.dumps({"executable": "/bin/sh", "fenced": False}))

    def stopped(*_args, **_kwargs):
        raise Problem("The project could not be read.", f"Fix it, then run {errors.the_same_command()}.")

    monkeypatch.setattr(delegate, "_read_the_project_first", stopped)
    with pytest.raises(Problem):
        delegate.carry_out_for_the_launcher(run, {"arguments": [], "stdin": None}, [])
    said = (record_dir / delegate.SAID).read_text()
    assert f"Fix it, then run {KEPT}." in said, said
    kept = json.loads((record_dir / "run.json").read_text())["before_the_harness"]
    assert f"Fix it, then run {KEPT}." in kept, kept


# --- 2. stops of the same shape as track X's nine --------------------------------------------


def _a_socket_at(where: Path) -> socket.socket:
    held = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    held.bind(str(where))
    return held


def test_a_launcher_that_never_came_back_prints_a_command_that_reads_its_log(spaced, short, capsys,
                                                                            monkeypatch):
    repo, task = spaced
    monkeypatch.setattr(launcher, "REPLACED_WITHIN", 0)
    monkeypatch.setitem(launcher._REPLACING, "with", "0.1.0b99")
    monkeypatch.setattr(launcher, "_exchange", lambda where, request, within=60: launcher._replacing("0.1.0b98"))
    held = _a_socket_at(launcher.socket_of(short / "s"))
    try:
        assert cli.main(_delegate(repo, task)) == 2
    finally:
        held.close()
    said = capsys.readouterr().err
    log = launcher.log_of(short / "s")
    assert " " in str(log), log
    assert f"tail -n 50 {shlex.quote(str(log))}" in said, said


@pytest.mark.parametrize("codex", [True, False])
def test_a_connection_this_commands_own_sandbox_refused_prints_the_same_command(spaced, short, capsys,
                                                                                monkeypatch, codex):
    repo, task = spaced
    if codex:
        monkeypatch.setenv("CODEX_SANDBOX", "seatbelt")
    else:
        monkeypatch.delenv("CODEX_SANDBOX", raising=False)

    def refused(where, request, within=60):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(launcher, "_exchange", refused)
    monkeypatch.setattr(launcher, "_the_agent_may_be_there", lambda home: True)
    held = _a_socket_at(launcher.socket_of(short / "s"))
    typed = _delegate(repo, task)
    try:
        assert cli.main(typed) == 2
    finally:
        held.close()
    said = capsys.readouterr().err
    assert f"Run {_as_run(typed)}" in said, said


def test_a_contract_that_does_not_parse_prints_the_same_command(spaced, capsys):
    repo, _ = spaced
    contract = repo.parent / "my task.toml"
    contract.write_text("task = \n")
    typed = _delegate(repo, contract)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert f"Fix the file, then run {_as_run(typed)}." in said, said


_MISTYPED = ("which works as printed once a file is at that path; if the path was mistyped, give "
             "`--task` the right one instead.")


@pytest.mark.parametrize("name", ["no such task.txt", "no such task.toml"])
def test_a_task_that_cannot_be_read_prints_the_same_command_and_what_to_do_if_it_was_mistyped(
        spaced, capsys, name):
    """F2, item 3: the same command meets the same stop when the path was simply mistyped."""
    repo, task = spaced
    typed = _delegate(repo, task.parent / name)
    assert cli.main(typed) == 2
    said = _flat(capsys.readouterr().err)
    assert f"Fix the file, then run {_as_run(typed)}, {_MISTYPED}" in said, said


def test_hidden_checks_that_do_not_parse_print_the_same_command(spaced, capsys):
    repo, task = spaced
    checks = repo.parent / "my checks.toml"
    checks.write_text("commands = [\n")
    typed = _delegate(repo, task, "--hidden", str(checks))
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert f'Fix the file (it holds one line: commands = ["..."]), then run {_as_run(typed)}.' in said, said


def test_a_hidden_script_that_cannot_be_used_prints_the_same_command(spaced, capsys):
    repo, task = spaced
    script = repo.parent / "my check.sh"
    script.write_text("")
    typed = _delegate(repo, task, "--hidden", str(script))
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert f"then run {_as_run(typed)}." in said, said


def test_hidden_checks_inside_the_project_print_the_same_command_and_what_changes_in_it(spaced, capsys):
    repo, task = spaced
    checks = repo / "checks.toml"
    checks.write_text('commands = ["true"]\n')
    typed = _delegate(repo, task, "--hidden", str(checks))
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert f"then run {_as_run(typed)} with its --hidden naming where it is now." in _flat(said), said


# --- 3. the launcher's "replacing" answer, joined after "Then" --------------------------------


def test_the_replacing_answer_reads_as_one_sentence_after_then(spaced, capsys, monkeypatch):
    repo, task = spaced
    monkeypatch.setitem(launcher._REPLACING, "with", "0.1.0b99")
    monkeypatch.setattr(launcher, "reachable", lambda say=print: Path("/nonexistent/launcher.sock"))
    monkeypatch.setattr(launcher, "_exchange", lambda where, request, within=60: launcher._replacing("0.1.0b98"))
    assert cli.main(_delegate(repo, task)) == 2
    said = capsys.readouterr().err
    assert "Then: " not in said, said
    assert "reclaims the prepared run. Then, once the launcher is back on Routemark 0.1.0b99, run" in said, said


# --- 4. `delegate --help`: --task takes a FILE --------------------------------------------------


def test_delegate_help_says_the_task_is_a_file(capsys):
    with pytest.raises(SystemExit):
        cli.main(["delegate", "--help"])
    said = _flat(capsys.readouterr().out)
    assert "--task FILE" in said, said
    assert "a file in plain text, the task in your own words, or" not in said, said
    assert "holding the task in your own words, or a contract" in said, said


# --- 5. the loop skill hands over what MERGE-4 prints, the commit route included ------------------


def test_the_loop_skill_hands_over_the_commit_route_as_well_as_the_stash():
    text = _flat((Path(cli.__file__).parent / "shipped" / "routemark" / "SKILL.md").read_text())
    assert "stash and pop, or commit, then the merge again" in text, text
    assert "the stash-and-pop commands and the merge again" not in text
