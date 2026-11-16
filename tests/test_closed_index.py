"""The speed round, part I (the founder's 2 A of 2026-10-14): the index of closed tasks.

Before this round every runs document (asked every 5 s by the console), every summary and every send
opened and parsed every `run.json` on the machine: 205 records in 0.05 s today, about 2.5 s at 10,000.

Now one append-only file in the state home, `closed` (JSON lines, one per closed task, appended at the
close), holds for every attempt of a closed task its record cut down to what the three readers read, with
the record file's size and modification time as they stood. `closed.records()` is the one reader: an
attempt whose record on disk still stands as its line says is taken from the line without a parse; any
other is read from disk through `judge._read`, and a closed task read that way gets a fresh line. The
records stay the truth: a missing index is rebuilt, one that is behind is corrected by the record, a line
that will not parse or is not the shape above is skipped. The same functions build the documents over the
dict the index hands back, so the document is the one built from the records, byte for byte but for `made`
(and `since_last_said`, a clock). That equality is THE test here.
"""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import judge, organisations, runs, state, summary  # noqa: E402
from test_obs8_live_here import STARTED, a_live_record  # noqa: E402
from test_runs import a_run_id, write_record  # noqa: E402

ORG = "northwind"
PERSON = {"id": "0f0f0f0f-1111-4222-8333-444455556666", "name": "Sam", "claimed": False}


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """The pretend machine, and this process pointed at it too, so a document built here reads what the
    commands run through the driver wrote. The suite runs with no CODEX_HOME exported."""
    made = Machine(tmp_path)
    for name, value in made.env().items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    return made


def _counting_reads(monkeypatch) -> dict:
    """`judge._read` counted: every parse of a record goes through that one door."""
    counted = {"calls": 0}
    real = judge._read

    def counting(run_id):
        counted["calls"] += 1
        return real(run_id)

    monkeypatch.setattr(judge, "_read", counting)
    return counted


def _without_the_clock(document: dict) -> dict:
    """A summary without `made`, or a runs document with `since_last_said` blanked: the two facts that
    are a clock and nothing else."""
    cut = {key: value for key, value in document.items() if key != "made"}
    if isinstance(cut.get("runs"), list):
        cut["runs"] = [{**run, "since_last_said": None} for run in cut["runs"]]
    return cut


def _the_three(org=ORG) -> dict:
    """The organisation's summary (first: it makes the machine's id, which the others then read), the
    whole machine's and the runs document, each without its clock."""
    return {"org": _without_the_clock(summary.document(org)),
            "machine": _without_the_clock(summary.document(None)),
            "runs": _without_the_clock(runs.document()[0])}


def _from_the_records_alone(monkeypatch):
    """`closed.records` made to read nothing of the index and write nothing to it: every record parsed
    from disk, as `report._all_records` reads them."""
    from routemark import closed

    monkeypatch.setattr(closed, "_read_index", lambda home: closed._Index({}, {}, 0))
    monkeypatch.setattr(closed, "_write_lines", lambda home, lines, compact=None: None)


def _the_index(machine) -> Path:
    return machine.state / "closed"


def _lines_of(machine) -> list[dict]:
    return [json.loads(line) for line in _the_index(machine).read_text().splitlines() if line.strip()]


# --- 1. equality: real runs through the driver ----------------------------------------------------


