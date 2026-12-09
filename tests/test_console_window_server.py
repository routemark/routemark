"""CON-1 and MEAS-10: `/api/report` reads a window from its address, and nothing else does.

"The views that give figures over finished tasks can be narrowed to a window of days, by MEAS-10's one
reading" (CON-1, the founder's "Yes, all three" of 2026-12-08). The server hands the two days to the same
function `routemark report --from DAY --to DAY` calls; every other document ignores a query as it did, and
a query on `/api/report` that is not a window is a 400 with one fixed sentence that repeats nothing sent.

Driven in-process, as `tests/test_console.py` drives the server, on records planted for it.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import pytest

from routemark import console, report

from test_console import DOCUMENTS, ask, let_in, page, plant  # noqa: F401  (fixture)
from test_discover import machine  # noqa: F401  (fixture)

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))

SYNTHETIC_KEY = "sk-ant-api03-" + "C" * 80
TREE = "3f" * 20


@pytest.fixture
def utc():
    """The machine's zone is UTC for the test, and the zone it had is put back and read again after it."""
    had = os.environ.get("TZ")
    os.environ["TZ"] = "UTC"
    time.tzset()
    yield
    if had is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = had
    time.tzset()


def _merged(project, started, at):
    return {"project": project, "harness": "opencode", "provider": "a-provider", "model": "a-model",
            "started": started, "ended": started, "exit_code": 0, "session": "ses_1",
            "usage": {"input": 10, "output": 5},
            "merge": {"at": at, "commit": "0" * 40, "branch": "main", "cleared": [], "accepted_checks": [],
                      "waiver": None}}


@pytest.fixture
def two_days(machine, utc):
    plant("20260924T100000-aaaaaa", _merged("/Users/someone/app", "2026-09-24T10:00:00+00:00",
                                            "2026-09-24T10:30:00+00:00"))
    plant("20260925T100000-bbbbbb", _merged("/Users/someone/app", "2026-09-25T10:00:00+00:00",
                                            "2026-09-25T10:30:00+00:00"))
    plant("20260926T100000-cccccc", {"project": "/Users/someone/app", "harness": "opencode",
                                     "provider": "a-provider", "model": "a-model",
                                     "started": "2026-09-26T10:00:00+00:00"})


@pytest.fixture
def serving(two_days, page):
    with console.start() as running:
        yield running


def _document(serving, cookie, address):
    status, headers, body = ask(serving, address, cookie=cookie)
    assert status == 200, (address, status, body)
    return json.loads(body)


def _as_served(document):
    return json.loads(console.out(document))


def test_the_report_document_with_a_window_is_the_report_with_that_window(serving):
    cookie = let_in(serving)
    for query, first, last in (("from=2026-09-25&to=2026-09-25", date(2026, 9, 25), date(2026, 9, 25)),
                               ("to=2026-09-24&from=2026-09-24", date(2026, 9, 24), date(2026, 9, 24)),
                               ("from=2026-09-25", date(2026, 9, 25), None),
                               ("to=2026-09-24", None, date(2026, 9, 24))):
        served = _document(serving, cookie, f"/api/report?{query}")
        assert served == _as_served(report.report(None, first=first, last=last)), query
        assert served["window"]["open"] == 1
    narrowed = _document(serving, cookie, "/api/report?from=2026-09-25&to=2026-09-25")
    assert narrowed["delegated"]["chains_total"] == 1
    assert narrowed["window"] == {"from": "2026-09-25", "to": "2026-09-25", "open": 1, "no_closing_time": 0}


def test_the_report_document_with_no_window_is_todays(serving):
    cookie = let_in(serving)
    for address in ("/api/report", "/api/report?"):
        served = _document(serving, cookie, address)
        assert served == _as_served(report.report(None))
        assert "window" not in served
        assert served["delegated"]["chains_total"] == 3


def test_every_other_document_ignores_a_query(serving):
    cookie = let_in(serving)
    for address in DOCUMENTS:
        if address == "/api/report":
            continue
        plain = ask(serving, address, cookie=cookie)
        for query in ("from=2026-09-25&to=2026-09-25", "from=yesterday", "anything=at&all"):
            asked = ask(serving, f"{address}?{query}", cookie=cookie)
            assert asked[0] == plain[0] == 200, address
            if address != "/api/summary":  # the summary says when it was made, which moves every call
                assert asked[2] == plain[2], address


@pytest.mark.parametrize("query", [
    "from=yesterday",
    "from=2026-02-30",
    "to=2026-13-01",
    "from=2026-9-25",
    "from=20260925",
    "from=2026-09-25&from=2026-09-25",
    "to=2026-09-25&to=2026-09-26",
    "from=2026-09-26&to=2026-09-25",
    "since=2026-09-25",
    "from=2026-09-25&project=x",
    "from=2026-09-25&",
    "from",
    "from=",
    "from=%32026-09-25",
    "from=2026-09-25" + SYNTHETIC_KEY,
    "from=2026-09-25&key=" + SYNTHETIC_KEY,
])
def test_a_query_that_is_not_a_window_is_a_400_with_one_fixed_sentence(serving, query):
    cookie = let_in(serving)
    status, headers, body = ask(serving, f"/api/report?{query}", cookie=cookie)
    assert status == 400
    assert headers["Content-Type"] == "text/plain; charset=utf-8"
    assert body == console.WINDOW_NOT_READ
    assert b"sk-ant" not in body and b"CCCC" not in body
    for part in query.split("&"):
        value = part.partition("=")[2]
        if len(value) > 2:
            assert value.encode() not in body


def test_a_window_is_still_a_read_behind_the_secret_and_the_host(serving):
    status, _, _ = ask(serving, "/api/report?from=2026-09-25")
    assert status == 403
    status, _, _ = ask(serving, "/api/report?from=yesterday")
    assert status == 403  # the secret first: a bad window is never answered to a stranger
    cookie = let_in(serving)
    status, _, _ = ask(serving, "/api/report?from=2026-09-25", host="example.com", cookie=cookie)
    assert status == 403
    status, headers, _ = ask(serving, "/api/report?from=2026-09-25", method="POST", cookie=cookie)
    assert status == 405
