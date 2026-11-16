"""Sweep 2, cost: time every phase of a run on a project whose copy holds real dependencies.

    env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/cost.py [--sizes 4000,16000] [--profile] [--keep]

A scratch project under /private/tmp (its own HOME and ROUTEMARK_HOME, never the real ones) whose
delegate leaves ignored dependency trees in its copy: thousands of small files under a gitignored
`node_modules/` and `.venv/`, and one file over 5 MB. The delegate is the fake harness
(tests/fakes/bin/opencode) behind a three-line wrapper that grows the trees and stamps the time it
starts and ends. The run goes delegate, judge, verdict, merge, once per SIZE (files added).

Reported per size and phase, in seconds: the harness (the wrapper's own stamps), what `delegate` does
before it (the copy) and after it (the scans and the record), then judge, verdict and merge. A phase
that is not the harness and takes at least twice as long at the larger size is FLAGGED: it grows with
the copy, and nothing that can merge grew. `--profile` runs every command under cProfile and names the
Routemark functions that took the time at the largest size (the times are then slower).

It gates nothing. No real provider, no launcher, nothing under the real home.
"""

from __future__ import annotations

import argparse
import json
import os
import pstats
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
FAKE = REPO / "tests" / "fakes" / "bin" / "opencode"

GROW = '''import os, sys, time
marks, files = sys.argv[2], int(sys.argv[3])
def stamp(what):
    with open(marks, "a") as out:
        out.write(f"{what} {time.time()}\\n")
if sys.argv[1] == "end":
    stamp("end"); sys.exit()
stamp("start")
line = "const authToken = getToken(options);\\n"  # what real dependencies hold: a name a rule reads
for tree, per in (("node_modules", 12), (".venv/lib/python3/site-packages", 10)):
    for n in range(files // 2 // per):
        base = os.path.join(tree, f"pkg{n}")
        os.makedirs(os.path.join(base, "lib"), exist_ok=True)
        for m in range(per):
            with open(os.path.join(base, "lib" if m % 2 else "", f"f{m}.js"), "w") as f:
                f.write(("// dependency code\\nvar x = 1;\\n" * 40) + (line if m == 0 else ""))
with open(os.path.join("node_modules", "big.bin"), "wb") as f:
    f.write(b"x" * 6_000_000)  # over the 5 MB the scan will not read
stamp("grown")
'''

WRAPPER = '''#!/bin/sh
here=$(cd "$(dirname "$0")" && pwd)
if [ "$1" = run ]; then
  "{py}" "$here/grow.py" start "$here/marks.txt" {files}
  "$here/opencode-fake" "$@"; code=$?
  "{py}" "$here/grow.py" end "$here/marks.txt" {files}
  exit $code
fi
exec "$here/opencode-fake" "$@"
'''


# Time that is not Routemark's own work: the delegate's, and the project's own checks.
NOT_OURS = {"delegate: the harness (wrapper stamps)", "judge: of which the checks"}


class Scratch:
    def __init__(self, files: int, profile: bool):
        self.dir = Path(tempfile.mkdtemp(prefix="rm-cost-", dir="/private/tmp"))
        self.profile, self.files = profile, files
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        (self.dir / "user").mkdir()
        self.env = {"HOME": str(self.dir / "user"), "ROUTEMARK_HOME": str(self.dir / "state"),
                    "PATH": f"{self.bin}:/usr/bin:/bin", "PYTHONPATH": str(REPO / "src"),
                    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "Sweep", "GIT_COMMITTER_NAME": "Sweep",
                    "GIT_AUTHOR_EMAIL": "sweep@example.invalid", "GIT_COMMITTER_EMAIL": "sweep@example.invalid"}
        shutil.copy2(FAKE, self.bin / "opencode-fake")
        (self.bin / "fake.conf").write_text("version=999.0.0\n")
        (self.bin / "grow.py").write_text(GROW)
        (self.bin / "opencode").write_text(WRAPPER.format(py=sys.executable, files=files))
        (self.bin / "opencode").chmod(0o755)
        self.project = self.dir / "project"
        self.project.mkdir()
        (self.project / "README.md").write_text("A project.\n")
        (self.project / ".gitignore").write_text("node_modules/\n.venv/\n")
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
            subprocess.run(["git", *args], cwd=self.project, env=self.env, check=True, capture_output=True)
        (self.dir / "task.toml").write_text('task = "Write a greeting into greeting.txt."\n')
        self.profiles: dict[str, Path] = {}

    def run(self, phase: str, *args: str) -> tuple[float, subprocess.CompletedProcess]:
        """One routemark command. -> (seconds it took, what it did). `self.at` holds when it began and ended."""
        command = [sys.executable]
        if self.profile:
            self.profiles[phase] = self.dir / f"{phase}.prof"
            command += ["-m", "cProfile", "-o", str(self.profiles[phase])]
        began, self.began = time.monotonic(), time.time()
        done = subprocess.run([*command, "-m", "routemark", *args], env=self.env, cwd=self.dir, text=True,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=1800)
        self.ended = time.time()
        return time.monotonic() - began, done

    def marks(self) -> dict[str, float]:
        found = {}
        for line in (self.bin / "marks.txt").read_text().splitlines():
            name, at = line.split()
            found[name] = float(at)
        return found


