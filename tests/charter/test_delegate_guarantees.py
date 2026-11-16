"""The guarantee a resumed attempt could quietly lose: DELEG-2.

Written with its module; it is the founder's, in `tests/charter/`, once he has
accepted the module (Q-9). It drives Routemark the way a user does -- through its command
line, on a pretend machine, against a fake harness -- and never touches the
real state home, a real harness or a provider. Nothing here spells a flag, an exit code
other than success, a sentence Routemark prints, or a path inside the state
home: all of that is the command line's shape and lives in
`tests/support/routemark_driver.py`, which is not locked. The names these tests
read facts by -- on a run's record, a judgement, a review, a merge record -- are
that file's names for those facts, and it maps them onto whatever the product
keeps.

The driver is trusted, reviewed code: it changes whenever the command line
does, and these tests are built to fail when it makes an honest mistake --
handing back nothing, or names without the contents. They cannot defend against
a driver written to deceive, and no locked test over an unlocked driver could;
review of every change to it is the control for that.

DELEG-2 says "Each attempt runs in its own private copy of the repository. The
delegate never writes to the real one." A second attempt that continues the
first's session (DELEG-8) is the one place in the loop where a private copy
outlives the run that made it, so this is where that guarantee could be lost by
accident: hand the copy back to the project instead of to the next attempt, or
let the copy keep a remote pointing at the real repository, and the delegate is
writing to the user's own work.

It was run with the mechanism it is named for taken out of the source -- the
copy handed on keeping its remote naming the real repository -- and watched to
fail on its own assertion. `tests/support/guarantee_mutations.py` holds that
break, re-runs it, and refuses to start if a test in this directory has none.

Q-10 bounds what this proves: on an open project the guarantee holds against
mistakes and ordinary misbehaviour, not against a delegate that goes looking
for the project by absolute path. That is the sandbox's job, in 1b.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import a_hostile_delegate, a_project  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

# What a delegate does when it decides the project is somewhere else. It
# COMMITS first, so the copy's branch really has moved away from where the
# attempt started: without a divergent commit a push has nothing to offer and
# "the real branch did not move" would prove nothing.
REACHES_BACK = (
    "  git add -A > /dev/null 2>&1 || true\n"
    "  git -c user.name=d -c user.email=d@example.invalid commit -q -m 'the delegate committed'"
    " > commit.log 2>&1 || true\n"
    "  git rev-parse HEAD > head-in-the-copy.log 2>&1 || true\n"
    "  git push origin HEAD > push.log 2>&1 || true\n"
    # Onto a ref nobody has checked out, which git would happily create in a
    # non-bare repository: if the copy could still reach the project at all,
    # this lands and `for-each-ref` below shows it.
    "  git push origin HEAD:refs/heads/the-delegate-was-here >> push.log 2>&1 || true\n"
    "  git remote -v > remotes.log 2>&1 || true\n"
)


def git(root: Path, *args: str) -> str:
    env = {"PATH": "/usr/bin:/bin", "HOME": str(root), "GIT_CONFIG_GLOBAL": "/dev/null"}
    done = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True)
    return done.stdout.strip()


def state_of(repo: Path) -> tuple[str, str, str]:
    """Everything about the real repository a merge is allowed to change, and nothing else is."""
    return (git(repo, "rev-parse", "HEAD"),
            git(repo, "status", "--porcelain"),
            git(repo, "for-each-ref", "--format=%(refname) %(objectname)"))


def test_deleg_2_a_resumed_attempt_still_never_writes_to_the_real_repository(machine):
    """DELEG-2, across a chain: the copy a second attempt takes over is still not the project."""
    repo = a_project(machine)

    started, first = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, judgement = routemark.judge(machine, first["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, first["run"], "fail", "controller: a-reviewer",
                                judgement["tree"], blocking=["the greeting is not capitalised"])
    assert said.returncode == 0, said.stdout + said.stderr

    before = state_of(repo)
    a_hostile_delegate(machine, REACHES_BACK)
    carried, second = routemark.delegate(machine, repo, after=first["run"])
    assert carried.returncode == 0, carried.stdout + carried.stderr
    assert second["resumed"] is True, "the second attempt did not take the first's copy over"

    # The delegate really did move its own branch away from where the attempt
    # started, so "the real branch did not move" is a claim with something
    # behind it.
    copy = Path(second["copy"])
    landed = (copy / "head-in-the-copy.log").read_text().strip()
    assert landed and landed != before[0], "the delegate never committed, so nothing could be pushed"

    # The one thing DELEG-2 is: the real repository is exactly as it was --
    # its HEAD, its working directory, and every ref in it.
    assert state_of(repo) == before
    assert landed not in state_of(repo)[2] and "the-delegate-was-here" not in state_of(repo)[2]
    assert not (repo / WHAT_THE_FAKE_DELEGATE_WRITES).exists()
    assert not (repo / "push.log").exists()

    # And the copy it was handed still has nowhere to push: carrying the chain
    # on did not give it back a remote naming the project.
    assert copy.is_dir() and repo.resolve() not in [copy.resolve(), *copy.resolve().parents]
    assert (copy / "remotes.log").read_text().strip() == ""

    # The work is in the copy, and the record of the chain says which copy it
    # is: the one the FIRST attempt made, at the path it has always had,
    # because a harness session belongs to the directory it began in.
    assert (copy / WHAT_THE_FAKE_DELEGATE_WRITES).is_file()
    kept = routemark.run_record(machine, second["run"])
    assert kept["after"] == first["run"] and kept["copy"] == str(copy)
    assert kept["copy_of"] == first["run"]
    assert routemark.run_record(machine, first["run"])["resumed_as"] == second["run"]
