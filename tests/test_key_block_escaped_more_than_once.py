"""SAFE-4: a key block whose line breaks are escaped more than once has no body left in what is kept or printed.

What was wrong, and already so in `0.1.0b25` (the stream 3 build's report, section 12; Codex's
re-check of track A): a private key block inside a JSON string that is itself inside a string, all
on one line, has its line breaks escaped TWICE. The remover's body rule read a line break written
as itself or escaped once, so the block was not taken out where the text stood; the first line was
then removed as a value of its own; and when the string was read as what it says, nothing knew the
body any more. The first line went and the body stayed: in a run's log, in a record and in the
patch `judge` prints. The ordinary way to meet it is a service-account file, which is JSON with a
private key inside it: when a delegate reads or writes one through a tool, the harness's stream
line carries the file's text as a JSON string.

The founder's decision 14 of the stream 3 build (2026-10-09), A, in the words put to him: "The
remover reads a key block's line breaks however many times they are escaped, the code-file path
reads its strings before it cleans the line, each with a guarantee test and a row, and one narrow
Codex look."

What these tests hold:

* `credentials.redact` takes the body out of a block escaped twice, three times and four, behind LF
  and CRLF endings; the unescaped and the once-escaped forms are byte for byte what they were;
* a run's log, through the stream's own remover with no adapter: a tool event whose input holds a
  JSON file's text with the block in it, built here by event type and keys; and a line of a body
  after a first line, with its line breaks escaped twice, which is the stream's other reader;
* under Prime's adapter, a reply's end that holds such a file's text;
* a record, and the harness's words as a record keeps them;
* the patch `judge` prints: Codex's line in a code file, the same text in a file that is no code
  file, and a line of a body in a block added as lines;
* on a code file's line a key block's first line is left on the line until the strings have been
  read, at every depth, so a string read as what it says still holds the first line its body is
  known by: a block whose line breaks the string writes as `\\u000a` has no body printed. That is
  the form that shows the order, since a block whose breaks are a backslash and `n` has its body
  taken out where the line stands, before any string is read; a single-quoted string, which is
  not read a second time, shows that reading alone;
* every other value on such a line is still taken out of the line as it is written, which is how
  the scan reads it, and a code file's line with no first line on it prints byte for byte what it
  printed.

Left, and held by nothing here: a line break written another way than a backslash and `n`
(`\\u000a`, say) is read as one only in a string on a code file's line, and only where the body
does not already start as the line stands. In a log, on a record, on a line of the patch that is
no code file's and in a single-quoted string it is not read as one, and the body stays. And any
other character of the body written with an escape ends the body there: `\\t` for a tab that
indents its lines, `\\/` for a slash.

The block is made up: four letters repeated between a first and a last line, the first line put
together from two halves so no file holds it whole. No harness is started but the fake one.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402
from test_judge_patch_by_file import _judged, _lines, _writes  # noqa: E402
from test_prime_lean_log import _as_it_arrives, _ended, _less_its_message, _update  # noqa: E402

from routemark import credentials, judge  # noqa: E402
from routemark.harnesses import prime  # noqa: E402

REMOVED = "[removed]"
FIRST_LINE = "-----BEGIN " + "PRIVATE KEY-----"  # in two halves: no file holds it whole
LAST_LINE = "-----END " + "PRIVATE KEY-----"
BACKSLASH = "\\"
BEFORE, AFTER = "THE-WORDS-BEFORE-THE-BLOCK", "AND-THE-WORDS-AFTER-IT"


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def a_body(seed: str) -> list[str]:
    """Three lines of made-up letters, each four letters repeated: only key material, never a key."""
    return [f"{seed}{letter}z{letter.lower()}" * 16 for letter in "ABC"]


def a_block(body: list[str], ending: str = "\n") -> str:
    return ending.join([FIRST_LINE, *body, LAST_LINE, ""])


def written_as_json(text: str, times: int) -> str:
    """The text as a JSON string, as a JSON string, ...: its line breaks escaped `times` times."""
    for _ in range(times):
        text = json.dumps(text)
    return text


def left_of(body: list[str], text: str) -> list[int]:
    """Which lines of a body have a piece of them in a text, by their place in the body."""
    return [number for number, line in enumerate(body, start=1) if line[:8] in text]


BODY = a_body("K")


# --- the remover itself ---------------------------------------------------------------------------------


@pytest.mark.parametrize("ending", ["\n", "\r\n"], ids=["lf", "crlf"])
@pytest.mark.parametrize("times", [2, 3, 4])
def test_the_remover_takes_out_the_body_of_a_key_block_whose_line_breaks_are_escaped_more_than_once(times, ending):
    text = "PAYLOAD = " + written_as_json(a_block(BODY, ending), times)
    assert BACKSLASH * 2 ** (times - 1) + "n" in text and "\n" not in text, \
        "the text built here is not one line with its line breaks escaped that many times: this asks nothing"
    assert [hit["kind"] for hit in credentials.scan_text(text)] == ["private key block"], \
        "the scan does not report the block: this asks nothing"
    kept = credentials.redact(text)
    assert not left_of(BODY, kept), \
        f"the body of a key block whose line breaks are escaped {times} times is left by the remover"
    assert FIRST_LINE not in kept, "the block's first line is left"
    assert kept.startswith("PAYLOAD = ") and LAST_LINE in kept, "the words around the block's body were not kept"


def test_the_remover_reads_an_unescaped_and_a_once_escaped_key_block_as_it_did():
    """Byte for byte what `redact` made of these before the round, and what the patch printed of
    such a line in a code file and in any other: the widening is to a line break escaped more
    than once, and touches nothing else."""
    for ending, as_json_writes_it in (("\n", BACKSLASH + "n"), ("\r\n", BACKSLASH + "r" + BACKSLASH + "n")):
        block = a_block(BODY, ending)
        assert credentials.redact("here:" + ending + block + "done") == (
            "here:" + ending + REMOVED + REMOVED + "\n" + LAST_LINE + ending + "done")
        assert credentials.redact_said("here:" + ending + block + "done") == (
            "here:" + ending + REMOVED + REMOVED + "\n" + LAST_LINE + ending + "done")
        assert credentials.redact(json.dumps({"text": "here: " + block + "done"})) == (
            '{"text": "here: ' + REMOVED + REMOVED + "\n" + LAST_LINE + as_json_writes_it + 'done"}')
        line = "SIGNING = " + json.dumps(block)
        for names in (("fixtures.py",), ("NOTES.md",), ()):
            assert credentials.redact_a_line_of(names, line) == credentials.redact(line) == (
                'SIGNING = "' + REMOVED + REMOVED + "\n" + LAST_LINE + as_json_writes_it + '"'), names
            assert judge._printed(line, judge._projection(line), names) == (
                'SIGNING = "' + REMOVED + REMOVED + BACKSLASH + "n" + LAST_LINE + as_json_writes_it + '"'), names


# --- a run's log ----------------------------------------------------------------------------------------

# A service-account file as a delegate writes one: JSON with a private key inside it. Made up.
THE_FILE = json.dumps({"type": "service_account", "private_key": a_block(BODY),
                       "client_email": "robot@example.invalid"}, indent=2)
# The event of a tool call that wrote it, built here by event type and keys as the fake harness
# writes a completed `write` call (`echoes=`, the real 1.18.30's shape): its input holds the file's
# text as a JSON string, so the block's line breaks are escaped twice in the stream's line.
A_TOOL_EVENT = json.dumps({"type": "tool_use", "timestamp": 0, "sessionID": "ses_fake", "part": {
    "type": "tool", "tool": "write", "callID": "call_1", "state": {"status": "completed", "input": {
        "content": THE_FILE, "filePath": "service-account.json"}, "output": "Wrote file successfully."}}})


def test_a_tool_event_that_carries_a_json_files_text_leaves_no_body_of_its_key_block_in_the_kept_log():
    """How OpenCode's stream carries a file a delegate writes. No adapter has a say in the line."""
    assert BACKSLASH * 2 + "n" + BODY[0] in A_TOOL_EVENT, \
        "the line does not carry the block with its line breaks escaped twice: this asks nothing"
    kept_for_the_scan, written = _as_it_arrives([A_TOOL_EVENT, '{"type":"step_finish"}'])
    assert kept_for_the_scan[0] == A_TOOL_EVENT + "\n", "the scan is not given the line as the harness wrote it"
    assert [hit["kind"] for hit in credentials.scan_text(kept_for_the_scan[0])] == ["private key block"]
    log = "".join(written)
    assert "service-account.json" in log, "nothing of the event reached the log: this asks nothing"
    assert not left_of(BODY, log), \
        "the body of a key block in a JSON file's text a tool event carries is left in the run's kept log"
    assert written[-1] == '{"type":"step_finish"}\n', "the line after the event was not kept as it was"


