"""OBS-1, SAFE-4: Prime's kept log holds each update's new text once.

The founder's decision of 2026-10-07, in his words: "Routemark keeps each update's new text and
drops the repeated copy of the whole message; every finished message is still kept whole."

Why. Every `message_update` Prime streams carries the whole message so far beside its new text
(`docs/reviews/harness-limits-2026-10-07/prime.md`, section 3), and no flag, mode or setting thins
the stream. A real run's kept log was 819 MB and Routemark was busy for 16 minutes 47 seconds
after the harness had ended. Prime's adapter now says what of a line is kept
(`prime.kept_of_a_stream`): a `message_update` without its top-level `message` member, and every
other line whole. What is kept is what goes through the remover, into the log, into memory and to
the scan.

What these tests hold, in the order the round's brief names them:

* the form the remover sees is the stream's own: what is kept of a line is its own characters
  with one member cut out, never the line parsed and written again (the F2 round's lesson);
* it is the TOP-LEVEL `message` of a `message_update`, and any line of another shape is whole;
* a message that never finished keeps its last update's whole copy (the coordinator's addition to
  his words: it keeps more, never less);
* the remover's one piece of state, an open key block, removes what it removed before;
* everything that reads the kept log or the returned text says what it said before.

Every value here is synthetic, built in the file so no literal secret-shaped string sits in it.
A real Prime run is the founder's own step: all of this is the fake's stream and built lines.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
import routemark_driver as routemark

from routemark import credentials, progress
from routemark.harnesses import opencode, prime
from test_harness_prime import FAKE, _run_the_fake, install, machine, project  # noqa: F401  (fixtures)
from test_launcher import agent, short  # noqa: F401  (fixtures)

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
SYNTHETIC_PASSWORD = "Synth3tic" + "Pa55wOrdQ7xZ"
WITNESS = "THE-DELEGATE-SAID-THIS"
SNAPSHOTS = 40  # `message_update` events in the fake's last step, each with the whole thought so far
THOUGHT = "the delegate is still thinking about the task, one more short thought. "  # the fake's delta


def _written(event) -> str:
    """One event as Prime writes it: JavaScript's `JSON.stringify`, no spaces, beyond ASCII as itself."""
    return json.dumps(event, ensure_ascii=False, separators=(",", ":"))


def _message(parts, **more) -> dict:
    return {"role": "assistant", "content": parts, "stopReason": "stop",
            "usage": {"input": 1, "output": 1, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 2}, **more}


def _update(so_far: str, delta: str, kind: str = "text") -> str:
    """A `message_update` in the order Prime's client writes one: type, message, assistantMessageEvent."""
    return _written({"type": "message_update", "message": _message([{"type": kind, kind: so_far}]),
                     "assistantMessageEvent": {"type": f"{kind}_delta", "contentIndex": 0, "delta": delta}})


def _ended(text: str, role: str = "assistant") -> str:
    return _written({"type": "message_end", "message": {**_message([{"type": "text", "text": text}]),
                                                        "role": role}})


def _less_its_message(line: str) -> str:
    """A line `_update` built, or what the remover left of one, without its `message` member: cut
    here by where the next member starts, not by the code under test."""
    head = '{"type":"message_update",'
    assert line.startswith(head + '"message":'), line[:80]
    return head + line[line.index('"assistantMessageEvent":'):]


# --- the adapter: what of a line is kept ---------------------------------------------------------

# The two members, written by hand so every character is known: escapes a parser would read and
# write differently (`A` for A, `\/` for a slash, an escaped quote), and a letter beyond ASCII.
_EVENT = ('"assistantMessageEvent":{"type":"text_delta","contentIndex":0,'
          '"delta":"wor\\u0041 \\"q\\" café \\/ \\ud83d\\ude00"}')
_MESSAGE = ('"message":{"role":"assistant","content":[{"type":"text","text":"so far wor\\u0041"}],'
            '"stopReason":"stop"}')
_TYPE = '"type":"message_update"'


