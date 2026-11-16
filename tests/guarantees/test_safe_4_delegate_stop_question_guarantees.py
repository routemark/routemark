"""SAFE-4's remover, where `delegate`'s own closing words after a stop by hand, or a hold, say a question.

"Credentials do not leak into results, logs or merged work." A question a
delegate writes into its ask folder is the delegate's own words, and can hold a
key it was shown. `routemark wait` and `routemark progress` have said each
question nobody answered since `0.1.0b25`; the parked row of 2026-10-09 said
`delegate`'s own closing words after a stop by hand, or a hold at its budget,
did not. The speed round of 2026-10-14 (the founder's 4 B) closed it: those
words now carry each question nobody answered, a line each, through the same
builder `wait` says them by (`waiting.unanswered_said`). They leave through the
one place a stop is put into words (`cli._as_said`), so this is a NEW place a
delegate's words are printed (AGENTS.md: a new place is a second copy, and has
its own test and its own mutation row, even when it calls the same function).

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and nothing here spells a flag,
a sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

A harmless witness rides in the same question as the key, so a search that
never read the delegate's words cannot answer "not there".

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

# The fake reports 123 input, 45 output and 0 reasoning tokens a step: 168 fresh tokens each, so a
# budget of 500 is passed at the THIRD step (504). Twelve slow steps give the hold room to land
# before the fake could finish by itself (`tests/charter/test_deleg_11_hold_guarantees.py`).
BUDGET = 500
STEPS = 12


def test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_by_delegate_after_a_stop_by_hand(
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

    shown = going.said()  # `delegate`'s own closing words, as the person who stopped it reads them
    assert WITNESS in shown, (
        f"{WITNESS!r} is not in what `delegate` said after the stop by hand, so its question was never read")
    assert SYNTHETIC_KEY not in shown, (
        "a credential in a delegate's question came out whole from `delegate`'s own words after a stop by hand")


def test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_by_delegate_after_a_hold(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    # The fake asks first and waits a second for its answer, then works on: twelve slow steps, and the
    # budget is passed at the third, with the question still open.
    fake_harness.takes_its_time(machine, seconds="0.25", asks=f"{WITNESS} {SYNTHETIC_KEY} ?", waits_for_its_answer="1")
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + f"steps={STEPS}\n")

    done = routemark.delegate_said(machine, repo, budget=BUDGET)  # waited on in the foreground, as a Controller does
    shown = done.stdout + done.stderr
    assert done.returncode == 3, shown  # held: the words below are the hold's
    run_id = routemark.run_id_said(done)
    assert run_id is not None, shown
    _, told = routemark.progress(machine, run_id)
    assert told["ended"] and told["held"], "the run was not held at its budget, so another place was looked at"
    asked = told["questions"]
    assert asked and "answered_at" not in asked[0], "no question was left open, so nothing was looked at"

    assert WITNESS in shown, (
        f"{WITNESS!r} is not in what `delegate` said after the hold, so its question was never read")
    assert SYNTHETIC_KEY not in shown, (
        "a credential in a delegate's question came out whole from `delegate`'s own words after a hold")
