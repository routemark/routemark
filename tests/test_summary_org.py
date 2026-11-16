"""TEAM-1: `routemark summary --json --org NAME`, the five facts the summary says about itself and
the machine's id (ROU-147). The ordinary tests.

The guarantees themselves -- the document for an organisation holds nothing of another project, a
task's row is the same in it as in the whole machine's but for the number its project's name may
carry, the id is the same on every run and made by nothing else, and an unwritable home stops
nothing -- are
`tests/guarantees/test_team_1_org_guarantees.py`. These are the rest: what each of the five facts
is, how an organisation's name is compared, which record decides, what a record that cannot be read
does, the id's own file read as narrowly as it can be, and what else looks through the home.

Nobody here is real: the organisations are "northwind" and "southwind", the project "orders-app".
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import re
import shutil
import stat
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture: the pretend machine)

from routemark import cli, closed, console, measure, project, report, state, summary  # noqa: E402

STARTED, ENDED = "2026-09-24T20:00:00+00:00", "2026-09-24T20:30:00+00:00"
ORG, ANOTHER_ORG = "northwind", "southwind"
AS_ADDED = 'containment = "open"\ndata_policy = "unrestricted"\n\n[checks]\ncommands = []\n'
AN_ID = re.compile(r"[0-9a-f]{32}")
# The founder's sentence (his 2 yes of 2026-10-10), exactly, with the typed name where `{name}` stands:
# the command line's one line, on the error stream, where the name typed matches no project.
NO_PROJECT_NAMES_IT = ('No finished tasks or direct work are eligible for organisation "{name}" in this document; '
                       "it may still hold ended attempts' numbers or lines of runs that wait on a review or an "
                       "answer. "
                       'A project names its organisation with the line org = "{name}" at '
                       "the top of its routemark.toml, above [checks].")


def _file(folder, *top) -> Path:
    """A project's own file as a person edits it: these lines at its top, above `containment`."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / project.FILE).write_text("".join(f"{line}\n" for line in top) + AS_ADDED)
    return folder


def _of(org: str) -> str:
    return f'org = "{org}"'


def _a_task_of(folder, **facts) -> dict:
    return {"project": str(folder), "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
            "started": STARTED, "abandoned": {"at": STARTED}, **facts}


def _holding(machine, account: dict, called=None) -> str:
    """`a_record_holding` with the record carrying its own run id, as every record Routemark writes does: the
    index of closed tasks takes a line only for a record that carries its attempt's `run` (the speed round's
    fix pass, 2026-10-15), and these tests pin that the index is there after the first read."""
    run_id = account.get("run") or called or f"20200103T040506-{os.urandom(3).hex()}"
    return routemark.a_record_holding(machine, {"run": run_id, **account}, called=run_id)


def _here(machine, monkeypatch):
    """This process is the pretend machine's: its home, its state home."""
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)


def _no_id(document) -> list[str]:
    """The notes that say the machine has no id."""
    return [note for note in document["notes"] if "has no id" in note]


# --- the five facts ------------------------------------------------------------------------------