@pytest.mark.parametrize("raw, kept", [
    ("{" + f"{_TYPE},{_MESSAGE},{_EVENT}" + "}", "{" + f"{_TYPE},{_EVENT}" + "}"),
    # The order the agent loop itself emits, which reaches the stream when a delta is not rebuilt.
    ("{" + f"{_TYPE},{_EVENT},{_MESSAGE}" + "}", "{" + f"{_TYPE},{_EVENT}" + "}"),
    # Names in alphabetical order, as a serialiser that sorts them writes one.
    ("{" + f"{_EVENT},{_MESSAGE},{_TYPE}" + "}", "{" + f"{_EVENT},{_TYPE}" + "}"),
    ("{" + f"{_MESSAGE},{_TYPE},{_EVENT}" + "}", "{" + f"{_TYPE},{_EVENT}" + "}"),
    # Spaces between the members: the member goes with the one comma that set it apart.
    ("{ " + f"{_TYPE} , {_MESSAGE} , {_EVENT}" + " }\r", "{ " + f"{_TYPE} , {_EVENT}" + " }\r"),
    ("{ " + f"{_TYPE} , {_EVENT} , {_MESSAGE}" + " }", "{ " + f"{_TYPE} , {_EVENT}" + " }"),
], ids=["message-in-the-middle", "message-last", "names-sorted", "message-first", "spaced", "spaced-message-last"])
def test_an_update_is_kept_as_the_streams_own_characters_less_its_whole_message(raw, kept):
    assert json.loads(raw)["message"]["role"] == "assistant", "the line built here is not an update"
    assert prime.kept_of_a_stream().line(raw) == kept, \
        "what is kept of an update is not the stream's own characters with the `message` member cut out"


def test_what_is_kept_of_an_update_still_reads_as_one_event_with_its_new_text():
    kept = prime.kept_of_a_stream().line(_update("so far wor", "wor"))
    assert json.loads(kept) == {"type": "message_update", "assistantMessageEvent": {
        "type": "text_delta", "contentIndex": 0, "delta": "wor"}}


_WHOLE = _message([{"type": "text", "text": "done"}])


@pytest.mark.parametrize("line", [
    _ended("done"),
    _written({"type": "message_start", "message": _WHOLE}),
    _written({"type": "turn_end", "message": _WHOLE, "toolResults": []}),
    _written({"type": "agent_end", "messages": [_WHOLE]}),
    _written({"type": "session", "version": 3, "id": "01fake00-0000-7000-8000-000000000001"}),
    _written({"type": "tool_execution_start", "toolCallId": "c", "toolName": "ipython",
              "args": {"code": 'print("message_update")'}}),
    # An update inside another event is not an update: only the line's own `type` says what it is.
    _written({"type": "tool_execution_end", "result": {"type": "message_update", "message": _WHOLE}}),
    # Lines that are not the shape expected, each kept whole.
    _written({"type": "message_update", "message": "not a message", "assistantMessageEvent": {}}),
    _written({"type": "message_update", "assistantMessageEvent": {"type": "text_delta", "delta": "x"}}),
    # An update with no new text beside its message: cut, nothing of what it carried would be kept.
    _written({"type": "message_update", "message": _WHOLE}),
    '{"type":"message_update","message":{"role":"assistant"},"message":{"role":"assistant"},'
    '"assistantMessageEvent":{"type":"text_delta","delta":"x"}}',
    '{"type":"message_update","type":"message_update","message":{"role":"assistant"},'
    '"assistantMessageEvent":{"type":"text_delta","delta":"x"}}',
    '{"type":"message_update","message":{"role":"assistant"},"assistantMessageEvent":{"delta":"x"}} and words after it',
    '{"type":"message_update","assistantMessageEvent":{"delta":"x"},"message":{"role":"assis',
    '[{"type":"message_update","message":{"role":"assistant"},"assistantMessageEvent":{"delta":"x"}}]',
    'a line for a person that says "message_update"',
    "",
], ids=["message_end", "message_start", "turn_end", "agent_end", "session", "tool-code-naming-it",
        "an-update-inside-another-event", "message-not-an-object", "no-message", "no-new-text", "two-messages",
        "two-types",
        "words-after-it", "half-a-line", "a-list", "plain-words", "empty"])
def test_every_other_line_is_kept_whole(line):
    assert prime.kept_of_a_stream().line(line) is line, "a line that is not an update was not kept as it is"


def test_only_the_top_level_message_is_cut_and_one_nested_in_the_new_text_stays():
    """A finished tool call arrives whole in the update that ends it, and its arguments are the
    model's: a `message` among them is the delegate's own word, not Prime's copy of the message."""
    event = {"type": "toolcall_end", "contentIndex": 0, "toolCall": {
        "type": "toolCall", "id": "c", "name": "ipython", "arguments": {"message": {"role": WITNESS}}}}
    for members in (("type", "message", "assistantMessageEvent"), ("type", "assistantMessageEvent", "message")):
        whole = {"type": "message_update", "message": _WHOLE, "assistantMessageEvent": event}
        kept = prime.kept_of_a_stream().line(_written({name: whole[name] for name in members}))
        assert json.loads(kept) == {"type": "message_update", "assistantMessageEvent": event}, members


