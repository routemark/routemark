"""ROU-198, the founder's A of 2026-10-24: "routemark wait takes --run more than once and returns on the
first that needs the Controller."

What was seen (the MacBook, 2026-10-23, 0.1.0b48): a Codex Desktop Controller ran two delegations at once and
held a foreground `routemark wait --run <backend run> --wait-up-to 50s` cell after cell; the frontend's run
ended at 04:04 UTC and the launcher said so a second later, but it was judged at 04:46. `wait` took one `--run`.

What is pinned here. With TWO OR MORE runs named, the wait returns for the first that needs the Controller,
meaning exactly what ends a one-run wait: its record says it ended, its process is gone with no end, or its
delegate has a question open that no earlier return printed. Then exactly what a one-run wait on that run
prints and does, after ONE line naming the run it returned for and the others it left as they were; the others
are not judged and not written. At the bound with none needing the Controller: each run's facts line, then ONE
wait line naming them all. `--json` adds `waited_on` to a return for one run, and is `{"runs", "next"}` at the
bound. With ONE run named everything is as it was: the existing files of the wait are that test.

Runs whose records are planted by hand are watched through their records alone (`_is_alive` cannot tell for a
process whose start is not recorded), so what ends them is certain; runs the fake harness keeps going are used
where a question must be read from a real ask folder.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

import pytest

from routemark import cli, judge, progress, state, waiting
from test_ask import _the_ask_folder_once_made, a_question_planted
from test_delegate import ready  # noqa: F401  (fixture)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_launcher import (agent, project_here, short,  # noqa: F401  (fixtures)
                           _held, _record, routemark)
from test_progress import running  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)

FIRST = "20261025T090000-a1a1a1"
SECOND = "20261025T090001-b2b2b2"
NOBODY = "20261025T085959-c3c3c3"  # a run id of the right shape that no run has


def _plant(account: dict) -> Path:
    where = state.open_home() / "runs" / account["run"]
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps(account))
    return where


def _going(run_id: str) -> dict:
    """A run that has not ended, whose process this machine cannot tell about: watched through its record alone."""
    return {"run": run_id, "project": "/tmp/p", "harness": "opencode", "provider": "fakeprovider",
            "model": "fake-model", "started": "2026-10-25T09:00:00+00:00", "copy_of": run_id,
            "delegate_process": {"pid": os.getpid(), "since": None}}


def _ended_having_done_work(account: dict) -> dict:
    return {**account, "ended": "2026-10-25T09:05:00+00:00", "exit_code": 0, "session": "ses_1",
            "usage": {"steps": 1, "output": 10}, "seconds": 5.0, "copy": "/tmp/copy"}


def _bytes_under(where: Path) -> dict:
    return {str(path): path.read_bytes() for path in sorted(where.rglob("*")) if path.is_file()}


def _the_line_before(found: str, waited_on: list[str]) -> str:
    """The one line a wait on two runs says before the lines of the run it returned for (the round's sheet, row 1)."""
    (other,) = [run_id for run_id in waited_on if run_id != found]
    return (f"This wait watched runs {waited_on[0]} and {waited_on[1]} and returned for run {found}. "
            f"Run {other} was left as it was.")


def _said(argv, capsys) -> tuple[int, list[str], str]:
    code = cli.main(argv)
    out = capsys.readouterr()
    return code, out.out.strip().splitlines(), out.err


# --- a run that ends first --------------------------------------------------------------------------


def test_two_runs_the_second_ends_first_the_wait_returns_for_it_and_leaves_the_first_untouched(short, capsys,
                                                                                               monkeypatch):
    first = _plant(_going(FIRST))
    second = _plant(_going(SECOND))
    judged = []
    monkeypatch.setattr(cli, "_judged_here", lambda run_id, say, as_json: judged.append(run_id))

    def the_second_ends():
        time.sleep(1.5)
        (second / "run.json.tmp").write_text(json.dumps(_ended_having_done_work(_going(SECOND))))
        os.replace(second / "run.json.tmp", second / "run.json")

    before = _bytes_under(first)
    threading.Thread(target=the_second_ends, daemon=True).start()
    code, lines, _ = _said(["wait", "--run", FIRST, "--run", SECOND, "--wait-up-to", "60s"], capsys)

    assert lines and lines[0] == _the_line_before(SECOND, [FIRST, SECOND]), lines
    assert f"returned for run {SECOND}." in lines[0] and FIRST in lines[0], lines
    assert code == 0, lines
    assert judged == [SECOND], f"the wait judged {judged}, not the run it returned for alone"
    assert _bytes_under(first) == before, "the run the wait did not return for was changed"
    assert lines[-1] == f"routemark judge --run {SECOND}", lines
    # After its one line, exactly what a one-run wait on that run prints.
    one_code, one_lines, _ = _said(["wait", "--run", SECOND], capsys)
    assert (code, lines[1:]) == (one_code, one_lines), (lines, one_lines)


def test_no_judge_with_several_runs_prints_the_returned_for_runs_judge_line_and_runs_nothing(short, capsys,
                                                                                             monkeypatch):
    _plant(_going(FIRST))
    _plant(_ended_having_done_work(_going(SECOND)))
    judged = []
    monkeypatch.setattr(cli, "_judged_here", lambda run_id, say, as_json: judged.append(run_id))
    code, lines, _ = _said(["wait", "--run", FIRST, "--run", SECOND, "--no-judge"], capsys)
    assert lines[0] == _the_line_before(SECOND, [FIRST, SECOND]), lines
    assert code == 0, lines
    assert lines[-1] == f"routemark judge --run {SECOND}", lines
    assert judged == [], f"--no-judge judged {judged}"


# --- a question -------------------------------------------------------------------------------------


def _two_going(running) -> tuple[str, str]:
    _, one = running()
    _, two = running()
    first, second = sorted([one, two])
    return first, second


def test_two_runs_one_asks_the_wait_returns_at_once_for_it_and_marks_that_runs_question_only(ready, running,
                                                                                             capsys):
    machine, _ = ready
    first, second = _two_going(running)
    a_question_planted(_the_ask_folder_once_made(machine, second))
    code, lines, _ = _said(["wait", "--run", first, "--run", second, "--wait-up-to", "30s"], capsys)

    assert len(lines) > 1 and lines[1].startswith(
        f"Run {second} has not ended: its delegate asked a question, so this wait returned before its 30s were up."), (
        f"the wait on two runs did not return for the one whose delegate asked: {lines}")
    assert lines[0] == _the_line_before(second, [first, second]), lines
    assert code == 3, lines
    assert lines[-1] == f"routemark wait --run {second} --wait-up-to 30s", lines
    assert waiting._printed(judge.where_a_run_is_kept(second)) == {1}, "the question said was not marked"
    assert not (judge.where_a_run_is_kept(first) / waiting.PRINTED).exists(), "the other run was written"


def test_a_return_for_one_run_under_json_is_its_one_run_document_with_the_runs_waited_on(ready, running, capsys):
    machine, _ = ready
    first, second = _two_going(running)
    a_question_planted(_the_ask_folder_once_made(machine, second))
    code = cli.main(["wait", "--run", second, "--run", first, "--wait-up-to", "30s", "--json"])
    printed = json.loads(capsys.readouterr().out)
    assert printed.get("waited_on") == [first, second], printed.get("waited_on")
    assert code == 3
    assert printed["run"] == second
    assert set(printed) == set(progress.read(second)) | {"next", "waited_on"}, set(printed)
    assert printed["next"] == f"routemark wait --run {second} --wait-up-to 30s"


# --- the bound, with none needing the Controller ----------------------------------------------------


def test_two_runs_the_bound_passes_each_runs_facts_then_one_wait_line_naming_both(ready, running, capsys):
    first, second = _two_going(running)
    code, lines, _ = _said(["wait", "--run", second, "--run", first, "--wait-up-to", "1s"], capsys)
    assert lines[-1] == f"routemark wait --run {first} --run {second} --wait-up-to 1s", lines
    assert code == 3, lines
    assert len(lines) == 3, lines
    assert lines[0].startswith(f"Run {first} has not ended after 1s of waiting."), lines
    assert lines[1].startswith(f"Run {second} has not ended after 1s of waiting."), lines


def test_two_runs_the_bound_passes_under_json_each_runs_document_and_the_one_wait_line(ready, running, capsys):
    first, second = _two_going(running)
    code = cli.main(["wait", "--run", first, "--run", second, "--wait-up-to", "1s", "--json"])
    printed = json.loads(capsys.readouterr().out)
    assert set(printed) == {"runs", "next"}, set(printed)
    assert code == 3
    assert [one["run"] for one in printed["runs"]] == [first, second]
    assert all(set(one) == set(progress.read(one["run"])) for one in printed["runs"]), printed["runs"]
    assert printed["next"] == f"routemark wait --run {first} --run {second} --wait-up-to 1s"


# --- what is checked first, and a run named twice -----------------------------------------------------


def test_a_run_nobody_has_heard_of_among_several_is_the_same_stop_before_anything_is_watched(short, capsys,
                                                                                             monkeypatch):
    _plant(_going(FIRST))
    watched = []
    real = waiting._the_record
    monkeypatch.setattr(waiting, "_the_record", lambda run_id: watched.append(run_id) or real(run_id))
    one = _said(["wait", "--run", NOBODY, "--wait-up-to", "2s"], capsys)
    several = _said(["wait", "--run", NOBODY, "--run", FIRST, "--wait-up-to", "2s"], capsys)
    assert several == one, (several, one)
    assert one[0] == 2 and f"Routemark has no run called {NOBODY!r}." in one[2], one
    assert watched == [], f"a record was watched before the run nobody has heard of was refused: {watched}"


def test_a_run_named_twice_is_one_run(short, capsys):
    _plant(_going(FIRST))
    twice = _said(["wait", "--run", FIRST, "--run", FIRST, "--wait-up-to", "1s"], capsys)
    once = _said(["wait", "--run", FIRST, "--wait-up-to", "1s"], capsys)
    assert twice == once, (twice, once)


@pytest.mark.parametrize("named", [[FIRST, SECOND], [SECOND, FIRST]])
def test_the_runs_are_said_in_run_id_order_whatever_order_they_were_named_in(short, capsys, named):
    _plant(_going(FIRST))
    _plant(_going(SECOND))
    code, lines, _ = _said(["wait", *[part for run_id in named for part in ("--run", run_id)],
                            "--wait-up-to", "1s"], capsys)
    assert code == 3, lines
    assert lines[-1] == f"routemark wait --run {FIRST} --run {SECOND} --wait-up-to 1s", lines


# --- the order on each tick, for one run as for several (Codex's finding 1, the fix pass of 2026-10-25) ------


def test_a_liveness_read_that_ends_past_the_bound_returns_at_the_bound_not_for_a_question(short, monkeypatch):
    """Codex's probe, in memory: ONE run, an unprinted question open, a one-second bound, and the machine's
    answer about the process that starts inside the bound and comes back after it. The old one-run loop read
    the record, asked liveness, THEN tested the bound, then looked for a question: it returned at the bound."""
    _plant(_going(FIRST))
    asked_of_the_machine = []

    def slow_and_cannot_tell(process):
        if not asked_of_the_machine:
            time.sleep(1.3)  # starts inside the one-second bound, answers after it
        asked_of_the_machine.append(process)
        return None

    monkeypatch.setattr(progress, "_is_alive", slow_and_cannot_tell)
    monkeypatch.setattr(waiting, "open_questions", lambda run_id, record: {1})
    asked = []
    waiting.watch(FIRST, up_to=1, asked=asked)
    assert asked == [], f"the wait returned for a question after its bound had passed: asked {asked}"
    assert asked_of_the_machine, "the machine was never asked about the process"


# --- the sequence the Claude Code skill gives for parts run side by side ------------------------------


def test_two_parts_started_with_a_short_wait_are_both_going_and_one_wait_takes_them_both(agent, project_here):
    """His "Yes, add both" of 2026-12-16. Each `delegate` returns at its short bound with its run still
    going under the launcher, so the second starts while the first works; one wait then takes both."""
    _, home, _ = agent
    hold = _held(home.parent)
    started = []
    try:
        for part in ("one", "two"):
            task = home.parent / f"{part}.txt"
            task.write_text(f"Part {part}\nDo part {part}.\n")
            done = routemark("delegate", "--project", str(project_here), "--task", str(task), "--harness",
                             "opencode", "--provider", "fakeprovider", "--model", "fake-model",
                             "--wait-up-to", "2s")
            assert done.returncode == 3, done.stdout + done.stderr
            started.append(re.search(r"^routemark wait --run (\S+)", done.stdout, re.M).group(1))
        first, second = started
        assert first != second
        assert not any(_record(home, run_id).get("ended") for run_id in started), "the two were not both going"
    finally:
        hold.unlink(missing_ok=True)

    both = routemark("wait", "--run", first, "--run", second, "--wait-up-to", "60s")
    assert both.returncode == 0, both.stdout + both.stderr
    (back,) = [run_id for run_id in started if f"returned for run {run_id}." in both.stdout]
    (other,) = [run_id for run_id in started if run_id != back]
    assert f"Run {other} was left as it was." in both.stdout, both.stdout
    left = routemark("wait", "--run", other, "--wait-up-to", "60s")
    assert left.returncode == 0, left.stdout + left.stderr
    assert all(_record(home, run_id).get("ended") for run_id in started)
