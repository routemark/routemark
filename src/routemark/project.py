"""A project: one file in the repository, two settings, how its checks run (POL-1, POL-5)."""

from __future__ import annotations

import os
import shlex
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from .errors import Problem, Refusal, the_same_command

FILE = "routemark.toml"

CONTAINMENT = ("open", "sandboxed", "image")  # the third, `image`: the founder's 0 A of 2026-10-29
DEFAULTS = {"containment": "open", "data_policy": "unrestricted"}

# There was a third setting, `autonomy`, until 2026-09-21. The founder removed it (the 1b sitting,
# question 6): Routemark never runs unattended, the Controller does, so how far work goes without
# the user is a contract between the two of them, not something Routemark can enforce. A project
# file written before that still carries the line; it is simply not read, like any other line this
# format does not know, so nobody's project breaks.

OPEN_NOTE = (
    "This project is open: the delegate is not sandboxed, so an open delegate can see what you can "
    "see, your files and your network alike. Choose sandboxed containment for work where that matters."
)


# Printed after the file's content, never written into it (the founder, 2026-10-01, the launch
# sitting, question 7): a first user does not know what `[checks] commands` means unless told.
CHECKS_NOTE = (
    "The checks list, [checks] commands, is empty: before the first delegation your Controller reads "
    "this project's own test command into it and explains it to you, and the judgement then runs "
    "those checks on every result before anything can merge."
)


# The system's temporary folder (the round of 2026-10-04, track A, after the founder's run on a client's project of
# 2026-10-03, where a Controller added and merged into a copy of the project under its own $TMPDIR):
# $TMPDIR when it is set, and these three. Nothing else is counted.
TEMPORARY_FOLDERS = ("/tmp", "/private/tmp", "/private/var/folders")


def temporary_folders() -> list[str]:
    tmpdir = os.environ.get("TMPDIR")
    return ([tmpdir] if tmpdir else []) + list(TEMPORARY_FOLDERS)


def under_the_temporary_folder(directory: Path, roots: list[str] | None = None) -> bool:
    """Whether `directory` is inside one of `roots` (the temporary folder when left out), on real paths:
    the directory resolved, and each root resolved where it exists, so that `/tmp` and `/var/folders`,
    which are links on macOS, match either spelling."""
    real = Path(directory).resolve()
    for given in temporary_folders() if roots is None else roots:
        root = Path(given)
        root = root.resolve() if root.exists() else root
        if real == root or root in real.parents:
            return True
    return False


def _options(given: dict[str, str | None]) -> str:
    """The settings that were given, as `project add` takes them, each value through the remover."""
    from . import credentials

    return "".join(f" --{name.replace('_', '-')} {shlex.quote(credentials.redact(value))}"
                   for name, value in given.items() if value is not None)


def _in_the_temporary_folder(root: Path, given: dict[str, str | None]) -> str:
    """Printed after the file's content, never written into it; never a stop (the round of 2026-10-04)."""
    from . import credentials

    return (f"{credentials.redact(str(root))} is under the system's temporary folder, which the system may "
            "clear. A project is normally added where it lives, because a merge lands in the project that was "
            "added. The folder where it lives is yours to name: set PROJECT_FOLDER to it, then run:\n"
            f'  routemark project add "$PROJECT_FOLDER"{_options(given)}')


def _image_note() -> str:
    """Printed after an image project's file, never written into it (ROU-203, words only): the three things its
    first delegation needs, said once here. The stops that say each are unchanged (`image.resolve`, SAFE-3's
    site); a user who skips this still meets them. The recipes are the package's own, read now, never a list."""
    from . import image  # here: `image` imports this module

    shipped = image.recipes()
    return ("This is an image project: its delegate and its checks run in containers from an image. Before its "
            "first delegation, a container runtime must answer `docker` on this machine; Routemark installs none "
            "(Docker Desktop, colima and OrbStack each give one), and `routemark discover` says whether one does. "
            f'The [{IMAGE}] table\'s `recipe = ""` names the image\'s recipe: one of the recipes Routemark ships '
            f"({', '.join(shipped) or 'none in this version'}), each a Dockerfile with a README beside it, or, in "
            'its place, `name = "NAME"` for an image of your own. Once a recipe is named, the first delegation, '
            "while its image is not on this machine, stops before anything is started and prints the command that builds its image, filled in; Routemark "
            "builds nothing, and running that command is yours.")


