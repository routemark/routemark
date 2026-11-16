"""Summary format 4 (M6): the readings taken where TEAM-1's words leave room, each pinned here.

The guarantees are in `tests/guarantees/test_team_1_format_4_guarantees.py` and the founder's locked test.
This file holds the edges: what a merge's facts say of a record that holds less than a merge writes
today, and which runs have a `waiting` line when something else is also true of them. Each reading is
in `docs/reviews/team-edition-m6/NOTES-PACKAGE.md` with its question. Records are written by hand, as an
older Routemark or an edited file would leave them; nobody here is real.
"""

from __future__ import annotations

import json

import pytest

from routemark import asks, organisations as orgs, state, summary
from test_organisations import AT, PERSON, a_question, connect, ended_attempt, local, task  # noqa: F401  (fixture)

TREE, START, MERGED, MOVED_TO, COMBINED = "3f" * 20, "a0" * 20, "c0" * 20, "b1" * 20, "d2" * 20
JUDGED = "2026-10-12T17:05:00+00:00"
PASSES, FAILS, COULD_NOT = ({"command": "true", "exit_code": 0}, {"command": "false", "exit_code": 1},
                            {"command": "nope", "exit_code": None, "could_not_run": "synthetic"})


def _rewritten(where, **facts):
    account = json.loads(where.read_text())
    for name, value in facts.items():
        if value is None:
            account.pop(name, None)
        else:
            account[name] = value
    where.write_text(json.dumps(account))
    return account


def _merged(local, merge=None, judgement=None, **more):
    """One merged task whose record is as a merge leaves it, less or more what the test says."""
    run, where = task(local)
    _rewritten(where, **{
        "abandoned": None, "start_commit": START,
        "judgement": {"tree": TREE, "judged": JUDGED, "checks": [PASSES], "hidden_checks": [], **(judgement or {})},
        "merge": {"commit": MERGED, "tree": TREE, "branch": "refs/heads/main", "at": AT, "accepted": [],
                  "accepted_checks": [], "waiver": None, "cleared": [], **(merge or {})}, **more})
    return run


def _the_merge(org="northwind"):
    [row] = summary.document(org)["tasks"]
    return row["merge"]


def _waiting(org="northwind"):
    return [(line["run"], line["waits_on"], line["since"]) for line in summary.document(org)["waiting"]]


# --- a task's three new keys --------------------------------------------------------------------------


def test_a_task_that_did_not_merge_has_no_merge_and_an_untold_controller_and_version_are_null(local):
    task(local)  # abandoned, and its record names no Controller and no version
    [row] = summary.document("northwind")["tasks"]
    assert (row["controller"], row["harness_version"], row["merge"]) == (None, None, None)


@pytest.mark.parametrize("told", ["", "   ", 7, ["claude-code"], {"name": "claude-code"}])
def test_a_controller_or_a_version_that_is_not_words_is_null(local, told):
    _, where = task(local)
    _rewritten(where, controller=told, version=told)
    [row] = summary.document("northwind")["tasks"]
    assert (row["controller"], row["harness_version"]) == (None, None)


def test_the_controller_is_the_first_runs_and_the_version_is_the_latest_attempts(local):
    first, where = task(local, finished=False)
    _rewritten(where, controller="claude-code", version="1.18.30", ended=AT, exit_code=0)
    later, after = task(local)
    _rewritten(after, after=first, controller="codex", version="1.18.35")
    [row] = summary.document("northwind")["tasks"]
    assert row["run"] == later and row["controller"] == "claude-code" and row["harness_version"] == "1.18.35", row


def test_the_merges_facts_on_a_branch_that_had_not_moved(local):
    _merged(local, judgement={"checks": [PASSES, FAILS], "hidden_checks": [COULD_NOT, PASSES]},
            merge={"accepted_checks": [{"check": 2, "command": "false", "reason": "synthetic", "at": AT},
                                       {"check": 3, "command": "nope", "reason": "synthetic", "at": AT}],
                   "waiver": {"by": "Sam", "reason": "synthetic", "at": "2026-10-12T17:30:00+00:00"},
                   "cleared": [{"number": 1, "why": "synthetic", "by": "Sam", "tree": TREE}, {"number": 2}]})
    assert _the_merge() == {
        "commit": MERGED, "on_top_of": START, "tree": TREE,
        "checks": [{"number": 1, "hidden": False, "head": "true", "result": "passed", "accepted": False},
                   {"number": 2, "hidden": False, "head": "false", "result": "did_not_pass", "accepted": True},
                   {"number": 3, "hidden": True, "head": None, "result": "could_not_run", "accepted": True},
                   {"number": 4, "hidden": True, "head": None, "result": "passed", "accepted": False}],
        "combined_checks_passed": None, "waived": "2026-10-12T17:30:00+00:00", "cleared": 2,
        "containment": None}


