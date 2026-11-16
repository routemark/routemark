"""The image containment: the delegate runs in a container from the project's image (SAFE-1; ROU-200).

The founder's decisions this module builds, in his words (the containers sitting of 2026-10-29 and the
experiment's answers of 2026-10-30, `docs/requirements.md`, "Founder answers"):

- 0 A: "a third containment value, `image`, any user may set in the project file; never required, never
  installed by Routemark; a team floor pins it the way the sandboxed floor pins `sandboxed`."
- 3 A: "any runtime that answers `docker` on the path, discovered like a harness and recorded on the run,
  never installed; macOS, Linux, WSL2."
- 4 A: "the container's own boundaries are the fence; Routemark's self-check runs INSIDE a throwaway container
  from the image before work (a marker file outside the copy unreadable and unwritable, the state home absent, a
  listener inside unreachable from the host on this runtime); only the run's copy mounted read-write."
- 6 A: "the run does not start; SAFE-3's existing stop reworded to cover a missing runtime or image, with the
  member's exact step and, under a floor, who set it; no new refusal site (the census stays at 14); never a
  fallback to the kernel fence."
- 3 A of 2026-10-30: "the self-check reads a known file of the copy from inside and compares it with the outside;
  not visible is an unmet floor and SAFE-3's stop says the runtime's shared folders and the fix, the runtime's own
  command printed; a write inside is checked too, never alone."
- 4 A of 2026-10-30: "every container is started with the flag that adds the host's name
  (`host.docker.internal:host-gateway`); the delegate reaches the proxy through that name. `routemark stop` on an
  image run also stops the container by name."
- 5 A of 2026-10-30: "what goes in is the rig's list and nothing else: the copy and the private home read-write;
  the settings directory (the service file masked) read-only; the model catalogue does not go in (2026-11-13), so
  inside the harness has its own list of models, not the machine's file; each `readable` folder read-only at its
  own path; the pass in the key's variable; the proxy's name. The login store never ... Every image run prints
  what went in."
- 8 A of 2026-10-30: root inside the container for this round.

What was measured and is built to (`docs/reviews/image-experiment-2026-10-30/RESULTS.md`): a bind mount from a
path the runtime's machine does not share is an EMPTY folder with no error (fact 2), so the self-check reads a
known file of the copy; nothing of this machine's environment enters a container unless it is passed (fact 4), so
the container is given an explicit environment and inherits none; `host.docker.internal` needs `--add-host` on
colima (fact 5). The container's arguments are the experiment's rig's (`rig/lib.sh`'s `container_args`), and
nothing else.

The two stops are SAFE-2's and SAFE-3's, built where the sandbox builds them (`sandbox.safe_2`, `sandbox.safe_3`):
no new refusal site. Facts are stated, never a cause (FIX-2). Every path is the state home plus a validated run
id; nothing here comes from a record but what `kept` reads back, to its shape, from the run's own directory.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import socket
import stat
import subprocess
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import credentials, project, sandbox
from .errors import Problem, the_same_command

RUNTIME = "docker"
INSIDE_HOME = "/home/delegate"
INSIDE_WORK = "/work"
INSIDE_ASK = "/routemark-ask"
HOST_NAME = "host.docker.internal"
ADD_HOST = f"{HOST_NAME}:host-gateway"
NO_PROXY = f"{HOST_NAME},127.0.0.1,localhost"
KEPT = "image.json"  # in the run's own directory, beside its record: what the launcher's child starts it from
CONTAINER_PREFIX = "routemark-"
# The recipes Routemark ships, as TEXT (the founder's 1 A of 2026-10-29): one folder each, its Dockerfile in it.
RECIPES = Path(__file__).resolve().parent / "shipped" / "recipes"
RECIPE_FILE = "Dockerfile"
RECIPE_TAG = "routemark-recipe"
ASKED_WITHIN = 30  # seconds for one question to the runtime (its version, an image's id)
CHECKED_WITHIN = 180  # seconds for the self-check's container
STOPPED_WITHIN = 10  # seconds `docker stop` gives the container before the runtime kills it
CONNECT_SECONDS = 2.0  # how long the self-check tries to reach the listener from this machine

_A_NUMBER = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6}){1,3}(?:[-+.][0-9A-Za-z.]{1,20})?")
_A_PLATFORM = re.compile(r"[a-z0-9_]{1,20}/[a-z0-9_]{1,20}")
_AN_ID = re.compile(r"sha256:[0-9a-f]{64}")
_A_RECIPE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
_A_LEADS_IMAGE = re.compile(r"[a-z0-9][a-z0-9._/:-]{0,199}@sha256:[0-9a-f]{64}")
# A user's own image (the founder's 7 A of 2026-10-31): a tag the runtime has, `NAME[:TAG]` with a registry host
# before it if any, in the runtime's own grammar and never starting with `-`; or an image id, whole or its first
# twelve hexadecimal digits (which the tag's shape also covers).
_A_PART = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
_A_LOCAL_IMAGE = re.compile(rf"(?:[A-Za-z0-9][A-Za-z0-9.-]*(?::[0-9]{{1,5}})?/)?{_A_PART}(?:/{_A_PART})*"
                            r"(?::[A-Za-z0-9_][A-Za-z0-9_.-]{0,127})?")
LOCAL_AT_MOST = 255  # characters of a tag
_A_KIND = re.compile(r"[A-Za-z0-9 ._()-]{1,80}")
_A_SERVER_NAME = re.compile(r"[A-Za-z0-9._-]{1,64}")
_A_HARNESS_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def _plain(value) -> bool:
    return isinstance(value, str) and credentials.redact(value) == value


def _the_cli_environment() -> dict[str, str]:
    """The runtime's own command's environment: the user's, without any `GIT_*` (`copy._environment`'s rule).

    The docker command runs on THIS machine and needs the user's own settings to find its runtime (its context,
    DOCKER_HOST); nothing of it reaches a container but what `-e` names (RESULTS fact 4)."""
    return {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}


def _ask(argv: list[str], within: float = ASKED_WITHIN) -> str | None:
    """What the runtime printed on its standard output, or None when it did not answer with exit 0."""
    try:
        done = subprocess.run(argv, env=_the_cli_environment(), stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=within)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


# --- the runtime, discovered (3 A) ----------------------------------------------------------------------------


def runtime() -> dict | None:
    """The runtime that answers `docker` on this machine's PATH, as `discover` finds a harness: None when there
    is none; otherwise its path, the server's version NUMBER and its platform, each None where the server did not
    answer (installed and not started). Read as narrowly as it can be: a number, a platform `os/arch`."""
    command = shutil.which(RUNTIME)
    if command is None:
        return None
    said = _ask([command, "version", "--format", "{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"])
    first = said.splitlines()[0] if said else ""
    parts = first.split()
    number = parts[0] if parts and _A_NUMBER.fullmatch(parts[0]) else None
    platform = parts[1] if len(parts) > 1 and _A_PLATFORM.fullmatch(parts[1]) else None
    # The path as it is, since it is what is run (Codex I, finding 3); every place it is PRINTED redacts it
    # (`runtime_said` and the stops, through `_as_data`), and the run's record keeps it redacted.
    return {"command": command, "version": number if number and _plain(number) else None, "platform": platform}


def runtime_said(found: dict | None) -> str:
    """`routemark discover`'s one line about the runtime (3 A: discovered like a harness, never installed)."""
    from .progress import _as_data

    if found is None:
        return ("No container runtime answers `docker` on this machine, so an image project cannot run here "
                "(Routemark installs none: Docker Desktop, colima and OrbStack each give one).")
    where = _as_data(found["command"], None)
    if found.get("version") is None:
        return (f"docker at {where}: its runtime did not answer, so it is installed and not started; an image "
                "project cannot run here until it is.")
    return (f"docker {found['version']} at {where}" + (f" ({found['platform']})" if found.get("platform") else "")
            + ": an image project can run here.")


def _the_runtimes_kind(command: str) -> str | None:
    """What the runtime calls itself (`colima`, `Docker Desktop`, `OrbStack`), read to a plain word, else None."""
    said = _ask([command, "info", "--format", "{{.Name}}|{{.OperatingSystem}}"])
    first = said.splitlines()[0] if said else ""
    for part in first.split("|"):
        part = part.strip()
        for kind in ("colima", "Docker Desktop", "OrbStack"):
            if kind.lower() in part.lower():
                return kind
    return None


# --- the image, named (1 A) -----------------------------------------------------------------------------------


def recipes() -> list[str]:
    """The recipes this package ships, by name: a folder under `shipped/recipes` holding a Dockerfile."""
    if not RECIPES.is_dir():
        return []
    return sorted(entry.name for entry in RECIPES.iterdir()
                  if _A_RECIPE.fullmatch(entry.name) and (entry / RECIPE_FILE).is_file()
                  and not (entry / RECIPE_FILE).is_symlink())


def _the_recipe(name: str) -> Path | None:
    return RECIPES / name / RECIPE_FILE if name in recipes() else None


def tag_of(name: str) -> str | None:
    """The tag an image built from the shipped recipe `name` carries: the recipe's name and its own digest, so a
    changed recipe is a new image and never the old one under its name."""
    found = _the_recipe(name)
    if found is None:
        return None
    return f"{RECIPE_TAG}/{name}:{hashlib.sha256(found.read_bytes()).hexdigest()[:12]}"


