"""The Controller's figure is worked out once, at the close, and kept on the record (MEAS-7, the founder's
1 A of 2026-10-14, the speed round).

MEAS-7 as reworded: the figure is "worked out once from the Controller's kept session and the run records
when the task's window closes, at the merge or at `direct end`, and kept on the last attempt's record with
the version of Routemark that worked it out; the report, the summary and the console read the kept figure
and read no session for a task that has one. A task closed before this rule, or whose figure could not be
kept, is worked out at report time from the session while it is still there, as before. What a session
spent outside every window, and the sessions themselves, are read from the sessions still on the machine,
and the figure says over which." And unchanged: "The sum over tasks equals the Controller's usage inside
task windows", "An abandoned task has no figure."

Everything here is SYNTHETIC: a Claude Code session written under a temporary HOME where a Controller
keeps them, and run records written into a temporary state home through Routemark's own writer. The close
is `measure.account_of`, called as `record_on` calls it after a merge or a `direct end`; the report-time
reading is `measure.claude_usage`. Nothing reads the real `~/.claude` or `~/.routemark`.
"""

from __future__ import annotations

import copy
import os
import json
from pathlib import Path

import pytest

from routemark import controller_usage, judge, measure, state

A1, A2 = "20260929T100000-aaaaaa", "20260929T101500-aaaaab"
B1 = "20260929T100500-bbbbbb"
C1 = "20260929T104100-cccccc"
D1 = "20260929T105000-dddddd"
OPUS = "claude-opus-5-5"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A HOME and a state home of the test's own, the state home made by Routemark's own code."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    state.open_home()
    return tmp_path


def _turn(message_id, at, *, output=0, write=0, read=0, tools=(), version="2.1.40"):
    content = [{"type": "tool_use", "id": f"toolu_{message_id}_{n}", "name": name, "input": given}
               for n, (name, given) in enumerate(tools)] or [{"type": "text", "text": "ok"}]
    return {"type": "assistant", "sessionId": "s-1", "timestamp": at, "version": version,
            "message": {"id": message_id, "model": OPUS, "content": content,
                        "usage": {"input_tokens": 0, "output_tokens": output,
                                  "cache_creation_input_tokens": write, "cache_read_input_tokens": read}}}


def _session(home: Path, *turns, name="s-1.jsonl") -> Path:
    folder = home / ".claude" / "projects" / "-p"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": "2026-09-29T09:00:00.000Z",
              "message": {"role": "user", "content": "go"}}, *turns]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _attempt(run_id, started, *, session, began=None, after=None):
    """A delegated attempt whose first attempt was told its Controller's session (`_told_session`)."""
    record = {"run": run_id, "project": "/p", "started": started, "controller": "claude-code",
              "contract": {"task": f"The task of {run_id}.", "scope": ["a/"], "acceptance": ["it works"]}}
    if began:
        record["task"] = {"began": began, "estimate_tokens": 1000}
        record["controller_session"] = str(session)
        record["controller_session_told"] = True
    if after:
        record["after"] = after
    return record


def _direct(run_id, began, session):
    return {"run": run_id, "project": "/p", "started": began, "direct": {"controller": "claude-code", "began": began},
            "controller_session": str(session), "controller_session_told": True}


def _write(home: Path, records: dict) -> None:
    for run_id, account in records.items():
        folder = home / "state" / "runs" / run_id
        folder.mkdir(parents=True, exist_ok=True)
        judge._write(folder, account)


def _merged(record: dict, at: str) -> dict:
    return {**record, "merge": {"at": at, "commit": "0" * 40, "branch": "refs/heads/main"}}


