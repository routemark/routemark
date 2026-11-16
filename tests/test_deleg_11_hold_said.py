"""DELEG-11, the hold, as it is said: by `progress`, `runs`, `wait` and the console, from planted records;
and the launcher's child holding, with a hold under `--wait-up-to` ending the wait.

Beside `tests/test_deleg_11_hold.py` (the driver's end-to-end tests) and the guarantee tests.
These plant records under a pretend home set in this process (`test_discover.machine`), as the
console's own tests do.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))

import routemark_driver as routemark  # noqa: E402
from routemark import cli, console, waiting  # noqa: E402
from test_console import ended, judged, plant, rid  # noqa: E402
from test_console_page import node_view  # noqa: E402  (imported first: it finds `node` on the real PATH)
from test_discover import machine  # noqa: E402,F401  (fixture)
from test_launcher import agent, project_here, short  # noqa: E402,F401  (fixtures)

STEPS, SLOW = 12, "0.25"


# --- the launcher's child holds too, and a hold under --wait-up-to ends the wait --------------------


def test_the_launchers_child_holds_and_a_hold_under_a_bounded_wait_ends_the_wait_with_the_holds_words(
        agent, project_here):
    from test_launcher import _record
    from test_progress import fake_conf

    process, home, _ = agent
    short = home.parent
    fake_conf(short, steps=STEPS, slow=SLOW)
    task = short / "task.txt"
    task.write_text("Write a greeting.\n")
    done = subprocess.run([sys.executable, "-m", "routemark", "delegate", "--project", str(project_here),
                           "--task", str(task), "--harness", "opencode", "--provider", "fakeprovider",
                           "--model", "fake-model", "--budget", "500", "--wait-up-to", "55s"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    said = done.stdout + done.stderr
    run_id = routemark.run_id_said(done)
    assert run_id is not None, said
    kept = _record(home, run_id)
    assert kept.get("held", {}).get("step") == 3 and kept["held"]["budget"] == 500, kept
    assert kept["launcher"]["pid"] == process.pid, "the run was not the launcher's"
    assert kept["ended"], kept
    assert done.returncode == 3, said
    assert "has not ended after" not in said, "the wait said the run was still going"
    assert f"routemark judge --run {run_id}" in said and '--budget "$NEW_BUDGET"' in said, said
    assert "at most one harness step" in said, said


# --- what progress, runs, wait and the console say of a held run ------------------------------------


HELD = {"at": "2026-09-24T20:29:00+00:00", "budget": 500, "step": 3,
        "usage": {"input": 369, "output": 135, "reasoning": 0, "total": 2514, "steps": 3, "cost": 0.0063,
                  "cache": {"read": 1800, "write": 210}}}
APPROVE = 'routemark delegate --project /Users/me/proj --after {run} --budget "$NEW_BUDGET"'
ATTRIBUTE = 'routemark attribute --run {run} "$WHOSE" --reason "$WHY"'


def _held_record(**facts) -> dict:
    return ended(held=HELD, budget=500, exit_code=-15, usage=HELD["usage"], **facts)


def _record_of(run_id: str) -> dict:
    from routemark import state

    return json.loads((state.open_home() / "runs" / run_id / "run.json").read_text())


def test_progress_says_the_hold_and_ends_on_its_commands(machine, capsys):
    run_id = rid(1)
    plant(run_id, _held_record())
    assert cli.main(["progress", "--run", run_id]) == 0
    text = capsys.readouterr().out
    assert "held at 504 tokens, the delegate's (this attempt's), past the budget of 500, at step 3" in text, text
    assert "at most one harness step" in text
    assert "ended by signal" not in text, "a hold is said as a hold, not as a signal"
    assert f"routemark judge --run {run_id}" in text
    assert APPROVE.format(run=run_id) in text and ATTRIBUTE.format(run=run_id) in text, text
    assert f"routemark abandon --run {run_id}" in text
    assert "$NEW_BUDGET stands for" in text and "$WHOSE stands for" in text, text
    assert cli.main(["progress", "--run", run_id, "--json"]) == 0
    told = json.loads(capsys.readouterr().out)
    assert told["held"] == HELD and told["budget"] == 500 and told["failed"] is False


def test_progress_says_the_budget_on_a_run_that_is_still_going(machine, capsys):
    run_id = rid(2)
    plant(run_id, {"project": "/Users/me/proj", "harness": "opencode", "provider": "p", "model": "m",
                   "started": "2026-09-24T20:00:00+00:00", "budget": 900})
    assert cli.main(["progress", "--run", run_id]) == 0
    text = capsys.readouterr().out
    assert "budget of 900 tokens, the delegate's" in text, text


def test_runs_lists_a_held_run_as_held_ahead_of_not_judged_with_both_commands(machine, capsys):
    run_id = rid(3)
    plant(run_id, _held_record())
    assert cli.main(["runs", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    (entry,) = document["waiting_for_a_decision"]
    assert entry["fact"] == "held" and entry["recorded"] == HELD["at"], entry
    assert entry["controller_command"] == f"routemark judge --run {run_id}"
    assert entry["budget_command"] == APPROVE.format(run=run_id)
    assert entry["attribute_command"] == ATTRIBUTE.format(run=run_id)
    assert entry["abandon_command"] == f"routemark abandon --run {run_id}"
    assert entry["held"] == HELD and entry["waiver_command"] is None
    assert cli.main(["runs"]) == 0
    text = capsys.readouterr().out
    assert "held at 504 tokens, the delegate's" in text and "budget of 500" in text, text
    assert "To approve more" in text and "To stop it with a reason" in text, text
    # Every other entry carries the three keys too, null.
    judged_id = rid(4)
    plant(judged_id, judged())
    assert cli.main(["runs", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    other = [one for one in document["waiting_for_a_decision"] if one["run"] == judged_id][0]
    assert other["budget_command"] is None and other["attribute_command"] is None and other["held"] is None


def test_wait_on_a_held_run_says_the_hold_and_does_not_judge_it(machine, capsys):
    run_id = rid(5)
    plant(run_id, _held_record())
    code = cli.main(["wait", "--run", run_id])
    text = capsys.readouterr().out
    assert code == waiting.EXIT_STILL_RUNNING, text
    assert "held at 504 tokens" in text and f"routemark judge --run {run_id}" in text, text
    assert "finished in" not in text, text
    assert "judgement" not in _record_of(run_id), "wait judged a held run in place"
    assert cli.main(["wait", "--run", run_id, "--json"]) == waiting.EXIT_STILL_RUNNING
    told = json.loads(capsys.readouterr().out)
    assert told["next"] == f"routemark judge --run {run_id}" and told["held"] == HELD


def test_the_consoles_attention_carries_the_held_entry_and_the_finished_row_says_held(machine):
    run_id = rid(6)
    plant(run_id, _held_record())
    told = console.attention()
    (entry,) = told["review"]
    assert entry["fact"] == "held" and entry["budget_command"] == APPROVE.format(run=run_id), entry
    (row,) = told["finished"]
    assert row["what"] == "held" and row["at"] == HELD["at"] and row["failed"] is False, row
    assert row["next"] == f"routemark judge --run {run_id}", row


def test_the_page_renders_the_hold_with_its_two_commands_where_it_renders_not_judged(machine):
    out = node_view(r"""
