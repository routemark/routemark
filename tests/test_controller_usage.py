"""MEAS-2: the Controller's own usage, read from Claude Code's and Codex's own session records.

Every fixture here is a small synthetic JSONL file written into a temporary
directory -- never a real transcript. The shapes below (which keys sit where)
were confirmed by looking at the *structure* of real session files on this
machine, never their content.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from routemark import controller_usage

UTC = timezone.utc


def _write(path: Path, *objects: dict) -> Path:
    path.write_text("\n".join(json.dumps(o) for o in objects) + "\n")
    return path


def _claude_line(*, message_id="msg_1", block=0,
                  input_tokens=10, output_tokens=20, cache_read=0, cache_write=0,
                  timestamp="2026-01-01T00:00:00.000Z", session_id="sess-1", kind="assistant"):
    if kind != "assistant":
        return {"type": kind, "sessionId": session_id, "timestamp": timestamp}
    return {
        "type": "assistant",
        "sessionId": session_id,
        "timestamp": timestamp,
        "message": {
            "id": message_id,
            "apiBlockIndex": block,
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cache_read_input_tokens": cache_read,
                "cache_creation_input_tokens": cache_write,
            },
        },
    }


def _codex_meta(*, session_id="sess-1", cwd="/work", timestamp="2026-01-01T00:00:00.000Z"):
    return {"type": "session_meta", "timestamp": timestamp, "ordinal": 0,
            "payload": {"session_id": session_id, "cwd": cwd}}


def _codex_usage(*, thread_id="thread-1", turn_id="turn-1", input_tokens=10, output_tokens=20,
                  cache_read=0, cache_write=0, timestamp="2026-01-01T00:00:00.000Z", ordinal=2):
    return {
        "type": "token_usage_record",
        "timestamp": timestamp,
        "ordinal": ordinal,
        "payload": {
            "thread_id": thread_id,
            "turn_id": turn_id,
            "thread_token_usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cached_input_tokens": cache_read,
                "cache_write_input_tokens": cache_write,
            },
        },
    }


# --- claude_code() -----------------------------------------------------------


def test_a_missing_claude_code_file_is_incomplete(tmp_path):
    report = controller_usage.claude_code(tmp_path / "nope.jsonl")
    assert report["complete"] is False
    assert report["input"] == 0 and report["output"] == 0
    assert report["notes"]


def test_a_file_with_no_recognised_shape_is_incomplete(tmp_path):
    path = _write(tmp_path / "s.jsonl", {"hello": "world"}, {"another": 1})
    report = controller_usage.claude_code(path)
    assert report["complete"] is False
    assert any("does not look like" in n for n in report["notes"])


def test_one_message_counted_once_despite_repeated_content_block_lines(tmp_path):
    """A real transcript repeats the whole-message usage block once per content block,
    all under the same message.id. Counting every line would overstate the total."""
    path = _write(
        tmp_path / "s.jsonl",
        _claude_line(message_id="msg_1", block=0, input_tokens=10, output_tokens=20),
        _claude_line(message_id="msg_1", block=1, input_tokens=10, output_tokens=20),
        _claude_line(message_id="msg_1", block=2, input_tokens=10, output_tokens=20),
    )
    report = controller_usage.claude_code(path)
    assert report["complete"] is True
    assert report["input"] == 10
    assert report["output"] == 20


def test_two_distinct_messages_both_count(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _claude_line(message_id="msg_1", input_tokens=10, output_tokens=20),
        _claude_line(message_id="msg_2", input_tokens=5, output_tokens=7),
    )
    report = controller_usage.claude_code(path)
    assert report["input"] == 15
    assert report["output"] == 27


def test_cache_counters_are_read(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _claude_line(message_id="msg_1", cache_read=100, cache_write=200),
    )
    report = controller_usage.claude_code(path)
    assert report["cache_read"] == 100
    assert report["cache_write"] == 200


def test_a_window_keeps_only_entries_inside_it(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _claude_line(message_id="msg_1", timestamp="2026-01-01T00:00:00.000Z", input_tokens=1),
        _claude_line(message_id="msg_2", timestamp="2026-01-01T00:05:00.000Z", input_tokens=2),
        _claude_line(message_id="msg_3", timestamp="2026-01-01T00:10:00.000Z", input_tokens=4),
    )
    start = datetime(2026, 1, 1, 0, 4, tzinfo=UTC)
    end = datetime(2026, 1, 1, 0, 6, tzinfo=UTC)
    report = controller_usage.claude_code(path, start=start, end=end)
    assert report["input"] == 2


def test_window_boundaries_are_inclusive(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _claude_line(message_id="msg_1", timestamp="2026-01-01T00:05:00.000Z", input_tokens=2),
    )
    at = datetime(2026, 1, 1, 0, 5, tzinfo=UTC)
    report = controller_usage.claude_code(path, start=at, end=at)
    assert report["input"] == 2


def test_no_window_means_the_whole_file_counts(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _claude_line(message_id="msg_1", timestamp="2026-01-01T00:00:00.000Z", input_tokens=1),
        _claude_line(message_id="msg_2", timestamp="2099-01-01T00:00:00.000Z", input_tokens=2),
    )
    report = controller_usage.claude_code(path)
    assert report["input"] == 3


def test_an_assistant_entry_without_usage_is_noted_and_excluded(tmp_path):
    broken = {"type": "assistant", "sessionId": "s", "timestamp": "2026-01-01T00:00:00.000Z",
              "message": {"id": "msg_x", "model": "claude-sonnet-5"}}  # no "usage" key
    path = _write(
        tmp_path / "s.jsonl",
        broken,
        _claude_line(message_id="msg_1", input_tokens=10),
    )
    report = controller_usage.claude_code(path)
    assert report["complete"] is False
    assert report["input"] == 10  # the good entry still counts
    assert any("no usage" in n for n in report["notes"])


def test_an_entry_without_a_timestamp_is_included_when_there_is_no_window_but_still_noted(tmp_path):
    line = _claude_line(message_id="msg_1", input_tokens=10)
    del line["timestamp"]
    path = _write(tmp_path / "s.jsonl", line)
    report = controller_usage.claude_code(path)
    assert report["input"] == 10
    assert report["complete"] is False
    assert any("no timestamp" in n for n in report["notes"])


def test_an_entry_without_a_timestamp_is_excluded_when_a_window_is_given_never_guessed(tmp_path):
    line = _claude_line(message_id="msg_1", input_tokens=10)
    del line["timestamp"]
    path = _write(tmp_path / "s.jsonl", line)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = datetime(2026, 1, 2, tzinfo=UTC)
    report = controller_usage.claude_code(path, start=start, end=end)
    assert report["input"] == 0
    assert report["complete"] is False


def test_a_line_that_does_not_parse_as_json_is_skipped_and_noted(tmp_path):
    path = tmp_path / "s.jsonl"
    path.write_text(
        json.dumps(_claude_line(message_id="msg_1", input_tokens=10)) + "\n"
        + "{not json\n"
    )
    report = controller_usage.claude_code(path)
    assert report["input"] == 10
    assert report["complete"] is False
    assert any("did not parse" in n for n in report["notes"])


def test_a_naive_start_cannot_be_compared_and_is_never_guessed(tmp_path):
    """Session timestamps are timezone-aware. A naive start/end cannot be honestly
    compared against them, so the entry is excluded and noted -- never silently assumed."""
    path = _write(tmp_path / "s.jsonl", _claude_line(message_id="msg_1", input_tokens=10))
    naive_start = datetime(2026, 1, 1)
    report = controller_usage.claude_code(path, start=naive_start)
    assert report["input"] == 0
    assert report["complete"] is False


def test_never_raises_on_a_directory_instead_of_a_file(tmp_path):
    report = controller_usage.claude_code(tmp_path)
    assert report["complete"] is False


def test_a_recognised_file_with_no_usage_entries_at_all_is_incomplete_not_zero(tmp_path):
    """Metadata only, no assistant usage anywhere. Zero must not look like a
    measurement."""
    path = _write(tmp_path / "s.jsonl", _claude_line(kind="user"))
    report = controller_usage.claude_code(path)
    assert report["complete"] is False
    assert report["input"] == 0 and report["output"] == 0
    assert any("no usage entries were found" in n.lower() for n in report["notes"])


def test_a_malformed_counter_is_noted_and_makes_the_report_incomplete(tmp_path):
    line = _claude_line(message_id="msg_1", input_tokens=10)
    line["message"]["usage"]["output_tokens"] = "twenty"  # malformed: a string
    path = _write(tmp_path / "s.jsonl", line)
    report = controller_usage.claude_code(path)
    assert report["input"] == 10
    assert report["output"] == 0
    assert report["complete"] is False
    assert any("malformed" in n for n in report["notes"])


def test_an_absent_counter_is_zero_without_a_note(tmp_path):
    line = _claude_line(message_id="msg_1", input_tokens=10)
    del line["message"]["usage"]["output_tokens"]
    path = _write(tmp_path / "s.jsonl", line)
    report = controller_usage.claude_code(path)
    assert report["output"] == 0
    assert report["complete"] is True
    assert not any("malformed" in n for n in report["notes"])


# --- codex() -------------------------------------------------------------


def test_a_missing_codex_file_is_incomplete(tmp_path):
    report = controller_usage.codex(tmp_path / "nope.jsonl")
    assert report["complete"] is False
    assert report["notes"]


def test_a_codex_file_with_no_recognised_shape_is_incomplete(tmp_path):
    path = _write(tmp_path / "s.jsonl", {"hello": "world"})
    report = controller_usage.codex(path)
    assert report["complete"] is False
    assert any("does not look like" in n for n in report["notes"])


def test_cumulative_thread_totals_are_not_summed_across_records(tmp_path):
    """Codex's token_usage_record carries a *cumulative* running total per thread.
    Summing every record would double-count a turn's own progression."""
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(thread_id="t1", turn_id="a", input_tokens=100, output_tokens=10, ordinal=1,
                     timestamp="2026-01-01T00:00:00.000Z"),
        _codex_usage(thread_id="t1", turn_id="b", input_tokens=250, output_tokens=30, ordinal=2,
                     timestamp="2026-01-01T00:01:00.000Z"),
    )
    report = controller_usage.codex(path)
    assert report["input"] == 250  # the last cumulative total, not 100 + 250
    assert report["output"] == 30


