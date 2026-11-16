"""The verdict on the merge command (the founder, 2026-09-25; JUDGE-4, JUDGE-5, MERGE-2).

`routemark merge --verdict pass` with the reviewer's facts records the review
first, exactly the record `routemark verdict` makes, and then merges by the
ordinary path, which reads that record as its gate. A failed review is never
recorded here, a review already on the tree is never overwritten, and a
verdict without its facts records nothing and merges nothing.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from routemark import cli, judge
from test_delegate import A_REVIEWING_HARNESS, A_REVIEWING_MODEL, go, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)


def kept(machine: Path, run_id: str) -> dict:
    return json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())


def branch_at(repo: Path, branch: str) -> str:
    return subprocess.run(["git", "rev-parse", branch], cwd=repo, capture_output=True, text=True,
                          check=True, env={"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null"}
                          ).stdout.strip()


def judged(ready):
    account, _ = go(ready)
    found = judge.capture(account["run"], say=lambda _: None)
    return account, found


def facts(found, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL):
    return ["--harness", harness, "--model", model, "--tree", found["tree"]]


def test_merge_with_a_verdict_records_the_same_review_verdict_would_and_merges(ready, capsys):
    machine, repo = ready
    first, found = judged(ready)
    assert cli.main(["merge", "--run", first["run"], "--verdict", "pass", *facts(found),
                     "--reviewer", "the Controller"]) == 0
    one = kept(machine, first["run"])
    assert "merge" in one, "the merge did not happen"
    assert branch_at(repo, first["target_branch"]) == one["merge"]["commit"]

    second, found = judged(ready)
    assert cli.main(["verdict", "--run", second["run"], "pass", *facts(found),
                     "--reviewer", "the Controller"]) == 0
    other = kept(machine, second["run"])["review"]
    assert set(one["review"]) == set(other)
    same = {key: value for key, value in one["review"].items() if key not in ("recorded", "tree")}
    assert same == {key: value for key, value in other.items() if key not in ("recorded", "tree")}
    assert one["review"]["tree"] == one["judgement"]["tree"]


def test_merge_with_a_verdict_carries_findings_to_accept(ready, capsys):
    machine, repo = ready
    account, found = judged(ready)
    assert cli.main(["merge", "--run", account["run"], "--verdict", "pass-with-findings", *facts(found),
                     "--finding", "the empty case is untested",
                     "--accept", "1:the empty case cannot happen here"]) == 0
    record = kept(machine, account["run"])
    assert record["review"]["findings"] == [{"text": "the empty case is untested", "blocking": False}]
    assert record["merge"]["accepted"][0]["reason"] == "the empty case cannot happen here"


@pytest.mark.parametrize("left_out", ["--harness", "--model", "--tree"])
def test_a_verdict_without_its_facts_records_nothing_and_merges_nothing(ready, capsys, left_out):
    machine, repo = ready
    account, found = judged(ready)
    given = facts(found)
    at = given.index(left_out)
    del given[at:at + 2]
    before = branch_at(repo, account["target_branch"])
    assert cli.main(["merge", "--run", account["run"], "--verdict", "pass", *given]) == 2
    said = capsys.readouterr().err
    assert left_out in said, said
    assert "routemark merge --run " + account["run"] + " --verdict pass" in said, said
    record = kept(machine, account["run"])
    assert "review" not in record and "merge" not in record
    assert branch_at(repo, account["target_branch"]) == before


def test_a_failed_verdict_is_not_recorded_on_a_merge(ready, capsys):
    machine, repo = ready
    account, found = judged(ready)
    before = branch_at(repo, account["target_branch"])
    assert cli.main(["merge", "--run", account["run"], "--verdict", "fail", *facts(found),
                     "--blocking", "it deletes the tests"]) == 2
    said = capsys.readouterr().err
    assert "routemark verdict --run " + account["run"] + " fail" in said, said
    record = kept(machine, account["run"])
    assert "review" not in record and "merge" not in record
    assert branch_at(repo, account["target_branch"]) == before


def test_a_review_already_on_the_tree_is_not_overwritten(ready, capsys):
    machine, repo = ready
    account, found = judged(ready)
    first = judge.record_verdict(account["run"], "pass", "the first reader", tree=found["tree"],
                                 harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL, say=lambda _: None)
    assert cli.main(["merge", "--run", account["run"], "--verdict", "pass", *facts(found, model="another-model"),
                     "--reviewer", "a second reader"]) == 0
    said = capsys.readouterr().out
    assert "already" in said and "nothing new" in said, said
    record = kept(machine, account["run"])
    assert record["review"] == first
    assert "merge" in record


def test_adversarial_is_not_a_merge_flag(ready, capsys):
    account, found = judged(ready)
    with pytest.raises(SystemExit):
        cli.main(["merge", "--run", account["run"], "--verdict", "pass", *facts(found), "--adversarial"])
    assert "review" not in kept(ready[0], account["run"])


def test_a_reviewers_fact_without_a_verdict_is_said_rather_than_dropped(ready, capsys):
    machine, repo = ready
    account, found = judged(ready)
    judge.record_verdict(account["run"], "pass", None, tree=found["tree"],
                         harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL, say=lambda _: None)
    assert cli.main(["merge", "--run", account["run"], "--finding", "an unrecorded finding"]) == 2
    assert "--verdict" in capsys.readouterr().err
    assert "merge" not in kept(machine, account["run"])


def test_a_fail_verdict_prints_the_two_next_commands_filled_in(ready, capsys):
    """W-8 (the second rehearsal): a fail verdict says what to run next, like every step's end."""
    machine, repo = ready
    account, found = judged(ready)
    capsys.readouterr()
    assert cli.main(["verdict", "--run", account["run"], "fail", *facts(found),
                     "--blocking", "it deletes the tests"]) == 0
    said = capsys.readouterr().out
    attribute = f'routemark attribute --run {account["run"]} "$WHOSE"'
    after = f"routemark delegate --project {repo} --after {account['run']}"
    assert attribute in said, said
    assert after in said, said
    assert said.index(attribute) < said.index(after), said
    assert said.index(f"Run {account['run']} on tree") < said.index(attribute), said


