"""A Codex Desktop Controller's cost of delegating, read from the `cmd` string of each `exec_command` call in its
cells (MEAS-7; ROU-194).

The founder's decisions, in his words. His B of 2026-10-24: "ROU-194: B, reading only the cmd literal of
exec_command. Record it; the build is a round of its own with a test per shape and the words on a sheet first."
And of 2026-10-25, on the review's triage: "ROU-194: yes. Fix findings 1 and 3 and add the guarantee test with its
mutation row now, in the same worktree, RED first; park 2 and 4 in the parking lot with their triage. Commit nothing
until I see the diff. Then put ROU-198 to me."

Held here: a cell's double-quoted `cmd` string is read as the shell command it hands its shell, so the turn is
placed as delegating and names its run, as a shell turn running the same command is. The ordinary shapes (the other
literals, escapes, what is never read, the regex literal, the count) are `tests/test_codex_cell_reading.py`.

The rollout is SYNTHETIC, written into pytest's own temporary directory: one cell of made JavaScript carrying a
made run id. Nothing reads `~/.codex`, and nothing of a real rollout's content is in this file.

Written with its module, in `tests/guarantees/` until the founder accepts it. The mechanism is taken out by a row of
`tests/support/guarantee_mutations.py` and watched to fail on its own assertion.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from routemark import controller_usage, measure

RUN = "20260929T100000-aaaaaa"  # a made run id, in the shape Routemark gives one
HOME = "/private/tmp/no-such-state-home"
ROOT = Path("/private/tmp/no-such-project")


def _line(kind: str, at: str, payload: dict) -> str:
    """One rollout line, as Codex writes one: its kind, an ordinal, its time and its payload."""
    return json.dumps({"type": kind, "ordinal": 0, "timestamp": at, "payload": payload})


def _one_turn(tmp_path: Path, cell: str) -> dict:
    """The one turn of a rollout whose one model answer ran this cell."""
    path = tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl"
    path.write_text("\n".join([
        _line("session_meta", "2026-09-29T09:00:00.000Z",
              {"id": "sess-parent", "session_id": "sess-parent", "cwd": "/p", "cli_version": "0.0.1"}),
        _line("turn_context", "2026-09-29T10:12:00.000Z", {"turn_id": "turn-1", "model": "a-model"}),
        _line("response_item", "2026-09-29T10:12:00.000Z",
              {"type": "custom_tool_call", "call_id": "c1", "name": "exec", "input": cell, "status": "completed"}),
        _line("token_usage_record", "2026-09-29T10:12:01.000Z",
              {"thread_id": "t", "turn_id": "turn-1",
               "thread_token_usage": {"input_tokens": 100, "cached_input_tokens": 0, "output_tokens": 10,
                                      "cache_write_input_tokens": 0}}),
        _line("response_item", "2026-09-29T10:12:02.000Z",
              {"type": "custom_tool_call_output", "call_id": "c1", "output": "done"}),
    ]) + "\n")
    [turn] = controller_usage.codex_turns(path)
    return turn


def test_meas_7_a_cells_double_quoted_cmd_string_is_placed_as_delegating_and_names_its_run(tmp_path):
    command = f"routemark judge --run {RUN}"
    cell = (f"let r=await tools.exec_command({{cmd:{json.dumps(command)},yield_time_ms:1000}});\n"
            "if(r.output)text(r.output);\n")
    turn = _one_turn(tmp_path, cell)
    assert turn["tools"] == [("Bash", {"command": command})], (
        "a cell's double-quoted cmd string was not read as the command it hands its shell")
    began = datetime(2026, 9, 29, 10, 0, tzinfo=timezone.utc)
    assert measure._placed_turn(turn, ROOT, HOME, began) == "delegating", (
        "a cell that runs a routemark command was not placed as delegating")
    assert measure._runs_named(turn["tools"]) == {RUN}, "a cell's routemark command did not name its run"
