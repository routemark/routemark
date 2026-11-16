"""The organisation's briefing read live by `discover --project` and `skills install`, within the same bound
`delegate` reads it in, and `skills remove NAME` (the follow-up round, 2026-10-18).

The founder's decisions, in his words. His 1c of 2026-10-17: "No command waits on the network, and a send
that fails stops nothing: that principle holds and supersedes. But if the network is available, we ping and
apply intelligence." His 1c of 2026-10-18: `skills remove` gains a skill name ("A"): Routemark never removes
an organisation's laid skill by itself. And the first real use's item 1, read with him on 2026-10-18:
`discover --project` and `skills install` make the same bounded live read `delegate` makes, keep the copy,
and say "read just now" or "from the copy on this machine"; the install says in one line when the kept copy
holds no guidance for a connected organisation. And his yes of 2026-10-19 to the review round's scope:
"`discover` and `skills install` waiting up to 15 seconds for the live briefing (`delegate` stays at 3)".

Held here, each by its own test:

* `discover --project` reads the briefing within the bound, says it was read just now, and keeps it;
* `discover --project` waits longer than `delegate`: a service that answers after a few seconds is read live
  by `discover` and missed by `delegate`, whose line names its own 3 seconds;
* a service that has not answered by `discover`'s bound is not waited for: the kept copy is said, with its
  own time, and the line names the 15 seconds `discover` waited;
* `skills install` reads the briefing within the bound, says so, keeps it, and lays the guidance it read
  just now, which the kept copy did not yet hold;
* `skills install` waits longer than `delegate`: a service that answers after a few seconds is read live and
  its guidance laid;
* a service that has not answered by the install's bound is not waited for: the kept copy is said, naming
  the 15 seconds, and its guidance is laid;
* `skills install` says in one line when the briefing holds no guidance for a connected organisation;
* `skills remove NAME` takes away that skill's links alone, and a name Routemark has no link for is said in
  one line with nothing taken away.

The service is the stand-in of `test_team_9_briefing_guarantees.py`: a plain HTTP server on this machine's
loopback address, answering what the test tells it to. The commands are run in this process
(`routemark.in_this_process`), so the package's own read talks to it. The key is synthetic and the
organisation is "northwind". Every sentence matched is spelt in `tests/support/routemark_driver.py`.

Written with its module, in `tests/guarantees/` until the founder accepts it. Each mechanism is taken out
by a row of `tests/support/guarantee_mutations.py` and watched to fail on its own assertion.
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
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's
sys.path.insert(0, str(REPO / "tests" / "guarantees"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project  # noqa: E402
from test_organisations import REAL_FETCH  # noqa: E402
from test_team_9_briefing_guarantees import (  # noqa: E402
    KEPT_AS_OF, KEPT_DAY, LIVE_AS_OF, LIVE_DAY, ORG, PAST_THE_BOUND, _connected, _StandIn, _the_late_reads_finish,
    a_briefing)
from routemark import organisations as orgs  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

# Past `delegate`'s 3 seconds and well inside the 15 `discover` and `skills install` wait.
AFTER_A_FEW_SECONDS = PAST_THE_BOUND
# Past the 15 seconds, as a trickle: one byte a second, each well inside the socket's own 15 on one read, so
# only the deadline on the whole read (the join) holds the command; a plain delay past 15 seconds would be
# ended by the socket's timeout as well, and a test whose bound was taken out would still pass.
PAST_THE_LONGER_BOUND = 20

KEPT_GUIDANCE = "KEPT-GUIDANCE: run the formatter before you finish."
LIVE_GUIDANCE = "LIVE-GUIDANCE: split any task that would touch more than 30 files."


def a_briefing_with(guidance, as_of):
    """A briefing of northwind's whose one skill entry, for the whole organisation, says `guidance`; None for
    a briefing with no guidance at all."""
    document = a_briefing(as_of=as_of)
    document["skill"] = ([] if guidance is None else
                         [{"scope": {"organisation": True}, "version": 3, "approved_at": "2026-01-04T12:00:00Z",
                           "approved_by": "Sam", "text": guidance}])
    return document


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

    def discovers(self):
        with routemark.in_this_process():
            return routemark.discover_said(self.machine, self.repo)

    def installs(self):
        with routemark.in_this_process():
            done, _ = routemark.skills_install(self.machine)
        return done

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


# --- discover --project ---------------------------------------------------------------------------------


def test_team_17_discover_reads_the_briefing_within_the_bound_says_read_just_now_and_keeps_it(team):
    _connected()
    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    team.answers(a_briefing(as_of=LIVE_AS_OF))
    done = team.discovers()
    line = routemark.the_briefing_line(done, ORG)
    assert routemark.read_just_now(line) and LIVE_DAY in line, (
        f"`discover` did not say the briefing read within the bound as read just now:\n{done.stdout}{done.stderr}")
    assert team.server.asked, "`discover` did not ask the service for the briefing"
    assert team.kept()["as_of"] == LIVE_AS_OF, "`discover` did not keep the briefing it read just now"
    assert done.returncode == 0, done.stdout + done.stderr


def test_team_17_discover_waits_longer_than_delegate_and_reads_a_briefing_that_comes_after_a_few_seconds(team):
    _connected()
    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    team.answers(a_briefing(as_of=LIVE_AS_OF), delay=AFTER_A_FEW_SECONDS)
    done = team.discovers()
    line = routemark.the_briefing_line(done, ORG)
    assert routemark.read_just_now(line) and LIVE_DAY in line, (
        f"`discover` did not wait its own bound for a briefing that came after a few seconds:\n"
        f"{done.stdout}{done.stderr}")
    assert done.returncode == 0, done.stdout + done.stderr

    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    done = team.delegates()
    line = routemark.the_briefing_line(done, ORG)
    assert line is not None and not routemark.read_just_now(line), (
        f"`delegate` waited past its own bound for the briefing:\n{done.stdout}{done.stderr}")
    assert routemark.from_the_kept_copy(line) and routemark.the_wait_it_names(line) == 3, (
        f"`delegate`'s line did not name the 3 seconds it waited:\n{done.stdout}{done.stderr}")


def test_team_17_discover_does_not_wait_past_the_bound_and_says_the_kept_copy(team):
    _connected()
    team.keeps(a_briefing(as_of=KEPT_AS_OF))
    team.answers(a_briefing(as_of=LIVE_AS_OF), trickle=PAST_THE_LONGER_BOUND)
    done = team.discovers()
    line = routemark.the_briefing_line(done, ORG)
    assert line is not None and not routemark.read_just_now(line), (
        f"`discover` waited past the bound for the briefing:\n{done.stdout}{done.stderr}")
    assert routemark.from_the_kept_copy(line) and KEPT_DAY in line, (
        f"`discover` did not say the kept copy with its own time when the service did not answer:\n"
        f"{done.stdout}{done.stderr}")
    assert routemark.the_wait_it_names(line) == 15, (
        f"`discover`'s line did not name the 15 seconds it waited:\n{done.stdout}{done.stderr}")
    assert done.returncode == 0, done.stdout + done.stderr


# --- skills install -------------------------------------------------------------------------------------


def test_team_17_skills_install_reads_the_briefing_within_the_bound_and_lays_the_guidance_read_just_now(team):
    _connected()
    team.keeps(a_briefing_with(None, KEPT_AS_OF))
    team.answers(a_briefing_with(LIVE_GUIDANCE, LIVE_AS_OF))
    done = team.installs()
    line = routemark.the_briefing_line(done, ORG)
    assert routemark.read_just_now(line) and LIVE_DAY in line, (
        f"`skills install` did not say the briefing read within the bound as read just now:\n"
        f"{done.stdout}{done.stderr}")
    assert team.kept()["as_of"] == LIVE_AS_OF, "`skills install` did not keep the briefing it read just now"
    laid = routemark.the_laid_guidance(team.machine, ORG)
    assert laid is not None and LIVE_GUIDANCE in laid, (
        f"`skills install` did not lay the guidance it read just now:\n{done.stdout}{done.stderr}")
    assert done.returncode == 0, done.stdout + done.stderr


def test_team_17_skills_install_waits_longer_than_delegate_and_lays_a_briefing_that_comes_after_a_few_seconds(
        team):
    _connected()
    team.keeps(a_briefing_with(KEPT_GUIDANCE, KEPT_AS_OF))
    team.answers(a_briefing_with(LIVE_GUIDANCE, LIVE_AS_OF), delay=AFTER_A_FEW_SECONDS)
    done = team.installs()
    line = routemark.the_briefing_line(done, ORG)
    assert routemark.read_just_now(line) and LIVE_DAY in line, (
        f"`skills install` did not wait its own bound for a briefing that came after a few seconds:\n"
        f"{done.stdout}{done.stderr}")
    laid = routemark.the_laid_guidance(team.machine, ORG)
    assert laid is not None and LIVE_GUIDANCE in laid, (
        f"`skills install` did not lay the guidance that came after a few seconds:\n{done.stdout}{done.stderr}")
    assert done.returncode == 0, done.stdout + done.stderr


def test_team_17_skills_install_does_not_wait_past_the_bound_and_lays_the_kept_copys_guidance(team):
    _connected()
    team.keeps(a_briefing_with(KEPT_GUIDANCE, KEPT_AS_OF))
    team.answers(a_briefing_with(LIVE_GUIDANCE, LIVE_AS_OF), trickle=PAST_THE_LONGER_BOUND)
    done = team.installs()
    line = routemark.the_briefing_line(done, ORG)
    assert line is not None and not routemark.read_just_now(line), (
        f"`skills install` waited past the bound for the briefing:\n{done.stdout}{done.stderr}")
    assert routemark.from_the_kept_copy(line) and KEPT_DAY in line, (
        f"`skills install` did not say the kept copy with its own time when the service did not answer:\n"
        f"{done.stdout}{done.stderr}")
    assert routemark.the_wait_it_names(line) == 15, (
        f"`skills install`'s line did not name the 15 seconds it waited:\n{done.stdout}{done.stderr}")
    laid = routemark.the_laid_guidance(team.machine, ORG)
    assert laid is not None and KEPT_GUIDANCE in laid, (
        f"`skills install` did not lay the kept copy's guidance when the service did not answer:\n"
        f"{done.stdout}{done.stderr}")
    assert done.returncode == 0, done.stdout + done.stderr


def test_team_17_skills_install_says_in_one_line_when_the_briefing_holds_no_guidance(team):
    _connected()
    team.answers(a_briefing_with(None, LIVE_AS_OF))
    done = team.installs()
    assert routemark.read_just_now(routemark.the_briefing_line(done, ORG)), done.stdout + done.stderr
    assert len(routemark.no_guidance_yet(done, ORG)) == 1, (
        f"`skills install` did not say in one line that the briefing holds no guidance:\n{done.stdout}{done.stderr}")
    assert routemark.the_laid_guidance(team.machine, ORG) is None
    assert done.returncode == 0, done.stdout + done.stderr


# --- skills remove NAME ---------------------------------------------------------------------------------


def _links(where: Path) -> set:
    return {path.name for path in where.iterdir()} if where.is_dir() else set()


def test_team_17_skills_remove_with_a_name_takes_away_that_skills_links_alone(machine):
    (machine.user_home / ".claude").mkdir(parents=True, exist_ok=True)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    shipped = routemark.skills_that_ship(machine, {"theirs": routemark.a_skill_text("theirs")})
    routemark.skills_install(machine, shipped=shipped)
    claude = routemark.where_skills_are(machine)["claude"]
    assert {"mine", "theirs"} <= _links(claude), _links(claude)

    done, gone = routemark.skills_remove(machine, name="mine")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "theirs" in _links(claude), "a link of another skill was taken away by `skills remove NAME`"
    assert [entry["name"] for entry in gone["removed"]] == ["mine"] and "mine" not in _links(claude), (
        f"the named skill's link was not taken away:\n{done.stdout}{done.stderr}")

    done, gone = routemark.skills_remove(machine, name="nobody-has-this")
    assert done.returncode == 0, done.stdout + done.stderr
    assert len(routemark.no_link_for(done, "nobody-has-this")) == 1, (
        f"a name Routemark has no link for was not said in one line:\n{done.stdout}{done.stderr}")
    assert gone["removed"] == [] and "theirs" in _links(claude), (
        "a link was taken away for a name Routemark has no link for")
