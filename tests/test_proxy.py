"""Routemark's proxy for API keys (ROU-186; SETUP-2's one exception, SAFE-1): the module on its own.

The founder's words (SETUP-2 as reworded, 2026-10-19): "on a sandboxed project, Routemark's proxy reads an API
key the user exported and puts it on a delegate's request as the request leaves, only when the request goes to
that key's own provider, so the key never enters the sandbox. The proxy never writes the key anywhere."

Every test here runs the proxy in this process against a stand-in on 127.0.0.1 (`tests/support/
upstream_stand_in.py`), handed to it as its `connect`: no test lets it reach a real provider. Every key is a
synthetic one made for the test it is in.
"""

from __future__ import annotations

import http.client
import io
import os
import re
import secrets
import socket
import ssl
import sys
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))

from upstream_stand_in import StandIn  # noqa: E402

from routemark import credentials, proxy  # noqa: E402

VARIABLE = "ROUTEMARK_TEST_PROVIDER_KEY"  # a name of the test's own: never a real provider's variable
UPSTREAM = "https://upstream.example.test"


def a_key() -> str:
    return "sk-test-" + secrets.token_hex(16)


@pytest.fixture
def key(monkeypatch):
    value = a_key()
    monkeypatch.setenv(VARIABLE, value)
    return value


def started(stand_in, header="Authorization", prefix="Bearer ", upstream=UPSTREAM):
    made = proxy.start(VARIABLE, upstream, header, prefix, connect=stand_in.connect)
    assert made is not None, "the proxy did not start with its key exported"
    return made


def ask(made, method="POST", target="/api/v1/chat/completions", headers=None, body=b'{"model":"m"}',
        port=None):
    connection = http.client.HTTPConnection("127.0.0.1", port or made.port, timeout=30)
    connection.request(method, target, body=body, headers=headers or {})
    answer = connection.getresponse()
    return answer.status, dict(answer.getheaders()), answer.read()


def bearer(made) -> dict:
    return {"Authorization": f"Bearer {made.the_pass}"}


# --- the pass --------------------------------------------------------------------------------------------


def test_the_pass_is_shaped_like_a_key_the_remover_hides_and_is_new_every_time():
    """Design M5: `sk-` and at least 20 letters and digits is the remover's "provider API key"; a value the
    remover treats as a placeholder is NOT hidden, and one holding `sk-ant-oat` is sent another way by one
    harness. The brief: `sk-rm-` and at least 32 random letters and digits, new for every attempt."""
    seen = set()
    for _ in range(200):
        made = proxy.a_pass()
        assert re.fullmatch(r"sk-rm-[A-Za-z0-9]{32,}", made), made
        assert "sk-ant-oat" not in made
        assert not credentials._looks_like_a_placeholder(made), made
        assert made not in credentials.redact(f"the delegate's variable is {made}"), "the remover kept the pass"
        seen.add(made)
    assert len(seen) == 200, "a pass came round twice"


