"""What a task cost, through to the merge, and what it saved (MEAS-3, MEAS-6, MEAS-7, Q-17).

**What a user is shown is one figure, named for what it is: tokens moved to
the delegate's plan** (the founder, 2026-09-25, F24 decision 1 option A, which
reopened ROU-68's "approximate premium tokens saved"). It is the delegate's own
input and output tokens on a task that merged (and its reasoning, where the
harness's own counts show it apart from output), with its cache reads said
beside it and never in it. Nothing is taken off it. The Controller's OWN
estimate of doing the task itself (`--estimate`) stays on the record and in
every `--json` as `controller_estimate`, and is shown in no line and beside no
figure (the founder, 2026-10-07, 6b A, and 2026-10-08, 2 A: everything shown).
Nothing new is measured and nothing is guessed: the old name called the
delegate's spend a saving, and on the trial a cheap, chatty delegate "saved"
5 to 32 times the estimate. What the Controller spent and the difference
between it and the estimate are still RECORDED on every run, as below
(MEAS-2), and those recorded figures are not SHOWN anywhere: not in a line a
person reads and not in `routemark report --json`. The reason is his: a
Controller's count of its own tokens was not consistent -- Codex's
`input_tokens` includes its cached input, Claude Code's does not (the Codex
reader has taken it out since 2026-10-01, `controller_usage.codex`) -- so a
net worked out from it is not a figure to put in front of anyone yet. What the
Controller spent per task IS shown, as its own usage named by the Controller it
was read from, out of its session (`claude_usage`, MEAS-7 as reworded 2026-10-01): worked out once at
the close and kept on the record (`cost.controller.figure`, his 1 A of 2026-10-14), read off the record
from then on, and worked out at report time from the session only for a task that kept none; and
never set against the delegate's figure.

Three things live here.

**The marks a task carries.** Before a first attempt is handed over, the
Controller may say when it started on the task, what it reckons doing the task
itself would have cost in its own tokens, and a short label for the kind of
work. They go on the FIRST attempt of a chain, under `task`, and every later
attempt reads them from there.

**What a task cost.** When a run merges, or is abandoned, the window from the
first attempt's beginning to that moment is closed and three things are written
down together: the delegate's usage across the whole chain, the Controller's own
usage over that window, and -- only when there is both an estimate and a
complete reading -- the difference between the estimate and what the Controller
actually spent.

**Work the Controller does itself.** That is a run whose worker is the
Controller (Q-17): the same record, with no harness, no private copy and no
working area, opened by `begin` and closed by `end`.

**Measurement never stops work** (charter principle 1, POL-4). Nothing here
refuses, blocks or fails a delegation, a verdict or a merge. A session file that
cannot be found, read or placed in the window makes the figure absent or
incomplete AND SAYS SO. `record_on` is the one door in, and it does not raise:
by the time it is called the merge has landed and been recorded, and a figure is
never a reason to undo work. The marks themselves are checked before anything is
spent, and a mark that does not parse is a loud, retryable problem.

**Tokens only.** MEAS-7 lets a money figure appear only with its rate assumption
stated, and phase 1a states none, so there is no money figure and no rate
anywhere here -- not in a record, not in a line a user reads. A harness's own
`cost` stays where it already is, on that attempt's `usage`, labelled as that
harness's.

**What "the Controller's tokens" sums** (the founder, 2026-09-21, replacing the
choice he made at step 3). Input, output and cache WRITES. Cache READS are shown
beside that figure and are never in it.

The first real Controller-driven task, the MacBook pilot of 2026-09-21,
measured input 54, output 18,221, cache write 34,854 and cache read 1,998,536:
97.4% of the old sum was the same context read again on each of a dozen turns,
while the estimate it was set against -- 12,000 -- had been made, as anyone
makes one, in fresh tokens. The saving printed was minus 2,039,665, "a factor of
170": the arithmetic of two different bases, not a fact about delegation. On
this basis the same task is 53,129 and the saving minus 41,129.

This is not a RATE. MEAS-7 lets a money figure appear only with its rate
assumption stated, and 1a states none; nothing here is weighted, converted or
priced. It is a choice of which counters are summed, so that both sides of the
saving count tokens of the same kind.

All four counters are still recorded exactly as the reader gives them
(`cost.controller.counters`), so no older record needs re-measuring: wherever a
total is shown or summed it is worked out FROM THE COUNTERS, never taken from a
`tokens` written under the earlier choice. A record with no counters has no
figure, and an absent figure is never a zero.
"""

from __future__ import annotations

import json
import os
import re
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from . import controller_usage, credentials, project, state
from .errors import Problem

# The Controllers whose own usage Routemark can read, with each one's reader
# (MEAS-2). Claude Code filled the role in 1a and is the first row; 1b adds
# Codex. This is not a setting and not a choice a user makes: it is the list of
# harnesses whose own logs we know how to read. The order is the order they are
# looked for in, and settles a tie.
CONTROLLERS: dict[str, Callable[..., dict]] = {
    "claude-code": controller_usage.claude_code,
    # A Codex session with the worker sessions spawned from it read in and said (MEAS-7, 2026-10-08).
    "codex": controller_usage.codex_with_workers,
}

# The four counters the reader gives, all four recorded on every run.
COUNTERS = ("input", "output", "cache_read", "cache_write")
# The three the Controller's figure sums; its cache reads are recorded beside it, never in
# it. See the module docstring for why (the founder, 2026-09-21).
CHARGED = ("input", "output", "cache_write")

# --- what the Controller's turns were doing (E-3, the founder 2026-09-20) ----
#
# The second MacBook pilot measured one saving line -- everything the
# Controller's session did between two marks, less its own estimate -- at
# -41,129 and then -92,312. Read turn by turn, most of the first half was not
# the cost of delegating at all: 51 thousand of one task's window was reviewing
# the result, which happens whoever does the work, and 19 thousand was the
# Controller BUILDING part of the task itself, which is premium tokens spent on
# the task on either path. So a window is now READ, turn by turn, and placed:
#
#   delegating  the overhead of delegating -- writing the contract and the
#               hidden acceptance, Routemark's own loop, looking into a run.
#   building    the Controller working on the task itself. Charged to
#               delegating with the overhead: those premium tokens went on the
#               task whichever path was taken (the founder, E-1).
#   review      reading the result and running it. In NEITHER side of the
#               saving (E-2).
#
# Whatever the reading cannot place is in none of the three. The split is
# RECORDED on the Controller's part of a cost (`by_activity`) and the stored
# `saved_tokens` is worked out from it; since ROU-68 none of it is shown.
#
# The three together are THE LOOP: what delegating the task cost the Controller
# (MEAS-7 as the founder reworded it on 2026-10-21, his B: "what did delegating
# this task cost my Controller? That is the loop"), placed by when a turn
# happened and what it did, never by what it said. Beside them, in none of the
# three, `STUDY`: a read or a write inside the project BEFORE the first attempt
# started, the task's own cost whoever does it (the rule table in
# `docs/rou-191-loop-rule-2026-10-21.md`). What the reading places nowhere is
# the remainder, said beside the figure as one number and never sorted into a
# cause (`docs/decisions/who-concludes.md`).
PLACED = ("delegating", "building", "review")
STUDY = "study"

# Written on an abandoned task's cost by `account_of`, and recognised again
# here so that nothing calls a figure a saving on a task that never merged.
# Read at read time from what was already stored, so an older record says it too.
_NOTHING_MERGED = ("Nothing was saved: this attempt was abandoned and nothing of it merged. What "
                   "is recorded here is what it cost.")

# Two notes `account_of` writes about the stored estimate-based figure. They are
# about the Controller's side, which `said` leaves out: since ROU-87 (2026-10-01) that
# side is shown as the Controller's own usage per task, by the report, not here; an
# older record carries the same words and reads the same way.
_NO_ESTIMATE = ("No estimate of what the Controller would have spent doing this itself was "
                "recorded before the work started, so no saving can be given.")
_CONTROLLER_NOT_READ = ("What the Controller spent could not be read in full, so it is not set against "
                        "the estimate: the difference would not be one.")
_ABOUT_THE_CONTROLLER = (_NO_ESTIMATE, _CONTROLLER_NOT_READ)

# Said with the one figure a user is shown, wherever it is shown (ROU-68, F24).
MOVED_IS_APPROXIMATE = (
    "Approximate: that is what the delegate spent, counted the way the delegate's harness counts it. "
    "Its cache reads are beside the figure and not in it. Nothing is taken off it for what delegating "
    "cost the Controller, which `routemark report` and the console show per task as your Controller's "
    "own usage, never taken off this figure."
)

# Recorded on every cost, beside the Controller's figure it describes. That recorded
# figure is not shown (ROU-68); what IS shown since ROU-87 is read afresh at report time.
APPROXIMATE = (
    "These marks are approximate. The Controller's figure is its whole session between the two "
    "times, so anything else it did in that session in that window is counted here too, and two "
    "tasks that overlapped in one session are each charged the overlap. Cache reads are not in "
    "that figure: they are the same context read again, and a number that is mostly re-reading "
    "cannot be compared with one made of tokens spent fresh."
)


def _who_drove(project_root: Path, start: datetime, end_at: datetime, told=None) -> dict | None:
    """The one Controller session that SPENT something inside this window (the founder, 2026-09-22).

    Not whichever session file happens to have been written most recently when
    you ask: that keeps moving after the work is done, so a Controller that did
    unrelated work in the project an hour later would win, and the task would
    be charged a session that was not running when it happened.

    **Never guessed between sessions** (the founder's decision A, 2026-09-24).
    Every session recorded for the project is read over the window, from every
    Controller, or only from the one the run was told (`--controller`) when it
    names one Routemark can read. When MORE than one of them spent inside it,
    nothing on the machine says which drove this task, and the answer carries
    `ambiguous`: why it is not read. So does a Claude Code session kept only for
    a folder ABOVE the project: a Workflow agent working in a worktree keeps no
    session of its own there, and the one above is its parent's (the rounds 2
    and 3 dogfood charged an agent its parent's 4,139 tokens, "complete"). A
    Codex session kept for a folder above is still read and said to be (the
    founder, 2026-09-22: Codex is started at a workspace root).

    Where none of them spent anything in the window -- a window too short to
    hold a turn -- the most recently written is taken, and reading a nought
    from it is a real answer. A session whose file was last written before the
    window opened cannot hold a record inside it, so it is not read, except
    each Controller's best one, which is that fallback.

    **By time, when not by directory** (the founder, 2026-10-08: "matched by
    time, not by directory"). Where no session is recorded against the project
    or a folder containing it -- every project of the overnight of 2026-10-08
    was a copy under the temp folder -- every session of the Controllers asked
    whose file was being written across the moment the window opened
    (`controller_usage.being_written_at`) is a candidate. Exactly one is taken
    and read over the window as above, and the answer says it was matched by
    time; more than one is `ambiguous`, in words that name the time; none is
    the answer None, said as today. The directory match stays first.

    **A Codex worker is never a candidate of its own** when it was spawned
    after the window opened: it is its parent's own work on the task, read
    into the parent's figure by the reader (`controller_usage.codex_with_workers`)
    and said. One already being written when the window opened may be a
    Controller of its own (the night's three Controllers, each spawned from
    one manager) and stands as a candidate like any other.
    """
    try:
        opened = start.timestamp()
    except (AttributeError, OverflowError, ValueError, OSError):
        opened = None
    asked = [told] if told in CONTROLLERS else list(CONTROLLERS)
    found, spending = [], []
    for name in asked:
        reader = CONTROLLERS[name]
        try:
            candidates = controller_usage.find_sessions_and_where(
                name, Path(project_root), home=Path.home())
        except Exception:  # noqa: BLE001 -- POL-4, and only about THIS Controller
            continue
        best = None
        for where, against in candidates:
            try:
                if name == "codex" and _a_worker_spawned_inside(where, start):
                    continue  # the parent's own work on the task: read into the parent's figure, never its own
                at = where.stat().st_mtime
                if best is not None and opened is not None and at < opened:
                    continue
                read = reader(where, start, end_at)
                spent = sum(read[field] for field in COUNTERS)
            except Exception:  # noqa: BLE001 -- POL-4, and only about THIS session
                continue
            one = {"name": name, "where": where, "against": against, "read": read,
                   "spent": spent, "at": at}
            if best is None:
                best = one
            if spent > 0:
                spending.append(one)
        if best is not None:
            found.append(best)
    if not found:
        return _by_time(project_root, start, end_at, asked)
    if len(spending) > 1:
        names = sorted({one["name"] for one in spending})
        return {"name": names[0] if len(names) == 1 else None, "ambiguous": (
            f"{len(spending)} session records ({' and '.join(names)}) spent inside this window, and "
            "nothing the Controller said tells which of them drove this task, so what it spent "
            "is not read.")}
    if spending:
        one = spending[0]
        if one["name"] == "claude-code" and Path(one["against"]) != Path(project_root):
            return {"name": one["name"], "ambiguous": _kept_for_a_folder_above(one["against"])}
        return one
    return max(found, key=lambda one: one["at"])


def _kept_for_a_folder_above(above) -> str:
    """The one sentence that says a Claude Code session kept for a folder above the project is not read.

    Built here and nowhere else, for the two places that refuse one: the finder, of the one session
    that spent inside the window (`_who_drove`), and the reading of the session a Controller told
    (`_the_file_told`; the founder's 3 B of 2026-10-10: "keep today's refusal for that one case,
    blank with a reason and no new sentence"). The folder goes through the remover, as every path
    said on a record does.
    """
    return (f"claude-code keeps no session record for this project itself. The one it kept "
            f"for {credentials.redact(str(above))}, a folder above it, spent inside "
            "this window, and it may be another session's (a Workflow agent's parent session "
            "is kept there, for one), so what it spent is not read.")


def _a_worker_spawned_inside(where: Path, start: datetime) -> bool:
    """Whether a rollout is a Codex worker spawned after `start`: read off its `session_meta` line alone."""
    facts = controller_usage.codex_session_meta(where)
    return bool(facts and facts["parent"] and controller_usage._after(facts["timestamp"], start) is True)


def _by_time(project_root: Path, start: datetime, end_at: datetime, asked: list[str]) -> dict | None:
    """The one session being written at the moment the window opened, when none is recorded by directory.

    The founder's words (2026-10-08): "matched by time, not by directory".
    Every session of the Controllers asked whose file was being written across
    `start` is a candidate (`controller_usage.being_written_at`). One: read over
    the window as a directory match is, and marked `by_time` with the moment,
    so the reading can say so. More than one: `ambiguous`, in words that name
    the time -- nothing by type and keys tells which of them drove the task,
    and Routemark never guesses between sessions (his decision A, 2026-09-24).
    None: None, and the caller says no session record was found.
    """
    live = []
    for name in asked:
        try:
            for where, _ in controller_usage.being_written_at(name, start, Path.home()):
                live.append((name, where))
        except Exception:  # noqa: BLE001 -- POL-4, and only about THIS Controller
            continue
    if not live:
        return None
    when = start.isoformat()
    if len(live) > 1:
        names = sorted({name for name, _ in live})
        return {"name": names[0] if len(names) == 1 else None, "ambiguous": (
            f"{len(live)} session records ({' and '.join(names)}) were being written at {when}, the moment "
            f"this task's window opened, and none is recorded for {credentials.redact(str(project_root))} "
            "or a folder containing it, so the match is by time alone; nothing by type and keys tells "
            "which of them drove this task, so what it spent is not read.")}
    name, where = live[0]
    try:
        read = CONTROLLERS[name](where, start, end_at)
        spent = sum(read[field] for field in COUNTERS)
        at = where.stat().st_mtime
    except Exception:  # noqa: BLE001 -- POL-4, and only about THIS session
        return None
    return {"name": name, "where": where, "against": Path(project_root), "read": read, "spent": spent,
            "at": at, "by_time": when}


def _matched_by_time_said(project_root, when: str) -> str:
    """The one sentence that says a session was matched by time, wherever the match is said."""
    return (f"This session was matched by time, not by directory: no session record for "
            f"{credentials.redact(str(project_root))} or a folder containing it was found on this machine, "
            f"and this was the one session being written at {when}, the moment this task's window opened.")


def session_at(project_root, moment, told=None) -> str | None:
    """The Controller session the one finder names at `moment`, as a path for a record, or None.

    The same function as the merge-time and report-time readings use
    (`_who_drove`: by directory, then by time), asked at the moment of
    delegation so that the session can be written on the first attempt's
    record as a fact beside `controller` (`controller_session`; the founder's
    yes of 2026-10-08, 9 A) and the report need not search later. The window
    read runs from the moment to now. None where none is found or two cannot
    be told apart, and nothing is written then; None too unless the one found
    SPENT inside that window and its file was written at or after the moment
    (a file that holds a turn inside the window was), since the finder
    otherwise names the most recently written session, a stand-in for a figure
    of zero at a merge and never a fact to put on a record (the review of the
    round of 2026-10-09: recorded, it was read at report time over the whole
    window, and told two sessions apart by recency). Redacted as every path on
    a record is. Never raises (POL-4): a figure is never a reason to stop work.
    """
    try:
        start = _when(moment)
        if start is None:
            return None
        end_at = _to_the_end_of_its_second(datetime.now(timezone.utc))
        chosen = _who_drove(Path(project_root), start, end_at, told)
        if chosen is None or "ambiguous" in chosen or chosen.get("where") is None:
            return None
        if not chosen.get("spent") or not _a_number(chosen.get("at")) or chosen["at"] < start.timestamp():
            return None
    except Exception:  # noqa: BLE001
        return None
    return credentials.redact(str(chosen["where"]))


def session_told(told) -> str | None:
    """The session the Controller named told this command it is, as a path for a record, or None (MEAS-7).

    The founder's sentence of 2026-10-10: "Where the Controller told the
    command that delegated the task which session it is, that session is the
    one read and neither rule is needed; what it told is believed only for the
    Controller the command names." `told` is that name, as the command was
    given it (`--controller`). Asked before the finder (`session_at`) by the
    command that delegates a task, and by `begin` for work the Controller does
    itself; what picks the file, and what is not believed, is
    `controller_usage.session_told`. Redacted as every path on a record is.
    Never raises (POL-4): a figure is never a reason to stop work.
    """
    try:
        where = controller_usage.session_told(told, Path.home())
    except Exception:  # noqa: BLE001
        return None
    return None if where is None else credentials.redact(str(where))


def named(who: str | None) -> str:
    """A Controller's name for a person to read, when there may not be one."""
    return who or "a Controller whose name was not recorded"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _when(value) -> datetime | None:
    """A time, from a `datetime` or from ISO 8601 text. None when it is neither."""
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _right_now(like: datetime) -> datetime:
    """Now, shaped like `like`, so a time without a zone is compared with a now without one."""
    now = datetime.now(timezone.utc)
    return now if like.tzinfo is not None else now.replace(tzinfo=None)


def _a_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


# --- 1. the marks a first attempt carries (MEAS-7, Q-17) ---------------------


def task_marks(began=None, estimate=None, kind=None) -> dict | None:
    """The three optional marks, checked before anything is spent. None when none was given.

    Every failure here is loud and retryable: the work has not started, the
    Controller typed the mark and can type it again, and measurement is never
    what stops a delegation (POL-4). None of the three is required and none is a
    setting; `kind` is free text and is never checked against a list (Q-17 --
    using it to find comparable work is phase 2).
    """
    marks: dict[str, Any] = {}
    if began is not None:
        when = _when(began)
        if when is None:
            raise Problem(
                f"--began is {credentials.redact(str(began))!r}, which is not a time.",
                "Give it as ISO 8601, for example --began 2026-09-20T09:15:00+00:00. It is when you "
                "started on this task -- choosing it, writing the contract -- which is before now.",
            )
        if when > _right_now(when):
            raise Problem(
                "--began is in the future, so it cannot be when the Controller started on this task.",
                "Give the time it actually started, as ISO 8601.",
            )
        marks["began"] = when.isoformat()
    if estimate is not None:
        text = str(estimate).strip()
        if not (text.isascii() and text.isdigit() and int(text) > 0):
            raise Problem(
                f"--estimate is {credentials.redact(str(estimate))!r}, which is not a whole number of "
                "tokens above zero.",
                "Give your own usage in fresh tokens -- input + output + cache writes, not cache "
                "reads -- for example --estimate 50000: what the task would cost your plan through your "
                "own subagent. It is recorded before delegating and never shown, set against nothing.",
            )
        marks["estimate_tokens"] = int(text)
    if kind is not None:
        # Free text somebody typed, kept on a record that is read and printed:
        # through the remover, like every other piece of text from outside.
        label = credentials.redact(str(kind)).strip()
        if not label:
            raise Problem("--kind says nothing.",
                          'Give a short label for the kind of work, for example --kind "test scaffolding".')
        marks["kind"] = label
    return marks or None


def marks_belong_to_the_first_attempt(say) -> None:
    """Said, not obeyed, when a continuation is given marks of its own.

    A chain's window and its estimate are the first attempt's: that is where the
    task began and where the estimate was recorded. Ignoring these with a word
    is smaller than a stop, and measurement never stops work.
    """
    say("--began, --estimate and --kind belong to the first attempt of a chain, where the task's "
        "window starts and the estimate was recorded. They are ignored here; this chain keeps the "
        "first attempt's.")


# --- 2. a run whose worker is the Controller (Q-17) --------------------------


def not_a_delegation(run_id: str, account: dict, doing: str) -> None:
    """A direct run has no delegate's work to judge, review, merge, carry on or blame.

    Work the Controller did itself is a run (Q-17), so every command that takes
    a run meets one. It has no private copy, no result and no review, so the
    commands that are about a delegate's result say so plainly and retryably
    rather than half doing the job or reporting an emptiness as a fault.
    """
    if "direct" not in account:
        return
    who = credentials.redact(named(account["direct"].get("controller")))
    raise Problem(
        f"Run {run_id} is work the Controller ({who}) did itself, not a delegation, so there is "
        f"nothing to {doing}.",
        f"`routemark progress --run {run_id}` says when it began and whether it has ended. "
        f"`routemark direct end --run {run_id}` closes it and records what it cost.",
    )


