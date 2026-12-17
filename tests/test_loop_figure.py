"""The figure on the record: `loop`, `remainder`, `rebuilt` and `study` per task (ROU-191; MEAS-7 as the founder
reworded it on 2026-10-21).

`measure.by_task` charges each turn inside a task's window to that task (`fresh`, which stays what it is: the
Controller's usage inside the window). Beside it, the delegation itself: `loop` is delegating + building + review
as the rule table places THIS task's charged turns (`tests/test_loop_rule.py`), a shared turn halved as `fresh`
halves it; `remainder` is `fresh` less `loop`, never negative; `rebuilt` the session written again after each
attempt's wait, tokens and minutes, or None; `study` the task's own cost before the first attempt, for `report`
alone. The kept figure carries the four; a figure kept before this rule has none and is still a figure.

Every session here is MADE, with made text, in pytest's own directory.
"""

from __future__ import annotations

import json
from pathlib import Path

from routemark import measure

A1, B1 = "20260929T100000-aaaaaa", "20260929T100500-bbbbbb"
# A made project path that exists nowhere: pytest's own directory has the word `pytest` in it, which says a
# shell command was running the result.
PROJECT = Path("/a-made-machine/work/p")
TASK_A = "Add the made child profile API: create, list, read, change and delete a child profile."


def _line(message_id, at, *, output=0, write=0, read=0, tools=(), result_at=None):
    content = [{"type": "tool_use", "id": f"toolu_{message_id}_{n}", "name": name, "input": given}
               for n, (name, given) in enumerate(tools)] or [{"type": "text", "text": "made thinking"}]
    lines = [{"type": "assistant", "sessionId": "s-1", "timestamp": at,
              "message": {"id": message_id, "model": "claude-opus-5-5", "content": content,
                          "usage": {"input_tokens": 0, "output_tokens": output,
                                    "cache_creation_input_tokens": write, "cache_read_input_tokens": read}}}]
    if result_at is not None:
        lines.append({"type": "user", "sessionId": "s-1", "timestamp": result_at,
                      "message": {"role": "user", "content": [
                          {"type": "tool_result", "tool_use_id": block["id"], "content": "done"}
                          for block in content if block["type"] == "tool_use"]}})
    return lines


def _transcript(tmp_path, *turns) -> Path:
    path = tmp_path / "session.jsonl"
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": "2026-09-29T09:00:00.000Z",
              "message": {"role": "user", "content": "go"}}]
    for turn in turns:
        lines += turn
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _record(run_id, started, *, ended=None, task=None, began=None, merged=None):
    record = {"run": run_id, "started": started, "project": str(PROJECT)}
    if ended:
        record["ended"] = ended
    if task:
        record["contract"] = {"task": task, "scope": ["backend/"], "acceptance": ["pytest passes"]}
    if began:
        record["task"] = {"began": began, "estimate_tokens": 10000}
    if merged:
        record["merge"] = {"at": merged, "commit": "0" * 40, "branch": "refs/heads/main"}
    return record


def _contract_toml(task):
    return f'task = """\n{task}\n"""\nscope = ["backend/"]\nacceptance = ["pytest passes"]\n'


def two_tasks(tmp_path):
    """A's window opens at m1 (its contract) and closes at 10:30; B's at --began 10:04:50, closing at 10:40.
    A1 ran 10:00 to 10:15; B1 ran 10:05 to 10:35."""
    read = ("Read", {"file_path": str(PROJECT / "app.py")})
    delegate = "routemark delegate --project /a-made-machine/work/p --task /a-made-machine/x/task-a.toml"
    session = _transcript(
        tmp_path,
        _line("m1", "2026-09-29T09:58:00.000Z", output=400, write=100,
              tools=[("Write", {"file_path": "/a-made-machine/x/task-a.toml", "content": _contract_toml(TASK_A)})]),
        _line("m2", "2026-09-29T09:59:58.000Z", output=50, write=10, tools=[("Bash", {"command": delegate})],
              result_at="2026-09-29T10:00:03.000Z"),
        _line("m3", "2026-09-29T09:59:59.000Z", output=30, write=7, tools=[read]),       # A: study
        _line("m4", "2026-09-29T10:05:00.000Z", output=20, write=9),                     # A and B: prose
        _line("m5", "2026-09-29T10:16:00.000Z", output=60, write=5000, tools=[read]),   # A: first after A1
        _line("m6", "2026-09-29T10:20:00.000Z", output=8, write=3, tools=[("Bash", {"command": "git status"})]),
        _line("m7", "2026-09-29T10:36:00.000Z", output=11, write=500, tools=[read]),    # B: first after B1
    )
    chains = [[(A1, _record(A1, "2026-09-29T10:00:00+00:00", ended="2026-09-29T10:15:00+00:00", task=TASK_A,
                            began="2026-09-29T09:59:30+00:00", merged="2026-09-29T10:30:00+00:00"))],
              [(B1, _record(B1, "2026-09-29T10:05:00+00:00", ended="2026-09-29T10:35:00+00:00",
                            began="2026-09-29T10:04:50+00:00", merged="2026-09-29T10:40:00+00:00"))]]
    return session, chains


