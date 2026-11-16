"""OBS-5: every run Routemark started that has not finished, stated as facts.

`unfinished()` walks the run records under the state home, keeps the ones with
a `started` and no `ended`, `abandoned`, `merge` or `resumed_as`, and states
for each what there is to know: its
project, the Controller that started it (or "not recorded"), its harness,
provider and model, when it began, how long since it last said anything, and
whether its process is alive -- one of exactly three answers, "alive",
"not alive" or "cannot tell", the last never guessed. A Controller that has
lost track of a run, and a user who never had it, both find it here.

It READS the records and changes none; it signals nothing and takes no lock on
a run, the same way `progress` does, and it reuses `progress`'s single rule for
whether a process is alive (`progress._is_alive`, reached through
`progress.read`) rather than writing a second one that could disagree with it.
The one thing a read here may write is Routemark's own index of closed tasks
(`closed`, the founder's 2 A of 2026-10-14): a declared kind of record
(`state.RECORD_KINDS`), one line per closed task, read under its own file lock,
appended to or compacted by a read when a task's line is missing or behind, and
rebuildable from the records, which stay the truth. `document` reads the
records through it.

Two things it will not do. It never guesses a Controller: `direct.controller`
on a direct run, the nearest `controller` up the run's `after` chain
(`progress._who_started_it`, the one walk the console asks too), and otherwise
the plain words "not recorded" -- never a session picked by modification time. And it never drops a run it cannot read: a record
with no `run.json`, or one that will not parse, is listed by its id under its
own heading, and the command still lists the rest and exits 0.

`--json` shape (published as it is, Q-21; kept flat and named here so the
skill text can be written from it):

    {
      "runs": [
        {
          "run": "<id>",
          "project": "<path>" | null,
          "controller": "<name>" | "not recorded",
          "direct": false,                       # true for work the Controller does itself
          "harness": "<name>" | null,            # null on a direct run
          "provider": "<name>" | null,           # null on a direct run
          "model": "<name>" | null,              # null on a direct run
          "started": "<iso>" | null,
          "since_last_said": <seconds> | null,   # null = nothing said yet, or a direct run
          "alive": "alive" | "not alive" | "cannot tell" | null,  # null on a direct run
          "after": "<id>" | null,                # the run this attempt carries on
          "kind": "<label>" | null,              # the task's kind, as the chain's first attempt recorded it
          "finishing": "<sentence>" | null,      # progress's words while the harness has ended and
                                                 # Routemark is finishing its own checks of the copy;
                                                 # null otherwise, and when its process is not alive
          "waiting_on": {                        # the launcher's child still waiting to read the
            "directory": "<path>",               # project folder (macOS's consent), or null
            "since": "<iso>",
            "interpreter": "<path>",             # the program macOS's dialog names
            "seconds": <seconds>
          } | null
        }
      ],
      "unreadable": ["<id>", ...],                # records Routemark has and could not read
      "live_together": [                          # OBS-8: projects with MORE THAN ONE live run
        {
          "project": "<path>",
          "live": [ ... ],      # as progress.live_here reads them: who, when, working, scope
          "merged": [ ... ],    # what merged on the project since the oldest live run started,
                                # oldest first, the first five
          "merged_more": 0,     # how many more merged than are listed
          "overlaps": [],       # always empty here: there is no task scope to compare against
          "between": [ ... ]    # overlaps among the live runs' own intended scopes, once per pair
        }
      ],                                          # [] when no project has more than one live run
      "waiting_for_a_decision": [                 # every delegated run that is over (it ended, or was
        {                                         # judged) and is not merged, abandoned or carried on,
          "run": "<id>",                          # with what it waits on and its next command, in run
          "project": "<path>" | null,             # id order. Command output, never a record field
          "judged": "<iso>" | null,               # (Q-21); the whole list is null when it could not
          "tree": "<sha>" | null,                 # be worked out. The console's "Waiting on you" and
                                                  # `progress` read the same builder. `judged` and
                                                  # `tree` are null on a run never judged
          "fact": "not judged" | "no work" | "no review" | "fail" | "pass" | "pass-with-findings"
                  | "<sentence>",                 # what it waits on (`for_a_decision`); the sentence is
                                                  # `stop.copy_gone`'s, asked first: its working copy
                                                  # went with a later attempt of its chain
          "recorded": "<iso>" | null,             # when the fact was recorded: the review's time for
                                                  # fail and the two passes, the run's end for not
                                                  # judged and no work, null for no review
          "controller_command": "routemark judge --run <id>"       # not judged
                              | "routemark verdict --run <id> ..." # no review, fail
                              | "routemark merge --run <id> ..."   # pass, pass-with-findings (an
                              | null,                              # --accept per finding that does
                                                                   # not block, and an --accept-check
                                                                   # per check that did not pass,
                                                                   # unless the branch has moved);
                                                                   # null for no work, a copy that is
                                                                   # gone, and a passed run that has
                                                                   # a `clearing_command`. The
                                                                   # Controller's
          "waiver_command": "routemark merge --run <id> ... --waive-review ..." | null,  # the user's,
                                                  # in person: no review and fail only; an
                                                  # --accept-check per check that did not pass, too
          "clearing_command": "routemark merge --run <id> ... --clear-credential ..." | null,  # the
                                                  # user's, in person: a passed run with an open
                                                  # credential finding on what would merge
                                                  # (`the_credential_findings_in_force`): its judged
                                                  # result while its branch has not moved, or the
                                                  # combined tree once a merge has caught up onto where
                                                  # the branch is now, the command then naming that
                                                  # tree; with every acceptance the merge needs besides;
                                                  # null on every other entry
          "abandon_command": "routemark abandon --run <id>"  # `abandon_command(id)`, the one spelling
        }
      ]
    }
"""

from __future__ import annotations

import shlex
from pathlib import Path

from . import closed, judge, progress, state, stop
from .errors import Problem

# The three answers `progress._is_alive` gives, in the words a person reads and
# `--json` publishes. The third is a real answer, never a guess (OBS-5).
ALIVE = {True: "alive", False: "not alive", None: "cannot tell"}


