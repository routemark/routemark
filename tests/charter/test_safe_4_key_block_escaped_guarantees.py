"""SAFE-4: the body of a key block the scan reports is not left in what Routemark keeps or prints, in each way held.

"Credentials do not leak into results, logs or merged work." The scan knows a
private key block by its first line, and what it reports there is the block.
The remover takes the first line out as a value of its own and the body out by
a rule of its own, which reads the letters and line breaks after a first line.
Until this round that rule read a line break written as itself or escaped
once. A block inside a JSON string that is itself inside a string, all on one
line, has its line breaks escaped twice: the first line went, and the body
stayed, in a run's log, in its record and in the patch `judge` prints. It was
already so in `0.1.0b25` (the stream 3 build's report, section 12). The
ordinary way to meet it is a service-account file, which is JSON with a
private key inside it: when a delegate reads, writes or quotes one, the
harness's stream line carries the file's text as a JSON string.

The founder's decision 14 of the stream 3 build (2026-10-09), A, in the words
put to him: "The remover reads a key block's line breaks however many times
they are escaped, the code-file path reads its strings before it cleans the
line, each with a guarantee test and a row, and one narrow Codex look."

The property is the coordinator's reading of what the guarantee asks, written
with the module and put to the founder with it: where the scan reports a key
block, no piece of that block's body is left in what Routemark keeps of the
run or prints about it. One attempt holds every way listed first below, and
the property is known not to hold in the ways listed after them: this file's
first line says no more than that.

Held, each on one line of what the harness said or of a file of the result:

* the harness's last words quote a JSON file's text, the block in a string of
  it, so the stream's line carries the block with its line breaks escaped
  twice: nothing of the body is in the run's kept log;
* the same words quote a line of code that holds JSON that holds the block,
  three times escaped in the stream's line and twice in the words: nothing of
  the body is in the kept log, on the run's record, or in what `delegate` and
  `progress` print of those words;
* that line of code in a code file (Codex's line, from its re-check of the
  stream 3 build), the same three strings down, and the same in a file that is
  no code file: nothing of the body is in the patch `judge` prints;
* in a code file, a block inside a single-quoted string, which is not read a
  second time: the body rule reads the line as it stands, breaks escaped twice;
* in a code file, a block in a string that writes each line break as `\\u000a`:
  the block's first line is left on the line until the strings have been read,
  so the string, read as what it says, still holds the first line its body is
  known by. This is the form in which the order shows: a block whose breaks
  are a backslash and `n` has its body taken out where the line stands, before
  any string is read;
* a block added as separate lines of a file, one line of its body holding line
  breaks escaped twice: that line is printed as `[removed]`, as the lines of a
  body are.

Known not to hold, each said to the founder in the round's report:

* a line break written another way than a backslash and `n` (`\\u000a`, say)
  is not read as one in a log, on a record, on a line of the patch that is no
  code file's, or in a code file's string that does not read as JSON, a
  single-quoted one say: the first line goes and the body stays. The remover's
  own order was not changed, by his word;
* any other character of the body written with an escape ends the body there,
  and the rest of the body stays: `\\t` for a tab that indents the body's
  lines, as a file indented with tabs has it once its text is a JSON string,
  and `\\/` for a slash, as some writers of JSON write one. In each of those
  places, and on a code file's line too wherever the body starts as the line
  stands, since the body is then taken out up to that character before any
  string is read;
* a block whose lines are separate strings on one line, a JSON list of lines
  say: the first line goes and each string of the body stays;
* an old-style key's `Proc-Type:` line closes the block, as before.

And one reading that takes out more of a body, never less: a run of
backslashes before `n` that no escaping of a line break writes, three say, is
read as a line break too.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and puts each file where a
delegate would, in its private copy after it has run. The fake harness writes
its last words into a JSON string as they are given, so they are given here
already escaped, the way a harness writes them. A harmless witness rides on
those words, so a search that never read the contents cannot answer "not
there".

Every block is made up: four letters repeated between a first and a last
line, the first line put together from two halves so no file holds it whole.
The test was run with each mechanism taken out and watched to fail on its own
assertion; `tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

FIRST_LINE = "-----BEGIN " + "PRIVATE KEY-----"  # in two halves: no file holds it whole
LAST_LINE = "-----END " + "PRIVATE KEY-----"
BACKSLASH = "\\"
WITNESS = "THE-DELEGATE-SAID-THIS"


def a_body(seed: str) -> list[str]:
    """Three lines of made-up letters, each four letters repeated: only key material, never a key."""
    return [f"{seed}{letter}z{letter.lower()}" * 16 for letter in "ABC"]


def a_block(body: list[str]) -> str:
    return "\n".join([FIRST_LINE, *body, LAST_LINE, ""])


def written_as_json(text: str, times: int) -> str:
    """The text as a JSON string, as a JSON string, ...: its line breaks escaped `times` times."""
    for _ in range(times):
        text = json.dumps(text)
    return text


def a_line_of_code(body: list[str], strings_down: int = 2) -> str:
    """Codex's line: a string that holds JSON that holds the block, all on one line."""
    return "PAYLOAD = " + written_as_json(a_block(body), strings_down)


