"""M4 synthetic local checks. Network is replaced before any connection can exist."""
import copy
import fcntl
import io
import shutil
import ssl
import subprocess
import time
import hashlib
import http.client
import json
import os
import socket
import threading
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))
from conftest import machine  # noqa: F401

from routemark import cli, console, credentials, organisations as orgs, state, summary

KEY = "rm_" + "AbCd0123_-" * 4 + "xyz"
PERSON = "11111111-1111-4111-8111-111111111111"
CHECKED = {"organisation": "northwind", "person": "Sam", "person_id": PERSON,
           "key_id": "22222222-2222-4222-8222-222222222222"}
AT = "2026-10-11T12:00:00+00:00"
# The briefing's live read, as the package has it: `local` puts a stand-in in its place (the service here
# holds no briefing), and a test of the read puts this back with a stand-in service of its own.
REAL_FETCH = getattr(orgs, "fetch_briefing", None)


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setattr(orgs, "trigger", lambda: None)
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", lambda _: pytest.fail("live network forbidden"))
    monkeypatch.setattr(orgs, "fetch_briefing", lambda org, *, timeout: None, raising=False)
    return tmp_path


def task(local, org="northwind", finished=True, person=None):
    project = local / org
    project.mkdir(exist_ok=True)
    (project / "routemark.toml").write_text('org = "' + org + '"\nname = "orders"\ncontainment = "open"\ndata_policy = "unrestricted"\n[checks]\ncommands = []\n')
    run, where = state.new_run(state.open_home())
    account = {"run": run, "project": str(project), "started": AT, "harness": "opencode",
               "provider": "synthetic", "model": "synthetic", "usage": {"input": 7, "output": 4}}
    if finished:
        account.update(ended=AT, abandoned={"at": AT})
    if person:
        account.update(person=person, person_org=org)
    (where / "run.json").write_text(json.dumps(account))
    return run, where / "run.json"


def connect(label="Desk", claim=False, checked=None):
    orgs.connect(KEY, checked or CHECKED, label, claim)


def fake_upload(monkeypatch, finish=None):
    uploads = []
    class Upload:
        def __init__(self, key, document):
            assert key == KEY
            self.document = copy.deepcopy(document)
        def issue(self):
            uploads.append(self.document)
        def finish(self):
            if finish:
                return finish(self.document)
            return {"received": True, "created": len(self.document["tasks"]), "changed": 0, "unchanged": 0}
        def close(self):
            pass
    monkeypatch.setattr(orgs, "_Upload", Upload)
    return uploads


def test_finished_only_unknown_and_stable_person(local):
    old, _ = task(local)
    active, _ = task(local, finished=False)
    connect()
    row = {"project": str(local / "northwind")}
    orgs.record_at_start(row)
    assert row["person"] == {"id": PERSON, "name": "Sam", "claimed": False}
    same_named = {**CHECKED, "person_id": "33333333-3333-4333-8333-333333333333"}
    connect(checked=same_named)
    assert row["person"]["id"] == PERSON
    doc = summary.document("northwind")
    assert [t["run"] for t in doc["tasks"]] == [old]
    assert doc["tasks"][0]["person"] is None
    assert {t["run"] for t in summary.document()["tasks"]} == {old, active}
    assert doc["format"] == 6 and doc["machine_label"] == "Desk"


def test_claim_and_changed_project_org_never_reassign_person(local):
    _, path = task(local)
    connect(claim=True)
    account = json.loads(path.read_text())
    assert account["person"] == {"id": PERSON, "name": "Sam", "claimed": True}
    connect(claim=True, checked={**CHECKED, "person_id": "33333333-3333-4333-8333-333333333333"})
    assert json.loads(path.read_text())["person"] == account["person"]
    file = local / "northwind" / "routemark.toml"
    file.write_text(file.read_text().replace('"northwind"', '"southwind"'))
    assert summary.document("southwind")["tasks"][0]["person"] is None
    assert summary.document()["tasks"][0]["person"] == account["person"]


