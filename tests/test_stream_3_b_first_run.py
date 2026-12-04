"""Track B of the stream 3 build (2026-10-09, ROU-110; SETUP-2, INST-4): a first run with nothing to buy.

Two shipped sentences said a provider is needed before anything can be delegated, and `routemark
discover` on a machine with no login names the provider `opencode`, whose hosted models need none
(checked in a scratch home on 2026-10-09). The founder agreed, in these words and no others
(`docs/requirements.md`, "The words he agreed for the first run with nothing to buy"), to say so in
three places: the recommendations file's providers section, the setup skill's "Help the user choose
how to pay", and the quickstart's section 3. These pin each wording as it was agreed and pin that the
untrue sentence is gone. Whitespace is joined on both sides, so a line wrap is not a difference.
"""

from __future__ import annotations

from pathlib import Path

from routemark import skills

SHIPPED = skills.packaged_dir()
RECOMMENDATIONS = SHIPPED / "routemark" / "RECOMMENDATIONS.md"
SETUP = SHIPPED / "routemark-setup" / "SKILL.md"
QUICKSTART = Path(__file__).resolve().parents[1] / "docs" / "quickstart.md"


def _flat(path) -> str:
    return " ".join(path.read_text().split())


def _section(text: str, heading: str, next_heading: str) -> str:
    return text.split(heading, 1)[1].split(next_heading, 1)[0]


# --- 1. the recommendations file's providers section ----------------------------------------------

UNTRUE_IN_RECOMMENDATIONS = "If there is none, the user needs one before anything can be delegated."
NEW_IN_RECOMMENDATIONS = ("If there is none, look at the providers in the harness's own list before sending "
                          "the user to buy anything.")
FIFTH_WAY = ("**A harness's own hosted models that need no login**, where it has them. On 2026-10-09 "
             "OpenCode 1.18.35 listed eleven under its own provider, `opencode`; `routemark discover "
             "--models opencode` shows what it lists today. Nothing to buy and nothing to log in to, so it "
             "is the quickest way to see one delegation through. It is a way to try Routemark, not a "
             "recommendation for real work: which models are offered changes, one can be slow, and what "
             "its provider keeps of the code it is sent is the provider's to say. Tell the user that "
             "before the first run, and let them choose.")


def test_recommendations_no_longer_says_the_user_needs_a_provider_before_anything_can_be_delegated():
    text = _flat(RECOMMENDATIONS)
    assert "needs one before anything can be delegated" not in text
    assert UNTRUE_IN_RECOMMENDATIONS not in text
    assert NEW_IN_RECOMMENDATIONS in text


def test_recommendations_keeps_the_sentences_around_the_one_it_replaced():
    text = _flat(RECOMMENDATIONS)
    # The skills audit of 2026-10-15 (row 23, his yes): `discover` reads no login; it lists the providers the
    # harness's own model list names (`cli._discover`), and `routemark try` settles a login.
    assert ("`routemark discover` lists the providers each harness's own model list names; whether the user is "
            "logged in to one is the harness's to say (`routemark try` settles it). "
            f"{NEW_IN_RECOMMENDATIONS} Ask first whether they already have an account somewhere; if they "
            "do, start there.") in text


def test_recommendations_lists_the_hosted_models_that_need_no_login_as_a_fifth_way():
    text = _flat(RECOMMENDATIONS)
    assert f"- {FIFTH_WAY}" in text
    # Added to the list, after the four that were there, and before the paragraph that follows the list.
    ways = [text.index(start) for start in (
        "- **Models run on the user's own machine**", "- **One account that reaches many models",
        "- **A model maker's or lab's own service**", "- **A subscription the user already pays for**",
        f"- {FIFTH_WAY}")]
    assert ways == sorted(ways)
    assert text.index(f"- {FIFTH_WAY}") < text.index("Whether a harness supports a given provider")


def test_recommendations_providers_list_has_five_ways():
    raw = RECOMMENDATIONS.read_text()
    providers = _section(raw, "## Getting access to models: providers", "\n## ")
    assert sum(1 for line in providers.splitlines() if line.startswith("- **")) == 5


