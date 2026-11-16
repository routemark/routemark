"""The checks of an IMAGE project, each in a fresh container of the run's image (the founder's 6 A of 2026-10-30).

`judge` on an image project runs each check in a fresh container of the same image, on the judged export;
a check that fails inside is said with today's failed-check words and carried by the merge as today. These
hold the edges of the one way a check is run (`judge._run_check`) when its fence is a container
(`judge.InAContainer`): what is started, what is recorded, a hidden script fed on standard input, a home of
each check's own, nothing of the caller's environment inside, the `readable` folders read-only, a check that
outlasts its time stopped with its container, and a runtime or an image that is not there said as a check
that could not run (JUDGE-7). `routemark checks` on an image project goes the same way.

The runtime is the suite's one fake, `tests/fakes/bin/docker`, copied onto the PATH: it records what it was
asked and lays each container out fresh. A green run against it proves nothing about the real one; the
property itself was measured on colima (WORDS-J.md, the measurement).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from routemark import checks, image, judge, project, state

FAKE = Path(__file__).resolve().parent / "fakes" / "bin" / "docker"
IMAGE = "sha256:" + "a" * 64


def _quiet(_):
    pass


class Runtime:
    """The fake runtime on the PATH as `docker`, and what it was asked."""

    def __init__(self, where: Path):
        self.bin = where
        self.docker = where / "docker"
        shutil.copy2(FAKE, self.docker)
        self.has(IMAGE)

    def has(self, *images: str, named: str | None = None) -> None:
        """The images this runtime has, each by its id, and the first also by `named`, when that is given."""
        (self.bin / "docker.images").write_text("".join(f"{one} {one}\n" for one in images)
                                                + (f"{named} {images[0]}\n" if named and images else ""))

    def calls(self) -> list[list[str]]:
        held = self.bin / "docker.calls"
        return [call.split("\037")[:-1] for call in held.read_text().split("\036") if call] if held.exists() else []

    def runs(self) -> list[list[str]]:
        return [argv for argv in self.calls() if argv[:1] == ["run"]]

    def left(self) -> list[str]:
        return subprocess.run([str(self.docker), "ps", "-a", "--format", "{{.Names}}"],
                              capture_output=True, text=True).stdout.split()


@pytest.fixture
def runtime(tmp_path, monkeypatch) -> Runtime:
    where = tmp_path / "runtime-bin"
    where.mkdir()
    monkeypatch.setenv("PATH", f"{where}:{os.environ.get('PATH', '/usr/bin:/bin')}")
    return Runtime(where)


@pytest.fixture
def export(tmp_path) -> Path:
    where = tmp_path / "export"
    where.mkdir()
    (where / "README.md").write_text("A project.\n")
    return where


def _fence(runtime: Runtime, readable=()) -> judge.InAContainer:
    return judge.InAContainer(runtime=str(runtime.docker), image=IMAGE, readable=list(readable), not_startable=None)


def _flags(argv: list[str]) -> list[str]:
    """The flags of one `run`, up to the image."""
    return argv[1:argv.index(IMAGE)]


# --- what is started, and what is recorded -----------------------------------------------------------


def test_a_check_is_started_in_a_fresh_named_container_of_the_image_and_the_container_goes_after(runtime, export):
    check = judge._run_check("echo inside > made-inside.txt", export, _quiet, _fence(runtime))
    assert check["exit_code"] == 0, check
    (run,) = runtime.runs()
    flags = _flags(run)
    assert "--rm" in flags and "-i" in flags, run
    name = flags[flags.index("--name") + 1]
    assert name.startswith(judge.CHECK_CONTAINER), run
    assert run[run.index(IMAGE) + 1:] == ["/bin/sh", "-c", "echo inside > made-inside.txt"], run
    assert f"{export}:/work" in flags and flags[flags.index("-w") + 1] == "/work", run
    assert (export / "made-inside.txt").read_text() == "inside\n", "the check did not run on the export"
    assert runtime.left() == [], "a check's container was left after it ended"


def test_each_check_gets_a_container_of_its_own_named_apart(runtime, export):
    fence = _fence(runtime)
    for command in ("true", "true"):
        judge._run_check(command, export, _quiet, fence)
    first, second = (_flags(run)[_flags(run).index("--name") + 1] for run in runtime.runs())
    assert first != second


def test_what_a_check_in_a_container_records_is_what_any_check_records(runtime, export):
    check = judge._run_check("echo said-this; exit 3", export, _quiet, _fence(runtime))
    assert set(check) == {"command", "exit_code", "seconds", "output"}, check
    assert check["exit_code"] == 3 and check["output"] == "said-this", check
    assert check["command"] == "echo said-this; exit 3"


def test_a_hidden_script_is_fed_on_standard_input_inside_its_own_container(runtime, export):
    script = judge._fed("acceptance.sh", b"echo from-the-script\n")
    (check,) = judge.run_hidden_checks([script], export, _quiet, _fence(runtime))
    assert check["exit_code"] == 0 and check["output"] == "from-the-script", check
    (run,) = runtime.runs()
    assert run[run.index(IMAGE) + 1:] == script.argv, run
    assert check["command"] == script.named


def test_each_check_has_a_home_of_its_own_that_starts_empty(runtime, export):
    fence = _fence(runtime)
    planted = judge._run_check('echo marker > "$HOME/marker.txt"; echo "$HOME"', export, _quiet, fence)
    (looked,) = judge.run_hidden_checks(['ls -A "$HOME"; echo "$HOME"'], export, _quiet, fence)
    assert planted["exit_code"] == 0 and looked["exit_code"] == 0, (planted, looked)
    assert looked["output"].splitlines()[:-1] == [], f"a check's home held what an earlier one left: {looked}"


def test_nothing_of_the_callers_environment_enters_the_container(runtime, export, monkeypatch):
    monkeypatch.setenv("SOMETHING_API_KEY", "sk-not-a-real-key-0000")
    monkeypatch.setenv("GIT_DIR", "/somewhere/else")
    check = judge._run_check("env", export, _quiet, _fence(runtime))
    names = {line.partition("=")[0] for line in check["output"].splitlines()}
    assert "SOMETHING_API_KEY" not in names and "GIT_DIR" not in names, check["output"]


def test_the_readable_folders_go_in_read_only_at_their_own_paths(runtime, export, tmp_path):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "tool.txt").write_text("a tool\n")
    check = judge._run_check("true", export, _quiet, _fence(runtime, readable=[str(tools)]))
    assert check["exit_code"] == 0, check
    (run,) = runtime.runs()
    assert f"{tools}:{tools}:ro" in _flags(run), run


def test_a_check_that_outlasts_its_time_is_stopped_with_its_container(runtime, export, monkeypatch):
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 2)
    said = []
    check = judge._run_check("echo $$ > pid.txt; sleep 60", export, said.append, _fence(runtime))
    assert check["exit_code"] is None and "had not finished after 2 seconds" in check["could_not_run"], check
    kills = [argv for argv in runtime.calls() if argv[:1] == ["kill"]]
    name = _flags(runtime.runs()[0])[_flags(runtime.runs()[0]).index("--name") + 1]
    assert kills and kills[0][-1] == name, runtime.calls()
    assert runtime.left() == []
    pid = int((export / "pid.txt").read_text())
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        pytest.fail("the check's process was still running after its container was stopped")
    assert said and "That is not the delegate's failure" in said[0]


def test_a_check_whose_container_could_not_be_killed_is_said_not_stopped_with_the_kills_exit_code(
        runtime, export, monkeypatch):
    """Codex J, finding 1: `docker kill` answered with an exit code that was not 0, so the container may still be
    running; the reason says so, and never "was stopped"."""
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 2)
    (runtime.bin / "docker.conf").write_text("kill=fails\n")
    said = []
    try:
        check = judge._run_check("sleep 60", export, said.append, _fence(runtime))
        name = _flags(runtime.runs()[0])[_flags(runtime.runs()[0]).index("--name") + 1]
        assert check["exit_code"] is None, check
        assert check["could_not_run"] == (f"it had not finished after 2 seconds and could not be stopped "
                                          f"(`docker kill {name}` exited 1)"), check
    finally:
        (runtime.bin / "docker.conf").write_text("")
        for left in runtime.left():
            subprocess.run([str(runtime.docker), "kill", left], capture_output=True)


# --- a runtime or an image that is not there: a check that could not run (JUDGE-7) ------------------


A_LEADS = "registry.example/team/dev@sha256:" + "cd" * 32


def _image_project(tmp_path, monkeypatch, checks_listed=("true",), table="", readable=()) -> project.Project:
    """An image project's file, its `[image]` table as `table` spells it ("" for none)."""
    root = tmp_path / "project"
    root.mkdir(exist_ok=True)
    lines = ", ".join(json.dumps(command) for command in checks_listed)
    listed = f"readable = {json.dumps([str(one) for one in readable])}\n" if readable else ""
    (root / project.FILE).write_text(f'containment = "image"\n{listed}data_policy = "unrestricted"\n\n'
                                     f"[checks]\ncommands = [{lines}]\n" + (f"\n[image]\n{table}\n" if table else ""))
    return project.load(root)


