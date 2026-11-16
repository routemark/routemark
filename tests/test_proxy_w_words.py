"""The words of the proxy round (ROU-186, track W, 2026-10-19). Words only: the README, the shipped skills
and `sandbox.what_is_said` (the public pages: `test_proxy_w_pages.py`).

The founder's decisions they say, in his words (`docs/requirements.md`, "Founder answers, 2026-10-19"):

- the sandbox sitting's 1: "A: said as open-only, one sentence in the README's limits line and in each harness
  skill; API keys are the sandboxed path. SETUP-2 is not reopened" (a delegate paid by a subscription login);
- the sandbox sitting's 3: "A: open-only until OpenCode offers a way without a listener; the README and the
  OpenCode skill say so and name Pi and Prime as the sandboxed harnesses";
- the proxy design's 2: "A: OpenRouter, Anthropic and OpenAI; any other provider runs as today, with the key
  inside the sandbox, and one line says so", and its 3: "A: left as today, and the same line says so" (another
  provider's key, a `GITHUB_TOKEN`, cloud credentials);
- the Pi sheet's 9: "A, reworded next round": "the harness's own files (its settings, its code)" in place of "the
  harness's own settings", and the skills sentence made per harness;
- the Pi sheet's 10: "A, the fixed line stands": verified, not changed (`test_opencode_2.py` pins the line).

Qualified in the fix pass (the triage's 4, the founder's A of 2026-10-19), so each sentence is true of every path,
with no new rule: an OpenCode 1.x is given the login file it names (`harnesses/opencode.py`), and a subscription's
token exported as a variable reaches a sandboxed Pi or Prime, which takes it before an Anthropic key, so the proxy
is then not used (`taken_first` in `harnesses/pi.py` and `harnesses/prime.py`; MEASURE-P.md and WORDS-P.md case d,
both in `docs/reviews/proxy-round-2026-10-19/`).

What the proxy does, as the design says (`docs/proxy-design-2026-10-19.md`): on a sandboxed project, a delegate
run on Pi or Prime whose provider is OpenRouter, Anthropic or OpenAI, with that provider's key exported, is given
a stand-in in place of the key; the key stays outside the sandbox and Routemark's proxy puts it on the request
only toward that provider. Any other provider, OpenCode, or any other key exported: inside, as before.
"""
from __future__ import annotations

from pathlib import Path

from routemark import sandbox, skills

SHIPPED = skills.packaged_dir()
PI = SHIPPED / "routemark-pi" / "SKILL.md"
PRIME = SHIPPED / "routemark-prime" / "SKILL.md"
OPENCODE = SHIPPED / "routemark-opencode" / "SKILL.md"
SETUP = SHIPPED / "routemark-setup" / "SKILL.md"
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"
REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"

# The sandbox sitting's 1, one sentence in each harness skill.
SUBSCRIPTION_IN = {
    PI: ("A delegate paid by a subscription login (a plan's browser sign-in through Pi's `/login`) runs on open "
         "projects only: on a sandboxed project the way is an API key."),
    PRIME: ("A delegate paid by a subscription login (a plan's browser sign-in through Prime's `/login`) runs on "
            "open projects only: on a sandboxed project the way is an API key."),
    OPENCODE: ("On 2.0 a delegate paid by a subscription login (a plan's browser sign-in through `opencode auth "
               "login`) runs on open projects only, as every 2.0 delegate does; an OpenCode 1.x is given the login "
               "file it names (below), a subscription's included."),
}
# The fix pass's qualifiers: a subscription's token exported as a variable reaches a sandboxed Pi or Prime, which
# takes it before an Anthropic key, and the proxy is then not used.
TOKEN_IN = {
    PI: ("A subscription's token the user exports as a variable (`ANTHROPIC_OAUTH_TOKEN` or `ANTHROPIC_AUTH_TOKEN`) "
         "does reach a sandboxed delegate, where it can read it.",
         "Pi takes either of those two tokens before `ANTHROPIC_API_KEY`: with one set, the proxy is not used and "
         "the key is inside the sandbox too."),
    PRIME: ("A subscription's token the user exports as a variable (`ANTHROPIC_OAUTH_TOKEN`) does reach a sandboxed "
            "delegate, where it can read it.",
            "Prime takes that token before `ANTHROPIC_API_KEY`: with it set, the proxy is not used and the key is "
            "inside the sandbox too."),
}
# The same, said once wherever a sentence names both harnesses.
TOKEN_FOR_BOTH = ("A subscription's token {who} export{s} as a variable (`ANTHROPIC_OAUTH_TOKEN`, and for Pi also "
                  "`ANTHROPIC_AUTH_TOKEN`) does reach a sandboxed Pi or Prime, which takes it before an Anthropic key: "
                  "with one set, the proxy is not used, both are inside the sandbox, and Routemark says so when the "
                  "run starts.")
