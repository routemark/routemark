"""`routemark report` shows the Controller's own usage per merged task, named by the Controller it was read
from, beside a measured baseline (MEAS-7).

MEAS-7 as the founder reworded it on 2026-10-01 (ROU-87, headline C, then the walks, A): "The economics are
shown as the Controller's own usage per merged task, named by the Controller it was read from ...
Beside it stands only something measured and dated: the same figure over the Controller's own
direct work on this machine (Q-17) ... with how many tasks it rests on and the date of the latest.
Where the session is gone ... the figure is absent and says so;
nothing is estimated in its place and nothing is netted. The tokens the delegate spent on the task
... are shown as the delegate's, with the Controller's estimate beside them as today, and set against
nothing."

`report()` carries `measure.claude_usage` under `claude_usage`, over the same records as the rest
of the report, and `said` puts it first after the counts. Everything here is SYNTHETIC: run records
written into a throwaway state home, and Controller sessions written under a throwaway HOME, where
Claude Code and Codex keep them. Nothing reads the real `~/.claude` or `~/.routemark`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import measure, report, state  # noqa: E402

A1, A2 = "20260929T100000-aaaaaa", "20260929T101500-aaaaab"
B1 = "20260929T100500-bbbbbb"
C1 = "20260929T104100-cccccc"
D1 = "20260929T105000-dddddd"
E1 = "20260929T090000-eeeeee"

SYNTHETIC_KEY = "sk-ant-api03-" + "C" * 80
OPUS = "claude-opus-5-5"


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A HOME and a state home of the test's own; the state home made the way Routemark makes it."""
    user = tmp_path / "user"
    user.mkdir()
    monkeypatch.setenv("HOME", str(user))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    state.open_home()
    return user


def _keep(records: dict, runs: Path | None = None) -> None:
    runs = runs or state.home() / "runs"
    for run_id, record in records.items():
        (runs / run_id).mkdir(parents=True)
        (runs / run_id / "run.json").write_text(json.dumps(record))


def _turn(message_id, at, *, output=0, write=0, read=0, model=OPUS):
    return {"type": "assistant", "sessionId": "s-1", "timestamp": at,
            "message": {"id": message_id, "model": model, "content": [{"type": "text", "text": "ok"}],
                        "usage": {"input_tokens": 0, "output_tokens": output,
                                  "cache_creation_input_tokens": write, "cache_read_input_tokens": read}}}


def _session(home: Path, *turns, name="s-1.jsonl") -> Path:
    folder = home / ".claude" / "projects" / "-p"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": "2026-09-29T09:00:00.000Z",
              "message": {"role": "user", "content": "go"}}, *turns]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _attempt(run_id, started, *, began=None, after=None, merged=None, abandoned=None, session=None,
             project="/p", name="claude-code"):
    record = {"run": run_id, "project": project, "started": started, "ended": started,
              "harness": "opencode", "provider": "a-provider", "model": "a-model", "exit_code": 0,
              "usage": {"input": 300, "output": 20, "cache": {"read": 900, "write": 0}},
              "contract": {"task": f"The task of {run_id}.", "scope": ["a/"], "acceptance": ["it works"]}}
    if began:
        record["task"] = {"began": began, "estimate_tokens": 1000}
    if after:
        record["after"] = after
    if merged:
        record["merge"] = {"at": merged, "commit": "0" * 40, "branch": "refs/heads/main"}
    if abandoned:
        record["abandoned"] = {"at": abandoned}
    if merged or abandoned:
        record["cost"] = {"controller": {"name": name, "session": str(session) if session else None},
                          "delegate": {"usage": record["usage"], "attempts": 1, "reported": 1, "notes": []},
                          "notes": []}
        if began:
            record["cost"]["estimate_tokens"] = 1000
    return record


