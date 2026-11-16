"""OBS-8: which runs are live on the same project, said before an attempt starts and in `runs`.

A fact worked out from the intended scopes the contracts name, never from what
the delegates touched; never a wait, never a stop. `progress.live_here` reads
the run records and says who is live, who started them, what merged meanwhile
and where the scopes overlap; `delegate` says it before anything is copied,
and `routemark runs` says it for every project with more than one live run.
"""

from __future__ import annotations

import json

from routemark import progress
from test_discover import machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)
from test_delegate import contract, go, ready  # noqa: F401  (fixtures/helpers)
from test_runs import a_run_id, write_record  # noqa: F401  (helpers)

PROJECT = "/somewhere/proj"
STARTED = "2026-09-19T10:10:00+00:00"


def a_live_record(run_id, project=PROJECT, started=STARTED, scope=None, **extra):
    """A record that reads as live on `project`: started, never ended, merged or abandoned."""
    account = {"run": run_id, "project": project, "harness": "opencode",
               "provider": "fakeprovider", "model": "fake-model", "started": started,
               "contract": {"task": "Do a thing.", "scope": scope if scope is not None else ["src"]}}
    account.update(extra)
    return account


# --- nothing live says nothing ------------------------------------------------


def test_nothing_kept_means_nothing_live(machine):
    told = progress.live_here(PROJECT, ["src"])
    assert told == {"project": PROJECT, "live": [], "merged": [], "merged_more": 0, "overlaps": [],
                    "between": []}
    assert progress.live_said(told) == []


def test_nothing_live_is_said_as_nothing(machine):
    write_record(machine, a_run_id("100000"), a_live_record(a_run_id("100000")))
    told = progress.live_here(PROJECT, ["src"], leave_out=[a_run_id("100000")])
    assert told["live"] == []
    assert progress.live_said(told) == []


# --- what counts as live ------------------------------------------------------


def test_one_live_run_is_listed_with_who_started_it_and_its_scope(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, controller="claude-code", scope=["src/app"]))
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["run"] == run_id
    assert one["controller"] == "claude-code"
    assert one["started"] == STARTED
    assert one["ended"] is None
    # No delegate process recorded, so whether it is working cannot be told.
    assert one["working"] == "cannot tell"
    assert one["scope"] == ["src/app"]
    assert one["scope_more"] == 0
    assert one["whole_project"] is False


def test_a_finished_but_unmerged_run_counts_as_live(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, ended="2026-09-19T11:00:00+00:00",
                                                session="ses_1"))  # it did work
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["run"] == run_id
    assert one["ended"] == "2026-09-19T11:00:00+00:00"
    assert one["working"] is None  # finished working; the result has not landed


def test_a_run_that_ended_having_done_no_work_is_not_live(machine):
    """It has no result to land. `diagnose.did_work` is the one answer: a session, a
    finished step or any usage makes an ended run live again; a run that has not ended
    is live whether or not it has done any work yet."""
    dead = a_run_id("100000")
    write_record(machine, dead, a_live_record(dead, ended="2026-09-19T11:00:00+00:00"))
    assert progress.live_here(PROJECT)["live"] == []
    worked = a_run_id("200000")
    write_record(machine, worked, a_live_record(worked, ended="2026-09-19T11:00:00+00:00",
                                                session="ses_1"))
    counted = a_run_id("300000")
    write_record(machine, counted, a_live_record(counted, ended="2026-09-19T11:00:00+00:00",
                                                 usage={"steps": 1}))
    going = a_run_id("400000")
    write_record(machine, going, a_live_record(going))  # no end, no work yet
    assert [one["run"] for one in progress.live_here(PROJECT)["live"]] == [worked, counted, going]


def test_merged_abandoned_direct_and_other_projects_are_not_live(machine):
    merged = a_run_id("100000")
    write_record(machine, merged, a_live_record(merged, merge={"at": "2026-09-19T12:00:00+00:00"}))
    abandoned = a_run_id("200000")
    write_record(machine, abandoned, a_live_record(abandoned, abandoned={"at": "2026-09-19T12:00:00+00:00"}))
    direct = a_run_id("300000")
    write_record(machine, direct, a_live_record(direct, direct={"controller": "claude-code"}))
    elsewhere = a_run_id("400000")
    write_record(machine, elsewhere, a_live_record(elsewhere, project="/somewhere/other"))
    no_start = a_run_id("500000")
    write_record(machine, no_start, {"run": no_start, "project": PROJECT})
    live = progress.live_here(PROJECT)["live"]
    assert live == [], live


