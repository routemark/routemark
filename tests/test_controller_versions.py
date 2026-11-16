"""The version a task was done as, read from the Controller's own session (CON-1, the founder, 2026-10-07).

His answer on where a Controller's version comes from: "Did its last task as", with its date, read
from the Controller's own session file, the one the report already opens for the Controller's usage
(exact, and true for the desktop app; nothing added to a run record). On his machine one session went
2.1.286, 2.1.288, 2.1.289 as the app updated itself, which is why this is a list.

Every row of `claude_usage`'s `tasks` and `direct` carries `controller_versions`: the distinct
versions named on the session lines charged to that task, each once, in the order of the TIME each
was LAST named, so the list's last entry is the version the task ended as (his one fact: "the version
it did its last task as"); an empty list when the session was read for the task and no charged line
named one; null when no figure was read for it at all. A Claude Code session names a version on each
line; a Codex session names one for the whole session, on its `session_meta` line.

A version is text out of a file the user's Controller wrote, and `routemark report --json` publishes
it, so it is read as narrowly as it can be: a short version shape and nothing else.

Everything here is SYNTHETIC: session files written under a temporary HOME, where a Controller keeps
them, and run records handed to the function or written into a throwaway state home. Nothing reads
the real `~/.claude`, `~/.codex` or `~/.routemark`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import cli, controller_usage, credentials, measure, report, state

from test_claude_usage import (  # noqa: F401  (helpers and fixtures)
    A1,
    A2,
    B1,
    C1,
    D1,
    E1,
    SYNTHETIC_KEY,
    _attempt,
    _direct,
    _session,
    _turn,
    home,
)
from test_console import snapshot

KEY = "controller_versions"


def said_as(version, turn: dict) -> dict:
    """A session line as Claude Code writes it: its own version at the top, beside `timestamp` and `message`."""
    return {**turn, "version": version}


def by_run(rows: list[dict]) -> dict:
    return {row["run"]: row for row in rows}


# --- the shape a version has, and nothing else ------------------------------------------


@pytest.mark.parametrize("said", ["2.1.289", "0.160.0", "2", "1.0", "10.20.30.40", "0.161.0-alpha.2",
                                  "0.161.0-beta.1", "1.0.0rc1", "0.1.0b21", "1.2.3-nightly"])
def test_a_short_version_is_taken_as_it_is_said(said):
    assert controller_usage.a_version(said) == said


@pytest.mark.parametrize("said", [
    None, 2, 2.1, True, ["2.1.289"], {"version": "2.1.289"},      # not text
    "", " ", "2.1.289 ", " 2.1.289", "2.1.289\n", "2.1\n289",       # not exactly a version
    "v2.1.289", "claude 2.1.289", "2.1.289 (Claude Code)", "codex-cli 0.160.0",
    "1!2.3", "2.1.289+local", "2.1.289-", "2.1.", ".1.2", "2..1", "1.2.3.4.5",
    "2.1.289-alpha.2.3", "2.1.289-ALPHA", "2.1.289-averyveryverylongtail", "1234567.0",
    "2.1.289;echo", "2.1.289/../x", "<b>2</b>", "2.1.289\x1b[31m",
    SYNTHETIC_KEY, "2.1.289-" + SYNTHETIC_KEY, "0." + "9" * 40,
])
def test_anything_else_is_no_version(said):
    assert controller_usage.a_version(said) is None


def test_a_version_the_remover_would_touch_is_no_version(monkeypatch):
    """Belt and braces, as for Routemark's own version file: what is printed is what the remover leaves alone."""
    assert controller_usage.a_version("2.1.289") == "2.1.289"
    monkeypatch.setattr(credentials, "redact", lambda text: text.replace("289", "[removed]"))
    assert controller_usage.a_version("2.1.289") is None
    assert controller_usage.a_version("2.1.288") == "2.1.288"


# --- a Claude Code session: a version on every line --------------------------------------


