"""Two projects with one name (the round of 2026-10-05, track C; Linear ROU-89).

The founder's decision 1 of 2026-10-03, evening, A (`docs/requirements.md`): "the name stays the last
folder, and the parent folder is printed beside it wherever two projects share a name. A printed-line
change; no `--name`, no setting." It came from his Acme run, where two projects both called `source`
read the same on the console, and `.../Acme/Front End/app` beside `.../Acme/Back End/app` would too.

Two places name a project by its last folder: `routemark report`'s machine-wide list of tasks, and the
console's page. Both work the fuller name out where the line is put into words, from the `project` path
the report already carries; nothing is added to a record, a `--json` document or a console document.
Where the parent folders are the same too, the same rule goes one folder further up; where nothing
short tells two apart (one path is the end of the other), the full path is said.
"""

from __future__ import annotations

import copy
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402
from test_console_page import FAKE_DOM, node_view  # noqa: E402

from routemark import report  # noqa: E402

UTC = timezone.utc


# ---------------------------------------------------------------- routemark report


def _merged(machine, repo):
    now = datetime.now(UTC)
    done, account = routemark.delegate(machine, repo, began=now - timedelta(minutes=5), estimate=1000)
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = account["run"]
    judged, judgement = routemark.judge(machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(machine, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    routemark.a_controller_session(machine, repo, [{"at": now - timedelta(minutes=1), "input": 400}])
    merged, _ = routemark.merge(machine, run_id)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    return run_id


@pytest.fixture(scope="module")
def acme(tmp_path_factory):
    """His Acme shape, on a pretend machine: `Acme/Front End/app` and `Acme/Back End/app`, a task each."""
    machine = Machine(tmp_path_factory.mktemp("acme"))
    machine.install_fake_harness()
    (machine.tmp / "Acme").mkdir()
    repos, runs = {}, {}
    for side in ("Front End", "Back End"):
        (machine.tmp / "Acme" / side).mkdir()
        repo = machine.new_repo(f"Acme/{side}/app")
        assert routemark.add_project(machine, repo).returncode == 0
        repos[side] = repo
        runs[side] = _merged(machine, repo)
    done, told = routemark.report(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    plain = routemark.report_said(machine)
    assert plain.returncode == 0, plain.stdout + plain.stderr
    return {"machine": machine, "repos": repos, "runs": runs, "told": told, "plain": plain.stdout}


def _task_lines(lines: list[str]) -> list[str]:
    start = lines.index("Every delegated task, newest first:")
    out = []
    for line in lines[start + 1:]:
        if not line.startswith("  "):
            break
        out.append(line)
    return out


def _line_of(lines: list[str], run_id: str) -> str:
    found = [line for line in _task_lines(lines) if line.startswith(f"  {run_id}  ")]
    assert len(found) == 1, lines
    return found[0]


def test_two_projects_with_one_last_folder_each_say_their_parent_folder_in_the_report(acme):
    """RED before the change: both rows said `  app  ` and nothing told them apart."""
    lines = acme["plain"].splitlines()
    front = _line_of(lines, acme["runs"]["Front End"])
    back = _line_of(lines, acme["runs"]["Back End"])
    assert "  Front End/app  " in front, front
    assert "  Back End/app  " in back, back
    # The Projects section still says each full path, once.
    for repo in acme["repos"].values():
        assert acme["plain"].count(str(repo.resolve())) == 1, acme["plain"]


def test_the_fuller_name_is_worked_out_where_the_line_is_said_and_never_published(acme):
    """No new key in `report --json`: a task row carries the same keys it did, and its `project` is the path."""
    told = acme["told"]
    for row in told["delegated"]["tasks"]:
        # `effort` (DELEG-4, the Pi round): the level the task's tip was given, None here; the name is still not
        # among the keys.
        assert set(row) == {"run", "when", "kind", "harness", "provider", "model", "effort", "attempts", "outcome",
                            "delegate_usage", "tokens_moved_to_delegate", "controller_estimate", "note",
                            "project"}, row
        assert row["project"] in {str(repo.resolve()) for repo in acme["repos"].values()}
    assert "Front End/app" not in json.dumps(
        {key: value for key, value in told.items() if key not in ("delegated", "projects", "claude_usage")})


def _with_projects(told: dict, paths: list[str]) -> dict:
    """The report the pretend machine gave, with its tasks and projects moved to `paths`, one task each."""
    variant = copy.deepcopy(told)
    template = variant["delegated"]["tasks"][0]
    tasks = []
    for n, path in enumerate(paths):
        row = copy.deepcopy(template)
        row["run"] = f"20261005T0000{n:02d}-c0c0c{n}"
        row["project"] = path
        tasks.append(row)
    variant["delegated"]["tasks"] = tasks
    project_row = variant["projects"][0]
    variant["projects"] = [{**copy.deepcopy(project_row), "project": path} for path in paths]
    return variant


def _names_said(told: dict, paths: list[str]) -> list[str]:
    """The name each task's line says, in the order of `paths`: what stands between the time and the kind."""
    variant = _with_projects(told, paths)
    lines = report.said(variant)
    names = []
    for n, row in enumerate(variant["delegated"]["tasks"]):
        line = _line_of(lines, row["run"])
        head = f"  {row['run']}  {row['when']}  "
        assert line.startswith(head), line
        kind = row["kind"] or "(no kind given)"
        names.append(line[len(head):line.index(f"  {kind}  ", len(head))])
    return names


def test_three_projects_where_only_two_share_a_last_folder(acme):
    paths = ["/Users/me/Acme/Front End/app", "/Users/me/Acme/Back End/app", "/Users/me/tutor"]
    assert _names_said(acme["told"], paths) == ["Front End/app", "Back End/app", "tutor"]


def test_a_project_whose_name_nobody_shares_reads_exactly_as_today(acme):
    assert _names_said(acme["told"], ["/Users/me/Acme/Front End/app"]) == ["app"]
    assert _names_said(acme["told"], ["/Users/me/one/app", "/Users/me/two/web"]) == ["app", "web"]


def test_the_same_parent_folder_too_goes_one_folder_further_up(acme):
    paths = ["/a/x/app", "/b/x/app", "/c/y/app"]
    assert _names_said(acme["told"], paths) == ["a/x/app", "b/x/app", "y/app"]


def test_where_nothing_short_tells_two_apart_the_full_path_is_said(acme):
    """One path is the end of the other: every shorter name of `/x/app` is also the end of `/a/x/app`."""
    assert _names_said(acme["told"], ["/x/app", "/a/x/app"]) == ["/x/app", "a/x/app"]


def test_the_task_rows_keep_their_widths_with_long_parent_folders(acme):
    """A task's line is not a padded table: nothing pads it to a heading and nothing cuts it. The fuller name
    changes a row by exactly what it adds and nothing else, a space in a folder breaks no column (the
    columns are two spaces apart), and every other field stands where it stood."""
    front = "/Users/me/Acme/The Front End Of The Acme Application, Kept Long On Purpose/app"
    back = "/Users/me/Acme/The Back End Of The Acme Application, Kept Long On Purpose/app"
    shared = _with_projects(acme["told"], [front, back])
    alone = _with_projects(acme["told"], ["/Users/me/one", "/Users/me/two"])
    shared_lines, alone_lines = report.said(shared), report.said(alone)
    for n, (fuller, plain_name) in enumerate([
            ("The Front End Of The Acme Application, Kept Long On Purpose/app", "one"),
            ("The Back End Of The Acme Application, Kept Long On Purpose/app", "two")]):
        run_id = shared["delegated"]["tasks"][n]["run"]
        with_fuller, without = _line_of(shared_lines, run_id), _line_of(alone_lines, run_id)
        assert with_fuller == without.replace(f"  {plain_name}  ", f"  {fuller}  ", 1), (with_fuller, without)
        assert len(with_fuller) - len(without) == len(fuller) - len(plain_name)
        assert with_fuller.split("  ") == [part if part != plain_name else fuller for part in without.split("  ")]
    # Every line that is not a task's own is the same in both reports, but the Projects section's paths.
    others = [line for line in shared_lines if line not in _task_lines(shared_lines)]
    others_alone = [line for line in alone_lines if line not in _task_lines(alone_lines)]
    assert len(others) == len(others_alone)
    assert [line for line in others if "/Users/me/" not in line] == \
           [line for line in others_alone if "/Users/me/" not in line]


def test_a_per_project_report_still_leaves_the_project_off_each_line(acme):
    here = routemark.report_said(acme["machine"], project=acme["repos"]["Front End"])
    assert here.returncode == 0, here.stdout + here.stderr
    line = _line_of(here.stdout.splitlines(), acme["runs"]["Front End"])
    assert "  app  " not in line and "Front End" not in line, line


def test_the_fuller_name_is_made_of_text_that_has_been_through_the_remover(acme):
    """A folder's name can be a credential's shape: the name is worked out from the report's own return,
    which has been through the remover once, whole. The stand-in is synthetic."""
    secret = "sk-ant-api03-" + "C" * 80
    paths = [f"/Users/me/{secret}/app", "/Users/me/other/app"]
    variant = report.credentials.redact_all(_with_projects(acme["told"], paths))
    lines = report.said(variant)
    text = "\n".join(_line_of(lines, row["run"]) for row in variant["delegated"]["tasks"])
    assert secret not in "\n".join(lines) and "C" * 20 not in "\n".join(lines), lines
    assert "  [removed]/app  " in text and "  other/app  " in text, text


# ---------------------------------------------------------------- the console's page

FAN = "/private/tmp/rm-r23-fan/proj"
DEMO = "/private/tmp/rm-demo/proj"
WORKTREE = "/Users/someone/Production/routemark/.claude/worktrees/wf_2abede9c-a4e-2"

# Every place the page shows a project's name, read off one set of documents; `swap` moves the fixture's
# two `proj` projects to other paths first. (The fixtures' waiting entries and live runs are all DEMO's;
# the run document is FAN's.)
PAGE_NAMES = r"""
function swap(docs, pairs) {
  let text = JSON.stringify(docs);
  for (const [from, to] of pairs) {
    text = text.split(JSON.stringify(from).slice(1, -1)).join(JSON.stringify(to).slice(1, -1));
  }
  return JSON.parse(text);
}
function names(pairs) {
  const docs = swap(copy(Object.assign({}, ALL, {run: {[runDoc.run]: runDoc}})), pairs);
  const o = at("#overview", docs).page;
  const w = at("#waiting", docs).page;
  const rp = at("#runs", docs).page;
  const p = at("#projects", docs).page;
  const run = at("#run-" + runDoc.run, docs).page;
  mod.draw(at("#overview", docs));
  const brief = withClass(hosts.view, "brief-queue")[0];
  const lead = withClass(brief, "brief-note")[0].textContent.split(" ·")[0];
  mod.draw(at("#waiting", docs));
  const queue = withClass(hosts.view, "queue-line").map(textsOf).filter(row => row[0] !== "Skills");
  mod.draw(at("#run-" + runDoc.run, docs));
  const out = {
    projects: p.table.rows.map(r => [r.name, r.href]),
    overviewProjects: o.projects.rows.map(r => r.name),
    running: o.tiles.running.where,
    runningRows: o.running.rows.map(r => r.project),
    lead, queue: queue.map(row => row[1]),
    waiting: w.items.filter(i => i.kind !== "skills").map(i => [i.project, i.title.split(" · ")[0]]),
    detail: w.detail.heading.split(": ")[0],
    finished: rp.finished.rows.map(r => r.project),
    decisions: rp.decisions.map(r => r.project),
    runCrumb: run.crumbs[1].label,
    renderedCrumb: textsOf(withClass(hosts.view, "crumbs")[0])[2],
    projectPages: p.table.rows.map(r => at("#" + r.href, docs).page.name),
    disk: at("#machine", docs).page.disk.rows.map(r => r.name),
  };
  return out;
}
"""


def _page(pairs):
    return node_view(FAKE_DOM + PAGE_NAMES + f"emit(names({json.dumps(pairs)}));")


def _every_name_of(out, demo, fan):
    """Everything the page says of DEMO's runs is `demo`, of FAN's run `fan`."""
    assert out["running"] == "On " + demo, out["running"]
    assert set(out["runningRows"]) == {demo}, out
    assert out["lead"] == demo and set(out["queue"]) == {demo}, out
    assert {name for name, _ in out["waiting"]} == {demo} and {title for _, title in out["waiting"]} == {demo}, out
    assert out["detail"] == demo, out
    assert set(out["finished"]) == {demo}, out
    assert set(out["decisions"]) <= {demo}, out
    assert out["runCrumb"] == fan and out["renderedCrumb"] == fan, out


def test_on_the_page_two_projects_sharing_a_last_folder_each_say_their_parent_folder():
    """RED before the change: the fixtures' two `proj` projects were both `proj` everywhere on the page.
    This is also the three-project case: the worktree's name nobody shares, and it reads as today."""
    out = _page([])
    assert out["projects"] == [["rm-r23-fan/proj", "project-proj"], ["rm-demo/proj", "project-proj~2"],
                               ["wf_2abede9c-a4e-2", "project-wf_2abede9c-a4e-2"]], out
    assert out["overviewProjects"] == [name for name, _ in out["projects"]]
    assert out["projectPages"] == [name for name, _ in out["projects"]]
    _every_name_of(out, "rm-demo/proj", "rm-r23-fan/proj")


def test_on_the_page_his_acme_shape_reads_front_end_and_back_end():
    out = _page([[FAN, "/Users/me/Acme/Front End/app"], [DEMO, "/Users/me/Acme/Back End/app"]])
    assert [name for name, _ in out["projects"]] == ["Front End/app", "Back End/app", "wf_2abede9c-a4e-2"], out
    assert [href for _, href in out["projects"]] == ["project-app", "project-app~2",
                                                     "project-wf_2abede9c-a4e-2"], out
    _every_name_of(out, "Back End/app", "Front End/app")


def test_on_the_page_the_same_parent_folder_too_goes_one_folder_further_up():
    out = _page([[FAN, "/a/x/app"], [DEMO, "/b/x/app"]])
    assert [name for name, _ in out["projects"]] == ["a/x/app", "b/x/app", "wf_2abede9c-a4e-2"], out
    _every_name_of(out, "b/x/app", "a/x/app")


def test_on_the_page_where_nothing_short_tells_two_apart_the_full_path_is_said():
    out = _page([[FAN, "/x/app"], [DEMO, "/a/x/app"]])
    assert [name for name, _ in out["projects"]] == ["/x/app", "a/x/app", "wf_2abede9c-a4e-2"], out
    _every_name_of(out, "a/x/app", "/x/app")


def test_on_the_page_a_project_whose_name_nobody_shares_reads_exactly_as_today():
    out = _page([[DEMO, "/private/tmp/rm-demo/other"]])
    assert out["projects"] == [["proj", "project-proj"], ["other", "project-other"],
                               ["wf_2abede9c-a4e-2", "project-wf_2abede9c-a4e-2"]], out
    assert out["disk"] == ["wf_2abede9c-a4e-2"]
    _every_name_of(out, "other", "proj")


def test_two_same_named_projects_running_at_once_are_two_names_on_the_running_tile():
    """RED before the change: the tile put the names in a set, and two `proj` projects read "On proj"."""
    out = node_view(PAGE_NAMES + f"""
const docs = copy(ALL);
docs.runs.runs[1].project = {json.dumps(FAN)};
emit(at("#overview", docs).page.tiles.running.where);
""")
    assert out == "On rm-demo/proj and rm-r23-fan/proj", out


def test_the_page_adds_no_key_to_any_document_it_reads():
    """The page works the fuller name out from the `project` paths its documents already carry."""
    out = node_view(r"""
const before = JSON.stringify(ALL);
at("#overview"); at("#projects"); at("#waiting"); at("#runs");
emit(JSON.stringify(ALL) === before);
""")
    assert out is True
