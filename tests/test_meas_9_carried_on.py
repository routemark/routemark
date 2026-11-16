"""MEAS-9: when an attempt carries a session on, the session's size is said before the harness starts.

Straight after the sentence that announces the continuation, in the founder's sentence
(`progress.used_said`, the one place it is worded): "This carries on a session of N tokens. Every
step of this attempt sends all of that again." The size is the EARLIER attempt's: what its harness
reported its last step was sent. Off that attempt's record and nothing else: where the record has
none (it was written before the adapters read the pair) nothing is said, and no kept log is read to
find one (the founder's "A" of 2026-10-11 to Codex's finding: a kept log read before a harness
starts is one more thing that could hold a continuation, and a log is a path anything can stand at).

An alert and never a point of failure: whatever goes wrong while it is worked out, the continuation
goes ahead exactly as it would have.

The fake OpenCode's every step is sent 123 fresh and re-reads 600: a session of 723.
"""

from __future__ import annotations

import json

import pytest

from routemark import credentials, progress
from test_delegate import again, ready, record_of, reviewed  # noqa: F401  (fixture)
from test_discover import machine  # noqa: F401  (fixture)
from test_progress import fake_conf
from test_project import repo  # noqa: F401  (fixture)

THE_SENTENCE = "This carries on a session of 723 tokens. Every step of this attempt sends all of that again."
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # a provider key's own shape, built here: no literal in the repository


def _straight_after_the_announcement(said: list[str], first_run: str) -> str:
    [at] = [number for number, line in enumerate(said) if line.startswith(f"Continuing run {first_run}'s session ")]
    return said[at + 1]


def _rewrite(ready, run_id: str, change) -> None:
    where = ready[0] / "state" / "runs" / run_id / "run.json"
    record = json.loads(where.read_text())
    change(record)
    where.write_text(json.dumps(record))


def _without_the_pair(record: dict) -> None:
    """The record as a release before this one wrote it: how its last step ended, and not what it was sent."""
    record["last_step"] = {name: value for name, value in record["last_step"].items()
                           if name not in ("input", "cache_read")}


def test_a_continuation_says_the_sessions_size_straight_after_the_sentence_that_announces_it(ready):
    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)
    account, said = again(ready, first)
    assert account["resumed"] is True and account["exit_code"] == 0, said
    assert _straight_after_the_announcement(said, first["run"]) == THE_SENTENCE, said
    assert said.count(THE_SENTENCE) == 1, said
    assert credentials.redact(THE_SENTENCE) == THE_SENTENCE


def test_it_is_said_before_the_harness_is_started(ready):
    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)
    _, said = again(ready, first)
    handing = next(number for number, line in enumerate(said) if line.startswith("Handing the task to "))
    assert THE_SENTENCE in said, said
    assert said.index(THE_SENTENCE) < handing, said


def test_a_record_written_before_this_release_is_said_no_size_and_its_kept_log_is_not_read(ready, monkeypatch):
    """The kept log is there and would give the size (the fake's 723). It is not read for it."""
    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)
    _rewrite(ready, first["run"], _without_the_pair)
    assert "cache_read" not in record_of(ready[0], first["run"])["last_step"]
    assert (ready[0] / "state" / "runs" / first["run"] / progress.LOG).is_file()
    asked: list[str] = []
    real = progress._what_has_been_said
    monkeypatch.setattr(progress, "_what_has_been_said", lambda where: asked.append(str(where)) or real(where))
    account, said = again(ready, first)
    assert account["resumed"] is True and account["exit_code"] == 0, said
    assert not any(line.startswith("This carries on a session of") for line in said), said
    assert _straight_after_the_announcement(said, first["run"]).startswith("Handing the task to "), said
    assert asked == [], f"a kept log was read to find a size the record does not have: {asked}"


def test_a_continuation_that_gets_a_fresh_copy_carries_no_session_on_and_is_said_nothing_of_one(ready, monkeypatch):
    """A harness that cannot continue a session keeps the four-argument `command`: a fresh copy, a new session."""
    from routemark.harnesses import opencode

    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)
    four = opencode.command
    monkeypatch.setattr(opencode, "command", lambda executable, task, provider, model: four(executable, task,
                                                                                         provider, model))
    account, said = again(ready, first)
    assert account["resumed"] is False, said
    assert not any(line.startswith("This carries on a session of") for line in said), said


def test_a_new_session_on_purpose_carries_no_session_on_and_is_said_nothing_of_one(ready):
    """`--new-session` (DELEG-8, the founder's A of 2026-10-13): no session is carried on, so no size is said."""
    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)
    account, said = again(ready, first, new_session=True)
    assert account["resumed"] is False and account["new_session"] is True and account["exit_code"] == 0, said
    assert THE_SENTENCE not in said, said
    assert not any(line.startswith("This carries on a session of") for line in said), said
    [at] = [number for number, line in enumerate(said) if line.startswith(f"Carrying run {first['run']} on in a new ")]
    assert said[at + 1].startswith("Handing the task to "), said


# --- never a point of failure ----------------------------------------------------------------------


def _carried_on_all_the_same(ready, first, said: list[str], account: dict) -> None:
    assert account["resumed"] is True and account["exit_code"] == 0, said
    assert not any(line.startswith("This carries on a session of") for line in said), said
    assert _straight_after_the_announcement(said, first["run"]).startswith("Handing the task to "), said
    assert record_of(ready[0], first["run"])["resumed_as"] == account["run"]


def test_with_the_one_function_itself_made_to_raise_the_continuation_goes_ahead_as_it_would_have(ready, monkeypatch):
    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)

    def raising(*_args, **_kwargs):
        raise RuntimeError("the sentences could not be worded")

    monkeypatch.setattr(progress, "used_said", raising)
    account, said = again(ready, first)
    _carried_on_all_the_same(ready, first, said, account)


@pytest.mark.parametrize("place", ["input", "cache_read"])
def test_a_credential_shaped_string_where_the_size_should_be_is_never_printed(ready, place):
    fake_conf(ready[0], steps=3, cost=0.5)
    first = reviewed(ready)
    _rewrite(ready, first["run"], lambda record: record["last_step"].__setitem__(place, SYNTHETIC_KEY))
    account, said = again(ready, first)
    assert SYNTHETIC_KEY not in "\n".join(said), said
    _carried_on_all_the_same(ready, first, said, account)
