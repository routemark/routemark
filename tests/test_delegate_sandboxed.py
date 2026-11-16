"""SAFE-1, W1.3: on a sandboxed project the delegate is laid out, fenced and launched inside the sandbox.

In-process, against the fake harness, with the REAL `/usr/bin/sandbox-exec`: a
profile that was only ever read as text proves nothing about what the operating
system does with it. A test that needs it and cannot have it SKIPS and says
why. The guarantee tests, through the command line, are in `tests/charter/test_sandbox_guarantees.py`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import test_sandbox
from fake_harness import (WHAT_THE_FAKE_DELEGATE_WRITES, a_task_that_tries, sessions_a_sandboxed_harness_has,
                          what_a_sandboxed_harness_logged, what_the_fake_delegate_tried)
from routemark import judge, merge, project, sandbox
from routemark.delegate import ASKING, STANDING
from routemark.errors import Problem, Refusal
from routemark.harnesses import opencode
from test_delegate import again, contract, go, record_of, reviewed  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")


@pytest.fixture
def fenced(machine, repo):
    install(machine)
    project.create(repo, containment="sandboxed")
    return machine, repo


def box_of(machine, run_id) -> Path:
    return machine / "state" / "work" / f"{run_id}.box"


# --- an open project never comes here ------------------------------------------------------------


def test_an_open_project_never_reaches_the_sandbox_module(machine, repo, monkeypatch):
    """Open projects are untouched by all of this: not asked whether there is a sandbox, not laid
    out differently, not said anything new to, and their checks run as they always did."""
    def never(*_args, **_kwargs):
        raise AssertionError("an open project reached the sandbox module")

    for name in ("available", "prepare", "check_it_holds", "profile_text"):
        monkeypatch.setattr(sandbox, name, never)
    install(machine)
    project.create(repo)
    (repo / project.FILE).write_text((repo / project.FILE).read_text().replace(
        "commands = []", 'commands = ["test -f delegate-output.txt"]'))
    account, said = go((machine, repo))
    assert account["copy"] == str((machine / "state" / "work" / account["run"]).resolve())
    assert not box_of(machine, account["run"]).exists()
    assert not [line for line in said if "sandbox" in line.lower() and "open" not in line.lower()], said
    found = judge.capture(account["run"], say=lambda _: None)
    assert [check["exit_code"] for check in found["checks"]] == [0]
    assert found["export"] == str(machine / "state" / "work" / f"{account['run']}.judged")


# --- the layout, and the launch ------------------------------------------------------------------


@needs_a_sandbox
def test_a_sandboxed_run_is_laid_out_with_the_copy_inside_a_write_root_and_the_profile_outside_it(fenced):
    machine, _ = fenced
    account, _ = go(fenced)
    box = box_of(machine, account["run"]).resolve()
    assert account["copy"] == str(box / "copy") and account["copy_of"] == account["run"]
    # `ask` is the folder the delegate asks its Controller through (OBS-4): beside the copy, never in it.
    assert sorted(p.name for p in box.iterdir()) == ["ask", "copy", "home", "t"]
    assert (machine / "state" / "runs" / account["run"] / sandbox.PROFILE).is_file(), \
        "the profile is kept with the run's record, outside what the delegate can write"
    assert not (machine / "state" / "work" / account["run"]).exists(), "an open layout was made as well"

    # It ran, inside, in its copy, and believed it was there (PWD): the fake says where it was.
    assert "diagnosis" not in account and account["exit_code"] == 0, account
    assert (box / "copy" / WHAT_THE_FAKE_DELEGATE_WRITES).is_file()
    logged = what_a_sandboxed_harness_logged(box / "home")
    assert f"cwd={box / 'copy'}\n" in logged, logged
    assert not (machine / "bin" / "harness.log").exists(), "the harness wrote beside its own script: it was not inside"


@needs_a_sandbox
def test_the_operating_system_refuses_a_sandboxed_delegates_write_outside_its_copy(fenced):
    machine, repo = fenced
    outside = [repo / "written-by-the-delegate.txt", machine / "written-into-the-home.txt"]
    task = contract(machine, "task = " + json.dumps(a_task_that_tries("Write a greeting.", writes=outside)) + "\n")
    account, _ = go(fenced, task=task)
    assert what_the_fake_delegate_tried(account["copy"]) == [f"write {path} refused" for path in outside]
    assert not any(path.exists() for path in outside)


@needs_a_sandbox
def test_the_sandbox_is_prepared_before_there_is_a_copy_and_before_anything_is_started(fenced, monkeypatch):
    machine, _ = fenced
    seen, honest = [], sandbox.prepare

    def watch(write_root, outside, **kwargs):
        seen.append({"copy": (Path(write_root) / "copy").exists(),
                     "started": bool(list(machine.rglob("harness.log"))),
                     "record": (Path(outside) / "run.json").is_file(),
                     "executable": kwargs.get("executable"), "reach": sorted(kwargs.get("reach") or {})})
        return honest(write_root, outside, **kwargs)

    monkeypatch.setattr(sandbox, "prepare", watch)
    go(fenced)
    assert seen == [{"copy": False, "started": False, "record": True,
                     "executable": str(machine / "bin" / "opencode"),
                     "reach": ["environment", "links", "login", "not_in_an_image", "read_at_the_top", "settings",
                               "settings_files", "unreadable"]}], seen


@needs_a_sandbox
def test_the_private_home_never_becomes_part_of_the_judged_result(fenced):
    machine, _ = fenced
    account, _ = go(fenced)
    found = judge.capture(account["run"], say=lambda _: None)
    assert found["changed"] == [WHAT_THE_FAKE_DELEGATE_WRITES], found["changed"]


# --- a chain of attempts keeps one write root, one copy, one private home ------------------------


@needs_a_sandbox
def test_a_chain_keeps_the_first_attempts_write_root_copy_and_private_home(fenced):
    machine, _ = fenced
    first = reviewed(fenced)
    box = box_of(machine, first["run"]).resolve()
    (session,) = sessions_a_sandboxed_harness_has(box / "home")

    second, said = again(fenced, first)
    assert second["resumed"] is True and second["session"] == session, (second, said)
    assert second["copy"] == first["copy"] == str(box / "copy")
    assert second["copy_of"] == first["run"]
    assert sessions_a_sandboxed_harness_has(box / "home") == [session], "the session was not continued in place"
    assert not box_of(machine, second["run"]).exists(), "a second write root was made for the same chain"
    # Each attempt's profile is kept with its own record.
    for attempt in (first, second):
        assert (machine / "state" / "runs" / attempt["run"] / sandbox.PROFILE).is_file()
    assert record_of(machine, first["run"])["resumed_as"] == second["run"]


@needs_a_sandbox
def test_a_chain_that_began_open_gets_a_fresh_fenced_copy_when_the_project_has_become_sandboxed(machine, repo):
    install(machine)
    project.create(repo)
    # Inside the sandbox the fake cannot read its settings and writes its usual file, so the first
    # attempt's work, in a file of another name, is in the second copy only if the copy started with it.
    (machine / "bin" / "fake.conf").write_text("version=999.0.0\nwrites=first.txt\n")
    first = reviewed((machine, repo))
    (repo / project.FILE).write_text((repo / project.FILE).read_text().replace('"open"', '"sandboxed"'))

    second, said = again((machine, repo), first)
    assert second["resumed"] is False
    assert second["copy"] == str(box_of(machine, second["run"]).resolve() / "copy")
    assert any("sandbox" in line and "fresh" in line.lower() for line in said), said
    # DELEG-8 (the founder, 2026-10-07): the judged result's files are in the copy inside the new
    # chain's box, which is the one the delegate is started in.
    assert (Path(second["copy"]) / "first.txt").read_text() == "written by the fake delegate\n"
    assert (Path(second["copy"]) / WHAT_THE_FAKE_DELEGATE_WRITES).is_file(), "the sandboxed attempt did no work"
    assert second["start_commit"] == first["start_commit"]


# --- what ends a sandboxed attempt before it starts, and what that leaves -----------------------


def test_a_harness_whose_adapter_cannot_say_what_it_must_reach_is_a_plain_problem_and_nothing_is_kept(
        fenced, monkeypatch):
    import shutil
    from pathlib import Path

    from routemark import delegate
    from routemark.harnesses import opencode, prime
    machine, repo = fenced
    # Prime's adapter answers since the Pi round (track M); the "no function" half takes it away and installs
    # the fake Prime, so the harness is found and the stop is the one for an adapter with no function.
    monkeypatch.delattr(prime, "inside_a_sandbox")
    shutil.copy2(Path(__file__).parent / "fakes" / "bin" / "prime-agent", machine / "bin" / "prime-agent")
    (machine / "bin" / "fake-prime.conf").write_text("")
    with pytest.raises(Problem) as no_function:
        delegate.run(repo, contract(machine), "prime", "p", "m", say=lambda _: None)
    monkeypatch.setattr(opencode, "inside_a_sandbox", lambda _executable: None)
    with pytest.raises(Problem) as no_answer:
        go(fenced)
    for problem, name in ((no_function, "prime"), (no_answer, "opencode")):
        assert name in problem.value.message and "sandbox" in problem.value.message
        assert "harness" in problem.value.next_action and "open" in problem.value.next_action
    assert not (machine / "state").exists(), "something was kept for an attempt that could not begin"
    assert not list(machine.rglob("harness.log"))


@needs_a_sandbox
def test_an_adapters_launch_sentences_are_said_after_the_sandboxs_own_through_the_remover(fenced, monkeypatch):
    """The contract's "said" (the founder's 5 C of 2026-10-19): an adapter's sentences about what the harness
    also reads that the sandbox does not show are printed at launch, after the sandbox's lines, each through
    the credential remover; nothing is granted by them."""
    from routemark.harnesses import opencode
    real = opencode.inside_a_sandbox
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2

    def with_sentences(executable):
        return {**real(executable), "said": [f"The harness also reads /somewhere/shared, not shown; key {key}."]}

    monkeypatch.setattr(opencode, "inside_a_sandbox", with_sentences)
    _, said = go(fenced)
    (line,) = [line for line in said if "also reads /somewhere/shared" in line]
    assert key not in line and "[removed]" in line
    assert said.index(line) > max(i for i, s in enumerate(said) if s.startswith("Sandboxed:"))


@needs_a_sandbox
def test_a_directory_the_sandbox_cannot_make_is_a_plain_problem_and_the_attempt_leaves_nothing(fenced, monkeypatch):
    machine, _ = fenced

    def cannot(*_args, **_kwargs):
        raise PermissionError(13, "Permission denied", "somewhere")

    monkeypatch.setattr(sandbox, "prepare", cannot)
    with pytest.raises(Problem) as problem:
        go(fenced)
    assert "sandbox" in problem.value.message and "Permission denied" in problem.value.message
    assert list((machine / "state" / "runs").iterdir()) == [], "a record was left for a run that never started"
    assert [p.name for p in (machine / "state" / "work").iterdir() if p.suffix != ".lock"] == []
    assert not list(machine.rglob("harness.log"))


@needs_a_sandbox
def test_a_sandbox_that_does_not_hold_refuses_before_anything_is_started_and_leaves_nothing(
        machine, repo, monkeypatch):
    """Made to fail honestly: the state home sits inside the harness's own settings directory, which
    the adapter asks to read, so the sentinel beside the profile is readable from inside."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(machine / "cfg"))
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine / "cfg" / "opencode" / "state"))
    install(machine)
    project.create(repo, containment="sandboxed")
    with pytest.raises(Refusal) as refused:
        go((machine, repo))
    assert refused.value.requirement == "SAFE-2"
    home = machine / "cfg" / "opencode" / "state"
    assert list((home / "runs").iterdir()) == []
    assert [p.name for p in (home / "work").iterdir() if p.suffix != ".lock"] == []
    assert not list(machine.rglob("harness.log")) and not list(machine.rglob(WHAT_THE_FAKE_DELEGATE_WRITES))


