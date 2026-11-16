"""MEAS-9, the adapters' half: what a harness's LAST step was sent, on `last_step`.

A session's size is what the harness reported its last step was sent: what it was sent fresh and
what it re-read, of that one step and never a sum over steps. Each adapter reads the pair off its
harness's own step event (OpenCode's `part.tokens.input` and `part.tokens.cache.read`; Prime's
`input` and `cacheRead`) and puts it on `last_step` as `input` and `cache_read`. A value that is
not a number is left out, never guessed, and then neither is there: half a size is not a size.

Streams written by hand in the shape each harness's own events take; nothing here runs a harness.
"""

from __future__ import annotations

import json

import pytest

from routemark.harnesses import opencode, prime

SESSION = "ses_fake00000000000000000000001"


# --- OpenCode ---------------------------------------------------------------------------------------


def _opencode_step(tokens, reason="tool-calls") -> list[str]:
    def event(kind: str, part: dict) -> str:
        return json.dumps({"type": kind, "timestamp": 1234567890000, "sessionID": SESSION, "part": part})

    return [event("step_start", {"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1", "type": "step-start"}),
            event("step_finish", {"id": "prt_3", "sessionID": SESSION, "messageID": "msg_1", "type": "step-finish",
                                  "reason": reason, "cost": 0.5, "tokens": tokens})]


def _opencode_tokens(fresh, reread) -> dict:
    return {"total": 0, "input": fresh, "output": 45, "reasoning": 0, "cache": {"read": reread, "write": 0}}


def test_opencodes_last_step_carries_what_that_one_step_was_sent_and_never_a_sum():
    """The numbers of one real night's last attempt (2026-10-10): its last step was sent 1,554 fresh
    and re-read 702,680. The steps before it were sent other amounts."""
    output = "\n".join([*_opencode_step(_opencode_tokens(900, 5000)),
                        *_opencode_step(_opencode_tokens(40, 650000)),
                        *_opencode_step(_opencode_tokens(1554, 702680), reason="stop")])
    found = opencode.read(output)
    assert (found["last_step"].get("input"), found["last_step"].get("cache_read")) == (1554, 702680), \
        found["last_step"]
    # The run's usage is still the sum over its steps: the pair is beside it, not in its place.
    assert found["usage"]["input"] == 900 + 40 + 1554 and found["usage"]["cache"]["read"] == 5000 + 650000 + 702680


@pytest.mark.parametrize("tokens", [
    _opencode_tokens("1554", 702680),
    _opencode_tokens(1554, "702680"),
    _opencode_tokens(True, 702680),
    _opencode_tokens(1554, None),
    {"input": 1554, "output": 45},                      # no cache counter at all
    {"input": 1554, "output": 45, "cache": "702680"},   # a word where the cache's counters go
    {"output": 45, "cache": {"read": 702680}},          # nothing said of what was sent fresh
])
def test_an_opencode_step_with_anything_but_a_number_in_either_place_gives_neither(tokens):
    output = "\n".join([*_opencode_step(_opencode_tokens(900, 5000)), *_opencode_step(tokens, reason="stop")])
    last = opencode.read(output)["last_step"]
    assert "input" not in last and "cache_read" not in last, last
    # What was read of that step before this round is read as it was.
    assert last["reason"] == "stop" and last["output"] == 45, last


def test_opencodes_reading_line_by_line_says_the_same_pair_as_read():
    """`read` IS `Reading` fed every line (the contract): the pair is in both, never in one."""
    lines = [*_opencode_step(_opencode_tokens(900, 5000)), *_opencode_step(_opencode_tokens(1554, 702680))]
    told = opencode.reading()
    for line in lines:
        told.line(line)
    assert told.so_far()["last_step"] == opencode.read("\n".join(lines))["last_step"]
    assert told.so_far()["last_step"].get("cache_read") == 702680, told.so_far()["last_step"]


# --- Prime ------------------------------------------------------------------------------------------


