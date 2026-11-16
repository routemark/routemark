"""SETUP-3, DISC-4, FIX-2, MEAS-1: the OpenCode adapter.

Fixtures below are synthetic: they mimic the *shape* OpenCode's own
`--format json` event stream and error text take (one JSON object per line,
carrying `type`, `sessionID` and, for a finished step, `part.tokens`/`part.cost`;
an early or mid-run failure as plain text or as an `{"type":"error",...}` line),
not bytes captured from a real run. `command` and `read` are exercised
together with what `command` would plausibly produce, but this file never
invokes the real harness.
"""

from __future__ import annotations

import json

from routemark.harnesses import opencode


def test_command_runs_the_task_without_interaction_in_machine_readable_format():
    argv, feeding = opencode.command("/usr/local/bin/opencode", "add a test", "anthropic", "claude-x")
    assert argv[0] == "/usr/local/bin/opencode"
    assert argv[1] == "run"
    assert "--model" in argv
    assert argv[argv.index("--model") + 1] == "anthropic/claude-x"
    assert "--format" in argv
    assert argv[argv.index("--format") + 1] == "json"
    assert feeding == "add a test"  # the task, unmangled, on standard input
    # no interactive/mini mode, and no session pinned when none was asked for
    assert "--interactive" not in argv
    assert "--mini" not in argv


def test_the_task_is_handed_over_on_standard_input_and_never_on_the_command_line():
    """Finding N, pilot 2: the whole contract sat on `opencode.exe`'s command line.

    Two consequences, both real. Every user of the machine could read the
    contract through `ps`; and a `pkill -f` matching any phrase of it, run from
    outside the harness's own process tree, ended the harness with exit -15 and
    nothing said -- an acceptance line reading `uv run uvicorn streaks.main:app`
    is matched by `pkill -f "uvicorn streaks"`.
    """
    task = 'fix the "quoting" bug\nand add a test\nuv run uvicorn streaks.main:app'
    argv, feeding = opencode.command("opencode", task, "fakeprovider", "fake-model")
    assert feeding == task  # whole, quotes and newlines intact: a stream, nothing to escape
    for word in argv:
        for phrase in ("quoting", "add a test", "uvicorn streaks"):
            assert phrase not in word, f"{phrase!r} is on the command line, in {word!r}"


def test_command_continues_a_named_session_when_one_is_given():
    """DELEG-8: the same session, so the delegate does not pay again to relearn the task."""
    argv, feeding = opencode.command("opencode", "fix finding 1", "fakeprovider", "fake-model",
                                     session="ses_0123456789")
    assert "--session" in argv
    assert argv[argv.index("--session") + 1] == "ses_0123456789"
    assert argv[1] == "run" and feeding == "fix finding 1"
    assert not [word for word in argv if "fix finding 1" in word]
    assert argv[argv.index("--model") + 1] == "fakeprovider/fake-model"
    assert "--fork" not in argv  # continue the session, do not branch it
    assert "--continue" not in argv  # this session, named, not whichever was last


def test_command_takes_a_session_the_contract_can_be_asked_about():
    """The contract's way of saying "this harness can continue a session" (SETUP-3)."""
    import inspect

    assert "session" in inspect.signature(opencode.command).parameters


SESSION = "ses_fake00000000000000000000001"


def _event(kind: str, **extra) -> str:
    return json.dumps({"type": kind, "timestamp": 1234567890000, "sessionID": SESSION, **extra})


def _text_part(text: str, part_id: str = "prt_2") -> dict:
    return {
        "id": part_id,
        "sessionID": SESSION,
        "messageID": "msg_1",
        "type": "text",
        "text": text,
        "time": {"start": 1234567890000, "end": 1234567890100},
    }


def _step_finish_part(*, input_tokens=123, output_tokens=45, cost=0.0021, part_id="prt_3") -> dict:
    return {
        "id": part_id,
        "sessionID": SESSION,
        "messageID": "msg_1",
        "type": "step-finish",
        "reason": "stop",
        "cost": cost,
        "tokens": {
            "input": input_tokens,
            "output": output_tokens,
            "reasoning": 0,
            "cache": {"read": 0, "write": 0},
        },
    }


def test_read_finds_the_final_message_the_session_and_the_token_usage():
    output = "\n".join(
        [
            _event("step_start", part={"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1", "type": "step-start"}),
            _event("text", part=_text_part("done")),
            _event("step_finish", part=_step_finish_part()),
        ]
    )
    found = opencode.read(output)
    assert found["message"] == "done"
    assert found["session"] == SESSION
    assert found["usage"]["input"] == 123
    assert found["usage"]["output"] == 45