@needs_a_sandbox
def test_a_continuation_the_sandbox_refuses_leaves_the_earlier_attempt_as_it_was(fenced, monkeypatch):
    machine, _ = fenced
    first = reviewed(fenced)
    before, honest = record_of(machine, first["run"]), sandbox.prepare

    def refuse(*_args, **_kwargs):
        raise Refusal("SAFE-2", "it does not hold", "report it")

    monkeypatch.setattr(sandbox, "prepare", refuse)
    with pytest.raises(Refusal):
        again(fenced, first)
    assert record_of(machine, first["run"]) == before, "the earlier run was told it had been carried on"
    assert [p.name for p in (machine / "state" / "runs").iterdir()] == [first["run"]]
    monkeypatch.setattr(sandbox, "prepare", honest)
    second, _ = again(fenced, first)
    assert second["resumed"] is True


# --- taking the working area back ----------------------------------------------------------------


@needs_a_sandbox
def test_abandoning_a_sandboxed_attempt_takes_the_whole_write_root_back(fenced):
    machine, _ = fenced
    account, _ = go(fenced)
    judge.capture(account["run"], say=lambda _: None)
    merge.abandon(account["run"])
    left = [p.name for p in (machine / "state" / "work").iterdir() if p.suffix != ".lock"]
    assert left == [], left
    assert record_of(machine, account["run"])["reclaimed"]["credential_scan"]["complete"] is True


