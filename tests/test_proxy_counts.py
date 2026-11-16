"""The proxy way for OpenCode by a variable, and the proxy's count (ROU-200; the founder's 2 A of 2026-10-30).

His words: "the OpenCode proxy way for the Kimi coding plan, measured and never trusted: the proxy counts the
requests that reach it and the run states the count beside its other facts (zero said in plain words, the
Controller names the cause)". The brief's item 2: "requests carried to the upstream, and requests refused for want
of the pass, two integers on `Proxy`, written into the record at the run's end (`proxy: {carried, refused}`)".

`carried` is every request the proxy sent on to its one upstream; `refused` every other request that reached it
(no pass, or nothing could be sent on), so that the two together are every request that reached it and "no request
reached the proxy" is true exactly when both are 0.

The guarantees are in tests/guarantees/test_setup_2_opencode_proxy_guarantees.py. Here: the counts on their own,
the way's variables laid over a launch, a variable the user exported already, an image's address, and the words.
Every test runs the proxy in this process against a stand-in on 127.0.0.1; every key is synthetic.
"""

from __future__ import annotations

import http.client
import json
import secrets
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))

from upstream_stand_in import StandIn  # noqa: E402

from routemark import credentials, delegate, progress, proxy  # noqa: E402
from routemark.harnesses import opencode, pi  # noqa: E402

VARIABLE = "ROUTEMARK_TEST_PROVIDER_KEY"
UPSTREAM = "https://upstream.example.test"
KIMI = "kimi-code-plan-global"
OLLAMA = "ollama-cloud"


def a_key() -> str:
    return "sk-test-" + secrets.token_hex(16)


def ask(made, headers=None, port=None):
    connection = http.client.HTTPConnection("127.0.0.1", port or made.port, timeout=30)
    connection.request("POST", "/v1/chat/completions", body=b"{}", headers=headers or {})
    answer = connection.getresponse()
    answer.read()
    return answer.status


# --- the count ------------------------------------------------------------------------------------------


def test_a_proxy_counts_what_it_carried_and_what_it_did_not(monkeypatch):
    monkeypatch.setenv(VARIABLE, a_key())
    with StandIn() as stand_in:
        made = proxy.start(VARIABLE, UPSTREAM, "Authorization", "Bearer ", connect=stand_in.connect)
        try:
            assert made.counted() == {"carried": 0, "refused": 0}
            assert ask(made, {"Authorization": f"Bearer {made.the_pass}"}) == 401
            assert ask(made, {"Authorization": f"Bearer {made.the_pass}"}) == 401
            assert ask(made) == 403
            assert ask(made, {"Authorization": "Bearer " + proxy.a_pass()}) == 403
            assert ask(made, {"Authorization": f"Bearer {made.the_pass}"}) == 401
        finally:
            made.stop()
    assert len(stand_in.requests) == 3
    assert made.counted() == {"carried": 3, "refused": 2}


def test_a_request_with_the_pass_that_could_not_be_sent_on_was_not_carried(monkeypatch):
    """The upstream did not answer: the harness is told so (502), and the request did not go to the provider."""
    monkeypatch.setenv(VARIABLE, a_key())

    def nowhere(_host, _port):
        return http.client.HTTPConnection("127.0.0.1", 1, timeout=5)

    made = proxy.start(VARIABLE, UPSTREAM, "Authorization", "Bearer ", connect=nowhere)
    try:
        assert ask(made, {"Authorization": f"Bearer {made.the_pass}"}) == 502
    finally:
        made.stop()
    assert made.counted() == {"carried": 0, "refused": 1}


# --- the way by a variable, laid over a launch -----------------------------------------------------------


class _Fence:
    def __init__(self, home: Path, inside=None):
        self.home = home
        if inside is not None:
            self.seen_from_inside = inside


def test_the_way_by_a_variable_lays_the_providers_address_over_the_launch_and_writes_no_file(tmp_path, monkeypatch):
    key = a_key()
    monkeypatch.setenv("KIMI_API_KEY", key)
    monkeypatch.delenv("OPENCODE_CONFIG_CONTENT", raising=False)
    with delegate._the_key_kept_outside(opencode, KIMI, _Fence(tmp_path), lambda _line: None) as keyed:
        laid = keyed.laid_over({"PATH": "/usr/bin", "KIMI_API_KEY": key})
        assert json.loads(laid["OPENCODE_CONFIG_CONTENT"]) == {
            "provider": {KIMI: {"options": {"baseURL": f"http://127.0.0.1:{keyed.port}/coding/v1"}}}}
        assert laid["KIMI_API_KEY"] == keyed.the_pass and key not in json.dumps(laid)
    assert list(tmp_path.iterdir()) == [], "a way by a variable wrote a file in the private home"


