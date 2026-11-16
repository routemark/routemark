"""MEAS-9, a run HELD at its budget, as the two commands a person runs print it.

`delegate` says a hold in words of its own, on its error stream with exit 3; `wait` says one through
the words every ended run has. Both carry what the attempt used after the hold's own sentence. The
commands are run as a person runs them, through the driver, against the fake harness made slow
enough to be held mid-run (as `tests/test_deleg_11_hold.py` holds one).

How many steps had finished when the harness stopped is the machine's to say, so what is expected is
worked out here from the run's own record, by plain arithmetic and not by the code under test.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine


def _what_the_record_gives(kept: dict) -> list[str]:
    usage, step = kept["usage"], kept["last_step"]
    moved, figure = usage["input"] + usage["output"], usage["cost"]
    return [
        f"This attempt: {moved:,} tokens moved to the delegate and {usage['cache']['read']:,} cache reads, as "
        "opencode counted them.",
        f"Its session now stands at {step['input'] + step['cache_read']:,} tokens. Every further step in this "
        "session sends all of that again.",
        f"opencode's own figure for this attempt is {figure:,.2f}. That is opencode's sum from its own price list, "
        "not your bill.",
        f"By the same figure, this task so far is {figure:,.2f} over 1 attempt, and this machine's last 24 hours "
        f"are {figure:,.2f} over 1 attempt.",
    ]


def _after_the_holds_own_sentence(printed: str, run_id: str) -> list[str]:
    lines = printed.splitlines()
    [at] = [number for number, line in enumerate(lines) if line.startswith(f"Run {run_id} was held at ")]
    return lines[at + 1:at + 5]


def test_delegate_and_wait_say_what_a_held_attempt_used_after_the_holds_own_sentence(machine):
    machine.install_fake_harness()
    repo = machine.new_repo("orders-app")
    assert routemark.add_project(machine, repo).returncode == 0
    conf = machine.bin / "fake.conf"
    conf.write_text(conf.read_text() + "steps=12\nslow=0.25\ncost=0.5\n")

    done = routemark.delegate_said(machine, repo, budget=500)
    assert done.returncode == 3, done.stdout + done.stderr
    run_id = routemark.run_id_said(done)
    kept = routemark.run_record(machine, run_id)
    assert "held" in kept and kept["usage"]["cost"] >= 1.5, kept
    expected = _what_the_record_gives(kept)
    assert _after_the_holds_own_sentence(done.stderr, run_id) == expected, done.stderr
    assert f"routemark judge --run {run_id}" in done.stderr and '--budget "$NEW_BUDGET"' in done.stderr, done.stderr
    assert "Traceback" not in done.stdout + done.stderr

    waited = routemark._run(machine, "wait", "--run", run_id, "--no-judge")
    assert waited.returncode == 3, waited.stdout + waited.stderr
    assert _after_the_holds_own_sentence(waited.stdout, run_id) == expected, waited.stdout
    assert waited.stdout.strip().splitlines()[-1] == f"routemark judge --run {run_id}", waited.stdout

    progressed = routemark.progress_said(machine, run_id)
    assert progressed.returncode == 0, progressed.stdout + progressed.stderr
    for sentence in expected:
        assert sentence in progressed.stdout.splitlines(), progressed.stdout
    assert "reported a cost" not in progressed.stdout and "its own unit" not in progressed.stdout
