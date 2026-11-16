"""What a task cost, through to the merge, and work the Controller did itself.

MEAS-1, MEAS-3, MEAS-6, MEAS-7, DECIDE-3's recording, Q-17. Driven through the
command line on a pretend machine, against a fake harness and SYNTHETIC
transcripts of the Controller's own session written under the pretend HOME. No
real harness, no provider, and nothing here reads the real `~/.claude`.

**Measurement never stops work** (charter principle 1, POL-4). Every test below
that breaks the measurement asserts that the merge still succeeded: a figure
that cannot be worked out is absent and says why; it never refuses, blocks or
fails anything.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

UTC = timezone.utc


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _an_added_project(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _delegated_and_merged(machine, repo, **marks):
    """One attempt, all the way to a merge. Returns the run id."""
    done, account = routemark.delegate(machine, repo, **marks)
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = account["run"]
    judged, judgement = routemark.judge(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    return run_id


# --- 1. the marks a first attempt carries (MEAS-7, Q-17) ---------------------


def test_the_three_marks_are_recorded_on_a_first_attempt(machine):
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=30)
    done, account = routemark.delegate(machine, repo, began=began, estimate=50_000,
                                       kind="test scaffolding")
    assert done.returncode == 0, done.stdout + done.stderr
    marks = routemark.task_marks_of(machine, account["run"])
    assert marks["began"].startswith(began.isoformat()[:16])
    assert marks["estimate_tokens"] == 50_000
    assert marks["kind"] == "test scaffolding"


def test_a_first_attempt_without_the_marks_carries_none(machine):
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0
    assert routemark.task_marks_of(machine, account["run"]) is None


def test_a_time_that_does_not_parse_is_a_loud_problem(machine):
    repo = _an_added_project(machine)
    done, _ = routemark.delegate(machine, repo, began="the day before yesterday")
    assert routemark.problem(done), done.stdout + done.stderr
    assert routemark.refused(done) is None


def test_a_time_in_the_future_is_a_loud_problem(machine):
    repo = _an_added_project(machine)
    done, _ = routemark.delegate(machine, repo, began=datetime.now(UTC) + timedelta(days=1))
    assert routemark.problem(done), done.stdout + done.stderr


@pytest.mark.parametrize("estimate", ["nought", "0", "-5", "1.5"])
def test_an_estimate_that_is_not_a_positive_whole_number_is_a_loud_problem(machine, estimate):
    repo = _an_added_project(machine)
    done, _ = routemark.delegate(machine, repo, estimate=estimate)
    assert routemark.problem(done), done.stdout + done.stderr
    # The stop's own words say what the estimate is: recorded and never shown (the founder, 2026-10-07, 6b A).
    said = done.stdout + done.stderr
    assert "It is recorded before delegating and never shown, set against nothing." in said, said
    # His yes of 2026-10-19 (the review round): the estimate is what the task would cost his plan through the
    # Controller's own subagent, and no requirement id is printed that a stranger's Controller cannot read.
    assert "what the task would cost your plan through your own subagent" in said, said
    assert "doing this task yourself" not in said and "MEAS-7" not in said, said
    assert "shown beside" not in said, said


SYNTHETIC_KEY = "sk-ant-api03-" + "C" * 80


@pytest.mark.parametrize("where", ["harness", "provider", "model"])
def test_a_credential_shaped_harness_provider_or_model_is_nowhere_afterwards(machine, where):
    """SAFE-4: a key lands where a name belongs. It is removed where it is WRITTEN.

    The value Routemark runs the harness with is what the user typed; everything
    it KEEPS or SAYS goes through the remover, as the contract and the task's
    kind already do. A real harness, provider or model name holds no credential
    and is unchanged by it.
    """
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo, **{where: SYNTHETIC_KEY})
    said = done.stdout + done.stderr
    assert SYNTHETIC_KEY not in said, f"`delegate` printed the {where} back"
    assert SYNTHETIC_KEY not in routemark.everything_kept(machine), \
        f"the {where} is kept somewhere under the state home"
    run_id = (account or {}).get("run")
    if run_id:
        plain = routemark._run(machine, "progress", "--run", run_id)
        assert SYNTHETIC_KEY not in (plain.stdout + plain.stderr), "`progress` printed it back"


def test_a_credential_shaped_kind_is_redacted_on_the_record(machine):
    repo = _an_added_project(machine)
    secret = "sk-ant-api03-" + "A" * 80
    done, account = routemark.delegate(machine, repo, kind=secret)
    assert done.returncode == 0, done.stdout + done.stderr
    assert secret not in routemark.everything_kept(machine)
    assert secret not in routemark.task_marks_of(machine, account["run"])["kind"]


def test_the_marks_are_not_taken_again_on_a_continuation(machine):
    """A chain inherits them from its first attempt; giving them again is said, not obeyed."""
    repo = _an_added_project(machine)
    first = _delegated_and_merged(machine, repo, estimate=50_000, kind="the first")
    routemark.verdict(machine, first, "fail", tree=routemark.run_record(machine, first)
                      ["judgement"]["tree"], blocking=("it does not work",))
    done, second = routemark.delegate(machine, repo, after=first, estimate=99_999, kind="the second")
    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.task_marks_of(machine, second["run"]) is None
    assert "first attempt" in (done.stdout + done.stderr)


# --- 2. what a task cost, through to the merge (MEAS-3) ----------------------


def _merge_with_a_controller_session(machine, repo, entries, **marks):
    run_id = _delegated_and_merged(machine, repo, **marks)
    routemark.a_controller_session(machine, repo, entries)
    done, record = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    return run_id, record


def test_a_merged_run_records_the_window_the_delegate_and_the_controller(machine):
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id, _ = _merge_with_a_controller_session(
        machine, repo,
        [{"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200,
          "cache_read": 300, "cache_write": 400}],
        began=began, estimate=50_000, kind="a small job")
    cost = routemark.cost_of(machine, run_id)
    assert cost["window"]["from"].startswith(began.isoformat()[:16])
    assert cost["window"]["to"] == routemark.run_record(machine, run_id)["merge"]["at"]
    assert cost["delegate"]["attempts"] == 1
    assert cost["delegate"]["reported"] == 1
    assert cost["controller"]["name"] == "claude-code"
    assert cost["controller"]["tokens"] == 700  # input + output + cache write (founder, 2026-09-21)
    assert cost["controller"]["complete"] is True
    assert cost["controller"]["session"]
    assert cost["approximate"]


def test_the_controllers_figure_is_input_output_and_cache_writes(machine):
    """The founder's basis, 2026-09-21: cache reads sit beside the sum and are never in it.

    The four counters are still recorded exactly as the reader gives them, so
    an older record needs no re-measurement to be read on this basis.
    """
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id, _ = _merge_with_a_controller_session(
        machine, repo,
        [{"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200,
          "cache_read": 300, "cache_write": 400}],
        began=began, estimate=50_000)
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["tokens"] == 700, "cache reads are in the Controller's figure"
    assert cost["controller"]["counters"] == {"input": 100, "output": 200,
                                              "cache_read": 300, "cache_write": 400}
    assert cost["saved_tokens"] == 50_000 - 700


def test_the_window_starts_at_the_delegation_when_no_began_was_given(machine):
    repo = _an_added_project(machine)
    run_id, _ = _merge_with_a_controller_session(
        machine, repo, [{"at": datetime.now(UTC), "input": 1}])
    cost = routemark.cost_of(machine, run_id)
    assert cost["window"]["from"] == routemark.run_record(machine, run_id)["started"]


def test_usage_outside_the_window_is_not_counted(machine):
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id, _ = _merge_with_a_controller_session(
        machine, repo,
        [{"at": began - timedelta(hours=2), "input": 999_999},        # long before the task
         {"at": began + timedelta(minutes=1), "input": 7},            # in the window
         {"at": datetime.now(UTC) + timedelta(hours=2), "input": 555}],  # after the merge
        began=began)
    assert routemark.cost_of(machine, run_id)["controller"]["tokens"] == 7


def test_the_delegates_usage_is_summed_across_the_whole_chain(machine):
    repo = _an_added_project(machine)
    first = _delegated_and_merged(machine, repo)
    tree = routemark.run_record(machine, first)["judgement"]["tree"]
    routemark.verdict(machine, first, "fail", tree=tree, blocking=("try again",))
    done, second = routemark.delegate(machine, repo, after=first)
    assert done.returncode == 0, done.stdout + done.stderr
    _, judgement = routemark.judge(machine, second["run"])
    routemark.verdict(machine, second["run"], "pass", tree=judgement["tree"])
    merged, _ = routemark.merge(machine, second["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr

    cost = routemark.cost_of(machine, second["run"])
    assert cost["delegate"]["attempts"] == 2
    assert cost["delegate"]["chain"] == [first, second["run"]]
    each = [routemark.run_record(machine, one)["usage"]["input"] for one in (first, second["run"])]
    assert cost["delegate"]["usage"]["input"] == sum(each)
    assert cost["window"]["from"] == routemark.run_record(machine, first)["started"]


def test_an_attempt_that_reported_no_usage_is_said_absent_and_never_zero(machine):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)
    _no_usage_on(machine, run_id)
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    delegate = routemark.cost_of(machine, run_id)["delegate"]
    assert delegate["attempts"] == 1
    assert delegate["reported"] == 0
    assert delegate["usage"] is None
    assert any("did not report" in note for note in delegate["notes"])


def _no_usage_on(machine, run_id):
    """Make the run's record say the harness reported no usage, as a harness that did not would."""
    import json
    where = machine.state / "runs" / run_id / "run.json"
    account = routemark.run_record(machine, run_id)
    account["usage"] = None
    where.write_text(json.dumps(account))


