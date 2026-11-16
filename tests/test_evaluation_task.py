"""SETUP-6, FIX-1: the small standard evaluation task, shipped with the skills (the 1b sitting, 12a).

One task contract and one paragraph of skill text. No command, no kind of
record, no setting, and nothing that permits or refuses a later run: the
Controller hands the file to the ordinary `routemark delegate` on a scratch
project, with the user's agreement and the expected cost said first, and
writes what it learned into this machine's addendum to the harness's skill.

Nothing here runs a real harness. The fake delegate does not do the task, which
is the point of the last two tests: a failed evaluation is a fact on a run and
stops nothing.
"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest
import routemark_driver as routemark

from routemark import delegate, skills

REPO = Path(__file__).resolve().parent.parent
WHERE = "routemark-setup"
TASK, CHECK = "evaluation-task.toml", "evaluation-check.toml"
WORDS = ["pear", "apple", "fig", "cherry", "banana"]


def _shipped(name: str) -> Path:
    return skills.packaged_dir() / WHERE / name


def _pretend_machine():
    spec = importlib.util.spec_from_file_location("the_pretend_machine",
                                                  REPO / "tests" / "charter" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Machine


@pytest.fixture
def machine(tmp_path):
    return _pretend_machine()(tmp_path)


def test_the_task_is_an_ordinary_task_contract():
    contract = delegate.read_contract(_shipped(TASK))
    assert contract["task"] and contract["scope"] and contract["acceptance"]
    for word in WORDS:
        assert word in contract["task"]


def test_the_task_names_no_harness_provider_or_model():
    """Harness-neutral: the same file for whatever is newly set up."""
    text = (_shipped(TASK).read_text() + _shipped(CHECK).read_text()).lower()
    for name in ("opencode", "prime", "claude", "codex"):
        assert name not in text, f"the evaluation task names {name!r}"


def test_the_task_asks_for_what_a_harness_report_needs():
    """It edits a file, runs a command, and says what the command printed."""
    task = delegate.read_contract(_shipped(TASK))["task"]
    assert "words.txt" in task and "sorted.txt" in task  # files made and written
    assert "`sort words.txt`" in task and "`wc -l sorted.txt`" in task  # commands run
    assert "final message" in task  # and reported


def test_the_check_is_ordinary_hidden_acceptance():
    commands = delegate.read_hidden(_shipped(CHECK))
    assert commands, "the evaluation's check holds nothing to run"


def _checks_say(where: Path) -> list[int]:
    return [subprocess.run(command, shell=True, cwd=where, capture_output=True).returncode
            for command in delegate.read_hidden(_shipped(CHECK))]


def test_the_check_passes_a_result_that_did_the_task(tmp_path):
    (tmp_path / "words.txt").write_text("".join(f"{word}\n" for word in WORDS))
    (tmp_path / "sorted.txt").write_text("".join(f"{word}\n" for word in sorted(WORDS)))
    assert _checks_say(tmp_path) == [0] * len(_checks_say(tmp_path))


def test_the_check_passes_a_result_whose_files_end_without_a_newline(tmp_path):
    """The skills audit of 2026-10-15 (row 21, reader 26, his yes): the task asks for five words one per line
    and for exactly what `sort` prints, never for a final newline, and a delegate that wrote the files with
    `printf`, a heredoc or an editor that adds none has done what was asked. `$(...)` strips trailing newlines
    on both sides, so the checks no longer turn on one."""
    (tmp_path / "words.txt").write_text("\n".join(WORDS))
    (tmp_path / "sorted.txt").write_text("\n".join(sorted(WORDS)))
    assert _checks_say(tmp_path) == [0] * len(_checks_say(tmp_path))


@pytest.mark.parametrize("words, in_order", [
    (WORDS, WORDS),                              # written out but never sorted
    (WORDS[:4], sorted(WORDS[:4])),              # sorted, with a word missing
    (WORDS, None),                               # the second file never written
])
def test_the_check_fails_a_result_that_did_not(tmp_path, words, in_order):
    (tmp_path / "words.txt").write_text("".join(f"{word}\n" for word in words))
    if in_order is not None:
        (tmp_path / "sorted.txt").write_text("".join(f"{word}\n" for word in in_order))
    assert any(_checks_say(tmp_path)), "a wrong result passed every check"


def test_it_goes_through_the_ordinary_delegate_and_judge_and_nothing_else(machine):
    """No new command: `--task` and `--hidden` take the two shipped files as they are."""
    machine.install_fake_harness()
    scratch = machine.new_repo("scratch")
    assert routemark.add_project(machine, scratch).returncode == 0
    done, account = routemark.delegate(machine, scratch, task_text=_shipped(TASK).read_text(),
                                       hidden=_shipped(CHECK), kind="evaluation")
    assert done.returncode == 0, done.stdout + done.stderr
    assert account["contract"]["task"] == delegate.read_contract(_shipped(TASK))["task"]
    judged, judgement = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    # The fake delegate wrote its own one file and did none of the task: the
    # checks say so as exit codes, which are facts for whoever reads them.
    ran = judgement["hidden_checks"]
    assert len(ran) == len(delegate.read_hidden(_shipped(CHECK)))
    assert any(check["exit_code"] != 0 for check in ran), ran
    # Nothing is merged: the skill closes the run with `abandon`, which says what it cost.
    closed = routemark.abandon(machine, account["run"])
    assert closed.returncode == 0, closed.stdout + closed.stderr


def test_an_evaluation_that_went_badly_permits_and_refuses_nothing(machine):
    """FIX-1, SETUP-6: it informs choices. The next delegation with the same harness and model
    runs exactly as it would have."""
    machine.install_fake_harness()
    scratch, real = machine.new_repo("scratch"), machine.new_repo("real")
    for repo in (scratch, real):
        assert routemark.add_project(machine, repo).returncode == 0
    _, evaluation = routemark.delegate(machine, scratch, task_text=_shipped(TASK).read_text(),
                                       hidden=_shipped(CHECK), kind="evaluation")
    routemark.judge(machine, evaluation["run"])
    done, account = routemark.delegate(machine, real)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "diagnosis" not in account


def test_the_setup_skill_says_how_the_evaluation_is_run():
    text = " ".join((skills.packaged_dir() / WHERE / "SKILL.md").read_text().split())
    assert "## The evaluation task" in (skills.packaged_dir() / WHERE / "SKILL.md").read_text()
    for said in ("with the user's agreement", "Say what it will cost before", "scratch project",
                 "routemark delegate --project <scratch directory>", TASK, CHECK,
                 "never permits or refuses", "-custom"):
        assert said in text, f"the evaluation paragraph does not say {said!r}"
    assert "Phase 1a has no separate evaluation task" not in text
