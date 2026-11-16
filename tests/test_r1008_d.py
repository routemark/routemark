"""Track D of the round of 2026-10-08: OpenCode's own switch for a refused permission (the founder's
"4 C"), the fake taught what the real one did with it, and the one line the skill gives.

When OpenCode's own rules ask a permission and nobody is there, `opencode run` answers no and the
run ends when that step is over (exit 0, the last step ended "tool-calls"). OpenCode has a switch
of its own, `experimental.continue_loop_on_deny`, with which the delegate is told no and carries
on. The founder, 2026-10-07: skill text. When the user has told the Controller to keep going, it
passes the switch for that run; the skill says how, in one filled-in line; Routemark's code sets
nothing (SAFE-8, AUTO-3).

The real run that the line waited for is `docs/reviews/round-2026-10-08/real-opencode-run.md`
(OpenCode 1.18.35, a free model, 2026-10-08): the variable on the `routemark delegate` command
reached the delegate on an open project, on a sandboxed one and through the launcher. Without it
the refused call was followed by that step's `step_finish`, reason "tool-calls", and nothing more;
with it the same four events were followed by more steps, the last ending "stop" with words. What
was refused stayed refused both times, and Routemark recorded the question as asked both times.
The shapes below are that run's event TYPES and KEYS, never their content.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys

from routemark import skills
from test_delegate import contract, go, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_fake_harness_matches_the_real_one import fake_conf
from test_project import repo  # noqa: F401  (fixtures)

WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
SWITCH = "OPENCODE_CONFIG_CONTENT"
CARRY_ON = '{"experimental":{"continue_loop_on_deny":true}}'
WANTED = "cat /Users/someone/.config/pretend-deploy/login.json"
# OpenCode's own notice of the refusal. On 1.18.35, with the two streams kept apart, it was on
# standard error (the real run, "Which stream the refusal notice is on"): `errsays=` puts it there.
NOTICE = "! permission requested: external_directory (/Users/someone/.config/pretend-deploy/*); auto-rejecting"
LAST_WORDS = "The read was refused, so I wrote what I could."
OPENCODE = skills.packaged_dir() / "routemark-opencode" / "SKILL.md"
OPERATORS = set("<>|();&")


def _runs(machine) -> set[str]:  # noqa: F811
    return {path.parent.name for path in (machine / "state" / "runs").glob("*/run.json")}


def _the_new_run(machine, before: set[str]) -> tuple[dict, str]:  # noqa: F811
    """The one run made since `before`: its record, and its kept log."""
    (run_id,) = _runs(machine) - before
    where = machine / "state" / "runs" / run_id
    return json.loads((where / "run.json").read_text()), (where / "output.log").read_text()


def _delegated(ready, value: str | None):  # noqa: F811
    """`routemark delegate` as a Controller runs it, with OpenCode's variable in its environment or not."""
    machine, repo = ready  # noqa: F811
    before = _runs(machine)
    environment = {name: kept for name, kept in os.environ.items() if name != SWITCH}
    if value is not None:
        environment[SWITCH] = value
    done = subprocess.run(
        [sys.executable, "-m", "routemark", "delegate", "--project", str(repo), "--task", str(contract(machine)),
         "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model", "--no-judge"],
        capture_output=True, text=True, timeout=WITHIN, env=environment)
    assert done.returncode == 0, done.stdout + done.stderr
    return (done, *_the_new_run(machine, before))


def _events(kept: str) -> list[dict]:
    return [json.loads(line) for line in kept.splitlines() if line.startswith("{")]


def _the_refused_call(kept: str) -> tuple[int, dict]:
    events = _events(kept)
    (number,) = [number for number, event in enumerate(events)
                 if event["type"] == "tool_use" and event["part"]["state"]["status"] == "error"]
    return number, events[number]


def _after_the_refusal(kept: str) -> list[tuple]:
    """The TYPE of each event after the refused call, with a step's reason: never an event's content."""
    return [(event["type"], event["part"].get("reason")) for event in _events(kept)[_the_refused_call(kept)[0] + 1:]]


def _a_refusing_harness(machine):  # noqa: F811
    fake_conf(machine, refused=WANTED, errsays=NOTICE, final=LAST_WORDS)


# --- the fake, taught what the real one did -----------------------------------------------------------


