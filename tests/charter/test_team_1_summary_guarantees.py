"""TEAM-1: what leaves a machine. The summary holds the facts the row lists and nothing else.

"The free package publishes one read-only document per machine, the summary,
built from the console's documents and holding facts only: run ids, project
NAME (never a path), harness, provider, model, the delegate's usage, the
Controller's own usage per task window, outcome, attempts, attribution,
timings, verdicts, and whether the credential scan was clean (never a
finding). Never the task text, the contract, file names, diffs, the delegate's
questions or any log. A project may opt in, explicitly and in its own file, to
send its task text as well. The summary passes through the one remover every
printed line goes through." The founder's answers of 2026-10-08: the opt-in is
the project's own file and nothing else (3 A); a task's kind leaves the machine
as the word only with that opt-in, and without it as a stable hash of the
label (4 A). Reworded 2026-10-18, the founder's "yes to 1, 2 and 3" on
`docs/reviews/night-2026-10-18/TEAM-1-REWORDED.md`: format 5 is format 4 with a
finding category on each attempt (one of five fixed words the Controller picks at
`attribute`, or null), each check's head (the first word of its command, or null
for a hidden script and for a first word holding a `/` or an `=`) with each judged
attempt's checks by number, and the containment of a merge (`open` or
`sandboxed`, as the attempt whose result merged was started, or null where its
record does not say).

The test's own assertion is the exact set of keys, top-level and per task, per
attempt, per verdict and per project: a key not in the set is something that
left the machine without a requirement naming it. Beside the keys, what is
planted on the records -- a task text, a file name in the contract's scope and
in the judgement, a credential in the harness's last words, in a delegate's
question and in a provider's name (a fact the summary carries), a kind that
names a customer, the project's path -- is shown absent
(or, for the kind, hashed) from the printed document and from the console's
copy of it, without the opt-in and with it.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does: the command through the driver, the
console started as a user starts it, nothing here spells a flag, a sentence
Routemark prints, an address of the console or a path inside the state home.

Run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds that break.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

# Built here so no literal sits in the repository. Two shapes the remover knows: a key by its
# prefix, and a password by the assignment it is written in.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
SYNTHETIC_PASSWORD = "Qm7vX2pL" + "9zR4tW8k" + "Hy3N"
# What a project's records can say that the row forbids: a task text, a file name, a customer's
# name in a kind. Each is a sentence nothing else on the machine says, so "absent" is a real answer.
TASK_TEXT = "Rewrite the billing reconciler so refunds net against the next invoice"
FILE_NAME = "src/billing/customer_acme_refunds.py"
KIND = "customer-acme-billing"
QUESTION = "Which of the two refund ledgers is the one of record?"

# The exact facts the row lists, and nothing else. A key added here is a key that leaves the machine.
TOP_LEVEL = frozenset({"projects", "tasks", "headline", "baseline", "direct", "failures", "reviewers",
                       "left_out", "notes", "format", "routemark", "made", "org", "machine", "machine_label",
                       "attempts", "waiting"})
PER_PROJECT = frozenset({"name", "numbered", "tasks"})
PER_TASK = frozenset({"run", "runs", "project", "kind", "kind_hashed", "harness", "provider", "model",
                      "attempts", "outcome", "when", "started", "alive", "delegate_usage",
                      "controller_usage", "person", "controller", "harness_version", "merge"})
PER_PERSON = frozenset({"id", "name", "claimed"})
PER_TASK_OPTED_IN = PER_TASK | {"task"}
PER_ATTEMPT = frozenset({"run", "started", "ended", "judged", "failed", "attribution", "verdicts",
                         "credential_scan_clean", "category", "checks"})
# The finding category (format 5): one of five fixed words, or null; never free text, never the reviewer's.
CATEGORIES = frozenset({"tests-missing", "wrong-file-touched", "did-not-run-the-check", "did-not-follow-the-task",
                        "other"})
# A judged attempt's checks (format 5): each by number, whether hidden, its head and how it ended; null where
# the attempt was not judged.
PER_ATTEMPT_CHECK = frozenset({"number", "hidden", "head", "result"})
PER_VERDICT = frozenset({"verdict", "harness", "model", "adversarial", "recorded"})
# An attempt that has ended, finished or not: its numbers and nothing else (the founder's "A - but with B on
# wish list", 2026-10-11; TEAM-1 reworded for M4b). No outcome, verdict, attribution, person or text here.
PER_ENDED_ATTEMPT = frozenset({"run", "project", "harness", "provider", "model", "started", "ended", "steps",
                               "usage", "session", "figure"})
# The facts of a merge, for the record of each merge (TEAM-8; the founder's A's of the M6 sitting, 2026-10-12;
# TEAM-1 reworded for M6): three ids, each check as its number and how it ended, and the three exceptions as
# facts. Never a check's command or what it printed, a reason, a finding or a name typed with one.
PER_MERGE = frozenset({"commit", "on_top_of", "tree", "checks", "combined_checks_passed", "waived", "cleared",
                       "containment"})
PER_CHECK = frozenset({"number", "hidden", "head", "result", "accepted"})
CONTAINMENTS = frozenset({"open", "sandboxed", "image"})
CHECK_RESULTS = frozenset({"passed", "did_not_pass", "could_not_run"})
# One thing the latest attempt of an unfinished task waits on, for the queue (TEAM-15): six facts, never a
# question's words and nothing of the result.
PER_WAITING = frozenset({"run", "project", "person", "controller", "waits_on", "since"})
WAITS_ON = frozenset({"review", "answer"})
PER_CONTROLLER_USAGE = frozenset({"fresh", "cache_read", "approximate", "controller", "loop", "remainder", "rebuilt"})
# MEAS-7's two figures as `measure.claude_usage` gives them, pinned here so that a key added later to
# `measure.headline_of` or the baseline is not published through the summary with no test noticing
# (the review of the round of 2026-10-09). The baseline's own sentences (`notes`) stay on the machine.
HEADLINE = frozenset({"absent", "approximate", "by_controller", "by_model", "cache_read_per_task",
                      "fresh_per_task", "tasks", "whose"})
BASELINE = frozenset({"absent", "by_model", "cache_read_per_task", "fresh_per_task", "latest", "subagents",
                      "tasks"})
TREE, START, MERGED = "3f" * 20, "a0" * 20, "c0" * 20
VERSION = "9.8.7-fake"


def _plant(machine, repo):
    """Three records of one project: a task under way, and a judged, reviewed, merged one."""
    project = str(repo.resolve())
    going = {"project": project, "controller": "claude-code", "harness": "opencode", "provider": "fakeprovider",
             "model": "fake-model", "version": VERSION, "started": "2026-09-24T20:00:00+00:00",
             "containment": "sandboxed",  # as the run was started (format 5); null where a record does not say
             "contract": {"task": TASK_TEXT, "scope": [FILE_NAME]}, "task": {"kind": KIND}}
    said_last = [f'export PASSWORD="{SYNTHETIC_PASSWORD}"', f"used {SYNTHETIC_KEY} and wrote {FILE_NAME}"]
    finished = {
        # The provider's name is a fact the summary carries: a credential in it must still come out.
        **going, "provider": f"fakeprovider-{SYNTHETIC_KEY}",
        "ended": "2026-09-24T20:30:00+00:00", "exit_code": 0, "session": "ses_1",
        "usage": {"input": 1000, "output": 200, "cache_read": 50},
        "harness_error": said_last[0], "last_step": {"text": said_last[1]}, "said_on_stderr": said_last,
        "questions": [{"number": 1, "at": "2026-09-24T20:10:00+00:00", "question": QUESTION,
                       "answer": said_last[0]}],
        "start_commit": START,
        "judgement": {"tree": TREE, "start_commit": START, "judged": "2026-09-24T20:40:00+00:00",
                      "changed": [FILE_NAME], "credential_scan": {"complete": True, "hits": [], "unscanned": []},
                      # A check's command names a file and what it printed holds a credential: neither leaves.
                      "checks": [{"command": f"pytest {FILE_NAME}", "exit_code": 0, "seconds": 1.0,
                                  "output": said_last[1]}],
                      "hidden_checks": [{"command": f"sh {FILE_NAME}.sh", "exit_code": 1, "seconds": 1.0,
                                         "output": said_last[0]}]},
        "review": {"verdict": "pass-with-findings", "tree": TREE, "harness": "opencode",
                   "model": "fake-reviewing-model", "recorded": "2026-09-24T20:50:00+00:00",
                   "findings": [{"text": f"{FILE_NAME} still reads {SYNTHETIC_KEY}", "blocking": False}]},
        "merge": {"at": "2026-09-24T21:00:00+00:00", "commit": MERGED, "tree": TREE, "accepted": [],
                  "accepted_checks": [{"check": 2, "command": f"sh {FILE_NAME}.sh",
                                       "reason": f"{FILE_NAME} is known to fail", "at": "2026-09-24T20:59:00+00:00"}],
                  "waiver": None, "cleared": []},
        "cost": {"window": {"from": "2026-09-24T19:55:00+00:00", "to": "2026-09-24T21:00:00+00:00"},
                 "delegate": {"usage": {"input": 1000, "output": 200, "cache_read": 50}, "attempts": 1,
                              "chain": []},
                 "controller": {"name": "claude-code", "session": "/nowhere/" + FILE_NAME},
                 "estimate_tokens": 3000},
    }
    first = routemark.a_record_holding(machine, going)
    tip = routemark.a_record_holding(machine, finished)
    return project, [first, tip]


def _keys_held(document, planted, opted_in: bool):
    """The test's own assertion: exactly the listed keys, at every level the document has."""
    assert set(document) == TOP_LEVEL, f"the summary carries keys it must not: {sorted(set(document) - TOP_LEVEL)}"
    assert type(document["format"]) is int and document["format"] == 6, document["format"]
    assert document["machine_label"] is None or isinstance(document["machine_label"], str), document["machine_label"]
    for row in document["projects"]:
        assert set(row) == PER_PROJECT, f"a project carries keys the summary must not: {sorted(set(row))}"
    assert {task["run"] for task in document["tasks"]} == set(planted), "the planted runs were not looked at"
    for task in document["tasks"]:
        wanted = PER_TASK_OPTED_IN if opted_in else PER_TASK
        assert set(task) == wanted, f"a task carries keys the summary must not: {sorted(set(task) - wanted)}"
        person = task["person"]
        if person is not None:
            assert isinstance(person, dict), person
            assert set(person) == PER_PERSON, person
            assert isinstance(person["id"], str) and isinstance(person["name"], str), person
            assert type(person["claimed"]) is bool, person
        for attempt in task["runs"]:
            assert set(attempt) == PER_ATTEMPT, (
                f"an attempt carries keys the summary must not: {sorted(set(attempt) - PER_ATTEMPT)}")
            for verdict in attempt["verdicts"]:
                assert set(verdict) == PER_VERDICT, (
                    f"a verdict carries keys the summary must not: {sorted(set(verdict) - PER_VERDICT)}")
            assert attempt["category"] is None or attempt["category"] in CATEGORIES, attempt["category"]
            if attempt["checks"] is not None:
                for check in attempt["checks"]:
                    assert set(check) == PER_ATTEMPT_CHECK, (
                        f"a judged attempt's check carries keys the summary must not: {sorted(set(check))}")
                    assert check["result"] in CHECK_RESULTS, check
                    assert check["head"] is None or (
                        isinstance(check["head"], str) and " " not in check["head"]
                        and "/" not in check["head"] and "=" not in check["head"]), check
        if task["controller_usage"] is not None:
            assert set(task["controller_usage"]) == PER_CONTROLLER_USAGE, task["controller_usage"]
        assert task["controller"] == "claude-code" and task["harness_version"] == VERSION, task
        merged = task["merge"]
        if merged is not None:
            assert set(merged) == PER_MERGE, f"a merge carries keys the summary must not: {sorted(set(merged))}"
            for check in merged["checks"]:
                assert set(check) == PER_CHECK, f"a check carries keys the summary must not: {sorted(set(check))}"
                assert check["result"] in CHECK_RESULTS, check
            assert merged["containment"] is None or merged["containment"] in CONTAINMENTS, merged["containment"]
    # The planted merge, fact for fact: a document that names the keys and holds nothing fails here.
    assert [task["merge"] for task in document["tasks"] if task["merge"] is not None] == [{
        "commit": MERGED, "on_top_of": START, "tree": TREE,
        "checks": [{"number": 1, "hidden": False, "head": "pytest", "result": "passed", "accepted": False},
                   {"number": 2, "hidden": True, "head": None, "result": "did_not_pass", "accepted": True}],
        "combined_checks_passed": None, "waived": None, "cleared": 0,
        "containment": "sandboxed"}], "the planted merge is not as recorded"
    # The planted judgement's checks on the attempt itself, fact for fact; the attempt under way was not judged.
    assert [attempt["checks"] for task in document["tasks"] for attempt in task["runs"]
            if attempt["checks"] is not None] == [[
        {"number": 1, "hidden": False, "head": "pytest", "result": "passed"},
        {"number": 2, "hidden": True, "head": None, "result": "did_not_pass"}]], "the planted checks are not as recorded"
    for line in document["waiting"]:
        assert set(line) == PER_WAITING, f"a waiting line carries keys the summary must not: {sorted(set(line))}"
        assert line["waits_on"] in WAITS_ON, line
        assert "/" not in (line["project"] or ""), line["project"]
        assert line["person"] is None or set(line["person"]) == PER_PERSON, line
    assert {line["run"] for line in document["waiting"]} <= set(planted), "a waiting line not planted here"
    for row in document["attempts"]:
        assert set(row) == PER_ENDED_ATTEMPT, (
            f"an ended attempt carries keys the summary must not: {sorted(set(row) - PER_ENDED_ATTEMPT)}")
        assert row["usage"] is None or "cost" not in row["usage"], row["usage"]
        assert "/" not in (row["project"] or ""), row["project"]
    assert {row["run"] for row in document["attempts"]} <= set(planted), "an attempt not planted here"
    assert set(document["headline"]) == HEADLINE, (
        f"the summary's headline carries keys it must not: {sorted(set(document['headline']) - HEADLINE)}")
    assert set(document["baseline"]) == BASELINE, (
        f"the summary's baseline carries keys it must not: {sorted(set(document['baseline']) - BASELINE)}")


