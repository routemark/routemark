"""The session that called a delegation, taken from what the Controller told the command (MEAS-7, OBS-7).

The founder's sentence (2026-10-10, M1 of the team edition's build): "Where the Controller told the command
that delegated the task which session it is, that session is the one read and neither rule is needed; what
it told is believed only for the Controller the command names."

Measured 2026-10-08: Claude Code sets `CLAUDE_CODE_SESSION_ID` in the environment of every command it
starts, and Codex sets `CODEX_THREAD_ID`. The ids are INHERITED by whatever a command starts, so one is
believed only for the Controller the command names: with `--controller claude-code` only
`CLAUDE_CODE_SESSION_ID` is looked at, with `--controller codex` only `CODEX_THREAD_ID`, and with no
Controller named, or any other name, neither is. The value is checked to be an id of hex digits and dashes
before anything else is done with it, and is used to pick ONE file out of the Controller's own session
folder: a plain file, never a link. Not found, not believed or not there: the finder of 2026-10-09 runs
exactly as it did (`tests/test_controller_session_on_the_record.py`).

Everything here is SYNTHETIC: session files written by the test under a throwaway HOME, holding only the
keys the reader needs. Nothing reads a real session file, and the suite's own Controller is not in the
environment a test starts with (`tests/support/safe_home.py`).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import controller_usage, measure  # noqa: E402
from test_delegate import go, ready  # noqa: E402, F401  (fixtures)
from test_discover import machine  # noqa: E402, F401  (fixtures)
from test_project import repo  # noqa: E402, F401  (fixtures)

UTC = timezone.utc
CLAUDE, CODEX = "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID"
ONE = "0a1b2c3d-1111-4222-8333-444455556666"
TWO = "0a1b2c3d-9999-4222-8333-444455556666"
THREE = "0199c0de-7777-7abc-8def-0123456789ab"
NO_FILE = "ffffffff-0000-4000-8000-000000000000"


def _transcript(home: Path, session_id: str, *, slug: str = "-somewhere-else", cwd: str = "/somewhere/else",
                spent: int = 70) -> Path:
    """A Claude Code session begun an hour ago and written just now, one turn a minute ago."""
    folder = Path(home) / ".claude" / "projects" / slug
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC)
    lines = [{"type": "user", "sessionId": session_id, "timestamp": (now - timedelta(hours=1)).isoformat(),
              "cwd": cwd},
             {"type": "assistant", "sessionId": session_id, "timestamp": (now - timedelta(minutes=1)).isoformat(),
              "message": {"id": "m1", "usage": {"input_tokens": spent, "output_tokens": 0}}}]
    path = folder / f"{session_id}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def _rollout(home: Path, session_id: str, *, named: str | None = None, cwd: str = "/somewhere/else") -> Path:
    """A Codex rollout begun an hour ago and written just now. `named` is the id its FILE NAME ends with."""
    day = Path(home) / ".codex" / "sessions" / "2026" / "10" / "10"
    day.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC)
    lines = [{"type": "session_meta", "timestamp": (now - timedelta(hours=1)).isoformat(), "ordinal": 0,
              "payload": {"id": session_id, "cwd": cwd, "cli_version": "0.162.0", "source": "vscode"}},
             {"type": "token_usage_record", "timestamp": (now - timedelta(minutes=1)).isoformat(), "ordinal": 1,
              "payload": {"thread_id": session_id, "thread_token_usage": {"input_tokens": 100, "output_tokens": 10}}}]
    path = day / f"rollout-2026-10-10T00-00-00-{named or session_id}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A HOME of the test's own, with no Controller's id in the environment."""
    user = tmp_path / "user"
    user.mkdir()
    monkeypatch.setenv("HOME", str(user))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.delenv(CLAUDE, raising=False)
    monkeypatch.delenv(CODEX, raising=False)
    return user


# --- 1. what the command was told, and for which Controller it is believed ---------------------------


def test_claude_code_told_is_the_session_file_of_that_name(home, monkeypatch):
    _transcript(home, TWO)
    where = _transcript(home, ONE, slug="-another-folder")
    monkeypatch.setenv(CLAUDE, ONE)
    assert controller_usage.session_told("claude-code", home) == where


