"""F4 and F10 of the 0.1.0b6 trial: what is waiting for a decision, in `routemark runs` and the console.

A run that finished, was judged and was never reviewed, merged or abandoned was invisible on the
command line: `runs` said nothing was going, and only the console listed it, under "Waiting on
you", without `abandon` as a way out. `runs` now lists it under "Waiting for a decision" from the
same builder the console uses, with three filled-in commands.
"""

from __future__ import annotations

import json

from routemark import cli, console

from test_console import TREE, delegated, ended, judged, plant, review, rid  # noqa: F401  (helpers)
from test_console_page import node_view  # noqa: F401
from test_discover import machine  # noqa: F401  (fixtures)


def listed(capsys) -> tuple[str, dict]:
    assert cli.main(["runs"]) == 0
    text = capsys.readouterr().out
    assert cli.main(["runs", "--json"]) == 0
    return text, json.loads(capsys.readouterr().out)


# --- F4 + F10: waiting for a decision ------------------------------------------------------


def commands_for(run_id: str) -> dict:
    return {
        "controller_command": (f'routemark verdict --run {run_id} "$VERDICT" --harness "$REVIEWER_HARNESS" '
                               f'--model "$REVIEWER_MODEL" --tree {TREE}'),
        "waiver_command": (f'routemark merge --run {run_id} --waive-review --waived-by "$YOUR_NAME" '
                           '--reason "$WHY"'),
        "abandon_command": f"routemark abandon --run {run_id}",
    }


def test_a_judged_run_nobody_reviewed_is_waiting_for_a_decision(machine, capsys):
    run_id = rid(1)
    plant(run_id, judged())
    text, document = listed(capsys)
    assert document["runs"] == [], "a run that ended is not among the live ones"
    (entry,) = document["waiting_for_a_decision"]
    assert entry["run"] == run_id
    assert entry["project"] == "/Users/me/proj"
    assert entry["judged"] == "2026-09-24T19:20:00+00:00"
    assert entry["fact"] == "no review"
    for key, command in commands_for(run_id).items():
        assert entry[key] == command
    assert "Nothing Routemark started is still going." in text
    assert "Waiting for a decision" in text
    assert text.index("Nothing Routemark started is still going.") < text.index("Waiting for a decision")
    assert run_id in text
    for command in commands_for(run_id).values():
        assert command in text
    assert "no review" in text.lower()


def test_a_judged_run_whose_review_said_fail_is_waiting_too(machine, capsys):
    run_id = rid(1)
    plant(run_id, judged(review=review("fail")))
    text, document = listed(capsys)
    (entry,) = document["waiting_for_a_decision"]
    assert entry["run"] == run_id and entry["fact"] == "fail"
    assert entry["abandon_command"] == f"routemark abandon --run {run_id}"
    assert "review said fail" in text


def test_a_merged_or_abandoned_run_is_not_waiting(machine, capsys):
    """A passed run and one that ended never judged ARE waiting now (the founder, 2026-10-04):
    `tests/test_open_runs.py`."""
    plant(rid(1), judged(merge={"at": "2026-09-24T20:40:00+00:00", "commit": "c" * 40}))
    plant(rid(2), judged(abandoned={"at": "2026-09-24T20:50:00+00:00"}))
    plant(rid(3), ended(abandoned={"at": "2026-09-24T20:50:00+00:00"}))
    text, document = listed(capsys)
    assert document["waiting_for_a_decision"] == []
    assert "Waiting for a decision" not in text, "never an empty heading"


def test_the_console_item_carries_the_abandon_command(machine):
    run_id = rid(1)
    plant(run_id, judged())
    (entry,) = console.attention()["review"]
    assert entry["abandon_command"] == f"routemark abandon --run {run_id}"
    assert console._runs_document()["waiting_for_a_decision"] == [entry]


