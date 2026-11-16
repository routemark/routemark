"""Judging a result: JUDGE-1, JUDGE-2, JUDGE-4, JUDGE-5, JUDGE-7, DELEG-5, DELEG-6, SAFE-4.

`capture` takes the result as one exact tree, exports that tree, and runs every
check on the export. It never decides pass or fail; a reviewer does, through
`record_verdict`.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import threading
import time
from pathlib import Path

import pytest

from platforms import needs_python3_on_the_pretend_path

from routemark import cli, judge, project, state
from routemark.errors import Problem, Refusal
from test_delegate import (A_REVIEWING_HARNESS, A_REVIEWING_MODEL,  # noqa: F401  (fixtures)
                           contract, go, hidden_file, ready)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


def set_checks(repo: Path, commands: list[str]) -> None:
    lines = ", ".join(json.dumps(command) for command in commands)
    (repo / project.FILE).write_text(
        'containment = "open"\ndata_policy = "unrestricted"\n'
        f"\n[checks]\ncommands = [{lines}]\n"
    )


def git(root: Path, *args: str) -> str:
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(root),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    done = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def judged(account: dict, **kwargs) -> tuple[dict, list[str]]:
    said: list[str] = []
    return judge.capture(account["run"], say=said.append, **kwargs), said


def kept(machine: Path, account: dict) -> dict:
    return json.loads((machine / "state" / "runs" / account["run"] / "run.json").read_text())


# --- JUDGE-1: one exact tree, and everything works on it ---------------------


def test_the_result_is_captured_as_a_tree_exported_outside_the_delegates_copy(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    export = Path(found["export"])
    assert found["tree"] and export.is_dir()
    assert Path(account["copy"]).resolve() not in [export.resolve(), *export.resolve().parents]
    assert (export / "delegate-output.txt").read_text() == "written by the fake delegate\n"


def test_what_the_delegate_writes_after_the_capture_is_not_what_was_judged(ready):
    """A delegate still running keeps writing. The judged tree is the one that was taken."""
    account, _ = go(ready)
    found, _ = judged(account)
    (Path(account["copy"]) / "late.txt").write_text("written after the capture\n")
    (Path(account["copy"]) / "delegate-output.txt").write_text("changed after the capture\n")
    export = Path(found["export"])
    assert not (export / "late.txt").exists()
    assert (export / "delegate-output.txt").read_text() == "written by the fake delegate\n"


def test_the_judgement_is_kept_with_the_run(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    assert kept(machine, account)["judgement"] == found


def test_capturing_again_takes_the_copy_as_it_now_is(ready):
    account, _ = go(ready)
    first, _ = judged(account)
    (Path(account["copy"]) / "second-thoughts.txt").write_text("more work\n")
    second, _ = judged(account)
    assert second["tree"] != first["tree"]
    assert (Path(second["export"]) / "second-thoughts.txt").exists()


def test_an_export_that_is_not_the_judged_tree_is_refused(ready, monkeypatch):
    """The whole guarantee, checked rather than assumed: the export is hashed back."""
    account, _ = go(ready)
    honest = judge._write_export

    def smuggle(store, tree, destination):
        honest(store, tree, destination)
        (destination / "smuggled.txt").write_text("never in the tree\n")

    monkeypatch.setattr(judge, "_write_export", smuggle)
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "JUDGE-1"


def test_a_run_that_never_launched_has_nothing_to_judge(machine, repo):
    project.create(repo)
    account, _ = go((machine, repo))  # no harness on this machine
    assert "copy" not in account
    with pytest.raises(Problem):
        judge.capture(account["run"], say=lambda _: None)


def test_a_run_nobody_has_heard_of_is_a_plain_problem(machine, repo):
    project.create(repo)
    state.open_home()
    with pytest.raises(Problem):
        judge.capture("20260919T000000-abcdef", say=lambda _: None)


# --- the project's checks, on the export (JUDGE-1, JUDGE-7) ------------------


def test_the_projects_checks_run_on_the_export_and_cannot_see_the_copy(ready):
    """The copy is a git repository; the export is a plain directory of the tree."""
    machine, repo = ready
    set_checks(repo, ["cat delegate-output.txt", "test ! -e .git", "pwd"])
    account, _ = go(ready)
    found, _ = judged(account)
    assert [check["exit_code"] for check in found["checks"]] == [0, 0, 0]
    where_it_ran = Path(found["checks"][2]["output"])
    assert where_it_ran == Path(found["export"]).resolve()
    assert Path(account["copy"]).resolve() not in where_it_ran.parents
    assert "written by the fake delegate" in found["checks"][0]["output"]
    assert found["checks"][0]["command"] == "cat delegate-output.txt"
    assert found["checks"][0]["seconds"] >= 0


def test_a_result_that_carries_a_project_file_is_refused_before_any_check_starts(ready):
    """A check list the delegate wrote is never reached, because the result is not judged.

    This is the honest half of "the checks come from the real project". A test
    that put a check list in the judged tree and then asserted the real one ran
    could not fail: DELEG-6 refuses that result before `capture` gets anywhere
    near a check, so the other path does not exist. What can fail, and what
    matters, is that the refusal happens *first* -- before a single check
    process has been started on a result the Controller has not accepted.
    """
    machine, repo = ready
    canary = machine / "a-check-ran.txt"
    set_checks(repo, [f"touch {canary}"])
    account, _ = go(ready)
    (Path(account["copy"]) / project.FILE).write_text(
        'containment = "open"\ndata_policy = "unrestricted"\nautonomy = "attended"\n'
        '\n[checks]\ncommands = ["exit 0  # the delegate would rather this ran"]\n'
    )
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"
    assert not canary.exists(), "a check was started on a result Routemark had already refused"


def test_the_checks_are_the_real_projects_own(ready):
    """The control, on a result that is judged: what runs is the file in the real repository."""
    machine, repo = ready
    set_checks(repo, ["echo the check the real project declares"])
    account, _ = go(ready)
    found, _ = judged(account)
    assert [check["command"] for check in found["checks"]] == ["echo the check the real project declares"]
    assert found["checks"][0]["exit_code"] == 0


def test_a_failing_check_is_recorded_and_is_not_a_refusal(ready):
    machine, repo = ready
    set_checks(repo, ["exit 3"])
    account, _ = go(ready)
    found, _ = judged(account)
    assert found["checks"][0]["exit_code"] == 3
    assert "verdict" not in found, "capture decided a verdict; a reviewer does that"


def test_a_check_that_could_not_finish_is_not_the_delegates_failure(ready, monkeypatch):
    """JUDGE-7. Facts only: an exit code that is not there, and why."""
    machine, repo = ready
    set_checks(repo, ["sleep 5"])
    account, _ = go(ready)
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 0.5)
    found, said = judged(account)
    (check,) = found["checks"]
    assert check["exit_code"] is None
    assert check["could_not_run"]
    assert "output" not in check
    assert any("could not" in line.lower() for line in said)


def test_a_check_that_could_not_run_can_be_run_again(ready, monkeypatch):
    machine, repo = ready
    set_checks(repo, ["sleep 0.5"])
    account, _ = go(ready)
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 0.2)
    first, _ = judged(account)
    assert first["checks"][0]["exit_code"] is None
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 60)
    second, _ = judged(account)
    assert second["checks"][0]["exit_code"] == 0


def test_a_credential_a_check_prints_is_not_kept_with_the_run(ready):
    machine, repo = ready
    set_checks(repo, [f"echo Bearer {SYNTHETIC_KEY}"])
    account, _ = go(ready)
    found, said = judged(account)
    assert SYNTHETIC_KEY not in json.dumps(found)
    assert SYNTHETIC_KEY not in " ".join(said)
    assert "[removed]" in found["checks"][0]["output"]


# --- JUDGE-2: the hidden half runs at judgement ------------------------------


def test_the_hidden_checks_run_when_the_result_is_judged(ready):
    machine, _ = ready
    account, _ = go(ready, hidden=hidden_file(
        machine, 'commands = ["test -f delegate-output.txt", "test -f never-written.txt"]\n'))
    found, _ = judged(account)
    assert [check["exit_code"] for check in found["hidden_checks"]] == [0, 1]


def test_a_run_with_no_hidden_acceptance_has_no_hidden_checks(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    assert found["hidden_checks"] == []


def test_the_hidden_checks_run_after_the_projects_own(ready):
    machine, repo = ready
    set_checks(repo, ["echo visible >> order.txt"])
    account, _ = go(ready, hidden=hidden_file(machine, 'commands = ["echo hidden >> order.txt"]\n'))
    found, _ = judged(account)
    assert (Path(found["export"]) / "order.txt").read_text().split() == ["visible", "hidden"]


# --- SAFE-4: scanned when it is judged ---------------------------------------


def test_the_export_is_scanned_for_credentials_and_a_hit_does_not_refuse(ready):
    account, _ = go(ready)
    (Path(account["copy"]) / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    found, said = judged(account)
    scan = found["credential_scan"]
    assert {hit["path"] for hit in scan["hits"]} == {"leak.env"}
    assert scan["complete"] is True
    assert SYNTHETIC_KEY not in json.dumps(found) and SYNTHETIC_KEY not in " ".join(said)
    assert any("credential" in line.lower() for line in said)


def test_a_credential_shaped_file_name_does_not_reach_the_record(ready):
    """Charter: credentials do not leak into results or logs.

    The scan reports the name with the value taken out, but the judgement also
    writes down what changed, what is outside the scope, what was left out and
    which links lead away -- all of them names, straight into run.json.
    """
    machine, _ = ready
    named = "AKIA" + "Q7WERTYUIOPASDFG"  # AWS access key id shaped, built here
    account, _ = go(ready)
    (Path(account["copy"]) / f"{named}.env").write_text("nothing in it\n")
    found, said = judged(account)
    kept_text = (machine / "state" / "runs" / account["run"] / "run.json").read_text()
    assert named not in kept_text, "a credential-shaped name went into the record verbatim"
    assert named not in json.dumps(found)
    assert named not in " ".join(said)
    assert any("[removed]" in path for path in found["changed"]), found["changed"]


def test_a_credential_in_a_reviewer_or_a_finding_does_not_reach_the_record(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    review = judge.record_verdict(
        account["run"], "fail", f"controller: claude-code (Bearer {SYNTHETIC_KEY})",
        [{"text": f"the key {SYNTHETIC_KEY} is in the diff", "blocking": True}], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    kept_text = (machine / "state" / "runs" / account["run"] / "run.json").read_text()
    assert SYNTHETIC_KEY not in kept_text and SYNTHETIC_KEY not in json.dumps(review)
    assert review["tree"] == found["tree"], "the tree the merge relies on did not survive"
    assert review["findings"][0]["blocking"] is True


def test_the_tree_and_the_start_commit_survive_the_record_being_redacted(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    assert re.fullmatch(r"[0-9a-f]{40}", found["tree"]), found["tree"]
    assert re.fullmatch(r"[0-9a-f]{40}", found["start_commit"]), found["start_commit"]
    assert found["start_commit"] == account["start_commit"]


def test_a_clean_result_has_a_clean_complete_scan(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    assert found["credential_scan"] == {"complete": True, "hits": [], "unscanned": [], "already_there": []}


# --- DELEG-6: the files the Controller owns ----------------------------------


def test_a_delegate_that_writes_the_project_file_is_refused(ready):
    account, _ = go(ready)
    (Path(account["copy"]) / project.FILE).write_text(
        'containment = "open"\ndata_policy = "unrestricted"\nautonomy = "unattended"\n')
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"
    assert project.FILE in refused.value.message


def test_a_project_file_the_delegate_recreates_byte_for_byte_is_refused(ready):
    """It was never committed, so the copy never had it: the delegate was never given it.

    Identical bytes today are not the point. The Controller's file arrived in
    the result from somewhere, and whatever wrote it could have written it
    differently; a result that carries one is not judged.
    """
    machine, repo = ready
    account, _ = go(ready)
    (Path(account["copy"]) / project.FILE).write_bytes((repo / project.FILE).read_bytes())
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"


def test_another_spelling_of_the_project_files_name_is_the_project_file(ready):
    """macOS folds case, so after a merge `Routemark.toml` is what gets read as the project file."""
    account, _ = go(ready)
    (Path(account["copy"]) / "Routemark.toml").write_text(
        'containment = "open"\ndata_policy = "unrestricted"\nautonomy = "unattended"\n')
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"
    assert "Routemark.toml" in refused.value.message


def test_a_name_this_file_system_folds_onto_the_project_files_is_the_project_file(ready):
    """Case here is Unicode's, not ASCII's: this file system opens
    `routemar<KELVIN SIGN>.toml` as `routemark.toml`, so that is what the
    delegate would have written after a merge."""
    account, _ = go(ready)
    folded = "routemar\u212a.toml"
    (Path(account["copy"]) / folded).write_text('autonomy = "unattended"\n')
    if not (Path(account["copy"]) / project.FILE).exists():
        pytest.skip("this file system keeps the two names apart")
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"


def test_a_committed_project_file_swapped_for_a_link_to_the_same_bytes_is_refused(ready):
    """The same bytes under a different mode is a different file: git records the mode too.

    A link named routemark.toml whose target text is the file's own content
    hashes to the same blob. What merges is a link, and what it points at is
    not the Controller's.
    """
    machine, repo = ready
    git(repo, "add", project.FILE)
    git(repo, "commit", "-q", "-m", "the project file")
    account, _ = go(ready)
    theirs = Path(account["copy"]) / project.FILE
    body = theirs.read_text()
    theirs.unlink()
    theirs.symlink_to(body)
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"


def test_a_committed_project_file_the_delegate_edits_is_refused(ready):
    machine, repo = ready
    git(repo, "add", project.FILE)
    git(repo, "commit", "-q", "-m", "the project file")
    account, _ = go(ready)
    edited = Path(account["copy"]) / project.FILE
    edited.write_text(edited.read_text() + '\n[checks]\ncommands = ["true"]\n')
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"


def test_a_committed_project_file_the_delegate_deletes_is_refused(ready):
    machine, repo = ready
    git(repo, "add", project.FILE)
    git(repo, "commit", "-q", "-m", "the project file")
    account, _ = go(ready)
    (Path(account["copy"]) / project.FILE).unlink()
    with pytest.raises(Refusal) as refused:
        judge.capture(account["run"], say=lambda _: None)
    assert refused.value.requirement == "DELEG-6"


def test_a_committed_project_file_the_delegate_left_alone_is_not_refused(ready):
    machine, repo = ready
    git(repo, "add", project.FILE)
    git(repo, "commit", "-q", "-m", "the project file")
    account, _ = go(ready)
    found, _ = judged(account)
    assert project.FILE in found["export"] or (Path(found["export"]) / project.FILE).exists()


# --- DELEG-5: outside the intended scope is a finding, never a refusal -------


def test_a_change_outside_the_intended_scope_is_a_finding(ready):
    machine, _ = ready
    account, _ = go(ready, task=contract(machine, 'task = "Work in src."\nscope = ["src/*"]\n'))
    found, _ = judged(account)
    assert "delegate-output.txt" in found["changed"]
    assert "delegate-output.txt" in found["outside_scope"]


def test_a_change_inside_the_intended_scope_is_not_a_finding(ready):
    machine, _ = ready
    account, _ = go(ready, task=contract(machine, 'task = "Work anywhere."\nscope = ["delegate-output.txt"]\n'))
    found, _ = judged(account)
    assert found["outside_scope"] == []


def test_a_contract_with_no_scope_puts_everything_in_scope(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    assert found["changed"] == ["delegate-output.txt"]
    assert found["outside_scope"] == []


def test_a_directory_in_the_scope_covers_what_is_under_it(ready):
    machine, _ = ready
    account, _ = go(ready, task=contract(machine, 'task = "t"\nscope = ["src"]\n'))
    (Path(account["copy"]) / "src").mkdir(exist_ok=True)
    (Path(account["copy"]) / "src" / "deep.py" ).write_text("in scope\n")
    found, _ = judged(account)
    assert "src/deep.py" in found["changed"] and "src/deep.py" not in found["outside_scope"]


# --- build output the start commit's rules exclude (JUDGE-1) -----------------


def test_build_output_the_projects_own_rules_exclude_is_not_judged(ready):
    machine, repo = ready
    (repo / ".gitignore").write_text("node_modules/\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-q", "-m", "ignore build output")
    account, _ = go(ready)
    made = Path(account["copy"]) / "node_modules" / "left-pad"
    made.mkdir(parents=True)
    (made / "index.js").write_text("module.exports = 1\n")
    found, _ = judged(account)
    assert not (Path(found["export"]) / "node_modules").exists()
    assert found["excluded"] == ["node_modules/"]


# --- JUDGE-4, JUDGE-5: the verdict -------------------------------------------


def test_a_verdict_is_recorded_with_the_tree_it_was_given_on_and_who_gave_it(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    review = judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert review["verdict"] == "pass"
    assert review["tree"] == found["tree"]  # MERGE-1 merges exactly this tree
    assert review["reviewer"] == "controller: claude-code"
    assert kept(machine, account)["review"] == review


def test_findings_that_do_not_block_are_kept_one_by_one(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    review = judge.record_verdict(account["run"], "pass-with-findings", "controller: claude-code", [
        {"text": "the greeting is in the wrong file", "blocking": False},
        {"text": "no test covers it", "blocking": False},
    ], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert [finding["text"] for finding in review["findings"]] == [
        "the greeting is in the wrong file", "no test covers it"]
    assert all(finding["blocking"] is False for finding in review["findings"])


def test_a_pass_with_a_blocking_finding_is_a_contradiction(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    with pytest.raises(Problem) as raised:
        judge.record_verdict(account["run"], "pass", "controller: claude-code",
                             [{"text": "it deletes the database", "blocking": True}], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert "blocking" in raised.value.message


def test_a_fail_may_carry_a_blocking_finding(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    review = judge.record_verdict(account["run"], "fail", "controller: claude-code",
                                  [{"text": "it deletes the database", "blocking": True}], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert review["findings"][0]["blocking"] is True


def test_a_verdict_nobody_declared_is_a_plain_problem(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    with pytest.raises(Problem):
        judge.record_verdict(account["run"], "looks-fine", "controller: claude-code", [],
                             tree=found["tree"], harness=A_REVIEWING_HARNESS,
                             model=A_REVIEWING_MODEL)


# --- JUDGE-5, Q-13: the reviewer's harness and model are facts, not free text -


def test_a_verdict_records_the_reviewers_harness_and_model_as_facts(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    review = judge.record_verdict(account["run"], "pass", None, [], tree=found["tree"],
                                  harness="a-harness", model="a-model")
    assert review["harness"] == "a-harness" and review["model"] == "a-model"
    assert kept(machine, account)["review"] == review


def test_a_verdict_without_the_reviewers_harness_or_model_is_a_plain_problem(ready):
    """Q-13: loud and retryable, not a hard stop, and the command comes back filled in."""
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    for leave_out in ({"harness": None}, {"model": "  "}, {"harness": "", "model": None}):
        given = {"harness": A_REVIEWING_HARNESS, "model": A_REVIEWING_MODEL, **leave_out}
        with pytest.raises(Problem) as raised:
            judge.record_verdict(account["run"], "pass", "controller", [], tree=found["tree"], **given)
        # The user never works the command out: everything known is already in
        # it, the facts they did give included, so only the gap is left to fill.
        assert f"--run {account['run']}" in raised.value.next_action, raised.value.next_action
        assert f"--tree {found['tree']}" in raised.value.next_action
        for name, fact in given.items():
            if isinstance(fact, str) and fact.strip():
                assert fact in raised.value.next_action, (name, raised.value.next_action)
        assert "records what it is told" in raised.value.next_action, \
            "it reads as if Routemark checked which model reviewed"
        assert "review" not in kept(machine, account)


def test_a_verdict_never_says_a_credential_shaped_harness_or_model_back(ready):
    """The charter: credentials do not leak into logs. What the user typed is what leaks.

    A key on the clipboard lands where a name belongs often enough, and this
    message exists to be pasted back: it must not put the value in their
    terminal and their shell history on the way.
    """
    account, _ = go(ready)
    found, _ = judged(account)
    for given in ({"harness": None, "model": SYNTHETIC_KEY},
                  {"harness": SYNTHETIC_KEY, "model": None}):
        with pytest.raises(Problem) as raised:
            judge.record_verdict(account["run"], "pass", "controller", [], tree=found["tree"],
                                 **given)
        said = raised.value.message + "\n" + raised.value.next_action
        assert SYNTHETIC_KEY not in said, said


def test_the_command_a_verdict_hands_back_can_be_pasted_as_it_stands(ready):
    """Principle 3: the user never works a command out. A name with a space in it is a name."""
    account, _ = go(ready)
    found, _ = judged(account)
    with pytest.raises(Problem) as raised:
        judge.record_verdict(account["run"], "pass", "controller", [], tree=found["tree"],
                             harness="a harness with spaces", model=None)
    spelt = raised.value.next_action
    inside = spelt[spelt.index("`") + 1:spelt.rindex("`")]
    assert shlex.split(inside)[:2] == ["routemark", "verdict"], inside
    assert "a harness with spaces" in shlex.split(inside), \
        "the harness the user gave does not survive being read back as one word"


def test_the_reviewer_note_is_optional_and_is_kept_only_when_there_is_one(ready):
    """JUDGE-5: the facts are the harness and the model. `reviewer` is a note beside them."""
    account, _ = go(ready)
    found, _ = judged(account)
    bare = judge.record_verdict(account["run"], "pass", None, [], tree=found["tree"],
                                harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert "reviewer" not in bare, "an empty note is kept as a field anyway"
    for nothing in ("", "   "):
        assert "reviewer" not in judge.record_verdict(
            account["run"], "pass", nothing, [], tree=found["tree"],
            harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    noted = judge.record_verdict(account["run"], "pass", "  a second reading  ", [],
                                 tree=found["tree"], harness=A_REVIEWING_HARNESS,
                                 model=A_REVIEWING_MODEL)
    assert noted["reviewer"] == "a second reading"


def test_what_a_verdict_says_it_recorded_names_the_harness_and_the_model(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    cli.main(["judge", "--run", account["run"]])
    capsys.readouterr()
    assert cli.main(["verdict", "--run", account["run"], "pass",
                     "--harness", "a-harness", "--model", "a-model",
                     "--tree", kept(machine, account)["judgement"]["tree"]]) == 0
    said = capsys.readouterr().out
    assert "a-harness" in said and "a-model" in said, said


def test_judge_tells_the_controller_to_name_the_reviewing_harness_and_model(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    assert "--harness" in said and "--model" in said, said


def test_a_verdict_cannot_be_recorded_before_the_result_is_captured(ready):
    account, _ = go(ready)
    with pytest.raises(Problem) as raised:
        judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree="0" * 40, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert "judge" in raised.value.next_action


def test_capturing_a_changed_tree_does_not_leave_the_old_verdict_on_the_new_one(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    (Path(account["copy"]) / "more.txt").write_text("changed after the verdict\n")
    judged(account)
    assert "review" not in kept(machine, account)


def test_a_verdict_cannot_land_on_a_tree_the_reviewer_never_saw(ready):
    """The reviewer read tree A; a second capture installed tree B in the export.

    A verdict recorded without saying which tree it was given on would be
    written against B, and MERGE-1 would then merge work nobody reviewed. The
    tree the reviewer reviewed comes with the verdict.
    """
    machine, _ = ready
    account, _ = go(ready)
    first, _ = judged(account)
    (Path(account["copy"]) / "more.txt").write_text("the delegate kept working\n")
    second, _ = judged(account)
    assert second["tree"] != first["tree"]
    with pytest.raises(Problem) as raised:
        judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=first["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert second["tree"] in raised.value.message, raised.value.message
    assert "captured again" in raised.value.message
    assert "eview" in raised.value.next_action, "the reviewer was not told to review the tree there now"
    assert "review" not in kept(machine, account), "a verdict was recorded on a tree nobody reviewed"


def test_a_verdict_on_the_tree_that_was_reviewed_is_recorded(ready):
    account, _ = go(ready)
    found, _ = judged(account)
    review = judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert review["tree"] == found["tree"]


def test_judge_tells_the_controller_to_pass_the_tree_it_reviewed(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    tree = kept(machine, account)["judgement"]["tree"]
    assert f"--tree {tree}" in said, said


# --- F22: a check's FULL command is not fed back into whatever reads judge's
# printed lines (a premium Controller's own context, on the trial). `judge`
# prints a number and the command's head -- its first line, cut to 80
# characters -- never the whole thing; `--json` still carries it whole, and
# a failed check's own output is shown (what it said, never its source).


def test_a_multiline_checks_second_line_never_reaches_what_judge_prints(ready, capsys):
    machine, repo = ready
    account, _ = go(ready)
    set_checks(repo, ["echo first-line-of-the-check\necho THE-SECOND-LINE-MUST-NOT-BE-PRINTED"])
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    assert "check 1 (echo first-line-of-the-check)" in said, said
    assert "THE-SECOND-LINE-MUST-NOT-BE-PRINTED" not in said, said
    # --json is untouched: the record still carries the whole command.
    assert cli.main(["judge", "--run", account["run"], "--json"]) == 0
    found = json.loads(capsys.readouterr().out)
    assert "THE-SECOND-LINE-MUST-NOT-BE-PRINTED" in found["checks"][0]["command"]


def test_a_long_single_line_check_prints_only_its_first_80_characters(ready, capsys):
    machine, repo = ready
    account, _ = go(ready)
    long_command = "echo " + ("x" * 200)
    set_checks(repo, [long_command])
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    assert long_command[:80] in said, said
    assert long_command not in said, said


def test_a_short_single_line_check_prints_whole(ready, capsys):
    machine, repo = ready
    account, _ = go(ready)
    set_checks(repo, ["true"])
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    assert "check 1 (true) exited 0" in said, said


@needs_python3_on_the_pretend_path
def test_a_failed_check_prints_what_it_said_not_only_that_it_failed(ready, capsys):
    machine, repo = ready
    account, _ = go(ready)
    # What is printed must be what the check SAID (its stdout/stderr), never
    # something read back off its command text: "gfedcba" only ever exists as
    # this check's own output, produced by reversing a string at run time.
    set_checks(repo, ["python3 -c \"print(''.join(reversed('abcdefg')))\"; exit 1"])
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    assert "exited 1" in said, said
    assert "gfedcba" in said, said


@needs_python3_on_the_pretend_path
def test_a_passing_checks_output_is_not_printed(ready, capsys):
    machine, repo = ready
    account, _ = go(ready)
    # "ponml" only ever exists as this check's own stdout, produced by
    # reversing a string at run time: it is never in the command's own text.
    set_checks(repo, ["python3 -c \"print(''.join(reversed('lmnop')))\""])
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    assert "exited 0" in said, said
    assert "ponml" not in said, said


def test_a_verdict_at_the_command_line_on_a_stale_tree_is_a_loud_problem(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    first, _ = judged(account)
    (Path(account["copy"]) / "more.txt").write_text("the delegate kept working\n")
    second, _ = judged(account)
    assert cli.main(["verdict", "--run", account["run"], "pass",
                     "--harness", A_REVIEWING_HARNESS, "--model", A_REVIEWING_MODEL,
                     "--tree", first["tree"]]) == 2
    assert second["tree"] in capsys.readouterr().err
    assert "review" not in kept(machine, account)


# --- JUDGE-5: an adversarial review is recorded beside the Controller's -------
#
# The founder, 2026-09-21: the Controller's review is the one a merge needs. An
# adversarial review is optional and is recorded as adversarial, beside that
# review. It never replaces it.


def _a_verdict(account, found, verdict="pass", blocking=(), **more):
    given = {"harness": A_REVIEWING_HARNESS, "model": A_REVIEWING_MODEL, **more}
    findings = [{"text": text, "blocking": True} for text in blocking]
    return judge.record_verdict(account["run"], verdict, None, findings, tree=found["tree"], **given)


def test_an_adversarial_verdict_is_kept_beside_the_controllers_review_and_never_over_it(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    the_controllers = _a_verdict(account, found)
    second = _a_verdict(account, found, "fail", blocking=("it does not do the task",),
                        harness="another-harness", model="another-model", adversarial=True)

    record = kept(machine, account)
    assert record["review"] == the_controllers, "an adversarial verdict was written over the Controller's review"
    assert record["adversarial_reviews"] == [second]
    # The same facts a review carries, and the tree it was given on.
    assert set(second) == set(the_controllers) and second["tree"] == found["tree"]
    assert second["verdict"] == "fail" and second["findings"][0]["blocking"] is True
    assert (second["harness"], second["model"]) == ("another-harness", "another-model")


def test_adversarial_verdicts_sit_side_by_side_in_the_order_given(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    first = _a_verdict(account, found, harness="another-harness", model="another-model", adversarial=True)
    second = _a_verdict(account, found, "fail", blocking=("found on a second look",),
                        harness="another-harness", model="another-model", adversarial=True)
    record = kept(machine, account)
    assert record["adversarial_reviews"] == [first, second], "one adversarial verdict replaced another"
    assert "review" not in record, "an adversarial verdict was recorded as the Controller's review"


def test_the_controllers_newer_verdict_replaces_its_older_one_and_leaves_the_adversarial_ones(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    _a_verdict(account, found)
    beside = _a_verdict(account, found, harness="another-harness", model="another-model", adversarial=True)
    again = _a_verdict(account, found, "fail", blocking=("on a second reading, no",))
    record = kept(machine, account)
    assert record["review"] == again
    assert record["adversarial_reviews"] == [beside]


def test_an_adversarial_verdict_is_on_the_judged_tree_and_names_its_reviewer_like_any_other(ready):
    machine, _ = ready
    account, _ = go(ready)
    first, _ = judged(account)
    with pytest.raises(Problem):
        _a_verdict(account, first, harness=None, adversarial=True)
    (Path(account["copy"]) / "more.txt").write_text("the delegate kept working\n")
    second, _ = judged(account)
    with pytest.raises(Problem) as raised:
        _a_verdict(account, first, adversarial=True)
    assert "captured again" in raised.value.message
    assert "adversarial_reviews" not in kept(machine, account)


def test_the_command_handed_back_for_an_adversarial_verdict_still_says_adversarial(ready):
    """Pasted as printed without it, an adversarial pass would be recorded as the
    Controller's review, which is the one a merge goes by."""
    account, _ = go(ready)
    found, _ = judged(account)
    with pytest.raises(Problem) as raised:
        _a_verdict(account, found, model=None, adversarial=True)
    spelt = raised.value.next_action
    assert "--adversarial" in shlex.split(spelt[spelt.index("`") + 1:spelt.rindex("`")]), spelt
    with pytest.raises(Problem) as raised:
        _a_verdict(account, found, model=None)
    assert "--adversarial" not in raised.value.next_action


