"""A Codex session read turn by turn (ROU-191, track C of the loop round, 2026-10-21).

The founder's B of 2026-10-21: "what did delegating this task cost my Controller? That is the loop." MEAS-7
as reworded that day places the delegation by when a turn happened and what it did, never by what it said;
a Codex Controller's figure was absent from that placing until a reader of its turns existed.

What was measured on this Mac's real rollouts before a line of this was written (`docs/reviews/loop-2026-10-21/
REPORT-C.md`, read by line TYPE and KEYS only): every usage record carries a `turn_id`; `turn_token_usage` is
a running total WITHIN its turn, so its last value per turn sums to the thread total in all 78 rollouts, across
every one of the 28 compactions, and the differences between consecutive `thread_token_usage` records sum to
the same total in all 78. The reader rests on those differences, the mechanism `controller_usage.codex` already
reads a window by, and reads no `turn_token_usage` at all.

Everything here is a SYNTHETIC rollout written into pytest's own temporary directory, carrying made text:
nothing reads `~/.codex`, and nothing of a real rollout's content is in this file.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from routemark import controller_usage, measure, report, summary
from test_measure_by_task import A1, A2, B1, TASK_A, TASK_B, _contract, _task_a, _task_b

VERSION = "0.162.0"
MODEL = "a-codex-model"


def _meta(*, session_id="sess-parent", cwd="/p", at="2026-09-29T09:00:00.000Z", version=VERSION, parent=None):
    payload = {"id": session_id, "session_id": session_id, "cwd": cwd, "cli_version": version}
    if parent:
        payload["source"] = {"subagent": {"thread_spawn": {"parent_thread_id": parent}}}
    return {"type": "session_meta", "ordinal": 0, "timestamp": at, "payload": payload}


def _context(turn, at, model=MODEL):
    return {"type": "turn_context", "ordinal": 1, "timestamp": at, "payload": {"turn_id": turn, "model": model}}


def _usage(at, turn, *, input=0, cached=0, output=0, write=0, thread="t"):
    """A usage record: the thread's CUMULATIVE totals, as Codex writes them."""
    return {"type": "token_usage_record", "ordinal": 2, "timestamp": at,
            "payload": {"thread_id": thread, "turn_id": turn,
                        "thread_token_usage": {"input_tokens": input, "cached_input_tokens": cached,
                                               "output_tokens": output, "cache_write_input_tokens": write}}}


def _exec(at, call_id, text, name="exec"):
    return {"type": "response_item", "ordinal": 3, "timestamp": at,
            "payload": {"type": "custom_tool_call", "call_id": call_id, "name": name, "input": text,
                        "status": "completed"}}


def _function(at, call_id, name, arguments, namespace=None):
    payload = {"type": "function_call", "call_id": call_id, "name": name, "arguments": arguments}
    if namespace is not None:
        payload["namespace"] = namespace
    return {"type": "response_item", "ordinal": 3, "timestamp": at, "payload": payload}


def _written_through(at, call_id, path, text):
    """A contract written through an MCP tool: a `function_call` whose strings the placing already reads
    (`measure._wrote` reads what a tool Routemark reads was given; an MCP-shaped name is one). The one way a
    Codex turn is placed exactly since the founder's A of 2026-10-21: an `exec` cell places nothing."""
    return _function(at, call_id, "write_file", json.dumps({"path": path, "content": text}),
                     namespace="mcp__files")


def _output(at, call_id, kind="custom_tool_call_output"):
    return {"type": "response_item", "ordinal": 4, "timestamp": at,
            "payload": {"type": kind, "call_id": call_id, "output": "done"}}


def _reasoning(at, marker):
    return {"type": "response_item", "ordinal": 5, "timestamp": at,
            "payload": {"type": "reasoning", "encrypted_content": marker, "summary": []}}


def _rollout(path: Path, *lines) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _at(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


# --- the reader ------------------------------------------------------------------------------


def _two_turns(tmp_path) -> Path:
    """Two Codex turns, three model answers: the first turn's two answers, then the second turn's one."""
    return _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl",
        _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        # Answer 1: one shell call. Fresh input 100 - 40, output 10, no write.
        _exec("2026-09-29T10:00:05.000Z", "call-1", "ls /p"),
        _usage("2026-09-29T10:00:06.000Z", "turn-1", input=100, cached=40, output=10),
        _output("2026-09-29T10:00:07.000Z", "call-1"),
        # Answer 2: no tool call. Fresh input (250 - 100) - (100 - 40) = 90, output 25 - 10, write 7.
        _usage("2026-09-29T10:00:20.000Z", "turn-1", input=250, cached=100, output=25, write=7),
        _context("turn-2", "2026-09-29T10:05:00.000Z", model="another-model"),
        # Answer 3: two calls in one answer, the second never answered.
        _exec("2026-09-29T10:05:02.000Z", "call-2", "cat /p/a.py"),
        _exec("2026-09-29T10:05:03.000Z", "call-3", "git status"),
        _usage("2026-09-29T10:05:04.000Z", "turn-2", input=400, cached=220, output=31, write=7),
        _output("2026-09-29T10:05:09.000Z", "call-2"),
    )


