"""ROU-200, track I: the image containment's own module, `routemark.image`, against the fake runtime.

The runtime discovered like a harness (3 A of 2026-10-29), the image named (1 A), the container's arguments as the
experiment's rig had them (5 A of 2026-10-30), the self-check inside a throwaway container (4 A; 3 A of
2026-10-30), SAFE-3's stop with the exact step (6 A), and the words. The fake runtime, `tests/fakes/bin/docker`,
does what the real one showed on this Mac (RESULTS.md, fact 11); a test that needs the REAL runtime is at the end
and skips where none answers. What a whole image delegation does is `tests/test_image_delegate.py`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from routemark import credentials, image, project, sandbox
from routemark.errors import Problem, Refusal
from test_discover import machine  # noqa: F401  (fixture)

FAKES = Path(__file__).resolve().parent / "fakes" / "bin"
AN_ID = "sha256:" + "5e" * 32
A_LEADS = "registry.example/team/dev@sha256:" + "cd" * 32


def install_the_runtime(machine, images=(("routemark-recipe/python-node:test", AN_ID),), **settings) -> Path:
    shutil.copy2(FAKES / "docker", machine / "bin" / "docker")
    (machine / "bin" / "docker.images").write_text("".join(f"{ref} {identity}\n" for ref, identity in images))
    (machine / "bin" / "docker.conf").write_text("".join(f"{name}={value}\n" for name, value in settings.items()))
    return machine / "bin" / "docker"


def calls(machine) -> list[list[str]]:
    held = machine / "bin" / "docker.calls"
    if not held.exists():
        return []
    return [call.split("\037")[:-1] for call in held.read_text().split("\036") if call]


def a_project(machine, table=None, root=None):
    root = root or machine / "repo"
    root.mkdir(exist_ok=True)
    return project.Project(root=root, containment="image", data_policy="unrestricted", checks=(), image=table)


@pytest.fixture
def recipes(tmp_path, monkeypatch):
    shipped = tmp_path / "recipes"
    (shipped / "python-node").mkdir(parents=True)
    (shipped / "python-node" / "Dockerfile").write_text("FROM node:22.23.4-trixie-slim\n")
    monkeypatch.setattr(image, "RECIPES", shipped)
    return shipped


# --- the runtime, discovered (3 A) ----------------------------------------------------------------------------


def test_no_runtime_on_the_path_is_none_and_said(machine):
    assert image.runtime() is None
    assert "No container runtime answers `docker`" in image.runtime_said(None)


def test_the_runtime_is_found_with_its_servers_version_number_and_platform(machine):
    docker = install_the_runtime(machine, version="29.7.2")
    assert image.runtime() == {"command": str(docker), "version": "29.7.2", "platform": "linux/arm64"}
    said = image.runtime_said(image.runtime())
    assert said == f"docker 29.7.2 at {docker} (linux/arm64): an image project can run here."


def test_a_runtime_whose_server_does_not_answer_has_no_version_and_is_said_not_started(machine):
    install_the_runtime(machine, server="down")
    found = image.runtime()
    assert found["version"] is None and found["platform"] is None
    assert "installed and not started" in image.runtime_said(found)


@pytest.mark.parametrize("printed", ["a-host-name.local linux/arm64", "29.7.2 /etc/passwd",
                                     "sk-" + "a1B2c3D4e5F6g7H8" * 2 + " linux/arm64"])
def test_what_the_runtime_prints_is_read_to_a_number_and_a_platform_and_nothing_else(machine, printed):
    install_the_runtime(machine)
    docker = machine / "bin" / "docker"
    docker.write_text(f"#!/bin/sh\necho '{printed}'\n")
    found = image.runtime()
    for part in printed.split():
        if part not in ("linux/arm64", "29.7.2"):  # a number and a platform are what is read
            assert part not in str(found), found


def test_a_runtime_under_a_key_shaped_folder_is_run_by_its_real_path_and_printed_with_the_folder_removed(
        machine, recipes, monkeypatch):
    """Codex I, finding 3: the command is stored as it is and run; only where it is PRINTED is it redacted."""
    keyed = machine / ("sk-" + "a1B2c3D4e5F6g7H8" * 2)
    keyed.mkdir()
    shutil.copy2(FAKES / "docker", keyed / "docker")
    (keyed / "docker.images").write_text(f"{A_LEADS} {AN_ID}\n")
    monkeypatch.setenv("PATH", f"{keyed}:{os.environ['PATH']}")
    found = image.runtime()
    assert found["command"] == str(keyed / "docker"), found
    assert image.resolve(a_project(machine, {"name": A_LEADS}))["id"] == AN_ID
    said = image.runtime_said(found)
    assert "[removed]" in said and keyed.name not in said, said


def test_discover_reports_the_runtime_as_it_reports_a_harness(machine, capsys):
    from routemark import cli, discover

    assert discover.runtime() is None
    docker = install_the_runtime(machine)
    assert discover.runtime() == {"command": str(docker), "version": "29.7.2", "platform": "linux/arm64"}
    assert "runtime" not in discover.report(), "--json's structure moved (tests/test_pw_p_discover.py)"
    assert cli.main(["discover"]) == 0
    assert f"docker 29.7.2 at {docker} (linux/arm64): an image project can run here." in capsys.readouterr().out


# --- the image, named (1 A) -----------------------------------------------------------------------------------


def test_a_shipped_recipe_names_an_image_tagged_by_its_name_and_its_own_digest(machine, recipes):
    named = image.the_image_named(a_project(machine, {"recipe": "python-node"}))
    assert named["recipe"] == "python-node"
    assert named["reference"].startswith("routemark-recipe/python-node:") and len(named["reference"].split(":")[1]) == 12
    (recipes / "python-node" / "Dockerfile").write_text("FROM node:22.23.5-trixie-slim\n")
    assert image.the_image_named(a_project(machine, {"recipe": "python-node"}))["reference"] != named["reference"], \
        "a changed recipe kept the old image's tag"


def test_a_lead_names_an_image_by_name_and_digest_and_a_floor_names_it_over_the_projects(machine, recipes):
    assert image.the_image_named(a_project(machine, {"name": A_LEADS})) == {"name": A_LEADS, "reference": A_LEADS}
    floor = {"floor": "image", "image": A_LEADS}
    assert image.the_image_named(a_project(machine, {"recipe": "python-node"}), floor)["reference"] == A_LEADS


@pytest.mark.parametrize("table", [None, {}, {"recipe": ""}])
def test_nothing_named_is_none(machine, recipes, table):
    assert image.the_image_named(a_project(machine, table)) is None


A_SHORT_ID = "5e" * 6
LOCAL_FORMS = ["my-dev", "my-dev:2026-10-31", "registry.example:5000/team/dev:v2", AN_ID, A_SHORT_ID]


@pytest.mark.parametrize("name", LOCAL_FORMS)
def test_a_local_tag_or_an_image_id_names_an_image_too(machine, recipes, name):
    """The founder's 7 A of 2026-10-31: `name` may be a registry digest, a local tag or an image id."""
    named = image.the_image_named(a_project(machine, {"name": name}))
    assert named["name"] == name and named["reference"] == name, named


