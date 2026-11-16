"""DELEG-11, the hold: a run past the budget the Controller gave it is held, never killed.

"At the first harness event whose cumulative reported usage, as the adapter reads it, passes the
budget, the harness is stopped the way a person's stop reaches it and the run is held, never
killed: the private copy and the harness's session are kept, the run did work and is judgeable as
it stands, and nothing is deleted. `held` is a fact with a time on the run (the budget, the usage
at the hold, the step), never a status. The command returns with exit 3 and prints, filled in:
`judge`, then "approve more" ..., then "stop with a reason" ... The overshoot is at most one
harness step, and the words say so." (The founder, 2026-10-07, 7 A and his shape; the row his yes
of 2026-10-08.)

The second test is SAFE-4's at the new place a stop is put into words: the hold's words name the
project's directory (in the "approve more" command), and a directory whose name looks like a key
must reach the terminal as the remover leaves it. A harmless witness sits in the same path as the
key, so a search that never read the words cannot answer "not there".

Written with the module, in `tests/guarantees/` until the founder accepts it. It drives Routemark
the way a user does -- through its command line, on a pretend machine, against the fake harness --
and nothing here spells a flag, a sentence Routemark prints or a path inside the state home: that
is `tests/support/routemark_driver.py`'s. Each test is run with its mechanism taken out and watched
to fail on its own assertion; `tests/support/guarantee_mutations.py` holds the two breaks.
"""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

# The fake reports 123 input, 45 output and 0 reasoning tokens a step: 168 fresh tokens each, so a
# budget of 500 is passed at the THIRD step (504). Twelve slow steps give the hold room to land
# before the fake could finish by itself.
A_STEP = 123 + 45
BUDGET = 500
STEPS = 12
SLOW = "0.25"
HELD_AT_STEP = 3

# Built here so no literal sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
ANOTHER_KEY = "sk-" + "Z9y8X7w6V5u4T3s2" * 2
WITNESS = "THE-PROJECT-OF-THIS-TEST"


def _slow_fake(machine, **more):
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + f"steps={STEPS}\nslow={SLOW}\n"
                    + "".join(f"{name}={value}\n" for name, value in more.items()))


def _runs_as_printed(command: str) -> None:
    """A printed command is a line a shell reads whole, and its blanks are variables in double quotes."""
    assert subprocess.run(["sh", "-n"], input=command + "\n", capture_output=True, text=True).returncode == 0, command
    words = shlex.shlex(command, posix=True, punctuation_chars=True)
    words.whitespace_split = True
    assert "<" not in command and ">" not in command, f"angle brackets in a printed command: {command}"
    assert list(words), command


def test_deleg_11_a_run_past_its_budget_is_held_at_the_first_step_past_it_and_everything_is_kept(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    _slow_fake(machine)

    done = routemark.delegate_said(machine, repo, budget=BUDGET)
    said = done.stdout + done.stderr
    run_id = routemark.run_id_said(done)
    assert run_id is not None, f"no run was started: {said}"
    kept = routemark.run_record(machine, run_id)

    # The hold itself: the one mechanism the first mutation row takes out.
    assert "held" in kept, f"the run was not held: it ran to its end (exit {done.returncode}, record {kept})"
    held = kept["held"]
    assert held["budget"] == BUDGET, held
    assert held["step"] == HELD_AT_STEP, f"held at the wrong step: {held}"
    assert held["usage"]["steps"] == HELD_AT_STEP, held
    assert held["usage"]["input"] + held["usage"]["output"] == A_STEP * HELD_AT_STEP, held
    assert held["at"], "the hold is a fact with a time"
    assert "interrupted" not in kept, "a hold is not a person's stop, and is not recorded as one"
    assert kept["ended"], "the record did not end"
    # Exit 3, as a bounded wait that returns has it: the run is not over at Routemark's word.
    assert done.returncode == 3, said
    # The overshoot is one step at most: the harness was stopped at the first step past the budget
    # and emitted no further step. The facts read once off its words agree.
    log = routemark.kept_log(machine, run_id)
    assert log.count('"step_finish"') == HELD_AT_STEP, f"the harness went on after the hold:\n{log}"
    assert kept["usage"]["steps"] == HELD_AT_STEP, kept["usage"]
    assert kept["exit_code"] < 0, kept  # the signal's, as the fact it is
    # Nothing is deleted: the copy stands with what the delegate wrote, and the session is kept.
    copy = Path(kept["copy"])
    assert copy.is_dir(), "the hold took the private copy away"
    assert (copy / "delegate-output.txt").read_text().strip(), "the delegate's work is not in the copy"
    assert kept["session"], "the harness's session is not on the record"
    assert kept["session"] in routemark.harness_sessions(machine), "the harness's session was deleted"
    # The words: judge, approve more, stop with a reason, each filled in, and the overshoot said.
    judge = f"routemark judge --run {run_id}"
    approve = f'routemark delegate --project {shlex.quote(str(repo))} --after {run_id} --budget "$NEW_BUDGET"'
    attribute = f'routemark attribute --run {run_id} "$WHOSE" --reason "$WHY"'
    abandon = f"routemark abandon --run {run_id}"
    for command in (judge, approve, attribute, abandon):
        assert command in said, f"not in the hold's words: {command}\n{said}"
        _runs_as_printed(command)
    assert said.index(judge) < said.index(approve) < said.index(attribute) < said.index(abandon), said
    assert "$NEW_BUDGET" in said and "at most one harness step" in said, said
    assert f"budget of {BUDGET}" in said and f"{A_STEP * HELD_AT_STEP} tokens" in said, said
    assert "this attempt's" in said, said
    # A held run is judgeable as it stands, and nothing of the hold says otherwise.
    judged, _ = routemark.judge(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr


def test_safe_4_the_holds_words_name_the_project_through_the_remover(machine):
    machine.install_fake_harness()
    repo = machine.new_repo(name=f"{WITNESS}-{SYNTHETIC_KEY}")
    assert routemark.add_project(machine, repo).returncode == 0
    _slow_fake(machine, final=f"I used {ANOTHER_KEY} there")

    done = routemark.delegate_said(machine, repo, budget=BUDGET)
    said = done.stdout + done.stderr
    assert done.returncode == 3, said  # held: the words below are the hold's
    assert WITNESS in said, "the project's directory is not in what was said, so the hold's words were never read"
    assert SYNTHETIC_KEY not in said, "the hold's words said the project's directory as typed, not through the remover"
    assert ANOTHER_KEY not in said, "the harness's own words reached the terminal with a value in them"
    kept = routemark.run_record(machine, routemark.run_id_said(done))
    assert ANOTHER_KEY not in json.dumps(kept), "the record keeps the harness's value"