def test_an_unreadable_record_is_skipped_and_never_raises(machine):
    good = a_run_id("100000")
    write_record(machine, good, a_live_record(good))
    write_record(machine, a_run_id("200000"), None)  # a directory with no run.json
    write_record(machine, a_run_id("300000"), None, raw="{ this is not json")
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["run"] == good


def test_a_record_that_parses_but_is_not_an_object_is_skipped(machine):
    good = a_run_id("100000")
    write_record(machine, good, a_live_record(good))
    for number, raw in enumerate(["[]", '"a string"', "42", "null"]):
        write_record(machine, a_run_id(f"20000{number}"), None, raw=raw)
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["run"] == good


# --- chains: a later attempt represents the earlier ones ----------------------


def test_a_run_carried_on_is_not_listed_and_the_continuation_names_the_first_controller(machine):
    first = a_run_id("100000")
    write_record(machine, first, a_live_record(first, controller="claude-code"))
    second = a_run_id("200000")
    write_record(machine, second, a_live_record(second, started="2026-09-20T10:10:00+00:00",
                                                after=first, copy_of=first))
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["run"] == second
    assert one["controller"] == "claude-code"  # read off the FIRST attempt, never the continuation


def test_a_chain_with_no_recorded_controller_says_not_recorded(machine):
    first = a_run_id("100000")
    write_record(machine, first, a_live_record(first))
    second = a_run_id("200000")
    write_record(machine, second, a_live_record(second, after=first, copy_of=first))
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["controller"] == "not recorded"


def test_a_run_whose_continuation_was_abandoned_and_reclaimed_is_live_again(ready):
    """Codex, round 1: A reviewed, carried on as B, then `routemark abandon --run B`. B's
    working area is taken back and `judge.gave_its_work_back(B)` says the work is A's again:
    A's result is still there to judge or merge. A later record naming A as its `after`
    hides A only while that attempt holds the work, the one rule the `--after` gate uses."""
    from routemark import merge
    from test_delegate import again, reviewed
    first = reviewed(ready)
    second, _ = again(ready, first)
    merge.abandon(second["run"], say=lambda _: None)
    told = progress.live_here(first["project"])
    assert [one["run"] for one in told["live"]] == [first["run"]], told
    assert told["live"][0]["working"] is None  # finished working, not yet merged or abandoned


def test_a_continuation_that_ended_having_done_no_work_leaves_the_chain_live(ready):
    """A did work and was reviewed; its continuation B ended at once having done nothing
    (the provider refused it). B is not live, because it has no result of its own; A is no
    longer hidden behind it, because an attempt that did no work does not stand for its
    chain. The chain's result is A's, and A is what is said: finished, not yet merged or
    abandoned. `diagnose.did_work` is the one answer for both."""
    from routemark import diagnose
    from test_delegate import again, fake_conf, record_of, reviewed
    machine, _ = ready
    first = reviewed(ready)
    fake_conf(machine, fail="not-logged-in")
    second, _ = again(ready, first)
    assert second["ended"] and not diagnose.did_work(record_of(machine, second["run"])), second
    assert diagnose.did_work(record_of(machine, first["run"]))
    told = progress.live_here(first["project"])
    assert [one["run"] for one in told["live"]] == [first["run"]], told
    lines = progress.live_said(told)
    assert any(first["run"] in line and "finished working, not yet merged or abandoned" in line
               for line in lines), lines
    assert not any(second["run"] in line for line in lines), lines


def test_a_chain_of_records_of_an_odd_shape_never_raises_from_live_here(machine):
    """Asking whether a later attempt gave the work back follows its `resumed_as` through the
    records. One of a shape nobody wrote is read as "it did not", never as a raise: nothing in
    `live_here` raises for a record that will not read."""
    first = a_run_id("100000")
    write_record(machine, first, a_live_record(first))
    second = a_run_id("200000")
    write_record(machine, second, a_live_record(second, after=first, copy_of=first,
                                                abandoned={"at": STARTED}, reclaimed={"at": STARTED},
                                                resumed_as=["not", "hashable"]))
    assert progress.live_here(PROJECT)["live"] == []  # neither said: the later one is abandoned


