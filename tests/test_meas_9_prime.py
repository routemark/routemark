"""MEAS-9 with Prime as the harness: the same sentences, from the same one place, with Prime named.

SETUP-3: adding a harness means a skill and a thin adapter, with no change to the rest of Routemark.
Prime's adapter reads what its last call was sent off Prime's own `input` and `cacheRead`; nothing
else here knows which harness ran. The whole command is run as a person runs it, through the driver,
against the fake `prime-agent`, and what is expected is worked out from the run's own record by plain
arithmetic and not by the code under test.
"""

from __future__ import annotations

import routemark_driver as routemark

from test_harness_prime import machine, project  # noqa: F401  (fixtures)


def test_a_prime_runs_end_says_them_with_prime_named_and_the_size_off_its_last_call(machine, project):
    done = routemark.delegate_said(machine, project, harness="prime", task="Write a greeting.")
    assert done.returncode == 0, done.stdout + done.stderr
    kept = routemark.run_record(machine, routemark.run_id_said(done))
    usage, step = kept["usage"], kept["last_step"]
    assert (step.get("input"), step.get("cache_read")) == (123, 600), step
    lines = done.stdout.splitlines()
    [at] = [number for number, line in enumerate(lines) if line.startswith("prime finished in ")]
    assert lines[at + 1:at + 3] == [
        f"This attempt: {usage['input'] + usage['output']:,} tokens moved to the delegate and "
        f"{usage['cache']['read']:,} cache reads, as prime counted them.",
        "Its session now stands at 723 tokens. Every further step in this session sends all of that again.",
    ], done.stdout
    # The fake reports a figure of its own on every call, so the two about the figure name Prime too.
    assert lines[at + 3] == (f"prime's own figure for this attempt is {usage['cost']:,.2f}. That is prime's sum "
                             "from its own price list, not your bill."), done.stdout
    assert lines[at + 4].startswith("By the same figure, this task so far is "), done.stdout
    assert "opencode" not in "\n".join(lines[at + 1:at + 5])
