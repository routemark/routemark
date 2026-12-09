"""MEAS-10: a window on the record. `routemark report --from DAY --to DAY`.

The row, as the founder accepted it on 2026-12-08 ("Yes, all three"): "`routemark report` takes a first day
and a last day (`--from DAY`, `--to DAY`, either or both; a day is the machine's own local day), and every
count and figure it then gives rests only on the tasks that closed in that window: merged, abandoned, or
direct work ended. A task is placed whole, with every attempt it had, by the day it closed. A task still
open is in no window and is counted beside it. Every line that gives a figure over a window says the
window in the same line. With no window the report is the whole record, as before. ... A window changes
only what is shown: `routemark discover` reads the whole record, the summary a machine sends is the whole
history (TEAM-1), and no record is changed, removed or marked."

Everything here is SYNTHETIC: run records planted in a throwaway state home and one Controller session
under a throwaway HOME, as `tests/test_report_claude_usage.py` plants them. No harness, no provider, and
nothing reads the real `~/.claude` or `~/.routemark`.
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

from routemark import cli, credentials, report, state, summary  # noqa: E402
from routemark.errors import Problem  # noqa: E402

SYNTHETIC_KEY = "sk-ant-api03-" + "C" * 80
OPUS = "claude-opus-5-5"
TREE = "3f" * 20

# Task X: three attempts on three days (sent back on the 26th, broke on the 27th, merged on the 28th).
X1, X2, X3 = "20260926T100000-aaaaaa", "20260927T100000-aaaaab", "20260928T100000-aaaaac"
B1 = "20260929T100000-bbbbbb"  # merged on the 29th
C1 = "20260930T100000-cccccc"  # broke, abandoned on the 30th
D1 = "20260930T110000-dddddd"  # the Controller's own direct work, ended on the 30th
E1 = "20261001T100000-eeeeee"  # still open
F1 = "20261001T110000-ffffff"  # merged, with no readable closing time
# His yes to the words sheet, 2026-12-08: no printed line says "window" for the days.
WINDOW_WORDS = re.compile(r"\(closed [^)]*\)")


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A HOME and a state home of the test's own; the state home made the way Routemark makes it."""
    user = tmp_path / "user"
    user.mkdir()
    monkeypatch.setenv("HOME", str(user))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    state.open_home()
    return user


@pytest.fixture
def utc(monkeypatch):
    """The machine's zone is UTC for the test, and put back after it."""
    _in_zone(monkeypatch, "UTC")


def _in_zone(monkeypatch, zone: str) -> None:
    """The machine's zone for the test. monkeypatch puts TZ back after it, and `_zone_put_back` reads it again."""
    monkeypatch.setenv("TZ", zone)
    time.tzset()


@pytest.fixture(autouse=True)
def _zone_put_back():
    yield
    time.tzset()


def _keep(records: dict) -> None:
    runs = state.home() / "runs"
    for run_id, record in records.items():
        (runs / run_id).mkdir(parents=True)
        (runs / run_id / "run.json").write_text(json.dumps(record))


