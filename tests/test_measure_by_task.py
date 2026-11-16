"""The Controller's own usage per task, read turn by turn out of one Controller session (MEAS-7, MEAS-2, MEAS-3).

The founder's two answers of 2026-09-30 (`docs/requirements.md`, "Founder answers, 2026-09-30"):

1. "A turn that falls inside two tasks' windows: B, to the task it names, else split. A turn whose
   tool call names a run (routemark judge --run X, verdict, merge, progress, wait, or the delegate
   that made X) belongs to that run's task, exactly; a turn that names none is divided equally
   between the tasks whose windows hold it, and that share is said to be approximate. The sum over
   tasks equals the session."
2. "Where a task's window starts: B, at the first turn that wrote the contract. Routemark finds the
   earliest Controller turn whose written text matches the run record's contract (contract.task,
   scope, acceptance) and opens the window there; where no turn matches, the window opens at
   --began (else the first attempt's start) as today, and says so. The Controller does nothing
   more."

And his answers of 2026-10-01 (`docs/requirements.md`, "Founder answers, 2026-10-01"):

3. The nine parked questions, A: "the window opens at the EARLIER of --began and the contract
   turn; the turn that wrote the contract is placed exactly, like a --run turn; stop, attribute
   and abandon name a run."
4. The baseline, A: "this machine's direct runs, measured the same way".
5. Subagents, A: "Claude Code's subagent transcripts beside the session are read, and a
   subagent's turns inside a direct run's window count into that run."

Everything here is a SYNTHETIC transcript written into pytest's own temporary directory, and
synthetic run records handed straight to the function: nothing reads `~/.claude` or
`~/.routemark`, and nothing is recorded anywhere. `measure.by_task` is a reading, called in
process; `measure.claude_usage` (`tests/test_claude_usage.py`) is what reads it for `report`.
"""

from __future__ import annotations

import json
from pathlib import Path

from routemark import credentials, measure

A1, A2 = "20260929T100000-aaaaaa", "20260929T101500-aaaaab"
B1 = "20260929T100500-bbbbbb"

TASK_A = ("Add the child profile API: create, list, read, change and delete a child profile in the "
          "signed-in parent's account, with every route requiring a verified email.")
TASK_B = ("Build the sign-up screen and its generated API client: an email and password form, the "
          "verify-email step, and a test for each of the three error answers the server gives.")

OPUS, SONNET = "claude-opus-5-5", "claude-sonnet-5"


def _turn(message_id, at, *, model=OPUS, input=0, output=0, write=0, read=0, tools=(), repeats=1,
          result_at=None):
    """One assistant message, repeated `repeats` times as Claude Code does (one line per block).

    `result_at`, when given, adds the user line that carries its tool calls' results, at that time:
    what tells how long a tool call was running.
    """
    content = [{"type": "tool_use", "id": f"toolu_{message_id}_{n}", "name": name, "input": given}
               for n, (name, given) in enumerate(tools)] or [{"type": "text", "text": "thinking"}]
    line = {"type": "assistant", "sessionId": "s-1", "timestamp": at,
            "message": {"id": message_id, "model": model, "content": content,
                        "usage": {"input_tokens": input, "output_tokens": output,
                                  "cache_creation_input_tokens": write,
                                  "cache_read_input_tokens": read}}}
    lines = [line] * repeats
    if result_at is not None:
        lines.append({"type": "user", "sessionId": "s-1", "timestamp": result_at,
                      "message": {"role": "user", "content": [
                          {"type": "tool_result", "tool_use_id": block["id"], "content": "done"}
                          for block in content if block["type"] == "tool_use"]}})
    return lines


def _bash(command):
    return ("Bash", {"command": command})


def _transcript(tmp_path, *turns) -> Path:
    path = tmp_path / "session.jsonl"
    lines = [{"type": "user", "sessionId": "s-1", "timestamp": "2026-09-29T09:00:00.000Z",
              "message": {"role": "user", "content": "go"}}]
    for turn in turns:
        lines += turn
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


SCOPE, ACCEPTANCE = ["backend/"], ["pytest passes"]


def _contract(task, scope=SCOPE, acceptance=ACCEPTANCE):
    """A whole contract as the Controller writes it: TOML, with the record's task, scope and acceptance."""
    return (f'task = """\n{task}\n"""\n'
            f"scope = {json.dumps(list(scope))}\n"
            f"acceptance = {json.dumps(list(acceptance))}\n")


def _record(run_id, started, task, *, began=None, after=None, merged=None, scope=SCOPE,
            acceptance=ACCEPTANCE):
    record = {"run": run_id, "started": started,
              "contract": {"task": task, "scope": list(scope), "acceptance": list(acceptance)}}
    if began:
        record["task"] = {"began": began, "estimate_tokens": 10000}
    if after:
        record["after"] = after
    if merged:
        record["merge"] = {"at": merged, "commit": "0" * 40, "branch": "refs/heads/main"}
    return record


def _task_a():
    return [(A1, _record(A1, "2026-09-29T10:00:00+00:00", TASK_A, began="2026-09-29T09:59:30+00:00")),
            (A2, _record(A2, "2026-09-29T10:15:00+00:00", TASK_A, after=A1,
                         merged="2026-09-29T10:30:00+00:00"))]


def _task_b():
    return [(B1, _record(B1, "2026-09-29T10:05:00+00:00", TASK_B, began="2026-09-29T10:04:50+00:00",
                         merged="2026-09-29T10:40:00+00:00"))]


def _fresh(counters):
    return counters["input"] + counters["output"] + counters["cache_write"]


def _summed(task):
    """A task's counters, summed over its models."""
    total = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    for counters in task["by_model"].values():
        for name in total:
            total[name] += counters[name]
    return total