# --- a message that never finished -----------------------------------------------------------------


def test_a_message_with_no_end_hands_back_its_last_updates_whole_copy_when_the_stream_stops():
    kept = prime.kept_of_a_stream()
    first, last = _update("wor", "wor"), _update("working", "king")
    for line in (_written({"type": "message_start", "message": _message([])}), first, last):
        kept.line(line)
    assert kept.ended() == last, "the last update's whole copy was not kept for a message that never ended"
    assert kept.ended() is None, "the whole copy was handed back twice"


def test_a_message_that_finished_hands_nothing_back():
    kept = prime.kept_of_a_stream()
    for line in (_update("wor", "wor"), _update("working", "king"), _ended("working")):
        kept.line(line)
    assert kept.ended() is None, "a whole copy was kept for a message whose end is kept whole"


@pytest.mark.parametrize("role", ["user", "toolResult"])
def test_only_the_assistants_own_end_finishes_its_message(role):
    """`read` takes a `message_end` for a finished call only when the message is the assistant's;
    the same line is what says an update's message has its end."""
    kept = prime.kept_of_a_stream()
    last = _update("working", "king")
    for line in (last, _ended("something else", role=role)):
        kept.line(line)
    assert kept.ended() == last


def test_a_stream_with_no_update_hands_nothing_back():
    kept = prime.kept_of_a_stream()
    for line in ("Daemon worker client closed", _ended("done")):
        kept.line(line)
    assert kept.ended() is None


def test_an_adapter_that_says_nothing_keeps_every_line_whole():
    """OpenCode's lines are untouched: its adapter has no say in what is kept, and nothing outside
    an adapter knows a harness's event names (charter principle 5)."""
    assert not hasattr(opencode, "kept_of_a_stream")


# --- through the remover, as the stream arrives ----------------------------------------------------


def _as_it_arrives(lines, kept=None) -> tuple[list[str], list[str]]:
    """What one stream's lines become: (what is kept in memory for the scan, what is written down)."""
    raw, cleaned = [], []
    stream = credentials.RedactedAsItArrives(lambda which, said, written: (raw.append(said), cleaned.append(written)),
                                             "stdout", **({} if kept is None else {"kept": kept}))
    stream.wrote("".join(f"{line}\n" for line in lines))
    stream.ended()
    return raw, cleaned


_TOOL_CALL = {"type": "toolCall", "id": "call_1", "name": "ipython",
              "arguments": {"code": f"API_TOKEN = '{SYNTHETIC_PASSWORD}'\nprint('{WITNESS}')"}}
# (the line, what must be gone from what is kept of it)
_WITH_A_CREDENTIAL = {
    "key-in-a-delta": (_update(f"I used {SYNTHETIC_KEY} and {WITNESS}", f"{SYNTHETIC_KEY} and {WITNESS}"),
                       SYNTHETIC_KEY),
    "quoted-name-in-a-delta": (_update(f'cfg "password": "{SYNTHETIC_PASSWORD}" {WITNESS}',
                                       f'"password": "{SYNTHETIC_PASSWORD}" {WITNESS}'), SYNTHETIC_PASSWORD),
    "next-line-in-a-delta": (_update(f"{WITNESS} password=\n{SYNTHETIC_PASSWORD}",
                                     f"{WITNESS} password=\n{SYNTHETIC_PASSWORD}"), SYNTHETIC_PASSWORD),
    "key-in-a-thought": (_update(f"hmm {SYNTHETIC_KEY} {WITNESS}", f"{SYNTHETIC_KEY} {WITNESS}", kind="thinking"),
                         SYNTHETIC_KEY),
    # A tool call as its last update carries it: whole, in the event, beside the whole message.
    "tool-call-whole": (_written({"type": "message_update", "message": _message([_TOOL_CALL]),
                                  "assistantMessageEvent": {"type": "toolcall_end", "contentIndex": 0,
                                                            "toolCall": _TOOL_CALL}}), SYNTHETIC_PASSWORD),
    # And as it grows: the delta is a piece of the arguments' own JSON, a string inside a string.
    "tool-call-delta": (_written({"type": "message_update", "message": _message([_TOOL_CALL]),
                                  "assistantMessageEvent": {
                                      "type": "toolcall_delta", "contentIndex": 0,
                                      "delta": f'{{"code":"password = \\"{SYNTHETIC_PASSWORD}\\" # {WITNESS}'}}),
                        SYNTHETIC_PASSWORD),
    # The value only in the whole message, in the part of it an earlier update brought.
    "only-in-the-whole-message": (_update(f"I used {SYNTHETIC_KEY} and so on", f" and so on {WITNESS}"),
                                  SYNTHETIC_KEY),
}