def _two_overlapping_tasks(home):
    """X (A1 then A2) and Y (B1) in one Claude Code session, windows overlapping, one turn naming neither.

    X's window: 09:59:30 to its merge at 10:30. Y's: 10:04:50 to its merge at 10:40. The turn at 10:10
    names neither and is inside both, with an ODD count, so the remainder of the equal division falls to
    one task: the kept figures must put it on the same task the report-time reading does.
    """
    session = _session(
        home,
        _turn("m1", "2026-09-29T10:10:00.000Z", output=101, read=7),            # inside X and Y, names neither
        _turn("m2", "2026-09-29T10:20:00.000Z", output=40, write=10,
              tools=[("Bash", {"command": f"routemark judge --run {A2}"})]),  # X's exactly
        _turn("m3", "2026-09-29T10:21:00.000Z", output=5, write=3),             # its write follows m2: X's
        _turn("m4", "2026-09-29T10:35:00.000Z", output=30),                     # Y's alone
        _turn("m5", "2026-09-29T11:30:00.000Z", output=999),                    # outside every window
    )
    records = {
        A1: _attempt(A1, "2026-09-29T10:00:00+00:00", session=session, began="2026-09-29T09:59:30+00:00"),
        A2: _attempt(A2, "2026-09-29T10:15:00+00:00", session=session, after=A1),
        B1: _attempt(B1, "2026-09-29T10:05:00+00:00", session=session, began="2026-09-29T10:04:50+00:00"),
    }
    return session, records


FIGURE_KEYS = ("window", "by_model", "fresh", "cache_read", "exact", "alone", "shared", "subagents",
               "controller_versions", "loop", "remainder", "rebuilt", "study", "paused", "notes")


def _close(home, records, run_id, at) -> dict:
    """The close of the task whose last attempt is `run_id`: the merge is on the record, then `account_of`
    works out its cost, and the record is written as `record_on` writes it."""
    account = _merged(records[run_id], at)
    account["cost"] = measure.account_of(run_id, account, at)
    records[run_id] = account
    _write(home, {run_id: account})
    return account


def _without_kept_figures(records: dict) -> dict:
    """The same records as a task closed before this rule left them: no kept figure on any."""
    copied = copy.deepcopy(records)
    for account in copied.values():
        controller = (account.get("cost") or {}).get("controller")
        if isinstance(controller, dict):
            controller.pop("figure", None)
    return copied


# --- 1. kept at the close, equal to the report-time reading, number for number ----------------------


def test_the_figures_kept_at_two_closes_equal_the_report_time_reading_number_for_number(home):
    """X merges first, while Y is still open; then Y merges. Each close keeps its own task's row, and the
    two kept rows equal, key by key, what `claude_usage` works out from the same records once both have
    closed with the kept figures taken off (the reading as it was before this round)."""
    session, records = _two_overlapping_tasks(home)
    _write(home, records)

    x = _close(home, records, A2, "2026-09-29T10:30:00+00:00")
    kept_x = x["cost"]["controller"]["figure"]
    assert kept_x["fresh"] is not None, x["cost"]["controller"]
    y = _close(home, records, B1, "2026-09-29T10:40:00+00:00")
    kept_y = y["cost"]["controller"]["figure"]

    before = measure.claude_usage(_without_kept_figures(records))
    assert before["reading"] == "turns"
    rows = {row["run"]: row for row in before["tasks"]}
    for kept, run in ((kept_x, A1), (kept_y, B1)):
        for key in FIGURE_KEYS:
            assert kept[key] == rows[run][key], (key, kept[key], rows[run][key])
    # The odd turn's remainder went to one task, and to the same one both times: the sum over the kept
    # figures is the usage inside task windows, as MEAS-7 requires.
    [entry] = before["sessions"]
    assert kept_x["fresh"] + kept_y["fresh"] == entry["in_windows"]["fresh"] == 101 + 40 + 10 + 5 + 3 + 30
    # Shared: m1 (101, split 51/50), m2's cache write, which follows m1 (10, split 5/5), and m3's own output
    # (5, split 3/2); m3's write follows m2, X's exactly. The odd tokens fell to X, first by its run id.
    assert kept_x["shared"] == {"fresh": 51 + 5 + 3, "cache_read": 4} and kept_y["shared"] == {"fresh": 50 + 5 + 2,
                                                                                               "cache_read": 3}
    assert kept_x["exact"]["fresh"] == 40 + 3 and kept_y["alone"]["fresh"] == 30
    # The version that worked it out, and when it was kept, as records write times.
    assert set(kept_x) == set(FIGURE_KEYS) | {"routemark", "kept"}
    assert kept_x["routemark"] is None or controller_usage.a_version(kept_x["routemark"]) == kept_x["routemark"]
    assert measure._when(kept_x["kept"]) is not None
    assert kept_x["controller_versions"] == ["2.1.40"]