def test_with_no_runtime_on_the_path_every_check_could_not_run_and_none_is_started(tmp_path, monkeypatch, export):
    chosen = _image_project(tmp_path, monkeypatch)
    monkeypatch.setattr(judge, "_the_runtime", lambda: None)
    fence = judge._the_checks_container(chosen, {"image": {"id": IMAGE}}, [])
    said = []
    check = judge._run_check("touch ran.txt", export, said.append, fence)
    assert check["exit_code"] is None and "docker" in check["could_not_run"], check
    assert not (export / "ran.txt").exists()
    assert said and said[0].startswith("The check `touch ran.txt` could not run: ")


def test_an_image_the_runtime_has_not_got_is_a_check_that_could_not_run(runtime, tmp_path, monkeypatch, export):
    chosen = _image_project(tmp_path, monkeypatch)
    runtime.has()  # none
    fence = judge._the_checks_container(chosen, {"image": {"id": IMAGE}}, [])
    check = judge._run_check("touch ran.txt", export, _quiet, fence)
    assert check["exit_code"] is None and IMAGE in check["could_not_run"], check
    assert runtime.runs() == [], "a container was started of an image the runtime has not got"


def test_the_image_checked_is_the_one_the_runs_record_holds(runtime, tmp_path, monkeypatch, export):
    chosen = _image_project(tmp_path, monkeypatch)
    fence = judge._the_checks_container(chosen, {"image": {"id": IMAGE}}, [])
    assert fence.not_startable is None and fence.image == IMAGE and fence.runtime == str(runtime.docker)
    inspected = [argv for argv in runtime.calls() if argv[:2] == ["image", "inspect"]]
    assert inspected and inspected[0][-1] == IMAGE


