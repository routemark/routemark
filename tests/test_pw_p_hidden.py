"""Track P of the paperwork round: `--hidden FILE` takes three shapes (JUDGE-2, JUDGE-3).

Measured on 2026-09-26: both Sonnet Controllers wrote their hidden checks the way the project
file writes its own, a `[checks]` table with `commands`, and `--hidden` stopped them with a
Problem. The file now takes:

- the bare top-level `commands = [...]` it always took;
- the project file's shape, `[checks]` with `commands = [...]` (both, in order, without duplicates);
- a script: any file whose name does not end in `.toml`. It is kept with the run and, when the
  result is judged, fed to its interpreter on standard input (never written where a check could
  reach it: `test_pw_p_fixes.py`), with the export as its working directory, under the same fence
  and environment as every other check.

JUDGE-2 is unchanged: never in the delegate's copy or its prompt, refused inside the project
directory, carried down a chain and only ever added to.

Driven through the command line on a pretend machine, against the fake harness.
"""

from __future__ import annotations

import json
import subprocess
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


def _ready(machine, containment=None):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo, containment=containment).returncode == 0
    return repo


def _delegated(machine, repo, hidden):
    done, account = routemark.delegate(machine, repo, hidden=hidden)
    assert done.returncode == 0, done.stdout + done.stderr
    return account


def _judged(machine, account):
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    return found


def _script(machine, name, text, executable=False):
    where = machine.tmp / name
    where.write_text(text)
    if executable:
        where.chmod(0o755)
    return where


# --- the project file's shape ---------------------------------------------------


def test_a_checks_table_is_taken_as_the_hidden_commands(machine):
    repo = _ready(machine)
    hidden = machine.tmp / "hidden.toml"
    hidden.write_text('[checks]\ncommands = ["true", "false"]\n')
    account = _delegated(machine, repo, hidden)
    assert routemark.run_record(machine, account["run"])["hidden"] == 2
    found = _judged(machine, account)
    assert [check["exit_code"] for check in found["hidden_checks"]] == [0, 1], found["hidden_checks"]


def test_top_level_commands_and_a_checks_table_are_both_taken_in_order_once_each(machine):
    repo = _ready(machine)
    hidden = machine.tmp / "hidden.toml"
    hidden.write_text('commands = ["true", "echo one"]\n\n[checks]\ncommands = ["echo one", "false"]\n')
    account = _delegated(machine, repo, hidden)
    found = _judged(machine, account)
    assert [check["command"] for check in found["hidden_checks"]] == ["true", "echo one", "false"]


def test_a_toml_file_with_neither_shape_is_still_a_problem_that_names_both(machine):
    repo = _ready(machine)
    hidden = machine.tmp / "hidden.toml"
    hidden.write_text('[other]\ncommands = ["true"]\n')
    done, _ = routemark.delegate(machine, repo, hidden=hidden)
    assert routemark.problem(done), done.stdout + done.stderr
    assert "[checks]" in done.stderr, done.stderr


# --- a script -------------------------------------------------------------------


def test_a_script_is_run_from_the_export_when_the_result_is_judged(machine):
    repo = _ready(machine)
    passing = _script(machine, "check-it.sh",
                      "#!/bin/sh\ntest -f delegate-output.txt && test \"$(pwd -P)\" != /\n", executable=True)
    account = _delegated(machine, repo, passing)
    assert routemark.run_record(machine, account["run"])["hidden"] == 1
    found = _judged(machine, account)
    (only,) = found["hidden_checks"]
    assert only["exit_code"] == 0, only


def test_a_failing_script_is_a_failed_hidden_check(machine):
    repo = _ready(machine)
    failing = _script(machine, "check-it.sh", "#!/bin/sh\necho the-script-said-no\nexit 3\n", executable=True)
    account = _delegated(machine, repo, failing)
    (only,) = _judged(machine, account)["hidden_checks"]
    assert only["exit_code"] == 3, only
    assert "the-script-said-no" in only["output"], only


