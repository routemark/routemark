"""The console redesign's server half (ROU-84, the founder's answers of 2026-09-30).

What the server adds for the new page, each a read and nothing written (Q-21):

- `/api/run/<id>`, one read-only document for one run's task, built by another
  module (`run_document.build`) and sent through the console's one door, behind
  the same Host, secret-cookie and GET-only checks as the four documents. A name
  that is not a run id, or a run there is no document for, is an ordinary 404.
- The page's two pictures, `/logo.png` and `/favicon.png`, served from the page's
  own folder as `image/png`.
- `runs[].kind` and `runs[].finishing` (b10's parked row 5: the post-run phase
  shown in `routemark runs` and the console).
- On `/api/attention`: the abandon command beside a credential finding, `whose`
  on the answer, branch-moved and skills commands, and the questions an ask
  folder holds past the ones Routemark reads, said (parked row A7).
- Parked rows A3 and C1 (a continuation that gave its work back carries nothing
  on) and A4 (the listen backlog).

Bounded waits are 60 seconds (AGENTS.md: under load, 5 is flaky).
"""

from __future__ import annotations

import json
import socket
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest

from routemark import asks, cli, console, progress, state

from test_console import (  # noqa: F401  (helpers and fixtures)
    HOSTILE,
    IN_PERSON,
    SECURITY,
    THE_CONTROLLERS,
    VISIBLE,
    a_machine_with_everything,
    ask,
    by_run,
    control_characters,
    delegated,
    ended,
    every_string,
    let_in,
    page,
    plant,
    rid,
    serving,
)
from test_discover import machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

REPO = Path(__file__).resolve().parents[1]
PICTURES = REPO / "docs" / "reviews" / "console-redesign-2026-09-30" / "prototype" / "page"
# A synthetic key of a shape the remover knows (the one test_console plants): never a real one.
PLANTED = "sk-" + "a1B2c3D4e5F6g7H8" * 2


# --- /api/run/<id> ------------------------------------------------------------------


def test_the_run_document_is_asked_of_run_document_build(monkeypatch):
    from routemark import run_document

    asked = []
    monkeypatch.setattr(run_document, "build", lambda run_id: asked.append(run_id) or {"run": run_id})
    assert console._run_document(rid(1)) == {"run": rid(1)}
    assert asked == [rid(1)]


def test_one_runs_document_leaves_by_the_one_door(serving, monkeypatch):
    asked = []

    def built(run_id):
        asked.append(run_id)
        return {"run": run_id, "project": "/p/" + HOSTILE, "attempts": [{"run": run_id, "checks": []}],
                "could_not_say": [f"a log said {PLANTED}"]}

    monkeypatch.setattr(console, "_run_document", built)
    cookie = let_in(serving)
    status, headers, body = ask(serving, f"/api/run/{rid(1)}", cookie=cookie)
    assert status == 200 and headers["Content-Type"] == "application/json; charset=utf-8"
    assert asked == [rid(1)]
    assert body == console.out(built(rid(1)))
    strings = list(every_string(json.loads(body)))
    assert [text for text in strings if control_characters(text)] == []
    assert any(VISIBLE in text for text in strings)
    assert PLANTED.encode() not in body, "the run document did not go through the remover"
    for name, value in SECURITY.items():
        assert headers.get_all(name) == [value], name


def test_the_run_document_is_behind_the_same_host_secret_and_get_checks(serving, monkeypatch):
    asked = []
    monkeypatch.setattr(console, "_run_document", lambda run_id: asked.append(run_id) or {"run": run_id})
    address = f"/api/run/{rid(1)}"
    assert ask(serving, address)[0] == 403, "served without the secret"
    cookie = let_in(serving)
    assert ask(serving, address, host="evil.example", cookie=cookie)[0] == 403
    assert ask(serving, address, cookie=f"{cookie}x")[0] == 403
    for method in ("POST", "PUT", "DELETE", "HEAD"):
        assert ask(serving, address, method=method, cookie=cookie)[0] == 405, method
    assert asked == [], "a refused request still built the document"
    assert ask(serving, address, cookie=cookie)[0] == 200


@pytest.mark.parametrize("name", ["nothing", "", rid(1) + "x", rid(1) + "/", rid(1) + "/attempts",
                                  "..%2F..%2Fetc", "../" + rid(1), rid(10).upper(), "%20" + rid(1),
                                  rid(1) + "%0A"])
