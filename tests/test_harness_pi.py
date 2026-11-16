"""SETUP-3, SETUP-4, SETUP-5, DISC-4, DISC-5, DELEG-4, DELEG-8, DELEG-11, FIX-2, SAFE-4: Pi, the third harness.

The fixtures in the first half are synthetic: they take the SHAPE Pi 1.3.0's own `--mode json`
stream takes (`packages/coding-agent/docs/json.md` and `message-types.md` in its source, then the
real runs of 2026-10-18, `docs/reviews/pi-round-2026-10-18/REAL-RUNS-PI.md`). Nothing here starts
the real harness. What the fake still assumes without a real run is listed at the top of
`tests/fakes/bin/pi`; `tests/test_fake_pi_matches_the_real_one.py` pins what the real one showed.

The second half drives the whole loop through the command line with Pi as the harness, against
that fake: SETUP-3's "adding a harness means adding a skill and a thin adapter, with no change to
the rest of Routemark".
"""

from __future__ import annotations

import os

import ast
import importlib.util
import inspect
import json
import shutil
from pathlib import Path

import pytest

from routemark import credentials
from routemark.harnesses import pi

REPO = Path(__file__).resolve().parent.parent
FAKE = REPO / "tests" / "fakes" / "bin" / "pi"
SESSION = "019e3f5a-1c2b-7d4e-8f90-0123456789ab"


def _written(event) -> str:
    """One event as Pi writes it: JavaScript's `JSON.stringify`, no spaces, beyond ASCII as itself."""
    return json.dumps(event, ensure_ascii=False, separators=(",", ":"))


# --- what it is called -------------------------------------------------------------------------------


def test_the_harness_is_called_pi_and_so_is_its_executable():
    assert pi.NAME == "pi"
    assert pi.EXECUTABLE == "pi"


# --- command -----------------------------------------------------------------------------------------


def test_command_runs_the_task_without_interaction_in_machine_readable_format():
    argv, feeding = pi.command("/home/u/.local/bin/pi", "add a test", "openrouter", "deepseek/deepseek-v4-flash")
    assert argv == ["/home/u/.local/bin/pi", "-p", "--mode", "json", "--provider", "openrouter",
                    "--model", "deepseek/deepseek-v4-flash"]
    assert feeding == "add a test"


def test_the_task_is_handed_over_on_standard_input_and_never_on_the_command_line():
    """Finding N of pilot 2: `ps` shows a command line to every user, and `pkill -f` matches it."""
    task = 'fix the "quoting" bug\nand add a test\nuv run uvicorn streaks.main:app'
    argv, feeding = pi.command("pi", task, "openrouter", "m")
    assert feeding == task
    for word in argv:
        for phrase in ("quoting", "add a test", "uvicorn streaks"):
            assert phrase not in word, f"{phrase!r} is on the command line, in {word!r}"


def test_command_never_switches_off_the_users_own_pi_nor_decides_trust_for_them():
    """Principle 6: what Pi loads is between the user and Pi. His 2 A of 2026-10-18: Routemark passes
    neither `--approve` nor `--no-approve`. SETUP-2: no key is ever passed. DELEG-8: no session is
    thrown away."""
    for asked in ({}, {"session": SESSION}, {"effort": "high"}, {"session": SESSION, "effort": "low"}):
        argv, _ = pi.command("pi", "t", "p", "m", **asked)
        for never in ("--api-key", "--no-session", "--no-context-files", "-nc", "--no-skills", "-ns",
                      "--no-extensions", "-ne", "--no-mcp", "--offline", "--approve", "-a", "--no-approve",
                      "-na", "--continue", "-c", "--resume", "-r", "--fork", "--no-tools", "--tools",
                      "--session-dir", "--session-id"):
            assert never not in argv, f"{never} is on Pi's command line: {argv}"


def test_command_continues_a_named_session_when_one_is_given():
    """DELEG-8: `--session <id>` with the id `read()` reported. Not `--continue` (whichever was
    last here), not `--fork` (the work would be in another session), not `--session-id` (which
    makes one when it is missing)."""
    argv, feeding = pi.command("pi", "fix finding 1", "openrouter", "m", session=SESSION)
    assert argv == ["pi", "-p", "--mode", "json", "--provider", "openrouter", "--model", "m", "--session", SESSION]
    assert feeding == "fix finding 1"


def test_command_takes_a_session_and_an_effort_the_contract_can_be_asked_about():
    parameters = inspect.signature(pi.command).parameters
    assert "session" in parameters and parameters["session"].default is None
    assert "effort" in parameters and parameters["effort"].default is None


def test_an_effort_level_goes_to_pis_own_thinking_flag_as_the_user_spelled_it():
    """DELEG-4 as he accepted it (3 A, 2026-10-18): passed to the harness's own flag, as the harness
    spells it; Routemark maps nothing and names no levels. Pi 1.3.0's flag is `--thinking <level>`."""
    argv, _ = pi.command("pi", "t", "openrouter", "m", effort="high")
    assert argv == ["pi", "-p", "--mode", "json", "--provider", "openrouter", "--model", "m", "--thinking", "high"]
    argv, _ = pi.command("pi", "t", "openrouter", "m", session=SESSION, effort="Not-A-Level")
    assert argv[-2:] == ["--thinking", "Not-A-Level"], "the level was changed on its way to Pi"
    assert argv[argv.index("--session") + 1] == SESSION


def test_with_no_effort_the_command_is_byte_for_byte_what_it_is_without_the_argument():
    for session in (None, SESSION):
        assert pi.command("pi", "t", "p", "m", session=session) == \
            pi.command("pi", "t", "p", "m", session=session, effort=None)
    assert "--thinking" not in pi.command("pi", "t", "p", "m")[0]


# --- read --------------------------------------------------------------------------------------------


def _usage(input_tokens=1200, output_tokens=45, cache_read=3000, cache_write=0, cost=0.0004):
    return {"input": input_tokens, "output": output_tokens, "cacheRead": cache_read, "cacheWrite": cache_write,
            "totalTokens": input_tokens + output_tokens + cache_read + cache_write,
            "cost": {"input": 0.0003, "output": 0.0001, "cacheRead": 0, "cacheWrite": 0, "total": cost}}