def test_distinct_threads_are_summed(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(thread_id="t1", turn_id="a", input_tokens=100, output_tokens=10),
        _codex_usage(thread_id="t2", turn_id="b", input_tokens=50, output_tokens=5, ordinal=3),
    )
    report = controller_usage.codex(path)
    assert report["input"] == 150
    assert report["output"] == 15


def test_codex_cache_counters_are_read(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(input_tokens=100, cache_read=40, cache_write=5),  # a real rollout: cached inside input
    )
    report = controller_usage.codex(path)
    assert report["cache_read"] == 40
    assert report["cache_write"] == 5
    assert report["complete"] is True


def test_a_codex_sessions_fresh_input_is_its_input_less_its_cached_input(tmp_path):
    """The founder, 2026-10-01 (answer A): Codex's `input_tokens` includes `cached_input_tokens`
    (its `total_tokens` is input plus output exactly), so the fresh input is the difference. The
    cached part is reported once, beside the figure, never also inside it.
    """
    from routemark import measure

    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(input_tokens=1000, cache_read=900, output_tokens=50, cache_write=7),
    )
    report = controller_usage.codex(path)
    assert report["input"] == 100
    assert report["cache_read"] == 900
    assert sum(report[name] for name in measure.CHARGED) == 100 + 50 + 7
    assert report["complete"] is True
    assert report["notes"] == []


