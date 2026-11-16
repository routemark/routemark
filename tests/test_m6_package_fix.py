"""The fix pass of M6's package half (2026-10-13, UTC): the tests of what the two reviews found and the
coordinator's triage said to fix (`docs/reviews/team-edition-m6/FIX-PACKAGE.md`, items 1 to 4).

Each fix's tests were red on the builder's commit `3c3de745` before the fix, on their own assertions. The
ones taken from the reviewers' files (`m6/package-review-a`, `m6/package-review-b`) say so, and say where
they differ from what the reviewer wrote: `docs/reviews/team-edition-m6/FIX-PACKAGE-DONE.md` has each. A
few are pins written with the code, of what a fix must not also do (a sender with nothing under way does
not wait; one that waited sends nothing where nothing changed), and pass on either side. The guarantee
tests of the same fixes are in `tests/guarantees/test_team_1_format_4_guarantees.py`.

No request leaves: the tests of the sender use `test_organisations.local`, where a live connection fails
the test and the sender's start is a no-op, with a stand-in where the upload would be; the two driven
through the commands connect nothing. Nobody here is real.
"""

from __future__ import annotations

import copy
import fcntl
import json
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))     # the pretend machine, the founder's
sys.path.insert(0, str(REPO / "tests" / "guarantees"))  # the format-4 file's own helpers

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
import test_team_1_format_4_guarantees as g  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture)
from test_organisations import AT, connect, ended_attempt, fake_upload, local, task  # noqa: E402,F401  (fixture)

from routemark import console, organisations as orgs, summary  # noqa: E402

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository
TREE = "3f" * 20
JUDGED = "2026-10-12T17:05:00+00:00"
WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)


# --- 1. The harness's version leaves the machine as a version, and nothing a harness printed beside it ---
#
# TEAM-1: "the harness's own version"; and "project NAME (never a path) ... No other machine identity is
# collected". A run's record keeps the harness's whole answer to `--version`, and that stays on the
# machine as it is. What is sent is the answer's FIRST LINE, and only where that line has the shape a
# version has and the credential remover leaves it as it is; anything else is null, shown as absent
# (the house's rule for anything read from the state home and said or sent).


def _the_tasks_row(machine_, run):
    done, document = routemark.summary(machine_, org=g.ORG)
    assert done.returncode == 0, done.stdout + done.stderr
    [row] = [row for row in document["tasks"] if row["run"] == run]
    return done, row


def test_what_a_harness_prints_beside_its_version_does_not_leave_the_machine(machine):
    """Review A's finding 4, its test: a warning that names a file under the user's home, on the version's
    own line. As the reviewer wrote it: the path stays and "1.18.35" is still in the row. (The fix pass
    made such a line absent whole; since Codex's round of 2026-10-13 the number alone is sent.)"""
    repo = g._ours(machine)
    printed = "1.18.35 (warning: /Users/someone/.config/opencode/opencode.json was not read)"
    fake_harness.takes_its_time(machine, version=printed)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    assert routemark.abandon(machine, account["run"]).returncode == 0
    assert routemark.run_record(machine, account["run"])["version"] == printed, (
        "the run's own record does not keep the harness's whole answer, so nothing was looked at")
    done, row = _the_tasks_row(machine, account["run"])
    assert "/Users/someone" not in done.stdout, (
        f"a path under the user's home left the machine as the harness's version: {row['harness_version']!r}")
    assert row["harness_version"] == "1.18.35", (
        f"the version number in the line is not what was sent: {row['harness_version']!r}")


def test_what_a_harness_printed_beside_its_version_does_not_leave_the_machine(machine):
    """Review B's test of the same: a path with an account's name in it, which nothing else here says."""
    repo = g._ours(machine)
    account_name = "sam-achterberg-quist"  # nobody's
    printed = f"1.18.35 (settings read from /Users/{account_name}/.config/opencode/opencode.json)"
    fake_harness.takes_its_time(machine, version=printed)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    assert routemark.abandon(machine, account["run"]).returncode == 0
    assert account_name in routemark.run_record(machine, account["run"])["version"], (
        "the run's own record does not keep what the harness printed, so nothing was looked at")
    done, row = _the_tasks_row(machine, account["run"])
    assert account_name not in done.stdout, (
        "a path under the user's home, with the account's name in it, is in the document an organisation is "
        f"sent, as the harness's version: {row['harness_version']!r}")