def test_a_task_with_a_kept_figure_is_read_from_its_record_and_opens_no_session(home, monkeypatch):
    """Once both tasks have kept their figures, the report-time reading opens no session file: the rows come
    off the records, say so, and the session's entry says why it was not read. The figure outlives the session."""
    session, records = _two_overlapping_tasks(home)
    _write(home, records)
    _close(home, records, A2, "2026-09-29T10:30:00+00:00")
    _close(home, records, B1, "2026-09-29T10:40:00+00:00")
    before = measure.claude_usage(_without_kept_figures(records))

    opened = []
    real = controller_usage.kept_or_read
    monkeypatch.setattr(controller_usage, "kept_or_read",
                        lambda what, path, read, **kw: (opened.append(str(path)), real(what, path, read, **kw))[1])
    session.unlink()  # Claude Code deletes its session logs after 30 days: the figure stays
    after = measure.claude_usage(records)

    assert opened == [], opened
    assert after["reading"] == "turns"
    rows_before = {row["run"]: row for row in before["tasks"]}
    for row in after["tasks"]:
        for key in FIGURE_KEYS[:-1]:
            assert row[key] == rows_before[row["run"]][key], key
        assert row["notes"][:-1] == rows_before[row["run"]]["notes"]
        assert row["notes"][-1].startswith("Kept on the record at the close by Routemark"), row["notes"]
        assert set(row) == set(rows_before[row["run"]]), "a kept row carries exactly the keys a read row does"
    assert after["headline"]["fresh_per_task"] == before["headline"]["fresh_per_task"]
    assert after["headline"]["approximate"] is True
    [entry] = after["sessions"]
    assert entry["session"] == str(session) and entry["controller"] == "claude-code" and entry["tasks"] == 2
    assert entry["reading"] is None
    assert entry["session_total"] is None and entry["in_windows"] is None and entry["subagent_files"] is None
    assert measure.EVERY_TASK_KEPT in entry["notes"], entry["notes"]
    assert any("1 session(s) were not opened" in note for note in after["notes"]), after["notes"]


def test_a_session_with_one_task_kept_and_one_not_is_read_once_for_both_and_the_kept_row_stands(home, monkeypatch):
    """Y closed before this rule (no kept figure); X kept one. The session is read once, over both tasks
    so that the turn they share is divided as before, and X's row is the kept one, not the read one."""
    session, records = _two_overlapping_tasks(home)
    _write(home, records)
    x = _close(home, records, A2, "2026-09-29T10:30:00+00:00")
    y = _close(home, records, B1, "2026-09-29T10:40:00+00:00")
    read_row = {row["run"]: row for row in measure.claude_usage(_without_kept_figures(records))["tasks"]}
    y["cost"]["controller"].pop("figure")
    _write(home, {B1: y})
    kept = copy.deepcopy(x["cost"]["controller"]["figure"])
    x["cost"]["controller"]["figure"]["fresh"] = kept["fresh"] + 1_000_000  # a kept figure is what is shown
    _write(home, {A2: x})

    calls = []
    real = measure.by_task
    monkeypatch.setattr(measure, "by_task", lambda *a, **k: (calls.append(a), real(*a, **k))[1])
    usage = measure.claude_usage(records)

    assert len(calls) == 1, "the session is read once for the group"
    rows = {row["run"]: row for row in usage["tasks"]}
    assert rows[A1]["fresh"] == kept["fresh"] + 1_000_000
    assert rows[B1]["fresh"] == read_row[B1]["fresh"] and rows[B1]["notes"] == read_row[B1]["notes"]
    [entry] = usage["sessions"]
    assert entry["reading"] == "turns" and entry["session_total"] is not None
    assert measure.EVERY_TASK_KEPT not in entry["notes"]