# The proxy, as Pi's and Prime's skills say it where they say how a key reaches a sandboxed delegate.
PROXY_IN_A_HARNESS_SKILL = (
    "For OpenRouter, Anthropic and OpenAI the key itself stays outside the sandbox: the delegate's variable holds a "
    "stand-in made for the run, which works nowhere else",
    "Routemark's proxy, outside the sandbox, puts the real key on the delegate's requests as they leave, toward "
    "that provider alone.",
    "Any other provider's key, and anything else the user exports (a `GITHUB_TOKEN`, cloud credentials), is inside "
    "the sandbox, where the delegate can read it.",
    "Where a run's key stays inside, Routemark says so when the run starts.",
)


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(path, heading: str) -> str:
    text = path.read_text()
    assert "\n" + heading + "\n" in text, f"{path.parent.name} has no section {heading!r}"
    return _flat(text.split("\n" + heading + "\n", 1)[1].split("\n## ", 1)[0])


# --- 1. sandbox.what_is_said: the Pi sheet's item 9 ------------------------------------------------------


PI_SHAPED = {"login": [], "settings": ["/u/.pi/agent/install", "/u/.pi/agent/settings.json", "/u/.pi/agent/skills",
                                       "/u/.local/share/pi-node"]}


def test_the_short_line_calls_the_harnesss_files_its_settings_and_its_code():
    without = sandbox.what_is_said({"h": {"login": [], "settings": ["/s", "/c"]}}, starting="h")[0]
    with_one = sandbox.what_is_said({"h": {"login": ["/l"], "settings": ["/s"]}}, starting="h")[0]
    assert "It can read the harness's own files (its settings, its code) at /s, /c" in without, without
    assert "It can read the harness's own login and files (its settings, its code) at /l, /s" in with_one, with_one
    for line in (without, with_one):
        assert "own settings (" not in line and "login and settings" not in line, line


def test_the_short_line_says_your_instructions_and_skills_reach_it_only_through_the_files_it_names():
    """Pi's own `skills` are linked in (`harnesses/pi.py`, `inside_a_sandbox`), so "runs without your global
    instructions and skills" was untrue for Pi. The sentence is true for every harness by construction: what of
    the user's reaches the delegate is what the harness's own answer names on the same line."""
    line = sandbox.what_is_said({"pi": PI_SHAPED}, starting="pi")[0]
    assert "runs without your global instructions and skills" not in line, line
    assert ("It runs in a private home, so your global instructions and skills reach it only where they are in "
            "the files named above, and a login that renews its own token cannot save the new one from inside."
            ) in line, line
    assert "/u/.pi/agent/skills" in line, "the skills folder a harness is given is named on the same line"


def test_the_long_explanation_says_the_same_two_things():
    said = sandbox.what_is_said({"pi": PI_SHAPED, "other": {"login": ["/l"], "settings": ["/s"]}})
    text = " ".join(said)
    assert ("- It CAN read the harness's own files (its settings, its code), and for some harnesses its login, "
            "because the harness needs them to start and to call a provider.") in said[3], said[3]
    assert "login and settings files" not in text
    assert ("- The harness runs in a private home, so your global instructions and skills reach it only where "
            "they are among the harness's own files above, and a login that renews its own token cannot save "
            "the new one from inside.") in said, said
    assert "without your global instructions and skills" not in text


# --- 2. the README ---------------------------------------------------------------------------------------


