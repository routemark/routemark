"""The setup round's fix pass (2026-11-03): the founder's answers J3, J4 and J6 and the corrections C1 and C2 of
`docs/reviews/setup-round-2026-11-02/TRIAGE.md`, each sentence pinned in the cell or section it is in
(`docs/reviews/setup-round-2026-11-02/WORDS-FIX.md` holds them old and new). No assertion here says a string is
absent from a whole page.
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
SITE = REPO / "site" / "index.html"
DOCS_PAGE = REPO / "site" / "docs.html"
TERMS = REPO / "site" / "terms.html"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _between(text: str, start: str, end: str) -> str:
    assert start in text, start
    after = text[text.index(start):]
    assert end in after, end
    return after[:after.index(end)]


def _li(text: str, opening: str) -> str:
    """The one list item that opens with these words."""
    assert text.count(opening) == 1, opening
    return _between(text, opening, "</li>")


# --- J3 (A), reworded for 0.1.0 on his yes of 2026-11-16 ------------------------------------------------------------------------------------


def test_the_readmes_early_release_line_says_a_person_walked_it_through_and_that_it_can_have_defects():
    early = _between(_flat(README.read_text()), "- **This is an early release**", "## Removing it")
    assert ("A person walked it through three times: Claude Code on a Mac with no delegate at all, "
            "Codex on that Mac, and Claude Code on Linux. It can still have defects, and a later release can "
            "change how a command behaves.") in early


def test_the_landing_pages_early_release_item_says_a_person_walked_it_through_and_that_it_can_have_defects():
    early = _li(_flat(SITE.read_text()), "<li><strong>This is an early release.</strong>")
    assert "It is numbered <code>0.1.0</code>. A person walked it through three times. It can still have defects." in early


# --- J4 (A): the image on the landing page's front ---------------------------------------------------------------


def test_the_landing_pages_hero_names_image_projects():
    hero = _between(_flat(SITE.read_text()), '<p class="terms">', "</p>")
    assert ("Open projects run on macOS, Linux, and Windows through WSL2; sandboxed and image projects on macOS. "
            "This is an early release, 0.1.0.") in hero


def test_the_landing_pages_limits_strip_says_the_sandbox_and_the_image_are_measured_on_macos():
    strip = _between(_flat(SITE.read_text()), '<ul class="stops-here">', "</ul>")
    item = _li(strip, "<li><strong>The sandbox and the image")
    assert ("<li><strong>The sandbox and the image are measured on macOS, and off by default.</strong> <span>On an "
            "open project the delegate can see what you can see.</span>") in item + "</li>"


def test_the_landing_pages_windows_detail_says_where_image_projects_run():
    item = _li(_flat(SITE.read_text()), "<li><strong>Windows works through WSL2 only.</strong>")
    assert ("Sandboxed projects run on macOS only. Image projects run wherever <code>docker</code> answers, measured "
            "for real on macOS with colima only.</span>") in item


# --- J6 (A): the terms page's credential sentence ---------------------------------------------------------------


def test_the_terms_pages_credentials_item_says_the_one_value_routemark_holds():
    item = _li(_flat(TERMS.read_text()), "<li><strong>Your credentials.</strong>")
    assert ("<li><strong>Your credentials.</strong> You give a credential to the harness's own login, and Routemark "
            "never handles its value. An API key you export for a provider the proxy carries is the one value "
            "Routemark holds, on your machine, and it never writes it anywhere.") == item


# --- C1 and C2 (TRIAGE.md, P3): the image's user and where the image comes from ----------------------------------
# `image.py` passes no `--user` and Routemark's recipes set no `USER`, so a recipe's delegate runs as root and an
# image of the user's own as the user its Dockerfile sets; `image.the_image_named` reads a lead's floor first, an
# image by name and digest.


def test_the_docs_pages_image_note_says_who_the_delegate_runs_as():
    note = _between(_between(_flat(DOCS_PAGE.read_text()), '<section id="image">', "</section>"),
                    '<div class="note">', "</div>")
    assert ("<div class=\"note\"><p>The delegate runs as root inside a container from Routemark's recipes; an image of "
            "your own runs as the user its Dockerfile sets, and the files it makes are that user's. On colima a root "
            "delegate's files land in the copy as your own; on a Linux machine's own Docker they land as root's, and you cannot "
            "remove a folder it made. So the image containment is made for macOS runtimes today.</p>") == note


def test_the_docs_page_says_the_image_can_be_one_a_lead_pinned():
    section = _between(_flat(DOCS_PAGE.read_text()), '<section id="image">', "</section>")
    assert ("The image is one you build on this machine from one of Routemark's recipes, one the project's file "
            "names, or one your organisation's lead pinned by digest.") in section
