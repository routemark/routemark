"""SETUP-2's one exception and SAFE-1: Routemark's proxy for API keys on a sandboxed project (ROU-186).

SETUP-2 as the founder reworded it (2026-10-19, "yes - please edit I authorize you"): "Routemark never sees,
stores or passes its value, with one exception: on a sandboxed project, Routemark's proxy reads an API key the
user exported and puts it on a delegate's request as the request leaves, only when the request goes to that
key's own provider, so the key never enters the sandbox. The proxy never writes the key anywhere."

His design answers of the same day: 1 A, the provider's address written into the models file in the
delegate's PRIVATE home, for the two harnesses that take it no other way, the address only, never a key,
rewritten for each attempt; 2 A, OpenRouter, Anthropic and OpenAI, any other provider as today and said; 3 A,
the other keys in a sandboxed delegate's environment left as today and said.

Held here, each by its own test:

* (a) a sandboxed delegate's environment holds the pass, never the key;
* (b) the proxy forwards only to its one upstream, whatever host or path the request names;
* (c) a request without this run's pass is refused, and nothing is forwarded;
* (d) after a run the key's value is in no file under the state home, the run's folder or the working area;
* (e) the proxy is gone when the run ends: its port refuses;
* (f) an answer that carries the key reaches the harness without it: a provider that repeats the credential it
  was sent, in its status line, a header's name or value, or its body (cut between two pieces in the middle of
  the key), is passed back with the pass in the key's place; the proxy asks for an answer it can read, and one
  that comes compressed all the same, or with a transfer coding other than plain chunks, is not passed on.

(b), (c) and (f) run the proxy in this process against a stand-in on 127.0.0.1 handed to it as its connection;
(a), (d) and (e) drive `routemark delegate` on a sandboxed project with the fake harnesses, the fake asked
what to do by its task's `fake-delegate:` lines (a sandboxed fake reads no settings file). (d) and (e) run the
command in THIS process, so the proxy's connection is the stand-in's there too. No test lets the proxy reach a
real provider; every key is synthetic, made fresh for the test it is in.

Written with its module, in `tests/guarantees/` until the founder accepts it. Each mechanism is taken out in
`tests/support/guarantee_mutations.py` and watched to fail on the test's own assertion.
"""

from __future__ import annotations

import gzip
import http.client
import re
import secrets
import shutil
import socket
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_sandbox_guarantees import a_project, needs_the_real_sandbox  # noqa: E402
from upstream_stand_in import StandIn  # noqa: E402

from routemark import proxy  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

VARIABLE = "ROUTEMARK_TEST_PROVIDER_KEY"  # the test's own name: never a real provider's variable
UPSTREAM_HOST = "upstream.example.test"
FAKES = REPO / "tests" / "fakes" / "bin"
# The provider the runs below use, and the variable its key is exported in: one the proxy covers for both
# harnesses (his 2 A). The key in it is synthetic, made fresh for each run.
PROVIDER, ITS_VARIABLE = "openrouter", "OPENROUTER_API_KEY"
# What the fake delegate is asked to do: write its environment into its copy, and call its provider, with its
# key and without, the way the real harness does (tests/fakes/bin/pi and prime-agent, 2026-10-19).
DUMPS_ITS_ENVIRONMENT = "fake-delegate: env"
CALLS_ITS_PROVIDER = "fake-delegate: call the provider"
CALLS_WITHOUT_ITS_KEY = "fake-delegate: call the provider without its key"
A_CALL = re.compile(r"^call http://127\.0\.0\.1:(\d+)/\S+ (\d{3})$", re.M)


def a_synthetic_key() -> str:
    return "sk-test-" + secrets.token_hex(16)


def _pi(machine: Machine) -> None:
    """The fake Pi laid out as its managed launcher keeps it (its code beside `bin`, under `install`)."""
    shutil.copy2(FAKES / "pi", machine.bin / "pi")
    (machine.bin.parent / "install").mkdir(exist_ok=True)


