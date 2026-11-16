"""TEAM-1 format 5, built once for command output, console previews and sending.

The whole-machine document preserves unfinished work. An organisation's
summary contains only merged or abandoned tasks belonging to projects whose
own files name it; all delegated totals are recomputed over those tasks. The
organisation's direct-work comparison stays as MEAS-7 defines it. Current
project files govern membership, falling back to recorded metadata when gone.
Beside the tasks, `attempts` holds the numbers of every attempt that has ended
in those projects, finished or not, and nothing else of it (format 3, M4b).
Beside those again, `waiting` holds one line for each thing the latest attempt
of an unfinished task waits on, a verdict or an answer: six facts, never a
question's words and nothing of the result (TEAM-15). And each task carries
the Controller that started it, its harness's version, and where it merged the
facts of its merge, never a check's command or what it printed, a reason, a
finding or a name typed with one (TEAM-8; format 4, M6). Format 5 adds, on each
attempt, the finding category the Controller named at `attribute` and the
judged result's checks, each by number with its head and how it ended; a head
on each check of a merge; and the containment the merged attempt was started
with (the founder's "yes to 1, 2 and 3" of 2026-10-18).

Task person is recorded at first delegation, or explicitly claimed later;
it is never inferred from the sending key. An identity recorded in another
organisation remains in the local record but is absent from this recipient's
document. Machine labels come only from typed connection data. Unknown is null.

The entire output passes through the credential remover. Contracts, paths,
diffs, questions and logs never leave; task text/kind words require the
project's own explicit opt-in. A preview is current eligible facts, not a
receipt. The only writes during summary construction are the stable machine id
on the first request for an organisation with matching project records, and
the index of closed tasks (`closed`), Routemark's own convenience, which the
read of the records appends to where a closed task's line is missing or behind
and which is never a record of anything (the founder's 2 A of 2026-10-14).
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

from . import (asks, closed, credentials, judge, measure, merge, organisations, progress, project, report, runs,
               skills, state)

# How much of the label's SHA-256, in hex, stands for a kind without the opt-in: enough that two
# labels a team uses do not collide, short enough to read. Stable across machines, so the team's
# record pools by it (TEAM-9).
KIND_HASH_LENGTH = 16


def _hashed(kind: str) -> str:
    return hashlib.sha256(kind.encode("utf-8")).hexdigest()[:KIND_HASH_LENGTH]


def _names(paths: list[str]) -> tuple[dict[str, str], list[str]]:
    """Each project's name, its LAST FOLDER ALONE, and the paths that carry a number to be told apart.

    The founder's 2 A of 2026-10-08 (after the reviews of the round of 2026-10-09): nothing above the
    last folder ever leaves the machine. Where two projects share it, each is numbered in path order,
    "app" then "app 2", and `document` says so in a note. A project whose path has no last folder is
    named "project", never by its path.

    For the projects whose own file gives them no name: one that gives a name is named by `_projects`.
    """
    named: dict[str, str] = {}
    seen: dict[str, int] = {}
    numbered: list[str] = []
    for path in sorted(paths):
        last = Path(path).name or "project"
        seen[last] = seen.get(last, 0) + 1
        if seen[last] == 1:
            named[path] = last
        else:
            named[path] = f"{last} {seen[last]}"
            numbered.append(path)
    return named, numbered


# The two ways a task's project is known here: by the name its own file gives it, or by its folder.
_GIVEN, _FOLDER = "given", "folder"


def _projects(rows: list[dict], given: dict, among: list[dict] | None = None
              ) -> tuple[dict[str, str], list[dict], list[str]]:
    """Each task's project name by the task's run id, the document's list of projects, and the names
    that carry a number.

    `among` is every task the document holds, as a row or through an ended attempt (M4b): the names and
    their numbers are worked out over those, so an attempt's project is numbered the way its task's is
    (the founder's yes of 2026-10-12), while the list, its counts and its order are over `rows`, the
    tasks with a row, alone. Left out, it is `rows`.

    `rows` is the tasks the document HOLDS: every task on the machine, or one organisation's. Every
    part of the answer is worked out over those (and `among`) and nothing else: the list, each project's count of
    tasks, its place in the order, and the number a shared last folder carries with the names said to
    carry one. So a project of another organisation, or of none, in a folder of the same name neither
    renames a project in an organisation's document nor adds a note to it (TEAM-1: "with every total
    counted again over those projects alone ... A project that names no organisation sends nothing";
    both reviews of M1, 2026-10-10). A project may therefore be "app 2" in the whole machine's
    document and "app" in its organisation's: that number is the one thing in a task's row that the
    two documents may say differently.

    `given` is `project.org_and_name`'s answer for each task, by run id: the ONE place that says which
    name a task's project has. Where it gives a name, that name stands in place of the last folder, and
    every task whose project gives the same name is of ONE project here, whatever path each is at (the
    founder's 2a A of 2026-10-08: "so a copy of the project at another path is still the same
    project"). Where it gives none, the project is named as it always was, by `_names`: its last
    folder alone, numbered among the projects named that way, so a project that gives a name takes no
    number and uses none up. The list is in the order it always was, by path: a project that gives a
    name stands where the first of its paths does (observed by
    `tests/test_project_org_and_name.py`, in the test of projects numbered beside a named one).
    """
    which: dict[str, tuple[str, str]] = {}  # a task's run id -> how its project is known, and by what
    for row in rows if among is None else among:
        path = row.get("project") if isinstance(row.get("project"), str) else None
        name = given[row["run"]].name
        if name is None and path is None:
            continue  # a record that names no project: it has none here, as before
        which[row["run"]] = (_GIVEN, name) if name is not None else (_FOLDER, path)
    by_folder, numbered = _names([path for how, path in set(which.values()) if how == _FOLDER])

    def said(known_by: tuple[str, str]) -> str:
        return known_by[1] if known_by[0] == _GIVEN else by_folder[known_by[1]]

    tasks: dict[tuple[str, str], int] = {}
    first_at: dict[tuple[str, str], str] = {}
    for row in rows:
        known_by = which.get(row["run"])
        if known_by is None:
            continue
        path = row["project"] if isinstance(row.get("project"), str) else ""
        tasks[known_by] = tasks.get(known_by, 0) + 1
        first_at[known_by] = min(first_at.get(known_by, path), path)
    projects = [{"name": said(known_by), "numbered": known_by[0] == _FOLDER and known_by[1] in numbered,
                 "tasks": tasks[known_by]}
                for known_by in sorted(first_at, key=lambda known_by: (first_at[known_by], known_by))]
    return ({run_id: said(known_by) for run_id, known_by in which.items()}, projects,
            [by_folder[path] for path in numbered])


# Said in the document's notes of a project whose own file holds one of the two lines and not as a
# plain word (the founder, 2026-10-10: "read as absent and said, never a stop"). The project is named
# as the summary names it, never by its path, and what the line holds is never said. "Not shaped like
# a credential" is `project.a_plain_word`'s last part, in the words `cli` already prints for it.
_NOT_A_PLAIN_WORD = {
    project.NAME: ("{count} project(s) have a name line in their own file that is not a plain word ({which}): "
                   "the line is read as absent, and each is named by its last folder. A plain word is one line "
                   'in quotes that is not empty and not shaped like a credential, for example name = '
                   '"orders-app".'),
    project.ORG: ("{count} project(s) have an org line in their own file that is not a plain word ({which}): "
                  "the line is read as absent, and each names no organisation. A plain word is one line in "
                  'quotes that is not empty and not shaped like a credential, for example org = "northwind".'),
}

# Said in the document's notes of a project whose own file holds an `org` or a `name` line below
# `[checks]`, where TOML gives it to that table and it is not read (`project.org_or_name_under_checks`).
# The founder's sentence, exactly (his 2 yes of 2026-10-10): the count, and each project as the
# summary names it, never a path. What the line holds is never said, and nothing stops.
_BELOW_CHECKS = ("{count} project(s) have an org or name line below [checks] in their own file ({which}): a line "
                 "there belongs to the checks, so it is not read. Move it to the top of the file, above containment.")


def _scan_clean(account: dict) -> bool | None:
    """True when the judged tree's credential scan (and the catch-up's, where a merge after a move made one)
    was complete with no hit; False when one found something; None when there is no scan to read that way."""
    judgement = account.get("judgement")
    if not isinstance(judgement, dict):
        return None
    findings = judge.the_findings_of(judgement.get("credential_scan"))
    caught = merge._the_catch_up_on_record(judgement)
    if caught is not None and findings is not None:
        later = judge.the_findings_of(caught.get("credential_scan"))
        findings = None if later is None else findings + later
    return None if findings is None else not findings


def _verdicts(account: dict) -> list[dict]:
    """Every review the attempt carries, the Controller's first: the verdict and who gave it, never a finding."""
    return [{"verdict": review.get("verdict"), "harness": review.get("harness"), "model": review.get("model"),
             "adversarial": adversarial, "recorded": review.get("recorded")}
            for review, adversarial in report._the_reviews_on(account) if isinstance(review, dict)]


