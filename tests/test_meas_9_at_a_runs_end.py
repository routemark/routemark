"""MEAS-9: what a delegate's attempt used is SAID when the attempt ends, and by `progress` for one run.

`delegate` and `wait` say the four sentences straight after the first line of a run's closing words,
however it ended having done work; `progress` says them for one run where it used to say "reported a
cost of N, in its own unit", and the first three with "so far" while the run goes. A run that did no
work is said nothing new of.

The fake OpenCode reports the same on every step: 123 sent fresh, 45 written, 600 re-read, and a
`cost` its settings name. So a run of three steps at 0.5 a step moved 504 tokens, made 1,800 cache
reads, stands at a session of 723, and its own figure is 1.50.

It is an alert and never a point of failure (the founder's condition), and each sentence stands on
its own (his "2 A" of 2026-10-11: leave out only the sentence that cannot be worked out): with what
the totals are read through made to raise, the fourth is left out and the first three are said; with
a list where a record's usage should be, only the session's size is said. Every other closing line
is exactly what it was before these lines existed, and the exit code is what it was.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import cli, credentials, progress, state, waiting
from test_delegate import contract, go, ready, record_of  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixture)
from test_progress import fake_conf
from test_project import repo  # noqa: F401  (fixture)

THREE_STEPS_AT_HALF = [
    "This attempt: 504 tokens moved to the delegate and 1,800 cache reads, as opencode counted them.",
    "Its session now stands at 723 tokens. Every further step in this session sends all of that again.",
    "opencode's own figure for this attempt is 1.50. That is opencode's sum from its own price list, not your bill.",
    "By the same figure, this task so far is 1.50 over 1 attempt, and this machine's last 24 hours are 1.50 over 1 "
    "attempt.",
]
# How each of the sentences begins or reads, for saying that none of them is there. (The retry after a
# run that did no work has always begun "This attempt did no work": the colon tells these from it.)
OPENINGS = ("This attempt:", "This attempt so far:", "Its session now stands at", "By the same figure",
            "By the same count", "This carries on a session of")


def _none_of_them(lines: list[str]) -> bool:
    return not any(line.startswith(OPENINGS) or "'s own figure for this attempt" in line for line in lines)


def _delegated(ready, capsys, *more) -> tuple[int, list[str], list[str]]:
    """`routemark delegate` as a person meets it, in this process: its exit code and its lines."""
    machine, repo = ready
    capsys.readouterr()
    code = cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)), "--harness", "opencode",
                     "--provider", "fakeprovider", "--model", "fake-model", "--no-judge", *more])
    said = capsys.readouterr()
    return code, said.out.strip().splitlines(), said.err.strip().splitlines()


def _waited(run_id: str, capsys, *more) -> tuple[int, list[str]]:
    capsys.readouterr()
    code = cli.main(["wait", "--run", run_id, "--no-judge", *more])
    return code, capsys.readouterr().out.strip().splitlines()


def _the_one_run(machine) -> str:
    [where] = [path for path in (machine / "state" / "runs").iterdir() if path.is_dir()]
    return where.name


def _after(lines: list[str], opening: str, how_many: int) -> list[str]:
    """The lines straight after the one that begins `opening`."""
    [at] = [number for number, line in enumerate(lines) if line.startswith(opening)]
    return lines[at + 1:at + 1 + how_many]


# --- a run that finished ---------------------------------------------------------------------------


def test_delegate_says_them_straight_after_the_first_line_of_a_finished_runs_closing_words(ready, capsys):
    fake_conf(ready[0], steps=3, cost=0.5)
    code, lines, _ = _delegated(ready, capsys)
    assert code == 0, lines
    assert _after(lines, "opencode finished in ", 4) == THREE_STEPS_AT_HALF, lines
    assert _after(lines, "opencode finished in ", 5)[4].startswith("Its last words: "), lines
    assert lines[-1] == f"routemark judge --run {_the_one_run(ready[0])}", "the one next command is still the last line"


def test_wait_says_the_same_four_in_the_same_place(ready, capsys):
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    code, lines = _waited(account["run"], capsys)
    assert code == 0, lines
    assert _after(lines, "opencode finished in ", 4) == THREE_STEPS_AT_HALF, lines
    assert lines[-1] == f"routemark judge --run {account['run']}"


def test_the_record_carries_the_pair_the_sessions_size_is_made_of(ready):
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    kept = record_of(ready[0], account["run"])
    assert (kept["last_step"]["input"], kept["last_step"]["cache_read"]) == (123, 600), kept["last_step"]
    assert set(kept["last_step"]) == {"reason", "output", "said", "called_a_tool", "thought", "input", "cache_read"}


# --- a run that ended having done work, and did not finish -----------------------------------------


def test_delegate_and_wait_say_them_of_a_run_that_did_work_and_then_failed(ready, capsys):
    """The provider's quota after two steps of work: exit 1, and the work is still in the copy."""
    fake_conf(ready[0], fail="quota-after-work", steps=2, cost=0.25)
    code, lines, _ = _delegated(ready, capsys)
    run_id = _the_one_run(ready[0])
    expected = [
        "This attempt: 336 tokens moved to the delegate and 1,200 cache reads, as opencode counted them.",
        "Its session now stands at 723 tokens. Every further step in this session sends all of that again.",
        "opencode's own figure for this attempt is 0.50. That is opencode's sum from its own price list, not your "
        "bill.",
        "By the same figure, this task so far is 0.50 over 1 attempt, and this machine's last 24 hours are 0.50 "
        "over 1 attempt.",
    ]
    assert code == 1, lines
    assert _after(lines, "opencode ran for ", 4) == expected, lines
    assert lines[-1] == f"routemark judge --run {run_id}", "a run that did work is offered judge, last"
    code, lines = _waited(run_id, capsys)
    assert code == 1, lines
    assert _after(lines, "opencode ran for ", 4) == expected, lines
    assert lines[-1] == f"routemark judge --run {run_id}"