def test_an_image_id_of_another_shape_in_the_record_is_not_started(runtime, tmp_path, monkeypatch, export):
    chosen = _image_project(tmp_path, monkeypatch)
    fence = judge._the_checks_container(chosen, {"image": {"id": "--privileged"}}, [])
    assert fence.not_startable is not None
    judge._run_check("true", export, _quiet, fence)
    assert runtime.runs() == []


def test_the_runtime_is_the_one_the_image_module_finds_now_and_never_one_a_record_names(monkeypatch):
    monkeypatch.setattr(image, "runtime", lambda: {"command": "/somewhere/docker", "version": "29.7.2"})
    assert judge._the_runtime() == "/somewhere/docker"
    monkeypatch.setattr(image, "runtime", lambda: None)
    assert judge._the_runtime() is None


def test_with_no_run_the_image_is_the_one_the_project_names_found_on_the_runtime(runtime, tmp_path, monkeypatch):
    runtime.has(IMAGE, named=A_LEADS)
    chosen = _image_project(tmp_path, monkeypatch, table=f'name = "{A_LEADS}"')
    assert judge._the_image_of(chosen, None) == IMAGE
    fence = judge._the_checks_container(chosen, None, [])
    assert fence.not_startable is None and fence.image == IMAGE, fence


def test_with_no_run_a_shipped_recipes_image_is_found_by_its_tag(runtime, tmp_path, monkeypatch):
    (recipe,) = image.recipes()[:1]
    runtime.has(IMAGE, named=image.tag_of(recipe))
    chosen = _image_project(tmp_path, monkeypatch, table=f'recipe = "{recipe}"')
    assert judge._the_image_of(chosen, None) == IMAGE


def test_with_no_run_and_nothing_named_no_container_is_started_and_that_is_said(runtime, tmp_path, monkeypatch, export):
    chosen = _image_project(tmp_path, monkeypatch)
    fence = judge._the_checks_container(chosen, None, [])
    assert fence.not_startable == "no image is named for these checks to run in", fence
    check = judge._run_check("true", export, _quiet, fence)
    assert check["could_not_run"] == "no image is named for these checks to run in" and runtime.runs() == []


def test_with_no_run_an_image_the_runtime_has_not_got_is_not_started(runtime, tmp_path, monkeypatch, export):
    runtime.has(IMAGE)  # by its id only, never by the name the project gives
    chosen = _image_project(tmp_path, monkeypatch, table=f'name = "{A_LEADS}"')
    fence = judge._the_checks_container(chosen, None, [])
    assert fence.not_startable is not None and fence.image is None, fence
    judge._run_check("true", export, _quiet, fence)
    assert runtime.runs() == []



# TRIAGE.md T1 of the setup round (P2, the fix pass of 2026-11-03): an image the project names that the runtime has
# not got is said as that, not as "no image is named"; nothing is started and the check could not run, as before.


