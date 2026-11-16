"""DELEG-10 (the paperwork round's added default, 2026-09-27 founder answers): a `--hidden` file
that does NOT end `.toml` is refused, when the task is DELEGATED and before any run record or copy
is made, if it parses as TOML and holds a checks shape -- a top-level `commands` list of strings,
or one under `[checks]` -- rather than being run as a script and only failing at judgement, which
is late. No new `raise Problem` site: the existing one in `delegate.read_hidden_script` carries the
extra reason, the way `_the_reason_to_carry_on` already carries several behind one raise.

A real script that merely happens to parse as TOML but holds no checks shape (no `commands` list of
strings, top level or under `[checks]`) is not refused.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from routemark.errors import Problem
from test_delegate import contract, go, ready  # noqa: F401  (fixtures and helpers)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401


def script(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return path


def test_a_checks_file_saved_under_the_wrong_name_is_refused_before_delegating(ready):
    machine, _ = ready
    checks_txt = script(machine, "checks.txt", 'commands = ["true"]\n')
    with pytest.raises(Problem) as raised:
        go(ready, hidden=checks_txt)
    message = raised.value.message + " " + raised.value.next_action
    assert "checks.txt" in message
    assert "rename" in message.lower() and ".toml" in message
    assert "delegate again" in message.lower()
    # Nothing left behind: no run record, no copy, no working area.
    assert not (machine / "state" / "runs").exists() or not list((machine / "state" / "runs").iterdir())
    assert not (machine / "state" / "work").exists() or not list((machine / "state" / "work").iterdir())


def test_the_refusal_fills_in_the_delegate_again_command_when_the_arguments_are_in_reach(ready):
    machine, _ = ready
    checks_txt = script(machine, "checks.txt", 'commands = ["true"]\n')
    with pytest.raises(Problem) as raised:
        go(ready, hidden=checks_txt)
    fix = raised.value.next_action
    assert "routemark delegate" in fix
    assert "--harness" in fix and "opencode" in fix
    assert "--provider" in fix and "fakeprovider" in fix
    assert "--model" in fix and "fake-model" in fix
    assert "checks.txt.toml" in fix or "checks.toml" in fix


def test_a_checks_shape_under_the_checks_table_is_refused_too(ready):
    machine, _ = ready
    checks_txt = script(machine, "checks.txt", '[checks]\ncommands = ["true", "false"]\n')
    with pytest.raises(Problem):
        go(ready, hidden=checks_txt)


def test_a_py_script_still_passes(ready):
    machine, _ = ready
    py = script(machine, "check.py", "import sys\nsys.exit(0)\n")
    account, _ = go(ready, hidden=py)
    assert account["hidden"] == 1


def test_a_sh_script_still_passes(ready):
    machine, _ = ready
    sh = script(machine, "check-it.sh", "#!/bin/sh\ntrue\n")
    account, _ = go(ready, hidden=sh)
    assert account["hidden"] == 1


def test_a_shebang_script_is_never_parsed_as_toml_even_if_it_could_be(ready):
    """A `#!` first line is never parsed as TOML at all (the founder's boundary)."""
    machine, _ = ready
    sh = script(machine, "check-it.sh", '#!/bin/sh\ncommands = "not real toml either way"\ntrue\n')
    account, _ = go(ready, hidden=sh)
    assert account["hidden"] == 1


def test_commands_present_but_not_a_list_is_a_real_script_not_a_checks_file(ready):
    """The boundary: `commands = 1` parses as TOML and has a `commands` key, but not a LIST of
    strings, so it is not a checks shape and is not refused -- it is run as the plain-text script
    it is (and fails at judgement, its own business, not delegation's)."""
    machine, _ = ready
    odd = script(machine, "check-it", "commands=1\n")
    account, _ = go(ready, hidden=odd)
    assert account["hidden"] == 1


def test_a_single_command_is_still_a_checks_shape_and_is_refused(ready):
    machine, _ = ready
    checks_txt = script(machine, "checks.txt", 'commands = ["only"]\n')
    with pytest.raises(Problem):
        go(ready, hidden=checks_txt)


def test_an_empty_commands_list_is_a_checks_shape_and_is_refused_before_anything_is_made(ready):
    """`commands = []` is the checks shape with nothing in it: a correctly named `.toml` holding it is
    refused as saying nothing to run, so under the wrong name it is refused here, before a run record
    or a copy is made, not taken for a script."""
    machine, _ = ready
    checks_txt = script(machine, "checks.txt", "commands = []\n")
    with pytest.raises(Problem) as raised:
        go(ready, hidden=checks_txt)
    assert "checks.txt" in raised.value.message and ".toml" in raised.value.next_action
    assert not (machine / "state" / "runs").exists() or not list((machine / "state" / "runs").iterdir())
    assert not (machine / "state" / "work").exists() or not list((machine / "state" / "work").iterdir())


def test_an_empty_commands_list_under_the_checks_table_is_refused_too(ready):
    machine, _ = ready
    checks_txt = script(machine, "checks.txt", "[checks]\ncommands = []\n")
    with pytest.raises(Problem):
        go(ready, hidden=checks_txt)


def test_a_commands_list_of_blank_strings_is_still_a_checks_shape_and_is_refused(ready):
    """The rule decided: a `commands` key that is a LIST, whatever it holds, top-level or under
    `[checks]`, is a checks shape (the founder, 2026-09-27). A list whose only entries are blank
    strings is not a valid checks list, but it is still a checks file saved under the wrong name,
    not a real script's own `commands` variable -- and must be refused the same way, before any run
    record or copy is made."""
    machine, _ = ready
    checks_txt = script(machine, "checks.txt", 'commands = ["  "]\n')
    with pytest.raises(Problem) as raised:
        go(ready, hidden=checks_txt)
    message = raised.value.message + " " + raised.value.next_action
    assert "checks.txt" in message
    assert "rename" in message.lower() and ".toml" in message
    assert not (machine / "state" / "runs").exists() or not list((machine / "state" / "runs").iterdir())
    assert not (machine / "state" / "work").exists() or not list((machine / "state" / "work").iterdir())