@pytest.mark.parametrize("name", LOCAL_FORMS)
def test_every_form_is_resolved_to_the_id_on_the_runtime_and_the_id_is_what_is_started(machine, recipes, name):
    docker = install_the_runtime(machine, images=(("my-dev", AN_ID), ("my-dev:2026-10-31", AN_ID),
                                                  ("registry.example:5000/team/dev:v2", AN_ID)))
    resolved = image.resolve(a_project(machine, {"name": name}))
    assert resolved == {"runtime": {"command": str(docker), "version": "29.7.2"}, "reference": name, "id": AN_ID}
    assert ["image", "inspect", "--format", "{{.Id}}", name] in calls(machine)


@pytest.mark.parametrize("name", ["my-dev:2026-10-31", A_SHORT_ID])
def test_a_local_tag_or_id_not_on_the_runtime_is_safe_3_naming_it_with_no_build_or_pull_command(machine, recipes,
                                                                                                name):
    install_the_runtime(machine, images=())
    with pytest.raises(Refusal) as raised:
        image.resolve(a_project(machine, {"name": name}))
    assert raised.value.requirement == "SAFE-3"
    assert f"from the image {name}, and that image is not on this machine's runtime." in raised.value.message
    said = raised.value.next_action
    assert name in said and "yours to build" in said, said
    assert "docker build" not in said and "docker pull" not in said and "<" not in said, said


