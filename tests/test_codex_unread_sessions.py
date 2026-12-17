"""U8, the sentence (the usability round, 2026-10-05): what a Codex Controller's figure does not hold.

`measure._by_task_whole_windows` reads ONE Codex session file, and since the round of 2026-10-09 the worker
sessions spawned from it (`controller_usage.codex_with_workers`). A Codex session Routemark cannot tie to it
that way -- the probe's worker, a rollout of its own naming no parent (Codex's probe
`codex_separate_worker_transcript`: 130 reported, 900 unseen) -- is in no figure, and the notes say so.
MEAS-7 says the direct-work figure has "the subagents it used counted in"; for a Codex Controller that is
true only of the workers spawned from its session. The existing notes say it, for a Codex session's merged
tasks and its direct runs alike, and so do the places that put the same thing into words (`report`, the
console). A note is a string in a list already published: no new key. MEAS-7's own sentence is the
founder's and is not touched here.

Everything is SYNTHETIC: sessions and records written under a throwaway HOME and state home.
"""

from __future__ import annotations

import json
from pathlib import Path

from routemark import measure, report
from test_report_claude_usage import A1, D1, _keep, _attempt, _direct, _session, _turn, home  # noqa: F401

WORKER = "a Codex session Routemark cannot tie to"


def _usage(at, amount, thread="parent"):
    return {"type": "token_usage_record", "ordinal": amount, "timestamp": at,
            "payload": {"thread_id": thread, "thread_token_usage": {
                "input_tokens": amount, "output_tokens": 0, "cached_input_tokens": 0}}}


def _rollout(path: Path, cwd: str, *lines) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"type": "session_meta", "ordinal": 0, "timestamp": "2026-09-29T09:00:00Z",
            "payload": {"cwd": cwd, "session_id": path.stem}}
    path.write_text("\n".join(json.dumps(line) for line in (meta, *lines)) + "\n")
    return path


def _codex_direct(run_id, began, ended, session, project="/p"):
    return {"run": run_id, "project": project, "started": began,
            "direct": {"controller": "codex", "began": began}, "ended": ended,
            "cost": {"controller": {"name": "codex", "session": str(session)}, "delegate": None, "notes": []}}


def _parent_and_worker(folder: Path) -> Path:
    """The probe's two sessions: the parent's own 130 tokens, and a worker's 900 in a file of its own."""
    parent = _rollout(folder / "rollout-2026-09-29T09-00-00-parent.jsonl", "/p",
                      _usage("2026-09-29T09:59:00Z", 0), _usage("2026-09-29T10:00:00Z", 100),
                      _usage("2026-09-29T10:10:00Z", 130))
    _rollout(folder / "rollout-2026-09-29T10-02-00-child.jsonl", "/p",
             _usage("2026-09-29T10:02:00Z", 900, thread="child"))
    return parent


def test_a_codex_sessions_direct_run_and_merged_task_each_say_other_codex_sessions_are_not_read(tmp_path):
    parent = _parent_and_worker(tmp_path / "sessions")
    direct = _codex_direct(D1, "2026-09-29T09:59:30+00:00", "2026-09-29T10:11:00+00:00", parent)
    merged = _attempt(A1, "2026-09-29T10:05:00+00:00", began="2026-09-29T09:59:30+00:00",
                      merged="2026-09-29T10:11:00+00:00", session=parent, name="codex")
    read = measure.by_task(parent, [[(D1, direct)], [(A1, merged)]])
    assert read["reading"] == "whole window"
    assert WORKER in " ".join(read["notes"]), read["notes"]
    for task in read["tasks"]:
        assert task["fresh"] == 130 and task["subagents"] is None, task  # the figure is as it was
        assert WORKER in " ".join(task["notes"]), task["notes"]
        assert "not read" in " ".join(task["notes"]), task["notes"]


def test_a_claude_code_sessions_tasks_say_nothing_about_codex(tmp_path, home):
    session = _session(home, _turn("m1", "2026-09-29T10:55:00.000Z", output=20))
    record = _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session)
    read = measure.by_task(session, [[(D1, record)]])
    assert "Codex" not in " ".join(read["notes"] + read["tasks"][0]["notes"])


def test_the_baseline_and_the_headline_say_a_codex_worker_is_in_neither(home):
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    parent = _parent_and_worker(folder)
    _keep({D1: _codex_direct(D1, "2026-09-29T09:59:30+00:00", "2026-09-29T10:11:00+00:00", parent),
           A1: _attempt(A1, "2026-09-29T10:05:00+00:00", began="2026-09-29T09:59:30+00:00",
                        merged="2026-09-29T10:20:00+00:00", session=parent, name="codex")})
    usage = measure.claude_usage(report._all_records()[0])
    assert usage["baseline"]["fresh_per_task"] == 130, usage["baseline"]
    assert WORKER in " ".join(usage["baseline"]["notes"]), usage["baseline"]
    assert WORKER in " ".join(usage["notes"]), usage["notes"]
    assert set(usage["baseline"]) == {"fresh_per_task", "cache_read_per_task", "tasks", "absent", "by_model",
                                      "latest", "subagents", "notes",
                                      # The loop's means (MEAS-7, 2026-10-21); the summary sends none of them.
                                      "loop_per_task", "remainder_per_task", "rebuilt_per_task", "rebuilt_tasks",
                                      "without_loop", "kept_before_the_rule",
                                      # The session read again after an idle pause (2026-12-16); not sent either.
                                      "paused_per_task", "paused_tasks"}, "a key was added"


