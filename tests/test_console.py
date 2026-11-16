"""CON-1: `routemark console`, the local read-only page, and the server under it.

"A local, read-only page for one machine, served by `routemark console` on a
loopback port with a secret in the address and ending with the terminal"
(the founder). The interface is fixed in `docs/console-interface.md`; the
server's module docstring is the authority once built.

Two halves. The server is driven IN-PROCESS for everything about its security
(`console.start()`, a browser that opens nothing, requests made with exactly
the headers a test chooses), and the attention document is built in-process
from records planted for it. What only a real process can show -- that the
documents are exactly what the command line prints, and that it ends when told
-- is driven through `routemark console` itself, by `routemark_driver`.

Bounded waits are 60 seconds (AGENTS.md: under load, 5 is flaky).
"""

from __future__ import annotations

import http.client
import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import time
import unicodedata
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from routemark import asks, cli, closed, console, discover, judge, merge, progress, report, runs, skills, state

from test_delegate import A_REVIEWING_HARNESS, A_REVIEWING_MODEL, go, ready  # noqa: F401  (fixture)
from test_discover import machine  # noqa: F401  (fixture)
from test_merge import SYNTHETIC_KEY  # noqa: F401
from test_project import repo  # noqa: F401  (fixture)

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
       "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
SECURITY = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "X-Frame-Options": "DENY",
}
DOCUMENTS = ("/api/runs", "/api/report", "/api/summary", "/api/disk", "/api/attention")
PAGE = ("/", "/console.css", "/console.js")
INDEX, CSS, JS = "<!doctype html><title>t</title>", "body { color: black; }", "document.title = 'x';"

# Text a record can hold that a page must show as text and a terminal must never obey.
HOSTILE = "<script>alert(1)</script>\n\x1b[31mred end"
VISIBLE = "<script>alert(1)</script>\\n\\x1b[31mred\\u2028end"


# --- helpers -------------------------------------------------------------------


def rid(n: int) -> str:
    """A well-formed run id; ordering between runs is by the id and by each record's own times."""
    return f"20260924T{100000 + n:06d}-{n:06x}"


def plant(run_id: str, account: dict) -> Path:
    """A run record under the pretend home, the home made and marked by Routemark's own code."""
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, **account}))
    return where


def delegated(project="/Users/me/proj", **facts) -> dict:
    return {"project": project, "harness": "opencode", "provider": "kimi-code-plan-global", "model": "k3",
            "started": "2026-09-24T20:00:00+00:00", **facts}


def ended(**facts) -> dict:
    """An attempt that ended having done work: a session, exit 0. A fact given wins over these."""
    return delegated(**{"ended": "2026-09-24T20:30:00+00:00", "exit_code": 0, "session": "ses_1", **facts})


TREE, START = "3f" * 20, "a0" * 20


def judged(tree=TREE, scan=None, **facts) -> dict:
    scan = scan if scan is not None else {"complete": True, "hits": [], "unscanned": []}
    return ended(**{"judgement": {"tree": tree, "start_commit": START, "judged": "2026-09-24T19:20:00+00:00",
                                  "credential_scan": scan}, "start_commit": START, **facts})


def review(verdict, tree=TREE, findings=None):
    return {"verdict": verdict, "tree": tree, "harness": "opencode", "model": "fake-reviewing-model",
            "findings": findings if findings is not None else [], "recorded": "2026-09-24T19:30:00+00:00"}


def ask(serving, address, method="GET", host=..., cookie=None):
    """One request with exactly these headers. `host=None` sends no Host header at all."""
    host = f"127.0.0.1:{serving.port}" if host is ... else host
    connection = http.client.HTTPConnection("127.0.0.1", serving.port, timeout=60)
    try:
        connection.putrequest(method, address, skip_host=True, skip_accept_encoding=True)
        if host is not None:
            connection.putheader("Host", host)
        if cookie is not None:
            connection.putheader("Cookie", cookie)
        connection.endheaders()
        answer = connection.getresponse()
        return answer.status, answer.headers, answer.read()
    finally:
        connection.close()


def one_time_path(serving) -> str:
    return urlsplit(serving.one_time).path


def let_in(serving) -> str:
    """Spend the one-time address as a browser would. The cookie it set, as a browser sends it back."""
    status, headers, _ = ask(serving, one_time_path(serving))
    assert status == 303
    return headers["Set-Cookie"].split(";", 1)[0]


