"""MEAS-9: what a delegate's attempt used, in the founder's sentences, worded in one place.

`progress.used_said` is the one function that words them: the four at an attempt's end, the three
with "so far" while it goes, and the one a continuation is announced with. These tests give it run
records planted under a pretend home, as the console's own tests plant theirs, and read its lines.

The sentences are the founder's, word for word (his "Yes" of 2026-10-11 to them shown in full, and
his "1 A" of the same day: "over 1 attempt" when it is one), so every expectation here is a whole
line and never a piece of one. The first test uses the numbers they were shown to him with.

Each sentence stands on its own (his "2 A": leave out only the sentence that cannot be worked out).
It is said when everything IT needs can be worked out and left out whole when not, whatever becomes
of the others. No sentence is reworded to fit a number it is missing.

An alert and never a point of failure (his condition): whatever goes wrong while one is worked
out, that one is not said and nothing is raised. A number is printed only when it IS one.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone

import pytest

from routemark import credentials, progress, state
from test_discover import machine  # noqa: F401  (fixture)

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # a provider key's own shape, built here: no literal in the repository

END = datetime(2026, 10, 11, 9, 0, 0, tzinfo=timezone.utc)  # when the attempt these are said of ended
PROJECT = "/home/sam/orders-app"


def at(**before) -> str:
    """A time that long before the attempt's end, as a record writes one."""
    return (END - timedelta(**before)).isoformat()


def rid(n: int) -> str:
    return f"20261010T{100000 + n:06d}-{n:06x}"


def plant(run_id: str, account: dict) -> dict:
    """A run record under the pretend home, the home made and marked by Routemark's own code."""
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True, exist_ok=True)
    record = {"run": run_id, **account}
    (where / "run.json").write_text(json.dumps(record))
    return record


def attempt(cost=None, ended=None, harness="opencode", after=None, **facts) -> dict:
    """One attempt's record: a session, a step, some usage, and the harness's own figure when given one."""
    usage = {"input": 100, "output": 10, "reasoning": 0, "total": 1110, "cache": {"read": 1000, "write": 0},
             "steps": 1}
    if cost is not None:
        usage["cost"] = cost
    record = {"project": PROJECT, "harness": harness, "provider": "a-provider", "model": "a-model",
              "started": at(days=30), "session": "ses_1", "exit_code": 0, "usage": usage,
              "last_step": {"reason": "stop", "output": 10, "said": True, "called_a_tool": False,
                            "thought": False, "input": 100, "cache_read": 1000}}
    if ended is not None:
        record["ended"] = ended
    if after is not None:
        record["after"] = after
    return {**record, **facts}


# The attempt the sentences were shown to him with: 87,320 tokens moved, 24,566,072 cache reads, a
# last step sent 1,554 fresh that re-read 702,680, and the harness's own figure of 8.07.
THE_LAST_OF_THE_NIGHT = {
    "usage": {"input": 80000, "output": 7320, "reasoning": 0, "total": 80000 + 7320 + 24566072,
              "cache": {"read": 24566072, "write": 0}, "cost": 8.07, "steps": 41},
    "last_step": {"reason": "stop", "output": 300, "said": True, "called_a_tool": False, "thought": False,
                  "input": 1554, "cache_read": 702680},
}

# What `attempt()`'s own record gives the first two, and the third for the figure it is given.
ATTEMPT_MOVED = "This attempt: 110 tokens moved to the delegate and 1,000 cache reads, as opencode counted them."
ATTEMPT_STANDS = "Its session now stands at 1,100 tokens. Every further step in this session sends all of that again."


def figure_said(figure: str) -> str:
    return (f"opencode's own figure for this attempt is {figure}. That is opencode's sum from its own price list, "
            "not your bill.")


def alone_said(figure: str) -> str:
    """The fourth of an attempt that is the only one of its task and of its harness on the machine."""
    return (f"By the same figure, this task so far is {figure} over 1 attempt, and this machine's last 24 hours are "
            f"{figure} over 1 attempt.")


FIRST = "This attempt: 87,320 tokens moved to the delegate and 24,566,072 cache reads, as opencode counted them."
SECOND = "Its session now stands at 704,234 tokens. Every further step in this session sends all of that again."
THIRD = ("opencode's own figure for this attempt is 8.07. That is opencode's sum from its own price list, not "
         "your bill.")
