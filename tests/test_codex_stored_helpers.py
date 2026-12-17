"""ROU-223, the founder's "Yes, build both" of 2026-12-16: a Codex Controller that runs its commands through
functions it stored in an earlier cell.

Since Codex 0.177.4 a session stores a small function's source once (`store("hold", "async (cmd)=>{...}")`) and
runs its commands as `await eval(load("hold"))("routemark wait ...")`, often with a stored piece of text in front.
Read on both his Macs on 2026-12-16, by shape: 7 of the 8 sessions since 2026-12-13 that ran anything did. No such
command was read and nothing said so, and three merged tasks kept a cost of delegating of 450 to 4,323 tokens.

Two parts, each his yes: a command written out in plain text is read through the stored function; and a Codex
task for which the command that started an attempt was not found is given no cost of delegating, with why, never
a low one.

Every rollout here is SYNTHETIC, its cells made JavaScript in the shapes met, with made run ids and paths.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import controller_usage, measure, report, summary
from test_codex_cell_reading import (HOME, ROOT, _a_window_of_cells, _call, _codex_attempt, _js, _keep,  # noqa: F401
                                     home)
from test_codex_turns import _at, _context, _exec, _meta, _output, _rollout, _usage
from test_measure_by_task import A1, A2, _task_a

HOLD = ("async (cmd, n=4000) => {let r=await tools.exec_command({cmd,max_output_tokens:n});"
        "while(r.session_id)r=await tools.write_stdin({session_id:r.session_id,chars:\"\"});return r.output}")
POLL = "async (id) => {const r=await tools.write_stdin({session_id:id,chars:\"\"});return r.output}"
JUDGE = f"routemark judge --run {A1}"


def _store(name: str, source: str) -> str:
    return f"store({_js(name)},{source});\n"


def _through(name: str, argument: str) -> str:
    return f"text(await eval(load({_js(name)}))({argument}));\n"


def _tools(tmp_path: Path, *cells: str) -> list[list[str]]:
    """The shell commands read from each cell, one cell to a turn."""
    turns = controller_usage.codex_turns(_a_window_of_cells(tmp_path, *cells))
    return [[given["command"] for name, given in turn["tools"] if name == "Bash"] for turn in turns]


def _unread(tmp_path: Path, *cells: str) -> int:
    return sum(turn["unread"] for turn in controller_usage.codex_turns(_a_window_of_cells(tmp_path, *cells)))


# --- a command in plain text, read through the stored function ------------------------------------------------


def test_a_command_given_to_a_stored_function_is_read_placed_and_names_its_run(tmp_path):
    path = _a_window_of_cells(tmp_path, _store("hold", _js(HOLD)), _through("hold", _js(JUDGE)))
    _, turn = controller_usage.codex_turns(path)
    assert turn["tools"] == [("Bash", {"command": JUDGE})]
    assert measure._placed_turn(turn, ROOT, HOME, _at("2026-09-29T10:00:00.000Z")) == "delegating"
    assert measure._runs_named(turn["tools"]) == {A1}
    assert turn["unread"] == 0


def test_stored_text_in_front_of_the_command_is_put_back(tmp_path):
    cells = (_store("hold", _js(HOLD)) + _store("env", _js("export A=b\n")),
             _through("hold", f'load("env")+{_js(JUDGE)}'),
             _store("both", f'load("env")+{_js("cd /p && ")}'),
             _through("hold", f'load("both")+{_js(JUDGE)},2000'))
    assert _tools(tmp_path, *cells) == [[], [f"export A=b\n{JUDGE}"], [], [f"export A=b\ncd /p && {JUDGE}"]]


def test_stored_text_that_could_not_be_read_leaves_the_rest_of_the_command_read(tmp_path):
    cells = (_store("hold", _js(HOLD)) + _store("env", "`export A=${b}`"),
             _through("hold", f'load("env")+{_js(JUDGE)}'))
    assert _tools(tmp_path, *cells)[1] == [f"\n{JUDGE}"]


def test_a_function_given_a_name_and_one_stored_in_the_same_cell_are_read(tmp_path):
    named = f'const run=eval(load("hold"));\ntext(await run({_js(JUDGE)}));\n'
    cells = (_store("hold", _js(HOLD)) + _through("hold", _js("git status")), named)
    assert _tools(tmp_path, *cells) == [["git status"], [JUDGE]]


def test_a_command_held_inside_the_stored_function_is_read_where_it_is_called_and_not_where_it_is_stored(tmp_path):
    source = f"async () => (await tools.exec_command({{cmd:{_js(JUDGE)}}})).output"
    assert _tools(tmp_path, _store("judge", _js(source)), _through("judge", "")) == [[], [JUDGE]]


def test_a_stored_function_whose_source_could_not_be_read_still_has_its_command_read(tmp_path):
    cells = (_store("hold", 'load("older").replace("a","b")'), _through("hold", _js(JUDGE)))
    assert _tools(tmp_path, *cells)[1] == [JUDGE]


# --- what is not a command, and what could not be read -------------------------------------------------------


def test_a_stored_function_that_starts_no_shell_command_hands_over_none(tmp_path):
    cells = (_store("poll", _js(POLL)), _through("poll", "42"), _through("poll", _js(JUDGE)))
    assert _tools(tmp_path, *cells) == [[], [], []]
    assert _unread(tmp_path, *cells) == 0


@pytest.mark.parametrize("cell", [
    _store("note", _js(JUDGE)), 'text(load("note"));\n', f'text({_js(JUDGE)});\n',
    f'store("log",load("log")+{_js(JUDGE)});\n',
], ids=["stored", "shown", "printed", "added-to-a-log"])
def test_a_command_that_is_only_kept_or_shown_is_not_read(tmp_path, cell):
    assert _tools(tmp_path, _store("hold", _js(HOLD)), cell) == [[], []]


@pytest.mark.parametrize("argument", ["`routemark judge --run ${id}`", 'load("env")+`routemark wait --run ${id}`',
                                      "command", '["a","b"].join(" ")'],
                         ids=["template", "stored-then-template", "name", "joined-list"])
def test_a_command_built_from_a_variable_is_not_read_and_is_counted(tmp_path, argument):
    cells = (_store("hold", _js(HOLD)), _through("hold", argument))
    assert _tools(tmp_path, *cells) == [[], []]
    assert _unread(tmp_path, *cells) == 1


# --- what the independent review of 2026-12-16 found -----------------------------------------------------------


def test_a_function_that_only_keeps_its_text_hands_its_shell_nothing(tmp_path):
    keep = "async (m) => store(\"log\", load(\"log\") + m)"
    assert _tools(tmp_path, _store("log", _js(keep)), _through("log", _js(JUDGE))) == [[], []]


def test_a_function_that_calls_another_is_read_by_what_the_other_does(tmp_path):
    inner = "async (cmd) => await eval(load(\"NAME\"))(cmd)"
    runs, polls = inner.replace("NAME", "hold"), inner.replace("NAME", "poll")
    cells = (_store("hold", _js(HOLD)) + _store("poll", _js(POLL)) + _store("runs", _js(runs))
             + _store("polls", _js(polls)) + _store("self", _js(inner.replace("NAME", "self"))),
             _through("runs", _js(JUDGE)), _through("polls", _js(JUDGE)), _through("self", _js(JUDGE)))
    assert _tools(tmp_path, *cells) == [[], [JUDGE], [], []]


def test_a_function_that_runs_one_command_of_its_own_is_not_read_as_running_what_it_is_given(tmp_path):
    fixed = "async (label) => { text(label); await tools.exec_command({cmd:\"git status\"}) }"
    assert _tools(tmp_path, _store("st", _js(fixed)), _through("st", _js(JUDGE))) == [[], ["git status"]]


def test_a_long_sum_of_stored_text_is_given_up_before_it_is_built(tmp_path):
    import tracemalloc
    stored = {"x": "a" * controller_usage._STORED_TEXT_CAP}
    tokens = controller_usage._cell_tokens("+".join(['load("x")'] * 500) + ")")
    tracemalloc.start()
    try:
        assert controller_usage._written_out(tokens, 0, stored) is None
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 2_000_000, f"{peak} bytes were built for a sum over the cap"


@pytest.mark.parametrize("held", [True, False])
def test_a_cell_nested_too_deep_to_read_is_counted_and_raises_nothing(tmp_path, held):
    deep = "`" + "${`" * 1200 + "`}" * 1200 + "`"
    cells = (_store("deep", _js(deep)), _through("deep", _js("ls"))) if held else (deep,)
    assert _unread(tmp_path, *cells) == 1


def test_a_start_is_found_though_its_usage_was_written_after_the_run_began(tmp_path):
    # The call, then the run's recorded start, then the usage record a moment into the next second.
    path = _rollout(tmp_path / "rollout-2026-09-29T09-50-00-late.jsonl", _meta(),
                    _context("turn-1", "2026-09-29T09:59:00.000Z"),
                    _exec("2026-09-29T09:59:59.900Z", "c1", _call(_js("routemark delegate --project /p --task /t"))),
                    _usage("2026-09-29T10:00:01.000Z", "turn-1", input=100),
                    _output("2026-09-29T10:00:02.000Z", "c1"))
    turns = controller_usage.codex_turns(path)
    assert measure._the_making_turn(turns, {"started": "2026-09-29T10:00:00+00:00"}) == 0
    assert measure._the_making_turn(turns, {"started": "2026-09-29T09:59:58+00:00"}) is None  # before the call


def test_what_one_session_stored_is_not_known_to_another(tmp_path):
    first, second = tmp_path / "1", tmp_path / "2"
    _tools(first, _store("hold", _js(POLL)))
    assert _tools(second, _through("hold", _js(JUDGE))) == [[JUDGE]]


# --- no cost of delegating where the command that started an attempt was not found ----------------------------


NOT_FOUND = ("No cost of delegating is given for this task: the command that started {} of its {} attempt(s) was not "
             "found in the Codex session read for it, so other commands may be missing too. The figure is "
             "the Controller's usage inside the window.")


def _delegates(tmp_path: Path, *started: tuple[str, str], cell=None, name="s", meta=None) -> Path:
    """A rollout with one turn just before each attempt's start, and one that judges."""
    lines = [meta or _meta(), _context("turn-1", "2026-09-29T09:59:00.000Z")]
    total = 0
    for n, (at, command) in enumerate((*started, ("2026-09-29T10:20", JUDGE))):
        total += 100
        lines += [_exec(f"{at}:00.000Z", f"c{n}", (cell or (lambda c: _call(_js(c))))(command)),
                  _usage(f"{at}:00.000Z", "turn-1", input=total),
                  _output(f"{at}:59.000Z", f"c{n}")]
    return _rollout(tmp_path / f"rollout-2026-09-29T09-50-00-{name}.jsonl", *lines)


