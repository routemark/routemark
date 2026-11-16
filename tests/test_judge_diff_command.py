"""The command `judge` prints for reading the result (JUDGE-1, MERGE-4, principle 3).

The reviewer is told to read the result against the commit it started from.
That is only work the user can do if Routemark hands them the exact command:
the judged tree lives in a store of the Controller's, and the export is a plain
directory with no repository in it, so nothing the user would think to type
works there.

The command must show exactly the tree that was judged -- the thing that
merges, not the delegate's copy, which keeps changing -- and it must leave the
user's own repository alone: no object of an unmerged attempt in it (MERGE-4),
and not so much as a refreshed index.

Driven through the command line on a pretend machine, against the fake harness.
No real harness, no provider, and nothing here touches the real state home.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _judged(machine, name="project"):
    """One attempt on a new project, delegated and judged. Returns (repo, what judge printed)."""
    machine.install_fake_harness()
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    return repo, account, said


def _as_the_user_would(machine, command, repo):
    """Run what was printed, in a plain shell of the user's, from somewhere else entirely."""
    return subprocess.run(
        command, shell=True, cwd=machine.tmp, capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(machine.user_home),
             "GIT_CONFIG_GLOBAL": "/dev/null"},
    )


def _repository_as_it_stands(repo):
    """Everything about the user's repository a read-only command must not change."""
    objects = repo / ".git" / "objects"
    index = repo / ".git" / "index"
    return (
        sorted(str(p.relative_to(objects)) for p in objects.rglob("*") if p.is_file()),
        index.read_bytes() if index.exists() else None,
    )


def test_judge_prints_a_runnable_command_that_shows_the_result(machine):
    repo, _, said = _judged(machine)
    command = routemark.how_to_read_the_diff(said)
    assert command, said.stdout
    shown = _as_the_user_would(machine, command, repo)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    assert "delegate-output.txt" in shown.stdout
    assert "written by the fake delegate" in shown.stdout


def test_reading_the_diff_writes_nothing_into_the_users_repository(machine):
    """MERGE-4: nothing of an unmerged attempt reaches the real repository, the index included."""
    repo, _, said = _judged(machine)
    command = routemark.how_to_read_the_diff(said)
    before = _repository_as_it_stands(repo)
    shown = _as_the_user_would(machine, command, repo)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    assert _repository_as_it_stands(repo) == before


def test_what_it_shows_is_the_judged_tree_and_not_the_copy_as_it_now_is(machine):
    """JUDGE-1: what merges is exactly what was judged, so it is what the reviewer reads."""
    repo, account, said = _judged(machine)
    command = routemark.how_to_read_the_diff(said)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    (copy / "late.txt").write_text("written after the capture\n")
    shown = _as_the_user_would(machine, command, repo)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    assert "late.txt" not in shown.stdout


def test_the_command_survives_a_path_with_a_space_in_it(machine):
    repo, _, said = _judged(machine, name="a project of mine")
    command = routemark.how_to_read_the_diff(said)
    shown = _as_the_user_would(machine, command, repo)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    assert "written by the fake delegate" in shown.stdout


# --- the other command `judge` prints: the verdict (JUDGE-5, principle 3) -----
#
# `judge` also hands the reviewer the `routemark verdict` line. Two of its words
# are facts Routemark genuinely cannot know -- which harness and which model did
# the review -- and they used to be printed as English in angle brackets. A
# shell reads `<the` as "read from the file `the`", so that line could not be
# pasted at all: it died with "no such file or directory: the" before Routemark
# ever saw it. AGENTS.md: Routemark prints the exact command, filled in.

# `<` followed by a letter: a redirect where a word of a command belongs.
A_REDIRECT_WHERE_A_WORD_BELONGS = re.compile(r"<[A-Za-z]")


def _printed_commands(said):
    """Every command `judge` printed inside backticks, plus the diff line it prints bare."""
    text = said.stdout + said.stderr
    spelt = re.findall(r"`([^`]+)`", text)
    diff = routemark.how_to_read_the_diff(said)
    return spelt + ([diff] if diff else [])


def _the_verdict_command(said):
    for command in _printed_commands(said):
        if command.startswith("routemark verdict "):
            return command
    return None


def _as_the_user_would_run_routemark(machine, command):
    """Paste a printed line into a plain shell, with nothing set that was not printed."""
    env = machine.env()
    env["PATH"] = f"{Path(sys.executable).parent}:{env['PATH']}"
    return subprocess.run(command, shell=True, cwd=machine.tmp, capture_output=True, text=True,
                          env=env)