@pytest.mark.parametrize("ending", [BACKSLASH * 2 + "n", BACKSLASH * 2 + "r" + BACKSLASH * 2 + "n",
                                    BACKSLASH * 4 + "n"], ids=["lf-twice", "crlf-twice", "lf-three-times"])
def test_a_line_of_a_body_whose_line_breaks_are_escaped_more_than_once_is_not_kept_after_a_first_line(ending):
    """The stream's one piece of state: after a first line, a line of nothing but key material is
    a line of the body. Key material includes a line break written as an escape, however many
    times it is escaped."""
    _, written = _as_it_arrives([FIRST_LINE, BODY[0] + ending + BODY[1] + ending, BODY[2], LAST_LINE, AFTER])
    assert not left_of(BODY, "".join(written)), \
        "a line of a body with its line breaks escaped more than once is in the kept log after a first line"
    assert written == [REMOVED + "\n", REMOVED + "\n", REMOVED + "\n", LAST_LINE + "\n", AFTER + "\n"]


def test_under_primes_adapter_a_replys_end_that_holds_a_json_files_text_is_kept_without_the_blocks_body():
    """Prime sends a reply a piece at a time and then whole, at its end. The end is a line the
    adapter keeps whole, and goes through the remover: the reply here quotes the file's text, so
    the block's line breaks are escaped twice in that line."""
    pieces = [f"{BEFORE}, I wrote service-account.json:\n", THE_FILE, f"\n{AFTER}."]
    updates = [_update("".join(pieces[:at + 1]), piece) for at, piece in enumerate(pieces)]
    end = _ended("".join(pieces))
    assert BACKSLASH * 2 + "n" + BODY[0] in end, "the reply's end does not carry the block escaped twice"
    kept_for_the_scan, written = _as_it_arrives([*updates, end], prime.kept_of_a_stream())
    assert written[0] == _less_its_message(updates[0]) + "\n", "the piece before the block is not kept as it was"
    assert kept_for_the_scan[-1] == end + "\n", "the scan is not given the reply's end as the harness wrote it"
    assert BEFORE in written[-1], "the reply's end is not kept: this asks nothing"
    assert not left_of(BODY, written[-1]), \
        "the body of a key block in a JSON file's text is left in the reply's end, as Prime's adapter keeps it"
    assert not left_of(BODY, "".join(written)), "a piece of the body is in the kept log"


