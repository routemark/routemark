"""The review round's follow-up of 2026-10-19: guidance brought level with what the round changed.

The founder's answers of 2026-10-19 (docs/requirements.md, "the independent review of 2026-10-19, and the
estimate sitting"), in his words: on requirement ids in the shipped skills, "yes": an id stays only where a
printed line of Routemark's shows it (ROU-190); on the round's scope, "yes", with `discover` and
`skills install` waiting up to 15 seconds for the live briefing and `delegate` staying at 3; on the core
skill's estimate paragraph, "yes": the comparison is the Controller's own subagent, never the Controller
alone. His decision of 2026-10-08 on paths to private documents in shipped text: "Each reworded to say what
was measured and when, without the path".
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from routemark import organisations

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src" / "routemark"
SHIPPED = SRC / "shipped"
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"

# A requirement id as `docs/requirements.md` names them. `ROU-` numbers are Linear's, not requirement ids.
_AN_ID = re.compile(r"\b(?:AUTO|CON|DECIDE|DELEG|DISC|FIX|INST|JUDGE|LATER|MEAS|MERGE|OBS|POL|Q|SAFE|SETUP|SKILL"
                    r"|TEAM)-[0-9]+[a-z]?\b")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _printed_ids() -> set[str]:
    """Every requirement id in a string Routemark's own Python holds to say: any string in the source that is
    not a docstring or a bare string statement. A comment is not in the tree at all."""
    found = set()
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text())
        unsaid = {id(node.value) for node in ast.walk(tree)
                  if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in unsaid:
                found.update(_AN_ID.findall(node.value))
    return found


def _shipped_documents() -> list[str]:
    return sorted(str(path.relative_to(SHIPPED)) for path in SHIPPED.rglob("*")
                  if path.is_file() and path.suffix in (".md", ".toml"))


def test_the_printed_ids_include_the_stops_and_the_lines_the_core_kept_its_ids_for():
    """The scan below is only as good as this set: each stop's id (`cli._as_said` prints "Routemark stopped
    (ID)") and the three track A found shown by printed lines (DELEG-8, JUDGE-5, JUDGE-4 in `merge --help`)."""
    printed = _printed_ids()
    for shown in ("MERGE-1", "MERGE-2", "MERGE-4", "SAFE-4", "AUTO-4", "SAFE-2", "SAFE-3", "TEAM-5",
                  "DELEG-8", "JUDGE-5", "JUDGE-4"):
        assert shown in printed, shown
    for never in ("POL-3", "AUTO-2", "FIX-2", "SETUP-5"):
        assert never not in printed, never


@pytest.mark.parametrize("where", _shipped_documents())
def test_a_shipped_document_names_only_requirement_ids_a_printed_line_shows(where):
    text = (SHIPPED / where).read_text()
    unshown = sorted(set(_AN_ID.findall(text)) - _printed_ids())
    assert not unshown, (where, unshown)


def test_reference_says_each_command_waits_its_own_bound_for_the_team_s_lines():
    text = _flat(REFERENCE.read_text())
    assert (f"`delegate` before it starts a run (waiting {organisations.BRIEFING_BOUND:g} seconds at most)"
            in text)
    assert f"(each waiting {organisations.PLANNING_BOUND:g} seconds at most)" in text
    assert "each read the team's lines from the team service, waiting 3 seconds at most" not in text
    assert f"say \"within {organisations.PLANNING_BOUND:g} seconds\"" in text


@pytest.mark.parametrize("where", ["routemark/REFERENCE.md", "routemark-fix/SKILL.md"])
def test_no_shipped_skill_sets_the_estimate_against_doing_the_task_yourself(where):
    text = _flat((SHIPPED / where).read_text()).lower()
    for gone in ("doing the task yourself", "doing this task yourself", "doing it yourself would",
                 "doing the work yourself"):
        assert gone not in text, (where, gone)


def test_reference_says_the_estimate_is_what_the_task_would_cost_through_your_own_subagent():
    text = _flat(REFERENCE.read_text())
    assert ("your own estimate included: that was a guess at what the task would cost your plan through your own "
            "subagent, never a measurement.") in text
    assert "what the task would cost your plan done through your own subagent, its work and yours" in text
    assert ("A task too small to hand your own subagent you do yourself, and tell the user delegating is not "
            "advised.") in text


def test_the_readme_says_the_estimate_as_the_core_skill_does():
    text = _flat((REPO / "README.md").read_text())
    assert "estimate your Controller gave of doing the work itself" not in text
    assert ("The estimate your Controller gave of what the task would cost your plan through its own "
            "subagent stays on the record and is not shown.") in text


def test_reference_says_discover_states_the_controller_s_own_usage_under_each_delegate():
    text = _flat(REFERENCE.read_text())
    # The figure's name since the loop round (MEAS-7 as reworded on 2026-10-21).
    assert ("`routemark discover --project` states your own cost of delegating per merged task under each "
            "delegate on the project") in text


def test_the_estimates_help_asks_for_the_cost_through_your_own_subagent():
    """His yes of 2026-10-19: `--estimate`'s help says what the core skill's paragraph says."""
    import contextlib
    import io

    from routemark import cli

    out = io.StringIO()
    with contextlib.redirect_stdout(out), pytest.raises(SystemExit):
        cli.main(["delegate", "--help"])
    said = " ".join(out.getvalue().split())
    assert "what the task would cost your plan through your own subagent" in said, said
    assert "doing this task yourself" not in said, said