def test_the_page_offers_abandon_as_a_third_command():
    out = node_view("""
const a2 = JSON.parse(JSON.stringify(attention));
a2.review = [{run: "r1", project: "/p", judged: "2026-09-24T19:20:00+00:00", tree: "3f", fact: "no review",
              recorded: null, controller_command: "routemark verdict --run r1",
              waiver_command: "routemark merge --run r1 --waive-review",
              abandon_command: "routemark abandon --run r1"}];
const v = mod.view({runs, attention: a2, report, disk}, null, NOW, {route: "#waiting-review~r1"});
emit([v.page.detail.commands]);
""")
    (commands,) = out
    assert [command["text"] for command in commands] == [
        "routemark verdict --run r1", "routemark merge --run r1 --waive-review", "routemark abandon --run r1"]
    assert commands[2]["whose"] == "controller"
    assert commands[2]["label"] == "The Controller's: let it go"


def test_a_run_that_is_both_live_and_waiting_says_so_in_its_live_block(machine, capsys):
    """Review of F4: `judge` needs no `ended`, so a judged run with no end (a hard-killed one, say) is
    listed as live AND as waiting. Both are facts; the live block says the other listing is there."""
    from test_console import START, delegated
    run_id = rid(41)
    plant(run_id, delegated(judgement={"tree": TREE, "start_commit": START, "judged": "2026-09-24T19:20:00+00:00",
                                       "credential_scan": {"complete": True, "hits": [], "unscanned": []}},
                            start_commit=START))
    out, document = listed(capsys)
    assert [entry["run"] for entry in document["waiting_for_a_decision"]] == [run_id]
    assert [run["run"] for run in document["runs"]] == [run_id]
    live_block = out.split("\nWaiting for a decision:")[0]
    assert "It was judged, and is also listed under Waiting for a decision below." in live_block, out


# --- ROU-199: a run whose review said fail (the founder's yes to the words sheet, 2026-10-24) ----------
#
# "Lead with carry on and abandon, the verdict command as a correction, and the merged-since fact", abandon
# second. One builder, `runs._waits_on`, and the sentences `runs.decision_said` makes from its entry.

from routemark import progress, runs, stop  # noqa: E402

NEW_KEYS = ("after_command", "merged_since", "merged_since_more")
ABSENT = "absent from the entry"
CARRY_ON_BLANKS = ("$INSTRUCTION_FILE stands for a file holding your new instruction as plain text, and goes in "
                   "place of the variable.")
VERDICT_BLANKS = ("  $VERDICT stands for pass, pass-with-findings or fail, and $REVIEWER_HARNESS and "
                  "$REVIEWER_MODEL for the harness the review ran in and the model that reviewed, which "
                  "Routemark cannot know. Each goes in place of its variable.")
WAIVER_BLANKS = ("  $YOUR_NAME stands for your own name, and $WHY for your reason for merging it without "
                 "a review. Each goes in place of its variable.")


# Seven merge times after 19:20 on the judged day, oldest first.
LATER = ["2026-09-24T20:05:00+00:00", "2026-09-24T21:05:00+00:00", "2026-09-24T22:05:00+00:00",
         "2026-09-24T23:05:00+00:00", "2026-09-25T00:05:00+00:00", "2026-09-25T01:05:00+00:00",
         "2026-09-25T02:05:00+00:00"]


def _merged(at: str | None, project="/Users/me/proj", **facts) -> dict:
    return judged(project=project, merge={"at": at, "commit": "c" * 40}, **facts)


def _the_record(run_id: str) -> dict:
    from routemark import judge

    return judge._read(run_id)[1]


def test_a_fail_entry_carries_the_carry_on_line_and_what_merged_on_its_project_since_it_was_judged(machine):
    failed = rid(1)
    plant(failed, judged(review=review("fail")))                                   # judged 19:20
    plant(rid(2), _merged("2026-09-24T20:40:00+00:00", controller="Sam's Controller"))  # after: said
    plant(rid(3), _merged("2026-09-24T19:00:00+00:00"))                             # before: not said
    plant(rid(4), _merged("2026-09-24T20:50:00+00:00", project="/Users/me/other"))  # another project
    (entry,) = runs.waiting_for_a_decision()
    assert entry["fact"] == "fail"
    assert entry.get("after_command", ABSENT) == stop._a_change_of_course(failed, _the_record(failed))
    assert entry.get("after_command", ABSENT) == (
        f'routemark delegate --project /Users/me/proj --after {failed} --instruction "$INSTRUCTION_FILE"')
    assert entry.get("merged_since", ABSENT) == [
        {"run": rid(2), "controller": "Sam's Controller", "merged": "2026-09-24T20:40:00+00:00"}]
    assert entry.get("merged_since_more", ABSENT) == 0