@pytest.mark.parametrize("table", [{"recipe": "no-such-recipe"}, {"name": "--privileged"}, {"name": "-v"},
                                   {"name": "Team/Dev"}, {"name": "a name with spaces"}, {"name": "a" * 300},
                                   {"name": "dev@sha256:abc"}, {"recipe": 3}, "python-node"])
def test_a_table_that_names_an_image_wrongly_is_a_problem_with_the_fix(machine, recipes, table):
    with pytest.raises(Problem) as raised:
        image.the_image_named(a_project(machine, table))
    assert 'recipe = "RECIPE"' in raised.value.next_action and "python-node" in raised.value.next_action


# --- SAFE-3: the stop with the user's exact step (6 A) --------------------------------------------------------


def test_no_runtime_is_safe_3_with_the_install_step(machine, recipes):
    with pytest.raises(Refusal) as raised:
        image.resolve(a_project(machine, {"recipe": "python-node"}))
    assert raised.value.requirement == "SAFE-3"
    assert "Install Docker Desktop, colima or OrbStack and start it" in raised.value.next_action
    assert "does not run the delegate under another fence" in raised.value.message


def test_a_runtime_not_started_is_safe_3_with_the_start_step(machine, recipes):
    install_the_runtime(machine, server="down")
    with pytest.raises(Refusal) as raised:
        image.resolve(a_project(machine, {"recipe": "python-node"}))
    assert raised.value.requirement == "SAFE-3" and "colima start" in raised.value.next_action


def test_a_recipes_image_not_built_is_safe_3_with_the_build_command_filled_in(machine, recipes):
    install_the_runtime(machine, images=())
    with pytest.raises(Refusal) as raised:
        image.resolve(a_project(machine, {"recipe": "python-node"}))
    tag = image.tag_of("python-node")
    recipe = recipes / "python-node" / "Dockerfile"
    assert raised.value.requirement == "SAFE-3"
    assert f"`docker build -t {tag} {recipe.parent}`" in raised.value.next_action  # the recipes' READMEs' form
    assert "<" not in raised.value.next_action


def test_a_leads_image_not_pulled_is_safe_3_with_the_pull_command_and_under_a_floor_who_set_it(machine, recipes):
    install_the_runtime(machine, images=())
    with pytest.raises(Refusal) as raised:
        image.resolve(a_project(machine, None), {"floor": "image", "image": A_LEADS},
                      because="Northwind requires it (set by Sam, 17 October).")
    assert f"`docker pull {A_LEADS}`" in raised.value.next_action
    assert "set by Sam, 17 October" in raised.value.message


def test_no_image_named_is_safe_3_with_the_table_to_add(machine, recipes):
    install_the_runtime(machine)
    with pytest.raises(Refusal) as raised:
        image.resolve(a_project(machine, None))
    assert raised.value.requirement == "SAFE-3" and 'recipe = "RECIPE"' in raised.value.next_action


def test_the_image_present_is_resolved_with_its_id_and_the_runtime(machine, recipes):
    tag = image.tag_of("python-node")
    docker = install_the_runtime(machine, images=((tag, AN_ID),))
    resolved = image.resolve(a_project(machine, {"recipe": "python-node"}))
    assert resolved == {"runtime": {"command": str(docker), "version": "29.7.2"}, "reference": tag, "id": AN_ID,
                        "recipe": "python-node"}


def test_the_stops_are_built_at_the_sandboxs_own_sites_and_no_new_one():
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(image))
    built = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and getattr(node.func, "id", getattr(node.func, "attr", None)) == "Refusal"]
    assert built == [], "image.py builds a Refusal of its own: a new refusal site"


# --- the container's arguments (5 A; the rig's `container_args`) ----------------------------------------------