def _turn(message_id, at, output):
    return {"type": "assistant", "sessionId": "s-1", "timestamp": at,
            "message": {"id": message_id, "model": OPUS, "content": [{"type": "text", "text": "ok"}],
                        "usage": {"input_tokens": 0, "output_tokens": output,
                                  "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}}


def _session(home: Path, *turns) -> Path:
    folder = home / ".claude" / "projects" / "-p"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "s-1.jsonl"
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": "2026-09-26T09:00:00.000Z",
              "message": {"role": "user", "content": "go"}}, *turns]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _review(verdict, model="reviewer-model"):
    return {"verdict": verdict, "tree": TREE, "harness": "opencode", "model": model, "findings": [],
            "recorded": "2026-09-26T12:00:00+00:00"}


def _attempt(run_id, started, *, after=None, began=None, merged=None, abandoned=None, session=None,
             project="/p", exit_code=0, **facts):
    record = {"run": run_id, "project": project, "started": started, "ended": started,
              "harness": "opencode", "provider": "a-provider", "model": "a-model", "exit_code": exit_code,
              "session": "ses_1", "usage": {"input": 300, "output": 20, "cache": {"read": 900, "write": 0}},
              "contract": {"task": f"The task of {run_id}.", "scope": ["a/"], "acceptance": ["it works"]},
              **facts}
    if began:
        record["task"] = {"began": began, "kind": "docs"}
    if after:
        record["after"] = after
    if merged is not None:
        record["merge"] = {"at": merged, "commit": "0" * 40, "branch": "refs/heads/main", "cleared": [],
                           "accepted_checks": [], "waiver": None}
    if abandoned:
        record["abandoned"] = {"at": abandoned}
    if merged is not None or abandoned:
        record["cost"] = {"controller": {"name": "claude-code", "session": str(session) if session else None},
                          "delegate": {"usage": record["usage"], "attempts": 1, "reported": 1, "notes": []},
                          "notes": []}
    return record


def _direct(run_id, began, ended, session, project="/p"):
    record = {"run": run_id, "project": project, "started": began,
              "direct": {"controller": "claude-code", "began": began},
              "cost": {"controller": {"name": "claude-code", "session": str(session)}, "delegate": None,
                       "notes": []}}
    if ended:
        record["ended"] = ended
    return record


def _closed_and_dated(home) -> dict:
    """Task X (three attempts on three days), task B, task C (abandoned) and direct work D, one session."""
    session = _session(
        home,
        _turn("m1", "2026-09-28T10:20:00.000Z", 40),   # X's window
        _turn("m2", "2026-09-29T10:20:00.000Z", 70),   # B's window
        _turn("m3", "2026-09-30T10:20:00.000Z", 5),    # C's window
        _turn("m4", "2026-09-30T11:10:00.000Z", 20),   # D's window
    )
    x3 = _attempt(X3, "2026-09-28T10:00:00+00:00", after=X2, merged="2026-09-28T10:30:00+00:00",
                  session=session, adversarial_reviews=[_review("pass", "second-model")],
                  review=_review("pass"))
    x3["merge"]["cleared"] = [{"finding": "a synthetic finding"}]
    b1 = _attempt(B1, "2026-09-29T10:00:00+00:00", began="2026-09-29T09:59:30+00:00",
                  merged="2026-09-29T10:30:00+00:00", session=session, review=_review("pass"),
                  asked=[{"tool": "question", "question": "Which file?", "at": "2026-09-29T10:05:00+00:00"}],
                  questions=[{"number": 1, "at": "2026-09-29T10:06:00+00:00", "question": "Which one?",
                              "answered_at": "2026-09-29T10:07:00+00:00", "answer": "the first"}])
    b1["merge"]["waiver"] = {"by": "Sam", "why": "a synthetic reason"}
    records = {
        X1: _attempt(X1, "2026-09-26T10:00:00+00:00", began="2026-09-26T09:59:30+00:00",
                     review=_review("fail")),
        X2: _attempt(X2, "2026-09-27T10:00:00+00:00", after=X1, exit_code=1),
        X3: x3,
        B1: b1,
        C1: _attempt(C1, "2026-09-30T10:00:00+00:00", exit_code=1, abandoned="2026-09-30T10:40:00+00:00",
                     session=session),
        D1: _direct(D1, "2026-09-30T11:00:00+00:00", "2026-09-30T11:30:00+00:00", session),
    }
    _keep(records)
    return records


def _with_open_and_undated(home) -> dict:
    records = _closed_and_dated(home)
    more = {E1: _attempt(E1, "2026-10-01T10:00:00+00:00"),
            F1: _attempt(F1, "2026-10-01T11:00:00+00:00", merged="not a time")}
    _keep(more)
    return {**records, **more}


def _window(first=None, last=None) -> dict:
    return report.report(first=first, last=last)


def _machines_own(lines: list[str]) -> list[str]:
    """The lines that state a figure of the whole machine's, which no window narrows: the Controller's
    sessions' own totals and the reading's notes (`claude_usage.sessions`, `reading`, `notes`), and how many
    records could not be read (`left_out.unreadable_records`)."""
    return [line for line in lines
            if line.startswith(("  The Controller's session(s) read on this machine spent",
                                "  These counts may be incomplete: ", "  The machine's reading note."))
            or re.match(r"  [0-9]+ Controller session\(s\) on this machine were read for their own totals", line)
            or re.fullmatch(r"What was left out: [0-9]+ record\(s\) could not be read\.( \(closed .*\))?", line)]


def _figure_lines(lines: list[str]) -> list[str]:
    """The lines of `said` that give a count or figure over the window: every line but the headings and the
    delegates' own words, which give none, the whole machine's own lines, which no window narrows, and the
    report's first lines under a window, which say the days themselves."""
    headings = ("Routemark report for ", "Only tasks that closed ", "Not counted, because ",
                "Every delegated task, newest first:", "Projects (in the order",
                "Track record: advice", "  Keyed by the harness", "Reviewers, by the harness",
                "What delegates asked", "  " + B1 + "  opencode: It asked", "  " + B1 + ": It asked")
    machine = set(_machines_own(lines))
    return [line for line in lines if line.strip() and not line.startswith(headings)
            and line != report.measure.MOVED_IS_APPROXIMATE and line not in machine]


# --- 1. no window: the report as before --------------------------------------------------------------


def test_with_no_window_there_is_no_window_key_and_no_line_says_one(home, utc):
    _with_open_and_undated(home)
    told = report.report()
    assert "window" not in told
    assert report.report(None) == told
    lines = report.said(told)
    assert not [line for line in lines if WINDOW_WORDS.search(line)], lines


# --- 2. a window over every closing day: the whole record ------------------------------------------


def test_a_window_over_every_closing_day_is_the_whole_record_but_for_the_window_key(home, utc):
    _closed_and_dated(home)
    whole = report.report()
    windowed = _window(date(2026, 9, 28), date(2026, 9, 30))
    assert windowed.pop("window") == {"from": "2026-09-28", "to": "2026-09-30", "open": 0,
                                      "no_closing_time": 0}
    assert windowed == whole


# --- 3. a window that holds one task: every section rests on it alone -------------------------------


def test_a_window_holding_one_task_rests_every_section_on_that_task_alone(home, utc):
    _with_open_and_undated(home)
    told = _window(date(2026, 9, 29), date(2026, 9, 29))
    keys = set(told)
    assert told["window"] == {"from": "2026-09-29", "to": "2026-09-29", "open": 1, "no_closing_time": 1}
    assert told["project"] is None
    delegated = told["delegated"]
    assert (delegated["chains_total"], delegated["merged"], delegated["abandoned"], delegated["in_flight"],
            delegated["attempts_total"], delegated["attempts_of_finished_tasks"]) == (1, 1, 0, 0, 1, 1)
    assert delegated["merged_at_the_first_attempt"] == 1 and delegated["merged_after_more_than_one"] == 0
    assert delegated["abandoned_set_aside"] == 0
    assert delegated["attempts_per_merged_task"] == "1.00"
    assert [row["run"] for row in delegated["tasks"]] == [B1]
    assert delegated["merged_totals"]["tasks"] == 1
    assert delegated["merged_totals"]["tokens_moved_to_delegate"] == 320
    assert delegated["abandoned_totals"]["tasks"] == 0
    assert told["direct"] == {"total": 0, "ended": 0}
    assert told["failures"]["counted"] == 0  # X2 and C1 broke, on other days
    assert told["sent_back"]["counted"] == 0  # X1 was sent back, on another day
    assert told["routemark_or_contract"]["attempts"] == 1
    assert told["overrides"] == {"credential_findings_cleared": 0, "reviews_waived": 1,
                                 "failed_checks_accepted": 0}
    assert told["reviewers"]["reviews"] == 1 and told["reviewers"]["by_reviewer"][0]["model"] == "reviewer-model"
    assert [row["run"] for row in told["asked"]] == [B1]
    assert [row["run"] for row in told["questions"]] == [B1]
    rows = told["track_record"]["by_delegate"]
    assert len(rows) == 1 and rows[0]["tasks"] == 1 and rows[0]["attempts"] == 1
    assert rows[0]["merged"] == 1 and rows[0]["in_flight"] == 0
    assert told["left_out"]["no_cost_recorded"] == 0
    # A record that cannot be read has no closing day, so it is in no window and in every one: the count of
    # them is the machine's, said as "these counts may be incomplete" (there are none here).
    assert told["left_out"]["unreadable_records"] == 0
    assert told["projects"] == [{"project": "/p", "chains_total": 1, "merged": 1, "abandoned": 0, "in_flight": 0,
                                 "tokens_moved_to_delegate": 320, "tokens_moved_to_delegate_tasks": 1,
                                 "controller_estimate": None, "controller_estimate_tasks": 0}]
    usage = told["claude_usage"]
    assert [task["run"] for task in usage["tasks"]] == [B1]
    assert usage["headline"]["tasks"] == 1 and usage["headline"]["fresh_per_task"] == 70
    assert usage["direct"] == [] and usage["baseline"]["tasks"] == 0
    # `sessions`, `reading` and `notes` are about the machine's reading of its sessions, which is worked out
    # once over every readable record (a session is the machine's), exactly as a project's report keeps them.
    assert told["approximate"] == report.measure.MOVED_IS_APPROXIMATE
    assert keys == {"project", "delegated", "direct", "failures", "sent_back", "routemark_or_contract",
                    "overrides", "reviewers", "asked", "questions", "track_record", "left_out", "projects",
                    "claude_usage", "approximate", "window"}


# --- 4. the machine's own local day ---------------------------------------------------------------


def test_a_task_closed_at_three_in_the_morning_utc_on_the_first_is_in_the_month_before_west_of_utc(
        home, monkeypatch):
    session = _session(home, _turn("m1", "2026-10-01T02:50:00.000Z", 10))
    _keep({B1: _attempt(B1, "2026-10-01T02:40:00+00:00", merged="2026-10-01T03:00:00+00:00", session=session)})
    september, october = (date(2026, 9, 1), date(2026, 9, 30)), (date(2026, 10, 1), date(2026, 10, 31))
    _in_zone(monkeypatch, "America/New_York")
    assert _window(*september)["delegated"]["merged"] == 1
    assert _window(*october)["delegated"]["merged"] == 0
    _in_zone(monkeypatch, "UTC")
    assert _window(*september)["delegated"]["merged"] == 0
    assert _window(*october)["delegated"]["merged"] == 1


# --- 5. a task is placed whole by the day it closed -------------------------------------------------


def test_a_task_with_attempts_on_three_days_is_placed_whole_by_its_closing_day(home, utc):
    _closed_and_dated(home)
    on_its_day = _window(date(2026, 9, 28), date(2026, 9, 28))
    delegated = on_its_day["delegated"]
    assert delegated["chains_total"] == 1 and delegated["merged_after_more_than_one"] == 1
    assert delegated["attempts_total"] == 3
    assert on_its_day["sent_back"]["counted"] == 1 and on_its_day["failures"]["counted"] == 1
    assert on_its_day["reviewers"]["reviews"] == 3
    assert on_its_day["overrides"]["credential_findings_cleared"] == 1
    for earlier in (date(2026, 9, 26), date(2026, 9, 27)):
        told = _window(earlier, earlier)
        assert told["delegated"]["chains_total"] == 0 and told["delegated"]["attempts_total"] == 0
        assert told["sent_back"]["counted"] == 0 and told["failures"]["counted"] == 0
        assert told["reviewers"]["reviews"] == 0 and told["track_record"]["by_delegate"] == []


# --- 6. open, no closing time, and direct work ------------------------------------------------------


def test_open_and_undated_tasks_are_in_no_window_and_counted_beside_and_direct_work_by_its_end(home, utc):
    _with_open_and_undated(home)
    for first, last in ((None, None), (date(2026, 10, 1), None), (None, date(2026, 10, 1)),
                        (date(2000, 1, 1), date(2099, 12, 31))):
        if first is None and last is None:
            continue
        told = _window(first, last)
        runs = {row["run"] for row in told["delegated"]["tasks"]}
        assert E1 not in runs and F1 not in runs
        assert told["delegated"]["in_flight"] == 0
        assert told["window"]["open"] == 1 and told["window"]["no_closing_time"] == 1
    on_the_30th = _window(date(2026, 9, 30), date(2026, 9, 30))
    assert on_the_30th["direct"] == {"total": 1, "ended": 1}
    assert [row["run"] for row in on_the_30th["claude_usage"]["direct"]] == [D1]
    assert on_the_30th["claude_usage"]["baseline"]["tasks"] == 1
    assert _window(date(2026, 9, 29), date(2026, 9, 29))["direct"] == {"total": 0, "ended": 0}


@pytest.mark.parametrize("at", ["0001-01-01T00:00:00+14:00", "9999-12-31T23:59:59-12:00"])
def test_a_closing_time_at_the_edge_of_the_calendar_is_one_with_no_readable_closing_time(home, utc, at):
    """A damaged or hand-edited record whose closing time cannot be turned into the machine's own day is a
    task with no readable closing time: counted beside the window, never a traceback."""
    _keep({B1: _attempt(B1, "2026-09-29T10:00:00+00:00", merged=at)})
    told = _window(date(2026, 9, 1), None)
    assert told["window"]["no_closing_time"] == 1
    assert told["delegated"]["chains_total"] == 0


def test_unended_direct_work_is_open(home, utc):
    session = _session(home, _turn("m1", "2026-09-30T11:10:00.000Z", 20))
    _keep({D1: _direct(D1, "2026-09-30T11:00:00+00:00", None, session)})
    told = _window(date(2026, 9, 1), None)
    assert told["direct"] == {"total": 0, "ended": 0}
    assert told["window"]["open"] == 1


# --- 7. every figure line says the window -----------------------------------------------------------


@pytest.mark.parametrize("first, last, words", [
    (date(2026, 9, 28), date(2026, 9, 30), "(closed 2026-09-28 to 2026-09-30)"),
    (date(2026, 9, 28), None, "(closed on or after 2026-09-28)"),
    (None, date(2026, 9, 30), "(closed on or before 2026-09-30)"),
])
def test_under_a_window_every_figure_line_says_it(home, utc, first, last, words):
    _with_open_and_undated(home)
    told = _window(first, last)
    assert report.window_said(told["window"]) == words
    lines = report.said(told)
    figures = _figure_lines(lines)
    assert figures
    assert [line for line in figures if not line.endswith(" " + words)] == [], lines
    assert [line for line in lines if words in line and line not in figures] == []
    # The report's first lines under a window: the days once in full, then what is not counted, each only
    # when it is not zero. They say the days themselves, so the note is not added to them.
    assert lines[1] == "Only tasks that closed " + words[len("(closed "):-1].replace(
        "2026-09-28 to", "from 2026-09-28 to") + " are counted."
    assert lines[2:5] == ["Not counted, because still open: 1 task(s).",
                          "Not counted, because the record holds no closing time: 1 closed task(s).", ""], lines


def test_under_a_window_the_lines_of_the_whole_machine_do_not_say_the_window(home, utc):
    """What the Controller's sessions spent outside every window, how many were opened, the reading's own
    notes and the records that could not be read are the machine's, not the window's: those lines keep their
    words and carry no window; every line whose figure the window narrows still says it."""
    _with_open_and_undated(home)
    told = _window(date(2026, 9, 28), date(2026, 9, 30))
    words = report.window_said(told["window"])
    usage = told["claude_usage"]
    assert usage["sessions"], "the fixture's session is read, so its line is said"
    usage["sessions"].append({"reading": None, "session_total": None, "in_windows": None,
                              "notes": [report.measure.EVERY_TASK_KEPT]})
    told["left_out"]["unreadable_records"] = 2
    assert told["left_out"]["no_cost_recorded"] == 0
    lines = report.said(told)
    machine = _machines_own(lines)
    assert len(machine) == 4, lines
    assert [line for line in machine if WINDOW_WORDS.search(line)] == [], machine
    narrowed = [line for line in _figure_lines(lines) if line not in machine]
    assert narrowed and [line for line in narrowed if not line.endswith(" " + words)] == [], lines

    # The reading gave nothing although tasks merged in the window: its own notes are the machine's.
    failed = {**told, "claude_usage": {**usage, "reading": None, "tasks": [], "direct": [],
                                       "notes": ["The machine's reading note."]}}
    lines = report.said(failed)
    machine = _machines_own(lines)
    assert "  The machine's reading note." in machine
    assert [line for line in machine if WINDOW_WORDS.search(line)] == [], machine
    narrowed = [line for line in _figure_lines(lines) if line not in machine]
    assert [line for line in narrowed if not line.endswith(" " + words)] == [], lines


def test_a_report_for_one_project_under_a_window_says_it_too(home, utc, tmp_path):
    _closed_and_dated(home)
    told = report.report("/p", first=date(2026, 9, 29), last=date(2026, 9, 29))
    assert told["project"] == "/p" and told["window"]["from"] == "2026-09-29"
    assert [row["run"] for row in told["delegated"]["tasks"]] == [B1]
    lines = report.said(told)
    assert all(line.endswith(report.window_said(told["window"])) for line in _figure_lines(lines)), lines


# --- 8. a mistyped day ----------------------------------------------------------------------------


@pytest.mark.parametrize("typed", [
    ["--from", "yesterday"],
    ["--from", "2026-02-30"],
    ["--to", "2026-13-01"],
    ["--from", "2026-1-01"],
    ["--from", "20261101"],
    ["--from", "2026-11-03", "--to", "2026-11-02"],
    ["--from", "2026-11-01" + SYNTHETIC_KEY],
    ["--to", SYNTHETIC_KEY],
])
def test_a_mistyped_day_is_a_plain_sentence_and_nothing_is_read(tmp_path, monkeypatch, capsys, typed):
    monkeypatch.setenv("HOME", str(tmp_path / "user"))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))

    def read_nothing(*_):
        raise AssertionError("a record was read")

    monkeypatch.setattr(report, "_all_records", read_nothing)
    monkeypatch.setattr(report.measure, "claude_usage", read_nothing)
    for flags in ([], ["--json"], ["--project", str(tmp_path)]):
        assert cli.main(["report", *typed, *flags]) == 2
        said = capsys.readouterr()
        assert said.out == ""
        assert "YYYY-MM-DD" in said.err
        assert "routemark report --from 2026-11-01 --to 2026-11-30" in said.err
        for word in typed[1::2]:
            assert word not in said.err
        assert "sk-ant" not in said.err and "CCCC" not in said.err
    assert not (tmp_path / "state").exists()


