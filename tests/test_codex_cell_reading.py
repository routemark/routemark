"""ROU-194, the founder's B of 2026-10-24: a Codex Desktop Controller's cost of delegating, read from the `cmd`
string of each `exec_command` call in its cells, and nothing else in a cell.

His words: "ROU-194: B, reading only the cmd literal of exec_command. Record it; the build is a round of its own
with a test per shape and the words on a sheet first." The sheet is `docs/reviews/cell-reading-2026-10-24/WORDS.md`;
each test below is one of its section 4's thirteen shapes, or a pin for one of its rows. Shape 14 (a regex literal)
and the narrowed count of row 2 are the fix pass's, on his yes of 2026-10-25 to Codex's findings 1 and 3.

Everything here is a SYNTHETIC rollout written into pytest's own temporary directory, built by shape: its cells
are made JavaScript carrying synthetic run ids and made paths. Nothing reads `~/.codex`, and nothing of a real
rollout's content is in this file.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import controller_usage, measure, report, state, summary
from test_codex_turns import _at, _context, _exec, _meta, _output, _rollout, _usage
from test_measure_by_task import A1, A2, TASK_A, _contract, _record, _task_a

HOME = "/private/tmp/no-such-state-home"
ROOT = Path("/private/tmp/no-such-project")

# Row 1's sentence and row 2's, in full, as the sheet words them.
ROW_1 = ("This Controller runs its commands inside a code cell. Routemark reads the command string each cell hands "
         "its shell, itself or through a function the session stored earlier, and nothing else in the cell, so a turn "
         "is placed by that command as a shell turn is. A command written inside a quoted block of that string, or in "
         "a part of the cell that did not run, is read as run: where that happens, the cost of delegating reads high. "
         "A command built from a variable is not read: where that happens, it reads low.")
ROW_2 = ("1 cell(s) handed their shell a command Routemark could not read as text (a string built from a "
         "variable), and placed nothing.")
OLD_CELL = ("This Controller runs its commands inside a code cell, which Routemark does not read, so no turn is "
            "placed as the delegation and the cost of delegating is absent.")


def _call(cmd_source: str, before: str = "", after: str = ",yield_time_ms:1000,max_output_tokens:6000") -> str:
    """One `exec_command` call as a cell writes it, its `cmd` value given as JavaScript source."""
    return f"let r=await tools.exec_command({{{before}cmd:{cmd_source}{after}}});\nif(r.output)text(r.output);\n"


def _js(text: str) -> str:
    """A double-quoted JavaScript literal holding `text`, written the way JSON writes a string."""
    return json.dumps(text)


def _one_turn(tmp_path: Path, cell: str, name: str = "x") -> dict:
    """The one turn of a rollout whose one model answer ran this cell."""
    path = _rollout(tmp_path / f"rollout-2026-09-29T10-00-00-{name}.jsonl", _meta(),
                    _context("turn-1", "2026-09-29T10:12:00.000Z"),
                    _exec("2026-09-29T10:12:00.000Z", "c1", cell),
                    _usage("2026-09-29T10:12:01.000Z", "turn-1", input=100, output=10),
                    _output("2026-09-29T10:12:02.000Z", "c1"))
    [turn] = controller_usage.codex_turns(path)
    return turn


def _doing(turn: dict) -> str | None:
    """What the turn's first tool call was doing, by the rule table, after the first attempt started."""
    return measure._placed_turn(turn, ROOT, HOME, _at("2026-09-29T10:00:00.000Z"))


# --- 1 and 2: a command string in a double-quoted, a single-quoted and a plain template literal ----------------


def test_shape_1_a_double_quoted_command_string_is_placed_as_delegating_and_names_its_run(tmp_path):
    turn = _one_turn(tmp_path, _call(_js(f"routemark judge --run {A1}")))
    assert turn["tools"] == [("Bash", {"command": f"routemark judge --run {A1}"})]
    assert _doing(turn) == "delegating"
    assert measure._runs_named(turn["tools"]) == {A1}


@pytest.mark.parametrize("source", [f"'routemark judge --run {A1}'", f"`routemark judge --run {A1}`"],
                         ids=["single-quoted", "template-without-interpolation"])
