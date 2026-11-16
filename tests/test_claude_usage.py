"""The Controller's own usage per merged task over a whole state home, and the baseline beside it (MEAS-7).

MEAS-7 as the founder reworded it on 2026-10-01: "The economics are shown as the Controller's own usage
per merged task, named by the Controller it was read from ... Beside it stands only something
measured and dated: the same figure over the Controller's own direct work on this machine (Q-17),
the subagents it used counted in, with how many tasks it rests on and the date of the latest. Where
the session is gone, the Controller is one whose turns cannot be read, or nothing was measured, the
figure is absent and says so; nothing is estimated in its place and nothing is netted ... An
abandoned task has no figure."

`measure.claude_usage` is what `report` reads. Everything here is SYNTHETIC: run records handed
straight to the function, and session files written under a temporary HOME, where a Controller
keeps them (`~/.claude/projects`, `~/.codex`). Nothing reads the real `~/.claude` or `~/.routemark`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import measure

A1, A2 = "20260929T100000-aaaaaa", "20260929T101500-aaaaab"
B1 = "20260929T100500-bbbbbb"
C1 = "20260929T104100-cccccc"
D1, D2 = "20260929T105000-dddddd", "20260929T104700-dddddf"
E1 = "20260929T090000-eeeeee"

SYNTHETIC_KEY = "sk-" + "z9Y8x7W6v5U4t3S2" * 2
OPUS = "claude-opus-5-5"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A HOME of the test's own, so `~/.claude/projects` and `~/.codex` are temporary folders."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    return tmp_path


def _turn(message_id, at, *, output=0, write=0, read=0, model=OPUS):
    return {"type": "assistant", "sessionId": "s-1", "timestamp": at,
            "message": {"id": message_id, "model": model, "content": [{"type": "text", "text": "ok"}],
                        "usage": {"input_tokens": 0, "output_tokens": output,
                                  "cache_creation_input_tokens": write, "cache_read_input_tokens": read}}}


def _session(home: Path, *turns, name="s-1.jsonl") -> Path:
    folder = home / ".claude" / "projects" / "-p"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": "2026-09-29T09:00:00.000Z",
              "message": {"role": "user", "content": "go"}}, *turns]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _cost(session, name="claude-code"):
    return {"controller": {"name": name, "session": str(session) if session is not None else None}}


def _attempt(run_id, started, *, began=None, after=None, merged=None, abandoned=None, session=None,
             name="claude-code", project="/p"):
    record = {"run": run_id, "project": project, "started": started,
              "contract": {"task": f"The task of {run_id}.", "scope": ["a/"], "acceptance": ["it works"]}}
    if began:
        record["task"] = {"began": began, "estimate_tokens": 1000}
    if after:
        record["after"] = after
    if merged:
        record["merge"] = {"at": merged, "commit": "0" * 40, "branch": "refs/heads/main"}
    if abandoned:
        record["abandoned"] = {"at": abandoned}
    if merged or abandoned:
        record["cost"] = _cost(session, name)
    return record


def _direct(run_id, began, ended, session):
    return {"run": run_id, "project": "/p", "started": began,
            "direct": {"controller": "claude-code", "began": began}, "ended": ended, "cost": _cost(session)}


def _one_session(home):
    """Two merged chains, one abandoned and one direct run, all in one Claude Code session."""
    session = _session(
        home,
        _turn("m1", "2026-09-29T10:10:00.000Z", output=100),  # A's and B's windows: split
        _turn("m2", "2026-09-29T10:35:00.000Z", output=30),   # B's alone
        _turn("m3", "2026-09-29T10:43:00.000Z", output=8),    # the abandoned task's alone
        _turn("m4", "2026-09-29T10:55:00.000Z", output=20, read=700),  # the direct run's
        _turn("m5", "2026-09-29T11:30:00.000Z", output=999),  # outside every window
    )
    records = {
        A1: _attempt(A1, "2026-09-29T10:00:00+00:00", began="2026-09-29T09:59:30+00:00"),
        A2: _attempt(A2, "2026-09-29T10:15:00+00:00", after=A1, merged="2026-09-29T10:30:00+00:00",
                     session=session),
        B1: _attempt(B1, "2026-09-29T10:05:00+00:00", began="2026-09-29T10:04:50+00:00",
                     merged="2026-09-29T10:40:00+00:00", session=session),
        C1: _attempt(C1, "2026-09-29T10:41:00+00:00", abandoned="2026-09-29T10:45:00+00:00", session=session),
        D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session),
    }
    return session, records


def test_two_merged_chains_and_a_direct_run_in_one_session(home):
    session, records = _one_session(home)
    usage = measure.claude_usage(records)
    assert usage["reading"] == "turns"
    # Newest merge first: B (10:40), then A (10:30). The abandoned task is not a task here.
    assert [task["run"] for task in usage["tasks"]] == [B1, A1]
    b, a = usage["tasks"]
    assert a["fresh"] == 50 and b["fresh"] == 50 + 30
    assert a["runs_count"] == 2 and b["runs_count"] == 1
    assert a["merged_at"] == "2026-09-29T10:30:00+00:00"
    assert a["controller"] == "claude-code" and a["session"] == str(session)
    assert a["project"] == "/p"
    headline = usage["headline"]
    assert headline["tasks"] == 2 and headline["absent"] == 0
    assert headline["fresh_per_task"] == (50 + 80) // 2
    assert headline["approximate"] is True  # m1 was split between A and B
    assert headline["by_model"] == {OPUS: {"fresh": 130, "cache_read": 0}}
    [d] = usage["direct"]
    assert d["run"] == D1 and d["fresh"] == 20 and d["ended_at"] == "2026-09-29T11:00:00+00:00"
    baseline = usage["baseline"]
    assert baseline["tasks"] == 1 and baseline["fresh_per_task"] == 20 and baseline["cache_read_per_task"] == 700
    assert baseline["latest"] == "2026-09-29T11:00:00+00:00"
    assert baseline["subagents"] == {"fresh": 0, "cache_read": 0}
    [entry] = usage["sessions"]
    assert entry["session"] == str(session) and entry["controller"] == "claude-code"
    assert entry["reading"] == "turns" and entry["tasks"] == 3
    # The abandoned task's turn was read into its own window, so it is in the windows' sum.
    assert entry["in_windows"]["fresh"] == 100 + 30 + 8 + 20
    assert entry["session_total"]["fresh"] == 100 + 30 + 8 + 20 + 999
    assert "abandoned" in " ".join(entry["notes"])


def test_a_chain_whose_session_is_gone_is_absent_and_counted(home):
    session, records = _one_session(home)
    records[E1] = _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00",
                           session=home / ".claude" / "projects" / "-p" / "gone.jsonl")
    usage = measure.claude_usage(records)
    assert usage["headline"]["tasks"] == 2 and usage["headline"]["absent"] == 1
    gone = next(task for task in usage["tasks"] if task["run"] == E1)
    assert gone["fresh"] is None
    assert "not on this machine" in " ".join(gone["notes"])
    assert "not on this machine" in " ".join(usage["notes"])


def test_a_chain_whose_records_carry_no_session_is_absent_and_says_so(home):
    """... when nothing can be found for it: no session is recorded against its project or a folder
    containing it, and none was being written at the moment its window opened (the session here was begun
    at 09:00, after this task's window). Otherwise one is found at report time (the next test). The run
    carries a mark (`--began`): one with neither mark was delegated by hand and gets no figure for that
    reason, not this one (the fix pass of the round of 2026-10-09)."""
    _, records = _one_session(home)
    records[E1] = _attempt(E1, "2026-09-29T08:00:00+00:00", began="2026-09-29T08:00:00+00:00",
                           merged="2026-09-29T08:10:00+00:00", project="/elsewhere")
    records[E1]["cost"] = {"controller": {"name": None, "session": None}}
    usage = measure.claude_usage(records)
    gone = next(task for task in usage["tasks"] if task["run"] == E1)
    assert gone["fresh"] is None and "no Controller session" in " ".join(gone["notes"])
    assert usage["headline"]["absent"] == 1


def test_a_chain_whose_records_carry_no_session_is_matched_at_report_time_when_its_project_has_one(home):
    """The round of 2026-10-09, track 1: the same finder a merge uses (by directory, then by time) runs at
    report time for a merged task whose record carries no session, and the row says how it was matched. The
    run carries a mark (`--began`); a run with neither mark is delegated by hand and is not looked for."""
    _, records = _one_session(home)
    records[E1] = _attempt(E1, "2026-09-29T10:33:00+00:00", began="2026-09-29T10:33:00+00:00",
                           merged="2026-09-29T10:36:00+00:00")
    records[E1]["cost"] = {"controller": {"name": None, "session": None}}
    usage = measure.claude_usage(records)
    found = next(task for task in usage["tasks"] if task["run"] == E1)
    assert found["fresh"] is not None and found["session"] and found["controller"] == "claude-code", found
    said = " ".join(found["notes"])
    assert "found at report time" in said and "no Controller session" not in said, said
    assert usage["headline"]["absent"] == 0


def test_a_session_path_that_is_a_link_is_not_opened(home):
    real = _session(home, _turn("m1", "2026-09-29T09:05:00.000Z", output=40), name="real.jsonl")
    link = real.parent / "link.jsonl"
    link.symlink_to(real)
    records = {E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00", session=link)}
    usage = measure.claude_usage(records)
    [task] = usage["tasks"]
    assert task["fresh"] is None
    assert "link" in " ".join(task["notes"])
    assert usage["sessions"][0]["reading"] is None


def test_a_session_path_outside_the_controllers_homes_is_not_opened(home):
    elsewhere = home / "elsewhere"
    elsewhere.mkdir()
    outside = elsewhere / "s-1.jsonl"
    outside.write_text(_session(home).read_text())
    records = {E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00",
                            session=outside)}
    usage = measure.claude_usage(records)
    [task] = usage["tasks"]
    assert task["fresh"] is None
    assert "not under" in " ".join(task["notes"])


def test_a_session_reached_through_a_folder_link_out_of_the_controllers_homes_is_not_opened(home):
    elsewhere = home / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "s-1.jsonl").write_text(_session(home).read_text())
    (home / ".claude" / "projects" / "-q").symlink_to(elsewhere)
    records = {E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00",
                            session=home / ".claude" / "projects" / "-q" / "s-1.jsonl")}
    [task] = measure.claude_usage(records)["tasks"]
    assert task["fresh"] is None and "outside" in " ".join(task["notes"])


def test_the_mean_per_task_is_whole_tokens(home):
    session = _session(home,
                       _turn("m1", "2026-09-29T10:20:00.000Z", output=50),
                       _turn("m2", "2026-09-29T10:50:00.000Z", output=51))
    records = {
        A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00", session=session),
        B1: _attempt(B1, "2026-09-29T10:45:00+00:00", merged="2026-09-29T11:00:00+00:00", session=session),
    }
    headline = measure.claude_usage(records)["headline"]
    assert headline["fresh_per_task"] == 51 and isinstance(headline["fresh_per_task"], int)  # 50.5, a half up
    assert headline["approximate"] is False


def test_latest_is_the_latest_ended_direct_run(home):
    session = _session(home,
                       _turn("m1", "2026-09-29T10:48:00.000Z", output=5),
                       _turn("m2", "2026-09-29T10:52:00.000Z", output=7))
    records = {
        D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session),
        D2: _direct(D2, "2026-09-29T10:47:00+00:00", "2026-09-29T10:49:00+00:00", session),
    }
    usage = measure.claude_usage(records)
    assert usage["baseline"]["latest"] == "2026-09-29T11:00:00+00:00"
    assert usage["baseline"]["tasks"] == 2
    assert [row["run"] for row in usage["direct"]] == [D1, D2]
    assert usage["headline"]["tasks"] == 0 and usage["headline"]["fresh_per_task"] is None


def test_with_no_direct_run_there_is_no_baseline_and_it_says_so(home):
    session = _session(home, _turn("m1", "2026-09-29T10:20:00.000Z", output=50))
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=session)}
    baseline = measure.claude_usage(records)["baseline"]
    assert baseline["tasks"] == 0 and baseline["fresh_per_task"] is None and baseline["latest"] is None
    assert baseline["notes"]


def test_a_codex_sessions_tasks_are_read_over_whole_windows(home):
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    folder.mkdir(parents=True)
    rollout = folder / "rollout-2026-09-29T10-00-00-x.jsonl"
    rollout.write_text("\n".join(json.dumps(line) for line in [
        {"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z", "payload": {"cwd": "/p"}},
        {"ordinal": 1, "type": "token_usage_record", "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 400, "output_tokens": 40,
                                                               "cached_input_tokens": 250}}},
    ]) + "\n")
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=rollout, name="codex"),
               D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", rollout)}
    records[D1]["cost"]["controller"]["name"] = "codex"
    usage = measure.claude_usage(records)
    assert usage["reading"] == "whole window"
    assert usage["sessions"][0]["reading"] == "whole window"
    assert usage["headline"]["approximate"] is True
    assert usage["headline"]["by_model"] is None
    [task] = usage["tasks"]
    # Fresh input is input less cached input (the founder, 2026-10-01): 400 - 250 + 40 output.
    assert task["fresh"] == 150 + 40 and task["cache_read"] == 250
    assert usage["baseline"]["subagents"] is None
    assert "Codex" in " ".join(usage["notes"])


def test_every_string_goes_through_the_remover(home):
    session, records = _one_session(home)
    records[B1]["project"] = f"/p/{SYNTHETIC_KEY}"
    usage = measure.claude_usage(records)
    assert SYNTHETIC_KEY not in json.dumps(usage)


def test_it_never_raises(home):
    for bad in (None, {"x": "not a record"}, {A1: {"merge": "not a fact", "cost": {"controller": 7}}}):
        usage = measure.claude_usage(bad)
        assert isinstance(usage, dict) and "headline" in usage and "baseline" in usage


def _a_rollout(folder: Path) -> Path:
    """A Codex rollout of one usage record at 10:20: 190 fresh tokens (400 input less 250 cached, 40 output)
    and 250 cache reads."""
    folder.mkdir(parents=True)
    rollout = folder / "rollout-2026-09-29T10-00-00-x.jsonl"
    rollout.write_text("\n".join(json.dumps(line) for line in [
        {"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z", "payload": {"cwd": "/p"}},
        {"ordinal": 1, "type": "token_usage_record", "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 400, "output_tokens": 40,
                                                               "cached_input_tokens": 250}}},
    ]) + "\n")
    return rollout


def test_a_codex_session_under_a_moved_codex_home_is_read(home, monkeypatch):
    # The recorder looks for Codex's sessions under CODEX_HOME when it is set
    # (`controller_usage._codex_home`), so the reading opens a session where the recorder found it.
    moved = home / "elsewhere" / "codex-home"
    monkeypatch.setenv("CODEX_HOME", str(moved))
    rollout = _a_rollout(moved / "sessions" / "2026" / "09" / "29")
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=rollout, name="codex")}
    usage = measure.claude_usage(records)
    [task] = usage["tasks"]
    assert task["fresh"] == 190 and task["cache_read"] == 250, task["notes"]
    assert usage["sessions"][0]["reading"] == "whole window"


def test_a_relative_codex_home_is_no_root_to_open_a_session_from(home, monkeypatch):
    # CODEX_HOME given as a relative path names a different folder from every working directory,
    # so it is dropped as a root: neither a session under it nor one reached through a link into it
    # is opened, even from the working directory where it would resolve to that folder.
    monkeypatch.chdir(home)
    monkeypatch.setenv("CODEX_HOME", "codex-rel")
    rollout = _a_rollout(home / "codex-rel" / "sessions" / "2026" / "09" / "29")
    (home / "codex-rel" / "s-1.jsonl").write_text(
        _session(home, _turn("m1", "2026-09-29T10:20:00.000Z", output=40)).read_text())
    (home / ".claude" / "projects" / "-q").symlink_to(home / "codex-rel")
    for session, said in ((rollout, "not under"),
                          (home / ".claude" / "projects" / "-q" / "s-1.jsonl", "outside")):
        records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                                session=session)}
        [task] = measure.claude_usage(records)["tasks"]
        assert task["fresh"] is None and said in " ".join(task["notes"]), task["notes"]


def test_a_codex_sessions_subagent_files_are_absent_not_zero(home):
    # A Codex session is not read turn by turn and has no subagent files here: that is absent, not 0.
    rollout = _a_rollout(home / ".codex" / "sessions" / "2026" / "09" / "29")
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=rollout, name="codex")}
    [entry] = measure.claude_usage(records)["sessions"]
    assert entry["reading"] == "whole window"
    assert entry["subagent_files"] is None


def test_a_session_never_opened_has_no_count_of_subagent_files(home):
    # Gone, a link, outside the Controller's homes: the session was never opened, so how many
    # subagent files it has was never looked at. That is absent, not 0.
    real = _session(home, _turn("m1", "2026-09-29T09:05:00.000Z", output=40), name="real.jsonl")
    link = real.parent / "link.jsonl"
    link.symlink_to(real)
    elsewhere = home / "elsewhere"
    elsewhere.mkdir()
    outside = elsewhere / "s-1.jsonl"
    outside.write_text(real.read_text())
    for session in (real.parent / "gone.jsonl", link, outside):
        records = {E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00",
                                session=session)}
        [entry] = measure.claude_usage(records)["sessions"]
        assert entry["reading"] is None and entry["notes"][0].startswith("Not read: ")
        assert entry["subagent_files"] is None, session.name


def test_a_claude_code_session_counts_its_subagent_files(home):
    session, records = _one_session(home)
    [entry] = measure.claude_usage(records)["sessions"]
    assert entry["subagent_files"] == 0


def test_an_unexpected_error_inside_still_hands_back_the_shape_with_a_redacted_note(home, monkeypatch):
    from routemark import report

    def broken(_records):
        raise RuntimeError(f"the reading broke near {SYNTHETIC_KEY}")

    monkeypatch.setattr(report, "_chains", broken)
    _, records = _one_session(home)
    usage = measure.claude_usage(records)
    assert isinstance(usage, dict) and "headline" in usage and "baseline" in usage
    assert usage["headline"]["tasks"] == 0 and usage["headline"]["fresh_per_task"] is None
    said = " ".join(usage["notes"])
    assert "could not be read" in said and "RuntimeError" in said
    assert SYNTHETIC_KEY not in json.dumps(usage)


def test_the_part_of_the_windows_that_belongs_to_abandoned_tasks_is_said(home):
    # A merged task A (10:00 to 10:30) and an abandoned task C (10:20 to 10:45). The turn at 10:25
    # is in both windows and names neither, so it is split: 5 and 5 fresh, 3 and 3 cache reads.
    # C has no figure, so its part of the windows is shown nowhere and must be said, so that the
    # tasks shown plus that part make the usage inside task windows.
    session = _session(
        home,
        _turn("m1", "2026-09-29T10:10:00.000Z", output=40, read=20),  # A's alone
        _turn("m2", "2026-09-29T10:25:00.000Z", output=10, read=6),   # A's and C's: split
        _turn("m3", "2026-09-29T10:40:00.000Z", output=8, read=4),    # C's alone
    )
    records = {
        A1: _attempt(A1, "2026-09-29T10:00:00+00:00", merged="2026-09-29T10:30:00+00:00", session=session),
        C1: _attempt(C1, "2026-09-29T10:20:00+00:00", abandoned="2026-09-29T10:45:00+00:00", session=session),
    }
    usage = measure.claude_usage(records)
    [a] = usage["tasks"]
    assert a["fresh"] == 45 and a["cache_read"] == 23
    [entry] = usage["sessions"]
    assert entry["in_windows"] == {"fresh": 58, "cache_read": 30}
    said = " ".join(entry["notes"])
    # 13 fresh tokens and 7 cache reads are the abandoned task's: 45 + 13 = 58 and 23 + 7 = 30.
    assert "13 fresh tokens and 7 cache reads" in said
    assert "shown in no figure" in said


def test_the_sentence_beside_the_delegates_figure_says_where_the_controllers_cost_is_shown():
    # What delegating cost the Controller is shown now, per task, as its own usage (MEAS-7): the
    # sentence said with the delegate's figure must not still call it "not shown". Since the sweep's
    # item 7 the figure is named by its Controller, so this sentence, said wherever the delegate's
    # figure is, names none.
    said = measure.MOVED_IS_APPROXIMATE
    assert "not shown" not in said
    # "either" until the founder's 6b A of 2026-10-07 took the estimate out from beside the figure.
    assert "Nothing is taken off it for what delegating cost the Controller" in said
    assert "estimate" not in said, "the estimate is on the record and said nowhere, not even as absent"
    assert "show per task as your Controller's own usage" in said
    assert "Claude" not in said
    assert said.endswith("never taken off this figure.")