def test_after_a_move_the_tree_is_the_judged_one_and_the_combined_checks_are_the_catch_ups(local):
    caught = {"onto": MOVED_TO, "tree": COMBINED, "checks": [PASSES], "hidden_checks": [PASSES]}
    _merged(local, judgement={"checks": [FAILS], "caught_up": caught},
            merge={"tree": COMBINED, "merged_on_top_of": MOVED_TO})
    merge = _the_merge()
    assert (merge["on_top_of"], merge["tree"], merge["combined_checks_passed"]) == (MOVED_TO, TREE, True)
    # The checks listed are the judged result's, and none is accepted: after a move none needs to be.
    assert merge["checks"] == [{"number": 1, "hidden": False, "head": "false", "result": "did_not_pass",
                                "accepted": False}]


@pytest.mark.parametrize("checks", [[FAILS], [COULD_NOT], [PASSES, {"command": "x"}]])
def test_a_catch_up_whose_record_holds_a_check_that_did_not_pass_is_said_not_to_have_passed(local, checks):
    """No merge leaves such a record: one after a move lands only once every check passed. The reading is
    the one `merge.the_checks_that_did_not_pass` gives of any record."""
    _merged(local, judgement={"caught_up": {"onto": MOVED_TO, "tree": COMBINED, "checks": checks, "hidden_checks": []}},
            merge={"tree": COMBINED, "merged_on_top_of": MOVED_TO})
    assert _the_merge()["combined_checks_passed"] is False


@pytest.mark.parametrize("caught", [None, "not a catch-up", {"onto": MOVED_TO},
                                    {"onto": "e3" * 20, "tree": COMBINED, "checks": [PASSES]},
                                    {"onto": MOVED_TO, "tree": "f4" * 20, "checks": [PASSES]}])
def test_a_move_whose_own_catch_up_the_record_does_not_hold_says_null_of_the_combined_checks(local, caught):
    """A fact the record does not hold is null: a catch-up onto another commit, or of another tree, is not
    the one this merge landed, and its checks say nothing of what merged."""
    _merged(local, judgement={"caught_up": caught} if caught is not None else None,
            merge={"tree": COMBINED, "merged_on_top_of": MOVED_TO})
    merge = _the_merge()
    assert merge["combined_checks_passed"] is None and merge["on_top_of"] == MOVED_TO


def test_a_catch_up_left_on_the_record_by_a_merge_that_did_not_land_says_nothing_of_one_that_did_not_move(local):
    """The branch moved, a merge caught up and was stopped, the branch was put back, and the judged tree
    merged on the start commit: the record still holds the earlier catch-up, and the merge recorded no move."""
    _merged(local, judgement={"caught_up": {"onto": MOVED_TO, "tree": COMBINED, "checks": [FAILS], "hidden_checks": []}})
    merge = _the_merge()
    assert (merge["on_top_of"], merge["tree"], merge["combined_checks_passed"]) == (START, TREE, None)


def test_an_older_merges_record_holds_less_and_each_fact_it_lacks_is_absent(local):
    """Before `0.1.0b25` a merge kept no `accepted_checks`; a record can be older still."""
    run, where = task(local)
    _rewritten(where, abandoned=None, merge={"commit": MERGED, "tree": TREE, "at": AT})
    assert _the_merge() == {"commit": MERGED, "on_top_of": None, "tree": None, "checks": [],
                            "combined_checks_passed": None, "waived": None, "cleared": 0, "containment": None}
    _rewritten(where, start_commit=START, judgement={"tree": TREE, "judged": JUDGED, "checks": [FAILS]})
    assert _the_merge()["checks"] == [{"number": 1, "hidden": False, "head": "false", "result": "did_not_pass",
                                       "accepted": False}]
    assert (_the_merge()["on_top_of"], _the_merge()["tree"]) == (START, TREE)