def _sent_as(local_, recorded):
    _, where = task(local_)
    account = json.loads(where.read_text())
    account["version"] = recorded
    where.write_text(json.dumps(account))
    [row] = summary.document("northwind")["tasks"]
    return row["harness_version"]


# Codex's round of 2026-10-13: the fix pass sent the first line where it was MADE OF a version's letters,
# and a line of those letters is not a version (an address, a host's name, a file's name, a password all
# passed). What is sent is the version NUMBER in the first line and nothing else of that line.
@pytest.mark.parametrize("recorded, sent", [
    ("1.18.35", "1.18.35"),
    ("0.154", "0.154"),                                # two groups
    ("9.8.7-fake", "9.8.7-fake"),                      # a short suffix in small letters
    ("2.0.0-rc.1", "2.0.0-rc.1"),
    ("1.2.3rc2", "1.2.3rc2"),
    ("v2.0.0", "2.0.0"),                               # a leading v is not part of the number
    # The number alone, whatever else is on its line: none of the words, the path or the brackets.
    ("prime 0.4.2", "0.4.2"),
    ("opencode 1.18.35 darwin-arm64", "1.18.35"),
    ("1.18.35 (build 45)", "1.18.35"),
    ("v1.2.3/amd64", "1.2.3"),
    ("opencode: 1.18.35", "1.18.35"),
    ("[1.18.35]", "1.18.35"),
    ("1.18.35 (warning: /Users/someone/.config/opencode/opencode.json was not read)", "1.18.35"),
    ("/Users/someone/bin/opencode 1.18.35", "1.18.35"),
    ("someone@workshop 1.18.35", "1.18.35"),
    # The FIRST line alone, whatever line ending follows it, and nothing of what comes after.
    ("1.18.35\nA newer version is out: see /Users/someone/Downloads/release-notes.txt", "1.18.35"),
    ("1.18.35\r\n(node:4242) Warning: /Users/someone/.npmrc was not read", "1.18.35"),
    ("1.18.35\n\n", "1.18.35"),
    # A credential beside the number stays on the machine with the rest of the line.
    (f"9.8.7 {SYNTHETIC_KEY}", "9.8.7"),
])
def test_a_harnesss_version_is_the_number_in_the_first_line_and_nothing_else_of_it(local, recorded, sent):
    assert _sent_as(local, recorded) == sent
    shown = json.dumps(summary.document("northwind"))
    assert "/Users/someone" not in shown and "workshop" not in shown and SYNTHETIC_KEY not in shown


@pytest.mark.parametrize("recorded", [
    # The six Codex showed leaving: each is made of a version's letters and none is a version.
    "192.168.1.10",                                    # an address: four groups are not told from one
    "macbook-pro-14", "sam123", "10 Downing Street", "config2.toml", "password secret123",
    "1.2.3.4",                                         # four groups, so not sent either
    "7", "1" * 64,                                     # one group: a bare number is not a version
    "stable", "opencode", "",                          # no number
    "\n1.18.35",                                       # an empty first line
    "/Users/someone/.config/opencode\n1.18.35",        # the version on a later line is not looked for
    "opencode-1.18.35", "rev1.18.35", "x1.18.35",      # a number joined to a word is part of a name
    "notes-1.18.35.toml", "1.18.35.toml", "config-1.2.toml",  # a number inside a file's name
    "1.18.35-fake-thing", "1.18.35_final",             # more after the number than a short suffix
    "١.٨.٣",                           # digits beyond ASCII
])
def test_a_first_line_that_holds_no_version_number_is_said_as_absent(local, recorded):
    assert _sent_as(local, recorded) is None