# What leaves a machine stays exactly as it was before the report build (the founder's A of 2026-10-15):
# the service's receiving schema refuses any key it does not know. So a document still counts an attempt its
# review sent back as `failed`, under the name `failed_review`, while the report calls it sent back. Both
# are read off the report's ONE reading (`report._failed_or_sent_back`); only the names differ.
_AS_SENT = {"failed_to_run": "failed_to_run", "sent_back": "failed_review", "failed_after_work": "failed_after_work"}


def _failures(delegation: dict[str, dict]) -> dict:
    """TEAM-1's `failures` section, with the keys and values it had before the report build.

    `counted` is every attempt that failed or was sent back, sorted three ways (`failed_review` for the work
    sent back), `by_attribution` whose each was, and `share_routemark_or_contract` the share of the ATTRIBUTED
    ones that were Routemark's or the contract's (None when none is attributed), as the report once worked
    it out. No definition and no target: those were never sent.
    """
    by_attribution = dict.fromkeys(report.WHOSE, 0)
    how_many = dict.fromkeys(("failed_to_run", "failed_review", "failed_after_work"), 0)
    for account in delegation.values():
        how = report._failed_or_sent_back(account)
        if how is None:
            continue
        how_many[_AS_SENT[how]] += 1
        by_attribution[report._whose(account)] += 1
    counted = sum(how_many.values())
    attributed = counted - by_attribution["unattributed"]
    share = (by_attribution["routemark"] + by_attribution["contract"]) / attributed if attributed else None
    return {"counted": counted, "attributed": attributed, **how_many, "by_attribution": by_attribution,
            "share_routemark_or_contract": share}


# The finding category (TEAM-1 format 5; the founder's 3a of 2026-10-18, "Yes, with the list"): one of five
# words the Controller names at `attribute`, and nothing else of an attribution's.
CATEGORIES = state.RECORD_KINDS["runs"]["category"]
# The containment a run was started with (format 5), as its record holds it.
CONTAINMENTS = state.RECORD_KINDS["runs"]["containment"]
# The shape the service holds a head to (the round's design, join 3): a word of at most 80 characters.
_A_HEAD_AT_MOST = 80
# What a tool's name is made of (`pytest`, `npm`, `python3.12`, `g++`, `pre-commit`): ASCII letters and digits,
# `_`, `-`, `.` and `+`, and nothing else. Checks run through `sh -c`, so a first word holding shell punctuation,
# a quote, a `$`, a glob or a control character can carry a file name or the rest of the command glued to it
# (`pytest;customer_acme_refunds.py`): that is not a head. A `/` and an `=` are outside it too.
_A_TOOLS_NAME = re.compile(r"[A-Za-z0-9_.+-]+")