def test_a_pass_that_would_read_as_a_placeholder_is_never_handed_out(monkeypatch):
    """A random run of letters can spell a word the remover takes for a placeholder ("changeme"): such a pass
    would be printed whole. It is drawn again."""
    drawn = iter(["changemeAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "B" * 40])
    monkeypatch.setattr(proxy, "_drawn", lambda: next(drawn))
    assert proxy.a_pass() == "sk-rm-" + "B" * 40


# --- what it is given -------------------------------------------------------------------------------------


def test_it_does_not_start_when_the_keys_variable_is_unset_or_empty(monkeypatch):
    with StandIn() as stand_in:
        monkeypatch.delenv(VARIABLE, raising=False)
        assert proxy.start(VARIABLE, UPSTREAM, "Authorization", "Bearer ", connect=stand_in.connect) is None
        monkeypatch.setenv(VARIABLE, "")
        assert proxy.start(VARIABLE, UPSTREAM, "Authorization", "Bearer ", connect=stand_in.connect) is None
        assert not proxy.exported(VARIABLE)
        monkeypatch.setenv(VARIABLE, a_key())
        assert proxy.exported(VARIABLE)
        assert proxy.exported_of(["ROUTEMARK_TEST_NOT_SET_EVER", VARIABLE]) == [VARIABLE]


def test_its_upstream_is_https_and_nothing_else(key):
    for upstream in ("http://upstream.example.test", "upstream.example.test", "ftp://upstream.example.test",
                     "https://", "https://upstream.example.test/with/a/path"):
        with pytest.raises(ValueError):
            proxy.start(VARIABLE, upstream, "Authorization", "Bearer ")


def test_it_listens_on_the_loopback_address_alone_at_a_port_the_system_picks(key):
    with StandIn() as stand_in:
        made = started(stand_in)
        try:
            assert made.address == f"http://127.0.0.1:{made.port}"
            assert made.port > 0
            assert made._server.server_address[0] == "127.0.0.1"
        finally:
            made.stop()


def test_the_default_connection_is_https_with_the_default_certificate_checks():
    """Measured M4: the installed Python verifies HTTPS with its default context. Made, never connected."""
    connection = proxy._to_the_upstream("upstream.example.test", 443)
    assert isinstance(connection, http.client.HTTPSConnection)
    assert connection.host == "upstream.example.test" and connection.port == 443
    assert connection._context.verify_mode == ssl.CERT_REQUIRED and connection._context.check_hostname
    assert connection.sock is None, "a connection was opened by making it"


# --- what it forwards -------------------------------------------------------------------------------------


def test_with_the_pass_the_request_goes_on_whole_with_the_key_in_the_passs_place(key):
    with StandIn(status=200, body=b'{"ok":true}') as stand_in:
        made = started(stand_in)
        try:
            body = b'{"model":"m","messages":[{"role":"user","content":"hello"}]}'
            status, _headers, answer = ask(made, "POST", "/api/v1/chat/completions?stream=true",
                                           headers={**bearer(made), "http-referer": "https://pi.dev",
                                                    "Content-Type": "application/json"}, body=body)
        finally:
            made.stop()
    assert (status, answer) == (200, b'{"ok":true}')
    (arrived,) = stand_in.requests
    assert arrived["method"] == "POST" and arrived["target"] == "/api/v1/chat/completions?stream=true"
    assert arrived["body"] == body
    assert stand_in.header(arrived, "Authorization") == [f"Bearer {key}"]
    assert stand_in.header(arrived, "Host") == ["upstream.example.test"]
    assert stand_in.header(arrived, "http-referer") == ["https://pi.dev"], "the harness's own header was dropped"
    assert stand_in.header(arrived, "Content-Type") == ["application/json"]
    assert made.the_pass not in str(arrived["headers"]), "the pass went on to the provider"


def test_a_key_that_travels_in_its_own_header_is_put_there_without_a_scheme(key):
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in, header="x-api-key", prefix="")
        try:
            status, _, _ = ask(made, "POST", "/v1/messages?beta=true", headers={"x-api-key": made.the_pass})
        finally:
            made.stop()
    assert status == 200
    (arrived,) = stand_in.requests
    assert stand_in.header(arrived, "x-api-key") == [key]
    assert arrived["target"] == "/v1/messages?beta=true"


def test_hop_by_hop_headers_are_dropped_on_the_way_out(key):
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in)
        try:
            ask(made, headers={**bearer(made), "Connection": "keep-alive, X-Only-This-Hop", "Keep-Alive": "5",
                               "X-Only-This-Hop": "1", "Proxy-Authorization": "Basic Zm9vOmJhcg==",
                               "TE": "trailers", "Upgrade": "websocket", "X-Kept": "yes"})
        finally:
            made.stop()
    (arrived,) = stand_in.requests
    names = {name.lower() for name, _ in arrived["headers"]}
    for dropped in ("keep-alive", "x-only-this-hop", "proxy-authorization", "te", "upgrade"):
        assert dropped not in names, dropped
    assert stand_in.header(arrived, "X-Kept") == ["yes"]


