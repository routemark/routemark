"""ROU-200, track I: a delegation on an image project, in-process, against the fake harness and the fake runtime.

`delegate` handles `image` as a third case beside `sandboxed`, never by changing what `sandboxed` does: the runtime
and the image found before anything is kept (SAFE-3, 6 A of 2026-10-29), the box laid out and the copy made, the
self-check in a throwaway container before the run is announced (SAFE-2, 4 A; 3 A of 2026-10-30), the harness
started in a container of the image with the rig's list and nothing else (5 A of 2026-10-30), the one line of
what went in, the record's facts (item 9) and the facts at the end (item 7). The guarantees, through the command
line, are `tests/guarantees/test_safe_1_image_guarantees.py`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import delegate, image, progress, project, proxy
from routemark.errors import Refusal
from routemark.harnesses import opencode
from test_delegate import contract, go, record_of  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_image_containment import AN_ID, A_LEADS, calls, install_the_runtime
from test_launcher import agent, short  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)

SECRET = "sk-" + "Zq9Xw8Vu7Ts6Rq5P" * 2  # built here, so no literal sits in the repository


def an_image_project(repo, name=A_LEADS):
    project.create(repo, containment="image")
    path = repo / project.FILE
    path.write_text(path.read_text().replace('recipe = ""', f'name = "{name}"'))


@pytest.fixture
def imaged(machine, repo):
    install(machine)
    install_the_runtime(machine, images=((A_LEADS, AN_ID),))
    an_image_project(repo)
    return machine, repo


def box_of(machine, run_id) -> Path:
    return machine / "state" / "work" / f"{run_id}.box"


def the_delegates_call(machine, run_id) -> list[str]:
    (found,) = [call for call in calls(machine)
                if call[:1] == ["run"] and image.container_name(run_id) in call and "-i" in call]
    return found


def inside_env(machine, run_id) -> str:
    return (machine / "bin" / "docker.d" / f"{image.container_name(run_id)}.env").read_text()


# --- the run ---------------------------------------------------------------------------------------------------


def test_an_image_projects_delegate_runs_in_a_container_of_the_image_and_its_work_is_in_the_copy(imaged):
    machine, _ = imaged
    account, said = go(imaged)
    box = box_of(machine, account["run"]).resolve()
    assert account["exit_code"] == 0, account
    assert account["containment"] == "image"
    assert account["image"] == {"reference": A_LEADS, "id": AN_ID}
    assert account["runtime"] == {"command": str(machine / "bin" / "docker"), "version": "29.7.2"}
    assert account["copy"] == str(box / "copy") and (box / "copy" / "delegate-output.txt").is_file()
    called = the_delegates_call(machine, account["run"])
    assert called[called.index(AN_ID) + 1] == "opencode", called
    assert f"{box / 'copy'}:/work" in called


def test_the_start_line_says_what_went_in_and_the_sandbox_is_never_named(imaged):
    _, said = go(imaged)
    (line,) = [one for one in said if one.startswith("Image: ")]
    # The fake harness inside answers `--version` as this machine's does, 999.0.0 (ROU-209).
    assert line.startswith(f"Image: opencode 999.0.0, the one in the image, runs in a container from {A_LEADS}")
    assert line.endswith("What it does through an integration is not fenced.")
    assert not [one for one in said if one.startswith("Sandboxed:")], said


def test_nothing_of_this_machines_environment_enters_the_container(imaged, monkeypatch):
    machine, _ = imaged
    monkeypatch.setenv("FAKEPROVIDER_API_KEY", SECRET)
    monkeypatch.setenv("GIT_DIR", str(machine / "elsewhere"))
    account, _ = go(imaged)
    given = inside_env(machine, account["run"])
    assert SECRET not in given and "GIT_" not in given and "FAKEPROVIDER_API_KEY" not in given, given
    assert "HOME=/home/delegate" in given and "NO_PROXY=host.docker.internal,127.0.0.1,localhost" in given


def test_the_delegate_is_told_it_works_in_a_container_and_not_in_a_sandbox():
    told = delegate.prompt({"task": "Write a greeting.", "scope": [], "acceptance": [], "allowed": ""}, "image")
    assert delegate.IMAGE_TOLD in told and delegate.SANDBOXED not in told


def test_the_self_checks_container_is_given_what_the_runs_container_is_given_the_ask_folder_too(imaged):
    """SAFE-2's "the fence checked is the one the run will use", literally (the founder's 3 A of 2026-10-31): the
    throwaway container the self-check starts has the same arguments as the run's, the ask folder among them,
    apart from how each is started and its command."""
    machine, _ = imaged
    account, _ = go(imaged)
    run = the_delegates_call(machine, account["run"])
    checked = [call for call in calls(machine) if call[:1] == ["run"] and any(
        part.startswith(f"{image.container_name(account['run'])}-check-") for part in call)]
    assert len(checked) == 1, checked

    def between(call):  # the arguments after the container's name, up to the image
        return call[call.index("--name") + 2:call.index(AN_ID)]

    assert f"{box_of(machine, account['run']).resolve()}/ask/{account['run']}:{image.INSIDE_ASK}" in between(run)
    assert between(checked[0]) == between(run), (between(checked[0]), between(run))


def test_the_records_facts_are_said_at_the_end(imaged):
    account, said = go(imaged)
    assert f"It ran in a container from {A_LEADS} ({AN_ID}) on docker 29.7.2." in progress.evidence_said(
        {**record_of(imaged[0], account["run"]), "did_work": True})


def test_the_mcp_servers_the_harness_logged_are_on_the_record_by_name(imaged):
    machine, _ = imaged
    with open(machine / "bin" / "fake.conf", "a") as conf:
        conf.write("mcp=stitch:16 stripe:needs_auth\n")
    account, _ = go(imaged)
    assert account["mcp_servers"] == {"connected": ["stitch"],
                                      "not_connected": [{"server": "stripe", "status": "needs_auth"}]}


# --- what stops it, and leaves nothing --------------------------------------------------------------------------


def test_with_no_runtime_it_is_safe_3_before_anything_is_kept(machine, repo):
    install(machine)
    an_image_project(repo)
    with pytest.raises(Refusal) as raised:
        go((machine, repo))
    assert raised.value.requirement == "SAFE-3"
    assert not (machine / "state" / "runs").exists() or not list((machine / "state" / "runs").iterdir())


def test_a_copy_the_runtime_does_not_share_is_refused_before_the_harness_starts_and_nothing_is_left(machine, repo):
    install(machine)
    install_the_runtime(machine, images=((A_LEADS, AN_ID),), unshared=str(machine / "state"))
    an_image_project(repo)
    with pytest.raises(Refusal) as raised:
        go((machine, repo))
    assert raised.value.requirement == "SAFE-3"
    assert "not visible inside the container" in raised.value.message
    assert not [call for call in calls(machine) if call[:1] == ["run"] and "-i" in call], "the harness was started"
    runs = machine / "state" / "runs"
    assert not runs.exists() or not list(runs.iterdir()), "the attempt that never began left its record"
    work = machine / "state" / "work"
    assert not work.exists() or not [path for path in work.iterdir() if path.name.endswith(".box")]


def test_an_open_project_never_reaches_the_image_module(machine, repo, monkeypatch):
    def never(*_args, **_kwargs):
        raise AssertionError("an open project reached the image module")

    for name in ("resolve", "lay_out", "check_it_holds", "runtime"):
        monkeypatch.setattr(image, name, never)
    install(machine)
    project.create(repo)
    account, _ = go((machine, repo))
    assert account["exit_code"] == 0 and "image" not in account and account["containment"] == "open"


def test_stop_says_the_container_was_stopped_by_its_name_on_an_image_run():
    from routemark import stop

    stopped = {"interrupted": {"container": {"name": "routemark-20261031T000000-abcdef", "stopped": True,
                                             "killed": False}}}
    assert stop.the_harness_stopped_said(stopped) == (
        "The harness was stopped with it, and its container, routemark-20261031T000000-abcdef, by its name")
    assert stop.the_harness_stopped_said({"interrupted": {}}) == "The harness was stopped with it"


# --- the key (SETUP-2 through the container: 5 A of 2026-10-30, 4 A) ------------------------------------------


A_WAY = {"variable": "FAKEPROVIDER_API_KEY", "upstream": "https://api.fake.example", "header": "Authorization",
         "prefix": "Bearer ", "path": "/v1", "file": ".config/fake/models.json", "taken_first": ["FAKE_FIRST_KEY"],
         "text": lambda address: json.dumps({"baseURL": address})}


def test_a_key_the_proxy_carries_stays_on_this_machine_and_the_container_has_the_pass_by_name(imaged, monkeypatch):
    machine, _ = imaged
    monkeypatch.setattr(opencode, "through_the_proxy", lambda provider: A_WAY, raising=False)
    monkeypatch.setenv("FAKEPROVIDER_API_KEY", SECRET)
    monkeypatch.setenv("FAKE_FIRST_KEY", "a-variable-the-harness-takes-first")  # nothing is inherited inside
    account, said = go(imaged)
    given = inside_env(machine, account["run"])
    assert SECRET not in given and "a-variable-the-harness-takes-first" not in given
    (passed,) = [line for line in given.splitlines() if line.startswith("FAKEPROVIDER_API_KEY=")]
    assert passed.split("=", 1)[1].startswith(proxy.PASS_PREFIX if hasattr(proxy, "PASS_PREFIX") else "sk-rm-")
    assert SECRET not in json.dumps(the_delegates_call(machine, account["run"]))
    models = box_of(machine, account["run"]) / "home" / ".config" / "fake" / "models.json"
    assert json.loads(models.read_text())["baseURL"].startswith("http://host.docker.internal:")
    assert [one for one in said if one.startswith("Image: ")][0].count(
        "The pass under FAKEPROVIDER_API_KEY; your key stays on this machine.") == 1


@pytest.mark.parametrize("inside, recorded", [("2.2.0", "2.2.0"), ("none", None)])
def test_the_version_recorded_on_an_image_run_is_the_harnesss_inside_the_image(imaged, inside, recorded):
    """The founder's 5 A of 2026-10-31: the self-check's throwaway container asks the harness inside for its
    version, read as a number, and that is the run's `version`, not the Mac's harness's (999.0.0 here); where the
    harness inside does not answer, None."""
    machine, _ = imaged
    with open(machine / "bin" / "docker.conf", "a") as conf:
        conf.write(f"harness_version={inside}\n")
    account, _ = go(imaged)
    assert account["exit_code"] == 0, account
    assert account["version"] == recorded, account["version"]


@pytest.mark.parametrize("inside, said", [
    ("2.2.0", "The proxy way for opencode was measured on 2.1.3; this run's harness is opencode v2.2.0."),
    ("none", "The proxy way for opencode was measured on 2.1.3; this run's harness did not say its version."),
])
def test_an_image_run_through_the_proxy_way_says_both_version_facts_at_its_end(imaged, monkeypatch, inside, said):
    """The founder's 1 B of 2026-10-31, on an image run: the way's measured version and the version inside the
    image, side by side, always; nothing compares them."""
    machine, _ = imaged
    with open(machine / "bin" / "docker.conf", "a") as conf:
        conf.write(f"harness_version={inside}\n")
    monkeypatch.setattr(opencode, "through_the_proxy", lambda provider: {**A_WAY, "measured_on": "2.1.3"},
                        raising=False)
    monkeypatch.setenv("FAKEPROVIDER_API_KEY", SECRET)
    account, _ = go(imaged)
    assert [line for line in progress.evidence_said(progress.read(account["run"])) if "measured on" in line] == [said]


def test_disk_says_what_an_image_projects_image_takes_and_prints_the_command_that_removes_it(imaged, capsys):
    """The founder's 11b of 2026-10-31: one more line per image project, the image's size as the runtime says it,
    its reference and the remove command, printed and never run; `--json` the same as keys on the project's row."""
    from routemark import cli

    machine, repo = imaged
    with open(machine / "bin" / "docker.conf", "a") as conf:
        conf.write("size=1.43GB\n")
    go(imaged)
    capsys.readouterr()
    before = len(calls(machine))
    assert cli.main(["disk"]) == 0
    out = capsys.readouterr().out
    assert (f"  Its image, {A_LEADS}, takes 1.43GB as docker lists it, in docker's own storage, outside Routemark's "
            f"state home. To remove it, run `docker rmi {A_LEADS}` yourself: Routemark never removes an image.") in out, out
    assert not [call for call in calls(machine)[before:] if call[:1] == ["rmi"]], "the remove command was run"
    assert cli.main(["disk", "--json"]) == 0
    (row,) = [one for one in json.loads(capsys.readouterr().out) if one["project"] == str(repo.resolve())]
    assert row["image"] == {"reference": A_LEADS, "size": "1.43GB", "remove": f"docker rmi {A_LEADS}"}, row