def test_read_keeps_the_last_of_several_text_parts_as_the_final_message():
    output = "\n".join(
        [
            _event("text", part=_text_part("thinking out loud", part_id="prt_2")),
            _event("text", part=_text_part("the actual answer", part_id="prt_4")),
        ]
    )
    assert opencode.read(output)["message"] == "the actual answer"


def test_read_reports_no_usage_when_the_harness_never_said():
    output = _event("text", part=_text_part("done"))
    found = opencode.read(output)
    assert found["message"] == "done"
    assert found["usage"] is None


def test_read_adds_up_every_step_finish_because_a_run_is_several_steps():
    """It used to take the last one. A real run showed that is one step's usage, not the run's."""
    output = "\n".join(
        [
            _event("step_finish", part=_step_finish_part(input_tokens=10, output_tokens=1)),
            _event("step_finish", part=_step_finish_part(input_tokens=200, output_tokens=99)),
        ]
    )
    usage = opencode.read(output)["usage"]
    assert usage["input"] == 210
    assert usage["output"] == 100


def test_read_falls_back_to_an_error_events_own_words_when_that_is_the_last_thing_said():
    output = "\n".join(
        [
            _event("text", part=_text_part("starting")),
            _event(
                "error",
                error={"name": "ProviderAuthError", "data": {"providerID": "anthropic", "message": "Incorrect API key provided"}},
            ),
        ]
    )
    found = opencode.read(output)
    assert found["message"] == "Incorrect API key provided"
    assert found["session"] == SESSION


def test_read_ignores_lines_that_are_not_json_and_stray_ansi_noise():
    output = "\n".join(
        [
            "\x1b[2K\x1b[1Gspinner noise",
            _event("text", part=_text_part("done")),
            "not json at all {{{",
        ]
    )
    assert opencode.read(output)["message"] == "done"


def test_read_of_empty_output_says_nothing_rather_than_guessing():
    found = opencode.read("")
    assert found == {"message": None, "usage": None, "session": None}


# --- an error event is not evidence that anything ran (Codex finding 3) ------
#
# The real OpenCode, asked for a model the provider does not have, prints ONE
# event -- an error carrying a session id -- and exits 1 in under a second.
# Nothing ran and nothing was written. Taking the session id off that event
# made `diagnose.did_work` say the run had worked, and the command line then
# told a run that did literally nothing that its copy might hold a result and
# to judge it first. A session id on an error event says the harness opened a
# session, not that the delegate did anything in it.


def test_read_takes_no_session_from_an_error_only_stream():
    """The exact shape the real OpenCode printed for a wrong model name (2026-09-20)."""
    from routemark import diagnose
    output = json.dumps({
        "type": "error", "timestamp": 1234567890000, "sessionID": SESSION,
        "error": {"name": "UnknownError", "data": {"message": "Unexpected server error."}},
    })
    found = opencode.read(output)
    assert found["message"] == "Unexpected server error."
    assert found["session"] is None
    assert found["usage"] is None
    assert diagnose.did_work(found) is False


def test_read_keeps_the_session_a_run_that_worked_reported_before_it_failed():
    """The regression that matters: work first, error last, and the session survives.

    `read` walks the stream in order, so a run that did real work has already
    had its session set by the events that carried the work. The pilot's own
    case -- four minutes of work and then a failure -- still reports its
    session, and is still a run that did work.
    """
    from routemark import diagnose
    output = "\n".join([
        _event("step_start", part={"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1",
                                   "type": "step-start"}),
        _event("text", part=_text_part("half done")),
        _event("step_finish", part=_step_finish_part(input_tokens=123, output_tokens=45)),
        _event("error", error={"name": "UnknownError",
                               "data": {"message": "Unexpected server error."}}),
    ])
    found = opencode.read(output)
    assert found["session"] == SESSION
    assert found["usage"]["steps"] == 1 and found["usage"]["input"] == 123
    assert found["message"] == "Unexpected server error."
    assert diagnose.did_work(found) is True


def test_read_takes_no_session_from_a_step_that_started_and_ended_in_the_harnesss_own_error():
    """OpenCode 2.1.3 with a key its provider refused (MEASURE-P, "Seen on the way"): a `step_start` carrying the
    session id, then 2.x's `error` event, exit 1, no model reached. A step that started and never finished, with no
    usage reported and the stream ended in the harness's own error, is not a session that did work. Read by the
    events' types and keys, never their words."""
    from routemark import diagnose
    output = "\n".join([
        _event("step_start", part={"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1", "type": "step-start"}),
        _event("error", error={"type": "provider.auth", "message": "Invalid Authentication", "status": 401,
                               "response": {}}),
    ])
    found = opencode.read(output)
    assert found["ended_in_error"] is True and found["usage"] is None
    assert found["session"] is None, found
    assert diagnose.did_work(found) is False