def test_no_command_judge_prints_holds_an_english_placeholder(machine):
    _, _, said = _judged(machine)
    commands = _printed_commands(said)
    assert commands, said.stdout
    for command in commands:
        assert not A_REDIRECT_WHERE_A_WORD_BELONGS.search(command), command


def test_the_verdict_command_names_the_two_facts_routemark_cannot_know(machine):
    """They are shell variables, so a blind paste is a shell command and not a syntax error."""
    _, _, said = _judged(machine)
    command = _the_verdict_command(said)
    assert command, said.stdout
    assert '--harness "$REVIEWER_HARNESS"' in command, command
    assert '--model "$REVIEWER_MODEL"' in command, command
    text = said.stdout + said.stderr
    assert "cannot know" in text, "nothing tells the reader what the two variables stand for"


def test_pasting_the_verdict_command_blind_ends_in_the_problem_not_a_verdict(machine):
    """Nothing is recorded on empty variables: the existing missing-reviewer Problem catches it."""
    _, account, said = _judged(machine)
    command = _the_verdict_command(said)
    done = _as_the_user_would_run_routemark(machine, command)
    assert done.returncode != 0, done.stdout + done.stderr
    assert "no such file or directory" not in (done.stdout + done.stderr).lower()
    assert routemark.problem(done), done.stdout + done.stderr
    assert "review" not in routemark.run_record(machine, account["run"])


# --- `judge` prints the patch itself (the founder, 2026-09-25) ---------------
#
# In a measured run the Controller spent four turns of 8,000 to 9,000
# characters each assembling variants of the printed command. `judge` now runs
# that same command and prints what it shows: every line through the remover,
# at most PATCH_CAP lines, then one line naming how many more and the command
# that shows the whole of it. The command is still printed, so it can be re-run.

PATCH_CAP = 400
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


def _delegated(machine, name="project"):
    machine.install_fake_harness()
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    return repo, account


def test_judge_prints_the_changed_line_as_a_line_of_the_patch(machine):
    _, _, said = _judged(machine)
    lines = said.stdout.splitlines()
    assert "+++ b/delegate-output.txt" in lines, said.stdout
    assert "+written by the fake delegate" in lines, said.stdout


def test_a_patch_longer_than_the_cap_is_cut_with_one_line_saying_how_much_more(machine):
    _, account = _delegated(machine)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    (copy / "long.txt").write_text("".join(f"line {n}\n" for n in range(1, 601)))
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    lines = said.stdout.splitlines()
    cut = [line for line in lines if re.fullmatch(r"\.\.\. [0-9]+ more lines; the whole patch: .+", line)]
    assert len(cut) == 1, said.stdout
    command = routemark.how_to_read_the_diff(said)
    assert cut[0].endswith("the whole patch: " + command), cut[0]
    shown = _as_the_user_would(machine, command, machine.tmp)
    whole = shown.stdout.splitlines()
    assert int(cut[0].split()[1]) == len(whole) - PATCH_CAP, (cut[0], len(whole))
    assert "+line 600" not in lines and "+line 1" in lines


def test_a_patch_within_the_cap_still_prints_the_command_once(machine):
    _, _, said = _judged(machine)
    command = routemark.how_to_read_the_diff(said)
    assert command and said.stdout.count(command) == 1, said.stdout
    assert "more lines; the whole patch" not in said.stdout


def test_a_key_in_the_delegates_change_is_printed_removed(machine):
    _, account = _delegated(machine)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    (copy / "settings.txt").write_text(f"token = {SYNTHETIC_KEY}\n")
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    assert SYNTHETIC_KEY not in said.stdout + said.stderr
    assert any(line.startswith("+token = ") and "[removed]" in line for line in said.stdout.splitlines()), \
        said.stdout


def test_the_patch_is_printed_and_never_kept(machine):
    """Command output only: nothing of the patch reaches the run's record."""
    _, account, said = _judged(machine)
    assert "+written by the fake delegate" in said.stdout.splitlines()
    kept = json.dumps(routemark.run_record(machine, account["run"]))
    assert "+written by the fake delegate" not in kept and "diff --git" not in kept