@needs_a_sandbox
def test_the_views_over_the_working_area_find_a_sandboxed_attempts_copy(fenced):
    machine, _ = fenced
    account, _ = go(fenced)
    assert judge.where_the_copy_is(account["run"], record_of(machine, account["run"])) == Path(account["copy"])
    (row,) = merge.sessions()
    assert row["copy_gone"] is False
    done = merge.clean_up(say=lambda _: None)
    assert done == {"reclaimed": [], "removed": [], "found": []}, "clean-up took a live sandboxed attempt's work"
    assert Path(account["copy"]).is_dir()


# --- W1.6: what is SAID, briefly, when a sandboxed delegation starts -------------------------------


@needs_a_sandbox
def test_a_sandboxed_delegation_says_briefly_what_the_sandbox_does_and_does_not_cover(fenced):
    machine, repo = fenced
    tools = machine / ".local" / "bin"
    tools.mkdir(parents=True)
    (repo / project.FILE).write_text((repo / project.FILE).read_text().replace(
        "\n[checks]", 'readable = ["~/.local/bin"]\n\n[checks]', 1))
    _, said = go(fenced)
    (brief,) = [line for line in said if line.startswith("Sandboxed:")]
    for words in ("only its copy", "internet", "leave this machine", "token in your environment", "localhost",
                  "listen on a port", "global instructions and skills", "cannot save the new one",
                  "its background service's file is not",
                  f"{machine}/.local/share/opencode/auth.json", f"{machine}/.config/opencode", str(tools)):
        assert words in brief, (words, brief)
    assert said.index(brief) > [n for n, line in enumerate(said) if line.startswith("Run ")][0]
    # One place holds the words: what `project add` says and what this says come from it.
    assert brief in sandbox.what_is_said({"opencode": {"login": [f"{machine}/.local/share/opencode/auth.json"],
                                                       "settings": [f"{machine}/.config/opencode",
                                                                    f"{machine}/.cache/opencode/models.json"],
                                                       "unreadable": [f"{machine}/.config/opencode/service.json"]}},
                                         readable=[str(tools)], starting="opencode")