# --- a record -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("times", [2, 3])
def test_a_record_keeps_no_body_of_a_key_block_whose_line_breaks_are_escaped_more_than_once(times):
    quoted = "PAYLOAD = " + written_as_json(a_block(BODY), times)
    record = {"run": "20261009-000000-abcdef", "review": {"findings": [f"{BEFORE}: {quoted}"]},
              "changed": [quoted], "ended": 1.5, "merged": None}
    kept = credentials.redact_all(record)
    assert not left_of(BODY, json.dumps(kept)), \
        "the body of a key block whose line breaks are escaped more than once is left on a record"
    assert BEFORE in kept["review"]["findings"][0] and (kept["run"], kept["ended"]) == (record["run"], 1.5), \
        "what stands around the block on the record was not kept"
    said = credentials.redact_all_said({"message": f"{BEFORE}, I added this line:\n{quoted}\n{AFTER}."})
    assert not left_of(BODY, said["message"]), \
        "the body of such a block is left in the harness's words as a record keeps them"
    assert BEFORE in said["message"] and AFTER in said["message"], "the words around the block were not kept"


# --- the patch `judge` prints ---------------------------------------------------------------------------


def _the_scan_reported(everything: str) -> set:
    said = routemark.findings_said(SimpleNamespace(stdout=everything, stderr=""))
    return {(one["path"], one["line"], one["kind"]) for one in said if "kind" in one}