def _direct(run_id, began, ended, session, project="/p"):
    return {"run": run_id, "project": project, "started": began,
            "direct": {"controller": "claude-code", "began": began}, "ended": ended,
            "cost": {"controller": {"name": "claude-code", "session": str(session)}, "delegate": None,
                     "notes": []}}


def _two_merged_and_a_direct_run(home):
    """Two merged chains (one of two attempts), an abandoned task and a direct run, in one session."""
    session = _session(
        home,
        _turn("m1", "2026-09-29T10:10:00.000Z", output=100),  # A's and B's windows: split
        _turn("m2", "2026-09-29T10:35:00.000Z", output=30),   # B's alone
        _turn("m3", "2026-09-29T10:43:00.000Z", output=8),    # the abandoned task's alone
        _turn("m4", "2026-09-29T10:55:00.000Z", output=20, read=700),  # the direct run's
        _turn("m5", "2026-09-29T11:30:00.000Z", output=999),  # outside every window
    )
    records = {
        A1: _attempt(A1, "2026-09-29T10:00:00+00:00", began="2026-09-29T09:59:30+00:00"),
        A2: _attempt(A2, "2026-09-29T10:15:00+00:00", after=A1, merged="2026-09-29T10:30:00+00:00",
                     session=session),
        B1: _attempt(B1, "2026-09-29T10:05:00+00:00", began="2026-09-29T10:04:50+00:00",
                     merged="2026-09-29T10:40:00+00:00", session=session),
        C1: _attempt(C1, "2026-09-29T10:41:00+00:00", abandoned="2026-09-29T10:45:00+00:00", session=session),
        D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session),
    }
    _keep(records)
    return session, records


def _said(told=None) -> str:
    return "\n".join(report.said(told if told is not None else report.report()))


def _head_at(lines: list[str]) -> int:
    # Named by the Controller it was read from since the sweep's item 7: "Claude's", "Codex's", "Your ...".
    return next(n for n, line in enumerate(lines) if " own cost of delegating per merged task" in line)


def _headline(text: str) -> str:
    """The headline's line and the indented lines that qualify it beneath (one line until the sweep)."""
    lines = text.splitlines()
    head = _head_at(lines)
    end = next((n for n in range(head + 1, len(lines)) if not lines[n].startswith("  ")), len(lines))
    return "\n".join(lines[head:end])


# --- 1. the structure -----------------------------------------------------------


def test_the_report_carries_claude_usage_worked_out_over_its_own_records(home):
    _, records = _two_merged_and_a_direct_run(home)
    told = report.report()
    assert told["claude_usage"] == measure.claude_usage(records)
    usage = told["claude_usage"]
    assert usage["headline"]["tasks"] == 2 and usage["headline"]["fresh_per_task"] == 65
    assert usage["baseline"]["tasks"] == 1 and usage["baseline"]["fresh_per_task"] == 20
    assert [task["run"] for task in usage["tasks"]] == [B1, A1]


def test_a_project_report_gives_that_projects_figure(home, tmp_path):
    here, there = tmp_path / "here", tmp_path / "there"
    here.mkdir()
    there.mkdir()
    session = _session(home, _turn("m1", "2026-09-29T10:20:00.000Z", output=50),
                       _turn("m2", "2026-09-29T10:50:00.000Z", output=70))
    _keep({A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                        session=session, project=str(here.resolve())),
           B1: _attempt(B1, "2026-09-29T10:45:00+00:00", merged="2026-09-29T11:00:00+00:00",
                        session=session, project=str(there.resolve()))})
    assert report.report()["claude_usage"]["headline"]["tasks"] == 2
    one = report.report(here)["claude_usage"]
    assert one["headline"]["tasks"] == 1 and one["headline"]["fresh_per_task"] == 50
    assert [task["run"] for task in one["tasks"]] == [A1]
    text = _said(report.report(here))
    # The baseline is this machine's direct runs, in a project's report too (the founder, 2026-10-01).
    assert "No direct work has been measured on this machine" in text, text


