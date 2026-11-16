"""ROU-168: the summary is cheap to build when nothing it reads has changed, and it says what it said.

The founder's words: "Measure where the 8 seconds go on a copy of a real home's shape ... Then the smallest
change that makes a summary cheap when nothing it reads has changed, with ONE path to each figure as today
... Nothing that leaves a machine changes, no key is added to the summary, and the locked summary test stays
as it is." Measured in `docs/reviews/b33-2026-10-13/B-MEASUREMENTS.md`: nearly all of it was reading the
Controllers' session files, several times over for a Codex rollout, on every build.

So what `measure` and `controller_usage` read out of a session file is kept in memory, by the file as it
stands (its path, device, inode, size, modification and change times), for the rest of the process: a
console that is asked every few seconds reads each file once, and again only when it has changed. A file
written in the last two seconds is never kept (it may still be being written, and a clock that counts in
whole seconds could not tell two writes apart). The figures are still worked out by the one place that works
them out, every time, over what was read.

These tests build the same small home the generator builds (`tests/support/sweeps/large_home.py`, `SMALL`)
and hold three things: the two documents are what they were before the change, recorded from the code at
`work/b33` (`tests/fixtures/summary_cheap/before.json`), apart from `made`, on a first and on a second build;
a second build reads no session file that has not changed; and a file that has changed, even to the same
size, is read again and its figure moves with it.

The fixture fails on any honest change to a summary figure. To record it again after one, from the repository
root (in a worktree, the main checkout's interpreter), check the change in it by eye, and commit it:

    env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/large_home.py --root /private/tmp/summary-cheap-home --fixture tests/fixtures/summary_cheap/before.json
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from routemark import controller_usage, measure, skills, summary

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support" / "sweeps"))

import large_home  # noqa: E402

BEFORE = REPO / "tests" / "fixtures" / "summary_cheap" / "before.json"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The small home, the environment pointing at it, and the version the recorded documents name."""
    env = large_home.small(tmp_path / "home")
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    recorded = json.loads(BEFORE.read_text())
    monkeypatch.setattr(skills, "installed_version", lambda: recorded["routemark"])
    return tmp_path / "home", recorded


@pytest.fixture
def reads(monkeypatch):
    """Every session file opened whole, by the two readers that open one, as a list of paths."""
    opened: list[str] = []
    plain, lines = measure._plain_text, controller_usage._read_lines

    def _plain_text(path):
        opened.append(str(path))
        return plain(path)

    def _read_lines(path):
        opened.append(str(path))
        return lines(path)

    monkeypatch.setattr(measure, "_plain_text", _plain_text)
    monkeypatch.setattr(controller_usage, "_read_lines", _read_lines)
    return opened


def _without_made(document: dict) -> dict:
    return {key: value for key, value in document.items() if key != "made"}


def test_the_two_documents_are_what_they_were_before_on_a_first_and_a_second_build(home, monkeypatch):
    _, recorded = home
    # Every file of the home just written: let it be kept at once, so the second build is one that reads
    # nothing it has read before.
    monkeypatch.setattr(controller_usage, "_SETTLED", 0.0, raising=False)
    for build in ("first", "second"):
        for org in (None, "northwind"):
            assert _without_made(summary.document(org)) == recorded["documents"][str(org)], (
                f"the {build} build of the document for {org} is not the one recorded before the change")


def test_a_second_build_opens_no_session_file_that_has_not_changed(home, reads, monkeypatch):
    monkeypatch.setattr(controller_usage, "_SETTLED", 0.0, raising=False)
    summary.document("northwind")
    assert reads, "the first build opened no session file: the test reads nothing"
    reads.clear()
    summary.document("northwind")
    summary.document(None)
    assert reads == [], f"a second build opened session files that had not changed: {sorted(set(reads))[:5]}"


def test_a_file_written_in_the_last_two_seconds_is_read_again_every_time(home, reads):
    summary.document("northwind")  # every file of the small home was written a moment ago
    first = len(reads)
    reads.clear()
    summary.document("northwind")
    assert len(reads) == first, "a file still being written was kept, and not read again"