@pytest.mark.parametrize("recorded", [SYNTHETIC_KEY, f"opencode {SYNTHETIC_KEY}", "rm_" + "AbCd0123_-" * 4 + "xyz"],
                         ids=["a provider key", "a provider key beside a word", "a member key"])
def test_a_credential_where_a_version_would_be_is_said_as_absent(local, recorded):
    """Absent whole, never said with the remover's mark where the value was."""
    assert _sent_as(local, recorded) is None
    assert "removed" not in json.dumps(summary.document("northwind")["tasks"])


def test_both_documents_read_a_version_the_same_way_and_the_record_is_as_it_was(local):
    """One reading for both documents: the whole machine's is what the console serves at /api/summary."""
    _, where = task(local)
    account = json.loads(where.read_text())
    account["version"] = "1.18.35 (warning: /Users/someone/.config/opencode/opencode.json was not read)"
    where.write_text(json.dumps(account))
    for org in ("northwind", None):
        [row] = summary.document(org)["tasks"]
        assert row["harness_version"] == "1.18.35" and "/Users/someone" not in json.dumps(summary.document(org))
    assert json.loads(where.read_text())["version"] == account["version"], "the record itself is as it was"


# --- 2. A send that starts while another is under way waits its turn, and is not lost -------------------
#
# TEAM-1: "A line is sent when a judgement ends ... the way a finished task's row is". `delegate` and
# `wait` judge a run straight after its attempt ends, so the attempt's own send and the judgement's start
# close together, and the first one's document was built before the judgement. TEAM-2: "Sends for the
# same organisation do not overlap". So the second waits for the first (the detached child waits, never a
# command), and only then builds its document, fresh. Each sender here is run as the child is: at the
# same time as the other, on a thread of its own, through an open of the organisation's lock of its own.


class _Looks:
    """Each time a sender asks for an organisation's lock and finds another send holding it."""

    def __init__(self):
        self.found_it_taken, self.times = threading.Event(), 0


@pytest.fixture
def looks(monkeypatch):
    kept, real = _Looks(), fcntl.flock

    def looking(fd, how):
        try:
            return real(fd, how)
        except BlockingIOError:
            kept.times += 1
            kept.found_it_taken.set()
            raise

    monkeypatch.setattr(fcntl, "flock", looking)
    return kept


def _received(document):
    return {"received": True, "created": len(document["tasks"]), "changed": 0, "unchanged": 0}


def test_a_review_line_made_while_another_send_is_under_way_still_reaches_the_service(local, monkeypatch, looks):
    """Review A's finding 1, its test. As the reviewer wrote it, the judgement's send was called in line
    while the first was held, and it asked that exactly one document had been uploaded: a sender that
    waits its turn would only wait out its bound there, and the second document is the fix. Here the
    judgement's send runs at the same time, as the child does, and is seen to find the first under way."""
    task(local)
    connect()
    under_way, let_go, answered = threading.Event(), threading.Event(), []

    def the_service_is_slow(document):
        if not under_way.is_set():  # the first send's document alone
            under_way.set()
            let_go.wait(WITHIN)
        answered.append(len(uploads))
        return _received(document)

    uploads = fake_upload(monkeypatch, the_service_is_slow)
    first = threading.Thread(target=orgs.send, args=("northwind",))  # the send an attempt's end started
    second = threading.Thread(target=orgs.send, args=("northwind",))  # the judgement's own send
    first.start()
    try:
        assert under_way.wait(WITHIN), "the first send never reached the service, so nothing was looked at"
        judged, _ = ended_attempt(local, judgement={"tree": TREE, "judged": AT})  # the judgement ends
        second.start()
        assert looks.found_it_taken.wait(WITHIN), (
            "the judgement's send never found the first under way, so nothing was looked at")
        assert len(uploads) == 1 and uploads[0]["waiting"] == [], "the first send was not the one before the judgement"
    finally:
        let_go.set()
        first.join(WITHIN)
        if second.ident is not None:
            second.join(WITHIN)
    assert not first.is_alive() and not second.is_alive(), "a sender is still going"
    assert [line["run"] for line in summary.document("northwind")["waiting"]] == [judged], (
        "the run is not waiting on its review, so nothing was looked at")
    # No console is open and no other command is run: whatever the two sends left is what the queue shows.
    sent = [line["run"] for document in uploads for line in document["waiting"]]
    assert judged in sent, (
        "a run that is judged and has no verdict never reached the service: its send found another under "
        "way and gave up, and nothing sent again")
    assert answered == [1, 2], f"the two sends overlapped: the second was sent before the first was answered: {answered}"
    status = orgs.delivery("northwind")
    assert status["pending"] == 0 and status["failure"] is None