def test_a_chunked_request_body_is_forwarded_whole(key):
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in)
        try:
            with socket.create_connection(("127.0.0.1", made.port), timeout=30) as raw:
                raw.sendall(b"POST /api/v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                            + f"Authorization: Bearer {made.the_pass}\r\n".encode()
                            + b"Transfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n")
                raw.recv(65536)
        finally:
            made.stop()
    (arrived,) = stand_in.requests
    assert arrived["body"] == b"hello world"


def test_the_answer_comes_back_with_its_status_and_headers_without_its_hop_by_hop_ones(key):
    with StandIn(status=429, body=b'{"error":"slow down"}',
                 headers=[("Retry-After", "7"), ("X-Request-Id", "abc"), ("Keep-Alive", "timeout=5")]) as stand_in:
        made = started(stand_in)
        try:
            status, headers, body = ask(made, headers=bearer(made))
        finally:
            made.stop()
    assert status == 429 and body == b'{"error":"slow down"}'
    assert headers.get("Retry-After") == "7" and headers.get("X-Request-Id") == "abc"
    assert "Keep-Alive" not in headers


def _the_first_piece(pieces: list[bytes]) -> tuple[bytes, bytes]:
    """(what reached the harness while the provider held back its second piece, then all the rest)."""
    hold = threading.Event()
    with StandIn(status=200, pieces=pieces, hold=hold, headers=[("Content-Type", "text/event-stream")]) as stand_in:
        made = started(stand_in)
        try:
            connection = http.client.HTTPConnection("127.0.0.1", made.port, timeout=10)
            connection.request("POST", "/api/v1/chat/completions", body=b"{}", headers=bearer(made))
            answer = connection.getresponse()
            assert answer.status == 200
            try:
                first = answer.read1(65536)
            except TimeoutError:
                return b"", b""
            hold.set()
            return first, answer.read()
        finally:
            hold.set()
            made.stop()


def test_a_streamed_answer_is_passed_back_as_it_arrives_never_held_whole(key):
    """Providers stream. The first piece reaches the harness while the provider has not sent the rest: nothing
    of it is held, since nothing at its end could be the start of the key."""
    first_piece = b"data: " + b"first " * 30 + b"\n\n"
    first, rest = _the_first_piece([first_piece, b"data: second\n\n"])
    assert first == first_piece, "the first piece did not come back whole before the rest was sent"
    assert first + rest == first_piece + b"data: second\n\n"


def test_a_short_first_event_reaches_the_harness_whole_and_at_once(key):
    """A provider's keep-alive or a short event, far shorter than the key, is not held for the next one: a
    provider that pauses after it must not leave the harness waiting (Codex's re-check, the founder's A)."""
    first, rest = _the_first_piece([b"data: ok\n\n", b"data: second\n\n"])
    assert first == b"data: ok\n\n", f"the short first event was held back until more came: {first!r}"
    assert first + rest == b"data: ok\n\ndata: second\n\n"


def test_only_an_end_that_could_be_the_start_of_the_key_is_held():
    """What is held between pieces is the longest end of what has come that is the start of the key, whole or
    stripped, and nothing else."""
    key, the_pass = a_key(), proxy.a_pass()
    body = proxy._UnkeyedBody(proxy._as_it_may_come_back(key), the_pass)
    assert body.piece(b"x" * 100) == b"x" * 100, "bytes that cannot start the key were held back"
    assert body.piece(b"data: " + key[:9].encode()) == b"data: ", "the start of the key was not held"
    assert body.piece(key[9:].encode() + b"\n\n") == the_pass.encode() + b"\n\n"
    assert body.piece(b"ok s") == b"ok ", "one byte that could start the key was not held"
    assert body.piece(b"z") + body.end() == b"sz"
    spaced = proxy._UnkeyedBody(proxy._as_it_may_come_back(f" {key} "), the_pass)
    assert spaced.piece(b"ok ") == b"ok", "the start of the key as exported, whitespace and all, was not held"
    assert spaced.piece(f"{key} ".encode()) + spaced.end() == the_pass.encode()