def test_the_readme_limits_name_pi_and_prime_as_the_sandboxed_harnesses_and_opencode_2_as_open_only():
    text = _flat(README.read_text())
    assert "All three run on open and sandboxed projects" not in text
    assert "All three run on open projects; Pi and Prime are the sandboxed harnesses." in text
    # The setup round's track C (2026-11-02, `docs/reviews/setup-round-2026-11-02/WORDS-C.md`): since 0.1.0b52
    # OpenCode 2 runs on image projects too, so "open projects only" is said of the sandbox alone; his 3 A of
    # 2026-10-19 (open-only on a sandboxed project until OpenCode offers a way without a listener) is unchanged.
    assert ("OpenCode 2.0 runs on open projects and, in a container, on image projects; on a sandboxed project it "
            "does not, until OpenCode offers a way to run without listening on a port, which the sandbox does not "
            "allow (an older OpenCode 1.x still runs sandboxed).") in text


def test_the_readme_limits_say_a_subscription_login_is_open_only_and_where_a_key_is():
    text = _flat(README.read_text())
    assert "none of your saved logins unless you export" not in text
    assert ("A delegate paid by a subscription login (a plan you signed in to through the harness) runs on open "
            "projects only, except on an OpenCode 1.x, which is given its saved logins; on a sandboxed project the "
            "way is an API key you export yourself.") in text
    assert TOKEN_FOR_BOTH.format(who="you", s="") in text
    assert ("For OpenRouter, Anthropic and OpenAI on Pi or Prime, that key stays outside the sandbox: the delegate "
            "is given a stand-in, and Routemark puts your key on the delegate's requests to that provider "
            "alone.") in text
    assert ("Any other provider's key, and anything else you export (a `GITHUB_TOKEN`, cloud credentials), is "
            "inside the sandbox, where the delegate can read it.") in text


def test_the_readme_no_longer_says_routemark_is_never_between_a_harness_and_its_provider():
    text = _flat(README.read_text())
    # "sandboxed or image" since the setup round's track C (2026-11-02): the Kimi coding plan's key is carried
    # by the proxy on an image project too (0.1.0b52).
    assert ("Your delegate's harness talks to its own provider under its own login, except that on a sandboxed or "
            "image project an API key you exported can be put on its calls by Routemark's proxy on your machine (The "
            "honest limits).") in text


# --- 3. the harness skills -------------------------------------------------------------------------------


def test_each_harness_skill_says_a_subscription_login_is_for_open_projects_only():
    for path, sentence in SUBSCRIPTION_IN.items():
        assert _flat(path.read_text()).count(sentence) == 1, path.parent.name


def test_pi_and_prime_say_an_exported_subscription_token_reaches_the_delegate_and_the_proxy_is_then_not_used():
    for path, heading in ((PI, "## Inside a sandbox"), (PRIME, "## On a sandboxed project")):
        section = _section(path, heading)
        for words in TOKEN_IN[path]:
            assert section.count(words) == 1, (path.parent.name, words)


def test_pi_and_prime_say_where_the_key_is_inside_a_sandbox():
    for path, heading in ((PI, "## Inside a sandbox"), (PRIME, "## On a sandboxed project")):
        section = _section(path, heading)
        for words in PROXY_IN_A_HARNESS_SKILL:
            assert words in section, (path.parent.name, words)
        assert "`models.json` of its own" in section and "never a key" in section, path.parent.name


def test_pi_no_longer_says_every_model_call_goes_straight_to_the_provider():
    section = _section(PI, "## Inside a sandbox")
    assert ("its model calls go straight to the provider, or through Routemark's proxy on this machine where "
            "Routemark keeps the key outside (below)") in section


