"""The public words do not talk the product down.

The founder, 2026-12-08: "We are not writing research paper - we are promoting an app. We do not
need to lie but instead of statements like this we should say 'Some figures may vary based on your
project, technology, nature of task etc.' instead of categorically saying it promises you no
savings." The sheet is `docs/reviews/public-words-2026-12-08/WORDS.md`; this file holds its
group 1, his "Yes, group 1": the five places that denied the product's value.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
LANDING = REPO / "site" / "index.html"
ANNOUNCEMENT = REPO / "site" / "drafts" / "announcement.md"

# A draft is not served and is not in every copy of this tree (`site/drafts`). Where it is absent, the tests
# that read only the draft are skipped and the other pages are still read.

WHAT_VARIES = "your project, your technology and the kind of task"


def _announcement() -> str:
    if not ANNOUNCEMENT.exists():
        pytest.skip("the announcement draft is not in this tree")
    return " ".join(ANNOUNCEMENT.read_text().split())


def _the_readme_and_the_draft() -> dict:
    pages = {README: " ".join(README.read_text().split())}
    if ANNOUNCEMENT.exists():
        pages[ANNOUNCEMENT] = " ".join(ANNOUNCEMENT.read_text().split())
    return pages


def _flat(text: str) -> str:
    return " ".join(text.split())


def _page(path: Path) -> str:
    return _flat(html.unescape(re.sub(r"<[^>]+>", "", path.read_text())))


# --- 1. the README ------------------------------------------------------------------------------------------

def test_the_readme_says_figures_vary_and_that_routemark_shows_yours():
    """Reworded by his "Yes, apply all four" (2026-12-15): the report shows what a task cost, not what it saved."""
    assert f"Figures vary with {WHAT_VARIES}, and Routemark shows you yours." in _flat(README.read_text())


# --- 2. the landing page's list of limits ---------------------------------------------------------------------

def test_the_landing_page_says_what_the_larger_tasks_saved_and_that_figures_vary():
    assert ("Built for substantial work. On eight tasks of our own, the larger ones saved 20% to 38% of the "
            "Controller's usage, and the saving was still growing at the largest we ran; a small task is quicker "
            "done by your Controller directly. Figures vary with "
            f"{WHAT_VARIES}, and Routemark shows you your own.") in _page(LANDING)


def test_the_larger_tasks_line_still_links_to_the_measured_page():
    assert re.search(r'On <a href="measured\.html">eight tasks\s+of our own</a>, the larger ones saved',
                     LANDING.read_text())


def test_the_larger_tasks_line_sits_with_who_it_is_for_and_not_among_the_limits():
    """His "Yes, move it" (2026-12-08): every item of the limits list carries a red cross, and this is no limit."""
    page = LANDING.read_text()
    who = page[page.index('<section class="band shout" id="who">'):]
    who = who[:who.index("</section>")]
    assert "<strong>Built for substantial work.</strong>" in who
    assert 'On <a href="measured.html">eight tasks' in who
    assert page.count("Built for substantial work.") == 1


# --- 3. the landing page's block of what varies -----------------------------------------------------------------

def test_the_block_is_headed_what_varies_and_says_three_things():
    page = _page(LANDING)
    assert "<h3>What varies</h3>" in LANDING.read_text()
    assert ("What it saves you. Delegating has a cost of its own: choosing, writing the task, watching, "
            "reviewing. Large tasks clear it easily and small ones are better done by your Controller directly. "
            f"We measured eight tasks of our own; figures vary with {WHAT_VARIES}, and Routemark shows you "
            "yours.") in page
    assert "Where it has run. On macOS, on Linux and on Windows through WSL2, on real providers." in page
    assert "Delegates. OpenCode, Prime and Pi come with skills." in page


# --- 4. the announcement draft ---------------------------------------------------------------------------------

def test_the_announcement_leads_with_the_measured_pages_own_figures():
    said = _announcement()
    assert ("What it saves: I measured eight tasks of my own both ways. A large task, about 350,000 tokens, "
            "saves about 36%. A small one, about 125,000 tokens, costs about 16% more. The bigger the task, the "
            f"bigger the saving. Figures vary with {WHAT_VARIES}. Every task and every figure: "
            "https://routemark.ai/measured") in said
    assert ("`routemark report` shows you your own: what each merged task cost your Controller, read from your "
            "own Controller sessions, beside the same figure for work your Controller did itself, where you "
            "recorded it with `routemark direct begin` and `routemark direct end`. Your numbers, measured, "
            "never estimated.") in said


def test_the_announcements_figures_are_the_measured_pages_own_sentences():
    measured = _page(REPO / "site" / "measured.html")
    for sentence in ("A large task, about 350,000 tokens, saves about 36%.",
                     "A small one, about 125,000 tokens, costs about 16% more.",
                     "The bigger the task, the bigger the saving."):
        assert sentence in measured, sentence
        assert sentence in _announcement(), sentence


# --- 5. under the walkthrough video ------------------------------------------------------------------------------

def test_the_walkthroughs_note_ends_at_the_time_cuts():
    assert ("Sample project, real delegation and merge. Caption-led, with no audio. Edited with time cuts.</p>"
            ) in LANDING.read_text()


# --- none of the five is said any more, anywhere a visitor reads ------------------------------------------------

@pytest.mark.parametrize("gone", [
    "promises no saving",
    "promises you no saving",
    "No promise that it pays",
    "What nobody knows yet",
    "Whether it pays for your work",
    "yours we have not seen",
    "We have never seen yours",
    "Another harness is untried",
    "not a savings benchmark",
])
def test_no_public_page_denies_the_products_value(gone):
    pages = _the_readme_and_the_draft()
    pages.update({page: _page(page) for page in sorted((REPO / "site").glob("*.html"))})
    assert not [str(page.relative_to(REPO)) for page, text in pages.items() if gone in text]


# === Group 2 (his "Yes, both groups", 2026-12-08): lines that ran the product down unasked ======================

MEASURED = REPO / "site" / "measured.html"


def _limits_strip() -> str:
    page = _flat(LANDING.read_text())
    strip = page[page.index('<ul class="stops-here">', page.index('id="limits"')):]
    return strip[:strip.index("</ul>")]


def test_the_limits_section_is_headed_before_you_install():
    page = _flat(LANDING.read_text())
    assert ("<h2>Before you install.</h2> <p class=\"big muted\">Where it runs today, and how a project is "
            "fenced.</p>") in page
    assert '<summary class="label">Learn more: platforms and limits in full</summary>' in page


def test_the_limits_strip_holds_only_limits():
    """Every item carries a red cross. Where it has run is said under "What varies", once."""
    strip = _limits_strip()
    assert re.findall(r"<strong>(.*?)</strong>", strip) == [
        "Windows only through WSL2.",
        "The sandbox and the image are measured on macOS, and off by default.",
        "Two Controllers, three delegates.",
    ]


def test_good_to_know_keeps_the_two_facts_a_person_needs():
    page = _flat(LANDING.read_text())
    block = page[page.index("<h3>Good to know</h3>"):]
    block = block[:block.index("</ul>")]
    assert re.findall(r"<strong>(.*?)</strong>", block) == [
        "An open project is not sandboxed.",
        "Your delegate's provider sees what the delegate reads.",
    ]


def test_the_landing_page_asks_for_reports_without_expecting_the_worst():
    page = _page(LANDING)
    assert ("Routemark sends us nothing unless you connect an organisation's key, so we hear how it went only "
            "when you tell us.") in page
    assert ("A run on a setup we have not tried is the most useful thing you can send, whether it went well or "
            "not.") in page
    assert "Ideas and fixes are welcome as issues; the repository says how we work." in page
    assert "We then rebuilt it from scratch as a product for any developer's machine." in page


def test_the_first_screen_and_the_readme_say_the_version_and_stop():
    assert "sandboxed and image projects on macOS. Version 0.1.</p>" in _flat(LANDING.read_text())
    readme = README.read_text()
    assert "## Before you install\n" in readme
    assert ("- **Version `0.1`.** Run on macOS, Linux and Windows through WSL2,\n  on real providers.\n"
            ) in readme


def test_the_announcement_closes_on_hearing_how_it_went():
    assert ("Routemark sends me nothing unless you connect an organisation's key, so I hear how it went only "
            "when you tell me. Tell me what happened on your machine:") in _announcement()


# === Group 4: three lines of the measured page ===================================================================

def test_the_measured_page_says_figures_vary_where_it_said_a_reading_not_a_law():
    assert ("This is eight tasks from one app, with one Controller and one delegate. Figures vary with "
            f"{WHAT_VARIES}.") in _page(MEASURED)


def test_the_measured_page_says_the_line_moves_and_stops():
    assert "A different app, Controller or delegate will move the line.</li>" in _flat(MEASURED.read_text())


def test_the_measured_pages_last_section_is_what_will_differ_for_you():
    page = _flat(MEASURED.read_text())
    assert '<li><a href="#not-told">What will differ for you</a></li>' in page
    assert "<h2>What will differ for you</h2>" in page


@pytest.mark.parametrize("gone", [
    "Here is where it stops",
    "The limits, said plainly",
    "It is early.",
    "with no warranty",
    "We have never seen your machine",
    "every limit, disclaimer and unknown",
    "Know this before you rely on it",
    "A person walked it through three times",
    "It can still have defects",
    "It comes with no warranty",
    "we do not know until you say so",
    "I do not know until you say so",
    "A run that went wrong is the most useful",
    "We do not take pull requests yet",
    "machines we have never seen",
    "This is an early release, 0.1.",
    "It is an early release",
    "It is a reading, not a law",
    "We do not know by how much",
    "What this does not tell you",
])
def test_no_promotional_page_runs_the_product_down(gone):
    """The docs page is a reference and keeps its one plain line, "This is an early release, numbered 0.1"."""
    pages = _the_readme_and_the_draft()
    pages.update({page: _page(page) for page in (LANDING, MEASURED, REPO / "site" / "team.html")})
    assert not [str(page.relative_to(REPO)) for page, text in pages.items() if gone in text]