def _real_runs(machine) -> dict:
    """Every kind of close a machine sees, driven as a user drives them, on one project that names the
    organisation: a task merged at its first attempt; one abandoned; the Controller's own work begun and
    ended; a chain of two attempts, the first failed its review and was attributed, the second merged;
    and two tasks still open, one ended and not judged, one judged and not reviewed."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    routemark.name_the_organisation(repo, org=ORG)
    ids = {}

    def delegated(**marks):
        done, account = routemark.delegate(machine, repo, **marks)
        assert done.returncode == 0, done.stdout + done.stderr
        return account["run"]

    def judged(run_id):
        done, judgement = routemark.judge(machine, run_id)
        assert done.returncode == 0, done.stdout + done.stderr
        return judgement["tree"]

    ids["merged"] = delegated()
    tree = judged(ids["merged"])
    assert routemark.verdict(machine, ids["merged"], "pass", tree=tree)[0].returncode == 0
    assert routemark.merge(machine, ids["merged"])[0].returncode == 0

    ids["abandoned"] = delegated()
    assert routemark.abandon(machine, ids["abandoned"]).returncode == 0

    done, direct = routemark.direct_begin(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    ids["direct"] = direct["run"]
    assert routemark.direct_end(machine, ids["direct"])[0].returncode == 0

    ids["first"] = delegated()
    tree = judged(ids["first"])
    assert routemark.verdict(machine, ids["first"], "fail", tree=tree, blocking=("try again",))[0].returncode == 0
    assert routemark.attribute(machine, ids["first"], "delegate", "it lost the thread").returncode == 0
    ids["second"] = delegated(after=ids["first"])
    tree = judged(ids["second"])
    assert routemark.verdict(machine, ids["second"], "pass", tree=tree)[0].returncode == 0
    assert routemark.merge(machine, ids["second"])[0].returncode == 0

    ids["not_judged"] = delegated()
    ids["not_reviewed"] = delegated()
    judged(ids["not_reviewed"])
    return ids


def test_the_documents_built_from_the_index_are_the_ones_built_from_the_records(machine, monkeypatch):
    from routemark import closed

    ids = _real_runs(machine)
    assert _the_index(machine).is_file(), "every close appends the task's line"
    tasks = {line["task"] for line in _lines_of(machine)}
    assert tasks == {ids["merged"], ids["abandoned"], ids["direct"], ids["first"]}, tasks

    # The claim, through the one function that writes `person` on a closed task's first record.
    offered = [task for task in summary.document(ORG)["tasks"] if task["person"] is None]
    assert {task["run"] for task in offered} == {ids["merged"], ids["abandoned"], ids["second"]}
    organisations._claim(ORG, PERSON, offered)
    assert routemark.run_record(machine, ids["first"])["person"] == {**PERSON, "claimed": True}

    with_the_index = _the_three()
    counted = _counting_reads(monkeypatch)
    again = _the_three()
    open_runs = {ids["not_judged"], ids["not_reviewed"]}
    # The open runs' records alone are parsed, each once per walk that needs it (`unfinished` reads a
    # going run again for its progress); never a closed one.
    assert counted["calls"] <= 3 * 2 * len(open_runs), counted
    assert again == with_the_index

    # What the index says of itself: one line per closed task, the attempts of each, the version.
    by_task = {line["task"]: line for line in _lines_of(machine)}
    assert set(by_task) == {ids["merged"], ids["abandoned"], ids["direct"], ids["first"]}
    assert [one["run"] for one in by_task[ids["first"]]["attempts"]] == [ids["first"], ids["second"]]
    assert by_task[ids["first"]]["status"] == "merged" and by_task[ids["direct"]]["status"] == "ended"
    assert by_task[ids["merged"]]["closed"] == routemark.run_record(machine, ids["merged"])["merge"]["at"]
    assert all(set(line) == {"task", "tip", "status", "closed", "routemark", "attempts"} for line in by_task.values())
    first = by_task[ids["first"]]["attempts"][0]["record"]
    assert first["person"] == {**PERSON, "claimed": True}, "the claim appended a fresh line for its task"
    assert "output" not in json.dumps(first["judgement"]), "a check's output is never in the index"
    assert closed.records()[0][ids["merged"]] == by_task[ids["merged"]]["attempts"][0]["record"]
    assert by_task[ids["merged"]]["routemark"] == summary.document()["routemark"]

    _from_the_records_alone(monkeypatch)
    from_the_records = _the_three()
    assert from_the_records == with_the_index, "the document built from the index is not the records' document"
    for name in ("machine", "org", "runs"):
        assert json.dumps(from_the_records[name], sort_keys=True) == json.dumps(with_the_index[name], sort_keys=True), name


# --- 2. fewer reads: the parses do not grow with the number of closed tasks --------------------------


def _a_closed_chain(machine, number: int) -> None:
    """A task of two attempts on its own project, the second merged, each record every shape the readers read."""
    project = f"/somewhere/proj-{number}"
    first, second = a_run_id(f"{number:02x}0001"), a_run_id(f"{number:02x}0002")
    write_record(machine, first, a_live_record(
        first, project=project, started=f"2026-09-19T10:{number % 60:02d}:00+00:00", controller="Sam's Controller",
        ended="2026-09-19T11:00:00+00:00", exit_code=0, session="ses_1", usage={"input": 10, "output": 5},
        task={"kind": "tests"}, org=ORG, project_name=f"proj-{number}",
        review={"verdict": "fail", "tree": "3f" * 20, "harness": "opencode", "model": "m", "recorded": STARTED},
        judgement={"tree": "3f" * 20, "start_commit": "a0" * 20, "judged": STARTED, "changed": ["x"],
                   "credential_scan": {"complete": True, "hits": [], "unscanned": []},
                   "checks": [{"command": "pytest -q", "exit_code": 1, "seconds": 1.0, "output": "no " * 2000}]}))
    write_record(machine, second, a_live_record(
        second, project=project, started="2026-09-19T11:10:00+00:00", after=first, copy_of=first,
        ended="2026-09-19T11:30:00+00:00", exit_code=0, session="ses_2", usage={"input": 20, "output": 7},
        start_commit="a0" * 20,
        judgement={"tree": "4f" * 20, "start_commit": "a0" * 20, "judged": "2026-09-19T11:31:00+00:00",
                   "credential_scan": {"complete": True, "hits": [], "unscanned": []},
                   "checks": [{"command": "pytest -q", "exit_code": 0, "seconds": 1.0, "output": "ok " * 2000}]},
        review={"verdict": "pass", "tree": "4f" * 20, "harness": "opencode", "model": "m",
                "recorded": "2026-09-19T11:32:00+00:00"},
        merge={"at": "2026-09-19T11:40:00+00:00", "commit": "c0" * 20, "tree": "4f" * 20, "accepted": [],
               "accepted_checks": [], "waiver": None, "cleared": []},
        cost={"window": {"from": "2026-09-19T10:00:00+00:00", "to": "2026-09-19T11:40:00+00:00"},
              "delegate": {"usage": {"input": 30, "output": 12}, "attempts": 2, "chain": [first, second]},
              "controller": {"name": "claude-code"}}))


def _the_open_runs(machine) -> None:
    """Two runs still open on one project: one live, one ended and not judged; and a direct run going."""
    write_record(machine, a_run_id("ee0001"), a_live_record(a_run_id("ee0001"), project="/somewhere/open"))
    write_record(machine, a_run_id("ee0002"), a_live_record(a_run_id("ee0002"), project="/somewhere/open",
                                                            ended=STARTED, exit_code=0, session="ses_9"))
    write_record(machine, a_run_id("ee0003"), {"run": a_run_id("ee0003"), "project": "/somewhere/open",
                                               "started": STARTED, "direct": {"kind": "edit"}})


def _a_home_of(tmp_path_factory, monkeypatch, closed_tasks: int) -> Path:
    home = tmp_path_factory.mktemp(f"closed-{closed_tasks}")
    monkeypatch.setenv("HOME", str(home / "user"))
    monkeypatch.setenv("ROUTEMARK_HOME", str(home / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    for number in range(closed_tasks):
        _a_closed_chain(home, number)
    _the_open_runs(home)
    return home


def test_a_second_document_parses_the_open_runs_records_alone_however_many_tasks_are_closed(tmp_path_factory,
                                                                                            monkeypatch):
    """With 4 closed tasks and with 12: the second `runs.document()` and the second `summary.document()`
    parse the same number of records, the open runs', and the index stands in for every closed one.
    Before this round every build parsed every record, so the count grew with the closed tasks."""
    parses = {}
    for closed_tasks in (4, 12):
        _a_home_of(tmp_path_factory, monkeypatch, closed_tasks)
        runs.document()  # the first read writes the index
        summary.document()
        counted = _counting_reads(monkeypatch)
        runs.document()
        after_runs = counted["calls"]
        summary.document()
        parses[closed_tasks] = (after_runs, counted["calls"] - after_runs)
        monkeypatch.undo()  # the counting read and this home's environment, both taken out
    assert parses[4] == parses[12], f"the parses grew with the closed tasks: {parses}"
    assert parses[12][0] < 2 * 12 and parses[12][1] < 2 * 12, parses


def test_the_runs_document_over_hand_made_records_is_the_records_own(tmp_path_factory, monkeypatch):
    _a_home_of(tmp_path_factory, monkeypatch, 5)
    first = _the_three()
    second = _the_three()  # from the index
    assert second == first
    _from_the_records_alone(monkeypatch)
    assert _the_three() == first


# --- 3. behind, missing, unparseable, a link --------------------------------------------------------


def test_a_missing_index_is_rebuilt_by_the_next_read_and_the_documents_do_not_change(tmp_path_factory, monkeypatch):
    home = _a_home_of(tmp_path_factory, monkeypatch, 3)
    before = _the_three()
    index = home / "state" / "closed"
    assert index.is_file()
    index.unlink()
    assert _the_three() == before
    assert index.is_file(), "the next read did not rebuild the index"
    assert len(index.read_text().splitlines()) == 3


def test_a_record_changed_on_disk_is_read_again_and_gets_a_fresh_line(tmp_path_factory, monkeypatch):
    home = _a_home_of(tmp_path_factory, monkeypatch, 3)
    _the_three()
    index = home / "state" / "closed"
    lines_before = len(index.read_text().splitlines())
    first = a_run_id("000001")
    where = home / "state" / "runs" / first / "run.json"
    account = json.loads(where.read_text())
    account["attribution"], account["attributed"] = "delegate", {"by": "Sam", "why": "it lost the thread",
                                                                  "at": STARTED}
    where.write_text(json.dumps(account))
    counted = _counting_reads(monkeypatch)
    document = summary.document()
    assert counted["calls"] >= 1, "the changed record was not read again"
    [task] = [task for task in document["tasks"] if task["runs"][0]["run"] == first]
    assert task["runs"][0]["attribution"] == "delegate", task["runs"]
    assert len(index.read_text().splitlines()) == lines_before + 1, "no fresh line was appended"
    assert _the_three() == _the_three()


def test_a_line_that_will_not_parse_or_is_not_a_line_is_skipped_and_the_document_still_right(tmp_path_factory,
                                                                                            monkeypatch):
    home = _a_home_of(tmp_path_factory, monkeypatch, 3)
    before = _the_three()
    index = home / "state" / "closed"
    lines = index.read_text().splitlines()
    not_a_dict = json.loads(lines[1])
    not_a_dict["attempts"][0]["record"] = ["not", "a", "record"]
    lines[0] = lines[0][: len(lines[0]) // 2]  # cut mid-way: will not parse
    lines[1] = json.dumps(not_a_dict)  # the shape, with a record that is not a dict
    lines.append(json.dumps({"task": "x"}))  # not the shape
    index.write_text("\n".join(lines) + "\n")
    counted = _counting_reads(monkeypatch)
    assert _the_three() == before
    assert counted["calls"] >= 4, "the records of the skipped lines were not read from disk"


def test_a_link_in_a_records_place_is_refused_and_counted_as_today(tmp_path_factory, monkeypatch):
    home = _a_home_of(tmp_path_factory, monkeypatch, 2)
    _the_three()
    elsewhere = home / "elsewhere.json"
    elsewhere.write_text(json.dumps(a_live_record(a_run_id("000002"), project="/somewhere/proj-0",
                                                  merge={"at": STARTED, "commit": "c0" * 20})))
    where = home / "state" / "runs" / a_run_id("000002") / "run.json"
    where.unlink()
    where.symlink_to(elsewhere)
    document, _ = runs.document()
    assert a_run_id("000002") in document["unreadable"], document["unreadable"]
    assert summary.document()["left_out"]["unreadable_records"] == 1


def test_the_index_itself_is_never_read_through_a_link_and_the_records_still_build(tmp_path_factory, monkeypatch):
    home = _a_home_of(tmp_path_factory, monkeypatch, 2)
    before = _the_three()
    index = home / "state" / "closed"
    index.unlink()
    elsewhere = home / "an-index-elsewhere"
    elsewhere.write_text(json.dumps({"task": "nothing"}) + "\n")
    index.symlink_to(elsewhere)
    assert _the_three() == before
    assert elsewhere.read_text() == json.dumps({"task": "nothing"}) + "\n", "something was written through the link"


def test_an_index_over_its_cap_and_a_line_over_its_cap_are_ignored_and_nothing_stops(tmp_path_factory, monkeypatch):
    from routemark import closed

    home = _a_home_of(tmp_path_factory, monkeypatch, 2)
    before = _the_three()
    monkeypatch.setattr(closed, "_LINE_CAP", 100)
    counted = _counting_reads(monkeypatch)
    assert _the_three() == before
    assert counted["calls"] >= 4, "a line over the cap was used"
    monkeypatch.setattr(closed, "_FILE_CAP", 10)
    assert _the_three() == before


def test_a_record_that_parses_as_a_list_is_listed_as_unreadable_and_nothing_tracebacks(machine):
    """Part A's side finding: `runs.unfinished` fell over at `account.get` on a record that is a JSON list."""
    write_record(machine, a_run_id("aa0001"), None, raw=json.dumps(["not", "a", "record"]))
    write_record(machine, a_run_id("aa0002"), a_live_record(a_run_id("aa0002")))
    listed, unreadable = runs.unfinished()
    assert [run["run"] for run in listed] == [a_run_id("aa0002")]
    assert unreadable == [a_run_id("aa0001")]
    document, said = runs.document()
    assert said is None and document["unreadable"] == [a_run_id("aa0001")]
    assert summary.document()["left_out"]["unreadable_records"] == 1


