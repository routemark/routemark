"""JUDGE-5: an adversarial review is recorded beside the Controller's review and never replaces it.

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). To move it: `git mv
tests/guarantees/test_judge_5_adversarial_review_guarantees.py tests/charter/`
and nothing else. Like the other guarantee tests it drives Routemark the way a
user does -- through its command line, on a pretend machine, against a fake
harness -- and never touches the real state home, a real harness or a provider.
Nothing here spells a flag, an exit code other than success, a sentence
Routemark prints, or a path inside the state home: that is the command line's
shape and lives in `tests/support/routemark_driver.py`, and so does how a test
says "this verdict is an adversarial one".

The founder, 2026-09-21: the Controller reviews the work, and that review is
the one a merge needs. An adversarial review is optional. "It is recorded as
adversarial, beside the Controller's review: it never replaces that review, and
a merge reads the Controller's review and nothing else." An adversarial fail
does not block a merge by itself: it is on the record and shown, the Controller
decides what to do about it, and if it agrees it records its OWN fail, which
blocks.

So two things are held, the second in both directions:

* on the record, an adversarial verdict is kept beside the Controller's review
  and the Controller's review is what it was;
* the merge goes by the Controller's review alone. A Controller's pass with an
  adversarial fail beside it merges exactly the judged tree. A Controller's fail
  with an adversarial pass beside it does not merge, and neither does an
  adversarial pass with no Controller's review at all: both are MERGE-2's
  existing refusal, and the user's repository is left where it was.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import git, reviewed  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

ANOTHER_REVIEWER = {"harness": "another-harness", "model": "a-model-of-another-family"}


def an_adversarial_verdict(machine, account, found, verdict, blocking=()):
    said, review = routemark.verdict(machine, account["run"], verdict, None, found["tree"],
                                     blocking=blocking, adversarial=True, **ANOTHER_REVIEWER)
    assert said.returncode == 0, said.stdout + said.stderr
    assert review["verdict"] == verdict, "the driver handed back something other than what was recorded"
    return review


def test_judge_5_an_adversarial_verdict_is_kept_beside_the_controllers_review_and_never_over_it(machine):
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict="pass")
    the_controllers = the_record_of(machine, account["run"])["review"]
    assert the_controllers["verdict"] == "pass"

    first = an_adversarial_verdict(machine, account, found, "fail", blocking=["it does not do the task"])
    second = an_adversarial_verdict(machine, account, found, "pass")

    record = the_record_of(machine, account["run"])
    assert record["review"] == the_controllers, \
        "an adversarial verdict changed the Controller's review on the record"
    assert record["adversarial_reviews"] == [first, second], \
        "the adversarial verdicts are not on the record side by side, in the order given"
    assert [(review["harness"], review["model"]) for review in record["adversarial_reviews"]] == \
        [tuple(ANOTHER_REVIEWER.values())] * 2
    assert all(review["tree"] == found["tree"] for review in record["adversarial_reviews"])


def test_judge_5_a_controllers_pass_merges_the_judged_tree_whatever_an_adversarial_review_said(machine):
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict="pass")
    an_adversarial_verdict(machine, account, found, "fail", blocking=["it does not do the task"])

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, \
        "an adversarial fail blocked a merge the Controller's review passed: " + done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"], \
        "the commit that landed does not carry the tree that was judged"
    assert git(repo, "rev-parse", "HEAD") == record["commit"]
    # Both are still on the record of the merged run: the fail was not lost by merging past it.
    kept = the_record_of(machine, account["run"])
    assert kept["review"]["verdict"] == "pass"
    assert [review["verdict"] for review in kept["adversarial_reviews"]] == ["fail"]


def test_judge_5_an_adversarial_pass_does_not_merge_what_the_controllers_review_failed(machine):
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict="fail", blocking=["it is wrong"])
    an_adversarial_verdict(machine, account, found, "pass")

    done, record = routemark.merge(machine, account["run"])
    assert routemark.refused(done) == "MERGE-2", \
        "an adversarial pass stood in for the Controller's review: " + done.stdout + done.stderr
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"], "something merged"
    assert "merge" not in the_record_of(machine, account["run"])


def test_judge_5_an_adversarial_pass_alone_is_not_the_review_a_merge_needs(machine):
    """An adversarial review may be given before the Controller has reviewed. It
    is recorded, and the merge still waits for the Controller's review."""
    repo = a_project(machine)
    account, found = reviewed(machine, repo, verdict=None)
    an_adversarial_verdict(machine, account, found, "pass")
    assert "review" not in the_record_of(machine, account["run"])

    done, record = routemark.merge(machine, account["run"])
    assert routemark.refused(done) == "MERGE-2", \
        "an adversarial pass stood in for the Controller's review: " + done.stdout + done.stderr
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"], "something merged"
