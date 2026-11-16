"""SAFE-4: in the patch `judge` prints, a key block added as separate lines of a file has no line of its body printed.

What went wrong before the stream 3 build's fix pass, in every kind of file (the round's report,
finding A-2, already so in `0.1.0b25`): a private key block added as separate LINES of a file, a
`.pem` or a multi-line fixture in a code file, had its first line removed and every body line
printed. The patch is cleaned a line at a time, and a line of a body is letters on their own: no
rule knows it. The scan reports the block, and the merge waits, but `judge` had printed the body.

The fix the founder agreed (2026-10-09): "the patch printer carries 'a key block is open' from one
line of a file to the next, as the log's remover does" (`credentials.RedactedAsItArrives._cleaned`):
a line that holds a block's first line opens it, a line that is only key material is `[removed]`
while it is open, and any other line closes it. In every kind of file, code or not, and for a line
whose file cannot be told.

A patch shows two files at once, the file as it was and the file as it is, and each carries its
own: a removed line is the next line of the first, an added line of the second, an unchanged line
of both. What these tests hold:

* a block added as lines of a `.pem`, of a code file, and of a file whose name is not read back;
* a block replaced by another: neither body is printed;
* removed, added and unchanged lines one after another, where a removed line closes the block in
  the file as it was and the file as it is still has it open;
* the line of the file a hunk's header quotes being the block's first line: the lines of the hunk
  below it are read as lines of that block;
* a block that runs on from one hunk of a file into the next is still open there; the line the next
  hunk's header quotes stands somewhere above the hunk, so it can open a block and never closes one;
* a block left open where one file's lines end is not open in the next file;
* where the reader of the patch has lost its place, a line is taken by how it looks.

Not decided, and pinned here only so that what the report says of it can be checked: where no
first line is in sight -- a change inside or just below a block that was already in the file, far
enough from its first line -- nothing in the patch says a block is open, and the body lines the
hunk shows are printed. No rule was invented for it.

The blocks are made up: four letters repeated between a first and a last line, the first line
written in two halves so no file holds it whole.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402
from test_judge_patch_by_file import A_BLOCKS_FIRST_LINE as FIRST  # noqa: E402
from test_judge_patch_by_file import A_BLOCKS_LAST_LINE as LAST  # noqa: E402
from test_judge_patch_by_file import REMOVED, _judged, _lines, _writes  # noqa: E402

from routemark import judge  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def a_body(lines: int, seed: str = "Q") -> list[str]:
    """Lines of made-up letters, each four letters repeated: only key material, never a key, no two the same."""
    return [f"{seed}{chr(65 + number)}z{chr(97 + number)}" * 16 for number in range(lines)]


def _the_scan_reported(everything: str) -> set:
    said = routemark.findings_said(SimpleNamespace(stdout=everything, stderr=""))
    return {(one["path"], one["line"], one["kind"]) for one in said if "kind" in one}


def _of(printed: list[str], name: str) -> list[str]:
    """The lines of the patch that are one file's: from the line that names it to the next file's first."""
    lines = printed[printed.index("+++ b/" + name):]
    return lines[:next((at for at, line in enumerate(lines) if line.startswith("diff --git ")), len(lines))]


def _shown(body: list[str], everything: str) -> list[int]:
    """Which lines of a body are printed, by their place in it."""
    return [number for number, line in enumerate(body, start=1) if line.strip() in everything]


# --- a block added as lines of a file --------------------------------------------------------------------


@pytest.mark.parametrize("name, first, last", [
    ("deploy_key.pem", FIRST, LAST),
    ("fixtures.py", 'PEM = """' + FIRST, LAST + '"""'),
    ("clé.pem", FIRST, LAST),
], ids=["a-pem-file", "a-code-file", "a-file-whose-name-is-not-read-back"])
def test_a_key_block_added_as_lines_of_a_file_has_no_line_of_its_body_printed(machine, name, first, last):
    body = a_body(3)
    everything, printed = _judged(machine, _writes({name: _lines(first, *body, last, "after = 1")}))
    assert (name, 1, "private key block") in _the_scan_reported(everything), \
        "the scan did not report the block on its first line: this asks nothing"
    assert not any(FIRST in line for line in printed), "the block's first line was printed"
    assert not _shown(body, everything), \
        f"lines of the body of a key block the scan reported in {name} are printed in the patch"
    ends = printed.index("+" + last)  # the block's last line closes it, and is printed as it was
    assert printed[ends - len(body):ends] == ["+" + REMOVED] * len(body), \
        "a line of the body is not printed as git's own sign and [removed], one line for one line"
    assert printed[ends + 1] == "+after = 1", "the line after the block's last line was not printed as written"


def test_a_key_block_replaced_by_another_has_no_line_of_either_body_printed(machine):
    old, new = a_body(3, "Q"), a_body(3, "R")
    everything, printed = _judged(machine, _writes({"signing.pem": _lines(FIRST, *new, LAST)}),
                                  start={"signing.pem": _lines(FIRST, *old, LAST)})
    assert " " + REMOVED in _of(printed, "signing.pem") and " " + LAST in _of(printed, "signing.pem"), \
        "not a block replaced by another between an unchanged first line and last line: this asks nothing"
    assert not _shown(old, everything), "lines of the body of the block that was replaced are printed in the patch"
    assert not _shown(new, everything), "lines of the body of the block that replaced it are printed in the patch"
    assert (printed.count("-" + REMOVED), printed.count("+" + REMOVED)) == (len(old), len(new))


# --- the file as it was and the file as it is each carry their own ---------------------------------------


def test_a_removed_line_that_closes_the_block_in_the_file_as_it_was_leaves_it_open_in_the_file_as_it_is(machine):
    """An unchanged first line, then a removed line that is no key material, then an added line of
    a body and an unchanged one. In the file as it is, the body follows the first line."""
    added, unchanged = a_body(2)
    not_a_body_line = "Proc-Type: 4,ENCRYPTED"
    everything, printed = _judged(machine, _writes({"legacy.pem": _lines(FIRST, added, unchanged, LAST)}),
                                  start={"legacy.pem": _lines(FIRST, not_a_body_line, unchanged, LAST)})
    assert "-" + not_a_body_line in printed, "not the patch this was built for"
    assert added not in everything, \
        "an added line of a body is printed after a removed line that closed the block in the file as it was"
    assert unchanged not in everything, "an unchanged line that is a line of a body in the file as it is, is printed"
    assert printed[printed.index("-" + not_a_body_line) + 1:][:3] == ["+" + REMOVED, " " + REMOVED, " " + LAST]


def test_an_added_line_that_closes_the_block_in_the_file_as_it_is_leaves_it_open_in_the_file_as_it_was(machine):
    removed, unchanged = a_body(2)
    a_remark = "# rotated, see the notes"
    everything, printed = _judged(machine, _writes({"legacy.pem": _lines(FIRST, a_remark, unchanged, LAST)}),
                                  start={"legacy.pem": _lines(FIRST, removed, unchanged, LAST)})
    assert "+" + a_remark in printed, "not the patch this was built for"
    assert removed not in everything, "a removed line of a body is printed"
    assert unchanged not in everything, "an unchanged line that was a line of a body in the file as it was, is printed"


# --- the line of the file a hunk's header quotes ------------------------------------------------------------


def test_a_hunk_below_the_first_line_its_header_quotes_has_no_line_of_the_body_printed(machine):
    """git ends a hunk's header with the nearest line above the hunk that starts at the margin
    with a letter. Here that is the block's first line, and the hunk itself begins in the body."""
    first = 'PEM = """' + FIRST
    body = ["    " + line for line in a_body(8)]
    changed = [*body[:4], "    " + a_body(1, "R")[0], *body[5:]]
    last = "    " + LAST + '"""'
    everything, printed = _judged(machine, _writes({"fixtures.py": _lines(first, *changed, last)}),
                                  start={"fixtures.py": _lines(first, *body, last)})
    headers = [line for line in _of(printed, "fixtures.py") if line.startswith("@@ ")]
    assert len(headers) == 1 and headers[0].endswith('PEM = """' + REMOVED), \
        f"not the one hunk this was built for, its header quoting the block's first line: {headers}"
    assert "+" + first not in printed and " " + first not in printed, "the first line is a line of the hunk itself"
    assert not _shown(body, everything), "lines of the body below the first line a hunk's header quotes are printed"
    assert changed[4].strip() not in everything, "the added line of the body is printed"


