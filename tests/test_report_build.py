"""The report build (ROU-107): what the report calls a failure, what it calls work sent back, its tasks first.

The founder's four answers of 2026-10-08 (the sitting's second table) and his two of 2026-10-15
(`docs/requirements.md`): an attempt whose own review said fail is SENT BACK, not a failure (1 A);
the report leads with tasks (2 A); the charter's share is over all delegated attempts (3 A); the
overrides a merge record keeps are counted beside it, outside the share (4 A). And what leaves a
machine stays exactly as it was (his A of 2026-10-15): `summary --json`'s `failures` section and
each attempt's `failed` flag keep today's keys and values, which the first test here pins. It was
written, and passed, on the code before the build.

Planted records (`a_record_holding`), read through the command line as a user reads them; the fix
pass's tests of an attempt two tasks share are real delegations, reviews, abandonments and merges
through the fake harness, as `tests/test_report.py` builds its chains. No provider is called.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture: the pretend machine)

STARTED, ENDED = "2026-09-24T20:00:00+00:00", "2026-09-24T20:30:00+00:00"
TREE, START = "3f" * 20, "a0" * 20


def _run(project_path, **facts):
    return {"project": project_path, "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
            "started": STARTED, **facts}


def _ended(project_path, **facts):
    """An attempt that ended having done work: a session, exit 0. A fact given wins over these."""
    return _run(project_path, **{"ended": ENDED, "exit_code": 0, "session": "ses_1",
                                 "usage": {"input": 10, "output": 5}, **facts})


def _review(verdict):
    return {"verdict": verdict, "tree": TREE, "harness": "opencode", "model": "m", "findings": [],
            "recorded": "2026-09-24T20:50:00+00:00"}


def _attributed(to):
    return {"attribution": to, "attributed": {"by": "Sam", "why": "read the log", "at": ENDED}}


def _a_merge(**overrides):
    return {"commit": "c1" * 20, "tree": TREE, "branch": "main", "at": ENDED, "accepted": [],
            "accepted_checks": [], "waiver": None, "cleared": [], **overrides}


def _the_five(machine) -> dict[str, str]:
    """A sent-back attempt, one that did not run, a merged one, one that broke after work, and a held one
    whose review said fail: one task each, on one project."""
    return {
        "sent_back": routemark.a_record_holding(machine, _ended(
            "/a/app", review=_review("fail"), **_attributed("contract"))),
        "did_not_run": routemark.a_record_holding(machine, _run(
            "/a/app", ended=ENDED, exit_code=1, session=None, **_attributed("environment"))),
        "merged": routemark.a_record_holding(machine, _ended(
            "/a/app", start_commit=START, review=_review("pass"), merge=_a_merge())),
        "broke": routemark.a_record_holding(machine, _ended("/a/app", exit_code=1)),
        "held_sent_back": routemark.a_record_holding(machine, _ended(
            "/a/app", held={"at": ENDED}, review=_review("fail"))),
    }


# --- what leaves a machine: exactly as it was (his A of 2026-10-15) ------------------------------------


def test_the_summarys_failures_section_and_each_attempts_failed_flag_stay_as_they_were(machine):
    """The service's receiving schema refuses a key it does not know, so the summary keeps `failed_review`
    and counts a sent-back attempt as `failed`, as it did before the build. Pinned on today's values."""
    ids = _the_five(machine)
    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert document["failures"] == {
        "counted": 4,
        "attributed": 2,
        "failed_to_run": 1,
        "failed_review": 2,
        "failed_after_work": 1,
        "by_attribution": {"delegate": 0, "routemark": 0, "contract": 1, "environment": 1, "unattributed": 2},
        "share_routemark_or_contract": 0.5,
    }, document["failures"]
    flags = {attempt["run"]: (attempt["failed"], attempt["attribution"])
             for task in document["tasks"] for attempt in task["runs"]}
    assert flags == {
        ids["sent_back"]: (True, "contract"),
        ids["did_not_run"]: (True, "environment"),
        ids["merged"]: (False, None),
        ids["broke"]: (True, "unattributed"),
        ids["held_sent_back"]: (True, "unattributed"),
    }, flags


