"""A run that finished and is still open: `runs` lists it, and `progress` says what is next for it.

The founder's MacBook, 2026-10-04, `0.1.0b18`: a Codex Controller delegated on a sandboxed project, the
delegate finished cleanly, the Controller asked the founder before merging and the answer never came.
A day later `routemark runs` said "Nothing Routemark started is still going." and nothing else, and
`routemark progress --run ID` stated the facts and printed no command. The founder had to ask for one.

His decision (2026-10-04, "A"): "`runs` lists every run that finished and is neither merged nor
abandoned, with what it is waiting on and its exact next command; `progress` on such a run prints that
same command. No new stop or setting."

One reading, `runs.for_a_decision`, says it for `runs`, for the console's "Waiting on you" and for
`progress`. Driven through the command line on a pretend machine whose project path has a space,
against the fake harness.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import cli, console, stop

from test_console import TREE, delegated, ended, judged, plant, review, rid  # noqa: F401  (helpers)
from test_discover import machine  # noqa: F401  (fixture)
from test_r1005_b import pastes

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "guarantees"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

KEYS = {"run", "project", "judged", "tree", "fact", "recorded", "controller_command", "waiver_command",
        "abandon_command",
        # DELEG-11 (the founder, 2026-10-08): a held run's two ways on, and the hold itself, beside the
        # existing keys; null on every entry but a held one's.
        "budget_command", "attribute_command", "held",
        # ROU-104 (the founder, 2026-10-08): the user's own in-person merge that clears an open credential
        # finding of a run whose review passed; null on every other entry.
        "clearing_command",
        # OBS-9 (the founder's answers of 2026-10-16): what its Controller was told through the wake, once the
        # run is over, in `wake.told_said`'s sentences; null with no wake record.
        "controller_told",
        # ROU-199 (the founder's yes to the words sheet, 2026-10-24): on a run whose review said fail, the line
        # that carries it on and what merged on its project since it was judged; null on every other entry.
        "after_command", "merged_since", "merged_since_more"}


def _why_the_real_sandbox_cannot_be_used() -> str | None:
    sandbox_exec = "/usr/bin/sandbox-exec"
    if not os.access(sandbox_exec, os.X_OK):
        return f"this machine has no {sandbox_exec}"
    tried = subprocess.run([sandbox_exec, "-p", "(version 1)(allow default)", "/usr/bin/true"],
                           capture_output=True, text=True)
    if tried.returncode != 0:
        return f"sandbox-exec is here but cannot start anything: exit {tried.returncode}"
    return None


WHY_NOT = _why_the_real_sandbox_cannot_be_used()
needs_the_real_sandbox = pytest.mark.skipif(WHY_NOT is not None, reason=WHY_NOT or "")


@pytest.fixture
def ready(tmp_path):
    """A pretend machine with the fake harness and one project whose path has a space."""
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name="my project")
    assert routemark.add_project(machine, repo).returncode == 0
    return machine, repo


def delegated_run(machine, repo, **given) -> str:
    done, account = routemark.delegate(machine, repo, **given)
    assert account is not None, done.stdout + done.stderr
    return account["run"]


def waiting(machine) -> list[dict]:
    done, document = routemark.runs(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    entries = document["waiting_for_a_decision"]
    for entry in entries:
        assert set(entry) == KEYS, "no key added and none removed"
    return entries


def runs_said(machine) -> str:
    said = routemark._run(machine, "runs")
    assert said.returncode == 0, said.stdout + said.stderr
    return said.stdout


def block_of(text: str, run_id: str) -> str:
    """The lines `runs` says for one run under "Waiting for a decision", up to the next blank line."""
    waiting_part = text.split("\nWaiting for a decision:", 1)[1]
    start = waiting_part.index(f"Run {run_id}")
    return waiting_part[start:].split("\n\n", 1)[0]


def progress_tail(machine, run_id: str, lines: int) -> list[str]:
    said = routemark.progress_said(machine, run_id)
    assert said.returncode == 0, said.stdout + said.stderr
    return said.stdout.splitlines()[-lines:]


def pasted(machine, command: str, **variables) -> subprocess.CompletedProcess:
    """A printed command run as a shell runs it when pasted, `routemark` being this checkout's."""
    pastes(command)
    env = {**machine.env(), **variables, "THE_PYTHON": sys.executable}
    if os.environ.get("PYTHONPATH"):
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    script = 'routemark() { "$THE_PYTHON" -m routemark "$@"; }\n' + command + "\n"
    return subprocess.run(["sh", "-c", script], env=env, cwd=machine.tmp, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=120)