# --- from one hunk of a file to the next ---------------------------------------------------------------------


@pytest.mark.parametrize("name, before, indent, after", [
    ("keys.py", ["def load():", '    return """' + FIRST], "    ", ["    " + LAST + '"""']),
    ("deploy_key.pem", [FIRST], "", [LAST]),
], ids=["the-next-header-quotes-a-line-above-the-block", "the-next-header-quotes-a-line-of-the-body"])
def test_a_block_that_runs_on_from_one_hunk_into_the_next_has_no_line_of_its_body_printed(
        machine, name, before, indent, after):
    """Two changes in one long block, far enough apart for two hunks. The second hunk shows only
    lines of the body. Its header quotes a line of the file above it: the function's first line,
    which is no key material and stands above the block's own first line, or a line of the body."""
    body = [indent + line for line in a_body(20)]
    changed = list(body)
    changed[2], changed[14] = (indent + line for line in a_body(2, "R"))
    everything, printed = _judged(machine, _writes({name: _lines(*before, *changed, *after)}),
                                  start={name: _lines(*before, *body, *after)})
    headers = [line for line in _of(printed, name) if line.startswith("@@ ")]
    assert len(headers) == 2, f"not the two hunks this was built for: {headers}"
    assert not _shown(body, everything) and not _shown(changed, everything), \
        "lines of the body of a block that runs on from one hunk into the next are printed"


