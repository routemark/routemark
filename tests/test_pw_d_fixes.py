"""Track D, the FIX round (2026-09-27): closing the reviewer's proven findings on the
paperwork round's default (DISC-2, `discover.default_combination`, `discover.remember`).

Each test below proves one finding from the reviewer's list, so it fails on the code as the
paperwork round left it and passes once the finding is closed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import discover  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _a_project(machine, name="project"):
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _used_dir(machine) -> Path:
    """The `used/` directory, marking the state home as Routemark's own first (INST-2): a home
    planted by hand, never opened by Routemark itself, reads as somebody else's."""
    machine.state.mkdir(parents=True, exist_ok=True)
    marker = machine.state / "routemark-home.toml"
    if not marker.is_file():
        marker.write_text("# Routemark keeps its state in this directory.\nlayout = 1\n")
    used = machine.state / "used"
    used.mkdir(exist_ok=True)
    return used


# --- finding 1 & 2: a per-project memory that a later run elsewhere does not erase ----------


def test_working_elsewhere_afterwards_does_not_make_this_project_forget_its_own_last(machine):
    """Finding 1, proven: fake-model-two works on P, then fake-model on P, then fake-model on Q.
    The last combination that worked ON P is fake-model (it ran there after fake-model-two did),
    and delegating on P with no flags must still say fake-model -- not fake-model-two, which the
    single-project-field bug picked because fake-model's own project field had been overwritten
    to Q."""
    machine.install_fake_harness()
    p = _a_project(machine, "p")
    q = _a_project(machine, "q")

    done, _ = routemark.delegate(machine, p, harness="opencode", provider="fakeprovider",
                                  model="fake-model-two")
    assert done.returncode == 0
    done, last_on_p = routemark.delegate(machine, p, harness="opencode", provider="fakeprovider",
                                          model="fake-model")
    assert done.returncode == 0
    done, _ = routemark.delegate(machine, q, harness="opencode", provider="fakeprovider",
                                  model="fake-model")
    assert done.returncode == 0

    said = routemark.delegate_said(machine, p, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    top = said.stdout.splitlines()[0]
    assert "fake-model" in top and "fake-model-two" not in top, top
    assert "this project" in top, top
    assert last_on_p["run"] in top, top


def test_a_newer_combination_elsewhere_does_not_beat_this_project_s_own(machine):
    """Finding 2: A works on P, then B works on Q. Delegating on P with no flags still says A and
    "this project", not B (which is newer only on the machine as a whole)."""
    machine.install_fake_harness()
    p = _a_project(machine, "p")
    q = _a_project(machine, "q")

    done, a = routemark.delegate(machine, p, harness="opencode", provider="fakeprovider",
                                  model="fake-model")
    assert done.returncode == 0
    done, _ = routemark.delegate(machine, q, harness="opencode", provider="fakeprovider",
                                  model="fake-model-two")
    assert done.returncode == 0

    said = routemark.delegate_said(machine, p, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    top = said.stdout.splitlines()[0]
    assert "fake-model" in top and "fake-model-two" not in top, top
    assert "this project" in top, top
    assert a["run"] in top, top


# --- finding 3: what is read from the used file is said as data, and run only when it looks like one --


def test_a_run_field_that_does_not_look_like_a_run_id_is_never_printed(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    used = _used_dir(machine)
    project_key = str(Path(repo).resolve())
    (used / "opencode--fakeprovider--fake-model.json").write_text(json.dumps({
        "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
        "last_used": "2026-09-01T00:00:00+00:00", "run": "not-a-run-id\nEVIL SECOND LINE",
        "projects": {project_key: {"last_used": "2026-09-01T00:00:00+00:00",
                                    "run": "not-a-run-id\nEVIL SECOND LINE"}},
    }))
    said = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    first_line = said.stdout.splitlines()[0]
    assert "EVIL SECOND LINE" not in first_line
    assert "(run" not in first_line, first_line


def test_the_run_field_and_names_read_from_the_used_file_are_passed_through_as_data(machine):
    """Unlike discover's own output, the first line used to print harness/provider/model/run
    straight off the file. A control character in a name must come out escaped, the way
    `progress._as_data` writes everything else read off a record."""
    machine.install_fake_harness()
    repo = _a_project(machine)
    used = _used_dir(machine)
    project_key = str(Path(repo).resolve())
    (used / "weird.json").write_text(json.dumps({
        "harness": "opencode", "provider": "fake\x07provider", "model": "fake-model",
        "last_used": "2026-09-01T00:00:00+00:00",
        "projects": {project_key: {"last_used": "2026-09-01T00:00:00+00:00"}},
    }))
    said = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None)
    # The bogus provider name is real enough to make the harness itself refuse it once it is
    # actually asked -- that is not what this test is about. It is about the FIRST line, printed
    # before any of that: the control character read off the used file must never reach it raw.
    assert said.stdout, said.stdout + said.stderr
    first_line = said.stdout.splitlines()[0]
    assert "No --harness/--provider/--model given" in first_line, first_line
    assert "\x07" not in first_line, repr(first_line)


# --- finding 4: a used file that does not parse is skipped, said, and never a traceback ------


def test_a_used_file_that_does_not_parse_is_skipped_not_a_traceback(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, first = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                      model="fake-model")
    assert done.returncode == 0
    bad = machine.state / "used" / "zzz-broken.json"
    bad.write_text("{not valid json at all")

    said = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    assert "Traceback" not in said.stderr, said.stderr
    assert "zzz-broken.json" in said.stdout, said.stdout
    assert "skipped" in said.stdout.lower(), said.stdout


def test_a_used_file_missing_a_name_is_skipped_not_a_traceback(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, first = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                      model="fake-model")
    assert done.returncode == 0
    incomplete = machine.state / "used" / "zzz-incomplete.json"
    incomplete.write_text(json.dumps({"harness": "opencode", "provider": "fakeprovider"}))

    said = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    assert "Traceback" not in said.stderr, said.stderr
    assert "zzz-incomplete.json" in said.stdout, said.stdout


# --- finding 5: the partial-set Problem fills in what it already knows -----------------------


def test_the_partial_set_problem_fills_in_the_project_task_and_given_names(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    task = Path(machine.tmp) / "task.toml"
    task.write_text('task = "do the thing"\n')

    done = routemark._run(machine, "delegate", "--project", str(repo), "--task", str(task),
                          "--harness", "opencode")
    assert routemark.problem(done), done.stdout + done.stderr
    assert str(repo) in done.stderr, done.stderr
    assert str(task) in done.stderr, done.stderr
    assert "--harness opencode" in done.stderr or "--harness 'opencode'" in done.stderr, done.stderr
    # The two names not given are named blanks, said beside the command (round of 2026-10-05).
    assert '--provider "$PROVIDER" --model "$MODEL"' in done.stderr, done.stderr


# --- finding 6: --help says all-three-or-none, plainly -------------------------------------


def test_delegate_help_says_all_three_or_none(machine):
    done = routemark._run(machine, "delegate", "--help")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "required, unless --after" not in done.stdout, done.stdout
    joined = " ".join(done.stdout.split())
    assert "all three or none" in joined, done.stdout
    assert "last combination that worked on this project" in joined, done.stdout
    # Moved with the text (the overnight of 2026-10-02, track B2, cut 7): said once, for all three
    # flags, and the requirement id after it is out of `delegate`'s help.
    assert "else on this machine; with --after, that run's" in joined, done.stdout


# --- finding 7: `discover --json` (report()) publishes no new keys --------------------------


def test_report_leaves_the_new_per_project_keys_out_of_what_it_publishes(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, _ = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                  model="fake-model")
    assert done.returncode == 0

    said = routemark._run(machine, "discover", "--json")
    assert said.returncode == 0, said.stdout + said.stderr
    report = json.loads(said.stdout)
    (entry,) = report["used"]
    assert "project" not in entry and "run" not in entry and "projects" not in entry, entry
    assert set(entry) == {"harness", "provider", "model", "last_used", "harness_found", "listed"}, entry