def every_string(value):
    """Every string in a parsed JSON document, keys included."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, inner in value.items():
            yield from every_string(key)
            yield from every_string(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from every_string(inner)


def control_characters(text: str) -> list[str]:
    return [char for char in text if unicodedata.category(char) in ("Cc", "Zl", "Zp")]


def snapshot(root: Path) -> dict:
    """Every path under `root` with its type, size and modification time. A link is not followed."""
    if not root.exists():
        return {"there": False}
    seen = {}
    for folder, directories, files in os.walk(root):
        for name in directories + files:
            path = Path(folder) / name
            facts = path.lstat()
            kind = "link" if path.is_symlink() else "dir" if path.is_dir() else "file"
            seen[str(path.relative_to(root))] = (kind, facts.st_size, facts.st_mtime_ns)
    return seen


def a_port_answers(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            return True
    except OSError:
        return False


@pytest.fixture
def page(tmp_path, monkeypatch):
    """The page's three files, in a folder of the test's own: what Track B's page is doesn't matter here."""
    where = tmp_path / "the-page"
    where.mkdir()
    for name, text in (("index.html", INDEX), ("console.css", CSS), ("console.js", JS)):
        (where / name).write_text(text)
    monkeypatch.setattr(console, "PAGE", where)
    return where


@pytest.fixture
def serving(machine, page):
    with console.start() as running:
        yield running


# --- the server: where it listens, and who it answers ----------------------------


def test_it_listens_on_the_loopback_address_only(serving):
    assert serving.bound[0] == "127.0.0.1"
    assert serving.address == f"http://127.0.0.1:{serving.port}/"
    assert serving.one_time.startswith(f"http://127.0.0.1:{serving.port}/open/")


def test_without_the_secret_every_address_is_refused(serving):
    for address in PAGE + DOCUMENTS + ("/nothing-here",):
        status, _, body = ask(serving, address)
        assert status == 403, address
        assert b"records" not in body and b"{" not in body, "a refusal carried a document"
    cookie = let_in(serving)
    name, _, secret = cookie.partition("=")
    for wrong in (f"{name}=not-the-secret", f"{name}=", f"routemark_console_1={secret}",
                  f"{name}={secret[:-1]}"):
        assert ask(serving, "/api/runs", cookie=wrong)[0] == 403, wrong


def test_the_one_time_address_works_once_and_the_cookie_it_sets_works(serving):
    status, headers, _ = ask(serving, one_time_path(serving))
    assert status == 303
    assert headers["Location"] == "/"
    set_cookie = headers["Set-Cookie"]
    name_and_value, *attributes = [part.strip() for part in set_cookie.split(";")]
    name, _, secret = name_and_value.partition("=")
    assert name == f"routemark_console_{serving.port}"
    assert len(secret) >= 40, "the session secret is not token_urlsafe(32)"
    assert secret not in serving.one_time, "the session secret is the one-time token"
    assert sorted(attributes) == sorted(["HttpOnly", "SameSite=Strict", "Path=/"])

    for address in PAGE + DOCUMENTS:
        assert ask(serving, address, cookie=name_and_value)[0] == 200, address

    again, _, body = ask(serving, one_time_path(serving))
    assert again == 403, "the one-time address worked twice"
    assert b"Set-Cookie" not in body
    assert ask(serving, "/api/runs", cookie=name_and_value)[0] == 200, "the first cookie stopped working"


def test_a_wrong_token_is_refused_and_does_not_spend_the_right_one(serving):
    assert ask(serving, "/open/not-the-token")[0] == 403
    assert ask(serving, "/open/")[0] == 403
    assert ask(serving, one_time_path(serving) + "x")[0] == 403
    assert ask(serving, one_time_path(serving))[0] == 303


def test_a_wrong_host_is_refused(serving):
    other = serving.port + 1 if serving.port < 65535 else serving.port - 1
    wrong = [f"localhost:{serving.port}", f"127.0.0.1:{other}", "evil.example", "127.0.0.1",
             f"[::1]:{serving.port}", f"127.0.0.1:{serving.port}.evil.example", None]
    for host in wrong:
        status, _, _ = ask(serving, one_time_path(serving), host=host)
        assert status == 403, f"the one-time address answered for Host {host!r}"
    # None of those spent it.
    cookie = let_in(serving)
    for host in wrong:
        for address in PAGE + DOCUMENTS:
            assert ask(serving, address, host=host, cookie=cookie)[0] == 403, (host, address)
    assert ask(serving, "/api/runs", cookie=cookie)[0] == 200


def test_two_host_headers_are_refused(serving):
    cookie = let_in(serving)
    connection = http.client.HTTPConnection("127.0.0.1", serving.port, timeout=60)
    try:
        connection.putrequest("GET", "/api/runs", skip_host=True, skip_accept_encoding=True)
        connection.putheader("Host", f"127.0.0.1:{serving.port}")
        connection.putheader("Host", "evil.example")
        connection.putheader("Cookie", cookie)
        connection.endheaders()
        assert connection.getresponse().status == 403
    finally:
        connection.close()


def test_only_get_is_answered(serving):
    cookie = let_in(serving)
    for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD", "TRACE", "BREW"):
        for address in ("/", "/api/runs", one_time_path(serving)):
            status, headers, body = ask(serving, address, method=method, cookie=cookie)
            assert status == 405, (method, address)
            assert headers["Allow"] == "GET"
            if method == "HEAD":
                assert body == b""


def test_every_response_carries_the_security_headers_refusals_included(serving):
    answers = [ask(serving, "/api/runs"),                      # 403, no cookie
               ask(serving, "/api/runs", host="evil.example"),  # 403, wrong host
               ask(serving, "/api/runs", method="POST"),        # 405
               ask(serving, "/open/wrong")]                     # 403
    status, headers, body = ask(serving, one_time_path(serving))
    answers.append((status, headers, body))                    # 303
    cookie = headers["Set-Cookie"].split(";", 1)[0]
    answers += [ask(serving, address, cookie=cookie) for address in PAGE + DOCUMENTS]
    answers.append(ask(serving, "/nothing-here", cookie=cookie))  # 404
    assert {status for status, _, _ in answers} >= {200, 303, 403, 404, 405}
    for status, headers, _ in answers:
        for name, value in SECURITY.items():
            assert headers.get_all(name) == [value], (status, name, headers.get_all(name))


@pytest.mark.parametrize("sent", [
    b"GET /api/runs HTTP/9.9\r\nHost: 127.0.0.1:%d\r\n\r\n",          # a version it does not speak
    b"GET /api/runs HTTP/1.x\r\nHost: 127.0.0.1:%d\r\n\r\n",          # a version that is not one
    b"GET /api/runs HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
    + b"".join(b"X-%d: y\r\n" % n for n in range(120)) + b"\r\n",     # more headers than it reads
])
def test_a_malformed_request_still_carries_the_security_headers(serving, sent):
    with socket.create_connection(("127.0.0.1", serving.port), timeout=60) as raw:
        raw.sendall(sent.replace(b"%d", str(serving.port).encode(), 1))
        said = b""
        while chunk := raw.recv(65536):
            said += chunk
    head = said.split(b"\r\n\r\n", 1)[0].decode("latin-1")
    assert head.startswith("HTTP/"), f"answered with no status line and no headers: {head[:80]!r}"
    assert head.split()[1] in ("400", "431", "505")
    for name, value in SECURITY.items():
        assert f"{name}: {value}" in head
    assert "BaseHTTP" not in head and "Python/" not in head, "the answer names the server's software"


def test_each_address_has_its_content_type(serving):
    cookie = let_in(serving)
    kinds = {"/": "text/html; charset=utf-8", "/console.css": "text/css; charset=utf-8",
             "/console.js": "text/javascript; charset=utf-8"}
    kinds.update({address: "application/json; charset=utf-8" for address in DOCUMENTS})
    for address, kind in kinds.items():
        status, headers, _ = ask(serving, address, cookie=cookie)
        assert status == 200 and headers["Content-Type"] == kind, address
    status, headers, _ = ask(serving, "/api/runs")
    assert headers["Content-Type"] == "text/plain; charset=utf-8", "a refusal is plain text"


def test_the_page_is_read_once_at_start_and_served_from_memory(serving, page):
    cookie = let_in(serving)
    for name in ("index.html", "console.css", "console.js"):
        (page / name).write_text("changed on disk after the console started")
    assert ask(serving, "/", cookie=cookie)[2] == INDEX.encode()
    assert ask(serving, "/console.css", cookie=cookie)[2] == CSS.encode()
    assert ask(serving, "/console.js", cookie=cookie)[2] == JS.encode()
    assert ask(serving, "/index.html", cookie=cookie)[0] == 404, "only the three addresses serve the page"
    assert ask(serving, "/../console.js", cookie=cookie)[0] == 404


def test_with_no_page_built_a_placeholder_is_served_and_so_is_the_data(machine, tmp_path, monkeypatch):
    monkeypatch.setattr(console, "PAGE", tmp_path / "no-page-here")
    with console.start() as serving:
        cookie = let_in(serving)
        status, headers, body = ask(serving, "/", cookie=cookie)
        assert status == 200 and headers["Content-Type"] == "text/html; charset=utf-8"
        assert b"not built" in body.lower() or b"no page" in body.lower()
        assert b"<script" not in body.lower(), "the placeholder runs nothing"
        assert ask(serving, "/console.js", cookie=cookie)[0] == 404
        assert ask(serving, "/api/runs", cookie=cookie)[0] == 200


def test_nothing_is_said_per_request(serving, capsys):
    capsys.readouterr()
    cookie = let_in(serving)
    for address in PAGE + DOCUMENTS + ("/nothing-here",):
        ask(serving, address, cookie=cookie)
        ask(serving, address)
    ask(serving, "/api/runs", method="POST")
    said = capsys.readouterr()
    assert said.out == "" and said.err == "", "a request was logged: the one-time path would be too"


def test_a_document_that_cannot_be_built_is_a_plain_refusal_that_names_nothing(serving, monkeypatch):
    planted = "sk-" + "a1B2c3D4e5F6g7H8" * 2

    def breaks():
        raise ValueError(f"a record said {planted}")

    monkeypatch.setitem(console.DOCUMENTS, "/api/runs", breaks)
    cookie = let_in(serving)
    status, headers, body = ask(serving, "/api/runs", cookie=cookie)
    assert status == 500
    assert headers["Content-Type"] == "text/plain; charset=utf-8"
    assert planted.encode() not in body and b"a record said" not in body
    assert ask(serving, "/api/report", cookie=cookie)[0] == 200, "one document failing took down another"


# --- nothing is written, and a missing home is not made -------------------------


def test_nothing_is_written_under_the_home_while_the_console_runs(machine, page):
    everything = a_machine_with_everything(machine)
    live = everything["asking_live"]
    folder = asks.made_for(live, json.loads((state.open_home() / "runs" / live / "run.json").read_text()))
    assert (folder / "1" / "question.txt").is_file()
    home = state.home()
    # The one file a read may write is Routemark's own index of closed tasks, where it is missing or
    # behind (the founder's 2 A of 2026-10-14): rebuilt here by one read, so that what follows shows the
    # console writing nothing at all once the index stands.
    runs.document()
    assert (home / closed.FILE).is_file()
    before = snapshot(home)
    with console.start() as serving:
        for address in PAGE + DOCUMENTS:
            ask(serving, address)
        cookie = let_in(serving)
        for address in PAGE + DOCUMENTS + ("/nothing-here", one_time_path(serving)):
            assert ask(serving, address, cookie=cookie)[0] in (200, 403, 404)
        for method in ("POST", "PUT", "DELETE"):
            ask(serving, "/api/runs", method=method, cookie=cookie)
    assert snapshot(home) == before, "something was written under the state home while the console ran"


def test_a_missing_home_stays_missing_and_every_document_is_empty(machine, page):
    home = state.home()
    assert not home.exists()
    with console.start() as serving:
        cookie = let_in(serving)
        documents = {address: json.loads(ask(serving, address, cookie=cookie)[2]) for address in DOCUMENTS}
    assert not home.exists(), "the console made the state home"
    assert documents["/api/runs"] == {"runs": [], "unreadable": [], "live_together": [],
                                      "waiting_for_a_decision": []}
    assert documents["/api/disk"] == []
    assert documents["/api/report"]["delegated"]["chains_total"] == 0
    assert documents["/api/summary"]["tasks"] == [] and documents["/api/summary"]["projects"] == []
    attention = documents["/api/attention"]
    for part in ("asking", "credential_findings", "review", "branch_moved", "finished",
                 "failures_by_project", "used", "could_not_say"):
        assert attention[part] == [], part
    assert attention["skills"] is None and attention["finished_more"] == 0
    assert not home.exists()


# --- one door out: text, never a control character --------------------------------


def test_hostile_text_in_a_record_comes_out_of_every_document_as_text(machine, page):
    project = "/p/" + HOSTILE
    scope = {"scope": [HOSTILE]}
    plant(rid(1), delegated(project=project, controller=HOSTILE, model=HOSTILE, contract=scope))
    plant(rid(2), delegated(project=project, controller="claude-code", contract=scope))
    plant(rid(3), ended(project=project, model=HOSTILE, task={"kind": HOSTILE},
                        questions=[{"number": 1, "at": "2026-09-24T20:10:00+00:00", "question": HOSTILE}]))
    plant(rid(4), delegated(project=project, model=HOSTILE, ended="2026-09-24T20:30:00+00:00", exit_code=1,
                            session="ses_4", attribution="delegate",
                            attributed={"by": HOSTILE, "why": HOSTILE, "at": "2026-09-24T20:40:00+00:00"}))
    with console.start() as serving:
        cookie = let_in(serving)
        bodies = {address: ask(serving, address, cookie=cookie) for address in DOCUMENTS}
    for address, (status, _, body) in bodies.items():
        assert status == 200, address
        document = json.loads(body)
        strings = list(every_string(document))
        raw = [text for text in strings if control_characters(text)]
        assert raw == [], f"{address} carried a control character: {raw[:3]!r}"
        assert any(VISIBLE in text for text in strings), \
            f"{address} did not carry the record's text, as text: nothing of it was looked at"
        assert HOSTILE.encode() not in body


# --- /api/attention: each list, from records built for it ---------------------------


def git(repo_dir: Path, *args: str) -> str:
    settings = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(repo_dir.parent),
                "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    return subprocess.run(["git", *args], cwd=repo_dir, env=settings, check=True, capture_output=True,
                          text=True).stdout.strip()


COST = {"controller": {"input": 987654321}, "estimate_tokens": 13579, "notes": ["COST-SENTINEL"]}
READABLE = ["/READABLE-SENTINEL"]


def a_machine_with_everything(machine, repo_dir: Path | None = None) -> dict:
    """Records that put something in every list of the attention document. Their ids, by what they are."""
    home = state.open_home()
    (home / "work").mkdir(exist_ok=True)
    ids = {}

    ids["asking_live"] = rid(10)
    live = delegated(started="2026-09-24T20:15:00+00:00", cost=COST, readable=READABLE)
    plant(ids["asking_live"], live)
    folder = asks.made_for(ids["asking_live"], {"run": ids["asking_live"], **live})
    (folder / "1").mkdir()
    (folder / "1" / "question.txt").write_text("Should the helper live in utils.py or in its own module?\n")
    (folder / "2").mkdir()
    (folder / "2" / "question.txt").write_text("And the tests?\n")
    (folder / "2" / "answer.txt").write_text("Beside it.\n")

    ids["asking_ended"] = rid(11)
    plant(ids["asking_ended"], ended(questions=[
        {"number": 1, "at": "2026-09-24T20:10:00+00:00", "question": "Which branch?"},
        {"number": 2, "at": "2026-09-24T20:11:00+00:00", "question": "Answered one",
         "answered_at": "2026-09-24T20:12:00+00:00", "answer": "yes"}]))

    ids["credential"] = rid(12)
    plant(ids["credential"], judged(scan={"complete": True, "hits": [
        {"kind": "an assignment of a secret", "path": "config/settings.py", "line": 12}], "unscanned": []},
        review=review("pass"), cost=COST))

    ids["unreadable_scan"] = rid(13)
    plant(ids["unreadable_scan"], judged(scan={"complete": "yes"}, review=review("pass")))

    ids["no_review"] = rid(14)
    plant(ids["no_review"], judged(readable=READABLE))

    ids["review_on_another_tree"] = rid(15)
    plant(ids["review_on_another_tree"], judged(review=review("pass", tree="9a" * 20)))

    ids["failed_review"] = rid(16)
    plant(ids["failed_review"], judged(review=review("fail")))

    if repo_dir is not None:
        start = git(repo_dir, "rev-parse", "HEAD")
        branch = git(repo_dir, "symbolic-ref", "HEAD")
        ids["branch"] = branch
        ids["start"] = start
        base = dict(project=str(repo_dir), target_branch=branch, start_commit=start)
        ids["moved"] = rid(17)
        moved = judged(review=review("pass-with-findings"), **base)
        moved["judgement"]["start_commit"] = start
        plant(ids["moved"], moved)
        ids["not_moved"] = rid(18)
        still = judged(review=review("pass"), **base)
        still["judgement"]["start_commit"] = start
        plant(ids["not_moved"], still)
        (repo_dir / "later.txt").write_text("landed meanwhile\n")
        git(repo_dir, "add", "-A")
        git(repo_dir, "commit", "-q", "-m", "landed meanwhile")
        ids["now_at"] = git(repo_dir, "rev-parse", "HEAD")
        # `not_moved` started where the branch is now.
        still["judgement"]["start_commit"] = ids["now_at"]
        still["start_commit"] = ids["now_at"]
        plant(ids["not_moved"], still)

    ids["gone_project"] = rid(19)
    plant(ids["gone_project"], judged(review=review("pass"), project="/nowhere/at/all",
                                      target_branch="refs/heads/main"))

    ids["merged"] = rid(20)
    plant(ids["merged"], ended(controller="claude-code", merge={"at": "2026-09-24T16:40:00+00:00",
                                                                "commit": "c" * 40}, cost=COST))
    ids["abandoned"] = rid(21)
    plant(ids["abandoned"], ended(abandoned={"at": "2026-09-24T16:50:00+00:00"}))
    ids["stopped"] = rid(22)
    plant(ids["stopped"], ended(interrupted={"at": "2026-09-24T17:00:00+00:00", "by": "the user"},
                                stopped={"at": "2026-09-24T17:00:01+00:00", "by": "sam"}))
    ids["stopped_no_work"] = rid(23)
    plant(ids["stopped_no_work"], delegated(ended="2026-09-24T17:10:00+00:00", exit_code=-15,
                                            interrupted={"at": "2026-09-24T17:10:00+00:00", "by": "the user"}))
    ids["failed_attributed"] = rid(24)
    plant(ids["failed_attributed"], delegated(ended="2026-09-24T15:30:00+00:00", exit_code=1, session="ses_24",
                                              attribution="delegate",
                                              attributed={"by": "the Controller", "why": "it reached outside its copy",
                                                          "at": "2026-09-24T15:40:00+00:00"}))
    ids["failed_unattributed"] = rid(25)
    plant(ids["failed_unattributed"], delegated(ended="2026-09-24T15:00:00+00:00", exit_code=1))
    ids["ended_did_work"] = rid(26)
    plant(ids["ended_did_work"], ended(ended="2026-09-24T14:00:00+00:00"))
    ids["carried_on"] = rid(27)
    plant(ids["carried_on"], ended(ended="2026-09-24T13:00:00+00:00", review=review("fail"),
                                   judgement={"tree": TREE, "start_commit": START, "judged": "x",
                                              "credential_scan": {"complete": True, "hits": [], "unscanned": []}}))
    ids["carrying_on"] = rid(28)
    plant(ids["carrying_on"], delegated(after=ids["carried_on"], started="2026-09-24T13:10:00+00:00"))
    ids["other_project"] = rid(29)
    plant(ids["other_project"], ended(project="/Users/me/other"))
    ids["direct"] = rid(30)
    plant(ids["direct"], {"project": "/Users/me/proj", "started": "2026-09-24T12:00:00+00:00",
                          "ended": "2026-09-24T12:30:00+00:00",
                          "direct": {"controller": "claude-code", "began": "2026-09-24T12:00:00+00:00"}})

    discover.remember("opencode", "kimi-code-plan-global", "k3")
    return ids


def by_run(entries: list[dict]) -> dict:
    return {entry["run"]: entry for entry in entries}


def test_asking_holds_every_unanswered_question_live_and_ended(machine):
    ids = a_machine_with_everything(machine)
    told = console.attention()
    asking = told["asking"]
    live = [entry for entry in asking if entry["run"] == ids["asking_live"]]
    assert [entry["number"] for entry in live] == [1], "an answered question is waiting on nobody"
    (question,) = live
    assert question["question"] == "Should the helper live in utils.py or in its own module?"
    assert question["run_ended"] is False and question["cut"] is False
    assert question["project"] == "/Users/me/proj" and question["harness"] == "opencode"
    assert question["at"]
    assert question["command"] == (f"routemark answer --run {ids['asking_live']} --question 1 "
                                   '--answer "$ANSWER_FILE"')

    (after_it_ended,) = [entry for entry in asking if entry["run"] == ids["asking_ended"]]
    assert after_it_ended["number"] == 1 and after_it_ended["run_ended"] is True
    assert after_it_ended["question"] == "Which branch?"
    assert after_it_ended["command"] == (f"routemark delegate --project /Users/me/proj --after "
                                         f"{ids['asking_ended']} --instruction \"$ANSWER_FILE\"")
    assert {entry["run"] for entry in asking} == {ids["asking_live"], ids["asking_ended"]}


def test_a_question_on_a_merged_or_abandoned_run_is_not_asking(machine):
    plant(rid(1), ended(questions=[{"number": 1, "at": "t", "question": "q"}], merge={"at": "t"}))
    plant(rid(2), ended(questions=[{"number": 1, "at": "t", "question": "q"}], abandoned={"at": "t"}))
    assert console.attention()["asking"] == []


ONE_HIT = {"complete": True, "hits": [{"kind": "an assignment of a secret", "path": "config/settings.py",
                                        "line": 12}], "unscanned": []}
TWO_HITS = {"complete": True, "hits": [{"kind": "a private key block", "path": "deploy/key.pem", "line": 1},
                                       {"kind": "an assignment of a secret", "path": "config/settings.py",
                                        "line": 12}], "unscanned": []}
CLEAN = {"complete": True, "hits": [], "unscanned": []}
COMBINED = "e3" * 20
IN_PERSON, THE_CONTROLLERS = "you, in person", "the Controller's"


def on_the_repository(repo_dir: Path, scan=ONE_HIT, given_review=None, **facts) -> dict:
    """A judged run on this real repository, started where its branch is now, whose review passed."""
    start = git(repo_dir, "rev-parse", "HEAD")
    account = judged(scan=scan, review=given_review if given_review is not None else review("pass"),
                     project=str(repo_dir), target_branch=git(repo_dir, "symbolic-ref", "HEAD"),
                     start_commit=start, **facts)
    account["judgement"]["start_commit"] = start
    return account


def land_something(repo_dir: Path) -> str:
    """Something lands on the branch meanwhile. Where the branch is now."""
    (repo_dir / "later.txt").write_text("landed meanwhile\n")
    git(repo_dir, "add", "-A")
    git(repo_dir, "commit", "-q", "-m", "landed meanwhile")
    return git(repo_dir, "rev-parse", "HEAD")


def caught_up(onto: str, scan: dict) -> dict:
    """What `merge._catch_up` keeps on a judgement after a merge found the branch moved."""
    return {"onto": onto, "tree": COMBINED, "caught_up": "2026-09-24T19:40:00+00:00", "export": "/nowhere",
            "credential_scan": scan, "checks": [], "hidden_checks": []}


def test_credential_findings_on_a_branch_that_has_not_moved_are_the_judged_trees(machine, repo):
    plant(rid(1), on_the_repository(repo))
    plant(rid(2), judged(scan={"complete": "yes"}, review=review("pass")))
    found = by_run(console.attention()["credential_findings"])
    assert set(found) == {rid(1), rid(2)}
    assert found[rid(1)] == {
        "run": rid(1), "project": str(repo), "judged": "2026-09-24T19:20:00+00:00", "tree": TREE,
        "on": "judged", "onto": None, "branch_moved": False,
        "findings": [{"number": 1, "said": "1. an assignment of a secret at config/settings.py line 12"}],
        "command": (f'routemark merge --run {rid(1)} --clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
                    f'--cleared-by "$YOUR_NAME" --tree {TREE}'),
        "whose": IN_PERSON, "abandon_command": f"routemark abandon --run {rid(1)}"}
    unreadable = found[rid(2)]
    assert unreadable["findings"] is None
    assert unreadable["command"] == f"routemark judge --run {rid(2)}"
    assert unreadable["whose"] == THE_CONTROLLERS


TWO_REVIEW_FINDINGS = [{"text": "no test for the empty case", "blocking": False},
                       {"text": "the error message is misleading", "blocking": False}]


def test_the_clearing_command_accepts_every_finding_of_a_pass_with_findings_review(machine, repo):
    """F40: `routemark merge` refuses a clearing command that leaves the review's findings unaccepted."""
    account = on_the_repository(repo, given_review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS))
    plant(rid(1), account)
    found = by_run(console.attention()["credential_findings"])
    command = found[rid(1)]["command"]
    assert '--accept 1:"$WHY_1"' in command
    assert '--accept 2:"$WHY_2"' in command


