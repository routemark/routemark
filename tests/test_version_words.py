"""The number the public pages give the release (the founder's "A: say 0.1", 2026-12-02).

Five public sentences named `0.1.0`: one in the README, three on the landing page, one on the docs page. From
`0.1.1` on they say `0.1`, which is true of every release in that series, so a small release changes no page.
Each sentence is pinned where it is, to its last character: "0.1." is also how "0.1.0." begins, and a test that
only looked for the words would pass on the old page. The landing page's early-release item is pinned in
`tests/test_setup_fix_words.py`, with the rest of its sentence.
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
SITE = REPO / "site" / "index.html"
DOCS_PAGE = REPO / "site" / "docs.html"


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_the_readme_says_an_early_release_0_1():
    assert "- **It is an early release, `0.1`.** Run on macOS, Linux and Windows through WSL2," in README.read_text()


def test_the_landing_pages_first_screen_ends_on_an_early_release_0_1():
    page = _flat(SITE.read_text())
    assert "sandboxed and image projects on macOS. This is an early release, 0.1.</p>" in page


def test_the_landing_pages_limits_strip_says_version_0_1():
    page = _flat(SITE.read_text())
    assert "<li><strong>It is early.</strong> <span>Version <code>0.1</code>, with no warranty.</span></li>" in page


def test_the_docs_page_says_an_early_release_numbered_0_1():
    page = _flat(DOCS_PAGE.read_text())
    assert "<li><strong>This is an early release</strong>, numbered <code>0.1</code>.</li>" in page
