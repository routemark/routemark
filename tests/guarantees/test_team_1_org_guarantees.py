"""TEAM-1: what is sent to an organisation. Its document holds nothing of any other project.

"What is sent to an organisation is that document narrowed to the projects
whose own file names that organisation (`org`), with every total counted again
over those projects alone. It is what `routemark summary --json --org NAME`
prints, so it can be read on the machine before anything is sent and after. A
project that names no organisation sends nothing, whatever key is on the
machine, and nothing but the project's own file can name one." And of the
machine: "a stable random id of the Routemark home the row came from, so a
ledger can say from how many machines a key sends and nothing else about the
machine"; the founder's 1 A of 2026-10-10: "Its own small file in the home,
made the first time a document for an organisation is asked for. It is made
once and never rewritten, and a home that never names an organisation never
has one. Plain `summary --json` still writes nothing. Where the home cannot be
written, the document says the id is absent and nothing stops."

Six things are held, each by its own test:

* the document for one organisation holds nothing of a project that names
  another, or none: not a run id, not a name, not a count, not a note. The
  test's own assertion is that the document is the SAME before those projects
  are on the machine and after, which no total counted over them can pass.
  The other projects' records SAY they are of the organisation asked for:
  nothing but a project's own file can name one;
* the same of a project's NAME: the number a shared last folder carries
  ("app 2"), and the note about it, are worked out over the organisation's
  own projects alone, so a project of another organisation, or of none, in a
  folder of the same name neither renames a project in that document nor
  adds a note to it;
* a task's own row is otherwise the same in that document as in the whole
  machine's, the Controller's own figure with it: a turn that fell inside the
  windows of two organisations' tasks stays divided between them. Every key
  of a row is compared but the project's name, which is the one thing above;
* the machine's id is the same on every run, is made by a document for an
  organisation and by nothing else (not the whole machine's document, not the
  console), and is never rewritten;
* a document for a name no project on the machine names makes no id (the
  founder's yes of 2026-10-10: the document then holds no task and no direct
  work), and one that is already there is still read;
* where the home cannot be written the document says there is no id, and
  nothing stops.

And, since the review of 2026-10-10, that two different names never become
one: an `org` or `name` line whose value is shaped like a credential is not a
plain word, so it names nothing, whatever is asked for, and the summary says
so; a name is compared as it was written, never through the remover. One test
for each of the two lines.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does: the command through the driver, the
console started as a user starts it; nothing here spells a flag, a sentence
Routemark prints, an address of the console or a path inside the state home.
Nobody here is real: the organisations are "northwind" and "southwind".

Run with each mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

ORG, ANOTHER_ORG = "northwind", "southwind"
# Three projects, by the name each has in the summary: one of the organisation asked for, one of
# another, and one that names none.
OURS, THEIRS, NOBODYS = "orders-app", "ledger-app", "scratchpad"
TREE, START = "3f" * 20, "a0" * 20


def _at(hour: int, minute: int = 0, day: int = 24) -> str:
    return f"2026-09-{day:02d}T{hour:02d}:{minute:02d}:00+00:00"


def _when(hour: int, minute: int = 0, day: int = 24) -> datetime:
    return datetime(2026, 9, day, hour, minute, tzinfo=timezone.utc)


def _a_project(machine, called, org=None, name=None):
    repo = machine.new_repo(called)
    added = routemark.add_project(machine, repo)
    assert added.returncode == 0, added.stdout + added.stderr
    routemark.name_the_organisation(repo, org=org, name=name)
    return repo


def _plant(machine, repo, tag, session, day=24, recorded=None):
    """One project's records, each fact its own so that "absent" is a real answer: a task of two
    attempts, the first failed and attributed, the second reviewed and merged; work the Controller
    did itself, ended; and a task given up with nothing measured on it. The merged task and the
    direct work name `session` as the Controller's. What was planted: the tasks, by their run ids,
    and the words of it that the whole machine's document says and another project's must not hold.

    `recorded` is what the records carry of the project's two lines, on the records a delegation and
    direct work write them on: each task's first attempt and the direct run. Left out, they carry
    neither, as a record made before those lines were."""
    project = str(repo.resolve())
    common = {"project": project, "controller": "claude-code", "harness": "opencode",
              "provider": f"provider-of-{tag}", "model": f"model-of-{tag}"}
    recorded = recorded or {}
    first = routemark.a_record_holding(machine, {
        **common, **recorded, "started": _at(20, 0, day), "ended": _at(20, 10, day), "exit_code": 1,
        "session": "ses_1",
        "usage": {"input": 100, "output": 20},
        "contract": {"task": f"The task text of {tag}", "scope": []}, "task": {"kind": f"kind-of-{tag}"},
        "attribution": "delegate", "attributed": {"by": "Sam", "why": "it gave up", "at": _at(20, 11, day)}})
    tip = f"202609{day:02d}T201500-{os.urandom(3).hex()}"  # known first: the merged attempt names its own chain
    routemark.a_record_holding(machine, called=tip, account={
        **common, "after": first, "started": _at(20, 15, day), "ended": _at(20, 30, day), "exit_code": 0,
        "session": "ses_2", "usage": {"input": 1000, "output": 200}, "start_commit": START,
        "judgement": {"tree": TREE, "start_commit": START, "judged": _at(20, 40, day),
                      "credential_scan": {"complete": True, "hits": [], "unscanned": []}},
        "review": {"verdict": "pass", "tree": TREE, "harness": "opencode", "model": f"reviewer-of-{tag}",
                   "recorded": _at(20, 50, day), "findings": []},
        "merge": {"at": _at(21, 0, day), "commit": "c0" * 20, "tree": TREE},
        "cost": {"window": {"from": _at(20, 0, day), "to": _at(21, 0, day)},
                 "delegate": {"usage": {"input": 1100, "output": 220}, "attempts": 2, "chain": [first, tip]},
                 "controller": {"name": "claude-code", "session": str(session)}}})
    routemark.a_record_holding(machine, {
        "project": project, **recorded, "direct": {"controller": "claude-code", "began": _at(21, 10, day)},
        "started": _at(21, 10, day), "ended": _at(21, 30, day),
        "cost": {"controller": {"name": "claude-code", "session": str(session)}}})
    # And a task given up before anything was measured on it: it has no cost, which is counted.
    abandoned = routemark.a_record_holding(machine, {
        **common, **recorded, "started": _at(19, 0, day), "ended": _at(19, 5, day), "exit_code": 1,
        "abandoned": {"at": _at(19, 6, day)}})
    return {"tasks": {tip, abandoned}, "merged": tip,
            "said": [first, tip, abandoned, f"provider-of-{tag}", f"model-of-{tag}", f"reviewer-of-{tag}"]}


def _apart_from_when_it_was_made(document: dict) -> dict:
    """A document without the one fact that is about the moment it was printed."""
    return {key: value for key, value in document.items() if key != "made"}


def test_team_1_the_document_for_an_organisation_holds_nothing_of_any_other_project(machine):
    ours = _a_project(machine, "checkout", org=ORG, name=OURS)
    mine = _plant(machine, ours, "ours", routemark.a_controller_session(machine, ours, [
        {"at": _when(20, 5), "input": 900}, {"at": _when(21, 20), "input": 600}]))
    done, before = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    # Not an empty answer: the organisation's own task, its direct work, its failure and its review.
    assert {task["run"] for task in before["tasks"]} == mine["tasks"], before["tasks"]
    assert before["headline"]["tasks"] == 1 and before["baseline"]["tasks"] == 1, before
    assert before["direct"]["total"] == 1 and before["failures"]["counted"] == 2, before
    assert before["reviewers"]["reviews"] == 1 and before["left_out"]["no_cost_recorded"] == 1, before

    # Then a project of another organisation, which sends its task text, and one that names none,
    # whose name line is not a plain word and whose file gives the organisation asked for BELOW its
    # checks, where the line belongs to them and is not read: each with a task, a failure, a review
    # and direct work of its own, on other days, and beside them a record that cannot be read at all.
    theirs = _a_project(machine, THEIRS, org=ANOTHER_ORG)
    routemark.opt_in_to_task_text_in_summary(theirs)
    nobodys = _a_project(machine, NOBODYS)
    where = nobodys / routemark.the_project_file()
    where.write_text("name = 7\n" + where.read_text() + f'org = "{ORG}"\n')
    of_the_others = [THEIRS, NOBODYS, "The task text of theirs", "kind-of-theirs"]
    for repo, tag, day in ((theirs, "theirs", 25), (nobodys, "nobodys", 26)):
        # Every record of theirs SAYS it is of the organisation asked for (and gives a name), as a
        # task delegated while the file said so would, or a record written by hand. Their folders are
        # there, and their files name another organisation and none: the file as it stands decides,
        # and nothing but the project's own file can name an organisation.
        planted = _plant(machine, repo, tag, routemark.a_controller_session(machine, repo, [
            {"at": _when(20, 5, day), "input": 5000}, {"at": _when(21, 20, day), "input": 7000}]), day,
            recorded={"org": ORG, "project_name": repo.name})
        of_the_others += planted["said"]
    routemark.corrupt_record(machine, routemark.a_record_holding(machine, {"project": str(nobodys.resolve())}))

    # The whole machine's document says every one of those, so "absent" below is a real answer.
    done, whole = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    for said in of_the_others:
        assert said in done.stdout, f"the whole machine's document does not say {said!r}: nothing would be shown"
    assert {THEIRS, NOBODYS, OURS} == {row["name"] for row in whole["projects"]}, whole["projects"]
    assert whole["left_out"]["unreadable_records"] == 1 and len(whole["notes"]) > len(before["notes"]), whole

    done, narrowed = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    # Nor the other organisation's own name, nor either project's path, which no document says.
    for forbidden in of_the_others + [ANOTHER_ORG, str(theirs.resolve()), str(nobodys.resolve())]:
        assert forbidden not in done.stdout, (
            f"something of another project is in the document for {ORG}: {forbidden!r}")
    # Every total counted again over the organisation's projects alone: the document is what it was
    # before any other project was on the machine. A count, a mean or a note over the others changes it.
    assert _apart_from_when_it_was_made(narrowed) == _apart_from_when_it_was_made(before), (
        "a total or a note in the document for an organisation counts another project")


def test_team_1_a_project_of_no_organisation_in_a_folder_of_the_same_name_changes_nothing_in_the_document(machine):
    """Projects that share a last folder are told apart by a number, "app" and "app 2", and a note
    says so. In an organisation's document both are worked out over that organisation's own projects
    alone: "every total counted again over those projects alone ... A project that names no
    organisation sends nothing." Counted over the whole machine, a project that is nobody's renamed
    the organisation's and added a note about it."""
    for parent in ("a", "b", "c"):
        (machine.tmp / parent).mkdir()
    ours = _a_project(machine, "b/app", org=ORG)  # it gives no name: it is named by its last folder
    mine = _plant(machine, ours, "ours", "/nowhere/a-session.jsonl")
    done, before = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert {task["run"] for task in before["tasks"]} == mine["tasks"], before["tasks"]
    [alone] = before["projects"]
    assert alone["numbered"] is False, before["projects"]

    # Then two more projects in a folder of the same name, each with tasks of its own: one that names
    # no organisation, which stands BEFORE ours by path, and one of another organisation, after it.
    nobodys, theirs = _a_project(machine, "a/app"), _a_project(machine, "c/app", org=ANOTHER_ORG)
    for repo, tag, day in ((nobodys, "nobodys", 25), (theirs, "theirs", 26)):
        _plant(machine, repo, tag, "/nowhere/a-session.jsonl", day)

    # The whole machine's document tells the three apart by a number and says so in a note: so the
    # number and the note are there to be counted, and "the same" below is a real answer.
    done, whole = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert len({row["name"] for row in whole["projects"]}) == 3, whole["projects"]
    assert sum(row["numbered"] for row in whole["projects"]) == 2, whole["projects"]
    assert len(whole["notes"]) > len(before["notes"]), whole["notes"]
    as_the_machine_names_it = {task["run"]: task["project"] for task in whole["tasks"]}
    assert {as_the_machine_names_it[run] for run in mine["tasks"]} != {alone["name"]}, (
        "the whole machine's document gives ours no number: nothing would be shown")

    done, narrowed = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert _apart_from_when_it_was_made(narrowed) == _apart_from_when_it_was_made(before), (
        "a project of another organisation, or of none, renamed a project in an organisation's document "
        "or added a note to it")