def _controller(run_id: str, account: dict, records: dict) -> str:
    """Who started the run, from the records alone, or the plain words for "we do not know".

    Never `measure._who_drove` or any session lookup: that picks a session by
    what it spent or when it was written, and a guess is the one thing OBS-5
    forbids. A record holds only what the Controller said (`delegate
    --controller`, `direct begin --controller`, OBS-7) or None. A direct run
    names its own; a delegated one is answered by `progress._who_started_it`,
    the ONE walk back along the `after` chain that the console's Done section
    also asks, so the two can never disagree: the nearest attempt that recorded
    a name, which for a continuation that stamped none is the chain's first.
    `records` is every record this listing read, through the one door. A record
    made before 2026-09-24 may hold a name read off the session file written
    most recently; nothing on it tells the two apart, so it is printed as it is.
    """
    direct = account.get("direct")
    if isinstance(direct, dict) and direct.get("controller"):
        return direct["controller"]
    return progress._who_started_it(run_id, account, records)


def _kind(run_id: str, account: dict, records: dict) -> str | None:
    """The task's kind, as recorded (`--kind`, on the chain's FIRST attempt), or None. Never a guess.

    The marks of a task are kept on the first attempt of its chain, so a
    continuation's is found by following `after` back through the records this
    listing already read, the walk `progress._who_started_it` makes. A visited set
    bounds it: a loop in bad records is bad data, and has no first attempt.
    """
    seen = {run_id}
    current = account
    while True:
        after = current.get("after")
        if not isinstance(after, str):
            break
        if after in seen or after not in records:
            return None
        seen.add(after)
        current = records[after]
    marks = current.get("task")
    kind = marks.get("kind") if isinstance(marks, dict) else None
    return kind if isinstance(kind, str) and kind.strip() else None


def _finishing(told: dict) -> str | None:
    """progress's own sentence for Routemark finishing its checks of the copy, or None (b10's parked row 5).

    Said only while `progress.finishing_now`'s fact stands and the one liveness
    rule (`progress._is_alive`, read by `progress.read`) has not said the
    process doing them is gone: a record left that way by a process that died is
    not a run Routemark is finishing.
    """
    if not told.get("finishing") or told.get("alive") is False:
        return None
    return progress.finishing_said(told.get("harness"), told["finishing"])


def _one(run_id: str, account: dict, records: dict) -> dict:
    """The facts about one unfinished run. One `ps` call, through `progress`."""
    told = progress.read(run_id)  # reuses the single alive rule; asks the machine once
    direct = isinstance(account.get("direct"), dict)
    return {
        "run": run_id,
        "project": account.get("project"),
        "controller": _controller(run_id, account, records),
        "direct": direct,
        # A direct run has no harness, no process and no words: nothing to watch.
        "harness": None if direct else account.get("harness"),
        "provider": None if direct else account.get("provider"),
        "model": None if direct else account.get("model"),
        "started": account.get("started"),
        "since_last_said": None if direct else told["since_last_said"],
        "alive": None if direct else ALIVE[told["alive"]],
        "after": account.get("after"),
        # The task's kind, for a page that names a running run by its task (command output, Q-21).
        "kind": _kind(run_id, account, records),
        # Routemark's own post-run phase, in progress's words; None on a direct run, which has no harness.
        "finishing": None if direct else _finishing(told),
        # OBS-4: the numbers of the questions its delegate asked through its ask folder that have
        # no answer yet, read by `progress` from the folder as narrowly as it reads anything there.
        # A fact; the delegate may be waiting on one, and `routemark answer` is the next command.
        "waiting": [question["number"] for question in told.get("questions") or []
                    if "answered_at" not in question],
        # Those of them whose file is there and EMPTY: still being written, or a write that failed (F37).
        "waiting_empty": [question["number"] for question in told.get("questions") or []
                          if "answered_at" not in question and question.get("empty")],
        # The launcher's child waiting to read the project folder, while it waits (`progress.waiting_now`).
        "waiting_on": None if direct else told.get("waiting_on"),
        # OBS-9: what its Controller was told through the wake, in `wake.told_said`'s sentences; None with no
        # wake record (command output, Q-21).
        "controller_told": _told(told.get("controller_told")),
    }


def _the_wake_of(run_id: str) -> dict | None:
    from . import wake

    return wake.told(run_id)


def _told(fact) -> list[str] | None:
    """OBS-9: `wake.told_said`'s sentences for a run with a wake record, None for one without (command output)."""
    from . import wake

    return None if fact is None else wake.told_said(fact)


def _every_record() -> tuple[dict[str, dict], list[str]]:
    """Every record under the home by id, and the ids that would not read: `unfinished`'s own walk.

    Not `report._all_records`: report counts unreadable records without naming
    them, and OBS-5 wants each one LISTED by id. Every id is checked with
    `judge.RUN_ID`, every record is read through `judge._read` (the one door,
    where a link standing in a record's place is refused), and a run nobody can
    read is set aside by id rather than dropped silently. One that parses as
    something that is not a record (a list, a string, a number) is set aside the
    same way: it says nothing, and it fell over at `account.get` before (part A
    of the speed round).
    """
    home = state.existing_home()
    records: dict[str, dict] = {}
    unreadable: list[str] = []
    if home is None:
        return records, unreadable
    where = judge.not_a_link(home / "runs")
    if not where.is_dir():
        return records, unreadable
    for entry in sorted(where.iterdir()):
        if not judge.RUN_ID.fullmatch(entry.name):
            continue  # not a run id, so not Routemark's; never counted either way
        try:
            _, account = judge._read(entry.name)
        except Problem:
            unreadable.append(entry.name)  # a run we have and cannot read
            continue
        if not isinstance(account, dict):
            unreadable.append(entry.name)  # a run we have whose record is not one
            continue
        records[entry.name] = account
    return records, unreadable


def unfinished(records: dict[str, dict] | None = None, unreadable=()) -> tuple[list[dict], list[str]]:
    """Every run with a `started` and no end (no `ended`, `abandoned`, `merge` or `resumed_as`), oldest first, and the ids that would not read.

    Over `records` where a caller hands them in (`document`, through the index of
    closed tasks, and `summary.document`, over the records it has read), with the
    ids that caller found unreadable; otherwise its own walk of the home
    (`_every_record`). Every record is in hand either way, so a continuation's
    Controller is found up its chain.
    """
    if records is None:
        records, unreadable = _every_record()
    going = [(run_id, account) for run_id, account in records.items()
             # A record with no start is not a run that is under way. One with an `ended`, an `abandoned`
             # or a `merge` is finished, or finished-with: each a fact that means the attempt is over, so
             # it is not "running now" even when a hard-killed run (exit -15) wrote no `ended` and was
             # then abandoned. One with a `resumed_as` (the fact `stop.copy_gone` reads) was carried on
             # in the same copy by a later attempt, which is listed itself while it runs: it is not
             # "running now" either, whatever that attempt did, even when it was hard-killed first.
             if account.get("started") is not None
             and all(account.get(fact) is None for fact in ("ended", "abandoned", "merge", "resumed_as"))]
    listed = [_one(run_id, account, records) for run_id, account in going]
    listed.sort(key=lambda run: (run["started"] or "", run["run"]))  # oldest started first
    return listed, list(unreadable)


