"""`routemark checks` (the round of 2026-10-08, track C; SAFE-1, POL-5).

The founder's answer of 2026-10-07 ("3 A", `docs/requirements.md`): "one new command that runs the
project's checks as they stand, inside the sandbox, before any delegation. It prints each exit code and,
on a failure, the tool folders under the home that the sandbox hides. It is never required, and it adds
no stop and no setting". It came from run `20261007T190630-c3ff91`, where the project's check exited 127
at the first `judge`, after a delegate had been paid, because `uv` is kept under the home.

What is pinned here: the checks go through the ONE way `judge` runs a check, with the sandbox `judge`
lays out, on the project's HEAD and never on uncommitted work; what is printed for a check is what
`judge` prints for one; an open project runs them in the open and says so; an empty list is said with
the project's own note; nothing is recorded, and what was made in the working area is taken away
however the checks ended; `clean-up`, `disk` and `runs` read the working area truly while the checks
run and after the command was killed; and each stop met on the way says its own command's words.

The sandboxed tests run the REAL `/usr/bin/sandbox-exec`; one that cannot have it SKIPS and says why.
No harness is started anywhere here, fake or real, and one test says so of the fake.
"""

from __future__ import annotations

import json
import os
import pwd
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
import test_sandbox  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import cli, copy, judge, merge, project, sandbox, skills  # noqa: E402
from routemark.errors import Refusal  # noqa: E402
from test_delegate import go  # noqa: E402
from test_discover import install, machine  # noqa: E402,F401  (fixture)
from test_judge_sandboxed import _readable, writes_to  # noqa: E402
from test_project import repo  # noqa: E402,F401  (fixture)
from test_r1005_a1 import all_paste  # noqa: E402
from test_launcher import project_here, short  # noqa: E402,F401  (fixtures)
from test_x_exact_commands import _as_run, spaced  # noqa: E402,F401  (fixture)

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
# Built here, so no literal sits in the repository. A synthetic placeholder's shape, never a credential.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
ITS_OWN = re.compile(r"checks-[0-9a-f]{16}")  # what one `routemark checks` calls what it makes


def _flat(text: str) -> str:
    return " ".join(text.split())


def _checks(repo) -> list[str]:
    return ["checks", "--project", str(repo)]


def _work(machine) -> Path:
    return machine / "state" / "work"


def _left(machine, state: str = "state") -> list[str]:
    """What is in the working area now, by name. `state` is what the pretend machine calls its state home."""
    return sorted(path.name for path in (machine / state / "work").iterdir())


def _head(repo) -> str:
    return copy.said(copy.git(["rev-parse", "HEAD"], cwd=repo))


def _the_pretend_home_is_the_users(monkeypatch, home: Path) -> None:
    """For this test's process, the user database says the pretend machine's HOME is the user's home.

    `sandbox.under_the_home` asks the user database where the home is, never `$HOME`, and no variable
    changes what it answers; a pretend machine's home is a scratch directory. A real user's two are
    the same folder, which is the case this makes: a tool kept under the home, on the PATH from there.
    """
    real = pwd.getpwuid(os.getuid())
    pretend = pwd.struct_passwd((real.pw_name, real.pw_passwd, real.pw_uid, real.pw_gid, real.pw_gecos,
                                 str(home), real.pw_shell))
    monkeypatch.setattr(sandbox.pwd, "getpwuid", lambda _uid: pretend)


# --- the founder's case: a tool kept under the home, found before any delegation ------------------------


