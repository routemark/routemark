"""MERGE-1, as the founder reworded it in the console sitting (2026-09-23): a result merged after the branch moved.

"The tree that merges is exactly the tree that was judged, or, when the branch
has moved since the attempt started, the judged change applied on top of the
branch as it is now, captured and passed through the project's checks
(DELEG-3). At the moment of the merge the branch must still be where that tree
was built from." And DELEG-3: "... the Controller's review stands. The run
records the commit it merged on top of. A conflict, or a failed check on the
combined tree, continues the same attempt with what landed (DELEG-8)."

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). Like the charter's own merge tests these drive Routemark the way a user
does -- through its command line, on a pretend machine, against the fake
harness -- and nothing here spells a flag, an exit code other than success, a
sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s. What merges is worked out here from the
files themselves, never taken from Routemark's own word for it.

The charter's line "What merges is exactly what was judged" is kept in that
reworded sense: what merges after a move is the change that was judged, applied
three ways onto where the branch is now, and never the judged tree laid over it.

Every credential is built at run time, never written as a literal. Each test
was run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import a_project, hash_tree, the_record_of  # noqa: E402
from test_merge_guarantees import git, the_whole_repository, what_changed_between  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

LANDED = "landed.txt"


def a_key(seed: str = "m1N2b3V4") -> str:
    """A provider-key shape, synthetic, built here so no literal sits in the repository."""
    return "sk-" + (seed + "c5X6z7L8") * 2


def a_reviewed_attempt(machine: Machine, repo: Path, does=None, verdict="pass"):
    """One run, delegated, `does` done to its private copy, judged, and reviewed on the tree judged."""
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    if does is not None:
        does(Path(account["copy"]))
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    if verdict is not None:
        agreed, _ = routemark.verdict(machine, account["run"], verdict, None, found["tree"])
        assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    return account, found


def the_user_lands(repo: Path, files: dict[str, str | None], subject="The user landed work meanwhile") -> str:
    """The user commits on the branch while the delegate works: files written, or taken out with None."""
    for name, text in files.items():
        if text is None:
            (repo / name).unlink()
        else:
            (repo / name).write_text(text)
    git(repo, "add", "-A", "--", *files)
    git(repo, "commit", "-q", "-m", subject)
    return git(repo, "rev-parse", "HEAD")


def the_judged_change_on_top_of(machine: Machine, repo: Path, onto: str, found: dict) -> str:
    """The tree that SHOULD merge, worked out here from files: `onto` as it is, with the judged change laid on.

    The judged change is every path the judgement says changed, as the judged
    tree (its export) has it, or gone where the judged tree has none. Nothing of
    Routemark's merge is asked.
    """
    where = machine.tmp / "what-should-merge"
    subprocess.run(["git", "clone", "-q", str(repo), str(where)], check=True, capture_output=True,
                   env={"PATH": "/usr/bin:/bin", "HOME": str(machine.tmp), "GIT_CONFIG_GLOBAL": "/dev/null"})
    git(where, "checkout", "-q", onto)
    shutil.rmtree(where / ".git")
    export = Path(found["export"])
    for path in found["changed"]:
        judged, here = export / path, where / path
        if judged.is_file():
            here.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(judged, here)
        elif here.exists():
            here.unlink()
    return hash_tree(where)


def hash_tree_of(machine: Machine, repo: Path, commit: str) -> str:
    """A commit's tree, hashed the way `the_judged_change_on_top_of` hashes what should merge."""
    where = machine.tmp / "the-tip-itself"
    subprocess.run(["git", "clone", "-q", str(repo), str(where)], check=True, capture_output=True,
                   env={"PATH": "/usr/bin:/bin", "HOME": str(machine.tmp), "GIT_CONFIG_GLOBAL": "/dev/null"})
    git(where, "checkout", "-q", commit)
    shutil.rmtree(where / ".git")
    return hash_tree(where)


# --- what merges after a move -------------------------------------------------