def _block(run: dict) -> list[str]:
    """One run, as plain lines a person reads top to bottom. Facts only, no opinion."""
    lines = [f"Run {run['run']}, started {run['started']}.",
             f"  Project: {run['project']}",
             f"  Controller: {run['controller']}"]
    if run["direct"]:
        lines.append("  Work the Controller is doing itself: no harness, no private copy, "
                     "no process to watch.")
    else:
        lines.append(f"  Harness {run['harness']}, provider {run['provider']}, model {run['model']}.")
        # The three answers. The "cannot tell" line names no state either way,
        # so it never reads as "alive" or "not alive" for a run we cannot ask about.
        lines.append({"alive": "  Its process is alive.",
                      "not alive": "  Its process is not alive.",
                      "cannot tell": "  Whether its process is still going: cannot tell "
                                     "(this machine would not say)."}[run["alive"]])
        if run.get("waiting_on"):
            lines.append(f"  {progress.waiting_said(run['waiting_on'])}")
        if run.get("finishing"):
            lines.append(f"  {run['finishing']}")
        if run["since_last_said"] is None:
            lines.append("  It has said nothing yet.")
        else:
            lines.append(f"  It last said something {progress._how_long(run['since_last_said'])} ago.")
    if run["after"]:
        lines.append(f"  It carries on run {run['after']}.")
    for number in run.get("waiting") or []:
        empty = progress.empty_question_said(number)
        asked = (empty[:1].upper() + empty[1:] + ". It has no answer yet"
                 if number in (run.get("waiting_empty") or []) else
                 f"It asked question {number} and it has no answer yet")
        # `progress.answer_command`, the one spelling, whose named blank "$ANSWER_FILE" is said in
        # `progress.ANSWER_FILE_SAID`, the one sentence for it.
        lines.append(f"  {asked} (`routemark progress --run "
                     f"{run['run']}` shows it): `{progress.answer_command(run['run'], number)}`. "
                     f"{progress.ANSWER_FILE_SAID}")
    lines += [f"  {told}" for told in run.get("controller_told") or []]  # OBS-9: `wake.told_said`'s own
    return lines


def _next_commands(listed: list[dict]) -> list[str]:
    """The exact commands a person reaches for next, filled in with the id.

    `routemark stop` is Track B's verb, added the same night; a run whose
    process is alive is exactly the one a Controller that lost it would stop.
    """
    if not listed:
        return []
    lines = ["Read any of these in full:"]
    lines += [f"  routemark progress --run {run['run']}" for run in listed]
    alive = [run for run in listed if run["alive"] == "alive"]
    if alive:
        lines.append("Stop one whose process is alive:")
        lines += [f"  routemark stop --run {run['run']}" for run in alive]
    direct = [run for run in listed if run["direct"]]
    if direct:
        lines.append("Record that you have finished one you are doing yourself:")
        lines += [f"  routemark direct end --run {run['run']}" for run in direct]
    return lines


def live_together(records: dict[str, dict] | None = None) -> list[dict]:
    """OBS-8: every project with MORE THAN ONE live run on it, as `progress.live_here` reads it.

    The records are read ONCE, the walk `progress._records_that_read` makes
    (ids checked, each record read through the one door, an unreadable or odd
    one skipped), unless a caller hands them in (`document`, through the index
    of closed tasks), and handed to every question asked here. Each distinct
    project they name -- the string as they hold it, never resolved again, so
    a path taken from a record is not acted on and a moved repository is not
    lost -- is then asked about through `progress.live_here` over those same
    records -- there is no second reading of what "live" means, and no second
    reading of the records (ROU-165) -- and only the projects with more than
    one live run are kept, because one run alone has nobody to overlap. There
    is no task scope here, so `overlaps` is empty and what matters is
    `between`: the live runs' scopes against each other. Reads; changes
    nothing, like the rest of this module.
    """
    if records is None:
        home = state.existing_home()
        if home is None:
            return []
        where = judge.not_a_link(home / "runs")
        if not where.is_dir():
            return []
        records = progress._records_that_read()
    projects: set[str] = set()
    for account in records.values():
        if account.get("started") is None:
            continue
        project = account.get("project")
        if isinstance(project, str):
            projects.add(project)
    together = [progress.live_here(project, records=records) for project in sorted(projects)]
    return [told for told in together if len(told["live"]) > 1]


# --- waiting for a decision: one builder, which the console's "Waiting on you" asks too ----------


def _open(delegated: dict[str, dict]) -> dict[str, dict]:
    """The delegated runs something may still be waiting on: not merged, not abandoned, not carried on.

    An attempt carried on by a later one that holds the chain is represented by
    that later one, as OBS-8 represents a chain: a failed review that led to a
    continuation, or a question the continuation was the answer to, is waiting on
    nobody. An earlier attempt of a chain is never marked merged or abandoned
    itself, so without this it would wait for ever.
    """
    # The chain is walked over the records already in hand: a continuation is itself delegated, so
    # every attempt a chain names is in `delegated`, and none is read from disk a second time.
    carried = {account["after"] for run_id, account in delegated.items()
               if isinstance(account.get("after"), str)
               and progress._holds_the_chain(run_id, account, judge, delegated)}
    return {run_id: account for run_id, account in delegated.items()
            if account.get("merge") is None and account.get("abandoned") is None and run_id not in carried}


def _judged(open_runs: dict[str, dict]):
    """Each open run that has been judged, with its judgement."""
    for run_id, account in sorted(open_runs.items()):
        judgement = account.get("judgement")
        if isinstance(judgement, dict):
            yield run_id, account, judgement


def _its_review(account: dict, judgement: dict) -> dict | None:
    """The Controller's review of exactly the judged tree, or None."""
    given = account.get("review")
    return given if isinstance(given, dict) and given.get("tree") == judgement.get("tree") else None


def abandon_command(run_id: str) -> str:
    """The way out, filled in: one spelling for every list that offers it (this one and the console's)."""
    return f"routemark abandon --run {run_id}"


