"""How each harness is pointed at Routemark's proxy for API keys (ROU-186; SETUP-2's exception, SETUP-3).

The founder's design answers (2026-10-19): 1 A, the provider's address written into the models file in the
delegate's PRIVATE home, for Pi and Prime, which take it no other way, "the address only, never a key,
rewritten for each attempt; never a file of the user's"; 2 A, "OpenRouter, Anthropic and OpenAI; any other
provider runs as today, with the key inside the sandbox, and one line says so".

The adapter says it, and nothing else in Routemark names a harness (SETUP-3): an optional
`through_the_proxy(provider)` that answers None for a provider it does not cover. What each answer holds was
read in each harness's source and then MEASURED against the real harness
(`docs/reviews/proxy-round-2026-10-19/MEASURE-P.md`).
"""

from __future__ import annotations

import json
from pathlib import PurePosixPath

import pytest

from routemark import harnesses, proxy
from routemark.harnesses import opencode, pi, prime

COVERED = ("openrouter", "anthropic", "openai")
KEYS = {"variable", "upstream", "header", "prefix", "path", "file", "text", "taken_first"}
ADDRESS = "http://127.0.0.1:54321"

# What each harness sends, with its default address replaced by the proxy's (MEASURE-P.md).
EXPECTED = {
    pi: {
        "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai", "Authorization", "Bearer ", "/api/v1"),
        "anthropic": ("ANTHROPIC_API_KEY", "https://api.anthropic.com", "x-api-key", "", ""),
        "openai": ("OPENAI_API_KEY", "https://api.openai.com", "Authorization", "Bearer ", "/v1"),
    },
    prime: {
        "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai", "Authorization", "Bearer ", "/api/v1"),
        "anthropic": ("ANTHROPIC_API_KEY", "https://api.anthropic.com", "x-api-key", "", ""),
        "openai": ("OPENAI_API_KEY", "https://api.openai.com", "Authorization", "Bearer ", "/v1"),
    },
}
MODELS_FILE = {pi: ".pi/agent/models.json", prime: ".prime/agent/models.json"}


@pytest.mark.parametrize("adapter", [pi, prime], ids=["pi", "prime"])
@pytest.mark.parametrize("provider", COVERED)
def test_each_covered_provider_is_pointed_at_the_proxy_by_its_own_address(adapter, provider):
    way = adapter.through_the_proxy(provider)
    assert set(way) == KEYS
    variable, upstream, header, prefix, path = EXPECTED[adapter][provider]
    assert (way["variable"], way["upstream"], way["header"], way["prefix"], way["path"]) == \
        (variable, upstream, header, prefix, path)
    assert proxy._origin(way["upstream"])[0], "the upstream is not an https origin"
    assert way["file"] == MODELS_FILE[adapter]


@pytest.mark.parametrize("adapter", [pi, prime], ids=["pi", "prime"])
@pytest.mark.parametrize("provider", COVERED)
def test_the_models_file_sets_that_providers_address_and_nothing_else(adapter, provider):
    """His 1 A: "the address only, never a key". The harness keeps its built-in models and login rules."""
    way = adapter.through_the_proxy(provider)
    written = json.loads(way["text"](ADDRESS + way["path"]))
    assert written == {"providers": {provider: {"baseUrl": ADDRESS + way["path"]}}}


@pytest.mark.parametrize("adapter", [pi, prime], ids=["pi", "prime"])
def test_the_models_file_is_in_the_private_home_and_never_a_credential_store(adapter):
    for provider in COVERED:
        where = PurePosixPath(adapter.through_the_proxy(provider)["file"])
        assert not where.is_absolute() and ".." not in where.parts
        assert where.name == "models.json"


@pytest.mark.parametrize("adapter", [pi, prime], ids=["pi", "prime"])
def test_any_other_provider_is_not_covered_and_goes_as_today(adapter):
    for provider in ("google", "fakeprovider", "ollama-cloud", "OpenRouter", "", "openrouter/x", "azure"):
        assert adapter.through_the_proxy(provider) is None, provider


def test_a_variable_the_harness_takes_before_the_key_is_named_so_the_run_can_go_as_today():
    """Pi reads `ANTHROPIC_AUTH_TOKEN`, then `ANTHROPIC_OAUTH_TOKEN`, before `ANTHROPIC_API_KEY` (its
    `providers/anthropic.ts`); Prime reads `ANTHROPIC_OAUTH_TOKEN` first (MEASURE-P.md). Set, the harness sends
    that and not the pass, and the proxy would refuse it: the run goes as today instead."""
    assert pi.through_the_proxy("anthropic")["taken_first"] == ["ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_OAUTH_TOKEN"]
    assert prime.through_the_proxy("anthropic")["taken_first"] == ["ANTHROPIC_OAUTH_TOKEN"]
    for adapter in (pi, prime):
        assert adapter.through_the_proxy("openrouter")["taken_first"] == []
        assert adapter.through_the_proxy("openai")["taken_first"] == []