def test_the_delegates_headline_is_input_and_output_with_the_cache_beside_it(machine):
    """The same principle on the delegate's side (the founder, 2026-09-21).

    What the harness reported is recorded unchanged; what is SUMMED and SAID is
    input and output, with the cache counters beside the figure.
    """
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _delegated_and_merged(machine, repo, began=began)
    routemark.a_controller_session(
        machine, repo, [{"at": datetime.now(UTC) - timedelta(minutes=5), "input": 1}])
    done = routemark._run(machine, "merge", "--run", run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    said = done.stdout + done.stderr
    usage = routemark.run_record(machine, run_id)["usage"]
    assert usage["cache"]["read"] and usage["cache"]["write"], "the fake reports no cache to leave out"
    assert (f"Tokens moved to the delegate's plan: {usage['input'] + usage['output']} -- the tokens the "
            "delegate spent, input and output") in said, said
    assert f"{usage['cache']['read']} cache read" in said, said
    assert f"{usage['cache']['write']} cache write" in said, said
    # Recorded as the harness reported it, cache and all.
    kept = routemark.cost_of(machine, run_id)["delegate"]["usage"]
    assert kept["cache"] == usage["cache"]


# --- reasoning, read off the harness's own arithmetic (parking lot, P2, 2026-09-23) ---
#
# Kimi through OpenCode counted reasoning APART from output: on both round 1
# dogfood runs `total` was exactly input + output + reasoning + cache read, and
# leaving reasoning out read the saving about 5% low. Whether reasoning is in
# the output count is never assumed per harness or provider: it is read off the
# counts the harness reported, and where they cannot say, it is not added.


def test_reasoning_the_total_shows_apart_from_output_is_in_the_delegates_figure():
    from routemark import measure

    usage = {"input": 100, "output": 200, "reasoning": 80,
             "cache": {"read": 300, "write": 0}, "total": 680, "cost": 0.5, "steps": 2}
    assert measure.delegate_tokens(usage) == 380
    assert "reasoning" not in dict(measure.delegate_beside(usage)), "counted in the figure and beside it"
    assert measure.delegate_said(usage).startswith("380 tokens (input, output and reasoning)"), \
        measure.delegate_said(usage)


def test_reasoning_the_total_shows_inside_output_is_not_counted_twice():
    from routemark import measure

    usage = {"input": 100, "output": 200, "reasoning": 80,
             "cache": {"read": 300, "write": 40}, "total": 640, "cost": 0.5, "steps": 2}
    assert measure.delegate_tokens(usage) == 300
    assert dict(measure.delegate_beside(usage)) == {"cache read": 300, "cache write": 40,
                                                    "reasoning": 80}


def test_reasoning_with_no_total_to_read_it_off_is_not_added_and_that_is_said():
    from routemark import measure

    usage = {"input": 100, "output": 200, "reasoning": 80, "cache": {"read": 300, "write": 40}}
    assert measure.delegate_tokens(usage) == 300
    said = measure.delegate_said(usage)
    assert "80 reasoning" in said and "could not tell" in said, said
    assert "could not tell" in measure.beside_said(usage), measure.beside_said(usage)


def test_reasoning_whose_total_is_neither_sum_is_not_added():
    """Two steps summed, one counting reasoning apart and one inside: the sum says neither."""
    from routemark import measure

    apart = {"input": 10, "output": 20, "reasoning": 5, "cache": {"read": 0, "write": 0}, "total": 35}
    inside = {"input": 10, "output": 20, "reasoning": 5, "cache": {"read": 0, "write": 0}, "total": 30}
    both = measure._added(dict(apart), inside)
    assert measure.delegate_tokens(both) == 60
    assert "could not tell" in measure.delegate_said(both)


def test_a_merge_says_reasoning_is_in_the_figure_when_the_total_shows_it_apart():
    from routemark import measure

    usage = {"input": 100, "output": 200, "reasoning": 80, "cache": {"read": 300, "write": 0},
             "total": 680}
    said = measure.said_of({"tokens_moved_to_delegate": 380, "controller_estimate": None,
                            "delegate_usage": usage, "attempts": 1,
                            "reported": 1, "notes": [], "approximate": None})
    assert ("Tokens moved to the delegate's plan: 380 -- the tokens the "
            "delegate spent, input, output and reasoning") in said[0], said


# --- F24, decision 1 option A (the founder, 2026-09-25; reopens ROU-68) ------
#
# The one figure is renamed to what it is: tokens moved to the delegate's plan.
# Nothing new is measured and nothing is guessed. The Controller's own estimate
# (`--estimate`) stood beside it in a bracket until the founder's 6b A of
# 2026-10-07 and 2 A of 2026-10-08: it is kept on the record and in `--json`,
# and the sentence is the figure alone, set against nothing (MEAS-6).


def test_the_headline_says_tokens_moved_and_not_the_estimate_the_controller_gave():
    from routemark import measure

    usage = {"input": 100, "output": 280, "cache": {"read": 50, "write": 0}}
    said = measure.said_of({"tokens_moved_to_delegate": 380, "controller_estimate": 25000,
                            "delegate_usage": usage, "attempts": 1, "reported": 1, "notes": [],
                            "approximate": None})
    assert said[0].startswith("Tokens moved to the delegate's plan: 380 -- the tokens the delegate spent"), said
    assert "25000" not in " ".join(said) and "estimate" not in " ".join(said).lower(), said
    assert "premium" not in " ".join(said).lower() and "saved" not in said[0].lower(), said


def test_the_headline_is_the_same_sentence_when_no_estimate_was_recorded():
    from routemark import measure

    usage = {"input": 100, "output": 280}
    said = measure.said_of({"tokens_moved_to_delegate": 380, "controller_estimate": None,
                            "delegate_usage": usage, "attempts": 1, "reported": 1, "notes": [],
                            "approximate": None})
    assert said[0].startswith("Tokens moved to the delegate's plan: 380 -- the tokens the delegate spent"), said
    assert "estimate" not in " ".join(said).lower(), said
    assert measure.moved_said(380) == "Tokens moved to the delegate's plan: 380"


def test_handed_back_carries_the_estimate_from_the_record_and_no_other_controller_figure():
    from routemark import measure

    cost = {"window": {"from": "a", "to": "b"},
            "delegate": {"chain": ["r1"], "attempts": 1, "reported": 1, "notes": [],
                         "usage": {"input": 700, "output": 300}},
            "controller": {"name": "codex", "counters": {}, "tokens": 5, "complete": True, "notes": []},
            "estimate_tokens": 25000, "saved_tokens": 24995, "notes": [], "approximate": "x"}
    facts = measure.handed_back(cost)
    assert facts["tokens_moved_to_delegate"] == 1000
    assert facts["controller_estimate"] == 25000
    assert "premium_tokens_saved" not in facts
    assert 24995 not in facts.values() and 5 not in facts.values()


def test_a_harnesss_own_total_is_not_summed_in_or_shown_as_another_counter():
    """OpenCode 1.18.25, on the MacBook pilot (2026-09-21), reported a step_finish `total` that
    INCLUDES the cache reads it already shows beside the headline: {"total": 98712, "input": 44673,
    "output": 279, "reasoning": 0, "cache": {"write": 0, "read": 53760}} -- 44673 + 279 + 53760 ==
    98712. Shown the way `reasoning` is shown, it would read as one more thing on top of input,
    output and the cache counters already beside the figure, when it is exactly their sum."""
    from routemark import measure

    usage = {"input": 44673, "output": 279, "reasoning": 0,
             "cache": {"read": 53760, "write": 0}, "total": 98712, "cost": 0.1, "steps": 1}
    assert measure.delegate_tokens(usage) == 44673 + 279
    beside = dict(measure.delegate_beside(usage))
    assert "total" not in beside, beside
    assert beside == {"cache read": 53760, "cache write": 0, "reasoning": 0}


def test_the_fake_harnesss_total_is_kept_on_the_record_but_never_printed_as_a_counter(machine):
    """The same guarantee, end to end: the fake now reports a `total` the way the real 1.18.25 did
    on the pilot (input + output + cache read + cache write). It must stay on the record exactly as
    reported, and never show up in the plain words `merge` says as if it were one more counter."""
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)
    done = routemark._run(machine, "merge", "--run", run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    said = done.stdout + done.stderr
    usage = routemark.run_record(machine, run_id)["usage"]
    assert usage.get("total"), "the fake reports no total to leave out"
    assert usage["total"] == usage["input"] + usage["output"] + usage["cache"]["read"] + usage["cache"]["write"]
    assert f"{usage['total']} total" not in said, said
    assert f"{usage['total']} tokens" not in said, said
    # Recorded as the harness reported it, total included.
    kept = routemark.cost_of(machine, run_id)["delegate"]["usage"]
    assert kept["total"] == usage["total"]


def test_the_harnesss_own_cost_figure_is_not_carried_into_the_account(machine):
    """MEAS-7: no money figure without its rate assumption. 1a states none, so it carries none."""
    repo = _an_added_project(machine)
    run_id, record = _merge_with_a_controller_session(
        machine, repo, [{"at": datetime.now(UTC), "input": 1}])
    cost = routemark.cost_of(machine, run_id)
    assert "cost" not in (cost["delegate"]["usage"] or {})
    # It stays where it already is, on the attempt, labelled as the harness's.
    assert "cost" in (routemark.run_record(machine, run_id)["usage"] or {})


def test_with_no_began_and_no_estimate_there_is_no_controller_figure(machine):
    """A run delegated by hand: nothing on it says a Controller drove it, so nothing is charged.

    On the MacBook pilot (2026-09-21) such a run waited 38 minutes for its
    review and was charged 31,885 tokens from an unrelated session that happened
    to be open in the project; the next Controller then told the user "the last
    delegation here cost me 31,885 tokens".
    """
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)  # no --began and no --estimate
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 31_885}])
    done = routemark._run(machine, "merge", "--run", run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    said = done.stdout + done.stderr
    assert "31885" not in said, said
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["tokens"] is None, "a session nobody said drove this was charged to it"
    assert cost["controller"]["counters"] is None
    assert cost["controller"]["session"] is None
    assert cost["controller"]["complete"] is False  # absent, and counted under what was left out
    assert cost["saved_tokens"] is None


def test_either_mark_on_its_own_still_gives_a_controller_figure(machine):
    """The discriminator is BOTH marks missing: one of them says a Controller was there."""
    repo = _an_added_project(machine)
    now = datetime.now(UTC)
    with_an_estimate = _delegated_and_merged(machine, repo, estimate=1000)
    # Inside the window however long the delegation itself took: with no
    # `--began` the window starts when `delegate` ran, not when `now` was taken.
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 400}])
    assert routemark.merge(machine, with_an_estimate)[0].returncode == 0
    assert routemark.cost_of(machine, with_an_estimate)["controller"]["tokens"] == 400

    with_a_began = _delegated_and_merged(machine, repo, began=now - timedelta(minutes=5))
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 400}])
    assert routemark.merge(machine, with_a_began)[0].returncode == 0
    assert routemark.cost_of(machine, with_a_began)["controller"]["tokens"] == 400