# --- ended, did work, never judged ------------------------------------------------------------------


def test_a_run_that_did_work_and_was_never_judged_is_listed_with_judge_and_abandon(ready):
    machine, repo = ready
    run_id = delegated_run(machine, repo)  # the driver delegates with --no-judge
    (entry,) = waiting(machine)
    judge_line, abandon_line = f"routemark judge --run {run_id}", f"routemark abandon --run {run_id}"
    assert entry["run"] == run_id and entry["project"] == str(repo)
    assert entry["fact"] == "not judged"
    assert entry["judged"] is None and entry["tree"] is None, "a run never judged has no judged tree"
    assert entry["recorded"] == routemark.run_record(machine, run_id)["ended"]
    assert entry["controller_command"] == judge_line
    assert entry["waiver_command"] is None
    assert entry["abandon_command"] == abandon_line
    assert stop._next_after_a_run_that_is_over(run_id, routemark.run_record(machine, run_id)) == judge_line, \
        "the one answer for a run that is over"

    text = runs_said(machine)
    block = block_of(text, run_id)
    assert f"To judge it (the Controller's): {judge_line}" in block, text
    assert f"To abandon it (the Controller's): {abandon_line}" in block, text
    assert "routemark verdict" not in block and "--waive-review" not in block and "routemark merge" not in block
    for command in (judge_line, abandon_line):
        pastes(command)

    tail = progress_tail(machine, run_id, 3)
    assert tail == [line.strip() for line in block.splitlines()[2:]], (tail, block)


def test_the_judge_line_runs_and_then_the_run_waits_on_its_review(ready):
    machine, repo = ready
    run_id = delegated_run(machine, repo)
    (entry,) = waiting(machine)
    done = pasted(machine, entry["controller_command"])
    assert done.returncode == 0, done.stdout + done.stderr
    (entry,) = waiting(machine)
    assert entry["fact"] == "no review" and entry["tree"], entry
    assert entry["controller_command"].startswith(f'routemark verdict --run {run_id} "$VERDICT"')


# --- judged, its review passed, not merged ---------------------------------------------------------


