"""A project is one file and three settings with defaults.

Protects POL-1, POL-3, POL-5, SAFE-6, INST-2.
"""

from __future__ import annotations

import os

import routemark_driver as routemark
from conftest import OPINIONS


def _files(root):
    return {
        os.path.relpath(os.path.join(d, f), root)
        for d, _, fs in os.walk(root) if ".git" not in d.split(os.sep) for f in fs
    }


def test_a_project_needs_one_file_and_no_paperwork(machine):
    """POL-5: one file. No brief, plan, named slices or recorded approvals before delegating."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    before = _files(repo)
    assert routemark.add_project(machine, repo).returncode == 0
    created = _files(repo) - before
    assert len(created) == 1, f"adding a project created {sorted(created)}"
    done, _ = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr


def test_adding_a_project_shows_first_and_creates_only_when_agreed(machine):
    """POL-1: show what will be created before creating it."""
    repo = machine.new_repo()
    before = _files(repo)
    shown = routemark.add_project(machine, repo, agree=False)  # nobody there to agree
    assert _files(repo) == before, "a project file was written without agreement"
    assert repo.name in shown.stdout, "what would be created was not shown"


def test_a_project_is_never_guessed_from_the_current_directory(machine):
    """POL-1."""
    repo = machine.new_repo()
    done = routemark.add_project_here(machine, cwd=repo)
    assert done.returncode != 0
    assert _files(repo) == {"README.md"}


def test_the_defaults_are_open_and_unrestricted_and_hold_no_opinion(machine):
    """POL-1, POL-3: the two defaults, and no vendor, model family or country in them.

    It pinned three until 2026-09-21, when the founder took the `autonomy`
    setting out of the charter: how far work goes without the user is agreed
    between the user and their Controller, not set in Routemark."""
    repo = machine.new_repo()
    before = _files(repo)
    added = routemark.add_project(machine, repo)
    assert added.returncode == 0, added.stdout + added.stderr
    (created,) = _files(repo) - before
    text = (repo / created).read_text().lower()
    for word in ("open", "unrestricted"):
        assert word in text, f"the project file does not say '{word}'"
    found = [w for w in OPINIONS if w in text]
    assert not found, f"the default project file names {found}"


def test_an_open_project_says_plainly_what_open_means(machine):
    """SAFE-6: the user is told that an open delegate can see what they can see."""
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo)
    said = (added.stdout + added.stderr).lower()
    assert "open" in said
    plainly = ("can see", "can read", "can reach", "your access", "same access", "everything you")
    assert any(phrase in said for phrase in plainly), said


def test_a_directory_that_is_not_ours_is_never_used_as_the_state_home(machine):
    """INST-2: a new home with a new layout. Anything found there that is not ours is left alone,
    and the user is told."""
    machine.state.mkdir()
    (machine.state / "ledger.jsonl").write_text('{"an": "earlier control plane"}\n')
    machine.install_fake_harness()
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo)  # may already stop here, or may not need the home
    said = added.stdout + added.stderr
    try:
        done, _ = routemark.delegate(machine, repo)
        code, said = done.returncode, said + done.stdout + done.stderr
    except AssertionError as refused:  # a refusal need not be JSON
        code, said = 1, said + str(refused)
    assert code != 0
    assert str(machine.state) in said, "the user was not told which directory was left alone"
    assert {p.name for p in machine.state.iterdir()} == {"ledger.jsonl"}
    assert (machine.state / "ledger.jsonl").read_text() == '{"an": "earlier control plane"}\n'
    assert not machine.harness_log(), "work started without a state home"


def test_the_state_home_is_explicit(machine):
    """INST-2: one directory, and Routemark says where it is."""
    code, home = routemark.home(machine)
    assert code == 0
    assert home == str(machine.state)