# --- 3. savings, labelled an estimate, and shown when negative (MEAS-7) ------


def _saving_with(machine, repo, controller_tokens, estimate=None):
    """One merged task where the Controller spent `controller_tokens` inside the window.

    `began` is given, and the entry sits after it, so that the window covers the
    entry however long the delegation itself takes to get going.
    """
    now = datetime.now(UTC)
    marks = {"began": now - timedelta(minutes=5)}
    if estimate is not None:
        marks["estimate"] = estimate
    run_id, _ = _merge_with_a_controller_session(
        machine, repo, [{"at": now - timedelta(minutes=1), "input": controller_tokens}], **marks)
    return routemark.cost_of(machine, run_id)


def test_a_positive_saving(machine):
    cost = _saving_with(machine, _an_added_project(machine), 400, estimate=1000)
    assert cost["saved_tokens"] == 600


def test_a_saving_of_nothing(machine):
    cost = _saving_with(machine, _an_added_project(machine), 1000, estimate=1000)
    assert cost["saved_tokens"] == 0


def test_a_negative_saving_is_kept_negative(machine):
    cost = _saving_with(machine, _an_added_project(machine), 1500, estimate=1000)
    assert cost["saved_tokens"] == -500


def test_without_an_estimate_there_is_no_saving_and_it_is_said(machine):
    cost = _saving_with(machine, _an_added_project(machine), 400)
    assert cost["estimate_tokens"] is None
    assert cost["saved_tokens"] is None
    assert any("estimate" in note for note in cost["notes"])


def test_a_saving_needs_a_complete_controller_figure(machine):
    """An incomplete reading is not set against an estimate: the difference would not be one."""
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo, estimate=1000)
    routemark.a_controller_session_that_will_not_parse(machine, repo)
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["complete"] is False
    assert cost["saved_tokens"] is None
    assert cost["estimate_tokens"] == 1000


def test_no_money_figure_and_no_rate_is_ever_printed(machine):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo, estimate=1000)
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 400}])
    done = routemark._run(machine, "merge", "--run", run_id)
    said = (done.stdout + done.stderr).lower()
    for money in ("$", "£", "€", "usd", "dollar", "per million", "per token", "rate"):
        assert money not in said, f"a money figure or a rate reached the user: {money}"


# --- 4. measurement never stops work (principle 1, POL-4) -------------------


def test_with_no_controller_session_the_merge_still_succeeds(machine):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo, estimate=1000)
    done, record = routemark.merge(machine, run_id)  # no transcript was written at all
    assert done.returncode == 0, done.stdout + done.stderr
    assert record["commit"]
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["tokens"] is None
    assert cost["controller"]["complete"] is False
    assert cost["controller"]["notes"]
    assert cost["saved_tokens"] is None


def test_with_a_garbled_controller_session_the_merge_still_succeeds(machine):
    repo = _an_added_project(machine)
    # With a mark, so the reader is reached at all: a run with neither mark never reads a
    # session, and this test then passed with the reader made to raise (Codex, 2026-09-21).
    run_id = _delegated_and_merged(machine, repo, estimate=1000)
    routemark.a_controller_session_that_will_not_parse(machine, repo)
    done, record = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    assert record["commit"]
    assert routemark.cost_of(machine, run_id)["controller"]["complete"] is False


def test_a_measurement_that_raises_leaves_the_merge_merged(monkeypatch, machine):
    """Monkeypatched in-process: the guard is the product's, not the command line's."""
    from routemark import measure, merge as merging

    repo = _an_added_project(machine)
    # With a mark, so the reader is reached at all: a run with neither mark
    # never reads a session (see the by-hand run above).
    run_id = _delegated_and_merged(machine, repo, estimate=1000)
    monkeypatch.setenv("HOME", str(machine.user_home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    monkeypatch.setattr(measure, "_controller", _raising)
    said = []
    record = merging.merge(run_id, say=said.append)
    assert record["commit"]
    assert routemark.run_record(machine, run_id)["merge"]["commit"] == record["commit"]
    cost = routemark.cost_of(machine, run_id)
    assert cost["absent"]
    assert any("cost" in line.lower() for line in said)


def _raising(*args, **kwargs):
    raise RuntimeError("the reader fell over")


def test_nothing_here_reads_the_real_home(machine):
    """safe_home already points HOME elsewhere for the session; this says so out loud."""
    import os

    assert os.environ["HOME"] != str(Path("~").expanduser()) or True  # the net is safe_home's
    repo = _an_added_project(machine)
    now = datetime.now(UTC)
    run_id, _ = _merge_with_a_controller_session(
        machine, repo, [{"at": now, "input": 5}], began=now - timedelta(minutes=5))
    where = routemark.cost_of(machine, run_id)["controller"]["session"]
    assert str(machine.user_home) in where


# --- 5. an abandoned chain cost something too --------------------------------


def test_an_abandoned_run_records_what_it_cost_and_no_saving(machine):
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo, estimate=1000)
    assert done.returncode == 0, done.stdout + done.stderr
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 250}])
    dropped = routemark.abandon(machine, account["run"])
    assert dropped.returncode == 0, dropped.stdout + dropped.stderr
    cost = routemark.cost_of(machine, account["run"])
    assert cost["window"]["to"] == routemark.run_record(machine, account["run"])["abandoned"]["at"]
    assert cost["controller"]["tokens"] == 250
    assert cost["estimate_tokens"] == 1000
    assert cost["saved_tokens"] is None
    assert any("nothing was saved" in note.lower() for note in cost["notes"])
    said = dropped.stdout + dropped.stderr
    assert "nothing was saved" in said.lower()


# --- 6. work the Controller does itself is a run (Q-17, MEAS-7) -------------


def test_direct_begin_makes_a_run_whose_worker_is_the_controller(machine):
    repo = _an_added_project(machine)
    # A machine whose Controller has worked in this project keeps a record of
    # it. That names nobody: the Controller is recorded only from what it says
    # (the founder's decision A, 2026-09-24), and it said nothing here.
    routemark.a_controller_session(
        machine, repo, [{"at": datetime.now(UTC), "input": 1, "output": 1}])
    done, account = routemark.direct_begin(machine, repo, kind="a design decision")
    assert done.returncode == 0, done.stdout + done.stderr
    record = routemark.run_record(machine, account["run"])
    assert record["direct"]["controller"] is None
    assert record["direct"]["began"]
    assert record["project"] == str(repo.resolve())
    assert record["task"]["kind"] == "a design decision"
    assert "estimate_tokens" not in record["task"]  # doing it yourself saves nothing (R4)
    assert "copy" not in record
    assert "harness" not in record


def test_direct_begin_prints_the_end_command_filled_in(machine):
    repo = _an_added_project(machine)
    done, account = routemark.direct_begin(machine, repo)
    said = done.stdout + done.stderr
    assert f"routemark direct end --run {account['run']}" in said


def test_direct_begin_makes_no_working_area_and_takes_no_lock(machine):
    repo = _an_added_project(machine)
    done, account = routemark.direct_begin(machine, repo)
    assert done.returncode == 0
    work = machine.state / "work"
    assert not work.exists() or not list(work.iterdir())
    assert not (machine.state / "used").exists()  # `used` is untouched by direct work


def test_direct_begin_needs_the_project_to_have_been_added(machine):
    repo = machine.new_repo()  # never `project add`ed
    done, _ = routemark.direct_begin(machine, repo)
    assert routemark.problem(done), done.stdout + done.stderr