def test_report_json_publishes_the_figure(tmp_path):
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo("project")
    assert routemark.add_project(machine, repo).returncode == 0
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert set(told["claude_usage"]) >= {"reading", "headline", "baseline", "tasks", "direct", "sessions",
                                         "notes"}
    assert told["claude_usage"]["headline"]["fresh_per_task"] is None, "nothing measured is never a zero"


def test_report_json_names_the_controller_on_a_merged_task_and_not_on_a_direct_run(tmp_path, monkeypatch):
    """The sweep's parked row 21: `who` names the Controller a TASK's figure was read from, for the task's
    own line and the console's run page. Nothing reads it on a direct run, whose figure is only ever the
    baseline, so a direct row carries every other key a merged one does and not that one."""
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo("project")
    assert routemark.add_project(machine, repo).returncode == 0
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    state.open_home()  # made, and marked, the way Routemark makes it, before anything is put in it
    session = _session(machine.user_home,
                       _turn("m1", "2026-09-29T10:20:00.000Z", output=50),
                       _turn("m2", "2026-09-29T10:55:00.000Z", output=20))
    project = str(repo.resolve())
    _keep({A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00", session=session,
                        project=project),
           D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session, project=project)},
          runs=machine.state / "runs")
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    [merged], [direct] = told["claude_usage"]["tasks"], told["claude_usage"]["direct"]
    assert merged["fresh"] == 50 and direct["fresh"] == 20, "the premise: both were read from the session"
    assert merged["who"] == "Claude"
    assert "who" not in direct, direct
    assert set(direct) == (set(merged) - {"who", "merged_at"}) | {"ended_at"}, (sorted(direct), sorted(merged))


# --- 2. the plain lines -----------------------------------------------------------


def test_the_headline_comes_first_after_the_counts_with_the_baseline_beside_it(home):
    _two_merged_and_a_direct_run(home)
    text = _said()
    lines = text.splitlines()
    head = _head_at(lines)
    # The counts first: the tasks line and the attempts lines indented beneath it (the founder's 2 A of
    # 2026-10-08), and the headline straight after them.
    counts = next(n for n, line in enumerate(lines) if line.startswith("Delegated tasks:"))
    assert counts < head and all(line.startswith("  ") for line in lines[counts + 1:head]), lines[counts:head]
    assert head < next(n for n, line in enumerate(lines) if line.startswith("Merged tasks:"))
    # The loop's mean leads (MEAS-7 as reworded on 2026-10-21): these turns carry no tool, so none is the
    # delegation and the whole 65 is the remainder, said beside it.
    assert lines[head] == (
        "Claude's own cost of delegating per merged task: 0 fresh tokens (input, output and cache writes), "
        "over 2 merged task(s); 0 cache reads per task beside it, over each task's whole window."), lines[head]
    assert lines[head + 1] == ("  Beside it, 65 fresh tokens per task the Controller spent in those tasks' windows "
                               "on turns that were not the delegation."), lines[head + 1]
    # The sweep: what qualifies the figure is on its own indented lines beneath it.
    assert lines[head + 2] == f"  By model, over those tasks in all: {OPUS} 130 fresh tokens, 0 cache reads.", \
        lines[head + 2]
    assert lines[head + 3].startswith("  Part of it is approximate: "), lines[head + 3]
    assert lines[head + 4] == (
        "Beside it, the Controller's own direct work on this machine, placed by the same rule: 0 fresh tokens per "
        "task (700 cache reads beside it; 20 more per task on turns the rule does not place) over 1 task(s), the "
        "latest ended on 2026-09-29."), lines[head + 4]