def test_merge_1_after_a_move_what_merges_is_the_judged_change_applied_on_top_of_the_branch(machine):
    repo = a_project(machine)
    account, found = a_reviewed_attempt(machine, repo)
    onto = the_user_lands(repo, {LANDED: "the user's own work\n"})
    should = the_judged_change_on_top_of(machine, repo, onto, found)
    assert should != found["tree"], "the judged tree already is the combined one, so this proves nothing"

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == should, \
        "what merged is not the judged change applied on top of where the branch is now"
    assert (repo / LANDED).read_text() == "the user's own work\n"


def test_merge_1_after_a_move_the_branch_moves_on_from_where_it_had_moved_to(machine):
    """The compare-and-swap is against where the branch is now: the new commit's parent is that."""
    repo = a_project(machine)
    account, _ = a_reviewed_attempt(machine, repo)
    onto = the_user_lands(repo, {LANDED: "the user's own work\n"})

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", account["target_branch"]) == record["commit"]
    assert git(repo, "rev-parse", record["commit"] + "^@") == onto, \
        "the merge did not land on top of where the branch had moved to, and only there"


def test_merge_1_after_a_move_the_run_records_the_commit_it_merged_on_top_of(machine):
    repo = a_project(machine)
    account, _ = a_reviewed_attempt(machine, repo)
    onto = the_user_lands(repo, {LANDED: "the user's own work\n"})

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert record.get("merged_on_top_of") == onto
    assert the_record_of(machine, account["run"])["merge"].get("merged_on_top_of") == onto, \
        "the run's record does not say what it merged on top of"


def test_merge_1_a_merge_that_did_not_move_records_nothing_it_merged_on_top_of(machine):
    repo = a_project(machine)
    account, found = a_reviewed_attempt(machine, repo)

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert "merged_on_top_of" not in record


# --- the checks run on the combined tree --------------------------------------


def test_merge_1_after_a_move_the_projects_checks_ran_on_the_combined_tree(machine):
    """The check here fails on the judged tree and passes only on the combined one."""
    repo = a_project(machine, checks=[f"test -f {LANDED}"])
    account, found = a_reviewed_attempt(machine, repo)
    assert [check["exit_code"] for check in found["checks"]] != [0], "the check passed on the judged tree"
    onto = the_user_lands(repo, {LANDED: "the user's own work\n"})

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    second = routemark.caught_up(machine, account["run"])
    assert second is not None and second["onto"] == onto
    assert second["tree"] == git(repo, "rev-parse", record["commit"] + "^{tree}")
    assert [check["exit_code"] for check in second["checks"]] == [0], \
        "the project's checks were not run on the combined tree"


def test_merge_1_after_a_move_a_check_that_fails_only_on_the_combined_tree_stops_the_merge(machine):
    both = f"test -f {LANDED} && test -f {WHAT_THE_FAKE_DELEGATE_WRITES}"
    repo = a_project(machine, checks=[f"! ( {both} )"])
    account, found = a_reviewed_attempt(machine, repo)
    assert [check["exit_code"] for check in found["checks"]] == [0]
    the_user_lands(repo, {LANDED: "the user's own work\n"})
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    now = the_whole_repository(repo)
    assert now == before, "a merge a check stopped changed the repository: " + what_changed_between(before, now)
    assert "merge" not in the_record_of(machine, account["run"])
    assert both in done.stdout + done.stderr, "the user was not told which check failed"
    assert f"--after {account['run']}" in done.stdout + done.stderr, "the continuation was not named"