def one_task(home, *turns, **facts):
    """One merged task, 10:15 to 10:30, in a session of these turns."""
    session = _session(home, *turns)
    return session, {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                                  session=session, **facts)}


def test_a_session_that_updated_itself_gives_each_version_once_in_the_order_each_was_last_named(home):
    """The session went 2.1.286, 2.1.288, 2.1.289 and then back to 2.1.288 for its last line: the task
    ended as 2.1.288, so that is the list's last entry, and each version is there once."""
    _, records = one_task(
        home,
        said_as("2.1.286", _turn("m1", "2026-09-29T10:16:00.000Z", output=10)),
        said_as("2.1.286", _turn("m2", "2026-09-29T10:17:00.000Z", output=10)),
        said_as("2.1.288", _turn("m3", "2026-09-29T10:20:00.000Z", output=10)),
        said_as("2.1.289", _turn("m4", "2026-09-29T10:25:00.000Z", output=10)),
        said_as("2.1.288", _turn("m5", "2026-09-29T10:26:00.000Z", output=10)),
    )
    [task] = measure.claude_usage(records)["tasks"]
    assert task["fresh"] == 50
    assert task[KEY] == ["2.1.286", "2.1.289", "2.1.288"]


def test_a_line_with_no_readable_time_keeps_the_order_the_reading_meets_it():
    """The one rule, asked directly. No window holds a line without a time, so `by_task` charges none
    today; a reading that did would place it with the latest line met before it, and not first."""
    def at(clock):
        return measure._when(f"2026-09-29T{clock}:00+00:00")

    listed = measure._each_once_as_last_named
    assert listed([]) == []
    assert listed([(at("10:20"), "2.1.289"), (None, "2.1.288"), (at("10:10"), "2.1.286")]) == [
        "2.1.286", "2.1.289", "2.1.288"]
    assert listed([(None, "2.1.288"), (at("10:10"), "2.1.286")]) == ["2.1.288", "2.1.286"]
    # A version named again on a line with no time is met last, so it is listed last.
    assert listed([(at("10:10"), "2.1.288"), (at("10:20"), "2.1.289"), (None, "2.1.288")]) == [
        "2.1.289", "2.1.288"]


def test_only_the_lines_charged_to_a_task_name_its_versions(home):
    session = _session(
        home,
        said_as("2.1.280", _turn("m0", "2026-09-29T09:30:00.000Z", output=1)),    # before every window
        said_as("2.1.286", _turn("m1", "2026-09-29T10:02:00.000Z", output=10)),   # A's alone
        said_as("2.1.288", _turn("m2", "2026-09-29T10:20:00.000Z", output=10)),   # A's and B's: shared
        said_as("2.1.289", _turn("m3", "2026-09-29T10:35:00.000Z", output=10)),   # B's alone
        said_as("2.1.290", _turn("m4", "2026-09-29T10:55:00.000Z", output=10)),   # the direct run's
        said_as("2.1.291", _turn("m5", "2026-09-29T11:30:00.000Z", output=1)),    # after every window
    )
    records = {
        A1: _attempt(A1, "2026-09-29T10:00:00+00:00", merged="2026-09-29T10:30:00+00:00", session=session),
        B1: _attempt(B1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:40:00+00:00", session=session),
        D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session),
    }
    usage = measure.claude_usage(records)
    tasks = by_run(usage["tasks"])
    assert tasks[A1][KEY] == ["2.1.286", "2.1.288"]
    assert tasks[B1][KEY] == ["2.1.288", "2.1.289"]
    [direct] = usage["direct"]
    assert direct[KEY] == ["2.1.290"], "a direct run is a task too, and its row says the same"