def test_codex_told_is_the_rollout_whose_name_ends_with_the_id_and_whose_own_first_record_carries_it(
        home, monkeypatch):
    _rollout(home, TWO)
    where = _rollout(home, THREE)
    monkeypatch.setenv(CODEX, THREE)
    assert controller_usage.session_told("codex", home) == where


def test_a_rollout_named_for_the_id_whose_own_record_carries_another_is_not_it(home, monkeypatch):
    _rollout(home, TWO, named=THREE)  # the name ends with THREE; its session_meta says TWO
    monkeypatch.setenv(CODEX, THREE)
    assert controller_usage.session_told("codex", home) is None


def test_a_rollout_whose_record_carries_the_id_under_another_name_is_not_it(home, monkeypatch):
    _rollout(home, THREE, named=TWO)  # its session_meta says THREE; the name ends with TWO
    monkeypatch.setenv(CODEX, THREE)
    assert controller_usage.session_told("codex", home) is None


def test_an_id_told_for_the_other_controller_is_not_believed(home, monkeypatch):
    """The ids are inherited: a Codex command was seen carrying a Claude Code id from an earlier session."""
    _transcript(home, ONE)
    monkeypatch.setenv(CLAUDE, ONE)
    assert controller_usage.session_told("codex", home) is None  # CODEX_THREAD_ID is the only one looked at
    rollout = _rollout(home, THREE)
    monkeypatch.setenv(CODEX, THREE)
    assert controller_usage.session_told("codex", home) == rollout  # both present: only its own is read
    monkeypatch.delenv(CLAUDE)
    assert controller_usage.session_told("claude-code", home) is None  # CLAUDE_CODE_SESSION_ID is the only one


def test_a_codex_id_that_happens_to_name_a_claude_code_file_is_not_that_file(home, monkeypatch):
    _transcript(home, ONE)
    monkeypatch.setenv(CODEX, ONE)
    assert controller_usage.session_told("codex", home) is None


@pytest.mark.parametrize("named", [None, "", "  ", "pi", "Claude-Code", "claude", "claude-code ", 7])
def test_with_no_controller_named_or_any_other_name_neither_is_believed(home, monkeypatch, named):
    _transcript(home, ONE)
    _rollout(home, THREE)
    monkeypatch.setenv(CLAUDE, ONE)
    monkeypatch.setenv(CODEX, THREE)
    assert controller_usage.session_told(named, home) is None


@pytest.mark.parametrize("value", [
    "", " ", "not an id", "zzzz", "~", "/an/absolute/path", "../elsewhere/the-other", "..", ".",
    ONE + "/../" + TWO, ONE + "\n", " " + ONE, ONE + ".jsonl", "*", ONE[:-1] + "g",
])
@pytest.mark.parametrize("controller, variable", [("claude-code", CLAUDE), ("codex", CODEX)])
def test_a_malformed_value_and_a_value_shaped_like_a_path_are_not_believed_and_nothing_is_raised(
        home, monkeypatch, value, controller, variable):
    _transcript(home, ONE)
    _transcript(home, TWO)
    _rollout(home, ONE)
    # A file a value joined into a path unchecked would reach: `<projects>/<a folder>/../elsewhere/the-other.jsonl`.
    reachable = home / ".claude" / "projects" / "elsewhere" / "the-other.jsonl"
    reachable.parent.mkdir(parents=True)
    reachable.write_text(json.dumps({"type": "user", "sessionId": "x"}) + "\n")
    monkeypatch.setenv(variable, value)
    assert controller_usage.session_told(controller, home) is None
    assert measure.session_told(controller) is None


def test_a_value_of_another_shape_is_not_believed_even_where_a_session_file_bears_that_name(home, monkeypatch):
    """The shape is checked before anything else is done with the value: not hex digits and dashes, not an
    id, whatever file happens to be called that."""
    _transcript(home, "the-session-open-here")
    _rollout(home, "sess-codex")
    monkeypatch.setenv(CLAUDE, "the-session-open-here")
    monkeypatch.setenv(CODEX, "sess-codex")
    assert controller_usage.session_told("claude-code", home) is None
    assert controller_usage.session_told("codex", home) is None


def test_an_id_that_names_no_file_is_not_found(home, monkeypatch):
    _transcript(home, ONE)
    _rollout(home, THREE)
    monkeypatch.setenv(CLAUDE, NO_FILE)
    monkeypatch.setenv(CODEX, NO_FILE)
    assert controller_usage.session_told("claude-code", home) is None
    assert controller_usage.session_told("codex", home) is None