# --- a run that was held ---------------------------------------------------------------------------


HELD = {"at": "2026-10-11T08:59:00+00:00", "budget": 500, "step": 3,
        "usage": {"input": 369, "output": 135, "reasoning": 0, "total": 2514, "steps": 3, "cost": 1.5,
                  "cache": {"read": 1800, "write": 210}}}


def _a_held_record(ready) -> tuple[str, dict]:
    """A finished run's record made into one held at its budget, as the hold writes it."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    where = ready[0] / "state" / "runs" / account["run"] / "run.json"
    held = {**record_of(ready[0], account["run"]), "held": HELD, "budget": 500, "exit_code": -15}
    where.write_text(json.dumps(held))
    return account["run"], held


def test_a_held_runs_closing_words_carry_them_after_the_holds_own_sentence(ready, capsys):
    run_id, held = _a_held_record(ready)
    lines, command = waiting.ended_said(held, progress.read(run_id))
    assert lines[0] == f"Run {run_id} was {progress.hold_said(HELD, 'opencode')}", lines[0]
    assert lines[1:5] == THREE_STEPS_AT_HALF, lines
    assert command == f"routemark judge --run {run_id}"
    code, lines = _waited(run_id, capsys)
    assert code == waiting.EXIT_STILL_RUNNING, lines
    assert _after(lines, f"Run {run_id} was held at ", 4) == THREE_STEPS_AT_HALF, lines
    assert lines[-1] == f"routemark judge --run {run_id}"


def test_delegates_own_words_for_a_hold_carry_them_after_the_holds_own_sentence(ready):
    """`delegate` says a hold in words of its own (`delegate._what_a_hold_says`), which never came
    through `waiting.ended_said`: the same four, after the same sentence."""
    from routemark import delegate

    run_id, held = _a_held_record(ready)
    message, next_action = delegate._what_a_hold_says(held)
    assert message.splitlines() == [f"Run {run_id} was {progress.hold_said(HELD, 'opencode')}",
                                    *THREE_STEPS_AT_HALF], message
    assert next_action.startswith(f"See what it got to with `routemark progress --run {run_id}`."), next_action


# --- a run stopped by hand -------------------------------------------------------------------------
#
# A fourth shape of a run's closing words, which never came through `waiting.ended_said`: `wait` and
# `delegate` each word a stop by hand themselves (`cli._the_stop_by_hand_said`,
# `delegate._what_a_stop_by_hand_says`). Both say what the attempt used after the stop's own words,
# through the door those words already go out by.

A_QUESTION = {"number": 1, "at": "2026-10-11T08:58:00+00:00",
              "question": "I was denied a write to /Users/someone/a-tool/cache/stamp.txt. What should I do?"}


def _a_record_stopped_by_hand(ready, **the_stop) -> tuple[str, dict]:
    """A finished run's record made into one a person stopped, as each way of stopping writes it."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    where = ready[0] / "state" / "runs" / account["run"] / "run.json"
    stopped = {**record_of(ready[0], account["run"]), "exit_code": -15, **the_stop}
    where.write_text(json.dumps(stopped))
    return account["run"], stopped


