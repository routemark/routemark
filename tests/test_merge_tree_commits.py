"""MERGE-1 after a move, on the git Ubuntu 24.04 LTS ships: `merge-tree` is handed three COMMITS.

The combined tree is the judged change applied three ways on top of where the
branch is now, worked out by `git merge-tree --write-tree` in Routemark's own
store. git 2.43.0 (Ubuntu 24.04's) takes only commits there, and refused the
three trees it was once given: every merge after a move said "0 path(s)
conflict ()" and merged nothing (the Windows track's finding 1, 2026-10-04;
the founder's answer 3 of 2026-10-05). So each of the three trees is put in a
commit of Routemark's own, in Routemark's own store, by Routemark's own fixed
identity, and git is asked about those.

What these tests hold, beside the merge tests that already say WHAT merges:

- that helper commit needs no git identity of the user's: the merge works with
  none configured anywhere, and the helper is by Routemark's own name;
- it is made in Routemark's store and never reaches the user's repository: it
  is in none of its refs, and not in its object database at all, after a merge
  and after one that was refused.

The store is read while the merge is underway by a project check that copies
it aside, because a merge that lands takes its working area back. The check is
an ordinary one, on an open project, and it passes.

Driven through the command line on a pretend machine against the fake harness.
On macOS's git these fail without the helper because the store holds no commit;
on git 2.43 the merge tests themselves fail (`scripts/suite_linux.sh --only ubuntu`).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_guarantees import git  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

LANDED = "landed.txt"
ROUTEMARKS_OWN = "Routemark <routemark@localhost>"


def with_no_git_identity(machine: Machine) -> dict[str, str]:
    """The pretend machine's environment with no git identity in it: no name, no email, no config."""
    return {key: value for key, value in machine.env().items()
            if not key.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_")) and key != "EMAIL"}


def a_reviewed_attempt(machine: Machine, repo: Path):
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    return account, found


def the_user_lands(repo: Path, name: str, text: str) -> str:
    (repo / name).write_text(text)
    git(repo, "add", "--", name)
    git(repo, "commit", "-q", "-m", "The user landed work meanwhile")
    return git(repo, "rev-parse", "HEAD")


def the_commits_in(store: Path) -> dict[str, dict[str, str]]:
    """Every commit object in a bare store, as id -> its tree, its author and its committer (no dates)."""
    listed = git(store, "cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)")
    commits = {}
    for line in listed.splitlines():
        name, kind = line.split(" ", 1)
        if kind != "commit":
            continue
        header = git(store, "cat-file", "commit", name).split("\n\n", 1)[0].splitlines()
        fields = {field: rest for field, _, rest in (line.partition(" ") for line in header)}
        commits[name] = {"tree": fields.get("tree", ""),
                         "author": fields.get("author", "").rsplit(" ", 2)[0],
                         "committer": fields.get("committer", "").rsplit(" ", 2)[0]}
    return commits


def in_the_users_repository(repo: Path, commits) -> list[str]:
    """Which of these commits the user's repository has: under any ref or HEAD, or as an object at all."""
    refs = set(git(repo, "for-each-ref", "--format=%(objectname)").split()) | {git(repo, "rev-parse", "HEAD")}
    return [name for name in commits if name in refs or _an_object_of(repo, name)]


def _an_object_of(repo: Path, name: str) -> bool:
    return subprocess.run(["git", "cat-file", "-e", name], cwd=repo, capture_output=True,
                          env={"PATH": "/usr/bin:/bin", "HOME": str(repo),
                               "GIT_CONFIG_GLOBAL": "/dev/null"}).returncode == 0


def what_the_store_held_says(commits: dict, judged_tree: str) -> None:
    carrying = [name for name, commit in commits.items() if commit["tree"] == judged_tree]
    assert carrying, ("Routemark's store held no commit carrying the judged tree: git was not handed "
                      f"commits to merge. Commits there: {commits}")
    for name, commit in commits.items():
        assert commit["author"] == ROUTEMARKS_OWN and commit["committer"] == ROUTEMARKS_OWN, \
            f"a commit in Routemark's store is not by Routemark's own fixed identity: {name} {commit}"


def test_a_merge_after_a_move_needs_no_git_identity_and_leaves_no_helper_commit_in_the_users_repository(machine):
    repo = a_project(machine)
    account, found = a_reviewed_attempt(machine, repo)
    store = routemark.working_area_of(machine, account["run"])["store"]
    seen = machine.tmp / "the-store-while-merging"
    # An ordinary check that passes, and on its way copies Routemark's store aside, so what the
    # store held during the merge can be read once the merge has taken its working area back.
    routemark.set_checks(repo, [f"rm -rf '{seen}' && cp -R '{store}' '{seen}'"])
    onto = the_user_lands(repo, LANDED, "the user's own work\n")

    done, record = routemark.merge(machine, account["run"], env=with_no_git_identity(machine))

    assert done.returncode == 0, done.stdout + done.stderr
    assert record["merged_on_top_of"] == onto
    assert (repo / LANDED).read_text() == "the user's own work\n"
    commits = the_commits_in(seen)
    what_the_store_held_says(commits, found["tree"])
    assert in_the_users_repository(repo, commits) == [], \
        "a commit Routemark made in its own store to ask git with is in the user's repository"


def test_a_merge_after_a_move_that_is_refused_leaves_no_helper_commit_in_the_users_repository(machine):
    repo = a_project(machine)
    account, found = a_reviewed_attempt(machine, repo)
    the_user_lands(repo, WHAT_THE_FAKE_DELEGATE_WRITES, "the user wrote this file differently\n")

    done, record = routemark.merge(machine, account["run"], env=with_no_git_identity(machine))

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    assert WHAT_THE_FAKE_DELEGATE_WRITES in done.stdout + done.stderr, "the conflict was not named"
    commits = the_commits_in(routemark.working_area_of(machine, account["run"])["store"])
    what_the_store_held_says(commits, found["tree"])
    assert in_the_users_repository(repo, commits) == [], \
        "a commit Routemark made in its own store to ask git with is in the user's repository"


def a_git_that_records_merge_tree(machine: Machine) -> tuple[dict[str, str], Path]:
    """The pretend machine's environment with a `git` first on PATH that writes down, one per line, the
    arguments of every `merge-tree` call and then runs the real git. `copy._git` takes the git on PATH."""
    import shutil

    real = shutil.which("git", path=machine.env()["PATH"])
    assert real, "no git on the pretend machine's PATH"
    first = machine.tmp / "a git that records merge-tree"
    first.mkdir()
    log = machine.tmp / "the arguments merge-tree was given"
    wrapper = first / "git"
    wrapper.write_text("#!/bin/sh\n"
                       "for arg in \"$@\"; do\n"
                       f"  if [ \"$arg\" = merge-tree ]; then printf '%s\\n' \"$@\" '--' >> '{log}'; break; fi\n"
                       "done\n"
                       f"exec '{real}' \"$@\"\n")
    wrapper.chmod(0o755)
    env = with_no_git_identity(machine)
    return {**env, "PATH": f"{first}:{env['PATH']}"}, log


def test_merge_tree_is_handed_three_commits_not_trees_on_this_machines_git_too(machine):
    """macOS's git takes trees as well as commits at `merge-tree --write-tree`, so on it the merge tests
    pass with the trees handed over again; only Ubuntu 24.04's git 2.43 refuses them. This holds the
    mechanism itself, on any git: the base and both sides git is handed are each a commit in the store."""
    repo = a_project(machine)
    account, found = a_reviewed_attempt(machine, repo)
    store = routemark.working_area_of(machine, account["run"])["store"]
    seen = machine.tmp / "the-store-while-merging"
    routemark.set_checks(repo, [f"rm -rf '{seen}' && cp -R '{store}' '{seen}'"])
    the_user_lands(repo, LANDED, "the user's own work\n")
    env, log = a_git_that_records_merge_tree(machine)

    done, _ = routemark.merge(machine, account["run"], env=env)

    assert done.returncode == 0, done.stdout + done.stderr
    calls = [call.strip("\n").split("\n") for call in log.read_text().split("\n--\n") if call.strip()]
    assert len(calls) == 1, f"merge-tree was run {len(calls)} times: {calls}"
    given = calls[0][calls[0].index("merge-tree") + 1:]
    base = [arg.split("=", 1)[1] for arg in given if arg.startswith("--merge-base=")]
    sides = [arg for arg in given if not arg.startswith("-")]
    assert len(base) == 1 and len(sides) == 2, given
    kinds = {name: git(seen, "cat-file", "-t", name) for name in (*base, *sides)}
    assert set(kinds.values()) == {"commit"}, f"merge-tree was handed something other than commits: {kinds}"
    assert git(seen, "rev-parse", f"{sides[1]}^{{tree}}") == found["tree"], "the judged side is not the judged tree"