def test_every_model_answer_is_one_turn_with_its_own_tokens_and_tool_calls(tmp_path):
    turns = controller_usage.codex_turns(_two_turns(tmp_path))
    assert turns is not None and len(turns) == 3
    first, second, third = turns
    assert first["at"] == _at("2026-09-29T10:00:06.000Z")
    # Fresh input is input less cached input, as `codex` reads a window (the founder, 2026-10-01).
    assert first["input"] == 60 and first["read"] == 40 and first["output"] == 10 and first["write"] == 0
    assert first["own"] == 70
    assert first["tools"] == [("exec", {"input": "ls /p"})]  # a cell, as the rollout names it (row 1)
    assert first["calls"] == ["call-1"]
    assert first["answered"] == [_at("2026-09-29T10:00:07.000Z")]
    assert first["model"] == MODEL and first["version"] == VERSION
    assert second["input"] == 90 and second["read"] == 60 and second["output"] == 15 and second["write"] == 7
    assert second["tools"] == [] and second["calls"] == [] and second["answered"] == []
    assert third["input"] == 30 and third["read"] == 120 and third["output"] == 6 and third["write"] == 0
    assert third["tools"] == [("exec", {"input": "cat /p/a.py"}), ("exec", {"input": "git status"})]
    assert third["calls"] == ["call-2", "call-3"]
    assert third["answered"] == [_at("2026-09-29T10:05:09.000Z"), None]
    assert third["model"] == "another-model"
    # The same keys `measure._assistant_turns` gives, so one placing reads both Controllers, the two
    # counter flags `codex`'s rules carry (row 3 of the fix pass), which a Claude Code turn has no need of,
    # and how many of the turn's cells handed their shell a command that could not be read as text (row 2 of
    # the ROU-194 sheet, the founder's yes of 2026-10-24).
    assert set(first) == {"at", "own", "write", "input", "output", "read", "tools", "calls", "answered",
                          "model", "version", "reset", "malformed", "unread", "called"}
    # When each call was made, a moment before its usage record (ROU-223, 2026-12-16).
    assert len(first["called"]) == 1 and first["called"][0] <= first["at"]
    assert all(turn["reset"] is False and turn["malformed"] == 0 and turn["unread"] == 0 for turn in turns)


def test_the_turns_add_up_to_what_codex_reads_over_the_whole_file(tmp_path):
    path = _two_turns(tmp_path)
    turns = controller_usage.codex_turns(path)
    whole = controller_usage.codex(path)
    assert sum(turn["input"] for turn in turns) == whole["input"]
    assert sum(turn["output"] for turn in turns) == whole["output"]
    assert sum(turn["read"] for turn in turns) == whole["cache_read"]
    assert sum(turn["write"] for turn in turns) == whole["cache_write"]