def test_a_pass_review_with_no_findings_adds_no_accept_to_the_clearing_command(machine, repo):
    plant(rid(1), on_the_repository(repo))
    found = by_run(console.attention()["credential_findings"])
    assert "--accept" not in found[rid(1)]["command"]


def test_the_printed_clearing_command_is_exactly_what_a_real_merge_accepts(ready, monkeypatch):
    """F40's strongest check: the words the console hands the user are not refused by `routemark merge`.

    A real delegation, judged with a credential in it and reviewed
    pass-with-findings, the way `test_merge.py` builds one. AUTO-4 (a person
    at a terminal) is not what F40 is about, so it is met the way `cli.py`
    reads it, by making `_at_a_terminal()` true for this call.
    """
    machine, repo = ready
    account, _ = go(ready)
    copy = Path(account["copy"])
    (copy / "leak.env").write_text(f"API_KEY={SYNTHETIC_KEY}\n")
    found = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], "pass-with-findings", "controller: a-reviewer",
                         [{"text": "the error message could be clearer", "blocking": False}],
                         tree=found["tree"], say=lambda _: None,
                         harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)

    told = console.attention()
    entry = by_run(told["credential_findings"])[account["run"]]
    command = (entry["command"]
              .replace("$WHY_1", "a test fixture finding, not a real defect")
              .replace("$WHY_NOT_A_CREDENTIAL_1", "our own fixture; $HOME is not read")
              .replace("$WHY_NOT_A_CREDENTIAL_2", "the same fixture")
              .replace("$YOUR_NAME", "Test Runner"))
    words = shlex.split(command)
    assert words[0] == "routemark"

    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    assert cli.main(words[1:]) == 0
    assert "merge" in json.loads((state.open_home() / "runs" / account["run"] / "run.json").read_text())


