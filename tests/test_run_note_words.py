"""MEAS-7: the note a task keeps about its first turn back says what is measured (the founder's yes of 2026-10-23,
docs/reviews/run-note-2026-10-23/WORDS.md row 1).

ROU-195 put `report`'s and the ledger's sentence in these words; the note on a task's record, which the console's run
page and `report --json` show, still called a 731-token cache write after a 29-minute wait "the session written
again". The figures add up over a task's attempts, so the note says each attempt and the minutes of waiting.
"""

from __future__ import annotations

from routemark import measure


def _noted(tokens, minutes):
    task = {"fresh": 1000, "loop": 600, "notes": [], measure.REBUILT: {"tokens": tokens, "minutes": minutes}}
    measure._the_split_said(task)
    return task["notes"]


def test_the_note_says_the_cache_write_on_the_first_turn_back_and_the_minutes_of_waiting():
    notes = _noted(731, 29)
    assert ("731 of the delegation's tokens are the cache write on the Controller's first turn back after each "
            "attempt ended, after 29 minute(s) of waiting; a wait that outlives the session's cache shows here as "
            "the session's size.") in notes, notes
    assert not any("session written again" in note for note in notes), notes


def test_no_first_turn_back_with_a_cache_write_adds_no_such_note():
    notes = _noted(0, 12)
    assert not any("first turn back" in note for note in notes), notes