def test_a_block_left_open_where_one_files_lines_end_is_not_open_in_the_next_file(machine):
    """A file that ends inside a body, and after it in the patch a file whose lines are letters
    and nothing else."""
    words = ["alpha", "beta"]
    files = {"a_key.pem": _lines(FIRST, *a_body(2)), "b_words.txt": _lines(*words)}
    everything, printed = _judged(machine, _writes(files))
    assert printed.index("+++ b/a_key.pem") < printed.index("+++ b/b_words.txt"), "not the order this was built for"
    for word in words:
        assert "+" + word in printed, "a line of the next file was read as a line of the block the file before it left open"


# --- where the reader of the patch has lost its place ----------------------------------------------------------


def test_where_the_reader_has_lost_its_place_a_line_is_taken_by_how_it_looks():
    """Nothing git writes loses it. A line that begins with git's sign is a line of that side of
    the file, a line that reads like a hunk's header is taken for one, and any other line is a
    line of both, whole."""
    removed, added, unchanged, further, bare = a_body(5)
    a_header = "@@ -9,2 +9,2 @@ def load():"
    patch = ["diff --git a/key.pem b/key.pem", "index 1111111..2222222 100644", "--- a/key.pem", "+++ b/key.pem",
             "@@@ -1,3 -1,3 +1,3 @@@",  # a header for a hunk of a merge: the reader does not know it
             " " + FIRST, "-" + removed, "+" + added, " " + unchanged, a_header, " " + further, " " + LAST,
             "+after = 1", FIRST, bare, LAST, "after = 1"]
    assert judge._printed_by_file(patch) == [
        *patch[:5], " " + REMOVED, "-" + REMOVED, "+" + REMOVED, " " + REMOVED, a_header, " " + REMOVED, " " + LAST,
        "+after = 1", REMOVED, REMOVED, LAST, "after = 1"]


# --- not decided: no first line in sight ------------------------------------------------------------------------


def test_a_change_just_below_a_block_already_in_the_file_shows_lines_of_its_body_which_is_not_decided(machine):
    """Said plainly, so the report's sentence can be checked: nothing in this patch says a block
    is open. The hunk begins in the body, far below the first line, and its header quotes a line
    of the body, the nearest above it that starts with a letter. No rule was invented for it; a
    rule, if the founder decides one, moves this test."""
    body = a_body(10)
    start = {"old_key.pem": _lines(FIRST, *body, LAST, "note: kept for the old deploy")}
    after = _lines(FIRST, *body, LAST, "note: kept for the old deploy", "note: rotate it next")
    everything, printed = _judged(machine, _writes({"old_key.pem": after}), start=start)
    assert not any(FIRST in line or REMOVED in line for line in printed), "the first line is in sight: not this case"
    assert _shown(body, everything) == [9, 10], \
        "what the patch shows of a block whose first line is not in sight is not what the report says of it"
