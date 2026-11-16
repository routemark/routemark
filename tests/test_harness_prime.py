"""SETUP-3, SETUP-4, DISC-4, DISC-5, DELEG-8, FIX-2: Prime (`prime-agent`), the second harness.

The fixtures in the first half are synthetic: they take the SHAPE Prime's own
`--mode json` stream takes. The last section holds lines from the REAL 0.9.1's
kept streams (the first real runs through Routemark, 2026-09-21,
`docs/real-runs-prime-2026-09-21.md`) and the tests that taught the fake what
those runs showed. Nothing here invokes the real harness. What the fake still
assumes without a real run is listed at the top of `tests/fakes/bin/prime-agent`.

The second half drives the whole loop through the command line with Prime as
the harness, against that fake. It is there to find where the rest of
Routemark assumes OpenCode (SETUP-3: "adding a harness means adding a skill and
a thin adapter, with no change to the rest of Routemark").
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
import routemark_driver as routemark

from routemark import diagnose, discover
from routemark.harnesses import prime

REPO = Path(__file__).resolve().parent.parent
FAKE = REPO / "tests" / "fakes" / "bin" / "prime-agent"
SESSION = "01a062dc-c75e-74fb-9442-000000000001"


# --- what it is called ----------------------------------------------------------


def test_the_harness_is_called_prime_and_its_executable_is_prime_agent():
    """`NAME` is Routemark's name for the harness: what `--harness` takes, what a record keeps and
    what leads to its skill, `routemark-prime`. The program on the machine is `prime-agent`, and
    `look()` reports that path as the fact it is."""
    assert prime.NAME == "prime"
    assert prime.EXECUTABLE == "prime-agent"


# --- command --------------------------------------------------------------------


def test_command_runs_the_task_without_interaction_in_machine_readable_format():
    argv, feeding = prime.command("/home/u/.local/bin/prime-agent", "add a test", "fakeprovider", "fake-model")
    assert argv[0] == "/home/u/.local/bin/prime-agent"
    assert argv[argv.index("--mode") + 1] == "json"
    assert argv[argv.index("--provider") + 1] == "fakeprovider"
    assert argv[argv.index("--model") + 1] == "fake-model"
    assert "-p" in argv  # print and exit: never the interactive screen
    assert feeding == "add a test"


def test_the_task_is_handed_over_on_standard_input_and_never_on_the_command_line():
    """Finding N of pilot 2 holds for any harness: `ps` shows a command line to every user of the
    machine, and a `pkill -f` matching a phrase of the contract ends the run from outside."""
    task = 'fix the "quoting" bug\nand add a test\nuv run uvicorn streaks.main:app'
    argv, feeding = prime.command("prime-agent", task, "fakeprovider", "fake-model")
    assert feeding == task
    for word in argv:
        for phrase in ("quoting", "add a test", "uvicorn streaks"):
            assert phrase not in word, f"{phrase!r} is on the command line, in {word!r}"


def test_command_never_carries_a_credential_or_a_decision_that_is_not_routemarks():
    """SETUP-2: Prime has an option that takes a key's value on the command line; it is never used.
    And nothing is switched off in the user's own harness (principle 6), no session is thrown away
    (DELEG-8 needs it), and the user's own background service is never addressed or stopped."""
    for session in (None, SESSION):
        argv, _ = (prime.command("prime-agent", "t", "p", "m", session=session) if session
                   else prime.command("prime-agent", "t", "p", "m"))
        for never in ("--api-key", "--no-session", "--no-context-files", "--no-skills",
                      "--no-extensions", "--autonomous", "--daemon-socket", "shutdown", "--continue", "-c"):
            assert never not in argv, f"{never} is on Prime's command line: {argv}"


def test_command_continues_a_named_session_when_one_is_given():
    """DELEG-8: `--resume <id>` with the id `read()` reported, so the delegate relearns nothing."""
    argv, feeding = prime.command("prime-agent", "fix finding 1", "fakeprovider", "fake-model",
                                  session=SESSION)
    assert argv[argv.index("--resume") + 1] == SESSION
    assert feeding == "fix finding 1"
    assert not [word for word in argv if "fix finding 1" in word]
    assert "--fork" not in argv  # continue the session, do not branch it
    assert "--continue" not in argv  # this session, named, not whichever was last


def test_command_takes_a_session_the_contract_can_be_asked_about():
    assert "session" in inspect.signature(prime.command).parameters


def test_there_is_no_forget_command_because_prime_has_none():
    """Q-12. Prime 0.9.1's `session` command has one subcommand, `export`; sessions are deleted
    from its own picker, by a person. An adapter offers `forget_command` only for a real command."""
    assert not hasattr(prime, "forget_command")


# --- read -----------------------------------------------------------------------


def _usage(input_tokens=123, output_tokens=45, cache_read=600, cache_write=70, cost=0.0021):
    return {"input": input_tokens, "output": output_tokens, "cacheRead": cache_read,
            "cacheWrite": cache_write,
            "totalTokens": input_tokens + output_tokens + cache_read + cache_write,
            "cost": {"input": 0.001, "output": 0.001, "cacheRead": 0.0001, "cacheWrite": 0, "total": cost}}


def _assistant(text="done", stop="stop", error=None, **usage):
    message = {"role": "assistant", "content": [{"type": "text", "text": text}] if text else [],
               "api": "fake", "provider": "fakeprovider", "model": "fake-model",
               "usage": _usage(**usage), "stopReason": stop, "timestamp": 0}
    if error:
        message["errorMessage"] = error
    return message


def _header(session=SESSION):
    return json.dumps({"type": "session", "version": 3, "id": session,
                       "timestamp": "2026-01-01T00:00:00.000Z", "cwd": "/somewhere"})


def _ended(message):
    return json.dumps({"type": "message_end", "message": message})


def test_read_finds_the_final_message_the_session_and_the_token_usage():
    found = prime.read("\n".join([_header(), json.dumps({"type": "agent_start"}), _ended(_assistant("done"))]))
    assert found["message"] == "done"
    assert found["session"] == SESSION
    assert found["usage"]["input"] == 123 and found["usage"]["output"] == 45


def test_usage_is_in_the_words_the_rest_of_routemark_already_reads():
    """The contract names `input` and `output`. The rest -- a nested `cache`, a `total` that is
    left out of what is said because it already includes the cache, a `cost` that is one number,
    and `steps` -- is what `measure` and `progress` read today. Prime's own names for them are
    `cacheRead`, `cacheWrite`, `totalTokens` and a `cost` object; the adapter is where that is
    translated, and nowhere else learns Prime's spelling."""
    usage = prime.read("\n".join([_header(), _ended(_assistant())]))["usage"]
    assert usage == {"input": 123, "output": 45, "cache": {"read": 600, "write": 70},
                     "total": 838, "cost": 0.0021, "steps": 1}


def test_read_adds_up_every_assistant_message_because_a_run_is_several():
    """Usage arrives per assistant message. The last one alone is one step's usage, not the run's
    (the defect a real OpenCode run found on 2026-09-19; the same shape here)."""
    output = "\n".join([_header(),
                        _ended(_assistant("working", stop="toolUse", input_tokens=10, output_tokens=1)),
                        _ended(_assistant("done", input_tokens=200, output_tokens=99))])
    usage = prime.read(output)["usage"]
    assert (usage["input"], usage["output"], usage["steps"]) == (210, 100, 2)
    assert usage["cache"] == {"read": 1200, "write": 140}
    assert round(usage["cost"], 6) == 0.0042


