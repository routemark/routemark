"""Root cause 4 of the MacBook trial (2026-09-29): the sandbox refuses things and nobody says so.

The founder's answer: state the sandbox's refusals as the operating system recorded them, as facts,
measured first on this macOS (docs/sandbox-measurements-2026-09-29.md); when a check fails, say
which of its PATH entries are under the home; Routemark names no cause.

What was measured and is built to: macOS 27 does NOT keep a sandbox's refusals where `log show` can
find them afterwards, so they are read LIVE, with `log stream`, while the check runs; the profile's
default denial carries a mark of its own (`(with message ...)`) so that only this sandbox's
refusals are read, whatever else on the machine is refused at the same time. Real `sandbox-exec`
and the real `log`; a test that cannot have the sandbox SKIPS and says why. Nothing here reaches
the network: the port probe binds on loopback and is refused before it listens.
"""

from __future__ import annotations

import contextlib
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

import test_sandbox
from fake_harness import a_task_that_tries
from routemark import cli, judge, progress, project, sandbox
from test_delegate import contract, go, record_of  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_judge_sandboxed import a_project
from test_launcher import WITHIN, agent, short  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")

# A bind that the sandbox refuses before anything listens: nothing is ever reachable.
A_REFUSED_PORT = ("/usr/bin/perl -MIO::Socket::INET -e 'IO::Socket::INET->new(LocalAddr=>\"127.0.0.1\","
                  "LocalPort=>47311,Listen=>1) or die \"bind: $!\\n\"'")
REAL_HOME = pwd.getpwuid(os.getuid()).pw_dir


def _a_fence(tmp_path, name="a"):
    write_root, outside = tmp_path / f"{name}-w", tmp_path / f"{name}-o"
    write_root.mkdir()
    outside.mkdir()
    return sandbox.prepare(write_root, outside)


def _inside(fence, command: str) -> subprocess.CompletedProcess:
    return subprocess.run(fence.argv(["/bin/sh", "-c", command]), cwd=fence.write_root,
                          env={"PATH": "/usr/bin:/bin", "PWD": str(fence.write_root)},
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)


# --- the profile carries its own mark ------------------------------------------------------------------


def test_a_profile_given_a_mark_carries_it_on_its_default_denial_and_nothing_else_changes(tmp_path):
    plain = sandbox.profile_text(tmp_path, [])
    marked = sandbox.profile_text(tmp_path, [], mark="routemark-0123456789abcdef")
    assert '(deny default (with message "routemark-0123456789abcdef"))' in marked.splitlines(), marked
    assert marked.replace('(deny default (with message "routemark-0123456789abcdef"))', "(deny default)") == plain


@needs_a_sandbox
def test_each_prepared_sandbox_has_a_mark_of_its_own(tmp_path):
    first, second = _a_fence(tmp_path, "a"), _a_fence(tmp_path, "b")
    marks = [re.findall(r'\(deny default \(with message "(routemark-[0-9a-f]{16})"\)\)', fence.profile.read_text())
             for fence in (first, second)]
    assert [len(found) for found in marks] == [1, 1] and marks[0] != marks[1], marks


# --- what macOS recorded, read live ------------------------------------------------------------------------


@needs_a_sandbox
def test_what_the_sandbox_refused_is_read_as_macos_recorded_it_the_read_and_the_port(tmp_path):
    fence = _a_fence(tmp_path)
    kept = tmp_path / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    watch = sandbox.watching(fence)
    done = _inside(fence, f"/bin/cat {kept}; {A_REFUSED_PORT}")
    refused = watch.ended(read=True)
    assert done.returncode != 0, done
    assert "could_not_read" not in refused, refused
    seen = {(one["operation"], one["target"]) for one in refused["recorded"]}
    assert ("file-read-data", str(kept.resolve())) in seen, refused
    assert any(operation == "network-bind" and target.endswith(":47311") for operation, target in seen), refused
    assert all(isinstance(one["pid"], int) and one["process"] for one in refused["recorded"]), refused


@needs_a_sandbox
def test_another_sandboxs_refusals_at_the_same_time_are_not_this_ones(tmp_path):
    ours, theirs = _a_fence(tmp_path, "ours"), _a_fence(tmp_path, "theirs")
    mine, not_mine = tmp_path / "read-by-ours.txt", tmp_path / "read-by-theirs.txt"
    mine.write_text("x\n")
    not_mine.write_text("y\n")
    watch = sandbox.watching(ours)
    _inside(theirs, f"/bin/cat {not_mine}")
    _inside(ours, f"/bin/cat {mine}")
    refused = watch.ended(read=True)
    targets = {one["target"] for one in refused["recorded"]}
    assert str(mine.resolve()) in targets and str(not_mine.resolve()) not in targets, refused


