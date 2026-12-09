"""The words of the window of days, as the founder approved them on 2026-12-08 (MEAS-10, CON-1, AUTO-6).

The report's and the page's own sentences are pinned beside their code (`tests/test_report_window.py`,
`tests/test_console_page_window.py`). This file pins the rest of the sheet word for word: the reference's two
places, `routemark report --help`, the console's answer to an address that is not two days, the changelog's
entry and the site's two sentences. One rule runs through the sheet: the report already says "window" for a
task's own stretch, so no sentence a user reads says "window" for the days.
"""

from __future__ import annotations

import re
from pathlib import Path

from routemark import cli, console

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "src" / "routemark" / "shipped" / "routemark" / "REFERENCE.md"
SHIPPED = ROOT / "src" / "routemark" / "shipped"


def _flat(text: str, markup: bool = False) -> str:
    """One line of single spaces: the words as they are read. `markup` takes a page's tags out first; a
    skill's `<...>` blanks are words and stay."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text) if markup else text).strip()


THE_ACCOUNT = (
    "Where the stretch began on an earlier day, give the report its days, `routemark report --from <the day the "
    "stretch began>` (a day is written YYYY-MM-DD; `--to` gives a last day): it then counts only the tasks that "
    "closed in them. There is no session record and no \"waiting\" section to read off: the account is yours to "
    "write from what you did."
)
NO_SESSION = (
    "not something Routemark counts. The report can be given a first and a last day and knows nothing of a "
    "session. - `routemark report [--project <dir>] [--from <day>] [--to <day>]` gives the totals: chains, attempts,"
)


def test_the_reference_says_the_reports_days_in_both_places():
    reference = _flat(REFERENCE.read_text())
    assert reference.count(THE_ACCOUNT) == 1
    assert reference.count(NO_SESSION) == 1


def test_no_shipped_skill_says_there_is_no_since():
    for path in sorted(SHIPPED.rglob("*.md")):
        assert "--since" not in path.read_text(), path


def test_the_reports_help_says_each_day():
    said = _flat(cli._parser().parse_args  # noqa: SLF001 -- the parser is the one place the help is written
                 .__self__._subparsers._group_actions[0].choices["report"].format_help())
    assert ("the first day to count, written YYYY-MM-DD: only the tasks that closed on or after it are "
            "counted") in said
    assert ("the last day to count, written YYYY-MM-DD: only the tasks that closed on or before it are "
            "counted") in said
    assert "window" not in said


def test_the_console_answers_an_address_that_is_not_two_days_in_these_words():
    assert console.WINDOW_NOT_READ == (b"These days could not be read: give from and to, each at most once, as a "
                                       b"day written YYYY-MM-DD, the first not after the last.\n")


CHANGELOG_ENTRY = (
    "- **`routemark report` and the console can count the tasks of chosen days.** `routemark report --from "
    "2026-11-01 --to 2026-11-30` counts only the tasks that closed in those days, each placed whole, with every "
    "attempt it had, by the day it closed on this machine's own clock; either day can be left out. The console "
    "offers this month, this quarter, the year to date, the last 30, 60 or 90 days, or days you choose, says the "
    "days beside every figure, and keeps the choice in the page's address. With no days given, both show the "
    "whole record, as before. `routemark discover` and what a machine sends to an organisation are unchanged."
)


def test_the_changelog_says_it_once():
    assert _flat((ROOT / "CHANGELOG.md").read_text()).count(CHANGELOG_ENTRY) == 1


def test_the_sites_docs_page_says_the_two_sentences():
    docs = _flat((ROOT / "site" / "docs.html").read_text(), markup=True)
    assert ("routemark report --from 2026-11-01 --to 2026-11-30 counts only the tasks that closed in those "
            "days. Either day can be left out.") in docs
    assert ("the track record. Its figures can be narrowed to this month, this quarter, the year to date, the "
            "last 30, 60 or 90 days, or days you choose. Without a key, it changes nothing of yours.") in docs
