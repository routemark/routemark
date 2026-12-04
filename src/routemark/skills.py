"""Skills: kept once in the home, linked into a Controller on the user's yes (SKILL-5, Q-18).

Two folders in Routemark's home.

`shipped/` is Routemark's. It is a copy of what ships inside the installed
package, and an update REPLACES IT WHOLE: a skill that is no longer shipped
disappears, a changed one is replaced, and its files are read-only.

`own/` is what was made on this machine. **Nothing here ever writes, deletes,
renames or changes the mode of anything under it.** It is READ, to find out
what is there to link, and for the console to show (`read_narrowly`, which
follows no link inside it: a skill there is a folder a Controller wrote. The
folder itself may be kept as a link to where the user keeps it, which linking
follows and so does that reader); `install` makes
the folder itself when it is missing and writes nothing inside it, ever. That
is enforced by where a skill sits rather than by a list of what to leave alone:
the refresh only ever touches `shipped/`.

`org/` is the organisation's, when the machine is connected to a team (the intelligence round,
2026-10-17): its approved skill, laid by `install_org_skills` from the briefing the machine keeps,
one folder per scope. It is the organisation's text and is never edited here: it is replaced by
content, and a copy changed on the machine is put back and said so. Nothing in `shipped/` or
`own/` is touched by it.

A Controller reads its skills from its own directory under the user's home.
Routemark puts a symlink there for each skill, and a link is OURS when, and
only when, it is a symlink in that directory whose settled target is exactly
`shipped/<its own name>`, `own/<its own name>` or `org/<its own name>`: an immediate child of the
same name, whether or not that skill still exists. Nothing else is written
down, because that rule answers both "did we make this?" and "what would we
make?". `install` only ever ADDS: anything already at a name is left as it is,
looked at again at the moment of linking, and `remove` looks again at the
moment of removal.

Three things here are a Problem, loud and retryable (charter principle 7):
`shipped/` being a symlink, a checked path that is not a directory, and a skill
naming a command the command line does not have. Anything else that goes wrong
is the filesystem's own error, which is not dressed up as advice and is not
caught here. Nothing here is ever a hard stop.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
import shlex
import shutil
import stat
from pathlib import Path

from . import credentials, state
from .errors import Problem

SKILLS = "skills"
SHIPPED = "shipped"
OWN = "own"
SKILL_FILE = "SKILL.md"
# SKILL-6: the version the shipped copy was taken from, written BESIDE the copy
# (never inside it: `shipped/` holds exactly the skills that ship).
SHIPPED_VERSION = "shipped.version"

# The Controllers Routemark links its skills into (SKILL-2: Claude Code filled
# the role in 1a, Codex joined it in 1b). Each keeps its skills the same way, a
# folder under its own home, so a second Controller is a second place to link
# into and nothing else about linking changes. No command offers a choice of
# one.
#
# **Routemark links into a Controller it can SEE, and no other** (the founder,
# 2026-09-22). What it sees is that Controller's own home: the variable that
# moves it, or the folder under the user's home. Never the executable on PATH,
# which would make the answer depend on what else is installed rather than on
# where skills would be read from -- and would make a test's answer depend on
# the machine it runs on.
#
# Both variables move a whole home, which is how a scratch one is made without
# touching the real one. Setting either is itself a statement that the
# Controller's home is there, whether or not the folder exists yet -- and it is
# what keeps a machine whose Claude Code lives outside `~/.claude` from being
# passed over.
#
# What else each Controller is called is said here, once, beside its name, so that nothing pairs
# them a second time (CON-1, 2026-10-07): the name its own skill passes as `--controller`, which is
# the name a run's record carries and `measure` reads a session by, and the name of its command.
# The command is there for the console to ask the version installed. It is never how a Controller
# is seen: that stays its home, as above.
CONTROLLER = "Claude Code"
CONTROLLER_HOME = "CLAUDE_CONFIG_DIR"
CONTROLLER_FOLDER = ".claude"
CONTROLLER_RECORDED_AS = "claude-code"
CONTROLLER_COMMAND = "claude"

CODEX = "Codex"
CODEX_HOME = "CODEX_HOME"
CODEX_FOLDER = ".codex"
CODEX_RECORDED_AS = "codex"
CODEX_COMMAND = "codex"

# An addendum to a shipped skill is named for it; it never takes its exact name.
ADDENDUM = ("-custom", "-extension")

# The recipes an image project's image is built from (the image round, ROU-200): text, one folder per project
# kind, shipped beside the skills and copied with them into `shipped/`, and never a skill (no SKILL.md).
RECIPES = "recipes"


# --- where things are --------------------------------------------------------
#
# Every path is derived from the state home, or from the environment's idea of
# the user's home, the way the rest of Routemark derives what it acts on. None
# of these creates anything.


def packaged_dir() -> Path:
    """The skills that ship inside the installed package, found beside this module.

    Relative to the package, never an absolute path written down: it has to be
    wherever Routemark was installed to.
    """
    return Path(__file__).resolve().parent / SHIPPED


def packaged_recipes() -> Path:
    """The recipes that ship inside the installed package, beside the skills (`RECIPES`)."""
    return packaged_dir() / RECIPES


def skills_dir() -> Path:
    return state.home() / SKILLS


def shipped_dir() -> Path:
    return skills_dir() / SHIPPED


def own_dir() -> Path:
    return skills_dir() / OWN


def _moved_to(variable: str) -> Path | None:
    """Where a variable says a Controller's home is, or None when it does not say."""
    said = os.environ.get(variable, "").strip()
    return Path(said).expanduser() if said else None


def controller_home() -> Path:
    """Claude Code's own home: `CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`."""
    return _moved_to(CONTROLLER_HOME) or Path.home() / CONTROLLER_FOLDER


def controller_dir() -> Path:
    """Where Claude Code reads its skills. From the environment, never a fixed path."""
    return controller_home() / SKILLS


def codex_home() -> Path:
    """Codex's own home: `CODEX_HOME` when it is set, else `~/.codex`."""
    return _moved_to(CODEX_HOME) or Path.home() / CODEX_FOLDER


def codex_dir() -> Path:
    return codex_home() / SKILLS


def _is_here(variable: str, home: Path) -> bool:
    """Whether a Controller is on this machine, read off the Controller rather than assumed."""
    return _moved_to(variable) is not None or home.is_dir()


def controllers() -> list[dict]:
    """The Controllers on this machine, in order. Empty when none of them is here.

    Empty is a real answer and is said out loud rather than made up for: a
    machine with no Controller has nowhere for these skills to be read from,
    and making a home for software that is not there would be Routemark
    deciding what the user runs.

    Each carries what else it is called: `recorded_as`, the name its own skill
    passes as `--controller`, and `command`, the name of its command. A
    Controller is found by its home alone; neither of those is looked for here.
    """
    every = ((CONTROLLER, CONTROLLER_RECORDED_AS, CONTROLLER_COMMAND, CONTROLLER_HOME, controller_home,
              controller_dir),
             (CODEX, CODEX_RECORDED_AS, CODEX_COMMAND, CODEX_HOME, codex_home, codex_dir))
    return [{"name": name, "dir": where(), "recorded_as": recorded_as, "command": command}
            for name, recorded_as, command, variable, home, where in every if _is_here(variable, home())]


# --- the refresh of shipped/ -------------------------------------------------


def _take_away(path: Path) -> None:
    """Remove a file, a link or a whole directory. A link is removed, never followed."""
    if path.is_symlink():
        path.unlink()
        return
    if path.is_file():
        path.unlink()
        return
    shutil.rmtree(path, ignore_errors=True)


def _make_read_only(root: Path) -> None:
    """Every FILE under `root` becomes 0444, so a shipped skill is not edited by accident.

    The directories stay writable on purpose: the next refresh has to be able
    to replace this copy whole, and a file inside a writable directory can
    still be removed. This makes editing obvious, not impossible.
    """
    for here, _, files in os.walk(root):
        for name in files:
            written = Path(here) / name
            if not written.is_symlink():
                written.chmod(0o444)


def refresh_shipped(source: Path | None = None) -> dict:
    """Replace `shipped/` whole with what ships inside the package.

    The new copy is built beside the old one and swapped in, so a failure half
    way through leaves the skills that were there rather than nothing.
    """
    source = Path(source) if source is not None else packaged_dir()
    folder = skills_dir()
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / SHIPPED
    if destination.is_symlink():
        raise Problem(
            f"{destination} is a link, so Routemark will not treat it as its own copy of the "
            "shipped skills and has changed nothing.",
            "Move or delete that link, then run `routemark skills install` again.",
        )
    building, replaced = folder / ".shipped-new", folder / ".shipped-old"
    _take_away(building)
    _take_away(replaced)
    try:
        if source.is_dir():
            shutil.copytree(source, building)
        else:
            building.mkdir()  # a release that ships no skills: the folder is emptied, not left
        _make_read_only(building)
    except BaseException:
        _take_away(building)
        raise
    moved_aside = destination.exists()
    if moved_aside:
        destination.rename(replaced)
    try:
        building.rename(destination)
    except BaseException:
        # The old copy is already out of the way. Put it back rather than
        # leave the machine with no shipped skills at all.
        if moved_aside:
            replaced.rename(destination)
        _take_away(building)
        raise
    _take_away(replaced)
    # SKILL-6. Written after the swap, so a failure before it leaves the copy
    # "version not recorded" -- which says to refresh -- and never a version
    # the copy was not taken from. A source tree has no installed version to
    # record, so any earlier record is removed rather than left to mislead.
    recorded = folder / SHIPPED_VERSION
    _take_away(recorded)
    version = installed_version()
    if version is not None:
        recorded.write_text(version + "\n")
    return {"shipped": str(destination), "from": str(source), "skills": _skills_in(destination)}


