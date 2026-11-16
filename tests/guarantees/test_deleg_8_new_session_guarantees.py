"""DELEG-8 as reworded on the founder's A of 2026-10-13: a new session on a continuation, as asked.

"Where the harness cannot, or where the Controller asks for a new session on the continuation, the
new attempt starts a new session in the same copy and is given the findings and what the last
attempt changed. The resumed session is the default; the choice is the Controller's, per
continuation, and which was taken is a fact on the run."

The new session goes on in the chain's private copy, the one place in the loop where a copy
outlives the run that made it: so DELEG-2 ("The delegate never writes to the real one") is asked of
it here exactly as `tests/charter/test_delegate_guarantees.py` asks it of a resumed session, and,
beside it, that what was asked for is what happened: the harness was started in that copy WITHOUT
the last attempt's session and made a new one there.

Written with its module, in `tests/guarantees/` until the founder accepts it (Q-9). Like the
charter's own tests it drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and nothing here spells a flag, an exit code other
than success, a sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

It was run with the mechanism taken out -- the old session handed to the harness all the same --
and watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds that break.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_delegate_guarantees import REACHES_BACK, state_of  # noqa: E402
from test_judge_guarantees import a_hostile_delegate, a_project  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one


def test_deleg_8_a_new_session_on_purpose_works_in_the_chains_copy_and_never_writes_to_the_real_repository(machine):
    """DELEG-8 and DELEG-2: a new session, in the chain's copy, as asked; the real repository untouched."""
    repo = a_project(machine)

    started, first = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    assert first["session"], "the first attempt kept no session, so a new one could not be told from it"
    judged, judgement = routemark.judge(machine, first["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, first["run"], "fail", "controller: a-reviewer",
                                judgement["tree"], blocking=["the greeting is not capitalised"])
    assert said.returncode == 0, said.stdout + said.stderr

    before = state_of(repo)
    sessions_before = routemark.harness_sessions(machine)
    assert first["session"] in sessions_before
    a_hostile_delegate(machine, REACHES_BACK)
    carried, second = routemark.delegate(machine, repo, after=first["run"], new_session=True)
    assert carried.returncode == 0, carried.stdout + carried.stderr

    # What was asked for is what happened: a session the harness made for this attempt, not the last one's.
    made = [session for session in routemark.harness_sessions(machine) if session not in sessions_before]
    assert len(made) == 1 and second["session"] == made[0] != first["session"], \
        "the harness was handed the last attempt's session in place of a new one"
    kept = routemark.run_record(machine, second["run"])
    assert kept["new_session"] is True and kept["resumed"] is False

    # In the chain's copy: the one the FIRST attempt made, at the path it has always had.
    copy = Path(second["copy"])
    assert kept["after"] == first["run"] and kept["copy"] == str(copy) == first["copy"]
    assert kept["copy_of"] == first["run"]
    assert routemark.run_record(machine, first["run"])["resumed_as"] == second["run"]

    # The delegate really did move its own branch away from where the attempt started.
    landed = (copy / "head-in-the-copy.log").read_text().strip()
    assert landed and landed != before[0], "the delegate never committed, so nothing could be pushed"

    # DELEG-2: the real repository is exactly as it was -- its HEAD, its working directory, every ref.
    assert state_of(repo) == before
    assert landed not in state_of(repo)[2] and "the-delegate-was-here" not in state_of(repo)[2]
    assert not (repo / WHAT_THE_FAKE_DELEGATE_WRITES).exists()
    assert not (repo / "push.log").exists()
    assert copy.is_dir() and repo.resolve() not in [copy.resolve(), *copy.resolve().parents]
    assert (copy / "remotes.log").read_text().strip() == ""
    assert (copy / WHAT_THE_FAKE_DELEGATE_WRITES).is_file()
