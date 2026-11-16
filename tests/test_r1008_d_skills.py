"""Track D of the round of 2026-10-08: the skill text, after tracks A, B, C, E and F were built.

Skill text only, apart from the fake OpenCode (`tests/test_r1008_d.py`). The round's brief
(`docs/next-session-round-2026-10-08.md`, "Track D") lists ten items, and the five built tracks
handed over every sentence their change made untrue (`docs/reviews/round-2026-10-08/
guidance-handover.md`). These pin the sentences that carry a decision of the founder's, so a later
round that drags one back is caught here, and pin that the old sentences are gone:

- his rule of 2026-10-07 on what a Controller's own mode means for a delegate (item 8), in the
  loop skill and in each Controller's own skill. It is guidance and no code: Routemark cannot see
  a Controller's mode;
- a standing yes counts for a retry too (item 1);
- `readable` can be one of two layers (OpenCode has the second; Prime was read as having none), and
  adding to it is the user's in every mode, in every shipped file (items 2 and 8);
- a hidden check written in Python (item 9, the Windows report's finding 4), with the fact itself
  measured through a judgement;
- on Linux and WSL2 every writing command needs Codex's approval (item 10);
- the form of a harness skill gains "What can end or stall a run early" (items 3 to 6);
- `routemark checks` where setup agrees the checks and where a `readable` entry is tried (track C),
  and what a fresh attempt on another harness starts with (track A).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from platforms import needs_python3_on_the_pretend_path
from routemark import skills
from routemark.harnesses import opencode

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

SHIPPED = skills.packaged_dir()
LOOP = SHIPPED / "routemark" / "SKILL.md"
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"
FIX = SHIPPED / "routemark-fix" / "SKILL.md"
SETUP = SHIPPED / "routemark-setup" / "SKILL.md"
CLAUDE_CODE = SHIPPED / "routemark-claude-code" / "SKILL.md"
CODEX = SHIPPED / "routemark-codex" / "SKILL.md"
OPENCODE = SHIPPED / "routemark-opencode" / "SKILL.md"
PRIME = SHIPPED / "routemark-prime" / "SKILL.md"
PI = SHIPPED / "routemark-pi" / "SKILL.md"
BUILDING = SHIPPED / "routemark-skill-building" / "SKILL.md"
SECTION = "## What can end or stall a run early"
COLUMNS = "| What it is | Default | Where: seen, or read | What moves it | What a run looks like when it is hit |"


def _flat(path) -> str:
    return " ".join(path.read_text().split())


# --- item 8: a Controller's own mode and a delegate (the founder, 2026-10-07) ---------------------

LOOP_RULE = ("- None of your own access or mode carries to a delegate. What it is refused or asks for is yours "
             "to decide only where the user has you acting without their approval, or told you to keep "
             "going; else, or unsure which, ask and wait. In every mode `readable` and containment are the "
             "user's.")
THE_LIST = ("**In every mode, the charter's list waits for the user** (AUTO-4): waiving a review, accepting a "
            "blocking finding, merging after a credential finding, installing software on the machine, "
            "changing a project's policy. Adding a folder to a project's `readable` list, or making a "
            "sandboxed project open, changes that project's policy. So nothing you decide for a delegate "
            "widens what it can read or reach: that is the user's yes, whatever mode you are in.")
WAITS = ("- **In a mode where your own actions wait for the user's approval, you ask and wait.** One sentence: "
         "what was refused or asked for, and what you recommend.")
CANNOT_TELL = "- **If you cannot tell which of the two you are in, ask.**"


def test_the_loop_says_the_rule_in_one_bullet_under_what_the_user_can_rely_on():
    text = _flat(LOOP)
    assert LOOP_RULE in text
    assert text.index("## What the user can rely on") < text.index(LOOP_RULE)


@pytest.mark.parametrize("path, decides", [
    (CLAUDE_CODE, "- **In auto mode, or any mode where your own actions go ahead without the user's approval, or "
                  "where the user has told you to keep going without them, the decision is yours.**"),
    (CODEX, "- **In Full Access, or any mode where your own actions go ahead without the user's approval, or "
            "where the user has told you to keep going without them, the decision is yours.**"),
])
def test_each_controller_skill_says_the_three_points_in_its_own_words(path, decides):
    text = _flat(path)
    assert "none of it carries over to a delegate" in text, path.parent.name
    assert "without any option of the harness's own that answers yes to everything" in text
    for said in (decides, WAITS, CANNOT_TELL, THE_LIST):
        assert said in text, f"{path.parent.name} does not say {said!r}"
    assert text.index(decides) < text.index(WAITS) < text.index(CANNOT_TELL) < text.index(THE_LIST)


def test_the_rule_is_guidance_and_no_skill_says_routemark_checks_or_holds_a_mode():
    for path in (CLAUDE_CODE, CODEX):
        assert "Routemark cannot see your mode, so none of this is checked for you." in _flat(path)
    # Nothing on the command line stands behind it: no option of any command names a mode.
    options = {option for node in _nodes(skills.the_command_line()) for option in node["options"]}
    named = {option for option in options if re.fullmatch(r"--(?:[a-z-]+-)?mode|--auto[a-z-]*", option)}
    assert not named, named


def _nodes(node: dict):
    yield node
    for child in node["children"].values():
        yield from _nodes(child)


def _every_shipped_file() -> list[Path]:
    return sorted(path for path in SHIPPED.rglob("*") if path.is_file())


# The words that once gave a Controller leave to widen a project's `readable` list by itself, each
# as the shipped file that had it said it (one line, lower case). The fix skill had the first; the
# loop skill's REFERENCE.md, sections 1a and 5a, had them all until the review of track D found
# them there (2026-10-08, `tests/test_review_1008_d.py`).
THE_OLD_LEAVE = (
    "tell the user what you granted",
    "grant the one folder",
    "it is yours to keep, with the user beside you",
    "for anything that could hold logins or keys, ask them first and wait",
    "you wait for the yes rather than assume it",
    "and put that folder on the `readable` list",
)


def test_no_skill_has_the_controller_grant_a_folder_and_tell_the_user_afterwards():
    """The fix skill once read "Tell the user what you granted; ask them first for anything that could
    hold logins or keys": a folder that could not was the Controller's to add. Adding to `readable`
    changes a project's policy, which waits for the user in every mode (his "1 yes", 2026-10-07).

    EVERY shipped file, reports and recommendations and examples included (the fix pass, 2026-10-08):
    this test read the fix skill alone while the same leave stood, word for word, in REFERENCE.md,
    which the fix skill sends a Controller to."""
    files = _every_shipped_file()
    assert {FIX, REFERENCE, LOOP, SETUP, OPENCODE} <= set(files) and len(files) >= 15, files
    for path in files:
        text = _flat(path).lower()
        for old in THE_OLD_LEAVE:
            assert old not in text, f"{path.relative_to(SHIPPED)} still says {old!r}"
    assert ("Adding a folder to `readable` changes the project's policy, so it waits for the user's yes "
            "whatever mode you are working in: ask, say so when the folder could hold logins or "
            "keys, and add it only on their yes.") in _flat(FIX)


def test_the_reference_says_the_readable_list_is_the_users_to_widen_in_every_mode():
    """Sections 1a and 5a of the loop skill's REFERENCE.md, which `routemark-fix` sends a Controller
    to: the same rule as the fix skill's, in the sentences that had the old leave."""
    text = _flat(REFERENCE)
    first = text.split("### 1a. What a sandboxed project fences", 1)[1].split("## 2. Decide", 1)[0]
    assert ("It is the user's to widen, with you beside them: adding a folder changes the project's policy, "
            "so it waits for their yes whatever mode you are working in (the founder, 2026-10-07). "
            "Ask for the one folder a tool actually needs, narrowest that works, one at a time, say so when "
            "it could hold logins or keys, and add it only on their yes.") in first
    assert "and ask the user for that folder on the `readable` list below." in first
    fifth = text.split("### 5a. When a sandboxed delegate says it needed", 1)[1].split("### 5b.", 1)[0]
    assert ("what was denied, what it would take, and what you recommend, saying so when the folder could "
            "hold logins or keys. Then wait for their yes, whatever mode you are working in: adding to "
            "`readable` changes the project's policy.") in fifth
    assert "2. **On a yes, add that one folder to `readable`**" in fifth
    assert "Then say in plain words what was added." in fifth