@needs_a_sandbox
def test_a_check_that_needs_a_tool_kept_under_the_home_fails_inside_the_sandbox_and_its_path_entry_is_named(
        short, project_here, monkeypatch, capsys):
    """Run 20261007T190630-c3ff91, before a delegate is paid: the check does not exit 0 and the folder
    is named; once the user has agreed the folder onto `readable`, the same command passes. On the
    short scratch machine, so the folder is printed whole; a harness is on it, and is never started."""
    home, repo = short / "h", project_here
    _the_pretend_home_is_the_users(monkeypatch, home)
    tools = home / ".local" / "bin"
    tools.mkdir(parents=True)
    (tools / "a-tool").write_text("#!/bin/sh\necho the tool ran\n")
    (tools / "a-tool").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    routemark.set_checks(repo, ["a-tool"], containment="sandboxed")

    assert cli.main(_checks(repo)) == 1, "a check that did not exit 0 must make the command exit non-zero"
    said = capsys.readouterr()
    assert re.search(r"^  check 1 \(a-tool\) exited (126|127) in ", said.out, re.M), said.out
    named = [line for line in said.out.splitlines() if "PATH under your home" in line]
    assert len(named) == 1 and named[0].endswith(f"lists them as readable: {tools}."), said.out
    assert said.err == "", "a check that failed is not Routemark declining anything"
    assert not (short / "bin" / "harness.log").exists(), "the harness was started"
    assert not (short / "s" / "runs").exists(), "a run was recorded"
    assert _left(short, "s") == []

    _readable(repo, "~/.local/bin")
    assert cli.main(_checks(repo)) == 0
    said = capsys.readouterr()
    assert "  check 1 (a-tool) exited 0 in " in said.out, said.out
    assert "PATH under your home" not in said.out, said.out
    assert not (short / "bin" / "harness.log").exists() and not (short / "s" / "runs").exists()
    assert _left(short, "s") == []


# --- the one way a check is run ------------------------------------------------------------------------


def test_every_check_goes_through_judges_one_way_of_running_a_check_with_the_sandbox_judge_lays_out(
        machine, repo, monkeypatch):
    """Never a second way of running a check: `judge._run_check`, handed the sandbox
    `judge._the_checks_sandbox` laid out. Hidden checks belong to a task, and none is run."""
    from routemark import checks

    fence, laid_out, started = object(), [], []

    def lay_out(held, own, readable):
        laid_out.append((held, own, readable))
        return fence

    def start(command, export, say, given=None):
        started.append((command, export, given))
        return {"command": command, "exit_code": 0, "seconds": 0.0, "output": ""}

    def never(*_args, **_kwargs):
        raise AssertionError("a hidden check was run, and there is no task for one to belong to")

    monkeypatch.setattr(judge, "_the_checks_sandbox", lay_out)
    monkeypatch.setattr(judge, "_run_check", start)
    monkeypatch.setattr(judge, "run_hidden_checks", never)
    routemark.set_checks(repo, ["one", "two"], containment="sandboxed")
    found = checks.run(repo, say=lambda _line: None)

    ((held, own, readable),) = laid_out
    assert [(command, given) for command, _, given in started] == [("one", fence), ("two", fence)]
    assert {export for _, export, _ in started} == {held / "export"}
    # Everything it makes is one directory of its own in the working area, derived from the state home:
    # the one place a check can write inside it, and Routemark's own beside that.
    assert own.parent.resolve() == _work(machine).resolve() and ITS_OWN.fullmatch(own.name), own
    assert held.parent == own and readable == []
    assert [check["command"] for check in found["checks"]] == ["one", "two"]

    laid_out.clear()
    started.clear()
    routemark.set_checks(repo, ["one"], containment="open")
    checks.run(repo, say=lambda _line: None)
    assert laid_out == [], "an open project was laid a sandbox"
    assert [(command, given) for command, _, given in started] == [("one", None)]


@needs_a_sandbox
def test_on_a_sandboxed_project_a_check_cannot_write_outside_and_runs_in_the_private_home_judge_gives_one(
        machine, repo, capsys):
    outside = repo / "written-by-a-check.txt"
    routemark.set_checks(repo, [writes_to(outside), "env", "pwd", "ls .."], containment="sandboxed")
    assert cli.main([*_checks(repo), "--json"]) == 1
    said = capsys.readouterr()
    found = json.loads(said.out)
    refused, environment, started_in, beside = found["checks"]
    assert refused["exit_code"] not in (0, None) and "Operation not permitted" in refused["output"], refused
    assert not outside.exists()
    its = dict(line.split("=", 1) for line in environment["output"].splitlines() if "=" in line)
    held = Path(its["HOME"]).parent
    assert held.parent.parent.resolve() == _work(machine).resolve(), its["HOME"]
    assert ITS_OWN.fullmatch(held.parent.name), its["HOME"]
    assert (its["HOME"], its["TMPDIR"]) == (str(held / "home"), str(held / "t")), its
    assert started_in["output"] == str(held / "export"), started_in
    assert beside["output"].split() == ["export", "home", "t"], beside
    assert said.err.strip() == (
        "This project is sandboxed, so its 4 check(s) run inside Routemark's sandbox, as a judgement runs them "
        f"on a result. They run on the project's HEAD commit, {_head(repo)}, as committed: work that is not "
        "committed is not in it."), said.err
    assert _left(machine) == []