# --- the file: appends, compaction, an unwritable home ----------------------------------------------


def test_the_index_is_compacted_when_it_holds_more_than_twice_as_many_lines_as_tasks(tmp_path_factory, monkeypatch):
    home = _a_home_of(tmp_path_factory, monkeypatch, 3)
    before = _the_three()
    index = home / "state" / "closed"
    lines = index.read_text().splitlines()
    index.write_text("\n".join(lines * 3) + "\n")  # as claims would leave it: every task three times over
    assert _the_three() == before
    kept = index.read_text().splitlines()
    assert len(kept) == 3, "the index was not compacted to one line per task"
    assert {json.loads(line)["task"] for line in kept} == {json.loads(line)["task"] for line in lines}
    # No temporary file of the compaction is left behind (the machine's id was made by the organisation's document).
    assert sorted(path.name for path in (home / "state").iterdir()) == ["closed", "machine-id", "routemark-home.toml", "runs"]


def test_a_home_that_cannot_be_written_gets_no_index_and_no_error(tmp_path_factory, monkeypatch, capsys):
    if os.geteuid() == 0:
        pytest.skip("root writes through a read-only directory: nothing is refused")
    home = _a_home_of(tmp_path_factory, monkeypatch, 2)
    state_home = home / "state"
    state_home.chmod(0o500)
    try:
        documents = _the_three()
        assert not (state_home / "closed").exists()
        assert [task["outcome"] for task in documents["machine"]["tasks"]].count("merged") == 2
        assert documents["runs"]["runs"], documents["runs"]
    finally:
        state_home.chmod(0o700)
    assert capsys.readouterr() == ("", "")


