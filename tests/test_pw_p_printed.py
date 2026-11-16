"""Track P of the paperwork round: every next step and every stop prints a complete command.

Measured on 2026-09-26: a Sonnet Controller read `--help` before every command it had not run
before, nine or ten calls a run. So `judge` prints the merge line with the tree it judged, and a
merge stopped on MERGE-4 (the user's uncommitted work) or MERGE-2 (no passed review of this tree)
prints the merge again with everything the Controller typed, filled in. On MERGE-4 it also prints
the user's three commands -- stash, merge, put back -- as the user's to choose (the founder's
decision 3: work found uncommitted is communicated back, never merged over).

And `judge` says each fact once: the tree line and a file outside the scope were said twice.

Driven through the command line on a pretend machine, against the fake harness.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

A_REDIRECT_WHERE_A_WORD_BELONGS = re.compile(r"<[A-Za-z]")


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _judged(machine, task_text=None):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo, task_text=task_text)
    assert done.returncode == 0, done.stdout + done.stderr
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    tree = routemark.run_record(machine, account["run"])["judgement"]["tree"]
    return repo, account["run"], tree, said.stdout + said.stderr


def _commands(text, starting):
    return [command for command in re.findall(r"`([^`]+)`", text) if command.startswith(starting)]


def _in_a_shell(machine, command, **variables):
    """Paste a printed line into a plain shell, with only what was printed and the variables named."""
    env = machine.env()
    env["PATH"] = f"{Path(sys.executable).parent}:{env['PATH']}"
    env.update(variables)
    import os
    if os.environ.get("PYTHONPATH"):
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    command = command.replace("routemark ", f"{shlex.quote(sys.executable)} -m routemark ", 1)
    return subprocess.run(command, shell=True, cwd=machine.tmp, capture_output=True, text=True, env=env)


# --- judge prints the merge line, with the tree it judged -----------------------


def test_judge_prints_the_merge_with_the_verdict_and_the_tree_it_judged(machine):
    _, run, tree, said = _judged(machine)
    wanted = (f'routemark merge --run {run} --verdict pass --harness "$REVIEWER_HARNESS" '
              f'--model "$REVIEWER_MODEL" --tree {tree}')
    assert wanted in _commands(said, "routemark merge "), said


def test_judge_prints_the_pass_with_findings_and_the_fail_forms_too(machine):
    _, run, tree, said = _judged(machine)
    closing = said.split("Then, ")[-1]
    assert "--verdict pass-with-findings" in closing and "--finding" in closing and "--accept N:" in closing, said
    (failed,) = _commands(said, f"routemark verdict --run {run} fail")
    assert f"--tree {tree}" in failed and "--blocking" in failed, failed
    for command in _commands(said, "routemark "):
        assert not A_REDIRECT_WHERE_A_WORD_BELONGS.search(command), command


def test_the_merge_line_judge_prints_merges_when_pasted_with_the_two_facts_set(machine):
    repo, run, tree, said = _judged(machine)
    (merge_line,) = [c for c in _commands(said, "routemark merge ") if "--verdict pass " in c]
    done = _in_a_shell(machine, merge_line, REVIEWER_HARNESS="claude-code", REVIEWER_MODEL="a-model")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "merge" in routemark.run_record(machine, run)


def test_judge_says_the_tree_once_and_each_file_outside_the_scope_once(machine):
    _, run, tree, said = _judged(machine, task_text='task = "Work in src."\nscope = ["src/*"]\n')
    assert said.count(f"is the tree {tree}") == 1, said
    about_scope = [line for line in said.splitlines()
                   if "delegate-output.txt" in line and "scope" in line.lower()]
    assert len(about_scope) == 1, about_scope


# --- MERGE-4: the user's work, their three commands, and the merge again -------


def _a_merge_over_uncommitted_work(machine):
    repo, run, tree, _ = _judged(machine)
    (repo / "delegate-output.txt").write_text("the user was writing this file too\n")
    typed = ["merge", "--run", run, "--verdict", "pass-with-findings", "--harness", "claude-code",
             "--model", "a model with spaces", "--tree", tree, "--finding", "a nit it's fine",
             "--accept", "1:it does not block"]
    done = routemark._run(machine, *typed)
    return repo, run, tree, done


def test_merge_4_prints_the_users_three_commands_filled_in(machine):
    repo, run, tree, done = _a_merge_over_uncommitted_work(machine)
    assert routemark.refused(done) == "MERGE-4", done.stdout + done.stderr
    lines = [line.strip() for line in done.stderr.splitlines()]
    stash = f"git -C {shlex.quote(str(repo))} stash push --include-untracked"
    pop = f"git -C {shlex.quote(str(repo))} stash pop"
    assert stash in lines and pop in lines, done.stderr
    retry = [line for line in lines if line.startswith(f"routemark merge --run {run}")]
    assert len(retry) == 1, done.stderr
    assert lines.index(stash) < lines.index(retry[0]) < lines.index(pop), done.stderr
    assert "user's" in done.stderr and "choose" in done.stderr, done.stderr


def test_merge_4_the_merge_again_carries_everything_that_was_typed(machine):
    _, run, tree, done = _a_merge_over_uncommitted_work(machine)
    (retry,) = [line.strip() for line in done.stderr.splitlines()
                if line.strip().startswith(f"routemark merge --run {run}")]
    words = shlex.split(retry)
    for flag, value in (("--verdict", "pass-with-findings"), ("--harness", "claude-code"),
                        ("--model", "a model with spaces"), ("--tree", tree),
                        ("--finding", "a nit it's fine"), ("--accept", "1:it does not block")):
        assert flag in words and words[words.index(flag) + 1] == value, (flag, retry)


def test_merge_4_the_merge_again_merges_once_the_user_has_moved_their_work(machine):
    repo, run, _, done = _a_merge_over_uncommitted_work(machine)
    (retry,) = [line.strip() for line in done.stderr.splitlines()
                if line.strip().startswith(f"routemark merge --run {run}")]
    (repo / "delegate-output.txt").unlink()  # the user's choice, made by the user
    again = _in_a_shell(machine, retry)
    assert again.returncode == 0, again.stdout + again.stderr
    assert "merge" in routemark.run_record(machine, run)


# --- MERGE-2: no passed review of this tree -----------------------------------------


def test_merge_2_with_no_review_prints_the_merge_with_the_verdict_filled_in(machine):
    _, run, tree, _ = _judged(machine)
    done = routemark._run(machine, "merge", "--run", run)
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    wanted = (f'routemark merge --run {run} --verdict pass --harness "$REVIEWER_HARNESS" '
              f'--model "$REVIEWER_MODEL" --tree {tree}')
    assert wanted in done.stderr, done.stderr


def test_merge_2_with_a_finding_left_unaccepted_keeps_the_accept_that_was_typed(machine):
    _, run, tree, _ = _judged(machine)
    done, _ = routemark.verdict(machine, run, "pass-with-findings", tree=tree, findings=["one", "two"])
    assert done.returncode == 0, done.stdout + done.stderr
    done = routemark._run(machine, "merge", "--run", run, "--accept", "1:it is fine")
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    retries = [line.strip() for line in done.stderr.splitlines()
               if line.strip().startswith(f"routemark merge --run {run}")]
    assert retries, done.stderr
    assert "--accept '1:it is fine'" in retries[0] and '--accept 2:"$WHY_2"' in retries[0], retries
