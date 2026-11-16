"""CON-1, decision 5 of the console redesign (2026-09-30): the read-only document for one run's task.

The founder's words: "/api/run/<id>, built from that chain's records and sent
through the console's one door (credentials redacted, control characters made
visible): each attempt's start, end, exit code, working time and steps,
questions asked, judgement (checks, credential findings), review (verdict,
reviewer, findings count), the Controller's attribution, the delegate's usage,
and the merge. Command output, never written to a record (Q-21); no new stop; a
run that does not exist is an ordinary 404."

`run_document.build` is the one builder; the console serves what it hands back
through `console.out`. The chain is made the way a user makes one: delegated to
the fake harness, judged, reviewed, carried on, merged or abandoned. Records are
planted only where a test is about a record nobody's Routemark would write (a
loop, a link that is not a run id, an unreadable record).

Bounded waits are 60 seconds (AGENTS.md: under load, 5 is flaky).
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from routemark import console, harnesses, judge, merge as merge_module, run_document, state
from test_delegate import again, go, ready, wait_until  # noqa: F401  (fixture)
from test_discover import machine  # noqa: F401  (fixture)
from test_merge import git, merged
from test_project import repo  # noqa: F401  (fixture)

REVIEWER_HARNESS, REVIEWER_MODEL = "opencode", "fake-reviewing-model"
BEGAN, ESTIMATE, KIND, CONTROLLER = "2026-09-30T08:00:00+00:00", 5000, "greeting", "claude-code"
# What the fake harness reports for one attempt (tests/fakes/bin/opencode): input 123, output 45,
# reasoning 0, cache read 600, write 70, and a total of exactly those, so reasoning is inside output.
ONE_ATTEMPT = {"moved": 123 + 45, "cache_read": 600, "input": 123, "output": 45, "reasoning": 0}
ATTEMPT_KEYS = {"run", "after", "started", "ended", "exit_code", "seconds", "steps", "resumed", "did_work",
                "asked", "questions", "judged", "checks", "credential_findings", "review", "attributed",
                "delegate_usage"}
DOCUMENT_KEYS = {"run", "task_run", "project", "kind", "controller", "harness", "provider", "model",
                 "tokens_moved_to_delegate", "controller_estimate", "read_command", "read_command_gone", "merge",
                 "attempts", "could_not_say"}


def quiet(_line) -> None:
    pass


def reviewed(run_id: str, verdict: str, findings=()) -> dict:
    found = judge.capture(run_id, say=quiet)
    judge.record_verdict(run_id, verdict, None, [{"text": text, "blocking": blocking} for text, blocking in findings],
                         tree=found["tree"], say=quiet, harness=REVIEWER_HARNESS, model=REVIEWER_MODEL)
    return found


@pytest.fixture
def task(ready):
    """A task of two attempts: the first judged and failed by its review, the second carried on from it,
    judged, passed with a finding, and merged with that finding accepted. Project checks and a hidden one.
    The second project check exits 3 on every result, so the merge accepts it too, with a reason
    (MERGE-2 as reworded on 2026-10-08: until then a merge read the review only)."""
    machine, repo = ready
    text = (repo / "routemark.toml").read_text().replace("commands = []",
                                                         'commands = ["test -f README.md", "exit 3"]')
    (repo / "routemark.toml").write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "checks")
    hidden = machine / "hidden.toml"
    hidden.write_text('commands = ["test -f delegate-output.txt"]\n')
    first, _ = go(ready, hidden=hidden, began=BEGAN, estimate=str(ESTIMATE), kind=KIND, controller=CONTROLLER)
    reviewed(first["run"], "fail", [("the greeting is not capitalised", True)])
    second, _ = again(ready, first)
    reviewed(second["run"], "pass-with-findings", [("no test for the empty name", False)])
    merged(second["run"], accept=[(1, "it cannot be empty here")],
           accept_check=[(2, "it exits 3 on every result; it is here to show a check that did not pass")])
    return {"machine": machine, "repo": repo, "first": first["run"], "second": second["run"]}


def record(machine: Path, run_id: str) -> dict:
    return json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())


def plant(run_id: str, account: dict) -> Path:
    """A run record under the pretend home, the home made and marked by Routemark's own code."""
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, **account}))
    return where


def rid(n: int) -> str:
    return f"20260930T{100000 + n:06d}-{n:06x}"


