"""The cost of delegating, measured by the rule table (ROU-191; MEAS-7 as the founder reworded it on 2026-10-21).

His B of 2026-10-21: "what did delegating this task cost my Controller? That is the loop. The ledger should ask
the second, name it so"; the rule table in `docs/rou-191-loop-rule-2026-10-21.md`: "The rule table stands". The
delegation itself is the turns inside the task's window placed by WHEN they happened and WHAT they did, never by
what they said. The table changes today's placing (`measure.by_activity`) in exactly two places:

- a read or a write inside the project BEFORE the first attempt started is the task's own cost, `study`, in
  none of the three; today a `Read` there is review and a write there is building;
- a shell command is placed by the path it names, as a `Read` or a `Write` is: review after the attempt
  ended, study before it; today it is placed nowhere.

And two more at his answers of 2026-10-21 (the joined fix pass): running the tests before the first attempt
started is study, like a read inside the project (his A); an MCP tool is placed nowhere, the table's last row.

And one new fact: the first turn after the attempt ended carries its cache write as the session written again
after the wait (`rebuilt`), inside delegating's total and kept apart, with the minutes the wait took.

Every session here is MADE, with made text, in pytest's own directory; nothing reads a real session or the real
state home. The four real windows from another project are the build's check, in its report, never in a test.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from routemark import measure

START = datetime(2026, 10, 21, 9, 0, tzinfo=UTC)


def _at(minutes: float) -> datetime:
    return START + timedelta(minutes=minutes)


def _session(where: Path, turns: list[dict]) -> Path:
    """One Claude Code session of the given turns: `at`, `output`, `write`, and a tool with its input."""
    where.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for number, turn in enumerate(turns, start=1):
        content = []
        if turn.get("tool"):
            content.append({"type": "tool_use", "id": f"tu_{number}", "name": turn["tool"],
                            "input": turn.get("tool_input") or {}})
        lines.append(json.dumps({
            "type": "assistant", "sessionId": "a-made-session", "timestamp": turn["at"].isoformat(),
            "message": {"id": f"msg_{number}", "content": content, "usage": {
                "input_tokens": turn.get("input", 0), "output_tokens": turn.get("output", 0),
                "cache_read_input_tokens": turn.get("cache_read", 0),
                "cache_creation_input_tokens": turn.get("write", 0)}}}))
    where.write_text("\n".join(lines) + "\n")
    return where


def _read(project_root: Path, name: str = "app.py") -> dict:
    return {"tool": "Read", "tool_input": {"file_path": str(project_root / name)}}


def _edit(project_root: Path, name: str = "app.py") -> dict:
    return {"tool": "Edit", "tool_input": {"file_path": str(project_root / name)}}


def _bash(command: str) -> dict:
    return {"tool": "Bash", "tool_input": {"command": command}}


@pytest.fixture
def project():
    """A made project path that exists nowhere: a path is compared as text, and pytest's own temporary
    directory has the word `pytest` in it, which says a shell command was running the result."""
    return Path("/a-made-machine/work/a-project")


# --- 1. a read or a write inside the project before the first attempt started is study ---------------


def test_a_read_inside_the_project_before_the_first_attempt_is_study_not_review(tmp_path, project):
    """Before the attempt there is no result to read: the Controller is studying the task, which it does
    whichever way it works. Today's rule places that `Read` as review; the table places it in none of the
    three and counts it apart, with the cache write of the turn after it, by the same before-rule. The same
    `Read` after the attempt ended is still review."""
    first_started = _at(5)
    session = _session(tmp_path / "s.jsonl", [
        {"at": _at(1), "output": 100, **_read(project)},                       # study
        {"at": _at(2), "output": 200, "write": 50, **_edit(project)},          # study; its write follows study
        {"at": _at(6), "output": 400, "write": 70, **_bash("routemark wait --run 20261021T090500-aaaaaa")},
        {"at": _at(12), "output": 800, **_read(project)},                      # review: after the attempt
    ])
    placed = measure.by_activity(session, START, _at(20), project, first_started=first_started, ended=[_at(10)])
    assert placed["study"] == 100 + 200 + 50 + 70, placed  # the wait turn's write follows the edit, study
    assert placed["review"] == 800, placed
    assert placed["building"] == 0, placed
    assert placed["delegating"] == 400, placed


def test_without_a_first_start_a_read_or_a_write_inside_the_project_places_nothing(tmp_path, project):
    """A window with no first start cannot tell study from review, and nothing is guessed: such a turn
    places nothing, as a turn with no time does. The rows that do not depend on the attempt's time stand."""
    session = _session(tmp_path / "s.jsonl", [
        {"at": _at(1), "output": 100, **_read(project)},
        {"at": _at(2), "output": 200, **_edit(project)},
        {"at": _at(3), "output": 400, **_bash("routemark delegate --project .")},
    ])
    placed = measure.by_activity(session, START, _at(20), project)
    assert placed == {"delegating": 400, "building": 0, "review": 0, "study": 0, "rebuilt": None}, placed


