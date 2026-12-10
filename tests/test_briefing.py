"""The briefing on the machine (the intelligence round, 2026-10-17): read narrowly, kept after a receipt,
said by `discover`.

The founder's decisions, in his words: 1 "A" (`discover` prints the organisation's preference lines;
`delegate` states one line when the chosen delegate is one the organisation asked members to avoid and
stops nothing), 1c "No command waits on the network, and a send that fails stops nothing: that principle
holds and supersedes. But if the network is available, we ping and apply intelligence.", 2 "A" (the record
as counts with dates; no ordering by a figure; no price, no "better") and 6 "A" (this project's check lines
by number). The contract both repositories build against is `BRIEFING.md` in the round's folder; the
document here is the round's `fixture-briefing.json`, kept as `tests/fixtures/briefing-example.json`.

`delegate`'s two lines are guarantee tests of their own, in `tests/guarantees/test_team_9_briefing_guarantees.py`.
"""

from __future__ import annotations

import copy
import hashlib
import http.client
import http.server
import json
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

from routemark import cli, organisations as orgs, skills, state, summary  # noqa: E402
from test_organisations import KEY, CHECKED, AT, local, connect, fake_upload, task, REAL_FETCH  # noqa: E402,F401

ORG = "northwind"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "briefing-example.json"
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


def the_fixture() -> dict:
    return json.loads(FIXTURE.read_text())


def _folder() -> Path:
    return state.home() / "organisations" / hashlib.sha256(ORG.encode()).hexdigest()


# --- read narrowly --------------------------------------------------------------------------------------


def test_the_fixture_is_a_briefing_of_its_organisation():
    assert orgs._briefing(the_fixture(), ORG)


@pytest.mark.parametrize("how", [
    "another organisation", "a newer format", "a string where a list is expected",
    "a credential in a reason", "a credential in who set it", "a format that is True",
    "a scope that is neither", "a time that is not one",
])
def test_a_document_that_is_not_one_this_package_reads_is_not_a_briefing(how):
    document = the_fixture()
    if how == "another organisation":
        document["org"] = "southwind"
    elif how == "a newer format":
        document["briefing"] = 2
    elif how == "a string where a list is expected":
        document["preferences"] = "prefer ollama-cloud"
    elif how == "a credential in a reason":
        document["preferences"][0]["reason"] = "the key is " + SYNTHETIC_KEY
    elif how == "a credential in who set it":
        document["preferences"][0]["set_by"] = SYNTHETIC_KEY
    elif how == "a format that is True":
        document["briefing"] = True
    elif how == "a scope that is neither":
        document["preferences"][0]["scope"] = {"organisation": 1}
    elif how == "a time that is not one":
        document["as_of"] = "today"
    assert not orgs._briefing(document, ORG), how


def test_a_newer_format_is_told_apart_from_a_document_that_is_not_one(local):
    """The package reads only format 1 and says "a newer briefing format" otherwise (BRIEFING.md): the live
    read hands the caller that fact, never the document."""
    newer = {**the_fixture(), "briefing": 2}

    class Answer:
        status = 200

        def __init__(self, value):
            self.body = json.dumps(value).encode()

        def read(self, size):
            return self.body[:size]

    assert orgs._briefing_answer(Answer(newer), ORG) is orgs.NEWER_FORMAT
    assert orgs._briefing_answer(Answer(the_fixture()), ORG) == the_fixture()
    assert orgs._briefing_answer(Answer({"briefing": 1}), ORG) is orgs.NO_ANSWER


def test_a_kept_briefing_over_its_cap_is_absent(local):
    connect()
    assert orgs.keep_briefing(ORG, the_fixture())
    assert orgs.briefing(ORG) == the_fixture()
    big = the_fixture()
    big["skill"][0]["text"] = "x" * (orgs.BRIEFING_CAP + 1)
    (_folder() / orgs.BRIEFING).write_text(json.dumps(big))
    assert orgs.briefing(ORG) is None, "a briefing over 1 MiB was read"
    assert not orgs.keep_briefing(ORG, big), "a briefing over 1 MiB was kept"


def test_a_kept_briefing_is_read_without_following_a_link(local, tmp_path):
    connect()
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps(the_fixture()))
    (_folder() / orgs.BRIEFING).symlink_to(outside)
    assert orgs.briefing(ORG) is None, "the kept briefing was read through a link"