def _prime_call(fresh, reread, stop="toolUse") -> str:
    usage = {"input": fresh, "output": 45, "cacheRead": reread, "cacheWrite": 0, "totalTokens": 0,
             "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0.5}}
    return json.dumps({"type": "message_end", "message": {
        "role": "assistant", "content": [{"type": "text", "text": "done"}], "api": "fake",
        "provider": "fakeprovider", "model": "fake-model", "usage": usage, "stopReason": stop, "timestamp": 0}})


_PRIME_HEADER = json.dumps({"type": "session", "version": 3, "id": SESSION,
                            "timestamp": "2026-01-01T00:00:00.000Z", "cwd": "/somewhere"})


def test_primes_last_step_carries_what_that_one_call_was_sent_and_never_a_sum():
    output = "\n".join([_PRIME_HEADER, _prime_call(900, 5000), _prime_call(40, 650000),
                        _prime_call(1554, 702680, stop="stop")])
    found = prime.read(output)
    assert (found["last_step"].get("input"), found["last_step"].get("cache_read")) == (1554, 702680), \
        found["last_step"]
    assert found["usage"]["input"] == 900 + 40 + 1554 and found["usage"]["cache"]["read"] == 5000 + 650000 + 702680


@pytest.mark.parametrize("fresh, reread", [("1554", 702680), (1554, "702680"), (True, 702680), (1554, None),
                                           (None, 702680), ([1554], 702680)])
def test_a_prime_call_with_anything_but_a_number_in_either_place_gives_neither(fresh, reread):
    output = "\n".join([_PRIME_HEADER, _prime_call(900, 5000), _prime_call(fresh, reread, stop="stop")])
    last = prime.read(output)["last_step"]
    assert "input" not in last and "cache_read" not in last, last
    assert last["reason"] == "stop" and last["output"] == 45, last


def _prime_refused(usage: dict, stop="error") -> str:
    """A call the provider refused, as Prime writes one: no content, its own error words, `stopReason` error."""
    return json.dumps({"type": "message_end", "message": {
        "role": "assistant", "content": [], "api": "fake", "provider": "fakeprovider", "model": "fake-model",
        "usage": usage, "stopReason": stop, "errorMessage": "429 You have reached your usage limit", "timestamp": 0}})


_EVERY_COUNTER_0 = {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 0,
                    "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0}}


def test_a_prime_call_refused_with_every_counter_0_leaves_what_the_call_before_it_was_sent_where_it_was():
    """Prime's refused calls carry every counter 0 (its real refusals, `tests/test_harness_prime.py`),
    and Prime exits 0 all the same. The adapter already reads those zeros as nothing reported: a refused
    call is not a step and "its usage is added only if it reported any". Read as a size they would be
    said as "Its session now stands at 0 tokens" of a session that had been sent 39,400 the call before.
    A call that failed is not a step, so the size is still what the harness reported its last step was
    sent: the pair of the call before stays where it was, as OpenCode's last finished step stands after
    an error. How the run ended is the refused call's, read as it always was."""
    output = "\n".join([_PRIME_HEADER, _prime_call(39000, 0), _prime_call(400, 39000),
                        _prime_refused(_EVERY_COUNTER_0)])
    found = prime.read(output)
    last = found["last_step"]
    assert last["reason"] == "error" and found["ended_in_error"] is True, found
    assert (last["output"], last["said"], last["called_a_tool"], last["thought"]) == (0, False, False, False), last
    assert (last.get("input"), last.get("cache_read")) == (400, 39000), \
        f"what the last call that finished was sent is not where it was: {last}"
    assert found["usage"]["steps"] == 2 and found["usage"]["input"] == 39400, "the usage is not as it was"

    from routemark import progress

    said = progress.used_said({"harness": "prime", "usage": found["usage"], "last_step": last})
    assert not any("stands at 0 tokens" in line for line in said), said
    assert said[:2] == [
        "This attempt so far: 39,490 tokens moved to the delegate and 39,000 cache reads, as prime counted them.",
        "Its session now stands at 39,400 tokens. Every further step in this session sends all of that again.",
    ], "an attempt that did real work and then met a refusal is not said what it used"


def test_a_prime_run_whose_only_call_was_refused_with_every_counter_0_has_no_pair_at_all():
    """Absent, never zero: no call finished, so nothing reported what a step was sent, and no size is
    made of the refused call's zeros."""
    found = prime.read("\n".join([_PRIME_HEADER, _prime_refused(_EVERY_COUNTER_0)]))
    last = found["last_step"]
    assert last["reason"] == "error" and found["usage"] is None, found
    assert "input" not in last and "cache_read" not in last, last

    from routemark import progress

    assert progress.used_said({"harness": "prime", "usage": found["usage"], "last_step": last}) == []


def test_primes_reading_line_by_line_says_the_same_pair_as_read_after_a_refused_call():
    """`read` IS `Reading` fed every line (the contract): what a hold compares while the run goes."""
    lines = [_PRIME_HEADER, _prime_call(39000, 0), _prime_call(400, 39000), _prime_refused(_EVERY_COUNTER_0),
             _prime_refused(_EVERY_COUNTER_0)]
    told = prime.reading()
    for line in lines:
        told.line(line)
    assert told.so_far()["last_step"] == prime.read("\n".join(lines))["last_step"]
    assert told.so_far()["last_step"].get("cache_read") == 39000, told.so_far()["last_step"]


def test_a_prime_call_that_was_refused_and_did_report_what_it_was_sent_keeps_the_pair():
    aborted = dict(_EVERY_COUNTER_0, input=400, cacheRead=39000)
    output = "\n".join([_PRIME_HEADER, _prime_call(39000, 0), _prime_refused(aborted, stop="aborted")])
    last = prime.read(output)["last_step"]
    assert (last.get("input"), last.get("cache_read")) == (400, 39000), last
    # A refused call after it that reported nothing changes nothing about the pair: what was there stays.
    after = prime.read("\n".join([output, _prime_refused(_EVERY_COUNTER_0)]))["last_step"]
    assert (after.get("input"), after.get("cache_read")) == (400, 39000), after


def test_a_prime_usage_that_is_not_an_object_gives_neither_and_never_raises():
    said = json.loads(_prime_call(1, 2, stop="stop"))
    said["message"]["usage"] = "a word where the usage goes"
    last = prime.read("\n".join([_PRIME_HEADER, json.dumps(said)]))["last_step"]
    assert "input" not in last and "cache_read" not in last, last


# --- the contract says so ---------------------------------------------------------------------------


def test_the_adapter_contract_names_the_pair_on_last_step():
    from routemark import harnesses

    said = " ".join(harnesses.__doc__.split())
    assert '"input"' in said and '"cache_read"' in said, "the contract's docstring does not name the pair"
    assert "MEAS-9" in said