def test_after_the_branch_moved_a_catch_up_onto_where_it_is_now_gives_the_findings_and_the_tree(machine, repo):
    """The merge numbers the findings afresh on the combined tree and asks for `--tree` of THAT tree (A9)."""
    brought, cleaned, only_combined = (on_the_repository(repo), on_the_repository(repo),
                                       on_the_repository(repo, scan=CLEAN))
    now_at = land_something(repo)
    brought["judgement"]["caught_up"] = caught_up(now_at, TWO_HITS)
    cleaned["judgement"]["caught_up"] = caught_up(now_at, CLEAN)
    only_combined["judgement"]["caught_up"] = caught_up(now_at, ONE_HIT)
    plant(rid(1), brought)
    plant(rid(2), cleaned)
    plant(rid(3), only_combined)
    told = console.attention()
    found = by_run(told["credential_findings"])
    assert set(found) == {rid(1), rid(3)}, "what would merge, the combined tree, is what has findings or not"
    assert found[rid(1)] == {
        "run": rid(1), "project": str(repo), "judged": "2026-09-24T19:20:00+00:00", "tree": COMBINED,
        "on": "combined", "onto": now_at, "branch_moved": True,
        "findings": [{"number": 1, "said": "1. a private key block at deploy/key.pem line 1"},
                     {"number": 2, "said": "2. an assignment of a secret at config/settings.py line 12"}],
        "command": (f'routemark merge --run {rid(1)} --clear-credential 1:"$WHY_NOT_A_CREDENTIAL_1" '
                    '--clear-credential 2:"$WHY_NOT_A_CREDENTIAL_2" --cleared-by "$YOUR_NAME" '
                    f"--tree {COMBINED}"),
        "whose": IN_PERSON, "abandon_command": f"routemark abandon --run {rid(1)}"}
    assert found[rid(3)]["on"] == "combined" and found[rid(3)]["command"].endswith(f"--tree {COMBINED}")
    assert told["could_not_say"] == []