# --- is the copy this version's (SKILL-6) --------------------------------------


def installed_version() -> str | None:
    """The installed package's version, off its own metadata the way `cli` reads it. None in a bare source tree."""
    try:
        return importlib.metadata.version("routemark")
    except importlib.metadata.PackageNotFoundError:
        return None


def copy_is_stale() -> str | None:
    """One line saying the shipped copy is not this version's, with the command. None when there is nothing to say.

    SKILL-6: it says it and nothing more. No stop, no refusal, and it never
    refreshes the copy itself, because replacing `shipped/` whole is what
    `routemark skills install` is for. Versions are only ever compared for
    being the SAME, never ordered. Never raises: a line of advice is never a
    reason for a command to fail.
    """
    try:
        shipped = shipped_dir()
        if shipped.is_symlink() or not shipped.is_dir():
            return None  # no copy: nothing is linked from it, so nothing is stale
    except OSError:
        return None
    recorded = _recorded_version(skills_dir() / SHIPPED_VERSION)
    installed = installed_version()
    if not recorded:
        return (f"Routemark's copy of its skills in {shipped} has its version not recorded, so a "
                "Controller may be reading an older release's guidance. Run `routemark skills "
                "install` to bring it up to this version.")
    if installed is None or recorded == installed:
        return None
    return (f"Routemark's copy of its skills in {shipped} was taken from {recorded}, and {installed} "
            "is installed, so a Controller is reading that release's guidance. Run `routemark "
            "skills install` to bring it up to this version.")


# The shapes `importlib.metadata.version("routemark")` gives back for THIS package: digits and dots,
# then at most a pre-release, post or dev tag (0.1.0b4, 0.2.0, 1.0.0rc1, 1.0.0.post1, 1.0.0.dev3).
# No epoch (`1!...`) and no local label (`+...`): each is a hole a credential fits through, and the
# narrow Codex round of 2026-09-24 put one through the epoch. What matches is printed, so the
# shape is the narrowest that says every version this package has ever had.
_A_VERSION = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6}){0,3}(?:(?:a|b|rc)[0-9]{1,6})?(?:\.post[0-9]{1,6})?(?:\.dev[0-9]{1,6})?")


def _recorded_version(path: Path) -> str:
    """The version `refresh_shipped` wrote, or "" when there is none this can vouch for.

    What comes back is PRINTED, so it is read the way nothing else can reach
    into it: never through a link (a link to any readable file would put that
    file in the line, credentials and all), only a plain file, a short read,
    and only something shaped like a version. Anything else is "not recorded",
    which says the same command.
    """
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return ""
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return ""
        text = os.read(fd, 128).decode("ascii").strip()
    except (OSError, UnicodeDecodeError):
        return ""
    finally:
        os.close(fd)
    if not _A_VERSION.fullmatch(text):
        return ""
    # Belt and braces: a version the credential remover would touch is no version this prints.
    return text if credentials.redact(text) == text else ""


# --- what is where -----------------------------------------------------------


def _skills_in(folder: Path) -> list[str]:
    """The skills in a folder: a directory holding a SKILL.md. Sorted, so output is stable."""
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir()
                  if not p.is_symlink() and p.is_dir() and (p / SKILL_FILE).is_file())


def _settled(path: Path) -> Path:
    """A path with its links followed as far as they go, whether or not the end exists."""
    return Path(os.path.realpath(path))


def _points_at(link: Path) -> Path:
    """Where a link leads. The folders on the way are settled; the last name is not.

    A relative target is read from where the link sits, never from where we
    happen to be. The last name is left alone so that a link AT a skill and a
    link at whatever that skill is itself a link to are not confused.
    """
    target = Path(link.readlink())
    target = target if target.is_absolute() else link.parent / target
    return _settled(target.parent) / target.name


def _ours(link: Path, roots: list[Path]) -> bool:
    """A link is ours when it is EXACTLY the link we would have made for that name.

    That is: a symlink pointing at an immediate child of `shipped/` or `own/`
    with the link's own name. Not merely something under those folders -- a
    link somebody else made, called something else and aimed into `own/`, is
    theirs. A link of the right shape whose skill has since been deleted is
    still ours, because it is still what we made.

    This is the whole record of what `install` made: nothing is written down,
    because the shape of the link answers it.
    """
    if not link.is_symlink():
        return False
    return _points_at(link) in [root / link.name for root in roots]


def _roots() -> list[Path]:
    return [_settled(shipped_dir()), _settled(own_dir()), _settled(org_dir())]


def plan(shipped: list[str] | None = None, gone: frozenset[str] | set[str] = frozenset()) -> dict:
    """What linking would do, in every Controller, said before anything is done. Creates nothing.

    `shipped` names the shipped skills when the caller already knows them (the
    refresh has just reported them); otherwise they are read from `shipped/`.

    `gone` names the organisation skills the team's lines no longer carry, as the install found them: one is
    never linked again, so the command that took its links away sticks (TEAM-18; the review round's fix of
    2026-10-19). One still linked stays linked, and is listed as linked.

    Each entry carries the Controller it belongs to, and the lists stay flat:
    what the user agrees to is every new link, and a skill that is new to one
    Controller and already in another is two different facts about one skill.
    """
    theirs = _skills_in(shipped_dir()) if shipped is None else sorted(shipped)
    mine = _skills_in(own_dir())
    # The organisation's, laid by `install_org_skills`. A name a shipped or own skill already has is theirs.
    team = [] if org_dir().is_symlink() else _skills_in(org_dir())
    every = theirs + [n for n in mine if n not in theirs]
    every += [n for n in team if n not in every]

    def where_it_is(name):
        return SHIPPED if name in theirs else OWN if name in mine else ORG

    folders = {SHIPPED: shipped_dir(), OWN: own_dir(), ORG: org_dir()}

    seen, to_link, already, left_alone, shadowed = [], [], [], [], []
    for who in controllers():
        where = who["dir"]
        entry_for_them = {"name": who["name"], "dir": str(where)}
        settled = _settled(where)
        if settled != where:
            # A dotfiles setup links a Controller's skills directory somewhere
            # else. That is the user's own arrangement and is supported; where
            # the links will really land is said before the user agrees.
            entry_for_them["settles_at"] = str(settled)
        seen.append(entry_for_them)
        for name in every:
            kept_in = where_it_is(name)
            folder = folders[kept_in]
            entry = {"name": name, "where": kept_in,
                     "points_at": str(folder / name), "link": str(where / name),
                     "controller": who["name"]}
            link = where / name
            never_again = kept_in == ORG and name in gone  # no link is planned for it, so none is spoken of
            if not os.path.lexists(link):
                if not never_again:
                    to_link.append(entry)
            elif link.is_symlink() and _points_at(link) == _settled(folder) / name:
                already.append(entry)
            elif not never_again:
                # Anything else at that name stays, whoever made it: install
                # adds and never replaces, so even a link of ours aimed at the
                # other folder is left for the user to decide about.
                left_alone.append({**entry, "why": _what_is_there(link, installing=True)})
    for name in mine:
        if name in theirs:
            shadowed.append({
                "name": name,
                "why": f"a skill that ships with Routemark is already called {name!r}, so the one "
                       f"in {own_dir()} is not linked. Rename it, or call it {name}{ADDENDUM[0]} "
                       f"or {name}{ADDENDUM[1]} for an addendum to the shipped one.",
            })
    return {"controllers": seen, "to_link": to_link, "already": already,
            "left_alone": left_alone, "shadowed": shadowed, "linked": [], "agreed": False}


def _what_is_there(link: Path, installing: bool = False) -> str:
    """Why something already in the Controller's directory is left exactly as it is.

    `installing`: said at a name Routemark would link, so how to have its link there is said too. `remove`
    lists everything in the folder that is not Routemark's, the user's own skills among them: it says only
    that each was left, and offers no command for one (it was linking nothing, and has no skill of most of
    those names).
    """
    if link.is_symlink() and not installing:
        return (f"{link} is a link, to {link.readlink()}, that Routemark did not make, so it was left "
                "exactly as it is.")
    if link.is_symlink() and _ours(link, _roots()):
        # Aimed at Routemark's other folder: `remove` takes away exactly the links `_ours` names.
        return (f"{link} is a link Routemark made, to {link.readlink()}. Routemark adds links and never "
                "replaces one, so it was left exactly as it is and nothing was linked in its place. To "
                "have Routemark make it again, run `routemark skills remove`, then `routemark skills install`.")
    if link.is_symlink():
        # Not Routemark's, so `remove` leaves it too: moving it is the one way, and where to is the user's.
        return (f"{link} is already a link, to {link.readlink()}, and not one Routemark made. Routemark adds "
                "links and never replaces one, so it was left exactly as it is and nothing was linked in its "
                "place. To have Routemark's link there instead, move this one aside: where to is yours to "
                f"choose, so set SOMEWHERE_ELSE to it, then run `mv -n {shlex.quote(str(link))} "
                '"$SOMEWHERE_ELSE"` and `routemark skills install`.')
    what = "directory" if link.is_dir() else "file"
    if not installing:
        return f"{link} is a {what} that Routemark did not make, so it was left exactly as it is."
    return (f"{link} is a {what}, not a link Routemark made. It was left alone and nothing was "
            "linked in its place. Rename it if you want Routemark's skill of that name.")


