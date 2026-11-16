"""The words of the Pi round (2026-10-18; SETUP-3, SETUP-4, SKILL-3, POL-3; brief W).

Skill text and the README and public page only. Nothing in `src/routemark/*.py` changes for this file.
It pins what the shipped Pi skill says, written from Pi's own documentation at 1.3.0 before the real
runs of the round (track P owns `routemark-pi/REPORT.md`, where what a run shows goes), and that the
sentences which named two delegate harnesses now name three, Pi on open projects.

The founder's decisions it rests on (`docs/reviews/pi-round-2026-10-18/DESIGN.md`): 0 A, Pi now; 2 A,
Routemark passes neither `--approve` nor `--no-approve`; 4 B, what was passed and the level Pi said it
applied; 6 A, the flag is `--effort`; 7 A, ROU-38 closes on the research skill exercised for real on
Pi, FIX-5 said as untried.
"""

from __future__ import annotations

from pathlib import Path

from routemark import skills

SHIPPED = skills.packaged_dir()
PI = SHIPPED / "routemark-pi" / "SKILL.md"
SETUP = SHIPPED / "routemark-setup" / "SKILL.md"
FIX = SHIPPED / "routemark-fix" / "SKILL.md"
RECOMMENDATIONS = SHIPPED / "routemark" / "RECOMMENDATIONS.md"
BUILDING = SHIPPED / "routemark-skill-building" / "SKILL.md"
REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
SITE = REPO / "site" / "index.html"


def _flat(path) -> str:
    return " ".join(path.read_text().split())


def _section(path, heading: str) -> str:
    text = path.read_text()
    assert "\n" + heading + "\n" in text, f"{path.parent.name} has no section {heading!r}"
    return " ".join(text.split("\n" + heading + "\n", 1)[1].split("\n## ", 1)[0].split())


# --- 1. the Pi skill -----------------------------------------------------------------------------


def test_the_pi_skill_has_the_form_skill_building_requires():
    text = PI.read_text()
    assert text.startswith("---\nname: routemark-pi\ndescription: Use when ")
    after = text.split("\n---\n", 1)[1]
    assert "for the Controller" in " ".join(after.split()[:40]), "the skill does not open by saying who it is for"
    assert " ".join(after.split()).endswith(
        "If `skills/own/` holds `routemark-pi-custom` or `routemark-pi-extension`, read it. It is this machine's "
        "addendum to this skill. It wins on how to do something here; this skill wins on anything that is a "
        "guarantee.")


def test_the_pi_skill_has_the_harness_skills_sections():
    text = PI.read_text()
    # "(a guarantee)" in place of "(SETUP-2 guarantee)" since the founder's yes of 2026-10-19 (ROU-190): no line
    # Routemark prints shows SETUP-2.
    for heading in ("## Install", "## Configure a provider (a guarantee)", "## Launch without interaction",
                    "## Read progress, result and usage", "## Continue a session",
                    "## What can end or stall a run early", "## Diagnose", "## Repair or reinstall",
                    "## What this skill does not do", "## If this machine has added to this skill"):
        assert "\n" + heading + "\n" in text, heading


def test_the_pi_skill_says_every_fact_is_read_at_1_3_0_until_a_run_shows_it():
    text = _flat(PI)
    assert "1.3.0" in text and "2026-10-18" in text
    assert "REPORT.md" in text
    assert "read, not seen" in text.lower() or "read and not seen" in text.lower()


def test_the_pi_skill_says_how_pi_is_installed_and_updated():
    section = _section(PI, "## Install")
    assert "curl -fsSL https://pi.dev/install.sh | sh" in section
    assert "@earendil-works/pi-coding-agent" in section
    assert "Node.js 22.19 or newer" in section
    assert "`pi update`" in section
    assert "pi --version" in section


def test_the_pi_skill_leaves_the_login_at_pis_own_prompt_and_never_prints_a_secret():
    section = _section(PI, "## Configure a provider (a guarantee)")
    assert "`/login`" in section
    assert "pi auth check --provider" in section
    for printing in ("print-api-key", "print-bearer-token", "--credentials", "--api-key"):
        assert f"`{printing}`" in section, printing
    assert "never" in section.lower()


def test_the_pi_skill_says_pi_asks_no_permission_and_has_no_sandbox_of_its_own():
    text = _flat(PI)
    assert "does not ask for approval before every tool call" in text
    assert "no sandbox of its own" in text
    assert "no second gate" in text


def test_the_pi_skill_says_what_project_trust_does_in_a_private_copy():
    text = _flat(PI)
    assert "neither `--approve` nor `--no-approve`" in text
    assert "`.pi/`" in text
    assert "`AGENTS.md` and `CLAUDE.md` load regardless" in text
    assert "`defaultProjectTrust`" in text  # the user's own setting that would load it anyway


