"""A Codex Controller's cost of delegating where it runs its commands through functions it stored (MEAS-7; ROU-223).

The founder's "Yes, build both" of 2026-12-16, to two parts put to him: read the command where it is written out in
plain text, and "show no figure when Routemark knows it missed something", in place of a low number. Since Codex
0.177.4 a session stores a small function's source in one cell and runs its commands through it in later ones; no
such command was read, and three merged tasks kept a cost of delegating of 450 to 4,323 tokens with no warning.

Held here: a command given to a stored function is the turn's, placed as delegating and naming its run; and a Codex
task for which the command that started an attempt was not found has no cost of delegating, and its usage inside the
window stands. The ordinary shapes are `tests/test_codex_stored_helpers.py`.

The rollouts are SYNTHETIC, written into pytest's own temporary directory. Nothing reads `~/.codex`.

Written with its module, in `tests/guarantees/` until the founder accepts it. Each mechanism is taken out by a row of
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
HOLD = "async (cmd) => (await tools.exec_command({cmd})).output"


def _line(kind: str, at: str, payload: dict) -> str:
    """One rollout line, as Codex writes one: its kind, an ordinal, its time and its payload."""
    return json.dumps({"type": kind, "ordinal": 0, "timestamp": f"2026-09-29T{at}.000Z", "payload": payload})


def _rollout(tmp_path: Path, *cells: tuple[str, str]) -> Path:
    """A rollout of one model answer per `(time, cell)`, 100 fresh tokens each."""
    lines = [_line("session_meta", "09:00:00", {"id": "s", "session_id": "s", "cwd": "/p", "cli_version": "0.0.1"}),
             _line("turn_context", "09:00:00", {"turn_id": "turn-1", "model": "a-model"})]
    for n, (at, cell) in enumerate(cells, start=1):
        lines += [
            _line("response_item", f"{at}:00", {"type": "custom_tool_call", "call_id": f"c{n}", "name": "exec",
                                                "input": cell, "status": "completed"}),
            _line("token_usage_record", f"{at}:00", {
                "thread_id": "t", "turn_id": "turn-1",
                "thread_token_usage": {"input_tokens": 100 * n, "cached_input_tokens": 0, "output_tokens": 0,
                                       "cache_write_input_tokens": 0}}),
            _line("response_item", f"{at}:05", {"type": "custom_tool_call_output", "call_id": f"c{n}",
                                                "output": "done"})]
    path = tmp_path / "rollout-2026-09-29T09-00-00-x.jsonl"
    path.write_text("\n".join(lines) + "\n")
    return path


def _through_hold(command: str) -> str:
    return f'text(await eval(load("hold"))({json.dumps(command)}));'


def test_meas_7_a_command_given_to_a_stored_function_is_placed_as_delegating_and_names_its_run(tmp_path):
    command = f"routemark judge --run {RUN}"
    path = _rollout(tmp_path, ("10:10", f'store("hold",{json.dumps(HOLD)});'), ("10:12", _through_hold(command)))
    _, turn = controller_usage.codex_turns(path)
    assert turn["tools"] == [("Bash", {"command": command})], (
        "a command given to a stored function was not read as the command it hands its shell")
    began = datetime(2026, 9, 29, 10, 0, tzinfo=timezone.utc)
    assert measure._placed_turn(turn, ROOT, HOME, began) == "delegating", (
        "a cell that runs a routemark command through a stored function was not placed as delegating")
    assert measure._runs_named(turn["tools"]) == {RUN}, "the command did not name its run"


def test_meas_7_a_codex_task_whose_start_was_not_found_has_no_cost_of_delegating(tmp_path):
    chain = [(RUN, {"run": RUN, "started": "2026-09-29T10:00:00+00:00", "project": "/p",
                    "task": {"began": "2026-09-29T09:59:30+00:00"}, "contract": {"task": "A made task."},
                    "merge": {"at": "2026-09-29T10:30:00+00:00", "commit": "0" * 40, "branch": "refs/heads/main"}})]
    judged = ("10:12", f'text(await tools.exec_command({{cmd:"routemark judge --run {RUN}"}}));')
    started = ("10:00", 'text(await tools.exec_command({cmd:"routemark delegate --project /p --task /t"}));')
    [found] = measure.by_task(_rollout(tmp_path, started, judged), [chain])["tasks"]
    assert found["loop"] == 200, "a task whose start was found was given no cost of delegating"
    [missed] = measure.by_task(_rollout(tmp_path, judged), [chain])["tasks"]
    assert missed["loop"] is None, "a low cost of delegating was given though the start was never found"
    assert missed["fresh"] == 100, "the Controller's usage inside the window was not given"