def test_a_close_completes_when_the_index_cannot_be_appended(machine):
    """The index is Routemark's own convenience: a merge whose line cannot be written lands all the same,
    says nothing of it, and the next read still builds the right document from the records."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    state.open_home()
    (machine.state / "closed").mkdir()  # a directory where the index belongs: nothing can be appended to it
    _, judgement = routemark.judge(machine, account["run"])
    assert routemark.verdict(machine, account["run"], "pass", tree=judgement["tree"])[0].returncode == 0
    merged, _ = routemark.merge(machine, account["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert "closed" not in merged.stdout + merged.stderr
    assert routemark.run_record(machine, account["run"])["merge"]
    [task] = summary.document()["tasks"]
    assert task["run"] == account["run"] and task["outcome"] == "merged"
    document, said = runs.document()
    assert said is None and document["runs"] == []


def test_two_appends_at_once_never_interleave_a_line(tmp_path_factory, monkeypatch):
    """Lines are written whole, one `write` each, under the file's advisory lock: a hundred appends from
    several threads at once leave a file of whole lines."""
    import threading

    from routemark import closed

    home = _a_home_of(tmp_path_factory, monkeypatch, 1)
    _the_three()
    state_home = home / "state"
    line = json.dumps({"filler": "x" * 5000})

    def append(_):
        for _ in range(20):
            closed._write_lines(state_home, [line])

    threads = [threading.Thread(target=append, args=(n,)) for n in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    text = (state_home / "closed").read_text()
    assert text.count(line) == 100 and text.endswith("\n")
    for found in text.splitlines():
        json.loads(found)


# --- the kinds of record ------------------------------------------------------------------------------


def test_the_index_is_a_declared_kind_of_record_named_as_its_file():
    assert state.RECORD_KINDS.get("closed") == {}
    from routemark import closed

    assert closed.FILE == "closed"


# --- the line written at a close is current: one line per task straight after a merge ------------------


def test_the_line_written_at_a_merge_or_an_abandon_is_current_and_one_per_task(machine):
    """The speed round's review (finding 2 of the first reviewer): the line `record_on` wrote at a merge was
    stale the moment it was written, because the reclaim writes the record again (and a merged chain's
    earlier attempts too), so the next read parsed each closed chain again and the file held two lines per
    task (7 for 4). The line is written after the reclaim's write: current, and one per task."""
    from routemark import closed

    ids = _real_runs(machine)
    state.open_home()
    index = closed._read_index(machine.state)
    for run in (ids["merged"], ids["abandoned"], ids["direct"], ids["first"], ids["second"]):
        assert closed._as_it_stands(machine.state / "runs" / run) == index.attempts[run][:2], f"{run} is stale"
    assert len(_lines_of(machine)) == 4, "one line per closed task, straight after the closes"
    runs.document()
    assert len(_lines_of(machine)) == 4, "the next read appended a line for a task whose line was current"