def test_a_codex_windows_fresh_input_is_the_difference_of_both_counters(tmp_path):
    """Across a window, the input and the cached input are each a running total: both are differenced."""
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(thread_id="t1", turn_id="a", input_tokens=100, cache_read=50, output_tokens=10,
                     ordinal=1, timestamp="2026-01-01T00:00:00.000Z"),
        _codex_usage(thread_id="t1", turn_id="b", input_tokens=400, cache_read=250, output_tokens=40,
                     ordinal=2, timestamp="2026-01-01T00:10:00.000Z"),
    )
    start = datetime(2026, 1, 1, 0, 5, tzinfo=UTC)
    report = controller_usage.codex(path, start=start)
    assert report["input"] == (400 - 250) - (100 - 50)
    assert report["cache_read"] == 250 - 50
    assert report["output"] == 30


def test_codex_cached_input_above_its_input_counts_the_input_as_read_and_says_so(tmp_path):
    """A malformed record: never a negative input. The input is counted as read, and it is said."""
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(input_tokens=100, cache_read=300, output_tokens=5),
    )
    report = controller_usage.codex(path)
    assert report["input"] == 100
    assert report["cache_read"] == 300
    assert report["complete"] is False
    assert any("more cached input than input" in n for n in report["notes"]), report["notes"]