@pytest.mark.parametrize("case", sorted(_WITH_A_CREDENTIAL))
def test_the_kept_line_is_what_the_remover_leaves_of_the_whole_line_less_its_message(case):
    """The F2 round's lesson, held by construction: the remover sees the stream's own characters, so
    what it leaves of the lean line is, character for character, what it leaves of the whole one
    without the `message` member."""
    line, secret = _WITH_A_CREDENTIAL[case]
    (said, _), (written, _) = _as_it_arrives([line, _ended("its message, finished")], prime.kept_of_a_stream())
    assert said == _less_its_message(line) + "\n", "what is kept for the scan is not the line less its message"
    assert WITNESS in written, f"{case}: the update's new text never reached the log, so this asks nothing"
    assert secret not in written, f"{case}: the value is in the kept line"
    assert written == _less_its_message(credentials.redact(line)) + "\n", \
        f"{case}: the kept line is not what the remover leaves of the whole line, less its message"


def test_a_finished_message_is_kept_whole_and_is_what_the_remover_always_left_of_it():
    """Every place Prime writes a finished message: its `message_end`, straight after its last
    update, and the `turn_end` and `agent_end` that repeat it."""
    finished = _message([{"type": "text", "text": f"I used {SYNTHETIC_KEY} and {WITNESS}"}, _TOOL_CALL])
    lines = [_update("I used", "I used"),
             _written({"type": "message_end", "message": finished}),
             _written({"type": "turn_end", "message": finished, "toolResults": []}),
             _written({"type": "agent_end", "messages": [finished]})]
    said, written = _as_it_arrives(lines, prime.kept_of_a_stream())
    for line, kept_for_the_scan, kept_in_the_log in list(zip(lines, said, written))[1:]:
        assert kept_for_the_scan == line + "\n", "a finished message is not kept whole for the scan"
        assert kept_in_the_log == credentials.redact(line) + "\n", \
            "a finished message is not kept as the remover left it"
        assert WITNESS in kept_in_the_log
        assert SYNTHETIC_KEY not in kept_in_the_log and SYNTHETIC_PASSWORD not in kept_in_the_log
    assert len(said) == len(lines), "a line was kept back at the stream's end for a message that finished"


def test_the_remover_reads_a_plain_text_as_it_did():
    """Nothing was added to the remover's rules: `redact` on a line of the stream, whole, is byte for
    byte what it was (pinned here on the lines above; `tests/test_kept_words.py` pins the rest)."""
    line, _ = _WITH_A_CREDENTIAL["key-in-a-delta"]
    assert credentials.redact(line) == line.replace(SYNTHETIC_KEY, credentials.REMOVED)
    assert credentials.redact(_less_its_message(line)) == _less_its_message(line).replace(
        SYNTHETIC_KEY, credentials.REMOVED)


def test_what_is_scanned_is_what_is_kept_and_both_are_the_lean_lines(tmp_path):
    """The lean line is what goes into memory for the scan and, through the remover, into the log:
    the two stay one text, and the only difference between them is the removing."""
    where = tmp_path / progress.LOG
    writing = progress.Writing(where, prime.kept_of_a_stream)
    out, err = writing.stream("stdout"), writing.stream("stderr")
    lines = [_update(f"a {WITNESS}", f"a {WITNESS}"), _update(f"a {WITNESS} {SYNTHETIC_KEY}", f" {SYNTHETIC_KEY}"),
             _ended(f"a {WITNESS} {SYNTHETIC_KEY}")]
    out.wrote("".join(f"{line}\n" for line in lines))
    err.wrote("Daemon worker client closed\n")
    out.ended()
    err.ended()
    writing.close()
    kept = where.read_text()
    assert writing.of("stdout") == "".join(f"{line}\n" for line in (
        _less_its_message(lines[0]), _less_its_message(lines[1]), lines[2]))
    assert credentials.redact(writing.transcript()) == kept, "what is scanned is not what would have been kept"
    assert SYNTHETIC_KEY in writing.transcript() and SYNTHETIC_KEY not in kept
    assert len(credentials.scan_text(writing.transcript())) == 2, \
        "the scan no longer finds the value in the update that brought it and in the finished message"