def _a_head(command) -> str | None:
    """A check's head (TEAM-1 format 5; the founder's 3b of 2026-10-18, "Yes to both"): the FIRST WORD of its
    command as the run recorded it, or None for a first word holding a `/` or an `=`, and where the record
    holds no command. A hidden check's is None, which `_the_checks_with_heads` says. The word is a head only
    where it is made of what a tool's name is made of (`_A_TOOLS_NAME`; the triage's P0 of night-2, after
    Codex's review): `pytest;customer_acme_refunds.py` and `"pytest"` are None.

    Never `judge.check_head`, which is the first LINE and would carry a file name. Read as narrowly as the
    head can be: a word the credential remover would change, or longer than the service holds one to, is
    None, since a fact the record does not hold in the head's shape is absent, never cut down.
    """
    words = command.split() if isinstance(command, str) else []
    if not words:
        return None
    word = words[0]
    if not _A_TOOLS_NAME.fullmatch(word) or len(word) > _A_HEAD_AT_MOST or credentials.redact(word) != word:
        return None
    return word


def _the_checks_with_heads(judgement) -> list[dict] | None:
    """Each check of a judged result as four facts: `merge.how_each_check_ended`'s number, whether it is
    hidden and how it ended, and between them its head (`_a_head`; None for a hidden one). The ONE reading
    of a check for the summary, an attempt's and a merge's alike.

    None where the judgement holds its `checks` or its `hidden_checks` as anything but a list: a record
    Routemark did not write that way holds no checks the summary can read, and one such record never stops
    the whole document (Codex's review of night-2, row 3)."""
    if not isinstance(judgement, dict) or any(
            judgement.get(key) is not None and not isinstance(judgement.get(key), list)
            for key in ("checks", "hidden_checks")):
        return None
    commands = merge.the_checks_of(judgement)

    def head(check: dict) -> str | None:
        if check["hidden"]:
            return None
        kept = commands[check["number"] - 1]
        return _a_head(kept.get("command") if isinstance(kept, dict) else None)

    return [{"number": check["number"], "hidden": check["hidden"], "head": head(check), "result": check["result"]}
            for check in merge.how_each_check_ended(judgement)]


def _a_category(account: dict) -> str | None:
    """The finding category kept with the attempt's attribution, where it is one of the five words."""
    attributed = account.get("attributed")
    category = attributed.get("category") if isinstance(attributed, dict) else None
    return category if category in CATEGORIES else None


def _attempt(run_id: str, account: dict) -> dict:
    judgement = account.get("judgement")
    # The report's one reading. `failed` is what it was before the report build: failed or sent back (`_AS_SENT`).
    how = report._failed_or_sent_back(account)
    return {
        "run": run_id,
        "started": account.get("started"),
        "ended": account.get("ended"),
        "judged": judgement.get("judged") if isinstance(judgement, dict) else None,
        "failed": how is not None,
        "attribution": report._whose(account) if how is not None else None,
        "verdicts": _verdicts(account),
        "credential_scan_clean": _scan_clean(account),
        # Format 5: the Controller's category for it, and its judged result's checks (None where not judged).
        # Only on an attempt that failed or was sent back, the reading `attribution` takes above: a hold that
        # was attributed with one is neither (Codex's review of night-2, row 2), whatever its record keeps.
        "category": _a_category(account) if how is not None else None,
        "checks": _the_checks_with_heads(judgement) if isinstance(judgement, dict) else None,
    }


def _usage(usage) -> dict | None:
    """The delegate's usage as its harness counted it, less its own price figure (tokens only)."""
    if not isinstance(usage, dict):
        return None
    return {name: value for name, value in usage.items() if name != "cost"}


def _a_count_or_none(value):
    """A counter as the harness reported it where it is a number (`progress._a_count`), else None."""
    return value if progress._a_count(value) else None


def _attempt_usage(usage) -> dict | None:
    """An attempt row's `usage`: the named counters and nothing else (the founder's 5 A of 2026-10-12).

    Exactly `input`, `output`, `reasoning` only where the harness counts it, and `cache_read`, flat, from
    wherever the harness puts its cache reads: nested as `cache.read` (both adapters write it there), or
    flat as `cache_read`. Nothing else of the harness's usage comes through: no `total`, no cache write, no
    `steps` (said once, at the row's top level) and no `cost` (said apart, as `figure`). A counter that is
    not a number is null; None where the record has no usage at all.
    """
    if not isinstance(usage, dict):
        return None
    cache = usage.get("cache")
    read = cache.get("read") if isinstance(cache, dict) and "read" in cache else usage.get("cache_read")
    counted = {"input": _a_count_or_none(usage.get("input")), "output": _a_count_or_none(usage.get("output"))}
    if progress._a_count(usage.get("reasoning")):
        counted["reasoning"] = usage["reasoning"]
    counted["cache_read"] = _a_count_or_none(read)
    return counted


def _a_number(work):
    """One of an attempt's numbers as MEAS-9 works it out, or None where it cannot be (never raises).

    The summary is never stopped by one record: whatever goes wrong while a number is worked out, that
    number is absent and said as null, as MEAS-9 leaves out a sentence it cannot work out.
    """
    try:
        return work()
    except Exception:  # noqa: BLE001 -- one odd record never stops a document (POL-4)
        return None


def _steps(usage) -> int | None:
    """How many steps the harness counted for the attempt, where it counted them (MEAS-9), else None."""
    steps = usage.get("steps") if isinstance(usage, dict) else None
    return steps if isinstance(steps, int) and not isinstance(steps, bool) and steps >= 0 else None