def test_a_fence_that_reaches_the_proxy_by_another_name_is_given_that_address(tmp_path, monkeypatch):
    """A container reaches this machine's loopback as `host.docker.internal` (the founder's 4 A of 2026-10-30): a
    fence that says how it reaches the proxy is given that address, in a variable or in a models file alike."""
    monkeypatch.setenv("KIMI_API_KEY", a_key())
    monkeypatch.setenv("OPENROUTER_API_KEY", a_key())
    monkeypatch.delenv("OPENCODE_CONFIG_CONTENT", raising=False)
    inside = lambda address: address.replace("://127.0.0.1:", "://host.docker.internal:")  # noqa: E731
    with delegate._the_key_kept_outside(opencode, KIMI, _Fence(tmp_path, inside), lambda _line: None) as keyed:
        laid = keyed.laid_over({})
        assert json.loads(laid["OPENCODE_CONFIG_CONTENT"])["provider"][KIMI]["options"]["baseURL"] == \
            f"http://host.docker.internal:{keyed.port}/coding/v1"
    with delegate._the_key_kept_outside(pi, "openrouter", _Fence(tmp_path, inside), lambda _line: None) as keyed:
        written = json.loads((tmp_path / ".pi/agent/models.json").read_text())
        assert written["providers"]["openrouter"]["baseUrl"] == f"http://host.docker.internal:{keyed.port}/api/v1"


def test_a_variable_of_the_way_the_user_exported_already_is_not_replaced_and_the_run_goes_as_today(
        tmp_path, monkeypatch):
    """The founder's 3 A of 2026-10-19: every other variable the user exported stays as it was. A user's own
    inline settings would be lost under the address: the run goes as it always has, and one line says why."""
    key = a_key()
    monkeypatch.setenv("KIMI_API_KEY", key)
    monkeypatch.setenv("OPENCODE_CONFIG_CONTENT", '{"experimental":{"continue_loop_on_deny":true}}')
    with delegate._the_key_kept_outside(opencode, KIMI, _Fence(tmp_path), lambda _line: None) as keyed:
        assert keyed is None
    outside, said = delegate._the_key_said(opencode, "opencode", KIMI)
    assert outside is False
    assert said == ("Your OPENCODE_CONFIG_CONTENT is set, and Routemark's proxy would have to replace it to point "
                    "opencode at itself, so the proxy is not used for this run: your KIMI_API_KEY is inside the "
                    "sandbox with the rest of your environment, as before.")


@pytest.mark.parametrize("provider, variable, host", [(KIMI, "KIMI_API_KEY", "api.kimi.ai"),
                                                      (OLLAMA, "OLLAMA_API_KEY", "ollama.com")])
def test_with_the_key_exported_the_opencode_run_is_said_to_keep_it_outside(monkeypatch, provider, variable, host):
    monkeypatch.setenv(variable, a_key())
    monkeypatch.delenv("OPENCODE_CONFIG_CONTENT", raising=False)
    outside, said = delegate._the_key_said(opencode, "opencode", provider)
    assert outside is True and f"Your {variable} stays outside the sandbox" in said and host in said


# --- the record and the words ---------------------------------------------------------------------------


@pytest.mark.parametrize("provider, variable, host", [(KIMI, "KIMI_API_KEY", "api.kimi.ai"),
                                                      (OLLAMA, "OLLAMA_API_KEY", "ollama.com")])
def test_the_count_is_kept_with_the_host_and_the_version_the_way_was_measured_on(monkeypatch, provider, variable,
                                                                                   host):
    """Each row's own version, kept from the way: Ollama Cloud's was measured on 2.1.3 (MEASURE-O.md), so the line
    `progress.evidence_said` builds from it ("The proxy way for opencode was measured on 2.1.3; ...") is the one
    its words test below pins."""
    monkeypatch.setenv(variable, a_key())
    monkeypatch.delenv("OPENCODE_CONFIG_CONTENT", raising=False)
    way = opencode.through_the_proxy(provider)
    with StandIn() as stand_in:
        made = proxy.start(variable, way["upstream"], way["header"], way["prefix"], connect=stand_in.connect)
        try:
            ask(made, {"Authorization": f"Bearer {made.the_pass}"})
        finally:
            made.stop()
    assert stand_in.asked == [(host, 443)]
    assert delegate._the_proxy_kept(made, way) == {"carried": 1, "refused": 0, "host": host,
                                                   "measured_on": "2.1.3"}
    without = pi.through_the_proxy("openrouter")
    assert "measured_on" not in delegate._the_proxy_kept(made, without)


