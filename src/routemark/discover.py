"""Discover: what is on this machine, and what has worked here (DISC-1, DISC-2)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import stat
from datetime import datetime, timezone
from pathlib import Path

from . import credentials, state
from . import harnesses as adapters

# The most a used-combination file is ever asked to hold: generous for the shape this file
# actually has (three short names, a timestamp, a per-project map), tiny for anything else.
_USED_FILE_CAP = 65536


def _looks_like_a_used_entry(entry) -> bool:
    """Whether `entry` has the shape a used-combination file means, and nothing else: the shape
    is checked before anything in it is trusted (CLAUDE.md's rule for anything read at a fixed
    path)."""
    if not isinstance(entry, dict):
        return False
    if not all(isinstance(entry.get(name), str) and entry.get(name)
               for name in ("harness", "provider", "model")):
        return False
    if not isinstance(entry.get("last_used"), str):
        return False
    if "effort" in entry and not (isinstance(entry["effort"], str) and entry["effort"]):
        return False
    projects = entry.get("projects")
    if projects is not None:
        if not isinstance(projects, dict):
            return False
        if not all(isinstance(seen, dict) for seen in projects.values()):
            return False
    return True


def _read_used_file(path: Path) -> dict | None:
    """One used-combination file, read the way anything Routemark reads at a fixed path must be
    (CLAUDE.md): opened without following a link, checked to be its own regular file, capped, and
    checked to have this file's shape before anything in it is trusted. A link, a directory, a
    file too large to be one of these, invalid UTF-8, invalid JSON, or a dict of the wrong shape
    each read as absent -- never raised, so a delegate that finishes real work is never taken down
    by a used file it cannot read (the fix round, 2026-09-27: invalid UTF-8 in one crashed the
    delegate before its run's own ending facts were written)."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        raw = os.read(fd, _USED_FILE_CAP + 1)
    except OSError:
        return None
    finally:
        os.close(fd)
    if len(raw) > _USED_FILE_CAP:
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    try:
        entry = json.loads(text)
    except json.JSONDecodeError:
        return None
    return entry if _looks_like_a_used_entry(entry) else None


def _used_file_name(harness: str, provider: str, model: str, effort: str | None = None) -> str:
    """The filename `remember` keeps this combination under.

    `effort` (DELEG-4, the Pi round): a level is a fourth part of the name, so a combination given
    one is kept apart from the same three names without it, under the same name with `--<effort>`
    after it. Only when a level was given: every file already on a machine keeps its name.

    Every unsafe character run becomes "_", exactly as it always has, so a file main already
    wrote (a name with nothing unsafe in it) keeps reading under the same name. A short digest of
    the exact three names is appended ONLY when that sanitizing changed something -- two distinct
    combinations whose unsafe characters sanitize to the same text (`org/model` and `org_model`,
    the fix round, 2026-09-27's proven collision) then land in different files instead of sharing
    one and merging their per-project maps."""
    raw = f"{harness}--{provider}--{model}" + (f"--{effort}" if effort is not None else "")
    safe = re.sub(r"[^A-Za-z0-9.-]+", "_", raw)
    if safe == raw:
        return safe
    exact = f"{harness}\x00{provider}\x00{model}" + (f"\x00{effort}" if effort is not None else "")
    digest = hashlib.sha256(exact.encode("utf-8")).hexdigest()[:10]
    return f"{safe}-{digest}"


def harnesses() -> list[dict]:
    """Every harness an adapter can find, as the harness describes itself. No list of what should be there."""
    return [found for adapter in adapters.adapters() if (found := adapter.look()) is not None]


def remember(harness: str, provider: str, model: str, project: str | None = None,
            run: str | None = None, effort: str | None = None) -> None:
    """Note that this harness, provider and model did real work here.

    `project` and `run` (added for Track D, the paperwork round, 2026-09-26) are
    plain facts alongside the ones already kept: which project's run it was, so a
    later default can prefer this project's own last combination over the
    machine's, and which run to name when it says so. Neither is a new kind of
    record and neither changes what this file already meant.

    A per-project MAP (the fix round, 2026-09-27), keyed by project root, holds
    when this combination last worked on each project it has ever worked on and
    which run that was -- so working somewhere else afterwards does not make it
    forget where it worked before (the reviewer's finding 1: a single top-level
    `project`/`run` was overwritten by the next project this combination
    happened to run on). The top-level `last_used`/`run` still name the latest
    call of all, exactly as before, because a call to `remember` is always the
    newest thing that happened: the machine-wide fallback keeps reading them
    unchanged.

    The existing file's map is merged only when that file names exactly this
    combination (the paperwork round's fix round, 2026-09-27): two distinct
    combinations that once shared a file (finding 3) never mix their projects,
    whatever is found sitting under this combination's own filename.

    `effort` (DELEG-4): the level the run was given, the fourth name, kept in the entry and the
    filename only when there was one (`_used_file_name`).
    """
    directory = state.open_home() / "used"
    directory.mkdir(exist_ok=True)
    path = directory / f"{_used_file_name(harness, provider, model, effort)}.json"
    # Microseconds, not the plain seconds every other record uses: two DIFFERENT combinations
    # (different files) can each finish a real attempt within the same second, and the per-project
    # map's whole point is telling which of them worked here LAST. Seconds-only ties would then be
    # broken by nothing meaningful (glob order). Nothing compares this string against another
    # module's seconds-precision timestamp, so the extra precision changes no other invariant.
    now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    projects: dict = {}
    existing = _read_used_file(path)
    if existing is not None and (existing["harness"], existing["provider"], existing["model"],
                                 existing.get("effort")) == (harness, provider, model, effort):
        raw = existing.get("projects")
        if isinstance(raw, dict):
            projects = {root: seen for root, seen in raw.items() if isinstance(seen, dict)}
    entry = {"harness": harness, "provider": provider, "model": model, "last_used": now}
    if effort is not None:
        entry["effort"] = effort
    if run is not None:
        entry["run"] = run
    if project is not None:
        seen = {"last_used": now}
        if run is not None:
            seen["run"] = run
        projects[project] = seen
    if projects:
        entry["projects"] = projects
    path.write_text(json.dumps(entry, indent=2) + "\n")


def used() -> list[dict]:
    home = state.existing_home()
    if home is None or not (home / "used").is_dir():
        return []
    entries = (_read_used_file(path) for path in sorted((home / "used").glob("*.json")))
    return [entry for entry in entries if entry is not None]


def last_used(harness: str, wanted: str | None = None) -> str | None:
    """When this harness -- or this harness with exactly this "provider/model" -- last did real work here.

    Reads the same memory `report()` checks against the machine, and answers
    None when there is none. Nothing acts on this: it is a fact a failure's
    diagnosis can say out loud (DISC-2), asked for only once something has
    already failed.
    """
    times = [entry["last_used"] for entry in used()
             if entry["harness"] == harness
             and (wanted is None or f"{entry['provider']}/{entry['model']}" == wanted)]
    return max(times) if times else None


def _project_seen(entry: dict, project_root: str) -> dict | None:
    """What this used-entry says about THIS project: when it last worked there and on which run,
    or None when the entry says nothing about this project at all.

    Reads the per-project map `remember` keeps. A file main ever wrote (harness, provider, model,
    last_used only, no map at all) says nothing about any one project and reads as None here,
    exactly as it always has: it is still read by `default_combination`'s machine-wide fallback.
    """
    projects = entry.get("projects")
    if isinstance(projects, dict):
        seen = projects.get(project_root)
        return seen if isinstance(seen, dict) else None
    return None


def default_combination(project_root: str, say=lambda _line: None) -> dict | None:
    """DISC-2, Track D (the founder's decision 5, 2026-09-26): what `delegate` uses when it is given
    none of --harness/--provider/--model.

    The last combination that worked (the one meaning of "worked" this file already has:
    `remember`, called only for a run that did work and was not stopped) ON THIS project -- by the
    time it last worked THERE, not by when it was last used anywhere (the fix round, 2026-09-27:
    working somewhere else afterwards must not make this project's own last choice lose to it) --
    else the last that worked on this machine at all, by the ordinary top-level `last_used`.
    Returns None when nothing has worked anywhere -- there is then nothing to default to. The level
    the combination was given is part of it (`effort`, None where none was: DELEG-4).

    Reads no harness's list of models and concludes nothing from one (the founder, 2026-09-20):
    this is a memory of what already worked, not a check against what a harness lists today.

    A used-combination file that does not read as one -- it does not parse, it is not a plain
    file, a link stands where it should be, or it is missing what it should name -- is skipped
    rather than raised: it is said, once, with the file it came from, through `say` (the fix
    round, 2026-09-27, closing a half-written file making this a traceback). No new Problem.
    """
    home = state.existing_home()
    if home is None or not (home / "used").is_dir():
        return None
    entries = []
    for path in sorted((home / "used").glob("*.json")):
        entry = _read_used_file(path)
        if entry is None:
            say(f"A used-combination file could not be read as one, and was skipped: {path}.")
            continue
        entries.append(entry)
    if not entries:
        return None
    here = [(entry, seen) for entry in entries if (seen := _project_seen(entry, project_root)) is not None]
    if here:
        chosen, seen = max(here, key=lambda pair: pair[1].get("last_used") or "")
        return {"harness": chosen["harness"], "provider": chosen["provider"], "model": chosen["model"],
                "effort": chosen.get("effort"), "origin": "this project", "run": seen.get("run")}
    chosen = max(entries, key=lambda entry: entry["last_used"])
    return {"harness": chosen["harness"], "provider": chosen["provider"], "model": chosen["model"],
            "effort": chosen.get("effort"), "origin": "this machine", "run": chosen.get("run")}


def _list_read(harness: dict) -> bool:
    """Whether this harness's list of models was read at all.

    An adapter that could not read the list says so in `problem` and hands back
    an empty one (each adapter's `look`). An empty
    list beside a problem is a question that failed, never a harness with no
    models on it.
    """
    return bool(harness["models"]) or "problem" not in harness


def _as_listed(entry: dict, harness: dict | None) -> tuple[bool | None, str | None]:
    """What the machine says today about one thing that worked here: a fact, and the sentence for it.

    `listed` is True when the harness's list as it answers today names the
    provider and model, False when the list was read and does not name them,
    and None when there is no list to read: the harness is not found, or its
    list could not be read. Nothing is concluded from any of the three (the
    founder, 2026-09-20): a list can be refreshed, a model can work without
    being listed and a listed one can fail. A name is settled by using it, and
    the sentence says the command, filled in.
    """
    name = credentials.redact(str(entry["harness"]))
    wanted = credentials.redact(f"{entry['provider']}/{entry['model']}")
    level = (f" --effort {shlex.quote(credentials.redact(str(entry['effort'])))}"
             if entry.get("effort") is not None else "")
    trying = (f"`routemark try --harness {shlex.quote(name)} "
              f"--provider {shlex.quote(credentials.redact(str(entry['provider'])))} "
              f"--model {shlex.quote(credentials.redact(str(entry['model'])))}{level}`")
    if harness is None:
        return None, (f"{name} is not found on this machine's PATH now. Routemark can set it up "
                      "again if you want it.")
    if not _list_read(harness):
        return None, (f"{name}'s list of models could not be read today (said above), so nothing is "
                      f"said here about {wanted}. {trying} settles it.")
    if f"{entry['provider']}/{entry['model']}" in harness["models"]:
        return True, None
    return False, (f"{name}'s list of models, as it answers today, does not name {wanted}. A list "
                   f"can be refreshed and a model can work without being listed: {trying} "
                   "settles it.")


def report() -> dict:
    """The machine as it is now, and what the machine says today about each thing that worked before.

    Track P's requirement is that `--json`'s structure never moves under it: the per-project
    keys `remember` keeps for Track D's default (`project`, `run`, `projects`) are read off the
    file and used nowhere here, and are left out of what is published (the fix round, 2026-09-27).
    """
    found = harnesses()
    by_name = {h["name"]: h for h in found}
    remembered = []
    for raw in used():
        entry = {key: value for key, value in raw.items() if key not in ("project", "run", "projects")}
        harness = by_name.get(entry["harness"])
        listed, said = _as_listed(entry, harness)
        entry = {**entry, "harness_found": harness is not None, "listed": listed}
        if said is not None:
            entry["said"] = said
        remembered.append(entry)
    return {"harnesses": found, "used": remembered}


def runtime() -> dict | None:
    """The container runtime an image project runs in, found as a harness is (ROU-200; the founder's 3 A of
    2026-10-29: "discovered like a harness and recorded on the run, never installed"). Said by `routemark
    discover` beside the harnesses; not in `report`, whose structure `--json` and the console's machine page
    publish unchanged (`tests/test_pw_p_discover.py`, the console's agreed fixture)."""
    from . import image

    return image.runtime()
