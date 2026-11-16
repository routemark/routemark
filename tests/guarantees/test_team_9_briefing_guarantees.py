"""The team's lines in `delegate`: which copy of the organisation's briefing it read, and a line the
organisation set asking members to avoid the delegate chosen. Both are stated; nothing stops.

The founder's decisions of 2026-10-17, in his words. Decision 1, "A": `discover` prints the organisation's
preference lines; `delegate` states one line when the chosen delegate is one the organisation asked members
to avoid and stops nothing. Decision 1c: "No command waits on the network, and a send that fails stops
nothing: that principle holds and supersedes. But if the network is available, we ping and apply
intelligence." So `delegate` reads the briefing live within a bound (three seconds, on the words sheet),
uses the copy kept on the machine when the service does not answer, and says which it used.

Held here, each by its own test:

* the live read within the bound says so, and the copy kept on the machine becomes the answer;
* a service that answers after the bound is not waited for: the kept copy is read, said with its own
  time, and the run starts; the answer that comes later is kept for the next run. The bound is a deadline
  on the whole read, not a timeout on each step of it: a name lookup that stalls, or a service that
  trickles its answer a byte at a time, is not waited for either (Codex's package review, row 1);
* with no copy and no answer, one line says nothing has been fetched yet;
* a line asking members to avoid the provider and model chosen, in the organisation's scope, is said with
  its reason, who set it and when, and the run starts;
* such a line scoped to another project is not said;
* a credential in a line's reason is never said, while the reason's other words are (a witness);
* a project whose organisation is not connected hears none of it.

The service is a stand-in: a plain HTTP server on this machine's loopback address, in this test, answering
what the test tells it to. The command is run in this process (`routemark.in_this_process`), so the
package's own read of the briefing talks to it, through its own connection, request and reading of the
answer; only the address and the TLS layer are the test's. The key is synthetic and the organisation is
"northwind". Every sentence matched is spelt in `tests/support/routemark_driver.py`.

Written with its module, in `tests/guarantees/` until the founder accepts it. Run with each mechanism
taken out and watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds those
breaks.
"""

from __future__ import annotations

import http.client
import http.server
import json
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project  # noqa: E402
from test_organisations import CHECKED, KEY, REAL_FETCH  # noqa: E402
from routemark import organisations as orgs, state  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

ORG = "northwind"
FIXTURE = REPO / "tests" / "fixtures" / "briefing-example.json"
# Built here so no literal sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
WITNESS = "WHICH-OF-THE-TWO-DATABASES"
# Two times far enough from midnight that the day they are said on is the same in any time zone the suite
# runs in, a month apart, so a line says which of the two copies it read.
KEPT_AS_OF, KEPT_DAY = "2026-01-05T12:00:00Z", "5 January"
LIVE_AS_OF, LIVE_DAY = "2026-02-07T12:00:00Z", "7 February"
# Longer than the bound, short enough that a test whose bound was taken out still ends.
PAST_THE_BOUND = 6
# The thread `delegate` reads the briefing in, which a test waits for before it looks at the kept copy.
LIVE_READ = "routemark-briefing"


def a_briefing(as_of=LIVE_AS_OF, preferences=None) -> dict:
    document = json.loads(FIXTURE.read_text())
    document["as_of"] = as_of
    if preferences is not None:
        document["preferences"] = preferences
    return document


def an_avoid_line(reason="took 8 attempts on the last task", scope=None, model="fake-model") -> dict:
    """A line asking members to avoid the provider and model the driver's `delegate` chooses."""
    return {"kind": "avoid", "provider": "fakeprovider", "model": model, "reason": reason,
            "set_at": "2026-01-04T12:00:00Z", "set_by": "Sam", "scope": scope or {"organisation": True}}


class _StandIn(http.server.BaseHTTPRequestHandler):
    """Answers the briefing's GET with what the test set, after the test's delay."""

    def do_GET(self):
        self.server.asked.append(self.path)
        time.sleep(self.server.delay)
        status, body = self.server.answer
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            # A trickle: the first bytes one a second, each well inside any timeout on one read.
            for at in range(self.server.trickle):
                self.wfile.write(body[at:at + 1])
                time.sleep(1)
            self.wfile.write(body[self.server.trickle:])
        except OSError:
            pass  # the reader gave up at its bound and went away

    def log_message(self, *_):  # the request carries the synthetic key: nothing of it is printed
        pass