def test_on_an_open_project_the_checks_run_in_the_open_and_one_line_says_so(machine, repo, capsys):
    in_the_real_repository = repo / "written-by-a-check.txt"  # only a check in the open can write here
    routemark.set_checks(repo, [writes_to(in_the_real_repository)], containment="open")
    assert cli.main(_checks(repo)) == 0
    said = capsys.readouterr().out
    assert in_the_real_repository.read_text() == "written-by-a-check\n"
    saying_so = [line for line in said.splitlines() if "in the open" in line]
    assert saying_so == [
        "This project is open, so its 1 check(s) run in the open, with no sandbox, as a judgement runs them on "
        f"a result. They run on the project's HEAD commit, {_head(repo)}, as committed: work that is not "
        "committed is not in it."], said
    assert "inside Routemark's sandbox" not in said, said


def test_an_empty_checks_list_is_said_with_the_projects_own_note_and_nothing_is_made(machine, repo, capsys):
    routemark.set_checks(repo, [])
    assert cli.main(_checks(repo)) == 0
    said = capsys.readouterr()
    assert said.out.strip() == project.CHECKS_NOTE and said.err == "", said
    assert not (machine / "state").exists(), "something was made for a project with no checks"


def test_the_projects_head_is_what_is_checked_never_uncommitted_work_and_the_line_names_the_commit(
        machine, repo, capsys):
    head = _head(repo)
    (repo / "README.md").write_text("changed, and not committed\n")
    (repo / "not-committed.txt").write_text("new, and not committed\n")
    routemark.set_checks(repo, ["grep -qx hello README.md", "test ! -e not-committed.txt",
                                f"test ! -e {project.FILE}"])
    assert cli.main(_checks(repo)) == 0, capsys.readouterr().out
    said = capsys.readouterr().out
    opening = said.splitlines()[0]
    assert f"HEAD commit, {head}" in opening and "not committed is not in it" in opening, said
    assert (repo / "README.md").read_text() == "changed, and not committed\n", "the user's work was touched"


def test_a_head_that_holds_a_submodule_entry_still_has_its_checks_run(machine, repo, capsys):
    """A result's tree never holds a submodule entry: a snapshot records files. So HEAD is written out
    by `judge`'s own writer and not proved against HEAD's own tree id, which stopped such a project
    as a fault of Routemark's (JUDGE-1, "judge the attempt again": measured on the first build of this)."""
    as_somebody = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")
                   for what, value in (("NAME", "t"), ("EMAIL", "t@example.invalid"))}
    copy.git(["update-index", "--add", "--cacheinfo", f"160000,{_head(repo)},a-submodule"], cwd=repo)
    copy.git(["commit", "--quiet", "-m", "a submodule entry"], cwd=repo, **as_somebody)
    routemark.set_checks(repo, ["test -f README.md", "test ! -e a-submodule"])
    assert cli.main(_checks(repo)) == 0, capsys.readouterr()
    assert _left(machine) == []


def test_a_project_that_is_a_linked_worktree_has_its_own_head_checked(machine, repo, capsys):
    """Its `.git` is a file and its objects are elsewhere, so the repository is asked of git, not guessed."""
    linked = machine / "a-linked-worktree"
    copy.git(["worktree", "add", "--quiet", "-b", "side", str(linked)], cwd=repo)
    routemark.set_checks(linked, ["grep -qx hello README.md"])
    assert cli.main(_checks(linked)) == 0, capsys.readouterr()
    side = copy.said(copy.git(["rev-parse", "side"], cwd=repo))
    assert f"HEAD commit, {side}" in capsys.readouterr().out
    assert _left(machine) == []


# --- what is printed for a check is what judge prints for one ------------------------------------------