def test_the_whole_machines_document_says_the_five_facts_about_itself(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    before = datetime.now(timezone.utc).replace(microsecond=0)
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["format"] == summary.FORMAT == 6
    assert document["routemark"] == importlib.metadata.version("routemark")
    assert document["org"] is None, "the whole machine's document is for no organisation"
    assert document["machine"] is None and _no_id(document) == [], "no id was ever asked for: nothing to say"
    made = datetime.fromisoformat(document["made"])
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00", document["made"]), "UTC, to the second"
    assert before <= made <= before + timedelta(minutes=5)


def test_the_five_keys_are_always_there_and_the_document_for_an_organisation_names_it(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    _, whole = routemark.summary(machine)
    done, narrowed = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert set(narrowed) == set(whole) and {"format", "routemark", "made", "org", "machine"} <= set(whole)
    assert narrowed["org"] == ORG and AN_ID.fullmatch(narrowed["machine"]), narrowed
    assert (narrowed["format"], narrowed["routemark"]) == (whole["format"], whole["routemark"])


def test_a_source_tree_with_no_installed_package_says_no_version(machine, monkeypatch):
    _here(machine, monkeypatch)

    def not_installed(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", not_installed)
    assert summary.document()["routemark"] is None


def test_without_json_the_organisations_document_is_printed_for_a_person(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    _holding(machine, _a_task_of(_file(machine.tmp / "ledger-app", _of(ANOTHER_ORG))))
    _, document = routemark.summary(machine, org=ORG)
    said = routemark.summary_said(machine, org=ORG)
    assert said.returncode == 0, said.stdout + said.stderr
    laid_out = json.loads(said.stdout)
    assert {**laid_out, "made": None} == {**document, "made": None} and len(laid_out["tasks"]) == 1
    assert said.stdout.count("\n") > 1 and "ledger-app" not in said.stdout


# --- which projects an organisation's document holds --------------------------------------------


def test_an_organisations_name_is_compared_as_written(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    for not_it in ("Northwind", "northwind ", " northwind", "north", "northwind-2"):
        done, document = routemark.summary(machine, org=not_it)
        assert done.returncode == 0, done.stdout + done.stderr
        assert document["tasks"] == [] and document["projects"] == [], not_it
        assert document["org"] == not_it
    _, document = routemark.summary(machine, org=ORG)
    assert [task["project"] for task in document["tasks"]] == ["orders-app"]


def test_an_empty_name_is_an_organisation_no_project_names_and_never_the_whole_machine(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    _holding(machine, _a_task_of(_file(machine.tmp / "scratchpad")))
    done, document = routemark.summary(machine, org="")
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["tasks"] == [] and document["projects"] == [] and document["org"] == ""
    assert "orders-app" not in done.stdout and "scratchpad" not in done.stdout


def test_a_project_that_names_no_organisation_is_in_no_organisations_document(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "scratchpad")))
    done, document = routemark.summary(machine, org=ORG)
    assert document["tasks"] == [] and "scratchpad" not in done.stdout


def test_an_org_line_that_is_not_a_plain_word_names_no_organisation(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", "org = 7")))
    for asked in ("7", ORG):
        done, document = routemark.summary(machine, org=asked)
        assert document["tasks"] == [] and document["notes"] == _no_id(document) == [], document["notes"]
        assert "orders-app" not in done.stdout


def test_a_typed_name_the_remover_would_change_matches_nothing(machine):
    """The typed name is compared as written, never through the remover: put through it, every value
    shaped like a credential is the one placeholder, and would match a project that says that word."""
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here: no literal in the repository
    placeholder = "[removed]"
    in_its_file = _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(placeholder))))
    on_its_record = _holding(machine, _a_task_of(
        machine.tmp / "gone", **{project.RECORDED_ORG: placeholder}))
    done, document = routemark.summary(machine, org=key)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["tasks"] == [] and document["projects"] == [], document
    assert key not in done.stdout and in_its_file not in done.stdout and on_its_record not in done.stdout
    # The word itself, typed as it is written, is an ordinary name like any other.
    _, document = routemark.summary(machine, org=placeholder)
    assert {task["run"] for task in document["tasks"]} == {in_its_file, on_its_record}


def test_once_the_folder_is_gone_what_the_task_recorded_names_its_organisation(machine):
    folder = _file(machine.tmp / "orders-app", _of(ANOTHER_ORG))
    kept = _holding(machine, _a_task_of(folder, **{project.RECORDED_ORG: ORG}))
    old = _holding(machine, _a_task_of(machine.tmp / "gone"))  # before the line: no fact
    _, document = routemark.summary(machine, org=ORG)
    assert document["tasks"] == [], "while the folder is there, its file as it stands decides"
    shutil.rmtree(folder)
    _, document = routemark.summary(machine, org=ORG)
    assert [task["run"] for task in document["tasks"]] == [kept]
    assert old not in json.dumps(document)


def test_a_task_goes_with_its_first_attempt_whatever_a_later_attempt_recorded(machine):
    """The two lines are on the FIRST attempt (a continuation writes neither), so a whole chain is in
    the organisation's document by its first attempt, its later attempts' failures and reviews with it."""
    gone = machine.tmp / "gone"
    first = _holding(machine, _a_task_of(
        gone, ended=ENDED, exit_code=1, session="ses_1", **{project.RECORDED_ORG: ORG}))
    tip = _holding(machine, _a_task_of(
        gone, after=first, ended=ENDED, exit_code=1, session="ses_2",
        review={"verdict": "fail", "tree": "3f" * 20, "harness": "opencode", "model": "a-reviewer",
                "findings": [], "recorded": ENDED}))
    _, document = routemark.summary(machine, org=ORG)
    [task] = document["tasks"]
    assert task["run"] == tip and [attempt["run"] for attempt in task["runs"]] == [first, tip]
    assert document["failures"]["counted"] == 2 and document["reviewers"]["reviews"] == 1


def test_direct_work_is_counted_for_the_organisation_its_project_names(machine):
    ours, theirs = _file(machine.tmp / "orders-app", _of(ORG)), _file(machine.tmp / "ledger-app", _of(ANOTHER_ORG))
    for folder, how_many in ((ours, 2), (theirs, 3)):
        for _ in range(how_many):
            _holding(machine, {"project": str(folder), "direct": {"began": STARTED},
                                                 "started": STARTED, "ended": ENDED})
    _holding(machine, {"project": str(ours), "direct": {"began": STARTED}, "started": STARTED})
    _, whole = routemark.summary(machine)
    _, narrowed = routemark.summary(machine, org=ORG)
    assert whole["direct"] == {"total": 6, "ended": 5} and narrowed["direct"] == {"total": 3, "ended": 2}
    assert whole["baseline"]["absent"] == 5 and narrowed["baseline"]["absent"] == 2  # ended, with no figure


def test_a_record_that_cannot_be_read_is_not_counted_in_an_organisations_document(machine):
    """It belongs to no project that can be known, so its count is the whole machine's alone: an
    organisation's document says no number for it (null), which is not zero."""
    ours = _file(machine.tmp / "orders-app", _of(ORG))
    _holding(machine, _a_task_of(ours))
    routemark.corrupt_record(machine, _holding(machine, _a_task_of(ours)))
    _, whole = routemark.summary(machine)
    _, narrowed = routemark.summary(machine, org=ORG)
    assert whole["left_out"] == {"unreadable_records": 1, "no_cost_recorded": 1}
    assert narrowed["left_out"] == {"unreadable_records": None, "no_cost_recorded": 1}


def test_what_was_left_out_is_counted_over_the_organisations_tasks(machine):
    ours, theirs = _file(machine.tmp / "orders-app", _of(ORG)), _file(machine.tmp / "ledger-app", _of(ANOTHER_ORG))
    _holding(machine, _a_task_of(ours, ended=ENDED, abandoned={"at": ENDED}))
    for _ in range(2):
        _holding(machine, _a_task_of(theirs, ended=ENDED, abandoned={"at": ENDED}))
    _, whole = routemark.summary(machine)
    _, narrowed = routemark.summary(machine, org=ORG)
    assert whole["left_out"]["no_cost_recorded"] == 3 and narrowed["left_out"]["no_cost_recorded"] == 1


def test_the_number_on_a_shared_last_folder_is_worked_out_over_the_organisations_projects_alone(machine):
    """A project of another organisation, or of none, neither renames a project in an organisation's
    document nor adds a note to it: the number, and the note about it, are counted over the
    organisation's own projects. The whole machine's document numbers them over the whole machine."""
    _holding(machine, _a_task_of(_file(machine.tmp / "a" / "app")))
    ours = _holding(machine, _a_task_of(_file(machine.tmp / "b" / "app", _of(ORG))))
    _holding(machine, _a_task_of(_file(machine.tmp / "c" / "app", _of(ANOTHER_ORG))))
    _, whole = routemark.summary(machine)
    assert [row["name"] for row in whole["projects"]] == ["app", "app 2", "app 3"]
    assert {task["run"]: task["project"] for task in whole["tasks"]}[ours] == "app 2"
    [numbering] = [note for note in whole["notes"] if "last folder" in note]
    assert "2 project(s)" in numbering and "app 2, app 3" in numbering, numbering
    _, narrowed = routemark.summary(machine, org=ORG)
    assert narrowed["projects"] == [{"name": "app", "numbered": False, "tasks": 1}]
    assert narrowed["tasks"][0]["project"] == "app"
    assert not [note for note in narrowed["notes"] if "last folder" in note], narrowed["notes"]


def test_an_organisations_own_projects_that_share_a_last_folder_are_numbered_in_its_document(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "a" / "app")))
    for parent in ("b", "c"):
        _holding(machine, _a_task_of(_file(machine.tmp / parent / "app", _of(ORG))))
    _, narrowed = routemark.summary(machine, org=ORG)
    assert narrowed["projects"] == [{"name": "app", "numbered": False, "tasks": 1},
                                    {"name": "app 2", "numbered": True, "tasks": 1}]
    assert sorted(task["project"] for task in narrowed["tasks"]) == ["app", "app 2"]
    [numbering] = [note for note in narrowed["notes"] if "last folder" in note]
    assert "1 project(s)" in numbering and "(app 2)" in numbering, numbering