def test_leave_out_excludes_the_run_being_started_and_its_chain(machine):
    mine = a_run_id("100000")
    write_record(machine, mine, a_live_record(mine))
    assert progress.live_here(PROJECT, leave_out=[mine])["live"] == []
    chain_mate = a_run_id("200000")
    write_record(machine, chain_mate, a_live_record(chain_mate, copy_of=mine))
    assert progress.live_here(PROJECT, leave_out=[mine])["live"] == []


# --- overlaps, worked out from the contracts ----------------------------------


def test_an_exact_overlap_and_an_under_the_other_one_report_the_deeper_path(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, scope=["./src/", "docs", "src/app/deep.py"]))
    told = progress.live_here(PROJECT, ["src", "notes"])
    (overlap,) = told["overlaps"]
    assert overlap["run"] == run_id
    assert overlap["whole_project"] is False
    # "src" == "src" (normalised), and "src/app/deep.py" is under "src": the deeper path is reported.
    assert overlap["paths"] == ["src", "src/app/deep.py"]
    assert overlap["paths_more"] == 0


def test_an_empty_scope_on_the_live_run_overlaps_everything(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, scope=[]))
    told = progress.live_here(PROJECT, ["src"])
    (one,) = told["live"]
    assert one["whole_project"] is True
    (overlap,) = told["overlaps"]
    assert overlap == {"run": run_id, "whole_project": True, "paths": [], "paths_more": 0}


def test_an_empty_scope_on_this_task_overlaps_every_live_run(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, scope=["src"]))
    (overlap,) = progress.live_here(PROJECT, [])["overlaps"]
    assert overlap == {"run": run_id, "whole_project": True, "paths": [], "paths_more": 0}


def test_no_scope_given_means_no_overlaps_are_worked_out(machine):
    write_record(machine, a_run_id("100000"), a_live_record(a_run_id("100000")))
    assert progress.live_here(PROJECT)["overlaps"] == []


def test_disjoint_scopes_do_not_overlap(machine):
    write_record(machine, a_run_id("100000"), a_live_record(a_run_id("100000"), scope=["docs"]))
    assert progress.live_here(PROJECT, ["src"])["overlaps"] == []


def test_live_runs_overlapping_each_other_are_named_once_per_pair(machine):
    first = a_run_id("100000")
    write_record(machine, first, a_live_record(first, scope=["src/app"]))
    second = a_run_id("200000")
    write_record(machine, second, a_live_record(second, started="2026-09-20T10:10:00+00:00",
                                                scope=["src"]))
    third = a_run_id("300000")
    write_record(machine, third, a_live_record(third, started="2026-09-21T10:10:00+00:00",
                                               scope=["docs"]))
    (pair,) = progress.live_here(PROJECT)["between"]
    assert pair == {"runs": [first, second], "whole_project": False, "paths": ["src/app"],
                    "paths_more": 0}


# --- what merged meanwhile ----------------------------------------------------


def test_a_merge_after_the_oldest_live_run_started_is_said_and_an_earlier_one_is_not(machine):
    live = a_run_id("100000")
    write_record(machine, live, a_live_record(live, started="2026-09-20T10:00:00+00:00"))
    landed_late = a_run_id("200000")
    write_record(machine, landed_late, a_live_record(
        landed_late, started="2026-09-19T10:00:00+00:00", controller="codex",
        merge={"at": "2026-09-21T10:00:00+00:00"}))  # merged while `live` was in flight
    landed_early = a_run_id("300000")
    write_record(machine, landed_early, a_live_record(
        landed_early, started="2026-09-18T10:00:00+00:00",
        merge={"at": "2026-09-19T10:00:00+00:00"}))  # merged before `live` started
    (one,) = progress.live_here(PROJECT)["merged"]
    assert one == {"run": landed_late, "controller": "codex", "merged": "2026-09-21T10:00:00+00:00"}


def test_no_merges_are_said_when_nothing_is_live(machine):
    landed = a_run_id("100000")
    write_record(machine, landed, a_live_record(landed, merge={"at": "2026-09-21T10:00:00+00:00"}))
    told = progress.live_here(PROJECT)
    assert told["merged"] == []  # the list answers "what changed under the live runs"


def test_a_merge_with_no_readable_time_is_included_with_none(machine):
    write_record(machine, a_run_id("100000"), a_live_record(a_run_id("100000")))
    landed = a_run_id("200000")
    write_record(machine, landed, a_live_record(landed, merge={"commit": "c0ffee"}))  # no `at`
    (one,) = progress.live_here(PROJECT)["merged"]
    assert one["run"] == landed
    assert one["merged"] is None


