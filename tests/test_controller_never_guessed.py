"""The Controller of a run, and what it spent, are never guessed (the founder's decision A, 2026-09-24).

Routemark concludes only what it can enforce or measure exactly. Which
Controller started a run is known when the Controller SAYS it
(`--controller`); a session file that happens to be the one written most
recently says nothing about who started this run, and a Workflow agent was
once charged its parent session's tokens that way, "complete". So a run that
was not told records its Controller as not recorded, and a cost that cannot be
told apart from another session's is "not read", with why.

The pretend machine keeps its own HOME, and Claude Code's session layout is
spelt here rather than asked of the product.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from routemark import cli, measure, project, state
from test_delegate import go, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

UTC = timezone.utc


def a_claude_code_session(home: Path, directory: Path, entries=(), name="a-session") -> Path:
    """A Claude Code transcript recorded against `directory`, under the pretend HOME."""
    slug = "".join("-" if ch in "/." else ch for ch in str(Path(directory).resolve()))
    where = home / ".claude" / "projects" / slug
    where.mkdir(parents=True, exist_ok=True)
    lines = [{"type": "user", "sessionId": name, "cwd": str(Path(directory).resolve())}]
    for number, (at, tokens) in enumerate(entries, start=1):
        lines.append({"type": "assistant", "sessionId": name, "timestamp": at.isoformat(),
                      "message": {"id": f"{name}-{number}",
                                  "usage": {"input_tokens": tokens, "output_tokens": tokens}}})
    path = where / f"{name}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def _record(run_id: str) -> dict:
    return json.loads((state.open_home() / "runs" / run_id / "run.json").read_text())


# --- 3. which Controller started a run ----------------------------------------


def test_a_delegation_not_told_its_controller_records_it_as_not_recorded(ready):
    machine, repo = ready
    a_claude_code_session(machine, repo)  # the machine HAS a Controller's session for this project

    account, _ = go(ready)

    assert "controller" in account
    assert account["controller"] is None, \
        f"the Controller was guessed from a session file: {account['controller']!r}"


def test_direct_work_not_told_its_controller_records_it_as_not_recorded(machine, repo):
    project.create(repo)
    a_claude_code_session(machine, repo)

    account = measure.begin(repo, say=lambda _line: None)

    assert _record(account["run"])["direct"]["controller"] is None, \
        "the Controller of direct work was guessed from a session file"


def test_runs_says_not_recorded_for_a_run_that_was_not_told(machine, repo, capsys):
    project.create(repo)
    a_claude_code_session(machine, repo)
    measure.begin(repo, say=lambda _line: None)

    assert cli.main(["runs", "--json"]) == 0
    (one,) = json.loads(capsys.readouterr().out)["runs"]
    assert one["controller"] == "not recorded", one


def test_direct_begin_records_the_controller_it_is_told(machine, repo, capsys):
    project.create(repo)

    assert cli.main(["direct", "begin", "--project", str(repo), "--controller", "codex", "--json"]) == 0
    account = json.loads(capsys.readouterr().out)

    assert _record(account["run"])["direct"]["controller"] == "codex"
    assert cli.main(["runs", "--json"]) == 0
    (one,) = json.loads(capsys.readouterr().out)["runs"]
    assert one["controller"] == "codex"


def test_a_controller_name_given_to_direct_begin_goes_through_the_remover(machine, repo):
    project.create(repo)
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here so no literal sits in the repository

    account = measure.begin(repo, say=lambda _line: None, controller=key)

    assert key not in json.dumps(_record(account["run"]))


def test_a_controller_that_was_not_recorded_is_said_to_be_that():
    assert "not recorded" in measure.named(None)


# --- 4. what the Controller spent ----------------------------------------------
#
# The rounds 2 and 3 dogfood: a Workflow agent worked in a worktree under the
# main checkout, Claude Code kept no session for the worktree itself, and the
# reading took the PARENT session recorded against the checkout above it,
# 4,139 tokens, "complete". A session that cannot be told apart from another
# one by what the Controller said is not read, and the note says why.

START = datetime.now(UTC) - timedelta(minutes=30)
END = datetime.now(UTC)
INSIDE = START + timedelta(minutes=10)
BEFORE = START - timedelta(hours=2)


def a_codex_session(home: Path, directory: Path, before: int, after: int, name="rollout") -> Path:
    """A Codex rollout recorded against `directory`: its running total before the window, then after."""
    day = home / ".codex" / "sessions" / "2026" / "01" / "01"
    day.mkdir(parents=True, exist_ok=True)
    lines = [{"type": "session_meta", "timestamp": BEFORE.isoformat(), "ordinal": 0,
              "payload": {"session_id": name, "cwd": str(Path(directory).resolve())}}]
    for number, (at, total) in enumerate(((BEFORE, before), (INSIDE, after)), start=1):
        lines.append({"type": "token_usage_record", "timestamp": at.isoformat(), "ordinal": number,
                      "payload": {"thread_id": "t1", "thread_token_usage": {
                          "input_tokens": total, "output_tokens": total}}})
    path = day / f"rollout-2026-01-01T00-00-00-{name}.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def _spent(project_root: Path, told=None) -> dict:
    """What the Controller spent over the window, read the way a merge reads it."""
    given = {} if told is None else {"told": told}
    return measure._controller(project_root, START.isoformat(), END.isoformat(), **given)


def test_a_session_kept_only_for_a_folder_above_the_project_is_not_read(machine, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    checkout = machine / "checkout"
    worktree = checkout / ".claude" / "worktrees" / "wf_run-1"
    worktree.mkdir(parents=True)
    a_claude_code_session(machine, checkout, [(INSIDE, 2_000)], name="the-parent")

    part = _spent(worktree)

    assert part["tokens"] is None and part["complete"] is False, \
        f"a session kept for the folder above was charged as this task's: {part}"
    said = " ".join(part["notes"])
    assert str(checkout.resolve()) in said and "not read" in said, said


def test_two_sessions_that_both_spent_in_the_window_are_not_read(machine, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    project_root = machine / "project"
    project_root.mkdir()
    a_claude_code_session(machine, project_root, [(INSIDE, 100)], name="one")
    a_claude_code_session(machine, project_root, [(INSIDE, 300)], name="two")

    part = _spent(project_root)

    assert part["tokens"] is None and part["complete"] is False, \
        f"one of two sessions that spent in the window was charged: {part}"
    assert "not read" in " ".join(part["notes"])


def test_the_one_session_that_spent_in_the_window_is_read(machine, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    project_root = machine / "project"
    project_root.mkdir()
    a_claude_code_session(machine, project_root, [(INSIDE, 100)], name="worked")
    a_claude_code_session(machine, project_root, [(BEFORE, 900)], name="earlier")

    part = _spent(project_root)

    assert part["name"] == "claude-code" and part["tokens"] == 200 and part["complete"] is True, part


def test_two_controllers_that_both_spent_are_read_only_as_the_one_the_run_was_told(
        machine, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    project_root = machine / "project"
    project_root.mkdir()
    a_claude_code_session(machine, project_root, [(INSIDE, 1)])
    a_codex_session(machine, project_root, before=0, after=350)

    assert _spent(project_root)["tokens"] is None, "one of two Controllers that spent was picked"
    told = _spent(project_root, told="codex")
    assert told["name"] == "codex" and told["tokens"] == 700, told
