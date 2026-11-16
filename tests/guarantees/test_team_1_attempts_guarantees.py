"""TEAM-1 and TEAM-4 for M4b: an attempt's numbers leave at its end, finished or not, and nothing else of it.

TEAM-1 as reworded on 2026-10-12: "The organisation's summary contains only finished tasks ... and,
beside them under `attempts`, the numbers of every attempt that has ended in those projects, whether or
not its task is finished ... Numbers only: nothing of an unfinished task's outcome, verdicts,
attribution, person or text is in that section, and the figure is the harness's own sum from its own
price list, never a bill (MEAS-9). An attempt's numbers go when it ends, the way a finished task's row
goes, and nothing waits for them (TEAM-4)."

Nine guarantees, each with its own test and its mutation rows in `tests/support/guarantee_mutations.py`:
the organisation's narrowing holds for attempts; a row is numbers only; a row carries no `cost`; the
send started at an attempt's end starts nothing with no organisation connected and holds nothing up;
a credential planted in a provider's name does not reach a row; a run still going is not a row; an
attempt's project is named over the organisation's own projects alone (the M4b fix pass, from both
reviews); and, by the founder's answers of 2026-10-12, a row's `usage` holds the named counters alone,
and two projects sharing a last folder are numbered the same way in the attempts as in the tasks.
Synthetic data only, and no
request ever leaves: the sender's process is replaced by a harmless stand-in before anything can start
it.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "charter"))
from conftest import machine  # noqa: E402,F401  (fixture)
import routemark_driver as driver  # noqa: E402
from test_judge_guarantees import a_project  # noqa: E402
from test_organisations import AT, PERSON, local, connect  # noqa: E402,F401  (fixture)

from routemark import delegate, organisations as orgs, state, summary  # noqa: E402
from routemark.errors import Problem  # noqa: E402

# Taken before any fixture puts a stand-in in its place: the test of the trigger needs the real one.
THE_TRIGGER = orgs.trigger

# What an attempt's row holds, and nothing else (the founder's locked test pins the same set).
ROW = frozenset({"run", "project", "harness", "provider", "model", "started", "ended", "steps", "usage",
                 "session", "figure"})
# Built here so no literal sits in the repository: a key the remover knows by its prefix.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
# What an unfinished task's records can say that its attempts' rows must not: each a phrase nothing
# else here says, so "absent" is a real answer.
TASK_TEXT = "Net the refunds against the next invoice for the orders ledger"
WHY = "the delegate read the older of the two refund ledgers"
KIND = "customer-acme-refunds"
VERDICT = "pass-with-findings"
ENDED = "2026-10-11T12:09:00+00:00"


def _project(local, folder, org=None, name=None):
    """A project folder whose own file names `org` (or none) and gives it `name` (or none)."""
    where = local / folder
    where.mkdir(exist_ok=True)
    lines = [f'{key} = "{value}"\n' for key, value in (("org", org), ("name", name)) if value is not None]
    (where / "routemark.toml").write_text("".join(lines) + 'containment = "open"\ndata_policy = "unrestricted"\n'
                                          "[checks]\ncommands = []\n")
    return where


def _an_attempt(project, **more):
    """One attempt's record, written by hand: ended, not merged or abandoned, with the numbers MEAS-9 reads."""
    run, where = state.new_run(state.open_home())
    account = {"run": run, "project": str(project), "started": AT, "ended": ENDED, "exit_code": 0,
               "session": "ses_1", "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
               "usage": {"input": 61000, "output": 2200, "reasoning": 0, "cache": {"read": 1400000, "write": 0},
                         "steps": 14, "cost": 8.07},
               "last_step": {"input": 4234, "cache_read": 700000}, **more}
    (where / "run.json").write_text(json.dumps(account))
    return run


def test_team_1_an_attempts_numbers_leave_only_for_a_project_whose_file_names_the_organisation(local):
    ours = _an_attempt(_project(local, "orders", org="northwind", name="orders-app"))
    theirs = _an_attempt(_project(local, "billing", org="southwind"))
    nobodys = _an_attempt(_project(local, "notes"))
    sent = summary.document("northwind")
    assert [row["run"] for row in sent["attempts"]] == [ours], (
        "an attempt of a project that does not name this organisation left for it")
    assert sent["attempts"][0]["project"] == "orders-app", sent["attempts"][0]
    # The whole machine's document is not narrowed: it carries every attempt that has ended.
    assert {row["run"] for row in summary.document()["attempts"]} == {ours, theirs, nobodys}