def test_each_check_is_said_as_judge_says_one_and_a_failed_one_with_its_last_lines(machine, repo, capsys):
    routemark.set_checks(repo, ["true", "echo first; echo the last thing it said; exit 3"])
    assert cli.main(_checks(repo)) == 1
    lines = capsys.readouterr().out.splitlines()
    assert re.fullmatch(r"  check 1 \(true\) exited 0 in [0-9.]+s", lines[1]), lines
    assert re.fullmatch(r"  check 2 \(echo first; echo the last thing it said; exit 3\) exited 3 in [0-9.]+s",
                        lines[2]), lines
    assert lines[3:] == ["    first", "    the last thing it said"], lines


def test_a_failed_checks_command_and_what_it_said_are_printed_through_the_remover(machine, repo, capsys):
    routemark.set_checks(repo, [f"echo THE-WITNESS; echo {SYNTHETIC_KEY}; exit 1"])
    assert cli.main(_checks(repo)) == 1
    said = capsys.readouterr()
    assert "THE-WITNESS" in said.out, "what the check said was never printed, so nothing was looked for"
    assert SYNTHETIC_KEY not in said.out + said.err, said.out
    assert cli.main([*_checks(repo), "--json"]) == 1
    said = capsys.readouterr()
    assert "THE-WITNESS" in said.out and SYNTHETIC_KEY not in said.out + said.err, said.out


def test_json_is_one_document_on_standard_output_and_these_are_its_keys(machine, repo, capsys):
    routemark.set_checks(repo, ["true"])
    assert cli.main([*_checks(repo), "--json"]) == 0
    said = capsys.readouterr()
    found = json.loads(said.out)
    assert set(found) == {"project", "containment", "commit", "checks"}, found
    assert (found["project"], found["containment"], found["commit"]) == (str(repo.resolve()), "open", _head(repo))
    assert set(found["checks"][0]) == {"command", "exit_code", "seconds", "output"}, found
    assert "in the open" in said.err, "what is said as it goes belongs on the error stream under --json"


def test_a_check_that_does_not_finish_is_said_in_this_commands_own_words_and_nothing_is_left(
        machine, repo, capsys, monkeypatch):
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 1)
    routemark.set_checks(repo, ["exec sleep 60"])
    assert cli.main(_checks(repo)) == 1
    said = capsys.readouterr()
    assert "  check 1 (exec sleep 60) could not run: it had not finished after 1 seconds and was stopped." \
        in said.out.splitlines(), said.out
    # `judge`'s words for it are about a delegate and an attempt, and here there is neither.
    assert "delegate" not in said.out + said.err and "judge the attempt" not in said.out + said.err, said
    assert _left(machine) == []


# --- nothing recorded, nothing left ----------------------------------------------------------------------


@pytest.mark.parametrize("check, code", [("true", 0), ("exit 3", 1)])
def test_nothing_is_left_in_the_working_area_and_no_run_is_recorded_whether_the_checks_pass_or_fail(
        machine, repo, capsys, check, code):
    routemark.set_checks(repo, [check])
    assert cli.main(_checks(repo)) == code
    assert _left(machine) == []
    # INST-2, as the census reads the home: its marker, the working area, and no kind of record.
    assert sorted(path.name for path in (machine / "state").iterdir()) == ["routemark-home.toml", "work"]


def _leaves_a_read_only_tree_and_a_link_out(kept: Path) -> str:
    """A check that leaves, in the one place it can write, what a tidy-up by path would trip on."""
    return (f'mkdir -p ../cache/deep && echo x > ../cache/deep/f && chmod -R a-w ../cache'
            f' && ln -s "{kept}" ../leads-out && ln -s "{kept}" leads-out-of-the-export')


@pytest.mark.parametrize("containment", ["open", pytest.param("sandboxed", marks=needs_a_sandbox)])
def test_what_a_check_left_is_taken_away_a_read_only_tree_included_and_a_link_out_is_never_followed(
        machine, repo, capsys, containment):
    kept = machine / "kept-by-the-user"
    kept.mkdir()
    (kept / "mine.txt").write_text("the user's own\n")
    kept.chmod(0o500)  # the user's own folder, read-only: its mode is not Routemark's to change either
    try:
        routemark.set_checks(repo, [_leaves_a_read_only_tree_and_a_link_out(kept)], containment=containment)
        assert cli.main(_checks(repo)) == 0, capsys.readouterr().out
        assert _left(machine) == []
        assert (kept / "mine.txt").read_text() == "the user's own\n", "a link a check left was followed"
        assert kept.stat().st_mode & 0o777 == 0o500, "the mode of a folder a link led to was changed"
    finally:
        kept.chmod(0o700)