def test_wait_says_them_of_a_run_stopped_by_hand_after_the_stops_own_words_and_before_its_question(ready, capsys):
    run_id, stopped = _a_record_stopped_by_hand(
        ready, stopped={"at": "2026-10-11T08:59:00+00:00", "by": "Sam", "signal": "SIGTERM", "pid": 1},
        questions=[A_QUESTION])
    code, lines = _waited(run_id, capsys)
    assert code == 1, lines
    assert lines == [" ".join(cli._the_stop_by_hand_said(stopped, stopped["stopped"])),
                     *THREE_STEPS_AT_HALF,
                     progress.question_said(A_QUESTION, run_id, waiting=False, project=stopped["project"],
                                            record=stopped)], lines
    assert lines[0].startswith(f"Run {run_id} was stopped by hand at 2026-10-11T08:59:00+00:00 (Sam). ")


def test_delegates_own_words_for_a_stop_by_hand_carry_them_after_the_stops_own_sentence(ready):
    from routemark import delegate
    from routemark.errors import Problem

    run_id, stopped = _a_record_stopped_by_hand(
        ready, interrupted={"at": "2026-10-11T08:59:00+00:00", "by": "SIGINT", "terminal": True})
    message, next_action = delegate._what_a_stop_by_hand_says(stopped)
    assert message.splitlines() == [
        f"Run {run_id} was stopped by hand at 2026-10-11T08:59:00+00:00 (SIGINT). opencode was stopped with it, and "
        "what it said up to then is kept.", *THREE_STEPS_AT_HALF], message
    assert next_action.startswith(f"See what it got to with `routemark progress --run {run_id}`. Then `routemark "
                                  f"judge --run {run_id}` to read what it did."), next_action
    # They go out with the stop's own sentence, through the one place a stop is put into words.
    said = cli._as_said(Problem(message, next_action)).splitlines()
    assert said[1:5] == THREE_STEPS_AT_HALF and said[5] == next_action, said


def test_a_run_stopped_by_hand_that_did_no_work_is_said_nothing_new_of(machine, capsys):
    """No session, no finished step and no usage. A size on its record all the same, which nothing but
    a hand could leave there, and which the one function would word: it is not said of such a run."""
    from routemark import delegate, diagnose

    run_id = "20261010T120000-0000ab"
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    record = {"run": run_id, "project": "/home/sam/orders-app", "harness": "opencode", "provider": "fakeprovider",
              "model": "fake-model", "started": "2026-10-10T12:00:00+00:00", "ended": "2026-10-10T12:00:05+00:00",
              "exit_code": -2, "interrupted": {"at": "2026-10-10T12:00:05+00:00", "by": "SIGINT", "terminal": True},
              "last_step": {"reason": "stop", "output": 0, "said": False, "called_a_tool": False, "thought": False,
                            "input": 123, "cache_read": 600}}
    (where / "run.json").write_text(json.dumps(record))
    assert not diagnose.did_work(record) and progress.used_said(record) == [THREE_STEPS_AT_HALF[1]]
    message, _ = delegate._what_a_stop_by_hand_says(record)
    assert _none_of_them(message.splitlines()), message
    code, lines = _waited(run_id, capsys)
    assert code == 1 and _none_of_them(lines), lines
    assert lines[0].startswith(f"Run {run_id} was stopped by hand at "), lines


def test_with_the_one_function_made_to_raise_a_stop_by_hand_is_said_as_it_always_was(ready, capsys, monkeypatch):
    """Never a point of failure: the stop's own words, the exit code and nothing else."""
    from routemark import delegate

    run_id, stopped = _a_record_stopped_by_hand(
        ready, interrupted={"at": "2026-10-11T08:59:00+00:00", "by": "SIGINT", "terminal": True})

    def raising():
        raise RuntimeError("the walk over the run records broke")

    monkeypatch.setattr(progress, "_records_that_read", raising)
    monkeypatch.setattr(progress, "_what_an_attempt_counted", lambda *_: raising())
    monkeypatch.setattr(progress, "_what_the_last_step_was_sent", lambda *_: raising())
    monkeypatch.setattr(progress, "_a_figure", lambda *_: raising())
    message, _ = delegate._what_a_stop_by_hand_says(stopped)
    assert message == (f"Run {run_id} was stopped by hand at 2026-10-11T08:59:00+00:00 (SIGINT). opencode was "
                       "stopped with it, and what it said up to then is kept.")
    code, lines = _waited(run_id, capsys)
    assert code == 1 and lines == [" ".join(cli._the_stop_by_hand_said(stopped, stopped["interrupted"]))], lines


# --- a run that did no work ------------------------------------------------------------------------


def test_a_run_that_did_no_work_is_said_nothing_new_of(ready, capsys):
    fake_conf(ready[0], fail="not-logged-in")
    code, lines, _ = _delegated(ready, capsys)
    assert code == 1 and _none_of_them(lines), lines
    code, lines = _waited(_the_one_run(ready[0]), capsys)
    assert code == 1 and _none_of_them(lines), lines


