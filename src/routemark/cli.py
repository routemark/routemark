"""Routemark lets the Controller, the model in charge (Claude Code or Codex), hand a task to a cheaper
delegate harness working in a private copy, then judges the result and merges exactly the tree that was
judged. Every command that starts or finishes a step prints the next one, filled in."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import shlex
import sys
from pathlib import Path

from . import discover, project, state
from .errors import Held, Problem, Refusal


def _saying(args: argparse.Namespace):
    """Where a command says what it is doing, and why it leaves at once.

    With `--json`, stdout carries one JSON document and nothing else, so
    everything said as the work goes along goes to stderr.

    `flush` is the point. A command that runs for a long time -- a delegation
    is one, and the Controller starts it in the background and reads what it
    prints -- has to let each line LEAVE the process when it is said. Python
    holds back what is printed to a pipe until the buffer fills or the process
    ends, so without this the run id said before the harness is launched would
    reach the caller only when the run was over (charter principle 3).
    """
    where = sys.stderr if getattr(args, "json", False) else sys.stdout
    return lambda message: print(message, file=where, flush=True)


def _home(args: argparse.Namespace) -> int:
    directory = state.home()
    if args.json:
        print(json.dumps({"home": str(directory)}))
        return 0
    print(directory)
    if not state.is_ours(directory):
        print(
            "This directory holds something that is not Routemark's state, so Routemark will not use it.\n"
            "Set ROUTEMARK_HOME to an empty or new directory."
        )
    return 0


def _worked(project_root: Path | None) -> dict:
    """The track record `report` computes (DISC-2, DECIDE-3): advice, in alphabetical order, never ranked.

    `discover` reads the same structure `routemark report` does and computes nothing of its own.
    """
    from . import report

    return report.report(project_root)["track_record"]


def _controller_on(project_root: Path) -> list[dict]:
    """The Controller's own usage per merged task for each delegate on the project (DECIDE-1), as `report`
    works it out beside the track record (`report.controller_by_delegate`): `discover` computes none of it,
    and it is in no structure `routemark report --json`, the console or the summary prints."""
    from . import report

    return report.controller_by_delegate(project_root)


# DELEG-4, FIX-4: `--effort`, said the same way on `delegate` and `try`.
_EFFORT = ("the harness's own word for the model's effort or thinking level, passed as you spell it; "
           "left out, nothing is passed")

# The track record's counted columns as `discover` prints them (ROU-88), each a count off the record as it is.
_COUNTED = (("tasks", "tasks"), ("merged", "merged"), ("abandoned", "abandoned"), ("set_aside", "set aside"),
            ("attempts", "attempts"), ("failed", "failed"), ("sent_back", "sent back"))
_RECORD_HEADING = ("Track record: advice for the next choice of harness, provider and model; the user decides, "
                   "and nothing here permits or refuses a run.")
_RECORD_COLUMNS = ("  tokens moved: tokens moved to the delegate's plan, over the merged tasks that give that figure. "
                   "A dash is no figure on record.\n"
                   "  set aside: stopped, asked and not continued, or never ran: nothing about the model; "
                   "not counted in tasks.\n"
                   "  sent back: attempts whose own review said fail; not counted in failed.")


def _record_rows(record: dict, controller: list[dict] | None = None) -> list[str]:
    """One section's rows as a table that scans (ROU-88), and under it what qualifies which rows, said once.

    Every figure is the record's own, the ones `report._track_record_line` says in a sentence: the
    counts in aligned columns, the token figure with its digits grouped, the model bare with
    the provider in a column of its own, and what a count cannot carry (whose the failures and the work
    sent back were, what the tokens rest on, what is in flight) under the table, one line for each row
    that has something to say: a clause after the row ran it to 210 characters and it wrapped at 154 (the
    founder's look, 2026-10-03). Every name is off a record, so each goes through the remover (SAFE-4).
    The Controller's estimate is on the record and in no line here (MEAS-6: never shown beside a figure;
    his 2 A, 2026-10-08).

    `controller` is given for the project's section alone: `report.controller_by_delegate`, the Controller's
    own usage per merged task for each delegate on the project (DECIDE-1; the founder's "Okay for now" of
    2026-10-19), said beside that row's counts when it rests on enough tasks, and the row named under "Too
    few to compare" when it does not, as the other facts are.
    """
    from . import report
    from .progress import _as_data

    under = record["too_few_under"]
    headings = ["harness", "provider", "model", "effort", *(said for _, said in _COUNTED), "tokens moved"]
    table, beside, too_few, anecdotes = [], [], [], []
    usage = {(row["harness"], row["provider"], row["model"], row["effort"]): row for row in controller or []}
    for row in record["by_delegate"]:
        names = [_as_data(str(row[fact]), None) for fact in ("harness", "provider", "model")]
        # DELEG-4: the level is the fourth name, a cell that is blank where the task was given none.
        level = "" if row.get("effort") is None else _as_data(str(row["effort"]), None)
        if level:
            names.append(level)
        moved = row["tokens_moved_to_delegate"]
        moved_over = row["tokens_moved_to_delegate_tasks"]
        cells = [*names[:3], level, *(str(row[fact]) for fact, _ in _COUNTED), "-" if moved is None else f"{moved:,}"]
        after = []
        for count, said in (("failed", "failed"), ("sent_back", "sent back")):
            if row[count]:
                after.append(f"{said}: " + ", ".join(f"{report._WHOSE_SAID[whose]} {row[f'{count}_by'][whose]}"
                                                     for whose in report.WHOSE if row[f"{count}_by"][whose]))
        if moved is not None and moved_over < row["merged"]:
            after.append(f"tokens moved over {moved_over} of {row['merged']} merged")
        if row["in_flight"]:
            after.append(f"{row['in_flight']} in flight, not counted")
        theirs = usage.get((row["harness"], row["provider"], row["model"], row.get("effort")))
        kept_over = theirs["tasks"] if theirs is not None else 0
        if controller is not None and kept_over >= under:
            whose = theirs["whose"][:1].upper() + theirs["whose"][1:]
            days = ("" if theirs["first"] is None
                    else f" on {theirs['first']}" if theirs["first"] == theirs["last"]
                    else f" from {theirs['first']} to {theirs['last']}")
            # The same figure `report` leads with, by the same name (MEAS-7, 2026-10-21): the delegation itself.
            if theirs["loop_per_task"] is not None:
                without = theirs.get("without_loop") or 0
                resting = (f"resting on {kept_over} merged tasks{days}" if not without else
                           f"resting on {kept_over - without} of {kept_over} merged tasks{days}, {without} with no "
                           "reading of the delegation itself")
                after.append(f"{whose} own cost of delegating: {theirs['loop_per_task']:,} fresh tokens (input, "
                             f"output and cache writes) per merged task, {resting}")
            else:
                after.append(f"{whose} own cost of delegating: no figure, {theirs['without_loop']} of {kept_over} "
                             "merged tasks with a figure have no reading of the delegation itself; their usage "
                             f"inside the window is {theirs['fresh_per_task']:,} fresh tokens per merged task, "
                             f"resting on {kept_over} merged tasks{days}")
        table.append(cells)
        if after:
            beside.append(f"    {' '.join(names)}: " + "; ".join(after))
        resting = [what for what, n in (("tasks", row["tasks"]), ("attempts", row["attempts"]),
                                        ("tokens moved", moved_over if moved is not None else under),
                                        ("the Controller's own cost of delegating",
                                         under if controller is None else kept_over))
                   if n < under]
        if resting:
            too_few.append(f"    {' '.join(names)} ({', '.join(resting)})")
        # The rule `report._track_record_line` says "One is an anecdote" by.
        if row["tasks"] == 1 or (not row["tasks"] and row["attempts"] == 1):
            anecdotes.append(f"    {' '.join(names)}")
    widths = [max(len(text) for text in column) for column in zip(headings, *table)]

    def _line(cells: list[str]) -> str:
        aligned = [cell.ljust(width) if n < 4 else cell.rjust(width)
                   for n, (cell, width) in enumerate(zip(cells, widths))]
        return "  " + "  ".join(aligned)

    lines = [_line(headings)] + [_line(cells) for cells in table]
    if beside:
        lines += ["  Beside the counts:", *beside]
    # Each qualifier the way "Beside the counts:" is, a heading and one line for each row it names (ROU-88's
    # last line, the founder, 2026-10-03): run on as one line, several rows wrapped in a real window. A row's
    # names and its clause fit under the table's heading line, whose columns are already as wide as the names.
    if too_few:
        lines += [f"  Too few to compare (resting on fewer than {under}):", *too_few]
    if anecdotes:
        lines += ["  One is an anecdote, not a record:", *anecdotes]
    return lines


def _to_the_minute(at) -> str:
    """A recorded time said to the minute in UTC (ROU-88), or as recorded when it is not a time with a zone."""
    from datetime import datetime, timezone

    try:
        when = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except ValueError:
        return str(at)
    if when.tzinfo is None:
        return str(at)
    return when.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


_NO_HARNESS = ("No delegate harness was found on this machine. Setting one up is the next step: "
               "the routemark-setup skill says how. If Routemark's skills are not linked into the "
               "Controller yet, run `routemark skills install` first.")


def _the_teams_lines(project_root: Path, record: dict) -> list[str]:
    """`discover --project`'s section for the organisation the project's own file names, where this machine is
    connected to it (the intelligence round, 2026-10-17): the briefing read live within its bound and kept,
    else the copy kept on this machine, its first line saying which, said as text after the machine's own
    record (the follow-up round, 2026-10-18: the same read `delegate` makes). Nothing goes into `--json` and
    nothing stops: a project that names no organisation, or one not connected, gets nothing, and one with no
    briefing gets one line saying so. `record` is this project's own track record, as printed above it.
    """
    from . import organisations, project, skills

    try:
        named = project.org_and_name({"project": str(project_root.resolve())})
        if named.org is None or organisations.connection(named.org) is None:
            return []
        rows = record["by_delegate"]
        kinds = {kind["kind"] for row in rows for kind in row["by_kind"] if isinstance(kind.get("kind"), str)}
        # A task marked with no kind is counted in its row and in none of the row's kinds (`report`), so a row
        # that counts more than its kinds do holds one: a fact of its own, which no word of a kind stands for.
        counted = ("tasks", "set_aside", "in_flight")
        unkinded = any(sum(row[name] for name in counted)
                       > sum(kind[name] for kind in row["by_kind"] for name in counted) for row in rows)
        # `discover` only plans, so it waits longer than `delegate` (the founder's yes of 2026-10-19), and its
        # first line names the bound it waited.
        bound = organisations.PLANNING_BOUND
        answer = organisations.within_the_bound(named.org, bound)
        if isinstance(answer, dict):
            document, how = answer, organisations.LIVE
        else:
            document = organisations.briefing(named.org)
            how = answer  # NEWER_FORMAT, TIMED_OUT, NO_ANSWER or NOT_ASKED: the first line says which
        return organisations.discover_said(named.org, document, kinds, named.name or project_root.resolve().name,
                                           skills.org_skill_is_installed(named.org), how=how, unkinded=unkinded,
                                           bound=bound)
    except Exception:  # noqa: BLE001 -- a team fact is never a reason for `discover` to fail
        return []


def _not_in_the_image(project_root: Path, harnesses: list[dict]) -> set[str]:
    """The harnesses whose command an image project's image does not hold (the founder's K2 of 2026-11-10: "A, stop
    and say"; `discover` marks them). Each is asked by the name it is started by inside (its executable's), all in
    ONE throwaway container from the image (`image.holds`). Where the project is not an image project, or the runtime
    or the image does not answer, nothing is marked: `discover` never fails for this."""
    from . import image

    try:
        chosen = project.load(project_root)
        named = image.the_image_named(chosen) if chosen.containment == "image" else None
        runtime = image.runtime() if named is not None else None
        if runtime is None or runtime.get("version") is None:
            return set()
        identity = image.present(runtime["command"], named["reference"])
        by_name = {Path(harness["executable"]).name: harness["name"] for harness in harnesses
                   if isinstance(harness.get("executable"), str) and harness["executable"]}
        held = image.holds(runtime["command"], identity, by_name) if identity else None
        return {by_name[name] for name, there in (held or {}).items() if not there}
    except Exception:  # noqa: BLE001 -- what the image holds is never a reason for `discover` to fail
        return set()


def _the_second_facts(project_root: Path) -> dict[str, str]:
    """For each harness, the version that ran here, in the words said beside the installed one on its line
    (DISC-4 as the founder reworded it on 2026-12-09): the one the last merged task on the project ran with, or,
    on an image project, the one in the project's image as the last run there read it, and on an image project
    only that (`report.versions_ran`). A harness with no second fact is not named, and its line is as before.
    Each is a number read by `summary._a_version` and is said as it was read: never compared. An image project is
    read the way `_not_in_the_image` reads one, and nothing here makes `discover` fail."""
    from . import report

    try:
        ran = report.versions_ran(project_root)
        try:
            imaged = project.load(project_root).containment == "image"
        except Exception:  # noqa: BLE001 -- a file that cannot be read is not an image project here
            imaged = False
        if imaged:
            return {said["harness"]: f"in this project's image {said['in_image']}, as the last run here read it"
                    for said in ran if said["in_image"] is not None}
        return {said["harness"]: f"the last merged task on this project ran {said['last_merged']}"
                for said in ran if said["last_merged"] is not None}
    except Exception:  # noqa: BLE001 -- what ran here is never a reason for `discover` to fail
        return {}


def _the_picks_record(default: dict, record: dict) -> str:
    """The pick's own row of the project's track record, said with the counts it rests on (the table's own
    columns, `_COUNTED`, in its order), or that it has none
    there (DECIDE-3 as the founder reworded it on 2026-12-09). Its row is the one with its harness, provider,
    model and level (none where none was given), looked for whichever place the pick comes from: a pick that comes
    from the machine can have a row here too (its only attempt on this project did no work, say). Only the
    project's own record is read; the machine's record is never put in its place. It changes nothing about which
    combination is taken. A count of one is said as "1 task" and "1 attempt" (the founder's B2 on the round's
    words sheet, 2026-12-09); the table above keeps its column names."""
    one = {"tasks": "task", "attempts": "attempt"}
    level = default.get("effort")
    level = level.strip() or None if isinstance(level, str) else None
    rows = [row for row in record.get("by_delegate", [])
            if (row.get("harness"), row.get("provider"), row.get("model"), row.get("effort"))
            == (default.get("harness"), default.get("provider"), default.get("model"), level)]
    if len(rows) != 1:
        return "It has no record of its own on this project yet."
    (row,) = rows
    return ("Its own record on this project: "
            + ", ".join(f"{row[name]} {one.get(name, said) if row[name] == 1 else said}"
                        for name, said in _COUNTED) + ".")


def _discover(args: argparse.Namespace) -> int:
    found = discover.report()
    if args.json:
        print(json.dumps(found))
        return 0
    # Read off files in the state home, so each is said as data (SAFE-4): a
    # name is text somebody typed, and a control character in it would print.
    from .progress import _as_data

    # A harness's list is its own, and says nothing about whether a model works (the founder,
    # 2026-09-20): shown only for the one provider asked for, never judged. `--models` prints that
    # list and nothing else (ROU-88): the list a user asked for is never under a screenful of record.
    if args.models:
        if not found["harnesses"]:
            print(_NO_HARNESS)
        name = _as_data(args.models, None)
        for harness in found["harnesses"]:
            # Each name the way `--model` takes it (the sweep, item 1): the provider is said once,
            # in the heading, so a line below it copies into `try` and `delegate` as it stands.
            listed = [model.split("/", 1)[1] for model in harness["models"]
                      if "/" in model and model.split("/", 1)[0] == args.models]
            if not discover._list_read(harness):
                # Its harness line is not printed here, so what it said about its list is.
                print(f"{harness['name']}'s list of models could not be read, so nothing is said here about "
                      f"the provider {name}:\n  {harness['problem']}")
                continue
            if not listed:
                print(f"{harness['name']}'s own list names no model for the provider {name}. `routemark discover` "
                      "lists the providers it names.")
                continue
            first = (f"routemark try --harness {shlex.quote(_as_data(harness['name'], None))} "
                     f"--provider {shlex.quote(name)} --model {shlex.quote(_as_data(listed[0], None))}")
            print(f"{harness['name']}'s own list names {len(listed)} model(s) for the provider {name}, "
                  "each written the way --model takes it:\n  "
                  + "\n  ".join(_as_data(model, None) for model in listed)
                  + "\nA list is not a judgement: `routemark try` settles whether a name works."
                  + f" For the first one: `{first}`.")
        return 0

    # The machine first (ROU-88, reversing the paperwork round's record-first order): what is on
    # this machine is the question `discover` answers before any other.
    providers: list[str] = []
    # A harness whose adapter cannot say what it must reach from inside a sandbox runs on open projects
    # only, and that is said where a Controller chooses (ROU-181), not first at a stop.
    from . import harnesses as adapters

    def _open_only(name: str, executable: str) -> bool:
        # By the adapter's ANSWER, not by whether it has the function (the Pi round, track M): a harness
        # whose adapter asks and gets nothing (an older Prime whose help lists no `prompt`) runs open only.
        adapter = next((a for a in adapters.adapters() if a.NAME == name), None)
        asks = getattr(adapter, "inside_a_sandbox", None) if adapter is not None else None
        return asks is None or asks(executable) is None

    open_only = {harness["name"] for harness in found["harnesses"]
                 if _open_only(harness["name"], harness["executable"])}
    outside = _not_in_the_image(Path(args.project), found["harnesses"]) if args.project else set()
    # DISC-4: on a project, the version that ran there, beside the installed one; plain `discover` says none.
    ran_here = _the_second_facts(Path(args.project)) if args.project else {}
    for harness in found["harnesses"]:
        # What a harness printed about itself is said as data, through the remover (SAFE-4).
        logins = ", ".join(_as_data(name, None) for name in harness["logins"]) or "none reported"
        beside = f" ({ran_here[harness['name']]})" if harness["name"] in ran_here else ""
        print(f"{harness['name']} {harness['version'] or '(no answer)'}{beside} at {harness['executable']}: "
              f"logins: {logins}" + ("; open projects only" if harness["name"] in open_only else "")
              + ("; not in this project's image" if harness["name"] in outside else ""))
        if "problem" in harness:
            print(f"  {_as_data(harness['problem'], None)}")
        providers += [model.split("/", 1)[0] for model in harness["models"] if "/" in model]
    providers = list(dict.fromkeys(providers))
    if providers:
        worked = [entry["provider"] for entry in found["used"] if entry.get("provider") in providers]
        example = (worked or providers)[0]
        print(f"Providers in the harnesses' own lists: {', '.join(_as_data(p, None) for p in providers)}. "
              f"One provider's models: `routemark discover --models {shlex.quote(_as_data(example, None))}`.")
    if not found["harnesses"]:
        print(_NO_HARNESS)
    # The container runtime an image project runs in, found like a harness and installed by nobody but the user
    # (ROU-200; the founder's 3 A of 2026-10-29).
    from . import image

    print(image.runtime_said(discover.runtime()))

    # Then the record, advice for the next choice (DECIDE-3): on this project when one is named, then
    # on this machine, then its memory of what did real work here.
    sections = [("On this project:", _worked(Path(args.project)))] if args.project else []
    sections.append(("On this machine:", _worked(None)))
    rows = any(record["by_delegate"] for _, record in sections)
    print()
    if rows or found["used"]:
        print(_RECORD_HEADING)
    if rows:
        print(_RECORD_COLUMNS)
    for title, record in sections:
        nothing = not record["by_delegate"] and not (title == "On this machine:" and found["used"])
        print(title + (" nothing delegated on record yet." if nothing else ""))
        if record["by_delegate"]:
            # The project's section alone says the Controller's own usage per merged task for each delegate
            # (DECIDE-1), read by `report` beside the track record and printed here only, never in `--json`.
            for line in _record_rows(record, _controller_on(Path(args.project)) if title == "On this project:"
                                     else None):
                print(line)
    for entry in found["used"]:
        line = _as_data(f"  used before: {entry['harness']} {entry['provider']}/{entry['model']} "
                        f"({_to_the_minute(entry['last_used'])})", None)
        print(line if "said" not in entry else f"{line}\n    {_as_data(entry['said'], None)}")
    if args.project:
        for line in _the_teams_lines(Path(args.project), sections[0][1]):
            print(line)
    if args.project:
        # ROU-94 (the founder, 2026-10-05: "One printed line; no stop, setting, default or `--json`
        # key"): the first of the two lines below is that one line; the second, the pick's own record, is
        # DECIDE-3's (2026-12-09), and neither is a stop, setting, default or key. The track record above is alphabetical and the `used before:` times are the
        # machine's, so neither says which combination a `delegate` given none of the three flags
        # takes on this project. This does: read from the one function `delegate` asks, by the path
        # it asks with, in its first line's own words. Nothing remembered: `delegate` takes none,
        # and nothing is said.
        from . import delegate

        default = discover.default_combination(str(Path(args.project).resolve()))
        if default is not None:
            print("With no --harness/--provider/--model, `routemark delegate` on this project takes "
                  f"{delegate.remembered_said(default)}.")
            # DECIDE-3 (the founder, 2026-12-09): the pick's own record on this project, after the shared words.
            print(_the_picks_record(default, sections[0][1]))
    return 0


def _try(args: argparse.Namespace) -> int:
    """FIX-4: one short prompt to a harness, to confirm a provider and model name.

    Nothing requires it and nothing else calls it. It exits non-zero when the
    model did not answer, by the facts `trial.answered` reads, so a script that
    ran it can tell -- that is the trial failing, not Routemark declining to do
    something (which is what a Refusal is, and there is none here).

    What it prints is what it saw (FIX-2): the exit code, whether the harness
    did work, and the harness's own words quoted as data. It names no cause.
    """
    from . import progress, trial  # imported here, as every other command's module is

    account = trial.call(args.harness, args.provider, args.model, say=_saying(args), effort=args.effort,
                         project=Path(args.project) if args.project else None)
    named = f"{account['harness']} ({trial.combination_said(account)})"
    if args.json:
        print(json.dumps(account))
    elif not account["found"]:
        used = account.get("last_used")
        print(f"{account['harness']} was not found on this machine's PATH, so it was not asked."
              + (f" This machine last used it for real work at {used}." if used else ""))
        print("`routemark discover` says what this machine has.")
    else:
        # Said the way it was actually met: a harness that could not be started
        # has no exit code, and the time is how long the asking took.
        ended = ("could not be started" if account["exit_code"] is None
                 else f"exited {account['exit_code']}")
        work = ("reported work done (a session, a finished step or usage)" if account["did_work"]
                else "reported no finished step and no usage")
        if account.get("ended_in_error"):
            work += f", and its last call ended in {account['harness']}'s own reported error"
        words = (f"Its own last words: {progress._quoted(account['words'])}" if account["words"]
                 else "It said nothing Routemark could read.")
        print(f"{named} {ended} after {account['seconds']}s, and {work}. {words}")
        through = trial.proxy_said(account)  # on a project that is not open (the founder's 2 A of 2026-10-30)
        if through is not None:
            print(through)
        if not trial.answered(account):
            print("Routemark names no cause. The routemark-fix skill lists the usual ones, with what "
                  "to do about each.")
    return 0 if trial.answered(account) else 1


def _delegate(args: argparse.Namespace) -> int:
    from . import delegate, waiting  # imported here so the rest of the command line works while a module is missing

    quiet = _saying(args)
    said_at_the_stop: set[str] = set()

    def saying_at_the_stop(line: str) -> None:
        said_at_the_stop.add(line)
        quiet(line)

    try:
        account = delegate.run(Path(args.project), Path(args.task) if args.task else None,
                               args.harness, args.provider, args.model, say=saying_at_the_stop,
                               hidden=Path(args.hidden) if args.hidden else None, after=args.after,
                               began=args.began, estimate=args.estimate, kind=args.kind,
                               controller=args.controller,
                               instruction=Path(args.instruction) if args.instruction else None,
                               wait_up_to=args.wait_up_to, budget=args.budget,
                               new_session=args.new_session, wake=args.wake, effort=args.effort)
    except waiting.StillRunning as still:
        # DELEG-10: the launcher's run goes on. The bound passed, a signal with no terminal behind
        # it ended the wait (the founder's decision A, 2026-09-26), or the delegate asked a question
        # (his "2 - A" of 2026-10-09): the facts and the line that waits on. A return for a question
        # starts the sender there, as `wait`'s does (TEAM-1, his A of 2026-10-13).
        return _still_running(still, args.json)
    except Held as held:
        # DELEG-11: the run was held at its budget. Without --json the words are `main`'s to print
        # (`_as_said`, exit 3). With it, the record with `held` and `next` as `wait --json` has them,
        # on stdout, and the same words through the one remover on stderr (Q-21: the two beside the
        # record are command output, never fields on it). A held run is not judged in place.
        if not args.json or held.account is None:
            raise
        from . import progress
        from .stop import _next_after_a_run_that_is_over

        told = progress.read(held.account["run"])
        print(_as_said(held), file=sys.stderr, flush=True)
        print(json.dumps({**held.account, "log": told["log"], "read_command": told["read_command"],
                          "next": _next_after_a_run_that_is_over(held.account["run"], held.account)}), flush=True)
        return waiting.EXIT_STILL_RUNNING
    from . import progress

    told = progress.read(account["run"])
    # FIX-2 as the founder reworded it (2026-09-24): what Routemark saw, and no cause. What is
    # offered next is decided by what the run DID (N-1, N-3, after the MacBook pilot of
    # 2026-09-20): a run that had worked for four minutes and held a complete, passing result was
    # once told "It did not start" and "abandon it", and following that would have destroyed
    # working code. `abandon` is offered only for a run that did nothing. The one next command is
    # the last line (the paperwork round), the same words `routemark wait` says (`waiting.ended_said`).
    lines, next_command = waiting.ended_said(account, told)
    # The one-command round (the founder, 2026-09-30, decision 3): where that command is `judge`,
    # the judgement is made here, in its place, unless --no-judge. A run a person stopped is not.
    judging = next_command is not None and not args.no_judge and delegate._the_stop_by_hand(account) is None
    code = 1 if told["failed"] else 0  # the run's outcome, whatever the checks then say
    # What was already in the start commit is said by the scan at the stop and again by the judgement's
    # own; in one output it is said once (the overnight of 2026-10-02, cut 4). Only the line this command
    # has already said is left out of the judgement, word for word: `judge` alone still says it.
    already = delegate.already_there_in_words(account.get("credential_scan"), account.get("start_commit"))
    judging_say = (quiet if already is None or already not in said_at_the_stop
                   else lambda line: None if line == already else quiet(line))
    if args.json:
        # The run's record, and beside it where its full record is (FIX-2): the kept log and the
        # harness's own read command. Those two are command output, never fields on the record (Q-21),
        # and so is the judgement beside them, which is what `judge --json` prints.
        printed = {**account, "log": told["log"], "read_command": told["read_command"]}
        judgement = None
        try:
            judgement = _judged_here(account["run"], judging_say, as_json=True) if judging else None
        finally:  # printed whatever the judging did, an error of Routemark's own included
            if judgement is not None:
                printed["judgement"] = judgement
            elif judging:
                # The judging stopped (said on stderr): the filled-in `judge` line, as `wait --json`
                # carries it, so a reader is not left to build it (Codex's round, 2026-09-30).
                printed["next"] = next_command
            print(json.dumps(printed), flush=True)
        return code
    for line in lines:
        print(line)
    if next_command is not None:
        judged = None
        try:
            judged = _judged_here(account["run"], judging_say, as_json=False) if judging else None
        finally:  # the `judge` line whatever stopped the judging, an error of Routemark's own included
            if judged is None:
                print(next_command, flush=True)
        return code
    # D4, D5: this attempt did no work, so it never became a reviewed attempt -- there is nothing
    # for --after to carry on from. The honest retry is a NEW first attempt, with the same marks
    # so the measurement is not lost, plus reclaiming the one that did nothing. `wait` says these
    # same two lines, built from the record alone (PW-round F3): `retry_said` is the one place
    # either prints it, so they can never read differently.
    for line in waiting.retry_said(account, args.task, args.hidden):
        print(line)
    print(f"routemark abandon --run {account['run']}")
    return 1


def _still_running(still, as_json: bool, waited_on: list | None = None) -> int:
    """A wait that returned with the run still going: the facts, then the exact line that waits on.

    Said after a signal too, when the output can still be written; when it cannot (a tool that
    closed its end), nothing more is attempted: the run goes on either way.

    The ONE place a command is known to be returning for a question its run's delegate asked
    (`still.asked`), for `wait` and for `delegate` on the launcher's path alike: `waiting.watch` and
    `delegate._wait_for_the_launched_run` each say so on the way out, and both commands come through
    here. So this is where that return starts the sender, once what it says is said
    (`_a_send_starts`, TEAM-1: "when a command returns for a question"): nothing is printed for it
    and nothing waits for it. A return at the bound or on a signal starts none.

    And the ONE place a question is marked as printed (OBS-4, the founder's A of 2026-10-13: "The
    asking command marks a question as printed when it prints it; the watcher only reads that
    mark"): once what it says has been written out, every question it said with words and no
    answer goes into the run's mark (`waiting.printed_now`), so a later wait does not return for it
    again, and a question asked after the last return does end the next wait at once. Read first,
    the mark also says whether a return at the bound had anything new (`waiting.not_yet_printed`).

    A wait on several runs (ROU-198) comes through here too, with `waited_on`, the runs it watched. When it
    returned for one of them, `still` is that run's: one line first (`waiting.returned_for_said`), then
    exactly what a wait on that run alone says, and `--json` that run's document with `waited_on` added.
    When none of them needed the Controller (the bound, or a signal), `still` has no run: each run's own lines
    as `waiting.still_said` says them, then ONE line that waits on them all (`waiting.wait_line`), or the wake's
    line in its place when every run's wake is set up; `--json` is `runs`, each run's document, and `next`.
    Each run's questions said are marked for that run, here, as for one.
    """
    import contextlib

    from . import progress, wake, waiting

    several = still.run_id is None  # a wait on several runs that returned for none of them
    stills = ([waiting.StillRunning(run_id, still.up_to, still.signalled, woken=wake.woken(run_id))
               for run_id in waited_on] if several else [still])
    said = []
    for one in stills:
        told = progress.read(one.run_id)
        lines, command = waiting.still_said(told, one.up_to, one.signalled, asked=one.asked,
                                            unprinted=bool(waiting.not_yet_printed(one.run_id, told)),
                                            woken=one.woken)
        said.append((one, told, lines, command))
    if several:
        every_wake = all(one.woken for one in stills)
        command = wake.WOKEN_SAID if every_wake else waiting.wait_line(waited_on, still.up_to)
        lines = [line for _, _, each, _ in said for line in each]
        document = {"runs": [told for _, told, _, _ in said],
                    **({"next": None, "wake": command} if every_wake else {"next": command})}
    else:
        ((_, told, lines, command),) = said
        if waited_on:
            lines = [waiting.returned_for_said(still.run_id, waited_on), *lines]
        # OBS-9: with the wake set up there is no command to run next; `wake` carries its line instead.
        document = {**told, "next": None, "wake": command} if still.woken else {**told, "next": command}
        if waited_on:
            document["waited_on"] = list(waited_on)
    printed = False
    with contextlib.suppress(OSError):
        if as_json:
            print(json.dumps(document), flush=True)
        else:
            print("\n".join([*lines, command]), flush=True)
        printed = True
    if printed:
        for one, told, _, _ in said:
            waiting.printed_now(one.run_id, told)
    if still.asked:
        _a_send_starts()  # this command returned for a question, which is in the run's ask folder
    return waiting.EXIT_STILL_RUNNING


def _the_stop_by_hand_said(account: dict, stopped: dict) -> tuple[str, str]:
    """`wait`'s words for a run a person stopped: the same rule and the same wording `delegate`
    gives (`delegate._what_a_stop_by_hand_says`), but from the FACT `delegate._the_stop_by_hand`
    found -- `stopped` (`routemark stop`) or `interrupted` (a Ctrl-C or a `kill` at `delegate`) --
    rather than assuming it is always `interrupted` (PW-round F2: a run `routemark stop` alone
    recorded, with no `interrupted`, used to fall through to `ended_said` and be told "finished").
    """
    from . import diagnose, delegate, progress
    from .stop import _a_change_of_course, _next_after_a_run_that_is_over, _the_blanks_in_a_change_of_course

    run_id = account["run"]
    next_command = _next_after_a_run_that_is_over(run_id, account)
    if diagnose.did_work(account):
        change = _a_change_of_course(run_id, account)
        then = (f"Then `{next_command}` to read what it did. To change its course instead: `{change}`."
                f"{progress.and_without_its_session(account, change)} {_the_blanks_in_a_change_of_course(account)}")
    else:
        then = f"It did no work, so `{next_command}` and delegate the task again."
    return (f"Run {run_id} {delegate._how_it_was_stopped(stopped)}. {account['harness']} was "
            "stopped with it, and what it said up to then is kept.",
            f"See what it got to with `routemark progress --run {run_id}`. {then}")


def _wait(args: argparse.Namespace) -> int:
    """`routemark wait`: wait on a run that exists, reading only, and say how it stands when it returns.

    Nothing is printed until it returns. While it waits it signals nothing, locks nothing and writes
    nothing. A SIGINT or SIGTERM ends the wait and changes nothing about the run: the facts and the
    line that waits on are then said, as at the bound. A question the run's delegate has open that
    no earlier return printed ends the wait the same way, at once (`waiting.watch`; the founder,
    2026-10-09, and his A of 2026-10-13), with the question and its `routemark answer` line before
    the line that waits on. What was printed is then marked, and a wait that returned for a
    question starts the sender, once what it says is said: both are `_still_running`'s, the one
    place both commands that wait come through (`waiting.printed_now`; `_a_send_starts`, TEAM-1).
    The watching itself writes nothing.

    Once the run has ended having done work, it
    judges it the way `delegate` does (the founder, 2026-09-30, decision 5), unless --no-judge: that
    judgement, `judge`'s own, is the one thing it writes, under `judge`'s lock on the run. A run a
    person stopped is said in the stop's own words (`_the_stop_by_hand_said`), then each question
    its delegate asked that nobody answered (`waiting.unanswered_said`), and is not judged. A run that
    merged or was abandoned, or whose working copy went with a later attempt of its chain, is said as
    `judge` says it and is not judged. The second, when it was judged, has two ways on, both in the
    sentence `judge` says, and no one command is printed after it; one never judged ends on abandon.
    `--json`'s `next` is abandon for both, as it was before that sentence named two ways: the run
    still waits on a decision, and a null `next` is what a run that is over has.

    `--run` more than once (ROU-198, the founder's A of 2026-10-24): the wait watches every run named in one
    loop (`waiting.watch_several`) and returns for the first that needs the Controller, which is what ends a
    wait on one run; from there on it is exactly a wait on that run, after one line naming it and the others,
    which are not judged and not written. At the bound or on a signal with none of them needing it, each run's
    facts and one line that waits on them all (`_still_running`). With one run named, or one named twice,
    nothing differs from a wait on one run.
    """
    import signal

    from . import delegate, diagnose, judge, progress, runs, waiting
    from .stop import after_a_copy_gone, copy_gone, over_already

    bound = waiting.duration(args.wait_up_to) if args.wait_up_to is not None else None
    run_ids = sorted(set(args.run_id))  # ROU-198: a run named twice is one run, and the runs go in run id order
    waited_on = run_ids if len(run_ids) > 1 else None
    signalled: list[str] = []
    asked: list = []  # the questions this wait returned for: open, with no answer, and printed by no return
    before = {}
    try:
        for number in (signal.SIGINT, signal.SIGTERM):
            before[number] = signal.signal(number, lambda number, _: signalled.append(signal.Signals(number).name))
    except ValueError:
        pass  # not the main thread: the default stands
    from . import wake

    try:
        if waited_on is None:
            # OBS-9, his design answer 6: under the run's wake, every open unanswered question ends the wait at once.
            told = waiting.watch(run_ids[0], bound, signalled, asked, every_open_question=wake.woken(run_ids[0]))
        else:
            # ROU-198: one loop over every run, returning for the first that needs the Controller; each run's
            # wake read as for one.
            found = waiting.watch_several(run_ids, bound, signalled, asked,
                                          every_open_question={one for one in run_ids if wake.woken(one)})
    finally:
        for number, was in before.items():
            signal.signal(number, was)
    if waited_on is not None:
        for one in run_ids if found is None else ():
            # As a one-run wait reads its run once the watch is over: one that ended, or whose process went, as
            # the bound passed or the signal came is returned for.
            read = progress.read(one)
            if read["ended"] is not None or read["alive"] is False:
                found = one
                break
        if found is None:
            return _still_running(waiting.StillRunning(None, args.wait_up_to, signalled[0] if signalled else None),
                                  args.json, waited_on=waited_on)
        told = progress.read(found)
    run_id = told["run"]
    if told["ended"] is None and told["alive"] is not False:
        # OBS-9: a run whose wake is set up and has not sent its end: this wait ends on the wake's line, as
        # `delegate --wake` did, so the `wait` a message names hands the turn back the same way.
        return _still_running(waiting.StillRunning(run_id, args.wait_up_to, signalled[0] if signalled else None,
                                                   asked=bool(asked), woken=wake.woken(run_id)), args.json,
                              waited_on=waited_on)
    judging = False
    in_the_sentence = False  # the next command is already inside the last line said, so it is not printed again
    if told["ended"] is None:
        lines, command = waiting.gone_said(told)
        code = 1
    else:
        _, account = judge._read(run_id)
        stop = delegate._the_stop_by_hand(account)
        if stop is not None:
            # The stop's own words, then each question its delegate asked that nobody answered, as
            # the end of any other run says them (the founder's U2, 2026-10-09: `wait` on a run
            # stopped by hand said nothing of a question `progress` showed). Between the two, what an
            # attempt that did work used (MEAS-9, the founder, 2026-10-11), as the end of any other
            # run says it straight after its first line: `progress.used_said`'s sentences, in these
            # same lines. It never raises, and a run that did no work is said nothing new of.
            lines = [" ".join(_the_stop_by_hand_said(account, stop[1])),
                     *(progress.used_said(account, told) if diagnose.did_work(account) else []),
                     *waiting.unanswered_said(run_id, told)]
            command, code = None, 1
        elif isinstance(account.get("held"), dict):
            # DELEG-11: a held run, said as `delegate` says it, with the `judge` line last and not
            # run in place; exit 3, as `delegate` gives it: the run is not over at Routemark's word.
            lines, command = waiting.ended_said(account, told)
            code = waiting.EXIT_STILL_RUNNING
        else:
            lines, command = waiting.ended_said(account, told)
            code = 1 if told["failed"] else 0  # the run's outcome, whatever the checks then say
            if command is None:
                # This attempt ended having done no work: the same retry `delegate` prints,
                # built from the record alone (PW-round F3).
                lines = [*lines, *waiting.retry_said(account)]
                command = f"routemark abandon --run {run_id}"
            else:
                judging = not args.no_judge  # `ended_said`'s command is `judge`: made here in its place
    record = waiting._the_record(run_id)
    over = over_already(run_id, record)
    gone = copy_gone(run_id, record)  # None for a run that is over: that is `over_already`'s
    if over is not None:
        # A run that merged or was abandoned had its working area taken back: said as `stop` and `judge`
        # say it (`stop.over_already`, the one reading), with nothing judged and no command. The exit
        # code stays the run's outcome.
        lines, command, judging = [over], None, False
    elif gone is not None:
        # Its working copy went with a later attempt of its chain: said as `judge` says it
        # (`stop.copy_gone`, the one reading), nothing judged. A run that was judged has two ways on,
        # carried on from what was judged or abandoned (`stop.after_a_copy_gone`, `judge`'s own second
        # sentence, which carries both commands): neither is THE next command, so none is printed
        # after it. One never judged ends on abandon, as it did. `--json`'s `next` is abandon either
        # way, as it was before the round: nothing agreed asked for it to change, and null is what a
        # run that merged or was abandoned has, where it means nothing more is needed.
        ways, in_the_sentence = after_a_copy_gone(run_id, record)
        lines, command = ([gone, ways] if in_the_sentence else [gone]), runs.abandon_command(run_id)
        judging = False
    if waited_on is not None:
        # ROU-198: which of the runs watched this wait returned for, and the others left as they were.
        lines = [waiting.returned_for_said(run_id, waited_on), *lines]
    if args.json:
        judgement = None
        try:
            judgement = _judged_here(run_id, _saying(args), as_json=True) if judging else None
        finally:  # printed whatever the judging did, an error of Routemark's own included
            # Once judged there is nothing next (as `delegate --json` has none): a `next` still saying
            # `judge` would have a reader judge twice (the review of 2026-09-30, finding 5).
            print(json.dumps({**told, "next": None if judgement is not None else command,
                              **({"judgement": judgement} if judgement is not None else {}),
                              **({"waited_on": waited_on} if waited_on is not None else {})}), flush=True)
        return code
    if not judging:
        print("\n".join([*lines, *([command] if command and not in_the_sentence else [])]))
        return code
    print("\n".join(lines))
    judged = None
    try:
        judged = _judged_here(run_id, _saying(args), as_json=False)
    finally:  # the `judge` line whatever stopped the judging, an error of Routemark's own included
        if judged is None:
            print(command, flush=True)
    return code


def _progress(args: argparse.Namespace) -> int:
    """OBS-1, OBS-2: how a run is going, as facts. It reads; it changes nothing.

    A run that is over and open ends on what it waits on and its command, from `runs`'s one reading
    (`runs.what_is_next_said`); one that merged or was abandoned, on `stop.over_already`'s sentence.
    `--json` has no key for it: none of its keys carries a next command, and none is added.
    """
    from . import progress, runs

    told = progress.read(args.run_id)
    if args.json:
        print(json.dumps(told))
        return 0
    # A held run's sentence is said once, from the record, by `progress.said`; the decision lines then
    # begin at what it waits on (the review of the round of 2026-10-09).
    for line in progress.said(told) + runs.what_is_next_said(told["run"], hold_said_already=bool(told.get("held"))):
        print(line)
    return 0


def _runs(args: argparse.Namespace) -> int:
    """OBS-5: every run Routemark started that has not finished, as facts. Reads the records and changes none;
    the one thing it may write is Routemark's own index of closed tasks (`closed`), rebuilt from the records
    when a line is missing or behind (the founder's 2 A of 2026-10-14)."""
    from . import runs

    # OBS-8: projects with more than one live run, command output only. It is a fact beside the
    # listing and never ends the command: if it cannot be worked out, that is said in one line
    # (on the error stream under --json, where `live_together` is then null: not known, not none).
    # Built in one place, which the console serves as well (CON-1).
    told, why = runs.document()
    if args.json:
        print(json.dumps(told))
        if why:
            print(why, file=sys.stderr)
        return 0
    for line in runs.said(told["runs"], told["unreadable"], told["live_together"] or [],
                          told["waiting_for_a_decision"] or []):
        print(line)
    if why:
        print("")
        print(why)
    _say_if_skills_are_stale()
    return 0


def _stop(args: argparse.Namespace) -> int:
    """OBS-6: stop a running attempt at a person's word, and record the fact.

    A successful, recorded stop exits 0; everything that signalled nothing
    leaves as a Problem through `main` (exit 2), and so does a stop that was
    sent and then could not be recorded (`stop._stopped_and_not_recorded`).
    Nothing here stops a run on its own: it is a person, at the command line,
    and never a clock.
    """
    from . import stop

    record = stop.stop(args.run_id, by=args.by, say=_saying(args))
    if args.json:
        print(json.dumps(record))
    return 0


def _an_answer_written_said(run: str, project, record=None) -> str:
    """What `routemark answer` says once it has written an answer, after saying that it did.

    The founder's words, agreed 2026-10-09, and held HERE and nowhere else. They
    replace the sentence that had the delegate read the answer where it waits
    and carry on in the same run, which is what a delegate is told to do: a real run that day
    (20261009T103555-de7faf) waited for its answer twice, about 100 seconds each, and then went on,
    so an answer written later than that is never read. The command is the one a question still
    open has once its run has ended (`progress.carry_on_command`, the one builder, accepted
    whether or not the question was answered: `delegate._the_question_it_asked`), and its blanks
    are said by the sentences that already say them. With the run's `record`, the command is followed
    by the same without its session where its size is known (`progress.without_its_session_said`).
    """
    from . import progress

    known = isinstance(project, str) and bool(project)
    carry_on = progress.carry_on_command(run, project)
    return ("Its delegate reads it only if it is still waiting for an answer. When the run has ended, its final "
            "words say whether it had one; if it did not, carry the run on with the same answer: "
            f"`{carry_on}`.{progress.and_without_its_session(record, carry_on)} "
            f"{progress.ANSWER_FILE_SAID if known else progress.ANSWER_FILE_AND_PROJECT_FOLDER_SAID}")


def _answer(args: argparse.Namespace) -> int:
    """OBS-4: the Controller's answer to a question its delegate asked through its ask folder.

    The answer is a FILE, read exactly as `delegate --instruction FILE` reads
    one: a command line is readable by every user of the machine through `ps`
    (pilot 2, finding N). It is written where the delegate looks for it, and
    nothing else is: the run's record is its delegate's to write when the
    harness has gone. Whether the run is still going is `progress`'s ONE
    liveness answer. A run that is not running any more has nobody waiting, so
    nothing is written and the continuation that carries the answer to the
    delegate is printed, filled in. When that cannot be told, the answer is
    written -- an answer nobody reads is harmless -- and that is said. A run
    that is still going may have a delegate that has stopped waiting, which
    nothing here can tell: so what is said of an answer written is that it is
    read only by a delegate still waiting, with the command that carries the
    run on with the same answer once it has ended (`_an_answer_written_said`).
    Once the answer is in the folder the sender is started (`_a_send_starts`,
    TEAM-1): the question's line is gone from what an organisation is sent.
    """
    from . import asks, credentials, delegate, judge, measure, progress

    run = judge.a_run_id(args.run_id)
    number = asks.a_question_number(args.question, run)
    given = delegate.read_instruction(Path(args.answer))
    typed = shlex.quote(credentials.redact(str(args.answer)))  # the file typed, which the retry rewrites
    if "text" not in given:
        cap = f"(not a link, at most {delegate.INSTRUCTION_CAP // 1024} KiB)"
        # Nothing typed (a blank left unset) leaves no file to rewrite, and a link or a directory is the
        # same fault every time it is given (`read_instruction`'s `not_a_plain_file`): the file is then a
        # named blank.
        rewritable = str(args.answer) and not given.get("not_a_plain_file")
        how = (f"in that file, a plain file of its own {cap}, and give it again: `routemark answer --run {run} "
               f"--question {number} --answer {typed}`." if rewritable else
               f"in a file of its own {cap}, and give it: `routemark answer --run {run} --question {number} "
               f'--answer "$ANSWER_FILE"`. {progress.ANSWER_FILE_SAID}')
        raise Problem(
            f"The answer {credentials.redact(given['path'])} cannot be used: {given['fault']}.",
            f"Write the answer as plain text {how}")
    _, account = judge._read(run)
    measure.not_a_delegation(run, account, "answer")
    running = progress.read(run)["running"]
    project_dir = account.get("project")
    known = isinstance(project_dir, str) and bool(project_dir)
    project_dir = shlex.quote(credentials.redact(project_dir)) if known else '"$PROJECT_FOLDER"'
    carry_on = f"routemark delegate --project {project_dir} --after {run} --instruction {typed}"
    blank = "" if known else " $PROJECT_FOLDER stands for the project's folder, and goes in place of the variable."
    if running is False:
        raise Problem(
            f"Run {run} is not running any more, so its delegate is not waiting for this answer, and it was "
            "not written.",
            f"Carry the run on with your answer as its instruction: `{carry_on}`."
            f"{progress.and_without_its_session(account, carry_on)}{blank} The delegate is told "
            "first that it asked, in its own words, and then your answer.")
    done = asks.answer(run, account, number, given["text"])
    _a_send_starts()  # the answer is in the run's ask folder
    say = _saying(args)
    if done.get("already"):
        say(f"Question {number} of run {run} was already answered with these same words, at "
            f"{done['already']}, so nothing was written.")
    else:
        say(f"Wrote your answer to question {number} of run {run}: {progress._quoted(done['answer'])}. "
            f"{_an_answer_written_said(run, account.get('project'), account)}")
        if running is None:
            # The founder's words, 2026-10-09: what could not be told here is whether the RUN is still
            # going, and the line above already carries the command that carries it on.
            say(f"Whether run {run} is still going cannot be told from this machine: `routemark progress "
                f"--run {run}` shows it.")
    if args.json:
        print(json.dumps(done))
    return 0


def _typed_answer(question: str) -> str | None:
    """What the person typed, or None when standard input is closed: closed is never a yes."""
    try:
        return input(question)
    except EOFError:
        print()
        return None


def _launcher_install(args: argparse.Namespace) -> int:
    """DELEG-10: register Routemark's launcher, shown first and only on a yes typed by the user."""
    from . import launcher

    launcher.install(_typed_answer, say=_saying(args))
    return 0


def _launcher_remove(args: argparse.Namespace) -> int:
    from . import launcher

    launcher.remove(_typed_answer, say=_saying(args))
    return 0


def _launcher_serve(args: argparse.Namespace) -> int:
    """The agent itself, as launchd runs it. Not for a person to run."""
    from . import launcher

    launcher.serve()
    return 0


def _direct_begin(args: argparse.Namespace) -> int:
    """Q-17, MEAS-7: work the Controller does itself is a run whose worker is the Controller."""
    from . import measure

    account = measure.begin(Path(args.project), kind=args.kind, say=_saying(args),
                            controller=args.controller)
    if args.json:
        print(json.dumps(account))
    return 0


def _direct_end(args: argparse.Namespace) -> int:
    from . import measure

    account = measure.end(args.run_id, say=_saying(args))
    if args.json:
        # The run and that its cost was recorded, never the cost itself: the
        # worker is the Controller, and every figure on it is the Controller's
        # own (ROU-68). The record keeps all of it.
        print(json.dumps(measure.direct_handed_back(account)))
        return 0
    for line in measure.said(account.get("cost")):
        print(line)
    return 0


def _attribute(args: argparse.Namespace) -> int:
    from . import delegate

    delegate.attribute(args.run_id, args.attribution, args.reason,
                       by=args.by or "the Controller", say=print, category=args.category)
    return 0


def _judge(args: argparse.Namespace) -> int:
    found = _the_judgement(args.run_id, _saying(args), as_json=args.json)
    if args.json:
        print(json.dumps(found))
    return 0


def _a_send_starts() -> None:
    """A fact a `waiting` line carries has just changed on this machine: the line goes now, the way a
    finished task's row goes (TEAM-1, reworded for M6; TEAM-4).

    Three places call it, each once what it speaks of is written and never before: `_the_judgement`,
    when a judgement has ended (for `judge`, `delegate` and `wait` alike); `_still_running`, when a
    command returned for a question its run's delegate asked (`wait`, and `delegate` on the
    launcher's path); and `_answer`, when a question has its answer. The fourth moment TEAM-1 names,
    a task carried on, is where the record that carries it on is written
    (`delegate._the_task_is_carried_on`, the same call). The sender is started as `merge`'s is
    (`organisations.trigger`): it prints nothing, nothing waits for it, with no organisation
    connected it starts nothing, and a send that fails stops nothing and is said nowhere.
    """
    from . import organisations

    organisations.trigger()


def _judged_here(run_id: str, say, as_json: bool) -> dict | None:
    """`delegate` and `wait` judging the run they waited on (the founder, 2026-09-30, decisions 3 and 5).

    What `judge` prints, after a blank line (nothing in its place under --json, where the judgement
    goes into the document), or None when the judging raised: that is then said in the form `main`
    gives it, and the caller prints the `judge` line after it so it can be run again (JUDGE-7). A
    judging that raised leaves the run's record exactly as `judge` itself would have left it: this is
    `judge`'s own capture, and it writes no judgement it did not finish. Anything else that ends
    the judging (a bug of Routemark's own, a Ctrl-C) is not swallowed: the same first line is said,
    and it goes on, after the caller has printed the `judge` line in a `finally`.
    """
    if not as_json:
        print()
    try:
        return _the_judgement(run_id, say, as_json=as_json)
    except (Problem, Refusal) as stop:
        sys.stdout.flush()  # what was said before it stays before it, where both streams are read as one
        # A stop's own words were written for its own command: SAFE-2's say "Nothing was started"
        # and "run the same command", which read after a run that did work would start a second
        # delegation (the review of 2026-09-30, finding 1). One line first says what stopped.
        print(f"Run {run_id} ended as said above; only the judging of it stopped here:", file=sys.stderr)
        # Here "the same command again" is the `judge` line, which the caller prints as well: never
        # the `delegate` command, which would start a second delegation.
        print(_as_said(stop, lambda _without: f"`routemark judge --run {run_id}`"), file=sys.stderr, flush=True)
        return None
    except BaseException:
        # Anything else is Routemark's own bug, or a Ctrl-C at the judging: it goes on as any other
        # does, never hidden, and the caller prints the `judge` line before it does (finding 6 of the
        # one-command round's review). Only the line that says what stopped is said here.
        sys.stdout.flush()
        print(f"Run {run_id} ended as said above; only the judging of it stopped here:", file=sys.stderr,
              flush=True)
        raise


def _the_judgement(run_id: str, say, as_json: bool) -> dict:
    """The one place a judgement is made and printed, for `judge`, `delegate` and `wait` alike.

    `judge.capture`, then, unless `as_json`, what `judge` prints of it: so the three commands can
    never say a judgement differently. The verdict and merge commands are the last thing printed.
    Once the judgement is on the run's record the sender is started (`_a_send_starts`, TEAM-1): a
    run that is judged and has no verdict is a line an organisation's queue shows.
    """
    from . import judge

    found = judge.capture(run_id, say=say)
    _a_send_starts()  # the judgement is on the run's record
    if as_json:
        return found
    # The patch, read here by the command judge would otherwise only hand over (the founder,
    # 2026-09-25). Printed, never written: nothing of it goes on the record.
    patch = judge.the_patch(run_id, found)
    # Each fact once (the paperwork round): the tree, what was left out, a link out, the credential
    # findings and a check that could not run are said by `capture` as it goes, above.
    print(f"It is written out at {found['export']}. Every check below ran there, and nothing else was looked at.")
    print(f"{len(found['changed'])} path(s) changed since the run started:")
    for path in found["changed"]:
        print(f"  {path}{'   (outside the intended scope)' if path in found['outside_scope'] else ''}")
    if found["outside_scope"]:
        print("A path outside the intended scope is a finding for the reviewer, not a refusal.")
    _say_the_checks(found["checks"] + found["hidden_checks"], said_above=True, run_id=run_id)
    # The two ids are in the command itself, so they are not said a second time above it.
    print("\nNext: read the result: the start commit against the judged tree, exactly what merges, as this "
          "command shows it, which Routemark ran and which writes nothing anywhere:")
    print(f"\n  {patch['diff_command']}\n")
    print(patch["diff"] or "(the patch is empty: the tree is the start commit's)")
    print()
    # The two facts Routemark cannot know go in as shell variables, not as
    # English in angle brackets: a shell reads `<the` as a redirect, so a line
    # with one in it cannot be pasted at all (it dies before Routemark sees it).
    # The merge carries the review (the founder, 2026-09-25) and the tree it was on.
    facts = f'--harness "$REVIEWER_HARNESS" --model "$REVIEWER_MODEL" --tree {found["tree"]}'
    # MERGE-2, JUDGE-4 (the founder, 2026-10-08): a check that did not pass is accepted on the merge,
    # with a reason. Said one line before the merge line, which carries a blank for each.
    from . import merge

    did_not_pass = merge.the_checks_that_did_not_pass(found)
    blanks = "".join(f" {word}" for word in merge.the_words_of_a_merge(
        accept_check=[(check["number"], None) for check in did_not_pass]))
    one = len(did_not_pass) == 1
    if did_not_pass:
        ran = len(merge.the_checks_of(found))
        print((f"{len(did_not_pass)} of the {ran} checks" if ran > 1 else "The one check")
              + " did not pass on this result: "
              + merge._and([merge.how_a_check_reads(check) for check in did_not_pass])
              + f". A merge needs {'it' if one else 'each one'} accepted with a reason, whatever the review says; "
              f"the merge line below has a blank for {'it' if one else 'each'}.")
    print(f"Once the user agrees, merge with your review: "
          f"`routemark merge --run {run_id} --verdict pass {facts}{blanks}`; with findings, "
          '--verdict pass-with-findings, --finding "..." and --accept N:"why it does not block" each. '
          f"A fail: `routemark verdict --run {run_id} fail {facts} "
          f'--blocking "$WHAT_BLOCKS"`. Set $REVIEWER_HARNESS and $REVIEWER_MODEL to your review\'s '
          "harness and model (JUDGE-5); Routemark cannot know them."
          + ("" if not did_not_pass else
             " In the merge line, "
             + (f"$WHY_CHECK_{did_not_pass[0]['number']} stands" if one else "each $WHY_CHECK stands")
             + " for why that check not passing is acceptable, in your words."))
    return found


def _say_the_checks(checks: list[dict], said_above: bool, run_id: str | None = None) -> None:
    """Each check as it is printed, in the one place: for `judge`, `delegate` and `wait`, and for `checks`.

    Its command's head, what it exited with and how long it took; for one that did not exit 0, the
    last lines it said; and, on a sandboxed project, what `judge.sandbox_said` states of every
    check: a line for each refusal kept under one that did not exit 0, and one line, the count by
    kind, under one that did. With `run_id` (a judged run's) that one line ends on the command that
    shows the kept ones, `routemark progress`; `checks` has no run and gives none. A check that
    could not run was said by `judge.capture` as it went (`said_above`). `checks` has it said here
    instead, with the same reason: `judge`'s sentence is about a delegate and an attempt, and
    `checks` has neither.
    """
    from . import judge

    for number, check in enumerate(checks, start=1):
        head = judge.check_head(check["command"])
        if check["exit_code"] is None and said_above:
            print(f"  check {number} ({head}) could not run (said above)")
        elif check["exit_code"] is None:
            print(f"  check {number} ({head}) could not run: {check['could_not_run']}.")
            for line in judge.sandbox_said(check):
                print(f"    {line}")
        else:
            print(f"  check {number} ({head}) exited {check['exit_code']} in {check['seconds']}s")
            said = judge.check_said(check.get("output")) if check["exit_code"] != 0 else []
            for line in said + judge.sandbox_said(check, run_id):
                print(f"    {line}")


def _checks(args: argparse.Namespace) -> int:
    """The project's checks as they stand, run now where a judgement will run them (the founder, 2026-10-07).

    Nothing requires it, nothing else calls it, and it records nothing. It exits non-zero when a
    check did not exit 0 or could not run, so a script that ran it can tell, the way `try` does when
    its model did not answer: that is the checks failing, not Routemark declining to do something
    (which is what a Refusal is, and there is none here), and nothing in Routemark reads it.
    """
    from . import checks

    found = checks.run(Path(args.project), say=_saying(args))
    if args.json:
        print(json.dumps(found))
    else:
        _say_the_checks(found["checks"], said_above=False)
    return 0 if all(check["exit_code"] == 0 for check in found["checks"]) else 1


def _verdict(args: argparse.Namespace) -> int:
    from . import judge

    findings = ([{"text": text, "blocking": False} for text in args.finding]
                + [{"text": text, "blocking": True} for text in args.blocking])
    quiet = _saying(args)
    review = judge.record_verdict(args.run_id, args.verdict, args.reviewer, findings,
                                  tree=args.tree, harness=args.harness, model=args.model,
                                  adversarial=args.adversarial, say=quiet)
    if args.json:
        print(json.dumps(review))
    else:
        note = f" ({review['reviewer']})" if review.get("reviewer") else ""
        print(f"Run {args.run_id} on tree {review['tree']}: {review['verdict']}, reviewed by "
              f"{review['harness']}/{review['model']}{note}, with {len(review['findings'])} finding(s). "
              "That is what Routemark was told about the reviewer and is recorded as such; it is not "
              "checked.")
        if args.adversarial:
            print("This is recorded as an adversarial review. It sits beside the Controller's review and "
                  "never replaces it: a merge goes by the Controller's review alone (JUDGE-5). What to do "
                  "about what it found is the Controller's to decide.")
        elif review["verdict"] == "fail":
            # A failed review ends this step, so the next two are said, filled in (W-8, the second
            # rehearsal): whose it was that the review sent the work back (not a failure since the
            # founder's 1 A of 2026-10-08, FIX-6), then the run carried on with what the review found, and
            # the same without its session where its size is known (DELEG-8, MEAS-9).
            from . import merge, progress

            _, account = judge._read(args.run_id)
            project = account.get("project")
            known = isinstance(project, str) and bool(project)
            # The same named blanks as every other line that prints these commands (`progress.attribute_line`,
            # the continuations): one thing is never spelt two ways.
            carry_on = (merge._the_continuation(Path(project), args.run_id) if known
                        else f'routemark delegate --project "$PROJECT_FOLDER" --after {args.run_id}')
            print(f"\nNext: name the cause from the run's record and record whose it was that the review sent "
                  f'the work back: `routemark attribute --run {args.run_id} "$WHOSE" --reason "$WHY"`. $WHOSE '
                  "stands for whose it was, one of delegate, routemark, contract or environment, and $WHY for "
                  f"what the record showed; each goes in place of its variable. {progress.category_said()}")
            print(f"Then carry the run on with what the review found: `{carry_on}`."
                  + progress.and_without_its_session(account, carry_on)
                  + ("" if known else " $PROJECT_FOLDER stands for the project's folder, and goes in place of "
                                      "the variable."))
    return 0


def _numbered(given: list[str], flag: str, example: str, of="finding") -> list[tuple[int, str]]:
    """A flag's `N:REASON` arguments as (number, reason) pairs.

    `--accept 2:the empty case cannot happen here` -> (2, "the empty case
    cannot happen here"), and `--clear-credential 1:a fixture` the same way;
    `--accept-check 2:why` too, whose number is `of` a check.
    Whether that number is a finding anybody listed is `merge`'s to say.

    The number is a plain decimal, spelt as it was printed. "01", " 1", "+1",
    "1.0" and a full-width "１" are each somebody's number for something else,
    and reading any of them as 1 would clear or accept a finding nobody chose.

    What the user typed goes through the remover before it appears in the
    message: a key on the clipboard lands where a number belongs often enough,
    and a command line that echoes it back has put it in their terminal and
    their shell history.
    """
    from . import credentials  # here, like the modules below, so one missing module is not all of them

    numbered = []
    for entry in given:
        number, _, reason = entry.partition(":")
        if not (number.isascii() and number.isdigit() and not number.startswith("0")):
            raise Problem(
                f"{flag} takes a {of}'s number and a reason, and "
                f"{credentials.redact(entry)!r} does not start with one.",
                f"Give each one as {example}.",
            )
        numbered.append((int(number), reason))
    return numbered


def _waiver(args: argparse.Namespace) -> dict | None:
    """The user's explicit, named waiver of the review, or nothing (MERGE-2, AUTO-4).

    Never implied: a name and a reason with no `--waive-review` is not a waiver,
    and is said so rather than quietly merging or quietly refusing.
    """
    if not args.waive_review:
        if args.waived_by or args.reason:
            raise Problem(
                "A name and a reason were given, but the review was not waived.",
                "Add --waive-review if you mean to waive the review, or leave both out.",
            )
        return None
    return {"by": args.waived_by or "", "reason": args.reason or ""}


def _the_review_on_the_merge(args: argparse.Namespace, say) -> None:
    """`merge --verdict`: the Controller's review recorded first, then the ordinary merge (the founder, 2026-09-25).

    The review is the record `routemark verdict` makes, through the same
    `judge.record_verdict` (JUDGE-4, JUDGE-5), and the merge path that follows
    is unchanged: it reads that record as its gate (MERGE-2). Three things stay
    out of it. A failed review is recorded with `verdict`, never on a merge. A
    review already on the tree is never replaced. And nothing is recorded, or
    merged, while a fact the review needs is missing: the command comes back
    filled in, with a variable where the missing fact goes, as `verdict` does.
    """
    from . import credentials, judge

    about_a_review = [flag for flag, given in (("--harness", args.harness), ("--model", args.model),
                                               ("--reviewer", args.reviewer), ("--finding", args.finding),
                                               ("--blocking", args.blocking)) if given]
    if args.verdict is None:
        if about_a_review:
            raise Problem(
                f"{', '.join(about_a_review)} describe{'s' if len(about_a_review) == 1 else ''} a review, but "
                "no --verdict was given, so nothing of it would be recorded. Nothing was merged.",
                "Add --verdict pass or --verdict pass-with-findings to record the review on this merge, "
                "or leave those out.")
        return
    run = judge.a_run_id(args.run_id)

    def said(flag: str, texts: list[str]) -> str:
        return "".join(f" {flag} {shlex.quote(credentials.redact(text))}" for text in texts)

    harness, model = judge._said_plainly(args.harness), judge._said_plainly(args.model)
    tree = judge._said_plainly(args.tree)
    facts = (" --harness " + judge._or_a_variable(harness, "REVIEWER_HARNESS")
             + " --model " + judge._or_a_variable(model, "REVIEWER_MODEL")
             + " --tree " + judge._or_a_variable(tree, "JUDGED_TREE")
             + said("--reviewer", [args.reviewer] if judge._said_plainly(args.reviewer) else [])
             + said("--finding", args.finding) + said("--blocking", args.blocking))
    if args.verdict == "fail":
        raise Problem(
            "A merge is not where a failed review is recorded: a result that failed its review does not "
            "merge. Nothing was recorded and nothing was merged.",
            f"Record it with `routemark verdict --run {run} fail{facts}`, then carry the run on with "
            "`routemark delegate --after` or abandon it.")
    missing = [flag for flag, given in (("--harness", harness), ("--model", model), ("--tree", tree))
               if not given]
    if missing:
        accepted = said("--accept", args.accept) + said("--accept-check", args.accept_check)
        raise Problem(
            "A verdict on a merge records the review first, and a review records three facts: the "
            "harness it ran in, the model that reviewed and the tree it read (JUDGE-5). "
            f"Here {' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} missing, so nothing was "
            "recorded and nothing was merged.",
            f"Run it again with all three: `routemark merge --run {run} --verdict {args.verdict}{facts}"
            f"{accepted}`. $REVIEWER_HARNESS, $REVIEWER_MODEL and $JUDGED_TREE stand for what was not "
            "given: the harness the review ran in, the model that reviewed, and the tree `routemark "
            "judge` reported. Put those in place of the variables, or set the variables first.")
    findings = ([{"text": text, "blocking": False} for text in args.finding]
                + [{"text": text, "blocking": True} for text in args.blocking])
    review = judge.record_verdict(run, args.verdict, args.reviewer, findings, tree=tree, harness=harness,
                                  model=model, say=say, unless_reviewed=True)
    if review is None:
        say(f"Run {run} already has the Controller's review on the tree {tree}, so nothing new was "
            "recorded: the merge goes by the review on record.")
    else:
        say(f"Recorded the review of run {run} on tree {review['tree']}: {review['verdict']}, reviewed by "
            f"{review['harness']}/{review['model']}, with {len(review['findings'])} finding(s), as "
            "`routemark verdict` would. That is what Routemark was told and is not checked.")


def _said_back(value: str) -> str:
    """Something typed, said back as one shell word: through the remover first (SAFE-4)."""
    from . import credentials

    return shlex.quote(credentials.redact(value))


def _the_merge_again(args: argparse.Namespace, tree: str | None, verdict_if_none: bool,
                     outstanding: list[int], checks: list[int] = ()) -> str:
    """The merge just asked for, filled in again with every flag that was typed (the paperwork round).

    A fact Routemark cannot know is a shell variable, never English in angle brackets. With
    `verdict_if_none`, a merge given no review gets the review form; `outstanding` are the review's
    findings that do not block and nobody accepted, each given its own `--accept` with a variable for
    the reason, and `checks` the checks that did not pass and nobody accepted, each its own
    `--accept-check` the same way: the blanks are `merge.the_words_of_a_merge`'s, the one builder.
    """
    from . import judge

    words = ["routemark", "merge", "--run", _said_back(args.run_id)]
    verdict = args.verdict or ("pass" if verdict_if_none else None)
    if verdict:
        words += ["--verdict", verdict,
                  "--harness", judge._or_a_variable(judge._said_plainly(args.harness), "REVIEWER_HARNESS"),
                  "--model", judge._or_a_variable(judge._said_plainly(args.model), "REVIEWER_MODEL")]
    if args.tree or (tree and (verdict or args.clear_credential)):
        words += ["--tree", _said_back(args.tree or tree)]
    for flag, given in (("--reviewer", [args.reviewer] if args.reviewer else []), ("--finding", args.finding),
                        ("--blocking", args.blocking), ("--accept", args.accept),
                        ("--accept-check", args.accept_check),
                        ("--clear-credential", args.clear_credential),
                        ("--cleared-by", [args.cleared_by] if args.cleared_by else [])):
        words += [part for value in given for part in (flag, _said_back(value))]
    from . import merge

    words += merge.the_words_of_a_merge(accept=[(number, None) for number in outstanding],
                                        accept_check=[(number, None) for number in checks])
    if args.waive_review:
        words += ["--waive-review"] + [part for flag, value in (("--waived-by", args.waived_by),
                                                                 ("--reason", args.reason))
                                       if value for part in (flag, _said_back(value))]
    return " ".join(words)


def _with_the_merge_again(args: argparse.Namespace, stop: Refusal) -> None:
    """MERGE-4 and MERGE-2 print the merge again, filled in, beside what they already say. Never a new stop.

    Under MERGE-2 only where the review is what stopped the merge: the line then carries what was
    typed, a blank for each finding nobody accepted and a blank for each check that did not pass.
    Where the review allowed it and a check nobody accepted stopped it, the stop's own command is
    already that merge, and nothing is added.
    """
    from . import credentials, judge, merge

    try:
        _, account = judge._read(judge.a_run_id(args.run_id))
    except Problem:
        return
    tree = (account.get("judgement") or {}).get("tree")
    tree = tree if isinstance(tree, str) else None
    if stop.requirement == "MERGE-4":
        root = shlex.quote(credentials.redact(str(account.get("project", ""))))
        stop.next_action += (
            "\nWhether to commit that work, or to stash it, merge and put it back, is the user's to choose; "
            "never do either for them. Stashing is these three commands, the user's, in this order:\n"
            f"  git -C {root} stash push --include-untracked\n"
            f"  {_the_merge_again(args, tree, False, [])}\n"
            f"  git -C {root} stash pop\n"
            "The pop meets the merged version of those same files; if git cannot put them back, it keeps "
            "the stash, and which version to keep is the user's to choose.\n"
            "Committing it instead is these two commands, the user's, with their own message in MESSAGE, "
            "and then the middle line above, the merge again:\n"
            f"  git -C {root} add --all\n"
            f'  git -C {root} commit -m "$MESSAGE"\n'
            "`add --all` takes every change and every new file in the repository; to commit only some, "
            "name them in its place.")
        return
    review = account.get("review") if isinstance(account.get("review"), dict) else None
    on_this_tree = review is not None and review.get("tree") == tree
    typed = {number for number, _ in _numbered(args.accept, "--accept", "")}
    judgement = account.get("judgement") if isinstance(account.get("judgement"), dict) else {}
    if tree is not None and merge._what_the_review_stops(
            {**account, "review": review}, judgement, [{"finding": number} for number in typed],
            {} if args.waive_review else None)[0] is None:
        # The review allows this merge, or is waived: what stopped it is a check nobody accepted, and
        # the stop's own command is already the merge as it was asked, with a blank for each.
        return
    if on_this_tree and review.get("verdict") not in ("pass", "pass-with-findings"):
        return  # a failed review: the merge again would stop the same way
    findings = (review or {}).get("findings") if on_this_tree else None
    # The numbers the stop above offers: a finding that blocks cannot be accepted, so it is never offered.
    outstanding = [number for number in merge.the_findings_that_can_be_accepted(findings) if number not in typed]
    # A check that did not pass is accepted on the same merge, unless the branch has moved: the same
    # question `merge` asked (MERGE-2). One that cannot be answered here is taken as not moved.
    try:
        moved = merge._a_move_to_catch_up_on(judge.a_run_id(args.run_id), account) is not None
    except Problem:
        moved = False
    given = {number for number, _ in _numbered(args.accept_check, "--accept-check", "", "check")}
    checks = [number for number in merge.what_a_merge_still_needs(account, judgement, moved=moved)["accept_check"]
              if number not in given]
    stop.next_action += ("\nThe merge again, once reviewed, with everything given here kept:\n"
                         f"  {_the_merge_again(args, tree, not on_this_tree, outstanding, checks)}")


def _merge(args: argparse.Namespace) -> int:
    from . import measure, merge

    quiet = _saying(args)
    _the_review_on_the_merge(args, quiet)
    try:
        return _merged(args, merge, measure, quiet)
    except Refusal as stop:
        if stop.requirement in ("MERGE-4", "MERGE-2"):
            _with_the_merge_again(args, stop)
        raise


def _merged(args: argparse.Namespace, merge, measure, quiet) -> int:
    record = merge.merge(
        args.run_id,
        accept=_numbered(args.accept, "--accept", '--accept 2:"the empty case cannot happen here"'),
        # MERGE-2, JUDGE-4: a check that did not pass, accepted by the number the judgement gave it.
        accept_check=_numbered(args.accept_check, "--accept-check",
                               '--accept-check 2:"it needs a port the sandbox keeps closed"', "check"),
        waiver=_waiver(args),
        # SAFE-4: what was cleared is said as it is cleared, by `merge` itself,
        # before it says anything merged.
        cleared=_numbered(args.clear_credential, "--clear-credential",
                          '--clear-credential 1:"a test fixture, not a key"'),
        cleared_by=args.cleared_by,
        # With --verdict, --tree is the reviewed tree first; it is a clearing's tree only beside a clearing.
        tree=args.tree if args.verdict is None or args.clear_credential else None,
        say=quiet,
        # AUTO-4: a waiver and a clearing are the user's, in person. Whether a
        # person is at a terminal is known here and nowhere else, and nothing
        # on the command line or in the environment says it instead.
        at_a_terminal=_at_a_terminal(),
    )
    if args.json:
        print(json.dumps(record))
        return 0
    # Everything that happened has already been said as it happened. What is
    # left is the one figure shown, tokens moved to the delegate's plan, set against nothing
    # (MEAS-6; the estimate is on the record and not said, the founder's 6b A of 2026-10-07) --
    # then where to look and what is kept.
    for line in measure.said_of(record["saved"]):
        print(line)
    # The project the merge landed in (what `merge` said as "in <path>"), so the line works from any
    # directory: read off the run's record, never raised over, since the merge has already landed.
    from . import credentials, waiting

    try:
        landed_in = waiting._the_record(args.run_id).get("project")
    except Problem:
        landed_in = None
    look = (f"git -C {shlex.quote(credentials.redact(landed_in))} show {record['commit']}"
            if isinstance(landed_in, str) else f"git show {record['commit']}")
    print(f"Look at it with `{look}`. The run's record stays as the track record; its working area does not.")
    return 0


def _abandon(args: argparse.Namespace) -> int:
    from . import measure, merge

    record = merge.abandon(args.run_id)
    print(f"Run {args.run_id} was abandoned at {record['at']}. Nothing of it merged, its working area "
          "is reclaimed, and its record stays.")
    # MEAS-6: an attempt that will not merge saved nothing, and the user is
    # told what the delegate used on it as well as told it is over.
    for line in measure.said_of(record["saved"]):
        print(line)
    return 0


def _clean_up(args: argparse.Namespace) -> int:
    from . import merge

    quiet = _saying(args)
    done = merge.clean_up(say=quiet)
    if args.json:
        print(json.dumps(done))
        return 0
    if done["reclaimed"] or done["removed"]:
        print(f"Reclaimed {len(done['reclaimed'])} finished run(s) and removed "
              f"{len(done['removed'])} working area(s) no run record owned.")
    return 0


def _room(size: int) -> str:
    """A number of bytes a person can read at a glance."""
    for unit, each in (("GB", 1_000_000_000), ("MB", 1_000_000), ("kB", 1_000)):
        if size >= each:
            return f"{size / each:.1f} {unit}"
    return f"{size} B"


def _disk(args: argparse.Namespace) -> int:
    from . import merge

    if args.sessions:
        return _disk_sessions(merge.sessions(), args.json)
    rows = merge.disk()
    if args.json:
        print(json.dumps(rows))
        return 0
    if not rows:
        print("Routemark is using nothing: it has kept no runs on this machine yet.")
        return 0
    from . import image

    for row in rows:
        print(f"{_room(row['bytes']):>10}  {row['runs']:4d} run(s)  {row['project']}")
        said = image.on_disk_said(row.get("image"))
        if said:
            print(said)
    print("That is the run records and the working areas under Routemark's state home. "
          "`routemark clean-up` takes back what a merged or abandoned attempt left.")
    return 0


def _disk_sessions(rows: list[dict], as_json: bool) -> int:
    """MERGE-3, Q-12: the sessions Routemark started. It shows them; it never touches them.

    Beside the harness's own delete command, its own command for that session's record
    (FIX-2), pointed at a sandboxed chain's private home while the chain's box is there. Both are
    printed and never run.

    A sandboxed chain's session lived in that private home, which went with the box when the chain
    was merged or abandoned, so for such a row there is nothing left to delete: no delete command
    is printed for it, and one sentence says why in its place (the skills audit of 2026-10-15,
    row 28, his yes). Whether a session went with the box is the ONE rule `progress` reads
    (`progress.read_command_of`: the run was sandboxed by its record, and the box is gone by the
    record), never a second reading here; a chain whose record cannot be read is shown as before.
    """
    from . import judge, progress

    for row in rows:
        chain = row["runs"][0] if row.get("runs") else None  # in chain order: the first is the chain's own id
        gone = None
        if chain is not None:
            try:
                where, account = judge._read(chain)
                _, _, gone = progress.read_command_of(chain, account, row["session"], where)
            except Problem:
                pass  # a record that cannot be read says nothing of its box: the row stands as it is
        row["read"], row["read_goes_with_the_box"] = progress.read_command_for(row["harness"], row["session"], chain)
        row["session_went_with_the_box"] = gone is not None
        if gone is not None:
            row["read"], row["forget"] = None, None
    if as_json:
        print(json.dumps(rows))
        return 0
    if not rows:
        print("Routemark has started no harness session that this machine still has a record of.")
        return 0
    for row in rows:
        line = (f"{row['harness']}  session {row['session']}  ({row['project']}): "
                f"{len(row['runs'])} run(s), last used {row['last_used']}")
        if row["copy_gone"]:
            line += "; its copy is gone"
        print(line)
        if row["read"]:
            print(f"  read it: {row['read']}"
                  + ("  (read it before merge or abandon: it goes with the box)" if row["read_goes_with_the_box"] else ""))
        if row["session_went_with_the_box"]:
            print("  its session went with the box; nothing is left to delete")
        elif row["forget"]:
            print(f"  forget it: {row['forget']}")
    print("\nThese sessions are kept by the harness, not by Routemark, and Routemark never reaches "
          "into where the harness keeps them. The delete command shown above is the harness's own; "
          "run it yourself if you want that session gone. A session can be worth keeping, because "
          "it is the record of what the delegate actually did.\n"
          "On a SANDBOXED project the harness has a private home inside the attempt's own work "
          "area, so its sessions live there: merging or abandoning that attempt takes them with "
          "everything else it reclaimed, and such a row says its session went with the box, with "
          "no delete command.")
    return 0


def _report(args: argparse.Namespace) -> int:
    """MEAS-4, MEAS-6, MEAS-7, DECIDE-3: what is already recorded on runs, said as facts. Read-only."""
    from . import report

    # MEAS-10: the window's days are read first, and a day that is not one reads nothing.
    first, last = report.window_of(args.first, args.last)
    told = report.report(Path(args.project) if args.project else None, first=first, last=last)
    if args.json:
        print(json.dumps(told))
        return 0
    for line in report.said(told):
        print(line)
    _say_if_skills_are_stale()
    _say_if_the_launcher_is_another_version(print)
    return 0


# Said by `routemark summary --org NAME`, with or without `--json`, where the name typed matches no
# project: the document for it holds no task and no direct work (`summary.holds_nothing`). The
# founder's sentence, exactly (his 2 yes of 2026-10-10), with the typed name where `{name}` stands.
# One line on the error stream, after the document, which still prints on standard output as it
# always did: nothing stops and the exit code is 0. It is the command line's and never part of the
# document, which is what would be sent; that no id is made then is `summary.document`'s own rule.
_NO_PROJECT_NAMES_THE_ORGANISATION = (
    'No finished tasks or direct work are eligible for organisation "{name}" in this document; it may still '
    "hold ended attempts' numbers or lines of runs that wait on a review or an answer. "
    'A project names its organisation with the line org = "{name}" at the top of its '
    "routemark.toml, above [checks].")


def _summary(args: argparse.Namespace) -> int:
    """TEAM-1: one read-only document of this machine's facts, built where the console's copy is. With
    `--org`, the document for that organisation, which makes the machine's id where the home has none
    and the document holds something. Where it holds nothing, that is said in one line on the error
    stream: the typed name is something typed, so the line goes out as data through the one door
    (`progress._as_data` with no cut: the remover over the whole line, and a line break in the name
    written as a visible escape, so one line stays one line)."""
    from . import progress, summary

    told = summary.document(args.org)
    print(json.dumps(told, indent=None if args.json else 2))
    if args.org is not None and summary.holds_nothing(told["tasks"], told["direct"]):
        print(progress._as_data(_NO_PROJECT_NAMES_THE_ORGANISATION.format(name=args.org), None), file=sys.stderr)
    return 0


def _console(args: argparse.Namespace) -> int:
    """CON-1: the local console. It serves until told to end: Ctrl-C, or the terminal closing."""
    from . import console

    return console.serve(lambda message: print(message, flush=True), open_browser=not args.no_open)


def _say_if_skills_are_stale() -> None:
    """SKILL-6: one line, with the command, when the shipped copy is not this version's. Says; never stops."""
    from . import skills

    line = skills.copy_is_stale()
    if line:
        print()
        print(line)


def _say_if_the_launcher_is_another_version(say) -> None:
    """DELEG-10 (the founder, 2026-09-29): a launcher of another version is said here, not first at `delegate`."""
    from . import launcher

    line = launcher.said_of_another_version()
    if line:
        say("")
        say(line)


def _at_a_terminal() -> bool:
    return sys.stdin is not None and sys.stdin.isatty()


def _ask(question: str, default: str) -> str | None:
    # A closed input (Ctrl-D) is no answer, as Return is: the default stands, and nothing is made without a yes.
    return (_typed_answer(f"{question} [{default}] ") or "").strip() or None


def _a_yes(question: str) -> bool:
    """Whether the person typed yes. A closed input (Ctrl-D) is never a yes (`_typed_answer`)."""
    return (_typed_answer(question) or "").strip().lower() in ("y", "yes")


def _project_add(args: argparse.Namespace) -> int:
    # One question. The founder removed `autonomy` on 2026-09-21 (the 1b sitting, question 6): how
    # far work goes without the user is agreed with the Controller, not here. And the data policy is
    # not asked (F8, decision 3 option A, 2026-09-25): this version honours one, so it is written
    # and said, and --data-policy stays for whoever means another.
    given = {"containment": args.containment, "data_policy": args.data_policy}
    asking = _at_a_terminal() and not args.yes
    # A project already added is told so in place of the plan, and that is not a stop (the founder,
    # 2026-10-09): nothing is asked, created or written. The stops `preview` makes are still said first.
    # An option typed here that the file does not hold is said not applied, in one more sentence each.
    already = project.already_added(Path(args.directory), **given)
    if asking and given["containment"] is None and already is None:
        given["containment"] = _ask("What may a delegate reach: open, sandboxed or image?",
                                    project.DEFAULTS["containment"])
    shown = project.preview(Path(args.directory), **given)
    if already is not None:
        print(already)
        return 0
    print(f"Adding this project creates one file, {shown['file']}:\n")
    print(shown["content"])
    for note in shown["notes"]:
        print(note)
    policy = given["data_policy"] or project.DEFAULTS["data_policy"]
    print(f"data_policy is {json.dumps(policy)}: any policy but {json.dumps(project.DEFAULTS['data_policy'])} "
          "is refused when work starts, and data policies come with team licences.")
    if (given["containment"] or project.DEFAULTS["containment"]) == "sandboxed":
        # Charter principle 3: what sandboxed does and does not cover is SAID when it is chosen,
        # before the file is agreed. The words live beside the profile they describe. Each harness
        # on this machine is asked what it must reach from inside, so the files a delegate will be
        # able to read are named here and not discovered later.
        from . import harnesses, sandbox

        reaches = {}
        for adapter in harnesses.adapters():
            found = adapter.look()
            if found is not None:
                asks = getattr(adapter, "inside_a_sandbox", None)
                reaches[adapter.NAME] = asks(found["executable"]) if asks else None
        for line in sandbox.what_is_said(reaches):
            print(line)
    if asking:
        agreed = _a_yes("Create it? [y/N] ")
    else:
        agreed = args.yes
    if agreed:
        project.create(Path(args.directory), **given)
        print(f"Created {shown['file']}.")
    elif not asking:
        print("Nothing was created. Run this again with --yes to create it.")
    return 0


def _skills_install(args: argparse.Namespace) -> int:
    from . import skills

    say = _saying(args)
    asking = _at_a_terminal() and not args.yes
    say("Routemark keeps one copy of each skill and links it into every Controller it can see "
        "on this machine. This is what that would do:")
    done = skills.install(
        agree=(lambda: _a_yes("Make the link(s)? [y/N] "))
        if asking else args.yes,
        say=say,
    )
    _say_if_the_launcher_is_another_version(say)
    if args.json:
        print(json.dumps(done))
    return 0


def _skills_remove(args: argparse.Namespace) -> int:
    from . import skills

    say = _saying(args)
    asking = _at_a_terminal() and not args.yes
    say("These are the links Routemark made. Taking them away leaves every skill where it is:")
    done = skills.remove(
        agree=(lambda: _a_yes("Take them away? [y/N] "))
        if asking else args.yes,
        say=say,
        name=args.name,
    )
    if args.json:
        print(json.dumps(done))
    return 0


def _skills_check(args: argparse.Namespace) -> int:
    from . import skills

    report = skills.check(Path(args.path))
    if args.json:
        print(json.dumps(report))
    else:
        for fault in report["failures"]:
            print(f"{fault['file']}:{fault['line']}: {fault['text']}")
            print(f"  {fault['why']}")
        if not report["failures"]:
            print(f"{report['checked']} command line(s) in {len(report['skills'])} skill(s) read. "
                  "Every one names a command and options Routemark's command line has.")
    if report["failures"]:
        raise Problem(
            f"{len(report['failures'])} line(s) name something Routemark's command line does not "
            "have, or put a command that is the user's to run where the Controller would run it.",
            "Fix the lines above and run this again. `routemark --help` lists every command, and each "
            "command's own --help its options (`routemark merge --help`, say).",
        )
    return 0


def _task_marks(command: argparse.ArgumentParser) -> None:
    """The optional marks a task carries (MEAS-7, Q-17). Every one of them may be left out.

    `--estimate` is taken as text rather than as a number, so that "0", "-5" and
    "1.5" each come back as a plain sentence about what an estimate is, instead
    of the command line rejecting its own arguments. `--kind` is free text and
    is never checked against a list.
    """
    command.add_argument("--began", metavar="TIME",
                         help="when you started on this task (choosing it, writing it), as ISO 8601, "
                              "before this command runs. The Controller's usage for the task counts "
                              "from the earlier of this and the turn that wrote the task; left out, from that "
                              "turn, else from here")
    command.add_argument("--estimate", metavar="TOKENS",
                         help="what the task would cost your plan through your own subagent, in fresh "
                              "tokens: input + output + cache writes, not cache reads. Recorded "
                              "before the work starts, kept on the run's record and in --json, and "
                              "not shown: nothing is set against it")
    command.add_argument("--kind", metavar="LABEL",
                         help="a short label for the kind of work, in your own words. The report's "
                              "track record, which this machine builds from its own delegated work, "
                              "is also broken down by it")


_NO_JUDGE = ("stop short of judging: a run that ended having done work is judged here by default, and "
             "what `routemark judge` prints follows the run's facts; with this, the `routemark judge` "
             "line is printed instead, to run when you choose")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="routemark", description=__doc__)
    # INST-1: the version is read off the installed package's own metadata, not
    # written a second time here, so the two can never say different things. A
    # flag, not a subcommand: it says what is installed regardless of what else
    # the command line was asked to do, the way --help does.
    # Every command builds this parser, so a source tree with no installed
    # metadata (a bare checkout run with PYTHONPATH=src) must not traceback here.
    try:
        installed = importlib.metadata.version("routemark")
    except importlib.metadata.PackageNotFoundError:
        installed = "unknown (a source tree, not an installed package)"
    parser.add_argument("--version", action="version", version=installed)
    commands = parser.add_subparsers(dest="command", required=True)

    home = commands.add_parser("home", help="say where Routemark keeps its state")
    home.add_argument("--json", action="store_true")
    home.set_defaults(run=_home)

    found = commands.add_parser("discover", help="what has worked here, then what is on this machine")
    found.add_argument("--project", help="also say what worked on this project, and which remembered delegate "
                                          "`routemark delegate` takes on it; never guessed")
    found.add_argument("--models", metavar="PROVIDER",
                       help="list the models each harness's own list names for this one provider")
    found.add_argument("--json", action="store_true")
    found.set_defaults(run=_discover)

    # FIX-4. Said the same way twice on purpose: once in the list of commands,
    # once at the top of `routemark try --help`, because what it costs is the
    # thing a person most needs to know before running it.
    what_a_trial_is = ("ask a harness for a one-word reply, to check a provider and model name "
                       "before a delegation relies on it. It calls the provider, so it costs one "
                       "short prompt. Nothing in Routemark requires it or runs it")
    tried = commands.add_parser("try", help=what_a_trial_is, description=what_a_trial_is)
    tried.add_argument("--harness", required=True, help="the harness to ask; never guessed")
    tried.add_argument("--provider", required=True, help="the provider, as the harness names it")
    tried.add_argument("--model", required=True,
                       help="the model's name without the provider, as `routemark discover --models PROVIDER` "
                            "prints it (`k3`, not `kimi-code-plan-global/k3`)")
    tried.add_argument("--effort", metavar="LEVEL", help=_EFFORT)
    tried.add_argument("--project", help="a project whose file says it is not open: the trial then goes through "
                                          "Routemark's proxy for API keys, as its delegations do, and says whether "
                                          "the request came through it; never guessed")
    tried.add_argument("--json", action="store_true")
    tried.set_defaults(run=_try)

    projects = commands.add_parser("project", help="projects Routemark works on")
    project_commands = projects.add_subparsers(dest="project_command", required=True)
    add = project_commands.add_parser("add", help="show what adding a project creates, then create it")
    add.add_argument("directory", help="the project's git repository; never guessed from where you are")
    add.add_argument("--yes", action="store_true", help="create it without asking")
    add.add_argument("--containment", choices=project.CONTAINMENT,
                     help="what a delegate can reach: open, the default, where it can see what you can "
                          "see; sandboxed, where it can change only its own private copy; or image, where it "
                          "runs in a container from an image and can change only its own private copy")
    add.add_argument(
        "--data-policy",
        help='where this project\'s data may go. "unrestricted" is the only value this version honours, '
             "and the one written when this is left out; Routemark will not run a project with another "
             "value (POL-1)",
    )
    add.set_defaults(run=_project_add)

    # The founder, 2026-10-07. Said the same way twice, as `try` is: in the list of commands, and at
    # the top of its own help.
    what_checks_is = ("run this project's checks now, as they stand, where a judgement will run them: inside "
                      "Routemark's sandbox on a sandboxed project, each in a fresh container of its image on an "
                      "image project, in the open on an open one. They run on the "
                      "project's HEAD commit, with no delegation and no run. Nothing requires it, and it "
                      "records nothing")
    checked = commands.add_parser("checks", help=what_checks_is, description=what_checks_is)
    checked.add_argument("--project", required=True, help="the project's directory; never guessed")
    checked.add_argument("--json", action="store_true")
    checked.set_defaults(run=_checks)

    taught = commands.add_parser("skills", help="the skills Routemark keeps, and the Controller "
                                                "that reads them")
    skill_commands = taught.add_subparsers(dest="skills_command", required=True)
    put = skill_commands.add_parser("install", help="show what would be linked into the "
                                                    "Controller, then link it")
    put.add_argument("--yes", action="store_true", help="make the links without asking")
    put.add_argument("--json", action="store_true")
    put.set_defaults(run=_skills_install)
    took = skill_commands.add_parser("remove", help="take away the links Routemark made, or one skill's "
                                                    "alone. The skills themselves stay")
    took.add_argument("name", nargs="?", default=None,
                      help="one skill's folder name (shipped, your own or the organisation's, org-northwind "
                           "say): only its links go")
    took.add_argument("--yes", action="store_true", help="take them away without asking")
    took.add_argument("--json", action="store_true")
    took.set_defaults(run=_skills_remove)
    read = skill_commands.add_parser("check", help="read a skill and say where it names a "
                                                   "command or option Routemark does not have")
    read.add_argument("path", help="a skill's directory, or a directory of skill directories")
    read.add_argument("--json", action="store_true")
    read.set_defaults(run=_skills_check)

    hand = commands.add_parser("delegate", help="hand one task to a delegate harness, which works in a "
                                                "private copy; a run that did work is then judged")
    hand.add_argument("--project", required=True, help="the project's directory; never guessed")
    hand.add_argument("--task", metavar="FILE",
                      help="the task, in a file: plain text holding the task in your own words, or a "
                           "contract named .toml, with task = \"...\" and scope, acceptance or "
                           "allowed when you want them. With --after it is the earlier run's "
                           "unless given")
    hand.add_argument("--after", metavar="RUN",
                      help="carry on from this run: the delegate is given its review's findings, or, "
                           "with --instruction, your new instruction (for a run stopped by hand, or in front "
                           "of the findings), and continues the same session where the harness can, "
                           "unless --new-session is given")
    hand.add_argument("--new-session", action="store_true",
                      help="with --after, start a new harness session in the same private copy instead of "
                           "continuing the last one: the delegate is given the findings, or your instruction, "
                           "and what the last attempt changed, and reads the task again. Left out, the session "
                           "is continued where the harness can. Which was taken is on the run as new_session")
    hand.add_argument("--instruction", metavar="FILE",
                      help="with --after, carry on a run that was stopped by hand (routemark stop, or Ctrl-C "
                           "at the delegate), or add to a review's findings: a file holding your new "
                           "instruction as plain text, which the delegate is given before the findings and "
                           "the task. A file, not the words themselves, because a command line "
                           "is readable by every user of the machine")
    hand.add_argument("--harness", help="with --provider and --model, all three or none: left out, the "
                                        "last combination that worked on this project, else on this "
                                        "machine; with --after, that run's")
    hand.add_argument("--provider", help="as for --harness")
    hand.add_argument("--model", help="as for --harness")
    hand.add_argument("--effort", metavar="LEVEL",
                      help=_EFFORT + ". With --after, that run's unless given again; with none of "
                           "--harness/--provider/--model, the level of the combination that worked here unless "
                           "given, when it applies to that combination")
    hand.add_argument("--json", action="store_true")
    hand.add_argument("--hidden", help="checks the delegate is never shown, run on the judged "
                                       'tree: a .toml file holding commands = ["..."], at the top or under '
                                       "[checks] as the project file has it; or a script (any other name), "
                                       "run by its #! line (sh, bash, zsh or python), else python3 for .py, "
                                       "else /bin/sh. A checks file whose name does not end .toml is "
                                       "refused: rename it and give it again")
    hand.add_argument("--controller", metavar="NAME",
                      help="the Controller starting this run, in its own words, recorded so the run "
                           "can be traced afterwards. Left out, Routemark asks the machine "
                           "which Controller it shows; 'not known' is a real answer")
    hand.add_argument("--wait-up-to", metavar="DURATION",
                      help="with Routemark's launcher only: return after this long (540, 540s, 9m, 1h) "
                           "with the run still going, its facts and the exact `routemark wait` line; exit 3. "
                           "No default: left out, this command waits until the run ends")
    hand.add_argument("--wake", action="store_true",
                      help="with Routemark's launcher and a Codex Desktop Controller (--controller codex): the "
                           "launcher sends one message into the chat that asked when the delegate asks a "
                           "question or the run ends, and this command returns at once, exit 3. Where it cannot "
                           "be set up, it says why in one line and waits as it does without the flag")
    hand.add_argument("--budget", metavar="TOKENS", type=int,
                      help="a budget in the delegate's own tokens (input, output and reasoning; never cache "
                           "reads), no default: at the first harness step past it the harness is stopped and "
                           "the run is held, never killed, judgeable as it stands; exit 3, with the commands to "
                           "approve more or stop it with a reason. Left out, nothing holds. With --after, "
                           "carries a held run on, read against that attempt's own log from zero")
    hand.add_argument("--no-judge", action="store_true", help=_NO_JUDGE)
    _task_marks(hand)

    def _delegate_with_a_run_to_carry_on(args: argparse.Namespace) -> int:
        # DELEG-8: a new session is a way of carrying a run on, so without --after it is argparse's
        # own error, before anything is kept: no Refusal and no Problem of Routemark's.
        if args.new_session and not args.after:
            hand.error("--new-session carries an earlier run on: give it with --after RUN")
        return _delegate(args)

    hand.set_defaults(run=_delegate_with_a_run_to_carry_on)

    # DELEG-10: Routemark's launcher, so a delegate is not the Controller's child.
    starter = commands.add_parser("launcher", help="Routemark's launcher: a background service that launchd "
                                                   "keeps running, which starts each delegate for Routemark "
                                                   "instead of the Controller. Installing it asks you first")
    starter_commands = starter.add_subparsers(dest="launcher_command", required=True)
    put_in = starter_commands.add_parser("install", help="show what the launcher creates, then, on "
                                                         "your yes, register it with launchd")
    put_in.set_defaults(run=_launcher_install)
    took_out = starter_commands.add_parser("remove", help="stop the launcher and delete what install "
                                                          "made. Running delegates are left alone")
    took_out.set_defaults(run=_launcher_remove)
    serving = starter_commands.add_parser("serve", help="the launcher itself, as launchd runs it")
    serving.set_defaults(run=_launcher_serve)

    mine = commands.add_parser("direct", help="work the Controller does itself, recorded as a run so "
                                              "what it costs is measured: the baseline the report "
                                              "sets beside delegated tasks")
    direct_commands = mine.add_subparsers(dest="direct_command", required=True)
    opened = direct_commands.add_parser("begin", help="start recording a piece of work you are "
                                                      "doing yourself")
    opened.add_argument("--project", required=True, help="the project's directory; never guessed")
    opened.add_argument("--json", action="store_true")
    # No --estimate: an estimate is set against what delegating cost (MEAS-7),
    # and doing the work yourself saves nothing to set it against.
    opened.add_argument("--kind", metavar="LABEL",
                        help="a short label for the kind of work, in your own words, recorded "
                             "on the run (Q-17)")
    opened.add_argument("--controller", metavar="NAME",
                        help="the Controller doing the work, in its own words, as for `delegate`. "
                             "Recorded as said; left out, none is recorded and none is guessed")
    opened.set_defaults(run=_direct_begin)
    closed = direct_commands.add_parser("end", help="record that you have finished, and what that "
                                                    "work cost")
    closed.add_argument("--run", dest="run_id", required=True,
                        help="the run id, which `direct begin` says")
    closed.add_argument("--json", action="store_true")
    closed.set_defaults(run=_direct_end)

    going = commands.add_parser("progress", help="how a run is going, or how it went: facts only. "
                                                 "It never locks, signals or stops a run")
    going.add_argument("--run", dest="run_id", required=True,
                       help="the run id, which `delegate` prints first")
    going.add_argument("--json", action="store_true")
    going.set_defaults(run=_progress)

    waited = commands.add_parser("wait", help="wait on a run until it ends, or up to a bound, without "
                                              "signalling it. It prints nothing until it returns, then "
                                              "judges a run that did work, unless --no-judge")
    waited.add_argument("--run", dest="run_id", required=True, action="append",
                        help="the run id, which `delegate` prints first; give it once for each run to wait on "
                             "several, and the wait returns for the first that needs you")
    waited.add_argument("--wait-up-to", metavar="DURATION",
                        help="return after this long (540, 540s, 9m, 1h) with the run still going; exit 3. "
                             "No default: left out, it waits until the run ends or its process is gone")
    waited.add_argument("--no-judge", action="store_true", help=_NO_JUDGE)
    waited.add_argument("--json", action="store_true")
    waited.set_defaults(run=_wait)

    live = commands.add_parser("runs", help="every run Routemark started that has not finished, and "
                                            "what waits on your decision. For each: its project, "
                                            "harness, provider, model, start, and whether its process "
                                            "is alive ('cannot tell' is a real answer). Read-only")
    live.add_argument("--json", action="store_true")
    live.set_defaults(run=_runs)

    stopping = commands.add_parser(
        "stop", help="stop a running attempt: signals only the process Routemark started for it, "
                     "and records who stopped it. Nothing stops a run except a person, or the budget "
                     "the Controller gave it (DELEG-11)")
    stopping.add_argument("--run", dest="run_id", required=True,
                          help="the run id, which `delegate` prints first")
    stopping.add_argument("--by", help="who decided to stop it (the Controller, unless you say; "
                                       "pass the user's name when it is the user's decision)")
    stopping.add_argument("--json", action="store_true")
    stopping.set_defaults(run=_stop)

    answering = commands.add_parser(
        "answer", help="answer a question a running delegate asked, from a file: writes the answer where "
                       "the delegate looks for it, and nothing else. Never stops or starts anything")
    answering.add_argument("--run", dest="run_id", required=True,
                           help="the run id, which `delegate` prints first")
    answering.add_argument("--question", required=True,
                           help="the question's number, which `routemark progress --run ID` shows beside it")
    answering.add_argument("--answer", required=True,
                           help="a file holding your answer, as plain text: a file, because a command line "
                                "can be read by every user of the machine")
    answering.add_argument("--json", action="store_true")
    answering.set_defaults(run=_answer)

    blame = commands.add_parser("attribute", help="say whose a failed attempt, or one its review sent back, was")
    blame.add_argument("--run", dest="run_id", required=True, help="the run id, which `delegate` prints first")
    blame.add_argument("attribution", metavar="WHOSE",
                       help="delegate, routemark, contract or environment. Anything else is said "
                            "plainly rather than guessed at")
    blame.add_argument("--reason", required=True, help="what the kept output showed")
    blame.add_argument("--by", help="who read it and decided (the Controller, unless you say)")
    # TEAM-1 format 5 (the founder's yes of 2026-10-18): one of five words and nothing else, which the
    # command line itself holds it to, as `--containment` is held at `project add`. Optional.
    blame.add_argument("--category", choices=state.RECORD_KINDS["runs"]["category"],
                       help="what kind of miss it was, one of tests-missing, wrong-file-touched, "
                            "did-not-run-the-check, did-not-follow-the-task or other (other when none fits). "
                            "Optional; it is sent to your organisation where the project names one, and the "
                            "reason is not")
    blame.set_defaults(run=_attribute)

    weigh = commands.add_parser("judge", help="capture a run's result as one exact tree and run every check "
                                              "on that tree")
    weigh.add_argument("--run", dest="run_id", required=True, help="the run id, which `delegate` prints first")
    weigh.add_argument("--json", action="store_true")
    weigh.set_defaults(run=_judge)

    said = commands.add_parser("verdict", help="record who reviewed the captured tree and what they decided")
    said.add_argument("--run", dest="run_id", required=True, help="the run id, which `delegate` prints first")
    said.add_argument("verdict", choices=("pass", "pass-with-findings", "fail"))
    said.add_argument("--harness", help="the harness the reviewer ran in. Every review records it as "
                                        "a fact, as a run records the delegate's (JUDGE-5). Left out, "
                                        "nothing is recorded and the command is printed back for you "
                                        "to complete")
    said.add_argument("--model", help="the model that reviewed, recorded the same way. Routemark "
                                      "records what it is told and proves none of it")
    said.add_argument("--reviewer", help='an optional note beside those two facts, for example '
                                         '"the Controller, reading it a second time"')
    said.add_argument("--tree", required=True, help="the tree the reviewer reviewed, as `judge` reported it: "
                                                    "a verdict belongs to one exact tree")
    said.add_argument("--adversarial", action="store_true",
                      help="record this as an adversarial review, a second review the user may ask for. "
                           "It is kept beside the Controller's review and never replaces it. Without "
                           "this flag a verdict IS the Controller's review, the one a merge needs: a "
                           "merge never reads an adversarial review (JUDGE-5)")
    said.add_argument("--finding", action="append", default=[], help="a finding that does not block a merge")
    said.add_argument("--blocking", action="append", default=[], help="a finding that blocks a merge")
    said.add_argument("--json", action="store_true")
    said.set_defaults(run=_verdict)

    land = commands.add_parser("merge", help="merge exactly the tree that was judged")
    land.add_argument("--run", dest="run_id", required=True, help="the run id, which `delegate` prints first")
    land.add_argument("--accept", action="append", default=[], metavar="N:REASON",
                      help="accept one finding that does not block a merge, with a reason (JUDGE-4)")
    land.add_argument("--accept-check", action="append", default=[], metavar="N:REASON",
                      help="accept one check that did not pass on the judged result, by the number `judge` "
                           "gave it (the project's checks first, then the hidden ones), with a reason "
                           "(MERGE-2, JUDGE-4). Until each one is, nothing merges: a passed review does "
                           "not cover it, and neither does a waiver. Not needed after the branch moved: "
                           "the combined tree's checks must all pass")
    land.add_argument("--clear-credential", action="append", default=[], metavar="N:REASON",
                      help="clear one credential finding of the judged result, by the number `judge` "
                           "gave it, with a reason (SAFE-4). Needs --cleared-by, and every finding has "
                           "to be cleared for the merge to go on. It clears that finding and nothing "
                           "else: the review still has to pass or be waived. The user's own, in person: "
                           "it works only when run by a person at a terminal")
    land.add_argument("--cleared-by", help="who is clearing those credential findings, by name")
    land.add_argument("--tree", help="the tree whose numbered findings you read, as `judge` reported "
                                     "it. Required with --clear-credential: a result captured again "
                                     "is scanned again, and its findings are numbered afresh")
    land.add_argument("--waive-review", action="store_true",
                      help="merge without a passed review. It waives the review and nothing else: "
                           "the credential checks still hold, and what merges is still exactly what "
                           "was judged (MERGE-1). The user's own, in person: "
                           "it works only when run by a person at a terminal")
    land.add_argument("--waived-by", help="who is waiving the review, by name")
    land.add_argument("--reason", help="why the review is being waived")
    # The founder, 2026-09-25: the Controller's review given on the merge itself. Recorded first,
    # exactly as `routemark verdict` records it, and then the merge goes by it as by any review.
    land.add_argument("--verdict", choices=("pass", "pass-with-findings", "fail"),
                      help="record the Controller's review first, as `routemark verdict` would, then "
                           "merge by it: pass or pass-with-findings, with --harness, --model and --tree. "
                           "A failed review is recorded with `routemark verdict`, never here, and a "
                           "review already on the tree is never replaced")
    land.add_argument("--harness", help="with --verdict: the harness the reviewer ran in. Every review "
                                        "records it as a fact (JUDGE-5)")
    land.add_argument("--model", help="with --verdict: the model that reviewed. Every review records "
                                      "it as a fact (JUDGE-5)")
    land.add_argument("--reviewer", help="with --verdict: an optional note beside those two facts")
    land.add_argument("--finding", action="append", default=[],
                      help="with --verdict: a finding that does not block a merge")
    land.add_argument("--blocking", action="append", default=[],
                      help="with --verdict: a finding that blocks a merge")
    land.add_argument("--json", action="store_true")
    land.set_defaults(run=_merge)

    dropped = commands.add_parser("abandon", help="end an attempt that will not merge, and reclaim it")
    dropped.add_argument("--run", dest="run_id", required=True, help="the run id, which `delegate` prints first")
    dropped.set_defaults(run=_abandon)

    tidy = commands.add_parser("clean-up", help="reclaim what merged and abandoned attempts left behind")
    tidy.add_argument("--json", action="store_true")
    tidy.set_defaults(run=_clean_up)

    room = commands.add_parser("disk", help="what Routemark is using, per project")
    room.add_argument("--sessions", action="store_true",
                      help="the harness sessions Routemark started, and each one's own delete "
                           "command, for you to run (MERGE-3, Q-12). Routemark never deletes one")
    room.add_argument("--json", action="store_true")
    room.set_defaults(run=_disk)

    told = commands.add_parser("report", help="your Controller's own cost of delegating per merged task (Claude's, Codex's, or both, "
                                              "named in the report) beside the measured baseline, what the "
                                              "delegates used, and whose the failures and the work sent back "
                                              "were. Read off the run records and the Controller "
                                              "sessions they name; read-only")
    told.add_argument("--project", help="one project's own record; left out, the whole machine's")
    told.add_argument("--json", action="store_true")
    told.add_argument("--from", dest="first", metavar="DAY",
                      help="the first day to count, written YYYY-MM-DD: only the tasks that closed on or "
                           "after it are counted")
    told.add_argument("--to", dest="last", metavar="DAY",
                      help="the last day to count, written YYYY-MM-DD: only the tasks that closed on or "
                           "before it are counted")
    told.set_defaults(run=_report)

    what_the_summary_is = ("one read-only document of this machine's facts: run ids, "
                           "project names (each the name its own file gives it, else its last folder alone, "
                           "never a path; two that share a last folder are numbered), harness, provider, "
                           "model, what each delegate used, "
                           "your Controller's own usage per task with its cost of delegating inside it, outcomes, "
                           "attempts, attributions, timings, "
                           "verdicts, whether each credential scan was clean, the Controller that started each "
                           "task, the harness's own version, and for a task that merged the facts of its merge: "
                           "its own commit, the commit it was merged on top of, the judged tree's hash, each "
                           "check by its number as passed, did not pass or could not run, whether the combined "
                           "tree's checks passed where the branch had moved, and whether the review was "
                           "waived, a check accepted or a credential finding cleared; never a check's command "
                           "or what it printed, a reason, a finding or a name typed with one. Never the task text (unless "
                           "the project's own file says task_text_in_summary = true), the contract, file "
                           "names, diffs, questions or logs; a task's kind is a hash of its label without that "
                           "line. It also says its format's number, the Routemark version that made it, when "
                           "it was made, the organisation it is for and this machine's id. Without --org it "
                           "is the whole machine's document, every project on it, to read here. With --org "
                           "NAME it is the document for that organisation's record: narrowed to the projects "
                           "whose own file names that organisation, with every total counted again over "
                           "those projects alone. Under attempts, each document also holds the numbers of "
                           "every attempt in its projects that has ended, finished or not, and nothing else "
                           "of it: never its task's outcome, verdicts, attribution, person or text. Under "
                           "waiting, each document holds one line for each thing the latest attempt of an "
                           "unfinished task waits on, a verdict on its judged result or an answer to a question "
                           "its delegate asked: the run id, the project's name, the task's person, the "
                           "Controller that started it, which of the two it waits on and since when; never a "
                           "question's words, and nothing of the result. The "
                           "console serves the whole machine's document at "
                           "/api/summary. "
                           "Nothing is written but this machine's id: a small file in Routemark's home, made "
                           "the first time a document for an organisation that a project on this machine "
                           "names is asked for")
    summed = commands.add_parser("summary", help=what_the_summary_is, description=what_the_summary_is)
    summed.add_argument("--json", action="store_true", help="the document on one line; without it, laid out")
    summed.add_argument("--org", metavar="NAME",
                        help="the document for that organisation, which is what would be sent to it: only the "
                             "projects whose own file says org = \"NAME\", the name exactly as written. A "
                             "project that names another organisation, or none, is not in it. Where no "
                             "project names it the document is empty, one line on the error stream says so, "
                             "and no id is made")
    summed.set_defaults(run=_summary)

    what_the_console_is = ("a local page in your browser: what is waiting on you, what is running, what "
                           "finished, and the track record. Organisation connections can be added or removed here. When you open This machine it "
                           "also asks your harnesses and Controllers what they are. It ends with this terminal "
                           "(Ctrl-C)")
    # F9: `routemark console` can only say that its browser handler ran, never
    # that the address reached the browser the user reads Routemark in -- on
    # a machine whose DEFAULT browser is a different one, the address goes
    # there instead and is refused as already spent. Set BROWSER to choose.
    shown = commands.add_parser(
        "console", help=what_the_console_is, description=what_the_console_is,
        epilog="The one-time address is handed to whatever `webbrowser.open` opens, which on this "
               "machine is its DEFAULT browser unless the BROWSER environment variable says "
               'otherwise. To choose Safari, for example: `BROWSER="open -a Safari %s" '
               'routemark console`.')
    shown.add_argument("--no-open", action="store_true",
                       help="hand the address to no browser: print it, to paste into the one you want")
    shown.set_defaults(run=_console)
    return parser


def main(argv: list[str] | None = None) -> int:
    typed = list(sys.argv[1:] if argv is None else argv)
    args = _parser().parse_args(typed)
    try:
        result = args.run(args)
        if result == 0 and args.run in (_merge, _abandon, _attribute, _verdict):
            from . import organisations

            organisations.trigger()
        return result
    # SAFE-4: a complaint often names what was typed (a path that is not there),
    # and a key pasted into the wrong flag is something that was typed. Every
    # Problem and every Refusal is put into words by `_as_said`, here and in
    # `_judged_here`, so the remover stands there and not at each of the places
    # one is raised.
    except Held as held:
        # DELEG-11: a run held at its budget, said through the one remover like any stop, and exit 3
        # (`waiting.EXIT_STILL_RUNNING`'s number): not 0, it did not finish; not 1, it did not fail.
        from .waiting import EXIT_STILL_RUNNING

        print(_as_said(held, _the_command_again(typed)), file=sys.stderr)
        return EXIT_STILL_RUNNING
    except Problem as problem:
        print(_as_said(problem, _the_command_again(typed)), file=sys.stderr)
        return 2
    except Refusal as refusal:
        print(_as_said(refusal, _the_command_again(typed)), file=sys.stderr)
        return 1


def _the_command_again(typed: list[str]):
    """What fills a stop's place for "the same command again" (`errors.the_same_command`): the command as typed.

    Shell-quoted, after `routemark`, and only where it can be run as printed. Not when the command read
    something through standard input or a pipe (`--task /dev/stdin`): a printed line cannot carry what
    came in that way, so it is said, not printed. Shown, but never as runnable, when the remover changes
    it: what is printed is then not what was typed. Less a flag only when argparse reads what is left as
    it read the whole, less that flag; otherwise said in words. Whatever this returns goes through
    `_as_said`'s one remover with the rest of the stop's words (SAFE-4).
    """
    import os
    import stat

    from . import credentials

    def came_in_on_a_pipe(word: str) -> bool:
        given = word.partition("=")[2] if word.startswith("--") else word
        if given == "/dev/stdin" or given.startswith(("/dev/fd/", "/proc/self/fd/")):
            return True
        try:
            return stat.S_ISFIFO(os.stat(given).st_mode)
        except (OSError, ValueError):
            return False

    def again(without: str | None) -> str:
        plainly = "the same command again" + (f" without `{without}`" if without else "")
        words = _without_the_flag(typed, without) if without else list(typed)
        if words is None:
            return plainly
        piped = [word for word in words if came_in_on_a_pipe(word)]
        if piped:
            return (f"{plainly}, given the same standard input (it is not printed here: it read "
                    f"`{shlex.quote(piped[0])}`, and a printed command line cannot carry what came in that way)")
        as_typed = shlex.join(["routemark", *words])
        as_said = credentials.redact(shlex.join(["routemark", *(credentials.redact(word) for word in words)]))
        if as_said != as_typed:
            return (f"`{as_said}` with what was typed put back where it says {credentials.REMOVED} (as printed "
                    "it is not what was typed: Routemark never prints something shaped like a credential)")
        return f"`{as_typed}`"

    return again


def _without_the_flag(typed: list[str], flag: str) -> list[str] | None:
    """The command as typed less `flag` and its value, or None when that cannot be told for certain."""
    import contextlib
    import io

    kept, value_next = [], False
    for number, word in enumerate(typed):
        if value_next:
            value_next = False
            continue
        if word == "--":
            kept += typed[number:]
            break
        name, equals, _ = word.partition("=")
        if word.startswith("--") and len(name) > 2 and flag.startswith(name):  # argparse takes a prefix
            value_next = not equals
            continue
        kept.append(word)

    def read(words: list[str]) -> dict | None:
        try:
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                return vars(_parser().parse_args(words))
        except SystemExit:
            return None

    whole, less = read(typed), read(kept)
    name = flag.lstrip("-").replace("-", "_")
    if whole is None or less is None or less.get(name) is not None:
        return None
    for reading in (whole, less):
        reading.pop(name, None)
        # The handler is not something argparse read from the words, and since the `delegate` parser's
        # is a closure made anew on every parse (`--new-session` without `--after`), the two would never
        # compare equal with it in (the join of b33, 2026-10-13).
        reading.pop("run", None)
    return kept if whole == less else None


def _as_said(stop: Problem | Refusal, again=None) -> str:
    """A Problem or a Refusal in the one form it is said in, through the remover (SAFE-4).

    `again` fills the stop's place for the same command (`_the_command_again`); without it, that
    place reads as its plain words.
    """
    from . import credentials, errors

    stop.next_action = errors.filled_in(stop.next_action, again)
    if isinstance(stop, Refusal):
        return credentials.redact(f"Routemark stopped ({stop.requirement}): {stop.message}\n{stop.next_action}")
    return credentials.redact(f"{stop.message}\n{stop.next_action}")