# --- the answer, with the key taken out ---------------------------------------------------------------------


def test_the_request_asks_the_provider_for_an_answer_it_can_read_whatever_the_harness_asked(key):
    """The body is read for the key, so it must come uncompressed: `identity`, in place of the harness's own."""
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in)
        try:
            status, headers, _ = ask(made, headers={**bearer(made), "Accept-Encoding": "gzip, deflate, br"})
        finally:
            made.stop()
    (arrived,) = stand_in.requests
    assert stand_in.header(arrived, "Accept-Encoding") == ["identity"]
    assert status == 200 and "Content-Encoding" not in headers


def _asked(made, headers: dict) -> tuple[int, str, list[tuple[str, str]], bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", made.port, timeout=30)
    connection.request("POST", "/api/v1/chat/completions", body=b"{}", headers=headers)
    answer = connection.getresponse()
    return answer.status, answer.reason, answer.getheaders(), answer.read()


def test_a_key_the_provider_repeats_comes_back_as_the_pass_in_the_status_line_headers_and_body(key):
    """A provider's error that repeats the credential it was sent (a reason, a header, a body cut in the middle
    of the key) reaches the harness with the pass where the key was: the pass is all the harness ever sent."""
    with StandIn(echo="Authorization") as stand_in:
        made = started(stand_in)
        try:
            status, reason, headers, body = _asked(made, bearer(made))
        finally:
            made.stop()
    assert stand_in.header(stand_in.requests[0], "Authorization") == [f"Bearer {key}"], "a witness"
    assert key not in reason and key not in str(headers) and key.encode() not in body
    assert status == 401 and reason == f"Unauthorized Bearer {made.the_pass}"
    assert ("X-Echo", f"Bearer {made.the_pass}") in headers
    assert (f"X-Echo-{made.the_pass}", "ordinary") in headers, "a header's name kept the key"
    assert body == f'{{"error":{{"message":"not a key this provider knows: Bearer {made.the_pass}"}}}}'.encode()


def test_an_answer_whose_length_changes_with_the_key_put_back_still_arrives_whole(key):
    """The pass is not the key's length, so the answer goes back in chunks, never with the provider's length."""
    said = b'{"error":"the key ' + key.encode() + b' is not known"}'
    with StandIn(status=401, body=said) as stand_in:
        made = started(stand_in)
        try:
            status, _, headers, body = _asked(made, bearer(made))
        finally:
            made.stop()
    assert status == 401 and body == said.replace(key.encode(), made.the_pass.encode())
    assert "Content-Length" not in dict(headers)


def test_the_key_is_taken_out_of_a_body_however_it_is_split_into_pieces():
    """At every split point, with the key in the middle, at the very start and the very end, twice in a row and
    alone; in one-byte pieces; and with empty pieces between."""
    key, the_pass = a_key(), proxy.a_pass()
    k = key.encode()
    for whole in (b'{"error":"bad key ' + k + b'","again":"' + k + b'"}', k + b" at the start and the end " + k,
                  k + k, k, b"s" + k[:-1] + b" nearly " + k[:5]):
        expected = whole.replace(k, the_pass.encode())
        for cut in range(len(whole) + 1):
            for then in (cut, min(len(whole), cut + 7), len(whole)):
                body = proxy._UnkeyedBody(proxy._as_it_may_come_back(key), the_pass)
                out = body.piece(whole[:cut]) + body.piece(whole[cut:then]) + body.piece(whole[then:]) + body.end()
                assert out == expected, (whole, cut, then)
        body = proxy._UnkeyedBody(proxy._as_it_may_come_back(key), the_pass)
        assert b"".join(body.piece(whole[at:at + 1]) + body.piece(b"") for at in range(len(whole))) \
            + body.end() == expected, whole


def test_the_key_is_taken_out_whole_and_without_the_whitespace_around_it_as_the_proxys_words_take_it():
    """`_said`'s rule: a key exported with spaces round it is taken out as it is and as it is stripped."""
    bare, the_pass = a_key(), proxy.a_pass()
    exported_as = f"  {bare} "
    keys = proxy._as_it_may_come_back(exported_as)
    assert proxy._unkeyed(f"sent [{exported_as}] and [{bare}]", keys, the_pass) == f"sent [{the_pass}] and [{the_pass}]"
    body = proxy._UnkeyedBody(keys, the_pass)
    assert body.piece(f"key={bare};".encode()) + body.end() == f"key={the_pass};".encode()


def test_an_answer_still_compressed_is_not_passed_on_and_the_harness_is_told_in_plain_words(key, capfd):
    """A provider that compresses though the proxy asked for nothing of the kind: its answer cannot be checked
    for the key, so none of it goes back; the harness is told why."""
    with StandIn(status=200, body=b'{"answer":"the provider\'s own words"}', compress="always",
                 headers=[("X-Request-Id", "abc")]) as stand_in:
        made = started(stand_in)
        try:
            status, _, headers, body = _asked(made, bearer(made))
        finally:
            made.stop()
    assert len(stand_in.requests) == 1, "a witness: the request did not reach the provider"
    assert status == 502, (status, body)
    assert "Content-Encoding" not in dict(headers) and "X-Request-Id" not in dict(headers)
    assert body.decode() == ("Routemark's proxy received the provider's answer compressed, in a form it cannot "
                             "check, so nothing of it was passed on.\n")
    printed = capfd.readouterr()
    assert printed.out == "" and printed.err == ""


@pytest.mark.parametrize("method, status, given", [
    ("HEAD", 200, {"compress": "always"}),
    ("POST", 204, {"compress": "never", "body": b"", "headers": [("Content-Encoding", "gzip")]}),
    ("GET", 304, {"compress": "never", "body": b"", "headers": [("Content-Encoding", "gzip")]}),
    ("HEAD", 200, {"transfer": "gzip"}),
])
def test_an_answer_that_carries_no_body_passes_back_whatever_coding_it_names(key, method, status, given):
    """A HEAD's answer, a 204 and a 304 carry no body, so there is nothing in them to check for the key: one
    marked compressed passes back as any other, with no body."""
    with StandIn(status=status, **given) as stand_in:
        made = started(stand_in)
        try:
            answered, headers, body = ask(made, method, headers=bearer(made), body=None)
        finally:
            made.stop()
    assert len(stand_in.requests) == 1, "a witness: the request did not reach the provider"
    assert (answered, body) == (status, b""), (answered, body)
    if "compress" in given:
        assert headers.get("Content-Encoding") == "gzip"


def test_an_answer_with_a_transfer_coding_is_not_passed_on_and_the_harness_is_told_in_the_same_words(key, capfd):
    """A transfer coding the standard library does not take off (`Transfer-Encoding: gzip`, which no provider
    uses) leaves the body in a form the proxy cannot check, as a compressed one is: the same case, the same words."""
    with StandIn(status=200, body=b'{"answer":"the provider\'s own words"}', transfer="gzip",
                 headers=[("X-Request-Id", "abc")]) as stand_in:
        made = started(stand_in)
        try:
            status, _, headers, body = _asked(made, bearer(made))
        finally:
            made.stop()
    assert len(stand_in.requests) == 1, "a witness: the request did not reach the provider"
    assert status == 502, (status, body)
    assert "X-Request-Id" not in dict(headers)
    assert body.decode() == ("Routemark's proxy received the provider's answer compressed, in a form it cannot "
                             "check, so nothing of it was passed on.\n")
    printed = capfd.readouterr()
    assert printed.out == "" and printed.err == ""


class _Arrived:
    """What an answer's head reads from, for the standard library's own reading of it."""

    def __init__(self, raw: bytes):
        self._file = io.BytesIO(raw)

    def makefile(self, _mode):
        return self._file


@pytest.mark.parametrize("given, readable", [
    ([], True), (["chunked"], True), (["Chunked"], True), (["chunked "], False), (["gzip"], False),
    (["gzip, chunked"], False), (["chunked, gzip"], False), (["chunked", "chunked"], False),
    (["chunked", "gzip"], False), (["identity"], False), ([""], False),
])
def test_a_body_is_read_with_no_transfer_coding_or_one_plain_chunked_and_no_other(given, readable):
    """`chunked` alone is taken off by the standard library before the proxy reads; anything else, or `chunked`
    with a stray space it does not take off, would leave the body in a form the proxy cannot check."""
    head = b"HTTP/1.1 200 OK\r\n" + b"".join(b"Transfer-Encoding: " + value.encode() + b"\r\n" for value in given)
    answer = http.client.HTTPResponse(_Arrived(head + b"\r\n"))
    answer.begin()
    assert proxy._a_body_it_can_read(answer) is readable


def test_whatever_host_the_request_names_it_goes_to_the_one_upstream(key):
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in)
        try:
            ask(made, headers={**bearer(made), "Host": "evil.example"})
        finally:
            made.stop()
    assert stand_in.asked == [("upstream.example.test", 443)]
    assert stand_in.header(stand_in.requests[0], "Host") == ["upstream.example.test"]