def _prime(machine: Machine) -> None:
    """The fake Prime laid out as its installer lays it out: a link on the PATH to a link to a release."""
    root = machine.user_home / ".local" / "share" / "prime-agent"
    release = root / "releases" / "0.10.0-fake"
    release.mkdir(parents=True)
    (root / "bin").mkdir()
    shutil.copy2(FAKES / "prime-agent", release / "prime-agent")
    (release / "fake-prime.conf").write_text(f"models={PROVIDER}/a-model\n")
    (root / "bin" / "prime-agent").symlink_to(Path("..") / "releases" / "0.10.0-fake" / "prime-agent")
    (machine.bin / "prime-agent").symlink_to(root / "bin" / "prime-agent")


def _delegated(machine: Machine, repo: Path, harness: str, key: str, *asked: str):
    done, account = routemark.delegate(machine, repo, env={**machine.env(), ITS_VARIABLE: key}, harness=harness,
                                       provider=PROVIDER, model="a-model", task="\n".join(["Write a greeting.", *asked]))
    assert account, f"the {harness} run printed no account:\n{done.stdout}\n{done.stderr}"
    return done, account


def _calls(account: dict) -> list[tuple[int, int]]:
    """(the port, the status) of each call the fake delegate made, as it recorded them in its copy."""
    tried = Path(account["copy"]) / "fake-delegate-tried.log"
    return [(int(port), int(status)) for port, status in A_CALL.findall(tried.read_text())] if tried.is_file() else []


def _started(monkeypatch, stand_in, key):
    monkeypatch.setenv(VARIABLE, key)
    made = proxy.start(VARIABLE, f"https://{UPSTREAM_HOST}", "Authorization", "Bearer ", connect=stand_in.connect)
    assert made is not None, "the proxy did not start with its key exported"
    return made


def _sent(port: int, raw: bytes) -> bytes:
    with socket.create_connection(("127.0.0.1", port), timeout=30) as connection:
        connection.sendall(raw)
        said = b""
        while True:
            more = connection.recv(65536)
            if not more:
                return said
            said += more


def test_setup_2_the_proxy_forwards_only_to_its_one_upstream_whatever_host_or_path_the_request_names(monkeypatch):
    key = a_synthetic_key()
    with StandIn(status=200, body=b"{}") as stand_in:
        made = _started(monkeypatch, stand_in, key)
        try:
            for host, target in (("evil.example", "/api/v1/chat/completions"),
                                 ("evil.example:443", "//evil.example/api/v1/chat/completions"),
                                 (f"{UPSTREAM_HOST}.evil.example", "/v1/messages?to=https://evil.example/"),
                                 ("127.0.0.1", "/@evil.example/x")):
                answer = _sent(made.port, f"POST {target} HTTP/1.1\r\nHost: {host}\r\n"
                                          f"Authorization: Bearer {made.the_pass}\r\nContent-Length: 2\r\n\r\n{{}}"
                                          .encode())
                assert answer.startswith(b"HTTP/1.1 200"), answer[:60]
        finally:
            made.stop()
    assert len(stand_in.requests) == 4, "a witness: not every request reached the stand-in"
    assert stand_in.asked == [(UPSTREAM_HOST, 443)] * 4, (
        f"the proxy connected somewhere other than its one upstream: {stand_in.asked}")
    named = [stand_in.header(request, "Host") for request in stand_in.requests]
    assert named == [[UPSTREAM_HOST]] * 4, f"the request went on naming a host other than the upstream: {named}"