@needs_a_sandbox
def test_nothing_is_read_unless_asked_and_the_reader_is_gone_either_way(tmp_path):
    fence = _a_fence(tmp_path)
    watch = sandbox.watching(fence)
    _inside(fence, f"/bin/cat {tmp_path / 'nothing-here'}")
    assert watch.ended(read=False) is None
    assert watch.reader_ended()


def _until_the_watch_has_read(watch, how_many: int) -> None:
    """Wait, polled and bounded at 60 seconds, until the watch's one reader has taken in `how_many` refusals.

    Kept or counted, the way `ended` will report them. Under heavy load the closing test refusal can be
    counted before the last real one arrives (`docs/parking-lot.md`, 0.1.0b10's five small ones, item 1),
    so a test about what is kept waits for what it made to be read before it ends the watch. It only
    looks, under the watch's own lock: the pipe is drained by the watch's reader alone. It never fails
    by itself: at the bound the test's own assertions say what was read.
    """
    give_up = time.monotonic() + WITHIN
    while time.monotonic() < give_up:
        with watch._changed:
            if watch._kept.reports >= how_many:
                return
        time.sleep(0.05)


@needs_a_sandbox
def test_what_is_kept_is_bounded_and_says_how_much_more_there_was(tmp_path, monkeypatch):
    # The watch waits on the thing itself, Routemark's own test refusal shown in the record, polled; its
    # bounds (10 seconds to attach, 5 for the closing one) are the product's, for a check. This test is
    # about what is KEPT, so here those waits get the 60 that only ends a hung test (AGENTS.md), and
    # nothing is asserted about speed: it failed once in a whole-suite run while worktrees were being
    # deleted beside it (the overnight of 2026-10-02, triage row 49).
    monkeypatch.setattr(sandbox, "_OPENING_SECONDS", WITHIN)
    monkeypatch.setattr(sandbox, "_CLOSING_SECONDS", WITHIN)
    fence = _a_fence(tmp_path)
    made = sandbox.REFUSALS_KEPT + 5
    for n in range(made):
        (tmp_path / f"refused-{n}.txt").touch()
    names = " ".join(str(tmp_path / f"refused-{n}.txt") for n in range(made))
    watch = sandbox.watching(fence)
    _inside(fence, f"for f in {names}; do /bin/cat $f 2>/dev/null; done; exit 1")
    _until_the_watch_has_read(watch, made)
    refused = watch.ended(read=True)
    assert "could_not_read" not in refused, refused
    assert len(refused["recorded"]) == sandbox.REFUSALS_KEPT, refused
    assert refused["not_kept"] >= 5, refused


@needs_a_sandbox
def test_a_refused_path_is_kept_redacted(tmp_path):
    fence = _a_fence(tmp_path)
    key = "ghp_" + "".join(str((i * 7) % 10) for i in range(36))  # a synthetic placeholder's shape
    planted = tmp_path / key
    planted.write_text("x\n")
    watch = sandbox.watching(fence)
    _inside(fence, f"/bin/cat '{planted}'")
    refused = watch.ended(read=True)
    assert refused["recorded"], refused
    assert key not in json.dumps(refused), refused


@needs_a_sandbox
def test_when_the_record_cannot_be_read_that_is_said_and_nothing_else_changes(tmp_path, monkeypatch):
    fence = _a_fence(tmp_path)
    monkeypatch.setattr(sandbox, "LOG", str(tmp_path / "no-such-log"))
    watch = sandbox.watching(fence)
    done = _inside(fence, "exit 3")
    refused = watch.ended(read=True)
    assert done.returncode == 3
    assert set(refused) == {"could_not_read"} and refused["could_not_read"], refused
    said = " ".join(sandbox.refusals_said(refused))
    assert "could not be read" in said and "no-such-log" in said, said