# --- answer 1: to the task it names, else split ------------------------------


def _two_overlapping_tasks(tmp_path):
    return _transcript(
        tmp_path,
        # A's contract, written before A's --began: A's window opens here.
        _turn("m1", "2026-09-29T09:58:00.000Z", output=400, write=100, read=1000,
              tools=[("Write", {"file_path": "/private/tmp/x/task-a.toml", "content": _contract(TASK_A)})]),
        # The delegate that made A1: the last turn before A1's start, and a delegate command.
        _turn("m2", "2026-09-29T09:59:58.000Z", output=50, write=10, read=1100,
              tools=[_bash("T=/private/tmp/x && routemark delegate --project /p --task $T/task-a.toml")],
              result_at="2026-09-29T10:00:03.000Z"),
        # B's contract.
        _turn("m3", "2026-09-29T10:03:00.000Z", output=300, write=60, read=1200,
              tools=[("Write", {"file_path": "/private/tmp/x/task-b.toml", "content": _contract(TASK_B)})]),
        # Names B1, inside both windows: B's alone, exactly.
        _turn("m4", "2026-09-29T10:10:00.000Z", output=70, write=0, read=1300,
              tools=[_bash(f"routemark wait --run {B1} --wait-up-to 9m 2>&1 | tail -5")]),
        # Names A1: A's alone, exactly. Repeated three times, as a real transcript repeats it.
        _turn("m5", "2026-09-29T10:12:00.000Z", output=90, write=0, read=1400, repeats=3,
              tools=[_bash(f"J=/private/tmp/j.txt; routemark judge --run {A1} > $J; tail -3 $J")]),
        # Names nothing, inside both windows: split, approximately. Odd numbers, on purpose.
        _turn("m6", "2026-09-29T10:20:00.000Z", model=SONNET, input=3, output=101, write=0, read=1501,
              tools=[_bash("git log --oneline | head")]),
        # Names nothing, inside B's window only (A merged at 10:30): B's, whole.
        _turn("m7", "2026-09-29T10:35:00.000Z", output=40, write=0, read=1600),
        # Outside every window: nobody's.
        _turn("m8", "2026-09-29T11:00:00.000Z", output=99999, write=99999, read=99999,
              tools=[_bash(f"routemark judge --run {A1}")]),
    )


def test_a_turn_that_names_a_run_is_that_tasks_alone_and_one_that_names_none_is_split(tmp_path):
    read = measure.by_task(_two_overlapping_tasks(tmp_path), [_task_a(), _task_b()])
    a, b = read["tasks"]
    assert a["task_run"] == A1 and b["task_run"] == B1
    # A, exactly: the turn that wrote A's contract (m1's 400 and its 100 write), the delegate that
    # made A1 (m2's own 50, and its write of 10 after m1), m3's cache write (60: taking in m2's
    # result, the delegate's output) and the judge of A1 (m5's 90, counted once for three lines).
    assert a["exact"]["fresh"] == 400 + 100 + 50 + 10 + 60 + 90
    # B, exactly: the turn that wrote B's contract (m3's own 300, inside A's window too) and the
    # wait on B1.
    assert b["exact"]["fresh"] == 300 + 70
    # m6 (3 + 101) names no run and is split between the two: nobody gets a token twice.
    assert a["shared"]["fresh"] + b["shared"]["fresh"] == 104
    assert a["shared"]["cache_read"] + b["shared"]["cache_read"] == 1501
    assert abs(a["shared"]["fresh"] - b["shared"]["fresh"]) <= 4  # one token per counter at most
    # m7 is B's whole: only B's window holds it, and it names nothing.
    assert a["alone"]["fresh"] == 0
    assert b["alone"]["fresh"] == 40
    # m8, outside every window, is in nobody's figure.
    assert a["fresh"] < 99999 and b["fresh"] < 99999


def test_the_sum_over_tasks_is_every_turn_inside_any_window_counted_once(tmp_path):
    read = measure.by_task(_two_overlapping_tasks(tmp_path), [_task_a(), _task_b()])
    inside = {"input": 3, "output": 400 + 50 + 300 + 70 + 90 + 101 + 40,
              "cache_write": 100 + 10 + 60, "cache_read": 1000 + 1100 + 1200 + 1300 + 1400 + 1501 + 1600}
    summed = {name: sum(_summed(task)[name] for task in read["tasks"]) for name in inside}
    assert summed == inside
    assert read["in_windows"] == {"fresh": _fresh(inside), "cache_read": inside["cache_read"]}
    for task in read["tasks"]:
        assert task["fresh"] == _fresh(_summed(task))
        assert task["fresh"] == task["exact"]["fresh"] + task["alone"]["fresh"] + task["shared"]["fresh"]
        assert task["cache_read"] == _summed(task)["cache_read"]


def test_a_tasks_figure_is_kept_by_model(tmp_path):
    read = measure.by_task(_two_overlapping_tasks(tmp_path), [_task_a(), _task_b()])
    a, b = read["tasks"]
    assert set(a["by_model"]) == {OPUS, SONNET}
    assert a["by_model"][SONNET]["output"] + b["by_model"][SONNET]["output"] == 101
    assert a["by_model"][SONNET]["input"] + b["by_model"][SONNET]["input"] == 3


def test_the_shared_part_is_said_to_be_approximate(tmp_path):
    read = measure.by_task(_two_overlapping_tasks(tmp_path), [_task_a(), _task_b()])
    said = " ".join(read["tasks"][0]["notes"])
    assert "approximate" in said.lower()