@pytest.mark.parametrize("not_an_id", ["main", "c0ffee", "C0" * 20, "c0" * 20 + "\n", 7, None, ["c0" * 20],
                                       {"sha": "c0" * 20}, "refs/heads/main", "g0" * 20])
def test_an_id_that_is_not_a_git_object_id_is_null(local, not_an_id):
    _merged(local, merge={"commit": not_an_id, "merged_on_top_of": not_an_id}, judgement={"tree": not_an_id})
    merge = _the_merge()
    assert (merge["commit"], merge["on_top_of"], merge["tree"]) == (None, None, None)


def test_a_sixty_four_character_id_is_one(local):
    _merged(local, merge={"commit": "ab" * 32}, judgement={"tree": "cd" * 32}, start_commit="ef" * 32)
    merge = _the_merge()
    assert (merge["commit"], merge["on_top_of"], merge["tree"]) == ("ab" * 32, "ef" * 32, "cd" * 32)


@pytest.mark.parametrize("waiver", [{"by": "Sam", "reason": "synthetic"}, {"by": "Sam", "at": "yesterday"},
                                    {"at": "2026-10-12T17:30:00"}, {"at": 7}, "waived", ["at"]])
def test_a_waiver_whose_time_is_not_one_says_no_time(local, waiver):
    _merged(local, merge={"waiver": waiver})
    assert _the_merge()["waived"] is None


@pytest.mark.parametrize("held, said", [(None, 0), ("three", 0), ({"number": 1}, 0), ([], 0), ([{}, {}, {}], 3)])
def test_the_count_of_cleared_findings_is_of_the_list_the_merge_kept(local, held, said):
    _merged(local, merge={"cleared": held})
    assert _the_merge()["cleared"] == said


@pytest.mark.parametrize("merge", [{"accepted_checks": 7}, {"accepted_checks": [{"check": [1]}]}, "merged"])
def test_a_merge_record_of_a_shape_nobody_wrote_never_stops_the_document(local, merge):
    run, where = task(local)
    _rewritten(where, abandoned=None, judgement={"tree": TREE, "checks": [PASSES]},
               merge=merge if isinstance(merge, str) else {"commit": MERGED, "tree": TREE, "at": AT, **merge})
    [row] = summary.document("northwind")["tasks"]
    assert row["outcome"] == "merged"
    assert row["merge"] is None or row["merge"]["checks"] == [
        {"number": 1, "hidden": False, "head": "true", "result": "passed", "accepted": False}]


def test_a_merges_facts_carry_nothing_else_of_its_record(local):
    secret = "A-SENTENCE-NOTHING-ELSE-SAYS"
    # Format 5 sends a check's first word as its head (the founder's 3b of 2026-10-18): the rest never leaves.
    _merged(local, judgement={"checks": [{"command": f"run-it {secret}", "exit_code": 1, "output": secret}],
                              "changed": [secret], "credential_scan": {"complete": True, "hits": [], "unscanned": []}},
            merge={"accepted": [{"finding": 1, "text": secret, "reason": secret, "at": AT}],
                   "accepted_checks": [{"check": 1, "command": secret, "reason": secret, "at": AT}],
                   "waiver": {"by": secret, "reason": secret, "at": AT},
                   "cleared": [{"number": 1, "path": secret, "why": secret, "by": secret, "tree": TREE}],
                   "branch": secret, "another": secret})
    merge = _the_merge()
    assert secret not in json.dumps(summary.document("northwind")) and merge["cleared"] == 1 and merge["waived"] == AT
    assert merge["checks"] == [{"number": 1, "hidden": False, "head": "run-it", "result": "did_not_pass",
                                "accepted": True}]


# --- the `waiting` section ----------------------------------------------------------------------------


def _judged(local, **more):
    run, where = ended_attempt(local, judgement={"tree": TREE, "judged": JUDGED}, **more)
    return run, where


def test_a_review_of_exactly_the_judged_tree_ends_the_line_whatever_it_said(local):
    run, where = _judged(local)
    assert _waiting() == [(run, "review", JUDGED)]
    for verdict in ("pass", "pass-with-findings", "fail", "a word nobody wrote"):
        _rewritten(where, review={"verdict": verdict, "tree": TREE, "recorded": AT})
        assert _waiting() == [], verdict


