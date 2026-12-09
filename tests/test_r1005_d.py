"""Track D of the round of 2026-10-05: what a standing instruction covers. Skill text only.

The founder's decision 4 of 2026-10-03, evening, A (`docs/requirements.md`, "Founder answers"):
"The standing instruction counts. The skills say that when the user has already asked for the
delegation, or said to merge if clean, that is the yes and it is not asked again; the Controller never
says it will ask and then does not; the real choices (git's identity, the model, containment, the
checks) are still asked. Skill text, never a stop."

It comes from the Linux walk (`docs/reviews/linux-walk-2026-10-03/REPORT.md`, learnings 6 and 10):
told "delegate ... and merge it if it is clean", the Controller asked "Go ahead and delegate?" again,
said it would ask before merging, and merged without asking. AUTO-2 already said "unless the user
has told it otherwise"; the skills did not.

These pin the new sentences in the loop skill and the setup skill, word for word, and pin that what
the rule must not loosen is still said: AUTO-4's sentence, unchanged, and step 1's "ask and wait,
even if told to merge" for containment and the checks. The loop skill's size limits are pinned by
`tests/test_loop_skill_size.py`.
"""

from __future__ import annotations

from routemark import skills

LOOP = skills.packaged_dir() / "routemark" / "SKILL.md"
SETUP = skills.packaged_dir() / "routemark-setup" / "SKILL.md"


def _flat(path) -> str:
    return " ".join(path.read_text().split())


# Step 2 since the founder's yes of 2026-12-08 to the words sheet of his seven items (rows 1 and 2): the
# estimate and the user's yes come before the task is written, and the level is asked with the model.
STEP_2 = ("2. Make your estimate (below), tell the user what goes where and why; wait for yes. A yes "
          "already given (they asked for the delegation, or to merge if clean) is the yes: never ask it "
          "again, nor say you will ask and then not. Still asked: git's identity, the model and its "
          "effort level (`--effort`), containment, the checks.")

STEP_6 = "6. On the user's yes, merge with your verdict (below), or `routemark abandon --run <run id>`."

PASS = ("Pass, or pass with findings: tell the user what merges, where, what you accept and why; on "
        "their yes (step 2), give your review on the merge itself, with your own harness and model, "
        "not the delegate's:")

AUTO_4 = ("Waiving a review (`--waive-review`) and clearing a credential finding (`--clear-credential`) "
          "are the user's, in person, at a terminal (AUTO-4): Routemark refuses both from anything else "
          "and prints the command filled in -- hand it over, never running either yourself in a terminal "
          "tool, a pseudo-terminal, or any other terminal you drive.")

SETUP_RULE = ("**A yes the user has already given is the yes.** When the user has already asked for the "
              "delegation, or said to merge if clean, that is the yes, and it is not asked for again: "
              "tell them what goes to which delegate and, after the judgement, what merges (telling is "
              "not asking), but do not ask for either again. Never say you will ask and then not ask. "
              "The real choices are still asked: git's identity (step 2), the model, the containment "
              "(step 3) and the checks (step 4).")


def test_the_loop_skill_step_3_says_a_yes_already_given_is_the_yes():
    assert STEP_2 in _flat(LOOP)


def test_the_loop_skill_step_6_merges_on_the_users_yes_and_no_longer_asks_regardless():
    text = _flat(LOOP)
    assert STEP_6 in text
    assert "6. Ask the user, then merge with your verdict" not in text


def test_the_loop_skill_tells_what_merges_and_merges_on_their_yes():
    text = _flat(LOOP)
    assert PASS in text
    assert "ask the user (what merges, where, what you accept and why)" not in text


def test_the_loop_skill_keeps_auto_4_word_for_word():
    assert AUTO_4 in _flat(LOOP)


def test_the_loop_skill_still_asks_containment_and_the_checks_even_if_told_to_merge():
    # The image round (2026-10-31): a third containment, so the core names none of them here.
    assert ("the containment and the checks are the user's: ask and wait, even if told to merge."
            in _flat(LOOP))


def test_the_setup_skill_says_the_rule_once_before_the_first_delegation():
    text = _flat(SETUP)
    assert text.count(SETUP_RULE) == 1
    # In "Add the project", after the two answers that are the user's and before step 1: the place a
    # Controller reads on its way to the first delegation.
    section = text.split("## Add the project", 1)[1]
    assert section.index("**Two answers here are the user's") < section.index(SETUP_RULE)
    assert section.index(SETUP_RULE) < section.index("1. **Is the project added?**")


def test_the_setup_skill_still_asks_containment_and_the_checks_whatever_the_request_said():
    text = _flat(SETUP)
    assert "This holds **even when the user's request already told you to delegate and merge**" in text