def test_a_kept_figure_of_the_wrong_shape_is_not_read_and_the_session_is(home):
    """A record is data. A figure whose numbers are not numbers, or whose version is not a short version,
    is not the figure the close keeps: the task is worked out from the session as before."""
    session, records = _two_overlapping_tasks(home)
    _write(home, records)
    x = _close(home, records, A2, "2026-09-29T10:30:00+00:00")
    y = _close(home, records, B1, "2026-09-29T10:40:00+00:00")
    honest = measure.claude_usage(_without_kept_figures(records))
    fresh = {row["run"]: row["fresh"] for row in honest["tasks"]}
    for spoil in (lambda f: f.update(fresh="12"), lambda f: f.update(routemark="not a version; see /etc"),
                  lambda f: f.update(by_model={"m": {"input": "x"}}), lambda f: f.update(shared=[1, 2]),
                  lambda f: f.update(controller_versions=["2.1.40", 7]), lambda f: f.update(kept="yesterday"),
                  lambda f: f.update(window={"from": None}), lambda f: f.update(notes="one")):
        spoiled = copy.deepcopy(records)
        spoil(spoiled[A2]["cost"]["controller"]["figure"])
        usage = measure.claude_usage(spoiled)
        rows = {row["run"]: row for row in usage["tasks"]}
        assert rows[A1]["fresh"] == fresh[A1], "a spoiled kept figure was shown"
        assert not any(note.startswith("Kept on the record") for note in rows[A1]["notes"])
        [entry] = usage["sessions"]
        assert entry["reading"] == "turns"
    assert measure.kept_figure(x) is not None and measure.kept_figure(y) is not None


# --- 2. what keeps no figure ------------------------------------------------------------------------


def test_an_abandoned_task_keeps_no_figure_but_shares_the_turns_it_held(home):
    """His words: an abandoned task has no figure. It is still read with the others at a close, so a turn
    it shares with a merged task is divided with it, as at report time."""
    session = _session(
        home,
        _turn("m1", "2026-09-29T10:43:00.000Z", output=100),  # inside the abandoned task's and Y's windows
    )
    records = {
        B1: _attempt(B1, "2026-09-29T10:05:00+00:00", session=session, began="2026-09-29T10:04:50+00:00"),
        C1: _attempt(C1, "2026-09-29T10:41:00+00:00", session=session, began="2026-09-29T10:40:50+00:00"),
    }
    _write(home, records)
    abandoned = {**records[C1], "abandoned": {"at": "2026-09-29T10:45:00+00:00"}}
    abandoned["cost"] = measure.account_of(C1, abandoned, "2026-09-29T10:45:00+00:00")
    assert "figure" not in abandoned["cost"]["controller"], abandoned["cost"]["controller"]
    records[C1] = abandoned
    _write(home, {C1: abandoned})

    y = _close(home, records, B1, "2026-09-29T10:50:00+00:00")
    kept = y["cost"]["controller"]["figure"]
    assert kept["fresh"] == 50 and kept["shared"]["fresh"] == 50
    rows = {row["run"]: row for row in measure.claude_usage(_without_kept_figures(records))["tasks"]}
    assert rows[B1]["fresh"] == 50


