"""SAFE-1 and JUDGE-2 on an IMAGE project: the checks run in a fresh container of the run's image.

The founder's 6 A of 2026-10-30: "`judge` on an image project runs each check in a fresh container of the
same image, on the judged export; a check that fails inside is said with today's failed-check words and
carried by the merge as today." A check runs code the delegate wrote, so on an image project it runs where
the delegate ran, never on the machine: the export mounted read-write at `/work`, a home of its own that
goes with its container, the `readable` folders read-only, nothing else.

Written with its module, in `tests/guarantees/` until the founder accepts it. These drive Routemark the way
a user does, through its command line, on a pretend machine, against the fake harness and the suite's fake
runtime (`tests/fakes/bin/docker`, put on the pretend machine's PATH), which records what it was asked and
lays each container out fresh. The run is a real image run: a project added with `--containment image`,
its `[image]` table naming a recipe Routemark ships, whose tag the fake runtime has, and the delegation
launched in a container of that image. A green run against the fake proves nothing about the real runtime;
the property was measured on colima (WORDS-J.md).

Nothing is planted but a harmless marker. Each test was run with the mechanism taken out and watched to
fail on its own assertion; `tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

FAKE_RUNTIME = REPO / "tests" / "fakes" / "bin" / "docker"
IMAGE = "sha256:" + "b" * 64

# The marker's text is made by `printf` from two halves, so the command that writes it never holds it whole:
# a file holding it is one a check wrote, never a record that names the command.
MARKER = "MARK-EDHERE"
WRITE = "printf '%s-%s\\n' MARK EDHERE"
# A check that writes the marker into the export, its home, its temporary directory and each XDG directory
# it has, then says where its home is.
PLANT = (f'{WRITE} > in-the-export.txt; for d in "$HOME" "${{TMPDIR:-/tmp}}" '
         '$(env | sed -n "s/^XDG_[A-Z_]*=//p"); do mkdir -p "$d" && '
         f'{WRITE} > "$d/marker.txt"; done; echo "HOME=$HOME"')
# A check that lists what is in its home, as `IN HOME: entry`.
LOOK = 'echo "HOME=$HOME"; ls -A "$HOME" | sed "s|^|IN HOME: |"'


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _env(machine) -> dict[str, str]:
    """The pretend machine's environment, with a temporary directory of its own: a check that ran on the
    machine would otherwise write into this machine's real per-user temporary directory."""
    tmp = machine.tmp / "users-tmp"
    tmp.mkdir(exist_ok=True)
    return {**machine.env(), "TMPDIR": str(tmp)}


def _the_runtime(machine, tag: str) -> Path:
    """The fake runtime on the pretend machine's PATH, holding one image: IMAGE, tagged `tag`."""
    shutil.copy2(FAKE_RUNTIME, machine.bin / "docker")
    (machine.bin / "docker.images").write_text(f"{tag} {IMAGE}\n")
    return machine.bin / "docker"


def _runs_of_the_runtime(machine) -> list[list[str]]:
    held = machine.bin / "docker.calls"
    calls = [call.split("\037")[:-1] for call in held.read_text().split("\036") if call] if held.exists() else []
    return [argv for argv in calls if argv[:1] == ["run"]]


def _an_image_project(machine, checks, readable=()):
    """A project added with `--containment image`, its `[image]` table naming a recipe Routemark ships (the fake
    runtime has its tag), its checks and its `readable` list as given."""
    from routemark import image

    recipe = image.recipes()[0]
    machine.install_fake_harness()
    _the_runtime(machine, image.tag_of(recipe))
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo, env=_env(machine), containment="image")
    assert added.returncode == 0, added.stdout + added.stderr
    path = repo / "routemark.toml"
    text = path.read_text()
    assert 'recipe = ""' in text and "commands = []" in text and "data_policy = " in text, text
    text = (text.replace('recipe = ""', f'recipe = "{recipe}"')
            .replace("commands = []", f"commands = {json.dumps(list(checks))}"))
    if readable:
        text = text.replace("data_policy = ", f"readable = {json.dumps([str(one) for one in readable])}\ndata_policy = ")
    path.write_text(text)
    return repo


def _an_image_run(machine, checks, hidden, readable=()):
    """A delegated run on an image project (`_an_image_project`), launched in a container of that image."""
    repo = _an_image_project(machine, checks, readable)
    done, account = routemark.delegate(machine, repo, env=_env(machine),
                                       hidden=routemark.hidden_acceptance(machine, hidden))
    assert done.returncode == 0 and account, done.stdout + done.stderr
    kept = routemark.run_record(machine, account["run"])
    assert kept.get("containment") == "image" and (kept.get("image") or {}).get("id") == IMAGE, \
        f"a witness: the run was not launched in a container of the image: {kept.get('containment')}"
    return repo, account