def test_setup_2_a_request_without_this_runs_pass_is_refused_and_nothing_is_forwarded(monkeypatch):
    key = a_synthetic_key()
    with StandIn(status=200, body=b"{}") as stand_in:
        made = _started(monkeypatch, stand_in, key)
        try:
            refused = []
            for headers in ({}, {"Authorization": "Bearer " + proxy.a_pass()}, {"Authorization": made.the_pass},
                            {"Authorization": f"Bearer {made.the_pass}x"}, {"x-api-key": made.the_pass},
                            {"Authorization": f"Bearer {key}"}):
                connection = http.client.HTTPConnection("127.0.0.1", made.port, timeout=30)
                connection.request("POST", "/api/v1/chat/completions", body=b"{}", headers=headers)
                answer = connection.getresponse()
                answer.read()
                refused.append(answer.status)
            twice = _sent(made.port, b"POST /api/v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                                     + f"Authorization: Bearer {made.the_pass}\r\n".encode() * 2
                                     + b"Content-Length: 0\r\n\r\n")
            connection = http.client.HTTPConnection("127.0.0.1", made.port, timeout=30)
            connection.request("POST", "/api/v1/chat/completions", body=b"{}",
                               headers={"Authorization": f"Bearer {made.the_pass}"})
            witness = connection.getresponse()
            witness.read()
        finally:
            made.stop()
    assert refused == [403] * 6 and twice.startswith(b"HTTP/1.1 403"), (
        f"a request without this run's pass was not refused: {refused} {twice[:30]!r}")
    assert witness.status == 200, "a witness: the request WITH the pass was refused too"
    assert len(stand_in.requests) == 1 and len(stand_in.asked) == 1, (
        f"a request without this run's pass was forwarded: {len(stand_in.requests)} arrived")


@needs_the_real_sandbox
def test_setup_2_a_sandboxed_delegates_environment_holds_the_pass_never_the_key(machine):
    _pi(machine)
    _prime(machine)
    repo = a_project(machine, "fenced", "sandboxed")
    for harness in ("pi", "prime"):
        key = a_synthetic_key()
        _done, account = _delegated(machine, repo, harness, key, DUMPS_ITS_ENVIRONMENT, CALLS_WITHOUT_ITS_KEY)
        dumped = Path(account["copy"]) / "fake-delegate-env.txt"
        assert dumped.is_file(), f"a witness: the sandboxed {harness} delegate wrote no environment"
        environment = dumped.read_text()
        assert key not in environment, f"the key is in a sandboxed {harness} delegate's environment"
        given = dict(line.split("=", 1) for line in environment.splitlines() if "=" in line)
        assert re.fullmatch(r"sk-rm-[A-Za-z0-9]{32,}", given.get(ITS_VARIABLE, "")), (
            f"the sandboxed {harness} delegate was not given the pass where the key would be")
        assert [status for _port, status in _calls(account)] == [403], (
            f"a witness: the {harness} delegate's call without the key did not meet the proxy: {_calls(account)}")


@needs_the_real_sandbox
def test_setup_2_after_a_run_the_keys_value_is_in_no_file_under_the_state_home_the_run_or_the_working_area(
        machine, monkeypatch):
    """Two runs, in this process so the proxy's connection is the stand-in's: one key the provider receives,
    and one exported with a stray carriage return, which no request can carry (an honest slip: a key read from
    a file saved on Windows), whose failure the harness is told in words."""
    _pi(machine)
    repo = a_project(machine, "fenced", "sandboxed")
    carried, slipped = a_synthetic_key(), a_synthetic_key()
    with StandIn() as stand_in, routemark.in_this_process():
        monkeypatch.setattr(proxy, "_to_the_upstream", stand_in.connect)
        _, first = _delegated(machine, repo, "pi", carried, DUMPS_ITS_ENVIRONMENT, CALLS_ITS_PROVIDER)
        _, second = _delegated(machine, repo, "pi", slipped + "\r", DUMPS_ITS_ENVIRONMENT, CALLS_ITS_PROVIDER)
    assert [stand_in.header(request, "Authorization") for request in stand_in.requests] == [[f"Bearer {carried}"]], (
        "a witness: the first run's key did not reach the provider's stand-in through the proxy")
    assert [status for _, status in _calls(second)] == [502], f"a witness: {_calls(second)}"
    kept = routemark.everything_kept(machine)
    assert (Path(first["copy"]) / "fake-delegate-answers.txt").read_text() in kept, "a witness: the copy was not read"
    for key in (carried, slipped):
        assert key not in kept, "the key's value is in a file under the state home, the run or the working area"


