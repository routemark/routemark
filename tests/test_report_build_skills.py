"""The report build (ROU-107) in the shipped skills: only what the build made false is reworded.

His answers of 2026-10-08 (the sitting's second table, 1 A to 4 A) and FIX-6 and MEAS-4 as he reworded them on
2026-10-15: a review that sent work back is not a failure, and is still counted and attributed on a line of its
own; the report leads with tasks; the charter's share is of all delegated attempts, with the count not yet
attributed beside it; the overrides a merge record keeps are counted, stated and outside the share. The fix
skill's sentence on a fence or stop of Routemark's is the one he agreed in `REPORT-BUILD-WORDS.md`, section 5,
word for word.
"""

from __future__ import annotations

from routemark import skills

# REPORT-BUILD-WORDS.md, section 5, as he agreed it ("Yes to all four", 2026-10-15).
AGREED = ("A control that stops good work is a defect, and is counted as one (charter principle 1): when "
          "Routemark's own fence or stop is what stood in the way of the work, the attempt is Routemark's, not "
          "the environment's. Say so to the user plainly and attribute it to Routemark.")


def _text(name: str) -> str:
    return (skills.packaged_dir() / name).read_text()


def _flat(name: str) -> str:
    return " ".join(_text(name).split())


def _section(text: str, start: str, end: str) -> str:
    return " ".join(text.split(start, 1)[1].split(end, 1)[0].split())


def test_the_fix_skill_carries_the_agreed_sentence_after_the_one_on_the_environment():
    section = _section(_text("routemark-fix/SKILL.md"), "## Record whose it was", "## Never edit")
    assert AGREED in section
    assert section.index("A missing login, a rejected key, a used-up quota or a full disk is the environment's") \
        < section.index(AGREED)


def test_the_fix_skill_says_what_is_attributed_in_fix_6s_words():
    section = _section(_text("routemark-fix/SKILL.md"), "## Record whose it was", "## Never edit")
    assert section.startswith("Every attempt that failed or was sent back by its review is attributed: the "
                              "delegate, Routemark, the task contract, or the environment (FIX-6).")
    assert ("A failure is an attempt that did not run or that broke; one your review sent back is not a failure, "
            "and the report counts it on a line of its own.") in section


def test_the_fix_skill_says_the_share_is_over_all_delegated_attempts():
    section = _section(_text("routemark-fix/SKILL.md"), "## Record whose it was", "## Never edit")
    assert ("`routemark report` works the charter's share out over all delegated attempts, those put down to "
            "Routemark or the task contract whether they failed or were sent back, and says how many are not "
            "yet attributed beside it.") in section


def test_the_fix_skill_puts_a_check_routemarks_fence_stopped_down_to_routemark():
    """His 4 A: when Routemark's own fence stood in the way, the attempt is Routemark's, not the environment's.
    The sandbox is Routemark's fence, so the bullet on a check it stopped says the same."""
    section = _section(_text("routemark-fix/SKILL.md"), "## On a sandboxed project", "## Retry")
    bullet = section.split("**A check that fails this way is not the delegate's failure.**", 1)[1].split(" - **")[0]
    assert bullet.startswith(" Attribute it to Routemark, whose fence stood in the way, and fix it by agreeing")
    assert "environment" not in bullet


def test_the_reference_says_who_attributes_and_what_the_share_is_over():
    text = _flat("routemark/REFERENCE.md")
    assert ("Routemark attributes nothing by itself (FIX-6): every attempt that failed, and every one your review "
            "sent back, is yours to attribute, from the evidence:") in text
    assert ("`routemark report` works the charter's share out over all delegated attempts: those somebody put "
            "down to Routemark or the contract, whether they failed or were sent back, with the count not yet "
            "attributed beside it.") in text


def test_the_reference_track_record_counts_the_attempts_sent_back_apart_from_the_failures():
    text = _flat("routemark/REFERENCE.md")
    assert ("it counts finished tasks merged and abandoned, failed attempts, attempts sent back by review (apart "
            "from the failed ones), and the tokens the merged tasks moved to the delegate's plan") in text
    assert "Each failed count, and each sent-back count, says whose they were, as they were attributed (FIX-6)" in text


def test_the_reference_says_the_report_opens_with_the_tasks_and_the_attempts_beneath_them():
    section = _section(_text("routemark/REFERENCE.md"), "**`routemark report --project <the project's directory>`**",
                       "## 13. Afterwards")
    assert section.startswith("reads this project's own record back. It opens with the delegated tasks: merged "
                              "at the first attempt, merged after more than one, abandoned and in flight.")
    assert ("Beneath them are the attempts: those sent back by review, the failures (attempts that did not run or "
            "that broke), whose each was, and the charter's share: of all delegated attempts, those put down to "
            "Routemark or the task contract, against a target of under 10%, with the count not yet attributed "
            "beside it.") in section
    # Whenever there is an attempt, not only once a task merged (D4, the founder, 2026-10-15).
    assert ("beside it. It counts the overrides at a merge as well (credential findings cleared, "
            "reviews waived, failed checks accepted): stated, none called a defect, and outside the share.") \
        in section
    assert "Once a task has merged" not in section
    # The figure's name since the loop round (MEAS-7 as reworded on 2026-10-21).
    assert "Then **your own cost of delegating per merged task**, named for the Controller it was read from" in section
    # Whose they were is said at the top now, with the attempts, and not again at the end.
    assert section.index("whose each was") < section.index("Then **your own cost of delegating per merged task**")
    assert "what abandoned attempts had the delegate use." in section
    # Attempts per merged task (the slice's words sheet, row 17, 2026-10-16), after the overrides and before
    # the Controller's own usage.
    assert ("stated, none called a defect, and outside the share. The tasks line ends with how many attempts "
            "there were in all and attempts per merged task: every attempt of a finished task, abandoned tasks' "
            "included, over the tasks that merged. Then **your own cost of delegating per merged task**") in section


def test_the_references_list_of_totals_names_the_work_sent_back():
    assert "abandoned ones, whose the failures and the work sent back were, and the reviewer table" \
        in _flat("routemark/REFERENCE.md")


def test_the_fix_skills_heading_and_the_references_sentence_say_whose_it_was():
    """B6 (the fix pass, 2026-10-15): what stands under them covers an attempt sent back as well as a failure."""
    assert "\n## Record whose it was\n" in _text("routemark-fix/SKILL.md")
    assert "Then record whose it was. Routemark attributes nothing by itself (FIX-6)" in _flat("routemark/REFERENCE.md")


def test_no_shipped_file_still_says_the_old_reading():
    for gone in ("Every failed attempt is attributed", "every failed attempt is yours to attribute",
                 "over the attributed failures", "over the failures somebody attributed",
                 "if the failure traces to Routemark", "Each failed count says whose the failures were",
                 "whose the failures were", "It opens with **your own usage per merged task**",
                 "Attribute it to the environment", "Record whose failure it was", "record whose failure it was.",
                 "Once a task has merged it counts the overrides"):
        said = [str(path.relative_to(skills.packaged_dir())) for path in skills.packaged_dir().rglob("*.md")
                if gone in " ".join(path.read_text().split())]
        assert not said, f"still says {gone!r}: {said}"
