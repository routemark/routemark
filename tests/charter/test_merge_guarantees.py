"""One behavioural test per guarantee the merge carries: MERGE-1, MERGE-2, MERGE-4, SAFE-4, MERGE-3.

Written with its module; it is the founder's, in `tests/charter/`, once he has
accepted the module (Q-9). They drive Routemark the way a user does -- through its command
line, on a pretend machine, against a fake harness -- and never touch the real
state home, a real harness or a provider. Nothing here spells a flag, an exit code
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

Every one of these was run with the mechanism it is named for taken out of the
source, and watched to fail on its own assertion.
`tests/support/guarantee_mutations.py` holds those breaks, re-runs them, and
refuses to start if a test in this directory has none -- so "every guarantee
here is held by something" is checked rather than claimed. It is the place to
read what each of these tests is actually holding.

Two of them need the run's record out of step with itself, which no sequence of
commands produces, because a second capture deletes the verdict and takes the
whole scan with it: going that way round would leave them passing with the
mechanism they are named for taken out. They are
`test_merge_2_a_verdict_given_on_another_tree_does_not_merge`, where the review
comes to name a tree that is not the one judged, and
`test_safe_4_a_scan_that_is_not_the_scanners_own_blocks_the_merge`, where the
recorded scan is a shape Routemark's scanner does not write. The driver does
that surgery, because what a record is spelt like is its business and not a
guarantee's: each test says what the state IS and never how it is written down.

A scan that could not FINISH is not one of them. That one is made for real, by
leaving the scanner a file it will not read, so the whole path from the scanner
to the refusal to the user clearing it runs.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
import fake_harness  # noqa: E402  (what the fake harness knows about itself, unlocked)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_judge_guarantees import (a_hostile_delegate, a_project,  # noqa: E402
                                   hash_tree, the_record_of)

assert Machine  # the pretend machine is the charter tests', not a second one

# A credential-shaped string, built here so no literal sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2


def git(root: Path, *args: str, check: bool = True) -> str:
    env = {"PATH": "/usr/bin:/bin", "HOME": str(root), "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    done = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True)
    if check and done.returncode != 0:
        raise AssertionError(f"git {args} failed: {done.stderr}")
    return done.stdout.strip()


def reviewed(machine: Machine, repo: Path, verdict="pass", findings=(), blocking=()):
    """One run, delegated to the fake harness, judged, and reviewed on the tree that was judged."""
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    if verdict is not None:
        said, review = routemark.verdict(machine, account["run"], verdict, "controller: a-reviewer",
                                         found["tree"], findings=findings, blocking=blocking)
        assert said.returncode == 0, said.stdout + said.stderr
    return account, found


def everything_routemark_kept(machine, account, *the_delegates_own_work, witness) -> str:
    """What Routemark has kept for this machine, proved to have been looked at properly.

    Every use of this asks whether a credential is ABSENT from it, and there
    are two ways to answer yes without having looked. A driver that handed back
    nothing answers yes to everything: the run's own id has to be in there,
    which it is, in the path of the run's record and in the record. A driver
    refactored to list what Routemark kept by NAME and not by content answers
    yes as well, and still has the run id in it: so the caller also names a
    `witness`, something harmless that Routemark kept BECAUSE of the same thing
    the credential arrived on, sitting where the credential would sit if it
    leaked. If the witness is not there, the contents were never read, and the
    question about the credential means nothing.

    Both live here, in a file that gets locked, rather than in the driver.
    """
    kept = (routemark.everything_kept_apart_from(machine, *the_delegates_own_work)
            if the_delegates_own_work else routemark.everything_kept(machine))
    assert account["run"] in kept, "nothing Routemark kept was looked at"
    assert witness in kept, (
        f"{witness!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    return kept


def the_repository_holds(root: Path, name: str) -> bool:
    """Whether the repository's own object database holds this object."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(root), "GIT_CONFIG_GLOBAL": "/dev/null"}
    return subprocess.run(["git", "cat-file", "-e", name], cwd=root, env=env,
                          capture_output=True).returncode == 0


def _on_disk(where: Path, called: str, skip: Path | None = None) -> dict:
    """`where` itself and every path under it, by what is actually in each.

    The root is an entry too, and a directory carries its mode the way a file
    does: a repository whose git directory has been made readable to everybody
    is a changed repository, and one whose root has is as well.
    """
    found = {}
    for path in [where, *sorted(where.rglob("*"))]:
        if skip is not None and (path == skip or skip in path.parents):
            continue
        name = f"{called}/{path.relative_to(where).as_posix()}"
        if path.is_symlink():
            found[name] = ("a link to", str(path.readlink()))
        elif path.is_dir():
            found[name] = ("a directory", path.stat().st_mode & 0o777)
        else:
            found[name] = ("a file", path.stat().st_mode & 0o777, path.read_bytes())
    return found


