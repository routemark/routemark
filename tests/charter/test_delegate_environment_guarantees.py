"""DELEG-2, the half the environment can undo: what the harness is STARTED WITH.

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). Like the other guarantee tests it drives Routemark the way a user does
-- through its command line, on a pretend machine, against a fake harness --
and never touches the real state home, a real harness or a provider.

`tests/charter/test_delegate_guarantees.py` asks whether the COPY can reach the
project. This asks the other question: whether the ENVIRONMENT can. `git` takes
its repository from `GIT_DIR`, its working tree from `GIT_WORK_TREE` and its
index from `GIT_INDEX_FILE` before it looks at the directory it is standing in,
so a delegate that runs nothing more unusual than `git add` and `git commit`
writes into the user's own repository when those are set -- however private its
copy is. And a user has them set without knowing it whenever `routemark
delegate` is run from inside a git hook, under `git rebase --exec`, from a `!`
alias, or from a shell or tool that exported them.

Routemark's own git helper (`copy._environment`) has always dropped every
inherited `GIT_*`; the harness's launch did not. Found by Codex on 2026-09-21
and reproduced against the fake: the real repository's HEAD moved.

The delegate here is an ORDINARY one. Nothing it does is hostile: it writes a
file and commits it, which is what a coding agent does all day. That is the
point -- this needs no misbehaviour at all.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_delegate_guarantees import git, state_of  # noqa: E402
from test_judge_guarantees import a_hostile_delegate, a_project  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

# An ordinary delegate's commit. It writes something of its own first, so the
# commit has content and "the copy's branch moved" is a claim with something
# behind it. The author is spelt on the command line because the launch drops
# `GIT_AUTHOR_NAME` and the rest with every other inherited `GIT_*`, and a
# delegate that relies on the user's identity leaking through is not the thing
# being tested here.
COMMITS_ITS_WORK = (
    "  echo 'the delegate wrote this' > work-by-the-delegate.txt\n"
    "  git add -A > /dev/null 2>&1 || true\n"
    "  git -c user.name=d -c user.email=d@example.invalid commit -q -m 'the delegate committed'"
    " > commit.log 2>&1 || true\n"
)

WHAT_THE_DELEGATE_WROTE = "work-by-the-delegate.txt"


def a_delegate_that_commits_its_work(machine: Machine) -> None:
    """A delegate doing the most ordinary thing there is: `git add -A && git commit`."""
    a_hostile_delegate(machine, COMMITS_ITS_WORK)


def test_deleg_2_an_inherited_git_dir_does_not_send_the_delegates_commit_to_the_real_repository(
        machine):
    """The three variables that steer git, set as a git hook or a `!` alias sets them."""
    repo = a_project(machine)
    # The user is mid-edit, which is the ordinary state of a repository somebody
    # is working in -- and what a delegate's `git add -A` would sweep up.
    (repo / "README.md").write_text("A project, and the user was editing it.\n")
    before = state_of(repo)
    assert before[1], "the user's uncommitted edit is not there, so this proves nothing"

    a_delegate_that_commits_its_work(machine)
    done, account = routemark.delegate(machine, repo, env={
        **machine.env(),
        "GIT_DIR": str(repo / ".git"),
        "GIT_WORK_TREE": str(repo),
        "GIT_INDEX_FILE": str(repo / ".git" / "index"),
    })
    assert done.returncode == 0, done.stdout + done.stderr

    # DELEG-2: the real repository is exactly as it was -- its HEAD, its
    # working directory, the user's uncommitted edit still uncommitted, and
    # every ref in it.
    assert state_of(repo) == before, \
        "the delegate's ordinary commit landed in the real repository"

    # And it did happen: the copy's own branch moved, and holds the delegate's
    # work. Without this the assertion above is true of a delegate that never
    # ran git at all.
    copy = Path(account["copy"])
    assert (copy / WHAT_THE_DELEGATE_WROTE).is_file(), "the delegate wrote nothing in its copy"
    assert git(copy, "rev-parse", "HEAD") != before[0], \
        "the delegate's commit is nowhere: not in the copy either"
    assert WHAT_THE_DELEGATE_WROTE in git(copy, "show", "--name-only", "--format=", "HEAD")