FIRST = ("2026-09-29T10:00", "routemark delegate --project /p --task /t")
AGAIN = ("2026-09-29T10:15", f"routemark delegate --project /p --after {A1}")


def test_a_task_whose_every_start_was_found_has_its_cost_of_delegating(tmp_path):
    [a] = measure.by_task(_delegates(tmp_path, FIRST, AGAIN), [_task_a()])["tasks"]
    assert a["loop"] == 300 and a["remainder"] == 0, a
    assert not any(note.startswith("No cost of delegating") for note in a["notes"])


@pytest.mark.parametrize("found, missing", [([FIRST], 1), ([AGAIN], 1), ([], 2)], ids=["second", "first", "both"])
def test_a_task_with_a_start_not_found_has_no_cost_of_delegating_and_says_why(tmp_path, found, missing):
    [a] = measure.by_task(_delegates(tmp_path, *found), [_task_a()])["tasks"]
    assert a["loop"] is None and a["remainder"] is None, a
    assert a["fresh"] == 100 * (len(found) + 1), "the Controller's usage inside the window changed"
    assert NOT_FOUND.format(missing, 2) in a["notes"], a["notes"]
    assert not any("are the delegation itself" in note for note in a["notes"])


def test_a_start_made_through_a_stored_function_is_found(tmp_path):
    path = _delegates(tmp_path, FIRST, AGAIN, cell=lambda command: _through("hold", _js(command)))
    [a] = measure.by_task(path, [_task_a()])["tasks"]
    assert a["loop"] == 300, a