def test_copies_of_one_named_project_are_counted_for_the_organisation_each_names(machine):
    name = 'name = "orders-app"'
    for folder, org, how_many in (("checkout-a", ORG, 1), ("checkout-b", ANOTHER_ORG, 2)):
        for _ in range(how_many):
            _holding(machine, _a_task_of(_file(machine.tmp / folder, name, _of(org))))
    _, whole = routemark.summary(machine)
    assert whole["projects"] == [{"name": "orders-app", "numbered": False, "tasks": 3}]
    _, narrowed = routemark.summary(machine, org=ORG)
    assert narrowed["projects"] == [{"name": "orders-app", "numbered": False, "tasks": 1}]


def test_the_notes_speak_of_the_organisations_projects_alone(machine):
    ours = _file(machine.tmp / "orders-app", _of(ORG), "name = 7")
    theirs = _file(machine.tmp / "ledger-app", _of(ANOTHER_ORG), "name = 7", f"{project.TASK_TEXT_IN_SUMMARY} = true")
    _holding(machine, _a_task_of(ours))
    _holding(machine, _a_task_of(theirs, task={"kind": "tidy"}, contract={"task": "the text"}))
    _, whole = routemark.summary(machine)
    assert any("2 project(s) have a name line" in note for note in whole["notes"]), whole["notes"]
    assert any("task text" in note for note in whole["notes"]), whole["notes"]
    done, narrowed = routemark.summary(machine, org=ORG)
    [said] = narrowed["notes"]
    assert "1 project(s) have a name line" in said and "orders-app" in said and "ledger-app" not in said, said
    assert "the text" not in done.stdout