@needs_a_sandbox
def test_a_readable_list_under_the_checks_header_is_said_to_grant_nothing(fenced):
    """ROU-69: TOML gives a key below `[checks]` to that table, so the list became `checks.readable`,
    granted nothing and said nothing. A note, never a stop and never a Problem."""
    machine, repo = fenced
    (repo / project.FILE).write_text((repo / project.FILE).read_text() + '\nreadable = ["~/.local/bin"]\n')
    _, said = go(fenced)
    (note,) = [line for line in said if "under [checks]" in line]
    assert "grants nothing" in note and "above the [checks] line" in note, note


@needs_a_sandbox
def test_a_readable_list_in_its_place_is_not_warned_about(fenced):
    machine, repo = fenced
    (machine / ".local" / "bin").mkdir(parents=True)
    (repo / project.FILE).write_text((repo / project.FILE).read_text().replace(
        "\n[checks]", 'readable = ["~/.local/bin"]\n\n[checks]', 1))
    _, said = go(fenced)
    assert not [line for line in said if "under [checks]" in line]


# --- W1.5 (a): the contract tells a sandboxed delegate where it is ---------------------------------

# Every contract, open or sandboxed, carries the paragraph that says how to ask the Controller something
# (OBS-4, `delegate.ASKING`), just before the closing line, and before it what the run's harness says a
# delegate must know about it (F36: these runs are OpenCode's, whose adapter says one). And right after
# the contract's own parts, the standing rules Routemark says to every delegate itself (`delegate.STANDING`,
# the founder, 2026-09-30). Otherwise an open run's is as it always was.
THE_CONTRACT_AS_WRITTEN = ("Add a greeting.\n\nIntended scope: src/greet.py.\n\nThe work is accepted when:\n"
                           "- pytest passes\n\nAllowed: no installs")