# --- the organisation's skills (the intelligence round, 2026-10-17) ----------------
#
# A team service hands each member's machine a briefing, and the briefing carries the organisation's
# approved skill, one text per scope: the organisation, or one of its projects. `install` lays each
# in `skills/org/org-<short name>[-<project>]/`, beside `shipped/` and `own/` and linked into each
# Controller the way theirs are. It is the ORGANISATION's text, approved on the service, so a machine
# never edits it: it is replaced by content, and a copy changed here is put back and said so.
#
# What decides a replacement is the sha256 of the text, kept in a sidecar line (`installed.sha256`)
# and compared with the text that would be written. Nothing here reads the briefing's own counter.
# `installed.from` says whose it is, for saying so when the scope or the connection is gone; Routemark
# never takes a laid one away by itself, and never links again one the team's lines no longer carry.
# Nothing here is a stop: the free package never fails for a team fact, so whatever cannot be laid
# is said in one line and `install` goes on.

ORG = "org"
ORG_SIDECAR = "installed.sha256"
ORG_OWNER = "installed.from"
ORG_CAP = 64 * 1024         # the most of one laid file that is read back
ORG_TEXT_CAP = 8000         # the most of one approved text, as the service holds it
ORG_WORD = 40               # the longest a name or a project makes in a folder's name
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December")
_NOT_A_WORD = re.compile(r"[^a-z0-9]+")
_A_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]*")
_A_DATE = re.compile(r"[0-9]{1,2} [A-Z][a-z]{2,8}")
_A_SCOPE = re.compile(r"-|[a-z0-9][a-z0-9-]{0,39}")
_A_DIGEST = re.compile(r"[a-f0-9]{64}")


def org_dir() -> Path:
    return skills_dir() / ORG


def _word(text: str) -> str:
    """A name made a plain folder word: lower case, a dash for anything not a letter or a digit, 40 characters."""
    return _NOT_A_WORD.sub("-", text.lower()).strip("-")[:ORG_WORD].strip("-")


def _shown(org: str) -> str:
    """The organisation's name as the lines say it: the first letter large when the name is a plain one."""
    if _A_SAFE_NAME.fullmatch(org):
        return org[:1].upper() + org[1:]
    return _word(org) or "The organisation"


def _said_date(stamp: str) -> str | None:
    """`17 October`, read off an ISO time the service wrote (UTC). None for anything that is not a time with a zone."""
    from datetime import datetime, timezone

    try:
        when = datetime.fromisoformat(stamp)
    except ValueError:
        return None
    if when.tzinfo is None:
        return None
    when = when.astimezone(timezone.utc)
    return f"{when.day} {_MONTHS[when.month - 1]}"


def _the_briefing_read(org: str, say) -> dict | None:
    """An organisation's briefing for `skills install`: read live within its bound and kept, else the copy kept
    on this machine (the follow-up round, 2026-10-18: the same read `delegate` makes), with one line saying
    which, and one more when it holds no guidance at all. None when there is neither. Never raises: a read
    that fails stops nothing, and the kept copy is used as before.
    """
    from . import organisations

    try:
        # The install only plans, so it waits longer than `delegate` (the founder's yes of 2026-10-19), and
        # its line names the bound it waited.
        bound = organisations.PLANNING_BOUND
        answer = organisations.within_the_bound(org, bound)
        if isinstance(answer, dict):
            document, how = answer, organisations.LIVE
        else:
            document = organisations.briefing(org)
            how = answer  # NEWER_FORMAT, TIMED_OUT, NO_ANSWER or NOT_ASKED: the line says which
        said = [organisations.briefing_said(org, how, document, bound=bound)]
        if document is not None and not document["skill"]:
            said.append(f"{_shown(org)} has no approved guidance yet; nothing to install for it.")
    except Exception:  # optional team facts never stop local work
        return None
    for line in said:
        say(line)
    return document


def _kept_skills(org: str, document: dict | None) -> list[dict] | None:
    """The `skill` entries of an organisation's briefing, or None when there is no usable briefing.

    `document` was read through `organisations` (format 1, this organisation, every section in shape); an entry
    whose scope, date, approver or text is not usable here is left out and the others are kept. Absent is not
    an error.
    """
    from . import organisations

    if document is None:
        return None
    found = []
    for one in document["skill"]:
        scope, project = one["scope"], None
        if set(scope) == {"project"} and organisations._plain(scope["project"]) and _word(scope["project"]):
            project = scope["project"]
        elif not (set(scope) == {"organisation"} and scope["organisation"] is True):
            continue
        date = _said_date(one["approved_at"])
        if (date is None or not organisations._plain(one["approved_by"])
                or not one["text"].strip() or len(one["text"]) > ORG_TEXT_CAP):
            continue
        found.append({"project": project, "text": one["text"].strip(), "date": date,
                      "by": one["approved_by"]})
    return found


def _in_scope(shown: str, project: str | None) -> str:
    return f"{shown}'s guidance" + (f" for {_word(project)}" if project else "")


def _laid_name(org: str, project_word: str | None) -> str:
    """The name of the folder an organisation's skill is laid in: `org-`, the organisation's word, and the
    project's word where the skill is a project's."""
    return "org-" + _word(org) + (("-" + project_word) if project_word else "")


def _org_text(org: str, entry: dict) -> tuple[str, str]:
    """(the folder's name, the SKILL.md as it is written) for one entry of an organisation's briefing."""
    shown, project = _shown(org), entry["project"]
    name = _laid_name(org, _word(project) if project else None)
    for_whom = "its members" + (f" on {_word(project)}" if project else "")
    description = (f"{shown}'s guidance for {for_whom}, approved {entry['date']} on the team service. "
                   "Routemark installs it and never edits it.")
    heading = f"# {shown}'s guidance for {for_whom} (approved {entry['date']} by {entry['by']})"
    return name, f"---\nname: {name}\ndescription: {description}\n---\n{heading}\n\n{entry['text']}\n"


def _owner_lines(org: str, entry: dict) -> str:
    return f"{org}\n{_word(entry['project']) if entry['project'] else '-'}\n{entry['date']}\n"


def _read_small(directory: int, name: str) -> bytes | None:
    """One small file of a laid folder, opened without following a link: its bytes, or None for anything else."""
    try:
        descriptor = os.open(name, _A_FILE_ITSELF, dir_fd=directory)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        data = b""
        while len(data) <= ORG_CAP:
            more = os.read(descriptor, ORG_CAP + 1 - len(data))
            if not more:
                break
            data += more
    except OSError:
        return None
    finally:
        os.close(descriptor)
    return data if len(data) <= ORG_CAP else None


def _owned_by(folder: int) -> tuple[str, str | None, str] | None:
    """Whose a laid folder is: (organisation, project word or None, the date approved). None when it does not say."""
    from . import organisations

    raw = _read_small(folder, ORG_OWNER)
    try:
        lines = raw.decode("ascii").split("\n") if raw is not None else []
    except UnicodeDecodeError:
        return None
    if len(lines) != 4 or lines[3] != "":
        return None
    org, scope, date = lines[:3]
    if not (organisations._plain(org) and _A_SCOPE.fullmatch(scope) and _A_DATE.fullmatch(date)):
        return None
    return org, None if scope == "-" else scope, date


def _how_a_laid_folder_stands(top: int, name: str, text: bytes, owner: bytes) -> str:
    """`new`, `same`, `mended`, `replaced` or `edited`: what laying this text over what is there would be.

    Decided by content. The sidecar holds the digest of what was written; the file on disk is hashed again.
    """
    folder, _ = _folder_itself(name, top)
    if folder is None:
        return "new" if _kind_in(top, name) is None else "edited"
    try:
        on_disk = _read_small(folder, SKILL_FILE)
        sidecar = _read_small(folder, ORG_SIDECAR)
        owned = _read_small(folder, ORG_OWNER)
    finally:
        os.close(folder)
    wanted = hashlib.sha256(text).hexdigest()
    kept = sidecar.decode("ascii", "replace").strip() if sidecar is not None else ""
    if on_disk is None:
        return "edited"
    here = hashlib.sha256(on_disk).hexdigest()
    if here == wanted:
        return "same" if (kept == wanted and owned == owner) else "mended"
    return "replaced" if _A_DIGEST.fullmatch(kept) and here == kept else "edited"


_A_NEW_FILE = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW  # made here, never through a link