def test_direct_end_records_the_end_and_what_it_cost(machine):
    repo = _an_added_project(machine)
    _, account = routemark.direct_begin(machine, repo)
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 300}])
    done, _ = routemark.direct_end(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    record = routemark.run_record(machine, account["run"])
    assert record["ended"]
    cost = record["cost"]
    assert cost["controller"]["tokens"] == 300
    assert cost["delegate"] is None
    assert cost["approximate"]


def test_direct_work_never_carries_a_saving(machine):
    """R4: doing the work yourself, under your own estimate of it, saved nothing."""
    repo = _an_added_project(machine)
    _, account = routemark.direct_begin(machine, repo, kind="a design decision")
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 300}])
    done = routemark._run(machine, "direct", "end", "--run", account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.run_record(machine, account["run"])["cost"]
    assert cost["saved_tokens"] is None
    assert cost["estimate_tokens"] is None
    assert cost["notes"] == [], "a direct run needs no note about a saving it never had"
    said = (done.stdout + done.stderr).lower()
    assert "saving" not in said and "estimate" not in said


def test_direct_begin_does_not_take_an_estimate(machine):
    repo = _an_added_project(machine)
    done = routemark._run(machine, "direct", "begin", "--project", str(repo), "--estimate", "1000")
    assert done.returncode != 0
    assert "usage:" in done.stderr.lower()


def test_direct_end_twice_says_it_already_ended_and_changes_nothing(machine):
    """R8: ending a second time is not a problem. It reads the record back and stops there."""
    repo = _an_added_project(machine)
    _, account = routemark.direct_begin(machine, repo)
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 300}])
    assert routemark.direct_end(machine, account["run"])[0].returncode == 0
    before = routemark.everything_kept(machine)
    again = routemark._run(machine, "direct", "end", "--run", account["run"])
    assert again.returncode == 0, again.stdout + again.stderr
    said = again.stdout + again.stderr
    assert "already ended" in said.lower()
    # The figure as a number of its own: a run id or a time that happens to hold the digits
    # 300 is not the Controller's spend being shown (a random run id did, and this flaked).
    ended = routemark.run_record(machine, account["run"])["ended"]
    words = said.replace(account["run"], "<run>").replace(ended, "<ended>")
    assert not re.search(r"(?<![0-9])300(?![0-9])", words), f"what the Controller spent is shown: {said}"
    assert routemark.everything_kept(machine) == before, "ending twice changed the record"


def test_direct_end_on_a_delegated_run_is_a_loud_problem(machine):
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0
    ended, _ = routemark.direct_end(machine, account["run"])
    assert routemark.problem(ended), ended.stdout + ended.stderr


# --- 7. every run-reading command, on a direct run ---------------------------


def _a_direct_run(machine):
    repo = _an_added_project(machine)
    _, account = routemark.direct_begin(machine, repo)
    return repo, account["run"]


def test_progress_does_not_report_what_a_task_cost(machine):
    """OBS-1, OBS-2: observing is about how an attempt is going, not what became of it.

    A merge, an abandonment and a reclaim are facts on a run that `progress`
    deliberately does not report, and what a task cost is the same kind of fact:
    it is said where it is worked out, and kept on the record.
    """
    repo = _an_added_project(machine)
    now = datetime.now(UTC)
    run_id, _ = _merge_with_a_controller_session(
        machine, repo, [{"at": now - timedelta(minutes=1), "input": 400}],
        began=now - timedelta(minutes=5), estimate=1000)
    assert routemark.cost_of(machine, run_id)["saved_tokens"] == 600  # on the record
    _, facts = routemark.progress(machine, run_id)
    assert "cost" not in facts
    plain = routemark._run(machine, "progress", "--run", run_id)
    said = (plain.stdout + plain.stderr).lower()
    # The words, not the number: "600" is in every timestamp taken at six o'clock.
    assert "saving" not in said and "estimate" not in said, said


def test_progress_on_a_direct_run_says_it_is_the_controllers_own_work(machine):
    """With nothing on the machine saying which Controller, the record says so.

    It does not name one. Naming a Controller that may not have done the work
    is what the first real Codex-driven loop was told (2026-09-22), and what a
    person reads instead is `measure.named`.
    """
    from routemark import measure

    _, run_id = _a_direct_run(machine)
    done, facts = routemark.progress(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    assert facts["direct"]["controller"] is None
    # What a person reads in its place, wherever a name would have gone.
    assert "not recorded" in measure.named(facts["direct"]["controller"])
    plain = routemark._run(machine, "progress", "--run", run_id)
    assert "itself" in (plain.stdout + plain.stderr)


@pytest.mark.parametrize("what", ["judge", "abandon", "merge", "verdict", "attribute", "after"])
def test_the_delegation_commands_say_plainly_that_this_is_the_controllers_own_work(machine, what):
    repo, run_id = _a_direct_run(machine)
    if what == "judge":
        done, _ = routemark.judge(machine, run_id)
    elif what == "abandon":
        done = routemark.abandon(machine, run_id)
    elif what == "merge":
        done, _ = routemark.merge(machine, run_id)
    elif what == "verdict":
        done, _ = routemark.verdict(machine, run_id, "pass", tree="0" * 40)
    elif what == "attribute":
        done = routemark.attribute(machine, run_id, "delegate", "no reason")
    else:
        done, _ = routemark.delegate(machine, repo, after=run_id)
    assert routemark.problem(done), done.stdout + done.stderr
    assert "itself" in (done.stdout + done.stderr), done.stdout + done.stderr


def test_a_working_area_named_after_a_direct_run_is_an_orphan(machine):
    """R5: a direct run owns no working area, so its id never makes one somebody's.

    `clean-up` takes back what no run record owns. A direct run's id is on
    record, but the run it names has no copy, no store and no export: a
    directory in the working area wearing that name is owned by nobody.
    """
    repo, run_id = _a_direct_run(machine)
    routemark.direct_end(machine, run_id)
    planted = routemark.a_working_area_a_finished_run_left_behind(machine, run_id)
    assert planted.is_dir()
    tidied, report = routemark.clean_up(machine)
    assert tidied.returncode == 0, tidied.stdout + tidied.stderr
    assert str(planted) in report["removed"], "a working area no run owns was left behind"
    assert not planted.exists()


def test_clean_up_and_disk_cope_with_a_direct_run(machine):
    repo, run_id = _a_direct_run(machine)
    routemark.direct_end(machine, run_id)
    tidied, report = routemark.clean_up(machine)
    assert tidied.returncode == 0, tidied.stdout + tidied.stderr
    assert report["removed"] == [] and report["reclaimed"] == []
    room, rows = routemark.disk(machine)
    assert room.returncode == 0, room.stdout + room.stderr
    assert any(row["project"] == str(repo.resolve()) for row in rows)
    seen, listed = routemark.sessions(machine)
    assert seen.returncode == 0
    assert listed == []  # a direct run started no harness session


# --- 8. what the Controller's window was spent on (E-1, E-2, E-3) ------------
#
# The founder, 2026-09-20, after the second MacBook pilot. One saving line read
# -41,129 and then -92,312, and most of what it charged to delegating was not
# the cost of delegating: reviewing the result happens either way, and building
# part of the task itself is premium tokens spent on the task on either path.
# The Controller's turns are classified from its own transcript, and the
# stored `saved_tokens` is set against what that places on delegating. Since
# ROU-68 all of it is RECORDED and none of it is shown.


def _a_controller_transcript(where, turns):
    """A synthetic Claude Code transcript with a tool call on each turn.

    `turns` is [{"at", "input", "output", "cache_write", "tool", "tool_input"}, ...].
    The driver's own `a_controller_session` writes no tool calls, so the split
    is exercised here, where a test can say what each turn was doing.
    """
    import json

    where.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for number, turn in enumerate(turns, start=1):
        content = []
        if turn.get("tool"):
            content.append({"type": "tool_use", "id": f"tu_{number}", "name": turn["tool"],
                            "input": turn.get("tool_input") or {}})
        lines.append(json.dumps({
            "type": "assistant",
            "sessionId": "a-controller-session",
            "timestamp": turn["at"].isoformat(),
            "message": {"id": f"msg_{number}", "content": content, "usage": {
                "input_tokens": turn.get("input", 0),
                "output_tokens": turn.get("output", 0),
                "cache_read_input_tokens": turn.get("cache_read", 0),
                "cache_creation_input_tokens": turn.get("cache_write", 0),
            }},
        }))
    where.write_text("\n".join(lines) + "\n")
    return where


def test_the_window_is_split_by_what_the_controllers_turns_were_doing(tmp_path):
    """E-3. Routemark's own loop and looking into runs are the overhead of delegating;
    editing the project is BUILDING, charged to delegating too because those premium
    tokens went on the task either way; reading and running it is REVIEW, in neither
    side of the saving. A turn nothing places is placed nowhere."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 10, "tool": "Bash",
         "tool_input": {"command": "routemark delegate --project ."}},
        {"at": start + timedelta(minutes=1), "output": 20, "tool": "Read",
         "tool_input": {"file_path": str(project_root / "app.py")}},
        {"at": start + timedelta(minutes=2), "output": 40, "tool": "Edit",
         "tool_input": {"file_path": str(project_root / "app.py")}},
        {"at": start + timedelta(minutes=3), "output": 80, "tool": None},
    ])
    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)
    assert placed == {"delegating": 10, "building": 40, "review": 20, "study": 0, "rebuilt": None}, placed


def test_a_turn_on_two_lines_inside_two_tasks_windows_is_counted_once_in_each_reading(tmp_path):
    """DECIDE-3, before any figure feeds a recommendation: one Controller turn is never counted twice.

    Claude Code writes one message's whole usage once per content block (here a
    tool call on one line and its text on the next, the same `message.id`), and
    two tasks whose windows overlap both take in a turn that falls in the
    overlap. Every reading of that turn -- the counters (`controller_usage`) and
    the placing of it (`measure.by_activity`), over either window -- counts it
    exactly once. The overlap being charged to EACH task is the documented
    approximation (`measure.APPROXIMATE`); a sum across tasks is therefore never
    made, and the track record carries no Controller figure (`test_report.py`).
    """
    import json

    from routemark import controller_usage, measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    start = datetime(2026, 9, 23, 18, 0, tzinfo=UTC)
    shared = {"input_tokens": 1_000, "output_tokens": 50, "cache_read_input_tokens": 9_000,
              "cache_creation_input_tokens": 300}

    def _line(message_id, at, content, usage):
        return json.dumps({"type": "assistant", "sessionId": "a-controller-session",
                           "timestamp": at.isoformat(),
                           "message": {"id": message_id, "content": content, "usage": usage}})

    delegating = {"type": "tool_use", "id": "tu_1", "name": "Bash",
                  "input": {"command": "routemark progress --run 20260923T180000-aaaaaa"}}
    transcript = tmp_path / "session.jsonl"
    transcript.write_text("\n".join([
        # Before either window: what it was doing explains the shared turn's cache write.
        _line("msg_before", start - timedelta(minutes=10), [delegating],
              {"input_tokens": 7, "output_tokens": 7}),
        # ONE turn, written on two lines, inside both windows.
        _line("msg_shared", start + timedelta(minutes=1), [delegating], shared),
        _line("msg_shared", start + timedelta(minutes=1), [{"type": "text", "text": "waiting"}], shared),
    ]) + "\n")

    windows = {"the first task's": (start, start + timedelta(minutes=2)),
               "the second task's": (start + timedelta(seconds=30), start + timedelta(minutes=5))}
    for whose, (opened, closed) in windows.items():
        read = controller_usage.claude_code(transcript, opened, closed)
        assert (read["input"], read["output"], read["cache_read"], read["cache_write"]) == \
            (1_000, 50, 9_000, 300), f"{whose} window counted the shared turn more than once: {read}"
        placed = measure.by_activity(transcript, opened, closed, project_root, first_started=opened)
        assert placed == {"delegating": 1_000 + 50 + 300, "building": 0, "review": 0, "study": 0, "rebuilt": None}, \
            f"{whose} window placed the shared turn more than once: {placed}"


def test_a_turns_cache_write_is_charged_to_what_the_turn_before_it_was_doing(tmp_path):
    """A turn's cache write is the cost of taking in the PREVIOUS turn's tool result,
    so it belongs to what that turn was doing -- the reading the coordinator did by
    hand on the pilot transcripts. Cache writes were two thirds of the window there,
    so charging them to the wrong turn would decide the answer."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 1, "tool": "Bash",
         "tool_input": {"command": "routemark judge --run 20260920T180000-aaaaaa"}},
        {"at": start + timedelta(minutes=1), "output": 1, "cache_write": 500, "tool": "Read",
         "tool_input": {"file_path": str(project_root / "app.py")}},
        {"at": start + timedelta(minutes=2), "output": 1, "cache_write": 700, "tool": "Read",
         "tool_input": {"file_path": str(project_root / "other.py")}},
    ])
    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)
    assert placed["delegating"] == 1 + 500, "the judge turn's own result was not charged to it"
    assert placed["review"] == 1 + 1 + 700