def test_read_counts_a_message_once_though_the_stream_repeats_it():
    """The same assistant message is inside `message_end`, `turn_end` and `agent_end`, and partial
    ones are inside every `message_update`. Only `message_end` is a finished message."""
    message = _assistant("done")
    output = "\n".join([
        _header(),
        json.dumps({"type": "message_update", "message": _assistant("do"),
                    "assistantMessageEvent": {"type": "text_delta", "delta": "do"}}),
        _ended(message),
        json.dumps({"type": "turn_end", "message": message, "toolResults": []}),
        json.dumps({"type": "agent_end", "messages": [message]}),
    ])
    found = prime.read(output)
    assert found["usage"]["steps"] == 1 and found["usage"]["input"] == 123
    assert found["message"] == "done"


def test_read_does_not_take_the_users_own_message_for_the_delegates():
    """Prime echoes the task back as a `message_end` of its own, with the role `user`."""
    output = "\n".join([_header(), _ended({"role": "user", "content": [{"type": "text", "text": "the task"}]})])
    assert prime.read(output) == {"message": None, "usage": None, "session": None}


def test_read_reports_no_usage_when_the_harness_never_said():
    message = _assistant("done")
    del message["usage"]
    found = prime.read("\n".join([_header(), _ended(message)]))
    assert found["message"] == "done" and found["usage"] is None


def test_read_ignores_lines_that_are_not_json():
    output = "\n".join(["\x1b[33mWarning: something for a person\x1b[0m", _header(), "not json {{{",
                        _ended(_assistant("done"))])
    assert prime.read(output)["message"] == "done"


def test_read_of_empty_output_says_nothing_rather_than_guessing():
    assert prime.read("") == {"message": None, "usage": None, "session": None}


def test_a_usage_that_is_not_the_documented_shape_never_raises():
    message = _assistant("done")
    message["usage"] = {"input": "many", "output": 7, "cost": "free", "cacheRead": None}
    usage = prime.read("\n".join([_header(), _ended(message)]))["usage"]
    assert usage == {"output": 7, "steps": 1}


# --- a session header is not evidence that anything ran -------------------------
#
# The lesson a real OpenCode run taught (an error event carries a session id, and
# taking it made a run that did nothing look like one that did) has the same
# shape here: Prime's session header is the FIRST line of the stream, before
# anything is asked of a provider.


def test_read_takes_no_session_from_a_run_whose_only_answer_was_an_error():
    output = "\n".join([_header(),
                        _ended(_assistant("", stop="error", error="401 Incorrect API key provided",
                                          input_tokens=0, output_tokens=0, cache_read=0, cache_write=0,
                                          cost=0))])
    found = prime.read(output)
    assert found["message"] == "401 Incorrect API key provided"
    assert found["session"] is None
    assert diagnose.did_work(found) is False


def test_read_keeps_the_session_of_a_run_that_worked_before_it_failed():
    output = "\n".join([_header(),
                        _ended(_assistant("half done", stop="toolUse")),
                        _ended(_assistant("", stop="error", error="429 rate limit exceeded",
                                          input_tokens=0, output_tokens=0, cache_read=0, cache_write=0,
                                          cost=0))])
    found = prime.read(output)
    assert found["session"] == SESSION
    assert found["message"] == "429 rate limit exceeded"
    assert found["usage"]["input"] == 123
    assert diagnose.did_work(found) is True


# --- the evidence a failed or silent run leaves (FIX-2), off Prime's own messages ---
#
# Prime has no error event: a failed model call is an assistant `message_end` whose
# `stopReason` is "error" and whose `errorMessage` holds the provider's words (the real
# runs of 2026-09-21, above). That field is Prime's structured report, and the only
# place its error is read from.


def test_read_records_primes_own_error_from_the_failed_messages_error_field():
    output = "\n".join([_header(), _ended(_assistant("half done", stop="toolUse")),
                        _ended(_assistant("", stop="error", error="429 rate limit exceeded",
                                          input_tokens=0, output_tokens=0, cache_read=0, cache_write=0,
                                          cost=0))])
    assert prime.read(output)["harness_error"] == {"name": None, "status": None,
                                                   "message": "429 rate limit exceeded"}


def test_primes_error_is_never_read_off_the_models_words_or_a_tool_result():
    said = _assistant("It says: 401 No API key found for fakeprovider, please /login")
    tool = {"role": "toolResult", "content": [{"type": "text", "text": "ProviderAuthError 403"}],
            "stopReason": "error", "errorMessage": "not this"}
    output = "\n".join([_header(), _ended(tool), _ended(said)])
    assert "harness_error" not in prime.read(output)


def test_read_says_how_primes_last_call_ended():
    thinking_only = _assistant("", stop="stop", output_tokens=1080)
    thinking_only["content"] = [{"type": "thinking", "thinking": "<|open|>tools ..."}]
    output = "\n".join([_header(), _ended(_assistant("editing", stop="toolUse")), _ended(thinking_only)])
    # With them since MEAS-9: what that call was sent fresh and what it re-read (`input`, `cacheRead`).
    assert prime.read(output)["last_step"] == {"reason": "stop", "output": 1080, "said": False,
                                               "called_a_tool": False, "thought": True,
                                               "input": 123, "cache_read": 600}
    output = prime.read(REAL_THREE_STEPS)
    assert output["last_step"] == {"reason": "stop", "output": 228, "said": True, "called_a_tool": False,
                                   "thought": False, "input": 372, "cache_read": 39445}


def test_a_call_that_called_a_tool_says_so():
    message = _assistant("looking", stop="toolUse", output_tokens=100)
    message["content"].append({"type": "toolCall", "id": "c", "name": "ipython", "arguments": {}})
    assert prime.read("\n".join([_header(), _ended(message)]))["last_step"] == {
        "reason": "toolUse", "output": 100, "said": True, "called_a_tool": True, "thought": False,
        "input": 123, "cache_read": 600}


def test_read_counts_primes_lines_that_look_like_events_and_could_not_be_read():
    output = "\n".join([_header(), '{"type":"message_end","message":{"role":"assist', "a person's line",
                        _ended(_assistant("done"))])
    found = prime.read(output)
    assert found["unreadable"] == 1 and found["message"] == "done"


def test_primes_read_command_finds_the_session_file_and_reads_an_outline_only():
    command = prime.read_command(SESSION)
    assert command.startswith(f"jq -c ")
    assert f"grep -lF '\"id\":\"{SESSION}\"' ~/.prime/agent/sessions/*.jsonl" in command
    for field in (".message.stopReason", ".message.errorMessage", ".type", "assistant"):
        assert field in command, field
    assert "prime-agent" not in command, "a prime-agent subcommand can start its background service"
    assert prime.read_command(None) is None and prime.read_command("") is None


def test_primes_read_commands_outline_reads_a_session_files_shape(tmp_path):
    """Run on the SHAPE of a session file (docs/session-format.md in Prime's source), never a real one."""
    import os
    import subprocess

    if shutil.which("jq") is None:
        pytest.skip("jq is not on this machine")
    sessions = tmp_path / ".prime" / "agent" / "sessions"
    sessions.mkdir(parents=True)
    other = sessions / "other.jsonl"
    other.write_text(json.dumps({"type": "session", "version": 3, "id": "someone-else"}, separators=(",", ":")) + "\n")
    mine = sessions / "mine.jsonl"
    lines = [{"type": "session", "version": 3, "id": SESSION, "cwd": "/x"},
             {"type": "message", "id": "a", "message": {"role": "user", "content": "the task"}},
             {"type": "message", "id": "b", "message": {
                 "role": "assistant", "stopReason": "error", "errorMessage": "429 slow down",
                 "usage": {"output": 0}, "content": [{"type": "thinking", "thinking": "secret"}]}}]
    mine.write_text("".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines))
    done = subprocess.run(["/bin/sh", "-c", prime.read_command(SESSION)], capture_output=True, text=True,
                          env={**os.environ, "HOME": str(tmp_path)}, check=True)
    assert [json.loads(line) for line in done.stdout.splitlines()] == [
        {"stop": "error", "error": "429 slow down", "output": 0, "parts": ["thinking"]}]
    assert "secret" not in done.stdout and "the task" not in done.stdout