def test_the_baseline_of_the_whole_machine_is_what_the_measure_gives(machine, monkeypatch):
    """`measure.baseline_of` is the one place the baseline is worked out: the whole machine's is the
    measure's own, and an organisation's is the same reading over its direct runs."""
    _here(machine, monkeypatch)
    ours = _file(machine.tmp / "orders-app", _of(ORG))
    _holding(machine, {"project": str(ours), "direct": {"began": STARTED}, "started": STARTED,
                                         "ended": ENDED})
    usage = measure.claude_usage(report._all_records()[0])
    # As format 5 sent it: without its sentences, and since format 6 without the loop's means, which stay on
    # the machine (`summary._baseline_sent`).
    as_sent = summary._baseline_sent(usage["baseline"])
    assert set(usage["baseline"]) > set(as_sent) and "loop_per_task" in usage["baseline"]
    assert summary.document()["baseline"] == as_sent
    assert measure.baseline_of(usage["direct"]) == usage["baseline"]
    assert summary.document(ORG)["baseline"] == as_sent


# --- a name no project names: one line from the command line, and no id --------------------------
#
# The founder's 2 yes of 2026-10-10. "Matches no project" is the document for that name holding no
# task and no direct work. The line is the command line's, on the error stream, and never part of
# the document; the rule that no id is made then is `summary.document`'s own, so that the later
# sender, which calls that function and prints nothing, makes none either.


def _asked(machine, org, as_json=True):
    """`summary --org` as a user runs it, with `--json` or laid out: what ended, and the document read
    off standard output alone."""
    done = (routemark.summary(machine, org=org)[0] if as_json else routemark.summary_said(machine, org=org))
    assert done.returncode == 0, done.stdout + done.stderr
    return done, json.loads(done.stdout)


@pytest.mark.parametrize("as_json", [True, False], ids=["--json", "laid out"])
def test_a_name_no_project_names_prints_the_document_says_so_on_the_error_stream_and_makes_no_id(machine, as_json):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    done, document = _asked(machine, ANOTHER_ORG, as_json)
    said = NO_PROJECT_NAMES_IT.format(name=ANOTHER_ORG)
    assert done.stderr == said + "\n", done.stderr  # one line, the sentence exactly, and nothing else
    assert "No project on this machine" not in done.stdout, "the line is the command line's, not the document's"
    assert document["org"] == ANOTHER_ORG and document["tasks"] == [] and document["projects"] == []
    assert document["machine"] is None and document["notes"] == [], document
    assert not os.path.lexists(routemark.the_machines_id_file(machine)), "an id was made for a name nothing names"
    assert sorted(path.name for path in machine.state.iterdir()) == sorted([state.MARKER, closed.FILE, "runs"])


@pytest.mark.parametrize("as_json", [True, False], ids=["--json", "laid out"])
def test_a_name_a_project_names_says_nothing_on_the_error_stream_and_makes_the_id(machine, as_json):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    done, document = _asked(machine, ORG, as_json)
    assert done.stderr == "", done.stderr
    assert AN_ID.fullmatch(document["machine"]) and len(document["tasks"]) == 1
    assert routemark.the_machines_id_file(machine).read_text() == document["machine"] + "\n"


def test_direct_work_alone_is_a_project_that_names_the_organisation(machine):
    """"Matches no project" is no task AND no direct work: a project whose only record is work the
    Controller did itself is in the document, so nothing is said and the id is made."""
    ours = _file(machine.tmp / "orders-app", _of(ORG))
    _holding(machine, {"project": str(ours), "direct": {"began": STARTED}, "started": STARTED})
    done, document = _asked(machine, ORG)
    assert document["tasks"] == [] and document["direct"]["total"] == 1
    assert done.stderr == "" and AN_ID.fullmatch(document["machine"]), (done.stderr, document["machine"])