# --- redaction and caps -------------------------------------------------------


def test_a_credential_shaped_scope_entry_and_controller_never_appear(machine):
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here so no literal sits in the repository
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, controller=key, scope=[key]))
    told = progress.live_here(PROJECT, [key])
    assert key not in json.dumps(told)
    assert key not in "\n".join(progress.live_said(told))
    assert "[removed]" in json.dumps(told)


def test_every_control_character_in_record_text_is_said_as_a_visible_escape(machine):
    """What OBS-8 prints off a record is data. After redaction, every control character in
    it -- a line feed, a carriage return, a tab, an escape that a terminal acts on, DEL --
    is said as a visible escape, so no record can print a line, or a colour, that reads as
    Routemark's own. The project, the Controller, the times, the scope and the overlap
    paths, in `delegate`'s lines and in `runs`'s section alike."""
    from routemark import runs
    project = "/somewhere/pro\nj"
    controls = "\r\t\x1b[31m\x7f\x00"
    first = a_run_id("100000")
    write_record(machine, first, a_live_record(
        first, project=project, controller="codex" + controls, started=STARTED + "\n",
        scope=["src/a\nb" + controls]))
    second = a_run_id("200000")
    write_record(machine, second, a_live_record(
        second, project=project, started="2026-09-20T10:10:00+00:00", scope=["src"]))
    landed = a_run_id("300000")
    write_record(machine, landed, a_live_record(landed, project=project,
                                                merge={"at": "2026-09-21T10:00:00+00:00\n"}))
    told = progress.live_here(project, ["src"])
    said = progress.live_said(told)
    (together,) = runs.live_together()
    said += runs.said([], [], [together])
    control = [chr(number) for number in range(32)] + ["\x7f"]
    assert not [line for line in said if any(char in line for char in control)], said
    text = "\n".join(said)
    assert "codex\\r\\t\\x1b[31m\\x7f\\x00" in text, text  # visible, not dropped
    assert "src/a\\nb" in text and "/somewhere/pro\\nj" in text, text


def test_scope_is_capped_at_five_and_the_rest_counted(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(
        run_id, scope=["a", "b", "c", "d", "e", "f", "g"]))
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["scope"] == ["a", "b", "c", "d", "e"]
    assert one["scope_more"] == 2


def test_the_merges_are_capped_like_the_scopes_and_the_rest_counted(machine):
    """A run that did work and was never merged or abandoned stays live, and every merge
    since it started would otherwise be printed to every delegation, one line each."""
    live = a_run_id("000001")
    write_record(machine, live, a_live_record(live, ended="2026-09-19T11:00:00+00:00", session="ses_1"))
    for number in range(7):
        landed = a_run_id(f"{number + 16:06x}")
        write_record(machine, landed, a_live_record(landed, merge={"at": f"2026-09-20T1{number}:00:00+00:00"}))
    told = progress.live_here(PROJECT)
    assert [one["merged"] for one in told["merged"]] == [f"2026-09-20T1{number}:00:00+00:00"
                                                        for number in range(5)]  # the oldest first
    assert told["merged_more"] == 2
    lines = progress.live_said(told)
    assert len([line for line in lines if ", merged at " in line]) == 5
    assert "And 2 more merged." in lines, lines
    from routemark import runs
    write_record(machine, a_run_id("0000ff"), a_live_record(a_run_id("0000ff"), session="ses_2"))
    (together,) = runs.live_together()
    assert "  And 2 more merged." in runs.said([], [], [together])


def test_a_long_controller_name_is_cut(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, controller="c" * 200))
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["controller"] == "c" * 120


def test_overlap_paths_are_capped_and_the_overlaps_use_the_full_scope(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(
        run_id, scope=["src/a", "src/b", "src/c", "src/d", "src/e", "src/f"]))
    (overlap,) = progress.live_here(PROJECT, ["src"])["overlaps"]
    assert overlap["paths"] == ["src/a", "src/b", "src/c", "src/d", "src/e"]
    assert overlap["paths_more"] == 1  # the sixth overlap still counted: capped only in what is returned


def test_an_entry_that_normalises_to_the_whole_project_marks_the_run_whole(machine):
    """A scope of ["./"] is not empty, but it IS the whole project: the entry and the
    overlap working must agree, so `whole_project` is read the same way in both."""
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, scope=["./"]))
    (one,) = progress.live_here(PROJECT)["live"]
    assert one["whole_project"] is True


