"""The review of track 1 of the round of 2026-10-09 (`work/round-1009-1b`, 2dee6cd8): what the reviewer could
show with a test. Each test here is a strict xfail: it asserts what the rule says SHOULD hold and fails on the
branch as built, so a fix turns it green and the xfail mark is then removed. None of these edits `src/`.
The round's fix pass fixed 1 and 2 (plain tests now); 3 is parked and stays a strict xfail.

1. A run delegated BY HAND (neither `--began` nor `--estimate`) is charged nothing at the merge
   (`measure._delegated_by_hand`: "nothing on the run says a Controller drove it"; the MacBook pilot of
   2026-09-21, where such a run was charged 31,885 tokens from an unrelated session open in the project).
   The merge still charges nothing, but `report` now reads `cost.controller.session` as None and runs the
   new report-time finder (`measure._found_later`) over the project's directory, so the same unrelated
   session is charged to the run in the report. The delegate command also records `controller_session`
   on such a run, which nothing on the run says a Controller drove.

2. Without `--began`, the session recorded at the moment of delegation (`controller_session`) is whichever
   session file in the project's directory was WRITTEN LAST: the window [moment, now] is empty, nothing has
   spent in it, and `_who_drove`'s nought fallback ("the most recently written is taken") picks one. That
   fallback was harmless when it yielded a figure of zero; recorded as a path, it is read at report time
   over the WHOLE window ahead of the merge's own `ambiguous` verdict, so two sessions open in one project
   are told apart by recency.

3. By time, at the moment of delegation, the Controller's OWN rollout is never found without `--began`:
   its file was last written when the Controller's tool call was recorded, BEFORE `routemark delegate`
   started, and `being_written_at` requires the file's last write at or after the moment. So item 5
   (the session on the run at delegation) never fires by time for the case it was built for (a project
   under the temp folder) unless the Controller passed `--began`.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402

from routemark import measure  # noqa: E402
from test_measure import _an_added_project, _delegated_and_merged, machine  # noqa: E402, F401
from test_report_claude_usage import A1, _attempt, _keep, _session, _turn, home  # noqa: E402, F401
from test_session_matched_by_time import BEFORE, START, _rollout, temp_project  # noqa: E402, F401

UTC = timezone.utc


# --- 1. a run delegated by hand ---------------------------------------------------------------------


def test_a_run_delegated_by_hand_has_no_controller_figure_in_the_report_either(machine):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)  # no --began and no --estimate: delegated by hand
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 31_885}])
    done = routemark._run(machine, "merge", "--run", run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["session"] is None and cost["controller"]["tokens"] is None  # the merge: nothing
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    task = next(row for row in told["claude_usage"]["tasks"] if row["run"] == run_id)
    assert task["fresh"] is None, ("a session nobody said drove this run was charged to it at report time: "
                                   f"{task['fresh']} tokens; notes: {task['notes']}")


def test_a_run_delegated_by_hand_records_no_controller_session(tmp_path, monkeypatch):
    from test_discover import install
    from routemark import delegate, project

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    (tmp_path / "bin").mkdir()
    install(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    import subprocess
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / "README.md").write_text("hello\n")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one"], cwd=repo, check=True)
    project.create(repo)
    # A Claude Code session open in the project, begun an hour ago, idle since.
    slug = "".join("-" if ch in "/." else ch for ch in str(repo.resolve()))
    folder = tmp_path / ".claude" / "projects" / slug
    folder.mkdir(parents=True)
    earlier = datetime.now(UTC) - timedelta(hours=1)
    (folder / "s-1.jsonl").write_text(json.dumps({"type": "user", "sessionId": "s-1", "cwd": str(repo.resolve()),
                                                  "timestamp": earlier.isoformat(), "message": {"role": "user", "content": "go"}}) + "\n")
    task = tmp_path / "task.toml"
    task.write_text('task = "Write a greeting."\n')
    account = delegate.run(repo, task, "opencode", "fakeprovider", "fake-model", say=lambda line: None)
    assert "task" not in account  # neither mark: nothing on the run says a Controller drove it
    assert "controller_session" not in account, account["controller_session"]


# --- 2. the session recorded without --began is a pick by recency --------------------------------------


def _two_sessions_in_the_project(home: Path) -> tuple[Path, Path]:
    """Two Claude Code sessions open in the project `/p`, each with one turn inside [10:00, 10:30]."""
    a = _session(home, _turn("a1", "2026-09-29T10:05:00.000Z", output=100), name="a.jsonl")
    b = _session(home, _turn("b1", "2026-09-29T10:10:00.000Z", output=50), name="b.jsonl")
    return a, b


def _written_at(path: Path, when: datetime) -> None:
    os.utime(path, (when.timestamp(), when.timestamp()))


def test_without_began_the_session_recorded_at_delegation_is_whichever_was_written_last(home):
    a, b = _two_sessions_in_the_project(home)
    moment = datetime(2026, 9, 29, 10, 0, 0, tzinfo=UTC)  # `started`: no --began was given
    _written_at(a, moment - timedelta(seconds=3))
    _written_at(b, moment - timedelta(seconds=1))
    picked_first = measure.session_at(Path("/p"), moment.isoformat(), "claude-code")
    _written_at(a, moment - timedelta(seconds=1))
    _written_at(b, moment - timedelta(seconds=3))
    picked_second = measure.session_at(Path("/p"), moment.isoformat(), "claude-code")
    # Shown: the answer follows the mtimes (b, then a). Two sessions open in the project and neither has
    # spent in the window: Routemark never guesses between sessions, so nothing should be recorded.
    assert picked_first is None and picked_second is None, (picked_first, picked_second)


def test_the_report_keeps_the_merges_ambiguity_over_a_session_recorded_at_delegation(home):
    a, b = _two_sessions_in_the_project(home)
    began, merged = "2026-09-29T10:00:00+00:00", "2026-09-29T10:30:00+00:00"
    at_the_merge = measure._controller(Path("/p"), began, merged)
    assert at_the_merge["session"] is None and "2 session records" in " ".join(at_the_merge["notes"]), at_the_merge
    record = _attempt(A1, began, merged=merged, project="/p")  # cost.controller.session None, as the merge wrote it
    record["controller_session"] = str(b)  # what delegation recorded: b was written last at 10:00 (above)
    _keep({A1: record})
    from routemark import report
    usage = measure.claude_usage(report._all_records()[0])
    (task,) = usage["tasks"]
    assert task["fresh"] is None, (task["fresh"], task["notes"])


# --- 3. by time at the moment of delegation --------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="the Controller's own rollout was last written before `routemark delegate` "
                                       "started, so it is not 'being written at' the moment without --began")
def test_by_time_at_the_moment_of_delegation_finds_the_controllers_own_rollout(home, temp_project):
    moment = START  # `started`: no --began was given
    where = _rollout(home, "mine", id="mine-1", first=BEFORE, last_write=moment - timedelta(seconds=1), cwd="/w",
                     usage=((BEFORE + timedelta(seconds=10), 100), (moment - timedelta(seconds=10), 400)))
    assert measure.session_at(temp_project, moment.isoformat(), "codex") == str(where)


def test_by_time_at_the_moment_of_delegation_finds_it_when_began_is_before_its_last_write(home, temp_project):
    """The same rollout, with --began five minutes before its last write: found. The record of item 5
    therefore depends on the Controller passing --began, for the temp-folder case it was built for."""
    where = _rollout(home, "mine", id="mine-1", first=BEFORE, last_write=START - timedelta(seconds=1), cwd="/w",
                     usage=((BEFORE + timedelta(seconds=10), 100), (START - timedelta(seconds=10), 400)))
    began = START - timedelta(minutes=5)
    assert measure.session_at(temp_project, began.isoformat(), "codex") == str(where)
