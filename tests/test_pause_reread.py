"""A session read again after an idle pause is in neither the figure nor the remainder (MEAS-7, the founder's "Yes, its
own line" and "Yes, as worded" of 2026-12-16).

Where the gap between two Controller turns outlived the cache life the session records, and when the cache ran out no
delegate was still working and no command or subagent of the Controller's was seen to be, the part of the next turn's
cache write that had been in the cache before the gap is `paused`, apart from `loop` and `remainder`. Where a delegate
was still working it stays in the figure, and where Routemark cannot tell it stays where the other rules put it.

Every session here is MADE, with made text, in pytest's own directory.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import measure

RUN, OTHER = "20260929T100000-aaaaaa", "20260929T100500-bbbbbb"
PROJECT = "/a-made-machine/work/p"  # exists nowhere, and names no test tool
DAY = "2026-09-29T"
DELEGATE = ("Bash", {"command": f"routemark delegate --project {PROJECT} --task /a-made-machine/x/t.toml"})
JUDGE = ("Bash", {"command": f"routemark judge --run {RUN}"})


def _turn(name, at, *, write=0, read=0, output=0, tool=None, back=None, life="1h", model="claude-opus-5-5"):
    usage = {"input_tokens": 0, "output_tokens": output, "cache_creation_input_tokens": write,
             "cache_read_input_tokens": read}
    if life is not None:
        usage["cache_creation"] = {"ephemeral_1h_input_tokens": write if life in ("1h", "both") else 0,
                                   "ephemeral_5m_input_tokens": write if life in ("5m", "both") else 0}
    content = ([{"type": "tool_use", "id": f"toolu_{name}", "name": tool[0], "input": tool[1]}] if tool
               else [{"type": "text", "text": "made words"}])
    lines = [{"type": "assistant", "sessionId": "s-1", "timestamp": f"{DAY}{at}.000Z",
              "message": {"id": name, "model": model, "content": content, "usage": usage}}]
    if back is not None:
        lines.append({"type": "user", "sessionId": "s-1", "timestamp": f"{DAY}{back}.000Z", "message": {
            "role": "user", "content": [{"type": "tool_result", "tool_use_id": f"toolu_{name}", "content": "done"}]}})
    return lines


def _session(tmp_path, *turns, name="session.jsonl") -> Path:
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": f"{DAY}09:00:00.000Z",
              "message": {"role": "user", "content": "go"}}, *(line for turn in turns for line in turn)]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _task(run=RUN, *, started="10:00:00", ended="10:10:00", merged="23:00:00", began="09:59:30"):
    record = {"run": run, "started": f"{DAY}{started}+00:00", "project": PROJECT,
              "task": {"began": f"{DAY}{began}+00:00"},
              "merge": {"at": f"{DAY}{merged}+00:00", "commit": "0" * 40, "branch": "refs/heads/main"}}
    if ended:
        record["ended"] = f"{DAY}{ended}+00:00"
    return [(run, record)]


def _direct(*, began="09:59:30", ended="23:00:00"):
    return [(RUN, {"run": RUN, "project": PROJECT, "started": f"{DAY}{began}+00:00",
                   "direct": {"began": f"{DAY}{began}+00:00"}, "ended": f"{DAY}{ended}+00:00"})]


def _only(path, chain):
    [task] = measure.by_task(path, [chain])["tasks"]
    return task


START = _turn("m1", "09:59:58", write=1000, output=50, tool=DELEGATE, back="10:00:03")
LOOKED = _turn("m2", "10:12:00", write=299_000, read=1000, output=10, tool=JUDGE, back="10:12:05")
BACK = _turn("m3", "12:30:00", write=305_000, read=10_000, output=20, tool=JUDGE, back="12:30:05")


def test_a_reread_after_an_idle_pause_is_in_neither_the_figure_nor_the_remainder(tmp_path):
    """The session held 300,000 tokens at 10:12; the delegate had ended at 10:10 and nobody was working when the
    hour's cache ran out at 11:12. The turn at 12:30 read 10,000 of them from a cache and wrote the other 290,000
    again: those are the pause's, and the 15,000 that were new stay in the figure."""
    task = _only(_session(tmp_path, START, LOOKED, BACK), _task())
    assert task["paused"] == {"tokens": 290_000, "pauses": 1}
    assert task["fresh"] == 1050 + 299_010 + 305_020
    assert task["loop"] == task["fresh"] - 290_000 - 1000, task  # 1000: the first turn's write, after nothing
    assert task["loop"] + task["remainder"] + task["paused"]["tokens"] == task["fresh"]
    said = " ".join(task["notes"])
    assert "290000 fresh tokens of it are session re-read after a pause (1 pause)" in said, said
    assert f"the other {task['remainder']} are turns in the window" in said, said


