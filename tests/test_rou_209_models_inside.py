"""ROU-209: inside a container, OpenCode has the models built into its own build, not the machine's catalogue file.

The founder's decisions of 2026-11-13, in his words: "A, as worded" (words, and the image run's first line says
which OpenCode is inside), then, on the corrected measurement (docs/reviews/rou-209-2026-11-13/MEASURE.md), "A, take
it out": the catalogue file no longer goes into image runs, and the sandbox keeps it exactly as before. No new stop,
default or setting. The guarantee is `tests/guarantees/test_safe_1_image_guarantees.py`'s catalogue test.
The words were corrected on 2026-11-14 and again on 2026-11-15, each at his "Yes, apply them": the public
catalogue OpenCode fetches in the background counts only when it lands first, and on an idle machine it did not
(MEASURE.md, its sections of those days).
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess

import pytest

from routemark import credentials, image, judge, sandbox, skills
from routemark.harnesses import opencode
from test_delegate import A_REVIEWING_HARNESS, A_REVIEWING_MODEL, go
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_image_containment import a_fence
from test_image_delegate import A_LEADS, imaged  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)

AFTER_IT = "runs in a container from routemark-recipe/python-node:test (sha256:"


# --- 1. the image run's first line ----------------------------------------------------------------------------


def test_the_first_line_says_the_version_the_harness_inside_the_image_said(machine):
    (line,) = image.what_is_said("opencode", a_fence(machine), [], "", [], "2.2.5")
    assert line.startswith(f"Image: opencode 2.2.5, the one in the image, {AFTER_IT}"), line
    assert " on docker 29.7.2. Inside it: " in line


def test_the_first_line_says_so_where_the_harness_inside_did_not_say_its_version(machine):
    (line,) = image.what_is_said("opencode", a_fence(machine), [], "", [], None)
    assert line.startswith(
        f"Image: opencode, the one in the image (it did not say its version), {AFTER_IT}"), line
    assert " on docker 29.7.2. Inside it: " in line


@pytest.mark.parametrize("told", ["", "not a number", "sk-" + "Zq9Xw8Vu7Ts6Rq5P" * 2, 225, ["2.2.5"]])
def test_a_version_that_is_not_a_number_is_said_as_did_not_say(machine, told):
    (line,) = image.what_is_said("opencode", a_fence(machine), [], "", [], told)
    assert line.startswith(
        f"Image: opencode, the one in the image (it did not say its version), {AFTER_IT}"), line
    assert credentials.redact(line) == line


def _inside(machine, said):
    conf = machine / "bin" / "docker.conf"
    kept = [one for one in conf.read_text().splitlines() if not one.startswith("harness_version=")]
    conf.write_text("".join(f"{one}\n" for one in kept) + f"harness_version={said}\n")


@pytest.mark.parametrize("inside, starts", [
    ("2.2.5", f"Image: opencode 2.2.5, the one in the image, runs in a container from {A_LEADS}"),
    ("none", "Image: opencode, the one in the image (it did not say its version), runs in a container from "
             f"{A_LEADS}"),
])
def test_the_run_says_what_its_self_check_read_inside_the_image(imaged, inside, starts):
    machine, _ = imaged
    _inside(machine, inside)
    account, said = go(imaged)
    assert account["exit_code"] == 0, account
    (line,) = [one for one in said if one.startswith("Image: ")]
    assert line.startswith(starts), line


def test_a_carried_on_image_attempt_says_what_its_own_self_check_read(imaged):
    from routemark import delegate

    machine, repo = imaged
    _inside(machine, "2.2.0")
    first, _ = go(imaged)
    found = judge.capture(first["run"], say=lambda _: None)
    judge.record_verdict(first["run"], "fail", "controller: a-reviewer",
                         [{"text": "the greeting is not capitalised", "blocking": True}],
                         tree=found["tree"], say=lambda _: None, harness=A_REVIEWING_HARNESS,
                         model=A_REVIEWING_MODEL)
    _inside(machine, "2.2.5")
    said: list[str] = []
    account = delegate.run(repo, None, "opencode", "fakeprovider", "fake-model", say=said.append,
                           after=first["run"])
    # The line is said before the harness starts; whether the fake carries the session on is not this test's.
    assert account["version"] == "2.2.5", account
    (line,) = [one for one in said if one.startswith("Image: ")]
    assert line.startswith(f"Image: opencode 2.2.5, the one in the image, runs in a container from {A_LEADS}"), line


# --- the catalogue file stays out of an image and in a sandbox -------------------------------------------------


def _laid(machine, reach):
    record_dir = machine / "state" / "runs" / "20261113T000000-abcdef"
    record_dir.mkdir(parents=True, exist_ok=True)
    box = machine / "state" / "work" / "20261113T000000-abcdef.box"
    box.mkdir(parents=True, exist_ok=True)
    resolved = {"runtime": {"command": str(machine / "bin" / "docker"), "version": "29.7.2"},
                "reference": "routemark-recipe/python-node:test", "id": "sha256:" + "5e" * 32}
    return image.lay_out(record_dir.name, record_dir, box, reach, [], resolved)


def _a_reach(machine, **more):
    settings, catalogue = machine / ".config" / "opencode", machine / ".cache" / "opencode" / "models.json"
    settings.mkdir(parents=True, exist_ok=True)
    catalogue.parent.mkdir(parents=True, exist_ok=True)
    catalogue.write_text("{}\n")
    return {"login": [], "settings": [str(settings), str(catalogue)], "links": {}, "unreadable": [],
            "environment": {"OPENCODE_CONFIG_DIR": str(settings), "OPENCODE_MODELS_PATH": str(catalogue)},
            **more}, str(settings), str(catalogue)


def test_the_adapter_names_its_catalogue_as_a_file_an_image_run_leaves_out(machine):
    install(machine)
    reach = opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))
    catalogue = f"{machine}/.cache/opencode/models.json"
    assert reach.get("not_in_an_image") == [catalogue], reach
    assert catalogue in reach["settings"] and reach["environment"]["OPENCODE_MODELS_PATH"] == catalogue


def test_an_image_run_leaves_out_what_the_adapter_names_and_its_variable(machine):
    reach, settings, catalogue = _a_reach(machine, not_in_an_image=[str(machine / ".cache/opencode/models.json")])
    laid = _laid(machine, reach)
    assert laid.what_went_in() == [settings]
    assert laid.adds == {"OPENCODE_CONFIG_DIR": "/home/delegate/.config/opencode"}
    assert not [word for word in laid.argv(["opencode"], {}) if "models.json" in word or "MODELS_PATH" in word]


def test_a_path_left_out_that_is_not_among_the_settings_is_ignored(machine):
    reach, settings, catalogue = _a_reach(machine, not_in_an_image=[str(machine / "elsewhere" / "models.json")])
    laid = _laid(machine, reach)
    assert laid.what_went_in() == [settings, catalogue]
    assert laid.adds == {"OPENCODE_CONFIG_DIR": "/home/delegate/.config/opencode",
                         "OPENCODE_MODELS_PATH": "/home/delegate/.cache/opencode/models.json"}


def test_an_older_kept_fence_that_lists_the_catalogue_still_loads(machine):
    reach, settings, catalogue = _a_reach(machine)
    laid = _laid(machine, reach)  # as an older Routemark laid it out: the catalogue among the settings
    assert image.kept(laid.name.removeprefix("routemark-"), machine / "state" / "runs" / "20261113T000000-abcdef",
                      machine / "state" / "work" / "20261113T000000-abcdef.box") == laid


def test_a_sandboxed_run_still_reads_the_catalogue_and_is_told_where_it_is(machine, monkeypatch):
    install(machine)
    reach = opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))
    catalogue = f"{machine}/.cache/opencode/models.json"
    monkeypatch.setattr(sandbox, "available", lambda: True)
    monkeypatch.setattr(sandbox, "check_it_holds", lambda *args, **kwargs: None)
    outside = machine / "state" / "outside"
    outside.mkdir(parents=True)
    write_root = machine / "state" / "work" / "a.box"
    write_root.mkdir(parents=True)
    made = sandbox.prepare(write_root, outside, executable=str(machine / "bin" / "opencode"), reach=reach)
    assert made.adds["OPENCODE_MODELS_PATH"] == catalogue
    assert os.path.realpath(catalogue) in made.profile.read_text(), "the sandbox no longer grants the catalogue"


# --- 2. the OpenCode skill, "Inside an image" -------------------------------------------------------------------


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _skill() -> str:
    return _flat((skills.packaged_dir() / "routemark-opencode" / "SKILL.md").read_text())


def test_the_skill_says_the_settings_go_in_and_the_catalogue_does_not():
    text = _skill()
    assert ("Its settings directory goes in read-only, as on a sandboxed project, with the background service's "
            "`service.json` masked. The catalogue file on this machine does not go in.") in text
    assert "It reads its settings directory and model catalogue read-only" not in text
    assert "OpenCode 2.x does not read it" not in text


def test_the_skill_says_inside_opencode_has_the_models_built_into_its_own_build():
    text = _skill()
    paragraph = (
        "**Inside, OpenCode has the models built into its own build.** What `opencode models` lists on this machine is not "
        "what the OpenCode in the image knows. A model its build does not have ends the run in seconds with OpenCode's own "
        "words, \"Model unavailable: <provider>/<model>\", no work done and, on the proxy way, no request through the proxy. "
        "OpenCode also fetches the public catalogue in the background after it starts, and a newer model starts only when "
        "that fetch lands first: do not count on it. Measured on 2.1.3 with no catalogue file inside and the network open: "
        "a model newer than the build was unavailable 9 times of 9 on an idle machine and started 3 times of 3 on a busy "
        "one. The run's first line says which OpenCode is inside. `routemark try` asks the OpenCode on this machine, never "
        "the one in the image, so on an image project a name is settled by the delegation itself, and one that fails this "
        "way costs seconds. A newer OpenCode in the image is the user's to build (the recipe's README, \"A model newer than "
        "this OpenCode\"): tell them what OpenCode said, and ask.")
    assert paragraph in text
    assert "usually works" not in text and "has its own list of models, not this machine's" not in text
    assert text.index("which is not mounted.") < text.index(paragraph) < text.index(
        "On a sandboxed or image project never write a key")


def test_the_skill_says_the_trial_asks_the_opencode_on_this_machine():
    text = _skill()
    assert ("never with the list. On an image project the trial asks the OpenCode on this machine, not the one in "
            "the image (\"Inside an image\", above).") in text


# --- 3. each recipe's README ------------------------------------------------------------------------------------


SECTION = (
    "## A model newer than this OpenCode\n\n"
    "The delegate inside has the models built into the OpenCode this image holds, the version in the table above. Your\n"
    "own OpenCode's list does not go in, so a model it lists can be \"Model unavailable\" inside. When it is, build with\n"
    "an OpenCode that has the model, under a tag of your own, and name that tag in the project file, as for a pin that\n"
    "no longer builds:\n\n"
    "```\n"
    "docker build --build-arg OPENCODE_VERSION=\"VERSION\" -t \"TAG\" \"FOLDER\"\n"
    "```\n\n"
    "The first line of a run says which OpenCode is inside.\n")


@pytest.mark.parametrize("name", ["python", "node", "python-node"])
def test_each_recipes_readme_says_what_to_do_about_a_model_newer_than_its_opencode(name):
    text = (skills.packaged_dir() / "recipes" / name / "README.md").read_text()
    assert SECTION in text
    assert "usually works" not in text
    after = text.index("## When a pin no longer builds")
    nxt = text.index("\n## ", after + 1)
    assert text.index(SECTION) == nxt + 1, "the section is not directly after \"When a pin no longer builds\""
    assert text.index("| OpenCode, the harness |") < text.index(SECTION)


@pytest.mark.parametrize("name", ["python", "node", "python-node"])
def test_the_new_sections_command_parses_and_is_one_command(name):
    text = (skills.packaged_dir() / "recipes" / name / "README.md").read_text()
    section = text[text.index("## A model newer than this OpenCode"):]
    command = section.split("```\n", 2)[1].strip()
    done = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    assert not [token for token in lexer if token in {";", "&&", "||", "|", "&", ">", "<", "(", ")"}]