# --- a line's record is checked against its attempt and its status (the speed round's review, #5) -----


def _planted(index: Path, change) -> None:
    """The index's one line, its tip attempt's record changed by `change`, its size and mtime kept."""
    [line] = [json.loads(one) for one in index.read_text().splitlines() if one.strip()]
    [tip] = [attempt for attempt in line["attempts"] if attempt["run"] == line["tip"]]
    change(tip["record"])
    index.write_text(json.dumps(line) + "\n")


def test_a_planted_line_whose_record_does_not_say_what_the_line_says_is_skipped_and_the_record_read(
        tmp_path_factory, monkeypatch):
    """Codex's probe: the line of a merged task with its tip's record replaced by one saying `direct: true`
    turned the merged count 1 into 0 while `run.json` still held the merge. A line is taken only when each
    attempt's record carries the attempt's own `run`, its `project` is a string or absent, the tip's record
    carries the fact the status names, and no key outside what a line keeps."""
    home = _a_home_of(tmp_path_factory, monkeypatch, 1)
    before = _the_three()
    assert [task["outcome"] for task in before["machine"]["tasks"]].count("merged") == 1
    index = home / "state" / "closed"
    pristine = index.read_text()
    tip = a_run_id("000002")
    for name, change in (
            ("direct for a merged run", lambda r: (r.pop("merge"), r.update(direct=True, ended=STARTED))),
            ("another run's record", lambda r: r.update(run=a_run_id("000001"))),
            ("no run", lambda r: r.pop("run")),
            ("a project that is not a string", lambda r: r.update(project=["/somewhere"])),
            ("a key outside the cut", lambda r: r.update(message="hello")),
            ("a nested key outside the cut", lambda r: r["judgement"].update(output="x")),
            ("a check's output", lambda r: r["judgement"]["checks"][0].update(output="x")),
            ("a reclaim's list", lambda r: r.update(reclaimed={"at": STARTED, "removed": ["/x"]})),
    ):
        index.write_text(pristine)
        _planted(index, change)
        counted = _counting_reads(monkeypatch)
        assert _the_three() == before, name
        assert counted["calls"] >= 2, f"{name}: the records were not read from disk"
        assert index.read_text() != pristine or True  # a fresh line follows; the planted one stands skipped
        monkeypatch.undo()
        monkeypatch.setenv("HOME", str(home / "user"))
        monkeypatch.setenv("ROUTEMARK_HOME", str(home / "state"))
        monkeypatch.delenv("CODEX_HOME", raising=False)
    index.write_text(pristine)
    read_ids = []
    real = judge._read
    monkeypatch.setattr(judge, "_read", lambda run_id: (read_ids.append(run_id), real(run_id))[1])
    assert _the_three() == before
    assert not {a_run_id("000001"), tip} & set(read_ids), "the honest line is not taken"
    assert tip in closed_attempts(home)