def test_with_no_session_folder_at_all_nothing_is_found_and_nothing_is_raised(home, monkeypatch):
    monkeypatch.setenv(CLAUDE, ONE)
    monkeypatch.setenv(CODEX, THREE)
    assert controller_usage.session_told("claude-code", home) is None
    assert controller_usage.session_told("codex", home) is None


def test_a_link_in_the_claude_code_session_files_place_is_not_followed(home, monkeypatch):
    real = _transcript(home, TWO)
    link = real.parent / f"{ONE}.jsonl"
    link.symlink_to(real)
    monkeypatch.setenv(CLAUDE, ONE)
    assert controller_usage.session_told("claude-code", home) is None
    monkeypatch.setenv(CLAUDE, TWO)
    assert controller_usage.session_told("claude-code", home) == real  # the plain file beside it is found


def test_a_link_in_the_codex_rollouts_place_is_not_followed(home, monkeypatch):
    elsewhere = home / "elsewhere"
    elsewhere.mkdir()
    real = _rollout(home, THREE)
    kept = elsewhere / real.name
    real.rename(kept)
    real.symlink_to(kept)
    monkeypatch.setenv(CODEX, THREE)
    assert controller_usage.session_told("codex", home) is None


def test_a_folder_in_the_session_files_place_is_not_a_session(home, monkeypatch):
    folder = home / ".claude" / "projects" / "-somewhere-else" / f"{ONE}.jsonl"
    folder.mkdir(parents=True)
    monkeypatch.setenv(CLAUDE, ONE)
    assert controller_usage.session_told("claude-code", home) is None


def test_two_files_of_that_name_are_not_told_apart(home, monkeypatch):
    """Routemark never guesses between sessions (the founder's decision A, 2026-09-24)."""
    _transcript(home, ONE, slug="-one-folder")
    _transcript(home, ONE, slug="-another-folder")
    monkeypatch.setenv(CLAUDE, ONE)
    assert controller_usage.session_told("claude-code", home) is None


def test_what_goes_on_a_record_is_the_path_as_text_and_reading_it_never_raises(home, monkeypatch):
    where = _transcript(home, ONE)
    monkeypatch.setenv(CLAUDE, ONE)
    assert measure.session_told("claude-code") == str(where)

    def broken(*args, **kwargs):
        raise RuntimeError("the folder could not be read")

    monkeypatch.setattr(controller_usage, "session_told", broken)
    assert measure.session_told("claude-code") is None  # POL-4: a figure is never a reason to stop work


# --- 1a. which folder a Claude Code session is kept for (the founder's 3 B of 2026-10-10) -------------
#
# Asked of ONE file, the session a Controller told, the two ways the finder asks it of a project's
# folders: the folder the file is in bears Claude Code's name for a directory, else the session says
# what its own directory was. `measure` reads the answer to refuse a told session kept for a folder
# above the project (`tests/test_session_told_is_read.py`).


def _named_for(folder) -> str:
    return "".join("-" if ch in "/." else ch for ch in str(folder))


def test_a_session_is_kept_for_the_project_or_for_a_folder_above_it_nearest_first(home):
    project_root = home / "work" / "checkout" / "app"
    its_own = _transcript(home, ONE, slug=_named_for(project_root), cwd=str(project_root))
    above = _transcript(home, TWO, slug=_named_for(project_root.parent), cwd=str(project_root.parent))
    two_above = _transcript(home, THREE, slug=_named_for(project_root.parent.parent),
                            cwd=str(project_root.parent.parent))
    kept_for = controller_usage.claude_code_kept_for
    assert kept_for(its_own, project_root, home) == project_root
    assert kept_for(above, project_root, home) == project_root.parent
    assert kept_for(two_above, project_root, home) == project_root.parent.parent
    assert kept_for(its_own, project_root.parent, home) is None, "a folder BELOW is not one that contains it"


def test_a_session_says_its_own_directory_where_the_folders_name_is_not_one_routemark_can_spell(home):
    project_root = home / "my work" / "checkout" / "app"
    above = _transcript(home, ONE, slug="-a-name-not-spelt-here", cwd=str(project_root.parent))
    its_own = _transcript(home, TWO, slug="-another-name-not-spelt-here", cwd=str(project_root))
    assert controller_usage.claude_code_kept_for(above, project_root, home) == project_root.parent
    assert controller_usage.claude_code_kept_for(its_own, project_root, home) == project_root


