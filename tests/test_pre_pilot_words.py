"""The pre-pilot round's words (the founder's "Yes, all parts", 2026-12-03, to
`docs/reviews/pre-pilot-2026-12-02/WORDS.md`; his decisions of 2026-12-02 in `docs/founder-answers.md`).

Three things the public pages and the shipped skills said that the code does not hold, and two new behaviours the
skills did not say:

* a credential is "never printed" and never "slips in": the scan knows one by its shape or its name and can miss
  one, so the pages say what a found one does and name containment as the fence;
* waiving a review and clearing a credential finding "work only when a person runs them at a terminal": what is
  refused is a command with no terminal, and the rest is an instruction to the Controller;
* the skills say what a check that changed a file means for a review, and what the submodule stop asks of a
  Controller; the requirement says the merge is stopped too.

The subscription token's sentences are pinned where they always were (`test_proxy_w_pages.py`,
`test_proxy_w_words.py`, `test_n2_pa_login_words.py`).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from routemark import skills

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
SITE = REPO / "site" / "index.html"
DOCS_PAGE = REPO / "site" / "docs.html"
ANNOUNCEMENT = REPO / "site" / "drafts" / "announcement.md"
QUICKSTART = REPO / "docs" / "quickstart.md"
REQUIREMENTS = REPO / "docs" / "requirements.md"
REFERENCE = skills.packaged_dir() / "routemark" / "REFERENCE.md"

# A draft is not served and is not in every copy of this tree (`site/drafts`). Where it is absent, the test that
# reads only the draft is skipped and the other pages are still read.
EVERY_PUBLIC_PAGE = (README, SITE, DOCS_PAGE, *((ANNOUNCEMENT,) if ANNOUNCEMENT.exists() else ()), QUICKSTART)

WHAT_THE_SCAN_CAN_MISS = ("Routemark takes a credential's value out of what it prints wherever its rules know it. "
                          "The rules know a credential by its shape or its name and can miss one, so the fence for "
                          "what a delegate can reach is ")


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


# --- Part A: the credential sentences ---------------------------------------------------------------------------

def test_no_public_page_says_a_credential_is_never_printed_or_never_gets_in():
    for page in EVERY_PUBLIC_PAGE:
        text = _flat(page)
        assert "ever printed" not in text and "slips in" not in text, page


def test_the_readme_says_what_a_found_credential_does():
    assert ("- **A credential it finds stops the merge.** One the delegate brought in holds the merge until you "
            "clear it, in person.") in _flat(README)


def test_the_page_says_a_found_credential_stops_the_merge_and_names_the_fence():
    text = _flat(SITE)
    assert "<li>A credential the scan finds, brought in by the delegate, stops the merge.</li>" in text
    assert ("<strong>A credential the scan finds, brought in by the delegate, stops the merge.</strong> <span>What "
            "could merge is scanned for credentials; a finding the delegate brought in holds the merge until you, in "
            "person, clear it with a reason. One that was already in your project is reported and does not block. "
            + WHAT_THE_SCAN_CAN_MISS + "a sandboxed or image project, not the scan.</span>") in text


def test_the_docs_page_says_the_same_of_credentials():
    assert ("What could merge is scanned for credentials. A finding the delegate brought in holds the merge. One "
            "that was already in your project is reported and does not block. " + WHAT_THE_SCAN_CAN_MISS
            + "containment, not the scan.</p>") in _flat(DOCS_PAGE)


def test_the_announcement_draft_says_the_same():
    if not ANNOUNCEMENT.exists():
        pytest.skip("the announcement draft is not in this tree")
    assert ("a credential the scan finds, brought in by the delegate, stops the merge until you, in person, clear "
            "that finding with a reason") in _flat(ANNOUNCEMENT)


# --- Part C: the terminal sentence ------------------------------------------------------------------------------

def test_no_public_page_says_the_two_commands_work_only_when_a_person_runs_them():
    for page in EVERY_PUBLIC_PAGE:
        text = _flat(page)
        assert "only when a person runs them" not in text and "only a person can do" not in text, page


def test_the_page_says_what_is_refused_and_what_is_an_instruction():
    assert ("Waiving a review and clearing a credential finding are refused when the command is not run at a "
            "terminal. Routemark cannot tell a person at a terminal from a tool that drives one, so the rest is an "
            "instruction: a Controller is told to hand both to you and never to run them in a terminal of its "
            "own.</span>") in _flat(SITE)


def test_the_docs_page_says_what_is_refused_and_what_is_an_instruction():
    assert ("<h3>Two things that are yours to do</h3> <p>Waiving a review and clearing a credential finding are "
            "refused unless standard input is a terminal. That stops a command run with no terminal; it cannot tell "
            "a person from a tool that drives one. A Controller is told to hand both commands to you and never to "
            "run them in a terminal of its own.</p>") in _flat(DOCS_PAGE)


def test_the_quickstart_says_the_controller_is_told_and_routemark_refuses():
    assert ("Two commands it is told always to hand to you instead of running: waiving a review, and clearing a "
            "credential finding. Routemark refuses both when they are not run at a terminal.") in _flat(QUICKSTART)


# --- Parts E and F: the requirement's sentence, and what the skills say of the two new behaviours ---------------

def test_the_requirement_says_the_merge_is_stopped_too():
    row = next(line for line in REQUIREMENTS.read_text().splitlines() if line.startswith("| DELEG-12 |"))
    assert ("Carrying a submodule waits for a user who needs it. A merge onto a commit that holds one is stopped "
            "the same way, and nothing is merged.") in row


def test_the_reference_says_what_a_check_that_changed_a_file_means_for_the_review():
    assert ("If `judge` says a check changed a file, what merges is still the judged tree: the folder is written "
            "out again from it before you review, and a check that ran after the change ran with it in place, so "
            "read that check's pass with that in mind.") in _flat(REFERENCE)


def test_the_reference_says_what_the_submodule_stop_asks_of_a_controller():
    assert ("A project whose commit holds a submodule is refused (DELEG-12): do that task directly, and tell the "
            "user why. If the stop comes at the merge, the branch holds a submodule, which the stop names: tell the "
            "user, ask whether to do the task directly, and close the attempt with the `routemark abandon` command "
            "the stop prints.") in _flat(REFERENCE)
    # His "Yes, reword it" (2026-12-03): the stop also covers a run started on a project that already held one,
    # so the skill no longer says the branch gained it while the delegate worked.
    assert "gained a submodule while the delegate worked" not in _flat(REFERENCE)
