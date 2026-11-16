"""Codex's review of the who-concludes round, the findings this file's fixes close (2026-09-24).

C4, C6 (P2)  A harness's OWN machine-readable field that says its last call ended in an error is a
             fact, and an attempt whose last call so ended failed, whatever its exit code said and
             however much work came before. Prime reports a provider's refusal as an assistant
             message with `stopReason` "error" and exits 0; after work, `diagnose.failed` said
             "not failed", `routemark attribute` refused it and `routemark try` called it an
             answer. An error on an EARLIER call that the harness recovered from is not a failure,
             and is not printed as the harness's error at the end (W-O4).

C5 is in `tests/test_wcf_quoting.py`: its fixtures are the fake OpenCode's, these the fake Prime's.
"""

from __future__ import annotations

import json

import routemark_driver as routemark

from routemark import diagnose, trial
from routemark.harnesses import opencode, prime
from test_harness_prime import _assistant, _ended, _header, install, machine, project  # noqa: F401

QUOTA = "429 You have reached your 5-hour usage limit."


def _ended_record(found: dict, exit_code: int = 0) -> dict:
    return {"ended": "2026-09-24T00:00:00+00:00", "exit_code": exit_code, **found}


def _no_usage() -> dict:
    return {"input_tokens": 0, "output_tokens": 0, "cache_read": 0, "cache_write": 0, "cost": 0}


# --- C4, C6: the harness's own last-call error, a fact read in the one place ------------------


def test_a_prime_run_whose_last_call_ended_in_primes_own_error_failed_though_it_worked_and_exited_0():
    found = prime.read("\n".join([
        _header(),
        _ended(_assistant("editing the file", stop="toolUse")),
        _ended(_assistant("", stop="error", error=QUOTA, **_no_usage())),
    ]))
    assert found.get("ended_in_error") is True, found
    account = _ended_record(found)
    assert diagnose.did_work(account)
    assert diagnose.failed(account), "Prime's own last call ended in an error and the run is not a failure"


def test_an_opencode_run_whose_error_event_came_after_its_last_step_ended_in_error():
    step = {"type": "step_finish", "sessionID": "ses_a",
            "part": {"reason": "tool-calls", "tokens": {"input": 10, "output": 5}, "cost": 0}}
    error = {"type": "error", "sessionID": "ses_a",
             "error": {"name": "APIError", "data": {"message": QUOTA, "statusCode": 429}}}
    ended = opencode.read("\n".join(json.dumps(event) for event in (
        {"type": "step_start", "sessionID": "ses_a"}, step, {"type": "step_start", "sessionID": "ses_a"}, error)))
    assert ended.get("ended_in_error") is True, ended
    assert diagnose.failed(_ended_record(ended, exit_code=0))
    carried_on = opencode.read("\n".join(json.dumps(event) for event in (
        {"type": "step_start", "sessionID": "ses_a"}, error, {"type": "step_start", "sessionID": "ses_a"}, step)))
    assert "ended_in_error" not in carried_on, carried_on


def test_a_429_prime_recovered_from_is_not_a_failure_and_is_not_said_as_its_error():
    """W-O4: Prime retries by itself. A refused call followed by a call that finished is a run that
    carried on: its last words are the finished call's, and Prime's error is not the one it ended in."""
    found = prime.read("\n".join([
        _header(),
        _ended(_assistant("editing the file", stop="toolUse")),
        _ended(_assistant("", stop="error", error=QUOTA, **_no_usage())),
        _ended(_assistant("done", stop="stop")),
    ]))
    assert "ended_in_error" not in found, found
    assert "harness_error" not in found, f"an error Prime recovered from is said as its error: {found}"
    assert found["message"] == "done", found["message"]
    assert not diagnose.failed(_ended_record(found))


def test_a_recovered_429_leaves_the_earlier_words_as_the_last_words_when_the_last_call_said_nothing():
    """A finished call that only called a tool says nothing; the words before the refusal are still
    the last words said, never the refusal's."""
    call = _assistant("", stop="toolUse")
    call["content"] = [{"type": "toolCall", "id": "c", "name": "ipython", "arguments": {}}]
    found = prime.read("\n".join([
        _header(), _ended(_assistant("editing the file", stop="toolUse")),
        _ended(_assistant("", stop="error", error=QUOTA, **_no_usage())), _ended(call)]))
    assert found["message"] == "editing the file", found["message"]


def test_attribute_takes_a_prime_run_that_worked_and_whose_last_call_ended_in_an_error(machine, project):
    install(machine, fail="quota-after-work")
    done, account = routemark.delegate(machine, project, harness="prime", task="Write a greeting.")
    assert account is not None, done.stdout + done.stderr
    assert account["exit_code"] == 0 and diagnose.did_work(account), account
    assert done.returncode == 1, done.stdout + done.stderr
    said = routemark.attribute(machine, account["run"], "environment", "the provider's quota ran out")
    assert said.returncode == 0, said.stdout + said.stderr
    assert routemark.run_record(machine, account["run"])["attribution"] == "environment"


def test_try_does_not_call_a_last_call_that_ended_in_primes_own_error_an_answer(machine):
    install(machine, fail="quota-after-work")
    done, account = routemark.try_a_model(machine, harness="prime")
    assert account["exit_code"] == 0 and account["did_work"] is True, account
    assert account.get("ended_in_error") is True, account
    assert not trial.answered(account)
    assert done.returncode == 1, done.stdout + done.stderr