def a_fence(machine, **changes) -> image.Image:
    box = machine / "state" / "work" / "20261031T000000-abcdef.box"
    (box / "copy").mkdir(parents=True, exist_ok=True)
    (box / "home").mkdir(exist_ok=True)
    settings = machine / ".config" / "opencode"
    settings.mkdir(parents=True, exist_ok=True)
    (settings / "service.json").write_text("a marker standing for the service's file\n")  # masked: so it is there
    given = dict(name="routemark-20261031T000000-abcdef", command=str(machine / "bin" / "docker"), identity=AN_ID,
                 reference="routemark-recipe/python-node:test", copy=box / "copy", home=box / "home",
                 # The settings directory alone: the model catalogue does not go in (ROU-209, 2026-11-13).
                 settings=((str(settings), "/home/delegate/.config/opencode"),),
                 masked=("/home/delegate/.config/opencode/service.json",),
                 adds={"OPENCODE_CONFIG_DIR": "/home/delegate/.config/opencode"}, runtime_version="29.7.2")
    return image.Image(**{**given, **changes})


def test_the_container_gets_exactly_the_rigs_list_and_nothing_else(machine):
    fence = a_fence(machine)
    argv = fence.argv(["/somewhere/bin/opencode", "run", "--format", "json"], {})
    assert argv[:9] == [fence.command, "run", "-i", "--rm", "--pull", "never", "--name",
                        "routemark-20261031T000000-abcdef", "--add-host"]
    assert argv[9] == "host.docker.internal:host-gateway"
    mounts = [argv[at + 1] for at, word in enumerate(argv) if word == "-v"]
    assert mounts == [f"{fence.copy}:/work", f"{fence.home}:/home/delegate",
                      f"{fence.settings[0][0]}:/home/delegate/.config/opencode:ro",
                      "/dev/null:/home/delegate/.config/opencode/service.json:ro"]
    variables = [argv[at + 1] for at, word in enumerate(argv) if word == "-e"]
    assert "NO_PROXY=host.docker.internal,127.0.0.1,localhost" in variables
    assert "OPENCODE_CONFIG_DIR=/home/delegate/.config/opencode" in variables
    assert not [one for one in variables if one.startswith("GIT_") or "_API_KEY" in one]
    assert argv[-5:] == ["/work", AN_ID, "opencode", "run", "--format", "json"][-5:]
    assert argv[argv.index("-w") + 1] == "/work"


def test_a_readable_folder_goes_in_read_only_at_its_own_path_and_a_missing_setting_not_at_all(machine):
    tools = machine / "tools"
    tools.mkdir()
    fence = a_fence(machine, readable=(str(tools),),
                    settings=((str(machine / "no-such-settings"), "/home/delegate/.config/x"),))
    mounts = [word for at, word in enumerate(fence.argv(["opencode"], {})) if at and fence.argv(["opencode"], {})[at - 1] == "-v"]
    assert f"{tools}:{tools}:ro" in mounts
    assert not [mount for mount in mounts if "no-such-settings" in mount], "a missing source would be MADE by -v"


def test_the_pass_goes_in_by_name_never_by_value_on_the_command_line(machine):
    fence = a_fence(machine)
    argv = fence.argv(["opencode"], {"KIMI_API_KEY": "sk-rm-a-pass"}, given=["KIMI_API_KEY"])
    assert "KIMI_API_KEY" in argv and not [word for word in argv if "sk-rm-" in word]


def test_the_ask_folder_goes_in_read_write_and_the_delegate_is_told_where(machine):
    ask = machine / "state" / "work" / "20261031T000000-abcdef.box" / "ask" / "20261031T000000-abcdef"
    ask.mkdir(parents=True)
    argv = a_fence(machine).argv(["opencode"], {"ROUTEMARK_ASK_DIR": str(ask)})
    assert f"{ask}:/routemark-ask" in argv and "ROUTEMARK_ASK_DIR=/routemark-ask" in argv