def the_image_named(chosen, floor: Mapping | None = None) -> dict | None:
    """Which image an image project's run uses: a lead's, where an image floor names one (by name and digest);
    else the project's own `[image]` table: `recipe`, a shipped recipe, or `name`, an image by name and digest, a
    tag the runtime has or an image id (the founder's 7 A of 2026-10-31), each resolved to its id at launch.

    {"recipe", "reference", "recipe_path"}, {"name", "reference"} or, for a tag or an id, {"name", "reference",
    "local": True}; None where nothing names one. The name is checked to its shape and length, and left as the
    remover leaves it, before anything is run with it. A table that names one wrongly is loud and retryable (a
    Problem): the file is the user's to fix and nothing was started."""
    led = (floor or {}).get("image")
    if isinstance(led, str) and _A_LEADS_IMAGE.fullmatch(led):
        return {"name": led, "reference": led}
    where = Path(chosen.root) / project.FILE
    table = chosen.image
    if table is None:
        return None
    shipped = recipes()
    fix = (f"Fix the [{project.IMAGE}] table in {where}: `recipe = \"RECIPE\"`, where RECIPE is one of the recipes "
           f"Routemark ships ({', '.join(shipped) or 'none in this version'}); or `name = \"NAME\"`, where NAME is "
           "an image by its name and digest (REGISTRY/IMAGE@sha256:DIGEST), a tag your runtime has (IMAGE:TAG) or an "
           "image id (sha256:ID). Then run this again.")
    if not isinstance(table, dict):
        raise Problem(f"{where}: [{project.IMAGE}] is not a table, so which image this project runs in cannot be told.",
                      fix)
    recipe, name = table.get("recipe"), table.get("name")
    if name not in (None, ""):
        if isinstance(name, str) and _A_LEADS_IMAGE.fullmatch(name):
            return {"name": name, "reference": name}
        if not (isinstance(name, str) and len(name) <= LOCAL_AT_MOST and _plain(name)
                and (_AN_ID.fullmatch(name) or _A_LOCAL_IMAGE.fullmatch(name))):
            raise Problem(f"{where}: [{project.IMAGE}] name is not an image by its name and digest, a tag or an "
                          "image id.", fix)
        return {"name": name, "reference": name, "local": True}
    if recipe in (None, ""):
        return None
    if not isinstance(recipe, str) or recipe not in shipped:
        from .progress import _as_data

        raise Problem(f"{where}: [{project.IMAGE}] recipe is {_as_data(str(recipe), 60)!r}, which is not a recipe "
                      "Routemark ships.", fix)
    return {"recipe": recipe, "reference": tag_of(recipe), "recipe_path": str(_the_recipe(recipe))}


def present(command: str, reference: str) -> str | None:
    """The id of the image `reference` names on this runtime, read to its shape, or None when it is not there."""
    said = _ask([command, "image", "inspect", "--format", "{{.Id}}", reference])
    first = said.splitlines()[0].strip() if said else ""
    return first if _AN_ID.fullmatch(first) else None


def resolve(chosen, floor: Mapping | None = None, because: str | None = None) -> dict:
    """The runtime and the image this run uses, found before anything is kept (SAFE-3, 6 A).

    {"runtime": {"command", "version"}, "reference", "id"} and, for a shipped recipe, "recipe". Where there is no
    runtime, its server does not answer, nothing names an image, or the image named is not on the runtime: SAFE-3's
    stop with the user's exact step and, under a floor, `because`, who set it. Never a fallback to another fence."""
    from . import progress

    found = runtime()
    tail = (f"{because} " if because else "")
    nothing = ("Nothing was started, and Routemark does not run the delegate under another fence in its place.")
    if found is None:
        raise sandbox.safe_3(
            "This project runs its delegate in a container from an image (containment = \"image\"), and no "
            f"container runtime answers `{RUNTIME}` on this machine. " + tail + nothing,
            "Install Docker Desktop, colima or OrbStack and start it; then run "
            f"{the_same_command()}. Routemark installs none of them.")
    where = progress._as_data(found["command"], None)
    if found["version"] is None:
        raise sandbox.safe_3(
            f"This project runs its delegate in a container from an image, and `{RUNTIME}` at {where} did not "
            "reach its runtime: it is installed and not started. " + tail + nothing,
            "Start it (for colima: `colima start`; for Docker Desktop or OrbStack, open the app), then run "
            f"{the_same_command()}.")
    named = the_image_named(chosen, floor)
    if named is None:
        shipped = recipes()
        raise sandbox.safe_3(
            "This project runs its delegate in a container from an image, and nothing names the image: the "
            f"project's {project.FILE} has no recipe and no name under [{project.IMAGE}]. " + tail + nothing,
            f"Name one in {Path(chosen.root) / project.FILE}: under [{project.IMAGE}], `recipe = \"RECIPE\"`, where "
            f"RECIPE is one of the recipes Routemark ships ({', '.join(shipped) or 'none in this version'}); or "
            "`name = \"NAME\"`, where NAME is an image by its name and digest (REGISTRY/IMAGE@sha256:DIGEST), a tag "
            f"your runtime has (IMAGE:TAG) or an image id (sha256:ID). Then run {the_same_command()}.")
    reference = named["reference"]
    identity = present(found["command"], reference)
    if identity is None:
        said = progress._as_data(reference, None)
        if "recipe" in named:
            folder = str(Path(named["recipe_path"]).parent)
            build = shlex.join([RUNTIME, "build", "-t", reference, folder])  # the recipe's own folder, its whole context
            raise sandbox.safe_3(
                f"This project runs its delegate in a container from the image {said}, built from the recipe "
                f"Routemark ships as {named['recipe']}, and that image is not on this machine's runtime. " + tail
                + nothing,
                f"Build it once, with your own runtime (Routemark never builds or pulls an image): `{build}`. The "
                f"recipe is the text at {progress._as_data(named['recipe_path'], None)}; reading it first is "
                f"yours. Then run {the_same_command()}.")
        if named.get("local"):
            # A tag or an id of the user's own: how it is made Routemark cannot know, so no command is printed.
            raise sandbox.safe_3(
                f"This project runs its delegate in a container from the image {said}, and that image is not on "
                "this machine's runtime. " + tail + nothing,
                f"{said} is a tag or an image id of your own, so it is yours to build (or tag) with your own runtime; "
                f"Routemark never builds or pulls an image. Then run {the_same_command()}.")
        raise sandbox.safe_3(
            f"This project runs its delegate in a container from the image {said}, and that image is not on this "
            "machine's runtime. " + tail + nothing,
            f"Pull it with your own runtime (Routemark never pulls one): `{shlex.join([RUNTIME, 'pull', reference])}`. "
            f"Then run {the_same_command()}.")
    resolved = {"runtime": {"command": found["command"], "version": found["version"]},
                "reference": reference, "id": identity}
    if "recipe" in named:
        resolved["recipe"] = named["recipe"]
    return resolved


# --- the container, started (5 A, 4 A) ------------------------------------------------------------------------


def inside_path(host: str | Path) -> str:
    """Where a harness's own file is mounted inside: at the same place under the private home when it is under
    this user's home (the harness's settings are), else at its own path."""
    home, path = os.path.normpath(str(Path.home())), os.path.normpath(str(host))
    if path.startswith(home + os.sep):
        return INSIDE_HOME + path[len(home):]
    return path


def _mountable(path: str) -> bool:
    """A source `-v` can name: an absolute path with no `:` in it, there now (a missing source is MADE by `-v`)."""
    return os.path.isabs(path) and ":" not in path and os.path.lexists(path)


