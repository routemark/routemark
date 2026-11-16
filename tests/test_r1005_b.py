"""Track B of the round of 2026-10-05: an abandoned later attempt's first attempt, and `runs.py`'s printed commands.

1. The founder's decision 3 of 2026-10-03, evening, B. Attempt 1 is judged and its review says fail;
   `delegate --after` carries it on in the same private copy as attempt 2; attempt 2 is abandoned and
   the chain's copy is taken back with it. Attempt 1 then stands for its chain again (the rule working
   as written: `progress._holds_the_chain`, `judge.gave_its_work_back`), with no copy to be judged
   from. His answer: "the first attempt stays listed, its line says its working copy is gone, and only
   the abandon line is offered." The fact is read in one place, `stop.copy_gone`, beside
   `stop.over_already` and in its shape: one sentence, no command.

2. His decision 2, A: every printed command pastes. `runs` printed the verdict line with
   `<pass|pass-with-findings|fail>` and the reviewer's harness and model in angle brackets (a shell reads
   them as redirects), and the waiver line with `--waived-by '<your name>' --reason '<why>'`, which RUNS
   when pasted and records the placeholders as the name and the reason. They are named blanks now, in
   capitals inside double quotes, with the sentence beside the command saying what each one stands for.

Driven through the command line on a pretend machine whose project path has a space, against the fake
harness, the chain made the way the coordinator's rig makes it.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import cli, progress, runs, stop

from test_console import TREE, judged, plant, review, rid  # noqa: F401  (helpers)
from test_discover import machine  # noqa: F401  (fixture)

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

OPERATORS = set("<>|();&")


def pastes(command: str) -> None:
    """The test of a printed command (`common.md`): it parses, and no shell operator stands outside quotes."""
    parsed = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
    assert parsed.returncode == 0, (command, parsed.stderr)
    tokens = list(shlex.shlex(command, posix=True, punctuation_chars=True))
    operators = [token for token in tokens if token and set(token) <= OPERATORS]
    assert operators == [], (command, operators)


# --- 1. the first attempt of a chain whose later attempt was abandoned -----------------------------


def _gone(machine, run_id, account=None):
    """`stop.copy_gone` read on the pretend machine's own state home, as the commands read it."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ROUTEMARK_HOME", str(machine.state))
        return stop.copy_gone(run_id, account if account is not None else routemark.run_record(machine, run_id))


@pytest.fixture
def chain(tmp_path):
    """Attempt 1 judged and failed, attempt 2 carried it on in the same copy and was abandoned."""
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name="my project")
    assert routemark.add_project(machine, repo).returncode == 0
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    run1 = first["run"]
    done, found = routemark.judge(machine, run1)
    assert done.returncode == 0, done.stdout + done.stderr
    done, _ = routemark.verdict(machine, run1, "fail", tree=found["tree"], blocking=["wrong"])
    assert done.returncode == 0, done.stdout + done.stderr
    done, second = routemark.delegate(machine, repo, after=run1)
    assert done.returncode == 0, done.stdout + done.stderr
    run2 = second["run"]
    assert routemark.run_record(machine, run1).get("resumed_as") == run2, "carried on in the same copy"
    assert routemark.abandon(machine, run2).returncode == 0
    return machine, run1, run2


def test_runs_keeps_the_first_attempt_listed_says_its_copy_is_gone_and_offers_only_abandon(chain):
    machine, run1, _ = chain
    gone = _gone(machine, run1)
    assert gone is not None and "working copy is gone" in gone and "routemark " not in gone, gone
    said = routemark._run(machine, "runs")
    assert said.returncode == 0, said.stdout + said.stderr
    text = said.stdout
    assert f"Run {run1}, judged at" in text, text
    block = text.split(f"Run {run1}, judged at")[1]
    assert gone in block, text
    assert f"To abandon it (the Controller's): routemark abandon --run {run1}" in block, text
    assert "routemark verdict" not in block and "--waive-review" not in block, text
    assert "Its review said fail" not in block, text

    done, document = routemark.runs(machine)
    (entry,) = document["waiting_for_a_decision"]
    assert set(entry) == {"run", "project", "judged", "tree", "fact", "recorded", "controller_command",
                          "waiver_command", "abandon_command",
                          "budget_command", "attribute_command", "held",
                          "clearing_command",
                          # OBS-9 (the founder's answers of 2026-10-16): what its Controller was told
                          # through the wake, once the run is over; null with no wake record.
                          "controller_told",
                          # ROU-199 (the founder's yes, 2026-10-24): a fail entry's carry-on and what
                          # merged since; null on every other entry, this one's included.
                          "after_command", "merged_since", "merged_since_more"}, "no key added and none removed"
    assert entry["run"] == run1 and entry["fact"] == gone
    assert entry["controller_command"] is None and entry["waiver_command"] is None
    assert entry["abandon_command"] == f"routemark abandon --run {run1}"


