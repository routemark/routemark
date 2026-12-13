"""The docs page says how Routemark compares with the tools a reader already knows.

The founder's "A: all eight" of 2026-12-12 (item 4 of the first-impression round) and his "Yes, apply" to the
words the same day: one section, second on the page, naming Claude Code's own subagents, Codex's own
subagents, OpenAI's Codex plugin and model routers; what each does well, when to choose it, and what
Routemark adds. The sentences about another vendor's tool were read at that vendor's own page on the day.
A change to any sentence here is shown to him first.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
DOCS = SITE / "docs.html"

THE_SECTION = (
    "How it compares",
    "Several tools let one coding agent hand work to another model. They solve different problems. This is "
    "where each fits, as their own pages described them on 12 December 2026.",
    "Claude Code's own subagents. A subagent can run on a smaller Claude model, in its own worktree, with "
    "nothing to install. Its usage counts toward the same limits as your main conversation. Choose it when "
    "you want to stay on Claude's models. Routemark's delegate runs on another provider's model, under its "
    "own login.",
    "Codex's own subagents. A subagent can run on a smaller OpenAI model, with nothing to install. OpenAI "
    "says switching models does not restore allowance in a shared usage pool. Choose it when you want to "
    "stay on OpenAI's models. Routemark's delegate runs on another provider's model, under its own login.",
    "OpenAI's Codex plugin for Claude Code. It lets Claude Code ask Codex for a review or hand it a task. "
    "Choose it when you hold both plans and want a second trusted model's opinion. Routemark is for the "
    "other case: the work goes to a lower-cost model, and the model you trust reviews it.",
    "Model routers and gateways. A router points Claude Code or Codex itself at another provider's model. "
    "It is the quickest way to try another model, and the right choice when you want that model running "
    "the whole session. With Routemark the session stays on the model you trust. Only the task you hand "
    "over runs elsewhere, in a private copy, and comes back for review.",
    "What Routemark adds in each case. The delegate works in a private copy of your repository. Checks run "
    "on its result. Nothing merges without a review on record, unless you waive it yourself. routemark "
    "report shows what each merged task cost your Controller.",
    "What it costs you. A delegated task takes longer, and a small task is better done directly. What we "
    "measured on our own tasks is on the measured page.",
)


def _flat(text: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", text)).split())


def _the_section() -> str:
    found = re.search(r'<section id="compare">(.*?)</section>', DOCS.read_text(), flags=re.S)
    assert found, "the docs page has no section with the id 'compare'"
    return found.group(1)


def test_the_section_says_each_sentence_as_he_approved_it():
    said = _flat(_the_section())
    for sentence in THE_SECTION:
        assert sentence in said


def test_the_section_says_nothing_he_did_not_approve():
    assert _flat(_the_section()) == " ".join(THE_SECTION)


def test_the_section_is_second_on_the_page_and_second_in_the_list():
    page = DOCS.read_text()
    assert re.findall(r'<section id="([a-z]+)"', page)[:3] == ["idea", "compare", "words"]
    in_the_list = re.findall(r'<li><a href="#([a-z]+)">([^<]+)</a></li>', page)
    assert in_the_list[:3] == [("idea", "The idea in one minute"), ("compare", "How it compares"),
                               ("words", "The words")]


def test_the_measured_page_it_points_to_is_a_page_of_the_site():
    link = re.search(r'<a href="([^"]+)">the measured page</a>', _the_section())
    assert link and (SITE / link.group(1)).is_file()
