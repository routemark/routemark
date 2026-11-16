"""`discover --project` states the Controller's own usage per merged task, per delegate on the project (DECIDE-1).

The founder's decision 2 of the estimate sitting, 2026-10-19, in his words: "Okay for now - but we need to be
better": one figure, over the whole window. DECIDE-1 as he reworded it: "This machine's measured overhead is
recorded on every run, and `discover` states it per merged task, per delegate on the project, over the task's
whole window."

The figure is the one kept on each task's record at its close (`cost.controller.figure`), summed over that
delegate's merged tasks on the project that have one and divided by their number, by the arithmetic the
report's headline and the summary already use (`measure.headline_of`). It rests on how many merged tasks,
and the dates of the first and last are said. Fewer than three: no figure, and the row is named under "Too
few to compare". The Controller's estimate is never shown (MEAS-6). Nothing of it leaves the machine: it is
in no part of `report --json`, the console's report or the summary's document.

Every record here is SYNTHETIC, written into a scratch state home through Routemark's own writer; no session
is read, since every task keeps its figure.
"""

from __future__ import annotations

import json

import pytest

from routemark import cli, judge, report, state, summary

DAYS = ("2026-10-16", "2026-10-17", "2026-10-18")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    state.open_home()
    project = tmp_path / "billing"
    project.mkdir()
    return tmp_path, project


def a_figure(fresh: int, *, codex: bool = False, loop: int | None = None, before_the_rule: bool = False) -> dict:
    """A figure of exactly the shape the close keeps (`measure.kept_figure`): read turn by turn from a Claude
    Code session, or over its whole window from a Codex one (its parts and breakdown by model absent). Its
    loop (MEAS-7, 2026-10-21) is `loop`, else the whole of `fresh` for a Claude Code figure and none for a
    Codex one; `before_the_rule` is a figure kept before the loop's keys existed."""
    part = None if codex else {"fresh": 0, "cache_read": 0}
    by_model = None if codex else {"claude-opus-5-5": {"input": 0, "output": fresh, "cache_read": 7,
                                                       "cache_write": 0}}
    if loop is None and not codex:
        loop = fresh
    figure = {"window": {"from": "2026-10-16T09:00:00+00:00", "to": "2026-10-16T10:00:00+00:00", "opened": None,
                         "why": None},
              "by_model": by_model, "fresh": fresh, "cache_read": 7, "exact": part, "alone": part, "shared": part,
              "subagents": part, "controller_versions": [], "notes": [], "routemark": "0.1.0b45",
              "kept": "2026-10-16T10:00:01+00:00",
              "loop": loop, "remainder": None if loop is None else fresh - loop, "rebuilt": None,
              "study": None if codex else 0}
    if before_the_rule:
        for key in ("loop", "remainder", "rebuilt", "study"):
            figure.pop(key)
    return figure


def a_merged_task(home, n: int, day: str, fresh: int | None, *, model="fake-model", codex=False,
                  estimate=None, loop=None, before_the_rule=False) -> None:
    """One merged task of one attempt on the project, its figure kept at the close (none when `fresh` is None)."""
    tmp, project = home
    run_id = f"{day.replace('-', '')}T1{n:05d}-{n:06x}"
    controller = {"session": str(tmp / "session.jsonl"), "name": "codex" if codex else "claude-code"}
    if fresh is not None:
        controller["figure"] = a_figure(fresh, codex=codex, loop=loop, before_the_rule=before_the_rule)
    cost = {"controller": controller, "delegate": {"chain": [run_id], "usage": {"input": 10, "output": 20}}}
    if estimate is not None:
        cost["estimate_tokens"] = estimate
    account = {"run": run_id, "project": str(project.resolve()), "started": f"{day}T11:00:00+00:00",
               "harness": "opencode", "provider": "fakeprovider", "model": model,
               "controller": "codex" if codex else "claude-code",
               "contract": {"task": f"Task {n}.", "scope": ["a/"], "acceptance": ["it works"]},
               "merge": {"at": f"{day}T12:00:00+00:00", "commit": "0" * 40, "branch": "refs/heads/main"},
               "cost": cost}
    folder = tmp / "state" / "runs" / run_id
    folder.mkdir(parents=True)
    judge._write(folder, account)


def discovered(home, capsys) -> str:
    _, project = home
    assert cli.main(["discover", "--project", str(project)]) == 0
    return capsys.readouterr().out


def on_this_project(out: str) -> list[str]:
    lines = out.splitlines()
    return lines[lines.index("On this project:"):lines.index("On this machine:")]


def beside(out: str, model="fake-model") -> str | None:
    """The one line under the project's table for the row of `model`, or None."""
    found = [line for line in on_this_project(out) if line.startswith(f"    opencode fakeprovider {model}: ")]
    return found[0] if found else None


