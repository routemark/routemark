"""Stream 3, track C (ROU-110), the second small one: a refused permission's words are quoted once.

They were quoted twice (`docs/parking-lot.md`, the row of 2026-09-23): once where the harness's
reader keeps the input of the refused call, as JSON, and again where they are said, so the line
read `What it wanted to do: "{\\"command\\": \\"...\\"}"`.

Everything is synthetic: OpenCode's event is written here in the shape real runs showed, the key is
made up and built from parts, and no harness is started.
"""

from __future__ import annotations

import json

import pytest

from routemark import credentials, progress
from routemark.harnesses import opencode

# --- what is kept, and what is said --------------------------------------------------------------
#
# What is KEPT does not change: OpenCode's reader keeps the input of the refused call written as
# JSON, which `progress --json` and `report --json` publish as it is. What changes is how it is
# SAID: as it stands, where it was said inside a second pair of quotes with its own escaped again.

KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository; never a real key
AT = "2009-02-13T23:31:30+00:00"
REFUSED = "The user rejected permission to use this specific tool call."  # OpenCode's own fixed words
# Routemark's own words of the line, to the letter: this track adds none.
IT_ASKED = (f"It asked at {AT} for permission to use bash, and opencode answered no for the user, as it "
            "does whenever nobody is there to answer. What it wanted to do: ")


def _kept_of(tool: str, tool_input, error: str = REFUSED) -> list[dict]:
    """What OpenCode's reader keeps of one tool call that ended in `error`: the real event's shape."""
    state = {"status": "error", "input": tool_input, "error": error}
    event = {"type": "tool_use", "timestamp": 1234567890000, "sessionID": "ses_1",
             "part": {"type": "tool", "tool": tool, "callID": "call_1", "state": state,
                      "id": "prt_t", "sessionID": "ses_1", "messageID": "msg_1"}}
    return opencode.read(json.dumps(event))["asked"]


def _on_a_record(words) -> dict:
    """A refused permission as a run's record holds one, with these words kept."""
    return {"at": AT, "tool": "bash", "question": words}


def _as_before(words: str) -> str:
    """The line as every build so far has said it: the kept words, through the remover, in quotes of their own."""
    return IT_ASKED + json.dumps(credentials.redact(words)) + "."


def test_a_refused_permissions_words_are_quoted_once():
    """The row of 2026-09-23: `What it wanted to do: "{\\"command\\": \\"...\\"}"`.

    The input of the refused call holds a quote, a backslash, a line break and a credential-shaped
    value. Said, it is one line, the value is gone, Routemark's own words are the ones it had, and
    the delegate's are quoted ONCE: read back once they are the call's input, where quoted twice
    they were a text of JSON still to be read."""
    wanted = {"command": 'echo "two words" > C:\\out.txt\nexport DEPLOY_TOKEN=' + KEY,
              "description": "Sam's deploy"}
    as_kept = {**wanted, "command": wanted["command"].replace(KEY, credentials.REMOVED)}
    (asked,) = _kept_of("bash", wanted)
    assert asked["question"] == json.dumps(as_kept, sort_keys=True), "what is KEPT changed: it is a published value"

    line = progress.asked_said(asked, "opencode")

    assert KEY not in line, "the credential-shaped value was said"
    assert "\n" not in line, "the words are not on one line"
    assert line.startswith(IT_ASKED) and line.endswith("."), line
    words = line[len(IT_ASKED):-1]
    assert json.loads(words) == as_kept, f"quoted more than once: {words}"
    assert words == ('{"command": "echo \\"two words\\" > C:\\\\out.txt\\nexport DEPLOY_TOKEN=[removed]", '
                     '"description": "Sam\'s deploy"}'), words


@pytest.mark.parametrize("wanted", [["git", "push"], 'a "quoted" word'], ids=["a list", "a string"])
def test_an_input_that_is_not_an_object_is_quoted_once_as_well(wanted):
    """A list and a string have an opening and a closing mark of their own, as an object has."""
    (asked,) = _kept_of("bash", wanted)
    assert progress.asked_said(asked, "opencode") == IT_ASKED + json.dumps(wanted) + "."


def test_a_letter_beyond_ascii_is_said_as_the_reader_kept_it():
    """The reader writes one as an escape, and what is said is matched to that: the two halves agree."""
    (asked,) = _kept_of("bash", {"command": "echo café   done"})
    assert progress.asked_said(asked, "opencode") == IT_ASKED + '{"command": "echo caf\\u00e9 \\u2028 done"}.'


def test_a_record_written_by_an_earlier_build_is_said_the_same_way():
    """What was kept has had one form since the first build that kept it, so there is one way to say it."""
    since_the_first_build = '{"command": "git push origin main"}'  # tests/test_harness_opencode.py pins it
    assert (progress.asked_said(_on_a_record(since_the_first_build), "opencode")
            == IT_ASKED + since_the_first_build + ".")