def test_team_1_a_tasks_row_is_the_same_in_the_organisations_document_as_in_the_whole_machines(machine):
    ours = _a_project(machine, "checkout", org=ORG, name=OURS)
    theirs = _a_project(machine, THEIRS, org=ANOTHER_ORG)
    # ONE Controller session did both organisations' tasks, on the same day: its turn at 20:05 falls
    # inside the window of each, so it is divided between them.
    session = routemark.a_controller_session(machine, ours, [{"at": _when(20, 5), "input": 900}])
    mine = _plant(machine, ours, "ours", session)
    _plant(machine, theirs, "theirs", session)

    done, whole = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    as_the_machine_has_it = {task["run"]: task for task in whole["tasks"]}
    done, narrowed = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert {task["run"] for task in narrowed["tasks"]} == mine["tasks"], narrowed["tasks"]

    # Every key of a row but the project's NAME. Where projects share a last folder, the number each
    # carries is worked out over the projects of the document it is in: a project may be "app 2" on
    # the whole machine and "app" in its organisation's document, where a project of another
    # organisation, or of none, must change nothing (the test above). Everything else a row holds is
    # worked out over every record on the machine first, and is the same in both.
    def apart_from_its_projects_name(task: dict) -> dict:
        return {key: value for key, value in task.items() if key != "project"}

    for task in narrowed["tasks"]:
        assert apart_from_its_projects_name(task) == apart_from_its_projects_name(as_the_machine_has_it[task["run"]]), (
            "a task's row in the document for an organisation is not its row in the whole machine's")
    # And the figure is the divided one, so the two rows are not equal for both being empty.
    [merged] = [task for task in narrowed["tasks"] if task["run"] == mine["merged"]]
    assert merged["controller_usage"]["fresh"] == 450, merged["controller_usage"]