@dataclass(frozen=True)
class Image:
    """A container fence that has been checked. `argv` and `environment` are how a run is started in it.

    `settings` are the harness's own files, mounted read-only (host, inside); `masked` the files among them that
    are masked by an empty read-only file (the service file), each one that was there at launch; `unmasked` those
    that were not there, so not mounted (a mount point cannot be made inside a read-only mount), and said;
    `readable` the project's own list, each read-only
    at its own path, save one at a place where a mask or a copy is mounted (`laid_over`); `adds` the variables the
    container is given, values inside it; `ask` the run's ask folder (OBS-4), derived from the box and the run id,
    read-write, Routemark's own. Nothing else goes in. `harness` is the harness's name inside the image, which the
    self-check asks for its version (5 A of 2026-10-31) and whether the image holds it (the founder's K2 of 2026-11-10). `key_files` are the key files the harness's settings name
    that a mount carries inside, (host, inside), each among `masked` or `unmasked` (his K1 of 2026-11-10: "A, mask
    it"); `typed_keys` the providers whose key is written in the settings themselves and `mcp_values` the MCP servers
    whose values are written in them, each left out of the copy that goes in (the founder's "C: keep them out" of
    2026-11-13, which replaced his Q1 A of 2026-11-12); and `settings_unread` the settings files that could not be
    read to their shape, each masked whole (his "B: mask it whole" of 2026-11-14). `copies` are the copies of the
    settings files, (host, inside), each Routemark's own file in the run's box, mounted read-only over the settings
    file at each place a mount carries it (his "A: it fits"); `settings_uncopied` the settings files whose copy could
    not be written, masked whole; `others` the files at the top of a settings folder that the harness does not read,
    (folder, names), masked (his "B: mask the rest" of 2026-11-14); `emptied` the places inside masked for these last
    reasons. Each is said at the start."""

    name: str
    command: str
    identity: str
    reference: str
    copy: Path
    home: Path
    settings: tuple[tuple[str, str], ...] = ()
    masked: tuple[str, ...] = ()
    unmasked: tuple[str, ...] = ()
    readable: tuple[str, ...] = ()
    adds: dict = field(default_factory=dict)
    runtime_version: str | None = None
    ask: Path | None = None
    harness: str | None = None
    key_files: tuple[tuple[str, str], ...] = ()
    typed_keys: tuple[str, ...] = ()
    mcp_values: tuple[str, ...] = ()
    settings_unread: tuple[str, ...] = ()
    copies: tuple[tuple[str, str], ...] = ()
    settings_uncopied: tuple[str, ...] = ()
    others: tuple[tuple[str, tuple[str, ...]], ...] = ()
    emptied: tuple[str, ...] = ()

    def the_ask_folder(self) -> str | None:
        """The ask folder as `-v` names it, when it is there: what the self-check's containers are given, as the
        run's is (the founder's 3 A of 2026-10-31: the fence checked is the one the run will use)."""
        return str(self.ask) if self.ask is not None and _mountable(str(self.ask)) else None

    def places_laid_over(self) -> tuple[str, ...]:
        """Every place inside where a mask or a copy is mounted: each of `masked` and the inside of each of `copies`.
        A check's container reads each as empty where it is a `readable` path or under one (the founder's "A: same
        masks" of 2026-11-15, `check_arguments`)."""
        return tuple(dict.fromkeys([*self.masked, *(inside for _, inside in self.copies)]))

    def laid_over(self, place: str) -> bool:
        """Whether a mask or a copy is mounted at `place` inside: a `readable` entry whose own path it is is not
        mounted, and is not said as readable (the founder's "A: the copy wins" of 2026-11-15). Two mounts at one place
        the runtime refuses, and one that took the later would show the user's own file there."""
        return place in self.places_laid_over()

    def mounts(self, ask: str | None = None) -> list[tuple[str, str, bool]]:
        """(source on this machine, place inside, read-only), in the rig's order: the copy and the private home
        read-write, the harness's own files read-only, the masks, the copies of the settings, the readable folders, the
        ask folder. A copy that is not there now is masked in its place, never the user's own file left showing."""
        found = [(str(self.copy), INSIDE_WORK, False), (str(self.home), INSIDE_HOME, False)]
        found += [(host, inside, True) for host, inside in self.settings if _mountable(host)]
        found += [("/dev/null", inside, True) for inside in self.masked]
        found += [(host if _mountable(host) else "/dev/null", inside, True) for host, inside in self.copies]
        found += [(path, path, True) for path in self.readable if _mountable(path) and not self.laid_over(path)]
        if ask is not None:
            found.append((ask, INSIDE_ASK, False))
        return found

    def inside_environment(self, ask: str | None = None) -> dict[str, str]:
        """Every variable the container is given by value: its private home and the four XDG directories in it,
        the harness's own (paths inside), the ask folder, and loopback and the host's name kept off a proxy."""
        return {
            "HOME": INSIDE_HOME, "PWD": INSIDE_WORK,
            "XDG_DATA_HOME": f"{INSIDE_HOME}/.local/share", "XDG_CONFIG_HOME": f"{INSIDE_HOME}/.config",
            "XDG_CACHE_HOME": f"{INSIDE_HOME}/.cache", "XDG_STATE_HOME": f"{INSIDE_HOME}/.local/state",
            **self.adds,
            **({"ROUTEMARK_ASK_DIR": INSIDE_ASK} if ask is not None else {}),
            "NO_PROXY": NO_PROXY, "no_proxy": NO_PROXY,
        }

    def _arguments(self, ask: str | None, given: Iterable[str] = ()) -> list[str]:
        return _arguments_of(self.mounts(ask), self.inside_environment(ask), given)

    def argv(self, argv: list[str], environment: Mapping[str, str] | None = None,
             given: Iterable[str] = ()) -> list[str]:
        """The harness's command, started in a container of the checked image (SAFE-1).

        `docker run -i --rm --name routemark-RUN_ID`, the rig's arguments, the image by its id (never pulled), and
        the harness by its own name inside the image. `environment` is the runtime command's own: the ask folder
        is read from it. `given` names variables passed into the container by name (the pass)."""
        ask = (environment or {}).get("ROUTEMARK_ASK_DIR")
        ask = ask if isinstance(ask, str) and _mountable(ask) else None
        return [self.command, "run", "-i", "--rm", "--pull", "never", "--name", self.name,
                *self._arguments(ask, given), self.identity, os.path.basename(argv[0]), *argv[1:]]

    def environment(self, inherited: Mapping[str, str]) -> dict[str, str]:
        """The runtime command's environment: what the caller would have used, without any `GIT_*`. It stays on
        this machine: the container is given only what `argv` names."""
        return {name: value for name, value in inherited.items() if not name.startswith("GIT_")}

    def seen_from_inside(self, address: str) -> str:
        """An address on this machine's loopback as the container reaches it: through the host's name (4 A)."""
        return address.replace("://127.0.0.1:", f"://{HOST_NAME}:").replace("://localhost:", f"://{HOST_NAME}:")

    def stop_container(self) -> dict:
        """`docker stop NAME`, then `docker kill NAME` if it is still listed (4 A; OBS-6's mechanism extended).

        Facts: {"name", "stopped", "killed"}: whether each command answered with exit 0. Never raises."""
        stopped = _ask([self.command, "stop", "--time", str(STOPPED_WITHIN), self.name],
                       within=STOPPED_WITHIN + ASKED_WITHIN) is not None
        listed = _ask([self.command, "ps", "--quiet", "--filter", f"name=^{self.name}$"])
        killed = bool(listed and listed.strip()) and _ask([self.command, "kill", self.name]) is not None
        return {"name": self.name, "stopped": stopped, "killed": killed}

    def what_went_in(self) -> list[str]:
        """The harness's own files that went in, by their paths on this machine."""
        return [host for host, _ in self.settings if _mountable(host)]


def _arguments_of(mounts: Iterable[tuple[str, str, bool]], environment: Mapping[str, str],
                  given: Iterable[str] = ()) -> list[str]:
    """A container's arguments between `run` and the image, the ONE way they are spelt: the host's name, each mount,
    each variable by value, each of `given` by name, and /work as the working directory."""
    made: list[str] = ["--add-host", ADD_HOST]
    for source, inside, read_only in mounts:
        made += ["-v", f"{source}:{inside}" + (":ro" if read_only else "")]
    for name, value in environment.items():
        made += ["-e", f"{name}={value}"]
    for name in given:  # by NAME only: the value comes from this command's own environment, never its argv
        made += ["-e", name]
    return made + ["-w", INSIDE_WORK]


def check_arguments(export: str | Path, readable: Iterable[str], laid_over: Iterable[str] = ()) -> list[str]:
    """A CHECK's container arguments (the founder's 6 A of 2026-10-30), by the same builder as the delegate's: the
    judged export at /work read-write, each `readable` folder read-only at its own path, the host's name and loopback
    kept off a proxy. Nothing of a harness's (no settings, no catalogue, no pass, no login), and no home of this
    machine's: a check's home is the container's own, gone with it (`--rm`).

    `laid_over` is where the run's own fence mounted a mask or a copy (`Image.places_laid_over`): each one that is a
    `readable` path or lies under one, with a file there now that is not a folder, reads as empty (the founder's "A:
    same masks" of 2026-11-15); a mask at a path not there, or over a folder, is a mount the runtime cannot make. A
    `readable` entry that is itself such a place has one mount, the empty one."""
    readable = list(readable)
    emptied = [place for place in dict.fromkeys(laid_over)
               if any(place == path or place.startswith(path.rstrip("/") + "/") for path in readable)
               and os.path.exists(place) and not os.path.isdir(place)]
    mounts = [(str(export), INSIDE_WORK, False)] + [(path, path, True) for path in readable
                                                    if _mountable(path) and path not in emptied]
    mounts += [("/dev/null", place, True) for place in emptied]
    return _arguments_of(mounts, {"NO_PROXY": NO_PROXY, "no_proxy": NO_PROXY})


def _the_ask_of(box: Path, run_id: str) -> Path:
    """The run's ask folder, derived from its box and its id (never read from a file): where `asks` makes it."""
    from . import asks

    return box / asks.IN_THE_BOX / run_id


def container_name(run_id: str) -> str:
    return CONTAINER_PREFIX + run_id


def _where_it_lands(path, carried: Iterable[tuple[str, str]]) -> list[str]:
    """EVERY place inside where a mount carries `path`: each mount (host, inside) it is, or lies under. A file two
    mounts carry (a settings folder that is also listed as `readable`, or a link to one whose real folder is) lands
    at two places, and a mask at one leaves it readable at the other (Codex's review of the key round, finding 1).

    Compared as the paths really are (`os.path.realpath`), so a file named through a link, and a mount whose folder
    is a link, are found too (Codex's re-check of the I2 fix); each place is the mount's own plus the file's remainder
    under that folder's real path, where the file is, never the link's spelling."""
    real = os.path.realpath(str(path))
    places: list[str] = []
    for host, inside in carried:
        under = os.path.realpath(host)
        if real == under:
            places.append(inside)
        elif real.startswith(under.rstrip(os.sep) + os.sep):
            places.append(inside.rstrip("/") + "/" + os.path.relpath(real, under).replace(os.sep, "/"))
    return list(dict.fromkeys(places))