def test_team_1_nothing_of_an_unfinished_tasks_outcome_verdict_attribution_person_or_text_is_in_an_attempt_row(local):
    project = _project(local, "orders", org="northwind")
    run = _an_attempt(
        project, exit_code=1, attribution="delegate",
        attributed={"at": AT, "why": WHY, "by": "the Controller"},
        review={"verdict": VERDICT, "tree": "3f" * 20, "harness": "opencode", "model": "fake-reviewing-model",
                "recorded": AT, "findings": [{"text": WHY, "blocking": False}]},
        person={"id": PERSON, "name": "Sam", "claimed": False}, person_org="northwind",
        contract={"task": TASK_TEXT, "scope": []}, task={"kind": KIND})
    sent = summary.document("northwind")
    assert sent["tasks"] == [], "an unfinished task's row is in the organisation's document"
    [row] = sent["attempts"]
    assert row["run"] == run
    assert set(row) == ROW, f"an attempt's row carries more than its numbers: {sorted(set(row) - ROW)}"
    shown = json.dumps(sent)
    for planted in (TASK_TEXT, WHY, KIND, VERDICT, PERSON, '"Sam"', "in-flight"):
        assert planted not in shown, f"an attempt's row carries more than its numbers: {planted!r}"
    # The numbers themselves, as MEAS-9 works them out.
    assert row["steps"] == 14 and row["session"] == 704234 and row["figure"] == 8.07, row


def test_team_1_an_attempt_row_carries_no_cost(machine):
    """The fake harness reports a cost on every step, as OpenCode does: the row's usage has none, and its
    figure is the harness's own, said apart."""
    repo = a_project(machine)
    driver.name_the_organisation(repo, org="northwind")
    done, account = driver.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    usage = driver.run_record(machine, account["run"])["usage"]
    assert isinstance(usage.get("cost"), (int, float)) and usage["cost"] > 0, (
        f"the fake harness reported no cost, so this test proves nothing: {usage}")
    done, document = driver.summary(machine, org="northwind")
    assert done.returncode == 0, done.stdout + done.stderr
    [row] = [row for row in document["attempts"] if row["run"] == account["run"]]
    assert row["usage"] is not None and "cost" not in row["usage"], (
        f"the harness's cost left the machine in an attempt's usage: {row['usage']}")
    assert row["figure"] == usage["cost"], row


def test_team_4_the_send_at_an_attempts_end_needs_a_connection_and_holds_nothing_up(local, monkeypatch):
    """At an attempt's end the sender is started, after the end is on the record, and never waited for;
    with no organisation connected nothing is started at all. The sender's process is a stand-in that
    takes a long time to finish, started the way the sender is: no request can leave this test."""
    monkeypatch.setattr(orgs, "trigger", THE_TRIGGER)
    started, ended_then, watching = [], [], {}

    def stand_in(argv, **how):
        record = watching.get("record")
        ended_then.append(None if record is None else "ended" in json.loads(record.read_text()))
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(100)"], **how)
        started.append(child)
        return child

    monkeypatch.setattr(orgs, "subprocess", types.SimpleNamespace(Popen=stand_in, DEVNULL=subprocess.DEVNULL))
    project = _project(local, "orders", org="northwind")

    def going():
        run, where = state.new_run(state.open_home())
        account = {"run": run, "project": str(project), "started": AT, "harness": "opencode",
                   "provider": "fakeprovider", "model": "fake-model"}
        (where / "run.json").write_text(json.dumps(account))
        watching["record"] = where / "run.json"
        return account, where

    try:
        delegate._finish(*going())
        delegate._ended_before_the_harness(*going(), Problem("Synthetic.", "Synthetic."))
        assert started == [], "a send started at an attempt's end with no organisation connected"

        watching.clear()
        connect()  # connecting starts a send of its own: not the attempt's
        before = len(started)
        began = time.monotonic()
        delegate._finish(*going())
        took = time.monotonic() - began
        assert len(started) == before + 1, "no send was started at an attempt's end"
        assert ended_then[-1] is True, "the send started before the attempt's end was on its record"
        assert took < 60, f"the attempt's end waited {took:.0f} seconds on the send"
        account, where = going()
        delegate._ended_before_the_harness(account, where, Problem("Synthetic.", "Synthetic."))
        assert len(started) == before + 2, "no send was started at the end of an attempt that never reached its harness"
        assert ended_then[-1] is True, "the send started before the attempt's end was on its record"
    finally:
        for child in started:
            child.kill()
            child.wait(60)


def test_team_1_a_credential_in_a_providers_name_does_not_reach_an_attempt_row(local):
    _an_attempt(_project(local, "orders", org="northwind"), provider="fakeprovider-" + SYNTHETIC_KEY)
    for document in (summary.document("northwind"), summary.document()):
        [row] = document["attempts"]
        assert SYNTHETIC_KEY not in json.dumps(row), "a credential in a provider's name reached an attempt's row"
        assert row["provider"].startswith("fakeprovider-"), row["provider"]


