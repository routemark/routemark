"""The 0.1.0b4 trial's fix round (ROU-74): what the MacBook trial of 2026-09-23 found.

Each test here failed before its fix and names the finding it is for, from
`docs/trials-macbook-0-1-0b4-results.md`. None is a guarantee test. The fake
harness and a pretend machine, as tests/test_delegate.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import cli, delegate, progress, stop
from routemark.errors import Problem
from test_delegate import contract, go, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)


def _the_one_record(machine) -> dict:
    [where] = [p for p in (machine / "state" / "runs").iterdir() if p.is_dir()]
    return json.loads((where / "run.json").read_text())


# --- finding 1: `routemark delegate --project .` ------------------------------


def test_a_relative_project_path_is_resolved_before_the_copy_is_made(ready, monkeypatch):
    """Codex, standing in the project, typed `--project .`. The clone runs from the work area,
    so `.` meant the work area, git said "repository '.' does not exist", and Routemark told
    the user to fix what git reported. The path is resolved once, where it comes in."""
    machine, repo = ready
    monkeypatch.chdir(repo)
    said = []
    account = delegate.run(Path("."), contract(machine), "opencode", "fakeprovider", "fake-model",
                           say=said.append)
    assert account["exit_code"] == 0, said
    assert account["project"] == str(repo.resolve())
    assert Path(account["copy"]).is_dir()


# --- finding 2: a failure before the harness starts ----------------------------


def test_a_problem_after_the_record_and_before_the_harness_ends_the_record_as_a_failure(
        ready, monkeypatch):
    """The empty attempt of the trial had a record and nothing else, so `report` could not count
    it and `attribute` refused it, and the charter's 10% line read 0.0% on a day Routemark caused
    one failure in five. A Problem raised once the record exists and before any harness runs ends
    that record, a failure with Routemark's own words kept. Whose it was is the Controller's to
    say (FIX-6, 2026-09-24): a full disk is the environment's."""
    machine, repo = ready

    def could_not(*_args, **_kwargs):
        raise Problem("Routemark could not make the private copy.", "Delegate the task again.")

    monkeypatch.setattr(delegate.copy, "make", could_not)
    said = []
    with pytest.raises(Problem):
        delegate.run(repo, contract(machine), "opencode", "fakeprovider", "fake-model", say=said.append)
    account = _the_one_record(machine)
    assert "ended" in account
    assert account["before_the_harness"] == "Routemark could not make the private copy. Delegate the task again."
    assert "attribution" not in account

    from routemark import report
    told = report.report(repo)
    assert told["failures"]["failed_to_run"] == 1
    assert told["failures"]["by_attribution"]["unattributed"] == 1
    assert told["routemark_or_contract"]["not_yet_attributed"] == 1
    # A person who reads it differently can still say so: it is a failed attempt now.
    delegate.attribute(account["run"], "environment", "the disk was full", by="me", say=said.append)
    assert _the_one_record(machine)["attribution"] == "environment"
    attributed = report.report(repo)["routemark_or_contract"]
    assert (attributed["share"], attributed["not_yet_attributed"]) == (0.0, 0), attributed


# --- finding 4: whose stop it was ------------------------------------------------


def test_a_stop_with_no_by_is_the_person_at_the_terminal_and_the_controller_otherwise(monkeypatch):
    """The founder stopped a run from his own terminal; the record said "the Controller", and
    the Controller, reading it later, reported "an unexplained SIGTERM". At a terminal the
    default is the person logged in; `--by` still wins; away from one it is the Controller."""
    monkeypatch.setattr(stop, "_at_a_terminal", lambda: True)
    monkeypatch.setattr(stop, "_login_name", lambda: "sam")
    assert stop.who_stopped(None) == "sam"
    assert stop.who_stopped("Codex") == "Codex"
    monkeypatch.setattr(stop, "_at_a_terminal", lambda: False)
    assert stop.who_stopped(None) == "the Controller"


# --- the three output-wording notes ------------------------------------------------


def test_progress_on_a_finished_run_does_not_count_silence_as_if_it_were_still_going(ready):
    account, _ = go(ready)
    lines = progress.said(progress.read(account["run"]))
    assert not any(line.startswith("Nothing has been said for") for line in lines), lines
    assert any("step(s) finished" in line for line in lines), lines


def test_the_cost_a_harness_reported_is_not_printed_as_a_raw_float():
    said = progress._tokens({"input": 10, "output": 2, "cost": 0.14263800000000001})
    assert "0.14263800000000001" not in said and "0.142638" not in said
    assert "cost" not in said, "the money figure is said apart from the tokens"


