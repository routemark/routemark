"""The shipped guidance says what a merge needs of a check that did not pass (the founder, 2026-10-08, his 4 B).

"The code is made true", and the words with it. The setup skill had the Controller tell the user "so a
change that breaks a test never merges" and "nothing can merge" while a merge read the review only; the
two sentences he agreed on ROU-108 replace them. The loop skill's core said a failed hidden check "is a
finding a merge can accept", which is no longer how one is accepted. REFERENCE.md says it wherever it
says what a merge needs: where a judgement is read, at the merge, at the two commands that are the
user's in person, where `runs` lists a run waiting for a decision, and in section 5a for a check the
sandbox would not let run. And the two requirements lose their "not built yet" marks.
"""

from __future__ import annotations

import re
from pathlib import Path

from routemark import skills

REPO = Path(__file__).resolve().parents[1]
SHIPPED = skills.packaged_dir()


def _flat(*parts: str) -> str:
    return " ".join((SHIPPED.joinpath(*parts)).read_text().split())


def _section(text: str, heading: str, until: str) -> str:
    return text.split(heading, 1)[1].split(until, 1)[0]


def test_the_setup_skill_says_what_a_failing_check_does_to_a_merge_in_the_two_sentences_he_agreed():
    text = _flat("routemark-setup", "SKILL.md")
    assert ("here `pytest -q`, so a change that breaks a test does not merge unless that failure is accepted on "
            "the merge, with a reason that is kept.") in text
    assert ("a check that already fails here fails on every result, and every merge would need it accepted "
            "with a reason.") in text
    assert "never merges" not in text, "the sentence the code did not hold is still there"
    assert "nothing can merge" not in text, "the sentence the code did not hold is still there"


def test_project_adds_printed_line_stays_as_it_is():
    """A reading put to him and not overruled: "before anything can merge" is true, and stays."""
    from routemark import project

    assert project.CHECKS_NOTE.endswith("runs those checks on every result before anything can merge.")
    assert "before anything can merge" in _flat("routemark-setup", "SKILL.md"), "the skill quotes the line"


def test_the_loop_skill_says_a_check_that_did_not_pass_is_accepted_on_the_merge():
    core = _flat("routemark", "SKILL.md")
    assert ("A check that did not pass, hidden too, needs `--accept-check <N>:<why>` at merge unless the branch "
            "moved (the combined tree must pass all); `judge` takes no corrected `--hidden`.") in core, core
    assert "is a finding a merge can accept" not in core


def test_the_reference_says_it_where_a_judgement_is_read():
    judge = _section(_flat("routemark", "REFERENCE.md"), "## 7. Judge", "## 8. Review")
    assert ("A check that did not exit 0, or could not run at all, is accepted on the merge with a reason, as a "
            "finding is, and until each one is nothing merges (MERGE-2, JUDGE-4)") in judge, judge
    assert "a passed review does not cover it, and neither does the user's waiver" in judge
    assert "`--accept-check <check number>:<why that check not passing is acceptable>`" in judge
    assert "the project's first and then the hidden ones" in judge


# What a check that is red on every tree costs once the branch has moved (the reviews of b25): said at
# the merge, and in 5a, where such a check is spoken of.
AFTER_A_MOVE = ("stops the merge and cannot be accepted there: the run is carried on (`routemark delegate "
                "--after`), and the acceptance is given on the merge of what that produces.")
AFTER_A_MOVE_IN_5A = ("stops the merge and cannot be accepted there, so the run is carried on (`routemark delegate "
                      "--after`) and the acceptance is given on the merge of what that produces.")


def test_the_reference_says_it_at_the_merge_and_under_merge_2():
    merge = _section(_flat("routemark", "REFERENCE.md"), "## 10. Ask before merging, then merge",
                     "## 11. The two things that are the user's, in person")
    assert "one `--accept-check <check number>:<why>` each, by the number `judge` printed beside it" in merge, merge
    assert "with a passed review and with a waiver alike" in merge
    # Where the reason is kept, and what prints it. The report does not read it yet (the next build),
    # so nothing here says it does (the reviews of b25).
    assert ("it is kept on the merge record (`accepted_checks`), and `routemark merge --json` prints it."
            ) in merge, merge
    assert "the report can read it" not in merge
    assert ("a check that did not pass only on the judged tree needs no `--accept-check`, and one given there "
            "is said not to be needed and is not recorded") in merge
    assert AFTER_A_MOVE in merge, merge
    bullet = merge.split("- **MERGE-2** - ", 1)[1].split("- **MERGE-4**", 1)[0]
    assert "a check that did not pass on the judged result and has not been accepted" in bullet, bullet
    assert "`--accept-check`" in bullet


def test_the_reference_says_it_at_the_two_commands_that_are_the_users_in_person():
    person = _section(_flat("routemark", "REFERENCE.md"), "## 11. The two things that are the user's, in person",
                      "## 12. Read the user the account")
    assert "and so does each `--accept` and each `--accept-check`" in person, person
    assert "already carries a blank for each of those" in person, "the printed clearing carries them now"
    assert ("It waives the review and nothing else: the credential checks still hold, a check that did not pass "
            "still has to be accepted on the same command (`--accept-check`, section 10), and what merges is "
            "still exactly what was judged (MERGE-1).") in person, person


def test_the_reference_says_who_clears_a_passed_run_with_an_open_credential_finding():
    text = _flat("routemark", "REFERENCE.md")
    listed = text.split('Under **"Waiting for a decision"**', 1)[1].split("`delegate` says, before anything", 1)[0]
    assert ("one whose review passed, the merge, or, where a credential finding is open on what would merge (its "
            "judged result while its branch has not moved, or the combined tree once a merge has caught up onto "
            "where the branch is now), the user's own in-person merge that clears it (section 11)") in listed, listed


def test_the_reference_says_in_5a_what_a_merge_needs_of_a_check_the_sandbox_would_not_let_run():
    text = _flat("routemark", "REFERENCE.md")
    asked = _section(text, "### 5a. When a sandboxed delegate says it needed something outside",
                     "### 5b. When the delegate asked something")
    assert ("did not pass: a merge needs it accepted with a reason like any other check that did not pass "
            "(section 10)") in asked, asked
    assert ("After the branch has moved, such a check does not pass on the combined tree either: that "
            + AFTER_A_MOVE_IN_5A) in asked, asked


def test_the_two_requirements_are_no_longer_marked_as_not_built():
    table = (REPO / "docs" / "requirements.md").read_text()
    rows = {name: row for name, row in re.findall(r"(?m)^\| (MERGE-2|JUDGE-4) \| (.*)$", table)}
    assert set(rows) == {"MERGE-2", "JUDGE-4"}
    for name, row in rows.items():
        assert "ot built yet" not in row, f"{name} is still marked as not built"
    assert ("A check that did not exit 0 on the judged result is accepted on the merge, with a reason, as a "
            "finding is (JUDGE-4): until each one is, nothing merges.") in rows["MERGE-2"]
    assert "A check that did not exit 0 is accepted the same way, one by one, with a reason." in rows["JUDGE-4"]
