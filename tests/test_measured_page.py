"""The page of measured tasks says what was measured, and nothing rounder.

The founder's paired tasks (2026-12-04 to 2026-12-07): eight real tasks, each done once
delegated and once by the Controller alone. Their figures are published on a page of
their own, `site/measured.html` (his "Its own page", 2026-12-07), and the page carries a
table of expected savings by task size that he asked for (his "Keep them, marked").

That table is not a measurement: it is a straight line through the eight rows. So what
is held here is the arithmetic. The eight rows are written once, below; every figure the
page shows for a task, every total, every row of the size table and every summary
percentage is worked out from them again, and the page has to agree. An edit that
rounds a figure up, or a row added past what was measured without saying so, fails here.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PAGE = REPO / "site" / "measured.html"
LANDING = REPO / "site" / "index.html"

# Fresh tokens of the whole Controller session: alone, delegated. In the page's order,
# smallest task first. Beside each, the saving by Routemark's own record of the task,
# the count the page shows second.
PAIRS = [
    (122_704, 150_502, -28_364),
    (136_960, 150_603, -43),
    (140_323, 145_775, -7_247),
    (167_427, 157_454, -11_552),
    (196_192, 151_805, 49_900),
    (239_170, 190_093, -29_745),
    (263_853, 209_817, 1_124),
    (357_992, 221_210, 105_644),
]
SIZES = (100_000, 125_000, 150_000, 175_000, 200_000, 250_000, 300_000, 350_000, 400_000, 500_000)
ABOUT_EVEN = 5_000


def _cells(table_id: str) -> list[list[str]]:
    """The rows of one table of the page, each a list of its cells' words."""
    page = PAGE.read_text()
    found = re.search(rf'<table id="{table_id}".*?</table>', page, flags=re.S)
    assert found, f"the page has no table with the id {table_id}"
    rows = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", found.group(0), flags=re.S):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S)
        rows.append([" ".join(html.unescape(re.sub(r"<[^>]+>", " ", cell)).split()) for cell in cells])
    return rows


def _words() -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", PAGE.read_text())).split())


def _line() -> tuple[float, float]:
    """The straight line through the eight rows: delegated = a + b x alone."""
    count = len(PAIRS)
    mean_alone = sum(alone for alone, _, _ in PAIRS) / count
    mean_delegated = sum(delegated for _, delegated, _ in PAIRS) / count
    slope = (sum((alone - mean_alone) * (delegated - mean_delegated) for alone, delegated, _ in PAIRS)
             / sum((alone - mean_alone) ** 2 for alone, _, _ in PAIRS))
    return mean_delegated - slope * mean_alone, slope


def _said(saving: int, of: int) -> str:
    """A saving as the page words it: fewer tokens is "less", more tokens is "more"."""
    share = round(100 * abs(saving) / of)
    return f"{abs(saving):,} {'less' if saving > 0 else 'more'} ({share}%)"


# --- the eight tasks -------------------------------------------------------------------------------


def test_every_task_is_a_row_with_both_figures_and_the_saving_or_the_loss():
    rows = [row for row in _cells("tasks") if row and re.fullmatch(r"[\d,]+", row[1])]
    assert len(rows) == len(PAIRS), "the eight tasks, and no row that adds them"
    for row, (alone, delegated, _) in zip(rows, PAIRS):
        assert row[1:4] == [f"{alone:,}", f"{delegated:,}", _said(alone - delegated, alone)], row


def test_no_figure_over_all_eight_is_anywhere_on_the_page():
    """His "Yes, remove it", 2026-12-08: the row that added the eight carried the figure he had taken
    out of the short answer. Every task stays a row; nothing over all of them is printed."""
    words = _words()
    alone = sum(alone for alone, _, _ in PAIRS)
    delegated = sum(delegated for _, delegated, _ in PAIRS)
    for figure in (alone, delegated, alone - delegated):
        assert f"{figure:,}" not in words, figure
    assert f"({round(100 * (alone - delegated) / alone)}%)" not in " ".join(
        " ".join(row) for row in _cells("tasks"))


def test_a_loss_is_published_like_a_saving():
    lost = [row for row in _cells("tasks") if len(row) > 3 and " more " in row[3]]
    assert len(lost) == sum(1 for alone, delegated, _ in PAIRS if delegated > alone) == 3


def test_both_counts_are_shown_for_every_task():
    rows = [row for row in _cells("counts") if row and re.search(r"\d", row[1])]
    assert len(rows) == len(PAIRS)
    for row, (alone, delegated, by_the_record) in zip(rows, PAIRS):
        whole = alone - delegated
        assert row[1].startswith(f"{abs(whole):,} {'less' if whole > 0 else 'more'}"), row
        assert row[2].startswith(f"{abs(by_the_record):,} {'less' if by_the_record > 0 else 'more'}"), row


