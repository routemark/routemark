"""The floors an organisation pins (TEAM-5; the night round of 2026-10-18): the briefing's `floors` section read
to its shape, and `floors`, the one module that knows what a floor means.

The founder's decisions, in his words: 6.1 (ROU-136) "A, both forms; the census to 14 by his edit."; 6.2
(ROU-137) "A". The section's shape is the round's join 1 (`docs/reviews/night-2026-10-18/DESIGN.md`). What
the merge and `delegate` do with a floor is held by `tests/guarantees/test_team_5_floors_guarantees.py`.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

from routemark import errors, floors, organisations as orgs  # noqa: E402

ORG = "northwind"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "briefing-floors.json"
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


def the_fixture() -> dict:
    return json.loads(FIXTURE.read_text())


NOBODY, NAMED, SANDBOXED = (the_fixture()["floors"][at] for at in range(3))


# --- the section, read to its shape --------------------------------------------------------------------------


def test_a_briefing_with_floors_in_shape_is_read_and_its_floors_handed_back():
    document = the_fixture()
    assert orgs._briefing(document, ORG)
    assert orgs.floors_in(document) == document["floors"]


def test_a_briefing_without_a_floors_section_is_still_read_and_has_no_floors():
    document = the_fixture()
    del document["floors"]
    assert orgs._briefing(document, ORG), "an older service's briefing, with no floors, is no longer read"
    assert orgs.floors_in(document) == []


@pytest.mark.parametrize("change", [
    lambda floor: floor.update(floor="review"),
    lambda floor: floor.update(allow="everybody"),
    lambda floor: floor.update(allow=None),
    lambda floor: floor.update(names=["Sam"]),  # names on a floor that allows nobody
    lambda floor: floor.update(names="Sam"),
    lambda floor: floor.update(scope={"team": "billing"}),
    lambda floor: floor.update(set_at="yesterday"),
    lambda floor: floor.update(set_by=""),
    lambda floor: floor.update(set_by="Sam\nLee"),
    lambda floor: floor.update(set_by=SYNTHETIC_KEY),
    lambda floor: floor.pop("scope"),
])
def test_a_waiver_floor_out_of_shape_makes_the_document_absent(change):
    document = the_fixture()
    change(document["floors"][0])
    assert not orgs._briefing(document, ORG)


@pytest.mark.parametrize("names", [
    [],  # an empty list names nobody: in shape, and then no name is on it
    ["Sam"] * 20,
    ["x" * 80],
])
def test_a_named_floors_list_in_shape(names):
    document = the_fixture()
    document["floors"][1]["names"] = names
    assert orgs._briefing(document, ORG)


@pytest.mark.parametrize("names", [
    ["Sam"] * 21,
    ["x" * 81],
    ["Sam", 3],
    ["Sam", "Lee\n"],
    ["Sam", SYNTHETIC_KEY],
    "Sam, Lee",
])
def test_a_named_floors_list_out_of_shape_makes_the_document_absent(names):
    document = the_fixture()
    document["floors"][1]["names"] = names
    assert not orgs._briefing(document, ORG)


@pytest.mark.parametrize("change", [
    lambda floor: floor.update(allow="nobody"),
    lambda floor: floor.update(names=["Sam"]),
])
def test_a_sandboxed_floor_out_of_shape_makes_the_document_absent(change):
    document = the_fixture()
    change(document["floors"][2])
    assert not orgs._briefing(document, ORG)


def test_a_floors_section_that_is_not_a_list_makes_the_document_absent():
    document = the_fixture()
    document["floors"] = {"waiver": "nobody"}
    assert not orgs._briefing(document, ORG)


# --- what a floor means ---------------------------------------------------------------------------------------


def test_in_scope_is_the_organisations_floors_and_this_projects_by_name():
    assert floors.in_scope([NOBODY, NAMED, SANDBOXED], "billing") == [NOBODY, NAMED, SANDBOXED]
    assert floors.in_scope([NOBODY, NAMED, SANDBOXED], "payroll") == [NOBODY, SANDBOXED]


def test_a_floor_that_allows_nobody_refuses_every_waiver():
    assert floors.waiver_allowed([NOBODY], "billing", "Sam") is NOBODY


def test_a_named_floor_refuses_a_name_not_on_its_list_and_allows_one_that_is():
    assert floors.waiver_allowed([NAMED], "billing", "Kim") is NAMED
    assert floors.waiver_allowed([NAMED], "billing", "Lee") is None
    assert floors.waiver_allowed([NAMED], "billing", "  lee ") is None, "a name is matched trimmed, any case"
    assert floors.waiver_allowed([NAMED], "payroll", "Kim") is None, "a floor of another project applies here"


def test_every_waiver_floor_in_scope_applies_and_the_first_that_refuses_is_named():
    on_the_list = dict(NAMED, scope={"organisation": True}, names=["Lee"])
    assert floors.waiver_allowed([on_the_list, NAMED], "billing", "Sam") is on_the_list
    assert floors.waiver_allowed([NAMED, NOBODY], "billing", "Sam") is NOBODY
    assert floors.waiver_allowed([SANDBOXED], "billing", "Kim") is None


def test_the_sandboxed_floor_is_found_in_scope():
    assert floors.sandboxed_required([NOBODY, SANDBOXED], "billing") is SANDBOXED
    project_only = dict(SANDBOXED, scope={"project": "billing"})
    assert floors.sandboxed_required([project_only], "payroll") is None
    assert floors.sandboxed_required([NOBODY, NAMED], "billing") is None


def test_the_stop_is_team_5_in_the_organisations_words():
    stop = floors.stop(ORG, NOBODY, "routemark verdict --run 20261018T010203-abcdef X")
    assert isinstance(stop, errors.Refusal) and stop.requirement == "TEAM-5"
    assert stop.message.startswith("Northwind does not allow a review to be waived on this project (set by Sam, ")
    assert "Nothing was merged." in stop.message
    assert "routemark verdict --run 20261018T010203-abcdef X" in stop.next_action

    named = floors.stop(ORG, NAMED, "routemark verdict --run 20261018T010203-abcdef X")
    assert named.message.startswith("Northwind allows a review on this project to be waived only by Sam or Lee "
                                    "(set by Sam, ")
    assert "The name given was not one of them. Nothing was merged." in named.message


def test_the_sentences_off_a_floor_never_carry_a_credential():
    floor = copy.deepcopy(NAMED)
    floor["names"] = ["Sam", "Lee"]
    said = floors.floor_said(ORG, floor)
    assert said.startswith("Northwind allows a waiver only by Sam or Lee (set by Sam, ")
    assert said.endswith("; the name given was on the list.")
    raised = floors.raised_said(ORG, SANDBOXED)
    assert raised.startswith("Northwind requires a sandboxed delegate on this project (set by Sam, ")
    assert raised.endswith("this project's file says open, so the delegate runs sandboxed. Its network is open, "
                           "as on every sandboxed project.")


# --- under a raise, the two messages that offered an open project offer it no longer (triage 5) ---------------

OPEN_OFFERED = 'containment = "open"'


def test_safe_3_under_a_raise_names_the_floor_and_does_not_offer_to_make_the_project_open(monkeypatch, tmp_path):
    from routemark import sandbox

    monkeypatch.setattr(sandbox, "available", lambda: False)
    because = floors.raised_where_there_is_no_sandbox(ORG, SANDBOXED)
    with pytest.raises(errors.Refusal) as raised:
        sandbox.prepare(tmp_path / "w", tmp_path / "o", because=because)
    assert because in raised.value.message
    assert OPEN_OFFERED not in raised.value.next_action and "made open" not in raised.value.next_action, \
        raised.value.next_action
    with pytest.raises(errors.Refusal) as plain:
        sandbox.prepare(tmp_path / "w", tmp_path / "o")
    assert OPEN_OFFERED in plain.value.next_action, "without a raise the way through is as it was"


def test_a_harness_that_cannot_run_sandboxed_under_a_raise_names_the_floor_and_does_not_offer_open(tmp_path):
    from types import SimpleNamespace

    from routemark import delegate

    adapter, chosen = SimpleNamespace(), SimpleNamespace(root=tmp_path)  # no inside_a_sandbox: cannot run sandboxed
    because = floors.raised_where_there_is_no_sandbox(ORG, SANDBOXED)
    with pytest.raises(errors.Problem) as raised:
        delegate._what_a_sandboxed_harness_must_reach(adapter, "someharness", chosen, because=because)
    assert because in raised.value.next_action, raised.value.next_action
    assert OPEN_OFFERED not in raised.value.next_action and "made open" not in raised.value.next_action, \
        raised.value.next_action
    with pytest.raises(errors.Problem) as plain:
        delegate._what_a_sandboxed_harness_must_reach(adapter, "someharness", chosen)
    assert OPEN_OFFERED in plain.value.next_action, "without a raise the way through is as it was"