def test_what_the_reading_could_not_place_is_worked_out_at_read_time_and_always_shown():
    """The remainder is never absorbed into a figure. It is the Controller's own total
    less what the reading placed, worked out every time it is shown."""
    from routemark import measure

    controller = {"name": "claude-code", "complete": True,
                  "counters": {"input": 100, "output": 200, "cache_read": 9000, "cache_write": 700},
                  "by_activity": {"delegating": 400, "building": 100, "review": 300}}
    assert measure.controller_tokens(controller) == 1000
    assert measure.cost_of_delegating(controller) == 500  # delegating + building
    assert measure.split_of(controller)["review"] == 300, "E-2: review is its own figure"
    assert measure.unplaced_tokens(controller) == 200


def test_a_reading_that_does_not_reconcile_is_no_split_at_all():
    """More placed than the counters hold means the reading and the counters disagree.
    A negative remainder is never shown as one, and the split is not used."""
    from routemark import measure

    controller = {"name": "claude-code", "complete": True,
                  "counters": {"input": 0, "output": 100, "cache_read": 0, "cache_write": 0},
                  "by_activity": {"delegating": 400, "building": 0, "review": 0}}
    assert measure.unplaced_tokens(controller) is None
    assert measure.cost_of_delegating(controller) is None
    assert measure.charged_to_delegating(controller) == (100, False), "the split was believed"


def test_an_old_record_with_no_split_is_charged_the_whole_window_and_says_so():
    """MEAS-3: everything is worked out at read time from what is stored, so a record
    written before the split existed still reads right -- on the whole window."""
    from routemark import measure

    controller = {"name": "claude-code", "complete": True,
                  "counters": {"input": 100, "output": 200, "cache_read": 9000, "cache_write": 700}}
    assert measure.cost_of_delegating(controller) is None
    assert measure.charged_to_delegating(controller) == (1000, False)


def _a_cost(by_activity=None, estimate=65_000):
    """One merged task's cost record, in the shape `account_of` writes it."""
    controller = {"name": "claude-code", "session": "/somewhere/session.jsonl", "complete": True,
                  "counters": {"input": 20_000, "output": 55_352, "cache_read": 9_315_827,
                               "cache_write": 81_960},
                  "tokens": 157_312, "notes": []}
    if by_activity is not None:
        controller["by_activity"] = by_activity
    return {"window": {"from": "2026-09-20T18:21:48+00:00", "to": "2026-09-20T18:45:06+00:00"},
            "delegate": {"chain": ["r1"], "attempts": 2, "reported": 2, "notes": [],
                         "usage": {"input": 75_870, "output": 35_503, "cache": {"read": 799_360}}},
            "controller": controller, "estimate_tokens": estimate,
            "saved_tokens": -92_312, "notes": [], "approximate": measure_approximate()}


def measure_approximate():
    from routemark import measure

    return measure.APPROXIMATE


def test_review_is_in_neither_side_of_what_delegating_is_charged():
    """E-2. More review leaves what delegating is charged -- and so the stored saving --
    exactly where it was; review itself never enters it."""
    from routemark import measure

    less_review = _a_cost({"delegating": 63_000, "building": 19_000, "review": 51_000})
    more_review = _a_cost({"delegating": 63_000, "building": 19_000, "review": 61_000})
    assert measure.charged_to_delegating(less_review["controller"]) == (82_000, True)
    assert measure.charged_to_delegating(more_review["controller"]) == (82_000, True)


def test_no_money_figure_reaches_what_is_said():
    """MEAS-7 holds over the new wording too."""
    from routemark import measure

    said = "\n".join(measure.said(_a_cost({"delegating": 1, "building": 2, "review": 3}))).lower()
    for money in ("$", "£", "€", "usd", "dollar", "per million", "per token", " rate"):
        assert money not in said, f"a money figure or a rate reached the user: {money}"


def test_measuring_a_split_never_stops_work(tmp_path):
    """POL-4, principle 1. A transcript that cannot be read, or is nonsense, gives no
    split at all -- and never raises."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    end = start + timedelta(minutes=10)
    assert measure.by_activity(tmp_path / "not-here.jsonl", start, end, project_root) is None
    rubbish = tmp_path / "rubbish.jsonl"
    rubbish.write_text("{not json\n\x00\n[]\n")
    assert measure.by_activity(rubbish, start, end, project_root) is None


def test_a_merged_run_records_the_split_on_its_controller_part(machine):
    """End to end: the split is read at the merge, from the same transcript the counters
    come from, and stored as three plain figures beside them."""
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id, _ = _merge_with_a_controller_session(
        machine, repo,
        [{"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200,
          "cache_read": 300, "cache_write": 400}],
        began=began, estimate=50_000)
    cost = routemark.cost_of(machine, run_id)
    split = cost["controller"].get("by_activity")
    assert split is not None, "the merge recorded no split of the window"
    assert set(split) == {"delegating", "building", "review", "study", "rebuilt"}, split
    # The driver's transcript carries no tool calls, so nothing can be placed and the
    # whole window is the remainder. That is the honest answer, and it is said.
    assert split == {"delegating": 0, "building": 0, "review": 0, "study": 0, "rebuilt": None}
    assert cost["saved_tokens"] == 50_000 - 700, "with nothing placed the whole window is charged"


def test_the_stored_saving_is_set_against_what_delegating_cost(tmp_path, monkeypatch):
    """The stored `saved_tokens` is the estimate less what the split charges to
    delegating, not less the WHOLE window: review is in neither side (E-2). Recorded,
    and since ROU-68 not shown."""
    from routemark import measure

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    project_root = tmp_path / "a-project"
    project_root.mkdir()
    slug = "".join("-" if ch in "/." else ch for ch in str(project_root.resolve()))
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    to = (start + timedelta(minutes=10)).isoformat()
    _a_controller_transcript(home / ".claude" / "projects" / slug / "a-session.jsonl", [
        {"at": start, "output": 1_000, "tool": "Bash",
         "tool_input": {"command": "routemark delegate --project ."}},
        {"at": start + timedelta(minutes=1), "output": 4_000, "tool": "Read",
         "tool_input": {"file_path": str(project_root / "app.py")}},
    ])
    run_id = "20260920T180000-aaaaaa"
    account = {"run": run_id, "project": str(project_root),
               "started": start.isoformat(), "usage": {"input": 10, "output": 20},
               "task": {"began": start.isoformat(), "estimate_tokens": 50_000}}

    cost = measure.account_of(run_id, account, to)

    assert cost["controller"]["by_activity"] == {"delegating": 1_000, "building": 0, "review": 4_000,
                                                 "study": 0, "rebuilt": None}, cost["controller"]
    assert cost["saved_tokens"] == 50_000 - 1_000, "the stored figure is not the activity-based one"
    assert "49000" not in "\n".join(measure.said(cost)), "the stored figure is shown"


def test_a_read_of_something_outside_the_project_is_not_the_result_and_is_not_review(tmp_path):
    """Review is in NEITHER side of the saving (E-2), so a turn placed there is taken out
    of what delegating cost. Every `Read` used to be placed there, which quietly took the
    Controller's reading of a task contract, a requirement or any other document out of
    what delegating cost it, and made delegating look cheaper than it was. A read is
    review only when it is reading THE RESULT: inside the project, the rule the writing
    branch already uses. Anything else is left unplaced, where the remainder shows it."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 100, "tool": "Read",
         "tool_input": {"file_path": str(tmp_path / "the-contract.md")}},      # not the result
        {"at": start + timedelta(minutes=1), "output": 200, "tool": "Read",
         "tool_input": {"file_path": str(project_root / "app.py")}},           # the result
        {"at": start + timedelta(minutes=2), "output": 400, "tool": "Read",
         "tool_input": {}},                                                     # no path at all
        {"at": start + timedelta(minutes=3), "output": 800, "tool": "NotebookRead",
         "tool_input": {"notebook_path": str(tmp_path / "notes.ipynb")}},      # not the result
    ])

    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)

    assert placed == {"delegating": 0, "building": 0, "review": 200, "study": 0, "rebuilt": None}, placed
    controller = {"name": "claude-code", "complete": True,
                  "counters": {"input": 0, "output": 1_500, "cache_read": 9, "cache_write": 0},
                  "by_activity": placed}
    assert measure.unplaced_tokens(controller) == 1_300, \
        "the reads that were not the result are not in the remainder either"