READABLE = "readable"  # optional, beside `containment`: see `agreed_reads`
# An image project's `[image]` table (ROU-200): `recipe = "NAME"`, a recipe Routemark ships as text, or
# `name = "NAME"`, an image by name and digest, a local tag or an image id. Kept as the file has it, unchecked:
# only an image project's is ever read, by `image.the_image_named`.
IMAGE = "image"
# Optional, a top-level key: `task_text_in_summary = true` says this project's task text, and its tasks'
# kinds as written, go into the summary that leaves this machine (TEAM-1; the founder's 3 A and 4 A of
# 2026-10-08: the project's own file is the only switch, and a lead cannot turn it on for a member). Read by
# `summary`; anything but `true` is no opt-in. Nothing in the loop reads it.
TASK_TEXT_IN_SUMMARY = "task_text_in_summary"
# Optional, two top-level keys a person adds above `containment` (TEAM-1; the founder's 2a A of
# 2026-10-08, the word `org` his A of 2026-10-09, the file as it would read his yes of 2026-10-10):
#     name = "orders-app"
#     org = "northwind"
# `name` is the project's name for the organisation's record: it stands in the summary in place of the
# last folder, so a copy of the project at another path is still the same project. `org` names the
# organisation the project's facts may go to. `project add` writes neither. "A line that is not a
# plain word is read as absent and said, never a stop" (`a_plain_word`, `Project.not_plain_words`).
# One typed below `[checks]` belongs to that table: it is not read, and that is said too
# (`Project.org_or_name_under_checks`; the founder's yes of 2026-10-10).
# Nothing in the loop reads either: `on_record` writes them on a task, `org_and_name` answers for one.
NAME = "name"
ORG = "org"
# The same two facts as a run's record carries them, beside `project`, the project's path: written
# on the first attempt when a task is delegated, and on a direct run when it begins (`on_record`).
# Plain facts, never statuses: nothing reads them to permit or refuse a step.
RECORDED_NAME = "project_name"
RECORDED_ORG = "org"


def a_plain_word(value) -> bool:
    """Whether `value` is a plain word, in the founder's sense for the `name` and `org` lines: a TOML
    string that is not empty, has no line break, and is one the remover leaves as it is. Nothing more:
    no length, no set of characters.

    The last part (Codex, the review of M1, 2026-10-10) is what keeps two different names from
    becoming one. A value shaped like a credential must never be kept or said, and the remover puts
    the SAME placeholder in place of every one: a project whose file said one such value was in the
    document asked for under another. So such a line is not a name at all. It is read as absent, as a
    number is, and said: nothing like a key is written on a record or compared, and what IS a plain
    word is compared exactly as it was written, never through the remover."""
    if not (isinstance(value, str) and value != "" and "\n" not in value and "\r" not in value):
        return False
    from . import credentials  # here, as everywhere in this file: most of it needs no remover

    return credentials.redact(value) == value


class OrgAndName(NamedTuple):
    """`org_and_name`'s answer. Either part is None where nothing names it."""
    org: str | None
    name: str | None
    # Which of the two lines the project's file holds, as it stands, that are not a plain word: read
    # as absent above, and kept here so that whoever prints the answer can SAY it. Empty where the
    # answer came from a record, which holds a plain word or nothing.
    not_plain_words: tuple[str, ...] = ()


