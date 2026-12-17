"""`routemark report` leads with the Controller's own cost of delegating per merged task (ROU-191; MEAS-7 as the
founder reworded it on 2026-10-21), the remainder and the session written again after a wait on lines of their
own, and `report --json` publishes the four keys on each task's row (Q-21).

Every record here is SYNTHETIC, written into a scratch state home; the session is MADE, with made text, under a
HOME of the test's own.
"""

from __future__ import annotations

import json

import pytest
from test_loop_figure import A1, two_tasks

from routemark import measure, report, state


@pytest.fixture
def home(tmp_path, monkeypatch):
    user = tmp_path / "user"
    user.mkdir()
    monkeypatch.setenv("HOME", str(user))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    state.open_home()
    folder = user / ".claude" / "projects" / "-a-made-machine-work-p"
    folder.mkdir(parents=True)
    return folder


def _keep(records: dict) -> None:
    runs = state.home() / "runs"
    for run_id, record in records.items():
        (runs / run_id).mkdir(parents=True)
        (runs / run_id / "run.json").write_text(json.dumps(record))


def _one_merged_task(folder, *, kept_before_the_rule=False, session_gone=False):
    """Task A of `two_tasks`, merged, its figure kept at the close under this rule, or before it."""
    session, chains = two_tasks(folder)
    (run_id, record), = chains[0]
    row = measure.by_task(session, chains)["tasks"][0]
    figure = {key: row[key] for key in measure.FIGURE_KEYS
              if not (kept_before_the_rule and key in (*measure.THE_LOOPS_KEYS, "paused"))}
    figure.update({"routemark": "0.1.0b47", "kept": "2026-09-29T10:30:01+00:00"})
    account = {**record, "harness": "opencode", "provider": "a-provider", "model": "a-model", "exit_code": 0,
               "usage": {"input": 300, "output": 20, "cache": {"read": 900, "write": 0}},
               "cost": {"controller": {"name": "claude-code", "session": str(session), "figure": figure},
                        "delegate": {"usage": {"input": 300, "output": 20, "cache": {"read": 900, "write": 0}},
                                     "attempts": 1, "reported": 1, "notes": []},
                        "notes": []}}
    _keep({run_id: account})
    if session_gone:
        session.unlink()
    return row


def _said() -> list[str]:
    return report.said(report.report())


def _headline(lines: list[str]) -> list[str]:
    head = next(n for n, line in enumerate(lines) if " own cost of delegating per merged task" in line)
    end = next((n for n in range(head + 1, len(lines)) if not lines[n].startswith("  ")), len(lines))
    return lines[head:end]


def test_the_headline_is_the_loops_mean_with_the_remainder_and_the_rebuild_on_their_own_lines(home):
    row = _one_merged_task(home)
    said = _headline(_said())
    assert said[0] == (f"Claude's own cost of delegating per merged task: {row['loop']} fresh tokens (input, output "
                       f"and cache writes), over 1 merged task(s); {row['cache_read']} cache reads per task beside "
                       "it, over each task's whole window."), said[0]
    assert said[1] == (f"  Beside it, {row['remainder']} fresh tokens per task the Controller spent in those tasks' "
                       "windows on turns that were not the delegation."), said[1]
    assert said[2] == (f"  Of the figure, {row['rebuilt']['tokens']} per task is the cache write on the Controller's "
                       "first turn back after each attempt ended, on 1 of 1 tasks; a wait that outlives the "
                       "session's cache shows here as the session's size."), said[2]
    assert not any("kept before the rule" in line for line in said), said


def test_a_task_kept_before_the_rule_with_its_session_gone_is_counted_and_the_figure_is_absent(home):
    row = _one_merged_task(home, kept_before_the_rule=True, session_gone=True)
    said = _headline(_said())
    assert said[0] == ("Claude's own cost of delegating per merged task: no figure: 1 of the 1 merged task(s) with a "
                       "figure have no reading of the delegation itself."), said[0]
    assert said[1] == (f"  Their figure is the Controller's usage inside the task's window: {row['fresh']} "
                       f"fresh tokens per task ({row['cache_read']} cache reads beside it), over 1 merged task(s)."), \
        said[1]
    assert said[2] == ("  1 task(s) had their figure kept before the rule that counts the delegation itself and "
                       "have no session to read again."), said[2]


def test_a_task_kept_before_the_rule_with_its_session_there_is_worked_out_again(home):
    _one_merged_task(home, kept_before_the_rule=True)
    said = _headline(_said())
    # Read again from the session, over A alone (B's record is not on this machine): nothing is shared now.
    alone = 400 + 50 + 10 + 7 + 60 + 5000 + 3
    assert said[0].startswith(f"Claude's own cost of delegating per merged task: {alone} fresh tokens"), said[0]
    assert not any("kept before the rule" in line for line in said), said


def test_report_json_publishes_the_four_keys_on_each_task_and_the_loops_means_on_the_headline(home):
    row = _one_merged_task(home)
    told = report.report()
    [task] = told["claude_usage"]["tasks"]
    assert task["run"] == A1
    assert {key: task[key] for key in measure.THE_LOOPS_KEYS} == {key: row[key] for key in measure.THE_LOOPS_KEYS}
    headline = told["claude_usage"]["headline"]
    assert headline["loop_per_task"] == row["loop"] and headline["remainder_per_task"] == row["remainder"]
    assert headline["rebuilt_per_task"] == row["rebuilt"]["tokens"] and headline["rebuilt_tasks"] == 1
    assert headline["without_loop"] == 0 and headline["kept_before_the_rule"] == 0
    json.dumps(told)


def test_a_session_read_again_after_a_pause_is_said_on_a_line_of_its_own_for_the_figure_and_for_direct_work(home):
    """MEAS-7, his "Yes, as worded" of 2026-12-16: the two lines as shown to him, and neither where nothing was."""
    _one_merged_task(home)
    assert not any("Left out" in line for line in _said())
    told = report.report()
    usage = told["claude_usage"]
    usage["headline"].update(paused_per_task=41200, paused_tasks=1)
    usage["baseline"].update(fresh_per_task=90000, cache_read_per_task=5, loop_per_task=60000, remainder_per_task=12000,
                             without_loop=0, tasks=10, absent=0, paused_per_task=18000, paused_tasks=1)
    said = report.said(told)
    assert ("  Left out of the figure: 41200 fresh tokens per task of session re-read after a pause, on 1 of 1 tasks. "
            "No delegate was working when the Controller's cache ran out.") in _headline(said), said
    assert ("  Left out of the direct figure: 18000 fresh tokens per run of session re-read after a pause, on 1 of 10 "
            "direct runs.") in said, said