def test_an_upstream_on_another_port_is_named_with_it_in_the_host_header(key):
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in, upstream="https://upstream.example.test:8443")
        try:
            ask(made, headers=bearer(made))
        finally:
            made.stop()
    assert stand_in.asked == [("upstream.example.test", 8443)]
    assert stand_in.header(stand_in.requests[0], "Host") == ["upstream.example.test:8443"]


# --- what it refuses --------------------------------------------------------------------------------------


def test_a_request_naming_a_host_in_its_target_is_refused_and_nothing_is_forwarded(key):
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in)
        try:
            with socket.create_connection(("127.0.0.1", made.port), timeout=30) as raw:
                raw.sendall(b"POST http://evil.example/steal HTTP/1.1\r\nHost: evil.example\r\n"
                            + f"Authorization: Bearer {made.the_pass}\r\nContent-Length: 0\r\n\r\n".encode())
                said = raw.recv(65536)
        finally:
            made.stop()
    assert said.startswith(b"HTTP/1.1 400"), said[:40]
    assert stand_in.requests == [] and stand_in.asked == []


def test_a_connect_request_is_refused(key):
    with StandIn() as stand_in:
        made = started(stand_in)
        try:
            with socket.create_connection(("127.0.0.1", made.port), timeout=30) as raw:
                raw.sendall(b"CONNECT upstream.example.test:443 HTTP/1.1\r\nHost: upstream.example.test:443\r\n"
                            + f"Authorization: Bearer {made.the_pass}\r\n\r\n".encode())
                said = raw.recv(65536)
        finally:
            made.stop()
    assert not said.startswith(b"HTTP/1.1 2"), said[:40]
    assert stand_in.requests == [] and stand_in.asked == []


