"""The recipes, as text (the image round, track W, ROU-200).

The founder's decisions they keep, in his words (`docs/requirements.md`, "Founder answers, 2026-10-29", the
containers sitting, and "2026-10-30", the image experiment):

- 1 A of 2026-10-29: "Routemark ships recipes as TEXT (a Dockerfile per project kind ...), never an image; the
  member builds or pulls with their own printed command";
- 7 A of 2026-10-30: "runtimes live in the recipe; the setup skill (ROU-202) says to name the ones the user's local
  servers need (Node and uv in the starter recipe); Routemark promises nothing about any MCP server, installs
  nothing".

The brief's item 1 for this track: every `FROM`, `ARG` and install line pinned by version, no `latest`. Nothing in
the Linux suite's containers can run `docker` (fact 11 of `docs/reviews/image-round-2026-10-31/BRIEF.md`), so the
suite reads the text and the gate BUILDS each recipe on the Mac.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from routemark import skills

RECIPES = skills.packaged_dir() / "recipes"
NAMES = ("node", "python", "python-node")

# A version as these recipes pin one: digits and dots first (22.23.4, 3.13.12, 0.10.7), and for a Debian package
# its whole version string (1:2.47.3-0+deb13u1, 20250419+deb13u1, 8.14.1-2+deb13u7, 1.40.0-1+b1).
_A_VERSION = re.compile(r"(?:[0-9]+:)?[0-9]+(?:\.[0-9]+)*(?:[-+~][0-9A-Za-z.+~]+)*")
# An image as a FROM or a COPY --from names one: a name and a tag that starts with a version
# (node:22.23.4-trixie-slim, python:3.13.16-slim-trixie, ghcr.io/astral-sh/uv:0.10.7).
_A_PINNED_IMAGE = re.compile(r"[a-z0-9][a-z0-9./_-]*:[0-9]+(?:\.[0-9]+){1,3}(?:-[a-z0-9.-]+)?")


def _lines(name: str) -> list[str]:
    """The recipe's instructions, one per entry: comments dropped, continued lines joined."""
    joined, out = "", []
    for raw in (RECIPES / name / "Dockerfile").read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith("\\"):
            joined += line[:-1] + " "
            continue
        out.append(joined + line)
        joined = ""
    assert not joined, f"{name}: a continued line runs off the end"
    return out


def _args(name: str) -> dict[str, str]:
    found = {}
    for line in _lines(name):
        if line.startswith("ARG "):
            assert "=" in line, f"{name}: {line!r} has no default, so the build would take whatever is newest"
            key, value = line[4:].split("=", 1)
            found[key.strip()] = value.strip().strip('"')
    return found


def _the_build_stages(name: str) -> set[str]:
    return {m.group(1) for line in _lines(name) for m in [re.match(r"FROM \S+ AS (\S+)$", line)] if m}


def test_three_recipes_ship_each_a_dockerfile_and_a_readme_and_no_other_file():
    assert sorted(p.name for p in RECIPES.iterdir() if p.is_dir()) == sorted(NAMES)
    for name in NAMES:
        assert sorted(p.name for p in (RECIPES / name).iterdir()) == ["Dockerfile", "README.md"], name


def test_the_recipes_are_not_a_skill_so_no_controller_is_linked_to_them():
    """`shipped/` is copied whole into the state home (`skills.refresh_shipped`), so the recipes reach the user's
    machine the way a skill's files do; a skill is a folder holding a SKILL.md, and the recipes folder holds none."""
    assert "recipes" not in skills._skills_in(skills.packaged_dir())
    assert not list(RECIPES.rglob(skills.SKILL_FILE))


def test_the_copy_in_the_state_home_carries_the_recipes(tmp_path, monkeypatch):
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "home"))
    done = skills.refresh_shipped()
    copied = Path(done["shipped"]) / "recipes"
    for name in NAMES:
        assert (copied / name / "Dockerfile").read_text() == (RECIPES / name / "Dockerfile").read_text(), name
    assert "recipes" not in done["skills"]