FOURTH = ("By the same figure, this task so far is 32.12 over 5 attempts, and this machine's last 24 hours are "
          "158.88 over 26 attempts. The most in any 24 hours before those was 20.39.")
# The fifth, his "A, yes the fifth sentence as above" of 2026-10-13: said in place of the fourth where the
# harness reported no figure. The night's last attempt and the four earlier ones of its task by the same
# harness (110 tokens and 1,000 cache reads each); never the other harness's attempt between them.
FIFTH = ("By the same count, this task so far is 87,760 tokens moved to the delegate and 24,570,072 cache reads "
         "over 5 attempts.")


def the_night() -> dict:
    """The records the four sentences' numbers come from. Hands back the last attempt's own."""
    numbers = iter(range(1, 1000))

    def put(record: dict) -> str:
        return plant(rid(next(numbers)), record)["run"]

    # The task: four earlier attempts by the same harness, and one by ANOTHER between them.
    first = put(attempt(6.00, at(hours=5)))
    second = put(attempt(6.00, at(hours=4), after=first))
    another = put(attempt(50.00, at(hours=3, minutes=30), harness="prime", after=second))
    third = put(attempt(6.00, at(hours=3), after=another))
    fourth = put(attempt(6.05, at(hours=2), after=third))
    # Twenty-one more attempts by the same harness in the 24 hours up to this one's end, in another project.
    for number in range(20):
        put(attempt(6.00, at(hours=6, minutes=30 * number), project="/home/sam/another-app"))
    put(attempt(6.76, at(hours=23, minutes=59, seconds=59), project="/home/sam/another-app"))
    # In neither total: another harness's attempt, one that has not ended, and the Controller's own work.
    put(attempt(99.00, at(hours=1), harness="prime"))
    put(attempt(77.00, None))
    put({"project": PROJECT, "direct": {"controller": "Claude Code", "began": at(hours=2)}, "started": at(hours=2),
         "ended": at(hours=1)})
    # Before those 24 hours: two attempts an hour apart three days back, and one alone a week back.
    put(attempt(10.00, at(days=3, hours=1)))
    put(attempt(10.39, at(days=3)))
    put(attempt(5.00, at(days=7)))
    return plant(rid(next(numbers)), attempt(ended=at(), after=fourth, **THE_LAST_OF_THE_NIGHT))


# --- the sentences, as he approved them ------------------------------------------------------------


def test_the_four_sentences_at_an_attempts_end_are_his_with_the_numbers_they_were_shown_with(machine):
    assert progress.used_said(the_night()) == [FIRST, SECOND, THIRD, FOURTH]


def test_the_three_while_an_attempt_goes_say_so_far_and_the_fourth_is_not_said(machine):
    going = dict(the_night())
    del going["ended"]
    assert progress.used_said(going) == [
        "This attempt so far: 87,320 tokens moved to the delegate and 24,566,072 cache reads, as opencode counted "
        "them.",
        SECOND,
        "opencode's own figure for this attempt so far is 8.07. That is opencode's sum from its own price list, "
        "not your bill.",
    ]


def test_once_the_harness_has_ended_so_far_is_not_said_and_the_fourth_waits_for_the_record_to_end(machine):
    """While Routemark finishes its own checks of the copy the harness has ended and the record has
    not. `progress.said` drops "so far" from its line of counters from then on, and these follow that
    one rule (`progress._so_far`): of the record itself, and of what `progress.read` hands back of it."""
    record = {name: value for name, value in the_night().items() if name != "ended"}
    the_record = {**record, "harness_ended": at()}
    as_read = {**record, "ended": None, "finishing": progress.finishing_now(the_record)}
    assert as_read["finishing"], "not a run whose harness has ended"
    for told in (the_record, as_read):
        assert progress.used_said(told) == [FIRST, SECOND, THIRD], told
        assert progress._so_far(told) == ""
    assert progress._so_far(record) == " so far" and progress._so_far({**record, "ended": at()}) == ""


def test_the_sentence_a_continuation_is_announced_with_is_his(machine):
    earlier = the_night()
    assert progress.used_said(earlier, carried_on=True) == [
        "This carries on a session of 704,234 tokens. Every step of this attempt sends all of that again."]


