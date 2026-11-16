"""MERGE-1, the half nothing proved: what the commit that was just BUILT carries.

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). Like the other guarantee tests it drives Routemark the way a user does
-- through its command line, on a pretend machine, against a fake harness --
and never touches the real state home, a real harness or a provider.

`tests/charter/test_merge_guarantees.py` asks the two questions a merge can be
wrong about from outside git: whether the tree it takes is the judged one
however the export and the copy are tampered with, and whether the target is
still where the attempt started. This asks the third, which is about git
itself. `commit-tree` is handed a tree id and hands back a commit id, and
merge.py reads the new commit's tree back before it moves anything, refusing
(MERGE-1) when it is not the tree that was judged. Codex showed on 2026-09-21
that both locked MERGE-1 tests still pass with that readback deleted: until
this file, nothing said the readback worked, and the founder kept it on
2026-09-21 on the condition that something did.

Only git can make `commit-tree` answer for a tree nobody asked for, so git is
what is replaced: a wrapper first on PATH that swaps the tree argument of
`commit-tree` alone and execs the real git for everything else, every other
call of this merge included. `copy._git()` takes git from PATH, so that is the
whole of the trick, and it is put there only once the attempt has been
delegated, judged and reviewed -- nothing before the merge runs under it.

The tree it swaps in is the user's OWN current tree, which is the worst of the
honest accidents rather than a contrived one: the commit lands, the record says
the judged tree merged, and the delegate's work is silently not in it.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import everything_in, git, reviewed  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

# Everything goes through to the real git untouched except `commit-tree`, whose
# tree argument is replaced. Each swap is written down, so the test can tell
# "Routemark refused because the commit it built was wrong" from "Routemark
# refused before it ever built one", which would pass on nothing.
A_GIT_THAT_SWAPS_THE_TREE = """\
#!/bin/sh
swap=no
for arg do
    if [ "$swap" = yes ]; then
        set -- "$@" "%(instead)s"
        swap=no
        echo swapped >> "%(log)s"
    else
        set -- "$@" "$arg"
        if [ "$arg" = commit-tree ]; then swap=yes; fi
    fi
    shift
done
exec "%(real)s" "$@"
"""


def a_git_that_builds_the_commit_over_another_tree(machine: Machine, instead: str) -> Path:
    """Put a git first on PATH that hands `commit-tree` `instead`. Returns where it logs."""
    real = shutil.which("git", path="/usr/bin:/bin")
    assert real, "there is no real git for the wrapper to call, so this would prove nothing"
    log = machine.bin / "trees-swapped.log"
    wrapper = machine.bin / "git"
    wrapper.write_text(A_GIT_THAT_SWAPS_THE_TREE
                       % {"instead": instead, "log": str(log), "real": real})
    wrapper.chmod(0o755)
    return log


def test_merge_1_a_commit_built_over_another_tree_is_refused_and_the_branch_does_not_move(machine):
    """MERGE-1: "The tree that merges is exactly the tree that was judged."

    The commit is built, correctly, over a tree that is not the judged one.
    Routemark has to notice that from the commit itself, because by this point
    it has already asked git for everything it can ask: it named the right
    tree, and got back a commit carrying another.
    """
    repo = a_project(machine)
    account, found = reviewed(machine, repo)
    judged = found["tree"]
    the_users_own_tree = git(repo, "rev-parse", "HEAD^{tree}")
    assert the_users_own_tree != judged, \
        "the delegate's tree is the user's own, so a swap would change nothing and prove nothing"

    was_there = everything_in(repo)
    head = git(repo, "rev-parse", "HEAD")
    swapped = a_git_that_builds_the_commit_over_another_tree(machine, the_users_own_tree)

    done, record = routemark.merge(machine, account["run"])

    assert swapped.is_file() and swapped.read_text().count("swapped") == 1, \
        "no commit was built over another tree, so whatever happened here is not what this asks"
    assert routemark.refused(done) == "MERGE-1", done.stdout + done.stderr
    assert record is None

    # The branch has not moved: not the target the attempt started from, and
    # not the one the working directory is on either.
    assert git(repo, "rev-parse", account["target_branch"]) == account["start_commit"], \
        "the branch moved to a commit carrying a tree nobody judged"
    assert git(repo, "rev-parse", "HEAD") == head

    # And the user's working directory is as they left it: nothing of the
    # delegate's arrived in it, and nothing of theirs went.
    assert everything_in(repo) == was_there, "a refused merge changed the user's working directory"
    assert "merge" not in the_record_of(machine, account["run"])