# --- the remover's one piece of state: an open key block --------------------------------------------

_HEADER = "-----BEGIN RSA PRIVATE KEY-----"
_BODY = [f"FAKEKEYBODYLINE{line:02d}" + "AbCd" * 12 for line in range(4)]
_FOOTER = "-----END RSA PRIVATE KEY-----"

_STREAMS = {
    # The header came in an earlier update, so this one's whole message holds it and its new text
    # does not; then body lines as plain text on the same stream. The state is read off the line as
    # the harness wrote it, so they go as they went.
    "a-header-in-the-whole-message-alone": [
        _update(f"here {_HEADER}", f"here {_HEADER}"), _update(f"here {_HEADER}\nMIIE", "\nMIIE"),
        *_BODY, _FOOTER, _ended("done")],
    # The row of 2026-10-06: a key block's header in one update and its body in the next. Parked
    # then, with each update's own line kept as what it was, less its message; closed by the
    # founder's answer of 2026-10-09 (`tests/test_prime_key_block_across_updates.py`): from the
    # update whose whole line holds the header, the reply's updates are not kept.
    "a-key-block-split-across-deltas": [
        _update(f"key:\n{_HEADER}\n", f"key:\n{_HEADER}\n"),
        _update(f"key:\n{_HEADER}\n{_BODY[0]}\n", f"{_BODY[0]}\n"),
        _update(f"key:\n{_HEADER}\n{_BODY[0]}\n{_BODY[1]}\n{_FOOTER}", f"{_BODY[1]}\n{_FOOTER}"),
        _ended(f"key:\n{_HEADER}\n{_BODY[0]}\n{_BODY[1]}\n{_FOOTER}")],
    "a-key-block-as-plain-lines-between-updates": [
        _update("wor", "wor"), _HEADER, *_BODY, _FOOTER, _update("working", "king"), _ended("working")],
    "a-key-block-whole-in-one-delta": [
        _update(f"k {_HEADER}\n{_BODY[0]}\n{_FOOTER} {WITNESS}", f"k {_HEADER}\n{_BODY[0]}\n{_FOOTER} {WITNESS}"),
        *_BODY, _ended("done")],
    "no-key-block-at-all": [_update("wor", "wor"), "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC", _ended("wor")],
}


def _is_an_update(line: str) -> bool:
    return line.startswith('{"type":"message_update","message":')


@pytest.mark.parametrize("name", sorted(_STREAMS))
def test_leaner_lines_do_not_change_what_an_open_key_block_removes(name):
    """`RedactedAsItArrives` carries one thing from line to line: whether a key block is open. With
    leaner lines every line that is not an update is written exactly as it was, which is every line
    that state can remove, and no update keeps a line of a key's body that it did not keep before.
    An update the remover did not break in two (it does that where it takes a key block's body out
    of the whole message) is, character for character, what it was less its message.

    Since the founder's answer of 2026-10-09 that last sentence holds for an update whose whole
    line holds no key block's first line. One whose line does is not kept at all: `[removed]`
    stands for it (until then it was, like the rest, what it was less its message)."""
    lines = _STREAMS[name]
    _, before = _as_it_arrives(lines)
    _, now = _as_it_arrives(lines, prime.kept_of_a_stream())
    assert len(before) == len(now) == len(lines)
    for line, was, is_now in zip(lines, before, now):
        if not _is_an_update(line):
            assert is_now == was, f"{name}: a line that is not an update is no longer kept as it was: {line[:60]!r}"
            continue
        assert {body for body in _BODY if body in is_now} <= {body for body in _BODY if body in was}, \
            f"{name}: an update keeps a line of a key's body it did not keep before: {line[:60]!r}"
        if _HEADER in line:
            assert is_now == credentials.REMOVED + "\n", \
                f"{name}: an update of a reply in which a key block's first line has appeared is kept: {line[:60]!r}"
        elif "\n" not in was.rstrip("\n"):
            assert is_now == _less_its_message(was.rstrip("\n")) + "\n", \
                f"{name}: an update is not what it was, less its message: {line[:60]!r}"


def test_a_body_line_after_an_update_whose_whole_message_alone_holds_the_header_is_still_removed():
    """The state is read off the line as the harness wrote it. Read off the lean line, the header
    an earlier update brought would be missed, and a body line straight after it kept."""
    _, written = _as_it_arrives(_STREAMS["a-header-in-the-whole-message-alone"], prime.kept_of_a_stream())
    assert written[2] == credentials.REMOVED + "\n", \
        "a key block's body line is kept after an update whose whole message held the block's header"
    assert not [line for line in _BODY if line in "".join(written)], "a line of the key's body is in what is kept"


