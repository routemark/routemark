"""Track X of the overnight of 2026-10-03: every stop prints its exact command.

The founder's standing rule for printed lines (2026-10-01): "when the user must run a command, say so
in clear terms and give the exact command". Nine stops named a route without its command (the two
Codex rows of the 2026-10-01 sweep in `docs/parking-lot.md`). Each test here runs the command to the
stop and reads the exact command, shell-quoted, in what was printed; where a path is in the command,
the path has a space in it.

"The same command again" is the command as typed, put in by the one place a stop is put into words
(`cli._as_said`) before its remover: never the `delegate` command when the stop was met while
`delegate` judged a run that did work (there it is `routemark judge --run ID`), never presented as
runnable when the remover changed it, and never printed when the command read from standard input.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from platforms import needs_launchd

from routemark import cli, errors, launcher, project
from routemark.errors import Problem
from test_launcher import WITHIN, short  # noqa: F401  (fixture)

SPACED = "my project"


@pytest.fixture
def spaced(short, monkeypatch):
    """The fake harness on the PATH, a project and a plain-text task, each at a path with a space in it."""
    from test_discover import install

    install(short)
    monkeypatch.setenv("HOME", str(short / "my home"))
    (short / "my home").mkdir()
    repo = short / SPACED
    repo.mkdir()
    (repo / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(short / "h"),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)
    project.create(repo)
    task = short / "my task.txt"
    task.write_text("Write a greeting into greeting.txt.\n")
    return repo, task


def _delegate(repo, task, *more):
    return ["delegate", "--project", str(repo), "--task", str(task), "--harness", "opencode",
            "--provider", "fakeprovider", "--model", "fake-model", *more]


def _as_run(words) -> str:
    """A command as a person pastes it: shell-quoted, with `routemark` first."""
    return f"`{shlex.join(['routemark', *words])}`"


def _only_record(short) -> dict:
    (record,) = (short / "s" / "runs").glob("*/run.json")
    return json.loads(record.read_text())


# --- 1. delegate --wait-up-to with no launcher ---------------------------------------------------


@pytest.mark.parametrize("bound", [["--wait-up-to", "9m"], ["--wait-up-to=9m"], ["--wait-up", "9m"]])
def test_the_bound_with_no_launcher_prints_the_delegate_command_without_it(spaced, capsys, bound):
    repo, task = spaced
    typed = _delegate(repo, task, "--kind", "a small fix", *bound)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert _as_run(_delegate(repo, task, "--kind", "a small fix")) in said, said


def test_a_command_that_read_its_task_from_standard_input_is_not_printed_as_runnable(spaced):
    repo, _ = spaced
    done = subprocess.run([sys.executable, "-m", "routemark", *_delegate(repo, "/dev/stdin", "--wait-up-to", "9m")],
                          input="Write a greeting into greeting.txt.\n", capture_output=True, text=True,
                          timeout=WITHIN)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "`routemark delegate" not in done.stderr, done.stderr
    assert "standard input" in done.stderr and "/dev/stdin" in done.stderr, done.stderr


def test_a_command_the_remover_changed_is_shown_but_never_as_what_was_typed(spaced, capsys):
    repo, task = spaced
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository
    assert cli.main(_delegate(repo, task, "--controller", f"pasted-{key}", "--wait-up-to", "9m")) == 2
    said = capsys.readouterr().err
    assert key not in said, said
    assert "--controller 'pasted-[removed]'" in said and "not what was typed" in said, said


# --- 2. POL-1: a data policy this version does not honour ----------------------------------------


def test_pol_1_prints_the_same_command_filled_in(spaced, capsys):
    repo, task = spaced
    (repo / project.FILE).write_text('containment = "open"\ndata_policy = "restricted"\n')
    typed = _delegate(repo, task, "--controller", "Claude Code")
    assert cli.main(typed) == 1
    said = capsys.readouterr().err
    assert "Routemark stopped (POL-1)" in said, said
    assert _as_run(typed) in said, said


# --- 3, 4. the launcher answering "replacing", and a request too large to send --------------------


def _a_launcher_that_answers(monkeypatch, reply):
    monkeypatch.setattr(launcher, "reachable", lambda say=print: Path("/nonexistent/launcher.sock"))
    monkeypatch.setattr(launcher, "_exchange", lambda where, request, within=60: reply)


def test_a_launcher_replacing_itself_prints_the_delegate_command_to_run_once_it_is_back(spaced, short, capsys,
                                                                                        monkeypatch):
    repo, task = spaced
    monkeypatch.setitem(launcher._REPLACING, "with", "0.1.0b99")
    _a_launcher_that_answers(monkeypatch, launcher._replacing("0.1.0b98"))
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert _as_run(typed) in said, said
    kept = _only_record(short)["before_the_harness"]
    assert "\x00" not in kept and "the same `routemark delegate` command again" in kept, kept


def test_a_request_too_large_for_the_launcher_prints_the_delegate_command(spaced, short, capsys, monkeypatch):
    repo, task = spaced
    monkeypatch.setattr(launcher, "reachable", lambda say=print: Path("/nonexistent/launcher.sock"))
    monkeypatch.setattr(launcher, "REQUEST_LIMIT", 10)
    typed = _delegate(repo, task)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert _as_run(typed) in said, said
    assert "\x00" not in _only_record(short)["before_the_harness"]


# --- 5. a stop met while delegate judges: never the delegate command ----------------------------


def test_a_stop_met_while_judging_offers_the_judge_line_and_never_the_delegate_command(spaced, capsys,
                                                                                      monkeypatch):
    repo, task = spaced

    def stopped(run_id, say, as_json):
        raise Problem("The checks could not be read.", f"Fix them, then run {errors.the_same_command()}.")

    monkeypatch.setattr(cli, "_the_judgement", stopped)
    assert cli.main(_delegate(repo, task)) == 0
    said = capsys.readouterr()
    stop = said.err.split("only the judging of it stopped here:", 1)[1]
    run_id = json.loads(next(Path(os.environ["ROUTEMARK_HOME"], "runs").glob("*/run.json")).read_text())["run"]
    assert f"Fix them, then run `routemark judge --run {run_id}`." in stop, stop
    assert "routemark delegate" not in stop, stop


# --- 6. MERGE-4: the user's commit, beside the stash --------------------------------------------


def test_merge_4_prints_the_users_commit_for_this_repository(tmp_path):
    from test_pw_p_printed import Machine, routemark

    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name=SPACED)
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"])
    (repo / "delegate-output.txt").write_text("the user was writing this file too\n")
    done = routemark._run(machine, "merge", "--run", account["run"], "--verdict", "pass",
                          "--harness", "claude-code", "--model", "m", "--tree", found["tree"])
    assert routemark.refused(done) == "MERGE-4", done.stdout + done.stderr
    lines = [line.strip() for line in done.stderr.splitlines()]
    root = shlex.quote(str(repo))
    assert f"git -C {root} add --all" in lines, done.stderr
    assert f'git -C {root} commit -m "$MESSAGE"' in lines, done.stderr


# --- 6a. the same without its session (DELEG-8, MEAS-9: his A of 2026-10-13) ---------------------


_A_RUN = "20261013T080000-d2d2d2"


def _the_carry_on_commands(where):
    """Every command Routemark prints that carries a run on with `--after`, from its one builder each."""
    from routemark import merge, progress, stop

    account = {"run": _A_RUN, "project": where}
    yield progress.budget_command(_A_RUN, where)
    yield progress.carry_on_command(_A_RUN, where)
    yield stop._a_change_of_course(_A_RUN, account)
    if where is not None:
        yield merge._the_continuation(Path(where), _A_RUN)
    else:  # what `verdict` prints where the record names no project
        yield f'routemark delegate --project "$PROJECT_FOLDER" --after {_A_RUN}'


@pytest.mark.parametrize("where", [f"/Users/someone/{SPACED}", None], ids=["a path with a space", "no project"])
def test_the_command_beside_the_sessions_size_pastes_with_its_named_blanks(where):
    from routemark import progress

    record = {"run": _A_RUN, "session": "ses_fake00000000000000000000001",
              "last_step": {"input": 123, "cache_read": 600}}
    for carry_on in _the_carry_on_commands(where):
        said = progress.without_its_session_said(record, carry_on)
        [command] = [part for part in said.split("`")[1::2]]
        assert command == f"{carry_on} --new-session", said
        done = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
        assert done.returncode == 0, f"{command!r} does not parse: {done.stderr}"
        operators = [token for token in shlex.shlex(command, posix=True, punctuation_chars=True)
                     if token and set(token) <= set("<>|();&")]
        assert not operators, f"{command!r} holds {operators} outside quotes"
        assert "<" not in command and ">" not in command, command
        words = shlex.split(command)
        assert words[-1] == "--new-session" and words[words.index("--after") + 1] == _A_RUN, words
        assert words[words.index("--project") + 1] == (where or "$PROJECT_FOLDER"), words


# --- 7-10. launcher install and remove ------------------------------------------------------------


def _launchctl(short, bootstrap=0, bootout=0, registered=False):
    from test_launcher_replace import _launchctl as stand_in

    return stand_in(short, bootstrap=bootstrap, bootout=bootout, registered=registered)


@needs_launchd
def test_a_state_home_too_long_for_the_socket_says_how_short_and_prints_the_commands(short, monkeypatch, capsys):
    _launchctl(short)
    monkeypatch.setenv("ROUTEMARK_HOME", str(short / ("a-long-folder-name-" * 6)))
    assert cli.main(["launcher", "install"]) == 2
    said = capsys.readouterr().err
    room = launcher.SOCKET_PATH_LIMIT - len(f"/{launcher.SOCKET}")
    assert f"at most {room} bytes" in said, said
    assert 'export ROUTEMARK_HOME="$SHORTER_FOLDER"\n  routemark launcher install' in said, said


@needs_launchd
def test_install_registered_but_not_answering_prints_a_command_that_reads_its_log(short, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(short / "my home"))
    (short / "my home").mkdir()
    _launchctl(short)
    monkeypatch.setattr(launcher, "REPLACED_WITHIN", 0)
    monkeypatch.setattr(cli, "_typed_answer", lambda question: "y")
    assert cli.main(["launcher", "install"]) == 2
    said = capsys.readouterr().err
    assert f"tail -n 50 {shlex.quote(str(launcher.log_of(short / 's')))}" in said, said


def test_a_bootout_launchd_did_not_take_names_the_command_to_run_again(short):
    from test_launcher import routemark

    home = short / "s"
    _launchctl(short, bootout=5, registered=True)
    plist = launcher.plist_of(home)
    plist.parent.mkdir(parents=True)
    plist.write_bytes(launcher.plist_text(home))
    done = routemark("launcher", "remove", stdin="y\n")
    assert done.returncode == 2, done.stdout + done.stderr
    assert "then run `routemark launcher remove` again" in done.stderr, done.stderr


def test_a_plist_that_is_not_routemarks_prints_how_to_look_at_it_and_move_it_aside(short, monkeypatch):
    from test_launcher import _somebody_elses_plist, routemark

    there = short / "my home"
    there.mkdir()
    monkeypatch.setenv("HOME", str(there))
    _launchctl(short)
    plist = launcher.plist_of(short / "s")
    plist.parent.mkdir(parents=True)
    plist.write_bytes(_somebody_elses_plist())
    done = routemark("launcher", "remove", stdin="y\n")
    assert done.returncode == 2, done.stdout + done.stderr
    # `ls -l`, never `cat`: what sits there is by this stop's own words not known to be Routemark's,
    # and a link there would have `cat` print whatever file it leads to (Codex, 2026-10-03).
    assert f"ls -l {shlex.quote(str(plist))}" in done.stderr, done.stderr
    assert "cat " not in done.stderr, done.stderr
    aside = there / f"{plist.name}.aside"
    assert f"mv -n {shlex.quote(str(plist))} {shlex.quote(str(aside))}" in done.stderr, done.stderr
    assert "`routemark launcher remove`" in done.stderr, done.stderr
