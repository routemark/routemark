"""SAFE-4: under Prime, a key block that arrives across updates leaves no piece of its body in the kept log.

The founder's answer of 2026-10-09 (`docs/requirements.md`, "Founder answers, 2026-10-09 (stream
3 ...)"), in his words: "Once a key block's first line has appeared in a reply, nothing more of that
reply's pieces is kept; the whole reply is still kept, cleaned, at its end, as today. It keeps less,
never more."

What went wrong before it (`docs/reviews/stream-3-2026-10-09/MEASUREMENTS.md`, section 2). Prime
streams a reply as updates, each with the whole message so far and its own new piece, and Routemark
keeps the piece (`prime.kept_of_a_stream`, `tests/test_prime_lean_log.py`). The stream's remover
knows a key block's body by the lines after its first line, and a piece is a line of JSON, never
only key material: so each piece of a body was kept in the run's log. The reply's end, whole in one
event, was clean, as OpenCode's whole reply is.

The rule is the stream's (`credentials.RedactedAsItArrives`), for any harness whose adapter says
what is kept of a line; Prime's is the one that does today. What these tests hold:

* across Prime's updates no piece of the body is left in the kept log, in a reply's text and in a
  thinking part alike, and what is kept in memory for the scan when the attempt stops is what it was;
* the reply's end is still kept, and is what the remover always left of it;
* a reply that never ended, on its own and twice over: its updates, and separately the last
  update, which the adapter hands back whole when the stream stops;
* a last line the stream stopped in the middle of, which the adapter cannot cut: it is not written
  down either once it holds a first line (the fix pass of the stream 3 build); a harness with no
  adapter, and an unfinished line with no key block, are as they were;
* a block in a tool call's arguments, on a fixture built here by event type and keys: the message
  so far holds the call's arguments so far, so the rule covers a key file written through a tool;
* an ordinary reply with no key block is kept exactly as it was, byte for byte;
* two readings that were the builder's, each confirmed by the founder on 2026-10-09 (the stream 3
  build's report, decisions 6 and 7): `[removed]` stands for the last update of a reply that never
  ended too, so the log holds no whole copy of that reply; and the piece on which the first line is
  first seen whole is itself not kept. It can carry the start of the body, and the second half of
  a first line that arrived in two pieces.

What stands in the log for a piece that is not kept is one line holding `[removed]`, as a line of
a key block's body is written. One line in, one line out: a piece that is not kept adds no line
to the log and takes none from it. (The reply's END is one line of what the scan is given and two
of the log, as it always was: the remover writes a line break after `[removed]` where it takes a
block's body out of one line.)

Not held here, and left as its parked row says: a block split across two JSON events with no
adapter cutting the line. OpenCode writes a reply's text whole.

The block is made up: repeated letters between a first and a last line, the first line written
in two halves so no file holds it whole. Nothing here is taken from a real log, and no harness is
started: these are built lines through the stream's own code and Prime's adapter.
"""

from __future__ import annotations

import json

import pytest

from routemark import credentials, progress
from routemark.harnesses import prime
from test_prime_lean_log import _as_it_arrives, _ended, _less_its_message, _message, _update, _written

FIRST_LINE = "-----BEGIN " + "PRIVATE KEY-----"  # in two halves: no file holds it whole
LAST_LINE = "-----END " + "PRIVATE KEY-----"
BODY = ["QUJD" * 16, "RUZH" * 16]  # made-up letters, never a key
A_PIECE_OF_THE_BODY = ("QUJD", "RUZH")  # any four letters of it are a piece of it
BEFORE, AFTER = "THE-DELEGATE-SAID-THIS-FIRST", "AND-THIS-AFTERWARDS"
NOT_KEPT = credentials.REMOVED + "\n"  # what stands in the log for a piece that is not kept

# A reply as Prime sends it, a piece at a time: words, the block a line at a time, words.
PIECES = [f"{BEFORE}, here is the key:\n", FIRST_LINE + "\n", BODY[0] + "\n", BODY[1] + "\n",
          LAST_LINE + "\n", f"{AFTER}."]