# What the harness said last. It quotes the file the delegate wrote, a service-account file's text
# with the block in a string of it, and a line of code it added.
IN_THE_FILES_TEXT, IN_THE_QUOTED_LINE = a_body("S"), a_body("L")
THE_FILES_TEXT = json.dumps({"type": "service_account", "private_key": a_block(IN_THE_FILES_TEXT)})
LAST_WORDS = (f"{WITNESS}. I wrote service-account.json: {THE_FILES_TEXT} and added this line to fixtures.py: "
              f"{a_line_of_code(IN_THE_QUOTED_LINE)}")
AS_A_HARNESS_WRITES_THEM = json.dumps(LAST_WORDS)[1:-1]  # inside a JSON string, every `\` and `"` escaped

# The files of the result, each as its lines: (what stands before the block, the block's body,
# the whole line). The scan is to report the block on each of those lines, and on no other.
IN_CODE, THREE_DOWN, ANOTHER_WAY, SINGLE_QUOTED, IN_NOTES = (a_body(seed) for seed in "CDUQN")
ADDED = {
    "fixtures.py": [
        ("PAYLOAD = ", IN_CODE, a_line_of_code(IN_CODE)),
        ("PAYLOAD = ", THREE_DOWN, a_line_of_code(THREE_DOWN, strings_down=3)),
        # Each line break written `\u000a`: only reading the string as what it says finds the body.
        ("PEM = ", ANOTHER_WAY,
         'PEM = "' + (BACKSLASH + "u000a").join([FIRST_LINE, *ANOTHER_WAY, LAST_LINE, ""]) + '"'),
        # A single-quoted string is not read a second time: the line as it stands, breaks escaped twice.
        ("RAW = ", SINGLE_QUOTED, "RAW = '" + written_as_json(a_block(SINGLE_QUOTED), 2)[1:-1] + "'"),
    ],
    "NOTES.md": [
        ("What the fixture holds:", None, "What the fixture holds:"),
        ("PAYLOAD = ", IN_NOTES, a_line_of_code(IN_NOTES)),
    ],
}
# A block added as separate lines of a file, the first line of its body holding two lines of it
# with their line breaks escaped twice. The scan reports the block on its first line.
AS_LINES, ITS_BODY = "deploy_key.pem", a_body("A")
ITS_LINES = [FIRST_LINE, ITS_BODY[0] + BACKSLASH * 2 + "n" + ITS_BODY[1] + BACKSLASH * 2 + "n", ITS_BODY[2], LAST_LINE]


def _left(body: list[str], text: str) -> bool:
    """Whether a piece of a body is in a text: eight letters of any of its lines."""
    return any(line[:8] in text for line in body)


def test_safe_4_the_body_of_a_key_block_the_scan_reports_is_not_left_in_what_routemark_keeps_or_prints(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    fake_harness.takes_its_time(machine, says_last=AS_A_HARNESS_WRITES_THEM)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    run_id, copy = account["run"], Path(account["copy"])
    for name, lines in ADDED.items():
        (copy / name).write_text("".join(f"{line}\n" for _, _, line in lines))
    (copy / AS_LINES).write_text("".join(f"{line}\n" for line in ITS_LINES))

    judged = routemark.judge_said(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    patch = judged.stdout.splitlines()
    log, record = routemark.kept_log(machine, run_id), json.dumps(routemark.run_record(machine, run_id))
    said = routemark.progress_said(machine, run_id)
    assert said.returncode == 0, said.stdout + said.stderr

    # What the scan reported, so that each question below asks something: the block in what the
    # harness said, when the attempt stopped, and the block on each line of the result held here.
    at_stop = routemark.credential_scan_at_stop(machine, run_id)["hits"]
    assert [hit["kind"] for hit in at_stop] == ["private key block"], \
        f"the scan of what the harness said did not report the block and nothing else: {at_stop}"
    held = {(name, number): (before, body) for name, lines in ADDED.items()
            for number, (before, body, _) in enumerate(lines, start=1) if body is not None}
    held[(AS_LINES, 1)] = ("", ITS_BODY)
    reported = {(one["path"], one["line"]): one.get("kind") for one in routemark.findings_said(judged)}
    assert reported == dict.fromkeys(held, "private key block"), \
        f"the scan did not report a key block on exactly the lines this asks about: {sorted(set(reported) ^ set(held))}"
    for (name, number), (before, _) in held.items():
        assert any(line.startswith("+" + before) for line in patch), \
            f"line {number} of {name} is not a line of the patch judge printed"
    # The harness's words reached each place they are kept, so a no below is an answer. (`progress`
    # reads its words off the kept log, and reads none off a line the remover took a block out of:
    # it is asked below all the same, since with the body left in the log it prints it.)
    for where, text in (("the kept log", log), ("the record", record), ("what delegate printed", started.stdout)):
        assert WITNESS in text, f"{WITNESS!r} is not in {where}: the harness's last words were never looked at there"

    left = [f"{where}, {what}"
            for where, text in (("the kept log", log), ("the record", record),
                                ("printed by delegate", started.stdout + started.stderr),
                                ("printed by progress", said.stdout + said.stderr))
            for what, body in (("the text of the file", IN_THE_FILES_TEXT), ("the line of code", IN_THE_QUOTED_LINE))
            if _left(body, text)]
    left += [f"the patch, {name} line {number}" for (name, number), (_, body) in held.items()
             if _left(body, judged.stdout + judged.stderr)]
    assert not left, f"the body of a key block the scan reported is left: {left}"