def _judged(machine, account):
    """`judge` on the run, and the runtime's `run` calls it made: none but its checks' containers."""
    before = len(_runs_of_the_runtime(machine))
    done, found = routemark.judge(machine, account["run"], env=_env(machine))
    assert done.returncode == 0, done.stdout + done.stderr
    return found, _runs_of_the_runtime(machine)[before:]


def _in_home(check) -> list[str]:
    return [line[len("IN HOME: "):] for line in check["output"].splitlines() if line.startswith("IN HOME: ")]


# --- a check runs in a container of the image, and not on the machine --------------------------------


def test_safe_1_each_check_of_an_image_run_runs_in_a_container_of_its_image_and_not_on_the_machine(machine):
    repo, account = _an_image_run(machine, [PLANT], [PLANT])
    # The run was launched in the image, so it is judged in one whatever its project's file says now: the record's
    # containment is read, as it is for a run a floor raised (TEAM-5). The file is made to say open here so that
    # only the record can say image.
    path = repo / "routemark.toml"
    path.write_text(path.read_text().replace('containment = "image"', 'containment = "open"'))
    found, started = _judged(machine, account)
    ran = found["checks"] + found["hidden_checks"]
    assert [check["exit_code"] for check in ran] == [0, 0], ran
    assert len(started) == 2 and all(IMAGE in argv for argv in started), \
        f"a check of an image run did not run in a container of its image: {started}"
    homes = {line.partition("=")[2] for check in ran for line in check["output"].splitlines()
             if line.startswith("HOME=")}
    assert str(machine.user_home) not in homes and not (machine.user_home / "marker.txt").exists(), \
        f"a check of an image run did not run in a container of its image: it ran in the user's home ({homes})"


def test_safe_1_merges_catch_up_runs_the_combined_trees_checks_in_a_container_of_the_image(machine):
    repo, account = _an_image_run(machine, [PLANT], [LOOK])
    found, _ = _judged(machine, account)
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"], env=_env(machine))
    assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    judged_in = len(_runs_of_the_runtime(machine))
    (repo / "landed.txt").write_text("the user's own work\n")
    for step in (["add", "landed.txt"], ["commit", "-q", "-m", "The user landed work meanwhile"]):
        subprocess.run(["git", *step], cwd=repo, env=machine.env(), check=True, capture_output=True)
    done, _ = routemark.merge(machine, account["run"], env=_env(machine))
    assert done.returncode == 0, done.stdout + done.stderr
    caught = routemark.caught_up(machine, account["run"])
    assert [check["exit_code"] for check in caught["checks"] + caught["hidden_checks"]] == [0, 0], caught
    started = _runs_of_the_runtime(machine)[judged_in:]
    assert len(started) == 2 and all(IMAGE in argv for argv in started), \
        f"the combined tree's checks did not run in a container of the image: {started}"
    assert not (machine.user_home / "marker.txt").exists(), \
        "the combined tree's checks did not run in a container of the image: one wrote in the user's home"


# --- a check writes nowhere on the machine but the export ---------------------------------------------


def _holding_the_marker(where: Path) -> list[Path]:
    found = []
    for top, _dirs, files in os.walk(where):
        for name in files:
            path = Path(top) / name
            try:
                if MARKER in path.read_text(errors="replace"):
                    found.append(path)
            except OSError:
                pass
    return found


def test_safe_1_a_check_in_a_container_writes_nothing_on_the_machine_but_the_export(machine):
    _, account = _an_image_run(machine, [PLANT], [PLANT])
    found, _ = _judged(machine, account)
    assert [check["exit_code"] for check in found["checks"] + found["hidden_checks"]] == [0, 0], found
    export = Path(found["export"])
    assert (export / "in-the-export.txt").read_text().strip() == MARKER, "a check did not run on the export"
    outside = [path for path in _holding_the_marker(machine.tmp) if export not in path.parents]
    assert outside == [], f"a check in a container wrote on the machine outside the export: {outside}"


# --- the hidden check's home is fresh per check (JUDGE-2) ---------------------------------------------


def test_judge_2_a_hidden_check_of_an_image_run_starts_in_a_fresh_home_of_its_own(machine):
    _, account = _an_image_run(machine, [PLANT], [LOOK, PLANT, LOOK + "; true"])
    found, _ = _judged(machine, account)
    (planted,), (first, between, second) = found["checks"], found["hidden_checks"]
    assert all(check["exit_code"] == 0 for check in (planted, first, between, second)), found
    for looked in (first, second):
        assert _in_home(looked) == [], \
            f"a hidden check's home in a container held what an earlier check left: {_in_home(looked)}"


# --- a check's container gets the same masks (the founder's "A: same masks" of 2026-11-15) ---------------------
#
# His words: "in a check's container, every place the delegate's container had masked or covered with a copy reads as
# empty (a check is given nothing of a harness's, his 6 A of 2026-10-30)". A check runs code the delegate wrote, and a
# `readable` folder that holds the harness's settings would otherwise carry the user's own files into it. Every value
# here is a stand-in made in the test.