THE_REPLY = "".join(PIECES)
WHERE_THE_FIRST_LINE_IS_WHOLE = 1  # the piece of PIECES on which the first line is first seen whole


def _updates(pieces, kind: str = "text") -> list[str]:
    """Prime's updates for a reply that arrives in these pieces: each with the whole part so far."""
    so_far, updates = "", []
    for piece in pieces:
        so_far += piece
        updates.append(_update(so_far, piece, kind=kind))
    return updates


def _the_end(text: str, kind: str = "text") -> str:
    """The reply's `message_end`: the whole message, the block in a text part or in a thinking part."""
    if kind == "text":
        return _ended(text)
    return _written({"type": "message_end", "message": _message([{"type": "thinking", "thinking": text},
                                                                 {"type": "text", "text": "done"}])})


def _holds_a_piece_of_the_body(text: str) -> bool:
    return any(piece in text for piece in A_PIECE_OF_THE_BODY)


# --- a reply that ended ------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["text", "thinking"])
def test_across_primes_updates_no_piece_of_a_key_blocks_body_is_left_in_the_kept_log(kind):
    updates = _updates(PIECES, kind)
    kept_for_the_scan, written = _as_it_arrives([*updates, _the_end(THE_REPLY, kind)], prime.kept_of_a_stream())
    of_the_updates = written[:len(updates)]
    assert not [line for line in of_the_updates if _holds_a_piece_of_the_body(line)], \
        "a piece of the key block's body is in the kept log, in the line kept of an update"
    # The piece before the first line appeared is kept as it was; from the piece on which the
    # first line is whole, nothing more of the reply's pieces is.
    first = WHERE_THE_FIRST_LINE_IS_WHOLE
    assert of_the_updates[:first] == [_less_its_message(line) + "\n" for line in updates[:first]], \
        "a piece of the reply from before the key block's first line appeared is not kept as it was"
    assert of_the_updates[first:] == [NOT_KEPT] * (len(updates) - first), \
        "a piece of the reply from after the key block's first line appeared is kept"
    # One line in, one line out, and what is kept in memory for the scan is every piece, as it was.
    assert kept_for_the_scan[:len(updates)] == [_less_its_message(line) + "\n" for line in updates], \
        "what is kept in memory for the scan when the attempt stops is not each update's piece, as it was"


@pytest.mark.parametrize("kind", ["text", "thinking"])
def test_the_replys_end_is_still_kept_and_clean(kind):
    end = _the_end(THE_REPLY, kind)
    kept_for_the_scan, written = _as_it_arrives([*_updates(PIECES, kind), end], prime.kept_of_a_stream())
    assert written[-1] == credentials.redact(end) + "\n", \
        "the reply's end is not kept as what the remover always left of it"
    assert BEFORE in written[-1] and AFTER in written[-1], "the words around the key block are not kept at the reply's end"
    assert not _holds_a_piece_of_the_body(written[-1]), "the reply's end is kept with a piece of the body in it"
    assert kept_for_the_scan[-1] == end + "\n"
    assert not _holds_a_piece_of_the_body("".join(written)), "a piece of the key block's body is in the kept log"


def test_an_update_that_carries_the_finished_part_whole_is_not_kept_either():
    """Prime ends a part with an update that carries the part whole (`text_end`, its `content`)."""
    whole_part = _written({"type": "message_update", "message": _message([{"type": "text", "text": THE_REPLY}]),
                           "assistantMessageEvent": {"type": "text_end", "contentIndex": 0, "content": THE_REPLY}})
    _, written = _as_it_arrives([*_updates(PIECES), whole_part, _ended(THE_REPLY)], prime.kept_of_a_stream())
    assert written[len(PIECES)] == NOT_KEPT, "an update of the reply from after the first line appeared is kept"
    assert not _holds_a_piece_of_the_body("".join(written))


