"""Every command `merge` and the console print pastes (the founder's decision 2 of 2026-10-03, evening, A).

"One sweep to named blanks in capitals, as `merge` already prints
`"$REVIEWER_HARNESS"`; MERGE-2's words change with it." A placeholder in angle
brackets is a redirect to a shell: the line is a syntax error, or worse, it runs
and records the placeholder as the value (`--cleared-by "<your name>"` inside
double quotes is no redirect, and records `<your name>` as who cleared it). A
value only the user can choose is a shell variable in capitals inside DOUBLE
quotes; whatever Routemark knows is filled in.

The test of a printed command (the round's `common.md`): it parses
(`sh -n -c`), AND no word of it, split the way a shell splits it, is made only
of shell operators. `sh -n` alone is not enough: `--harness <name> --x y`
parses, as two redirects.
"""

from __future__ import annotations

import os
import pty
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import console, credentials, judge, merge as merge_module
from routemark.errors import Problem, Refusal
from test_console import (TWO_HITS, TWO_REVIEW_FINDINGS, by_run, caught_up, land_something,  # noqa: F401
                          on_the_repository, plant, review, rid)
from test_delegate import A_REVIEWING_HARNESS, A_REVIEWING_MODEL, go, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixture)
from test_merge import SYNTHETIC_KEY, attempt, kept, merged, with_a_credential
from test_project import repo  # noqa: F401  (fixture)

OPERATORS = set("<>|();&")
A_REDIRECT_WHERE_A_WORD_BELONGS = re.compile(r"<[A-Za-z]")


def assert_it_pastes(command: str) -> None:
    parsed = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
    assert parsed.returncode == 0, f"does not parse: {command}\n{parsed.stderr}"
    words = list(shlex.shlex(command, posix=True, punctuation_chars=True))
    operators = [word for word in words if word and set(word) <= OPERATORS]
    assert not operators, f"a shell operator outside quotes {operators}: {command}"


def commands_in(text: str) -> list[str]:
    """Every `routemark ...` command a stop's words put in backticks."""
    return [found for found in re.findall(r"`([^`]+)`", text) if found.startswith("routemark ")]


def pasted(command: str, **blanks: str) -> subprocess.CompletedProcess:
    """The printed line pasted into a plain shell at a terminal, with the user's values in the blanks.

    A real `sh`, so the double-quoted variables are expanded the way a user's
    shell expands them; standard input a terminal, because these merges are the
    user's own, in person (AUTO-4). `routemark` is the interpreter's own, and
    PYTHONPATH carries the source under test (AGENTS.md: absolute).
    """
    env = dict(os.environ)
    env["PATH"] = f"{Path(sys.executable).parent}:{env['PATH']}"
    env.update(blanks)
    ours, theirs = pty.openpty()
    try:
        return subprocess.run(["sh", "-c", command], env=env, stdin=theirs, capture_output=True,
                              text=True, timeout=120)
    finally:
        os.close(theirs)
        os.close(ours)


# --- MERGE-2: a passed review, accepted findings, or the user's waiver ---------


def test_merge_2_with_nobody_reviewing_prints_three_commands_that_paste(ready):
    account, found, _ = attempt(ready, verdict=None)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    said = raised.value.next_action
    commands = commands_in(said)
    assert len(commands) == 3, said
    for command in commands:
        assert_it_pastes(command)
    verdict, accept, waive = commands
    assert verdict == (f'routemark verdict --run {account["run"]} "$VERDICT" --harness "$REVIEWER_HARNESS" '
                       f'--model "$REVIEWER_MODEL" --tree {found["tree"]}')
    assert accept == f'routemark merge --run {account["run"]} --accept 1:"$WHY_1"'
    assert waive == (f'routemark merge --run {account["run"]} --waive-review --waived-by "$YOUR_NAME" '
                     '--reason "$WHY"')
    assert "$VERDICT is pass, pass-with-findings or fail" in said, said
    assert "$YOUR_NAME" in said.split("`")[-1] and "$WHY stands for" in said, said
    assert not A_REDIRECT_WHERE_A_WORD_BELONGS.search(said), said
    assert credentials.redact(said) == said, "the remover every printed line goes through changes the line"


def test_merge_2_fills_in_the_number_of_every_finding_nobody_accepted(ready):
    findings = [{"text": "no test for the empty case", "blocking": False},
                {"text": "the error message is misleading", "blocking": False}]
    account, _, _ = attempt(ready, verdict="pass-with-findings", findings=findings)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    said = raised.value.next_action
    accept = [command for command in commands_in(said) if "--accept" in command]
    assert accept == [f'routemark merge --run {account["run"]} --accept 1:"$WHY_1" --accept 2:"$WHY_2"'], said
    assert_it_pastes(accept[0])
    assert "$WHY_1 and $WHY_2" in said, said


def test_merge_2_with_one_finding_accepted_asks_for_both_again_in_the_one_command(ready):
    """An acceptance is this call's argument and nothing keeps it: the merge again names both."""
    findings = [{"text": "no test for the empty case", "blocking": False},
                {"text": "the error message is misleading", "blocking": False}]
    account, _, _ = attempt(ready, verdict="pass-with-findings", findings=findings)
    with pytest.raises(Refusal) as raised:
        merged(account["run"], accept=[(1, "read it, it is fine")])
    said = raised.value.next_action
    assert f'routemark merge --run {account["run"]} --accept 1:"$WHY_1" --accept 2:"$WHY_2"' in said, said
    assert "go in again" in said, said


