"""DISC-4, DECIDE-3 and CON-1 as the founder reworded them on 2026-12-09 (ROU-220): the versions said side by side,
and the pick's own record.

`report.versions_ran` is the one reader of what versions ran: for each harness, the version the last merged task
ran with (the tip's record, the task placed by the time it merged), and, for a project, the version on the newest
run of it that ran inside an image, none where that run's does not read. It compares no version with anything: the newest is found by its
time. `discover --project` says the second fact beside the installed version; plain `discover` and `discover --json`
are as they were. After the pick's shared words, `discover --project` says the pick's own record on the project.

Planted records, read the way a user reads them. Nothing here starts a harness but the fake's own questions.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from routemark import cli, discover, report, state
from test_discover import install, machine  # noqa: F401  (fixture: the pretend machine)

STARTED = "2026-11-01T09:00:00+00:00"


def _a_project(machine, name="app", image=False) -> Path:
    root = machine / name
    root.mkdir()
    if image:
        (root / "routemark.toml").write_text('containment = "image"\ndata_policy = "unrestricted"\n')
    return root


def _plant(run_id: str, account: dict) -> str:
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, **account}))
    return run_id


def _merged(run_id, root, at, version, harness="opencode", **more) -> str:
    return _plant(run_id, {"project": str(Path(root).resolve()), "harness": harness, "provider": "fakeprovider",
                           "model": "fake-model", "version": version, "started": STARTED,
                           "ended": STARTED, "exit_code": 0, "session": "ses_1",
                           "usage": {"input": 10, "output": 5}, "merge": {"at": at}, **more})


def _an_attempt(run_id, root, started, version, harness="opencode", **more) -> str:
    return _plant(run_id, {"project": str(Path(root).resolve()), "harness": harness, "provider": "fakeprovider",
                           "model": "fake-model", "version": version, "started": started, **more})


# --- the reader ----------------------------------------------------------------------------------------------


def test_with_no_home_the_reader_says_nothing_and_makes_nothing(machine):
    assert report.versions_ran() == []
    assert report.versions_ran(machine / "app") == []
    assert not state.home().exists()


def test_the_last_merged_task_is_found_by_the_time_it_merged_not_by_its_run_id_or_its_text(machine):
    root = _a_project(machine)
    # The later run id merged first; and of the two December times the one that READS greater is the earlier
    # moment (10:00 at +05:00 is 05:00 UTC).
    _merged("20261201T100000-aaaaaa", root, "2026-11-20T10:00:00+00:00", "2.0.0")
    _merged("20261101T100000-bbbbbb", root, "2026-12-01T06:00:00+00:00", "opencode v2.2.5")
    _merged("20261102T100000-cccccc", root, "2026-12-01T10:00:00+05:00", "2.1.0")
    assert report.versions_ran(root) == [{"harness": "opencode", "last_merged": "2.2.5", "in_image": None}]


def test_an_abandoned_or_open_task_and_a_merge_with_no_readable_time_are_passed_over(machine):
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5")
    _merged("20261102T100000-bbbbbb", root, "not a time", "3.0.0")
    _merged("20261103T100000-cccccc", root, "2026-11-03T10:00:00", "3.1.0")  # no offset: not one moment
    _plant("20261104T100000-dddddd", {"project": str(root.resolve()), "harness": "opencode", "provider": "p",
                                      "model": "m", "version": "4.0.0", "started": STARTED,
                                      "abandoned": {"at": "2026-11-04T10:00:00+00:00"}})
    _an_attempt("20261105T100000-eeeeee", root, "2026-11-05T10:00:00+00:00", "5.0.0")
    assert report.versions_ran(root) == [{"harness": "opencode", "last_merged": "2.2.5", "in_image": None}]


def test_the_version_is_the_tips_own_and_two_shapes_of_one_version_are_one_number(machine):
    root = _a_project(machine)
    first = _an_attempt("20261101T100000-aaaaaa", root, STARTED, "1.0.0", ended=STARTED, exit_code=0,
                        session="ses_1")
    _merged("20261101T110000-bbbbbb", root, "2026-11-01T12:00:00+00:00", "opencode v2.2.5", after=first)
    _merged("20261101T110000-cccccc", root, "2026-11-01T13:00:00+00:00", "2.2.5", harness="other")
    assert report.versions_ran(root) == [{"harness": "opencode", "last_merged": "2.2.5", "in_image": None},
                                         {"harness": "other", "last_merged": "2.2.5", "in_image": None}]


def test_a_last_merged_task_whose_version_does_not_read_as_one_says_nothing_for_that_harness(machine):
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5")
    _merged("20261102T100000-bbbbbb", root, "2026-11-02T10:00:00+00:00", None)
    assert report.versions_ran(root) == []


def test_a_project_has_its_own_and_the_machine_takes_the_newest_of_every_project(machine):
    one, two = _a_project(machine, "one"), _a_project(machine, "two")
    _merged("20261101T100000-aaaaaa", one, "2026-11-01T10:00:00+00:00", "2.2.5")
    _merged("20261102T100000-bbbbbb", two, "2026-11-02T10:00:00+00:00", "2.4.2")
    assert report.versions_ran(one) == [{"harness": "opencode", "last_merged": "2.2.5", "in_image": None}]
    assert report.versions_ran(two) == [{"harness": "opencode", "last_merged": "2.4.2", "in_image": None}]
    assert report.versions_ran() == [{"harness": "opencode", "last_merged": "2.4.2", "in_image": None}]
    assert report.versions_ran(machine / "three") == []


def test_the_image_fact_is_the_newest_image_run_of_the_project_by_its_start(machine):
    root = _a_project(machine, image=True)
    _an_attempt("20261102T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.1.0", containment="image")
    _an_attempt("20261101T100000-bbbbbb", root, "2026-11-02T10:00:00+00:00", "opencode v2.2.5",
                containment="image")
    _an_attempt("20261104T100000-dddddd", root, "2026-11-04T10:00:00+00:00", "9.9.9", containment="sandboxed")
    assert report.versions_ran(root) == [{"harness": "opencode", "last_merged": None, "in_image": "2.2.5"}]
    # The machine has no one image: it says what its merged tasks ran with, and none of them merged.
    assert report.versions_ran() == []


def test_a_newest_image_run_whose_version_does_not_read_says_no_image_fact_and_no_older_one(machine, capsys):
    install(machine, version="2.4.2")
    root = _a_project(machine, image=True)
    _merged("20261101T090000-aaaaaa", root, "2026-11-01T09:30:00+00:00", "2.0.0")
    _an_attempt("20261101T100000-bbbbbb", root, "2026-11-01T10:00:00+00:00", "2.1.0", containment="image")
    _an_attempt("20261102T100000-cccccc", root, "2026-11-02T10:00:00+00:00", None, containment="image")
    _an_attempt("20261103T100000-dddddd", root, "2026-11-03T10:00:00+00:00", "9.9.9", containment="sandboxed")
    assert report.versions_ran(root) == [{"harness": "opencode", "last_merged": "2.0.0", "in_image": None}]
    assert cli.main(["discover"]) == 0
    plain = _harness_line(capsys.readouterr().out)
    assert cli.main(["discover", "--project", str(root)]) == 0
    line = _harness_line(capsys.readouterr().out)
    assert line == plain, (plain, line)
    assert "2.1.0" not in line and "2.0.0" not in line, line


# --- discover --project: the second fact beside the installed version --------------------------------------------


def _harness_line(out: str) -> str:
    (line,) = [one for one in out.splitlines() if one.startswith("opencode ")]
    return line


def test_discover_project_says_the_last_merged_tasks_version_beside_the_installed_one(machine, capsys):
    install(machine, version="2.4.2")
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "opencode v2.2.5")
    assert cli.main(["discover"]) == 0
    plain = _harness_line(capsys.readouterr().out)
    assert cli.main(["discover", "--project", str(root)]) == 0
    line = _harness_line(capsys.readouterr().out)
    assert line.startswith("opencode 2.4.2 (the last merged task on this project ran 2.2.5) at "), line
    assert line == plain.replace("opencode 2.4.2 at ", "opencode 2.4.2 (the last merged task on this project ran "
                                                     "2.2.5) at ", 1), (plain, line)


def test_where_there_is_no_second_fact_the_line_is_the_one_plain_discover_prints(machine, capsys):
    install(machine, version="2.4.2")
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", machine / "elsewhere", "2026-11-01T10:00:00+00:00", "2.2.5")
    assert cli.main(["discover"]) == 0
    plain = _harness_line(capsys.readouterr().out)
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert _harness_line(capsys.readouterr().out) == plain


def test_on_an_image_project_the_second_fact_is_the_images_and_said_as_the_images(machine, capsys):
    install(machine, version="2.4.2")
    root = _a_project(machine, image=True)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.1.0")
    _an_attempt("20261102T100000-bbbbbb", root, "2026-11-02T10:00:00+00:00", "2.2.5", containment="image")
    assert cli.main(["discover", "--project", str(root)]) == 0
    line = _harness_line(capsys.readouterr().out)
    assert line.startswith("opencode 2.4.2 (in this project's image 2.2.5, as the last run here read it) at "), line
    assert "2.1.0" not in line, line


def test_an_image_project_with_no_image_run_says_only_the_installed_version(machine, capsys):
    install(machine, version="2.4.2")
    root = _a_project(machine, image=True)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.1.0")
    assert cli.main(["discover"]) == 0
    plain = _harness_line(capsys.readouterr().out)
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert _harness_line(capsys.readouterr().out) == plain


def test_plain_discover_and_discover_json_are_as_they_were_byte_for_byte(machine, monkeypatch, capsys):
    install(machine, version="2.4.2")
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5")
    printed = {}
    for reader in ("real", "none"):
        if reader == "none":
            monkeypatch.setattr(report, "versions_ran", lambda project_root=None: [])
        for args in (["discover"], ["discover", "--json"]):
            assert cli.main(args) == 0
            printed[(reader, tuple(args))] = capsys.readouterr().out
    assert printed[("real", ("discover",))] == printed[("none", ("discover",))]
    assert printed[("real", ("discover", "--json"))] == printed[("none", ("discover", "--json"))]
    assert json.loads(printed[("real", ("discover", "--json"))]) == discover.report()
    assert "2.2.5" not in printed[("real", ("discover",))]


def test_a_reader_that_fails_leaves_discover_project_as_it_was(machine, monkeypatch, capsys):
    install(machine, version="2.4.2")
    root = _a_project(machine)
    assert cli.main(["discover", "--project", str(root)]) == 0
    before = capsys.readouterr().out

    def broken(project_root=None):
        raise OSError("the disk went away")

    monkeypatch.setattr(report, "versions_ran", broken)
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert capsys.readouterr().out == before


# --- the pick's own record (DECIDE-3) ------------------------------------------------------------------------------

PICK = "With no --harness/--provider/--model, `routemark delegate` on this project takes "


def _after_the_pick(out: str) -> list[str]:
    lines = out.splitlines()
    (at,) = [n for n, line in enumerate(lines) if line.startswith(PICK)]
    return lines[at + 1:]


def test_the_pick_from_this_project_says_its_own_record_here_with_its_counts(machine, capsys):
    install(machine)
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5")
    _merged("20261102T100000-bbbbbb", root, "2026-11-02T10:00:00+00:00", "2.2.5")
    _plant("20261103T100000-cccccc", {"project": str(root.resolve()), "harness": "opencode",
                                      "provider": "fakeprovider", "model": "fake-model", "started": STARTED,
                                      "ended": STARTED, "exit_code": 1, "session": "ses_2",
                                      "usage": {"input": 1, "output": 1},
                                      "abandoned": {"at": "2026-11-03T10:00:00+00:00"}})
    # Another combination's row on the same project is not the pick's.
    _merged("20261104T100000-dddddd", root, "2026-11-04T10:00:00+00:00", "2.2.5", model="other-model")
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(root.resolve()),
                      run="20261102T100000-bbbbbb")
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert _after_the_pick(capsys.readouterr().out) == [
        "Its own record on this project: 3 tasks, 2 merged, 1 abandoned, 0 set aside, 3 attempts, 1 failed, "
        "0 sent back."]


def test_the_pick_with_an_effort_level_is_matched_on_the_level_too(machine, capsys):
    install(machine)
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5")
    _merged("20261102T100000-bbbbbb", root, "2026-11-02T10:00:00+00:00", "2.2.5", effort="high")
    _merged("20261103T100000-cccccc", root, "2026-11-03T10:00:00+00:00", "2.2.5", effort="high")
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(root.resolve()),
                      run="20261103T100000-cccccc", effort="high")
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert _after_the_pick(capsys.readouterr().out) == [
        "Its own record on this project: 2 tasks, 2 merged, 0 abandoned, 0 set aside, 2 attempts, 0 failed, "
        "0 sent back."]


def test_a_count_of_one_is_said_as_one_task_and_one_attempt(machine, capsys):
    # His B2 of 2026-12-09 on the words sheet: "1 task" and "1 attempt" in this one sentence; the table above it
    # keeps its column names.
    install(machine)
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5")
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(root.resolve()),
                      run="20261101T100000-aaaaaa")
    assert cli.main(["discover", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    assert _after_the_pick(out) == [
        "Its own record on this project: 1 task, 1 merged, 0 abandoned, 0 set aside, 1 attempt, 0 failed, "
        "0 sent back."], out
    tables = [line.split() for line in out.splitlines() if line.lstrip().startswith("harness") and "provider" in line]
    assert tables and all("tasks" in headings and "attempts" in headings for headings in tables), tables


def test_the_pick_with_no_row_on_this_project_says_it_has_none_here(machine, capsys):
    install(machine)
    root = _a_project(machine)
    # A row for the same three names at another level is not the pick's.
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5", effort="high")
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(root.resolve()),
                      run="20261101T100000-aaaaaa")
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert _after_the_pick(capsys.readouterr().out) == ["It has no record of its own on this project yet."]


def test_the_pick_from_the_machine_has_none_on_this_project_and_the_machines_record_is_not_put_in_its_place(
        machine, capsys):
    install(machine)
    elsewhere, root = _a_project(machine, "elsewhere"), _a_project(machine)
    _merged("20261101T100000-aaaaaa", elsewhere, "2026-11-01T10:00:00+00:00", "2.2.5")
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(elsewhere.resolve()),
                      run="20261101T100000-aaaaaa")
    assert cli.main(["discover", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    assert "the last combination that worked on this machine" in out, out
    assert _after_the_pick(out) == ["It has no record of its own on this project yet."]


def test_the_pick_from_the_machine_says_its_own_row_on_this_project_where_the_project_has_one(machine, capsys):
    install(machine)
    elsewhere, root = _a_project(machine, "elsewhere"), _a_project(machine)
    _merged("20261101T100000-aaaaaa", elsewhere, "2026-11-01T10:00:00+00:00", "2.2.5")
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(elsewhere.resolve()),
                      run="20261101T100000-aaaaaa")
    # Here the same combination's only attempt failed having done no work: nothing is remembered for this project.
    _plant("20261102T100000-bbbbbb", {"project": str(root.resolve()), "harness": "opencode",
                                      "provider": "fakeprovider", "model": "fake-model", "started": STARTED,
                                      "ended": STARTED, "exit_code": 1,
                                      "abandoned": {"at": "2026-11-02T10:00:00+00:00"}})
    assert cli.main(["discover", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    assert "the last combination that worked on this machine" in out, out
    assert _after_the_pick(out) == [
        "Its own record on this project: 0 tasks, 0 merged, 0 abandoned, 1 set aside, 1 attempt, 1 failed, "
        "0 sent back."], out
    assert "no record of its own" not in out, out


def test_each_harness_line_carries_its_own_last_merged_version(machine, capsys):
    import shutil

    install(machine, version="2.4.2")
    shutil.copy2(Path(__file__).resolve().parent / "fakes" / "bin" / "pi", machine / "bin" / "pi")
    (machine / "bin" / "fake-pi.conf").write_text("version=1.9.0\n")
    root = _a_project(machine)
    _merged("20261101T100000-aaaaaa", root, "2026-11-01T10:00:00+00:00", "2.2.5")
    _merged("20261102T100000-bbbbbb", root, "2026-11-02T10:00:00+00:00", "1.2.0", harness="pi")
    assert cli.main(["discover", "--project", str(root)]) == 0
    lines = capsys.readouterr().out.splitlines()
    (opencode_line,) = [line for line in lines if line.startswith("opencode ")]
    (pi_line,) = [line for line in lines if line.startswith("pi ")]
    assert opencode_line.startswith("opencode 2.4.2 (the last merged task on this project ran 2.2.5) at "), lines
    assert pi_line.startswith("pi 1.9.0 (the last merged task on this project ran 1.2.0) at "), lines
    assert "1.2.0" not in opencode_line and "2.2.5" not in pi_line, lines


def test_nothing_remembered_says_no_pick_and_no_record_line(machine, capsys):
    install(machine)
    root = _a_project(machine)
    assert cli.main(["discover", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    assert PICK not in out and "record of its own" not in out and "Its own record" not in out


@pytest.mark.parametrize("project", [False, True])
def test_delegates_first_line_wording_is_unchanged(project):
    """`delegate.remembered_said` is the one wording of the pick, shared with `delegate`'s first line: unchanged."""
    from routemark import delegate

    pick = {"harness": "h", "provider": "p", "model": "m", "effort": None,
            "origin": "this project" if project else "this machine", "run": "20261101T100000-aaaaaa"}
    assert delegate.remembered_said(pick) == (
        f"h / p / m, the last combination that worked on {pick['origin']} (run 20261101T100000-aaaaaa)")