def test_a_lines_cache_write_charged_to_the_task_before_names_its_version_there_too(home):
    """A turn's cache write goes where the turn before it went (`by_task`). A line that puts a write
    on a task is charged to that task, so its version is one the task was done as; a line with no
    write puts nothing there."""
    def judging(message_id, at, run_id, version, **counted):
        turn = said_as(version, _turn(message_id, at, **counted))
        turn["message"]["content"] = [{"type": "tool_use", "id": f"call-{message_id}", "name": "Bash",
                                       "input": {"command": f"routemark judge --run {run_id}"}}]
        return turn

    def together(*turns):
        session = _session(home, *turns)
        return {A1: _attempt(A1, "2026-09-29T10:00:00+00:00", merged="2026-09-29T10:30:00+00:00",
                             session=session),
                B1: _attempt(B1, "2026-09-29T10:00:00+00:00", merged="2026-09-29T10:30:00+00:00",
                             session=session)}

    with_a_write = by_run(measure.claude_usage(together(
        judging("m1", "2026-09-29T10:10:00.000Z", A1, "2.1.286", output=10),
        judging("m2", "2026-09-29T10:11:00.000Z", B1, "2.1.288", output=10, write=500)))["tasks"])
    assert with_a_write[A1]["fresh"] == 10 + 500 and with_a_write[B1]["fresh"] == 10
    assert with_a_write[A1][KEY] == ["2.1.286", "2.1.288"] and with_a_write[B1][KEY] == ["2.1.288"]

    without = by_run(measure.claude_usage(together(
        judging("m1", "2026-09-29T10:10:00.000Z", A1, "2.1.286", output=10),
        judging("m2", "2026-09-29T10:11:00.000Z", B1, "2.1.288", output=10)))["tasks"])
    assert without[A1][KEY] == ["2.1.286"] and without[B1][KEY] == ["2.1.288"]


def test_a_session_read_whose_lines_name_no_version_is_an_empty_list(home):
    _, records = one_task(home, _turn("m1", "2026-09-29T10:20:00.000Z", output=10))
    [task] = measure.claude_usage(records)["tasks"]
    assert task["fresh"] == 10 and task[KEY] == []


def test_a_task_with_no_figure_has_no_list(home):
    session, records = one_task(home, said_as("2.1.289", _turn("m1", "2026-09-29T10:20:00.000Z", output=10)))
    records[E1] = _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00",
                           session=session.parent / "gone.jsonl")
    # No session on its record, none recorded for its project, none being written at 08:20 (the session
    # here was begun at 09:00): nothing is found for it at report time either, so it has no figure.
    records[B1] = _attempt(B1, "2026-09-29T08:20:00+00:00", merged="2026-09-29T08:30:00+00:00",
                           project="/elsewhere")
    records[B1]["cost"] = {"controller": {"name": None, "session": None}}
    records[D1] = _direct(D1, "2026-09-29T09:40:00+00:00", "2026-09-29T09:50:00+00:00",
                          session.parent / "gone.jsonl")
    usage = measure.claude_usage(records)
    tasks = by_run(usage["tasks"])
    assert tasks[A1][KEY] == ["2.1.289"]
    for run_id in (E1, B1):
        assert tasks[run_id]["fresh"] is None and tasks[run_id][KEY] is None, "absent is not an empty list"
    [direct] = usage["direct"]
    assert direct["fresh"] is None and direct[KEY] is None


def test_every_row_of_tasks_and_direct_carries_the_key(home):
    from test_claude_usage import _one_session

    _, records = _one_session(home)
    usage = measure.claude_usage(records)
    rows = usage["tasks"] + usage["direct"]
    assert len(rows) == 3
    for row in rows:
        assert KEY in row and row[KEY] == [], row["run"]