def test_a_rollout_whose_usage_records_carry_no_turn_id_gives_none(tmp_path):
    without = _rollout(tmp_path / "rollout-2026-09-29T10-00-00-a.jsonl", _meta(),
                       {"type": "token_usage_record", "ordinal": 2, "timestamp": "2026-09-29T10:00:06.000Z",
                        "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 10}}})
    assert controller_usage.codex_turns(without) is None
    # One record among several with no turn id: the turns cannot all be told apart, so none are.
    mixed = _rollout(tmp_path / "rollout-2026-09-29T10-00-00-b.jsonl", _meta(),
                     _usage("2026-09-29T10:00:06.000Z", "turn-1", input=10),
                     {"type": "token_usage_record", "ordinal": 2, "timestamp": "2026-09-29T10:00:08.000Z",
                      "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 20}}})
    assert controller_usage.codex_turns(mixed) is None
    # No usage record at all: nothing to tell apart.
    empty = _rollout(tmp_path / "rollout-2026-09-29T10-00-00-c.jsonl", _meta())
    assert controller_usage.codex_turns(empty) is None


def test_a_missing_file_a_foreign_file_and_a_link_give_none(tmp_path):
    assert controller_usage.codex_turns(tmp_path / "nothing.jsonl") is None
    foreign = tmp_path / "foreign.jsonl"
    foreign.write_text("not json\n{\"type\": \"assistant\"}\n")
    assert controller_usage.codex_turns(foreign) is None
    real = _two_turns(tmp_path)
    link = tmp_path / "link.jsonl"
    os.symlink(real, link)
    assert controller_usage.codex_turns(link) is None  # a path off a record is data: a link is not followed


def test_the_tool_mapping_is_by_name_in_one_place(tmp_path):
    # The names read off this Mac's real rollouts, by key: `exec` is the only custom tool met, and it is a
    # code cell, not the shell (every one of its 4,091 calls carries JavaScript). Since the founder's B of
    # 2026-10-24 (ROU-194) it maps to the shell: the command string each `exec_command` call in the cell hands
    # its shell is read as a shell command, and nothing else in the cell. A cell that hands its shell no
    # command string is handed back as the rollout names it, and places nothing. The one place a name is mapped.
    assert controller_usage.CODEX_TOOLS == {"exec": ("Bash", "command")}
    path = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        _exec("2026-09-29T10:00:01.000Z", "c1", "echo one"),
        _exec("2026-09-29T10:00:01.500Z", "c0", 'await tools.exec_command({cmd:"echo two"});'),
        _exec("2026-09-29T10:00:02.000Z", "c2", "some text", name="another_tool"),
        _function("2026-09-29T10:00:03.000Z", "c3", "js", json.dumps({"code": "1 + 1", "title": "t"}),
                  namespace="mcp__a_server"),
        _function("2026-09-29T10:00:04.000Z", "c4", "sleep", json.dumps({"duration_ms": 5}), namespace="clock"),
        _function("2026-09-29T10:00:05.000Z", "c5", "wait", "not json"),
        _function("2026-09-29T10:00:06.000Z", "c6", "spawn_agent", json.dumps(["a list"]), namespace="collaboration"),
        _usage("2026-09-29T10:00:07.000Z", "turn-1", input=10),
    )
    [turn] = controller_usage.codex_turns(path)
    assert turn["tools"] == [
        ("exec", {"input": "echo one"}),                    # no command string: as the rollout names it
        ("Bash", {"command": "echo two"}),                  # the command string the cell hands its shell
        ("another_tool", {"input": "some text"}),           # a name not in the table: as the rollout names it
        ("mcp__a_server__js", {"code": "1 + 1", "title": "t"}),  # the namespace keeps the MCP shape of the name
        ("clock__sleep", {"duration_ms": 5}),
        ("wait", {}),                                        # arguments that are not an object: nothing read
        ("collaboration__spawn_agent", {}),
    ]
    assert turn["calls"] == ["c1", "c0", "c2", "c3", "c4", "c5", "c6"]


def test_a_code_cells_text_is_read_only_for_its_command_strings(tmp_path):
    """The founder's B of 2026-10-24 (ROU-194), where his A of 2026-10-21 read nothing inside an `exec` cell:
    the command string each `exec_command` call hands its shell is read, and nothing else in the cell. A cell
    handed back as the rollout names it names no run and places nothing; one carrying a task's contract text
    writes no contract. The same contract through an MCP tool, which Routemark reads, does."""
    path = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        _exec("2026-09-29T10:00:01.000Z", "c1", f'const s = "routemark judge --run {A1}";\ntext(s);'),
        _exec("2026-09-29T10:00:02.000Z", "c2", f'await tools.exec_command({{cmd:"routemark judge --run {A2}"}});'),
        _usage("2026-09-29T10:00:03.000Z", "turn-1", input=10),
    )
    [turn] = controller_usage.codex_turns(path)
    assert measure._runs_named(turn["tools"]) == {A2}
    cell = ("exec", {"input": f"routemark judge --run {A1}"})
    assert measure._runs_named([cell]) == set()
    assert measure._what_a_turn_was_doing("exec", cell[1], tmp_path, str(tmp_path / "home")) is None
    pieces = measure._the_contract(_task_a()[0][1]["contract"])
    assert not measure._wrote({"tools": [("exec", {"input": _contract(TASK_A)})]}, pieces)
    assert measure._wrote({"tools": [("mcp__files__write_file", {"path": "/x", "content": _contract(TASK_A)})]},
                          pieces)


def test_a_function_calls_answer_is_found_by_its_call_id_too(tmp_path):
    path = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        _function("2026-09-29T10:00:03.000Z", "f1", "sleep", json.dumps({"duration_ms": 5}), namespace="clock"),
        _usage("2026-09-29T10:00:04.000Z", "turn-1", input=10),
        _output("2026-09-29T10:00:09.000Z", "f1", kind="function_call_output"),
    )
    [turn] = controller_usage.codex_turns(path)
    assert turn["answered"] == [_at("2026-09-29T10:00:09.000Z")]


def test_the_turns_are_kept_while_the_rollout_stands_as_it_was(tmp_path, monkeypatch):
    monkeypatch.setattr(controller_usage, "_SETTLED", 0.0)  # a file written this second is kept, for the test
    path = _two_turns(tmp_path)
    once = controller_usage.codex_turns(path)
    assert controller_usage.codex_turns(path) is once
    _rollout(path, _meta(), _context("turn-9", "2026-09-29T11:00:00.000Z"),
             _usage("2026-09-29T11:00:06.000Z", "turn-9", input=5))
    again = controller_usage.codex_turns(path)
    assert again is not once and len(again) == 1


def test_a_reasoning_items_content_is_never_read(tmp_path):
    marker = "MARKER-THAT-MUST-NOT-APPEAR-7f3a"
    path = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        _reasoning("2026-09-29T10:00:01.000Z", marker),
        _exec("2026-09-29T10:00:02.000Z", "c1", "echo one"),
        _usage("2026-09-29T10:00:03.000Z", "turn-1", input=10),
    )
    turns = controller_usage.codex_turns(path)
    assert turns and marker not in json.dumps(turns, default=str)