def test_a_turn_naming_a_run_whose_window_does_not_hold_it_names_none(tmp_path):
    """A judge of A after A's merge, inside B's window: not A's (outside A's window), so B's whole."""
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:35:00.000Z", output=30, read=500,
              tools=[_bash(f"routemark judge --run {A1}")]))
    read = measure.by_task(session, [_task_a(), _task_b()])
    a, b = read["tasks"]
    assert a["fresh"] == 0
    assert b["alone"]["fresh"] == 30 and b["exact"]["fresh"] == 0


def test_the_commands_the_founder_named_name_a_run(tmp_path):
    """His list, with `stop`, `attribute` and `abandon` added on 2026-10-01; anything else names none."""
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:20:00.000Z", output=10,
              tools=[_bash(f"routemark stop --run {A1}")]),
        _turn("m2", "2026-09-29T10:21:00.000Z", output=20,
              tools=[_bash(f"routemark verdict --run {B1} fail --harness claude-code \\\n --blocking 'x'")]),
        _turn("m3", "2026-09-29T10:22:00.000Z", output=40,
              tools=[_bash(f"routemark merge --run {A2} --verdict pass --tree abc")]),
        _turn("m4", "2026-09-29T10:23:00.000Z", output=80,
              tools=[_bash(f"cd /p && routemark progress --run {B1} | tail")]),
        _turn("m5", "2026-09-29T10:24:00.000Z", output=160,
              tools=[_bash(f"routemark attribute --run {B1} --harness")]),
        _turn("m6", "2026-09-29T10:25:00.000Z", output=320,
              tools=[_bash(f"routemark abandon --run {A1}")]),
        # Not a command that takes a run: it names none, and is split.
        _turn("m7", "2026-09-29T10:26:00.000Z", output=640,
              tools=[_bash(f"routemark runs # {A1}")]),
    )
    a, b = measure.by_task(session, [_task_a(), _task_b()])["tasks"]
    assert a["exact"]["fresh"] == 10 + 40 + 320 and b["exact"]["fresh"] == 20 + 80 + 160
    assert a["shared"]["fresh"] + b["shared"]["fresh"] == 640


def test_the_delegate_turn_that_made_a_run_is_found_by_the_runs_start(tmp_path):
    """A `routemark delegate` names no run id: it made the run that started while it was running."""
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:04:55.000Z", output=10, tools=[_bash("echo thinking about B")],
              result_at="2026-09-29T10:04:55.100Z"),
        # Made B1 (started 10:05:00): running from 10:04:59.5 until its answer at 10:09:00.
        _turn("m2", "2026-09-29T10:04:59.500Z", output=20,
              tools=[_bash("routemark delegate --project /p --task /private/tmp/b.toml --wait-up-to 9m")],
              result_at="2026-09-29T10:09:00.000Z"),
        # A second delegate later, over by 10:10:03, before A2 started (10:15): it made nothing here.
        _turn("m3", "2026-09-29T10:10:00.000Z", output=40,
              tools=[_bash("routemark delegate --project /p --task /private/tmp/c.toml")],
              result_at="2026-09-29T10:10:03.000Z"),
    )
    a, b = measure.by_task(session, [_task_a(), _task_b()])["tasks"]
    assert b["exact"]["fresh"] == 20
    assert a["exact"]["fresh"] == 0
    assert a["shared"]["fresh"] + b["shared"]["fresh"] == 10 + 40


def test_a_delegate_that_had_answered_before_the_run_started_made_nothing(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:04:55.000Z", output=20,
              tools=[_bash("routemark delegate --project /p --task /private/tmp/b.toml &")],
              result_at="2026-09-29T10:04:55.500Z"),
        _turn("m2", "2026-09-29T10:04:58.000Z", output=10, tools=[_bash("sleep 1")]),
    )
    a, b = measure.by_task(session, [_task_a(), _task_b()])["tasks"]
    assert b["exact"]["fresh"] == 0


def test_a_cache_write_goes_where_the_turn_before_it_went(tmp_path):
    """The write is the cost of taking in the previous turn's tool result: a judge of A's output."""
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:12:00.000Z", output=5, tools=[_bash(f"routemark judge --run {A1}")]),
        _turn("m2", "2026-09-29T10:12:30.000Z", output=10, write=5000, tools=[_bash("git status")]),
    )
    a, b = measure.by_task(session, [_task_a(), _task_b()])["tasks"]
    assert a["exact"]["fresh"] == 5 + 5000
    assert a["shared"]["fresh"] + b["shared"]["fresh"] == 10
    assert a["fresh"] + b["fresh"] == 5 + 10 + 5000


# --- answer 2: where a task's window opens ------------------------------------


def test_the_window_opens_at_the_first_turn_that_wrote_the_contract(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m0", "2026-09-29T09:50:00.000Z", output=7, tools=[_bash("ls")]),
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/x/task-a.toml", "content": _contract(TASK_A)})]),
        # Written again later: the earliest wins.
        _turn("m2", "2026-09-29T09:57:00.000Z", output=30,
              tools=[_bash(f"cat > /private/tmp/x/again.toml <<'EOF'\ntask = '''\n{TASK_A}\n'''\n"
                           "scope = ['backend/']\nacceptance = ['pytest passes']\nEOF")]),
    )
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "contract"
    assert a["window"]["from"].startswith("2026-09-29T09:55:00")
    assert a["fresh"] == 400 + 30  # m0 is before the window; m1 and m2 are inside it
    assert a["window"]["why"]


