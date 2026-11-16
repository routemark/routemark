"""The setup round's track A: the setup skill's readiness section (ROU-202) and the image project's three steps
said once at `project add` (ROU-203).

ROU-202 rests on the founder's 8 A of 2026-10-29: "a skill and Routemark's words, open and fenced projects alike:
before delegating, what the task needs and what the machine has, stated as evidence (found, not found, the exact
command); the Controller names the cause and asks; nothing installed without his yes; a missing thing never widens
the fence." ROU-203 is words only: the plan `project add --containment image` prints says the three things an image
project needs before its first delegation, and no stop is added (the three stops still fire for a user who skips
the plan: `tests/test_image_containment.py`).
"""

from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path

import pytest

from routemark import cli, delegate, image, project

SKILLS = Path(__file__).resolve().parents[1] / "src" / "routemark" / "shipped"
SETUP = SKILLS / "routemark-setup" / "SKILL.md"
OPENCODE = SKILLS / "routemark-opencode" / "SKILL.md"
READINESS = "## Before a delegation: what the task needs, what the machine has"


def flat(text: str) -> str:
    return " ".join(text.split())


def section(text: str, heading: str) -> str:
    start = text.index(heading)
    following = text.find("\n## ", start + len(heading))
    return text[start:following if following != -1 else len(text)]


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=Sam", "-c", "user.email=sam@example.com",
                    "commit", "-q", "--allow-empty", "-m", "start"], check=True)
    return root


# --- ROU-203: the image project's three steps, said once at `project add` ------------------------------------


def the_image_note(notes: list[str]) -> str:
    [note] = [note for note in notes if note.startswith("This is an image project")]
    return note


def test_the_image_plan_says_the_runtime_the_recipes_and_the_build_command(repo):
    note = the_image_note(project.preview(repo, containment="image")["notes"])
    # 1. a container runtime must answer `docker` here, and Routemark installs none
    assert "a container runtime must answer `docker` on this machine" in note, note
    assert "Routemark installs none" in note and "`routemark discover` says whether one does" in note, note
    # 2. the recipes Routemark ships, each with a README, and the file's `recipe = ""` names one
    for name in image.recipes():
        assert name in note, (name, note)
    assert 'recipe = ""' in note and "each a Dockerfile with a README beside it" in note, note
    assert 'name = "NAME"' in note, note
    # 3. the first delegation prints the build command for the one named; running it is the user's
    assert ("the first delegation, while its image is not on this machine, stops before anything is started and "
            "prints the command that builds its image, filled in") in note, note
    assert "Routemark builds nothing" in note, note


def test_the_recipes_named_are_read_from_the_package_never_a_list_written_down(repo, tmp_path, monkeypatch):
    shipped = tmp_path / "recipes"
    for name in ("rust-tools", "go"):
        (shipped / name).mkdir(parents=True)
        (shipped / name / image.RECIPE_FILE).write_text("FROM scratch\n")
    monkeypatch.setattr(image, "RECIPES", shipped)
    note = the_image_note(project.preview(repo, containment="image")["notes"])
    assert "(go, rust-tools)" in note, note
    assert "python-node" not in note, note


def test_a_package_with_no_recipe_says_so_as_the_stop_does(repo, tmp_path, monkeypatch):
    monkeypatch.setattr(image, "RECIPES", tmp_path / "none")
    note = the_image_note(project.preview(repo, containment="image")["notes"])
    assert "(none in this version)" in note, note


def test_every_shipped_recipe_has_the_readme_the_plan_says_it_has():
    assert image.recipes(), "the package ships recipes"
    for name in image.recipes():
        assert (image.RECIPES / name / "README.md").is_file(), name


@pytest.mark.parametrize("containment", ["open", "sandboxed"])
def test_only_an_image_project_is_told_the_three_steps(repo, containment):
    notes = project.preview(repo, containment=containment)["notes"]
    assert not [note for note in notes if "docker" in note], notes


def test_project_add_prints_the_three_steps_once_and_creates_nothing_without_a_yes(repo, capsys):
    assert cli.main(["project", "add", str(repo), "--containment", "image"]) == 0
    said = capsys.readouterr().out
    assert said.count("This is an image project") == 1, said
    assert said.count("a container runtime must answer `docker` on this machine") == 1, said
    assert said.index("This is an image project") < said.index("Nothing was created."), said
    assert not (repo / project.FILE).exists()


def test_the_image_note_carries_no_angle_bracket_and_no_command_to_fill(repo):
    note = the_image_note(project.preview(repo, containment="image")["notes"])
    assert "<" not in note and ">" not in note, note
    # The one blank is the table's own, in capitals, as the file's comment line gives it.
    assert re.findall(r'name = "([^"]*)"', note) == ["NAME"], note
    # Every command quoted in it parses as shell.
    for command in re.findall(r"`([^`]+)`", note):
        shlex.split(command)


# --- ROU-202: the setup skill's readiness section ---------------------------------------------------------------


def test_the_readiness_section_is_near_the_top_and_named_in_the_description():
    text = SETUP.read_text()
    assert READINESS in text
    assert text.index(READINESS) < text.index("## Recommend one") < text.index("## Add the project")
    front = text.split("---", 2)[1]
    assert "before a delegation" in front, front


