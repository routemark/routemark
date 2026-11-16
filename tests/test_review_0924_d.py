"""Adversarial review of Track D (overnight 2026-09-24), written on review/0924-D.

The builder delivered nothing (it stopped at the worktree precondition). These
tests state what the brief's Track D asked for, so they FAIL on the builder's
head (23bbf75) and pass only once D1 and D3 are built. Synthetic records only;
nothing here reads the real ~/.codex, ~/.claude or ~/.routemark.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import measure  # noqa: E402

UTC = timezone.utc
LOOP_SKILL = Path(__file__).resolve().parent.parent / "src" / "routemark" / "shipped" / "routemark" / "SKILL.md"


def _rollout(path: Path, cwd: str, *usages: tuple[str, int, int]) -> Path:
    lines = [{"type": "session_meta", "timestamp": "2026-01-01T00:00:00.000Z", "ordinal": 0,
              "payload": {"session_id": path.stem, "cwd": cwd}}]
    for n, (when, inp, out) in enumerate(usages, start=1):
        lines.append({"type": "token_usage_record", "timestamp": when, "ordinal": n,
                      "payload": {"thread_id": "t1", "turn_id": f"turn-{n}",
                                  "thread_token_usage": {"input_tokens": inp, "output_tokens": out,
                                                         "cached_input_tokens": 0,
                                                         "cache_write_input_tokens": 0}}})
    path.write_text("\n".join(json.dumps(o) for o in lines) + "\n")
    return path


def test_d1_the_codex_session_that_spent_in_the_window_is_the_one_charged(tmp_path, monkeypatch):
    """Parking lot 2026-09-22 (W7): session A spends 100 in / 200 out inside the window;
    an unrelated session B for the same directory is touched later. A must be charged."""
    home = tmp_path / "user"
    project = tmp_path / "project"
    project.mkdir()
    day = home / ".codex" / "sessions" / "2026" / "01" / "01"
    day.mkdir(parents=True)
    spent = _rollout(day / "rollout-2026-01-01T00-00-00-a.jsonl", str(project),
                     ("2026-01-01T00:05:00.000Z", 100, 200))
    later = _rollout(day / "rollout-2026-01-01T01-00-00-b.jsonl", str(project),
                     ("2026-01-01T01:00:00.000Z", 7, 7))
    now = time.time()
    os.utime(spent, (now - 3600, now - 3600))
    os.utime(later, (now, now))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("CODEX_HOME", raising=False)

    start = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    end = datetime(2026, 1, 1, 0, 10, tzinfo=UTC)
    chosen = measure._who_drove(project, start, end)

    assert chosen is not None
    assert chosen["where"] == spent, f"charged {chosen['where'].name}, not the session that spent"
    assert chosen["spent"] == 300


def test_d1_two_codex_sessions_that_both_spent_charge_neither(tmp_path, monkeypatch):
    """Parking lot 2026-09-24 ("the W7 row's FIXED is broader than its tests"): the driving
    session spends a little inside the window and a newer, unrelated one spends more. The row
    said the newer one was charged. Since the founder's decision A of 2026-09-24 ("never
    guessed between sessions", `test_controller_never_guessed.py`) neither is: nothing on the
    machine says which drove, so what the Controller spent is not read, and the note says two
    Codex session records spent. Pinned here for the Codex case the row named."""
    home = tmp_path / "user"
    project = tmp_path / "project"
    project.mkdir()
    day = home / ".codex" / "sessions" / "2026" / "01" / "01"
    day.mkdir(parents=True)
    drove = _rollout(day / "rollout-2026-01-01T00-00-00-a.jsonl", str(project),
                     ("2026-01-01T00:05:00.000Z", 100, 200))
    newer = _rollout(day / "rollout-2026-01-01T00-06-00-b.jsonl", str(project),
                     ("2026-01-01T00:07:00.000Z", 4_000, 5_000))
    now = time.time()
    os.utime(drove, (now - 3600, now - 3600))
    os.utime(newer, (now, now))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("CODEX_HOME", raising=False)

    start = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    end = datetime(2026, 1, 1, 0, 10, tzinfo=UTC)
    chosen = measure._who_drove(project, start, end)

    assert chosen is not None and "where" not in chosen, f"one of two spending sessions was charged: {chosen}"
    assert chosen["name"] == "codex"
    assert "2 session records (codex) spent inside this window" in chosen["ambiguous"], chosen

    part = measure._controller(project, start.isoformat(), end.isoformat())
    assert part["tokens"] is None and part["session"] is None and part["complete"] is False, part
    assert any("not read" in note for note in part["notes"]), part["notes"]


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _a_shipped_copy_made_before_tonight(machine) -> None:
    """A shipped/ copy as every existing home has one: skills, and no version beside them."""
    stand_in = routemark.skills_that_ship(machine, {"routemark": routemark.a_skill_text("routemark")})
    done, _ = routemark.skills_install(machine, shipped=stand_in)
    assert done.returncode == 0, done.stdout + done.stderr
    # Whatever tonight's build writes beside the copy to record its version is taken
    # away again: a copy made before tonight has only its skill folders.
    where = routemark.where_skills_are(machine)
    for folder in (where["shipped"], where["shipped"].parent):
        for entry in folder.iterdir():
            if entry.is_file() and not entry.is_symlink():
                entry.chmod(0o644)
                entry.unlink()


def test_d3_report_says_the_shipped_copy_has_no_version_and_the_command(machine):
    """SKILL-6: a copy with no recorded version is said, with `routemark skills install`."""
    _a_shipped_copy_made_before_tonight(machine)
    done = routemark.report_said(machine)
    said = done.stdout + done.stderr
    assert "version not recorded" in said, said
    assert "routemark skills install" in said, said


def test_d3_runs_says_the_shipped_copy_has_no_version_and_the_command(machine):
    """SKILL-6: `routemark runs` says the same line."""
    _a_shipped_copy_made_before_tonight(machine)
    done = routemark._run(machine, "runs")
    said = done.stdout + done.stderr
    assert "version not recorded" in said, said
    assert "routemark skills install" in said, said


def test_d3_the_loop_skill_opening_names_the_refresh_command():
    """SKILL-6: "Add the line to the loop skill's opening so a Controller reads it first."
    The opening (before the first `## ` section) names the refresh command."""
    body = LOOP_SKILL.read_text().split("---", 2)[2]
    opening = body.split("\n## ", 1)[0]
    assert "routemark skills install" in opening, opening