def test_codexs_line_has_no_body_printed_in_the_patch_in_a_code_file_or_in_any_other_file(machine):
    """Codex's line, from its re-check of track A: a string that holds JSON that holds the block,
    so the block's line breaks are two backslashes and `n` in the file. And the same three
    strings down."""
    in_code, in_notes, deeper = a_body("C"), a_body("N"), a_body("D")
    files = {
        "fixtures.py": _lines("first = 1", "PAYLOAD = " + written_as_json(a_block(in_code), 2),
                              "DEEPER = " + written_as_json(a_block(deeper), 3)),
        "NOTES.md": _lines("What the fixture holds:", "PAYLOAD = " + written_as_json(a_block(in_notes), 2)),
    }
    everything, printed = _judged(machine, _writes(files))
    assert {("fixtures.py", 2, "private key block"), ("fixtures.py", 3, "private key block"),
            ("NOTES.md", 2, "private key block")} <= _the_scan_reported(everything), \
        "the scan did not report each block on its line: this asks nothing"
    assert "+first = 1" in printed and "+What the fixture holds:" in printed, "not the patch this was built for"
    for what, body in (("a code file", in_code), ("a file that is no code file", in_notes),
                       ("a code file, three strings down", deeper)):
        assert not left_of(body, everything), \
            f"the body of a key block inside JSON inside a string, on one line of {what}, is printed in the patch"
    for starts in ("+PAYLOAD = ", "+DEEPER = "):
        assert any(line.startswith(starts) and REMOVED in line for line in printed), \
            f"the line that starts {starts!r} was not printed with its block removed"
    assert not any(FIRST_LINE in line for line in printed), "a block's first line was printed"


_A_NEW_FILE = ["diff --git a/{0} b/{0}", "new file mode 100644", "--- /dev/null", "+++ b/{0}"]


def _added(name: str, lines: list[str]) -> list[str]:
    """The patch of a file added whole, as git writes one."""
    return [*(line.format(name) for line in _A_NEW_FILE), f"@@ -0,0 +1,{len(lines)} @@",
            *("+" + line for line in lines)]


@pytest.mark.parametrize("name", ["deploy_key.pem", "fixtures.py"], ids=["a-pem-file", "a-code-file"])
def test_a_line_of_a_body_with_its_line_breaks_escaped_twice_is_not_printed_in_a_block_added_as_lines(name):
    """The patch printer carries "a key block is open" from one line of a file to the next, and
    reads a line of a body as the log's remover does."""
    lines = [FIRST_LINE, BODY[0] + BACKSLASH * 2 + "n" + BODY[1] + BACKSLASH * 2 + "n", BODY[2], LAST_LINE, "after = 1"]
    printed = judge._printed_by_file(_added(name, lines))
    assert not left_of(BODY, "\n".join(printed)), \
        "a line of a body with its line breaks escaped twice is printed in a block added as lines"
    assert printed[-5:] == ["+" + REMOVED, "+" + REMOVED, "+" + REMOVED, "+" + LAST_LINE, "+after = 1"]


# --- on a code file's line, a string is read before its first line is taken out ---------------------------

A_BREAK_WRITTEN_ANOTHER_WAY = BACKSLASH + "u000a"  # a line break as a JSON string may also write one


def _in_a_string(body: list[str]) -> str:
    """The block in one JSON string, each of its line breaks written `\\u000a`."""
    return '"' + A_BREAK_WRITTEN_ANOTHER_WAY.join([FIRST_LINE, *body, LAST_LINE, ""]) + '"'


@pytest.mark.parametrize("strings_down", [1, 2, 3])
def test_on_a_code_files_line_a_string_is_read_before_the_first_line_it_holds_is_taken_out(strings_down):
    """The order the founder agreed (decision 14): "the code-file path reads its strings before it
    cleans the line". Cleaned first, the line lost the block's first line as a value of its own,
    and the string, read as what it says afterwards, held a body nothing knew. The line breaks are
    written `\\u000a` here because that is where the order shows: the body rule that reads the line
    as it stands takes out every block whose breaks are a backslash and `n`."""
    line = "PEM = " + written_as_json(_in_a_string(BODY), strings_down - 1)
    assert FIRST_LINE in line and A_BREAK_WRITTEN_ANOTHER_WAY + BODY[0] in line and "\n" not in line
    assert [kind for _, kind, _, _ in credentials._matched(line, credentials._IN_CODE)] == ["private key block"], \
        "the scan's rules for a code file do not report the block on this line: this asks nothing"
    printed = credentials.redact_a_line_of(("fixtures.py",), line)
    assert not left_of(BODY, printed), \
        "the body of a key block in a string on a code file's line is printed: the string was read after its " \
        "first line was taken out"
    assert FIRST_LINE not in printed and printed.startswith("PEM = ") and LAST_LINE in printed, printed