def test_each_tasks_loop_is_its_charged_turns_placed_by_the_rule_table_and_the_remainder_is_the_rest(tmp_path):
    """A's loop: its contract (m1's own 400), the delegate that made A1 (m2's 50 and its write 10), m3's write
    7 (after the delegate), its half of m5's own 60 as review, its half of m5's write 5000 as the session written
    again after A1 (rebuilt), and its 2 of m6's write 3 (after review). Study: m3's own 30 and m4's write 9. The
    remainder is the rest of A's fresh tokens: m1's write (after nothing), its halves of m4 and m6, and study."""
    session, chains = two_tasks(tmp_path)
    a, b = measure.by_task(session, chains)["tasks"]
    assert a["window"]["opened"] == "contract"
    assert a["fresh"] == 400 + 100 + 50 + 10 + 30 + 7 + 10 + 9 + 30 + 2500 + 4 + 2
    assert a["loop"] == 400 + 50 + 10 + 7 + 30 + 2500 + 2, a
    assert a["study"] == 30 + 9, a
    assert a["remainder"] == a["fresh"] - a["loop"] == 100 + 10 + 4 + 30 + 9, a
    assert a["rebuilt"] == {"tokens": 2500, "minutes": 11}, a
    # B: its halves of m5 (review) and m6's write, and m7 whole: review and the session written again after B1.
    assert b["fresh"] == 10 + 30 + 2500 + 4 + 1 + 11 + 500
    assert b["loop"] == 30 + 1 + 11 + 500, b
    assert b["study"] == 0 and b["remainder"] == 10 + 2500 + 4, b
    assert b["rebuilt"] == {"tokens": 500, "minutes": 16}, b
    assert any("not the delegation" in note for note in a["notes"]), a["notes"]


def test_a_task_with_no_window_has_no_loop_and_a_task_read_turn_by_turn_always_has_one(tmp_path):
    session, chains = two_tasks(tmp_path)
    open_chain = [(B1, _record(B1, "2026-09-29T10:05:00+00:00", began="2026-09-29T10:04:50+00:00"))]
    a, b = measure.by_task(session, [chains[0], open_chain])["tasks"]
    assert b["fresh"] is None and b["loop"] is None and b["remainder"] is None and b["rebuilt"] is None
    assert b["study"] is None
    assert a["loop"] is not None and a["remainder"] is not None


def test_a_reading_that_placed_more_than_it_charged_is_no_split_and_says_so():
    """`loop` is never more than `fresh` by construction: should it be, the reading and the charge disagree, and
    a negative remainder is never shown as one. Both are None, and the row says so."""
    task = {**measure._a_task([(A1, {})]), "fresh": 100, "cache_read": 0, "loop": 150, "remainder": None,
            "notes": []}
    measure._the_split_said(task)
    assert task["loop"] is None and task["remainder"] is None
    assert any("placed more than it charged" in note for note in task["notes"]), task["notes"]


def test_the_kept_figure_carries_the_four_keys_and_an_old_one_without_them_is_still_a_figure(tmp_path):
    session, chains = two_tasks(tmp_path)
    a = measure.by_task(session, chains)["tasks"][0]
    figure = {key: a[key] for key in measure.FIGURE_KEYS}
    figure.update({"routemark": "0.1.0b48", "kept": "2026-09-29T10:30:01+00:00"})
    assert set(measure.FIGURE_KEYS) >= {"loop", "remainder", "rebuilt", "study"}
    account = {"cost": {"controller": {"figure": figure}}}
    assert measure.kept_figure(account) == figure
    old = {key: value for key, value in figure.items() if key not in ("loop", "remainder", "rebuilt", "study", "paused")}
    assert measure.kept_figure({"cost": {"controller": {"figure": old}}}) == old, "a figure kept before the rule"
    for spoil in (lambda f: f.update(loop="12"), lambda f: f.update(rebuilt={"tokens": 1}),
                  lambda f: f.update(remainder=-1), lambda f: f.update(remainder=None, loop=3)):
        spoiled = dict(figure)
        spoil(spoiled)
        assert measure.kept_figure({"cost": {"controller": {"figure": spoiled}}}) is None, spoiled


# --- a figure kept before the rule, and the headline (`claude_usage`, `headline_of`, `baseline_of`) ----------