def test_codex_window_keeps_only_entries_inside_it(tmp_path):
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(thread_id="t1", turn_id="a", input_tokens=100, ordinal=1,
                     timestamp="2026-01-01T00:00:00.000Z"),
        _codex_usage(thread_id="t1", turn_id="b", input_tokens=999, ordinal=2,
                     timestamp="2026-01-01T01:00:00.000Z"),
    )
    start = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    end = datetime(2026, 1, 1, 0, 30, tzinfo=UTC)
    report = controller_usage.codex(path, start=start, end=end)
    assert report["input"] == 100


def test_window_usage_subtracts_the_cumulative_total_from_before_the_window(tmp_path):
    """A thread's counter is a running total. 100 tokens were already spent before
    `start`; the record inside the window shows 250 cumulative. The window's own
    usage is 150, not the full 250."""
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(thread_id="t1", turn_id="a", input_tokens=100, output_tokens=10, ordinal=1,
                     timestamp="2026-01-01T00:00:00.000Z"),
        _codex_usage(thread_id="t1", turn_id="b", input_tokens=250, output_tokens=40, ordinal=2,
                     timestamp="2026-01-01T00:10:00.000Z"),
    )
    start = datetime(2026, 1, 1, 0, 5, tzinfo=UTC)
    end = datetime(2026, 1, 1, 0, 30, tzinfo=UTC)
    report = controller_usage.codex(path, start=start, end=end)
    assert report["input"] == 150
    assert report["output"] == 30


def test_a_counter_reset_is_never_reported_negative(tmp_path):
    """If the cumulative total inside the window is lower than the total before it,
    the counter was reset. Do not guess a negative window usage: count from the
    in-window value itself, note it, and mark the report incomplete."""
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(thread_id="t1", turn_id="a", input_tokens=500, output_tokens=50, ordinal=1,
                     timestamp="2026-01-01T00:00:00.000Z"),
        _codex_usage(thread_id="t1", turn_id="b", input_tokens=50, output_tokens=5, ordinal=2,
                     timestamp="2026-01-01T00:10:00.000Z"),
    )
    start = datetime(2026, 1, 1, 0, 5, tzinfo=UTC)
    end = datetime(2026, 1, 1, 0, 30, tzinfo=UTC)
    report = controller_usage.codex(path, start=start, end=end)
    assert report["input"] == 50
    assert report["output"] == 5
    assert report["complete"] is False
    assert any("reset" in n for n in report["notes"])


def test_codex_usage_entry_without_totals_is_noted_and_excluded(tmp_path):
    broken = {"type": "token_usage_record", "timestamp": "2026-01-01T00:00:00.000Z", "ordinal": 5,
              "payload": {"thread_id": "t1", "turn_id": "a"}}  # no thread_token_usage
    path = _write(tmp_path / "s.jsonl", _codex_meta(), broken,
                  _codex_usage(thread_id="t2", turn_id="b", input_tokens=10, ordinal=6))
    report = controller_usage.codex(path)
    assert report["complete"] is False
    assert report["input"] == 10
    assert any("no usage" in n for n in report["notes"])


def test_codex_never_raises_on_garbage(tmp_path):
    path = tmp_path / "s.jsonl"
    path.write_text("not json at all\n{\"partial\n")
    report = controller_usage.codex(path)
    assert report["complete"] is False
    assert report["input"] == 0


def test_a_recognised_codex_file_with_no_usage_entries_at_all_is_incomplete_not_zero(tmp_path):
    """Metadata only, no token_usage_record anywhere. Zero must not look like a
    measurement."""
    path = _write(tmp_path / "s.jsonl", _codex_meta())
    report = controller_usage.codex(path)
    assert report["complete"] is False
    assert report["input"] == 0 and report["output"] == 0
    assert any("no usage entries were found" in n.lower() for n in report["notes"])


def test_a_malformed_codex_counter_is_noted_and_makes_the_report_incomplete(tmp_path):
    broken = _codex_usage(thread_id="t1", turn_id="a")
    broken["payload"]["thread_token_usage"]["output_tokens"] = None  # malformed: null
    path = _write(tmp_path / "s.jsonl", _codex_meta(), broken)
    report = controller_usage.codex(path)
    assert report["output"] == 0
    assert report["complete"] is False
    assert any("malformed" in n for n in report["notes"])