def test_a_run_reviewed_pass_is_listed_with_a_merge_line_that_merges_when_pasted(ready):
    machine, repo = ready
    run_id = delegated_run(machine, repo)
    _, found = routemark.judge(machine, run_id)
    done, _ = routemark.verdict(machine, run_id, "pass", tree=found["tree"])
    assert done.returncode == 0, done.stdout + done.stderr

    (entry,) = waiting(machine)
    merge_line = f"routemark merge --run {run_id}"
    assert entry["fact"] == "pass" and entry["tree"] == found["tree"] and entry["judged"]
    assert entry["recorded"] == routemark.run_record(machine, run_id)["review"]["recorded"]
    assert entry["controller_command"] == merge_line
    assert entry["waiver_command"] is None, "there is nothing to waive"
    block = block_of(runs_said(machine), run_id)
    assert f"To merge it (the Controller's): {merge_line}" in block, block
    assert progress_tail(machine, run_id, 2) == [f"To merge it (the Controller's): {merge_line}",
                                                 f"To abandon it (the Controller's): routemark abandon --run {run_id}"]

    done = pasted(machine, entry["controller_command"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert "merge" in routemark.run_record(machine, run_id), "it merged"
    assert waiting(machine) == []
    assert run_id not in runs_said(machine)
    commit = routemark.run_record(machine, run_id)["merge"]["commit"]
    assert progress_tail(machine, run_id, 1) == [f"Run {run_id} merged already, as {commit}, so nothing more "
                                                 "is needed."]


def test_a_pass_with_findings_merge_line_accepts_only_the_findings_that_do_not_block_and_merges(ready):
    machine, repo = ready
    run_id = delegated_run(machine, repo)
    _, found = routemark.judge(machine, run_id)
    done, _ = routemark.verdict(machine, run_id, "pass-with-findings", tree=found["tree"],
                                findings=["a name could be clearer", "one more test would help"])
    assert done.returncode == 0, done.stdout + done.stderr
    (entry,) = waiting(machine)
    assert entry["fact"] == "pass-with-findings"
    assert entry["controller_command"] == (f'routemark merge --run {run_id} --accept 1:"$WHY_1" '
                                           '--accept 2:"$WHY_2"')
    block = block_of(runs_said(machine), run_id)
    assert "$WHY_1 and $WHY_2 stand for" in block, block
    done = pasted(machine, entry["controller_command"], WHY_1="it reads well enough", WHY_2="later")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "merge" in routemark.run_record(machine, run_id), "it merged, both findings accepted"


def test_a_finding_that_blocks_is_never_offered_an_accept(machine, capsys):
    run_id = rid(1)
    plant(run_id, judged(review=review("pass-with-findings", findings=[
        {"text": "wrong", "blocking": True}, {"text": "a nit", "blocking": False}])))
    (entry,) = [one for one in console.attention()["review"] if one["run"] == run_id]
    assert entry["controller_command"] == f'routemark merge --run {run_id} --accept 2:"$WHY_2"'


# --- ended, did no work -----------------------------------------------------------------------------


def test_a_run_that_did_no_work_is_listed_with_abandon_alone(tmp_path):
    machine = Machine(tmp_path)
    machine.install_fake_harness(fail="quiet-exit-0")
    repo = machine.new_repo(name="my project")
    assert routemark.add_project(machine, repo).returncode == 0
    run_id = delegated_run(machine, repo)
    (entry,) = waiting(machine)
    abandon_line = f"routemark abandon --run {run_id}"
    assert entry["fact"] == "no work"
    assert entry["controller_command"] is None and entry["waiver_command"] is None
    assert entry["judged"] is None and entry["tree"] is None
    assert entry["abandon_command"] == abandon_line
    assert stop._next_after_a_run_that_is_over(run_id, routemark.run_record(machine, run_id)) == abandon_line
    block = block_of(runs_said(machine), run_id)
    assert f"To abandon it (the Controller's): {abandon_line}" in block
    assert "routemark judge" not in block and "routemark merge" not in block
    assert progress_tail(machine, run_id, 1) == [f"To abandon it (the Controller's): {abandon_line}"]

    done = pasted(machine, abandon_line)
    assert done.returncode == 0, done.stdout + done.stderr
    assert waiting(machine) == []
    at = routemark.run_record(machine, run_id)["abandoned"]["at"]
    assert progress_tail(machine, run_id, 1) == [f"Run {run_id} was abandoned at {at}, so nothing more is needed."]


# --- its copy is gone, whatever its review said ------------------------------------------------------


def test_a_copy_gone_run_whose_review_passed_is_listed_with_the_sentence_and_abandon_alone(ready):
    """Codex's finding C1 of the round of 2026-10-05: a passed review hid such a run from the list."""
    machine, repo = ready
    run1 = delegated_run(machine, repo)
    _, found = routemark.judge(machine, run1)
    done, _ = routemark.verdict(machine, run1, "pass-with-findings", tree=found["tree"], findings=["a nit"])
    assert done.returncode == 0, done.stdout + done.stderr
    done, second = routemark.delegate(machine, repo, after=run1)
    assert done.returncode == 0, done.stdout + done.stderr
    run2 = second["run"]
    assert routemark.run_record(machine, run1).get("resumed_as") == run2, "carried on in the same copy"
    assert routemark.abandon(machine, run2).returncode == 0

    (entry,) = waiting(machine)
    gone = f"Run {run1}'s working copy is gone: run {run2} carried it on in the same copy and was abandoned"
    assert entry["run"] == run1 and entry["fact"].startswith(gone), entry
    assert entry["controller_command"] is None and entry["waiver_command"] is None
    block = block_of(runs_said(machine), run1)
    assert gone in block and f"routemark abandon --run {run1}" in block
    assert "routemark merge" not in block and "routemark verdict" not in block, block
    assert progress_tail(machine, run1, 2) == [entry["fact"],
                                               f"To abandon it (the Controller's): routemark abandon --run {run1}"]


# --- what is not listed -------------------------------------------------------------------------------


def test_a_run_still_going_is_not_in_the_section(machine, capsys):
    plant(rid(1), delegated())  # started, no end, never judged
    assert cli.main(["runs", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert [run["run"] for run in document["runs"]] == [rid(1)]
    assert document["waiting_for_a_decision"] == []
    assert cli.main(["progress", "--run", rid(1)]) == 0
    said = capsys.readouterr().out
    assert "routemark judge" not in said and "routemark abandon" not in said, "nothing changes for it"


def test_an_attempt_carried_on_by_a_later_one_that_holds_the_chain_is_not_listed(ready):
    machine, repo = ready
    run1 = delegated_run(machine, repo)
    _, found = routemark.judge(machine, run1)
    routemark.verdict(machine, run1, "fail", tree=found["tree"], blocking=["wrong"])
    run2 = delegated_run(machine, repo, after=run1)
    assert [entry["run"] for entry in waiting(machine)] == [run2], "the chain is said by its later attempt"
    said = routemark.progress_said(machine, run1).stdout
    assert "(the Controller's):" not in said and "routemark abandon" not in said, said


def test_every_kind_in_the_console_is_the_same_entry_runs_lists(machine, capsys):
    plant(rid(1), ended())                                               # not judged
    plant(rid(2), delegated(ended="2026-09-24T20:30:00+00:00", exit_code=0))  # no work
    plant(rid(3), judged())                                              # no review
    plant(rid(4), judged(review=review("fail")))                         # fail
    plant(rid(5), judged(review=review("pass")))                         # pass
    plant(rid(6), judged(merge={"at": "2026-09-24T20:40:00+00:00"}))     # merged: not listed
    plant(rid(7), judged(abandoned={"at": "2026-09-24T20:40:00+00:00"}))  # abandoned: not listed
    assert cli.main(["runs", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)["waiting_for_a_decision"]
    assert [entry["fact"] for entry in listed] == ["not judged", "no work", "no review", "fail", "pass"]
    assert console.attention()["review"] == listed
    assert cli.main(["runs"]) == 0
    text = capsys.readouterr().out
    assert "Waiting for a decision: 5 run(s) finished and are not yet merged or abandoned" in text, text
    assert "were judged" not in text


# --- the founder's case, end to end -------------------------------------------------------------------


@needs_the_real_sandbox
def test_the_founders_case_on_a_sandboxed_project_from_a_fresh_process(tmp_path):
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name="my project")
    added = routemark.add_project(machine, repo, containment="sandboxed")
    assert added.returncode == 0, added.stdout + added.stderr
    done, account = routemark.delegate(machine, repo, judging=True)  # judged in the same call, as he met it
    assert account is not None and account.get("exit_code") == 0, done.stdout + done.stderr
    run_id = account["run"]
    tree = routemark.run_record(machine, run_id)["judgement"]["tree"]
    done, _ = routemark.verdict(machine, run_id, "pass", tree=tree)  # the Controller's review; then no answer
    assert done.returncode == 0, done.stdout + done.stderr

    text = runs_said(machine)
    assert "Nothing Routemark started is still going." in text
    block = block_of(text, run_id)
    merge_line = f"routemark merge --run {run_id}"
    assert f"To merge it (the Controller's): {merge_line}" in block, text
    assert progress_tail(machine, run_id, 2)[0] == f"To merge it (the Controller's): {merge_line}"


# --- the console's page --------------------------------------------------------------------------------


def _entry(run, fact, controller=None, waiver=None, judged_at="2026-09-24T19:20:00+00:00", tree="3f",
           recorded=None):
    return {"run": run, "project": "/p", "judged": judged_at, "tree": tree, "fact": fact, "recorded": recorded,
            "controller_command": controller, "waiver_command": waiver,
            "abandon_command": f"routemark abandon --run {run}"}


PAGE_ENTRIES = [
    _entry("r1", "not judged", controller="routemark judge --run r1", judged_at=None, tree=None,
           recorded="2026-09-24T20:30:00+00:00"),
    _entry("r2", "no work", judged_at=None, tree=None, recorded="2026-09-24T20:30:00+00:00"),
    _entry("r3", "pass", controller="routemark merge --run r3", recorded="2026-09-24T19:30:00+00:00"),
    _entry("r4", "pass-with-findings", controller='routemark merge --run r4 --accept 1:"$WHY_1"',
           recorded="2026-09-24T19:30:00+00:00"),
    _entry("r5", "no review", controller="routemark verdict --run r5",
           waiver="routemark merge --run r5 --waive-review"),
]


def _the_page_on(entries: list[dict], credential_findings=(), branch_moved=()) -> dict:
    from test_console_page import node_view

    return node_view(
        "const a2 = JSON.parse(JSON.stringify(attention));\n"
        "a2.asking = []; a2.skills = null;\n"
        f"a2.credential_findings = {json.dumps(list(credential_findings))};\n"
        f"a2.branch_moved = {json.dumps(list(branch_moved))};\n"
        f"a2.review = {json.dumps(entries)};\n"
        "const r2 = JSON.parse(JSON.stringify(runs)); r2.live_together = [];\n"
        "const docs = {runs: r2, attention: a2, report, disk};\n"
        "const items = at('#waiting', docs).page.items;\n"
        "const details = {};\n"
        "for (const item of items) { details[item.run] = at('#waiting-' + item.key, docs).page.detail; }\n"
        "emit({items, details});\n")


def test_the_page_says_what_is_true_for_each_new_kind_and_an_ordinary_entry_as_before():
    out = _the_page_on(PAGE_ENTRIES)
    items = {item["run"]: item for item in out["items"] if item["kind"] == "review"}
    details = out["details"]
    assert set(items) == {"r1", "r2", "r3", "r4", "r5"}

    def texts(run):
        return [command["text"] for command in details[run]["commands"]]

    def labels(run):
        return [command["label"] for command in details[run]["commands"]]

    # Ended, did work, never judged: no judged tree to show; judge, and abandon.
    assert items["r1"]["summary"] == "ended, not judged yet", items["r1"]
    assert items["r1"]["title"] == "p · ended, not judged yet", items["r1"]
    assert items["r1"]["detail"] == "It ended having done work, and nobody has judged it yet."
    assert items["r1"]["state"] == "The Controller's to judge, or to abandon"
    assert items["r1"]["since"] == "2026-09-24T20:30:00+00:00"
    assert details["r1"]["heading"] == "p: ended, not judged yet"
    assert not any("judged" in fact.lower() and "not judged" not in fact.lower() and "nobody" not in fact.lower()
                   for fact in details["r1"]["facts"]), details["r1"]
    assert not any("judged tree" in fact for fact in details["r1"]["facts"]), "a run never judged has no judged tree"
    assert texts("r1") == ["routemark judge --run r1", "routemark abandon --run r1"]
    assert labels("r1") == ["The Controller's: judge it", "The Controller's: let it go"]

    # Ended, did no work: abandon alone.
    assert items["r2"]["summary"] == "ended, did no work", items["r2"]
    assert items["r2"]["state"] == "The Controller's to abandon: there is nothing to judge"
    assert details["r2"]["heading"] == "p: ended, did no work"
    assert not any("judged tree" in fact for fact in details["r2"]["facts"])
    assert texts("r2") == ["routemark abandon --run r2"]

    # Judged, its review passed: the merge, and abandon.
    assert items["r3"]["summary"] == "its review said pass", items["r3"]
    assert items["r3"]["detail"] == "The judged tree's review said pass; it waits on the merge."
    assert items["r3"]["state"] == "The Controller's to merge, or to abandon"
    assert items["r3"]["since"] == "2026-09-24T19:30:00+00:00"
    assert details["r3"]["heading"] == "p: its review said pass"
    assert "The judged tree: 3f" in details["r3"]["facts"]
    assert texts("r3") == ["routemark merge --run r3", "routemark abandon --run r3"]
    assert labels("r3") == ["The Controller's: merge it", "The Controller's: let it go"]

    assert items["r4"]["summary"] == "its review said pass with findings", items["r4"]
    assert details["r4"]["heading"] == "p: its review said pass with findings"
    assert texts("r4") == ['routemark merge --run r4 --accept 1:"$WHY_1"', "routemark abandon --run r4"]

    # The new kinds never read as waiting for a verdict, or as a copy that is gone.
    new = json.dumps([items[run] for run in ("r1", "r2", "r3", "r4")] + [details[run] for run in ("r1", "r2", "r3", "r4")])
    for wrong in ("no review yet", "waits for a verdict", "to waive", "working copy is gone"):
        assert wrong not in new, (wrong, new)

    # An ordinary "no review" entry reads as before.
    assert items["r5"]["summary"] == "no review yet" and items["r5"]["detail"] == "The judged tree waits for a verdict."
    assert details["r5"]["heading"] == "p: judged, no review yet"
    assert texts("r5") == ["routemark verdict --run r5", "routemark merge --run r5 --waive-review",
                           "routemark abandon --run r5"]


def test_a_passed_entry_is_not_said_twice_beside_its_credential_or_moved_entry():
    """A passed run with a credential finding, or whose branch moved, is already in the waiting list under
    that entry, whose command is the exact one a merge needs (a clearing in person, or the catch-up)."""
    credential = {"run": "r3", "project": "/p", "judged": "2026-09-24T19:20:00+00:00", "tree": "3f", "on": "judged",
                  "onto": None, "branch_moved": False, "findings": [{"number": 1, "said": "1. x at a.py line 1"}],
                  "command": 'routemark merge --run r3 --clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1"',
                  "whose": "you, in person", "abandon_command": "routemark abandon --run r3"}
    moved = {"run": "r4", "project": "/p", "branch": "refs/heads/main", "started_from": "1" * 40,
             "now_at": "2" * 40, "verdict": "pass", "command": "routemark merge --run r4",
             "whose": "the Controller's"}
    out = _the_page_on([_entry("r3", "pass", controller="routemark merge --run r3"),
                        _entry("r4", "pass", controller="routemark merge --run r4"),
                        _entry("r5", "fail", controller="routemark verdict --run r5",
                               waiver="routemark merge --run r5 --waive-review")],
                       credential_findings=[credential], branch_moved=[moved])
    kinds = sorted((item["kind"], item["run"]) for item in out["items"])
    assert kinds == [("credential", "r3"), ("moved", "r4"), ("review", "r5")], kinds


def test_the_listing_never_opens_on_an_empty_line(monkeypatch):
    """Waiting runs beside OBS-8's section: the first line says something (the review's F4)."""
    from routemark import runs

    monkeypatch.setattr(runs, "_waiting_block", lambda entry: ["a waiting run"])
    monkeypatch.setattr(runs, "_together_block", lambda told: ["a project with two live runs"])
    lines = runs.said([], [], together=[{}], waiting=[{"run": "20260101T000000-aaaaaa"}])
    assert lines[0].startswith("Waiting for a decision:"), lines[:2]