def test_the_sentences_are_to_the_letter_the_ones_in_the_founders_answer(machine):
    """`docs/requirements.md`, "Founder answers, 2026-10-11", quotes all five as he said yes to them.
    What `used_said` says for the same numbers is those, character for character."""
    from pathlib import Path

    kept = Path(__file__).resolve().parents[1] / "docs" / "founder-answers.md"
    if not kept.exists():
        pytest.skip("docs/founder-answers.md, where the founder's answers are kept, is not in this tree")
    answers = " ".join(kept.read_text().split())
    record = the_night()
    said = progress.used_said(record) + progress.used_said(record, carried_on=True)
    assert len(said) == 5, said
    for sentence in said:
        assert f'"{sentence}"' in answers, f"not in his answer as it is said: {sentence}"


# --- no figure, and a figure of 0 ------------------------------------------------------------------


@pytest.mark.parametrize("cost", [None, 0, 0.0, -1.5, "8.07", True, [8.07], {"total": 8.07}, math.nan, math.inf])
def test_with_no_figure_or_a_figure_of_0_the_first_two_are_said_and_the_two_about_the_figure_are_not(machine, cost):
    record = dict(the_night())
    record["usage"] = {name: value for name, value in record["usage"].items() if name != "cost"}
    if cost is not None:
        record["usage"]["cost"] = cost
    assert progress.used_said(record) == [FIRST, SECOND, FIFTH]


def test_a_figure_above_0_and_under_half_a_cent_is_a_figure_and_two_decimals_say_it_as_0_00(machine):
    """Two of his readings met as they are written, with no cutoff added between them: a figure is the
    `cost` "when it is a number greater than 0", and "the figure has two decimals". A small edit on a
    small model was about 0.002 by OpenCode's own figure (the OpenCode report). His to change."""
    record = plant(rid(1), attempt(0.0021, at()))
    said = progress.used_said(record)
    assert said[2] == ("opencode's own figure for this attempt is 0.00. That is opencode's sum from its own price "
                       "list, not your bill.")
    assert said[3] == ("By the same figure, this task so far is 0.00 over 1 attempt, and this machine's last 24 "
                       "hours are 0.00 over 1 attempt.")


def test_a_figure_is_said_with_two_decimals_and_every_number_with_commas(machine):
    record = plant(rid(1), attempt(1234.5, at(), usage={"input": 1000000, "output": 234567, "reasoning": 0,
                                                        "cache": {"read": 0, "write": 0}, "cost": 1234.5,
                                                        "steps": 2}))
    assert progress.used_said(record) == [
        "This attempt: 1,234,567 tokens moved to the delegate and 0 cache reads, as opencode counted them.",
        "Its session now stands at 1,100 tokens. Every further step in this session sends all of that again.",
        "opencode's own figure for this attempt is 1,234.50. That is opencode's sum from its own price list, not "
        "your bill.",
        "By the same figure, this task so far is 1,234.50 over 1 attempt, and this machine's last 24 hours are "
        "1,234.50 over 1 attempt.",
    ]


# --- the totals ------------------------------------------------------------------------------------


def _the_fourth(record: dict) -> str:
    lines = progress.used_said(record)
    assert len(lines) == 4, lines
    return lines[3]


def test_each_of_the_two_counts_says_attempt_when_it_is_one_and_attempts_when_it_is_not(machine):
    """His answer of 2026-10-11 ("1 A"): "over 1 attempt" when it is one. Each count on its own, and
    nothing else in the sentence changes: a task's second attempt, two days after its first."""
    first = plant(rid(1), attempt(3.00, at(days=2)))["run"]
    record = plant(rid(2), attempt(1.00, at(), after=first))
    assert _the_fourth(record) == ("By the same figure, this task so far is 4.00 over 2 attempts, and this "
                                   "machine's last 24 hours are 1.00 over 1 attempt. The most in any 24 hours "
                                   "before those was 3.00.")
    assert _the_fourth(plant(rid(1), attempt(3.00, at(days=2)))) == (
        "By the same figure, this task so far is 3.00 over 1 attempt, and this machine's last 24 hours are 3.00 "
        "over 1 attempt.")


def test_another_harnesss_attempts_are_in_neither_total(machine):
    first = plant(rid(1), attempt(50.00, at(hours=3), harness="prime"))["run"]
    plant(rid(2), attempt(99.00, at(hours=1), harness="prime"))
    plant(rid(3), attempt(40.00, at(days=5), harness="prime"))
    record = plant(rid(4), attempt(2.00, at(), after=first))
    assert _the_fourth(record) == ("By the same figure, this task so far is 2.00 over 1 attempt, and this "
                                   "machine's last 24 hours are 2.00 over 1 attempt.")


