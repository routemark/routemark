"""What a test needs of the operating system it runs on, said once, for the suite on macOS and Linux.

Four marks, each with its reason, so a run on Linux (`scripts/suite_linux.sh`) says why a test did
not run rather than failing on something that is not Routemark's:

- `needs_launchd`: the launcher is a launchd agent, and launchd is macOS's. Elsewhere
  `routemark launcher install` says so and installs nothing (`launcher._a_mac_with_launchd`), so a
  test of what install does with a stand-in `launchctl` cannot get past that line.
- `needs_python3_on_the_pretend_path`: the pretend machine's PATH is `<its bin>:/usr/bin:/bin`
  (tests/charter/conftest.py, the founder's), and a check or hidden script that runs `python3`
  finds it there or nowhere. Debian and Ubuntu keep one at /usr/bin/python3; the python:3.13-slim
  image keeps its only one at /usr/local/bin.
- `needs_proc_environ`: `progress._carries` reads a launched delegate's start environment from
  `/proc/<pid>/environ` on Linux and asks `ps -E` elsewhere. A test of what the file says for a
  real process needs that file.
- `needs_macos_own_programs`: macOS's own programs keep their environment from `ps -E`, so there
  the token is no evidence either way. Linux shows every process of this user's environment in
  `/proc` (one that made itself non-dumpable answers EACCES, which reads "cannot tell", never
  "absent"), so the case does not exist there; its Linux counterpart is a test of its own.
"""

from __future__ import annotations

import shutil
import sys

import pytest

PRETEND_PATH = "/usr/bin:/bin"  # the system half of tests/charter/conftest.py's Machine.env PATH

needs_launchd = pytest.mark.skipif(
    sys.platform != "darwin",
    reason="the launcher runs under launchd, which is macOS's: here `routemark launcher install` says "
           "so and installs nothing")

needs_python3_on_the_pretend_path = pytest.mark.skipif(
    shutil.which("python3", path=PRETEND_PATH) is None,
    reason=f"no python3 on the pretend machine's system PATH ({PRETEND_PATH}): a missing tool")

needs_proc_environ = pytest.mark.skipif(
    not sys.platform.startswith("linux"),
    reason="a process's start environment is read from /proc/<pid>/environ on Linux only; here "
           "`ps -E` is asked, and the tests beside this one say what it shows")

needs_macos_own_programs = pytest.mark.skipif(
    sys.platform != "darwin",
    reason="only macOS's own programs keep their environment from being shown; on Linux "
           "/proc/<pid>/environ shows it for every process of this user's that has not made itself "
           "non-dumpable (that one answers EACCES: cannot tell)")