def test_read_keeps_the_session_of_a_step_that_called_a_tool_before_the_harnesss_own_error():
    """The other half: a step that got as far as a tool call before the error is work, finished or not."""
    from routemark import diagnose
    output = "\n".join([
        _event("step_start", part={"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1", "type": "step-start"}),
        _event("tool_use", part={"type": "tool", "tool": "edit", "state": {"status": "completed"}}),
        _event("error", error={"type": "provider.auth", "message": "Invalid Authentication", "status": 401}),
    ])
    found = opencode.read(output)
    assert found["session"] == SESSION
    assert diagnose.did_work(found) is True


# --- forget_command: Q-12, the harness's own way to delete one of its sessions ---


def test_forget_command_is_opencodes_own_session_delete():
    """Confirmed with `opencode session --help`. Routemark never runs this; it is text for the user."""
    assert opencode.forget_command("ses_fake00000000000000000000001") == \
        "opencode session delete ses_fake00000000000000000000001"


def test_forget_command_takes_the_id_read_reported():
    """The id it is given is exactly the one `read()` hands back, unmodified."""
    found = opencode.read(_event("text", part=_text_part("done")))
    assert opencode.forget_command(found["session"]) == f"opencode session delete {SESSION}"


def test_usage_is_the_whole_runs_not_the_last_steps():
    """Found by a real run (2026-09-19): a run is several steps, each with its own `step_finish`.
    Six steps costing 0.188 in all were recorded as the last step's 0.018."""
    import json as _json

    def step(tokens_in, tokens_out, reasoning, read, cost):
        return _json.dumps({"type": "step_finish", "sessionID": "ses_x", "part": {
            "tokens": {"total": tokens_in + tokens_out, "input": tokens_in, "output": tokens_out,
                       "reasoning": reasoning, "cache": {"read": read, "write": 0}}, "cost": cost}})

    output = "\n".join([step(67656, 165, 38, 0, 0.09), step(460, 110, 0, 67000, 0.05), step(119, 69, 23, 68613, 0.04)])
    usage = opencode.read(output)["usage"]
    assert (usage["input"], usage["output"], usage["reasoning"]) == (68235, 344, 61)
    assert usage["cache"] == {"read": 135613, "write": 0}
    assert round(usage["cost"], 6) == 0.18
    assert usage["steps"] == 3


def test_usage_that_changes_shape_between_steps_is_added_where_it_can_be_and_never_raises():
    import json as _json
    steps = [{"tokens": {"input": 5, "cache": 7}, "cost": 0.1}, {"tokens": {"input": 6, "cache": {"read": 9}}, "cost": "free"}]
    output = "\n".join(_json.dumps({"type": "step_finish", "sessionID": "s", "part": step}) for step in steps)
    usage = opencode.read(output)["usage"]
    assert usage["input"] == 11 and usage["cost"] == 0.1


# --- what it must reach from inside a sandbox (SAFE-1, SETUP-2) -----------------
#
# Asked of the harness itself, through the fake: the adapter holds no path of
# its own. What the fake prints for `auth list` and `debug paths` is pinned
# against the real 1.18.30 in tests/test_fake_harness_matches_the_real_one.py.

from test_discover import install, machine  # noqa: E402, F401  (fixtures)

LOGIN_FILE_NAME = "auth" + ".json"  # spelled here, in a test; the adapter's source never holds it


def test_inside_a_sandbox_says_what_the_harness_told_it(machine):
    """The login file's path is the one on the first line of the harness's own `auth list`; the
    settings directory and the catalogue come from its own `debug paths` (the measurements' b3)."""
    install(machine)
    answer = opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))

    login = f"{machine}/.local/share/opencode/{LOGIN_FILE_NAME}"
    config = f"{machine}/.config/opencode"
    catalogue = f"{machine}/.cache/opencode/models.json"
    assert answer == {
        "login": [login],
        "settings": [config, catalogue],
        "links": {f".local/share/opencode/{LOGIN_FILE_NAME}": login},
        "unreadable": [f"{config}/service.json"],
        "environment": {"OPENCODE_CONFIG_DIR": config, "OPENCODE_MODELS_PATH": catalogue},
        # The key round (K1): which settings files there are; Routemark reads them for the keys they name.
        "settings_files": [f"{config}/config.json", f"{config}/opencode.json", f"{config}/opencode.jsonc"],
        # ROU-213 ("B: mask the rest", 2026-11-14): what it reads at the top of its settings folder, measured.
        "read_at_the_top": {config: ["config.json", "opencode.json", "opencode.jsonc", "AGENTS.md"]},
        # ROU-209 ("A, take it out", 2026-11-13): the catalogue stays out of an image run; a sandbox keeps it.
        "not_in_an_image": [catalogue],
    }


