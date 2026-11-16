"""SETUP-7, DECIDE-6, FIX-5: the research skills, DRAFTED as skill text (the founder, 2026-09-23).

Skill text only. Nothing in `src/` changes for them: each is research the
Controller does with the user's permission, and Routemark could only record
what the user could tell the Controller in a sentence (the 1b shape test), so
there is nothing for Routemark to enforce. The charter's proof of these is a
Controller doing the research for real, which calls a provider and waits for
the founder; these tests pin only that the text is there and says the things
the requirements and the charter ask of it:

- permission first, and the cost said before the research starts;
- nothing installed and no preference changed by the Controller alone;
- what is found is advice or a proposed diagnosis, never a permission, a
  refusal, a schedule Routemark keeps, or a new FIX-2 category.

That every shipped skill still passes `routemark skills check` is tested once
for all of them in tests/test_skills.py.
"""

from __future__ import annotations

from routemark import skills


def _skill(name: str) -> str:
    return (skills.packaged_dir() / name / "SKILL.md").read_text()


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(text: str, heading: str) -> str:
    """The text under `heading` up to the next heading of the same or a higher level."""
    assert heading in text, f"no section {heading!r}"
    level = heading.split(" ", 1)[0]
    after = text.split(heading, 1)[1]
    ends = [after.find("\n" + "#" * n + " ") for n in range(1, len(level) + 1)]
    ends = [e for e in ends if e != -1]
    return _flat(after[: min(ends)] if ends else after)


# --- SETUP-7: taking on a harness Routemark has never met ---------------------

SETUP_7 = "## When the harness is one Routemark has never met"


def test_setup_says_how_an_unknown_harness_is_taken_on():
    section = _section(_skill("routemark-setup"), SETUP_7)
    for said in ("permission", "before you start", "your own tokens",
                 "documentation", "repository",
                 "REPORT.md", "SKILL.md", "skills/own/",
                 "routemark-opencode", "routemark-prime", "routemark-pi",
                 "routemark-skill-building", "routemark-skill-review",
                 "routemark skills check", "never installs",
                 "adapter"):
        assert said in section, f"the SETUP-7 section does not say {said!r}"


def test_setup_says_the_method_was_tried_once_for_pi_and_what_it_gave():
    """ROU-38, the founder's 7 A of 2026-10-18: the research skill exercised for real on Pi closes it."""
    section = _section(_skill("routemark-setup"), SETUP_7)
    assert "Nobody has yet taken on a harness this way" not in section
    assert "It has been done once through Routemark, for Pi, on 2026-10-18" in section
    assert "a report and a skill" in section
    assert "did not let Routemark hand work to Pi until the adapter shipped" in section
    assert "a method tried once, not a proven one" in section


def test_setup_no_longer_says_taking_on_a_harness_is_later():
    text = _flat(_skill("routemark-setup"))
    assert "Taking on a harness the user chooses is planned for phase 2" not in text


def test_the_unknown_harness_report_is_kept_for_this_user_and_never_shipped_over():
    section = _section(_skill("routemark-setup"), SETUP_7)
    assert "never opens" in section or "never replaced" in section, (
        "the section does not say an update leaves the user's own report alone (INST-3)")


# --- DECIDE-6: looking for newer options --------------------------------------

DECIDE_6 = "### 2b. Looking for newer options"


def _loop_reference() -> str:
    """F3: section 2b moved from the core into REFERENCE.md beside it."""
    return (skills.packaged_dir() / "routemark" / "REFERENCE.md").read_text()


def test_the_loop_says_how_newer_options_are_looked_for():
    text = _loop_reference()
    section = _section(text, DECIDE_6)
    for said in ("with the user's agreement", "cost", "propose",
                 "never install", "preference", "schedule",
                 "never permits or refuses"):
        assert said in section, f"the DECIDE-6 section does not say {said!r}"


def test_newer_options_sit_after_deciding_and_before_asking():
    text = _loop_reference()
    assert (text.index("## 2. Decide whether to delegate at all")
            < text.index(DECIDE_6)
            < text.index("## 3. Ask before delegating"))


# --- FIX-5: reading the harness's repository for an unknown failure ----------


def _unknown_paragraph() -> str:
    text = _flat(_skill("routemark-fix"))
    start = text.index("- **None of these.**")  # FIX-2 names no cause: the last of the usual ones
    end = text.index("## When it worked here before")
    return text[start:end]


def test_fix_lets_the_controller_read_the_repository_for_an_unknown_failure():
    paragraph = _unknown_paragraph()
    for said in ("repository", "issues", "permission", "cost",
                 "propose", "never a category Routemark records, for there is none"):
        assert said in paragraph, f"the `unknown` paragraph does not say {said!r}"


def test_fix_says_reading_the_repository_is_untried_until_a_real_failure_is_met():
    """The founder's 7 A of 2026-10-18: FIX-5's words say it is untried."""
    assert ("Nobody has yet read a harness's repository this way through Routemark: it waits for a real "
            "failure that nothing else names. Say so.") in _unknown_paragraph()


def test_fix_no_longer_says_reading_the_repository_is_later():
    assert "is phase 2 (FIX-5); in 1a" not in _unknown_paragraph()