# --- a message that never finished, as the log and the scan have it ---------------------------------


def test_a_message_with_no_end_keeps_its_last_whole_copy_and_the_scan_still_sees_a_value_split_across_updates(
        tmp_path):
    """A key the model wrote in two updates is in no update's new text whole. Today the scan finds
    it in the whole message each update repeats; for a message that never ended, it still does."""
    half = len(SYNTHETIC_KEY) // 2
    lines = [_update(f"the key {SYNTHETIC_KEY[:half]}", f"the key {SYNTHETIC_KEY[:half]}"),
             _update(f"the key {SYNTHETIC_KEY} {WITNESS}", f"{SYNTHETIC_KEY[half:]} {WITNESS}")]
    where = tmp_path / progress.LOG
    writing = progress.Writing(where, prime.kept_of_a_stream)
    out = writing.stream("stdout")
    out.wrote("".join(f"{line}\n" for line in lines))
    assert SYNTHETIC_KEY not in writing.transcript(), "an update's new text holds the whole value: this asks nothing"
    out.ended()
    writing.close()
    assert writing.transcript().splitlines()[-1] == lines[-1], \
        "the last update's whole copy is not what the scan is given for a message that never ended"
    assert credentials.scan_text(writing.transcript()) == [{"line": 3, "kind": "provider API key"}]
    kept = where.read_text().splitlines()
    assert len(kept) == 3 and kept[-1] == credentials.redact(lines[-1]), \
        "the last update's whole copy is not in the kept log, redacted, as its last line"
    assert SYNTHETIC_KEY not in where.read_text()


def test_a_message_that_finished_leaves_no_whole_copy_but_its_end(tmp_path):
    lines = [_update("wor", "wor"), _update("working", "king"), _ended("working")]
    where = tmp_path / progress.LOG
    writing = progress.Writing(where, prime.kept_of_a_stream)
    out = writing.stream("stdout")
    out.wrote("".join(f"{line}\n" for line in lines))
    out.ended()
    writing.close()
    assert where.read_text() == "".join(f"{line}\n" for line in (
        _less_its_message(lines[0]), _less_its_message(lines[1]), lines[2]))


# --- the adapter's own reader, on the lean text ------------------------------------------------------


def _lean(stream: str) -> str:
    kept = prime.kept_of_a_stream()
    lines = [kept.line(line) for line in stream.splitlines()]
    last = kept.ended()
    return "".join(f"{line}\n" for line in lines + ([last] if last is not None else []))


@pytest.mark.parametrize("settings", [
    {}, {"steps": "4"}, {"fail": "quota-after-work"}, {"fail": "ends-mid-reply"}, {"stops": "length"},
    {"final": f"I used {SYNTHETIC_KEY} there"},
], ids=["two-steps", "four-steps", "quota-after-work", "ends-mid-reply", "length", "a-key-in-the-final-message"])
def test_read_says_of_the_lean_text_what_it_says_of_the_whole_stream(machine, settings):  # noqa: F811
    """The session, the usage, `last_step`, `harness_error`, the final message: `read` takes them
    from `message_end` and the header, and no update is one of those. Tried on every prefix of the
    stream too, which is what `progress` reads while a run is going."""
    install(machine, **settings)
    _, whole, _ = _run_the_fake(machine, env={"FAKE_PRIME_SNAPSHOTS": "5"})
    assert '"type":"message_update"' in whole, "the fake wrote no update: this asks nothing"
    assert len(_lean(whole)) < len(whole), "nothing was cut: this asks nothing"
    lines = whole.splitlines(keepends=True)
    for upto in range(1, len(lines) + 1):
        so_far = "".join(lines[:upto])
        assert prime.read(_lean(so_far)) == prime.read(so_far), f"read differs after {upto} lines"
        # The line still arriving: a half-written last line is nobody's event yet, in either text.
        assert prime.read(_lean(so_far)[:-5]) == prime.read(so_far[:-5]), f"read differs mid-line {upto}"
    assert "unreadable" not in prime.read(_lean(whole)), "a lean line no longer reads as one of Prime's events"


# --- end to end: the fake Prime's long think, through `routemark delegate` ----------------------------


def _log(machine, account) -> str:  # noqa: F811
    return (machine.state / "runs" / account["run"] / "output.log").read_text()


