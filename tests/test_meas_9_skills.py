"""MEAS-9 in the shipped skills: only what the round made false is reworded, and one paragraph is added.

`progress` no longer says "reported a cost of N, in its own unit", so the two sentences of the
Prime skill and its report that quoted that line are reworded, in the words the founder was shown.
The loop's reference gains one short paragraph where it describes a run's end, in the approved
sentences' own words: the same ones `progress.used_said` says, which
`tests/test_meas_9_used_said.py` holds to the letter.
"""

from __future__ import annotations

from routemark import skills
from test_meas_9_used_said import FIRST, FOURTH, SECOND, THIRD

CARRIED_ON = "This carries on a session of 704,234 tokens. Every step of this attempt sends all of that again."


def _flat(name: str) -> str:
    return " ".join((skills.packaged_dir() / name).read_text().split())


def test_the_prime_skill_says_routemark_says_no_figure_for_a_cost_of_0():
    assert ("Through `ollama-cloud` Prime reported a cost of 0 on every call, so Routemark says no figure for it: "
            "a 0 is Prime's number, not a saving and not a price. Read the tokens.") in _flat("routemark-prime/SKILL.md")


def test_the_prime_report_says_routemark_says_no_figure_for_those_runs():
    assert ("Prime's `cost` object was all zeros on every call, so Routemark says no figure for those runs: a 0 is "
            "Prime's number, not a saving and not a price. Tokens are the figure to read.") \
        in _flat("routemark-prime/REPORT.md")


def test_no_shipped_file_still_quotes_the_line_progress_no_longer_says():
    for gone in ("its own unit", "says it reported a cost", "reported a cost of 0.00"):
        said = [str(path.relative_to(skills.packaged_dir())) for path in skills.packaged_dir().rglob("*.md")
                if gone in " ".join(path.read_text().split())]
        assert not said, f"still says {gone!r}: {said}"


def test_the_reference_says_what_a_runs_end_prints_in_the_approved_sentences():
    text = _flat("routemark/REFERENCE.md")
    for sentence in (FIRST, SECOND, THIRD, FOURTH, CARRIED_ON):
        assert f'"{sentence}"' in text, f"the reference does not quote: {sentence}"


def test_the_paragraph_is_where_the_reference_describes_a_runs_end_and_adds_no_rule():
    text = (skills.packaged_dir() / "routemark" / "REFERENCE.md").read_text()
    ending = text.index("**On a run that has ended, `routemark wait` prints the ending lines")
    paragraph = text.index("**The ending lines say what the attempt used**")
    carried_on = text.index("**A run stopped to change its course is carried on, not started again.**")
    assert ending < paragraph < carried_on, "the paragraph is not where a run's end is described"
    said = " ".join(text[paragraph:carried_on].split())
    assert "Nothing stops, holds or waits on any of it" in said
    assert "where any of it cannot be worked out it is left out" in said
    # One short paragraph: nothing else was added to a skill.
    assert text[paragraph:carried_on].strip().count("\n\n") == 0, "it is more than one paragraph"


# The fifth with the numbers he was shown it with on 2026-10-13: W03's ten attempts on a harness that
# reported no figure. `tests/test_meas_9_used_said.py` holds its form to his answer.
FIFTH_AS_SHOWN = ("By the same count, this task so far is 5,309,839 tokens moved to the delegate and 407,994,304 "
                  "cache reads over 10 attempts.")


def test_the_reference_says_the_fifth_in_place_of_the_two_about_the_figure_where_there_is_none():
    text = (skills.packaged_dir() / "routemark" / "REFERENCE.md").read_text()
    paragraph = text.index("**The ending lines say what the attempt used**")
    carried_on = text.index("**A run stopped to change its course is carried on, not started again.**")
    said = " ".join(text[paragraph:carried_on].split())
    assert f'"{FIFTH_AS_SHOWN}"' in said
    assert said.index(f'"{FOURTH}"') < said.index(f'"{FIFTH_AS_SHOWN}"')
    assert "Never both." in said


def test_the_loop_core_is_as_it_was():
    """The core is read whole before every first delegation: nothing of this round went into it."""
    core = _flat("routemark/SKILL.md")
    assert "own figure" not in core and "cache reads, as" not in core and "session now stands" not in core
