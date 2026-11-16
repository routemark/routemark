"""The Controller's session, matched by time when not by directory; a Codex worker read into its parent's
figure (MEAS-7 as reworded on the founder's yes of 2026-10-08; the round of 2026-10-09, track 1).

His words: "Where no Controller session matches the project by directory, the Controller's session being
written at the moment of delegation is taken and the record says 'matched by time, not by directory'. A
Codex worker's rollout spawned from the Controller's session is read into the Controller's figure and said
so." And his decision A of 2026-09-24 stands: Routemark never guesses between sessions, so two sessions
being written at the moment are `ambiguous`, in words that name the time.

The overnight of 2026-10-08 is the case: every project was a copy under the temp folder, so no session was
recorded against it or a folder containing it, and every one of the night's nine runs carried no figure.

Everything here is SYNTHETIC: rollouts and transcripts written under a throwaway HOME, records under a
throwaway state home. A rollout is read by its lines' TYPE and KEYS only (`session_meta`: `id`,
`timestamp`, `cwd`, `cli_version`, `source.subagent.thread_spawn.parent_thread_id`; `token_usage_record`:
its timestamp and totals), and a test plants a value on another line to show nothing else is kept.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from routemark import controller_usage, measure, report
from test_report_claude_usage import A1, _attempt, _keep, home  # noqa: F401

UTC = timezone.utc
START = datetime(2026, 10, 8, 3, 44, 34, tzinfo=UTC)  # the night's first real delegation
END = datetime(2026, 10, 8, 4, 10, 0, tzinfo=UTC)
BEFORE = START - timedelta(minutes=30)
AFTER = START + timedelta(minutes=6)
MUCH_LATER = END + timedelta(hours=1)
PLANTED = "sk-ant-api03-" + "P" * 80
BY_TIME = "matched by time, not by directory"


def _at(when: datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _rollout(home: Path, name: str, *, id: str, first: datetime, last_write: datetime, cwd: str,
             parent: str | None = None, usage=(), thread: str | None = None, extra_line: dict | None = None) -> Path:
    """A Codex rollout under the pretend HOME's Codex home, its file last written at `last_write`."""
    folder = home / ".codex" / "sessions" / "2026" / "10" / "08"
    folder.mkdir(parents=True, exist_ok=True)
    source = {"subagent": {"thread_spawn": {"parent_thread_id": parent, "depth": 1}}} if parent else "vscode"
    meta = {"timestamp": _at(first), "type": "session_meta", "ordinal": 0,
            "payload": {"id": id, "timestamp": _at(first), "cwd": cwd, "cli_version": "0.162.0", "source": source,
                        "originator": "Codex Desktop", "model": ["a-model"]}}
    lines = [meta]
    if extra_line:
        lines.append(extra_line)
    for number, (when, total) in enumerate(usage, start=1):
        lines.append({"timestamp": _at(when), "type": "token_usage_record", "ordinal": number,
                      "payload": {"thread_id": thread or id, "thread_token_usage": {
                          "input_tokens": total, "cached_input_tokens": 0, "output_tokens": 0, "total_tokens": total}}})
    path = folder / f"rollout-{name}.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    os.utime(path, (last_write.timestamp(), last_write.timestamp()))
    return path


def _transcript(home: Path, slug: str, *, first: datetime, last_write: datetime, inside: int) -> Path:
    """A Claude Code transcript for some other directory, one turn inside the window."""
    folder = home / ".claude" / "projects" / slug
    folder.mkdir(parents=True, exist_ok=True)
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": _at(first), "cwd": "/somewhere/else",
              "message": {"role": "user", "content": "go"}},
             {"type": "assistant", "sessionId": "s-1", "timestamp": _at(START + timedelta(minutes=2)),
              "message": {"id": "m1", "usage": {"input_tokens": inside, "output_tokens": 0}}}]
    path = folder / "s-1.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    os.utime(path, (last_write.timestamp(), last_write.timestamp()))
    return path


@pytest.fixture
def temp_project(home):
    """A project under a temp folder: no session is recorded against it or any folder containing it."""
    project = home / "T" / "copy-of-the-project"
    project.mkdir(parents=True)
    return project


def _spent(project: Path, told=None) -> dict:
    given = {} if told is None else {"told": told}
    return measure._controller(project, START.isoformat(), END.isoformat(), **given)


# --- 1. by time, when not by directory --------------------------------------------------------------


def test_the_one_session_being_written_at_the_moment_is_matched_by_time(home, temp_project):
    where = _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd="/the/workspace/root",
                     usage=((BEFORE + timedelta(seconds=10), 100), (START + timedelta(minutes=5), 400)))
    part = _spent(temp_project)
    assert part["tokens"] == 300, part  # the window's own usage, read as today
    assert part["name"] == "codex" and part["session"] == str(where), part
    said = " ".join(part["notes"])
    assert BY_TIME in said, said
    assert START.isoformat() in said, said