def test_a_judgements_send_that_starts_while_the_attempts_own_send_is_under_way_reaches_the_service(
        local, monkeypatch, looks):
    """Review B's first finding, its test. As the reviewer wrote it, the judgement's send was called from
    inside the first send's upload, on the same thread, which a sender that waits its turn can only wait
    out; here it starts at that same moment on a thread of its own, as another process's does."""
    task(local)
    run, where = ended_attempt(local)  # the attempt has ended; its judging is about to
    connect()
    received, events, started, found = [], [], [], []

    class Upload:
        def __init__(self, key, document):
            self.document = copy.deepcopy(document)

        def issue(self):
            events.append("sent")
            received.append(self.document)

        def finish(self):
            if len(received) == 1:
                # The attempt's own send is under way. Meanwhile the judgement ends, and its send starts.
                account = json.loads(where.read_text())
                account["judgement"] = {"tree": TREE, "judged": JUDGED}
                where.write_text(json.dumps(account))
                started.append(threading.Thread(target=orgs.send, args=("northwind",)))
                started[0].start()
                found.append(looks.found_it_taken.wait(WITHIN))
            events.append("answered")
            return _received(self.document)

        def close(self):
            pass

    monkeypatch.setattr(orgs, "_Upload", Upload)
    orgs.send("northwind")  # the send the attempt's end started
    assert found == [True], "the judgement's send never found the first under way, so nothing was looked at"
    started[0].join(WITHIN)
    assert not started[0].is_alive(), "the judgement's send is still going"
    assert [line["run"] for line in summary.document("northwind")["waiting"]] == [run], (
        "the judged run is not waiting on this machine, so nothing was looked at")
    assert any(run in [line["run"] for line in document["waiting"]] for document in received), (
        "the judgement's send found another send under way and gave up, the other was built before the "
        f"judgement, and nothing sent the line afterwards: the service received {len(received)} document(s), "
        "none of them with the run that waits on a review")
    assert events == ["sent", "answered", "sent", "answered"], f"two sends for one organisation overlapped: {events}"
    assert orgs.delivery("northwind")["pending"] == 0 and orgs.delivery("northwind")["failure"] is None


def test_a_sender_that_waited_its_turn_and_finds_nothing_changed_sends_nothing(local, monkeypatch, looks):
    """It builds its document only once it has the lock, and sends it only if it differs from what the
    service acknowledged: two sends started for one fact are one upload."""
    task(local)
    connect()
    under_way, let_go = threading.Event(), threading.Event()

    def the_service_is_slow(document):
        under_way.set()
        let_go.wait(WITHIN)
        return _received(document)

    uploads = fake_upload(monkeypatch, the_service_is_slow)
    first = threading.Thread(target=orgs.send, args=("northwind",))
    second = threading.Thread(target=orgs.send, args=("northwind",))
    first.start()
    try:
        assert under_way.wait(WITHIN)
        second.start()
        assert looks.found_it_taken.wait(WITHIN), "the second send never found the first under way"
    finally:
        let_go.set()
        first.join(WITHIN)
        if second.ident is not None:
            second.join(WITHIN)
    assert not first.is_alive() and not second.is_alive()
    assert len(uploads) == 1, "a sender that waited its turn sent a document the service had just acknowledged"
    assert orgs.delivery("northwind")["pending"] == 0


