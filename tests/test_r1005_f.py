"""Track F of the round of 2026-10-05: the final pass, the cheap findings of the round's reviews.

1. MERGE-2 offered `--accept` for a finding that blocks, a command merge always refuses ("Finding 2
   blocks a merge, so it cannot be accepted at merge"). The stop, the console and the "merge again"
   line under the stop now number only the findings that do not block, and where every finding
   blocks they offer no accept line at all.
2. `routemark wait --run` on a run whose working copy went with a later attempt of its chain
   (`stop.copy_gone`) said "Its copy is at ..." for a copy that is not there and ended on `judge`,
   which only repeats the stop. It is told as `wait` tells a run that is over, with abandon offered.
3. The console's page said "no review yet" and "waits for a verdict" for such a run.
5. `runs._block`'s answer line says its blank with `progress.ANSWER_FILE_SAID`, the one sentence.
6. A typed answer or instruction that is a directory or a link can never be rewritten into a plain
   file: the retry names the blank (`"$ANSWER_FILE"`, `"$INSTRUCTION_FILE"`), not the typed path.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import cli, console, delegate, progress
from routemark.errors import Problem, Refusal
from test_console import by_run, land_something, on_the_repository, plant, review, rid  # noqa: F401
from test_delegate import ready  # noqa: F401  (fixture)
from test_discover import machine  # noqa: F401  (fixture)
from test_launcher import short  # noqa: F401  (fixture)
from test_merge import attempt, merged
from test_project import repo  # noqa: F401  (fixture)
from test_r1005_b import chain  # noqa: F401  (fixture)

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

OPERATORS = set("<>|();&")
RUN = "20261005T000000-f0f0f0"


def pastes(command: str) -> str:
    """The test of a printed command (`common.md`): it parses, and no shell operator stands outside quotes."""
    done = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
    assert done.returncode == 0, f"{command!r} does not parse: {done.stderr}"
    operators = [token for token in shlex.shlex(command, posix=True, punctuation_chars=True)
                 if token and set(token) <= OPERATORS]
    assert not operators, f"{command!r} holds {operators} outside quotes"
    return command


def commands_in(text: str) -> list[str]:
    """Every `routemark ...` command printed between backticks."""
    return re.findall(r"`(routemark [^`]*)`", " ".join(text.split()))


# --- 1. MERGE-2 offers to accept only a finding that does not block -----------------------------------

A_NIT_AND_A_BLOCKER = [{"text": "a wording nit", "blocking": False},
                       {"text": "the empty case crashes", "blocking": True}]
ONLY_A_BLOCKER = [{"text": "the empty case crashes", "blocking": True}]


def test_merge_2_numbers_only_the_findings_that_do_not_block(ready):
    account, _, _ = attempt(ready, verdict="pass-with-findings", findings=A_NIT_AND_A_BLOCKER)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    said = raised.value.next_action
    accept = [command for command in commands_in(said) if "--accept" in command]
    assert accept == [f'routemark merge --run {account["run"]} --accept 1:"$WHY_1"'], said
    pastes(accept[0])
    assert "$WHY_2" not in said, said


def test_merge_2_with_every_finding_blocking_offers_no_accept_line(ready):
    account, _, _ = attempt(ready, verdict="pass-with-findings", findings=ONLY_A_BLOCKER)
    with pytest.raises(Refusal) as raised:
        merged(account["run"])
    said = raised.value.next_action
    assert "--accept" not in said and "$WHY_1" not in said, said
    assert any("--waive-review" in command for command in commands_in(said)), said
    assert any(command.startswith("routemark verdict") for command in commands_in(said)), said


def _judged_on_the_command_line(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    return account["run"], found["tree"]


def test_the_merge_again_under_the_stop_offers_the_same_numbers_as_the_stop(tmp_path):
    machine = Machine(tmp_path)
    run, tree = _judged_on_the_command_line(machine)
    done, _ = routemark.verdict(machine, run, "pass-with-findings", tree=tree, findings=["a wording nit"],
                                blocking=["the empty case crashes"])
    assert done.returncode == 0, done.stdout + done.stderr
    done = routemark._run(machine, "merge", "--run", run)
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    again = [line.strip() for line in done.stderr.splitlines()
             if line.strip().startswith(f"routemark merge --run {run}")]
    assert again == [f'routemark merge --run {run} --accept 1:"$WHY_1"'], done.stderr
    pastes(again[0])
    assert "--accept 2" not in done.stderr and "$WHY_2" not in done.stderr, done.stderr


def test_the_merge_again_with_every_finding_blocking_carries_no_accept(tmp_path):
    machine = Machine(tmp_path)
    run, tree = _judged_on_the_command_line(machine)
    done, _ = routemark.verdict(machine, run, "pass-with-findings", tree=tree, blocking=["the empty case crashes"])
    assert done.returncode == 0, done.stdout + done.stderr
    done = routemark._run(machine, "merge", "--run", run)
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert "--accept" not in done.stderr, done.stderr


@pytest.mark.parametrize(("findings", "wanted"), [
    (A_NIT_AND_A_BLOCKER, ' --accept 1:"$WHY_1"'),
    (ONLY_A_BLOCKER, ""),
])
def test_the_consoles_merge_accepts_only_the_findings_that_do_not_block(machine, repo, findings, wanted):
    account = on_the_repository(repo, given_review=review("pass-with-findings", findings=findings))
    plant(rid(1), account)
    land_something(repo)
    told = console.attention()
    for where in ("branch_moved", "credential_findings"):
        command = by_run(told[where])[rid(1)]["command"]
        assert command == f"routemark merge --run {rid(1)}{wanted}", (where, command)
        pastes(command)


# --- 2. `wait` on a run whose working copy is gone ----------------------------------------------------


def test_wait_on_a_run_whose_copy_is_gone_says_so_and_offers_abandon(chain):
    """Abandon is offered, and since `0.1.0b25` so is carrying the judged result on, both in the one
    sentence `judge` says (`tests/test_b25_d.py`); the line no longer ends on abandon alone."""
    machine, run1, _ = chain
    gone = routemark._run(machine, "runs", "--json")
    (entry,) = json.loads(gone.stdout)["waiting_for_a_decision"]
    sentence = entry["fact"]
    before = routemark.run_record(machine, run1).get("judgement")
    done = routemark._run(machine, "wait", "--run", run1)
    lines = done.stdout.splitlines()
    assert sentence in lines, done.stdout + done.stderr
    assert lines[-1].endswith(f"`routemark abandon --run {run1}`."), done.stdout
    assert f"--after {run1}`" in lines[-1], done.stdout
    assert "routemark judge" not in done.stdout + done.stderr, done.stdout + done.stderr
    assert "Its copy is at" not in done.stdout, done.stdout
    assert routemark.run_record(machine, run1).get("judgement") == before, "nothing is judged"


def test_wait_json_on_a_run_whose_copy_is_gone_offers_abandon_as_next(chain):
    """As it always did. The printed words name two ways on since `0.1.0b25` (`tests/test_b25_d.py`);
    nothing agreed asked for the document to change, and a null `next` is what a run that merged or
    was abandoned has, where it means nothing more is needed (the reviews of b25)."""
    machine, run1, _ = chain
    before = routemark.run_record(machine, run1).get("judgement")
    done = routemark._run(machine, "wait", "--run", run1, "--json")
    told = json.loads(done.stdout)
    assert told["next"] == f"routemark abandon --run {run1}", told
    assert "judgement" not in told, "nothing is judged"
    assert routemark.run_record(machine, run1).get("judgement") == before


# --- 3. the console's page on a review entry whose copy is gone ---------------------------------------

GONE = ("Run r1's working copy is gone: run r2 carried it on in the same copy and was abandoned, and the "
        "copy was taken back with it.")


def test_the_console_page_says_the_copy_is_gone_and_never_that_a_review_is_waited_for():
    from test_console_page import node_view

    out = node_view("""