def test_every_link_leads_to_something_the_answer_grants(machine):
    install(machine)
    answer = opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))
    assert set(answer["links"].values()) <= set(answer["login"]) | set(answer["settings"])
    assert not any(where.startswith("/") or ".." in where.split("/") for where in answer["links"])


def test_a_login_kept_outside_the_home_is_named_as_the_harness_names_it(machine, monkeypatch):
    """The real one prints an absolute path when its data directory is not under the home. The link
    still goes where a PRIVATE home's harness will look: the default data directory."""
    install(machine)
    moved = machine.parent / f"{machine.name}-elsewhere"
    monkeypatch.setenv("XDG_DATA_HOME", str(moved))
    answer = opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))
    assert answer["login"] == [f"{moved}/opencode/{LOGIN_FILE_NAME}"]
    assert answer["links"] == {f".local/share/opencode/{LOGIN_FILE_NAME}": f"{moved}/opencode/{LOGIN_FILE_NAME}"}


def test_a_harness_that_does_not_answer_has_no_answer_yet(machine):
    """None is the adapter saying it cannot tell: Routemark then says the harness cannot run sandboxed."""
    silent = machine / "bin" / "opencode"
    silent.write_text("#!/bin/sh\nexit 3\n")
    silent.chmod(0o755)
    assert opencode.inside_a_sandbox(str(silent)) is None


def test_the_answer_is_paths_and_never_what_a_file_holds(machine):
    """SETUP-2: the login file is never opened. A value sitting in it cannot reach the answer."""
    install(machine)
    secret = "sk-synthetic-placeholder-0000"
    login = machine / ".local" / "share" / "opencode" / LOGIN_FILE_NAME
    login.parent.mkdir(parents=True)
    login.write_text(json.dumps({"fakeprovider": {"type": "api", "key": secret}}))
    assert secret not in json.dumps(opencode.inside_a_sandbox(str(machine / "bin" / "opencode")))


# --- a probe that FAILED is not a harness that has nothing (DISC-1, DISC-2) --
#
# Found on 2026-09-22 by the first real Codex session (W6). Inside Codex's own
# sandbox, OpenCode cannot open its log file for writing, so `auth list` and
# `models` fail outright -- and Routemark reported "0 models, logins: none
# reported", which is what a harness with no logins at all looks like. A
# Controller reading that sends the user to install a harness they already
# have. Absent is not zero here either.


def _looking(monkeypatch, answers):
    """`look()` with each of its questions answered, or refused with None."""
    monkeypatch.setattr(opencode.shutil, "which", lambda name: "/usr/local/bin/opencode")
    monkeypatch.setattr(
        opencode, "ask",
        lambda argv, **kw: answers.get(" ".join(argv[1:]), None))
    return opencode.look()


def test_a_harness_whose_questions_failed_says_so_rather_than_reporting_nothing(monkeypatch):
    found = _looking(monkeypatch, {"--version": "1.18.30\n"})
    assert found["version"] == "1.18.30"
    assert found.get("problem"), "a failed probe was reported as a harness with nothing on it"
    assert "models" in found["problem"] and "auth list" in found["problem"]
    assert "could not" in found["problem"].lower()


# The sweep, item 4 (the Codex walk, 2026-10-01): the line said "the models and logins above are
# what was readable" when nothing had been printed above. It now says what was read, what was not,
# and the one thing the user can do, with no cause named.


def test_a_harness_whose_model_list_alone_failed_says_its_logins_were_read(monkeypatch):
    found = _looking(monkeypatch, {"--version": "1.18.30\n", "auth list": "\n"})
    said = found["problem"]
    assert "above are what was readable" not in said, said
    assert "read opencode's version and its logins" in said, said
    assert "could not read its list of models (`opencode models`)" in said, said
    assert "none reported" not in said, said
    assert "run `routemark discover` yourself, in your own terminal" in said, said


def test_a_harness_whose_logins_failed_says_none_reported_means_not_read(monkeypatch):
    found = _looking(monkeypatch, {"--version": "1.18.30\n"})
    said = found["problem"]
    assert "above are what was readable" not in said, said
    assert "could not read its logins (`opencode auth list`) or its list of models" in said, said
    assert '"logins: none reported" above means they could not be read, not that there are none' in said, said
    assert "run `routemark discover` yourself, in your own terminal" in said, said
    assert "may be what stopped the read" in said, said


def test_a_harness_that_answers_everything_has_nothing_to_report(monkeypatch):
    found = _looking(monkeypatch, {"--version": "1.18.30\n", "models": "a/one a/two\n",
                                   "auth list": "a  API key  stored\n"})  # 2.0's table (ROU-181)
    assert found["models"] == ["a/one", "a/two"]
    assert "problem" not in found, found


