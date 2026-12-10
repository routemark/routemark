"""Track E of the round of 2026-10-08 (ROU-94): `routemark discover --project` says which remembered
delegate `delegate` will take.

The founder, 2026-10-05, to "Should `routemark discover` say which remembered delegate `delegate` will
take?": "A: yes, in the next small round. One printed line; no stop, setting, default or `--json` key."

The case that showed the gap (two combinations worked on the project, and the earlier of them has
since worked elsewhere) is `tests/test_review_usability_a.py`. Here, the rest of what the line is: it
is read from the one function `delegate` asks (`discover.default_combination`), by the path `delegate`
asks with, and said in the words of `delegate`'s own first line, so the machine-wide fallback is said
as what it is; it is printed only with `--project`, and not at all when nothing is remembered, because
`delegate` then takes none; `--json` gains nothing; and what it says off a used-combination file is
said as data.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from routemark import cli, discover

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

RUN = "20261001T000000-abc123"
KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository
TAKES = "With no --harness/--provider/--model, `routemark delegate` on this project takes "


def _the_line(out: str) -> list[str]:
    return [line for line in out.splitlines() if "`routemark delegate`" in line]


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


@pytest.fixture
def here(tmp_path, monkeypatch):
    """This process as a pretend machine (its own HOME, PATH and state home, no harness), and a folder
    to name as the project: `discover` reads what is remembered for a path and asks nothing of the folder."""
    (tmp_path / "bin").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    project = tmp_path / "p"
    project.mkdir()
    return project.resolve()


def _said(capsys, *args) -> str:
    assert cli.main(["discover", *args]) == 0
    return capsys.readouterr().out


# --- the line, in full, and where it is ---------------------------------------------------------------


# MOVED 2026-12-09 (ROU-220, DECIDE-3 as the founder reworded it): the pick's own record on the project is said on
# one line after this one, so this line is the next-to-last.
NO_RECORD_HERE = "It has no record of its own on this project yet."


def test_the_line_is_the_next_to_last_and_names_this_projects_own_last_and_its_run(here, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(here), run=RUN)
    out = _said(capsys, "--project", str(here))
    assert out.splitlines()[-1] == NO_RECORD_HERE, out
    assert out.splitlines()[-2] == (
        TAKES + f"opencode / fakeprovider / fake-model, the last combination that worked on this project (run {RUN})."), out
    assert len(_the_line(out)) == 1, out


def test_the_machines_last_is_said_as_that_when_nothing_is_remembered_for_this_project(here, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(here.parent / "another"), run=RUN)
    out = _said(capsys, "--project", str(here))
    assert out.splitlines()[-1] == NO_RECORD_HERE, out
    assert out.splitlines()[-2] == (
        TAKES + f"opencode / fakeprovider / fake-model, the last combination that worked on this machine (run {RUN})."), out


def test_the_project_is_found_by_the_path_delegate_asks_with_however_it_was_typed(here, capsys):
    """`delegate` asks with the project's resolved path: the same folder typed another way is that project."""
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(here), run=RUN)
    discover.remember("opencode", "fakeprovider", "fake-model-two", project=str(here.parent / "another"))
    (line,) = _the_line(_said(capsys, "--project", str(here / ".." / "p")))
    assert "fake-model," in line and "worked on this project" in line, line


# --- said only where it is true -----------------------------------------------------------------------


def test_nothing_is_said_when_nothing_is_remembered_because_delegate_then_takes_none(here, capsys):
    out = _said(capsys, "--project", str(here))
    assert _the_line(out) == [], out
    assert "On this project: nothing delegated on record yet." in out, out


def test_nothing_is_said_without_a_project(here, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(here), run=RUN)
    assert _the_line(_said(capsys)) == []
    assert _the_line(_said(capsys, "--models", "fakeprovider")) == []
    assert _the_line(_said(capsys, "--project", str(here), "--models", "fakeprovider")) == []


def test_the_json_gains_no_key(here, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model", project=str(here), run=RUN)
    out = _said(capsys, "--json", "--project", str(here))
    found = json.loads(out)
    assert set(found) == {"harnesses", "used"}, found
    assert [set(entry) for entry in found["used"]] == [
        {"harness", "provider", "model", "last_used", "harness_found", "listed", "said"}], found
    assert "routemark delegate" not in out, out


# --- what is read off a used-combination file is said as data ------------------------------------------


def test_a_name_and_a_run_read_off_a_used_file_are_said_as_data(here, capsys):
    """Somebody's own typing: a control character is escaped, a credential-shaped name is not printed,
    and a `run` that is not shaped like a run id is not said at all, as on `delegate`'s first line."""
    discover.remember("opencode", "fake\x07provider", KEY, project=str(here), run="not-a-run-id\nA SECOND LINE")
    out = _said(capsys, "--project", str(here))
    (line,) = _the_line(out)
    assert line.startswith(TAKES + "opencode / fake\\x07provider / "), line
    assert "\x07" not in out and KEY not in out and "A SECOND LINE" not in out, out
    assert "(run" not in line and line.endswith("the last combination that worked on this project."), line


# --- the same words as `delegate`'s own first line, for the fallback too -------------------------------


def test_the_fallback_is_named_in_the_words_of_delegates_own_first_line(machine):
    """Nothing has worked on P and fake-model-two worked on Q: `discover --project P` and the first line
    of `routemark delegate` on P name the same combination, from the same place, by the same run."""
    machine.install_fake_harness()
    p, q = machine.new_repo("p"), machine.new_repo("q")
    for repo in (p, q):
        assert routemark.add_project(machine, repo).returncode == 0
    done, on_q = routemark.delegate(machine, q, harness="opencode", provider="fakeprovider", model="fake-model-two")
    assert done.returncode == 0

    shown = routemark._run(machine, "discover", "--project", str(p))
    assert shown.returncode == 0, shown.stdout + shown.stderr
    said = routemark.delegate_said(machine, p, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    top = said.stdout.splitlines()[0]
    assert "fake-model-two" in top and "this machine" in top and on_q["run"] in top, top

    (line,) = _the_line(shown.stdout)
    assert line == TAKES + top.split(": using ", 1)[1], f"{line}\n--- delegate's first line ---\n{top}"