def test_a_review_of_another_tree_is_no_verdict_on_this_one(local):
    """The result was captured again after its review: the judgement is of a tree nobody has reviewed."""
    run, where = _judged(local, review={"verdict": "pass", "tree": "e3" * 20, "recorded": AT})
    assert _waiting() == [(run, "review", JUDGED)]


def test_an_adversarial_review_is_not_the_verdict_a_run_waits_on(local):
    run, _ = _judged(local, adversarial_reviews=[{"verdict": "pass", "tree": TREE, "recorded": AT}])
    assert _waiting() == [(run, "review", JUDGED)]


def test_a_run_that_has_not_ended_and_is_judged_has_its_line(local):
    run, where = task(local, finished=False)
    _rewritten(where, judgement={"tree": TREE, "judged": JUDGED})
    assert _waiting() == [(run, "review", JUDGED)]
    assert summary.document("northwind")["attempts"] == [], "it has not ended, so its numbers have not gone"


@pytest.mark.parametrize("judged", [None, "yesterday", "2026-10-12T17:05:00", 1760288700, ["2026-10-12T17:05:00+00:00"]])
def test_a_judgement_whose_time_is_not_one_gives_no_line(local, judged):
    """A line is six facts and `since` is one of them: where the record's time is not a time with its
    offset there is no line, rather than one with a time nobody recorded."""
    _, where = ended_attempt(local, judgement={"tree": TREE, **({} if judged is None else {"judged": judged})})
    assert _waiting() == []


def test_what_else_is_true_of_a_judged_run_adds_no_line_and_takes_none_away(local):
    """Held at its budget, a credential finding open: neither is one of the two things a line says, so a
    run that is judged and has no verdict has its one line, and nothing more is said of it."""
    run, _ = _judged(local, held={"at": AT, "budget": 500, "step": 3},
                     credential_scan={"complete": True, "hits": [{"path": "x", "line": 1, "kind": "y"}], "unscanned": []})
    assert _waiting() == [(run, "review", JUDGED)]


def test_a_held_run_that_is_not_judged_has_no_line(local):
    ended_attempt(local, held={"at": AT, "budget": 500, "step": 3})
    assert _waiting() == []


def test_the_answer_line_is_since_the_oldest_question_still_open(local):
    run, _, first = a_question(local)
    folder = first.parent
    for number, text in (("2", "And the second?"), ("3", "And the third?")):
        (folder / number).mkdir()
        (folder / number / "question.txt").write_text(text + "\n")
    asked = {one["number"]: one["at"] for one in asks.questions_of(run, {})["questions"]}
    assert len(asked) == 3
    assert _waiting() == [(run, "answer", min(asked.values()))], "one line for the run, not one for each question"
    (first / "answer.txt").write_text("The first is answered.\n")
    assert _waiting() == [(run, "answer", min(asked[2], asked[3]))]
    for number in ("2", "3"):
        (folder / number / "answer.txt").write_text("Answered.\n")
    assert _waiting() == []


def test_a_question_file_that_holds_nothing_but_blanks_is_not_a_question_yet(local):
    """`asks.questions_of` says such a file is still being written, or a write that failed: there are no
    words to answer, so nothing waits on an answer."""
    run, _, first = a_question(local, text="   \n\t")
    assert asks.questions_of(run, {})["questions"][0].get("empty") is True
    assert _waiting() == []
    (first / "question.txt").write_text("Which ledger?\n")
    assert [line[:2] for line in _waiting()] == [(run, "answer")]


def test_a_run_judged_with_a_question_open_has_a_line_for_each(local):
    run, where, _ = a_question(local)
    _rewritten(where, ended=AT, exit_code=0, judgement={"tree": TREE, "judged": JUDGED})
    assert sorted(line[1] for line in _waiting()) == ["answer", "review"]
    assert {line[0] for line in _waiting()} == {run}


def test_a_question_on_the_record_alone_is_not_read(local):
    """The line is read from the ask folder as it stands now, never from the record: a run whose folder
    has gone has no question to answer there."""
    ended_attempt(local, questions=[{"number": 1, "at": AT, "question": "Which ledger?"}])
    assert _waiting() == []