# Two different values the remover reads as a credential, each built here so that no literal sits in
# the repository. Put through the remover, both become the same placeholder.
A_KEY, ANOTHER_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2, "sk-" + "h8G7f6E5d4C3b2A1" * 2


def test_team_1_an_org_line_shaped_like_a_credential_names_no_organisation_whatever_is_asked_for(machine):
    """Two different names must never become one. A value the remover would change is not a plain
    word: the line is read as absent, the project names no organisation and sends nothing, and a name
    is compared as it was written, never through the remover."""
    theirs = _a_project(machine, THEIRS)
    as_added = (theirs / routemark.the_project_file()).read_text()
    routemark.name_the_organisation(theirs, org=A_KEY)
    planted = _plant(machine, theirs, "theirs", "/nowhere/a-session.jsonl")
    of_theirs = planted["said"] + [THEIRS]

    # The whole machine's document holds it, so "nothing of it" below is a real answer.
    done, whole = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert {task["run"] for task in whole["tasks"]} == planted["tasks"], whole["tasks"]
    for said in of_theirs:
        assert said in done.stdout, f"the whole machine's document does not say {said!r}: nothing would be shown"
    assert A_KEY not in done.stdout

    # Asked for under ANOTHER value shaped like a credential: nothing of it.
    done, under_another = routemark.summary(machine, org=ANOTHER_KEY)
    assert done.returncode == 0, done.stdout + done.stderr
    for said in of_theirs:
        assert said not in done.stdout, (
            f"a project whose org line is one value shaped like a credential is in the document asked for "
            f"under another: {said!r}")
    assert under_another["tasks"] == [] and under_another["direct"]["total"] == 0, under_another
    assert A_KEY not in done.stdout and ANOTHER_KEY not in done.stdout

    # Asked for under the SAME value: nothing of it either. Such a line names no organisation at all.
    done, under_the_same = routemark.summary(machine, org=A_KEY)
    assert done.returncode == 0, done.stdout + done.stderr
    for said in of_theirs:
        assert said not in done.stdout, (
            f"an org line shaped like a credential named an organisation, and its project sent {said!r}")
    assert under_the_same["tasks"] == [] and under_the_same["direct"]["total"] == 0, under_the_same
    assert A_KEY not in done.stdout

    # And the whole machine's summary says so, of that project by its name: a note that is not there
    # once the line is a plain word.
    (theirs / routemark.the_project_file()).write_text(as_added)
    routemark.name_the_organisation(theirs, org=ANOTHER_ORG)
    done, plain = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    only_there = [note for note in whole["notes"] if note not in plain["notes"]]
    assert any(THEIRS in note for note in only_there), (
        f"the whole machine's summary does not say that the org line is not a plain word: {whole['notes']}")