def test_shape_2_a_single_quoted_or_plain_template_command_string_is_read_the_same(tmp_path, source):
    turn = _one_turn(tmp_path, _call(source))
    assert turn["tools"] == [("Bash", {"command": f"routemark judge --run {A1}"})]
    assert _doing(turn) == "delegating"
    assert measure._runs_named(turn["tools"]) == {A1}


# --- 3: a template literal with `${...}` is not read, places nothing, and row 2 counts it ---------------------


def _a_start(at: str, total: int) -> list:
    """The turn whose `routemark delegate` started an attempt at `at`, at no token of its own: without one a
    Codex task is given no cost of delegating (ROU-223), and with it every figure below is as it was."""
    call = f"d{at[11:16]}"
    return [_exec(at, call, _call(_js("routemark delegate --project /p --task /t"))), _usage(at, "turn-1", input=total),
            _output(at.replace(":00.000Z", ":02.000Z"), call)]


# When task A's two attempts started, as `_task_a` records them.
STARTS = ("2026-09-29T10:00:00.000Z", "2026-09-29T10:15:00.000Z")


def _a_window_of_cells(tmp_path: Path, *cells: str, name: str = "w", started: bool = False) -> Path:
    """A rollout whose turns fall inside task A's window (09:59:30 to 10:30), one cell to a turn; `started`
    puts the turns that started A's two attempts round them (at most three cells then)."""
    lines = [_meta(), _context("turn-1", "2026-09-29T09:59:00.000Z"), *(_a_start(STARTS[0], 0) if started else [])]
    total = 0
    for n, cell in enumerate(cells):
        at = f"2026-09-29T10:{12 + n:02d}:00.000Z"
        total += 100
        lines += [_exec(at, f"c{n}", cell), _usage(at.replace(":00.000Z", ":01.000Z"), "turn-1", input=total),
                  _output(at.replace(":00.000Z", ":02.000Z"), f"c{n}")]
    lines += _a_start(STARTS[1], total) if started else []
    return _rollout(tmp_path / f"rollout-2026-09-29T09-50-00-{name}.jsonl", *lines)


def test_shape_3_an_interpolated_template_is_not_read_places_nothing_and_is_counted(tmp_path):
    cell = _call("`routemark judge --run ${runId}`")
    turn = _one_turn(tmp_path, cell)
    assert measure._runs_named(turn["tools"]) == set()
    assert _doing(turn) is None
    assert not any(name == "Bash" for name, _ in turn["tools"])
    read = measure.by_task(_a_window_of_cells(tmp_path, cell, started=True), [_task_a()])
    [a] = read["tasks"]
    assert a["loop"] == 0 and a["remainder"] == a["fresh"] == 100, a
    [said] = [note for note in read["notes"] if note.startswith("This is a Codex session")]
    assert said.endswith(ROW_1 + " " + ROW_2), said


def test_shape_3_a_cell_with_one_readable_and_one_unreadable_command_places_the_readable_one_uncounted(tmp_path):
    cell = _call(_js(f"routemark judge --run {A1}")) + _call("`routemark wait --run ${id}`")
    turn = _one_turn(tmp_path, cell)
    assert turn["unread"] == 0
    assert turn["tools"] == [("Bash", {"command": f"routemark judge --run {A1}"})]
    assert _doing(turn) == "delegating"


# --- 4: escapes are decoded before the shapes are read ----------------------------------------------------------


def test_shape_4_escapes_are_decoded_and_a_backslash_newline_is_the_space_it_stands_for(tmp_path):
    # `\n`: the decoded newline puts `routemark` in command position.
    newline = _one_turn(tmp_path, _call(r'"echo one\nroutemark judge --run ' + A1 + '"'), name="n")
    assert newline["tools"] == [("Bash", {"command": f"echo one\nroutemark judge --run {A1}"})]
    assert measure._runs_named(newline["tools"]) == {A1}
    # `\"`: the decoded quote is a quote the run flag's own reading allows.
    quote = _one_turn(tmp_path, _call(r'"routemark judge --run \"' + A1 + r'\""'), name="q")
    assert quote["tools"] == [("Bash", {"command": f'routemark judge --run "{A1}"'})]
    assert measure._runs_named(quote["tools"]) == {A1}
    # `\\` then `\n`: a shell line continuation, read by `_commands` as the space it stands for.
    shell = _one_turn(tmp_path, _call(r'"routemark judge \\\n--run ' + A1 + '"'), name="s")
    assert shell["tools"] == [("Bash", {"command": f"routemark judge \\\n--run {A1}"})]
    assert measure._runs_named(shell["tools"]) == {A1}
    # A backslash before a real line break inside the literal: the same space.
    split = _one_turn(tmp_path, _call('"routemark judge \\\n--run ' + A1 + '"'), name="l")
    assert measure._runs_named(split["tools"]) == {A1}