def test_the_readiness_section_says_the_evidence_in_the_form_8_a_gives():
    said = flat(section(SETUP.read_text(), READINESS))
    # open, sandboxed and image alike, before every delegation
    assert "on an open, sandboxed or image project alike" in said, said
    # each line found or not found, with the command that showed it
    assert '"found" or "not found", with the command that showed it' in said, said
    for command in ("routemark discover", "routemark checks --project", "command -v", 'test -n "$'):
        assert command in said, command
    # the key: set or unset, never its value
    assert "never its value" in said and '"not exported in this shell"' in said, said
    # ROU-202's own example, in the skill's words
    assert ("This task needs Flutter, the Dart MCP server and your Kimi connection. Flutter and the Dart MCP are "
            "ready. The Kimi key is not exported in this shell.") in said, said
    # FIX-2: Routemark states, the Controller names the cause and asks, never from an error phrase
    assert "Routemark states what it found and did not find; you name what is missing, and ask" in said, said
    assert "Never guess a cause from the words of an error" in said, said


def test_the_readiness_section_names_the_image_and_the_local_servers_runtimes():
    said = flat(section(SETUP.read_text(), READINESS))
    assert "the container runtime" in said and "the image" in said, said
    # 7 A of 2026-10-30: name the runtimes the user's local servers need; promise nothing about any server
    assert "Node for `npx`, uv for `uvx`" in said, said
    assert "Routemark promises nothing about any MCP server and installs nothing" in said, said



def test_the_runtimes_bullet_says_a_sandboxed_project_reads_no_runtime_under_the_home_and_a_check_is_the_probe():
    """TRIAGE.md A2 of the setup round (P3, the fix pass of 2026-11-03): `command -v` on this machine says "found" for
    a runtime under the home that the sandbox cannot read (`sandbox.what_is_said`, the tools-under-your-home line)."""
    said = flat(section(SETUP.read_text(), READINESS))
    bullet = said[said.index("- **The runtimes a local MCP server needs**"):]
    bullet = bullet[:bullet.index("For example:")]
    assert ("on an image project they run inside only if the recipe holds their runtimes; on an open one `command -v` "
            "says. On a sandboxed one a runtime kept under the user's home cannot be read inside the fence until its "
            "folder is on the `readable` list, whatever `command -v` says on this machine; inside a fence the only "
            "probe that counts is a check that uses the tool.") in bullet, bullet

def test_nothing_is_installed_without_the_users_yes_and_the_project_folder_rule_is_the_delegates_own():
    said = flat(section(SETUP.read_text(), READINESS))
    assert "Nothing is installed without the user's yes." in said, said
    assert "what installing it involves and what it costs" in said, said
    rule = "for the project, in its own folder, is fine; for the whole machine is not"
    assert rule in delegate.STANDING, "the sentence quoted is the one every delegate is given"
    assert f'"{rule}"' in said, said
    # the runtime for an image project: offered, named, installed only on the user's yes
    assert "Docker Desktop, colima or OrbStack" in said and "installs none" in said, said


def test_a_missing_thing_never_widens_the_fence_and_points_at_what_exists():
    said = flat(section(SETUP.read_text(), READINESS))
    assert "A missing thing never widens the fence." in said, said
    for not_this in ("a `readable` line for the home folder", "making the project open",
                     "a socket, a login or a key"):
        assert not_this in said, not_this
    assert "`readable` and the containment are the user's in every mode" in said, said
    # what exists, and nothing new: the ask folder, section 5a, the evidence routemark-fix reads
    assert "section 5b" in said and "section 5a" in said and "`routemark-fix`" in said, said


def test_what_was_agreed_is_kept_with_the_project_and_nothing_else():
    said = flat(section(SETUP.read_text(), READINESS))
    assert "What was agreed is kept with the project." in said, said
    assert "`[checks]`" in said and "`readable`" in said and "`[image]`" in said, said
    assert "Nothing else is kept" in said, said


def test_the_sections_requirement_ids_and_paths_are_the_shipped_kind():
    said = section(SETUP.read_text(), READINESS)
    assert not re.search(r"\b[A-Z]{2,6}-[0-9]+\b", said), "no requirement id: none is on a printed line here"
    assert "/Users/" not in said


def test_recommend_one_is_level_with_the_opencode_skill():
    said = flat(section(SETUP.read_text(), "## Recommend one"))
    assert "until OpenCode offers a way to run without listening on a port" not in said, said
    assert "Pi and Prime are the harnesses that run on sandboxed ones" in said, said
    # the OpenCode skill's own image sentence, in its words
    theirs = ("For a sandboxed project's task, offer the user Pi or Prime (`routemark-pi`, `routemark-prime`), or "
              "ask whether the project should be open or an image project, where OpenCode runs in a container")
    assert theirs in flat(OPENCODE.read_text()), "the sentence is the OpenCode skill's"
    assert theirs in said, said
    assert "which is theirs to decide" in said, said


def test_the_add_steps_tell_the_controller_to_read_the_image_plan_as_it_stands():
    said = flat(section(SETUP.read_text(), "## Add the project"))
    assert ("On an image one, it prints the three things its first delegation needs: a runtime answering "
            "`docker`, a recipe named in the file, and the build command the first delegation prints; read them "
            "that as it stands too.") in said, said
