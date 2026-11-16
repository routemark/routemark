"""`discover`'s section of the team's lines after the first real use (the follow-up round, 2026-10-18).

The first real use's items 2 and 3, read with the founder on 2026-10-18: (2) a record line with no kind
matches a project whose tasks recorded none; (3) a check's line prints only when it did not pass at least
once, else one line says every check passed on the judged result in N merges. And the section's first line
says which copy it read, in `delegate`'s words (item 1; its guarantee tests are in
`tests/guarantees/test_team_17_live_read_guarantees.py`).
"""
from __future__ import annotations

import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

from routemark import cli, organisations as orgs, state  # noqa: E402
from test_organisations import KEY, CHECKED, AT  # noqa: E402

ORG = "northwind"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "briefing-example.json"
NOW = datetime(2026, 10, 17, 23, 0, tzinfo=timezone.utc)


def the_fixture() -> dict:
    return json.loads(FIXTURE.read_text())


def _said(document, kinds=(), unkinded=False, how=orgs.LIVE):
    return orgs.discover_said(ORG, document, set(kinds), "billing", False, NOW, how=how, unkinded=unkinded)


def _no_kind_line(document):
    line = copy.deepcopy(document["record"][0])
    line.update(kind=None, harness="pi", provider="ollama-cloud", model="glm-5.3")
    return line


# --- the first line says which copy -----------------------------------------------------------------------


@pytest.mark.parametrize("how", [orgs.LIVE, orgs.TIMED_OUT, orgs.NO_ANSWER, orgs.NEWER_FORMAT])
def test_the_sections_first_line_is_delegates_line_on_which_copy(how):
    document = the_fixture()
    assert _said(document, how=how)[0] == orgs.briefing_said(ORG, how, document, NOW)


def test_with_no_copy_and_no_answer_the_section_is_delegates_one_line():
    assert _said(None, how=orgs.NO_ANSWER) == [orgs.briefing_said(ORG, orgs.NO_ANSWER, None, NOW)]


# --- a record line with no kind ---------------------------------------------------------------------------


def test_a_line_with_no_kind_matches_a_project_whose_tasks_recorded_none():
    document = the_fixture()
    document["record"] = [_no_kind_line(document)]
    lines = _said(document, unkinded=True)
    assert [line for line in lines if " tasks, " in line] == [
        "  (no kind given): pi ollama-cloud/glm-5.3: 4 tasks, 4 merged, 9 attempts, 2.25 attempts per merged "
        "task, 1 merged first time, 8 Oct to 15 Oct; check 2 did not pass most often: in 3 of 4 merged tasks"], lines
    assert not any("more line" in line for line in lines), lines


def test_a_line_with_no_kind_does_not_match_a_project_whose_tasks_all_recorded_one():
    document = the_fixture()
    document["record"] = [_no_kind_line(document)]
    lines = _said(document, kinds={"flutter widget"}, unkinded=False)
    assert not [line for line in lines if " tasks, " in line], lines
    assert "  and 1 more line for other kinds of work" in lines, lines


def test_a_project_with_tasks_of_both_hears_both_lines():
    document = the_fixture()
    document["record"].append(_no_kind_line(document))
    lines = [line for line in _said(document, kinds={"flutter widget"}, unkinded=True) if " tasks, " in line]
    assert [line.split(":")[0] for line in lines] == ["  flutter widget", "  (no kind given)"], lines


# --- a check's line only when it did not pass at least once ------------------------------------------------


def _checks(*figures, merges=12):
    document = the_fixture()
    document["checks"] = [{"project": "billing", "first": "2026-10-08", "last": "2026-10-16", "merges": merges,
                           "checks": [{"number": n, "hidden": hidden, "merges": merges, "did_not_pass": failed,
                                       "could_not_run": 0, "accepted_at_merge": 0}
                                      for n, (hidden, failed) in enumerate(figures, start=1)]}]
    return document


def _check_lines(lines):
    return [line for line in lines if "check" in line and "most often" not in line]


def test_a_check_that_always_passed_prints_nothing_beside_one_that_did_not():
    lines = _check_lines(_said(_checks((False, 0), (False, 2))))
    assert lines == ["  check 2: did not pass on the judged result in 2 of 12 merges, accepted at the merge 0 "
                     "times, 8 Oct to 16 Oct"], lines


def test_when_every_check_passed_one_line_says_so_with_the_projects_merges():
    assert _check_lines(_said(_checks((False, 0), (True, 0)))) == [
        "  every check passed on the judged result in 12 merges"]
    assert _check_lines(_said(_checks((False, 0), merges=1))) == [
        "  every check passed on the judged result in 1 merge"]


def test_a_check_with_no_figure_prints_as_before():
    lines = _check_lines(_said(_checks((False, 0), (False, None))))
    assert lines == ["  check 2: did not pass on the judged result in no figure of merges, accepted at the merge "
                     "0 times, 8 Oct to 16 Oct"], lines


def test_a_project_with_no_checks_hears_no_check_line():
    assert _check_lines(_said(_checks())) == []


# --- through `discover --project`: the project's own record says it holds a task with no kind ----------------


@pytest.fixture
def here(tmp_path, monkeypatch):
    (tmp_path / "bin").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(orgs, "trigger", lambda: None)
    monkeypatch.setattr(orgs, "fetch_briefing", lambda org, *, timeout: orgs.NO_ANSWER)
    project = tmp_path / "p"
    project.mkdir()
    (project / "routemark.toml").write_text('org = "northwind"\nname = "billing"\ncontainment = "open"\n'
                                            'data_policy = "unrestricted"\n[checks]\ncommands = []\n')
    state.open_home()
    orgs.connect(KEY, CHECKED, "Desk", False)
    return project.resolve()


def _a_task(project, kind):
    run, where = state.new_run(state.open_home())
    (where / "run.json").write_text(json.dumps({
        "run": run, "project": str(project), "started": AT, "ended": AT, "abandoned": {"at": AT},
        "harness": "opencode", "provider": "ollama-cloud", "model": "kimi-k3", "task": {"kind": kind}}))


def _discovered(capsys, project):
    assert cli.main(["discover", "--project", str(project)]) == 0
    return capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("kind, matched", [(None, True), ("flutter widget", False)])
def test_discover_matches_a_line_with_no_kind_when_this_projects_record_holds_a_task_with_none(
        here, capsys, kind, matched):
    document = the_fixture()
    document["record"] = [_no_kind_line(document)]
    orgs.keep_briefing(ORG, document)
    _a_task(here, kind)
    said = [line for line in _discovered(capsys, here) if " tasks, " in line and line.startswith("  (no kind")]
    assert bool(said) is matched, said