def test_with_no_direct_work_it_says_there_is_nothing_measured_beside_it(home):
    session = _session(home, _turn("m1", "2026-09-29T10:20:00.000Z", output=50))
    _keep({A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00", session=session)})
    text = _said()
    assert ("No direct work has been measured on this machine, so there is nothing measured to set "
            "beside it.") in text, text
    assert "Beside it, the Controller's own direct work" not in text


def test_a_task_whose_session_is_gone_is_said_to_have_no_figure(home):
    _two_merged_and_a_direct_run(home)
    gone = home / ".claude" / "projects" / "-p" / "gone.jsonl"
    _keep({E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00", session=gone)})
    text = _said()
    assert "1 merged task(s) have no figure" in text, text
    assert "not on this machine" in text, text
    assert "over 2 merged task(s)" in _headline(text), "the absent task was counted into the figure"


def test_nothing_merged_says_there_is_no_figure_and_never_a_zero(home):
    text = _said()
    # The sweep, item 7: with nothing read, no Controller is named.
    assert "Your Controller's own cost of delegating per merged task: no task has merged, so there is no figure." in text, text
    assert "0 fresh tokens" not in text


def test_a_shared_turn_is_said_to_make_part_of_the_figure_approximate(home):
    _two_merged_and_a_direct_run(home)
    head = _headline(_said())
    assert "approximate" in head, head
    assert "100 fresh tokens and 0 cache reads" in head, head  # m1, split between A and B


def test_a_codex_session_read_over_whole_windows_says_so(home):
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    folder.mkdir(parents=True)
    rollout = folder / "rollout-2026-09-29T10-00-00-x.jsonl"
    rollout.write_text("\n".join(json.dumps(line) for line in [
        {"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z", "payload": {"cwd": "/p"}},
        {"ordinal": 1, "type": "token_usage_record", "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 400, "output_tokens": 40,
                                                               "cached_input_tokens": 250}}},
    ]) + "\n")
    _keep({A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                        session=rollout, name="codex")})
    head = _headline(_said())
    # Fresh input is input less cached input (the founder, 2026-10-01): 400 - 250, and 40 output.
    assert "190 fresh tokens" in head and "Codex" in head and "whole window" in head, head
    assert "cached input is taken out of its input" in head, head
    assert "counts its cached input inside its input" not in head, head


def test_each_task_row_carries_its_own_claude_figure(home):
    _two_merged_and_a_direct_run(home)
    lines = _said().splitlines()
    a_row = next(line for line in lines if line.strip().startswith(A2))
    b_row = next(line for line in lines if line.strip().startswith(B1))
    assert "Claude used 50 fresh tokens on it (approximate)" in a_row, a_row
    assert "Claude used 80 fresh tokens on it (approximate)" in b_row, b_row
    c_row = next(line for line in lines if line.strip().startswith(C1))
    assert "Claude used" not in c_row, "an abandoned task has no figure"


def test_the_direct_work_line_says_its_figure_is_the_baseline(home):
    _two_merged_and_a_direct_run(home)
    text = _said()
    assert "Work the Controller did itself: 1 run(s), 1 ended; their figure is the baseline above." in text
    assert "is not shown" not in text


def test_the_delegates_figure_is_said_as_the_delegates_and_set_against_nothing(home):
    _two_merged_and_a_direct_run(home)
    text = _said()
    # Set against nothing: since the founder's 6b A of 2026-10-07 the Controller's estimate (1000 on one of
    # the two) is on the records and in `--json`, and the line ends at the cache counters.
    assert ("The delegate spent 640 tokens on those tasks, input and output, over 2 of 2 task(s); beside "
            "that, not in it, 1800 cache read, 0 cache write.") in text, text
    assert "the Controller's estimate" not in text and "1000" not in text, text
    assert "Tokens moved to the delegate's plan: 640" not in text


def test_what_the_session_spent_outside_every_window_is_said(home):
    _two_merged_and_a_direct_run(home)
    assert "999 fresh tokens" in _said()


# --- SAFE-4: never the value -----------------------------------------------------------


def test_a_credential_in_the_recorded_session_path_never_reaches_the_report(home):
    _two_merged_and_a_direct_run(home)
    planted = home / ".claude" / "projects" / "-p" / f"{SYNTHETIC_KEY}.jsonl"
    _keep({E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00",
                        session=planted)})
    told = report.report()
    assert told["claude_usage"]["headline"]["absent"] == 1, "the premise: the planted record was read"
    assert SYNTHETIC_KEY not in json.dumps(told)
    assert SYNTHETIC_KEY not in _said(told)