def accept_words(account: dict, judgement: dict, moved: bool = False, waived: bool = False,
                 clear=(), tree=None) -> list[str]:
    """Every acceptance and clearing a merge of this judged result still needs, as words with named blanks.

    `--accept N:"$WHY_N"` for every finding that does not block, of a
    pass-with-findings review of exactly this tree (MERGE-2, F40), and
    `--accept-check N:"$WHY_CHECK_N"` for every check that did not pass on the
    judged result (MERGE-2, JUDGE-4; the founder, 2026-10-08), unless the branch
    is known to have `moved`, where the checks that count are the combined
    tree's. `waived` makes it the waiver's own command, which accepts no finding
    and still accepts every such check; `clear` is the credential findings an
    in-person command clears, numbered on `tree`.

    The ONE builder is `merge.the_blanks_a_merge_needs`: MERGE-2's and SAFE-4's
    stops and the line under a judgement are built from it too. The words are
    already as a shell reads them: the reason is a variable in double quotes,
    which `shlex.join` would single-quote into literal text, so they are put
    together by `merge_command`, never by `shlex.join`. The console's merge and
    clearing commands are built from these too.
    """
    from . import merge  # merge reaches delegate, which is a long way round: asked for where it is used

    return merge.the_blanks_a_merge_needs(account, judgement, moved=moved, waived=waived, clear=clear, tree=tree)


def merge_command(run_id: str, shell_words: list[str]) -> str:
    """`routemark merge --run ID` and words already as a shell reads them (the named blanks in double quotes)."""
    from . import merge

    return merge.a_merge_command(run_id, shell_words)


# Whose a command is, said on the entry so no reader works it out from the entry's shape.
IN_PERSON = "you, in person"
THE_CONTROLLERS = "the Controller's"


def where_the_branch_is_now(run_id: str, account: dict, said: list[str]) -> dict | None:
    """The run's target branch and the commit it resolves to now, read with git, read-only; or None, said."""
    from . import merge

    whether = f"whether the branch run {run_id} started from has moved"
    project = account.get("project")
    if not isinstance(project, str) or not Path(project).is_dir():
        said.append(progress.could_not_say(None, whether + ": its project directory is not there"))
        return None
    try:
        branch = merge._the_branch(account, run_id)  # a real branch name, checked by git, or a Problem
        now_at = merge._where_the_branch_is(Path(project), branch)
    except Exception as error:  # noqa: BLE001 -- said, and the rest of the document stands
        said.append(progress.could_not_say(error, whether))
        return None
    if now_at is None:
        said.append(progress.could_not_say(None, whether + ": its branch does not resolve in its project"))
        return None
    return {"branch": branch, "now_at": now_at}


def its_findings_depend_on_the_branch(judgement: dict) -> bool:
    """Whether which findings are in force turns on where the branch is: a readable scan with something in it.

    A judged scan that cannot be read is answered by `routemark judge` wherever
    the branch is. Otherwise a finding on the judged tree, or on a catch-up's
    combined tree, needs the tip to say which of the two a merge would read.
    """
    from . import merge

    judged = judge.the_findings_of(judgement.get("credential_scan"))
    if judged is None:
        return False
    caught = merge._the_catch_up_on_record(judgement)
    return bool(judged) or (caught is not None and judge.the_findings_of(caught.get("credential_scan")) != [])


def _findings_said(findings: list[dict]) -> list[dict]:
    return [{"number": one["number"], "said": judge.how_a_finding_reads(one)} for one in findings]


def the_credential_findings_in_force(run_id: str, account: dict, judgement: dict, now: dict | None) -> dict | None:
    """Which credential findings a merge of this judged run would meet, and the command that gets past them.

    The ONE reading of it (SAFE-4, AUTO-4): the console's `credential_findings`
    list is this for every judged run that is open, and `runs` and `progress`
    ask it of a run whose review passed, so the three can never say different
    things about the same run. `now` is where the run's branch is now
    (`where_the_branch_is_now`), or None when that could not be read.

    None when the scan in force is clean. Otherwise the facts of the entry:
    `tree`, `on`, `onto`, `branch_moved`, `findings`, `command` and `whose`.

    - A judged scan Routemark cannot read: `findings` null and `routemark judge`,
      the Controller's; its branch is not asked about.
    - Not moved: the judged tree's findings, and the user's own in-person merge
      that clears every one of them, naming that tree.
    - Moved, with a catch-up onto where the branch is now: the combined tree's
      findings, numbered afresh, and the in-person clearing naming THAT tree; a
      combined tree whose scan is clean is nothing in force, and one whose scan
      cannot be read gets the plain merge, the Controller's.
    - Moved with no such catch-up, or a tip that could not be read: the judged
      tree's findings as the fact they are, and the plain merge, the
      Controller's, which builds the combined tree and prints its clearing.

    Every command carries the acceptances the merge needs besides
    (`accept_words`): the review's findings, and the checks that did not pass
    unless the branch has moved.
    """
    from . import merge

    entry = {"tree": judgement.get("tree"), "on": "judged", "onto": None, "branch_moved": None}
    findings = judge.the_findings_of(judgement.get("credential_scan"))
    if findings is None:  # a scan record Routemark's own scanner did not write: judge it again
        return {**entry, "findings": None, "command": f"routemark judge --run {run_id}", "whose": THE_CONTROLLERS}
    moved = None if now is None else now["now_at"] != judgement.get("start_commit")
    caught = merge._the_catch_up_on_record(judgement)
    if moved and caught is not None and caught["onto"] == now["now_at"]:
        # A merge caught up onto where the branch is now: what would merge is its combined tree,
        # scanned afresh against that commit, and the clearing names that tree (`merge._merge_on_top_of`).
        findings = judge.the_findings_of(caught.get("credential_scan"))
        if findings == []:
            return None
        entry.update(tree=caught["tree"], on="combined", onto=caught["onto"], branch_moved=True)
        if findings is None:  # the merge captures the combined tree again, and scans it again
            return {**entry, "findings": None, "whose": THE_CONTROLLERS,
                    "command": merge_command(run_id, accept_words(account, judgement, moved=True))}
        return {**entry, "findings": _findings_said(findings), "whose": IN_PERSON,
                "command": merge_command(run_id, accept_words(account, judgement, moved=True, clear=findings,
                                                              tree=caught["tree"]))}
    if findings == []:
        return None
    entry.update(findings=_findings_said(findings), branch_moved=moved)
    if moved is False:
        return {**entry, "whose": IN_PERSON,
                "command": merge_command(run_id, accept_words(account, judgement, clear=findings,
                                                              tree=judgement.get("tree")))}
    # The branch moved, or where it is could not be read: the judged tree's findings are a fact, and
    # clearing them by their numbers would be refused. The plain merge builds the combined tree and
    # prints the clearing command for it: the Controller's to run.
    return {**entry, "whose": THE_CONTROLLERS,
            "command": merge_command(run_id, accept_words(account, judgement, moved=bool(moved)))}