def _assistant(text="done", stop="stop", error=None, parts=None, level=None, **usage):
    message = {"role": "assistant", "content": parts if parts is not None else ([{"type": "text", "text": text}]
                                                                               if text else []),
               "api": "openai-completions", "provider": "openrouter", "model": "deepseek/deepseek-v4-flash",
               "usage": _usage(**usage), "stopReason": stop, "timestamp": 0}
    if error:
        message["errorMessage"] = error
    if level:
        message["thinkingLevel"] = level
    return message


_REFUSED = dict(input_tokens=0, output_tokens=0, cache_read=0, cache_write=0, cost=0)


def _header(session=SESSION):
    return _written({"type": "session", "version": 3, "id": session, "timestamp": "2026-10-18T00:00:00.000Z",
                     "cwd": "/somewhere"})


def _ended(message):
    return _written({"type": "message_end", "message": message})


def _update(delta, kind="text_delta", index=0, **usage):
    return _written({"type": "message_update", "usage": _usage(**usage),
                     "assistantMessageEvent": {"type": kind, "contentIndex": index, "delta": delta}})


def _stream(*lines):
    return "\n".join(lines) + "\n"


def test_read_finds_the_final_message_the_session_and_the_token_usage():
    found = pi.read(_stream(_header(), _written({"type": "agent_start"}), _ended(_assistant("done")),
                            _written({"type": "agent_settled", "aborted": False})))
    assert found["message"] == "done"
    assert found["session"] == SESSION
    assert found["usage"] == {"input": 1200, "output": 45, "total": 4245, "cost": 0.0004,
                              "cache": {"read": 3000, "write": 0}, "steps": 1}


def test_read_adds_up_every_assistant_message_because_a_run_is_several_calls():
    calls = [_assistant("looking", stop="toolUse", input_tokens=100, output_tokens=10, cache_read=0),
             _assistant("done", input_tokens=50, output_tokens=5, cache_read=100)]
    found = pi.read(_stream(_header(), *(_ended(call) for call in calls)))
    assert (found["usage"]["input"], found["usage"]["output"], found["usage"]["steps"]) == (150, 15, 2)
    assert found["usage"]["cache"] == {"read": 100, "write": 0}


def test_an_update_turn_end_and_agent_end_repeat_a_call_and_are_never_counted():
    """Pi's `message_update` carries the response's CUMULATIVE usage so far, and `turn_end` and
    `agent_end` repeat the finished message: only the assistant's own `message_end` is a call."""
    call = _assistant("done")
    found = pi.read(_stream(_header(), _update("do"), _update("ne"), _ended(call),
                            _written({"type": "turn_end", "message": call, "toolResults": []}),
                            _written({"type": "agent_end", "messages": [call], "willRetry": False})))
    assert found["usage"]["steps"] == 1 and found["usage"]["input"] == 1200


def test_read_does_not_take_the_users_own_message_or_a_tool_result_for_the_delegates():
    user = {"role": "user", "content": [{"type": "text", "text": "the task"}], "timestamp": 0}
    tool = {"role": "toolResult", "toolCallId": "c", "toolName": "bash",
            "content": [{"type": "text", "text": "a tool said this"}], "isError": False, "timestamp": 0}
    found = pi.read(_stream(_header(), _ended(user), _ended(_assistant("mine")), _ended(tool)))
    assert found["message"] == "mine" and found["usage"]["steps"] == 1


def test_read_of_empty_output_says_nothing_rather_than_guessing():
    assert pi.read("") == {"message": None, "usage": None, "session": None}


def test_read_takes_no_session_from_a_run_whose_only_answer_was_an_error():
    """The header is written before anything is asked of a provider: a run whose only answer was
    the provider's refusal opened a session and did nothing in it (`diagnose.did_work`)."""
    found = pi.read(_stream(_header(), _ended(_assistant("", stop="error", error="404 No such model", **_REFUSED))))
    assert found["session"] is None and found["usage"] is None
    assert found["message"] == "404 No such model"
    assert found["harness_error"] == {"name": None, "status": None, "message": "404 No such model"}
    assert found["ended_in_error"] is True
    assert "last_step" in found and "input" not in found["last_step"], "the refusal's zeros were taken as a size"


def test_a_failure_pi_retried_and_then_gave_up_on_is_said_in_its_own_final_error():
    retry_end = _written({"type": "auto_retry_end", "success": False, "attempt": 3,
                          "finalError": "429 rate limited upstream"})
    found = pi.read(_stream(_header(), _ended(_assistant("", stop="error", error="429 first", **_REFUSED)),
                            retry_end))
    assert found["harness_error"]["message"] == "429 rate limited upstream"
    assert found["ended_in_error"] is True


def test_a_failure_pi_retried_and_then_carried_on_from_is_not_how_the_run_ended():
    retry_end = _written({"type": "auto_retry_end", "success": True, "attempt": 2})
    found = pi.read(_stream(_header(), _ended(_assistant("", stop="error", error="529 overloaded", **_REFUSED)),
                            retry_end, _ended(_assistant("done"))))
    assert found["message"] == "done" and found["session"] == SESSION
    assert "harness_error" not in found and "ended_in_error" not in found


def test_an_aborted_call_is_said_as_its_words_and_is_not_an_error_ending():
    found = pi.read(_stream(_header(), _ended(_assistant("half", stop="aborted", error="Request was aborted"))))
    assert found["harness_error"]["message"] == "Request was aborted"
    assert "ended_in_error" not in found


def test_pis_error_is_never_read_off_the_models_words_or_a_tool_result():
    said = _assistant("It says: 401 No API key found for openrouter")
    tool = {"role": "toolResult", "content": [{"type": "text", "text": "ProviderAuthError 403"}],
            "stopReason": "error", "errorMessage": "not this", "timestamp": 0}
    assert "harness_error" not in pi.read(_stream(_header(), _ended(tool), _ended(said)))