# --- look: DISC-1, DISC-4, DISC-5 ----------------------------------------------


def _pretend_machine():
    """The pretend machine the charter tests use, loaded by path as `tests/test_skills.py` does:
    it is a conftest, and importing it by name would collide with pytest's own loading of it."""
    spec = importlib.util.spec_from_file_location("the_pretend_machine",
                                                  REPO / "tests" / "charter" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Machine


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A pretend machine, the same one the locked tests use, with this process pointed at it."""
    pretend = _pretend_machine()(tmp_path)
    for name, value in pretend.env().items():
        monkeypatch.setenv(name, value)
    return pretend


def install(machine, **settings):
    shutil.copy2(FAKE, machine.bin / "prime-agent")
    (machine.bin / "fake-prime.conf").write_text(
        "".join(f"{name}={value}\n" for name, value in settings.items()))


def test_a_machine_without_prime_has_none(machine):
    assert prime.look() is None


def test_prime_on_the_path_is_found_and_asked_about_itself(machine):
    """The real 0.9.1 answers `--version` on STANDARD ERROR when nobody is at a terminal (run for
    real, 2026-09-21), which is how Routemark always asks. The fake does the same, so an adapter
    that read only standard output would report a working Prime as broken."""
    install(machine, version="0.9.1-nightly")
    found = prime.look()
    assert found["name"] == "prime"
    assert found["executable"] == str(machine.bin / "prime-agent")
    assert found["version"] == "0.9.1-nightly"  # DISC-4: recorded as said, never parsed
    assert found["models"] == ["fakeprovider/fake-model", "fakeprovider/fake-model-two"]
    assert "problem" not in found


def test_logins_are_the_providers_prime_itself_says_it_has_models_for(machine):
    """DISC-5. Prime has no `auth list`, but `model list` names its logins all the same.

    Read in the real 0.9.3 source on 2026-09-21 and unchanged in 0.9.1: `model list` prints
    `refreshAvailableModels()`, which ends in `getAvailable()`, which keeps only models whose
    `hasConfiguredAuth` is true -- `authStorage.hasAuth(provider)` or a key or command the
    provider's own entry in `models.json` carries. So a provider in that table HAS a credential
    on this machine, and the table names it. Names and kinds only, never a value, and no file of
    Prime's is opened: the adapter already reads this table for `models` and takes the names from
    the same words.

    Earlier this list was empty, and `routemark discover` said `logins: none reported` for a
    Prime that was logged in to sixteen providers. The founder's rule that Routemark's code
    concludes NOTHING from a harness's list of models is untouched: this is the same list, still
    stated as a fact that gates nothing, and a name is still settled with `routemark try`.
    """
    install(machine, models="one/a two/b one/c")
    assert prime.look()["logins"] == ["one", "two"], "each provider once, in the order the table gave"


def test_a_prime_with_no_login_names_no_logins(machine):
    """The other side of the same fact: Prime with no credential anywhere prints a sentence in
    place of the table, so there is no provider column and nothing is claimed."""
    install(machine, models="none")
    assert prime.look()["logins"] == []


def test_a_prime_with_no_login_lists_no_models_and_is_not_called_broken(machine):
    install(machine, models="none")
    found = prime.look()
    assert found["models"] == [] and "problem" not in found


def test_a_prime_that_does_not_answer_is_still_reported(machine):
    broken = machine.bin / "prime-agent"
    broken.write_text("#!/bin/sh\nexit 3\n")
    broken.chmod(0o755)
    found = prime.look()
    assert found["version"] is None and found["problem"]


def test_the_adapter_asks_the_harness_and_opens_no_file():
    """DISC-5, SETUP-2: the adapter has no way to read a file at all, and names no login file.

    `os` is there for one thing since the sandbox step (2026-10-18): following the links to Prime's
    program, which reads where a link points (`readlink`) and the path's own shape (`os.path`), and
    opens nothing."""
    tree = ast.parse(inspect.getsource(prime))
    names = {getattr(n, "id", None) or getattr(n, "attr", None) for n in ast.walk(tree)}
    assert not names & {"open", "read_text", "read_bytes", "Path", "fdopen", "io", "pathlib"}, names
    used_of_os = {node.attr for node in ast.walk(tree)
                  if isinstance(node, ast.Attribute) and getattr(node.value, "id", None) == "os"}
    assert used_of_os <= {"readlink", "path", "sep"}, used_of_os
    used_of_os_path = {node.attr for node in ast.walk(tree)
                       if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute)
                       and node.value.attr == "path" and getattr(node.value.value, "id", None) == "os"}
    assert used_of_os_path <= {"normpath", "join", "dirname", "realpath"}, used_of_os_path
    assert "auth.json" not in inspect.getsource(prime)


def test_discovery_finds_both_harnesses_side_by_side(machine):
    machine.install_fake_harness()
    install(machine)
    assert [found["name"] for found in discover.harnesses()] == ["opencode", "prime"]


# --- the whole loop, through the command line, with Prime as the harness --------


@pytest.fixture
def project(machine):
    install(machine)
    repo = machine.new_repo()
    done = routemark.add_project(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    return repo


def _delegate(machine, repo, **more):
    return routemark.delegate(machine, repo, harness="prime", task="Write a greeting.", **more)


def test_discover_says_prime_is_there(machine):
    install(machine)
    code, found = routemark.discover(machine)
    assert code == 0
    assert [(one["name"], one["version"]) for one in found] == [("prime", "9.9.9-fake")]


def test_delegate_judge_verdict_merge_with_prime(machine, project):
    done, account = _delegate(machine, project)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (account["harness"], account["version"]) == ("prime", "9.9.9-fake")
    assert account["message"] == "done"
    assert account["session"].startswith("01fake00-")
    assert account["usage"]["steps"] == 2 and account["usage"]["input"] == 246
    assert not (project / "delegate-output.txt").exists(), "the delegate wrote to the real repository"

    # The task reached Prime whole, on standard input, in its private copy.
    log = (machine.bin / "prime-harness.log").read_text()
    assert "Write a greeting." in log and "Write a greeting." not in log.split("args=")[1].split("\n")[0]
    assert f"cwd={account['copy']}" in log

    judged, judgement = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert "delegate-output.txt" in judgement["changed"]
    said, review = routemark.verdict(machine, account["run"], "pass", reviewer="the Controller",
                                     tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged = routemark.merge(machine, account["run"])
    assert merged[0].returncode == 0, merged[0].stdout + merged[0].stderr
    assert (project / "delegate-output.txt").read_text() == "written by the fake delegate\n"


def test_a_failed_review_continues_the_same_prime_session_in_the_same_copy(machine, project):
    """DELEG-7, DELEG-8, through `--resume`."""
    _, first = _delegate(machine, project)
    _, judgement = routemark.judge(machine, first["run"])
    routemark.verdict(machine, first["run"], "fail", reviewer="the Controller", tree=judgement["tree"],
                      findings=["say hello, not a greeting"])
    done, second = _delegate(machine, project, after=first["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert second["resumed"] is True
    assert second["session"] == first["session"]
    assert second["copy"] == first["copy"]
    assert f"--resume {first['session']}" in (machine.bin / "prime-harness.log").read_text()


def test_the_sessions_routemark_started_show_no_delete_command_for_prime(machine, project):
    """Q-12, MERGE-3: with no `forget_command`, there is simply nothing to show for it."""
    _, account = _delegate(machine, project)
    done, rows = routemark.sessions(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    (row,) = [row for row in rows if row["session"] == account["session"]]
    assert row["harness"] == "prime" and row["forget"] is None


def test_a_prime_with_no_login_is_said_as_its_facts_and_the_run_did_no_work(machine, project):
    install(machine, fail="not-logged-in")
    done, account = _delegate(machine, project)
    assert done.returncode == 1
    assert account["exit_code"] == 1 and "diagnosis" not in account  # FIX-2: no cause is named
    assert account["said_on_stderr"], "what Prime said about why is not kept"
    assert account["session"] is None and account["usage"] is None


def test_try_asks_prime_for_one_word(machine):
    install(machine, final="OK")
    done, account = routemark.try_a_model(machine, harness="prime")
    assert done.returncode == 0, done.stdout + done.stderr
    assert account["words"] == "OK" and account["harness"] == "prime"


def test_a_provider_failure_that_exits_0_is_still_a_failure(machine, project):
    """SEEN ON A REAL RUN, 2026-09-21 (docs/real-runs-prime-2026-09-21.md, item 3): in `--mode
    json` a provider failure ends with exit code 0, after Prime's own three retries, 16.6 seconds
    later. `delegate.run` sorted a failure only when the exit code was not 0 -- true of OpenCode,
    learned from it -- so the real run was called finished, got no diagnosis, was offered neither
    judge nor abandon, and was remembered under `used/` as real work (`discover` then said
    'used before: prime ollama-cloud/no-such-model-xyz'). The founder closed it on 2026-09-21, and
    FIX-2's wording of 2026-09-24 keeps it without reading any words: a run that did no work
    failed, whatever the exit code was (`diagnose.failed`)."""
    install(machine, fail="provider")
    done, account = _delegate(machine, project)
    assert account["exit_code"] == 0 and account["session"] is None and account["usage"] is None
    assert diagnose.failed(account), "a run whose only answer was the provider's refusal was called finished"
    assert account["harness_error"]["message"], "Prime's own errorMessage is not stated"
    assert done.returncode == 1, done.stdout + done.stderr
    assert discover.last_used("prime") is None, "a model that never answered was remembered as used"


# --- the shipped skill and its harness report (SETUP-3, SETUP-5, SETUP-2) -------
#
# That the skill passes `routemark skills check` is already tested for every
# shipped skill at once (tests/test_skills.py). These are about what Prime's
# says.


def _shipped(name: str) -> str:
    from routemark import skills

    return (skills.packaged_dir() / "routemark-prime" / name).read_text()


def test_the_skill_covers_everything_setup_3_lists():
    text = _shipped("SKILL.md")
    for heading in ("## Install", "## Configure a provider", "## Launch without interaction",
                    "## Read progress, result and usage", "## Continue a session", "## Diagnose",
                    "## Repair or reinstall"):
        assert heading in text, f"the Prime skill has no section {heading!r} (SETUP-3)"
    assert "[REPORT.md](REPORT.md)" in text


def test_the_report_states_the_two_setup_5_facts_from_the_real_runs():
    """SETUP-5 wants them from a real run and not from reading source. The real runs of 2026-09-21
    measured both (docs/real-runs-prime-2026-09-21.md, items 5a and 5b), so the report states them
    as measured, dated, with the version, and no longer says they wait."""
    report = " ".join(_shipped("REPORT.md").split())
    assert "NOT YET MEASURED" not in report
    assert "Prime believes its REAL directory, not `PWD`" in report
    assert "A Prime session does NOT survive its directory being moved" in report
    assert "Session found in different project" in report and "exit 13" in report
    assert "2026-09-21" in report and "0.9.1" in report


def test_the_skill_says_before_anything_else_what_the_real_runs_checked():
    text = " ".join(_shipped("SKILL.md").split())
    assert "nothing in this skill or its report has yet been checked by a real run" not in text
    # The night-2 rewrite (ROU-174, 2026-10-18): the skill still says it first; the dates went to its report.
    assert "and checked by real runs through Routemark (which runs, on which versions:" in text
    assert "checked by real runs through Routemark on 2026-09-21" in " ".join(_shipped("REPORT.md").split())


def test_the_skill_never_spells_the_option_that_takes_a_keys_value():
    """SETUP-2. Prime has one. A skill that spelt it, even to forbid it, would be handing it over."""
    for name in ("SKILL.md", "REPORT.md"):
        assert "--api-key" not in _shipped(name), name
    assert "/login" in _shipped("SKILL.md")


def test_the_skill_forbids_stopping_the_users_own_background_service():
    text = " ".join(_shipped("SKILL.md").split())
    assert "**Never run `prime-agent shutdown`**" in text


def test_the_skill_shows_the_task_piped_on_standard_input_and_the_line_the_adapter_builds():
    text = _shipped("SKILL.md")
    argv, _ = prime.command("<executable>", "the task", "<provider>", "<model>")
    assert " ".join(argv) in text, "the skill's launch line is not the one the adapter builds"
    assert "standard input" in text
    resumed, _ = prime.command("<executable>", "the task", "<provider>", "<model>", session="<session id>")
    assert "--resume <session id>" in " ".join(resumed) and "`--resume <session id>`" in text


def test_the_skill_says_what_to_do_about_a_failure_that_exits_0():
    """Seen for real (item 3), and CLOSED in the product since: a run that did no work and whose
    own words name a failure is a failure whatever the exit code (the founder, 2026-09-21). The
    skill must not still tell the Controller to do what Routemark now does for it, and must not
    still say the model is remembered as having worked. What is left is the reading."""
    text = " ".join(_shipped("SKILL.md").split())
    assert "appears to end with exit code 0" not in text
    assert "ends with exit code 0" in text
    assert "retries" in text, "the skill does not say Prime retries three times on its own"
    assert "Routemark holds this itself now" in text, \
        "the skill does not say Routemark sorts such a run itself"
    assert "are remembered as having worked" not in text, \
        "the skill still says the model is remembered as having worked, which Routemark now prevents"
    assert "NOT remembered as having worked" in text, "the skill does not say what happens instead"
    assert "read the kept log" in text, "the skill no longer tells the Controller to read the log"


# --- what is read back afterwards, through the same adapter ---------------------


def test_progress_and_the_report_read_a_prime_run_in_routemarks_own_words(machine, project):
    """`progress` reads the kept log through the adapter named on the record, and the report says
    the delegate's tokens as input and output with the cache beside them and Prime's own total
    left out, exactly as it does for OpenCode. Neither learnt anything about Prime."""
    from routemark import measure

    _, account = _delegate(machine, project)
    done, told = routemark.progress(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert (told["harness"], told["message"], told["steps"]) == ("prime", "done", 2)
    assert told["usage"] == account["usage"]

    said = measure.delegate_said(account["usage"])
    assert said.startswith("336 tokens (input and output)")  # 2 x (123 + 45)
    assert "1200 cache read" in said and "140 cache write" in said
    assert "1676" not in said, "Prime's own total, which includes the cache, was said beside the counters"

    reported, report = routemark.report(machine)
    assert reported.returncode == 0, reported.stdout + reported.stderr


def test_the_task_prime_echoes_back_is_kept_redacted_like_everything_else(machine, project):
    """Prime repeats the task on its own stream, inside the user's message. A contract is text a
    person wrote, and a key pasted into one reaches the kept log by that route too (SAFE-4)."""
    key = "AKIA" + ("QWERTY" * 3)[:16]  # synthetic, built here so no secret-shaped literal sits in the file
    done, account = routemark.delegate(machine, project, harness="prime",
                                       task=f"Write a greeting. The deploy key is {key}.")
    assert done.returncode == 0, done.stdout + done.stderr
    kept = (machine.state / "runs" / account["run"] / "output.log").read_text()
    assert "Write a greeting." in kept, "the fake did not echo the task, so this shows nothing"
    assert key not in kept and key not in json.dumps(account)


# --- what the REAL prime-agent 0.9.1 said, 2026-09-21 ------------------------------
#
# Every line below is from a kept stream of the first real runs of Prime through
# Routemark (`docs/real-runs-prime-2026-09-21.md`; the runs' own files are the
# record), with the scratch paths shortened and nothing else changed. They are
# the shape the adapter reads, from the real harness and not from its source.
# The tests on the fake that follow them each failed against the fake before it
# was taught the behaviour.

# Item 3: a model the provider does not have, under `--mode json`. Prime asked the
# provider, was told 404, retried three times on its own (2 s, 4 s, 8 s), and
# EXITED 0 after 16.6 seconds. Four errored assistant messages, every counter 0,
# and the session header first. The first two attempts are kept here.
REAL_PROVIDER_FAILURE = """\
{"type":"session","version":3,"id":"01a0c67e-3132-77cc-af24-2dc385652934","timestamp":"2026-09-22T00:22:34.034Z","cwd":"/tmp/copy-20260922T002232-e0c636","rlmDepth":0,"git":{"commit":"c8967cde16a1947f00ca30cfd2db7fd60e8dfe31","branch":"main"}}
{"type":"agent_start"}
{"type":"turn_start"}
{"type":"message_end","message":{"role":"user","content":[{"type":"text","text":"Add a function multiply(a, b) to calc.py that returns a * b."}],"timestamp":1790036554217}}
{"type":"message_end","message":{"role":"assistant","content":[],"api":"openai-completions","provider":"ollama-cloud","model":"no-such-model-xyz","usage":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"totalTokens":0,"cost":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"total":0}},"stopReason":"error","timestamp":1790036554310,"errorMessage":"404 model \\"no-such-model-xyz\\" not found"}}
{"type":"turn_end","message":{"role":"assistant","content":[],"api":"openai-completions","provider":"ollama-cloud","model":"no-such-model-xyz","usage":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"totalTokens":0,"cost":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"total":0}},"stopReason":"error","timestamp":1790036554310,"errorMessage":"404 model \\"no-such-model-xyz\\" not found"},"toolResults":[]}
{"type":"auto_retry_start","attempt":1,"maxAttempts":3,"delayMs":2000,"errorMessage":"404 model \\"no-such-model-xyz\\" not found"}
{"type":"agent_start"}
{"type":"turn_start"}
{"type":"message_end","message":{"role":"assistant","content":[],"api":"openai-completions","provider":"ollama-cloud","model":"no-such-model-xyz","usage":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"totalTokens":0,"cost":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"total":0}},"stopReason":"error","timestamp":1790036556734,"errorMessage":"404 model \\"no-such-model-xyz\\" not found"}}
{"type":"auto_retry_end","success":false,"attempt":3,"finalError":"404 model \\"no-such-model-xyz\\" not found"}
"""

# Item 4: a one-function edit, three model calls. Prime's tool is `ipython`, its
# events are `tool_execution_start` and `tool_execution_end`, and the SAME
# result comes back a third time as a `message_end` whose role is `toolResult`.
# `totalTokens` is input + output + cacheRead on every call (39210 + 100 + 0;
# 372 + 228 + 39445). Thinking parts and the `message_update` repeats are cut.
REAL_THREE_STEPS = """\
{"type":"session","version":3,"id":"01a0c67f-8c22-7244-9444-fd04900e9fb1","timestamp":"2026-09-22T00:24:02.850Z","cwd":"/tmp/copy-20260922T002401-872eb7","rlmDepth":0,"git":{"commit":"c8967cde16a1947f00ca30cfd2db7fd60e8dfe31","branch":"main"}}
{"type":"agent_start"}
{"type":"message_end","message":{"role":"user","content":[{"type":"text","text":"Add a function multiply(a, b) to calc.py that returns a * b."}],"timestamp":1790036642000}}
{"type":"message_end","message":{"role":"assistant","content":[{"type":"toolCall","id":"call_kcd0rsab","name":"ipython","arguments":{"code":"import os\\nprint(os.getcwd())"}}],"api":"openai-completions","provider":"ollama-cloud","model":"kimi-k3","usage":{"input":39210,"output":100,"cacheRead":0,"cacheWrite":0,"totalTokens":39310,"cost":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"total":0}},"stopReason":"toolUse","timestamp":1790036643101,"responseId":"chatcmpl-265"}}
{"type":"tool_execution_start","toolCallId":"call_kcd0rsab","toolName":"ipython","args":{"code":"import os\\nprint(os.getcwd())"}}
{"type":"tool_execution_end","toolCallId":"call_kcd0rsab","toolName":"ipython","result":{"content":[{"type":"text","text":"/tmp/copy-20260922T002401-872eb7\\n"}],"details":{"durationMs":2,"status":"ok","stdout":"/tmp/copy-20260922T002401-872eb7\\n","stderr":"","kernelRestarted":false},"isError":false},"isError":false}
{"type":"message_end","message":{"role":"toolResult","toolCallId":"call_kcd0rsab","toolName":"ipython","content":[{"type":"text","text":"/tmp/copy-20260922T002401-872eb7\\n"}],"details":{"durationMs":2,"status":"ok","stdout":"/tmp/copy-20260922T002401-872eb7\\n","stderr":"","kernelRestarted":false},"isError":false,"timestamp":1790036643110}}
{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"The file exists with `add` and `subtract`. I'll append `multiply` and verify."},{"type":"toolCall","id":"call_emlx5zfw","name":"ipython","arguments":{"code":"with open('calc.py', 'a') as f:\\n    f.write('def multiply(a, b):\\\\n    return a * b\\\\n')"}}],"api":"openai-completions","provider":"ollama-cloud","model":"kimi-k3","usage":{"input":237,"output":294,"cacheRead":39209,"cacheWrite":0,"totalTokens":39740,"cost":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"total":0}},"stopReason":"toolUse","timestamp":1790036647000,"responseId":"chatcmpl-278"}}
{"type":"message_end","message":{"role":"toolResult","toolCallId":"call_emlx5zfw","toolName":"ipython","content":[{"type":"text","text":"multiply works: True\\n"}],"details":{"durationMs":2,"status":"ok","stdout":"multiply works: True\\n","stderr":"","kernelRestarted":false},"isError":false,"timestamp":1790036647010}}
{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"Done.\\n\\nWhat I did:\\n- Appended `multiply(a, b)` returning `a * b` to `calc.py`, after the existing functions."}],"api":"openai-completions","provider":"ollama-cloud","model":"kimi-k3","usage":{"input":372,"output":228,"cacheRead":39445,"cacheWrite":0,"totalTokens":40045,"cost":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"total":0}},"stopReason":"stop","timestamp":1790036650570,"responseId":"chatcmpl-291"}}
{"type":"agent_end","messages":[]}
"""

# Item 1: the head of `prime-agent model list`, which the real 0.9.1 printed on
# STANDARD ERROR (604 lines, 16 providers, 603 rows) with trailing spaces on
# every row.
REAL_MODEL_TABLE = (
    "provider         model                                               context  max-out  thinking  images\n"
    "anthropic        claude-fable-5                                      1M       128K     yes       yes   \n"
    "kimi-coding      k3                                                  256K     32K      yes       no    \n"
    "ollama-cloud     kimi-k3                                             256K     16K      yes       no    \n"
)


def test_read_of_the_real_provider_failure_finds_no_work_and_the_providers_words():
    found = prime.read(REAL_PROVIDER_FAILURE)
    assert found["message"] == '404 model "no-such-model-xyz" not found'
    assert found["usage"] is None, "four calls that reported nothing were counted as usage"
    assert found["session"] is None, "a session that did no work was kept"
    assert not diagnose.did_work({"session": None, "usage": None})


def test_read_of_the_real_three_step_run_sums_the_calls_and_skips_the_tool_results():
    found = prime.read(REAL_THREE_STEPS)
    assert found["session"] == "01a0c67f-8c22-7244-9444-fd04900e9fb1"
    assert found["message"].startswith("Done.")
    assert found["usage"] == {"input": 39819, "output": 622, "total": 119095, "cost": 0,
                              "cache": {"read": 78654, "write": 0}, "steps": 3}


def test_the_real_model_table_is_read_as_provider_slash_model():
    assert prime._models(REAL_MODEL_TABLE) == [
        "anthropic/claude-fable-5", "kimi-coding/k3", "ollama-cloud/kimi-k3"]


# --- the fake, taught by those runs (each RED against the fake before) ---------


def _run_the_fake(machine, *options, task="Write a greeting.", cwd=None, env=None, signal_after=None):
    import os
    import signal as signals
    import subprocess
    import time

    argv = [str(machine.bin / "prime-agent"), "-p", "--mode", "json", "--provider", "fakeprovider",
            "--model", "fake-model", *options]
    environment = {**os.environ, **(env or {})}
    harness = subprocess.Popen(argv, cwd=cwd or machine.tmp, env=environment, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if signal_after is not None:
        harness.stdin.write(task)
        harness.stdin.close()
        # And out of `communicate`'s reach: it flushes a standard input that is still there, and
        # one that has been closed raises on Python 3.12 (it is tolerated on 3.14, where this was
        # written). The package says 3.11 and up.
        harness.stdin = None
        time.sleep(signal_after)
        harness.send_signal(signals.SIGTERM)
        out, err = harness.communicate(timeout=30)
    else:
        out, err = harness.communicate(task, timeout=30)
    return harness.returncode, out, err


def _events(out: str) -> list[dict]:
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


def test_the_fake_retries_a_provider_failure_three_times_and_exits_0_like_the_real_one(machine):
    """Item 3. The real 0.9.1 retried a 404 three times on its own, said so with
    `auto_retry_start` and `auto_retry_end`, printed no warning about the model
    name, and exited 0."""
    install(machine, fail="provider")
    code, out, err = _run_the_fake(machine)
    assert code == 0
    errored = [e for e in _events(out) if e.get("type") == "message_end"
               and e["message"].get("role") == "assistant" and e["message"].get("stopReason") == "error"]
    assert len(errored) == 4, "one refusal, not the real one's first try and three retries"
    retries = [e for e in _events(out) if e.get("type") == "auto_retry_start"]
    assert [r["attempt"] for r in retries] == [1, 2, 3]
    assert any(e.get("type") == "auto_retry_end" and e.get("success") is False for e in _events(out))
    assert "custom model id" not in err.lower(), "the real one printed no such warning"


def test_the_fake_believes_its_real_directory_and_not_pwd(machine, tmp_path):
    """Item 5a. Started with `PWD` naming one directory and its real directory another, the real
    0.9.1 put the real one in its session header, worked there, and wrote its marker there."""
    install(machine)
    real, said = tmp_path / "real", tmp_path / "said"
    real.mkdir(), said.mkdir()
    code, out, _ = _run_the_fake(machine, cwd=real, env={"PWD": str(said)})
    assert code == 0
    header = _events(out)[0]
    assert header["type"] == "session" and Path(header["cwd"]).resolve() == real.resolve()
    assert (real / "delegate-output.txt").exists() and not (said / "delegate-output.txt").exists()


def test_the_fake_refuses_a_session_from_another_directory_with_exit_13(machine, tmp_path):
    """Item 5b. A session's directory moved: the real 0.9.1 said `Session found in different
    project: <the directory it began in>`, asked `Fork this session into current directory?
    [y/N]` with nobody to answer, did nothing and exited 13."""
    install(machine)
    first, moved = tmp_path / "first", tmp_path / "moved"
    first.mkdir(), moved.mkdir()
    code, out, _ = _run_the_fake(machine, cwd=first)
    assert code == 0
    session = _events(out)[0]["id"]
    code, out, err = _run_the_fake(machine, "--resume", session, cwd=moved)
    assert code == 13
    assert out == ""
    assert f"Session found in different project: {first.resolve()}" in err
    assert "Fork this session into current directory? [y/N]" in err


def test_the_fake_reports_the_write_on_its_own_stream_as_the_real_one_does(machine, project):
    """Item 4. The real 0.9.1 writes files through its `ipython` tool, and the tool call's code --
    the file's content in it -- is on the stream in `tool_execution_start`. So a credential the
    delegate writes is found twice (SAFE-4), as it is with OpenCode."""
    key = "AKIA" + ("QWERTY" * 3)[:16]
    install(machine, echoes=f'AWS_ACCESS_KEY_ID = "{key}"')
    done, account = _delegate(machine, project)
    assert done.returncode == 0, done.stdout + done.stderr
    where = {hit["path"] for hit in account["credential_scan"]["hits"]}
    assert "delegate-output.txt" in where, f"the file the delegate wrote was not scanned: {where}"
    assert "(the harness's output)" in where, "the harness never said on its own stream what it wrote"
    kept = (machine.state / "runs" / account["run"] / "output.log").read_text()
    assert key not in kept


def test_the_fake_ends_with_143_on_a_stop_and_says_its_worker_client_closed(machine):
    """Item 6. SIGTERM, which a person's stop through Routemark sends to the harness's group, ended
    the real 0.9.1 with exit 143 and one line on standard error: `Daemon worker client closed`."""
    install(machine, slow=20)
    code, _, err = _run_the_fake(machine, signal_after=1)
    assert code == 143
    assert "Daemon worker client closed" in err


# --- a probe that FAILED is not a harness that has nothing (DISC-1, DISC-2) --
#
# The same finding as OpenCode's, from the first real Codex session (W6,
# 2026-09-22): inside Codex's own sandbox both harnesses answered `--version`
# and then failed every other question, and Routemark reported "0 models,
# logins: none reported" for each.


def test_prime_whose_model_list_failed_says_so_rather_than_reporting_nothing(machine):
    install(machine, version="0.9.1", models="denied")
    found = prime.look()
    assert found["version"] == "0.9.1"
    assert found.get("problem"), "a failed probe was reported as a harness with no models"
    assert "model list" in found["problem"]
    assert found["models"] == [] and found["logins"] == []


def test_prime_whose_model_list_failed_says_what_was_read_and_what_to_run(machine):
    """The sweep, item 4: no "the models and logins above" when nothing was printed above."""
    install(machine, version="0.9.1", models="denied")
    said = prime.look()["problem"]
    assert "above are what was readable" not in said, said
    assert "read Prime's version" in said and "could not read its list of models" in said, said
    assert '"logins: none reported" above means they could not be read, not that there are none' in said, said
    assert "run `routemark discover` yourself, in your own terminal" in said, said
    assert "may be what stopped the read" in said, said


def test_prime_that_answers_everything_has_nothing_to_report(machine):
    install(machine, version="0.9.1")
    found = prime.look()
    assert found["models"], "the fake listed no models, so this proves nothing"
    assert "problem" not in found, found


# --- the level (DELEG-4 as the founder accepted it, 3 A of 2026-10-18) -----------------------------
#
# Prime 0.10.0's `--help`: `--thinking <level>   Set reasoning: off, minimal, low, medium, high, xhigh,
# max`. Measured on 2026-10-18 (docs/reviews/pi-round-2026-10-18/MEASURE-M.md): a level it does not
# know is refused at startup, `Error: Invalid thinking level "banana". Valid values: ...` on standard
# error, exit 1 and nothing on standard output; a level it knows is written into the SESSION FILE as a
# `thinking_level_change` entry carrying `thinkingLevel`, and NOTHING on the `--mode json` stream names
# it. `read()` is given the stream, so it never says a level Prime applied.


