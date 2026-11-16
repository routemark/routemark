"""Track P of the paperwork round, and ROU-88: what `discover` says, and in what order (DISC-1, DISC-2).

Measured on 2026-09-26: a Controller ran `discover --json` two or three times to find a model among
176. Its human report then said what worked first -- on this project when `--project` names one,
and on this machine -- then the harnesses and their logins, and a harness's models only for one
named provider (`--models PROVIDER`). Without it, one line says how. A list is the harness's own,
never a judgement (the founder, 2026-09-20). `--json` is unchanged.

ROU-88 (the founder's own reading on a real home of 35 tasks, 2026-10-01) reversed the order: the
machine first (harnesses, logins, providers), then the track record as rows that scan, the
qualifiers said once, and `--models PROVIDER` the list it was asked for and nothing else.

Driven through the command line on a pretend machine, against the fake harness.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    m = Machine(tmp_path)
    m.install_fake_harness()
    return m


def _said(machine, *args):
    done = routemark._run(machine, "discover", *args)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def _a_merged_run(machine):
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    _, found = routemark.judge(machine, account["run"])
    done, _ = routemark.verdict(machine, account["run"], "pass", tree=found["tree"])
    assert done.returncode == 0, done.stdout + done.stderr
    done, _ = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    return repo


def test_without_models_no_model_is_listed_and_one_line_says_how(machine):
    out = _said(machine)
    assert "fake-model" not in out, out
    assert "routemark discover --models fakeprovider" in out, out


def test_models_for_one_named_provider_are_listed_as_model_takes_them(machine):
    # Moved with the sweep (item 1): each name as `--model` takes it, the provider said once above them.
    out = _said(machine, "--models", "fakeprovider")
    lines = [line.strip() for line in out.splitlines()]
    assert "fake-model" in lines and "fake-model-two" in lines, out
    assert "own list" in out and "for the provider fakeprovider" in out, out


def test_a_provider_the_list_does_not_name_is_said_as_that_fact(machine):
    out = _said(machine, "--models", "nosuchprovider")
    assert "fake-model" not in out, out
    assert "nosuchprovider" in out, out


def test_the_machine_comes_before_the_track_record(machine):
    """Moved with ROU-88. The paperwork round (2026-09-26) put the record first, measured then on a
    Controller hunting a model among 176 with `--json`; the founder's reading of the result on a real
    home (ROU-88, 2026-10-01) was that the question asked first is what is on this machine, and the
    record is advice for the next choice, second."""
    repo = _a_merged_run(machine)
    out = _said(machine, "--project", str(repo))
    lines = out.splitlines()
    harness = [n for n, line in enumerate(lines) if line.startswith("opencode 999.0.0")]
    providers = [n for n, line in enumerate(lines) if line.startswith("Providers in the harnesses' own lists")]
    record = [n for n, line in enumerate(lines) if line.startswith("Track record")]
    worked_here = [n for n, line in enumerate(lines) if line.startswith("On this project")]
    machine_wide = [n for n, line in enumerate(lines) if line.startswith("On this machine")]
    assert harness and providers and record and worked_here and machine_wide, out
    assert harness[0] < providers[0] < record[0] < worked_here[0] < machine_wide[0], out


def _rows(out, name="fake-model"):
    """The table rows naming `name` in the model column: a count follows it, which no line under the table has."""
    return [line for line in out.splitlines() if line.split()[2:3] == [name] and line.split()[3:4]
            and line.split()[3].isdigit()]


def test_the_record_is_said_as_advice_once_and_the_user_decides(machine):
    repo = _a_merged_run(machine)
    out = _said(machine, "--project", str(repo))
    heading = [line for line in out.splitlines() if line.startswith("Track record")]
    assert len(heading) == 1, out
    assert "advice for the next choice" in heading[0] and "the user decides" in heading[0], out


def test_each_key_is_one_row_with_the_model_bare_and_the_counts_in_columns(machine):
    repo = _a_merged_run(machine)
    out = _said(machine, "--project", str(repo))
    assert "fakeprovider/fake-model" not in "\n".join(
        line for line in out.splitlines() if not line.lstrip().startswith("used before")), out
    rows = _rows(out)
    assert len(rows) == 2, out  # one on this project, one on this machine
    for row in rows:
        cells = row.split()
        assert cells[:3] == ["opencode", "fakeprovider", "fake-model"], row
        # tasks, merged, abandoned, set aside, attempts, failed
        assert cells[3:9] == ["1", "1", "0", "0", "1", "0"], row
        assert len(row) < 140, row


def test_the_counts_line_up_under_their_headings(machine):
    repo = _a_merged_run(machine)
    lines = _said(machine, "--project", str(repo)).splitlines()
    headers = [n for n, line in enumerate(lines) if line.split()[:3] == ["harness", "provider", "model"]]
    assert len(headers) == 2, lines
    for n in headers:
        header, row = lines[n], lines[n + 1]
        cells = [m.end() for m in re.finditer(r"\S+", row)]
        for column, heading in ((3, "tasks"), (4, "merged"), (5, "abandoned"), (7, "attempts"), (8, "failed")):
            assert cells[column] == header.index(heading) + len(heading), (header, row)


TOO_FEW = "  Too few to compare (resting on fewer than 3):"
ANECDOTE = "  One is an anecdote, not a record:"


def _under(lines: list[str], heading: str) -> list[str]:
    """The indented lines under the first `heading` line: one for each row it names."""
    start = lines.index(heading) + 1
    end = next((n for n in range(start, len(lines)) if not lines[n].startswith("    ")), len(lines))
    return lines[start:end]


def test_the_qualifiers_are_said_once_under_the_rows_naming_the_rows(machine):
    """Once per table (track C1's choice): with `--project`, under this project's rows and again under
    this machine's, each time naming the rows it is about and never on a row itself. Moved with ROU-88's
    last line (the founder, 2026-10-03): each qualifier is a heading line, then one indented line for
    each row it names, the way "Beside the counts:" is."""
    repo = _a_merged_run(machine)
    out = _said(machine, "--project", str(repo))
    lines = out.splitlines()
    rows = _rows(out)
    assert len(rows) == 2 and not any("too few" in row or "anecdote" in row for row in rows), out
    too_few = [n for n, line in enumerate(lines) if line == TOO_FEW]
    anecdote = [n for n, line in enumerate(lines) if line == ANECDOTE]
    assert len(too_few) == 2 and len(anecdote) == 2, out
    sections = [n for n, line in enumerate(lines) if line.startswith(("On this project:", "On this machine:"))]
    for start, end, said_once in zip(sections, sections[1:] + [len(lines)], zip(too_few, anecdote)):
        assert all(start < n < end for n in said_once), out
    for n in too_few + anecdote:
        assert lines[n + 1].startswith("    opencode fakeprovider fake-model"), out
        assert not lines[n + 2].startswith("    "), out  # one row on record: one line under each


def _a_row(model: str, **figures) -> dict:
    """One row of the track record `report` hands back: one task, one attempt, nothing beside its counts."""
    from routemark import report

    return {"tasks": 1, "merged": 1, "abandoned": 0, "set_aside": 0, "in_flight": 0, "attempts": 1,
            "failed": 0, "failed_by": dict.fromkeys(report.WHOSE, 0), "sent_back": 0,
            "sent_back_by": dict.fromkeys(report.WHOSE, 0), "tokens_moved_to_delegate": None,
            "tokens_moved_to_delegate_tasks": 0, "controller_estimate": None, "controller_estimate_tasks": 0,
            "too_few_to_compare": True, "by_kind": [], "harness": "opencode", "provider": "kimi-code-plan-global",
            "model": model, **figures}


def test_each_qualifier_is_one_row_per_line_and_no_line_is_wider_than_the_heading():
    """ROU-88's last line (the founder, 2026-10-03): with several rows, "Too few to compare" and "One is
    an anecdote" each ran on as one line and wrapped in a real window. Five rows that each have both to
    say: a heading line for each, then one indented line per row, and no line under the table wider than
    the table's heading line. A model name too long for that widens the table's own column first, so the
    heading line grows with it and holds that row's line too."""
    from routemark import cli, report

    models = ["k3", "glm-5.3", "glm-5.3-flash", "kimi-k3-thinking-preview",
              "a-model-whose-name-alone-is-longer-than-the-rest-of-the-table-heading-would-be-otherwise"]
    rows = [_a_row(models[0]), _a_row(models[1], attempts=2), _a_row(models[2], tasks=0, merged=0, attempts=1),
            _a_row(models[3]), _a_row(models[4])]
    lines = cli._record_rows({"by_delegate": rows, "left_out": {"changed_partway": 0, "without_names": 0},
                              "too_few_under": report.TOO_FEW_TO_COMPARE})
    heading = lines[0]
    assert heading.split()[:3] == ["harness", "provider", "model"], lines
    assert "Beside the counts:" not in "\n".join(lines), lines
    for line in lines:
        assert len(line) <= len(heading), (len(heading), line)
    too_few, anecdotes = _under(lines, TOO_FEW), _under(lines, ANECDOTE)
    assert len(too_few) == 5 and len(anecdotes) == 5, lines
    for model, said, anecdote in zip(models, too_few, anecdotes):
        named = f"    opencode kimi-code-plan-global {model}"
        assert said.startswith(named + " (") and said.endswith(")"), said
        assert anecdote == named, anecdote
    assert too_few[2] == "    opencode kimi-code-plan-global glm-5.3-flash (tasks, attempts)", too_few
    # The table (its heading and five rows), then each qualifier's heading and its five lines, and nothing more.
    assert lines[6] == TOO_FEW and lines[12] == ANECDOTE and len(lines) == 18, lines


def test_models_prints_the_list_asked_for_and_nothing_else(machine):
    _a_merged_run(machine)
    out = _said(machine, "--models", "fakeprovider")
    assert "fake-model" in [line.strip() for line in out.splitlines()], out
    for elsewhere in ("opencode 999.0.0", "Providers in", "Track record", "On this machine", "used before"):
        assert elsewhere not in out, out


def test_the_json_is_unchanged(machine):
    _a_merged_run(machine)
    for args in ((), ("--models", "fakeprovider")):
        done = routemark._run(machine, "discover", "--json", *args)
        report = json.loads(done.stdout)
        assert set(report) == {"harnesses", "used"}, report
        assert report["harnesses"][0]["models"] == ["fakeprovider/fake-model", "fakeprovider/fake-model-two"]
