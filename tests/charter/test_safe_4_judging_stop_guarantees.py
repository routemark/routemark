"""SAFE-4's remover, for a stop met while `delegate` judges the run it waited on.

"Credentials do not leak into results, logs or merged work." Since the one-command round (the
founder, 2026-09-30, decision 3) `delegate` judges a run that did work in the same call, and a
Problem or a Refusal the judging raises is put into words and printed from inside that command,
not from the one door `main` prints a stop through. A stop's words name what was typed: DELEG-6's
name the project's directory. A project directory whose name looks like a key must reach the
terminal as the remover leaves it (Codex's round on the build, 2026-09-30: with the remover taken
out of that one place, every test still passed).

Written with its module, in `tests/guarantees/` until the founder accepts it. It drives Routemark
the way a user does -- through its command line, on a pretend machine, against the fake harness --
and nothing here spells a flag, a sentence Routemark prints or a path inside the state home: that
is `tests/support/routemark_driver.py`'s. A harmless witness sits in the same path as the key, so a
search that never read the stop's words cannot answer "not there".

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
WITNESS = "THE-PROJECT-OF-THIS-TEST"


def test_safe_4_a_stop_met_while_judging_names_the_project_through_the_remover(machine):
    machine.install_fake_harness()
    repo = machine.new_repo(name=f"{WITNESS}-{SYNTHETIC_KEY}")
    assert routemark.add_project(machine, repo).returncode == 0
    # The fake delegate writes the project's own file, which the judging refuses (DELEG-6) naming
    # the project's directory. How fake.conf is spelt is the fake harness's business.
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + "writes=routemark.toml\n")

    done = routemark.delegate_said(machine, repo, judging=True)
    assert done.returncode == 0, done.stdout + done.stderr  # the run's own outcome: it did work
    said = done.stdout + done.stderr
    assert WITNESS in said, "the project's directory is not in what was said, so the stop's words were never read"
    assert SYNTHETIC_KEY not in said, "the judging's stop said the project's directory as typed, not through the remover"