def test_a_harness_with_genuinely_no_logins_is_not_called_a_failure(monkeypatch):
    """An empty answer is an answer. Only a question that went unanswered is a problem."""
    found = _looking(monkeypatch, {"--version": "1.18.30\n", "models": "a/one\n", "auth list": "\n"})
    assert found["logins"] == []
    assert "problem" not in found, found


# --- OBS-4: the delegate ASKED something, read off the harness's own events ---
#
# "Stopped to ask" is a fact with a time on the run, never a status, and it is
# read off OpenCode's OWN structured events, never off what the model wrote:
# prose is never the signal. Two shapes, and where each is known from:
#
# - a tool call that asked the user's permission and was refused. `opencode run`
#   without `--auto` auto-rejects a permission request (run.ts, the
#   `permission.asked` branch), and the tool call's own `tool_use` event then
#   carries `state.status` "error" and OpenCode's fixed wording for that refusal,
#   `PermissionRejectedError`'s "The user rejected permission to use this
#   specific tool call." SEEN ON REAL RUNS: docs/real-runs-2026-09-21.md path 9,
#   and docs/real-runs-sandbox-2026-09-21.md section 5;
# - a call of OpenCode's own `question` tool, whose input is
#   `{"questions": [{"question", "header", "options"}]}` (the tool's source and
#   its QuestionV1 schema). FROM SOURCE ONLY, and the source also says 1.18's
#   `run` never offers that tool to the model: run.ts gives the session a
#   `question: deny` rule for pattern "*", and `Permission.disabled` then takes
#   the tool out of the model's list altogether. It is read so that the day a
#   harness does offer it, the question is not lost.

_REJECTED = "The user rejected permission to use this specific tool call."


def _tool_use(tool: str, status: str, tool_input, *, error: str | None = None,
              timestamp=1234567890000) -> str:
    state = {"status": status, "input": tool_input}
    if error is not None:
        state["error"] = error
    return json.dumps({"type": "tool_use", "timestamp": timestamp, "sessionID": SESSION,
                       "part": {"type": "tool", "tool": tool, "callID": "call_1", "state": state,
                                "id": "prt_t", "sessionID": SESSION, "messageID": "msg_1"}})


def test_read_records_a_permission_the_delegate_asked_for_and_was_refused():
    output = "\n".join([
        _event("step_start", part={"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1",
                                   "type": "step-start"}),
        _tool_use("bash", "error", {"command": "git push origin main"}, error=_REJECTED),
        _event("text", part=_text_part("I could not push")),
        _event("step_finish", part=_step_finish_part()),
    ])
    found = opencode.read(output)
    assert found.get("asked") == [{"at": "2009-02-13T23:31:30+00:00", "tool": "bash",
                                   "question": '{"command": "git push origin main"}'}], found
    # Asking is not failing, and it is not a second answer to "did it work".
    assert found["message"] == "I could not push" and found["session"] == SESSION


def test_read_records_each_question_put_through_opencodes_own_question_tool():
    asked = {"questions": [
        {"question": "Which database should the cache use?", "header": "Cache",
         "options": [{"label": "Redis", "description": "in memory"}]},
        {"question": "Keep the old endpoint?", "header": "Compat", "options": []},
    ]}
    output = "\n".join([
        _tool_use("question", "error", asked, error="The user dismissed this question",
                  timestamp=1234567891000),
        _event("step_finish", part=_step_finish_part()),
    ])
    found = opencode.read(output)
    assert found.get("asked") == [
        {"at": "2009-02-13T23:31:31+00:00", "tool": "question",
         "question": "Which database should the cache use?"},
        {"at": "2009-02-13T23:31:31+00:00", "tool": "question", "question": "Keep the old endpoint?"},
    ], found


def test_read_never_takes_the_models_own_words_or_another_failure_for_a_question():
    """Prose is never the signal, and not every refused tool call was a question."""
    output = "\n".join([
        _event("text", part=_text_part("Should I use Postgres or SQLite? Please tell me.")),
        # A tool that simply failed.
        _tool_use("bash", "error", {"command": "pytest"}, error="Command exited with code 1"),
        # A rule the user wrote refused it: nobody was asked.
        _tool_use("write", "error", {"filePath": "/etc/hosts"},
                  error="The user has specified a rule which prevents you from using this specific "
                        "tool call. Here are some of the relevant rules []"),
        # The same fixed words on a call that COMPLETED are its output, not a refusal.
        _tool_use("bash", "completed", {"command": f"echo '{_REJECTED}'"}),
        # OpenCode's plain line for a person is not one of its events either.
        "\x1b[93m\x1b[1m! \x1b[0mpermission requested: read (secrets.env); auto-rejecting",
        _event("step_finish", part=_step_finish_part()),
    ])
    found = opencode.read(output)
    assert "asked" not in found, found