def test_a_model_name_is_taken_only_as_a_plain_name(tmp_path):
    path = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z", model="a model with spaces and a secret"),
        _usage("2026-09-29T10:00:03.000Z", "turn-1", input=10),
        _context("turn-2", "2026-09-29T10:01:00.000Z", model=7),
        _usage("2026-09-29T10:01:03.000Z", "turn-2", input=20),
    )
    first, second = controller_usage.codex_turns(path)
    assert first["model"] is None and second["model"] is None


def _a_reset(tmp_path) -> Path:
    """One thread whose cumulative counters fall between its two records: a reset, as `codex` reads one."""
    return _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        _usage("2026-09-29T10:00:03.000Z", "turn-1", input=100, cached=10, output=50),
        _usage("2026-09-29T10:00:08.000Z", "turn-1", input=30, cached=5, output=4),  # a reset
    )


# --- row 3 of the fix pass (2026-10-21): the turn reader mirrors `codex`'s counter rules ---------


def test_a_counter_that_went_down_is_counted_from_the_records_own_value_and_said(tmp_path):
    first, second = controller_usage.codex_turns(_a_reset(tmp_path))
    assert (first["input"], first["output"]) == (90, 50)
    assert (second["input"], second["read"], second["output"]) == (25, 5, 4)
    assert first["reset"] is False and second["reset"] is True  # the reading says a reset happened


def test_a_reset_inside_a_tasks_window_is_said_in_the_tasks_notes_as_codex_phrases_it(tmp_path):
    rollout = _rollout(
        tmp_path / "rollout-2026-09-29T09-50-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T09:57:00.000Z"),
        _written_through("2026-09-29T09:58:00.000Z", "c1", "/private/tmp/x/task-a.toml", _contract(TASK_A)),
        _usage("2026-09-29T09:58:01.000Z", "turn-1", input=100, output=400),
        _usage("2026-09-29T10:10:01.000Z", "turn-1", input=30, output=4),  # a reset, inside A's window
    )
    read = measure.by_task(rollout, [_task_a()])
    [a] = read["tasks"]
    assert a["fresh"] == (100 + 400) + (30 + 4)
    assert "1 turn had a counter reset inside the window; counted from the in-window value instead of " \
           "guessing." in a["notes"]


def test_a_malformed_counter_is_counted_as_0_and_said(tmp_path):
    broken = _usage("2026-09-29T10:00:08.000Z", "turn-1", input=110, output=50)
    broken["payload"]["thread_token_usage"]["output_tokens"] = "bad"  # malformed: a string
    path = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        _usage("2026-09-29T10:00:03.000Z", "turn-1", input=100, output=50),
        broken,
    )
    first, second = controller_usage.codex_turns(path)
    assert first["malformed"] == 0
    assert second["input"] == 10 and second["output"] == 0 and second["malformed"] == 1
    # Carried to the task's notes as `codex` phrases it.
    rollout = _rollout(
        tmp_path / "rollout-2026-09-29T09-50-00-y.jsonl", _meta(),
        _context("turn-1", "2026-09-29T09:57:00.000Z"),
        _written_through("2026-09-29T09:58:00.000Z", "c1", "/private/tmp/x/task-a.toml", _contract(TASK_A)),
        _usage("2026-09-29T09:58:01.000Z", "turn-1", input=100, output=400),
        dict(broken, timestamp="2026-09-29T10:10:01.000Z"),
    )
    [a] = measure.by_task(rollout, [_task_a()])["tasks"]
    assert "1 counter were malformed and treated as 0." in a["notes"]