def test_a_name_that_is_not_a_run_id_is_an_ordinary_404_and_builds_nothing(serving, monkeypatch, name):
    asked = []
    monkeypatch.setattr(console, "_run_document", lambda run_id: asked.append(run_id) or {"run": run_id})
    cookie = let_in(serving)
    status, headers, body = ask(serving, "/api/run/" + name, cookie=cookie)
    assert status == 404, name
    assert headers["Content-Type"] == "text/plain; charset=utf-8"
    assert b"{" not in body
    for header, value in SECURITY.items():
        assert headers.get_all(header) == [value], header
    assert asked == [], f"{name!r} reached the builder"


def test_a_run_with_no_document_is_an_ordinary_404(serving, monkeypatch):
    monkeypatch.setattr(console, "_run_document", lambda run_id: None)
    cookie = let_in(serving)
    status, headers, body = ask(serving, f"/api/run/{rid(1)}", cookie=cookie)
    assert (status, headers["Content-Type"], body) == (404, "text/plain; charset=utf-8", b"Not found.\n")


def test_a_run_document_that_cannot_be_built_is_a_plain_refusal_that_names_nothing(serving, monkeypatch):
    def breaks(run_id):
        raise ValueError(f"a record said {PLANTED}")

    monkeypatch.setattr(console, "_run_document", breaks)
    cookie = let_in(serving)
    status, headers, body = ask(serving, f"/api/run/{rid(1)}", cookie=cookie)
    assert status == 500 and headers["Content-Type"] == "text/plain; charset=utf-8"
    assert PLANTED.encode() not in body and b"a record said" not in body
    assert ask(serving, "/api/runs", cookie=cookie)[0] == 200


def test_the_placeholder_names_the_run_document_too():
    assert b"/api/run/" in console.PLACEHOLDER
    assert b"<script" not in console.PLACEHOLDER.lower()


# --- the page's two pictures ---------------------------------------------------------


@pytest.fixture
def pictured(machine, page):
    """The page's folder with the prototype's logo and favicon beside its three files, served."""
    for name in ("logo.png", "favicon.png"):
        (page / name).write_bytes((PICTURES / name).read_bytes())
    with console.start() as running:
        yield running


def test_the_logo_and_the_favicon_are_served_as_png_from_the_page_folder(pictured):
    assert ask(pictured, "/logo.png")[0] == 403, "a picture was served without the secret"
    cookie = let_in(pictured)
    for address, name in (("/logo.png", "logo.png"), ("/favicon.png", "favicon.png")):
        status, headers, body = ask(pictured, address, cookie=cookie)
        assert status == 200, address
        assert headers["Content-Type"] == "image/png", address
        assert body == (PICTURES / name).read_bytes(), address
        for header, value in SECURITY.items():
            assert headers.get_all(header) == [value], (address, header)


def test_a_page_with_no_pictures_answers_404_for_them_and_serves_the_rest(serving):
    cookie = let_in(serving)
    assert ask(serving, "/logo.png", cookie=cookie)[0] == 404
    assert ask(serving, "/favicon.png", cookie=cookie)[0] == 404
    assert ask(serving, "/", cookie=cookie)[0] == 200


# --- A4: the listen backlog ------------------------------------------------------------


def test_a_page_loads_requests_arriving_together_are_all_answered_never_reset(serving):
    """A page load now asks for about ten addresses at once. None is reset while the console is busy."""
    cookie = let_in(serving)
    serving._server.shutdown()  # it stops taking connections for a moment; its socket still listens
    waiting = []
    try:
        for _ in range(16):
            raw = socket.create_connection(("127.0.0.1", serving.port), timeout=60)
            waiting.append(raw)
            raw.sendall(f"GET /api/disk HTTP/1.0\r\nHost: 127.0.0.1:{serving.port}\r\nCookie: {cookie}\r\n\r\n"
                        .encode())
    finally:
        threading.Thread(target=serving._server.serve_forever, daemon=True).start()
    try:
        for raw in waiting:
            said = b""
            while chunk := raw.recv(65536):
                said += chunk
            assert said.startswith(b"HTTP/1.0 200 "), said[:80]
    finally:
        for raw in waiting:
            raw.close()