def begin(project_root: Path, kind=None, say=print, controller: str | None = None) -> dict:
    """Start recording work the Controller does itself (Q-17, MEAS-7).

    A run, and no new kind of record. It makes no working area, no private copy
    and no lock, and it does not touch `used` -- that is what this machine has
    set up and used for DELEGATION (DISC-2), and nothing was delegated here.

    There is no estimate here and no saving anywhere on the run. An estimate is
    what doing a task YOURSELF would have cost, set against what delegating it
    actually cost (MEAS-7); doing it yourself under your own estimate of it
    saves nothing, and a number called a saving there would be a number about
    nothing. What this records is what the work cost, which is the figure that
    replaces the estimate on the next comparable task.

    The project is named and must have been added, exactly as for a delegation:
    nothing is guessed from the current directory (POL-1). Its settings are read
    so that a project nobody added is loud, and are deliberately NOT checked
    against the phase: Routemark hands nothing to a delegate here, so a setting
    about what a delegate may reach has nothing to honour, and refusing would
    stop the Controller recording its own work.

    `controller` is the Controller saying who it is, as `delegate --controller`
    does (OBS-7): free text through the remover, since a key can be pasted into
    any flag. Not given, it is recorded as None, "not recorded", and never
    guessed from a session file.

    Where the Controller named told this command which session it is, that
    session is written on the run as `controller_session`, the fact a first
    attempt carries, by the rule a delegation uses (`session_told`; MEAS-7,
    the founder, 2026-10-10), and `end` reads that session, so the baseline
    is read from the session that did the work. Nothing is looked for where
    nothing was told, as before: `end` then finds the session by its two rules.

    The name the project's own file gives it and the organisation it names are
    written on the run as a delegation writes them on a first attempt
    (`project.on_record`, TEAM-1): two facts beside the project's path, each
    only where its line is there.
    """
    from . import judge  # judge reaches here through delegate: asked for where the cycle cannot close

    marks = task_marks(kind=kind)  # before the home exists: a bad mark costs nothing
    chosen = project.load(Path(project_root))
    told_session = session_told(controller.strip() if controller and controller.strip() else None)
    run_id, record_dir = state.new_run(state.open_home())
    now = _now()
    account = {
        "run": run_id,
        "project": str(chosen.root.resolve()),
        # A fact with a time, the way `merged` and `abandoned` are: this run's
        # worker is the Controller, and it began then. Not a status -- nothing
        # reads it to permit or refuse a step, only to say what this run is --
        # and not a value from a fixed list: it is the Controller's own name.
        "direct": {"controller": credentials.redact(controller.strip())
                   if controller and controller.strip() else None, "began": now},
        # The run's ordinary times, so that everything which already reads a run
        # -- progress, disk, clean-up -- reads this one without knowing about it.
        "started": now,
    }
    # TEAM-1: what the project's own file names it and its organisation, written as a delegation's
    # first attempt writes them (`project.on_record`): direct work is counted in the summary too.
    account.update(project.on_record(chosen))
    if marks:
        account["task"] = marks
    if told_session is not None:
        # The two facts a first attempt carries where its session was told (`_told_session`): `end`
        # then reads that session over the window, in place of the finder's two rules.
        account["controller_session"] = told_session
        account["controller_session_told"] = True
    judge._write(record_dir, account)
    say(f"Run {run_id}: work you are doing yourself on {chosen.root.resolve()}, from {now}. "
        "No delegate, no private copy, nothing to watch.")
    say(f"When you have finished: `routemark direct end --run {run_id}`")
    return account


def end(run_id: str, say=print) -> dict:
    """Record when the Controller finished its own work, and what that window cost (MEAS-7)."""
    from . import judge

    with judge._locked(run_id, say):
        record_dir, account = judge._read(run_id)  # inside the lock: nothing read here is stale
        if "direct" not in account:
            raise Problem(
                f"Run {run_id} is a delegation, not work the Controller did itself.",
                f"`routemark progress --run {run_id}` says how that attempt went. `routemark direct "
                "end` closes a run that `routemark direct begin` opened.",
            )
        if account.get("ended"):
            # Not a problem: the run is closed and its account is on the record,
            # so the honest thing is to read it back and change nothing. Moving
            # the end time would stretch the window over whatever has happened
            # since, and a second reading would be a different figure for the
            # same work.
            say(f"Run {run_id} already ended at {account['ended']}. Nothing has changed.")
            return account
        account["ended"] = _now()
        judge._write(record_dir, account)
        # After the end is on record, never before: the same order a merge uses.
        # `record_on` returns whether its own write held; a direct run does no
        # further write after this, so keeping the answer in memory here (never
        # in `record_on`, which merge and abandon call before writing again)
        # lets `direct_handed_back` report cost_recorded from the write's own
        # outcome rather than from what the in-memory cost happens to hold, with
        # no undeclared field ever reaching disk (parking-lot D2).
        held = record_on(record_dir, run_id, account, account["ended"], judge._write, say)
        account["_cost_write_held"] = held
        if held:
            after_the_close(run_id)  # a direct run's last write: its line, then the figures closed before the rule
        return account


# --- 3. what it cost (MEAS-3, MEAS-7) ----------------------------------------


def record_on(record_dir: Path, run_id: str, account: dict, to: str, write, say) -> bool:
    """Work out what this cost and put it on the record. It never raises (POL-4, principle 1).

    Called after the work it measures is done and recorded -- after a merge has
    landed, after an abandonment, after a direct run's end -- and never inside
    the compare-and-swap that lands a merge. Anything going wrong is said in one
    line and recorded as an absent figure with the reason; what has already
    happened has happened and stays.

    Returns whether the write actually held (parking-lot D2): the in-memory
    `account` carries `cost` either way, because a figure worked out but not
    yet on disk is still true of this moment, but a caller that hands back
    whether the cost was RECORDED must be told the write's own outcome, not
    read it off the in-memory account it can no longer tell apart from one
    that landed. It is RETURNED and never written onto the account: `merge` and
    `abandon` call this and then write the same account again through the
    reclaim, so a flag left on it would land on disk as an undeclared field.
    Only `end` keeps the answer, in memory, for `direct_handed_back`.
    """
    try:
        account["cost"] = account_of(run_id, account, to)
    except Exception as error:  # noqa: BLE001 -- a figure is never a reason to undo work
        account["cost"] = absent(f"{type(error).__name__}: {credentials.redact(str(error))}")
        say(f"What this cost could not be worked out ({account['cost']['absent']}). Everything else "
            "is done and stands; nothing depends on this figure.")
    try:
        write(record_dir, account)
    except Exception as error:  # noqa: BLE001 -- nor is recording one
        say(f"What this cost was worked out but could not be recorded "
            f"({type(error).__name__}: {credentials.redact(str(error))}).")
        return False
    return True


def after_the_close(run_id: str) -> None:
    """The last thing a close does, after its LAST write of the record: the task's line into the index of
    closed tasks (`closed.note`, the founder's 2 A of 2026-10-14), then the figures of the tasks that closed
    before the rule that keeps one (`keep_figures_closed_before`, his 1 A as answered 2026-10-15).

    Called by `merge._merge` and `abandon` after the reclaim's write (which writes the record again after
    `record_on`, and a merged chain's earlier attempts too: a line written before it was stale the moment it
    was written, the speed round's review), and by `end` after `record_on`'s, which is a direct run's last.
    Never inside a merge's compare-and-swap. Neither part raises or says anything: the index and the kept
    figures are Routemark's own convenience, and a close is never undone or held up for them.
    """
    from . import closed  # asked for here: `closed` reads `report`, which reads this module

    closed.note(run_id)
    keep_figures_closed_before(run_id)


# Said on a figure kept at a later close than the task's own (`keep_figures_closed_before`).
KEPT_LATER = ("This task closed before the rule that keeps the figure at the close, so its figure was kept at a "
              "later close.")


def keep_figures_closed_before(run_id: str) -> None:
    """At every close, the figure of each task on this machine that closed BEFORE the rule that keeps one
    is kept, once (the founder's decision 1 A of 2026-10-15, the speed round).

    Every merged chain and ended direct run whose last attempt names its session (`cost.controller.session`)
    and keeps no figure (`kept_figure` is None; an abandoned task keeps none, his words) is looked for
    through the index of closed tasks (`closed.records`: after the first such close there is nothing left
    to do, and the look parses no closed record). Each one's figure is worked out by the SAME function the
    close uses (`figure_at_the_close`, grouped as it groups, over the records already read), with the version
    and the time it was kept, and one note saying it was kept later (`KEPT_LATER`); a task whose session is
    gone keeps nothing and stays as it is, absent and said at report time.

    Each record is written the way a claim writes a closed record (`organisations._claim_one`): the run's
    lock taken without waiting (a run something else holds is left to it: the next close keeps it), its
    directory opened once, the record read from disk inside the lock and checked to be its own, the
    figure put on what was read, and that written back; then its line in the index is made current
    (`closed.note`). Never raises and never says anything (POL-4: a figure is never a reason to undo work,
    and a home that cannot be written keeps nothing). The closing task's own figure is `account_of`'s, never
    this function's.
    """
    try:
        from . import closed, judge, organisations, report, skills

        records, _ = closed.records()
        if not records:
            return
        delegation = {one: account for one, account in records.items() if "direct" not in account}
        candidates: list[tuple[str, str, str]] = []  # (the tip, its session, when it closed)
        for chain in report._chains(delegation):
            if chain["status"] != "merged" or run_id in chain["chain"] or chain["tip"] == run_id:
                continue
            tip = chain["account"]
            merge = tip.get("merge") if isinstance(tip.get("merge"), dict) else {}
            if kept_figure(tip) is None and isinstance(merge.get("at"), str):
                session = _the_controller(tip)[0]
                if session is not None:
                    candidates.append((chain["tip"], session, merge["at"]))
        for one, account in records.items():
            if one == run_id or "direct" not in account or not isinstance(account.get("ended"), str):
                continue
            if kept_figure(account) is None:
                session = _the_controller(account)[0]
                if session is not None:
                    candidates.append((one, session, account["ended"]))
        if not candidates:
            return
        version = skills.installed_version()
        for tip, session, to in candidates:
            if _a_session_to_read(session)[0] is None:
                continue  # its session is gone: nothing is kept, and the report says so
            try:
                _keep_one_later(tip, session, to, records, version, judge, organisations, closed)
            except Exception:  # noqa: BLE001 -- this task stays as it is; the next is still tried
                continue
    except Exception:  # noqa: BLE001 -- a close has happened and stands; the kept figures are a convenience
        return