def test_a_sender_gives_up_at_its_bound_where_the_other_send_is_still_under_way(local, monkeypatch, looks):
    """About a minute, then it gives up as before: nothing sent, nothing said, no failure recorded. The
    bound is made short here; the wait is a look at the lock now and then, and never a second send."""
    task(local)
    connect()
    uploads = fake_upload(monkeypatch)
    assert orgs.WAITS_ITS_TURN == 60, "the bound a sender waits for another send of the same organisation"
    monkeypatch.setattr(orgs, "WAITS_ITS_TURN", 0.5)
    with orgs._held("northwind") as (_, held):
        fcntl.flock(held, fcntl.LOCK_EX)  # another send, under way for longer than the bound
        orgs.send("northwind")
    assert looks.times >= 2, f"the sender did not wait for the other send: it looked {looks.times} time(s)"
    status = orgs.delivery("northwind")
    assert uploads == [] and status["failure"] is None and status["acknowledged"] is None and status["pending"] == 1
    orgs.send("northwind")  # the next one, with nothing under way, sends as ever
    assert len(uploads) == 1 and orgs.delivery("northwind")["pending"] == 0


def test_a_sender_with_nothing_under_way_does_not_wait(local, monkeypatch, looks):
    task(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1 and looks.times == 0, "a sender with nothing under way found the lock taken"


# --- 3. The console says a queue shows a run only where the service has confirmed that run's line ------
#
# TEAM-1: the organisation's document "describes what is eligible to send at the time it is read; it is
# not an acknowledgement that the service has received it." What the machine knows of the service is in
# the receipts: the fingerprint of the `waiting` section the service last acknowledged, and when. So
# `/api/attention` has two lists. `queues_show` holds a line only where the organisation's section as it
# stands is the one acknowledged, with when; `queues_unconfirmed` holds the lines of a section that is
# not (no send yet, a send that failed, a line new or changed since). Nothing is asked of the service.


def _receipt_of_the_waiting_section(org="northwind"):
    from routemark import state
    import hashlib
    kept = json.loads((state.home() / "organisations" / hashlib.sha256(org.encode()).hexdigest()
                       / orgs.RECEIPTS).read_text())
    return kept["waiting"]


def test_the_console_says_a_queue_shows_a_run_only_once_the_service_has_its_line(local):
    """Review A's finding 3, its test, as the reviewer wrote it but for where the list is read from (the
    document the page asks for, as review B's test reads it); the last three lines are this pass's."""
    judged, _ = ended_attempt(local, judgement={"tree": TREE, "judged": AT})
    connect()  # connected, and nothing sent: `local` makes the sender's start a no-op
    assert [line["run"] for line in summary.document("northwind")["waiting"]] == [judged], (
        "the run is not waiting on its review, so nothing was looked at")
    status = orgs.delivery("northwind")
    assert status["acknowledged"] is None and status["failure"] is None, "something was sent, so nothing was looked at"
    shown = console.attention()["queues_show"]
    assert shown == [], (
        "nothing has been sent from this machine and the service has acknowledged nothing, and the console has "
        f"an entry the page says as \"The queue of northwind shows this run. This machine sent it six facts\": {shown}")
    # What the machine does know is still said: the run is in what it sends, and that is not confirmed.
    [line] = summary.document("northwind")["waiting"]
    assert console.attention()["queues_unconfirmed"] == [{"organisation": "northwind", **line}]


def test_the_console_says_this_machine_sent_a_line_that_no_send_has_delivered(local, monkeypatch):
    """Review B's first test of its finding 3, as the reviewer wrote it; the last lines are this pass's."""

    class Unreachable:
        def __init__(self, key, document):
            raise OSError("synthetic: the service cannot be reached")

    run, _ = ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED})
    connect()
    monkeypatch.setattr(orgs, "_Upload", Unreachable)
    orgs.send("northwind")
    status = orgs.delivery("northwind")
    assert status["acknowledged"] is None and status["failure"] is not None, (
        "a send was acknowledged, so nothing was looked at")
    told = console.attention()
    shown = told["queues_show"]
    assert shown == [], (
        "nothing has ever reached the service from this machine, and the console's page says of run "
        f"{shown[0]['run']}: 'The queue of northwind shows this run. This machine sent it six facts'")
    assert [entry["run"] for entry in told["queues_unconfirmed"]] == [run] and told["could_not_say"] == []