@dataclass(frozen=True)
class Project:
    root: Path
    containment: str
    data_policy: str
    checks: tuple[str, ...]
    readable: object = ()  # as the file has it, unchecked: only a sandboxed or image project's is ever looked at
    # A `readable` typed below `[checks]`: TOML gives it to that table, where it grants nothing. Kept
    # only so it can be SAID (ROU-69); never read as a list, never a stop.
    readable_under_checks: bool = False
    # Whether the file says, with exactly `true`, that the task text goes into the summary (TASK_TEXT_IN_SUMMARY).
    task_text_in_summary: bool = False
    # The two optional lines (NAME, ORG), each as the file has it where it is a plain word, else None;
    # and which of the two are THERE and are not a plain word, kept only so it can be said.
    name: str | None = None
    org: str | None = None
    not_plain_words: tuple[str, ...] = ()
    # Either of the two typed below `[checks]`: TOML gives it to that table, where it names nothing
    # (the founder's yes of 2026-10-10). Kept, as `readable_under_checks` is, only so it can be SAID;
    # never read as a name or an organisation, whatever it holds, and never a stop.
    org_or_name_under_checks: bool = False
    # The `[image]` table as the file has it, unchecked (ROU-200); None where there is none.
    image: object = None


def _render(containment: str, data_policy: str) -> str:
    # Shown where it goes, never set: what may be read outside the copy is agreed with the user,
    # one folder at a time. An open project's file is what it always was, its comment naming the three values.
    where_the_list_goes = (
        f'# {READABLE} = ["~/.local/bin"]    # sandboxed only: folders outside its copy that a delegate, and '
        "this project's checks, may READ (never write); Routemark's fence only, the harness's own outside-path rule still applies to the delegate\n" if containment == "sandboxed" else
        f'# {READABLE} = ["~/.local/bin"]    # image: folders outside its copy that a delegate, and this '
        "project's checks, may READ (never write), each mounted read-only at its own path inside the container\n"
        if containment == "image" else "")
    # ROU-200: the image is named in its own table, left for the user to fill (Routemark chooses no recipe).
    which_image = (
        "\n"
        f"[{IMAGE}]\n"
        'recipe = ""    # the recipe the image is built from, one Routemark ships as text; or, in its place, '
        'name = "NAME", an image by name and digest (REGISTRY/IMAGE@sha256:DIGEST), a tag your runtime has '
        '(IMAGE:TAG) or an image id (sha256:ID)\n' if containment == "image" else "")
    return (
        "# Routemark project file. This is the only file a project needs.\n"
        f'containment = "{containment}"    # what a delegate can reach: open, sandboxed or image\n'
        + where_the_list_goes +
        f'data_policy = "{data_policy}"    # where this project\'s data may go\n'
        "\n"
        "[checks]\n"
        "commands = []    # how this project's checks run, for example [\"pytest -q\"]\n"
        + which_image
    )


def _settings(given: dict[str, str]) -> dict[str, str]:
    settings = {**DEFAULTS, **{k: v for k, v in given.items() if v is not None}}
    _validate(settings, "the settings given")
    return settings


def _validate(settings: dict, where: str) -> None:
    if settings["containment"] not in CONTAINMENT:
        raise Problem(
            f"{where}: containment is {settings['containment']!r}.",
            f"Use one of: {', '.join(CONTAINMENT)}.",
        )
    if not isinstance(settings["data_policy"], str):
        raise Problem(f"{where}: data_policy must be a word.", 'Use "unrestricted".')


def _git(folder: Path, *args: str) -> subprocess.CompletedProcess:
    """One question to git about `folder`, under `copy._environment`'s rule: no inherited `GIT_*`, so a
    `GIT_DIR` set by a hook cannot make git answer for another repository."""
    from . import copy

    return subprocess.run([copy._git(), *copy.NEUTRAL, "-C", str(folder), *args],
                          env=copy._environment(), capture_output=True)


def _has_a_commit(root: Path) -> bool:
    return _git(root, "rev-parse", "--verify", "--quiet", "HEAD").returncode == 0


