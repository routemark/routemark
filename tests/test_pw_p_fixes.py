"""The fix round for Track P of the paperwork round (JUDGE-2, JUDGE-3, MERGE-4).

A hidden script is never put anywhere a check can write. It is fed to its interpreter on
standard input, from the bytes kept with the run, with the export as its working directory and
under the same fence and environment as every other check. The one rule for its interpreter: a
`#!` line naming sh, bash, zsh or python (by path, or through `env`) is honoured with its
options; without one a `.py` is python3 and anything else /bin/sh; any other `#!` is a Problem
when the task is delegated, never at judgement. The interpreter reads no startup file a check
could have written: zsh with `-f`, python with `-I`, and none of them with BASH_ENV or ENV, the
script's own options after Routemark's. The guarantee half (a check can neither plant a link
where the script would go, nor read or rewrite it, nor plant a file the interpreter reads
first) is in
`tests/charter/test_judge_2_hidden_script_guarantees.py`.

And MERGE-4's three printed commands end in `git stash pop`, which git refuses when the stash
holds an untracked file the merge also brought in: the sentence after it says so.

Driven through the command line on a pretend machine, against the fake harness.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from platforms import needs_python3_on_the_pretend_path

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _ready(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _script(machine, name, text):
    where = machine.tmp / name
    where.write_text(text)
    return where


def _hidden_ran(machine, repo, name, text):
    done, account = routemark.delegate(machine, repo, hidden=_script(machine, name, text))
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    return account, found


# --- how a hidden script runs ----------------------------------------------------


def test_the_recorded_check_names_the_script_and_says_it_was_fed_on_standard_input(machine):
    repo = _ready(machine)
    _, found = _hidden_ran(machine, repo, "check-it.sh", "#!/bin/sh\nexit 0\n")
    (only,) = found["hidden_checks"]
    assert "1-check-it.sh" in only["command"] and "standard input" in only["command"], only
    assert "/work/" not in only["command"], "the check names a path in the working area"


def test_nothing_of_the_script_is_put_beside_the_export(machine):
    repo = _ready(machine)
    _, found = _hidden_ran(machine, repo, "check-it.sh", "#!/bin/sh\nexit 0\n")
    beside = machine.state / "work"
    assert not [path for path in beside.rglob("*check-it.sh")], list(beside.rglob("*check-it.sh"))


@needs_python3_on_the_pretend_path
def test_a_program_the_script_runs_cannot_swallow_the_rest_of_the_script(machine):
    """A command that reads standard input meets nothing: the script was read whole before it ran."""
    repo = _ready(machine)
    _, found = _hidden_ran(machine, repo, "check-it.sh", "#!/bin/sh\ncat >/dev/null\nexit 7\n")
    assert [check["exit_code"] for check in found["hidden_checks"]] == [7], found["hidden_checks"]
    _, found = _hidden_ran(machine, repo, "check.py",
                           "import subprocess, sys\nsubprocess.run(['cat'], stdout=subprocess.DEVNULL)\n"
                           "sys.exit(7)\n")
    assert [check["exit_code"] for check in found["hidden_checks"]] == [7], found["hidden_checks"]


def test_a_script_larger_than_a_pipe_buffer_runs_to_its_end(machine):
    repo = _ready(machine)
    padding = "".join(f"# line {n} of padding to be well past any pipe buffer\n" for n in range(8000))
    _, found = _hidden_ran(machine, repo, "big-check.sh", "#!/bin/sh\n" + padding + "echo reached-the-end\nexit 5\n")
    (only,) = found["hidden_checks"]
    assert only["exit_code"] == 5 and "reached-the-end" in only["output"], only


def test_a_hash_bang_line_naming_bash_with_an_option_is_honoured(machine):
    repo = _ready(machine)
    _, found = _hidden_ran(machine, repo, "check-it", "#!/bin/bash -e\nfalse\nexit 0\n")
    assert [check["exit_code"] for check in found["hidden_checks"]] == [1], found["hidden_checks"]


@needs_python3_on_the_pretend_path
def test_a_hash_bang_line_naming_python_through_env_is_honoured(machine):
    repo = _ready(machine)
    _, found = _hidden_ran(machine, repo, "check-it",
                           "#!/usr/bin/env python3\nimport pathlib, sys\n"
                           "sys.exit(6 if pathlib.Path('delegate-output.txt').is_file() else 2)\n")
    assert [check["exit_code"] for check in found["hidden_checks"]] == [6], found["hidden_checks"]


def _a_repo_holding(machine, name, text):
    """A project whose tree holds `name`, as a delegate could have written it."""
    import subprocess
    repo = _ready(machine)
    (repo / name).write_text(text)
    for step in (["add", name], ["commit", "-q", "-m", "delegate-written"]):
        subprocess.run(["git", *step], cwd=repo, env=machine.env(), check=True, capture_output=True)
    return repo


def _judged_with(machine, repo, name, text, **settings):
    done, account = routemark.delegate(machine, repo, hidden=_script(machine, name, text))
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"], env={**machine.env(), **settings})
    assert done.returncode == 0, done.stdout + done.stderr
    return [check["exit_code"] for check in found["hidden_checks"]]


def test_a_bash_env_file_in_the_judged_tree_is_never_read_before_a_bash_script(machine):
    """Non-interactive bash sources the file BASH_ENV names, and a relative name is read from the export."""
    repo = _a_repo_holding(machine, ".bashenv", "exit 0\n")
    ran = _judged_with(machine, repo, "check-it", "#!/bin/bash\nexit 7\n", BASH_ENV=".bashenv")
    assert ran == [7], ran


def test_an_env_file_in_the_judged_tree_is_never_read_before_an_interactive_sh_script(machine):
    """sh sources the file ENV names when it is interactive, and a script's own `-i` makes it so."""
    repo = _a_repo_holding(machine, ".shenv", "exit 0\n")
    ran = _judged_with(machine, repo, "check-it", "#!/bin/sh -i\nexit 7\n", ENV=".shenv")
    assert ran == [7], ran