def test_the_users_home_and_a_folder_elsewhere_are_not_a_folder_above_the_project(home):
    """The home contains every project on the machine, so it says nothing about which one a session
    was for: the rule `_containing` already holds for the finder."""
    project_root = home / "work" / "app"
    in_the_home = _transcript(home, ONE, slug=_named_for(home), cwd=str(home))
    above_the_home = _transcript(home, TWO, slug=_named_for(home.parent), cwd=str(home.parent))
    elsewhere = _transcript(home, THREE)  # kept for /somewhere/else
    for session in (in_the_home, above_the_home, elsewhere):
        assert controller_usage.claude_code_kept_for(session, project_root, home) is None, session


def test_a_session_file_that_says_nothing_or_cannot_be_read_is_kept_for_no_folder_and_nothing_is_raised(home):
    project_root = home / "work" / "app"
    folder = home / ".claude" / "projects" / "-a-name-not-spelt-here"
    folder.mkdir(parents=True)
    says_nothing = folder / f"{ONE}.jsonl"
    says_nothing.write_text(json.dumps({"type": "user", "sessionId": ONE}) + "\nnot json at all\n")
    assert controller_usage.claude_code_kept_for(says_nothing, project_root, home) is None
    assert controller_usage.claude_code_kept_for(folder / "not-there.jsonl", project_root, home) is None
    assert controller_usage.claude_code_kept_for(folder, project_root, home) is None  # a folder, not a file


# --- 2. at delegation: before the finder, and the finder unchanged where nothing was told -------------


def test_two_sessions_live_and_a_project_recorded_against_neither_records_the_one_told(ready, monkeypatch):
    """The pilot's shape (14 of 16 merged tasks blank on the MacBook): several sessions of one Controller
    being written, and the project a copy that no session is recorded against. The finder cannot tell two
    apart and records nothing; told which one it is, the command records that one."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, _ = ready
    one, two = _transcript(home, ONE), _transcript(home, TWO)
    began = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()

    untold, _ = go(ready, controller="claude-code", began=began)
    assert "controller_session" not in untold, untold.get("controller_session")  # today: two, never guessed

    monkeypatch.setenv(CLAUDE, ONE)
    account, _ = go(ready, controller="claude-code", began=began)
    assert account["controller"] == "claude-code"
    assert account["controller_session"] == str(one), account.get("controller_session")
    kept = json.loads((Path(home) / "state" / "runs" / account["run"] / "run.json").read_text())
    assert kept["controller_session"] == str(one)

    monkeypatch.setenv(CLAUDE, TWO)
    other, _ = go(ready, controller="claude-code", estimate="1000")  # no --began: the finder would find none
    assert other["controller_session"] == str(two), other.get("controller_session")


def test_codex_told_at_delegation_records_its_rollout(ready, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, _ = ready
    _rollout(home, TWO)
    where = _rollout(home, THREE)
    monkeypatch.setenv(CODEX, THREE)
    account, _ = go(ready, controller="codex", estimate="1000")
    assert account["controller_session"] == str(where), account.get("controller_session")


def test_an_id_told_for_the_other_controller_is_not_recorded_at_delegation(ready, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, _ = ready
    _transcript(home, ONE)
    monkeypatch.setenv(CLAUDE, ONE)  # inherited from a Claude Code session; the command names Codex
    account, _ = go(ready, controller="codex", estimate="1000")
    assert account["controller"] == "codex"
    assert "controller_session" not in account, account.get("controller_session")


@pytest.mark.parametrize("named", [None, "pi"])
def test_with_no_controller_named_or_another_name_nothing_told_is_recorded(ready, monkeypatch, named):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, _ = ready
    _transcript(home, ONE)
    _transcript(home, TWO)
    monkeypatch.setenv(CLAUDE, ONE)
    account, _ = go(ready, controller=named, estimate="1000")
    assert "controller_session" not in account, account.get("controller_session")


@pytest.mark.parametrize("value", ["not an id", "../elsewhere/the-other", "/an/absolute/path", NO_FILE])
def test_a_value_not_believed_or_naming_no_file_falls_back_to_the_finder_unchanged(ready, monkeypatch, value):
    """The one session recorded against the project spent a minute ago, inside the window from `--began`:
    the finder of 2026-10-09 writes it, exactly as it does with nothing told."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, project_root = ready
    slug = "".join("-" if ch in "/." else ch for ch in str(Path(project_root).resolve()))
    found = _transcript(home, "the-session-open-in-the-project", slug=slug, cwd=str(Path(project_root).resolve()))
    monkeypatch.setenv(CLAUDE, value)
    account, said = go(ready, controller="claude-code", began=(datetime.now(UTC) - timedelta(hours=1)).isoformat())
    assert account["controller_session"] == str(found), account.get("controller_session")
    assert not any(CLAUDE in line or value in line for line in said), said  # and nothing is said about it