def test_a_credential_in_the_recorded_session_path_never_reaches_report_json_or_its_lines(tmp_path, monkeypatch):
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo("project")
    assert routemark.add_project(machine, repo).returncode == 0
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    state.open_home()  # made, and marked, the way Routemark makes it, before anything is put in it
    planted = machine.user_home / ".claude" / "projects" / "-p" / f"{SYNTHETIC_KEY}.jsonl"
    _keep({E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00",
                        session=planted, project=str(repo.resolve()))}, runs=machine.state / "runs")
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert told["claude_usage"]["headline"]["absent"] == 1, "the premise: the planted record was read"
    assert SYNTHETIC_KEY not in done.stdout + done.stderr
    plain = routemark.report_said(machine)
    assert plain.returncode == 0, plain.stdout + plain.stderr
    assert SYNTHETIC_KEY not in plain.stdout + plain.stderr


# --- the fix pass (ROU-87 phase 3, track RF) ------------------------------------------
#
# Finding 2: a project report reads the whole machine's session, so a turn shared with another
# project's task is divided with it and said to be approximate, exactly as the machine report says
# it; and the baseline stays this machine's direct runs (the founder's answer 2 of 2026-10-01).


def _two_projects_sharing_a_turn(home, tmp_path):
    here, there = tmp_path / "here", tmp_path / "there"
    here.mkdir()
    there.mkdir()
    session = _session(
        home,
        _turn("m1", "2026-09-29T10:10:00.000Z", output=100),  # A's (here) and B's (there): split
        _turn("m2", "2026-09-29T10:35:00.000Z", output=30),   # B's alone
        _turn("m3", "2026-09-29T10:55:00.000Z", output=20),   # the direct run's, in "there"
        _turn("m4", "2026-09-29T11:30:00.000Z", output=999),  # outside every window
    )
    _keep({
        A1: _attempt(A1, "2026-09-29T10:00:00+00:00", began="2026-09-29T09:59:30+00:00",
                     merged="2026-09-29T10:30:00+00:00", session=session, project=str(here.resolve())),
        B1: _attempt(B1, "2026-09-29T10:05:00+00:00", began="2026-09-29T10:04:50+00:00",
                     merged="2026-09-29T10:40:00+00:00", session=session, project=str(there.resolve())),
        D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session,
                    project=str(there.resolve())),
    })
    return here, there


def test_a_project_report_divides_a_turn_shared_with_another_projects_task(home, tmp_path):
    here, _ = _two_projects_sharing_a_turn(home, tmp_path)
    whole = report.report()["claude_usage"]
    a_on_the_machine = next(task for task in whole["tasks"] if task["run"] == A1)
    assert a_on_the_machine["fresh"] == 50, "the premise: the machine report splits m1 between A and B"
    one = report.report(here)["claude_usage"]
    assert [task["run"] for task in one["tasks"]] == [A1]
    assert one["tasks"][0]["fresh"] == 50, "a project report charged another project's share to its task"
    assert one["tasks"][0] == a_on_the_machine
    assert one["headline"]["tasks"] == 1 and one["headline"]["fresh_per_task"] == 50
    assert one["headline"]["approximate"] is True
    assert one["headline"]["by_model"] == {OPUS: {"fresh": 50, "cache_read": 0}}
    head = _headline(_said(report.report(here)))
    assert "Part of it is approximate: 50 fresh tokens" in head, head


