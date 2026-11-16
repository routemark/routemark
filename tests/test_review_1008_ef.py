"""Review of tracks E and F of the round of 2026-10-08 (ROU-94, ROU-97), by a reviewer who did not build them.

Both tracks hold as built, and no test here is about the builder's change. The brief's last question on
track F was to run every command that writes where the state home cannot be written, and see which still
end badly. One does something a traceback does not: `routemark clean-up` SAYS it removed a working area
that is still there, and exits 0. That is older than this round: `merge._take_away` answers "it was
there", and removes a directory with every error ignored, so the same words come whenever a working area
cannot be removed, whatever the reason. It is shown here both ways: with the state home unwritable (the
round's own condition), and with the home fine and a folder inside the working area that nobody may
write into, which is how a module cache is kept.

The test asserts what is right: of a working area still on disk, `clean-up` does not say "Removed". It is
red on work/round-1008-ef at 276112e4 and green once what is said to be removed is what is gone.

Write permission is taken away by mode, which a user who is not root is held to (`scripts/suite_linux.sh`
runs the suite as one), and every mode is put back so the temporary directory can be removed.
"""

from __future__ import annotations

import contextlib
import re
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


@contextlib.contextmanager
def unwritable(directory: Path):
    """`directory` and everything in it with no write permission for anybody; put back afterwards."""
    modes = {path: stat.S_IMODE(path.lstat().st_mode)
             for path in (directory, *directory.rglob("*")) if not path.is_symlink()}
    try:
        for path, mode in modes.items():
            path.chmod(mode & ~0o222)
        yield
    finally:
        for path, mode in modes.items():
            path.chmod(mode)


@pytest.mark.xfail(strict=True, reason=(
    "the round of 2026-10-08, the review of tracks E and F, older than the round, P3, parked (docs/parking-lot.md, 2026-10-08): "
    "`routemark clean-up` says it removed a working area that is still on disk"))
@pytest.mark.parametrize("what_cannot_be_written", ["the state home", "a folder inside the working area"])
def test_clean_up_does_not_say_it_removed_a_working_area_that_is_still_there(machine, what_cannot_be_written):
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, _ = routemark.direct_begin(machine, repo)  # a state home that is there and marked
    assert done.returncode == 0, done.stderr
    # A working area no run record owns: what `clean-up` is the backstop for (MERGE-3).
    orphan = routemark.an_orphan_working_area(machine)
    (orphan / "cache").mkdir()
    (orphan / "cache" / "a-module.txt").write_text("kept\n")

    held = machine.state if what_cannot_be_written == "the state home" else orphan / "cache"
    with unwritable(held):
        said = routemark._run(machine, "clean-up")
        still_there = orphan.exists()

    assert "Traceback" not in said.stderr, said.stderr
    says_removed = re.search(rf"Removed \S*{re.escape(orphan.name)}", said.stdout) is not None
    assert not (says_removed and still_there), (
        f"`routemark clean-up` (exit {said.returncode}) said it removed a working area that is still on disk, "
        f"with {what_cannot_be_written} unwritable:\n{said.stdout}{said.stderr}")