# --- item 1: a standing yes counts for a retry ----------------------------------------------------


def test_the_fix_skill_no_longer_asks_before_every_retry_whatever_the_user_said():
    text = _flat(FIX)
    assert "Ask the user before retrying -- delegating is never silent (AUTO-2)." not in text
    assert ("Ask the user before retrying, unless a yes they have already given covers it: they asked for "
            "this delegation, or told you to keep going after a failure. Then tell them what failed and "
            "what you are retrying with, and do not ask again. A retry is never silent, "
            "and a different model or provider is a choice that is still asked.") in text


def test_the_skill_specification_says_a_yes_already_given_is_the_yes():
    assert ("has the Controller ask the user first, unless the user has already said: a yes already given "
            "is the yes, and is not asked for again.") in _flat(BUILDING)
    assert "never write a step that has the Controller decide what is the user's to say" in _flat(BUILDING)


# --- item 2 and track C: `readable` is one of two layers, and `routemark checks` tries an entry -----


def test_the_fix_skill_names_both_layers_and_where_the_harness_one_is_explained():
    """MOVED 2026-10-08 (the fix pass): the sentence said "the delegate's own harness has a rule of
    its own", of every harness. The same round's reading of Prime found no permission rule at all
    (`docs/reviews/harness-limits-2026-10-07/prime.md`, row 4: "None. Nothing asks."), so with a
    Prime delegate a Controller would have named to the user a second layer that is not there."""
    text = _flat(FIX)
    assert ("- **`readable` can be one of two layers.** It opens Routemark's own fence, for the project's "
            "checks and for a delegate, and nothing else. OpenCode has a rule of its own for paths outside "
            "the project, which a `readable` entry does not change: `routemark-opencode` says what that rule "
            "is and what the user adds to their own OpenCode settings") in text
    assert '("A `readable` folder needs the user\'s allow in OpenCode\'s settings as well")' in text
    assert "With an OpenCode delegate, name both layers to the user in the same sentence." in text
    assert "Prime's source was read as having no such rule (read, not seen)." in text
    assert "The delegate's own harness has a rule of its own" not in text
    assert "**A `readable` folder needs the user's allow in OpenCode's settings as well.**" in _flat(OPENCODE)