def test_after_the_branch_moved_with_no_catch_up_onto_it_the_merge_is_the_controllers(machine, repo):
    """The judged tree's findings are a fact; the command that clears them would be refused (A9)."""
    never, earlier = on_the_repository(repo), on_the_repository(repo)
    now_at = land_something(repo)
    earlier["judgement"]["caught_up"] = caught_up("b1" * 20, TWO_HITS)  # onto a tip that is not the tip now
    plant(rid(1), never)
    plant(rid(2), earlier)
    plant(rid(3), judged(scan=ONE_HIT, review=review("pass"), project="/nowhere/at/all",
                         target_branch="refs/heads/main"))
    told = console.attention()
    found = by_run(told["credential_findings"])
    assert set(found) == {rid(1), rid(2), rid(3)}
    judged_findings = [{"number": 1, "said": "1. an assignment of a secret at config/settings.py line 12"}]
    for run_id in (rid(1), rid(2)):
        assert found[run_id] == {
            "run": run_id, "project": str(repo), "judged": "2026-09-24T19:20:00+00:00", "tree": TREE,
            "on": "judged", "onto": None, "branch_moved": True, "findings": judged_findings,
            "command": f"routemark merge --run {run_id}", "whose": THE_CONTROLLERS,
            "abandon_command": f"routemark abandon --run {run_id}"}, run_id
    assert now_at not in json.dumps(found[rid(2)]), "a catch-up onto another tip is not this one"
    cannot_tell = found[rid(3)]
    assert cannot_tell["branch_moved"] is None, "a tip that cannot be read is not a branch that has not moved"
    assert (cannot_tell["on"], cannot_tell["findings"]) == ("judged", judged_findings)
    assert cannot_tell["command"] == f"routemark merge --run {rid(3)}"
    assert cannot_tell["whose"] == THE_CONTROLLERS
    assert len([line for line in told["could_not_say"] if rid(3) in line]) == 1, told["could_not_say"]


def test_where_a_branch_is_now_is_read_once_for_every_list_that_needs_it(machine, repo, monkeypatch):
    plant(rid(1), on_the_repository(repo))  # review passed and credential findings: both lists need it
    land_something(repo)
    asked = []
    reads = merge._where_the_branch_is

    def counted(root, branch):
        asked.append(branch)
        return reads(root, branch)

    monkeypatch.setattr(merge, "_where_the_branch_is", counted)
    told = console.attention()
    assert [entry["run"] for entry in told["branch_moved"]] == [rid(1)]
    assert [entry["run"] for entry in told["credential_findings"]] == [rid(1)]
    assert len(asked) == 1, "where the branch is was read more than once for one run"


def test_review_lists_a_judged_run_with_no_review_of_its_tree_or_a_failed_one(machine):
    ids = a_machine_with_everything(machine)
    found = by_run(console.attention()["review"])
    assert found[ids["no_review"]]["fact"] == "no review" and found[ids["no_review"]]["recorded"] is None
    assert found[ids["review_on_another_tree"]]["fact"] == "no review"
    assert found[ids["failed_review"]]["fact"] == "fail"
    assert found[ids["failed_review"]]["recorded"] == "2026-09-24T19:30:00+00:00"
    for run_id in (ids["merged"], ids["abandoned"], ids["carried_on"], ids["asking_live"], ids["direct"]):
        assert run_id not in found
    # Every other run that is over and open is listed with what it waits on (the founder, 2026-10-04).
    for run_id in (ids["credential"], ids["unreadable_scan"]):
        assert found[run_id]["fact"] == "pass" and found[run_id]["controller_command"] == f"routemark merge --run {run_id}"
    assert found[ids["ended_did_work"]]["fact"] == "not judged"
    assert found[ids["failed_unattributed"]]["fact"] == "no work"
    entry = found[ids["no_review"]]
    assert entry["tree"] == TREE
    assert entry["controller_command"] == (
        f'routemark verdict --run {ids["no_review"]} "$VERDICT" --harness "$REVIEWER_HARNESS" '
        f'--model "$REVIEWER_MODEL" --tree {TREE}')
    assert entry["waiver_command"] == (f"routemark merge --run {ids['no_review']} --waive-review "
                                       '--waived-by "$YOUR_NAME" --reason "$WHY"')