def the_whole_repository(root: Path) -> dict:
    """Everything on disk that IS the user's repository: its git directory and its work.

    Not a list of the parts somebody thought of. "It stops before anything
    changes" (MERGE-4) is about the repository, and naming the parts a person
    happens to look at -- HEAD, the refs, the files they are editing -- leaves
    out the index, and then the reflogs, and then packed-refs, and then
    whatever is added after that. Each of those is the user's, and a merge that
    said it stopped and had quietly written one has changed their repository.

    So there is no list: this is what is on disk. The git directory and the
    working directory themselves, and every path under each, by mode -- a
    directory's as well as a file's -- and by bytes, with a link recorded as
    the text it points at rather than followed. The git directory is asked for
    rather than assumed to be `.git`, so a project in a linked worktree is an
    ordinary project.
    """
    # Both resolved, so that the working directory's walk really does skip the
    # git directory: a temporary directory is reached by two names on macOS,
    # and git answers with one of them while the test holds the other.
    root = Path(root).resolve()
    git_dir = Path(git(root, "rev-parse", "--absolute-git-dir")).resolve()
    return {**_on_disk(git_dir, "the git directory"),
            **_on_disk(root, "the working directory", skip=git_dir)}


def what_changed_between(before: dict, after: dict) -> str:
    """The paths that were added, removed or rewritten, for a failure somebody can read."""
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    changed = sorted(path for path in set(before) & set(after) if before[path] != after[path])
    return "; ".join(
        f"{what}: {', '.join(paths)}"
        for what, paths in (("added", added), ("removed", removed), ("changed", changed)) if paths
    ) or "nothing"


def everything_in(root: Path) -> dict[str, bytes]:
    """Every file in the repository's working directory, its own git directory aside."""
    return {str(path.relative_to(root)): path.read_bytes()
            for path in sorted(root.rglob("*")) if path.is_file() and ".git/" not in str(path) + "/"}


# --- MERGE-1 ------------------------------------------------------------------


def test_merge_1_what_merges_is_the_judged_tree_however_the_export_and_the_copy_are_tampered_with(machine):
    """MERGE-1: "The tree that merges is exactly the tree that was judged."

    Both of the places a result can be read from are changed after the verdict:
    the export the checks and the reviewer worked in, and the delegate's copy,
    which a delegate that has not stopped goes on writing to. The commit that
    lands carries the tree that was judged, computed here rather than taken
    from Routemark's own record of it.
    """
    repo = a_project(machine)
    account, found = reviewed(machine, repo)
    export, copy = Path(found["export"]), Path(account["copy"])
    judged_tree = hash_tree(export)
    assert judged_tree == found["tree"], "the export was not the judged tree to begin with"
    # The result as the checks and the reviewer read it, taken before anything
    # is changed: what merges is compared with this, not with what the fake
    # harness happens to write.
    was_judged = everything_in(export)
    assert WHAT_THE_FAKE_DELEGATE_WRITES in was_judged, "the delegate produced nothing to compare"

    (export / "planted-in-the-export.txt").write_text("nobody judged this\n")
    (export / WHAT_THE_FAKE_DELEGATE_WRITES).write_text("changed after the verdict\n")
    (copy / "planted-in-the-copy.txt").write_text("nobody judged this either\n")
    (copy / WHAT_THE_FAKE_DELEGATE_WRITES).write_text("changed after the verdict\n")

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr

    assert record["tree"] == judged_tree
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == judged_tree, \
        "the commit that landed does not carry the tree that was judged"
    assert git(repo, "rev-parse", record["commit"] + "^") == account["start_commit"]
    landed = everything_in(repo)
    assert "planted-in-the-export.txt" not in landed and "planted-in-the-copy.txt" not in landed
    assert landed[WHAT_THE_FAKE_DELEGATE_WRITES] == was_judged[WHAT_THE_FAKE_DELEGATE_WRITES], \
        "the file that landed is not the one that was judged"


def test_merge_1_a_target_that_moved_is_caught_up_checked_and_merged_on_top_and_the_run_records_where(machine):
    """MERGE-1: "The tree that merges is exactly the tree that was judged, or, when the branch has
    moved since the attempt started, the judged change applied on top of the branch as it is now,
    captured and passed through the project's checks (DELEG-3). At the moment of the merge the
    branch must still be where that tree was built from."

    The check passes only where both the user's commit and the delegate's work are, so it
    passing says it ran on the combined tree and on nothing else.
    """
    repo = a_project(machine, checks=["test -f the-user-was-working-too.txt"])
    account, found = reviewed(machine, repo)
    judged = everything_in(Path(found["export"]))
    (repo / "the-user-was-working-too.txt").write_text("the user's own work\n")
    git(repo, "add", "--", "the-user-was-working-too.txt")
    git(repo, "commit", "-q", "-m", "the user committed while the delegate worked")
    moved_to = git(repo, "rev-parse", "HEAD")

    done, record = routemark.merge(machine, account["run"])

    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^@") == moved_to, \
        "it did not merge on top of where the branch had moved to, and only there"
    assert record["merged_on_top_of"] == moved_to
    assert the_record_of(machine, account["run"])["merge"]["merged_on_top_of"] == moved_to
    landed = everything_in(repo)
    assert landed["the-user-was-working-too.txt"] == b"the user's own work\n", "what landed meanwhile was lost"
    assert landed[WHAT_THE_FAKE_DELEGATE_WRITES] == judged[WHAT_THE_FAKE_DELEGATE_WRITES], \
        "the judged change is not in what merged"
    checked = routemark.caught_up(machine, account["run"])
    assert checked["tree"] == git(repo, "rev-parse", record["commit"] + "^{tree}")
    assert [check["exit_code"] for check in checked["checks"]] == [0], \
        "the project's checks did not pass on the combined tree"


