"""The summary, format 6 (TEAM-1; the loop round, 2026-10-21): `controller_usage` gains exactly `loop`, `remainder`
and `rebuilt` (each a count or null; `rebuilt` the tokens alone), and nothing else moved. The locked test
(`tests/charter/test_team_1_summary_guarantees.py`, the founder's edit) pins the key sets; these pin the values,
and that the headline and the baseline leave as format 5 sent them, the loop's means staying on the machine.
"""

from __future__ import annotations

from routemark import summary


def test_format_6_is_five_with_the_three_counts_on_a_tasks_controller_usage():
    assert summary.FORMAT == 6
    figure = {"fresh": 1000, "cache_read": 50, "controller": "claude-code", "shared": {"fresh": 0, "cache_read": 0},
              "loop": 600, "remainder": 400, "rebuilt": {"tokens": 120, "minutes": 52}, "study": 30}
    sent = summary._controller_usage(figure)
    assert sent == {"fresh": 1000, "cache_read": 50, "approximate": False, "controller": "claude-code",
                    "loop": 600, "remainder": 400, "rebuilt": 120}
    assert "study" not in sent, "the wait's minutes and study stay on the machine"


def test_a_task_with_no_reading_of_the_delegation_sends_null_for_the_three():
    figure = {"fresh": 1000, "cache_read": 50, "controller": "codex", "shared": None,
              "loop": None, "remainder": None, "rebuilt": None, "study": None}
    sent = summary._controller_usage(figure)
    assert sent["loop"] is None and sent["remainder"] is None and sent["rebuilt"] is None
    assert summary._controller_usage(None) is None


def test_the_headline_and_the_baseline_leave_as_format_5_sent_them():
    headline = {"absent": 0, "approximate": True, "by_model": None, "cache_read_per_task": 1, "fresh_per_task": 2,
                "tasks": 3, "whose": "your Controllers'", "loop_per_task": 9, "remainder_per_task": 9,
                "rebuilt_per_task": 9, "rebuilt_tasks": 1, "without_loop": 0, "kept_before_the_rule": 0,
                "by_controller": {"claude-code": {"who": "Claude", "tasks": 1, "fresh_per_task": 2,
                                                  "cache_read_per_task": 1, "loop_per_task": 9, "without_loop": 0}}}
    assert summary._headline_sent(headline) == {
        "absent": 0, "approximate": True, "by_model": None, "cache_read_per_task": 1, "fresh_per_task": 2,
        "tasks": 3, "whose": "your Controllers'",
        "by_controller": {"claude-code": {"who": "Claude", "tasks": 1, "fresh_per_task": 2, "cache_read_per_task": 1}}}
    baseline = {"absent": 0, "by_model": None, "cache_read_per_task": 1, "fresh_per_task": 2, "latest": None,
                "subagents": None, "tasks": 1, "notes": ["kept here"], "loop_per_task": 2, "remainder_per_task": 0,
                "rebuilt_per_task": 0, "rebuilt_tasks": 0, "without_loop": 0, "kept_before_the_rule": 0}
    assert summary._baseline_sent(baseline) == {"absent": 0, "by_model": None, "cache_read_per_task": 1,
                                                "fresh_per_task": 2, "latest": None, "subagents": None, "tasks": 1}