def test_setup_runs_the_agreed_checks_inside_the_sandbox_before_anything_is_delegated():
    text = SETUP.read_text()
    step = text.split("4. **The project's checks.**", 1)[1].split("A project with no test command yet", 1)[0]
    assert "   routemark checks --project <the project's directory>\n" in step
    flat = " ".join(step.split())
    # The image round (2026-10-31): the same on an image project, in a fresh container of its image.
    assert ("On a sandboxed or image project, run the agreed checks once now, inside the fence, before anything is "
            "delegated:") in flat
    assert "It starts no delegate and records nothing, and nothing requires it." in flat
    assert "ask for the one folder, add it on their yes, and run the same line again." in flat


def test_the_fix_skill_gives_the_checks_command_for_trying_a_readable_entry():
    text = FIX.read_text()
    section = text.split("## On a sandboxed project", 1)[1].split("## Retry", 1)[0]
    assert "  routemark checks --project <the project's directory>\n" in section
    assert "To try a `readable` entry without a delegation" in " ".join(section.split())


def test_claude_code_gives_checks_the_long_timeout_and_says_what_an_ended_turn_leaves():
    assert ("`routemark checks` runs for as long as the project's checks do: give it the same "
            "`timeout: 600000`, in the foreground. If the end of your turn ends it, the folder it was working "
            "in stays in Routemark's working area until `routemark clean-up` takes it back.") in _flat(CLAUDE_CODE)