def _keep_one_later(tip: str, session: str, to: str, records: dict, version, judge, organisations, closed) -> None:
    """One task's figure kept later, as `keep_figures_closed_before` says: under the run's lock, taken
    without waiting; the record read from disk, checked, and written back with the figure on it."""
    import fcntl

    work = judge.the_working_area()
    work.mkdir(parents=True, exist_ok=True)
    with open(work / f"{tip}.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return  # something else holds this run: left to it, and kept at the next close
        home_fd = os.open(state.home(), organisations._DIR)
        try:
            runs_fd = os.open("runs", organisations._DIR, dir_fd=home_fd)
        finally:
            os.close(home_fd)
        try:
            run_fd = os.open(tip, organisations._DIR, dir_fd=runs_fd)
        finally:
            os.close(runs_fd)
        try:
            valid = lambda row: (isinstance(row, dict) and row.get("run") == tip  # noqa: E731
                                 and isinstance(row.get("project"), str))
            account = organisations._read(run_fd, "run.json", valid)
            if account is None or kept_figure(account) is not None or "abandoned" in account:
                return
            if _the_controller(account)[0] != session:
                return  # the record changed since the index read it: left to the next close
            controller = account["cost"]["controller"]
            figure, _ = figure_at_the_close(tip, account, to, session, records=records)
            if figure is None:
                return
            figure["notes"] = [*(figure.get("notes") or []), KEPT_LATER]
            figure.update({"routemark": version, "kept": _now()})
            controller["figure"] = credentials.redact_all(figure)
            organisations._write(run_fd, "run.json", account, valid)
        finally:
            os.close(run_fd)
    closed.note(tip)


def counters_of(controller) -> dict[str, int] | None:
    """The four counters on a Controller's part of a cost record, or None when they are not all there.

    One counter that is not a number makes the whole set unusable: a figure
    summed from some of them would be a smaller number wearing the same name.
    """
    if not isinstance(controller, dict):
        return None
    counters = controller.get("counters")
    if not isinstance(counters, dict):
        return None
    found = {name: counters.get(name) for name in COUNTERS}
    return found if all(_a_number(value) for value in found.values()) else None


def controller_tokens(controller) -> int | None:
    """The Controller's figure, worked out from the counters every time it is shown.

    Never the stored `tokens`: a record written before 2026-09-21 carries a sum
    of all four counters, and the counters beside it are the fact. No counters,
    no figure -- and an absent figure is never a zero.
    """
    counted = counters_of(controller)
    return None if counted is None else sum(counted[name] for name in CHARGED)


def placed_of(controller) -> dict[str, int] | None:
    """The three figures the reading placed, or None when there is no usable split.

    None for a record written before the window was ever read turn by turn --
    which is why an old record still reads right: it is charged its whole
    window, and the words say so. One figure that is not a whole count makes
    the set unusable, for the same reason `counters_of` refuses a partial set.
    """
    if not isinstance(controller, dict):
        return None
    split = controller.get("by_activity")
    if not isinstance(split, dict):
        return None
    found = {name: split.get(name) for name in PLACED}
    if not all(_a_number(value) and value >= 0 for value in found.values()):
        return None
    return found


def unplaced_tokens(controller) -> int | None:
    """What the reading could not place: the Controller's own figure less what it placed.

    Worked out every time it is asked for, never stored, so it always
    reconciles with the counters. A reading that placed MORE than the counters
    hold has not reconciled at all, and a negative remainder is never taken as
    one: there is no split, and `charged_to_delegating` falls back to the whole
    window.
    """
    split = placed_of(controller)
    tokens = controller_tokens(controller)
    if split is None or tokens is None:
        return None
    rest = tokens - sum(split.values())
    return rest if rest >= 0 else None


def split_of(controller) -> dict[str, int] | None:
    """The split, when it reconciles with the counters and placed something at all.

    The one door to a split anything acts on: `placed_of` says what is written
    down, and this says whether it can be believed.

    A reading that placed nothing -- every figure zero -- says nothing about
    where the window went, so it is not a split and the whole window is
    charged. Believing it would hand back a flattering net worked out from
    none of the tokens.
    """
    split = placed_of(controller)
    if split is None or unplaced_tokens(controller) is None or not any(split.values()):
        return None
    return split


def cost_of_delegating(controller) -> int | None:
    """What delegating cost the Controller: the overhead of it, plus what it built itself.

    Review is in neither side and is not here (E-1, E-2). None when there is
    no usable split, and an absent figure is never a zero:
    `charged_to_delegating` is what a caller wanting a figure either way asks.
    """
    split = split_of(controller)
    return None if split is None else split["delegating"] + split["building"]


def charged_to_delegating(controller) -> tuple[int | None, bool]:
    """What the stored `saved_tokens` is set against, and whether the split reading gave it.

    `(figure, True)` when the window was read and placed; `(figure, False)` when
    it was not, and the whole window is charged, as it was before the window
    was ever read. `(None, False)` when there is no Controller figure at all.
    """
    split_cost = cost_of_delegating(controller)
    if split_cost is not None:
        return split_cost, True
    return controller_tokens(controller), False


def absent(why: str) -> dict:
    """A figure that could not be worked out, with the reason, and never a zero in its place."""
    return {"absent": why, "approximate": APPROXIMATE}


def account_of(run_id: str, account: dict, to: str) -> dict:
    """What this task cost, over the window ending at `to`. Works it out; records nothing."""
    notes: list[str] = []
    if "direct" in account:
        first, delegate_part = account, None
        began = account["direct"].get("began") or account.get("started")
        # A direct run has no attempt: its own start stands as the first, and its end closes the window.
        first_started, ended = account.get("started"), ()
    else:
        chain, broken = _chain(run_id, account)
        notes += broken
        first = chain[0][1]
        began = (first.get("task") or {}).get("began") or first.get("started")
        delegate_part = _delegate(chain)
        first_started, ended = first.get("started"), [record.get("ended") for _, record in chain]
    marks = first.get("task") or {}
    estimate = marks.get("estimate_tokens")
    if "direct" not in account and not marks.get("began") and estimate is None:
        controller_part = _delegated_by_hand()
    else:
        # Who the run was told drove it, the Controller's own word (OBS-7), and nothing guessed.
        told = (account["direct"].get("controller") if "direct" in account
                else first.get("controller"))
        # And the session it told the command that delegated the task (or began the direct run),
        # where the record says it did: that one is read, and neither rule is needed (MEAS-7).
        controller_part = _controller(Path(str(account.get("project") or ".")), began, to, told,
                                      _told_session(first), first_started, ended)
    if "abandoned" not in account and isinstance(controller_part.get("session"), str):
        # The figure, worked out once here and kept (MEAS-7, his 1 A of 2026-10-14). An abandoned task
        # keeps none: his words. Where none can be worked out, the record says so and stays as before.
        figure, not_kept = figure_at_the_close(run_id, account, to, controller_part["session"])
        if figure is not None:
            controller_part["figure"] = figure
        elif not_kept:
            controller_part["notes"].append(not_kept)

    saved = None
    if "direct" in account:
        # Work the Controller did itself has nothing to save against: see
        # `begin`. There is nothing missing here, so there is nothing to say.
        estimate = None
    elif "abandoned" in account:
        notes.append(_NOTHING_MERGED)
    if "direct" in account:
        pass  # no estimate, no saving, and nothing left out to explain
    elif estimate is None:
        notes.append(_NO_ESTIMATE)
    elif controller_part["tokens"] is None or not controller_part["complete"]:
        notes.append(_CONTROLLER_NOT_READ)
    elif "abandoned" not in account:
        # May be negative, and is kept negative (MEAS-7): a delegation that cost
        # more than doing the work directly was reckoned to is exactly what
        # DECIDE-1 has to be told about.
        #
        # Set against the cost of DELEGATING, which is the split's figure
        # where the window was read turn by turn and the whole window where it
        # was not (E-2, E-3).
        #
        # RECORDED, not shown as a net (ROU-68): a net made from a Controller's own
        # count is not consistent enough to show; since ROU-87 the Controller's
        # usage is shown per task, read afresh at report time, and set against
        # nothing. It stays on the record so that the question can be reopened,
        # with the console, from the real history.
        charged, _ = charged_to_delegating(controller_part)
        saved = None if charged is None else estimate - charged
    return {
        "window": {"from": began, "to": to},
        "delegate": delegate_part,
        "controller": controller_part,
        "estimate_tokens": estimate,
        "saved_tokens": saved,
        "notes": notes,
        "approximate": APPROXIMATE,
    }


def _chain(run_id: str, account: dict) -> tuple[list[tuple[str, dict]], list[str]]:
    """Every attempt from the first to this one, oldest first, and what could not be read.

    Followed by each run's own `after`, the fact `delegate --after` records, and
    never by a run id's timestamp: two attempts in one chain can land in the
    same wall-clock second. Every id is checked to be one before it is a path,
    and a chain is walked at most as far as it is long.
    """
    from . import judge

    chain = [(judge.a_run_id(run_id), account)]
    seen, notes = {run_id}, []
    earlier = account.get("after")
    while isinstance(earlier, str) and earlier not in seen:
        seen.add(earlier)
        try:
            _, before = judge._read(judge.a_run_id(earlier))
        except Problem as gone:
            notes.append(f"An earlier attempt of this chain could not be read ({gone.message}), so "
                         "what it used is absent from this figure. Absent is not nothing.")
            break
        chain.append((earlier, before))
        earlier = before.get("after")
    return list(reversed(chain)), notes


def _delegate(chain: list[tuple[str, dict]]) -> dict:
    """What the delegate used across the whole chain, summed per counter.

    Every attempt counts, including one that was abandoned or failed: it cost
    what it cost. An attempt whose harness reported nothing is counted in
    `attempts` and not in `reported`, and said -- absent is not zero.
    """
    counted = [record.get("usage") for _, record in chain]
    counted = [usage for usage in counted if isinstance(usage, dict) and usage]
    part: dict[str, Any] = {
        "chain": [run_id for run_id, _ in chain],
        "attempts": len(chain),
        "reported": len(counted),
        "usage": None,
        "notes": [],
    }
    for usage in counted:
        part["usage"] = _added(part["usage"] or {}, usage)
    missing = len(chain) - len(counted)
    if missing:
        part["notes"].append(
            f"{missing} of {len(chain)} attempt(s) did not report usage. What those used is absent "
            "from this figure, which is not the same as nothing.")
    return part


def _added(total: dict, usage: dict) -> dict:
    """`total` plus one attempt's counters, number by number, through nested ones such as a cache's.

    The harness's own `cost` is left out: MEAS-7 lets a money figure appear only
    with its rate assumption stated, and 1a states none. It stays on that
    attempt's own record, labelled as that harness's. Whatever does not add -- a
    word where a number was, a counter that changed shape between attempts -- is
    left as it was, never guessed at.
    """
    for name, value in usage.items():
        if name == "cost":
            continue
        so_far = total.get(name)
        if isinstance(value, dict) and isinstance(so_far, (dict, type(None))):
            total[name] = _added(dict(so_far or {}), value)
        elif _a_number(value) and (so_far is None or _a_number(so_far)):
            total[name] = (so_far or 0) + value
    return total


def _to_the_end_of_its_second(when: datetime | None) -> datetime | None:
    """A moment recorded to the second, taken as the whole of that second.

    Routemark writes its times to the second, so a merge recorded at 09:15:42
    happened somewhere inside that second. Read as the instant 09:15:42.000000,
    it would drop everything the Controller did in the rest of it -- and the
    last thing it did before merging is in exactly that second. The window's
    START needs no such thing: a start truncated down already takes in the whole
    of its own second. A time given with a fraction is left exactly as it was.
    """
    return when if when is None or when.microsecond else when.replace(microsecond=999_999)


def _delegated_by_hand() -> dict:
    """No Controller figure for a run that carries neither mark. Absent, with the reason.

    Neither `--began` nor `--estimate` was given, so nothing on this run says a
    Controller drove the task at all. Reading the session that happens to be
    open in the project charges whatever else was going on there to this task:
    on the MacBook pilot (2026-09-21) a run delegated by hand waited 38 minutes
    for its review and was charged 31,885 tokens from an unrelated session, and
    the next Controller read that back as what the last delegation had cost it.
    The same shape as any other absent figure, so everything that already knows
    an absent figure is not a zero handles this one too.
    """
    # No name is looked for: this run carries no mark saying a Controller drove
    # it at all, so there is nothing to attribute and nothing to scan for.
    return {"name": None, "session": None, "tokens": None,
            "counters": None, "complete": False,
            "notes": ["No --began mark and no --estimate were given, so Routemark cannot tell which "
                      "Controller session, if any, did this task, and gives no Controller figure "
                      "for it. Absent is not zero. Give --began, or --estimate, on the first "
                      "attempt of a chain and the window is measured."]}


# The tools whose turns can be placed, and what each one says the turn was
# doing. Taken from the reading the coordinator did BY HAND over the second
# pilot's two transcripts (docs/reviews/pilot-2-2026-09-20/), which is what E-3
# was judged on before any of it was built. A tool not named here places
# nothing: the turn falls to the remainder, which is shown.
#
# Naming a tool here is not enough on its own for the two that carry a path:
# what a read or a write was doing depends on WHERE it was, and
# `_what_a_turn_was_doing` decides that from the path.
_WAITING_ON_A_RUN = ("BashOutput", "TaskOutput", "Monitor", "KillShell", "TaskStop")
_READING_THE_RESULT = ("Read", "NotebookRead")
_WRITING = ("Write", "Edit", "MultiEdit", "NotebookEdit")
# The SHAPE of an MCP tool's name: every MCP tool in Claude Code is named `mcp__<server>__<tool>`, the
# browser's among them. Such a tool is placed nowhere, the remainder: the rule table's last row
# (`docs/rou-191-loop-rule-2026-10-21.md`, the founder's yes of 2026-10-21; on the four real windows the
# MCP turns were the desktop app's own, not the result). Until that day the shape placed the turn as
# review, the Controller looking at the result (parking lot 2026-09-21, N2). The shape still says which
# tool calls' strings the naming reads (`_a_tool_routemark_reads`): a contract written through one opens
# the window and names the task.
_AN_MCP_TOOL = "mcp__"
# Words in a shell command that say the Controller was running the result
# rather than looking into the run. Matched as whole words -- but `/` and `-`
# are word boundaries, so a PATH holding one of these words reads as running
# the result. That is the way round this reading wants to be wrong: review is
# in neither side of the saving, so it flatters nothing. Placed by time since
# the founder's A of 2026-10-21: review after the first attempt started, study
# before it (there is no result yet to run), like a read inside the project.
_RUNNING_IT = ("pytest", "uvicorn", "curl", "npm", "pnpm", "yarn", "cargo", "gradle", "make")
# A `routemark` COMMAND being run: the word in command position -- at the start
# of the command or of a line, after `;`, `&&`, `||`, `|` or `(`, and after any
# number of env assignments, with or without a path in front of it -- and
# followed by a space or the end, so a path that merely ENDS in the word does
# not count either. `\broutemark\b` used to match any path with the word in it,
# because `.` and `-` are word boundaries: on a project named
# `routemark-pilot-2` every shell command naming the project was charged to
# delegating (docs/economics-checked-2026-09-21.md, difference 2). What this
# does not catch: a quoted or variable path to the binary (`"$RM" home`,
# `'/opt/bin/routemark' home`) and a command run through `xargs`, `env` or
# `sudo`. Those place nothing rather than the wrong thing, and the remainder
# line shows them.
_A_ROUTEMARK_COMMAND = re.compile(r"(?:^|\n|[;&|(]+)\s*(?:\w+=\S*\s+)*(?:[\w./~-]*/)?routemark(?=\s|$)")


def _a_whole(value) -> int:
    """A counter as `controller_usage` reads it: a whole number, or nothing at all."""
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _inside(at, start, end) -> bool | None:
    """Whether a turn falls in the window. None when that cannot be decided honestly.

    A time with a zone and a window without one, or the other way about, cannot
    be compared, and which side it falls is never guessed at.
    """
    if at is None:
        return None
    try:
        if start is not None and at < start:
            return False
        if end is not None and at > end:
            return False
    except TypeError:
        return None
    return True


def _order(at) -> float:
    """A turn's place in the order, as a number that can always be compared.

    Sorting `datetime`s directly raises on a transcript that mixes one with a
    zone and one without, which would throw the whole reading away over a
    single odd line.
    """
    try:
        return at.timestamp()
    except (AttributeError, OSError, OverflowError, ValueError):
        return 0.0


def _in_the_project(given: dict, project_root: Path) -> bool | None:
    """Whether the file this turn touched is inside the project. None when it cannot be told."""
    return _under(given, project_root)


def _in_a_runs_copy(given: dict, state_home: str) -> bool | None:
    """Whether the file this turn touched is inside a run's own private copy.

    The Controller reviews the delegate's work where the run made it, which is
    never the project itself: it is the private copy under the state home's
    working area, `<home>/work/<run id>.judged/...`. A read there is reading THE
    RESULT, the same as a read inside the project.
    """
    from .delegate import WORK  # named there, beside the copies themselves; imported here
    #                             rather than at the top because `delegate` imports this module.

    if not state_home:
        return None
    try:
        return _under(given, Path(state_home).expanduser().resolve() / WORK)
    except (OSError, ValueError):
        return None


def _under(given: dict, root: Path) -> bool | None:
    """Whether the path this turn named is inside `root`. None when it cannot be told.

    The one place a turn's path is read, so reading a file and writing one are
    decided by the same rule on the same path. None when the tool named no
    path, or named something that is not one: nothing is guessed from a path
    that could not be read.
    """
    where = given.get("file_path") or given.get("notebook_path") or ""
    if not isinstance(where, str) or not where or root is None:
        return None
    try:
        return Path(where).expanduser().resolve().is_relative_to(root)
    except (OSError, ValueError):
        return None


def _before_the_attempt(at, first_started) -> bool | None:
    """Whether a turn at `at` was before the first attempt started. None when that cannot be told: a turn
    with no time, a window with no first start, or two times that cannot be compared."""
    if at is None or first_started is None:
        return None
    try:
        return at < first_started
    except TypeError:
        return None


# A word of a shell command that has the shape of a path Routemark can resolve on its own: one starting
# at the root or at the home (`~`). A relative path (`src/app.py`, `./app.py`) is resolved against
# nothing, because the Controller's working directory is not recorded and Routemark's own is not it,
# and places nothing: the honest direction, and the remainder line shows it.
_A_PATH_SHAPED_WORD = re.compile(r"""(?:^|[\s=:'"(])((?:~|/)[^\s'"()<>|;&]*)""")


def _paths_named(command: str) -> list[str]:
    """Every path-shaped word of a shell command, as written."""
    return [found for found in _A_PATH_SHAPED_WORD.findall(command) if found not in ("/", "~")]


def _what_a_turn_was_doing(tool, given: dict, project_root: Path, state_home: str,
                           at=None, first_started=None) -> str | None:
    """Which of `PLACED` this turn belongs to, `STUDY`, or None when nothing places it.

    Nothing here guesses. A shell command that RUNS a `routemark` command is
    Routemark's own loop; one that runs the tests or the application is review
    after the first attempt started, wherever it runs them; one that otherwise
    reaches into the state home is the Controller looking into a run. Reading
    inside the project, or inside the run's own copy, is reading THE RESULT,
    which is review; reading anything else places nothing. Writing inside the
    project is the Controller BUILDING the task itself; writing outside it is
    the contract and the hidden acceptance, which is specifying. A tool whose
    NAME has the shape of an MCP tool's (`_AN_MCP_TOOL`) places nothing, the
    rule table's last row. Everything else places nothing.

    Three rows are placed by TIME as well (the rule table, 2026-10-21): a read or
    a write inside the project before the first attempt started (`at` before
    `first_started`) is `STUDY`, the task's own cost, in none of the three; so is
    a test run before it (the founder's A of 2026-10-21); and a shell command is
    placed by the path it names, as a `Read` or a `Write` is -- review after the
    attempt, study before it -- last of the shell rules, before "places nothing".
    A turn with no time, or a window with no first start, places nothing on those
    rows: nothing is guessed about when it was.
    """
    if tool in _WAITING_ON_A_RUN:
        return "delegating"
    before = _before_the_attempt(at, first_started)
    if tool in _READING_THE_RESULT:
        # Review is in NEITHER side of the saving (E-2), so a turn placed here
        # is taken out of what delegating cost. Only reading THE RESULT belongs
        # there. The result is in two places: the project, once the work has
        # merged, and the run's own private copy, which is where the Controller
        # reads it before then -- the review line read 0 over a real pilot
        # window where it was about 40,000 while only the project counted
        # (docs/economics-checked-2026-09-21.md, difference 3). Reading a task
        # contract, a requirement or any other document elsewhere is left
        # UNPLACED, and so is a read whose path could not be read at all: the
        # remainder line then says how much of the window this is, rather than
        # the reading quietly making delegating look cheaper than it was. The
        # wrong answer in the honest direction, the same way round as the
        # branch below.
        if _in_the_project(given, project_root) or _in_a_runs_copy(given, state_home):
            # Before the first attempt started there is no result yet to read: the Controller is
            # studying the task, which it does whichever way it works (the rule table, 2026-10-21).
            return None if before is None else (STUDY if before else "review")
        return None
    if tool in _WRITING:
        inside = _in_the_project(given, project_root)
        if inside is None:
            return None
        # Outside the project it is the contract and the hidden acceptance
        # being written. Work that was not this task at all gets charged here
        # too, which makes delegating look dearer than it was -- the wrong
        # answer in the honest direction, and the remainder line says how much
        # of the window this reading never placed at all. Inside the project
        # before the first attempt started it is the task's own cost, study.
        if not inside:
            return "delegating"
        return None if before is None else (STUDY if before else "building")
    if tool != "Bash":
        return None
    command = given.get("command")
    if not isinstance(command, str) or not command.strip():
        return None
    if _A_ROUTEMARK_COMMAND.search(command):
        return "delegating"
    # Running the result is review (E-2) WHEREVER it is run, and it is run in
    # the run's own copy, which is under the state home -- so this comes before
    # the state-home test, which would otherwise charge every `cd
    # <home>/work/<id>.judged && pytest` to delegating: 28,033 tokens, 31% of
    # what one real pilot window charged there
    # (docs/economics-checked-2026-09-21.md, difference 2). Reaching into the
    # state home without running anything is still the Controller looking into
    # a run. Before the first attempt started there is no result to run: the
    # tests then are the Controller studying the task, as a read inside the
    # project is (his A of 2026-10-21).
    if any(re.search(rf"\b{word}\b", command) for word in _RUNNING_IT):
        return None if before is None else (STUDY if before else "review")
    if (state_home and state_home in command) or ".routemark" in command:
        return "delegating"
    # Last: a command placed by the path it names, as a `Read` or a `Write` is (the rule table,
    # 2026-10-21): `cat`, `grep`, `sed` or `cd` on a path inside the project or the run's own copy is
    # reading the result after the attempt and studying the task before it. Over each path-shaped
    # word; a path that cannot be resolved places nothing.
    for word in _paths_named(command):
        named = {"file_path": word}
        if _in_the_project(named, project_root) or _in_a_runs_copy(named, state_home):
            return None if before is None else (STUDY if before else "review")
    return None


def _plain_text(path: Path) -> str | None:
    """A file's text, opened without following a link and only as a regular file. None otherwise.

    For a path a record carries, or a file found beside one: a record is data,
    so a link standing where a session should be is not followed
    (`sandbox._A_DIRECTORY_ITSELF` and the version file are read the same way).
    """
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except (OSError, ValueError):
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        held = []
        while True:
            more = os.read(descriptor, 1 << 20)
            if not more:
                break
            held.append(more)
        return b"".join(held).decode(errors="replace")
    except OSError:
        return None
    finally:
        os.close(descriptor)


def _assistant_turns(session_file: Path, *, plain_only: bool = False) -> list[dict] | None:
    """Every assistant turn of one Claude Code transcript: when, what it charged, its tools.

    `plain_only` reads the file only as a regular file, never through a link
    (`_plain_text`); `by_task` reads that way, `by_activity` as it always has.

    One message's usage block is repeated once per content block that message
    has, every repeat under the same `message.id` and carrying identical
    numbers (`controller_usage`'s module docstring). The usage is taken
    last-wins here for exactly the reason it is taken last-wins there, so this
    reading and the counters add up the same set of tokens; the CONTENT blocks
    are gathered across the repeats, because the tool call this reading needs
    may be on any one of them.

    Each turn also carries its four counters apart, the model that answered,
    and, for each tool call, when its result came back (`answered`, by the
    call's id, from the user line that carries a `tool_result` for it): how
    long a call was RUNNING is what tells which `routemark delegate` made a
    run (`by_task`). A call with no result in the file has none there.

    And each carries `version`, the Controller's own version as its line names
    it (a top-level `version` on every assistant line, read by
    `controller_usage.a_version`: a short version or nothing), which is what
    `by_task` lists as the versions a task was done as.

    None when the file is not there, cannot be read, or does not look like a
    Claude Code session record. Never raises.

    For the rule on pauses (`_Pauses`), each also carries `life`, the cache life its cache write
    states; `woken`, when the last background task's end was told to the session between the turn
    before it and this one; and `compacted`, whether the session was compacted between the two.

    What it reads out of a file is kept while the file stands as it was
    (`controller_usage.kept_or_read`, ROU-168): the turns handed back are
    shared with every later reading of the same file, and nothing changes
    them but `_texts_as_kept` and `_the_model_said`, which keep on a turn
    what each works out of it.
    """
    turns = controller_usage.kept_or_read("turns read plainly" if plain_only else "turns", session_file,
                                          lambda: _read_assistant_turns(session_file, plain_only=plain_only),
                                          follow=not plain_only)
    return None if isinstance(turns, str) else turns


_A_READ_THAT_FAILED = "The file could not be read."


# The cache lives a Claude Code session states on a cache write, each with its length (`usage.cache_creation`).
_CACHE_LIVES = {"ephemeral_1h_input_tokens": timedelta(hours=1), "ephemeral_5m_input_tokens": timedelta(minutes=5)}
# The tools that wait for the user: a call of one of these still open is not the Controller working.
_WAITS_FOR_THE_USER = frozenset({"AskUserQuestion", "ExitPlanMode"})


def _the_life_stated(written) -> timedelta | str | None:
    """How long what a turn wrote to the cache is kept, as the session states it: None where it wrote nothing or
    states nothing, and "mixed" where it states more than one life, which is no one length."""
    if not isinstance(written, dict):
        return None
    stated = [life for name, life in _CACHE_LIVES.items() if _a_whole(written.get(name))]
    return stated[0] if len(stated) == 1 else "mixed" if stated else None


def _read_assistant_turns(session_file: Path, *, plain_only: bool) -> list[dict] | str | None:
    """`_assistant_turns`, read from the file itself; a read that failed as text, which
    `controller_usage.kept_or_read` never keeps (triage 8 of round 0.1.0b33), so the next build reads
    the file again. None, which is kept, is a file that is not a Claude Code session record."""
    if plain_only:
        text = _plain_text(Path(session_file))
        if text is None:
            return _A_READ_THAT_FAILED
        lines = text.splitlines()
    else:
        try:
            lines = Path(session_file).read_text(errors="replace").splitlines()
        except OSError:
            return _A_READ_THAT_FAILED
    recognised = False
    turns: dict[str, dict] = {}
    answered: dict[str, datetime | None] = {}
    woken, compacted = None, False  # since the last answer read
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            entry = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        if "sessionId" in entry:
            recognised = True
        message = entry.get("message")
        if entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
            compacted = True
        origin = entry.get("origin")
        if entry.get("type") == "user" and isinstance(origin, dict) and origin.get("kind") == "task-notification":
            woken = _when(entry.get("timestamp")) or woken
        if entry.get("type") == "user" and isinstance(message, dict):
            for block in message.get("content") if isinstance(message.get("content"), list) else []:
                if (isinstance(block, dict) and block.get("type") == "tool_result"
                        and isinstance(block.get("tool_use_id"), str)):
                    answered.setdefault(block["tool_use_id"], _when(entry.get("timestamp")))
            continue
        if entry.get("type") != "assistant":
            continue
        usage = message.get("usage") if isinstance(message, dict) else None
        if not isinstance(usage, dict):
            continue
        key = message.get("id")
        if not isinstance(key, str) or not key:
            key = f"line:{len(turns)}"
        if key not in turns:
            turns[key] = {"at": None, "own": 0, "write": 0, "tools": [], "calls": [], "version": None,
                          "woken": woken, "compacted": compacted}
            woken, compacted = None, False
        turn = turns[key]
        turn["at"] = _when(entry.get("timestamp"))
        # A repeat of the message that names no version does not take away the one an earlier line named.
        turn["version"] = controller_usage.a_version(entry.get("version")) or turn["version"]
        # Counted exactly as `controller_usage` counts them -- a whole number or
        # nothing -- so this reading and the counters add up the same tokens and
        # the remainder worked out between them is a real remainder.
        turn["own"] = sum(_a_whole(usage.get(field))
                          for field in ("input_tokens", "output_tokens"))
        turn["write"] = _a_whole(usage.get("cache_creation_input_tokens"))
        turn["life"] = _the_life_stated(usage.get("cache_creation"))
        turn["input"] = _a_whole(usage.get("input_tokens"))
        turn["output"] = _a_whole(usage.get("output_tokens"))
        turn["read"] = _a_whole(usage.get("cache_read_input_tokens"))
        turn["model"] = message.get("model") if isinstance(message.get("model"), str) else None
        for block in message.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                turn["tools"].append((block.get("name"), block.get("input")))
                turn["calls"].append(block.get("id") if isinstance(block.get("id"), str) else None)
    if not recognised:
        return None
    for turn in turns.values():
        turn["answered"] = [answered.get(call) if call else None for call in turn["calls"]]
    return sorted(turns.values(), key=lambda turn: (turn["at"] is None, _order(turn["at"])))


def by_activity(session_file, start, end, project_root, first_started=None, ended=()) -> dict | None:
    """The Controller's window, read turn by turn and placed (E-3). Never raises (POL-4).

    A turn's own input and output are placed by what THAT turn was doing. Its
    cache write is placed by what the turn BEFORE it was doing, because a cache
    write is the cost of taking in the previous turn's tool result -- the
    attribution the coordinator used by hand on the pilot transcripts, where
    cache writes were two thirds of each window, so charging them to the wrong
    turn would have decided the answer on its own. The label carries in from
    before the window opens, so the first turn inside it charges its write to
    whatever caused it.

    None when the transcript cannot be read or is not one. All three at zero is
    a real answer -- a window in which nothing could be placed -- and the
    callers treat it as no split, so the whole window is charged.

    **The rule table** (MEAS-7 as reworded on 2026-10-21; `docs/rou-191-loop-rule-2026-10-21.md`).
    `first_started` is when the task's first attempt started (the chain's first `started`): a read
    or a write inside the project before it is `study`, the task's own cost, counted apart from the
    three and with the cache writes that follow it by the same before-rule; a shell command is
    placed by the path it names (`_what_a_turn_was_doing`). `ended` is when each attempt ended:
    the first turn inside the window after each is the Controller's first turn back, and
    its cache write goes to delegating whatever the turn before it was doing, kept apart as
    `rebuilt`, the tokens with the minutes between that turn and the Controller's turn before it,
    summed over the attempts; None where no turn inside the window came after an attempt's end.
    Without `first_started` the two rows that need it place nothing, as a turn with no time does.
    """
    try:
        turns = _assistant_turns(session_file)
        if turns is None:
            return None
        return _placed_over(turns, start, end, project_root, first_started, ended)
    except Exception:  # noqa: BLE001 -- a figure is never a reason to stop work (POL-4)
        return None


def _placed_turn(turn: dict, root: Path, home: str, first_started) -> str | None:
    """Where one turn goes by what it did and when (`_what_a_turn_was_doing`), given the first attempt's start."""
    tool, given = (turn["tools"][0] if turn["tools"] else (None, None))
    return _what_a_turn_was_doing(tool, given if isinstance(given, dict) else {}, root, home,
                                  at=turn["at"], first_started=first_started)


def _whole_minutes(later, earlier) -> int | None:
    """The minutes from `earlier` to `later`, to the nearest whole minute; None when they cannot be compared."""
    try:
        return round((later - earlier).total_seconds() / 60)
    except (TypeError, AttributeError):
        return None


class _Rebuilds:
    """The cache write on the first turn back after each wait: which turn is the first after each attempt's end.

    `next(turn, previous)` says whether `turn` is the first turn after an attempt ended that has not
    been met yet, and takes that end; `previous` is the Controller's turn before it. The minutes of each
    wait are summed as they are met.
    """

    def __init__(self, ended) -> None:
        self.pending = sorted((_when(at) if isinstance(at, str) else at for at in (ended or ())
                               if at is not None), key=_order)
        self.met = 0
        self.tokens = 0
        self.minutes = 0

    def first_after(self, turn: dict, previous: dict | None) -> bool:
        if not self.pending or _inside(turn["at"], None, self.pending[0]) is not False:
            return False
        self.pending.pop(0)
        # Later ends this turn is also after are the same wait, met once.
        while self.pending and _inside(turn["at"], None, self.pending[0]) is False:
            self.pending.pop(0)
        self.met += 1
        self.minutes += (_whole_minutes(turn["at"], previous["at"]) if previous is not None else None) or 0
        return True

    def charged(self, tokens: int) -> None:
        self.tokens += tokens

    def said(self, tokens: int | None = None) -> dict | None:
        """The rebuild as a fact, or None where no turn after an attempt's end was met; `tokens` where the
        caller charged them itself (`_charge`, in whole-token shares)."""
        if not self.met:
            return None
        return {"tokens": self.tokens if tokens is None else tokens, "minutes": self.minutes}


def _was_going(span, at: datetime) -> bool:
    """Whether what started and ended at `span`'s two times was going at `at`; one that does not say its start, or
    started before and does not say its end, is not known to have stopped, and is taken as going."""
    started, ended = span
    return started is None or not _earlier(at, started) and (ended is None or not _earlier(ended, at))


class _Pauses:
    """The session read again after an idle pause (MEAS-7, the founder's "Yes, its own line" of 2026-12-16).

    `tokens(turn)` takes the Controller's turns in order and gives how much of this one's cache write had been in
    the cache before the gap: what the turn before held (read and written) less what this one still read, and never
    more than it wrote. It is 0 unless the gap outlived the cache life the session states AND, at the moment the
    cache ran out, nobody is seen to have been working: no run in `runs` (each its start and its end; one that does
    not say both is not known to have ended), no call of the turn before still open, no background task whose end
    was told afterwards, and no subagent between its first turn and the end of its last (`subagents()`, asked only
    when the rest allows a pause). Where that cannot be told it is 0 too, and the write goes where the other rules put it:
    no life or two stated, the session compacted in the gap, or another model answering, whose cache it never was.
    A Codex session states no life, so none of its turns is a pause.
    """

    def __init__(self, runs, subagents) -> None:
        self.runs, self.subagents = runs, subagents
        self.held = None  # the last turn that held anything in the cache
        self.life = None  # the last life stated
        self.compacted, self.woken = False, None  # since `held`: a turn that failed holds nothing, and may carry them

    def tokens(self, turn: dict) -> int:
        held, life = self.held, self.life
        self.life = turn.get("life") or self.life
        self.compacted = self.compacted or bool(turn.get("compacted"))
        self.woken = turn.get("woken") or self.woken
        if turn["at"] is None or not turn["read"] + turn["write"]:
            return 0
        compacted, woken = self.compacted, self.woken
        self.held, self.compacted, self.woken = turn, False, None
        if held is None or compacted or not isinstance(life, timedelta):
            return 0
        again = min(turn["write"], held["read"] + held["write"] - turn["read"])
        ran_out = held["at"] + life
        if (again <= 0 or not _earlier(ran_out, turn["at"]) or turn.get("model") != held.get("model")
                or self._someone_worked(held, woken, ran_out)):
            return 0
        return again

    def _someone_worked(self, held: dict, woken: datetime | None, ran_out: datetime) -> bool:
        if any(_was_going(run, ran_out) for run in self.runs):
            return True
        for (name, _), back in zip(held["tools"], held["answered"]):
            if name not in _WAITS_FOR_THE_USER and (back is None or _earlier(ran_out, back)):
                return True
        if woken is not None and _earlier(ran_out, woken):
            return True
        return any(_was_going(subagent, ran_out) for subagent in self.subagents())


def _placed_over(turns, start, end, project_root, first_started, ended) -> dict:
    """`by_activity` over turns already read: the three buckets, `study` and `rebuilt`."""
    placed = {name: 0 for name in (*PLACED, STUDY)}
    root = Path(project_root).expanduser().resolve()
    home = str(state.home())
    rebuilds = _Rebuilds(ended)
    before = None
    previous = None  # the Controller's turn before this one that has a time
    for turn in turns:
        doing = _placed_turn(turn, root, home, first_started)
        inside = _inside(turn["at"], start, end)
        if inside is not True:
            # Outside the window, or unplaceable in time. Its tokens are not
            # this task's, but what it was doing still explains the next
            # turn's cache write -- unless it could not be placed in time at
            # all, in which case nothing is claimed about the turn after it.
            before = doing if inside is False else None
            if turn["at"] is not None:
                previous = turn
            continue
        if doing in placed:
            placed[doing] += turn["own"]
        if rebuilds.first_after(turn, previous):
            placed["delegating"] += turn["write"]
            rebuilds.charged(turn["write"])
        elif before in placed:
            placed[before] += turn["write"]
        before = doing
        previous = turn
    placed["rebuilt"] = rebuilds.said()
    return placed


def _told_session(record) -> str | None:
    """The session a record says the Controller told the command that made it, or None.

    `controller_session` beside `controller_session_told`: the two facts a
    first attempt, and a direct run, carry where the session on them is the
    one the Controller told the command (`session_told`). `controller_session`
    alone is a session the finder named at delegation (`session_at`), which is
    read as it was before: the merge's own two rules stand over it.
    """
    if not isinstance(record, dict) or record.get("controller_session_told") is not True:
        return None
    session = record.get("controller_session")
    return session if isinstance(session, str) and session.strip() else None


def _the_file_told(project_root: Path, session, told) -> tuple[Path | None, str | None]:
    """The file of the session the Controller told the delegating command, checked; or why that
    session is not read as this task's.

    The path is a record's, and a record is data: `_a_session_to_read`'s checks apply (under the
    Controller's own folders, a regular file, never a link). `(None, None)` where there is no such
    session on the record, where `told` names no Controller Routemark can read, or where the file
    cannot be opened now: the two rules then run as they did.

    **One told session is not read** (the founder's 3 B of 2026-10-10: "keep today's refusal for
    that one case, blank with a reason and no new sentence"): a Claude Code session kept for a
    folder above the project and not for the project itself. A Claude Code subagent's command is
    told its PARENT's session (measured 2026-10-08), and a Workflow agent in a worktree keeps none
    of its own, so read as told it was charged its parent's figure and called complete: the very
    thing the finder refuses (`_who_drove`). Then `(None, why)`, the finder's own reason in the same
    words (`_kept_for_a_folder_above`), and the two rules are NOT run in its place: the Controller
    said which session it is, and that one is not this task's to read. Which folder a session is
    kept for is `controller_usage.claude_code_kept_for`'s answer, over the folders the finder
    counts as containing the project. Everything else is read as it was built: a Claude Code
    session kept for the project itself, or for a folder that does not contain it, and any Codex
    session (Codex is started at a workspace root: the founder, 2026-09-22). Never raises (POL-4).
    """
    if not (isinstance(told, str) and told in CONTROLLERS) or session is None:
        return None, None
    try:
        where, _ = _a_session_to_read(session)
        if where is None:
            return None, None
        if told == "claude-code":
            kept_for = controller_usage.claude_code_kept_for(where, Path(project_root), Path.home())
            if kept_for is not None and kept_for != Path(project_root):
                return None, _kept_for_a_folder_above(kept_for)
        return where, None
    except Exception:  # noqa: BLE001 -- POL-4, and only about THIS session
        return None, None


def _the_session_told(project_root: Path, session, told, start: datetime, end_at: datetime) -> dict | None:
    """The session the Controller told the delegating command, read over the window, shaped as `_who_drove` answers.

    The founder's sentence (MEAS-7, 2026-10-10): "that session is the one read
    and neither rule is needed". So nothing is matched by directory or by
    time, and two sessions spending inside the window are not weighed: the
    Controller said which one it is. Which file that is, and the one told
    session that is not read, with why (`ambiguous`, as `_who_drove` hands a
    refusal back), is `_the_file_told`'s answer. None where there is none to
    read, or where the file cannot be read now; the two rules then run as
    they did. Never raises (POL-4).
    """
    where, why_not = _the_file_told(project_root, session, told)
    if why_not is not None:
        return {"name": told, "ambiguous": why_not}
    if where is None:
        return None
    try:
        return {"name": told, "where": where, "session": session, "against": Path(project_root),
                "read": CONTROLLERS[told](where, start, end_at)}
    except Exception:  # noqa: BLE001 -- POL-4, and only about THIS session
        return None


def _controller(project_root: Path, began, to, told=None, session=None, first_started=None, ended=()) -> dict:
    """What the Controller spent over the window, read from its own harness's session record.

    Absent, with the reason, whenever it cannot be read honestly: no session
    record, a window with no ends to it, a file the reader could not place,
    sessions that cannot be told apart (`_who_drove`). The reader itself never
    raises over a bad file; the worst it does is call the reading incomplete,
    and an incomplete reading is never set against an estimate.

    `told` is the Controller the run recorded from what it said, if any.
    `session` is the session that Controller told the command that delegated
    the task, where the run's first attempt says it did (`_told_session`):
    that session is the one read, and neither rule of `_who_drove` is needed.
    One such session is not read, and the figure is then absent with the
    finder's own reason: Claude Code's, kept for a folder above the project
    (`_the_file_told`).

    `first_started` and `ended` are the task's first attempt's start and each
    attempt's end, as the records hold them, for the split's rule table
    (`by_activity`).
    """
    part: dict[str, Any] = {"name": None, "session": None, "tokens": None, "counters": None,
                            "complete": False, "notes": []}
    start, end_at = _when(began), _to_the_end_of_its_second(_when(to))
    if start is None or end_at is None:
        part["notes"].append("This run does not say when its window started and ended, so what the "
                             "Controller spent could not be placed in it.")
        return part
    chosen = _the_session_told(project_root, session, told, start, end_at)
    if chosen is None:
        chosen = _who_drove(project_root, start, end_at, told)
    if chosen is not None and "ambiguous" in chosen:
        part["name"] = chosen["name"]
        part["notes"].append(chosen["ambiguous"])
        return part
    if chosen is None:
        part["notes"].append(
            f"No session record for {credentials.redact(str(project_root))} was found on this "
            f"machine from any Controller Routemark can read ({', '.join(CONTROLLERS)}), so it "
            "cannot say which Controller drove this task or what it spent.")
        return part
    where, read = chosen["where"], chosen["read"]
    part["name"] = chosen["name"]
    # A path Routemark did not choose, kept on a record that is read and printed. A session the
    # Controller told is kept in the words the first attempt recorded it in, so that every task of
    # one session names it the same way and the report reads that session once for all of them.
    part["session"] = credentials.redact(str(chosen.get("session") or where))
    part["counters"] = {field: read[field] for field in COUNTERS}
    # Recorded as the reader gave them; the figure is what `controller_tokens`
    # makes of them, which is what everything else reads.
    part["tokens"] = controller_tokens(part)
    part["complete"] = bool(read["complete"])
    part["notes"] = [credentials.redact(str(note)) for note in read["notes"]]
    if chosen.get("by_time"):
        # Matched by time, not by directory (the founder, 2026-10-08): said on the record, in his words.
        part["notes"].append(_matched_by_time_said(project_root, chosen["by_time"]))
    elif Path(chosen["against"]) != Path(project_root):
        # The session was started somewhere above the project. Said, never
        # quietly charged: what else that session was doing in the window is
        # counted in with this task, and the user can see the directory.
        part["notes"].append(
            f"{chosen['name']} keeps no session record for this project itself, so the one it "
            f"kept for {credentials.redact(str(chosen['against']))}, the directory it was started "
            "in, was read instead. Anything else done there inside the window is counted in.")
    # The same transcript, over the same window, read a second time for a
    # different question: what those turns were DOING (E-3). Plain counts, and
    # nothing else. Recorded, and not shown (ROU-68); `by_task` is what is shown.
    split = by_activity(where, start, end_at, project_root, _when(first_started),
                        [_when(at) for at in ended if _when(at) is not None])
    if split is not None:
        part["by_activity"] = split
    return part


# --- The Controller's own usage per task, turn by turn (the founder, 2026-09-30) -----
#
# The figure above is a session's usage between two times, and two faults
# follow (docs/reviews/console-redesign-2026-09-30/measurement-decision.md):
# tasks that overlap in one session are each charged the overlap, so the sum
# over tasks is larger than the session; and the window opens at `--began`,
# after the Controller has written the contract. The founder's answers, B and B:
#
#   1. "A turn whose tool call names a run (routemark judge --run X, verdict,
#      merge, progress, wait, or the delegate that made X) belongs to that
#      run's task, exactly; a turn that names none is divided equally between
#      the tasks whose windows hold it, and that share is said to be
#      approximate. The sum over tasks equals the session."
#   2. "Routemark finds the earliest Controller turn whose written text matches
#      the run record's contract (contract.task, scope, acceptance) and opens
#      the window there; where no turn matches, the window opens at --began
#      (else the first attempt's start) as today, and says so."
#
# And his answers of 2026-10-01 (ROU-87, MEAS-7 as reworded): the window opens
# at the EARLIER of --began and the contract turn; the turn that wrote the
# contract is placed exactly, like a --run turn; `stop`, `attribute` and
# `abandon` name a run; a direct run (Q-17) is a task too, the baseline; and
# Claude Code's subagent transcripts beside the session are read.
#
# `by_task` is that reading, for one session. A task's own row of it is worked
# out once at the close and kept on the last attempt's record
# (`cost.controller.figure`, the founder's 1 A of 2026-10-14; `account_of`);
# `claude_usage` reads the kept rows over a whole state home, reads a session
# only for a task that kept none, and `report`, the summary and the console
# show what it returns. The rest of what a merge records is unchanged.

# The commands that name a run, run as a `routemark` command (the same command
# position `_A_ROUTEMARK_COMMAND` reads), and what follows them up to the end
# of that command: his list of 2026-09-30, `stop`, `attribute` and `abandon`
# added on 2026-10-01, `direct end`, which closes the direct run it names, and
# `answer`, which takes `--run` (the ROU-194 sheet's shape 11, 2026-10-24).
_NAMES_A_RUN = re.compile(
    r"(?:^|\n|[;&|(]+)\s*(?:\w+=\S*\s+)*(?:[\w./~-]*/)?routemark\s+"
    r"(?:judge|verdict|merge|progress|wait|stop|attribute|abandon|answer|direct\s+end)(?=\s|$)([^\n;&|)]*)")
# The two commands that MAKE a run, found by the run's recorded start (`_made_by`).
_A_DELEGATE = re.compile(
    r"(?:^|\n|[;&|(]+)\s*(?:\w+=\S*\s+)*(?:[\w./~-]*/)?routemark\s+delegate(?=\s|$)")
_A_DIRECT_BEGIN = re.compile(
    r"(?:^|\n|[;&|(]+)\s*(?:\w+=\S*\s+)*(?:[\w./~-]*/)?routemark\s+direct\s+begin(?=\s|$)")
_THE_RUN_FLAG = re.compile(r"--run(?:=|\s+)['\"]?([^\s'\"]+)")
_KINDS = ("exact", "alone", "shared")


def _commands(tools) -> list[str]:
    """The shell commands a turn ran, with a backslash-newline read as the space it stands for."""
    found = []
    for name, given in tools:
        if name == "Bash" and isinstance(given, dict) and isinstance(given.get("command"), str):
            found.append(given["command"].replace("\\\n", " "))
    return found


def _runs_named(tools) -> set[str]:
    """The run ids a turn's `routemark <a command of _NAMES_A_RUN> --run ID` names, each checked."""
    from . import judge

    named = set()
    for command in _commands(tools):
        for command_at in _NAMES_A_RUN.finditer(command):
            for flag in _THE_RUN_FLAG.finditer(command_at.group(1)):
                if judge.RUN_ID.fullmatch(flag.group(1)):
                    named.add(flag.group(1))
    return named


def _squeezed(text: str) -> str:
    """Text with every run of whitespace made one space: a contract written with other line breaks is the same."""
    return " ".join(text.split())


def _texts(value, depth: int = 0):
    """Every string in a tool call's input, however it is nested (a Write's content, a command, an edit)."""
    if depth > 8:
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for inner in value.values():
            yield from _texts(inner, depth + 1)
    elif isinstance(value, list):
        for inner in value:
            yield from _texts(inner, depth + 1)


def _the_contract(contract: dict) -> list[tuple[str, object]]:
    """What a turn must have written to have written this contract: `(part, text)` for each piece.

    His words name `contract.task, scope, acceptance`: the task, and every scope
    entry and every acceptance entry the record holds, each a piece of its own.
    A record that holds no scope or no acceptance has nothing there to match.
    Text is whitespace squeezed; an entry that is not text is kept as it is.
    """
    pieces: list[tuple[str, object]] = [("task", _squeezed(contract["task"]))]
    for part in ("scope", "acceptance"):
        entries = contract.get(part)
        for entry in entries if isinstance(entries, list) else []:
            pieces.append((part, _squeezed(entry) if isinstance(entry, str) else entry))
    return pieces


def _as_kept(text: str) -> tuple[str, ...]:
    """A text the way a turn wrote it and the way the record keeps it: through the remover (SAFE-4).

    `delegate` keeps every text of the contract on the record through
    `credentials.redact`, so a contract that held a credential-shaped value is
    on the record with it removed and in the turn with it there. The turn's
    text is read both ways, whitespace squeezed.
    """
    squeezed = _squeezed(text)
    kept = _squeezed(credentials.redact(text))
    return (squeezed,) if kept == squeezed else (squeezed, kept)


def _read_back(parsed: dict, part: str, value) -> bool:
    """Whether a TOML contract, read as TOML reads it, holds this piece as its own `part`."""
    held = parsed.get(part)
    if part == "task":
        return isinstance(held, str) and value in _as_kept(held)
    if not isinstance(held, list):
        return False
    return any((value in _as_kept(entry)) if isinstance(entry, str) else entry == value for entry in held)


def _a_tool_routemark_reads(name) -> bool:
    """Whether a tool is one `_what_a_turn_was_doing` reads at all: the shell, a writing or reading tool,
    one that waits on a run, or an MCP-shaped name. A tool handed back as a harness names it (a cell that
    hands its shell no command string, `controller_usage.CODEX_TOOLS`) is none of these, and what it was
    given is read nowhere: a cell's command strings reach this reading as shell commands, and nothing
    else in it does (the founder's B of 2026-10-24)."""
    return isinstance(name, str) and (
        name == "Bash" or name in _WRITING or name in _READING_THE_RESULT or name in _WAITING_ON_A_RUN
        or name.startswith(_AN_MCP_TOOL))


def _texts_as_kept(turn: dict) -> list[tuple[str, tuple[str, ...]]]:
    """Every string a turn's tool calls were given, for the tools Routemark reads (`_a_tool_routemark_reads`),
    in order, each with `_as_kept`'s ways of reading it.

    Worked out the first time a turn is asked and kept on the turn: a turn is read again for every task
    whose window opens after it, and the turns of a session file are kept while the file stands as it was
    (`_assistant_turns`, ROU-168), so the remover reads each string once and not once a task, a build.
    One of the two things ever added to a turn after it is read (`_the_model_said` is the other); each
    is worked out from the turn alone.
    """
    held = turn.get("as_kept")
    if held is None:
        held = [(text, _as_kept(text)) for name, given in turn["tools"] if _a_tool_routemark_reads(name)
                for text in _texts(given)]
        turn["as_kept"] = held
    return held


def _wrote(turn: dict, pieces: list[tuple[str, object]]) -> bool:
    """Whether a turn's tool calls wrote this contract whole: every one of its pieces (`_the_contract`).

    Each piece is found two ways, and nothing guessed: its text, whitespace
    squeezed, is inside some string the turn's calls were given (a Write's
    content, a command's here-document, an edit's new text); or that string is
    a TOML contract whose own task, scope or acceptance, read as TOML reads it,
    holds it -- a quote or a backslash is escaped in the file and not in the
    record. Either way the text is read as written and as the record keeps it,
    through the remover (`_as_kept`). A turn that wrote only some of the pieces
    (the task sentence echoed, say) did not write the contract.
    """
    import tomllib

    left = list(pieces)
    for text, ways in _texts_as_kept(turn):
        left = [(part, value) for part, value in left
                if not (isinstance(value, str) and any(value in way for way in ways))]
        if left and "task" in text:
            try:
                parsed = tomllib.loads(text)
            except (tomllib.TOMLDecodeError, ValueError):
                parsed = None
            if isinstance(parsed, dict):
                left = [(part, value) for part, value in left if not _read_back(parsed, part, value)]
        if not left:
            return True
    return False


def _end_of(record: dict) -> datetime | None:
    """When a task's window closes: its merge, else its abandonment. None while it has done neither.

    A direct run (Q-17) merges nothing: its window closes at its `ended`, which
    `direct end` writes. A delegation's `ended` is when its harness stopped, and
    is never read here.
    """
    if "direct" in record:
        return _to_the_end_of_its_second(_when(record.get("ended")))
    for fact in ("merge", "abandoned"):
        at = record.get(fact)
        when = _when(at.get("at")) if isinstance(at, dict) else None
        if when is not None:
            return _to_the_end_of_its_second(when)
    return None


def _earlier(one: datetime, other: datetime) -> bool:
    """Whether `one` is strictly before `other`. False when the two cannot be compared."""
    try:
        return one < other
    except TypeError:
        return False


def _opened(chain, turns) -> tuple[datetime | None, str | None, str, int | None]:
    """Where a task's window opens, how, the sentence that says so, and the turn that names the task.

    His answer 2 of 2026-09-30 and his answer of 2026-10-01: the window opens at
    the EARLIER of `--began` and the first turn that wrote the contract whole;
    where no turn did, at `--began`, else the first attempt's start. The turn
    that wrote the contract is handed back by its number whichever of the two
    won, because it names the task exactly (`_by_task`); a window opened at
    `--began` with no such turn names nothing.

    A direct run (Q-17) has no contract. The founder's answer of the morning of
    2026-10-01 gives it the same rule: its window opens at the EARLIER of its
    recorded `direct begin` (else its recorded start) and the turn that ran
    `routemark direct begin` for it (`_the_making_turn`, the one rule `_made_by`
    reads too), and that turn is handed back, because it names the run
    exactly. Where no such turn is found, at its recorded begin, as before.
    """
    first = chain[0][1]
    started = _when(first.get("started"))
    if "direct" in first:
        direct = first["direct"] if isinstance(first["direct"], dict) else {}
        began = _when(direct.get("began"))
        own = "This is the Controller's own work (a direct run), which has no contract, "
        recorded, how, named = ((began, "began", "its recorded `direct begin`") if began is not None
                                else (started, "started", "its recorded start"))
        if recorded is None:
            return None, None, "This direct run does not say when it began.", None
        number = _the_making_turn(turns, first)
        if number is None:
            return recorded, how, (own + f"and no turn that ran `direct begin` for it was found, so the "
                                   f"window opens at {named}."), None
        # The begin turn is placed exactly by `_made_by`, through the same `_the_making_turn`:
        # one mechanism, so nothing is handed back here (the review of track Q, finding 1).
        at = turns[number]["at"]
        if _earlier(recorded, at):
            return recorded, how, (
                own + f"so the window opens at the earlier of two times: the turn that ran `direct begin` for "
                f"it, at {at.isoformat()}, and {named}, at {recorded.isoformat()}, which is earlier."), None
        return at, "direct begin", (
            own + f"so the window opens at the earlier of two times: the turn that ran `direct begin` for it, "
            f"at {at.isoformat()}, and {named}, at {recorded.isoformat()}, which is not earlier."), None
    began = _when((first.get("task") or {}).get("began")) if isinstance(first.get("task"), dict) else None
    contract = first.get("contract") if isinstance(first.get("contract"), dict) else {}
    wanted = _squeezed(contract.get("task")) if isinstance(contract.get("task"), str) else ""
    if not wanted:
        why = "This task's record carries no contract text to look for"
    elif started is None:
        why = "The first attempt does not say when it started, so no turn can be said to be before it"
    else:
        pieces = _the_contract(contract)
        last = _to_the_end_of_its_second(started)
        for number, turn in enumerate(turns):
            if _inside(turn["at"], None, last) is True and _wrote(turn, pieces):
                at = turn["at"]
                if began is not None and _earlier(began, at):
                    return began, "began", (
                        f"The first Controller turn that wrote this task's contract (its task, scope and "
                        f"acceptance) was at {at.isoformat()}, and --began, at {began.isoformat()}, is "
                        "earlier, so the window opens at --began, the earlier of the two."), number
                said = (f"Opened at {at.isoformat()}, the first Controller turn that wrote this task's "
                        "contract: its task, scope and acceptance.")
                if began is not None:
                    said += f" --began, at {began.isoformat()}, is not earlier."
                return at, "contract", said, number
        why = ("No Controller turn before the first attempt started wrote this task's contract "
               "(its task, scope and acceptance)")
    if began is not None:
        return began, "began", f"{why}, so the window opens at --began, as before.", None
    if started is not None:
        return started, "started", (f"{why}, and no --began was given, so the window opens at the "
                                    "first attempt's start, as before."), None
    return None, None, f"{why}, and neither --began nor the first attempt's start is recorded.", None


def _a_task(chain) -> dict:
    """The part of `by_task`'s answer about one task, before anything is charged to it."""
    runs = [pair[0] if isinstance(pair, (list, tuple)) and pair else None for pair in chain]
    return {"task_run": runs[0] if runs else None, "runs": runs,
            "window": {"from": None, "to": None, "opened": None, "why": None},
            "by_model": {}, "fresh": None, "cache_read": None,
            "exact": {"fresh": 0, "cache_read": 0}, "alone": {"fresh": 0, "cache_read": 0},
            "shared": {"fresh": 0, "cache_read": 0}, "subagents": {"fresh": 0, "cache_read": 0},
            # None until a figure is read for the task: absent is not "no version was named" ([]).
            "controller_versions": None,
            # The delegation itself (MEAS-7, 2026-10-21): None until the task's turns are placed by the
            # rule table, a cell's turns by the command strings it hands its shell (`CODEX_CELL`).
            "loop": None, "remainder": None, "rebuilt": None, "study": None,
            # The session read again after an idle pause, in neither (2026-12-16): None for a Codex session, which
            # states no cache life, and on a figure kept before the rule.
            "paused": None,
            "notes": []}


def _usable(chain) -> str | None:
    """Why a chain cannot be read, or None. Every id is checked before it is trusted as one."""
    from . import judge

    if not isinstance(chain, (list, tuple)) or not chain:
        return "This task was given as no runs at all."
    for pair in chain:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or not isinstance(pair[1], dict)
                or not isinstance(pair[0], str) or not judge.RUN_ID.fullmatch(pair[0])):
            return ("One of this task's runs is not a run id with its record, so the task is not read. "
                    "Absent is not zero.")
    return None