def test_branch_moved_reads_the_real_repository(machine, repo):
    ids = a_machine_with_everything(machine, repo)
    told = console.attention()
    found = by_run(told["branch_moved"])
    assert set(found) == {ids["moved"]}, "only a passed run whose branch has moved since it started"
    entry = found[ids["moved"]]
    assert entry == {"run": ids["moved"], "project": str(repo), "branch": ids["branch"],
                     "started_from": ids["start"], "now_at": ids["now_at"], "verdict": "pass-with-findings",
                     "command": f"routemark merge --run {ids['moved']}", "whose": THE_CONTROLLERS}
    gone = [line for line in told["could_not_say"] if ids["gone_project"] in line]
    assert len(gone) == 1, told["could_not_say"]


def test_a_passed_run_whose_branch_moved_with_findings_accepts_them_in_the_merge_command(machine, repo):
    """F40: the bare `routemark merge` the console offers for a moved branch has the same gap."""
    start = git(repo, "rev-parse", "HEAD")
    account = judged(review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS[:1]),
                     project=str(repo), target_branch=git(repo, "symbolic-ref", "HEAD"), start_commit=start)
    account["judgement"]["start_commit"] = start
    plant(rid(1), account)
    land_something(repo)
    found = by_run(console.attention()["branch_moved"])
    assert found[rid(1)]["command"] == f'routemark merge --run {rid(1)} --accept 1:"$WHY_1"'


def test_a_moved_branchs_credential_findings_merge_command_accepts_the_reviews_findings(machine, repo):
    """Review of F40: the Controller's plain merge printed for a moved branch with a credential finding
    had the same gap, so it stopped at MERGE-2 instead of printing the combined tree's clearing."""
    account = on_the_repository(repo, given_review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS[:1]))
    plant(rid(1), account)
    land_something(repo)
    found = by_run(console.attention()["credential_findings"])
    assert found[rid(1)]["whose"] == console.THE_CONTROLLERS
    assert found[rid(1)]["command"] == f'routemark merge --run {rid(1)} --accept 1:"$WHY_1"'


def test_a_combined_tree_whose_scan_cannot_be_read_gets_a_merge_command_that_accepts_the_findings(machine, repo):
    """Review of F40: the same gap on the combined-tree path when that tree's scan is not Routemark's."""
    account = on_the_repository(repo, given_review=review("pass-with-findings", findings=TWO_REVIEW_FINDINGS[:1]))
    onto = land_something(repo)
    account["judgement"]["caught_up"] = caught_up(onto, scan=None)
    plant(rid(1), account)
    found = by_run(console.attention()["credential_findings"])
    assert found[rid(1)]["findings"] is None and found[rid(1)]["on"] == "combined"
    assert found[rid(1)]["command"] == f'routemark merge --run {rid(1)} --accept 1:"$WHY_1"'


def test_a_branch_that_does_not_resolve_is_left_out_and_said(machine, repo):
    start = git(repo, "rev-parse", "HEAD")
    passed = judged(review=review("pass"), project=str(repo), target_branch="refs/heads/not-there",
                    start_commit=start)
    plant(rid(1), passed)
    told = console.attention()
    assert told["branch_moved"] == []
    assert any(rid(1) in line for line in told["could_not_say"])


def test_finished_holds_what_ended_newest_first_with_its_facts(machine):
    ids = a_machine_with_everything(machine)
    told = console.attention()
    found = by_run(told["finished"])
    assert ids["direct"] not in found, "work the Controller did itself is not a delegated run"
    assert ids["asking_live"] not in found and ids["carrying_on"] not in found, "still going"

    merged = found[ids["merged"]]
    assert merged["what"] == "merged" and merged["at"] == "2026-09-24T16:40:00+00:00"
    assert merged["controller"] == "claude-code"
    assert (merged["harness"], merged["provider"], merged["model"]) == ("opencode", "kimi-code-plan-global", "k3")
    assert merged["by"] is None and merged["failed"] is False and merged["whose"] is None
    assert merged["did_work"] is True and merged["exit_code"] == 0 and merged["next"] is None
    assert found[ids["abandoned"]]["what"] == "abandoned"

    stopped = found[ids["stopped"]]
    assert stopped["what"] == "stopped" and stopped["by"] == "sam"
    assert stopped["at"] == "2026-09-24T17:00:01+00:00"
    assert stopped["next"] == (f"routemark delegate --project /Users/me/proj --after {ids['stopped']} "
                               '--instruction "$INSTRUCTION_FILE"')
    assert found[ids["stopped_no_work"]]["what"] == "interrupted"
    assert found[ids["stopped_no_work"]]["by"] == "the user"
    assert found[ids["stopped_no_work"]]["next"] == f"routemark abandon --run {ids['stopped_no_work']}"

    attributed = found[ids["failed_attributed"]]
    assert attributed["failed"] is True and attributed["whose"] == "delegate"
    assert attributed["why"] == "it reached outside its copy" and attributed["attributed_by"] == "the Controller"
    unattributed = found[ids["failed_unattributed"]]
    assert unattributed["failed"] is True and unattributed["whose"] == "unattributed"
    assert unattributed["why"] is None and unattributed["did_work"] is False
    assert unattributed["next"] == f"routemark abandon --run {ids['failed_unattributed']}"
    assert found[ids["ended_did_work"]]["next"] == f"routemark judge --run {ids['ended_did_work']}"
    assert found[ids["credential"]]["next"] is None, "a judged run's next step is in the review lists"

    carried = found[ids["carried_on"]]
    assert carried["carried_on_by"] == ids["carrying_on"] and carried["next"] is None

    order = [progress._aware(entry["at"]) for entry in told["finished"]]
    assert order == sorted(order, reverse=True), "newest first"
    assert told["finished_more"] == 0


def test_finished_is_capped_at_a_hundred_and_counts_the_rest(machine):
    for n in range(105):
        plant(rid(n), ended(ended=f"2026-09-24T{n // 60:02d}:{n % 60:02d}:00+00:00"))
    told = console.attention()
    assert len(told["finished"]) == 100 and told["finished_more"] == 5
    assert told["finished"][0]["run"] == rid(104)


def test_a_waiting_list_leaves_out_an_attempt_a_later_one_carries_on(machine):
    ids = a_machine_with_everything(machine)
    told = console.attention()
    for part in ("asking", "credential_findings", "review", "branch_moved"):
        assert ids["carried_on"] not in {entry["run"] for entry in told[part]}, part


