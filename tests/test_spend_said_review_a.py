"""Reviewer A of the spend-said round (MEAS-9): does it do what MEAS-9 says, and nothing more?

Read against `docs/next-session-round-spend-said.md` and the row MEAS-9 in `docs/requirements.md`.

THE FIRST SECTION'S TESTS FAILED on the builder's branch (`work/spend-said-build` at 623923dd), each
on its own assertion, and pass since the round's fix pass: a finding each, the first two with two
tests. A fourth finding (a task's records read from disk twice) was parked, and its test went
with it.

THE SECOND SECTION'S TESTS PASSED there. Each pins something the builder's tests did not observe:
with the hand mutation named beside it, all 189 of the builder's MEAS-9 tests still passed, and the
test here fails. The fix pass kept all three.

Changed in the fix pass: the last test's sentence says "over 1 attempt" (the founder's "1 A" of
2026-10-11), and the first Prime test also looks for the session's size.

The fake OpenCode reports the same on every step: 123 sent fresh, 45 written, 600 re-read, and the
`cost` its settings name. So three steps at 0.5 a step moved 504 tokens, made 1,800 cache reads,
stand at a session of 723, and have a figure of 1.50.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from routemark import cli, delegate, progress, state, waiting
from routemark.harnesses import prime
from test_delegate import again, go, ready, record_of, reviewed  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixture)
from test_meas_9_used_said import at, attempt, plant, rid
from test_progress import fake_conf
from test_project import repo  # noqa: F401  (fixture)

MOVED = "This attempt: 504 tokens moved to the delegate and 1,800 cache reads, as opencode counted them."
STANDS = "Its session now stands at 723 tokens. Every further step in this session sends all of that again."
CARRIED_ON = "This carries on a session of 723 tokens. Every step of this attempt sends all of that again."


def _is_one_of_them(line: str) -> bool:
    return (line.startswith(("This attempt:", "This attempt so far:", "Its session now stands at",
                             "By the same figure")) or "'s own figure for this attempt" in line)


def _rewritten(ready, run_id: str, **facts) -> dict:
    """The run's record with these facts put on it, written back where Routemark keeps it."""
    where = ready[0] / "state" / "runs" / run_id / "run.json"
    record = {**json.loads(where.read_text()), **facts}
    where.write_text(json.dumps(record))
    return record


# =====================================================================================================
# FINDINGS: each of these failed on the builder's branch, and was fixed in the fix pass.
# =====================================================================================================

# --- 1. A run a person stopped, that did work, was said nothing of what it used by `wait` or `delegate` -
#
# MEAS-9: "When an attempt ends, `delegate` and `wait` say ...". The brief counted three shapes of a
# run's closing words (held, finished, ended having done work) and said all three are built in
# `waiting.ended_said`. There is a fourth, which never came through there: a run stopped by hand
# (`routemark stop`, or a Ctrl-C at `delegate`). The builder found that `delegate`'s words for a hold
# never came through `ended_said` either and added the lines there; the stop by hand was left as it
# was. `progress` says them of such a run, so the numbers are there to be said.


def test_wait_says_what_an_attempt_used_of_a_run_stopped_by_hand_that_did_work(ready, capsys):
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    run_id = account["run"]
    _rewritten(ready, run_id, exit_code=-15,
               stopped={"at": account["ended"], "by": "Sam", "signal": "SIGTERM", "pid": 1})
    assert MOVED in progress.said(progress.read(run_id)), "`progress` does not say them of this run either"
    capsys.readouterr()
    assert cli.main(["wait", "--run", run_id, "--no-judge"]) == 1
    printed = capsys.readouterr().out
    assert f"Run {run_id} was stopped by hand at " in printed, printed
    assert MOVED in printed and STANDS in printed, \
        f"`wait` said nothing of what an attempt stopped by hand used:\n{printed}"