def repository_root(folder: Path) -> Path | None:
    """The root folder of the git repository `folder` is in, as git finds it, on its real path; None when
    git finds none. A worktree's and a submodule's root is their own folder, with its `.git` file."""
    found = _git(folder, "rev-parse", "--show-toplevel")
    said = found.stdout.decode(errors="replace").removesuffix("\n")  # a name may end in a space
    return Path(said).resolve() if found.returncode == 0 and said else None


def not_its_root(folder: Path, given: dict[str, str | None] | None = None) -> tuple[str, str] | None:
    """What is said of a folder inside a repository that is not that repository's root, naming the root
    to add instead (the founder's answer 1 of 2026-10-05: "the same refusal delegation already gives,
    said earlier, with no new stop"). None when the folder is a root, or is in no repository. Decided on
    real paths: the same folder spelt two ways (`/var` and `/private/var`, a link) is one folder."""
    folder = Path(folder).resolve()
    root = repository_root(folder) if folder.is_dir() else None
    if root is None or os.path.samefile(root, folder):
        return None
    return (f"{folder} is a folder inside the git repository at {root}, not that repository's root.",
            f"A project is a whole repository, added at its root: run "
            f"`routemark project add {shlex.quote(str(root))}{_options(given or {})}` instead.")


def preview(root: Path, **given: str) -> dict:
    """What adding this project would create. Creates nothing.

    The directory is resolved once, here, so everything said about it names its full path, never the
    `.` that was typed (the round of 2026-10-04), and the file `create` writes is the file shown."""
    root = Path(root).resolve()
    inside = not_its_root(root, given)
    if inside is not None:
        raise Problem(*inside)
    if not root.is_dir() or not _has_a_commit(root):
        # The founder's run on a client's project, 2026-10-03: his repository was in a folder inside the one he named.
        # Said, never searched for: which folder it is, is the user's to give.
        raise Problem(
            f"{root} is not a git repository with at least one commit.",
            "If the project's repository is in a folder inside this one, give that folder instead. If there "
            "is no repository at all, run `git init` there and commit the work first: a delegate is handed "
            "a copy of a commit.",
        )
    settings = _settings(given)
    notes = ([CHECKS_NOTE] + ([OPEN_NOTE] if settings["containment"] == "open" else [])
             + ([_image_note()] if settings["containment"] == "image" else []))
    if under_the_temporary_folder(root):
        notes.append(_in_the_temporary_folder(root, given))
    return {"file": str(root / FILE), "content": _render(**settings), "notes": notes}


def already_added(root: Path, **given: str | None) -> str | None:
    """What `project add` says, in place of its plan, of a project that is already added (the founder's
    words, 2026-10-09): one sentence naming the file and the checks it holds, and no stop.

    `given` is what was typed, as `preview` takes it. A setting that was typed and is not the one the
    file holds gets one more sentence, on a line of its own after that one (his decision 2 of
    2026-10-09: "`--containment sandboxed` was not applied: the file says `open`."), `--data-policy`
    in the same shape, both when both differ. A setting not typed, or typed as the file holds it, adds
    nothing. What was typed and what the file says are printed as data, through the door below.

    None when the project file is not there. None too when it is there and does not read as a project
    file: what is said of that is not decided, so `project add` goes on exactly as it did before.

    Reads the file and nothing else. A check's command is the user's own text out of that file, so each
    is printed as data, WHOLE and on one line, through the one door (`progress._as_data` with no cut):
    the remover reads the whole command, and a line break or a control character in it is written as a
    visible escape. His words are "each command", so it is not a check's head (`judge.check_head`, the
    first line cut at 80 characters), and there is no second remover on the way to the door. The path
    goes through the same door.
    """
    root = Path(root).resolve()
    try:
        found = load(root)
    except (Problem, OSError, ValueError, TypeError, AttributeError):
        return None  # `load` says a Problem; the others are a file `load` cannot walk (not text, `checks = 3`)
    from . import progress  # here, as `state` is below: reading a project file needs neither

    checks = ", ".join(f"`{progress._as_data(str(command), None)}`" for command in found.checks)
    said = [f"This project is already added: `{progress._as_data(str(root / FILE), None)}` is there, and "
            f"nothing was changed. Its checks: {checks or 'none'}. To change them, edit that file."]
    for name in DEFAULTS:
        typed, held = given.get(name), getattr(found, name)
        if typed is not None and typed != held:
            said.append(f"`--{name.replace('_', '-')} {progress._as_data(str(typed), None)}` was not applied: "
                        f"the file says `{progress._as_data(str(held), None)}`.")
    return "\n".join(said)