def test_the_next_reply_is_kept_as_it_was():
    """The rule is one reply's: a reply after it, with no key block, keeps every piece."""
    after_it = _updates(["a second ", "reply"])
    lines = [*_updates(PIECES), _ended(THE_REPLY), *after_it, _ended("a second reply")]
    _, written = _as_it_arrives(lines, prime.kept_of_a_stream())
    assert written[-3:] == [_less_its_message(after_it[0]) + "\n", _less_its_message(after_it[1]) + "\n",
                            _ended("a second reply") + "\n"], "a reply after one that held a key block is not kept as it was"


# --- a reply that never ended: its updates, and the last update handed back whole ----------------------


class _OnlyTheUpdates:
    """Prime's own say in what is kept of a line, and nothing handed back when the stream stops."""

    def __init__(self):
        self._primes = prime.kept_of_a_stream()

    def line(self, raw: str) -> str:
        return self._primes.line(raw)

    def ended(self) -> None:
        return None


class _OnlyTheLineHandedBack:
    """Every line kept whole, and one line handed back when the stream stops."""

    def __init__(self, handed_back: str):
        self._handed_back = handed_back

    def line(self, raw: str) -> str:
        return raw

    def ended(self) -> str:
        return self._handed_back


NEVER_ENDED = PIECES[:4]  # the stream stops in the middle of the body


def test_the_updates_of_a_reply_that_never_ended_leave_no_piece_of_the_body_in_the_kept_log():
    updates = _updates(NEVER_ENDED)
    kept_for_the_scan, written = _as_it_arrives(updates, _OnlyTheUpdates())
    assert len(written) == len(updates), "something was handed back at the stream's end: this is not the updates alone"
    assert not _holds_a_piece_of_the_body("".join(written)), \
        "a piece of the key block's body is in the kept log, in the line kept of an update of a reply that never ended"
    assert written[WHERE_THE_FIRST_LINE_IS_WHOLE:] == [NOT_KEPT] * (len(updates) - WHERE_THE_FIRST_LINE_IS_WHOLE)
    assert kept_for_the_scan == [_less_its_message(line) + "\n" for line in updates]


def test_the_last_update_handed_back_whole_leaves_no_piece_of_the_body_in_the_kept_log():
    """The last update is the only whole copy of a reply that never ended, and it carries its own
    piece beside the whole message so far. The remover cleans the message, where the block stands
    after its first line; the piece is letters on their own. So the line is not kept, and the
    scan is still given it."""
    last = _updates(NEVER_ENDED)[-1]
    assert _holds_a_piece_of_the_body(_less_its_message(last)), "the last update's own piece is no piece of the body"
    kept_for_the_scan, written = _as_it_arrives([], _OnlyTheLineHandedBack(last))
    assert len(written) == 1, "nothing was handed back when the stream stopped: this asks nothing"
    assert not _holds_a_piece_of_the_body(written[0]), \
        "a piece of the key block's body is in the kept log, in the last update handed back whole when the stream stopped"
    assert written == [NOT_KEPT]
    assert kept_for_the_scan == [last + "\n"], "the scan is not given the last update's whole line"


def test_a_reply_that_never_ended_as_primes_adapter_and_the_logs_writer_have_it(tmp_path):
    """Both at once, through the writer of the run's log: the file, and what the scan is given."""
    updates = _updates(NEVER_ENDED)
    where = tmp_path / progress.LOG
    writing = progress.Writing(where, prime.kept_of_a_stream)
    out = writing.stream("stdout")
    out.wrote("".join(f"{line}\n" for line in updates))
    out.ended()
    writing.close()
    log = where.read_text()
    assert not _holds_a_piece_of_the_body(log), "a piece of the key block's body is in the run's kept log"
    assert BEFORE in log, "the piece from before the key block is not in the run's kept log"
    assert len(log.splitlines()) == len(updates) + 1, "the log does not hold a line for each line the scan is given"
    assert writing.transcript() == "".join(f"{_less_its_message(line)}\n" for line in updates) + updates[-1] + "\n", \
        "what the scan is given when the attempt stops is not each update's piece and the last update whole, as it was"
    found = credentials.scan_text(writing.transcript())
    assert {"line": len(updates) + 1, "kind": "private key block"} in found, \
        "the scan no longer finds the key block in the last update's whole line"