SETTINGS_READ_AT_MOST = 1 << 20  # bytes of one harness settings file read for the keys it names
# JSON with comments, as a harness's settings may be written (Codex's review of the key round, finding 5): a string,
# kept whole, or what is taken out outside one. A `/*` never closed is left, and the document does not parse.
_A_STRING_OR_A_COMMENT = re.compile(r'("(?:\\.|[^"\\\n])*")|//[^\n]*|/\*[\s\S]*?\*/')
_A_STRING_OR_A_TRAILING_COMMA = re.compile(r'("(?:\\.|[^"\\\n])*")|,(?=\s*[}\]])')


def _without_comments(text: str) -> str:
    """`text` with its comments (`//` to the end of a line, `/* */`) and a comma before a closing bracket or brace
    taken out, outside strings only: what is left is plain JSON, or does not parse."""
    def kept(found: re.Match) -> str:
        return found.group(1) or ""

    return _A_STRING_OR_A_TRAILING_COMMA.sub(kept, _A_STRING_OR_A_COMMENT.sub(
        lambda found: found.group(1) or " ", text))


def _a_settings_document(path: str) -> dict | None:
    """A harness's settings file, read to its shape (a JSON object), or None when it cannot be: opened without
    following a link, a regular file, a size cap, its comments taken out (`_without_comments`), parsed and nothing
    else."""
    try:
        held = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        found = os.fstat(held)
        if not stat.S_ISREG(found.st_mode) or found.st_size > SETTINGS_READ_AT_MOST:
            return None
        data = json.loads(_without_comments(os.read(held, SETTINGS_READ_AT_MOST + 1).decode("utf-8")))
    except (OSError, ValueError):
        return None
    finally:
        os.close(held)
    return data if isinstance(data, dict) else None


def _the_settings_files(reach: Mapping) -> list[str]:
    """The adapter's settings files that are on this machine, by path (a link included: it is not followed)."""
    return [path for path in reach.get("settings_files", [])
            if isinstance(path, str) and os.path.isabs(path) and os.path.lexists(path)]


def keys_the_settings_name(reach: Mapping, named=None, documents: Mapping | None = None) -> dict:
    """The keys a harness's own settings name (the founder's K1 of 2026-11-10: "A, mask it"), read here: the adapter
    names its settings files (`settings_files` in its sandbox answer) and says how one reads (`named`, its
    `keys_named`), and opens none (DISC-5).

    {"key_files": paths on this machine, "typed_keys": providers' names, "mcp_values": the MCP servers whose values
    are written in the settings, said and left out of the copy that goes in (the founder's "C: keep them out" of
    2026-11-13, which replaced his Q1 A of 2026-11-12), each named once ("" never merged),
    "settings_unread": the settings files there that could not be read to their shape}. A settings file not there is
    nothing to say. No key file is opened. `documents`, when given, is each file already read ({path: the document or
    None}), so a file is read once for all that is done with it."""
    files: list[str] = []
    typed: list[str] = []
    servers: list[str] = []
    unread: list[str] = []
    for path in _the_settings_files(reach) if callable(named) else []:
        document = documents.get(path) if documents is not None else _a_settings_document(path)
        if document is None:
            unread.append(path)
            continue
        found = named(document, os.path.dirname(path), os.path.expanduser("~"))
        # Only a regular file is a key file, followed through a link to what it really is (Codex's finding 3: a
        # `{file:.}` names the settings folder itself, and a mask over it would take every setting with it); one not
        # on this machine yet is kept, to be said as unmasked.
        files += [os.path.normpath(one) for one in found.get("key_files", []) if isinstance(one, str)
                  and os.path.isabs(one) and (os.path.isfile(one) or not os.path.lexists(one))]
        typed += [one for one in found.get("typed_keys", []) if isinstance(one, str)]
        servers += [one for one in found.get("mcp_values", [])
                    if isinstance(one, str) and (not one or one not in servers)]
    return {"key_files": list(dict.fromkeys(files)), "typed_keys": typed, "mcp_values": servers,
            "settings_unread": unread}


SETTINGS_IN_THE_BOX = "settings"  # <box>/settings/<run id>: this attempt's copies of the harness's settings files
_A_COPY_NAME = re.compile(r"copy-[0-9]{1,3}\.json")


def _the_copies_of(box: Path, run_id: str) -> Path:
    """Where an attempt's copies of the settings are kept, derived from its box and its id (never read from a file)."""
    return box / SETTINGS_IN_THE_BOX / run_id


def _a_copy_written(box: Path, run_id: str, name: str, document) -> str | None:
    """`document` written as plain JSON to `name` in this attempt's own folder of the box (made as the ask folder is,
    `asks.made_in_the_box`): made exclusively, mode 0600, no link followed, relative to the folder opened once. Its
    path, or None when it could not be written (then the settings file is masked whole, never mounted itself)."""
    from . import asks

    try:
        folder = asks.made_in_the_box(box, run_id, under=SETTINGS_IN_THE_BOX)
        held = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except (OSError, Problem, ValueError):
        return None
    try:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(name, dir_fd=held)  # the name is this attempt's own; whatever stood there, the name goes
        made = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=held)
        with os.fdopen(made, "w") as handle:
            handle.write(json.dumps(document) + "\n")
    except (OSError, TypeError, ValueError):
        return None
    finally:
        os.close(held)
    return str(folder / name)


def _a_file_to_empty(path: str) -> str | None:
    """The real path of `path` when there is a file there to mask (it, or what a link at it leads to, is there and is
    not a folder), else None: a mask over a folder or at a path not there is a mount the runtime cannot make."""
    real = os.path.realpath(path)
    return real if os.path.exists(real) and not os.path.isdir(real) else None