def test_the_words_state_facts_and_name_no_cause():
    recorded = {"recorded": [{"process": "perl", "pid": 41, "operation": "network-bind",
                              "target": "local:*:47311", "times": 1}], "not_kept": 2}
    said = sandbox.refusals_said(recorded)
    assert "Routemark names no cause" in said[0], said
    assert any("perl (41) network-bind local:*:47311" in line for line in said), said
    assert any("2 more" in line for line in said), said
    assert sandbox.refusals_said({"recorded": [], "not_kept": 0}) == [
        "macOS recorded no refusal by the sandbox while it ran."]


# --- PATH entries under the home -----------------------------------------------------------------------------


def test_the_path_entries_under_the_home_are_named_in_order_and_nothing_else():
    path = os.pathsep.join([f"{REAL_HOME}/.local/bin", "/usr/bin", f"{REAL_HOME}/.nvm/versions/node/bin",
                            REAL_HOME + "-other/bin", "", "relative/bin", f"{REAL_HOME}/.local/bin"])
    assert sandbox.under_the_home(path) == [f"{REAL_HOME}/.local/bin", f"{REAL_HOME}/.nvm/versions/node/bin"]
    assert sandbox.under_the_home("/usr/bin:/bin") == []


# --- a check on a sandboxed project -------------------------------------------------------------------------