def test_a_checks_container_is_given_the_export_its_readable_folders_and_the_hosts_name_and_nothing_else(machine):
    """A check's container (the founder's 6 A of 2026-10-30), from the one builder beside the delegate's: the export
    at /work read-write, each readable folder read-only at its own path, the host's name, loopback kept off a proxy,
    /work as its working directory. Nothing of a harness's, and no home of the machine's: its home is its own."""
    export, tools = machine / "export", machine / "tools"
    export.mkdir()
    tools.mkdir()
    made = image.check_arguments(export, [str(tools), str(machine / "not-there")])
    assert made == ["--add-host", image.ADD_HOST, "-v", f"{export}:{image.INSIDE_WORK}", "-v", f"{tools}:{tools}:ro",
                    "-e", f"NO_PROXY={image.NO_PROXY}", "-e", f"no_proxy={image.NO_PROXY}", "-w", image.INSIDE_WORK]


def test_the_proxys_address_is_seen_from_inside_through_the_hosts_name(machine):
    assert a_fence(machine).seen_from_inside("http://127.0.0.1:50123") == "http://host.docker.internal:50123"


def test_what_was_laid_out_is_kept_beside_the_record_and_read_back_to_its_shape(machine):
    record_dir = machine / "state" / "runs" / "20261031T000000-abcdef"
    record_dir.mkdir(parents=True)
    box = machine / "state" / "work" / "20261031T000000-abcdef.box"
    reach = {"login": [str(machine / "a-login-file")], "settings": [str(machine / ".config" / "opencode")],
             "unreadable": [str(machine / ".config" / "opencode" / "service.json")],
             "environment": {"OPENCODE_CONFIG_DIR": str(machine / ".config" / "opencode")}}
    resolved = {"runtime": {"command": str(machine / "bin" / "docker"), "version": "29.7.2"},
                "reference": "routemark-recipe/python-node:test", "id": AN_ID}
    laid = image.lay_out("20261031T000000-abcdef", record_dir, box, reach, [], resolved)
    assert "a-login-file" not in (record_dir / image.KEPT).read_text(), "the login is never mounted (2 A)"
    assert image.kept("20261031T000000-abcdef", record_dir, box) == laid
    assert laid.adds == {"OPENCODE_CONFIG_DIR": "/home/delegate/.config/opencode"}
    (record_dir / image.KEPT).write_text('{"command": "docker"}\n')
    assert image.kept("20261031T000000-abcdef", record_dir, box) is None


# --- the self-check (4 A; 3 A of 2026-10-30) ------------------------------------------------------------------


def a_copy_with_its_project_file(fence):
    (fence.copy / project.FILE).write_text('containment = "image"\n')


def test_a_check_container_that_could_not_start_is_said_with_the_runtimes_error_and_not_its_help_hint(machine):
    """The real dry run of 2026-10-31: docker's last line was its help hint; the cause is the line before, at its
    end. That line is quoted, `docker: Error response from daemon: ` dropped, its LAST 240 characters kept."""
    install_the_runtime(machine, images=(("x", AN_ID),), run_fails="mount")
    fence = a_fence(machine)
    a_copy_with_its_project_file(fence)
    record_dir = machine / "state" / "runs" / "r"
    record_dir.mkdir(parents=True)
    (said,) = image.what_does_not_hold(fence, record_dir)["failed"]
    quoted = said.split("(the runtime said: ", 1)[1].rstrip(")")
    assert "--help" not in said and "Error response from daemon" not in said, said
    assert quoted.endswith('make mountpoint "/home/delegate/.config/opencode/service.json": read-only file system: '
                           "unknown") and len(quoted) == 240, quoted


def test_the_self_check_holds_on_the_fake_runtime_and_leaves_nothing_behind(machine):
    install_the_runtime(machine, images=(("x", AN_ID),))
    fence = a_fence(machine)
    a_copy_with_its_project_file(fence)
    record_dir = machine / "state" / "runs" / "r"
    record_dir.mkdir(parents=True)
    found = image.what_does_not_hold(fence, record_dir)
    # a_fence names no harness, so neither its version nor whether the image holds it is asked
    assert found == {"unseen": None, "failed": [], "unchecked": [], "version": None, "harness": None}, found
    assert sorted(path.name for path in fence.copy.iterdir()) == [project.FILE]
    assert list(fence.home.iterdir()) == [] or all(path.is_dir() for path in fence.home.iterdir())
    assert list(record_dir.iterdir()) == []
    started = [call for call in calls(machine) if call[:1] == ["run"]]
    assert started and all("--pull" in call for call in started)


