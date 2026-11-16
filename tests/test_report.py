"""`routemark report`: what is already recorded on runs, said as facts.

MEAS-4, MEAS-6, MEAS-7, DECIDE-3's recording, Q-8, Q-17. Driven through the
command line on a pretend machine, against a fake harness and SYNTHETIC
Controller sessions, exactly as `tests/test_measure.py` is. No real harness, no
provider, and nothing here reads the real `~/.claude` or `~/.routemark`.

**Read-only, throughout.** Every test that is not itself about a snapshot
still leaves one worth taking: `test_the_report_changes_nothing` is the one
locked promise the others all rely on being true.
"""

from __future__ import annotations

import json
import re
import signal
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

UTC = timezone.utc
WITHIN = 30


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _an_added_project(machine, name="project"):
    machine.install_fake_harness()
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _delegated_and_merged(machine, repo, **marks):
    done, account = routemark.delegate(machine, repo, **marks)
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = account["run"]
    judged, judgement = routemark.judge(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    return run_id


def _merged_with_a_saving(machine, repo, controller_tokens, estimate, **marks):
    now = datetime.now(UTC)
    marks.setdefault("began", now - timedelta(minutes=5))
    marks["estimate"] = estimate
    run_id = _delegated_and_merged(machine, repo, **marks)
    routemark.a_controller_session(machine, repo, [{"at": now - timedelta(minutes=1), "input": controller_tokens}])
    done, record = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    return run_id


# --- an empty home -------------------------------------------------------


def test_an_empty_home_reports_nothing_recorded(machine):
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert told["delegated"]["chains_total"] == 0
    assert told["delegated"]["attempts_total"] == 0
    assert told["direct"]["total"] == 0
    assert told["failures"]["counted"] == 0 and told["sent_back"]["counted"] == 0
    assert told["routemark_or_contract"]["share"] is None  # no attempt at all: a share of nothing
    assert told["projects"] == []
    said = routemark.report_said(machine)
    assert said.returncode == 0
    assert "none" in (said.stdout + said.stderr).lower()


# --- a merged task and what it saved (ROU-68) -----------------------------


def test_a_merged_task_with_a_saving(machine):
    repo = _an_added_project(machine)
    run_id = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    delegated = told["delegated"]
    assert delegated["chains_total"] == 1
    assert delegated["merged"] == 1
    assert delegated["abandoned"] == 0
    assert delegated["in_flight"] == 0
    assert delegated["attempts_total"] == 1
    usage = routemark.run_record(machine, run_id)["usage"]
    totals = delegated["merged_totals"]
    assert totals["tasks"] == 1
    assert totals["tokens_moved_to_delegate"] == usage["input"] + usage["output"]
    assert totals["tokens_moved_to_delegate_tasks"] == 1
    assert totals["saving_left_out"] == 0
    listed = delegated["tasks"]
    assert len(listed) == 1
    assert listed[0]["run"] == run_id
    assert listed[0]["outcome"] == "merged"
    assert listed[0]["tokens_moved_to_delegate"] == usage["input"] + usage["output"]


def test_the_reports_delegate_total_is_input_and_output_with_the_cache_beside_it(machine):
    """The founder's basis, 2026-09-21, on the delegate's side, in the totals too."""
    repo = _an_added_project(machine)
    run_id = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    usage = routemark.run_record(machine, run_id)["usage"]
    said = routemark.report_said(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    text = said.stdout + said.stderr
    # MEAS-7 as reworded on 2026-10-01: the delegate's figure is said as the delegate's.
    assert (f"The delegate spent {usage['input'] + usage['output']} tokens on those tasks, input and "
            "output, over 1 of 1 task(s); beside that, not in it, ") in text, text
    assert "the Controller's estimate" not in text and "estimate of doing them itself" not in text, text
    assert f"{usage['cache']['read']} cache read" in text, text


# --- F24, decision 1 option A (the founder, 2026-09-25); the estimate out of the plain lines on his
# --- 6b A of 2026-10-07 and 2 A of 2026-10-08, kept in every `--json` --------------------------


def test_the_total_sums_the_estimate_over_the_tasks_that_have_one_in_json_and_says_none_of_it(machine):
    repo = _an_added_project(machine)
    with_one = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    without = _delegated_and_merged(machine, repo)  # no --estimate at all
    assert routemark.merge(machine, without)[0].returncode == 0
    _, told = routemark.report(machine)
    totals = told["delegated"]["merged_totals"]
    fresh = sum(routemark.run_record(machine, run)["usage"]["input"]
                + routemark.run_record(machine, run)["usage"]["output"] for run in (with_one, without))
    assert totals["tokens_moved_to_delegate"] == fresh
    assert totals["tokens_moved_to_delegate_tasks"] == 2
    assert totals["controller_estimate"] == 1000
    assert totals["controller_estimate_tasks"] == 1
    rows = {row["run"]: row for row in told["delegated"]["tasks"]}
    assert rows[with_one]["controller_estimate"] == 1000
    assert rows[without]["controller_estimate"] is None
    assert told["projects"][0]["controller_estimate"] == 1000
    text = routemark.report_said(machine).stdout
    assert f"The delegate spent {fresh} tokens on those tasks, input and output, over 2 of 2 task(s)" in text, text
    _no_estimate_said_in(text)
    assert "premium" not in text.lower(), text


def _no_estimate_said_in(text: str) -> None:
    """The plain report says nothing of the Controller's estimate (the founder, 2026-10-07, 6b A). Looked
    for as the sentences that were taken out, not the bare word: a test's own temp path can carry it."""
    for words in ("the Controller's estimate", "estimate of the Controller", "estimate of doing", "you estimated",
                  "no estimate was recorded", "estimated doing it yourself"):
        assert words not in text, f"{words!r} is still said:\n{text}"


def test_a_total_with_no_estimate_at_all_reads_the_same_in_the_plain_lines(machine):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)
    assert routemark.merge(machine, run_id)[0].returncode == 0
    _, told = routemark.report(machine)
    assert told["delegated"]["merged_totals"]["controller_estimate"] is None
    assert told["delegated"]["merged_totals"]["controller_estimate_tasks"] == 0
    text = routemark.report_said(machine).stdout
    usage = routemark.run_record(machine, run_id)["usage"]
    assert (f"The delegate spent {usage['input'] + usage['output']} tokens on those tasks, input and "
            "output, over 1 of 1 task(s)") in text, text
    _no_estimate_said_in(text)


def test_cache_reads_beside_the_saving_are_summed_over_the_same_tasks_as_the_saving(machine):
    """D1 (parking-lot): a task with cache reads and no input/output at all must not swell the
    figure printed beside the saving -- that figure is summed over exactly the tasks that
    contribute to the saving, the same tasks `tokens_moved_to_delegate` is summed over."""
    repo = _an_added_project(machine)
    run_a = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    run_b = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)

    def _make_a(written):
        written["cost"]["delegate"]["usage"] = {"input": 10, "output": 0, "cache": {"read": 100, "write": 0}}

    def _make_b(written):
        # cache reads and nothing else at all -- no input, no output.
        written["cost"]["delegate"]["usage"] = {"cache": {"read": 900, "write": 0}}

    routemark._rewrite(machine, run_a, _make_a)
    routemark._rewrite(machine, run_b, _make_b)

    _, told = routemark.report(machine)
    totals = told["delegated"]["merged_totals"]
    assert totals["tokens_moved_to_delegate"] == 10, "only task A contributes to the saving"
    assert totals["delegate_usage"]["cache"]["read"] == 100, \
        "the cache reads beside the saving covered task B, which contributed nothing to it"

    said = routemark.report_said(machine)
    text = said.stdout + said.stderr
    assert "The delegate spent 10 tokens on those tasks, input and output, over 1 of 2 task(s)" in text, text
    assert "100 cache read" in text, text
    assert "1000 cache read" not in text, text


# --- honest denominators: what is left out of the figure, and why ----------
#
# Since ROU-68 the one figure is the delegate's own, so neither an estimate nor
# a reading of the Controller's session decides whether a task has one.


def test_a_task_with_no_estimate_still_has_its_tokens_moved_to_delegate(machine):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)  # no --estimate at all
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 400}])
    merged, _ = routemark.merge(machine, run_id)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    done, told = routemark.report(machine)
    assert done.returncode == 0
    totals = told["delegated"]["merged_totals"]
    assert totals["tasks"] == 1
    assert totals["tokens_moved_to_delegate_tasks"] == 1
    assert totals["saving_left_out"] == 0


@pytest.mark.parametrize("controller", ["absent", "will not parse"])
def test_a_controller_reading_that_cannot_be_had_leaves_the_figure_standing(machine, controller):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo, estimate=1000)
    if controller == "will not parse":
        routemark.a_controller_session_that_will_not_parse(machine, repo)
    # otherwise no Controller session is written at all: the reading is absent, not zero
    done, record = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    said, told = routemark.report(machine)
    assert said.returncode == 0
    totals = told["delegated"]["merged_totals"]
    assert totals["tokens_moved_to_delegate_tasks"] == 1 and totals["saving_left_out"] == 0


def test_a_delegate_that_reported_nothing_is_left_out_of_the_figure_and_counted(machine):
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)
    # The harness reported no usage, as a harness that did not would.
    account = routemark.run_record(machine, run_id)
    account["usage"] = None
    (machine.state / "runs" / run_id / "run.json").write_text(json.dumps(account))
    assert routemark.merge(machine, run_id)[0].returncode == 0
    _, told = routemark.report(machine)
    totals = told["delegated"]["merged_totals"]
    assert totals["tokens_moved_to_delegate"] is None, "an absent figure was read as a zero"
    assert totals["saving_left_out_reasons"] == {"delegate_reported_nothing": 1}
    assert told["delegated"]["tasks"][0]["tokens_moved_to_delegate"] is None
    text = "\n".join(routemark.report_said(machine).stdout.splitlines())
    assert "1 the delegate reported no input or output tokens" in text, text


# --- a chain of attempts counts as one task -------------------------------


