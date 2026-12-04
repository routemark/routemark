"""`opencode export` is not read-only, and Routemark no longer says it is (stream 3, track D, item 4).

The row of 2026-09-24: OpenCode's `export` starts an instance of OpenCode, which makes directories, writes
logs and may start a plugin install, and the line Routemark prints beside every harness's read command
called it "read-only". The founder's words, 2026-10-09, for OpenCode's line ONLY:

    <harness>'s own record of that session, by its own command (Routemark prints this and never runs it;
    it may write in OpenCode's own folders; read it narrowly, never the whole export): ...

Prime's line stays exactly as it was, "read-only" included: its command is `grep` and `jq`. Which
harness's command only reads is its ADAPTER's to say (charter principle 5: a harness is a skill and a thin
adapter), so `progress.py` names no harness. The three shipped places that called a harness's read command
"read-only" lose that word and gain none; the quickstart's sample shows the line as it is printed.
"""

from __future__ import annotations

import inspect
import re
from pathlib import Path

import routemark_driver as routemark

from routemark import progress, skills
from routemark.harnesses import opencode, prime
from test_harness_prime import install, machine, project  # noqa: F401  (fixtures)

REPO = Path(__file__).resolve().parent.parent
SHIPPED = skills.packaged_dir()
A_RUN = re.compile(r"\b[0-9]{8}T[0-9]{6}-[0-9a-f]{6}\b")
SESSION = "01a062dc-c75e-74fb-9442-000000000001"

OPENCODES_LINE = ("opencode's own record of that session, by its own command (Routemark prints this and never "
                  "runs it; it may write in OpenCode's own folders; read it narrowly, never the whole export): ")
PRIMES_LINE = ("prime's own record of that session, read-only (Routemark prints this and never runs it; read it "
               "narrowly, never the whole export): ")
PIS_LINE = ("pi's own record of that session, read-only (Routemark prints this and never runs it; read it "
            "narrowly, never the whole export): ")
WITH_THE_BOX = " -- read it before merge or abandon: it goes with the box."


def _flat(text: str) -> str:
    return " ".join(text.split())


# --- the line, as `progress.read_command_said` builds it ---------------------------------------------


def test_opencodes_line_reads_as_agreed():
    command = opencode.read_command("ses_abc123")
    assert progress.read_command_said("opencode", command, False) == [OPENCODES_LINE + command]
    assert progress.read_command_said("opencode", command, True) == [OPENCODES_LINE + command + WITH_THE_BOX]


def test_primes_line_is_unchanged_byte_for_byte():
    command = prime.read_command(SESSION)
    assert progress.read_command_said("prime", command, False) == [PRIMES_LINE + command]
    assert progress.read_command_said("prime", command, True) == [PRIMES_LINE + command + WITH_THE_BOX]


def test_without_a_command_there_is_still_no_line():
    for harness in ("opencode", "prime"):
        assert progress.read_command_said(harness, None, False) == []
        assert progress.read_command_said(harness, "", True) == []


def test_what_its_command_may_write_is_the_adapters_to_say_and_progress_names_no_harness(monkeypatch):
    assert opencode.read_command_may_write() == "it may write in OpenCode's own folders"
    said_here = inspect.getsource(progress.read_command_said).lower()
    assert "opencode" not in said_here and "prime" not in said_here, "progress names a harness"
    # The words are the adapter's: change what it says and the line says that.
    monkeypatch.setattr(opencode, "read_command_may_write", lambda: "it may write where this test says")
    assert progress.read_command_said("opencode", "the-command", False) == [
        "opencode's own record of that session, by its own command (Routemark prints this and never runs it; "
        "it may write where this test says; read it narrowly, never the whole export): the-command"]


# --- the line, as `delegate` and `progress` print it -------------------------------------------------


def _the_line(said: str) -> str:
    lines = [line for line in said.splitlines() if "own record of that session" in line]
    assert len(lines) == 1, said
    return lines[0]


def _printed_twice(machine, repo, **how):  # noqa: F811
    """One delegation as a person meets it. -> (what `delegate` printed, what `progress` printed, the command)."""
    done = routemark.delegate_said(machine, repo, **how)
    assert done.returncode == 0, done.stdout + done.stderr
    run = A_RUN.search(done.stdout).group(0)
    asked, told = routemark.progress(machine, run)
    assert asked.returncode == 0 and told["read_command"], asked.stdout + asked.stderr
    said = routemark.progress_said(machine, run)
    assert said.returncode == 0, said.stdout + said.stderr
    return done.stdout, said.stdout, told["read_command"]


def test_delegate_and_progress_print_opencodes_line_as_agreed(machine):  # noqa: F811
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    at_the_end, asked_later, command = _printed_twice(machine, repo)
    assert command.startswith('f=$(mktemp "${TMPDIR:-/tmp}/routemark-export.XXXXXX") && opencode export ')
    for said in (at_the_end, asked_later):
        assert _the_line(said) == OPENCODES_LINE + command
        assert "read-only" not in _the_line(said)


def test_delegate_and_progress_print_primes_line_as_before(machine, project):  # noqa: F811
    at_the_end, asked_later, command = _printed_twice(machine, project, harness="prime", task="Write a greeting.")
    assert command.startswith("jq -c ") and "prime-agent" not in command
    for said in (at_the_end, asked_later):
        assert _the_line(said) == PRIMES_LINE + command


# --- what quotes the line, or called the command read-only --------------------------------------------


def test_the_quickstarts_sample_shows_pis_line_as_it_is_printed():
    """The sample is the founder's by-hand walk with Pi (2026-12-04 UTC), so the line is Pi's."""
    quoted = [line for line in (REPO / "docs" / "quickstart.md").read_text().splitlines()
              if "own record of that session" in line]
    assert quoted == [PIS_LINE + "..."], quoted


def test_no_shipped_file_calls_a_harness_read_command_read_only():
    said = [str(path.relative_to(SHIPPED)) for path in sorted(SHIPPED.rglob("*.md"))
            if "own read-only command" in _flat(path.read_text())]
    assert not said, f"still called read-only in: {said}"


def test_the_three_places_lost_that_word_and_gained_none():
    """Each sentence as it was, less "read-only"."""
    fix = _flat((SHIPPED / "routemark-fix" / "SKILL.md").read_text())
    assert ("the kept log (`<state home>/runs/<run id>/output.log`), the session id, and the harness's own "
            "command for its record of that session. Routemark prints that command and never runs it.") in fix
    reference = _flat((SHIPPED / "routemark" / "REFERENCE.md").read_text())
    assert ("the kept log at `<state home>/runs/<run id>/output.log`, and the harness's own command for its "
            "record of the session, which Routemark prints and never runs.") in reference
    report = _flat((SHIPPED / "routemark-opencode" / "REPORT.md").read_text())
    assert "and `read_command()` for OpenCode's own command for a session's record." in report