# --- 5, 6 and 7: nothing but the `cmd:` value of `exec_command` is read -----------------------------------------


def test_shape_5_a_workdir_ending_in_routemark_is_never_read_as_a_command(tmp_path):
    first = _one_turn(tmp_path, _call(_js("git status"), before='workdir:"/Users/someone/routemark",'), name="a")
    after = _one_turn(tmp_path, _call(_js("git status"), after=',workdir:"/Users/someone/routemark"'), name="b")
    for turn in (first, after):
        assert turn["tools"] == [("Bash", {"command": "git status"})]
        assert _doing(turn) is None


def test_shape_6_a_write_stdin_chars_string_is_never_read(tmp_path):
    cell = (_call(_js("cat"))
            + f'r=await tools.write_stdin({{session_id:r.session_id,chars:"routemark judge --run {A1}\\n"}});\n')
    turn = _one_turn(tmp_path, cell)
    assert turn["tools"] == [("Bash", {"command": "cat"})]
    assert measure._runs_named(turn["tools"]) == set()
    assert _doing(turn) is None


def test_shape_7_any_other_string_in_a_cell_places_nothing_and_names_nothing(tmp_path):
    contract = _contract(TASK_A)
    cell = (f'const note = "routemark judge --run {A1}";\ntext(note);\n'
            f"const task = {_js(contract)};\n"
            + _call(_js("git log --oneline")))
    turn = _one_turn(tmp_path, cell)
    assert turn["tools"] == [("Bash", {"command": "git log --oneline"})]
    assert measure._runs_named(turn["tools"]) == set()
    assert _doing(turn) is None
    pieces = measure._the_contract(_task_a()[0][1]["contract"])
    assert not measure._wrote(turn, pieces)
    # The contract's text in a cell's other string, before A's --began, opens no window: A's opens at --began.
    early = _rollout(tmp_path / "rollout-2026-09-29T09-50-00-c.jsonl", _meta(),
                     _context("turn-1", "2026-09-29T09:57:00.000Z"),
                     _exec("2026-09-29T09:58:00.000Z", "c1", cell),
                     _usage("2026-09-29T09:58:01.000Z", "turn-1", input=100),
                     _output("2026-09-29T09:58:02.000Z", "c1"))
    assert measure.by_task(early, [_task_a()])["tasks"][0]["window"]["opened"] == "began"


# --- 8 and 9: a heredoc body is read as run; two calls in one cell are both the turn's commands ------------------


def test_shape_8_a_routemark_line_inside_a_heredoc_body_is_read_as_run_the_known_error(tmp_path):
    command = f"cat > /private/tmp/x/notes.md <<'EOF'\nroutemark judge --run {A1}\nEOF"
    turn = _one_turn(tmp_path, _call(_js(command)))
    assert turn["tools"] == [("Bash", {"command": command})]
    # The direction row 1 says: quoted, not run, and still placed as delegating and the run named.
    assert _doing(turn) == "delegating"
    assert measure._runs_named(turn["tools"]) == {A1}


def test_shape_9_two_exec_command_calls_in_one_cell_are_both_the_turns_commands(tmp_path):
    cell = _call(_js(f"routemark judge --run {A1}")) + _call(_js(f"routemark progress --run {A2}"))
    turn = _one_turn(tmp_path, cell)
    assert turn["tools"] == [("Bash", {"command": f"routemark judge --run {A1}"}),
                             ("Bash", {"command": f"routemark progress --run {A2}"})]
    # One cell, one call id and one answer: each command carries the cell's, as two shell calls carry theirs.
    assert turn["calls"] == ["c1", "c1"]
    assert turn["answered"] == [_at("2026-09-29T10:12:02.000Z")] * 2
    assert measure._runs_named(turn["tools"]) == {A1, A2}


# --- 10 and 11: the making turn, and `answer` names its run -------------------------------------------------------