@pytest.mark.parametrize("counted, said", [
    ({"carried": 3, "refused": 0, "host": "api.kimi.ai"},
     ["3 request(s) reached the proxy and went to api.kimi.ai."]),
    ({"carried": 0, "refused": 2, "host": "api.kimi.ai"},
     ["2 request(s) reached the proxy and were not sent on to api.kimi.ai."]),
    ({"carried": 1, "refused": 1, "host": "api.kimi.ai"},
     ["1 request(s) reached the proxy and went to api.kimi.ai.",
      "1 request(s) reached the proxy and were not sent on to api.kimi.ai."]),
    ({"carried": 0, "refused": 0, "host": "api.kimi.ai"},
     ["No request reached the proxy: the harness did not go through it."]),
])
def test_the_count_is_said_beside_the_other_facts_and_zero_in_plain_words(counted, said):
    told = {"harness": "opencode", "proxy": counted}
    assert [line for line in progress.evidence_said(told) if "proxy" in line] == said


@pytest.mark.parametrize("kept", [None, "a word", {"carried": "3", "refused": 0, "host": "api.kimi.ai"},
                                  {"carried": True, "refused": 0, "host": "api.kimi.ai"},
                                  {"carried": -1, "refused": 0, "host": "api.kimi.ai"},
                                  {"carried": 1, "refused": 0, "host": "a host with spaces"},
                                  {"carried": 1, "refused": 0}])
def test_a_count_that_is_not_in_its_shape_is_not_said(kept):
    """Read off a file in the state home: as narrowly as it can be (the agents' rule)."""
    assert not [line for line in progress.evidence_said({"harness": "opencode", "proxy": kept}) if "proxy" in line]


@pytest.mark.parametrize("version, said", [
    ("opencode v2.1.3", "The proxy way for opencode was measured on 2.1.3; this run's harness is opencode v2.1.3."),
    ("opencode v2.2.0", "The proxy way for opencode was measured on 2.1.3; this run's harness is opencode v2.2.0."),
    (None, "The proxy way for opencode was measured on 2.1.3; this run's harness did not say its version."),
    ("a line with no number", "The proxy way for opencode was measured on 2.1.3; this run's harness did not say its "
                              "version."),
])
def test_both_version_facts_are_said_always_on_a_run_that_used_the_proxy_way(version, said):
    """The founder's 1 B of 2026-10-31: on every run that used the proxy way, BOTH facts side by side, always, and
    nothing compares them (DISC-4)."""
    told = {"harness": "opencode", "version": version,
            "proxy": {"carried": 2, "refused": 0, "host": "api.kimi.ai", "measured_on": "2.1.3"}}
    assert [line for line in progress.evidence_said(told) if "measured on" in line] == [said]


@pytest.mark.parametrize("kept", [{"carried": 2, "refused": 0, "host": "api.kimi.ai"},
                                  {"carried": 2, "refused": 0, "host": "api.kimi.ai", "measured_on": "sk-not-a-number"}])
def test_with_no_measured_version_on_the_record_no_version_line_is_said(kept):
    told = {"harness": "opencode", "version": "opencode v2.1.3", "proxy": kept}
    assert not [line for line in progress.evidence_said(told) if "measured on" in line]


@pytest.mark.parametrize("account, said", [
    ({"proxy": {"carried": 2, "refused": 0, "host": "api.kimi.ai"}},
     "The request came through Routemark's proxy: 2 request(s) reached it and went to api.kimi.ai."),
    ({"proxy": {"carried": 0, "refused": 1, "host": "api.kimi.ai"}},
     "The request did not come through Routemark's proxy: 1 request(s) reached it and were not sent on to "
     "api.kimi.ai."),
    ({"proxy": {"carried": 0, "refused": 0, "host": "api.kimi.ai"}},
     "The request did not come through Routemark's proxy: no request reached it."),
    ({"proxy_not_used": {"why": "not covered"}},
     "The request did not come through Routemark's proxy, which this trial did not use: it does not carry "
     "fakeprovider's key for opencode."),
    ({"proxy_not_used": {"why": "unset", "variable": "KIMI_API_KEY"}},
     "The request did not come through Routemark's proxy, which this trial did not use: KIMI_API_KEY is not "
     "exported."),
    ({"proxy_not_used": {"why": "would replace", "name": "OPENCODE_CONFIG_CONTENT", "variable": "KIMI_API_KEY"}},
     "The request did not come through Routemark's proxy, which this trial did not use: your "
     "OPENCODE_CONFIG_CONTENT is set, and the proxy would have to replace it."),
    ({"proxy_not_used": {"why": "taken first", "name": "ANTHROPIC_OAUTH_TOKEN", "variable": "ANTHROPIC_API_KEY"}},
     "The request did not come through Routemark's proxy, which this trial did not use: your "
     "ANTHROPIC_OAUTH_TOKEN is set, and opencode takes it before ANTHROPIC_API_KEY."),
    ({"proxy_not_used": {"why": "cannot"}},
     "The request did not come through Routemark's proxy, which this trial did not use: opencode cannot run on a "
     "sandboxed project yet."),
    ({"proxy_not_used": {"why": "did not start", "variable": "KIMI_API_KEY", "error": "Address already in use"}},
     "The request did not come through Routemark's proxy, which this trial did not use: it could not start "
     "(Address already in use)."),
    ({}, None),
])
def test_a_trial_says_whether_its_request_came_through_the_proxy(account, said):
    from routemark import trial

    assert trial.proxy_said({"harness": "opencode", "provider": "fakeprovider", **account}) == said