def test_receipt_changes_and_timestamp_does_not_upload(local, monkeypatch):
    _, path = task(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1 and orgs.delivery("northwind")["pending"] == 0
    monkeypatch.setattr(summary, "_made_now", lambda: "2027-01-01T00:00:00+00:00")
    orgs.send("northwind")
    assert len(uploads) == 1
    account = json.loads(path.read_text())
    account.update(exit_code=1, attribution="delegate", attributed={"at": AT, "why": "synthetic"})
    path.write_text(json.dumps(account))
    assert orgs.delivery("northwind")["pending"] == 1
    orgs.send("northwind")
    assert len(uploads) == 2 and orgs.delivery("northwind")["pending"] == 0
    connect(label="Second desk")
    assert orgs.delivery("northwind")["pending"] == 1
    orgs.send("northwind")
    assert len(uploads) == 3


def test_lost_reply_is_pending_then_retry(local, monkeypatch):
    task(local); connect()
    def lost(_):
        raise OSError(KEY)
    uploads = fake_upload(monkeypatch, lost)
    orgs.send("northwind")
    status = orgs.delivery("northwind")
    assert len(uploads) == 1 and status["pending"] == 1 and status["acknowledged"] is None
    assert KEY not in json.dumps(status) and status["failure"]["reason"] == "OSError"
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1 and orgs.delivery("northwind")["pending"] == 0


def test_concurrent_change_receipt_matches_only_original_facts(local, monkeypatch):
    _, path = task(local); connect()
    def change(document):
        account = json.loads(path.read_text()); account["ended"] = "2026-10-12T12:00:00+00:00"
        path.write_text(json.dumps(account))
        return {"received": True, "created": len(document["tasks"]), "changed": 0, "unchanged": 0}
    fake_upload(monkeypatch, change)
    orgs.send("northwind")
    assert orgs.delivery("northwind")["pending"] == 1


def test_no_overlap_and_removal_does_not_wait_for_response(local, monkeypatch):
    task(local); connect()
    entered, release = threading.Event(), threading.Event()
    def wait(document):
        entered.set(); assert release.wait(60)
        return {"received": True, "created": len(document["tasks"]), "changed": 0, "unchanged": 0}
    uploads = fake_upload(monkeypatch, wait)
    sender = threading.Thread(target=orgs.send, args=("northwind",)); sender.start()
    # A second send for the organisation waits its turn (the fix pass of M6), so it is run as the
    # detached child is, at the same time on a thread of its own, and never in line.
    second = threading.Thread(target=orgs.send, args=("northwind",))
    try:
        assert entered.wait(60)
        second.start()
        orgs.remove("northwind")
        assert orgs.connection("northwind") is None
        assert len(uploads) == 1 and sender.is_alive()
    finally:
        release.set(); sender.join(60)
        if second.ident is not None: second.join(60)
    # Its turn came once the first was over: the connection was gone by then, and it sent nothing.
    assert not sender.is_alive() and not second.is_alive() and len(uploads) == 1
    orgs.send("northwind")
    assert len(uploads) == 1 and orgs.connection("northwind") is None


def test_removal_before_issuance_cancels_send(local, monkeypatch):
    task(local); connect()
    called = []
    class Removed:
        def __init__(self, *_): orgs.remove("northwind")
        def issue(self): called.append(True)
        def close(self): pass
    monkeypatch.setattr(orgs, "_Upload", Removed)
    orgs.send("northwind")
    assert called == []


@pytest.mark.parametrize("bad", [None, {}, {"received": True, "created": True, "changed": 0, "unchanged": 0},
                                     {"received": True, "created": 2, "changed": 0, "unchanged": 0}])
def test_malformed_ack_never_confirms(local, monkeypatch, bad):
    task(local); connect()
    fake_upload(monkeypatch, lambda _: bad)
    orgs.send("northwind")
    assert orgs.delivery("northwind")["pending"] == 1


@pytest.mark.parametrize("kind", ["link", "pipe", "big", "shape", "hardlink"])
def test_connection_unsafe_shapes_are_absent(local, kind):
    task(local); connect()
    with orgs._held("northwind") as (_, fd):
        path = state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest() / orgs.CONNECTION
        value = path.read_bytes(); path.unlink()
        if kind in ("link", "hardlink"):
            outside = local / "outside"; outside.write_bytes(value)
            if kind == "link": path.symlink_to(outside)
            else: os.link(outside, path)
        elif kind == "pipe": os.mkfifo(path)
        elif kind == "big": path.write_bytes(b"x" * (orgs.CAP + 1))
        else: path.write_text('{"key":"' + KEY + '"}')
        assert orgs.connection("northwind") is None
        assert orgs.connected() == []


def test_detached_trigger_does_not_wait_on_network(local, monkeypatch):
    task(local); connect()
    calls = []
    monkeypatch.undo()  # restore real trigger, then reestablish only this scratch home
    monkeypatch.setenv("HOME", str(local / "home")); monkeypatch.setenv("ROUTEMARK_HOME", str(local / "state")); monkeypatch.setenv("CODEX_HOME", str(local / "codex"))
    monkeypatch.setattr(orgs.subprocess, "Popen", lambda argv, **kw: calls.append((argv, kw)))
    orgs.trigger()
    assert len(calls) == 1 and KEY not in repr(calls)
    assert calls[0][1]["start_new_session"] and calls[0][1]["stdout"] == orgs.subprocess.DEVNULL


def _request(serving, method, path, value=None, csrf=None, cookie=None, origin=True):
    conn = http.client.HTTPConnection(*serving.bound, timeout=60)
    headers = {"Content-Type": "application/json"}
    if cookie: headers["Cookie"] = cookie
    if csrf: headers["X-Routemark-CSRF"] = csrf
    if origin: headers["Origin"] = serving.address.rstrip("/")
    conn.request(method, path, body=json.dumps(value) if value is not None else None, headers=headers)
    response = conn.getresponse(); data = response.read(); status = response.status
    cookie = response.getheader("Set-Cookie"); conn.close()
    return status, data, cookie


def test_console_two_step_write_protection_and_no_key_echo(local, monkeypatch):
    task(local)
    checks = []
    monkeypatch.setattr(orgs, "check_key", lambda key: checks.append(key) or CHECKED)
    with console.start() as serving:
        status, _, cookie = _request(serving, "GET", "/open/" + serving._token)
        assert status == 303
        cookie = cookie.split(";", 1)[0]
        status, data, _ = _request(serving, "GET", "/api/organisations", cookie=cookie)
        csrf = json.loads(data)["csrf"]
        value = {"action": "check", "key": KEY}
        assert _request(serving, "POST", "/api/organisation/connect", value, cookie=cookie)[0] == 403
        assert _request(serving, "POST", "/api/organisation/connect", value, csrf, cookie, origin=False)[0] == 403
        assert checks == []
        status, data, _ = _request(serving, "POST", "/api/organisation/connect", value, csrf, cookie)
        checked = json.loads(data)
        assert status == 200 and KEY not in data.decode() and orgs.connected() == [] and checks == [KEY]
        assert checked["earlier"] == 1
        value = {"action": "connect", "ticket": checked["ticket"], "machine_label": "Typed desk", "claim": False}
        assert _request(serving, "POST", "/api/organisation/connect", value, csrf, cookie)[0] == 200
        assert orgs.connection("northwind")["machine_label"] == "Typed desk"
        assert _request(serving, "POST", "/api/organisation/connect", value, csrf, cookie)[0] == 400
        assert _request(serving, "POST", "/api/summary", {}, csrf, cookie)[0] == 405
        assert _request(serving, "POST", "/api/organisation/remove", {"organisation": "northwind"}, csrf, cookie)[0] == 200
        assert orgs.connected() == []


def test_nonblocking_issue_positive_bytes_only():
    left, right = socket.socketpair()
    upload = object.__new__(orgs._Upload)
    class Connection:
        sock = left
    upload.conn = Connection(); upload.data = b"POST /synthetic HTTP/1.1\r\n"; upload.sent = 0
    try:
        upload.issue()
        assert upload.sent > 0 and right.recv(4096) == upload.data[:upload.sent]
        assert left.gettimeout() == 0
    finally:
        left.close(); right.close()


# A TLS socket writes a record whole or not at all: asked, non-blocking, for more than its send buffer holds,
# it raises SSLWantWriteError and sends nothing (the MacBook's sender, 2026-10-27 to 2026-10-29: `FIRST_SEND`
# in `organisations.py` says the rest). One TLS record carries at most this much.
ONE_RECORD = 16384
A_RECEIPT = {"received": True, "created": 1, "changed": 0, "unchanged": 0}


def _a_reply() -> bytes:
    body = json.dumps(A_RECEIPT).encode()
    return (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode()
            + b"\r\n\r\n" + body)


class _TLSLikeSocket:
    """The fake of that socket: a non-blocking send larger than one record raises; a send with a timeout takes
    everything. `makefile` is what `http.client.HTTPResponse` reads the reply through."""
    def __init__(self):
        self.blocking, self.timeout, self.received = True, None, bytearray()
    def setblocking(self, value): self.blocking = value
    def settimeout(self, value): self.timeout, self.blocking = value, True
    def send(self, data):
        if not self.blocking and len(data) > ONE_RECORD:
            raise ssl.SSLWantWriteError
        self.received += data
        return len(data)
    def sendall(self, data):
        assert self.blocking, "the rest of the request is sent with the timeout, never non-blocking"
        self.received += data
    def makefile(self, mode, buffering=None):
        return io.BytesIO(_a_reply())


def _an_upload_of(data, sock):
    upload = object.__new__(orgs._Upload)
    class Connection: pass
    upload.conn = Connection(); upload.conn.sock = sock; upload.data = data; upload.sent = 0
    return upload


def test_a_document_larger_than_the_send_buffer_is_issued_and_finished():
    sock = _TLSLikeSocket()
    data = b"POST /synthetic HTTP/1.1\r\nContent-Length: 200000\r\n\r\n" + b"x" * 200_000
    upload = _an_upload_of(data, sock)
    upload.issue()
    assert 0 < upload.sent <= ONE_RECORD, "the first send is one record at most"
    assert bytes(sock.received) == data[:upload.sent]
    assert upload.finish() == A_RECEIPT
    assert bytes(sock.received) == data and sock.timeout == 15


def test_a_document_larger_than_both_buffers_reaches_a_slow_tls_peer(tmp_path):
    """The same over a real TLS connection on loopback, both ends' buffers 8 KB and the peer reading slowly:
    the request is issued, finished and arrives whole. `openssl` makes the throwaway certificate; without it
    the fake above stands alone."""
    if shutil.which("openssl") is None:
        pytest.skip("no openssl to make a throwaway certificate")
    key, cert = str(tmp_path / "key.pem"), str(tmp_path / "cert.pem")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert,
                    "-days", "1", "-subj", "/CN=localhost"], check=True, capture_output=True)
    serving = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    serving.load_cert_chain(cert, key)
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8192)
    listener.bind(("127.0.0.1", 0)); listener.listen(1)
    data = b"POST /synthetic HTTP/1.1\r\nContent-Length: 400000\r\n\r\n" + b"x" * 400_000
    got, trouble = bytearray(), []

    def serve():
        try:
            plain, _ = listener.accept()
            with serving.wrap_socket(plain, server_side=True) as tls:
                while len(got) < len(data):
                    time.sleep(0.01)
                    chunk = tls.recv(16384)
                    if not chunk:
                        break
                    got.extend(chunk)
                tls.sendall(_a_reply())
        except Exception as error:  # pragma: no cover - said by the assertion below
            trouble.append(error)
    thread = threading.Thread(target=serve, daemon=True); thread.start()
    asking = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    asking.check_hostname, asking.verify_mode = False, ssl.CERT_NONE
    plain = socket.create_connection(listener.getsockname(), timeout=10)
    try:
        plain.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8192)
        plain = asking.wrap_socket(plain, server_hostname="localhost")
        upload = _an_upload_of(data, plain)
        upload.issue()
        assert upload.sent > 0
        assert upload.finish() == A_RECEIPT
    finally:
        plain.close(); listener.close(); thread.join(10)
    assert trouble == [] and bytes(got) == data


