"""`routemark checks` on an image project, with no run: a check's container is given the `readable` folders as
they are.

A witness to a known limit, not a guarantee (ROU-213, the founder's "A: same masks" of 2026-11-15, with the limit
told to him): a run's checks read as empty what the run's own container had masked or covered with a copy, read
back from the fence written down beside the run. With no run there is no fence to read back, so nothing is masked.
It is an ordinary test because there is no mechanism to take out: nothing was added for this case.

It uses the pretend machine and the helpers of the image-checks guarantee tests, as they are.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "guarantees"))

from test_safe_1_image_checks_guarantees import (  # noqa: E402,F401  (`machine` is that file's fixture)
    _a_plain_folder,
    _an_image_project,
    _env,
    _runs_of_the_runtime,
    _the_settings_beside_a_key,
    _what_each_check_was_given,
    machine,
    routemark,
)


def test_routemark_checks_with_no_run_gives_a_checks_container_the_readable_folders_as_they_are(machine):  # noqa: F811
    settings, _ = _the_settings_beside_a_key(machine)
    tools = _a_plain_folder(machine)
    repo = _an_image_project(machine, ["true"], readable=[settings, tools])
    done, found = routemark.checks(machine, repo, env=_env(machine))
    assert done.returncode == 0 and found, done.stdout + done.stderr
    given = _what_each_check_was_given(machine, _runs_of_the_runtime(machine))
    assert given, "a witness: no check's container was started"
    for mounts in given:
        assert (str(settings), str(settings), "ro") in mounts and (str(tools), str(tools), "ro") in mounts, mounts
        assert not [mount for mount in mounts if mount[0] == "/dev/null"], (
            f"a check's container with no run was given a mask: {mounts}")