def create(root: Path, **given: str) -> dict:
    """Write the project file exactly as previewed. Never overwrites one."""
    shown = preview(root, **given)
    try:
        with open(shown["file"], "x") as handle:
            handle.write(shown["content"])
    except FileExistsError:
        raise Problem(f"{shown['file']} already exists.", "Edit it, or delete it to start again.") from None
    return shown


def load(root: Path) -> Project:
    root = Path(root)
    path = root / FILE
    if not path.is_file():
        raise Problem(f"{root} has no {FILE}.", f"Add it with `routemark project add {shlex.quote(str(root))}`.")
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as error:
        raise Problem(f"{path} does not parse: {error}.", "Fix the file, or delete it and add the project again.") from None
    # A setting left out is never quietly given its default: a misspelt policy line would vanish.
    for name, default in DEFAULTS.items():
        if name not in data:
            raise Problem(f"{path} does not say what the project's {name} is.",
                          f'Add a line such as {name} = "{default}".')
    settings = {name: data[name] for name in DEFAULTS}
    _validate(settings, str(path))
    checks = data.get("checks", {})
    commands = checks.get("commands", [])
    # The two optional lines, at the top level only: one typed below `[checks]` is that table's, and
    # is not one of these (that it is there is kept, to be said). A line that is there and is not a
    # plain word is read as absent, never a stop.
    said = {key: data[key] if a_plain_word(data.get(key)) else None for key in (NAME, ORG)}
    return Project(root=root, checks=tuple(commands), readable=data.get(READABLE, ()),
                   readable_under_checks=isinstance(checks, dict) and READABLE in checks,
                   task_text_in_summary=data.get(TASK_TEXT_IN_SUMMARY) is True,
                   name=said[NAME], org=said[ORG],
                   not_plain_words=tuple(key for key in (NAME, ORG) if key in data and said[key] is None),
                   org_or_name_under_checks=isinstance(checks, dict) and (NAME in checks or ORG in checks),
                   image=data.get(IMAGE), **settings)


def on_record(chosen: Project) -> dict:
    """The facts a task's record carries from its project's own file, as the file stood when the task
    was delegated (TEAM-1): the name it gives and the organisation it names, each only where the line
    is there and is a plain word, each through the remover as every free text on a record is.

    Written on the FIRST attempt's record by `delegate.run` and on a direct run's by `measure.begin`,
    and by nothing else, so the two can never write them differently. `org_and_name` reads them back.
    """
    from . import credentials

    return {key: credentials.redact(value)
            for key, value in ((RECORDED_NAME, chosen.name), (RECORDED_ORG, chosen.org)) if value is not None}


class _OneRead(NamedTuple):
    """What ONE read of a project's own file answered, for the summary: which organisation and which
    name, and whether the file says its task text goes too (TASK_TEXT_IN_SUMMARY). All three from the
    same read. Read twice, a file that changed in between put a task's text into the document of the
    organisation the file had named a moment before (Codex, the review of M1, 2026-10-10). And, from
    that read too, whether either of the two lines is below `[checks]`, where it is not read."""
    org_and_name: OrgAndName
    sends_task_text: bool
    org_or_name_under_checks: bool = False