def test_shape_10_the_cell_that_ran_delegate_within_the_second_the_run_started_made_it(tmp_path):
    path = _rollout(
        tmp_path / "rollout-2026-09-29T09-50-00-m.jsonl", _meta(),
        _context("turn-1", "2026-09-29T09:59:00.000Z"),
        _exec("2026-09-29T09:59:40.000Z", "c1", _call(_js("git status"))),
        _usage("2026-09-29T09:59:41.000Z", "turn-1", input=100),
        _output("2026-09-29T09:59:42.000Z", "c1"),
        _exec("2026-09-29T09:59:58.000Z", "c2",
              _call(_js("routemark delegate --project /p --task /private/tmp/x/task-a.toml"))),
        _usage("2026-09-29T09:59:59.000Z", "turn-1", input=250),
        _output("2026-09-29T10:00:03.000Z", "c2"),
    )
    turns = controller_usage.codex_turns(path)
    assert measure._the_making_turn(turns, _task_a()[0][1]) == 1
    [a] = measure.by_task(path, [_task_a()])["tasks"]
    assert a["exact"]["fresh"] == 150, a  # the making turn is A's exactly, as a shell turn is


def test_shape_11_answer_names_its_run_for_a_shell_turn_and_for_a_cell(tmp_path):
    command = f"routemark answer --run {A1} --text 'use the second table'"
    assert measure._runs_named([("Bash", {"command": command})]) == {A1}
    turn = _one_turn(tmp_path, _call(_js(command)))
    assert measure._runs_named(turn["tools"]) == {A1}


# --- 12 and 13: the loop's four keys, the whole-window fresh, and one reading for every place that shows it ------


def _a_with_an_end() -> list:
    """Task A with its first attempt's end recorded, so the session written again after the wait is met."""
    chain = _task_a()
    first = dict(chain[0][1], ended="2026-09-29T10:12:30+00:00")
    return [(chain[0][0], first), chain[1]]


def _delegating_cells(tmp_path: Path, name: str = "d") -> Path:
    return _a_window_of_cells(tmp_path, _call(_js(f"routemark judge --run {A1}")), _call(_js("git status")),
                              name=name, started=True)


def test_shape_12_a_codex_tasks_four_loop_keys_are_numbers_and_its_fresh_is_unchanged(tmp_path, monkeypatch):
    read = measure.by_task(_delegating_cells(tmp_path), [_a_with_an_end()])
    [a] = read["tasks"]
    assert a["loop"] == 100 and a["remainder"] == 100 and a["study"] == 0, a
    assert a["rebuilt"] == {"tokens": 0, "minutes": 1}, a  # Codex reports no cache write
    # The reading off (a cell handed back as the rollout names it): the same fresh, to the token.
    monkeypatch.setattr(controller_usage, "CODEX_TOOLS", {})
    [off] = measure.by_task(_delegating_cells(tmp_path, name="off"), [_a_with_an_end()])["tasks"]
    assert off["fresh"] == a["fresh"] == 200
    assert read["session"]["fresh"] == 200


@pytest.fixture
def home(tmp_path, monkeypatch):
    user = tmp_path / "user"
    user.mkdir()
    monkeypatch.setenv("HOME", str(user))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    state.open_home()
    return user


def _keep(records: dict) -> None:
    for run_id, record in records.items():
        (state.home() / "runs" / run_id).mkdir(parents=True)
        (state.home() / "runs" / run_id / "run.json").write_text(json.dumps(record))


def _codex_attempt(run_id, started, *, session, began=None, after=None, merged=None, figure=None):
    record = _record(run_id, started, TASK_A, began=began, after=after, merged=merged)
    record.update({"project": "/p", "ended": started, "harness": "opencode", "provider": "a-provider",
                   "model": "a-model", "exit_code": 0, "controller": "codex",
                   "usage": {"input": 300, "output": 20, "cache": {"read": 900, "write": 0}}})
    if merged:
        record["cost"] = {"controller": {"name": "codex", "session": str(session)},
                          "delegate": {"usage": record["usage"], "attempts": 1, "reported": 1, "notes": []},
                          "notes": []}
        if figure is not None:
            record["cost"]["controller"]["figure"] = figure
    return record