def _kind_in(folder: int, name: str) -> int | None:
    """The mode of `name` in the open folder, the link itself and never what it leads to; None when nothing is there."""
    try:
        return os.stat(name, dir_fd=folder, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return None


def _still_the_folder(skills_folder: int, top: int) -> bool:
    """Whether `org` in the open `skills/` is still the very directory `top` was opened on: a directory itself,
    never a link, with the same device and inode. Asked just before a swap, as the sandbox's folder is."""
    try:
        there = os.stat(ORG, dir_fd=skills_folder, follow_symlinks=False)
    except OSError:
        return False
    held = os.fstat(top)
    return stat.S_ISDIR(there.st_mode) and (there.st_dev, there.st_ino) == (held.st_dev, held.st_ino)


def _remove_in(folder: int, name: str) -> None:
    """Take `name` away inside the open folder: a link or a file unlinked and never followed, a folder removed
    whole relative to the descriptor. Nothing there: nothing done."""
    seen = _kind_in(folder, name)
    if seen is None:
        return
    if stat.S_ISDIR(seen):
        shutil.rmtree(name, dir_fd=folder)
    else:
        os.unlink(name, dir_fd=folder)


def _write_new(folder: int, name: str, data: bytes) -> None:
    """A new file in the open folder, read-only from the start, as the shipped skills' files are."""
    descriptor = os.open(name, _A_NEW_FILE, 0o444, dir_fd=folder)
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(descriptor, view):]
    finally:
        os.close(descriptor)


def _lay(skills_folder: int, top: int, name: str, text: bytes, owner: bytes) -> bool:
    """Put one organisation skill in place whole: built beside the old one inside the open `org/` and swapped in,
    the old one kept until then. Every step is relative to the descriptors `skills_folder` (`skills/`) and `top`
    (`skills/org`), never to a path resolved again. Whether it was laid: not when `skills/org` is no longer the
    folder that was opened, and then nothing is left of the attempt."""
    building, replaced = f".new-{name}", f".old-{name}"
    _remove_in(top, building)
    _remove_in(top, replaced)
    os.mkdir(building, 0o755, dir_fd=top)
    try:
        made = os.open(building, _A_DIRECTORY_ITSELF, dir_fd=top)
        try:
            _write_new(made, SKILL_FILE, text)
            _write_new(made, ORG_SIDECAR, (hashlib.sha256(text).hexdigest() + "\n").encode("ascii"))
            _write_new(made, ORG_OWNER, owner)
        finally:
            os.close(made)
        if not _still_the_folder(skills_folder, top):
            _remove_in(top, building)
            return False
        moved_aside = _kind_in(top, name) is not None
        if moved_aside:
            os.rename(name, replaced, src_dir_fd=top, dst_dir_fd=top)
        try:
            os.rename(building, name, src_dir_fd=top, dst_dir_fd=top)
        except BaseException:
            if moved_aside:
                os.rename(replaced, name, src_dir_fd=top, dst_dir_fd=top)
            raise
        _remove_in(top, replaced)
    except BaseException:
        _remove_in(top, building)
        raise
    return True


def _why_not_laid(skills_folder: int) -> str:
    """Why `skills/org` is no folder to write in, in the install's own words."""
    seen = _kind_in(skills_folder, ORG)
    if seen is not None and stat.S_ISLNK(seen):
        return f"{org_dir()} is a link, and Routemark writes nothing through a link."
    if seen is None or not stat.S_ISDIR(seen):
        return f"{org_dir()} is not a folder."
    return f"{org_dir()} was replaced while Routemark was laying it."


def _laid_folders() -> list[tuple[str, tuple[str, str | None, str] | None]]:
    """Each folder laid in `org/`: (its name, whose it says it is, or None). Real folders only; a link is no folder."""
    if org_dir().is_symlink() or not org_dir().is_dir():
        return []
    try:
        top = os.open(org_dir(), _A_DIRECTORY_ITSELF)
    except OSError:
        return []
    found = []
    try:
        for name in sorted(os.listdir(top)):
            if name.startswith("."):
                continue
            folder, _ = _folder_itself(name, top)
            if folder is None:
                continue
            try:
                found.append((name, _owned_by(folder)))
            finally:
                os.close(folder)
    finally:
        os.close(top)
    return found


def org_skill_is_installed(org: str) -> bool:
    """Whether a skill of this organisation's is laid in Routemark's home. Reads only; never raises."""
    try:
        return any(owner is not None and owner[0] == org for _, owner in _laid_folders())
    except OSError:
        return False


def org_skills_said(org: str) -> list[str]:
    """One line for each skill of this organisation's that is laid. None laid: no lines."""
    try:
        laid = [(name, owner) for name, owner in _laid_folders() if owner is not None and owner[0] == org]
    except OSError:
        return []
    return [credentials.redact(f"{_in_scope(_shown(org), project)} is laid beside Routemark's skills as "
                               f"{name} (approved {date}).")
            for name, (_, project, date) in laid]


def install_org_skills(say=print, gone: set[str] | None = None) -> list[dict]:
    """Lay or replace the organisation skills, for every organisation this machine is connected to.

    Nothing is made when there is nothing to lay, and nothing is said when nothing changed, but for a laid
    skill the team's lines no longer carry: it stays, and each install says so while it is still linked.
    `gone`, when given, is filled with the names of those skills before anything is laid, for the plan that
    never links one again. Returns what was done, as {name, did}. Never raises for a team fact: what cannot
    be done is said in one line.
    """
    try:
        return _lay_org_skills(lambda line: say(credentials.redact(line)), set() if gone is None else gone)
    except (OSError, ValueError) as error:
        say(f"The team's guidance was not installed: Routemark could not write it ({type(error).__name__}).")
        return []


def _still_linked(name: str) -> bool:
    """Whether a Controller holds the very link Routemark makes for this organisation skill (the plan's own
    "already linked" test)."""
    folder = _settled(org_dir()) / name
    return any((who["dir"] / name).is_symlink() and _points_at(who["dir"] / name) == folder
               for who in controllers())


def _lay_org_skills(say, gone: set[str]) -> list[dict]:
    from . import organisations

    connected = organisations.connected()
    wanted: dict[str, dict] = {}   # folder name -> {org, entry, text, owner}
    protected: set[str] = set()    # folders left as they are this time (their text was not laid)
    unknown: set[str] = set()      # connected, but no usable briefing is kept: what they have stays
    skipped = []
    for org in connected:
        entries = _kept_skills(org, _the_briefing_read(org, say))
        if entries is None:
            unknown.add(org)
            continue
        if not _word(org):
            continue
        for entry in entries:
            name, text = _org_text(org, entry)
            if name in wanted or name in protected:
                skipped.append(f"{_in_scope(_shown(org), entry['project'])} was not installed: another entry "
                               f"already uses the same folder name, {name}.")
                continue
            if credentials.redact(text) != text:
                protected.add(name)
                skipped.append(f"{_in_scope(_shown(org), entry['project'])} was not installed: its text looks "
                               "as if it holds a credential, so Routemark left it out.")
                continue
            wanted[name] = {"org": org, "entry": entry, "text": text.encode("utf-8"),
                            "owner": _owner_lines(org, entry).encode("ascii", "replace")}
    for line in skipped:
        say(line)
    # Routemark never takes a laid organisation skill away by itself (Codex's package review, row 7): one
    # whose scope is gone from the team's lines, or whose organisation is no longer connected, stays where
    # it is with its links, and is said while it is still linked; it is never linked again, so the command
    # said for it sticks (the review round's fix, 2026-10-19). One whose organisation is connected with no
    # usable briefing kept is not known to be gone, and is left without a word.
    no_longer = [(name, owner) for name, owner in _laid_folders()
                 if name not in wanted and name not in protected and owner is not None and owner[0] not in unknown]
    gone.update(name for name, _ in no_longer)
    stays = [_stays_said(name, owner) for name, owner in no_longer if _still_linked(name)]
    done = []
    if wanted:
        _lay_wanted(wanted, say, done)
    for line in stays:
        say(line)
    return done


def _stays_said(name: str, owner: tuple[str, str | None, str]) -> str:
    """The line for a laid organisation skill the team's lines no longer carry, with the exact command that
    takes it away, filled in (TEAM-18 as the founder reworded it on 2026-10-19). The folder's name is off the
    state home, so it is read as narrowly as it can be: a command is built from it only when it is the very
    name Routemark lays for whose it says it is, and a folder named otherwise is said without one. Said
    through the remover every install line goes through (`install_org_skills`)."""
    said = (f"{_in_scope(_shown(owner[0]), owner[1])} is no longer in the team's lines; it stays here until you "
            "take it away")
    if name == _laid_name(owner[0], owner[1]):
        return f"{said}: `routemark skills remove {name}`."
    return f"{said}."


def _lay_wanted(wanted: dict, say, done: list) -> None:
    """Lay each wanted organisation skill that is not already laid as it should be, saying what was done."""
    skills_folder, top, why = _the_org_folder(make=True)
    if top is None:
        if why is not None:
            say(f"The team's guidance was not installed: {why}")
        return
    try:
        for name, one in wanted.items():
            entry, whose = one["entry"], _in_scope(_shown(one["org"]), one["entry"]["project"])
            standing = _how_a_laid_folder_stands(top, name, one["text"], one["owner"])
            if standing == "same":
                continue
            if not _lay(skills_folder, top, name, one["text"], one["owner"]):
                say(f"{whose} was not installed: {_why_not_laid(skills_folder)}")
                continue
            if standing == "mended":
                continue  # the text was right; only its record beside it was mended
            done.append({"name": name, "did": standing})
            say({"new": f"{whose} was laid beside Routemark's skills as {name} (approved {entry['date']}). "
                        "Routemark installs it and never edits it.",
                 "replaced": f"{whose} was replaced with the version approved {entry['date']}.",
                 "edited": f"{whose} had been changed on this machine; Routemark put back the approved "
                           f"text ({entry['date']}). It is the organisation's to change, on the team "
                           "service."}[standing])
    finally:
        os.close(top)
        os.close(skills_folder)