# The values of `fact` (command output, Q-21): what an open run that is over waits on. A run whose
# copy is gone has `stop.copy_gone`'s sentence instead.
NOT_JUDGED, NO_WORK, NO_REVIEW, FAIL = "not judged", "no work", "no review", "fail"
HELD = "held"  # DELEG-11: held at its budget, not judged yet: ahead of NOT_JUDGED, with the two ways on
PASSED = ("pass", "pass-with-findings")


def its_commands_depend_on_the_branch(judgement: dict) -> bool:
    """Whether a judged run's merge commands turn on where its branch is now.

    They do for a run with a credential finding whose scan in force depends on the tip
    (`its_findings_depend_on_the_branch`), and for one with a check that did not pass, which a
    merge accepts unless the branch has moved. The console asks this too, so that it reads the
    branch for exactly the runs `runs` would, and the two say one command.
    """
    from . import merge

    return its_findings_depend_on_the_branch(judgement) or bool(merge.the_checks_that_did_not_pass(judgement))


def _where_its_branch_is(run_id: str, account: dict, judgement: dict, where: dict | None) -> dict | None:
    """Where a judged run's branch is now, for the commands that turn on it; None when it is not known.

    `where` is the console's, read once for every list it builds (`console._where_the_branches_are`).
    Without it the branch is read here, and only for a run whose commands turn on it
    (`its_commands_depend_on_the_branch`). Reads; a tip that cannot be read is None.
    """
    if where is not None:
        return where.get(run_id)
    if not its_commands_depend_on_the_branch(judgement):
        return None
    return where_the_branch_is_now(run_id, account, [])


def _waits_on(run_id: str, account: dict, where: dict | None = None,
              records: dict[str, dict] | None = None) -> dict | None:
    """What one open run that is over waits on, and its commands; None for a run that is not over.

    Asked in this order. Its copy is gone (`stop.copy_gone`), whatever its review said: the
    sentence, and abandon alone (Codex's C1 of the round of 2026-10-05). Never judged and HELD at
    its budget (DELEG-11): the fact `held`, ahead of "not judged", with the hold as the record
    keeps it (`held`), the `judge` line as `controller_command`, and the two ways on beside the
    existing keys, `budget_command` (approve more: `--after` with `--budget`) and
    `attribute_command` (stop it with a reason, then abandon); on every other entry those three
    are null. Never judged otherwise: a run with no
    `ended` is still going, or was hard-killed, and stays in `runs`'s first section as `unfinished`
    reads it; one that ended is answered by `stop._next_after_a_run_that_is_over`, the ONE answer to
    "what is next for a run that is over" (`diagnose.did_work`'s judge or abandon), never a second
    reading here. Judged (with or without an `ended`, as `judge` needs none): its review of exactly
    the judged tree (`_its_review`) -- none, or one that said fail, wants a review or the user's
    waiver; one that passed wants the merge, with an `--accept` for each finding that does not
    block. A verdict of any other word is left out, as it always was.

    Every merge command here carries an `--accept-check` for each check that did not pass on the
    judged result, the waiver's too, unless the branch is known to have moved (MERGE-2; the founder,
    2026-10-08). And a passed run whose judged result has an open credential finding, on a branch
    that has not moved, has no command of the Controller's: `clearing_command` is the user's own
    in-person merge that clears it, and `controller_command` is null (ROU-104, his yes of
    2026-10-08), by `the_credential_findings_in_force`, the reading the console's list is built
    from. `where` is the console's reading of where the branches are, when it has one.

    A run whose review said fail (ROU-199, the founder's yes of 2026-10-24) carries three more keys,
    null on every other entry: `after_command`, the line that carries it on with the findings,
    `stop._a_change_of_course`'s, never a second spelling; and `merged_since` with `merged_since_more`,
    every run on the same project whose merge landed after this run was judged, by
    `progress.merged_since`, the reading `live_here` uses. `records` are every record the caller has
    read (a merged run is not open, so not among `open_runs`); without them they are read here.
    """
    judgement = account.get("judgement") if isinstance(account.get("judgement"), dict) else None
    if judgement is None and account.get("ended") is None:
        return None
    entry = {"run": run_id, "project": account.get("project"),
             "judged": judgement.get("judged") if judgement else None,
             "tree": judgement.get("tree") if judgement else None,
             "fact": None, "recorded": None, "controller_command": None, "waiver_command": None,
             "abandon_command": abandon_command(run_id),
             # DELEG-11: command output (Q-21), on a held run that is not judged yet; null otherwise.
             "budget_command": None, "attribute_command": None, "held": None,
             # ROU-104: the user's in-person clearing of a passed run's open credential finding; null otherwise.
             "clearing_command": None,
             # ROU-199: command output (Q-21), on a run whose review said fail: the line that carries it on, and
             # what merged on its project since it was judged; null otherwise.
             "after_command": None, "merged_since": None, "merged_since_more": None,
             # OBS-9: what its Controller was told through the wake, once it is over too, so the fact does not
             # vanish at the end it reports: `wake.told_said`'s sentences, null with no wake record.
             "controller_told": _told(_the_wake_of(run_id))}
    given = _its_review(account, judgement) if judgement else None
    gone = stop.copy_gone(run_id, account)
    if gone is not None:
        return {**entry, "fact": gone, "recorded": (given or {}).get("recorded")}
    held = account.get("held") if isinstance(account.get("held"), dict) else None
    if judgement is None and held is not None:
        return {**entry, "fact": HELD, "recorded": held.get("at"), "held": held,
                "controller_command": stop._next_after_a_run_that_is_over(run_id, account),
                "budget_command": progress.budget_command(run_id, account.get("project")),
                "attribute_command": progress.attribute_command(run_id)}
    if judgement is None:
        then = stop._next_after_a_run_that_is_over(run_id, account)
        if then == abandon_command(run_id):
            return {**entry, "fact": NO_WORK, "recorded": account.get("ended")}
        if then == f"routemark judge --run {run_id}":
            return {**entry, "fact": NOT_JUDGED, "recorded": account.get("ended"), "controller_command": then}
        return None  # `over_already`'s sentence: merged or abandoned, which `_open` has already left out
    now = _where_its_branch_is(run_id, account, judgement, where)
    moved = now is not None and now["now_at"] != judgement.get("start_commit")
    if given is not None and given.get("verdict") in PASSED:
        passed = {**entry, "fact": given["verdict"], "recorded": given.get("recorded")}
        holds = the_credential_findings_in_force(run_id, account, judgement, now)
        if holds is not None and holds["whose"] == IN_PERSON:
            return {**passed, "clearing_command": holds["command"]}
        return {**passed, "controller_command": merge_command(run_id, accept_words(account, judgement, moved=moved))}
    if given is None:
        fact, recorded = NO_REVIEW, None
    elif given.get("verdict") == FAIL:
        fact, recorded = FAIL, given.get("recorded")
    else:
        return None
    tree = shlex.quote(str(judgement.get("tree")))
    waiting = {**entry, "fact": fact, "recorded": recorded,
               "controller_command": (f'routemark verdict --run {run_id} "$VERDICT" --harness "$REVIEWER_HARNESS" '
                                      f'--model "$REVIEWER_MODEL" --tree {tree}'),
               "waiver_command": merge_command(run_id, accept_words(account, judgement, moved=moved, waived=True))}
    if fact != FAIL:
        return waiting
    if records is None:
        records = progress._records_that_read()
    merged, more = progress.merged_since(account.get("project"), judgement.get("judged"), records)
    return {**waiting, "after_command": stop._a_change_of_course(run_id, account),
            "merged_since": merged, "merged_since_more": more}