def test_a_two_attempt_chain_counts_as_one_task_with_two_attempts(machine):
    repo = _an_added_project(machine)
    first = _delegated_and_merged(machine, repo, estimate=1000)
    tree = routemark.run_record(machine, first)["judgement"]["tree"]
    routemark.verdict(machine, first, "fail", tree=tree, blocking=("try again",))
    done, second = routemark.delegate(machine, repo, after=first)
    assert done.returncode == 0, done.stdout + done.stderr
    _, judgement = routemark.judge(machine, second["run"])
    routemark.verdict(machine, second["run"], "pass", tree=judgement["tree"])
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 250}])
    merged, _ = routemark.merge(machine, second["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr

    said, told = routemark.report(machine)
    assert said.returncode == 0
    delegated = told["delegated"]
    assert delegated["chains_total"] == 1
    assert delegated["merged"] == 1
    assert delegated["attempts_total"] == 2
    assert delegated["merged_totals"]["tasks"] == 1
    row = delegated["tasks"][0]
    assert row["run"] == second["run"]
    assert row["attempts"] == 2


# --- an abandoned task cost something, and it is not a saving ------------


def test_an_abandoned_tasks_cost_is_shown_and_never_a_saving(machine):
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo, estimate=1000)
    assert done.returncode == 0, done.stdout + done.stderr
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 250}])
    dropped = routemark.abandon(machine, account["run"])
    assert dropped.returncode == 0, dropped.stdout + dropped.stderr

    said, told = routemark.report(machine)
    assert said.returncode == 0
    delegated = told["delegated"]
    assert delegated["abandoned"] == 1
    assert delegated["merged"] == 0
    abandoned_totals = delegated["abandoned_totals"]
    assert abandoned_totals["tasks"] == 1
    assert abandoned_totals["delegate_usage_tasks"] == 1
    assert "tokens_moved_to_delegate" not in abandoned_totals  # abandoned tasks never carry a saving figure
    row = delegated["tasks"][0]
    assert row["run"] == account["run"]
    assert row["outcome"] == "abandoned"
    assert row["tokens_moved_to_delegate"] is None
    assert "nothing was saved" in (row["note"] or "").lower()


# --- a task still in flight has no cost to report -------------------------


def test_a_task_in_flight_is_counted_and_has_no_cost(machine):
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo, estimate=1000)
    assert done.returncode == 0, done.stdout + done.stderr
    said, told = routemark.report(machine)
    assert said.returncode == 0
    delegated = told["delegated"]
    assert delegated["in_flight"] == 1
    assert delegated["merged"] == 0 and delegated["abandoned"] == 0
    row = delegated["tasks"][0]
    assert row["run"] == account["run"]
    assert row["outcome"] == "in-flight"
    assert row["delegate_usage"] is None
    assert row["tokens_moved_to_delegate"] is None


# --- work the Controller did itself is kept apart -------------------------


def test_direct_work_is_kept_apart_from_delegation(machine):
    repo = _an_added_project(machine)
    _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)  # a delegation, for contrast

    _, a = routemark.direct_begin(machine, repo, kind="a design decision")
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 111}])
    routemark.direct_end(machine, a["run"])

    _, b = routemark.direct_begin(machine, repo, kind="a design decision")
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 222}])
    routemark.direct_end(machine, b["run"])

    # A separate project, so its Controller session is its own file: this one
    # genuinely has no reading, rather than inheriting the last file written
    # for `repo` above (a real session log would do the same -- the window is
    # the Controller's whole session, which is exactly why the figure is
    # called approximate).
    other = _an_added_project(machine, "project-no-kind")
    _, c = routemark.direct_begin(machine, other)  # no --kind at all, and no session recorded
    routemark.direct_end(machine, c["run"])

    said, told = routemark.report(machine)
    assert said.returncode == 0
    direct = told["direct"]
    assert direct["total"] == 3
    assert direct["ended"] == 3
    # never added into the delegated section, nor the other way round
    assert told["delegated"]["merged"] == 1
    assert told["delegated"]["attempts_total"] == 1


# --- failures and whose they were (MEAS-4, FIX-6) -------------------------


def test_failures_are_attributed_to_each_of_the_four_and_unattributed(machine):
    """FIX-6 as reworded on 2026-09-24: the Controller attributes; Routemark attributes nothing.

    The charter's share ("Routemark's or the contract's", under 10%) is worked out over ALL delegated
    attempts (MEAS-4 as the founder reworded it on 2026-10-15, his 3 A), and how many nobody has
    attributed is said beside it.
    """
    repo = _an_added_project(machine)

    (machine.bin / "fake.conf").write_text("fail=not-logged-in\n")  # the Controller reads it as the environment's
    env_done, env_account = routemark.delegate(machine, repo)
    assert "attribution" not in env_account, "Routemark attributed a failure by itself"
    routemark.attribute(machine, env_account["run"], "environment", "opencode was not logged in")

    (machine.bin / "fake.conf").write_text("fail=garbage\n")  # nobody has said whose: unattributed
    _, unattributed = routemark.delegate(machine, repo)
    assert "attribution" not in unattributed

    _, to_routemark = routemark.delegate(machine, repo)
    routemark.attribute(machine, to_routemark["run"], "routemark", "it retried past the limit")

    _, to_contract = routemark.delegate(machine, repo)
    routemark.attribute(machine, to_contract["run"], "contract", "the acceptance could not be met")

    _, to_delegate = routemark.delegate(machine, repo)
    routemark.attribute(machine, to_delegate["run"], "delegate", "it ignored the visible acceptance")

    said, told = routemark.report(machine)
    assert said.returncode == 0
    failures = told["failures"]
    assert failures["counted"] == 5
    by = failures["by_attribution"]
    assert by == {"delegate": 1, "routemark": 1, "contract": 1, "environment": 1, "unattributed": 1}
    share = told["routemark_or_contract"]
    assert (share["counted"], share["attempts"], share["not_yet_attributed"]) == (2, 5, 1), share
    assert share["share"] == pytest.approx(2 / 5), "the share is not over all delegated attempts"
    plain = routemark.report_said(machine)
    text = plain.stdout + plain.stderr
    assert ("Routemark's or the contract's, of all 5 delegated attempt(s): 2, or 40.0%. Target (charter): under "
            "10%. 1 not yet attributed.") in text, text


def test_an_attribution_routemark_wrote_by_itself_before_is_read_as_unattributed(machine):
    """Records written before 2026-09-24 carry an `attribution` Routemark set with no `attributed`
    (who said so, and why). FIX-6: "Routemark attributes nothing by itself" -- so it is not counted
    as anybody's, and no old `diagnosis` category is read as a fact either."""
    repo = _an_added_project(machine)
    (machine.bin / "fake.conf").write_text("fail=not-logged-in\n")
    _, account = routemark.delegate(machine, repo)
    where = machine.state / "runs" / account["run"] / "run.json"
    old = json.loads(where.read_text())
    old.update(attribution="environment",
               diagnosis={"category": "not-logged-in", "next_action": "log in", "evidence": ""})
    where.write_text(json.dumps(old))
    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["failures"]["by_attribution"]["unattributed"] == 1
    assert told["failures"]["by_attribution"]["environment"] == 0
    assert (told["routemark_or_contract"]["counted"], told["routemark_or_contract"]["not_yet_attributed"]) == (0, 1)
    progressed = routemark.progress(machine, account["run"])[0]
    assert progressed.returncode == 0 and "not-logged-in" not in progressed.stdout


def _until(condition, what, within=WITHIN):
    ended = time.monotonic() + within
    while time.monotonic() < ended:
        answer = condition()
        if answer:
            return answer
        time.sleep(0.02)
    raise AssertionError(f"waited {within}s and {what} never happened")


def test_an_interrupted_attempt_is_not_counted_as_a_failure(machine):
    repo = _an_added_project(machine)
    hold = machine.tmp / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    fake_harness.takes_its_time(machine, while_this_is_there=hold, says="part of the way")
    going = routemark.delegating(machine, repo)
    run_id = going.run_id(within=WITHIN)

    def _said_something():
        _, facts = routemark.progress(machine, run_id)
        return facts is not None and facts.get("since_last_said") is not None

    _until(_said_something, "the harness never said anything")
    going.stop(signal.SIGINT)
    going.ended(within=WITHIN)
    hold.unlink(missing_ok=True)
    account = routemark.run_record(machine, run_id)
    assert "interrupted" in account, "the attempt was not interrupted; this test proves nothing"
    said, told = routemark.report(machine)
    assert said.returncode == 0
    assert told["failures"]["counted"] == 0


def test_zero_failures_says_none_and_the_share_is_of_every_attempt_there_is(machine):
    """Before MEAS-4 was reworded (2026-10-15) the share was over attributed failures, so with none it was not
    worked out at all. It is over all delegated attempts now: one attempt and nothing put down to Routemark
    or the contract is 0 of 1, and that is said as it is."""
    repo = _an_added_project(machine)
    _delegated_and_merged(machine, repo)
    said, told = routemark.report(machine)
    assert told["failures"]["counted"] == 0
    assert told["routemark_or_contract"]["share"] == 0.0 and told["routemark_or_contract"]["attempts"] == 1
    lines = routemark.report_said(machine)
    text = lines.stdout + lines.stderr
    assert "  Failures: none." in text and "  Sent back by review: none." in text, text
    assert ("  Routemark's or the contract's, of all 1 delegated attempt(s): 0, or 0.0%. Target (charter): "
            "under 10%.\n") in text, text


# --- --project filtering with two projects --------------------------------


def test_project_filtering_with_two_projects(machine):
    repo_a = _an_added_project(machine, "project-a")
    repo_b = _an_added_project(machine, "project-b")
    one = _merged_with_a_saving(machine, repo_a, controller_tokens=100, estimate=500)
    _merged_with_a_saving(machine, repo_b, controller_tokens=100, estimate=900)
    _merged_with_a_saving(machine, repo_b, controller_tokens=100, estimate=900)
    usage = routemark.run_record(machine, one)["usage"]
    each = usage["input"] + usage["output"]  # the fake harness reports the same on every run

    said_a, told_a = routemark.report(machine, project=repo_a)
    assert said_a.returncode == 0
    assert told_a["project"] == str(repo_a.resolve())
    assert told_a["delegated"]["merged"] == 1
    assert told_a["delegated"]["merged_totals"]["tokens_moved_to_delegate"] == each
    assert told_a["projects"] is None  # a per-project report has no project list of its own

    said_all, told_all = routemark.report(machine)
    assert said_all.returncode == 0
    assert told_all["delegated"]["merged"] == 3
    projects = {row["project"]: row for row in told_all["projects"]}
    assert projects[str(repo_a.resolve())]["tokens_moved_to_delegate"] == each
    assert projects[str(repo_b.resolve())]["tokens_moved_to_delegate"] == 2 * each
    assert projects[str(repo_b.resolve())]["tokens_moved_to_delegate_tasks"] == 2


