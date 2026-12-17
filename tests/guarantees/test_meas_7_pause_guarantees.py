"""A session read again after an idle pause is in neither the cost of delegating nor the remainder (MEAS-7).

The founder's "Yes, its own line" and "Yes, as worded" of 2026-12-16. Held here: the re-read after a gap in which
nobody was working is kept apart, for a delegated task and for the Controller's own direct work alike; and where the
delegate was still working when the cache ran out, it is the cost of waiting for it and stays in the figure. The
ordinary shapes are `tests/test_pause_reread.py`.

The sessions are SYNTHETIC, written into pytest's own temporary directory. Nothing reads `~/.claude`.

Written with its module, in `tests/guarantees/` until the founder accepts it. Each mechanism is taken out by a row of
`tests/support/guarantee_mutations.py` and watched to fail on its own assertion.
"""

from __future__ import annotations

import json
from pathlib import Path

from routemark import measure

RUN = "20260929T100000-aaaaaa"  # a made run id, in the shape Routemark gives one
PROJECT = "/a-made-machine/work/p"


def _session(tmp_path: Path, *turns) -> Path:
    """A session of `(time, cache write, cache read, command)`, each command answered at once, its cache kept an hour."""
    lines = []
    for n, (at, write, read, command) in enumerate(turns):
        lines += [
            {"type": "assistant", "sessionId": "s", "timestamp": f"2026-09-29T{at}:00.000Z", "message": {
                "id": f"m{n}", "model": "a-model",
                "content": [{"type": "tool_use", "id": f"t{n}", "name": "Bash", "input": {"command": command}}],
                "usage": {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": write,
                          "cache_read_input_tokens": read,
                          "cache_creation": {"ephemeral_1h_input_tokens": write, "ephemeral_5m_input_tokens": 0}}}},
            {"type": "user", "sessionId": "s", "timestamp": f"2026-09-29T{at}:05.000Z", "message": {
                "role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{n}", "content": "done"}]}}]
    path = tmp_path / "session.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _merged(ended: str) -> list:
    return [(RUN, {"run": RUN, "started": "2026-09-29T10:00:00+00:00", "ended": f"2026-09-29T{ended}:00+00:00",
                   "project": PROJECT, "task": {"began": "2026-09-29T09:58:00+00:00"},
                   "merge": {"at": "2026-09-29T20:00:00+00:00", "commit": "0" * 40, "branch": "refs/heads/main"}})]


DELEGATE, JUDGE = "routemark delegate --project /p --task /t", f"routemark judge --run {RUN}"


def test_meas_7_a_session_read_again_after_an_idle_pause_is_in_neither_the_figure_nor_the_remainder(tmp_path):
    path = _session(tmp_path, ("09:59", 100, 0, DELEGATE), ("10:12", 900, 100, JUDGE), ("12:30", 1050, 0, JUDGE))
    [task] = measure.by_task(path, [_merged("10:10")])["tasks"]
    assert task["paused"] == {"tokens": 1000, "pauses": 1}, "the re-read after an idle pause was not kept apart"
    assert task["loop"] == 900 + 50, "the re-read after an idle pause is in the cost of delegating"
    assert task["fresh"] == task["loop"] + task["remainder"] + 1000, "the three parts are not the whole usage"


def test_meas_7_a_reread_the_delegates_own_run_caused_stays_in_the_figure(tmp_path):
    path = _session(tmp_path, ("09:59", 1000, 0, DELEGATE), ("11:41", 1050, 0, JUDGE))
    [task] = measure.by_task(path, [_merged("11:40")])["tasks"]
    assert task["loop"] == 1050, "the cost of waiting for the delegate was left out of the cost of delegating"


def test_meas_7_the_controllers_own_direct_work_leaves_a_pause_out_by_the_same_rule(tmp_path):
    path = _session(tmp_path, ("10:00", 1000, 0, "git status"), ("12:00", 1050, 0, "git status"))
    record = {"run": RUN, "project": PROJECT, "started": "2026-09-29T09:58:00+00:00",
              "direct": {"began": "2026-09-29T09:58:00+00:00"}, "ended": "2026-09-29T20:00:00+00:00"}
    [task] = measure.by_task(path, [[(RUN, record)]])["tasks"]
    assert task["paused"] == {"tokens": 1000, "pauses": 1}, "direct work was charged its own pause"
    assert task["loop"] + task["remainder"] == 1000 + 50, "direct work was charged its own pause"