def test_a_session_not_being_written_at_the_moment_is_not_a_candidate(home, temp_project):
    _rollout(home, "ended", id="e-1", first=BEFORE, last_write=START - timedelta(minutes=1), cwd="/w",
             usage=((BEFORE, 10),))
    _rollout(home, "later", id="l-1", first=AFTER, last_write=MUCH_LATER, cwd="/w", usage=((AFTER, 10),))
    part = _spent(temp_project)
    assert part["tokens"] is None and part["session"] is None, part
    assert "No session record for" in " ".join(part["notes"]), part["notes"]  # today's note


def test_two_sessions_being_written_at_the_moment_are_ambiguous_in_words_that_name_the_time(home, temp_project):
    _rollout(home, "one", id="o-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    _rollout(home, "two", id="t-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    part = _spent(temp_project)
    assert part["tokens"] is None and part["session"] is None, part
    said = " ".join(part["notes"])
    assert START.isoformat() in said and "not read" in said, said
    assert "2 session records" in said, said


def test_a_claude_code_session_being_written_at_the_moment_is_matched_by_time_too(home, temp_project):
    where = _transcript(home, "-somewhere-else", first=BEFORE, last_write=MUCH_LATER, inside=70)
    part = _spent(temp_project)
    assert part["tokens"] == 70 and part["name"] == "claude-code" and part["session"] == str(where), part
    assert BY_TIME in " ".join(part["notes"]), part["notes"]


def test_the_directory_match_stays_first(home, temp_project):
    """A session recorded against the project is read as today, and nothing says it was matched by time."""
    _rollout(home, "live", id="l-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    where = _rollout(home, "mine", id="m-1", first=BEFORE, last_write=MUCH_LATER, cwd=str(temp_project),
                     usage=((BEFORE, 10), (START + timedelta(minutes=1), 60)))
    part = _spent(temp_project)
    assert part["tokens"] == 50 and part["session"] == str(where), part
    assert BY_TIME not in " ".join(part["notes"]), part["notes"]


def test_only_the_controller_the_run_was_told_is_looked_for_by_time(home, temp_project):
    _transcript(home, "-somewhere-else", first=BEFORE, last_write=MUCH_LATER, inside=70)
    where = _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    part = _spent(temp_project, told="codex")
    assert part["session"] == str(where) and part["name"] == "codex", part


# --- 2. the worker rule -----------------------------------------------------------------------------


def test_a_worker_spawned_from_the_session_is_read_into_its_figure_and_said(home, temp_project):
    _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w",
             usage=((BEFORE + timedelta(seconds=10), 100), (START + timedelta(minutes=5), 400)))
    _rollout(home, "w", id="w-1", first=AFTER, last_write=MUCH_LATER, cwd="/w", parent="p-1",
             usage=((AFTER + timedelta(minutes=1), 90),))
    part = _spent(temp_project)
    assert part["tokens"] == 390, part  # 300 of its own and the worker's 90
    said = " ".join(part["notes"])
    assert "includes 1 worker session(s) spawned from it" in said, said
    assert BY_TIME in said, said


def test_a_worker_spawned_inside_the_window_is_never_a_candidate_of_its_own(home, temp_project):
    """By directory: the parent and a worker it spawned after the window opened both spent inside it.
    Today that is two sessions that spent, `ambiguous`; the worker is the parent's own work."""
    where = _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd=str(temp_project),
                     usage=((BEFORE + timedelta(seconds=10), 100), (START + timedelta(minutes=5), 400)))
    _rollout(home, "w", id="w-1", first=AFTER, last_write=MUCH_LATER, cwd=str(temp_project), parent="p-1",
             usage=((AFTER + timedelta(minutes=1), 90),))
    part = _spent(temp_project)
    assert part["session"] == str(where), part
    assert part["tokens"] == 390, part
    assert "includes 1 worker session(s) spawned from it" in " ".join(part["notes"]), part["notes"]


def test_a_session_that_is_itself_a_worker_is_its_own_figure_and_says_its_parent_is_not_read(home, temp_project):
    """The night's Controllers: each a worker of the manager, which is beside, never in, their figure."""
    _rollout(home, "c", id="c-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", parent="manager-1",
             usage=((BEFORE + timedelta(seconds=10), 100), (START + timedelta(minutes=5), 400)))
    part = _spent(temp_project)
    assert part["tokens"] == 300, part
    said = " ".join(part["notes"])
    assert "spawned from session manager-1" in said and "not read" in said, said