def test_skills_check_over_the_shipped_folder_asks_no_skill_file_of_the_recipes_and_still_reads_their_commands(
        tmp_path, monkeypatch):
    """`routemark skills check` over `shipped/` (the suite's and the build check's way of checking every shipped
    skill) reads each child as a skill. The recipes folder is not one: it is asked for no SKILL.md and is not
    listed as a skill, and a `routemark` command its README names is still held to the command line."""
    done = skills.check(skills.packaged_dir())
    assert not done["failures"], done["failures"]
    assert skills.RECIPES not in done["skills"]
    import shutil
    copied = tmp_path / "shipped"
    shutil.copytree(skills.packaged_dir(), copied)
    readme = copied / "recipes" / "node" / "README.md"
    readme.chmod(0o644)
    readme.write_text(readme.read_text() + "\n```\nroutemark project add --no-such-flag\n```\n")
    monkeypatch.setattr(skills, "packaged_recipes", lambda: copied / "recipes")  # the copy stands as the package's
    faults = skills.check(copied)["failures"]
    assert faults and all("recipes/node/README.md" in fault["file"] for fault in faults), faults


def test_a_folder_named_recipes_that_is_not_the_packaged_one_is_checked_as_a_skill(tmp_path):
    """Codex W, finding 10: the exemption is the packaged recipes folder's alone, not any folder of that name."""
    some = tmp_path / "skills"
    (some / "recipes").mkdir(parents=True)
    (some / "recipes" / "README.md").write_text("A folder that only shares the name.\n")
    faults = skills.check(some)["failures"]
    assert faults and any("recipes" in str(fault.get("file", "")) for fault in faults), faults


def test_the_recipes_are_found_beside_the_skills_by_one_function():
    assert skills.packaged_recipes() == skills.packaged_dir() / "recipes"
    assert skills.RECIPES == "recipes"


@pytest.mark.parametrize("name", NAMES)
def test_every_from_names_an_image_pinned_by_version(name):
    stages = _the_build_stages(name)
    froms = [line for line in _lines(name) if line.startswith("FROM ")]
    assert froms, name
    for line in froms:
        image = line.split()[1]
        assert _A_PINNED_IMAGE.fullmatch(image) or image in stages, (name, line)


@pytest.mark.parametrize("name", NAMES)
def test_every_copy_from_another_image_names_it_pinned_by_version(name):
    stages = _the_build_stages(name)
    for line in _lines(name):
        for image in re.findall(r"--from=(\S+)", line):
            assert _A_PINNED_IMAGE.fullmatch(image) or image in stages, (name, line)


@pytest.mark.parametrize("name", NAMES)
def test_every_arg_has_a_version_for_its_default(name):
    args = _args(name)
    assert args, name
    for key, value in args.items():
        assert key.endswith("_VERSION"), (name, key)
        assert _A_VERSION.fullmatch(value), (name, key, value)


@pytest.mark.parametrize("name", NAMES)
def test_no_recipe_says_latest_or_runs_a_script_from_the_internet(name):
    text = (RECIPES / name / "Dockerfile").read_text()
    assert "latest" not in text.lower(), name
    for line in _lines(name):
        assert not re.search(r"\b(curl|wget)\b[^|]*\|\s*(sh|bash)\b", line), (name, line)


@pytest.mark.parametrize("name", NAMES)
def test_every_install_line_pins_each_thing_it_installs_by_a_version_arg(name):
    """npm and uv: each thing installed is `thing@${X_VERSION}` (or the uv Python by its ARG), and every ARG named
    is one the recipe gives a version (above). apt-get: each thing by its bare name, the base image's Debian
    release its pin (the founder's 6 A of 2026-10-31), so a fix Debian ships never fails the build."""
    args = _args(name)
    installs = 0
    for line in _lines(name):
        for command in re.split(r"&&|;", line.removeprefix("RUN ")):
            words = command.split()
            if words[:3] == ["apt-get", "install", "-y"]:
                things = [w for w in words[3:] if not w.startswith("-")]
                assert things and all(re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", thing) for thing in things), (
                    name, things, "an apt package pinned past its Debian release")
                installs += len(things)
                continue
            elif words[:3] == ["npm", "install", "-g"]:
                things = [w.strip('"') for w in words[3:] if not w.startswith("-")]
                pattern = r"(?:@[a-z0-9-]+/)?[a-z0-9.-]+@\$\{([A-Z_]+)\}"
            elif words[:3] == ["uv", "python", "install"]:
                things = [w.strip('"') for w in words[3:]]
                pattern = r"\$\{([A-Z_]+)\}"
            elif "install" in words and words and words[0] in ("pip", "pip3", "npm", "pnpm", "apt", "apk"):
                raise AssertionError(f"{name}: an install line this test does not read: {command.strip()!r}")
            else:
                continue
            assert things, (name, command)
            for thing in things:
                match = re.fullmatch(pattern, thing)
                assert match, (name, thing)
                assert match.group(1) in args, (name, thing, "names an ARG the recipe does not give")
                installs += 1
    assert installs, name