def test_a_trial_whose_proxy_cannot_start_goes_as_today_and_keeps_why(tmp_path, monkeypatch):
    from routemark import trial

    monkeypatch.setenv("KIMI_API_KEY", a_key())
    monkeypatch.delenv("OPENCODE_CONFIG_CONTENT", raising=False)
    monkeypatch.setattr(opencode, "inside_a_sandbox", lambda _executable: {"login": [], "settings": [], "links": {}})

    def cannot(*_args, **_kwargs):
        raise OSError(48, "Address already in use")

    monkeypatch.setattr(proxy, "start", cannot)
    account: dict = {}
    with trial._the_way_laid(opencode, KIMI, {"executable": "/bin/true"}, tmp_path, account) as (laid, more):
        assert (laid, more) == (None, {})
    assert account == {"proxy_not_used": {"why": "did not start", "error": "[Errno 48] Address already in use",
                                          "variable": "KIMI_API_KEY"}}


def test_a_trial_through_the_proxy_runs_in_a_private_home_laid_out_as_a_sandboxed_delegates(tmp_path, monkeypatch):
    """The same way as the delegation: the adapter's links and variables in a private home, the models file there
    for a harness that takes its address from one, the pass in the key's place; the proxy stopped at the end."""
    from routemark import trial

    key = a_key()
    monkeypatch.setenv("OPENROUTER_API_KEY", key)
    settings = tmp_path / "their-settings.json"
    settings.write_text("{}")
    monkeypatch.setattr(pi, "inside_a_sandbox", lambda _executable: {
        "login": [], "settings": [str(settings)], "links": {".pi/agent/settings.json": str(settings)},
        "environment": {"PI_CODING_AGENT_DIR": None}})
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(tmp_path / "the-users-own-agent-folder"))
    where = tmp_path / "throwaway"
    where.mkdir()
    account: dict = {}
    with trial._the_way_laid(pi, "openrouter", {"executable": "/bin/true"}, where, account) as (laid, more):
        assert more == {}
        assert laid["HOME"] == str(where / "home") and laid["XDG_CONFIG_HOME"] == str(where / "home" / ".config")
        assert "PI_CODING_AGENT_DIR" not in laid, "the adapter's None did not take the user's variable away"
        assert laid["OPENROUTER_API_KEY"].startswith("sk-rm-") and key not in json.dumps(laid)
        assert (where / "home" / ".pi/agent/settings.json").resolve() == settings.resolve()
        written = json.loads((where / "home" / ".pi/agent/models.json").read_text())
        port = int(written["providers"]["openrouter"]["baseUrl"].split(":")[2].split("/")[0])
    assert account["proxy"] == {"carried": 0, "refused": 0, "host": "openrouter.ai"}
    import socket
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=5).close()


def test_opencode_2s_refused_key_is_read_with_the_providers_own_words_as_its_last():
    """The real 2.1.3 through the proxy, the stand-in answering 401 (MEASURE-P.md): one `step_start` and one
    `error` event in 2.x's shape. `routemark try` printed its last words as "None": 2.x's event has its words in
    `message`, not 1.x's `data.message`, and the final message was read off the name 1.x had."""
    stream = ('{"type":"step_start","timestamp":1,"sessionID":"ses_x","part":{"type":"step-start"}}\n'
              '{"type":"error","timestamp":2,"sessionID":"ses_x","error":{"type":"provider.auth",'
              '"message":"the stand-in does not know this key","status":401,"response":{}}}\n')
    told = opencode.read(stream)
    assert told["message"] == "the stand-in does not know this key"
    assert told["harness_error"] == {"name": "provider.auth", "status": 401,
                                     "message": "the stand-in does not know this key"}


def test_a_host_that_holds_a_credential_is_not_said():
    host = "sk-test-" + secrets.token_hex(16) + ".example"
    assert credentials.redact(host) != host, "a witness: the remover does not know this shape"
    told = {"harness": "opencode", "proxy": {"carried": 1, "refused": 0, "host": host}}
    assert not [line for line in progress.evidence_said(told) if "proxy" in line]
