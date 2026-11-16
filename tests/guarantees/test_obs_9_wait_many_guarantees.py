"""OBS-9 and OBS-4, a wait on several runs (ROU-198, the founder's A of 2026-10-24): "routemark wait takes
--run more than once and returns on the first that needs the Controller."

What it answers (the MacBook, 2026-10-23, 0.1.0b48): a Codex Desktop Controller ran two delegations at once
and held a foreground wait on one of them, cell after cell; the other ended at 04:04 UTC and was judged at
04:46. A wait on both returns for whichever needs the Controller first, which is what ends a one-run wait:
its end, its process gone, or a question of its delegate's that no earlier return printed.

Written with its module, in `tests/guarantees/` until the founder accepts it. It drives Routemark the way a
user does -- through its command line, on a pretend machine, against the fake harness -- and nothing here
spells a flag, a sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s. The question is written into the run's ask folder by the test, as the
contract tells a delegate to write one, so that which run asked, and when, is certain.

Run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds that break.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

WITHIN = 60  # a bound on waiting that asserts nothing about speed (CLAUDE.md)
# Half of what the driver lets one command take, so a wait that ran to it fails on this file's own assertion.
LONG = "30s"
QUESTION = "Which of the two databases should the importer write to?"


def _two_runs_held_going(machine):
    """Two delegations in the background on one project, whose harnesses keep running while the hold is there."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    hold = machine.tmp / "hold"
    hold.write_text("while this is here the harnesses keep running\n")
    fake_harness.takes_its_time(machine, while_this_is_there=hold)
    started = [routemark.delegating(machine, repo), routemark.delegating(machine, repo)]
    run_ids = [going.run_id() for going in started]
    ended = time.monotonic() + WITHIN
    for run_id in run_ids:
        while not (routemark.progress(machine, run_id)[1] or {}).get("alive") and time.monotonic() < ended:
            time.sleep(0.1)
        assert (routemark.progress(machine, run_id)[1] or {}).get("alive"), (
            "a run was never going, so nothing waited on two")
    return started, sorted(run_ids)


def _let_go(machine, started):
    (machine.tmp / "hold").unlink(missing_ok=True)
    for going in started:
        going.kill()


def test_obs_9_a_wait_on_two_runs_returns_for_the_one_that_needs_the_controller_though_it_was_named_second(
        machine):
    started, (first, second) = _two_runs_held_going(machine)
    try:
        routemark.a_question_from_its_delegate(machine, second, QUESTION)
        began = time.monotonic()
        waited = routemark.a_wait_on_several(machine, [first, second], LONG)
        took = time.monotonic() - began

        assert routemark.returned_for_a_question_of(waited, second), (
            f"a wait on two runs did not return for the run whose delegate asked a question, named second: it "
            f"took {took:.1f}s of its {LONG} and said:\n" + waited.stdout + waited.stderr)
        assert QUESTION in waited.stdout, waited.stdout
    finally:
        _let_go(machine, started)