def test_the_self_check_says_the_copy_is_not_visible_when_the_runtime_does_not_share_its_folder(machine):
    install_the_runtime(machine, images=(("x", AN_ID),), unshared=str(machine / "state"))
    fence = a_fence(machine)
    a_copy_with_its_project_file(fence)
    record_dir = machine / "state" / "runs" / "r"
    record_dir.mkdir(parents=True)
    found = image.what_does_not_hold(fence, record_dir)
    assert found["unseen"] and "not visible inside the container" in found["unseen"]
    with pytest.raises(Refusal) as raised:
        image.check_it_holds(fence, record_dir)
    assert raised.value.requirement == "SAFE-3"
    assert "colima start --edit" in raised.value.next_action, raised.value.next_action


def test_a_listener_reached_from_this_machine_does_not_hold_and_is_safe_2(machine):
    if not shutil.which("python3", path="/usr/bin:/bin") and not shutil.which("node", path="/usr/bin:/bin"):
        pytest.skip("no python3 or node on /usr/bin:/bin for the fake's listener")
    install_the_runtime(machine, images=(("x", AN_ID),), listener="reachable")
    fence = a_fence(machine)
    a_copy_with_its_project_file(fence)
    record_dir = machine / "state" / "runs" / "r"
    record_dir.mkdir(parents=True)
    with pytest.raises(Refusal) as raised:
        image.check_it_holds(fence, record_dir)
    assert raised.value.requirement == "SAFE-2"
    assert "a listener inside the container was reached from this machine at 127.0.0.1" in raised.value.message


def test_the_probes_go_in_as_marker_file_and_port_properties_with_the_runs_own_mounts(machine):
    install_the_runtime(machine, images=(("x", AN_ID),))
    fence = a_fence(machine)
    a_copy_with_its_project_file(fence)
    record_dir = machine / "state" / "runs" / "r"
    record_dir.mkdir(parents=True)
    image.what_does_not_hold(fence, record_dir)
    check = next(call for call in calls(machine) if call[:1] == ["run"] and "routemark-self-check" in call)
    assert [check[at + 1] for at, word in enumerate(check) if word == "-v"] == [
        word for at, word in enumerate(fence.argv(["opencode"], {})) if fence.argv(["opencode"], {})[at - 1] == "-v"]


# --- the words (5 A) ------------------------------------------------------------------------------------------


def test_the_start_line_says_what_went_in_by_path_and_what_is_not_fenced(machine):
    fence = a_fence(machine)
    (line,) = image.what_is_said("opencode", fence, [], image.key_said(
        {"variable": "KIMI_API_KEY"}, True, "kimi-code-plan-global", "opencode"))
    assert line.startswith("Image: opencode, the one in the image (it did not say its version), runs in a container "
                           "from routemark-recipe/python-node:test (sha256:")
    assert str(fence.settings[0][0]) in line and "its service file masked" in line
    assert "The pass under KIMI_API_KEY; your key stays on this machine." in line
    assert line.endswith("The internet is open. What it does through an integration is not fenced.")
    assert credentials.redact(line) == line


def test_no_key_carried_is_said_as_none_inside_since_nothing_is_inherited():
    said = image.key_said(None, False, "ollama-cloud", "opencode")
    assert said.startswith("No exported key of yours is inside: ")  # a key in the settings goes in with them (W7)
    way = {"variable": "KIMI_API_KEY"}
    assert image.key_said(way, False, "kimi-code-plan-global", "opencode").startswith(
        "No exported key of yours is inside: exported, your KIMI_API_KEY would stay")
    assert "so no exported key of yours is inside for this run" in image.KEY_PROXY_DID_NOT_START