def _under_the_controllers_home(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    folder = tmp_path / ".claude" / "projects" / "-a-made-machine-work-p"
    folder.mkdir(parents=True)
    return folder


def _kept_before_the_rule(session, chains) -> dict:
    """A's records as a close before this rule left them: the kept figure without the four keys."""
    a = measure.by_task(session, chains)["tasks"][0]
    old = {key: a[key] for key in measure.FIGURE_KEYS if key not in (*measure.THE_LOOPS_KEYS, "paused")}
    old.update({"routemark": "0.1.0b47", "kept": "2026-09-29T10:30:01+00:00"})
    (run_id, record), = chains[0]
    return {run_id: {**record, "cost": {"controller": {"name": "claude-code", "session": str(session),
                                                       "figure": old}}}}


def test_a_figure_kept_before_the_rule_is_worked_out_again_while_its_session_is_there(tmp_path, monkeypatch):
    folder = _under_the_controllers_home(tmp_path, monkeypatch)
    session, chains = two_tasks(folder)
    records = _kept_before_the_rule(session, chains)
    usage = measure.claude_usage(records)
    [row] = usage["tasks"]
    assert row["loop"] == 400 + 50 + 10 + 7 + 60 + 5000 + 3, row  # A alone now: nothing is shared
    assert row["remainder"] == row["fresh"] - row["loop"]
    assert any("kept before the rule" in note and "worked out again" in note for note in row["notes"]), row["notes"]
    assert usage["headline"]["loop_per_task"] == row["loop"] and usage["headline"]["without_loop"] == 0
    assert usage["headline"]["fresh_per_task"] == row["fresh"]


def test_a_figure_kept_before_the_rule_whose_session_is_gone_has_no_loop_and_says_what_was_kept(
        tmp_path, monkeypatch):
    folder = _under_the_controllers_home(tmp_path, monkeypatch)
    session, chains = two_tasks(folder)
    records = _kept_before_the_rule(session, chains)
    kept = records[A1]["cost"]["controller"]["figure"]
    session.unlink()
    usage = measure.claude_usage(records)
    [row] = usage["tasks"]
    assert row["fresh"] == kept["fresh"] and row["loop"] is None and row["remainder"] is None
    assert row["rebuilt"] is None and row["study"] is None
    assert measure.KEPT_BEFORE_THE_RULE in row["notes"], row["notes"]
    assert usage["headline"]["loop_per_task"] is None and usage["headline"]["without_loop"] == 1
    assert usage["headline"]["kept_before_the_rule"] == 1
    assert usage["headline"]["fresh_per_task"] == kept["fresh"]


def _row(fresh, loop=None, rebuilt=None, controller="claude-code"):
    return {"fresh": fresh, "cache_read": 0, "loop": loop, "remainder": None if loop is None else fresh - loop,
            "rebuilt": rebuilt, "study": 0, "shared": {"fresh": 0, "cache_read": 0}, "controller": controller,
            "by_model": {"m": {"input": 0, "output": fresh, "cache_write": 0, "cache_read": 0}}}


def test_the_headline_and_the_baseline_lead_with_the_loop_where_every_counted_task_has_one():
    rows = [_row(100, 40, {"tokens": 10, "minutes": 5}), _row(200, 60), _row(300, 80, {"tokens": 0, "minutes": 1})]
    headline = measure.headline_of(rows)
    assert headline["fresh_per_task"] == 200 and headline["loop_per_task"] == 60
    assert headline["remainder_per_task"] == (60 + 140 + 220 + 1) // 3 == 140
    assert headline["rebuilt_per_task"] == (10 + 0 + 0 + 1) // 3 == 3 and headline["rebuilt_tasks"] == 1
    assert headline["without_loop"] == 0 and headline["kept_before_the_rule"] == 0
    baseline = measure.baseline_of([{**row, "ended_at": "2026-09-29T11:00:00+00:00"} for row in rows])
    assert baseline["loop_per_task"] == 60 and baseline["without_loop"] == 0


def test_the_headline_leads_with_the_loop_over_the_tasks_that_have_one_and_counts_the_rest():
    """His A of 2026-10-29: the loop's mean over the counted tasks that have a reading, with how many have none
    and are left out, instead of "No figure" as soon as one counted task had none (the MacBook's Overview said
    "No figure" for good: 27 of its 36 Codex tasks kept their figure under b48 with no reading, and 22 have no
    rollout left to read again). `without_loop` is still the count left out; `tasks` still counts them."""
    rows = [_row(100, 40), _row(200), {**_row(300), "fresh": None}]
    headline = measure.headline_of(rows)
    assert headline["loop_per_task"] == 40 and headline["remainder_per_task"] == 60
    assert headline["rebuilt_per_task"] == 0 and headline["rebuilt_tasks"] == 0
    assert headline["without_loop"] == 1 and headline["tasks"] == 2 and headline["absent"] == 1
    assert headline["fresh_per_task"] == 150, "the usage inside the window is still over every counted task"


def test_the_headline_has_no_loop_figure_where_no_counted_task_has_a_reading():
    rows = [_row(100), _row(200), {**_row(300), "fresh": None}]
    headline = measure.headline_of(rows)
    assert headline["loop_per_task"] is None and headline["remainder_per_task"] is None
    assert headline["rebuilt_per_task"] is None and headline["rebuilt_tasks"] == 0
    assert headline["without_loop"] == 2 and headline["tasks"] == 2 and headline["absent"] == 1