def test_delegates_own_words_for_a_stop_by_hand_say_what_the_attempt_used(ready):
    """`delegate` after a Ctrl-C ends on `Problem(*delegate._what_a_stop_by_hand_says(account))`."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    stopped = _rewritten(ready, account["run"], exit_code=-2,
                         interrupted={"at": account["ended"], "by": "SIGINT", "terminal": True})
    # The one function that words them answers for this record: the numbers are there to be said.
    assert progress.used_said(stopped)[:2] == [MOVED, STANDS]
    said = "\n".join(delegate._what_a_stop_by_hand_says(stopped))
    assert "was stopped by hand at " in said, said
    assert MOVED in said and STANDS in said, \
        f"`delegate`'s closing words after a stop by hand say nothing of what the attempt used:\n{said}"


# --- 2. A Prime attempt that did work and then ended on a refused call was said nothing at all --------
#
# Prime writes a call its provider refused with every counter 0, and that call's facts take
# `last_step`'s place. The builder's rule (commit 2021e3fc) left the pair off such a `last_step`
# and put nothing in its place, so the size "cannot be worked out" and every sentence went with it:
# the tokens moved, the cache reads and the figure, all of which the two finished calls reported.
# The brief's size is "what the harness reported its last STEP was sent", and the adapter's own
# docstring says "a call that failed is not a step". OpenCode in the same situation (a provider's
# quota after two steps of work) is said all four: the builder's own
# `test_delegate_and_wait_say_them_of_a_run_that_did_work_and_then_failed`. Since the fix pass the
# pair of the call before stays where it was, and each sentence stands on its own besides.

_PRIME_SESSION = json.dumps({"type": "session", "version": 3, "id": "ses_fake0000000000000000000000p",
                             "timestamp": "2026-01-01T00:00:00.000Z", "cwd": "/somewhere"})


def _a_prime_call(usage: dict, stop: str, **more) -> str:
    return json.dumps({"type": "message_end", "message": {
        "role": "assistant", "content": [] if "errorMessage" in more else [{"type": "text", "text": "done"}],
        "api": "fake", "provider": "fakeprovider", "model": "fake-model", "usage": usage, "stopReason": stop,
        "timestamp": 0, **more}})


def _prime_usage(fresh: int, reread: int, figure: float) -> dict:
    return {"input": fresh, "output": 45 if fresh else 0, "cacheRead": reread, "cacheWrite": 0, "totalTokens": 0,
            "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": figure}}


def _a_prime_run_refused_after_two_calls_of_work() -> tuple[dict, dict]:
    """Its record and `progress.read` of it: two finished calls (sent 39,000, then 400 fresh over
    39,000 re-read, 0.5 each by Prime's own figure), then a call refused with every counter 0."""
    stream = "\n".join([_PRIME_SESSION, _a_prime_call(_prime_usage(39000, 0, 0.5), "toolUse"),
                        _a_prime_call(_prime_usage(400, 39000, 0.5), "toolUse"),
                        _a_prime_call(_prime_usage(0, 0, 0), "error",
                                      errorMessage="429 You have reached your usage limit")]) + "\n"
    run_id = "20261010T120000-0000bb"
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    ended = datetime.now(timezone.utc)
    record = {"run": run_id, "project": "/home/sam/orders-app", "harness": "prime", "provider": "fakeprovider",
              "model": "fake-model", "started": (ended - timedelta(minutes=5)).isoformat(timespec="seconds"),
              "ended": ended.isoformat(timespec="seconds"), "seconds": 300.0, "exit_code": 0,
              "copy": "/home/sam/.routemark/work/" + run_id, **prime.read(stream)}
    (where / "run.json").write_text(json.dumps(record))
    (where / progress.LOG).write_text(stream)
    told = progress.read(run_id)
    assert told["did_work"] and told["failed"] and told["steps"] == 2, told
    assert record["usage"]["input"] + record["usage"]["output"] == 39490 and record["usage"]["cost"] == 1.0
    return record, told


def test_a_prime_attempt_that_did_work_and_ended_on_a_refused_call_is_said_what_it_used(machine):
    record, told = _a_prime_run_refused_after_two_calls_of_work()
    lines, command = waiting.ended_said(record, told)
    assert lines[0] == "prime ran for 300.0s and 2 step(s) finished.", lines[0]
    assert command == f"routemark judge --run {record['run']}"
    assert "This attempt: 39,490 tokens moved to the delegate and 39,000 cache reads, as prime counted them." \
        in lines, ("an attempt that moved 39,490 tokens and reported a figure of 1.00 ended with none of the "
                   f"sentences: {[line for line in lines if _is_one_of_them(line)]}")
    # Added in the fix pass: the size is what the last call that finished was sent, 400 fresh over 39,000.
    assert "Its session now stands at 39,400 tokens. Every further step in this session sends all of that again." \
        in lines, [line for line in lines if _is_one_of_them(line)]


def test_progress_still_says_primes_own_figure_for_such_an_attempt(machine):
    """Before this round `progress` said of this very record "prime reported a cost of 1.00, in its own
    unit." (run under the round branch's code to see it). That line is gone, as the brief says, and
    here nothing took its place: the figure is said nowhere."""
    _, told = _a_prime_run_refused_after_two_calls_of_work()
    lines = progress.said(told)
    assert "2 step(s) finished: 39400 input, 90 output, 0 total, as prime reported them." in lines, lines
    assert not any("reported a cost" in line for line in lines)
    assert "prime's own figure for this attempt is 1.00. That is prime's sum from its own price list, not your " \
           "bill." in lines, f"`progress` says no figure at all of an attempt whose harness reported 1.00: {lines}"


# --- 3. `progress` said "so far" of what was used after the harness had ended -------------------------
#
# While Routemark finishes its own checks of the copy the harness has ended and the record has not.
# `progress` and `wait` drop "so far" from then on ("a harness that has ended did what it did",
# `waiting.still_said`; `progress.said`'s own `so_far`). The line of the harness's counters, straight
# above, said "2 step(s) finished:"; the sentences under it said "This attempt so far:".


def _two_steps() -> str:
    session = "ses_fake00000000000000000000001"

    def event(kind: str, part: dict) -> str:
        return json.dumps({"type": kind, "timestamp": 1234567890000, "sessionID": session, "part": part})

    step = [event("step_start", {"id": "prt_1", "sessionID": session, "messageID": "msg_1", "type": "step-start"}),
            event("step_finish", {"id": "prt_3", "sessionID": session, "messageID": "msg_1", "type": "step-finish",
                                  "reason": "stop", "cost": 0.5,
                                  "tokens": {"total": 838, "input": 123, "output": 45, "reasoning": 0,
                                             "cache": {"read": 600, "write": 70}}})]
    return "\n".join(step + step) + "\n"


def test_progress_says_no_so_far_of_what_was_used_once_the_harness_has_ended(machine):
    run_id = "20261010T120000-0000aa"
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    now = datetime.now(timezone.utc)
    (where / "run.json").write_text(json.dumps({
        "run": run_id, "project": "/home/sam/orders-app", "harness": "opencode", "provider": "fakeprovider",
        "model": "fake-model", "started": (now - timedelta(minutes=5)).isoformat(timespec="seconds"),
        "harness_ended": (now - timedelta(seconds=20)).isoformat(timespec="seconds")}))
    (where / progress.LOG).write_text(_two_steps())
    told = progress.read(run_id)
    assert told["finishing"] and told["ended"] is None, told
    lines = progress.said(told)
    [counters] = [line for line in lines if " step(s) finished" in line]
    assert counters.startswith("2 step(s) finished: "), counters  # no "so far": the rule as it was
    used = [line for line in lines if _is_one_of_them(line)]
    assert len(used) == 3, lines
    assert not any("so far" in line for line in used), \
        f"under {counters!r}, what the ended harness used is said as still going: {used}"


# =====================================================================================================
# PINS: each of these passed on the builder's branch, and fails with the mutation named beside it,
# which none of the builder's tests noticed.
# =====================================================================================================


def test_wait_says_them_of_a_run_recorded_before_this_release_from_its_kept_log(ready, capsys):
    """Mutation: `waiting.ended_said` calls `progress.used_said(account)` without `told` (all three).

    `ended_said`'s docstring says the lines are worked out "from the record and from `told`, the
    adapter's reading of the kept log". Only the reading gives a size for a record written before
    the adapters read the pair, and nothing observed `wait` saying them of one."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    run_id = account["run"]
    kept = record_of(ready[0], run_id)
    _rewritten(ready, run_id, last_step={name: value for name, value in kept["last_step"].items()
                                         if name not in ("input", "cache_read")})
    assert "cache_read" not in record_of(ready[0], run_id)["last_step"]
    capsys.readouterr()
    assert cli.main(["wait", "--run", run_id, "--no-judge"]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert MOVED in printed and STANDS in printed, printed


def test_a_continuation_reads_no_kept_log_when_the_record_has_the_size(ready, monkeypatch):
    """A continuation whose earlier record has the size says the sentence and reads no kept log for it.

    Written when `delegate._the_session_carried_on_said` read the kept log for a record WITHOUT the
    size, to hold that it did not for one with it. That read is gone altogether now (the founder's
    "A" of 2026-10-11): `test_meas_9_carried_on.py` holds the other half. A kept log can be hundreds
    of megabytes (374 MB, the F2 round), and this is before the harness starts."""
    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)
    asked: list[str] = []
    real = progress._what_has_been_said
    monkeypatch.setattr(progress, "_what_has_been_said", lambda where: asked.append(str(where)) or real(where))
    account, said = again(ready, first)
    assert account["resumed"] is True and CARRIED_ON in said, said
    assert asked == [], f"a kept log was read for a record that has the size: {asked}"


def test_another_attempt_that_ended_at_the_same_moment_is_in_the_24_hours(machine):
    """Mutation: `in_the_day_up_to` takes one attempt at the moment itself and not every one
    (`bisect.bisect_right(whens, at)` made `bisect.bisect_left(whens, at) + 1`).

    "Up to and including this attempt's end". A record's `ended` is written to the second, so two
    attempts side by side can end at the same one."""
    plant(rid(1), attempt(2.00, at(), project="/home/sam/another-app"))
    record = plant(rid(2), attempt(1.00, at()))
    assert progress.used_said(record)[3] == ("By the same figure, this task so far is 1.00 over 1 attempt, and "
                                             "this machine's last 24 hours are 3.00 over 2 attempts.")