GIT_ID = "c0ffee1234567890abcdef1234567890abcdef12"


def a_question(local, org="northwind", text="Which of the two ledgers is the one of record?"):
    """A project's first run, still going, whose delegate has asked one question through its ask folder:
    no finished task and no ended attempt. The run, its record's path and the question's folder."""
    from routemark import asks
    run, where = task(local, org=org, finished=False)
    (state.home() / "work").mkdir(exist_ok=True)
    folder = asks.made_for(run, json.loads(where.read_text())) / "1"
    folder.mkdir()
    (folder / "question.txt").write_text(text + "\n")
    return run, where, folder


def test_shared_fixture_has_produced_format_shape(local):
    """The contract the service's half reads (`format5-example.json`, format 5): what this package builds has its
    shape, key for key, wherever the example shows one: the document, a task, its person, its merge and
    a check of it, an ended attempt, a waiting line."""
    _, merged = task(local)
    account = json.loads(merged.read_text())
    account.pop("abandoned")
    account.update(
        controller="codex", version="1.18.35", start_commit="a0" * 20, containment="open",
        judgement={"tree": "3f" * 20, "judged": AT, "checks": [{"command": "true", "exit_code": 0},
                                                             {"command": "false", "exit_code": 1}],
                   "hidden_checks": [{"command": "true", "exit_code": 0}]},
        merge={"commit": GIT_ID, "tree": "3f" * 20, "branch": "refs/heads/main", "at": AT, "accepted": [],
               "accepted_checks": [{"check": 2, "command": "false", "reason": "synthetic", "at": AT}],
               "waiver": None, "cleared": []})
    merged.write_text(json.dumps(account))
    connect(claim=True)
    _, judged = ended_attempt(local, judgement={"tree": "3f" * 20, "judged": AT})
    asking, _, _ = a_question(local)
    actual = summary.document("northwind")
    fixture = json.loads((Path(__file__).parents[1] / "tests/fixtures/summary/format6-example.json").read_text())
    assert actual["format"] == fixture["format"] == 6
    assert list(actual) == list(fixture), "the document's keys, in the example's order"
    [made], [shown] = actual["tasks"], fixture["tasks"]
    assert list(made) == list(shown), "a task's keys, in the example's order"
    assert made["person"] == {"id": PERSON, "name": "Sam", "claimed": True} and set(made["person"]) == set(shown["person"])
    assert (made["controller"], made["harness_version"]) == (shown["controller"], shown["harness_version"])
    assert made["merge"] == shown["merge"], "the example's merge, fact for fact"
    assert actual["attempts"] and all(list(row) == list(fixture["attempts"][0]) for row in actual["attempts"])
    assert sorted(line["waits_on"] for line in actual["waiting"]) == ["answer", "review"]
    for line, example in zip(actual["waiting"], fixture["waiting"]):
        assert list(line) == list(example), "a waiting line's keys, in the example's order"
        assert orgs._time(line["since"]) and line["person"] is None and line["controller"] is None, line
        assert line["project"] == "orders" and line["run"] in (json.loads(judged.read_text())["run"], asking)