def test_a_project_report_keeps_the_machines_baseline_and_says_it_is_the_machines(home, tmp_path):
    here, _ = _two_projects_sharing_a_turn(home, tmp_path)
    told = report.report(here)
    assert told["claude_usage"]["baseline"] == report.report()["claude_usage"]["baseline"]
    assert told["claude_usage"]["baseline"]["tasks"] == 1, "the direct run in another project is the baseline"
    text = _said(told)
    assert ("Beside it, the Controller's own direct work on this machine, placed by the same rule: 0 fresh tokens "
            "per task (0 cache reads beside it; 20 more per task on turns the rule does not place) over 1 task(s), "
            "the latest ended on 2026-09-29.") in text, text
    assert "in this project" not in text, text


def test_a_project_report_says_the_time_outside_every_window_as_the_machines(home, tmp_path):
    here, _ = _two_projects_sharing_a_turn(home, tmp_path)
    for told in (report.report(), report.report(here)):
        text = _said(told)
        assert ("  The Controller's session(s) read on this machine spent 999 fresh tokens outside every "
                "window of a task or a direct run on this machine, which is in no figure.") in text, text


def test_a_project_reports_direct_work_line_says_how_many_of_its_runs_the_machines_baseline_holds(
        home, tmp_path):
    here, there = _two_projects_sharing_a_turn(home, tmp_path)
    assert ("Work the Controller did itself: 1 run(s), 1 ended; the baseline above is this machine's and "
            "holds 1 of them.") in _said(report.report(there))
    assert "Work the Controller did itself: none recorded." in _said(report.report(here))


def test_a_project_whose_direct_runs_have_no_figure_says_so_beside_the_machines_baseline(home, tmp_path):
    here, _ = _two_projects_sharing_a_turn(home, tmp_path)
    gone = home / ".claude" / "projects" / "-p" / "gone.jsonl"
    _keep({E1: _direct(E1, "2026-09-29T09:00:00+00:00", "2026-09-29T09:10:00+00:00", gone,
                       project=str(here.resolve()))})
    text = _said(report.report(here))
    assert ("Work the Controller did itself: 1 run(s), 1 ended; none of them has a figure; the baseline "
            "above is this machine's.") in text, text


# Finding 1: when the reading itself fails, the headline and the baseline say "no figure" and why,
# never that no task has merged or that no direct work was measured.


def test_a_reading_that_fails_says_no_figure_and_why_never_that_nothing_merged(home, monkeypatch):
    _two_merged_and_a_direct_run(home)

    def fails(records):
        raise RuntimeError("the reader broke")

    monkeypatch.setattr(measure, "_claude_usage", fails)
    told = report.report()
    assert told["delegated"]["merged"] == 2 and told["claude_usage"]["tasks"] == [], "the premise"
    lines = _said(told).splitlines()
    head = lines.index("Your Controller's own cost of delegating per merged task: no figure.")
    assert lines[head + 1] == ("  Your Controller's own cost of delegating could not be read (RuntimeError: the reader "
                               "broke)."), lines
    assert "Beside it, the Controller's own direct work on this machine: no figure." in lines, lines
    text = "\n".join(lines)
    assert "no task has merged" not in text, text
    assert "No direct work has been measured" not in text, text


# Finding 3: three printed branches that had no test.


def test_when_no_merged_task_has_a_figure_the_headline_says_so_and_never_none(home):
    gone = home / ".claude" / "projects" / "-p" / "gone.jsonl"
    _keep({E1: _attempt(E1, "2026-09-29T09:00:00+00:00", merged="2026-09-29T09:10:00+00:00", session=gone)})
    text = _said()
    assert ("Your Controller's own cost of delegating per merged task: no figure: none of the 1 merged task(s) has one."
            in text), text
    assert "None fresh tokens" not in text, text


