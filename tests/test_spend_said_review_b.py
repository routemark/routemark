"""Reviewer B of the MEAS-9 round (`work/spend-said`): can it ever get in the way?

Every test in this file FAILED on the builder's branch (`work/spend-said-build` at 623923dd), each on
its own assertion, and passes since the round's fix pass. They were a reviewer's findings for the
coordinator to triage: the tests of the two that were fixed are kept, with what they assert as it was
written, and a finding that was parked took its test with it.

What they show, in the order they are written:

1. `progress` used to say the harness's own figure of any run that reported one ("reported a cost of
   N, in its own unit"). That line is gone, and as built the sentence that took its place was said
   only when ALL of the new lines could be worked out. So where they could not, `progress` said no
   figure at all, which is less than it said before the round. Shown twice: a Prime run whose last
   call the provider refused (an honest situation: a usage limit met after real work), and the walk
   over the run records made to raise. Since the fix pass each sentence stands on its own (the
   founder's "2 A" of 2026-10-11), and a refused call that reported nothing leaves the session's
   size where it stood.
2. `progress` said "so far" of an attempt whose harness has ENDED (Routemark is finishing its own
   checks of the copy), on the lines straight after its own line that, for that very reason, does not.

Parked, and their tests not kept: `wait --json` (and `delegate --json`) print none of the lines and
still read every run record there is to work them out; and one run record that will not decode
(bytes that are not UTF-8) costs every run on the machine its fourth sentence, since `judge._read`
does not turn that into the Problem the walk skips.

No test here names a real person, account or path.
"""

from __future__ import annotations

import json

from routemark import cli, progress, state
from test_delegate import go, ready, record_of  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixture)
from test_progress import fake_conf
from test_project import repo  # noqa: F401  (fixture)

SESSION = "ses_fake00000000000000000000001"
PROJECT = "/home/sam/orders-app"


def _planted(run_id: str, record: dict, log: list[str]) -> str:
    """A run under the pretend home, made and marked by Routemark's own code: its record and its kept log."""
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, **record}))
    (where / progress.LOG).write_text("\n".join(log) + "\n")
    return run_id


# --- 1. where the new lines are left out, `progress` no longer says the figure it said before ---------


def _prime_call(fresh: int, reread: int, cost: float) -> str:
    """One finished model call, as Prime writes it (the shape `tests/test_meas_9_last_step_sizes.py` uses)."""
    usage = {"input": fresh, "output": 45, "cacheRead": reread, "cacheWrite": 0, "totalTokens": 0,
             "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": cost}}
    return json.dumps({"type": "message_end", "message": {
        "role": "assistant", "content": [{"type": "text", "text": "working"}], "api": "fake",
        "provider": "fakeprovider", "model": "fake-model", "usage": usage, "stopReason": "toolUse", "timestamp": 0}})