def test_no_briefing_without_a_connection(local):
    assert orgs.briefing(ORG) is None
    assert not orgs.keep_briefing(ORG, the_fixture()), "a briefing was kept with no connection"


# --- the sender keeps it after a confirmed receipt ------------------------------------------------------


class _StandIn(http.server.BaseHTTPRequestHandler):
    """Confirms every summary, and answers the briefing's GET with what the test set: (status, body)."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self._answer(200, json.dumps({"received": True, "created": self.server.created, "changed": 0,
                                      "unchanged": 0}).encode())

    def do_GET(self):
        import time

        self.server.asked.append((self.path, self.headers.get("Authorization")))
        time.sleep(self.server.delay)
        try:
            self._answer(*self.server.briefing)
        except OSError:
            pass  # the reader gave up at its timeout and went away

    def _answer(self, status, body):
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
    server.block_on_close = False
    server.created, server.asked, server.delay = 1, [], 0
    server.briefing = (200, json.dumps(the_fixture()).encode())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(http.client, "HTTPSConnection", http.client.HTTPConnection)
    monkeypatch.setattr(orgs, "SERVICE", "http://127.0.0.1:%d" % server.server_address[1])
    monkeypatch.setattr(orgs, "fetch_briefing", REAL_FETCH)
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def test_the_sender_keeps_the_briefing_after_a_confirmed_receipt(local, service, monkeypatch):
    monkeypatch.setattr(summary, "_made_now", lambda: AT)
    task(local); connect()
    orgs.send(ORG)
    assert orgs.delivery(ORG)["acknowledged"] is not None and orgs.delivery(ORG)["pending"] == 0
    assert json.loads((_folder() / orgs.BRIEFING).read_text()) == the_fixture(), "the briefing was not kept"
    [(path, bearer)] = service.asked
    machine, _ = state.machine_id()
    assert path == "/api/v1/briefing?machine=" + machine, path
    assert bearer == "Bearer " + KEY
    receipts = json.loads((_folder() / orgs.RECEIPTS).read_text())
    assert set(receipts) == orgs._RECEIPT_KEYS | orgs._RECEIPT_KEYS_SINCE, "the receipts gained a key"


def test_a_briefing_the_service_does_not_give_changes_nothing_and_the_receipt_stands(local, service, monkeypatch):
    monkeypatch.setattr(summary, "_made_now", lambda: AT)
    service.briefing = (500, b"")
    task(local); connect()
    orgs.send(ORG)
    assert not (_folder() / orgs.BRIEFING).exists(), "a briefing was kept from a 500"
    delivery = orgs.delivery(ORG)
    assert delivery["acknowledged"] is not None and delivery["failure"] is None and delivery["pending"] == 0
    receipts = json.loads((_folder() / orgs.RECEIPTS).read_text())
    assert set(receipts) == orgs._RECEIPT_KEYS | orgs._RECEIPT_KEYS_SINCE, "a failed fetch was recorded"


def test_no_briefing_is_asked_for_when_the_receipt_is_not_confirmed(local, service):
    service.created = 7  # an acknowledgement that does not add up confirms nothing
    task(local); connect()
    orgs.send(ORG)
    assert service.asked == [] and not (_folder() / orgs.BRIEFING).exists()


# --- what the live read answered, and the line that says so (Codex's package review, row 3) ---------------
#
# `fetch_briefing` answers a document, NEWER_FORMAT, TIMED_OUT, NO_ANSWER or NOT_ASKED, never None, and
# `delegate`'s line names only the cause it measured: "did not answer within 3 seconds" for a read that ran
# out of time, "the service's answer was not lines this Routemark reads" for a refused connection, a 500 or an
# answer it cannot read.


def test_a_500_is_no_answer(local, service):
    connect()
    state.machine_id(make=True)
    service.briefing = (500, b"")
    assert orgs.fetch_briefing(ORG, timeout=15) is orgs.NO_ANSWER


def test_an_answer_that_is_not_json_is_no_answer(local, service):
    connect()
    state.machine_id(make=True)
    service.briefing = (200, b"not a briefing")
    assert orgs.fetch_briefing(ORG, timeout=15) is orgs.NO_ANSWER


def test_a_refused_connection_is_no_answer(local, service, monkeypatch):
    import socket

    connect()
    state.machine_id(make=True)
    with socket.socket() as nobody:  # a port on the loopback where nothing listens once this is closed
        nobody.bind(("127.0.0.1", 0))
        port = nobody.getsockname()[1]
    monkeypatch.setattr(orgs, "SERVICE", "http://127.0.0.1:%d" % port)
    assert orgs.fetch_briefing(ORG, timeout=15) is orgs.NO_ANSWER


def test_a_read_that_runs_out_of_time_is_timed_out(local, service):
    connect()
    state.machine_id(make=True)
    service.delay = 3
    assert orgs.fetch_briefing(ORG, timeout=0.5) is orgs.TIMED_OUT


def test_no_connection_is_no_answer(local, monkeypatch):
    monkeypatch.setattr(orgs, "fetch_briefing", REAL_FETCH)
    assert orgs.fetch_briefing(ORG, timeout=15) is orgs.NO_ANSWER


# A connected home has no machine id until its first document for the organisation is made (the founder's
# yes of 2026-11-25 to the words sheet's item 2): the service is never asked, and the line says so.
NOT_ASKED_SAID = ("No lines from Northwind yet: nothing has been fetched from the team service on this machine; it "
                  "has not been asked, because this machine has sent Northwind nothing yet. It asks from its first "
                  "send on.")


def test_a_connected_home_with_no_machine_id_is_not_asked_and_no_request_is_made(local, service):
    connect()
    assert state.machine_id() == (None, None)
    answer = orgs.fetch_briefing(ORG, timeout=15)
    assert service.asked == [], "the service was asked with no machine id"
    assert repr(answer) == "NOT_ASKED" and answer is orgs.NOT_ASKED, answer


def test_an_id_that_could_not_be_read_is_still_no_answer(local, service):
    connect()
    state.machine_id(make=True)
    (state.home() / state.MACHINE_ID).unlink()
    (state.home() / state.MACHINE_ID).mkdir()  # something there that is not one id
    machine, why = state.machine_id()
    assert machine is None and why is not None, (machine, why)
    assert orgs.fetch_briefing(ORG, timeout=15) is orgs.NO_ANSWER
    assert service.asked == []


def test_a_home_with_no_machine_id_says_it_has_not_been_asked(local, service, monkeypatch):
    connect()
    assert _the_line_delegate_says(monkeypatch) == NOT_ASKED_SAID
    assert service.asked == [], "the service was asked with no machine id"


def _the_line_delegate_says(monkeypatch):
    from types import SimpleNamespace

    from routemark import delegate

    said = []
    chosen = SimpleNamespace(org=ORG, name="billing", root=state.home())
    delegate._the_team_lines(chosen, "fakeprovider", "fake-model", said.append)
    return said[0]


def test_a_500_with_a_copy_kept_says_the_answer_was_not_lines_it_reads(local, service, monkeypatch):
    connect()
    state.machine_id(make=True)
    orgs.keep_briefing(ORG, the_fixture())
    service.briefing = (500, b"")
    as_of = orgs.when_said(the_fixture()["as_of"])
    assert _the_line_delegate_says(monkeypatch) == (
        f"Northwind's lines as of {as_of}, from the copy on this machine; the service's answer was not lines "
        "this Routemark reads.")


def test_a_refused_connection_with_a_copy_kept_says_the_answer_was_not_lines_it_reads(local, service, monkeypatch):
    import socket

    connect()
    state.machine_id(make=True)
    orgs.keep_briefing(ORG, the_fixture())
    with socket.socket() as nobody:
        nobody.bind(("127.0.0.1", 0))
        port = nobody.getsockname()[1]
    monkeypatch.setattr(orgs, "SERVICE", "http://127.0.0.1:%d" % port)
    as_of = orgs.when_said(the_fixture()["as_of"])
    assert _the_line_delegate_says(monkeypatch) == (
        f"Northwind's lines as of {as_of}, from the copy on this machine; the service's answer was not lines "
        "this Routemark reads.")


def test_a_500_with_no_copy_kept_says_the_answer_was_not_lines_it_reads(local, service, monkeypatch):
    connect()
    state.machine_id(make=True)
    service.briefing = (500, b"")
    assert _the_line_delegate_says(monkeypatch) == (
        "No lines from Northwind yet: nothing has been fetched from the team service on this machine; the "
        "service's answer was not lines this Routemark reads.")


def test_each_outcome_is_worded_by_what_was_measured():
    document = the_fixture()
    as_of = orgs.when_said(document["as_of"], NOW)
    kept = f"Northwind's lines as of {as_of}, from the copy on this machine; "
    assert orgs.briefing_said(ORG, orgs.LIVE, document, NOW) == f"Northwind's lines as of {as_of}, read just now."
    assert orgs.briefing_said(ORG, orgs.TIMED_OUT, document, NOW) == kept + (
        "the service did not answer within 3 seconds.")
    assert orgs.briefing_said(ORG, orgs.NO_ANSWER, document, NOW) == kept + (
        "the service's answer was not lines this Routemark reads.")
    assert orgs.briefing_said(ORG, orgs.NEWER_FORMAT, document, NOW) == kept + (
        "the team service answered in a newer briefing format than this Routemark reads.")
    none = "No lines from Northwind yet: "
    assert orgs.briefing_said(ORG, orgs.TIMED_OUT, None, NOW) == none + (
        "nothing has been fetched from the team service on this machine; the service did not answer within 3 "
        "seconds.")
    assert orgs.briefing_said(ORG, orgs.NO_ANSWER, None, NOW) == none + (
        "nothing has been fetched from the team service on this machine; the service's answer was not lines "
        "this Routemark reads.")
    assert orgs.briefing_said(ORG, orgs.NEWER_FORMAT, None, NOW) == none + (
        "the team service answered in a newer briefing format than this Routemark reads.")
    assert orgs.briefing_said(ORG, orgs.NOT_ASKED, None, NOW) == NOT_ASKED_SAID
    # With a copy kept (an id gone after a fetch): no sentence was approved for it, so NO_ANSWER's, unchanged.
    assert orgs.briefing_said(ORG, orgs.NOT_ASKED, document, NOW) == kept + (
        "the service's answer was not lines this Routemark reads.")


# --- the words: dates as the console says them ----------------------------------------------------------


NOW = datetime(2026, 10, 17, 23, 30, tzinfo=timezone.utc)


def test_a_time_is_said_as_today_yesterday_or_the_date():
    assert orgs.when_said("2026-10-17T21:04:11Z", NOW) == "21:04 today"
    assert orgs.when_said("2026-10-16T22:10:00Z", NOW) == "yesterday 22:10"
    assert orgs.when_said("2026-10-03T08:05:00Z", NOW) == "3 October 08:05"
    assert orgs.when_said("2025-12-30T08:05:00Z", NOW) == "30 December 2025 08:05"


def test_a_day_is_said_as_the_date():
    assert orgs.day_said("2026-10-17T13:00:00Z", NOW) == "17 October"
    assert orgs.day_said("2025-10-17T13:00:00Z", NOW) == "17 October 2025"


# --- discover's section -----------------------------------------------------------------------------------


@pytest.fixture
def here(tmp_path, monkeypatch):
    """This process as a pretend machine (its own HOME, PATH and state home, no harness), and a project of
    northwind's named billing."""
    (tmp_path / "bin").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(orgs, "trigger", lambda: None)
    # `discover` reads the briefing live first (the follow-up round, 2026-10-18): here the service never
    # answers, so the copy kept on this machine is what is said; the live read's own tests are TEAM-17's.
    monkeypatch.setattr(orgs, "fetch_briefing", lambda org, *, timeout: orgs.NO_ANSWER)
    project = tmp_path / "p"
    project.mkdir()
    (project / "routemark.toml").write_text('org = "northwind"\nname = "billing"\ncontainment = "open"\n'
                                            'data_policy = "unrestricted"\n[checks]\ncommands = []\n')
    state.open_home()
    return project.resolve()


