"""TEAM-1: a project's own file names its organisation and its name (ROU-146).

The founder's words, as `docs/requirements.md` has them: "The same file may give the project a name
for the organisation's record (`name`); where it does, that name stands in the summary in place of
the last folder, so a copy of the project at another path is still the same project. Both lines are
written on a task when it is delegated: while the project's folder is there its file as it stands
decides, and once the folder is gone what the task recorded stands." And of the file: two optional
lines at the top level, above `containment`; `routemark project add` writes neither; "a line that is
not a plain word is read as absent and said, never a stop". A plain word is a TOML string that is not
empty, has no line break and is not shaped like a credential: one the remover would leave as it is.

Four things are tested, in the order the words are met: what `project.load` reads; what a first
attempt and a direct run record; the ONE function that answers "which organisation and which name"
for a record (`project.org_and_name`); and what the summary does with the name. Nobody here is real:
the organisation is "northwind" and the project "orders-app".
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture: the pretend machine)

from routemark import project, summary  # noqa: E402

STARTED = "2026-09-24T20:00:00+00:00"
# Built here so no literal sits in the repository: a key by the prefix the remover knows.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
AS_ADDED = 'containment = "open"\ndata_policy = "unrestricted"\n\n[checks]\ncommands = []\n'
NAME, ORG = 'name = "orders-app"', 'org = "northwind"'
# What a line can hold that is not a plain word, as TOML spells it: a number, a table, an empty string,
# two lines (written both ways TOML has), two more things that are not a string at all, and two values
# the remover would change: a key by its own shape, alone and inside a longer line.
NOT_A_PLAIN_WORD = {
    "a number": "7",
    "a table": '{ first = "orders", second = "app" }',
    "empty": '""',
    "two lines": '"orders\\napp"',
    "two lines, written as two": '"""orders\napp"""',
    "a list": '["orders-app"]',
    "true": "true",
    "a credential": f'"{SYNTHETIC_KEY}"',
    "a credential among other words": f'"the orders app {SYNTHETIC_KEY}"',
}


def _file(folder, *top, below: str = "") -> Path:
    """A project's own file as a person edits it: these lines at its top, above `containment`."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / project.FILE).write_text("".join(f"{line}\n" for line in top) + AS_ADDED + below)
    return folder


def _a_task_of(folder, **facts) -> dict:
    """A first attempt's record of a project at `folder`, as an abandoned task eligible for an organisation summary."""
    return {"project": str(folder), "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
            "started": STARTED, "abandoned": {"at": STARTED}, **facts}


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for pair in value.items() for part in pair for s in _strings(part)]
    if isinstance(value, list):
        return [s for inner in value for s in _strings(inner)]
    return []


# --- 1. the file: two optional lines at the top level ------------------------------------------------


def test_the_two_lines_are_read_from_the_top_of_the_file(tmp_path):
    found = project.load(_file(tmp_path / "work", NAME, ORG))
    assert (found.name, found.org, found.not_plain_words) == ("orders-app", "northwind", ())


def test_a_file_with_neither_line_loads_as_it_always_did(tmp_path):
    found = project.load(_file(tmp_path / "work"))
    assert (found.name, found.org, found.not_plain_words) == (None, None, ())
    assert (found.containment, found.data_policy, found.checks) == ("open", "unrestricted", ())


def test_each_line_is_read_by_itself(tmp_path):
    only_a_name = project.load(_file(tmp_path / "one", NAME))
    assert (only_a_name.name, only_a_name.org) == ("orders-app", None)
    only_an_org = project.load(_file(tmp_path / "two", ORG))
    assert (only_an_org.name, only_an_org.org) == (None, "northwind")


def test_a_line_typed_under_checks_belongs_to_that_table_and_is_not_one_of_these(tmp_path):
    found = project.load(_file(tmp_path / "work", below=f"{NAME}\n{ORG}\n"))
    assert (found.name, found.org, found.not_plain_words) == (None, None, ())