def test_an_attempt_that_ended_24_hours_and_a_second_earlier_is_outside_the_24_hours(machine):
    plant(rid(1), attempt(7.00, at(hours=24, seconds=1)))
    plant(rid(2), attempt(2.00, at(hours=23, minutes=59, seconds=59)))
    record = plant(rid(3), attempt(1.00, at()))
    assert _the_fourth(record) == ("By the same figure, this task so far is 1.00 over 1 attempt, and this "
                                   "machine's last 24 hours are 3.00 over 2 attempts. The most in any 24 hours "
                                   "before those was 7.00.")


def test_an_attempt_that_ended_exactly_24_hours_earlier_is_before_those_as_at_least_24_hours_before_reads(machine):
    plant(rid(1), attempt(7.00, at(hours=24)))
    record = plant(rid(2), attempt(1.00, at()))
    assert _the_fourth(record) == ("By the same figure, this task so far is 1.00 over 1 attempt, and this "
                                   "machine's last 24 hours are 1.00 over 1 attempt. The most in any 24 hours "
                                   "before those was 7.00.")


def test_a_machine_with_nothing_24_hours_back_says_no_most_before(machine):
    plant(rid(1), attempt(2.00, at(hours=12)))
    record = plant(rid(2), attempt(1.00, at()))
    assert _the_fourth(record) == ("By the same figure, this task so far is 1.00 over 1 attempt, and this "
                                   "machine's last 24 hours are 3.00 over 2 attempts.")


def test_the_most_before_is_the_highest_24_hour_total_at_the_end_of_any_earlier_attempt(machine):
    # Three within one 24 hours a fortnight back (4 + 5 + 6), and a larger one alone a week back that
    # is still less than the three together.
    plant(rid(1), attempt(4.00, at(days=14, hours=20)))
    plant(rid(2), attempt(5.00, at(days=14, hours=10)))
    plant(rid(3), attempt(6.00, at(days=14)))
    plant(rid(4), attempt(9.00, at(days=7)))
    record = plant(rid(5), attempt(1.00, at()))
    assert _the_fourth(record).endswith(" The most in any 24 hours before those was 15.00.")


def test_the_task_so_far_is_walked_back_from_this_attempt_and_stops_there(machine):
    """`measure._chain` walks back from the attempt asked about: one that carried it on later is not in it."""
    first = plant(rid(1), attempt(3.00, at(hours=3)))["run"]
    record = plant(rid(2), attempt(1.00, at(hours=2), after=first))
    plant(rid(3), attempt(5.00, at(hours=1), after=record["run"]))
    # The later attempt ended AFTER this one, so it is not in the 24 hours up to this one's end either.
    assert _the_fourth(record) == ("By the same figure, this task so far is 4.00 over 2 attempts, and this "
                                   "machine's last 24 hours are 4.00 over 2 attempts.")


def test_times_are_compared_as_moments_whatever_offset_they_were_written_with(machine):
    plant(rid(1), attempt(2.00, (END - timedelta(hours=1)).astimezone(timezone(timedelta(hours=5, minutes=30)))
                          .isoformat()))
    record = plant(rid(2), attempt(1.00, at()))
    assert "last 24 hours are 3.00 over 2 attempts" in _the_fourth(record)


def test_an_attempt_whose_end_cannot_be_placed_is_in_no_24_hours(machine):
    plant(rid(1), attempt(2.00, "2026-10-11T08:00:00"))  # no offset: which clock it was written in is a guess
    plant(rid(2), attempt(4.00, "yesterday"))
    plant(rid(3), attempt(8.00, 20261011))
    record = plant(rid(4), attempt(1.00, at()))
    assert _the_fourth(record) == ("By the same figure, this task so far is 1.00 over 1 attempt, and this "
                                   "machine's last 24 hours are 1.00 over 1 attempt.")


def test_an_attempt_dated_the_first_day_there_is_does_not_silence_the_rest(machine):
    """A day before it cannot be written down at all. One such record must not cost every later run its lines."""
    plant(rid(1), attempt(3.00, "0001-01-01T00:00:00+00:00"))
    plant(rid(2), attempt(2.00, "0001-01-01T00:00:00+14:00"))
    record = plant(rid(3), attempt(1.00, at()))
    assert _the_fourth(record) == ("By the same figure, this task so far is 1.00 over 1 attempt, and this "
                                   "machine's last 24 hours are 1.00 over 1 attempt. The most in any 24 hours "
                                   "before those was 5.00.")


