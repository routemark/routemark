"""TEAM-1: `routemark summary --json` and the console's `/api/summary`, the ordinary tests.

The guarantee itself -- exactly the listed facts and nothing else, the planted
text, file name, credential and customer's kind shown absent -- is
`tests/charter/test_team_1_summary_guarantees.py`. These are the rest: the
document's shape on an empty home, the numbered name where two projects share a
last folder, the opt-in read from the project's own file and only as
`true`, the attempt facts as the record has them, no money figure, nothing
written under the home, and the console serving the same document.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from routemark import cli, console, project, summary

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture: the pretend machine)

STARTED, ENDED = "2026-09-24T20:00:00+00:00", "2026-09-24T20:30:00+00:00"


def _strings(value) -> list[str]:
    """Every string in a document, keys included."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for pair in value.items() for part in pair for s in _strings(part)]
    if isinstance(value, list):
        return [s for inner in value for s in _strings(inner)]
    return []


def _apart_from_when_it_was_made(document: dict) -> dict:
    """A document without `made`, the time it was made: two documents of the same facts, printed a
    moment apart, differ in that and in nothing else."""
    return {key: value for key, value in document.items() if key != "made"}


def _run(project_path, **facts):
    return {"project": project_path, "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
            "started": STARTED, **facts}


def _ended(project_path, **facts):
    """An attempt that ended having done work: a session, exit 0. A fact given wins over these."""
    return _run(project_path, **{"ended": ENDED, "exit_code": 0, "session": "ses_1",
                                 "usage": {"input": 10, "output": 5}, **facts})


# --- the command ----------------------------------------------------------------------


def test_an_empty_home_gives_the_documents_shape_with_nothing_in_it(machine):
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["projects"] == [] and document["tasks"] == [] and document["notes"] == []
    assert document["direct"] == {"total": 0, "ended": 0}
    assert document["failures"]["counted"] == 0
    assert document["left_out"] == {"unreadable_records": 0, "no_cost_recorded": 0}
    assert done.stdout.count("\n") == 1, "with --json stdout is one line and nothing else"