def _a_task_of_kind(project, kind):
    run, where = state.new_run(state.open_home())
    (where / "run.json").write_text(json.dumps({
        "run": run, "project": str(project), "started": AT, "ended": AT, "abandoned": {"at": AT},
        "harness": "opencode", "provider": "ollama-cloud", "model": "kimi-k3", "task": {"kind": kind}}))


def _discovered(capsys, project, *more) -> list[str]:
    assert cli.main(["discover", "--project", str(project), *more]) == 0
    return capsys.readouterr().out.splitlines()


def _section(lines) -> list[str]:
    start = next(n for n, line in enumerate(lines)
                 if line.startswith("Northwind's lines as of ") or line.startswith("No lines from Northwind yet"))
    end = next((n for n in range(start + 1, len(lines)) if not lines[n].startswith("  ")), len(lines))
    return lines[start:end]


def test_discover_says_the_teams_lines_after_the_machines_record(here, capsys):
    connect()
    orgs.keep_briefing(ORG, the_fixture())
    _a_task_of_kind(here, "flutter widget")
    lines = _discovered(capsys, here)
    section = _section(lines)
    assert section[0] == orgs.briefing_said(ORG, orgs.NO_ANSWER, the_fixture()), section
    assert section[0] == (f"Northwind's lines as of {orgs.when_said(the_fixture()['as_of'])}, from the copy on "
                          "this machine; the service's answer was not lines this Routemark reads."), section
    assert section[1:] == [
        f'  Avoid nvidia, glm-5.3-flash: "took 8 attempts on the last task" (Sam, '
        f'{orgs.day_said("2026-10-17T13:00:00Z")})',
        f'  Prefer ollama-cloud, any model, on billing: "on our contract" (Sam, {orgs.day_said("2026-10-16T09:12:00Z")})',
        "  flutter widget: opencode ollama-cloud/kimi-k3: 4 tasks, 4 merged, 9 attempts, 2.25 attempts per merged "
        "task, 1 merged first time, 8 Oct to 15 Oct; check 2 did not pass most often: in 3 of 4 merged tasks",
        "  and 1 more line for other kinds of work",
        "  check 1: did not pass on the judged result in 1 of 12 merges, accepted at the merge 1 time, "
        "8 Oct to 16 Oct",
        "  check 3: did not pass on the judged result in 11 of 12 merges, accepted at the merge 11 times, "
        "8 Oct to 16 Oct",
    ], section