# --- errors, said without the key -------------------------------------------------------------------------


def _nowhere(_host, _port):
    return http.client.HTTPConnection("127.0.0.1", 1, timeout=5)


def test_an_upstream_that_cannot_be_reached_is_a_502_whose_words_carry_neither_key_nor_pass(key, capfd):
    made = proxy.start(VARIABLE, UPSTREAM, "Authorization", "Bearer ", connect=_nowhere)
    try:
        status, _, body = ask(made, headers=bearer(made))
    finally:
        made.stop()
    assert status == 502
    said = body.decode()
    assert "upstream.example.test" in said and "Routemark" in said, said
    assert key not in said and made.the_pass not in said
    printed = capfd.readouterr()
    assert printed.out == "" and printed.err == "", "the proxy printed something of its own"


def test_a_key_the_request_cannot_carry_is_said_without_it(monkeypatch, capfd):
    """An honest slip: a key exported with a stray carriage return (read from a file saved on Windows). The
    standard library refuses the header and names its value; the words the harness gets name neither."""
    key = a_key()
    monkeypatch.setenv(VARIABLE, key + "\r")
    with StandIn() as stand_in:
        made = started(stand_in)
        try:
            status, _, body = ask(made, headers=bearer(made))
        finally:
            made.stop()
    assert status == 502
    assert key not in body.decode() and made.the_pass not in body.decode(), body
    assert stand_in.requests == [], "a request that could not carry the key went out"
    printed = capfd.readouterr()
    assert key not in printed.out + printed.err