def test_without_json_the_same_document_is_printed_for_a_person(machine):
    routemark.a_record_holding(machine, _run("/somewhere/app"))
    _, document = routemark.summary(machine)
    said = routemark.summary_said(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert _apart_from_when_it_was_made(json.loads(said.stdout)) == _apart_from_when_it_was_made(document)
    assert said.stdout.count("\n") > 1, "printed for a person: over several lines"


def test_a_projects_name_is_its_last_folder_never_its_path(machine):
    routemark.a_record_holding(machine, _run("/Users/someone/work/app"))
    done, document = routemark.summary(machine)
    assert document["projects"] == [{"name": "app", "numbered": False, "tasks": 1}]
    assert document["tasks"][0]["project"] == "app"
    assert "/Users/someone" not in done.stdout


def test_where_two_projects_share_a_last_folder_each_is_numbered_and_the_summary_says_so(machine):
    """`/x/app` beside `/y/x/app`: the summary names both by the last folder alone, "app" and "app 2" in path
    order, and a note says why (the founder's 2 A of 2026-10-08, after the reviews). Nothing above the last
    folder, not even the one folder `report` would print beside a shared name, leaves the machine."""
    routemark.a_record_holding(machine, _run("/x/app"))
    routemark.a_record_holding(machine, _run("/y/x/app"))
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    names = {row["name"]: row["numbered"] for row in document["projects"]}
    assert names == {"app": False, "app 2": True}, document["projects"]
    assert not [s for s in _strings(document) if "/" in s], "a path, or a folder above the last, left the machine"
    assert any("app 2" in note and "last folder" in note for note in document["notes"]), document["notes"]


def test_a_task_with_no_kind_has_none_and_is_not_hashed(machine):
    routemark.a_record_holding(machine, _run("/a/app"))
    _, document = routemark.summary(machine)
    assert document["tasks"][0]["kind"] is None and document["tasks"][0]["kind_hashed"] is False


def test_the_kind_is_a_stable_hash_of_the_label_without_the_opt_in(machine):
    routemark.a_record_holding(machine, _run("/a/app", task={"kind": "  tidy  "}))
    _, document = routemark.summary(machine)
    task = document["tasks"][0]
    assert task["kind"] == hashlib.sha256(b"tidy").hexdigest()[:16] and len(task["kind"]) == 16
    assert task["kind_hashed"] is True
    assert any("hash" in note for note in document["notes"]), document["notes"]


def test_the_opt_in_counts_only_as_true_in_the_projects_own_file(machine):
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    where = repo / routemark.the_project_file()
    as_added = where.read_text()
    where.write_text(f'{project.TASK_TEXT_IN_SUMMARY} = "yes"\n' + as_added)
    routemark.a_record_holding(machine, _run(str(repo.resolve()), contract={"task": "the task"},
                                             task={"kind": "tidy"}))
    _, document = routemark.summary(machine)
    assert "task" not in document["tasks"][0] and document["tasks"][0]["kind_hashed"] is True
    where.write_text(f"{project.TASK_TEXT_IN_SUMMARY} = true\n" + as_added)
    _, document = routemark.summary(machine)
    assert document["tasks"][0]["task"] == "the task" and document["tasks"][0]["kind"] == "tidy"
    assert any("task text" in note for note in document["notes"]), document["notes"]


def test_a_project_whose_file_cannot_be_read_has_not_opted_in(machine):
    routemark.a_record_holding(machine, _run(str(machine.tmp / "gone"), contract={"task": "the task"}))
    broken = machine.tmp / "broken"
    broken.mkdir()
    (broken / routemark.the_project_file()).write_text("this is not toml = = =\n")
    routemark.a_record_holding(machine, _run(str(broken), contract={"task": "the task"}))
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert all("task" not in task for task in document["tasks"])
    assert "the task" not in done.stdout


def test_the_attempt_facts_are_the_records_own(machine):
    chain_first = routemark.a_record_holding(machine, _ended(
        "/a/app", exit_code=1, attribution="delegate",
        attributed={"by": "someone", "why": "it gave up", "at": ENDED}))
    tip = routemark.a_record_holding(machine, _ended(
        "/a/app", after=chain_first, start_commit="a0" * 20,
        judgement={"tree": "3f" * 20, "start_commit": "a0" * 20, "judged": "2026-09-24T20:40:00+00:00",
                   "credential_scan": {"complete": True, "hits": [{"kind": "api_key", "path": "x", "line": 1}],
                                       "unscanned": []}},
        review={"verdict": "fail", "tree": "3f" * 20, "harness": "opencode", "model": "m", "findings": [],
                "recorded": "2026-09-24T20:50:00+00:00"},
        adversarial_reviews=[{"verdict": "pass", "tree": "3f" * 20, "harness": "h", "model": "n", "findings": [],
                              "recorded": "2026-09-24T20:55:00+00:00"}]))
    _, document = routemark.summary(machine)
    [task] = document["tasks"]
    assert task["run"] == tip and task["attempts"] == 2 and task["outcome"] == "in-flight"
    first, last = task["runs"]
    assert first == {"run": chain_first, "started": STARTED, "ended": ENDED, "judged": None, "failed": True,
                     "attribution": "delegate", "verdicts": [], "credential_scan_clean": None,
                     "category": None, "checks": None}
    assert last["failed"] is True and last["attribution"] == "unattributed"  # its review said fail
    assert last["judged"] == "2026-09-24T20:40:00+00:00" and last["credential_scan_clean"] is False
    assert last["verdicts"] == [
        {"verdict": "fail", "harness": "opencode", "model": "m", "adversarial": False,
         "recorded": "2026-09-24T20:50:00+00:00"},
        {"verdict": "pass", "harness": "h", "model": "n", "adversarial": True,
         "recorded": "2026-09-24T20:55:00+00:00"}]


def test_a_clean_scan_is_said_clean_and_an_incomplete_one_is_not_said_either_way(machine):
    routemark.a_record_holding(machine, _ended("/a/app", judgement={
        "tree": "3f" * 20, "start_commit": "a0" * 20, "judged": "2026-09-24T20:40:00+00:00",
        "credential_scan": {"complete": True, "hits": [], "unscanned": []}}))
    routemark.a_record_holding(machine, _ended("/b/app", judgement={
        "tree": "3f" * 20, "start_commit": "a0" * 20, "judged": "2026-09-24T20:40:00+00:00",
        "credential_scan": {"complete": False, "hits": [], "unscanned": ["big.bin"]}}))
    _, document = routemark.summary(machine)
    clean = {task["project"]: task["runs"][0]["credential_scan_clean"] for task in document["tasks"]}
    assert clean == {"app": True, "app 2": None}  # the last folder alone, numbered in path order


def test_the_delegates_usage_carries_no_money_figure(machine):
    routemark.a_record_holding(machine, _ended(
        "/a/app", abandoned={"at": ENDED},
        cost={"window": {"from": STARTED, "to": ENDED},
              "delegate": {"usage": {"input": 10, "output": 5, "cost": 0.12, "steps": 3}, "attempts": 1,
                           "chain": []}}))
    _, document = routemark.summary(machine)
    [task] = document["tasks"]
    assert task["outcome"] == "abandoned"
    assert task["delegate_usage"] == {"input": 10, "output": 5, "steps": 3}


def test_a_run_under_way_says_whether_it_is_alive_and_a_finished_one_says_nothing(machine):
    going = routemark.a_record_holding(machine, _run("/a/app"))
    over = routemark.a_record_holding(machine, _ended("/b/app"))
    _, document = routemark.summary(machine)
    alive = {task["run"]: task["alive"] for task in document["tasks"]}
    assert alive == {going: "cannot tell", over: None}  # an older record names no process: never a guess


def test_the_summary_writes_nothing_under_the_home(machine):
    routemark.a_record_holding(machine, _ended("/a/app"))
    before = routemark.everything_kept(machine)
    done, _ = routemark.summary(machine)
    assert done.returncode == 0
    assert routemark.everything_kept(machine) == before


def test_the_help_names_the_facts_and_no_internal_id():
    said = " ".join(cli._parser().format_help().split())
    assert "summary" in said
    assert "TEAM-1" not in said


# --- the console ----------------------------------------------------------------------


def test_the_console_serves_the_document_the_command_builds(machine, monkeypatch):
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)
    routemark.a_record_holding(machine, _ended("/a/app"))
    served = json.loads(console.out(console.DOCUMENTS["/api/summary"]()))
    assert _apart_from_when_it_was_made(served) == _apart_from_when_it_was_made(summary.document())
    assert served["tasks"][0]["project"] == "app"


def test_a_projects_name_is_its_last_folder_alone_and_nothing_above_it_leaves_the_machine(machine):
    """The founder's 2 A of 2026-10-08 (after the reviews of the round of 2026-10-09): the summary names a
    project by its LAST FOLDER ALONE; where two share it, each is numbered ("app", "app 2") and a note says
    so; nothing above the last folder ever leaves the machine. Here two projects share `work/app` under
    folders that name a user and a customer: neither "me" nor "acme" nor a path is in any name."""
    routemark.a_record_holding(machine, _run("/Users/me/work/app"))
    routemark.a_record_holding(machine, _run("/Users/me/clients/acme/work/app"))
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    names = [row["name"] for row in document["projects"]]
    assert sorted(names) == ["app", "app 2"], document["projects"]
    for name in names:
        assert "acme" not in name and "me" not in name.split() and "/" not in name, name
    assert "acme" not in done.stdout and "/Users" not in done.stdout and "work/" not in done.stdout
    assert {task["project"] for task in document["tasks"]} == {"app", "app 2"}
    assert any("app 2" in note and "last folder" in note for note in document["notes"]), document["notes"]