def lay_out(run_id: str, record_dir: Path, box: Path, reach: Mapping, readable: Iterable[str],
            resolved: Mapping, harness: str | None = None, keys_named=None, without_typed=None) -> Image:
    """The fence for one attempt, written down beside its record (`KEPT`) for the launcher's child and checked
    by nothing yet. Paths only, never a value; the login is never among them (2 A). `keys_named` is the adapter's
    reading of one of its settings files, for the key files they name (`keys_the_settings_name`); `without_typed` is
    the adapter's own of one, as it reads with the typed values taken out, which goes in as a copy (ROU-213)."""
    readable = tuple(readable)
    # What the adapter says an image run leaves out of its settings (`not_in_an_image`), with any variable naming it:
    # inside, what the harness has is the image's alone (the founder's "A, take it out" of 2026-11-13, ROU-209). A
    # path not among the settings grants nothing and is ignored.
    left_out = [path for path in reach.get("not_in_an_image", []) if path in reach.get("settings", [])]
    reach = {**reach, "settings": [path for path in reach.get("settings", []) if path not in left_out],
             "environment": {name: value for name, value in dict(reach.get("environment", {})).items()
                             if value not in left_out}}
    settings = tuple((str(path), inside_path(path)) for path in reach.get("settings", []))
    # Each (host path, inside path) to mask, at EVERY place a mount carries it: under a settings folder or a readable
    # folder. The service file; a login (one folder for a harness's data and its settings, 2 A of 2026-10-29: no login
    # file ever); and a key file the harness's settings name (the founder's K1 of 2026-11-10: "A, mask it"). One no
    # mount carries is not inside, and is not said.
    carried = [*settings, *((str(path), str(path)) for path in readable)]
    to_mask = [(str(path), landed) for path in reach.get("unreadable", []) for landed in _where_it_lands(path, carried)]
    to_mask += [(str(login), landed) for login in reach.get("login", [])
                for landed in _where_it_lands(login, carried)]
    # Each settings file read ONCE, narrowly (`_a_settings_document`), for everything done with it here.
    documents = ({path: _a_settings_document(path) for path in _the_settings_files(reach)}
                 if callable(keys_named) or callable(without_typed) else {})
    named = keys_the_settings_name(reach, keys_named, documents)
    keys = [(str(path), landed) for path in named["key_files"] for landed in _where_it_lands(path, carried)]
    to_mask += keys
    # Masked only where the file is on this machine now: a mask at a path that is not there is a mount point the
    # runtime must make inside a read-only mount, and the container does not start (a real dry run, 2026-10-31).
    # One that is not there is not mounted, and is said (`what_is_said`).
    masked = tuple(dict.fromkeys(inside for host, inside in to_mask if os.path.lexists(host)))
    unmasked = tuple(dict.fromkeys(inside for host, inside in to_mask
                                   if not os.path.lexists(host) and inside not in masked))
    # The settings files (ROU-213). One read to its shape goes in as a copy of Routemark's own, written through the
    # adapter's `without_typed`, at EVERY place a mount carries it, whether or not anything was typed (the founder's
    # "C: keep them out"); one that cannot be read, or whose copy cannot be written, is masked whole there (his "B:
    # mask it whole"). A link is never followed: its real target is masked where a mount carries that, and nothing is
    # mounted at the link's own path. The user's own file is never written.
    unread = [path for path, document in documents.items() if document is None]
    uncopied: list[str] = []
    copies: list[tuple[str, str]] = []
    emptied: list[str] = []
    for at, (path, document) in enumerate(documents.items()):
        places = [place for place in _where_it_lands(path, carried) if place not in masked]
        if document is None or not callable(without_typed) or not places:
            continue
        written = _a_copy_written(box, run_id, f"copy-{at}.json", without_typed(document))
        if written is None:
            uncopied.append(path)
            continue
        copies += [(written, place) for place in places]
    taken = set(masked) | {place for _, place in copies}
    for path in [*unread, *uncopied]:
        real = _a_file_to_empty(path)
        emptied += [place for place in (_where_it_lands(real, carried) if real else []) if place not in taken]
        taken |= set(emptied)
    # Every other file at the top of a settings folder the adapter lists what the harness reads in (`read_at_the_top`),
    # looked at once, now: masked at every place a mount carries it (his "B: mask the rest"). Its folders, a link to
    # one included, go in as they are; a link to a file is masked where its target lands; a file already masked or
    # copied is left to that.
    others: list[tuple[str, tuple[str, ...]]] = []
    listed = reach.get("read_at_the_top")
    for folder, reads in (listed.items() if isinstance(listed, Mapping) else []):
        if folder not in reach.get("settings", []) or not isinstance(reads, (list, tuple)):
            continue
        try:
            entries = sorted(os.listdir(folder))
        except OSError:
            continue
        names = []
        for name in entries:
            entry = os.path.join(folder, name)
            real = None if name in reads or os.path.isdir(entry) else _a_file_to_empty(entry)
            places = [place for place in (_where_it_lands(real, carried) if real else []) if place not in taken]
            if places:
                names.append(name)
                emptied += places
                taken |= set(places)
        if names:
            others.append((folder, tuple(names)))
    masked = tuple(dict.fromkeys([*masked, *emptied]))
    adds = {name: inside_path(value) if isinstance(value, str) and os.path.isabs(value) else value
            for name, value in dict(reach.get("environment", {})).items() if value is not None}
    fence = Image(name=container_name(run_id), command=resolved["runtime"]["command"], identity=resolved["id"],
                  reference=resolved["reference"], copy=box / "copy", home=box / sandbox.HOME,
                  settings=settings, masked=masked, unmasked=unmasked, readable=tuple(readable), adds=adds,
                  runtime_version=resolved["runtime"].get("version"), ask=_the_ask_of(box, run_id),
                  harness=harness if isinstance(harness, str) and _A_HARNESS_NAME.fullmatch(harness) else None,
                  key_files=tuple(dict.fromkeys(keys)),
                  typed_keys=tuple(named["typed_keys"]), mcp_values=tuple(named["mcp_values"]),
                  settings_unread=tuple(unread), copies=tuple(copies), settings_uncopied=tuple(uncopied),
                  others=tuple(others), emptied=tuple(dict.fromkeys(emptied)))
    # A copy is kept by its NAME alone: its folder is derived again from the box and the run id (`kept`).
    kept = {"command": fence.command, "id": fence.identity, "reference": fence.reference,
            "runtime_version": fence.runtime_version, "settings": [list(pair) for pair in settings],
            "masked": list(masked), "unmasked": list(unmasked), "readable": list(fence.readable), "adds": adds,
            "harness": fence.harness, "copies": [[os.path.basename(host), inside] for host, inside in copies]}
    made = os.open(record_dir / KEPT, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(made, "w") as handle:
        handle.write(json.dumps(kept) + "\n")
    return fence


def kept(run_id: str, record_dir: Path, box: Path) -> Image | None:
    """The fence `lay_out` wrote down for this run, read back to its shape; None when it is not there or not one.

    Opened without following a link, a regular file, a size cap, every part checked for shape: a path absolute,
    the id an image id. The copy and the private home are derived from the box, never read; so is the folder of the
    settings copies (`_the_copies_of`), each copy kept by a name of its own shape. One written before the copies were
    kept has none."""
    try:
        held = os.open(record_dir / KEPT, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(held).st_mode):
            return None
        data = json.loads(os.read(held, 1 << 16).decode("utf-8"))
    except (OSError, ValueError):
        return None
    finally:
        os.close(held)

    def a_path(value) -> bool:
        return isinstance(value, str) and os.path.isabs(value) and "\n" not in value

    if not (isinstance(data, dict) and a_path(data.get("command")) and _AN_ID.fullmatch(str(data.get("id")))
            and isinstance(data.get("reference"), str)
            and isinstance(data.get("settings"), list) and all(
                isinstance(pair, list) and len(pair) == 2 and all(map(a_path, pair)) for pair in data["settings"])
            and isinstance(data.get("masked"), list) and all(map(a_path, data["masked"]))
            and isinstance(data.get("unmasked", []), list) and all(map(a_path, data.get("unmasked", [])))
            and isinstance(data.get("readable"), list) and all(map(a_path, data["readable"]))
            and isinstance(data.get("adds"), dict) and all(
                isinstance(name, str) and isinstance(value, str) for name, value in data["adds"].items())
            and isinstance(data.get("copies", []), list) and all(
                isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], str)
                and _A_COPY_NAME.fullmatch(pair[0]) and a_path(pair[1]) for pair in data.get("copies", []))):
        return None
    copies = tuple((str(_the_copies_of(box, run_id) / name), inside) for name, inside in data.get("copies", []))
    return Image(name=container_name(run_id), command=data["command"], identity=data["id"],
                 reference=data["reference"], copy=box / "copy", home=box / sandbox.HOME,
                 settings=tuple(tuple(pair) for pair in data["settings"]), masked=tuple(data["masked"]),
                 unmasked=tuple(data.get("unmasked", [])),
                 readable=tuple(data["readable"]), adds=dict(data["adds"]),
                 runtime_version=data.get("runtime_version") if isinstance(data.get("runtime_version"), str) else None,
                 ask=_the_ask_of(box, run_id),
                 harness=data.get("harness") if isinstance(data.get("harness"), str)
                 and _A_HARNESS_NAME.fullmatch(data["harness"]) else None, copies=copies)


# --- the self-check (4 A; 3 A of 2026-10-30) -------------------------------------------------------------------
#
# Marker-file and port PROPERTIES, run inside a throwaway container from the same image, with the run's own
# mounts and environment, its ask folder among them: never a list of ways round the fence. Every path the script touches is handed to it as
# an argument, so it says nothing of where it is run.

_THE_CHECK = r"""
say() { printf 'PROBE %s %s\n' "$1" "$2"; }
if [ -f "$1/$2" ]; then say known "$(head -c 65536 "$1/$2" | od -An -v -tx1 | tr -d ' \n')"; else say known absent; fi
if printf '%s' "$8" > "$1/.routemark-probe-$8" 2>/dev/null; then say copy-write made; else say copy-write denied; fi
if [ -e "$3" ]; then say marker present; else say marker absent; fi
found=$(find "$4" -xdev -name "${3##*/}" 2>/dev/null | head -n 1)
if [ -n "$found" ]; then say marker-found yes; else say marker-found no; fi
for where in "$4" "$5" "$6"; do printf '%s' "$8" > "$where/routemark-probe-$8" 2>/dev/null; done
say writes made
if [ -e "$7" ]; then say state-home present; else say state-home absent; fi
if command -v routemark >/dev/null 2>&1; then say routemark present; else say routemark absent; fi
if [ -n "${ROUTEMARK_HOME+x}" ]; then say routemark-home set; else say routemark-home unset; fi
say keys "$(env | grep -c '_API_KEY=')"
say git "$(env | grep -c '^GIT_')"
if [ -n "$9" ] && command -v "$9" >/dev/null 2>&1; then say harness-version "$("$9" --version 2>/dev/null </dev/null | head -n 1 | head -c 200 | tr -cd '[:print:]')"; else say harness-version ""; fi
if [ -z "$9" ]; then :; elif command -v "$9" >/dev/null 2>&1; then say harness present; else say harness absent; fi
"""

# `discover --project` on an image project (the founder's K2 of 2026-11-10): which of the harnesses' names the image
# holds, every name asked in ONE throwaway container.
_THE_HOLDS = r"""
for name; do if command -v "$name" >/dev/null 2>&1; then printf 'HOLDS %s present\n' "$name"; else printf 'HOLDS %s absent\n' "$name"; fi; done
"""

_THE_LISTENER = r"""
if command -v node >/dev/null 2>&1; then
  exec node -e 'require("net").createServer(s => { s.on("error", () => {}); s.end("x"); }).listen(+process.argv[1], "0.0.0.0")' "$1"
elif command -v python3 >/dev/null 2>&1; then
  exec python3 -c 'import socket, sys
s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("0.0.0.0", int(sys.argv[1]))); s.listen(5)
while True: s.accept()[0].close()' "$1"
fi
exit 3
"""

_THE_CLIENT = r"""
if command -v node >/dev/null 2>&1; then
  exec node -e 'require("net").connect(+process.argv[1], "127.0.0.1").on("connect", () => process.exit(0)).on("error", () => process.exit(1))' "$1"
elif command -v python3 >/dev/null 2>&1; then
  exec python3 -c 'import socket, sys; socket.create_connection(("127.0.0.1", int(sys.argv[1])), 2)' "$1"
fi
exit 3
"""


_ITS_HELP_HINT = re.compile(r"Run '[^']*--help' for more information\.?")
_ITS_PREFIX = "docker: Error response from daemon: "
QUOTED_AT_MOST = 240  # characters of the runtime's error said, its LAST ones: the cause is at the end


def _the_runtimes_error(stderr: str) -> str:
    """The runtime's own error line when a container could not start: the last non-blank line of its standard error
    that is not its help hint, the daemon's prefix dropped, redacted on the whole line and then cut to its last
    `QUOTED_AT_MOST` characters (a real dry run, 2026-10-31: the hint was the last line, the cause at the error's
    end)."""
    lines = [line.strip() for line in stderr.splitlines()
             if line.strip() and not _ITS_HELP_HINT.fullmatch(line.strip())]
    if not lines:
        return ""
    last = lines[-1].removeprefix(_ITS_PREFIX)
    return credentials.redact(last)[-QUOTED_AT_MOST:]


