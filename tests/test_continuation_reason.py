"""DELEG-8: a continuation carries either review findings or a stated reason.

The requirement's sentence (the console sitting, 2026-09-23, decision 2):
"A continuation carries either review findings or a stated reason: stopped by
hand, with the Controller's new instruction; or the branch moved, bring the
work up to date. The reason is a fact on the run." The first reason is tested
here; the second, the branch having moved, in `tests/test_catch_up_merge.py`.

Before this, `delegate --after` took only a run with a `fail` or
`pass-with-findings` review. A run a person stopped has no review, so the
workaround a Controller reached for was a review recorded on a tree nobody
read -- which counts in the reviewer table and can open a merge (the Track B
lesson of 2026-09-24). These tests pin the honest path and that the skills
never teach the other one.
"""

from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path

import pytest

from routemark import cli, errors, judge, merge, state
from routemark.errors import Problem
from test_delegate import (  # noqa: F401  (fixtures and helpers)
    again,
    contract,
    edit_record,
    go,
    log_of,
    ready,
    record_of,
    reviewed,
    wait_until,
    work_of,
)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_progress import (  # noqa: F401
    facts,
    fake_conf,
    only_where_processes_can_be_looked_at,
    running,
    until,
)
from test_project import repo  # noqa: F401  (fixture)
from test_stop import _stop_a_live_run

REPO = Path(__file__).resolve().parent.parent
SHIPPED = REPO / "src" / "routemark" / "shipped"

# Built here, so no literal secret-shaped string sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2

A_STOP = {"at": "2026-09-23T10:00:00+00:00", "by": "Sam", "signal": "SIGTERM", "pid": 4242}
NEW_COURSE = "Leave the parser alone. Put the greeting in greet.py and nowhere else."


def stopped_by_hand(ready, **stop):
    """One attempt that did work, whose record says a person stopped it, as `routemark stop` writes it."""
    machine, _ = ready
    account, _ = go(ready)
    edit_record(machine, account["run"], stopped={**A_STOP, **stop})
    return account


def instruction_file(machine, text=NEW_COURSE, name="instruction.txt") -> Path:
    where = machine / name
    where.write_bytes(text.encode() if isinstance(text, str) else text)
    return where


def last_task_given(machine, before: int) -> str:
    """What the fake harness read on standard input at its last launch: `task=` is written last."""
    return log_of(machine)[before:].rsplit("task=", 1)[1]


def runs_on_record(machine) -> set[str]:
    where = machine / "state" / "runs"
    return {entry.name for entry in where.iterdir()} if where.is_dir() else set()


# --- what the delegate is given -----------------------------------------------


