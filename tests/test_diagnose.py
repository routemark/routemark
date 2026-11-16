"""FIX-2, FIX-6: what Routemark reads exactly about how an attempt ended, and nothing it would have to guess.

Until the who-concludes round (the founder, 2026-09-24) this module sorted a
failed attempt into one of seven causes by matching words anywhere in what the
harness printed, and wrote advice for each. On the rounds 2 and 3 night the
first pattern it tried matched words about logins inside a file the delegate
had READ, and a used-up quota was called "not logged in". The causes, the
patterns and the advice are gone; what is left rests on facts only.
"""

from __future__ import annotations

import ast
import inspect

from routemark import diagnose


def test_the_public_surface_is_four_readings_of_a_run():
    """`did_work`, `ended_by_signal`, `ended_in_error` and `failed`: each reads a record's own facts.
    `ended_in_error` came with Codex's C4 and C6 (the harness's own field for its last call)."""
    public = [name for name in vars(diagnose) if not name.startswith("_") and name.islower()
              and callable(getattr(diagnose, name))]
    assert public == ["did_work", "ended_by_signal", "ended_in_error", "failed"]


def test_the_module_names_no_cause_and_reads_no_words():
    """No category list, no pattern, no advice: nothing here reads what a harness or a model wrote."""
    source = inspect.getsource(diagnose)
    tree = ast.parse(source)
    names = {getattr(n, "id", None) or getattr(n, "attr", None) or getattr(n, "name", None)
             for n in ast.walk(tree)}
    assert not names & {"CATEGORIES", "_PATTERNS", "_ACTIONS", "_classify", "diagnose", "re",
                        "Refusal", "Problem", "subprocess", "open", "Path", "state"}
    for category in ("not-logged-in", "provider-key", "quota-or-rate-limit", "no-network"):
        assert category not in source


# --- did this run do work (N-1) ------------------------------------------------


def test_a_run_with_a_session_did_work():
    """N-1: a harness that answered with a session id got as far as running."""
    assert diagnose.did_work({"session": "ses_abc"}) is True


def test_a_run_with_a_finished_step_did_work():
    assert diagnose.did_work({"usage": {"steps": 24, "input": 0, "output": 0}}) is True


def test_a_run_with_any_non_zero_usage_did_work():
    assert diagnose.did_work({"usage": {"input": 55647, "output": 0}}) is True
    assert diagnose.did_work({"usage": {"cache": {"read": 600, "write": 0}}}) is True


def test_a_run_that_reported_nothing_did_no_work():
    assert diagnose.did_work({}) is False
    assert diagnose.did_work({"session": None, "usage": None}) is False
    assert diagnose.did_work({"usage": {"steps": 0, "input": 0, "output": 0,
                                        "cache": {"read": 0, "write": 0}}}) is False


def test_an_ordinary_exit_code_says_nothing_about_a_signal():
    assert diagnose.ended_by_signal(1) is None
    assert diagnose.ended_by_signal(0) is None
    assert diagnose.ended_by_signal(None) is None
    assert diagnose.ended_by_signal(-15) == "ended by signal 15 (SIGTERM)"
    assert diagnose.ended_by_signal(-9) == "ended by signal 9 (SIGKILL)"


# --- did this attempt fail: its exit code, or it did no work (FIX-2) ----------

ENDED = "2026-09-24T01:00:00+00:00"
WORK = {"session": "ses_1", "usage": {"steps": 3, "input": 10, "output": 5}}


def test_an_attempt_that_exited_non_zero_failed_whether_or_not_it_did_work():
    """The quota after 43 steps: work, then exit 1. It failed; whether it holds a result is judge's."""
    assert diagnose.failed({"ended": ENDED, "exit_code": 1, **WORK}) is True
    assert diagnose.failed({"ended": ENDED, "exit_code": 1}) is True
    assert diagnose.failed({"ended": ENDED, "exit_code": -15, **WORK}) is True


def test_an_attempt_that_exited_0_having_done_no_work_failed():
    """Prime exits 0 on a provider's refusal; FIX-2: "or ends having done no work". No words are read."""
    assert diagnose.failed({"ended": ENDED, "exit_code": 0, "session": None, "usage": None}) is True


def test_an_attempt_that_exited_0_having_done_work_did_not_fail():
    assert diagnose.failed({"ended": ENDED, "exit_code": 0, **WORK}) is False


def test_a_harness_never_found_or_never_started_failed():
    """No exit code at all (never found, or a Problem before the harness), or None (could not start)."""
    assert diagnose.failed({"ended": ENDED}) is True
    assert diagnose.failed({"ended": ENDED, "exit_code": None}) is True


def test_a_person_stopping_it_is_not_a_failure():
    assert diagnose.failed({"ended": ENDED, "exit_code": -15, "interrupted": {"at": ENDED, "by": "Ctrl-C"}}) is False
    assert diagnose.failed({"ended": ENDED, "exit_code": -15, "stopped": {"at": ENDED}}) is False


def test_a_run_still_going_or_the_controllers_own_work_has_not_failed():
    assert diagnose.failed({"exit_code": 1}) is False
    assert diagnose.failed({"ended": ENDED, "direct": {"controller": "claude-code"}}) is False


def test_an_old_records_diagnosis_decides_nothing():
    """Records written before this round carry `diagnosis`. It is read as nothing at all."""
    assert diagnose.failed({"ended": ENDED, "exit_code": 0, **WORK,
                            "diagnosis": {"category": "not-logged-in"}}) is False
    assert diagnose.failed({"ended": ENDED, "exit_code": 0, "session": None,
                            "diagnosis": {"category": "unknown"}}) is True


def test_a_record_that_is_not_one_has_not_failed():
    assert diagnose.failed(None) is False
    assert diagnose.failed("run.json") is False