def test_the_section_is_after_the_used_before_lines_and_before_the_last_line(here, capsys):
    from routemark import discover

    connect()
    orgs.keep_briefing(ORG, the_fixture())
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(here), run="20261001T000000-abc123")
    lines = _discovered(capsys, here)
    start = lines.index(_section(lines)[0])
    used = [n for n, line in enumerate(lines) if line.startswith("  used before: ")]
    assert used and max(used) < start, lines
    # The pick's line, then its own record on the project (ROU-220, DECIDE-3 of 2026-12-09) closes the output.
    assert lines[-2].startswith("With no --harness/--provider/--model"), lines
    assert lines[-1] == "It has no record of its own on this project yet.", lines
    assert start + len(_section(lines)) == len(lines) - 2, lines


def _three_record_lines():
    document = the_fixture()
    extra = copy.deepcopy(document["record"][0])
    extra.update(kind=None, harness="pi", first="2026-10-01", last="2026-10-02", attempts_per_merged=None)
    later = copy.deepcopy(document["record"][0])
    later.update(kind={"word": "docs"}, last="2026-10-16", merged_first_time=None)
    document["record"] += [extra, later]
    return document


def test_with_no_kind_recorded_here_only_the_count_of_the_other_lines_is_said(here, capsys):
    """His decision 2: this project's kinds and a count of the others. No line of another kind is said in
    their place (Codex's package review, row 9)."""
    connect()
    orgs.keep_briefing(ORG, _three_record_lines())
    section = _section(_discovered(capsys, here))
    assert not [line for line in section if " tasks, " in line], section
    assert "  and 4 more lines for other kinds of work" in section, section