def test_with_no_run_a_recipe_not_built_yet_is_said_by_its_tag_and_the_build_command_is_the_delegations(
        runtime, tmp_path, monkeypatch, export):
    (recipe,) = image.recipes()[:1]
    runtime.has(IMAGE)  # by its id only: the recipe's tag was never built
    chosen = _image_project(tmp_path, monkeypatch, table=f'recipe = "{recipe}"')
    fence = judge._the_checks_container(chosen, None, [])
    why = (f"the image {image.tag_of(recipe)} is not on this machine's runtime, and no container was started; the "
           "first delegation prints the command that builds it")
    assert fence.not_startable == why and fence.image is None, fence
    said = []
    check = judge._run_check("true", export, said.append, fence)
    assert check["exit_code"] is None and check["could_not_run"] == why, check
    assert said and said[0].startswith(f"The check `true` could not run: {why}. "), said
    assert runtime.runs() == []


def test_with_no_run_a_named_image_not_on_the_runtime_is_said_by_its_name_through_the_remover(
        runtime, tmp_path, monkeypatch, export):
    """The name is the file's, so it is said as data: a credential-shaped value in it never reaches the line."""
    value = "sk-" + "q" * 30
    named = f"registry.example/{value}@sha256:" + "cd" * 32
    runtime.has(IMAGE)
    chosen = _image_project(tmp_path, monkeypatch, table=f'name = "{named}"')
    fence = judge._the_checks_container(chosen, None, [])
    assert fence.not_startable.startswith("the image registry.example/"), fence
    assert fence.not_startable.endswith(" is not on this machine's runtime, and no container was started; the first "
                                        "delegation says how to get it"), fence
    assert value not in fence.not_startable, fence
    judge._run_check("true", export, _quiet, fence)
    assert runtime.runs() == []

# --- which checks run in a container -----------------------------------------------------------------


def test_a_project_that_says_image_or_a_run_launched_in_one_is_checked_in_a_container(tmp_path, monkeypatch):
    chosen = _image_project(tmp_path, monkeypatch)
    assert judge.checked_in_an_image(chosen, {})
    opened = project.Project(root=chosen.root, containment="open", data_policy="unrestricted", checks=())
    assert judge.checked_in_an_image(opened, {"containment": "image"})
    assert not judge.checked_in_an_image(opened, {"containment": "open"})
    assert not judge.checked_in_an_image(opened, {})


# --- `routemark checks` on an image project ----------------------------------------------------------


def _committed(root: Path) -> None:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "Sam", "GIT_AUTHOR_EMAIL":
           "sam@example.invalid", "GIT_COMMITTER_NAME": "Sam", "GIT_COMMITTER_EMAIL": "sam@example.invalid"}
    for argv in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *argv], cwd=root, env=env, check=True, capture_output=True)


def test_routemark_checks_on_an_image_project_runs_each_check_in_a_fresh_container(runtime, tmp_path, monkeypatch):
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    runtime.has(IMAGE, named=A_LEADS)
    chosen = _image_project(tmp_path, monkeypatch, checks_listed=('echo marker > "$HOME/m.txt"', 'ls -A "$HOME"'),
                            table=f'name = "{A_LEADS}"')
    _committed(chosen.root)
    said = []
    found = checks.run(chosen.root, say=said.append)
    assert [check["exit_code"] for check in found["checks"]] == [0, 0], found
    assert found["checks"][1]["output"] == "", "the second check's home held what the first left"
    assert len(runtime.runs()) == 2 and all(IMAGE in run for run in runtime.runs())
    assert any("in a fresh container of its image" in line for line in said), said
    assert runtime.left() == []
    assert not (Path(state.home()) / "work").exists() or not any(
        path.name.startswith(checks.ITS_OWN) for path in (Path(state.home()) / "work").iterdir())


def test_routemark_checks_mounts_the_projects_readable_folders_read_only_in_each_container(runtime, tmp_path,
                                                                                           monkeypatch):
    """`project.agreed_reads` answers for an image project as for a sandboxed one: the folders the project's own
    `readable` lists go into each check's container read-only at their own paths, and nothing it does not list."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    tools = (tmp_path / "tools").resolve()
    tools.mkdir()
    (tools / "tool.txt").write_text("a tool\n")
    runtime.has(IMAGE, named=A_LEADS)
    chosen = _image_project(tmp_path, monkeypatch, checks_listed=(f"cat {tools}/tool.txt",),
                            table=f'name = "{A_LEADS}"', readable=[tools])
    _committed(chosen.root)
    found = checks.run(chosen.root, say=_quiet)
    (run,) = runtime.runs()
    assert f"{tools}:{tools}:ro" in _flags(run), run
    assert [flag for flag in _flags(run) if flag.endswith(":ro")] == [f"{tools}:{tools}:ro"], run
    assert found["checks"][0]["exit_code"] == 0 and found["checks"][0]["output"] == "a tool", found