# --- no figure, and a figure of 0 ------------------------------------------------------------------


def test_a_harness_that_reported_a_figure_of_0_is_said_the_first_two_and_the_task_so_far_by_the_same_count(
        ready, capsys):
    """A free model's `cost` is 0 on every step, a number and never absent. In place of the two about the
    figure, the fifth (his "A, yes the fifth sentence as above" of 2026-10-13), from `delegate` and `wait`."""
    fake_conf(ready[0], steps=3, cost=0)
    code, lines, _ = _delegated(ready, capsys)
    fifth = ("By the same count, this task so far is 504 tokens moved to the delegate and 1,800 cache reads over 1 "
             "attempt.")
    assert code == 0, lines
    assert _after(lines, "opencode finished in ", 4) == [*THREE_STEPS_AT_HALF[:2], fifth,
                                                         'Its last words: "done"'], lines
    assert not any("own figure" in line or "By the same figure" in line for line in lines), lines
    code, lines = _waited(_the_one_run(ready[0]), capsys)
    assert code == 0, lines
    assert _after(lines, "opencode finished in ", 3) == [*THREE_STEPS_AT_HALF[:2], fifth], lines


# --- progress --------------------------------------------------------------------------------------


def test_progress_says_them_of_an_ended_run_where_the_cost_line_was(ready, capsys):
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    lines = progress.said(progress.read(account["run"]))
    assert _after(lines, "3 step(s) finished: ", 4) == THREE_STEPS_AT_HALF, lines
    [counters] = [line for line in lines if line.startswith("3 step(s) finished: ")]
    assert counters == "3 step(s) finished: 369 input, 135 output, 0 reasoning, 2514 total, as opencode reported them.", \
        "the line of the harness's own counters is not as it was"
    assert not any("reported a cost" in line or "its own unit" in line for line in lines), lines
    capsys.readouterr()
    assert cli.main(["progress", "--run", account["run"]]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert _after(printed, "3 step(s) finished: ", 4) == THREE_STEPS_AT_HALF, printed


def _a_step(reason: str) -> list[str]:
    session = "ses_fake00000000000000000000001"

    def event(kind: str, part: dict) -> str:
        return json.dumps({"type": kind, "timestamp": 1234567890000, "sessionID": session, "part": part})

    return [event("step_start", {"id": "prt_1", "sessionID": session, "messageID": "msg_1", "type": "step-start"}),
            event("step_finish", {"id": "prt_3", "sessionID": session, "messageID": "msg_1", "type": "step-finish",
                                  "reason": reason, "cost": 0.5,
                                  "tokens": {"total": 838, "input": 123, "output": 45, "reasoning": 0,
                                             "cache": {"read": 600, "write": 70}}})]


def _a_run_still_going(machine) -> str:
    """A record with no end and a kept log of two finished steps: what `progress` reads of a run under way."""
    run_id = "20261010T120000-0000aa"
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps({
        "run": run_id, "project": "/home/sam/orders-app", "harness": "opencode", "provider": "fakeprovider",
        "model": "fake-model", "started": "2026-10-10T12:00:00+00:00"}))
    (where / progress.LOG).write_text("\n".join(_a_step("tool-calls") + _a_step("tool-calls")) + "\n")
    return run_id


def test_progress_says_the_first_three_with_so_far_of_a_run_still_going_and_not_the_fourth(machine, capsys):
    run_id = _a_run_still_going(machine)
    told = progress.read(run_id)
    assert told["ended"] is None and told["steps"] == 2, told
    lines = progress.said(told)
    assert _after(lines, "2 step(s) finished so far: ", 3) == [
        "This attempt so far: 336 tokens moved to the delegate and 1,200 cache reads, as opencode counted them.",
        "Its session now stands at 723 tokens. Every further step in this session sends all of that again.",
        "opencode's own figure for this attempt so far is 1.00. That is opencode's sum from its own price list, not "
        "your bill.",
    ], lines
    assert not any(line.startswith("By the same figure") for line in lines), lines
    assert not any("reported a cost" in line or "its own unit" in line for line in lines), lines