@pytest.mark.parametrize("setting", ["server=down", "size=1.43 GB; and more", "size=sk-" + "a1B2c3D4e5F6g7H8" * 2])
def test_disk_says_an_image_size_that_could_not_be_read(imaged, capsys, setting):
    """No runtime answering, or a size not in the runtime's own shape (a number and a unit), is said as not read."""
    from routemark import cli

    machine, repo = imaged
    go(imaged)
    (machine / "bin" / "docker.conf").write_text(setting + "\n")
    capsys.readouterr()
    assert cli.main(["disk"]) == 0
    out = capsys.readouterr().out
    assert f"  Its image, {A_LEADS}: its size could not be read from docker." in out, out
    assert "docker rmi" not in out


def test_a_provider_the_proxy_does_not_carry_is_said_as_no_key_inside(imaged):
    _, said = go(imaged)
    assert "No exported key of yours is inside: Routemark's proxy does not carry fakeprovider's key for opencode" in [
        one for one in said if one.startswith("Image: ")][0]


# --- the image floor (TEAM-5; 0 A of 2026-10-29: "pins it the way the sandboxed floor pins sandboxed") ---------


def floored(monkeypatch, *floors):
    from test_image_value import a_briefing

    document = a_briefing()
    document["floors"] = list(floors)
    monkeypatch.setattr(delegate, "_the_team_lines", lambda *_args: (document, None))