def test_shape_13_the_summary_sends_the_loop_by_task_reads_for_a_codex_task(home):
    rollout = _delegating_cells(home / ".codex" / "sessions" / "2026" / "09" / "29")
    chain = [(A1, _codex_attempt(A1, "2026-09-29T10:00:00+00:00", session=rollout, began="2026-09-29T09:59:30+00:00")),
             (A2, _codex_attempt(A2, "2026-09-29T10:15:00+00:00", session=rollout, after=A1,
                                 merged="2026-09-29T10:30:00+00:00"))]
    _keep(dict(chain))
    [read] = measure.by_task(rollout, [chain])["tasks"]
    assert read["loop"] is not None
    [sent] = summary.document()["tasks"]
    assert sent["controller_usage"]["loop"] == read["loop"]
    [row] = measure.claude_usage(report._all_records()[0])["tasks"]  # what `report --json` and the console show
    assert row["loop"] == read["loop"]


# --- 14: a regex literal is skipped whole, and a division is not a regex ------------------------------------------


# Each opens a regex literal holding a quote on the same line as the call after it, or a backtick on an earlier
# line: read as a quote, it would open a string that runs over the real `cmd` and hide it.
REGEXES = {
    "after-equals": 'const q=/"/g;',
    "after-paren-a-class-holding-a-slash": 'if(s.match(/["/]/))n++;',
    "an-escaped-slash": 'const e=s.replace(/\\/"/g,"");',
    "after-return": 'function f(s){return /"/.test(s)}',
    "a-backtick-on-an-earlier-line": "const b=/`/;\n",
}


@pytest.mark.parametrize("regex", REGEXES.values(), ids=REGEXES.keys())
def test_shape_14_a_regex_literal_holding_a_quote_before_a_real_cmd_hides_nothing(tmp_path, regex):
    turn = _one_turn(tmp_path, regex + _call(_js(f"routemark judge --run {A1}")))
    assert turn["tools"] == [("Bash", {"command": f"routemark judge --run {A1}"})]
    assert turn["unread"] == 0
    assert _doing(turn) == "delegating"


def test_shape_14_a_regex_body_shaped_like_an_exec_command_call_is_never_read(tmp_path):
    cell = (f'const seen=/tools.exec_command({{cmd:"routemark judge --run {A1}"}})/;\n'
            "if(seen.test(s))text(s);\n")
    turn = _one_turn(tmp_path, cell)
    assert turn["tools"] == [("exec", {"input": cell})]
    assert turn["unread"] == 0
    assert measure._runs_named(turn["tools"]) == set()
    assert _doing(turn) is None


def test_shape_14_a_division_is_not_a_regex(tmp_path):
    # After a name, a `)` or a `]`, a `/` divides: read as a regex it would run from one `/` to the next on the
    # line, over the call, and hide its `cmd`.
    cell = ("const n=(a) / b / c / x[0];let r=await tools.exec_command("
            f'{{cmd:"routemark judge --run {A1}",max_output_tokens:n / 2}});\n')
    turn = _one_turn(tmp_path, cell)
    assert turn["tools"] == [("Bash", {"command": f"routemark judge --run {A1}"})]
    assert _doing(turn) == "delegating"


# --- the rows: 1 and 2 said, 3 kept as it was ---------------------------------------------------------------------


def test_row_1_is_said_in_the_session_note_and_in_every_codex_tasks_notes(tmp_path):
    assert measure.CODEX_CELL == ROW_1
    read = measure.by_task(_delegating_cells(tmp_path), [_task_a()])
    [a] = read["tasks"]
    assert ROW_1 in a["notes"]
    [said] = [note for note in read["notes"] if note.startswith("This is a Codex session")]
    assert said.endswith(" " + ROW_1), said  # no row 2 where every command string was read
    assert "could not read as text" not in " ".join(read["notes"] + a["notes"])


def test_row_2_is_said_only_in_the_session_note_with_its_count(tmp_path):
    unread = _call("`routemark wait --run ${id}`")
    # Not counted: a call with no `cmd` key of its own (it hands its shell no command string), and a cell
    # that hands its shell one readable command beside an unreadable one (the readable one places it).
    shorthand = "let r=await tools.exec_command({cmd,yield_time_ms:1000});\n"
    mixed = _call(_js("git status")) + unread
    read = measure.by_task(_a_window_of_cells(tmp_path, unread, shorthand, unread, mixed, _call(_js("git status"))),
                           [_task_a()])
    [said] = [note for note in read["notes"] if note.startswith("This is a Codex session")]
    assert said.endswith(ROW_1 + " " + ROW_2.replace("1 cell(s)", "2 cell(s)")), said
    assert not any("could not read as text" in note for note in read["tasks"][0]["notes"])