def test_a_fail_verdict_says_the_same_without_its_session_straight_after_the_carry_on(ready, capsys):
    """DELEG-8 and MEAS-9 (his A of 2026-10-13): the carry-on is followed by the same command with
    `--new-session`, beside the size the session stands at, where that size is known."""
    from test_meas_9_at_a_runs_end import without_its_session

    machine, repo = ready
    account, found = judged(ready)
    capsys.readouterr()
    assert cli.main(["verdict", "--run", account["run"], "fail", *facts(found),
                     "--blocking", "it deletes the tests"]) == 0
    said = capsys.readouterr().out
    after = f"routemark delegate --project {repo} --after {account['run']}"
    assert f"Then carry the run on with what the review found: `{after}`. {without_its_session(after)}" in said, said
    assert said.count("--new-session") == 1, said


def test_a_pass_verdict_prints_its_one_line_and_no_next_commands(ready, capsys):
    account, found = judged(ready)
    capsys.readouterr()
    assert cli.main(["verdict", "--run", account["run"], "pass", *facts(found)]) == 0
    said = capsys.readouterr().out
    assert said.startswith(f"Run {account['run']} on tree "), said
    assert said.count("\n") == 1, said
    assert "routemark attribute" not in said and "--after" not in said, said


def test_a_fail_verdict_under_json_or_adversarial_prints_no_next_commands(ready, capsys):
    account, found = judged(ready)
    capsys.readouterr()
    assert cli.main(["verdict", "--run", account["run"], "fail", *facts(found), "--json"]) == 0
    json.loads(capsys.readouterr().out)
    assert cli.main(["verdict", "--run", account["run"], "fail", *facts(found), "--adversarial"]) == 0
    said = capsys.readouterr().out
    assert "routemark attribute" not in said and "--after" not in said, said
