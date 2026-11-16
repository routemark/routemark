"""The floors an organisation pins (TEAM-5): a review that cannot be waived, or only by named people, met at
the merge; and a sandboxed delegate that a member's own project file cannot lower, met at `delegate`.

The founder's decisions, in his words. 6.1 (ROU-136), the first floor, a review cannot be waived, or only by
named people: "A, both forms; the census to 14 by his edit." 6.2 (ROU-137), the second floor, sandboxed,
un-lowerable by a member's project file, raised and said, not a stop: "A". TEAM-5: "Each floor is a new way
to stop a run and is the founder's question before it is built (one site ...). Until the egress proxy
(TEAM-7) exists Routemark enforces what it launches and says in plain words that the delegate's network is
open, as on every sandboxed project." (the sentence as he reworded it on 2026-11-12)
And his 1c of 2026-10-17: "No command waits on the network, and a send that fails stops nothing: that
principle holds and supersedes." A machine with no fetch and no kept copy has no floor.

Held here, each by its own test:

* a waiver under a floor that allows nobody to waive is refused (TEAM-5): nothing merged, nothing recorded,
  the stop in the organisation's words with a verdict for this run as the way through; the floor read live
  within the bound, and said so;
* a waiver by a name a floor does not list is refused the same way, the names that may waive said; the
  floor read from the copy kept on this machine when the service does not answer, and said so;
* a waiver by a name the floor lists merges, matched trimmed and without regard to case, and the merge
  fact carries the floor's sentence and the briefing's counter;
* with no copy and no answer there is no floor: the waiver merges as it does today, and one line says no
  floor was on this machine;
* an open project under a sandboxed floor has its run launched sandboxed, one line says why in the
  organisation's words, and the project's file is not touched;
* where there is no sandbox, a run a floor raised meets SAFE-3's refusal, whose words then name the floor.

The service is a stand-in: a plain HTTP server on this machine's loopback address, in this test, answering
what the test tells it to; every command that could reach it runs in this process
(`routemark.in_this_process`), so the package's own read of the briefing talks to it. The key is synthetic,
the organisation is "northwind", its people Sam and Lee. Every sentence matched is spelt in
`tests/support/routemark_driver.py`.

Written with its module, in `tests/guarantees/` until the founder accepts it. Run with each mechanism taken
out and watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import http.client
import http.server
import json
import os
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import git, the_whole_repository  # noqa: E402
from test_organisations import CHECKED, KEY, REAL_FETCH  # noqa: E402
from test_sandbox_guarantees import WHY_NOT, needs_the_real_sandbox  # noqa: E402
from routemark import organisations as orgs, state  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

ORG = "northwind"
FIXTURE = REPO / "tests" / "fixtures" / "briefing-floors.json"
LIVE_AS_OF, KEPT_AS_OF = "2026-02-07T12:00:00Z", "2026-01-05T12:00:00Z"
LIVE_READ = "routemark-briefing"
A_WAIVER = {"by": "Sam", "reason": "I read it myself"}


def a_briefing(*which, as_of=LIVE_AS_OF) -> dict:
    """The fixture's briefing with only the floors named: "nobody", "named" and "sandboxed"."""
    document = json.loads(FIXTURE.read_text())
    document["as_of"] = as_of
    by_name = {"nobody": document["floors"][0], "named": document["floors"][1], "sandboxed": document["floors"][2]}
    document["floors"] = [by_name[name] for name in which]
    return document


class _StandIn(http.server.BaseHTTPRequestHandler):
    """Answers the briefing's GET with what the test set."""

    def do_GET(self):
        self.server.asked.append(self.path)
        status, body = self.server.answer
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *_):  # the request carries the synthetic key: nothing of it is printed
        pass


class _Team:
    def __init__(self, machine, repo, server):
        self.machine, self.repo, self.server = machine, repo, server

    def answers(self, document=None, status=200):
        self.server.answer = (status, json.dumps(document).encode() if document is not None else b"")

    def keeps(self, document):
        assert orgs.keep_briefing(ORG, document), "the test's own copy could not be kept"

    def merges(self, run_id, waive):
        with routemark.in_this_process():
            return routemark.merge(self.machine, run_id, waive=waive)

    def delegates(self):
        with routemark.in_this_process():
            return routemark.delegate_said(self.machine, self.repo)