def test_merge_1_after_a_move_a_change_the_branch_already_holds_merges_nothing_and_offers_abandon(machine):
    """ROU-197, the founder's A of 2026-10-22: "When the combined tree equals the tip's tree, merge stops
    before any check, says the branch already holds the change, and prints the abandon command."

    The user lands the delegate's own file, byte for byte, with one more file of their own: the judged
    change applied on top of the branch is the branch's own tree. The check passes on the judged tree
    and fails on the tip, so a merge that ran it there would offer a continuation.
    """
    repo = a_project(machine, checks=[f"! test -f {LANDED}"])
    account, found = a_reviewed_attempt(machine, repo)
    assert [check["exit_code"] for check in found["checks"]] == [0], "the check failed on the judged tree"
    assert found["changed"] == [WHAT_THE_FAKE_DELEGATE_WRITES], found["changed"]
    delegates = (Path(found["export"]) / WHAT_THE_FAKE_DELEGATE_WRITES).read_text()
    onto = the_user_lands(repo, {WHAT_THE_FAKE_DELEGATE_WRITES: delegates, LANDED: "the user's own work\n"},
                          subject="The same work landed under a later task")
    assert the_judged_change_on_top_of(machine, repo, onto, found) == hash_tree_of(machine, repo, onto), \
        "the judged change on top of the tip is not the tip's own tree, so this proves nothing"
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    now = the_whole_repository(repo)
    assert now == before, "a merge of a change the branch holds changed the repository: " + \
        what_changed_between(before, now)
    kept = the_record_of(machine, account["run"])
    assert "merge" not in kept
    said = done.stdout + done.stderr
    assert f"routemark abandon --run {account['run']}" in said, "the abandon command was not offered"
    assert f"--after {account['run']}" not in said, "a change the branch already holds was offered a continuation"
    assert "caught_up" not in (kept.get("judgement") or {}), "the combined tree was captured and checked"


def test_merge_1_after_a_move_the_hidden_checks_run_on_the_combined_tree_too(machine):
    repo = a_project(machine)
    hidden = routemark.hidden_acceptance(machine, [f"! test -f {LANDED}"])
    started, account = routemark.delegate(machine, repo, hidden=hidden)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert [check["exit_code"] for check in found["hidden_checks"]] == [0]
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert agreed.returncode == 0
    the_user_lands(repo, {LANDED: "the user's own work\n"})
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    assert the_whole_repository(repo) == before


