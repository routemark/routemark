"""Review of work/round-1009-4 (DELEG-11, the hold): each test here fails on the builder's branch and pins
one finding. Strict xfail: a fix makes the test pass and the mark fail, so the row is taken out with the fix.
The round's fix pass fixed 1 to 4 (plain tests now); 5 is parked, and stays a strict xfail.

Findings, in the order of the tests:

1. `runs` and `progress`'s decision entry say "None was stopped" of a held run: `runs.decision_said`
   hands `progress.hold_said` no harness (`hold_said(entry.get('held'), None)`), and the sentence
   prints the None. The builder's report claims the line says "the harness was stopped".
2. `_launch`'s own "Held:" line names `argv[0]` -- the executable's path, cut to 40 characters --
   where every other place says the harness's name: "/private/var/folders/w5/y8pcyks500l3bf4b was
   stopped". The report claims HARNESS is filled in.
3. The Prime skill's hold paragraph was put INSIDE its "What can end or stall a run early" table,
   between two rows: the four rows after it (a provider error, what the model is shown, the
   conversation nearing the window, the task on standard input) are no longer in a table. The report
   says the paragraph went after the table.
4. Guidance that lags the fix: `routemark stop --help` still says "Routemark never stops a run on
   its own", and `delegate._end_what_the_harness_left`'s docstring still says "Routemark never
   ends that group on its own"; both were true until this branch.
5. Under Prime, a refused call (`stopReason` error or aborted) adds its usage without counting a
   step, so a hold at such a call records `step: None` and prints "at step None".
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from routemark import cli, delegate  # noqa: E402
from routemark.harnesses import prime  # noqa: E402

HELD = {"at": "2026-09-24T20:29:00+00:00", "budget": 500, "step": 3,
        "usage": {"input": 369, "output": 135, "reasoning": 0, "total": 2514, "steps": 3, "cost": 0.0063,
                  "cache": {"read": 1800, "write": 210}}}


# --- 1. runs says "None was stopped" ---------------------------------------------------------------

from test_discover import machine  # noqa: E402,F401  (fixture, a pretend home in this process)


def test_runs_names_the_harness_that_was_stopped_not_none(machine, capsys):
    from test_console import ended, plant, rid

    run_id = rid(3)
    plant(run_id, ended(held=HELD, budget=500, exit_code=-15, usage=HELD["usage"]))
    assert cli.main(["runs"]) == 0
    text = capsys.readouterr().out
    assert "held at 504 tokens" in text, text
    assert "None was stopped" not in text, text
    assert "opencode was stopped" in text or "the harness was stopped" in text, text


# --- 2. _launch's own line names a cut executable path ----------------------------------------------

from conftest import Machine, machine as charter_machine  # noqa: E402,F401  (the pretend machine)

assert Machine


def test_the_launch_lines_hold_names_the_harness_not_the_executables_path(charter_machine):
    machine = charter_machine
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + "steps=12\nslow=0.25\n")
    done = routemark.delegate_said(machine, repo, budget=500)
    assert done.returncode == 3, done.stdout + done.stderr
    (line,) = [one for one in done.stdout.splitlines() if one.startswith("Held: ")]
    assert "opencode was stopped" in line, line
    assert str(machine.bin)[:20] not in line, f"the executable's path, not the harness: {line}"


# --- 3. the Prime skill's table is split by the paragraph --------------------------------------------

PRIME_SKILL = REPO / "src" / "routemark" / "shipped" / "routemark-prime" / "SKILL.md"


def _table_rows_after(lines: list[str], heading: str) -> tuple[list[str], list[str]]:
    """The rows of the first table under `heading`, and every `|` row under that heading left outside it."""
    start = next(number for number, line in enumerate(lines) if line.startswith(heading))
    end = next((number for number, line in enumerate(lines) if number > start and line.startswith("## ")), len(lines))
    section = lines[start:end]
    header = next(number for number, line in enumerate(section) if line.startswith("|"))
    inside: list[str] = []
    number = header
    while number < len(section) and section[number].startswith("|"):
        inside.append(section[number])
        number += 1
    outside = [line for line in section[number:] if line.startswith("|")]
    return inside, outside


def test_the_prime_skills_early_end_table_is_one_table():
    lines = PRIME_SKILL.read_text().splitlines()
    inside, outside = _table_rows_after(lines, "## What can end or stall a run early")
    assert outside == [], f"rows of the table left outside it, after a paragraph: {[row[:40] for row in outside]}"
    assert any("A provider error" in row for row in inside), "the provider-error row is no longer in the table"


# --- 4. guidance that lags the fix ------------------------------------------------------------------

def test_the_words_that_said_nothing_of_routemarks_stops_a_run_moved_with_the_hold(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--help"])  # the `stop` command's one-line help is in the top-level listing
    help_text = capsys.readouterr().out
    assert "never stops a run on its own" not in help_text, help_text
    assert "never ends that group on its own" not in (delegate._end_what_the_harness_left.__doc__ or "")


# --- 5. a hold at a refused Prime call has no step --------------------------------------------------

def _refused_call(input_tokens: int) -> str:
    import json

    return json.dumps({"type": "message_end", "message": {
        "role": "assistant", "content": [], "stopReason": "error", "errorMessage": "overloaded",
        "usage": {"input": input_tokens, "output": 10, "cacheRead": 0, "cacheWrite": 0,
                  "totalTokens": input_tokens + 10}}})


@pytest.mark.xfail(strict=True, reason="Prime's refused call adds usage but no step: the hold records step None")
def test_a_hold_at_a_refused_prime_call_records_which_step(monkeypatch):
    monkeypatch.setattr(delegate, "_end_what_the_harness_left", lambda pgid, number: None)
    hold = delegate._Hold(500, prime, [], say=lambda _line: None)
    hold.group = None
    hold.kept(delegate.STDOUT, '{"type":"session","id":"sess-1","version":"1"}')
    hold.kept(delegate.STDOUT, _refused_call(600))
    assert hold.held is not None, "a refused call past the budget did not hold"
    assert isinstance(hold.held["step"], int), f"the hold's step is not a number: {hold.held}"
    assert not re.search(r"step None", __import__("routemark.progress", fromlist=["x"]).hold_said(hold.held, "prime"))
