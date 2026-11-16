"""ROU-200, the image round's track I, item 1: `containment = "image"`, the third value (the founder's 0 A of
2026-10-29: "a third containment value, `image`, any user may set in the project file; never required, never
installed by Routemark; a team floor pins it the way the sandboxed floor pins `sandboxed`").

The value as the project file holds it, as `routemark project add` writes it, as the census counts it, as the
summary sends it, and the floor that pins it. What an image run does is `tests/test_image_containment.py`.
"""

from __future__ import annotations

import copy
import json
import tomllib
from pathlib import Path

import pytest

from routemark import floors, organisations as orgs, project, state, summary
from routemark.errors import Problem
from test_project import repo  # noqa: F401  (fixture)

FLOORS = Path(__file__).resolve().parent / "fixtures" / "briefing-floors.json"


def test_image_is_the_third_containment_value_in_the_project_file_and_the_census():
    assert project.CONTAINMENT == ("open", "sandboxed", "image")
    assert state.RECORD_KINDS["runs"]["containment"] == ("open", "sandboxed", "image")
    # Format 5 sends the containment of a merge from the same tuple, so `image` is a word it may send.
    assert "image" in summary.CONTAINMENTS


def test_project_add_writes_an_image_project_whose_comment_names_three_values(repo):
    shown = project.create(repo, containment="image")
    text = Path(shown["file"]).read_text()
    data = tomllib.loads(text)
    assert data["containment"] == "image"
    containment_line = next(line for line in text.splitlines() if line.startswith("containment ="))
    assert "open, sandboxed or image" in containment_line, containment_line
    # The image is named in its own table, left for the user to fill: Routemark chooses no recipe.
    assert data["image"] == {"recipe": ""}
    assert project.load(repo).containment == "image"


@pytest.mark.parametrize("containment", ["open", "sandboxed"])
def test_every_project_files_comment_names_the_three_values_and_only_an_image_project_has_the_table(repo, containment):
    text = project.preview(repo, containment=containment)["content"]
    assert "open, sandboxed or image" in text
    assert "[image]" not in text


def test_the_readable_line_is_shown_on_an_image_project_too_and_is_read_only(repo):
    text = project.preview(repo, containment="image")["content"]
    line = next(line for line in text.splitlines() if line.startswith("# readable"))
    assert "image" in line and "READ" in line and "never write" in line, line


def test_an_image_projects_readable_list_is_the_agreed_reads_as_a_sandboxed_one_is(repo, tmp_path):
    folder = tmp_path / "tools"
    folder.mkdir()
    project.create(repo, containment="image")
    path = repo / project.FILE
    path.write_text(path.read_text().replace(
        'data_policy = ', f'readable = ["{folder}"]\ndata_policy = '))
    assert project.agreed_reads(project.load(repo)) == [str(folder)]


def test_the_image_table_is_kept_on_the_project_as_the_file_has_it(repo):
    project.create(repo, containment="image")
    path = repo / project.FILE
    path.write_text(path.read_text().replace('recipe = ""', 'recipe = "python-node"'))
    assert project.load(repo).image == {"recipe": "python-node"}


def test_a_containment_that_is_not_one_of_the_three_is_still_a_problem(repo):
    with pytest.raises(Problem) as raised:
        project.preview(repo, containment="container")
    assert "open, sandboxed, image" in raised.value.next_action


# --- the floor (TEAM-5): `image` pins it the way `sandboxed` pins sandboxed -----------------------------------


def a_briefing() -> dict:
    return json.loads(FLOORS.read_text())


def an_image_floor(**changes) -> dict:
    sandboxed = next(floor for floor in a_briefing()["floors"] if floor["floor"] == "sandboxed")
    return {**copy.deepcopy(sandboxed), "floor": "image", **changes}


A_DIGEST = "sha256:" + "ab" * 32


def test_an_image_floor_in_shape_is_read_with_or_without_the_leads_image():
    for floor in (an_image_floor(), an_image_floor(image=None),
                  an_image_floor(image=f"registry.example/team/dev@{A_DIGEST}")):
        document = a_briefing()
        document["floors"] = [floor]
        assert orgs._briefing(document, document["org"]), floor


@pytest.mark.parametrize("image", ["registry.example/team/dev:latest", "registry.example/team/dev", 3,
                                   f"registry.example/team/dev@{A_DIGEST}\nmore", "@" + A_DIGEST])
def test_an_image_floor_whose_image_is_not_a_name_and_a_digest_makes_the_document_absent(image):
    document = a_briefing()
    document["floors"] = [an_image_floor(image=image)]
    assert not orgs._briefing(document, document["org"])


def test_an_image_floor_that_allows_or_names_anyone_is_out_of_shape():
    for floor in (an_image_floor(allow="nobody"), an_image_floor(names=["Sam"])):
        document = a_briefing()
        document["floors"] = [floor]
        assert not orgs._briefing(document, document["org"]), floor


def test_the_image_floor_is_found_in_scope_and_the_sandboxed_finder_does_not_take_it():
    floor = an_image_floor()
    assert floors.image_required([floor], "billing") is floor
    assert floors.sandboxed_required([floor], "billing") is None
    assert floors.image_required([], "billing") is None


def test_the_raise_to_image_is_said_in_the_organisations_words():
    floor = an_image_floor()
    said = floors.raised_to_image_said("northwind", floor, "open")
    assert said.startswith("Northwind requires the delegate to run in a container from an image")
    assert "this project's file says open" in said
    led = floors.raised_to_image_said("northwind", an_image_floor(image=f"registry.example/team/dev@{A_DIGEST}"),
                                      "sandboxed")
    assert f"registry.example/team/dev@{A_DIGEST}" in led and "says sandboxed" in led
