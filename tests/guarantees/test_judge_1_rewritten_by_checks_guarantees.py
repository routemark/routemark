"""JUDGE-1: a check that rewrote what it was checking is detected, said, and the folder put back.

"Every check and every reviewer works on that tree and nothing else." Every check, and then the
Controller's review, is handed one writable folder written out from the judged tree. A check that
rewrites a tracked file there (a formatter run with `--write`, say) changes what every later check
reads and what the Controller reviews, while what merges is the judged tree. On `0.1.1` two checks
both exited 0, the second only on the first one's bytes, and the file that landed held the
delegate's own.

The founder's decisions of 2026-12-02 (`docs/founder-answers.md`, "the freeze, and the pre-pilot
round", decisions 2 and 7):

* detect it and say so, naming the files; no fresh copy per check;
* then write the checks folder out again from the judged tree, only when something differed, so
  the Controller reviews what will merge;
* keep the paths on the judgement as `rewritten_by_checks`, a list, there only when it holds
  something, on the catch-up's record too, so `merge` says it as well as `judge`;
* no stop, no status: each check's exit code is the fact it always was.

Files a build writes that are not in the judged tree do not trip it.

Driven through the command line, on the pretend machine, against the fake harness.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES as FILE  # noqa: E402
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_guarantees import git  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

THE_KEY = "rewritten_by_checks"
REWRITTEN = "rewritten by the first check"

# As a formatter run with `--write` does: the first check changes a tracked file the delegate produced.
REWRITES = f"printf '{REWRITTEN}\\n' > {FILE}"
# And a later check that exits 0 only on the rewritten bytes.
READS_THE_REWRITE = f"grep -q '{REWRITTEN}' {FILE}"
# What a build does: it writes a file that is in no tree, and changes none that is.
BUILDS = "mkdir -p build && printf 'built\\n' > build/output.bin"


def judged_once(machine: Machine, repo: Path, hidden=None):
    started, account = routemark.delegate(machine, repo, hidden=hidden)
    assert started.returncode == 0 and account, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0 and found, judged.stdout + judged.stderr
    return account, judged, found


def test_a_check_that_rewrote_a_tracked_file_is_named_on_the_judgement(machine):
    """Decision 7: the paths are kept, as a list, on the judgement."""
    repo = a_project(machine, checks=[REWRITES, READS_THE_REWRITE])
    _, _, found = judged_once(machine, repo)
    assert [check["exit_code"] for check in found["checks"]] == [0, 0], found["checks"]
    assert found.get(THE_KEY) == [FILE], found.get(THE_KEY)


def test_judge_says_which_check_changed_which_file(machine):
    """Decision 2, "say so": in the plain lines a person reads, before the review."""
    repo = a_project(machine, checks=[REWRITES, READS_THE_REWRITE])
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0 and account, started.stdout + started.stderr
    said = routemark.judge_said(machine, account["run"])
    told = said.stdout + said.stderr
    assert said.returncode == 0, told
    assert f"Check 1 changed {FILE}" in told, told
    # Said as what Routemark knows (his "Yes, all parts", 2026-12-03): a later check ran in the changed folder;
    # whether it read that file is not known.
    assert "a check after this one ran with the change in place" in told and "read the change" not in told, told


def test_the_checks_folder_is_put_back_so_the_review_reads_what_merges(machine):
    """Decision 2, B: after the checks the folder holds the judged tree again, not the rewrite."""
    repo = a_project(machine, checks=[REWRITES, READS_THE_REWRITE])
    account, _, found = judged_once(machine, repo)
    reviewed = (Path(found["export"]) / FILE).read_text()
    assert REWRITTEN not in reviewed, "the Controller would review bytes that do not merge"
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged, _ = routemark.merge(machine, account["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert (repo / FILE).read_text() == reviewed, "what landed is not what the review read"


def test_a_hidden_check_that_read_a_visible_checks_rewrite_is_named_too(machine):
    """The same with the later check held back as hidden acceptance."""
    repo = a_project(machine, checks=[REWRITES])
    hidden = routemark.hidden_acceptance(machine, [READS_THE_REWRITE])
    _, _, found = judged_once(machine, repo, hidden=hidden)
    assert found.get(THE_KEY) == [FILE], found.get(THE_KEY)
    assert REWRITTEN not in (Path(found["export"]) / FILE).read_text()


def test_what_a_build_writes_outside_the_tree_does_not_trip_it(machine):
    """A build-and-test sequence still works, and nothing is said of it: no key, no line."""
    repo = a_project(machine, checks=[BUILDS, "test -f build/output.bin"])
    account, judged, found = judged_once(machine, repo)
    assert [check["exit_code"] for check in found["checks"]] == [0, 0], found["checks"]
    assert THE_KEY not in found, found.get(THE_KEY)
    said = routemark.judge_said(machine, account["run"])
    assert " changed " + FILE not in said.stdout + said.stderr


def test_checks_that_change_nothing_leave_no_key(machine):
    """There only when it holds something: an ordinary run's judgement is as it was."""
    repo = a_project(machine, checks=["test -f " + FILE])
    _, _, found = judged_once(machine, repo)
    assert THE_KEY not in found, found


def test_the_merge_says_it_again_and_adds_no_stop(machine):
    """Decision 7: `merge` says it from the record; decision 2: the merge is not held."""
    repo = a_project(machine, checks=[REWRITES, READS_THE_REWRITE])
    account, _, found = judged_once(machine, repo)
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged, record = routemark.merge(machine, account["run"])
    told = merged.stdout + merged.stderr
    assert merged.returncode == 0 and record, told
    assert FILE in merged.stderr and "changed" in merged.stderr, merged.stderr
    assert "What is merging is the judged tree, without that change." in merged.stderr, merged.stderr
    assert "did not read" not in merged.stderr, merged.stderr
    assert REWRITTEN not in (repo / FILE).read_text(), "what landed is not the judged tree's file"


def test_the_catch_up_after_a_moved_branch_names_it_on_its_own_record(machine):
    """The same on the catch-up path: the combined tree's checks run in a folder of their own."""
    repo = a_project(machine, checks=[REWRITES, READS_THE_REWRITE])
    account, _, found = judged_once(machine, repo)
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    (repo / "landed.txt").write_text("the user's own work\n")
    git(repo, "add", "--", "landed.txt")
    git(repo, "commit", "-q", "-m", "the user landed this while the delegate worked")

    merged, _ = routemark.merge(machine, account["run"])
    told = merged.stdout + merged.stderr
    assert merged.returncode == 0, told
    caught = routemark.caught_up(machine, account["run"])
    assert caught and caught.get(THE_KEY) == [FILE], caught
    assert FILE in merged.stderr and "changed" in merged.stderr, merged.stderr
    assert "What is merging is the combined tree, without that change." in merged.stderr, merged.stderr
    assert REWRITTEN not in (repo / FILE).read_text()