def _ended_attempt(run_id: str, account: dict, name) -> dict:
    """An attempt that has ended, finished or not: its numbers and nothing else (TEAM-1, reworded for M4b).

    Each key is listed here and nothing is taken from the record as a whole: no outcome, verdict,
    attribution, person or text of its task. `usage` is the harness's named counters alone
    (`_attempt_usage`); `session` is the size the session stood at, `steps` the steps where the harness
    counted them and `figure` the harness's own figure where greater than 0, each as MEAS-9 reads them
    (`progress`), never worked out a second way.
    """
    usage = account.get("usage")
    return {
        "run": run_id,
        "project": name,
        "harness": account.get("harness"),
        "provider": account.get("provider"),
        "model": account.get("model"),
        "started": account.get("started"),
        "ended": account.get("ended"),
        "steps": _a_number(lambda: _steps(usage)),
        "usage": _attempt_usage(usage),
        "session": _a_number(lambda: progress._what_the_last_step_was_sent(account, None)),
        "figure": _a_number(lambda: progress._a_figure(usage)),
    }


def _a_count(value) -> int | None:
    """A count as it leaves: a whole number, else null."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _controller_usage(figure: dict | None) -> dict | None:
    """The Controller's own figure for the task, as `measure.claude_usage` worked it out, or None.

    Format 6 (MEAS-7 as reworded on 2026-10-21): beside `fresh`, the usage inside the window, the three
    counts of the delegation itself, each a count or null: `loop`, the delegation; `remainder`, the rest
    of `fresh`; `rebuilt`, the cache write on the first turn back after each attempt ended, inside `loop`. The
    wait's minutes and `study` stay on the machine.
    """
    if figure is None:
        return None
    rebuilt = figure.get("rebuilt")
    return {"fresh": figure.get("fresh"), "cache_read": figure.get("cache_read"),
            "approximate": report._approximate(figure),
            "controller": figure.get("controller") if isinstance(figure.get("controller"), str) else None,
            "loop": _a_count(figure.get("loop")), "remainder": _a_count(figure.get("remainder")),
            "rebuilt": _a_count(rebuilt.get("tokens")) if isinstance(rebuilt, dict) else None}


# What the headline and the baseline carried in format 5, and still carry: the loop's means that
# `measure.headline_of` and `measure.baseline_of` give beside them since format 6 stay on the machine
# (TEAM-1's rule: `controller_usage` gains exactly `loop`, `remainder` and `rebuilt`, nothing else moved).
# The service's ledger has one arithmetic of its own over the tasks' counts (`figures.tally`).
_HEADLINE_SENT = frozenset({"absent", "approximate", "by_controller", "by_model", "cache_read_per_task",
                            "fresh_per_task", "tasks", "whose"})
_BY_CONTROLLER_SENT = frozenset({"who", "tasks", "fresh_per_task", "cache_read_per_task"})
_BASELINE_SENT = frozenset({"absent", "by_model", "cache_read_per_task", "fresh_per_task", "latest", "subagents",
                            "tasks"})


def _headline_sent(headline: dict) -> dict:
    """The headline as format 5 sent it."""
    sent = {name: value for name, value in headline.items() if name in _HEADLINE_SENT}
    if isinstance(sent.get("by_controller"), dict):
        sent["by_controller"] = {name: {key: value for key, value in part.items() if key in _BY_CONTROLLER_SENT}
                                 if isinstance(part, dict) else part
                                 for name, part in sent["by_controller"].items()}
    return sent


def _baseline_sent(baseline: dict) -> dict:
    """The baseline as format 5 sent it: its own sentences (`notes`) and the loop's means stay here."""
    return {name: value for name, value in baseline.items() if name in _BASELINE_SENT}


def _person(first: dict, org) -> dict | None:
    """A task's person, as its first run recorded it: for the organisation it was recorded for and no other."""
    return (organisations.recorded_person(first)
            if org is None or first.get("person_org") == org else None)


def _words(value) -> str | None:
    """A fact a record holds as words, where it holds some: a string that is not blank, else None."""
    return value if isinstance(value, str) and value.strip() else None


# A harness's version as it leaves a machine (TEAM-1: "the harness's own version"; a project is named
# "never a path", and "No other machine identity is collected"). A run's record keeps the harness's WHOLE
# answer to `--version`, whatever it printed there, and that stays on the machine as it is. What a
# document says is read as narrowly as a version is known to be shaped, by the rule for anything read
# from the state home and said or sent: the version NUMBER in the answer's FIRST LINE and nothing else of
# that line. A number is two or three groups of digits joined by dots, with at most a short suffix in
# small letters (`-beta.1`, `rc2`); a leading `v` is no part of it. It stands by itself: one joined to a
# word or to more digits and dots is part of a name (`some-tool-1.18.35`, `notes-1.18.35.toml`), and four
# groups are not told from an address, so neither is sent. Whatever else is on the line (a harness's
# name, a warning, a path under a home, a host's name) stays on the machine, and a line that holds no
# such number is absent. Narrower than `controller_usage._A_VERSION`, which is printed ON the machine:
# this one leaves it. The fix pass of M6 sent the first line where it was MADE OF a version's letters,
# and Codex showed an address, a host's name, a file's name and a password leaving that way
# (2026-10-13). The reading is the coordinator's under that rule and the founder's to change:
# `docs/reviews/team-edition-m6/NOTES-PACKAGE.md`, 31 and 42. Nothing here compares a version with
# anything (DISC-4): the number's shape is looked at, never which version it says.
_ITS_NUMBER = re.compile(r"(?<![0-9A-Za-z._+-])v?([0-9]{1,6}(?:\.[0-9]{1,6}){1,2}(?:-?[a-z]{1,10}(?:\.?[0-9]{1,6})?)?)"
                         r"(?![0-9A-Za-z._+-])")