def test_a_negative_value_never_reaches_a_turn(tmp_path):
    path = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T10:00:00.000Z"),
        _usage("2026-09-29T10:00:03.000Z", "turn-1", input=-5, output=50),   # a first value below 0
        _usage("2026-09-29T10:00:08.000Z", "turn-1", input=100, output=-7),  # a later one
    )
    first, second = controller_usage.codex_turns(path)
    assert (first["input"], first["output"], first["malformed"]) == (0, 50, 1)
    assert (second["input"], second["output"], second["malformed"]) == (100, 0, 1)
    for turn in (first, second):
        assert all(turn[field] >= 0 for field in ("input", "output", "read", "write", "own"))


def test_the_turns_agree_with_codex_over_a_window_holding_a_reset_and_both_say_it(tmp_path):
    """`codex`'s reset rule is written for a window: a counter below its value at the window's start is
    counted from its in-window value. The turn that fell is counted from its own value, the same figure.
    Over the WHOLE file the two differ by design: `codex` counts a thread from its last value alone (25, 4,
    5 here), the turn reader every record, the one before the reset too (its 90, 50, 10 were spent)."""
    path = _a_reset(tmp_path)
    start, end = _at("2026-09-29T10:00:05.000Z"), _at("2026-09-29T10:00:10.000Z")
    whole = controller_usage.codex(path, start, end)
    inside = [turn for turn in controller_usage.codex_turns(path) if start <= turn["at"] <= end]
    assert len(inside) == 1
    assert sum(turn["input"] for turn in inside) == whole["input"] == 25
    assert sum(turn["output"] for turn in inside) == whole["output"] == 4
    assert sum(turn["read"] for turn in inside) == whole["cache_read"] == 5
    assert any("reset" in note for note in whole["notes"]) and all(turn["reset"] for turn in inside)


# --- the placing: `by_task` charges Codex turns by the same rules as Claude Code's ----------------


def _codex_session_of_two_tasks(tmp_path) -> Path:
    """The two overlapping tasks of `test_measure_by_task`, driven from a Codex session."""
    return _rollout(
        tmp_path / "rollout-2026-09-29T09-50-00-x.jsonl", _meta(),
        _context("turn-1", "2026-09-29T09:57:00.000Z"),
        # Wrote A's contract whole through an MCP tool, before A's --began: A's window opens here, and it
        # is A's exactly.
        _written_through("2026-09-29T09:58:00.000Z", "c1", "/private/tmp/x/task-a.toml", _contract(TASK_A)),
        _usage("2026-09-29T09:58:01.000Z", "turn-1", input=1400, cached=1000, output=400, write=100),
        _output("2026-09-29T09:58:02.000Z", "c1", kind="function_call_output"),
        # A delegate command in a cell's text that calls no `exec_command`: no command string, nothing read
        # (the founder's B of 2026-10-24), so this turn is not the one that made A1; only A's window holds
        # it, so it is A's alone.
        _exec("2026-09-29T09:59:58.000Z", "c2", "routemark delegate --project /p --task /private/tmp/x/task-a.toml"),
        _usage("2026-09-29T09:59:59.000Z", "turn-1", input=2500, cached=2060, output=450, write=110),
        _output("2026-09-29T10:00:03.000Z", "c2"),
        _context("turn-2", "2026-09-29T10:03:00.000Z"),
        # B's contract, through an MCP tool: B's exactly, though inside A's window too.
        _written_through("2026-09-29T10:03:00.000Z", "c3", "/private/tmp/x/task-b.toml", _contract(TASK_B)),
        _usage("2026-09-29T10:03:01.000Z", "turn-2", input=3700, cached=3260, output=750, write=170),
        _output("2026-09-29T10:03:02.000Z", "c3", kind="function_call_output"),
        # A1 named in a cell's text that calls no `exec_command`, inside both windows: no run named: split.
        _exec("2026-09-29T10:12:00.000Z", "c4", f"routemark judge --run {A1}"),
        _usage("2026-09-29T10:12:01.000Z", "turn-2", input=5100, cached=4660, output=840, write=170),
        _output("2026-09-29T10:12:02.000Z", "c4"),
        # Names nothing, inside both windows: split.
        _exec("2026-09-29T10:20:00.000Z", "c5", "git log --oneline"),
        _usage("2026-09-29T10:20:01.000Z", "turn-2", input=6601, cached=6160, output=941, write=170),
        _output("2026-09-29T10:20:02.000Z", "c5"),
        # Names nothing, inside B's window only (A merged at 10:30): B's, whole.
        _usage("2026-09-29T10:35:01.000Z", "turn-2", input=8201, cached=7760, output=981, write=170),
        # Outside every window.
        _usage("2026-09-29T11:00:01.000Z", "turn-2", input=108201, cached=7760, output=99981, write=170),
    )