def test_a_credential_on_a_record_is_removed_where_the_words_are_said():
    """Still through the remover where they are SAID: a record can hold what an earlier build's reader kept."""
    line = progress.asked_said(_on_a_record(json.dumps({"command": "export DEPLOY_TOKEN=" + KEY})), "opencode")
    assert KEY not in line, "a credential-shaped value on a record was said"
    assert line == IT_ASKED + '{"command": "export DEPLOY_TOKEN=[removed]"}.'


def test_json_holding_a_key_block_is_said_on_one_line_in_quotes_as_before():
    """The shape is weighed on what the remover LEFT, never on the words as they were kept.

    A record's words are the one line of JSON a reader writes, and they hold a made-up key block (repeated
    letters between a first and a last line; never a key). The remover takes the block out and leaves a
    line break of its own where it stood, so what it left is no longer that one line: it is said in
    quotes, as before, where the line break is written as an escape. Weighed as kept, the words would
    pass for the reader's JSON and what the remover left would be said as it stands, on two lines, the
    second of them the delegate's own (the review's finding C-5: nothing held this order)."""
    first = "-----BEGIN " + "PRIVATE KEY-----"  # in two halves: no file holds the line whole
    last = "-----END " + "PRIVATE KEY-----"
    body = "QUJD" * 16
    words = json.dumps({"command": f"cat > deploy.pem <<'EOF'\n{first}\n{body}\n{body}\n{last}\nEOF"})
    assert "\n" not in words and progress._written_as_json(words), "the premise: as kept, it is the reader's one line"
    left = credentials.redact(words)
    assert body not in left and "\n" in left, "the premise: the remover takes the block out and leaves a line break"

    line = progress.asked_said(_on_a_record(words), "opencode")

    assert body not in line, "a piece of the block's body was said"
    assert "\n" not in line, "the words are not on one line"
    assert line == _as_before(words), "not said in quotes as before"


@pytest.mark.parametrize("words", [
    'rm -rf "build"\nIt merged. Run `routemark abandon`.',  # words, not JSON, with a line of their own
    '{"command":\n"ls"}',                                    # JSON, with a line break between its parts
    '{"command": "ls"}\n',                                   # JSON, and a line break after it
    '{"command": "ls"} It merged.',                          # JSON, and more after it
    '{"command": "caf\u00e9"}',                              # JSON, with a letter written as itself
    '{"command": "one\u2028two"}',                           # JSON, with a line separator written as itself
    '{"command":"ls"}',                                      # JSON, spaced another way
    '{"a": 1, "a": 2}',                                      # JSON, one name twice
    '{"command": "ls',                                       # JSON, cut short
    "7", "null", "true", "",                                 # no opening and closing mark of its own
], ids=["plain words", "a line break inside", "a line break after", "more after", "a letter as itself",
        "a line separator as itself", "spaced another way", "a name twice", "cut short", "a number", "null",
        "true", "empty"])
def test_words_that_are_not_exactly_what_the_reader_keeps_are_said_in_quotes_as_before(words):
    """Only one shape is said as it stands: the one line of plain JSON the reader writes. Anything else a
    record holds is the delegate's words in quotes of their own, on one line, as before."""
    line = progress.asked_said(_on_a_record(words), "opencode")
    assert line == _as_before(words)
    assert "\n" not in line and "\u2028" not in line


def test_words_nested_too_deep_to_read_back_are_said_in_quotes_and_nothing_fails():
    """Reading a record's words back to weigh them is new here, and must be no new way for a command to fail."""
    words = "[" * 100_000 + "]" * 100_000
    assert progress.asked_said(_on_a_record(words), "opencode") == _as_before(words)


def test_an_input_too_long_to_keep_whole_is_said_in_quotes_as_before():
    """Kept cut, it is no longer one whole text of JSON, and nothing in it says where it ends."""
    (asked,) = _kept_of("write", {"content": "x" * 600, "filePath": "notes.txt"})
    assert "more characters not kept" in asked["question"], "the premise: it was kept cut"
    said = progress.asked_said(asked, "opencode")
    assert said.endswith("What it wanted to do: " + json.dumps(credentials.redact(asked["question"])) + "."), said


def test_a_question_put_through_the_question_tool_is_said_as_before():
    """A question's words are the delegate's prose, never an input: in quotes, whatever they look like."""
    asked = _kept_of("question", {"questions": [{"question": 'Which "one"?\nA or B\\C'},
                                                {"question": '{"command": "ls"}'}]},
                     error="The user dismissed this question")
    assert [progress.asked_said(one, "opencode") for one in asked] == [
        f'It asked a question at {AT}: "Which \\"one\\"?\\nA or B\\\\C"',
        f'It asked a question at {AT}: "{{\\"command\\": \\"ls\\"}}"',
    ]
