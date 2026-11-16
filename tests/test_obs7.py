"""OBS-7: a run records, at the moment it starts, the Controller that started it.

Today the Controller is worked out at reading time from whose session record is
present, which answers nothing once that record is gone. These tests are about
the field being written at the start of a run, beside the harness, provider and
model, so a run can be traced end to end afterwards. They are ordinary GREEN
tests; the census (tests/charter/) is a separate matter and is not touched here.
"""

from __future__ import annotations

import json

from routemark import credentials
from test_discover import machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401
from test_delegate import ready, go, reviewed, again, record_of  # noqa: F401


def test_a_first_attempt_records_the_named_controller(ready):
    """The Controller says who it is (`--controller`), and that is kept as a fact."""
    machine, _ = ready
    account, _ = go(ready, controller="claude-code")
    assert account["controller"] == "claude-code"
    # On disk, not only in the returned account: the run is traceable from its record.
    assert record_of(machine, account["run"])["controller"] == "claude-code"


def test_the_controller_name_is_free_text_and_redacted(ready):
    """A free-text name (a person could paste a key into the flag), so it goes through
    the remover the way the harness, provider and model already do (SAFE-4)."""
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here so no literal sits in the repository
    account, _ = go(ready, controller=key)
    assert key not in json.dumps(account)
    assert account["controller"] == credentials.REMOVED


def test_when_no_controller_is_known_it_is_recorded_as_not_known(ready):
    """No `--controller`, and the pretend machine keeps no Controller session, so the
    machine does not say. The field is present -- distinguishing a run that recorded
    "not known" from an older record that predates OBS-7 -- and its value is None, never
    a guess."""
    account, _ = go(ready)
    assert "controller" in account
    assert account["controller"] is None


def test_a_continuation_reads_the_controller_off_the_run_it_carries_on(ready):
    """A fact on the FIRST attempt, the way the task's marks are. A continuation TOLD no
    Controller does not stamp one; it reads it from the run it carries on. (Told one, it
    records it, because another Controller can carry a chain on: test_runs_controller_chain.)"""
    machine, _ = ready
    first = reviewed(ready, controller="claude-code")
    second, _ = again(ready, first)
    assert "controller" not in second, "a continuation carries the controller from its first attempt, not its own"
    assert record_of(machine, first["run"])["controller"] == "claude-code"


def test_the_command_line_passes_the_controller_through(ready, capsys):
    """`routemark delegate --controller NAME` reaches the record, so a skill can pass it."""
    from routemark import cli
    from test_delegate import contract
    _, repo = ready
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(ready[0])),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model",
                     "--controller", "codex", "--json"]) == 0
    account = json.loads(capsys.readouterr().out)
    assert account["controller"] == "codex"