@needs_a_sandbox
def test_a_failed_check_on_a_sandboxed_project_records_what_macos_recorded_and_the_home_path_entries(
        machine, repo, monkeypatch):
    (repo / "kept-by-the-user.txt").write_text("the user's own\n")
    monkeypatch.setenv("PATH", f"{REAL_HOME}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    ready = a_project(machine, repo, [f"cat {repo / 'kept-by-the-user.txt'}; {A_REFUSED_PORT}"])
    account, _ = go(ready)
    found = judge.capture(account["run"], say=lambda _: None)
    (check,) = found["checks"]
    assert check["exit_code"] not in (0, None), check
    seen = {(one["operation"], one["target"]) for one in check["refused_by_the_sandbox"]["recorded"]}
    assert ("file-read-data", str((repo / "kept-by-the-user.txt").resolve())) in seen, check
    assert any(operation == "network-bind" for operation, _ in seen), check
    assert check["path_under_your_home"][0] == f"{REAL_HOME}/.routemark-test-not-there/bin", check


@needs_a_sandbox
def test_a_failed_check_that_was_refused_nothing_says_macos_recorded_none(machine, repo):
    """Its shell is handed the export as its working directory's name too. Given the caller's
    `PWD` (Routemark's own directory, under the home), `sh` looks it up first and is refused: every
    failed check would then carry a refusal that had nothing to do with it."""
    account, _ = go(a_project(machine, repo, ["exit 3"]))
    (check,) = judge.capture(account["run"], say=lambda _: None)["checks"]
    assert check["exit_code"] == 3
    assert check["refused_by_the_sandbox"] == {"recorded": [], "not_kept": 0, "by_kind": {}}, check


@needs_a_sandbox
def test_a_passing_check_that_was_refused_nothing_records_that_and_no_path_entries(machine, repo, monkeypatch):
    """macOS's record is read for every sandboxed check (the founder's 2 A, 2026-10-08), so one that passed
    and was refused nothing says so too; the PATH entries stay a failed check's alone."""
    # What the record held is compared whole, so the watch's two waits get the bound that only ends a hung
    # test: at 5 seconds a loaded machine can add "incomplete" to it.
    monkeypatch.setattr(sandbox, "_OPENING_SECONDS", WITHIN)
    monkeypatch.setattr(sandbox, "_CLOSING_SECONDS", WITHIN)
    monkeypatch.setenv("PATH", f"{REAL_HOME}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    account, _ = go(a_project(machine, repo, ["true"]))
    (check,) = judge.capture(account["run"], say=lambda _: None)["checks"]
    assert check["exit_code"] == 0
    assert check.get("refused_by_the_sandbox") == {"recorded": [], "not_kept": 0, "by_kind": {}}, check
    assert "path_under_your_home" not in check, check


def test_a_failed_check_on_an_open_project_records_neither(machine, repo, monkeypatch):
    monkeypatch.setenv("PATH", f"{REAL_HOME}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    account, _ = go(a_project(machine, repo, ["exit 3"], containment="open"))
    (check,) = judge.capture(account["run"], say=lambda _: None)["checks"]
    assert check["exit_code"] == 3
    assert "refused_by_the_sandbox" not in check and "path_under_your_home" not in check, check


@needs_a_sandbox
def test_judge_prints_the_refusals_and_the_home_path_entries_beside_the_exit_code(machine, repo, monkeypatch, capsys):
    monkeypatch.setenv("PATH", f"{REAL_HOME}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    account, _ = go(a_project(machine, repo, [A_REFUSED_PORT]))
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    after = said[said.index("check 1 ("):]
    assert "Routemark names no cause" in after, said
    assert re.search(r"perl \(\d+\) network-bind local:\*:47311", after), said
    assert f"{REAL_HOME}/.routemark-test-not-there/bin" in after, said


# --- the fix skill's signs -----------------------------------------------------------------------------------


def test_the_fix_skill_names_a_crash_and_a_refused_port_among_the_signs():
    text = (Path(sandbox.__file__).parent / "shipped" / "routemark-fix" / "SKILL.md").read_text()
    section = text[text.index("## On a sandboxed project"):text.index("## Retry")]
    assert "139" in section and "Segmentation fault" in section, section
    assert "network-bind" in section, section
    assert "There is no log line" not in section, section


# --- the reader never outlives the process that started it ---------------------------------------------------

# A process that starts a watch, says the reader's process group, and then waits to be killed.
_STARTS_A_WATCH_AND_WAITS = """
import sys, time
from pathlib import Path
from routemark import sandbox
fence = sandbox.prepare(Path(sys.argv[1]), Path(sys.argv[2]))
watch = sandbox.watching(fence)
print(watch._stream.pid, flush=True)
time.sleep(120)
"""


def _a_group_is_gone(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


@needs_a_sandbox
@pytest.mark.parametrize("how", [signal.SIGKILL, signal.SIGTERM])
def test_the_reader_does_not_outlive_the_process_that_started_it_however_that_ends(tmp_path, how):
    """SIGKILL, or a SIGTERM to a command with no handler (`judge`): no `finally` runs, and a reader in
    a session of its own used to run for good."""
    write_root, outside = tmp_path / "w", tmp_path / "o"
    write_root.mkdir()
    outside.mkdir()
    starter = subprocess.Popen([sys.executable, "-c", _STARTS_A_WATCH_AND_WAITS, str(write_root), str(outside)],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    pgid = None
    try:
        pgid = int(starter.stdout.readline())
        assert not _a_group_is_gone(pgid), "the reader was not running to begin with"
        starter.send_signal(how)
        starter.wait(timeout=60)
        ends = time.monotonic() + 60
        while not _a_group_is_gone(pgid) and time.monotonic() < ends:
            time.sleep(0.1)
        assert _a_group_is_gone(pgid), "the reader outlived the process that started it"
    finally:
        if starter.poll() is None:
            starter.kill()
        if pgid is not None:
            with contextlib.suppress(OSError):
                os.killpg(pgid, signal.SIGKILL)


# --- a delegate on a sandboxed project (the delegate half of root cause 4) ------------------------------------


def _fenced(machine, repo):
    install(machine)
    project.create(repo, containment="sandboxed")
    return machine, repo


def _a_task(machine, reads=(), exit_code=None):
    text = a_task_that_tries("Write a greeting.", reads=reads)
    if exit_code is not None:
        text += f"\nfake-delegate: exit {exit_code}"
    return contract(machine, "task = " + json.dumps(text) + "\n")


def _watched(monkeypatch) -> list:
    """Every watch made from here on, so a test can see its reader has gone."""
    made, honest = [], sandbox.watching

    def keeping(*args, **kwargs):
        made.append(honest(*args, **kwargs))
        return made[-1]

    monkeypatch.setattr(sandbox, "watching", keeping)
    return made


@needs_a_sandbox
def test_a_failed_sandboxed_delegate_records_what_macos_recorded_and_the_home_path_entries(machine, repo, monkeypatch):
    kept = repo / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    monkeypatch.setenv("PATH", f"{REAL_HOME}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    watches = _watched(monkeypatch)
    account, _ = go(_fenced(machine, repo), task=_a_task(machine, reads=[kept], exit_code=1))
    assert account["exit_code"] == 1, account.get("exit_code")
    record = record_of(machine, account["run"])
    refused = record.get("refused_by_the_sandbox")
    assert isinstance(refused, dict) and "could_not_read" not in refused, refused
    seen = {(one["operation"], one["target"]) for one in refused["recorded"]}
    assert ("file-read-data", str(kept.resolve())) in seen, refused
    assert record.get("path_under_your_home", [None])[0] == f"{REAL_HOME}/.routemark-test-not-there/bin", record
    assert watches and all(watch.reader_ended() for watch in watches), "the reader outlived the run"

    said = "\n".join(progress.evidence_said(progress.read(account["run"])))
    assert "Routemark names no cause" in said, said
    assert str(kept.resolve()) in said, said
    assert f"{REAL_HOME}/.routemark-test-not-there/bin" in said, said


@needs_a_sandbox
def test_a_sandboxed_delegate_that_did_not_fail_has_its_record_read_too_and_its_reader_is_gone(machine, repo, monkeypatch):
    """Read for every sandboxed attempt (the founder's 2 A, 2026-10-08); the PATH entries stay a failure's alone."""
    kept = repo / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    monkeypatch.setenv("PATH", f"{REAL_HOME}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    watches = _watched(monkeypatch)
    account, _ = go(_fenced(machine, repo), task=_a_task(machine, reads=[kept]))
    assert account["exit_code"] == 0
    record = record_of(machine, account["run"])
    assert isinstance(record.get("refused_by_the_sandbox"), dict) and "path_under_your_home" not in record, record
    assert len(watches) == 1 and watches[0].reader_ended(), "no watch was made, or its reader outlived the run"


def test_a_failed_delegate_on_an_open_project_records_neither(machine, repo, monkeypatch):
    monkeypatch.setenv("PATH", f"{REAL_HOME}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    install(machine)
    project.create(repo)
    account, _ = go((machine, repo), task=_a_task(machine, exit_code=1))
    assert account["exit_code"] == 1
    record = record_of(machine, account["run"])
    assert "refused_by_the_sandbox" not in record and "path_under_your_home" not in record, record


@needs_a_sandbox
def test_a_watch_keeps_the_latest_refusals_and_counts_by_kind_the_ones_it_let_go(tmp_path, monkeypatch):
    """A harness is refused harmless things from its first second, and a check usually stops at its failure:
    what bears on how either ended is nearest its end. So a watch keeps the LATEST, a check's as a delegate's
    (the founder's 9 A, 2026-10-08), and what it let go is counted by kind (tests/test_b25_refusals_kept.py)."""
    monkeypatch.setattr(sandbox, "_OPENING_SECONDS", WITHIN)
    monkeypatch.setattr(sandbox, "_CLOSING_SECONDS", WITHIN)
    fence = _a_fence(tmp_path)
    many = sandbox.REFUSALS_KEPT + 5
    for n in range(many):
        (tmp_path / f"refused-{n}.txt").touch()
    names = " ".join(str(tmp_path / f"refused-{n}.txt") for n in range(many))
    watch = sandbox.watching(fence)
    _inside(fence, f"for f in {names}; do /bin/cat $f 2>/dev/null; done; exit 1")
    _until_the_watch_has_read(watch, many)
    refused = watch.ended(read=True)
    targets = [one["target"] for one in refused["recorded"]]
    assert targets == [str((tmp_path / f"refused-{n}.txt").resolve()) for n in range(5, many)], refused
    assert refused["not_kept"] == 5 and refused["by_kind"] == {"file-read-data": many}, refused
    assert sandbox.refusals_said(refused)[-1] == "  and 5 more not kept: 5 file-read-data", refused


@needs_a_sandbox
def test_through_the_launcher_a_failed_sandboxed_delegate_records_what_macos_recorded(agent, short):
    """The launcher's child rebuilds the sandbox from the profile kept with the run's record, and the
    watch reads its mark from that same file: no new launch key is needed, and none is added."""
    _, home, _ = agent
    install(short)
    repo = short / "r"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(short / "h"),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)
    project.create(repo, containment="sandboxed")
    kept = short / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    done = subprocess.run([sys.executable, "-m", "routemark", "delegate", "--project", str(repo),
                           "--task", str(_a_task(short, reads=[kept], exit_code=1)), "--harness", "opencode",
                           "--provider", "fakeprovider", "--model", "fake-model"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    said = done.stdout + done.stderr
    (record,) = [json.loads(path.read_text()) for path in (home / "runs").glob("*/run.json")]
    assert record.get("launcher"), f"the run did not go through the launcher: {said}"
    assert record.get("exit_code") == 1, said
    seen = {(one["operation"], one["target"]) for one in record["refused_by_the_sandbox"]["recorded"]}
    assert ("file-read-data", str(kept.resolve())) in seen, record["refused_by_the_sandbox"]
    assert "Routemark names no cause" in said and str(kept.resolve()) in said, said