def test_progress_says_so_far_of_a_real_run_under_way_from_what_its_harness_has_said(ready):
    """The same, off the fake's own stream while it is still writing it. How many steps had finished at
    the look is the machine's to say, so the numbers expected are worked out from that one look."""
    from test_progress import Delegating, until

    machine, repo = ready
    fake_conf(machine, steps=60, slow=0.2, cost=0.5)
    going = Delegating(machine, repo)
    try:
        run_id = going.run_id()

        def a_look_with_a_step_finished():
            told = progress.read(run_id)
            return told if told["steps"] and told["ended"] is None else None

        told = until(a_look_with_a_step_finished, "no look found a finished step while the run was going", within=60)
        lines = progress.said(told)
    finally:
        going.stop()
        going.ended(within=60)
    usage = told["usage"]
    assert _after(lines, f"{told['steps']} step(s) finished so far: ", 3) == [
        f"This attempt so far: {usage['input'] + usage['output']:,} tokens moved to the delegate and "
        f"{usage['cache']['read']:,} cache reads, as opencode counted them.",
        "Its session now stands at 723 tokens. Every further step in this session sends all of that again.",
        f"opencode's own figure for this attempt so far is {usage['cost']:,.2f}. That is opencode's sum from its own "
        "price list, not your bill.",
    ], lines
    assert not any(line.startswith("By the same figure") for line in lines), lines


def test_the_old_cost_line_is_gone_and_nothing_else_says_a_cost(ready):
    assert not hasattr(progress, "_cost_said"), "the function that worded the old cost line is still there"
    fake_conf(ready[0], steps=1, cost=0.0989934)
    account, _ = go(ready)
    lines = progress.said(progress.read(account["run"]))
    assert "opencode's own figure for this attempt is 0.10. That is opencode's sum from its own price list, not " \
           "your bill." in lines, lines
    assert not any("reported a cost" in line or "its own unit" in line or "0.0989934" in line for line in lines)


def test_progress_read_never_works_the_lines_out(ready, monkeypatch):
    """The lines are worked out where they are SAID. `progress.read` is asked again and again, by `runs`
    and the console of every unfinished run: it must never read every run record there is, nor a task's
    attempts, on its own account."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    asked = []
    monkeypatch.setattr(progress, "used_said", lambda *args, **kwargs: asked.append("used_said") or [])
    monkeypatch.setattr(progress, "_records_that_read", lambda: asked.append("the walk") or {})
    told = progress.read(account["run"])
    assert asked == [], f"`progress.read` worked them out: {asked}"
    assert not any(isinstance(value, str) and value.startswith(OPENINGS) for value in told.values())


# --- never a point of failure ----------------------------------------------------------------------


def _todays_closing_words(run_id: str, record: dict, used=()) -> list[str]:
    """A finished run's closing words as they were before these lines existed, spelled out here from
    the same pieces `waiting.ended_said` has always joined, then the one next command. With `used`,
    those of the sentences that are said, straight after the first line and nowhere else."""
    told = progress.read(run_id)
    return [f"opencode finished in {record['seconds']}s. Its copy is at {record['copy']}.",
            *used,
            f"Its last words: {progress._quoted(record['message'])}",
            *progress.all_asked_said(told), *waiting.unanswered_said(run_id, told), *progress.evidence_said(told),
            f"routemark judge --run {run_id}"]


# Each sentence stands on its own (the founder's "2 A" of 2026-10-11: leave out only the sentence that
# cannot be worked out). Whatever goes wrong while one is worked out costs that one: never another of
# them, never a word of the closing lines that were there before, never the exit code, never a traceback.


def test_with_the_walk_made_to_raise_wait_leaves_out_the_fourth_sentence_only_and_exits_as_it_did(
        ready, capsys, monkeypatch):
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    run_id = account["run"]
    code, with_them = _waited(run_id, capsys)
    assert code == 0 and _after(with_them, "opencode finished in ", 4) == THREE_STEPS_AT_HALF, with_them

    def raising():
        raise RuntimeError("the walk over the run records broke")

    monkeypatch.setattr(progress, "_records_that_read", raising)
    code, without = _waited(run_id, capsys)
    assert code == 0, "the exit code changed"
    assert without == _todays_closing_words(run_id, record_of(ready[0], run_id), THREE_STEPS_AT_HALF[:3]), without
    assert without == [line for line in with_them if line != THREE_STEPS_AT_HALF[3]]


def test_with_the_reading_of_a_tasks_attempts_made_to_raise_delegate_leaves_out_the_fourth_sentence_only(
        ready, capsys, monkeypatch):
    from routemark import measure

    def raising(*_args, **_kwargs):
        raise OSError("an earlier attempt's record would not open")

    monkeypatch.setattr(measure, "_chain", raising)
    fake_conf(ready[0], steps=3, cost=0.5)
    code, lines, errors = _delegated(ready, capsys)
    run_id = _the_one_run(ready[0])
    assert code == 0, lines + errors
    assert "Traceback" not in "\n".join(lines + errors)
    closing = lines[lines.index(next(line for line in lines if line.startswith("opencode finished in "))):]
    assert closing == _todays_closing_words(run_id, record_of(ready[0], run_id), THREE_STEPS_AT_HALF[:3]), closing


def test_a_record_with_a_list_where_usage_should_be_is_said_its_sessions_size_and_ends_as_it_did(ready, capsys):
    """The three sentences made of the usage are left out. The session's size is the record's own last
    step's, so that one is said; every other closing line and the exit code are what they were."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    run_id = account["run"]
    where = ready[0] / "state" / "runs" / run_id / "run.json"
    where.write_text(json.dumps({**record_of(ready[0], run_id), "usage": [369, 135, 1800]}))
    code, lines = _waited(run_id, capsys)
    assert code == 0, lines
    assert lines == _todays_closing_words(run_id, record_of(ready[0], run_id), [THREE_STEPS_AT_HALF[1]]), lines