def test_a_line_the_service_has_confirmed_is_said_as_shown_with_when_it_was_confirmed(local, monkeypatch):
    run, _ = ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED})
    connect()
    fake_upload(monkeypatch)
    orgs.send("northwind")
    confirmed = _receipt_of_the_waiting_section()["at"]
    [line] = summary.document("northwind")["waiting"]
    told = console.attention()
    assert told["queues_show"] == [{"organisation": "northwind", **line, "confirmed": confirmed}], (
        "the section as it stands is the one the service acknowledged, and the console does not say so")
    assert list(told["queues_show"][0]) == ["organisation", *summary.WAITING_FACTS, "confirmed"]
    assert told["queues_unconfirmed"] == [] and told["could_not_say"] == []
    # The same section acknowledged again later is still the one acknowledged; a document made at another
    # moment has the same lines.
    monkeypatch.setattr(summary, "_made_now", lambda: "2027-01-01T00:00:00+00:00")
    assert [entry["run"] for entry in console.attention()["queues_show"]] == [run]


def test_a_line_new_or_changed_since_the_last_confirmed_send_is_not_said_as_shown(local, monkeypatch):
    first, _ = ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED})
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert [entry["run"] for entry in console.attention()["queues_show"]] == [first]
    second, where = ended_attempt(local, judgement={"tree": TREE, "judged": AT})  # one line more, not sent yet
    told = console.attention()
    assert told["queues_show"] == [], (
        "the section as it stands is not the one the service acknowledged, and the console says a queue shows it")
    assert sorted(entry["run"] for entry in told["queues_unconfirmed"]) == sorted([first, second])
    assert all(list(entry) == ["organisation", *summary.WAITING_FACTS] for entry in told["queues_unconfirmed"])
    orgs.send("northwind")  # the service has it now
    told = console.attention()
    assert sorted(entry["run"] for entry in told["queues_show"]) == sorted([first, second])
    assert told["queues_unconfirmed"] == [] and len(uploads) == 2
    # A line that changed (the judgement was made again, at another time) is a section not yet confirmed.
    account = json.loads(where.read_text())
    account["judgement"]["judged"] = "2026-10-12T18:00:00+00:00"
    where.write_text(json.dumps(account))
    told = console.attention()
    assert told["queues_show"] == [] and len(told["queues_unconfirmed"]) == 2


@pytest.mark.parametrize("kept", ["not json", "[]", json.dumps({"tasks": {}}),
                                  json.dumps({"tasks": {}, "document": None, "acknowledged": None, "failure": None})])
def test_receipts_that_cannot_be_read_or_are_from_before_this_round_confirm_no_line(local, monkeypatch, kept):
    from routemark import state
    import hashlib
    run, _ = ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED})
    connect()
    fake_upload(monkeypatch)
    orgs.send("northwind")
    assert [entry["run"] for entry in console.attention()["queues_show"]] == [run]
    (state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest() / orgs.RECEIPTS).write_text(kept)
    told = console.attention()
    assert told["queues_show"] == [] and [entry["run"] for entry in told["queues_unconfirmed"]] == [run]
    assert told["could_not_say"] == [], "optional team facts never take a part of the console down"