def test_the_contract_is_matched_through_its_file_format_too(tmp_path):
    """A task or acceptance text with a quote in it is escaped in TOML; the written text still matches."""
    quoted = TASK_A + ' Say "no" to an unverified email.'
    accepted = 'GET /children answers "401" without a verified email'
    chain = [(A1, _record(A1, "2026-09-29T10:00:00+00:00", quoted, merged="2026-09-29T10:30:00+00:00",
                          acceptance=[accepted]))]
    escaped = quoted.replace('"', '\\"')
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/task.toml",
                                "content": f'task = "{escaped}"\nscope = ["backend/"]\n'
                                           f"acceptance = [{json.dumps(accepted)}]\n"})]))
    a = measure.by_task(session, [chain])["tasks"][0]
    assert a["window"]["opened"] == "contract"


SYNTHETIC_KEY = "sk-" + "z9Y8x7W6v5U4t3S2" * 2


def _as_recorded(task, scope=SCOPE, acceptance=ACCEPTANCE):
    """The contract as `delegate` keeps it on the record: every text through the remover (SAFE-4)."""
    return (credentials.redact(task), [credentials.redact(entry) for entry in scope],
            [credentials.redact(entry) for entry in acceptance])


def test_a_contract_holding_a_value_the_record_keeps_removed_is_still_found(tmp_path):
    """The record keeps the contract after the remover; the turn wrote it as it was.

    On the fixes session of 1 October a task naming a local database URL with its password was kept
    on the record with the password removed, so no turn's text held the record's task and the window
    fell back to --began. The turn's text is read the way the record was kept.
    """
    task = TASK_A + f" The test key is {SYNTHETIC_KEY}, a placeholder."
    accepted = [f"no file holds {SYNTHETIC_KEY}"]
    kept_task, kept_scope, kept_acceptance = _as_recorded(task, acceptance=accepted)
    assert SYNTHETIC_KEY not in kept_task and SYNTHETIC_KEY not in kept_acceptance[0]  # the remover took it
    chain = [(A1, _record(A1, "2026-09-29T10:00:00+00:00", kept_task, merged="2026-09-29T10:30:00+00:00",
                          scope=kept_scope, acceptance=kept_acceptance))]
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[_bash(f"cat > /private/tmp/x/task.toml <<'EOF'\n{_contract(task, acceptance=accepted)}EOF")]))
    a = measure.by_task(session, [chain])["tasks"][0]
    assert a["window"]["opened"] == "contract"
    assert a["exact"]["fresh"] == 400


def test_a_contract_holding_a_removed_value_is_found_through_its_file_format_too(tmp_path):
    task = TASK_A + f' Say "no" to {SYNTHETIC_KEY}.'
    kept_task, kept_scope, kept_acceptance = _as_recorded(task)
    chain = [(A1, _record(A1, "2026-09-29T10:00:00+00:00", kept_task, merged="2026-09-29T10:30:00+00:00",
                          scope=kept_scope, acceptance=kept_acceptance))]
    escaped = task.replace('"', '\\"')
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/task.toml",
                                "content": f'task = "{escaped}"\nscope = ["backend/"]\n'
                                           'acceptance = ["pytest passes"]\n'})]))
    a = measure.by_task(session, [chain])["tasks"][0]
    assert a["window"]["opened"] == "contract"


def test_an_acceptance_entry_holding_a_removed_value_and_a_quote_is_found_through_its_file_format(tmp_path):
    """An acceptance entry is escaped in TOML (its quote) and kept removed on the record (its key).

    Only reading the file as TOML finds the quote, and only reading that entry the way the record
    keeps it finds the key: both at once, in a list entry, not in the task.
    """
    accepted = f'GET /children answers "401" for {SYNTHETIC_KEY}'
    kept_task, kept_scope, kept_acceptance = _as_recorded(TASK_A, acceptance=[accepted])
    assert SYNTHETIC_KEY not in kept_acceptance[0]  # the remover took it
    chain = [(A1, _record(A1, "2026-09-29T10:00:00+00:00", kept_task, merged="2026-09-29T10:30:00+00:00",
                          scope=kept_scope, acceptance=kept_acceptance))]
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/task.toml",
                                "content": f'task = "{TASK_A}"\nscope = ["backend/"]\n'
                                           f"acceptance = [{json.dumps(accepted)}]\n"})]))
    a = measure.by_task(session, [chain])["tasks"][0]
    assert a["window"]["opened"] == "contract"


def test_the_contract_is_matched_whatever_the_line_breaks(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[_bash("routemark delegate --project /p <<'EOF'\n"
                           + TASK_A.replace(", ", ",\n   ") + "\nScope: backend/\n"
                           "Accepted when:\n  pytest\n  passes\nEOF")]))
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "contract"