def test_the_mcp_servers_are_read_from_this_runs_own_logs_and_never_an_earlier_attempts(machine):
    """A continuation's private home holds eight logs of earlier attempts, which say `stitch` connected, and this
    run's own, ninth by name, which says it did not: what is said is this run's (Codex I, finding 4)."""
    import time

    home = machine / "home"
    logs = home / "log"
    logs.mkdir(parents=True)
    began = time.time()
    for number in range(1, 9):
        old = logs / f"2026-10-0{number}.log"
        old.write_text("connected stitch\n")
        os.utime(old, (began - 86400 + number, began - 86400 + number))
    (logs / "2026-10-31.log").write_text("failed stitch\n")

    def told():
        return {"directory": "log", "line": lambda one: (
            ("connected", one.split()[1], None) if one.startswith("connected ") else
            ("not_connected", one.split()[1], "failed") if one.startswith("failed ") else None)}

    assert image.mcp_servers(home, told, since=began - 1) == {
        "connected": [], "not_connected": [{"server": "stitch", "status": "failed"}]}


def test_the_facts_at_the_end_name_the_image_the_runtime_and_the_mcp_servers_by_name():
    lines = image.facts_said({"image": {"reference": "routemark-recipe/python-node:test", "id": AN_ID},
                              "runtime": {"command": "/somewhere/docker", "version": "29.7.2"},
                              "mcp_servers": {"connected": ["stitch", "motion"],
                                              "not_connected": [{"server": "stripe", "status": "needs_auth"},
                                                                {"server": "x\ny", "status": "failed"}]}})
    assert lines[0] == f"It ran in a container from routemark-recipe/python-node:test ({AN_ID}) on docker 29.7.2."
    assert "connected: stitch, motion; did not connect: stripe (needs_auth)." in lines[1]
    assert "x\ny" not in lines[1] and "x\\ny" not in lines[1]


# --- the real runtime ------------------------------------------------------------------------------------------