# --- 2. the setup skill's "Help the user choose how to pay" ---------------------------------------

UNTRUE_IN_SETUP = "the user needs one first"
SETUP_PARAGRAPH = ("If `routemark discover` shows the harness logged in to no provider, ask whether they "
                   "already have an account or a subscription somewhere. If they do not, say the two ways "
                   "forward and let them choose: get access to a provider, or first see one delegation "
                   "through on a hosted model that needs no login, where the harness lists one. Say what "
                   "the second means: nothing to pay, a model that may be slow or weak, and code sent to a "
                   "provider whose terms they have not read.")


def test_setup_skill_no_longer_says_the_user_needs_a_provider_first():
    text = _flat(SETUP)
    assert UNTRUE_IN_SETUP not in text
    assert "logged in to no provider, the user" not in text


def test_setup_skill_says_the_two_ways_forward_in_the_agreed_words():
    section = " ".join(_section(SETUP.read_text(), "## Help the user choose how to pay", "\n## ").split())
    assert SETUP_PARAGRAPH in section


def test_setup_skill_keeps_the_rest_of_the_section_as_it_was():
    section = " ".join(_section(SETUP.read_text(), "## Help the user choose how to pay", "\n## ").split())
    assert section.index(SETUP_PARAGRAPH) < section.index(
        "the providers section of `RECOMMENDATIONS.md` (beside the `routemark` skill) lists common ways to "
        "get access by kind")
    assert ("Say what each would mean for them, in cost and in where their code goes, and let them choose; "
            "anything not listed can be looked up with their yes") in section
    assert "That list is a fact, not a gate" in section


# --- 3. the quickstart's section 3 ----------------------------------------------------------------

# Reworded on his "Yes, both parts" of 2026-12-04 UTC (`docs/reviews/pre-pilot-2026-12-02/WORDS-7B.md`): the
# page's commands name Pi now, so `opencode` in the two variables alone would run Pi with OpenCode's provider.
QUICKSTART_PARAGRAPH = ("**No plan yet?** OpenCode, another harness Routemark ships a skill for, lists a few "
                        "hosted models that need no login. With OpenCode installed, `routemark discover "
                        "--models opencode` names them. Put `opencode` in `--harness` and in `PROVIDER`, and "
                        "one of those names in `MODEL`, to see a first delegation through with nothing to "
                        "buy. They change, they can be slow, and your code goes to their provider, so move "
                        "to the plan you mean to use before real work.")
USE_YOUR_OWN = "Use your own provider and model there and below"


def test_quickstart_section_3_says_what_to_do_with_no_plan_in_the_agreed_words():
    section = " ".join(_section(QUICKSTART.read_text(), "## 3. Get a delegate onto the machine",
                                "\n## 4. ").split())
    assert QUICKSTART_PARAGRAPH in section


def test_quickstart_puts_the_no_plan_paragraph_before_the_line_that_says_to_use_your_own():
    text = QUICKSTART.read_text()
    assert text.index("**No plan yet?**") < text.index(USE_YOUR_OWN)
    assert text.count("**No plan yet?**") == 1
    # A paragraph of its own: it starts a line, and a blank line separates it from what follows.
    paragraph = text[text.index("**No plan yet?**"):text.index(USE_YOUR_OWN)]
    assert text[text.index("**No plan yet?**") - 2:text.index("**No plan yet?**")] == "\n\n"
    assert paragraph.endswith("\n\n")
    # And after the `routemark try` line it follows, so the two variables it names are still BELOW it.
    assert text.index("routemark try --harness pi") < text.index("**No plan yet?**")
    assert text.index("**No plan yet?**") < text.index("PROVIDER=kimi-coding\n")
    assert text.index("**No plan yet?**") < text.index("MODEL=k3.1-pro\n")


def test_quickstart_keeps_the_line_about_using_your_own_provider_and_model():
    assert (f"{USE_YOUR_OWN}. `discover --models` names the provider once, then prints each model the way "
            "`--model` takes it (`k3.1-pro`), and ends with a `routemark try` line filled in for the first "
            "model on its list. Carry them in two variables:") in _flat(QUICKSTART)
