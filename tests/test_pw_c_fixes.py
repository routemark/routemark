"""Track C, the paperwork round's ONE Codex verification round (2026-09-27): closing five findings
proven against `discover.py` and the defaulting block at the start of `delegate.run`.

Each test below proves one finding, so it fails on the code as the fix round (Track D) left it
and passes once the finding is closed.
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


# --- finding 1: invalid UTF-8 in a used file must not stop the record from ending -------------


def test_invalid_utf8_in_the_used_file_does_not_stop_the_record_from_ending(machine):
    """A run that did work always ends with `ended` and an exit code, whatever `remember` finds
    sitting in the used file it reads on the way (the reviewer's finding: invalid UTF-8 there
    once raised THROUGH `_finish` and left the run's own record unfinished)."""
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, first = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                     model="fake-model")
    assert done.returncode == 0, done.stdout + done.stderr

    (path,) = list((machine.state / "used").glob("*.json"))
    path.write_bytes(b"\xff\xfe not valid utf-8 at all, and not json either")

    done, second = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                      model="fake-model")
    assert done.returncode == 0, done.stdout + done.stderr
    assert second.get("ended"), second
    assert "exit_code" in second, second


def test_an_unreadable_used_file_is_treated_as_absent_and_a_fresh_one_is_written(machine):
    """`remember`'s own half of finding 1: given a used file it cannot read at all, it does not
    raise -- it writes a fresh one, as though none had been there."""
    machine.install_fake_harness()
    repo = _a_project(machine)
    _used_dir(machine)

    (machine.state / "used").mkdir(exist_ok=True)
    path = machine.state / "used" / "opencode--fakeprovider--fake-model.json"
    path.write_bytes(b"\xff\xfe garbage")

    done, account = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                       model="fake-model")
    assert done.returncode == 0, done.stdout + done.stderr
    written = json.loads(path.read_text())
    assert written["harness"] == "opencode"
    assert written["provider"] == "fakeprovider"
    assert written["model"] == "fake-model"


# --- finding 2: a used file is opened without following a link, as a plain file, capped -------


def test_a_symlink_to_a_valid_outside_file_is_skipped(machine, monkeypatch):
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    used = _used_dir(machine)
    outside = machine.tmp / "outside.json"
    outside.write_text(json.dumps({
        "harness": "opencode", "provider": "fakeprovider", "model": "sneaky-model",
        "last_used": "2026-09-01T00:00:00+00:00",
    }))
    (used / "linked.json").symlink_to(outside)

    discover.remember("opencode", "fakeprovider", "real-model", project="/p",
                      run="20260901T000000-aaaaaa")
    default = discover.default_combination("/p")
    assert default is not None
    assert default["model"] == "real-model", default
    assert "sneaky-model" not in json.dumps(discover.used())


def test_a_directory_named_dot_json_is_skipped(machine, monkeypatch):
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    used = _used_dir(machine)
    (used / "x.json").mkdir()

    discover.remember("opencode", "fakeprovider", "real-model", project="/p",
                      run="20260901T000000-aaaaaa")
    default = discover.default_combination("/p")
    assert default is not None
    assert default["model"] == "real-model", default


def test_an_oversized_used_file_is_skipped(machine, monkeypatch):
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    used = _used_dir(machine)
    huge = {
        "harness": "opencode", "provider": "fakeprovider", "model": "huge-model",
        "last_used": "2026-09-01T00:00:00+00:00", "padding": "x" * (discover._USED_FILE_CAP + 1000),
    }
    (used / "huge.json").write_text(json.dumps(huge))

    discover.remember("opencode", "fakeprovider", "real-model", project="/p",
                      run="20260901T000000-aaaaaa")
    default = discover.default_combination("/p")
    assert default is not None
    assert default["model"] == "real-model", default


# --- finding 3: distinct combinations never share a file and never merge maps -----------------


def test_distinct_combinations_that_sanitize_to_the_same_text_do_not_share_a_file(machine, monkeypatch):
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    discover.remember("opencode", "provider", "org/model", project="/p", run="20260901T000000-aaaaaa")
    discover.remember("opencode", "provider", "org_model", project="/q", run="20260901T000000-bbbbbb")

    default_p = discover.default_combination("/p")
    assert default_p is not None
    assert default_p["model"] == "org/model", default_p
    assert default_p["origin"] == "this project", default_p

    default_q = discover.default_combination("/q")
    assert default_q is not None
    assert default_q["model"] == "org_model", default_q
    assert default_q["origin"] == "this project", default_q