# --- the said lines -----------------------------------------------------------


def test_a_run_with_no_end_is_said_as_not_ended_with_its_process_answer(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id))  # no process recorded: cannot tell
    lines = progress.live_said(progress.live_here(PROJECT))
    assert any("has not ended; whether its process is alive cannot be told" in line
               for line in lines), lines
    assert not any("still working" in line for line in lines), lines


def test_a_finished_run_is_said_as_finished_working(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, ended="2026-09-19T11:00:00+00:00",
                                                session="ses_1"))
    lines = progress.live_said(progress.live_here(PROJECT))
    assert any("finished working, not yet merged or abandoned" in line for line in lines), lines


def test_the_overlap_line_names_which_side_is_the_whole_project(machine):
    live_whole = a_run_id("100000")
    write_record(machine, live_whole, a_live_record(live_whole, scope=[]))
    lines = progress.live_said(progress.live_here(PROJECT, ["src"]))
    assert any(f"Run {live_whole}'s intended scope is the whole project" in line for line in lines), lines


def test_this_tasks_whole_project_scope_is_named_as_this_tasks(machine):
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id, scope=["src"]))
    lines = progress.live_said(progress.live_here(PROJECT, []))
    assert any("This task's intended scope is the whole project" in line and run_id in line
               for line in lines), lines


def test_the_merges_have_a_lead_in_line(machine):
    write_record(machine, a_run_id("100000"), a_live_record(a_run_id("100000")))
    landed = a_run_id("200000")
    write_record(machine, landed, a_live_record(landed, merge={"at": "2026-09-21T10:00:00+00:00"}))
    lines = progress.live_said(progress.live_here(PROJECT))
    lead = next((number for number, line in enumerate(lines) if line.startswith("Merged")), None)
    merge = next(number for number, line in enumerate(lines) if ", merged at " in line)
    assert lead is not None and lead < merge, lines


# --- said at delegate time, before anything is copied -------------------------


def test_a_quiet_project_says_nothing_at_delegate_time(ready):
    account, said = go(ready)
    assert account["ended"]  # the run itself still ends normally
    assert not any(line.startswith("Also live on this project") for line in said), said


def test_a_live_run_on_the_project_is_said_before_the_task_is_handed_over(ready):
    machine, repo = ready
    other = a_run_id("100000")
    write_record(machine, other, a_live_record(other, project=str(repo.resolve()),
                                               controller="codex", scope=["src"]))
    account, said = go(ready, task=contract(machine, 'task = "Write a greeting."\nscope = ["src/app"]\n'))
    assert account["ended"], "the run must still end normally: the fact changes nothing about it"
    first = next(number for number, line in enumerate(said)
                 if line.startswith("Also live on this project"))
    handing = next(number for number, line in enumerate(said) if line.startswith("Handing the task"))
    assert first < handing, said
    block = "\n".join(said[first:handing])
    assert other in block and "codex" in block  # which run, and who started it
    assert "src/app" in block  # where this task's intended scope overlaps theirs


# --- in `routemark runs`: every project with more than one live run -----------


def two_live_on_a_project(machine):
    first = a_run_id("100000")
    write_record(machine, first, a_live_record(first, controller="codex", scope=["src/app"]))
    second = a_run_id("200000")
    write_record(machine, second, a_live_record(second, started="2026-09-20T10:10:00+00:00",
                                                scope=["src"]))
    return first, second


def test_live_together_keeps_only_projects_with_more_than_one_live_run(machine):
    first, second = two_live_on_a_project(machine)
    alone = a_run_id("300000")
    write_record(machine, alone, a_live_record(alone, project="/somewhere/other"))
    from routemark import runs
    (one,) = runs.live_together()
    assert one["project"] == PROJECT
    assert [run["run"] for run in one["live"]] == [first, second]
    assert one["between"][0]["paths"] == ["src/app"]