def test_a_record_with_nothing_any_sentence_is_made_of_ends_exactly_as_it_did(ready, capsys):
    """A list where the usage should be and no pair on its last step, and no kept log to read one from:
    none of the four can be worked out, and the closing words are exactly what they were before."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    run_id = account["run"]
    record = record_of(ready[0], run_id)
    where = ready[0] / "state" / "runs" / run_id
    (where / "run.json").write_text(json.dumps({**record, "usage": [369, 135, 1800], "last_step": {
        name: value for name, value in record["last_step"].items() if name not in ("input", "cache_read")}}))
    (where / progress.LOG).write_text("")
    code, lines = _waited(run_id, capsys)
    assert _none_of_them(lines), lines
    assert lines == _todays_closing_words(run_id, record_of(ready[0], run_id)), lines


def test_with_one_sentences_working_out_made_to_raise_progress_still_says_everything_else(ready, monkeypatch):
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    told = progress.read(account["run"])
    with_them = progress.said(told)

    def raising(*_args, **_kwargs):
        raise RuntimeError("what the first sentence is worked out from broke")

    monkeypatch.setattr(progress, "_what_an_attempt_counted", raising)
    assert progress.said(told) == [line for line in with_them if line != THREE_STEPS_AT_HALF[0]]


# --- narrow, through the commands ------------------------------------------------------------------

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # a provider key's own shape, built here: no literal in the repository


@pytest.mark.parametrize("place", [("usage", "input"), ("usage", "output"), ("usage", "cache", "read"),
                                   ("usage", "cost"), ("last_step", "input"), ("last_step", "cache_read")])
def test_a_credential_where_a_number_should_be_on_the_record_is_never_printed_by_wait(ready, capsys, place):
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    run_id = account["run"]
    record = record_of(ready[0], run_id)
    inner = record
    for name in place[:-1]:
        inner = inner[name]
    inner[place[-1]] = SYNTHETIC_KEY
    (ready[0] / "state" / "runs" / run_id / "run.json").write_text(json.dumps(record))
    code, lines = _waited(run_id, capsys)
    assert code == 0, lines
    assert SYNTHETIC_KEY not in "\n".join(lines), lines
    for line in lines:
        if line.startswith(OPENINGS) or "own figure" in line:
            assert credentials.redact(line) == line, "the remover changed a line of these"


# --- nothing new in a --json document, and nothing new leaves the machine --------------------------


def test_no_json_document_gains_a_key_but_the_pair_on_last_step(ready, capsys):
    fake_conf(ready[0], steps=3, cost=0.5)
    code, _, _ = _delegated(ready, capsys)
    run_id = _the_one_run(ready[0])
    kept = record_of(ready[0], run_id)
    pair = {"input": 123, "cache_read": 600}
    capsys.readouterr()
    for command, beside in ((["progress", "--run", run_id, "--json"], None),
                            (["wait", "--run", run_id, "--no-judge", "--json"], {"next"})):
        assert cli.main(command) == 0
        printed = capsys.readouterr().out
        assert _none_of_them(printed.splitlines()) and "own figure" not in printed, printed
        document = json.loads(printed)
        assert {name: document["last_step"][name] for name in pair} == pair
        if beside is not None:
            assert set(document) == set(progress.read(run_id)) | beside, "`wait --json` gained a key"
    assert set(kept["last_step"]) - set(pair) == {"reason", "output", "said", "called_a_tool", "thought"}
    # `delegate --json` prints the run's record with the two facts it has always put beside it.
    machine, repo = ready
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)), "--harness", "opencode",
                     "--provider", "fakeprovider", "--model", "fake-model", "--no-judge", "--json"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert set(printed) == set(record_of(machine, printed["run"])) | {"log", "read_command"}, sorted(printed)


def _summary_bytes(capsys, monkeypatch) -> str:
    from routemark import summary

    monkeypatch.setattr(summary, "_made_now", lambda: "2026-10-11T09:00:00+00:00")
    capsys.readouterr()
    assert cli.main(["summary", "--json"]) == 0
    return capsys.readouterr().out


def test_summary_json_is_byte_for_byte_what_it_is_without_the_pair_on_last_step(ready, capsys, monkeypatch):
    """TEAM-1: the one document that may leave a machine carries no `last_step`. Since M4b (TEAM-1 reworded
    2026-10-12) the pair is read for one number and nothing else: the size the session stood at, an ended
    attempt's `session`, which is null without the pair. Byte for byte, that is the only difference."""
    fake_conf(ready[0], steps=3, cost=0.5)
    account, _ = go(ready)
    where = ready[0] / "state" / "runs" / account["run"] / "run.json"
    with_the_pair = record_of(ready[0], account["run"])
    assert "cache_read" in with_the_pair["last_step"]
    printed = _summary_bytes(capsys, monkeypatch)
    without = {**with_the_pair, "last_step": {name: value for name, value in with_the_pair["last_step"].items()
                                              if name not in ("input", "cache_read")}}
    where.write_text(json.dumps(without))
    then = json.loads(printed)
    [row] = [row for row in then["attempts"] if row["run"] == account["run"]]
    size = row["session"]
    assert size == with_the_pair["last_step"]["input"] + with_the_pair["last_step"]["cache_read"], row
    then = {**then, "attempts": [{**row, "session": None} if row["run"] == account["run"] else row
                                 for row in then["attempts"]]}
    assert json.loads(_summary_bytes(capsys, monkeypatch)) == then
    assert '"last_step"' not in printed and "By the same figure" not in printed and "own figure" not in printed
    assert '"cost"' not in printed, "the harness's cost is in the document that leaves the machine"
    assert Path(where).is_file()