def _shares(value: int, among: int) -> list[int]:
    """`value` divided equally `among` ways in whole tokens, the remainder one each to the first ones."""
    whole, left = divmod(value, among)
    return [whole + (1 if n < left else 0) for n in range(among)]


def _a_plain_file(path: Path) -> bool:
    """Whether `path` is a regular file itself, not a link to one. Never raises."""
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except (OSError, ValueError):
        return False


def _subagent_files(session_file: Path) -> tuple[list[Path], str | None]:
    """The subagent transcripts Claude Code keeps beside a session, and a note when they were not looked at.

    For session `<dir>/<id>.jsonl` they are `<dir>/<id>/subagents/agent-*.jsonl`
    (read off the real files of 29 September: the same lines as the session's,
    with `isSidechain` and an `agentId`). A folder that is not there is no files
    and nothing to say; a folder that is a link is not followed, and that is said.
    """
    beside = session_file.parent / session_file.stem
    folder = beside / "subagents"
    for each in (beside, folder):
        try:
            mode = os.lstat(each).st_mode
        except (OSError, ValueError):
            return [], None
        if stat.S_ISLNK(mode):
            return [], ("The folder of subagent transcripts beside the session is a link, which is not "
                        "followed, so no subagent's turns are read.")
        if not stat.S_ISDIR(mode):
            return [], None
    try:
        return sorted(folder.glob("agent-*.jsonl")), None
    except OSError:
        return [], "The folder of subagent transcripts beside the session could not be listed."