# --- MERGE-4 ------------------------------------------------------------------


def test_merge_4_the_users_uncommitted_work_survives_a_merge(machine):
    """MERGE-4: "A merge never overwrites or discards work in the user's repository
    that has not been committed."

    The control. A merge that brought nothing across, or refused whenever
    anything was uncommitted, would satisfy the stop below and be useless.
    """
    repo = a_project(machine)
    account, found = reviewed(machine, repo)
    (repo / "README.md").write_text("the user was editing the readme\n")
    (repo / "not-in-git-yet.txt").write_text("the user's own work\n")

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr

    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert (repo / "README.md").read_bytes() == b"the user was editing the readme\n"
    assert (repo / "not-in-git-yet.txt").read_bytes() == b"the user's own work\n"


def test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before_anything_moves(machine):
    """MERGE-4: "If it would, it stops before anything changes and says which files."

    "Before anything changes" is the whole repository, down to its object
    database: a stop that had already written something into it has changed it,
    however unreachable what it left behind is.
    """
    repo = a_project(machine)
    account, found = reviewed(machine, repo)
    (repo / WHAT_THE_FAKE_DELEGATE_WRITES).write_text("the user was writing this file too\n")
    before = the_whole_repository(repo)
    assert not the_repository_holds(repo, found["tree"]), \
        "the judged tree was in the repository before the merge, so this proves nothing"

    done, record = routemark.merge(machine, account["run"])

    assert routemark.refused(done) == "MERGE-4", done.stdout + done.stderr
    assert WHAT_THE_FAKE_DELEGATE_WRITES in done.stdout + done.stderr, \
        "the user was not told which file"
    assert record is None
    now = the_whole_repository(repo)
    assert now == before, "a merge that stopped had changed the user's repository: " + \
        what_changed_between(before, now)
    assert "merge" not in the_record_of(machine, account["run"])


# --- MERGE-2 ------------------------------------------------------------------


def test_merge_2_a_result_nobody_reviewed_does_not_merge(machine):
    """MERGE-2: "A merge needs a passed review or the user's explicit, named waiver." """
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict=None)
    done, record = routemark.merge(machine, account["run"])
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]


def test_merge_2_a_verdict_given_on_another_tree_does_not_merge(machine):
    """A review and a judgement that name two different trees: nobody reviewed what would merge.

    The two are put out of step directly, by the driver. Judging again would do
    it too, but judging again also deletes the verdict, so that route passes
    even with the comparison taken out and proves nothing about it.
    """
    repo = a_project(machine)
    account, found = reviewed(machine, repo)
    written = the_record_of(machine, account["run"])
    assert written["review"]["tree"] == written["judgement"]["tree"]
    routemark.the_review_names_another_tree(
        machine, account["run"], git(repo, "rev-parse", account["start_commit"] + "^{tree}"))

    done, record = routemark.merge(machine, account["run"])
    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"], \
        "a tree nobody reviewed merged"