@needs_python3_on_the_pretend_path
def test_a_script_with_no_interpreter_line_runs_with_sh_and_a_py_one_with_python3(machine):
    repo = _ready(machine)
    shell = _script(machine, "plain-check", "test -f delegate-output.txt\n")
    account = _delegated(machine, repo, shell)
    assert [c["exit_code"] for c in _judged(machine, account)["hidden_checks"]] == [0]

    python = _script(machine, "check.py",
                     "import pathlib, sys\nsys.exit(0 if pathlib.Path('delegate-output.txt').is_file() else 5)\n")
    account = _delegated(machine, repo, python)
    assert [c["exit_code"] for c in _judged(machine, account)["hidden_checks"]] == [0]


def test_a_script_is_never_in_the_delegates_copy_or_its_prompt(machine):
    repo = _ready(machine)
    phrase = "the-hidden-script-the-delegate-is-never-told"
    script = _script(machine, "check-it.sh", f"#!/bin/sh\n# {phrase}\ntrue\n", executable=True)
    account = _delegated(machine, repo, script)
    copy = Path(account["copy"])
    carrying = subprocess.run(["grep", "-rl", phrase, str(copy)], capture_output=True, text=True).stdout
    assert carrying == "", carrying
    assert phrase not in machine.harness_log()
    # Kept with the run, where the judgement reads it.
    kept = list((machine.state / "runs" / account["run"]).rglob("*check-it.sh"))
    assert kept, "the script was not kept with the run"
    assert phrase in kept[0].read_text()


def test_a_script_inside_the_project_directory_is_refused_as_not_hidden(machine):
    repo = _ready(machine)
    inside = repo / "check-it.sh"
    inside.write_text("#!/bin/sh\ntrue\n")
    done, _ = routemark.delegate(machine, repo, hidden=inside)
    assert routemark.problem(done), done.stdout + done.stderr
    assert "inside the project directory" in done.stderr


def test_a_script_carries_down_a_chain_and_is_only_added_to(machine):
    repo = _ready(machine)
    script = _script(machine, "check-it.sh", "#!/bin/sh\ntest -f delegate-output.txt\n", executable=True)
    first = _delegated(machine, repo, script)
    found = _judged(machine, first)
    done, _ = routemark.verdict(machine, first["run"], "fail", tree=found["tree"], blocking=["do it again"])
    assert done.returncode == 0, done.stdout + done.stderr
    more = machine.tmp / "more.toml"
    more.write_text('commands = ["true"]\n')
    done, second = routemark.delegate(machine, repo, after=first["run"], hidden=more)
    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.run_record(machine, second["run"])["hidden"] == 2
    ran = _judged(machine, second)["hidden_checks"]
    assert [check["exit_code"] for check in ran] == [0, 0], ran
    assert any("check-it.sh" in check["command"] for check in ran), ran


def test_the_script_is_not_in_the_judged_tree(machine):
    """Never in the export: the tree judged and merged is the delegate's result alone."""
    repo = _ready(machine)
    script = _script(machine, "check-it.sh", "#!/bin/sh\ntrue\n", executable=True)
    account = _delegated(machine, repo, script)
    found = _judged(machine, account)
    assert found["changed"] == ["delegate-output.txt"], found["changed"]
    assert not list(Path(found["export"]).rglob("check-it.sh"))


def test_a_script_runs_inside_the_fence_on_a_sandboxed_project(machine):
    import test_sandbox
    if test_sandbox.WHY_NOT is not None:
        pytest.skip(test_sandbox.WHY_NOT)
    repo = _ready(machine, containment="sandboxed")
    outside = machine.tmp / "written-by-a-hidden-script.txt"
    # The marker says the script ran and got as far as the write: without it, a script that never
    # ran at all would pass this test (the review of Track P, 2026-09-26).
    script = _script(machine, "check-it.sh",
                     "#!/bin/sh\ntest -f delegate-output.txt || exit 4\necho the-script-got-to-its-write\n"
                     f"echo x > '{outside}'\n", executable=True)
    account = _delegated(machine, repo, script)
    (only,) = _judged(machine, account)["hidden_checks"]
    assert "the-script-got-to-its-write" in only["output"], only
    assert only["exit_code"] not in (0, None) and "Operation not permitted" in only["output"], only
    assert not outside.exists(), "a hidden script wrote outside the sandbox"


def test_the_help_names_the_three_shapes():
    from routemark import cli
    helped = cli._parser()._subparsers._group_actions[0].choices["delegate"].format_help()
    assert "[checks]" in helped and "script" in helped, helped
    assert json  # imported for the files above
