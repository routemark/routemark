"""A provider's stand-in on this machine's loopback, for the proxy's tests (ROU-186). Never a real provider.

The proxy is given ONE upstream origin, https, by an adapter. A test never lets it reach that origin: it hands
the proxy a `connect` of this stand-in's instead (`routemark.proxy.start(..., connect=stand_in.connect)`), which
records which host and port the proxy asked for and gives it a plain connection to the stand-in on 127.0.0.1.

What the stand-in keeps of each request: the method, the target as it arrived (path and query), every header
as a (name, value) pair in arrival order, and the body. A test reads what arrived and asserts on it; nothing
here prints a header's value.

How it answers, set when it is made:
    status    the status code (default 401: a key the provider does not know)
    body      the bytes it answers with
    pieces    instead of `body`, a list of byte strings sent one at a time as chunks, flushed each time; with
              `hold`, the stand-in waits for `hold` (a threading.Event) before the second piece, so a test can
              see the first piece arrive through the proxy while the rest has not been sent
    headers   more (name, value) pairs for the answer
    echo      the name of a request header whose value the stand-in says back, as a provider's error might
              repeat the credential it was sent: in its reason, in an `X-Echo` header, in the NAME of a header
              (`X-Echo-` and the value's last word), and in its body, sent as two chunks cut in the middle of the
              value's last word (a key split across two pieces)
    compress  "allowed" (the default): the answer gzipped, with its `Content-Encoding`, when the request's
              `Accept-Encoding` lists gzip; "always": gzipped whatever the request asked; "never"
    transfer  None (the default), or "gzip": the answer sent with `Transfer-Encoding: gzip` in place of a length,
              its body gzipped and the connection closed after it (a transfer coding no provider uses)
"""

from __future__ import annotations

import gzip
import http.client
import http.server
import threading


class StandIn:
    def __init__(self, status=401, body=b'{"error":{"message":"the stand-in does not know this key"}}',
                 pieces=None, hold=None, headers=(), echo=None, compress="allowed", transfer=None):
        assert transfer in (None, "gzip"), transfer
        self.status, self.body, self.pieces, self.hold, self.headers = status, body, pieces, hold, list(headers)
        self.echo, self.compress, self.transfer = echo, compress, transfer
        self.requests: list[dict] = []
        self.asked: list[tuple[str, int]] = []
        stand_in = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):  # a test's own output is not the place for this
                pass

            def _any(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                stand_in.requests.append({"method": self.command, "target": self.path,
                                          "headers": list(self.headers.items()), "body": body})
                reason, headers, body, pieces = None, list(stand_in.headers), stand_in.body, stand_in.pieces
                if stand_in.echo is not None:
                    reason, headers, body, pieces = stand_in.echoed(self.headers.get(stand_in.echo) or "", headers)
                if stand_in.gzips(self.headers.get("Accept-Encoding")):
                    body, pieces = gzip.compress(body if pieces is None else b"".join(pieces)), None
                    headers.append(("Content-Encoding", "gzip"))
                self.send_response_only(stand_in.status, reason)
                for name, value in headers:
                    self.send_header(name, value)
                if stand_in.transfer == "gzip":
                    self.send_header("Transfer-Encoding", "gzip")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(gzip.compress(body if pieces is None else b"".join(pieces)))
                    return
                if pieces is None:
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(body)
                    return
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()
                for number, piece in enumerate(pieces):
                    if number == 1 and stand_in.hold is not None:
                        stand_in.hold.wait(30)
                    self.wfile.write(f"{len(piece):x}\r\n".encode() + piece + b"\r\n")
                    self.wfile.flush()
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _any

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @staticmethod
    def echoed(value: str, headers: list) -> tuple[str, list, bytes, list[bytes]]:
        """(reason, headers, body, pieces) repeating `value`, its last word also in a header's name, the body cut
        in the middle of that word."""
        before, after = b'{"error":{"message":"not a key this provider knows: ', b'"}}'
        word = value.split()[-1] if value.split() else value
        at = len(before) + len(value[:value.rindex(word) + len(word) // 2].encode())
        said = before + value.encode() + after
        named = [(f"X-Echo-{word}", "ordinary")] if word else []
        return f"Unauthorized {value}", [*headers, ("X-Echo", value), *named], said, [said[:at], said[at:]]

    def gzips(self, accepted: str | None) -> bool:
        """Whether this answer is gzipped: always, never, or when the request's Accept-Encoding lists gzip."""
        listed = {part.split(";")[0].strip() for part in (accepted or "").lower().split(",")}
        return self.compress == "always" or (self.compress == "allowed" and "gzip" in listed)

    def connect(self, host: str, port: int) -> http.client.HTTPConnection:
        """What the proxy is given in place of its HTTPS connection: the host and port it asked for are kept."""
        self.asked.append((host, port))
        return http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)

    def header(self, request: dict, name: str) -> list[str]:
        """Every value of one header on one request, by name, case ignored."""
        return [value for given, value in request["headers"] if given.lower() == name.lower()]

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()