def test_an_open_project_under_an_image_floor_runs_in_the_leads_image_and_says_why(machine, repo, monkeypatch):
    from test_image_value import an_image_floor

    install(machine)
    install_the_runtime(machine, images=((A_LEADS, AN_ID),))
    project.create(repo)
    floored(monkeypatch, an_image_floor(image=A_LEADS))
    account, said = go((machine, repo))
    assert account["containment"] == "image" and account["image"] == {"reference": A_LEADS, "id": AN_ID}
    assert [line for line in said if "requires the delegate to run in a container from an image" in line
            and "this project's file says open" in line], said
    assert the_delegates_call(machine, account["run"])


def test_an_image_floor_without_an_image_and_a_project_that_names_none_is_safe_3_saying_who_set_it(
        machine, repo, monkeypatch):
    from test_image_value import an_image_floor

    install(machine)
    install_the_runtime(machine, images=((A_LEADS, AN_ID),))
    project.create(repo, containment="sandboxed")
    floored(monkeypatch, an_image_floor())
    with pytest.raises(Refusal) as raised:
        go((machine, repo))
    assert raised.value.requirement == "SAFE-3" and "set by Sam" in raised.value.message


def test_an_image_floor_wins_over_a_sandboxed_floor(machine, repo, monkeypatch):
    from test_image_value import a_briefing, an_image_floor

    install(machine)
    install_the_runtime(machine, images=((A_LEADS, AN_ID),))
    project.create(repo)
    sandboxed = next(floor for floor in a_briefing()["floors"] if floor["floor"] == "sandboxed")
    floored(monkeypatch, sandboxed, an_image_floor(image=A_LEADS))
    account, _ = go((machine, repo))
    assert account["containment"] == "image"