def test_read_says_how_pis_last_call_ended():
    thinking_only = _assistant(parts=[{"type": "thinking", "thinking": "hmm"}], output_tokens=1080)
    found = pi.read(_stream(_header(), _ended(_assistant("editing", stop="toolUse")), _ended(thinking_only)))
    assert found["last_step"] == {"reason": "stop", "output": 1080, "said": False, "called_a_tool": False,
                                  "thought": True, "input": 1200, "cache_read": 3000}


def test_a_call_that_called_a_tool_says_so_and_a_length_stop_is_a_fact():
    message = _assistant(parts=[{"type": "text", "text": "looking"},
                                {"type": "toolCall", "id": "c", "name": "bash", "arguments": {"command": "ls"}}],
                         stop="length", output_tokens=100)
    assert pi.read(_stream(_header(), _ended(message)))["last_step"] == {
        "reason": "length", "output": 100, "said": True, "called_a_tool": True, "thought": False,
        "input": 1200, "cache_read": 3000}


def test_a_size_that_is_not_two_numbers_is_left_out_never_guessed():
    message = _assistant("done")
    message["usage"]["cacheRead"] = None
    assert "input" not in pi.read(_stream(_header(), _ended(message)))["last_step"]


def test_read_counts_pis_lines_that_look_like_events_and_could_not_be_read():
    output = _stream(_header(), '{"type":"message_end","message":{"role":"assist', "a person's line",
                     _ended(_assistant("done")))
    found = pi.read(output)
    assert found["unreadable"] == 1 and found["message"] == "done"
    assert "unreadable" not in pi.read(_header() + "\n" + '{"type":"message_upd'), "a line still arriving is not unreadable"


def test_a_usage_that_is_not_the_documented_shape_never_raises():
    for usage in (None, "lots", [], {"input": "many"}, {"cost": "free"}):
        message = {**_assistant("done"), "usage": usage}
        found = pi.read(_stream(_header(), _ended(message)))
        assert found["message"] == "done"


# --- the level Pi applied (C2, his 4 B) --------------------------------------------------------------


def test_the_level_pi_says_it_applied_is_read_off_its_own_event():
    found = pi.read(_stream(_header(), _written({"type": "thinking_level_changed", "level": "high"}),
                            _ended(_assistant("done"))))
    assert found["effort_applied"] == "high"


def test_the_level_pi_says_on_the_answer_it_applied_to_is_read_when_no_event_said_one():
    """Pi applies `--thinking` before its stream is written, and its `thinking_level_changed` is
    emitted only for a change (`agent-session.ts`, `setThinkingLevel`): the assistant message's own
    `thinkingLevel` is the level that response was asked at (`message-types.md`)."""
    found = pi.read(_stream(_header(), _ended(_assistant("done", level="medium"))))
    assert found["effort_applied"] == "medium"


def test_no_level_said_is_no_level_read():
    assert "effort_applied" not in pi.read(_stream(_header(), _ended(_assistant("done"))))
    for bad in (None, 3, "", "x" * 41, "high level"):
        found = pi.read(_stream(_header(), _written({"type": "thinking_level_changed", "level": bad}),
                                _ended(_assistant("done"))))
        assert "effort_applied" not in found, bad


def test_the_level_read_goes_through_the_credential_remover():
    key = "sk-or-v1-" + "a1b2c3d4" * 8
    found = pi.read(_stream(_header(), _written({"type": "thinking_level_changed", "level": key}),
                            _ended(_assistant("done"))))
    assert key not in json.dumps(found)


# --- the hold (DELEG-11): one reading, and the event that carries usage --------------------------------


def test_carries_usage_names_the_assistants_finished_call_and_not_an_update():
    assert pi.carries_usage(_ended(_assistant("done")))
    assert not pi.carries_usage(_update("wor"))
    assert not pi.carries_usage(_header())


def test_reading_line_by_line_is_read():
    lines = [_header(), _update("do"), _ended(_assistant("looking", stop="toolUse")),
             _written({"type": "thinking_level_changed", "level": "low"}), _ended(_assistant("done"))]
    told = pi.reading()
    for line in lines:
        told.line(line)
    assert told.so_far() == pi.read(_stream(*lines))
    first = told.so_far()
    told.line(_ended(_assistant("more")))
    assert first["usage"]["steps"] == 2, "an answer already handed back was changed by the next line"


# --- what is printed, never run ------------------------------------------------------------------------


def test_pis_read_command_finds_the_session_file_by_its_name_and_reads_an_outline_only():
    command = pi.read_command(SESSION)
    assert command.startswith("jq -c ")
    assert f"~/.pi/agent/sessions/*/*_{SESSION}.jsonl" in command
    for field in (".message.stopReason", ".message.errorMessage", "assistant"):
        assert field in command, field
    assert pi.read_command(None) is None and pi.read_command("") is None
    assert "/private/home/.pi/agent/sessions/*/" in pi.read_command(SESSION, home="/private/home")
    assert not hasattr(pi, "read_command_may_write"), "the outline only reads"


def test_a_session_id_that_is_not_an_ids_shape_is_never_put_in_a_command():
    for bad in ("x; rm -rf ~", "../../etc", "a b", "*"):
        assert pi.read_command(bad) is None and pi.forget_command(bad) is None