def test_a_turn_after_the_first_attempts_start_never_opens_the_window(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:01:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/task.toml", "content": _contract(TASK_A)})]))
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "began"
    assert a["window"]["from"].startswith("2026-09-29T09:59:30")


def test_with_no_matching_turn_the_window_opens_at_began_and_says_so(tmp_path):
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:10:00.000Z", output=5))
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "began"
    assert "--began" in a["window"]["why"]
    assert "contract" in a["window"]["why"]
    # A window opened at --began names no turn: nothing is exact.
    assert a["exact"]["fresh"] == 0 and a["alone"]["fresh"] == 5


def test_the_window_opens_at_began_when_began_is_earlier_than_the_contract_turn(tmp_path):
    """The founder, 2026-10-01: the EARLIER of --began and the contract turn, and the sentence says both."""
    chain = [(A1, _record(A1, "2026-09-29T10:00:00+00:00", TASK_A, began="2026-09-29T09:50:00+00:00",
                          merged="2026-09-29T10:30:00+00:00"))]
    session = _transcript(
        tmp_path,
        _turn("m0", "2026-09-29T09:45:00.000Z", output=7, tools=[_bash("ls")]),
        _turn("m1", "2026-09-29T09:52:00.000Z", output=30, tools=[_bash("git log --oneline")]),
        _turn("m2", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/x/task-a.toml", "content": _contract(TASK_A)})]))
    a = measure.by_task(session, [chain])["tasks"][0]
    assert a["window"]["opened"] == "began"
    assert a["window"]["from"].startswith("2026-09-29T09:50:00")
    assert a["fresh"] == 30 + 400  # m0 is before both; m1 is after --began and before the contract
    why = a["window"]["why"]
    assert "09:55:00" in why and "09:50:00" in why and "earlier" in why
    # The turn that wrote the contract was found, so it is still this task's exactly.
    assert a["exact"]["fresh"] == 400 and a["alone"]["fresh"] == 30


def test_with_the_contract_turn_earlier_than_began_the_sentence_says_both(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/x/task-a.toml", "content": _contract(TASK_A)})]))
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "contract"
    assert "09:55:00" in a["window"]["why"] and "09:59:30" in a["window"]["why"]


def test_with_no_matching_turn_and_no_began_the_window_opens_at_the_first_start(tmp_path):
    chain = [(B1, _record(B1, "2026-09-29T10:05:00+00:00", TASK_B, merged="2026-09-29T10:40:00+00:00"))]
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:10:00.000Z", output=5))
    b = measure.by_task(session, [chain])["tasks"][0]
    assert b["window"]["opened"] == "started"
    assert b["window"]["from"].startswith("2026-09-29T10:05:00")
    assert b["fresh"] == 5


def test_a_turn_that_only_echoes_the_task_is_not_the_contract_turn(tmp_path):
    """Codex's case: the task sentence alone at 09:50, the whole contract at 09:55. It opens at 09:55."""
    session = _transcript(
        tmp_path,
        _turn("m0", "2026-09-29T09:50:00.000Z", output=7, tools=[_bash(f"echo '{TASK_A}'")]),
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/x/task-a.toml", "content": _contract(TASK_A)})]))
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "contract"
    assert a["window"]["from"].startswith("2026-09-29T09:55:00")


def test_a_turn_that_writes_the_task_and_scope_but_not_the_acceptance_is_not_the_contract_turn(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/x/task-a.toml",
                                "content": _contract(TASK_A, acceptance=["pytest fails"])})]))
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "began"
    assert "contract" in a["window"]["why"]


def test_a_turn_that_writes_the_task_and_acceptance_but_not_the_scope_is_not_the_contract_turn(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=400,
              tools=[("Write", {"file_path": "/private/tmp/x/task-a.toml",
                                "content": _contract(TASK_A, scope=["frontend/"])})]))
    a = measure.by_task(session, [_task_a()])["tasks"][0]
    assert a["window"]["opened"] == "began"


def test_a_short_task_written_whole_with_its_scope_and_acceptance_is_found(tmp_path):
    """Codex's case: "Fix it.", its scope and acceptance written at 09:55, --began at 09:59."""
    chain = [(B1, _record(B1, "2026-09-29T10:05:00+00:00", "Fix it.", began="2026-09-29T09:59:00+00:00",
                          merged="2026-09-29T10:40:00+00:00"))]
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=5,
              tools=[("Write", {"file_path": "/private/tmp/fix.toml", "content": _contract("Fix it.")})]))
    b = measure.by_task(session, [chain])["tasks"][0]
    assert b["window"]["opened"] == "contract"
    assert b["window"]["from"].startswith("2026-09-29T09:55:00")


def test_a_record_with_no_scope_or_acceptance_is_matched_by_its_task_alone(tmp_path):
    """Where the record holds no scope and no acceptance, those parts have nothing to match."""
    chain = [(B1, _record(B1, "2026-09-29T10:05:00+00:00", "Fix it.", merged="2026-09-29T10:40:00+00:00",
                          scope=[], acceptance=[]))]
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T09:55:00.000Z", output=5, tools=[_bash("echo 'Fix it.'")]))
    b = measure.by_task(session, [chain])["tasks"][0]
    assert b["window"]["opened"] == "contract"
    assert b["window"]["from"].startswith("2026-09-29T09:55:00")


# --- what it cannot read -------------------------------------------------------


def test_a_task_with_no_end_has_no_window_and_says_so(tmp_path):
    chain = [(B1, _record(B1, "2026-09-29T10:05:00+00:00", TASK_B))]
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:10:00.000Z", output=5))
    b = measure.by_task(session, [chain])["tasks"][0]
    assert b["fresh"] is None and b["notes"]


def test_a_missing_or_foreign_file_is_said_and_never_raises(tmp_path):
    read = measure.by_task(tmp_path / "nothing.jsonl", [_task_a()])
    assert read["tasks"][0]["fresh"] is None
    assert read["notes"]
    foreign = tmp_path / "foreign.jsonl"
    foreign.write_text("not json\n[1, 2]\n")
    assert measure.by_task(foreign, [_task_a()])["tasks"][0]["fresh"] is None


def test_a_chain_carrying_a_bad_run_id_is_said_and_never_raises(tmp_path):
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:10:00.000Z", output=5))
    read = measure.by_task(session, [[("../../etc", _record("../../etc", "2026-09-29T10:05:00+00:00",
                                                           TASK_B, merged="2026-09-29T10:40:00+00:00"))]])
    assert read["tasks"][0]["fresh"] is None
    assert read["tasks"][0]["notes"]