# --- through Routemark's launcher (DELEG-10): checked and started where the launcher runs ----------------------


@pytest.fixture
def imaged_here(short):
    """The fake harness and the fake runtime on the PATH and one IMAGE project, under the launcher's short scratch."""
    import subprocess

    install(short)
    install_the_runtime(short, images=((A_LEADS, AN_ID),))
    repo = short / "r"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(short / "h"),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)
    an_image_project(repo)
    return repo


def test_an_image_run_carried_out_by_the_launcher_is_checked_there_and_started_in_its_container(agent, imaged_here):
    import subprocess
    import sys

    from test_launcher import WITHIN

    _, home, log = agent
    short = home.parent
    task = contract(short)
    done = subprocess.run([sys.executable, "-m", "routemark", "delegate", "--project", str(imaged_here),
                           "--task", str(task), "--harness", "opencode", "--provider", "fakeprovider",
                           "--model", "fake-model"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=WITHIN)
    said = done.stdout + done.stderr
    (record,) = [json.loads(p.read_text()) for p in (home / "runs").glob("*/run.json")]
    assert "launcher" in record, f"the run was not carried out by the launcher: {said}"
    assert done.returncode == 0 and record.get("exit_code") == 0, said
    assert "checked the container of run" in log.read_text(), "the self-check was not made by the launcher"
    assert the_delegates_call(short, record["run"])
    assert (Path(record["copy"]) / "delegate-output.txt").is_file()