def _prime_refused() -> str:
    """A call the provider refused, as Prime writes one: every counter 0, its own error words, exit 0 all the same."""
    usage = {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 0,
             "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0}}
    return json.dumps({"type": "message_end", "message": {
        "role": "assistant", "content": [], "api": "fake", "provider": "fakeprovider", "model": "fake-model",
        "usage": usage, "stopReason": "error", "errorMessage": "429 You have reached your usage limit",
        "timestamp": 0}})


def test_progress_still_says_the_figure_of_a_prime_run_whose_last_call_the_provider_refused(machine, capsys):  # noqa: F811
    """Two calls of real work at 0.37 each by Prime's own figure, then the provider's usage limit.

    Before this round `progress` said "prime reported a cost of 0.74, in its own unit." of this run.
    As built, the adapter left the pair off a refused call's `last_step` (absent, never zero),
    `used_said` said nothing at all without a size, and the old line was gone: the run's figure was
    said nowhere. `delegate` and `wait` said nothing new of it either, at the very moment the lines
    are for.
    """
    from routemark.harnesses import prime

    header = json.dumps({"type": "session", "version": 3, "id": SESSION, "timestamp": "2026-01-01T00:00:00.000Z",
                         "cwd": "/somewhere"})
    log = [header, _prime_call(39000, 0, 0.37), _prime_call(400, 39000, 0.37), _prime_refused()]
    # The record as `delegate` writes one: what the adapter read of the harness's own words, onto the record.
    run_id = _planted("20261010T120000-0000b1",
                      {"project": PROJECT, "harness": "prime", "provider": "fakeprovider", "model": "fake-model",
                       "started": "2026-10-10T12:00:00+00:00", "ended": "2026-10-10T12:05:00+00:00", "exit_code": 0,
                       **prime.read("\n".join(log) + "\n")},
                      log)
    told = progress.read(run_id)
    assert told["steps"] == 2 and told["usage"]["cost"] == 0.74 and told["did_work"], "not the run this is about"
    assert record_of(machine, run_id)["usage"]["cost"] == 0.74, "the figure is not on the run's record"
    capsys.readouterr()
    assert cli.main(["progress", "--run", run_id]) == 0
    printed = capsys.readouterr().out
    assert "0.74" in printed, (
        "`progress` no longer says this run's figure anywhere (it said \"prime reported a cost of 0.74, in "
        f"its own unit.\" before the round):\n{printed}")


def test_with_the_walk_made_to_raise_progress_still_says_the_figure_it_said_before_the_round(ready, monkeypatch):  # noqa: F811
    """As built, `delegate` and `wait` fell back to exactly the words they had, and `progress` to LESS
    than it had: the cost line went with the round, and its replacement was left out with the rest.
    Since the fix pass the walk costs the fourth sentence only."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    told = progress.read(account["run"])

    def raising():
        raise RuntimeError("the walk over the run records broke")

    monkeypatch.setattr(progress, "_records_that_read", raising)
    lines = progress.said(told)
    assert any("1.50" in line for line in lines), (
        "with the totals not to be worked out, `progress` says no figure at all for a run that reported 1.50 "
        f"(before the round: \"opencode reported a cost of 1.50, in its own unit.\"):\n" + "\n".join(lines))


# --- 2. "so far" of an attempt whose harness has ended -------------------------------------------------


def _an_opencode_step() -> list[str]:
    def event(kind: str, part: dict) -> str:
        return json.dumps({"type": kind, "timestamp": 1234567890000, "sessionID": SESSION, "part": part})

    return [event("step_start", {"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1", "type": "step-start"}),
            event("step_finish", {"id": "prt_3", "sessionID": SESSION, "messageID": "msg_1", "type": "step-finish",
                                  "reason": "stop", "cost": 0.5,
                                  "tokens": {"total": 838, "input": 123, "output": 45, "reasoning": 0,
                                             "cache": {"read": 600, "write": 70}}})]


def test_progress_does_not_say_so_far_of_an_attempt_whose_harness_has_ended(machine):  # noqa: F811
    """While Routemark finishes its own checks of the copy (`harness_ended` on the record, no `ended`
    yet: minutes on a long transcript), `progress` says "2 step(s) finished: ..." WITHOUT "so far",
    because a harness that has ended did what it did. As built, the new lines straight after it said
    "so far"."""
    run_id = _planted("20261010T120000-0000b2",
                      {"project": PROJECT, "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
                       "started": "2026-10-10T12:00:00+00:00", "harness_ended": "2026-10-10T12:05:00+00:00",
                       "session": SESSION, "exit_code": 0},
                      _an_opencode_step() + _an_opencode_step())
    told = progress.read(run_id)
    assert told["finishing"] and told["ended"] is None, "the run is not one whose harness has ended"
    lines = progress.said(told)
    [counters] = [line for line in lines if "step(s) finished" in line]
    assert "so far" not in counters, "`progress` itself says so far of a harness that has ended"
    about_what_it_used = [line for line in lines if line.startswith("This attempt") or "own figure" in line]
    assert not any("so far" in line for line in about_what_it_used), (
        "the harness has ended, `progress`'s own line beside these says so, and these say so far:\n"
        + "\n".join([counters, *about_what_it_used]))