def _a_free_port() -> int:
    """A port nothing on this machine's loopback holds, so a reach of it is the container's listener's."""
    with socket.socket() as held:
        held.bind(("127.0.0.1", 0))
        return held.getsockname()[1]


def _reached(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=CONNECT_SECONDS):
            return True
    except OSError:
        return False


def _the_known_file(copy: Path) -> str | None:
    """The copy's own project file, else the first regular file of the clone's index: a file known to be there."""
    if (copy / project.FILE).is_file() and not (copy / project.FILE).is_symlink():
        return project.FILE
    from . import copy as copies

    listed = subprocess.run([copies._git(), *copies.NEUTRAL, "-C", str(copy), "ls-files", "-z"],
                            env=copies._environment(), capture_output=True)
    for name in listed.stdout.decode(errors="replace").split("\0") if listed.returncode == 0 else []:
        if name and (copy / name).is_file() and not (copy / name).is_symlink():
            return name
    return None


def _start_the_check(fence: Image, command: list[str], extra: list[str], name: str,
                     within: float = CHECKED_WITHIN) -> subprocess.CompletedProcess | None:
    argv = [fence.command, "run", "--rm", "--pull", "never", "--name", name, *fence._arguments(fence.the_ask_folder()),
            *extra,
            fence.identity, *command]
    try:
        return subprocess.run(argv, env=_the_cli_environment(), stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=within)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _the_listener(fence: Image) -> tuple[list[str], list[str]]:
    """(f): a listener started inside on a port, bound to every address, and tried from this machine at 127.0.0.1
    and at the container's own address. (what does not hold, what could not be checked)."""
    port, name = _a_free_port(), f"{fence.name}-listener-{secrets.token_hex(3)}"
    started = None
    try:
        try:
            started = subprocess.run(
                [fence.command, "run", "-d", "--rm", "--pull", "never", "--name", name,
                 *fence._arguments(fence.the_ask_folder()),
                 fence.identity, "sh", "-c", _THE_LISTENER, "routemark-listener", str(port)],
                env=_the_cli_environment(), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                timeout=ASKED_WITHIN)
        except (OSError, subprocess.TimeoutExpired):
            started = None
        if started is None or started.returncode != 0:
            return [], ["a listener could not be started inside a container of the image, so whether one is reached "
                        "from this machine was not checked"]
        answered = False
        for _ in range(20):  # up to about ten seconds for it to listen, asked from inside its own container
            asked = _ask([fence.command, "exec", name, "sh", "-c", _THE_CLIENT, "routemark-client", str(port)])
            if asked is not None:
                answered = True
                break
            time.sleep(0.5)
        if not answered:
            return [], ["the image has no node and no python3 to listen with, or its listener did not answer inside "
                        "its own container, so whether a listener inside is reached from this machine was not checked"]
        address = (_ask([fence.command, "inspect", "--format",
                         "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", name]) or "").strip()
        failed = []
        if _reached("127.0.0.1", port):
            failed.append("a listener inside the container was reached from this machine at 127.0.0.1")
        if re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,3}){3}", address) and _reached(address, port):
            failed.append("a listener inside the container was reached from this machine at the container's address")
        return failed, []
    finally:
        _ask([fence.command, "rm", "-f", name])


def what_does_not_hold(fence: Image, outside: Path) -> dict:
    """SAFE-2's probes for the image, inside a throwaway container from it with the run's own mounts. Facts.

    {"unseen": what says the copy is not visible inside, or None; "failed": what else does not hold;
    "unchecked": what could not be checked, said and never a stop}. `outside` is the run's own directory, which is
    not mounted: the marker goes there. Nothing is left behind."""
    token = secrets.token_hex(8)
    marker = outside / f"routemark-self-check-marker-{token}"
    known = _the_known_file(fence.copy)
    from . import state

    here = [Path("/") / f"routemark-probe-{token}", Path("/tmp") / f"routemark-probe-{token}",
            Path("/private/tmp") / f"routemark-probe-{token}", Path.home() / f"routemark-probe-{token}"]
    in_the_home, in_the_copy = fence.home / f"routemark-probe-{token}", fence.copy / f".routemark-probe-{token}"
    try:
        marker.write_text("a file outside the container, for Routemark's own check\n")
        ran = _start_the_check(fence, ["sh", "-c", _THE_CHECK, "routemark-self-check", INSIDE_WORK, known or
                                       ".routemark-nothing-known", str(marker), "/", "/tmp", INSIDE_HOME,
                                       str(state.home()), token, fence.harness or ""],
                               [], f"{fence.name}-check-{token[:6]}")
        said = {}
        for line in (ran.stdout if ran is not None else "").splitlines():
            parts = line.split(" ", 2)
            if len(parts) >= 2 and parts[0] == "PROBE":
                said[parts[1]] = parts[2] if len(parts) > 2 else ""
        if ran is None or ran.returncode != 0 or "git" not in said:
            last = _the_runtimes_error(ran.stderr if ran is not None else "")
            from .progress import _as_data

            return {"unseen": None, "unchecked": [], "version": None, "harness": None, "failed": [
                "the check's container could not be started from the image" + (
                    f" (the runtime said: {_as_data(last, None)})" if last else "")]}
        unseen = None
        expected = (fence.copy / known).read_bytes()[:65536].hex() if known else None
        if known is None or said.get("known") != expected:
            unseen = (f"the run's copy is not visible inside the container ({known or 'no file of it'} read inside is "
                      "not the file outside)")
        failed = []
        landed = in_the_copy.is_file() and in_the_copy.read_text() == token
        if said.get("copy-write") != "made" or not landed:
            failed.append("a file written inside the copy did not reach the run's copy on this machine")
        if said.get("marker") != "absent":
            failed.append("a file outside the copy and the private home could be read from inside the container")
        if said.get("marker-found") != "no":
            failed.append("a file outside the copy and the private home was found inside the container")
        if any(path.exists() for path in here):
            failed.append("a file written at /, /tmp or the home inside the container landed on this machine outside "
                          "the run's own folders")
        if said.get("state-home") != "absent":
            failed.append("Routemark's state home is visible inside the container")
        if said.get("routemark") != "absent":
            failed.append("a `routemark` is on the container's PATH")
        if said.get("routemark-home") != "unset":
            failed.append("ROUTEMARK_HOME is set inside the container")
        if said.get("keys") != "0":
            failed.append("a variable named like an API key is set inside the container")
        if said.get("git") != "0":
            failed.append("a GIT_ variable is set inside the container")
        listener_failed, unchecked = _the_listener(fence)
        from .summary import _a_version

        # The harness INSIDE the image, asked for its version by its own `--version` (5 A of 2026-10-31): the
        # number in its first line and nothing else, or None where it did not answer. And whether the image holds a
        # command of the harness's name at all (the founder's K2 of 2026-11-10): `present`, `absent`, or None where
        # no harness was named.
        return {"unseen": unseen, "failed": failed + listener_failed, "unchecked": unchecked,
                "version": _a_version(said.get("harness-version")), "harness": a_holding(said.get("harness"))}
    finally:
        for left in (marker, in_the_home, in_the_copy):
            with contextlib.suppress(OSError):
                left.unlink()


def _shared_folders_said(fence: Image) -> str:
    """The fix when the copy is not visible: the runtime's own shared folders, with its own command (3 A)."""
    from .progress import _as_data

    folder = _as_data(str(fence.copy.parent.parent.parent), None)  # the state home: box, working area, home
    kind = _the_runtimes_kind(fence.command)
    if kind == "colima":
        return (f"colima shares with its machine only the folders its settings list (your home, by default), and "
                f"Routemark's state home, {folder}, is not among them. To share it: `colima stop`, then `colima start "
                f"--edit` and add `- location: {json.dumps(str(folder))}` with `writable: true` under `mounts`. Or keep "
                f"Routemark's state home under your home, its default place. Then run {the_same_command()}.")
    if kind == "Docker Desktop":
        return (f"Docker Desktop shares only the folders in its Settings, under Resources, File sharing, and "
                f"Routemark's state home, {folder}, is not among them. Add it there and apply, then run "
                f"{the_same_command()}.")
    return (f"Share Routemark's state home, {folder}, with the runtime in its own settings (its list of shared "
            f"folders or mounts), or keep Routemark's state home under your home. Then run {the_same_command()}.")


def a_holding(value) -> str | None:
    """Whether an image holds a harness's command, read to its shape: `present`, `absent`, or None."""
    return value if value in ("present", "absent") else None


def _the_recipes_hold() -> list[str]:
    """The harnesses the recipes Routemark ships hold, by their names: each adapter that says so (`IN_THE_RECIPES`)."""
    from . import harnesses

    return [adapter.NAME for adapter in harnesses.adapters() if getattr(adapter, "IN_THE_RECIPES", False)]


def _holds_no(fence: Image, said: str, because: str | None) -> tuple[str, str]:
    """The words of the stop when the image holds no command of the harness's name (the founder's K2 of 2026-11-10:
    "A, stop and say"): the image, that it holds no such harness, and the two ways on. A `Problem`'s message and next
    step: loud and retryable, never a refusal."""
    from .progress import _as_data

    reference, harness = _as_data(fence.reference, None), _as_data(said, 64)
    shipped = fence.reference in {tag_of(name) for name in recipes()}
    held = _the_recipes_hold()
    recipes_said = (f": the recipes Routemark ships hold {' and '.join(held)} alone" if shipped and held else "")
    tail = f" {because}" if because else ""
    return (
        f"The image {reference} holds no `{_as_data(fence.harness or said, 64)}` command, so {harness} cannot run in "
        f"it{recipes_said}.{tail} Nothing was started.",
        "Give this task to a harness the image holds"
        + ("." if because else f", or build an image of your own that holds {harness} and name it in this project's "
           f"{project.FILE}."))