def test_a_project_with_no_runs_is_an_empty_report_not_a_problem(machine):
    repo = machine.new_repo("untouched")
    repo.mkdir(exist_ok=True)
    said, told = routemark.report(machine, project=repo)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["delegated"]["chains_total"] == 0


# --- robust to what is really in runs/ -------------------------------------


def test_a_record_from_before_measuring_existed_is_no_cost_recorded_never_zero(machine):
    repo = _an_added_project(machine)
    run_id = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    routemark.strip_measurement(machine, run_id)
    assert "cost" not in routemark.run_record(machine, run_id)

    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["delegated"]["merged"] == 1  # it still merged; that fact is untouched
    assert told["delegated"]["merged_totals"]["tokens_moved_to_delegate"] is None
    assert told["delegated"]["merged_totals"]["saving_left_out_reasons"] == {"no_cost_recorded": 1}
    assert told["left_out"]["no_cost_recorded"] == 1


def test_an_unreadable_run_json_is_skipped_and_counted(machine):
    repo = _an_added_project(machine)
    good = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    done, broken_account = routemark.delegate(machine, repo)
    routemark.corrupt_record(machine, broken_account["run"])

    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["left_out"]["unreadable_records"] == 1
    assert told["delegated"]["merged"] == 1  # the good one is unaffected
    assert told["delegated"]["chains_total"] == 1  # the unreadable one is not counted as in flight either


def test_a_directory_not_named_like_a_run_id_is_ignored_outright(machine):
    repo = _an_added_project(machine)
    routemark.delegate(machine, repo)  # opens the state home for real, marker and all (INST-2)
    stray = machine.state / "runs" / "not-a-run-id"
    stray.mkdir(parents=True)
    (stray / "run.json").write_text("{}")
    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["left_out"]["unreadable_records"] == 0


def test_a_credential_shaped_kind_is_not_echoed(machine):
    repo = _an_added_project(machine)
    secret = "sk-ant-api03-" + "A" * 80
    _, account = routemark.direct_begin(machine, repo, kind=secret)
    routemark.direct_end(machine, account["run"])

    said, told = routemark.report(machine)
    assert said.returncode == 0
    assert secret not in str(told)
    plain = routemark.report_said(machine)
    assert secret not in (plain.stdout + plain.stderr)


# --- SAFE-4: nothing the report says or returns carries a credential's value --

SYNTHETIC_KEY = "sk-ant-api03-" + "B" * 80


def test_a_credential_shaped_provider_is_nowhere_in_the_report(machine):
    """A key pasted where a provider's name belongs. `--json` and the plain lines alike."""
    repo = _an_added_project(machine)
    # The harness has to have the model, or the run fails before there is
    # anything for the report to say: the fake will not run one it never
    # listed, and a name shaped like a key is still a name to it.
    fake_harness.takes_its_time(machine, seconds="0", models=[f"{SYNTHETIC_KEY}/fake-model"])
    done, account = routemark.delegate(machine, repo, provider=SYNTHETIC_KEY)
    assert done.returncode == 0, done.stdout + done.stderr
    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert SYNTHETIC_KEY not in str(told), "the report handed a credential back in --json"
    plain = routemark.report_said(machine)
    assert SYNTHETIC_KEY not in (plain.stdout + plain.stderr), "the report printed a credential"


@pytest.mark.parametrize("how", ["the record directory", "its run.json"])
def test_a_link_where_a_record_belongs_is_never_followed(machine, how):
    """A delegate on an open project can reach the home. A link out of it is not a record.

    What it points at is a file nobody put there, holding whatever its author
    wanted printed. It is skipped and counted with the unreadable ones.
    """
    repo = _an_added_project(machine)
    routemark.delegate(machine, repo)  # so the home exists and is marked as ours (INST-2)
    planted = {"run": "20200102T030405-abcdef", "project": str(repo.resolve()),
               "harness": SYNTHETIC_KEY, "provider": "p", "model": "m",
               "started": "2020-01-02T03:04:05+00:00", "ended": "2020-01-02T03:04:06+00:00"}
    if how == "the record directory":
        routemark.a_record_that_is_a_link_to_one_outside_the_home(machine, planted)
    else:
        routemark.a_record_whose_run_json_is_a_link_outside_the_home(machine, planted)

    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["left_out"]["unreadable_records"] == 1, "the link was read as a record"
    assert SYNTHETIC_KEY not in str(told)
    plain = routemark.report_said(machine)
    assert SYNTHETIC_KEY not in (plain.stdout + plain.stderr)


# --- --json carries the same facts, and the report changes nothing --------


# --- a hole in a chain does not split one task into two (R2) -----------------


def _a_three_attempt_chain(machine, repo):
    """A -> B -> C, all three delegated, C the tip. Returns the three run ids."""
    first = _delegated_and_merged(machine, repo, estimate=1000)
    tree = routemark.run_record(machine, first)["judgement"]["tree"]
    routemark.verdict(machine, first, "fail", tree=tree, blocking=("again",))
    done, second = routemark.delegate(machine, repo, after=first)
    assert done.returncode == 0, done.stdout + done.stderr
    _, judgement = routemark.judge(machine, second["run"])
    routemark.verdict(machine, second["run"], "fail", tree=judgement["tree"], blocking=("again",))
    done, third = routemark.delegate(machine, repo, after=second["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    return first, second["run"], third["run"]


def test_a_finished_chain_with_an_unreadable_middle_is_still_one_task(machine):
    """The run that carries `cost` lists the whole chain; that is what keeps the task whole."""
    repo = _an_added_project(machine)
    first, middle, last = _a_three_attempt_chain(machine, repo)
    _, judgement = routemark.judge(machine, last)
    routemark.verdict(machine, last, "pass", tree=judgement["tree"])
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 250}])
    merged, _ = routemark.merge(machine, last)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert routemark.cost_of(machine, last)["delegate"]["attempts"] == 3
    routemark.corrupt_record(machine, middle)

    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    delegated = told["delegated"]
    assert delegated["chains_total"] == 1, "one task was reported as more than one"
    assert delegated["merged"] == 1
    assert delegated["attempts_total"] == 3, "an attempt that cost something was not counted"
    assert told["left_out"]["unreadable_records"] == 1


def test_an_unfinished_chain_with_a_hole_says_the_counts_may_be_incomplete(machine):
    """Nothing carries the chain yet, so there is nothing to repair it from: say so."""
    repo = _an_added_project(machine)
    first, middle, last = _a_three_attempt_chain(machine, repo)
    routemark.corrupt_record(machine, middle)
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert told["left_out"]["unreadable_records"] == 1
    plain = routemark.report_said(machine)
    assert "may be incomplete" in (plain.stdout + plain.stderr).lower()


# --- MEAS-4 counts an attempt the review failed (R3), as sent back (his 1 A) --------------


def test_an_attempt_whose_review_failed_is_counted_as_sent_back_and_is_in_the_share(machine):
    """Counted since R3; since the founder's 1 A of 2026-10-08 it is SENT BACK, not a failure, and still
    attributed and still in the share when it is put down to the contract (MEAS-4, FIX-6)."""
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)  # it ran and was judged; the review says fail
    tree = routemark.run_record(machine, run_id)["judgement"]["tree"]
    routemark.verdict(machine, run_id, "fail", tree=tree, blocking=("it does not do the task",))
    blamed = routemark.attribute(machine, run_id, "contract", "the acceptance could not be met")
    assert blamed.returncode == 0, blamed.stdout + blamed.stderr

    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["failures"]["counted"] == 0, "an attempt its review sent back was counted as a failure"
    assert told["sent_back"]["counted"] == 1
    assert told["sent_back"]["by_attribution"]["contract"] == 1
    assert told["routemark_or_contract"]["share"] == 1.0


def test_the_attempts_lines_count_rather_than_recite_the_definitions(machine):
    """The counts ARE the definitions, in short. The long forms stay in `--json`."""
    repo = _an_added_project(machine)
    run_id = _delegated_and_merged(machine, repo)
    tree = routemark.run_record(machine, run_id)["judgement"]["tree"]
    routemark.verdict(machine, run_id, "fail", tree=tree, blocking=("no",))
    plain = routemark.report_said(machine)
    text = plain.stdout + plain.stderr
    assert "Sent back by review: 1 attempt(s)" in text, text
    assert "no reported usage" not in text, "the plain line recites the whole definition"
    _, told = routemark.report(machine)
    assert "no reported usage" in told["failures"]["definition"]
    assert "said fail" in told["sent_back"]["definition"] and "said fail" not in text


def test_the_two_kinds_of_failed_attempt_are_told_apart(machine):
    repo = _an_added_project(machine)
    (machine.bin / "fake.conf").write_text("fail=not-logged-in\n")
    _, did_not_run = routemark.delegate(machine, repo)
    assert did_not_run["exit_code"] == 1 and "diagnosis" not in did_not_run

    machine.install_fake_harness()
    run_id = _delegated_and_merged(machine, repo)
    tree = routemark.run_record(machine, run_id)["judgement"]["tree"]
    routemark.verdict(machine, run_id, "fail", tree=tree, blocking=("no",))

    said, told = routemark.report(machine)
    failures = told["failures"]
    assert failures["counted"] == 1
    assert failures["failed_to_run"] == 1
    assert told["sent_back"]["counted"] == 1