def test_a_line_typed_under_checks_is_known_to_be_there_so_that_it_can_be_said(tmp_path):
    """As `readable` under `[checks]` is (`readable_under_checks`): kept only so it can be said, never
    read as a name, never a stop. Either line, whatever it holds."""
    for number, below in enumerate((f"{NAME}\n", f"{ORG}\n", f"{NAME}\n{ORG}\n", "org = 7\n")):
        found = project.load(_file(tmp_path / f"below-{number}", below=below))
        assert found.org_or_name_under_checks is True, below
        assert (found.name, found.org, found.not_plain_words) == (None, None, ())
    for number, top in enumerate(((), (NAME, ORG))):
        assert project.load(_file(tmp_path / f"top-{number}", *top)).org_or_name_under_checks is False, top
    its_org_above = project.load(_file(tmp_path / "both", ORG, below=f"{NAME}\n"))
    assert (its_org_above.org, its_org_above.name, its_org_above.org_or_name_under_checks) == ("northwind", None, True)


@pytest.mark.parametrize("value", NOT_A_PLAIN_WORD.values(), ids=NOT_A_PLAIN_WORD.keys())
def test_a_line_that_is_not_a_plain_word_is_read_as_absent_and_never_a_stop(tmp_path, value):
    found = project.load(_file(tmp_path / "work", f"name = {value}", f"org = {value}"))  # loads: no Problem
    assert (found.name, found.org) == (None, None)
    assert found.not_plain_words == ("name", "org"), "which lines were not a plain word is kept, to be said"


def test_one_line_that_is_not_a_plain_word_leaves_the_other_as_it_reads(tmp_path):
    found = project.load(_file(tmp_path / "work", "name = 7", ORG))
    assert (found.name, found.org, found.not_plain_words) == (None, "northwind", ("name",))


def test_project_add_writes_neither_line(machine):
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo)
    assert added.returncode == 0, added.stdout + added.stderr
    text = (repo / routemark.the_project_file()).read_text()
    written = tomllib.loads(text)
    assert "name" not in written and "org" not in written, written
    assert not [line for line in text.splitlines() if line.lstrip("# ").startswith(("name", "org"))], text
    found = project.load(repo)
    assert (found.name, found.org, found.not_plain_words) == (None, None, ())


# --- 2. the record: both facts on the first attempt, and on direct work ------------------------------


def _with_the_lines(machine, *top, name="project") -> Path:
    repo = machine.new_repo(name)
    return _file(repo, *top)


def test_both_lines_are_written_on_the_first_attempts_record_beside_the_projects_path(machine):
    machine.install_fake_harness()
    repo = _with_the_lines(machine, NAME, ORG)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    kept = routemark.run_record(machine, account["run"])
    assert kept["project"] == str(repo.resolve())
    assert kept[project.RECORDED_NAME] == "orders-app" and kept[project.RECORDED_ORG] == "northwind", kept


