"""The words sheet of 2026-12-08 (the founder's seven items for the individual edition, items 1 and 6).

His "Yes" to seven rows, recorded in `docs/founder-answers.md`: the estimate and the user's yes come before
the task is written (row 1); the effort level is asked with the model (row 2); the rule for when to delegate
is the line his paired tasks of 4 to 7 December measured, in the core skill and in the reference (rows 3 to
5); DECIDE-1 says so (row 6). The core skill's own sentences are pinned word for word where they were
already pinned (`tests/test_pw_s_skills.py`, `tests/test_r1005_d.py`); this file holds what those do not.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SHIPPED = REPO / "src" / "routemark" / "shipped"
CORE = SHIPPED / "routemark" / "SKILL.md"
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"
CODEX = SHIPPED / "routemark-codex" / "SKILL.md"
REQUIREMENTS = REPO / "docs" / "requirements.md"
MEASURED = REPO / "site" / "measured.html"

OLD_RULE = "beats your overhead times that delegate's attempts in `discover`"

REFERENCE_RULE = (
    "Otherwise set your estimate (below) against the line Routemark measured in December 2026 (eight tasks "
    "from one app, each done twice, each merged at the first attempt; routemark.ai/measured.html): under "
    "about 125,000, use your own subagent; from about 125,000 to 200,000 it is a toss-up on tokens, so say "
    "so and ask; above about 200,000, delegate. Figures vary with your project, your technology and the kind "
    "of task, and a task that is sent back costs more."
)

REFERENCE_EVIDENCE = (
    "From the eight paired tasks of 4 to 7 December 2026, as dated evidence and not as a rule: delegating was "
    "about even where the Controller alone would have spent about 150,000 tokens. The three tasks of 123,000 "
    "to 140,000 cost 4% to 23% more delegated; the three of 196,000 to 264,000 saved 20% to 23%; the one of "
    "358,000 saved 38%. The Controller's estimate ran from 43% under to 88% over what the work then measured, "
    "and still sorted the tasks rightly at both ends. Eight tasks, one app, one Controller and one delegate: "
    "it is advice, and it never refuses a run."
)

DECIDE_1 = (
    "**Does delegation pay?** For a task, the Controller judges the nature of the work (execution goes, "
    "strategy stays). A task too small to hand to the Controller's own subagent it does itself, and it tells "
    "the user delegating is not advised. For any other task it estimates what the task would cost the user's "
    "plan done through its own subagent, the subagent's work and its own included, and weighs that estimate "
    "against the line Routemark's own measured tasks found, which ships in the skill with its date and its "
    "basis: under the line it uses its own subagent, above it it delegates, and near it it says the choice is "
    "a toss-up on tokens and asks (`discover` prints each delegate's attempts and merged tasks, on the project "
    "and on the machine; a task that is sent back costs more). It tells the user its reasoning and its "
    "estimate, and waits for their yes, before it writes the task. This is advice: the user can override "
    "either way, and the Controller does as the user says. This machine's measured overhead is recorded on "
    "every run, and `discover` states it per merged task, per delegate on the project, over the task's whole "
    "window."
)


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


def test_the_estimate_and_the_yes_come_before_the_task_is_written():
    """Row 1: the two steps swap their numbers and nothing else."""
    text = _flat(CORE)
    loop = text[text.index("## The loop"):text.index("## Where the files go")]
    assert loop.index("2. Make your estimate (below)") < loop.index("3. Write the task contract.") < loop.index(
        "4. Delegate")
    assert "3. Make your estimate" not in text and "2. Write the task contract" not in text


def test_the_two_pointers_at_those_steps_follow_them():
    """Row 1: the core's pointer at the yes, and the Codex skill's at the contract step."""
    assert "on their yes (step 2)" in _flat(CORE) and "on their yes (step 3)" not in _flat(CORE)
    codex = _flat(CODEX)
    assert "(the loop skill's step 3;" in codex and "the loop skill's step 2" not in codex


def test_the_old_rule_is_in_no_shipped_skill():
    """Rows 3 and 4: a rule that sent out tasks the measurement shows cost more delegated is said nowhere."""
    said = [str(path.relative_to(SHIPPED)) for path in sorted(SHIPPED.rglob("*.md")) if OLD_RULE in _flat(path)]
    assert not said, f"still says the old rule: {said}"


def test_the_reference_says_the_measured_line_and_its_evidence():
    """Rows 4 and 5, word for word; the September paragraph is gone with its 53 thousand."""
    text = _flat(REFERENCE)
    assert text.count(REFERENCE_RULE) == 1
    assert text.count(REFERENCE_EVIDENCE) == 1
    assert text.index(REFERENCE_RULE) < text.index(REFERENCE_EVIDENCE)
    assert "53 thousand" not in text and "MacBook pilot of 2026-09-21" not in text


def test_the_skills_figures_are_the_measured_pages_own():
    """A skill quotes the page it names: every figure of rows 3 to 5 is on the page, in the page's own form."""
    page = " ".join(re.sub(r"<[^>]+>", " ", MEASURED.read_text()).split())
    for figure in ("about 150,000", "about 125,000", "about 200,000", "123,000 to 140,000", "4% to 23% more",
                   "196,000 to 264,000", "20% to 23%", "358,000", "38%", "43% under to 88% over"):
        assert figure in page, f"the measured page does not say {figure!r}"
    assert "Every delegated task here was done in one attempt." in page


def test_decide_1_is_as_he_reworded_it():
    """Row 6, in full, and his earlier wording kept beside it as every reworded row keeps its own."""
    row = next(line for line in REQUIREMENTS.read_text().splitlines() if line.startswith("| DECIDE-1 |"))
    assert row.startswith(f"| DECIDE-1 | {DECIDE_1} _(")
    assert "2026-12-08" in row and "times the attempts that delegate's record shows" in row.split("_(", 1)[1]
