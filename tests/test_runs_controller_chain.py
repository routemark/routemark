"""F20 of the 0.1.0b6 trial: the Controller of a continuation, in `routemark runs` and on its record.

A continuation (a run started with `--after`) was listed with "Controller: not recorded" although
the chain's first attempt recorded one, and although the console's Done section, reading the same
records through `progress._who_started_it`, named it. `runs` now asks that same walk. And a
Controller that carries a chain on and says who it is (`--controller`) is now recorded on the
continuation itself, so the walk finds the nearest name first.
"""

from __future__ import annotations

import json

from routemark import cli, credentials

from test_console import judged, plant, review, rid  # noqa: F401  (helpers)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)
from test_delegate import again, go, ready, record_of, reviewed  # noqa: F401  (fixtures/helpers)


def listed(capsys) -> tuple[str, dict]:
    assert cli.main(["runs"]) == 0
    text = capsys.readouterr().out
    assert cli.main(["runs", "--json"]) == 0
    return text, json.loads(capsys.readouterr().out)


# --- F20: the Controller of a continuation ------------------------------------------------


def test_a_continuation_is_listed_with_the_controller_its_first_attempt_recorded(machine, capsys):
    first, second = rid(1), rid(2)
    plant(first, judged(controller="claude-code", review=review("fail")))
    # A live continuation that stamped nothing of its own: it carries the chain's Controller.
    plant(second, {"project": "/Users/me/proj", "harness": "opencode", "provider": "p", "model": "m",
                   "started": "2026-09-24T21:00:00+00:00", "after": first})
    text, document = listed(capsys)
    (one,) = document["runs"]
    assert one["run"] == second
    assert one["controller"] == "claude-code", "runs must read the chain the way the console's Done section does"
    assert "Controller: claude-code" in text
    assert "not recorded" not in text


def test_the_nearest_name_on_the_chain_wins(machine, capsys):
    first, second = rid(1), rid(2)
    plant(first, judged(controller="claude-code", review=review("fail")))
    plant(second, {"project": "/Users/me/proj", "harness": "opencode", "provider": "p", "model": "m",
                   "started": "2026-09-24T21:00:00+00:00", "after": first, "controller": "codex"})
    _, document = listed(capsys)
    (one,) = document["runs"]
    assert one["controller"] == "codex"


def test_a_continuation_started_with_a_controller_records_that_name(ready):
    """A different Controller can carry a chain on (Codex continuing Claude Code's): it is recorded."""
    machine, _ = ready
    first = reviewed(ready, controller="claude-code")
    second, _ = again(ready, first, controller="other")
    assert second["controller"] == "other"
    assert record_of(machine, second["run"])["controller"] == "other"
    assert record_of(machine, first["run"])["controller"] == "claude-code"


def test_a_continuations_controller_is_redacted_like_a_first_attempts(ready):
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here so no literal sits in the repository
    first = reviewed(ready, controller="claude-code")
    second, _ = again(ready, first, controller=key)
    assert key not in json.dumps(second)
    assert second["controller"] == credentials.REMOVED
