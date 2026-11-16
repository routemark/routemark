"""Sweep 3, truth: what Routemark promises the user, and what it says in each phase of a run.

    env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/truth.py [--sentences | --phases] [--files 16000]

Part A (`--sentences`): every sentence of a string in src/routemark that promises an outcome ("blocks",
"will", "Next:", "send it again", "Installed", "removed", "nothing to", "never", ...), as a table with
file:line, the function it is in, whether it is a docstring or a string, and the sentence. It is a list
FOR REVIEW: a person traces each one to the code that makes it true. Nothing here decides which are true.

Part B (`--phases`): with the fake harness in a scratch home (as cost.py makes one), what `routemark
progress` says at each phase of a run it can reach, and what `routemark stop` says when sent in each of
them: the harness working, the harness ended while Routemark checks the copy (a large ignored tree makes
that window long enough to hit), and the run over. Recorded as tables. No launcher is running in the
scratch home, so a stop is the no-launcher kind.

Nothing is gated. Nothing is written outside /private/tmp.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(HERE), str(REPO / "src")]

from cost import Scratch  # noqa: E402
from routemark import credentials  # noqa: E402

PROMISES = ("blocks", "will ", "next:", "send it again", "installed", "removed", "nothing to", "never", "always",
            "cannot", "can never", "is kept", "are kept", "deleted", "nothing was", "nothing is", "stops ",
            "is stopped", "waits", "no longer")


# --- part A ---------------------------------------------------------------------------------------

def sentences_of(tree: ast.Module):
    """(line, function, kind, sentence) for every sentence of every string in a module that promises something."""
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docstrings.add(id(first.value))
    found = []

    def walk(node, function):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function = node.name
        if isinstance(node, ast.JoinedStr):  # an f-string: its parts read as one, each value as {}
            text = "".join(p.value if isinstance(p, ast.Constant) else "{}" for p in node.values)
            found.append((node.lineno, function, "string", text))
            return  # its constants are not read again on their own
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.append((node.lineno, function, "docstring" if id(node) in docstrings else "string", node.value))
        for child in ast.iter_child_nodes(node):
            walk(child, function)

    walk(tree, "<module>")
    for line, function, kind, text in found:
        for sentence in re.split(r"(?<=[.!?:])\s+", " ".join(text.split())):
            low = sentence.lower()
            if len(sentence) > 12 and any(p in low for p in PROMISES):
                yield line, function, kind, sentence


def part_a(docstrings: bool) -> None:
    rows = []
    for path in sorted((REPO / "src" / "routemark").rglob("*.py")):
        for line, function, kind, sentence in sentences_of(ast.parse(path.read_text())):
            if kind == "docstring" and not docstrings:
                continue
            phrase = next(p for p in PROMISES if p in sentence.lower()).strip()
            rows.append((f"{path.relative_to(REPO / 'src' / 'routemark')}:{line}", function, kind, phrase,
                         credentials.redact(sentence)[:200].replace("|", "\\|")))
    counts = {}
    for _, _, kind, phrase, _ in rows:
        counts[(kind, phrase)] = counts.get((kind, phrase), 0) + 1
    print(f"# Sentences that promise an outcome\n\n{len(rows)} sentences: "
          f"{sum(1 for r in rows if r[2] == 'string')} in strings a user can be shown, "
          f"{sum(1 for r in rows if r[2] == 'docstring')} in docstrings "
          f"({'a maintainer' + chr(39) + 's promise' if docstrings else 'not listed: pass --docstrings'}).\n")
    print("| kind | phrase | count |\n|---|---|---:|")
    for (kind, phrase), n in sorted(counts.items(), key=lambda item: (item[0][0], -item[1])):
        print(f"| {kind} | {phrase} | {n} |")
    print("\n| file:line | in | kind | phrase | sentence |\n|---|---|---|---|---|")
    for row in rows:
        print("| " + " | ".join(row) + " |")


# --- part B ---------------------------------------------------------------------------------------

A_RUN = re.compile(r"\b[0-9]{8}T[0-9]{6}-[0-9a-f]{6}\b")
DIGITS = re.compile(r"\d+(?:\.\d+)?")


def start(box: Scratch, held: Path | None):
    """A delegation in the background, output to files. -> (process, log path, run id)."""
    conf = "version=999.0.0\nmidrun=the harness is working\n" + (f"until={held}\n" if held else "")
    (box.bin / "fake.conf").write_text(conf)
    log = box.dir / f"delegate-{time.monotonic_ns()}.log"
    (box.bin / "marks.txt").unlink(missing_ok=True)
    process = subprocess.Popen(
        [sys.executable, "-m", "routemark", "delegate", "--project", str(box.project), "--harness", "opencode",
         "--provider", "fakeprovider", "--model", "fake-model", "--task", str(box.dir / "task.toml")],
        env=box.env, cwd=box.dir, stdin=subprocess.DEVNULL, stdout=log.open("w"), stderr=subprocess.STDOUT)
    for _ in range(300):
        found = A_RUN.search(log.read_text())
        if found:
            return process, log, found.group(0)
        time.sleep(0.1)
    raise SystemExit("no run id was said in 30 s")


def phase(box: Scratch, process) -> str:
    marks = box.marks() if (box.bin / "marks.txt").exists() else {}
    if process.poll() is not None:
        return "4 the delegation has ended"
    if "end" in marks:
        return "3 the harness ended; Routemark checks the copy"
    if "start" in marks:
        return "2 the harness is working"
    return "1 before the harness (the copy)"


def routemark(box: Scratch, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "routemark", *args], env=box.env, cwd=box.dir, text=True,
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=120)


def said(done: subprocess.CompletedProcess, limit: int = 900) -> str:
    """What a command printed on one line, head and tail kept (a "Next:" comes last), as data."""
    lines = credentials.redact((done.stdout + done.stderr).strip()).split("\n")
    # The harness's own read command (a long jq line, printed and never run) is left out: it says nothing about the phase.
    text = " / ".join(l for l in lines if "mktemp" not in l and "(Routemark prints this and never runs it" not in l)
    if len(text) > limit:
        text = text[:limit // 2] + " [...] " + text[-limit // 2:]
    return f"exit {done.returncode}: " + text.replace("|", "\\|")


def steps_named(done: subprocess.CompletedProcess) -> str:
    """The lines of what a command printed that name a next command (abandon, judge, ...): the promise a person acts on."""
    lines = [l.strip() for l in (done.stdout + done.stderr).splitlines()
             if re.search(r"routemark (abandon|judge|delegate|verdict|merge|stop)\b", l)]
    return cell_of(" / ".join(lines)) or "(none named)"


def cell_of(text: str, limit: int = 400) -> str:
    return credentials.redact(text)[:limit].replace("|", "\\|")


def record_of(box: Scratch, run: str) -> str:
    """Which of the harness's facts the run's own record holds (never their values)."""
    try:
        record = json.loads((box.dir / "state" / "runs" / run / "run.json").read_text())
    except (OSError, json.JSONDecodeError):
        return "no record readable"
    keys = ("exit_code", "session", "usage", "interrupted", "stopped", "ended", "credential_scan", "seconds")
    return ", ".join(f"{k}: {'yes' if record.get(k) is not None else 'NO'}" for k in keys)


def facts(box: Scratch, run: str) -> str:
    done = routemark(box, "progress", "--run", run, "--json")
    try:
        got = json.loads(done.stdout)
    except json.JSONDecodeError:
        return said(done)
    keep = ("running", "alive", "ended", "since_last_said", "steps", "usage", "interrupted", "message")
    return json.dumps({k: got.get(k) for k in keep if k in got}, default=str)[:500].replace("|", "\\|")


def part_b(files: int) -> None:
    box = Scratch(files, profile=False)
    try:
        routemark(box, "project", "add", str(box.project), "--yes")
        (box.project / "routemark.toml").write_text(
            'containment = "open"\ndata_policy = "unrestricted"\n\n[checks]\ncommands = ["true"]\n')
        print("# What `progress` says in each phase\n\nOne run polled every 0.6 s; each distinct reading of "
              "the words (numbers ignored) is one row, at the first time it appeared.\n")
        print("| seconds | phase (from the wrapper's stamps) | `progress` said | its facts (`--json`) |\n|---:|---|---|---|")
        held = box.dir / "hold"
        held.write_text("hold\n")
        process, log, run = start(box, held)
        began, seen, released = time.monotonic(), set(), False
        while True:
            here = phase(box, process)
            if here.startswith("2") and not released and "grown" in box.marks() and time.monotonic() - began > 4:
                held.unlink()  # let the held harness finish, so the next phase is reached
                released = True
            words = said(routemark(box, "progress", "--run", run))
            key = (here, DIGITS.sub("#", words))
            if key not in seen:
                seen.add(key)
                print(f"| {time.monotonic() - began:.1f} | {here} | {words} | {facts(box, run)} |")
            if process.poll() is not None:
                break
            time.sleep(0.6)
        held.unlink(missing_ok=True)
        print(f"| {time.monotonic() - began:.1f} | {phase(box, process)} (once more) | "
              f"{said(routemark(box, 'progress', '--run', run))} | {facts(box, run)} |")

        print("\n# What `stop` says when sent in each phase\n\nEach row is a fresh run. `after` is `progress` "
              "once the delegation had ended.\n")
        print("| meant to send in | really sent in | `stop` said | `progress` after | next steps `stop` and `progress` name | delegate process ended | the record holds |\n|---|---|---|---|---|---|---|")
        for label in ("2 the harness is working", "3 the harness ended; Routemark checks the copy",
                      "4 the delegation has ended"):
            held.write_text("hold\n")
            process, log, run = start(box, held if label.startswith("2") else None)
            for _ in range(1200):  # wait until this row's phase has been reached
                if phase(box, process)[0] >= label[0] and (label[0] != "2" or "grown" in box.marks()):
                    break
                time.sleep(0.1)
            if label[0] == "2":
                time.sleep(1.5)  # the held harness has said its one line by now
            reached = phase(box, process)  # what it really was when the stop went out
            sent, gone = time.monotonic(), []
            threading.Thread(target=lambda: (process.wait(), gone.append(time.monotonic() - sent)), daemon=True).start()
            stopped = routemark(box, "stop", "--run", run)
            try:
                process.wait(timeout=60)
                time.sleep(0.2)
                ended = f"yes, exit {process.returncode}, {gone[0]:.0f} s after the stop was sent"
            except subprocess.TimeoutExpired:
                ended = "NO, still running 60 s after `stop` returned"
                process.kill()
            held.unlink(missing_ok=True)
            after = routemark(box, "progress", "--run", run)
            print(f"| {label} | {reached} | {said(stopped)} | {said(after)} | stop: {steps_named(stopped)}; "
                  f"progress: {steps_named(after)} | {ended} | {record_of(box, run)} |")
    finally:
        shutil.rmtree(box.dir, ignore_errors=True)


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("--sentences", action="store_true", help="part A only")
    ask.add_argument("--phases", action="store_true", help="part B only")
    ask.add_argument("--docstrings", action="store_true", help="part A: also the docstrings (about 650 more)")
    ask.add_argument("--files", type=int, default=16000, help="files the fake delegate leaves in ignored trees (default 16000)")
    args = ask.parse_args()
    if not args.phases:
        part_a(args.docstrings)
    if not args.sentences:
        part_b(args.files)


if __name__ == "__main__":
    main()