def too_few(out: str) -> list[str]:
    section = on_this_project(out)
    heading = "  Too few to compare (resting on fewer than 3):"
    if heading not in section:
        return []
    return [line for line in section[section.index(heading) + 1:] if line.startswith("    ")]


def test_the_controllers_own_cost_of_delegating_per_merged_task_is_said_under_the_delegates_row(home, capsys):
    """The same figure `report` leads with, by the same name (MEAS-7, 2026-10-21): the loop's mean over the
    delegate's merged tasks on the project, one clause of the delegate's row."""
    for n, (day, fresh, loop) in enumerate(zip(DAYS, (178_000, 179_000, 179_100), (60_000, 59_000, 61_000))):
        a_merged_task(home, n, day, fresh, loop=loop)
    line = beside(discovered(home, capsys))
    assert line == ("    opencode fakeprovider fake-model: Claude's own cost of delegating: 60,000 fresh tokens (input, "
                    "output and cache writes) per merged task, resting on 3 merged tasks from 2026-10-16 to "
                    "2026-10-18"), line


def test_a_figure_kept_before_the_rule_gives_the_count_that_has_no_loop_and_the_usage_inside_the_window(home, capsys):
    for n, (day, fresh) in enumerate(zip(DAYS, (178_000, 179_000, 179_100))):
        a_merged_task(home, n, day, fresh, before_the_rule=(n == 1))
    line = beside(discovered(home, capsys))
    # The loop's mean over the two tasks that have a reading, the one without said as left out (his A of
    # 2026-10-29); until then "no figure" with the usage inside the window.
    assert line == ("    opencode fakeprovider fake-model: Claude's own cost of delegating: 178,550 fresh tokens (input, "
                    "output and cache writes) per merged task, resting on 2 of 3 merged tasks from 2026-10-16 to "
                    "2026-10-18, 1 with no reading of the delegation itself"), line


def test_the_figure_is_said_on_the_project_and_not_on_the_machine(home, capsys):
    for n, day in enumerate(DAYS):
        a_merged_task(home, n, day, 100_000)
    out = discovered(home, capsys)
    lines = out.splitlines()
    machine = lines[lines.index("On this machine:"):]
    assert beside(out) is not None, out
    assert not any("own cost of delegating" in line for line in machine), out


def test_fewer_than_three_kept_figures_give_no_figure_and_the_row_is_named_too_few_to_compare(home, capsys):
    a_merged_task(home, 0, DAYS[0], 150_000)
    a_merged_task(home, 1, DAYS[1], 160_000)
    a_merged_task(home, 2, DAYS[2], None)  # merged before figures were kept: no figure, not a nought
    out = discovered(home, capsys)
    assert beside(out) is None and "own cost" not in "\n".join(on_this_project(out)).split("Too few")[0], out
    assert "155,000" not in out and "155000" not in out, out
    assert too_few(out) == ["    opencode fakeprovider fake-model (the Controller's own cost of delegating)"], out


def test_a_codex_controllers_figure_is_read_the_same_way_and_named_by_it(home, capsys):
    for n, day in enumerate(DAYS):
        a_merged_task(home, n, day, 90_001 + n, codex=True)
    line = beside(discovered(home, capsys))
    # A Codex task has no reading of the delegation itself until its turns are read one by one: the count.
    assert line is not None and line.startswith("    opencode fakeprovider fake-model: Codex's own cost of delegating: "
                                                "no figure, 3 of 3 merged tasks with a figure have no reading of the "
                                                "delegation itself; their usage inside the window is 90,002 fresh "
                                                "tokens per merged task"), line


def test_the_controllers_estimate_is_never_shown(home, capsys):
    for n, day in enumerate(DAYS):
        a_merged_task(home, n, day, 100_000, estimate=987_654)
    out = discovered(home, capsys)
    assert beside(out) is not None, out
    assert "987,654" not in out and "987654" not in out and "estimate" not in out.lower(), out


def test_nothing_of_the_figure_reaches_report_json_the_console_or_the_summary(home, capsys):
    # Two delegates whose means are in no task's own figure and are not the project's mean of all six.
    for n, (day, fresh) in enumerate(zip(DAYS, (100_000, 110_000, 123_336))):
        a_merged_task(home, n, day, fresh)  # 111,112 per merged task
    for n, (day, fresh) in enumerate(zip(DAYS, (300_000, 330_000, 370_002)), start=3):
        a_merged_task(home, n, day, fresh, model="other-model")  # 333,334 per merged task
    out = discovered(home, capsys)
    assert "111,112" in beside(out) and "333,334" in beside(out, "other-model"), out
    _, project = home
    assert cli.main(["report", "--project", str(project), "--json"]) == 0
    published = [capsys.readouterr().out, json.dumps(report.report(None)), json.dumps(summary.document())]
    for document in published:
        assert "111112" not in document and "333334" not in document, document
        assert "111,112" not in document and "333,334" not in document, document