def test_a_codex_session_is_read_over_the_whole_window_and_says_its_turns_are_not_split(tmp_path):
    rollout = tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl"
    lines = [
        {"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z", "payload": {"cwd": "/p"}},
        {"ordinal": 1, "type": "token_usage_record", "timestamp": "2026-09-29T09:58:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 100, "output_tokens": 10,
                                                               "cached_input_tokens": 50}}},
        {"ordinal": 2, "type": "token_usage_record", "timestamp": "2026-09-29T10:20:00Z",
         "payload": {"thread_id": "t", "thread_token_usage": {"input_tokens": 400, "output_tokens": 40,
                                                               "cached_input_tokens": 250}}},
    ]
    rollout.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    read = measure.by_task(rollout, [_task_a(), _task_b()])
    assert read["reading"] == "whole window"
    a, b = read["tasks"]
    assert a["window"]["opened"] == "began"
    # Today's reading: each window whole, so the overlap is in both, and it is said. Fresh input is
    # input less cached input (the founder, 2026-10-01): (400 - 250) - (100 - 50), and 30 output.
    assert a["fresh"] == 100 + 30 and b["fresh"] == 100 + 30
    assert a["cache_read"] == 200
    assert "not split" in " ".join(a["notes"])
    assert "cached input is taken out of its input" in " ".join(a["notes"])
    assert "counts its cached input" not in " ".join(a["notes"])


def test_a_chain_that_is_not_pairs_is_said_for_that_task_alone(tmp_path):
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:10:00.000Z", output=5))
    read = measure.by_task(session, [[("only an id",)], _task_b()])
    broken, b = read["tasks"]
    assert broken["fresh"] is None and broken["notes"]
    assert b["fresh"] == 5


# --- the session's own words ----------------------------------------------------


def test_the_session_says_how_much_fell_outside_every_window(tmp_path):
    read = measure.by_task(_two_overlapping_tasks(tmp_path), [_task_a(), _task_b()])
    said = " ".join(read["notes"])
    assert "The sum over tasks equals the Controller's usage inside task windows" in said
    assert f"{99999 + 99999} fresh tokens of this session fell outside every window" in said
    assert read["session"]["fresh"] - read["in_windows"]["fresh"] == 99999 + 99999


# --- direct runs are tasks too (the baseline, the founder's answer of 2026-10-01) ---

D1 = "20260929T100200-dddddd"
D2 = "20260929T102000-dddddf"


def _direct(run_id, began, ended=None, *, with_began=True):
    """A direct run's record as `routemark direct begin` and `direct end` write it (Q-17)."""
    record = {"run": run_id, "project": "/p", "started": began,
              "direct": {"controller": "claude-code", **({"began": began} if with_began else {})}}
    if ended:
        record["ended"] = ended
    return record


def test_a_direct_run_is_a_task_from_its_begin_to_its_end(tmp_path):
    """The founder, 2026-10-01 (the morning's answer A): a direct run's window opens at the EARLIER of
    `direct.began` and the turn that ran `direct begin`, and that turn is placed exactly.

    A real `direct begin` turn is written a moment BEFORE the run's recorded `began` (the command
    records the time it runs), so the turn opens the window, and the sentence says both times.
    """
    chain = [(D1, _direct(D1, "2026-09-29T10:02:00+00:00", "2026-09-29T10:10:00+00:00"))]
    session = _transcript(
        tmp_path,
        _turn("m0", "2026-09-29T09:59:00.000Z", output=7, tools=[_bash("ls")]),
        # The `direct begin` that made D1: running when D1's recorded start happened.
        _turn("m1", "2026-09-29T10:01:59.800Z", output=11,
              tools=[_bash("routemark direct begin --project /p --kind 'a fix'")],
              result_at="2026-09-29T10:02:00.300Z"),
        _turn("m2", "2026-09-29T10:05:00.000Z", output=100, write=20, read=900,
              tools=[("Edit", {"file_path": "/p/a.py", "old_string": "a", "new_string": "b"})]),
        _turn("m3", "2026-09-29T10:09:00.000Z", output=13, tools=[_bash(f"routemark direct end --run {D1}")]),
        _turn("m4", "2026-09-29T10:20:00.000Z", output=999, tools=[_bash("git push")]),
    )
    read = measure.by_task(session, [chain])
    d = read["tasks"][0]
    assert read["reading"] == "turns"
    assert d["task_run"] == D1
    assert d["window"]["opened"] == "direct begin"
    assert d["window"]["from"].startswith("2026-09-29T10:01:59.800")
    assert d["window"]["to"].startswith("2026-09-29T10:10:00")
    why = d["window"]["why"]
    assert "own work" in why
    assert "10:01:59.800" in why and "10:02:00+" in why, why
    assert d["fresh"] == 11 + 100 + 20 + 13
    assert d["cache_read"] == 900
    # The begin that made it, the end that names it, and m2's write (taking in m1's result).
    assert d["exact"]["fresh"] == 11 + 20 + 13
    assert d["alone"]["fresh"] == 100


def test_a_direct_run_whose_began_is_earlier_than_its_begin_turn_opens_at_began_and_says_both(tmp_path):
    """The earlier of the two wins either way, and the begin turn is still this run's exactly."""
    chain = [(D1, _direct(D1, "2026-09-29T10:02:00+00:00", "2026-09-29T10:10:00+00:00"))]
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:02:00.300Z", output=11,
              tools=[_bash("routemark direct begin --project /p")], result_at="2026-09-29T10:02:00.800Z"),
        _turn("m2", "2026-09-29T10:05:00.000Z", output=100))
    d = measure.by_task(session, [chain])["tasks"][0]
    assert d["window"]["opened"] == "began"
    assert d["window"]["from"].startswith("2026-09-29T10:02:00+")
    why = d["window"]["why"]
    assert "10:02:00.300" in why and "10:02:00+" in why and "earlier" in why, why
    assert d["exact"]["fresh"] == 11 and d["alone"]["fresh"] == 100