def _the_usage_of(document: dict) -> dict:
    return {task["run"]: task["controller_usage"] for task in document["tasks"]}


def _a_merged_tasks_session(root: Path, document: dict) -> tuple[str, Path, str]:
    """A merged task with a Claude Code figure of its own, the session file its last attempt's record names,
    and when it merged."""
    for task in document["tasks"]:
        usage = task["controller_usage"]
        if task["outcome"] == "merged" and usage and usage["controller"] == "claude-code" and not usage["approximate"]:
            tip = json.loads((root / "state" / "runs" / task["runs"][-1]["run"] / "run.json").read_text())
            return task["run"], Path(tip["cost"]["controller"]["session"]), tip["merge"]["at"]
    raise AssertionError("the small home holds no merged Claude Code task with a figure of its own")


def test_a_session_file_that_has_changed_is_read_again_and_its_figure_moves(home, monkeypatch):
    root, _ = home
    monkeypatch.setattr(controller_usage, "_SETTLED", 0.0, raising=False)
    before = summary.document(None)
    run, session, merged_at = _a_merged_tasks_session(root, before)
    # One more assistant line inside the task's window, at its merge: 1,000 fresh tokens.
    line = json.loads(session.read_text().splitlines()[-1])
    line.update(timestamp=merged_at, type="assistant", message={
        "id": "msg_added_by_the_test", "role": "assistant", "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": "done"}],
        "usage": {"input_tokens": 400, "output_tokens": 600, "cache_read_input_tokens": 0,
                  "cache_creation_input_tokens": 0}})
    with session.open("a") as out:
        out.write(json.dumps(line) + "\n")
    after = summary.document(None)
    assert _the_usage_of(after)[run]["fresh"] == _the_usage_of(before)[run]["fresh"] + 1000, (
        "a session file that grew was not read again: the task's figure did not move")


def test_a_session_file_rewritten_to_the_same_size_is_read_again(home, monkeypatch):
    root, _ = home
    monkeypatch.setattr(controller_usage, "_SETTLED", 0.0, raising=False)
    before = summary.document(None)
    run, session, _ = _a_merged_tasks_session(root, before)
    text = session.read_text()
    # Every output count of this session's turns made larger by the same number of digits it had: the file
    # is the same size, so only its times say it changed.
    rewritten = text.replace('"output_tokens": 1', '"output_tokens": 9')
    assert rewritten != text and len(rewritten) == len(text)
    stamp = session.stat()
    session.write_text(rewritten)
    os.utime(session, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))  # even its modification time put back
    after = summary.document(None)
    assert _the_usage_of(after)[run]["fresh"] > _the_usage_of(before)[run]["fresh"], (
        "a session file rewritten to the same size and time was not read again")



def test_a_reading_that_failed_is_not_kept_so_the_next_build_reads_the_file_again(tmp_path, monkeypatch):
    """Triage 8 of round 0.1.0b33, his yes: a read of a session file that failed is not kept while the file
    stands as it did, so the next build reads it again. Through `measure`'s turn reader, whose None also
    means "not a Claude Code session" (a Codex rollout), which is still kept: only the failure is not."""
    monkeypatch.setattr(controller_usage, "_SETTLED", 0.0, raising=False)
    session = tmp_path / "session.jsonl"
    session.write_text(json.dumps({"type": "assistant", "sessionId": "s1", "timestamp": "2026-10-13T09:00:00Z", "message": {
        "id": "msg_1", "role": "assistant", "model": "claude-opus-5-5", "content": [],
        "usage": {"input_tokens": 1, "output_tokens": 1}}}) + "\n")
    plain, calls = measure._plain_text, []

    def failing_once(path):
        """`_plain_text` with a read that raises the first time, answered as `_plain_text` answers it."""
        calls.append(path)
        try:
            if len(calls) == 1:
                raise OSError("the first read fails")
            return plain(path)
        except OSError:
            return None

    monkeypatch.setattr(measure, "_plain_text", failing_once)
    assert measure._assistant_turns(session, plain_only=True) is None
    assert measure._assistant_turns(session, plain_only=True), "the second build did not read the file again"
    assert len(calls) == 2