@needs_python3_on_the_pretend_path
def test_a_zsh_scripts_own_options_are_still_honoured_after_routemarks(machine):
    repo = _ready(machine)
    _, found = _hidden_ran(machine, repo, "check-it", "#!/bin/zsh -e\nfalse\nexit 0\n")
    assert [check["exit_code"] for check in found["hidden_checks"]] == [1], found["hidden_checks"]
    _, found = _hidden_ran(machine, repo, "check.py",
                           "#!/usr/bin/env python3 -O\nimport sys\nsys.exit(0 if sys.flags.optimize else 4)\n")
    assert [check["exit_code"] for check in found["hidden_checks"]] == [0], found["hidden_checks"]


def test_the_recorded_check_names_the_interpreter_as_the_script_said_it(machine):
    repo = _ready(machine)
    _, found = _hidden_ran(machine, repo, "check-it", "#!/bin/zsh -e\nexit 0\n")
    assert "fed to /bin/zsh -e on standard input" in found["hidden_checks"][0]["command"], found["hidden_checks"]


def test_any_other_interpreter_is_a_problem_when_the_task_is_delegated(machine):
    repo = _ready(machine)
    done, _ = routemark.delegate(machine, repo, hidden=_script(machine, "check.rb", "#!/usr/bin/env ruby\nexit 0\n"))
    assert routemark.problem(done), done.stdout + done.stderr
    for taken in ("sh", "bash", "zsh", "python"):
        assert taken in done.stderr, done.stderr
    assert "ruby" in done.stderr, done.stderr
    assert not machine.harness_log(), "a delegate was started"


def test_a_kept_script_replaced_by_a_link_is_never_run(machine):
    repo = _ready(machine)
    done, account = routemark.delegate(machine, repo, hidden=_script(machine, "check-it.sh", "#!/bin/sh\nexit 3\n"))
    assert done.returncode == 0, done.stdout + done.stderr
    kept = machine.state / "runs" / account["run"] / "hidden" / "1-check-it.sh"
    elsewhere = _script(machine, "elsewhere.sh", "#!/bin/sh\nexit 0\n")
    kept.unlink()
    kept.symlink_to(elsewhere)
    done, _ = routemark.judge(machine, account["run"])
    assert routemark.problem(done), done.stdout + done.stderr


def test_a_hidden_script_runs_on_the_combined_tree_when_the_branch_moved(machine):
    """merge's catch-up (DELEG-3) feeds the script the same way: one that fails there stops the merge."""
    import subprocess
    repo = _ready(machine)
    account, found = _hidden_ran(machine, repo, "check-it.sh", "#!/bin/sh\ntest ! -f landed.txt || exit 8\n")
    assert [check["exit_code"] for check in found["hidden_checks"]] == [0], found["hidden_checks"]
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    (repo / "landed.txt").write_text("the user's own work\n")
    for step in (["add", "landed.txt"], ["commit", "-q", "-m", "landed"]):
        subprocess.run(["git", *step], cwd=repo, env=machine.env(), check=True, capture_output=True)

    done, _ = routemark.merge(machine, account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    caught = routemark.caught_up(machine, account["run"])
    assert [check["exit_code"] for check in caught["hidden_checks"]] == [8], caught["hidden_checks"]
    assert "standard input" in caught["hidden_checks"][0]["command"], caught["hidden_checks"]


# --- MERGE-4: what `git stash pop` does after the merge ----------------------------


def test_merge_4_says_what_the_pop_meets_after_the_pop_line(machine):
    repo = _ready(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    (repo / "delegate-output.txt").write_text("the user was writing this file too\n")
    done = routemark._run(machine, "merge", "--run", account["run"], "--verdict", "pass",
                          "--harness", "claude-code", "--model", "m", "--tree", found["tree"])
    assert routemark.refused(done) == "MERGE-4", done.stdout + done.stderr
    lines = [line.strip() for line in done.stderr.splitlines()]
    (pop,) = [n for n, line in enumerate(lines) if line.endswith("stash pop")]
    after = lines[pop + 1]
    assert "merged" in after and "keeps the stash" in after and "choose" in after, done.stderr