def test_a_codex_session_with_turn_ids_is_read_turn_by_turn_and_placed_by_the_same_rules(tmp_path):
    read = measure.by_task(_codex_session_of_two_tasks(tmp_path), [_task_a(), _task_b()])
    assert read["reading"] == "turns", read["notes"]
    a, b = read["tasks"]
    assert a["window"]["opened"] == "contract" and a["window"]["from"] == "2026-09-29T09:58:01+00:00"
    assert b["window"]["opened"] == "contract"
    # A, exactly: the contract turn (400 fresh input, 400 output, its 100 write) and the write of the turn
    # after it (10: it goes where the turn before it went). Exact only through a `function_call` the rules
    # already read (the contract through an MCP tool); the `exec` cells here hand their shell no command
    # string, and place nothing.
    assert a["exact"]["fresh"] == (400 + 400 + 100) + 10
    # A, alone: the delegate cell's turn (40 + 50), which only A's window held, and the write of B's
    # contract turn (60: it goes where the turn before it went, that alone turn).
    assert a["alone"]["fresh"] == (40 + 50) + 60
    # B, exactly: its contract turn's own 0 + 300; that turn's write is A's, as above.
    assert b["exact"]["fresh"] == 300
    # The judge cell's turn (0 + 90) and the git log turn (1 + 101), inside both windows and naming
    # nothing Routemark reads: split.
    assert a["shared"]["fresh"] + b["shared"]["fresh"] == (0 + 90) + (1 + 101)
    assert b["alone"]["fresh"] == 0 + 40
    assert a["fresh"] < 99999 and b["fresh"] < 99999
    assert a["by_model"] and set(a["by_model"]) == {MODEL}
    assert a["controller_versions"] == [VERSION] and b["controller_versions"] == [VERSION]
    assert a["subagents"] == {"fresh": 0, "cache_read": 0}
    assert read["subagent_files"] == {"read": 0, "not_read": 0}
    assert read["session"]["fresh"] == read["in_windows"]["fresh"] + (100000 + 99000)
    said = " ".join(read["notes"] + a["notes"])
    assert measure.CODEX_ALONE in said
    assert "not read one by one" not in said and "not split" not in said
    # Row 1 of the ROU-194 sheet (the founder's yes of 2026-10-24), in the task's notes and in the session
    # note: how a cell is read, and the direction of its error.
    assert measure.CODEX_CELL == (
        "This Controller runs its commands inside a code cell. Routemark reads the command string each cell "
        "hands its shell, itself or through a function the session stored earlier, and nothing else in the cell, "
        "so a turn is placed by that command as a shell turn is. A command written inside a quoted block of that "
        "string, or in a part of the cell that did not run, is read as run: where that happens, the cost of "
        "delegating reads high. A command built from a variable is not read: where that happens, it reads low.")
    assert measure.CODEX_CELL in a["notes"] and measure.CODEX_CELL in b["notes"]
    assert any(measure.CODEX_CELL in note for note in read["notes"])
    # No cell here hands its shell a command string, so the command that started each attempt was not found:
    # no cost of delegating is given (ROU-223, 2026-12-16; until then it was 0), and the summary sends none.
    # A Codex task whose starts were found keeps its count: `test_codex_stored_helpers.py`.
    for task, attempts in ((a, 2), (b, 1)):
        assert task["loop"] is None and task["remainder"] is None, task
        assert task["rebuilt"] is None and task["study"] == 0, task
        sent = summary._controller_usage(task)
        assert sent["loop"] is None and sent["remainder"] is None and sent["rebuilt"] is None, sent
        assert sent["fresh"] == task["fresh"] and sent["fresh"] is not None
        assert measure.START_NOT_FOUND.format(attempts, attempts) in task["notes"], task["notes"]