def test_the_whole_machines_document_carries_every_line_and_an_organisations_only_its_own(local):
    ours, _ = _judged(local)
    theirs, _ = ended_attempt(local, org="southwind", judgement={"tree": TREE, "judged": JUDGED})
    assert {line[0] for line in _waiting(None)} == {ours, theirs}
    assert [line[0] for line in _waiting("northwind")] == [ours]
    assert [line[0] for line in _waiting("southwind")] == [theirs]
    assert _waiting("nobody") == []


def test_a_lines_person_is_the_one_recorded_for_this_organisation_and_no_other(local):
    person = {"id": PERSON, "name": "Sam", "claimed": False}
    run, where = _judged(local)
    _rewritten(where, person=person, person_org="northwind", controller="codex")
    [line] = summary.document("northwind")["waiting"]
    assert line == {"run": run, "project": "orders", "person": person, "controller": "codex",
                    "waits_on": "review", "since": JUDGED}
    assert list(line) == list(summary.WAITING_FACTS)
    file = local / "northwind" / "routemark.toml"
    file.write_text(file.read_text().replace('"northwind"', '"southwind"'))
    [line] = summary.document("southwind")["waiting"]
    assert line["person"] is None, "a person recorded for another organisation left for this one"
    assert summary.document()["waiting"][0]["person"] == person


def test_a_waiting_tasks_project_is_numbered_among_the_documents_own_projects(local):
    """As the attempts are (the founder's yes of 2026-10-12): a finished task at x/app and a run waiting
    at a/app, neither giving itself a name, are "app" and "app 2" in path order."""
    for folder in ("a", "x"):
        (local / folder / "app").mkdir(parents=True)
        (local / folder / "app" / "routemark.toml").write_text(
            'org = "northwind"\ncontainment = "open"\ndata_policy = "unrestricted"\n[checks]\ncommands = []\n')

    def a_run(folder, **facts):
        run, where = state.new_run(state.open_home())
        (where / "run.json").write_text(json.dumps({
            "run": run, "project": str(local / folder / "app"), "started": AT, "harness": "opencode",
            "provider": "synthetic", "model": "synthetic", **facts}))
        return run

    waiting = a_run("a", judgement={"tree": TREE, "judged": JUDGED})  # not ended: a waiting line and nothing else
    a_run("x", ended=AT, abandoned={"at": AT})
    document = summary.document("northwind")
    assert [(line["run"], line["project"]) for line in document["waiting"]] == [(waiting, "app")]
    assert [row["project"] for row in document["tasks"]] == ["app 2"]
    assert any("carry a number" in note for note in document["notes"])


def test_an_unfinished_task_still_contributes_no_task_row_and_no_total(local):
    task(local)
    before = summary.document("northwind")
    _, where = _judged(local)
    _rewritten(where, exit_code=1, attribution="delegate", attributed={"at": AT, "why": "synthetic"},
               review={"verdict": "pass", "tree": "e3" * 20, "harness": "opencode", "model": "synthetic", "recorded": AT})
    after = summary.document("northwind")
    kept = lambda document: {k: v for k, v in document.items() if k not in ("made", "attempts", "waiting")}
    assert kept(before) == kept(after), "something of an unfinished task is in a task row or a total"
    assert len(after["waiting"]) == 1 and len(after["attempts"]) == len(before["attempts"]) + 1


@pytest.mark.parametrize("judgement", [7, "judged", [], {"tree": ["x"], "judged": JUDGED}])
def test_a_judgement_of_a_shape_nobody_wrote_never_stops_the_document(local, judgement):
    ended_attempt(local, judgement=judgement)
    document = summary.document("northwind")
    assert all(set(line) == set(summary.WAITING_FACTS) for line in document["waiting"])


def test_the_sender_is_not_stopped_by_a_waiting_line(local, monkeypatch):
    from test_organisations import fake_upload
    run, _ = _judged(local)
    connect()
    uploads = fake_upload(monkeypatch)
    orgs.send("northwind")
    assert len(uploads) == 1 and [line["run"] for line in uploads[0]["waiting"]] == [run]
    assert orgs.delivery("northwind")["failure"] is None