def test_a_subagents_lines_name_their_versions_too_each_by_its_own_time(home):
    session, records = one_task(home, said_as("2.1.288", _turn("m1", "2026-09-29T10:20:00.000Z", output=10)))
    folder = session.parent / session.stem / "subagents"
    folder.mkdir(parents=True)
    lines = [said_as("2.1.288", _turn("s1", "2026-09-29T10:21:00.000Z", output=5)),
             said_as("2.1.289", _turn("s2", "2026-09-29T10:22:00.000Z", output=5)),
             said_as("2.1.290", _turn("s3", "2026-09-29T11:22:00.000Z", output=5))]  # outside the window
    (folder / "agent-one.jsonl").write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    [task] = measure.claude_usage(records)["tasks"]
    assert task["subagents"]["fresh"] == 10
    assert task[KEY] == ["2.1.288", "2.1.289"]


def test_a_message_repeated_once_per_content_block_names_its_version_once(home):
    """Claude Code repeats a message's line once per content block, under one `message.id`."""
    first = said_as("2.1.288", _turn("m1", "2026-09-29T10:20:00.000Z", output=10))
    again = {key: value for key, value in first.items() if key != "version"}  # a repeat that names none
    _, records = one_task(home, first, again)
    [task] = measure.claude_usage(records)["tasks"]
    assert task["fresh"] == 10 and task[KEY] == ["2.1.288"]


# --- read as narrowly as it can be ---------------------------------------------------------


@pytest.mark.parametrize("said", [SYNTHETIC_KEY, "2.1.289 " + SYNTHETIC_KEY, "2.1.289-" + SYNTHETIC_KEY,
                                  "export PASSWORD=Qm7vX2pL9zR4tW8kHy3N", "2.1.289\x1b[31m", 289,
                                  ["2.1.289"], {"is": "2.1.289"}, None])
def test_a_version_that_is_not_one_is_not_listed(home, said):
    session, records = one_task(home,
                                said_as(said, _turn("m1", "2026-09-29T10:20:00.000Z", output=10)),
                                said_as("2.1.289", _turn("m2", "2026-09-29T10:21:00.000Z", output=10)))
    read = measure.by_task(session, [[(A1, records[A1])]])
    assert read["tasks"][0][KEY] == ["2.1.289"], "before anything is redacted: it was never taken"
    usage = measure.claude_usage(records)
    [task] = usage["tasks"]
    assert task["fresh"] == 20 and task[KEY] == ["2.1.289"]
    assert SYNTHETIC_KEY not in json.dumps(usage)


# --- a Codex session: one version for the whole session ------------------------------------


def a_rollout(home: Path, meta: dict, name="rollout-2026-09-29T10-00-00-x.jsonl") -> Path:
    """A Codex rollout whose first line is its `session_meta`, with one usage record at 10:20."""
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    folder.mkdir(parents=True, exist_ok=True)
    rollout = folder / name
    rollout.write_text("\n".join(json.dumps(line) for line in [
        {"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z", "payload": meta},
        {"ordinal": 1, "type": "token_usage_record", "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 400, "output_tokens": 40,
                                                               "cached_input_tokens": 250}}},
    ]) + "\n")
    return rollout


def codex_records(rollout: Path) -> dict:
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=rollout, name="codex"),
               D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", rollout)}
    records[D1]["cost"]["controller"]["name"] = "codex"
    return records


def test_a_codex_tasks_list_is_the_one_version_its_session_names(home):
    usage = measure.claude_usage(codex_records(a_rollout(home, {"cwd": "/p", "cli_version": "0.160.0"})))
    [task] = usage["tasks"]
    assert task["fresh"] == 190 and task[KEY] == ["0.160.0"]
    [direct] = usage["direct"]
    assert direct[KEY] == ["0.160.0"]


@pytest.mark.parametrize("meta", [{"cwd": "/p"}, {"cwd": "/p", "cli_version": SYNTHETIC_KEY},
                                  {"cwd": "/p", "cli_version": "codex-cli 0.160.0"},
                                  {"cwd": "/p", "cli_version": 160}, {"cwd": "/p", "cli_version": None}])
def test_a_codex_session_that_names_no_version_gives_an_empty_list(home, meta):
    rollout = a_rollout(home, meta)
    assert controller_usage.codex_version(rollout) is None
    usage = measure.claude_usage(codex_records(rollout))
    [task] = usage["tasks"]
    assert task["fresh"] == 190 and task[KEY] == []
    assert SYNTHETIC_KEY not in json.dumps(usage)