def test_a_figure_no_machine_measured_is_said_as_no_figure(here, capsys):
    connect()
    orgs.keep_briefing(ORG, _three_record_lines())
    _a_task_of_kind(here, "docs")
    [line] = [line for line in _section(_discovered(capsys, here)) if " tasks, " in line]
    assert line.startswith("  docs: ") and "no figure for merged first time" in line, line


@pytest.mark.parametrize("reverse", [False, True])
def test_the_record_lines_are_said_in_the_services_order_never_by_a_figure(here, capsys, reverse):
    connect()
    document = the_fixture()
    document["record"][1]["kind"] = {"word": "migrations"}
    if reverse:
        document["record"].reverse()
    orgs.keep_briefing(ORG, document)
    _a_task_of_kind(here, "migrations")
    _a_task_of_kind(here, "flutter widget")
    said = [line.split(":")[0].strip() for line in _section(_discovered(capsys, here)) if " tasks, " in line]
    assert said == [line["kind"]["word"] for line in document["record"]], said


def test_a_kind_recorded_here_is_found_by_its_hash(here, capsys):
    connect()
    document = the_fixture()
    document["record"][1]["kind"] = {"hash": summary._hashed("migrations")}
    orgs.keep_briefing(ORG, document)
    _a_task_of_kind(here, "migrations")
    section = _section(_discovered(capsys, here))
    assert [line.split(":")[0] for line in section if " tasks, " in line] == ["  migrations"], section
    # Its line has no check that did not pass most often: it says nothing of one.
    assert not any("most often" in line for line in section), section