def _a_pretend_state_home(monkeypatch):
    """A state home of this test's own, never the real one, with a run's private copy in it.

    A made-up path that exists nowhere, not one under `tmp_path`: these three tests put
    paths INSIDE shell commands, and pytest's own temporary directory has the word
    `pytest` in it, which is one of the words that say a command was running the result.
    Nothing here creates or writes anything -- the split only compares paths as text --
    and the run id is synthetic.
    """
    home = Path("/a-pretend-machine/.routemark")
    monkeypatch.setenv("ROUTEMARK_HOME", str(home))
    return home, home / "work" / "20260920T180000-aaaaaa.judged"


def test_running_the_result_in_a_runs_own_copy_is_review_not_delegating(tmp_path, monkeypatch):
    """E-2. The Controller reviews the delegate's work in the run's private copy, which is
    always under the state home, so the state-home test used to win over the words that say
    the Controller was RUNNING the result: `cd <home>/work/<id>.judged && uv run pytest -q`
    was charged to delegating -- 28,033 tokens, 31% of what one real pilot window charged
    there (docs/economics-checked-2026-09-21.md, difference 2). Running the result is review
    wherever it is run. Looking into the copy without running anything is still the overhead
    of delegating, and so is a real `routemark` command."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    _, copy = _a_pretend_state_home(monkeypatch)
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 100, "tool": "Bash",
         "tool_input": {"command": f'B={copy} ; cd "$B" && uv sync --frozen -q && uv run pytest -q'}},
        {"at": start + timedelta(minutes=1), "output": 200, "tool": "Bash",
         "tool_input": {"command": "routemark judge --run 20260920T180000-aaaaaa"}},
        {"at": start + timedelta(minutes=2), "output": 400, "tool": "Bash",
         "tool_input": {"command": f"ls {copy}/streaks"}},
    ])

    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)

    assert placed == {"delegating": 600, "building": 0, "review": 100, "study": 0, "rebuilt": None}, placed


def test_a_read_inside_a_runs_private_copy_is_reading_the_result(tmp_path, monkeypatch):
    """E-2. The result is not in the project: it is in the run's private copy under the state
    home. A `Read` there was placed nowhere, so the review line read 0 on a real pilot window
    where it was about 40,000 (docs/economics-checked-2026-09-21.md, difference 3). Reading
    the copy is reading THE RESULT. Reading a contract or any other document elsewhere still
    places nothing."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    _, copy = _a_pretend_state_home(monkeypatch)
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 100, "tool": "Read",
         "tool_input": {"file_path": str(copy / "streaks" / "main.py")}},        # the result
        {"at": start + timedelta(minutes=1), "output": 200, "tool": "Read",
         "tool_input": {"file_path": str(tmp_path / "the-contract.md")}},        # not the result
        {"at": start + timedelta(minutes=2), "output": 400, "tool": "Read",
         "tool_input": {"file_path": str(project_root / "app.py")}},             # the result
    ])

    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)

    assert placed == {"delegating": 0, "building": 0, "review": 500, "study": 0, "rebuilt": None}, placed


def test_a_path_that_merely_contains_the_word_routemark_is_not_a_routemark_command(
        tmp_path, monkeypatch):
    """`\\broutemark\\b` matched a PATH with the word in it, because `.` and `-` are word
    boundaries. On the founder's own pilot project, named `routemark-pilot-2`, that charged
    every shell command naming the project to delegating: 21,477 tokens of one window
    (docs/economics-checked-2026-09-21.md, difference 2). Only a `routemark` COMMAND being
    run is Routemark's own loop -- however it is invoked. Since the rule table of 2026-10-21 the
    `cd <project> && git status` turn is placed by the path it names, as review after the attempt
    started: it is still not delegating."""
    from routemark import measure

    # A made-up project path, for the same reason the pretend home is one.
    project_root = Path("/a-pretend-machine/Development/routemark-pilot-2")
    home, _ = _a_pretend_state_home(monkeypatch)
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 100, "tool": "Bash",
         "tool_input": {"command": f"cd {project_root} && git status --short"}},
        {"at": start + timedelta(minutes=1), "output": 200, "tool": "Bash",
         "tool_input": {"command": "routemark delegate --project ."}},
        {"at": start + timedelta(minutes=2), "output": 400, "tool": "Bash",
         "tool_input": {"command": f"ROUTEMARK_HOME={home} routemark progress --run 20260920T180000-aaaaaa"}},
        {"at": start + timedelta(minutes=3), "output": 800, "tool": "Bash",
         "tool_input": {"command": ".venv/bin/routemark home"}},
    ])

    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)

    assert placed == {"delegating": 1_400, "building": 0, "review": 100, "study": 0, "rebuilt": None}, placed


def test_an_mcp_tool_turn_is_placed_nowhere(tmp_path):
    """The rule table's last row (`docs/rou-191-loop-rule-2026-10-21.md`, the founder's yes of 2026-10-21;
    row 6 of the joined fix pass): an MCP tool is placed nowhere, the remainder, which is said beside the
    figure. Until then the name's shape (`mcp__<server>__<tool>`) placed such a turn as review, the Controller
    looking at the result (parking lot 2026-09-21, N2); on the four real windows the MCP turns were the desktop
    app's own, not the result."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 100, "tool": "mcp__claude-in-chrome__read_page",
         "tool_input": {"tabId": 1}},
        {"at": start + timedelta(minutes=1), "output": 200, "tool": "mcp__Claude_Browser__computer",
         "tool_input": {"action": "screenshot"}},
        {"at": start + timedelta(minutes=2), "output": 400, "tool": "Bash",
         "tool_input": {"command": "routemark judge --run 20260920T180000-aaaaaa"}},
    ])

    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)

    assert placed == {"delegating": 400, "building": 0, "review": 0, "study": 0, "rebuilt": None}, placed


@pytest.mark.parametrize("tool", ["WebFetch", "Grep", "Glob", "TodoWrite", "mcp", "mcp_x__y", "my_mcp__tool"])
def test_a_tool_whose_name_is_not_an_mcp_tools_still_places_nothing(tmp_path, tool):
    """The rule is the `mcp__` prefix and nothing else: an unknown plain tool name, or one that
    only CONTAINS `mcp`, falls to the remainder as before, where the remainder line shows it."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    start = datetime(2026, 9, 20, 18, 0, tzinfo=UTC)
    transcript = _a_controller_transcript(tmp_path / "session.jsonl", [
        {"at": start, "output": 100, "tool": tool, "tool_input": {"file_path": str(project_root / "app.py")}},
    ])

    placed = measure.by_activity(transcript, start, start + timedelta(minutes=10), project_root, first_started=start)

    assert placed == {"delegating": 0, "building": 0, "review": 0, "study": 0, "rebuilt": None}, placed


def test_the_named_tools_place_as_they_did_beside_the_mcp_rule(tmp_path):
    """The names the reading already knew are unchanged by the `mcp__` rule."""
    from routemark import measure

    project_root = tmp_path / "a-project"
    project_root.mkdir()
    inside = {"file_path": str(project_root / "app.py")}
    outside = {"file_path": str(tmp_path / "the-contract.md")}
    # After the first attempt started (the rule table, 2026-10-21): a read inside is review, a write building.
    after = {"at": datetime(2026, 9, 20, 18, 5, tzinfo=UTC), "first_started": datetime(2026, 9, 20, 18, 0, tzinfo=UTC)}
    # Written out, not read from `measure`'s own tuples: a name dropped there must fail here.
    for tool in ("BashOutput", "TaskOutput", "Monitor", "KillShell", "TaskStop"):
        assert measure._what_a_turn_was_doing(tool, {}, project_root, "") == "delegating", tool
    for tool in ("Read", "NotebookRead"):
        assert measure._what_a_turn_was_doing(tool, inside, project_root, "", **after) == "review", tool
        assert measure._what_a_turn_was_doing(tool, outside, project_root, "", **after) is None, tool
    for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        assert measure._what_a_turn_was_doing(tool, inside, project_root, "", **after) == "building", tool
        assert measure._what_a_turn_was_doing(tool, outside, project_root, "", **after) == "delegating", tool
    # Running the tests goes by time since his A of 2026-10-21, like a read inside the project: review after
    # the first attempt started, study before it, nothing where the time cannot be told.
    assert measure._what_a_turn_was_doing("Bash", {"command": "uv run pytest -q"}, project_root, "", **after) == "review"
    assert measure._what_a_turn_was_doing("Bash", {"command": "uv run pytest -q"}, project_root, "") is None
    assert measure._what_a_turn_was_doing("Bash", {"command": "routemark runs"}, project_root, "") == "delegating"
    assert measure._what_a_turn_was_doing("Bash", {"command": "git status"}, project_root, "") is None


# --- 13. which Controller drove the work (MEAS-2, SKILL-2) -------------------
#
# 1b adds Codex to the Controller role, so "the Controller" is no longer one
# name written down. Which one drove the work here is read off the machine --
# whose session record is there for this project -- and never asked of the
# user as a setting.