# --- the seven: a machine with every kind of task and attempt --------------------------------------------

P = "/Users/someone/work/app"


def _at(minute: int) -> str:
    return f"2026-10-15T10:{minute:02d}:00+00:00"


def _attempt(minute: int, **facts) -> dict:
    return {"project": P, "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
            "started": _at(minute), "ended": _at(minute + 1), "exit_code": 0, "session": "ses_1",
            "usage": {"input": 100, "output": 50}, "start_commit": START, **facts}


def _the_seven(machine) -> dict[str, str]:
    """Seven tasks over nine attempts: two merged at the first attempt (one with a credential finding cleared
    and a failed check accepted), one merged after a review sent it back (its review then waived), one merged
    after an attempt that did not run, one abandoned after it broke, one abandoned that never did work (set
    aside), and one in flight whose review sent it back."""
    ids: dict[str, str] = {}

    def keep(name, minute, account):
        ids[name] = routemark.a_record_holding(machine, account, called=f"20261015T10{minute:02d}00-aaaa{minute:02d}")

    keep("first", 1, _attempt(1, review=_review("pass"), merge=_a_merge(
        cleared=[{"number": 1, "kind": "api_key", "path": "x.env", "line": 1, "why": "a test value", "by": "Sam",
                  "tree": TREE}],
        accepted_checks=[{"check": 1, "command": "make test", "reason": "a flaky test", "at": _at(58)}])))
    keep("sent_back_then_merged", 3, _attempt(3, review=_review("fail"), **_attributed("delegate")))
    keep("merged_after_sent_back", 5, _attempt(5, after=ids["sent_back_then_merged"], review=_review("pass"),
                                               merge=_a_merge(waiver={"by": "Sam", "reason": "read it myself",
                                                                      "at": _at(58)})))
    keep("did_not_run", 7, _attempt(7, exit_code=1, session=None, usage=None, **_attributed("environment")))
    keep("merged_after_did_not_run", 9, _attempt(9, after=ids["did_not_run"], review=_review("pass"),
                                                 merge=_a_merge()))
    keep("broke", 11, _attempt(11, exit_code=1, abandoned={"at": _at(59)}, **_attributed("routemark")))
    keep("never_worked", 13, _attempt(13, session=None, usage=None, abandoned={"at": _at(59)}))
    keep("in_flight_sent_back", 15, _attempt(15, review=_review("fail")))
    keep("plain", 17, _attempt(17, review=_review("pass"), merge=_a_merge()))
    return ids


def _said(machine) -> list[str]:
    plain = routemark.report_said(machine)
    assert plain.returncode == 0, plain.stdout + plain.stderr
    return plain.stdout.splitlines()


# --- 1 A: a review that sent work back is not a failure ---------------------------------------------------


def test_a_sent_back_attempt_is_counted_apart_from_the_failures_in_report_json(machine):
    _the_five(machine)
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    failures, sent_back = told["failures"], told["sent_back"]
    assert {key: failures[key] for key in ("counted", "failed_to_run", "failed_after_work", "by_attribution")} == {
        "counted": 2, "failed_to_run": 1, "failed_after_work": 1,
        "by_attribution": {"delegate": 0, "routemark": 0, "contract": 0, "environment": 1, "unattributed": 1}}
    assert "failed_review" not in failures, "a sent-back attempt is still counted among the failures"
    assert {key: sent_back[key] for key in ("counted", "tasks", "tasks_merged", "by_attribution")} == {
        "counted": 2, "tasks": 2, "tasks_merged": 0,
        "by_attribution": {"delegate": 0, "routemark": 0, "contract": 1, "environment": 0, "unattributed": 1}}
    assert "review" in sent_back["definition"] and "not a failure" in sent_back["definition"]
    assert "sent back" in failures["definition"], "the failures' definition does not say where sent back went"