def test_a_begin_turn_whose_result_came_back_before_the_run_started_is_not_its_begin(tmp_path):
    """Another `direct begin`, answered before this run's start, made some other run: it opens nothing here."""
    chain = [(D1, _direct(D1, "2026-09-29T10:02:00+00:00", "2026-09-29T10:10:00+00:00"))]
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:01:00.000Z", output=11,
              tools=[_bash("routemark direct begin --project /p")], result_at="2026-09-29T10:01:00.500Z"),
        _turn("m2", "2026-09-29T10:05:00.000Z", output=100))
    d = measure.by_task(session, [chain])["tasks"][0]
    assert d["window"]["opened"] == "began"
    assert d["window"]["from"].startswith("2026-09-29T10:02:00")
    assert d["fresh"] == 100 and d["exact"]["fresh"] == 0


def test_a_direct_run_with_no_begin_turn_in_the_session_opens_at_began_as_before(tmp_path):
    chain = [(D1, _direct(D1, "2026-09-29T10:02:00+00:00", "2026-09-29T10:10:00+00:00"))]
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:05:00.000Z", output=5))
    d = measure.by_task(session, [chain])["tasks"][0]
    assert d["window"]["opened"] == "began"
    assert d["window"]["from"].startswith("2026-09-29T10:02:00")
    why = d["window"]["why"]
    assert "own work" in why and "direct begin" in why, why
    assert d["fresh"] == 5 and d["exact"]["fresh"] == 0


def test_a_direct_run_with_no_began_opens_at_its_start(tmp_path):
    chain = [(D1, _direct(D1, "2026-09-29T10:02:00+00:00", "2026-09-29T10:10:00+00:00", with_began=False))]
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:05:00.000Z", output=5))
    d = measure.by_task(session, [chain])["tasks"][0]
    assert d["window"]["opened"] == "started"
    assert d["fresh"] == 5


def test_a_direct_run_that_has_not_ended_is_charged_nothing_and_says_so(tmp_path):
    chain = [(D1, _direct(D1, "2026-09-29T10:02:00+00:00"))]
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:05:00.000Z", output=5))
    d = measure.by_task(session, [chain])["tasks"][0]
    assert d["fresh"] is None
    assert "nothing is charged" in " ".join(d["notes"])
    assert "ended" in " ".join(d["notes"])


def test_a_direct_run_inside_a_delegated_tasks_window_shares_what_names_neither(tmp_path):
    chain = [(D2, _direct(D2, "2026-09-29T10:20:00+00:00", "2026-09-29T10:25:00+00:00"))]
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:20:00.200Z", output=10,
              tools=[_bash("routemark direct begin --project /p")], result_at="2026-09-29T10:20:00.700Z"),
        _turn("m2", "2026-09-29T10:22:00.000Z", output=40, tools=[_bash("git diff")]),
        _turn("m3", "2026-09-29T10:24:00.000Z", output=80, tools=[_bash(f"routemark direct end --run {D2}")]),
    )
    b, d = measure.by_task(session, [_task_b(), chain])["tasks"]
    assert d["exact"]["fresh"] == 10 + 80
    assert b["exact"]["fresh"] == 0
    assert b["shared"]["fresh"] + d["shared"]["fresh"] == 40
    assert b["fresh"] + d["fresh"] == 10 + 40 + 80


# --- subagents are read (the founder's answer of 2026-10-01) ----------------------


def _subagent(tmp_path, name, *turns) -> Path:
    """One subagent transcript where Claude Code keeps it: `<dir>/<session id>/subagents/agent-*.jsonl`.

    The same lines as the session's, as the real files have them, with `isSidechain` and `agentId`.
    """
    folder = tmp_path / "session" / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"agent-{name}.jsonl"
    lines = [dict(line, isSidechain=True, agentId=name) for turn in turns for line in turn]
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


def _with_subagents(tmp_path):
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:02:00.300Z", output=11,
              tools=[_bash("routemark direct begin --project /p")], result_at="2026-09-29T10:02:00.800Z"),
        _turn("m2", "2026-09-29T10:30:00.000Z", output=50),
    )
    # Inside the direct run's window only (it ends at 10:04:00, before B's --began at 10:04:50).
    _subagent(tmp_path, "x",
              _turn("x1", "2026-09-29T10:03:00.000Z", model=SONNET, input=5, output=200, write=1000, read=3000),
              _turn("x2", "2026-09-29T10:03:30.000Z", model=SONNET, output=100, write=400, read=3100,
                    repeats=2))
    # Inside B's window, then outside every window.
    _subagent(tmp_path, "y",
              _turn("y1", "2026-09-29T10:35:00.000Z", model=SONNET, output=70, write=30, read=500),
              _turn("y2", "2026-09-29T10:50:00.000Z", model=SONNET, output=9999, write=9999, read=9999))
    direct = [(D1, _direct(D1, "2026-09-29T10:02:00+00:00", "2026-09-29T10:04:00+00:00"))]
    return session, direct


def test_subagent_turns_are_placed_by_the_same_windows(tmp_path):
    session, direct = _with_subagents(tmp_path)
    read = measure.by_task(session, [direct, _task_b()])
    d, b = read["tasks"]
    assert d["fresh"] == 11 + (5 + 200 + 1000) + (100 + 400)
    assert d["cache_read"] == 3000 + 3100
    assert d["subagents"] == {"fresh": 5 + 200 + 1000 + 100 + 400, "cache_read": 3000 + 3100}
    assert set(d["by_model"]) == {OPUS, SONNET}
    assert b["fresh"] == 50 + 70 + 30
    assert b["subagents"] == {"fresh": 70 + 30, "cache_read": 500}
    # A subagent turn names no run: alone or shared, never exact.
    assert d["exact"]["fresh"] == 11 and b["exact"]["fresh"] == 0
    assert read["subagent_files"] == {"read": 2, "not_read": 0}


