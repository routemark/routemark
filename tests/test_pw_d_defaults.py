"""Track D, the paperwork round (2026-09-26): `routemark delegate` without --harness/--provider/--model.

The founder's decision 5: discover need not run every time. `delegate` given none of the three
takes the last combination that worked ON THIS PROJECT (DISC-2's one meaning of "worked": a run
that did work and was not stopped, `discover.remember`, called from `delegate._finish`), else the
last that worked on this machine. It says so in its FIRST line of output: the harness, provider and
model, where the choice came from, and the run it worked on. With none on record anywhere, it is a
Problem naming `routemark discover` then `routemark try`. Giving only some of the three is a
Problem naming both complete forms (all three, or none).

This is a default the founder proposed himself, never a Refusal, never a required setting, and it
reads no harness's list of models and concludes nothing from one (CLAUDE.md).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _a_project(machine, name="project"):
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def test_no_flags_uses_the_last_combination_that_worked_on_this_project_and_says_so_first(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, first = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                     model="fake-model")
    assert done.returncode == 0 and first["exit_code"] == 0

    said = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    top = said.stdout.splitlines()[0]
    assert "opencode" in top and "fakeprovider" in top and "fake-model" in top, top
    assert "this project" in top, top
    assert first["run"] in top, top


def test_no_flags_falls_back_to_the_last_that_worked_on_this_machine_when_none_worked_here(machine):
    machine.install_fake_harness()
    used_on_a = _a_project(machine, "project-a")
    done, first = routemark.delegate(machine, used_on_a, harness="opencode", provider="fakeprovider",
                                     model="fake-model")
    assert done.returncode == 0 and first["exit_code"] == 0

    fresh = _a_project(machine, "project-b")
    said = routemark.delegate_said(machine, fresh, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    top = said.stdout.splitlines()[0]
    assert "opencode" in top and "fakeprovider" in top and "fake-model" in top, top
    assert "this machine" in top, top


def test_no_flags_and_nothing_ever_worked_anywhere_is_a_problem_naming_discover_then_try(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)  # never delegated: nothing on record anywhere
    done, account = routemark.delegate(machine, repo, harness=None, provider=None, model=None)
    assert routemark.problem(done), done.stdout + done.stderr
    assert "routemark discover" in done.stderr, done.stderr
    assert "routemark try --harness" in done.stderr, done.stderr


def test_giving_only_some_of_the_three_is_a_problem_naming_both_complete_forms(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, account = routemark.delegate(machine, repo, harness="opencode", provider=None, model=None)
    assert routemark.problem(done), done.stdout + done.stderr
    # Both the "all three named" and the "none named, use the record" forms, filled in.
    assert "--harness" in done.stderr and "--provider" in done.stderr and "--model" in done.stderr, done.stderr
    assert "routemark delegate --project" in done.stderr, done.stderr


def test_json_output_carries_no_new_field_on_the_run_record_for_the_default_origin(machine):
    """Q-21: command output only. The chosen combination is the record's own harness/provider/model,
    already there; the origin is said, never stored."""
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, first = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                     model="fake-model")
    assert done.returncode == 0

    done, account = routemark.delegate(machine, repo, harness=None, provider=None, model=None)
    assert done.returncode == 0, done.stdout + done.stderr
    assert account["harness"] == "opencode" and account["provider"] == "fakeprovider"
    assert account["model"] == "fake-model"
    assert "origin" not in account and "default_origin" not in account