def test_without_the_switch_a_refused_permission_ends_the_run_at_that_step(ready):  # noqa: F811
    machine, _ = ready  # noqa: F811
    _a_refusing_harness(machine)
    done, account, kept = _delegated(ready, None)

    assert _after_the_refusal(kept) == [("step_finish", "tool-calls")], kept
    assert account["last_step"]["reason"] == "tool-calls", account["last_step"]
    assert account["asked"][0]["tool"] == "bash" and WANTED in account["asked"][0]["question"], account
    assert 'Its last step ended "tool-calls"' in done.stdout, done.stdout


def test_with_the_switch_the_delegate_is_told_no_and_carries_on_to_the_end(ready):  # noqa: F811
    """Runs 6 and 8 of the real run ("The shape of the events, for the fake"): the same refused
    call, that step ending "tool-calls", then two more steps -- the delegate's later work, a tool
    call that completed and words, ending "tool-calls"; then its final words and a last step
    ending "stop", exit 0. (MOVED 2026-10-08, the fix pass: the fake first had one step after the
    refusal, with no tool call in it, which the real run did not; the review's own test of the
    whole shape, with each tool call's status, is `tests/test_review_1008_d.py`.)"""
    machine, _ = ready  # noqa: F811
    _a_refusing_harness(machine)
    done, account, kept = _delegated(ready, CARRY_ON)

    assert _after_the_refusal(kept) == [("step_finish", "tool-calls"),
                                        ("step_start", None), ("reasoning", None), ("tool_use", None),
                                        ("text", None), ("step_finish", "tool-calls"),
                                        ("step_start", None), ("reasoning", None), ("text", None),
                                        ("step_finish", "stop")], kept
    # The last step is the one that only spoke: the later tool call was in the step before it.
    last = account["last_step"]
    assert last["reason"] == "stop" and last["said"] is True and last["called_a_tool"] is False, last
    assert account["message"] == LAST_WORDS, account["message"]
    # What was refused stayed refused, and the question is still on the record as asked: once, for
    # the call that was refused, and not for the later call that completed.
    (asked,) = account["asked"]
    assert asked["tool"] == "bash" and WANTED in asked["question"], account
    assert "answered no for the user" in done.stdout and 'Its last step ended "stop"' in done.stdout, done.stdout
    # Two finished steps more than without it: the refused step, the later work, the last words.
    assert account["usage"]["steps"] == 3, account["usage"]


def test_the_refused_call_is_the_same_event_with_the_switch_and_without_it(ready):  # noqa: F811
    """`tool_use`, `state.status` "error", `state.error` a string, `state`'s keys error, input, status
    and time: read off the real run's kept logs by key, the same in runs 5 and 6."""
    machine, _ = ready  # noqa: F811
    _a_refusing_harness(machine)
    for value in (None, CARRY_ON):
        _, _, kept = _delegated(ready, value)
        state = _the_refused_call(kept)[1]["part"]["state"]
        assert sorted(state) == ["error", "input", "status", "time"] and isinstance(state["error"], str), state


def test_the_notice_is_one_line_of_the_kept_log_that_is_not_json_either_way(ready):  # noqa: F811
    """Routemark keeps both of the harness's streams in one log, so OpenCode's notice, written to
    standard error, is in it as one line that is not one of its events."""
    machine, _ = ready  # noqa: F811
    _a_refusing_harness(machine)
    for value in (None, CARRY_ON):
        _, _, kept = _delegated(ready, value)
        assert [line for line in kept.splitlines() if not line.startswith("{")] == [NOTICE], kept


def test_only_that_key_set_to_true_makes_the_fake_carry_on(ready):  # noqa: F811
    """`experimental.continue_loop_on_deny` set to true is the switch, however the document is spaced:
    false, another key, or an empty document leaves the run ending at the refusal, as the default does."""
    machine, _ = ready  # noqa: F811
    _a_refusing_harness(machine)
    _, _, kept = _delegated(ready, '{ "experimental": { "continue_loop_on_deny": true } }')
    assert ("step_finish", "stop") in _after_the_refusal(kept), kept
    for value in ('{"experimental":{"continue_loop_on_deny":false}}', '{"experimental":{"batch_tool":true}}', "{}"):
        _, _, kept = _delegated(ready, value)
        assert _after_the_refusal(kept) == [("step_finish", "tool-calls")], (value, kept)