def test_team_1_two_names_shaped_like_credentials_are_not_one_project(machine):
    """The same for `name`: two projects whose files give two different values shaped like a
    credential are two projects, each named by its last folder, and the summary says so."""
    first, second = "first-app", "second-app"
    tasks = set()
    for called, key, tag in ((first, A_KEY, "one"), (second, ANOTHER_KEY, "two")):
        repo = _a_project(machine, called, org=ORG, name=key)
        tasks |= _plant(machine, repo, tag, "/nowhere/a-session.jsonl")["tasks"]

    for org in (None, ORG):  # the whole machine's document, and the organisation's
        done, document = routemark.summary(machine, org=org)
        assert done.returncode == 0, done.stdout + done.stderr
        assert {task["run"] for task in document["tasks"]} == tasks, document["tasks"]
        names = sorted(row["name"] for row in document["projects"])
        assert len(names) == 2, (
            f"two projects whose names are two different values shaped like a credential are one project "
            f"in the summary: {document['projects']}")
        assert names == [first, second], (
            f"a name shaped like a credential stands as a project's name: {document['projects']}")
        assert {task["project"] for task in document["tasks"]} == {first, second}, document["tasks"]
        assert [note for note in document["notes"] if first in note and second in note], (
            f"the summary does not say that the two name lines are not plain words: {document['notes']}")
        assert A_KEY not in done.stdout and ANOTHER_KEY not in done.stdout