# --- item 9: a hidden check written in Python (the Windows report's finding 4) --------------------

LOOP_PYTHON = ("A Python script gets `python3 -I`, so it cannot import the project until it adds the directory "
               "it runs in to `sys.path`; a shell line can.")
THE_LINE = "import os, sys; sys.path.insert(0, os.getcwd())"


def test_the_loop_and_the_codex_skill_say_how_a_hidden_python_check_reaches_the_project():
    assert LOOP_PYTHON in _flat(LOOP)
    codex = _flat(CODEX)
    # The night-2 rewrite (ROU-174): the Codex skill's own copy of the loop's sentence went (the loop says it to
    # every Controller); the Codex skill keeps the line and the shell form, and the walk that found it is in
    # REFERENCE.md's "What was measured: routemark-codex".
    assert "A hidden Python script puts the directory it runs in on `sys.path`" in codex
    assert f"(`{THE_LINE}`)" in codex and '(`python3 -c "..."`)' in codex
    assert "**A hidden check written as a Python script cannot import the project as it stands**" not in codex
    assert "from textkit import title_case" in _flat(LOOP.parent / "REFERENCE.md")


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _hidden_check_exits(machine, repo, name: str, text: str) -> tuple[int, str]:
    hidden = machine.tmp / name
    hidden.write_text(text)
    done, account = routemark.delegate(machine, repo, hidden=hidden)
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    (only,) = found["hidden_checks"]
    return only["exit_code"], only.get("output") or ""


