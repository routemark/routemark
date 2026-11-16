"""DISC-2 where a user meets it: a harness or model that worked here before and has gone.

DISC-2 says "on use, check it is still there. If it is not, say so and offer to
install and configure it again". `routemark discover` does that. This file is
about the other place the user meets it: a delegation that has ALREADY failed
because the thing this machine used before is no longer there. Nothing here is
a check in front of a run -- what these tests read is what is said about a
failure that happens today either way (FIX-1, FIX-2).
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


def _a_project(machine):
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _used_here(machine):
    """A harness, provider and model that did real work on this machine (DISC-2)."""
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account["exit_code"] == 0
    return repo


def _when_it_was_last_used(machine):
    used = sorted((machine.state / "used").glob("*.json"))
    assert len(used) == 1, used
    import json
    return json.loads(used[0].read_text())["last_used"]


def _progress_said(machine, run_id):
    done = routemark._run(machine, "progress", "--run", run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def test_a_harness_used_here_before_and_now_gone_says_so_and_names_the_command(machine):
    repo = _used_here(machine)
    when = _when_it_was_last_used(machine)
    (machine.bin / "opencode").unlink()

    done, account = routemark.delegate(machine, repo)
    assert done.returncode != 0
    assert account["harness_not_found"] is True and "diagnosis" not in account  # a fact, no category
    said = _progress_said(machine, account["run"])
    assert f"This machine used opencode for real work before, last on {when}." in said, said
    assert "routemark discover" in said, said   # the exact next command, filled in


def test_a_model_used_here_before_that_the_harness_no_longer_lists_is_decided_by_nothing(machine):
    """N-1 (2026-09-20): a list settles nothing; and since 2026-09-24 nothing else is guessed.

    This harness's list no longer holds the model this machine used for real
    work. What is stated is the harness's own error; which cause it is -- the
    model gone, or the list lagging -- is the Controller's to read, and
    `routemark try` settles a name.
    """
    repo = _used_here(machine)
    machine.install_fake_harness()
    (machine.bin / "fake.conf").write_text("version=999.0.0\nmodels=fakeprovider/fake-model-two\n")

    done, account = routemark.delegate(machine, repo)
    assert done.returncode != 0
    assert "diagnosis" not in account
    assert account["harness_error"]["name"] == "UnknownError"


def test_a_harness_this_machine_never_used_says_nothing_of_a_memory(machine):
    """Nothing is added on a first-ever attempt: there is no memory to speak of."""
    repo = _a_project(machine)  # no harness ever installed, nothing under used/
    done, account = routemark.delegate(machine, repo)
    assert account["harness_not_found"] is True
    said = _progress_said(machine, account["run"])
    assert "for real work before" not in said, said