_ITS_LINE_AT_MOST = 200


def _a_version(value) -> str | None:
    """A harness's version as a document says it: the version number in the first line of what the run
    recorded and nothing else of that line, where the credential remover leaves it unchanged, else None."""
    lines = value.splitlines() if isinstance(value, str) else []
    found = _ITS_NUMBER.search(lines[0][:_ITS_LINE_AT_MOST]) if lines else None
    said = found.group(1) if found else None
    if said is None:
        return None
    return said if credentials.redact(said) == said else None


def _a_time(value) -> str | None:
    """A time as a record holds it, where it is one with its offset (`organisations._time`), else None."""
    return value if organisations._time(value) else None


# A git object id as a record holds one: forty hexadecimal characters, or sixty-four.
_A_GIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def _a_git_id(value) -> str | None:
    """A commit's or a tree's id as the record holds it, where it is one, else None."""
    return value if isinstance(value, str) and _A_GIT_ID.fullmatch(value) else None


def _merge(account: dict) -> dict | None:
    """The facts of a merge, for the record of each merge (TEAM-8; TEAM-1, reworded for M6), or None on a
    run that did not merge.

    Each key is listed here and nothing is taken from the record as a whole: never a check's command beyond
    its head (`_a_head`) or what it printed, never a reason, a finding, or a name typed with a waiver, an
    acceptance or a clearing. Each fact is read through the reading that already exists. `commit` is the merge's own
    commit. `on_top_of` is the commit the branch had moved to, as the merge recorded it (DELEG-3), and
    otherwise the run's start commit. `tree` is the JUDGED tree's hash, never the combined one. `checks`
    is each check of the judged result by its number with its head (`_the_checks_with_heads`), `accepted`
    where that number is in the merge's accepted checks: an older record has none, and none is accepted.
    `combined_checks_passed` is null where the merge recorded no move, and otherwise whether every check
    of the catch-up this merge landed (`merge._the_catch_up_on_record`, the same tree on the same commit)
    ran and exited 0; null too where the record holds no such catch-up. `waived` is the waiver's time, or
    null; `cleared` how many credential findings the merge cleared; `containment` (format 5) the word the
    run's record holds, `open`, `sandboxed` or `image`, as the attempt was started. An id that is not a git object id,
    and a time that is not one, is null: a fact the record does not hold is absent, never guessed.
    """
    landed = account.get("merge")
    if not isinstance(landed, dict):
        return None
    judgement = account.get("judgement") if isinstance(account.get("judgement"), dict) else {}
    moved = "merged_on_top_of" in landed
    accepted = {entry["check"] for entry in landed.get("accepted_checks") or []
                if isinstance(entry, dict) and type(entry.get("check")) is int}
    caught = merge._the_catch_up_on_record(judgement) if moved else None
    if caught is not None and (caught["onto"], caught["tree"]) != (landed["merged_on_top_of"], landed.get("tree")):
        caught = None  # a catch-up onto another commit, or of another tree, is not the one this merge landed
    waiver, cleared = landed.get("waiver"), landed.get("cleared")
    return {
        "commit": _a_git_id(landed.get("commit")),
        "on_top_of": _a_git_id(landed["merged_on_top_of"] if moved else account.get("start_commit")),
        "tree": _a_git_id(judgement.get("tree")),
        "checks": [{**check, "accepted": check["number"] in accepted}
                   for check in _the_checks_with_heads(judgement) or []],
        "combined_checks_passed": None if caught is None else not merge.the_checks_that_did_not_pass(caught),
        "waived": _a_time(waiver.get("at")) if isinstance(waiver, dict) else None,
        "cleared": len(cleared) if isinstance(cleared, list) else 0,
        # Format 5: the containment the attempt whose result merged was started with, as its record says it.
        "containment": account.get("containment") if account.get("containment") in CONTAINMENTS else None,
    }


def _task(row: dict, chain: dict, delegation: dict, named: dict, opted: dict, figures: dict, going: dict, org=None) -> dict:
    first = chain["first"]
    path = row.get("project")
    opted_in = bool(opted.get(path))
    kind = report._kind_of(chain)
    task = {
        "run": row["run"],
        "runs": [_attempt(run_id, delegation[run_id]) for run_id in chain["chain"] if run_id in delegation],
        "project": named.get(row["run"]),  # `_projects`: the name its file gives, else its last folder
        "kind": kind if kind is None or opted_in else _hashed(kind),
        "kind_hashed": kind is not None and not opted_in,
        "harness": row["harness"],
        "provider": row["provider"],
        "model": row["model"],
        "attempts": row["attempts"],
        "outcome": row["outcome"],
        "when": row["when"],
        "started": first.get("started"),
        "alive": going.get(row["run"]),
        "delegate_usage": _usage(row["delegate_usage"]),
        "controller_usage": _controller_usage(figures.get(row["run"])),
        "person": _person(first, org),
        # Format 4 (M6): the Controller the task's first run recorded when it started (OBS-7), the
        # version of the harness the row's harness is read from (`_a_version`: the version number in
        # its first line, and nothing else of that line), and the facts of its merge (TEAM-8).
        "controller": _words(first.get("controller")),
        "harness_version": _a_version(chain["account"].get("version")),
        "merge": _a_number(lambda: _merge(chain["account"])),  # never stopped by one record, as the numbers are
    }
    if opted_in:
        contract = first.get("contract")
        text = contract.get("task") if isinstance(contract, dict) else None
        task["task"] = text if isinstance(text, str) else None
    return task


