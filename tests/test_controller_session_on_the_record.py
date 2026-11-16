"""`controller_session`: the Controller session found at the moment of delegation, a fact on a first
attempt's record beside `controller` (OBS-7), so the report need not search later (the founder's yes of
2026-10-08, the morning sitting, 9 A; the round of 2026-10-09, track 1, item 5).

Found by the one finder `measure._who_drove` (by directory, then by time), redacted as every path on a
record is, and written only when one session is found that spent inside the window from the moment:
nothing is written for none, for two that cannot be told apart, or for one that spent nothing in it (the
finder's stand-in for a figure of zero, never a fact for a record), and the merge-time search runs as
today. Not looked for on a run delegated by hand, with neither `--began` nor `--estimate`: nothing on it
says a Controller drove it (the review of the round of 2026-10-09, fixed by its fix pass). When it is read,
`_a_session_to_read`'s checks apply to it as to any path on a record (`tests/test_session_matched_by_time.py`).

The pretend machine keeps its own HOME, and the delegate is the fake harness.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from test_delegate import go, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

UTC = timezone.utc


def _rollout(home: Path, directory: Path, name: str, *, parent: str | None = None) -> Path:
    """A Codex rollout recorded against `directory`, being written now."""
    day = home / ".codex" / "sessions" / "2026" / "10" / "08"
    day.mkdir(parents=True, exist_ok=True)
    before = datetime.now(UTC) - timedelta(hours=1)
    source = {"subagent": {"thread_spawn": {"parent_thread_id": parent}}} if parent else "vscode"
    lines = [{"type": "session_meta", "timestamp": before.isoformat(), "ordinal": 0,
              "payload": {"id": name, "cwd": str(Path(directory).resolve()), "cli_version": "0.162.0",
                          "source": source}},
             {"type": "token_usage_record", "timestamp": before.isoformat(), "ordinal": 1,
              "payload": {"thread_id": name, "thread_token_usage": {"input_tokens": 100, "output_tokens": 10}}}]
    path = day / f"rollout-2026-10-08T00-00-00-{name}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def test_a_first_attempt_records_the_session_found_at_the_moment_of_delegation(ready, monkeypatch):
    """With `--began` two hours ago: the one session recorded against the project spent an hour ago, inside
    the window from that moment, and is written on the record."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    machine, repo = ready
    where = _rollout(machine, repo, "the-controller")

    account, _ = go(ready, controller="codex", began=(datetime.now(UTC) - timedelta(hours=2)).isoformat())

    assert account["controller"] == "codex"
    assert account["controller_session"] == str(where), account.get("controller_session")
    kept = json.loads((Path(machine) / "state" / "runs" / account["run"] / "run.json").read_text())
    assert kept["controller_session"] == str(where)


def test_nothing_is_written_when_no_session_is_found(ready, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    account, _ = go(ready, controller="codex", began=(datetime.now(UTC) - timedelta(hours=2)).isoformat())
    assert "controller" in account
    assert "controller_session" not in account, account["controller_session"]


def test_nothing_is_written_when_the_one_session_found_spent_nothing_since_the_moment(ready, monkeypatch):
    """The session is recorded against the project and spent an hour ago; the moment is now (no --began),
    so nothing spent inside the window: the finder's most-recently-written stand-in is not a fact."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    machine, repo = ready
    _rollout(machine, repo, "the-controller")
    account, _ = go(ready, controller="codex", estimate="1000")
    assert "controller_session" not in account, account.get("controller_session")


def test_nothing_is_looked_for_on_a_run_delegated_by_hand(ready, monkeypatch):
    """Neither --began nor --estimate: nothing on the run says a Controller drove it, so no session is
    written, whatever is open in the project (the merge charges such a run nothing: `_delegated_by_hand`)."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    machine, repo = ready
    _rollout(machine, repo, "the-controller")
    account, _ = go(ready, controller="codex")
    assert "task" not in account and "controller_session" not in account, account.get("controller_session")


def test_nothing_is_written_when_two_sessions_cannot_be_told_apart(ready, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    machine, repo = ready
    _rollout(machine, repo, "one")
    _rollout(machine, repo, "two")
    account, _ = go(ready, controller="codex", began=(datetime.now(UTC) - timedelta(hours=2)).isoformat())
    assert "controller_session" not in account, account.get("controller_session")