@pytest.fixture
def team(machine, monkeypatch):
    """A project of northwind's, named billing, on a pretend machine, and a stand-in service. The machine is
    connected to northwind by the test, after the commands that run in their own process: none of those can
    read anything of an organisation's. Nothing here starts a sender."""
    monkeypatch.setenv("HOME", str(machine.user_home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    monkeypatch.setenv("CODEX_HOME", str(machine.tmp / "codex"))
    monkeypatch.setattr(orgs, "trigger", lambda: None)
    repo = a_project(machine)
    routemark.name_the_organisation(repo, org=ORG, name="billing")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StandIn)
    server.block_on_close = False
    server.asked, server.answer = [], (500, b"")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(http.client, "HTTPSConnection", http.client.HTTPConnection)
    monkeypatch.setattr(orgs, "SERVICE", "http://127.0.0.1:%d" % server.server_address[1])
    monkeypatch.setattr(orgs, "fetch_briefing", REAL_FETCH)
    try:
        yield _Team(machine, repo, server)
    finally:
        for reader in threading.enumerate():
            if reader.name == LIVE_READ:
                reader.join(60)
        server.shutdown()
        server.server_close()


def _connected(machine_id=True):
    orgs.connect(KEY, CHECKED, "Desk", False)
    if machine_id:
        made, _ = state.machine_id(make=True)  # as the first summary for the organisation makes it
        assert made


def _failed_review(machine, repo):
    """One run of billing's, delegated, judged and failed by its review, so only a waiver merges it. Every
    command in its own process, before the machine is connected to any organisation."""
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    said, _ = routemark.verdict(machine, account["run"], "fail", "controller: a-reviewer", found["tree"],
                                blocking=["it is wrong"])
    assert said.returncode == 0, said.stdout + said.stderr
    return account, found


def test_team_5_a_waiver_under_a_floor_that_allows_nobody_is_refused_and_nothing_is_merged_or_recorded(team):
    account, _ = _failed_review(team.machine, team.repo)
    _connected()
    team.answers(a_briefing("nobody"))
    repository_before = the_whole_repository(team.repo)
    record_before = the_record_of(team.machine, account["run"])

    done, record = team.merges(account["run"], A_WAIVER)

    assert routemark.refused(done) == "TEAM-5", (
        f"a waiver the organisation's floor allows nobody was not refused:\n{done.stdout}{done.stderr}")
    assert record is None
    assert the_whole_repository(team.repo) == repository_before, "a waiver under the floor changed the repository"
    assert the_record_of(team.machine, account["run"]) == record_before, "a refused waiver was recorded on the run"
    assert routemark.the_waiver_floor_said(done, ORG), done.stderr
    assert routemark.a_verdict_is_asked_for(done, account["run"]), done.stderr
    assert routemark.read_just_now(routemark.the_briefing_line(done, ORG)), (
        f"the floor read live within the bound was not said as read just now:\n{done.stdout}{done.stderr}")


def test_team_5_a_waiver_by_a_name_the_floor_does_not_list_is_refused_and_the_copy_is_said(team):
    account, _ = _failed_review(team.machine, team.repo)
    _connected()
    team.keeps(a_briefing("named", as_of=KEPT_AS_OF))
    team.answers(status=500)  # the service does not answer with lines: the copy kept here is read
    repository_before = the_whole_repository(team.repo)
    record_before = the_record_of(team.machine, account["run"])

    done, record = team.merges(account["run"], {"by": "Kim", "reason": "I read it myself"})

    assert routemark.refused(done) == "TEAM-5", (
        f"a waiver by a name the floor does not list was not refused:\n{done.stdout}{done.stderr}")
    assert record is None
    assert the_whole_repository(team.repo) == repository_before
    assert the_record_of(team.machine, account["run"]) == record_before, "a refused waiver was recorded on the run"
    assert routemark.the_waiver_floor_said(done, ORG, names=("Sam", "Lee")), done.stderr
    assert routemark.a_verdict_is_asked_for(done, account["run"]), done.stderr
    assert routemark.from_the_copy(routemark.the_briefing_line(done, ORG)), (
        f"the floor read from the copy on this machine was not said so:\n{done.stdout}{done.stderr}")


def test_team_5_a_waiver_by_a_name_the_floor_lists_merges_with_the_floor_on_the_merge_fact(team):
    account, found = _failed_review(team.machine, team.repo)
    _connected()
    team.answers(a_briefing("named"))

    done, record = team.merges(account["run"], {"by": "  lee ", "reason": "I read it myself"})

    assert done.returncode == 0, f"a waiver by a name the floor lists did not merge:\n{done.stdout}{done.stderr}"
    assert git(team.repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    said, counter = routemark.the_floor_on_the_merge(team.machine, account["run"])
    assert said is not None and "Sam or Lee" in said and "the name given was on the list" in said, (
        f"the merge under the floor's permission does not carry its sentence: {said!r}")
    assert counter == 7, f"the merge does not carry the briefing's counter: {counter!r}"


def test_team_5_with_no_copy_and_no_answer_there_is_no_floor_and_the_waiver_merges_as_today(team):
    account, found = _failed_review(team.machine, team.repo)
    _connected()
    team.answers(status=500)

    done, record = team.merges(account["run"], A_WAIVER)

    assert done.returncode == 0, f"a waiver with no floor on the machine did not merge:\n{done.stdout}{done.stderr}"
    assert git(team.repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert routemark.no_floor_on_this_machine(done, ORG), (
        f"no floor on the machine was not said:\n{done.stdout}{done.stderr}")
    assert routemark.the_floor_on_the_merge(team.machine, account["run"]) == (None, None)


@needs_the_real_sandbox
def test_team_5_a_sandboxed_floor_launches_an_open_projects_run_sandboxed_and_says_why(team):
    _connected()
    team.answers(a_briefing("sandboxed"))
    project_file = team.repo / routemark.the_project_file()
    before = project_file.read_bytes()

    done = team.delegates()

    run_id = routemark.run_id_said(done)
    assert done.returncode == 0 and run_id, done.stdout + done.stderr
    line = routemark.the_raised_line(done, ORG)
    assert line is not None and "this project's file says open, so the delegate runs sandboxed" in line, (
        f"the raise was not said in the organisation's words:\n{done.stdout}{done.stderr}")
    # J9, the founder's A of 2026-11-03, word for word.
    assert line.endswith(" Its network is open, as on every sandboxed project."), (
        f"the raise did not say its network is open, as on every sandboxed project:\n{line}")
    assert routemark.runs_sandboxed(team.machine, run_id), (
        "an open project's run under a sandboxed floor was not launched sandboxed")
    assert project_file.read_bytes() == before, "the project's own file was edited"


@needs_the_real_sandbox
def test_team_5_a_run_a_floor_raised_is_judged_sandboxed_so_its_check_cannot_read_outside(team):
    """A floor is "the project is sandboxed" (SAFE-1), and SAFE-1 covers the checks: a run launched fenced is
    judged fenced, whatever the project's own file says. The control first: the same check on the same project,
    with no floor, reads the planted file and passes."""
    planted = team.machine.user_home / "planted-outside-the-copy.txt"
    planted.write_text("a file of the user's, outside every copy\n")
    routemark.set_checks(team.repo, [f"/bin/cat {planted}"])
    routemark.name_the_organisation(team.repo, org=ORG, name="billing")
    _connected()

    team.answers(a_briefing())  # the organisation's lines, with no floor in them
    done = team.delegates()
    open_run = routemark.run_id_said(done)
    assert done.returncode == 0 and open_run and not routemark.runs_sandboxed(team.machine, open_run), (
        done.stdout + done.stderr)
    judged, found = routemark.judge(team.machine, open_run)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert [check["exit_code"] for check in found["checks"]] == [0], (
        f"the control did not hold: the check could not read the planted file on the open run: {found['checks']}")

    team.answers(a_briefing("sandboxed"))
    done = team.delegates()
    raised = routemark.run_id_said(done)
    assert done.returncode == 0 and raised and routemark.runs_sandboxed(team.machine, raised), (
        done.stdout + done.stderr)
    judged, found = routemark.judge(team.machine, raised)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    (check,) = found["checks"]
    assert check["exit_code"] not in (0, None) and "Operation not permitted" in check["output"], (
        f"the check of a run a floor raised read a file outside the copy at judge time: {check}")


def test_team_5_with_no_sandbox_here_a_run_a_floor_raised_meets_safe_3_naming_the_floor(team):
    if WHY_NOT is not None and os.access("/usr/bin/sandbox-exec", os.X_OK):
        pytest.skip(WHY_NOT)  # it is there and cannot start anything, so it cannot be taken away honestly either
    # No machine id: the live read answers nothing without asking the network, and the copy kept here is read.
    _connected(machine_id=False)
    team.keeps(a_briefing("sandboxed", as_of=KEPT_AS_OF))
    assert not routemark.the_machines_id_file(team.machine).exists()

    done, _ = routemark.delegate(team.machine, team.repo, no_sandbox_here=True)

    assert routemark.refused(done) == "SAFE-3", (
        f"a run the floor raised was not refused where there is no sandbox:\n{done.stdout}{done.stderr}")
    stop = routemark.the_stop_said(done) or ""
    assert "Northwind requires a sandboxed delegate on this project (set by Sam" in stop, (
        f"SAFE-3's words did not name the floor that raised the run:\n{done.stderr}")
    assert not routemark.the_machines_id_file(team.machine).exists()