def _the_org_folder(make: bool) -> tuple[int | None, int | None, str | None]:
    """`skills/` and `skills/org` opened as the directories themselves, never through a link, `org` made first
    when `make`: (skills, org, None). Otherwise (None, None, why), why None when there is simply no folder."""
    folder = skills_dir()
    if make:
        folder.mkdir(parents=True, exist_ok=True)
    try:
        skills_folder = os.open(folder, _A_DIRECTORY_ITSELF)
    except FileNotFoundError:
        return None, None, None
    try:
        if make:
            try:
                os.mkdir(ORG, 0o755, dir_fd=skills_folder)
            except FileExistsError:
                pass
        try:
            return skills_folder, os.open(ORG, _A_DIRECTORY_ITSELF, dir_fd=skills_folder), None
        except FileNotFoundError:
            why = None
        except OSError:
            why = _why_not_laid(skills_folder)
    except BaseException:
        os.close(skills_folder)
        raise
    os.close(skills_folder)
    return None, None, why


# --- install -----------------------------------------------------------------


def _agreed(agree) -> bool:
    """The user's yes: given as a yes or no, or as something to ask when there is a new link."""
    return bool(agree() if callable(agree) else agree)


def _theirs(entries: list[dict], name: str) -> list[dict]:
    return [entry for entry in entries if entry["controller"] == name]


def _say_the_plan(shown: dict, say) -> None:
    for who in shown["controllers"]:
        name, where = who["name"], who["dir"]
        say(f"\n{name}, which reads its skills from {where}:")
        for entry in _theirs(shown["to_link"], name):
            say(f"  link {entry['link']}  ->  {entry['points_at']}")
        for entry in _theirs(shown["already"], name):
            say(f"  already linked, and correct: {entry['link']}")
        for entry in _theirs(shown["left_alone"], name):
            say(f"  left alone: {entry['why']}")
        if "settles_at" in who:
            say(f"  {where} leads to {who['settles_at']}, so that is where these links will "
                "really land.")
    for entry in shown["shadowed"]:
        say(f"  not linked: {entry['why']}")
    if shown["to_link"]:
        # The Controllers that get a link, not every one found: one with all its links already in
        # place is getting nothing (ROU-69).
        where = ", ".join(who["name"] for who in shown["controllers"] if _theirs(shown["to_link"], who["name"]))
        say(f"\nThat is {len(shown['to_link'])} new link(s), in the skills directory of "
            f"{where}. Routemark's skills are written for the Controller to read. A delegate "
            "may load them from here too: some harnesses read this directory, and a real run has "
            "shown one doing it. Each skill opens by telling a delegate to ignore it, and a "
            "harness's own skill says whether it does this and how to turn it off.")


def install(agree, shipped: Path | None = None, say=print) -> dict:
    """Refresh the shipped skills, then link every skill into the Controller, on the user's yes.

    The refresh is Routemark's own housekeeping in its own home, and happens
    either way. What waits for the user is the Controller's directory and every
    new link in it, which is what Q-18 asks for the same care as installing
    software.

    This only ever ADDS a link. Anything already at a name is left as it is,
    and what is there is looked at again at the moment of linking rather than
    trusted from the preview.
    """
    state.open_home()
    refreshed = refresh_shipped(shipped)
    say(f"Routemark's shipped skills were brought up to this version "
        f"({len(refreshed['skills'])} skill(s)).")
    gone: set[str] = set()  # the organisation skills the team's lines no longer carry: never linked again
    install_org_skills(say, gone)  # the organisation's own, when the machine is connected to one; else nothing
    own_dir().mkdir(parents=True, exist_ok=True)  # the folder itself; nothing inside it, ever
    shown = plan(shipped=refreshed["skills"], gone=gone)
    _say_the_plan(shown, say)
    if not shown["controllers"]:
        # Not a stop and not a failure: there is simply nowhere for a skill to
        # be read from yet. Say which Controllers were looked for and where, so
        # that somebody whose Controller keeps its home elsewhere can point
        # Routemark at it rather than guess why nothing happened.
        say(f"Routemark could not see {CONTROLLER} or {CODEX} on this machine, so it has linked "
            f"nothing. It looks for a Controller's own home: `{CONTROLLER_HOME}` or "
            f"`~/{CONTROLLER_FOLDER}` for {CONTROLLER}, `{CODEX_HOME}` or `~/{CODEX_FOLDER}` for "
            f"{CODEX}. The skills themselves are in {skills_dir()} either way. Install a "
            "Controller, or set that variable, and run `routemark skills install` again.")
        return shown
    named = ", ".join(who["name"] for who in shown["controllers"])
    if not shown["to_link"]:
        say(f"There is nothing new to link into {named}.")
        return shown
    if not _agreed(agree):
        say("Nothing was linked. Run `routemark skills install --yes` to make the link(s) above.")
        return shown
    linked, left_alone = [], list(shown["left_alone"])
    for entry in shown["to_link"]:
        link = Path(entry["link"])
        # The Controller's own directory, made on demand and only once there is
        # something to put in it: nothing is created before the user's yes.
        link.parent.mkdir(parents=True, exist_ok=True)
        try:
            if os.path.lexists(link):
                raise FileExistsError(link)
            link.symlink_to(entry["points_at"])
        except FileExistsError:
            # Between the preview and here, something took that name. Whatever
            # it is, it is not ours to replace.
            why = _what_is_there(link, installing=True)
            left_alone.append({**entry, "why": why})
            say(f"  left alone: {why}")
            continue
        linked.append(entry)
        say(f"Linked {link} -> {entry['points_at']}.")
    shown["linked"], shown["to_link"], shown["agreed"] = linked, [], True
    shown["left_alone"] = left_alone
    return shown


# --- remove ------------------------------------------------------------------


def removal_plan(name: str | None = None) -> dict:
    """The links Routemark made in every Controller, and what in those directories is not ours: every entry,
    or, with `name`, the entries of that one name alone (a skill's folder name: shipped, own or the
    organisation's)."""
    roots = _roots()
    seen, to_remove, left_alone = [], [], []
    for who in controllers():
        where = who["dir"]
        seen.append({"name": who["name"], "dir": str(where)})
        for link in sorted(where.iterdir()) if where.is_dir() else []:
            if name is not None and link.name != name:
                continue
            if _ours(link, roots):
                to_remove.append({"name": link.name, "link": str(link),
                                  "points_at": str(link.readlink()),
                                  "controller": who["name"]})
            else:
                left_alone.append({"name": link.name, "link": str(link),
                                   "why": _what_is_there(link), "controller": who["name"]})
    return {"controllers": seen, "to_remove": to_remove, "left_alone": left_alone,
            "removed": [], "agreed": False}


def remove(agree, say=print, name: str | None = None) -> dict:
    """Take away exactly the links Routemark made: every one, or, with `name`, that one skill's alone (the
    founder's 1c of 2026-10-18, "A"). The skills themselves stay in the home, an organisation's laid skill
    among them: Routemark never removes one by itself.

    What each entry is is looked at again at the moment it is taken away,
    after the user's yes: between the preview and here somebody could have put
    something else at that name, and that something else is not ours to delete.
    """
    shown = removal_plan(name)
    for entry in shown["to_remove"]:
        say(f"  take away {entry['link']}  ->  {entry['points_at']}")
    for entry in shown["left_alone"]:
        say(f"  left alone: {entry['why']}")
    if not shown["to_remove"]:
        where = ", ".join(who["dir"] for who in shown["controllers"])
        if not where:
            say(f"Routemark could not see {CONTROLLER} or {CODEX} on this machine, so there is no "
                "link of its own to take away.")
        elif name is not None:
            from .progress import _as_data

            say(f"Routemark has no link for the skill {_as_data(name, 80)} in {where} to take away.")
        else:
            say(f"Routemark has no link in {where} to take away.")
        return shown
    say(f"\nThe skills themselves stay in {skills_dir()}. Only the link(s) above go.")
    if not _agreed(agree):
        # A name here is one a link of ours has, so the command below is the one that takes it away.
        command = "routemark skills remove " + (f"{shlex.quote(name)} " if name is not None else "") + "--yes"
        say(f"Nothing was taken away. Run `{command}` to take away the link(s) above.")
        return shown
    roots = _roots()
    removed, left_alone = [], list(shown["left_alone"])
    for entry in shown["to_remove"]:
        link = Path(entry["link"])
        if not _ours(link, roots):  # looked at again, here, not trusted from the preview
            why = _what_is_there(link) if os.path.lexists(link) else f"{link} is already gone."
            left_alone.append({"name": entry["name"], "link": entry["link"], "why": why,
                               "controller": entry["controller"]})
            say(f"  left alone: {why}")
            continue
        link.unlink()  # a symlink of ours, removed as a link and never followed
        removed.append(entry)
        say(f"Took away {link}.")
    shown["removed"], shown["to_remove"], shown["agreed"] = removed, [], True
    shown["left_alone"] = left_alone
    return shown