# OpenCode carries the provider's address by VARIABLE, not in a models file (the image round's fact 1, measured
# again against the real 2.1.3 on 2026-10-31: docs/reviews/image-round-2026-10-31/MEASURE-P.md). The founder's
# 2 A of 2026-10-30: "the OpenCode proxy way for the Kimi coding plan, measured and never trusted ... the harness
# version the proxy way was measured on is recorded with it ... Other providers one at a time, each with a real run."
OPENCODE_KEYS = {"variable", "upstream", "header", "prefix", "path", "environment", "taken_first", "measured_on"}


def test_opencode_points_the_kimi_coding_plan_at_the_proxy_by_a_variable():
    way = opencode.through_the_proxy("kimi-code-plan-global")
    assert set(way) == OPENCODE_KEYS, "a way by variable has no models file"
    assert (way["variable"], way["upstream"], way["header"], way["prefix"], way["path"]) == \
        ("KIMI_API_KEY", "https://api.kimi.ai", "Authorization", "Bearer ", "/coding/v1")
    assert proxy._origin(way["upstream"])[0], "the upstream is not an https origin"
    assert way["taken_first"] == []
    assert way["measured_on"] == "2.1.3"
    assert set(way["environment"]) == {"OPENCODE_CONFIG_CONTENT"}


def test_opencode_points_ollama_cloud_at_the_proxy_by_a_variable():
    """The second provider, one at a time (2 A of 2026-10-30; ROU-204). Its shape, read 2026-11-02 in the public
    model catalogue OpenCode reads (`ollama-cloud`: `env` OLLAMA_API_KEY, `api` https://ollama.com/v1, the
    OpenAI-compatible SDK, as Kimi's) and measured against the real 2.1.3 the way Kimi's was
    (docs/reviews/setup-round-2026-11-02/MEASURE-O.md)."""
    way = opencode.through_the_proxy("ollama-cloud")
    assert set(way) == OPENCODE_KEYS, "a way by variable has no models file"
    assert (way["variable"], way["upstream"], way["header"], way["prefix"], way["path"]) == \
        ("OLLAMA_API_KEY", "https://ollama.com", "Authorization", "Bearer ", "/v1")
    assert proxy._origin(way["upstream"])[0], "the upstream is not an https origin"
    assert way["taken_first"] == []
    assert way["measured_on"] == "2.1.3"
    assert set(way["environment"]) == {"OPENCODE_CONFIG_CONTENT"}


@pytest.mark.parametrize("provider, path", [("kimi-code-plan-global", "/coding/v1"), ("ollama-cloud", "/v1")])
def test_opencodes_inline_settings_set_that_providers_address_and_nothing_else(provider, path):
    """As 1 A of 2026-10-19 says of a models file: the address only, never a key; OpenCode keeps its own models
    and its login rules. The spelling 2.1.3 took inline with `--standalone` (fact 1)."""
    way = opencode.through_the_proxy(provider)
    given = way["environment"]["OPENCODE_CONFIG_CONTENT"](ADDRESS + way["path"])
    assert json.loads(given) == {"provider": {provider: {"options": {"baseURL": ADDRESS + path}}}}


def test_opencode_covers_no_other_provider_until_one_is_measured():
    for provider in ("openrouter", "anthropic", "openai", "moonshotai", "kimi-for-coding", "ollama", "Ollama-Cloud",
                     "ollama-cloud/kimi-k3", "opencode", "Kimi-Code-Plan-Global", "", "kimi-code-plan-global/k3"):
        assert opencode.through_the_proxy(provider) is None, provider


def test_the_contract_names_the_way_by_variable_and_the_version_it_was_measured_on():
    told = harnesses.__doc__.split("through_the_proxy(provider)", 1)[1].split("no_sandbox_answer", 1)[0]
    assert '"environment"' in told and '"measured_on"' in told


def test_the_contract_names_the_optional_function():
    text = harnesses.__doc__
    assert "through_the_proxy(provider)" in text and "OPTIONAL" in text.split("through_the_proxy(provider)", 1)[1][:40]
