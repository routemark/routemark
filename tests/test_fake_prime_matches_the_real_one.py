"""What the REAL Prime 0.10.1 streamed on 2026-10-23, pinned against the fake (ROU-103).

ROU-103's Done condition is the founder's real Prime run, read afterwards, with "the fake taught whatever
the real stream shows". Three real runs on the MacBook that night (the Acme backend, Prime 0.10.1
on kimi-coding/k3; 13, 39 and 65 minutes) were read for event TYPES, KEYS and value types only, never their
text. Every `message_update` was kept without its top-level `message` (0 of 125,745 kept one), and the
stream carried three things the fake did not:

* a message whose role is `custom` (`message_start` and `message_end`, keys role, customType, content,
  display, details{digest, stateFingerprint}, timestamp), first in the turn, before the echoed task;
* `tool_execution_progress` (keys toolCallId, toolName, elapsedMs) between a tool call's
  `tool_execution_start` and `tool_execution_end`;
* `goal_update` (a `goal` with active, status, goalId, objective, tokensUsed, timeUsedSeconds,
  continuationsUsed, createdAt, noProgressStreak, updatedAt) after a tool call's `tool_execution_end` and
  before its result's message.

Each test failed against the fake before the fake was taught them. The last one holds what Routemark reads
of such a stream: the steps, the final words, the session and the kept log, as before.
"""

from __future__ import annotations

import json

from routemark.harnesses import prime
from test_harness_prime import _run_the_fake, install, machine  # noqa: F401  (fixtures)

CUSTOM_KEYS = {"role", "customType", "content", "display", "details", "timestamp"}
GOAL_KEYS = {"active", "status", "goalId", "objective", "tokensUsed", "timeUsedSeconds", "continuationsUsed",
             "createdAt", "noProgressStreak", "updatedAt"}
STEPS = 3


def _events(machine) -> tuple[str, list[dict]]:
    install(machine, models="fakeprovider/fake-model", steps=STEPS, final="all done")
    code, out, err = _run_the_fake(machine)
    assert code == 0, err
    return out, [json.loads(line) for line in out.splitlines() if line.strip()]


def _kinds(events: list[dict]) -> list[str]:
    """Each event's type, a message's with its role, as the real stream was read."""
    kinds = []
    for event in events:
        kind = event.get("type")
        if kind in ("message_start", "message_end") and isinstance(event.get("message"), dict):
            kind = f"{kind}/{event['message'].get('role')}"
        kinds.append(kind)
    return kinds


def test_the_fake_streams_a_custom_message_first_in_the_turn_before_the_task(machine):
    _, events = _events(machine)
    kinds = _kinds(events)
    assert "message_start/custom" in kinds and "message_end/custom" in kinds, kinds
    assert kinds.index("message_end/custom") < kinds.index("message_start/user"), kinds
    custom = next(event["message"] for event in events if _kinds([event]) == ["message_end/custom"])
    assert set(custom) == CUSTOM_KEYS
    assert set(custom["details"]) == {"digest", "stateFingerprint"}
    assert isinstance(custom["content"], str) and isinstance(custom["display"], bool)


def test_a_tool_call_reports_its_progress_and_the_goal_where_the_real_one_did(machine):
    _, events = _events(machine)
    kinds = _kinds(events)
    start, end = kinds.index("tool_execution_start"), kinds.index("tool_execution_end")
    assert "tool_execution_progress" in kinds[start:end], kinds[start:end + 1]
    progress = events[kinds.index("tool_execution_progress")]
    assert set(progress) == {"type", "toolCallId", "toolName", "elapsedMs"}
    assert progress["toolCallId"] == events[start]["toolCallId"]
    goal_at = kinds.index("goal_update")
    assert end < goal_at < kinds.index("message_start/toolResult"), kinds
    assert set(events[goal_at]) == {"type", "goal"} and set(events[goal_at]["goal"]) == GOAL_KEYS


def test_what_routemark_reads_of_such_a_stream_is_what_it_read_before(machine):
    """The custom message is neither the delegate's words nor a step, and the two new events and a tool
    result's start are kept whole in the log, as every line that is not an update is."""
    out, events = _events(machine)
    assert {"goal_update", "tool_execution_progress", "message_end/custom",
            "message_start/toolResult"} <= set(_kinds(events))
    found = prime.read(out)
    assert found["message"] == "all done"
    assert found["usage"]["steps"] == STEPS
    assert found["session"] == events[0]["id"]
    kept = prime.kept_of_a_stream()
    for line in out.splitlines():
        if ('"goal_update"' in line or '"tool_execution_progress"' in line or '"role":"custom"' in line
                or ('"message_start"' in line and '"role":"toolResult"' in line)):
            assert kept.line(line) is line, line[:80]