def test_failures_by_project_agree_with_the_report(machine):
    ids = a_machine_with_everything(machine)
    told = console.attention()
    rows = {row["project"]: row for row in told["failures_by_project"]}
    assert set(rows) == {"/Users/me/proj", "/Users/me/other", "/nowhere/at/all"}, "a project is one that has a run"
    mine = rows["/Users/me/proj"]
    whole = report.report(None)["failures"]
    assert sum(row["counted"] for row in rows.values()) == whole["counted"]
    assert mine["by_attribution"] == whole["by_attribution"]
    assert mine["counted"] == whole["counted"] >= 2
    recent = by_run(mine["recent"])
    assert recent[ids["failed_attributed"]] == {"run": ids["failed_attributed"], "whose": "delegate",
                                                "why": "it reached outside its copy",
                                                "at": "2026-09-24T15:30:00+00:00"}
    assert recent[ids["failed_unattributed"]]["whose"] == "unattributed"
    assert recent[ids["failed_unattributed"]]["why"] is None
    assert len(mine["recent"]) <= 5 and mine["recent_more"] == max(0, mine["counted"] - 5)
    assert rows["/Users/me/other"]["counted"] == 0 and rows["/Users/me/other"]["recent"] == []


def test_skills_and_used_are_the_machines_own_facts(machine):
    a_machine_with_everything(machine)
    (state.open_home() / "skills" / "shipped").mkdir(parents=True)
    told = console.attention()
    assert told["skills"]["command"] == "routemark skills install"
    assert "version not recorded" in told["skills"]["said"]
    (used,) = told["used"]
    assert (used["harness"], used["provider"], used["model"]) == ("opencode", "kimi-code-plan-global", "k3")
    assert set(used) == {"harness", "provider", "model", "effort", "last_used"}  # DELEG-4: None where none
    assert used["effort"] is None


def test_nothing_of_a_records_cost_or_readable_list_is_in_it(machine):
    ids = a_machine_with_everything(machine)
    said = json.dumps(console.attention())
    for run_id in (ids["asking_live"], ids["credential"], ids["no_review"], ids["merged"]):
        assert run_id in said, "the runs holding a cost or a readable list were not looked at"
    for sentinel in ("987654321", "13579", "COST-SENTINEL", "READABLE-SENTINEL"):
        assert sentinel not in said, sentinel
    assert '"cost"' not in said and '"readable"' not in said and '"estimate' not in said


def test_a_part_that_cannot_be_worked_out_is_said_and_the_rest_stands(machine, monkeypatch):
    ids = a_machine_with_everything(machine)

    def breaks():
        raise OSError("a file said sk-" + "a1B2c3D4e5F6g7H8" * 2)

    monkeypatch.setattr(discover, "used", breaks)
    told = console.attention()
    assert told["used"] is None
    (line,) = [said for said in told["could_not_say"] if "OSError" in said]
    assert "used" in line
    assert "sk-" not in json.dumps(told["could_not_say"]) and "a file said" not in json.dumps(told)
    assert ids["merged"] in {entry["run"] for entry in told["finished"]}


def test_the_attention_document_is_served_through_the_one_door(machine, page):
    a_machine_with_everything(machine)
    with console.start() as serving:
        cookie = let_in(serving)
        served = json.loads(ask(serving, "/api/attention", cookie=cookie)[2])
    built = console.attention()
    served.pop("now"), built.pop("now")
    assert served == json.loads(json.dumps(built))


# --- the command line ---------------------------------------------------------------


def test_console_takes_no_flags(machine, capsys):
    with pytest.raises(SystemExit) as refused:
        cli.main(["console", "--json"])
    assert refused.value.code == 2
    with pytest.raises(SystemExit) as helped:
        cli.main(["console", "-h"])
    assert helped.value.code == 0
    assert "local page" in capsys.readouterr().out


def test_the_runs_document_is_built_in_one_place(machine):
    """`runs --json` and `/api/runs` are one function's answer, not two copies of the logic."""
    assert console.DOCUMENTS["/api/runs"]() == runs.document()[0]


@pytest.fixture
def pretend(tmp_path):
    return Machine(tmp_path)