def _served(machine) -> dict:
    """The summary as the console serves it, started as a user starts it."""
    with routemark.console(machine) as running:
        running.let_in()
        status, _, body = running.ask(routemark.console_summary_document())
        assert status == 200, f"the console answered {status}: {body!r}"
        return json.loads(body)


def test_team_1_the_machines_id_is_made_once_by_a_document_for_an_organisation_and_by_nothing_else(machine):
    ours = _a_project(machine, "checkout", org=ORG, name=OURS)
    _plant(machine, ours, "ours", "/nowhere/a-session.jsonl")
    kept_in = routemark.the_machines_id_file(machine)

    # The whole machine's document and the console: no id, and none made.
    done, whole = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert whole["machine"] is None and not os.path.lexists(kept_in), (
        "the whole machine's document made the machine's id")
    assert _served(machine)["machine"] is None and not os.path.lexists(kept_in), (
        "the console made the machine's id")

    # The first document for an organisation makes it, and every one after says the same.
    done, first = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert isinstance(first["machine"], str) and first["machine"], "a document for an organisation has no id"
    assert kept_in.is_file() and not kept_in.is_symlink()
    as_made = (kept_in.read_bytes(), kept_in.stat().st_mtime_ns)
    said = [first["machine"]]
    for org in (ORG, ANOTHER_ORG, ORG):
        done, again = routemark.summary(machine, org=org)
        assert done.returncode == 0, done.stdout + done.stderr
        said.append(again["machine"])
    # Once it is there, the whole machine's document and the console read it, and still make nothing.
    said += [routemark.summary(machine)[1]["machine"], _served(machine)["machine"]]
    assert set(said) == {first["machine"]}, f"the machine's id is not the same on every run: {said}"
    assert (kept_in.read_bytes(), kept_in.stat().st_mtime_ns) == as_made, "the machine's id was written again"