def test_a_failed_attempt_that_did_work_is_not_counted_as_did_not_run(machine):
    """MacBook pilot, 2026-09-20 (W1's fix, echoed here). An attempt can fail -- the
    harness died by signal after a real session and finished steps -- and still have
    done work. `report` reads that off the record with `diagnose.did_work`: it broke after
    work until its own review said fail, and is sent back after that (the founder's 1 A)."""
    repo = _an_added_project(machine)
    (machine.bin / "fake.conf").write_text("dies=after-work\n")
    done, account = routemark.delegate(machine, repo)
    run_id = account["run"]
    assert account["exit_code"] == -15, "the attempt did not fail; this test proves nothing"
    assert account["usage"]["steps"] >= 1 and account["session"], (
        "the attempt did no work; this test proves nothing")

    judged, judgement = routemark.judge(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    _, told = routemark.report(machine)
    assert (told["failures"]["failed_to_run"], told["failures"]["failed_after_work"]) == (0, 1), (
        "a run that did work is not one that did not run")
    said, _ = routemark.verdict(machine, run_id, "fail", tree=judgement["tree"],
                                blocking=("it does not do the task",))
    assert said.returncode == 0, said.stdout + said.stderr

    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    failures = told["failures"]
    assert failures["counted"] == 0
    assert failures["failed_to_run"] == 0, "a run that did work is not one that did not run"
    assert told["sent_back"]["counted"] == 1


def test_an_interrupted_attempt_whose_review_failed_is_still_not_a_failure(machine):
    """A person's stop is not a failure, whatever a later review says about what it left."""
    repo = _an_added_project(machine)
    done, account = routemark.delegate(machine, repo)
    routemark.mark_interrupted_and_failed(machine, account["run"])
    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["failures"]["counted"] == 0


# --- every task is listed, newest first, with no display cap (R7) ------------


def test_every_task_is_listed_newest_first_with_no_cap(machine):
    repo = _an_added_project(machine)
    ids = [_merged_with_a_saving(machine, repo, controller_tokens=100, estimate=500)
           for _ in range(12)]
    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    listed = told["delegated"]["tasks"]
    assert len(listed) == 12, "the per-task list was capped"
    assert {row["run"] for row in listed} == set(ids), "a task went missing from the list"
    # Newest first, by when the task finished. Two that finished in the same
    # second are ordered by their ids, which is stable but is not the order
    # they were created in: a run id says when its ATTEMPT started.
    when = [row["when"] for row in listed]
    assert when == sorted(when, reverse=True), "the list is not newest first"
    text = said.stdout + said.stderr
    for run_id in ids:
        assert run_id in text, f"{run_id} is not in the plain report"
    assert "showing" not in text.lower()
    assert "more." not in text


def test_a_per_project_report_leaves_the_project_off_each_line(machine):
    repo = _an_added_project(machine, "a-named-project")
    _merged_with_a_saving(machine, repo, controller_tokens=100, estimate=500)
    here = routemark.report_said(machine, project=repo)
    assert here.returncode == 0, here.stdout + here.stderr
    lines = [line for line in here.stdout.splitlines() if "merged" in line and "  " in line]
    assert lines, here.stdout
    assert str(repo.resolve()) not in "\n".join(lines)

    everywhere = routemark.report_said(machine)
    text = everywhere.stdout
    assert "a-named-project" in text, "the machine-wide list does not say which project"
    assert text.count(str(repo.resolve())) == 1, "the full path belongs in the Projects section, once"


# --- two Problems deleted (R8) -----------------------------------------------


def test_a_project_directory_that_is_gone_still_reports_its_history(machine):
    """Q-8: history stays reportable after a project is deleted from the machine."""
    repo = _an_added_project(machine)
    _merged_with_a_saving(machine, repo, controller_tokens=100, estimate=500)
    import shutil
    shutil.rmtree(repo)
    said, told = routemark.report(machine, project=repo)
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["delegated"]["merged"] == 1


def test_a_project_that_never_ran_is_an_empty_report_not_a_problem(machine):
    said, told = routemark.report(machine, project=machine.tmp / "never-existed")
    assert said.returncode == 0, said.stdout + said.stderr
    assert told["delegated"]["chains_total"] == 0


# --- the direct section is not a league by kind (R6) --------------------------


def test_direct_work_is_counted_but_never_grouped_by_kind(machine):
    """DECIDE-3: the kind is RECORDED in 1a and USED from phase 2. A league by kind uses it."""
    repo = _an_added_project(machine)
    _, a = routemark.direct_begin(machine, repo, kind="a design decision")
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 111}])
    routemark.direct_end(machine, a["run"])

    said, told = routemark.report(machine)
    assert said.returncode == 0, said.stdout + said.stderr
    direct = told["direct"]
    assert direct["total"] == 1 and direct["ended"] == 1
    assert "by_kind" not in direct
    assert "a design decision" not in (said.stdout + said.stderr)


def test_json_carries_the_same_facts_as_the_plain_report(machine):
    repo = _an_added_project(machine)
    run_id = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    _, told = routemark.report(machine)
    plain = routemark.report_said(machine)
    text = plain.stdout + plain.stderr
    assert run_id in text
    assert str(told["delegated"]["merged_totals"]["tokens_moved_to_delegate"]) in text
    assert str(told["delegated"]["merged"]) in text


def test_the_report_changes_nothing(machine):
    repo = _an_added_project(machine)
    _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    done, account = routemark.delegate(machine, repo, estimate=1000)
    routemark.a_controller_session(machine, repo, [{"at": datetime.now(UTC), "input": 250}])
    routemark.abandon(machine, account["run"])
    _, direct_account = routemark.direct_begin(machine, repo, kind="checking something")
    routemark.direct_end(machine, direct_account["run"])

    before = routemark.everything_kept(machine)
    routemark.report(machine)
    routemark.report_said(machine)
    routemark.report(machine, project=repo)
    after = routemark.everything_kept(machine)
    assert before == after


def test_no_money_word_or_currency_symbol_anywhere(machine):
    repo = _an_added_project(machine)
    _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    done, account = routemark.delegate(machine, repo, estimate=1000)
    routemark.abandon(machine, account["run"])
    _, direct_account = routemark.direct_begin(machine, repo, kind="a design decision")
    routemark.direct_end(machine, direct_account["run"])

    said = routemark.report_said(machine)
    text = (said.stdout + said.stderr).lower()
    for money in ("$", "£", "€", "usd", "dollar", "per million", "per token", "rate"):
        assert money not in text, f"a money figure or a rate reached the user: {money}"


# --- the reviewer record (JUDGE-6, as the founder reworded it on 2026-09-21) --
#
# Advice, never permission. One small table worked out from the reviews runs
# already carry: for each reviewer, how many reviews are on record and how many
# of those said fail. A reviewer is the HARNESS and MODEL a review records as
# facts (JUDGE-5, Q-13); the free-text name beside them is what somebody typed,
# and two spellings of it are not two reviewers. Counts only: nothing here says
# a reviewer is better or worse than another (POL-3), and nothing is refused.

JUDGEMENT_WORDS = ("good", "weak", "trusted", "reliable", "strict", "lenient", "lax", "best", "worst",
                   "better", "worse", "recommend", "prefer", "should")


def _judged(machine, repo):
    """A delegated attempt, captured, with no verdict on it yet: `(run id, tree)`."""
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    judged, judgement = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    return account["run"], judgement["tree"]


def _reviewed(machine, repo, verdict, harness, model, reviewer=None):
    run_id, tree = _judged(machine, repo)
    blocking = ("it does not do the task",) if verdict == "fail" else ()
    findings = ("a name could be plainer",) if verdict == "pass-with-findings" else ()
    said, _ = routemark.verdict(machine, run_id, verdict, tree=tree, blocking=blocking, findings=findings,
                                harness=harness, model=model, reviewer=reviewer)
    assert said.returncode == 0, said.stdout + said.stderr
    return run_id


def _the_reviewers_section(text: str) -> list[str]:
    lines = text.splitlines()
    start = next(number for number, line in enumerate(lines) if line.startswith("Reviewers"))
    section = []
    for line in lines[start:]:
        if not line.strip():
            break
        section.append(line)
    return section


def test_the_report_counts_reviews_and_rejections_for_each_reviewer(machine):
    repo = _an_added_project(machine)
    _reviewed(machine, repo, "pass", "a-controller", "a-premium-model")
    _reviewed(machine, repo, "fail", "a-controller", "a-premium-model")
    _reviewed(machine, repo, "pass", "another-harness", "another-model")

    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    reviewers = told["reviewers"]
    assert reviewers["by_reviewer"] == [
        {"harness": "a-controller", "model": "a-premium-model", "reviews": 2, "rejected": 1, "adversarial": 0},
        {"harness": "another-harness", "model": "another-model", "reviews": 1, "rejected": 0, "adversarial": 0},
    ], "one row for each reviewer, in alphabetical order, never best first"
    assert reviewers["reviews"] == 3
    assert reviewers["left_out"] == 0

    plain = routemark.report_said(machine)
    section = _the_reviewers_section(plain.stdout + plain.stderr)
    assert "  a-controller / a-premium-model: 2 review(s) on record, 1 rejected." in section, section
    assert "  another-harness / another-model: 1 review(s) on record, 0 rejected." in section, section


def test_a_reviewer_that_never_rejected_is_shown_with_nought_and_nothing_is_said_about_it(machine):
    repo = _an_added_project(machine)
    _reviewed(machine, repo, "pass", "a-controller", "a-premium-model")
    _reviewed(machine, repo, "pass-with-findings", "a-controller", "a-premium-model")

    _, told = routemark.report(machine)
    assert told["reviewers"]["by_reviewer"] == [
        {"harness": "a-controller", "model": "a-premium-model", "reviews": 2, "rejected": 0, "adversarial": 0}]
    plain = routemark.report_said(machine)
    section = "\n".join(_the_reviewers_section(plain.stdout + plain.stderr)).lower()
    assert "2 review(s) on record, 0 rejected." in section
    for word in JUDGEMENT_WORDS:
        assert word not in section, f"the reviewer record passes judgement on a reviewer: {word!r}"


def test_no_review_on_record_is_said_in_one_line_and_the_section_does_not_vanish(machine):
    """"A reviewer with no history is shown as that." A table built from history
    cannot name a reviewer that has none, so what is true is said instead: there
    is no review on record here, and so no reviewer has any history yet."""
    repo = _an_added_project(machine)
    _judged(machine, repo)  # work that nobody has reviewed is still no review

    _, told = routemark.report(machine)
    assert told["reviewers"]["by_reviewer"] == []
    assert told["reviewers"]["reviews"] == 0 and told["reviewers"]["left_out"] == 0
    plain = routemark.report_said(machine)
    section = _the_reviewers_section(plain.stdout + plain.stderr)
    assert section == ["Reviewers: no review is on record here, so no reviewer has any history yet."]