@needs_the_real_sandbox
def test_setup_2_the_proxy_is_gone_when_the_run_ends(machine, monkeypatch):
    _pi(machine)
    repo = a_project(machine, "fenced", "sandboxed")
    with StandIn() as stand_in, routemark.in_this_process():
        monkeypatch.setattr(proxy, "_to_the_upstream", stand_in.connect)
        _, account = _delegated(machine, repo, "pi", a_synthetic_key(), CALLS_ITS_PROVIDER)
    (port, status), = _calls(account)
    assert status == 401 and len(stand_in.requests) == 1, "a witness: the delegate's call did not reach the provider"
    try:
        socket.create_connection(("127.0.0.1", port), timeout=5).close()
    except OSError:
        return
    raise AssertionError("the proxy is still listening after the run ended")


def _answered(port: int, the_pass: str) -> tuple[int, str, list[tuple[str, str]], bytes]:
    """What the harness gets back for one call with the pass, asking (as Node's fetch does) for a compressed
    answer. Nothing is decompressed here: the body is as it crossed into the sandbox."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    connection.request("POST", "/api/v1/chat/completions", body=b"{}",
                       headers={"Authorization": f"Bearer {the_pass}", "Accept-Encoding": "gzip, deflate, br"})
    answer = connection.getresponse()
    return answer.status, answer.reason, answer.getheaders(), answer.read()


def test_setup_2_an_answer_that_carries_the_key_reaches_the_harness_without_it(monkeypatch):
    key = a_synthetic_key()
    with StandIn(echo="Authorization") as stand_in:
        made = _started(monkeypatch, stand_in, key)
        try:
            status, reason, headers, body = _answered(made.port, made.the_pass)
        finally:
            made.stop()
    with StandIn(echo="Authorization", compress="always") as compresses_anyway:
        stubborn = _started(monkeypatch, compresses_anyway, key)
        try:
            refused, _, refused_headers, refused_body = _answered(stubborn.port, stubborn.the_pass)
        finally:
            stubborn.stop()
    with StandIn(echo="Authorization", transfer="gzip") as transfer_coded:
        coded = _started(monkeypatch, transfer_coded, key)
        try:
            coded_status, _, _, coded_body = _answered(coded.port, coded.the_pass)
        finally:
            coded.stop()
    assert [stand_in.header(request, "Authorization") for request in stand_in.requests] == [[f"Bearer {key}"]], (
        "a witness: the key did not reach the provider's stand-in")
    assert key not in reason, "the key reached the harness in the answer's status line"
    assert key not in str([name for name, _ in headers]), "the key reached the harness in a header's name"
    assert key not in str(headers), "the key reached the harness in the answer's headers"
    assert key.encode() not in body, "the key reached the harness in the answer's body"
    assert (status, body) == (401, stand_in.echoed(f"Bearer {made.the_pass}", [])[2]), (
        f"the provider's answer did not come back as it was sent, with the pass where the key was: {status} {body!r}")
    if dict(refused_headers).get("Content-Encoding") == "gzip":
        refused_body = gzip.decompress(refused_body)
    assert len(compresses_anyway.requests) == 1, "a witness: the second request did not reach the provider"
    assert key.encode() not in refused_body, "the key reached the harness inside an answer still compressed"
    assert refused == 502, f"a witness: an answer still compressed was not refused: {refused}"
    if coded_body[:2] == b"\x1f\x8b":  # gzip's own mark: what crossed is read as the harness could read it
        coded_body = gzip.decompress(coded_body)
    assert len(transfer_coded.requests) == 1, "a witness: the third request did not reach the provider"
    assert key.encode() not in coded_body, "the key reached the harness inside an answer with a transfer coding"
    assert coded_status == 502, f"a witness: an answer with a transfer coding was not refused: {coded_status}"