def test_the_opencode_skill_says_2_0_is_open_only_and_names_pi_and_prime():
    section = _section(OPENCODE, "## Inside a sandbox")
    # The setup round's join (2026-11-02, track C's words): the image named beside the sandbox.
    assert ("**Pi and Prime are the harnesses that run on sandboxed projects. OpenCode 2.0 runs on open projects "
            "and, in a container, on image projects; on a sandboxed project it does not, until OpenCode offers a "
            "way to run without a listener**") in section
    assert "offer the user Pi or Prime (`routemark-pi`, `routemark-prime`)" in section
    # The image round (2026-10-31, the founder's 2 A of 2026-10-30): the proxy carries the Kimi coding plan's key on
    # OpenCode too; the old line is pinned gone in `test_image_w_words.py`. Ollama Cloud beside it: the setup round's
    # track B (ROU-204), `test_setup_b_ollama_words.py`.
    assert ("Routemark's proxy keeps an exported key outside the fence for the Kimi coding plan and Ollama Cloud on "
            "OpenCode (`KIMI_API_KEY`, `OLLAMA_API_KEY`, \"Inside an image\" below), as it does for OpenRouter, "
            "Anthropic and OpenAI on Pi and Prime; any other provider's key is given to a sandboxed OpenCode delegate "
            "itself, where it can read it.") in section


# --- 4. the other places that say how a sandboxed delegate is paid for -----------------------------------


def test_setup_recommends_pi_and_prime_for_a_sandboxed_project():
    section = _section(SETUP, "## Recommend one")
    assert "OpenCode, Prime and Pi run on **open projects** and on sandboxed ones" not in section
    # The setup round (ROU-202, 2026-11-02): brought level with the OpenCode skill, the image named. Its fix pass
    # (TRIAGE.md A3, 2026-11-03): the measured versions said, as the OpenCode skill says them.
    assert ("OpenCode, Prime and Pi run on **open projects**; Pi and Prime are the harnesses that run on sandboxed "
            "ones. OpenCode 2 does not run sandboxed (measured on 2.0.31 and 2.1.3, 2026-10-17 and 2026-10-31: its "
            "`--standalone` server's bind was refused and the run did no work): it starts a server that listens on a "
            "port, which the sandbox does not allow. It runs on open projects and, in a container, on image "
            "projects.") in section
    assert ("Inside the sandbox a delegate has none of the user's saved logins: a delegate paid by a subscription "
            "login runs on open projects only (an OpenCode 1.x excepted, which is given the login file it names), "
            "and the sandboxed way is an API key the user exports themselves as the provider's environment variable "
            "(each harness skill says which, and where the key then is). A subscription's token the user exports as "
            "a variable (`ANTHROPIC_OAUTH_TOKEN`) does reach a sandboxed Pi or Prime, inside the sandbox.") in section


def test_setup_says_the_two_ways_to_pay_differ_on_a_sandboxed_project():
    section = _section(SETUP, "## Help the user choose how to pay")
    # The setup round's join (2026-11-02): track C's image clause and track B's two OpenCode providers (ROU-204).
    assert ("On a sandboxed project the two ways are not equal: a subscription login runs on open projects only "
            "(an OpenCode 1.x excepted, which is given the login file it names); on an image project no login goes "
            "in at all; and the sandboxed way is an API key the user exports themselves as the provider's "
            "environment variable, in the shell they start their Controller from.") in section
    assert ("For OpenRouter, Anthropic and OpenAI on Pi or Prime, and for the Kimi coding plan and Ollama Cloud on "
            "OpenCode (`routemark-opencode`), Routemark's proxy then keeps that key outside the sandbox or the "
            "container and puts it on the delegate's requests to that provider alone: the one place Routemark "
            "carries a key's value, and it never writes it anywhere.") in section  # no "(SETUP-2)": ROU-190, his yes
    assert TOKEN_FOR_BOTH.format(who="the user", s="s") in section


def test_reference_says_it_in_its_sandbox_section_and_its_list_of_harnesses():
    text = _flat(REFERENCE.read_text())
    assert "two shipped delegate harnesses" not in text
    assert ("three shipped delegate harnesses: Pi and Prime, which run on open and sandboxed projects, and "
            "OpenCode, which runs on open projects and, up to 1.x, on sandboxed ones: 2.0 runs on open projects "
            "only until OpenCode offers a way to run without listening on a port.") in text
    assert "A subscription login pays for a delegate on open projects only;" not in text
    assert ("A subscription login pays for a delegate on open projects only, an OpenCode 1.x's excepted; a sandboxed "
            "project's delegate is paid with an API key, or with a subscription's token the user exports as a "
            "variable, which is then inside the sandbox (`routemark-setup`, \"Help the user choose how to pay\")."
            ) in text