# --- the size table: a line through the eight, and said to be one ------------------------------------


def test_the_size_table_is_the_line_through_the_eight_rows():
    start, slope = _line()
    rows = [row for row in _cells("sizes") if row and re.fullmatch(r"[\d,]+( tokens)?", row[0])]
    assert [int(re.sub(r"\D", "", row[0])) for row in rows] == list(SIZES)
    for row, alone in zip(rows, SIZES):
        delegated = start + slope * alone
        saving = alone - delegated
        assert row[1] == f"{round(delegated, -3):,.0f}", row
        if abs(saving) < ABOUT_EVEN:
            assert row[2] == "about even", row
        else:
            share = round(100 * abs(saving) / alone)
            assert row[2] == f"{round(abs(saving), -3):,.0f} {'less' if saving > 0 else 'more'} ({share}%)", row


def test_a_row_past_what_was_measured_says_so():
    smallest = min(alone for alone, _, _ in PAIRS)
    largest = max(alone for alone, _, _ in PAIRS)
    rows = [row for row in _cells("sizes") if row and re.fullmatch(r"[\d,]+( tokens)?", row[0])]
    for row, alone in zip(rows, SIZES):
        marked = "anything we ran" in row[3]
        assert marked == (alone < smallest or alone > largest), row
    assert sum(1 for row in rows if "anything we ran" in row[3]) == 3


def test_the_page_says_the_size_table_is_a_guess_and_how_far_the_rows_sat_from_it():
    start, slope = _line()
    words = _words()
    assert "educated guess" in words
    assert "not eight more measurements" in words
    furthest = max(abs(delegated - (start + slope * alone)) for alone, delegated, _ in PAIRS)
    assert 17_000 < furthest < 18_000, "the page says every row sat within 18,000 of the line"
    assert "within 18,000 tokens of the line" in words


# --- the sentences at the top ----------------------------------------------------------------------


def _the_short_answer() -> str:
    """The first section of the page as it is written, tags and all."""
    found = re.search(r'<section id="answer">.*?</section>', PAGE.read_text(), flags=re.S)
    assert found, "the page has no short answer"
    return found.group(0)


def test_the_short_answer_names_two_tasks_and_no_figure_over_all_of_them():
    """His words, 2026-12-08: no average, since everyone's is different. The largest task and the
    smallest are each one measured row, and the reader is sent to the sizes for the rest."""
    answer = _the_short_answer()
    words = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", answer)).split())
    assert "On sizable tasks, yes. On small ones, no." in words
    assert "about 150,000 tokens" in words
    assert "We took some real tasks from an app we are building" in words
    # The two figures are the size table's own, at its largest and smallest rows inside what was
    # measured: the sentence sends the reader to that table, and he looked for them there.
    start, slope = _line()
    measured = [size for size in SIZES if min(PAIRS)[0] <= size <= max(PAIRS)[0]]
    large, small = max(measured), min(measured)
    saves = round(100 * (large - (start + slope * large)) / large)
    costs = round(100 * ((start + slope * small) - small) / small)
    assert f"A large task, about {large:,} tokens, saves about {saves}%" in words
    assert f"A small one, about {small:,} tokens, costs about {costs}% more" in words
    # His words, the same day: as the task grows the saving grows, and the page is selling. The figure
    # is the line's own: of every extra token of task, the share delegating does not cost the plan.
    more_saved = round((1 - slope) * 100_000, -3)
    assert "The bigger the task, the bigger the saving" in words
    assert f"every extra 100,000 tokens of task adds about {more_saved:,.0f} to what delegating saves" in words
    assert 'href="#expect"' in answer, "the two figures send the reader to the sizes"
    over_all = sum(alone - delegated for alone, delegated, _ in PAIRS) / sum(alone for alone, _, _ in PAIRS)
    assert f"{round(100 * over_all)}%" not in words, "no figure over all the tasks in the short answer"
    assert "average" not in words.lower()


def test_the_advice_is_three_bands_and_never_a_setting():
    words = _words()
    assert "no setting for it" in words
    for band in ("under about 125,000", "Between about 125,000 and 200,000", "Above about 200,000"):
        assert band in words, band
    assert "counts, not a confidence figure" in words


# --- the landing page no longer says nothing is published -------------------------------------------


def test_the_landing_page_sends_its_reader_to_the_measured_tasks():
    landing = LANDING.read_text()
    assert "publish none" not in " ".join(landing.split())
    assert landing.count('href="measured.html"') >= 2