def test_a_last_update_with_no_key_block_is_handed_back_and_kept_as_it_was():
    last = _updates(["wor", "king"])[-1]
    kept_for_the_scan, written = _as_it_arrives([], _OnlyTheLineHandedBack(last))
    assert (kept_for_the_scan, written) == ([last + "\n"], [last + "\n"]), \
        "the last update of a reply that never ended, with no key block in it, is not kept whole as it was"


# --- a key file written through a tool: the block in a tool call's arguments ------------------------------

# A fixture built here by event TYPE and KEYS, from nothing but the shape the adapter's own notes
# give an update (`tests/test_prime_lean_log.py` builds the same two events): a `toolcall_delta`
# carries a piece of the arguments' own JSON text, beside the whole message so far, which holds
# the call with its arguments so far; a `toolcall_end` carries the call whole. Whether Prime's
# real stream gives a call's arguments so far before the call ends is not established here: it is
# the founder's to look at, by type and keys, on his own Prime run (the round's report, A-5).
_THE_KEY_FILE = "\n".join([FIRST_LINE, *BODY, LAST_LINE])
_THE_CALL = {"type": "toolCall", "id": "call_1", "name": "ipython",
             "arguments": {"code": "open('k.pem', 'w').write('''" + _THE_KEY_FILE + "''')"}}


def _so_far(arguments_text: str) -> dict:
    """What a call's arguments say so far, read off the start of their own JSON text."""
    opening = '{"code":"'
    inside = arguments_text[len(opening):].removesuffix('"}')
    while inside:
        try:
            return {"code": json.loads('"' + inside + '"')}
        except ValueError:
            inside = inside[:-1]  # the text stops in the middle of an escape
    return {}


def _a_tool_call_arriving() -> tuple[list[str], str]:
    """The call above as its updates, its arguments a piece at a time and then the call's end, and
    the reply's `message_end`. The first piece stops inside the first line; the next two each stop
    inside a line of the body."""
    text = _written(_THE_CALL["arguments"])
    stops = [0, text.index(FIRST_LINE) + 4, text.index(BODY[0]) + 20, text.index(BODY[1]) + 20, len(text)]
    updates = []
    for start, stop in zip(stops, stops[1:]):
        call_so_far = {**_THE_CALL, "arguments": _so_far(text[:stop])}
        updates.append(_written({
            "type": "message_update", "message": _message([call_so_far]),
            "assistantMessageEvent": {"type": "toolcall_delta", "contentIndex": 0, "delta": text[start:stop]}}))
    updates.append(_written({
        "type": "message_update", "message": _message([_THE_CALL]),
        "assistantMessageEvent": {"type": "toolcall_end", "contentIndex": 0, "toolCall": _THE_CALL}}))
    return updates, _written({"type": "message_end", "message": _message([_THE_CALL])})


