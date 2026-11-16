"""The overnight of 2026-10-02, track F (the final pass): the shipped skill text the night's reviews
corrected, pinned so a later trim does not quietly drag it back. Skill text only."""

from __future__ import annotations

from routemark import skills

SHIPPED = skills.packaged_dir()


def _flat(name: str, file: str = "SKILL.md") -> str:
    return " ".join((SHIPPED / name / file).read_text().split())


def test_both_controller_skills_mark_the_first_task_figure_an_upper_bound_and_say_where_staleness_is_said():
    """Item 2 (a) and (b): measure-B marks "about a seventh" an upper bound; `report` and `runs` are not
    needed to RUN a loop, and the stale-copy line is read in `report`, which the account reads."""
    for name in ("routemark-claude-code", "routemark-codex"):
        text = _flat(name)
        assert "up to about a seventh of itself" in text, name
        assert "`report`, which the account at the end reads as printed, is where a stale copy is said" in text, name
        assert "only when `report` or `runs` says this copy is stale" not in text, name


def test_the_codex_skill_keeps_the_sentence_about_approvals_for_each_step():
    """Item 2 (c): the sentence the trim dropped, in its original words and place."""
    text = _flat("routemark-codex")
    section = text.split("## Where a skill's instructions sit in your own approvals", 1)[1].split("## ", 1)[0]
    assert ("Where the user has asked for the work, a skill describing the steps is part of doing it, and "
            "you do not need to stop and ask again for each one.") in section


def test_no_skill_sends_a_linux_controller_to_install_a_launcher_without_saying_it_is_macos_s():
    """Item 4: REFERENCE.md, the Claude Code skill's "Waiting" and the loop skill's line."""
    assert ("(`routemark launcher install`, the user's typed yes; macOS: on Linux there is none yet, and the "
            "run is waited for in this process)") in _flat("routemark", "REFERENCE.md")
    assert ("with their typed yes; on Linux there is no launcher yet, and the run is waited for in this "
            "process.") in _flat("routemark-claude-code")
    assert "needs the launcher (macOS: `routemark launcher install`, a typed yes)" in _flat("routemark")


def test_the_no_login_words_of_opencode_1_18_34_are_said_and_discover_tells_them_apart():
    """Item 6 (night 3's P-3): OpenCode 1.18.34 with no login says only "Unexpected server error. Check
    server logs for details.", the words of an unknown model; `discover`'s logins line settles it. The
    old "not authenticated" row stays: older versions said it."""
    # The night-2 rewrite (ROU-174): the fix skill's copy of the OpenCode row went; it names the row.
    assert "where it does not (OpenCode 1.18.34: its Diagnose table)" in _flat("routemark-fix")
    for name in ("routemark-opencode",):
        text = _flat(name)
        assert "OpenCode 1.18.34" in text, name
        assert '"Unexpected server error. Check server logs for details." on stdout, exit 1' in text, name
        assert "the same words as for a model name that does not exist" in text, name
        assert "`routemark discover`'s logins line is what tells the two apart" in text, name
    assert '| not logged in | "not authenticated", points at `opencode auth login` |' in _flat("routemark-opencode")


A_TASKS_SIZE = ("Keep each task one a review can read in one sitting, and split a larger one before "
                "delegating rather than after.")


def test_both_controller_skills_say_a_tasks_size_right_after_the_example_task():
    """His "A, all six on the sheet" of 2026-10-13, the W03 retrospective's point 6a: W03 was too
    broad for one delegation, and the skills showed a five-line example task and never said how large
    a task should be. Routemark cannot enforce a task's size, so it is one sentence, said where a
    Controller reads what a task is, the same in both Controller skills."""
    for name in ("routemark-claude-code", "routemark-codex"):
        whole = (SHIPPED / name / "SKILL.md").read_text()
        example_ends = whole.index("prints one line per row.\n```\n") + len("prints one line per row.\n```\n")
        after = " ".join(whole[example_ends:].strip().split("\n\n", 1)[0].split())
        assert after == A_TASKS_SIZE, (name, after)
        assert _flat(name).count(A_TASKS_SIZE) == 1, name


EVERY_BLOCKING_FINDING = ("A fail names every blocking finding the review found, in that one review, one "
                          "`--blocking` each.")


def test_section_8_says_a_fail_names_every_blocking_finding_beside_how_a_fail_is_recorded():
    """His "A, all six on the sheet" of 2026-10-13, the W03 retrospective's point 6b: each failed
    review named some findings and the next review found more. The loop skill is at its 101-line cap
    with no slack in its review step, so the sentence is in REFERENCE.md's section 8, right after the
    command that records a fail."""
    reference = _flat("routemark", "REFERENCE.md")
    section = reference.split("## 8. Review", 1)[1].split("### 8a.", 1)[0]
    command = "--blocking <a finding that blocks the merge> ``` "
    assert section.count(EVERY_BLOCKING_FINDING) == 1
    assert section.index(command) + len(command) == section.index(EVERY_BLOCKING_FINDING)
    assert reference.count(EVERY_BLOCKING_FINDING) == 1
