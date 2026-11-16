"""The review of Track B (round of 2026-10-08): Prime's kept log holds each update's new text once.

Each test here asserts the CORRECT behaviour, so it is red on the builder's commit
(`e78803338c4c6e127ab619c6bdd31e54990d39db`) and green once the defect is fixed. Every value is
synthetic and built in the file. No harness is started and no provider is called.

The one finding: a reply that never got its end loses its last whole copy as soon as Prime writes
anything of ANOTHER message of the assistant's on the same stream.

The round's brief, Track B, "A message that never finished": "Keep the last update's whole copy for a
message that has no end, so that what the scan sees of an unfinished message is not less than today."

What Prime writes when a reply's stream throws something other than an abort, read in its 0.9.3
source (the case the builder's own note in `harnesses/prime.py` names as a message with no end):

* `packages/agent/src/agent-loop.ts`, the end of `streamAssistantResponse`: the error is rethrown, and
  the message being written gets no `message_end`;
* `packages/agent/src/agent.ts`, `handleRunFailure`: the run then writes a `message_start`, a
  `message_end` and an `agent_end` for a FAILURE message of its own: role "assistant", content one
  empty text, `stopReason` "error", the error's words in `errorMessage`.

`prime._KeptOfAStream.line` forgets the remembered update at ANY `message_end` whose role is
"assistant", so the failure message's end, which holds nothing of the unfinished reply, is taken for
the reply's own; and each later update replaces the one remembered, whichever message it belongs to.
The kept log and the scan then hold the unfinished reply piece by piece only, where every update
kept whole held it whole. No real run has shown either stream: both are built here from the source.
"""

from __future__ import annotations

import json

import pytest

from routemark import credentials, progress
from routemark.harnesses import prime

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
WITNESS = "THE-DELEGATE-SAID-THIS"
_USAGE = {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 0}


def _written(event) -> str:
    """One event as Prime writes it: JavaScript's `JSON.stringify`, no spaces, beyond ASCII as itself."""
    return json.dumps(event, ensure_ascii=False, separators=(",", ":"))


def _message(parts, **more) -> dict:
    return {"role": "assistant", "content": parts, "api": "openai-completions", "provider": "fakeprovider",
            "model": "fake-model", "usage": _USAGE, "stopReason": "stop", "timestamp": 0, **more}


def _update(so_far: str, event: dict) -> str:
    """A `message_update` in the order Prime's client writes one: type, message, assistantMessageEvent."""
    return _written({"type": "message_update", "message": _message([{"type": "text", "text": so_far}]),
                     "assistantMessageEvent": event})


def _a_reply_that_never_ended() -> list[str]:
    """A reply whose stream stopped mid-text: a key the model wrote in two updates, so it is whole in
    no update's new text, and no `text_end` or `message_end` after them."""
    half = len(SYNTHETIC_KEY) // 2
    first, second = f"the key {SYNTHETIC_KEY[:half]}", f"{SYNTHETIC_KEY[half:]} {WITNESS}"
    return [_written({"type": "session", "version": 3, "id": "01fake00-0000-7000-8000-000000000001"}),
            _written({"type": "agent_start"}),
            _written({"type": "turn_start"}),
            _written({"type": "message_start", "message": _message([])}),
            _update("", {"type": "text_start", "contentIndex": 0}),
            _update(first, {"type": "text_delta", "contentIndex": 0, "delta": first}),
            _update(first + second, {"type": "text_delta", "contentIndex": 0, "delta": second})]


# `agent.ts`, `handleRunFailure` (0.9.3): the message a run that threw writes about itself.
_FAILURE = _message([{"type": "text", "text": ""}], stopReason="error",
                    errorMessage="Cannot read properties of undefined (reading 'content')")

_WHAT_PRIME_WRITES_NEXT = {
    # The run failed: `message_start`, `message_end` and `agent_end` for the failure message.
    "the-failure-message-of-a-run-that-threw": [
        _written({"type": "message_start", "message": _FAILURE}),
        _written({"type": "message_end", "message": _FAILURE}),
        _written({"type": "agent_end", "messages": [_FAILURE]})],
    # The run carried on: another reply is streamed, and its stream is the one that stops with the
    # client. The builder's own "second limit", reported by the builder and left as it is.
    "another-reply-streamed-after-it": [
        _written({"type": "message_start", "message": _message([])}),
        _update("", {"type": "text_start", "contentIndex": 0}),
        _update("trying again", {"type": "text_delta", "contentIndex": 0, "delta": "trying again"})],
}


def _kept(lines: list[str], where, kept_of_a_stream=None) -> tuple[str, str]:
    """The stream through the writer `delegate._launch` uses: (what the scan is given, what the log holds)."""
    where.mkdir()
    writing = progress.Writing(where / progress.LOG, kept_of_a_stream)
    out = writing.stream("stdout")
    out.wrote("".join(f"{line}\n" for line in lines))
    out.ended()
    writing.close()
    return writing.transcript(), (where / progress.LOG).read_text()


@pytest.mark.xfail(strict=True, reason=(
    "the round of 2026-10-08, track B's review, P3, parked (docs/parking-lot.md, 2026-10-08): "
    "a reply with no end loses its last whole copy when Prime writes another message after it"))
@pytest.mark.parametrize("then", sorted(_WHAT_PRIME_WRITES_NEXT))
def test_a_reply_with_no_end_keeps_its_last_whole_copy_whatever_prime_writes_after_it(then, tmp_path):
    """What the scan sees of an unfinished message is not less than it was when every update was
    kept whole: the value the model wrote across two updates is still found when the attempt stops,
    and the reply's last update is still in the kept log whole, redacted."""
    reply = _a_reply_that_never_ended()
    lines = reply + _WHAT_PRIME_WRITES_NEXT[then]

    scanned_before, log_before = _kept(lines, tmp_path / "every-line-whole")  # no adapter say, as it was
    found_before = {hit["kind"] for hit in credentials.scan_text(scanned_before)}
    assert found_before == {"provider API key"}, "the whole stream holds no value to find: this asks nothing"
    assert credentials.redact(reply[-1]) in log_before.splitlines() and SYNTHETIC_KEY not in log_before

    scanned, log = _kept(lines, tmp_path / "lean", prime.kept_of_a_stream)
    assert [line for line in log.splitlines() if line.startswith('{"type":"message_update","assistantMessageEvent"')], \
        "no update was kept without its message: this asks nothing"
    assert SYNTHETIC_KEY not in log, "the value is in the kept log"
    found = {hit["kind"] for hit in credentials.scan_text(scanned)}
    assert found >= found_before, \
        (f"{then}: the scan when the attempt stops no longer finds the value in a reply that never ended "
         f"(found {sorted(found)}, where every update kept whole found {sorted(found_before)})")
    assert credentials.redact(reply[-1]) in log.splitlines(), \
        f"{then}: the last update of a reply that never ended is not in the kept log whole"
