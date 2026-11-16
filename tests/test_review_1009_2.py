"""Review of track 2 of the round of 2026-10-09 (work/round-1009-2, c7af2b34): the Controller's estimate
off everything shown, kept on every record.

Each of the first two FAILED on the builder's branch as a strict xfail and named a finding, fixed by the
round's fix pass (now plain tests); the plain tests pin what the
builder got right and the reviewer checked. They are the reviewer's, committed on review/round-1009-2 for
the coordinator's triage; none is a guarantee test. No harness and no provider call: `cli._record_rows` is
the function `routemark discover` prints its track-record table through (cli.py 217-224), fed the same
shape of record `tests/test_discover.py::_a_record` feeds it.
"""

from __future__ import annotations

from routemark import cli, measure, report


def _a_record_with_an_estimate() -> dict:
    """One delegate's row of the track record, with a merged task that recorded `--estimate 9000`."""
    figures = {"tasks": 3, "merged": 3, "abandoned": 0, "set_aside": 0, "in_flight": 0, "attempts": 3,
               "failed": 0, "failed_by": dict.fromkeys(report.WHOSE, 0), "sent_back": 0,
               "sent_back_by": dict.fromkeys(report.WHOSE, 0), "tokens_moved_to_delegate": 48210,
               "tokens_moved_to_delegate_tasks": 2, "controller_estimate": 9000, "controller_estimate_tasks": 1,
               "too_few_to_compare": False, "by_kind": [], "harness": "opencode", "provider": "fakeprovider",
               "model": "fake-model"}
    return {"by_delegate": [figures], "left_out": {"changed_partway": 0, "without_names": 0},
            "too_few_under": report.TOO_FEW_TO_COMPARE}


def test_discover_prints_no_estimate_beside_the_delegates_figure():
    """`discover`'s track-record table is a printed line the user reads (ROU-88, the founder's look of
    2026-10-03). On the builder's branch, with one merged task that recorded an estimate, it prints
    "tokens moved  estimate" as column headings, "48,210  9,000" as the row, the legend
    "estimate: the Controller's own estimate of doing those tasks itself", and under the table
    "estimate over 1 of 2". The merge line, `report`'s text and the console no longer show it.
    """
    said = "\n".join([cli._RECORD_HEADING, cli._RECORD_COLUMNS, *cli._record_rows(_a_record_with_an_estimate())])
    assert "estimate" not in said.lower(), said
    assert "9,000" not in said, said


def test_the_track_records_published_basis_no_longer_says_the_estimate_is_beside_the_figure():
    assert "Beside that figure is the Controller's own estimate" not in report.TRACK_RECORD_BASIS, (
        report.TRACK_RECORD_BASIS)


def test_the_merge_line_has_no_bracket_and_the_facts_still_carry_the_estimate():
    """What the builder got right, pinned from the reviewer's side: the one sentence's head is the figure
    alone, whatever the estimate; `handed_back` (what `merge --json` prints) still carries it."""
    assert measure.moved_said(168) == "Tokens moved to the delegate's plan: 168"
    cost = {"delegate": {"usage": {"input": 100, "output": 68, "cache": {"read": 0, "write": 0}, "reasoning": 0},
                         "attempts": 1, "reported": 1, "notes": []},
            "estimate_tokens": 9876543, "notes": []}
    facts = measure.handed_back(cost)
    assert facts["controller_estimate"] == 9876543
    said = "\n".join(measure.said_of(facts))
    assert "9876543" not in said and "estimate" not in said.lower(), said


def test_no_shipped_skill_or_reference_says_the_estimate_is_shown():
    """Every shipped file, flattened: no sentence says the estimate is shown, read out or beside a figure."""
    from routemark import skills
    for path in skills.packaged_dir().rglob("*.md"):
        flat = " ".join(path.read_text(encoding="utf-8").split())
        for claim in ("you estimated doing it yourself", "shown beside the delegate's figure",
                      "estimate beside", "with your estimate beside"):
            assert claim not in flat, f"{path.name} still says {claim!r}"