def test_report_says_it_beside_the_headline_and_the_baseline(home):
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    parent = _parent_and_worker(folder)
    _keep({D1: _codex_direct(D1, "2026-09-29T09:59:30+00:00", "2026-09-29T10:11:00+00:00", parent),
           A1: _attempt(A1, "2026-09-29T10:05:00+00:00", began="2026-09-29T09:59:30+00:00",
                        merged="2026-09-29T10:20:00+00:00", session=parent, name="codex")})
    lines = report.said(report.report())
    head = next(n for n, line in enumerate(lines) if " own cost of delegating per merged task" in line)
    beside = next(n for n, line in enumerate(lines) if line.startswith("Beside it, the Controller's own direct"))
    assert any(WORKER in line for line in lines[head:beside]), lines[head:beside + 2]
    assert WORKER in lines[beside + 1], lines[beside:beside + 2]
    assert not any("subagents' turns are counted in" in line for line in lines), lines


def test_a_claude_code_baseline_with_subagents_says_nothing_about_codex(home):
    session = _session(home, _turn("m1", "2026-09-29T10:55:00.000Z", output=20))
    _keep({D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session)})
    lines = report.said(report.report())
    beside = next(n for n, line in enumerate(lines) if line.startswith("Beside it, the Controller's own direct"))
    assert "Codex" not in "\n".join(lines[beside:beside + 2]), lines[beside:beside + 2]


# --- the console says the same where it says the same thing -----------------------------------------


def test_the_console_says_a_codex_worker_is_in_neither_figure():
    from test_console_page import _claude_tiles

    note = measure.CODEX_ALONE
    out = _claude_tiles(r"""
const r = copy(report);
r.claude_usage.reading = "whole window";
r.claude_usage.baseline.subagents = null;
r.claude_usage.baseline.notes = [%s];
got.codex = tiles(r).claude;
got.claude = tiles(report).claude;
""" % json.dumps(note))
    assert WORKER in out["codex"]["reading"], out["codex"]["reading"]
    # The baseline's own note is a caveat like the headline's: since 2026-10-09 it is one of the lines under
    # the headline's fold, whole, and no longer joined onto the line of its subagents' turns
    # (`tests/test_console_page.py`, "the baseline's notes are under the headline's fold").
    assert out["codex"]["baseline"]["notes"] == [note], out["codex"]["baseline"]
    assert out["codex"]["baseline"]["subagents"] is None, out["codex"]["baseline"]
    # A Claude Code baseline, whose notes are empty, is said as it was.
    assert out["claude"]["baseline"]["subagents"] == "Its subagents' turns are in it: 30,000 fresh tokens."
    assert out["claude"]["baseline"]["notes"] == []


# --- the review of track E (2026-10-05): what the words say must be true of a mixed reading too ------


def test_the_console_says_a_codex_worker_is_in_no_figure_on_a_mixed_reading_too():
    """On a mixed reading (one Claude Code session and one Codex session, both with merged tasks, the
    founder's own "your Controllers' own usage") `report` says it; the headline tile must too, off the
    split by Controller the documents already carry."""
    from test_console_page import _claude_tiles

    out = _claude_tiles(r"""
const r = copy(report);
r.claude_usage.reading = "turns";
r.claude_usage.headline.whose = "your Controllers'";
r.claude_usage.headline.approximate = true;
r.claude_usage.headline.by_controller = {
  "claude-code": {who: "Claude", tasks: 2, fresh_per_task: 45375, cache_read_per_task: 1300000},
  "codex": {who: "Codex", tasks: 1, fresh_per_task: 33000, cache_read_per_task: 1000000}};
got.mixed = tiles(r).claude;
""")
    said = json.dumps(out["mixed"])
    assert "Codex" in said, out["mixed"]  # the tile does name Codex: the split is there
    assert WORKER in said, ("a figure partly read from a Codex session does not say a worker Codex is in it "
                            "nowhere on the console, though `report` says it: " + said)
    assert out["mixed"]["reading"] == measure.CODEX_EACH, out["mixed"]["reading"]  # report's words, as they are


def test_another_codex_session_that_recorded_a_task_is_in_that_tasks_figure(home):
    """A second Codex session that drove and merged a task of its own IS read, for that task: the note
    on the first task must not say other Codex sessions' turns are in no figure, only not in this one."""
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    first = _parent_and_worker(folder)
    second = _rollout(folder / "rollout-2026-09-29T11-00-00-second.jsonl", "/p",
                      _usage("2026-09-29T11:00:00Z", 0), _usage("2026-09-29T11:05:00Z", 700))
    other = "20260929T110100-bbbbbb"
    _keep({A1: _attempt(A1, "2026-09-29T10:05:00+00:00", began="2026-09-29T09:59:30+00:00",
                        merged="2026-09-29T10:20:00+00:00", session=first, name="codex"),
           other: _attempt(other, "2026-09-29T11:01:00+00:00", began="2026-09-29T11:00:30+00:00",
                           merged="2026-09-29T11:10:00+00:00", session=second, name="codex")})
    usage = measure.claude_usage(report._all_records()[0])
    tasks = {task["run"]: task for task in usage["tasks"]}
    assert tasks[other]["fresh"] == 700, tasks[other]  # the second session IS read, for its own task
    said = " ".join(tasks[A1]["notes"])
    assert WORKER in said, said
    assert "are in no figure" not in said, (
        "the first task's note says other Codex sessions' turns are in no figure, while the second "
        f"session's 700 are in the second task's: {said}")