def test_an_absent_codex_counter_is_zero_without_a_note(tmp_path):
    usage = _codex_usage(thread_id="t1", turn_id="a")
    del usage["payload"]["thread_token_usage"]["output_tokens"]
    path = _write(tmp_path / "s.jsonl", _codex_meta(), usage)
    report = controller_usage.codex(path)
    assert report["output"] == 0
    assert report["complete"] is True
    assert not any("malformed" in n for n in report["notes"])


# --- find_session() --------------------------------------------------------


def test_find_session_returns_none_when_nothing_is_there(tmp_path):
    assert controller_usage.find_session("claude-code", Path("/work/project"), home=tmp_path) is None
    assert controller_usage.find_session("codex", Path("/work/project"), home=tmp_path) is None


def test_find_session_unknown_controller_is_none(tmp_path):
    assert controller_usage.find_session("some-other-harness", Path("/work"), home=tmp_path) is None


def test_find_claude_code_session_picks_the_most_recently_modified_file(tmp_path):
    working_directory = Path("/Users/example/project")
    slug_dir = tmp_path / ".claude" / "projects" / "-Users-example-project"
    slug_dir.mkdir(parents=True)
    older = _write(slug_dir / "older.jsonl", _claude_line())
    newer = _write(slug_dir / "newer.jsonl", _claude_line())
    import os
    import time
    now = time.time()
    os.utime(older, (now - 100, now - 100))
    os.utime(newer, (now, now))
    found = controller_usage.find_session("claude-code", working_directory, home=tmp_path)
    assert found == newer


def test_find_claude_code_session_ignores_non_jsonl_and_subdirectories(tmp_path):
    working_directory = Path("/Users/example/project")
    slug_dir = tmp_path / ".claude" / "projects" / "-Users-example-project"
    slug_dir.mkdir(parents=True)
    (slug_dir / "memory").mkdir()
    (slug_dir / "memory" / "MEMORY.md").write_text("not a session")
    (slug_dir / "notes.txt").write_text("not a session either")
    only = _write(slug_dir / "the-session.jsonl", _claude_line())
    found = controller_usage.find_session("claude-code", working_directory, home=tmp_path)
    assert found == only


def test_find_claude_code_session_slug_replaces_slashes_and_dots(tmp_path):
    working_directory = Path("/Users/example/.claude/worktrees/thing")
    slug_dir = tmp_path / ".claude" / "projects" / "-Users-example--claude-worktrees-thing"
    slug_dir.mkdir(parents=True)
    only = _write(slug_dir / "s.jsonl", _claude_line())
    found = controller_usage.find_session("claude-code", working_directory, home=tmp_path)
    assert found == only


def test_find_codex_session_matches_on_recorded_cwd(tmp_path):
    day_dir = tmp_path / ".codex" / "sessions" / "2026" / "01" / "01"
    day_dir.mkdir(parents=True)
    other_day_dir = tmp_path / ".codex" / "sessions" / "2026" / "01" / "02"
    other_day_dir.mkdir(parents=True)
    _write(day_dir / "rollout-2026-01-01T00-00-00-a.jsonl", _codex_meta(cwd="/work/other-project"))
    wanted = _write(other_day_dir / "rollout-2026-01-02T00-00-00-b.jsonl", _codex_meta(cwd="/work/project"))
    found = controller_usage.find_session("codex", Path("/work/project"), home=tmp_path)
    assert found == wanted


def test_find_codex_session_picks_the_most_recent_matching_day(tmp_path):
    older_dir = tmp_path / ".codex" / "sessions" / "2026" / "01" / "01"
    older_dir.mkdir(parents=True)
    newer_dir = tmp_path / ".codex" / "sessions" / "2026" / "02" / "01"
    newer_dir.mkdir(parents=True)
    _write(older_dir / "rollout-2026-01-01T00-00-00-a.jsonl", _codex_meta(cwd="/work/project"))
    wanted = _write(newer_dir / "rollout-2026-02-01T00-00-00-b.jsonl", _codex_meta(cwd="/work/project"))
    found = controller_usage.find_session("codex", Path("/work/project"), home=tmp_path)
    assert found == wanted


