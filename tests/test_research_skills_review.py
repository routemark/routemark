"""Adversarial review of Track E (SETUP-7, DECIDE-6, FIX-5), 2026-09-23.

Each test here FAILS on the builder's commit 14cafd5 and names one finding.
They pin what the drafted skill text says, or what a user who followed it is
then told; none of them adds a stop, a default or a setting.

Triage (fix/0924-E): the SETUP-3 list was fixed (P2). The other findings are
P3 and PARKED in docs/parking-lot.md; their tests are kept as strict xfails so
the finding stays visible and the mark has to come off when it is fixed.
"""

from __future__ import annotations

import pytest

from routemark import delegate, skills, trial
from routemark.errors import Problem


def _skill(name: str) -> str:
    return (skills.packaged_dir() / name / "SKILL.md").read_text()


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(text: str, heading: str) -> str:
    assert heading in text, f"no section {heading!r}"
    level = heading.split(" ", 1)[0]
    after = text.split(heading, 1)[1]
    ends = [after.find("\n" + "#" * n + " ") for n in range(1, len(level) + 1)]
    ends = [e for e in ends if e != -1]
    return _flat(after[: min(ends)] if ends else after)


SETUP_7 = "## When the harness is one Routemark has never met"

_PARKED = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="P3, parked in docs/parking-lot.md (2026-09-23, overnight Track E review)")


def test_setup7_research_list_is_the_whole_of_setup3_as_it_claims():
    """The section says 'Everything routemark-skill-building lists for a harness
    skill (SETUP-3)' and then lists a subset: SETUP-3 also names reading
    progress, result and USAGE, and REPAIR OR REINSTALL. A report written from
    this list leaves out how the harness reports its tokens."""
    section = _section(_skill("routemark-setup"), SETUP_7)
    for said in ("usage", "reinstall"):
        assert said in section, f"the SETUP-7 list claims to be all of SETUP-3 but omits {said!r}"


@_PARKED
def test_setup7_looks_in_own_for_an_earlier_report_before_paying_for_research():
    """The charter: the report 'is kept and reused on this machine'. The section
    only says the next Controller 'reads it' -- which holds only if it was
    linked into that Controller. Nothing tells the Controller to look in
    skills/own/ for an earlier report BEFORE it states a cost and starts."""
    section = _section(_skill("routemark-setup"), SETUP_7)
    assert section.index("skills/own/") < section.index("Ask permission"), (
        "the section never says to look for an earlier report in skills/own/ before the research")


@_PARKED
def test_setup7_says_in_plain_words_that_work_outside_delegate_lands_in_the_real_repository():
    """The skill written is 'a skill you can follow when they use it', in the
    form of routemark-opencode, whose form includes a headless launch. The
    warning names 'no private copy' but not the consequence the charter's
    guarantee is about: the harness then writes into the user's real
    repository."""
    section = _section(_skill("routemark-setup"), SETUP_7)
    assert "real repository" in section


@_PARKED
def test_the_evaluation_section_says_it_waits_for_a_harness_taken_on_by_research():
    """SETUP-7 says 'the evaluation task below waits'; the evaluation section
    itself still says to offer it whenever a harness is first set up, and its
    `routemark delegate --harness <harness>` then fails for that harness."""
    section = _section(_skill("routemark-setup"), "## The evaluation task")
    assert "never met" in section or "adapter" in section


@_PARKED
def test_routemark_home_is_said_before_it_is_first_used():
    """`<routemark home>` is now first used in the SETUP-7 block; what prints it
    is said only in the evaluation section, further down."""
    text = _skill("routemark-setup")
    assert text.index("`routemark home` prints") < text.index("<routemark home>")


@_PARKED
@pytest.mark.parametrize("adapter", [delegate._adapter, trial._adapter],
                         ids=["delegate", "try"])
def test_a_user_who_followed_setup7_is_not_told_that_adding_a_skill_adds_a_harness(adapter):
    """After SETUP-7 the user HAS a skill for the harness, in skills/own/. Both
    `routemark delegate` and `routemark try` still answer 'Another harness is
    added by adding its skill', which is what they just did."""
    with pytest.raises(Problem) as raised:
        adapter("goose")
    said = f"{raised.value.message} {raised.value.next_action}"
    assert "added by adding its skill" not in said