def test_distinct_combinations_that_sanitize_to_the_same_text_do_not_share_a_file_reversed(
        machine, monkeypatch):
    """The same proof, the other way round: whichever combination is remembered first, the two
    never end up in the same file."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    discover.remember("opencode", "provider", "org_model", project="/q", run="20260901T000000-bbbbbb")
    discover.remember("opencode", "provider", "org/model", project="/p", run="20260901T000000-aaaaaa")

    default_p = discover.default_combination("/p")
    assert default_p is not None
    assert default_p["model"] == "org/model", default_p
    assert default_p["origin"] == "this project", default_p

    default_q = discover.default_combination("/q")
    assert default_q is not None
    assert default_q["model"] == "org_model", default_q
    assert default_q["origin"] == "this project", default_q


def test_a_file_written_under_a_shared_name_before_the_fix_is_not_merged_into(machine, monkeypatch):
    """A file already sitting under the pre-fix shared name, for a DIFFERENT combination, is never
    merged into: `remember` only merges an existing file's map when that file names exactly this
    combination."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    used = _used_dir(machine)
    # The pre-fix collision: both combinations sanitize to this one name.
    stale = used / "opencode--provider--org_model.json"
    stale.write_text(json.dumps({
        "harness": "opencode", "provider": "provider", "model": "org/model",
        "last_used": "2026-09-01T00:00:00+00:00",
        "projects": {"/other": {"last_used": "2026-09-01T00:00:00+00:00"}},
    }))

    discover.remember("opencode", "provider", "org_model", project="/q", run="20260901T000000-cccccc")
    default_other = discover.default_combination("/other")
    # /other's memory belonged to org/model, not org_model, and the stale file's map was not
    # merged into on org_model's behalf: /other's own entry in it is gone, not carried forward, so
    # nothing now answers "this project" for /other (a machine-wide fallback may still name
    # org_model, since it is the only entry left on this machine, but never as /other's own).
    assert default_other is None or default_other["origin"] != "this project", default_other

    default_q = discover.default_combination("/q")
    assert default_q is not None
    assert default_q["model"] == "org_model" and default_q["origin"] == "this project", default_q


# --- finding 4: the default's announcement is the FIRST line `delegate` prints ----------------


def test_the_announcement_is_the_first_line_even_with_a_damaged_file_present(machine):
    machine.install_fake_harness()
    repo = _a_project(machine)
    done, first = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider",
                                     model="fake-model")
    assert done.returncode == 0, done.stdout + done.stderr

    bad = machine.state / "used" / "zzz-broken.json"
    bad.write_text("{not valid json at all")

    said = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    lines = said.stdout.splitlines()
    assert lines, said.stdout
    assert lines[0].startswith("No --harness/--provider/--model given"), lines[0]
    assert "zzz-broken.json" in said.stdout, said.stdout
    assert "skipped" in said.stdout.lower(), said.stdout


# --- finding 5: the intermediate schema's compatibility branches are gone; main's shape still reads --


def test_a_file_with_only_main_s_own_fields_still_reads(machine, monkeypatch):
    """Files written by main (harness, provider, model, last_used only, no project, no run, no
    projects map) still read: this is what every used file main has ever written looks like."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    used = _used_dir(machine)
    (used / "opencode--fakeprovider--fake-model.json").write_text(json.dumps({
        "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
        "last_used": "2026-09-01T00:00:00+00:00",
    }))
    default = discover.default_combination("/wherever")
    assert default is not None
    assert default["harness"] == "opencode" and default["model"] == "fake-model"
    assert default["origin"] == "this machine"
    assert default.get("run") is None


def test_a_top_level_project_and_run_field_are_no_longer_read_as_a_map(machine, monkeypatch):
    """The intermediate schema this round's first draft wrote (top-level `project`/`run` migrated
    into the map) was never written by main, and reading it as a per-project match is removed: such
    an entry is read only by the machine-wide fallback, never as "this project"."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    used = _used_dir(machine)
    (used / "opencode--fakeprovider--fake-model.json").write_text(json.dumps({
        "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
        "last_used": "2026-09-01T00:00:00+00:00",
        "project": "/p", "run": "20260901T000000-aaaaaa",
    }))
    default = discover.default_combination("/p")
    assert default is not None
    assert default["origin"] == "this machine", default