def test_runs_json_carries_live_together(machine, capsys):
    from routemark import cli
    first, second = two_live_on_a_project(machine)
    assert cli.main(["runs", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    (one,) = document["live_together"]
    assert [run["run"] for run in one["live"]] == [first, second]


def test_runs_says_the_section_even_when_nothing_is_still_going(machine, capsys):
    from routemark import cli
    first = a_run_id("100000")
    write_record(machine, first, a_live_record(first, ended="2026-09-19T11:00:00+00:00",
                                               controller="codex", scope=["src"], session="ses_1"))
    second = a_run_id("200000")
    write_record(machine, second, a_live_record(second, ended="2026-09-19T12:00:00+00:00",
                                                started="2026-09-19T10:30:00+00:00", scope=["src"],
                                                session="ses_2"))
    landed = a_run_id("300000")
    write_record(machine, landed, a_live_record(landed, merge={"at": "2026-09-21T10:00:00+00:00"}))
    assert cli.main(["runs"]) == 0
    out = capsys.readouterr().out
    # Both finished working, so the ordinary listing is empty; the section still prints, and
    # the listing never opens by saying nothing is going and then names two live runs.
    assert "Nothing Routemark started is still going." not in out, out
    assert "worked out from the intended scopes the contracts name, not from what the delegates " \
           "have touched" in out
    assert PROJECT in out
    assert first in out and second in out
    assert landed in out and "merged at 2026-09-21T10:00:00+00:00" in out
    assert "src" in out  # the pair whose intended scopes overlap, with the path


# --- never a stop: what cannot be worked out is said, and the command carries on ---


def test_delegate_says_so_and_carries_on_when_what_is_live_cannot_be_worked_out(ready, monkeypatch):
    """OBS-8 is a fact, never a stop. Whatever goes wrong while working out what else
    is live, the delegation carries on exactly as before, and says in one line that it
    could not tell -- never silent, never a traceback."""
    def breaks(*_, **__):
        raise RuntimeError("anything at all")
    monkeypatch.setattr(progress, "live_here", breaks)
    account, said = go(ready)
    assert account["ended"] and account["exit_code"] == 0, said
    (line,) = [line for line in said if "could not work out what else is live" in line]
    assert "RuntimeError" in line and "anything at all" not in line, line


def test_runs_says_so_and_still_lists_when_what_is_live_cannot_be_worked_out(machine, monkeypatch, capsys):
    from routemark import cli
    run_id = a_run_id("100000")
    write_record(machine, run_id, a_live_record(run_id))

    def breaks(*_, **__):
        raise RuntimeError("anything at all")
    monkeypatch.setattr(progress, "live_here", breaks)
    assert cli.main(["runs"]) == 0
    out = capsys.readouterr().out
    assert run_id in out
    assert "could not work out what else is live" in out and "RuntimeError" in out, out

    assert cli.main(["runs", "--json"]) == 0
    captured = capsys.readouterr()
    document = json.loads(captured.out)
    assert [run["run"] for run in document["runs"]] == [run_id]
    assert document["live_together"] is None  # not known, which is not the same as none
    assert "could not work out what else is live" in captured.err


def test_only_unreadable_runs_are_said_as_they_were_before_obs8(machine):
    """OBS-8 adds a section; it does not change what `runs` says about records it cannot read."""
    from routemark import runs
    unreadable = [a_run_id("100000")]
    assert runs.said([], unreadable, []) == [
        "",
        "1 run(s) Routemark has but could not read (an older record, or one that will not parse):",
        f"  {unreadable[0]}"]


# --- the caveat goes with the fact, every time --------------------------------


def test_the_delegate_time_line_says_it_is_worked_out_from_the_contracts(ready):
    """OBS-8's own words: the overlap is worked out from the contracts, "and said to be"."""
    machine, repo = ready
    other = a_run_id("100000")
    write_record(machine, other, a_live_record(other, project=str(repo.resolve()), scope=["src"]))
    _, said = go(ready, task=contract(machine, 'task = "Write a greeting."\nscope = ["src/app"]\n'))
    assert any("worked out from the intended scopes the contracts name, not from what the "
               "delegates have touched" in line for line in said), said


# --- the loop skill reads an empty scope the way OBS-8 and the judge do -------


def test_the_loop_skill_says_a_contract_with_no_scope_claims_the_whole_project():
    """Codex 2, round 1: section 5d said a contract with no `scope` "claims nothing". The
    judge (`judge._outside`) and OBS-8 both read an empty scope as the whole project, so its
    overlap with every other live run is said (the tests above)."""
    from pathlib import Path
    import routemark
    loop = Path(routemark.__file__).parent / "shipped" / "routemark"
    core = " ".join((loop / "SKILL.md").read_text().split())
    text = " ".join((loop / "REFERENCE.md").read_text().split())  # F3: section 5d moved
    assert "claims nothing" not in core and "claims nothing" not in text
    assert "A contract with no `scope` claims the whole project" in text