@pytest.mark.parametrize("name", NAMES)
def test_only_the_tools_have_exact_pins_and_the_debian_packages_none(name):
    """6 A of 2026-10-31: exact pins stay for OpenCode, pnpm, Python and uv; the apt packages have no ARG."""
    assert set(_args(name)) <= {"OPENCODE_VERSION", "PNPM_VERSION", "PYTHON_VERSION"}, _args(name)


@pytest.mark.parametrize("name", NAMES)
def test_each_readme_says_which_pins_are_exact_and_promises_no_identical_build(name):
    """W2 and W3: no promise that two builds on two days give the same tools; the `--build-arg` sentence names the
    pins that have one, and only those."""
    readme = " ".join((RECIPES / name / "README.md").read_text().split())
    assert "two builds of this text on two days give the same tools" not in readme, name
    assert "Every pin in the table has its `--build-arg` name" not in readme, name
    assert ("The Debian packages in the table are pinned by the base image's Debian release alone: they are what "
            "that release ships on the day you build, its fixes included.") in readme, name
    for arg in _args(name):
        assert f"`{arg}`" in readme, (name, arg)
    assert "Version '...' for 'git' was not found" not in readme, name


@pytest.mark.parametrize("name", NAMES)
def test_each_recipe_holds_opencode_2_2_5(name):
    # The founder's "B, move to 2.2.5" of 2026-11-15 (ROU-209): 2.1.3's own build does not have a model his first
    # choice of delegate names, and with the catalogue file out of an image the build's list is what counts.
    assert _args(name)["OPENCODE_VERSION"] == "2.2.5", name
    readme = (RECIPES / name / "README.md").read_text()
    assert "| OpenCode, the harness | 2.2.5 |" in readme and "| OpenCode, the harness | 2.1.3 |" not in readme, name


@pytest.mark.parametrize("name", NAMES)
def test_each_recipe_keeps_the_delegates_home_private_and_works_at_work(name):
    """The image's part of the container's contract (fact 7 of the brief): the delegate's home and its four XDG
    directories under one folder, which a run mounts as its private home, the harness's own updater off, and the
    run's copy at /work."""
    text = "\n".join(_lines(name))
    for setting in ("HOME=/home/delegate", "XDG_CONFIG_HOME=/home/delegate/.config",
                    "XDG_DATA_HOME=/home/delegate/.local/share", "XDG_CACHE_HOME=/home/delegate/.cache",
                    "XDG_STATE_HOME=/home/delegate/.local/state", "OPENCODE_DISABLE_AUTOUPDATE=1"):
        assert setting in text, (name, setting)
    assert _lines(name)[-1] == "WORKDIR /work", name
    assert not any(line.startswith(("USER ", "ENTRYPOINT ", "CMD ", "EXPOSE ")) for line in _lines(name)), name


PNPM_STORE = "npm_config_store_dir=/home/delegate/.local/share/pnpm/store"


@pytest.mark.parametrize("name", ("node", "python-node"))
def test_each_recipe_with_pnpm_keeps_its_store_in_the_delegates_home_not_in_the_copy(name):
    """K3, the founder's "A, the recipe line" (2026-11-10). With /work a mount, pnpm writes `.pnpm-store/` at the
    mount's root, inside the run's copy; `npm_config_store_dir` moves it (`PNPM_STORE_DIR` is not read, and a
    build-time `pnpm config set` writes under the home a run's private home is mounted over: MEASURE-K3.md). The
    line sits in the ENV block that pins HOME and the four XDG folders."""
    lines = _lines(name)
    block = [line for line in lines if line.startswith("ENV ") and "HOME=/home/delegate" in line]
    assert len(block) == 1, (name, block)
    assert PNPM_STORE in block[0].split(), (name, block[0])
    text = (RECIPES / name / "Dockerfile").read_text()
    assert "PNPM_STORE_DIR" not in text and "pnpm config set" not in text, name
    readme = " ".join((RECIPES / name / "README.md").read_text().split())
    assert ("pnpm keeps its store in the delegate's private home, outside the project's copy, so the copy, the "
            "judged tree and the credential scan hold the project's files only.") in readme, name
    assert ("This recipe's text changed when that line was added, and a changed recipe is a new image: an image "
            "built from the earlier text is not used, and the first `routemark delegate` after the change stops "
            "with the `docker build` command, filled in, so the image is rebuilt once.") in readme, name


