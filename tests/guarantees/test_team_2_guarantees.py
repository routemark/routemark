"""M4: synthetic keys, finished-only scope, protected connection and receipt boundaries."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "charter"))
from conftest import machine  # noqa: F401
import routemark_driver as driver
from test_judge_guarantees import a_project
from test_organisations import KEY, CHECKED, PERSON, AT, local, task, connect, fake_upload, _request  # noqa: F401
from routemark import console, credentials, organisations as orgs, summary


def test_safe_4_member_key_shape_blocks_merge(machine):
    repo = a_project(machine)
    started, account = driver.delegate(machine, repo)
    assert started.returncode == 0
    (Path(account["copy"]) / "leak.txt").write_text(KEY + "\n")
    judged, found = driver.judge(machine, account["run"])
    assert judged.returncode == 0
    said, _ = driver.verdict(machine, account["run"], "pass", "controller: synthetic", found["tree"])
    assert said.returncode == 0
    done, _ = driver.merge(machine, account["run"])
    assert driver.refused(done) == "SAFE-4", "member key merged"
    assert KEY not in judged.stdout + judged.stderr + done.stdout + done.stderr


def test_safe_4_member_key_is_removed_from_served_words():
    shown = console.out({"label": "Witness " + KEY}).decode()
    assert "Witness" in shown
    assert KEY not in shown, "member key reached console"
    assert KEY not in credentials.redact_said(json.dumps({"message": KEY})), "member key reached kept stream"


def test_team_1_unfinished_work_never_changes_org_document(local):
    task(local)
    before = summary.document("northwind")
    run, path = task(local, finished=False)
    account = json.loads(path.read_text())
    account.update(exit_code=1, ended=AT, attribution="delegate", attributed={"at": AT, "why": "synthetic"})
    path.write_text(json.dumps(account))
    after = summary.document("northwind")
    # Since M4b (TEAM-1 reworded 2026-10-12) an attempt that ended sends its numbers, finished or not, under
    # `attempts` and nowhere else: everything else in the document is as it was.
    kept = lambda document: {k: v for k, v in document.items() if k not in ("made", "attempts")}
    assert kept(before) == kept(after), "unfinished facts left machine"
    assert {row["run"] for row in after["attempts"]} == {row["run"] for row in before["attempts"]} | {run}
    assert run in {row["run"] for row in summary.document()["tasks"]}


def test_team_1_recorded_identity_does_not_cross_organisations(local):
    person = {"id": PERSON, "name": "Sam", "claimed": False}
    task(local, person=person)
    project_file = local / "northwind" / "routemark.toml"
    project_file.write_text(project_file.read_text().replace('"northwind"', '"southwind"'))
    assert summary.document("southwind")["tasks"][0]["person"] is None, "another organisation's identity left machine"
    assert summary.document()["tasks"][0]["person"] == person


def test_team_2_receipts_require_confirmed_matching_ack(local, monkeypatch):
    task(local); connect()
    fake_upload(monkeypatch, lambda _: {"received": True, "created": 0, "changed": 0, "unchanged": 0})
    orgs.send("northwind")
    assert orgs.delivery("northwind")["pending"] == 1, "unacknowledged facts marked received"


def test_team_2_removed_connection_cannot_issue_request(local, monkeypatch):
    task(local); connect()
    calls = []
    class Upload:
        def __init__(self, *_): orgs.remove("northwind")
        def issue(self): calls.append(True)
        def finish(self): return {"received": True, "created": 1, "changed": 0, "unchanged": 0}
        def close(self): pass
    monkeypatch.setattr(orgs, "_Upload", Upload)
    orgs.send("northwind")
    assert calls == [], "removed connection issued a request"
    assert orgs.connection("northwind") is None


def test_team_2_console_writes_require_origin_and_csrf(local, monkeypatch):
    checks = []
    monkeypatch.setattr(orgs, "check_key", lambda key: checks.append(key) or CHECKED)
    with console.start() as serving:
        _, _, cookie = _request(serving, "GET", "/open/" + serving._token)
        cookie = cookie.split(";", 1)[0]
        _, data, _ = _request(serving, "GET", "/api/organisations", cookie=cookie)
        csrf = json.loads(data)["csrf"]
        request = {"action": "check", "key": KEY}
        _request(serving, "POST", "/api/organisation/connect", request, csrf, cookie, origin=False)
        _request(serving, "POST", "/api/organisation/connect", request, cookie=cookie)
        assert checks == [], "unprotected request checked a key"


def test_team_2_connection_link_is_never_used(local):
    task(local); connect()
    import hashlib
    from routemark import state
    path = state.home() / "organisations" / hashlib.sha256(b"northwind").hexdigest() / orgs.CONNECTION
    outside = local / "outside.json"
    outside.write_bytes(path.read_bytes())
    path.unlink(); path.symlink_to(outside)
    assert orgs.connection("northwind") is None, "connection followed a link"
