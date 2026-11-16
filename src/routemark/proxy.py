"""Routemark's proxy for API keys: SETUP-2's one exception, for a sandboxed project (SAFE-1; ROU-186).

SETUP-2 in the founder's words (reworded 2026-10-19): "Routemark never sees, stores or passes its value, with
one exception: on a sandboxed project, Routemark's proxy reads an API key the user exported and puts it on a
delegate's request as the request leaves, only when the request goes to that key's own provider, so the key
never enters the sandbox. The proxy never writes the key anywhere." This file is that exception, and the one
file of the package the census lets read a key from the environment (`tests/charter/test_census_setup_2.py`).

One proxy per sandboxed attempt, in the process that starts the harness, for the harness's lifetime. What was
measured before it was built (`docs/proxy-design-2026-10-19.md`):

- M1: a process inside Routemark's sandbox reaches a listener outside it on 127.0.0.1, and so can EVERY
  process on the machine. So the delegate is given a PASS where the key would be, a random value made for one
  attempt, and the proxy forwards nothing that does not carry it: a request without this attempt's pass is
  answered 403 and nothing leaves;
- M4: the installed Python verifies HTTPS with its default context, which is what the proxy uses;
- M5: a pass shaped `sk-` and twenty or more letters and digits is hidden by the remover wherever it is
  printed, unless it reads as a placeholder, which a pass is never allowed to;
- M7: the package has no dependency of its own, so this is the standard library's `http.server` and
  `http.client`.

What it does with a request that carries the pass: the pass is replaced by the key in the header the key
travels in, and the request goes on with the same method, path, query and body to the ONE upstream origin it
was given (https, from the harness's adapter alone; nothing a delegate sends names the host), with `Host` set
to the upstream's, and `Accept-Encoding: identity` in place of whatever the harness asked, so the answer can be
read. The answer is passed back as it arrives, piece by piece: providers stream, and nothing here holds a whole
reply. Headers that belong to one hop are dropped both ways.

What comes back never carries the key into the sandbox (SETUP-2's "so the key never enters the sandbox"): a
provider that repeated the credential it was sent, in its status line, a header or its body, is passed back
with the pass in the key's place, the pass being all the harness ever sent. The body is checked as it streams,
the end of each piece that could be the start of the key held until the next one, so a key cut between two
pieces is found; an answer whose body comes compressed all the same, or with a transfer coding other than plain
chunks, cannot be checked, and nothing of it is passed on.

What it counts (the founder's 2 A of 2026-10-30, "measured and never trusted: the proxy counts the requests that
reach it"): every request it sent on to the upstream (`carried`), and every other request that reached it
(`refused`: without the pass, or with nothing it could send on). `counted()` says both; the run keeps them.

What it never does: write the key. Not to a log, a record, a file, an error message or anything printed. It
prints nothing at all; what the harness is told when something goes wrong goes through `_said`, which takes the
key and the pass out by their value before the remover reads the rest.
"""

from __future__ import annotations

import contextlib
import hmac
import http.client
import http.server
import os
import secrets
import socket
import ssl
import string
import threading
from collections.abc import Iterable, Mapping
from urllib.parse import urlsplit

from . import credentials

LOOPBACK = "127.0.0.1"
PASS_PREFIX = "sk-rm-"
_PASS_CHARACTERS = string.ascii_letters + string.digits
_PASS_LENGTH = 40  # after the prefix; the brief's floor is 32
_CONNECT_SECONDS = 30.0  # to open the connection to the upstream; once it is open, a provider may think for long
# Sent on to nobody, by RFC 9110's list, and `Host` and the framing, which are the proxy's own to set.
_HOP_BY_HOP = frozenset({"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "proxy-connection",
                         "te", "trailer", "transfer-encoding", "upgrade"})
_SET_HERE = frozenset({"host", "content-length", "accept-encoding"})
# The answer's codings the proxy can read the body of: none at all.
_READABLE = frozenset({"", "identity"})
# Kept in the loopback exemption a delegate's environment is given, so a user's own HTTP_PROXY does not take the
# call to 127.0.0.1 (measured for both harnesses that read the address from their models file).
_LOOPBACK_NAMES = ("127.0.0.1", "localhost")


def _drawn() -> str:
    return "".join(secrets.choice(_PASS_CHARACTERS) for _ in range(_PASS_LENGTH))


def a_pass() -> str:
    """A new pass: `sk-rm-` and forty random letters and digits, never one the remover would print whole.

    A run of random letters can spell a word the remover takes for a placeholder (`changeme`): drawn again.
    """
    while True:
        made = PASS_PREFIX + _drawn()
        if not credentials._looks_like_a_placeholder(made) and "sk-ant-oat" not in made:
            return made