def _an_attempt_going(**usage) -> dict:
    """What `progress` has of an attempt under way: its harness, its usage so far, what its last step was sent."""
    return {"harness": "opencode", "usage": {"input": 1, "output": 0, "cache": {"read": 0}, **usage},
            "last_step": {"input": 1, "cache_read": 0}}


def test_the_cost_is_said_in_two_decimals_with_the_harness_named_as_its_own_figure():
    """F18 (the 0.1.0b6 trial): six significant digits read 0.0989934 as the raw float.

    Since MEAS-9 (the founder, 2026-10-11) the line is the third of `progress.used_said`'s sentences,
    which took the place of "reported a cost of N, in its own unit": still two decimals and still the
    harness named, and said as the harness's own sum from its own price list, never as a bill. A
    harness that reported none, and a `cost` that is not a number, are said no figure of at all."""
    assert progress.used_said(_an_attempt_going(cost=0.0989934))[2] == \
        "opencode's own figure for this attempt so far is 0.10. That is opencode's sum from its own price list, " \
        "not your bill."
    for no_figure in (_an_attempt_going(), _an_attempt_going(cost=True)):
        said = progress.used_said(no_figure)
        assert len(said) == 2 and not any("figure" in line for line in said), said


def test_progress_says_the_cost_the_harness_reported_on_its_own_line(ready):
    account, _ = go(ready)
    told = progress.read(account["run"])
    told["usage"] = dict(told["usage"] or {}, cost=0.0989934)
    lines = progress.said(told)
    assert (f"{told['harness']}'s own figure for this attempt is 0.10. That is {told['harness']}'s sum from its "
            "own price list, not your bill.") in lines, lines
    assert not any("reported a cost" in line or "its own unit" in line for line in lines), "the old line is still said"
    assert not any("costing" in line for line in lines), lines


def test_abandon_says_the_abandonment_once(ready, capsys):
    account, _ = go(ready)
    assert cli.main(["abandon", "--run", account["run"]]) == 0
    out = capsys.readouterr().out
    told = [line for line in out.splitlines() if line.startswith("Run ") and "abandon" in line]
    assert len(told) == 1, out


# --- finding F43a: a before-the-harness failure never told the Controller to attribute it ------


def test_a_before_the_harness_failure_prints_the_attribute_line_on_the_command_line(ready, monkeypatch, capsys):
    """The 0.1.0b6 MacBook trial, step 12, under Codex: a continuation whose git could not write a
    pack ended before any harness ran, through `_ended_before_the_harness`. The Controller saw only
    the Problem's own message and next action -- never the line every other failure ends with,
    telling it to `routemark attribute`. `cli.main` prints `problem.next_action` on stderr, so that
    line must carry the attribute command naming this run."""
    machine, repo = ready

    def could_not(*_args, **_kwargs):
        raise Problem("Routemark could not make the private copy.", "Delegate the task again.")

    monkeypatch.setattr(delegate.copy, "make", could_not)
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model"]) == 2
    err = capsys.readouterr().err
    account = _the_one_record(machine)
    assert "before_the_harness" in account
    assert "Routemark names no cause." in err
    assert f"routemark attribute --run {account['run']} " in err


def test_progress_on_a_before_the_harness_failure_already_says_the_attribute_line(ready, monkeypatch):
    """`routemark progress --run <id>` reads the ended, failed, unattributed record through
    `evidence_said`, which must already say the attribute line for a before-the-harness failure --
    it did before this finding too. Kept as the other half of the one-builder guarantee."""
    machine, repo = ready

    def could_not(*_args, **_kwargs):
        raise Problem("Routemark could not make the private copy.", "Delegate the task again.")

    monkeypatch.setattr(delegate.copy, "make", could_not)
    with pytest.raises(Problem):
        delegate.run(repo, contract(machine), "opencode", "fakeprovider", "fake-model", say=lambda _: None)
    account = _the_one_record(machine)
    told = progress.read(account["run"])
    lines = progress.evidence_said(told)
    assert any(f"routemark attribute --run {account['run']} " in line for line in lines), lines


def test_the_attribute_line_printed_at_the_failure_is_byte_for_byte_the_one_evidence_said_gives(
        ready, monkeypatch, capsys):
    """Never a second spelling: the line `cli.main` prints for a before-the-harness Problem and the
    line `evidence_said` gives for the same, now-ended run come from the one builder."""
    machine, repo = ready

    def could_not(*_args, **_kwargs):
        raise Problem("Routemark could not make the private copy.", "Delegate the task again.")

    monkeypatch.setattr(delegate.copy, "make", could_not)
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model"]) == 2
    err = capsys.readouterr().err
    printed = err[err.index("Routemark names no cause."):].strip()

    account = _the_one_record(machine)
    told = progress.read(account["run"])
    said = next(line for line in progress.evidence_said(told) if line.startswith("Routemark names no cause."))
    assert printed == said