class _Team:
    def __init__(self, machine, repo, server):
        self.machine, self.repo, self.server = machine, repo, server

    def answers(self, document=None, status=200, delay=0.0, trickle=0):
        self.server.answer = (status, json.dumps(document).encode() if document is not None else b"")
        self.server.delay, self.server.trickle = delay, trickle

    def keeps(self, document):
        assert orgs.keep_briefing(ORG, document), "the test's own copy could not be kept"

    def kept(self):
        where = routemark.the_kept_briefing_file(self.machine, ORG)
        return json.loads(where.read_text()) if where.exists() else None

    def delegates(self):
        with routemark.in_this_process():
            return routemark.delegate_said(self.machine, self.repo)


@pytest.fixture
def team(machine, monkeypatch):
    """A project of northwind's, named billing, on a pretend machine connected to northwind, and a stand-in
    service. Nothing here starts a sender: where one would be started, nothing is."""
    monkeypatch.setenv("HOME", str(machine.user_home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    monkeypatch.setenv("CODEX_HOME", str(machine.tmp / "codex"))
    monkeypatch.setattr(orgs, "trigger", lambda: None)
    repo = a_project(machine)
    routemark.name_the_organisation(repo, org=ORG, name="billing")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StandIn)
    server.block_on_close = False
    server.asked, server.answer, server.delay, server.trickle = [], (500, b""), 0.0, 0
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(http.client, "HTTPSConnection", http.client.HTTPConnection)
    monkeypatch.setattr(orgs, "SERVICE", "http://127.0.0.1:%d" % server.server_address[1])
    monkeypatch.setattr(orgs, "fetch_briefing", REAL_FETCH)
    try:
        yield _Team(machine, repo, server)
    finally:
        _the_late_reads_finish()
        server.shutdown()
        server.server_close()


def _the_late_reads_finish():
    """Wait for any read of the briefing `delegate` left going when it went on without it."""
    for reader in threading.enumerate():
        if reader.name == LIVE_READ:
            reader.join(60)


def _connected():
    orgs.connect(KEY, CHECKED, "Desk", False)
    machine_id, _ = state.machine_id(make=True)  # as the first summary for the organisation makes it
    assert machine_id


def _started(done):
    run = routemark.run_id_said(done)
    return run is not None and done.returncode == 0


def test_team_9_a_briefing_read_within_the_bound_is_said_as_read_just_now_and_kept(team):
    _connected()
    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    team.answers(a_briefing(as_of=LIVE_AS_OF))
    done = team.delegates()
    line = routemark.the_briefing_line(done, ORG)
    assert routemark.read_just_now(line) and LIVE_DAY in line, (
        f"the briefing read within the bound was not said as read just now:\n{done.stdout}{done.stderr}")
    assert team.server.asked, "the briefing was not asked for"
    assert team.kept()["as_of"] == LIVE_AS_OF, "the briefing read just now was not kept"
    assert _started(done), done.stdout + done.stderr


def test_team_9_a_service_that_answers_after_the_bound_is_not_waited_for_and_the_kept_copy_is_said(team):
    _connected()
    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    team.answers(a_briefing(as_of=LIVE_AS_OF), delay=PAST_THE_BOUND)
    began = time.monotonic()
    done = team.delegates()
    took = time.monotonic() - began
    line = routemark.the_briefing_line(done, ORG)
    assert line is not None and not routemark.read_just_now(line), (
        f"`delegate` waited past the bound for the briefing:\n{done.stdout}{done.stderr}")
    assert routemark.from_the_kept_copy(line) and KEPT_DAY in line, (
        f"the kept copy was not said with its own time when the service did not answer:\n{done.stdout}{done.stderr}")
    assert _started(done), done.stdout + done.stderr
    assert took < 60, took
    _the_late_reads_finish()
    assert team.kept()["as_of"] == LIVE_AS_OF, "the answer that came after the bound was not kept for next time"


def test_team_9_a_name_lookup_that_stalls_is_not_waited_for_and_the_kept_copy_is_said(team, monkeypatch):
    """A name lookup has no socket timeout: only a deadline on the whole read holds it."""
    _connected()
    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    team.answers(a_briefing(as_of=LIVE_AS_OF))
    port, looks_up = team.server.server_address[1], socket.getaddrinfo

    def slowly(host, at, *more, **named):
        if at == port:
            time.sleep(PAST_THE_BOUND)
        return looks_up(host, at, *more, **named)

    monkeypatch.setattr(socket, "getaddrinfo", slowly)
    done = team.delegates()
    line = routemark.the_briefing_line(done, ORG)
    assert line is not None and not routemark.read_just_now(line), (
        f"`delegate` waited past the bound for the briefing:\n{done.stdout}{done.stderr}")
    assert routemark.from_the_kept_copy(line) and KEPT_DAY in line, (
        f"the kept copy was not said with its own time when the service did not answer:\n{done.stdout}{done.stderr}")
    assert _started(done), done.stdout + done.stderr
    _the_late_reads_finish()
    assert team.kept()["as_of"] == LIVE_AS_OF, "the answer that came after the bound was not kept for next time"


def test_team_9_a_service_that_trickles_its_answer_is_not_waited_for_and_the_kept_copy_is_said(team):
    """Each byte comes well inside a timeout on one read; the whole answer comes long after the bound."""
    _connected()
    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    team.answers(a_briefing(as_of=LIVE_AS_OF), trickle=PAST_THE_BOUND + 2)
    done = team.delegates()
    line = routemark.the_briefing_line(done, ORG)
    assert line is not None and not routemark.read_just_now(line), (
        f"`delegate` waited past the bound for the briefing:\n{done.stdout}{done.stderr}")
    assert routemark.from_the_kept_copy(line) and KEPT_DAY in line, (
        f"the kept copy was not said with its own time when the service did not answer:\n{done.stdout}{done.stderr}")
    assert _started(done), done.stdout + done.stderr
    _the_late_reads_finish()
    assert team.kept()["as_of"] == LIVE_AS_OF, "the answer that came after the bound was not kept for next time"


def test_team_9_with_no_copy_and_no_answer_nothing_fetched_yet_is_said(team):
    _connected()
    team.answers(status=500)
    done = team.delegates()
    line = routemark.the_briefing_line(done, ORG)
    assert routemark.no_lines_yet(line), (
        f"no copy and no answer was not said as nothing fetched yet:\n{done.stdout}{done.stderr}")
    assert _started(done), done.stdout + done.stderr


def test_team_9_a_line_asking_to_avoid_the_chosen_delegate_is_said_and_the_run_starts(team):
    _connected()
    team.answers(a_briefing(preferences=[an_avoid_line()]))
    done = team.delegates()
    lines = routemark.the_avoid_lines(done, ORG)
    assert len(lines) == 1, f"the line asking members to avoid the delegate chosen was not said:\n{done.stdout}"
    [line] = lines
    assert '"took 8 attempts on the last task"' in line and "(Sam, 4 January)" in line, line
    assert routemark.the_run_starts_as_asked(line), line
    assert _started(done), "the run did not start beside the avoid line:\n" + done.stdout + done.stderr

    # Any model of the provider, said once; a line of the provider for another model is not said.
    team.answers(a_briefing(preferences=[an_avoid_line(model=None), an_avoid_line(model="another-model")]))
    lines = routemark.the_avoid_lines(team.delegates(), ORG)
    assert len(lines) == 1, lines


def test_team_9_a_line_scoped_to_another_project_is_not_said(team):
    _connected()
    team.answers(a_briefing(preferences=[an_avoid_line(reason="FOR-ANOTHER", scope={"project": "orders"}),
                                         an_avoid_line(reason="FOR-THIS-ONE", scope={"project": "billing"})]))
    done = team.delegates()
    said = "\n".join(routemark.the_avoid_lines(done, ORG))
    assert "FOR-THIS-ONE" in said, f"a line scoped to this project was not said:\n{done.stdout}"
    assert "FOR-ANOTHER" not in said, f"a line scoped to another project was said:\n{said}"


def test_team_9_a_credential_in_a_reason_is_never_said(team):
    _connected()
    team.answers(a_briefing(preferences=[an_avoid_line(reason=WITNESS)]))
    first = team.delegates()
    assert WITNESS in "\n".join(routemark.the_avoid_lines(first, ORG)), first.stdout + first.stderr
    # The service then answers with a key beside the witness: what is said is the copy that holds none, or
    # the witness without the key, and never the key.
    team.answers(a_briefing(preferences=[an_avoid_line(reason=f"{WITNESS} {SYNTHETIC_KEY}")]))
    done = team.delegates()
    shown = done.stdout + done.stderr
    assert WITNESS in shown, f"{WITNESS!r} is not in what `delegate` said, so the line was never read"
    assert SYNTHETIC_KEY not in shown, "a credential in a line the organisation set was said by `delegate`"
    assert SYNTHETIC_KEY not in json.dumps(team.kept()), "a credential in a line the organisation set was kept"


def test_team_9_a_project_whose_organisation_is_not_connected_hears_none_of_it(team):
    team.answers(a_briefing(preferences=[an_avoid_line()]))
    done = team.delegates()
    assert routemark.the_briefing_line(done, ORG) is None and routemark.the_avoid_lines(done, ORG) == [], (
        f"the team's lines were said for an organisation that is not connected:\n{done.stdout}{done.stderr}")
    assert team.server.asked == [], "the briefing was asked for with no connection"
    assert _started(done), done.stdout + done.stderr