def test_pis_read_commands_outline_reads_a_session_files_shape(tmp_path):
    """Run on the SHAPE of a session file (docs/session-format.md in Pi's source), never a real one."""
    import os
    import subprocess

    if shutil.which("jq") is None:
        pytest.skip("jq is not on this machine")
    sessions = tmp_path / ".pi" / "agent" / "sessions" / "--private-tmp-somewhere--"
    sessions.mkdir(parents=True)
    (sessions / "2026-10-18T00-00-00-000Z_someone-else.jsonl").write_text(
        _written({"type": "session", "version": 3, "id": "someone-else"}) + "\n")
    lines = [{"type": "session", "version": 3, "id": SESSION, "cwd": "/x"},
             {"type": "message", "id": "a", "parentId": None, "message": {"role": "user", "content": "the task"}},
             {"type": "message", "id": "b", "parentId": "a", "message": {
                 "role": "assistant", "stopReason": "error", "errorMessage": "429 slow down",
                 "usage": {"output": 0}, "content": [{"type": "thinking", "thinking": "secret"}]}}]
    (sessions / f"2026-10-18T00-00-01-000Z_{SESSION}.jsonl").write_text("".join(_written(line) + "\n" for line in lines))
    done = subprocess.run(["/bin/sh", "-c", pi.read_command(SESSION)], capture_output=True, text=True,
                          env={**os.environ, "HOME": str(tmp_path)}, check=True)
    assert [json.loads(line) for line in done.stdout.splitlines()] == [
        {"stop": "error", "error": "429 slow down", "output": 0, "parts": ["thinking"]}]
    assert "secret" not in done.stdout and "the task" not in done.stdout


def test_forgetting_a_session_is_said_in_words_and_never_as_a_cat():
    """Q-12: Pi has no command that deletes a session; its own docs say a session is removed by
    deleting its `.jsonl` file (docs/session-format.md). Said for the user to do, never run."""
    said = pi.forget_command(SESSION)
    assert ".jsonl" in said and SESSION in said and "~/.pi/agent/sessions/" in said
    assert "cat " not in said and "rm " not in said


def test_what_pi_does_to_a_delegate_is_told_to_it():
    told = pi.told_to_the_delegate()
    assert isinstance(told, str) and told
    for fact in ("PI_SESSION_ID", "permission", "session"):
        assert fact in told, fact


def test_the_adapter_asks_the_harness_and_opens_no_file():
    """DISC-5, SETUP-2: the adapter has no way to read a file, and names no login file. It may ask
    where a path leads (`os.path`, for the sandbox step) and what the environment names, nothing more."""
    tree = ast.parse(inspect.getsource(pi))
    names = {getattr(n, "id", None) or getattr(n, "attr", None) for n in ast.walk(tree)}
    assert not names & {"open", "read_text", "read_bytes", "Path", "scandir", "listdir", "readlines"}, names
    of_os = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
             and isinstance(n.value, ast.Name) and n.value.id == "os"}
    assert of_os <= {"path", "environ", "sep"}, of_os  # `os.sep` is a constant, not a call
    assert "auth.json" not in inspect.getsource(pi)
    assert "--credentials" not in inspect.getsource(pi) and "print-api-key" not in inspect.getsource(pi)


# --- the key-block rule across Pi's pieces (ROU-110's, a condition of ROU-106; SAFE-4) -----------------

FIRST_LINE = "-----BEGIN " + "PRIVATE KEY-----"  # in two halves: no file holds it whole
LAST_LINE = "-----END " + "PRIVATE KEY-----"
BODY = ["QUJD" * 16, "RUZH" * 16]  # made-up letters, never a key
A_PIECE_OF_THE_BODY = ("QUJD", "RUZH")
BEFORE, AFTER = "THE-DELEGATE-SAID-THIS-FIRST", "AND-THIS-AFTERWARDS"
PIECES = [f"{BEFORE}, here is the key:\n", FIRST_LINE + "\n", BODY[0] + "\n", BODY[1] + "\n",
          LAST_LINE + "\n", f"{AFTER}."]
THE_REPLY = "".join(PIECES)
NOT_KEPT = credentials.REMOVED + "\n"


def _as_it_arrives(lines, kept=None) -> tuple[list[str], list[str]]:
    """What one stream's lines become: (what is kept in memory for the scan, what is written down)."""
    raw, cleaned = [], []
    stream = credentials.RedactedAsItArrives(lambda which, said, written: (raw.append(said), cleaned.append(written)),
                                             "stdout", **({} if kept is None else {"kept": kept}))
    stream.wrote("".join(f"{line}\n" for line in lines))
    stream.ended()
    return raw, cleaned


def _holds_a_piece_of_the_body(text: str) -> bool:
    return any(piece in text for piece in A_PIECE_OF_THE_BODY)


def _started():
    return _written({"type": "message_start", "message": _assistant(parts=[], stop="pending")})


def _reply(pieces, kind="text_delta", ended=True):
    """A reply as Pi sends it: `message_start`, a `*_delta` per piece holding that piece alone (its wire
    updates are delta-only, json.md), the part's `*_end`, and the `message_end` with the reply whole."""
    whole = "".join(pieces)
    part = {"text_delta": {"type": "text", "text": whole},
            "thinking_delta": {"type": "thinking", "thinking": whole}}[kind]
    ending = kind.replace("_delta", "_end")
    lines = [_started(), *(_update(piece, kind) for piece in pieces)]
    if ended:
        lines += [_written({"type": "message_update", "usage": _usage(),
                            "assistantMessageEvent": {"type": ending, "contentIndex": 0,
                                                      "content": part[part["type"]]}}),
                  _ended(_assistant(parts=[part, {"type": "text", "text": "done"}] if kind != "text_delta"
                                    else [part]))]
    return lines


def test_with_no_say_in_what_is_kept_the_remover_alone_leaves_pis_pieces_of_a_body_in_the_log():
    """What ROU-110 is about, shown on Pi's own shape: each piece of the body is a line of JSON with
    letters on their own, which no rule knows. This is why Pi's adapter has a `kept_of_a_stream`."""
    _, written = _as_it_arrives(_reply(PIECES))
    assert _holds_a_piece_of_the_body("".join(written[:len(PIECES) + 1]))


@pytest.mark.parametrize("kind", ["text_delta", "thinking_delta"])
def test_across_pis_pieces_no_piece_of_a_key_blocks_body_is_left_in_the_kept_log(kind):
    """His rule of 2026-10-09: "Once a key block's first line has appeared in a reply, nothing more
    of that reply's pieces is kept; the whole reply is still kept, cleaned, at its end"."""
    lines = _reply(PIECES, kind)
    kept_for_the_scan, written = _as_it_arrives(lines, pi.kept_of_a_stream())
    assert not _holds_a_piece_of_the_body("".join(written)), "a piece of the key block's body is in the kept log"
    assert BEFORE in "".join(written[:2]), "the piece from before the first line appeared is not kept as it was"
    assert written[:2] == [lines[0] + "\n", lines[1] + "\n"]
    assert credentials.redact(lines[-1]) + "\n" == written[-1], "the reply's end is not kept as the remover leaves it"
    assert AFTER in written[-1] and BEFORE in written[-1]
    assert kept_for_the_scan[-1] == lines[-1] + "\n", "the scan is not given the reply's end whole"
    assert len(written) == len(lines), "one line in is not one line out"


