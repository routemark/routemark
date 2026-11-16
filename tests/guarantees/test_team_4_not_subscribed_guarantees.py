"""TEAM-4: an organisation that is not subscribed. Its send is refused, and nothing on the machine changes.

TEAM-4, as reworded on the founder's yes of 2026-10-12 (the M7 sitting): "An organisation that is not
subscribed has its machines' sends refused at the service with one fixed answer, as a key that was taken
back is refused, never taken and thrown away: the rows stay on each machine and go by themselves if the
organisation subscribes again, and the member's console says in one plain sentence that the organisation
is not subscribed and that nothing on the machine is affected."

The one fixed answer is HTTP 403 with the JSON object `{"error": "This organisation is not subscribed.
Nothing on this machine is affected.", "refused": "not subscribed"}`. The package reads its `refused`
key and nothing else. Two things are held, each by its own test:

* the fixed answer is kept on the machine as the reason "not subscribed" and as nothing else of what the
  service said; nothing else on the machine changes for it (the run records, the organisation's
  summary, the rows waiting for receipt, every other file in the home and the project); the console's
  `/api/organisations` carries that reason to the page; and a later send the service confirms clears it
  as any failure is cleared, the rows going by themselves;
* any other refusal is kept as it always was: a 403 whose body says something else, is not an object,
  or is longer than the small cap the fixed answer is read under, and the fixed answer under another
  status. A 403 is not, by itself, "not subscribed".

The service here is a stand-in: a plain HTTP server on this machine's loopback address, in this test,
which answers what the test tells it to. The sender talks to it through its own connection, request
and reading of the answer; only the address and the TLS layer are the test's. The key is synthetic and
the organisation is "northwind".

Written with its module, in `tests/guarantees/` until the founder accepts it. Run with each mechanism
taken out and watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds those
breaks.
"""

from __future__ import annotations

import http.client
import http.server
import json
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "charter"))
from test_organisations import KEY, AT, local, task, connect, _request  # noqa: E402,F401
from routemark import console, organisations as orgs, state, summary  # noqa: E402

ORG = "northwind"
THE_ANSWER = {"error": "This organisation is not subscribed. Nothing on this machine is affected.",
              "refused": "not subscribed"}


class _StandIn(http.server.BaseHTTPRequestHandler):
    """Answers every summary with what the test set on the server: (status, body)."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        status, body = self.server.answer
        self.server.received += 1
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):  # the request carries the synthetic key: nothing of it is printed
        pass


@pytest.fixture
def service(local, monkeypatch):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StandIn)
    server.answer, server.received = (500, b""), 0
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    # The sender's own connection, request and reading of the answer, to this address, without TLS.
    monkeypatch.setattr(http.client, "HTTPSConnection", http.client.HTTPConnection)
    monkeypatch.setattr(orgs, "SERVICE", "http://127.0.0.1:%d" % server.server_address[1])
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def _answers(server, status, value):
    server.answer = (status, value if isinstance(value, bytes) else json.dumps(value).encode())


def _confirms(server, count):
    _answers(server, 200, {"received": True, "created": count, "changed": 0, "unchanged": 0})


def _receipts_file():
    import hashlib
    return state.home() / "organisations" / hashlib.sha256(ORG.encode()).hexdigest() / orgs.RECEIPTS


def _every_file(root: Path) -> dict:
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*"))
            if path.is_file() and not path.is_symlink()}


def test_team_4_the_fixed_answer_is_kept_as_not_subscribed_and_nothing_on_the_machine_changes(
        local, service, monkeypatch):
    monkeypatch.setattr(summary, "_made_now", lambda: AT)
    task(local); connect()
    _confirms(service, 1)
    orgs.send(ORG)
    assert orgs.delivery(ORG)["failure"] is None and orgs.delivery(ORG)["pending"] == 0
    # A task finished since: one row waiting for receipt when the organisation stops being subscribed.
    task(local)
    document = json.dumps(summary.document(ORG), sort_keys=True)
    waiting = orgs.delivery(ORG)
    assert waiting["pending"] >= 1
    files = {name: value for name, value in _every_file(local).items()
             if not name.endswith(orgs.RECEIPTS)}
    receipts = json.loads(_receipts_file().read_bytes())

    _answers(service, 403, THE_ANSWER)
    sent = service.received
    orgs.send(ORG)
    assert service.received == sent + 1, "the send was not made"

    kept = _receipts_file().read_text()
    failure = json.loads(kept)["failure"]
    assert failure is not None and failure["reason"] == "not subscribed", (
        "the service's fixed answer was not kept as not subscribed")
    assert set(failure) == {"at", "reason"}
    for said in ("This organisation", "Nothing on this machine", "refused", "error"):
        assert said not in kept, "more of the service's answer than its two words was kept"

    # Nothing on the machine changes: every file but the receipts, byte for byte; the receipts but
    # for the failure; the organisation's summary; the rows waiting for receipt.
    assert {name: value for name, value in _every_file(local).items()
            if not name.endswith(orgs.RECEIPTS)} == files, "a file on the machine changed for the refusal"
    assert {k: v for k, v in json.loads(kept).items() if k != "failure"} == {
        k: v for k, v in receipts.items() if k != "failure"}, "a receipt changed for the refusal"
    assert json.dumps(summary.document(ORG), sort_keys=True) == document, "the summary changed"
    after = orgs.delivery(ORG)
    assert {k: v for k, v in after.items() if k != "failure"} == {
        k: v for k, v in waiting.items() if k != "failure"}, "the rows waiting for receipt changed"

    # The console carries the reason to the page, and nothing else of the answer.
    with console.start() as serving:
        _, _, cookie = _request(serving, "GET", "/open/" + serving._token)
        status, data, _ = _request(serving, "GET", "/api/organisations", cookie=cookie.split(";", 1)[0])
    assert status == 200
    rows = json.loads(data)["organisations"]
    assert [row["failure"]["reason"] for row in rows] == ["not subscribed"], (
        "the console does not carry the reason")
    assert b"This organisation" not in data and KEY.encode() not in data

    # The organisation subscribes again: the next send goes as any send goes, and the failure is gone.
    _confirms(service, 2)
    orgs.send(ORG)
    again = orgs.delivery(ORG)
    assert again["failure"] is None and again["pending"] == 0, "the rows did not go by themselves"


@pytest.mark.parametrize("status, body", [
    (403, {"error": "This key was taken back.", "refused": "revoked"}),
    (403, {"error": THE_ANSWER["error"]}),
    (403, {"refused": "Not subscribed"}),
    (403, ["not subscribed"]),
    (403, "not subscribed"),
    (403, b"not subscribed"),
    (403, json.dumps(THE_ANSWER).encode() + b" " * 4096),
    (401, THE_ANSWER),
    (500, THE_ANSWER),
], ids=["another-refusal", "no-refused-key", "other-words", "a-list", "a-string", "not-json", "over-the-cap",
        "unauthorised", "server-error"])
def test_team_4_any_other_refusal_is_recorded_as_before(local, service, status, body):
    task(local); connect()
    _answers(service, status, body)
    orgs.send(ORG)
    failure = orgs.delivery(ORG)["failure"]
    assert failure is not None and failure["reason"] == "ValueError", (
        "an answer that is not the fixed one was read as not subscribed")
    assert orgs.delivery(ORG)["pending"] == 1