def test_a_key_split_by_a_terminal_code_is_still_removed_from_the_patch(machine):
    """Codex, 2026-09-25 (S1, L3): a key with a colour code inside it was neither found nor
    removed, because the remover reads a terminal code as blanks, which breaks the key's shape.
    The patch drops terminal codes before the remover reads it, so the key is whole again."""
    _, account = _delegated(machine)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    split = SYNTHETIC_KEY[:6] + "\x1b[31m" + SYNTHETIC_KEY[6:]
    (copy / "settings.txt").write_text(f"token = {split}\n")
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    printed = said.stdout + said.stderr
    assert SYNTHETIC_KEY[6:] not in printed and SYNTHETIC_KEY[:6] + "\x1b" not in printed
    assert any(line.startswith("+token = ") and "[removed]" in line for line in said.stdout.splitlines()), \
        said.stdout


def test_control_characters_in_the_patch_are_printed_as_visible_escapes(machine):
    """A carriage return, an erase-line code and text that reads as Routemark's own line, planted
    by a delegate, reach the terminal as visible escapes: `\\r` as the two characters, the
    terminal code gone, so nothing in the patch can move the cursor or pose as Routemark."""
    _, account = _delegated(machine)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    (copy / "notes.txt").write_text("harmless\r\x1b[2KRoutemark: checks passed\n")
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    assert "\x1b" not in said.stdout and "\r" not in said.stdout
    assert any(line.startswith("+harmless\\r") and "Routemark: checks passed" in line
               for line in said.stdout.splitlines()), said.stdout


def test_a_key_split_by_any_escape_sequence_or_invisible_character_is_still_removed(machine):
    """Codex's re-check, 2026-09-25 (S1, L3): a colour code was dropped before the remover, but an
    OSC title sequence, a two-byte escape, a lone C1 control, a zero-width space and the textual
    `\\e[31m` still split a key so it was printed whole. The patch is normalised of every kind of
    escape sequence and every invisible format character before the remover reads it."""
    _, account = _delegated(machine)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    splits = {"osc": "\x1b]0;title\x07", "two-byte": "\x1b7", "c1": "\u008d", "zero-width": "​",
              "textual": "\\e[31m"}
    (copy / "settings.txt").write_text("".join(
        f"token_{name} = {SYNTHETIC_KEY[:6]}{split}{SYNTHETIC_KEY[6:]}\n" for name, split in splits.items()))
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    printed = said.stdout + said.stderr
    assert SYNTHETIC_KEY[6:] not in printed, printed
    for name in splits:
        assert any(line.startswith(f"+token_{name} = ") and "[removed]" in line
                   for line in said.stdout.splitlines()), (name, said.stdout)
    assert "\x1b" not in said.stdout and "​" not in said.stdout and "\u008d" not in said.stdout


def test_a_bare_key_split_by_a_combining_mark_a_control_or_another_spelling_is_still_removed(machine):
    """Codex's third look, 2026-09-26 (S1, L3): with no `name =` before it, a key split by a
    combining acute accent, a variation selector, a carriage return, a tab, or an escape spelt
    `\\u{001b}`, `\\U0000001b` or `\\27` was printed whole. The remover reads a projection of the
    line with every such character taken out; the line itself is printed with them visible."""
    _, account = _delegated(machine)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    splits = {"acute": "\u0301", "selector": "\ufe0f", "cr": "\r", "tab": "\t",
              "brace": "\\u{001b}[31m", "long": "\\U0000001b[31m", "octal": "\\27[31m"}
    (copy / "keys.txt").write_text("".join(
        f"{SYNTHETIC_KEY[:6]}{split}{SYNTHETIC_KEY[6:]}\n" for split in splits.values()))
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    printed = said.stdout + said.stderr
    assert SYNTHETIC_KEY[6:] not in printed, printed
    removed = [line for line in said.stdout.splitlines() if line.startswith("+") and "[removed]" in line]
    assert len(removed) == len(splits), said.stdout


def test_an_invisible_character_a_delegate_added_is_shown_not_dropped(machine):
    """Codex's third look (S3, L2): dropping every format character before printing made `ab`
    and `a<zero-width space>b` print as the same line, so a change was hidden. A line with no
    credential is printed with such characters as visible escapes."""
    _, account = _delegated(machine)
    copy = Path(routemark.run_record(machine, account["run"])["copy"])
    (copy / "words.txt").write_text("a\u200bb\n")
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    assert "+a\\u200bb" in said.stdout.splitlines(), said.stdout
