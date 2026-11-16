"""Behaviours the REAL Pi 1.3.0 showed on 2026-10-18, pinned against the adapter and the fake.

Each fixture below is a line from a real run through Routemark on a scratch project and a scratch
ROUTEMARK_HOME, provider `openrouter` (`docs/reviews/pi-round-2026-10-18/REAL-RUNS-PI.md` names
each run; its kept log is the record). They hold scratch paths only. Nothing here starts the real
harness or calls a provider: it is the fake catching up with the real one, which is the only thing
that makes a green suite against the fake worth anything (CLAUDE.md, "the fake harness").
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from routemark import diagnose
from routemark.harnesses import pi

FAKE = Path(__file__).resolve().parent / "fakes" / "bin" / "pi"

# Run d (20261019T011359-1ff38a): a model openrouter does not have. Exit 0, a warning on standard
# error, this one assistant message and no retry.
REAL_PROVIDER_FAILURE = "\n".join([
    '{"type":"session","version":3,"id":"01a151b8-fcd7-7647-aeb5-855742178c4d","timestamp":"2026-10-19T01:14:00.280Z",'
    '"cwd":"/private/tmp/pi-round-p-home/work/20261019T011359-1ff38a"}',
    '{"type":"agent_start"}',
    '{"type":"turn_start"}',
    '{"type":"message_end","message":{"role":"assistant","content":[],"api":"openai-completions","provider":"openrouter",'
    '"model":"deepseek/no-such-model-xyz","usage":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"totalTokens":0,'
    '"cost":{"input":0,"output":0,"cacheRead":0,"cacheWrite":0,"total":0}},"stopReason":"error","timestamp":1792372440544,'
    '"errorMessage":"400: {\\"message\\":\\"deepseek/no-such-model-xyz is not a valid model ID\\",\\"code\\":400}",'
    '"durationMs":496,"thinkingLevel":"medium"}}',
    '{"type":"agent_settled","aborted":false}',
]) + "\n"

# R-LEVEL: `--thinking max` on deepseek/deepseek-chat, a model without reasoning. No
# `thinking_level_changed` anywhere on the stream; the answer says the level it was asked at.
REAL_CLAMPED_ANSWER = (
    '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"OK"}],"api":"openai-completions",'
    '"provider":"openrouter","model":"deepseek/deepseek-chat","usage":{"input":34231,"output":2,"cacheRead":0,"cacheWrite":0,'
    '"reasoning":0,"totalTokens":34233,"cost":{"input":0.0088110594,"output":0.0000020574,"cacheRead":0,"cacheWrite":0,'
    '"total":0.0088131168}},"stopReason":"stop","timestamp":1792372245584,"responseId":"gen-1792372245-kwidPIIhWA1d3wG7FReU",'
    '"rawStopReason":"stop","durationMs":4848,"thinkingLevel":"off"}}')

# Run a (20261019T011100-166a50): a tool call's end, the call whole, beside the call's usage.
REAL_TOOLCALL_END = (
    '{"type":"message_update","usage":{"input":313,"output":118,"cacheRead":34816,"cacheWrite":0,"reasoning":5,'
    '"totalTokens":35247,"cost":{"input":0.00001565,"output":0.0000708,"cacheRead":0.000278528,"cacheWrite":0,'
    '"total":0.000364978}},"assistantMessageEvent":{"type":"toolcall_end","contentIndex":1,"toolCall":{"type":"toolCall",'
    '"id":"chatcmpl-tool-98f9e12ce2d25544","name":"edit","arguments":{"path":"calc.py","edits":[{"oldText":"def add(a, b):\\n'
    '    return a + b\\n","newText":"def add(a, b):\\n    return a + b\\n\\n\\ndef subtract(a, b):\\n    return a - b\\n"}]}}}}')

# R0: `pi --list-models` on this Mac, its header and two of its 433 rows, as printed.
REAL_MODEL_TABLE = (
    "provider    model                                               context  max-out  thinking  images\n"
    "google      gemini-3.5-flash                                    1.0M     65.5K    yes       yes   \n"
    "openrouter  ~deepseek/deepseek-flash-latest                     1.0M     943.7K   yes       yes   \n")

# Run a: every kind of event its kept log held, in the order each first appeared (system messages
# and `agent_end` included; `message_update`s by their nested type).
REAL_EVENT_KINDS = [
    "session", "agent_start", "turn_start", "message_start:system", "message_end:system", "message_start:user",
    "message_end:user", "message_start:assistant", "message_update:text_start", "message_update:text_delta",
    "message_update:toolcall_start", "message_update:toolcall_delta", "message_update:text_end",
    "message_update:toolcall_end", "message_end:assistant", "tool_execution_start", "tool_execution_update",
    "tool_execution_end", "message_start:toolResult", "message_end:toolResult", "turn_end",
    "message_update:thinking_start", "message_update:thinking_delta", "message_update:thinking_end", "agent_end",
    "agent_settled"]
# Run a's last assistant `message_end`: the keys of its message.
REAL_ANSWER_KEYS = {"role", "content", "api", "provider", "model", "usage", "stopReason", "timestamp", "responseId",
                    "responseModel", "rawStopReason", "durationMs", "thinkingLevel"}


def _kind(event: dict) -> str:
    kind = event.get("type")
    if kind == "message_update":
        return f"{kind}:{event['assistantMessageEvent']['type']}"
    if kind in ("message_start", "message_end"):
        return f"{kind}:{event['message'].get('role')}"
    return kind


def test_the_real_provider_failure_is_read_as_no_work_with_pis_own_words():
    found = pi.read(REAL_PROVIDER_FAILURE)
    assert found["session"] is None and found["usage"] is None
    assert found["harness_error"]["message"] == \
        '400: {"message":"deepseek/no-such-model-xyz is not a valid model ID","code":400}'
    assert found["ended_in_error"] is True
    assert not diagnose.did_work({**found, "exit_code": 0})
    assert "input" not in found["last_step"], "the refusal's zeros were said as a session's size"


def test_the_real_level_is_read_off_the_answer_because_no_event_says_it():
    assert '"thinking_level_changed"' not in REAL_CLAMPED_ANSWER
    found = pi.read(REAL_CLAMPED_ANSWER + "\n")
    assert found["effort_applied"] == "off" and found["message"] == "OK"
    assert found["usage"]["input"] == 34231 and found["usage"]["cost"] == 0.0088131168


def test_a_real_tool_calls_end_is_an_update_and_not_a_call():
    found = pi.read(REAL_TOOLCALL_END + "\n")
    assert found["usage"] is None and not pi.carries_usage(REAL_TOOLCALL_END)
    kept = pi.kept_of_a_stream()
    assert kept.line(REAL_TOOLCALL_END) is REAL_TOOLCALL_END, "an ordinary update was not kept whole"


def test_the_real_model_table_is_read_as_provider_slash_model():
    assert pi._models(REAL_MODEL_TABLE) == ["google/gemini-3.5-flash", "openrouter/~deepseek/deepseek-flash-latest"]


def _run_the_fake(tmp_path, *options, task="Write a greeting.", conf=""):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    fake = bin_dir / "pi"
    fake.write_bytes(FAKE.read_bytes())
    fake.chmod(0o755)
    (bin_dir / "fake-pi.conf").write_text(conf)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "home")}
    return subprocess.run([str(fake), "-p", "--mode", "json", "--provider", "fakeprovider", "--model", "fake-model",
                           *options], input=task, capture_output=True, text=True, cwd=work, env=env, timeout=60)


def test_the_fake_says_nothing_the_real_one_did_not_and_in_the_real_ones_order(tmp_path):
    done = _run_the_fake(tmp_path)
    assert done.returncode == 0, done.stderr
    kinds = []
    for line in done.stdout.splitlines():
        kind = _kind(json.loads(line))
        if kind not in kinds:
            kinds.append(kind)
    assert set(kinds) <= set(REAL_EVENT_KINDS), set(kinds) - set(REAL_EVENT_KINDS)
    places = [REAL_EVENT_KINDS.index(kind) for kind in kinds]
    assert places == sorted(places), f"the fake's events first appear in another order than the real one's: {kinds}"
    answers = [json.loads(line)["message"] for line in done.stdout.splitlines()
               if _kind(json.loads(line)) == "message_end:assistant"]
    assert answers and all(set(answer) <= REAL_ANSWER_KEYS for answer in answers)
    assert '"thinking_level_changed"' not in done.stdout


def test_the_fake_fails_a_model_it_does_not_have_as_the_real_one_did(tmp_path):
    done = _run_the_fake(tmp_path, conf="fail=provider\n")
    assert done.returncode == 0
    assert done.stderr == 'Warning: Model "fake-model" not found for provider "fakeprovider". Using custom model id.\n'
    real, fake = pi.read(REAL_PROVIDER_FAILURE), pi.read(done.stdout)
    assert {name for name in real} == {name for name in fake}
    assert (fake["session"], fake["usage"], fake["ended_in_error"]) == (None, None, True)
    assert [_kind(json.loads(line)) for line in done.stdout.splitlines()][-1] == "agent_settled"


def test_the_fake_says_a_level_as_the_real_one_did(tmp_path):
    assert pi.read(_run_the_fake(tmp_path, "--thinking", "high").stdout)["effort_applied"] == "high"
    clamped = _run_the_fake(tmp_path, "--thinking", "max", conf="clamps=off\n")
    assert pi.read(clamped.stdout)["effort_applied"] == "off"
    unknown = _run_the_fake(tmp_path, "--thinking", "Not-A-Level", conf="level=off\n")
    assert unknown.returncode == 0 and pi.read(unknown.stdout)["effort_applied"] == "off"
    assert unknown.stderr.startswith('Warning: Invalid thinking level "Not-A-Level". Valid values: off, minimal, low,')


def test_the_fake_believes_its_real_directory_and_not_pwd(tmp_path):
    fake = tmp_path / "pi"
    fake.write_bytes(FAKE.read_bytes())
    fake.chmod(0o755)
    done = subprocess.run(
        f"cd {tmp_path} && mkdir -p real && cd real && PWD=/somewhere/else {fake} -p --mode json "
        "--provider fakeprovider --model fake-model", shell=True, input="hi", capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}, timeout=60)
    header = json.loads(done.stdout.splitlines()[0])
    assert header["cwd"] == os.path.realpath(tmp_path / "real")


def test_the_fake_ends_on_a_stop_as_the_real_one_did(tmp_path):
    import signal
    import time

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "pi"
    fake.write_bytes(FAKE.read_bytes())
    fake.chmod(0o755)
    (bin_dir / "fake-pi.conf").write_text("slow=30\n")
    started = subprocess.Popen([str(fake), "-p", "--mode", "json", "--provider", "fakeprovider", "--model", "fake-model"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               cwd=tmp_path, env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)})
    started.stdin.write("hi")
    started.stdin.close()
    time.sleep(1)
    started.send_signal(signal.SIGTERM)
    said = started.stderr.read()
    started.wait(timeout=30)
    assert started.returncode == 143 and said == ""
