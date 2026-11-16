"""The speed round, part A (ROU-165, cause 1): the records are read ONCE per `runs` document.

Before this round `runs.live_together` walked every record to find the projects, then asked
`progress.live_here` once per project, and each call read every record again; then
`_holds_the_chain` read each chained record from disk once more through `judge.gave_its_work_back`.
On the MacBook's home (199 records, 26 projects) that was 8,250 reads where 205 would do, 1.3 s an
answer, asked every 5 s by the console.

Now `live_together` reads the records once (`progress._records_that_read`, the one walk) and hands
them to each `live_here`, and `_holds_the_chain` answers from those records: the rule stays
`judge.gave_its_work_back`'s, word for word, applied to records already read. The document is the one
it was: the fixture under `tests/fixtures/runs_document/` was recorded from the code BEFORE the change,
on the records `a_pretend_machines_records` plants.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import judge, progress, runs
from test_discover import machine  # noqa: F401  (fixture)
from test_obs8_live_here import STARTED, a_live_record
from test_runs import a_run_id, write_record

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "runs_document" / "before.json"


def a_projects_records(machine, number: int, per_project: int) -> None:
    """`per_project` records on project `number`, every shape `live_here` and the chain rule read.

    The first is live; the second carries it on and was abandoned AND reclaimed (so the first stands
    for its chain again: `gave_its_work_back`); the third carries the second on and still holds its
    chain; the rest are live, merged, or ended having done no work, in turn.
    """
    project = f"/somewhere/proj-{number}"
    ids = [a_run_id(f"{number:02x}{position:04x}") for position in range(per_project)]
    for position, run_id in enumerate(ids):
        started = f"2026-09-19T10:{position:02d}:00+00:00"
        if position == 0:
            account = a_live_record(run_id, project=project, started=started, controller="Sam's Controller",
                                    ended="2026-09-19T11:00:00+00:00", session="ses_1")
        elif position == 1:
            account = a_live_record(run_id, project=project, started=started, after=ids[0], copy_of=ids[0],
                                    abandoned={"at": STARTED}, reclaimed={"at": STARTED}, resumed_as=ids[2])
        elif position == 2:
            account = a_live_record(run_id, project=project, started=started, after=ids[1], copy_of=ids[0])
        elif position % 3 == 0:
            account = a_live_record(run_id, project=project, started=started, scope=["src", "docs"])
        elif position % 3 == 1:
            account = a_live_record(run_id, project=project, started=started,
                                    merge={"at": "2026-09-21T10:00:00+00:00", "commit": "ab" * 20})
        else:
            account = a_live_record(run_id, project=project, started=started,
                                    ended="2026-09-19T10:30:00+00:00", exit_code=1)
        write_record(machine, run_id, account)


def a_pretend_machines_records(machine, projects: int, per_project: int) -> None:
    """`projects` projects of `per_project` records each, plus the odd ones every walk must skip or keep."""
    for number in range(projects):
        a_projects_records(machine, number, per_project)
    write_record(machine, a_run_id("ffff01"), None)  # a run with no record at all: unreadable
    write_record(machine, a_run_id("ffff02"), None, raw="not json")  # one that will not parse
    write_record(machine, a_run_id("ffff04"), {"run": a_run_id("ffff04"), "project": "/somewhere/proj-0",
                                               "started": STARTED, "direct": {"kind": "edit"}})  # the Controller's own work
    write_record(machine, a_run_id("ffff05"), {"run": a_run_id("ffff05"), "project": "/somewhere/proj-0"})  # never started


def _counting(monkeypatch, name: str) -> dict:
    """`judge.<name>` wrapped to count its calls, the way the speed round's measuring script did.

    The wrapper is put in place for ONE build and taken out again by `_reads_while`, so a count
    is one build's own."""
    counted = {"calls": 0, "real": getattr(judge, name)}

    def counting(*args, **kwargs):
        counted["calls"] += 1
        return counted["real"](*args, **kwargs)

    monkeypatch.setattr(judge, name, counting)
    return counted


def _reads_while(monkeypatch, build) -> tuple[int, int]:
    """How many times a record was read at `judge._read`, and how many paths to a record were built
    at `judge.where_a_run_is_kept` (every read of a record, by either door, builds one), while
    `build()` ran."""
    reads, paths = _counting(monkeypatch, "_read"), _counting(monkeypatch, "where_a_run_is_kept")
    build()
    monkeypatch.setattr(judge, "_read", reads["real"])
    monkeypatch.setattr(judge, "where_a_run_is_kept", paths["real"])
    return reads["calls"], paths["calls"]


def _on_a_pretend_machine(tmp_path_factory, monkeypatch, projects: int, per_project: int) -> dict:
    """The reads each part of `runs.document()` makes on `projects` projects of `per_project` records."""
    home = tmp_path_factory.mktemp(f"projects-{projects}")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(home / "state"))
    a_pretend_machines_records(home, projects, per_project)
    counted = {}
    for name in ("unfinished", "live_together", "waiting_for_a_decision", "document"):
        counted[name] = _reads_while(monkeypatch, getattr(runs, name))
    counted["document_again"] = _reads_while(monkeypatch, runs.document)  # the index of closed tasks now stands
    document, _ = runs.document()
    assert len(document["live_together"]) == projects, "every project has more than one live run"
    assert document["waiting_for_a_decision"], document
    counted["directories"] = len(list((home / "state" / "runs").iterdir()))
    return counted