def exported(variable: str) -> bool:
    """Whether the variable is set, and not empty, in this process's environment. Its value is not handed back."""
    return bool(os.environ.get(variable))


def exported_of(names: Iterable[str]) -> list[str]:
    """Which of these variables are set and not empty, by name, in order. No value is handed back."""
    return [name for name in names if exported(name)]


def _to_the_upstream(host: str, port: int) -> http.client.HTTPConnection:
    """The connection to the provider: HTTPS with the default context, made and not yet opened."""
    return http.client.HTTPSConnection(host, port, timeout=_CONNECT_SECONDS, context=ssl.create_default_context())


def _as_it_may_come_back(key: str) -> tuple[str, ...]:
    """The key as a provider may repeat it, longest first: whole, and without the whitespace around it, the
    two forms `_said` takes out."""
    return tuple(dict.fromkeys(filter(None, (key, key.strip()))))


def _unkeyed(text: str, keys: tuple[str, ...], the_pass: str) -> str:
    """Words of the provider's with the key put back as the pass, which is all the harness ever sent."""
    for value in keys:
        text = text.replace(value, the_pass)
    return text


class _UnkeyedBody:
    """The answer's body as it streams, with the key put back as the pass.

    A key can be cut between two pieces, so the longest end of what has come that is the start of the key (as
    it was given, or stripped) is held until the next piece comes, or the answer ends; everything before it goes
    on at once. Almost always nothing is held: a short event reaches the harness the moment it comes.
    """

    def __init__(self, keys: tuple[str, ...], the_pass: str):
        self._keys = [value.encode() for value in keys]
        self._pass = the_pass.encode()
        self._longest = max(len(value) for value in self._keys)
        self._held = b""

    def piece(self, piece: bytes) -> bytes:
        """What of the body can go on now that `piece` has come."""
        joined = self._held + piece
        for value in self._keys:
            joined = joined.replace(value, self._pass)
        cut = len(joined) - self._could_start_the_key(joined)
        joined, self._held = joined[:cut], joined[cut:]
        return joined

    def _could_start_the_key(self, joined: bytes) -> int:
        """How many bytes at the end of `joined` are the start of the key in one of its forms, the most of them."""
        for size in range(min(len(joined), self._longest - 1), 0, -1):
            if any(value.startswith(joined[-size:]) for value in self._keys):
                return size
        return 0

    def end(self) -> bytes:
        """What was held, once the answer has ended."""
        held, self._held = self._held, b""
        return held


def _codings(answer: http.client.HTTPResponse, header: str) -> list[str]:
    """Every coding the answer says it carries in `header`, in lower case."""
    return [token.strip().lower() for value in answer.headers.get_all(header) or [] for token in value.split(",")]


def _a_body_it_can_read(answer: http.client.HTTPResponse) -> bool:
    """Whether the answer's body reaches the proxy in a form it can check for the key: no content coding but
    identity, and no transfer coding but the one plain `chunked` the standard library has already taken off."""
    if any(coding not in _READABLE for coding in _codings(answer, "Content-Encoding")):
        return False
    transfer = _codings(answer, "Transfer-Encoding")
    return not transfer or (transfer == ["chunked"] and answer.chunked)


def _origin(upstream: str) -> tuple[str, int, str]:
    """(host, port, what `Host` says) of an https origin; ValueError for anything else."""
    parts = urlsplit(upstream)
    if parts.scheme != "https" or not parts.hostname or parts.path not in ("", "/") or parts.query or parts.fragment \
            or parts.username or parts.password:
        raise ValueError("the proxy's upstream is an https origin and nothing else")
    port = parts.port or 443
    return parts.hostname, port, parts.hostname if port == 443 else f"{parts.hostname}:{port}"


