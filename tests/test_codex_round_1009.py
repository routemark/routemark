"""Codex's round on the hold (the round of 2026-10-09, `docs/reviews/round-2026-10-09/REPORT.md`): three
findings, none a blocker, each fixed here with its test.

1. A held attempt whose own review said fail is a failed review, counted by the report and the track record:
   the hold alone is not a failure, the review is (FAILED_ATTEMPT_DEFINITION; AGENTS.md's one sentence).
   Since the report build (the founder's 1 A of 2026-10-08) it is counted as sent back, not as a failure.
2. Attributing a held run that did not fail says it was held and stopped with a reason, never "the failure".
3. `_Hold` takes no `say`: nothing read it.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))

from routemark import delegate, report  # noqa: E402
from test_console import ended, plant, rid  # noqa: E402
from test_deleg_11_hold_said import HELD, _held_record  # noqa: E402
from test_discover import machine  # noqa: E402,F401  (fixture)


def test_a_held_attempt_whose_review_said_fail_is_sent_back_and_a_hold_alone_is_neither():
    """Since the founder's 1 A of 2026-10-08 an attempt its own review sent back is not a failure; a held one
    whose review said fail is still counted, as sent back."""
    held = _held_record()
    assert report._failed_or_sent_back(held) is None, "a hold alone is not a failure, nor sent back"
    reviewed = _held_record(review={"verdict": "fail", "harness": "codex", "model": "m", "recorded": "x"})
    assert report._failed_or_sent_back(reviewed) == "sent_back", (
        "a held attempt whose own review said fail disappeared from the work sent back")


def test_attributing_a_held_run_that_did_not_fail_says_it_was_held_and_stopped_with_a_reason(machine):
    run = rid(1)
    plant(run, _held_record())
    said: list[str] = []
    delegate.attribute(run, "delegate", "the budget was passed", say=said.append)
    text = "\n".join(said)
    assert "the failure is attributed" not in text, text
    assert "held" in text and "stopped with a reason" in text and "the delegate" in text, text


def test_a_hold_takes_no_say_since_nothing_read_it():
    assert "say" not in inspect.signature(delegate._Hold.__init__).parameters