def test_a_codex_session_whose_turns_cannot_be_told_apart_is_read_over_the_whole_window_and_says_why(tmp_path):
    rollout = _rollout(
        tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl", _meta(),
        {"type": "token_usage_record", "ordinal": 1, "timestamp": "2026-09-29T09:58:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 100, "output_tokens": 10,
                                                               "cached_input_tokens": 50}}},
        {"type": "token_usage_record", "ordinal": 2, "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 400, "output_tokens": 40,
                                                               "cached_input_tokens": 250}}})
    read = measure.by_task(rollout, [_task_a()])
    assert read["reading"] == "whole window"
    [a] = read["tasks"]
    assert a["fresh"] == 130 and a["window"]["opened"] == "began"
    assert "cannot be told apart" in a["window"]["why"]
    assert "cannot be told apart" in " ".join(read["notes"])
    assert "not read one by one" not in a["window"]["why"] + " ".join(read["notes"] + a["notes"])


def _parent_with_workers(home: Path):
    """A parent rollout under `~/.codex`, one worker spawned inside A's window and one before it."""
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    parent = _rollout(
        folder / "rollout-2026-09-29T09-50-00-parent.jsonl", _meta(session_id="sess-parent"),
        _context("turn-1", "2026-09-29T09:57:00.000Z"),
        _written_through("2026-09-29T09:58:00.000Z", "c1", "/private/tmp/x/task-a.toml", _contract(TASK_A)),
        _usage("2026-09-29T09:58:01.000Z", "turn-1", input=100, output=400),
        _usage("2026-09-29T10:10:01.000Z", "turn-1", input=100, output=440),
    )
    # Spawned at 10:02, after A's window opened at 09:58:01: A's own work, placed by A's window.
    _rollout(folder / "rollout-2026-09-29T10-02-00-worker.jsonl",
             _meta(session_id="sess-worker", at="2026-09-29T10:02:00.000Z", parent="sess-parent"),
             _context("w-1", "2026-09-29T10:02:00.000Z"),
             _usage("2026-09-29T10:05:01.000Z", "w-1", input=100, cached=20, output=30, write=5, thread="w"),
             _usage("2026-09-29T10:50:01.000Z", "w-1", input=100, cached=20, output=9030, write=5, thread="w"))
    # Spawned at 09:30, before A's window opened: may be a Controller of its own, not read for A.
    _rollout(folder / "rollout-2026-09-29T09-30-00-earlier.jsonl",
             _meta(session_id="sess-earlier", at="2026-09-29T09:30:00.000Z", parent="sess-parent"),
             _context("e-1", "2026-09-29T09:30:00.000Z"),
             _usage("2026-09-29T10:06:01.000Z", "e-1", input=100, output=7000, thread="e"))
    return parent