def test_a_direct_run_keeps_its_figure_at_direct_end(home):
    session = _session(
        home,
        _turn("m1", "2026-09-29T10:49:55.000Z", output=12, tools=[("Bash", {"command": "routemark direct begin"})]),
        _turn("m2", "2026-09-29T10:55:00.000Z", output=20, read=700),
    )
    record = _direct(D1, "2026-09-29T10:50:00+00:00", session)
    _write(home, {D1: record})
    ended = {**record, "ended": "2026-09-29T11:00:00+00:00"}
    ended["cost"] = measure.account_of(D1, ended, ended["ended"])
    kept = ended["cost"]["controller"]["figure"]
    assert kept["fresh"] == 32 and kept["cache_read"] == 700 and kept["window"]["opened"] == "direct begin"
    _write(home, {D1: ended})
    session.unlink()
    usage = measure.claude_usage({D1: ended})
    [row] = usage["direct"]
    assert row["fresh"] == 32 and row["ended_at"] == ended["ended"]
    assert usage["baseline"]["fresh_per_task"] == 32 and usage["baseline"]["cache_read_per_task"] == 700
    [entry] = usage["sessions"]
    assert measure.EVERY_TASK_KEPT in entry["notes"]


def test_where_no_session_is_read_nothing_is_kept_and_the_record_is_as_before(home):
    """A task delegated by hand (no --began, no --estimate) has no Controller figure at the merge, and so
    nothing to keep: its record is exactly what it was, and it is worked out at report time as before."""
    record = {"run": A1, "project": "/p", "started": "2026-09-29T10:00:00+00:00",
              "contract": {"task": "The task.", "scope": ["a/"], "acceptance": ["it works"]}}
    _write(home, {A1: record})
    cost = measure.account_of(A1, _merged(record, "2026-09-29T10:30:00+00:00"), "2026-09-29T10:30:00+00:00")
    assert "figure" not in cost["controller"]
    assert set(cost["controller"]) == {"name", "session", "tokens", "counters", "complete", "notes"}


def test_the_figure_never_stops_a_close(home, monkeypatch):
    """POL-4: a figure is never a reason to undo work. When keeping it fails, the cost is recorded as
    before and the controller part says the figure was not kept, in plain words."""
    session, records = _two_overlapping_tasks(home)
    _write(home, records)

    def broken(*args, **kwargs):
        raise RuntimeError("the reading broke sk-z9Y8x7W6v5U4t3S2z9Y8x7W6v5U4t3S2")

    monkeypatch.setattr(measure, "by_task", broken)
    x = _close(home, records, A2, "2026-09-29T10:30:00+00:00")
    controller = x["cost"]["controller"]
    assert "figure" not in controller and controller["tokens"] is not None
    said = " ".join(controller["notes"])
    assert "No figure was kept on this record" in said and "worked out at report time" in said, said
    assert "sk-z9Y8" not in said


# --- 3. the provisional end an open chain takes at another task's close -----------------------------


def test_by_task_takes_a_provisional_end_for_an_open_chain_as_an_argument_never_a_record_field(home):
    """`by_task` gives an open chain no window. At a close it is given one that ends at that moment, for
    the division of the turns it shares, and nothing of that chain is kept or shown: the row says so."""
    session, records = _two_overlapping_tasks(home)
    x = [(A1, records[A1]), (A2, _merged(records[A2], "2026-09-29T10:30:00+00:00"))]
    y = [(B1, records[B1])]  # open: no merge, no abandonment
    alone = measure.by_task(session, [x, y])
    assert alone["tasks"][1]["fresh"] is None and alone["tasks"][0]["shared"]["fresh"] == 0
    assert alone["tasks"][0]["alone"]["fresh"] == 101 + 10 + 5  # m1, m2's write and m3: X's alone
    until = measure._to_the_end_of_its_second(measure._when("2026-09-29T10:30:00+00:00"))
    divided = measure.by_task(session, [x, y], open_until=until)
    assert divided["tasks"][0]["shared"]["fresh"] == 59 and divided["tasks"][1]["shared"]["fresh"] == 57
    assert divided["tasks"][1]["window"]["to"] == until.isoformat()
    assert any("has not closed" in note for note in divided["tasks"][1]["notes"]), divided["tasks"][1]["notes"]
    assert "open_until" not in json.dumps(records), "a provisional end is never a record field"