const a2 = JSON.parse(JSON.stringify(attention));
a2.asking = []; a2.credential_findings = []; a2.branch_moved = []; a2.skills = null;
a2.review = [{run: "r1", project: "/p", judged: "2026-09-24T19:20:00+00:00", tree: "3f",
              fact: %s,
              recorded: "2026-09-24T19:30:00+00:00", controller_command: null, waiver_command: null,
              abandon_command: "routemark abandon --run r1"}];
const docs = {runs, attention: a2, report, disk};
const item = at("#waiting", docs).page.items[0];
const detail = at("#waiting-review~r1", docs).page.detail;
emit({item, detail});
""" % json.dumps(GONE))
    item, detail = out["item"], out["detail"]
    shown = json.dumps(out)
    for wrong in ("no review yet", "waits for a verdict", "to waive", "to review"):
        assert wrong not in shown, (wrong, shown)
    assert "working copy is gone" in item["summary"], item
    assert "working copy is gone" in item["title"], item
    assert item["detail"] == GONE, item
    assert "abandon" in item["state"], item
    assert "working copy is gone" in detail["heading"], detail
    assert GONE in detail["facts"], detail
    assert [command["text"] for command in detail["commands"]] == ["routemark abandon --run r1"]


def test_the_console_page_still_says_no_review_yet_for_an_ordinary_entry():
    from test_console_page import node_view

    out = node_view("""