def test_judge_on_the_first_attempt_says_the_same_sentence_and_no_errno(chain):
    machine, run1, _ = chain
    gone = _gone(machine, run1)
    done = routemark.judge_said(machine, run1)
    assert routemark.problem(done), done.stdout + done.stderr
    assert gone in done.stderr, done.stderr
    assert "Errno" not in done.stderr and "could not be read" not in done.stderr, done.stderr
    assert f"`routemark abandon --run {run1}`" in done.stderr, done.stderr
    assert "routemark judge" not in done.stderr and "routemark verdict" not in done.stderr, done.stderr


def test_wait_on_the_first_attempt_says_the_same_sentence_and_both_ways_on(chain):
    """`wait` reads `stop.copy_gone` itself, as it reads `stop.over_already`: nothing judged (track F).

    Since `0.1.0b25` this run, which was judged, has two ways on (`tests/test_b25_d.py`): `wait` says
    `judge`'s own second sentence, which carries both commands, and no bare command after it.
    """
    machine, run1, _ = chain
    gone = _gone(machine, run1)
    done = routemark._run(machine, "wait", "--run", run1)
    first, second = done.stdout.splitlines()
    assert first == gone, done.stdout + done.stderr
    assert second.startswith("It cannot be judged again without that copy. There are two ways on."), second
    assert f"--after {run1}`" in second and second.endswith(f"`routemark abandon --run {run1}`."), second
    assert "Errno" not in done.stdout + done.stderr, done.stdout + done.stderr


def test_abandoning_the_first_attempt_works_and_takes_it_off_the_list(chain):
    machine, run1, _ = chain
    done = routemark.abandon(machine, run1)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "abandoned" in routemark.run_record(machine, run1)
    done, document = routemark.runs(machine)
    assert document["waiting_for_a_decision"] == [] and document["runs"] == []
    said = routemark._run(machine, "runs")
    assert run1 not in said.stdout, said.stdout


def test_the_fact_is_read_from_the_records_by_the_one_rule_and_is_none_otherwise(chain):
    machine, run1, run2 = chain
    record = routemark.run_record(machine, run1)
    assert _gone(machine, run1) == (f"Run {run1}'s working copy is gone: run {run2} carried it on in the "
                                    "same copy and was abandoned, and the copy was taken back with it.")
    assert _gone(machine, run2) is None, "the abandoned one is over"
    assert _gone(machine, run1, {k: v for k, v in record.items() if k != "resumed_as"}) is None
    assert _gone(machine, run1, {**record, "resumed_as": "not a run id"}) is None
    assert _gone(machine, run1, {**record, "resumed_as": 7}) is None
    # Merged or abandoned is `over_already`'s, and stays its alone.
    assert _gone(machine, run1, {**record, "abandoned": {"at": "2026-10-05T00:00:00+00:00"}}) is None


def test_a_later_attempt_still_working_in_the_copy_is_not_the_fact(tmp_path):
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo(name="my project")
    assert routemark.add_project(machine, repo).returncode == 0
    done, first = routemark.delegate(machine, repo)
    run1 = first["run"]
    done, found = routemark.judge(machine, run1)
    routemark.verdict(machine, run1, "fail", tree=found["tree"], blocking=["wrong"])
    done, second = routemark.delegate(machine, repo, after=run1)
    assert done.returncode == 0, done.stdout + done.stderr
    assert _gone(machine, run1) is None