# --- 2. a shell command is placed by the path it names ------------------------------------------------


def test_a_shell_command_naming_a_path_inside_the_project_is_review_after_the_attempt_and_study_before(
        tmp_path, project):
    """`cat`, `grep`, `sed` on a file inside the project: the same test a `Read` gets, by time. A command
    naming a path nowhere Routemark knows, or a relative path it cannot resolve, places nothing, as today."""
    session = _session(tmp_path / "s.jsonl", [
        {"at": _at(1), "output": 100, **_bash(f"grep -n main {project}/app.py")},          # study
        {"at": _at(2), "output": 200, **_bash("sed -n 1,5p src/app.py")},                  # cannot be resolved
        {"at": _at(12), "output": 400, **_bash(f"cd {project} && git diff --stat")},      # review
        {"at": _at(13), "output": 800, **_bash("cat /a-made-machine/elsewhere.md")},     # nothing
    ])
    placed = measure.by_activity(session, START, _at(20), project, first_started=_at(5), ended=[_at(10)])
    assert placed["study"] == 100, placed
    assert placed["review"] == 400, placed
    assert placed["delegating"] == 0 and placed["building"] == 0, placed


def test_the_routemark_and_state_home_tests_keep_their_order_over_the_path_and_a_test_run_goes_by_time(
        tmp_path, project, monkeypatch):
    """The path rule comes last, before "places nothing": a `routemark` command naming the project is
    delegating and a look into the state home is delegating, exactly as before. Running the tests, wherever
    they are run, is review after the first attempt started and study before it, like a read inside the
    project (the founder's A of 2026-10-21: running the tests before the first attempt is study)."""
    home = Path("/a-pretend-machine/.routemark")
    monkeypatch.setenv("ROUTEMARK_HOME", str(home))
    session = _session(tmp_path / "s.jsonl", [
        {"at": _at(1), "output": 100, **_bash(f"routemark delegate --project {project}")},
        {"at": _at(2), "output": 200, **_bash(f"cd {project} && pytest -q")},                   # study: before
        {"at": _at(3), "output": 400, **_bash(f"ls {home}/work/20261021T090500-aaaaaa.judged {project}")},
        {"at": _at(12), "output": 800,
         **_bash(f"cd {home}/work/20261021T090500-aaaaaa.judged && pytest -q")},               # review: after
    ])
    placed = measure.by_activity(session, START, _at(20), project, first_started=_at(5), ended=[_at(10)])
    assert placed["delegating"] == 100 + 400 and placed["review"] == 800 and placed["study"] == 200, placed


# --- 3. the first turn after the attempt ended carries its cache write as the session written again -----


def test_the_first_turn_after_the_attempt_ended_carries_its_cache_write_as_the_session_written_again(
        tmp_path, project):
    """The session written again after the wait: that turn's cache write goes into delegating whatever the
    turn before it was doing, and is kept apart as `rebuilt` with the minutes between it and the turn before.
    The turn's own tokens still go by what it did; the next turn's write follows it as before."""
    session = _session(tmp_path / "s.jsonl", [
        {"at": _at(6), "output": 100, **_bash("routemark delegate --project .")},
        {"at": _at(7), "output": 50, "write": 10, "tool": None},                        # prose: nothing
        {"at": _at(60), "output": 300, "write": 5000, **_read(project)},                # first turn after
        {"at": _at(61), "output": 20, "write": 40, "tool": None},                       # its write follows review
    ])
    placed = measure.by_activity(session, START, _at(90), project, first_started=_at(5), ended=[_at(10)])
    assert placed["rebuilt"] == {"tokens": 5000, "minutes": 53}, placed
    assert placed["delegating"] == 100 + 10 + 5000, placed  # the prose turn's write follows the delegate
    assert placed["review"] == 300 + 40, placed


def test_no_turn_after_the_attempt_ended_inside_the_window_gives_no_rebuild(tmp_path, project):
    session = _session(tmp_path / "s.jsonl", [
        {"at": _at(6), "output": 100, "write": 10, **_bash("routemark delegate --project .")},
    ])
    placed = measure.by_activity(session, START, _at(9), project, first_started=_at(5), ended=[_at(10)])
    assert placed["rebuilt"] is None, placed
    assert measure.by_activity(session, START, _at(90), project, first_started=_at(5))["rebuilt"] is None