def test_the_instruction_comes_after_the_stop_and_before_the_task_for_reference(machine):
    from routemark import delegate
    given = delegate.instruction_prompt(
        {"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""},
        A_STOP, NEW_COURSE, changed=["greet.py"])
    assert "stopped by hand" in given.lower()
    assert "Sam" in given and A_STOP["at"] in given, "it does not say whose stop it was, or when"
    assert NEW_COURSE in given
    assert "greet.py" in given, "a fresh copy was not told what the last attempt changed"
    assert given.index("stopped by hand".split()[0]) < given.index(NEW_COURSE) \
        < given.index("greet.py") < given.index("The task, for reference") < given.index("Add a greeting.")


def test_an_instruction_with_a_review_gives_the_findings_exactly_as_findings_prompt_words_them(machine):
    from routemark import delegate
    task = {"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""}
    review = {"verdict": "pass-with-findings",
              "findings": [{"text": f"the key {SYNTHETIC_KEY} is in greet.py", "blocking": True}]}
    given = delegate.instruction_prompt(task, None, NEW_COURSE, review=review, changed=["greet.py"])
    findings = delegate.findings_prompt(task, review, changed=["greet.py"])
    assert given.endswith(findings), "the findings, what changed and the task are not findings_prompt's words"
    assert given.index(NEW_COURSE) < given.index(findings)
    assert "stopped by hand" not in given.lower()
    assert SYNTHETIC_KEY not in given


def test_what_the_delegate_is_given_goes_through_the_redactor(machine):
    from routemark import delegate
    given = delegate.instruction_prompt(
        {"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""},
        {**A_STOP, "by": SYNTHETIC_KEY}, f"use the key {SYNTHETIC_KEY} for the test",
        changed=[f"{SYNTHETIC_KEY}.txt"])
    assert SYNTHETIC_KEY not in given
    assert "use the key" in given


def test_a_stopped_run_is_carried_on_in_the_same_session_with_the_new_instruction(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    assert first["session"], "the first attempt kept no session to continue"
    before = len(log_of(machine))
    second, said = again(ready, first, instruction=instruction_file(machine))

    assert second["after"] == first["run"] and second["resumed"] is True
    assert f"session={first['session']}" in log_of(machine)[before:], "the session was not continued"
    assert Path(second["copy"]).resolve() == work_of(machine, first["run"]).resolve()
    given = last_task_given(machine, before)
    assert NEW_COURSE in given, "the delegate was not given the new instruction"
    assert given.index(NEW_COURSE) < given.index("The task, for reference")
    assert record_of(machine, first["run"])["resumed_as"] == second["run"]


def test_a_fresh_copy_is_told_what_the_stopped_attempt_changed_when_that_is_known(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    judge.capture(first["run"], say=lambda _: None)
    edit_record(machine, first["run"], session=None)  # no session to continue: a fresh copy
    before = len(log_of(machine))
    second, _ = again(ready, first, instruction=instruction_file(machine))
    assert second["resumed"] is False
    given = last_task_given(machine, before)
    assert "delegate-output.txt" in given, "the fresh copy was not told what the last attempt changed"


def test_a_fresh_copy_of_a_run_never_judged_is_told_nothing_about_what_changed(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    edit_record(machine, first["run"], session=None)
    before = len(log_of(machine))
    again(ready, first, instruction=instruction_file(machine))
    given = last_task_given(machine, before)
    assert "last attempt changed" not in given


def test_a_fresh_copy_of_a_run_never_judged_is_made_and_said_as_it_always_was(ready):
    """DELEG-8 (the founder, 2026-10-07): a fresh copy starts with the JUDGED result's files. A run
    nobody judged has none, so its fresh copy is the project's current HEAD and nothing else, in the
    words it always had. It is never a stop."""
    machine, repo = ready
    first = stopped_by_hand(ready)
    edit_record(machine, first["run"], session=None)
    second, said = again(ready, first, instruction=instruction_file(machine))
    assert second["resumed"] is False and second["exit_code"] == 0
    assert second["start_commit"] == first["start_commit"], "the project has not moved, so HEAD is where it started"
    assert (f"A fresh private copy of the project's current HEAD, because run {first['run']} kept no session id "
            "to continue. A fresh attempt costs more: the delegate is given the new instruction and what the "
            "last attempt changed, and pays again to learn the rest of the task.") in said, said
    assert not [line for line in said if "judged result" in line], said


def test_a_stopped_run_that_was_judged_gives_a_fresh_copy_its_files_and_says_so_with_the_instruction(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    judge.capture(first["run"], say=lambda _: None)
    edit_record(machine, first["run"], session=None)
    before = len(log_of(machine))
    second, said = again(ready, first, instruction=instruction_file(machine))
    assert second["resumed"] is False
    assert (f"A fresh private copy of the commit run {first['run']} started from, because run {first['run']} "
            "kept no session id to continue. It starts with the files of that run's judged result in it, as "
            "the last attempt left them. A fresh attempt costs more: the delegate is given the new instruction "
            "and what the last attempt changed, and pays again to learn the rest of the task.") in said, said
    given = last_task_given(machine, before)
    assert "What your last attempt changed, which this copy starts with:\n- delegate-output.txt" in given, given
    assert given.index(NEW_COURSE) < given.index("which this copy starts with") < given.index("The task, for reference")


def test_a_stopped_run_carried_on_in_a_new_session_is_given_the_instruction_and_what_it_changed(ready):
    """`--new-session` with an instruction: the chain's copy, a new harness session, the instruction in front."""
    machine, _ = ready
    first = stopped_by_hand(ready)
    judge.capture(first["run"], say=lambda _: None)
    chains_copy = work_of(machine, first["run"]).resolve()
    before = len(log_of(machine))
    second, said = again(ready, first, instruction=instruction_file(machine), new_session=True)

    assert second["after"] == first["run"] and second["resumed"] is False and second["new_session"] is True
    log = log_of(machine)[before:]
    assert [line[4:] for line in log.splitlines() if line.startswith("cwd=")] == [str(chains_copy)], log
    assert "--session" not in next(line for line in log.splitlines() if line.startswith("args="))
    assert f"session={first['session']}" not in log, "the old session was carried on"
    assert Path(second["copy"]).resolve() == chains_copy
    given = last_task_given(machine, before)
    assert "What your last attempt changed, which this copy starts with:\n- delegate-output.txt" in given, given
    assert given.index(NEW_COURSE) < given.index("which this copy starts with") < given.index("The task, for reference")
    assert (f"Carrying run {first['run']} on in a new session, in the chain's private copy at {chains_copy}, as "
            "asked. The delegate is given the new instruction and what the last attempt changed, and reads the "
            "task again.") in said, said
    assert second["continued_because"]["instruction"] == NEW_COURSE


# --- the reason is a fact on the new run --------------------------------------


def test_the_reason_is_a_fact_on_the_new_run(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    second, _ = again(ready, first, instruction=instruction_file(machine))
    because = record_of(machine, second["run"]).get("continued_because")
    assert because == {"stopped": {"at": A_STOP["at"], "by": A_STOP["by"]}, "instruction": NEW_COURSE}, because
    assert second.get("continued_because") == because


def test_the_reason_is_not_a_status_the_census_counts():
    """A plain fact beside `after` and `resumed`, never a declared field with a fixed list of values."""
    assert all("continued_because" not in fields for fields in state.RECORD_KINDS.values())


def test_the_instruction_on_the_record_is_redacted(ready):
    machine, _ = ready
    first = stopped_by_hand(ready, by=f"Sam {SYNTHETIC_KEY}")
    second, _ = again(ready, first, instruction=instruction_file(machine, f"the key is {SYNTHETIC_KEY}"))
    kept = (machine / "state" / "runs" / second["run"] / "run.json").read_text()
    assert SYNTHETIC_KEY not in kept
    assert "the key is" in record_of(machine, second["run"])["continued_because"]["instruction"]


def test_a_findings_continuation_records_no_reason_of_its_own(ready):
    """The findings are on the earlier run's review, which `after` already names."""
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    assert "continued_because" not in record_of(machine, second["run"])


# --- what the gate still refuses ----------------------------------------------


def test_a_stopped_run_given_no_instruction_is_told_the_exact_command(ready):
    machine, repo = ready
    first = stopped_by_hand(ready)
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert first["run"] in raised.value.message
    assert "stopped" in raised.value.message.lower()
    command = f"routemark delegate --project {repo.resolve()} --after {first['run']} --instruction"
    assert command in raised.value.next_action, raised.value.next_action


def test_a_run_with_neither_a_review_nor_a_stop_is_still_refused(ready):
    machine, _ = ready
    first, _ = go(ready)
    for given in (None, instruction_file(machine)):
        kept = runs_on_record(machine)
        with pytest.raises(Problem) as raised:
            again(ready, first, instruction=given)
        assert first["run"] in raised.value.message
        assert runs_on_record(machine) == kept, "a refused continuation left a record behind"


def test_an_instruction_to_a_reviewed_run_goes_before_its_findings(ready):
    """A reviewed run is carried on with its findings; an instruction given too goes in front of them.

    The coordinator's decision on R1-A-5 and R1-A-6 (round 1): the refusal of an
    instruction to a run with a qualifying review was a new reason for a Problem,
    which the round did not allow, and it is gone.
    """
    from routemark import delegate
    machine, _ = ready
    first = reviewed(ready)
    before = len(log_of(machine))
    second, _ = again(ready, first, instruction=instruction_file(machine))
    assert second["after"] == first["run"] and second["resumed"] is True
    given = last_task_given(machine, before)
    assert "stopped by hand" not in given.lower(), "a run nobody stopped was told it was stopped"
    findings = delegate.findings_prompt(
        delegate.read_contract(contract(machine)), record_of(machine, first["run"])["review"]
    ).split("The task, for reference")[0].strip()
    assert findings in given, "the findings were not given exactly as findings_prompt words them"
    assert given.index(NEW_COURSE) < given.index(findings) < given.index("The task, for reference")
    because = record_of(machine, second["run"]).get("continued_because")
    assert because == {"review": {"verdict": "fail"}, "instruction": NEW_COURSE}, because


def test_a_stopped_and_reviewed_run_given_an_instruction_is_told_all_three_in_order(ready):
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], stopped=A_STOP)
    before = len(log_of(machine))
    second, _ = again(ready, first, instruction=instruction_file(machine))
    given = last_task_given(machine, before)
    assert (given.index("stopped by hand") < given.index(NEW_COURSE)
            < given.index("Your last attempt was reviewed: fail.") < given.index("the greeting is not capitalised")
            < given.index("The task, for reference")), given
    because = record_of(machine, second["run"]).get("continued_because")
    assert because == {"stopped": {"at": A_STOP["at"], "by": A_STOP["by"]}, "review": {"verdict": "fail"},
                       "instruction": NEW_COURSE}, because


def test_a_stopped_and_reviewed_run_given_no_instruction_is_carried_on_with_its_findings_alone(ready):
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], stopped=A_STOP)
    before = len(log_of(machine))
    second, _ = again(ready, first)
    given = last_task_given(machine, before)
    assert given.startswith("Your last attempt was reviewed: fail."), given
    assert "continued_because" not in record_of(machine, second["run"])


# --- a Ctrl-C at the delegate is a stop by hand too (R1-A-1, R1-A-2) --------------

AN_INTERRUPTION = {"at": "2026-09-23T11:00:00+00:00", "by": "SIGINT"}


def interrupted_by_hand(ready):
    """One attempt that did work, whose record says a person stopped it at the delegate, as it writes it."""
    machine, _ = ready
    account, _ = go(ready)
    edit_record(machine, account["run"], interrupted=AN_INTERRUPTION)
    return account


def test_a_run_interrupted_at_the_delegate_is_carried_on_with_the_new_instruction(ready):
    machine, _ = ready
    first = interrupted_by_hand(ready)
    before = len(log_of(machine))
    second, _ = again(ready, first, instruction=instruction_file(machine))
    assert second["after"] == first["run"] and second["resumed"] is True
    given = last_task_given(machine, before)
    lead = given.split(NEW_COURSE)[0]
    assert "stopped by hand" in lead.lower() and AN_INTERRUPTION["at"] in lead and "SIGINT" in lead, given
    because = record_of(machine, second["run"]).get("continued_because")
    assert because == {"interrupted": AN_INTERRUPTION, "instruction": NEW_COURSE}, because


def test_an_interrupted_run_given_no_instruction_is_told_the_exact_command(ready):
    machine, repo = ready
    first = interrupted_by_hand(ready)
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert "not stopped" not in raised.value.message.lower(), raised.value.message
    assert "stopped by hand" in raised.value.message.lower(), raised.value.message
    command = f"routemark delegate --project {repo.resolve()} --after {first['run']} --instruction"
    assert command in raised.value.next_action, raised.value.next_action
    assert "routemark verdict" not in raised.value.next_action


def test_an_instruction_without_a_run_to_carry_on_is_refused(ready):
    from routemark import delegate
    machine, repo = ready
    with pytest.raises(Problem) as raised:
        delegate.run(repo, contract(machine), "opencode", "fakeprovider", "fake-model",
                     say=lambda _: None, instruction=instruction_file(machine))
    assert "--after" in raised.value.message + raised.value.next_action
    assert runs_on_record(machine) == set()


def test_a_stopped_run_that_merged_is_not_carried_on(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    found = judge.capture(first["run"], say=lambda _: None)
    judge.record_verdict(first["run"], "pass", "controller: a-reviewer", [], tree=found["tree"],
                         say=lambda _: None, harness="opencode", model="fake-reviewing-model")
    merge.merge(first["run"], say=lambda _: None)
    with pytest.raises(Problem) as raised:
        again(ready, first, instruction=instruction_file(machine))
    assert "merged" in raised.value.message


def test_a_stopped_run_that_was_abandoned_is_not_carried_on(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    merge.abandon(first["run"], say=lambda _: None)
    with pytest.raises(Problem) as raised:
        again(ready, first, instruction=instruction_file(machine))
    assert "abandoned" in raised.value.message


def test_a_stopped_run_already_being_carried_on_is_not_carried_on_twice(ready):
    machine, _ = ready
    first = stopped_by_hand(ready)
    second, _ = again(ready, first, instruction=instruction_file(machine))
    with pytest.raises(Problem) as raised:
        again(ready, first, instruction=instruction_file(machine))
    assert second["run"] in raised.value.message


def test_the_check_under_the_lock_refuses_what_the_first_check_refuses(ready):
    """Read again under the earlier run's lock: a stop that is no longer on record is seen."""
    from routemark import delegate
    machine, repo = ready
    first = stopped_by_hand(ready)
    given = instruction_file(machine)
    said: list[str] = []
    outcome: list = []

    def carry_on():
        try:
            outcome.append(delegate.run(repo, None, "opencode", "fakeprovider", "fake-model",
                                        say=said.append, after=first["run"], instruction=given))
        except Problem as problem:
            outcome.append(problem)

    worker = threading.Thread(target=carry_on)
    with judge._locked(first["run"], lambda _: None):
        worker.start()
        assert wait_until(lambda: any("Waiting" in line for line in said), 60), said
        where = machine / "state" / "runs" / first["run"] / "run.json"
        kept = json.loads(where.read_text())
        del kept["stopped"]
        where.write_text(json.dumps(kept, indent=2))
    worker.join(60)

    assert isinstance(outcome[0], Problem), outcome
    assert first["run"] in outcome[0].message
    assert "resumed_as" not in record_of(machine, first["run"])


# --- the instruction file is read narrowly -------------------------------------


@pytest.mark.parametrize("shape", ["missing", "link", "directory", "too large", "not utf-8", "empty"])
def test_an_instruction_that_cannot_be_used_is_refused_before_anything_is_kept(ready, shape):
    from routemark import delegate
    machine, _ = ready
    first = stopped_by_hand(ready)
    where = machine / "instruction.txt"
    if shape == "link":
        instruction_file(machine, name="the-real-one.txt")
        where.symlink_to(machine / "the-real-one.txt")
    elif shape == "directory":
        where.mkdir()
    elif shape == "too large":
        instruction_file(machine, "x" * (delegate.INSTRUCTION_CAP + 1))
    elif shape == "not utf-8":
        instruction_file(machine, b"\xff\xfe not text")
    elif shape == "empty":
        instruction_file(machine, "  \n\t\n")
    kept = runs_on_record(machine)
    with pytest.raises(Problem) as raised:
        again(ready, first, instruction=where)
    told = raised.value.message + raised.value.next_action
    assert "instruction" in told.lower(), told
    if shape == "too large":
        assert "64 KiB" in told, told
    assert runs_on_record(machine) == kept, "a refused continuation left a record behind"
    assert "resumed_as" not in record_of(machine, first["run"])


# --- the command line -----------------------------------------------------------


def test_the_command_line_carries_a_stopped_run_on_with_an_instruction(ready, capsys):
    machine, repo = ready
    first = stopped_by_hand(ready)
    assert cli.main(["delegate", "--project", str(repo), "--after", first["run"],
                     "--instruction", str(instruction_file(machine)), "--json"]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["after"] == first["run"] and second["resumed"] is True
    assert second["continued_because"]["instruction"] == NEW_COURSE


def test_the_help_says_what_the_instruction_is_for(capsys):
    with pytest.raises(SystemExit):
        cli.main(["delegate", "--help"])
    words = " ".join(capsys.readouterr().out.split())
    assert "--instruction FILE" in words
    assert "stopped" in words.rsplit("--instruction FILE", 1)[1][:300], words


def test_a_refused_continuation_prints_the_command_through_the_one_door(ready, capsys):
    machine, repo = ready
    first = stopped_by_hand(ready)
    assert cli.main(["delegate", "--project", str(repo), "--after", first["run"]]) == 2
    assert f"--after {first['run']} --instruction" in capsys.readouterr().err


# --- `routemark stop` offers the continuation, filled in ------------------------


def test_stop_offers_a_change_of_course_after_judge_for_a_run_that_did_work(running):
    """The whole path against the fake: delegate, stop it, continue it with a new instruction."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="part of the way")
    machine = going.machine
    until(lambda: facts(machine, run_id)["since_last_said"] is not None, "nothing was ever said", within=60)

    code, out, err = _stop_a_live_run(going, run_id, "--by", "Sam")
    assert code == 0, out + err
    kept = record_of(machine, run_id)
    project = kept["project"]
    lines = out.splitlines()
    judged = [at for at, line in enumerate(lines) if line == f"Next: routemark judge --run {run_id}"]
    assert judged, out
    course = [line for line in lines[judged[0] + 1:] if "--instruction" in line]
    assert course, f"no change of course was offered after judge: {out}"
    assert (f"routemark delegate --project {project} --after {run_id} --instruction "
            '"$INSTRUCTION_FILE"') in course[0], course[0]
    assert "$INSTRUCTION_FILE stands for" in out, out

    # Carry it on, the way the printed line says.
    (machine / "hold").unlink(missing_ok=True)
    fake_conf(machine)
    before = len(log_of(machine))
    stopped_session = kept["session"]
    assert cli.main(["delegate", "--project", project, "--after", run_id,
                     "--instruction", str(instruction_file(machine))]) == 0
    log = log_of(machine)[before:]
    assert f"session={stopped_session}" in log, "the stopped run's session was not continued"
    given = log.rsplit("task=", 1)[1]
    first_paragraphs = given.split("The task, for reference")[0]
    assert "stopped by hand" in first_paragraphs.lower() and NEW_COURSE in first_paragraphs, given
    later = [name for name in runs_on_record(machine) if name != run_id]
    assert len(later) == 1
    because = record_of(machine, later[0])["continued_because"]
    assert because["stopped"]["by"] == "Sam" and because["instruction"] == NEW_COURSE


def test_stop_says_the_same_without_its_session_straight_after_the_change_of_course(running, monkeypatch):
    """DELEG-8 and MEAS-9 (his A of 2026-10-13): the carry-on `routemark stop` prints is followed by the
    same command with `--new-session`, beside the size the session stands at, where that size is known.

    The fake is held open inside its first step, so its record never carries a size of its own: the
    size is given here through the one reader of it, and `stop` is run in this process."""
    from routemark import progress, stop
    from test_meas_9_at_a_runs_end import without_its_session

    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said", within=60)
    monkeypatch.setattr(progress, "_what_the_last_step_was_sent", lambda record, reading: 723)
    lines: list[str] = []
    reaper = threading.Thread(target=going.ended)  # the delegate is this process's child: reap it as it dies
    reaper.start()
    stop.stop(run_id, by="Sam", say=lines.append)
    reaper.join(60)
    kept = record_of(going.machine, run_id)
    change = (f"routemark delegate --project {kept['project']} --after {run_id} --instruction "
              '"$INSTRUCTION_FILE"')
    [at] = [number for number, line in enumerate(lines) if line == f"To change its course instead: {change}"]
    assert lines[at + 1] == without_its_session(change), lines
    assert lines[at + 2].startswith("$INSTRUCTION_FILE stands for"), lines


def test_stop_says_nothing_of_a_session_whose_size_its_record_does_not_carry(running):
    """Stopped inside its first step, before the harness reported what any step was sent."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said", within=60)
    code, out, err = _stop_a_live_run(going, run_id, "--by", "Sam")
    assert code == 0, out + err
    assert "--instruction" in out, f"no change of course was offered, so nothing here was looked at: {out}"
    assert "last_step" not in record_of(going.machine, run_id) or \
        "cache_read" not in record_of(going.machine, run_id)["last_step"]
    assert "--new-session" not in out and "The same without its session" not in out, out


def test_a_stopped_run_carried_on_without_an_instruction_is_told_the_same_without_its_session(ready):
    from test_meas_9_at_a_runs_end import without_its_session

    first = stopped_by_hand(ready)
    size = first["last_step"]["input"] + first["last_step"]["cache_read"]
    with pytest.raises(Problem) as raised:
        again(ready, first)
    change = f'routemark delegate --project {first["project"]} --after {first["run"]} --instruction "$INSTRUCTION_FILE"'
    assert f"`{change}`. {without_its_session(change, size)} $INSTRUCTION_FILE stands for" in \
        raised.value.next_action, raised.value.next_action


def test_stop_json_carries_the_change_of_course_as_its_own_key(running):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="a little")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said",
          within=60)
    code, out, err = _stop_a_live_run(going, run_id, "--by", "Sam", "--json")
    assert code == 0, err
    document = json.loads(out)
    assert document["did_work"] is True
    project = record_of(going.machine, run_id)["project"]
    assert document.get("change_course") == (
        f"routemark delegate --project {project} --after {run_id} --instruction "
        '"$INSTRUCTION_FILE"'), document
    assert "change_course" not in record_of(going.machine, run_id), "command output landed on the record"


def test_a_run_that_did_no_work_is_offered_abandon_alone(running):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="60")  # stopped long before the harness says anything
    code, out, err = _stop_a_live_run(going, run_id, "--by", "Sam", "--json")
    assert code == 0, err
    document = json.loads(out)
    assert document["did_work"] is False, document
    assert document["next"] == f"routemark abandon --run {run_id}"
    assert document.get("change_course", "missing") is None, document


# --- the skills never teach the fabricated review ---------------------------------

# A paragraph about a run a PERSON stopped: `routemark stop`, or those words.
_ABOUT_A_STOP = re.compile(r"routemark stop|stopped by hand|stopped by a person|a stopped run|run you stopped|"
                           r"stopped run", re.IGNORECASE)
# A sentence telling the Controller to record a review.
_RECORD_A_REVIEW = re.compile(r"routemark verdict|record(?:ing)? (?:a|your|the|its) review|review it as|"
                              r"as `?fail`?|--finding", re.IGNORECASE)
_SAYS_NOT_TO = re.compile(r"\b(?:never|not|no|don't|nobody)\b", re.IGNORECASE)


def _told_to_record_a_review_to_continue_a_stop(text: str) -> list[str]:
    """Every sentence, in a paragraph about a stopped run, that tells a Controller to record a review."""
    found = []
    for paragraph in re.split(r"\n\s*\n", text):
        if not _ABOUT_A_STOP.search(paragraph):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split())):
            if _RECORD_A_REVIEW.search(sentence) and not _SAYS_NOT_TO.search(sentence):
                found.append(sentence)
    return found


@pytest.mark.parametrize("skill", ["routemark/SKILL.md", "routemark/REFERENCE.md", "routemark-fix/SKILL.md"])
def test_the_skills_never_tell_a_controller_to_record_a_review_to_continue_a_stopped_run(skill):
    text = (SHIPPED / skill).read_text()
    assert _told_to_record_a_review_to_continue_a_stop(text) == []


def test_the_check_for_a_fabricated_review_catches_one():
    """The check above, shown to fail on the sentence it is there to keep out."""
    text = (SHIPPED / "routemark" / "SKILL.md").read_text()
    added = text + ("\n\nTo continue a run you stopped, record a review of it as `fail` with "
                    "`routemark verdict`, then `routemark delegate --after <run id>`.\n")
    assert _told_to_record_a_review_to_continue_a_stop(added)


def test_the_loop_skill_says_a_stopped_run_is_continued_with_an_instruction():
    """F3: the core gives the command with short placeholders; the reference, the full one."""
    core = " ".join((SHIPPED / "routemark" / "SKILL.md").read_text().split())
    assert "routemark delegate --project <dir> --after <run id> --instruction <file>" in core
    text = " ".join((SHIPPED / "routemark" / "REFERENCE.md").read_text().split())
    assert "routemark delegate --project <the project's directory> --after <run id> --instruction" in text
    assert "restart" in text and "relearn" in text


# His "A, all six on the sheet" of 2026-10-13 (the W03 retrospective's point 5a), on DELEG-8 as reworded the
# same day: "pays nothing to relearn" hid that every step of a continued session sends all of it again.
WHAT_DELEG_8_SAYS = "keeps what it has already read, and every step of that session sends all of it again"
THE_STALE_WORDS = ("pays nothing to relearn", "not paid again to relearn", "does not pay again to relearn")


@pytest.mark.parametrize("where", ["routemark/REFERENCE.md", "routemark-opencode/SKILL.md",
                                   "routemark-fix/SKILL.md"])
def test_where_a_continuation_resumes_its_session_the_words_are_deleg_8s(where):
    """Tagged "(DELEG-8)" alone since the founder's yes of 2026-10-19 (ROU-190): an id stays only where a printed
    line of Routemark's shows it, and `delegate --after`'s line shows DELEG-8; none shows DELEG-7."""
    text = " ".join((SHIPPED / where).read_text().split())
    assert text.count(WHAT_DELEG_8_SAYS) == 1, where
    assert "(DELEG-8)" in text[text.index(WHAT_DELEG_8_SAYS):][:len(WHAT_DELEG_8_SAYS) + 20], where
    assert "DELEG-7" not in text, where


@pytest.mark.parametrize("where, words", [
    ("routemark/REFERENCE.md",
     "(DELEG-8). To carry the task on without that session, add `--new-session`: the same copy and the "
     "same task, a new harness session, given the findings and what the last attempt changed; it reads the task "
     "again. Which was taken is on the run as `new_session`. Where the session cannot be continued - a different "
     "harness, a session that is gone - Routemark says why and makes a fresh copy"),
    ("routemark-opencode/SKILL.md",
     "(DELEG-8). With `--new-session` it starts a new session in that same copy instead, given what the "
     "last attempt changed, and is run without `--session`."),
])
def test_where_a_continuation_resumes_its_session_the_new_session_follows_deleg_8s_words(where, words):
    """Track D's proposal of 2026-10-13, applied on top of DELEG-8's words (the founder's A to a new
    session on a continuation): `--new-session` is said straight after the clause."""
    text = " ".join((SHIPPED / where).read_text().split())
    assert f"{WHAT_DELEG_8_SAYS} {words}" in text, where
    # REFERENCE.md says the flag once more, in the budget paragraph: the fourth line a hold returns with
    # (his yes of 2026-10-13, triage 15).
    assert text.count("--new-session") == (2 if where == "routemark/REFERENCE.md" else 1), where


def test_no_shipped_file_says_a_continued_session_costs_nothing_to_relearn():
    said = [(str(path.relative_to(SHIPPED)), stale) for path in SHIPPED.rglob("*.md")
            for stale in THE_STALE_WORDS if stale in " ".join(path.read_text().split())]
    assert not said, said


def test_no_module_says_a_continued_session_is_not_paid_again():
    """The review round of 2026-10-19 (ROU-190): `delegate.py`'s own docstring still said the delegate "is not
    paid again to learn what it already knows (DELEG-8)", wording he took out of DELEG-8 on 2026-10-13."""
    source = SHIPPED.parent
    stale = ("not paid again to learn", *THE_STALE_WORDS)
    said = [(str(path.relative_to(source)), words) for path in source.rglob("*.py")
            for words in stale if words in " ".join(path.read_text().split())]
    assert not said, said


# --- the delegate's own words after a Ctrl-C offer the change of course too -------

CHANGE_OF_COURSE = "To change its course instead: `routemark delegate --project {project} --after {run} --instruction " \
                   '"$INSTRUCTION_FILE"`. $INSTRUCTION_FILE stands for'


def test_the_delegates_closing_words_after_a_ctrl_c_offer_the_change_of_course(running):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said", within=60)
    going.stop()  # SIGINT: a person's Ctrl-C at the delegate in front of them
    going.ended()
    kept = record_of(going.machine, run_id)
    assert "interrupted" in kept, kept
    said = " ".join(going.said().split())
    assert f"routemark judge --run {run_id}" in said, said
    assert CHANGE_OF_COURSE.format(project=kept["project"], run=run_id) in said, said


def _interrupted_account(**more) -> dict:
    return {"run": "20260923-110000-abcdef12", "project": "/a/project", "harness": "opencode",
            "interrupted": AN_INTERRUPTION, **more}


def test_a_stop_by_hand_that_did_work_is_offered_judge_and_the_change_of_course_and_never_abandon():
    """AGENTS.md: a run that did work is offered `routemark judge --run ID` first and never
    `abandon`. `routemark stop` follows that one rule, and so do the delegate's own words
    after a Ctrl-C."""
    from routemark import delegate
    account = _interrupted_account(session="ses_1")
    message, next_action = delegate._what_a_stop_by_hand_says(account)
    assert "stopped by hand" in message and "SIGINT" in message, message
    assert f"routemark judge --run {account['run']}" in next_action
    assert "abandon" not in next_action, next_action
    assert CHANGE_OF_COURSE.format(project="/a/project", run=account["run"]) in next_action, next_action


def test_a_stop_by_hand_that_did_no_work_is_offered_abandon_and_not_judge_or_a_change_of_course():
    from routemark import delegate
    account = _interrupted_account()
    _, next_action = delegate._what_a_stop_by_hand_says(account)
    assert "--instruction" not in next_action, next_action
    assert "routemark judge" not in next_action, next_action
    assert f"routemark abandon --run {account['run']}" in next_action, next_action
    # The place for the command that met it, filled by `cli._as_said` (tests/test_r1004_b1.py).
    assert f"and run {errors.the_same_command()}." in next_action, next_action


@pytest.mark.parametrize("skill", ["routemark/REFERENCE.md", "routemark-fix/SKILL.md"])
def test_the_skills_say_a_ctrl_c_is_a_stop_and_an_instruction_can_go_with_findings(skill):
    """Guidance moves with the fix: both ways of stopping count, and findings do not rule an instruction out."""
    text = " ".join((SHIPPED / skill).read_text().split())
    assert "Ctrl-C at the `routemark delegate`" in text or "Ctrl-C or `kill` at the `routemark delegate`" in text
    assert "`--instruction` may go with a reviewed run's findings" in text or \
        "An instruction can also go with a review's findings" in text


def test_the_steering_section_gives_the_two_ways_of_stopping_as_alternatives_not_a_sequence():
    """Codex 4, round 1: section 5c ran `routemark stop` and then the continuation in one
    block, right after saying a Ctrl-C at the delegate is the other way to stop. After a
    Ctrl-C the run has ended and there is nothing to stop. The two ways are alternatives:
    `routemark stop` only for a run nobody has in front of them, then, after either, the one
    continuation command."""
    text = (SHIPPED / "routemark" / "REFERENCE.md").read_text()  # F3: 5c moved beside the core
    section = text[text.index("### 5c."):text.index("### 5d.")]
    blocks = section.split("```")[1::2]
    assert not [block for block in blocks if "routemark stop" in block and "routemark delegate" in block], blocks
    flat = " ".join(section.split())
    assert "`routemark stop` only for a run nobody has in front of them" in flat, flat
    assert "After either" in flat, flat