def test_the_check_that_did_not_pass_most_often_is_counted_over_the_lines_merged_tasks(here, capsys):
    connect()
    document = the_fixture()
    document["record"][0].update(merged=1, check_not_passed_most={"number": 5, "count": 1})
    orgs.keep_briefing(ORG, document)
    _a_task_of_kind(here, "flutter widget")
    [line] = [line for line in _section(_discovered(capsys, here)) if " tasks, " in line]
    assert line.endswith("; check 5 did not pass most often: in 1 of 1 merged task"), line


def test_the_organisations_skill_is_said_where_it_is_installed(here, capsys, monkeypatch):
    connect()
    orgs.keep_briefing(ORG, the_fixture())
    monkeypatch.setattr(skills, "org_skill_is_installed", lambda org: org == ORG)
    section = _section(_discovered(capsys, here))
    assert section[-1] == (f"  Northwind's skill (approved {orgs.day_said('2026-10-17T13:20:00Z')}) is installed "
                           "beside Routemark's; read it first."), section


def test_no_briefing_kept_is_said_in_one_line(here, capsys):
    connect()
    lines = _discovered(capsys, here)
    said = orgs.briefing_said(ORG, orgs.NO_ANSWER, None)
    assert said.startswith("No lines from Northwind yet: nothing has been fetched from the team service"), said
    assert lines[-1] == said, lines


def test_nothing_is_said_of_an_organisation_not_connected(here, capsys):
    lines = _discovered(capsys, here)
    assert not any("Northwind" in line or "team service" in line for line in lines), lines


def test_nothing_is_said_without_project_and_json_is_unchanged(here, capsys):
    connect()
    orgs.keep_briefing(ORG, the_fixture())
    assert cli.main(["discover"]) == 0
    assert "Northwind" not in capsys.readouterr().out
    assert cli.main(["discover", "--project", str(here), "--json"]) == 0
    assert set(json.loads(capsys.readouterr().out)) == {"harnesses", "used"}


def test_a_credential_in_who_set_a_line_is_never_said(here, capsys):
    """Twice held: the document is read as absent (its narrowest shape checked with the remover), and every
    string said from it goes through the remover. The first shows the line read at all, with a witness."""
    connect()
    document = the_fixture()
    document["preferences"][0]["set_by"] = "WITNESS-SAM"
    orgs.keep_briefing(ORG, document)
    assert any("WITNESS-SAM" in line for line in _discovered(capsys, here))
    held = _folder() / orgs.BRIEFING
    kept = json.loads(held.read_text())
    kept["preferences"][0]["set_by"] = "WITNESS-SAM " + SYNTHETIC_KEY
    held.write_text(json.dumps(kept))
    shown = "\n".join(_discovered(capsys, here))
    assert SYNTHETIC_KEY not in shown, "a credential in who set a line was said"


def test_a_command_a_test_starts_reaches_no_team_service():
    """The safety net (`tests/support/safe_home.py`): a command the driver starts carries the session's
    PYTHONPATH, and with it a service address on the loopback where nothing listens."""
    import os
    import subprocess

    done = subprocess.run([sys.executable, "-c", "import routemark.organisations as o; print(o.SERVICE)"],
                          env={"PATH": "/usr/bin:/bin", "PYTHONPATH": os.environ.get("PYTHONPATH", "")},
                          capture_output=True, text=True, timeout=60)
    assert done.stdout.strip() == "https://127.0.0.1:1", done.stdout + done.stderr


# ---------------------------------------------------------------- the join: the service's own document

def test_the_document_the_real_endpoint_answers_is_one_this_package_reads():
    """The join's check: `tests/fixtures/briefing-from-service.json` was produced by the service's
    `GET /api/v1/briefing` test on its seeded organisation (the round's `fixture-briefing-from-service.json`); the
    package reads it as a briefing of that organisation, every section in shape."""
    document = json.loads((Path(__file__).parent / "fixtures" / "briefing-from-service.json").read_text())
    assert orgs._briefing(document, document["org"]), "the service's own document is not read as a briefing"
    assert document["briefing"] == 1 and document["org"] == "northwind"