# The format's number, the first of the four things the document says about itself (TEAM-1). It
# starts at 1 and goes up when the document changes in a way a reader of it has to know about. 3 is
# 2 with the `attempts` section (M4b, the founder's yes of 2026-10-12). 4 is 3 with the `waiting`
# section and three more keys on each task, `controller`, `harness_version` and `merge` (M6, his A's
# of the M6 sitting, 2026-10-12). 5 is 4 with a finding category and a judged result's checks on each attempt,
# a head on each check, and a merge's containment (the founder's "yes to 1, 2 and 3", 2026-10-18). 6 is 5 with
# three counts on each task's `controller_usage`, `loop`, `remainder` and `rebuilt` (MEAS-7 as reworded on his B,
# C and A of the ROU-191 sitting, 2026-10-21); nothing else moved.
FORMAT = 6

# Said in the document's notes where the machine has no id to give and one was looked for
# (`state.machine_id`): `machine` is null, and nothing stops. The founder's 1 A of 2026-10-10: "Where
# the home cannot be written (Codex on Linux), the document says the id is absent and nothing stops."
# No cause is named (FIX-2), and nothing is said to whoever is at the machine: his words stop at
# "nothing stops", and this document holds facts only, because it is what would be sent to an
# organisation. What a Controller does about a home it cannot write is in the reference (the second
# review of M1, 2026-10-10: a sentence of advice about the Controller's sandbox stood here). The
# home's path is never said either; the file's own name is, and the operating system's own word, as
# data.
_NO_ID = {
    state.NO_HOME: ("This machine has no id in this document: Routemark has no home on this machine yet, and a "
                    "summary does not make one. Nothing else in the document is changed by that."),
    state.NOT_MADE: ("This machine has no id in this document: its file could not be made in Routemark's home "
                     "(the operating system said: {said}). Nothing else in the document is changed by that."),
    state.NOT_READ: ("This machine has no id in this document: its file in Routemark's home ({file}) could not "
                     "be read as an id, so it was left as it is. Nothing else in the document is changed by "
                     "that."),
}


