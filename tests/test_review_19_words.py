"""The review round of 2026-10-19: the launch gate's words and slips (ROU-190).

The founder's answer, in his words: "lets add that to build" (the private paths, the team page's list for
format 5, two slips). His decision of 2026-10-08 on paths to private documents in shipped text: "Each
reworded to say what was measured and when, without the path".
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

from routemark import summary
from test_organisations import local  # noqa: F401  (fixture)
from test_summary_format_4 import FAILS, PASSES, _merged

REPO = Path(__file__).resolve().parents[1]
SHIPPED = REPO / "src" / "routemark" / "shipped"
# The three documents this round rewords, and `routemark-prime/SKILL.md`, reworded in the follow-up after the
# proxy round.
REWORDED = ("routemark-pi/REPORT.md", "routemark/RECOMMENDATIONS.md", "routemark-prime/REPORT.md",
            "routemark-prime/SKILL.md")


@pytest.mark.parametrize("where", REWORDED)
def test_a_shipped_document_names_no_private_document_of_this_repository(where):
    text = (SHIPPED / where).read_text()
    named = [path for path in re.findall(r"`(docs/[^`\s]+)`", text) if (REPO / path).exists()]
    assert not named, (where, named)


def test_the_reworded_documents_still_say_what_was_measured_and_when():
    pi = " ".join((SHIPPED / "routemark-pi/REPORT.md").read_text().split())
    assert "Measured on 2026-10-18, Pi 1.3.0" in pi
    prime = " ".join((SHIPPED / "routemark-prime/REPORT.md").read_text().split())
    for said in ("Measured on 2026-09-21, prime-agent 0.9.1", "2026-09-21, prime-agent 0.9.1, ten real calls",
                 "2026-10-18, prime-agent 0.10.0 (the Rust build)", "version 0.9.3, read on 2026-09-21",
                 "Measured on 2026-10-18, prime-agent 0.10.0, macOS 27.0, inside the profile Routemark writes"):
        assert said in prime, said
    sources = " ".join((SHIPPED / "routemark/RECOMMENDATIONS.md").read_text().split())
    assert "Routemark's own real runs, 2026-09-19" in sources
    prime_skill = " ".join((SHIPPED / "routemark-prime/SKILL.md").read_text().split())
    assert "every hidden check passed (measured on 2026-09-21, prime-agent 0.9.1" in prime_skill


def test_no_bare_link_in_the_readme_is_followed_by_punctuation_a_renderer_would_take_into_it():
    """A bare URL with a comma after it: some renderers end the link after the comma."""
    found = re.findall(r"(?<![<(\"'])https?://[^\s<>()\"']*[,.;:](?=\s|$)", (REPO / "README.md").read_text())
    assert not found, found


def _what_leaves() -> str:
    page = (REPO / "site" / "team.html").read_text()
    section = page[page.index('<section id="leaves">'):]
    section = section[:section.index("</section>")]
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", section)).split())


@pytest.mark.parametrize("said", [
    # Format 5, per judged attempt and on a merge: each check's number, hidden or not, its result, and the
    # head of a check that is not hidden; a hidden check's head is never sent.
    "For each judged attempt and each merge, its checks: each check's number, whether it is hidden, its result",
    "the first word of its command",
    "a hidden check's is never sent",
    # The finding category, one of five words.
    "the category picked with it (one of five fixed words, never free text)",
    # The containment a run was started with: `image` too since 0.1.0b52 (`summary.py` sends the word the run's
    # record holds; the setup round's track C, 2026-11-02).
    "the containment its run was started with (open, sandboxed or image)",
    # What the document sent before format 5 and the list did not name.
    "verdicts with the harness and model that gave each",
    "the harness's own figure for an attempt's cost",
    "your Controller's own usage",
    "how many tasks your Controller did itself",
])
def test_the_team_pages_list_of_what_leaves_names_what_format_5_sends(said):
    assert said in _what_leaves(), _what_leaves()



# --- the checks' keys against the page (the review round's fix, 2026-10-19, triage row 2) -----------------
#
# The phrases above passed while the page left out `accepted` (Codex's review of the package). Here the keys
# are read from the document `summary.py` builds for a judged, merged task, so a key format 5 sends for a
# check that the page does not name fails the test, a key added later included.

# What the page says for each key of a check. A key with no words here fails below: add its words to the
# page's list and here.
CHECK_WORDS = {
    "number": "each check's number",
    "hidden": "whether it is hidden",
    "result": "its result",
    "head": "the first word of its command",
    "accepted": "for a merge, also whether a check that did not pass was accepted at the merge",
}


def _the_check_keys_format_5_sends(local) -> dict[str, set[str]]:
    """The keys of each check in the document, for the judged attempt and for its merge: a project's check that
    passed, one that did not and was accepted at the merge, and a hidden one."""
    _merged(local, judgement={"checks": [PASSES, FAILS], "hidden_checks": [PASSES]},
            merge={"accepted_checks": [{"check": 2, "command": "false", "reason": "synthetic",
                                        "at": "2026-10-19T09:00:00+00:00"}]})
    [row] = summary.document("northwind")["tasks"]
    [attempt] = row["runs"]
    return {"attempt": {key for check in attempt["checks"] for key in check},
            "merge": {key for check in row["merge"]["checks"] for key in check}}


@pytest.mark.parametrize("whose", ["attempt", "merge"])
def test_the_team_pages_list_names_every_key_format_5_sends_for_a_check(local, whose):
    keys = _the_check_keys_format_5_sends(local)[whose]
    assert keys, f"the document holds no check for the {whose}"
    unnamed = sorted(keys - CHECK_WORDS.keys())
    assert not unnamed, f"format 5 sends {unnamed} for the {whose}'s check, and the page's list has no words for it"
    missing = [CHECK_WORDS[key] for key in sorted(keys) if CHECK_WORDS[key] not in _what_leaves()]
    assert not missing, (whose, missing, _what_leaves())