def test_whatever_ends_the_command_while_a_check_runs_what_it_made_is_still_taken_away(machine, repo, monkeypatch):
    from routemark import checks

    seen = []

    def interrupted(command, export, say, fence=None):
        seen.append(sorted(path.name for path in Path(export).parent.parent.iterdir()))
        raise KeyboardInterrupt

    monkeypatch.setattr(judge, "_run_check", interrupted)
    routemark.set_checks(repo, ["true"])
    with pytest.raises(KeyboardInterrupt):
        checks.run(repo, say=lambda _line: None)
    assert seen and seen[0], "nothing had been made when the check was started, so nothing was taken away"
    assert _left(machine) == []


# --- through the command line, as a Controller runs it ---------------------------------------------------


def test_through_the_command_line_the_exit_code_says_whether_every_check_passed_and_nothing_is_kept(tmp_path):
    pretend = Machine(tmp_path)
    pretend.install_fake_harness()
    project_dir = pretend.new_repo()
    assert routemark.add_project(pretend, project_dir).returncode == 0
    routemark.set_checks(project_dir, ["true", "echo said-by-the-check; exit 3"])
    done, found = routemark.checks(pretend, project_dir)
    assert routemark.a_check_did_not_pass(done), done.stdout + done.stderr
    assert not routemark.problem(done) and routemark.refused(done) is None
    assert [check["exit_code"] for check in found["checks"]] == [0, 3], found
    assert pretend.harness_log() == "", "the harness was started"
    listed = routemark.runs(pretend)[1]
    assert (listed["runs"], listed["unreadable"]) == ([], []), listed
    assert routemark.disk(pretend)[1] == [], "something is kept, or counted as kept"
    assert sorted(path.name for path in pretend.state.iterdir()) == ["routemark-home.toml", "work"]
    assert list((pretend.state / "work").iterdir()) == []

    routemark.set_checks(project_dir, ["true"])
    done, found = routemark.checks(pretend, project_dir)
    assert done.returncode == 0 and not routemark.a_check_did_not_pass(done), done.stdout + done.stderr
    plain = routemark.checks_said(pretend, project_dir)
    assert plain.returncode == 0 and plain.stderr == "", plain.stdout + plain.stderr
    assert "  check 1 (true) exited 0 in " in plain.stdout, plain.stdout


# --- clean-up, disk and runs, while the checks run and after the command was killed -------------------


def _until(condition, what: str) -> None:
    """Wait for `condition`, polled, with a bound that only ends a hung test."""
    ends = time.monotonic() + WITHIN
    while time.monotonic() < ends:
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError(what)


def _checking_in_the_background(pretend, project_dir, kept: Path) -> subprocess.Popen:
    """`routemark checks`, started as a Controller starts it, its output kept in a file (no pipe to drain)."""
    settings = pretend.env()
    if os.environ.get("PYTHONPATH"):
        settings["PYTHONPATH"] = os.environ["PYTHONPATH"]  # as the driver carries it: this source, not another's
    with open(kept, "w") as written:
        return subprocess.Popen([sys.executable, "-m", "routemark", *routemark._checks_args(project_dir)],
                                env=settings, cwd=pretend.tmp, stdin=subprocess.DEVNULL, stdout=written,
                                stderr=subprocess.STDOUT)


def _waits_for(started: Path, go_on: Path) -> str:
    """A check that says it has started, then waits to be told to go on. It asserts the export is still there."""
    return f'touch "{started}"; while [ ! -e "{go_on}" ]; do sleep 0.1; done; test -f README.md'