def test_the_manager_and_its_three_controllers_all_live_at_once_are_ambiguous(home, temp_project):
    """The overnight's shape at 03:44 UTC: the manager and three Controllers spawned from it, all being
    written. Nothing by type and keys says which of them drove this task: never guessed."""
    _rollout(home, "m", id="m-1", first=BEFORE - timedelta(minutes=30), last_write=MUCH_LATER, cwd="/w",
             usage=((START, 10),))
    for n in range(3):
        _rollout(home, f"c{n}", id=f"c-{n}", first=BEFORE, last_write=MUCH_LATER, cwd="/w", parent="m-1",
                 usage=((START + timedelta(minutes=n + 1), 100),))
    part = _spent(temp_project)
    assert part["tokens"] is None, part
    said = " ".join(part["notes"])
    assert "4 session records" in said and START.isoformat() in said and "not read" in said, said


def test_a_rollout_is_read_by_type_and_keys_only(home):
    planted = {"timestamp": _at(BEFORE), "type": "response_item", "ordinal": 1,
               "payload": {"type": "function_call_output", "output": "the value is " + PLANTED}}
    where = _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", parent="m-1",
                     usage=((START, 10),), extra_line=planted)
    meta = controller_usage.codex_session_meta(where)
    assert set(meta) == {"id", "timestamp", "cwd", "cli_version", "parent"}, meta
    assert meta["id"] == "p-1" and meta["parent"] == "m-1" and meta["cli_version"] == "0.162.0", meta
    assert PLANTED not in json.dumps(meta, default=str)
    live = controller_usage.being_written_at("codex", START, home)
    assert [path for path, _ in live] == [where], live
    assert PLANTED not in json.dumps([facts for _, facts in live], default=str)


# --- 3. the same rule at report time ----------------------------------------------------------------


def _merged_with_no_session(project: Path, run_id: str = A1, **more) -> dict:
    record = _attempt(run_id, START.isoformat(), merged=END.isoformat(), project=str(project), name=None)
    record["controller"] = "codex"
    # A mark on the first attempt: the overnight's tasks carried `--estimate`. A run with neither mark is
    # delegated by hand, charged nothing at the merge and nothing at report time (the fix pass, 2026-10-09).
    record["task"] = {"estimate_tokens": 1000}
    record.update(more)
    return record


def test_a_merged_task_whose_record_carries_no_session_is_matched_at_report_time(home, temp_project):
    _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w",
             usage=((BEFORE + timedelta(seconds=10), 100), (START + timedelta(minutes=5), 400)))
    _keep({A1: _merged_with_no_session(temp_project)})
    usage = measure.claude_usage(report._all_records()[0])
    (task,) = usage["tasks"]
    assert task["fresh"] == 300, task
    assert task["controller"] == "codex" and task["session"], task
    said = " ".join(task["notes"])
    assert BY_TIME in said, said
    assert "carry no Controller session" not in said, said


def test_a_merged_task_with_no_session_and_two_live_at_the_moment_has_no_figure_and_names_the_time(home, temp_project):
    _rollout(home, "one", id="o-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    _rollout(home, "two", id="t-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    _keep({A1: _merged_with_no_session(temp_project)})
    usage = measure.claude_usage(report._all_records()[0])
    (task,) = usage["tasks"]
    assert task["fresh"] is None, task
    said = " ".join(task["notes"])
    assert START.isoformat() in said and "2 session records" in said, said


# --- 5. the session on the run at delegation time (`controller_session`) -----------------------------


def test_the_session_a_first_attempt_recorded_is_read_at_report_time_with_the_checks_applied(home, temp_project):
    inside = _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w",
                      usage=((BEFORE + timedelta(seconds=10), 100), (START + timedelta(minutes=5), 400)))
    outside = home / "elsewhere" / "rollout-x.jsonl"
    outside.parent.mkdir()
    outside.write_bytes(inside.read_bytes())
    B1 = "20261008T035000-bbbbbb"
    _keep({A1: _merged_with_no_session(temp_project, controller_session=str(inside)),
           B1: _merged_with_no_session(temp_project, B1, controller_session=str(outside))})
    usage = measure.claude_usage(report._all_records()[0])
    tasks = {task["run"]: task for task in usage["tasks"]}
    assert tasks[A1]["fresh"] == 300 and tasks[A1]["session"] == str(inside), tasks[A1]
    assert "controller_session" in " ".join(tasks[A1]["notes"]), tasks[A1]["notes"]
    assert tasks[B1]["fresh"] is None, tasks[B1]
    assert "not under this machine's ~/.claude/projects or Codex's home" in " ".join(tasks[B1]["notes"]), tasks[B1]


def test_the_finder_at_a_moment_names_the_session_or_nothing(home, temp_project):
    assert measure.session_at(temp_project, START.isoformat(), "codex") is None
    where = _rollout(home, "p", id="p-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    assert measure.session_at(temp_project, START.isoformat(), "codex") == str(where)
    _rollout(home, "q", id="q-1", first=BEFORE, last_write=MUCH_LATER, cwd="/w", usage=((START, 100),))
    assert measure.session_at(temp_project, START.isoformat(), "codex") is None  # ambiguous: nothing recorded