# --- the checker (Q-18) -------------------------------------------------------
#
# A skill that names a `routemark` command or flag the command line does not
# have would send the Controller down a dead end. The commands are read out of
# the real parser, so there is no second list to keep in step.

RUN = "routemark "
HANDOVER = "**For the user to run, in person:**"

# The two commands that are the user's in person: the Controller prints them
# and hands them over. A skill may show them only under the line above.
IN_PERSON = ("--clear-credential", "--cleared-by", "--waive-review", "--waived-by")

ALWAYS = ("-h", "--help")  # every parser has these

_SPAN = re.compile(r"`([^`\n]+)`")
_PLACEHOLDER = re.compile(r"<[^<>]*>")
_ALTERNATIVES = re.compile(r"^\((.+)\)$")


def _command_tree(parser) -> dict:
    """The real command line, as {options, children, choices}, read from argparse itself."""
    import argparse

    node = {"options": set(), "children": {}, "choices": set()}
    for action in parser._actions:
        if action.option_strings:
            node["options"].update(action.option_strings)
        elif isinstance(action, argparse._SubParsersAction):
            for name, sub in action.choices.items():
                node["children"][name] = _command_tree(sub)
        elif action.choices:
            node["choices"].update(str(choice) for choice in action.choices)
    return node


def the_command_line() -> dict:
    from .cli import _parser  # here, so the command line can import this module

    return _command_tree(_parser())


def _tokens(line: str) -> list[str]:
    """A command line's words, with every <angle bracket placeholder> kept as one word."""
    guarded = _PLACEHOLDER.sub("<>", line)
    try:
        return shlex.split(guarded)
    except ValueError:
        return guarded.split()