def _held_by(turn, windows) -> list[int]:
    """The tasks whose windows hold this turn, by number."""
    return [n for n, window in enumerate(windows)
            if window is not None and _inside(turn["at"], window[0], window[1]) is True]


def _write_goes(before, holders, own):
    """Where a turn's cache write goes: where the turn before it went, among this turn's holders, else with it."""
    carried = [n for n in (before[0] if before else ()) if n in holders]
    if not carried:
        return own
    kind = before[1] if len(carried) == len(before[0]) else ("alone" if len(carried) == 1 else "shared")
    return tuple(carried), kind


def _each_once_as_last_named(sightings) -> list[str]:
    """The versions a task's charged lines named, each once, in the order of the time each was LAST named.

    `sightings` is `(when, version)` for every line charged to the task that named
    one, in the order the reading met them: the session's own lines, then each
    subagent file's. The founder's fact is one, "the version it did its last task
    as" (2026-10-07), so the list's last entry is the version of the task's last
    charged line: a session that goes back to a version it named before ends on
    that one, and a subagent's line counts by its own time, not by its file being
    read after the session's. Lines of one time stay in the order the reading met
    them, and so does a line with no readable time: it is placed with the latest
    line met before it. Times are put in order; a version is only a key here, a
    fact to show and never compared (DISC-4).
    """
    last: dict[str, float] = {}
    for at, named in sightings:
        before = last.pop(named, None)
        place = _order(at) if at is not None else max(last.values(), default=0.0)
        last[named] = place if before is None else max(before, place)
    return sorted(last, key=last.get)


def _the_model_said(turn: dict) -> str:
    """The model a turn names, through the remover, or the words for none: worked out the first time a turn
    is charged and kept on it, as `_texts_as_kept` keeps its strings, since a kept turn is charged again at
    every build (ROU-168)."""
    held = turn.get("model_said")
    if held is None:
        held = credentials.redact(turn["model"]) if turn["model"] else "a model the session did not name"
        turn["model_said"] = held
    return held


REBUILT = "rebuilt"
PAUSED = "paused"


def _charge(tasks, in_windows, turn, own, write_to, subagent: bool, sighted, placing=None, again: int = 0) -> None:
    """Put one turn's counters on the tasks it goes to: each counter once, in whole-token shares.

    `sighted` holds, task by task, each charged line that named a version with its
    time, for `_each_once_as_last_named` to list once the whole reading is done.

    `placing` is where the turn goes BY THE RULE TABLE for each task it may go to,
    `{task number: (its own tokens' bucket, its cache write's bucket)}`, each bucket
    one of `PLACED`, `STUDY`, `REBUILT` or None: the same shares that go on `fresh`
    go on the task's `loop` (the three), `study`, and `rebuilt` (inside the loop and
    kept apart), so the loop is never more than the charge.

    `again` is how much of the turn's cache write is the session read again after an idle pause (`_Pauses`):
    shared as the write is, counted on each task's `paused`, and in no bucket.
    """
    model = _the_model_said(turn)
    for (to, kind), counters, side in ((own, {"input": turn["input"], "output": turn["output"],
                                              "cache_read": turn["read"]}, 0),
                                       (write_to, {"cache_write": turn["write"]}, 1)):
        for name, value in counters.items():
            paused = _shares(again if name == "cache_write" else 0, len(to))
            for n, share, left_out in zip(to, _shares(value, len(to)), paused):
                task = tasks[n]
                by_model = task["by_model"].setdefault(
                    model, {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0})
                by_model[name] += share
                which = "cache_read" if name == "cache_read" else "fresh"
                task[which] += share
                task[kind][which] += share
                if subagent:
                    task["subagents"][which] += share
                in_windows[which] += share
                if left_out:
                    task[PAUSED]["tokens"] += left_out
                    task[PAUSED]["pauses"] += 1
                    share -= left_out
                if which == "fresh" and placing is not None and n in placing:
                    bucket = placing[n][side]
                    if bucket in PLACED or bucket == REBUILT:
                        task["loop"] += share
                    if bucket == REBUILT:
                        task[REBUILT]["tokens"] += share
                    elif bucket == STUDY:
                        task[STUDY] += share
    if turn["version"]:
        # The tasks this line is charged to: where the line itself went, and, when it has a cache
        # write, where that write went. Kept with the line's own time, in the order the reading meets
        # them; what is listed is worked out once every line has been read.
        for n in (*own[0], *(write_to[0] if turn["write"] else ())):
            sighted[n].append((turn["at"], turn["version"]))


def _counted(total: dict, turn) -> None:
    """A turn's tokens added to a whole-session total."""
    total["fresh"] += turn["input"] + turn["output"] + turn["write"]
    total["cache_read"] += turn["read"]


def by_task(session_file, chains, open_until=None) -> dict:
    """The Controller's own usage per task, out of one Controller session, turn by turn. Never raises (POL-4).

    `chains` is the tasks whose windows fall in this session: each a list of
    `(run id, record)`, first attempt first. A task's window closes at its
    merge (else its abandonment) and opens where the founder's answers say
    (`_opened`): at the EARLIER of `--began` and the first turn that wrote the
    contract whole. A direct run (Q-17) is a task too, given as a chain of one:
    it has no contract to look for, and its window opens, by the same rule, at
    the EARLIER of its recorded `direct begin` and the turn that ran it, and
    closes at its `direct end`.

    Every assistant turn inside at least one window is charged once, whole,
    and nowhere else, so the sum over tasks is exactly the tokens of every turn
    inside any task's window (`in_windows`) and never more. A turn goes:

    - **exact**, to the one task whose run it names -- `routemark judge`,
      `verdict`, `merge`, `progress`, `wait`, `stop`, `attribute`, `abandon`
      or `direct end` with `--run` that task's run; the `routemark delegate`
      (or `direct begin`) that made one of its runs (the call that was RUNNING
      when the run's recorded start happened: it was given before the start and
      its result came back after it); or the turn that wrote the task's
      contract. A task only takes a turn its own window holds; a named task
      whose window does not hold the turn is as if it were not named.
    - **alone**, whole, to the one task whose window holds it, when it names none.
    - **shared**, in equal whole-token shares, between the tasks whose windows
      hold it, when it names none of them (or names more than one). That part
      is approximate, and each task that has one says so.

    **A turn's cache write goes where the turn BEFORE it went**, as `by_activity`
    charges it, and for the same reason: a cache write is the cost of taking in
    the previous turn's tool result, so the write in the turn after `routemark
    judge --run X` is the cost of reading X's judgement and is X's task's. It
    goes there only among the tasks whose windows hold THIS turn -- so no task
    is charged a token from outside its window -- and falls back to the turn's
    own placement when the turn before went to none of them. Input, output and
    cache reads go with the turn itself. A turn is therefore split once, by
    counter, and never counted twice.

    **Subagents are read** (the founder, 2026-10-01): each `agent-*.jsonl`
    beside the session (`_subagent_files`) is read the same way, and its turns
    placed by the same windows. A subagent turn names no run, so it is alone or
    shared; its cache write follows the turn before it in ITS OWN file. Per
    task, `subagents` says how much of the figure they are (it is inside
    `fresh` and `cache_read`, never added to them), and the session's figures
    take them in too. A file that cannot be read, or is a link, is counted in
    `subagent_files` and said.

    Per task: tokens by model (input, output, cache writes and, beside them,
    cache reads), `fresh` (input + output + cache writes, the Controller's
    figure since 2026-09-21) and `cache_read`, how much of each was exact,
    alone and a shared share and how much came from subagents, and the window
    with how it was found.

    **A Codex session is read turn by turn too** (ROU-191, track C of the loop
    round, 2026-10-21): `controller_usage.codex_turns` hands back its turns in
    the same shape, one per model answer, with Codex's tool names mapped by
    name (`controller_usage.CODEX_TOOLS`), and every rule above charges and
    places them as it does Claude Code's. Its subagents are the worker
    rollouts spawned from it (`controller_usage.codex_workers_of`), read the
    same way and placed by the parent's windows; a worker spawned before a
    task's window opened may be a Controller of its own and is not read for
    that task, which is said. A rollout whose turns cannot be told apart (a
    usage record with no turn id) is read over each task's whole window as
    before, the overlap in each, and says so.

    **The versions a task was done as** (CON-1 as the founder reworded it,
    2026-10-07): per task, `controller_versions` is the distinct versions named
    on the session lines charged to it, each once, in the order of the time each
    was LAST named, a subagent's lines by their own times
    (`_each_once_as_last_named`). Its last entry is therefore the version of the
    task's last charged line: the version the task ended as. A line is
    charged to the tasks the line itself went to and, when it has a cache
    write, to where that write went. An empty list when the task was read and
    no charged line named a version; None when no figure was read for the task
    at all. A Codex session names one version for the whole of itself
    (`controller_usage.codex_version`), so each task read from it lists that
    one, or nothing. A version is taken only when it is a short version and
    nothing else (`controller_usage.a_version`); it is a fact to show and is
    never compared (DISC-4).

    **An open chain takes a provisional end only as an argument** (the founder's 1 A of 2026-10-14, the
    figure kept at the close): `open_until`, a moment, closes the window of every chain given here that
    has not merged, been abandoned or ended, for the division of the turns it shares with the task
    closing at that moment. Nothing of such a chain is kept or shown, and its row says so. Not given, an
    open chain has no window, as before. It is never a field on a record.

    The session file is read only as a regular file, never through a link.
    """
    try:
        return _by_task(Path(session_file), list(chains), open_until)
    except Exception as error:  # noqa: BLE001 -- a figure is never a reason to stop work (POL-4)
        return {"reading": None, "tasks": [], "in_windows": None, "session": None,
                "subagent_files": None,
                "notes": [f"The session could not be read by task ({type(error).__name__}: "
                          f"{credentials.redact(str(error))})."]}


def _plain_start(first: dict) -> tuple[datetime | None, str, str]:
    """Where a whole-window reading opens a task: `--began` (a direct run's begin), else its start.

    Only for a Codex rollout whose turns cannot be told apart (`controller_usage.codex_turns` gave
    None); one whose turns are read opens its windows by `_opened`, as a Claude Code session does.
    """
    if "direct" in first:
        direct = first["direct"] if isinstance(first["direct"], dict) else {}
        began, named = _when(direct.get("began")), "its `direct begin`"
    else:
        task = first.get("task") if isinstance(first.get("task"), dict) else {}
        began, named = _when(task.get("began")), "--began"
    if began is not None:
        start, opened = began, "began"
    else:
        start, opened, named = _when(first.get("started")), "started", "the first attempt's start"
    return start, opened, (f"This Codex session's turns cannot be told apart (a usage record carries no turn "
                           f"id), so it is read over the whole window, which opens at {named}, as before.")


def _by_task(session_file: Path, chains: list, open_until=None) -> dict:
    tasks = [_a_task(chain if isinstance(chain, (list, tuple)) else []) for chain in chains]
    answer: dict[str, Any] = {"reading": None, "tasks": tasks, "in_windows": None, "session": None,
                              "subagent_files": None, "notes": []}
    until = _when(open_until) if isinstance(open_until, str) else open_until
    turns = _assistant_turns(session_file, plain_only=True)
    codex = (turns is None and _a_plain_file(session_file)
             and controller_usage.is_codex_session(session_file))
    if codex:
        # The one place a Codex session's turns reach this reading (ROU-191, track C): None when its
        # turns cannot be told apart, and the whole-window reading below stands for it.
        turns = controller_usage.codex_turns(session_file)
    if turns is None and not codex:
        answer["notes"].append("The session file could not be read (a link is not followed), or is not a "
                               "Claude Code or Codex session record, so no task's figure is given. Absent "
                               "is not zero.")
        for task in tasks:
            task["notes"].append("The Controller's session could not be read.")
        return answer

    windows: list[tuple[datetime, datetime] | None] = []
    wrote_the_contract: dict[int, set[int]] = {}  # turn number -> the tasks whose contract it wrote
    for n, (chain, task) in enumerate(zip(chains, tasks)):
        broken = _usable(chain)
        if broken:
            task["notes"].append(broken)
            windows.append(None)
            continue
        end = _end_of(chain[-1][1])
        provisional = end is None and until is not None
        if provisional:
            end = until
        naming = None
        if turns is None:
            start, opened, why = _plain_start(chain[0][1])
        else:
            start, opened, why, naming = _opened(chain, turns)
        task["window"] = {"from": start.isoformat() if start else None,
                          "to": end.isoformat() if end else None, "opened": opened, "why": why}
        if provisional and start is not None:
            task["notes"].append(
                f"This task has not closed: for the division of the turns it shares, its window is taken to "
                f"end at {end.isoformat()}, the moment another task of this session closed. Nothing of it "
                "is kept or shown.")
        if end is None or start is None:
            if start is None:
                said = "This task's window has no start, so nothing is charged to it."
            elif "direct" in chain[0][1]:
                said = "This direct run has not ended, so its window has no end and nothing is charged to it."
            else:
                said = ("This task has not merged or been abandoned, so its window has no end and nothing "
                        "is charged to it.")
            task["notes"].append(said)
            windows.append(None)
            continue
        windows.append((start, end))
        if naming is not None:
            wrote_the_contract.setdefault(naming, set()).add(n)

    if turns is None:
        return _by_task_whole_windows(session_file, tasks, windows, answer)

    answer["reading"] = "turns"
    for task, window in zip(tasks, windows):
        if window is not None:
            task["fresh"], task["cache_read"], task["controller_versions"] = 0, 0, []
            task["loop"], task["study"], task[REBUILT] = 0, 0, {"tokens": 0, "minutes": 0}
            task[PAUSED] = None if codex else {"tokens": 0, "pauses": 0}

    owner = {run_id: n for n, chain in enumerate(chains) if windows[n] is not None
             for run_id, _ in chain}
    made = _made_by(turns, chains, windows)
    sighted: list[list] = [[] for _ in tasks]  # per task: (when, version) of each charged line that named one
    in_windows = {"fresh": 0, "cache_read": 0}
    session = {"fresh": 0, "cache_read": 0}
    unplaced_in_time = 0
    # The rule table, per task (MEAS-7, 2026-10-21): the task's project, its first attempt's start and
    # each attempt's end, read off its records; placed over THESE turns, the ones this reading holds. A
    # cell's turn is placed by the command strings it hands its shell, read as shell commands
    # (`controller_usage.CODEX_TOOLS`, the founder's B of 2026-10-24), and nothing else in it (`CODEX_CELL`).
    table = _ATable(chains, windows)
    # How many cells, of this session and of the sessions read with it turn by turn, handed their shell a
    # command that could not be read as text: said in the session note when there were any (row 2 of the
    # ROU-194 sheet); each placed nothing and is in the remainder.
    unread = 0
    # Per task, the counter flags of the turns charged to it, as a Codex turn carries them
    # (`controller_usage.codex_turns`): said in the task's notes as `codex` says them of a window.
    resets, malformed = [0] * len(tasks), [0] * len(tasks)
    # A Claude Code session's subagents are the transcripts beside it.
    beside, folder_said = ([], None) if codex else _subagent_files(session_file)
    pauses = _Pauses([(_when(record.get("started")), _when(record.get("ended"))) for n, chain in enumerate(chains)
                      if not _usable(chain) for _, record in chain if "direct" not in record],
                     lambda: _when_each_worked(beside))
    before = None  # where the turn before this one went: (tasks, kind), or None
    previous = None  # the Controller's turn before this one that has a time, for the wait's minutes
    for number, turn in enumerate(turns):
        _counted(session, turn)
        unread += turn.get("unread") or 0
        again = pauses.tokens(turn)
        holders = _held_by(turn, windows)
        if turn["at"] is None:
            unplaced_in_time += 1
        if not holders:
            before = None
            table.passed(turn)
            previous = turn if turn["at"] is not None else previous
            continue
        named = {owner[run_id] for run_id in _runs_named(turn["tools"]) if run_id in owner}
        named |= made.get(number, set())
        named |= wrote_the_contract.get(number, set())
        named = sorted(named & set(holders))
        if named:
            own = (tuple(named), "exact" if len(named) == 1 else "shared")
        else:
            own = (tuple(holders), "alone" if len(holders) == 1 else "shared")
        _charge(tasks, in_windows, turn, own, _write_goes(before, holders, own), subagent=False,
                sighted=sighted, placing=table.placing(turn, holders, previous), again=again)
        _flagged(turn, own, resets, malformed)
        before = own
        previous = turn

    # A Codex session's subagents are the worker rollouts spawned from it, each with the moment it was
    # spawned (`_codex_workers`).
    files = _codex_workers(session_file) if codex else [(path, None) for path in beside]
    read_files = read_whole = not_read = left_out = 0
    worker_turns = []  # a Codex session's, where an attempt may have been started (`_starts_not_found`)
    for path, spawned in files:
        theirs = controller_usage.codex_turns(path) if codex else _assistant_turns(path, plain_only=True)
        if theirs is None:
            if codex and _a_plain_file(path) and controller_usage.is_codex_session(path):
                # A worker whose turns cannot be told apart is read as `codex_with_workers` reads a worker:
                # its whole-window difference over the tasks whose windows opened before it was spawned,
                # charged once, shared where there are two, and said; never dropped (row 2 of track C's fix
                # pass and row 2 of the joined one, 2026-10-21).
                read_whole += 1
                _a_worker_read_whole(path, spawned, tasks, windows, in_windows, session, sighted)
                continue
            not_read += 1
            continue
        read_files += 1
        if codex:
            worker_turns.append(theirs)
        before = None  # a subagent's cache write follows the turn before it in its OWN file
        table.another_file()
        for turn in theirs:
            _counted(session, turn)
            unread += turn.get("unread") or 0
            holders = _held_by(turn, windows)
            if codex:
                # A worker spawned after a task's window opened is that task's own work; one already being
                # written when the window opened may be a Controller of its own and is not read for it
                # (`controller_usage.codex_with_workers`, the founder's yes of 2026-10-08).
                placed = [n for n in holders if controller_usage._after(spawned, windows[n][0]) is True]
                left_out += len(holders) - len(placed)
                holders = placed
            if turn["at"] is None:
                unplaced_in_time += 1
            if not holders:
                before = None
                table.passed(turn)
                continue
            own = (tuple(holders), "alone" if len(holders) == 1 else "shared")
            _charge(tasks, in_windows, turn, own, _write_goes(before, holders, own), subagent=True,
                    sighted=sighted, placing=table.placing(turn, holders, None))
            _flagged(turn, own, resets, malformed)
            before = own

    for chain, task, window, sightings in zip(chains, tasks, windows, sighted):
        if window is not None:
            task["controller_versions"] = _each_once_as_last_named(sightings)
            task[REBUILT] = table.rebuilt(tasks.index(task), task[REBUILT])
            missing = _starts_not_found(chain, [turns, *worker_turns]) if codex else 0
            if missing:
                task["loop"] = task[REBUILT] = None
                task["notes"].append(START_NOT_FOUND.format(missing, len(chain)))
            _the_split_said(task)

    answer["in_windows"] = in_windows
    answer["session"] = session
    answer["subagent_files"] = {"read": read_files + read_whole, "not_read": not_read}
    answer["notes"].append(
        "The sum over tasks equals the Controller's usage inside task windows; "
        f"{session['fresh'] - in_windows['fresh']} fresh tokens of this session fell outside every window.")
    if codex:
        answer["notes"].append("This is a Codex session, read turn by turn. " + CODEX_ALONE + " " + CODEX_CELL
                               + (" " + CELLS_NOT_READ.format(unread) if unread else ""))
        if read_files:
            answer["notes"].append(
                f"{read_files} worker session(s) spawned from it were read: their turns inside a task's "
                "window, where the worker was spawned after that window opened, are in that task's figure, "
                "and each task says how much of it they are.")
        if read_whole:
            answer["notes"].append(
                f"{read_whole} worker session(s) spawned from it could not be read turn by turn (a usage "
                "record carries no turn id), so each was read over the whole window of the tasks that had "
                "opened when it was spawned, as before, and charged once, not placed: alone to one task, "
                "an equal share to each of more.")
        if not_read:
            answer["notes"].append(
                f"{not_read} worker session(s) spawned from it could not be read (not a rollout, or a link, "
                "which is not followed): what they spent is in no figure.")
        if left_out:
            answer["notes"].append(
                f"{left_out} worker turn(s) fell inside a task's window that had opened before the worker was "
                "spawned, or whose spawn time is not known, and are not in that task's figure: a session "
                "already being written when the window opened may be a Controller of its own.")
    else:
        if read_files:
            answer["notes"].append(
                f"{read_files} subagent file(s) beside the session were read: their turns inside a task's "
                "window are in that task's figure, and each task says how much of it they are.")
        if not_read:
            answer["notes"].append(
                f"{not_read} subagent file(s) beside the session could not be read, or are links, which are "
                "not followed: what they spent is in no figure.")
    if folder_said:
        answer["notes"].append(folder_said)
    if unplaced_in_time:
        answer["notes"].append(f"{unplaced_in_time} turn(s) carry no time, so no window holds them and "
                               "they are in no task's figure.")
    for task in tasks:
        if task["fresh"] is None:
            continue
        if task["shared"]["fresh"] or task["shared"]["cache_read"]:
            task["notes"].append(
                f"{task['shared']['fresh']} fresh tokens and {task['shared']['cache_read']} cache reads of "
                "this figure are an equal share of turns that named no run of this task and fell inside "
                "more than one task's window: that part is approximate.")
        if task["alone"]["fresh"] or task["alone"]["cache_read"]:
            task["notes"].append(
                f"{task['alone']['fresh']} fresh tokens and {task['alone']['cache_read']} cache reads are "
                "turns that named no run but only this task's window held, counted whole: anything else "
                "the Controller did in that session then is in them.")
        if task["subagents"]["fresh"] or task["subagents"]["cache_read"]:
            task["notes"].append(
                f"{task['subagents']['fresh']} fresh tokens and {task['subagents']['cache_read']} cache "
                f"reads of this figure are the Controller's {'worker sessions' if codex else 'subagents'}' "
                "turns: they are inside the figure, not beside it.")
        if codex:
            task["notes"].append(
                "Read turn by turn from a Codex session. Codex's cached input is taken out of its input, so "
                "the fresh figure leaves cache reads out, as every Controller's does. " + CODEX_ALONE)
            task["notes"].append(CODEX_CELL)
    for n, task in enumerate(tasks):
        # The counter flags of the turns charged to the task, as `codex` says them of a window.
        if resets[n]:
            task["notes"].append(controller_usage._plural(resets[n], "turn", "turns") + controller_usage.A_RESET_SAID)
        if malformed[n]:
            task["notes"].append(controller_usage._plural(malformed[n], "counter", "counters")
                                 + controller_usage.MALFORMED_SAID)
    return answer


