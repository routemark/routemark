"""TEAM-4, the founder's 5.8 of 2026-10-18 ("A, a later round"): the console says the service's one-line reason.

The question as put to him: "the console says the service's one-line reason when the answer was a JSON refusal
of the known shape (`{"error": "…"}`, under the 4,096-byte cap the not-subscribed reading already uses), passed
through the credential remover, and nothing else of the body."

So a send refused with 403 and a body under that cap that is JSON of exactly the shape `{"error": <string>}`
keeps, beside the failure's reason as it always was, `said`: that string through `credentials.redact`, cut to
one line and 200 characters by the reading printed lines use (`progress._as_data`). Any other body is kept as
it always was, the type alone. What the receipts file holds is read back as narrowly: a `said` that is not one
line the remover leaves unchanged is not read. Two things are held, each by its own test:

* the line is kept with a planted credential removed, and nothing else of the body; the console carries it
  to the page; a later send the service confirms clears it as any failure is cleared;
* every other answer is kept as it always was, with no `said`.

The service is the stand-in of the not-subscribed guarantee (`test_team_4_not_subscribed_guarantees.py`): a
plain HTTP server on the loopback address, answering what the test sets. The key is synthetic and the
organisation is "northwind".

Written with its module, in `tests/guarantees/` until the founder accepts it. Run with each mechanism taken out
and watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "charter"))
sys.path.insert(0, str(REPO / "tests" / "guarantees"))
from test_organisations import KEY, local, task, connect, _request  # noqa: E402,F401
from test_team_4_not_subscribed_guarantees import (  # noqa: E402,F401
    ORG, THE_ANSWER, service, _answers, _confirms, _receipts_file)
from routemark import console, credentials, organisations as orgs  # noqa: E402

# A synthetic value of a real provider key's shape: the remover finds it by that shape.
PLANTED = "sk-" + "a1B2c3D4e5F6g7H8" * 2
SENTENCE = "A recorded person does not belong to this organisation."


def test_team_4_the_service_s_one_line_is_kept_through_the_remover_and_nothing_else(local, service):
    assert credentials.redact(PLANTED) != PLANTED, "the planted value is not of a shape the remover knows"
    task(local); connect()
    _answers(service, 403, {"error": SENTENCE + " Key " + PLANTED + "."})
    orgs.send(ORG)

    kept = _receipts_file().read_text()
    failure = json.loads(kept)["failure"]
    assert failure is not None and set(failure) == {"at", "reason", "said"}, (
        "the service's one line was not kept beside the failure's reason")
    assert failure["reason"] == "ValueError", "the failure's reason changed"
    assert PLANTED not in kept, "the service's line was kept with its credential"
    assert failure["said"].startswith(SENTENCE + " Key "), "the service's sentence was not kept"
    assert credentials.redact(failure["said"]) == failure["said"]
    assert "error" not in kept, "more of the service's answer than its one line was kept"

    # The console carries the line to the page, and the planted value nowhere.
    with console.start() as serving:
        _, _, cookie = _request(serving, "GET", "/open/" + serving._token)
        status, data, _ = _request(serving, "GET", "/api/organisations", cookie=cookie.split(";", 1)[0])
    assert status == 200
    rows = json.loads(data)["organisations"]
    assert [row["failure"]["said"] for row in rows] == [failure["said"]], "the console does not carry the line"
    assert PLANTED.encode() not in data and KEY.encode() not in data

    # A later send the service confirms clears it, as any failure is cleared.
    _confirms(service, 1)
    orgs.send(ORG)
    assert orgs.delivery(ORG)["failure"] is None


def test_team_4_the_service_s_line_is_one_line_of_at_most_200_characters(local, service):
    task(local); connect()
    _answers(service, 403, {"error": "first line\nsecond line " + "x" * 400})
    orgs.send(ORG)
    said = orgs.delivery(ORG)["failure"]["said"]
    assert "\n" not in said and said.startswith("first line\\nsecond line "), "the line was not made one line"
    assert len(said) == 200 + 1, "the line was not cut to 200 characters (the newline is said as two)"


@pytest.mark.parametrize("status, body", [
    (403, THE_ANSWER),
    (403, {"error": SENTENCE, "refused": "revoked"}),
    (403, {"error": SENTENCE, "detail": "more"}),
    (403, {"error": 7}),
    (403, {"error": ""}),
    (403, {"message": SENTENCE}),
    (403, [SENTENCE]),
    (403, b"A recorded person does not belong to this organisation."),
    (403, json.dumps({"error": SENTENCE}).encode() + b" " * 4096),
    (401, {"error": SENTENCE}),
    (500, {"error": SENTENCE}),
    (400, {"error": SENTENCE}),
], ids=["not-subscribed", "a-second-key", "another-key", "not-a-string", "empty", "another-name", "a-list",
        "not-json", "over-the-cap", "unauthorised", "server-error", "bad-request"])
def test_team_4_any_other_answer_keeps_the_type_alone(local, service, status, body):
    task(local); connect()
    _answers(service, status, body)
    orgs.send(ORG)
    failure = orgs.delivery(ORG)["failure"]
    assert failure is not None and "said" not in failure, "an answer of another shape was kept as the service's line"
    kept = _receipts_file().read_text()
    assert SENTENCE not in kept and "detail" not in kept


@pytest.mark.parametrize("said", ["two\nlines", "Key " + PLANTED, "", 7, "x" * 1300],
                         ids=["two-lines", "a-credential", "empty", "not-a-string", "too-long"])
def test_team_4_a_kept_line_is_read_back_as_narrowly_as_it_was_written(local, service, said):
    task(local); connect()
    _answers(service, 403, {"error": SENTENCE})
    orgs.send(ORG)
    path = _receipts_file()
    value = json.loads(path.read_text())
    assert value["failure"]["said"] == SENTENCE
    value["failure"]["said"] = said
    path.write_text(json.dumps(value))
    assert orgs.delivery(ORG)["failure"] is None, "a kept line of another shape was read"