def test_a_worker_spawned_after_the_window_opened_is_placed_by_the_parents_windows(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    parent = _parent_with_workers(tmp_path)
    read = measure.by_task(parent, [_task_a()])
    assert read["reading"] == "turns", read["notes"]
    [a] = read["tasks"]
    # The parent's two turns (100 + 400, 40) and the worker's first (80 + 30 + 5); the worker's second is
    # outside A's window (A merged at 10:30), and the earlier worker is not read for A at all.
    assert a["subagents"] == {"fresh": 115, "cache_read": 20}
    assert a["fresh"] == 500 + 40 + 115
    assert read["subagent_files"] == {"read": 2, "not_read": 0}
    said = " ".join(read["notes"])
    assert "worker session" in said and "spawned from it" in said
    assert "before" in said and "Controller of its own" in said


def test_a_worker_rollout_that_cannot_be_read_turn_by_turn_is_read_over_the_whole_window_and_said(
        tmp_path, monkeypatch):
    """Row 2 of the fix pass (2026-10-21): a worker whose usage records carry no turn id is read as
    `codex_with_workers` reads a worker, over the task's whole window, charged alone and said; never
    dropped. Before the fix pass this test planted the 5,000 tokens and expected them in no figure."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    parent = _parent_with_workers(tmp_path)
    folder = parent.parent
    _rollout(folder / "rollout-2026-09-29T10-03-00-mute.jsonl",
             _meta(session_id="sess-mute", at="2026-09-29T10:03:00.000Z", parent="sess-parent"),
             {"type": "token_usage_record", "ordinal": 2, "timestamp": "2026-09-29T10:04:00.000Z",
              "payload": {"thread_id": "m", "thread_token_usage": {"input_tokens": 5000}}},
             {"type": "token_usage_record", "ordinal": 2, "timestamp": "2026-09-29T10:50:00.000Z",
              "payload": {"thread_id": "m", "thread_token_usage": {"input_tokens": 9000}}})  # after A merged
    read = measure.by_task(parent, [_task_a()])
    [a] = read["tasks"]
    assert read["subagent_files"] == {"read": 3, "not_read": 0}
    assert a["fresh"] == 500 + 40 + 115 + 5000  # the worker's whole-window difference, 5,000, is in the figure
    assert a["subagents"] == {"fresh": 115 + 5000, "cache_read": 20}
    assert a["alone"]["fresh"] == 40 + 115 + 5000
    # The whole session: the parent, the worker read turn by turn, the earlier one (read, not placed) and
    # the whole of the mute worker, as `codex` reads it with no window.
    assert read["session"]["fresh"] == (500 + 40) + (115 + 9000) + 7100 + 9000
    said = " ".join(read["notes"])
    assert "read over the whole window" in said and "in no figure" not in said
    assert any("5000 fresh tokens" in note and "whole window" in note for note in a["notes"])


def test_a_worker_read_whole_under_two_windows_is_charged_once_and_shared(tmp_path, monkeypatch):
    """Row 2 of the joined fix pass (2026-10-21), Codex's probe: a worker whose turns cannot be told apart,
    spawned after two overlapping windows opened, is charged ONCE over the union of those windows and shared
    between the two tasks, as the turn loop charges a shared turn. So `in_windows` counts it once, the session
    reconciles ("fell outside every window" is never negative), and both tasks say that share is approximate.
    Before the fix it was charged whole to each window as alone: counted twice, and the session note said
    -5000 fell outside every window."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    folder = tmp_path / ".codex" / "sessions" / "2026" / "09" / "29"
    parent = _rollout(
        folder / "rollout-2026-09-29T09-50-00-parent.jsonl", _meta(session_id="sess-parent"),
        _context("turn-1", "2026-09-29T09:57:00.000Z"),
        _written_through("2026-09-29T09:58:00.000Z", "c1", "/private/tmp/x/task-a.toml", _contract(TASK_A)),
        _usage("2026-09-29T09:58:01.000Z", "turn-1", input=100, output=400),
        _written_through("2026-09-29T10:03:00.000Z", "c2", "/private/tmp/x/task-b.toml", _contract(TASK_B)),
        _usage("2026-09-29T10:03:01.000Z", "turn-1", input=100, output=700),
    )
    # Spawned at 10:04, after both windows opened (A's at 09:58:01, B's at 10:03:01): 5,000 by 10:20, inside
    # both windows, and 4,000 more by 10:35, after A closed (10:30) and before B did (10:40).
    _rollout(folder / "rollout-2026-09-29T10-04-00-mute.jsonl",
             _meta(session_id="sess-mute", at="2026-09-29T10:04:00.000Z", parent="sess-parent"),
             {"type": "token_usage_record", "ordinal": 2, "timestamp": "2026-09-29T10:20:00.000Z",
              "payload": {"thread_id": "m", "thread_token_usage": {"input_tokens": 5000}}},
             {"type": "token_usage_record", "ordinal": 2, "timestamp": "2026-09-29T10:35:00.000Z",
              "payload": {"thread_id": "m", "thread_token_usage": {"input_tokens": 9000}}})
    read = measure.by_task(parent, [_task_a(), _task_b()])
    a, b = read["tasks"]
    assert read["subagent_files"] == {"read": 1, "not_read": 0}
    # The worker over the union of the two windows (09:58:01 to 10:40): 9,000, charged once, 4,500 to each,
    # as a shared turn is; the parent's two turns are A's and B's contracts, exact.
    assert a["subagents"]["fresh"] + b["subagents"]["fresh"] == 9000
    assert a["shared"]["fresh"] == 4500 and b["shared"]["fresh"] == 4500
    assert a["exact"]["fresh"] == 500 and b["exact"]["fresh"] == 300
    assert report._approximate(a) and report._approximate(b)
    # The session: the parent's two turns and the whole of the worker; the windows hold all of it, once.
    assert read["session"]["fresh"] == 800 + 9000
    assert read["in_windows"]["fresh"] == 800 + 9000
    outside = read["session"]["fresh"] - read["in_windows"]["fresh"]
    assert outside >= 0
    assert f"{outside} fresh tokens of this session fell outside every window." in " ".join(read["notes"])
    for task in (a, b):
        assert any("4500 fresh tokens" in note and "whole window" in note and "shared" in note
                   for note in task["notes"]), task["notes"]
        assert any("approximate" in note for note in task["notes"]), task["notes"]
