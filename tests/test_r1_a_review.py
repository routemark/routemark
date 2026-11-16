"""Adversarial review of Track A, round 1 (DELEG-8: a continuation carries a stated reason).

Each test here failed on the track's tree (351f3c5) and says what it found. Triaged
in round 1 and fixed; the one about the item-5 skill check's wording (R1-A-3) was
taken out of the suite after Codex's review, as asking for something no requirement
does, and is parked with its reproduction.
"""

from __future__ import annotations

import os

import pytest

from routemark import cli
from routemark.errors import Problem
from test_continuation_reason import instruction_file  # noqa: F401  (helper)
from test_delegate import again, edit_record, go, ready, record_of  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_progress import (  # noqa: F401
    facts,
    fake_conf,
    only_where_processes_can_be_looked_at,
    running,
    until,
)
from test_project import repo  # noqa: F401  (fixture)


# --- R1-A-1: a run a person stopped with Ctrl-C is told it "was not stopped by hand" -------------
#
# The loop skill's section 6 names two ways for a person to stop a run: Ctrl-C (or `kill`) at the
# `routemark delegate` in front of them, and `routemark stop`. The delegate's own closing words
# after a Ctrl-C say "Run X was stopped by hand at ...". Only `routemark stop` writes `stopped`, so
# the gate then answers the Controller, who follows the skill's "A run stopped to change its course
# is carried on" paragraph, with "Run X was not stopped by hand" -- and its next step is the
# capture-and-`routemark verdict ... fail` instruction: the very fabricated-review path this track
# exists to close.


def test_a_run_stopped_with_ctrl_c_is_not_told_it_was_not_stopped_by_hand(running, capsys):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    # A person's Ctrl-C comes with a terminal in front of them (the founder's decision A, 2026-09-26).
    going, run_id = running(slow="0.05", midrun="part of the way", at_a_terminal=True)
    machine = going.machine
    until(lambda: facts(machine, run_id)["since_last_said"] is not None, "nothing was ever said", within=60)
    going.stop()  # SIGINT: a person's Ctrl-C at the delegate in front of them
    going.ended()
    delegate_said = "".join(going._out) + "".join(going._err)
    kept = record_of(machine, run_id)
    assert "interrupted" in kept and "stopped" not in kept, "not the shape this test is about"
    assert "stopped by hand" in delegate_said, "the delegate no longer calls a Ctrl-C a stop by hand"

    (machine / "hold").unlink(missing_ok=True)
    fake_conf(machine)
    capsys.readouterr()
    # --no-judge: what is asked here is whether a Problem steers to a review, and a judgement made by
    # default ends by naming `routemark verdict` for a fail, as `judge` itself does.
    code = cli.main(["delegate", "--project", kept["project"], "--after", run_id,
                     "--instruction", str(instruction_file(machine)), "--no-judge"])
    captured = capsys.readouterr()
    said = captured.out + captured.err
    assert "not stopped by hand" not in said.lower(), (
        "Routemark told the delegate's user the run was stopped by hand, then told the Controller "
        f"it was not:\n{said}")
    assert "routemark verdict" not in said, (
        "a Ctrl-C'd run given a new instruction is steered to record a review to get it through:\n" + said)
    assert code == 0, f"the continuation of a Ctrl-C'd run with an instruction did not go through:\n{said}"
    continued = [record for record in (record_of(machine, path.name)
                                       for path in (machine / "state" / "runs").iterdir())
                 if record.get("after") == run_id]
    assert len(continued) == 1 and "interrupted" in continued[0]["continued_because"], continued


def test_a_ctrl_c_run_given_no_instruction_is_not_steered_to_a_fabricated_review(ready):
    """The same record shape, without an instruction: the old 'no review' answer, now also 'not stopped'."""
    machine, _ = ready
    first, _ = go(ready)
    edit_record(machine, first["run"], interrupted={"at": "2026-09-23T10:00:00+00:00", "by": "SIGINT"})
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert "not stopped by hand" not in raised.value.message.lower(), raised.value.message