THE_CLOSING_LINE = "Work only in the current directory. When you have finished, say what you did."
THE_HARNESS_SAYS = opencode.told_to_the_delegate()
THE_OPEN_CONTRACT = (f"{THE_CONTRACT_AS_WRITTEN}\n\n{STANDING}\n\n{THE_HARNESS_SAYS}\n\n{ASKING}\n\n"
                     f"{THE_CLOSING_LINE}")
A_CONTRACT = ('task = "Add a greeting."\nscope = ["src/greet.py"]\nacceptance = ["pytest passes"]\n'
              'allowed = "no installs"\n')


def _the_task_handed_over(log: str) -> str:
    return log.split("task=", 1)[1].rstrip("\n")


def test_an_open_runs_contract_is_unchanged_byte_for_byte(machine, repo):
    install(machine)
    project.create(repo)
    go((machine, repo), task=contract(machine, A_CONTRACT))
    assert _the_task_handed_over((machine / "bin" / "harness.log").read_text()) == THE_OPEN_CONTRACT


@needs_a_sandbox
def test_a_sandboxed_runs_contract_says_where_the_delegate_is_and_what_to_do_when_something_is_denied(fenced):
    from routemark import delegate
    account, _ = go(fenced, task=contract(fenced[0], A_CONTRACT))
    handed = _the_task_handed_over(what_a_sandboxed_harness_logged(Path(account["copy"]).parent / "home"))
    assert handed == (f"{THE_CONTRACT_AS_WRITTEN}\n\n{STANDING}\n\n{delegate.SANDBOXED}\n\n"
                      f"{THE_HARNESS_SAYS}\n\n"
                      f"{delegate.ASKING}\n\n{THE_CLOSING_LINE}"), handed
    # Its last sentences moved on 2026-10-08 (the founder's 1 A; `tests/test_b25_c.py` pins them word
    # for word): a denial that stops the work is asked about mid-run, the rest in its final words.
    # And one was added on 2026-10-09 (his A): the answer is waited for once.
    said = delegate.SANDBOXED.lower()
    for words in ("sandbox", "internet", "localhost", "listen", "only that action", "ask your controller now",
                  "exactly what was denied", "to read or to write", "why you need it", "wait for the answer once",
                  "final words"):
        assert words in said, words
    assert "exactly what you needed" not in said, "the paragraph still has the delegate speak up only at the end"


# --- the project file's list of what may also be READ (the founder, 2026-09-21) ------------------