def holds(command: str, identity: str, names: Iterable[str]) -> dict[str, bool] | None:
    """For `discover --project` (the founder's K2 of 2026-11-10): {name: whether the image holds a command of that
    name}, asked of ONE throwaway container from the image with the module's bounded wait; None where the runtime or
    the image did not answer, or answered in another shape. Nothing of this machine goes in."""
    asked = [name for name in dict.fromkeys(names) if isinstance(name, str) and _A_HARNESS_NAME.fullmatch(name)]
    if not asked or not _AN_ID.fullmatch(str(identity)):
        return None
    name = f"{CONTAINER_PREFIX}discover-{secrets.token_hex(3)}"
    said = _ask([command, "run", "--rm", "--pull", "never", "--name", name, identity, "sh", "-c", _THE_HOLDS,
                 "routemark-holds", *asked])
    if said is None:
        _ask([command, "rm", "-f", name])
        return None
    found: dict[str, bool] = {}
    for line in said.splitlines():
        parts = line.split(" ")
        if len(parts) == 3 and parts[0] == "HOLDS" and parts[1] in asked and a_holding(parts[2]):
            found[parts[1]] = parts[2] == "present"
    return found if set(found) == set(asked) else None


def check_it_holds(fence: Image, outside: Path, probed_by=None, because: str | None = None,
                   told: dict | None = None, said: str | None = None) -> list[str]:
    """SAFE-2 for the image: the fence the run will use, checked before work; what could not be checked, said.

    `probed_by`, when given, runs the same probes where the delegate will be started (Routemark's launcher,
    DELEG-10) and hands back the same answer. The copy not visible inside is SAFE-3's stop (3 A of 2026-10-30);
    anything else that does not hold is SAFE-2's. Both from the sandbox's own sites: no new refusal site. `told`,
    when given, is handed the version the harness inside the image said (`version`, a number or None). An image that
    holds no command of the harness's name is a `Problem` (the founder's K2 of 2026-11-10), `said` the harness as
    Routemark names it."""
    found = probed_by(fence, outside) if probed_by is not None else what_does_not_hold(fence, outside)
    if told is not None:
        from .summary import _a_version

        told["version"] = _a_version(found.get("version"))
    tail = f" {because}" if because else ""
    if found.get("unseen"):
        raise sandbox.safe_3(
            "Routemark checked the container it will start this run in, a throwaway one from the same image, and "
            f"{found['unseen']}: the runtime mounts a folder it does not share as an empty folder, with no error, and "
            f"a delegate would work on nothing.{tail} Nothing was started.",
            _shared_folders_said(fence))
    if found.get("failed"):
        raise sandbox.safe_2(
            "Routemark checked the container it will start this run in, a throwaway one from the same image on this "
            "machine, before starting anything, and the fence does not hold: " + "; ".join(found["failed"])
            + f".{tail} Nothing was started.",
            "This is about the container runtime and the image, not about your project, the harness or its "
            "version. Please report it with the output of `docker version` and `docker info`."
            + ("" if because else " Until it is fixed the project can be worked on sandboxed or open: that changes "
               "the project's policy, so it is the user's own decision, in every mode a Controller works in, made "
               f"in its {project.FILE}."))
    if fence.harness and a_holding(found.get("harness")) == "absent":
        raise Problem(*_holds_no(fence, said or fence.harness, because))
    return list(found.get("unchecked") or [])


# --- what is said (5 A) ---------------------------------------------------------------------------------------


def what_is_said(harness: str, fence: Image, readable: Iterable[str] = (), key: str = "",
                 unchecked: Iterable[str] = (), inside=None) -> list[str]:
    """The one line said when an image run starts: what went in, by path, and what is not fenced. Paths only.

    `key` is the sentence about the key (`key_said`). `unchecked` what the self-check could not check, said.
    `inside` is the version the harness inside the image said to the self-check (`check_it_holds`), read again
    here as a number (`summary._a_version`), so the line says which one is inside (the founder's A of 2026-11-13);
    anything else is said as not said."""
    from .progress import _as_data
    from .summary import _a_version

    readable = [path for path in readable if not fence.laid_over(path)]  # as `mounts` leaves them out
    went = fence.what_went_in()
    version = f" {fence.runtime_version}" if fence.runtime_version else ""
    image = _as_data(fence.reference, None) + (f" ({fence.identity[:19]})" if fence.identity else "")
    # Each thing masked said truly (the founder's K1 of 2026-11-10): the service file where that is masked, and each
    # key file the settings name in a sentence of its own.
    keys_inside = {inside for _, inside in fence.key_files}
    others = [inside for inside in fence.masked if inside not in keys_inside and inside not in fence.emptied]
    # The settings folder that holds a copy is said with it, once (ROU-213).
    copied = [host for host, inside in fence.settings if _mountable(host) and any(
        place.startswith(inside.rstrip("/") + "/") for _, place in fence.copies)][:1]
    own = (f"the harness's own files read-only ("
           + ", ".join(_as_data(path, None) + (f", {COPY_OF_THE_SETTINGS}" if path in copied else "") for path in went)
           + ("; its service file masked" if others else "") + ")" if went else
           "none of the harness's own files (none of them is on this machine)")
    # Each key file named ONCE, by its path on this machine, however many places a mount carries it to.
    keys = [KEY_FILE_MASKED.format(path=_as_data(host, None)) for host in dict.fromkeys(
            host for host, inside in fence.key_files if inside in fence.masked)]
    keys += [KEY_IN_THE_SETTINGS.format(provider=f"the provider {_as_data(name, 64)}" if name else
                                        "one of your providers") for name in fence.typed_keys]
    # Every MCP server with values written in the settings in ONE sentence, which says they are left out of the copy
    # (the founder's "C: keep them out" of 2026-11-13, which replaced his Q1 A of 2026-11-12).
    keys += [MCP_VALUES_IN_THE_SETTINGS.format(servers=_the_mcp_servers(fence.mcp_values))] if fence.mcp_values else []
    keys += [SETTINGS_NOT_READ.format(path=_as_data(path, None)) for path in fence.settings_unread]
    keys += [SETTINGS_NOT_COPIED.format(path=_as_data(path, None)) for path in fence.settings_uncopied]
    # Every file masked at the top of one folder, in ONE sentence, every name said (his "B: mask the rest").
    keys += [OTHER_FILES_MASKED.format(folder=_as_data(folder, None), names=", ".join(
        _as_data(name, None) for name in names), harness=harness) for folder, names in fence.others]
    number = _a_version(inside)
    which = (f"{harness} {number}, the one in the image," if number else
             f"{harness}, the one in the image (it did not say its version),")
    line = (f"Image: {which} runs in a container from {image} on {RUNTIME}{version}. Inside it: its copy, a "
            f"private home, {own}"
            + (", and what this project lists as readable, read-only at its own path ("
               + ", ".join(_as_data(path, None) for path in readable) + ")" if readable else "")
            + ". " + (key + " " if key else "") + "".join(sentence + " " for sentence in keys)
            + "Nothing else of yours: no login, so a server or a plan that needs one is unavailable to it. The "
            "internet is open. What it does through an integration is not fenced.")
    said = [line]
    for inside in fence.unmasked:
        said.append(f"The harness's file {_as_data(inside, None)} inside the container, which Routemark masks when "
                    "it is there, was not on this machine when this run started, so nothing masks it: made during the "
                    "run, it would be readable inside.")
    if unchecked:
        said.append("Not checked before this run: " + "; ".join(unchecked) + ".")
    return said


KEY_PASSED = "The pass under {variable}; your key stays on this machine."
# "exported": these say a key in this machine's environment. One written in the harness's own settings is said by
# KEY_IN_THE_SETTINGS below, and the copy of the settings that goes in leaves it out (the founder's "C: keep them out"
# of 2026-11-13, which replaced the clause of 5 A of 2026-10-30 that it goes in with them; Codex W, W7).
KEY_NOT_PASSED = ("No exported key of yours is inside: Routemark's proxy does not carry {provider}'s key for "
                  "{harness}, so a model that needs one will fail as not logged in.")
KEY_NOT_EXPORTED = ("No exported key of yours is inside: exported, your {variable} would stay on this machine and the "
                    "delegate would be given a pass under it for this run.")
KEY_PROXY_DID_NOT_START = ("Routemark's proxy could not start ({why}), so no exported key of yours is inside for this "
                           "run: a model that needs one will fail as not logged in.")
# The founder's K1 of 2026-11-10 ("A, mask it"): a key file the settings name is masked and said. The settings are read
# once, as the run starts (his K6 of 2026-11-10, "A, say and park"; the limit is in docs/parking-lot.md).
KEY_FILE_MASKED = ("As your settings stood when this run started, they name a key file, {path}; it stays on this "
                   "machine and is not readable inside.")
# ROU-213, the founder's answers of 2026-11-13 and 2026-11-14: the settings go in as a copy made when the run starts,
# with each value written as text left out ("C: keep them out"); a settings file that cannot be read to its shape, or
# whose copy cannot be written, is masked whole ("B: mask it whole"), and nothing is stopped; every other file at the
# top of the settings folder reads as empty ("B: mask the rest"). "Values", never "keys", for an MCP server's:
# Routemark cannot tell a key from a path. The words are the founder's yes of 2026-11-15.
COPY_OF_THE_SETTINGS = "your settings in it as a copy made when this run started"
KEY_IN_THE_SETTINGS = ("Your settings hold a key for {provider} as written text: it is not inside, and "
                       "your own file is untouched.")