def test_the_track_record_keeps_the_sent_back_fact_per_model_apart_from_failures(machine):
    _the_five(machine)
    _, told = routemark.report(machine)
    [row] = told["track_record"]["by_delegate"]
    assert (row["attempts"], row["failed"], row["sent_back"]) == (5, 2, 2), row
    assert row["failed_by"] == {"delegate": 0, "routemark": 0, "contract": 0, "environment": 1, "unattributed": 1}
    assert row["sent_back_by"] == {"delegate": 0, "routemark": 0, "contract": 1, "environment": 0,
                                   "unattributed": 1}
    [line] = [line for line in _said(machine) if line.startswith("  opencode / fakeprovider / fake-model: ")]
    assert ("attempts (n=5): 2 failed (attributed to: the environment 1, unattributed 1), 2 sent back by review "
            "(attributed to: the task contract 1, unattributed 1)") in line, line


def test_discover_shows_the_sent_back_count_in_a_column_of_its_own(machine):
    _the_five(machine)
    done = routemark._run(machine, "discover")
    assert done.returncode == 0, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    headings = [line for line in lines if line.strip().startswith("harness ")]
    assert len(headings) == 1, done.stdout
    [heading] = headings
    # DELEG-4: the level is the fourth name, a column of its own, blank in this row (none was given).
    assert heading.split() == ["harness", "provider", "model", "effort", "tasks", "merged", "abandoned", "set", "aside",
                               "attempts", "failed", "sent", "back", "tokens", "moved"], heading
    [row] = [line for line in lines if line.startswith("  opencode  ")]
    assert row.split()[3:10] == ["1", "1", "0", "0", "5", "2", "2"], row
    assert any("sent back: the task contract 1, unattributed 1" in line for line in lines), done.stdout


def test_the_attribute_commands_help_names_an_attempt_sent_back_beside_a_failed_one(machine):
    done = routemark._run(machine, "--help")
    assert done.returncode == 0, done.stdout + done.stderr
    flat = " ".join(done.stdout.split())
    assert "whose failure a failed attempt was" not in flat, flat
    assert "say whose a failed attempt, or one its review sent back, was" in flat, flat
    assert "what the delegates used, and whose the failures and the work sent back were." in flat, flat


def test_attribute_accepts_a_sent_back_attempt_and_calls_it_sent_back_not_a_failure(machine):
    ids = _the_five(machine)
    done = routemark._run(machine, "attribute", "--run", ids["held_sent_back"], "delegate", "--reason",
                          "it skipped the test the contract named")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "the failure is attributed" not in done.stdout, done.stdout
    assert "sent back" in done.stdout, done.stdout


def test_attributes_next_step_names_an_attempt_sent_back_beside_a_failed_one_and_a_held_one(machine):
    """B6 (the fix pass, 2026-10-15): asked of a run that has nothing to attribute, `attribute` says what it does
    accept, and it accepts an attempt its review sent back as well. Words only: what it accepts is unchanged."""
    ids = _the_five(machine)
    done = routemark._run(machine, "attribute", "--run", ids["merged"], "delegate", "--reason", "it passed")
    assert done.returncode != 0, done.stdout + done.stderr
    flat = " ".join((done.stdout + done.stderr).split())
    assert ("Attribute a failed attempt, one its review sent back, or a held one to stop it with a reason. A run "
            "that passed, or one still being worked on, has nothing to blame.") in flat, flat


# --- 2 A: tasks first, the attempts lines beneath ------------------------------------------------------


def test_the_report_leads_with_tasks_and_the_attempts_lines_are_beneath(machine):
    _the_seven(machine)
    lines = _said(machine)
    top = next(n for n, line in enumerate(lines) if line.startswith("Delegated tasks:"))
    assert lines[top:top + 7] == [
        "Delegated tasks: 7: 2 merged at the first attempt, 2 merged after more than one, 2 abandoned (1 of them "
        "set aside: stopped, asked and not continued, or never ran), 1 in flight; 9 attempt(s) in all; 2.00 attempts "
        "per merged task.",
        "  Sent back by review: 2 attempt(s), in 2 task(s); 1 of those task(s) went on to merge.",
        "  Failures: 3 attempt(s): 2 that did not run, 1 that did work and then broke (an exit code other than 0, "
        "or a last call that ended in the harness's own error).",
        "  Attributed (the 5 that failed or were sent back): the delegate 1, Routemark 1, the task contract 0, "
        "the environment 1, unattributed 2.",
        "  Routemark's or the contract's, of all 9 delegated attempt(s): 1, or 11.1%. Target (charter): under "
        "10%. 2 not yet attributed.",
        "  Overrides at a merge: 1 credential finding(s) cleared, 1 review(s) waived, 1 failed check(s) "
        "accepted. Stated, not counted as defects, and outside the share.",
        "Your Controller's own cost of delegating per merged task: no figure: none of the 4 merged task(s) has one.",
    ], "\n".join(lines[top:top + 7])
    assert not [line for line in lines if line.startswith("Failures:")], "the old failures block is still said"


