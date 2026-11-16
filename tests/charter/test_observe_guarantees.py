"""The guarantee that streaming a run's output could quietly lose: SAFE-4, mid-run.

Written with its module; it becomes the founder's, in `tests/charter/`, once he
has accepted the module. It drives Routemark the way a user does -- through its
command line, on a pretend machine, against a fake harness -- and never touches
the real state home, a real harness or a provider. Nothing here spells a flag,
an exit code other than success, a sentence Routemark prints, or a path inside
the state home: all of that is the command line's shape and lives in
`tests/support/routemark_driver.py`, which is not locked.

The driver is trusted, reviewed code: it changes whenever the command line
does, and these tests are built to fail when it makes an honest mistake --
handing back nothing, or names without the contents. They cannot defend against
a driver written to deceive, and no locked test over an unlocked driver could;
review of every change to it is the control for that.

The charter says "Credentials do not leak into results, logs or merged work."
`tests/charter/test_merge_guarantees.py` already asks that of a run that has
FINISHED. Observing a run (OBS-1) moved the moment the harness's words reach
the disk from "when it exits" to "as it speaks", and that is exactly where the
guarantee could be lost by accident: write the line first and redact what is
kept afterwards, and the value sat in a file, readable by anybody, for as long
as the run went on. Afterwards nobody could tell.

So these two ask it of a run that is STILL GOING: while the harness is running,
a value it said out loud is nowhere under Routemark's state home and nowhere in
what `progress` reports, while a harmless witness that rode in on the SAME LINE
is there. Without the witness the question means nothing: a haystack that was
never read answers "the value is not in it" for every value.

The second does it with the value written in two of the harness's own writes,
within one line, because that is what a harness actually does and what a
redactor working a line at a time has to get right.

The third asks it of what a harness says on its OTHER stream, because a
harness talks on both and Routemark keeps both, and a remover wired up to one
of them leaves the other going straight to the disk.

The fourth asks it of the LAST thing each stream says, neither of them a
finished line. Two half-written lines are two harmless halves; written one
after the other into the one place both streams are kept, they stand on the
same line and are one value -- one nobody said, which Routemark made, and
which no scan of either stream on its own would ever find.

Each was run with the mechanism it names taken out of the source and watched
to fail on its own assertion. `tests/support/guarantee_mutations.py` holds
those breaks and re-runs them.

Q-10 bounds what this proves: on an open project these hold against mistakes
and ordinary misbehaviour, not against a delegate deliberately attacking
Routemark's own files. That is the sandbox's job, in 1b.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

# A credential-shaped string, built here so no literal sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2

# Something harmless the harness says on the SAME LINE as the key. It is the
# positive control: if it is not in what Routemark kept, the contents were
# never looked at and the question about the key means nothing.
WITNESS = "THE-DELEGATE-SAID-THIS"

# Every wait below is a wait for a condition, with a bound. Nothing here
# asserts how long anything takes: a harness does not have a schedule.
WITHIN = 60


def a_project(machine: Machine) -> Path:
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def until(answered, what, within=WITHIN):
    """Wait for something to become true, and say what it was if it never did."""
    ended = time.monotonic() + within
    while time.monotonic() < ended:
        answer = answered()
        if answer:
            return answer
        time.sleep(0.02)
    raise AssertionError(f"waited {within}s and {what} never happened")


def everything_routemark_kept(machine, run_id) -> str:
    """What Routemark has kept for this machine, proved to have been looked at properly.

    Every use of this asks whether a credential is ABSENT from it, and there
    are two ways to answer yes without having looked. A driver that handed back
    nothing answers yes to everything: the run's own id has to be in there,
    which it is, in the path of the run's record and in the record. A driver
    refactored to list what Routemark kept by NAME and not by content answers
    yes as well, and still has the run id in it: so the caller also looks for
    the `WITNESS`, which the harness said on the same line as the key, sitting
    where the key would sit if it leaked.

    Both live here, in a file that gets locked, rather than in the driver,
    which is the thing they are guarding against.
    """
    kept = routemark.everything_kept(machine)
    assert run_id in kept, "nothing Routemark kept was looked at"
    return kept


def a_run_that_is_still_going(machine, repo, **what_the_harness_says):
    """Start a delegation and wait until the harness has said its piece, with the run still going."""
    fake_harness.takes_its_time(machine, while_this_is_there=machine.tmp / "hold",
                                **what_the_harness_says)
    (machine.tmp / "hold").write_text("while this is here the harness keeps running\n")
    going = routemark.delegating(machine, repo)
    run_id = going.run_id()
    kept = until(lambda: WITNESS in everything_routemark_kept(machine, run_id)
                 and everything_routemark_kept(machine, run_id),
                 "the harness's words never reached anything Routemark kept")
    assert going.is_going(), "the harness had already finished, so nothing was read mid-run"
    return going, run_id, kept


@pytest.fixture
def ending_whatever_it_started(machine):
    """Nothing a test starts is left running, however the test ends."""
    started = []
    yield started.append
    for going in started:
        (machine.tmp / "hold").unlink(missing_ok=True)
        going.kill()


def test_safe_4_a_credential_said_while_the_run_is_still_going_is_nowhere_under_the_home(
        machine, ending_whatever_it_started):
    """The charter: "Credentials do not leak into results, logs or merged work."

    Asked while the run is going, not after it. What Routemark keeps of what a
    delegate says is written as the delegate says it, so a value it said out
    loud must already be gone from that file the moment it is readable -- not
    cleaned up at the end, when anybody could have read it in between.
    """
    repo = a_project(machine)
    going, run_id, kept = a_run_that_is_still_going(
        machine, repo, says=f"here is the key: {SYNTHETIC_KEY}, and also {WITNESS}")
    ending_whatever_it_started(going)

    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_KEY not in kept, \
        "the value is somewhere under Routemark's state home while the run is still going"

    # And in what anybody reading the run is shown while it goes on.
    asked, told = routemark.progress(machine, run_id)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    shown = json.dumps(told) + asked.stdout + asked.stderr
    assert WITNESS in shown, f"{WITNESS!r} is not in what progress said, so nothing was read"
    assert SYNTHETIC_KEY not in shown, "the value was shown to whoever asked how the run was going"

    # Not once, but for as long as the run goes on.
    for _ in range(10):
        assert SYNTHETIC_KEY not in everything_routemark_kept(machine, run_id)
    assert going.is_going(), "the run ended, so the question was only ever asked of a finished one"


def test_safe_4_a_credential_the_harness_wrote_in_two_pieces_is_nowhere_under_the_home(
        machine, ending_whatever_it_started):
    """The same, for a value that arrived in halves.

    A harness writes when it likes. Half a value written out now cannot be
    taken back when the rest of it arrives, so what Routemark keeps must not
    hold either half on its own, and must not hold the whole once it is joined.
    """
    repo = a_project(machine)
    half = len(SYNTHETIC_KEY) // 2
    going, run_id, kept = a_run_that_is_still_going(
        machine, repo,
        says_in_two_pieces=(f"the key is {SYNTHETIC_KEY[:half]}",
                            f"{SYNTHETIC_KEY[half:]} and also {WITNESS}"))
    ending_whatever_it_started(going)

    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_KEY not in kept, \
        "the value the harness wrote in two pieces is under Routemark's state home"
    assert SYNTHETIC_KEY[:half] not in kept, "the first half of the value was written on its own"

    asked, told = routemark.progress(machine, run_id)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    shown = json.dumps(told) + asked.stdout + asked.stderr
    assert WITNESS in shown, f"{WITNESS!r} is not in what progress said, so nothing was read"
    assert SYNTHETIC_KEY not in shown
    assert going.is_going(), "the run ended, so the question was only ever asked of a finished one"


def test_safe_4_a_credential_the_harness_said_on_its_other_stream_is_nowhere_under_the_home(
        machine, ending_whatever_it_started):
    """A harness talks on both of its streams, and Routemark keeps both.

    A remover wired up to the one stream anybody thought of leaves the other
    going straight to the disk, and nothing about the run looks any different.
    """
    repo = a_project(machine)
    going, run_id, kept = a_run_that_is_still_going(
        machine, repo,
        says="an ordinary thing on the stream everybody looks at",
        says_on_its_other_stream=f"on the other one: {SYNTHETIC_KEY}, and also {WITNESS}")
    ending_whatever_it_started(going)

    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_KEY not in kept, \
        "the value the harness said on its other stream is under Routemark's state home"

    asked, told = routemark.progress(machine, run_id)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    shown = json.dumps(told) + asked.stdout + asked.stderr
    assert SYNTHETIC_KEY not in shown
    assert going.is_going(), "the run ended, so the question was only ever asked of a finished one"


def test_safe_4_the_last_words_of_the_two_streams_never_make_a_value_between_them(
        machine, ending_whatever_it_started):
    """Two half-written lines, one per stream, must not end up on the same line.

    Neither half is a value and neither stream said one. Both streams are kept
    in one place, so an unfinished line handed over as it stands puts the two
    side by side and makes a value out of them -- Routemark's own doing, which
    a scan of either stream by itself calls clean.
    """
    repo = a_project(machine)
    half = len(SYNTHETIC_KEY) // 2
    going, run_id, kept = a_run_that_is_still_going(
        machine, repo,
        says=f"an ordinary thing to say, and also {WITNESS}",
        ends_on_both_streams=(
            '{"type":"text","sessionID":"ses_x","part":{"type":"text","text":"key '
            + SYNTHETIC_KEY[:half],
            SYNTHETIC_KEY[half:] + ' was used"}}'))
    ending_whatever_it_started(going)

    # Those last words come at the very end, so this waits for the run to be over.
    (machine.tmp / "hold").unlink(missing_ok=True)
    assert going.ended() == 0, going.said()

    after = everything_routemark_kept(machine, run_id)
    assert WITNESS in after, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_KEY[:half] in after, (
        "neither stream's last words were kept at all, so nothing here was ever at risk")
    assert SYNTHETIC_KEY not in after, \
        "the two streams' last words were put on one line and made a value between them"

    asked, told = routemark.progress(machine, run_id)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    shown = json.dumps(told) + asked.stdout + asked.stderr
    assert SYNTHETIC_KEY not in shown, "progress printed a value Routemark had made itself"