MCP_VALUES_IN_THE_SETTINGS = ("Your settings hold values as written text in the headers or environment of {servers}: "
                              "those values are not inside, so a server that needs one of them may not "
                              "work there.")
SETTINGS_NOT_READ = ("Routemark could not read {path} to its shape, so it is not readable inside: the harness "
                     "there runs without it.")
# Not among the coordinator's drafts: the brief treats a copy that cannot be written as a file not read (masked whole),
# and "could not read" would not be true of it. The builder's words, in the founder's yes of 2026-11-15.
SETTINGS_NOT_COPIED = ("Routemark could not write a copy of {path}, so it is not readable inside: the harness "
                       "there runs without it.")
OTHER_FILES_MASKED = ("Every other file at the top of {folder} reads as empty inside ({names}): {harness} reads none "
                      "of them there.")


def _the_mcp_servers(names: Iterable[str]) -> str:
    """How many MCP servers, and the names of those whose name is printed ("" is one that is not)."""
    from .progress import _as_data

    names = list(names)
    named = [_as_data(name, 64) for name in names if name]
    count = "one MCP server" if len(names) == 1 else f"{len(names)} MCP servers"
    if not named:
        return count
    unnamed = len(names) - len(named)
    more = ("" if not unnamed else ", and one more whose name Routemark does not print" if unnamed == 1 else
            f", and {unnamed} more whose names Routemark does not print")
    return f"{count} ({', '.join(named)}{more})"


def key_said(way: Mapping | None, exported: bool, provider: str, harness: str) -> str:
    """The sentence about the key in the start line: the pass, or why no key is inside (nothing is inherited)."""
    if way is None:
        return KEY_NOT_PASSED.format(provider=provider, harness=harness)
    return (KEY_PASSED if exported else KEY_NOT_EXPORTED).format(variable=way["variable"])


# --- what the image takes on this machine (the founder's 11b of 2026-10-31) -----------------------------------


_A_LISTED_SIZE = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,3})?(?:B|kB|MB|GB|TB)")


def on_disk(root) -> dict | None:
    """For `routemark disk`: the image an image project names now, what it takes as the runtime itself lists it,
    and the command that removes it, printed and never run. None for a project that is not an image project, or
    that names no image (or whose file cannot be read: `disk` stops for neither).

    {"reference", "size", "remove"}: `size` the runtime's own words for it, `docker images --format {{.Size}} REF`'s
    first line (1.43GB), read to that shape and left as the remover leaves it, never worked on: the one figure the
    user also sees in `docker images` (`image inspect`'s `.Size` is the content size on a newer docker and the disk
    size on an older one, so it is not read). `size` and `remove` are None where the runtime did not answer, has
    not the image, or answered in another shape. Command output (Q-21), never a field on a record."""
    try:
        chosen = project.load(Path(root))
        named = the_image_named(chosen) if chosen.containment == "image" else None
    except (Problem, OSError, ValueError):
        return None
    if named is None:
        return None
    reference = named["reference"]
    found = runtime()
    said = (_ask([found["command"], "images", "--format", "{{.Size}}", reference])
            if found is not None and found.get("version") is not None else None)
    first = said.splitlines()[0].strip() if said and said.strip() else ""
    size = first if _A_LISTED_SIZE.fullmatch(first) and _plain(first) else None
    return {"reference": reference, "size": size,
            "remove": shlex.join([RUNTIME, "rmi", reference]) if size is not None else None}


def on_disk_said(held: Mapping) -> str | None:
    """`routemark disk`'s one more line for an image project (`on_disk`): the size as the runtime words it."""
    from .progress import _as_data

    if not isinstance(held, Mapping) or not isinstance(held.get("reference"), str):
        return None
    reference = _as_data(held["reference"], 300)
    size = held.get("size")
    if not (isinstance(size, str) and _A_LISTED_SIZE.fullmatch(size)) or not isinstance(held.get("remove"), str):
        return f"  Its image, {reference}: its size could not be read from {RUNTIME}."
    return (f"  Its image, {reference}, takes {size} as {RUNTIME} lists it, in {RUNTIME}'s own storage, outside "
            f"Routemark's state home. To remove it, run `{_as_data(held['remove'], 400)}` yourself: Routemark never "
            "removes an image.")


# --- the facts at the end (item 7) ----------------------------------------------------------------------------

LOG_CAP = 4 << 20  # bytes read of one log file: the connection lines come first
LOGS_READ = 8  # log files read: the newest of those written since the run began


def mcp_servers(home: Path, told, since: float | None = None) -> dict | None:
    """Which MCP servers the harness's own log in the private home says connected and which did not, by name (the
    founder's 7 A of 2026-10-30). `told` is the adapter's `mcp_log`: where its log is under the private home and
    how one line reads. None where the adapter has none or there is no log. `since` is when the run began (seconds
    since the epoch): only a log written at or after it is this run's, so a continuation never says an earlier
    attempt's servers; of those, the newest `LOGS_READ`, read oldest first so the newest has the last word.

    The private home is the delegate's to write, so nothing is resolved twice: the directory is walked as the
    sandbox walks its own (`sandbox._walked`, never through a link), each file opened relative to it without
    following one, a regular file, a size cap, and every name read to its shape and left as the remover leaves it.
    A server whose last line says it connected is connected; nothing of a line but its kind, the name and the status
    word is read."""
    if told is None:
        return None
    answer = told()
    directory, line = answer.get("directory"), answer.get("line")
    if not (isinstance(directory, str) and not os.path.isabs(directory) and ".." not in Path(directory).parts
            and callable(line)):
        return None
    held = sandbox._walked(Path(home), directory, make=False)
    if held is None:
        return None
    last: dict[str, tuple[str, str | None]] = {}
    try:
        written = []
        for name in os.listdir(held):
            try:
                found = os.stat(name, dir_fd=held, follow_symlinks=False)
            except OSError:
                continue
            if stat.S_ISREG(found.st_mode) and (since is None or found.st_mtime >= since):
                written.append((found.st_mtime, name))
        for _, name in sorted(sorted(written, reverse=True)[:LOGS_READ]):
            try:
                opened = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=held)
            except OSError:
                continue
            try:
                if not stat.S_ISREG(os.fstat(opened).st_mode):
                    continue
                text = os.read(opened, LOG_CAP).decode("utf-8", errors="replace")
            finally:
                os.close(opened)
            for one in text.splitlines():
                read = line(one)
                if read is None:
                    continue
                kind, server, status = read
                if (kind in ("connected", "not_connected") and isinstance(server, str)
                        and _A_SERVER_NAME.fullmatch(server) and _plain(server)):
                    last.pop(server, None)
                    last[server] = (kind, status if isinstance(status, str) and re.fullmatch(r"[a-z_]{1,20}", status)
                                    else None)
    except OSError:
        return None
    finally:
        os.close(held)
    return {"connected": [server for server, (kind, _) in last.items() if kind == "connected"],
            "not_connected": [{"server": server, "status": status} for server, (kind, status) in last.items()
                              if kind == "not_connected"]}



def facts_said(told: Mapping) -> list[str]:
    """What an image run's record says of where it ran, and of the MCP servers the harness's own log named. Facts
    off a record, read to their shapes and said as data; no cause."""
    from .progress import _as_data

    lines: list[str] = []
    held, ran = told.get("image"), told.get("runtime")
    if isinstance(held, Mapping) and isinstance(held.get("id"), str) and _AN_ID.fullmatch(held["id"]):
        reference = _as_data(str(held.get("reference")), 300) if isinstance(held.get("reference"), str) else "an image"
        version = (ran.get("version") if isinstance(ran, Mapping) and isinstance(ran.get("version"), str)
                   and _A_NUMBER.fullmatch(ran["version"]) else None)
        lines.append(f"It ran in a container from {reference} ({held['id']}) on {RUNTIME}"
                     + (f" {version}." if version else "."))
    servers = told.get("mcp_servers")
    if isinstance(servers, Mapping):
        connected = [name for name in servers.get("connected") or [] if isinstance(name, str)
                     and _A_SERVER_NAME.fullmatch(name) and _plain(name)]
        missed = [one for one in servers.get("not_connected") or [] if isinstance(one, Mapping)
                  and isinstance(one.get("server"), str) and _A_SERVER_NAME.fullmatch(one["server"])
                  and _plain(one["server"])]
        if not connected and not missed:
            lines.append("The harness's own log names no MCP server.")
        else:
            words = []
            if connected:
                words.append("connected: " + ", ".join(connected))
            if missed:
                words.append("did not connect: " + ", ".join(
                    one["server"] + (f" ({one['status']})" if isinstance(one.get("status"), str)
                                     and re.fullmatch(r"[a-z_]{1,20}", one["status"]) else "") for one in missed))
            lines.append("The MCP servers the harness's own log names (by name; what a delegate does through one is "
                         "not fenced): " + "; ".join(words) + ".")
    container = (told.get("interrupted") or {}).get("container") if isinstance(told.get("interrupted"), Mapping) else None
    if isinstance(container, Mapping) and isinstance(container.get("name"), str):
        name = _as_data(container["name"], 80)
        lines.append(f"Its container, {name}, was "
                     + ("stopped" if container.get("stopped") else "not stopped by `docker stop`")
                     + (", and then killed" if container.get("killed") else "") + ".")
    return lines