def test_the_sum_holds_with_subagents_and_a_subagent_turn_outside_every_window_is_in_no_figure(tmp_path):
    session, direct = _with_subagents(tmp_path)
    read = measure.by_task(session, [direct, _task_b()])
    inside = 11 + 50 + (5 + 200 + 1000 + 100 + 400) + (70 + 30)
    assert sum(task["fresh"] for task in read["tasks"]) == inside
    assert read["in_windows"]["fresh"] == inside
    assert read["session"]["fresh"] == inside + 9999 * 2
    for task in read["tasks"]:
        assert task["fresh"] == task["exact"]["fresh"] + task["alone"]["fresh"] + task["shared"]["fresh"]
        assert task["fresh"] == _fresh(_summed(task))


def test_a_subagents_cache_write_follows_the_turn_before_it_in_its_own_file(tmp_path):
    """x2's write is the cost of taking in x1's result, not the session's judge of A that came between."""
    session = _transcript(
        tmp_path,
        _turn("m1", "2026-09-29T10:10:00.000Z", output=5, tools=[_bash(f"routemark judge --run {A1}")]))
    _subagent(tmp_path, "x",
              # Only A's window holds 10:02 (B's opens at 10:04:50).
              _turn("x1", "2026-09-29T10:02:00.000Z", output=10),
              # Both windows hold 10:10:30.
              _turn("x2", "2026-09-29T10:10:30.000Z", output=20, write=600))
    a, b = measure.by_task(session, [_task_a(), _task_b()])["tasks"]
    assert a["exact"]["fresh"] == 5
    assert a["alone"]["fresh"] == 10 + 600
    assert a["shared"]["fresh"] + b["shared"]["fresh"] == 20


def test_a_subagent_file_that_cannot_be_read_is_counted_and_said_and_a_link_is_not_followed(tmp_path):
    session, direct = _with_subagents(tmp_path)
    folder = tmp_path / "session" / "subagents"
    (folder / "agent-broken.jsonl").write_text("not json\n[1, 2]\n")
    elsewhere = tmp_path / "elsewhere.jsonl"
    elsewhere.write_text(json.dumps(dict(_turn("z1", "2026-09-29T10:03:00.000Z", output=5000)[0],
                                         isSidechain=True, agentId="z")) + "\n")
    (folder / "agent-linked.jsonl").symlink_to(elsewhere)
    read = measure.by_task(session, [direct, _task_b()])
    assert read["subagent_files"] == {"read": 2, "not_read": 2}
    assert "2 subagent" in " ".join(read["notes"])
    assert read["tasks"][0]["fresh"] == 11 + (5 + 200 + 1000) + (100 + 400)  # the link's 5000 is not in it


def test_each_subagent_files_first_cache_write_goes_with_its_own_turn_not_the_last_file(tmp_path):
    """A subagent file starts fresh: its first turn's write is not the cost of another file's last turn.

    p1, the last turn of the first file, is A's alone. q1, the first turn of the second file, is held by
    A's and B's windows and carries a cache write. Carried over from p1, the write would be A's alone;
    it is q1's own, so it is shared like the rest of q1.
    """
    session = _transcript(tmp_path, _turn("m1", "2026-09-29T10:50:00.000Z", output=3))
    _subagent(tmp_path, "p", _turn("p1", "2026-09-29T10:02:00.000Z", output=10))  # only A's window
    _subagent(tmp_path, "q", _turn("q1", "2026-09-29T10:10:00.000Z", output=20, write=600))  # A's and B's
    read = measure.by_task(session, [_task_a(), _task_b()])
    a, b = read["tasks"]
    assert read["subagent_files"] == {"read": 2, "not_read": 0}
    assert a["alone"]["fresh"] == 10
    assert a["shared"]["fresh"] + b["shared"]["fresh"] == 20 + 600
    assert a["shared"]["fresh"] == b["shared"]["fresh"] == 310


def test_a_subagent_folder_that_is_a_link_is_not_followed_and_says_so(tmp_path):
    session, direct = _with_subagents(tmp_path)
    # Move the real folder aside and put a link where it was: the files are there, through the link.
    real = tmp_path / "subagents-elsewhere"
    (tmp_path / "session" / "subagents").rename(real)
    (tmp_path / "session" / "subagents").symlink_to(real, target_is_directory=True)
    read = measure.by_task(session, [direct, _task_b()])
    assert read["subagent_files"] == {"read": 0, "not_read": 0}
    assert "is a link, which is not followed" in " ".join(read["notes"])
    d, b = read["tasks"]
    assert d["fresh"] == 11 and b["fresh"] == 50  # the session's own turns only
    assert d["subagents"] == b["subagents"] == {"fresh": 0, "cache_read": 0}


def test_no_subagent_folder_is_no_files_and_no_note(tmp_path):
    read = measure.by_task(_two_overlapping_tasks(tmp_path), [_task_a(), _task_b()])
    assert read["subagent_files"] == {"read": 0, "not_read": 0}
    assert "subagent" not in " ".join(read["notes"]).lower()
    assert read["tasks"][0]["subagents"] == {"fresh": 0, "cache_read": 0}


def test_a_codex_session_has_no_subagents(tmp_path):
    rollout = tmp_path / "rollout-2026-09-29T10-00-00-x.jsonl"
    rollout.write_text(json.dumps({"ordinal": 0, "type": "session_meta", "timestamp": "2026-09-29T09:00:00Z",
                                   "payload": {"cwd": "/p"}}) + "\n")
    read = measure.by_task(rollout, [_task_a()])
    assert read["reading"] == "whole window"
    assert read["subagent_files"] is None
    assert read["tasks"][0]["subagents"] is None
