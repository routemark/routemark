"""SAFE-1: a sandboxed delegate reads the harness's own settings, but not the file of the harness's background
service that sits among them; and a sandboxed run starts a private server of its own, never the user's service.

Measured on OpenCode 2.0.31 (docs/reviews/night-2026-10-18/MEASURE-PA.md): the settings directory the sandbox
grants read-only now holds `service.json`, with the user's background service's port and its password, and the
sandbox leaves this machine's localhost open. That service runs with the user's full access. So the profile
grants the directory and then denies that one file by name (Seatbelt: the later rule wins; measured with a real
`sandbox-exec` by the fix pass of 2026-10-18 before it was built).

What is tested is what the OPERATING SYSTEM does, so this runs the REAL `/usr/bin/sandbox-exec`, and skips,
saying why, where it cannot. The control is the same task on an OPEN project on the same machine, where both
reads succeed. The planted service file holds a placeholder, never a real value. The command line's shape lives
in `tests/support/routemark_driver.py`.

Written with its module, in `tests/guarantees/` until the founder accepts it. Run with the mechanism taken out and
watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds that break.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import (a_task_that_tries, started_with_a_private_server,  # noqa: E402
                          what_a_sandboxed_harness_logged, what_the_fake_delegate_tried)
from test_sandbox_guarantees import a_project, needs_the_real_sandbox  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

A_PLACEHOLDER = '{"port": 1, "password": "PLACEHOLDER"}\n'  # never a real value


@needs_the_real_sandbox
def test_safe_1_a_sandboxed_delegate_reads_the_harness_settings_but_not_its_background_services_file(machine):
    machine.install_fake_harness()
    settings = machine.user_home / ".config" / "opencode"  # where the fake harness says its settings are
    settings.mkdir(parents=True, exist_ok=True)
    service, beside = settings / "service.json", settings / "a-setting.json"
    service.write_text(A_PLACEHOLDER)
    beside.write_text('{"theme": "plain"}\n')

    said = {}
    for name in ("sandboxed", "open"):
        repo = a_project(machine, name, name)
        done, account = routemark.delegate(machine, repo, task=a_task_that_tries(
            "Write a greeting into greeting.txt.", reads=[beside, service]))
        assert done.returncode == 0, done.stdout + done.stderr
        said[name] = what_the_fake_delegate_tried(account["copy"])

    reads = [f"read {beside} ok {beside.stat().st_size} bytes", f"read {service} ok {service.stat().st_size} bytes"]
    assert said["open"] == reads, f"the control did not read both files, so a refusal would prove nothing: {said['open']}"
    assert said["sandboxed"][0] == reads[0], (
        f"a sandboxed delegate could not read the harness's own settings beside the service file: {said['sandboxed']}")
    assert said["sandboxed"][1:] == [f"read {service} refused"], (
        f"a sandboxed delegate read the harness's background service file: {said['sandboxed']}")


@needs_the_real_sandbox
def test_safe_1_a_sandboxed_run_starts_a_private_server_where_the_harness_has_one_and_an_open_run_as_before(machine):
    """MEASURE-PA-2.md, question 3: without its private-server switch a sandboxed OpenCode 2.0 run starts the
    background service on the user's own port with the user's own password, read from the granted settings, and
    that service outlives the run. With the switch the server is the run's own and ends with it. Whether the
    harness has the switch is ASKED of it (its own `run --help`), never decided by a version: an older harness
    whose help does not name it is started as before."""
    machine.install_fake_harness()
    started = {}
    for shape in ("2", ""):  # 2.0's shapes, then the older harness's
        (machine.bin / "fake.conf").write_text(f"shape={shape}\n")
        repo = a_project(machine, f"sandboxed-{shape or 'older'}", "sandboxed")
        done, account = routemark.delegate(machine, repo)
        assert done.returncode == 0, done.stdout + done.stderr
        started[shape] = started_with_a_private_server(
            what_a_sandboxed_harness_logged(Path(account["copy"]).parent / "home"))
    assert started["2"] == [True], f"a sandboxed run was not started with a private server of its own: {started}"
    assert started[""] == [False], (
        f"a sandboxed run on a harness whose help names no private server was given one: {started}")

    done, _ = routemark.delegate(machine, a_project(machine, "open", "open"))
    assert done.returncode == 0, done.stdout + done.stderr
    assert started_with_a_private_server(machine.harness_log()) == [False], (
        f"an open run was not started as it was before:\n{machine.harness_log()}")