def test_a_credential_in_a_controllers_name_does_not_reach_the_consoles_lists(local, monkeypatch):
    run, _ = ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED},
                           controller=f"witness-of-a-line {SYNTHETIC_KEY}")
    connect()
    assert summary.waiting("northwind") == summary.document("northwind")["waiting"]
    not_confirmed = json.dumps(console.attention()["queues_unconfirmed"])
    assert "witness-of-a-line" in not_confirmed and SYNTHETIC_KEY not in not_confirmed
    fake_upload(monkeypatch)
    orgs.send("northwind")
    told = console.attention()
    assert [entry["run"] for entry in told["queues_show"]] == [run], (
        "the section the console built alone is not the one the sender's document held")
    assert "witness-of-a-line" in json.dumps(told["queues_show"]) and SYNTHETIC_KEY not in json.dumps(told["queues_show"])
    assert SYNTHETIC_KEY not in console.out(told).decode(), "a credential reached what the console serves"


# --- 4. The console's 5-second document builds the waiting lines alone ----------------------------------
#
# `summary.waiting(org)` is the section built alone, through the one function `document` builds it with
# (`summary._the_waiting_section`): the same lines, and never a Controller's session file, a usage figure
# or a question of whether a process is alive.


def test_the_overviews_five_second_document_does_not_work_out_the_controllers_usage(local, monkeypatch):
    """Review B's test of its finding 7. As the reviewer wrote it, it counted one entry in `queues_show`
    with nothing acknowledged, which is the opposite of what the reviewer's own test of finding 3 asks;
    here a send is acknowledged first, and a second look is taken at a section not yet confirmed."""
    from routemark import measure, runs as the_runs

    task(local)
    ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED})
    asked = []
    real = measure.claude_usage
    monkeypatch.setattr(measure, "claude_usage", lambda records: asked.append(len(records)) or real(records))
    console.attention()
    assert asked == [], "with no organisation connected it already did, so nothing was looked at"
    connect()
    fake_upload(monkeypatch)
    orgs.send("northwind")
    del asked[:]  # whatever connecting and sending themselves worked out is not the page's poll
    built = []
    whole = summary.document
    monkeypatch.setattr(summary, "document", lambda org=None: built.append(org) or whole(org))
    told = console.attention()
    assert len(told["queues_show"]) == 1
    assert asked == [], (
        f"one request for /api/attention worked out the Controller's own usage over every record on the "
        f"machine {len(asked)} time(s), once for each connected organisation, to say one line")
    ended_attempt(local, judgement={"tree": TREE, "judged": AT})
    told = console.attention()
    assert len(told["queues_unconfirmed"]) == 2 and asked == [] and built == [], (
        "the console built an organisation's whole document to say its waiting lines")


@pytest.mark.parametrize("org", ["northwind", "southwind", None])
def test_the_waiting_section_built_alone_is_the_documents_own_word_for_word(local, org):
    from test_organisations import a_question
    task(local)
    ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED}, controller="codex",
                  person={"id": "11111111-1111-4111-8111-111111111111", "name": "Sam", "claimed": False},
                  person_org="northwind")
    ended_attempt(local, org="southwind", judgement={"tree": TREE, "judged": AT})
    a_question(local)
    document = summary.document(org)
    assert document["waiting"], "the document holds no waiting line, so nothing was looked at"
    alone = summary.waiting(org)
    assert alone == document["waiting"] and [list(line) for line in alone] == [list(line) for line in document["waiting"]]
    assert orgs.fingerprints(document)[2] == orgs.fingerprints({**document, "waiting": alone})[2]


def test_the_waiting_section_built_alone_reads_no_session_makes_no_id_and_asks_of_no_process(local, monkeypatch):
    from routemark import measure, runs as the_runs, state
    ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED})
    monkeypatch.setattr(measure, "claude_usage", lambda records: pytest.fail("the Controller's usage was worked out"))
    monkeypatch.setattr(the_runs, "unfinished", lambda *a, **k: pytest.fail("a process was asked whether it is alive"))
    monkeypatch.setattr(state, "machine_id", lambda **k: pytest.fail("the machine's id was read or made"))
    assert len(summary.waiting("northwind")) == 1
    assert not (state.home() / state.MACHINE_ID).exists(), "the section built alone made the machine's id"
