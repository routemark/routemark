"""`/api/run/<id>`: the console's read-only document for one run's task (CON-1, decision 5, 2026-09-30).

The founder's decision, in his words: "/api/run/<id>, built from that chain's
records and sent through the console's one door (credentials redacted, control
characters made visible): each attempt's start, end, exit code, working time and
steps, questions asked, judgement (checks, credential findings), review
(verdict, reviewer, findings count), the Controller's attribution, the
delegate's usage, and the merge. Command output, never written to a record
(Q-21); no new stop; a run that does not exist is an ordinary 404."

`build` is the one builder. It hands back DATA and prints nothing: the
console's `out` is the one door every document leaves by, and it redacts and
makes control characters visible. It reads and writes nothing else, takes no
lock, and never makes the state home.

**The id.** It comes from the address, so it is checked with `judge.RUN_ID`
(the whole string) before anything else is done: before the state home is
even asked for. Anything else -- `../x`, an absolute path, an id with a slash,
an encoded form, a trailing newline, a value that is not a string -- is None,
which the console answers as an ordinary 404. So is a run id with no record,
one whose own record cannot be read, and a machine with no state home.
`build` never raises, and it adds no `Problem` and no `Refusal`.

**The task.** The attempts are one line from the task's first attempt to its
last, with the asked run in it. Back from the asked run by each attempt's own
`after`, through `measure._chain`, the walk `measure` figures a task's cost
over: every id it reads is checked to be a run id before it becomes a path,
and it is read through `judge._read`, the one door. Forward from the asked
run by the newest attempt whose `after` names it, as the console's Finished
list finds `carried_on_by`, over the records `progress._records_that_read`
reads (ids checked, links refused). A run id is never taken from inside a
record to build a path without being checked again. Each walk is bounded by
the ids it has seen: a loop, a link to a record that cannot be read, or an
`after` that is not a run id stops it, and that is said in `could_not_say`.

**What each field is**, and where it is read from (every fact is one a record
states; nothing is concluded and no cause is named -- the Controller names it):

    run                      the asked id
    task_run                 the first attempt's id, as far back as the chain could be read
    project, harness,
    provider, model          the asked run's record
    kind                     the task's kind, off its first attempt (`report._kind_of`)
    controller               `progress._who_started_it` for the asked run; null for "not recorded"
    tokens_moved_to_delegate MEAS-7's figures as `report` figures them for the task: off the last
    controller_estimate      attempt's `cost`, and only when it merged (`measure.tokens_moved_to_
                             delegate`, `measure.controller_estimate`); null otherwise
    read_command             the harness adapter's command for the asked run's session
                             (`progress.read_command_for`, or `progress.read` for a run still
                             going), printed and never run; null without a session
    merge                    {at, commit, branch, accepted: how many findings were accepted}
    attempts[]               first to last, each:
      run, after, started, ended, exit_code, resumed   off its record
      seconds                its working time, as the delegation recorded it when the harness ended
      steps                  the harness's own count of finished steps
      did_work               `diagnose.did_work`, the one answer; for an attempt that has not
                             ended, over the harness's events so far (`progress.read`)
      asked                  [{at, tool}]: what the delegate asked the harness for permission to do
      questions              [{number, at, answered_at?}]: its ask folder (`progress._the_questions`)
      judged, checks         the judgement's time, and every check (the project's, then the
                             hidden ones) by its head as `judge` prints it (`judge.check_head`),
                             with its exit code
      credential_findings    how many findings the judged scan holds (`judge.the_findings_of`);
                             null when it was not judged or the scan cannot be read
      review                 the review of the judged tree (`runs._its_review`): {verdict,
                             harness, model, findings: how many, recorded}
      attributed             {whose (`report._whose`), why, by}: the Controller's attribution
                             exactly as recorded, or null when nobody attributed it
      delegate_usage         {moved (`measure.delegate_tokens`), cache_read, input, output,
                             reasoning}, as the harness counted them
    could_not_say            a plain sentence for anything that could not be read

A value of the wrong shape on a record is null, never guessed at. The words of
a question, an answer, a permission the delegate asked for and a check's output
are left out: `routemark progress` and `routemark judge` say them.
"""

from __future__ import annotations

import math

from . import diagnose, judge, measure, progress, report, runs

NOT_RECORDED = "not recorded"  # `progress._who_started_it`'s words for a Controller nobody named


def _text(value) -> str | None:
    return value if isinstance(value, str) else None


