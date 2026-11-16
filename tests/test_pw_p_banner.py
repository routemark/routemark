"""Track P of the paperwork round: the delegate's opening lines say each fact once, briefly.

A Controller re-reads everything a command printed on every later call. The hidden acceptance's
note on an open project was 260 characters; it keeps its two facts (JUDGE-2: kept with the run and
never in the copy or the prompt; on an open project, out of the way, not out of reach) in fewer.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


def test_the_hidden_note_on_an_open_project_is_one_short_line(tmp_path):
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    hidden = routemark.hidden_acceptance(machine, ["true"])
    done, _ = routemark.delegate(machine, repo, hidden=hidden)
    assert done.returncode == 0, done.stdout + done.stderr
    (note,) = [line for line in done.stderr.splitlines() if "hidden acceptance" in line.lower()]
    assert "out of the way" in note and "out of reach" in note, note
    assert len(note) <= 160, (len(note), note)