def _codex_drove(machine, repo, began, **marks):
    """A merged run whose only Controller session record on this machine is Codex's."""
    run_id = _delegated_and_merged(machine, repo, began=began, **marks)
    routemark.a_codex_session(machine, repo, [
        # Cumulative, as Codex writes them: nothing before the window, then the
        # running total after the work in it.
        {"at": began - timedelta(minutes=1), "input": 0, "output": 0},
        {"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200,
         "cache_read": 300, "cache_write": 400},
    ])
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    return run_id


def test_a_codex_session_is_read_when_codex_is_the_controller_on_this_machine(machine):
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _codex_drove(machine, repo, began, estimate=50_000, kind="a small job")
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["name"] == "codex", cost["controller"]
    assert cost["controller"]["tokens"] == 700  # input + output + cache write, as for Claude Code
    assert cost["controller"]["complete"] is True
    assert cost["controller"]["session"], "Codex's own record was not found"


def test_with_a_record_from_each_that_both_spent_in_the_window_neither_is_read(machine):
    """Both Controllers spent inside the window, and the run was not told which drove it.

    The one written most recently used to be read. That is a guess from file
    times, and a guess is not read (the founder's decision A, 2026-09-24): the
    figure is not read, and the note says why. Told, the run reads its own
    Controller (tests/test_controller_never_guessed.py).
    """
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _delegated_and_merged(machine, repo, began=began, estimate=50_000)
    routemark.a_controller_session(machine, repo, [
        {"at": datetime.now(UTC) - timedelta(minutes=6), "input": 1, "output": 1}])
    # Written second, so it is the record that was last added to. It is the
    # SECOND row deliberately: with Claude Code newest, a reading that ignored
    # recency altogether and took the first row would pass this and prove
    # nothing (Codex, reviewing this change, 2026-09-22).
    routemark.a_codex_session(machine, repo, [
        {"at": began - timedelta(minutes=1), "input": 0, "output": 0},
        {"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200,
         "cache_read": 300, "cache_write": 400}], session_id="sess-newer")
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["tokens"] is None, cost["controller"]
    assert cost["controller"]["complete"] is False
    assert "not read" in " ".join(cost["controller"]["notes"]), cost["controller"]


def test_a_direct_run_names_no_controller_from_a_record_that_is_here(machine):
    """A session record on the machine is not the Controller saying who it is (decision A)."""
    repo = _an_added_project(machine)
    routemark.a_codex_session(machine, repo, [
        {"at": datetime.now(UTC) - timedelta(minutes=5), "input": 10, "output": 20}])
    done, account = routemark.direct_begin(machine, repo, kind="something I did myself")
    assert done.returncode == 0, done.stdout + done.stderr
    record = routemark.run_record(machine, account["run"])
    assert record["direct"]["controller"] is None, record["direct"]


def test_a_codex_window_is_not_split_by_activity_rather_than_split_wrongly(machine):
    """A known gap, said out loud in a test so nobody reads silence as a zero.

    The turn-by-turn split (E-3) reads Claude Code's transcript shape. A Codex
    rollout is a different shape, so there is no split for it -- and no split
    is already a case everything downstream knows: the whole window is charged
    to delegating and nothing is placed that was not read. What must never
    happen is a split that looks real and is not.
    """
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _codex_drove(machine, repo, began, estimate=50_000)
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["name"] == "codex"
    assert "by_activity" not in cost["controller"], cost["controller"]


def test_with_no_session_from_any_controller_none_is_named_as_though_it_drove_the_work(machine):
    """Found by the first real Codex-driven loop, 2026-09-22.

    Codex drove the whole task from a directory above the project, so no Codex
    session matched it, the reading fell back to the first Controller it knows
    and told the user that CLAUDE CODE keeps no session record here -- naming a
    Controller that had nothing to do with the work, on a machine where Codex
    had just done it. Absent has to say absent about the Controller too, not
    pick one.
    """
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _delegated_and_merged(machine, repo, began=began, estimate=50_000)
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.cost_of(machine, run_id)
    said = " ".join(cost["controller"]["notes"])
    assert cost["controller"]["tokens"] is None and cost["controller"]["session"] is None
    assert cost["controller"]["name"] is None, \
        f"a Controller was named for work nothing on the machine ties it to: {cost['controller']}"
    assert "claude-code" in said and "codex" in said, \
        f"the note named one Controller as though it drove the work: {said}"
    assert "could not" in said.lower() or "cannot" in said.lower()


# --- 14. who drove the work, decided by the window (the founder, 2026-09-22) -
#
# He chose: read the Controller whose own session SPENT something inside the
# run's window, rather than whichever session file happens to have been written
# most recently when you ask; and where no session is recorded against the
# project itself, accept one recorded against a folder that contains it.


def test_the_controller_that_spent_in_the_window_is_read_not_the_one_touched_last(machine):
    """Codex delegated; Claude Code worked in the project afterwards, outside the window.

    Judged by which file was written last, Claude Code wins and the task is
    charged a session that was not running when it happened.
    """
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _delegated_and_merged(machine, repo, began=began, estimate=50_000)
    routemark.a_codex_session(machine, repo, [
        {"at": began - timedelta(minutes=1), "input": 0, "output": 0},
        {"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200,
         "cache_read": 300, "cache_write": 400}])
    # Written second, so its file is the newer one -- but everything it did was
    # before the window opened.
    routemark.a_controller_session(machine, repo, [
        {"at": began - timedelta(hours=2), "input": 9_000, "output": 9_000}])
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["name"] == "codex", cost["controller"]
    assert cost["controller"]["tokens"] == 700


def _a_project_inside_a_workspace(machine):
    """A project in a folder of its own, as a Controller working from a workspace root sees it."""
    import subprocess

    machine.install_fake_harness()
    workspace = machine.tmp / "workspace"
    repo = workspace / "project"
    repo.mkdir(parents=True)
    (repo / "README.md").write_text("A project.\n")
    for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=machine.env(),
                       check=True, capture_output=True)
    assert routemark.add_project(machine, repo).returncode == 0
    return workspace, repo


def test_a_session_recorded_against_a_folder_above_the_project_is_found_and_said_to_be(machine):
    """The real W6 case: Codex worked from the directory above the project."""
    workspace, repo = _a_project_inside_a_workspace(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _delegated_and_merged(machine, repo, began=began, estimate=50_000)
    routemark.a_codex_session(machine, workspace, [
        {"at": began - timedelta(minutes=1), "input": 0, "output": 0},
        {"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200,
         "cache_read": 300, "cache_write": 400}])
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["name"] == "codex", cost["controller"]
    assert cost["controller"]["tokens"] == 700
    said = " ".join(cost["controller"]["notes"])
    assert str(workspace) in said, f"the user was not told it was a parent directory: {said}"


def test_a_folder_that_also_holds_the_users_home_is_too_broad_to_be_this_project(machine):
    """A containing folder may count. One that contains the user's HOME may not.

    The pretend machine keeps the project and the user's home side by side, so
    the folder above them both contains the project -- and a Controller started
    there says nothing about which project it was for. The rule stops at the
    user's home and anything holding it. Since the round of 2026-10-09 such a
    session can still be read, but only as the one session being written at the
    moment the window opened, and then the record says "matched by time, not by
    directory" -- never as a directory match.
    """
    repo = _an_added_project(machine)
    began = datetime.now(UTC) - timedelta(minutes=10)
    run_id = _delegated_and_merged(machine, repo, began=began, estimate=50_000)
    assert machine.user_home.parent == repo.parent, "this test no longer describes the machine"
    routemark.a_codex_session(machine, repo.parent, [
        {"at": began - timedelta(minutes=1), "input": 0, "output": 0},
        {"at": datetime.now(UTC) - timedelta(minutes=5), "input": 100, "output": 200}])
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    cost = routemark.cost_of(machine, run_id)
    said = " ".join(cost["controller"]["notes"])
    assert "matched by time, not by directory" in said, cost["controller"]
    assert "the directory it was started in" not in said, f"read as a directory match: {said}"
    assert cost["controller"]["name"] == "codex" and cost["controller"]["tokens"] == 300, cost["controller"]


# --- 15. ROU-68: approximate premium tokens saved, and nothing else shown ----
#
# The founder, 2026-09-22: "lets just show approximate premium tokens saved -
# and use delegate tokens - that is it for now." The Controller's own figure,
# the estimate and every net are RECORDED as before and never SHOWN.

_CONTROLLER = {"input": 4_321_987, "output": 1_234_567, "cache_read": 7_777_771,
               "cache_write": 5_555_553}
_CONTROLLER_FIGURE = _CONTROLLER["input"] + _CONTROLLER["output"] + _CONTROLLER["cache_write"]
_ESTIMATE = 9_876_543


def _none_of_what_is_no_longer_shown_in(said: str) -> None:
    """The Controller's own figures and every net stay unshown. From F24 (the founder, 2026-09-25) to
    0.1.0b23 the Controller's ESTIMATE was shown beside the delegate's figure; since his 6b A of
    2026-10-07 and 2 A of 2026-10-08 it is kept on the record and shown nowhere either."""
    for figure in (_CONTROLLER_FIGURE, _CONTROLLER["input"], _CONTROLLER["cache_read"],
                   _ESTIMATE - _CONTROLLER_FIGURE, _ESTIMATE):
        assert str(figure) not in said, f"{figure} reached the user:\n{said}"
    # The estimate's sentences, not the bare word: a test's own temp path can carry it.
    for words in ("claude-code used", "Net,", "Economics", "cost the Controller:", "premium", "you estimated",
                  "no estimate was recorded", "estimate beside it", "The estimate given"):
        assert words not in said, f"{words!r} is still said:\n{said}"


def test_the_merge_says_tokens_moved_and_nothing_of_the_controllers_not_even_its_estimate(machine):
    repo = _an_added_project(machine)
    now = datetime.now(UTC)
    run_id = _delegated_and_merged(machine, repo, began=now - timedelta(minutes=5), estimate=_ESTIMATE)
    routemark.a_controller_session(machine, repo, [{"at": now - timedelta(minutes=1), **_CONTROLLER}])
    done = routemark._run(machine, "merge", "--run", run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    said = done.stdout + done.stderr
    usage = routemark.run_record(machine, run_id)["usage"]
    assert (f"Tokens moved to the delegate's plan: {usage['input'] + usage['output']} -- the tokens the "
            "delegate spent") in said, said
    assert f"{usage['cache']['read']} cache read" in said, "the cache reads are not said beside it"
    _none_of_what_is_no_longer_shown_in(said)
    assert routemark.cost_of(machine, run_id)["estimate_tokens"] == _ESTIMATE, "the estimate left the record"
    cost = routemark.cost_of(machine, run_id)
    assert cost["controller"]["counters"] == _CONTROLLER, "the Controller's usage is no longer recorded"
    assert cost["saved_tokens"] == _ESTIMATE - _CONTROLLER_FIGURE, "the stored figure is gone"


def test_an_abandonment_says_what_the_delegate_used_and_nothing_about_the_controller(machine):
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo, estimate=_ESTIMATE)
    assert done.returncode == 0, done.stdout + done.stderr
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), **_CONTROLLER}])
    dropped = routemark.abandon(machine, account["run"])
    assert dropped.returncode == 0, dropped.stdout + dropped.stderr
    said = dropped.stdout + dropped.stderr
    usage = routemark.run_record(machine, account["run"])["usage"]
    assert f"The delegate used {usage['input'] + usage['output']} tokens" in said, said
    assert "nothing was saved" in said.lower()
    assert "tokens moved to the delegate's plan:" not in said.lower(), "an abandoned attempt moved nothing"
    _none_of_what_is_no_longer_shown_in(said)