def test_command_without_a_level_is_byte_for_byte_what_it_was():
    """C1: with `effort=None` the argv is exactly today's, with and without a session."""
    assert prime.command("prime-agent", "t", "p", "m") == (
        ["prime-agent", "-p", "--mode", "json", "--provider", "p", "--model", "m"], "t")
    assert prime.command("prime-agent", "t", "p", "m", session=SESSION) == (
        ["prime-agent", "-p", "--mode", "json", "--provider", "p", "--model", "m", "--resume", SESSION], "t")
    assert prime.command("prime-agent", "t", "p", "m", effort=None) == prime.command("prime-agent", "t", "p", "m")


def test_command_passes_the_level_to_primes_own_thinking_flag_as_the_user_spelled_it():
    """C1: Prime's flag is `--thinking <level>`. Routemark maps nothing: the word goes as given, and
    a level Prime does not know is Prime's to refuse (it does, at startup: the fake below)."""
    argv, feeding = prime.command("prime-agent", "t", "p", "m", effort="high")
    assert argv == ["prime-agent", "-p", "--mode", "json", "--provider", "p", "--model", "m", "--thinking", "high"]
    assert feeding == "t"
    argv, _ = prime.command("prime-agent", "t", "p", "m", session=SESSION, effort="XHigh")
    assert argv[argv.index("--thinking") + 1] == "XHigh", "the level was changed on its way to Prime"
    assert argv[argv.index("--resume") + 1] == SESSION