def test_clean_up_leaves_the_checks_alone_while_they_run_and_takes_back_what_a_killed_command_left(tmp_path):
    pretend = Machine(tmp_path)
    project_dir = pretend.new_repo()
    assert routemark.add_project(pretend, project_dir).returncode == 0
    work = pretend.state / "work"

    # 1. While the checks run. No run record owns what the command made, and `clean-up` takes back what
    #    no run record owns; it must not take this from under a check that is running in it.
    started, go_on = pretend.tmp / "started-1", pretend.tmp / "go-on-1"
    routemark.set_checks(project_dir, [_waits_for(started, go_on)])
    running = _checking_in_the_background(pretend, project_dir, pretend.tmp / "said-1")
    try:
        _until(lambda: started.exists() or running.poll() is not None, "the check never started")
        assert running.poll() is None, (pretend.tmp / "said-1").read_text()
        (its_own,) = list(work.iterdir())
        assert ITS_OWN.fullmatch(its_own.name), its_own
        done, tidied = routemark.clean_up(pretend)
        assert done.returncode == 0, done.stdout + done.stderr
        assert tidied["removed"] == [] and its_own.is_dir(), \
            f"clean-up took the working area from under checks that were running: {tidied}"
        assert done.stderr.strip() == (f"Left {its_own} alone: a command that is running now holds it, as "
                                       "`routemark checks` holds what it makes while its checks run."), done.stderr
        # `disk` counts it as what it is, work no run record owns; `runs` has no run to list.
        (row,) = routemark.disk(pretend)[1]
        assert (row["project"], row["runs"]) == (merge.NO_RUN_RECORD, 0) and row["bytes"] > 0, row
        listed = routemark.runs(pretend)[1]
        assert (listed["runs"], listed["unreadable"]) == ([], []), listed
        go_on.touch()
        assert running.wait(timeout=WITHIN) == 0, (pretend.tmp / "said-1").read_text()
    finally:
        go_on.touch()
        if running.poll() is None:
            running.kill()
            running.wait(timeout=WITHIN)
    assert list(work.iterdir()) == []

    # 2. After the command was killed mid-check, with no chance to tidy up: what it left is the working
    #    area of no run, and the backstop takes it back.
    started, go_on = pretend.tmp / "started-2", pretend.tmp / "go-on-2"
    routemark.set_checks(project_dir, [_waits_for(started, go_on)])
    running = _checking_in_the_background(pretend, project_dir, pretend.tmp / "said-2")
    try:
        _until(lambda: started.exists() or running.poll() is not None, "the check never started")
        assert running.poll() is None, (pretend.tmp / "said-2").read_text()
        running.send_signal(signal.SIGKILL)
        running.wait(timeout=WITHIN)
    finally:
        go_on.touch()  # the check it left running ends by itself
        if running.poll() is None:
            running.kill()
            running.wait(timeout=WITHIN)
    (its_own,) = list(work.iterdir())
    (row,) = routemark.disk(pretend)[1]
    assert (row["project"], row["runs"]) == (merge.NO_RUN_RECORD, 0), row
    assert routemark.runs(pretend)[1]["unreadable"] == []
    done, tidied = routemark.clean_up(pretend)
    assert done.returncode == 0 and tidied["removed"] == [str(its_own)], done.stdout + done.stderr
    assert list(work.iterdir()) == []


# --- the stops it can meet, each in its own command's words ------------------------------------------------


def test_where_there_is_no_sandbox_a_sandboxed_projects_checks_stop_with_safe_3s_sentence_and_start_nothing(
        machine, repo, capsys, monkeypatch):
    """Linux at 0.1.0 (SAFE-3): open projects work there, as the tests above do; a sandboxed one is
    refused with the sentence `judge` and `delegate` give, before anything is started."""
    marker = machine / "a-check-ran"
    routemark.set_checks(repo, [f"touch {marker}"], containment="sandboxed")
    monkeypatch.setattr(sandbox.platform, "system", lambda: "Linux")
    assert cli.main(_checks(repo)) == 1
    said = _flat(capsys.readouterr().err)
    assert "Routemark stopped (SAFE-3)" in said, said
    assert ("Routemark has no sandbox it can use on this operating system (Linux): today it has one on macOS "
            "only") in said, said
    assert not marker.exists() and _left(machine) == []