def _whole(value) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _number(value) -> int | float | None:
    """A number as the record holds it, or None: never NaN or an infinity, which are not JSON."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if isinstance(value, int) or math.isfinite(value) else None


def _a_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _a_list(value) -> list:
    return value if isinstance(value, list) else []


# --- the chain ------------------------------------------------------------------------


def _back(run_id: str, account: dict, said: list[str]) -> list[tuple[str, dict]]:
    """The attempts from the first to this one, by `measure._chain`, and what stopped the walk, said."""
    chain, broken = measure._chain(run_id, account)
    earlier = chain[0][1].get("after")
    if broken:
        said.append("An earlier attempt of this task could not be read, so the attempts before "
                    f"{chain[0][0]} are not listed.")
    elif isinstance(earlier, str) and earlier in {seen for seen, _ in chain}:
        said.append(f"The records of this task's attempts name each other in a loop at {chain[0][0]}, "
                    "so each attempt is listed once.")
    elif earlier is not None:
        said.append(f"Attempt {chain[0][0]} names an earlier attempt that is not a run id, so nothing "
                    "before it is listed.")
    return chain


def _forward(chain: list[tuple[str, dict]], records: dict[str, dict], said: list[str]) -> list[tuple[str, dict]]:
    """The chain carried on past its last attempt: each time, the newest attempt whose `after` names it."""
    seen = {run_id for run_id, _ in chain}
    current = chain[-1][0]
    for _ in range(len(records)):
        later = sorted(run_id for run_id, account in records.items()
                       if account.get("after") == current and "direct" not in account)
        if not later:
            break
        if later[-1] in seen:
            said.append(f"The records of this task's attempts name each other in a loop at {later[-1]}, "
                        "so each attempt is listed once.")
            break
        current = later[-1]
        seen.add(current)
        chain.append((current, records[current]))
    return chain


# --- one attempt ------------------------------------------------------------------------


def _checks(judgement: dict) -> list[dict]:
    found = []
    for check in _a_list(judgement.get("checks")) + _a_list(judgement.get("hidden_checks")):
        if not isinstance(check, dict):
            continue
        command = _text(check.get("command"))
        found.append({"name": judge.check_head(command) if command is not None else None,
                      "exit_code": _whole(check.get("exit_code"))})
    return found


def _review(account: dict, judgement: dict) -> dict | None:
    given = runs._its_review(account, judgement) if judgement else None
    if given is None:
        return None
    findings = given.get("findings")
    return {"verdict": _text(given.get("verdict")), "harness": _text(given.get("harness")),
            "model": _text(given.get("model")),
            "findings": len(findings) if isinstance(findings, list) else None,
            "recorded": _text(given.get("recorded"))}


def _attributed(account: dict) -> dict | None:
    attributed = account.get("attributed")
    if not isinstance(attributed, dict):
        return None
    return {"whose": report._whose(account), "why": _text(attributed.get("why")), "by": _text(attributed.get("by"))}


def _usage(usage) -> dict | None:
    if not isinstance(usage, dict):
        return None
    return {"moved": _number(measure.delegate_tokens(usage)),
            "cache_read": _whole(_a_dict(usage.get("cache")).get("read")),
            "input": _whole(usage.get("input")), "output": _whole(usage.get("output")),
            "reasoning": _whole(usage.get("reasoning"))}


def _live(run_id: str, account: dict, said: list[str]) -> dict | None:
    """`progress.read` for an attempt that has not ended: what the harness has said so far. None once it has."""
    if account.get("ended") is not None:
        return None
    try:
        return progress.read(run_id)
    except Exception as error:  # noqa: BLE001 -- said, and the rest of the document stands
        said.append(progress.could_not_say(error, f"how attempt {run_id} is going"))
        return None


def _asked(given) -> list[dict]:
    return [{"at": _text(one.get("at")), "tool": _text(one.get("tool"))}
            for one in _a_list(given) if isinstance(one, dict)]


def _questions(run_id: str, account: dict, said: list[str]) -> list[dict]:
    try:
        read = progress._the_questions(run_id, account)
    except Exception as error:  # noqa: BLE001 -- said, and the rest of the document stands
        said.append(progress.could_not_say(error, f"what attempt {run_id}'s delegate asked"))
        return []
    if read.get("questions_unread"):
        said.append(f"Attempt {run_id}'s ask folder holds more than Routemark reads, so not every "
                    "question is listed.")
    found = []
    for one in _a_list(read.get("questions")):
        if isinstance(one, dict):
            found.append({"number": _whole(one.get("number")), "at": _text(one.get("at")),
                          **({"answered_at": _text(one.get("answered_at"))} if "answered_at" in one else {})})
    return found


def _attempt(run_id: str, account: dict, live: dict | None, said: list[str]) -> dict:
    judgement = _a_dict(account.get("judgement"))
    usage = account.get("usage")
    findings = judge.the_findings_of(judgement.get("credential_scan")) if judgement else None
    return {
        "run": run_id,
        "after": _text(account.get("after")),
        "started": _text(account.get("started")),
        "ended": _text(account.get("ended")),
        "exit_code": _whole(account.get("exit_code")),
        "seconds": _number(account.get("seconds")),
        "steps": _whole(_a_dict(live["usage"] if live else usage).get("steps")),
        "resumed": account.get("resumed") is True,
        "did_work": bool(live["did_work"]) if live else diagnose.did_work(account),
        "asked": _asked(live["asked"] if live else account.get("asked")),
        "questions": _questions(run_id, account, said),
        "judged": _text(judgement.get("judged")),
        "checks": _checks(judgement),
        "credential_findings": None if findings is None else len(findings),
        "review": _review(account, judgement),
        "attributed": _attributed(account),
        "delegate_usage": _usage(usage),
    }


# --- the task ---------------------------------------------------------------------------


def _merge(chain: list[tuple[str, dict]]) -> dict | None:
    for _, account in reversed(chain):
        merged = account.get("merge")
        if isinstance(merged, dict):
            accepted = merged.get("accepted")
            return {"at": _text(merged.get("at")), "commit": _text(merged.get("commit")),
                    "branch": _text(merged.get("branch")),
                    "accepted": len(accepted) if isinstance(accepted, list) else None}
    return None


def _figures(chain: list[tuple[str, dict]]) -> tuple[int | None, int | None]:
    """MEAS-7's two figures for the task, as `report` figures a task's row: off its last attempt's cost, if merged."""
    last = chain[-1][1]
    cost = last.get("cost")
    if not isinstance(last.get("merge"), dict) or not isinstance(cost, dict) or "absent" in cost:
        return None, None
    return _number(measure.tokens_moved_to_delegate(cost)), measure.controller_estimate(cost)