def _when_each_worked(files) -> list[tuple[datetime | None, datetime | None]]:
    """When each subagent started and stopped, read off its transcript: its first turn, and its last turn or the
    last result that came back to that turn. The end is None where a call of the last turn has no result, and both
    are None where the transcript cannot be read (`_was_going`)."""
    spans: list[tuple[datetime | None, datetime | None]] = []
    for path in files:
        turns = _assistant_turns(path, plain_only=True)
        timed = [turn for turn in turns or [] if turn["at"] is not None]
        if timed:
            ends = [timed[-1]["at"], *timed[-1]["answered"]]
            spans.append((timed[0]["at"], None if None in ends else max(ends, key=_order)))
        elif turns is None:
            spans.append((None, None))
    return spans


class _ATable:
    """The rule table applied per task over the turns `_by_task` holds (MEAS-7, 2026-10-21).

    For each task with a window: its project root (the first attempt's `project`, else nothing is placed
    by a path), its first attempt's start (`first_started`; without it the two before-rows place
    nothing) and each attempt's end, for the cache write on the first turn back (`_Rebuilds`). A
    direct run has no attempt: its own start stands as the first, and its end closes the window.

    `placing(turn, holders, previous)` gives, per holding task, the bucket of the turn's own tokens
    and of its cache write: the write goes where the turn BEFORE it went for that task, by the same
    before-rule `by_activity` uses, unless this turn is the first after an attempt ended, when it is
    `REBUILT` whatever the turn before was doing. The before-rule carries across turns outside the
    task's window (`passed`), and starts again in each subagent file (`another_file`): a subagent's
    turns are placed by the same table, and never as a rebuild.
    """

    def __init__(self, chains, windows) -> None:
        self.roots: dict[int, Path | None] = {}
        self.firsts: dict[int, datetime | None] = {}
        self.rebuilds: dict[int, _Rebuilds] = {}
        self.home = str(state.home())
        for n, (chain, window) in enumerate(zip(chains, windows)):
            if window is None:
                continue
            first = chain[0][1]
            project = first.get("project")
            try:
                self.roots[n] = (Path(project).expanduser().resolve() if isinstance(project, str) and project
                                 else None)
            except (OSError, ValueError):
                self.roots[n] = None
            self.firsts[n] = _when(first.get("started"))
            ended = [] if "direct" in first else [_when(record.get("ended")) for _, record in chain]
            self.rebuilds[n] = _Rebuilds([at for at in ended if at is not None])
        self.before: dict[int, str | None] = {}

    def _doing(self, turn, n) -> str | None:
        return _placed_turn(turn, self.roots[n], self.home, self.firsts[n])

    def passed(self, turn) -> None:
        """A turn no window holds: what it was doing still explains the next turn's write, unless it
        has no time, when nothing is claimed about the turn after it."""
        for n in self.roots:
            self.before[n] = self._doing(turn, n) if turn["at"] is not None else None

    def another_file(self) -> None:
        self.before = {}

    def placing(self, turn, holders, previous) -> dict[int, tuple[str | None, str | None]]:
        placed: dict[int, tuple[str | None, str | None]] = {}
        for n in self.roots:
            doing = self._doing(turn, n)
            write = self.before.get(n)
            # The cache write on the first turn back is the task's only inside its window: a turn after the
            # close is nobody's, and the attempt's end it came after is left.
            if n in holders and previous is not None and self.rebuilds[n].first_after(turn, previous):
                write = REBUILT
            if n in holders:
                placed[n] = (doing, write)
            self.before[n] = doing
        return placed

    def rebuilt(self, n, charged: dict) -> dict | None:
        """The task's rebuild: the tokens `_charge` put on it, with the minutes of the waits met."""
        return self.rebuilds[n].said(charged["tokens"])


def _the_split_said(task: dict) -> None:
    """The remainder of a task's figure, and what the row says of the split (MEAS-7, 2026-10-21).

    `remainder` is `fresh` less `loop` and less the session read again after an idle pause, never negative: a reading that placed more than it charged is no
    split at all, `loop` and `remainder` both None, and the row says so. Otherwise the row says the
    remainder in one sentence, and the cache write on the first turn back where there was one.
    """
    fresh, loop, paused = task.get("fresh"), task.get("loop"), task.get(PAUSED) or {"tokens": 0, "pauses": 0}
    if not (_a_whole_number(fresh) and _a_whole_number(loop)):
        task["loop"] = task["remainder"] = None
        return
    if loop + paused["tokens"] > fresh:
        task["loop"] = task["remainder"] = None
        task["notes"].append(
            "The reading placed more than it charged to this task, so no part of its figure is said to be "
            "the delegation itself: the figure is the Controller's usage inside the window.")
        return
    task["remainder"] = fresh - loop - paused["tokens"]
    task["notes"].append(
        f"{loop} fresh tokens of this figure are the delegation itself, placed by when each turn happened and "
        f"what it did; the other {task['remainder']} are turns in the window that were not the delegation.")
    if paused["tokens"]:
        task["notes"].append(
            f"{paused['tokens']} fresh tokens of it are session re-read after a pause "
            f"({controller_usage._plural(paused['pauses'], 'pause', 'pauses')}), in neither of those two: no delegate "
            "was working when the Controller's cache ran out.")
    rebuilt = task.get(REBUILT)
    if isinstance(rebuilt, dict) and rebuilt.get("tokens"):
        task["notes"].append(
            f"{rebuilt['tokens']} of the delegation's tokens are the cache write on the Controller's first turn back "
            f"after each attempt ended, after {rebuilt['minutes']} minute(s) of waiting; a wait that outlives the "
            "session's cache shows here as the session's size.")
def _flagged(turn: dict, own, resets: list[int], malformed: list[int]) -> None:
    """Tally a charged turn's counter flags (a Codex turn's `reset` and `malformed`) on the tasks it went to."""
    for n in own[0]:
        resets[n] += 1 if turn.get("reset") else 0
        malformed[n] += turn.get("malformed") or 0


def _a_worker_read_whole(path: Path, spawned, tasks, windows, in_windows, session, sighted) -> None:
    """A Codex worker whose turns cannot be told apart, read over the whole window and charged ONCE.

    As `controller_usage.codex_with_workers` reads a worker: the whole-window difference
    (`controller_usage.codex`) over the union of the windows of the tasks whose window opened before the
    worker was spawned, charged once through `_charge` as the turn loop charges a turn -- alone to one
    task, an equal share to each of two or more, which makes their figures approximate -- not placed,
    with `codex`'s own notes; nothing in the window adds nothing. So `in_windows` counts it once and the
    session reconciles (row 2 of the joined fix pass, 2026-10-21: charged whole to each window, a worker
    under two was counted twice). The whole of it, read with no window, goes into the session's total.
    """
    whole = controller_usage.codex(path)
    session["fresh"] += sum(whole[name] for name in CHARGED)
    session["cache_read"] += whole["cache_read"]
    fell_in = [n for n, window in enumerate(windows)
               if window is not None and controller_usage._after(spawned, window[0]) is True]
    if not fell_in:
        return
    start = min(windows[n][0] for n in fell_in)
    end = max(windows[n][1] for n in fell_in)
    read = controller_usage.codex(path, start, end)
    if not any(read[name] for name in ("input", "output", "cache_read", "cache_write")):
        return
    turn = {"at": start, "own": read["input"] + read["output"], "write": read["cache_write"],
            "input": read["input"], "output": read["output"], "read": read["cache_read"],
            "model": None, "version": None}
    own = (tuple(fell_in), "alone" if len(fell_in) == 1 else "shared")
    _charge(tasks, in_windows, turn, own, own, subagent=True, sighted=sighted)
    fresh = sum(read[name] for name in CHARGED)
    shares = zip(fell_in, _shares(fresh, len(fell_in)), _shares(read["cache_read"], len(fell_in)))
    for n, fresh_share, read_share in shares:
        where = ("this task's whole window, as before, and counted here alone" if len(fell_in) == 1 else
                 f"the whole window of the {len(fell_in)} tasks whose windows had opened when it was spawned, "
                 "once, and counted here as an equal share, shared, which makes this figure approximate")
        tasks[n]["notes"].append(
            f"{fresh_share} fresh tokens and {read_share} cache reads of this figure are a worker session "
            "spawned from this session whose turns cannot be told apart (a usage record carries no turn id): "
            f"read over {where}, not placed.")
        tasks[n]["notes"] += [credentials.redact(str(note)) for note in read["notes"]]


def _codex_workers(session_file: Path) -> list[tuple[Path, datetime | None]]:
    """The worker rollouts spawned from this Codex session, oldest first, each with the moment it was spawned.

    The same lookup `_by_task_whole_windows` makes (`controller_usage.codex_workers_of`, under this user's
    Codex home); the moment is the worker's own `session_meta` time, None when it has none.
    """
    facts = controller_usage.codex_session_meta(session_file)
    if not facts or not facts["id"]:
        return []
    workers = controller_usage.codex_workers_of(facts["id"], Path.home())
    return sorted(((path, spawned["timestamp"]) for path, spawned in workers), key=lambda pair: str(pair[0]))


def _made_by(turns, chains, windows) -> dict[int, set[int]]:
    """Which turn's `routemark delegate` (or `direct begin`) made each run, as {turn number: {task numbers}}.

    Found by the run's recorded start and the command, never from words: the
    latest turn that ran `routemark delegate` (for a direct run, `routemark
    direct begin`) no later than the run's start (to the second it was recorded
    in) and whose result came back at or after that start -- the call was
    running when the run began. A call with no result in the file is taken as
    still running.
    """
    made: dict[int, set[int]] = {}
    for n, chain in enumerate(chains):
        if windows[n] is None:
            continue
        for _, record in chain:
            found = _the_making_turn(turns, record)
            if found is not None:
                made.setdefault(found, set()).add(n)
    return made


def _the_making_turn(turns, record) -> int | None:
    """The number of the turn whose `routemark delegate` (or `direct begin`) made this run, else None.

    The one rule `_made_by` and a direct run's window (`_opened`) both read: the
    latest turn that ran the command no later than the run's recorded start (to
    the second it was recorded in) whose result came back at or after that start.
    A Codex turn's own time is its usage record's, written a moment after its
    calls, so there each call's own time is read (`called`).
    """
    started = _when(record.get("started"))
    if started is None:
        return None
    making = _A_DIRECT_BEGIN if "direct" in record else _A_DELEGATE
    last = _to_the_end_of_its_second(started)
    found = None
    for number, turn in enumerate(turns):
        called = turn.get("called") or [turn["at"]] * len(turn["tools"])
        for (name, given), at, back in zip(turn["tools"], called, turn["answered"]):
            if name != "Bash" or not isinstance(given, dict) or _inside(at, None, last) is not True:
                continue
            if not any(making.search(command) for command in _commands([(name, given)])):
                continue
            if back is None or _inside(back, started, None) is True:
                found = number
    return found


# Said on a Codex task that is given no cost of delegating (ROU-223, the founder's "Yes, build both" of
# 2026-12-16): Routemark knows a command started each attempt, so one it did not find says the reading missed
# commands, and a low figure would be the wrong one to show.
START_NOT_FOUND = ("No cost of delegating is given for this task: the command that started {} of its {} attempt(s) "
                   "was not found in the Codex session read for it, so other commands may be missing too. The "
                   "figure is the Controller's usage inside the window.")


def _starts_not_found(chain, sessions) -> int:
    """How many of a task's attempts have no turn that ran the `routemark delegate` that made them
    (`_the_making_turn`), in the Codex session or a worker session spawned from it. Of a direct run, 0: it
    has no delegation to find."""
    return sum(1 for _, record in chain if "direct" not in record
               and all(_the_making_turn(turns, record) is None for turns in sessions))


# What a Codex Controller's figure holds and does not (the usability round, 2026-10-05, U8; the founder's yes
# of 2026-10-08, the worker rule): ONE Codex session file is read, with the worker sessions spawned from it
# after the task's window opened read in and said (`controller_usage.codex_with_workers`); a Codex session
# Routemark cannot tie to it that way is not read for it (Codex's probe of 2026-10-05: 130 reported, 900
# unseen in a session of its own). Said in the notes a Codex session's merged tasks and direct runs already
# carry. Not "in no figure": another Codex session that drove and merged a task of its own is read, for that
# task (the review of track E, 2026-10-05).
CODEX_ALONE = ("Only this Codex session, with the worker sessions spawned from it, is read for this figure: a "
               "Codex session Routemark cannot tie to it is not read for it, so its turns are not in it.")
# The same, said over the tasks read from Codex sessions: by `claude_usage`'s notes and by `report` beside the
# headline, one string for both (the console's CLAUDE_WHOLE_WINDOW and CODEX_EACH say it in these words).
CODEX_EACH = ("Only the Codex session each names, with the worker sessions spawned from it, is read: a Codex "
              "session Routemark cannot tie to one of them is in none of them.")
# Said of every Codex session read turn by turn, in the session note and each task's (row 1 of the ROU-194
# sheet, the founder's yes of 2026-10-24, `docs/reviews/cell-reading-2026-10-24/WORDS.md`): the Controller
# runs its commands inside a code cell, and the command string each cell hands its shell is read as a shell
# command (`controller_usage.CODEX_TOOLS`), nothing else in the cell; and the direction of its error. Reworded
# for ROU-223 (2026-12-16): through a stored function too, and both directions. A figure kept at the close
# before this reading keeps the sentence it was kept with (row 3).
CODEX_CELL = ("This Controller runs its commands inside a code cell. Routemark reads the command string each cell "
              "hands its shell, itself or through a function the session stored earlier, and nothing else in the "
              "cell, so a turn is placed by that command as a shell turn is. A command written inside a quoted "
              "block of that string, or in a part of the cell that did not run, is read as run: where that "
              "happens, the cost of delegating reads high. A command built from a variable is not read: where "
              "that happens, it reads low.")
# Said after it in the session note only, with the count, when a cell handed its shell a command string
# that could not be read as text (row 2 of the same sheet).
CELLS_NOT_READ = ("{} cell(s) handed their shell a command Routemark could not read as text (a string built from a "
                  "variable), and placed nothing.")


def _by_task_whole_windows(session_file: Path, tasks, windows, answer) -> dict:
    """A Codex Controller's tasks where the rollout's turns cannot be told apart (`controller_usage.codex_turns`
    gave None): each read over its whole window, as `_controller` reads it."""
    answer["reading"] = "whole window"
    answer["notes"].append(
        "This is a Codex session whose turns cannot be told apart (a usage record carries no turn id), so "
        "its turns are not split between tasks: each task is read over its whole window, as before, and "
        "tasks whose windows overlap each carry the overlap. No sum over tasks is given. " + CODEX_ALONE)
    # The worker sessions spawned from this one, looked up once and read into each figure by the one reader
    # every reading of a Codex session goes through (MEAS-7, the founder's yes of 2026-10-08).
    facts = controller_usage.codex_session_meta(session_file)
    workers = controller_usage.codex_workers_of(facts["id"], Path.home()) if facts and facts["id"] else []
    whole = controller_usage.codex_with_workers(session_file, workers=workers)
    answer["session"] = {"fresh": sum(whole[name] for name in CHARGED), "cache_read": whole["cache_read"]}
    # A Codex session names one version for the whole of itself, so every task read from it was done as that.
    version = controller_usage.codex_version(session_file)
    for task, window in zip(tasks, windows):
        task["by_model"] = None
        task["exact"] = task["alone"] = task["shared"] = task["subagents"] = None
        if window is None:
            continue
        read = controller_usage.codex_with_workers(session_file, window[0], window[1], workers=workers)
        task["fresh"] = sum(read[name] for name in CHARGED)
        task["cache_read"] = read["cache_read"]
        task["controller_versions"] = [version] if version else []
        task["notes"].append(
            "Read over the whole window: this Codex session's turns cannot be told apart, so they are not "
            "split, and anything else it did in the window, another task included, is counted here too. "
            "Codex's cached input "
            "is taken out of its input, so the fresh figure leaves cache reads out, as every Controller's does. "
            + CODEX_ALONE)
        task["notes"] += [credentials.redact(str(note)) for note in read["notes"]]
    return answer


# --- The figure kept at the close (MEAS-7, the founder's 1 A of 2026-10-14) ----------------------
#
# The task's own row, as `by_task` gives it, is worked out ONCE when the task's
# window closes -- at the merge, at `direct end` -- and kept on the last
# attempt's record under `cost.controller.figure`, with the version of
# Routemark that worked it out and when. The report, the summary and the
# console read the kept figure and read no session for a task that has one
# (`_claude_usage`); a task closed before this rule, or whose figure could not
# be kept, is worked out at report time from the session while it is still
# there, as before. An abandoned task is read with the others at a close, so a
# turn it shares is divided with it, and keeps no figure: his words.
#
# The same number at the close as at report time. At the close the session is
# read over every other task of it on the machine, matched by the ONE rule the
# report matches by (`_the_session_of`: the session the tip's cost carries,
# else the finder's, `_found_later`): the closed ones, AND every open chain the
# rule gives this session for, that chain's window taken to end at the moment
# of this close (`by_task`'s `open_until`); so a turn two tasks share is divided
# between them at each one's close, and the shares are the same when both have
# closed (the speed round's review, 2026-10-15: an open task the report would
# match by directory was not read at the close, and the turn they shared was
# kept whole on the one that closed). The chains go to `by_task` in ONE order
# both times, by their first attempt's id, so the odd token of an equal
# division falls to the same task.

# The keys of a task's row that the close keeps, as `by_task` gives them. The last is the rule on pauses'
# (2026-12-16): a figure kept before it has none and stays as it was. The four before it are the rule
# table's (MEAS-7, 2026-10-21): a figure kept before it has none of them and is still a figure
# (`kept_figure`); `_claude_usage` works such a task out again from its session while it is there.
FIGURE_KEYS = ("window", "by_model", "fresh", "cache_read", "exact", "alone", "shared", "subagents",
               "controller_versions", "notes", "loop", "remainder", "rebuilt", "study", "paused")
THE_LOOPS_KEYS = ("loop", "remainder", "rebuilt", "study")
# Said in a session's entry when it was not opened at report time, and read by `report` to count them.
EVERY_TASK_KEPT = "Not read: every task of this session has its figure kept on its record."
_NOT_KEPT = "It is worked out at report time from the session while it is still there."


