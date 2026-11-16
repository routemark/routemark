"""OBS-5: `routemark runs` -- every run Routemark started that has not finished.

It READS. Like `progress`, it signals nothing and changes no record (the one
thing it may write is Routemark's own index of closed tasks, `closed`, rebuilt
from the records); it reuses `progress`'s one rule for whether a process is
alive rather than writing a second. A Controller that has lost track of a run, and a user
who never had it, both find it here, with "cannot tell" a real answer for a
process the machine will not let us ask about, never a guess.

Fixtures come from the same places `tests/test_progress.py` imports them, and
the verb is driven in-process with `cli.main([...])` and `capsys`. Anything
that asks the machine about a process skips, with the reason, on a machine that
will not answer (`only_where_processes_can_be_looked_at`).
"""

from __future__ import annotations

import json

from routemark import cli, state

# Fixtures and helpers, imported the way test_progress does.
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)
from test_delegate import go, ready  # noqa: F401  (fixtures)
from test_progress import (  # noqa: F401  (fixtures/helpers)
    fake_conf,
    only_where_processes_can_be_looked_at,
    running,
    until,
)

CAN_ASK = ("ps", "-o", "lstart=", "-p", "1")


def a_run_id(suffix: str) -> str:
    """A well-formed run id (matches `judge.RUN_ID`): 8 digits, T, 6 digits, dash, 6 hex.

    Ordering between runs is controlled by each record's `started` field, not by
    the id, so the date part here is fixed and only the 6-hex suffix varies.
    """
    return f"20260919T101530-{suffix}"


def write_record(machine, run_id: str, account: dict | None, *, raw: str | None = None):
    """Put a run record under the pretend home, marking the home as Routemark's.

    `account=None` with no `raw` leaves the directory with no `run.json` at all
    (an unreadable run). `raw` writes exactly that text (for one that will not
    parse).
    """
    home = state.open_home()
    where = home / "runs" / run_id
    where.mkdir(parents=True, exist_ok=True)
    if raw is not None:
        (where / "run.json").write_text(raw)
    elif account is not None:
        (where / "run.json").write_text(json.dumps(account))
    return where


def run_output(capsys, *argv) -> str:
    assert cli.main(["runs", *argv]) == 0
    return capsys.readouterr().out


# --- nothing running ---------------------------------------------------------


def test_nothing_kept_says_plainly_nothing_is_going(machine, capsys):
    out = run_output(capsys)
    assert "Nothing Routemark started is still going." in out