def test_the_reviewer_record_follows_the_reports_scope(machine):
    here = _an_added_project(machine, "here")
    there = machine.new_repo("there")
    assert routemark.add_project(machine, there).returncode == 0
    _reviewed(machine, here, "pass", "a-controller", "a-premium-model")
    _reviewed(machine, there, "fail", "another-harness", "another-model")

    _, whole = routemark.report(machine)
    assert [row["harness"] for row in whole["reviewers"]["by_reviewer"]] == ["a-controller", "another-harness"]
    _, one = routemark.report(machine, project=there)
    assert one["reviewers"]["by_reviewer"] == [
        {"harness": "another-harness", "model": "another-model", "reviews": 1, "rejected": 1, "adversarial": 0}]


def _a_review(verdict="pass", harness="a-controller", model="a-premium-model", **more):
    return {"verdict": verdict, "tree": "0" * 40, "harness": harness, "model": model,
            "findings": [], "recorded": "2026-09-21T10:00:00Z", **more}


def test_a_reviewer_is_the_harness_and_model_on_record_never_the_name_typed():
    from routemark import report

    told = report._reviewers({
        "20260921T100000-aaaaaa": {"review": _a_review(reviewer="Codex")},
        "20260921T100001-aaaaaa": {"review": _a_review("fail", reviewer="codex, second look")},
        "20260921T100002-aaaaaa": {"review": _a_review(harness="another-harness")},
        "20260921T100003-aaaaaa": {"review": _a_review(model="another-model")},
    })
    assert told["by_reviewer"] == [
        {"harness": "a-controller", "model": "a-premium-model", "reviews": 2, "rejected": 1, "adversarial": 0},
        {"harness": "a-controller", "model": "another-model", "reviews": 1, "rejected": 0, "adversarial": 0},
        {"harness": "another-harness", "model": "a-premium-model", "reviews": 1, "rejected": 0, "adversarial": 0},
    ]


def test_a_review_that_does_not_say_who_gave_it_is_in_no_row_and_is_counted():
    """A verdict recorded before the reviewer's harness and model were asked for
    (Q-13) names nobody. It is counted as left out, never guessed into a row."""
    from routemark import report

    nameless = _a_review("fail")
    del nameless["harness"], nameless["model"]
    told = report._reviewers({
        "20260921T100000-aaaaaa": {"review": _a_review()},
        "20260921T100001-aaaaaa": {"review": nameless},
        "20260921T100002-aaaaaa": {"review": _a_review(verdict="perhaps")},
        "20260921T100003-aaaaaa": {"review": "not a review at all"},
        "20260921T100004-aaaaaa": {},  # nobody has reviewed it: not a review, and not left out
    })
    assert told["by_reviewer"] == [
        {"harness": "a-controller", "model": "a-premium-model", "reviews": 1, "rejected": 0, "adversarial": 0}]
    assert told["reviews"] == 1
    assert told["left_out"] == 3

    lines = report._said_reviewers(told)
    assert any("3 review(s) on record" in line and "in no row" in line for line in lines), lines

    # With nothing else to show, that is the whole section, said once.
    only = report._said_reviewers(report._reviewers({"20260921T100001-aaaaaa": {"review": nameless}}))
    assert len(only) == 1 and only[0].startswith("Reviewers: 1 review(s) on record do not say"), only


def test_the_reviewer_record_says_what_a_run_keeps_and_so_what_it_counts(machine):
    """What the table cannot see is said where the table is, in the plain lines and in `--json`:
    only the Controller's re-review replaces anything; every adversarial review is kept."""
    repo = _an_added_project(machine)
    _reviewed(machine, repo, "pass", "a-controller", "a-premium-model")
    _, told = routemark.report(machine)
    plain = routemark.report_said(machine)
    for where in (told["reviewers"]["basis"], "\n".join(_the_reviewers_section(plain.stdout + plain.stderr))):
        assert "Controller's latest verdict" in where, where
        assert "adversarial" in where, where
        assert "only its latest verdict" not in where, "true of the Controller's own re-reviews and of nothing else"


# --- a second verdict on the same result (JUDGE-5, the founder, 2026-09-21) ----
#
# The Controller's review is `review` on the run, the one a merge reads, and the
# Controller's newer verdict replaces its older one. An adversarial review is
# kept beside it in `adversarial_reviews` and replaces nothing. The reviewer
# record counts both kinds and says how many of a reviewer's were adversarial;
# `sent_back` stays about the Controller's review.

_THE_CONTROLLER = {"harness": "a-controller", "model": "a-premium-model"}
_ANOTHER = {"harness": "another-harness", "model": "another-model"}


def test_a_pass_and_then_an_adversarial_fail_merges_and_both_are_on_record(machine):
    repo = _an_added_project(machine)
    run_id, tree = _judged(machine, repo)
    routemark.verdict(machine, run_id, "pass", tree=tree, **_THE_CONTROLLER)
    said, _ = routemark.verdict(machine, run_id, "fail", tree=tree, blocking=("it does not do the task",),
                                adversarial=True, **_ANOTHER)
    assert said.returncode == 0, said.stdout + said.stderr

    record = routemark.run_record(machine, run_id)
    assert record["review"]["verdict"] == "pass" and record["review"]["harness"] == "a-controller"
    assert [(review["verdict"], review["harness"]) for review in record["adversarial_reviews"]] == [
        ("fail", "another-harness")]

    # The merge reads the Controller's review and nothing else.
    merged, _ = routemark.merge(machine, run_id)
    assert merged.returncode == 0, merged.stdout + merged.stderr

    _, told = routemark.report(machine)
    assert told["reviewers"]["by_reviewer"] == [
        {**_THE_CONTROLLER, "reviews": 1, "rejected": 0, "adversarial": 0},
        {**_ANOTHER, "reviews": 1, "rejected": 1, "adversarial": 1}]
    assert told["reviewers"]["reviews"] == 2
    assert told["sent_back"]["counted"] == 0, "sent back is the Controller's own review saying fail"


def test_a_fail_and_then_an_adversarial_pass_does_not_merge_and_both_are_on_record(machine):
    repo = _an_added_project(machine)
    run_id, tree = _judged(machine, repo)
    routemark.verdict(machine, run_id, "fail", tree=tree, blocking=("it does not do the task",),
                      **_THE_CONTROLLER)
    said, _ = routemark.verdict(machine, run_id, "pass", tree=tree, adversarial=True, **_ANOTHER)
    assert said.returncode == 0, said.stdout + said.stderr

    merged, _ = routemark.merge(machine, run_id)
    assert routemark.refused(merged) == "MERGE-2", merged.stdout + merged.stderr
    assert "its verdict is 'fail'" in (merged.stdout + merged.stderr)

    record = routemark.run_record(machine, run_id)
    assert record["review"]["verdict"] == "fail"
    assert [review["verdict"] for review in record["adversarial_reviews"]] == ["pass"]
    _, told = routemark.report(machine)
    assert told["reviewers"]["by_reviewer"] == [
        {**_THE_CONTROLLER, "reviews": 1, "rejected": 1, "adversarial": 0},
        {**_ANOTHER, "reviews": 1, "rejected": 0, "adversarial": 1}]
    assert told["sent_back"]["counted"] == 1


def test_a_controllers_verdict_after_the_merge_still_replaces_the_review_that_let_it_through(machine):
    """Left as it was, and said so: the Controller's newer verdict replaces its
    older one, after a merge as before one, and then nothing on the record says
    which review the merge was let through on. No rule has been built for it."""
    repo = _an_added_project(machine)
    run_id, tree = _judged(machine, repo)
    routemark.verdict(machine, run_id, "pass", tree=tree, **_THE_CONTROLLER)
    merged, _ = routemark.merge(machine, run_id)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    said, _ = routemark.verdict(machine, run_id, "fail", tree=tree, blocking=("found later",), **_THE_CONTROLLER)
    assert said.returncode == 0, said.stdout + said.stderr

    record = routemark.run_record(machine, run_id)
    assert "merge" in record and record["review"]["verdict"] == "fail"
    _, told = routemark.report(machine)
    assert told["delegated"]["merged"] == 1
    assert told["sent_back"]["counted"] == 1  # the same run is a merged task AND an attempt sent back
    assert told["reviewers"]["by_reviewer"] == [
        {**_THE_CONTROLLER, "reviews": 1, "rejected": 1, "adversarial": 0}]


def test_an_adversarial_verdict_after_the_merge_is_taken_and_the_review_it_merged_on_stays(machine):
    """What happens, pinned and not designed: an adversarial verdict is taken after
    the merge as before it, because nothing looks at whether the run merged. It
    sits beside the review the merge went through on, which is still there."""
    repo = _an_added_project(machine)
    run_id, tree = _judged(machine, repo)
    routemark.verdict(machine, run_id, "pass", tree=tree, **_THE_CONTROLLER)
    merged, _ = routemark.merge(machine, run_id)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    said, _ = routemark.verdict(machine, run_id, "fail", tree=tree, blocking=("found later",),
                                adversarial=True, **_ANOTHER)
    assert said.returncode == 0, said.stdout + said.stderr

    record = routemark.run_record(machine, run_id)
    assert "merge" in record and record["review"]["verdict"] == "pass"
    assert [review["verdict"] for review in record["adversarial_reviews"]] == ["fail"]
    _, told = routemark.report(machine)
    assert told["delegated"]["merged"] == 1
    assert told["sent_back"]["counted"] == 0
    assert told["reviewers"]["by_reviewer"] == [
        {**_THE_CONTROLLER, "reviews": 1, "rejected": 0, "adversarial": 0},
        {**_ANOTHER, "reviews": 1, "rejected": 1, "adversarial": 1}]


def test_the_same_reviewer_changing_its_mind_as_the_controller_is_one_review_not_two(machine):
    repo = _an_added_project(machine)
    run_id, tree = _judged(machine, repo)
    for verdict, blocking in (("pass", ()), ("fail", ("it does not do the task",))):
        routemark.verdict(machine, run_id, verdict, tree=tree, blocking=blocking, **_THE_CONTROLLER)
    record = routemark.run_record(machine, run_id)
    assert record["review"]["verdict"] == "fail" and "adversarial_reviews" not in record
    _, told = routemark.report(machine)
    assert told["reviewers"]["by_reviewer"] == [
        {**_THE_CONTROLLER, "reviews": 1, "rejected": 1, "adversarial": 0}]