def test_a_mistyped_day_is_a_problem_loud_and_retryable():
    """A Problem, which `cli.main` says through its one remover and ends with 2, as every Problem."""
    for first, last in (("yesterday", None), (None, "2026-02-30"), ("2026-11-03", "2026-11-02")):
        with pytest.raises(Problem) as raised:
            report.window_of(first, last)
        said = raised.value.message + raised.value.next_action
        assert "YYYY-MM-DD" in said and "routemark report --from 2026-11-01 --to 2026-11-30" in said
        assert not [word for word in (first, last) if word and word in said]


def test_the_window_holds_only_the_days_routemark_made(home, utc):
    _closed_and_dated(home)
    first, last = report.window_of("2026-09-28", "2026-09-30")
    assert (first, last) == (date(2026, 9, 28), date(2026, 9, 30))
    assert report.window_of(None, None) == (None, None)
    told = report.report(first=first, last=last)
    assert told["window"]["from"] == "2026-09-28" and told["window"]["to"] == "2026-09-30"
    assert credentials.redact_all(told) == told


def test_a_window_on_the_command_line_is_the_same_reading(home, utc, capsys):
    _closed_and_dated(home)
    assert cli.main(["report", "--from", "2026-09-29", "--to", "2026-09-29", "--json"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed == json.loads(json.dumps(_window(date(2026, 9, 29), date(2026, 9, 29))))
    assert cli.main(["report", "--to", "2026-09-29"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(line.endswith("(closed on or before 2026-09-29)") for line in lines), lines
    assert cli.main(["report", "--json"]) == 0
    assert "window" not in json.loads(capsys.readouterr().out)
    assert cli.main(["report", "--project", "/p", "--from", "2026-09-29", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["window"]["from"] == "2026-09-29"


# --- 9. discover and the summary read no window ---------------------------------------------------


def test_discover_and_the_summary_read_the_whole_record_whatever_window_was_used(home, utc, monkeypatch):
    _with_open_and_undated(home)
    project = Path("/p")
    before = (cli._worked(project), cli._controller_on(project), summary.document())
    calls = []
    real = report.report

    def spied(*args, **kwargs):
        calls.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(report, "report", spied)
    _window(date(2026, 9, 29), date(2026, 9, 29))
    calls.clear()
    after = (cli._worked(project), cli._controller_on(project), summary.document())
    assert all(not call.get("first") and not call.get("last") for call in calls), calls
    assert after[0] == before[0] and after[1] == before[1]
    differing = {key for key in before[2] if before[2][key] != after[2][key]}
    assert differing <= {"made"}, differing  # the summary's own time of making, which moves every call


# --- the words of the founder's yes of 2026-12-08, the window's words sheet -------------------------------


def test_a_count_beside_that_is_zero_is_not_printed(home, utc):
    """Rows 2: the two "not counted" lines are printed only when the count is not zero; the structure holds both."""
    _closed_and_dated(home)
    told = _window(date(2026, 9, 28), date(2026, 9, 30))
    assert (told["window"]["open"], told["window"]["no_closing_time"]) == (0, 0)
    lines = report.said(told)
    assert lines[1:3] == ["Only tasks that closed from 2026-09-28 to 2026-09-30 are counted.", ""], lines[:4]
    assert not [line for line in lines if line.startswith("Not counted")]


def test_no_printed_line_says_window_for_the_days(home, utc):
    """The one rule through the sheet: "window" in a printed line is a task's own stretch, as it was before."""
    _with_open_and_undated(home)
    whole, narrowed = report.said(report.report()), report.said(_window(date(2026, 9, 28), date(2026, 9, 30)))
    assert sum(line.count("window") for line in narrowed) == sum(line.count("window") for line in whole)


def test_no_direct_work_in_the_days_says_none_ended_in_them(home, utc):
    """Row 3: direct work measured outside the days is not "none measured on this machine"."""
    _closed_and_dated(home)
    measured = "No direct work has been measured on this machine"
    assert not [line for line in report.said(report.report()) if line.startswith(measured)]  # D1 ended on the 30th
    lines = report.said(_window(date(2026, 9, 29), date(2026, 9, 29)))
    assert ("No direct work ended in these days, so there is nothing measured to set beside it. "
            "(closed 2026-09-29 to 2026-09-29)") in lines, lines
    assert not [line for line in lines if line.startswith(measured)]


@pytest.mark.parametrize("first, last, said", [
    ("2026-9-1", None, "A day given to --from or --to is not written YYYY-MM-DD, or is not a real day."),
    ("2026-02-30", None, "A day given to --from or --to is not written YYYY-MM-DD, or is not a real day."),
    ("2026-11-30", "2026-11-01",
     "The day given to --from is after the day given to --to, so no day is between them."),
])
def test_a_mistyped_day_is_said_in_his_words(first, last, said):
    """Row 4."""
    with pytest.raises(Problem) as stopped:
        report.window_of(first, last)
    assert stopped.value.message == said
    assert stopped.value.next_action == ("Write each day as year, month and day, YYYY-MM-DD, for example: "
                                         "routemark report --from 2026-11-01 --to 2026-11-30")
