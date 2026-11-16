"""Review of `work/round-1009-3` (TEAM-1, `routemark summary`): what the reviewer could show failing.

The test FAILED on the builder's branch as committed (5d54ca33) as a strict xfail; the mark came
off with the fix pass's fix (anything `project.load` raises is read as no opt-in; since M1's fix pass
that is `project._as_the_file_stands`, the one read of the file). Nothing here spells a flag, a
sentence Routemark prints or a path inside the state home: the command goes through the driver, as a
user types it.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture: the pretend machine)

STARTED = "2026-09-24T20:00:00+00:00"


def _run(project_path, **facts):
    return {"project": project_path, "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
            "started": STARTED, **facts}


def test_one_projects_malformed_checks_line_does_not_take_the_whole_machines_summary_down(machine):
    """The builder's report: 'a file that is not there, does not parse or cannot be opened is no opt-in'.
    A file that parses, with `checks` where `[checks]` was meant, is none of those three."""
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    where = repo / routemark.the_project_file()
    where.write_text('containment = "open"\ndata_policy = "unrestricted"\nchecks = "pytest -q"\n')
    routemark.a_record_holding(machine, _run(str(repo.resolve()), contract={"task": "the task"}))
    # Another project on the same machine, well formed: its facts are what the summary is for.
    routemark.a_record_holding(machine, _run("/elsewhere/app"))

    done, document = routemark.summary(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert {task["project"] for task in document["tasks"]} == {repo.name, "app"}
    assert all("task" not in task for task in document["tasks"]), "a file read as no opt-in sent the text"

    with routemark.console(machine) as running:
        running.let_in()
        status, _, body = running.ask(routemark.console_summary_document())
        assert status == 200, f"the console answered {status}: {body!r}"