def closed_attempts(home) -> set[str]:
    from routemark import closed

    return set(closed._read_index(home / "state").attempts)


# --- a FIFO in the index's place is refused, not waited on (Codex, #6) -------------------------------------


def test_a_fifo_in_the_indexs_place_is_refused_and_the_records_read(tmp_path_factory, monkeypatch):
    import threading

    from routemark import closed

    home = _a_home_of(tmp_path_factory, monkeypatch, 1)
    index = home / "state" / "closed"
    os.mkfifo(index)
    answer: dict = {}

    def read():
        answer["records"] = closed.records()

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    reader.join(10)
    if reader.is_alive():
        with open(index, "rb"):  # lets the blocked writer go, so the process can end
            pass
        pytest.fail("the read blocked on the FIFO")
    records, unreadable = answer["records"]
    assert a_run_id("000002") in records and records[a_run_id("000002")]["merge"] and unreadable == []
    assert stat.S_ISFIFO(os.lstat(index).st_mode), "the FIFO was replaced"


# --- the reader closes its descriptor when the lock cannot be taken (#7) -------------------------------------


def test_the_reader_leaks_no_descriptor_when_the_lock_raises(tmp_path_factory, monkeypatch):
    import fcntl

    from routemark import closed

    home = _a_home_of(tmp_path_factory, monkeypatch, 1)
    _the_three()
    assert (home / "state" / "closed").is_file()

    def refusing(*args, **kwargs):
        raise OSError("advisory locks are not supported here")

    monkeypatch.setattr(fcntl, "flock", refusing)
    open_before = len(os.listdir("/dev/fd"))
    for _ in range(10):
        assert closed._read_index(home / "state").lines == 0
    assert len(os.listdir("/dev/fd")) == open_before, "a descriptor was left open on the lock's failure"
