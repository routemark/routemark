"""SETUP-2's one exception for OpenCode: the proxy way by a variable, measured and never trusted (ROU-200, ROU-204).

The founder's 2 A of 2026-10-30, in his words: "the OpenCode proxy way for the Kimi coding plan, measured and
never trusted: the proxy counts the requests that reach it and the run states the count beside its other facts
(zero said in plain words, the Controller names the cause); `routemark try` on a sandboxed or image project runs
through the proxy and says whether the request came through it". SETUP-2 as he reworded it (2026-10-19): the key
"never enters the sandbox. The proxy never writes the key anywhere." Ollama Cloud is the second provider, measured
the same way (ROU-204; docs/reviews/setup-round-2026-11-02/MEASURE-O.md): (a) and (c) are held for each of the two.

Held here, each by its own test:

* (a) the pass is the only key a sandboxed OpenCode delegate sees in the provider's variable, its requests reach the provider with
  the key in their place, and the key is in no file under the state home, the run or the working area, the
  provider's answer included;
* (b) the proxy's count is written on the run and said with its facts, zero in plain words;
* (c) `routemark try` on a project that is not open goes through the proxy and says the request came through it.

The runs go in THIS process so the proxy's connection is a stand-in's on 127.0.0.1 (`tests/support/
upstream_stand_in.py`): no test lets the proxy reach a real provider; every key is synthetic. The fake OpenCode
calls its provider where the inline settings give it an address, as the real 2.1.3 was measured doing
(`tests/fakes/bin/opencode`, THROUGH ROUTEMARK'S PROXY), with `/usr/bin/curl`. (a) and (b) drive a sandboxed
delegation and need the real sandbox; (c) needs no sandbox: a trial is not fenced.

Written with its module, in `tests/guarantees/` until the founder accepts it. Each mechanism is taken out in
`tests/support/guarantee_mutations.py` and watched to fail on the test's own assertion.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_sandbox_guarantees import a_project, needs_the_real_sandbox  # noqa: E402
from upstream_stand_in import StandIn  # noqa: E402

from routemark import proxy  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

# Each provider the OpenCode way covers: its id, a model, its key's variable, its host and the path of OpenCode's
# own default address for it. The count's test (b) is the proxy's, the same for any provider: it runs on the first.
PROVIDERS = {
    "kimi-code-plan-global": ("kimi-code-plan-global", "k3", "KIMI_API_KEY", "api.kimi.ai", "/coding/v1"),
    "ollama-cloud": ("ollama-cloud", "kimi-k3", "OLLAMA_API_KEY", "ollama.com", "/v1"),
}
PROVIDER, MODEL, VARIABLE, HOST, _ = PROVIDERS["kimi-code-plan-global"]
each_provider = pytest.mark.parametrize("measured", list(PROVIDERS), ids=list(PROVIDERS))
needs_curl = pytest.mark.skipif(not os.access("/usr/bin/curl", os.X_OK),
                                reason="the fake OpenCode calls its provider with /usr/bin/curl")


def a_synthetic_key() -> str:
    return "sk-test-" + secrets.token_hex(16)


def _opencode(machine: Machine, provider: str = PROVIDER) -> None:
    """The fake OpenCode, and the catalogue the real one reads, naming the measured provider's model."""
    machine.install_fake_harness()
    named, model, variable, _host, _path = PROVIDERS[provider]
    catalogue = machine.user_home / ".cache" / "opencode" / "models.json"
    catalogue.parent.mkdir(parents=True)
    catalogue.write_text(json.dumps({named: {"id": named, "env": [variable], "models": {model: {"id": model}}}}))


def _delegated(machine: Machine, repo: Path, key: str, *asked: str, provider: str = PROVIDER):
    named, model, variable, _host, _path = PROVIDERS[provider]
    environment = {name: value for name, value in machine.env().items() if name != "OPENCODE_CONFIG_CONTENT"}
    done, account = routemark.delegate(machine, repo, env={**environment, variable: key}, harness="opencode",
                                       provider=named, model=model, task="\n".join(["Write a greeting.", *asked]))
    assert account, f"the opencode run printed no account:\n{done.stdout}\n{done.stderr}"
    return done, account


def _record(machine: Machine, run_id: str) -> dict:
    (found,) = list(machine.state.rglob(f"{run_id}/run.json"))
    return json.loads(found.read_text())


@needs_curl
@needs_the_real_sandbox
@each_provider
def test_setup_2_a_sandboxed_opencode_delegate_sees_the_pass_as_its_only_key_and_the_key_is_in_no_file(
        machine, monkeypatch, measured):
    _named, _model, variable, host, path = PROVIDERS[measured]
    _opencode(machine, measured)
    repo = a_project(machine, "fenced", "sandboxed")
    key = a_synthetic_key()
    with StandIn(status=200, echo="Authorization") as stand_in, routemark.in_this_process():
        monkeypatch.setattr(proxy, "_to_the_upstream", stand_in.connect)
        _done, account = _delegated(machine, repo, key, "fake-delegate: env", provider=measured)
    dumped = Path(account["copy"]) / "fake-delegate-env.txt"
    assert dumped.is_file(), "a witness: the sandboxed opencode delegate wrote no environment"
    environment = dumped.read_text()
    assert key not in environment, "the key is in a sandboxed opencode delegate's environment"
    given = dict(line.split("=", 1) for line in environment.splitlines() if "=" in line)
    assert re.fullmatch(r"sk-rm-[A-Za-z0-9]{32,}", given.get(variable, "")), (
        "the sandboxed opencode delegate was not given the pass where the key would be")
    assert [stand_in.header(request, "Authorization") for request in stand_in.requests] == [[f"Bearer {key}"]], (
        "the opencode delegate was not pointed at the proxy: its request did not reach the provider through it")
    assert stand_in.asked == [(host, 443)] and stand_in.requests[0]["target"] == f"{path}/chat/completions"
    kept = routemark.everything_kept(machine)
    assert (Path(account["copy"]) / "fake-delegate-answers.txt").read_text() in kept, "a witness: the copy was not read"
    assert key not in kept, "the key's value is in a file under the state home, the run or the working area"