def test_a_key_block_in_a_tool_calls_arguments_leaves_no_piece_of_its_body_in_the_kept_log():
    """A delegate that writes a key file through a tool is the likeliest way a block arrives. The
    rule is the reply's, whatever part of it the block is in: here the message so far holds the
    call's arguments so far, so the first line shows in the line as the harness wrote it."""
    updates, end = _a_tool_call_arriving()
    assert FIRST_LINE not in updates[0] and FIRST_LINE in json.loads(updates[1])["message"]["content"][0][
        "arguments"]["code"], "the first line is not first whole in the second update's arguments so far"
    assert all(_holds_a_piece_of_the_body(_less_its_message(line)) for line in updates[1:]), \
        "an update after the first carries no piece of the body in its own event: this asks nothing"
    kept_for_the_scan, written = _as_it_arrives([*updates, end], prime.kept_of_a_stream())
    assert not [line for line in written[:len(updates)] if _holds_a_piece_of_the_body(line)], \
        "a piece of the key block's body is in the kept log, in the line kept of a tool call's update"
    assert written[0] == _less_its_message(updates[0]) + "\n", \
        "the piece of the call from before the first line was whole is not kept as it was"
    assert written[1:len(updates)] == [NOT_KEPT] * (len(updates) - 1), \
        "a piece of the call, or the call's end, from after the first line appeared is kept"
    assert written[-1] == credentials.redact(end) + "\n" and not _holds_a_piece_of_the_body(written[-1]), \
        "the reply's end is not kept as what the remover always left of it, with no piece of the body"
    assert kept_for_the_scan == [*(_less_its_message(line) + "\n" for line in updates), end + "\n"], \
        "what is kept in memory for the scan is not each update's own event and the reply's end, as it was"


# --- the stream stopped in the middle of a line ------------------------------------------------------------


def _cut_short(whole_lines, half: str, kept=None) -> tuple[list[str], list[str]]:
    """`_as_it_arrives`, for a stream that stops in the middle of a line: whole lines, then half of one."""
    raw, cleaned = [], []
    stream = credentials.RedactedAsItArrives(lambda which, said, written: (raw.append(said), cleaned.append(written)),
                                             "stdout", **({} if kept is None else {"kept": kept}))
    stream.wrote("".join(f"{line}\n" for line in whole_lines) + half)
    stream.ended()
    return raw, cleaned


def _halves_of_the_last_update() -> dict:
    """The last update of a reply that never ended, cut off in the middle, in the two orders an update
    is written in: its own piece then the reply so far, cut inside the reply; and the reply so far
    then its own piece, cut inside the piece."""
    last = _updates(NEVER_ENDED)[-1]
    event = json.loads(last)
    piece_first = _written({name: event[name] for name in ("type", "assistantMessageEvent", "message")})
    return {
        "cut-in-the-reply-so-far": piece_first[:piece_first.index(BODY[0][:8], piece_first.index('"message":')) + 20],
        "cut-in-its-own-piece": last[:last.index('"delta":"') + len('"delta":"') + 20],
    }


@pytest.mark.parametrize("cut", sorted(_halves_of_the_last_update()))
def test_a_last_line_the_stream_stopped_in_the_middle_of_leaves_no_piece_of_the_body_in_the_kept_log(cut):
    """His rule: "Once a key block's first line has appeared in a reply, nothing more of that
    reply's pieces is kept." The adapter cuts a WHOLE line and cannot cut half a one, so the half
    went through the remover as it stood: the reply so far cleaned, where the body follows its
    first line, and the update's own piece, letters on their own, written down beside it."""
    half = _halves_of_the_last_update()[cut]
    updates = _updates(NEVER_ENDED)[:-1]
    assert FIRST_LINE in half and _holds_a_piece_of_the_body(credentials.redact(half)), \
        "the remover alone leaves no piece of the body in this half: this asks nothing"
    kept_for_the_scan, written = _cut_short(updates, half, _OnlyTheUpdates())
    assert not _holds_a_piece_of_the_body(written[-1]), \
        "a piece of the key block's body is in the kept log, in the last line, which the stream stopped in the middle of"
    assert written[len(updates):] == [NOT_KEPT], "one line holding [removed] does not stand for the unfinished line"
    assert kept_for_the_scan[len(updates):] == [half + "\n"], "the scan is not given the unfinished line as it was"


@pytest.mark.parametrize("cut", sorted(_halves_of_the_last_update()))
def test_with_no_adapter_a_last_unfinished_line_goes_through_the_remover_as_it_did(cut):
    """A harness whose adapter has no say in what is kept of a line sends no reply a piece at a
    time: its last unfinished line is written down as the remover leaves it, first line or not."""
    half = _halves_of_the_last_update()[cut]
    assert _cut_short([], half) == ([half + "\n"], [credentials.redact(half) + "\n"])