def test_report_json_counts_tasks_by_how_many_attempts_they_took(machine):
    _the_seven(machine)
    _, told = routemark.report(machine)
    delegated = told["delegated"]
    assert (delegated["merged"], delegated["merged_at_the_first_attempt"],
            delegated["merged_after_more_than_one"]) == (4, 2, 2), delegated
    assert told["sent_back"]["tasks_merged"] == 1


# --- 3 A: the share is over all delegated attempts ----------------------------------------------------


def test_the_share_is_over_all_delegated_attempts_with_the_count_not_yet_attributed_beside_it(machine):
    _the_seven(machine)
    _, told = routemark.report(machine)
    share = told["routemark_or_contract"]
    assert share == {"counted": 1, "attempts": told["delegated"]["attempts_total"], "share": 1 / 9,
                     "not_yet_attributed": 2, "target": "under 10%"}, share
    assert "share_routemark_or_contract" not in told["failures"]


def test_a_sent_back_attempt_put_down_to_the_contract_is_in_the_share(machine):
    _the_five(machine)
    _, told = routemark.report(machine)
    assert told["routemark_or_contract"]["counted"] == 1, "the sent-back attempt the contract caused is not in it"
    assert told["routemark_or_contract"]["share"] == 1 / 5


# --- the fix pass (A1, X1, B2): an attempt two tasks share is one attempt ------------------------------------


def _an_added_project(machine):
    machine.install_fake_harness()
    repo = machine.new_repo("project")
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _sent_back_by_its_review(machine, run_id):
    judged, judgement = routemark.judge(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, run_id, "fail", tree=judgement["tree"], blocking=("try again",))
    assert said.returncode == 0, said.stdout + said.stderr


