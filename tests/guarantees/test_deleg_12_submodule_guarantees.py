"""DELEG-12: a project whose commit holds a submodule entry is refused before a delegate starts.

The founder's decision of 2026-12-02 (`docs/founder-answers.md`, "the freeze, and the pre-pilot
round", decision 6). A private copy records files, so a result merged from it takes a submodule
entry out of the branch: on `0.1.1` an unrelated task merged, the landed commit deleted the entry,
and no line Routemark printed named the path. Carrying a submodule waits for a user who needs it.

The second half (his "A: stop, right words", the same day, decision 9): a branch that GAINS a
submodule entry while the delegate works does not lose it either. The merge stops as DELEG-12, names
the path, is not called a fault of Routemark's, and offers the way to close the attempt; a
continuation that would catch up on that commit is refused the same way before anything is kept.

Driven through the command line, on the pretend machine, against the fake harness.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_guarantees import git  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

A_SUBMODULE_ENTRY = "160000 commit"


def a_library(machine: Machine, name: str = "library") -> Path:
    """Another repository, to be pinned inside the project."""
    library = machine.tmp / name
    library.mkdir()
    (library / "lib.txt").write_text("a library\n")
    git(library, "init", "-q", "-b", "main")
    git(library, "add", "-A")
    git(library, "commit", "-q", "-m", "a library")
    return library


def the_user_adds_a_submodule(repo: Path, library: Path, at: str) -> str:
    """`git submodule add`, committed on the project's branch: the ordinary way one arrives."""
    git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(library), at)
    git(repo, "commit", "-q", "-m", f"add a submodule at {at}")
    return git(repo, "rev-parse", "HEAD")


def the_tree(repo: Path) -> list[str]:
    return git(repo, "ls-tree", "-r", "HEAD").splitlines()


def the_entry_at(repo: Path, at: str) -> str | None:
    return next((line for line in the_tree(repo) if line.endswith("\t" + at)), None)


def the_runs_on_record(machine: Machine) -> list[str]:
    kept = machine.state / "runs"
    return sorted(path.name for path in kept.iterdir()) if kept.is_dir() else []


def test_a_project_whose_commit_holds_a_submodule_is_refused_before_a_delegate_starts(machine):
    """DELEG-12: stopped before any harness starts, and the stop names the path."""
    repo = a_project(machine)
    head = the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")
    assert A_SUBMODULE_ENTRY in (the_entry_at(repo, "vendor/library") or ""), the_tree(repo)
    launched, on_record = machine.harness_log(), the_runs_on_record(machine)

    started, _ = routemark.delegate(machine, repo)

    assert routemark.refused(started) == "DELEG-12", started.stdout + started.stderr
    assert "a submodule at vendor/library" in started.stderr, started.stderr
    assert "Nothing was started" in started.stderr, started.stderr
    assert machine.harness_log() == launched, "a harness was started on a project that is refused"
    assert the_runs_on_record(machine) == on_record, "a run was put on record for a project that is refused"
    assert git(repo, "rev-parse", "HEAD") == head
    assert A_SUBMODULE_ENTRY in (the_entry_at(repo, "vendor/library") or ""), the_tree(repo)


def test_the_refusal_names_every_submodule_the_commit_holds(machine):
    """DELEG-12, "the refusal names the path": each of them, when there are several."""
    repo = a_project(machine)
    library = a_library(machine)
    the_user_adds_a_submodule(repo, library, "vendor/one")
    the_user_adds_a_submodule(repo, library, "third-party/two")

    started, _ = routemark.delegate(machine, repo)

    assert routemark.refused(started) == "DELEG-12", started.stdout + started.stderr
    assert "2 submodules (third-party/two, vendor/one)" in started.stderr, started.stderr


def test_an_entry_with_no_gitmodules_file_is_refused_too(machine):
    """What is lost is the entry in the commit's tree, so the tree is what is read, never `.gitmodules`."""
    repo = a_project(machine)
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{git(repo, 'rev-parse', 'HEAD')},pinned")
    git(repo, "commit", "-q", "-m", "a submodule entry and no .gitmodules")
    launched = machine.harness_log()

    started, _ = routemark.delegate(machine, repo)

    assert routemark.refused(started) == "DELEG-12", started.stdout + started.stderr
    assert "pinned" in started.stderr, started.stderr
    assert machine.harness_log() == launched


def test_a_project_with_no_submodule_is_delegated_as_before(machine):
    """The stop is for a submodule entry and nothing else: an ordinary project starts."""
    repo = a_project(machine)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0 and account, started.stdout + started.stderr


def a_result_that_could_merge(machine: Machine, repo: Path) -> dict:
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0 and account, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0 and found, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    return account