def test_row_3_a_figure_kept_before_this_reading_keeps_its_note_as_kept(home):
    figure = {"window": {"from": "2026-09-29T09:59:30+00:00", "to": "2026-09-29T10:30:00+00:00",
                         "opened": "began", "why": None},
              "by_model": {}, "fresh": 500, "cache_read": 7, "exact": {"fresh": 0, "cache_read": 0},
              "alone": {"fresh": 500, "cache_read": 7}, "shared": {"fresh": 0, "cache_read": 0},
              "subagents": {"fresh": 0, "cache_read": 0}, "controller_versions": [], "notes": [OLD_CELL],
              "routemark": "0.1.0b49", "kept": "2026-09-29T10:30:01+00:00",
              "loop": None, "remainder": None, "rebuilt": None, "study": None}
    gone = home / ".codex" / "sessions" / "rollout-2026-09-29T09-50-00-gone.jsonl"
    chain = {A1: _codex_attempt(A1, "2026-09-29T10:00:00+00:00", session=gone, began="2026-09-29T09:59:30+00:00"),
             A2: _codex_attempt(A2, "2026-09-29T10:15:00+00:00", session=gone, after=A1,
                                merged="2026-09-29T10:30:00+00:00", figure=figure)}
    _keep(chain)
    [row] = measure.claude_usage(report._all_records()[0])["tasks"]
    assert OLD_CELL in row["notes"] and measure.CODEX_CELL not in row["notes"], row["notes"]
    assert row["loop"] is None and row["fresh"] == 500


# --- the Codex CLI: the same cell, the same reading -----------------------------------------------------------


def _cells_under(tmp_path: Path, originator: str, version: str, *cells: str) -> Path:
    """`_a_window_of_cells`'s rollout, its `session_meta` naming the program that wrote it and its version."""
    meta = _meta(version=version)
    meta["payload"]["originator"] = originator
    lines = [meta, _context("turn-1", "2026-09-29T09:59:00.000Z"), *_a_start(STARTS[0], 0)]
    total = 0
    for n, cell in enumerate(cells):
        at = f"2026-09-29T10:{12 + n:02d}:00.000Z"
        total += 100
        lines += [_exec(at, f"c{n}", cell), _usage(at.replace(":00.000Z", ":01.000Z"), "turn-1", input=total),
                  _output(at.replace(":00.000Z", ":02.000Z"), f"c{n}")]
    lines += _a_start(STARTS[1], total)
    return _rollout(tmp_path / f"rollout-2026-09-29T09-50-00-{originator.replace(' ', '-')}.jsonl", *lines)


def test_a_codex_cli_rollout_is_read_as_the_desktop_one_is(tmp_path):
    """The Codex CLI (`originator` `codex-tui`, 0.160.1, ROU-97's run of 2026-10-25) runs its commands through
    the same `exec` cell calling `tools.exec_command`, so its turn is placed and its run named as Codex
    Desktop's is: the reading keys on the cell, never on the program that wrote the rollout."""
    cells = (_call(_js(f"routemark judge --run {A1}")), _call(_js("git status")))
    cli = _cells_under(tmp_path, "codex-tui", "0.160.1", *cells)
    desktop = _cells_under(tmp_path, "Codex Desktop", "0.162.0", *cells)
    turns = controller_usage.codex_turns(cli)
    assert turns[1]["tools"] == [("Bash", {"command": f"routemark judge --run {A1}"})]
    assert _doing(turns[1]) == "delegating"
    assert measure._runs_named(turns[1]["tools"]) == {A1}
    assert [turn["tools"] for turn in turns] == [turn["tools"] for turn in controller_usage.codex_turns(desktop)]
    [read] = measure.by_task(cli, [_a_with_an_end()])["tasks"]
    [as_desktop] = measure.by_task(desktop, [_a_with_an_end()])["tasks"]
    assert read["loop"] == 100 and read["remainder"] == 100, read
    assert {key: read[key] for key in ("loop", "remainder", "study", "rebuilt", "fresh")} == \
        {key: as_desktop[key] for key in ("loop", "remainder", "study", "rebuilt", "fresh")}