const a = copy(attention);
a.asking = []; a.credential_findings = []; a.branch_moved = []; a.skills = null;
a.review = [{run: "20260924T100006-000006", project: "/Users/me/proj", judged: null, tree: null, fact: "held",
             recorded: "2026-09-24T20:29:00+00:00", controller_command: "routemark judge --run 20260924T100006-000006",
             waiver_command: null, abandon_command: "routemark abandon --run 20260924T100006-000006",
             budget_command: "routemark delegate --project /Users/me/proj --after 20260924T100006-000006 --budget \"$NEW_BUDGET\"",
             attribute_command: "routemark attribute --run 20260924T100006-000006 \"$WHOSE\" --reason \"$WHY\"",
             held: {at: "2026-09-24T20:29:00+00:00", budget: 500, step: 3,
                    usage: {input: 369, output: 135, reasoning: 0, steps: 3}}}];
a.finished = [{run: "20260924T100006-000006", project: "/Users/me/proj", controller: "codex", harness: "opencode",
               provider: "p", model: "m", what: "held", at: "2026-09-24T20:29:00+00:00", by: null, exit_code: -15,
               did_work: true, failed: false, whose: null, why: null, attributed_by: null, carried_on_by: null,
               next: "routemark judge --run 20260924T100006-000006"}];
const docs = {runs, attention: a, report, disk};
const items = at("#waiting", docs).page.items;
const key = items[0].key;
const detail = at("#waiting-" + key, docs).page.detail;
emit({summary: items[0].summary, state: items[0].state, heading: detail.heading, facts: detail.facts,
      commands: detail.commands.map(c => [c.text, c.whose, c.label]), notes: detail.notes});
""")
    assert "held at 504 tokens, the delegate's" in out["summary"], out
    assert "past the budget of 500" in out["heading"] or "held" in out["heading"], out
    assert any("504 tokens" in fact and "budget of 500" in fact and "step 3" in fact for fact in out["facts"]), out
    texts = [command[0] for command in out["commands"]]
    assert texts == ["routemark judge --run 20260924T100006-000006",
                     'routemark delegate --project /Users/me/proj --after 20260924T100006-000006 --budget "$NEW_BUDGET"',
                     'routemark attribute --run 20260924T100006-000006 "$WHOSE" --reason "$WHY"',
                     "routemark abandon --run 20260924T100006-000006"], texts
    assert all(command[1] == "controller" for command in out["commands"]), out["commands"]
    assert any("$NEW_BUDGET" in note for note in out["notes"]), out["notes"]
    assert any("$WHOSE" in note for note in out["notes"]), out["notes"]


def test_the_finished_row_says_held_and_the_run_is_counted_as_held(machine):
    out = node_view(r"""
const a = copy(attention);
a.finished = [{run: "20260924T100006-000006", project: "/Users/me/proj", controller: "codex", harness: "opencode",
               provider: "p", model: "m", what: "held", at: "2026-09-24T20:29:00+00:00", by: null, exit_code: -15,
               did_work: true, failed: false, whose: null, why: null, attributed_by: null, carried_on_by: null,
               next: "routemark judge --run 20260924T100006-000006"}];
const docs = {runs, attention: a, report, disk};
const row = at("#runs", docs).page.finished.rows[0];
emit({pill: row.pill, hasNext: row.hasNext, end: at("#run-20260924T100006-000006", docs).page.route.end});
""")
    assert out["pill"] == {"tone": "neutral", "label": "Held"}, out
    assert out["hasNext"] is True, out
    assert out["end"]["title"] == "Held", out
    assert out["end"]["command"]["text"] == "routemark judge --run 20260924T100006-000006", out