def test_where_an_id_is_already_there_a_document_for_a_name_no_project_names_still_shows_it(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    _, first = _asked(machine, ORG)
    kept = routemark.the_machines_id_file(machine)
    as_made = (kept.read_bytes(), kept.stat().st_mtime_ns)
    done, document = _asked(machine, ANOTHER_ORG)
    assert document["tasks"] == [] and document["machine"] == first["machine"], document["machine"]
    assert done.stderr == NO_PROJECT_NAMES_IT.format(name=ANOTHER_ORG) + "\n", done.stderr
    assert (kept.read_bytes(), kept.stat().st_mtime_ns) == as_made


def test_an_empty_typed_name_gets_the_same_line(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    done, document = _asked(machine, "")
    assert document["org"] == "" and document["tasks"] == []
    assert done.stderr == NO_PROJECT_NAMES_IT.format(name="") + "\n", done.stderr
    assert not os.path.lexists(routemark.the_machines_id_file(machine))


def test_the_line_goes_through_the_remover_and_stays_one_line(machine):
    """The typed name is something typed, and a key pasted into the wrong flag is something typed
    (SAFE-4): the line is printed through the one remover, as data, on one line."""
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here: no literal in the repository
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    done, _ = _asked(machine, key)
    assert key not in done.stderr + done.stdout and done.stderr.startswith("No finished tasks or direct work"), done.stderr
    done, _ = _asked(machine, "north\nwind")
    assert done.stderr.count("\n") == 1 and done.stderr.endswith("above [checks].\n"), done.stderr


def test_the_whole_machines_document_says_nothing_on_the_error_stream_even_where_it_is_empty(machine):
    done, document = routemark.summary(machine)
    assert done.returncode == 0 and document["tasks"] == [] and done.stderr == "", done.stderr
    _holding(machine, _a_task_of(_file(machine.tmp / "scratchpad")))
    assert routemark.summary(machine)[0].stderr == ""


def test_the_document_itself_makes_no_id_for_a_name_no_project_names_and_prints_nothing(machine, monkeypatch, capsys):
    """The rule is in the one place the id is made for a document: whatever calls `summary.document`
    with a name (the command today, the sender later) makes none where the document holds nothing."""
    _here(machine, monkeypatch)
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    capsys.readouterr()
    document = summary.document(ANOTHER_ORG)
    assert document["machine"] is None and summary.holds_nothing(document["tasks"], document["direct"])
    assert not os.path.lexists(routemark.the_machines_id_file(machine))
    made = summary.document(ORG)
    assert AN_ID.fullmatch(made["machine"]) and not summary.holds_nothing(made["tasks"], made["direct"])
    assert summary.document(ANOTHER_ORG)["machine"] == made["machine"], "an id that is there is still read"
    said = capsys.readouterr()
    assert said.out == said.err == "", "the document's own function printed something"


# --- one read of a project's file for each document ----------------------------------------------


def _the_reads(monkeypatch, after_the_first=None) -> list[str]:
    """Every read of a project's own file from here on, by the folder read: `project.load` is the one
    reader of that file. `after_the_first` is run once, when the first read has been made."""
    read: list[str] = []
    loading = project.load

    def counted(root):
        read.append(str(root))
        found = loading(root)
        if after_the_first is not None and len(read) == 1:
            after_the_first()
        return found

    monkeypatch.setattr(project, "load", counted)
    return read


def test_a_document_reads_each_projects_file_once(machine, monkeypatch):
    """Which organisation, which name and whether the task text goes are three questions of one file,
    answered from ONE read of it for each document."""
    _here(machine, monkeypatch)
    ours = _file(machine.tmp / "orders-app", _of(ORG), f"{project.TASK_TEXT_IN_SUMMARY} = true")
    theirs = _file(machine.tmp / "ledger-app", _of(ANOTHER_ORG), 'name = "ledger"')
    for folder in (ours, theirs):
        for _ in range(2):
            _holding(machine, _a_task_of(folder, contract={"task": "the text"}))
        _holding(machine, {"project": str(folder), "direct": {"began": STARTED},
                                             "started": STARTED, "ended": ENDED})
    read = _the_reads(monkeypatch)
    for org, tasks in ((None, 4), (ORG, 2), (ANOTHER_ORG, 2)):
        read.clear()
        document = summary.document(org)
        assert sorted(read) == sorted([str(ours), str(theirs)]), f"for {org}: {read}"
        assert len(document["tasks"]) == tasks  # and all three answers are in it, so each was asked
        assert {task["project"]: "task" in task for task in document["tasks"]} == {
            name: opted for name, opted, of in (("orders-app", True, ORG), ("ledger", False, ANOTHER_ORG))
            if org in (None, of)}


def test_a_file_that_changes_after_it_was_read_changes_nothing_in_that_document(machine, monkeypatch):
    """The organisation once came from one read and the task-text opt-in from a second, so a file that
    changed between the two put a task's text into the document of the organisation it had named a
    moment before (Codex, the review of M1)."""
    _here(machine, monkeypatch)
    ours = _file(machine.tmp / "orders-app", _of(ORG))
    kept = _holding(machine, _a_task_of(ours, contract={"task": "the text"}, task={"kind": "tidy"}))

    def the_file_changes():
        _file(ours, _of(ANOTHER_ORG), 'name = "ledger"', f"{project.TASK_TEXT_IN_SUMMARY} = true")

    read = _the_reads(monkeypatch, after_the_first=the_file_changes)
    document = summary.document(ORG)
    [task] = document["tasks"]  # as that one read had it: for northwind, by its last folder, no task text
    assert task["run"] == kept and task["project"] == "orders-app"
    assert "task" not in task and task["kind_hashed"] is True, "the task text came from a later read of the file"
    assert "the text" not in json.dumps(document) and "tidy" not in json.dumps(document)
    assert read == [str(ours)]
    # The next document reads the file as it stands then.
    assert summary.document(ORG)["tasks"] == []
    [task] = summary.document(ANOTHER_ORG)["tasks"]
    assert (task["project"], task["task"], task["kind"]) == ("ledger", "the text", "tidy")


# --- the machine's id: its own small file in the home -------------------------------------------


def test_the_id_is_kept_in_its_own_file_owner_only_and_the_document_says_what_it_holds(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    _, document = routemark.summary(machine, org=ORG)
    kept = routemark.the_machines_id_file(machine)
    assert kept.read_text() == document["machine"] + "\n" and AN_ID.fullmatch(document["machine"])
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    assert state.MACHINE_ID not in state.ENDPOINTS, "the endpoints are things never read back as facts"
    left = sorted(path.name for path in machine.state.iterdir())
    # Beside it: the index of closed tasks, which the read of the records rebuilds (the founder's 2 A of 2026-10-14).
    assert left == sorted([state.MARKER, state.MACHINE_ID, closed.FILE, "runs"]), "making the id left something else behind"


def test_two_machines_have_two_ids(machine, tmp_path_factory):
    from conftest import Machine

    other = Machine(tmp_path_factory.mktemp("another-machine"))
    said = []
    for one in (machine, other):
        routemark.a_record_holding(one, _a_task_of(_file(one.tmp / "orders-app", _of(ORG))))
        said.append(routemark.summary(one, org=ORG)[1]["machine"])
    assert AN_ID.fullmatch(said[0]) and AN_ID.fullmatch(said[1]) and said[0] != said[1]


def test_a_document_for_an_organisation_never_makes_a_home_that_is_not_there(machine):
    """No home, so no project names anything: the document is empty, no id was asked for, and what is
    said of it is the command line's one line (below), never a note in the document."""
    done, document = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not machine.state.exists(), "asking for an organisation's document made the home"
    assert document["machine"] is None and document["org"] == ORG and document["tasks"] == []
    assert _no_id(document) == [] and done.stderr == NO_PROJECT_NAMES_IT.format(name=ORG) + "\n", done.stderr
    assert str(machine.state) not in done.stdout + done.stderr


def test_asked_to_make_an_id_where_there_is_no_home_the_state_says_so_and_makes_neither(machine, monkeypatch):
    _here(machine, monkeypatch)
    assert state.machine_id(make=True) == (None, (state.NO_HOME, None)) and not machine.state.exists()
    assert state.machine_id() == (None, None)


def test_an_empty_folder_where_the_home_would_be_is_left_empty(machine):
    """An empty folder is not a home yet: Routemark has not marked it. A file put in it first would
    make it read as somebody else's (INST-2) to every command after."""
    machine.state.mkdir()
    done, document = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["machine"] is None and list(machine.state.iterdir()) == []
    assert state.is_ours(machine.state)


def test_a_link_where_the_ids_file_would_be_is_not_followed(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    elsewhere = machine.tmp / "elsewhere"
    elsewhere.write_text("0123456789abcdef0123456789abcdef\n")
    kept = routemark.the_machines_id_file(machine)
    kept.symlink_to(elsewhere)
    for org in (ORG, None):
        done, document = routemark.summary(machine, org=org)
        assert done.returncode == 0, done.stdout + done.stderr
        assert document["machine"] is None, "an id was read through a link"
        [said] = _no_id(document)
        assert "could not be read" in said and str(machine.state) not in said and "elsewhere" not in said, said
    assert kept.is_symlink() and elsewhere.read_text() == "0123456789abcdef0123456789abcdef\n"


@pytest.mark.parametrize("held", ["", "planted words\n", "0123456789ABCDEF0123456789ABCDEF\n",
                                  "0123456789abcdef\n", "0123456789abcdef0123456789abcdef\nplanted\n",
                                  "0123456789abcdef0123456789abcdef\n\n", "a" * 4096, b"\xff\xfe\x00"],
                         ids=["empty", "words", "capitals", "short", "two lines", "a blank line", "large",
                              "not text"])
def test_what_is_not_one_id_is_never_said_and_never_written_over(machine, held):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    kept = routemark.the_machines_id_file(machine)
    kept.write_bytes(held if isinstance(held, bytes) else held.encode())
    as_it_was = kept.read_bytes()
    for org in (ORG, None):
        done, document = routemark.summary(machine, org=org)
        assert done.returncode == 0, done.stdout + done.stderr
        assert document["machine"] is None and len(_no_id(document)) == 1, document
        assert "planted" not in done.stdout and "0123456789" not in done.stdout.lower()
    assert kept.read_bytes() == as_it_was, "the id's file was rewritten"


def test_a_folder_where_the_ids_file_would_be_is_left_alone(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    routemark.the_machines_id_file(machine).mkdir()
    done, document = routemark.summary(machine, org=ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["machine"] is None and len(_no_id(document)) == 1
    assert routemark.the_machines_id_file(machine).is_dir()


def test_a_credential_in_the_ids_place_is_never_said(machine):
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here: no literal in the repository
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    routemark.the_machines_id_file(machine).write_text(key + "\n")
    done, document = routemark.summary(machine, org=ORG)
    assert done.returncode == 0 and document["machine"] is None and key not in done.stdout


def test_the_command_that_loses_reads_the_one_the_other_made(machine, monkeypatch):
    """Two commands at once: this one looked, saw no id, and by the time it makes its own the other's is
    there. It makes nothing over it and says the other's."""
    _here(machine, monkeypatch)
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    kept = routemark.the_machines_id_file(machine)
    the_others = "0123456789abcdef0123456789abcdef"
    looking, looked = state._the_id_in, []

    def looked_too_early(held):
        looked.append(held)
        if len(looked) == 1:
            found = looking(held)  # nothing there yet
            kept.write_text(the_others + "\n")  # ... and now the other command's is
            return found
        return looking(held)

    monkeypatch.setattr(state, "_the_id_in", looked_too_early)
    assert state.machine_id(make=True) == (the_others, None)
    assert kept.read_text() == the_others + "\n" and len(looked) == 2
    assert sorted(path.name for path in machine.state.iterdir()) == sorted([state.MARKER, state.MACHINE_ID, "runs"])


def test_several_commands_at_once_say_one_id(machine):
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    said: list = []

    def ask():
        done, document = routemark.summary(machine, org=ORG)
        said.append(document["machine"] if done.returncode == 0 else done.stderr)

    asking = [threading.Thread(target=ask) for _ in range(6)]
    for thread in asking:
        thread.start()
    for thread in asking:
        thread.join(120)
    assert len(said) == 6 and len(set(said)) == 1 and AN_ID.fullmatch(said[0]), said
    assert sorted(path.name for path in machine.state.iterdir()) == sorted([state.MARKER, state.MACHINE_ID, closed.FILE, "runs"])


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes through a read-only directory: nothing is refused")
def test_an_unwritable_home_is_said_with_the_systems_own_words_and_no_path(machine, monkeypatch):
    _here(machine, monkeypatch)
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    machine.state.chmod(0o500)
    try:
        document = summary.document(ORG)
        assert state.machine_id() == (None, None), "nothing is there, and nothing was asked to be made"
    finally:
        machine.state.chmod(0o700)
    [said] = _no_id(document)
    assert "could not be made" in said and "Permission denied" in said, said
    assert str(machine.state) not in said and str(machine.tmp) not in json.dumps(document)
    # Facts only: the document is what would be sent to an organisation, so the note says that the id
    # is absent and nothing more. No advice to whoever is at the machine (the reference has that).
    assert said.endswith("Nothing else in the document is changed by that."), said
    assert "sandbox" not in said and "Controller" not in said and "running it" not in said, said
    assert not os.path.lexists(routemark.the_machines_id_file(machine))


def _all_of(home: Path) -> dict:
    """Every path under the home: a file's bytes, None for a folder."""
    return {str(path.relative_to(home)): path.read_bytes() if path.is_file() else None
            for path in sorted(home.rglob("*"))}


def test_the_only_thing_a_document_for_an_organisation_writes_is_the_id(machine):
    """Besides the index of closed tasks (`closed`), Routemark's own, which the first read of the records
    rebuilds where it is missing (the founder's 2 A of 2026-10-14) and no later document touches."""
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG)), ended=ENDED))
    assert routemark.summary(machine)[0].returncode == 0  # the whole machine's: the index is rebuilt here
    before = _all_of(machine.state)
    assert closed.FILE in before and state.MACHINE_ID not in before
    done, document = routemark.summary(machine, org=ORG)
    assert done.returncode == 0
    after = _all_of(machine.state)
    assert after == {**before, state.MACHINE_ID: (document["machine"] + "\n").encode()}
    for org in (ORG, ANOTHER_ORG, None):
        assert routemark.summary(machine, org=org)[0].returncode == 0
    assert _all_of(machine.state) == after, "a later document wrote something"


# --- what else looks through the home ------------------------------------------------------------


def test_the_console_serves_the_whole_machines_document_and_reads_the_id_where_it_is_there(machine, monkeypatch):
    _here(machine, monkeypatch)
    _holding(machine, _a_task_of(_file(machine.tmp / "orders-app", _of(ORG))))
    served = json.loads(console.out(console.DOCUMENTS["/api/summary"]()))
    assert served["machine"] is None and served["org"] is None
    assert not os.path.lexists(routemark.the_machines_id_file(machine)), "the console made the id"
    made = summary.document(ORG)["machine"]
    served = json.loads(console.out(console.DOCUMENTS["/api/summary"]()))
    assert served["machine"] == made and served["org"] is None
    assert {**served, "made": None} == {**summary.document(), "made": None}


def test_the_rest_of_routemark_leaves_the_ids_file_alone_and_says_nothing_of_it(machine):
    """`clean-up` and `disk` look through the home for what no run owns: the id's file is not that."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    routemark.name_the_organisation(repo, org=ORG)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    _, document = routemark.summary(machine, org=ORG)
    kept = routemark.the_machines_id_file(machine)
    as_made = kept.read_bytes()
    assert routemark.abandon(machine, account["run"]).returncode == 0
    cleaned, found = routemark.clean_up(machine)
    assert cleaned.returncode == 0, cleaned.stdout + cleaned.stderr
    used, per_project = routemark.disk(machine)
    assert used.returncode == 0, used.stdout + used.stderr
    for said in (cleaned.stdout, json.dumps(found), used.stdout):
        assert state.MACHINE_ID not in said and document["machine"] not in said, said
    assert kept.read_bytes() == as_made
    assert routemark.home(machine)[0] == 0, "the home no longer reads as Routemark's own"
    done, _ = routemark.delegate(machine, repo)  # INST-2: the home is still Routemark's to open
    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.summary(machine, org=ORG)[1]["machine"] == document["machine"]


# --- what is said of it --------------------------------------------------------------------------


def test_the_help_says_what_org_does():
    said = " ".join(cli._parser().format_help().split())
    summed = " ".join(cli._parser()._subparsers._group_actions[0].choices["summary"].format_help().split())
    assert "--org NAME" in summed
    assert "narrowed to the projects whose own file names that organisation" in summed
    assert "for a team's record" not in said and "TEAM-1" not in said + summed


def test_the_reference_says_org_beside_what_it_says_of_the_summary():
    said = " ".join((REPO / "src" / "routemark" / "shipped" / "routemark" / "REFERENCE.md").read_text().split())
    assert "routemark summary --json --org northwind" in said
    assert "every total counted again" in said
    assert "for a team's record" not in said
    # A task's row: the same but for the number its project's name may carry, which is the
    # organisation's own (the fix pass of 2026-10-10). The sentence that said "the same" alone is gone.
    assert "A task's own row is the same as in the whole machine's document." not in said
    assert "are worked out over that organisation's projects alone" in said


SHIPPED = REPO / "src" / "routemark" / "shipped"


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


def _the_summarys_help() -> str:
    return " ".join(cli._parser()._subparsers._group_actions[0].choices["summary"].format_help().split())


def test_each_document_is_called_what_it_is():
    """The whole machine's document holds every project on it and is not what is sent to anyone; what
    is for an organisation's record is the narrowed one. The reference's heading and the help's first
    words called the first by the second's name (the second review of M1, 2026-10-10)."""
    said, summed = _flat(SHIPPED / "routemark" / "REFERENCE.md"), _the_summarys_help()
    assert "What may leave this machine for an organisation's record** is one read-only document" not in said
    assert "The whole machine's document, every project on it, is for reading here" in said
    assert "What may leave this machine, for one organisation's record, is that document narrowed" in said
    assert "The whole machine's document is never what is sent" in said
    assert "this machine's facts, for an organisation's record" not in summed
    assert "Without --org it is the whole machine's document, every project on it, to read here" in summed
    assert "With --org NAME it is the document for that organisation's record" in summed


def test_what_says_that_a_line_is_not_a_plain_word_is_the_whole_machines_summary():
    """An organisation's document says nothing of a project that is not in it, and a project whose org
    line is read as absent is in none: "the summary says so" was true of `routemark summary` alone."""
    # The setup skill's copy went with the night-2 rewrite (ROU-174): it points at REFERENCE.md section 13.
    for where in (SHIPPED / "routemark" / "REFERENCE.md",):
        said = _flat(where)
        assert "the whole machine's summary (`routemark summary`) says so in a note" in said, where
        assert "organisation's document says nothing of a project that is not in it" in said, where
        assert "and the summary says so in a note." not in said and "and the summary says so." not in said, where


def test_the_setup_skill_says_organisation_where_the_requirement_does():
    """`task_text_in_summary`'s paragraph still said "team", twice, after TEAM-1 was reworded."""
    said = _flat(SHIPPED / "routemark-setup" / "SKILL.md")
    assert "for a project on a team" not in said and "team's record" not in said
    # Back after the night-2 rewrite's fix pass (ROU-174): the setup skill says what the line sends.
    assert "for a project that names an organisation" in said
    assert "`routemark summary --org` prints for that organisation's record" in said
    reference = _flat(SHIPPED / "routemark" / "REFERENCE.md")
    assert "for a project on a team" not in reference and "team's record" not in reference