def the_records_behind_every_section(pretend, monkeypatch) -> None:
    """Records that make every section of `runs`, `report` and `disk` say something. Times do not move."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(pretend.state))
    monkeypatch.setenv("HOME", str(pretend.user_home))
    scoped = {"contract": {"task": "t", "scope": ["src/a"]}}
    plant(rid(1), delegated(controller="claude-code", **scoped))                  # unfinished, live together
    plant(rid(2), delegated(controller="codex", **{"contract": {"task": "t", "scope": ["src"]}}))
    (state.open_home() / "runs" / rid(3)).mkdir(parents=True)                      # unreadable
    plant(rid(4), ended(merge={"at": "2026-09-24T16:40:00+00:00", "commit": "c" * 40},
                        review=review("pass"), task={"kind": "refactor"},
                        cost={"window": {"from": "2026-09-24T16:00:00+00:00", "to": "2026-09-24T16:40:00+00:00"},
                              "delegate": {"usage": {"input": 1000, "output": 200, "cache": {"read": 5000}},
                                           "attempts": 1, "chain": [rid(4)]}}))
    plant(rid(5), ended(abandoned={"at": "2026-09-24T16:50:00+00:00"},
                        cost={"delegate": {"usage": {"input": 10, "output": 2}, "attempts": 1, "chain": [rid(5)]}}))
    plant(rid(6), delegated(ended="2026-09-24T15:30:00+00:00", exit_code=1, session="ses_6",
                            attribution="delegate", attributed={"by": "c", "why": "w", "at": "t"},
                            asked=[{"tool": "question", "question": "which?", "at": "t"}],
                            questions=[{"number": 1, "at": "t", "question": "q"}]))
    plant(rid(7), {"project": "/Users/me/proj", "started": "2026-09-24T12:00:00+00:00",
                   "ended": "2026-09-24T12:30:00+00:00", "direct": {"controller": "claude-code", "began": "t"}})


def test_the_documents_are_exactly_what_the_command_line_prints(pretend, monkeypatch):
    the_records_behind_every_section(pretend, monkeypatch)
    printed = {}
    for address, read in (("/api/runs", routemark.runs), ("/api/report", routemark.report),
                          ("/api/disk", routemark.disk)):
        done, document = read(pretend)
        assert done.returncode == 0, done.stdout + done.stderr
        printed[address] = document
    assert printed["/api/runs"]["runs"] and printed["/api/runs"]["unreadable"]
    assert printed["/api/runs"]["live_together"], "no project had two live runs"
    assert printed["/api/report"]["delegated"]["tasks"] and printed["/api/report"]["failures"]["counted"]
    assert printed["/api/report"]["asked"] and printed["/api/report"]["questions"]
    assert printed["/api/report"]["reviewers"]["by_reviewer"] and printed["/api/report"]["projects"]
    assert printed["/api/report"]["track_record"]["by_delegate"] and printed["/api/disk"]
    with routemark.console(pretend) as running:
        running.let_in()
        for address, document in printed.items():
            assert running.document(address) == document, address


@pytest.mark.parametrize("told", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_the_console_ends_when_told(pretend, told):
    with routemark.console(pretend) as running:
        port = running.port
        assert a_port_answers(port)
        running.let_in()
        assert running.document("/api/runs") == {"runs": [], "unreadable": [], "live_together": [],
                                                 "waiting_for_a_decision": []}
        assert running.stop(told) == 0, f"it did not end with 0 on {told.name}:\n{running.printed}"
        assert not a_port_answers(port), "the port still answers after the console ended"
    assert not pretend.state.exists(), "the console made the state home"


def test_what_the_console_prints_and_nothing_per_request(pretend):
    with routemark.console(pretend) as running:
        # The driver lets a test go on as soon as the one-time address is printed; the line after
        # it can arrive later under load (a failure seen once in a full run at load, 2026-09-24).
        # Wait, within a bound, for the whole of what it prints at start.
        deadline = time.monotonic() + 60
        while "ctrl-c" not in running.printed.lower() and time.monotonic() < deadline:
            time.sleep(0.05)
        at_start = running.printed
        running.let_in()
        for address in routemark.console_page() + routemark.console_documents():
            running.ask(address)
        running.ask("/api/runs", method="POST")
        assert running.stop() == 0
        running.kill()  # it has ended; this joins the one reader, so all it printed has been read
        printed = running.printed
    assert printed == at_start, f"something was printed per request:\n{printed[len(at_start):]}"
    assert f"http://127.0.0.1:{running.port}/" in printed
    assert f"http://127.0.0.1:{running.port}/open/" in printed
    lowered = printed.lower()
    assert "works once" in lowered and "connections can be added or removed" in lowered and "ctrl-c" in lowered
    assert "terminal" in lowered
    secret = running.cookie.split("=", 1)[1]
    assert secret not in printed, "the session secret was printed"


# --- F9 + F17: what is true about `webbrowser.open`'s return value -----------
#
# `webbrowser.open` returning True means its handler ran, never that a browser
# actually showed the page: `BROWSER=true` (a program that reads no address
# and exits 0) makes it return True with nothing opened, and on a machine
# whose DEFAULT browser is not the one the user reads Routemark in, the
# handler can run and hand the address to the WRONG browser, which then
# refuses it as already spent.


def test_the_start_message_says_handed_to_your_browser_not_sent(pretend):
    """`opened=True` is only "the handler ran": say that, not that it worked."""
    with routemark.console(pretend) as running:
        deadline = time.monotonic() + 60
        while "ctrl-c" not in running.printed.lower() and time.monotonic() < deadline:
            time.sleep(0.05)
        printed = running.printed
        running.stop()
    lowered = printed.lower()
    assert "handed to your browser" in lowered, printed
    assert "was sent" not in lowered, printed
    assert "browser" in lowered and "environment variable" in lowered
    assert "works once" in lowered  # the fact stays true; only the wording changes


def test_the_no_browser_message_is_unchanged_for_a_handler_that_never_ran():
    """`opened=False` -- the handler itself did not run -- keeps its own, already-true wording."""
    said = console._said(_FakeConsole(), opened=False)
    text = "\n".join(said).lower()
    assert "no browser could be opened" in text


class _FakeConsole:
    address = "http://127.0.0.1:1/"
    one_time = "http://127.0.0.1:1/open/x"


# --- what the console says it does: it reads, and This machine also asks (the founder, 2026-10-07) ------
#
# Until the This-machine round the console only read Routemark's records, and said so. `/api/machine` asks
# each harness what `routemark discover` asks and each Controller's command for `--version`, so "it reads the
# records and changes nothing" stopped being the whole of it. The founder's sentence says the rest, and is
# said wherever the console is described: the line it prints, its help, the README and the loop reference.

THIS_MACHINE_ASKS = "When you open This machine it also asks your harnesses and Controllers what they are."


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_the_console_prints_that_this_machine_also_asks_the_harnesses_and_controllers():
    for opened in (None, True, False):
        said = console._said(_FakeConsole(), opened)
        assert said[-1] == ("It reads Routemark's records and keeps its own index of closed tasks beside them. Organisation "
                            "connections can be added or removed in the console. " + THIS_MACHINE_ASKS +
                            " Ctrl-C here, or closing this terminal, ends it."), opened
        assert len(said) == 3, "nothing else it prints changed"


def test_the_consoles_help_the_readme_and_the_reference_say_it_too(capsys):
    with pytest.raises(SystemExit) as ended:
        cli.main(["console", "--help"])
    assert ended.value.code == 0
    helped = _flat(capsys.readouterr().out)
    assert ("Organisation connections can be added or removed here. " + THIS_MACHINE_ASKS + " It ends with this terminal (Ctrl-C)") in helped
    root = Path(__file__).resolve().parents[1]
    readme = _flat((root / "README.md").read_text())
    assert ("Organisation connections can be added or removed here. " + THIS_MACHINE_ASKS + " It ends when its terminal does (Ctrl-C).") in readme
    # The reference speaks to the Controller about the user, so the same clause is in the third person there.
    reference = _flat((skills.packaged_dir() / "routemark" / "REFERENCE.md").read_text())
    assert ("Organisation connections can be added or removed here. When they open This machine it also asks their harnesses and Controllers what "
            "they are. It ends when that terminal does.") in reference
    for text in (helped, readme, reference):
        assert "It changes nothing, and it ends" not in text, "the old sentence, which said nothing of the asking"


def test_the_refused_again_page_names_another_browser_and_how_to_choose():
    text = console._REFUSED_AGAIN.decode().lower()
    assert "another browser" in text or "a different browser" in text, text
    assert "browser" in text and "environment variable" in text
    assert console.BROWSER_FOR_SAFARI.lower() in text, \
        "the refusal does not show the documented BROWSER form"


def test_the_documented_browser_value_is_a_generic_browser_whose_args_open_safari():
    """Read the file, never guess: `webbrowser`'s own registry says what this value does.

    `webbrowser.get` treats a value with `%s` as a command line (its own
    `shlex.split`), so this is checked in-process against the real stdlib
    module, never by opening a browser (AGENTS.md).
    """
    browser = webbrowser.get(console.BROWSER_FOR_SAFARI)
    assert isinstance(browser, webbrowser.GenericBrowser)
    assert browser.name == "open"
    assert browser.args == ["-a", "Safari", "%s"]


def test_no_refusal_page_says_a_browser_was_sent_anywhere():
    """F9, review: `_REFUSED_SECRET` still said "the browser it sent there"; Routemark hands an
    address to a browser handler and can never know a browser was sent."""
    for page in (console._REFUSED_SECRET, console._REFUSED_AGAIN):
        assert b" sent " not in page and b"sent there" not in page, page


# --- F9: --no-open (the founder's yes, 2026-09-25) ----------------------------
#
# The address is printed and handed to no browser, so the user can paste it into
# the one they read Routemark in. Nothing else about the console changes.


def test_serve_with_no_open_never_calls_the_browse_function_and_still_prints_the_address():
    said = []

    def browse(address):
        raise AssertionError(f"the browser was handed {address}")

    def say(line):
        said.append(line)
        if "ctrl-c" in line.lower():
            os.kill(os.getpid(), signal.SIGINT)  # the console's own handler ends it, as Ctrl-C would

    assert console.serve(say=say, browse=browse, open_browser=False) == 0
    text = "\n".join(said)
    assert "Routemark's console is at http://127.0.0.1:" in text, text
    assert "/open/" in text, "the one-time address was not printed"
    lowered = text.lower()
    assert "handed to your browser" not in lowered and "no browser could be opened" not in lowered, text
    assert "paste" in lowered and "works once" in lowered, text


def test_the_console_command_passes_no_open_through(monkeypatch):
    seen = {}

    def serve(say=print, browse=None, open_browser=True):
        seen["open_browser"] = open_browser
        return 0

    monkeypatch.setattr(console, "serve", serve)
    assert cli.main(["console", "--no-open"]) == 0
    assert seen == {"open_browser": False}
    assert cli.main(["console"]) == 0
    assert seen == {"open_browser": True}


def test_the_refused_again_page_names_no_open():
    assert b"--no-open" in console._REFUSED_AGAIN