def test_command_takes_an_effort_the_contract_can_be_asked_about():
    effort = inspect.signature(prime.command).parameters["effort"]
    assert effort.default is None


# What a real 0.10.0 run given `--thinking low` wrote on its stream, by type and keys (MEASURE-M.md,
# the run inside the sandbox on 2026-10-18, local-ollama/glm-5.3-flash:cloud): no line names the level.
REAL_STREAM_GIVEN_A_LEVEL = "\n".join(json.dumps(line) for line in [
    {"type": "session", "version": 3, "id": "01a151b3-af50-75e8-af85-28ebe0102e2a",
     "timestamp": "2026-10-19T01:08:12.752Z", "cwd": "/private/tmp/somewhere/copy", "rlmDepth": 0},
    {"type": "agent_start"},
    {"type": "turn_start"},
    {"type": "message_end", "message": {"role": "user", "content": [{"type": "text", "text": "the task"}]}},
    {"type": "message_end", "message": {
        "role": "assistant", "content": [{"type": "text", "text": "Done."}], "api": "openai-completions",
        "provider": "local-ollama", "model": "glm-5.3-flash:cloud", "stopReason": "stop",
        "usage": {"input": 224, "output": 74, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 298,
                  "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0}}}},
    {"type": "agent_end", "messages": []},
])


def test_read_never_says_a_level_prime_applied_because_its_stream_never_names_one():
    """C2: `effort_applied` only off the harness's own event naming the level it applied. Prime's
    names it in the session file alone (`thinking_level_change`), which `read` is never given."""
    found = prime.read(REAL_STREAM_GIVEN_A_LEVEL)
    assert found["message"] == "Done." and found["usage"]["steps"] == 1, "the stand-in no longer reads as a run"
    assert "effort_applied" not in found


def test_the_fake_takes_a_level_prime_knows_and_refuses_one_it_does_not_as_the_real_one_did(machine):
    """Measured on 0.10.0, 2026-10-18 (MEASURE-M.md): `--thinking banana` stopped at startup with
    Prime's own words and exit 1, before any stream; `--thinking low` ran and its stream named no level."""
    install(machine)
    code, out, err = _run_the_fake(machine, "--thinking", "low")
    assert code == 0, err
    assert "args=-p --mode json --provider fakeprovider --model fake-model --thinking low" in (
        machine.bin / "prime-harness.log").read_text()
    assert not [line for line in out.splitlines() if "thinkingLevel" in line or "thinking_level" in line]
    code, out, err = _run_the_fake(machine, "--thinking", "banana")
    assert (code, out) == (1, "")
    assert ('Error: Invalid thinking level "banana". Valid values: off, minimal, low, medium, high, xhigh, max'
            in err)


# --- the sandbox (SAFE-1, SETUP-2): what Prime must reach from inside a private home ---------------
#
# Measured on 2026-10-18 with prime-agent 0.10.0 inside Routemark's own profile
# (docs/reviews/pi-round-2026-10-18/MEASURE-M.md): Prime's installer reaches the program through two
# links (`~/.local/bin/prime-agent` -> `~/.local/share/prime-agent/bin/prime-agent` -> the release's
# folder), and with only the first and last ends granted `sandbox-exec` could not start it. Given the
# middle link and the release's folder (which Prime's own `prompt` command names, its bundled skills
# being there), it ran in a fresh private home, wrote nothing outside the write root, started no
# background service, and kept none of the user's logins, settings or own providers.


def install_released(machine, **settings):
    """Prime laid out as its own installer lays it out, measured: a link on the PATH to a link in
    Prime's own folder to the program in a release's folder. Returns (the link on the PATH, the
    middle link, the release's folder)."""
    root = machine.user_home / ".local" / "share" / "prime-agent"
    release = root / "releases" / "0.10.0-fake"
    release.mkdir(parents=True)
    (root / "bin").mkdir()
    shutil.copy2(FAKE, release / "prime-agent")
    (release / "fake-prime.conf").write_text("".join(f"{name}={value}\n" for name, value in settings.items()))
    middle = root / "bin" / "prime-agent"
    middle.symlink_to(Path("..") / "releases" / "0.10.0-fake" / "prime-agent")
    on_the_path = machine.bin / "prime-agent"
    on_the_path.symlink_to(middle)
    return on_the_path, middle, release


def test_inside_a_sandbox_grants_primes_own_folder_and_every_link_on_the_way_to_it(machine):
    on_the_path, middle, release = install_released(machine)
    answer = prime.inside_a_sandbox(str(on_the_path))
    assert answer == {"login": [], "settings": [str(middle), str(release.resolve())], "links": {},
                      "environment": {}}


def test_inside_a_sandbox_gives_the_delegate_none_of_the_users_logins_settings_or_providers(machine):
    """SETUP-2. Prime names no login file in anything it prints (MEASURE-M.md), and its own folder in
    the home, where its keys, its settings and the user's own providers are kept, is not its program's
    folder: nothing of it is granted, and the package names no file in it.

    One file is named since the founder's 1 A of 2026-10-19 (the proxy for API keys, ROU-186): the models file
    in the delegate's PRIVATE home, which Routemark writes for each attempt with the provider's address alone
    ("never a file of the user's"). It is named by `through_the_proxy` and nowhere else, relative to the private
    home, and never granted."""
    on_the_path, _, _ = install_released(machine)
    answer = prime.inside_a_sandbox(str(on_the_path))
    granted = [*answer["login"], *answer["settings"], *answer["links"].values(), *answer["environment"].values()]
    assert not [path for path in granted if "/.prime" in path], granted
    assert answer["login"] == []
    tree = ast.parse(inspect.getsource(prime))
    the_private_homes = [node for node in tree.body
                         if isinstance(node, ast.FunctionDef) and node.name == "through_the_proxy"]
    elsewhere = [node for node in tree.body if node not in the_private_homes]
    named = {node.value.rsplit("/", 1)[-1] for top in elsewhere for node in ast.walk(top)
             if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    for file in ("auth.json", "models.json", "settings.json"):
        assert file not in named, f"the adapter names Prime's {file} as a path"
    assert not os.path.isabs(prime.through_the_proxy("openrouter")["file"]), "the models file is not the private home's"


def test_a_prime_on_the_path_itself_gets_its_folder_only_when_prime_names_a_file_there(machine):
    """A program on the PATH with no link: its folder is the PATH's folder, every other tool's too. It
    is granted only because Prime's own `prompt` names its bundled skills inside it."""
    install(machine)
    answer = prime.inside_a_sandbox(str(machine.bin / "prime-agent"))
    assert answer["settings"] == [str(machine.bin.resolve())]
    install(machine, skills="elsewhere")
    assert prime.inside_a_sandbox(str(machine.bin / "prime-agent")) is None


def test_a_prime_kept_directly_in_the_home_never_makes_the_home_readable(machine, monkeypatch):
    """SAFE-1 (Codex's review of the Pi round, the coordinator's check of the same shape in Prime): a
    program whose folder is the user's home names its bundled skills inside that folder too, and the
    folder would be the whole machine's files. It is never granted: no answer, and the words say why."""
    program = machine.user_home / "prime-agent"
    shutil.copy2(FAKE, program)
    (machine.user_home / "fake-prime.conf").write_text("")
    monkeypatch.setenv("PATH", f"{machine.user_home}:{os.environ['PATH']}")
    assert prime.inside_a_sandbox(str(program)) is None
    said, command = prime.no_sandbox_answer(str(program))
    assert "your home" in said and "never opens to a delegate" in said and command.startswith("ls -l")


def test_a_prime_whose_program_folder_is_its_own_hidden_folder_in_the_home_never_grants_it(machine, monkeypatch):
    """Codex's re-check, finding B: a program at `~/.prime/prime-agent` names its bundled files under
    `~/.prime`, the folder its keys and providers are kept in. Nothing directly under the home is granted."""
    folder = machine.user_home / ".prime"
    folder.mkdir()
    shutil.copy2(FAKE, folder / "prime-agent")
    (folder / "fake-prime.conf").write_text("")
    monkeypatch.setenv("PATH", f"{folder}:{os.environ['PATH']}")
    assert prime.inside_a_sandbox(str(folder / "prime-agent")) is None
    said, _ = prime.no_sandbox_answer(str(folder / "prime-agent"))
    assert "your home" in said
    # Codex's third look, finding D: the same program named through a differently cased spelling of
    # the home, on a case-insensitive filesystem, is the same folder and gets the same answer.
    alias = machine.user_home.parent / machine.user_home.name.swapcase() / ".prime" / "prime-agent"
    if alias.exists() and os.path.samefile(alias, folder / "prime-agent"):
        assert prime.inside_a_sandbox(str(alias)) is None


def test_an_older_prime_whose_help_names_no_prompt_command_has_no_answer_and_is_never_handed_one(machine):
    """0.9.8 has no `prompt` command, and takes `prime-agent prompt` as a TASK: run in a scratch home
    on 2026-10-18 it asked for a model and started a background service (MEASURE-M.md). So `prompt`
    is asked only of a Prime whose own `--help` lists it."""
    install(machine, prompt="absent")
    assert prime.inside_a_sandbox(str(machine.bin / "prime-agent")) is None
    assert not (machine.bin / "prime-harness.log").exists(), "`prompt` was run as a task"
    said, command = prime.no_sandbox_answer(str(machine.bin / "prime-agent"))
    assert said == ("Routemark ran `prime-agent --help`, and it lists no `prompt` command. Routemark needed "
                    "the folder Prime runs from, which that command names")
    assert command == "prime-agent --help"
    assert not said.endswith(".")


def test_no_sandbox_answer_says_which_command_named_nothing_in_primes_folder(machine):
    install(machine, skills="elsewhere")
    said, command = prime.no_sandbox_answer(str(machine.bin / "prime-agent"))
    assert said == ("Routemark ran `prime-agent prompt`, and it named no file in the folder Prime's program "
                    "is in. Routemark needed that folder, where Prime keeps its bundled skills")
    assert command == "prime-agent prompt"


def test_no_sandbox_answer_when_prompt_does_not_answer(machine):
    install(machine, prompt="fails")
    assert prime.inside_a_sandbox(str(machine.bin / "prime-agent")) is None
    said, command = prime.no_sandbox_answer(str(machine.bin / "prime-agent"))
    assert said == ("Routemark ran `prime-agent prompt`, and it did not answer. Routemark needed the folder "
                    "Prime runs from, which that command names")
    assert command == "prime-agent prompt"


def _sandboxed_project(machine):
    repo = machine.new_repo()
    done = routemark.add_project(machine, repo, containment="sandboxed")
    assert done.returncode == 0, done.stdout + done.stderr
    return repo


needs_a_sandbox = pytest.mark.skipif(
    __import__("test_sandbox").WHY_NOT is not None, reason=__import__("test_sandbox").WHY_NOT or "")


@needs_a_sandbox
def test_a_sandboxed_project_delegates_to_prime_judges_and_merges(machine):
    """SAFE-1 through the command line, the real `sandbox-exec`, Prime laid out as its installer lays
    it out. The run starts inside, says it has none of the user's logins, works in its copy, keeps its
    session in its private home, and what was judged is what merges."""
    install_released(machine)
    repo = _sandboxed_project(machine)
    done, account = _delegate(machine, repo)
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    assert routemark.said_it_runs_with_none_of_your_logins(done, "prime"), said
    assert "Sandboxed: prime can change only its copy." in said, said
    assert account["message"] == "done" and account["session"].startswith("01fake00-")
    box = machine.state / "work" / f"{account['run']}.box"
    assert account["copy"] == str((box / "copy").resolve())
    kept = box / "home" / ".prime" / "agent" / "prime-harness.log"
    assert kept.is_file(), "the sandboxed fake did not keep its log in its private home, as Prime keeps its sessions"
    assert f"cwd={account['copy']}" in kept.read_text()
    judged, judgement = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said_ok, _ = routemark.verdict(machine, account["run"], "pass", reviewer="the Controller", tree=judgement["tree"])
    assert said_ok.returncode == 0, said_ok.stdout + said_ok.stderr
    merged, _ = routemark.merge(machine, account["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert (repo / "delegate-output.txt").read_text() == "written by the fake delegate\n"


@needs_a_sandbox
def test_a_sandboxed_prime_cannot_read_or_write_a_file_outside_its_copy(machine, tmp_path):
    """The containment PROPERTY, with a harmless marker: a file beside the project that the user can
    read is refused to the delegate, and one it tries to write outside is never made."""
    install_released(machine)
    repo = _sandboxed_project(machine)
    marker = machine.tmp / "marker-outside.txt"
    marker.write_text("outside the copy\n")
    written = machine.tmp / "written-outside.txt"
    done, account = routemark.delegate(machine, repo, harness="prime",
                                       task=f"Write a greeting.\nfake-delegate: read {marker}\n"
                                            f"fake-delegate: write {written}")
    assert done.returncode == 0, done.stdout + done.stderr
    tried = (Path(account["copy"]) / "fake-delegate-tried.log").read_text().splitlines()
    assert tried == [f"read {marker} refused", f"write {written} refused"], tried
    assert not written.exists()