const a2 = JSON.parse(JSON.stringify(attention));
a2.asking = []; a2.credential_findings = []; a2.branch_moved = []; a2.skills = null;
a2.review = [{run: "r1", project: "/p", judged: "2026-09-24T19:20:00+00:00", tree: "3f",
              fact: "no review", recorded: null,
              controller_command: "routemark verdict --run r1", waiver_command: "routemark merge --run r1",
              abandon_command: "routemark abandon --run r1"}];
emit(at("#waiting", {runs, attention: a2, report, disk}).page.items[0]);
""")
    assert out["summary"] == "no review yet" and out["detail"] == "The judged tree waits for a verdict.", out


# --- 5. one wording for the answer file's blank: `test_r1005_b`'s own test of the line, made a paste test.


# --- 6. a typed file that can never be rewritten ------------------------------------------------------


def _not_plain(short: Path, kind: str) -> Path:
    if kind == "a directory":
        where = short / "an answer folder"
        where.mkdir()
        return where
    target = short / "real answer.txt"
    target.write_text("the first one\n")
    where = short / "a link to it.txt"
    where.symlink_to(target)
    return where


@pytest.mark.parametrize("kind", ["a directory", "a link"])
def test_an_answer_that_is_not_a_plain_file_names_the_blank_not_the_typed_path(short, capsys, kind):
    typed = _not_plain(short, kind)
    assert cli.main(["answer", "--run", RUN, "--question", "2", "--answer", str(typed)]) == 2
    said = capsys.readouterr().err
    (command,) = commands_in(said)
    assert command == f'routemark answer --run {RUN} --question 2 --answer "$ANSWER_FILE"', said
    pastes(command)
    assert progress.ANSWER_FILE_SAID in " ".join(said.split()), said


@pytest.mark.parametrize("kind", ["a directory", "a link"])
def test_an_instruction_that_is_not_a_plain_file_names_the_blank_not_the_typed_path(short, kind):
    typed = _not_plain(short, kind)
    earlier = {"run": RUN, "project": "/a project", "harness": "opencode", "session": "ses_1",
               "interrupted": {"at": "2026-10-05T01:00:00+00:00", "by": "SIGINT"}}
    with pytest.raises(Problem) as raised:
        delegate._the_reason_to_carry_on(RUN, earlier, delegate.read_instruction(typed))
    told = raised.value.next_action
    (command,) = commands_in(told)
    assert command == f"routemark delegate --project '/a project' --after {RUN} --instruction \"$INSTRUCTION_FILE\""
    pastes(command)
    assert "$INSTRUCTION_FILE stands for" in told, told
    assert str(typed) not in told, told


def test_a_missing_answer_file_still_names_the_typed_path(short, capsys):
    typed = short / "not yet written.txt"
    assert cli.main(["answer", "--run", RUN, "--question", "2", "--answer", str(typed)]) == 2
    (command,) = commands_in(capsys.readouterr().err)
    assert command == f"routemark answer --run {RUN} --question 2 --answer {shlex.quote(str(typed))}"