def test_merge_1_the_branch_moving_again_before_the_swap_merges_nothing(machine):
    """A check that commits to the branch while the combined tree is being checked: it moved again."""
    repo = a_project(machine)
    again = (f"if [ -f {LANDED} ]; then git -C '{repo}' -c user.name=u -c user.email=u@example.invalid "
             "commit -q --allow-empty -m again; fi")
    routemark.set_checks(repo, [again])
    account, _ = a_reviewed_attempt(machine, repo)
    onto = the_user_lands(repo, {LANDED: "the user's own work\n"})

    done, record = routemark.merge(machine, account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    tip = git(repo, "rev-parse", account["target_branch"])
    assert git(repo, "rev-parse", tip + "^") == onto and git(repo, "rev-parse", tip + "^{tree}") == \
        git(repo, "rev-parse", onto + "^{tree}"), "the branch was moved by the merge, not only by the user"
    assert "merge" not in the_record_of(machine, account["run"])


# --- a conflict ----------------------------------------------------------------


def test_merge_1_a_conflict_after_a_move_leaves_the_repository_as_it_was_and_names_the_continuation(machine):
    repo = a_project(machine)
    account, _ = a_reviewed_attempt(machine, repo)
    the_user_lands(repo, {WHAT_THE_FAKE_DELEGATE_WRITES: "the user wrote this file differently\n"})
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    now = the_whole_repository(repo)
    assert now == before, "a merge that conflicted changed the repository: " + what_changed_between(before, now)
    assert "merge" not in the_record_of(machine, account["run"])
    said = done.stdout + done.stderr
    assert WHAT_THE_FAKE_DELEGATE_WRITES in said, "the user was not told what conflicted"
    assert f"routemark delegate --project {account['project']} --after {account['run']}" in said, \
        "the continuation that brings the work up to date was not named"


# --- the review still stands, and so does SAFE-4 --------------------------------


def test_merge_2_after_a_move_a_result_nobody_reviewed_does_not_merge(machine):
    repo = a_project(machine)
    account, _ = a_reviewed_attempt(machine, repo, verdict=None)
    the_user_lands(repo, {LANDED: "the user's own work\n"})
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert record is None
    assert the_whole_repository(repo) == before


def test_safe_4_after_a_move_a_key_the_delegate_brought_in_blocks_the_combined_tree(machine):
    repo = a_project(machine)
    key = a_key()
    account, found = a_reviewed_attempt(
        machine, repo, does=lambda copy: (copy / "settings.py").write_text(f"KEY = '{key}'\n"))
    the_user_lands(repo, {LANDED: "the user's own work\n"})
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"])

    assert routemark.refused(done) == "SAFE-4", done.stdout + done.stderr
    assert record is None
    assert the_whole_repository(repo) == before
    second = routemark.caught_up(machine, account["run"])
    assert second is not None and second["tree"] != found["tree"]
    assert [hit["path"] for hit in second["credential_scan"]["hits"]] == ["settings.py"], \
        "the combined tree's scan did not find what the delegate brought in"
    assert key not in done.stdout + done.stderr

    cleared, merged = routemark.merge(machine, account["run"], cleared=[(1, "a test fixture, not a key")],
                                      cleared_by="Sam", tree=second["tree"])
    assert cleared.returncode == 0, cleared.stdout + cleared.stderr
    assert merged["tree"] == second["tree"], "the combined tree whose finding was cleared is not what merged"


def test_safe_4_after_a_move_a_key_the_user_took_out_is_not_put_back(machine):
    """R7: the delegate never touched the file; the combined tree keeps what the user did to it."""
    key = a_key("f9G8h7J6")
    repo = a_project(machine)
    (repo / "fixtures.py").write_text(f"EXAMPLE = '{key}'\nOTHER = 1\n")
    git(repo, "add", "--", "fixtures.py")
    git(repo, "commit", "-q", "-m", "a fixture")
    account, _ = a_reviewed_attempt(machine, repo)
    the_user_lands(repo, {"fixtures.py": "OTHER = 1\n"}, subject="The user took the fixture's key out")

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    merged = git(repo, "show", record["commit"] + ":fixtures.py")
    assert key not in merged and "OTHER = 1" in merged, "the combined tree put back what the user took out"


def test_safe_4_after_a_move_a_key_the_user_committed_meanwhile_is_already_there_not_the_attempts(machine):
    """R2-O1: the combined tree is scanned against where the branch moved to, not the start commit.

    The user commits a key-shaped fixture on the branch after the attempt
    started; the delegate never touched it. It is in what the branch holds now,
    unchanged, so it is not what this attempt brought in: the merge goes
    through with nothing cleared and says it as already there, in the commit
    the branch moved to.
    """
    key = a_key("q2W3e4R5")
    repo = a_project(machine)
    account, _ = a_reviewed_attempt(machine, repo)
    onto = the_user_lands(repo, {"user_fixture.py": f"EXAMPLE = '{key}'\n"},
                          subject="The user committed a fixture meanwhile")

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, \
        "a key the user committed after the start was read as the attempt's: " + done.stdout + done.stderr
    assert record["cleared"] == [], "something was cleared that nobody cleared"
    assert record.get("merged_on_top_of") == onto
    said = routemark.already_there_said(done)
    assert said is not None and "user_fixture.py" in said["named"], done.stdout + done.stderr
    assert onto.startswith(said["commit"]) and not account["start_commit"].startswith(said["commit"]), \
        "what was already there was read against the start commit"
    second = routemark.caught_up(machine, account["run"])
    assert second["credential_scan"]["hits"] == [], second["credential_scan"]
    assert [one["path"] for one in routemark.already_there(second["credential_scan"])] == ["user_fixture.py"]
    assert key not in done.stdout + done.stderr


# --- MERGE-4 --------------------------------------------------------------------


def test_merge_4_the_users_uncommitted_work_survives_a_merge_after_a_move(machine):
    repo = a_project(machine)
    account, _ = a_reviewed_attempt(machine, repo)
    the_user_lands(repo, {LANDED: "the user's own work\n"})
    (repo / "README.md").write_text("the user was editing the readme\n")
    (repo / "not-in-git-yet.txt").write_text("the user's own work in progress\n")

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert (repo / "README.md").read_text() == "the user was editing the readme\n"
    assert (repo / "not-in-git-yet.txt").read_text() == "the user's own work in progress\n"
    assert (repo / WHAT_THE_FAKE_DELEGATE_WRITES).is_file() and (repo / LANDED).is_file(), \
        "the working directory was not brought to the combined tree"