def test_the_reviewer_record_counts_both_kinds_and_says_how_many_were_adversarial(machine):
    """One reviewer, the Controller's review on one run and two adversarial reviews
    on another: three reviews on record, and the line says how many were adversarial."""
    repo = _an_added_project(machine)
    _reviewed(machine, repo, "pass", **_ANOTHER)
    run_id, tree = _judged(machine, repo)
    routemark.verdict(machine, run_id, "pass", tree=tree, **_THE_CONTROLLER)
    for verdict, blocking in (("fail", ("it does not do the task",)), ("pass", ())):
        said, _ = routemark.verdict(machine, run_id, verdict, tree=tree, blocking=blocking,
                                    adversarial=True, **_ANOTHER)
        assert said.returncode == 0, said.stdout + said.stderr

    _, told = routemark.report(machine)
    assert told["reviewers"]["by_reviewer"] == [
        {**_THE_CONTROLLER, "reviews": 1, "rejected": 0, "adversarial": 0},
        {**_ANOTHER, "reviews": 3, "rejected": 1, "adversarial": 2}]
    assert told["reviewers"]["reviews"] == 4

    plain = routemark.report_said(machine)
    section = _the_reviewers_section(plain.stdout + plain.stderr)
    assert ("  another-harness / another-model: 3 review(s) on record, 1 rejected. "
            "2 of the 3 adversarial.") in section, section
    assert "  a-controller / a-premium-model: 1 review(s) on record, 0 rejected." in section, section
    for word in JUDGEMENT_WORDS:
        assert word not in "\n".join(section).lower(), f"the reviewer record passes judgement: {word!r}"


def test_an_adversarial_review_that_names_nobody_is_in_no_row_and_is_counted():
    from routemark import report

    nameless = _a_review("fail")
    del nameless["model"]
    told = report._reviewers({
        "20260921T100000-aaaaaa": {"review": _a_review(),
                                   "adversarial_reviews": [_a_review("fail", harness="another-harness"),
                                                           nameless, "not a review at all"]},
        "20260921T100001-aaaaaa": {"adversarial_reviews": "not a list at all"},
        "20260921T100002-aaaaaa": {"adversarial_reviews": []},
    })
    assert told["by_reviewer"] == [
        {"harness": "a-controller", "model": "a-premium-model", "reviews": 1, "rejected": 0, "adversarial": 0},
        {"harness": "another-harness", "model": "a-premium-model", "reviews": 1, "rejected": 1,
         "adversarial": 1}]
    assert told["reviews"] == 2
    assert told["left_out"] == 3


# --- ROU-68: approximate premium tokens saved, and nothing else shown --------
#
# The founder, 2026-09-22 (evening, after the first real trial): "lets just show
# approximate premium tokens saved - and use delegate tokens - that is it for
# now." The one economics figure a user sees is the delegate's input and output
# tokens, cache reads beside it and never in it. What the Controller spent, the
# estimate and any net are still RECORDED on the run (MEAS-2) and are no longer
# SHOWN -- and `report --json` is shown: every key in it is published.
#
# Since 2026-10-01 (MEAS-7 reworded, ROU-87, headline C) the report's headline is
# the Controller's own usage per merged task, named by the Controller it was read
# from, under `claude_usage` and nowhere else: since the founder's 1 A of
# 2026-10-14 worked out once at the close and kept on the last attempt's record
# (`cost.controller.figure`), read off the record from then on, and worked out at
# report time from the Controller's kept session only for a task that kept none
# (`tests/test_figure_kept.py`); the delegate's
# figure stays as the delegate's, beside the estimate. What the merge RECORDED of
# the Controller (its counters, the stored saving, the split) is still not shown,
# and nothing anywhere is netted.

# Keys that carried the Controller's figure, the estimate or a net. None of them
# may appear anywhere in the report's structure.
_NO_LONGER_SHOWN = {
    "controller_tokens", "controller_counters", "controller_tasks",
    "estimate_tokens", "estimate_tasks", "saved_tokens", "saved_tasks", "saved_estimate_tokens",
    "net_against_the_delegate", "net_against_the_delegate_spend", "net_against_the_delegate_tasks",
    "unplaced", "unplaced_beside_saved", "unplaced_beside_net_delegate",
    "charged_to_delegating", "charged_tasks", "placed", "placed_tasks", "placed_controller_tokens",
    "incomplete_controller_readings",
}
# Distinctive figures, seven digits so no time or run id can hold one by chance.
_CONTROLLER_INPUT, _CONTROLLER_OUTPUT = 4_321_987, 1_234_567
_CONTROLLER_READ, _CONTROLLER_WRITE = 7_777_771, 5_555_553
_CONTROLLER_FIGURE = _CONTROLLER_INPUT + _CONTROLLER_OUTPUT + _CONTROLLER_WRITE
_ESTIMATE = 9_876_543


def _keys_in(value) -> set:
    if isinstance(value, dict):
        return set(value) | set().union(*(_keys_in(inner) for inner in value.values()))
    if isinstance(value, list):
        return set().union(*(_keys_in(inner) for inner in value)) if value else set()
    return set()


def _a_distinctive_controller_session(machine, repo, at):
    routemark.a_controller_session(machine, repo, [{
        "at": at, "input": _CONTROLLER_INPUT, "output": _CONTROLLER_OUTPUT,
        "cache_read": _CONTROLLER_READ, "cache_write": _CONTROLLER_WRITE}])


def _merged_abandoned_and_direct(machine):
    """One of each, every one with a distinctive Controller figure and, where it takes one, an estimate."""
    repo = _an_added_project(machine)
    now = datetime.now(UTC)
    merged = _delegated_and_merged(machine, repo, began=now - timedelta(minutes=5), estimate=_ESTIMATE)
    _a_distinctive_controller_session(machine, repo, now - timedelta(minutes=1))
    assert routemark.merge(machine, merged)[0].returncode == 0

    done, dropped = routemark.delegate(machine, repo, estimate=_ESTIMATE)
    assert done.returncode == 0, done.stdout + done.stderr
    _a_distinctive_controller_session(machine, repo, datetime.now(UTC))
    assert routemark.abandon(machine, dropped["run"]).returncode == 0

    _, direct = routemark.direct_begin(machine, repo)
    _a_distinctive_controller_session(machine, repo, datetime.now(UTC))
    assert routemark.direct_end(machine, direct["run"])[0].returncode == 0
    return repo, merged, dropped["run"], direct["run"]


def test_the_one_economics_figure_is_the_delegates_input_and_output_called_approximate_tokens_moved_to_delegate(machine):
    repo = _an_added_project(machine)
    run_id = _merged_with_a_saving(machine, repo, controller_tokens=400, estimate=1000)
    usage = routemark.run_record(machine, run_id)["usage"]
    fresh = usage["input"] + usage["output"]

    _, told = routemark.report(machine)
    totals = told["delegated"]["merged_totals"]
    assert totals["tokens_moved_to_delegate"] == fresh
    assert totals["tokens_moved_to_delegate_tasks"] == 1
    assert totals["delegate_usage"]["cache"]["read"] == usage["cache"]["read"], \
        "the cache reads are no longer beside the figure"
    assert told["delegated"]["tasks"][0]["tokens_moved_to_delegate"] == fresh
    assert told["projects"][0]["tokens_moved_to_delegate"] == fresh
    assert "approximate" in told["approximate"].lower()

    plain = routemark.report_said(machine)
    text = plain.stdout + plain.stderr
    row = next(line for line in text.splitlines() if line.strip().startswith(run_id))
    # Mid-line in the task's row since the sweep, so it starts with a small letter there.
    assert f"; tokens moved to the delegate's plan: {fresh}" in row, "not said per task"
    assert "estimated" not in row and "(" not in row.split("tokens moved")[1].split(";")[0], row
    assert f"The delegate spent {fresh} tokens on those tasks" in text, "not said in the total"
    assert f"{usage['cache']['read']} cache read" in text, "the cache reads are not said beside it"


def _outside_claudes_own_figure(text: str) -> str:
    """The plain report less the headline section and each task's "Claude used N" (MEAS-7, 2026-10-01).

    Since the sweep's item 7 the headline and the task's line are named by the Controller they were
    read from ("Claude's", "Codex's", "Your Controllers'"), so both are found whatever the name."""
    kept, inside = [], False
    for line in text.splitlines():
        if re.match(r"(Claude's|Codex's|Your Controllers'|Your Controller's) own cost of delegating per merged task", line):
            inside = True
        elif inside and not line.startswith(("  ", "Beside it", "No direct work")):
            inside = False
        if not inside:
            kept.append(re.sub(r"(Claude|Codex|your Controller) used \d+ fresh tokens on it( \(approximate\))?",
                               "", line))
    return "\n".join(kept)


def test_no_controller_figure_and_no_net_reaches_the_report_and_the_estimate_is_in_json_alone(machine):
    """F24 (the founder, 2026-09-25): what the merge recorded of the Controller and every net stay
    unshown. The Controller's own ESTIMATE was shown beside the delegate's figure, as its word, until
    his 6b A of 2026-10-07 and 2 A of 2026-10-08: it is kept in `--json` (`controller_estimate`) and
    said in no plain line.

    Since 2026-10-01 the Controller's own usage per merged task IS shown (MEAS-7, ROU-87), under
    `claude_usage` and in the headline section alone: anywhere else, a figure of the Controller's
    is still a leak, and a net is one everywhere."""
    repo, *_ = _merged_abandoned_and_direct(machine)
    for scope in (None, repo):
        done, told = routemark.report(machine, project=scope)
        assert done.returncode == 0, done.stdout + done.stderr
        assert not (_keys_in(told) & _NO_LONGER_SHOWN), _keys_in(told) & _NO_LONGER_SHOWN
        assert told["claude_usage"]["headline"]["tasks"] == 1, "the premise: Claude's figure is read"
        plain = routemark.report_said(machine, project=scope)
        elsewhere = json.dumps({key: value for key, value in told.items() if key != "claude_usage"})
        for where in (elsewhere, _outside_claudes_own_figure(plain.stdout + plain.stderr)):
            for figure in (_CONTROLLER_FIGURE, _CONTROLLER_READ, _CONTROLLER_INPUT):
                assert str(figure) not in where, f"{figure} reached the user:\n{where}"
        for where in (done.stdout, plain.stdout + plain.stderr):
            assert str(_ESTIMATE - _CONTROLLER_FIGURE) not in where, f"a net reached the user:\n{where}"
        text = plain.stdout + plain.stderr
        for words in ("The Controller used", "Net,", "Economics", "cost the Controller:", "premium"):
            assert words not in text, f"{words!r} is still said:\n{text}"
        _no_estimate_said_in(text)
        assert str(_ESTIMATE) not in text, f"the estimate reached the plain lines:\n{text}"
        assert told["delegated"]["merged_totals"]["controller_estimate"] == _ESTIMATE, "it left `--json`"