@pytest.mark.parametrize("projects", [4, 6])
def test_the_record_reads_of_a_runs_document_do_not_grow_with_the_number_of_projects(tmp_path_factory, monkeypatch,
                                                                                   projects):
    """Six records a project, on 4 projects and on 6: `live_together` reads each record on disk exactly
    once, whatever the number of projects, and nothing past `judge._read` (before this round each
    `live_here` read every record again, 4 or 6 walks for one, and each chained record was read from
    disk once more, past the one door); `waiting_for_a_decision` the same. The whole document reads
    the records ONCE, through the index of closed tasks (part I of the round, `closed.records`), and
    hands them to its three parts: no more reads than `runs.unfinished`'s own walk makes (every record
    once, and a going run's again for its progress and its questions), however many projects there
    are; and once the index stands, a second document reads fewer still (the closed tasks' from their
    lines: `tests/test_closed_index.py` pins that the count does not grow with them)."""
    counted = _on_a_pretend_machine(tmp_path_factory, monkeypatch, projects, 6)
    once = (counted["directories"], counted["directories"])  # every record read once, every read through the door
    assert counted["live_together"] == once, counted
    assert counted["waiting_for_a_decision"] == once, counted
    assert counted["document"] == counted["unfinished"], counted
    assert counted["document_again"] < counted["document"], counted


def test_live_here_answers_from_the_records_it_is_handed(machine):
    """Handed records, `live_here` reads them and not the disk: the disk here holds nothing. The chain
    rule is applied to the same records: B carried A on and gave the work back (abandoned AND
    reclaimed), so A is live again, as it would be read from disk."""
    first, second = a_run_id("100000"), a_run_id("200000")
    records = {first: a_live_record(first),
               second: a_live_record(second, after=first, copy_of=first,
                                     abandoned={"at": STARTED}, reclaimed={"at": STARTED})}
    told = progress.live_here("/somewhere/proj", ["src"], records=records)
    assert [one["run"] for one in told["live"]] == [first], told
    assert progress.live_here("/somewhere/proj", ["src"]) == {
        "project": "/somewhere/proj", "live": [], "merged": [], "merged_more": 0, "overlaps": [], "between": []}


def test_a_later_attempt_that_still_holds_the_chain_in_the_records_handed_in_hides_the_run_it_carries_on(machine):
    first, second, third = a_run_id("100000"), a_run_id("200000"), a_run_id("300000")
    records = {first: a_live_record(first),
               # abandoned and reclaimed, but what carried IT on still holds the work: A -> B -> C
               second: a_live_record(second, after=first, copy_of=first, resumed_as=third,
                                     abandoned={"at": STARTED}, reclaimed={"at": STARTED}),
               third: a_live_record(third, after=second, copy_of=first)}
    told = progress.live_here("/somewhere/proj", records=records)
    assert [one["run"] for one in told["live"]] == [third], told


def test_the_chain_rule_over_records_handed_in_is_the_one_the_after_gate_reads_from_disk(machine):
    """`judge.gave_its_work_back` over a dict of records says what it says over the disk, for every
    shape of chain: nothing missing or unreadable is ever 'yes'."""
    a, b, c = a_run_id("100000"), a_run_id("200000"), a_run_id("300000")
    gave = {"abandoned": {"at": STARTED}, "reclaimed": {"at": STARTED}}
    chains = {
        "abandoned and reclaimed": {b: a_live_record(b, after=a, **gave)},
        "abandoned, not reclaimed": {b: a_live_record(b, after=a, abandoned={"at": STARTED})},
        "carried on by one that holds": {b: a_live_record(b, after=a, resumed_as=c, **gave),
                                         c: a_live_record(c, after=b)},
        "carried on by one that gave back": {b: a_live_record(b, after=a, resumed_as=c, **gave),
                                             c: a_live_record(c, after=b, **gave)},
        "carried on by one that is missing": {b: a_live_record(b, after=a, resumed_as=c, **gave)},
        "a chain that loops": {b: a_live_record(b, after=a, resumed_as=c, **gave),
                               c: a_live_record(c, after=b, resumed_as=b, **gave)},
    }
    for name, records in chains.items():
        for run_id, account in records.items():
            write_record(machine, run_id, account)
        assert judge.gave_its_work_back(b, records) == judge.gave_its_work_back(b), name
        for run_id in records:
            (machine / "state" / "runs" / run_id / "run.json").unlink()
    assert judge.gave_its_work_back(b, {}) is False
    assert judge.gave_its_work_back(a_run_id("missing"), {}) is False


def test_the_runs_document_is_the_one_it_was_before_the_records_were_read_once(machine):
    """Recorded from the code before this round on the same records; nothing in it may change."""
    a_pretend_machines_records(machine, 3, 6)
    document, said = runs.document()
    assert said is None
    recorded = json.loads(FIXTURE.read_text())
    assert document == recorded


if __name__ == "__main__":  # pragma: no cover -- records the fixture: run ONCE, from the code before the change
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        home = Path(scratch)
        os.environ["HOME"] = str(home)
        os.environ["ROUTEMARK_HOME"] = str(home / "state")
        a_pretend_machines_records(home, 3, 6)
        document, said = runs.document()
        assert said is None, said
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps(document, indent=1, sort_keys=False) + "\n")
        print(f"recorded {FIXTURE}")