def test_the_tokens_moved_are_the_count_a_budget_compares(machine):
    """`progress.tokens_of`, and no second counting: where the harness's own total shows its reasoning
    was counted apart from its output, the reasoning is in the count, as it is in a hold's."""
    usage = {"input": 100, "output": 10, "reasoning": 5, "total": 100 + 10 + 5 + 1000,
             "cache": {"read": 1000, "write": 0}, "steps": 1}
    record = plant(rid(1), attempt(None, at(), usage=usage))
    assert progress.tokens_of(usage) == 115
    assert progress.used_said(record)[0] == ("This attempt: 115 tokens moved to the delegate and 1,000 cache "
                                             "reads, as opencode counted them.")


def test_an_attempt_with_no_figure_is_an_attempt_and_adds_nothing_to_a_total(machine):
    first = plant(rid(1), attempt(None, at(hours=2)))["run"]
    plant(rid(2), attempt("9.99", at(hours=1)))
    record = plant(rid(3), attempt(1.00, at(), after=first))
    assert _the_fourth(record) == ("By the same figure, this task so far is 1.00 over 2 attempts, and this "
                                   "machine's last 24 hours are 1.00 over 3 attempts.")


# --- the record and the adapter's reading -----------------------------------------------------------


def test_a_record_written_before_this_release_takes_its_sessions_size_from_the_adapters_reading(machine):
    record = dict(the_night())
    record["last_step"] = {name: value for name, value in record["last_step"].items()
                           if name not in ("input", "cache_read")}
    # Neither the record nor a reading gives a size: the second is left out, alone, and no size is said.
    assert progress.used_said(record) == [FIRST, THIRD, FOURTH]
    assert progress.used_said(record, carried_on=True) == []
    reading = {"usage": None, "last_step": {"input": 1554, "cache_read": 702680}}
    assert progress.used_said(record, reading) == [FIRST, SECOND, THIRD, FOURTH]
    assert progress.used_said(record, reading, carried_on=True) == [
        "This carries on a session of 704,234 tokens. Every step of this attempt sends all of that again."]


def test_an_attempt_still_going_takes_its_usage_from_the_adapters_reading(machine):
    record = {"run": rid(1), "harness": "opencode", "started": at(hours=1)}
    reading = {"usage": dict(THE_LAST_OF_THE_NIGHT["usage"]), "last_step": dict(THE_LAST_OF_THE_NIGHT["last_step"])}
    said = progress.used_said(record, reading)
    assert len(said) == 3 and said[0].startswith("This attempt so far: 87,320 tokens moved") and said[1] == SECOND


def test_the_records_own_size_is_the_one_said_where_it_has_one(machine):
    record = the_night()
    reading = {"usage": {"input": 1, "output": 1, "cache": {"read": 1}}, "last_step": {"input": 5, "cache_read": 5}}
    assert progress.used_said(record, reading) == [FIRST, SECOND, THIRD, FOURTH]


# --- never a point of failure -----------------------------------------------------------------------


def test_the_walk_made_to_raise_costs_the_fourth_sentence_only_and_raises_nothing(machine, monkeypatch):
    record = the_night()

    def raising():
        raise RuntimeError("the walk over the run records broke")

    monkeypatch.setattr(progress, "_records_that_read", raising)
    assert progress.used_said(record) == [FIRST, SECOND, THIRD]


def test_the_reading_of_a_tasks_attempts_made_to_raise_costs_the_fourth_sentence_only(machine, monkeypatch):
    from routemark import measure

    record = the_night()

    def raising(*_args, **_kwargs):
        raise OSError("an earlier attempt's record would not open")

    monkeypatch.setattr(measure, "_chain", raising)
    assert progress.used_said(record) == [FIRST, SECOND, THIRD]


