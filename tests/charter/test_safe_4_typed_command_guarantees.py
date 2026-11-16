"""SAFE-4's remover, for the command a stop prints again.

"Credentials do not leak into results, logs or merged work." Since the overnight of 2026-10-03 (track
X, the founder's rule that every stop gives the exact command) a stop that says "run the same command
again" prints that command, filled in from the command line as typed. A key pasted into the wrong
flag is something that was typed, and the command line is now put into words where it never was
before: in the one place a stop is put into words (`cli._as_said`), through the remover there and
through the one that decides whether the line is shown as runnable.

Written with its module, in `tests/guarantees/` until the founder accepts it. It drives Routemark
the way a user does -- through its command line, on a pretend machine, against the fake harness --
and nothing here spells a flag, a sentence Routemark prints or a path inside the state home: that
is `tests/support/routemark_driver.py`'s. A harmless witness sits in the same typed value as the
key, so a search that never read the command printed again cannot answer "not there".

Run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds that break.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

# Built here so no literal sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
WITNESS = "THE-CONTROLLER-OF-THIS-TEST"


def test_safe_4_the_command_a_stop_prints_again_goes_through_the_remover(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    # A bound on the waiting with no launcher here is a loud, retryable stop that prints the same
    # command without the bound. The key is typed where the Controller's name belongs.
    done = routemark.delegate_said(machine, repo, controller=f"{WITNESS}-{SYNTHETIC_KEY}", wait_up_to="9m")
    assert routemark.problem(done), done.stdout + done.stderr
    said = done.stdout + done.stderr
    assert WITNESS in said, "the Controller's name is not in what was said, so the command printed again was never read"
    assert SYNTHETIC_KEY not in said, "the command printed again said what was typed, not through the remover"