def _made_now() -> str:
    """When this document was made: the time in UTC, to the second, as a run's own times are written."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ended_of(everything: dict, delegation: dict, chains: list[dict], given: dict, holds) -> list[tuple]:
    """The `attempts` section's attempts (TEAM-1, reworded for M4b), as (run id, record, its task's tip):
    every attempt whose record has ended, of a task the document may hold, finished or not, in the order
    the records are read. A run still going is not there.

    Which organisation an attempt is of is its TASK's, as the task's row has it: `given` for the chain
    it is part of, the one answer `project.org_and_name` gave off the chain's first attempt through the
    document's one read of each project's file. `holds` is the document's own narrowing: the
    organisation's, or the whole machine's. Its project is named by `document`, over the same tasks
    its task's row is named among (`_projects`).
    """
    tip_of = {run_id: chain["tip"] for chain in chains for run_id in (*chain["chain"], chain["tip"])}
    ended = []
    for run_id, account in everything.items():
        if run_id not in delegation or not account.get("ended"):
            continue
        tip = tip_of.get(run_id)
        if tip not in given or not holds(given[tip]):
            continue
        ended.append((run_id, account, tip))
    return ended


# What a `waiting` line says its run waits on (TEAM-15): the Controller's verdict on the judged tree, or
# an answer to a question its delegate asked.
REVIEW, ANSWER = "review", "answer"
# The six facts of a `waiting` line, in the order the document gives them. The console names them from
# here when it says what an organisation's queue shows of a run (TEAM-15).
WAITING_FACTS = ("run", "project", "person", "controller", "waits_on", "since")


def _the_latest_attempt_of(chain: dict) -> str:
    """TEAM-15: "It counts a task's latest attempt alone." The attempt nothing has carried on from."""
    return chain["tip"]


def _waiting_of(delegation: dict, chains: list[dict], given: dict, holds) -> list[tuple]:
    """The `waiting` section's lines before their projects are named (TEAM-1, reworded for M6; TEAM-15),
    as (the task's chain, the run, what it waits on, since when): one for each thing the LATEST attempt
    of an unfinished task waits on, of a task the document may hold, in the order the records are read.

    A task that merged or was abandoned has none, and an earlier attempt of a chain never has one.
    Which organisation a line is of is its TASK's, as `_ended_of` reads an attempt's. Each of the two
    facts is read through the reading that already exists, and nothing else of the run is looked at:

    - judged, with no verdict: a judgement on that attempt and no review of exactly the judged tree
      (`runs._its_review`), since the judgement's own time;
    - a question with no answer: one its delegate asked through its ask folder, read from the folder
      as it stands now (`asks.questions_of`) and never from the record, since the time of the oldest
      one still open. A question file that holds nothing but blanks is not a question yet.

    A line needs its time: where the record's is not one, there is no line. Whatever else is true of
    the run (held at its budget, a credential finding open) adds no line and takes none away. Never
    the question's words, and nothing of the result.
    """
    found = []
    for chain in chains:
        tip = chain["tip"]
        if chain["status"] != "in-flight" or tip not in given or not holds(given[tip]):
            continue
        run_id = _the_latest_attempt_of(chain)
        account = delegation.get(run_id)
        if not isinstance(account, dict):
            continue
        judgement = account.get("judgement")
        if isinstance(judgement, dict) and runs._its_review(account, judgement) is None:
            judged = _a_time(judgement.get("judged"))
            if judged is not None:
                found.append((chain, run_id, REVIEW, judged))
        asked = _a_number(lambda: asks.questions_of(run_id, account)["questions"]) or []  # never raises
        still_open = [at for at in (_a_time(one.get("at")) for one in asked
                                    if isinstance(one, dict) and "answered_at" not in one and not one.get("empty"))
                      if at is not None]
        if still_open:
            found.append((chain, run_id, ANSWER, min(still_open, key=datetime.fromisoformat)))
    return found


def _waiting_line(chain: dict, run_id: str, name, waits_on: str, since: str, org) -> dict:
    """One `waiting` line: six facts, each listed here, and nothing taken from a record as a whole."""
    first = chain["first"]
    return {"run": run_id, "project": name, "person": _person(first, org),
            "controller": _words(first.get("controller")), "waits_on": waits_on, "since": since}


def holds_nothing(tasks: list, direct: dict) -> bool:
    """Whether this document has no eligible tasks and no direct work.

    Unfinished matching tasks may still exist locally; this is not a test of
    whether any project names the organisation.
    """
    return not tasks and not direct["total"]


class _WhatItHolds(NamedTuple):
    """What a document holds before anything is counted: the records as they were read, and the
    document's own narrowing of them (`_what_it_holds`)."""

    everything: dict
    unreadable: object
    delegation: dict
    direct: dict
    chains: list
    by_tip: dict
    as_it_stands: dict
    given: dict
    holds: object
    rows_kept: list
    kept: set
    ended: list
    waits: list
    named: dict
    projects: list
    numbered: list


def _what_it_holds(org: str | None) -> _WhatItHolds:
    """The records a document is built from and its own narrowing of them, read ONCE: for `document`,
    and for `waiting` where the `waiting` section is built alone.

    Every record, each task's chain of attempts, which organisation and which name each task's project
    has (one read of each project's file), the tasks, the ended attempts and the waiting lines the
    document may hold, and every project's name worked out over those together. Nothing here reads a
    Controller's session file, works out a usage figure or asks whether a process is alive: those are
    `document`'s own, for the tasks' rows and the totals.

    The records are read through the index of closed tasks (`closed.records`, the founder's 2 A of
    2026-10-14): a closed task's attempts come from their lines, cut down to what this document reads of
    them, and the open runs' from disk; the same builders run over the dict either way, so the document is
    the one built from the records. The records that could not be read are counted, as before.
    """
    everything, unreadable_ids = closed.records()
    unreadable = len(unreadable_ids)
    delegation = {run_id: account for run_id, account in everything.items() if "direct" not in account}
    direct = {run_id: account for run_id, account in everything.items() if "direct" in account}
    chains = report._chains(delegation)
    by_tip = {chain["tip"]: chain for chain in chains}
    rows = report._tasks(chains, machine_wide=True)
    # Which organisation and which name each task's project has: asked of the ONE place that says
    # (`project.org_and_name`), of the record the task's facts are on, its first attempt's.
    # `as_it_stands` is this document's memory of each project's file: a file is read ONCE for a
    # document, and that one read answers all three questions asked of it here, the organisation, the
    # name and whether the task text goes (`project.sends_task_text`, in `document`). A file that
    # changes while the document is being made changes nothing in it.
    as_it_stands: dict = {}
    given = {row["run"]: project.org_and_name(by_tip[row["run"]]["first"], as_it_stands) for row in rows}

    # What the document holds: everything, or one organisation's. From here on every total is counted
    # over these and nothing else. The typed name is compared with the one answer exactly as each was
    # written, and never through the remover, which would make one name of every value shaped like a
    # credential. The answer is always a plain word, so a typed name the remover would change matches
    # nothing (`project.a_plain_word`).

    def holds(answer: project.OrgAndName) -> bool:
        return org is None or answer.org == org

    rows_kept = [row for row in rows if holds(given[row["run"]])
                 and (org is None or row["outcome"] in ("merged", "abandoned"))]
    ended = _ended_of(everything, delegation, chains, given, holds)
    waits = _waiting_of(delegation, chains, given, holds)
    # The tasks the document holds, as a row, through an ended attempt or through a waiting line: every
    # project name is worked out over these together, so two projects sharing a last folder are "app"
    # and "app 2" in the attempts and the waiting lines as in the tasks (the founder's yes of
    # 2026-10-12). Each is of this document's narrowing already, by `rows_kept`, `_ended_of` and
    # `_waiting_of`.
    kept, attempted = {row["run"] for row in rows_kept}, {tip for _, _, tip in ended}
    queued = {chain["tip"] for chain, _, _, _ in waits}
    among = [row for row in rows if row["run"] in kept or row["run"] in attempted or row["run"] in queued]
    named, projects, numbered = _projects(rows_kept, given, among)
    return _WhatItHolds(everything, unreadable, delegation, direct, chains, by_tip, as_it_stands, given, holds,
                        rows_kept, kept, ended, waits, named, projects, numbered)


def _the_waiting_section(held: _WhatItHolds, org: str | None) -> list[dict]:
    """The lines of a document's `waiting` section: the ONE place they are built (TEAM-1, TEAM-15).

    `document` calls it for the section it carries, and `waiting` for the section alone, each with what
    `_what_it_holds` read for that organisation: there is one path to the lines and no second reading
    of what a run waits on. They are as the records give them: whichever of the two hands them on
    passes them through the credential remover.
    """
    return [_waiting_line(chain, run_id, held.named.get(chain["tip"]), waits_on, since, org)
            for chain, run_id, waits_on, since in held.waits]


def waiting(org: str | None = None) -> list[dict]:
    """An organisation's `waiting` section, or the whole machine's, built ALONE: word for word what
    `document(org)["waiting"]` holds, without the rest of the document being worked out.

    For the member's own console, which says of a run what an organisation's queue is sent of it and
    asks every few seconds (the fix pass of M6, 2026-10-13: a whole document cost 8 seconds of
    processor time on a real home). It reads the records, each project's file once and the ask
    folders, as `document` does for these lines, and nothing else: never a Controller's session file,
    no usage figure, no question of whether a process is alive, and it never makes the machine's id.
    """
    return credentials.redact_all(_the_waiting_section(_what_it_holds(org), org))


def document(org: str | None = None) -> dict:
    """Build the current eligible facts, with one metadata read per project.

    An organisation gets only finished delegated tasks and its direct-work
    comparison, the numbers of every ended attempt of its projects, finished
    or not, and the lines of what its unfinished tasks' latest attempts wait
    on. The whole-machine view retains unfinished tasks. Its stable
    machine id may be made once for an organisation with matching project
    records, even if those records do not yet hold a finished task.
    """
    held = _what_it_holds(org)
    everything, unreadable, delegation, direct = held.everything, held.unreadable, held.delegation, held.direct
    chains, by_tip, as_it_stands, given, holds = held.chains, held.by_tip, held.as_it_stands, held.given, held.holds
    rows_kept, kept, ended, named, projects, numbered = (held.rows_kept, held.kept, held.ended, held.named,
                                                         held.projects, held.numbered)
    usage = measure.claude_usage(everything)
    figures = report._claude_by_run(usage)
    # Over the records already read: `unfinished` lists the open runs from them and reads no record again.
    going = {run["run"]: run["alive"] for run in runs.unfinished(everything)[0]}
    attempts = [_ended_attempt(run_id, account, named.get(tip)) for run_id, account, tip in ended]
    opted = {path: project.sends_task_text(path, as_it_stands)
             for path in sorted({row["project"] for row in rows_kept if isinstance(row.get("project"), str)})}
    tasks = [_task(row, by_tip[row["run"]], delegation, named, opted, figures, going, org) for row in rows_kept]
    headline, baseline = usage["headline"], usage["baseline"]
    if org is not None:
        # The records of the tasks kept, every attempt of each, and the direct runs of that organisation.
        chains = [by_tip[row["run"]] for row in rows_kept]
        its_runs = {run_id for chain in chains for run_id in (*chain["chain"], chain["tip"])}
        delegation = {run_id: account for run_id, account in delegation.items() if run_id in its_runs}
        direct = {run_id: account for run_id, account in direct.items()
                  if holds(project.org_and_name(account, as_it_stands))}
        # MEAS-7's two figures counted again, each by the one place that works it out, over the rows
        # `measure.claude_usage` gave for the whole machine: a row is never worked out a second time.
        headline = measure.headline_of([row for row in usage["tasks"] if row.get("run") in its_runs])
        baseline = measure.baseline_of([row for row in usage["direct"] if row.get("run") in direct])
        unreadable = None  # a record that cannot be read is of no project that can be known: not counted

    notes = []
    if numbered:
        notes.append(f"{len(numbered)} project(s) share their last folder with another project here and carry "
                     f"a number to be told apart ({', '.join(numbered)}): a project is named by "
                     "its last folder alone, and nothing above it leaves this machine.")
    for line, said in _NOT_A_PLAIN_WORD.items():
        # Over the tasks with a row, as `_projects` named them, as before the attempts were named with them.
        of = sorted({name for run, name in named.items() if run in kept and line in given[run].not_plain_words})
        if of:
            notes.append(said.format(count=len(of), which=", ".join(of)))
    # The same way, over the same tasks: a project that is not in this document is not spoken of. Asked
    # of the one read of each project's file that this document keeps (`as_it_stands`).
    below = sorted({named[row["run"]] for row in rows_kept if row["run"] in named
                    and project.org_or_name_under_checks(row.get("project"), as_it_stands)})
    if below:
        notes.append(_BELOW_CHECKS.format(count=len(below), which=", ".join(below)))
    if any(task["kind_hashed"] for task in tasks):
        notes.append(f"A task's kind is given as a hash of its label (SHA-256, the first {KIND_HASH_LENGTH} hex "
                     f"characters), not the word, unless the project's own file says "
                     f"{project.TASK_TEXT_IN_SUMMARY} = true.")
    if any(opted.values()):
        notes.append(f"{sum(opted.values())} project(s) say in their own file ({project.TASK_TEXT_IN_SUMMARY} = "
                     "true) that their task text and their tasks' kinds go into this summary as written.")
    # The machine's id: made by a document for an organisation and by nothing else, read by both. And
    # by such a document only where it has matching project records: a name no project on the machine names makes
    # none (the founder's yes of 2026-10-10: "a home that never names an organisation never has
    # one"), here and so for whatever asks for a document, the command and the later sender alike.
    # One that is already there is still read.
    direct_work = report._direct(direct)
    has_project = any(holds(answer) for answer in given.values()) or bool(direct_work["total"])
    machine, why_not = state.machine_id(make=org is not None and has_project)
    if why_not is not None:
        notes.append(_NO_ID[why_not[0]].format(said=why_not[1], file=state.MACHINE_ID))
    failures = _failures(delegation)
    reviewers = report._reviewers(delegation)
    return credentials.redact_all({
        # What the document says about itself (TEAM-1): its format's number, the Routemark version
        # that made it, when it was made, the organisation it is for (None on the whole machine's)
        # and the id of the home it came from (None where there is none). All five are always there.
        "format": FORMAT,
        "routemark": skills.installed_version(),
        "made": _made_now(),
        "org": org,
        "machine": machine,
        "machine_label": organisations.machine_label(org),
        "projects": projects,
        "tasks": tasks,
        # Every attempt of the document's projects that has ended, finished or not: numbers only (M4b).
        "attempts": attempts,
        # One line for each thing the latest attempt of an unfinished task waits on: six facts (M6).
        "waiting": _the_waiting_section(held, org),
        # MEAS-7's figures, as `measure.claude_usage` gives them and format 5 sent them; its sentences and
        # the loop's means stay on the machine (the tasks' own counts carry the loop).
        "headline": _headline_sent(headline),
        "baseline": _baseline_sent(baseline),
        "direct": direct_work,
        "failures": failures,
        "reviewers": {name: value for name, value in reviewers.items() if name != "basis"},
        "left_out": report._left_out(chains, unreadable),
        "notes": notes,
    })