def test_the_console_page_offers_only_abandon_for_such_a_run():
    """The console's "Waiting on you" reads the same builder; a null command is one it leaves out."""
    from test_console_page import node_view

    out = node_view("""
const a2 = JSON.parse(JSON.stringify(attention));
a2.review = [{run: "r1", project: "/p", judged: "2026-09-24T19:20:00+00:00", tree: "3f",
              fact: "Run r1's working copy is gone: run r2 carried it on in the same copy and was abandoned, and the copy was taken back with it.",
              recorded: "2026-09-24T19:30:00+00:00", controller_command: null, waiver_command: null,
              abandon_command: "routemark abandon --run r1"}];
const v = mod.view({runs, attention: a2, report, disk}, null, NOW, {route: "#waiting-review~r1"});
emit([v.page.detail.commands]);
""")
    (commands,) = out
    assert [command["text"] for command in commands] == ["routemark abandon --run r1"]


# --- 2. `runs.py`'s printed commands paste -----------------------------------------------------------


def _waiting(capsys) -> tuple[str, dict]:
    assert cli.main(["runs"]) == 0
    text = capsys.readouterr().out
    assert cli.main(["runs", "--json"]) == 0
    (entry,) = json.loads(capsys.readouterr().out)["waiting_for_a_decision"]
    return text, entry


@pytest.mark.parametrize("given", [None, "fail"])
def test_the_review_and_the_waiver_commands_paste(machine, capsys, given):
    run_id = rid(1)
    plant(run_id, judged(**({"review": review(given)} if given else {})))
    text, entry = _waiting(capsys)
    for key in ("controller_command", "waiver_command", "abandon_command"):
        pastes(entry[key])
        assert entry[key] in text, text
    assert entry["controller_command"] == (
        f'routemark verdict --run {run_id} "$VERDICT" --harness "$REVIEWER_HARNESS" '
        f'--model "$REVIEWER_MODEL" --tree {TREE}')
    assert entry["waiver_command"] == (
        f'routemark merge --run {run_id} --waive-review --waived-by "$YOUR_NAME" --reason "$WHY"')


def test_the_words_beside_the_commands_say_what_each_blank_stands_for(machine, capsys):
    run_id = rid(1)
    plant(run_id, judged())
    text, _ = _waiting(capsys)
    block = text.split(f"Run {run_id}, judged at")[1]
    review_at, waiver_at = block.index("routemark verdict"), block.index("--waive-review")
    abandon_at = block.index("To abandon it")
    about_the_review = block[review_at:waiver_at]
    about_the_waiver = block[waiver_at:abandon_at]
    for name in ("$VERDICT", "pass, pass-with-findings or fail", "$REVIEWER_HARNESS", "$REVIEWER_MODEL"):
        assert about_the_review.count(name) >= (2 if name.startswith("$") else 1), (name, block)
    for name in ("$YOUR_NAME", "$WHY"):
        assert about_the_waiver.count(name) >= 2, (name, block)
    assert "in place of" in about_the_review and "in place of" in about_the_waiver, block


def test_the_answer_line_pastes_as_printed_and_says_its_blank_in_the_one_sentence():
    """`progress.answer_command`, the one spelling, and `progress.ANSWER_FILE_SAID`, the one sentence."""
    run = {"run": rid(1), "started": "2026-09-24T20:00:00+00:00", "project": "/p", "controller": "c",
           "direct": False, "harness": "opencode", "provider": "p", "model": "m", "alive": "alive",
           "since_last_said": 3, "after": None, "waiting": [2], "waiting_empty": []}
    (line,) = [line for line in runs._block(run) if "question 2" in line]
    printed = re.findall(r"`(routemark [^`]*)`", line)
    assert printed == [f"routemark progress --run {rid(1)}",
                       f'routemark answer --run {rid(1)} --question 2 --answer "$ANSWER_FILE"'], line
    for command in printed:
        pastes(command)
    assert line.endswith(progress.ANSWER_FILE_SAID), line