@needs_python3_on_the_pretend_path
def test_what_the_skills_say_of_a_hidden_python_script_is_what_a_judgement_does(machine):
    """The fact, through `routemark judge`: a hidden script fed to `python3 -I` cannot import a module
    that is in the judged tree; with the skill's own line first it can; and a shell line in a `.toml`
    can as it is. A harmless marker module, committed in the project."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    (repo / "markermod.py").write_text('MARK = "marker"\n')
    for command in (["add", "-A"], ["commit", "-q", "-m", "a module to import"]):
        subprocess.run(["git", *command], cwd=repo, env=machine.env(), check=True, capture_output=True)
    assert routemark.add_project(machine, repo).returncode == 0

    code, said = _hidden_check_exits(machine, repo, "plain.py", "import markermod\n")
    assert code != 0 and "ModuleNotFoundError" in said, (code, said)

    code, said = _hidden_check_exits(machine, repo, "with-the-line.py",
                                     THE_LINE.replace("; ", "\n") + "\nimport markermod\n")
    assert code == 0, said

    code, said = _hidden_check_exits(machine, repo, "a-shell-line.toml",
                                     "commands = ['python3 -c \"import markermod\"']\n")
    assert code == 0, said


# --- item 10: on Linux and WSL2 every writing command needs Codex's approval ----------------------


def test_the_codex_skill_says_every_writing_command_needs_the_approval_on_linux_and_wsl2():
    text = _flat(CODEX)
    assert ("**On Linux, and on Windows through WSL2, every Routemark command that writes needs that "
            "approval, not `merge` alone**") in text
    # Since `0.1.0b25` (ROU-104) the commands that take a run's lock say it too, where they ended in a
    # bare Python error; what they say there is `tests/test_b25_d.py`'s.
    assert ("`routemark delegate`, `routemark direct begin`, `routemark checks`, `judge`, `verdict`, `merge`, "
            "`attribute`, `abandon` and `direct end` stop with exit code 2, say "
            "\"Routemark's home at ... cannot be written from here\"") in text
    # Exact (the reviews of b25): `clean-up` stops that way only when it has something to take back,
    # and `stop` has words of its own, said once the run has been stopped (`tests/test_b25_d.py`).
    assert ("(`wait` says the same of its judging, and `clean-up` when it has a finished run's working area "
            "to take back; `stop` says its own words, with exit code 2, after the run has been stopped)") in text
    assert "`direct end` and `clean-up` stop with exit code 2" not in text
    assert "`answer` and `skills install` can still end in a bare Python error there" in text
    assert "`wait`, `answer`, `clean-up` and `skills install` still end in a bare Python error" not in text
    assert "and tell them before the first one." in text


def test_the_words_the_codex_skill_quotes_are_the_ones_routemark_says():
    from routemark import state
    from routemark.errors import Problem

    with pytest.raises(Problem) as said:
        with state.a_first_write_in(Path("/the/state/home")):
            raise OSError(30, "Read-only file system")
    assert said.value.message.startswith("Routemark's home at /the/state/home cannot be written from here")


# --- items 3 to 6: what can end or stall a run early ----------------------------------------------


def _the_table(path) -> list[list[str]]:
    section = path.read_text().split(SECTION + "\n", 1)[1].split("\n## ", 1)[0]
    return [[cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in section.splitlines() if line.startswith("|")]


@pytest.mark.parametrize("path", [OPENCODE, PRIME, PI])
def test_each_harness_skill_has_the_section_with_the_five_columns_and_says_seen_or_read_on_every_row(path):
    text = path.read_text()
    assert text.count(SECTION + "\n") == 1, path.parent.name
    assert COLUMNS in text
    header, rule, *rows = _the_table(path)
    assert len(header) == 5 and set(rule) == {"---"} and len(rows) >= 5, path.parent.name
    for row in rows:
        assert len(row) == 5 and all(row), row
        where = row[2].lower()
        assert "seen" in where or "read" in where, f"{path.parent.name}: this row does not say seen or read: {row[0]}"
    assert "is unchecked where it does not" in " ".join(text.split())


def test_the_skill_specification_names_the_section_and_its_five_columns():
    text = _flat(BUILDING)
    assert 'it has one section, named "What can end or stall a run early"' in text
    assert ("It is a table with five columns: what it is; its default; where that was seen in a real run or "
            "read in the harness's own source, with the version and the date; what moves it, and whose that "
            "is to set; and what a run looks like when it is hit, in the harness's own events and exit code. "
            "A row that was read and not seen says so.") in text


@pytest.mark.parametrize("path, limit", [(OPENCODE, "OpenCode's limit on one reply"),
                                         (PRIME, "Prime's limit on one reply"),
                                         (PI, "Pi's limit on one reply")])
def test_each_harness_skill_says_how_a_cut_off_run_reads_and_that_the_reading_is_the_controllers(path, limit):
    text = _flat(path)
    assert "**Reading a cut-off run.**" in text
    assert f"The reading is yours: that reply was cut off at {limit}, not finished, whatever the exit code said." in text
    assert ("Judge it, review what is there (work that did not finish is a `fail`, with a finding naming what "
            "is still to do), and carry the same session on with `--after`, your instruction narrower than "
            "the task was: one piece at a time.") in text
    assert "names no cause" in text.split("**Reading a cut-off run.**", 1)[1].split("The reading is yours", 1)[0]


def test_the_opencode_skill_shows_the_lines_its_adapter_builds():
    """Section 5, item 6 of the source reading: the skill showed the launch line without `--thinking`
    and the continuation with the follow-up on the command line. The adapter is the truth of both."""
    text = OPENCODE.read_text()
    argv, _ = opencode.command("<executable>", "the task", "<provider>", "<model>")
    assert " ".join(argv) + "\n" in text, "the skill's launch line is not the one the adapter builds"
    resumed, _ = opencode.command("<executable>", "the task", "<provider>", "<model>", session="<id>")
    assert f"`{' '.join(resumed)}`" in " ".join(text.split())
    assert "<followup>" not in text


def test_the_opencode_skill_says_which_stream_the_refusal_notice_is_on_and_that_it_ends_a_run_by_default():
    text = _flat(OPENCODE)
    assert "non-JSON line on the same stream as the events" not in text
    # The night-2 rewrite (ROU-174, 2026-10-18): which stream the notice is on moved to the OpenCode report.
    assert ("OpenCode writes that notice to standard error and its events to standard output (measured on "
            "1.18.35 with the two streams kept apart, 2026-10-08; the same in its source at 1.18.32).") in _flat(
        OPENCODE.with_name("REPORT.md"))
    assert "In the kept log its notice is one line that is not JSON" in text
    assert "By default that refusal ENDS the run" in text
    assert "It allows nothing: what was refused stays refused." in text
    assert ("You pass it, for one run, and only where the user has told you to keep going without them") in text
    # Without "(SAFE-8, AUTO-3)" since the founder's yes of 2026-10-19 (ROU-190): no printed line shows either.
    assert "Routemark's code sets none of this, and nothing in the user's files changes." in text


def test_the_prime_skill_says_what_the_kept_log_holds_now_and_what_is_0_9_1s():
    text = _flat(PRIME)
    assert "so the kept log is large" not in text
    assert "Routemark keeps each update's new text once and leaves the repeated copy out of the kept log" in text
    # The night-2 rewrite (ROU-174, 2026-10-18): the dated readings moved to the Prime report's "Moved from the skill".
    moved = _flat(SHIPPED / "routemark-prime" / "REPORT.md").split("## Moved from the skill: what was measured", 1)[1]
    assert "Measured on a 143 MB test stream, not yet on a real Prime run" in moved
    assert "on 0.9.1 a wrong model name was seen to cost about 17 seconds and nothing else" in moved
    assert "so there a wrong model name is not found out in seconds" in moved
    assert "is not found out in seconds" in text
    assert "with no terminal it no longer asks" in moved
    report = _flat(SHIPPED / "routemark-prime" / "REPORT.md")
    assert "Nothing breaks; disk is the cost." not in report
    assert "The exit 13 and the question above are 0.9.1's." in report


# --- the fix pass after the review (2026-10-08): sentences that said more, or less, than was read ---
#
# Each was checked against the file it was taken from before it was changed
# (`docs/reviews/harness-limits-2026-10-07/opencode.md` and `prime.md`): the row, the quote or the
# line is named beside each test.


def _the_row(path, starts: str) -> list[str]:
    (row,) = [row for row in _the_table(path)[2:] if row[0].startswith(starts)]
    return row


def test_the_permission_row_says_the_third_ask_ends_a_run_another_way_and_was_read_not_seen():
    """`opencode.md`, row C ("Source only ... This refusal fails the model call itself, not a tool, so
    the run ends with an `error` event ... and exit 1. The switch in row D does not change that") and
    its exit table. The row had put the three-identical-calls ask with the two that end a run at
    exit 0 and that the switch carries on."""
    default = _the_row(OPENCODE, "A permission asked with nobody there")[1]
    assert "three things are asked about" not in default
    assert "With no settings of the user's, two things are asked about and end a run this way:" in default
    assert ("A third is asked about too, the same tool call with the same input three times in one reply; by "
            "the same reading, with no line of source quoted for it and not seen, that refusal fails the "
            "model call itself, so the run ends with an `error` event and exit 1, and OpenCode's own switch "
            "does not change it. Everything else is allowed") in default


def test_the_opencode_skill_limits_the_document_passed_to_the_one_key():
    """`opencode.md`: "a value in `OPENCODE_CONFIG_CONTENT` wins over the user's own file ... inside
    `permission` the user's other patterns stay". The same variable could carry a `permission` rule,
    and the skill's only limit was on the user's FILE."""
    text = _flat(OPENCODE)
    said = ("Pass the document as it is written here, that one key and nothing else: a `permission` rule or "
            "any other setting passed this way would change what the user set for their own OpenCode, and "
            "that is theirs to say in every mode.")
    assert said in text
    assert (text.index("OPENCODE_CONFIG_CONTENT='") < text.index(said)
            < text.index("A continuation with `--after` is a command of its own"))


@pytest.mark.parametrize("path", [CLAUDE_CODE, CODEX])
def test_each_controller_skill_sends_the_controller_to_the_line_before_such_a_run_and_only_then(path):
    """The switch has to be passed when the run is STARTED, and the loop skill keeps a Controller out
    of a harness skill until set-up or a failed run: a run ended by a refusal is not a failed one.
    The exception is for the one run the switch is passed for, where the user has told the
    Controller to keep going without them. The loop skill's own rule is as it was."""
    text = _flat(path)
    assert "`routemark-opencode` gives the line" not in text
    assert ("With OpenCode, a refusal with nobody there ends the run unless OpenCode's own switch is passed "
            "for that run: read `routemark-opencode`'s \"What can end or stall a run early\" for the line "
            "before such a run (the loop skill's rule on when to read a harness skill gives way for this, "
            "and only where the user has told you to keep going without them, the only run the switch is "
            "passed for), and it is yours to pass only here.") in text
    # The core names the Pi skill too since the founder's 3 A of 2026-10-19 (the Pi round's sheet, `09b44516`).
    assert "routemark-opencode, routemark-prime or routemark-pi only to set up or after a failed run" in _flat(LOOP)


def test_the_opencode_report_says_what_else_is_asked_about_and_every_kind_of_place_let_through():
    """`opencode.md`, quote 16b (`read`: `"*.env": "ask"`) and the skill's own first sighting of a
    refusal, a `.env` read inside the project; and quote 16a, whose list has four entries, the
    fourth `referenceDirs`, where the report said three."""
    report = _flat(SHIPPED / "routemark-opencode" / "REPORT.md")
    assert "**What triggers it is a path NAMED outside the project**" not in report
    assert "**What triggers it most often is a path NAMED outside the project**" in report
    assert ("OpenCode's `read` tool on a `.env` file is asked about too ([SKILL.md](SKILL.md), \"What can end "
            "or stall a run early\").") in report
    assert "Three places outside the project" not in report
    assert ("**Four kinds of place outside the project are let through without an ask**: OpenCode's own "
            "saved-output folder, `<temporary folder>/opencode/`, its skill folders, and what its source "
            "calls reference folders (in the same list; what they are was not read).") in report


def test_the_prime_row_does_not_give_every_provider_error_three_quick_retries():
    """`prime.md`, row 8: "Never retried: bad request (except HTTP 404), refusal, permission, safety.
    Bad credentials: one retry"."""
    default = _the_row(PRIME, "A provider error")[1]
    assert default.startswith(
        "Three quick retries, after about 2, 4 and 8 seconds, for an error Prime takes to be passing (none "
        "for a bad request other than a 404, a refusal, a permission or a safety answer; one for bad "
        "credentials). Then, for a server error, an overload, a network error and ANY answer of 404"), default


# --- track A: what a fresh attempt on another harness starts with ---------------------------------


def test_the_fix_skill_says_what_a_fresh_copy_starts_with_and_to_judge_a_stopped_run_first():
    text = _flat(FIX)
    assert ("That copy starts with the files of the run's judged result, as the last attempt left them, what "
            "it deleted included") in text
    assert ("When that continuation goes to another harness, judge the stopped run first: a run a person "
            "stopped is not judged for you, and only a judged result's files are put into the fresh copy the "
            "other harness is given.") in text
    assert "`routemark judge --run <the stopped run's id>` decides nothing and needs no verdict." in text


def test_the_loop_no_longer_says_every_copy_is_made_from_head():
    text = _flat(LOOP)
    assert "private copy made from HEAD" not in text
    assert ("- The delegate works in a private copy made from a commit, fenced unless the project is open: "
            "none of the user's uncommitted or ignored work is in it, and it never writes to the real "
            "repository.") in text


def test_the_loop_gives_the_merge_command_whole_on_a_line_of_its_own():
    """The command was in a fenced block, whose two fence lines the round's new sentences needed. It is
    an inline span on a line of its own now: the same words, and `routemark skills check` reads it."""
    line = "`routemark merge --run <run id> --verdict pass --harness <yours> --model <yours> --tree <tree>`"
    assert line in LOOP.read_text().splitlines()
    read, faults = skills._command_faults(line + "\n", LOOP, skills.the_command_line())
    assert read == 1 and not faults, faults