class Proxy:
    """One attempt's proxy. Made by `start`; `stop` ends it, and a second `stop` is nothing."""

    def __init__(self, variable: str, key: str, upstream: str, header: str, prefix: str, connect):
        self.variable, self.header, self.prefix = variable, header, prefix
        self.host, self.upstream_port, self.host_header = _origin(upstream)
        self.upstream = upstream
        self.connect = connect
        self.the_pass = a_pass()
        self._key: str | None = key
        self._open: set[socket.socket] = set()
        self._lock = threading.Lock()
        # The founder's 2 A of 2026-10-30: "the proxy counts the requests that reach it". `carried`, every
        # request sent on to the one upstream; `refused`, every other request that reached it (without the
        # pass, or with nothing it could send on). Together, every request that reached it.
        self._carried = self._refused = 0
        # Variables naming the proxy's address, for a harness that takes it from one (`point`).
        self._pointed: dict[str, str] = {}
        self._server = _Server((LOOPBACK, 0), _Carrying, self)
        self.port = self._server.server_address[1]
        self.address = f"http://{LOOPBACK}:{self.port}"
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.1},
                                        name="routemark-proxy", daemon=True)
        self._thread.start()

    def key(self) -> str | None:
        """The key, while the proxy is going; None once it has stopped."""
        with self._lock:
            return self._key

    def laid_over(self, environment: Mapping[str, str]) -> dict[str, str]:
        """A delegate's launch environment with the pass in the key's place and loopback kept off any proxy.

        Nothing else changes: every other key the user exported stays as it was (his 3 A of 2026-10-19).
        """
        laid = dict(environment)
        laid[self.variable] = self.the_pass
        laid.update(self._pointed)
        for name in ("NO_PROXY", "no_proxy"):
            laid[name] = ",".join([*filter(None, [laid.get(name)]), *_LOOPBACK_NAMES])
        return laid

    def point(self, variables: Mapping[str, str]) -> None:
        """Variables that name this proxy's address to a harness that takes it from one: laid over with the pass.
        An address and nothing else, never a key (the adapter's `through_the_proxy`, "environment")."""
        self._pointed = dict(variables)

    def counted(self) -> dict[str, int]:
        """`{"carried", "refused"}`: how many requests reached this proxy and went on, and how many did not."""
        with self._lock:
            return {"carried": self._carried, "refused": self._refused}

    def _count(self, carried: bool) -> None:
        with self._lock:
            if carried:
                self._carried += 1
            else:
                self._refused += 1

    def stop(self) -> None:
        """No more requests: the listener closed, every connection still open shut, and the key let go."""
        with self._lock:
            self._key = None
            still_open, self._open = list(self._open), set()
        if self._thread.is_alive():
            self._server.shutdown()
        self._server.server_close()
        for connection in still_open:
            with contextlib.suppress(OSError):
                connection.shutdown(socket.SHUT_RDWR)
        self._thread.join(timeout=5)

    def _keep(self, connection: socket.socket) -> bool:
        with self._lock:
            if self._key is None:
                return False
            self._open.add(connection)
            return True

    def _let_go(self, connection: socket.socket) -> None:
        with self._lock:
            self._open.discard(connection)

    def _said(self, text: str) -> str:
        """Words for the harness about what went wrong: the key and the pass out by value, then the remover."""
        key = self.key()
        for value in filter(None, (key, key.strip() if key else None, self.the_pass)):
            text = text.replace(value, "[removed]").replace(repr(value)[1:-1], "[removed]")
        return credentials.redact(text)


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, address, handler, proxy: Proxy):
        self.proxy = proxy
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self.proxy._keep(request):
            self.shutdown_request(request)
            return
        super().process_request(request, client_address)

    def shutdown_request(self, request):
        self.proxy._let_go(request)
        super().shutdown_request(request)

    def handle_error(self, request, client_address):
        """Nothing is printed: a traceback can quote a header's value, and this process's output is a person's."""