def test_team_1_a_document_for_a_name_no_project_names_makes_no_id(machine):
    """"A home that never names an organisation never has one." A name typed that no project on the
    machine gives in its own file is not the home naming an organisation: the document asked for
    under it holds no task and no direct work, and no id is made for it."""
    ours = _a_project(machine, "checkout", org=ORG, name=OURS)
    nobodys = _a_project(machine, NOBODYS)
    for repo, tag, day in ((ours, "ours", 24), (nobodys, "nobodys", 25)):
        _plant(machine, repo, tag, "/nowhere/a-session.jsonl", day)
    kept_in = routemark.the_machines_id_file(machine)

    # Under another organisation's name, under no name at all, and under the name of a project that
    # names none: each a name no project here gives as its organisation.
    for nobody_names in (ANOTHER_ORG, "", NOBODYS):
        done, empty = routemark.summary(machine, org=nobody_names)
        assert done.returncode == 0, done.stdout + done.stderr
        assert empty["tasks"] == [] and empty["direct"]["total"] == 0, empty  # it IS the case this is about
        assert empty["machine"] is None and not os.path.lexists(kept_in), (
            f"a document for a name no project names ({nobody_names!r}) made the machine's id")

    # The name a project does give makes it, so "none made" above is a real answer; and once it is
    # there, a document for a name no project names still reads it and writes nothing.
    done, first = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert isinstance(first["machine"], str) and first["machine"] and kept_in.is_file(), first["machine"]
    as_made = (kept_in.read_bytes(), kept_in.stat().st_mtime_ns)
    done, again = routemark.summary(machine, org=ANOTHER_ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert again["tasks"] == [] and again["machine"] == first["machine"], again["machine"]
    assert (kept_in.read_bytes(), kept_in.stat().st_mtime_ns) == as_made, "the machine's id was written again"


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes through a read-only directory: nothing is refused")
def test_team_1_where_the_home_cannot_be_written_the_document_says_there_is_no_id_and_nothing_stops(machine):
    ours = _a_project(machine, "checkout", org=ORG, name=OURS)
    mine = _plant(machine, ours, "ours", "/nowhere/a-session.jsonl")
    kept_in = routemark.the_machines_id_file(machine)
    machine.state.chmod(0o500)
    try:
        done, unwritable = routemark.summary(machine, org=ORG)
    finally:
        machine.state.chmod(0o700)
    assert done.returncode == 0, (
        f"a home that cannot be written stopped the document for an organisation:\n{done.stdout}{done.stderr}")
    assert unwritable["machine"] is None and not os.path.lexists(kept_in), unwritable["machine"]
    assert {task["run"] for task in unwritable["tasks"]} == mine["tasks"], "the document lost its facts"

    # The same document where the home can be written: the id, and one note fewer.
    done, written = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert written["machine"], written
    only_there = [note for note in unwritable["notes"] if note not in written["notes"]]
    assert only_there, "the document does not say that the machine has no id"
    assert str(machine.state) not in " ".join(only_there), "the note names the home's path, which never leaves"
    without = {key: value for key, value in unwritable.items() if key not in ("made", "machine", "notes")}
    assert without == {key: written[key] for key in without}, "more than the id changed"