def _read_command(run_id: str, account: dict, live: dict | None) -> tuple[str | None, str | None]:
    """The harness's own command to read the run's session, and the sentence said in its place once the box the
    session lived in is gone: `progress.read_command_of`, the one rule the terminal reads too, so the page never
    hands out a command `progress` has stopped printing (the speed round's row 3)."""
    if live is not None:
        return _text(live.get("read_command")), _text(live.get("read_command_gone"))
    session = account.get("session")
    command, _, gone = progress.read_command_of(run_id, account, session if isinstance(session, str) else None,
                                                judge.where_a_run_is_kept(run_id))
    return _text(command), _text(gone)


def _part(said: list[str], what: str, failed, work, *given):
    """One part of the document, or `failed` and a line saying it could not be worked out."""
    try:
        return work(*given)
    except Exception as error:  # noqa: BLE001 -- a part that fails never takes the rest down
        said.append(progress.could_not_say(error, what))
        return failed


def build(run_id) -> dict | None:
    """The document for the task the run `run_id` is an attempt of, or None for no such run. Never raises."""
    if not isinstance(run_id, str) or not judge.RUN_ID.fullmatch(run_id):
        return None  # from the address: nothing that is not a run id is ever part of a path
    try:
        _, account = judge._read(run_id)
    except Exception:  # noqa: BLE001 -- unreadable in any way (not UTF-8, too deep): no document
        return None
    if not isinstance(account, dict):
        return None
    try:
        return _built(run_id, account)
    except Exception:  # noqa: BLE001 -- every part says its own failure; this is the last resort
        return None


def _built(run_id: str, account: dict) -> dict:
    said: list[str] = []
    records = _part(said, "which other runs Routemark has", {}, progress._records_that_read)
    chain = _part(said, "the earlier attempts of this task", [(run_id, account)], _back, run_id, account, said)
    chain = _part(said, "the later attempts of this task", chain, _forward, chain, records, said)
    controller = _part(said, "which Controller started this task", None, progress._who_started_it,
                       run_id, account, records)
    moved, estimate = _part(said, "what this task moved to the delegate", (None, None), _figures, chain)
    live = {attempt_id: _live(attempt_id, attempt, said) for attempt_id, attempt in chain}
    read_command, read_command_gone = _part(said, "the harness's own command to read this run's session",
                                            (None, None), _read_command, run_id, account, live.get(run_id))
    return {
        "run": run_id,
        "task_run": chain[0][0],
        "project": _text(account.get("project")),
        "kind": _part(said, "the kind of this task", None, report._kind_of, {"first": chain[0][1]}),
        "controller": None if controller in (None, NOT_RECORDED) else _text(controller),
        "harness": _text(account.get("harness")),
        "provider": _text(account.get("provider")),
        "model": _text(account.get("model")),
        "tokens_moved_to_delegate": moved,
        "controller_estimate": estimate,
        "read_command": read_command,
        # The sentence in the command's place when the box it pointed into is gone (`progress.read_command_of`).
        "read_command_gone": read_command_gone,
        "merge": _part(said, "how this task merged", None, _merge, chain),
        "attempts": [_part(said, f"attempt {attempt_id}", {"run": attempt_id}, _attempt, attempt_id, attempt,
                           live[attempt_id], said)
                     for attempt_id, attempt in chain],
        "could_not_say": said,
    }