def test_read_of_a_run_that_asked_nothing_carries_no_asked_key_at_all():
    """No key, rather than an empty one: every record written before this is unchanged in shape.

    (A finished step now also carries `last_step`, FIX-2's fact about how it ended; what this
    pins is that asking is a key only a run that asked has.)
    """
    output = "\n".join([_event("text", part=_text_part("done")),
                        _event("step_finish", part=_step_finish_part())])
    assert set(opencode.read(output)) == {"message", "usage", "session", "last_step"}


def test_what_a_delegate_asked_is_kept_short_and_a_bad_time_is_no_time():
    """A `write` refused permission carries the WHOLE file in its input; a line is not a file.

    And a reader never raises over what a harness reports: a timestamp that is
    not a number is recorded as no time, not guessed at.
    """
    huge = "x" * 5000
    output = _tool_use("write", "error", {"content": huge, "filePath": "a.txt"}, error=_REJECTED,
                       timestamp="yesterday")
    found = opencode.read(output)
    [asked] = found.get("asked") or [None]
    assert asked is not None, found
    assert asked["at"] is None and asked["tool"] == "write"
    assert len(asked["question"]) < 700, len(asked["question"])
    assert "more characters not kept" in asked["question"], asked["question"]


def test_a_question_tool_call_whose_input_is_not_the_expected_shape_is_still_asked():
    """The fact that it asked survives a shape Routemark does not know; the words it cannot find are None."""
    found = opencode.read(_tool_use("question", "error", {"questions": "which one?"},
                                    error="The user dismissed this question"))
    assert found.get("asked") == [{"at": "2009-02-13T23:31:30+00:00", "tool": "question",
                                   "question": None}], found


# --- the evidence a failed or silent run leaves: facts off OpenCode's own events (FIX-2) ---
#
# Routemark names no cause (FIX-2 as the founder reworded it on 2026-09-24). What it
# states instead is read off the harness's own machine-readable events and nothing
# else: the `error` event's name, status code and words, and how the last step ended.
# The quota of the rounds 2 and 3 night was misnamed because a cause was picked from
# words anywhere in the transcript, tool output included. The shapes below are
# OpenCode's own: `APIError` carries `data.message`, `data.statusCode` and
# `data.isRetryable` (packages/schema/src/v1/session.ts), and a `step-finish` part
# carries `reason` and `tokens` (the same file).


def _step_start() -> str:
    return _event("step_start", part={"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1",
                                      "type": "step-start"})


def _step_finish(reason: str, output_tokens: int) -> str:
    part = _step_finish_part(output_tokens=output_tokens)
    part["reason"] = reason
    return _event("step_finish", part=part)


def _reasoning(text: str) -> str:
    return _event("reasoning", part={"id": "prt_r", "sessionID": SESSION, "messageID": "msg_1",
                                     "type": "reasoning", "text": text,
                                     "time": {"start": 1234567890000, "end": 1234567890100}})


QUOTA = {"name": "APIError", "data": {
    "message": "You've reached your 5-hour usage limit. Your quota will reset when the current 5-hour window ends.",
    "statusCode": 403, "isRetryable": False}}


def test_read_records_the_harnesss_own_error_from_its_error_event():
    """The quota of 2026-09-24, as OpenCode itself reported it: its name, its code and its words."""
    output = "\n".join([_step_start(), _event("text", part=_text_part("working")), _step_finish("tool-calls", 45),
                        _event("error", error=QUOTA)])
    found = opencode.read(output)
    assert found["harness_error"] == {"name": "APIError", "status": 403,
                                      "message": QUOTA["data"]["message"]}


def test_an_error_without_a_status_code_says_none_rather_than_one_guessed():
    output = _event("error", error={"name": "UnknownError", "data": {"message": "Unexpected server error."}})
    assert opencode.read(output)["harness_error"] == {"name": "UnknownError", "status": None,
                                                      "message": "Unexpected server error."}


def test_the_harnesss_error_is_never_read_off_tool_output_or_the_models_words():
    """What the night's reading got wrong: words about logins inside a file the delegate READ."""
    output = "\n".join([
        _step_start(),
        _tool_use("read", "completed", {"filePath": "opencode.py"}),
        json.dumps({"type": "tool_use", "timestamp": 1, "sessionID": SESSION,
                    "part": {"type": "tool", "tool": "read", "callID": "c2",
                             "state": {"status": "completed", "input": {},
                                       "output": "ProviderAuthError: not authenticated, 401 Unauthorized"},
                             "id": "p", "sessionID": SESSION, "messageID": "m"}}),
        _event("text", part=_text_part("It says 401 and quota exceeded and please log in.")),
        _step_finish("stop", 45),
    ])
    assert "harness_error" not in opencode.read(output)