def _as_the_file_stands(path: str) -> _OneRead | None:
    """What the project's own file at `path` says, as it stands now, of its organisation, its name and
    its task text; None when the folder is not there.

    Read through `load`, the one reader of that file, ONCE. A folder that is there with a file that is
    not, will not parse or holds a line `load` refuses in any way (`checks = "pytest -q"` where a
    table was meant, say) names nothing and has not opted in: the folder is there, so its file
    decides, and what a record holds does not stand in for it. Never raises. Each name is the word as
    the file has it: a plain word, which the remover would leave as it is (`a_plain_word`)."""
    try:
        if not os.path.isdir(path):
            return None
        found = load(Path(path))
    except Exception:  # noqa: BLE001 -- one project's file, read as saying nothing; never a stop
        return _OneRead(OrgAndName(None, None), False)
    return _OneRead(OrgAndName(found.org, found.name, found.not_plain_words), found.task_text_in_summary,
                    found.org_or_name_under_checks)


def _read_once(path: str, known: dict | None) -> _OneRead | None:
    """`_as_the_file_stands(path)`, read once for a document. `known` is one document's memory of
    what each project's file said, by path: every question of that document about the project at
    `path` is answered from the one read kept there. With no memory, each call reads."""
    if known is None:
        return _as_the_file_stands(path)
    if path not in known:
        known[path] = _as_the_file_stands(path)
    return known[path]


def org_and_name(record, known: dict | None = None) -> OrgAndName:
    """THE one answer, for a run's record, to "which organisation, and which name" (TEAM-1).

    The founder's words: "Both lines are written on a task when it is delegated: while the project's
    folder is there its file as it stands decides, and once the folder is gone what the task recorded
    stands." So, in this order: the project's own file as it stands, while the folder the record names
    is there (and then a record made before this build, with neither fact on it, is read through its
    project's file: adding the `org` line makes a project's earlier tasks go too, which he accepted);
    else what the record holds (`on_record` wrote it); else neither.

    `record` is the record the task's facts are on: the FIRST attempt of a chain, or a direct run. The
    summary names a project by this, and its narrowing by organisation asks this and nothing else; no
    other place decides either question. What is handed back is what may be kept, said and COMPARED:
    each part is a plain word exactly as it was written, in the file or on the record, and a plain
    word is one the remover would leave as it is (`a_plain_word`). It is never put through the
    remover here: that would make one name of two. `not_plain_words` says which of the file's two
    lines are there and are not a plain word, so the caller can say so.

    `known` is one document's memory of what each project's file said, by path (`_read_once`): handed
    the same dict for every record of a document, a project's file is read once for it, not once a
    task, and `sends_task_text` handed that dict is answered from the same read. It answers for
    whatever it is handed and never raises: one record never stops a document.
    """
    held = record if isinstance(record, dict) else {}
    path = held.get("project")
    if isinstance(path, str) and path:
        stands = _read_once(path, known)
        if stands is not None:
            return stands.org_and_name
    return OrgAndName(*(held[key] if a_plain_word(held.get(key)) else None
                        for key in (RECORDED_ORG, RECORDED_NAME)))


def sends_task_text(path, known: dict | None = None) -> bool:
    """Whether the project at `path` says in its own file, as it stands, that its task text and its
    tasks' kinds go into the summary as written (TASK_TEXT_IN_SUMMARY). The project's own file is the
    only switch (the founder's 3 A of 2026-10-08), so nothing on a record stands in for it: a folder
    that is not there has not opted in, and neither has a file `load` will not read.

    Handed the dict `org_and_name` was handed, it is answered from the SAME read of the file as the
    organisation and the name, never a second one: a file that changes while a document is being made
    changes nothing in that document. Never raises: one project's file never stops a summary (POL-4).
    """
    stands = _read_once(path, known) if isinstance(path, str) and path else None
    return stands is not None and stands.sends_task_text