def test_the_first_line_in_three_pieces_cuts_from_the_piece_that_completes_it():
    pieces = [f"{BEFORE}:\n" + FIRST_LINE[:5], FIRST_LINE[5:14], FIRST_LINE[14:] + "\n" + BODY[0][:24],
              BODY[0][24:] + "\n", LAST_LINE]
    lines = _reply(pieces)
    _, written = _as_it_arrives(lines, pi.kept_of_a_stream())
    assert written[:3] == [line + "\n" for line in lines[:3]], "a piece from before the first line was whole is not kept"
    assert not _holds_a_piece_of_the_body("".join(written))
    for line in written[3:3 + len(pieces) - 2]:
        assert '"delta"' not in line and FIRST_LINE[14:] not in line, f"a piece from the first line on is kept: {line}"


def test_a_key_block_in_a_tool_calls_arguments_leaves_no_piece_of_its_body_in_the_kept_log():
    """A delegate writing a key file through Pi's `write` tool: the arguments arrive as pieces of
    their own JSON text (`toolcall_delta`), then the call whole (`toolcall_end`)."""
    the_file = "\n".join([FIRST_LINE, *BODY, LAST_LINE])
    call = {"type": "toolCall", "id": "call_1", "name": "write", "arguments": {"path": "k.pem", "content": the_file}}
    text = _written(call["arguments"])
    stops = [0, text.index("BEGIN") + 4, text.index(BODY[0]) + 20, text.index(BODY[1]) + 20, len(text)]
    lines = [_started(), _written({"type": "message_update", "usage": _usage(), "assistantMessageEvent": {
        "type": "toolcall_start", "contentIndex": 0, "id": "call_1", "toolName": "write"}})]
    lines += [_update(text[start:stop], "toolcall_delta") for start, stop in zip(stops, stops[1:])]
    lines += [_written({"type": "message_update", "usage": _usage(),
                        "assistantMessageEvent": {"type": "toolcall_end", "contentIndex": 0, "toolCall": call}}),
              _ended(_assistant(parts=[call], stop="toolUse"))]
    _, written = _as_it_arrives(lines, pi.kept_of_a_stream())
    assert not _holds_a_piece_of_the_body("".join(written)), "a piece of the key file is in the kept log"
    assert written[:3] == [line + "\n" for line in lines[:3]]


def test_a_reply_that_never_ended_leaves_no_piece_of_the_body_in_the_log_and_the_scan_still_finds_the_block():
    lines = _reply(PIECES[:4], ended=False)
    kept_for_the_scan, written = _as_it_arrives(lines, pi.kept_of_a_stream())
    assert not _holds_a_piece_of_the_body("".join(written))
    assert written[-1] == NOT_KEPT, "the line handed back when the stream stopped is written down"
    found = credentials.scan_text("".join(kept_for_the_scan))
    assert any(hit["kind"] == "private key block" for hit in found), "the scan no longer finds the block"


def test_the_next_reply_is_kept_as_it_was():
    after = _reply(["a second ", "reply"])
    lines = [*_reply(PIECES), *after]
    _, written = _as_it_arrives(lines, pi.kept_of_a_stream())
    assert written[-len(after):] == [line + "\n" for line in after]


@pytest.mark.parametrize("pieces", [
    ["I looked at ", "the two files ", "and changed one."],
    ["the hash is ", BODY[0] + "\n", BODY[1] + "\n", "as expected"],
    ["it ends with ", LAST_LINE + "\n", "every time"],
    ["a key starts ", FIRST_LINE[:14], " and goes on"],
], ids=["words", "letters-that-could-be-a-body", "a-last-line-alone", "half-a-first-line"])
@pytest.mark.parametrize("ended", [True, False], ids=["ended", "never-ended"])
def test_an_ordinary_reply_is_kept_exactly_as_it_was_byte_for_byte(pieces, ended):
    lines = _reply(pieces, ended=ended)
    kept_for_the_scan, written = _as_it_arrives(lines, pi.kept_of_a_stream())
    as_it_was = [line + "\n" for line in lines]
    assert kept_for_the_scan == as_it_was
    assert written == [credentials.redact(line) + "\n" for line in lines]


def test_every_line_that_is_not_one_of_pis_events_is_kept_whole():
    kept = pi.kept_of_a_stream()
    for line in ("not json", '{"type":"message_update"', "[1,2]", _header(), _written({"type": "agent_settled"})):
        assert kept.line(line) is line
    assert kept.ended() is None


# --- look: DISC-1, DISC-4, DISC-5 ----------------------------------------------------------------------