def test_the_harnesss_error_words_are_kept_short():
    long = "x" * 5000
    output = _event("error", error={"name": "APIError", "data": {"message": long, "statusCode": 500}})
    message = opencode.read(output)["harness_error"]["message"]
    assert len(message) < 700 and message.startswith("x" * 100) and "more characters not kept" in message


def test_read_says_how_the_last_step_ended():
    """The 62-second continuation: its last step produced 1,080 output tokens and said nothing and called nothing."""
    output = "\n".join([
        _step_start(), _event("text", part=_text_part("My oldString had a typo. Let me check")),
        _tool_use("read", "completed", {"filePath": "a.py"}), _step_finish("tool-calls", 45),
        _step_start(), _step_finish("stop", 1080),
    ])
    found = opencode.read(output)
    # With them since MEAS-9: what that step was sent fresh and what it re-read, off the same event.
    assert found["last_step"] == {"reason": "stop", "output": 1080, "said": False, "called_a_tool": False,
                                  "thought": False, "input": 123, "cache_read": 0}
    assert found["message"] == "My oldString had a typo. Let me check"  # the words are still the last words said


def test_a_last_step_that_said_something_and_called_a_tool_says_so():
    output = "\n".join([_step_start(), _event("text", part=_text_part("editing")),
                        _tool_use("edit", "completed", {"filePath": "a.py"}), _step_finish("tool-calls", 30)])
    assert opencode.read(output)["last_step"] == {"reason": "tool-calls", "output": 30, "said": True,
                                                  "called_a_tool": True, "thought": False,
                                                  "input": 123, "cache_read": 0}


def test_reasoning_is_never_the_last_words_and_never_changes_what_usage_counts():
    """`--thinking` puts the model's reasoning on the stream. It is not what the delegate said."""
    plain = "\n".join([_step_start(), _event("text", part=_text_part("done")), _step_finish("stop", 45)])
    thinking = "\n".join([_step_start(), _event("text", part=_text_part("done")),
                          _reasoning("I should also rewrite everything"), _step_finish("stop", 45)])
    with_it, without = opencode.read(thinking), opencode.read(plain)
    assert with_it["message"] == "done"
    assert with_it["usage"] == without["usage"]
    assert with_it["last_step"]["said"] is True and with_it["last_step"]["thought"] is True
    assert without["last_step"]["thought"] is False


def test_a_step_that_only_thought_did_not_say_anything():
    output = "\n".join([_step_start(), _reasoning("<|open|>tools<|sep|> call tool=edit ..."),
                        _step_finish("stop", 1080)])
    assert opencode.read(output)["last_step"] == {"reason": "stop", "output": 1080, "said": False,
                                                  "called_a_tool": False, "thought": True,
                                                  "input": 123, "cache_read": 0}
    assert opencode.read(output)["message"] is None


def test_read_counts_lines_that_look_like_events_and_could_not_be_read():
    """A line the redactor broke is skipped; the reader now says how many, and nothing else is counted."""
    output = "\n".join([
        "\x1b[93m! permission requested: read (secrets.env); auto-rejecting\x1b[0m",
        "a plain line on standard error",
        '{"type":"tool_use","part":{"state":{"output":"a \\[REDACTED]"}}}',
        '{"type":"text", "part": {"text": "cut in half',
        _event("text", part=_text_part("done")),
    ])
    found = opencode.read(output)
    assert found["unreadable"] == 2
    assert found["message"] == "done"


def test_a_stream_that_read_whole_has_no_unreadable_count_and_no_new_keys():
    output = _event("text", part=_text_part("done"))
    assert opencode.read(output) == {"message": "done", "usage": None, "session": SESSION}


def test_command_asks_for_the_models_thinking_so_it_reaches_the_kept_log():
    argv, _ = opencode.command("opencode", "a task", "fakeprovider", "fake-model")
    assert "--thinking" in argv
    argv, _ = opencode.command("opencode", "a task", "fakeprovider", "fake-model", session="ses_1")
    assert "--thinking" in argv


# --- the harness's own record of a session: a command printed, never run ----------


def test_read_command_is_opencodes_own_export_narrowed_to_an_outline():
    """F30: exports to a temp file first, then `jq` reads the file -- a piped `export | jq` was
    measured to truncate at a 64 KB boundary on OpenCode 1.18.32, through a shell pipe."""
    command = opencode.read_command("ses_abc123")
    assert command.startswith("f=$(mktemp \"${TMPDIR:-/tmp}/routemark-export.XXXXXX\") && opencode export ses_abc123 > \"$f\" && jq -c ")
    for field in (".info.finish", ".info.error", ".data.statusCode", ".parts[].type", "assistant"):
        assert field in command, field


