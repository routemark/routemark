"""SAFE-1, JUDGE-3, W1.4: on a sandboxed project every check, visible and hidden, runs inside a sandbox.

A check runs code the delegate wrote. In-process, against the fake harness, with
the REAL `/usr/bin/sandbox-exec`; a test that cannot have it SKIPS and says why.
Tools come from the system's own roots (`/bin/sh`, `/usr/bin/git`): a tool that
lives under the user's home is unreadable inside until its folder is on the
project's `readable` list (the founder, 2026-09-21). The last test here says
what a user sees when it is not.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import test_sandbox
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES, a_task_that_tries, what_the_fake_delegate_tried
from routemark import delegate, judge, merge, project, sandbox
from routemark.errors import Refusal
from test_delegate import contract, go, record_of  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")


def a_project(machine, repo, checks, containment="sandboxed"):
    install(machine)
    project.create(repo, containment=containment)
    (repo / project.FILE).write_text((repo / project.FILE).read_text().replace(
        "commands = []", "commands = [" + ", ".join(json.dumps(check) for check in checks) + "]"))
    return machine, repo


def hidden_file(machine, commands):
    where = machine / "hidden.toml"
    where.write_text("commands = [" + ", ".join(json.dumps(command) for command in commands) + "]\n")
    return where


def writes_to(path) -> str:
    return f"/bin/sh -c 'echo written-by-a-check > \"{path}\"'"


def _allowed_reads_in(profile: Path) -> list[str]:
    return re.findall(r'^\(allow file-read\* \(subpath "([^"]*)"\)\)$', profile.read_text(), re.M)


@needs_a_sandbox
def test_a_check_and_a_hidden_check_cannot_write_outside_the_export_on_a_sandboxed_project(machine, repo):
    visible, hidden = repo / "written-by-a-check.txt", machine / "written-by-a-hidden-check.txt"
    ready = a_project(machine, repo, [writes_to(visible), f"test -f {WHAT_THE_FAKE_DELEGATE_WRITES}",
                                      "/bin/sh -c 'echo made-by-a-check > made-inside.txt'"])
    account, _ = go(ready, hidden=hidden_file(machine, [writes_to(hidden)]))
    found = judge.capture(account["run"], say=lambda _: None)

    refused, passed, wrote_inside = found["checks"]
    assert refused["exit_code"] not in (0, None) and "Operation not permitted" in refused["output"], refused
    assert passed["exit_code"] == 0 and wrote_inside["exit_code"] == 0, found["checks"]
    (hidden_check,) = found["hidden_checks"]
    assert hidden_check["exit_code"] not in (0, None) and "Operation not permitted" in hidden_check["output"]
    assert not visible.exists() and not hidden.exists()
    assert (Path(found["export"]) / "made-inside.txt").read_text() == "made-by-a-check\n"


def test_the_same_checks_on_an_open_project_do_write_there_which_is_the_control(machine, repo):
    visible = repo / "written-by-a-check.txt"
    account, _ = go(a_project(machine, repo, [writes_to(visible)], containment="open"))
    found = judge.capture(account["run"], say=lambda _: None)
    assert [check["exit_code"] for check in found["checks"]] == [0]
    assert visible.read_text() == "written-by-a-check\n"


@needs_a_sandbox
def test_a_check_that_rewrote_a_tracked_file_is_named_and_put_back_on_a_sandboxed_project_too(machine, repo):
    """JUDGE-1 (ROU-217): the comparison is Routemark's own, after the checks, outside the sandbox."""
    rewrites = f"/bin/sh -c 'echo rewritten-by-a-check > {WHAT_THE_FAKE_DELEGATE_WRITES}'"
    reads = f"grep -q rewritten-by-a-check {WHAT_THE_FAKE_DELEGATE_WRITES}"
    account, _ = go(a_project(machine, repo, [rewrites, reads]))
    said = []
    found = judge.capture(account["run"], say=said.append)
    assert [check["exit_code"] for check in found["checks"]] == [0, 0], found["checks"]
    assert found.get("rewritten_by_checks") == [WHAT_THE_FAKE_DELEGATE_WRITES], found.get("rewritten_by_checks")
    assert any(line.startswith(f"Check 1 changed {WHAT_THE_FAKE_DELEGATE_WRITES}") for line in said), said
    assert "rewritten-by-a-check" not in (Path(found["export"]) / WHAT_THE_FAKE_DELEGATE_WRITES).read_text()