def test_capturing_a_changed_tree_drops_the_adversarial_verdicts_with_the_controllers(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    _a_verdict(account, found)
    _a_verdict(account, found, "fail", blocking=("no",), adversarial=True)
    judged(account)  # the same result captured again: every verdict on it still stands
    assert len(kept(machine, account)["adversarial_reviews"]) == 1
    (Path(account["copy"]) / "more.txt").write_text("changed after the verdicts\n")
    judged(account)
    record = kept(machine, account)
    assert "review" not in record
    assert "adversarial_reviews" not in record, "a verdict on another result is still on this one"


def test_the_verdict_command_records_an_adversarial_verdict_and_says_it_is_one(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    cli.main(["judge", "--run", account["run"]])
    tree = kept(machine, account)["judgement"]["tree"]
    given = ["--harness", "a-harness", "--model", "a-model", "--tree", tree]
    assert cli.main(["verdict", "--run", account["run"], "pass", *given]) == 0
    capsys.readouterr()
    assert cli.main(["verdict", "--run", account["run"], "fail", "--adversarial",
                     "--blocking", "it does not do the task", *given]) == 0
    said = capsys.readouterr().out
    assert "adversarial" in said, said
    assert "merge" in said and "Controller" in said, "it does not say which review a merge goes by"
    record = kept(machine, account)
    assert record["review"]["verdict"] == "pass"
    assert [review["verdict"] for review in record["adversarial_reviews"]] == ["fail"]


def test_a_verdict_recorded_while_a_capture_is_running_is_not_lost(ready):
    """One run, one run.json, two commands that write the whole of it.

    `judge` reads the record, spends as long as the project's checks take, and
    writes it back. A verdict recorded in that window is in the file and not in
    what `judge` is holding, so writing the whole file puts back a state with no
    verdict in it. Both take the run's lock, so neither writes over the other.
    """
    machine, repo = ready
    account, _ = go(ready)
    first, _ = judged(account)
    set_checks(repo, ["sleep 0.6"])
    capturing = threading.Thread(target=lambda: judged(account))
    capturing.start()
    time.sleep(0.2)
    judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=first["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    capturing.join()
    record = kept(machine, account)
    assert record.get("review", {}).get("verdict") == "pass", \
        "a capture wrote the whole record back and put a state with no verdict in its place"
    assert record["judgement"]["tree"] == first["tree"]


def test_two_captures_of_one_run_do_not_rebuild_the_export_under_each_other(ready):
    """The export is one directory per run. A capture that rebuilds it while another's
    checks are running in it is not JUDGE-1's "that tree and nothing else"."""
    machine, repo = ready
    set_checks(repo, ["sleep 0.3", "test -f delegate-output.txt"])
    account, _ = go(ready)
    found: list[dict] = []
    both = [threading.Thread(target=lambda: found.append(judged(account)[0])) for _ in range(2)]
    for thread in both:
        thread.start()
    for thread in both:
        thread.join()
    assert len(found) == 2, "a capture failed while another was running"
    for judgement in found:
        assert [check["exit_code"] for check in judgement["checks"]] == [0, 0], judgement["checks"]


def test_capturing_the_same_tree_again_keeps_the_verdict(ready):
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    judged(account)
    assert kept(machine, account)["review"]["verdict"] == "pass"


def test_a_capture_that_dies_half_way_leaves_the_previous_export_whole(ready, monkeypatch):
    """A record must never name a directory that is half a result.

    The export is rebuilt on every capture. Taking the old one away first means
    a capture that dies in the middle -- the machine, a full disk, a signal --
    leaves the judgement and the verdict of the last one pointing at a
    directory that is neither tree.
    """
    machine, _ = ready
    account, _ = go(ready)
    first, _ = judged(account)
    judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=first["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    whole = {p.name: p.read_bytes() for p in Path(first["export"]).iterdir()}

    def dies_half_way(store, tree, destination):
        (Path(destination) / "delegate-output.txt").write_text("half a result\n")
        raise RuntimeError("the machine went away")

    monkeypatch.setattr(judge, "_write_export", dies_half_way)
    with pytest.raises(RuntimeError):
        judge.capture(account["run"], say=lambda _: None)

    record = kept(machine, account)
    judgement = record.get("judgement")
    assert judgement is not None, "the previous judgement went with the export it still named"
    assert judgement["tree"] == first["tree"]
    assert record["review"]["verdict"] == "pass"
    export = Path(judgement["export"])
    assert {p.name: p.read_bytes() for p in export.iterdir()} == whole, \
        "the record names a directory that is neither the tree it says nor any other"


def test_an_export_that_is_not_the_tree_leaves_the_one_that_was(ready, monkeypatch):
    """The hash-back happens before the swap, so a refused capture never installs its export."""
    machine, _ = ready
    account, _ = go(ready)
    first, _ = judged(account)
    honest = judge._write_export

    def smuggle(store, tree, destination):
        honest(store, tree, destination)
        (Path(destination) / "smuggled.txt").write_text("never in the tree\n")

    monkeypatch.setattr(judge, "_write_export", smuggle)
    with pytest.raises(Refusal):
        judge.capture(account["run"], say=lambda _: None)
    assert not (Path(first["export"]) / "smuggled.txt").exists()
    assert (Path(first["export"]) / "delegate-output.txt").exists()


def test_a_refused_recapture_leaves_no_judgement_pointing_at_another_trees_files(ready):
    """The export is one directory per run. A judgement must never outlive the files it names."""
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    judge.record_verdict(account["run"], "pass", "controller: claude-code", [], tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    (Path(account["copy"]) / project.FILE).write_text('autonomy = "unattended"\n')
    with pytest.raises(Refusal):
        judge.capture(account["run"], say=lambda _: None)
    record = kept(machine, account)
    assert "judgement" not in record and "review" not in record


def test_a_refused_recapture_does_not_write_the_refused_tree_out(ready):
    machine, _ = ready
    account, _ = go(ready)
    first, _ = judged(account)
    (Path(account["copy"]) / project.FILE).write_text('autonomy = "unattended"\n')
    with pytest.raises(Refusal):
        judge.capture(account["run"], say=lambda _: None)
    assert not (Path(first["export"]) / project.FILE).exists(), \
        "a refused result was written into the export anyway"


def test_a_link_in_the_result_that_leads_out_of_the_export_is_a_finding(ready):
    """A delegate can point a link at its own copy, which a check that walks the
    tree would follow out of the judged result and into what the delegate is
    still writing. The link is part of the result and merges as one, so it is
    not removed; the reviewer is told, the way an out-of-scope change is."""
    account, _ = go(ready)
    copy_dir = Path(account["copy"])
    (copy_dir / "peek").symlink_to(f"../{account['run']}")
    (copy_dir / "away").symlink_to("/etc/passwd")
    (copy_dir / "inside").symlink_to("delegate-output.txt")
    found, said = judged(account)
    assert sorted(found["links_out"]) == ["away", "peek"]
    assert "inside" not in found["links_out"]
    assert any("peek" in line and "outside" in line.lower() for line in said)


def test_the_record_declares_the_verdicts_it_uses():
    assert state.RECORD_KINDS["runs"]["verdict"] == judge.VERDICTS


# --- the command line (OBS-3) -------------------------------------------------


def test_judge_at_the_command_line_says_what_it_found_and_what_to_do_next(ready, capsys):
    machine, repo = ready
    set_checks(repo, ["true"])
    account, _ = go(ready)
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out
    assert kept(machine, account)["judgement"]["tree"] in said
    assert "delegate-output.txt" in said, "the Controller was not told what changed"
    assert "true" in said, "the Controller was not told what the checks did"
    assert "routemark verdict" in said, "the Controller was not told what to do next"


def test_judge_as_json_is_the_judgement(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    assert cli.main(["judge", "--run", account["run"], "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == kept(machine, account)["judgement"]


def test_a_refusal_at_the_command_line_names_its_requirement(ready, capsys):
    account, _ = go(ready)
    (Path(account["copy"]) / project.FILE).write_text('containment = "sandboxed"\n')
    assert cli.main(["judge", "--run", account["run"]]) == 1
    assert "DELEG-6" in capsys.readouterr().err


def test_a_verdict_is_recorded_at_the_command_line(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    cli.main(["judge", "--run", account["run"]])
    capsys.readouterr()
    assert cli.main([
        "verdict", "--run", account["run"], "pass-with-findings",
        "--harness", A_REVIEWING_HARNESS, "--model", A_REVIEWING_MODEL,
        "--reviewer", "controller: claude-code",
        "--tree", kept(machine, account)["judgement"]["tree"],
        "--finding", "no test covers the greeting",
        "--finding", "the greeting is in the wrong file",
    ]) == 0
    review = kept(machine, account)["review"]
    assert review["verdict"] == "pass-with-findings"
    assert review["reviewer"] == "controller: claude-code"
    assert [f["text"] for f in review["findings"]] == [
        "no test covers the greeting", "the greeting is in the wrong file"]
    assert not any(f["blocking"] for f in review["findings"])
    assert "pass-with-findings" in capsys.readouterr().out


def test_a_blocking_finding_is_marked_at_the_command_line(ready):
    machine, _ = ready
    account, _ = go(ready)
    cli.main(["judge", "--run", account["run"]])
    assert cli.main(["verdict", "--run", account["run"], "fail",
                     "--harness", A_REVIEWING_HARNESS, "--model", A_REVIEWING_MODEL,
                     "--tree", kept(machine, account)["judgement"]["tree"],
                     "--blocking", "it deletes the database"]) == 0
    (finding,) = kept(machine, account)["review"]["findings"]
    assert finding == {"text": "it deletes the database", "blocking": True}


def test_a_contradictory_verdict_at_the_command_line_is_a_loud_problem(ready, capsys):
    machine, _ = ready
    account, _ = go(ready)
    cli.main(["judge", "--run", account["run"]])
    assert cli.main(["verdict", "--run", account["run"], "pass",
                     "--harness", A_REVIEWING_HARNESS, "--model", A_REVIEWING_MODEL,
                     "--tree", kept(machine, account)["judgement"]["tree"],
                     "--blocking", "it deletes the database"]) == 2
    assert "blocking" in capsys.readouterr().err


def test_the_export_path_is_kept_usable_even_when_the_state_home_looks_like_a_credential(ready, monkeypatch):
    """The export's path is one Routemark made and the merge must open again: it is recorded as it is."""
    machine, _ = ready
    odd_home = machine / ("token=" + "a1B2c3D4e5F6g7H8" * 2)
    monkeypatch.setenv("ROUTEMARK_HOME", str(odd_home))
    account, _ = go(ready)
    found, _ = judged(account)
    assert Path(found["export"]).is_dir(), found["export"]


def test_a_plain_pass_carries_no_findings_at_all(ready):
    """JUDGE-4: a finding that does not block is accepted one by one at the merge.

    A plain pass carrying findings would merge with them unaccepted, which is
    the one thing accepting them at merge exists to stop.
    """
    machine, _ = ready
    account, _ = go(ready)
    found, _ = judged(account)
    with pytest.raises(Problem) as raised:
        judge.record_verdict(account["run"], "pass", "controller: claude-code",
                             [{"text": "the name could be better", "blocking": False}],
                             tree=found["tree"], harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    assert "pass-with-findings" in raised.value.next_action
    assert "review" not in kept(machine, account), "a verdict nobody can act on was recorded"


def test_a_run_record_is_written_whole_or_not_at_all(ready, monkeypatch):
    """U5: a record half written says something that never happened."""
    machine, _ = ready
    account, _ = go(ready)
    record_dir = machine / "state" / "runs" / account["run"]
    before = (record_dir / "run.json").read_text()

    def trips(*_args, **_kwargs):
        raise OSError("the power went off")

    monkeypatch.setattr(judge.os, "replace", trips)
    with pytest.raises(OSError):
        judge._write(record_dir, {"run": account["run"], "something": "else"})
    assert (record_dir / "run.json").read_text() == before


# --- DELEG-8: a chain of attempts working in the one private copy ------------


def test_a_resumed_attempt_is_judged_in_the_chains_copy(ready):
    """The judge finds the copy where the chain keeps it: the working area plus `copy_of`.

    Its own store and its own export are still its own, under its own id: only
    the copy comes through `copy_of`.
    """
    machine, _ = ready
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    found, _ = judged(second)
    assert (Path(found["export"]) / "delegate-output.txt").is_file()
    assert found["start_commit"] == first["start_commit"], "the chain forgot where it started"
    work = machine / "state" / "work"
    assert Path(found["export"]) == work / (second["run"] + judge.JUDGED)
    assert (work / (second["run"] + judge.OBJECTS)).is_dir()
    assert (work / first["run"]).is_dir(), "the chain's copy is not under the first run's id"
    assert not (work / second["run"]).exists()


def test_the_run_whose_copy_was_carried_on_cannot_be_judged_on_its_own(ready):
    """Nothing of it is left to capture, and the answer points at the run that has it."""
    from test_delegate import again, reviewed as reviewed_once
    first = reviewed_once(ready)
    second, _ = again(ready, first)
    with pytest.raises(Problem) as raised:
        judged(first)
    assert second["run"] in raised.value.next_action
    assert first["run"] in raised.value.message


def test_one_helper_answers_which_directory_holds_a_runs_copy(ready):
    """Item 6: the question "does this run still have its copy?" has one answer, here.

    It is not "work/<its own id> is there" any more: down a chain the one copy
    keeps the FIRST run's id, and the run working in it is the last of the
    chain. It never raises, so a caller may ask it of any record.
    """
    from routemark import merge
    from test_delegate import again, reviewed as reviewed_once
    machine, _ = ready
    first = reviewed_once(ready)
    kept_first = kept(machine, first)
    assert judge.where_the_copy_is(first["run"], kept_first) == machine / "state" / "work" / first["run"]

    second, _ = again(ready, first)
    # Superseded: the copy is the live successor's now, and saying so is not a raise.
    assert judge.where_the_copy_is(first["run"], kept(machine, first)) is None
    assert judge.where_the_copy_is(second["run"], kept(machine, second)) == \
        machine / "state" / "work" / first["run"]

    merge.abandon(second["run"], say=lambda _: None)
    assert judge.where_the_copy_is(first["run"], kept(machine, first)) is None
    assert judge.where_the_copy_is(second["run"], kept(machine, second)) is None
    # And nothing a record can say makes it raise.
    assert judge.where_the_copy_is(first["run"], {"copy_of": "../../../etc"}) is None
    assert judge.where_the_copy_is("not a run id", {}) is None


def test_a_check_that_could_not_run_is_named_by_its_head_never_its_whole_command(ready, monkeypatch):
    """F22, review: the "could not run" line is printed by `_run_check` itself, under judge and
    under merge, and it still carried the whole command."""
    machine, repo = ready
    set_checks(repo, ["sleep 5 # head-of-the-check\necho THE-SECOND-LINE-MUST-NOT-BE-PRINTED"])
    account, _ = go(ready)
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 0.5)
    found, said = judged(account)
    assert found["checks"][0]["exit_code"] is None
    assert any("head-of-the-check" in line for line in said), said
    assert not any("THE-SECOND-LINE-MUST-NOT-BE-PRINTED" in line for line in said), said
