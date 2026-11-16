"""JUDGE-3, the half the environment can undo: what a CHECK is started with.

Written in `tests/guarantees/` until the founder accepts it (Q-9). Like the
other guarantee tests it drives Routemark the way a user does -- through its
command line, on a pretend machine, against a fake harness -- and never touches
the real state home, a real harness or a provider.

`tests/charter/test_judge_guarantees.py` (JUDGE-1) asks whether a check runs in
the DIRECTORY built from the judged tree. This asks the other question: whether
its ENVIRONMENT can send it somewhere else. `git` takes its repository from
`GIT_DIR`, its working tree from `GIT_WORK_TREE` and its index from
`GIT_INDEX_FILE` before it looks at the directory it is standing in, so a check
that runs nothing more unusual than `git add` and `git commit` writes into the
user's own repository when those are set -- however fresh the export it stands
in. And a user has them set without knowing it whenever `routemark judge` is run
from inside a git hook, under `git rebase --exec`, from a `!` alias, or from a
shell or tool that exported them.

A check runs code the delegate wrote, so this is the delegate's work reaching
the real repository by another road (the charter: a delegate's work never
writes there; only the merge does). The phase 1b sitting found the mechanism
already in place (`judge._environment`: the user's environment with every
`GIT_*` dropped) and no test holding it (answer 5, 2026-09-21). This is that
test. It is the same rule, and the same scenario, as
`test_delegate_environment_guarantees.py` holds for the harness's launch.

The check here is an ORDINARY one. Plenty of test suites make a scratch
repository and commit into it; nothing about that is hostile.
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
from test_judge_guarantees import a_project  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

# What an ordinary check does with git: a repository of its own where it
# stands, something written, and a commit. The author is spelt on the command
# line because the check is started without `GIT_AUTHOR_NAME` and the rest, like
# every other inherited `GIT_*`, and a check that relies on the user's identity
# leaking through is not the thing being tested here.
WHAT_THE_CHECK_WROTE = "written-by-a-check.txt"
WHAT_THE_CHECK_COMMITTED = "a check committed this"
COMMITS_LIKE_ANY_TEST_SUITE = (
    f"git init -q . && echo 'a check wrote this' > {WHAT_THE_CHECK_WROTE} && git add -A && "
    "git -c user.name=c -c user.email=c@example.invalid commit -q "
    f"-m '{WHAT_THE_CHECK_COMMITTED}'"
)

# Something of the user's own that has nothing to do with git, and must still
# be there: the check's environment is the USER'S, less the git variables. An
# empty environment would also hold no `GIT_*`, and is not the guarantee.
THE_USERS_OWN = ("THE_USERS_OWN_SETTING", "still-here-for-the-check")


def names_in(printed: str) -> set[str]:
    """The variable names in what `env` printed."""
    return {line.split("=", 1)[0] for line in printed.splitlines() if "=" in line}


def everything_about(repo: Path) -> tuple:
    """The real repository: its HEAD, its working tree, every ref, and what is in its index."""
    return (*state_of(repo), git(repo, "ls-files", "--stage"))


def test_judge_3_an_inherited_git_dir_does_not_send_a_checks_commit_to_the_real_repository(
        machine):
    """The variables that steer git, set as a git hook or `git rebase --exec` sets them."""
    repo = a_project(machine, [COMMITS_LIKE_ANY_TEST_SUITE, "env"])
    hidden = routemark.hidden_acceptance(machine, ["env"])
    started, account = routemark.delegate(machine, repo, hidden=hidden)
    assert started.returncode == 0, started.stdout + started.stderr

    # The user is mid-edit, which is the ordinary state of a repository somebody
    # is working in -- and what a check's `git add -A` would sweep up.
    (repo / "README.md").write_text("A project, and the user was editing it.\n")
    before = everything_about(repo)
    assert before[1], "the user's uncommitted edit is not there, so this proves nothing"

    inherited = {
        "GIT_DIR": str(repo / ".git"),
        "GIT_WORK_TREE": str(repo),
        "GIT_INDEX_FILE": str(repo / ".git" / "index"),
        "GIT_PREFIX": "",
    }
    done, found = routemark.judge(machine, account["run"], env={
        **machine.env(), **inherited, THE_USERS_OWN[0]: THE_USERS_OWN[1]})
    assert done.returncode == 0, done.stdout + done.stderr

    committed, saw = found["checks"]
    (hidden_saw,) = found["hidden_checks"]

    # The consequence, which is what the charter cares about: the real
    # repository is exactly as it was -- its HEAD, the user's uncommitted edit
    # still uncommitted, every ref in it, and its index.
    assert everything_about(repo) == before, \
        "a check's ordinary commit landed in the real repository"
    assert not (repo / WHAT_THE_CHECK_WROTE).exists()

    # And it did happen: the check made its commit, in a repository of its own
    # inside the export. Without this the assertion above is true of a check
    # that never ran git at all.
    assert committed["exit_code"] == 0, committed
    export = Path(found["export"])
    assert git(export, "rev-parse", "--show-toplevel") == str(export.resolve()), \
        "the check's repository is not the export it ran in"
    assert git(export, "log", "-1", "--format=%s") == WHAT_THE_CHECK_COMMITTED, \
        "the check's commit is nowhere: not in the export either"
    assert WHAT_THE_CHECK_WROTE in git(export, "show", "--name-only", "--format=", "HEAD")

    # The mechanism: no check, of either half of acceptance, is handed ANY
    # inherited `GIT_*` -- the three that steer git, the one a hook adds, and
    # the identity the pretend machine sets -- and both still have the rest of
    # what the user had.
    for which, check in (("a check", saw), ("a hidden check", hidden_saw)):
        assert check["exit_code"] == 0, check
        names = names_in(check["output"])
        leaked = sorted(name for name in names if name.startswith("GIT_"))
        assert not leaked, f"{which} was started with the inherited {', '.join(leaked)}"
        assert f"{THE_USERS_OWN[0]}={THE_USERS_OWN[1]}" in check["output"].splitlines(), \
            f"{which} lost the user's own environment, not only the git variables"
        assert {"PATH", "HOME"} <= names, f"{which} lost the user's own PATH or HOME"
