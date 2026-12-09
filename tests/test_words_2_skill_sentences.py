"""The two skill sentences of the words round's second sheet (ROU-195's addition of 2026-10-22, the founder's yes
to rows 17 and 18 as written; `docs/reviews/words-2026-10-22/WORDS-2.md`).

From the MacBook's Acme delegation of 2026-10-22, sent back twice by the Controller's own review: its gates
lived in instructions to the delegate, which nothing enforces, and a hidden check of its own read git metadata
on the judged tree, which holds none (`judge._write_export` writes the tree's files and nothing else). Skill
text, within the caps `test_loop_skill_size.py` pins; no product change.
"""
from pathlib import Path

SHIPPED = Path(__file__).resolve().parents[1] / "src" / "routemark" / "shipped" / "routemark"

GATE = ("An instruction to the delegate is not a gate: every suite the result must pass goes in the checks, "
        "hidden where the delegate must not see it, and the judge runs them.")
JUDGED_TREE = ("The judged tree is the result's files written out from the tree, with no `.git` and no history: "
               "a check that reads git metadata (a log, a diff, a commit id) fails there; read the files.")


def _unwrapped(text: str) -> str:
    return " ".join(line.strip() for line in text.splitlines())


def test_the_core_skills_step_2_says_an_instruction_is_not_a_gate():
    """Row 17: in the contract step (step 3 since 2026-12-08), after "never proven against your own code (shapes below)." and before the sentence
    about the delegate's own test, so a Controller reads where a gate lives as it writes the contract."""
    text = _unwrapped((SHIPPED / "SKILL.md").read_text())
    assert text.count(GATE) == 1
    step = text[text.index("3. Write the task contract."):text.index("4. Delegate")]
    assert step.index("(shapes below).") < step.index(GATE) < step.index("If the only test of this task")


def test_the_references_hidden_shapes_say_the_judged_tree_holds_no_git():
    """Row 18: in the `--hidden` shapes paragraph, after "never copied beside the export." and before "A few
    exact-output commands are usually enough"."""
    text = _unwrapped((SHIPPED / "REFERENCE.md").read_text())
    assert text.count(JUDGED_TREE) == 1
    assert (text.index("never copied beside the export.") < text.index(JUDGED_TREE)
            < text.index("A few exact-output commands are usually enough"))