def test_every_value_but_a_first_line_is_taken_out_of_a_code_files_line_before_its_strings_are_read():
    """Only a key block's first line waits for the strings. A string that loses a value is written
    again as ASCII JSON, so had these been read first, each would have come back with its letter
    beyond ASCII as an escape. Byte for byte what they printed before the round, the line that
    holds a first line too."""
    key = "sk-" + "h8G7f6E5d4C3b2A1" * 2  # a provider key's own shape, built here
    login = "Wz81" + "hTq5Kp2v" + "L0g1nV"
    for line, printed in (
            ('note = "clé: ' + key + '"', 'note = "clé: ' + REMOVED + '"'),
            ('URL = "postgres://café:' + login + '@db.internal/app"',
             'URL = "postgres://café:' + REMOVED + '@db.internal/app"'),
            ('greeting = "héllo, wörld"', 'greeting = "héllo, wörld"'),
            ('note = "clé: ' + key + '"; STARTS = "' + FIRST_LINE + '"',
             'note = "clé: ' + REMOVED + '"; STARTS = "' + REMOVED + '"')):
        assert credentials.redact_a_line_of(("views.py",), line) == printed


def test_what_the_scan_reads_on_a_code_files_line_as_written_is_taken_out_as_written_beside_a_first_line():
    """The line's own cleaning reads the line as the scan does, as it is WRITTEN, a first line on
    it or not: only the first line waits for the strings. A value given a credential's name is a
    secret to the scan by how it is written, and here it is written with two escapes: read as
    what it says it is eight letters, too few for the name rule. Were the string read and written
    again before the line was cleaned, the scan would report this line and the patch print the
    eight letters."""
    as_written = "a" + BACKSLASH + "u0062c" + BACKSLASH + "u0064e9Zq"
    for block in (written_as_json(a_block(BODY), 1)[1:-1],  # line breaks a backslash and `n`
                  A_BREAK_WRITTEN_ANOTHER_WAY.join([FIRST_LINE, *BODY, LAST_LINE, ""])):
        line = 'password = "' + as_written + " " + block + '"'
        assert {kind.partition(" (")[0] for _, kind, _, _ in credentials._matched(line, credentials._IN_CODE)} == {
            "password assignment", "private key block"}, "the scan does not report both on this line: this asks nothing"
        printed = credentials.redact_a_line_of(("settings.py",), line)
        assert as_written not in printed and "abcde9Zq" not in printed, \
            "a value the scan reports on a code file's line is printed beside a key block's first line"
        assert not left_of(BODY, printed) and FIRST_LINE not in printed, printed


def test_a_once_escaped_key_block_given_to_a_credentials_name_in_a_code_file_prints_as_it_did():
    """Nothing is read as a value after the block has gone that was not one before: the words of
    the block's last line stay."""
    line = "SIGNING_SECRET = " + json.dumps(a_block(BODY))
    assert credentials.redact_a_line_of(("settings.py",), line) == credentials.redact(line) == (
        'SIGNING_SECRET = "' + REMOVED + REMOVED + "\n" + LAST_LINE + BACKSLASH + 'n"')


def test_a_key_block_in_a_single_quoted_string_on_a_code_files_line_has_its_body_taken_out_where_it_stands():
    """A string in single quotes is not read a second time, so only the body rule that reads the
    line as it stands knows this block: once escaped, and twice."""
    for times in (1, 2):
        line = "PEM = '" + written_as_json(a_block(BODY), times)[1:-1] + "'"
        printed = credentials.redact_a_line_of(("fixtures.py",), line)
        assert not left_of(BODY, printed), \
            f"the body of a key block in a single-quoted string on a code file's line is printed, escaped {times} times"
        assert printed.startswith("PEM = '") and REMOVED + REMOVED in printed and LAST_LINE in printed, printed