def test_the_baseline_says_how_much_of_it_its_subagents_were(home):
    session = _session(home, _turn("m1", "2026-09-29T10:55:00.000Z", output=20))
    folder = session.parent / session.stem / "subagents"
    folder.mkdir(parents=True)
    (folder / "agent-x.jsonl").write_text(json.dumps(dict(
        _turn("x1", "2026-09-29T10:56:00.000Z", output=7), isSidechain=True, agentId="x")) + "\n")
    _keep({D1: _direct(D1, "2026-09-29T10:50:00+00:00", "2026-09-29T11:00:00+00:00", session)})
    text = _said()
    assert ("Beside it, the Controller's own direct work on this machine, placed by the same rule: 0 fresh tokens "
            "per task (0 cache reads beside it; 27 more per task on turns the rule does not place) over 1 task(s), "
            "the latest ended on 2026-09-29. Its subagents' turns are counted in: 7 fresh tokens of those runs in "
            "all were theirs.") in text, text


def test_an_ended_direct_run_with_no_figure_is_said_and_left_out_of_the_baseline(home):
    _two_merged_and_a_direct_run(home)
    gone = home / ".claude" / "projects" / "-p" / "gone.jsonl"
    _keep({E1: _direct(E1, "2026-09-29T09:00:00+00:00", "2026-09-29T09:10:00+00:00", gone)})
    text = _said()
    assert "  1 ended direct run(s) have no figure and are not in it." in text, text
    assert "over 1 task(s), the latest ended on 2026-09-29." in text, text


# Finding 6: a reading with a Codex session in it gives no breakdown by model, and says why.


def test_a_reading_with_a_codex_session_in_it_says_why_there_is_no_breakdown_by_model(home):
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    folder.mkdir(parents=True)
    rollout = folder / "rollout-2026-09-29T10-00-00-x.jsonl"
    rollout.write_text("\n".join(json.dumps(line) for line in [
        {"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z", "payload": {"cwd": "/p"}},
        {"ordinal": 1, "type": "token_usage_record", "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 400, "output_tokens": 40,
                                                               "cached_input_tokens": 250}}},
    ]) + "\n")
    session = _session(home, _turn("m1", "2026-09-29T10:50:00.000Z", output=50))
    _keep({A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                        session=rollout, name="codex"),
           B1: _attempt(B1, "2026-09-29T10:45:00+00:00", merged="2026-09-29T11:00:00+00:00", session=session)})
    told = report.report()
    assert told["claude_usage"]["headline"]["tasks"] == 2, "the premise: both tasks have a figure"
    assert told["claude_usage"]["headline"]["by_model"] is None, "the premise: no breakdown by model"
    head = _headline(_said(told))
    # The sweep, item 6 (2026-10-01): the breakdown is given over the tasks that have one, and the
    # line says how many do not, instead of no breakdown at all.
    assert (f"  By model, over the 1 of those 2 task(s) that have a breakdown: {OPUS} 50 fresh tokens, 0 cache "
            "reads. The other 1 task(s) have none: a Codex session's turns are not read by model.") in head, head
    assert "No breakdown by model is given" not in head, head


# --- the sweep, item 7 (the founder, 2026-10-01, the walks, A): the headline names its Controller ---------
#
# MEAS-7 as reworded: "Claude's own usage" when every counted task's Controller was Claude Code, "Codex's
# own usage" when Codex, "your Controllers' own usage" when mixed, with the split by Controller beside it.


def _codex_rollout(home: Path, *, input_tokens=400, output_tokens=40, cached=250) -> Path:
    folder = home / ".codex" / "sessions" / "2026" / "09" / "29"
    folder.mkdir(parents=True, exist_ok=True)
    rollout = folder / "rollout-2026-09-29T10-00-00-x.jsonl"
    rollout.write_text("\n".join(json.dumps(line) for line in [
        {"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z", "payload": {"cwd": "/p"}},
        {"ordinal": 1, "type": "token_usage_record", "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": input_tokens,
                                                               "output_tokens": output_tokens,
                                                               "cached_input_tokens": cached}}},
    ]) + "\n")
    return rollout