def _the_settings_beside_a_key(machine) -> tuple[Path, dict[str, Path]]:
    """The harness's settings folder as a user may keep it: settings naming a key file beside them, a backup of the
    settings, and the background service's file; and each of those files by what it is."""
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True)
    stand_in = "sk-" + "5a" * 24
    (settings / "ollama-cloud.key").write_text(stand_in + "\n")
    (settings / "opencode.json").write_text(json.dumps({"model": "ollama-cloud/glm-5.3", "provider": {
        "ollama-cloud": {"options": {"apiKey": "{file:~/.config/opencode/ollama-cloud.key}"}},
        "kimi": {"options": {"apiKey": stand_in}}}}))
    (settings / "opencode.json.bak-20261101").write_bytes((settings / "opencode.json").read_bytes())
    (settings / "service.json").write_text(json.dumps({"token": stand_in}))
    return settings, {name: settings / file for name, file in (
        ("the settings", "opencode.json"), ("a backup", "opencode.json.bak-20261101"),
        ("a key file", "ollama-cloud.key"), ("the service file", "service.json"))}


def _a_plain_folder(machine) -> Path:
    tools = machine.tmp / "tools"
    tools.mkdir(exist_ok=True)
    (tools / "a-tool.txt").write_text("a tool of the user's\n")
    return tools


def _what_each_check_was_given(machine, started) -> list[list[tuple[str, str, str]]]:
    """Each check container's mounts (`SRC DST MODE`) as the fake runtime kept them, `docker.d/NAME.mounts`."""
    given = []
    for argv in started:
        name = argv[argv.index("--name") + 1]
        held = machine.bin / "docker.d" / f"{name}.mounts"
        given.append([tuple(line.split(" ")) for line in held.read_text().splitlines()])
    return given


def _each_check_reads_as_empty(machine, started, places, readable) -> None:
    given = _what_each_check_was_given(machine, started)
    assert given, "a witness: no check's container was started"
    for mounts in given:
        for folder in readable:
            assert (str(folder), str(folder), "ro") in mounts, (
                f"a witness: the readable folder {folder} did not go into a check's container: {mounts}")
        for what, place in places.items():
            at = [mount for mount in mounts if mount[1] == str(place)]
            assert at == [("/dev/null", str(place), "ro")], (
                f"a check's container can read {what} at {place}, which the delegate's had masked or copied: {at}")


def test_safe_1_a_checks_container_reads_as_empty_what_the_delegates_had_masked_or_copied(machine):
    settings, places = _the_settings_beside_a_key(machine)
    tools = _a_plain_folder(machine)
    _, account = _an_image_run(machine, ["true"], ["true"], readable=[settings, tools])
    found, started = _judged(machine, account)
    assert [check["exit_code"] for check in found["checks"] + found["hidden_checks"]] == [0, 0], found
    _each_check_reads_as_empty(machine, started, places, [settings, tools])
    for mounts in _what_each_check_was_given(machine, started):
        assert not [mount for mount in mounts if mount[1].startswith(str(tools) + "/")], (
            f"another readable folder was not left as it is in a check's container: {mounts}")


def test_safe_1_a_settings_file_listed_as_readable_has_one_mount_in_a_checks_container_the_empty_one(machine):
    settings, places = _the_settings_beside_a_key(machine)
    tools = _a_plain_folder(machine)
    listed = places["the settings"]
    _, account = _an_image_run(machine, ["true"], ["true"], readable=[listed, tools])
    found, started = _judged(machine, account)
    assert [check["exit_code"] for check in found["checks"] + found["hidden_checks"]] == [0, 0], found
    _each_check_reads_as_empty(machine, started, {"the settings": listed}, [tools])


def test_safe_1_merges_catch_up_checks_read_as_empty_what_the_delegates_container_had_masked(machine):
    settings, places = _the_settings_beside_a_key(machine)
    tools = _a_plain_folder(machine)
    repo, account = _an_image_run(machine, ["true"], ["true"], readable=[settings, tools])
    found, _ = _judged(machine, account)
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"], env=_env(machine))
    assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    judged_in = len(_runs_of_the_runtime(machine))
    (repo / "landed.txt").write_text("the user's own work\n")
    for step in (["add", "landed.txt"], ["commit", "-q", "-m", "The user landed work meanwhile"]):
        subprocess.run(["git", *step], cwd=repo, env=machine.env(), check=True, capture_output=True)
    done, _ = routemark.merge(machine, account["run"], env=_env(machine))
    assert done.returncode == 0, done.stdout + done.stderr
    started = _runs_of_the_runtime(machine)[judged_in:]
    assert len(started) == 2, f"a witness: the combined tree's checks did not run in containers: {started}"
    _each_check_reads_as_empty(machine, started, places, [settings, tools])
