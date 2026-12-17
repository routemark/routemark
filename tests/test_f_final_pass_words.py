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


ONE_TASK_TO_THE_USER = (
    "What the user asks for is one task to them, however you carry it out. Decide how as you would for "
    "your own subagents: whole or in parts, side by side or one after another. A capable model can carry a "
    "long task whole, so size alone is no reason to split. "
    "Split where the parts are truly independent, or where this machine's record shows the delegate "
    "struggling with work like this, and keep each part worth delegating on its own. Tell the user in a "
    "line how you are carrying it out; they need not choose. Report back once, on the whole.")


def test_both_controller_skills_say_a_request_is_one_task_right_after_the_example_task():
    """His "Yes, replace it" of 2026-12-16. The sentence of 2026-10-13 told a Controller to keep each task
    to what a review can read in one sitting and to split a larger one before delegating. The charter
    decides by the nature of the work, not its size, and welcomes a long task where a harness and model
    have shown they can carry it. Whether to split is the Controller's judgement; to the user it is one
    task. Said where a Controller reads what a task is, the same in both Controller skills."""
    for name in ("routemark-claude-code", "routemark-codex"):
        whole = (SHIPPED / name / "SKILL.md").read_text()
        example_ends = whole.index("prints one line per row.\n```\n") + len("prints one line per row.\n```\n")
        after = " ".join(whole[example_ends:].strip().split("\n\n", 1)[0].split())
        assert after == ONE_TASK_TO_THE_USER, (name, after)
        assert _flat(name).count(ONE_TASK_TO_THE_USER) == 1, name


SIDE_BY_SIDE = (
    "With the launcher and several parts to run side by side, start each with `--wait-up-to 10s`, then wait "
    "on them all in one call: `routemark wait --run <run id> --run <other run id> --wait-up-to 9m`. It "
    "returns for the first that needs you. Without the launcher, run them one at a time.")


def test_the_claude_code_skill_says_how_to_run_parts_side_by_side_where_it_says_how_to_wait():
    """His "Yes, add both" of 2026-12-16: "Everything does not have to be sequential." The skill said only
    to do nothing until `delegate` returns, which made Claude Code work one at a time; the Codex skill
    already had the one wait for two runs. `tests/test_wait_many.py` runs the sequence itself."""
    text = _flat("routemark-claude-code")
    waiting = text.split("## Waiting", 1)[1].split("## Your mode stops at the delegate", 1)[0]
    assert waiting.count(SIDE_BY_SIDE) == 1
    assert text.count(SIDE_BY_SIDE) == 1


WHEN_REVIEWS_KEEP_FAILING = (
    "When a task's reviews keep failing, do not send it back out of habit. Each time, judge what is most "
    "likely to finish it: send it back while the findings are getting fewer or smaller; otherwise carry it "
    "on with a different delegate, or finish it yourself. Tell the user in a line what still blocks and "
    "which you chose; they need not choose. "
    "To finish it yourself, wait until the delegate has ended, make the change in the run's private copy, "
    "then run `routemark judge --run <run id>`, review and merge as usual, and say that you changed it. Do "
    "not commit the result outside Routemark: the run would then read as abandoned, with nothing merged.")


def test_both_controller_skills_say_what_to_do_when_reviews_keep_failing():
    """His "Yes, add it" of 2026-12-16. A task sent back five times was committed outside Routemark, and its
    record reads as abandoned. The choice is the Controller's each time, as how to split is; the user is told.
    `tests/test_delegate.py` finishes one this way. Where a Controller reads about reviewing."""
    for name in ("routemark-claude-code", "routemark-codex"):
        text = _flat(name)
        section = text.split("## Reviewing a delegate's own work", 1)[1].split("## If this machine has added", 1)[0]
        assert section.count(WHEN_REVIEWS_KEEP_FAILING) == 1 == text.count(WHEN_REVIEWS_KEEP_FAILING), name


def test_the_reference_keeps_a_controller_out_of_the_copy_only_while_the_delegate_runs():
    """The same decision: the old line barred the copy at all times, which the skills now contradict."""
    text = " ".join((SHIPPED / "routemark" / "REFERENCE.md").read_text().split())
    assert text.count("Do not edit that copy while the delegate is running.") == 1
    for path in sorted(SHIPPED.rglob("*.md")):
        assert "go and edit that copy yourself" not in " ".join(path.read_text().split()), path


def test_no_shipped_skill_tells_a_controller_to_split_a_task_for_its_size():
    """The same decision: the old sentence is in no shipped file, so no copy of it can contradict the new."""
    for path in sorted(SHIPPED.rglob("*.md")):
        text = " ".join(path.read_text().split())
        assert "a review can read in one sitting" not in text, path
        assert "split a larger one before delegating" not in text, path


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
