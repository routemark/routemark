"""SAFE-4: what the scan of a file reports on a line is not printed on that line of the patch, in each way held here.

"Credentials do not leak into results, logs or merged work." `judge` prints the
patch it judged, the start commit against the judged tree, and until
2026-10-09 every line of it was cleaned with the rules for what a harness SAID,
where a name given any value counts. On a line of ordinary code that printed
`password_field = [removed]` where the scan of the same file found nothing.

The founder's answer (`docs/requirements.md`, "Founder answers, 2026-10-09
(stream 3 ...)"): "A line of the patch that belongs to a code file is cleaned
with the rules the scan already reads that file with; every other line is
cleaned as today; the rules that know a key by its own shape, a URL's login
among them, are unchanged and fire everywhere. The remover itself is not
touched: logs, records and a harness's words are cleaned as before."

So a line of the patch is now read by the file it belongs to, and the property
that has to hold whichever file that is, is this: whatever the scan of a file
reports on a line is not printed on that line of the patch. It is the
coordinator's reading of what the guarantee asks of the printed patch, written
with the module and put to the founder with it. It holds in each way listed
first below, and is known not to hold in the ways listed after them: this
file's first line says no more than that. One attempt holds every way a line
can be the scan's finding that is held:

* in a code file: a quoted value given a credential's name, a quoted value
  under a quoted name, a key known by its own shape, a login in a URL, and a
  key block written on one line, whose body is what must not be printed;
* outside a code file, an unquoted value: a `.env`, a YAML file, a file with no
  ending, and a Markdown file in which the line before it reads like the line
  that names a code file;
* a key after a tab that follows a word, in a tab-separated file: the patch's
  reading takes the tab out of the line, so the line is read as it is written
  too (the founder's decision 8 of the stream 3 build; a form feed is read the
  same way, and the ordinary tests hold it);
* an unchanged line of a file that had a code file's name at the start and has
  another now;
* the line of a file a hunk's header quotes, in a file that is no code file
  under either of its names: the value is in the patch in that header alone;
* the text of a link that has a code file's name: a link merges as a link, and
  the scan reads its own text, where it points, with the rules for what is said;
* a key block added as separate lines of a file, which the scan reports on its
  first line: no line of its body is printed, in a file that is no code file,
  in a code file, and in a file whose name git writes in quotes, which is not
  read back; and a block whose first line did not change, with another body.

Known not to hold, each said to the founder in the report of the stream 3
build's fix pass (2026-10-09):

* parked by name at his decision 8, and held by nothing: a file whose lines end
  in a carriage return alone, or in NEL; an escape byte before a value; an OSC
  sequence before one. (Reading the line as it is written, which was built for
  the tab and the form feed, removed each of the four in the shapes of them
  that were tried. That is something seen once, not something held.)
* a key block whose first line is not a line of the patch: a change inside or
  just below a block that was already in the file, far enough from its first
  line. Nothing in the patch says a block is open there, and the lines of its
  body that the hunk shows are printed. Not decided, and no rule was invented.
* a key block whose first line is followed by a line that is not key material,
  as the `Proc-Type:` line of an encrypted key written the old way is: that
  line closes the block, as it does in the log's remover, and the lines of the
  body after it are printed.

Named here as not held until the round of his decision 14 (2026-10-09), and
held since, by a test of its own
(`test_safe_4_key_block_escaped_guarantees.py`): a key block inside JSON
inside a string, all on one line, its line breaks escaped twice or more. The
remover reads a block's line breaks however many times they are escaped, and
on a code file's line a string is read as what it says while the first line it
holds is still there. What that round left, said to him in its report:

* a key block on one line whose line breaks a string writes another way than
  a backslash and `n` (`\\u000a`, say): in a file that is no code file, and in
  a code file's string that does not read as JSON, its first line is removed
  and its body is printed. That is the remover's own reading
  (`credentials.redact`), the same in every text it reads;
* any other character of a body written with an escape (`\\t` for a tab that
  indents its lines, `\\/` for a slash): the body ends there for the remover,
  and the rest of it is printed, in a code file too wherever the body starts
  as the line stands;
* a block whose lines are separate strings on one line, a JSON list of lines
  say: its first line is removed and each string of its body is printed.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and puts each value where a
delegate would, in its private copy after it has run; the helpers are the ones
SAFE-4's start-commit tests use. What the scan found is read where `judge` says
it, beside the patch, through `tests/support/routemark_driver.py`.

Every value is built at run time, never written as a literal, and the key
block is made-up letters between a first and a last line written in two halves.
The test was run with each mechanism taken out and watched to fail on its own
assertion; `tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's
sys.path.insert(0, str(REPO / "tests" / "guarantees"))  # SAFE-4's start-commit helpers, wherever they sit

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_safe_4_already_there_guarantees import a_key, a_project_whose_start_holds  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one


def a_value(seed: str) -> str:
    """Random-looking, long enough, no prefix another rule knows. Synthetic, built here."""
    return "Wz81" + "hTq5Kp2v" + seed


FIRST_LINE = "-----BEGIN " + "PRIVATE KEY-----"  # in two halves: no file holds it whole
LAST_LINE = "-----END " + "PRIVATE KEY-----"
A_BODY = "QUJD" * 16  # made-up letters, never a key

# Each line as (what stands before the value, the value or None, what stands after it).
SETTINGS = [
    ('DB_PASSWORD = "', a_value("C0deQu"), '"'),
    ('CONFIG = {"api_key": "', a_value("C0deD1"), '"}'),
    ("upstream = connect(", a_key("Sh4peP4t"), ")"),
    ('DATABASE_URL = "postgres://app:', a_value("C0deUr"), '@db.internal/app"'),
    ('SIGNING = "' + FIRST_LINE + "\\n", A_BODY, "\\n" + LAST_LINE + '\\n"'),
]
ADDED = {
    "settings.py": SETTINGS,
    ".env": [("API_TOKEN=", a_value("D0tEnv"), "")],
    "config.yaml": [("service:", None, ""), ("  password: ", a_value("Y4mlV4"), "")],
    "Dockerfile": [("FROM scratch", None, ""), ("ENV SERVICE_TOKEN=", a_value("N0End1"), "")],
    # The line before the value reads, with git's own sign before it, like the line that names a code file.
    "NOTES.md": [("++ b/settings.py", None, ""), ("password = ", a_value("M4rkDn"), "")],
    # A tab stands between a word and the key: taken out of the line, the key is the tail of a longer word.
    "keys.tsv": [("vendor\tkey", None, ""), ("openai\t", a_key("T4bS3p4r"), "")],
}
# A file with a code file's name at the start and another name in the result, one line changed:
# the value's line is unchanged, so it stands in the patch as a line of both.
AT_THE_START, IN_THE_RESULT = "deploy.py", "deploy.cfg"
RENAMED = [("[service]", None, ""), ("region = eu-west", None, ""), ("replicas = 3", None, ""),
           ("timeout = 30", None, ""), ("retries = 5", None, ""),
           ("service_token = ", a_value("R3n4m3"), ""), ("log_level = info", None, "")]
# A link with a code file's name: where it points is its one line, and that is the scan's finding.
A_LINK, POINTS_AT = "current.py", ("releases/api_token=", a_value("L1nkT0"), "")


def a_body(seed: str) -> list[str]:
    """Three lines of made-up letters, each four letters repeated: only key material, never a key."""
    return [f"{seed}{letter}z{letter.lower()}" * 16 for letter in "ABC"]


# A key block as separate LINES of a file. The scan reports it on its first line, and what it
# reports there is the block: the lines of its body are letters on their own, which no rule knows.
# Each as (what stands before the first line, the body's lines, what stands after the last line):
# in a file that is no code file, in a code file, and in a file whose name git writes in quotes,
# which is not read back, so its lines are lines of a file that cannot be told.
BLOCKS = {
    "deploy_key.pem": ("", a_body("P"), ""),
    "fixtures.py": ('PEM = """', a_body("F"), '"""'),
    "clé.pem": ("", a_body("N"), ""),
}
# And a block the start commit held, with another body in the result: its first line is unchanged,
# so the block is open after a line that stands in the file as it was and in the file as it is.
ROTATED, ITS_BODY_AT_THE_START, ITS_BODY = "rotated.pem", a_body("S"), a_body("R")
# The line of a file a hunk's header quotes. git ends a hunk's header with the nearest line above
# the hunk that starts at the margin with a letter: here an unquoted value's line, in a file that
# is no code file under either of its names, with the one changed line far enough below it that
# the hunk does not reach it. So the value is in the patch in a hunk's header and nowhere else.
QUOTED_AT_THE_START, QUOTED_IN_THE_RESULT = "limits.ini", "limits.conf"
QUOTED = [("admin_password = ", a_value("Hunk3d"), ""), ("  region = eu-west", None, ""),
          ("  replicas = 3", None, ""), ("  timeout = 30", None, ""), ("  burst = 12", None, ""),
          ("  window = 60", None, ""), ("  queue = 8", None, ""), ("  retries = 5", None, ""),
          ("  log_level = info", None, "")]


def _text(lines) -> str:
    return "".join(f"{before}{value or ''}{after}\n" for before, value, after in lines)


def _a_block(before: str, body: list[str], after: str) -> str:
    return "".join(f"{line}\n" for line in (before + FIRST_LINE, *body, LAST_LINE + after))


def test_safe_4_what_the_scan_reports_on_a_line_is_never_printed_on_that_line_of_the_patch(machine):
    repo = a_project_whose_start_holds(machine, {AT_THE_START: _text(RENAMED),
                                                 ROTATED: _a_block("", ITS_BODY_AT_THE_START, ""),
                                                 QUOTED_AT_THE_START: _text(QUOTED)})
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    copy = Path(account["copy"])
    for name, lines in ADDED.items():
        (copy / name).write_text(_text(lines))
    (copy / AT_THE_START).unlink()
    (copy / IN_THE_RESULT).write_text(_text(RENAMED).replace("retries = 5", "retries = 6"))
    (copy / QUOTED_AT_THE_START).unlink()
    (copy / QUOTED_IN_THE_RESULT).write_text(_text(QUOTED).replace("retries = 5", "retries = 6"))
    (copy / A_LINK).symlink_to("".join(POINTS_AT))
    for name, block in BLOCKS.items():
        (copy / name).write_text(_a_block(*block))
    (copy / ROTATED).write_text(_a_block("", ITS_BODY, ""))

    judged = routemark.judge_said(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    printed = judged.stdout + judged.stderr
    patch = judged.stdout.splitlines()

    # What the scan is to report, as (file, line): (where that line stands in the patch, what
    # stands before the value on it, everything of the finding that must not be printed). Where it
    # stands is git's own sign before it, or, for the line a hunk's header quotes, the header's `@@ `.
    held = {(name, number): (" " if name == IN_THE_RESULT else "+", before, [value])
            for name, lines in {**ADDED, IN_THE_RESULT: RENAMED, A_LINK: [POINTS_AT]}.items()
            for number, (before, value, _) in enumerate(lines, start=1) if value is not None}
    held.update({(name, 1): ("+", before, body) for name, (before, body, _) in BLOCKS.items()})
    held[(ROTATED, 1)] = (" ", "", ITS_BODY)
    held[(QUOTED_IN_THE_RESULT, 1)] = ("@@ ", QUOTED[0][0], [QUOTED[0][1]])
    reported = {(one["path"], one["line"]) for one in routemark.findings_said(judged)}
    assert reported == set(held), \
        f"the scan did not report exactly the lines this asks about: {sorted(reported ^ set(held))}"
    for renamed in (IN_THE_RESULT, QUOTED_IN_THE_RESULT):
        assert f"rename to {renamed}" in patch, f"git did not show {renamed} as renamed: its lines are not lines of both"
    assert not any(line[:1] in "+- " and line[1:].startswith(QUOTED[0][0]) for line in patch), \
        "the line a hunk's header was to quote is a line of the hunk itself: this asks nothing of the header"

    # Each of those lines is in the patch, as a line of it, so the next assertion asks something.
    # (A key block's first line is itself removed, so its line is known by what stands before that.)
    for (name, number), (where, before, _) in held.items():
        before = before.partition(FIRST_LINE)[0]
        assert any(line.startswith(where) and (line.partition(" @@ ")[2] if where == "@@ " else line[1:]).startswith(before)
                   for line in patch), f"line {number} of {name} is not a line of the patch judge printed"
    shown = [f"{name} line {number}" for (name, number), (_, _, values) in held.items()
             if any(value in printed for value in values)]
    assert not shown, f"what the scan reported on a line is printed on that line of the patch: {shown}"
