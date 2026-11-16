"""The short scratch directory a test makes its paths under, chosen per operating system.

A unix socket's path holds 104 bytes, and pytest's own temporary directories are longer than that
before anything is added, so a test that makes a socket (the launcher's) keeps its pretend machine
under a short directory instead. On macOS that is `/private/tmp`: `/tmp` is a link to it there, and
it is OUTSIDE the per-user temporary directory (`/var/folders/<x>/<y>/T/`), which a test of anything
under the per-user temp needs (AGENTS.md). Elsewhere it is `/tmp`, which is shorter still.

On Linux there is no per-user temporary directory of that kind, so a test whose point IS the macOS
per-user temp skips there with `needs_macos_private_tmp`, and says why.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SHORT = Path("/private/tmp") if sys.platform == "darwin" else Path("/tmp")

needs_macos_private_tmp = pytest.mark.skipif(
    sys.platform != "darwin",
    reason="the point is macOS's per-user temporary directory, and a short place outside it; "
           f"the scratch here is {SHORT}, which has no per-user temp beside it")