def test_what_is_no_longer_shown_is_still_recorded(machine):
    """MEAS-2: the Controller's own usage is read and kept on the run. Only showing it stopped."""
    _, merged, dropped, direct = _merged_abandoned_and_direct(machine)
    four = {"input": _CONTROLLER_INPUT, "output": _CONTROLLER_OUTPUT,
            "cache_read": _CONTROLLER_READ, "cache_write": _CONTROLLER_WRITE}
    cost = routemark.cost_of(machine, merged)
    assert cost["controller"]["counters"] == four
    assert cost["estimate_tokens"] == _ESTIMATE
    assert cost["saved_tokens"] == _ESTIMATE - _CONTROLLER_FIGURE
    assert routemark.cost_of(machine, dropped)["estimate_tokens"] == _ESTIMATE
    assert routemark.cost_of(machine, direct)["controller"]["counters"] is not None
    assert routemark.task_marks_of(machine, merged)["estimate_tokens"] == _ESTIMATE


def test_an_abandoned_task_says_what_the_delegate_used_and_that_it_saved_nothing(machine):
    _, _, dropped, _ = _merged_abandoned_and_direct(machine)
    _, told = routemark.report(machine)
    abandoned = told["delegated"]["abandoned_totals"]
    assert abandoned["delegate_usage"], "what the delegate used on it is gone"
    assert "tokens_moved_to_delegate" not in abandoned, "an abandoned task saved nothing"
    row = [row for row in told["delegated"]["tasks"] if row["run"] == dropped][0]
    assert row["tokens_moved_to_delegate"] is None
    assert "nothing was saved" in row["note"].lower()


def test_work_the_controller_did_itself_is_counted_and_its_figure_is_the_baseline(machine):
    """Q-17, and MEAS-7 as reworded on 2026-10-01: the direct run is counted in its own section,
    and what it cost is shown only as the measured baseline beside the headline."""
    _merged_abandoned_and_direct(machine)
    _, told = routemark.report(machine)
    assert told["direct"] == {"total": 1, "ended": 1}
    assert told["claude_usage"]["baseline"]["tasks"] == 1
    text = routemark.report_said(machine).stdout
    assert "Work the Controller did itself: 1 run(s), 1 ended; their figure is the baseline above." in text
    assert "is not shown" not in text


# --- the track record (DECIDE-3, phase 2) ---------------------------------------
#
# Each installation's own record from real work, for the whole machine and per
# project, read back for the NEXT choice. Advice and nothing else: it permits and
# refuses nothing, ranks nothing, and says `n` beside every figure. A figure
# resting on fewer than three is too few to compare; one is an anecdote. A task is
# keyed by the harness, provider and model its attempts RAN with -- the names on
# its own record, the ones the harness was started with -- and, where it has one,
# by the kind of work it was marked with. Only comparable work counts: a task
# whose attempts changed harness, provider or model partway compares nothing.