def every_string(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from every_string(inner)
    elif isinstance(value, (list, tuple)):
        for inner in value:
            yield from every_string(inner)


# --- the whole document, from a real chain -----------------------------------------


def test_a_merged_task_of_two_attempts_is_every_field_of_the_contract(task):
    machine, first, second = task["machine"], task["first"], task["second"]
    kept_first, kept_second = record(machine, first), record(machine, second)
    told = run_document.build(second)

    assert told is not None
    assert set(told) == DOCUMENT_KEYS
    assert told["run"] == second and told["task_run"] == first
    assert told["project"] == kept_second["project"]
    assert told["kind"] == KIND and told["controller"] == CONTROLLER
    assert (told["harness"], told["provider"], told["model"]) == ("opencode", "fakeprovider", "fake-model")
    # MEAS-7's figures for the task, as the report figures them: the delegate's input and output over
    # both attempts, and the Controller's own estimate, a recorded fact the page shows in no line.
    assert told["tokens_moved_to_delegate"] == 2 * (123 + 45)
    assert told["controller_estimate"] == ESTIMATE
    assert told["read_command"] == harnesses.opencode.read_command(kept_second["session"])
    # The branch the merge went to is the one the repository's own `git init` made: `main` on macOS,
    # `master` where git's default is still that (Debian's, in the Linux suite).
    assert told["merge"] == {"at": kept_second["merge"]["at"], "commit": kept_second["merge"]["commit"],
                             "branch": git(task["repo"], "symbolic-ref", "HEAD"), "accepted": 1}
    assert told["could_not_say"] == []

    one, two = told["attempts"]
    assert set(one) == ATTEMPT_KEYS and set(two) == ATTEMPT_KEYS
    assert (one["run"], one["after"], one["resumed"]) == (first, None, False)
    assert (two["run"], two["after"], two["resumed"]) == (second, first, True)
    for attempt, kept in ((one, kept_first), (two, kept_second)):
        assert attempt["started"] == kept["started"] and attempt["ended"] == kept["ended"]
        assert attempt["exit_code"] == 0 and attempt["seconds"] == kept["seconds"] and attempt["steps"] == 1
        assert attempt["did_work"] is True
        assert attempt["asked"] == [] and attempt["questions"] == []
        assert attempt["judged"] == kept["judgement"]["judged"]
        assert attempt["checks"] == [{"name": "test -f README.md", "exit_code": 0},
                                     {"name": "exit 3", "exit_code": 3},
                                     {"name": "test -f delegate-output.txt", "exit_code": 0}]
        assert attempt["credential_findings"] == 0
        assert attempt["attributed"] is None
        assert attempt["delegate_usage"] == ONE_ATTEMPT
    assert one["review"] == {"verdict": "fail", "harness": REVIEWER_HARNESS, "model": REVIEWER_MODEL,
                             "findings": 1, "recorded": kept_first["review"]["recorded"]}
    assert two["review"] == {"verdict": "pass-with-findings", "harness": REVIEWER_HARNESS,
                             "model": REVIEWER_MODEL, "findings": 1, "recorded": kept_second["review"]["recorded"]}


def test_a_merged_sandboxed_runs_document_has_no_read_command_and_says_the_record_went_with_the_box(task):
    """The page reads the rule `progress` reads (the speed round's row 3, closed by the founder's 4 B of
    2026-10-14): once a merge has taken a sandboxed run's working area back, the harness's own record of the
    session went with it, so the run's document carries no command and the sentence `progress` says in its place
    (`progress.read_command_of`, the one rule; the review of the round found the page still handing out the command)."""
    from routemark import progress, sandbox, stop

    machine, second = task["machine"], task["second"]
    assert record(machine, second).get("reclaimed"), "the merge took the working area back"
    (machine / "state" / "runs" / second / sandbox.PROFILE).write_text("(version 1)\n")  # sandboxed, by its record

    told = run_document.build(second)
    assert told is not None and set(told) == DOCUMENT_KEYS
    assert told["read_command"] is None
    assert told["read_command_gone"] == ("opencode's own record of that session went with the working area, so "
                                         "there is no command to read it."), told["read_command_gone"]
    assert stop.over_already(second, record(machine, second)) not in told["read_command_gone"]
    assert told["read_command_gone"] == progress.read(second)["read_command_gone"]
    # An open run's document after a merge keeps its command: the session lives in the user's own home.
    (machine / "state" / "runs" / second / sandbox.PROFILE).unlink()
    told = run_document.build(second)
    assert told["read_command"] == harnesses.opencode.read_command(record(machine, second)["session"])
    assert told["read_command_gone"] is None


def test_asked_about_the_first_attempt_it_is_the_same_task_seen_from_that_run(task):
    machine, first, second = task["machine"], task["first"], task["second"]
    told = run_document.build(first)
    assert told["run"] == first and told["task_run"] == first
    assert [attempt["run"] for attempt in told["attempts"]] == [first, second], \
        "the attempt that carried it on is part of the same task"
    assert told["read_command"] == harnesses.opencode.read_command(record(machine, first)["session"])
    assert told["merge"]["commit"] == record(machine, second)["merge"]["commit"]
    assert told["tokens_moved_to_delegate"] == 2 * (123 + 45)


def test_building_it_writes_nothing_and_prints_nothing(task, capsys):
    home = task["machine"] / "state"
    before = {path: path.read_bytes() for path in home.rglob("*") if path.is_file()}
    run_document.build(task["second"])
    run_document.build(task["first"])
    after = {path: path.read_bytes() for path in home.rglob("*") if path.is_file()}
    assert after == before, "a record, or anything else in the home, changed (Q-21: command output only)"
    assert capsys.readouterr() == ("", ""), "the module printed: the console's `out` is the one door"


def test_it_goes_through_the_consoles_one_door(task):
    body = json.loads(console.out(run_document.build(task["second"])))
    assert body["run"] == task["second"] and len(body["attempts"]) == 2


def test_an_abandoned_task_has_no_merge_and_no_figures(ready):
    machine, _ = ready
    account, _ = go(ready, began=BEGAN, estimate=str(ESTIMATE))
    merge_module.abandon(account["run"], say=quiet)
    told = run_document.build(account["run"])
    assert told["merge"] is None
    assert told["tokens_moved_to_delegate"] is None and told["controller_estimate"] is None, \
        "MEAS-7 shows a figure only for a task that merged"
    (only,) = told["attempts"]
    assert only["run"] == account["run"] and only["judged"] is None and only["checks"] == []
    assert only["review"] is None and only["credential_findings"] is None
    assert told["kind"] is None and told["controller"] is None


def test_a_run_still_going_is_read_as_it_goes_with_its_question(ready):
    """Still running, and waiting on an answer to a question it asked through its ask folder."""
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("ask=Which file should the greeting go in?\naskwait=60\n")
    results: list = []
    worker = threading.Thread(target=lambda: results.append(go(ready)))
    worker.start()
    runs_dir = machine / "state" / "runs"
    try:
        def asking() -> dict | None:
            ids = sorted(path.name for path in runs_dir.iterdir()) if runs_dir.is_dir() else []
            told = run_document.build(ids[0]) if ids else None
            return told if told and told["attempts"][0]["questions"] else None

        assert wait_until(lambda: asking() is not None, 60), "the running run's question never showed"
        told = asking()
        (going,) = told["attempts"]
        assert going["ended"] is None and going["exit_code"] is None and going["seconds"] is None
        assert going["judged"] is None and going["review"] is None and going["checks"] == []
        # Read off the harness's own events as they arrive (`progress.read`): it has opened a session.
        assert going["did_work"] is True
        (question,) = going["questions"]
        assert set(question) == {"number", "at"} and question["number"] == 1, \
            "a question's words are not in the document: `routemark progress` says them"
        assert told["merge"] is None
    finally:
        for folder in (machine / "state" / "work").glob("*.ask/1"):
            (folder / "answer.txt").write_text("hello.py\n")
        worker.join(60)
    assert results, "the delegation did not finish once answered"
    ended = run_document.build(results[0][0]["run"])
    (question,) = ended["attempts"][0]["questions"]
    assert set(question) == {"number", "at", "answered_at"}


# --- ids: from the address, and from records -----------------------------------


@pytest.mark.parametrize("asked", [
    "../decoy", "..", "/", "decoy", "", " ", "runs/../decoy",
    "20260930T100001-000001/../../decoy", "20260930T100001-000001/", "/20260930T100001-000001",
    "%2e%2e%2fdecoy", "..%2Fdecoy", "20260930T100001-000001\n", "20260930T100001-00000G",
    "20260930T100001-000001%00", None, 20260930, ["20260930T100001-000001"],
])
def test_a_malformed_id_is_none_and_no_path_is_ever_looked_at(machine, monkeypatch, asked):
    plant(rid(1), {"project": "/Users/me/proj", "harness": "opencode", "started": BEGAN})
    home = state.open_home()
    decoy = home / "decoy"
    decoy.mkdir()
    (decoy / "run.json").write_text(json.dumps({"run": "decoy", "project": "DECOY-SENTINEL"}))
    looked: list = []
    monkeypatch.setattr(state, "existing_home", lambda: looked.append("home") or home)
    monkeypatch.setattr(state, "home", lambda: looked.append("home") or home)
    assert run_document.build(asked) is None
    assert looked == [], "the state home was asked for before the id was checked"


def test_the_path_of_a_real_record_is_not_a_run_id(machine):
    where = plant(rid(1), {"project": "/Users/me/proj", "harness": "opencode", "started": BEGAN})
    assert run_document.build(rid(1)) is not None
    for asked in (str(where), str(where / "run.json"), f"runs/{rid(1)}", f"./{rid(1)}"):
        assert run_document.build(asked) is None


def test_a_run_with_no_record_and_a_machine_with_no_home_are_none(machine):
    assert run_document.build(rid(9)) is None
    assert not (machine / "state").exists(), "asking made the state home"
    state.open_home()
    assert run_document.build(rid(9)) is None


def test_an_after_that_is_not_a_run_id_is_never_a_path(machine):
    home = state.open_home()
    decoy = home / "decoy"
    decoy.mkdir()
    (decoy / "run.json").write_text(json.dumps({"run": "decoy", "project": "DECOY-SENTINEL",
                                                "harness": "DECOY-SENTINEL"}))
    for n, after in ((1, "../decoy"), (2, str(decoy)), (3, 12345), (4, [rid(1)]), (5, {"run": rid(1)})):
        plant(rid(n), {"project": "/Users/me/proj", "harness": "opencode", "started": BEGAN, "after": after})
        told = run_document.build(rid(n))
        assert [attempt["run"] for attempt in told["attempts"]] == [rid(n)]
        assert told["task_run"] == rid(n)
        assert not any("DECOY-SENTINEL" in text for text in every_string(told))
        assert told["could_not_say"], f"an `after` of {after!r} that leads nowhere was not said"
        if not isinstance(after, str):
            assert any("not a run id" in line for line in told["could_not_say"]), told["could_not_say"]


def test_a_loop_in_the_records_is_walked_once_and_said(machine):
    plant(rid(1), {"project": "/p", "harness": "opencode", "started": BEGAN, "after": rid(2)})
    plant(rid(2), {"project": "/p", "harness": "opencode", "started": BEGAN, "after": rid(1)})
    told = run_document.build(rid(1))
    assert sorted(attempt["run"] for attempt in told["attempts"]) == [rid(1), rid(2)]
    assert told["could_not_say"], "a loop in the chain was not said"


def test_an_unreadable_record_in_the_chain_is_said_and_the_rest_is_built(machine):
    plant(rid(1), {"project": "/p", "harness": "opencode", "started": BEGAN})
    broken = plant(rid(2), {})
    (broken / "run.json").write_text("{ not json")
    plant(rid(3), {"project": "/p", "harness": "opencode", "provider": "p", "model": "m", "started": BEGAN,
                   "after": rid(2), "ended": BEGAN, "exit_code": 0, "session": "ses_1"})
    told = run_document.build(rid(3))
    assert [attempt["run"] for attempt in told["attempts"]] == [rid(3)]
    assert told["model"] == "m" and told["attempts"][0]["did_work"] is True
    assert told["could_not_say"], "the record that could not be read was not said"
    assert run_document.build(rid(2)) is None, "a run whose own record cannot be read has no document"


def test_a_record_that_is_not_text_is_none_never_an_error(machine):
    """Never raises: a run.json of bytes that are not UTF-8 is no document, as unreadable JSON is."""
    broken = plant(rid(1), {})
    (broken / "run.json").write_bytes(b'{"project": "\xff\xfe"}')
    assert run_document.build(rid(1)) is None


def test_a_later_attempt_is_followed_by_its_after_to_the_newest_that_names_it(machine):
    plant(rid(1), {"project": "/p", "harness": "opencode", "started": BEGAN})
    plant(rid(2), {"project": "/p", "harness": "opencode", "started": BEGAN, "after": rid(1)})
    plant(rid(3), {"project": "/p", "harness": "opencode", "started": BEGAN, "after": rid(2)})
    plant(rid(4), {"project": "/p", "started": BEGAN, "direct": {"controller": "c", "began": BEGAN}})
    told = run_document.build(rid(2))
    assert [attempt["run"] for attempt in told["attempts"]] == [rid(1), rid(2), rid(3)]
    assert [attempt["after"] for attempt in told["attempts"]] == [None, rid(1), rid(2)]


# --- nothing that a record did not say ---------------------------------------------


def test_it_states_what_the_records_say_and_names_no_cause(machine):
    """Routemark states; the Controller concludes (FIX-2, FIX-6, `docs/decisions/who-concludes.md`)."""
    plant(rid(1), {"project": "/p", "harness": "opencode", "provider": "p", "model": "m", "started": BEGAN,
                   "ended": "2026-09-30T08:10:00+00:00", "exit_code": 1, "seconds": 12.5,
                   "session": "ses_1", "usage": {"input": 10, "output": 5, "steps": 3},
                   "diagnosis": "NOT-LOGGED-IN-SENTINEL", "harness_error": "HARNESS-SENTINEL",
                   "asked": [{"at": "2026-09-30T08:05:00+00:00", "tool": "bash", "question": "rm -rf?"}],
                   "questions": [{"number": 1, "at": "2026-09-30T08:06:00+00:00", "question": "Q-SENTINEL",
                                  "answered_at": "2026-09-30T08:07:00+00:00", "answer": "A-SENTINEL"}]})
    plant(rid(2), {"project": "/p", "harness": "opencode", "provider": "p", "model": "m", "started": BEGAN,
                   "ended": BEGAN, "exit_code": 1, "attribution": "environment",
                   "attributed": {"by": "the Controller", "why": "the quota ran out", "at": BEGAN}})
    unattributed = run_document.build(rid(1))
    (attempt,) = unattributed["attempts"]
    assert attempt["attributed"] is None, "nobody attributed it, so nothing is said of whose it was"
    assert attempt["exit_code"] == 1 and attempt["seconds"] == 12.5 and attempt["steps"] == 3
    assert attempt["asked"] == [{"at": "2026-09-30T08:05:00+00:00", "tool": "bash"}]
    assert attempt["questions"] == [{"number": 1, "at": "2026-09-30T08:06:00+00:00",
                                     "answered_at": "2026-09-30T08:07:00+00:00"}]
    assert attempt["delegate_usage"] == {"moved": 15, "cache_read": None, "input": 10, "output": 5,
                                         "reasoning": None}
    words = list(every_string(unattributed))
    for sentinel in ("NOT-LOGGED-IN-SENTINEL", "HARNESS-SENTINEL", "Q-SENTINEL", "A-SENTINEL"):
        assert not any(sentinel in text for text in words), f"{sentinel} reached the document"
    for key in ("diagnosis", "cause", "failed", "whose"):
        assert key not in attempt and key not in unattributed

    (attributed,) = run_document.build(rid(2))["attempts"]
    assert attributed["attributed"] == {"whose": "environment", "why": "the quota ran out",
                                        "by": "the Controller"}


def test_a_field_of_the_wrong_shape_is_left_out_not_guessed(machine):
    plant(rid(1), {"project": ["/p"], "harness": 7, "started": 3, "ended": {"x": 1}, "exit_code": True,
                   "seconds": "long", "usage": "lots", "asked": "yes", "resumed": "yes",
                   "judgement": {"checks": "all", "hidden_checks": [7, {"command": 9, "exit_code": "0"}],
                                 "credential_scan": "clean", "judged": 5},
                   "merge": {"at": 1, "commit": None, "branch": [], "accepted": "all"}})
    told = run_document.build(rid(1))
    assert told["project"] is None and told["harness"] is None
    (attempt,) = told["attempts"]
    assert attempt["started"] is None and attempt["ended"] is None and attempt["exit_code"] is None
    assert attempt["seconds"] is None and attempt["steps"] is None and attempt["resumed"] is False
    assert attempt["asked"] == [] and attempt["delegate_usage"] is None
    assert attempt["checks"] == [{"name": None, "exit_code": None}]
    assert attempt["credential_findings"] is None and attempt["judged"] is None
    assert told["merge"] == {"at": None, "commit": None, "branch": None, "accepted": None}