def org_or_name_under_checks(path, known: dict | None = None) -> bool:
    """Whether the project at `path` holds an `org` or a `name` line below `[checks]` in its own file,
    as it stands (`Project.org_or_name_under_checks`): a line there belongs to the checks and is not
    read, and the summary says so (the founder's yes of 2026-10-10).

    Asked the way `sends_task_text` is, and answered from the SAME read of the file where it is handed
    the dict `org_and_name` was handed. Only the file can say it: a folder that is not there has no
    such line, and neither has a file `load` will not read. Never raises (POL-4).
    """
    stands = _read_once(path, known) if isinstance(path, str) and path else None
    return stands is not None and stands.org_or_name_under_checks


def agreed_reads(project: Project) -> list[str]:
    """Which extra paths the user has agreed a sandboxed process of this project may READ (and, on an image
    project, which folders are mounted read-only at their own paths inside the container, ROU-200).

    THE one answer to that question: the delegate's launch and every check's launch both ask it
    here and nowhere else. It is the optional `readable` list in the REAL project's file, beside
    `containment`, kept by the Controller with the user's agreement (the founder, 2026-09-21).
    Whoever calls this loaded the project from the real repository, the way the list of checks is,
    never from a delegate's copy: a delegate cannot widen its own fence. It is read again for
    every attempt and every judgement, so what is fenced is the list as it is THEN.

    Read only, never write. `~` is the user's home; each path is then handed to the sandbox module,
    which gives it the same real-path treatment as every path it is handed. On an open project the
    list is ignored whatever it holds: there is no fence for it to widen. A list that cannot be
    used is loud and retryable, never a stop: the file is the Controller's to fix, and nothing has
    been started.
    """
    if project.containment not in ("sandboxed", "image"):
        return []
    where = project.root / FILE
    fix = (f'Fix the {READABLE} line in {where}: a list of full paths, for example '
           f'{READABLE} = ["~/.local/bin"]. Or take the line out. Then run this again.')
    listed = project.readable
    if not isinstance(listed, (list, tuple)) or not all(isinstance(path, str) and path.strip() for path in listed):
        raise Problem(f"{where}: {READABLE} is not a list of paths, so what a sandboxed delegate may read "
                      "outside its copy cannot be told.", fix)
    from . import state  # here: `state` is not needed to read a project file

    home, agreed = state.home().resolve(), []
    for given in listed:
        path = Path(given.strip()).expanduser()
        if not path.is_absolute():
            raise Problem(f"{where}: {READABLE} holds {given!r}, which is not a full path.", fix)
        if not path.exists():
            raise Problem(f"{where}: {READABLE} holds {given!r}, and {path} is not there.",
                          fix + " (A folder that is not there cannot be made readable.)")
        real = path.resolve()
        if real == home or real in home.parents or home in real.parents:
            raise Problem(
                f"{where}: {READABLE} holds {given!r}, which holds, or is inside, Routemark's own state home "
                f"({home}). A delegate that can read that can read the hidden acceptance of its own task and "
                "every run's record.",
                fix + " Name something narrower: the one folder the delegate or the check needs.")
        agreed.append(str(path))
    return agreed


def usable_in_this_phase(project: Project) -> None:
    """What this version can honour: either containment, with an unrestricted data policy.

    `sandboxed` is honoured since phase 1b (SAFE-1): the delegate and the checks run inside the
    sandbox, and the sandbox module holds its own two stops. A data policy other than
    `unrestricted` is still "not yet" (the founder, the 1b sitting, question 2). It stopped on an
    `autonomy` of `unattended` too until the founder removed that setting on 2026-09-21: there is
    nothing left to refuse there, because nothing reads the line.
    """
    default = DEFAULTS["data_policy"]
    if project.data_policy != default:
        raise Refusal(
            "POL-1",
            f"This project's data_policy is {project.data_policy!r}. This version of Routemark honours "
            f'only data_policy = "{default}", and it will not run the project as if the setting were not '
            "there. Nothing was started.",
            f'If "{default}" is acceptable for this project, set data_policy = "{default}" in '
            f"{project.root / FILE}, then run {the_same_command()}. That is the user's choice to make.",
        )