def test_a_project_that_gives_neither_line_records_neither_fact(machine):
    machine.install_fake_harness()
    repo = _with_the_lines(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    kept = routemark.run_record(machine, account["run"])
    assert project.RECORDED_NAME not in kept and project.RECORDED_ORG not in kept, sorted(kept)


def test_a_line_that_is_not_a_plain_word_is_not_written_on_the_record_and_stops_nothing(machine):
    machine.install_fake_harness()
    repo = _with_the_lines(machine, "name = 7", 'org = ""')
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr  # never a stop, never a Problem
    kept = routemark.run_record(machine, account["run"])
    assert project.RECORDED_NAME not in kept and project.RECORDED_ORG not in kept, sorted(kept)


def test_the_facts_are_the_first_attempts_and_a_continuation_writes_none_of_its_own(machine):
    machine.install_fake_harness()
    repo = _with_the_lines(machine, NAME, ORG)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    judged, judgement = routemark.judge(machine, first["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, first["run"], "fail", tree=judgement["tree"], blocking=["Say more."])
    assert said.returncode == 0, said.stdout + said.stderr
    done, later = routemark.delegate(machine, repo, after=first["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    kept = routemark.run_record(machine, later["run"])
    assert kept["after"] == first["run"]
    assert project.RECORDED_NAME not in kept and project.RECORDED_ORG not in kept, sorted(kept)


def test_direct_work_records_both_facts_the_same_way(machine):
    repo = _with_the_lines(machine, NAME, ORG)
    done, account = routemark.direct_begin(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    kept = routemark.run_record(machine, account["run"])
    assert "direct" in kept and kept["project"] == str(repo.resolve())
    assert kept[project.RECORDED_NAME] == "orders-app" and kept[project.RECORDED_ORG] == "northwind", kept


def test_direct_work_on_a_project_that_gives_neither_line_records_as_it_always_did(machine):
    repo = _with_the_lines(machine)
    done, account = routemark.direct_begin(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    assert set(routemark.run_record(machine, account["run"])) == {"run", "project", "direct", "started"}


def test_a_delegation_and_direct_work_record_the_facts_through_one_function(tmp_path):
    """`project.on_record` is what both write: only the lines that are there and are a plain word."""
    both = project.load(_file(tmp_path / "both", NAME, ORG))
    assert project.on_record(both) == {project.RECORDED_NAME: "orders-app", project.RECORDED_ORG: "northwind"}
    assert project.on_record(project.load(_file(tmp_path / "one", ORG))) == {project.RECORDED_ORG: "northwind"}
    assert project.on_record(project.load(_file(tmp_path / "none"))) == {}
    assert project.on_record(project.load(_file(tmp_path / "odd", "name = 7", 'org = ""'))) == {}
    key = f'"{SYNTHETIC_KEY}"'
    assert project.on_record(project.load(_file(tmp_path / "keys", f"name = {key}", f"org = {key}"))) == {}


def test_a_credential_pasted_as_a_name_is_not_a_plain_word_and_reaches_no_record(machine):
    """Not the value, and not a placeholder standing for it either: a placeholder is the same for
    every credential, so two different lines would be recorded as one name."""
    machine.install_fake_harness()
    repo = _with_the_lines(machine, f'name = "{SYNTHETIC_KEY}"', f'org = "{SYNTHETIC_KEY}"')
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr  # never a stop
    assert SYNTHETIC_KEY not in done.stdout + done.stderr
    kept = (machine.state / "runs" / account["run"] / "run.json").read_text()
    assert SYNTHETIC_KEY not in kept, "a credential pasted as a name is on the record bare"
    assert project.RECORDED_NAME not in json.loads(kept) and project.RECORDED_ORG not in json.loads(kept), kept

    done, begun = routemark.direct_begin(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    assert SYNTHETIC_KEY not in done.stdout + done.stderr
    kept = (machine.state / "runs" / begun["run"] / "run.json").read_text()
    assert SYNTHETIC_KEY not in kept
    assert project.RECORDED_NAME not in json.loads(kept) and project.RECORDED_ORG not in json.loads(kept), kept


# --- 3. the one function: which organisation and which name, for a record ----------------------------


def test_while_the_folder_is_there_its_file_as_it_stands_decides(tmp_path):
    folder = _file(tmp_path / "work", NAME, ORG)
    record = _a_task_of(folder, **{project.RECORDED_NAME: "an-earlier-name", project.RECORDED_ORG: "an-earlier-org"})
    assert project.org_and_name(record) == ("northwind", "orders-app", ())
    _file(folder)  # the two lines taken out again: the file as it stands says neither
    assert project.org_and_name(record) == (None, None, ())


def test_a_record_made_before_this_build_is_read_through_its_projects_file(tmp_path):
    """Accepted by the founder with it: adding the `org` line makes a project's earlier tasks go too."""
    folder = _file(tmp_path / "work")
    record = _a_task_of(folder)  # neither fact on it
    assert project.org_and_name(record) == (None, None, ())
    _file(folder, NAME, ORG)
    assert project.org_and_name(record) == ("northwind", "orders-app", ())


def test_once_the_folder_is_gone_what_the_task_recorded_stands(tmp_path):
    folder = _file(tmp_path / "work", 'name = "another-name"', 'org = "another-org"')
    record = _a_task_of(folder, **{project.RECORDED_NAME: "orders-app", project.RECORDED_ORG: "northwind"})
    assert project.org_and_name(record)[:2] == ("another-org", "another-name")
    shutil.rmtree(folder)
    assert project.org_and_name(record) == ("northwind", "orders-app", ())


def test_a_record_with_neither_fact_and_its_folder_gone_says_neither(tmp_path):
    assert project.org_and_name(_a_task_of(tmp_path / "gone")) == (None, None, ())


def test_the_answer_names_its_two_parts(tmp_path):
    answer = project.org_and_name(_a_task_of(_file(tmp_path / "work", NAME, ORG)))
    assert (answer.org, answer.name, answer.not_plain_words) == ("northwind", "orders-app", ())


def test_whether_a_line_is_below_checks_is_asked_of_the_file_as_it_stands_and_of_the_same_read(tmp_path):
    folder = _file(tmp_path / "work", ORG, below=f"{NAME}\n")
    assert project.org_or_name_under_checks(str(folder)) is True
    assert project.org_or_name_under_checks(str(_file(tmp_path / "plain", NAME, ORG))) is False
    # One document's memory: the organisation, the name and this are answers of ONE read of the file.
    known: dict = {}
    assert project.org_and_name(_a_task_of(folder), known) == ("northwind", None, ())
    _file(folder, NAME, ORG)  # the file changes while that document is being made: nothing in it does
    assert project.org_or_name_under_checks(str(folder), known) is True
    assert project.org_or_name_under_checks(str(folder)) is False  # the next read is of the file as it stands then
    # Only the file can say it, and it never raises: a file that will not load, a folder that is gone
    # (whatever its task recorded), and what is not a path at all.
    (folder / project.FILE).write_text("this is not toml = = =\n")
    assert project.org_or_name_under_checks(str(folder)) is False
    shutil.rmtree(folder)
    for nothing_to_read in (str(folder), "", None, 7, {"project": str(folder)}):
        assert project.org_or_name_under_checks(nothing_to_read) is False, nothing_to_read


def test_a_line_that_is_not_a_plain_word_is_absent_and_the_answer_says_which(tmp_path):
    folder = _file(tmp_path / "work", "name = 7", ORG)
    record = _a_task_of(folder, **{project.RECORDED_NAME: "an-earlier-name"})
    answer = project.org_and_name(record)
    assert (answer.org, answer.name, answer.not_plain_words) == ("northwind", None, ("name",))


@pytest.mark.parametrize("held", [7, "", "orders\napp", {"first": "orders"}, ["orders-app"], True, None])
def test_what_a_record_holds_is_read_by_the_same_rule(tmp_path, held):
    record = _a_task_of(tmp_path / "gone", **{project.RECORDED_NAME: held, project.RECORDED_ORG: held})
    assert project.org_and_name(record) == (None, None, ())


@pytest.mark.parametrize("record", [{}, {"project": 7}, {"project": None, "org": 3}, {"project": ""},
                                    {"project": "\x00"}, "not a record", None, []])
def test_it_answers_for_whatever_it_is_handed_and_never_raises(record):
    assert project.org_and_name(record) == (None, None, ())


def test_a_folder_that_is_there_with_a_file_that_cannot_be_read_says_neither(tmp_path):
    """The folder is there, so its file decides; a file that is not there, or will not parse, names
    nothing. What the record holds does not stand in for it while the folder is there."""
    record = _a_task_of(tmp_path / "work", **{project.RECORDED_NAME: "orders-app", project.RECORDED_ORG: "northwind"})
    (tmp_path / "work").mkdir()
    assert project.org_and_name(record) == (None, None, ())  # no file at all
    (tmp_path / "work" / project.FILE).write_text("this is not toml = = =\n")
    assert project.org_and_name(record) == (None, None, ())
    (tmp_path / "work" / project.FILE).write_text(f"{NAME}\n{ORG}\n")  # no containment: `load` says a Problem
    assert project.org_and_name(record) == (None, None, ())


def test_the_answer_never_holds_a_credential_nor_a_placeholder_for_one(tmp_path):
    """A value the remover would change is not a plain word, in the file and on a record alike: it is
    read as absent. So the answer is what was written, exactly, and may be compared as written."""
    folder = _file(tmp_path / "work", f'name = "{SYNTHETIC_KEY}"', f'org = "{SYNTHETIC_KEY}"')
    assert project.org_and_name(_a_task_of(folder)) == (None, None, ("name", "org"))
    shutil.rmtree(folder)
    planted = _a_task_of(folder, **{project.RECORDED_NAME: SYNTHETIC_KEY, project.RECORDED_ORG: SYNTHETIC_KEY})
    assert project.org_and_name(planted) == (None, None, ())  # a record written by hand: the same rule


def test_the_answer_is_the_word_as_it_was_written(tmp_path):
    for written in ("northwind", "North Wind & Co.", " northwind ", "[removed]"):
        folder = _file(tmp_path / "work", f'name = "{written}"', f'org = "{written}"')
        assert project.org_and_name(_a_task_of(folder)) == (written, written, ())
        shutil.rmtree(folder)
        recorded = _a_task_of(folder, **{project.RECORDED_NAME: written, project.RECORDED_ORG: written})
        assert project.org_and_name(recorded) == (written, written, ())


def test_one_document_reads_each_projects_file_once(tmp_path, monkeypatch):
    """All three questions of a project's file, from one read: `known` is a document's memory of it."""
    folder = _file(tmp_path / "work", NAME, ORG, f"{project.TASK_TEXT_IN_SUMMARY} = true")
    read = []
    loading = project.load
    monkeypatch.setattr(project, "load", lambda root: read.append(str(root)) or loading(root))
    known: dict = {}
    for _ in range(5):
        assert project.org_and_name(_a_task_of(folder), known)[:2] == ("northwind", "orders-app")
        assert project.sends_task_text(str(folder), known) is True
    assert read == [str(folder)], read
    _file(folder)  # the file changes: what the document read stands for that document
    assert project.org_and_name(_a_task_of(folder), known)[:2] == ("northwind", "orders-app")
    assert project.sends_task_text(str(folder), known) is True
    assert read == [str(folder)], read
    assert project.org_and_name(_a_task_of(folder)) == (None, None, ())  # and with no memory, it is read
    assert project.sends_task_text(str(folder)) is False


def test_whether_the_task_text_goes_is_the_files_own_word_and_nothing_else(tmp_path):
    opted = f"{project.TASK_TEXT_IN_SUMMARY} = true"
    assert project.sends_task_text(str(_file(tmp_path / "yes", opted))) is True
    assert project.sends_task_text(str(_file(tmp_path / "no"))) is False
    assert project.sends_task_text(str(_file(tmp_path / "a-word", f'{project.TASK_TEXT_IN_SUMMARY} = "yes"'))) is False
    assert project.sends_task_text(str(tmp_path / "gone")) is False  # no folder: nothing on a record stands in
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / project.FILE).write_text(f"{opted}\nthis is not toml = = =\n")
    assert project.sends_task_text(str(tmp_path / "broken")) is False
    for not_a_path in ("", None, 7, "\x00"):
        assert project.sends_task_text(not_a_path) is False  # never raises


# --- 4. the summary: the name in place of the last folder --------------------------------------------


def test_two_copies_of_one_repository_at_different_paths_are_one_project_in_the_summary(machine):
    """Through the command line, end to end: each copy's file gives the same name, a task is delegated
    in each, and the summary has ONE project of two tasks, named as the file names it."""
    machine.install_fake_harness()
    one = _with_the_lines(machine, NAME, ORG, name="checkout-a")
    two = _with_the_lines(machine, NAME, ORG, name="checkout-b")
    for repo in (one, two):
        done, _ = routemark.delegate(machine, repo)
        assert done.returncode == 0, done.stdout + done.stderr
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["projects"] == [{"name": "orders-app", "numbered": False, "tasks": 2}]
    assert [task["project"] for task in document["tasks"]] == ["orders-app", "orders-app"]
    assert "checkout-a" not in done.stdout and "checkout-b" not in done.stdout


def test_a_copy_whose_folder_has_been_removed_is_still_that_project_by_what_its_task_recorded(machine):
    machine.install_fake_harness()
    one = _with_the_lines(machine, NAME, ORG, name="checkout-a")
    two = _with_the_lines(machine, NAME, ORG, name="checkout-b")
    for repo in (one, two):
        done, _ = routemark.delegate(machine, repo)
        assert done.returncode == 0, done.stdout + done.stderr
    shutil.rmtree(two)
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["projects"] == [{"name": "orders-app", "numbered": False, "tasks": 2}]
    assert {task["project"] for task in document["tasks"]} == {"orders-app"}
    assert "checkout-b" not in done.stdout


def test_a_record_with_neither_fact_and_its_folder_gone_is_named_as_today(machine):
    routemark.a_record_holding(machine, _a_task_of("/somewhere/gone/app"))
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["projects"] == [{"name": "app", "numbered": False, "tasks": 1}]
    assert document["tasks"][0]["project"] == "app" and document["notes"] == []


def test_a_project_that_gives_no_name_is_named_as_today_while_its_folder_is_there(machine):
    folder = _file(machine.tmp / "work" / "app", ORG)  # an organisation, and no name
    routemark.a_record_holding(machine, _a_task_of(folder))
    _, document = routemark.summary(machine)
    assert document["projects"] == [{"name": "app", "numbered": False, "tasks": 1}]
    assert document["notes"] == []


def test_the_file_as_it_stands_names_a_projects_earlier_tasks_too(machine):
    """A record made before this build, with neither fact on it, is read through its project's file."""
    folder = _file(machine.tmp / "checkout-a", NAME)
    routemark.a_record_holding(machine, _a_task_of(folder))
    done, document = routemark.summary(machine)
    assert document["projects"] == [{"name": "orders-app", "numbered": False, "tasks": 1}]
    assert "checkout-a" not in done.stdout


def test_projects_that_share_a_last_folder_and_give_no_name_are_numbered_as_today_beside_a_named_one(machine):
    """The numbering is among the projects named by their last folder: one that gives a name takes no number
    and uses none up. And the list is in the order it always was, by path, where a project that gives a
    name stands where the FIRST of its paths does."""
    named = _file(machine.tmp / "a" / "app", NAME)
    for folder in (named, _file(machine.tmp / "b" / "app"), _file(machine.tmp / "c" / "app")):
        routemark.a_record_holding(machine, _a_task_of(folder))
    routemark.a_record_holding(machine, _a_task_of(_file(machine.tmp / "d" / "copy", NAME)))  # a copy, later by path
    _, document = routemark.summary(machine)
    names = {row["name"]: row["numbered"] for row in document["projects"]}
    assert names == {"orders-app": False, "app": False, "app 2": True}, document["projects"]
    # By path and not by name: "orders-app" is first because a/app is, though its copy at d/copy is
    # the last path of all and its name the last in the alphabet.
    assert [row["name"] for row in document["projects"]] == ["orders-app", "app", "app 2"], document["projects"]
    assert sorted(task["project"] for task in document["tasks"]) == ["app", "app 2", "orders-app", "orders-app"]
    [numbering] = [note for note in document["notes"] if "last folder" in note]
    assert "1 project(s)" in numbering and "app 2" in numbering, numbering


@pytest.mark.parametrize("value", NOT_A_PLAIN_WORD.values(), ids=NOT_A_PLAIN_WORD.keys())
def test_a_name_that_is_not_a_plain_word_is_absent_and_the_summary_says_so(machine, value):
    folder = _file(machine.tmp / "work" / "app", f"name = {value}")
    routemark.a_record_holding(machine, _a_task_of(folder))
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr  # never a stop, never a Problem
    assert document["projects"] == [{"name": "app", "numbered": False, "tasks": 1}]  # absent: named as today
    [said] = [note for note in document["notes"] if "plain word" in note]
    assert "name" in said and "app" in said and "read as absent" in said, said
    assert str(machine.tmp) not in " ".join(document["notes"]), "a note names a project, never its path"


def test_an_org_that_is_not_a_plain_word_is_absent_and_the_summary_says_so(machine):
    folder = _file(machine.tmp / "checkout-a", NAME, "org = 7")
    routemark.a_record_holding(machine, _a_task_of(folder))
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["projects"] == [{"name": "orders-app", "numbered": False, "tasks": 1}]
    [said] = [note for note in document["notes"] if "plain word" in note]
    assert "org" in said and "orders-app" in said and "read as absent" in said, said
    assert "checkout-a" not in done.stdout


def test_two_plain_lines_are_said_nothing_about(machine):
    routemark.a_record_holding(machine, _a_task_of(_file(machine.tmp / "checkout-a", NAME, ORG)))
    _, document = routemark.summary(machine)
    assert document["notes"] == []


# The founder's sentence (his 2 yes of 2026-10-10), exactly, with the count and each project as the
# summary names it, never a path.
BELOW_CHECKS = ("{count} project(s) have an org or name line below [checks] in their own file ({which}): a line "
                "there belongs to the checks, so it is not read. Move it to the top of the file, above containment.")


def test_org_and_name_appended_to_the_file_project_add_writes_are_said_by_the_whole_machines_summary(machine):
    """Appended at the end of the file `routemark project add` writes, both lines are below `[checks]`,
    where TOML gives them to that table: neither is read, and the whole machine's summary says so. An
    organisation's document says nothing of a project that is not in it, and this one is in none."""
    repo = machine.new_repo("orders")
    added = routemark.add_project(machine, repo)
    assert added.returncode == 0, added.stdout + added.stderr
    where = repo / routemark.the_project_file()
    where.write_text(where.read_text() + f"{ORG}\n{NAME}\n")
    routemark.a_record_holding(machine, _a_task_of(repo.resolve()))
    routemark.a_record_holding(machine, _a_task_of(_file(machine.tmp / "ledger-app", 'org = "southwind"')))

    done, whole = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr  # never a stop, never a Problem
    assert BELOW_CHECKS.format(count=1, which="orders") in whole["notes"], whole["notes"]
    assert sorted(row["name"] for row in whole["projects"]) == ["ledger-app", "orders"], "neither line was read"
    assert not [note for note in whole["notes"] if "plain word" in note], "a line that is not read is not misread"
    assert str(machine.tmp) not in " ".join(whole["notes"]), "a note names a project, never its path"

    done, theirs = routemark.summary(machine, org="southwind")
    assert done.returncode == 0, done.stdout + done.stderr
    assert len(theirs["tasks"]) == 1 and theirs["notes"] == [], theirs["notes"]
    assert "orders" not in done.stdout and "[checks]" not in done.stdout
    done, ours = routemark.summary(machine, org="northwind")  # its org line is not read: it names none
    assert done.returncode == 0 and ours["tasks"] == [] and ours["notes"] == [], ours
    assert "orders" not in done.stdout and "[checks]" not in done.stdout


def test_several_projects_with_a_line_below_checks_are_counted_and_each_named_as_the_summary_names_it(machine):
    its_name_above = _file(machine.tmp / "checkout-a", NAME, below=f"{ORG}\n")  # named "orders-app" by its file
    by_its_folder = _file(machine.tmp / "ledger", below='name = "ledger-app"\n')
    plain = _file(machine.tmp / "scratchpad", 'name = "scratch"', ORG)
    for folder in (its_name_above, by_its_folder, plain):
        routemark.a_record_holding(machine, _a_task_of(folder))
    _, document = routemark.summary(machine)
    assert document["notes"] == [BELOW_CHECKS.format(count=2, which="ledger, orders-app")], document["notes"]


def test_a_project_in_an_organisations_document_with_a_line_below_checks_is_said_there(machine):
    """Its `org` at the top and its `name` below `[checks]`: it IS in its organisation's document, by
    its last folder, and the note may speak of it there, as the note on a line that is not a plain
    word does. A project of another organisation with such a line is not spoken of."""
    ours = _file(machine.tmp / "checkout-a", ORG, below=f"{NAME}\n")
    theirs = _file(machine.tmp / "ledger", 'org = "southwind"', below='name = "ledger-app"\n')
    for folder in (ours, theirs):
        routemark.a_record_holding(machine, _a_task_of(folder))
    done, narrowed = routemark.summary(machine, org="northwind")
    assert done.returncode == 0, done.stdout + done.stderr
    assert narrowed["projects"] == [{"name": "checkout-a", "numbered": False, "tasks": 1}]
    assert narrowed["notes"] == [BELOW_CHECKS.format(count=1, which="checkout-a")], narrowed["notes"]
    assert "ledger" not in done.stdout
    _, whole = routemark.summary(machine)
    assert BELOW_CHECKS.format(count=2, which="checkout-a, ledger") in whole["notes"], whole["notes"]


def test_a_credential_pasted_as_a_name_does_not_reach_the_summary_and_names_nothing(machine):
    machine.install_fake_harness()
    repo = _with_the_lines(machine, f'name = "{SYNTHETIC_KEY}"', f'org = "{SYNTHETIC_KEY}"')
    last_folder = repo.name
    done, _ = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    done, document = routemark.summary(machine)  # the folder is there: read from the file as it stands
    assert done.returncode == 0, done.stdout + done.stderr
    assert SYNTHETIC_KEY not in done.stdout
    assert document["projects"] == [{"name": last_folder, "numbered": False, "tasks": 1}]
    said = [note for note in document["notes"] if "plain word" in note]
    assert len(said) == 2 and all(last_folder in note for note in said), document["notes"]
    shutil.rmtree(repo)
    done, document = routemark.summary(machine)  # the folder is gone: the task recorded neither line
    assert done.returncode == 0, done.stdout + done.stderr
    assert SYNTHETIC_KEY not in done.stdout
    assert document["projects"] == [{"name": last_folder, "numbered": False, "tasks": 1}]


def test_the_name_adds_no_key_anywhere_in_the_summary(machine):
    """This track adds no fact that leaves the machine: the document's keys, the project's and the
    task's are the ones the locked test pins, with the two lines there and without them."""
    plain = _file(machine.tmp / "plain")
    routemark.a_record_holding(machine, _a_task_of(plain))
    _, before = routemark.summary(machine)
    routemark.a_record_holding(machine, _a_task_of(_file(machine.tmp / "checkout-a", NAME, ORG)))
    _, after = routemark.summary(machine)
    assert set(after) == set(before)
    assert {frozenset(row) for row in after["projects"]} == {frozenset({"name", "numbered", "tasks"})}
    assert {frozenset(task) for task in after["tasks"]} == {frozenset(before["tasks"][0])}
    assert "northwind" not in _strings(after), "the organisation is not a fact this track puts in the summary"


def test_the_console_serves_the_same_named_document(machine, monkeypatch):
    from routemark import console

    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)
    routemark.a_record_holding(machine, _a_task_of(_file(machine.tmp / "checkout-a", NAME, ORG)))
    served = json.loads(console.out(console.DOCUMENTS["/api/summary"]()))
    # Apart from `made`, the time each was made: two documents a moment apart differ in that alone.
    assert {**served, "made": None} == {**summary.document(), "made": None}
    assert served["tasks"][0]["project"] == "orders-app"


def test_the_summary_still_writes_nothing_under_the_home(machine):
    """Nothing of the record, and nothing but Routemark's own index of closed tasks, which the first read of
    the records rebuilds where it is missing (the founder's 2 A of 2026-10-14) and a later read leaves alone."""
    run_id = f"20200103T040506-{os.urandom(3).hex()}"  # the record carries its own run id, as a written one does
    routemark.a_record_holding(machine, {"run": run_id, **_a_task_of(_file(machine.tmp / "checkout-a", NAME, "org = 7"))},
                               called=run_id)
    records = routemark.run_record(machine, _the_one_run(machine))
    done, _ = routemark.summary(machine)  # the first read: the index is rebuilt here, and nothing else is written
    assert done.returncode == 0
    assert routemark.run_record(machine, _the_one_run(machine)) == records, "a read wrote on the record"
    before = routemark.everything_kept(machine)
    assert "closed" in before, "the index of closed tasks was not rebuilt"
    done, _ = routemark.summary(machine)
    assert done.returncode == 0
    assert routemark.everything_kept(machine) == before


def _the_one_run(machine) -> str:
    [run_id] = [path.name for path in (machine.state / "runs").iterdir()]
    return run_id


# --- 5. what the shipped guidance says of the two lines ----------------------------------------------


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


SHIPPED = REPO / "src" / "routemark" / "shipped"


def test_the_reference_says_the_two_lines_exist_and_what_each_does():
    said = _flat(SHIPPED / "routemark" / "REFERENCE.md")
    assert '`name = "orders-app"`' in said and '`org = "northwind"`' in said
    assert "in place of its last folder" in said and "is one project" in said
    assert "`routemark project add` writes neither" in said
    assert "(one line in quotes that is not empty and not shaped like a credential)" in said


def test_the_setup_skill_says_the_two_lines_are_the_users_to_add():
    said = _flat(SHIPPED / "routemark-setup" / "SKILL.md")
    assert '`name = "orders-app"`' in said and '`org = "northwind"`' in said
    assert "The user adds them, never you." in said
    # The night-2 rewrite (ROU-174) and its fix pass: the setup skill says what each line is; how a line that
    # is not a plain word is read is in REFERENCE.md section 13, behind a pointer.
    assert "How each is read (when a line counts as absent, when it is written on a task): REFERENCE.md section 13." in said
    assert "(one line in quotes that is not empty and not shaped like a credential)" in _flat(
        SHIPPED / "routemark" / "REFERENCE.md")


def test_the_reference_and_the_setup_skill_say_a_line_below_checks_is_not_read_either():
    """In the sentence that already says a line which is not a plain word is read as absent: a line
    below `[checks]` is not read either, and the whole machine's summary says so."""
    for where in (SHIPPED / "routemark" / "REFERENCE.md",):  # the setup skill's copy: night-2, ROU-174
        assert ("(one line in quotes that is not empty and not shaped like a credential) is read as absent, a "
                "line below `[checks]` is not read either, and the whole machine's summary (`routemark summary`) "
                "says so in a note.") in _flat(where), where
