"""SAFE-4's remover, where a bounded wait says what a delegate asked, and where the end of a run does.

"Credentials do not leak into results, logs or merged work." A question a
delegate writes into its ask folder is the delegate's own words, and can hold a
key it was shown. Since the usability round of 2026-10-05 (U4) a wait that
returns at its bound says each question not yet answered, so a Controller is
not told to wait again while its delegate waits on it: a new place the
remover's output is printed (AGENTS.md: a new place is a second copy, and has
its own test and its own mutation row, even when it calls the same function).

Since `0.1.0b25` there is a third place. A sandboxed delegate is told to ask
about a denial and carry on meanwhile, so a run can end with a question nobody
answered, and `delegate` and `wait` say each one when the run has ended, with
the command that carries the run on with the answer. There the question is
read off the run's record, where the bound reads the folder: the second test
here, with its own row.

And a fourth, since the round after the MacBook trial of `0.1.0b25` (the
founder's "U2", 2026-10-09): a run that was STOPPED BY HAND has words of its
own in `wait`, which do not come through the function the end of a run is said
by, and `wait` now says each question nobody answered after them. The third
test here, with its own row.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and nothing here spells a flag,
a sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

A harmless witness rides in the same question as the key, so a search that
never read the wait's words cannot answer "not there".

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

# Built here so no literal sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
WITNESS = "WHICH-OF-THE-TWO-DATABASES"
WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)


def test_safe_4_a_credential_in_a_question_is_not_said_whole_by_a_bounded_wait(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    fake_harness.takes_its_time(machine, asks=f"{WITNESS} {SYNTHETIC_KEY} ?")
    going = routemark.delegating(machine, repo)
    try:
        run_id = going.run_id()
        ended = time.monotonic() + WITHIN
        while not routemark.questions_asked(machine, run_id) and time.monotonic() < ended:
            time.sleep(0.1)
        assert routemark.questions_asked(machine, run_id), "the delegate never asked, so nothing was looked at"

        waited = routemark.wait_said(machine, run_id, "1s")
        shown = waited.stdout + waited.stderr
        assert WITNESS in shown, f"{WITNESS!r} is not in what the wait said, so its question was never read"
        assert SYNTHETIC_KEY not in shown, "a credential in a delegate's question came out of a bounded wait whole"
    finally:
        going.stop()
        going.ended()


def test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_when_its_run_has_ended(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    fake_harness.takes_its_time(machine, asks=f"{WITNESS} {SYNTHETIC_KEY} ?", waits_for_its_answer="1")

    returned = routemark.delegate_said(machine, repo)  # waited on in the foreground, as a Controller does
    run_id = routemark.run_id_said(returned)
    assert run_id is not None, returned.stdout + returned.stderr
    asked = routemark.questions_asked(machine, run_id)
    assert asked and "answered_at" not in asked[0], "no question was left open, so nothing was looked at"
    waited = routemark.wait_said(machine, run_id, "1s")  # and the wait on a run that has ended

    said = {"delegate": returned.stdout + returned.stderr, "wait": waited.stdout + waited.stderr}
    for command, shown in said.items():
        assert WITNESS in shown, f"{WITNESS!r} is not in what `{command}` said at the end, so its question was never read"
    whole = sorted(command for command, shown in said.items() if SYNTHETIC_KEY in shown)
    assert not whole, f"a credential in a delegate's question came out whole at the end of its run, from: {whole}"


def test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_by_a_wait_on_a_run_stopped_by_hand(
        machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    fake_harness.takes_its_time(machine, asks=f"{WITNESS} {SYNTHETIC_KEY} ?")  # and waits a minute for its answer
    going = routemark.delegating(machine, repo)
    try:
        run_id = going.run_id()
        ended = time.monotonic() + WITHIN
        while not routemark.questions_asked(machine, run_id) and time.monotonic() < ended:
            time.sleep(0.1)
        assert routemark.questions_asked(machine, run_id), "the delegate never asked, so nothing was looked at"
        going.stop()  # a person's stop, at the delegation in front of them, while it waits for its answer
        going.ended()
    finally:
        going.kill()
    _, told = routemark.progress(machine, run_id)
    assert told["ended"] and told["interrupted"], "the run was not stopped by hand, so another place was looked at"
    asked = told["questions"]
    assert asked and "answered_at" not in asked[0], "no question was left open, so nothing was looked at"

    waited = routemark.wait_said(machine, run_id, "1s")
    shown = waited.stdout + waited.stderr
    assert WITNESS in shown, (
        f"{WITNESS!r} is not in what the wait said of a run stopped by hand, so its question was never read")
    assert SYNTHETIC_KEY not in shown, (
        "a credential in a delegate's question came out whole from a wait on its run, stopped by hand")