def one_size(files: int, profile: bool, keep: bool) -> tuple[dict[str, float], Scratch | None, dict]:
    box = Scratch(files, profile)
    seconds, notes = {}, {}
    try:
        _, added = box.run("add", "project", "add", str(box.project), "--yes")
        if added.returncode:
            raise SystemExit(f"project add failed: {added.stderr[-400:]}")
        (box.project / "routemark.toml").write_text(  # the Controller's checks file, as the test driver writes it
            'containment = "open"\ndata_policy = "unrestricted"\n\n[checks]\ncommands = ["true"]\n')
        took, done = box.run("delegate", "delegate", "--project", str(box.project), "--harness", "opencode",
                             "--provider", "fakeprovider", "--model", "fake-model", "--json",
                             "--task", str(box.dir / "task.toml"))
        if not done.stdout.strip():
            raise SystemExit(f"delegate said nothing: {done.stderr[-600:]}")
        account = json.loads(done.stdout)
        run, marks = account["run"], box.marks()
        seconds["delegate: before the harness (the copy)"] = marks["start"] - box.began
        seconds["delegate: the harness (wrapper stamps)"] = marks["end"] - marks["start"]
        seconds["delegate: after the harness (scans, record)"] = box.ended - marks["end"]
        notes["stop-time scan"] = {k: (len(v) if isinstance(v, list) else v)
                                   for k, v in (account.get("credential_scan") or {}).items()}
        took, done = box.run("judge", "judge", "--run", run, "--json")
        seconds["judge"] = took
        if done.returncode:
            raise SystemExit(f"judge failed: {done.stderr[-600:]}")
        judgement = json.loads(done.stdout)
        seconds["judge: of which the checks"] = sum(c.get("seconds") or 0 for c in judgement.get("checks", []))
        took, done = box.run("verdict", "verdict", "--run", run, "pass", "--tree", judgement["tree"],
                             "--harness", "opencode", "--model", "fake-reviewing-model", "--json")
        seconds["verdict"] = took
        took, done = box.run("merge", "merge", "--run", run, "--json")
        seconds["merge"] = took
        notes["merge exit code"] = done.returncode
        if done.returncode:
            notes["merge said"] = done.stderr[-300:]
        return seconds, (box if profile else None), notes
    finally:
        if not keep and not profile:
            shutil.rmtree(box.dir, ignore_errors=True)


def top_functions(box: Scratch, phase: str, count: int = 6) -> list[str]:
    stats = pstats.Stats(str(box.profiles[phase]))
    rows = [(v[3], f"{Path(k[0]).name}:{k[2]}") for k, v in stats.stats.items() if "routemark" in k[0] and Path(k[0]).name not in ("cli.py", "__main__.py")]
    return [f"{name} {cum:.1f}s" for cum, name in sorted(rows, reverse=True)[:count]]


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("--sizes", default="4000,16000", help="files added to the copy, smaller then larger (default 4000,16000)")
    ask.add_argument("--profile", action="store_true", help="name the Routemark functions that took the time, at the largest size")
    ask.add_argument("--keep", action="store_true", help="leave the scratch directories in /private/tmp")
    args = ask.parse_args()
    sizes = [int(s) for s in args.sizes.split(",")]
    results, notes, boxes = {}, {}, {}
    for size in sizes:
        results[size], box, notes[size] = one_size(size, args.profile and size == sizes[-1], args.keep)
        boxes[size] = box
    small, large = results[sizes[0]], results[sizes[-1]]
    print(f"# Cost of each phase\n\nFiles added to the copy: {sizes}. Seconds.\n")
    print("| phase | " + " | ".join(f"{s} files" for s in sizes) + " | ratio | flag |\n|---|" + "---:|" * (len(sizes) + 1) + "---|")
    for phase in small:
        ratio = large[phase] / small[phase] if small[phase] > 0.05 else float("nan")
        grows = ratio >= 2 and large[phase] >= 0.5 and phase not in NOT_OURS
        print(f"| {phase} | " + " | ".join(f"{results[s][phase]:.2f}" for s in sizes)
              + f" | {'-' if ratio != ratio else f'{ratio:.1f}x'} | {'GROWS WITH THE COPY' if grows else ''} |")
    print("\nNotes:", json.dumps(notes, default=str))
    if args.profile and boxes[sizes[-1]]:
        print(f"\n## Where the time went at {sizes[-1]} files (cumulative seconds, Routemark functions)\n")
        for phase in boxes[sizes[-1]].profiles:
            print(f"- {phase}: " + "; ".join(top_functions(boxes[sizes[-1]], phase)))
        if not args.keep:
            shutil.rmtree(boxes[sizes[-1]].dir, ignore_errors=True)


if __name__ == "__main__":
    main()