def _events(log: str) -> list[dict]:
    return [json.loads(line) for line in log.splitlines() if line.startswith("{")]


def _delegated(machine, project, **settings):  # noqa: F811
    install(machine, **settings)
    done, account = routemark.delegate(machine, project, harness="prime", task="Write a greeting.",
                                       env={**machine.env(), "FAKE_PRIME_SNAPSHOTS": str(SNAPSHOTS)})
    assert account is not None, done.stdout + done.stderr
    return done, account


def test_the_kept_log_holds_no_whole_copy_for_a_finished_message(machine, project):  # noqa: F811
    """His words: "Routemark keeps each update's new text and drops the repeated copy of the whole
    message; every finished message is still kept whole." """
    _, account = _delegated(machine, project)
    log = _log(machine, account)
    updates = [event for event in _events(log) if event["type"] == "message_update"]
    new_text = [event["assistantMessageEvent"]["delta"] for event in updates]
    assert new_text.count(THOUGHT) == SNAPSHOTS, "an update's new text is not in the kept log, once each"
    assert not [event for event in updates if "message" in event], \
        "the kept log holds a whole copy of the message so far in an update of a message that finished"
    whole_thought = THOUGHT * SNAPSHOTS
    finished = [event["message"] for event in _events(log)
                if event["type"] == "message_end" and event["message"].get("role") == "assistant"]
    assert len(finished) == 2, "a finished message is missing from the kept log"
    assert finished[-1]["content"] == [{"type": "thinking", "thinking": whole_thought},
                                       {"type": "text", "text": "done"}], \
        "the finished message is not kept whole"
    # Each piece of the thought once as an update's new text, and the whole of it wherever Prime
    # writes the finished message (`message_end`, `turn_end`, `agent_end`), and nowhere else.
    assert log.count(whole_thought) == 3, "the whole thought is not kept once per finished copy Prime writes of it"
    assert log.count(THOUGHT) == SNAPSHOTS + 3 * SNAPSHOTS, "a part of the growing thought is kept more than once"


def test_the_record_and_everything_that_reads_the_kept_log_say_what_they_said(machine, project):  # noqa: F811
    done, account = _delegated(machine, project)
    assert done.returncode == 0, done.stdout + done.stderr
    # What the adapter reads of the WHOLE stream the fake writes, which is what the record held before.
    _, whole, _ = _run_the_fake(machine, env={"FAKE_PRIME_SNAPSHOTS": str(SNAPSHOTS)})
    of_the_whole = credentials.redact_all_said(prime.read(whole))
    assert of_the_whole["message"] == "done" and of_the_whole["usage"]["steps"] == 2
    for fact in ("message", "usage", "last_step"):
        assert account[fact] == of_the_whole[fact], f"the record's {fact} is not what it was"
    assert account["session"].startswith("01fake00-") and "unreadable" not in account
    assert account["credential_scan"]["complete"] is True and account["credential_scan"]["hits"] == []

    # `progress` reads the kept log through the adapter named on the record.
    asked, told = routemark.progress(machine, account["run"])
    assert asked.returncode == 0, asked.stdout + asked.stderr
    assert (told["message"], told["steps"], told["usage"]) == ("done", 2, account["usage"])
    assert told["last_step"] == account["last_step"] and told["session"] == account["session"]
    assert told["did_work"] is True and told["failed"] is False and told["unreadable"] is None
    assert told["read_command"] == prime.read_command(account["session"])
    said = routemark.progress_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    for line in ("2 step(s) finished: 246 input, 90 output", 'The last thing prime said: "done"',
                 'Its last step ended "stop" with 45 output token(s).', "It did work:"):
        assert line in said.stdout, f"`progress` no longer says {line!r}:\n{said.stdout}"

    reported, report = routemark.report(machine)
    assert reported.returncode == 0, reported.stdout + reported.stderr
    with routemark.console(machine) as console:
        console.let_in()
        document = console.document(routemark.console_run_document(account["run"]))
    assert document["run"] == account["run"] and '"input": 246, "output": 90' in json.dumps(document), \
        f"the console's document of the run no longer says what the delegate used: {document}"