def for_a_decision(open_runs: dict[str, dict], where: dict | None = None,
                   records: dict[str, dict] | None = None) -> list[dict]:
    """Every open run that is over, with what it waits on and its exact next command, in run id order.

    The ONE builder: `runs` lists these under "Waiting for a decision", the
    console under "Waiting on you" (`/api/attention`'s `review`) and `progress`
    ends on a run's own entry (`what_it_waits_on`), so the three can never say
    different things (the founder, 2026-10-04: "`runs` lists every run that
    finished and is neither merged nor abandoned, with what it is waiting on and
    its exact next command; `progress` on such a run prints that same command").
    What each kind waits on is `_waits_on`'s. Each entry carries the Controller's
    command (`controller_command`: judge, review or merge), the user's own waiver
    where there is a review to waive, and the way out, abandon; on a run held at its budget and
    not judged, the two ways on as well, `budget_command` and `attribute_command`, with the hold
    itself as `held` (DELEG-11); and on a passed run with an open credential finding, the user's
    own in-person `clearing_command` in the Controller's command's place (ROU-104). A command that
    does not exist for a kind is null, and so are `judged` and `tree` on a run
    never judged, and the three of the hold on any other. And every entry carries `controller_told`
    (OBS-9): what its Controller was told through the wake, in `wake.told_said`'s sentences, null with
    no wake record. On a run whose review said fail, `after_command`, `merged_since` and
    `merged_since_more` (ROU-199), null on every other. No other key is added or taken away.
    `where` is the console's reading of where the branches are now, read once for all its lists;
    without it, `_waits_on` reads a branch itself where a command turns on it. `records` are every
    record the caller read, for what merged since a failed review.

    The things Routemark cannot know are named blanks, shell variables in capitals inside double
    quotes, spelt as `judge` and MERGE-2 spell them (the founder's decision 2, A): `"$VERDICT"`,
    `"$REVIEWER_HARNESS"`, `"$REVIEWER_MODEL"`, `"$YOUR_NAME"`, `"$WHY"`, `"$WHY_N"`,
    `"$WHY_CHECK_N"`, `"$WHY_NOT_A_CREDENTIAL_N"`. What each
    stands for is said beside the command (`decision_said`). The tree is Routemark's own, filled in.
    `"$NEW_BUDGET"`, `"$WHOSE"` and `"$WHY"` are the held entry's (DELEG-11), the same way.
    """
    found = []
    for run_id, account in sorted(open_runs.items()):
        entry = _waits_on(run_id, account, where, records)
        if entry is not None:
            found.append(entry)
    return found


def _delegated_and_open(records: dict[str, dict] | None = None) -> dict[str, dict]:
    if records is None:
        records = progress._records_that_read()
    delegated = {run_id: account for run_id, account in records.items() if "direct" not in account}
    return _open(delegated)


def waiting_for_a_decision(records: dict[str, dict] | None = None) -> list[dict]:
    """The delegated runs that are over and open, and what each waits on: a judgement, a review, a merge or an abandon.

    Read from every record through the one door (`progress._records_that_read`),
    or over the records a caller hands in (`document`, through the index of
    closed tasks), work the Controller does itself left out, then `_open` and
    `for_a_decision`, exactly as the console reads them. Reads; changes nothing.
    """
    if records is None:
        records = progress._records_that_read()
    return for_a_decision(_delegated_and_open(records), records=records)


def what_it_waits_on(run_id: str) -> dict | None:
    """This one run's entry of `waiting_for_a_decision`, read the same way, or None when it is not there."""
    records = progress._records_that_read()
    open_runs = _delegated_and_open(records)
    return _waits_on(run_id, open_runs[run_id], records=records) if run_id in open_runs else None


def document() -> tuple[dict, str | None]:
    """What `routemark runs --json` prints, and the one line said beside it when OBS-8's part could not be worked out.

    The one place the document is built: the command line prints it and the console serves it
    (`/api/runs`, CON-1), so the two can never say different things. OBS-8's part is a fact beside
    the listing and never ends the command: if it cannot be worked out, `live_together` is null
    (not known, not none) and the line saying so is handed back for the caller to say. The same
    holds for `waiting_for_a_decision`.

    The records are read ONCE, through the index of closed tasks (`closed.records`, the founder's
    2 A of 2026-10-14): the open runs' from disk, a closed task's attempts from their lines, and the
    one dict is handed to the three parts, so a document parses the open runs' records alone
    (`unfinished` reads a going run again for its progress, through `progress.read`).
    """
    records, unreadable = closed.records()
    listed, unreadable = unfinished(records, unreadable)
    whys: list[str] = []
    try:
        together = live_together(records)
    except Exception as error:  # noqa: BLE001 -- any failure here is said, never raised
        together = None
        whys.append(progress.could_not_say(error))
    try:
        waiting = waiting_for_a_decision(records)
    except Exception as error:  # noqa: BLE001 -- said like OBS-8's part, never raised
        waiting = None
        whys.append(progress.could_not_say(error, "which runs are waiting for a decision"))
    return ({"runs": listed, "unreadable": unreadable, "live_together": together,
             "waiting_for_a_decision": waiting}, "\n".join(whys) or None)