@pytest.mark.parametrize("broken, said", [
    ("_what_an_attempt_counted", [SECOND, THIRD, FOURTH]),
    ("_what_the_last_step_was_sent", [FIRST, THIRD, FOURTH]),
    ("_a_figure", [FIRST, SECOND]),
    ("_the_same_figure_beside", [FIRST, SECOND, THIRD]),
])
def test_whatever_goes_wrong_while_one_sentence_is_worked_out_costs_that_sentence_only(machine, monkeypatch, broken,
                                                                                      said):
    """Each is worked out apart from the others. With no figure the two about the figure go together,
    as they do when the harness reported none: the fourth is said by the third's figure."""
    record = the_night()

    def raising(*_args, **_kwargs):
        raise RuntimeError("what one sentence is worked out from broke")

    monkeypatch.setattr(progress, broken, raising)
    assert progress.used_said(record) == said


def test_an_earlier_attempt_that_cannot_be_read_leaves_the_fourth_sentence_out_whole(machine):
    """A task's total with an attempt missing from it would be a wrong number said as a fact. The
    fourth is one sentence with its two totals: with either not to be worked out it is not said, and
    it is never said with the other alone."""
    record = plant(rid(2), attempt(1.00, at(), after=rid(1)))  # run 1 was never kept
    assert progress.used_said(record) == [ATTEMPT_MOVED, ATTEMPT_STANDS, figure_said("1.00")]


@pytest.mark.parametrize("usage", [[1, 2, 3], "a word", 7, True, {}])
def test_a_record_with_anything_but_a_usage_where_usage_should_be_is_said_only_its_sessions_size(machine, usage):
    """The three that are made of the usage are left out. The size is the record's own last step's."""
    record = plant(rid(1), attempt(8.07, at(), usage=usage))
    assert progress.used_said(record) == [ATTEMPT_STANDS]


def test_a_usage_that_holds_a_figure_and_no_counters_is_said_the_figure_and_not_what_it_moved(machine):
    record = plant(rid(1), attempt(8.07, at(), usage={"cost": 8.07}))
    assert progress.used_said(record) == [ATTEMPT_STANDS, figure_said("8.07"), alone_said("8.07")]


def test_a_usage_with_no_cache_reads_counted_is_not_said_what_it_moved_and_the_rest_is(machine):
    """The first is one sentence with its two counts: it is not reworded to fit the one it has."""
    record = plant(rid(1), attempt(8.07, at(), usage={"input": 100, "output": 10, "cost": 8.07, "steps": 1}))
    assert progress.used_said(record) == [ATTEMPT_STANDS, figure_said("8.07"), alone_said("8.07")]


@pytest.mark.parametrize("record", [None, [], "a word", 7, {}, {"run": "not a run id"},
                                    {"harness": "opencode"}, {"usage": {"input": 1, "output": 1}}])
def test_anything_that_is_not_a_record_says_nothing_and_raises_nothing(machine, record):
    assert progress.used_said(record) == []
    assert progress.used_said(record, carried_on=True) == []
    assert progress.used_said({"run": rid(1)}, record) == []


@pytest.mark.parametrize("ended", ["2026-10-11T09:00:00", "not a time", 20261011, True, ["2026-10-11"]])
def test_an_end_that_cannot_be_placed_leaves_the_fourth_sentence_out_and_the_first_three_are_said(machine, ended):
    record = plant(rid(1), attempt(8.07, ended))
    assert progress.used_said(record) == [ATTEMPT_MOVED, ATTEMPT_STANDS, figure_said("8.07")]


@pytest.mark.parametrize("harness", [None, "", 7, ["opencode"], True])
def test_with_no_harness_named_only_the_sentence_that_names_none_is_said(machine, harness):
    """Two of them name the harness and the fourth counts that harness's attempts alone. The size of
    the session needs no name."""
    record = plant(rid(1), attempt(8.07, at(), harness=harness))
    assert progress.used_said(record) == [ATTEMPT_STANDS]


# --- narrow by construction -------------------------------------------------------------------------

# Every place a number is read from, on the attempt's own record.
_NUMBER_PLACES = [("usage", "input"), ("usage", "output"), ("usage", "reasoning"), ("usage", "cache", "read"),
                  ("usage", "cost"), ("last_step", "input"), ("last_step", "cache_read")]


def _with(record: dict, place: tuple, value) -> dict:
    changed = json.loads(json.dumps(record))
    inner = changed
    for name in place[:-1]:
        inner = inner[name]
    inner[place[-1]] = value
    return changed


