"""INST-2: one state home, in an explicit place, that is never someone else's directory."""

from __future__ import annotations

import importlib.metadata
import json

import pytest

try:
    INSTALLED = importlib.metadata.version("routemark")  # the way cli.py reads it
except importlib.metadata.PackageNotFoundError:
    INSTALLED = None
needs_an_installed_version = pytest.mark.skipif(
    INSTALLED is None, reason="a bare source tree has no installed version to compare with")


@pytest.fixture
def user_home(tmp_path, monkeypatch):
    """A pretend HOME, so the real default is never touched."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ROUTEMARK_HOME", raising=False)
    return tmp_path


def test_the_home_is_where_the_user_says(user_home, monkeypatch):
    from routemark import state
    monkeypatch.setenv("ROUTEMARK_HOME", str(user_home / "elsewhere"))
    assert state.home() == user_home / "elsewhere"


def test_the_home_has_a_default_under_the_users_home(user_home):
    from routemark import state
    assert state.home() == user_home / ".routemark"


def test_opening_a_missing_home_creates_it_and_marks_it_ours(user_home):
    from routemark import state
    opened = state.open_home()
    assert opened == user_home / ".routemark"
    assert (opened / state.MARKER).is_file()
    assert state.open_home() == opened  # and again, without complaint


def test_an_empty_directory_is_adopted(user_home):
    from routemark import state
    (user_home / ".routemark").mkdir()
    assert (state.open_home() / state.MARKER).is_file()


def test_a_directory_that_is_not_ours_is_refused_and_left_alone(user_home):
    from routemark import state
    from routemark.errors import Refusal
    theirs = user_home / ".routemark"
    theirs.mkdir()
    (theirs / "ledger.jsonl").write_text("theirs\n")
    with pytest.raises(Refusal) as refused:
        state.open_home()
    assert refused.value.requirement == "INST-2"
    assert str(theirs) in refused.value.message
    assert "ROUTEMARK_HOME" in refused.value.next_action
    assert [p.name for p in theirs.iterdir()] == ["ledger.jsonl"]


def test_a_home_marked_by_another_first_attempt_while_it_is_being_looked_at_is_still_ours(
        user_home, monkeypatch):
    """DELEG-3: two first attempts on a new machine open the home at the same moment.

    Found running two side by side (round 2, 2026-09-23): the second looked for
    the marker, the first then wrote it, and the second found the directory not
    empty and refused it as somebody else's (INST-2). Nothing but the marker is
    ever the first thing in a home, so an empty directory is asked about first.
    """
    from pathlib import Path

    from routemark import state
    home = user_home / ".routemark"
    home.mkdir()
    honest = Path.is_file

    def the_other_attempt_marks_it_just_after(path):
        answer = honest(path)
        if path == home / state.MARKER and not answer:
            path.write_text("# written by the other attempt\n")
        return answer

    monkeypatch.setattr(Path, "is_file", the_other_attempt_marks_it_just_after)
    assert state.open_home() == home


def test_a_file_in_the_homes_place_is_refused(user_home):
    from routemark import state
    from routemark.errors import Refusal
    (user_home / ".routemark").write_text("not a directory\n")
    with pytest.raises(Refusal):
        state.open_home()


def test_the_command_line_says_where_the_home_is(user_home, capsys):
    from routemark import cli
    assert cli.main(["home", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"home": str(user_home / ".routemark")}
    assert not (user_home / ".routemark").exists(), "asking where the home is must not create it"


def test_the_command_line_warns_when_the_home_is_not_ours(user_home, capsys):
    from routemark import cli
    (user_home / ".routemark").mkdir()
    (user_home / ".routemark" / "ledger.jsonl").write_text("theirs\n")
    assert cli.main(["home"]) == 0
    said = capsys.readouterr().out
    assert str(user_home / ".routemark") in said
    assert "ROUTEMARK_HOME" in said


@needs_an_installed_version
def test_version_is_a_flag_that_says_the_installed_packages_version(user_home, capsys):
    """INST-1: `--version` reads the installed package's own metadata -- never a number written
    twice, once in pyproject.toml and once in the source, that could drift apart."""
    from routemark import cli

    with pytest.raises(SystemExit) as exited:
        cli.main(["--version"])
    assert exited.value.code == 0
    said = capsys.readouterr().out.strip()
    assert said == importlib.metadata.version("routemark")


def test_version_is_a_flag_not_a_subcommand(user_home, capsys):
    from routemark import cli
    with pytest.raises(SystemExit):
        cli.main(["home", "--version"])  # not an option of the `home` subcommand
    assert capsys.readouterr().err  # argparse's own "unrecognized arguments" message


def test_the_command_line_still_runs_when_there_is_no_installed_package(user_home, capsys, monkeypatch):
    """INST-1: `--version` reads installed metadata, and a bare checkout run with PYTHONPATH=src has
    none. Every command builds the parser, so a raised PackageNotFoundError there would traceback on
    `routemark home` as readily as on `--version`. It says it does not know instead."""
    import importlib.metadata

    from routemark import cli

    def no_metadata(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", no_metadata)
    cli.main(["home"])  # must not raise
    assert str(user_home / ".routemark") in capsys.readouterr().out

    with pytest.raises(SystemExit) as exited:
        cli.main(["--version"])
    assert exited.value.code == 0
    assert "unknown" in capsys.readouterr().out


def test_a_run_record_has_no_diagnosis_status_any_more():
    """FIX-2, the founder's option A (2026-09-24): Routemark names no cause, so there is no field
    whose values are causes. The two fixed-value fields a run keeps are its review's verdict and
    whose failure it was, which the Controller records. TEAM-1 format 5 (the founder's yes of 2026-10-18)
    adds two more: the finding category the Controller may pick at `attribute`, and the containment the run
    was started with. Neither is a cause."""
    from routemark import project, state

    assert state.RECORD_KINDS["runs"] == {
        "attribution": ("delegate", "routemark", "contract", "environment"),
        "verdict": ("pass", "pass-with-findings", "fail"),
        "category": ("tests-missing", "wrong-file-touched", "did-not-run-the-check", "did-not-follow-the-task",
                     "other"),
        "containment": ("open", "sandboxed", "image"),  # the third, the founder's 0 A of 2026-10-29 (ROU-200)
    }
    assert state.RECORD_KINDS["runs"]["containment"] == project.CONTAINMENT