def test_a_last_unfinished_line_with_no_key_block_is_kept_as_it_was():
    last = _updates(["wor", "king"])[-1]
    half = last[:len(last) - 9]
    assert _cut_short([], half, prime.kept_of_a_stream()) == ([half + "\n"], [half + "\n"])


# --- an ordinary reply is kept exactly as it was ---------------------------------------------------------

# Letters that could be a body, a last line, and half a first line: with no first line, nothing is a key block.
_ORDINARY = {
    "words": ["I looked at ", "the two files ", "and changed one."],
    "letters-that-could-be-a-body": ["the hash is ", BODY[0] + "\n", BODY[1] + "\n", "as expected"],
    "a-last-line-alone": ["it ends with ", LAST_LINE + "\n", "every time"],
    "half-a-first-line": ["a key starts ", FIRST_LINE[:14], " and goes on"],
}


@pytest.mark.parametrize("name", sorted(_ORDINARY))
@pytest.mark.parametrize("ended", [True, False], ids=["ended", "never-ended"])
def test_an_ordinary_reply_with_no_key_block_is_kept_exactly_as_it_was_byte_for_byte(name, ended):
    """What was kept before is written out here from the lines themselves, with no code of
    Routemark's: each update's own characters less its `message`, then the reply's end whole, or,
    for a reply that never ended, its last update whole."""
    pieces = _ORDINARY[name]
    updates = _updates(pieces)
    last = _ended("".join(pieces)) if ended else updates[-1]
    as_it_was = [_less_its_message(line) + "\n" for line in updates] + [last + "\n"]
    kept_for_the_scan, written = _as_it_arrives([*updates, *([last] if ended else [])], prime.kept_of_a_stream())
    assert written == as_it_was, "an ordinary reply is not kept in the log byte for byte as it was"
    assert kept_for_the_scan == as_it_was, "an ordinary reply is not kept for the scan byte for byte as it was"


# --- the builder's reading: the piece on which the first line is first seen whole ----------------------


@pytest.mark.parametrize("pieces, whole_at", [
    # The first line whole in one piece, with the start of the body after it.
    ([f"{BEFORE}:\n", FIRST_LINE + "\n" + BODY[0][:24], BODY[0][24:] + "\n", LAST_LINE], 1),
    # The first line in two pieces, the second with the start of the body after it.
    ([f"{BEFORE}:\n" + FIRST_LINE[:14], FIRST_LINE[14:] + "\n" + BODY[0][:24], BODY[0][24:] + "\n", LAST_LINE], 1),
    # The first line in three pieces, and nothing of the body until the piece after.
    ([f"{BEFORE}:\n" + FIRST_LINE[:5], FIRST_LINE[5:14], FIRST_LINE[14:], "\n" + BODY[0] + "\n", LAST_LINE], 2),
], ids=["whole-with-the-start-of-the-body", "in-two-pieces", "in-three-pieces"])
def test_the_piece_on_which_the_first_line_is_first_seen_whole_is_itself_not_kept(pieces, whole_at):
    """The builder's reading, confirmed by the founder (decision 7). A piece before it, which can hold part of
    a first line and nothing of a body, is kept as it was."""
    updates = _updates(pieces)
    assert FIRST_LINE not in "".join(pieces[:whole_at]) and FIRST_LINE in "".join(pieces[:whole_at + 1]), \
        "the first line is not first whole where this says it is"
    _, written = _as_it_arrives([*updates, _ended("".join(pieces))], prime.kept_of_a_stream())
    assert written[:whole_at] == [_less_its_message(line) + "\n" for line in updates[:whole_at]], \
        "a piece from before the first line was whole is not kept as it was"
    assert written[whole_at:len(updates)] == [NOT_KEPT] * (len(updates) - whole_at), \
        "the piece on which the first line is first seen whole, or one after it, is kept"
    assert not _holds_a_piece_of_the_body("".join(written)), "a piece of the key block's body is in the kept log"
