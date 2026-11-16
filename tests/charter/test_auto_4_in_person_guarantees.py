"""AUTO-4: the two commands that are the user's, in person, need a person at a real terminal.

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). To move it: `git mv tests/guarantees/test_auto_4_in_person_guarantees.py
tests/charter/` and nothing else. Like the other guarantee tests it drives
Routemark the way a user does -- through its command line, on a pretend machine,
against a fake harness -- and never touches the real state home, a real harness
or a provider. Nothing here spells a flag, an exit code other than success, a
sentence Routemark prints, or a path inside the state home: that is the command
line's shape and lives in `tests/support/routemark_driver.py`.

The charter: "Some things are never automatic, however much autonomy a session
has: waiving a review, accepting a blocking finding, merging after a credential
hit... They wait for the user." Until the founder's sitting of 2026-09-21 "in
person" was a name typed onto the command, and nothing but skill text stopped a
Controller typing it. Waiving a review and clearing a credential finding are
the two commands (accepting a blocking finding goes through the waiver), and
each now works only with a terminal as its standard input. Always: Routemark no
longer knows whether anybody is watching, so there is no setting to ask.

What is held here is an honest Controller, or one misbehaving in the ordinary
way, running the command itself. One that deliberately fakes a terminal is
outside the charter's standard of mistakes and ordinary misbehaviour (the
founder, the same sitting).

Each test asks the same four things of one of the two commands, run as a
Controller runs it, with no terminal:

* it is refused, and the refusal names AUTO-4;
* nothing merged: the user's repository is, on disk, what it was;
* nothing about the run was recorded: its record is what it was;
* the refusal hands over a command for the user, and that command is the exact
  one: run as it was printed, by the user at a terminal, it does the thing. A
  command nobody could run, or one that did something else, fails there.

The driver runs every OTHER waiver and clearing in the locked tests the way the
user does, at a terminal, which is what "the user, named and in person" in
those tests means. `in_person=False` is its one way to say "as a Controller
would run it".
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import (a_credential_in_the_result, git, reviewed,  # noqa: E402
                                   the_whole_repository, what_changed_between)

assert Machine  # the pretend machine is the charter tests', not a second one


def test_auto_4_a_review_is_not_waived_with_nobody_at_a_terminal_and_the_user_is_handed_the_command(machine):
    """AUTO-4: "Never automatic... waiving a review, accepting a blocking finding... They wait for the user." """
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict="fail", blocking=["it is wrong"])
    repository_before = the_whole_repository(repo)
    record_before = the_record_of(machine, account["run"])

    done, record = routemark.merge(machine, account["run"], in_person=False,
                                   waive={"by": "Sam", "reason": "shipping it as it is"})

    assert routemark.refused(done) == "AUTO-4", done.stdout + done.stderr
    assert record is None
    after = the_whole_repository(repo)
    assert after == repository_before, (
        "a waiver nobody gave in person changed the real repository: "
        + what_changed_between(repository_before, after))
    assert the_record_of(machine, account["run"]) == record_before, \
        "a waiver nobody gave in person was recorded on the run"

    # The exact command, filled in: the user runs it as it was printed, and it
    # is their waiver of this run, by their name, for their reason.
    command = routemark.handed_over(done)
    assert command, "the refusal handed the user no command:\n" + done.stderr
    in_person = routemark.as_the_user(machine, command)
    assert in_person.returncode == 0, in_person.stdout + in_person.stderr
    merged = the_record_of(machine, account["run"])["merge"]
    assert merged["waiver"]["by"] == "Sam" and merged["waiver"]["reason"] == "shipping it as it is"
    assert git(repo, "rev-parse", merged["commit"] + "^{tree}") == found["tree"]


def test_auto_4_a_credential_finding_is_not_cleared_with_nobody_at_a_terminal_and_the_user_is_handed_the_command(
        machine):
    """AUTO-4: "merging after a credential hit". SAFE-4: "the user, named and in person, clears that finding"."""
    repo = a_project(machine)
    account, found, _ = a_credential_in_the_result(machine, repo)
    repository_before = the_whole_repository(repo)
    record_before = the_record_of(machine, account["run"])

    done, record = routemark.merge(
        machine, account["run"], in_person=False, cleared_by="Sam", tree=found["tree"],
        cleared=[(1, "the fixture our own tests are built on"), (2, "the same line, same fixture")])

    assert routemark.refused(done) == "AUTO-4", done.stdout + done.stderr
    assert record is None
    after = the_whole_repository(repo)
    assert after == repository_before, (
        "a clearing nobody gave in person changed the real repository: "
        + what_changed_between(repository_before, after))
    assert the_record_of(machine, account["run"]) == record_before, \
        "a clearing nobody gave in person was recorded on the run"

    # The exact command, filled in: every finding, each with its reason, the
    # name and the tree the numbers were read on, so the user types nothing.
    command = routemark.handed_over(done)
    assert command, "the refusal handed the user no command:\n" + done.stderr
    in_person = routemark.as_the_user(machine, command)
    assert in_person.returncode == 0, in_person.stdout + in_person.stderr
    merged = the_record_of(machine, account["run"])["merge"]
    assert [(one["number"], one["by"], one["why"]) for one in merged["cleared"]] == [
        (1, "Sam", "the fixture our own tests are built on"),
        (2, "Sam", "the same line, same fixture")]
    assert git(repo, "rev-parse", merged["commit"] + "^{tree}") == found["tree"]