def test_a_branch_that_gains_a_submodule_before_the_merge_does_not_lose_it(machine):
    """The second half: the attempt started on a commit with no submodule, and the user added one
    while the delegate worked. The merge stops as DELEG-12 with the path, the branch is where the
    user left it with the entry on it, and the stop is not called a fault of Routemark's."""
    repo = a_project(machine)
    account = a_result_that_could_merge(machine, repo)
    moved_to = the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")
    entry = the_entry_at(repo, "vendor/library")
    assert entry and A_SUBMODULE_ENTRY in entry, the_tree(repo)

    merged, _ = routemark.merge(machine, account["run"])
    told = merged.stdout + merged.stderr

    assert routemark.refused(merged) == "DELEG-12", told
    assert "gained a submodule at vendor/library since this run started" in merged.stderr, told
    assert "Nothing was merged" in merged.stderr and "fault in Routemark" not in told, told
    assert f"routemark abandon --run {account['run']}" in merged.stderr, told
    assert git(repo, "rev-parse", "HEAD") == moved_to, "a merge that stopped moved the branch"
    assert the_entry_at(repo, "vendor/library") == entry, (told, the_tree(repo))
    assert WHAT_THE_FAKE_DELEGATE_WRITES not in [line.rsplit("\t", 1)[1] for line in the_tree(repo)]


def test_the_merge_stop_comes_before_the_review_is_asked_for(machine):
    """No review gets this result merged, so the user is not sent to write one first."""
    repo = a_project(machine)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0 and account, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0 and found, judged.stdout + judged.stderr
    the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")

    merged, _ = routemark.merge(machine, account["run"])

    assert routemark.refused(merged) == "DELEG-12", merged.stdout + merged.stderr


def test_a_continuation_that_would_catch_up_on_a_submodule_is_refused_before_anything_is_kept(machine):
    """DELEG-8's catch-up reads the attempt's change against the commit the branch moved to: when
    that commit holds a submodule entry the continuation is refused as a first attempt is."""
    repo = a_project(machine)
    account = a_result_that_could_merge(machine, repo)
    the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")
    launched, on_record = machine.harness_log(), the_runs_on_record(machine)

    carried_on, _ = routemark.delegate(machine, repo, after=account["run"])

    assert routemark.refused(carried_on) == "DELEG-12", carried_on.stdout + carried_on.stderr
    assert "vendor/library" in carried_on.stderr, carried_on.stderr
    assert machine.harness_log() == launched and the_runs_on_record(machine) == on_record


def test_the_commit_read_is_the_one_the_branch_moved_to_and_not_what_is_checked_out(machine):
    """The catch-up is on the chain's own branch. The user has something else checked out, with no
    submodule in it, and the continuation is still refused for the commit its branch moved to."""
    repo = a_project(machine)
    account = a_result_that_could_merge(machine, repo)
    without = git(repo, "rev-parse", "HEAD")
    the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")
    git(repo, "checkout", "-q", "-b", "elsewhere", without)
    assert the_entry_at(repo, "vendor/library") is None, the_tree(repo)
    on_record = the_runs_on_record(machine)

    carried_on, _ = routemark.delegate(machine, repo, after=account["run"])

    assert routemark.refused(carried_on) == "DELEG-12", carried_on.stdout + carried_on.stderr
    assert the_runs_on_record(machine) == on_record


def test_a_run_started_before_this_stop_on_a_project_with_a_submodule_does_not_merge_it_away(machine):
    """His "Yes, stop it too" (2026-12-03). A run an earlier release started on a commit that already
    held a submodule entry, still open after the upgrade, its branch where it was: its merge would
    take the entry out. It is stopped as DELEG-12, in words that do not say the branch gained it."""
    repo = a_project(machine)
    started_on = the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")
    entry = the_entry_at(repo, "vendor/library")
    # As the release before this stop started it: the question is not asked before the delegate.
    with routemark.in_this_process(), mock.patch("routemark.copy.no_submodule_to_lose", lambda *_: None):
        account = a_result_that_could_merge(machine, repo)

    merged, _ = routemark.merge(machine, account["run"])
    told = merged.stdout + merged.stderr

    assert routemark.refused(merged) == "DELEG-12", told
    assert "your branch holds a submodule at vendor/library" in merged.stderr, told
    assert "gained" not in merged.stderr and "Nothing was merged" in merged.stderr, told
    assert f"routemark abandon --run {account['run']}" in merged.stderr, told
    assert git(repo, "rev-parse", "HEAD") == started_on, "a merge that stopped moved the branch"
    assert the_entry_at(repo, "vendor/library") == entry, (told, the_tree(repo))


def test_a_replacement_ref_does_not_hide_a_submodule_the_commit_holds(machine):
    """What is read is the commit's own tree, never a `refs/replace` stand-in for it (as the scan's
    reading of the start commit is): a private copy is cloned from the commit itself, entry and all."""
    repo = a_project(machine)
    clean = git(repo, "rev-parse", "HEAD")
    held = the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")
    git(repo, "replace", held, clean)
    launched = machine.harness_log()

    started, _ = routemark.delegate(machine, repo)

    assert routemark.refused(started) == "DELEG-12", started.stdout + started.stderr
    assert machine.harness_log() == launched


def test_a_replacement_ref_that_holds_a_submodule_does_not_refuse_a_project_with_none(machine):
    """And the other way: the commit itself holds no submodule, so the project is delegated as before."""
    repo = a_project(machine)
    clean = git(repo, "rev-parse", "HEAD")
    held = the_user_adds_a_submodule(repo, a_library(machine), "vendor/library")
    git(repo, "reset", "-q", "--hard", clean)
    git(repo, "replace", clean, held)

    started, account = routemark.delegate(machine, repo)

    assert routemark.refused(started) is None, started.stderr
    assert started.returncode == 0 and account, started.stdout + started.stderr
