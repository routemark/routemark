"""OBS-4 and DELEG-11, the wait that misses a question (the founder's A of 2026-10-13).

What he was shown and said A to: "a wait also returns at once for a question that is open and that
no earlier return has printed. The asking command marks a question as printed when it prints it;
the watcher only reads that mark. A question you chose not to answer is therefore printed once and
does not make every later wait return again. A guarantee test and a mutation row go with it."

What it answers is W03's question 2 (`docs/reviews/w03-retrospective-2026-10-13/TRIAGE.md`, section
2): asked three seconds after one `wait --wait-up-to 9m` returned at its bound and three seconds
before the next began, it was first printed when that next wait reached its bound, nine minutes
later, long after its delegate had stopped waiting for an answer. A wait then returned only for a
question that was new since it began.

The mark is Routemark's own file beside the run's record. A link standing in its place is not
followed: it is read as no mark at all, so the wait returns for every open question, which is what
the first wait on a run does.

Written with its module, in `tests/guarantees/` until the founder accepts it. It drives Routemark
the way a user does -- through its command line, on a pretend machine, against the fake harness --
and nothing here spells a flag, a sentence Routemark prints or a path inside the state home: that
is `tests/support/routemark_driver.py`'s. The question is written into the run's ask folder by the
test, as the contract tells a delegate to write one, because its moment against two waits must be
certain: the fake delegate asks when it likes.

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

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
# A wait that should return for a question at once is given this long: half of what the driver lets
# one command take, so a wait that ran to it fails on this file's own assertion and not the driver's.
LONG = "30s"
QUESTION = "Which of the two databases should the importer write to?"


def _a_run_held_going(machine):
    """A delegation in the background whose harness keeps running while the hold file is there."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    hold = machine.tmp / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    fake_harness.takes_its_time(machine, while_this_is_there=hold)
    going = routemark.delegating(machine, repo)
    run_id = going.run_id()
    ended = time.monotonic() + WITHIN
    while not (routemark.progress(machine, run_id)[1] or {}).get("alive") and time.monotonic() < ended:
        time.sleep(0.1)
    assert (routemark.progress(machine, run_id)[1] or {}).get("alive"), "the run was never going, so nothing waited"
    return going, run_id


def _let_go(machine, going):
    (machine.tmp / "hold").unlink(missing_ok=True)
    going.kill()


def _timed_wait(machine, run_id, up_to):
    began = time.monotonic()
    done = routemark.wait_said(machine, run_id, up_to)
    return done, time.monotonic() - began


def test_obs_4_a_question_asked_between_two_waits_is_printed_by_the_next_wait_at_once(machine):
    going, run_id = _a_run_held_going(machine)
    try:
        first = routemark.wait_said(machine, run_id, "1s")
        assert routemark.ran_to_its_bound(first, "1s"), (
            "the first wait did not run to its bound with nothing asked, so nothing came between two waits:\n"
            + first.stdout + first.stderr)

        routemark.a_question_from_its_delegate(machine, run_id, QUESTION)  # after one wait, before the next
        nxt, took = _timed_wait(machine, run_id, LONG)

        assert routemark.returned_for_a_question(nxt), (
            f"a question asked between two waits was not printed by the next wait at once: it took {took:.1f}s "
            f"of its {LONG} and said:\n" + nxt.stdout + nxt.stderr)
        assert QUESTION in nxt.stdout, nxt.stdout
    finally:
        _let_go(machine, going)


def test_obs_4_a_question_printed_and_left_unanswered_does_not_end_the_next_wait(machine):
    going, run_id = _a_run_held_going(machine)
    try:
        routemark.a_question_from_its_delegate(machine, run_id, QUESTION)
        printed = routemark.wait_said(machine, run_id, LONG)
        assert routemark.returned_for_a_question(printed) and QUESTION in printed.stdout, (
            "the first wait did not print the question, so nothing was printed to be left unanswered:\n"
            + printed.stdout + printed.stderr)

        nxt = routemark.wait_said(machine, run_id, "2s")  # the Controller chose not to answer, and waits again

        assert routemark.ran_to_its_bound(nxt, "2s"), (
            "a question already printed by a wait, and left unanswered, ended the next wait again:\n"
            + nxt.stdout + nxt.stderr)
        assert routemark.said_nothing_new(nxt), nxt.stdout
        assert QUESTION in nxt.stdout, "the question still open was not said at the bound"
    finally:
        _let_go(machine, going)


def test_obs_4_a_link_in_the_place_of_the_mark_is_not_followed(machine):
    going, run_id = _a_run_held_going(machine)
    try:
        routemark.a_question_from_its_delegate(machine, run_id, QUESTION)
        # A file outside the home that claims question 1 has been printed, and a link to it where the
        # mark is kept: read through, it would keep the wait from returning for the question.
        outside = machine.tmp / "outside-the-home" / "planted-mark.json"
        outside.parent.mkdir(parents=True, exist_ok=True)
        outside.write_text("[1]\n")
        routemark.where_a_wait_keeps_what_it_printed(machine, run_id).symlink_to(outside)

        waited, took = _timed_wait(machine, run_id, LONG)

        assert routemark.returned_for_a_question(waited), (
            f"a link standing where the mark is kept was read through: the wait took {took:.1f}s of its {LONG} and "
            "said:\n" + waited.stdout + waited.stderr)
        assert outside.read_text() == "[1]\n", "the wait wrote through the link, into a file outside the home"
    finally:
        _let_go(machine, going)