def test_a_fail_entry_with_nothing_merged_since_has_an_empty_list_and_a_zero(machine):
    plant(rid(1), judged(review=review("fail")))
    plant(rid(3), _merged("2026-09-24T19:00:00+00:00"))
    (entry,) = runs.waiting_for_a_decision()
    assert (entry.get("merged_since", ABSENT), entry.get("merged_since_more", ABSENT)) == ([], 0)


def _fail_lines(failed: str, entry: dict, merged_line: str | None) -> list[str]:
    return (["Its review said fail, recorded 2026-09-24T19:30:00+00:00."]
            + ([merged_line] if merged_line is not None else [])
            + [f'To carry it on with the findings (the Controller\'s): routemark delegate --project /Users/me/proj '
               f'--after {failed} --instruction "$INSTRUCTION_FILE"',
               f"  {CARRY_ON_BLANKS}",
               f"To abandon it (the Controller's): routemark abandon --run {failed}",
               f"To correct its review (the Controller's): {entry['controller_command']}",
               VERDICT_BLANKS,
               f"To merge it without a review (yours, in person): {entry['waiver_command']}",
               WAIVER_BLANKS])


def test_a_fail_entrys_lines_lead_with_carry_on_and_abandon_and_say_what_merged_since(machine):
    failed = rid(1)
    plant(failed, judged(review=review("fail")))
    plant(rid(2), _merged("2026-09-24T20:40:00+00:00"))
    plant(rid(5), _merged("2026-09-24T21:10:00+00:00"))
    (entry,) = runs.waiting_for_a_decision()
    assert runs.decision_said(entry) == _fail_lines(
        failed, entry, f"Since it was judged, 2 run(s) merged on this project: {rid(2)} at "
                       f"2026-09-24T20:40:00+00:00, {rid(5)} at 2026-09-24T21:10:00+00:00.")


def test_a_fail_entrys_lines_say_no_merged_since_line_when_nothing_merged_since(machine):
    failed = rid(1)
    plant(failed, judged(review=review("fail")))
    plant(rid(3), _merged("2026-09-24T19:00:00+00:00"))
    (entry,) = runs.waiting_for_a_decision()
    lines = runs.decision_said(entry)
    assert lines == _fail_lines(failed, entry, None)
    assert not any(line.startswith("Since it was judged") for line in lines)


def test_the_carry_on_blanks_line_is_the_one_said_after_a_stop(machine):
    failed = rid(1)
    plant(failed, judged(review=review("fail")))
    (entry,) = runs.waiting_for_a_decision()
    lines = runs.decision_said(entry)
    carry = [n for n, line in enumerate(lines) if line.startswith("To carry it on with the findings")]
    assert carry, lines
    assert lines[carry[0] + 1] == "  " + stop._the_blanks_in_a_change_of_course(_the_record(failed))


def test_more_than_five_merged_since_are_counted_beyond_five(machine):
    failed = rid(1)
    plant(failed, judged(review=review("fail")))
    for n, at in enumerate(LATER):
        plant(rid(20 + n), _merged(at))
    (entry,) = runs.waiting_for_a_decision()
    assert entry.get("merged_since_more", ABSENT) == 2
    assert [one["run"] for one in entry.get("merged_since") or []] == [rid(20 + n) for n in range(5)]
    (line,) = [line for line in runs.decision_said(entry) if line.startswith("Since it was judged")]
    assert line.startswith("Since it was judged, 7 run(s) merged on this project: ")
    assert line.endswith("; 2 more."), line