class _Carrying(http.server.BaseHTTPRequestHandler):
    """One request: refused without the pass, otherwise carried to the one upstream with the key in its place."""

    protocol_version = "HTTP/1.1"
    server: _Server

    def log_message(self, *_args) -> None:  # nothing is printed (the module's note)
        pass

    def log_error(self, *_args) -> None:
        pass

    def _answer(self, status: int, words: str) -> None:
        body = (words + "\n").encode()
        self.send_response_only(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    def _carry(self) -> None:
        proxy = self.server.proxy
        given = self.headers.get_all(proxy.header) or []
        expected = proxy.prefix + proxy.the_pass
        if len(given) != 1 or not hmac.compare_digest(given[0].encode(), expected.encode()):
            proxy._count(carried=False)
            self._answer(403, "Routemark's proxy refused this request: it did not carry this run's pass, so "
                              "nothing was sent on.")
            return
        key = proxy.key()
        if key is None:
            proxy._count(carried=False)
            self._answer(403, "Routemark's proxy has stopped: the run it was for is over, so nothing was sent on.")
            return
        if not self.path.startswith("/"):
            proxy._count(carried=False)
            self._answer(400, "Routemark's proxy takes a path only: the provider it sends to is fixed for this "
                              "run, so nothing was sent on.")
            return
        try:
            body = self._the_body()
        except Exception:
            proxy._count(carried=False)  # a body that could not be read: it reached the proxy, and went nowhere
            raise
        connection = proxy.connect(proxy.host, proxy.upstream_port)
        sent = False
        try:
            # Every header is set before the connection is opened: one the standard library refuses (a key
            # exported with a stray carriage return) stops the request here, before anything leaves.
            connection.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
            connection.putheader("Host", proxy.host_header)
            connection.putheader("Accept-Encoding", "identity")  # so the answer can be read for the key
            for name, value in self._going_on():
                connection.putheader(name, proxy.prefix + key if name.lower() == proxy.header.lower() else value)
            if body is not None:
                connection.putheader("Content-Length", str(len(body)))
            connection.endheaders(body)
            sent = True
            proxy._count(carried=True)  # it has gone to the upstream, whatever comes back
            if connection.sock is not None:
                connection.sock.settimeout(None)
            answer = connection.getresponse()
        except Exception as error:  # noqa: BLE001 -- said to the harness, without the key
            if not sent:
                proxy._count(carried=False)
            connection.close()
            self._answer(502, proxy._said(f"Routemark's proxy could not send this request to {proxy.upstream}: "
                                          f"{type(error).__name__}: {error}"))
            return
        try:
            self._pass_back(answer, key)
        except OSError:
            self.close_connection = True  # the harness went away mid-answer: nothing to say it to
        finally:
            connection.close()

    def _going_on(self) -> list[tuple[str, str]]:
        named_by_connection = {token.strip().lower() for value in self.headers.get_all("Connection") or []
                               for token in value.split(",")}
        return [(name, value) for name, value in self.headers.items()
                if name.lower() not in _HOP_BY_HOP | _SET_HERE | named_by_connection]

    def _the_body(self) -> bytes | None:
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            pieces = []
            while True:
                size = int(self.rfile.readline().split(b";", 1)[0].strip() or b"0", 16)
                if size == 0:
                    while self.rfile.readline() not in (b"\r\n", b"\n", b""):
                        pass
                    return b"".join(pieces)
                pieces.append(self.rfile.read(size))
                self.rfile.readline()
        length = self.headers.get("Content-Length")
        if length is not None:
            return self.rfile.read(int(length))
        return b"" if self.command in ("POST", "PUT", "PATCH") else None

    def _pass_back(self, answer: http.client.HTTPResponse, key: str) -> None:
        """The answer, as it arrives, with the key put back as the pass wherever the provider repeated it.

        Nothing of an answer whose body still came compressed, or with a transfer coding other than plain
        chunks, is passed on: it cannot be checked for the key. An answer that can carry no body has nothing to
        check, whatever coding it names. A body goes back in chunks, each written and flushed the moment it can
        go: putting the pass where the key was changes its length.
        """
        proxy = self.server.proxy
        no_body = self.command == "HEAD" or answer.status in (204, 304) or 100 <= answer.status < 200
        if not no_body and not _a_body_it_can_read(answer):
            self._answer(502, proxy._said("Routemark's proxy received the provider's answer compressed, in a form "
                                          "it cannot check, so nothing of it was passed on."))
            return
        keys = _as_it_may_come_back(key)
        named_by_connection = {token.strip().lower() for value in (answer.headers.get_all("Connection") or [])
                               for token in value.split(",")}
        self.send_response_only(answer.status, _unkeyed(answer.reason, keys, proxy.the_pass))
        for name, value in answer.getheaders():
            lowered = name.lower()
            if lowered in _HOP_BY_HOP or lowered in named_by_connection or (lowered == "content-length"
                                                                            and not no_body):
                continue
            self.send_header(_unkeyed(name, keys, proxy.the_pass), _unkeyed(value, keys, proxy.the_pass))
        if not no_body:
            self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        if no_body:
            return
        body = _UnkeyedBody(keys, proxy.the_pass)
        while True:
            piece = answer.read1(65536)
            if not piece:
                break
            self._chunk(body.piece(piece))
        self._chunk(body.end())
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()

    def _chunk(self, data: bytes) -> None:
        if data:  # an empty chunk would end the answer
            self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
            self.wfile.flush()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _carry


def start(variable: str, upstream: str, header: str, prefix: str = "", *, connect=None) -> Proxy | None:
    """This attempt's proxy, listening; None when `variable` is not set or is empty (the run then goes as today).

    `upstream` is the provider's own https origin, from the harness's adapter alone. `header` is the header
    the key travels in, `prefix` what stands before it there ("Bearer " or nothing). `connect(host, port)` makes
    the connection to the upstream, HTTPS by default; a test hands in a stand-in's. Raises ValueError for an
    upstream that is not an https origin, and OSError when nothing can listen.
    """
    _origin(upstream)
    key = os.environ.get(variable)
    if not key:
        return None
    return Proxy(variable, key, upstream, header, prefix, connect or (lambda host, port: _to_the_upstream(host, port)))