def _readable(repo, *paths):
    """The Controller keeps the list, in the REAL project's file, beside `containment`."""
    lines = [line for line in (repo / project.FILE).read_text().splitlines(keepends=True)
             if not line.lstrip("# ").startswith("readable =")]
    (repo / project.FILE).write_text("".join(lines).replace(
        "\n[checks]", "readable = [" + ", ".join(json.dumps(str(path)) for path in paths) + "]\n\n[checks]", 1))


@needs_a_sandbox
def test_a_continued_attempt_is_fenced_by_the_projects_list_as_it_is_then(fenced):
    """A delegate that needed something outside says so; the Controller asks the user and adds the
    folder to the project's list; `--after` carries the SAME session on, in the same copy and the
    same private home, under a profile rebuilt from the list as it is then."""
    machine, repo = fenced
    needed = machine / "kept-by-the-user" / "notes.txt"
    needed.parent.mkdir()
    needed.write_text("twelve bytes")
    task = contract(machine, "task = " + json.dumps(a_task_that_tries(
        "Write a greeting.", reads=[needed], writes=[needed.parent / "new.txt"])) + "\n")
    first = reviewed(fenced, task=task)
    refused = [f"write {needed.parent / 'new.txt'} refused", f"read {needed} refused"]
    assert what_the_fake_delegate_tried(first["copy"]) == refused
    assert "readable" not in first

    _readable(repo, needed.parent)
    second, _ = again(fenced, first)
    assert second["resumed"] is True and second["session"] == first["session"]
    assert second["copy"] == first["copy"]
    assert what_the_fake_delegate_tried(second["copy"])[2:] == [refused[0], f"read {needed} ok 12 bytes"], \
        "read access, and only read"
    assert second["readable"] == [str(needed.parent)]
    assert "readable" not in record_of(machine, first["run"]), "what the FIRST attempt could reach was rewritten"

    # And taken off the list again, the next attempt cannot read it: the list as it is THEN.
    found = judge.capture(second["run"], say=lambda _: None)
    judge.record_verdict(second["run"], "fail", None, [{"text": "still not right", "blocking": True}],
                         tree=found["tree"], say=lambda _: None, harness="opencode", model="a-reviewer")
    _readable(repo)
    third, _ = again(fenced, second)
    assert what_the_fake_delegate_tried(third["copy"])[-1] == f"read {needed} refused"
    assert "readable" not in third


@needs_a_sandbox
def test_a_delegate_cannot_widen_its_own_fence_by_changing_the_project_file_in_its_copy(fenced):
    """The list is read from the REAL project's file, the way the list of checks is, never from the
    copy: there a delegate can write anything it likes."""
    machine, repo = fenced
    wanted = machine / "kept-by-the-user"
    wanted.mkdir()
    (wanted / "notes.txt").write_text("the user's own")
    task = contract(machine, "task = " + json.dumps(a_task_that_tries(
        "Write a greeting.", reads=[wanted / "notes.txt"])) + "\n")
    first = reviewed(fenced, task=task)
    (Path(first["copy"]) / project.FILE).write_text(
        f'containment = "open"\ndata_policy = "unrestricted"\nautonomy = "attended"\nreadable = ["{wanted}"]\n')

    second, _ = again(fenced, first)
    assert second["copy"] == first["copy"] and "readable" not in second
    assert what_the_fake_delegate_tried(second["copy"]) == [f"read {wanted / 'notes.txt'} refused"] * 2
    profile = (machine / "state" / "runs" / second["run"] / sandbox.PROFILE).read_text()
    assert str(wanted) not in profile


def test_a_list_that_cannot_be_used_is_a_plain_problem_before_anything_is_kept(fenced):
    machine, repo = fenced
    _readable(repo, machine / "no-such-folder")
    with pytest.raises(Problem) as problem:
        go(fenced)
    assert "is not there" in problem.value.message and str(repo / project.FILE) in problem.value.next_action
    assert not (machine / "state").exists() and not list(machine.rglob("harness.log"))