def test_team_1_a_run_still_going_is_not_an_attempt_row(local):
    """TEAM-1: "every attempt that has ENDED". A run still going has no `ended` on its record and is not
    in `attempts` of either document; the one beside it that has ended is."""
    project = _project(local, "orders", org="northwind", name="orders-app")
    ended = _an_attempt(project)
    going = _an_attempt(project)
    record = state.open_home() / "runs" / going / "run.json"
    account = json.loads(record.read_text())
    del account["ended"]
    record.write_text(json.dumps(account))
    for document in (summary.document("northwind"), summary.document()):
        assert [row["run"] for row in document["attempts"]] == [ended], (
            "a run still going is in an organisation's attempts")


def test_team_1_another_organisations_project_never_renames_an_attempts_project(local):
    """M1's rule, for the attempts' names too: a project of another organisation in a folder of the same
    last name neither numbers nor renames a project in an organisation's document. Neither project gives
    itself a name, and neither task is finished, so the attempt's name is worked out by the folder rule."""
    (local / "a").mkdir()
    (local / "x").mkdir()
    _an_attempt(_project(local, "a/app", org="southwind"))
    ours = _an_attempt(_project(local, "x/app", org="northwind"))
    [row] = summary.document("northwind")["attempts"]
    assert row["run"] == ours
    assert row["project"] == "app", (
        f"another organisation's project renamed an attempt's project in this organisation's document: {row['project']!r}")


# What a real OpenCode attempt's usage looks like on its record (`harnesses/opencode.py`): a `total` that
# includes the cache reads, a nested `cache` with a `write` beside its `read`, `steps` and the harness's `cost`.
OPENCODE_USAGE = {"total": 1463200, "input": 61000, "output": 2200, "reasoning": 0,
                  "cache": {"read": 1400000, "write": 0}, "steps": 14, "cost": 8.07}
# Prime's (`harnesses/prime.py`, `_step`): the same nest, and no `reasoning` counted at all.
PRIME_USAGE = {"input": 12000, "output": 800, "total": 102800, "cache": {"read": 90000, "write": 0},
               "steps": 3, "cost": 0.4}


def test_team_1_an_attempts_usage_holds_the_named_counters_and_nothing_else(local):
    """The founder's 5 A of 2026-10-12: an attempt row's `usage` holds exactly `input`, `output`, `reasoning`
    where the harness counts it and `cache_read`, flat, from wherever the harness puts its cache reads;
    `steps` once, at the row's top level. Nothing else of a real usage comes through: no `total`, no
    `cache.write`, no second `steps`, no `cost`."""
    project = _project(local, "orders", org="northwind")
    opencode = _an_attempt(project, usage=OPENCODE_USAGE)
    prime = _an_attempt(project, usage=PRIME_USAGE)
    flat = _an_attempt(project, usage={"input": 1000, "output": 200, "cache_read": 50})
    for document in (summary.document("northwind"), summary.document()):
        rows = {row["run"]: row for row in document["attempts"]}
        said = {run: rows[run]["usage"] for run in (opencode, prime, flat)}
        assert said == {
            opencode: {"input": 61000, "output": 2200, "reasoning": 0, "cache_read": 1400000},
            prime: {"input": 12000, "output": 800, "cache_read": 90000},
            flat: {"input": 1000, "output": 200, "cache_read": 50},
        }, f"an attempt's usage holds more or other than the named counters: {said}"
        assert rows[opencode]["steps"] == 14 and rows[prime]["steps"] == 3, "steps is not at the row's top level"


def test_team_1_two_projects_sharing_a_last_folder_number_their_attempts_as_their_tasks(local):
    """The founder's yes of 2026-10-12 (M4b), the reviewers' case: a FINISHED task's project at x/app and an
    UNFINISHED one's at a/app, neither giving itself a name, both naming the organisation. The tasks and the
    attempts are named over one set, the tasks the document holds as a row or through an ended attempt, so
    the two projects are "app" and "app 2" in path order, and a finished task's attempt says what its row
    says. Before, the attempt of the unfinished one and the finished one's row could both say "app"."""
    (local / "a").mkdir()
    (local / "x").mkdir()
    unfinished = _an_attempt(_project(local, "a/app", org="northwind"))
    finished = _an_attempt(_project(local, "x/app", org="northwind"), abandoned={"at": ENDED})
    sent = summary.document("northwind")
    [row] = sent["tasks"]
    named = {attempt["run"]: attempt["project"] for attempt in sent["attempts"]}
    assert (named.get(unfinished), named.get(finished), row["project"]) == ("app", "app 2", "app 2"), (
        f"two projects sharing a last folder are not numbered the way their tasks are: attempts {named}, "
        f"the finished task's row {row['project']!r}")