def test_a_codex_task_with_no_figure_has_no_list(home):
    rollout = a_rollout(home, {"cwd": "/p", "cli_version": "0.160.0"})
    read = measure.by_task(rollout, [[(A1, _attempt(A1, "2026-09-29T10:15:00+00:00",
                                                    merged="2026-09-29T10:30:00+00:00"))],
                                     [(B1, _attempt(B1, "2026-09-29T10:35:00+00:00"))]])
    merged, unfinished = read["tasks"]
    assert merged["fresh"] == 190 and merged[KEY] == ["0.160.0"]
    assert unfinished["fresh"] is None and unfinished[KEY] is None, "its window has no end: nothing was read"


def test_the_version_is_the_session_meta_lines_and_no_other_lines(home):
    rollout = a_rollout(home, {"cwd": "/p"})
    with rollout.open("a") as more:
        more.write(json.dumps({"ordinal": 2, "type": "event", "payload": {"cli_version": "9.9.9"}}) + "\n")
    assert controller_usage.codex_version(rollout) is None


def test_a_codex_session_is_asked_its_version_as_a_plain_file_never_through_a_link(home):
    rollout = a_rollout(home, {"cwd": "/p", "cli_version": "0.160.0"})
    assert controller_usage.codex_version(rollout) == "0.160.0"
    link = rollout.parent / "rollout-a-link.jsonl"
    link.symlink_to(rollout)
    assert controller_usage.codex_version(link) is None
    assert controller_usage.codex_version(rollout.parent) is None
    assert controller_usage.codex_version(rollout.parent / "not-there.jsonl") is None


# --- command output, never a field on a record (Q-21); the printed words do not change ------


@pytest.fixture
def kept(home, monkeypatch, tmp_path):
    """A state home of the test's own beside the HOME, with one merged task and one direct run in it."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    session = _session(home,
                       said_as("7.7.701", _turn("m1", "2026-09-29T10:20:00.000Z", output=10)),
                       said_as("7.7.702", _turn("m2", "2026-09-29T10:55:00.000Z", output=10)))
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=session),
               D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session)}
    runs = state.open_home() / "runs"
    for run_id, record in records.items():
        (runs / run_id).mkdir(parents=True)
        (runs / run_id / "run.json").write_text(json.dumps(record))
    return records


def test_report_json_publishes_it_and_no_record_is_written_or_changed(kept, home, capsys):
    before = snapshot(state.home()), snapshot(home)
    assert cli.main(["report", "--json"]) == 0
    usage = json.loads(capsys.readouterr().out)["claude_usage"]
    assert [row[KEY] for row in usage["tasks"]] == [["7.7.701"]]
    assert [row[KEY] for row in usage["direct"]] == [["7.7.702"]]
    assert report.report(None)["claude_usage"]["tasks"][0][KEY] == ["7.7.701"]
    assert (snapshot(state.home()), snapshot(home)) == before, "reading a version wrote something"
    for run_id in kept:
        record = (state.home() / "runs" / run_id / "run.json").read_text()
        assert json.loads(record) == kept[run_id]
        assert KEY not in record and "7.7.70" not in record, "a version is command output, never on a record"


def test_the_words_routemark_report_prints_for_a_person_do_not_change(kept, capsys, monkeypatch):
    assert cli.main(["report"]) == 0
    with_versions = capsys.readouterr().out
    assert "own cost of delegating" in with_versions, "the figure these lines were read for is not in what was printed"
    assert "7.7.70" not in with_versions
    # The same report over the same session read with no version taken off any line: word for word.
    monkeypatch.setattr(controller_usage, "a_version", lambda said: None)
    assert cli.main(["report"]) == 0
    assert capsys.readouterr().out == with_versions