# --- the same without its session, after every carry-on command (DELEG-8, MEAS-9) -------------------
#
# His A of 2026-10-13 to the new session on a continuation: "the line that states the session's size is
# followed by the filled-in command that carries on without it." One function words it,
# `progress.without_its_session_said`; each place that prints a command carrying a run on with `--after`
# says it straight after that command, where the size is known, and nowhere else. A run of the fake's
# stands at 123 sent fresh and 600 re-read on its last step: 723.


def without_its_session(command: str, size: int = 723) -> str:
    """The line, as the founder is shown it on the sheet."""
    return f"The same without its session, which stands at {size:,} tokens: `{command} --new-session`."


A_SIZED_RECORD = {"run": "20261013T080000-d2d2d2", "project": "/home/sam/orders-app", "harness": "opencode",
                  "session": "ses_fake00000000000000000000001",
                  "last_step": {"reason": "stop", "input": 123, "cache_read": 600}}
A_CARRY_ON = 'routemark delegate --project /home/sam/orders-app --after 20261013T080000-d2d2d2 --budget "$NEW_BUDGET"'


def test_the_line_is_the_carry_on_command_with_new_session_beside_the_sessions_size():
    assert progress.without_its_session_said(A_SIZED_RECORD, A_CARRY_ON) == without_its_session(A_CARRY_ON)
    bigger = {**A_SIZED_RECORD, "last_step": {"input": 1234, "cache_read": 1234567}}
    assert progress.without_its_session_said(bigger, A_CARRY_ON) == without_its_session(A_CARRY_ON, 1235801)


@pytest.mark.parametrize("record", [
    {**A_SIZED_RECORD, "last_step": {"reason": "stop"}},
    {**A_SIZED_RECORD, "last_step": {"input": 123}},
    {**A_SIZED_RECORD, "last_step": {"input": "123", "cache_read": 600}},
    {**A_SIZED_RECORD, "last_step": None},
    {key: value for key, value in A_SIZED_RECORD.items() if key != "last_step"},
    {**A_SIZED_RECORD, "session": None},
    {**A_SIZED_RECORD, "session": "  "},
    {**A_SIZED_RECORD, "session": ["ses_1"]},
    None,
    ["not", "a", "record"],
], ids=["no pair", "half a pair", "a word for a number", "no last step", "no last step at all", "no session",
        "a blank session", "a list for a session", "no record", "a list for a record"])
def test_it_is_left_out_where_the_size_or_the_session_cannot_be_worked_out(record):
    assert progress.without_its_session_said(record, A_CARRY_ON) is None


@pytest.mark.parametrize("command", [None, "routemark judge --run 20261013T080000-d2d2d2",
                                     "routemark abandon --run 20261013T080000-d2d2d2", ["--after"]])
def test_it_is_left_out_beside_a_command_that_carries_no_run_on(command):
    assert progress.without_its_session_said(A_SIZED_RECORD, command) is None