def test_a_codex_only_state_home_says_codexs_own_usage_and_never_claudes(home):
    rollout = _codex_rollout(home)
    _keep({A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                        session=rollout, name="codex")})
    told = report.report()
    text = _said(told)
    head = _headline(text)
    assert head.startswith("Codex's own cost of delegating per merged task: no figure: 1 of the 1 merged task(s) with a "
                           "figure have no reading of the delegation itself."), head
    assert head.splitlines()[1] == ("  Their figure is the Controller's usage inside the task's window: 190 fresh tokens "
                                    "per task (250 cache reads beside it), over 1 merged task(s)."), head
    assert "Claude" not in head, head
    row = next(line for line in text.splitlines() if line.strip().startswith(A1))
    assert "Codex used 190 fresh tokens on it (approximate)" in row, row
    assert "Claude used" not in text, text
    assert told["claude_usage"]["headline"]["whose"] == "Codex's"


def test_a_claude_code_only_state_home_says_claudes_own_usage(home):
    _two_merged_and_a_direct_run(home)
    told = report.report()
    assert _headline(_said(told)).startswith("Claude's own cost of delegating per merged task: 0 fresh tokens")
    assert told["claude_usage"]["headline"]["whose"] == "Claude's"
    assert told["claude_usage"]["headline"]["by_controller"] is None, "one Controller needs no split"


def test_a_mixed_state_home_says_your_controllers_own_usage_with_the_split_by_controller_beside_it(home):
    rollout = _codex_rollout(home)
    session = _session(home, _turn("m1", "2026-09-29T10:50:00.000Z", output=50))
    _keep({A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                        session=rollout, name="codex"),
           B1: _attempt(B1, "2026-09-29T10:45:00+00:00", merged="2026-09-29T11:00:00+00:00", session=session)})
    told = report.report()
    text = _said(told)
    head = _headline(text)
    # The loop's mean over the task that has a reading, the one without said as left out (his A of 2026-10-29).
    assert head.splitlines()[0] == ("Your Controllers' own cost of delegating per merged task: 0 fresh tokens (input, "
                                    "output and cache writes), over 1 of 2 merged task(s); 125 cache reads per task "
                                    "beside it, over each task's whole window."), head
    assert head.splitlines()[1] == ("  1 of the 2 merged task(s) with a figure have no reading of the delegation "
                                    "itself and are not in it."), head
    assert head.splitlines()[2] == ("  Beside it, 50 fresh tokens per task the Controller spent in those tasks' "
                                    "windows on turns that were not the delegation."), head
    assert head.splitlines()[3] == ("  By Controller: Claude 0 fresh tokens per task, over 1 task(s); Codex 190 fresh "
                                    "tokens per task inside the window, over 1 task(s), 1 of them with no reading of "
                                    "the delegation itself."), head
    lines = text.splitlines()
    assert "Codex used 190 fresh tokens on it" in next(line for line in lines if line.strip().startswith(A1))
    assert "Claude used 50 fresh tokens on it" in next(line for line in lines if line.strip().startswith(B1))
    headline = told["claude_usage"]["headline"]
    assert headline["whose"] == "your Controllers'"
    assert headline["by_controller"] == {
        "claude-code": {"who": "Claude", "tasks": 1, "fresh_per_task": 50, "cache_read_per_task": 0,
                        "loop_per_task": 0, "without_loop": 0},
        "codex": {"who": "Codex", "tasks": 1, "fresh_per_task": 190, "cache_read_per_task": 250,
                  "loop_per_task": None, "without_loop": 1}}


def test_with_nothing_read_the_headline_names_no_controller(home):
    text = _said()
    assert ("Your Controller's own cost of delegating per merged task: no task has merged, so there is no figure."
            in text), text
    assert "Claude's own cost" not in text, text