def _together_block(told: dict) -> list[str]:
    """One project with more than one live run, as plain lines. Facts only, no opinion."""
    lines = [f"Project {told['project']}:"]
    for run in told["live"]:
        if run["working"] is None:
            going = "finished working, not yet merged or abandoned"
        else:
            going = {"alive": "has not ended; its process is alive",
                     "not alive": "has not ended; its process is not alive",
                     "cannot tell": "has not ended; whether its process is alive cannot be told"
                     }[run["working"]]
        scope = "the whole project" if run["whole_project"] else ", ".join(run["scope"])
        if run["scope_more"]:
            scope += f" and {run['scope_more']} more"
        lines.append(f"  Run {run['run']}, started by {run['controller']} at {run['started']}: "
                     f"{going}. Its intended scope is {scope}.")
    for pair in told["between"]:
        first, second = pair["runs"]
        if pair["whole_project"]:
            lines.append(f"  Runs {first} and {second} overlap: one of them intends the whole "
                         "project.")
        else:
            paths = ", ".join(pair["paths"])
            if pair["paths_more"]:
                paths += f" and {pair['paths_more']} more"
            lines.append(f"  Runs {first} and {second} overlap in their intended scopes at {paths}.")
    for merge in told["merged"]:
        lines.append(f"  Run {merge['run']}, started by {merge['controller']}, merged at "
                     f"{merge['merged']}.")
    if told["merged_more"]:
        lines.append(f"  And {told['merged_more']} more merged.")
    return lines


def _data(value) -> str:
    """Record text, as data (SAFE-4): through the remover, every control character made visible."""
    return progress._as_data(str(value), None)


def _the_accept_blanks(command) -> list[str]:
    """The lines beside a merge line: what each named blank it carries stands for, each its own sentence.

    `--accept N:"$WHY_N"` (a finding of the review), `--accept-check N:"$WHY_CHECK_N"` (a check
    that did not pass) and `--clear-credential N:"$WHY_NOT_A_CREDENTIAL_N"` with `"$YOUR_NAME"`,
    read off the command itself by `merge.the_blanks_said`, the one place those sentences are. A
    line beginning with two spaces, as every line that explains a command's blanks does.
    """
    from . import merge

    return [f"  {said}" for said in merge.the_blanks_said(command)] if isinstance(command, str) else []


# What the named blanks of the review line and of the waiver stand for, each said beside its command.
_VERDICT_BLANKS = ("  $VERDICT stands for pass, pass-with-findings or fail, and $REVIEWER_HARNESS and "
                   "$REVIEWER_MODEL for the harness the review ran in and the model that reviewed, which "
                   "Routemark cannot know. Each goes in place of its variable.")
_WAIVER_BLANKS = ("  $YOUR_NAME stands for your own name, and $WHY for your reason for merging it without "
                  "a review. Each goes in place of its variable.")


def decision_said(entry: dict, hold_said_already: bool = False, record=None) -> list[str]:
    """What one open run that is over waits on, and its commands, each saying whose it is. Record text as data.

    `runs` says these lines under the run's heading, and `progress` ends on them, so the two say the
    same thing. A line beginning with two spaces explains the named blanks of the command above it.
    `hold_said_already`: `progress` has said the hold's one sentence from the record above these lines,
    so a held run's is not said twice (the review of the round of 2026-10-09); `runs` says it here.
    `record` is the run's record, where the caller has it: a held run's "approve more" is then followed
    by the same without its session where its size is known (`progress.without_its_session_said`).
    Nothing of that is in an entry, so nothing is added to `runs --json` (Q-21).
    """
    fact = entry["fact"]
    if fact == FAIL:
        said = f"Its review said fail, recorded {_data(entry['recorded'])}."
    elif fact == NO_REVIEW:
        said = "No review of the judged tree yet."
    elif fact == NOT_JUDGED:
        said = "It ended having done work, and nobody has judged it yet."
    elif fact == HELD:
        said = ("Nobody has judged it yet." if hold_said_already
                else f"It was {progress.hold_said(entry.get('held'), None)} Nobody has judged it yet.")
    elif fact == NO_WORK:
        said = "It ended having done no work, so there is nothing to judge or merge."
    elif fact in PASSED:
        said = (f"Its review said {'pass' if fact == 'pass' else 'pass with findings'}, recorded "
                f"{_data(entry['recorded'])}, and it has not been merged.")
    else:
        said = _data(fact)  # `stop.copy_gone`'s sentence: its copy went with a later attempt
    lines = [said]
    if fact == FAIL:
        return lines + _a_fail_said(entry)
    command = entry["controller_command"]
    if command is not None:
        if fact in (NOT_JUDGED, HELD):
            lines.append(f"To judge it (the Controller's): {_data(command)}")
            if fact == HELD:
                # DELEG-11: the two ways on, each with its blanks said beside it.
                without = progress.without_its_session_said(record, entry.get("budget_command"))
                lines += [f"To approve more (the Controller's): {_data(entry.get('budget_command'))}",
                          *([] if without is None else [_data(without)]),
                          "  $NEW_BUDGET stands for the new budget in the delegate's own tokens, read against "
                          "that attempt's own log from zero, and goes in place of the variable.",
                          f"To stop it with a reason (the Controller's): {_data(entry.get('attribute_command'))}, "
                          f"then {_data(entry['abandon_command'])}",
                          "  $WHOSE stands for whose it was that the budget was passed, one of delegate, "
                          "routemark, contract or environment, and $WHY for your reason. Each goes in place "
                          "of its variable."]
        elif fact in PASSED:
            lines.append(f"To merge it (the Controller's): {_data(command)}")
            lines += _the_accept_blanks(command)
        else:
            lines += [f"To review it (the Controller's): {_data(command)}",
                      _VERDICT_BLANKS]
    if entry.get("clearing_command") is not None:
        # ROU-104 (the founder's words, 2026-10-08), in place of "To merge it (the Controller's)".
        lines += ["A credential finding the delegate brought in holds this merge until you clear it, in person "
                  "and with a reason.",
                  f"To clear it and merge (yours, in person): {_data(entry['clearing_command'])}"]
        lines += _the_accept_blanks(entry["clearing_command"])
    if entry["waiver_command"] is not None:
        lines += [f"To merge it without a review (yours, in person): {_data(entry['waiver_command'])}",
                  _WAIVER_BLANKS]
        lines += _the_accept_blanks(entry["waiver_command"])
    return lines + [f"To abandon it (the Controller's): {_data(entry['abandon_command'])}"]