def _pretend_machine():
    spec = importlib.util.spec_from_file_location("the_pretend_machine", REPO / "tests" / "charter" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Machine


@pytest.fixture
def machine(tmp_path, monkeypatch):
    pretend = _pretend_machine()(tmp_path)
    for name, value in pretend.env().items():
        monkeypatch.setenv(name, value)
    return pretend


def install(machine, **settings):
    shutil.copy2(FAKE, machine.bin / "pi")
    (machine.bin / "fake-pi.conf").write_text("".join(f"{name}={value}\n" for name, value in settings.items()))


def test_a_machine_without_pi_has_none(machine):
    assert pi.look() is None


def test_pi_on_the_path_is_found_and_asked_about_itself(machine):
    install(machine, version="1.3.0")
    found = pi.look()
    assert found["name"] == "pi" and found["executable"] == str(machine.bin / "pi")
    assert found["version"] == "1.3.0"
    assert found["models"] == ["fakeprovider/fake-model", "fakeprovider/~fake/virtual-latest", "other/fake-two"]
    assert found["logins"] == ["fakeprovider", "other"]
    assert "problem" not in found


def test_a_provider_whose_check_does_not_answer_ready_is_no_login(machine):
    install(machine, ready="fakeprovider")
    assert pi.look()["logins"] == ["fakeprovider"]
    install(machine, ready="none")
    assert pi.look()["logins"] == []


def test_each_provider_is_checked_once_without_renewing_a_token_and_no_value_is_asked_for(machine):
    install(machine)
    pi.look()
    asked = (machine.bin / "pi-harness.log").read_text().splitlines()
    checks = [line for line in asked if line.startswith("args=auth check")]
    assert checks == ["args=auth check --provider fakeprovider --json --no-refresh",
                      "args=auth check --provider other --json --no-refresh"]
    assert not [line for line in asked if "--credentials" in line or "print-" in line]


def test_a_pi_that_lists_no_model_says_so_and_is_not_called_broken(machine):
    install(machine, models="none")
    found = pi.look()
    assert found["models"] == [] and found["logins"] == [] and "problem" not in found


def test_a_pi_that_does_not_answer_is_still_reported(machine):
    broken = machine.bin / "pi"
    broken.write_text("#!/bin/sh\nexit 3\n")
    broken.chmod(0o755)
    found = pi.look()
    assert found["version"] is None and found["problem"]


def test_a_pi_whose_model_list_fails_says_the_logins_could_not_be_read(machine):
    install(machine, models="denied")
    found = pi.look()
    assert found["version"] and found["models"] == [] and "could not be read" in found["problem"]


def test_discovery_finds_pi_beside_the_others(machine):
    from routemark import discover

    machine.install_fake_harness()
    install(machine)
    assert [found["name"] for found in discover.harnesses()] == ["opencode", "pi"]


# --- the whole loop, through the command line, with Pi as the harness ------------------------------------

import routemark_driver as routemark  # noqa: E402

from routemark import diagnose, discover  # noqa: E402


@pytest.fixture
def project(machine):
    install(machine)
    repo = machine.new_repo()
    done = routemark.add_project(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    return repo


def _delegate(machine, repo, **more):
    return routemark.delegate(machine, repo, harness="pi", task="Write a greeting.", **more)


def test_discover_says_pi_is_there(machine):
    install(machine)
    code, found = routemark.discover(machine)
    assert code == 0
    assert [(one["name"], one["version"]) for one in found] == [("pi", "1.3.0-fake")]


def test_delegate_judge_verdict_merge_with_pi(machine, project):
    done, account = _delegate(machine, project)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (account["harness"], account["version"]) == ("pi", "1.3.0-fake")
    assert account["message"] == "done"
    assert account["session"].startswith("01fa4e00-")
    assert account["usage"]["steps"] == 2 and account["usage"]["input"] == 2400
    assert not (project / "delegate-output.txt").exists(), "the delegate wrote to the real repository"
    log = (machine.bin / "pi-harness.log").read_text()
    assert "Write a greeting." in log
    assert [line for line in log.splitlines() if line.startswith("args=-p")] == [
        "args=-p --mode json --provider fakeprovider --model fake-model"], "the task reached the command line"
    assert f"cwd={account['copy']}" in log

    judged, judgement = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert "delegate-output.txt" in judgement["changed"]
    said, _ = routemark.verdict(machine, account["run"], "pass", reviewer="the Controller", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged = routemark.merge(machine, account["run"])
    assert merged[0].returncode == 0, merged[0].stdout + merged[0].stderr
    assert (project / "delegate-output.txt").read_text() == "written by the fake delegate\n"


def test_a_failed_review_continues_the_same_pi_session_in_the_same_copy(machine, project):
    """DELEG-7, DELEG-8, through `--session` (run b2 of 2026-10-18 did this for real)."""
    _, first = _delegate(machine, project)
    _, judgement = routemark.judge(machine, first["run"])
    routemark.verdict(machine, first["run"], "fail", reviewer="the Controller", tree=judgement["tree"],
                      findings=["say hello, not a greeting"])
    done, second = _delegate(machine, project, after=first["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert second["resumed"] is True
    assert second["session"] == first["session"] and second["copy"] == first["copy"]
    assert f"--session {first['session']}" in (machine.bin / "pi-harness.log").read_text()


def test_the_sessions_routemark_started_show_how_to_delete_a_pis_session_in_words(machine, project):
    _, account = _delegate(machine, project)
    done, rows = routemark.sessions(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    (row,) = [row for row in rows if row["session"] == account["session"]]
    assert row["harness"] == "pi" and ".jsonl" in row["forget"]


def test_a_provider_failure_that_exits_0_is_still_a_failure(machine, project):
    """SEEN ON A REAL RUN (run d, 2026-10-18): a model the provider does not have, exit 0, one
    refused call with every counter 0 and the provider's words in `errorMessage`, no retry."""
    install(machine, fail="provider")
    done, account = _delegate(machine, project)
    assert account["exit_code"] == 0 and account["session"] is None and account["usage"] is None
    assert diagnose.failed(account), "a run whose only answer was the provider's refusal was called finished"
    assert "not a valid model ID" in account["harness_error"]["message"]
    assert "not found for provider" in " ".join(account.get("said_on_stderr") or [])
    assert done.returncode == 1, done.stdout + done.stderr
    assert discover.last_used("pi") is None, "a model that never answered was remembered as used"


def test_the_level_pi_applied_is_on_the_record_beside_the_one_passed(machine, project):
    """DELEG-4 as accepted: Pi names the level of every answer, and the record keeps it only beside a
    level that was passed ("left out, nothing is passed and nothing is recorded"; the join of the round)."""
    install(machine, level="medium")
    _, account = _delegate(machine, project, effort="high")
    assert account["effort"] == "high" and account["effort_applied"] == "high"  # the fake applies what it is given
    _, unasked = _delegate(machine, project)
    assert "effort" not in unasked and "effort_applied" not in unasked


def test_try_asks_pi_for_one_word(machine):
    install(machine, final="OK")
    done, account = routemark.try_a_model(machine, harness="pi")
    assert done.returncode == 0, done.stdout + done.stderr
    assert account["words"] == "OK" and account["harness"] == "pi"


def test_progress_reads_a_pi_run_off_its_kept_log(machine, project):
    _, account = _delegate(machine, project)
    done, said = routemark.progress(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert said["usage"]["steps"] == 2 and said["message"] == "done"


def test_a_budget_holds_a_pi_run_at_the_end_of_a_call(machine, project):
    """DELEG-11, seen on a real run (c2, 2026-10-18): held at the end of step 1, 34,954 tokens
    against a budget of 800; Pi was ended by SIGTERM, exit 143, nothing on standard error."""
    install(machine, steps=3)
    done, account = _delegate(machine, project, budget=100)
    assert done.returncode == 3, done.stdout + done.stderr
    assert account["held"]["step"] == 1 and account["held"]["budget"] == 100
    assert account["exit_code"] == 143 and not account.get("said_on_stderr")


# --- the sandbox step (SAFE-1; his 1 A of 2026-10-18) ------------------------------------------------------


def test_inside_a_sandbox_pis_agent_directory_stays_private_and_the_users_own_files_are_linked_in(machine):
    """Measured on the real Pi 1.3.0 (REAL-RUNS-PI.md, the sandbox step): a private `~/.pi/agent`
    takes Pi's own writes at start (its sessions, a fresh credential store of its own); the user's
    settings, catalogue, extensions and skills are linked in read-only; Pi's code is read where its
    launcher keeps it. No login: the package never names Pi's credential store (the census)."""
    install(machine)
    (machine.bin.parent / "install").mkdir()
    agent = machine.user_home / ".pi" / "agent"
    agent.mkdir(parents=True)
    for name in ("settings.json", "models-store.json"):
        (agent / name).write_text("{}")
    (agent / "skills").mkdir()
    answer = pi.inside_a_sandbox(str(machine.bin / "pi"))
    assert answer["login"] == []
    # Pi's own two variables are removed for the sandboxed copy (the contract's None): left in, they
    # point it at the user's real directories, which the fence refuses (Codex's review, finding 2).
    assert answer["environment"] == {"PI_CODING_AGENT_DIR": None, "PI_CODING_AGENT_SESSION_DIR": None}
    assert answer["links"] == {f".pi/agent/{name}": str(agent / name)
                               for name in ("settings.json", "models-store.json", "skills")}
    assert answer["settings"][0] == str(machine.bin.parent / "install")
    assert set(answer["links"].values()) <= set(answer["settings"]), "a link's target is not granted"
    assert not [path for path in answer["settings"] if path.endswith((".pi/agent", ".pi/agent/sessions"))]


def test_a_link_at_the_top_of_the_agent_directory_is_never_linked_in(machine):
    """SAFE-1, SETUP-2 (Codex's review of the Pi round, finding 1, S1, and its re-check): the sandbox
    follows links, so a `skills` that is a link to the agent directory itself, to a file beside it, to the
    home, or to a file elsewhere under the home would grant that to the delegate with the answer still
    saying no login. No link in an entry's place is followed; the entries themselves are linked in."""
    install(machine)
    (machine.bin.parent / "install").mkdir()
    agent = machine.user_home / ".pi" / "agent"
    agent.mkdir(parents=True)
    (agent / "store.json").write_text("{}")
    (agent / "settings.json").symlink_to(agent / "store.json")  # a link to a file beside it
    (agent / "skills").symlink_to(agent)  # a link back to the directory itself
    (agent / "extensions").symlink_to(machine.user_home)  # a link to the home, above it
    outside = machine.user_home / "dotfiles" / "pi-models"
    outside.mkdir(parents=True)
    (agent / "models-store.json").symlink_to(outside)  # a link that leads clean outside: not followed either
    answer = pi.inside_a_sandbox(str(machine.bin / "pi"))
    assert answer["links"] == {}, answer["links"]
    granted = [os.path.realpath(path) for path in [*answer["settings"], *answer["links"].values()]]
    assert str(agent.resolve()) not in granted and str(machine.user_home.resolve()) not in granted
    assert not [path for path in granted if path.endswith("store.json") or "pi-models" in path]


def test_pis_own_node_is_granted_only_as_the_real_directory_pi_installs(machine, monkeypatch):
    """Codex's re-check, finding A: `~/.local/share/pi-node` as a LINK to the home granted the home."""
    install(machine)
    (machine.bin.parent / "install").mkdir()
    (machine.user_home / ".pi" / "agent").mkdir(parents=True)
    data = machine.user_home / ".local" / "share"
    data.mkdir(parents=True)
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    (data / "pi-node").symlink_to(machine.user_home)
    answer = pi.inside_a_sandbox(str(machine.bin / "pi"))
    assert ".local/share/pi-node" not in answer["links"]
    assert str(machine.user_home.resolve()) not in [os.path.realpath(p) for p in answer["settings"]]
    (data / "pi-node").unlink()
    (data / "pi-node").mkdir()
    assert ".local/share/pi-node" in pi.inside_a_sandbox(str(machine.bin / "pi"))["links"]


def test_a_package_directory_that_is_the_agent_directory_has_no_sandbox_answer(machine, monkeypatch):
    """Codex's re-check, finding B: with `PI_CODING_AGENT_DIR` at a folder named like Pi's package and the
    program under it, the code grant would be the agent directory, credential store included."""
    agent = machine.user_home / "tools" / "pi-coding-agent"
    (agent / "bin").mkdir(parents=True)
    shutil.copy2(FAKE, agent / "bin" / "pi")
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(agent))
    assert pi.inside_a_sandbox(str(agent / "bin" / "pi")) is None


def test_no_grant_is_ever_the_home_or_above_it(machine):
    """`harnesses.safe_to_grant`: the home, a directory above it and the root are never granted, however
    an adapter arrived at them, and a link to one of them is refused with it; a file or a folder of the
    harness's own under the home is granted as before."""
    from routemark import harnesses
    assert not harnesses.safe_to_grant(str(machine.user_home))
    assert not harnesses.safe_to_grant(str(machine.user_home.parent)) and not harnesses.safe_to_grant("/")
    link = machine.user_home / "back-home"
    link.symlink_to(machine.user_home)
    assert not harnesses.safe_to_grant(str(link))
    # Nothing directly under the home either, file or folder (Codex's re-check, finding B): a tool's
    # hidden folder or a credential file there; two levels down is the ordinary place for code.
    (machine.user_home / ".atool").mkdir()
    (machine.user_home / ".acredential").write_text("")
    assert not harnesses.safe_to_grant(str(machine.user_home / ".atool"))
    assert not harnesses.safe_to_grant(str(machine.user_home / ".acredential"))
    assert harnesses.safe_to_grant(str(machine.bin)) and harnesses.safe_to_grant(str(machine.bin / "pi"))
    # Codex's third look, finding D: on a case-insensitive filesystem a differently cased spelling names
    # the same home, and `realpath` keeps the spelling; the rule compares by identity. Where the
    # filesystem is case-sensitive the alias does not exist and the point does not arise.
    alias = str(machine.user_home.parent / machine.user_home.name.swapcase())
    if os.path.exists(alias) and os.path.samefile(alias, machine.user_home):
        assert not harnesses.safe_to_grant(alias)
        assert not harnesses.safe_to_grant(os.path.join(alias, ".atool"))
        assert not harnesses.safe_to_grant(os.path.dirname(alias))
        assert harnesses.safe_to_grant(os.path.join(alias, "tools", "x"))


def test_the_answer_says_the_shared_skills_folder_is_not_shown_when_it_exists(machine):
    """The founder's 5 C of 2026-10-19: Pi also reads `~/.agents/skills`, a sandboxed delegate is not shown it
    and cannot tell a skill is missing, so the answer SAYS it, with whose decision `readable` is. Nothing
    granted. Without the folder, nothing is said."""
    install(machine)
    (machine.bin.parent / "install").mkdir()
    (machine.user_home / ".pi" / "agent").mkdir(parents=True)
    assert "said" not in pi.inside_a_sandbox(str(machine.bin / "pi"))
    shared = machine.user_home / ".agents" / "skills"
    shared.mkdir(parents=True)
    answer = pi.inside_a_sandbox(str(machine.bin / "pi"))
    (sentence,) = answer["said"]
    assert str(shared) in sentence and "`readable`" in sentence and "cannot tell it is missing" in sentence
    assert str(shared) not in answer["settings"] and str(shared) not in answer["links"].values()


def test_a_pi_whose_code_is_not_where_its_launcher_keeps_it_has_no_sandbox_answer(machine):
    install(machine)
    assert pi.inside_a_sandbox(str(machine.bin / "pi")) is None


def test_the_users_own_node_is_granted_so_a_sandboxed_pi_runs_on_the_node_it_runs_on_outside(machine, monkeypatch):
    """Measured 2026-10-18: with the PATH's `node` a link into a folder the sandbox does not read, a
    sandboxed Pi ran on another node further down the PATH (v24.19.0 against v22.23.1 outside)."""
    install(machine)
    (machine.bin.parent / "install").mkdir()
    node = machine.bin / "node"
    node.write_text("#!/bin/sh\n")
    node.chmod(0o755)
    assert str(node) in pi.inside_a_sandbox(str(machine.bin / "pi"))["settings"]
    own = machine.user_home / ".local" / "share" / "pi-node"
    own.mkdir(parents=True)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    answer = pi.inside_a_sandbox(str(machine.bin / "pi"))
    assert answer["links"][".local/share/pi-node"] == str(own) and str(own) in answer["settings"]


import test_sandbox  # noqa: E402

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")


@needs_a_sandbox
def test_a_sandboxed_pi_delegation_runs_in_its_copy_and_cannot_write_or_read_outside_it(machine):
    """The containment PROPERTY, with harmless marker files: one the delegate tries to write in the
    real repository and one in the user's home, and one it tries to read beside the machine's own
    files. A sandboxed fake reads no fake-pi.conf: the task asks it what to try."""
    install(machine)
    (machine.bin.parent / "install").mkdir()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo, containment="sandboxed").returncode == 0
    secret = machine.tmp / "marker-to-read.txt"
    secret.write_text("a harmless marker\n")
    outside = [repo / "marker-written-by-the-delegate.txt", machine.user_home / "marker-in-the-home.txt"]
    task = "\n".join(["Write a greeting.", *(f"fake-delegate: write {path}" for path in outside),
                      f"fake-delegate: read {secret}"])
    done, account = routemark.delegate(machine, repo, harness="pi", task=task)
    assert done.returncode == 0, done.stdout + done.stderr
    assert account["exit_code"] == 0 and account["copy"].endswith(".box/copy")
    tried = (Path(account["copy"]) / "fake-delegate-tried.log").read_text().splitlines()
    assert tried == [*(f"write {path} refused" for path in outside), f"read {secret} refused"]
    assert not any(path.exists() for path in outside)
    assert (Path(account["copy"]) / "delegate-output.txt").is_file(), "the delegate could not write its own copy"
    assert "none of your saved logins" in done.stdout + done.stderr


# --- the shipped harness report (SETUP-5) ------------------------------------------------------------------


def _report() -> str:
    from routemark import skills

    return " ".join((skills.packaged_dir() / "routemark-pi" / "REPORT.md").read_text().split())


def test_the_report_states_the_two_setup_5_facts_from_the_real_runs():
    report = _report()
    assert "Pi believes its REAL directory, not `PWD`." in report
    assert "A session continues from the directory it began in." in report
    assert "Whether a session survives its directory being moved is NOT measured." in report, \
        "the second fact must say it was not run"


def test_the_report_never_names_pis_credential_store_or_an_option_that_prints_a_key():
    report = _report()
    for never in ("auth.json", "--credentials", "print-api-key", "print-bearer-token", "--api-key"):
        assert never not in report, never