def test_progress_on_a_failed_run_ends_on_the_lines_runs_prints_for_it(machine, capsys):
    failed = rid(1)
    plant(failed, judged(review=review("fail")))
    plant(rid(2), _merged("2026-09-24T20:40:00+00:00"))
    (entry,) = runs.waiting_for_a_decision()
    said = runs.decision_said(entry)
    assert any(line.startswith("To carry it on with the findings") for line in said), said
    assert cli.main(["runs"]) == 0
    text = capsys.readouterr().out
    block = text.split(f"Run {failed}, judged at", 1)[1].split("\n\n", 1)[0].splitlines()[2:]
    assert block == [f"  {line}" for line in said], text
    assert cli.main(["progress", "--run", failed]) == 0
    tail = capsys.readouterr().out.splitlines()[-len(said):]
    assert tail == said


def test_the_merged_since_list_and_live_heres_agree_over_the_same_records(machine):
    """One reading for both: a fail run judged at the moment the oldest live run on the project started,
    so the two lists answer the same question over the same records, the unreadable time included."""
    judged_at = "2026-09-24T19:20:00+00:00"
    failed = rid(1)
    plant(failed, judged(review=review("fail"), started=judged_at))  # the oldest live run on the project
    plant(rid(2), _merged("2026-09-24T19:00:00+00:00"))               # before: in neither
    for n, at in enumerate(LATER[:6]):
        plant(rid(30 + n), _merged(at, controller=f"Controller {n}"))
    plant(rid(40), _merged(None))                                      # no readable time: in both, last
    records = progress._records_that_read()
    told = progress.live_here("/Users/me/proj", records=records)
    assert [one["run"] for one in told["live"]] == [failed], told["live"]
    (entry,) = runs.waiting_for_a_decision(records)
    assert entry.get("merged_since", ABSENT) == told["merged"]
    assert entry.get("merged_since_more", ABSENT) == told["merged_more"] == 2
    assert all(set(one) == {"run", "controller", "merged"} for one in told["merged"])


def test_every_other_kind_of_entry_has_the_three_new_keys_null_and_its_lines_end_on_abandon(machine):
    plant(rid(1), judged())                                                             # no review
    plant(rid(2), judged(review=review("pass")))                                        # pass
    plant(rid(3), judged(review=review("pass-with-findings",
                                       findings=[{"text": "a nit", "blocking": False}])))  # pass-with-findings
    plant(rid(4), ended())                                                              # not judged
    plant(rid(5), ended(held={"at": "2026-09-24T20:29:00+00:00", "budget": 500, "step": 3,
                              "usage": {"input": 369, "output": 135}}, budget=500, exit_code=-15))  # held
    plant(rid(6), delegated(ended="2026-09-24T20:30:00+00:00", exit_code=0))            # no work
    plant(rid(7), judged(review=review("fail"), resumed_as=rid(8)))                     # copy gone
    plant(rid(8), ended(after=rid(7), copy_of=rid(7), abandoned={"at": "2026-09-24T20:40:00+00:00"},
                        reclaimed={"at": "2026-09-24T20:41:00+00:00"}))
    plant(rid(9), _merged("2026-09-24T20:50:00+00:00"))                                 # merged after all
    listed = {entry["run"]: entry for entry in runs.waiting_for_a_decision()}
    facts = {run: entry["fact"] for run, entry in listed.items()}
    assert [facts[rid(n)] for n in range(1, 7)] == ["no review", "pass", "pass-with-findings", "not judged",
                                                    "held", "no work"], facts
    assert "working copy is gone" in facts[rid(7)], facts
    for run, entry in listed.items():
        assert {key: entry.get(key, ABSENT) for key in NEW_KEYS} == dict.fromkeys(NEW_KEYS), (run, entry)
        lines = runs.decision_said(entry)
        assert lines[-1] == f"To abandon it (the Controller's): routemark abandon --run {run}", (run, lines)
        for new in ("To carry it on", "Since it was judged", "To correct its review"):
            assert not any(line.startswith(new) for line in lines), (run, lines)