def test_a_run_delegated_by_hand_records_no_session_even_when_one_is_told(ready, monkeypatch):
    """Left as it is, and stated to the founder: with neither `--began` nor `--estimate` no session is
    looked for (`measure._delegated_by_hand` is the discriminator), told or not."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, _ = ready
    _transcript(home, ONE)
    monkeypatch.setenv(CLAUDE, ONE)
    account, _ = go(ready, controller="claude-code")
    assert "task" not in account and "controller_session" not in account, account.get("controller_session")


# --- 3. `routemark direct begin` records the calling session the same way -----------------------------


def _begun(project_root, **given) -> dict:
    return measure.begin(project_root, say=lambda line: None, **given)


def test_direct_begin_records_the_session_it_was_told(ready, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, project_root = ready
    _transcript(home, TWO)
    where = _transcript(home, ONE)
    monkeypatch.setenv(CLAUDE, ONE)
    account = _begun(project_root, controller="claude-code")
    assert account["direct"]["controller"] == "claude-code"
    assert account["controller_session"] == str(where), account.get("controller_session")
    kept = json.loads((Path(home) / "state" / "runs" / account["run"] / "run.json").read_text())
    assert kept["controller_session"] == str(where)


@pytest.mark.parametrize("named, value", [(None, ONE), ("codex", ONE), ("pi", ONE), ("claude-code", NO_FILE),
                                          ("claude-code", "../elsewhere/the-other"), ("claude-code", "")])
def test_direct_begin_records_none_where_none_is_believed_or_found_as_today(ready, monkeypatch, named, value):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    home, project_root = ready
    _transcript(home, ONE)
    monkeypatch.setenv(CLAUDE, value)
    account = _begun(project_root, controller=named)
    assert "controller_session" not in account, account.get("controller_session")
    assert set(account) == {"run", "project", "direct", "started"}, sorted(account)  # the record as it was


# --- 4. the suite itself runs inside a Controller -----------------------------------------------------


def test_the_suites_own_controller_is_not_in_the_environment_a_test_starts_with():
    """A builder's shell carries `CLAUDE_CODE_SESSION_ID`, and Codex's carries `CODEX_THREAD_ID`: an
    in-process call would read the id of the session running the suite. `safe_home` takes both out for the
    whole session, in every worker; a test that wants one sets it."""
    assert CLAUDE not in os.environ and CODEX not in os.environ


def test_a_command_the_driver_starts_is_told_no_session_unless_the_test_says_so(tmp_path, monkeypatch):
    """The driver's subprocesses get the environment the pretend machine builds, and nothing of the
    process running the suite: a session id set HERE stands for the suite's own Controller's."""
    pretend = Machine(tmp_path)
    pretend.install_fake_harness()
    project_root = pretend.new_repo()
    assert routemark.add_project(pretend, project_root).returncode == 0
    where = _transcript(pretend.user_home, ONE)
    monkeypatch.setenv(CLAUDE, ONE)
    monkeypatch.setenv(CODEX, ONE)
    assert CLAUDE not in pretend.env() and CODEX not in pretend.env()

    done = routemark.delegate_said(pretend, project_root, estimate=1000, controller="claude-code")
    assert done.returncode == 0, done.stdout + done.stderr
    record = routemark.run_record(pretend, routemark.run_id_said(done))
    assert "controller_session" not in record, record.get("controller_session")

    done = routemark.delegate_said(pretend, project_root, estimate=1000, controller="claude-code",
                                   env={**pretend.env(), CLAUDE: ONE})
    assert done.returncode == 0, done.stdout + done.stderr
    record = routemark.run_record(pretend, routemark.run_id_said(done))
    assert record["controller_session"] == str(where), record.get("controller_session")