def test_a_delegate_still_working_when_the_cache_ran_out_keeps_the_reread_in_the_figure(tmp_path):
    """The delegate ran for 100 minutes: the hour's cache ran out waiting for it, and that is the cost of delegating."""
    waited = _turn("m2", "11:41:00", write=1500, output=10, tool=JUDGE, back="11:41:05")
    task = _only(_session(tmp_path, START, waited), _task(ended="11:40:00"))
    assert task["paused"] == {"tokens": 0, "pauses": 0}
    assert task["rebuilt"]["tokens"] == 1500 and task["loop"] == 50 + 1500 + 10


def test_a_delegate_that_ended_before_the_cache_ran_out_leaves_the_rest_to_the_pause(tmp_path):
    late = _turn("m2", "12:30:00", write=1500, output=10, tool=JUDGE, back="12:30:05")
    task = _only(_session(tmp_path, START, late), _task(ended="10:10:00"))
    assert task["paused"] == {"tokens": 1000, "pauses": 1}
    assert task["rebuilt"]["tokens"] == 500


def test_the_remainder_gives_up_a_pause_too(tmp_path):
    """A turn the table does not place is in the remainder; its re-read after a pause is in neither."""
    words = _turn("m2", "10:12:00", write=9000, read=1000, output=10)
    more = _turn("m3", "10:13:00", write=100, read=10_000, output=10)
    back = _turn("m4", "12:30:00", write=10_100, output=20)
    task = _only(_session(tmp_path, START, words, more, back), _task())
    assert task["paused"] == {"tokens": 10_100, "pauses": 1}
    assert task["remainder"] == task["fresh"] - task["loop"] - 10_100 >= 0


def test_the_controllers_own_direct_work_gives_up_a_pause_by_the_same_rule(tmp_path):
    read = ("Read", {"file_path": f"{PROJECT}/app.py"})
    task = _only(_session(tmp_path, _turn("m1", "10:00:00", write=5000, output=5, tool=read, back="10:00:01"),
                          _turn("m2", "12:00:00", write=5200, output=5, tool=read, back="12:00:01")), _direct())
    assert task["paused"] == {"tokens": 5000, "pauses": 1}
    assert task["loop"] + task["remainder"] == task["fresh"] - 5000


def test_a_turn_two_tasks_share_shares_its_pause(tmp_path):
    words = _turn("m2", "10:12:00", write=299_000, read=1000)
    path = _session(tmp_path, START, words, _turn("m3", "12:30:00", write=300_001))
    read = measure.by_task(path, [_task(), _task(OTHER, started="10:05:00", began="10:04:00")])
    one, two = read["tasks"]
    assert one["paused"] == two["paused"] == {"tokens": 150_000, "pauses": 1}
    for task in (one, two):
        assert task["loop"] + task["remainder"] + task["paused"]["tokens"] == task["fresh"]
    assert read["in_windows"]["fresh"] == one["fresh"] + two["fresh"]


@pytest.mark.parametrize("why, turns, chain", [
    ("the gap did not outlive the cache", [START, LOOKED, _turn("m3", "11:11:00", write=305_000)], _task()),
    ("the session states no cache life", [_turn("m1", "09:59:58", write=1000, tool=DELEGATE, back="10:00:03", life=None),
                                          _turn("m2", "12:30:00", write=1500, life=None)], _task()),
    ("one turn states two lives", [START, _turn("m2", "10:12:00", write=9000, read=1000, life="both"),
                                   _turn("m3", "12:30:00", write=9500)], _task()),
    ("the whole session was still in a cache", [START, LOOKED, _turn("m3", "12:30:00", write=900, read=300_000)],
     _task()),
    ("a command was still running", [START, _turn("m2", "10:12:00", write=9000, read=1000, back="12:29:00",
                                                  tool=("Bash", {"command": "make everything"})),
                                     _turn("m3", "12:30:00", write=10_500)], _task()),
    ("a command's result was never recorded", [START, _turn("m2", "10:12:00", write=9000, read=1000,
                                                            tool=("Bash", {"command": "make everything"})),
                                               _turn("m3", "12:30:00", write=10_500)], _task()),
    ("a background command ended after the cache ran out", [
        START, LOOKED, [{"type": "user", "sessionId": "s-1", "timestamp": f"{DAY}12:29:00.000Z",
                         "origin": {"kind": "task-notification"}, "message": {"role": "user", "content": "made"}}],
        BACK], _task()),
    ("the session was compacted in the gap", [
        START, LOOKED, [{"type": "system", "subtype": "compact_boundary", "sessionId": "s-1",
                         "timestamp": f"{DAY}12:29:00.000Z"}], BACK], _task()),
    ("another model answered", [START, LOOKED, _turn("m3", "12:30:00", write=305_000, model="claude-sonnet-5-5")],
     _task()),
    ("a run does not say when it ended", [START, LOOKED, BACK], _task(ended=None)),
])
def test_where_it_cannot_be_said_to_be_an_idle_pause_nothing_moves(tmp_path, why, turns, chain):
    task = _only(_session(tmp_path, *turns), chain)
    assert task["paused"] == {"tokens": 0, "pauses": 0}, why
    assert task["loop"] + task["remainder"] == task["fresh"], why