@needs_curl
@needs_the_real_sandbox
def test_setup_2_the_proxys_count_is_written_on_the_run_and_said_with_its_facts(machine, monkeypatch):
    """Three runs: one request carried and one without the pass; and one that reached no model, so nothing reached
    the proxy (a model the catalogue does not name: the harness refuses it before any call)."""
    _opencode(machine)
    repo = a_project(machine, "fenced", "sandboxed")
    with StandIn(status=200) as stand_in, routemark.in_this_process():
        monkeypatch.setattr(proxy, "_to_the_upstream", stand_in.connect)
        _, both = _delegated(machine, repo, a_synthetic_key(), "fake-delegate: call the provider without its key")
        said_of_both = routemark.progress_said(machine, both["run"])
        done, none = routemark.delegate(machine, repo, env={**machine.env(), VARIABLE: a_synthetic_key()},
                                        harness="opencode", provider=PROVIDER, model="not-in-the-catalogue",
                                        task="Write a greeting.")
        said_of_none = routemark.progress_said(machine, none["run"])
    assert len(stand_in.requests) == 1, "a witness: the run's own call did not reach the provider's stand-in"
    assert _record(machine, both["run"]).get("proxy") == {"carried": 1, "refused": 1, "host": HOST,
                                                          "measured_on": "2.1.3"}, (
        "the proxy's count was not written on the run")
    assert _record(machine, none["run"]).get("proxy") == {"carried": 0, "refused": 0, "host": HOST,
                                                          "measured_on": "2.1.3"}, (
        "the proxy's count was not written on the run")
    both_said = said_of_both.stdout + said_of_both.stderr
    assert f"1 request(s) reached the proxy and went to {HOST}." in both_said, (
        f"the proxy's count was not said with the run's facts:\n{both_said}")
    assert f"1 request(s) reached the proxy and were not sent on to {HOST}." in both_said, (
        f"the proxy's count was not said with the run's facts:\n{both_said}")
    none_said = said_of_none.stdout + said_of_none.stderr
    assert "No request reached the proxy: the harness did not go through it." in none_said, (
        f"the proxy's count was not said with the run's facts:\n{none_said}")


@needs_curl
@each_provider
def test_setup_2_try_on_a_project_that_is_not_open_goes_through_the_proxy_and_says_so(machine, monkeypatch,
                                                                                         measured):
    """`routemark try --project` on a sandboxed project, the stand-in answering 401 as the measured run's did: the
    real 2.1.3 tried twice, and so does the fake. The same trial on an open project is as it always was. Ollama
    Cloud's way was measured on the same 2.1.3 (MEASURE-O.md), so its version is the one the trial carries."""
    named, model, variable, host, path = PROVIDERS[measured]
    _opencode(machine, measured)
    (machine.bin / "fake.conf").write_text(f"models={named}/{model}\n")
    fenced = a_project(machine, "fenced", "sandboxed")
    opened = a_project(machine, "opened", "open")
    key = a_synthetic_key()
    environment = {**machine.env(), variable: key}
    with StandIn() as stand_in, routemark.in_this_process():
        monkeypatch.setattr(proxy, "_to_the_upstream", stand_in.connect)
        said = routemark.try_a_model_said(machine, provider=named, model=model, env=environment, project=fenced)
        _, told = routemark.try_a_model(machine, provider=named, model=model, env=environment, project=fenced)
        as_ever = routemark.try_a_model_said(machine, provider=named, model=model, env=environment, project=opened)
    assert [stand_in.header(request, "Authorization") for request in stand_in.requests] == [[f"Bearer {key}"]] * 4, (
        "the trial did not go through the proxy: its requests did not reach the provider with the key in the pass's "
        f"place ({len(stand_in.requests)} arrived)")
    assert stand_in.asked == [(host, 443)] * 4 and {request["target"] for request in stand_in.requests} == {
        f"{path}/chat/completions"}, f"the trial's requests went to another address: {stand_in.asked}"
    assert (f"The request came through Routemark's proxy: 2 request(s) reached it and went to {host}."
            in said.stdout), f"the trial did not say its request came through the proxy:\n{said.stdout}{said.stderr}"
    assert told["proxy"] == {"carried": 2, "refused": 0, "host": host, "measured_on": "2.1.3"}, (
        f"the trial's --json does not carry the count: {told}")
    assert "proxy" not in as_ever.stdout and "proxy" not in as_ever.stderr, "an open project's trial changed"
