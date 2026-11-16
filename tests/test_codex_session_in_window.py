"""Which Codex session is charged for a window (parking lot W7; the founder, 2026-09-22).

The session that SPENT inside the window is charged; where none did, the one
written most recently is still the answer, and its nought is a real reading.
The case where a later session would wrongly win is in
tests/test_review_0924_d.py. Synthetic rollouts only, in the shape real Codex
rollouts carry (`token_usage_record` with cumulative `thread_token_usage`).
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from routemark import controller_usage, measure

UTC = timezone.utc


def _rollout(path: Path, cwd: str, *usages: tuple[str, int, int]) -> Path:
    lines = [{"type": "session_meta", "timestamp": "2026-01-01T00:00:00.000Z", "ordinal": 0,
              "payload": {"session_id": path.stem, "cwd": cwd}}]
    for n, (when, inp, out) in enumerate(usages, start=1):
        lines.append({"type": "token_usage_record", "timestamp": when, "ordinal": n,
                      "payload": {"thread_id": "t1", "turn_id": f"turn-{n}",
                                  "thread_token_usage": {"input_tokens": inp, "output_tokens": out}}})
    path.write_text("\n".join(json.dumps(o) for o in lines) + "\n")
    return path


def _two_sessions(tmp_path, monkeypatch, first_when: str, second_when: str):
    home, project = tmp_path / "user", tmp_path / "project"
    project.mkdir()
    day = home / ".codex" / "sessions" / "2026" / "01" / "01"
    day.mkdir(parents=True)
    older = _rollout(day / "rollout-2026-01-01T00-00-00-a.jsonl", str(project), (first_when, 5, 5))
    newer = _rollout(day / "rollout-2026-01-01T01-00-00-b.jsonl", str(project), (second_when, 7, 7))
    now = time.time()
    os.utime(older, (now - 3600, now - 3600))
    os.utime(newer, (now, now))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    return home, project, older, newer


def test_discovery_hands_back_every_eligible_session_best_first(tmp_path, monkeypatch):
    home, project, older, newer = _two_sessions(
        tmp_path, monkeypatch, "2026-01-01T00:05:00.000Z", "2026-01-01T01:00:00.000Z")
    found = controller_usage.find_sessions_and_where("codex", project, home=home)
    assert [where for where, _ in found] == [newer, older]
    assert controller_usage.find_session("codex", project, home=home) == newer


def test_where_no_session_spent_in_the_window_the_newest_is_still_read(tmp_path, monkeypatch):
    _, project, _, newer = _two_sessions(
        tmp_path, monkeypatch, "2026-01-01T02:00:00.000Z", "2026-01-01T03:00:00.000Z")
    chosen = measure._who_drove(project, datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
                                datetime(2026, 1, 1, 0, 10, tzinfo=UTC))
    assert chosen is not None and chosen["where"] == newer
    assert chosen["spent"] == 0