def test_merge_2_s_waiver_pasted_with_the_blanks_filled_records_the_users_own_words(ready):
    machine, _ = ready
    account, _, _ = attempt(ready, verdict=None)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    (waive,) = [command for command in commands_in(raised.value.next_action) if "--waive-review" in command]
    done = pasted(waive, YOUR_NAME="Sam Example", WHY="I read the patch myself")
    assert done.returncode == 0, done.stdout + done.stderr
    waiver = kept(machine, account["run"])["merge"]["waiver"]
    assert (waiver["by"], waiver["reason"]) == ("Sam Example", "I read the patch myself")


# --- SAFE-4: the user's own clearing of a credential finding -------------------


def test_safe_4_prints_a_clearing_command_that_pastes_with_every_number_filled_in(ready):
    account, found, _ = with_a_credential(ready)  # two findings
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    assert raised.value.requirement == "SAFE-4"
    said = raised.value.next_action
    (command,) = [command for command in commands_in(said) if "--clear-credential" in command]
    assert command == (f'routemark merge --run {account["run"]} '
                       '--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
                       '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2" '
                       f'--cleared-by "$YOUR_NAME" --tree {found["tree"]}')
    assert_it_pastes(command)
    assert not A_REDIRECT_WHERE_A_WORD_BELONGS.search(said), said
    assert credentials.redact(said) == said, "the remover every printed line goes through changes the line"


def test_safe_4_s_clearing_pasted_with_the_blanks_filled_records_the_users_own_words(ready):
    machine, _ = ready
    account, _, _ = with_a_credential(ready)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    (command,) = [command for command in commands_in(raised.value.next_action) if "--clear-credential" in command]
    done = pasted(command, YOUR_NAME="Sam Example", WHY_NOT_A_CREDENTIAL_1="a test fixture, not a key",
                  WHY_NOT_A_CREDENTIAL_2="the same fixture's name")
    assert done.returncode == 0, done.stdout + done.stderr
    cleared = kept(machine, account["run"])["merge"]["cleared"]
    assert [(one["number"], one["why"], one["by"]) for one in cleared] == [
        (1, "a test fixture, not a key", "Sam Example"), (2, "the same fixture's name", "Sam Example")]


# The four ways a clearing is asked for wrongly (`merge._the_clearings`): each says which flag to add.
_HALF_A_CLEARING = (
    ({"cleared": [(1, "a fixture")], "cleared_by": None, "tree": "ab" * 20}, '--cleared-by "$YOUR_NAME"'),
    ({"cleared": [], "cleared_by": "Sam", "tree": None}, '--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1"'),
    ({"cleared": [(1, "a fixture")], "cleared_by": "Sam", "tree": None}, '--tree "$JUDGED_TREE"'),
    ({"cleared": [], "cleared_by": None, "tree": "ab" * 20}, '--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1"'),
)


@pytest.mark.parametrize(("given", "flag"), _HALF_A_CLEARING)
def test_half_a_clearing_says_the_flag_to_add_in_a_form_that_pastes(machine, given, flag):
    with pytest.raises(Problem) as raised:
        merge_module.merge(rid(1), say=lambda _: None, at_a_terminal=True, **given)
    said = raised.value.next_action
    assert flag in said, said
    assert not A_REDIRECT_WHERE_A_WORD_BELONGS.search(said), said
    assert_it_pastes(f"routemark merge --run {rid(1)} {flag}")


# --- the console's two builders: the clearing and the accepted findings --------


def test_the_consoles_clearing_command_pastes(machine, repo):
    account = on_the_repository(repo, given_review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS))
    account["judgement"]["credential_scan"] = TWO_HITS
    plant(rid(1), account)
    command = by_run(console.attention()["credential_findings"])[rid(1)]["command"]
    assert command == (f'routemark merge --run {rid(1)} --accept 1:"$WHY_1" --accept 2:"$WHY_2" '
                       '--clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
                       '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2" '
                       f'--cleared-by "$YOUR_NAME" --tree {account["judgement"]["tree"]}')
    assert_it_pastes(command)
    assert credentials.redact(command) == command


@pytest.mark.parametrize("where", ["branch_moved", "credential_findings"])
def test_the_consoles_plain_merge_with_findings_to_accept_pastes(machine, repo, where):
    account = on_the_repository(repo, given_review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS))
    plant(rid(1), account)
    land_something(repo)
    command = by_run(console.attention()[where])[rid(1)]["command"]
    assert command == f'routemark merge --run {rid(1)} --accept 1:"$WHY_1" --accept 2:"$WHY_2"'
    assert_it_pastes(command)


def test_the_consoles_clearing_pasted_with_the_blanks_filled_merges(ready):
    """A real delegation with a credential in it, reviewed pass-with-findings: the console's line, pasted."""
    machine, _ = ready
    account, _ = go(ready)
    (Path(account["copy"]) / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    found = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass-with-findings", "controller: a-reviewer",
                         [{"text": "the error message could be clearer", "blocking": False}],
                         tree=found["tree"], say=lambda _: None,
                         harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    command = by_run(console.attention()["credential_findings"])[account["run"]]["command"]
    done = pasted(command, YOUR_NAME="Sam Example", WHY_1="a wording nit",
                  WHY_NOT_A_CREDENTIAL_1="a test fixture, not a key",
                  WHY_NOT_A_CREDENTIAL_2="the same fixture's name")
    assert done.returncode == 0, done.stdout + done.stderr
    record = kept(machine, account["run"])["merge"]
    assert [one["reason"] for one in record["accepted"]] == ["a wording nit"]
    assert [one["why"] for one in record["cleared"]] == ["a test fixture, not a key", "the same fixture's name"]
    assert {one["by"] for one in record["cleared"]} == {"Sam Example"}