def test_a_question_waiting_for_the_user_is_not_the_controller_working(tmp_path):
    asked = _turn("m2", "10:12:00", write=9000, read=1000, tool=("AskUserQuestion", {"questions": []}), back="12:29:00")
    task = _only(_session(tmp_path, START, asked, _turn("m3", "12:30:00", write=10_500)), _task())
    assert task["paused"] == {"tokens": 10_000, "pauses": 1}


def test_a_five_minute_cache_runs_out_in_five_minutes(tmp_path):
    path = _session(tmp_path, START, _turn("m2", "10:12:00", write=9000, read=1000, life="5m"),
                    _turn("m3", "10:20:00", write=10_500, life="5m"))
    assert _only(path, _task())["paused"] == {"tokens": 10_000, "pauses": 1}


def test_a_subagent_working_when_the_cache_ran_out_keeps_the_reread_where_it_was(tmp_path):
    path = _session(tmp_path, START, LOOKED, BACK)
    _session(tmp_path, _turn("a1", "10:13:00", output=1), _turn("a2", "12:29:00", output=1),
             name="session/subagents/agent-a1.jsonl")
    assert _only(path, _task())["paused"] == {"tokens": 0, "pauses": 0}
    _session(tmp_path, _turn("b1", "10:13:00", output=1), _turn("b2", "10:20:00", output=1),
             name="session/subagents/agent-a1.jsonl")
    assert _only(path, _task())["paused"]["pauses"] == 1, "a subagent that had ended held the pause back"


@pytest.mark.parametrize("why, last", [
    ("its last command came back after the cache ran out", {"back": "12:29:00"}),
    ("its last command's result was never recorded", {}),
])
def test_a_subagents_last_command_is_its_work_too(tmp_path, why, last):
    path = _session(tmp_path, START, LOOKED, BACK)
    _session(tmp_path, _turn("a1", "10:13:00", output=1, tool=("Bash", {"command": "make everything"}), **last),
             name="session/subagents/agent-a1.jsonl")
    assert _only(path, _task())["paused"] == {"tokens": 0, "pauses": 0}, why


def test_a_subagent_that_cannot_be_read_is_not_taken_as_idle(tmp_path):
    path = _session(tmp_path, START, LOOKED, BACK)
    beside = tmp_path / "session" / "subagents"
    beside.mkdir(parents=True)
    (beside / "agent-a1.jsonl").write_text("not a session record\n")
    assert _only(path, _task())["paused"] == {"tokens": 0, "pauses": 0}


def test_an_error_line_with_no_counters_in_the_gap_does_not_hide_the_pause(tmp_path):
    """Claude Code writes a turn of its own with every counter 0 when an answer fails: nothing was cached by it."""
    failed = _turn("m2b", "10:14:00", model="<synthetic>")
    assert _only(_session(tmp_path, START, LOOKED, failed, BACK), _task())["paused"]["tokens"] == 290_000


def _figure(task) -> dict:
    return {**{key: task[key] for key in measure.FIGURE_KEYS}, "routemark": "0.1.7", "kept": f"{DAY}23:00:01+00:00"}


def test_the_kept_figure_carries_the_pause_and_one_kept_before_it_stays_as_it_was(tmp_path):
    figure = _figure(_only(_session(tmp_path, START, LOOKED, BACK), _task()))

    def read(given):
        return measure.kept_figure({"cost": {"controller": {"figure": given}}})
    assert read(figure) == figure and figure["paused"]["pauses"] == 1
    before = {key: value for key, value in figure.items() if key != "paused"}
    assert read(before) == before, "a figure kept before the rule on pauses is no longer read"
    for wrong in ("many", {"tokens": -1, "pauses": 1}, {"tokens": 1}, {"tokens": 1, "pauses": True}):
        assert read({**figure, "paused": wrong}) is None, wrong


def _row(fresh, loop, paused=None):
    return {"fresh": fresh, "cache_read": 0, "loop": loop, "remainder": 0, "rebuilt": None, "paused": paused,
            "by_model": {}, "controller": "claude-code", "notes": []}


def test_the_headline_and_the_baseline_say_the_pause_per_task_and_on_how_many():
    rows = [_row(100, 60, {"tokens": 40, "pauses": 2}), _row(10, 10, {"tokens": 0, "pauses": 0}), _row(10, 10)]
    for said in (measure.headline_of(rows), measure.baseline_of(rows)):
        assert said["paused_per_task"] == 13 and said["paused_tasks"] == 1
    assert measure.headline_of([])["paused_per_task"] is None
