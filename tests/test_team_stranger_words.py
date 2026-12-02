"""The public team page's steps to a key, after the stranger's team run (2026-11-24): a lead who followed "Getting a
key" to its last step had a member connected and nothing sent, because no project named the organisation. The
founder's "Yes to all three" (2026-11-25) to the words sheet's item 3a
(`docs/reviews/team-stranger-run-2026-11-24/WORDS.md`): step 4 reworded, a fifth step, and the closing paragraph
keeping one sentence. Each assertion reads the section it means.
"""
from __future__ import annotations

import re
from pathlib import Path

TEAM_PAGE = Path(__file__).resolve().parents[1] / "site" / "team.html"


def _the_key_section() -> str:
    page = TEAM_PAGE.read_text()
    return page[page.index('<section id="key">'):].split("</section>")[0]


def _steps() -> list[str]:
    return re.findall(r"<li>(.*?)</li>", _the_key_section(), re.S)


def _words(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", "", html).replace("&quot;", '"').split())


def test_the_fourth_step_says_it_connects_the_machine():
    steps = _steps()
    assert _words(steps[3]) == "Connect and start sending connects the machine.", steps
    assert not any("Connect and start sending completes it." in _words(step) for step in steps), steps


def test_the_fifth_step_says_each_project_names_the_organisation():
    steps = _steps()
    assert len(steps) == 5, steps
    assert _words(steps[4]) == (
        "Each project whose work belongs on the organisation's record gets one line at the top of its "
        'routemark.toml, above [checks]: org = "northwind", with the organisation\'s short name in place of '
        "northwind. A project without that line sends nothing, whatever key is on the machine. The developer "
        "docs say more."), steps[4]
    for marked in ("<code>routemark.toml</code>", "<code>[checks]</code>", '<code>org = "northwind"</code>',
                   '<a href="docs.html#files">developer docs</a>'):
        assert marked in steps[4], (marked, steps[4])


def test_the_paragraph_after_the_steps_keeps_one_sentence():
    section = _the_key_section()
    paragraph = section[section.index("</ol>"):]
    assert [_words(found) for found in re.findall(r"<p>(.*?)</p>", paragraph, re.S)] == [
        "A key is never put in through the command line."], paragraph