def _merged(machine, repo, model="fake-model", kind=None):
    done, account = routemark.delegate(machine, repo, model=model, kind=kind)
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = account["run"]
    _, judgement = routemark.judge(machine, run_id)
    said, _ = routemark.verdict(machine, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    return run_id


def _abandoned(machine, repo, model="fake-model", kind=None):
    done, account = routemark.delegate(machine, repo, model=model, kind=kind)
    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.abandon(machine, account["run"]).returncode == 0
    return account["run"]


def _fresh(machine, run_id):
    usage = routemark.run_record(machine, run_id)["usage"]
    return usage["input"] + usage["output"]


def _row(told, model):
    rows = [row for row in told["track_record"]["by_delegate"] if row["model"] == model]
    assert len(rows) == 1, told["track_record"]
    return rows[0]


def _the_track_record_section(text: str) -> list[str]:
    lines = text.splitlines()
    start = next(number for number, line in enumerate(lines) if line.startswith("Track record"))
    section = []
    for line in lines[start:]:
        if not line.strip():
            break
        section.append(line)
    return section


def test_the_track_record_counts_each_delegate_by_the_names_its_attempts_ran_with(machine):
    repo = _an_added_project(machine)
    one = _merged(machine, repo)
    two = _merged(machine, repo)
    _abandoned(machine, repo, model="fake-model-two")

    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    record = told["track_record"]
    assert [(row["harness"], row["provider"], row["model"]) for row in record["by_delegate"]] == [
        ("opencode", "fakeprovider", "fake-model"), ("opencode", "fakeprovider", "fake-model-two")], \
        "one row for each harness, provider and model, in alphabetical order"
    first = _row(told, "fake-model")
    assert (first["tasks"], first["merged"], first["abandoned"]) == (2, 2, 0)
    assert (first["attempts"], first["failed"]) == (2, 0)
    assert first["tokens_moved_to_delegate"] == _fresh(machine, one) + _fresh(machine, two)
    assert first["tokens_moved_to_delegate_tasks"] == 2
    second = _row(told, "fake-model-two")
    assert (second["tasks"], second["merged"], second["abandoned"]) == (1, 0, 1)
    assert second["tokens_moved_to_delegate"] is None and second["tokens_moved_to_delegate_tasks"] == 0

    plain = routemark.report_said(machine)
    section = "\n".join(_the_track_record_section(plain.stdout + plain.stderr))
    assert "opencode / fakeprovider / fake-model:" in section, section
    assert "n=2" in section, "no n beside the figures"


def test_a_figure_resting_on_fewer_than_three_says_too_few_to_compare_and_one_is_an_anecdote(machine):
    repo = _an_added_project(machine)
    for _ in range(3):
        _merged(machine, repo)
    _merged(machine, repo, model="fake-model-two")

    _, told = routemark.report(machine)
    assert _row(told, "fake-model")["too_few_to_compare"] is False
    assert _row(told, "fake-model-two")["too_few_to_compare"] is True

    plain = routemark.report_said(machine)
    section = _the_track_record_section(plain.stdout + plain.stderr)
    three = next(line for line in section if line.strip().startswith("opencode / fakeprovider / fake-model:"))
    one = next(line for line in section if line.strip().startswith("opencode / fakeprovider / fake-model-two:"))
    assert "too few to compare" not in three, three
    assert "too few to compare" in one, one
    assert "anecdote" in one, one


def test_the_track_record_is_keyed_by_the_tasks_kind_where_there_is_one(machine):
    repo = _an_added_project(machine)
    _merged(machine, repo, kind="python tests")
    _merged(machine, repo, kind="python tests")
    _abandoned(machine, repo, kind="a css change")
    _merged(machine, repo)  # no kind given: in the whole row, in no kind's row

    _, told = routemark.report(machine)
    row = _row(told, "fake-model")
    assert (row["tasks"], row["merged"], row["abandoned"]) == (4, 3, 1)
    by_kind = {entry["kind"]: entry for entry in row["by_kind"]}
    assert set(by_kind) == {"a css change", "python tests"}, "a task with no kind is in no kind's row"
    assert (by_kind["python tests"]["tasks"], by_kind["python tests"]["merged"]) == (2, 2)
    assert (by_kind["a css change"]["tasks"], by_kind["a css change"]["abandoned"]) == (1, 1)
    assert [entry["kind"] for entry in row["by_kind"]] == ["a css change", "python tests"]

    plain = routemark.report_said(machine)
    section = "\n".join(_the_track_record_section(plain.stdout + plain.stderr))
    assert '"python tests"' in section, section


def test_a_failed_attempt_counts_against_the_names_it_ran_with_and_a_changed_task_compares_nothing(machine):
    repo = _an_added_project(machine)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    _, judgement = routemark.judge(machine, first["run"])
    routemark.verdict(machine, first["run"], "fail", tree=judgement["tree"], blocking=("try again",))
    # Carried on with a different model: one task, two sets of names.
    done, second = routemark.delegate(machine, repo, after=first["run"], model="fake-model-two")
    assert done.returncode == 0, done.stdout + done.stderr
    _, judgement = routemark.judge(machine, second["run"])
    routemark.verdict(machine, second["run"], "pass", tree=judgement["tree"])
    assert routemark.merge(machine, second["run"])[0].returncode == 0

    _, told = routemark.report(machine)
    record = told["track_record"]
    before, after = _row(told, "fake-model"), _row(told, "fake-model-two")
    # The first attempt's review sent it back: not a failure (the founder's 1 A), counted on its own names.
    assert (before["attempts"], before["failed"], before["sent_back"]) == (1, 0, 1), (
        "the attempt sent back is not on its own names")
    assert (after["attempts"], after["failed"], after["sent_back"]) == (1, 0, 0)
    assert before["tasks"] == 0 and after["tasks"] == 0, "a task that changed model partway was compared"
    assert after["tokens_moved_to_delegate"] is None
    assert record["left_out"]["changed_partway"] == 1

    plain = routemark.report_said(machine)
    section = "\n".join(_the_track_record_section(plain.stdout + plain.stderr))
    assert "changed harness, provider, model or effort level partway" in section, section


def test_each_row_says_whose_its_failed_attempts_were(machine):
    """FIX-6 inside the track record: a failed count says whose each failure was.

    A failure the record attributes to the environment (the harness not logged in),
    to Routemark or to the contract says nothing about how the delegate does the
    work, and DECIDE-3 counts only comparable work. The row keeps the count and
    says whose each was, the same five ways the failures section does, never
    guessed: an unattributed failure stays unattributed.
    """
    repo = _an_added_project(machine)
    (machine.bin / "fake.conf").write_text("fail=not-logged-in\n")  # the Controller says: the environment
    _, env_account = routemark.delegate(machine, repo, kind="python tests")
    routemark.attribute(machine, env_account["run"], "environment", "opencode was not logged in")
    assert routemark.run_record(machine, env_account["run"])["attribution"] == "environment"
    (machine.bin / "fake.conf").write_text("fail=garbage\n")  # unrecognised: unattributed
    _, unattributed = routemark.delegate(machine, repo)
    assert routemark.run_record(machine, unattributed["run"]).get("attribution") is None

    _, told = routemark.report(machine)
    row = _row(told, "fake-model")
    assert row["failed"] == 2
    assert row["failed_by"] == {"delegate": 0, "routemark": 0, "contract": 0, "environment": 1,
                                "unattributed": 1}, row
    by_kind = {entry["kind"]: entry for entry in row["by_kind"]}
    assert by_kind["python tests"]["failed_by"]["environment"] == 1, by_kind

    plain = routemark.report_said(machine)
    section = _the_track_record_section(plain.stdout + plain.stderr)
    line = next(line for line in section if line.strip().startswith("opencode / fakeprovider / fake-model:"))
    assert "2 failed (attributed to: the environment 1, unattributed 1)" in line, line


def test_the_track_record_ranks_nothing_and_passes_no_judgement(machine):
    repo = _an_added_project(machine)
    _merged(machine, repo)
    for _ in range(3):
        _merged(machine, repo, model="fake-model-two")

    _, told = routemark.report(machine)
    assert [row["model"] for row in told["track_record"]["by_delegate"]] == ["fake-model", "fake-model-two"], \
        "rows are alphabetical, never best first"
    plain = routemark.report_said(machine)
    section = _the_track_record_section(plain.stdout + plain.stderr)
    assert "advice" in section[0].lower() and "decides" in section[0].lower(), section
    rows = "\n".join(line for line in section if " / " in line).lower()
    assert rows, section
    for word in JUDGEMENT_WORDS:
        assert word not in rows, f"the track record passes judgement on a delegate: {word!r}"


def test_the_track_record_for_one_project_counts_only_that_projects_work(machine):
    here = _an_added_project(machine, "here")
    there = machine.new_repo("there")
    assert routemark.add_project(machine, there).returncode == 0
    _merged(machine, here)
    _merged(machine, there, model="fake-model-two")

    _, told = routemark.report(machine, project=here)
    assert [row["model"] for row in told["track_record"]["by_delegate"]] == ["fake-model"]
    _, everywhere = routemark.report(machine)
    assert [row["model"] for row in everywhere["track_record"]["by_delegate"]] == ["fake-model", "fake-model-two"]


def test_an_empty_home_has_no_track_record_and_says_so_in_one_line(machine):
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert told["track_record"]["by_delegate"] == []
    plain = routemark.report_said(machine)
    section = _the_track_record_section(plain.stdout + plain.stderr)
    assert len(section) == 1 and "nothing to compare" in section[0], section


def _the_loop_skill() -> str:
    """F3: the decide step's detail moved from the core into REFERENCE.md beside it."""
    from routemark import skills

    return (skills.packaged_dir() / "routemark" / "REFERENCE.md").read_text()


def test_the_loop_skill_reads_the_track_record_before_the_starting_recommendations():
    """DECIDE-3 in the decide step: the machine's own record first, then DECIDE-2's; it advises."""
    text = _the_loop_skill()
    decide = text.split("## 2. Decide whether to delegate at all", 1)[1].split("### 2a.", 1)[0]
    assert "track record" in decide.lower(), decide
    assert decide.index("routemark report --project") < decide.index("RECOMMENDATIONS.md"), \
        "the section still sends the Controller to the starting recommendations first"
    assert "too few to compare" in decide, "the section does not say what a small n means"
    assert "which of the two you used" in decide.lower(), "the Controller is not told to say which it used and why"
    assert "never permits or refuses" in decide.lower()
    assert "phase 2, not now" not in decide, "the section still says the track record is used only later"
    not_yet = text.split("## What is not here yet", 1)[1].split("## If this machine", 1)[0]
    assert "find comparable work is\n  phase 2" not in not_yet and "phase 2 (DECIDE-3)" not in not_yet, not_yet


def test_the_starting_recommendations_no_longer_say_the_track_record_waits_for_phase_2():
    from routemark import skills

    text = (skills.packaged_dir() / "routemark" / "RECOMMENDATIONS.md").read_text()
    assert "phase 2, not now" not in text
    assert "track record" in text


def test_a_controller_turn_two_tasks_share_reaches_no_figure_of_the_track_record(machine):
    """Before any figure feeds a recommendation: a Controller turn is never counted twice in it.

    Two tasks whose windows overlap in one Controller session are EACH charged
    the overlap on their own records (`measure.APPROXIMATE` says so), so a sum of
    the Controller's figures across tasks would count that turn twice. The track
    record carries none of them: its one figure is the delegate's own tokens.
    """
    repo = _an_added_project(machine)
    now = datetime.now(UTC)
    began = now - timedelta(minutes=5)
    done, kept = routemark.delegate(machine, repo, began=began, estimate=_ESTIMATE)
    assert done.returncode == 0, done.stdout + done.stderr
    done, dropped = routemark.delegate(machine, repo, began=began, estimate=_ESTIMATE)
    assert done.returncode == 0, done.stdout + done.stderr
    _a_distinctive_controller_session(machine, repo, now - timedelta(minutes=1))  # ONE turn, in both windows
    _, judgement = routemark.judge(machine, kept["run"])
    routemark.verdict(machine, kept["run"], "pass", tree=judgement["tree"])
    assert routemark.merge(machine, kept["run"])[0].returncode == 0
    assert routemark.abandon(machine, dropped["run"]).returncode == 0

    for run_id in (kept["run"], dropped["run"]):
        assert routemark.cost_of(machine, run_id)["controller"]["counters"]["input"] == _CONTROLLER_INPUT, \
            "the premise: the one shared turn is on BOTH records, once each"

    _, told = routemark.report(machine)
    record = json.dumps(told["track_record"])
    for figure in (_CONTROLLER_INPUT, _CONTROLLER_OUTPUT, _CONTROLLER_WRITE, _CONTROLLER_FIGURE,
                   2 * _CONTROLLER_INPUT, 2 * _CONTROLLER_FIGURE):
        assert str(figure) not in record, f"a Controller figure reached the track record: {figure}"
    row = _row(told, "fake-model")
    assert (row["tasks"], row["merged"], row["abandoned"]) == (2, 1, 1)
    assert row["tokens_moved_to_delegate"] == _fresh(machine, kept["run"]), "the saving is not the delegate's alone"


# --- the fix pass (ROU-87 phase 3, track RF, finding 5): the words about the report made true -----


def _subcommand_help(name: str) -> str:
    from routemark import cli

    commands = next(action for action in cli._parser()._actions if getattr(action, "choices", None)
                    and name in action.choices)
    return " ".join(commands.choices[name].format_help().split())


def _top_level_help() -> str:
    from routemark import cli

    return " ".join(cli._parser().format_help().split())


def test_the_estimates_help_says_it_is_recorded_and_not_shown_and_that_no_saving_is():
    said = _subcommand_help("delegate")
    assert "the saving shown" not in said, said
    # The requirement id after it came out of `delegate`'s help (the overnight of 2026-10-02, cut 7). Since
    # the founder's 6b A of 2026-10-07 the estimate is shown nowhere, and the help says so.
    assert ("Recorded before the work starts, kept on the run's record and in --json, and not shown: "
            "nothing is set against it") in said, said
    assert "shown beside" not in said, said


def test_the_report_commands_help_names_claude_usage_and_no_saving():
    said = _top_level_help()
    assert "what delegation has saved" not in said, said
    # The words before it are cli.py's (the sweep's track S1): the headline is named by its Controller.
    assert "your Controller's own cost of delegating per merged task (Claude's, Codex's, or both, named in the report)" in said, said


def test_the_loop_skill_says_merge_prints_the_delegates_figure_not_the_headline():
    from routemark import skills

    flat = " ".join((skills.packaged_dir() / "routemark" / "SKILL.md").read_text().split())
    assert "`merge` says what the delegate used and the headline" not in flat
    assert "`merge` says what the delegate used and the delegate's figure" in flat


# --- the counts line, whole (the sweep's parked row 16) ---------------------------------------


def _the_counts_line(machine) -> str:
    plain = routemark.report_said(machine)
    assert plain.returncode == 0, plain.stdout + plain.stderr
    [line] = [line for line in plain.stdout.splitlines() if line.startswith("Delegated tasks:")]
    return line


def test_the_counts_line_says_every_count_and_the_set_aside_clause_only_when_there_are_any(machine):
    """Two tests looked at the start of this line and none pinned it whole. A merged task, an abandoned one
    that did work (the one kind not set aside), and one in flight over two attempts: four attempts in
    three tasks. Then one abandoned that never did work, which is set aside, and the clause appears."""
    repo = _an_added_project(machine)
    _merged(machine, repo)
    _abandoned(machine, repo)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    _, judgement = routemark.judge(machine, first["run"])
    routemark.verdict(machine, first["run"], "fail", tree=judgement["tree"], blocking=("try again",))
    done, _ = routemark.delegate(machine, repo, after=first["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert _the_counts_line(machine) == (
        "Delegated tasks: 3: 1 merged at the first attempt, 0 merged after more than one, 1 abandoned, 1 in "
        "flight; 4 attempt(s) in all; 2.00 attempts per merged task.")

    (machine.bin / "fake.conf").write_text("fail=provider-exit-0\n")
    _, never = routemark.delegate(machine, repo)
    assert never["session"] is None, "the premise: a run that did no work"
    assert routemark.abandon(machine, never["run"]).returncode == 0
    assert _the_counts_line(machine) == (
        "Delegated tasks: 4: 1 merged at the first attempt, 0 merged after more than one, 2 abandoned (1 of "
        "them set aside: stopped, asked and not continued, or never ran), 1 in flight; 5 attempt(s) in all; "
        "3.00 attempts per merged task.")