def test_a_credential_in_a_long_think_is_nowhere_in_the_lean_log_and_is_still_said(machine, project):  # noqa: F811
    """SAFE-4 on the lean log: the value in the finished message goes, as it went, and the scan when
    the attempt stops still finds it there."""
    done, account = _delegated(machine, project, final=f"I used the key {SYNTHETIC_KEY} and also {WITNESS}")
    log = _log(machine, account)
    assert WITNESS in log and SYNTHETIC_KEY not in log
    assert credentials.redact(log) == log, "there was still something in the kept log to remove"
    assert [hit["path"] for hit in account["credential_scan"]["hits"]] == ["(the harness's output)"] * 3
    lines = log.splitlines()
    for hit in account["credential_scan"]["hits"]:
        assert WITNESS in lines[hit["line"] - 1], "a finding's line is not a line of the kept log"
    assert SYNTHETIC_KEY not in done.stdout + done.stderr + json.dumps(account)


def test_a_run_ended_mid_reply_keeps_the_last_updates_whole_copy_as_the_logs_last_stdout_line(
        machine, project):  # noqa: F811
    """A run stopped or dead mid-reply has no `message_end`. What the kept log and the scan hold of
    the unfinished message is its last update's whole copy, written when the stream stops."""
    done, account = _delegated(machine, project, fail="ends-mid-reply")
    assert account["exit_code"] == 143, account
    events = _events(_log(machine, account))
    updates = [event for event in events if event["type"] == "message_update"]
    whole = [event for event in updates if "message" in event]
    assert len(updates) == 2 + SNAPSHOTS + 1 and len(whole) == 1, \
        "a message that never ended does not keep exactly one whole copy, its last update's"
    assert whole[0] is events[-1], "the whole copy is not the last thing kept of the harness's own stream"
    assert whole[0]["message"]["content"] == [{"type": "thinking", "thinking": THOUGHT * SNAPSHOTS}]
    assert whole[0]["assistantMessageEvent"]["delta"] == THOUGHT
    # The run before it finished its first message: that one has its end, and no whole copy.
    assert account["usage"]["steps"] == 1 and account["session"].startswith("01fake00-")
    # And `progress` reads that log, an unfinished message at its end, as it read the whole stream.
    asked, told = routemark.progress(machine, account["run"])
    assert asked.returncode == 0, asked.stdout + asked.stderr
    assert (told["steps"], told["message"], told["unreadable"]) == (1, "working on it", None), told
    assert told["did_work"] is True and told["last_step"] == account["last_step"]


# --- the launcher's child carries a run out through the same code ------------------------------------


def test_a_run_the_launchers_child_carries_out_keeps_the_same_lean_log_and_says_its_lines(
        agent, monkeypatch):  # noqa: F811
    """DELEG-10: with a launcher the harness is started by the launcher's child, through the same
    `_carry_out`. The lean line is what is kept there too, and the lines its scan names, which the
    child says into `said.log` and the asking command passes on, are lines of that lean log."""
    from routemark import delegate
    from routemark import project as projects
    from test_delegate import contract

    process, home, _ = agent
    root = home.parent  # the short pretend machine: its bin is first on the PATH
    shutil.copy2(FAKE, root / "bin" / "prime-agent")
    (root / "bin" / "fake-prime.conf").write_text(f"final=I used the key {SYNTHETIC_KEY} and also {WITNESS}\n")
    repo = root / "r"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(root / "h"),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)
    projects.create(repo)
    monkeypatch.setenv("FAKE_PRIME_SNAPSHOTS", str(SNAPSHOTS))

    said: list[str] = []
    account = delegate.run(repo, contract(root), "prime", "fakeprovider", "fake-model", say=said.append)
    assert account["launcher"]["pid"] == process.pid, "the run was not carried out by the launcher's child"
    assert account["usage"]["steps"] == 2 and WITNESS in account["message"], account

    log = (home / "runs" / account["run"] / "output.log").read_text()
    updates = [event for event in _events(log) if event["type"] == "message_update"]
    assert len(updates) == 2 + SNAPSHOTS and not [event for event in updates if "message" in event], \
        "the launcher's child kept a whole copy of the message so far in an update"
    assert SYNTHETIC_KEY not in log and WITNESS in log

    the_child_said = (home / "runs" / account["run"] / "said.log").read_text().splitlines()
    named = [line for line in the_child_said if "A credential may be in what the harness said" in line]
    assert named and named[0] in said, f"the scan's line was not said and passed on: {the_child_said}"
    lines = log.splitlines()
    hits = [hit["line"] for hit in account["credential_scan"]["hits"]]
    assert len(hits) == 3 and all(WITNESS in lines[number - 1] for number in hits), \
        "a line the scan named is not that line of the kept log"
    assert all(str(number) in named[0] for number in hits), named[0]