def _merged(machine, run_id):
    judged, judgement = routemark.judge(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged, _ = routemark.merge(machine, run_id)
    assert merged.returncode == 0, merged.stdout + merged.stderr


def test_a_run_carried_on_again_after_its_continuation_was_abandoned_is_counted_once(machine):
    """A1, X1: X is sent back and put down to the contract; Y carries it on and is abandoned; Z carries X on
    again, as the `--after` gate's own words tell a user to, and merges. Two tasks, [X, Y] and [X, Z], share
    X: three attempts were delegated, not four, and one task holds the attempt sent back, not two. Built
    through the real delegation, review, abandonment and merge, with the fake harness."""
    repo = _an_added_project(machine)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    x = first["run"]
    _sent_back_by_its_review(machine, x)
    assert routemark.attribute(machine, x, "contract", "the contract named no test").returncode == 0
    done, second = routemark.delegate(machine, repo, after=x)
    assert done.returncode == 0, done.stdout + done.stderr
    dropped = routemark.abandon(machine, second["run"])
    assert dropped.returncode == 0, dropped.stdout + dropped.stderr
    done, third = routemark.delegate(machine, repo, after=x)
    assert done.returncode == 0, done.stdout + done.stderr
    _merged(machine, third["run"])

    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    delegated = told["delegated"]
    assert (delegated["chains_total"], delegated["merged"], delegated["abandoned"]) == (2, 1, 1), delegated
    assert delegated["attempts_total"] == 3, "an attempt two tasks share was counted twice"
    assert delegated["attempts_per_merged_task"] == "3.00", "an attempt two tasks share was counted twice"
    assert {key: told["routemark_or_contract"][key] for key in ("counted", "attempts", "share")} == {
        "counted": 1, "attempts": 3, "share": 1 / 3}, told["routemark_or_contract"]
    assert (told["sent_back"]["counted"], told["sent_back"]["tasks"], told["sent_back"]["tasks_merged"]) == (
        1, 1, 1), told["sent_back"]
    lines = _said(machine)
    assert any(line.startswith("Delegated tasks: 2: ") and line.endswith("; 3 attempt(s) in all; 3.00 attempts per merged task.")
               for line in lines), lines
    assert "  Sent back by review: 1 attempt(s), in 1 task(s); 1 of those task(s) went on to merge." in lines, lines
    assert any(line.startswith("  Routemark's or the contract's, of all 3 delegated attempt(s): 1, or 33.3%.")
               for line in lines), lines


def test_a_shared_attempt_sent_back_goes_to_the_newest_task_when_none_merged(machine):
    """Where no task holding it merged, an attempt two tasks share is placed in the newest of them: X sent
    back, Y after X abandoned, Z after X still in flight. One task holds the work sent back, and it has not
    merged."""
    repo = _an_added_project(machine)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    x = first["run"]
    _sent_back_by_its_review(machine, x)
    done, second = routemark.delegate(machine, repo, after=x)
    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.abandon(machine, second["run"]).returncode == 0
    done, third = routemark.delegate(machine, repo, after=x)
    assert done.returncode == 0, done.stdout + done.stderr

    _, told = routemark.report(machine)
    assert told["delegated"]["attempts_total"] == 3, told["delegated"]
    assert (told["sent_back"]["counted"], told["sent_back"]["tasks"], told["sent_back"]["tasks_merged"]) == (
        1, 1, 0), told["sent_back"]


def test_the_figures_numerator_is_published_and_counts_an_attempt_a_finished_task_shares_with_one_in_flight(machine):
    """The founder's 14 A of 2026-10-16 (finding P1): the report publishes the figure's numerator, the attempts
    of finished tasks by run id once, beside the figure, so the console prints the count the figure is made of.
    W merges; X is sent back, Y after X abandoned, Z after X still in flight. The finished tasks [W] and [X, Y]
    hold W, X and Y: three attempts over one merged task. Z alone is in flight, so the attempts in all are one
    more. Taking an in-flight task's attempts away from the attempts in all would leave two, as X is in both."""
    repo = _an_added_project(machine)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    w = first["run"]
    _merged(machine, w)
    done, second = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    x = second["run"]
    _sent_back_by_its_review(machine, x)
    done, third = routemark.delegate(machine, repo, after=x)
    assert done.returncode == 0, done.stdout + done.stderr
    y = third["run"]
    assert routemark.abandon(machine, y).returncode == 0
    done, _ = routemark.delegate(machine, repo, after=x)
    assert done.returncode == 0, done.stdout + done.stderr

    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    delegated = told["delegated"]
    assert (delegated["merged"], delegated["abandoned"], delegated["in_flight"]) == (1, 1, 1), delegated
    assert delegated["attempts_of_finished_tasks"] == len({w, x, y}) == 3, delegated
    assert delegated["attempts_total"] == delegated["attempts_of_finished_tasks"] + 1, delegated
    assert delegated["attempts_per_merged_task"] == "3.00", delegated
    keys = list(delegated)
    assert keys.index("attempts_of_finished_tasks") == keys.index("attempts_per_merged_task") + 1, keys


def test_the_shares_denominator_is_every_attempt_of_every_task_unreadable_ones_too(machine):
    """B2: X -> Y -> Z, Z merged, and Y's record since become unreadable. Z's own record names all three, so
    the share is over three attempts: the attempts in all, not the two records that can still be read."""
    repo = _an_added_project(machine)
    done, first = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    _sent_back_by_its_review(machine, first["run"])
    assert routemark.attribute(machine, first["run"], "contract", "the contract named no test").returncode == 0
    done, second = routemark.delegate(machine, repo, after=first["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    _sent_back_by_its_review(machine, second["run"])
    done, third = routemark.delegate(machine, repo, after=second["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    _merged(machine, third["run"])
    routemark.corrupt_record(machine, second["run"])

    _, told = routemark.report(machine)
    assert told["left_out"]["unreadable_records"] == 1
    readable = sum(row["attempts"] for row in told["track_record"]["by_delegate"])
    assert readable == 2, told["track_record"]
    assert told["routemark_or_contract"]["attempts"] == told["delegated"]["attempts_total"] == 3, (
        told["routemark_or_contract"], told["delegated"]["attempts_total"])
    assert told["routemark_or_contract"]["attempts"] > readable


def test_with_no_delegated_attempt_there_is_no_share_and_no_attempts_lines(machine):
    _, told = routemark.report(machine)
    assert told["routemark_or_contract"]["share"] is None and told["routemark_or_contract"]["attempts"] == 0
    assert told["delegated"]["attempts_per_merged_task"] is None
    assert told["delegated"]["attempts_of_finished_tasks"] == 0, told["delegated"]
    lines = _said(machine)
    top = next(n for n, line in enumerate(lines) if line.startswith("Delegated tasks:"))
    assert lines[top] == ("Delegated tasks: 0: 0 merged at the first attempt, 0 merged after more than one, "
                          "0 abandoned, 0 in flight; 0 attempt(s) in all."), lines[top]
    assert not lines[top + 1].startswith("  "), lines[top + 1]


# --- attempts per merged task (TEAM-3; the founder's answers 2, 4 and 9 of 2026-10-16) ----------------------


def test_attempts_per_merged_task_counts_the_attempts_of_finished_tasks_only(machine):
    """His 2: every attempt of the finished tasks, abandoned tasks' included, over the tasks that merged. The
    seven's in-flight task's attempt is not in it: 8 attempts over 4 merged tasks is 2.00, where all 9 would be
    2.25. The attempts in all are unchanged."""
    _the_seven(machine)
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    delegated = told["delegated"]
    assert delegated["attempts_total"] == 9, delegated
    assert delegated["attempts_per_merged_task"] == "2.00", "an in-flight task's attempt is in the figure"


def test_with_nothing_merged_the_figure_is_null_and_the_tasks_line_says_there_is_none_yet(machine):
    routemark.a_record_holding(machine, _attempt(11, exit_code=1, abandoned={"at": _at(59)}),
                               called="20261015T101100-aaaa11")
    done = routemark._run(machine, "report", "--json")
    assert done.returncode == 0, done.stdout + done.stderr
    assert '"attempts_per_merged_task": null' in done.stdout, done.stdout
    [line] = [line for line in _said(machine) if line.startswith("Delegated tasks:")]
    assert line == ("Delegated tasks: 1: 0 merged at the first attempt, 0 merged after more than one, 1 abandoned, "
                    "0 in flight; 1 attempt(s) in all; attempts per merged task: no figure yet, nothing has merged."
                    ), line


RATIOS = [(1, 40, "0.03"), (239, 83, "2.88"), (43, 11, "3.91"), (61, 14, "4.36"), (5, 2, "2.50"), (7, 8, "0.88"),
          (0, 3, "0.00"), (4, 0, None), (9, 8, "1.13")]


def test_the_readme_and_the_sites_command_table_name_attempts_per_merged_task():
    """The slice's words sheet, rows 18 and 19: the two walks of what the report prints name the figure."""
    readme = " ".join((REPO / "README.md").read_text().split())
    assert ("`routemark report` opens with the delegated tasks, and beneath them the attempts: those the review "
            "sent back, those that failed, and whose they were, and, at the end of the tasks line, attempts per "
            "merged task.") in readme
    site = (REPO / "site" / "docs.html").read_text()
    assert ("<tr><td><code>report</code></td><td>Your Controller's own cost of delegating per merged task, the baseline, attempts "
            "per merged task, what the delegates used, and whose the failures and the work sent back were.</td></tr>"
            ) in site


def test_the_figure_is_two_decimals_a_half_rounded_up_in_integer_arithmetic():
    """Section 2 of the slice's design: the same table in both repositories."""
    from routemark import report

    assert [report._ratio_said(attempts, merged) for attempts, merged, _ in RATIOS] == [
        said for _, _, said in RATIOS]


# --- 4 A: the overrides a merge record keeps, outside the share ---------------------------------------------


def test_the_overrides_a_merge_record_keeps_are_counted_and_change_nothing_in_the_share(machine):
    _the_seven(machine)
    _, told = routemark.report(machine)
    assert told["overrides"] == {"credential_findings_cleared": 1, "reviews_waived": 1,
                                 "failed_checks_accepted": 1}
    share = told["routemark_or_contract"]["counted"]
    routemark.a_record_holding(machine, _attempt(19, review=_review("fail"), merge=_a_merge(
        waiver={"by": "Sam", "reason": "read it myself", "at": _at(58)},
        cleared=[{"number": 1, "why": "a", "by": "Sam", "tree": TREE},
                 {"number": 2, "why": "b", "by": "Sam", "tree": TREE}],
        accepted_checks=[{"check": 1, "command": "x", "reason": "y", "at": _at(58)},
                         {"check": 2, "command": "x", "reason": "y", "at": _at(58)}])))
    _, told = routemark.report(machine)
    assert told["overrides"] == {"credential_findings_cleared": 3, "reviews_waived": 2,
                                 "failed_checks_accepted": 3}
    assert told["routemark_or_contract"]["counted"] == share, "an override was counted in the share"


def test_the_overrides_line_is_said_whenever_there_is_an_attempt_merged_or_not(machine):
    """D4 (the founder, 2026-10-15): the overrides line is said whenever there is an attempt, not only once a
    task merged. Review B (B3) found nothing held the old condition; this holds the new rule. With no attempt
    at all nothing is said beneath the tasks line (`test_with_no_delegated_attempt_...` below)."""
    routemark.a_record_holding(machine, _attempt(1, review=_review("fail")))
    _, told = routemark.report(machine)
    assert (told["delegated"]["merged"], told["delegated"]["attempts_total"]) == (0, 1), told["delegated"]
    assert ("  Overrides at a merge: 0 credential finding(s) cleared, 0 review(s) waived, 0 failed check(s) "
            "accepted. Stated, not counted as defects, and outside the share.") in _said(machine)


# --- the console's own documents read the same one reading -------------------------------------------------


def _the_console_attention(machine, monkeypatch) -> dict:
    from routemark import console

    monkeypatch.setenv("HOME", str(machine.user_home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    return console.attention()


def test_the_console_calls_no_sent_back_attempt_a_failure_and_its_counts_agree_with_the_report(machine, monkeypatch):
    """The attention document's `failed` and `failures_by_project` read the report's one reading, so the page's
    failures are the report's failures. An attempt sent back is said as that in the finished list, `sent_back`,
    with whose it was (X2 and B8, the fix pass of 2026-10-15): the page names the key it is sent."""
    ids = _the_five(machine)
    told = _the_console_attention(machine, monkeypatch)
    finished = {entry["run"]: entry for entry in told["finished"]}
    said = {name: (finished[ids[name]]["failed"], finished[ids[name]]["sent_back"], finished[ids[name]]["whose"])
            for name in ids}
    assert said == {
        "sent_back": (False, True, "contract"),
        "held_sent_back": (False, True, "unattributed"),
        "did_not_run": (True, False, "environment"),
        "broke": (True, False, "unattributed"),
        "merged": (False, False, None),
    }, said
    [row] = told["failures_by_project"]
    assert row["counted"] == 2 and {entry["run"] for entry in row["recent"]} == {ids["did_not_run"], ids["broke"]}
    _, report = routemark.report(machine)
    assert (row["counted"], row["by_attribution"]) == (report["failures"]["counted"],
                                                       report["failures"]["by_attribution"])


# --- stream 3: no requirement id in a printed line ---------------------------------------------------------


def test_no_requirement_id_is_in_the_reports_printed_lines(machine):
    import re

    _the_seven(machine)
    text = "\n".join(_said(machine))
    assert not re.findall(r"\b[A-Z]+-[0-9]+\b", text), re.findall(r"\b[A-Z]+-[0-9]+\b", text)
