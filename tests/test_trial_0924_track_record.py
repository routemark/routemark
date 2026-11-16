"""The 0.1.0b4 trial's fix round (ROU-74), finding 3: abandoned tasks that say nothing about the model.

By the end of the trial the track record read "5 merged, 5 abandoned" for one model,
and none of the five abandoned said anything about it: two were the harness refusing
the delegate a permission, one the founder's deliberate stop, one a stale contract
stopped by the Controller, one Routemark's own failure before any harness ran. The
loop skill tells the Controller to set such attempts aside; the record counted them.
DECIDE-3: only comparable work counts. No real harness, no provider call: the fake
harness and a pretend machine, as tests/test_report.py.
"""

from __future__ import annotations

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


def _an_added_project(machine, name="project"):
    machine.install_fake_harness()
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _merged(machine, repo):
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = account["run"]
    _, judgement = routemark.judge(machine, run_id)
    said, _ = routemark.verdict(machine, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    return run_id


def _row_line(text: str, names: str) -> str:
    return next(line for line in text.splitlines() if line.strip().startswith(names + ":"))


def test_abandoned_tasks_that_say_nothing_about_the_model_are_set_aside_not_counted_against_it(machine):
    repo = _an_added_project(machine)
    _merged(machine, repo)

    # The delegate asked the harness's permission, the harness answered no for the user,
    # and the Controller abandoned rather than continue. Nothing about the model.
    (machine.bin / "fake.conf").write_text("refused=cat secrets.env\n")
    _, asked = routemark.delegate(machine, repo)
    assert asked.get("asked"), "the premise: the run records that the delegate asked"
    assert routemark.abandon(machine, asked["run"]).returncode == 0

    # Nothing ran at all: the harness answered with one error and no work.
    (machine.bin / "fake.conf").write_text("fail=provider-exit-0\n")
    _, never = routemark.delegate(machine, repo)
    assert never["exit_code"] == 0 and never["session"] is None, "the premise: a run that did no work"
    assert routemark.abandon(machine, never["run"]).returncode == 0

    _, told = routemark.report(machine)
    row = next(row for row in told["track_record"]["by_delegate"] if row["model"] == "fake-model")
    assert (row["tasks"], row["merged"], row["abandoned"], row["set_aside"]) == (1, 1, 0, 2), row
    plain = routemark.report_said(machine)
    line = _row_line(plain.stdout + plain.stderr, "opencode / fakeprovider / fake-model")
    assert "2 set aside" in line, line


def test_what_is_set_aside_is_read_off_the_tips_own_record():
    """A person's stop, a delegate that asked, or a run that did no work: set aside. An
    attempt that did work, was not stopped and did not ask, and was then abandoned, is
    the one kind of abandonment that says something about the model."""
    from routemark import report

    did_work = {"session": "ses_1", "usage": {"steps": 2, "input": 10}}
    assert report._set_aside({**did_work, "interrupted": {"at": "t", "by": "SIGTERM"}})
    assert report._set_aside({**did_work, "asked": [{"tool": "read", "at": "t"}]})
    assert report._set_aside({"exit_code": 0, "session": None, "usage": None})
    assert not report._set_aside({**did_work, "abandoned": {"at": "t"}})


def test_the_report_says_once_at_the_top_how_many_abandoned_tasks_were_set_aside(machine):
    """F5 (the 0.1.0b6 trial): the top line said "5 abandoned" and the track record "0
    abandoned ... 5 set aside", two counts under two rules. The top line now says how many
    of its abandoned tasks the track record sets aside, so the two read as one."""
    repo = _an_added_project(machine)
    _merged(machine, repo)
    (machine.bin / "fake.conf").write_text("fail=provider-exit-0\n")
    _, never = routemark.delegate(machine, repo)
    assert never["session"] is None, "the premise: a run that did no work"
    assert routemark.abandon(machine, never["run"]).returncode == 0
    # And one that did work, was not stopped and did not ask, then was abandoned: the one
    # kind of abandonment the track record keeps, so the two counts must differ here.
    (machine.bin / "fake.conf").write_text("")
    _, worked = routemark.delegate(machine, repo)
    assert worked.get("session"), "the premise: a run that did work"
    assert routemark.abandon(machine, worked["run"]).returncode == 0

    _, told = routemark.report(machine)
    assert told["delegated"]["abandoned"] == 2
    assert told["delegated"]["abandoned_set_aside"] == 1
    plain = routemark.report_said(machine)
    top = next(line for line in plain.stdout.splitlines() if line.startswith("Delegated tasks:"))
    assert "2 abandoned (1 of them set aside" in top, top