def _a_fail_said(entry: dict) -> list[str]:
    """The lines after a failed review's fact (ROU-199, the founder's yes of 2026-10-24, abandon second):
    what merged on the project since it was judged, when anything did; then carry it on with the findings
    and abandon, the Controller's; then correct its review, the Controller's; then the waiver, the user's
    own, in person. Each command with its named blanks said beside it. Record text as data."""
    lines = []
    merged = entry.get("merged_since") or []
    if merged:
        named = ", ".join(f"{_data(one.get('run'))} at {_data(one.get('merged'))}" for one in merged)
        more = entry.get("merged_since_more") or 0
        lines.append(f"Since it was judged, {len(merged) + more} run(s) merged on this project: {named}"
                     f"{f'; {more} more' if more else ''}.")
    if entry.get("after_command") is not None:
        lines += [f"To carry it on with the findings (the Controller's): {_data(entry['after_command'])}",
                  f"  {stop._the_blanks_in_a_change_of_course({'project': entry.get('project')})}"]
    lines.append(f"To abandon it (the Controller's): {_data(entry['abandon_command'])}")
    if entry["controller_command"] is not None:
        lines += [f"To correct its review (the Controller's): {_data(entry['controller_command'])}",
                  _VERDICT_BLANKS]
    if entry["waiver_command"] is not None:
        lines += [f"To merge it without a review (yours, in person): {_data(entry['waiver_command'])}",
                  _WAIVER_BLANKS]
        lines += _the_accept_blanks(entry["waiver_command"])
    return lines


def _waiting_block(entry: dict) -> list[str]:
    """One run waiting for a decision, as plain lines: its heading, then `decision_said`. Record text as data."""
    if entry["judged"] is not None:
        heading = f"Run {_data(entry['run'])}, judged at {_data(entry['judged'])}."
    elif entry["recorded"] is not None:
        heading = f"Run {_data(entry['run'])}, ended at {_data(entry['recorded'])}."
    else:
        heading = f"Run {_data(entry['run'])}."
    return ([heading, f"  Project: {_data(entry['project'])}"]
            + [f"  {line}" for line in decision_said(entry, record=_the_record_of(entry))]
            + [f"  {told}" for told in entry.get("controller_told") or []])  # OBS-9: `wake.told_said`'s own


def _the_record_of(entry: dict) -> dict | None:
    """A held run's record, for the line after its "approve more" (`decision_said`); None for any other
    entry, and wherever the record cannot be read: that line is then left out, and nothing else is."""
    from . import judge

    if entry.get("fact") != HELD:
        return None
    try:
        return judge._read(entry["run"])[1]
    except Exception:  # noqa: BLE001 -- a printed fact, never a point of failure
        return None


def what_is_next_said(run_id: str, hold_said_already: bool = False) -> list[str]:
    """The lines `progress` ends on: a run merged or abandoned is `stop.over_already`'s sentence; one that is
    over and open, what it waits on and its commands (`decision_said`); any other, nothing. Reads only.
    `hold_said_already` is `decision_said`'s: `progress` has said a held run's sentence above.

    Never raises: a part that cannot be worked out is said in one line (`progress.could_not_say`) and the
    facts above it stand.
    """
    from . import judge

    try:
        _, account = judge._read(run_id)
        over = stop.over_already(run_id, account)
        if over is not None:
            return [over]
        entry = what_it_waits_on(run_id)
    except Exception as error:  # noqa: BLE001 -- said, never raised: the facts above it stand
        return [progress.could_not_say(error, "what this run waits on")]
    return decision_said(entry, hold_said_already, account) if entry is not None else []


def said(listed: list[dict], unreadable: list[str], together: list[dict] | None = None,
         waiting: list[dict] | None = None) -> list[str]:
    """The whole listing in plain lines, in the order a person reads it.

    `together` is OBS-8's: the projects with more than one live run, said even
    when nothing is still going -- a run that finished working and has not
    merged or been abandoned still has its scope matter. "Nothing Routemark
    started is still going." is said only when there is nothing else to say:
    never as the opening of a listing that then names live runs.
    """
    together = together or []
    waiting = waiting or []
    if not listed and not unreadable and not together and not waiting:
        return ["Nothing Routemark started is still going."]
    lines: list[str] = []
    if not listed and waiting and not together:
        # The live section still says it has nothing, so a run waiting on a decision is never
        # read as one still going. Not when OBS-8's section follows: it names live runs (finished
        # and not merged is live there), and the listing never opens by saying nothing is going.
        lines.append("Nothing Routemark started is still going.")
    also_waiting = {entry["run"] for entry in waiting}
    if listed:
        lines.append(f"{len(listed)} run(s) Routemark started have not finished, oldest first:")
        for run in listed:
            lines.append("")
            lines += _block(run)
            if run["run"] in also_waiting:
                # `judge` needs no `ended`, so a judged run with no end (a hard-killed one, say) is a
                # fact in both sections. Said, so the two listings are never read as two runs.
                lines.append("  It was judged, and is also listed under Waiting for a decision below.")
    if unreadable:
        lines.append("")
        lines.append(f"{len(unreadable)} run(s) Routemark has but could not read "
                     "(an older record, or one that will not parse):")
        lines += [f"  {run_id}" for run_id in unreadable]
    if waiting:
        if lines:  # a section that opens the listing has no line to stand apart from
            lines.append("")
        lines.append(f"Waiting for a decision: {len(waiting)} run(s) finished and are not yet merged or "
                     "abandoned. Each says what it waits on and the command for it:")
        for entry in waiting:
            lines.append("")
            lines += _waiting_block(entry)
    if together:
        if lines:  # a section that opens the listing has no line to stand apart from
            lines.append("")
        lines.append("Projects with more than one live run, worked out from the intended scopes "
                     "the contracts name, not from what the delegates have touched:")
        for told in together:
            lines.append("")
            lines += _together_block(told)
    footer = _next_commands(listed)
    if footer:
        lines.append("")
        lines += footer
    return lines
