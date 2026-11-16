"""SKILL-6: the shipped copy says which version it was taken from, and is SAID when stale.

It says it and nothing more: the tests here check the line and the command,
and that the same version says nothing. The "version not recorded" case is in
tests/test_review_0924_d.py. Synthetic homes only (tests/support/safe_home.py).
"""

from __future__ import annotations

import importlib.metadata
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

try:
    INSTALLED = importlib.metadata.version("routemark")  # the way cli.py reads it
except importlib.metadata.PackageNotFoundError:
    INSTALLED = None
# Where the refresh writes the version: beside `shipped/`, never inside it.
RECORDED = "shipped.version"
needs_an_installed_version = pytest.mark.skipif(
    INSTALLED is None, reason="a bare source tree has no installed version to compare with")


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _installed_copy(machine) -> Path:
    stand_in = routemark.skills_that_ship(machine, {"routemark": routemark.a_skill_text("routemark")})
    done, _ = routemark.skills_install(machine, shipped=stand_in)
    assert done.returncode == 0, done.stdout + done.stderr
    return routemark.where_skills_are(machine)["shipped"].parent / RECORDED


@needs_an_installed_version
def test_the_refresh_records_the_installed_version_beside_the_copy(machine):
    recorded = _installed_copy(machine)
    assert recorded.read_text().strip() == INSTALLED


@needs_an_installed_version
def test_a_copy_of_this_version_says_nothing(machine):
    _installed_copy(machine)
    for done in (routemark.report_said(machine), routemark._run(machine, "runs")):
        said = done.stdout + done.stderr
        assert done.returncode == 0, said
        assert "routemark skills install" not in said, said


@needs_an_installed_version
@pytest.mark.parametrize("command", [("report",), ("runs",)])
def test_a_copy_of_another_version_is_said_with_the_command(machine, command):
    recorded = _installed_copy(machine)
    recorded.write_text("0.0.1\n")
    done = routemark._run(machine, *command)
    said = done.stdout + done.stderr
    assert done.returncode == 0, said  # it says it; it never stops
    assert "taken from 0.0.1" in said, said
    assert INSTALLED in said, said
    assert "routemark skills install" in said, said
    assert recorded.read_text() == "0.0.1\n"  # and it never refreshes the copy itself


def test_json_output_is_not_touched(machine):
    """`--json` is published as it is (Q-21): the line goes to the plain text only."""
    _installed_copy(machine)
    (routemark.where_skills_are(machine)["shipped"].parent / RECORDED).unlink(missing_ok=True)
    done = routemark._run(machine, "runs", "--json")
    assert "routemark skills install" not in done.stdout, done.stdout


SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


@needs_an_installed_version
@pytest.mark.parametrize("command", [("report",), ("runs",)])
def test_stale_skill_version_cannot_print_a_credential_reached_through_a_link(machine, command):
    """Credentials never leak into Routemark's output (the charter). The version file
    beside the shipped copy is Routemark's to read, and what it holds is printed; one
    made a link to any readable file must not bring that file's contents into the line.
    Verification round 2026-09-24, finding 1 (S1/L3/P1)."""
    recorded = _installed_copy(machine)
    elsewhere = machine.user_home / "not-routemarks.txt"
    elsewhere.write_text(f"token={SYNTHETIC_KEY}\n")
    recorded.unlink()
    recorded.symlink_to(elsewhere)
    done = routemark._run(machine, *command)
    said = done.stdout + done.stderr
    assert done.returncode == 0, said  # advice never stops a command
    assert SYNTHETIC_KEY not in said, "the stale-skills advice printed what the link leads to"
    assert "routemark skills install" in said, said  # a version it cannot read is still said


@needs_an_installed_version
def test_a_version_file_holding_anything_but_a_version_is_not_printed(machine):
    """The same leak without a link: whatever sits in the file is printed only if it is a version."""
    recorded = _installed_copy(machine)
    recorded.write_text(f"token={SYNTHETIC_KEY}\n")
    done = routemark._run(machine, "runs")
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    assert SYNTHETIC_KEY not in said, "the stale-skills advice printed a file's contents that are no version"
    assert "routemark skills install" in said, said


@needs_an_installed_version
@pytest.mark.parametrize("command", [("report",), ("runs",)])
def test_a_credential_shaped_like_a_version_is_not_printed(machine, command):
    """A version's shape was too wide: `1!<anything>` is a version with an epoch, so a
    credential written after `1!` matched and was printed. Narrow Codex round of
    2026-09-24, finding on 3c97e03 (S1/L3/P1): a version is digits and dots with at
    most a pre-release, post or dev tag, the shapes `importlib.metadata` gives back
    for this package, and nothing that a credential remover would touch."""
    recorded = _installed_copy(machine)
    recorded.write_text(f"1!{SYNTHETIC_KEY}\n")
    done = routemark._run(machine, *command)
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    assert SYNTHETIC_KEY not in said, "the stale-skills advice printed a credential dressed as a version"
    assert "routemark skills install" in said, said