def test_nothing_kept_gives_the_empty_shape_in_json(machine, capsys):
    assert cli.main(["runs", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document == {"runs": [], "unreadable": [], "live_together": [], "waiting_for_a_decision": []}


# --- a live run is listed, a finished one is not -----------------------------


def test_a_live_run_is_listed_with_its_facts(running, capsys):
    only_where_processes_can_be_looked_at(*CAN_ASK)
    going, run_id = running()
    out = run_output(capsys)
    assert run_id in out
    assert "opencode" in out and "fakeprovider" in out and "fake-model" in out
    # The record was made without --controller, so the Controller is not recorded (OBS-7).
    assert "not recorded" in out
    # One of exactly three honest answers; the process is really there.
    assert "alive" in out


def test_a_finished_run_is_not_listed_as_going_and_is_listed_as_waiting(ready, capsys):
    """A finished run is not among those still going. Open, it is under "Waiting for a decision" (the
    founder, 2026-10-04: `runs` lists every run that finished and is neither merged nor abandoned)."""
    account, _ = go(ready)
    out = run_output(capsys)
    going, _, waiting = out.partition("\nWaiting for a decision:")
    assert account["run"] not in going
    assert "Nothing Routemark started is still going." in going
    assert account["run"] in waiting, out


# --- the three alive answers, each honest ------------------------------------


def test_a_record_with_no_process_says_cannot_tell_and_never_alive(machine, capsys):
    run_id = a_run_id("100000")
    # An older record: it names no delegate process, so whether it is alive
    # cannot be told. `progress._is_alive(None)` is None, which is "cannot tell".
    write_record(machine, run_id, {
        "run": run_id, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model", "started": "2026-09-19T10:10:00+00:00",
    })
    out = run_output(capsys)
    assert run_id in out
    assert "cannot tell" in out
    # For this run there is no "alive" claim either way.
    assert "alive" not in out


def test_a_process_that_is_not_this_run_is_not_alive(machine, capsys):
    only_where_processes_can_be_looked_at(*CAN_ASK)
    import os

    run_id = a_run_id("200000")
    # A live pid (our own) but a start time that is not its real one: the pid
    # is worn by a different process now, so this attempt is not alive.
    write_record(machine, run_id, {
        "run": run_id, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model", "started": "2026-09-19T10:10:00+00:00",
        "delegate_process": {"pid": os.getpid(), "since": "a start time that is not real"},
    })
    out = run_output(capsys)
    assert run_id in out
    assert "not alive" in out


# --- an unreadable record is listed, never dropped ---------------------------


def test_an_unreadable_record_is_listed_by_id_and_the_rest_still_show(machine, capsys):
    good = a_run_id("100000")
    write_record(machine, good, {
        "run": good, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model", "started": "2026-09-19T10:10:00+00:00",
    })
    no_file = a_run_id("200000")
    write_record(machine, no_file, None)  # a directory with no run.json
    wont_parse = a_run_id("300000")
    write_record(machine, wont_parse, None, raw="{ this is not json")
    out = run_output(capsys)
    assert good in out  # the good one still shows
    assert no_file in out and wont_parse in out  # both unreadable ones are named
    assert "could not read" in out or "unreadable" in out.lower()


def test_unreadable_ids_are_in_the_json(machine, capsys):
    no_file = a_run_id("200000")
    write_record(machine, no_file, None)
    assert cli.main(["runs", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert no_file in document["unreadable"]
    assert document["runs"] == []


# --- a direct run -----------------------------------------------------------


def test_a_direct_run_is_listed_as_work_the_controller_does_itself(machine, repo, capsys):
    from routemark import measure, project

    project.create(repo)
    account = measure.begin(repo, say=lambda _m: None)
    run_id = account["run"]
    out = run_output(capsys)
    assert run_id in out
    # No harness, and the command that closes it, filled in with the id.
    assert "opencode" not in out
    assert f"routemark direct end --run {run_id}" in out


# --- order, and carrying a run on -------------------------------------------


def test_runs_are_oldest_started_first(machine, capsys):
    older = a_run_id("100000")
    newer = a_run_id("200000")
    write_record(machine, newer, {
        "run": newer, "project": "/proj", "harness": "opencode", "provider": "p", "model": "m",
        "started": "2026-09-20T10:00:00+00:00",
    })
    write_record(machine, older, {
        "run": older, "project": "/proj", "harness": "opencode", "provider": "p", "model": "m",
        "started": "2026-09-19T10:00:00+00:00",
    })
    out = run_output(capsys)
    assert out.index(older) < out.index(newer)


def test_a_run_carrying_another_on_says_so(machine, capsys):
    earlier = a_run_id("100000")
    later = a_run_id("200000")
    write_record(machine, later, {
        "run": later, "project": "/proj", "harness": "opencode", "provider": "p", "model": "m",
        "started": "2026-09-20T10:00:00+00:00", "after": earlier,
    })
    out = run_output(capsys)
    assert earlier in out  # it names the run it carries on


# --- json mirrors the facts, and is the only thing on stdout -----------------


def test_json_mirrors_the_printed_facts_and_is_the_only_thing_on_stdout(machine, capsys):
    run_id = a_run_id("100000")
    write_record(machine, run_id, {
        "run": run_id, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model", "started": "2026-09-19T10:10:00+00:00",
    })
    assert cli.main(["runs", "--json"]) == 0
    captured = capsys.readouterr()
    document = json.loads(captured.out)  # one document, nothing else
    (one,) = document["runs"]
    assert one["run"] == run_id
    assert one["project"] == "/somewhere/proj"
    assert one["harness"] == "opencode"
    assert one["provider"] == "fakeprovider"
    assert one["model"] == "fake-model"
    assert one["controller"] == "not recorded"
    assert one["alive"] == "cannot tell"
    assert one["direct"] is False


# --- the help text names no internal ids -------------------------------------


def test_the_help_for_runs_names_no_internal_ids():
    commands = next(action for action in cli._parser()._actions if getattr(action, "choices", None)
                    and "runs" in action.choices)
    said = commands.choices["runs"].format_help()
    for id_shape in ("OBS-5", "OBS-6", "(Q-", "OBS-7"):
        assert id_shape not in said, said


def test_a_finished_with_run_is_not_listed_as_running(machine, capsys):
    """A5-review finding: `runs` must not offer a run that is over as one still going.

    A hard-killed delegate (exit -15) writes no `ended`; the user then abandons
    it, which records `abandoned` and not `ended`. Filtering on `ended` alone
    kept listing such a run forever, offering `progress`/`stop` for it. It is
    finished-with, so it is not "running now".
    """
    abandoned = a_run_id("aa0001")
    write_record(machine, abandoned, {
        "run": abandoned, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model",
        "started": "2026-09-19T10:10:00+00:00",
        "abandoned": {"at": "2026-09-19T10:20:00+00:00"}})  # no `ended`
    merged = a_run_id("bb0002")
    write_record(machine, merged, {
        "run": merged, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model",
        "started": "2026-09-19T10:10:00+00:00",
        "merge": {"commit": "c0ffee", "branch": "main", "at": "2026-09-19T10:30:00+00:00"}})
    out = run_output(capsys)
    assert abandoned not in out, out
    assert merged not in out, out
    assert "Nothing Routemark started is still going." in out, out


def test_a_hard_killed_run_carried_on_in_the_same_copy_is_not_listed_as_running(machine, capsys):
    """ROU-97's handover: a hard-killed run that a later attempt carried on is not running now.

    Its `routemark delegate` died with the Controller's process, so its record has a `started` and
    no `ended`; it was judged and carried on in the same copy, which writes `resumed_as` on it. The
    later attempt is listed itself while it runs, whatever it then did (here it merged). A plain
    hard-killed record, with no `resumed_as`, is still listed: nothing says it is over. The console's
    "running now" is the same document (`/api/runs`), so it leaves the carried-on run out too.
    """
    from routemark import console, runs

    carried = a_run_id("dd0004")
    later = a_run_id("ee0005")
    killed = a_run_id("ff0006")
    write_record(machine, carried, {
        "run": carried, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model",
        "started": "2026-09-19T10:10:00+00:00",
        "resumed_as": later})  # no `ended`: hard-killed, then carried on in the same copy
    write_record(machine, later, {
        "run": later, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model", "after": carried, "session": "ses_synthetic0005",
        "started": "2026-09-19T10:20:00+00:00", "ended": "2026-09-19T10:25:00+00:00",
        "merge": {"commit": "c0ffee", "branch": "main", "at": "2026-09-19T10:30:00+00:00"}})
    write_record(machine, killed, {
        "run": killed, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model",
        "started": "2026-09-19T10:40:00+00:00"})  # no `ended`, no `resumed_as`
    listed = [run["run"] for run in runs.unfinished()[0]]
    assert carried not in listed, listed
    assert listed == [killed], listed
    out = run_output(capsys)
    assert carried not in out, out
    assert killed in out, out
    assert [run["run"] for run in console._runs_document()["runs"]] == [killed]


def test_a_record_with_no_started_is_not_listed(machine, capsys):
    """A5-review finding: a record with no `started` was printed as "started None".

    Both writers of a record always set `started`, so this is a contract gap,
    not a live state; a run that has not started is not one that is running.
    """
    run_id = a_run_id("cc0003")
    write_record(machine, run_id, {
        "run": run_id, "project": "/somewhere/proj", "harness": "opencode",
        "provider": "fakeprovider", "model": "fake-model"})  # no started, no ended
    out = run_output(capsys)
    assert "started None" not in out, out
    assert run_id not in out, out