def ended_attempt(local, org="northwind", **more):
    """An attempt that has ended and whose task is not finished: no merge, no abandonment."""
    run, where = task(local, org=org, finished=False)
    account = json.loads(where.read_text())
    account.update(ended=AT, exit_code=0, **more)
    where.write_text(json.dumps(account))
    return run, where


def test_an_ended_attempt_alone_is_sent_once_and_its_row_is_numbers(local, monkeypatch):
    run, _ = ended_attempt(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1, "an ended attempt with no finished task was not sent"
    assert uploads[0]["tasks"] == [] and [row["run"] for row in uploads[0]["attempts"]] == [run]
    status = orgs.delivery("northwind")
    assert status["pending"] == 0 and status["eligible"] == 0 and status["acknowledged"] is not None
    orgs.send("northwind")
    assert len(uploads) == 1, "an acknowledged document with no new attempt was sent again"


def test_a_new_attempt_is_sent_without_making_tasks_wait(local, monkeypatch):
    task(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1 and orgs.delivery("northwind")["pending"] == 0
    run, _ = ended_attempt(local)
    assert orgs.delivery("northwind")["pending"] == 0, "a new attempt made the finished tasks wait for receipt"
    orgs.send("northwind")
    assert len(uploads) == 2 and run in {row["run"] for row in uploads[1]["attempts"]}
    receipts = json.loads((state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest()
                           / orgs.RECEIPTS).read_text())
    assert set(receipts["attempts"]) == {row["run"] for row in uploads[1]["attempts"]}
    orgs.send("northwind")
    assert len(uploads) == 2


def test_a_changed_attempt_is_sent_again(local, monkeypatch):
    run, where = ended_attempt(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    account = json.loads(where.read_text())
    account["usage"] = {"input": 70, "output": 40}
    where.write_text(json.dumps(account))
    orgs.send("northwind")
    # The named counters alone (the founder's 5 A of 2026-10-12): a cache read the harness did not report is null.
    assert len(uploads) == 2 and uploads[1]["attempts"][0]["usage"] == {"input": 70, "output": 40, "cache_read": None}


def test_receipts_written_before_attempts_were_kept_are_still_read(local, monkeypatch):
    task(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    path = state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest() / orgs.RECEIPTS
    receipts = json.loads(path.read_text())
    receipts.pop("attempts", None)
    path.write_text(json.dumps(receipts))
    assert orgs.delivery("northwind")["acknowledged"] == receipts["acknowledged"]
    ended_attempt(local)
    orgs.send("northwind")
    assert len(uploads) == 2 and "attempts" in json.loads(path.read_text())


def test_claim_does_not_include_tasks_finished_after_preview(local):
    first, first_path = task(local)
    offered = orgs.earlier_tasks("northwind")
    second, second_path = task(local)
    orgs.connect(KEY, CHECKED, "", True, offered=offered)
    assert json.loads(first_path.read_text())["person"]["claimed"] is True
    assert "person" not in json.loads(second_path.read_text())
    assert {t["run"] for t in summary.document("northwind")["tasks"]} == {first, second}


def test_claim_never_writes_through_record_link(local):
    _, path = task(local)
    offered = orgs.earlier_tasks("northwind")
    outside = local / "outside.json"; outside.write_bytes(path.read_bytes()); before = outside.read_bytes()
    path.unlink(); path.symlink_to(outside)
    orgs.connect(KEY, CHECKED, "", True, offered=offered)
    assert outside.read_bytes() == before


@pytest.mark.parametrize("command", ["_merge", "_abandon", "_attribute", "_verdict"])
def test_all_four_successful_commands_trigger(command, local, monkeypatch):
    import argparse
    calls = []
    function = lambda _: 0
    monkeypatch.setattr(cli, command, function)
    monkeypatch.setattr(orgs, "trigger", lambda: calls.append(True))
    class Parser:
        def parse_args(self, _): return argparse.Namespace(run=function)
    monkeypatch.setattr(cli, "_parser", lambda: Parser())
    assert cli.main([]) == 0 and calls == [True]


def test_console_starts_and_retries_without_overlapping_lifecycle(local, monkeypatch):
    seen = threading.Event(); calls = []
    monkeypatch.setattr(orgs, "RETRY_SECONDS", 0.01)
    def trigger():
        calls.append(True)
        if len(calls) >= 2: seen.set()
    monkeypatch.setattr(orgs, "trigger", trigger)
    with console.start() as serving:
        assert seen.wait(60)
    assert not serving._retry_thread.is_alive()


def test_nonblocking_issue_cannot_claim_would_block_as_issued():
    class Socket:
        def setblocking(self, value): assert value is False
        def send(self, data): raise BlockingIOError
    class Connection: sock = Socket()
    upload = object.__new__(orgs._Upload); upload.conn = Connection(); upload.data = b"data"; upload.sent = 0
    with pytest.raises(BlockingIOError): upload.issue()
    assert upload.sent == 0


def test_first_delegation_records_identity_without_local_dependency(machine, monkeypatch):
    import routemark_driver as driver
    from test_judge_guarantees import a_project
    repo = a_project(machine)
    driver.name_the_organisation(repo, org="northwind")
    for name, value in machine.env().items(): monkeypatch.setenv(name, value)
    monkeypatch.setenv("CODEX_HOME", str(machine.tmp / "codex"))
    monkeypatch.setattr(orgs, "trigger", lambda: None)
    connect()
    # Each attempt below ends in a `routemark delegate` process of its own, and an attempt's end starts the
    # sender there (TEAM-4), out of reach of the stand-in above. The sender's own lock is held here for the
    # whole test, so a sender started then finds it taken and sends nothing; the connection is taken off
    # before the lock is let go, so one that starts later finds nothing to send. No request leaves.
    with orgs._held("northwind") as (_, held):
        fcntl.flock(held, fcntl.LOCK_EX)
        try:
            done, account = driver.delegate(machine, repo)
            assert done.returncode == 0, done.stderr
            recorded = driver.run_record(machine, account["run"])
            assert recorded["person"] == {"id": PERSON, "name": "Sam", "claimed": False}
            connect(checked={**CHECKED, "person_id": "33333333-3333-4333-8333-333333333333"})
            from routemark import judge
            done, found = driver.judge(machine, account["run"])
            assert done.returncode == 0
            judge.record_verdict(account["run"], "fail", "controller: synthetic",
                                 [{"text": "Synthetic follow-up", "blocking": True}],
                                 tree=found["tree"], harness="opencode", model="synthetic", say=lambda _: None)
            done, later = driver.delegate(machine, repo, after=account["run"],
                                          instruction="Check the synthetic follow-up")
            assert done.returncode == 0, done.stderr
            assert driver.run_record(machine, account["run"])["person"] == recorded["person"]
            assert "person" not in driver.run_record(machine, later["run"])
        finally:
            orgs.remove("northwind")


def test_answer_survives_key_replacement_and_removal_forgets_only_answer(local):
    task(local)
    assert len(orgs.claim_offer("northwind", summary.document("northwind"))) == 1
    connect(claim=False)
    assert orgs.claim_offer("northwind", summary.document("northwind")) == []
    connect(claim=True, checked={**CHECKED, "person_id": "33333333-3333-4333-8333-333333333333"})
    assert summary.document("northwind")["tasks"][0]["person"] is None
    orgs.remove("northwind")
    assert len(orgs.claim_offer("northwind", summary.document("northwind"))) == 1
    connect(claim=True)
    orgs.remove("northwind")
    assert orgs.claim_offer("northwind", summary.document("northwind")) == []


def test_connection_never_marks_a_linked_home(local):
    outside = local / "outside"; outside.mkdir()
    state.home().symlink_to(outside, target_is_directory=True)
    with pytest.raises(OSError):
        connect()
    assert list(outside.iterdir()) == []


def test_a_waiting_line_alone_is_sent_once_and_again_when_it_goes(local, monkeypatch):
    """A document that holds no task and no attempt is sent where it holds a waiting line, and once more
    when its last line has gone, so that the service's queue loses it; with nothing changed, nothing."""
    run, _, folder = a_question(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1, "a document that holds a waiting line and nothing else was not sent"
    assert (uploads[0]["tasks"], uploads[0]["attempts"]) == ([], [])
    assert [(line["run"], line["waits_on"]) for line in uploads[0]["waiting"]] == [(run, "answer")]
    orgs.send("northwind")
    assert len(uploads) == 1, "an acknowledged waiting line was sent again"
    (folder / "answer.txt").write_text("The newer one.\n")
    orgs.send("northwind")
    assert len(uploads) == 2 and uploads[1]["waiting"] == [], (
        "a document whose last waiting line had gone was not sent, so the service's queue keeps it")
    assert (uploads[1]["tasks"], uploads[1]["attempts"]) == ([], [])
    orgs.send("northwind")
    assert len(uploads) == 2, "a document that holds nothing was sent again with nothing changed"
    status = orgs.delivery("northwind")
    assert status["pending"] == 0 and status["eligible"] == 0 and status["acknowledged"] is not None


def test_a_document_that_holds_nothing_and_never_held_a_line_is_not_sent(local, monkeypatch):
    task(local, finished=False)  # a run still going, with nothing ended and nothing asked
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert uploads == [], "a document with no task, no attempt and no waiting line was sent"


def test_a_waiting_line_does_not_make_a_finished_task_wait_for_receipt(local, monkeypatch):
    done, _ = task(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1 and orgs.delivery("northwind")["pending"] == 0
    before = orgs.fingerprints(summary.document("northwind"))
    run, where = ended_attempt(local, judgement={"tree": "3f" * 20, "judged": AT})
    after = orgs.fingerprints(summary.document("northwind"))
    assert after[0] == before[0], "a waiting line changed a finished task's fingerprint"
    assert after[2] != before[2] and after[3] != before[3], "the waiting section has no fingerprint of its own"
    assert orgs.delivery("northwind")["pending"] == 0, "a waiting line made a finished task wait for receipt"
    orgs.send("northwind")
    assert len(uploads) == 2 and [line["run"] for line in uploads[1]["waiting"]] == [run]
    receipts = json.loads((state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest()
                           / orgs.RECEIPTS).read_text())
    assert receipts["waiting"]["fingerprint"] == after[2] and orgs._time(receipts["waiting"]["at"]), (
        "the waiting section's fingerprint is not kept beside the tasks' and the attempts'")
    account = json.loads(where.read_text())
    account["review"] = {"verdict": "pass", "tree": "3f" * 20, "harness": "opencode", "model": "synthetic",
                         "recorded": AT, "findings": []}
    where.write_text(json.dumps(account))
    assert orgs.delivery("northwind")["pending"] == 0
    orgs.send("northwind")
    assert len(uploads) == 3 and uploads[2]["waiting"] == [], "a line that went was not sent"
    orgs.send("northwind")
    assert len(uploads) == 3


def test_receipts_written_before_the_waiting_section_was_kept_are_still_read(local, monkeypatch):
    task(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    path = state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest() / orgs.RECEIPTS
    receipts = json.loads(path.read_text())
    receipts.pop("waiting")
    path.write_text(json.dumps(receipts))
    assert orgs.delivery("northwind")["acknowledged"] == receipts["acknowledged"]
    assert orgs.delivery("northwind")["pending"] == 0
    ended_attempt(local, judgement={"tree": "3f" * 20, "judged": AT})
    orgs.send("northwind")
    assert len(uploads) == 2 and json.loads(path.read_text())["waiting"] is not None


@pytest.mark.parametrize("bad", [{"fingerprint": "not a digest", "at": AT}, {"fingerprint": "a" * 64},
                                 {"fingerprint": "a" * 64, "at": "yesterday"}, "a" * 64, 7])
def test_a_waiting_receipt_of_another_shape_is_not_a_receipts_file(local, monkeypatch, bad):
    task(local)
    connect()
    fake_upload(monkeypatch)
    orgs.send("northwind")
    path = state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest() / orgs.RECEIPTS
    receipts = json.loads(path.read_text())
    assert orgs._receipts(receipts)
    assert not orgs._receipts({**receipts, "waiting": bad})
    assert not orgs._receipts({**receipts, "another": None})


@pytest.mark.parametrize("command", ["_judge", "_answer"])
def test_a_judgement_and_an_answer_trigger_through_the_commands_own_code(command, local, monkeypatch):
    """`main` starts the sender for the four commands it always did, and for no other: a judgement's and an
    answer's sends start inside those commands, after what they write (`tests/guarantees/`)."""
    import argparse
    calls = []
    function = lambda _: 0
    monkeypatch.setattr(cli, command, function)
    monkeypatch.setattr(orgs, "trigger", lambda: calls.append(True))
    class Parser:
        def parse_args(self, _): return argparse.Namespace(run=function)
    monkeypatch.setattr(cli, "_parser", lambda: Parser())
    assert cli.main([]) == 0 and calls == []


def test_a_key_is_checked_at_the_team_services_real_address(monkeypatch):
    """The console reaches the service at team.routemark.ai, where production's keys are: a key made there and
    checked at the test address is refused. The page's "create an organisation" link opens the same host."""
    opened = []
    class Connection:
        def __init__(self, host, port=None, timeout=None):
            opened.append((host, port))
        def request(self, *args, **kwargs):
            raise OSError("no network in this test")
        def close(self):
            pass
    monkeypatch.setattr(http.client, "HTTPSConnection", Connection)
    with pytest.raises(OSError):
        orgs.check_key(KEY)
    assert opened == [("team.routemark.ai", None)]
    assert orgs.CREATE_ORGANISATION == "https://team.routemark.ai/organisations/new"