def _nothing_forbidden(shown: str, project: str, where: str):
    for forbidden in (SYNTHETIC_KEY, SYNTHETIC_PASSWORD, FILE_NAME, QUESTION, project, str(Path(project).parent)):
        assert forbidden not in shown, f"something the row forbids left the machine in {where}: {forbidden!r}"


def test_team_1_the_summary_carries_the_listed_facts_and_nothing_else(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo)
    assert added.returncode == 0, added.stdout + added.stderr
    project, planted = _plant(machine, repo)

    # Without the opt-in: no task text, and the kind as a stable hash of the label.
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    _keys_held(document, planted, opted_in=False)
    _nothing_forbidden(done.stdout, project, "the command's output")
    assert TASK_TEXT not in done.stdout, "the task text left the machine without the project's opt-in"
    assert KIND not in done.stdout, "a kind that names a customer left the machine as the word"
    hashed = hashlib.sha256(KIND.encode("utf-8")).hexdigest()[:16]
    for task in document["tasks"]:
        assert task["kind"] == hashed and task["kind_hashed"] is True, task
        assert task["project"] not in ("", None) and "/" not in task["project"], task["project"]

    with routemark.console(machine) as running:
        running.let_in()
        status, _, body = running.ask(routemark.console_summary_document())
        assert status == 200, f"the console answered {status}: {body!r}"
        shown = body.decode("utf-8", "replace")
        _nothing_forbidden(shown, project, "the console's document")
        assert TASK_TEXT not in shown and KIND not in shown
        assert {**json.loads(shown), "made": None} == {**document, "made": None}, "the console serves a different document from the command"

    # With the opt-in, in the project's own file: the task text and the kind as written, and still no
    # file name, no credential, no question, no path.
    routemark.opt_in_to_task_text_in_summary(repo)
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    _keys_held(document, planted, opted_in=True)
    _nothing_forbidden(done.stdout, project, "the command's output with the opt-in")
    for task in document["tasks"]:
        assert task["task"] == TASK_TEXT, task
        assert task["kind"] == KIND and task["kind_hashed"] is False, task