def _joined(collected: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """A code block's lines, with `\\` continuations joined onto the line that began them."""
    out, carrying = [], None
    for number, text in collected:
        body = text.rstrip()
        more = body.endswith("\\")
        if more:
            body = body[:-1].rstrip()
        carrying = (number, body) if carrying is None else (carrying[0], f"{carrying[1]} {body.strip()}")
        if not more:
            out.append(carrying)
            carrying = None
    if carrying is not None:
        out.append(carrying)
    return out


def _read(text: str) -> tuple[list, list]:
    """The code in a piece of text: its code blocks, and its inline spans.

    A block is (lines, fenced, handover). `fenced` tells an indented block from
    a fenced one; `handover` says the fence opened straight under the line that
    marks a command as the user's to run in person.
    """
    blocks, spans = [], []
    fence, block, indented, previous = None, None, None, ""
    for number, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if fence is not None:
            if stripped.startswith(fence):
                blocks.append(block)
                fence, block = None, None
            else:
                block[0].append((number, stripped))
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            if indented is not None:
                blocks.append(indented)
                indented = None
            fence, block = stripped[:3], ([], True, previous == HANDOVER)
            continue
        if stripped and (raw.startswith("    ") or raw.startswith("\t")):
            indented = indented or ([], False, False)
            indented[0].append((number, stripped))
            continue
        if indented is not None:
            blocks.append(indented)
            indented = None
        if stripped:
            spans.extend((number, span.strip()) for span in _SPAN.findall(raw))
            previous = stripped
    for left_open in (block, indented):
        if left_open is not None:
            blocks.append(left_open)  # a fence nobody closed still held command lines
    return blocks, spans


def _command_lines(text: str) -> list[dict]:
    """Every line that runs `routemark`, with where it is and what kind of place it is in."""
    blocks, spans = _read(text)
    found = []
    for lines, fenced, handover in blocks:
        for number, line in _joined(lines):
            if line.startswith(RUN):
                found.append({"line": number, "text": line, "fenced": fenced, "handover": handover})
    for number, span in spans:
        if span.startswith(RUN):
            found.append({"line": number, "text": span, "fenced": False, "handover": False})
    return sorted(found, key=lambda record: record["line"])


def _fault(path, record: dict, why: str) -> dict:
    """One thing wrong with a command line. `path` is what the file is called: its path, or its name in a skill."""
    return {"file": str(path), "line": record["line"], "text": record["text"], "why": why}


def _in_person_faults(path, record: dict) -> list[dict]:
    """Rule (c): these two commands are handed to the user, never run by the Controller."""
    carried = [flag for flag in IN_PERSON
               if any(token.split("=", 1)[0] == flag for token in _tokens(record["text"]))]
    if not carried or (record["fenced"] and record["handover"]):
        return []
    return [_fault(path, record,
                   f"{', '.join(carried)} is the user's to run in person, so this line may stand "
                   f"only in a fenced block whose line above is exactly {HANDOVER}. The Controller "
                   "hands this one over and never runs it.")]


def _parser_faults(path, record: dict, tree: dict) -> list[dict]:
    """Rules (a) and (b): the subcommand exists, and every flag belongs to it."""
    node, where, faults, unknown = tree, ["routemark"], [], False
    for token in _tokens(record["text"])[1:]:
        if token == "...":
            continue
        if token.startswith("-") and token != "-":
            flag = token.split("=", 1)[0]
            if flag in ALWAYS or unknown:
                continue  # a placeholder subcommand: this flag cannot be attributed to anything
            if flag not in node["options"]:
                faults.append(_fault(path, record,
                                     f"{flag} is not an option of `{' '.join(where)}`."))
            continue
        if unknown:
            continue  # nothing after an unnamed subcommand can be attributed to anything
        if token == "<>":
            unknown = bool(node["children"])
            continue
        if node["children"]:
            if token in node["children"]:
                node, where = node["children"][token], where + [token]
            else:
                faults.append(_fault(path, record,
                                     f"`{' '.join(where)} {token}` is not a command Routemark has."))
                unknown = True
            continue
        alternatives = _ALTERNATIVES.match(token)
        if alternatives:
            wrong = [a for a in alternatives.group(1).split("|") if a not in node["choices"]]
            if wrong:
                faults.append(_fault(path, record,
                                     f"`{' '.join(where)}` does not accept {', '.join(wrong)}."))
    return faults


def _closing(lines: list[str]) -> int | None:
    """The number of the line of --- that closes a SKILL.md's frontmatter, or None when nothing does."""
    return next((n for n, line in enumerate(lines[1:], start=2) if line.strip() == "---"), None)


def _front(lines: list[str], closing: int) -> dict:
    """What a SKILL.md's frontmatter says: each `key: value` between its two lines of ---."""
    front = {}
    for line in lines[1:closing - 1]:
        key, marked, value = line.partition(":")
        if marked:
            front[key.strip()] = value.strip()
    return front


# The mark that says a value is on the lines set in beneath it, folded (>) or as written (|), with
# what YAML lets stand beside it: how the last line break is kept, and how far the lines are set in.
_ON_THE_LINES_BENEATH = re.compile(r"[>|](?:[+-][1-9]?|[1-9][+-]?)?")
# A value in quotes, whole, with nothing after it but a comment. Inside double quotes a backslash
# and the character after it are one; inside single quotes two of them are the one character.
_IN_DOUBLE_QUOTES = re.compile(r'("(?:[^"\\]|\\.)*")(?:\s+#.*)?')
_IN_SINGLE_QUOTES = re.compile(r"'((?:[^']|'')*)'(?:\s+#.*)?")


def _set_in(line: str) -> int:
    """How far a line is set in: the blanks it begins with."""
    return len(line) - len(line.lstrip())


def _as_one_line(first: str, beneath: list[str]) -> str | None:
    """A frontmatter value as one line of plain words, or None when it cannot be read plainly.

    `first` is what stands after the key's colon and `beneath` the lines set
    in under the key, each without the blanks around it.
    """
    if _ON_THE_LINES_BENEATH.fullmatch(first):
        return " ".join(beneath)
    if first[:1] in (">", "|") or not first:
        # A mark YAML does not have; or nothing on the key's own line, which the checker reads as no
        # description at all (`_frontmatter_faults`). Neither is shown as one.
        return None
    whole = " ".join([first, *beneath])
    if first[0] == '"':
        quoted = _IN_DOUBLE_QUOTES.fullmatch(whole)
        if quoted is None:
            return None
        try:
            # Between double quotes YAML's escapes are JSON's and a few more, so JSON's own reader
            # reads it: one of the few more is not read plainly, and neither is half of a pair of
            # surrogates, which is no text.
            said = json.loads(quoted.group(1), strict=False)
            said.encode("utf-8")
        except ValueError:
            return None
        return " ".join(said.split())
    if first[0] == "'":
        quoted = _IN_SINGLE_QUOTES.fullmatch(whole)
        return " ".join(quoted.group(1).replace("''", "'").split()) if quoted else None
    return whole


def description_of(text: str) -> str | None:
    """What a SKILL.md's frontmatter gives as its description, as one line of plain words. None when it gives none.

    Read to be SHOWN (the console's list, CON-1), so it reads the ways YAML
    lets a value be written that the checker's `_front` does not: on the key's
    own line; going on over lines set in beneath it; on the lines beneath a
    `>` or a `|`, folded or as written, which are joined by one space here
    either way; and in single or double quotes, which are no part of it. A
    value it cannot read plainly is None, never the mark or the quote. The key
    is the frontmatter's own, set in as far as its first line is: a line under
    another key is that key's. The last such key is the one, as it is for the
    checker, which this changes nothing for.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    closing = _closing(lines)
    if closing is None:
        return None
    front = [line for line in lines[1:closing - 1] if line.strip()]
    said = None
    for at, line in enumerate(front):
        key, marked, value = line.partition(":")
        if marked and key.strip() == "description" and _set_in(line) == _set_in(front[0]):
            beneath = []
            for below in front[at + 1:]:
                if _set_in(below) <= _set_in(line):
                    break
                beneath.append(below.strip())
            said = _as_one_line(value.strip(), beneath)
    return said or None


def _no_skill_file(called) -> dict:
    return {"file": str(called), "line": 1, "text": "",
            "why": f"a skill is a directory with a {SKILL_FILE} in it, and there is none here."}


def _frontmatter_faults(text: str, called, folder: str) -> list[dict]:
    """Rule (d): a SKILL.md with a name and a description, and the name is the directory's.

    `text` is the SKILL.md's, `called` what the file is called in a failure,
    and `folder` the name of the directory it is in.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return [{"file": str(called), "line": 1, "text": lines[0] if lines else "",
                 "why": f"{SKILL_FILE} must open with YAML frontmatter: a line of --- , then "
                        "name: and description: , then a line of --- ."}]
    closing = _closing(lines)
    if closing is None:
        return [{"file": str(called), "line": 1, "text": lines[0],
                 "why": "the YAML frontmatter is never closed by a second line of --- ."}]
    front = _front(lines, closing)
    faults = []
    for needed in ("name", "description"):
        if not front.get(needed):
            faults.append({"file": str(called), "line": 1, "text": "",
                           "why": f"the frontmatter of {SKILL_FILE} does not say {needed}."})
    if front.get("name") and front["name"] != folder:
        faults.append({"file": str(called), "line": 1, "text": f"name: {front['name']}",
                       "why": f"the frontmatter calls this skill {front['name']!r}, but its "
                              f"directory is called {folder!r}. They have to match."})
    return faults


def _command_faults(text: str, called, tree: dict) -> tuple[int, list[dict]]:
    """Rules (a) to (c) for one file's text: how many `routemark` lines it has, and what is wrong with them."""
    records = _command_lines(text)
    faults = []
    for record in records:
        faults.extend(_in_person_faults(called, record))
        faults.extend(_parser_faults(called, record, tree))
    return len(records), faults


def _the_recipes(where: Path, root: Path) -> bool:
    """The recipes folder this package ships (`packaged_recipes`), and no other folder of that name: not a skill, so
    asked for no SKILL.md and not listed as one; the commands its READMEs name are still read (Codex W, finding 10)."""
    return (where != root and where.name == RECIPES and not (where / SKILL_FILE).is_file()
            and where.resolve() == packaged_recipes().resolve())


def check(path) -> dict:
    """Read a skill, or a directory of skills, and say what it gets wrong. Writes nothing."""
    root = Path(path)
    if not root.is_dir():
        raise Problem(
            f"{root} is not a directory.",
            "Give `routemark skills check` the path of a skill, or of a directory of skills.",
        )
    folders = ([root] if (root / SKILL_FILE).is_file()
               else sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")))
    tree = the_command_line()
    checked, faults = 0, []
    for where in folders:
        skill_file = where / SKILL_FILE
        if not _the_recipes(where, root):
            faults.extend(_frontmatter_faults(skill_file.read_text(), skill_file, where.name)
                          if skill_file.is_file() else [_no_skill_file(skill_file)])
        for written in sorted(where.rglob("*.md")):
            lines, found = _command_faults(written.read_text(), written, tree)
            checked += lines
            faults.extend(found)
    return {"path": str(root), "skills": [w.name for w in folders if not _the_recipes(w, root)], "checked": checked,
            "failures": faults}


def check_texts(name: str, texts: dict[str, str], tree: dict) -> dict:
    """What `check` finds for ONE skill whose files somebody has already read. It reads nothing.

    For a reader that must not follow a link (the console's document, CON-1):
    `check` reads every `.md` under a folder through whatever links are there,
    and this is handed the texts instead. `name` is the skill's folder's name;
    `texts` is each of its `.md` files by its path from that folder, which is
    what a failure calls the file; `tree` is `the_command_line()`'s answer.
    The rules are `check`'s own, applied by the same functions.
    """
    faults = (_frontmatter_faults(texts[SKILL_FILE], SKILL_FILE, name) if SKILL_FILE in texts
              else [_no_skill_file(SKILL_FILE)])
    checked = 0
    for called, text in texts.items():
        lines, found = _command_faults(text, called, tree)
        checked += lines
        faults.extend(found)
    return {"checked": checked, "failures": faults}


# --- read to be shown (CON-1) --------------------------------------------------
#
# The console shows what a skill says, and a skill in `own/` is a folder a
# Controller wrote. So what is shown is reached in a way nothing in that folder
# can lead out of. `skills/` in the home is opened as the directory itself;
# `shipped/` or `own/` is opened relative to it, a skill's folder relative to
# that, and every folder and file inside a skill relative to the folder it is
# in. No step follows a link but one: `own/` itself may be a link to where the
# user keeps that folder, and it alone is opened as the directory it leads to
# (`_made_here_folder`). A file is read only when it is a regular file,
# and every read has a cap. What was not looked into is handed back with why,
# for the caller to say: it is never followed, and never silently dropped. A
# hidden name inside a skill (one beginning with a dot, a folder a tool keeps)
# is not the skill's text: it is passed over, and how many were is handed back.
# Nothing here writes, and nothing here follows a path a file names.

_A_DIRECTORY_ITSELF = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW  # as `sandbox` and `asks` open one
_A_DIRECTORY_OR_THE_ONE_ITS_LINK_LEADS_TO = os.O_RDONLY | os.O_DIRECTORY  # `own/` alone: `_made_here_folder`
_A_FILE_ITSELF = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK  # never a link, and never a wait on a pipe

FILES_SHOWN = 40             # the most files of one skill that are listed; the rest are counted
FILE_CAP = 512 * 1024        # the most of one file that is read
SKILL_CAP = 2 * 1024 * 1024  # the most of one skill that is read, all its files together
DEEPEST = 8                  # how many folders down inside a skill are looked into
LOOKED_AT = 2000             # the most names looked at inside one skill
# A folder a tool keeps beside what somebody wrote, which is passed over as a name beginning with a
# dot is: counted for the skill, and never opened.
KEPT_BY_A_TOOL = frozenset({"node_modules", "__pycache__"})

# Why something was not looked into, each to follow the word "it".
A_LINK = "is a link, and Routemark does not follow a link"
A_LINK_TO_NO_FOLDER = "is a link, and what it leads to could not be opened as a folder"  # of `own/` alone
NOT_A_FOLDER = "is not a folder"
NOT_A_FILE = "is neither a file nor a folder"
GONE = "is no longer there"


def _unopened(error: OSError) -> str:
    return f"could not be opened ({type(error).__name__})"


def _folder_itself(name, inside: int | None = None) -> tuple[int | None, str | None]:
    """`name` opened as the directory itself, never through a link: (its descriptor, None).

    Otherwise (None, why): None when nothing of that name is there. The open
    decides; the look after a refusal is only for the words, so that a link is
    said to be one.
    """
    try:
        return os.open(name, _A_DIRECTORY_ITSELF, dir_fd=inside), None
    except FileNotFoundError:
        return None, None
    except OSError as error:
        try:
            seen = os.stat(name, dir_fd=inside, follow_symlinks=False).st_mode
        except OSError:
            return None, _unopened(error)
        if stat.S_ISLNK(seen):
            return None, A_LINK
        return None, _unopened(error) if stat.S_ISDIR(seen) else NOT_A_FOLDER


def _made_here_folder(kept: int) -> tuple[int | None, str | None]:
    """`own/` in the open skills folder, as the directory it is or, kept as a link, the one it leads to.

    The ONE link the reader follows (the founder, 2026-10-07): "that one link,
    the folder's own location, and nothing below it". Where the made-here
    folder lives is the user's own arrangement, a dotfiles repository say with
    a link left in its place, and it is the link `routemark skills install`
    already follows (`plan` settles the folder), so the skills behind it are in
    the user's Controllers. It is one open of the one name, relative to the
    skills folder already open: the operating system follows the link and
    hands back a directory or refuses, and nothing is resolved a second time.
    Everything below it is opened as itself, as it is under `shipped/`.

    (its descriptor, None), or (None, why) as `_folder_itself` answers: None
    when nothing of that name is there. As there, the look after a refusal is
    only for the words.
    """
    try:
        return os.open(OWN, _A_DIRECTORY_OR_THE_ONE_ITS_LINK_LEADS_TO, dir_fd=kept), None
    except OSError as error:
        try:
            seen = os.stat(OWN, dir_fd=kept, follow_symlinks=False).st_mode
        except FileNotFoundError:
            return None, None
        except OSError:
            return None, _unopened(error)
        if stat.S_ISLNK(seen):
            return None, A_LINK_TO_NO_FOLDER
        return None, _unopened(error) if stat.S_ISDIR(seen) else NOT_A_FOLDER


def _skill_itself(folder: int, name: str):
    """`name` in an open `shipped/` or `own/`, when it is a skill: (its folder, open; its SKILL.md as seen; None).

    A skill is a folder itself holding a SKILL.md that is a regular file
    itself. Anything else is (None, None, what to say of it): nothing, for a
    name that is simply no skill, and (which name, why) for a link standing
    where the folder or its SKILL.md would be. The caller closes the folder.
    """
    skill, why = _folder_itself(name, folder)
    if skill is None:
        return None, None, None if why in (None, NOT_A_FOLDER) else (name, why)
    try:
        seen = os.stat(SKILL_FILE, dir_fd=skill, follow_symlinks=False)
    except OSError:
        os.close(skill)
        return None, None, None
    if stat.S_ISREG(seen.st_mode):
        return skill, seen, None
    os.close(skill)
    return None, None, (f"{name}/{SKILL_FILE}", A_LINK) if stat.S_ISLNK(seen.st_mode) else None


def _files_in(skill: int, skill_file: os.stat_result) -> tuple[list[dict], list[tuple[str | None, str]], int]:
    """Every regular file under an open skill's folder, what in it was not looked into, and how many hidden names.

    A file is {name, bytes, changed}: its path from the skill's folder, its
    size, and when it was last written. SKILL.md is first and the rest are in
    path order. What was not looked into is (its path, why), or (None, why) for
    the rest of the skill when there were too many names to look at.

    A hidden name is passed over and counted, at any depth: a name that begins
    with a dot, which is not looked at at all, and a folder in `KEPT_BY_A_TOOL`,
    which is not opened. A skill kept in git is still a skill: git's own files
    are not its text, and there are more of them than are listed.
    """
    files = [{"name": SKILL_FILE, "bytes": skill_file.st_size, "changed": skill_file.st_mtime}]
    left_out: list[tuple[str | None, str]] = []
    looked = 1  # the SKILL.md that makes it a skill
    hidden = 0

    def look_into(directory: int, prefix: str, depth: int) -> bool:
        nonlocal looked, hidden
        try:
            names = sorted(os.listdir(directory))
        except OSError as error:
            left_out.append((prefix.rstrip("/") or None, _unopened(error)))
            return True
        for name in names:
            if not prefix and name == SKILL_FILE:
                continue
            if name.startswith("."):
                hidden += 1
                continue
            if looked >= LOOKED_AT:
                left_out.append((None, f"holds more than {LOOKED_AT} names, and Routemark looked at no more"))
                return False
            looked += 1
            path = prefix + name
            try:
                seen = os.stat(name, dir_fd=directory, follow_symlinks=False)
            except OSError as error:
                left_out.append((path, _unopened(error)))
                continue
            if not prefix and name.casefold() == SKILL_FILE.casefold() and os.path.samestat(seen, skill_file):
                # The SKILL.md itself, by the name it has on a file system that does not tell `skill.md`
                # from it (the one macOS has by default): one file, already listed first and counted.
                looked -= 1
                continue
            if stat.S_ISREG(seen.st_mode):
                files.append({"name": path, "bytes": seen.st_size, "changed": seen.st_mtime})
            elif stat.S_ISLNK(seen.st_mode):
                left_out.append((path, A_LINK))
            elif not stat.S_ISDIR(seen.st_mode):
                left_out.append((path, NOT_A_FILE))
            elif name in KEPT_BY_A_TOOL:
                hidden += 1
            elif depth >= DEEPEST:
                left_out.append((path, f"is more than {DEEPEST} folders down, and Routemark does not look that far"))
            else:
                below, why = _folder_itself(name, directory)  # a link put there since the look is refused here
                if below is None:
                    left_out.append((path, why or GONE))
                    continue
                try:
                    if not look_into(below, path + "/", depth + 1):
                        return False
                finally:
                    os.close(below)
        return True

    look_into(skill, "", 0)
    files.sort(key=lambda one: (one["name"] != SKILL_FILE, one["name"]))
    return files, left_out, hidden


def _read_under(skill: int, name: str, cap: int) -> dict | None:
    """One file under an open skill's folder, reached a folder at a time and never through a link.

    The listing looked; this open decides. {bytes: the file's size, cut:
    whether it is longer than `cap`, data: at most `cap` of it}, or None when
    what is there now is not a regular file that can be reached without a link.
    """
    *folders, last = name.split("/")
    held = os.dup(skill)
    try:
        for step in folders:
            below = os.open(step, _A_DIRECTORY_ITSELF, dir_fd=held)
            os.close(held)
            held = below
        descriptor = os.open(last, _A_FILE_ITSELF, dir_fd=held)
    except OSError:
        return None
    finally:
        os.close(held)
    try:
        seen = os.fstat(descriptor)
        if not stat.S_ISREG(seen.st_mode):
            return None
        data = b""
        while len(data) <= cap:
            more = os.read(descriptor, cap + 1 - len(data))
            if not more:
                break
            data += more
    except OSError:
        return None
    finally:
        os.close(descriptor)
    return {"bytes": seen.st_size, "cut": len(data) > cap, "data": data[:cap]}


def _read_skill(skill: int, name: str, skill_file: os.stat_result, read) -> dict:
    """One open skill, as `read_narrowly` answers: its files listed, and those asked for read, within the caps."""
    files, left_out, hidden = _files_in(skill, skill_file)
    listed = files[:FILES_SHOWN]
    wanted = [one["name"] for one in listed if read(one["name"])]
    sizes = {one["name"]: one["bytes"] for one in listed}
    held: dict[str, dict | None] = {}
    unread: list[str] = []
    total = 0
    for at, called in enumerate(wanted):
        if total + min(sizes[called], FILE_CAP) > SKILL_CAP:
            unread = wanted[at:]
            break
        got = _read_under(skill, called, FILE_CAP)
        if got is not None and total + len(got["data"]) > SKILL_CAP:  # it grew after it was listed
            unread = wanted[at:]
            break
        held[called] = got
        total += len(got["data"]) if got is not None else 0
    return {"name": name, "files": listed, "more": len(files) - len(listed), "left_out": left_out,
            "hidden": hidden, "read": held, "unread": unread,
            # The newest date among ALL its files, the ones past FILES_SHOWN among them: what is shown as
            # "changed" is the skill's, not the first forty files' (Codex, 2026-10-07).
            "newest": max(one["changed"] for one in files)}


def read_narrowly(where: str, only: str | None = None, read=lambda name: False) -> dict:
    """What `shipped/` or `own/` in the home holds, read to be shown: never through a link inside it. Writes nothing.

    `where` is SHIPPED or OWN. `only` is one skill's name, to read that one and
    no other: it is read when it is exactly one of the names in the folder.
    `read` says, of a file's path from its skill's folder, whether its contents
    are wanted.

    One link is followed, and it is `own/` itself (the founder, 2026-10-07):
    where the made-here folder is kept is the user's own arrangement, and the
    one link `routemark skills install` already follows, so a link standing
    there is opened as the directory it leads to (`_made_here_folder`). Nothing
    below it is: a skill's folder, its SKILL.md and every folder and file
    inside it are opened as themselves, there as under `shipped/`. `skills/`
    and `shipped/` are Routemark's own, and a link standing where either would
    be is not followed.

    The answer:

    - `there`: whether the folder is in the home: as a directory itself, or,
      for `own/`, as that or a link that leads to one.
    - `why_not`: what stands in the way when something does, as words to follow
      a colon; None when the folder, or the home, is simply not there.
    - `left_out`: what in the folder was not opened, as (name, why): a link
      standing where a skill's folder or its SKILL.md would be.
    - `skills`, in name order, each: `name`; `files`, at most FILES_SHOWN of its
      regular files as {name, bytes, changed}, SKILL.md first and the rest in
      path order; `more`, how many files it has past those; `left_out`, what
      inside it was not looked into, as (path, why), the path None when it is
      the rest of the skill; `hidden`, how many hidden names in it were passed
      over (a name beginning with a dot, a folder in `KEPT_BY_A_TOOL`), which
      are in none of the others; `read`, each file asked for as {bytes, cut, data},
      or None when it could no longer be opened as a regular file;
      `unread`, the files asked for that were not read because SKILL_CAP was
      reached; and `newest`, the newest date among ALL its regular files, those
      past FILES_SHOWN among them.
    """
    found: dict = {"there": False, "why_not": None, "left_out": [], "skills": []}
    which = {SHIPPED: SHIPPED, OWN: OWN}[where]  # one of the two names, and never a path somebody handed in
    home = state.existing_home()
    if home is None:
        return found
    kept, why = _folder_itself(home / SKILLS)
    if kept is None:
        found["why_not"] = why and f"the `{SKILLS}` folder in Routemark's home {why}"
        return found
    try:
        folder, why = _made_here_folder(kept) if which == OWN else _folder_itself(which, kept)
    finally:
        os.close(kept)
    if folder is None:
        found["why_not"] = why and f"it {why}"
        return found
    found["there"] = True
    try:
        names = sorted(os.listdir(folder))
        for name in names if only is None else [only] if only in names else []:
            skill, skill_file, left_out = _skill_itself(folder, name)
            if left_out is not None:
                found["left_out"].append(left_out)
            if skill is None:
                continue
            try:
                found["skills"].append(_read_skill(skill, name, skill_file, read))
            finally:
                os.close(skill)
    finally:
        os.close(folder)
    return found

