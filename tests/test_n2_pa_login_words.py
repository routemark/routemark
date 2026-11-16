"""SHEET 4 of the night of 2026-10-18, the founder's "A": words only. On OpenCode 2.0 a login reaches a
sandboxed delegate as the provider's environment variable the user exports. No mechanism.

What is true (docs/reviews/night-2026-10-18/MEASURE-PA-2.md, question 4): the delegate is given the
environment Routemark runs in, less `GIT_*` and `OLDPWD` (`delegate._started_in`, and through the launcher the
asking command's own environment), and inside the sandbox `opencode auth list` shows a provider's exported
variable as "environment". The sentences name no file: a harness's credential store is never named (SETUP-2).
"""
from __future__ import annotations

from routemark import skills

OPENCODE = skills.packaged_dir() / "routemark-opencode" / "SKILL.md"
REFERENCE = skills.packaged_dir() / "routemark" / "REFERENCE.md"

SKILL_LOGIN = ("On 2.0 the sandboxed delegate runs with none of the user's saved logins, and Routemark says so "
               "when the run starts. A login reaches it as the provider's environment variable the user exports "
               "themselves (`OLLAMA_API_KEY`, `MOONSHOT_API_KEY`, `OPENCODE_API_KEY`, ...): the delegate is given "
               "the environment Routemark runs in, and `opencode auth list` shows such a login as \"environment\". "
               "Without one, a model that needs a login fails as not logged in.")
# Reworded by the proxy round (ROU-186, track W, 2026-10-19): the sandbox sitting's 1 A and 3 A and the proxy
# design's 2 A and 3 A (`tests/test_proxy_w_words.py`); qualified in its fix pass (the triage's 4).
REFERENCE_LOGIN = ("**A login reaches a sandboxed delegate as an environment variable.** A harness whose own "
                   "commands name no login file (Pi, Prime and OpenCode 2.0 are such harnesses) runs sandboxed with "
                   "none of the user's saved logins, and Routemark says so when the run starts. So on those a "
                   "delegate paid by a subscription login runs on open projects only (an OpenCode 1.x is given the "
                   "login file it names), and on a sandboxed project the way is an API key: a provider's environment "
                   "variable the user exports themselves (`OPENROUTER_API_KEY`, "
                   "`MOONSHOT_API_KEY`, `OPENCODE_API_KEY`, ...) still reaches it, since the delegate is given the "
                   "environment Routemark runs in. For OpenRouter, Anthropic and OpenAI on Pi or Prime, the key "
                   "itself stays outside: the delegate's variable holds a stand-in made for the run, and Routemark's "
                   "proxy puts the real key on the delegate's requests to that provider alone. A subscription's "
                   "token the user exports as a variable (`ANTHROPIC_OAUTH_TOKEN`, and for Pi also "
                   "`ANTHROPIC_AUTH_TOKEN`) does reach a sandboxed Pi or Prime, which takes it before an Anthropic "
                   "key: with one set, the proxy is not used, both are inside the sandbox, and Routemark says so when "
                   "the run starts. Any other provider's "
                   "key, and anything else the user exports (a `GITHUB_TOKEN`, cloud credentials), is inside the "
                   "sandbox, where the delegate can read it. Pi and Prime are the sandboxed harnesses: OpenCode 2.0 "
                   "runs on open projects only, because its server listens on a port, which the sandbox does not "
                   "allow (`routemark-opencode`, \"Inside a sandbox\").")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _opencode_sandbox_section() -> str:
    return _flat(OPENCODE.read_text().split("## Inside a sandbox", 1)[1].split("\n## ", 1)[0])


def _reference_1a() -> str:
    return _flat(REFERENCE.read_text().split("### 1a. What a sandboxed project fences", 1)[1]
                 .split("**The `readable` list**", 1)[0])


def test_the_opencode_skill_says_a_login_reaches_a_sandboxed_2_0_delegate_as_an_exported_variable():
    section = _opencode_sandbox_section()
    assert section.count(SKILL_LOGIN) == 1, section
    assert "Routemark says so when the run starts, and a model that needs a login fails as" not in section, (
        "the old sentence is still there beside the new one")


def test_reference_says_it_in_its_sandbox_section():
    assert _reference_1a().count(REFERENCE_LOGIN) == 1


def test_the_login_sentences_name_no_file():
    for sentence in (SKILL_LOGIN, REFERENCE_LOGIN):
        assert ".json" not in sentence and "/" not in sentence, sentence