@pytest.mark.parametrize("place", _NUMBER_PLACES)
def test_a_credential_shaped_string_where_a_number_should_be_is_never_printed(machine, place):
    record = _with(the_night(), place, SYNTHETIC_KEY)
    for lines in (progress.used_said(record), progress.used_said(record, carried_on=True),
                  progress.used_said({name: value for name, value in record.items() if name != "ended"})):
        assert SYNTHETIC_KEY not in "\n".join(lines), lines
        assert [credentials.redact(line) for line in lines] == lines, "the remover changed a printed line"
    assert progress.used_said(record) == _without_the_sentence_made_of(place), \
        "a line was said with a string where one of its numbers goes, or one it has no part in was left out"


def _without_the_sentence_made_of(place: tuple) -> list[str]:
    """The four, less the sentence the number at `place` is part of: that one is left out whole, and
    only that one. The figure is part of two, the third and the fourth that is said by it."""
    if place == ("usage", "cost"):
        return [FIRST, SECOND, FIFTH]
    return [SECOND, THIRD, FOURTH] if place[0] == "usage" else [FIRST, THIRD, FOURTH]


@pytest.mark.parametrize("place", _NUMBER_PLACES)
@pytest.mark.parametrize("value", [True, [704234], {"read": 5}, math.nan, math.inf, -math.inf, None])
def test_anything_but_a_number_in_a_number_place_prints_nothing_for_it(machine, place, value):
    record = _with(the_night(), place, value)
    lines = progress.used_said(record)
    assert lines == _without_the_sentence_made_of(place), lines
    for line in lines + progress.used_said(record, carried_on=True):
        assert "nan" not in line.lower() and "inf" not in line.lower() and "True" not in line, line


def test_a_credential_shaped_string_in_another_attempts_figure_or_end_is_never_printed(machine):
    first = plant(rid(1), attempt(SYNTHETIC_KEY, at(hours=2)))["run"]
    plant(rid(2), attempt(3.00, SYNTHETIC_KEY))
    plant(rid(3), attempt(SYNTHETIC_KEY, at(days=4)))
    record = plant(rid(4), attempt(1.00, at(), after=first))
    lines = progress.used_said(record)
    assert len(lines) == 4, lines
    assert SYNTHETIC_KEY not in "\n".join(lines)
    assert [credentials.redact(line) for line in lines] == lines
    assert lines[3] == ("By the same figure, this task so far is 1.00 over 2 attempts, and this machine's last 24 "
                        "hours are 1.00 over 2 attempts. The most in any 24 hours before those was 0.00.")


def test_the_harnesss_name_goes_through_the_one_door_for_a_records_text(machine):
    """`progress._as_data`: redacted, cut to size, a control character shown and never obeyed."""
    named = f"open\ncode {SYNTHETIC_KEY}"
    record = plant(rid(1), attempt(8.07, at(), harness=named))
    lines = progress.used_said(record)
    assert len(lines) == 4, lines
    said = "\n".join(lines)
    assert SYNTHETIC_KEY not in said and "open\ncode" not in said, said
    assert all("\n" not in line for line in lines), "a record's text started a line of its own"
    assert [credentials.redact(line) for line in lines] == lines
    assert lines[0].endswith(f", as {progress._as_data(named, 40)} counted them.")


def test_the_remover_leaves_every_sentence_as_it_is(machine):
    record = the_night()
    going = {name: value for name, value in record.items() if name != "ended"}
    for lines in (progress.used_said(record), progress.used_said(going), progress.used_said(record, carried_on=True)):
        assert lines and [credentials.redact(line) for line in lines] == lines


# --- the fifth: the task so far by the first sentence's two counts, where there is no figure -------------


def _no_figure(record: dict) -> dict:
    usage = {name: value for name, value in record["usage"].items() if name != "cost"}
    return {**record, "usage": usage}


def test_with_a_figure_the_fourth_is_said_and_the_fifth_is_not(machine):
    said = progress.used_said(the_night())
    assert said == [FIRST, SECOND, THIRD, FOURTH]
    assert not any(line.startswith("By the same count") for line in said)


def test_with_no_figure_the_fifth_is_said_and_the_fourth_is_not(machine):
    said = progress.used_said(_no_figure(the_night()))
    assert said == [FIRST, SECOND, FIFTH]
    assert not any(line.startswith("By the same figure") for line in said)