def test_merge_2_a_failed_review_does_not_merge_but_a_named_waiver_does(machine):
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict="fail", blocking=["it is wrong"])

    turned_down, _ = routemark.merge(machine, account["run"])
    assert routemark.refused(turned_down) == "MERGE-2", turned_down.stdout + turned_down.stderr

    done, record = routemark.merge(machine, account["run"],
                                   waive={"by": "Sam", "reason": "shipping it as it is"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert record["waiver"]["by"] == "Sam" and record["waiver"]["reason"] == "shipping it as it is"
    assert record["waiver"]["at"]
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert the_record_of(machine, account["run"])["merge"]["waiver"]["by"] == "Sam"


def test_merge_2_a_waiver_nobody_put_their_name_to_does_not_merge(machine):
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict="fail", blocking=["it is wrong"])
    done, record = routemark.merge(machine, account["run"], waive={"reason": "just do it"})
    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert "merge" not in the_record_of(machine, account["run"])


def test_merge_2_a_waiver_does_not_get_past_a_combined_tree_whose_checks_fail(machine):
    """MERGE-2: "A waiver never bypasses MERGE-1 or the credential checks."

    After a move, MERGE-1's combined tree must pass the project's checks, and a waiver of the
    review is not a way past them.
    """
    repo = a_project(machine, checks=["test ! -f the-user-moved-on.txt"])
    account, found = reviewed(machine, repo, verdict=None)
    (repo / "the-user-moved-on.txt").write_text("the user moved on\n")
    git(repo, "add", "--", "the-user-moved-on.txt")
    git(repo, "commit", "-q", "-m", "the user moved on")
    before = the_whole_repository(repo)

    done, record = routemark.merge(machine, account["run"], waive={"by": "Sam", "reason": "I read it"})

    assert routemark.problem(done), done.stdout + done.stderr
    assert record is None
    now = the_whole_repository(repo)
    assert now == before, "a merge a check stopped changed the repository: " + what_changed_between(before, now)
    assert "merge" not in the_record_of(machine, account["run"])


def test_judge_4_a_finding_that_does_not_block_is_accepted_at_merge_with_a_reason(machine):
    """JUDGE-4: "Findings that do not block can be accepted one by one at merge, with a reason." """
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict="pass-with-findings",
                              findings=["the name could be better", "no test for the empty case"])

    turned_down, _ = routemark.merge(machine, account["run"],
                                     accept=[(1, "renaming it is a separate job")])
    assert routemark.refused(turned_down) == "MERGE-2", turned_down.stdout + turned_down.stderr

    done, record = routemark.merge(machine, account["run"], accept=[
        (1, "renaming it is a separate job"), (2, "the empty case cannot happen here")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert [entry["finding"] for entry in record["accepted"]] == [1, 2]
    assert record["accepted"][0]["reason"] == "renaming it is a separate job"


# --- SAFE-4 -------------------------------------------------------------------


def a_credential_in_the_result(machine, repo, verdict="pass"):
    """A run whose judged result holds a credential, reviewed and otherwise ready to merge.

    `API_KEY=<a key>` is two findings on one line, not one: the value is a
    provider key, and it is also assigned to something named like a key.
    """
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    (Path(account["copy"]) / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert len(found["credential_scan"]["hits"]) == 2
    if verdict is not None:
        said, review = routemark.verdict(machine, account["run"], verdict, "controller: a-reviewer",
                                         found["tree"])
        assert said.returncode == 0, said.stdout + said.stderr
    return account, found, judged


def test_safe_4_a_credential_in_the_judged_tree_blocks_the_merge_and_no_waiver_clears_it(machine):
    """SAFE-4: "A hit... blocks the merge", and "never by a review waiver"."""
    repo = a_project(machine)
    account, found, judged = a_credential_in_the_result(machine, repo)
    # The numbers the user would clear by are said where the findings are
    # found, each with the place it is in: without both, the one way past a
    # finding is a number nobody could have read off anything.
    assert [(one["number"], one["path"]) for one in routemark.findings_said(judged)] == \
        [(1, "leak.env"), (2, "leak.env")]

    for waive in (None, {"by": "Sam", "reason": "it is only a test fixture"}):
        done, record = routemark.merge(machine, account["run"], waive=waive)
        assert routemark.refused(done) == "SAFE-4", done.stdout + done.stderr
        assert record is None
        assert SYNTHETIC_KEY not in done.stdout + done.stderr

    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert not (repo / "leak.env").exists()
    assert SYNTHETIC_KEY not in json.dumps(the_record_of(machine, account["run"]))
    assert SYNTHETIC_KEY not in git(repo, "log", "-p", "--all")


def test_safe_4_every_finding_cleared_by_a_named_user_merges_and_the_run_says_who_and_why(machine):
    """SAFE-4: "until the user, named and in person, clears that finding with a reason...

    ...one finding at a time, recorded on the run".
    """
    repo = a_project(machine)
    account, found, _ = a_credential_in_the_result(machine, repo)

    done, record = routemark.merge(
        machine, account["run"], cleared_by="Sam", tree=found["tree"],
        cleared=[(1, "the fixture our own tests are built on"), (2, "the same line, same fixture")])

    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert [one["number"] for one in record["cleared"]] == [1, 2]
    assert record["cleared"][0]["by"] == "Sam"
    assert record["cleared"][0]["why"] == "the fixture our own tests are built on"
    assert record["cleared"][0]["kind"] == "provider API key"
    assert record["cleared"][0]["path"] == "leak.env" and record["cleared"][0]["line"] == 1
    assert record["cleared"][0]["tree"] == found["tree"], "the record does not say which capture"
    assert record["at"], "the merge record does not say when it happened"
    written = the_record_of(machine, account["run"])
    assert written["merge"]["cleared"] == record["cleared"]
    assert written["merge"]["accepted"] == [] and written["merge"]["waiver"] is None

    said = done.stdout + done.stderr
    assert "Sam" in said and "the fixture our own tests are built on" in said
    # Routemark never says the value or keeps it: not in what was printed, not
    # on the run, not in the commit message. The file itself does merge, because
    # clearing a finding is the user saying that value is not a credential.
    assert SYNTHETIC_KEY not in done.stdout + done.stderr
    assert SYNTHETIC_KEY not in json.dumps(written)
    assert SYNTHETIC_KEY not in git(repo, "log", "-1", "--format=%B", record["commit"])
    assert (repo / "leak.env").read_text() == f"API_KEY={SYNTHETIC_KEY}\n"


def test_safe_4_numbers_read_on_one_capture_never_clear_the_findings_of_another(machine):
    """SAFE-4, end to end: the numbers belong to the result they were read on.

    The user reads the judged result, where finding 1 is a fixture of their
    own, and prepares the command to clear it. Before they run it the delegate
    takes that file away and writes a real credential instead, and the result
    is captured again and reviewed. Finding 1 is now the real credential, and
    it is the ONLY finding: nothing else is left to stop the merge, so the one
    thing between the user's reason and a merged credential is that their
    numbers belong to the tree they read them on.
    """
    repo = a_project(machine)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    copy = Path(account["copy"])
    (copy / "zz-fixture.txt").write_text(f"our own fixture {SYNTHETIC_KEY}\n")
    first, was = routemark.judge(machine, account["run"])
    assert first.returncode == 0, first.stdout + first.stderr
    assert [(one["number"], one["path"]) for one in routemark.findings_said(first)] == \
        [(1, "zz-fixture.txt")]

    (copy / "zz-fixture.txt").unlink()
    (copy / "aa-real.env").write_text(f"a note, and then {SYNTHETIC_KEY}\n")
    again, now = routemark.judge(machine, account["run"])
    assert again.returncode == 0 and now["tree"] != was["tree"]
    assert [(one["number"], one["path"]) for one in routemark.findings_said(again)] == \
        [(1, "aa-real.env")], "finding 1 is not the credential the user never saw"
    said, review = routemark.verdict(machine, account["run"], "pass", "controller: a-reviewer",
                                     now["tree"])
    assert said.returncode == 0, said.stdout + said.stderr

    done, record = routemark.merge(machine, account["run"], cleared_by="Sam", tree=was["tree"],
                                   cleared=[(1, "the fixture in zz-fixture.txt")])

    assert routemark.problem(done), done.stdout + done.stderr  # loud and retryable
    assert record is None and now["tree"] in done.stdout + done.stderr
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert not (repo / "aa-real.env").exists(), "a credential merged on numbers read before it existed"
    assert "merge" not in the_record_of(machine, account["run"])


def test_safe_4_clearing_some_of_the_findings_still_blocks_the_merge(machine):
    repo = a_project(machine)
    account, found, _ = a_credential_in_the_result(machine, repo)

    done, record = routemark.merge(machine, account["run"], cleared_by="Sam",
                                   tree=found["tree"],
                                   cleared=[(1, "the fixture our own tests are built on")])

    assert routemark.refused(done) == "SAFE-4", done.stdout + done.stderr
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert "merge" not in the_record_of(machine, account["run"])


def test_safe_4_a_finding_is_not_cleared_by_somebody_who_will_not_give_a_name(machine):
    repo = a_project(machine)
    account, found, _ = a_credential_in_the_result(machine, repo)

    done, record = routemark.merge(machine, account["run"], tree=found["tree"],
                                   cleared=[(1, "a fixture"), (2, "a fixture")])

    assert routemark.problem(done), done.stdout + done.stderr  # loud and retryable, not a hard stop
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert "merge" not in the_record_of(machine, account["run"])


def test_safe_4_a_credential_typed_where_a_number_belongs_is_never_echoed_back(machine):
    """The charter: credentials do not leak into logs. What the user typed is what leaks.

    `--clear-credential <a key>:a fixture` is a mistake anybody could make with
    a key on the clipboard. The command line says the argument is wrong; it
    must not say the argument.
    """
    repo = a_project(machine)
    account, found, _ = a_credential_in_the_result(machine, repo)

    # SAFE-4 lets the user clear a credential finding by its number, and JUDGE-4
    # lets them accept one the same way. Those two, named here, because a test
    # that iterated over whatever it was handed would pass over nothing at all.
    assert set(routemark.what_takes_a_finding_number()) == {"a clearing", "an acceptance"}

    for what in routemark.what_takes_a_finding_number():
        done = routemark.merge_typing(machine, account["run"], what, typed=SYNTHETIC_KEY,
                                      reason="a fixture of ours", cleared_by="Sam",
                                      tree=found["tree"])
        assert routemark.problem(done), (what, done.stdout + done.stderr)
        assert SYNTHETIC_KEY not in done.stdout + done.stderr, "the key was said back to the user"
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert "merge" not in the_record_of(machine, account["run"])


def test_safe_4_a_finding_number_is_a_plain_number_and_nothing_that_merely_looks_like_one(machine):
    """"01", " 1", "+1", "1.0": each is somebody's number for something else, not finding 1."""
    repo = a_project(machine)
    account, found, _ = a_credential_in_the_result(machine, repo)

    # SAFE-4 lets the user clear a credential finding by its number, and JUDGE-4
    # lets them accept one the same way. Those two, named here, because a test
    # that iterated over whatever it was handed would pass over nothing at all.
    assert set(routemark.what_takes_a_finding_number()) == {"a clearing", "an acceptance"}

    for what in routemark.what_takes_a_finding_number():
        for number in ("01", " 1", "+1", "1.0", "1_0", "０１", ""):
            done = routemark.merge_typing(machine, account["run"], what, typed=number,
                                          reason="a fixture of ours", cleared_by="Sam",
                                          tree=found["tree"])
            assert routemark.problem(done), (what, number, done.stdout + done.stderr)
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert "merge" not in the_record_of(machine, account["run"])


def test_safe_4_clearing_a_credential_finding_does_not_stand_in_for_a_review(machine):
    """The two checks are independent in both directions: this is the other one."""
    repo = a_project(machine)
    account, found, _ = a_credential_in_the_result(machine, repo, verdict=None)

    done, record = routemark.merge(machine, account["run"], cleared_by="Sam",
                                   tree=found["tree"],
                                   cleared=[(1, "a fixture"), (2, "a fixture")])

    assert routemark.refused(done) == "MERGE-2", done.stdout + done.stderr
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]


# --- MERGE-3 ------------------------------------------------------------------


def test_merge_3_a_merge_reclaims_the_copy_the_store_and_the_export_and_keeps_the_record(machine):
    """MERGE-3: "After a merge or an abandoned attempt, the private copy... are reclaimed." """
    repo = a_project(machine)
    account, found = reviewed(machine, repo)
    working_area = routemark.working_area_of(machine, account["run"])
    # The three places MERGE-3 names, said here rather than taken on trust: a
    # test that walked whatever it was handed would pass over nothing at all.
    assert set(working_area) == {"copy", "store", "export"}, working_area
    assert all(where.is_dir() for where in working_area.values()), working_area

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr

    assert not any(where.exists() for where in working_area.values()), \
        f"a merge left the attempt's working area behind: {working_area}"
    kept = the_record_of(machine, account["run"])
    assert kept["merge"]["commit"] == record["commit"], "the track record did not survive the reclaim"
    assert kept["reclaimed"]["at"]


def test_merge_3_clean_up_is_the_backstop_and_never_touches_a_run_still_in_flight(machine):
    repo = a_project(machine)
    finished, found = reviewed(machine, repo)
    merged, record = routemark.merge(machine, finished["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr
    started, live = routemark.delegate(machine, repo)
    assert started.returncode == 0

    left_behind = routemark.a_working_area_a_finished_run_left_behind(machine, finished["run"])
    orphan = routemark.an_orphan_working_area(machine)

    done, report = routemark.clean_up(machine)
    assert done.returncode == 0, done.stdout + done.stderr

    assert not left_behind.exists() and not orphan.exists()
    assert Path(live["copy"]).is_dir(), "clean-up took the working area of a run still in flight"
    said = done.stdout + done.stderr
    assert finished["run"] in said and str(orphan) in said, "it did not say what it took"


def test_merge_3_a_chain_is_reclaimed_whole_when_whichever_attempt_holds_it_merges(machine):
    """MERGE-3: "After a merge or an abandoned attempt, the private copy... are reclaimed."

    A chain of attempts shares one private copy and each has a store and an
    export of its own. Only the last of them merges, and an attempt that was
    carried on is neither merged nor abandoned, so nothing else would ever come
    back for it. All of it goes; both records stay, because the records are the
    track record and the working area is not.
    """
    repo = a_project(machine)
    started, first = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, first["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, first["run"], "fail", None, found["tree"],
                                blocking=["the greeting is not capitalised"])
    assert said.returncode == 0, said.stdout + said.stderr
    # Read before the next attempt takes the copy over: from then on the copy
    # is the chain's, and this run has nothing of its own to ask about.
    firsts = routemark.working_area_of(machine, first["run"])

    carried, second = routemark.delegate(machine, repo, after=first["run"])
    assert carried.returncode == 0, carried.stdout + carried.stderr
    assert second["resumed"] is True, "the chain did not carry the first attempt's work on"
    judged, again = routemark.judge(machine, second["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, second["run"], "pass", None, again["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    seconds = routemark.working_area_of(machine, second["run"])
    for whose in (firsts, seconds):
        assert set(whose) == {"copy", "store", "export"}, whose

    assert firsts["copy"] == seconds["copy"], "the chain did not share one copy"
    assert firsts["store"] != seconds["store"] and firsts["export"] != seconds["export"]
    # One shared copy, and a store and an export each: five places, not four
    # and not none.
    everything = {*firsts.values(), *seconds.values()}
    assert len(everything) == 5, everything
    assert all(where.is_dir() for where in everything), everything

    done, record = routemark.merge(machine, second["run"])
    assert done.returncode == 0, done.stdout + done.stderr

    left = [where for where in sorted(everything) if where.exists()]
    assert left == [], f"the chain's working area outlived the merge: {left}"
    assert the_record_of(machine, first["run"])["resumed_as"] == second["run"], \
        "the earlier attempt's record did not survive the reclaim"
    assert the_record_of(machine, second["run"])["merge"]["commit"] == record["commit"]


def test_merge_3_routemark_never_deletes_a_harness_session_and_shows_the_user_how(machine):
    """MERGE-3: "A harness's own sessions stay with the harness and the user, as they do
    when the user works in it by hand: Routemark never deletes one. It shows the sessions
    it started... with the harness's own delete command for the user to run."

    Asked of the harness itself, not of Routemark: Routemark's own view would
    read the same whether the session was there or gone. Through both ends of a
    run's life -- one that merged, one that was abandoned -- the session is
    still the harness's, and the harness was never asked to drop it.
    """
    repo = a_project(machine)
    account, found = reviewed(machine, repo)
    merged, _ = routemark.merge(machine, account["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr

    dropped, going = routemark.delegate(machine, repo)
    assert dropped.returncode == 0, dropped.stdout + dropped.stderr
    assert routemark.abandon(machine, going["run"]).returncode == 0

    shown, rows = routemark.sessions(machine)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    by_run = {run_id: row for row in rows for run_id in row["runs"]}
    assert set(by_run) == {account["run"], going["run"]}, rows

    still_there = fake_harness.sessions_the_harness_has(machine)
    for run_id, row in by_run.items():
        assert row["session"] in still_there, \
            f"the harness no longer has the session run {run_id} started"
        assert row["session"] in (row["forget"] or ""), \
            "the user was not given the harness's own command for that session"
    assert not fake_harness.the_harness_was_asked_to_delete_a_session(machine), \
        "something ran the harness's delete command"

    # The backstop takes working areas away too, and it is no exception.
    cleaned, _ = routemark.clean_up(machine)
    assert cleaned.returncode == 0, cleaned.stdout + cleaned.stderr
    assert fake_harness.sessions_the_harness_has(machine) == still_there
    assert not fake_harness.the_harness_was_asked_to_delete_a_session(machine)


def test_merge_3_an_abandoned_attempt_is_reclaimed_and_disk_use_is_seen_per_project(machine):
    repo = a_project(machine)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0

    before, rows = routemark.disk(machine)
    assert before.returncode == 0, before.stdout + before.stderr
    mine = [row for row in rows if row["project"] == str(repo.resolve())]
    assert len(mine) == 1 and mine[0]["runs"] == 1 and mine[0]["bytes"] > 0

    done = routemark.abandon(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert not Path(account["copy"]).exists()
    assert the_record_of(machine, account["run"])["abandoned"]["at"]

    after, rows = routemark.disk(machine)
    now = [row for row in rows if row["project"] == str(repo.resolve())][0]
    assert now["bytes"] < mine[0]["bytes"], "abandoning the attempt freed nothing"


def test_safe_4_a_credential_the_delegate_said_out_loud_is_nowhere_afterwards(machine):
    """The charter: "Credentials do not leak into results, logs or merged work."

    A delegate that prints one. Routemark keeps what the delegate said -- it is
    what a diagnosis and an attribution are read off -- so this is the one
    place a value it never asked for lands in a file of Routemark's own. It is
    out of everything: what the command printed, and every byte anywhere under
    Routemark's state home afterwards.
    """
    repo = a_project(machine)
    # The witness rides in on the same line as the key: same capture, same
    # remover, same file at the end of it. If what Routemark kept holds the one
    # and not the other, the remover did its work and nothing else was lost.
    a_hostile_delegate(
        machine, f"  echo 'here is the key: {SYNTHETIC_KEY}, and also THE-DELEGATE-SAID-THIS'")
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr

    said = started.stdout + started.stderr
    scan = routemark.credential_scan_at_stop(machine, account["run"])
    assert scan["hits"], "what the delegate said out loud was never scanned"
    for hit in scan["hits"]:
        assert hit["kind"] in said, f"the scan found {hit['kind']} and never said so"
    assert SYNTHETIC_KEY not in said, "the value was printed back to the user"
    assert SYNTHETIC_KEY not in everything_routemark_kept(
        machine, account, witness="THE-DELEGATE-SAID-THIS"), \
        "the value is somewhere under Routemark's own state home"


def test_safe_4_a_credential_the_delegate_left_in_its_copy_is_said_when_the_attempt_stops(machine):
    """SAFE-4: "Results are scanned for credentials when an attempt stops."

    The value stays where the delegate put it: the copy is the result, and
    Routemark does not reach into a delegate's work and edit it. What SAFE-4
    asks is that the user is told at once -- what kind and where, never the
    value -- that the scan is on the run to read, and that the result does not
    merge until the user has dealt with it in person.

    There is no number here. A number is the place of a finding in the scan of
    one captured result, and this attempt has not been captured, so a number
    now would be a number of nothing and could be typed back as one that is.
    """
    repo = a_project(machine)
    a_hostile_delegate(machine, f"  printf 'API_KEY={SYNTHETIC_KEY}\\n' > leak.env")
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr

    scan = routemark.credential_scan_at_stop(machine, account["run"])
    assert {(hit["path"], hit["line"]) for hit in scan["hits"]} == {("leak.env", 1)}, scan
    said = started.stdout + started.stderr
    for hit in scan["hits"]:
        assert hit["kind"] in said, f"the scan found {hit['kind']} and never said so"
    assert "leak.env" in said, "the user was not told where it is"

    # Never the value: not said, and nowhere under the home but the delegate's
    # own work, which Routemark does not reach into and edit.
    copy = Path(account["copy"])
    assert SYNTHETIC_KEY not in said, "the value was printed back to the user"
    assert SYNTHETIC_KEY not in everything_routemark_kept(
        machine, account, copy, witness="leak.env"), \
        "the value is somewhere Routemark keeps, outside the delegate's own work"
    assert SYNTHETIC_KEY in (copy / "leak.env").read_text(), \
        "Routemark edited the delegate's own work"

    # And it does not merge, however the review went.
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    done, record = routemark.merge(machine, account["run"])
    assert routemark.refused(done) == "SAFE-4", done.stdout + done.stderr
    assert record is None
    assert not (repo / "leak.env").exists()
    # The export is the same result written out for the checks and the
    # reviewer, so it holds the value too, and is reclaimed with the rest.
    assert SYNTHETIC_KEY not in everything_routemark_kept(
        machine, account, copy, found["export"],
        witness="leak.env"), "the value is somewhere Routemark keeps"


def test_safe_4_a_working_area_is_scanned_before_clean_up_takes_it_away(machine):
    """SAFE-4: "Results are scanned for credentials when an attempt stops, when it is
    judged, and when it is cleaned up."

    Two kinds of working area reach `clean-up`: one a finished run left behind,
    and one no run record owns at all. The second has no run to record anything
    on, so what SAFE-4 asks of it is what it asks of the first -- that the user
    is told what is being carried out of the door, kind and place and never the
    value. Nothing here stops or skips the removal: it is a report.
    """
    repo = a_project(machine)
    finished, found = reviewed(machine, repo)
    merged, _ = routemark.merge(machine, finished["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr

    left_behind = routemark.a_working_area_a_finished_run_left_behind(
        machine, finished["run"], {"left-behind.env": f"API_KEY={SYNTHETIC_KEY}\n"})
    orphan = routemark.an_orphan_working_area(
        machine, {"nobody-owns-this.env": f"API_KEY={SYNTHETIC_KEY}\n"})

    done, report = routemark.clean_up(machine)
    assert done.returncode == 0, done.stdout + done.stderr

    assert not left_behind.exists() and not orphan.exists(), \
        "what the scan found stopped or skipped the removal"

    # The orphan has no run to record anything on, so what was found comes back
    # with what was removed. The finished run has one, and it goes there.
    of_the_orphan = routemark.what_a_clean_up_found(report, orphan)
    assert of_the_orphan is not None, "the orphan was taken away without being scanned"
    assert [(hit["path"], hit["line"]) for hit in of_the_orphan["hits"]] == \
        [("nobody-owns-this.env", 1), ("nobody-owns-this.env", 1)], of_the_orphan
    of_the_finished = routemark.credential_scan_at_reclaim(machine, finished["run"])
    assert of_the_finished is not None, "the finished run's area was taken away without being scanned"
    assert [hit["path"] for hit in of_the_finished["hits"]] == \
        ["left-behind.env", "left-behind.env"], of_the_finished

    # Kind and place, never the value: not in either report, not in what was
    # said, and not in anything kept afterwards.
    said = done.stdout + done.stderr
    for hit in of_the_orphan["hits"] + of_the_finished["hits"]:
        assert hit["kind"] and hit["kind"] in said, f"{hit} was found and never said"
    assert SYNTHETIC_KEY not in said
    assert SYNTHETIC_KEY not in json.dumps([of_the_orphan, of_the_finished])
    assert SYNTHETIC_KEY not in everything_routemark_kept(
        machine, finished, witness="left-behind.env")


def test_safe_4_a_working_areas_own_name_is_never_said_back(machine):
    """The charter: "Credentials do not leak into results, logs or merged work."

    A working area is a directory, and a directory's name is text somebody
    chose. A delegate on an open project can make one, and a user pasting a key
    where a path belongs can too. `clean-up` says what it takes away and hands
    the list back, so the name goes through the remover everywhere it is said
    or returned, the same as anything else that came from outside.
    """
    repo = a_project(machine)
    routemark.delegate(machine, repo)  # a state home, and a run to leave alone
    orphan = routemark.an_orphan_working_area(machine, called=SYNTHETIC_KEY)

    done, report = routemark.clean_up(machine)
    assert done.returncode == 0, done.stdout + done.stderr

    assert not orphan.exists(), "it was not taken away"
    assert report["removed"], "clean-up handed back no account of what it took"
    assert SYNTHETIC_KEY not in done.stdout + done.stderr, "the name was said back"
    assert SYNTHETIC_KEY not in json.dumps(report), "the name was handed back"


def test_safe_4_a_file_the_scanner_could_not_read_blocks_the_merge_until_it_is_cleared(machine):
    """SAFE-4: "A scan that could not finish is not a clean scan. A hit, or a file that
    could not be scanned, blocks the merge until the user, named and in person, clears
    that finding with a reason."

    No surgery on the record here: the delegate leaves behind a file too big
    for the scanner to read, and the whole path runs for real -- the scanner
    marks it, the judgement carries it, it is numbered where the user can see
    it, the merge refuses on it, and the user clears that number in person with
    a reason. A fixture of a scan would only be a guess at what the scanner
    writes; this is what it writes.
    """
    repo = a_project(machine)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    (Path(account["copy"]) / "big.bin").write_bytes(
        b"0" * routemark.more_than_the_scanner_will_read())

    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr

    # It is a finding with a number, said where the user reads the result,
    # because the number is the only way past it.
    numbered = routemark.findings_said(judged)
    assert [(one["number"], one["path"]) for one in numbered] == [(1, "big.bin")], numbered
    assert "reason" in numbered[0], "the user was not told it could not be scanned"

    done, record = routemark.merge(machine, account["run"])
    assert routemark.refused(done) == "SAFE-4", done.stdout + done.stderr
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]

    # And the one way past it: the user, named, with a reason, on the tree they read.
    done, record = routemark.merge(machine, account["run"], cleared_by="Sam",
                                   tree=found["tree"],
                                   cleared=[(1, "our own fixture; I looked at it myself")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert record["cleared"][0]["number"] == 1 and record["cleared"][0]["by"] == "Sam"
    assert (repo / "big.bin").is_file(), "what the user cleared did not merge"


def test_safe_4_a_scan_that_is_not_the_scanners_own_blocks_the_merge(machine):
    """A record of another shape says nothing about whether the result is clean, so it fails closed."""
    repo = a_project(machine)
    account, found = reviewed(machine, repo)

    kinds = routemark.scans_that_are_not_the_scanners_own()
    assert kinds, "there is no such thing as a record of the wrong shape"
    for what_it_is, scan in kinds:
        routemark.the_recorded_scan_is(machine, account["run"], scan)
        done, record = routemark.merge(machine, account["run"],
                                       waive={"by": "Sam", "reason": "merge it anyway"})
        assert routemark.refused(done) == "SAFE-4", (what_it_is, done.stdout + done.stderr)
        assert record is None, what_it_is
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"]
    assert "merge" not in the_record_of(machine, account["run"])
