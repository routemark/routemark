"""The night-2 rewrite (ROU-174, 2026-10-18; decision 4 of the skills audit, his "B, not this round" taken up as
a round of its own): measured history moved out of the skills a Controller reads before acting, into
REFERENCE.md's "What was measured, skill by skill" and each harness's REPORT.md, "Moved from the skill: what was
measured", with a one-line pointer left where a rule needs it. A rule moved is not a rule dropped only while the
pointer reaches what it names: these fail when a pointer names a section that is not there.
"""
from __future__ import annotations

import re

from routemark import skills

SHIPPED = skills.packaged_dir()
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _skills() -> list:
    return sorted(SHIPPED.glob("*/SKILL.md"))


def test_every_pointer_to_what_was_measured_names_a_section_of_reference_md():
    headings = set(re.findall(r"^### What was measured: ([a-z-]+)$", REFERENCE.read_text(), re.M))
    named = {}
    for path in _skills():
        for name in re.findall(r'REFERENCE\.md, "What was measured: ([a-z-]+)"', _flat(path.read_text())):
            named.setdefault(name, []).append(path.parent.name)
    assert named, "no skill points at REFERENCE.md's measured sections"
    missing = {name: where for name, where in named.items() if name not in headings}
    assert not missing, f"pointers to sections REFERENCE.md does not have: {missing}"
    # Each section is the skill's own: a skill points only at its own name's section.
    for name, where in named.items():
        assert where == [name] * len(where), (name, where)


def test_every_pointer_to_a_harness_report_names_its_own_reports_section():
    for path in _skills():
        if 'REPORT.md, "Moved from the skill: what was measured"' not in _flat(path.read_text()):
            continue
        report = path.with_name("REPORT.md").read_text()
        assert "\n## Moved from the skill: what was measured\n" in report, path.parent.name


def test_the_sections_the_rewrite_points_at_by_name_are_there():
    fix = _flat((SHIPPED / "routemark-fix" / "SKILL.md").read_text())
    for heading in ("Your mode stops at the delegate", "Your access stops at the delegate"):
        assert f'"{heading}"' in fix
    assert "\n## Your mode stops at the delegate\n" in (SHIPPED / "routemark-claude-code" / "SKILL.md").read_text()
    assert "\n## Your access stops at the delegate\n" in (SHIPPED / "routemark-codex" / "SKILL.md").read_text()
    assert '`routemark-prime`, "Read progress, result and usage"' in fix
    assert "\n## Read progress, result and usage\n" in (SHIPPED / "routemark-prime" / "SKILL.md").read_text()
    setup = _flat((SHIPPED / "routemark-setup" / "SKILL.md").read_text())
    assert "How each is read (when a line counts as absent, when it is written on a task): REFERENCE.md section 13." in setup
    assert "\n## 13. Afterwards\n" in REFERENCE.read_text()
    for controller in ("routemark-claude-code", "routemark-codex"):
        said = _flat((SHIPPED / controller / "SKILL.md").read_text())
        assert 'the loop skill\'s "Waiting, asking, judging and the verdict" says' in said, controller
    assert "\n## Waiting, asking, judging and the verdict\n" in (SHIPPED / "routemark" / "SKILL.md").read_text()


def test_the_measured_sections_say_what_they_hold():
    """Evidence behind a rule the skill still states, and the long form of steps a skill gives in short."""
    text = REFERENCE.read_text()
    section = text.split("\n## What was measured, skill by skill\n", 1)[1]
    assert ("The rule each supports is still in its skill, or in the one a bullet names, with a pointer here "
            "where the rule needs one; where a skill gives steps in short, their long form is here.") in _flat(section)


def test_the_setup_skill_says_what_the_consent_and_the_evaluation_need_in_its_own_words():
    """The fix pass after Codex's review of PD: what `task_text_in_summary` sends, what `name` and `org`
    are, and the evaluation's review-and-learn steps are said in the setup skill, not only behind a pointer
    to REFERENCE.md, which the core says not to read before acting."""
    setup = _flat((SHIPPED / "routemark-setup" / "SKILL.md").read_text())
    assert ("`task_text_in_summary = true` says the project's task text, and its tasks' kinds as written, go "
            "into the summary") in setup
    # Without "(TEAM-1)" since the founder's yes of 2026-10-19 (ROU-190): no line Routemark prints shows it.
    assert "Without it the summary carries no task text and a hash in place of each kind." in setup
    assert "The user adds it, never you: say what it sends and ask." in setup
    assert "gives the project a name that stands in that summary in place of its last folder" in setup
    assert '`org = "northwind"` names the organisation its facts are for' in setup
    evaluation = setup.split("## The evaluation task", 1)[1]
    assert "the delegate's final message against what the task asked it to say" in evaluation
    assert "whether its final message was true, with the harness's version and the model" in evaluation
    assert "(`routemark-<harness>-custom`, made as `routemark-skill-building` says, with the user's yes)" in evaluation