def test_a_start_made_by_a_worker_session_is_found(home):
    sessions = home / ".codex" / "sessions" / "2026" / "09" / "29"
    parent = _delegates(sessions, FIRST, name="parent")
    _delegates(sessions, AGAIN, name="worker",
               meta=_meta(session_id="sess-worker", parent="sess-parent", at="2026-09-29T10:14:00.000Z"))
    [a] = measure.by_task(parent, [_task_a()])["tasks"]
    assert a["loop"] is not None, a["notes"]


def test_a_claude_code_session_is_read_as_before(tmp_path):
    from test_measure_by_task import _transcript, _turn

    path = _transcript(tmp_path, _turn("m1", "2026-09-29T10:20:00.000Z", output=10,
                                    tools=[("Bash", {"command": JUDGE})]))
    [a] = measure.by_task(path, [_task_a()])["tasks"]
    assert a["loop"] == 10, a


def test_the_summary_and_the_report_carry_no_cost_where_a_start_was_not_found(home, capsys):
    rollout = _delegates(home / ".codex" / "sessions" / "2026" / "09" / "29", FIRST)
    _keep({A1: _codex_attempt(A1, "2026-09-29T10:00:00+00:00", session=rollout, began="2026-09-29T09:59:30+00:00"),
           A2: _codex_attempt(A2, "2026-09-29T10:15:00+00:00", session=rollout, after=A1,
                              merged="2026-09-29T10:30:00+00:00")})
    [sent] = summary.document()["tasks"]
    assert sent["controller_usage"]["loop"] is None and sent["controller_usage"]["fresh"] == 200
    told = measure.claude_usage(report._all_records()[0])
    [row] = told["tasks"]
    assert row["loop"] is None and NOT_FOUND.format(1, 2) in row["notes"]
    assert json.dumps(told)  # what `report --json` prints