def test_it_is_never_a_point_of_failure(monkeypatch):
    def raising(*_):
        raise RuntimeError("the size would not read")

    monkeypatch.setattr(progress, "_what_the_last_step_was_sent", raising)
    assert progress.without_its_session_said(A_SIZED_RECORD, A_CARRY_ON) is None


def test_the_line_is_worded_in_one_place():
    source = Path(progress.__file__).parent
    holding = [path.name for path in sorted(source.rglob("*.py")) if "The same without its session" in path.read_text()]
    assert holding == ["progress.py"], holding
    assert Path(progress.__file__).read_text().count("The same without its session") == 1


def test_wait_and_delegate_say_it_of_a_held_run_straight_after_approve_more(ready, capsys):
    from routemark import delegate

    run_id, held = _a_held_record(ready)
    approve = progress.budget_command(run_id, held["project"])
    expected = f"To approve more: `{approve}`. {without_its_session(approve)} $NEW_BUDGET stands for "
    code, lines = _waited(run_id, capsys)
    assert code == waiting.EXIT_STILL_RUNNING, lines
    assert any(line.startswith(expected) for line in lines), lines
    _, next_action = delegate._what_a_hold_says(held)
    assert expected in next_action, next_action
    assert next_action.count("--new-session") == 1, next_action


def test_progress_and_runs_say_it_of_a_held_run_after_approve_more(ready, capsys):
    run_id, held = _a_held_record(ready)
    approve = progress.budget_command(run_id, held["project"])
    for command in (["progress", "--run", run_id], ["runs"]):
        capsys.readouterr()
        assert cli.main(command) == 0
        printed = [line.strip() for line in capsys.readouterr().out.splitlines()]
        [at] = [number for number, line in enumerate(printed)
                if line == f"To approve more (the Controller's): {approve}"]
        assert printed[at + 1] == without_its_session(approve), printed
        assert sum("--new-session" in line for line in printed) == 1, printed


def test_wait_says_it_of_a_run_stopped_by_hand_after_the_change_of_course_and_after_its_question(ready, capsys):
    from routemark import stop

    run_id, stopped = _a_record_stopped_by_hand(
        ready, stopped={"at": "2026-10-11T08:59:00+00:00", "by": "Sam", "signal": "SIGTERM", "pid": 1},
        questions=[A_QUESTION])
    change = stop._a_change_of_course(run_id, stopped)
    answer = progress.carry_on_command(run_id, stopped["project"])
    code, lines = _waited(run_id, capsys)
    assert code == 1, lines
    said = " ".join(lines)
    assert f"`{change}`. {without_its_session(change)} $INSTRUCTION_FILE stands for" in said, said
    assert f"`{answer}`. {without_its_session(answer)} $ANSWER_FILE stands for" in said, said
    assert said.count("--new-session") == 2, said


def test_delegates_own_words_for_a_stop_by_hand_say_it_after_the_change_of_course(ready):
    from routemark import delegate, stop

    run_id, stopped = _a_record_stopped_by_hand(
        ready, interrupted={"at": "2026-10-11T08:59:00+00:00", "by": "SIGINT", "terminal": True})
    change = stop._a_change_of_course(run_id, stopped)
    _, next_action = delegate._what_a_stop_by_hand_says(stopped)
    assert f"`{change}`. {without_its_session(change)} $INSTRUCTION_FILE stands for" in next_action, next_action


def test_progress_says_it_after_the_command_that_carries_an_ended_runs_question_on(ready, capsys):
    run_id, stopped = _a_record_stopped_by_hand(ready, questions=[A_QUESTION])
    answer = progress.carry_on_command(run_id, stopped["project"])
    capsys.readouterr()
    assert cli.main(["progress", "--run", run_id]) == 0
    said = " ".join(capsys.readouterr().out.split())
    assert f"`{answer}`. {without_its_session(answer)} $ANSWER_FILE stands for" in said, said


def test_none_of_the_places_says_it_where_the_size_is_not_known(ready, capsys):
    from routemark import delegate

    run_id, held = _a_held_record(ready)
    record = {**held, "last_step": {"reason": "stop"}, "questions": [A_QUESTION]}
    where = ready[0] / "state" / "runs" / run_id
    (where / "run.json").write_text(json.dumps(record))
    (where / progress.LOG).unlink()  # where a record has no size, `progress` reads one off the kept log
    for command in (["wait", "--run", run_id, "--no-judge"], ["progress", "--run", run_id], ["runs"]):
        capsys.readouterr()
        cli.main(command)
        printed = capsys.readouterr().out
        assert "--new-session" not in printed and "The same without its session" not in printed, (command, printed)
    _, next_action = delegate._what_a_hold_says(record)
    assert "--new-session" not in next_action, next_action