# --- /api/runs: kind and finishing -----------------------------------------------------


NOW = datetime(2026, 9, 24, 20, 10, tzinfo=timezone.utc)


def runs_json(capsys) -> dict:
    assert cli.main(["runs", "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def runs_text(capsys) -> str:
    assert cli.main(["runs"]) == 0
    return capsys.readouterr().out


def test_a_running_runs_kind_is_its_tasks_as_the_chains_first_attempt_recorded_it(machine, capsys):
    plant(rid(1), ended(task={"kind": "test scaffolding", "began": "2026-09-24T19:50:00+00:00"},
                        ended="2026-09-24T19:59:00+00:00"))
    plant(rid(2), delegated(after=rid(1), started="2026-09-24T20:01:00+00:00"))
    plant(rid(3), delegated(started="2026-09-24T20:02:00+00:00"))
    plant(rid(4), delegated(task={"kind": HOSTILE}, started="2026-09-24T20:03:00+00:00"))
    listed = {entry["run"]: entry for entry in runs_json(capsys)["runs"]}
    assert listed[rid(2)]["kind"] == "test scaffolding", "a continuation's task is its chain's"
    assert listed[rid(3)]["kind"] is None, "no kind was given: null, never a guess"
    assert listed[rid(4)]["kind"] == HOSTILE, "the document carries it as recorded; the door makes it text"
    assert console.DOCUMENTS["/api/runs"]()["runs"] == runs_json(capsys)["runs"]


def test_a_chain_that_loops_in_bad_records_gives_no_kind_and_does_not_hang(machine, capsys):
    plant(rid(1), delegated(after=rid(2), started="2026-09-24T20:01:00+00:00"))
    plant(rid(2), delegated(after=rid(1), started="2026-09-24T20:02:00+00:00"))
    listed = {entry["run"]: entry for entry in runs_json(capsys)["runs"]}
    assert listed[rid(1)]["kind"] is None and listed[rid(2)]["kind"] is None


def finishing_run(monkeypatch, alive) -> str:
    """A run whose harness ended at 20:05 and whose record has not ended: Routemark is checking the copy."""
    monkeypatch.setattr(progress, "_now", lambda: NOW)
    monkeypatch.setattr(progress, "_is_alive", lambda process: alive)
    plant(rid(1), delegated(harness_ended="2026-09-24T20:05:00+00:00", session="ses_1",
                            delegate_process={"pid": 1, "since": "x"}))
    plant(rid(2), delegated(started="2026-09-24T20:06:00+00:00"))
    return progress.finishing_said("opencode", {"harness_ended": "2026-09-24T20:05:00+00:00",
                                                "seconds": 300.0})


@pytest.mark.parametrize("alive", [True, None])
def test_the_post_run_phase_is_said_in_progresss_words_in_runs_and_the_console(machine, capsys, monkeypatch,
                                                                              alive):
    sentence = finishing_run(monkeypatch, alive)
    listed = {entry["run"]: entry for entry in runs_json(capsys)["runs"]}
    assert listed[rid(1)]["finishing"] == sentence
    assert listed[rid(2)]["finishing"] is None, "a run still working is not in Routemark's own phase"
    assert "Routemark has been finishing its own checks of the copy (the credential scans of what can merge and of what the harness said)" in sentence
    assert sentence in runs_text(capsys)
    served = {entry["run"]: entry for entry in console.DOCUMENTS["/api/runs"]()["runs"]}
    assert served[rid(1)]["finishing"] == sentence


def test_a_run_whose_process_is_gone_is_not_said_to_be_finishing(machine, capsys, monkeypatch):
    """The one liveness rule says the process doing the checks is not there: nobody is finishing anything."""
    sentence = finishing_run(monkeypatch, False)
    listed = {entry["run"]: entry for entry in runs_json(capsys)["runs"]}
    assert listed[rid(1)]["finishing"] is None
    assert sentence not in runs_text(capsys)


def test_a_direct_run_has_no_kind_of_finishing(machine, capsys):
    plant(rid(1), {"project": "/Users/me/proj", "started": "2026-09-24T12:00:00+00:00",
                   "task": {"kind": "a spike"}, "harness_ended": "2026-09-24T12:05:00+00:00",
                   "direct": {"controller": "claude-code", "began": "2026-09-24T12:00:00+00:00"}})
    (entry,) = runs_json(capsys)["runs"]
    assert entry["finishing"] is None
    assert entry["kind"] == "a spike"


# --- /api/attention: abandon beside a finding, whose on every command, A7 ------------------


def test_every_credential_finding_carries_the_abandon_command(machine, repo):
    a_machine_with_everything(machine, repo)
    found = console.attention()["credential_findings"]
    assert found, "nothing was looked at"
    for entry in found:
        assert entry["abandon_command"] == f"routemark abandon --run {entry['run']}", entry


def test_whose_is_on_the_answer_branch_moved_and_skills_commands(machine, repo):
    ids = a_machine_with_everything(machine, repo)
    (state.open_home() / "skills" / "shipped").mkdir(parents=True)
    told = console.attention()
    assert told["asking"] and told["branch_moved"] and told["skills"], "nothing was looked at"
    for entry in told["asking"] + told["branch_moved"]:
        assert entry["whose"] == THE_CONTROLLERS, entry
    assert told["skills"]["whose"] == THE_CONTROLLERS
    # A clearing stays the user's in person (test_console holds that list's rule).
    for entry in told["credential_findings"]:
        assert entry["whose"] == (IN_PERSON if "--clear-credential" in entry["command"] else THE_CONTROLLERS)
    assert ids["moved"] in {entry["run"] for entry in told["branch_moved"]}


def test_questions_past_the_ones_read_are_said_not_dropped(machine):
    run_id = rid(1)
    account = delegated()
    plant(run_id, account)
    (state.open_home() / "work").mkdir(exist_ok=True)
    folder = asks.made_for(run_id, {"run": run_id, **account})
    for number in range(1, asks.SHOWN + 2):
        (folder / str(number)).mkdir()
        (folder / str(number) / "question.txt").write_text(f"Question {number}?\n")
    (folder / "notes").mkdir()
    told = console.attention()
    assert len([entry for entry in told["asking"] if entry["run"] == run_id]) == asks.SHOWN
    said = [line for line in told["could_not_say"] if run_id in line]
    assert len(said) == 1, told["could_not_say"]
    assert "1 more numbered question" in said[0] and "1 other name" in said[0], said[0]


def test_a_folder_holding_only_what_is_read_says_nothing_more(machine):
    run_id = rid(1)
    account = delegated()
    plant(run_id, account)
    (state.open_home() / "work").mkdir(exist_ok=True)
    folder = asks.made_for(run_id, {"run": run_id, **account})
    (folder / "1").mkdir()
    (folder / "1" / "question.txt").write_text("Which?\n")
    assert [line for line in console.attention()["could_not_say"] if run_id in line] == []


# --- A3 and C1: a continuation that gave its work back carries nothing on -------------------


def test_a_continuation_that_gave_its_work_back_carries_nothing_on(machine):
    plant(rid(1), ended(ended="2026-09-24T13:00:00+00:00"))
    plant(rid(2), ended(after=rid(1), started="2026-09-24T13:10:00+00:00", ended="2026-09-24T13:20:00+00:00",
                        abandoned={"at": "2026-09-24T13:30:00+00:00"},
                        reclaimed={"at": "2026-09-24T13:30:01+00:00"}))
    found = by_run(console.attention()["finished"])
    assert found[rid(1)]["carried_on_by"] is None
    assert found[rid(1)]["next"] == f"routemark judge --run {rid(1)}"


def test_a_continuation_that_did_no_work_carries_nothing_on(machine):
    plant(rid(1), ended(ended="2026-09-24T13:00:00+00:00"))
    plant(rid(2), delegated(after=rid(1), started="2026-09-24T13:10:00+00:00",
                            ended="2026-09-24T13:11:00+00:00", exit_code=1))
    found = by_run(console.attention()["finished"])
    assert found[rid(1)]["carried_on_by"] is None
    assert found[rid(1)]["next"] == f"routemark judge --run {rid(1)}"


def test_a_continuation_that_holds_the_work_still_carries_it_on(machine):
    plant(rid(1), ended(ended="2026-09-24T13:00:00+00:00"))
    plant(rid(2), delegated(after=rid(1), started="2026-09-24T13:10:00+00:00"))
    found = by_run(console.attention()["finished"])
    assert found[rid(1)]["carried_on_by"] == rid(2) and found[rid(1)]["next"] is None