# --- the one line the skill gives -------------------------------------------------------------------


def _the_skills_line() -> str:
    """The one command line in `routemark-opencode` that begins with OpenCode's variable, from a fenced block."""
    fenced, lines = False, []
    for line in OPENCODE.read_text().splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
        elif fenced and line.startswith(SWITCH + "="):
            lines.append(line.strip())
    (line,) = lines
    return line


def _filled_in(line: str, blanks: dict[str, str]) -> str:
    """The skill's template with each `<blank>` filled in, shell-quoted, as a Controller fills it."""
    left = set(re.findall(r"<[^<>]*>", line)) - set(blanks)
    assert not left, f"the test fills in no value for {left}"
    for blank, value in blanks.items():
        line = line.replace(blank, shlex.quote(value))
    return line


def test_the_line_is_the_variable_for_one_command_in_front_of_the_delegate_line_the_loop_gives():
    line = _the_skills_line()
    loop = " ".join((skills.packaged_dir() / "routemark" / "SKILL.md").read_text().split())
    assignment, _, command = line.partition(" ")
    assert assignment == f"{SWITCH}='{CARRY_ON}'", assignment
    assert command == "routemark delegate --project <dir> --task <contract> --began <time> --controller <you>"
    assert f"`{command}`" in loop, "the delegate line is not the one the loop skill gives"


def test_the_line_parses_and_holds_no_shell_operator_once_its_blanks_are_filled_in():
    """The test of every printed command (the round of 2026-10-05): `sh -n`, and no word of it, split
    the way a shell splits punctuation, is a shell operator outside quotes. The skill's own
    `<blanks>` are a Controller's to fill in, so they are filled in first, with awkward values."""
    line = _filled_in(_the_skills_line(), {"<dir>": "/Users/someone/my project", "<contract>": "/tmp/a task's.txt",
                                           "<time>": "2026-10-08T02:47:00+00:00", "<you>": "claude-code"})
    done = subprocess.run(["sh", "-n", "-c", line], capture_output=True, text=True)
    assert done.returncode == 0, f"{line!r} does not parse: {done.stderr}"
    operators = [token for token in shlex.shlex(line, posix=True, punctuation_chars=True)
                 if token and set(token) <= OPERATORS]
    assert not operators, f"{line!r} holds {operators} outside quotes"
    words = shlex.split(line)
    name, _, value = words[0].partition("=")
    assert name == SWITCH and json.loads(value) == {"experimental": {"continue_loop_on_deny": True}}, words[0]
    assert words[1:3] == ["routemark", "delegate"], words


def test_the_checker_reads_the_delegate_command_the_line_carries():
    """`routemark skills check` reads lines that begin `routemark `, and this one begins with the
    variable: so the command behind it is put to the checker's own rules here, on its own."""
    command = _the_skills_line().partition(" ")[2]
    read, faults = skills._command_faults(f"```\n{command}\n```\n", OPENCODE, skills.the_command_line())
    assert read == 1 and not faults, faults


def test_the_line_run_as_written_reaches_the_delegate_through_routemark(ready):  # noqa: F811
    """The skill's own line, its blanks filled in, run by `sh`: the variable is set for that one
    command, `routemark delegate` hands it to the harness it starts, and the run carries on.
    (With the fake. What the real OpenCode did with the variable in the command's environment is
    the real run's.)"""
    machine, repo = ready  # noqa: F811
    go(ready)  # one delegation that did work, so `delegate` has a remembered delegate to take
    before = _runs(machine)
    shim = machine / "bin" / "routemark"
    shim.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -m routemark "$@"\n')
    shim.chmod(0o755)
    _a_refusing_harness(machine)
    line = _filled_in(_the_skills_line(), {"<dir>": str(repo), "<contract>": str(contract(machine)),
                                           "<time>": "2026-10-08T02:47:00+00:00", "<you>": "claude-code"})
    done = subprocess.run(["sh", "-c", line + " --no-judge"], capture_output=True, text=True, timeout=WITHIN,
                          env={name: kept for name, kept in os.environ.items() if name != SWITCH})
    assert done.returncode == 0, done.stdout + done.stderr
    account, kept = _the_new_run(machine, before)
    assert account["last_step"]["reason"] == "stop" and account["asked"], account
    assert ("step_finish", "stop") in _after_the_refusal(kept), kept