# --- 4. the tasks that closed before the rule: kept once, at the first close after it (his 1 A) ---------


def _closed_before_the_rule(home, records, run_id, at) -> dict:
    """A task closed before this rule: its cost on the record names its session and keeps no figure."""
    account = _close(home, records, run_id, at)
    account["cost"]["controller"].pop("figure", None)
    records[run_id] = account
    _write(home, {run_id: account})
    return account


def _on_disk(home, run_id) -> dict:
    return json.loads((home / "state" / "runs" / run_id / "run.json").read_text())


def _a_direct_run_told(home, records, run_id, began, session) -> dict:
    record = _direct(run_id, began, session)
    records[run_id] = record
    _write(home, {run_id: record})
    return record


def test_the_first_close_after_the_upgrade_keeps_the_figures_of_the_tasks_closed_before_the_rule(home, capsys):
    """Decision 1 A (2026-10-15): two tasks of one session closed before the rule (no kept figure), and one
    open task of the same session. Closing the open task keeps the other two: each figure equal, number for
    number, to the report-time reading of the same records, with the version, the time and one note saying
    why it was kept later. The close says nothing of it."""
    session, records = _two_overlapping_tasks(home)
    _write(home, records)
    _closed_before_the_rule(home, records, A2, "2026-09-29T10:30:00+00:00")
    _closed_before_the_rule(home, records, B1, "2026-09-29T10:40:00+00:00")
    _a_direct_run_told(home, records, D1, "2026-09-29T10:50:00+00:00", session)
    assert measure.kept_figure(_on_disk(home, A2)) is None and measure.kept_figure(_on_disk(home, B1)) is None
    capsys.readouterr()

    ended = measure.end(D1, say=lambda line: print(line))

    assert measure.kept_figure(ended) is not None, "the closing task keeps its own figure as before"
    on_disk = {run: _on_disk(home, run) for run in (A1, A2, B1, D1)}
    kept_x, kept_y = measure.kept_figure(on_disk[A2]), measure.kept_figure(on_disk[B1])
    assert kept_x is not None and kept_y is not None, "the two tasks closed before the rule were not kept"
    before = measure.claude_usage(_without_kept_figures(on_disk))
    rows = {row["run"]: row for row in before["tasks"]}
    for kept, run in ((kept_x, A1), (kept_y, B1)):
        for key in FIGURE_KEYS[:-1]:
            assert kept[key] == rows[run][key], (key, kept[key], rows[run][key])
        assert kept["notes"] == [*rows[run]["notes"], measure.KEPT_LATER], kept["notes"]
        assert kept["routemark"] is None or controller_usage.a_version(kept["routemark"]) == kept["routemark"]
        assert measure._when(kept["kept"]) is not None
    [entry] = before["sessions"]
    [direct] = before["direct"]
    assert kept_x["fresh"] + kept_y["fresh"] + direct["fresh"] == entry["in_windows"]["fresh"]
    # Said at report time as kept, and the session opened for none of the three.
    after = measure.claude_usage(on_disk)
    assert all(measure.EVERY_TASK_KEPT in entry["notes"] for entry in after["sessions"]), after["sessions"]
    assert {row["run"] for row in after["tasks"]} == {A1, B1}
    assert capsys.readouterr() == ("", ""), "the keep said something"
    # The index's line of each kept task is current: a read parses no closed record again.
    from routemark import closed

    index = closed._read_index(home / "state")
    for run in (A1, A2, B1, D1):
        assert closed._as_it_stands(home / "state" / "runs" / run) == index.attempts[run][:2], run