def test_read_command_on_a_sandboxed_chain_points_only_its_data_at_the_private_home():
    """Only the data directory, where the session store is. Never `HOME` or `XDG_CONFIG_HOME`:
    the Controller runs this outside the sandbox, and OpenCode loads plugins from the config
    directories under `HOME` (Track W review, W-R1). F30: the env prefix sits immediately
    before `opencode`, after the mktemp step (`mktemp` itself is never sandboxed)."""
    home = "/private/tmp/rm x/work/20260924T000000-abcdef.box/home"
    command = opencode.read_command("ses_abc123", home=home)
    assert command.startswith(f"f=$(mktemp \"${{TMPDIR:-/tmp}}/routemark-export.XXXXXX\") && XDG_DATA_HOME='{home}/.local/share' "
                              "opencode export ses_abc123 > \"$f\" && jq -c ")


def test_read_command_quotes_a_session_id_it_was_handed_and_has_none_for_no_session():
    assert "'ses; rm -rf ~'" in opencode.read_command("ses; rm -rf ~")
    assert opencode.read_command("") is None
    assert opencode.read_command(None) is None


def test_read_commands_outline_reads_an_exports_shape_and_prints_no_words():
    """The jq program is run here on an export's SHAPE (packages/schema/src/v1/session.ts), never on a real one."""
    import shlex
    import shutil
    import subprocess

    import pytest

    if shutil.which("jq") is None:
        pytest.skip("jq is not on this machine")
    export = {"info": {"id": "ses_abc"}, "messages": [
        {"info": {"role": "user"}, "parts": [{"type": "text", "text": "the task"}]},
        {"info": {"role": "assistant", "finish": "tool-calls", "tokens": {"output": 45}},
         "parts": [{"type": "step-start"}, {"type": "text", "text": "hi"}, {"type": "tool"}]},
        {"info": {"role": "assistant", "finish": "stop", "tokens": {"output": 1080},
                  "error": {"name": "APIError", "data": {"message": "quota", "statusCode": 403}}},
         "parts": [{"type": "reasoning", "text": "secret thoughts"}]},
    ]}
    # F30: the jq step now reads a file ("$f") instead of stdin, so give it the export on a file
    # of its own rather than through the pipe the old command used.
    import tempfile

    jq_step = opencode.read_command("ses_abc").split(" && ")[-1].split("; s=$?")[0]
    program = shlex.split(jq_step.replace('"$f"', ""))
    assert program[:2] == ["jq", "-c"]
    with tempfile.NamedTemporaryFile("w", suffix=".json") as tmp:
        tmp.write(json.dumps(export))
        tmp.flush()
        done = subprocess.run([*program, tmp.name], capture_output=True, text=True, check=True)
    lines = [json.loads(line) for line in done.stdout.splitlines()]
    assert lines == [
        {"finish": "tool-calls", "output": 45, "error": None, "parts": ["step-start", "text", "tool"]},
        {"finish": "stop", "output": 1080, "error": {"name": "APIError", "status": 403, "message": "quota"},
         "parts": ["reasoning"]},
    ]
    assert "secret thoughts" not in done.stdout and "the task" not in done.stdout


def test_the_export_file_is_removed_once_jq_has_read_it_and_the_temp_name_is_portable():
    """F30, review: the export is a COMPLETE, unredacted session record in the user's temp. The
    printed command removes it after `jq` has read it, whatever `jq` exited, and never leaves one
    behind. And `mktemp -t NAME` is BSD's spelling: GNU mktemp wants a template ending in X's,
    so the one printed form works on both."""
    command = opencode.read_command("ses_abc123")
    assert command.startswith('f=$(mktemp "${TMPDIR:-/tmp}/routemark-export.XXXXXX") && '), command
    assert command.rstrip().endswith('"$f"; s=$?; rm -f "$f"; (exit $s)'), command
    assert command.count("$f") == 3, command  # written, read, removed: never a fourth use


def test_a_failing_export_is_not_masked_by_the_removal_of_the_file(tmp_path):
    """Codex, b7: `export && jq; rm` made a failed export or jq exit 0, because the removal's status
    was the last. The status is kept and given back after the removal, in a subshell, so an
    interactive shell running the printed command is not closed."""
    import os
    import subprocess
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "opencode").write_text("#!/bin/sh\nexit 1\n")
    (fake / "opencode").chmod(0o755)
    command = opencode.read_command("ses_abc123")
    done = subprocess.run(["/bin/sh", "-c", command], capture_output=True, text=True,
                          env={**os.environ, "PATH": f"{fake}:{os.environ['PATH']}", "TMPDIR": str(tmp_path)})
    assert done.returncode != 0, (done.returncode, done.stdout, done.stderr)
    assert not list(tmp_path.glob("routemark-export.*")), "the export file was left behind"