def test_the_fifth_is_in_the_form_he_said_yes_to(machine):
    """`docs/requirements.md`, "Founder answers, 2026-10-13 (the sitting after M6 ...)", quotes it in the
    form of the fourth, with N, M and K in place of its numbers."""
    from pathlib import Path
    import re

    kept = Path(__file__).resolve().parents[1] / "docs" / "founder-answers.md"
    if not kept.exists():
        pytest.skip("docs/founder-answers.md, where the founder's answers are kept, is not in this tree")
    answers = " ".join(kept.read_text().split())
    form = re.sub(r"[0-9][0-9,]* attempts", "K attempts",
                  re.sub(r"is [0-9,]+ tokens", "is N tokens", re.sub(r"and [0-9,]+ cache", "and M cache", FIFTH)))
    assert f'"{form}"' in answers, form
    assert progress.used_said(_no_figure(the_night()))[2] == FIFTH


def test_the_fifth_says_attempt_when_it_is_one(machine):
    record = plant(rid(1), attempt(None, at()))
    assert progress.used_said(record) == [
        ATTEMPT_MOVED, ATTEMPT_STANDS,
        "By the same count, this task so far is 110 tokens moved to the delegate and 1,000 cache reads over 1 "
        "attempt."]


def test_the_fifth_sums_the_tasks_attempts_by_the_same_harness_with_commas(machine):
    first = plant(rid(1), attempt(None, at(hours=3), usage={"input": 1000000, "output": 234567, "reasoning": 0,
                                                            "cache": {"read": 40000000, "write": 0}, "steps": 9}))
    other = plant(rid(2), attempt(None, at(hours=2), harness="prime", after=first["run"]))
    record = plant(rid(3), attempt(None, at(), after=other["run"]))
    plant(rid(4), attempt(None, at(hours=1)))  # this machine's, not this task's
    assert progress.used_said(record)[2] == ("By the same count, this task so far is 1,234,677 tokens moved to the "
                                             "delegate and 40,001,000 cache reads over 2 attempts.")


def test_the_fifth_is_not_said_until_the_record_has_ended(machine):
    going = {name: value for name, value in _no_figure(the_night()).items() if name != "ended"}
    said = progress.used_said(going)
    assert len(said) == 2 and said[1] == SECOND
    assert not any(line.startswith("By the same") for line in said)


def test_an_earlier_attempt_whose_counts_cannot_be_worked_out_leaves_the_fifth_out_whole(machine):
    """His words: "It is left out whole when any attempt's count cannot be worked out, the way each of the
    four is." A number that is a credential-shaped string is never printed."""
    first = plant(rid(1), attempt(None, at(hours=2), usage={"input": SYNTHETIC_KEY, "output": 10,
                                                            "cache": {"read": 1000}, "steps": 1}))["run"]
    record = plant(rid(2), attempt(None, at(), after=first))
    lines = progress.used_said(record)
    assert lines == [ATTEMPT_MOVED, ATTEMPT_STANDS]
    assert SYNTHETIC_KEY not in "\n".join(lines)


def test_an_earlier_attempt_that_was_never_kept_leaves_the_fifth_out_whole(machine):
    record = plant(rid(2), attempt(None, at(), after=rid(1)))  # run 1 was never kept
    assert progress.used_said(record) == [ATTEMPT_MOVED, ATTEMPT_STANDS]


def test_the_walk_made_to_raise_costs_the_fifth_only_and_raises_nothing(machine, monkeypatch):
    from routemark import measure

    record = _no_figure(the_night())

    def raising(*_args, **_kwargs):
        raise OSError("an earlier attempt's record would not open")

    monkeypatch.setattr(measure, "_chain", raising)
    assert progress.used_said(record) == [FIRST, SECOND]


def test_the_fifth_finds_the_tasks_attempts_by_the_one_walk_the_fourth_does(machine, monkeypatch):
    """One path, no second finder: the fourth and the fifth both ask `_the_tasks_earlier_attempts`."""
    record = _no_figure(the_night())
    monkeypatch.setattr(progress, "_the_tasks_earlier_attempts", lambda *_args, **_kwargs: [])
    assert progress.used_said(record)[2] == ("By the same count, this task so far is 87,320 tokens moved to the "
                                             "delegate and 24,566,072 cache reads over 1 attempt.")
    assert progress.used_said(the_night())[3] == ("By the same figure, this task so far is 8.07 over 1 attempt, "
                                                  "and this machine's last 24 hours are 158.88 over 26 attempts. "
                                                  "The most in any 24 hours before those was 20.39.")