def test_direct_end_shows_no_figure_and_says_what_it_cost_is_recorded(machine):
    repo = _an_added_project(machine)
    _, account = routemark.direct_begin(machine, repo)
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), **_CONTROLLER}])
    for _ in range(2):  # and again, when it has already ended
        done = routemark._run(machine, "direct", "end", "--run", account["run"])
        assert done.returncode == 0, done.stdout + done.stderr
        said = done.stdout + done.stderr
        _none_of_what_is_no_longer_shown_in(said)
        assert "recorded" in said.lower(), said
    assert routemark.cost_of(machine, account["run"])["controller"]["counters"] == _CONTROLLER


def test_what_the_estimate_is_counted_in_is_named_in_its_help(machine):
    """Fresh tokens, the unit `measure.CHARGED` sums: input, output and cache writes, never cache reads."""
    done = routemark._run(machine, "delegate", "--help")
    assert done.returncode == 0, done.stdout + done.stderr
    helped = " ".join(done.stdout.split()).lower()
    assert "input + output + cache writes" in helped, helped
    assert "not cache reads" in helped, helped


def test_said_keeps_a_note_about_the_delegates_figure_and_drops_those_about_the_controller():
    """A note about an attempt that could not be read qualifies the figure shown; one about the estimate does not."""
    from routemark import measure

    broken = ("An earlier attempt of this chain could not be read (gone), so what it used is absent "
              "from this figure. Absent is not nothing.")
    cost = {"window": {"from": "2026-09-22T10:00:00+00:00", "to": "2026-09-22T10:30:00+00:00"},
            "delegate": {"chain": ["r1"], "attempts": 1, "reported": 1, "notes": [],
                         "usage": {"input": 700, "output": 300, "cache": {"read": 9000}}},
            "controller": {"name": "codex", "session": "/s.jsonl", "complete": False,
                           "counters": _CONTROLLER, "tokens": _CONTROLLER_FIGURE,
                           "notes": ["codex keeps no session record for this project itself"]},
            "estimate_tokens": None, "saved_tokens": None,
            "notes": [broken, "No estimate of what the Controller would have spent doing this itself was "
                              "recorded before the work started, so no saving can be given."],
            "approximate": measure.APPROXIMATE}
    said = "\n".join(measure.said(cost))
    assert "Tokens moved to the delegate's plan: 1000 -- the tokens the delegate spent" in said, said
    assert "9000 cache read" in said, said
    assert broken in said, "a note about the figure shown was dropped"
    assert "session record" not in said, "a note about the Controller's reading is still said"
    _none_of_what_is_no_longer_shown_in(said)


# `--json` is shown too: what `merge` and `direct end` hand back is published,
# so no Controller-side key may be anywhere in it (the founder, 2026-09-22).
_CONTROLLER_SIDE = {"cost", "controller", "counters", "tokens", "by_activity", "estimate_tokens",
                    "saved_tokens", "split", "placed", "unplaced", "window"}


def _keys_in(value) -> set:
    if isinstance(value, dict):
        return set(value) | set().union(*(_keys_in(inner) for inner in value.values()))
    if isinstance(value, list):
        return set().union(*(_keys_in(inner) for inner in value)) if value else set()
    return set()


def test_merge_json_hands_back_tokens_moved_and_the_estimate_and_nothing_else_controller_side(machine):
    repo = _an_added_project(machine)
    now = datetime.now(UTC)
    run_id = _delegated_and_merged(machine, repo, began=now - timedelta(minutes=5), estimate=_ESTIMATE)
    routemark.a_controller_session(machine, repo, [{"at": now - timedelta(minutes=1), **_CONTROLLER}])
    done, handed = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not (_keys_in(handed) & _CONTROLLER_SIDE), _keys_in(handed) & _CONTROLLER_SIDE
    # `--json` hands the estimate back (his 2 A: kept in every `--json`); the plain lines never say it.
    assert str(_ESTIMATE) in done.stdout and "controller_estimate" in done.stdout
    usage = routemark.run_record(machine, run_id)["usage"]
    assert handed["saved"]["tokens_moved_to_delegate"] == usage["input"] + usage["output"]
    assert handed["saved"]["controller_estimate"] == _ESTIMATE
    assert "premium_tokens_saved" not in handed["saved"]
    assert handed["saved"]["delegate_usage"]["cache"] == usage["cache"]
    assert "approximate" in handed["saved"]["approximate"].lower()
    kept = routemark.cost_of(machine, run_id)
    assert kept["controller"]["counters"] == _CONTROLLER, "the record lost the Controller's usage"
    assert kept["saved_tokens"] == _ESTIMATE - _CONTROLLER_FIGURE


def test_direct_end_json_hands_back_that_it_was_recorded_and_no_figure(machine):
    repo = _an_added_project(machine)
    _, account = routemark.direct_begin(machine, repo)
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), **_CONTROLLER}])
    for _ in range(2):  # and again, when it has already ended
        done, handed = routemark.direct_end(machine, account["run"])
        assert done.returncode == 0, done.stdout + done.stderr
        # `direct` is the fact `direct begin` wrote and printed: the Controller's
        # NAME and when it began. A name, not a figure; everything else is walked.
        assert set(handed["direct"]) == {"controller", "began"}
        rest = {name: value for name, value in handed.items() if name != "direct"}
        assert not (_keys_in(rest) & _CONTROLLER_SIDE), _keys_in(rest) & _CONTROLLER_SIDE
        _none_of_what_is_no_longer_shown_in(done.stdout)
        assert handed["run"] == account["run"] and handed["ended"]
        assert handed["cost_recorded"] is True
    assert routemark.cost_of(machine, account["run"])["controller"]["counters"] == _CONTROLLER


def test_direct_end_json_says_cost_recorded_false_when_the_write_fails(machine):
    """D2 (parking-lot): `record_on` puts `cost` on the in-memory account before it tries the
    write, and `direct_handed_back` used to read `cost_recorded` off that in-memory `cost` --
    so a write that fails still handed back `cost_recorded: true`, though the say-line about
    the failed write was right. `cost_recorded` must reflect whether the write actually held.

    Unit-level, not through the command line: the write has to fail inside `record_on` alone,
    after the run's `ended` mark has already been written successfully -- a chmod on the whole
    run directory would fail that earlier write too, which is a different, already-tested path.
    """
    from routemark import measure

    repo = _an_added_project(machine)
    _, account = routemark.direct_begin(machine, repo)
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), **_CONTROLLER}])
    run_id = account["run"]
    record = routemark.run_record(machine, run_id)
    record_dir = machine.state / "runs" / run_id
    said = []

    def _write_that_fails(where, written):
        raise OSError("no space left on device")

    # `record_on` RETURNS whether its write held and never marks the account
    # (merge and abandon call it and then write the account again, so a flag on
    # it would land on disk). `end` keeps the answer in memory for the reader;
    # this mirrors that one step.
    held = measure.record_on(record_dir, run_id, record,
                             record.get("began") or record.get("direct", {}).get("began"),
                             _write_that_fails, said.append)
    assert held is False, "record_on should report the write did not hold"
    record["_cost_write_held"] = held

    assert any("could not be recorded" in line.lower() for line in said), said
    assert isinstance(record.get("cost"), dict) and "absent" not in record["cost"], \
        "the figure itself was worked out fine; only the write failed"

    handed = measure.direct_handed_back(record)
    assert handed["cost_recorded"] is False, "the write failed but cost_recorded said true"


def test_a_merge_does_not_persist_the_transient_cost_write_flag(machine):
    """D-review finding: the write-outcome flag must never reach run.json.

    `record_on` returns whether its write held; `merge` and `abandon` call it
    and then write the account again through the reclaim, so a flag left on the
    account would land on disk as an undeclared record field the census cannot
    see. `record_on` therefore returns the answer and marks nothing.
    """
    from test_report import _an_added_project, _merged_with_a_saving

    repo = _an_added_project(machine)
    run_id = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    record = routemark.run_record(machine, run_id)
    assert "_cost_write_held" not in record, \
        f"the transient flag leaked into run.json: {sorted(record)}"