def test_a_cumulative_total_that_ever_goes_down_is_a_reset_even_with_no_window(tmp_path):
    """100 then 5 with no window is not a complete measurement of 5."""
    path = _write(
        tmp_path / "s.jsonl",
        _codex_meta(),
        _codex_usage(thread_id="t1", turn_id="a", input_tokens=100, output_tokens=10, ordinal=1,
                     timestamp="2026-01-01T00:00:00.000Z"),
        _codex_usage(thread_id="t1", turn_id="b", input_tokens=5, output_tokens=1, ordinal=2,
                     timestamp="2026-01-01T00:10:00.000Z"),
    )
    report = controller_usage.codex(path)
    assert report["complete"] is False
    assert any("reset" in note for note in report["notes"])


def test_a_moved_codex_home_is_where_its_sessions_are_looked_for(tmp_path, monkeypatch):
    """CODEX_HOME moves Codex's whole home, so its rollouts move with it.

    `routemark skills install` already follows that variable. A lookup that did
    not would give no Controller figure at all for anyone who sets it, and
    absent would look like a machine with no Codex on it.
    """
    home = tmp_path / "user"
    moved = tmp_path / "elsewhere"
    day = moved / "sessions" / "2026" / "01" / "01"
    day.mkdir(parents=True)
    wanted = _write(day / "rollout-2026-01-01T00-00-00-a.jsonl",
                    _codex_meta(cwd="/work/project"))
    monkeypatch.setenv("CODEX_HOME", str(moved))
    assert controller_usage.find_session("codex", Path("/work/project"), home=home) == wanted


def test_without_codex_home_the_sessions_are_under_the_home(tmp_path, monkeypatch):
    home = tmp_path / "user"
    day = home / ".codex" / "sessions" / "2026" / "01" / "01"
    day.mkdir(parents=True)
    wanted = _write(day / "rollout-2026-01-01T00-00-00-a.jsonl",
                    _codex_meta(cwd="/work/project"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    assert controller_usage.find_session("codex", Path("/work/project"), home=home) == wanted


def test_find_claude_code_session_slug_replaces_spaces_and_tildes_too(tmp_path):
    """A project path with a space or a `~` in it still finds its Controller's session.

    Found by the founder's first real trial, 2026-09-22, on a project kept in
    iCloud Drive: `~/Library/Mobile Documents/com~apple~CloudDocs/...`. Claude
    Code had recorded the session, Routemark looked for a directory that does
    not exist, and the whole run therefore reported "no session record ... from
    any Controller Routemark can read" -- so no Controller figure, and no
    saving, on a run where everything else worked.

    The slug rule was read off 47 session directories across both of the
    founder's machines: every one of them is `[A-Za-z0-9-]+`, so Claude Code
    replaces every character outside that set, not only `/` and `.`. A path
    made of those characters alone slugs exactly as it did before.
    """
    working_directory = Path(
        "/Users/someone/Library/Mobile Documents/com~apple~CloudDocs/Routemark Trials/ledger")
    slug_dir = (tmp_path / ".claude" / "projects"
                / "-Users-someone-Library-Mobile-Documents-com-apple-CloudDocs-Routemark-Trials-ledger")
    slug_dir.mkdir(parents=True)
    # A real transcript carries the directory it was started in. Checked against 34 real
    # session files across both of the founder's machines before this was relied on.
    only = _write(slug_dir / "s.jsonl", {**_claude_line(), "cwd": str(working_directory)})
    found = controller_usage.find_session("claude-code", working_directory, home=tmp_path)
    assert found == only, "a project path with a space and a tilde found no session"


def test_find_claude_code_session_prefers_the_slug_and_never_reads_a_file_for_it(tmp_path, monkeypatch):
    """The fallback is a fallback: an ordinary path is still answered by the name alone.

    Scanning every project directory and opening a file in each is fine when the
    slug misses, and would be a waste on the common path -- a machine with years
    of history has hundreds of them. So the slug is tried first and, when it hits,
    nothing is read.
    """
    working_directory = Path("/Users/example/Production/thing")
    slug_dir = tmp_path / ".claude" / "projects" / "-Users-example-Production-thing"
    slug_dir.mkdir(parents=True)
    only = _write(slug_dir / "s.jsonl", _claude_line())  # no cwd: the fallback could not find it

    def refuse(*args, **kwargs):
        raise AssertionError("a session file was opened although the slug matched")

    monkeypatch.setattr(controller_usage, "_claude_code_session_cwd", refuse)
    assert controller_usage.find_session("claude-code", working_directory, home=tmp_path) == only