def _a_whole_number(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _a_part(value) -> bool:
    """Whether `value` is one of a row's four parts (exact, alone, shared, subagents): None, or its two counts."""
    return value is None or (isinstance(value, dict) and set(value) == {"fresh", "cache_read"}
                             and all(_a_whole_number(count) for count in value.values()))


def kept_figure(account: dict) -> dict | None:
    """The figure a record keeps under `cost.controller.figure`, when it is exactly of the shape the close
    keeps; else None, and the task is worked out from the session as before.

    A record is data, and a figure on it is read as narrowly as anything printed from a record: numbers
    are whole numbers, strings are strings, a version is a short version and nothing else
    (`controller_usage.a_version`), the time is one records write. Anything else is not the figure.
    """
    cost = account.get("cost") if isinstance(account, dict) else None
    controller = cost.get("controller") if isinstance(cost, dict) else None
    figure = controller.get("figure") if isinstance(controller, dict) else None
    whole = set(FIGURE_KEYS) | {"routemark", "kept"}
    if not isinstance(figure, dict) or set(figure) not in (whole, whole - {PAUSED},
                                                           whole - {PAUSED} - set(THE_LOOPS_KEYS)):
        return None
    paused = figure.get(PAUSED)
    if paused is not None and not (isinstance(paused, dict) and set(paused) == {"tokens", "pauses"}
                                   and all(_a_whole_number(v) and v >= 0 for v in paused.values())):
        return None
    if not (_a_whole_number(figure["fresh"]) and _a_whole_number(figure["cache_read"])):
        return None
    if "loop" in figure:
        # The loop and the remainder go together: both counts, or both None (no split); study a count or
        # None; the rebuild None or its two counts.
        loop, remainder, rebuilt, study = (figure[key] for key in THE_LOOPS_KEYS)
        if not ((loop is None and remainder is None)
                or (_a_whole_number(loop) and _a_whole_number(remainder) and loop >= 0 and remainder >= 0)):
            return None
        if study is not None and not (_a_whole_number(study) and study >= 0):
            return None
        if rebuilt is not None and not (isinstance(rebuilt, dict) and set(rebuilt) == {"tokens", "minutes"}
                                        and all(_a_whole_number(v) and v >= 0 for v in rebuilt.values())):
            return None
    window = figure["window"]
    if not (isinstance(window, dict) and set(window) == {"from", "to", "opened", "why"}
            and all(value is None or isinstance(value, str) for value in window.values())):
        return None
    by_model = figure["by_model"]
    if by_model is not None:
        if not isinstance(by_model, dict):
            return None
        for model, counters in by_model.items():
            if not (isinstance(model, str) and isinstance(counters, dict) and set(counters) == set(COUNTERS)
                    and all(_a_whole_number(counters[name]) for name in COUNTERS)):
                return None
    if not all(_a_part(figure[part]) for part in ("exact", "alone", "shared", "subagents")):
        return None
    versions = figure["controller_versions"]
    if versions is not None and not (isinstance(versions, list)
                                     and all(controller_usage.a_version(said) is not None for said in versions)):
        return None
    if not (isinstance(figure["notes"], list) and all(isinstance(note, str) for note in figure["notes"])):
        return None
    if figure["routemark"] is not None and controller_usage.a_version(figure["routemark"]) is None:
        return None
    if not isinstance(figure["kept"], str) or _when(figure["kept"]) is None:
        return None
    return figure


def kept_said(figure: dict) -> str:
    """The sentence a kept figure's row carries: that it was kept, and by which version."""
    version = figure.get("routemark")
    return (f"Kept on the record at the close by Routemark {version}." if version
            else "Kept on the record at the close by Routemark, whose version was not recorded.")


def _others_of_the_session(session: str, own: set[str], until, records: dict | None = None) -> list:
    """Every other task of `session` on this machine, as `by_task` takes them: each chain and direct run the
    ONE rule (`_the_session_of`) gives this session for, closed or open, an open chain's window taken to end
    at `until`, the moment of this close. `own` is this task's run ids, read from memory by the caller;
    `records` every record on the machine, read by the caller where it already has them, else read here."""
    from . import report  # report reads this module; asked for here, where the cycle cannot close

    if records is None:
        records, _ = report._all_records()
    records = {run_id: account for run_id, account in records.items() if run_id not in own}
    delegation = {run_id: account for run_id, account in records.items() if "direct" not in account}
    chains = []
    for chain in report._chains(delegation):
        pairs = [(run_id, delegation[run_id]) for run_id in chain["chain"]
                 if isinstance(run_id, str) and run_id in delegation]
        if not pairs:
            continue
        item = {"kind": chain["status"], "pairs": pairs, "tip": chain["account"]}
        if _the_session_of(item, until=None if chain["status"] in ("merged", "abandoned") else until)[0] == session:
            chains.append(pairs)
    for run_id, account in records.items():
        if "direct" not in account:
            continue
        if account.get("ended"):
            if _the_controller(account)[0] == session:
                chains.append([(run_id, account)])
        elif _told_session(account) == session:
            chains.append([(run_id, account)])
    return chains


def figure_at_the_close(run_id: str, account: dict, to: str, session: str,
                        records: dict | None = None) -> tuple[dict | None, str | None]:
    """This task's own row at its close, to keep on its record, or None with why nothing is kept.

    Worked out by `by_task`, the one reading of a session by task, over this task and every other task of
    the session (`_others_of_the_session`), an open one's window closed at this moment: the same reading,
    the same shares, as the report makes. `records` is every record on the machine where the caller has
    read them already (`keep_figures_closed_before`); else they are read here. Never raises (POL-4): a figure
    is never a reason to undo work.
    """
    from . import skills

    try:
        path, why = _a_session_to_read(session)
        if path is None:
            return None, f"No figure was kept on this record: {why}. {_NOT_KEPT}"
        chain, _ = _chain(run_id, account)
        until = _to_the_end_of_its_second(_when(to))
        ordered = sorted([chain, *_others_of_the_session(session, {run_id for run_id, _ in chain}, until, records)],
                         key=lambda pairs: pairs[0][0])
        position = next(n for n, pairs in enumerate(ordered) if pairs is chain)
        read = by_task(path, ordered, open_until=until)
        row = read["tasks"][position]
        if row.get("fresh") is None:
            said = " ".join(str(note) for note in (row.get("notes") or read.get("notes") or []))
            return None, credentials.redact(f"No figure was kept on this record: {said} {_NOT_KEPT}")
        figure = {key: row.get(key) for key in FIGURE_KEYS}
        figure.update({"routemark": skills.installed_version(), "kept": _now()})
        return credentials.redact_all(figure), None
    except Exception as error:  # noqa: BLE001 -- the merge has landed; nothing here may unmake it
        return None, (f"No figure was kept on this record ({type(error).__name__}: "
                      f"{credentials.redact(str(error))}). {_NOT_KEPT}")


# --- The Controller's own usage per merged task, over a whole state home (MEAS-7) ---------------
#
# `claude_usage` is what `report`, the summary and the console read: every
# merged task and every ended direct run, grouped by the Controller session
# their records name. A task whose record carries the figure kept at its close
# (`kept_figure`) is read off its record; a session is opened only for a task
# without one, and then read once by `by_task` with every task that recorded
# it, kept ones too, so the overlap rule sees them all. The headline is the
# mean per merged task; the baseline beside it is the same over the
# Controller's own direct work on this machine (the founder, 2026-10-01). What a
# session spent outside every window, and the sessions themselves, are read
# from the sessions still on the machine, and the answer says over which. A
# figure that cannot be read is absent and says why; it is never zero and
# never estimated, and nothing here is money.


def _the_controller(account: dict) -> tuple[str | None, str | None]:
    """The session path and the Controller's name a record's cost carries, each only when it is text."""
    cost = account.get("cost")
    controller = cost.get("controller") if isinstance(cost, dict) else None
    if not isinstance(controller, dict):
        return None, None
    session, name = controller.get("session"), controller.get("name")
    return (session if isinstance(session, str) and session.strip() else None,
            name if isinstance(name, str) and name.strip() else None)


def _the_session_of(item: dict, until=None) -> tuple[str | None, str | None, str | None]:
    """The ONE rule for which session a task's records name, read at a close and at report time alike:
    the session its tip's cost carries (`_the_controller`), else, for a merged task, the one finder's
    (`_found_later`); an OPEN chain is matched the same way given `until`, the moment of the close its
    window is taken to end at. (The session, the Controller's name, the sentence `_found_later` hands
    back, or None where nothing was found.)"""
    session, name = _the_controller(item["tip"])
    if session is not None:
        return session, name, None
    if item["kind"] == "merged" or until is not None:
        found, found_name, said = _found_later(item, until)
        return found, found_name or name, said
    return None, name, None


def _found_later(item: dict, until=None) -> tuple[str | None, str | None, str | None]:
    """A merged task's session when its records carry none, with how it was found, or why it was not.

    `until` closes the window of an OPEN chain, at another task's close (`_the_session_of`), where a
    merged task's closes at its merge. Nothing for a task delegated by hand, whose first attempt carries neither
    `--began` nor `--estimate`: the rule the merge keeps (`_delegated_by_hand`,
    through `account_of`) holds at report time too, by the same discriminator,
    since nothing on such a run says a Controller drove it (the review of the
    round of 2026-10-09: the MacBook pilot's 31,885 tokens from an unrelated
    session, charged here when the merge had refused to). Then the session its
    first attempt recorded at the moment of delegation (`controller_session`,
    a fact beside `controller`, OBS-7), which is read with
    `_a_session_to_read`'s checks like any path on a record, unless the merge
    read more than one session spent inside the task's window and charged
    none: its record then names the Controller and no session (`_controller`'s
    `ambiguous` branch, by keys), and that stands over the one recorded at
    delegation, said. The same keys are left where the session was told and
    the merge did not read it, a Claude Code session kept for a folder above
    the project: that reason is then the one said, asked of the one place
    that refuses it (`_the_file_told`). Else the one finder (`_who_drove`: by
    directory, then by time) over the task's window, the window a merge reads:
    `--began` or the first attempt's start, to the merge. The third thing handed back is the
    sentence the row says: how the session was matched, or why none is read;
    None when nothing was found and today's note stands.
    """
    first = item["pairs"][0][1] if item["pairs"] else item["tip"]
    told = first.get("controller") if isinstance(first.get("controller"), str) else None
    task = first.get("task") if isinstance(first.get("task"), dict) else {}
    if not task.get("began") and task.get("estimate_tokens") is None:
        return None, None, ("no --began mark and no --estimate were given, so nothing on this run says a "
                            "Controller drove it, and no session is looked for at report time, as none was at "
                            "the merge")
    recorded = first.get("controller_session")
    if isinstance(recorded, str) and recorded.strip():
        at_the_merge, named_at_the_merge = _the_controller(item["tip"])
        if at_the_merge is None and named_at_the_merge is not None:
            # The one told session a merge does not read, a Claude Code session kept for a folder
            # above the project, leaves the same keys: asked of the one place that refuses it, the
            # row says that reason, in those words, and not that more than one session spent.
            _, kept_above = _the_file_told(Path(str(first.get("project") or ".")), _told_session(first), told)
            if kept_above is not None:
                return None, named_at_the_merge, kept_above.rstrip(".")
            return None, named_at_the_merge, (
                "the merge read more than one session spent inside this task's window and charged none (its "
                "record names the Controller and no session), and that stands over the session recorded at "
                "delegation (controller_session)")
        return recorded, told, ("No session was recorded on this task at the merge: the one its first attempt "
                                "recorded at the moment of delegation (controller_session) is read.")
    project = first.get("project")
    if not isinstance(project, str) or not project:
        return None, None, None
    start = _when(task.get("began")) or _when(first.get("started"))
    merge = item["tip"].get("merge") if isinstance(item["tip"].get("merge"), dict) else {}
    end_at = until if until is not None else _to_the_end_of_its_second(_when(merge.get("at")))
    if start is None or end_at is None:
        return None, None, None
    try:
        chosen = _who_drove(Path(project), start, end_at, told)
    except Exception:  # noqa: BLE001 -- a figure is never a reason to stop work (POL-4)
        return None, None, None
    if chosen is None:
        return None, None, None
    if "ambiguous" in chosen:
        return None, chosen.get("name"), chosen["ambiguous"].rstrip(".")
    found = "No session was recorded on this task at the merge: one was found at report time"
    if chosen.get("by_time"):
        return credentials.redact(str(chosen["where"])), chosen["name"], (
            found + ". " + _matched_by_time_said(project, chosen["by_time"]))
    return credentials.redact(str(chosen["where"])), chosen["name"], (
        f"{found}, recorded against {credentials.redact(str(chosen['against']))}, the project's directory or "
        "a folder containing it.")


def _a_session_to_read(text: str) -> tuple[Path | None, str | None]:
    """The session file a record names, checked before it is opened, or why it is not opened.

    A record is data, and a path on it is too. Only a file under this user's
    `~/.claude/projects` or Codex's home is opened (where Claude Code and Codex
    keep their sessions), checked first as written and again with every folder
    link on the way resolved; only a regular file, never a link to one. Codex's
    home is `CODEX_HOME` when it is set, else `~/.codex`: the rule the recorder
    finds Codex's sessions by (`controller_usage._codex_home`), so the reading
    opens a session where the recorder found it.
    """
    path = Path(text)
    if not path.is_absolute():
        return None, "the session path its record carries is not a whole path"
    home = Path.home()
    roots = tuple(root for root in (home / ".claude" / "projects", controller_usage._codex_home(home))
                  if root.is_absolute())
    as_written = Path(os.path.normpath(path))
    if not any(as_written.is_relative_to(root) for root in roots):
        return None, ("the session path its record carries is not under this machine's ~/.claude/projects "
                      "or Codex's home (CODEX_HOME, else ~/.codex), where a Controller keeps its sessions, "
                      "so it is not opened")
    try:
        mode = os.lstat(as_written).st_mode
    except FileNotFoundError:
        return None, "the session file its record names is not on this machine"
    except (OSError, ValueError):
        return None, "the session file its record names could not be looked at"
    if stat.S_ISLNK(mode):
        return None, "the session file its record names is a link, which is not followed"
    if not stat.S_ISREG(mode):
        return None, "the session path its record carries is not a regular file"
    try:
        folder = Path(os.path.realpath(as_written.parent))
        inside = any(folder.is_relative_to(Path(os.path.realpath(root))) for root in roots)
    except (OSError, ValueError):
        inside = False
    if not inside:
        return None, ("the session path its record carries leads, through a link, outside ~/.claude/projects "
                      "and Codex's home, so it is not opened")
    return folder / as_written.name, None


def _mean(total: int, count: int) -> int | None:
    """A mean in whole tokens, a half rounded up. None over nothing."""
    return (total + count // 2) // count if count else None


def by_model_over(rows: list[dict]) -> dict:
    """The fresh tokens and cache reads by model, summed over the rows that carry a breakdown by model."""
    by_model: dict = {}
    for row in rows:
        if not isinstance(row.get("by_model"), dict):
            continue
        for model, counters in row["by_model"].items():
            held = by_model.setdefault(model, {"fresh": 0, "cache_read": 0})
            held["fresh"] += sum(counters.get(name, 0) for name in CHARGED)
            held["cache_read"] += counters.get("cache_read", 0)
    return by_model


def _summary(rows: list[dict]) -> dict:
    """The per-task means over the rows that have a figure, how many have none, and the totals by model.

    And the loop's means (MEAS-7, 2026-10-21), which LEAD, over the counted rows that have one (his A of
    2026-10-29; until then only where every counted row had one): `loop_per_task`, `remainder_per_task` and
    `rebuilt_per_task` are None where no counted row has one, and `without_loop` says how many counted rows
    have none and are left out of those three (a figure kept before the rule whose session is gone, a Codex
    task until its turns are read); `kept_before_the_rule` how many of those are the first kind;
    `rebuilt_tasks` on how many counted rows a first turn back carried a cache write. `paused_per_task` and
    `paused_tasks` are the same two for the session read again after an idle pause, which is in neither mean.
    """
    counted = [row for row in rows if row.get("fresh") is not None]
    by_model: dict | None = None
    if counted and all(isinstance(row.get("by_model"), dict) for row in counted):
        by_model = by_model_over(counted)
    with_loop = [row for row in counted if _a_whole_number(row.get("loop"))]
    any_loop = bool(with_loop)
    rebuilt = [row["rebuilt"]["tokens"] if isinstance(row.get("rebuilt"), dict) else 0 for row in with_loop]
    paused = [row[PAUSED]["tokens"] if isinstance(row.get(PAUSED), dict) else 0 for row in with_loop]
    return {"fresh_per_task": _mean(sum(row["fresh"] for row in counted), len(counted)),
            "cache_read_per_task": _mean(sum(row["cache_read"] or 0 for row in counted), len(counted)),
            "tasks": len(counted), "absent": len(rows) - len(counted), "by_model": by_model,
            "loop_per_task": _mean(sum(row["loop"] for row in with_loop), len(with_loop)) if any_loop else None,
            "remainder_per_task": (_mean(sum(row.get("remainder") or 0 for row in with_loop), len(with_loop))
                                   if any_loop else None),
            "rebuilt_per_task": _mean(sum(rebuilt), len(with_loop)) if any_loop else None,
            "rebuilt_tasks": sum(1 for tokens in rebuilt if tokens),
            "paused_per_task": _mean(sum(paused), len(with_loop)) if any_loop else None,
            "paused_tasks": sum(1 for tokens in paused if tokens),
            "without_loop": len(counted) - len(with_loop),
            "kept_before_the_rule": sum(1 for row in counted if row.get("loop") is None
                                        and KEPT_BEFORE_THE_RULE in (row.get("notes") or []))}


# Said on a task's row whose figure was kept before the rule table and whose session is gone: what was kept
# is the Controller's usage inside the window, not its cost of delegating (MEAS-7, 2026-10-21).
KEPT_BEFORE_THE_RULE = ("This figure was kept before the rule that counts the delegation itself, and its session "
                        "is gone: what was kept is the Controller's usage inside the task's window, and no part of "
                        "it is said to be the delegation.")
# Said where such a figure's session is still there, and the task was worked out again from it.
WORKED_OUT_AGAIN = ("This task's figure was kept before the rule that counts the delegation itself, and was worked "
                    "out again from its session, which is still there.")


# Whose own usage a figure is, named by the Controller it was read from (MEAS-7, the founder,
# 2026-10-01, the walks, A): the name a person says for each Controller this module can read.
# A name not in it is said as "your Controller's", never guessed at.
WHO = {"claude-code": "Claude", "codex": "Codex"}


def _who(row: dict) -> str | None:
    """The name a person says for the Controller a row was read from, or None when it is not one of ours."""
    name = row.get("controller")
    return WHO.get(name) if isinstance(name, str) else None


def whose(rows: list[dict]) -> str:
    """"Claude's" when every row's Controller was Claude Code, "Codex's" when Codex, else "your Controllers'".

    "your Controller's" when the rows name one Controller this module does not
    know, or none, or there are no rows: nothing is guessed.
    """
    said = {_who(row) for row in rows}
    if len(said) == 1 and None not in said:
        return f"{said.pop()}'s"
    names = {row.get("controller") if isinstance(row.get("controller"), str) else None for row in rows}
    return "your Controllers'" if len(names) > 1 else "your Controller's"


def headline_of(rows: list[dict]) -> dict:
    """The headline over merged-task rows: the means, whose usage it is, and the split by Controller (MEAS-7).

    `by_controller` is None when the caption names one Controller of ours, and
    otherwise the split: each recorded Controller name's own means over its
    counted rows, with the name a person says for it (`who`, None when it is
    not one of ours), or {} when no counted row names a Controller. A row whose
    record names no Controller is in no part of the split.
    """
    counted = [row for row in rows if row.get("fresh") is not None]
    said = whose(counted)
    split: dict | None = None
    if said.startswith("your") and counted:
        split = {}
        for name in sorted({row["controller"] for row in counted if isinstance(row.get("controller"), str)}):
            theirs = [row for row in counted if row.get("controller") == name]
            part = _summary(theirs)
            split[name] = {"who": WHO.get(name), "tasks": part["tasks"], "fresh_per_task": part["fresh_per_task"],
                           "cache_read_per_task": part["cache_read_per_task"],
                           "loop_per_task": part["loop_per_task"], "without_loop": part["without_loop"]}
    return {**_summary(rows), "whose": said, "by_controller": split, "approximate": any(
        row.get("fresh") is not None and (not isinstance(row.get("shared"), dict) or row["shared"].get("fresh")
                                          or row["shared"].get("cache_read")) for row in rows)}


def baseline_of(direct: list[dict]) -> dict:
    """The baseline over ended direct-run rows: the means, the latest end, the subagents' part, and its
    own sentences (MEAS-7).

    The one place it is worked out, as `headline_of` is for the headline: `claude_usage` asks it over
    every ended direct run on the machine, and the summary for an organisation asks it again over that
    organisation's direct runs alone (TEAM-1, "every total counted again").
    """
    counted_direct = [row for row in direct if row.get("fresh") is not None]
    with_subagents = [row["subagents"] for row in counted_direct if isinstance(row.get("subagents"), dict)]
    ended = [row["ended_at"] for row in counted_direct if _when(row.get("ended_at")) is not None]
    baseline_notes = []
    if not direct:
        baseline_notes.append("No direct run on this machine has ended, so there is no baseline: it is only "
                              "ever measured, never typed (Q-17).")
    elif not counted_direct:
        baseline_notes.append("No ended direct run has a figure, so there is no baseline.")
    # A direct run read from a Codex session is read over its whole window (`shared` None): the worker sessions
    # spawned from it are read in (2026-10-08); a Codex session Routemark cannot tie to it is not, whatever
    # MEAS-7 says of the baseline, and the note says so (U8, 2026-10-05).
    from_codex = sum(1 for row in counted_direct if not isinstance(row.get("shared"), dict))
    if from_codex:
        baseline_notes.append(f"{from_codex} of the direct run(s) in it were read from a Codex session, with the "
                              "worker sessions spawned from it: a Codex session Routemark cannot tie to it is in "
                              "none of them, and no other subagents are counted in for them.")
    return {**_summary(direct),
            "latest": max(ended, key=lambda at: _order(_when(at))) if ended else None,
            "subagents": {"fresh": sum(part["fresh"] for part in with_subagents),
                          "cache_read": sum(part["cache_read"] for part in with_subagents)}
            if with_subagents else None,
            "notes": baseline_notes}


def _newest_first(rows: list[dict], key: str) -> list[dict]:
    return sorted(rows, key=lambda row: (_when(row.get(key)) is None, -_order(_when(row.get(key)))))


def claude_usage(records: dict[str, dict]) -> dict:
    """The Controller's own usage per merged task, named by the Controller it was read from, and the
    baseline beside it, over a state home (MEAS-7).

    `records` is `{run id: record}` for every readable record on the machine
    (`report._all_records`, never narrowed: `report._for_the_project` narrows the
    tasks afterwards, and the baseline stays the machine's). Merged chains and ended
    direct runs are grouped by the Controller session their records name (the
    last attempt's `cost.controller.session`), and each session is read once by
    `by_task` with every chain and direct run that recorded it -- abandoned ones
    too, so a turn they share is divided with them, though they have no figure.
    Their part of the usage inside task windows is said in the session's notes,
    so the tasks shown plus that part make the session's `in_windows`. A
    session not read turn by turn (Codex), or never opened (gone, a link,
    outside the Controller's homes), gives `subagent_files` as None.

    Every row of `tasks` and `direct` carries `controller_versions`, the
    versions the Controller did that task as, read off the same session lines
    as its figure (`by_task`): a list, each version once, the one the task
    ended as last; empty when no line named one, and None when the task has no
    figure. It is part of the row the close keeps on the record (`FIGURE_KEYS`).

    **A task that kept its figure at the close is read off its record** (MEAS-7,
    his 1 A of 2026-10-14): its row is the kept one (`kept_figure`, checked
    key by key), its notes say so and by which version, and no session is read
    for it. A session every task of which is kept is not opened: its entry says
    so (`EVERY_TASK_KEPT`), with its totals None, absent not 0. A session with a
    task that kept none is read once over every task that recorded it, kept
    ones too, so the shares come out as at the close; the kept rows stand. The
    sessions' totals and what fell outside every window are therefore read
    from the sessions still on the machine, and `notes` says over how many.

    Every string in the answer goes through `credentials.redact`. Never raises (POL-4).
    """
    try:
        return credentials.redact_all(_claude_usage(records))
    except Exception as error:  # noqa: BLE001 -- a figure is never a reason to stop work (POL-4)
        nothing = _summary([])
        return {"reading": None, "headline": headline_of([]),
                "baseline": {**nothing, "latest": None, "subagents": None, "notes": []},
                "tasks": [], "direct": [], "sessions": [],
                "notes": [credentials.redact(f"Your Controller's own cost of delegating could not be read "
                                             f"({type(error).__name__}: {error}).")]}


def _claude_usage(records) -> dict:
    from . import report  # report reads this module; asked for here, where the cycle cannot close

    records = {run_id: account for run_id, account in (records or {}).items()
               if isinstance(run_id, str) and isinstance(account, dict)}
    delegation = {run_id: account for run_id, account in records.items() if "direct" not in account}
    items: list[dict] = []
    for chain in report._chains(delegation):
        if chain["status"] not in ("merged", "abandoned"):
            continue
        ids = [run_id for run_id in chain["chain"] if isinstance(run_id, str)]
        pairs = [(run_id, delegation[run_id]) for run_id in ids if run_id in delegation]
        tip = chain["account"]
        merge = tip.get("merge") if isinstance(tip.get("merge"), dict) else {}
        items.append({"kind": chain["status"], "pairs": pairs, "tip": tip, "run": ids[0] if ids else chain["tip"],
                      "runs_count": len(ids), "missing": len(ids) - len(pairs), "at_key": "merged_at",
                      "at": merge.get("at")})
    for run_id, account in records.items():
        if "direct" in account and account.get("ended"):
            items.append({"kind": "direct", "pairs": [(run_id, account)], "tip": account, "run": run_id,
                          "runs_count": 1, "missing": 0, "at_key": "ended_at", "at": account.get("ended")})

    by_session: dict[str, list[dict]] = {}
    absent_why: dict[str, int] = {}
    for item in items:
        item["result"], item["why"] = None, "the session holds no figure for it (its own notes say why)"
        item["found"] = None
        # The ONE rule, the close's too (`_the_session_of`; the founder's words, 2026-10-08): a merged task
        # whose record carries no session is matched by the one finder, and the row says how it was matched.
        item["session"], item["controller"], said = _the_session_of(item)
        if item["session"] is not None:
            item["found"] = said
        elif said is not None:
            item["why"] = said
        if item["session"] is None:
            if item["why"] == "the session holds no figure for it (its own notes say why)":
                item["why"] = "its records carry no Controller session"
        else:
            by_session.setdefault(item["session"], []).append(item)

    sessions = []
    not_opened = 0
    for text, group in by_session.items():
        # The order the close reads them in (`figure_at_the_close`): by the first attempt's id, so
        # the odd token of an equal division falls to the same task at both times.
        group = sorted(group, key=lambda item: item["run"])
        name = next((item["controller"] for item in group if item["controller"]), None)
        entry = {"session": text, "controller": name, "reading": None, "tasks": 0,
                 # None until the session is read turn by turn: one never opened (gone, a link, outside
                 # the Controller's homes, or every task of it kept) or read over whole windows (Codex)
                 # has no count, not 0.
                 "session_total": None, "in_windows": None, "subagent_files": None, "notes": []}
        sessions.append(entry)
        entry["tasks"] = sum(1 for item in group if item["kind"] != "abandoned")
        for item in group:
            item["kept"] = kept_figure(item["tip"]) if item["kind"] != "abandoned" else None
            item["again"] = False
            if item["kept"] is not None and "loop" not in item["kept"]:
                # Kept before the rule table (MEAS-7, 2026-10-21): worked out again from its session while
                # the session is still there; where it is gone, the kept row stands with no loop and says
                # that what was kept is the Controller's usage inside the window.
                if _a_session_to_read(text)[0] is not None:
                    item["kept"], item["again"] = None, True
                else:
                    item["kept"] = {**item["kept"], **{key: None for key in THE_LOOPS_KEYS},
                                    "notes": [*item["kept"]["notes"], KEPT_BEFORE_THE_RULE]}
            if item["kept"] is not None:
                # The row the close kept (MEAS-7, his 1 A of 2026-10-14): this task's figure, read off its
                # record, and no session read for it.
                item["result"] = {**_a_task(item["pairs"]), **{key: item["kept"].get(key) for key in FIGURE_KEYS},
                                  "notes": [*item["kept"]["notes"], kept_said(item["kept"])]}
        abandoned = [item for item in group if item["kind"] == "abandoned"]
        if all(item["kept"] is not None for item in group if item["kind"] != "abandoned"):
            not_opened += 1
            entry["notes"].append(EVERY_TASK_KEPT)
            if abandoned:
                entry["notes"].append(
                    f"{len(abandoned)} abandoned task(s) recorded this session too: an abandoned task has no "
                    "figure, and a turn they shared was divided with them when each kept figure was worked out.")
            continue
        path, why = _a_session_to_read(text)
        if path is None:
            entry["notes"].append(f"Not read: {why}.")
            for item in group:
                if item["kept"] is None:
                    item["why"] = why
            continue
        read = by_task(path, [item["pairs"] for item in group])
        for item, task in zip(group, read["tasks"]):
            if item["kept"] is None:
                item["result"] = task
                if item["again"]:
                    task["notes"] = [*task["notes"], WORKED_OUT_AGAIN]
        files = read.get("subagent_files")
        entry.update({"reading": read["reading"], "session_total": read["session"],
                      "in_windows": read["in_windows"],
                      # None where the session was not read turn by turn (a Codex session): absent, not 0.
                      "subagent_files": files.get("read", 0) if isinstance(files, dict) else None,
                      "notes": list(read["notes"])})
        if abandoned:
            said = (f"{len(abandoned)} abandoned task(s) recorded this session too: their windows were read so "
                    "that a turn they share is divided with them, and an abandoned task has no figure.")
            if read["in_windows"] is not None:
                theirs = [item["result"] for item in abandoned
                          if item["result"] is not None and item["result"].get("fresh") is not None]
                said += (f" Their part of the usage inside task windows, "
                         f"{sum(task['fresh'] for task in theirs)} fresh tokens and "
                         f"{sum(task['cache_read'] for task in theirs)} cache reads, is shown in no figure: "
                         "the tasks shown plus that part make the usage inside task windows.")
            entry["notes"].append(said)

    rows: dict[str, list[dict]] = {"merged": [], "direct": []}
    for item in items:
        if item["kind"] == "abandoned":
            continue
        row = dict(item["result"]) if item["result"] is not None else _a_task(item["pairs"])
        row["notes"] = list(row.get("notes") or [])
        if item["found"]:
            row["notes"].append(item["found"])
        if item["result"] is None:
            row["notes"].append(f"No figure: {item['why']}. Absent is not zero.")
        if item["missing"]:
            row["notes"].append(f"{item['missing']} of this task's attempts' records could not be read, so "
                                "its window is read from the ones that could.")
        first = item["pairs"][0][1] if item["pairs"] else item["tip"]
        row.update({"run": item["run"], "project": first.get("project") if isinstance(first.get("project"), str)
                    else None, item["at_key"]: item["at"] if isinstance(item["at"], str) else None,
                    "controller": item["controller"],
                    # `who` names a task's figure on its own line and its run page; nothing reads it
                    # on a direct run, whose figure is only ever the baseline (the sweep of 2026-10-01).
                    **({"who": WHO.get(item["controller"] or "")} if item["kind"] == "merged" else {}),
                    "session": item["session"], "runs_count": item["runs_count"]})
        rows["merged" if item["kind"] == "merged" else "direct"].append(row)
        if row.get("fresh") is None:
            absent_why[item["why"]] = absent_why.get(item["why"], 0) + 1

    merged = _newest_first(rows["merged"], "merged_at")
    direct = _newest_first(rows["direct"], "ended_at")
    whole_window = [row for row in merged if row.get("fresh") is not None and row.get("shared") is None]
    headline = headline_of(merged)
    baseline = baseline_of(direct)

    readings = [entry["reading"] for entry in sessions if entry["reading"]]
    # A kept row says how its session was read when it was kept: turn by turn (its parts are counts) or
    # over its whole window (a Codex session's, its parts None).
    readings += ["turns" if isinstance(item["kept"].get("shared"), dict) else "whole window"
                 for item in items if item.get("kept") is not None]
    reading = None if not readings else ("whole window" if all(r == "whole window" for r in readings)
                                         else "turns")
    notes = []
    if not merged:
        notes.append("No task has merged, so there is no figure per merged task.")
    if not_opened:
        notes.append(f"{not_opened} session(s) were not opened: every task of them has its figure kept on its "
                     "record, and the kept figure is what is shown. The sessions' own totals are read from the "
                     f"{len(sessions) - not_opened} session(s) that were opened.")
    for why, count in sorted(absent_why.items()):
        notes.append(f"{count} task(s) have no figure: {why}. Absent is not zero.")
    if whole_window:
        notes.append(f"{len(whole_window)} merged task(s) were read from a Codex session over their whole "
                     "windows: tasks that overlapped each carry the overlap, so the figure is approximate. "
                     + CODEX_EACH)
    return {"reading": reading, "headline": headline, "baseline": baseline, "tasks": merged,
            "direct": direct, "sessions": sessions, "notes": notes}


# --- 4. what the user is shown (MEAS-6, ROU-68) -----------------------------


def tokens_moved_to_delegate(cost) -> int | None:
    """Tokens moved to the delegate's plan: what the delegate spent (`delegate_tokens`) on a task that MERGED.

    The one economics figure a user is shown (the founder, 2026-09-22, ROU-68;
    renamed to what it is on 2026-09-25, F24).
    Nothing is taken off it. None where there is nothing to show: no cost, a
    cost that could not be worked out, work the Controller did itself, an
    attempt that was abandoned (nothing of it was kept, so nothing was saved),
    or a delegate that reported neither counter -- and an absent figure is
    never a zero.
    """
    if not isinstance(cost, dict) or "absent" in cost:
        return None
    if _NOTHING_MERGED in (cost.get("notes") or []):
        return None
    delegate = cost.get("delegate")
    if not isinstance(delegate, dict):
        return None
    return delegate_tokens(delegate.get("usage"))


def controller_estimate(cost) -> int | None:
    """The Controller's own estimate of doing the task itself, as `--estimate` recorded it, or None (F24).

    Read off the cost the merge or the abandonment wrote (`estimate_tokens`),
    which `account_of` took from the first attempt's marks. Nothing is worked
    out: it is handed back in `--json` and the console's documents as the
    Controller's word, never set against anything, and since the founder's 6b A
    of 2026-10-07 it is said in no printed line and on no page. None for work
    the Controller did itself, and
    where no estimate was given -- and an absent estimate is never a zero.
    """
    if not isinstance(cost, dict) or "absent" in cost or cost.get("delegate") is None:
        return None
    estimate = cost.get("estimate_tokens")
    if isinstance(estimate, bool) or not isinstance(estimate, int):
        return None
    return estimate


def moved_said(moved) -> str:
    """"Tokens moved to the delegate's plan: N", the one sentence's head wherever it is said (F24).

    The merge line and `report`'s plain lines say it. Until 0.1.0b23 a bracket
    put the Controller's own estimate beside it; the founder took it out (6b A,
    2026-10-07; 2 A, 2026-10-08): the figure is a plain fact set against nothing,
    and the estimate stays on the record and in every `--json`.
    """
    return f"Tokens moved to the delegate's plan: {moved}"


def handed_back(cost: dict | None) -> dict:
    """What a command hands back about a job's economics, in place of its whole `cost` (ROU-68).

    `merge --json` prints this, and `merge` and `abandon` say it in plain
    lines (`said`). The record keeps the whole cost; this holds the delegate's
    side and, of the Controller's, its own estimate alone (F24): no counters,
    no stored saving, no split, no window. `notes` are the ones about the delegate's own
    figure -- an attempt that reported nothing, an earlier attempt that could
    not be read, an abandonment -- which qualify what IS shown.
    """
    facts: dict[str, Any] = {"tokens_moved_to_delegate": None, "controller_estimate": None,
                             "delegate_usage": None,
                             "attempts": None, "reported": None, "notes": [], "approximate": None}
    if not cost:
        return facts
    if "absent" in cost:
        facts["notes"] = [f"What this cost could not be worked out: {cost['absent']}."]
        return facts
    part = cost["delegate"]
    if part is None:
        facts["notes"] = ["You did this work yourself, so no delegate spent anything and no tokens "
                          "moved to a delegate's plan. What it cost you is recorded on the run; `routemark report` "
                          "and the console show it as the baseline, your own usage on work done directly, "
                          "read from your session at report time and set against nothing."]
        return facts
    facts.update(delegate_usage=part["usage"], attempts=part["attempts"], reported=part["reported"],
                 notes=list(part["notes"]) + [note for note in cost["notes"]
                                              if note not in _ABOUT_THE_CONTROLLER])
    facts["tokens_moved_to_delegate"] = tokens_moved_to_delegate(cost)
    if facts["tokens_moved_to_delegate"] is not None:
        facts["controller_estimate"] = controller_estimate(cost)
        facts["approximate"] = MOVED_IS_APPROXIMATE
    return facts


def said(cost: dict | None) -> list[str]:
    """What it saved, in the few plain lines a person wants to read (MEAS-6, ROU-68)."""
    return said_of(handed_back(cost))


def said_of(facts: dict) -> list[str]:
    """`handed_back`'s facts in plain lines. Tokens, never money, and nothing of the Controller's.

    The one figure is tokens moved to the delegate's plan, set against nothing
    (the Controller's estimate is on the record and not said: the founder,
    2026-10-07, 6b A), and the sentence that says why it is approximate comes
    after it, once. An abandoned attempt says
    what the delegate used on it and that nothing was saved.
    """
    notes = list(facts["notes"])
    if facts["attempts"] is None:
        return notes
    over = f"over {facts['attempts']} attempt(s), {facts['reported']} of which reported usage"
    if _NOTHING_MERGED in notes:
        return [f"The delegate used {delegate_said(facts['delegate_usage'])}, {over}."] + notes
    moved = facts["tokens_moved_to_delegate"]
    if moved is None:
        head = ("Tokens moved to the delegate's plan: none can be given, because the delegate reported "
                f"no input or output tokens, {over}")
    else:
        head = (f"{moved_said(moved)} -- the tokens the delegate spent, "
                f"{headline_words(facts['delegate_usage'])}, {over}")
    return ([head + beside_said(facts["delegate_usage"]) + "."] + notes
            + ([facts["approximate"]] if facts["approximate"] else []))


def direct_handed_back(account: dict) -> dict:
    """What `direct end` hands back: the run, its times, and whether its cost was recorded (ROU-68).

    The worker IS the Controller, so every figure on its cost is the
    Controller's own and none of it is handed back. What honestly remains is
    that the run ended, when, and whether what it cost is on the record.
    """
    cost = account.get("cost")
    written = account.get("_cost_write_held")
    kept = {name: value for name, value in account.items() if name not in ("cost", "_cost_write_held")}
    if written is None:
        # No record of the write's own outcome (an already-ended run read back,
        # or a caller other than `end`): fall back to whether a figure is on
        # the in-memory account at all.
        kept["cost_recorded"] = isinstance(cost, dict) and "absent" not in cost
    else:
        kept["cost_recorded"] = bool(written) and isinstance(cost, dict) and "absent" not in cost
    return kept


# The delegate's headline, on the same principle as the Controller's (the
# founder, 2026-09-21). The harness of the MacBook pilot reported 403,200 cache
# reads against 144,375 of input and output, so a figure that counts the cache
# is mostly re-reading. A `reasoning` counter, where a harness reports one, is
# in the figure only when the harness's OWN arithmetic shows it was counted
# apart from output (`_reasoning_apart`): Kimi, through one harness, reported a
# `total` of exactly input + output + reasoning + cache, and leaving it out read
# the saving about 5% low (round 1's dogfood). Where the total shows it inside
# output it would be counted twice, and where there is no total to read, it is
# not added and that is said. Never assumed per harness or per provider.
DELEGATE_HEADLINE = ("input", "output")
# A harness's own `total`, on the MacBook pilot (2026-09-21), was seen to
# INCLUDE the cache reads already shown beside the headline: input 44,673 +
# output 279 + cache read 53,760 == its reported total of 98,712. Shown the
# way `reasoning` is, it would read as one more thing on top of the counters
# it is already the sum of. It stays on the record exactly as the harness
# reported it; it is left out of what is said, here alone.
_NOT_A_COUNTER = ("steps", "cost", "total")


def _reasoning_apart(usage) -> bool | None:
    """Whether the harness counted `reasoning` APART from `output`, read off its own counts.

    True when its `total` is input + output + reasoning + cache read + cache
    write: the reasoning is not in the output, and belongs in the figure. False
    when the total is the same sum without it (it is inside the output), and
    when there is no reasoning to place. None when the counts cannot say: no
    total, or a total that is neither sum -- two steps summed, one counting it
    each way, is one. A sum of steps is exact for either answer, because each
    step's arithmetic adds: all apart sums to apart, all inside to inside.
    """
    if not isinstance(usage, dict):
        return False
    reasoning = usage.get("reasoning")
    if not _a_number(reasoning) or reasoning == 0:
        return False
    total = usage.get("total")
    cache = usage.get("cache") if isinstance(usage.get("cache"), dict) else {}
    counted = [usage.get("input"), usage.get("output"), cache.get("read", 0), cache.get("write", 0)]
    if not _a_number(total) or not all(_a_number(value) for value in counted):
        return None
    if total == sum(counted) + reasoning:
        return True
    if total == sum(counted):
        return False
    return None


def delegate_tokens(usage) -> int | None:
    """What the delegate spent fresh: the counters named in `DELEGATE_HEADLINE`, summed, and reasoning apart.

    None when the harness reported neither of them -- an absent figure, never a
    zero. A harness that names its counters differently reports none of these,
    and everything it did report is shown beside instead of being guessed at.
    Its `reasoning` is added only where its own total shows it was counted
    apart from output (`_reasoning_apart`).
    """
    if not isinstance(usage, dict):
        return None
    counted = [usage[name] for name in DELEGATE_HEADLINE
               if name in usage and _a_number(usage[name])]
    if not counted:
        return None
    return sum(counted) + (usage["reasoning"] if _reasoning_apart(usage) else 0)


def headline_words(usage) -> str:
    """What the delegate's figure is made of, in words: "input and output", or with reasoning."""
    return "input, output and reasoning" if _reasoning_apart(usage) else "input and output"


def delegate_beside(usage, inside: str = "") -> list[tuple[str, int]]:
    """Everything else the harness counted, in its own words: beside the headline, never in it.

    A nested counter is named by its nest (`cache: {read: 5}` reads "cache
    read"). The harness's own `cost` is left out, as it is everywhere else
    (MEAS-7), and so is its count of `steps`, which is not a count of tokens.
    `reasoning` is left out when it is in the figure (`_reasoning_apart`).
    """
    if not isinstance(usage, dict):
        return []
    beside: list[tuple[str, int]] = []
    for name, value in sorted(usage.items()):
        if not inside and (name in DELEGATE_HEADLINE or name in _NOT_A_COUNTER):
            continue
        if not inside and name == "reasoning" and _reasoning_apart(usage):
            continue
        if isinstance(value, dict):
            beside += delegate_beside(value, inside=f"{inside}{name} ")
        elif _a_number(value):
            beside.append((f"{inside}{name}", value))
    return beside


def _beside_words(usage) -> str:
    """What sits beside the figure, and, where the counts could not place reasoning, that they could not."""
    counted = ", ".join(f"{value} {name}" for name, value in delegate_beside(usage))
    if _reasoning_apart(usage) is None:
        counted += (" (the harness's own counts could not tell whether its reasoning is inside its "
                    "output, so it is not in the figure)")
    return counted


def beside_said(usage) -> str:
    """What sits beside the delegate's figure, as `; beside that, not in it, ...`, or nothing."""
    if not delegate_beside(usage):
        return ""
    return "; beside that, not in it, " + _beside_words(usage)


def delegate_said(usage) -> str:
    """The delegate's figure and, after it, what sits beside it. One phrase, no full stop."""
    total = delegate_tokens(usage)
    head = "no tokens it reported" if total is None else f"{total} tokens ({headline_words(usage)})"
    if not delegate_beside(usage):
        return head
    return f"{head}, and beside that, not in it, {_beside_words(usage)}"
