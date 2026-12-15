"""What a person meets after the first task: a real one, and an easy way to say how it went.

The founder's "Yes, apply all four with this wording" (2026-12-15), after two outside reviews of the promotion plan
(`docs/reviews/marketing-strategy-2026-12-12/`). Both said the first task shows Routemark on work too small to gain
from it, and that only a problem had somewhere to go. His own point with it: the figures come from an experiment
and are not a ceiling.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
LANDING = REPO / "site" / "index.html"
MEASURED = REPO / "site" / "measured.html"
FORM = REPO / ".github" / "ISSUE_TEMPLATE" / "how-it-went.yml"
TO_THE_FORM = "https://github.com/routemark/routemark/issues/new?template=how-it-went.yml"
WHAT_VARIES = "your project, your technology and the kind of task"

THE_REAL_TASK = (
    "Using Routemark, add this folder as a project if it is not one yet. Then estimate what the task below would "
    "cost you alone, and tell me whether it is worth delegating. If I say yes, delegate it to Pi, review the result "
    "and merge it if it is good. Then run `routemark report` and show me what it cost you. The task:"
)


def _as_read(path: Path) -> str:
    """A page as a person reads it: code in backticks, no other markup, one space between words."""
    text = re.sub(r"</?code>", "`", path.read_text())
    text = re.sub(r"</?(?:a|strong)\b[^>]*>", "", text)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


# --- 1. a real task after the first one ---------------------------------------------------------------------------

def test_the_first_task_is_followed_by_a_real_one():
    read = _as_read(LANDING)
    assert ("Now a real one. Routemark pays on substantial work: a feature that crosses several files or layers, "
            "not a one-file change. Pick one from your own list, open your Controller in that project, and paste "
            "this with your task at the end.") in read
    assert THE_REAL_TASK in read
    assert read.index("Then a first task.") < read.index("Now a real one.") < read.index("Set up by hand")


def test_the_real_task_is_copied_as_the_page_shows_it():
    copied = [html.unescape(text) for text in
              re.findall(r'<button class="copy"[^>]*data-copy="([^"]*)"', LANDING.read_text())]
    assert THE_REAL_TASK + " " in copied, "the copy ends with a space, where the reader's own task goes"


def test_the_figures_are_said_to_be_an_experiments_and_not_a_limit():
    assert ("These figures come from our own experiment: eight tasks, each done twice. The three largest saved 20% "
            "to 38% of the Controller's usage. The biggest task saved the most, and the saving was still growing "
            "with size, so 38% is where our test stopped, not a limit. Figures vary with "
            f"{WHAT_VARIES}, and Routemark shows you your own.") in _as_read(LANDING)


def test_the_three_largest_tasks_on_the_measured_page_saved_what_the_landing_page_says():
    pairs = [tuple(int(figure.replace(",", "")) for figure in figures) for figures in
             re.findall(r">(\d{3},\d{3})<.*?>(\d{3},\d{3})<", _table("eight"))]
    assert len(pairs) == 8
    saved = {alone: round(100 * (alone - delegated) / alone) for alone, delegated in pairs}
    largest = sorted(saved)[-3:]
    assert min(saved[alone] for alone in largest) == 20 and max(saved[alone] for alone in largest) == 38
    assert saved[largest[-1]] == max(saved.values()), "the biggest task saved the most"


# --- 2. somewhere to say how it went ------------------------------------------------------------------------------

def test_both_pages_send_a_reader_to_the_form_and_the_form_is_in_the_tree():
    assert FORM.is_file(), "the link opens this file's form"
    assert f"[Tell us how it went]({TO_THE_FORM})" in README.read_text()
    page = LANDING.read_text()
    assert page.count(TO_THE_FORM) == 2, "once after the real task, once in the section on reports"
    assert "Then tell us how it went: three questions, whether it went well or not." in _as_read(LANDING)
    assert "[Report a problem](https://github.com/routemark/routemark/issues)" in README.read_text()


def test_the_section_on_reports_says_what_is_asked_and_that_the_answer_is_public():
    read = _as_read(LANDING)
    assert ("Answer three questions: what you asked for, how far it got, and whether you would use it again. It "
            "opens a public issue on GitHub, so you need an account there. A run on a setup we have not tried is "
            "the most useful thing you can send, whether it went well or not.") in read
    assert "Open an issue and say what you ran" not in read


def test_the_form_asks_three_questions_and_a_fourth_that_is_optional():
    form = FORM.read_text()
    asked = re.split(r"\n  - type: ", form)[1:]
    assert [part.split("\n", 1)[0] for part in asked] == ["markdown", "textarea", "dropdown", "textarea", "textarea"]
    assert ["required: true" in part for part in asked] == [False, True, True, True, False]
    for said in ("What did you ask Routemark to do?", "How far did it get?",
                 "Would you use it again? Why, or why not?", "Your setup (optional)",
                 "I did not get as far as a run", "This page is public", "SECURITY.md"):
        assert said in form, said


# --- 3. the measured page: how many tasks the two counts disagree on ----------------------------------------------

def _table(which: str) -> str:
    page = MEASURED.read_text()
    tables = re.findall(r"<table\b.*?</table>", page, re.S)
    if which == "counts":
        return next(table for table in tables if 'id="counts"' in table)
    return next(table for table in tables if "357,992" in table and "221,210" in table)


def _outcome(cell: str) -> str:
    if "even" in cell:
        return "even"
    return "more" if "more" in cell else "less"


def test_the_page_names_every_task_the_two_counts_disagree_on():
    rows = [[re.sub(r"<[^>]+>", "", cell).strip() for cell in re.findall(r"<td\b.*?</td>", row, re.S)]
            for row in re.findall(r"<tr\b.*?</tr>", _table("counts"), re.S)]
    rows = [row for row in rows if len(row) == 3]
    assert len(rows) == 8
    differ = [task for task, whole, record in rows if _outcome(whole) != _outcome(record)]
    assert differ == ["Multiplying decimals", "Export and deletion check", "Word cards", "Drift and frustration"]
    assert ("That change moved two of the six rows we had then: the decimal-multiplying task from even to a loss of "
            "13,643, and the word-card task from a loss of 29,745 to a saving of 49,077. With all eight in, the two "
            "counts disagree on two more: the export and deletion check (11,552 more by Routemark's record, 9,973 "
            "less by the whole session), and drift and frustration (even by the record, 54,036 less by the whole "
            "session).") in _as_read(MEASURED)


# --- 4. the README says what the report shows ---------------------------------------------------------------------

def test_the_readme_says_routemark_shows_your_figures_and_not_that_it_measures_a_saving():
    readme = " ".join(README.read_text().split())
    assert f"Figures vary with {WHAT_VARIES}, and Routemark shows you yours." in readme
    assert "Routemark measures yours" not in readme