@needs_a_sandbox
def test_the_export_sits_inside_a_write_root_of_its_own_and_the_hidden_acceptance_enters_neither_directory(
        machine, repo):
    ready = a_project(machine, repo, ["true"])
    account, _ = go(ready, hidden=hidden_file(machine, ["test -f delegate-output.txt"]))
    found = judge.capture(account["run"], say=lambda _: None)
    held = machine / "state" / "work" / f"{account['run']}.checks"
    assert found["export"] == str(held / "export")
    assert sorted(p.name for p in held.iterdir()) == ["export", "home", "t"]
    assert (held / "export" / WHAT_THE_FAKE_DELEGATE_WRITES).is_file()
    assert not (machine / "state" / "work" / f"{account['run']}.judged").exists()
    # The checks' profile is Routemark's own, with the run's record, and grants no harness anything.
    profile = machine / "state" / "runs" / account["run"] / "checks" / sandbox.PROFILE
    assert set(_allowed_reads_in(profile)) == {*sandbox.SYSTEM_READ_ROOTS, str(held.resolve())}
    # JUDGE-2: the hidden half is with the record. It is in neither place a sandboxed process can
    # read, and nothing under the working area holds it.
    kept = [p for p in (machine / "state" / "work").rglob("*") if p.name == delegate.HIDDEN]
    assert kept == [] and (machine / "state" / "runs" / account["run"] / delegate.HIDDEN).is_file()
    assert found["hidden_checks"][0]["exit_code"] == 0


@needs_a_sandbox
def test_a_check_cannot_read_the_hidden_acceptance_or_the_real_repository(machine, repo):
    (repo / "kept-by-the-user.txt").write_text("the user's own\n")
    ready = a_project(machine, repo, [])
    account, _ = go(ready)
    record = machine / "state" / "runs" / account["run"]
    (record / delegate.HIDDEN).write_text(
        "commands = [" + json.dumps(f"cat {record / delegate.HIDDEN}") + ", "
        + json.dumps(f"cat {repo / 'kept-by-the-user.txt'}") + "]\n")
    found = judge.capture(account["run"], say=lambda _: None)
    for check in found["hidden_checks"]:
        assert check["exit_code"] not in (0, None) and "Operation not permitted" in check["output"], check