def test_the_pi_skill_says_how_the_level_reaches_pi_and_what_is_recorded():
    text = _flat(PI)
    assert "`--effort`" in text and "`--thinking`" in text
    for level in ("off", "minimal", "low", "medium", "high", "xhigh", "max"):
        assert f"`{level}`" in text, level
    assert "clamped to the model's capabilities" in text
    assert "`thinking_level_changed`" in text
    assert "`effort_applied`" in text


def test_the_pi_skill_names_pis_own_switches_as_the_users():
    text = _flat(PI)
    for switch in ("PI_OFFLINE", "PI_SKIP_VERSION_CHECK", "PI_TELEMETRY"):
        assert f"`{switch}`" in text, switch


def test_the_pi_skill_says_a_failed_run_exits_0_in_json_mode():
    text = _flat(PI)
    assert "exit code stays 0" in text or "exits 0" in text
    assert "`agent_settled`" in text


def test_the_pi_skill_tells_the_controller_what_to_do_about_a_skill_the_delegate_cannot_see():
    """His 5 C of 2026-10-19: Pi cannot tell a shared skill is missing, so the Controller asks the user for the
    `readable` line or puts the skill's text into the task."""
    section = _section(PI, "## Inside a sandbox")
    assert "~/.agents/skills" in section and "cannot tell a" in section and "will not ask" in section
    assert "`readable`" in section and "put the skill's text into the task" in section


def test_the_pi_skill_says_a_sandboxed_delegate_has_none_of_the_users_logins_unless_exported():
    text = _flat(PI)
    assert "none of the user's saved logins" in text
    assert "the provider's environment variable the user exports themselves" in text
    assert "`OPENROUTER_API_KEY`" in text


def test_the_pi_skill_says_pis_spend_figure_is_pis_own():
    text = _flat(PI)
    assert ("A 0 is Pi's number, not a saving and not a price. Read the tokens.") in text
    assert "not your bill" in text or "not the user's bill" in text


# --- 2. the sentences that named two harnesses -------------------------------------------------


def test_no_shipped_file_says_two_harness_skills():
    said = [str(path.relative_to(SHIPPED)) for path in SHIPPED.rglob("*.md")
            if "two harness skills" in " ".join(path.read_text().split())]
    assert not said, said


def test_setup_recommends_three_harness_skills_pi_on_open_projects():
    section = _section(SETUP, "## Recommend one")
    assert ("Routemark ships three harness skills: `routemark-opencode`, `routemark-prime` and `routemark-pi`."
            in section)
    # Reworded by the proxy round (ROU-186, track W): the sandbox sitting's 1 A and 3 A
    # (`tests/test_proxy_w_words.py` pins the new sentences).
    assert "OpenCode, Prime and Pi run on **open projects**; Pi and Prime are the harnesses that run on" in section
    assert "none of the user's saved logins: a delegate paid by a subscription login" in section
    assert "and it is none of them" in section


def test_setup_hands_off_to_any_of_the_three_harness_skills():
    section = _section(SETUP, "## Hand off to the harness skill")
    assert "`routemark-opencode`, `routemark-prime` or `routemark-pi`" in section


def test_recommendations_names_three_harness_skills_and_pis_report():
    section = _section(RECOMMENDATIONS, "## Harnesses")
    assert "Routemark ships three harness skills: `routemark-opencode`, `routemark-prime` and `routemark-pi`." \
        in section
    assert "`routemark-pi/REPORT.md`" in section


def test_skill_building_names_the_pi_skill():
    assert "`routemark-opencode`, `routemark-prime`, `routemark-pi`," in _flat(BUILDING)


def test_the_fix_skill_names_the_pi_skill_where_it_gives_the_grep_lines():
    assert "(`routemark-opencode`, `routemark-prime` and `routemark-pi`," in _flat(FIX)


def test_the_readme_names_three_delegate_harnesses_pi_on_open_projects():
    text = _flat(README)
    assert "OpenCode and Prime are the delegates" not in text
    assert "OpenCode, Prime and Pi are the delegates" in text
    assert "Prime and Pi on open projects only" not in text
    # Reworded by the proxy round (ROU-186, track W): OpenCode 2.0 is open-only (the sandbox sitting's 3 A).
    assert "All three run on open projects; Pi and Prime are the sandboxed harnesses." in text


def test_the_page_says_pi_is_a_harness_now_not_after_0_1_0():
    text = _flat(SITE)
    assert "Pi is the next harness, after 0.1.0." not in text
    assert "Two Controllers, two delegates." not in text
    assert "<tr><td>Pi</td><td>Open and sandboxed projects</td></tr>" in text
    assert "<tr><td>Prime</td><td>Open and sandboxed projects</td></tr>" in text
    assert "Prime and Pi run on open" not in text
    assert "Only OpenCode, Prime and Pi have skills." in text