def _the_real_runtime() -> tuple[str | None, str | None]:
    """The real runtime and where it listens (its context's endpoint, asked with this user's own home, since the
    suite's HOME is a scratch one), or (None, None) where none answers."""
    import pwd

    found = shutil.which("docker", path="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin")
    if found is None:
        return None, None
    try:
        own = {**os.environ, "HOME": pwd.getpwuid(os.getuid()).pw_dir}
        host = subprocess.run([found, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                              capture_output=True, text=True, timeout=20, env=own).stdout.strip()
        done = subprocess.run([found, "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True,
                              timeout=20, env={**os.environ, **({"DOCKER_HOST": host} if host else {})})
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    return (found, host or None) if done.returncode == 0 else (None, None)


REAL, REAL_HOST = _the_real_runtime()
REAL_IMAGE = "node:22-trixie-slim"
needs_the_real_runtime = pytest.mark.skipif(REAL is None, reason="no container runtime answers `docker` here")


@needs_the_real_runtime
def test_on_the_real_runtime_a_copy_in_a_folder_it_does_not_share_is_not_visible_and_refused(tmp_path, monkeypatch):
    """RESULTS fact 2, on whatever runtime answers here: the per-user temporary folder is not shared with colima's
    machine, so the copy mounts EMPTY and the self-check must say so; where a runtime shares it, it holds."""
    if REAL_HOST:
        monkeypatch.setenv("DOCKER_HOST", REAL_HOST)
    real_id = subprocess.run([REAL, "image", "inspect", "--format", "{{.Id}}", REAL_IMAGE], capture_output=True,
                             text=True).stdout.strip()
    if not real_id.startswith("sha256:"):
        pytest.skip(f"{REAL_IMAGE} is not on this runtime")
    box = tmp_path / "work" / "20261031T000000-abcdef.box"
    (box / "copy").mkdir(parents=True)
    (box / "home").mkdir()
    (box / "copy" / project.FILE).write_text('containment = "image"\n')
    fence = image.Image(name="routemark-20261031T000000-abcdef-test", command=REAL, identity=real_id,
                        reference=REAL_IMAGE, copy=box / "copy", home=box / "home")
    record_dir = tmp_path / "runs" / "r"
    record_dir.mkdir(parents=True)
    found = image.what_does_not_hold(fence, record_dir)
    if found["unseen"] is None:
        assert found["failed"] == [], found  # this runtime shares the temporary folder: then everything holds
    else:
        assert "not visible inside the container" in found["unseen"]
    assert list(record_dir.iterdir()) == []


_READ_INSIDE = r"""
for path; do printf 'SIZE %s\n' "$(wc -c < "$path" | tr -d ' ')"; printf 'BODY %s\n' "$(od -An -v -tx1 "$path" | tr -d ' \n')"; done
"""


@needs_the_real_runtime
def test_on_the_real_runtime_the_settings_read_inside_hold_no_typed_value_and_a_backup_reads_as_empty(monkeypatch):
    """ROU-213 on whatever runtime answers here: a container started with the arguments `image.lay_out` gives an image
    run, from inside which the settings file is read and does not hold a stand-in value, and a backup beside it, which
    does, reads as empty. Its files are under this user's own home, which colima shares (a rig under the per-user
    temporary folder is an empty folder inside colima, with no error); each file's size inside is read first."""
    import dataclasses
    import json
    import pwd
    import secrets
    import tempfile

    from routemark.harnesses import opencode

    if REAL_HOST:
        monkeypatch.setenv("DOCKER_HOST", REAL_HOST)
    real_id = subprocess.run([REAL, "image", "inspect", "--format", "{{.Id}}", REAL_IMAGE], capture_output=True,
                             text=True).stdout.strip()
    if not real_id.startswith("sha256:"):
        pytest.skip(f"{REAL_IMAGE} is not on this runtime")
    rig = Path(tempfile.mkdtemp(prefix=".routemark-test-rou213-", dir=pwd.getpwuid(os.getuid()).pw_dir))
    try:
        settings = rig / "settings"
        settings.mkdir()
        stand_in = "sk-" + secrets.token_hex(24)
        typed = json.dumps({"model": "a/b", "provider": {"x": {"options": {"apiKey": stand_in}}}})
        (settings / "opencode.json").write_text(typed)
        (settings / "opencode.json.bak-test").write_text(typed)
        run_id = "20261115T000000-abcdef"
        box = rig / "work" / f"{run_id}.box"
        (box / "copy").mkdir(parents=True)
        (box / "home").mkdir()
        record_dir = rig / "runs" / run_id
        record_dir.mkdir(parents=True)
        reach = {"login": [], "settings": [str(settings)], "links": {}, "unreadable": [], "environment": {},
                 "settings_files": [str(settings / "opencode.json")],
                 "read_at_the_top": {str(settings): ["opencode.json"]}}
        fence = image.lay_out(run_id, record_dir, box, reach, [], {
            "runtime": {"command": REAL, "version": None}, "reference": REAL_IMAGE, "id": real_id},
            keys_named=opencode.keys_named, without_typed=opencode.settings_without_typed_values)
        fence = dataclasses.replace(fence, name=f"routemark-{run_id}-rou213-{secrets.token_hex(3)}")
        inside = image.inside_path(settings)
        argv = fence.argv(["/bin/sh", "-c", _READ_INSIDE, "read-inside", f"{inside}/opencode.json",
                           f"{inside}/opencode.json.bak-test"], {})
        done = subprocess.run(argv, env=fence.environment(os.environ), stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=120)
        assert done.returncode == 0, done.stderr
        said = [line.split(" ", 1) for line in done.stdout.splitlines() if line.startswith(("SIZE ", "BODY "))]
        (_, settings_size), (_, settings_body), (_, backup_size), (_, backup_body) = said
        assert int(settings_size) > 0, f"a witness: the settings file read inside is empty: {done.stdout}"
        held = bytes.fromhex(settings_body).decode()
        assert stand_in not in held, "the stand-in value written in the settings is readable inside"
        assert json.loads(held) == {"model": "a/b", "provider": {"x": {"options": {}}}}, held
        assert int(backup_size) == 0 and backup_body == "", f"the backup read inside is not empty: {done.stdout}"
    finally:
        shutil.rmtree(rig, ignore_errors=True)
