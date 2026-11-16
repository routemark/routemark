"""`docs/reviews/loop-2026-10-21/format6-example.json` is the contract the service's half reads (format 5:
format 4's example with the finding category and the judged checks on the attempt, a head on each check and
the merge's containment; `docs/reviews/team-edition-m6/format4-example.json` was format 4's). What this
package prints for the fake harness, driven as a user drives it, has the example's SHAPE: the same keys
in the same order wherever the example shows one, and a value of the kind the example shows.

The other shape test (`tests/test_organisations.py`) builds the example's merge fact for fact from a record
written by hand; this one makes its document with the commands themselves: a task delegated, judged,
reviewed and merged with a check accepted, and a second run judged and left waiting on its review.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture: the pretend machine)
from test_judge_guarantees import a_project  # noqa: E402

EXAMPLE = json.loads((REPO / "tests/fixtures/summary/format6-example.json").read_text())
# The parts of the example that format 4 added, and the document's and a task's own keys, are compared key
# for key. The example leaves its totals short (`failures`, `reviewers` and `left_out` are empty there, as
# in the format-3 example), so those are not walked.


def _same_shape(made, shown, where):
    """`made` has the shape `shown` shows: a dict's keys in the same order, a list's entries each of the
    first entry's shape, and a plain value of the same kind, or null where the format allows one."""
    if made is None:
        return  # absent: the format says which facts may be, and the test names the ones that must not
    if isinstance(shown, dict):
        assert isinstance(made, dict), f"{where}: {made!r} is not an object"
        assert list(made) == list(shown), f"{where}: the keys differ from the example's, or their order does"
        for key in shown:
            _same_shape(made[key], shown[key], f"{where}.{key}")
    elif isinstance(shown, list):
        assert isinstance(made, list), f"{where}: {made!r} is not a list"
        for number, entry in enumerate(made):
            if shown:
                _same_shape(entry, shown[0], f"{where}[{number}]")
    elif shown is not None:
        assert type(made) is type(shown) or {type(made), type(shown)} == {int, float}, (
            f"{where}: {made!r} is not the kind of value the example shows ({shown!r})")


def test_what_the_commands_print_for_the_fake_harness_has_the_examples_shape(machine):
    repo = a_project(machine, checks=["true", "false"])
    routemark.name_the_organisation(repo, org="northwind", name="orders-app")
    hidden = routemark.hidden_acceptance(machine, ["true"])
    started, account = routemark.delegate(machine, repo, hidden=hidden, controller="codex")
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    done, _ = routemark.merge(machine, account["run"], accept_check=[(2, "A synthetic reason.")])
    assert done.returncode == 0, done.stdout + done.stderr
    again, waiting = routemark.delegate(machine, repo, controller="codex")
    assert again.returncode == 0, again.stdout + again.stderr
    assert routemark.judge(machine, waiting["run"])[0].returncode == 0

    done, document = routemark.summary(machine, org="northwind")
    assert done.returncode == 0, done.stdout + done.stderr
    assert list(document) == list(EXAMPLE), "the document's keys, in the example's order"
    assert document["format"] == EXAMPLE["format"] == 6
    [task], [shown] = document["tasks"], EXAMPLE["tasks"]
    assert list(task) == list(shown), "a task's keys, in the example's order"
    assert task["merge"] is not None and task["harness_version"] is not None, task
    for part in ("runs", "controller", "harness_version", "merge"):
        _same_shape(task[part], shown[part], f"tasks[0].{part}")
    assert task["merge"]["checks"] == shown["merge"]["checks"], "the example's three checks, fact for fact"
    assert task["runs"][0]["checks"] == shown["runs"][0]["checks"], "the judged attempt's checks, fact for fact"
    assert task["merge"]["containment"] == shown["merge"]["containment"] == "open", task["merge"]
    assert (task["controller"], task["merge"]["cleared"], task["merge"]["waived"]) == ("codex", 0, None)
    assert task["merge"]["combined_checks_passed"] is None and task["merge"]["tree"] == found["tree"]
    _same_shape(document["projects"], EXAMPLE["projects"], "projects")
    # An attempt's own numbers are format 3's, pinned where they were built: its keys alone here.
    assert len(document["attempts"]) == 2
    assert all(list(row) == list(EXAMPLE["attempts"][0]) for row in document["attempts"])
    _same_shape(document["waiting"], EXAMPLE["waiting"], "waiting")
    assert [(line["run"], line["waits_on"], line["controller"]) for line in document["waiting"]] == [
        (waiting["run"], "review", "codex")]
    for name in ("headline", "baseline", "direct"):
        assert set(EXAMPLE[name]) <= set(document[name]), name
