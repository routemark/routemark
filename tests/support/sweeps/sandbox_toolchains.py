"""Sweep 4, sandbox: does each toolchain on this machine run as a project check does, in the real profile?

    env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/sandbox_toolchains.py [--tools node,npm,...]

For each toolchain present (node and npm through EVERY PATH entry that has one, python3, uv, bun, npx) a
trivial command is run the way `judge` runs a check on a sandboxed project: `/bin/sh -c COMMAND` under the
profile `sandbox.prepare` makes and checks, with the user's own PATH (this process's) and a private HOME
and TMPDIR laid over the environment (`Sandbox.environment`). The same command is also run WITHOUT the
sandbox, in the same environment, so a row that fails in both is a broken tool and one that fails only in
the box is the sandbox's doing. Recorded: the exit code (a signal is named), whether it worked, and the
tail of what it said. `Segmentation fault: 11` with nothing else, from a `node` under the home found first
on PATH, is the trial's finding this sweep exists to find again.

It writes only under /private/tmp, never to the real home, and gates nothing. Where `sandbox-exec` is not
available it says so and stops.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))

from routemark import credentials, sandbox  # noqa: E402
from routemark.errors import Refusal  # noqa: E402

# tool -> the trivial command, and what it prints when it worked ({tool} is the name or the absolute path)
TRIVIAL = {
    "node": ('{tool} -e "console.log(6*7)"', "42"),
    "npm": ("{tool} --version", "."),
    "npx": ("{tool} --version", "."),
    "python3": ('{tool} -c "print(6*7)"', "42"),
    "uv": ("{tool} --version", "uv"),
    "bun": ('{tool} -e "console.log(6*7)"', "42"),
}


def how_it_ended(code: int) -> str:
    if code < 0:
        return f"killed by {signal.Signals(-code).name}"
    if code > 128 and code - 128 in signal.Signals._value2member_map_:
        return f"exit {code} (a shell's report of {signal.Signals(code - 128).name})"
    return f"exit {code}"


def run(argv: list[str], env: dict[str, str], cwd: Path, expects: str) -> tuple[str, str, str]:
    """-> (how it ended, "yes" when it exited 0 and printed what a working tool prints, else "NO", the tail it said)."""
    try:
        done = subprocess.run(argv, env=env, cwd=cwd, capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, errors="replace")
    except subprocess.TimeoutExpired:
        return "timed out after 60 s", "NO", ""
    said = credentials.redact((done.stdout + done.stderr).strip())
    tail = " / ".join(said.splitlines()[-3:])[-220:].replace("|", "\\|")
    worked = done.returncode == 0 and (expects in said if expects != "." else bool(said))
    return how_it_ended(done.returncode), "yes" if worked else "NO", tail


def candidates(tool: str, path: str, home: str) -> list[tuple[str, str]]:
    """(how it is named, where) for the bare name and for each PATH entry holding one."""
    found = [(f"`{tool}` (bare, as a check writes it)", tool)]
    for position, entry in enumerate(dict.fromkeys(path.split(os.pathsep))):
        where = Path(entry) / tool
        if entry and where.is_file() and os.access(where, os.X_OK):
            under = " UNDER THE HOME" if str(where).startswith(home + os.sep) else ""
            found.append((f"{where}{under} (PATH entry {position + 1})", str(where)))
    return found


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("--tools", default=",".join(TRIVIAL), help="comma-separated (default: all of them)")
    args = ask.parse_args()
    if not sandbox.available():
        print("# Sandbox toolchains\n\nSkipped: this machine has no `sandbox-exec` Routemark can use "
              f"({sandbox.platform.system()}, {sandbox.SANDBOX_EXEC}).")
        return
    scratch = Path(tempfile.mkdtemp(prefix="rm-sbx-", dir="/private/tmp"))
    try:
        held, outside = scratch / "held", scratch / "outside"
        held.mkdir()
        outside.mkdir()
        try:
            fence = sandbox.prepare(held, outside, reads=[])
        except Refusal as refused:
            print(f"# Sandbox toolchains\n\nSkipped: the sandbox could not be set up and checked here ({refused.message}).")
            return
        export = held / "export"
        export.mkdir()
        environment = fence.environment(os.environ)
        home = os.path.expanduser("~")
        path = os.environ.get("PATH", "")
        print(f"# Sandbox toolchains\n\nProfile: `sandbox.prepare` (the checks' own, no extra reads). PATH entries: "
              f"{len(path.split(os.pathsep))}, of which under the home: "
              f"{sum(1 for e in path.split(os.pathsep) if e.startswith(home + os.sep))}. "
              f"HOME inside: private.\n")
        print("| tool | as | IN the sandbox: ended | worked | said (tail) | OUTSIDE: ended | worked | said (tail) | same words |")
        print("|---|---|---|---|---|---|---|---|---|")
        for tool in args.tools.split(","):
            template, expects = TRIVIAL[tool]
            rows = candidates(tool, path, home)
            if len(rows) == 1:
                print(f"| {tool} | not on PATH | | | | | | | |")
                continue
            for named, where in rows:
                command = template.format(tool=where)
                boxed = run(fence.argv(["/bin/sh", "-c", command]), environment, export, expects)
                bare = run(["/bin/sh", "-c", command], environment, export, expects)
                # A bare name can be answered by a different copy inside (the box may not run the first one).
                print(f"| {tool} | {named} | " + " | ".join(boxed + bare) + f" | {'yes' if boxed[2] == bare[2] else 'DIFFERENT'} |")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
