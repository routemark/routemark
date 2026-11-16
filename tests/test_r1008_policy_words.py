"""Who opens a sandboxed project, in the words of the two stops that mention it (the round of 2026-10-08).

Opening a sandboxed project changes a project's policy, which the charter lists as never automatic,
and the founder confirmed on 2026-10-07 that it waits for him in every mode a Controller works in.
The loop skill tells a Controller to do what Routemark prints. Two stops printed "set containment =
"open" ..." as one of two things to do next, with no word on whose decision that is: Codex's narrow
re-check of the round's `readable` fix found them. Each now says it is the user's own decision.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from routemark import delegate, sandbox
from routemark.errors import Problem, Refusal

THE_USERS = "so it is the user's own decision, in every mode a Controller works in"
AN_ORDER = ('Or set containment = "open"', 'if this work does not need the sandbox, set containment')


def _says_whose_it_is(next_action: str) -> None:
    flat = " ".join(next_action.split())
    assert THE_USERS in flat, f"the stop does not say whose decision opening the project is: {flat}"
    assert 'containment = "open"' in flat, f"the stop no longer says how the project is made open: {flat}"
    for order in AN_ORDER:
        assert order not in flat, f"the stop still tells its reader to open the project: {flat}"
    assert "what the user can see, their files and their network alike" in flat, flat


def test_a_harness_that_cannot_run_sandboxed_does_not_tell_its_reader_to_open_the_project(tmp_path):
    """`delegate`'s stop for a harness with nothing said about a sandbox (Prime, today)."""
    no_sandbox_said = SimpleNamespace(look=lambda: None)  # an adapter with no `inside_a_sandbox`
    chosen = SimpleNamespace(root=Path(tmp_path))
    with pytest.raises(Problem) as stopped:
        delegate._what_a_sandboxed_harness_must_reach(no_sandbox_said, "prime", chosen)
    _says_whose_it_is(stopped.value.next_action)
    assert "Give this task to a harness that can run sandboxed" in stopped.value.next_action


def test_on_an_image_project_the_same_stop_names_the_fence_it_is_on(tmp_path):
    """The same stop on an image project (ROU-200) says the container, not the sandbox, and is still the user's."""
    no_sandbox_said = SimpleNamespace(look=lambda: None)
    chosen = SimpleNamespace(root=Path(tmp_path), containment="image")
    with pytest.raises(Problem) as stopped:
        delegate._what_a_sandboxed_harness_must_reach(no_sandbox_said, "prime", chosen)
    said = " ".join(stopped.value.message.split())
    assert said.startswith("prime cannot run on an image project yet: "), said
    assert "from inside a container" in said and "inside a container it has a private home" in said, said
    assert "sandbox" not in said, said
    _says_whose_it_is(stopped.value.next_action)
    assert "Give this task to a harness that can run in a container" in stopped.value.next_action
    assert "does not need the container" in stopped.value.next_action and "sandbox" not in (
        stopped.value.next_action), stopped.value.next_action


def test_an_operating_system_with_no_sandbox_does_not_tell_its_reader_to_open_the_project(tmp_path, monkeypatch):
    """SAFE-3's stop: a sandboxed project where Routemark has no sandbox it can use."""
    monkeypatch.setattr(sandbox, "available", lambda: False)
    with pytest.raises(Refusal) as stopped:
        sandbox.prepare(tmp_path / "w", tmp_path / "outside")
    assert stopped.value.requirement == "SAFE-3"
    _says_whose_it_is(stopped.value.next_action)
