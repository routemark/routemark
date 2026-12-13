"""The write-up of the eight paired tasks says nothing the measured page does not.

`site/eight-tasks.html` is the first-person account of the measurement (the founder's
words, agreed section by section on 2026-12-13; his "Title A" and "A: /eight-tasks").
It retells figures that live on `site/measured.html`, and one section retells what other
vendors' tools do, which lives in the docs page's comparison section.

So nothing is written down twice here. Every figure this file checks is read from the
measured page as it stands and worked out again: the eight rows, the range of minutes,
the tally by the other count, the largest saving and the two rows past what was run. A
figure rounded up on the write-up, or one the measured page no longer shows, fails here.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGE = SITE / "eight-tasks.html"
MEASURED = SITE / "measured.html"
DOCS = SITE / "docs.html"
TITLE = "I did eight coding tasks twice to see when delegating from Claude Code pays"


def _words(path: Path) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", path.read_text())).split())


def _cells(path: Path, table_id: str) -> list[list[str]]:
    """The rows of one table of a page, each a list of its cells' words."""
    found = re.search(rf'<table id="{table_id}".*?</table>', path.read_text(), flags=re.S)
    assert found, f"{path.name} has no table with the id {table_id}"
    rows = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", found.group(0), flags=re.S):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S)
        rows.append([" ".join(html.unescape(re.sub(r"<[^>]+>", " ", cell)).split()) for cell in cells])
    return rows


def _measured_tasks() -> list[tuple[str, str, str]]:
    """Alone, delegated and "23% more" for each of the measured page's eight rows."""
    rows = []
    for row in _cells(MEASURED, "tasks"):
        if not re.fullmatch(r"[\d,]+", row[1]):
            continue
        share, way = re.search(r"\((\d+%)\)", row[3]).group(1), re.search(r"\b(more|less)\b", row[3]).group(1)
        rows.append((row[1], row[2], f"{share} {way}"))
    assert len(rows) == 8
    return rows


# --- the page itself ---------------------------------------------------------------------------------


def test_the_page_carries_the_agreed_title_within_the_cap_and_its_own_address():
    page = PAGE.read_text()
    head = page.split("</head>")[0]
    assert len(TITLE) <= 80, "a title a link-sharing site takes whole"
    assert re.findall(r"<h1>(.*?)</h1>", page, flags=re.S) == [TITLE]
    assert f"<title>{TITLE} | Routemark</title>" in head
    assert '<meta property="og:url" content="https://routemark.ai/eight-tasks">' in head
    assert "drafts/" not in page


def test_every_link_inside_the_site_lands_on_a_file_and_a_place_that_exist():
    for target in re.findall(r'href="([^":]+)"', PAGE.read_text()):
        name, _, place = target.partition("#")
        linked = SITE / name if name else PAGE
        assert linked.is_file(), target
        if place:
            assert f'id="{place}"' in linked.read_text(), target


def test_the_measured_page_sends_its_reader_to_the_write_up():
    assert re.search(rf'<a href="eight-tasks\.html">\s*{re.escape(TITLE)}\s*</a>',
                     " ".join(MEASURED.read_text().split()))


# --- the eight rows ----------------------------------------------------------------------------------


def test_the_eight_rows_are_the_measured_pages_rows():
    rows = [tuple(row[1:4]) for row in _cells(PAGE, "tasks") if re.fullmatch(r"[\d,]+", row[1])]
    assert rows == _measured_tasks()


def test_every_figure_on_the_page_is_a_figure_the_measured_page_shows():
    measured = _words(MEASURED)
    figures = set(re.findall(r"\d{1,3}(?:,\d{3})+|\d+%", _words(PAGE)))
    assert len(figures) > 30, "the page's figures were read"
    assert not sorted(figure for figure in figures if figure not in measured)


def test_the_sentences_about_the_line_are_the_measured_pages_own():
    page, measured = _words(PAGE).lower(), _words(MEASURED).lower()
    for said in ("a large task, about 350,000 tokens, saves about 36%",
                 "a small one, about 125,000 tokens, costs about 16% more.",
                 "the bigger the task, the bigger the saving.",
                 "about 100,000 tokens whatever its size, plus about 36 for every 100 the task would have cost it alone.",
                 "no delegated task came in under 145,000."):
        assert said in measured, said
        assert said in page, said


# --- figures the write-up words for itself, worked out again from the measured page -----------------


def test_the_largest_task_and_the_two_rows_past_it_are_said_as_the_measured_page_has_them():
    page = _words(PAGE)
    alone, _, cost = max(_measured_tasks(), key=lambda row: int(row[0].replace(",", "")))
    share, way = cost.split()
    assert way == "less"
    about = f"{round(int(alone.replace(',', '')), -3):,}"
    assert f"The largest of the eight I ran saved {share}" in page
    assert f"The largest task I ran, about {about} tokens, saved {share}" in page
    past = {row[0].split()[0]: re.search(r"\((\d+%)\)", row[2]).group(1)
            for row in _cells(MEASURED, "sizes") if row[-1] == "larger than anything we ran"}
    assert list(past) == ["400,000", "500,000"]
    assert (f"It puts a 400,000-token task at about {past['400,000']} saved and a 500,000-token one at about "
            f"{past['500,000']}. Both are larger than anything I ran, so they are the line's figures, not "
            "measured ones.") in page


def test_the_minutes_are_the_range_of_the_measured_pages_eight():
    minutes = re.findall(r"(\d+) minutes delegated, (\d+) alone", _words(MEASURED))
    assert len(minutes) == 8
    delegated, alone = [int(d) for d, _ in minutes], [int(a) for _, a in minutes]
    assert all(d > a for d, a in zip(delegated, alone))
    assert (f"Delegating was slower every time: {min(delegated)} to {max(delegated)} minutes, against "
            f"{min(alone)} to {max(alone)} alone.") in _words(PAGE)


def test_the_tally_by_the_other_count_is_counted_from_the_measured_pages_table():
    by_record = [row[2] for row in _cells(MEASURED, "counts")[1:]]
    assert len(by_record) == 8
    even = sum("(even)" in cell for cell in by_record)
    saved = sum("less" in cell and "(even)" not in cell for cell in by_record)
    more = sum("more" in cell and "(even)" not in cell for cell in by_record)
    number = {2: "two", 4: "four"}
    assert (f"by Routemark's own record of each task, {number[saved]} of the eight saved, {number[even]} came "
            f"out even and {number[more]} cost more.") in _words(PAGE)
    assert '<a href="measured.html#changed">' in PAGE.read_text()


# --- what it says of other vendors' tools is what the docs page says ---------------------------------


def test_what_is_said_of_other_tools_is_in_the_docs_pages_comparison():
    compare = re.search(r'<section id="compare">.*?</section>', DOCS.read_text(), flags=re.S).group(0)
    compare = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", compare)).split())
    page = _words(PAGE)
    for said in ("with nothing to install",
                 "usage counts toward the same limits as your main conversation",
                 "OpenAI says switching models does not restore allowance in a shared usage pool",
                 "ask Codex for a review or hand it a task",
                 "the quickest way to try"):
        assert said in compare, said
        assert said in page, said