def test_inside_a_sandbox_of_the_askers_own_it_stops_as_judge_does_in_safe_2s_words_and_starts_nothing(
        machine, repo, capsys, monkeypatch):
    """Inside Codex's own sandbox `sandbox-exec` starts nothing. This command lays out and checks its
    sandbox in the asking process, as a bare `routemark judge` does, through the same call: so it
    stops there in the same words, and the user approves running it outside."""
    marker = machine / "a-check-ran"
    routemark.set_checks(repo, [f"touch {marker}"], containment="sandboxed")
    as_inside_another = ["a file could not be written inside the delegate's work area (sandbox-exec said: "
                         "sandbox_apply: Operation not permitted)"]
    monkeypatch.setattr(sandbox, "available", lambda: True)
    monkeypatch.setattr(sandbox, "what_does_not_hold", lambda *_given: list(as_inside_another))
    with pytest.raises(Refusal) as judges:  # the stop itself, as `judge`'s own call meets it
        sandbox.check_it_holds(machine / "p", machine / "w", machine / "o")
    assert cli.main(_checks(repo)) == 1
    said = capsys.readouterr().err
    assert said.strip() == cli._as_said(judges.value), said
    assert "Routemark stopped (SAFE-2)" in said and "Run the same command outside that sandbox." in said, said
    assert not marker.exists() and _left(machine) == []


def _no_room(*_given, **_named):
    raise OSError(28, "No space left on device")


def test_a_sandbox_that_cannot_be_laid_out_prints_this_command_to_run_again_filled_in(spaced, short, capsys,
                                                                                    monkeypatch):
    project_dir, _ = spaced
    routemark.set_checks(project_dir, ["true"], containment="sandboxed")
    monkeypatch.setattr(sandbox, "prepare", _no_room)
    typed = _checks(project_dir)
    assert cli.main(typed) == 2
    said = capsys.readouterr().err
    assert said.strip() == (
        "The sandbox for these checks could not be set up: [Errno 28] No space left on device. No check was "
        "started.\nFix what that names (it is usually a full disk, or permissions on Routemark's state home) "
        f"and run {_as_run(typed)}."), said
    # Words written for `judge` alone, which here would name a run and an attempt there are none of.
    assert "judge the attempt" not in said and "this run" not in said, said
    all_paste(said)
    assert _left(short, "s") == []


def test_the_same_stop_met_by_judge_prints_the_judge_command(machine, repo, capsys, monkeypatch):
    install(machine)
    routemark.set_checks(repo, ["true"], containment="open")
    account, _ = go((machine, repo))
    routemark.set_checks(repo, ["true"], containment="sandboxed")  # what the project says NOW decides
    monkeypatch.setattr(sandbox, "prepare", _no_room)
    assert cli.main(["judge", "--run", account["run"]]) == 2
    said = _flat(capsys.readouterr().err)
    assert "No check was started." in said, said
    assert f"and run `routemark judge --run {account['run']}`." in said, said


def test_a_folder_with_no_project_file_and_a_folder_inside_a_repository_are_said_as_delegation_says_them(
        machine, repo, capsys):
    assert cli.main(_checks(repo)) == 2
    assert f"{repo} has no {project.FILE}." in capsys.readouterr().err
    inside = repo / "a-folder-inside"
    inside.mkdir()
    routemark.set_checks(inside, ["true"])
    assert cli.main(_checks(inside)) == 2
    said = _flat(capsys.readouterr().err)
    assert f"is a folder inside the git repository at {repo.resolve()}, not that repository's root." in said, said
    assert not (machine / "state").exists()


# --- the command line's own words ---------------------------------------------------------------------------


def test_the_help_lists_the_command_and_says_that_nothing_requires_it_and_it_records_nothing():
    commands = next(action for action in cli._parser()._actions if getattr(action, "choices", None)
                    and "judge" in action.choices)
    assert "checks" in commands.choices
    said = _flat(commands.choices["checks"].format_help())
    assert "Nothing requires it" in said and "records nothing" in said, said
    assert "--project PROJECT the project's directory; never guessed" in said, said
    assert not re.search(r"\b[A-Z]+-[0-9]+\b", said), f"an internal id in the help: {said}"
    assert "run this project's checks now" in _flat(cli._parser().format_help())


def test_the_line_handed_to_the_skills_passes_the_skills_checker(tmp_path):
    skill = tmp_path / "a-skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text(routemark.a_skill_text(
        "a-skill", body="Run `routemark checks --project <dir>` once.\n\n```\nroutemark checks --project <dir>\n```\n"))
    report = skills.check(skill)
    assert report["failures"] == [] and report["checked"] == 2, report