@needs_a_sandbox
def test_the_checks_environment_is_the_sandboxs_and_still_carries_no_inherited_git_variable(machine, repo, monkeypatch):
    monkeypatch.setenv("GIT_DIR", str(repo / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(repo))
    ready = a_project(machine, repo, ["env"])
    monkeypatch.delenv("GIT_DIR")
    monkeypatch.delenv("GIT_WORK_TREE")
    account, _ = go(ready)
    monkeypatch.setenv("GIT_DIR", str(repo / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(repo))
    found = judge.capture(account["run"], say=lambda _: None)
    said = dict(line.split("=", 1) for line in found["checks"][0]["output"].splitlines() if "=" in line)
    held = (machine / "state" / "work" / f"{account['run']}.checks").resolve()
    assert said["HOME"] == str(held / "home") and said["TMPDIR"] == str(held / "t")
    assert [name for name in said if name.startswith("GIT_")] == ["GIT_CONFIG_NOSYSTEM"], said


def _readable(repo, *paths):
    """The Controller keeps the list, in the REAL project's file, beside `containment`."""
    lines = [line for line in (repo / project.FILE).read_text().splitlines(keepends=True)
             if not line.lstrip("# ").startswith("readable =")]
    (repo / project.FILE).write_text("".join(lines).replace(
        "\n[checks]", "readable = [" + ", ".join(json.dumps(str(path)) for path in paths) + "]\n\n[checks]", 1))


@needs_a_sandbox
def test_the_projects_list_is_what_the_delegate_and_every_check_may_also_read_and_only_read(machine, repo):
    """The founder, 2026-09-21: the agreed extra read paths are an optional list in the project
    file. ONE function answers for both launches, `project.agreed_reads`. Read only, never write."""
    tools = machine / ".local" / "bin"
    tools.mkdir(parents=True)
    (tools / "a-tool").write_text("#!/bin/sh\necho the tool ran\n")
    (tools / "a-tool").chmod(0o755)
    ready = a_project(machine, repo, [f"{tools / 'a-tool'}", writes_to(tools / "written-by-a-check.txt")])
    _readable(repo, "~/.local/bin")
    task = contract(machine, "task = " + json.dumps(a_task_that_tries(
        "Write a greeting.", reads=[tools / "a-tool"], writes=[tools / "written-by-the-delegate.txt"])) + "\n")
    account, _ = go(ready, task=task, hidden=hidden_file(machine, [f"{tools / 'a-tool'}"]))
    assert what_the_fake_delegate_tried(account["copy"]) == [
        f"write {tools / 'written-by-the-delegate.txt'} refused",
        f"read {tools / 'a-tool'} ok {(tools / 'a-tool').stat().st_size} bytes"]

    found = judge.capture(account["run"], say=lambda _: None)
    ran, wrote = found["checks"]
    assert (ran["exit_code"], ran["output"]) == (0, "the tool ran"), ran
    assert wrote["exit_code"] != 0 and "Operation not permitted" in wrote["output"], wrote
    assert found["hidden_checks"][0]["exit_code"] == 0, "the hidden checks were not given the same list"
    assert sorted(p.name for p in tools.iterdir()) == ["a-tool"]

    # What each was started with is a FACT on the run: what a past run could reach is on its record.
    assert account["readable"] == [str(tools)] and found["readable"] == [str(tools)]
    kept = record_of(machine, account["run"])
    assert kept["readable"] == [str(tools)] and kept["judgement"]["readable"] == [str(tools)]


@needs_a_sandbox
def test_a_run_with_nothing_extra_to_read_records_no_such_fact(machine, repo):
    account, _ = go(a_project(machine, repo, ["true"]))
    found = judge.capture(account["run"], say=lambda _: None)
    assert "readable" not in account and "readable" not in found


@needs_a_sandbox
def test_a_list_that_cannot_be_used_stops_the_checks_before_any_starts_as_a_plain_problem(machine, repo):
    from routemark.errors import Problem
    marker = machine / "a-check-ran"
    account, _ = go(a_project(machine, repo, [f"touch {marker}"]))
    _readable(repo, machine / "no-such-folder")
    with pytest.raises(Problem) as problem:
        judge.capture(account["run"], say=lambda _: None)
    assert "is not there" in problem.value.message and "readable" in problem.value.next_action
    assert not marker.exists()


@needs_a_sandbox
def test_a_sandbox_that_refuses_at_judgement_starts_no_check_and_records_no_judgement(machine, repo, monkeypatch):
    marker = machine / "state" / "a-check-ran"
    ready = a_project(machine, repo, [f"touch {marker}"])
    account, _ = go(ready)

    def refuse(*_args, **_kwargs):
        raise Refusal("SAFE-2", "it does not hold", "report it")

    monkeypatch.setattr(sandbox, "prepare", refuse)
    with pytest.raises(Refusal):
        judge.capture(account["run"], say=lambda _: None)
    assert "judgement" not in record_of(machine, account["run"]) and not marker.exists()


@needs_a_sandbox
def test_judging_again_after_the_containment_changed_leaves_one_export_not_two(machine, repo):
    ready = a_project(machine, repo, ["true"], containment="open")
    account, _ = go(ready)
    work = machine / "state" / "work"
    judge.capture(account["run"], say=lambda _: None)
    assert (work / f"{account['run']}.judged").is_dir()
    (repo / project.FILE).write_text((repo / project.FILE).read_text().replace('"open"', '"sandboxed"'))
    found = judge.capture(account["run"], say=lambda _: None)
    assert found["export"] == str(work / f"{account['run']}.checks" / "export")
    assert not (work / f"{account['run']}.judged").exists()
    (repo / project.FILE).write_text((repo / project.FILE).read_text().replace('"sandboxed"', '"open"'))
    found = judge.capture(account["run"], say=lambda _: None)
    assert found["export"] == str(work / f"{account['run']}.judged")
    assert not (work / f"{account['run']}.checks").exists()


@needs_a_sandbox
def test_the_checks_write_root_is_taken_back_with_the_rest_of_the_working_area(machine, repo):
    account, _ = go(a_project(machine, repo, ["true"]))
    judge.capture(account["run"], say=lambda _: None)
    merge.abandon(account["run"])
    assert [p.name for p in (machine / "state" / "work").iterdir() if p.suffix != ".lock"] == []


@needs_a_sandbox
def test_what_a_user_sees_when_a_check_needs_a_tool_kept_under_their_home(machine, repo):
    """A record of what happens, not a decision. `uv`, `node`, pyenv, nvm and cargo all live under
    the home, which is unreadable inside, so until its folder is on the project's `readable` list
    such a check fails with the shell's own words and exit 126. Routemark adds no diagnosis and no
    stop (the founder, 2026-09-21): the exit code and the words are the facts a reviewer reads."""
    tool = machine / ".local" / "bin" / "a-tool"
    tool.parent.mkdir(parents=True)
    tool.write_text("#!/bin/sh\necho the tool ran\n")
    tool.chmod(0o755)
    account, _ = go(a_project(machine, repo, [f"{tool} --version", "a-tool-that-is-nowhere --version"]))
    found = judge.capture(account["run"], say=lambda _: None)
    under_the_home, nowhere = found["checks"]
    assert under_the_home["exit_code"] == 126 and "Operation not permitted" in under_the_home["output"], under_the_home
    assert nowhere["exit_code"] == 127, nowhere