def test_a_task_whose_session_is_gone_keeps_nothing_and_a_second_close_keeps_nothing_more(home):
    session, records = _two_overlapping_tasks(home)
    _write(home, records)
    _closed_before_the_rule(home, records, A2, "2026-09-29T10:30:00+00:00")
    gone = _closed_before_the_rule(home, records, B1, "2026-09-29T10:40:00+00:00")
    gone["cost"]["controller"]["session"] = str(session.with_name("gone.jsonl"))
    _write(home, {B1: gone})
    _a_direct_run_told(home, records, D1, "2026-09-29T10:50:00+00:00", session)
    measure.end(D1, say=lambda _: None)
    assert measure.kept_figure(_on_disk(home, A2)) is not None
    assert _on_disk(home, B1) == gone, "a task whose session is gone stays exactly as it is"

    as_written = {run: (home / "state" / "runs" / run / "run.json").read_bytes() for run in (A1, A2, B1, D1)}
    _a_direct_run_told(home, records, C1, "2026-09-29T11:20:00+00:00", session)
    measure.end(C1, say=lambda _: None)
    assert {run: (home / "state" / "runs" / run / "run.json").read_bytes() for run in as_written} == as_written


def test_the_keep_completes_with_the_home_read_only_and_says_nothing(home, capsys):
    if os.geteuid() == 0:
        pytest.skip("root writes through a read-only directory: nothing is refused")
    session, records = _two_overlapping_tasks(home)
    _write(home, records)
    _closed_before_the_rule(home, records, A2, "2026-09-29T10:30:00+00:00")
    _closed_before_the_rule(home, records, B1, "2026-09-29T10:40:00+00:00")
    _a_direct_run_told(home, records, D1, "2026-09-29T10:50:00+00:00", session)
    ended = {**records[D1], "ended": "2026-09-29T11:00:00+00:00"}
    ended["cost"] = measure.account_of(D1, ended, ended["ended"])
    _write(home, {D1: ended})
    state_home = home / "state"
    for run in (A1, A2, B1):
        (state_home / "runs" / run).chmod(0o500)
    state_home.chmod(0o500)
    try:
        measure.after_the_close(D1)
        assert measure.kept_figure(_on_disk(home, A2)) is None and measure.kept_figure(_on_disk(home, B1)) is None
    finally:
        state_home.chmod(0o700)
        for run in (A1, A2, B1):
            (state_home / "runs" / run).chmod(0o700)
    assert capsys.readouterr() == ("", "")


# --- 5. the close sees what the report would: one matching rule (the speed round's review, finding 2) ------


def test_an_open_task_the_report_would_match_by_directory_is_read_with_the_closing_task(home):
    """The first reviewer's scenario: X told its session; Y open at X's close and NOT told it (a Controller
    that sets no session variable). At report time Y is matched by the project's directory; at X's close it
    must be too, so the turn they share is divided at both closes and the sum is the usage inside the windows."""
    session, records = _two_overlapping_tasks(home)
    records[B1].pop("controller_session")
    records[B1].pop("controller_session_told")
    _write(home, records)

    x = _close(home, records, A2, "2026-09-29T10:30:00+00:00")
    kept_x = x["cost"]["controller"]["figure"]
    y = _close(home, records, B1, "2026-09-29T10:40:00+00:00")
    kept_y = y["cost"]["controller"]["figure"]
    assert y["cost"]["controller"]["session"] == x["cost"]["controller"]["session"], "Y was matched by directory"

    before = measure.claude_usage(_without_kept_figures(records))
    rows = {row["run"]: row for row in before["tasks"]}
    for kept, run in ((kept_x, A1), (kept_y, B1)):
        for key in FIGURE_KEYS:
            assert kept[key] == rows[run][key], (key, kept[key], rows[run][key])
    [entry] = before["sessions"]
    assert kept_x["fresh"] + kept_y["fresh"] == entry["in_windows"]["fresh"] == 101 + 40 + 10 + 5 + 3 + 30
    assert kept_x["shared"] == {"fresh": 51 + 5 + 3, "cache_read": 4}