def test_a_key_with_no_shape_the_remover_knows_is_still_never_said(monkeypatch):
    """The remover knows `sk-` keys by their shape; a provider's key with no known shape is taken out of the
    proxy's words by its value."""
    key = "plain" + secrets.token_hex(20)
    monkeypatch.setenv(VARIABLE, key + "\r")
    with StandIn() as stand_in:
        made = started(stand_in)
        try:
            status, _, body = ask(made, headers=bearer(made))
        finally:
            made.stop()
    assert status == 502 and key not in body.decode(), body


# --- the environment it lays over a delegate's ------------------------------------------------------------


def test_the_delegates_environment_gets_the_pass_in_the_keys_place_and_loopback_kept_off_any_proxy(key):
    with StandIn() as stand_in:
        made = started(stand_in)
        try:
            given = {"PATH": "/usr/bin", VARIABLE: key, "OTHER_PROVIDER_API_KEY": "kept-as-today",
                     "HTTP_PROXY": "http://corporate.example:3128"}
            laid = made.laid_over(given)
            assert laid[VARIABLE] == made.the_pass and key not in laid.values()
            assert laid["OTHER_PROVIDER_API_KEY"] == "kept-as-today", "his 3 A: other keys stay as today"
            assert laid["HTTP_PROXY"] == "http://corporate.example:3128"
            assert laid["NO_PROXY"] == "127.0.0.1,localhost" and laid["no_proxy"] == "127.0.0.1,localhost"
            assert given[VARIABLE] == key, "the environment handed in was changed in place"
            already = made.laid_over({"NO_PROXY": "internal.example", "no_proxy": "internal.example"})
            assert already["NO_PROXY"] == "internal.example,127.0.0.1,localhost"
            assert already["no_proxy"] == "internal.example,127.0.0.1,localhost"
        finally:
            made.stop()


# --- stopping ---------------------------------------------------------------------------------------------


def test_once_stopped_its_port_refuses_and_a_connection_opened_before_gets_nothing_forwarded(key):
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in)
        early = socket.create_connection(("127.0.0.1", made.port), timeout=10)
        time.sleep(0.2)
        made.stop()
        with pytest.raises(OSError):
            socket.create_connection(("127.0.0.1", made.port), timeout=5).close()
        try:
            early.sendall(b"POST /x HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                          + f"Authorization: Bearer {made.the_pass}\r\nContent-Length: 0\r\n\r\n".encode())
            said = early.recv(65536)
        except OSError:
            said = b""
        finally:
            early.close()
        assert not said.startswith(b"HTTP/1.1 2"), said[:40]
        assert stand_in.requests == [], "a request was forwarded after the proxy stopped"
    made.stop()  # a second stop is nothing


def test_the_key_is_not_held_once_stopped(key):
    with StandIn() as stand_in:
        made = started(stand_in)
        made.stop()
    assert key not in repr(vars(made)), "the stopped proxy still holds the key"


def test_the_module_reads_no_other_variable_and_writes_nothing(key, tmp_path, monkeypatch):
    """The key is never written: not to a log, a record or a file. Run in an empty directory, nothing appears."""
    monkeypatch.chdir(tmp_path)
    with StandIn(status=200, body=b"{}") as stand_in:
        made = started(stand_in)
        try:
            ask(made, headers=bearer(made))
            ask(made, headers={"Authorization": "Bearer wrong"})
        finally:
            made.stop()
    assert list(tmp_path.iterdir()) == []
    assert os.environ[VARIABLE] == key, "the user's own environment was changed"