def test_the_python_recipe_has_no_pnpm_and_so_no_store_line():
    assert "pnpm" not in "\n".join(_lines("python")) and "npm_config_store_dir" not in "\n".join(_lines("python"))


def test_the_runtimes_for_local_mcp_servers_are_where_the_readmes_say():
    """7 A: Node and uv in the starter recipe. `npx` comes with Node, `uvx` with uv."""
    has = {name: "\n".join(_lines(name)) for name in NAMES}
    assert "FROM node:" in has["python-node"] and "/uvx" in has["python-node"]
    assert "/uvx" in has["python"] and "npm install" not in has["python"].split("FROM python:", 1)[1]
    assert "FROM node:" in has["node"] and "uv" not in has["node"]


@pytest.mark.parametrize("name", NAMES)
def test_each_readme_names_every_version_its_recipe_pins(name):
    readme = " ".join((RECIPES / name / "README.md").read_text().split())
    for key, value in _args(name).items():
        assert value in readme, (name, key, value)
    for line in _lines(name):
        if line.startswith("FROM ") and " AS " not in line:
            assert line.split()[1] in readme, (name, line)


@pytest.mark.parametrize("name", NAMES)
def test_each_readme_says_how_to_add_a_runtime_for_a_local_mcp_server_and_promises_none(name):
    readme = " ".join((RECIPES / name / "README.md").read_text().split())
    assert "## A runtime for a local MCP server" in (RECIPES / name / "README.md").read_text(), name
    assert ("Routemark promises nothing about any MCP server and installs nothing: a local server runs inside "
            "only if its runtime is in the image you build.") in readme, name
    assert "--build-arg" in readme, name


@pytest.mark.parametrize("name", NAMES)
def test_each_readme_gives_the_build_command_with_named_blanks_never_angle_brackets(name):
    readme = (RECIPES / name / "README.md").read_text()
    assert "<" not in readme and ">" not in readme, name
    # The recipe's own folder is the build's whole context: `.` would send wherever the user stands, a home included.
    assert "docker build -t \"TAG\" \"FOLDER\"" in readme, name
    assert " ." not in readme.split("## Building it", 1)[1].split("\n## ", 1)[0].split("```")[1], name


@pytest.mark.parametrize("name", NAMES)
def test_each_readme_says_what_the_image_takes_and_how_to_see_and_remove_it(name):
    """The founder's 11b of 2026-10-31: what the image takes, where, and the two runtime commands, filled in with
    Routemark's tag for this recipe, the digest blank named."""
    text = (RECIPES / name / "README.md").read_text()
    assert "\n## What the image takes and how to remove it\n" in text, name
    section = text.split("\n## What the image takes and how to remove it\n", 1)[1].split("\n## ", 1)[0]
    flat = " ".join(section.split())
    assert f"docker images routemark-recipe/{name}\n" in section, name
    assert f'docker rmi "routemark-recipe/{name}:DIGEST12"\n' in section, name
    assert ("about 1.4 GB" in flat) == (name == "python-node"), name
    assert "leaves the earlier image's layers behind" in flat and "`routemark clean-up`" in flat, name
    assert "Routemark never runs it" in flat, name


def test_the_python_node_image_has_python_on_the_path_as_python3_and_python():
    """F6, seen at the gate's build: uv installs Python outside the PATH, so a hidden `.py` check exited 127. Two
    links in /usr/local/bin to what `uv python find` answers at build time, never a path spelt by architecture."""
    lines = _lines("python-node")
    linked = [line for line in lines if 'uv python find "${PYTHON_VERSION}"' in line]
    assert len(linked) == 1, lines
    assert "/usr/local/bin/python3" in linked[0] and "/usr/local/bin/python " in linked[0] + " ", linked
    assert "aarch64" not in linked[0] and "x86_64" not in linked[0], linked
    assert lines.index(linked[0]) > next(i for i, line in enumerate(lines) if "uv python install" in line)
    readme = " ".join((RECIPES / "python-node" / "README.md").read_text().split())
    assert "Python is on the PATH as `python3` and `python`" in readme


def test_nothing_in_the_recipes_names_a_person_or_a_real_path():
    for path in RECIPES.rglob("*"):
        if path.is_file():
            text = path.read_text()
            for never in ("/Users/", "founder", "saar"):
                assert never.lower() not in text.lower(), (path.name, never)
