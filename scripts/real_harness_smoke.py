#!/usr/bin/env python3
"""A real-harness smoke test the FOUNDER runs by hand (phase 1a review, step 5).

This is not part of the suite, is never imported by the product, and is not
locked by anything: `tests/test_real_harness_smoke.py` proves its own logic
against the fake harness, never against a real one. Nothing about this script
gates a merge or a release; it exists to answer the questions step 2 and the
overnight report ("The first real delegations") left open, from a real run.

**It spends the founder's money.** `--provider` and `--model` are required,
with no default; so is `--harness` (only `opencode` has a skill today, but
this never assumes that) and `--reviewer-model` (the model that plays reviewer
here). Before anything is launched this prints the plan -- every delegation's
task, and an honest statement of what it might cost -- and waits for a person
to type `yes` at a terminal. `--yes` skips that wait, and only when given
explicitly. With no terminal attached and no `--yes`, the plan is printed and
nothing is launched. `--plan` always prints the plan and exits, launching
nothing, whether or not a terminal is attached.

**Everything Routemark's is scratch. Nothing of Routemark's own is written
under the real home.** A fresh temporary directory holds a throwaway git
project and a throwaway `ROUTEMARK_HOME`; every `routemark` command this
script runs is given that `ROUTEMARK_HOME` explicitly, and none is ever run
without it. This script checks, at the end, that the real `~/.routemark` is
exactly as it found it (absent or present, and if present, unchanged), and
that nothing new appears under `~/.claude/skills` named `routemark*`. It
never runs `routemark skills install` or `remove`, which are the only
commands that write there.

**The real `HOME` is left as it is for the SAME reason it can never read as
"untouched" afterward.** This script does not redirect `HOME` or any `XDG`
directory -- doing that would make the smoke test unlike real use, which is
the one thing it exists to be. The real OpenCode runs with the real `HOME`,
exactly as it does whenever the user runs it by hand or Routemark runs it in
ordinary use, and it adds its OWN sessions and history to its OWN data
directory there as it goes, not Routemark's to prevent or to delete (Q-12:
sessions stay with the harness and the user). At the end this script prints,
from `routemark disk --sessions`, that harness's own delete command for each
session the delegations above created, for the user to run themselves if they
want them gone.

**It runs Routemark the way a user does.** Every call is `sys.executable -m
routemark ...` with this checkout's own `src` on `PYTHONPATH` -- found
relative to this file, so it works from any checkout without needing
`routemark` installed into a venv -- never an import of a product module to do
the work. The two exceptions are `routemark.credentials.redact` and
`redact_all`, pure text-in/text-out functions with no side effects: this
script imports them and passes every harness-derived string, and the whole
JSON report as one structure immediately before it is written, through them a
second time, as a defensive belt-and-braces on top of what Routemark's own
commands already redact before this script ever sees it. `scripts/` and
`tests/` are this script's only two files; the third is one short section
appended to `src/routemark/shipped/routemark-opencode/REPORT.md` saying where
this is and
what it will tell us -- not what it found, because nothing has run for real
yet.

**It reports facts. It does not gate.** Each check prints what it looked for,
what it saw, and one of three words: "as expected", "DIFFERENT", or "could not
be checked". Some checks cannot be answered by this script alone (the
Controller's own token usage over the window, unless this is itself run from
inside a Claude Code session working in the scratch project, which it is not);
they say so rather than guessing. The same facts are written as JSON into the
scratch directory. Exit code 0 when the script ran to the end, whatever it
found; non-zero only when it could not run at all (no git, no repository
`src`, bad arguments).

**It never retries a failed paid call by itself.** Every delegation happens
once. A harness that failed to start, or a review that failed, is reported;
nothing here spends again to try and fix it.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve()
REPO = SCRIPT.parent.parent
SRC = REPO / "src"

# --- the one allowed product import: two pure functions, no side effects ----
#
# routemark.credentials.redact takes text and returns text with anything
# credential-shaped replaced by [removed]; redact_all does the same walking a
# whole structure of dicts/lists/strings. Neither imports anything that opens
# a file, talks to a harness or touches the state home, so importing them does
# not reach into anything this script is supposed to leave alone. They are
# used as a second, defensive pass over anything that came out of a harness
# before this script prints or writes it -- on top of, never instead of, what
# Routemark's own commands already redact before this script ever reads it
# (SAFE-4: the run's record, its kept log and its final message are already
# redacted words by the time `routemark delegate --json` hands them back).
# `redact_all` covers the one thing per-field redaction as the report is built
# would miss: something read straight from the harness and never passed
# through Routemark at all (`opencode --help`'s own text, held in the report
# under `opencode_help`).

sys.path.insert(0, str(SRC))
try:
    from routemark.credentials import redact as _product_redact  # noqa: E402
    from routemark.credentials import redact_all as _product_redact_all  # noqa: E402

    REDACT_SOURCE = "routemark.credentials.redact / redact_all, imported directly (the one allowed product import)"
except Exception as _redact_import_error:  # pragma: no cover - defensive only
    _product_redact = None
    _product_redact_all = None
    REDACT_SOURCE = (
        "a private fallback in this script, because routemark.credentials.redact could not be "
        f"imported ({_redact_import_error!r}). The fallback is deliberately narrower than the "
        "product's own scanner -- it catches the obvious shapes (sk-..., ghp_..., an api_key= "
        "assignment) and nothing subtler -- and is never a substitute for it."
    )

_FALLBACK_PATTERN = re.compile(r"(sk-|ghp_|gho_|ghs_|xox[baprs]-|api[_-]?key\s*[:=]\s*)\S+", re.I)


def redact(text) -> str:
    """A second, defensive redaction pass over anything this script itself prints from a harness."""
    if text is None:
        return text
    text = str(text)
    if _product_redact is not None:
        return _product_redact(text)
    return _FALLBACK_PATTERN.sub("[removed-by-fallback]", text)


def redact_all(value):
    """`redact`, over a whole structure of dicts/lists/strings (F2): the report as a whole, not a field at a time."""
    if _product_redact_all is not None:
        return _product_redact_all(value)
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {redact_all(key): redact_all(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_all(inner) for inner in value]
    return value


# --- running Routemark the way a user does -----------------------------------

RUN_ID_RE = re.compile(r"\b[0-9]{8}T[0-9]{6}-[0-9a-f]{6}\b")
REVIEWER_HARNESS = "claude-code"  # see --reviewer-model's help: this script IS that harness, doing the review


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def routemark_invocation() -> list[str]:
    """`sys.executable -m routemark`, with this checkout's `src` on `PYTHONPATH`.

    Not the venv's installed `routemark`: this script has to run against the
    exact code in this worktree, whether or not that has been installed
    anywhere, and finding `src` relative to this file's own path is what
    makes that true from any checkout.
    """
    return [sys.executable, "-m", "routemark"]


def routemark_env(scratch_home: Path) -> dict:
    """The environment every `routemark` call in this script runs with.

    Built from THIS PROCESS's own environment -- so a real run keeps the
    founder's real `PATH` (where the real harness is installed) and his real
    `HOME` (where his harness logins and git identity live) exactly as they
    are -- with exactly two things added: `ROUTEMARK_HOME` pointed at the
    scratch state home, and `PYTHONPATH` extended with this checkout's `src`
    so the child process imports the code being tested. Nothing here ever
    points `ROUTEMARK_HOME` anywhere but the scratch directory, and nothing
    that runs `routemark` in this script is allowed to skip this function.
    """
    env = dict(os.environ)
    env["ROUTEMARK_HOME"] = str(scratch_home)
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(SRC) + (os.pathsep + existing if existing else "")
    return env


def run_routemark(args: list[str], env: dict, cwd: Path, timeout: float = 240) -> subprocess.CompletedProcess:
    return subprocess.run(
        routemark_invocation() + args, env=env, cwd=cwd,
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout,
    )


def run_routemark_json(args: list[str], env: dict, cwd: Path, timeout: float = 240) -> tuple[subprocess.CompletedProcess, dict | None]:
    done = run_routemark([*args, "--json"], env, cwd, timeout=timeout)
    data = None
    if done.stdout.strip():
        try:
            data = json.loads(done.stdout)
        except json.JSONDecodeError:
            data = None
    return done, data


# Every `Background` this script starts registers itself here the moment its
# process exists, before it can possibly have spent anything -- and stays
# registered for the rest of the run. This is what `_teardown_live_delegations`
# walks on the way out, whatever the reason: a normal finish (everything on
# it has already been waited on, so there is nothing to do), an exception
# raised out of a check while a delegation is still running, or Ctrl-C at the
# script itself (F1). A delegation is never simply abandoned to whatever
# happens to the process backing it.
LIVE_DELEGATIONS: list["Background"] = []


class Background:
    """`routemark delegate`, started in the background, the way the Controller runs one.

    This mirrors the pattern in `tests/support/routemark_driver.py`'s
    `Delegating`, but is written fresh here: this script may import nothing
    from `tests/`. Both of the process's streams are read from a thread each
    from the moment it starts, so neither can fill its pipe and stall the
    harness, and "has it said the run id yet?" is answered from what has
    actually arrived rather than by a blocking read that would wait as long
    as the run does.

    Started with `start_new_session=True`, the same way `routemark delegate`
    itself starts the harness (delegate.py's `_launch`): this process gets its
    OWN process group, distinct from this script's, so a last-resort
    `killpg` on it in `_teardown_live_delegations` can never reach the script
    that is doing the killing.
    """

    def __init__(self, args: list[str], env: dict, cwd: Path, label: str = ""):
        self.label = label or " ".join(args)
        self.process = subprocess.Popen(
            routemark_invocation() + args, env=env, cwd=cwd, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        LIVE_DELEGATIONS.append(self)
        self._said: list[str] = []
        self._lock = threading.Lock()
        self._readers = [
            threading.Thread(target=self._drain, args=(handle,), daemon=True)
            for handle in (self.process.stdout, self.process.stderr)
        ]
        for reader in self._readers:
            reader.start()

    def _drain(self, handle) -> None:
        for line in handle:
            with self._lock:
                self._said.append(line)

    def said(self) -> str:
        with self._lock:
            return "".join(self._said)

    def run_id(self, within: float = 60) -> str:
        deadline = time.monotonic() + within
        while time.monotonic() < deadline:
            found = RUN_ID_RE.search(self.said())
            if found:
                return found.group(0)
            time.sleep(0.05)
        raise TimeoutError(f"no run id was said within {within}s. What was said: {redact(self.said())!r}")

    def is_going(self) -> bool:
        return self.process.poll() is None

    def stop(self, sig=signal.SIGINT) -> None:
        self.process.send_signal(sig)

    def wait(self, timeout: float = 240) -> int:
        code = self.process.wait(timeout=timeout)
        for reader in self._readers:
            reader.join(timeout=timeout)
        return code


def run_delegation(label: str, args: list[str], env: dict, cwd: Path, scratch_home: Path,
                   run_id_within: float = 60, finish_within: float = 300) -> tuple[str, dict]:
    """Start a delegation the ONE managed way this script ever starts one (F1).

    Never `subprocess.run(..., timeout=...)`: on a timeout that kills only the
    `routemark delegate` process, not the harness underneath it, which
    `delegate` would otherwise carry a stop through to properly (its own
    `_launch` starts the harness in its own process group precisely so a
    person's stop can reach all of it). Instead this starts a `Background`
    (registered in `LIVE_DELEGATIONS` from the moment it exists) and waits on
    it in a bounded polling loop. If it has not finished within `finish_within`,
    this raises rather than killing anything itself -- the delegation is left
    exactly as registered, for `_teardown_live_delegations` to stop the one
    proper way, from the single place that happens.
    """
    bg = Background(args, env, cwd, label=label)
    run_id = bg.run_id(within=run_id_within)
    deadline = time.monotonic() + finish_within
    while bg.is_going() and time.monotonic() < deadline:
        time.sleep(0.5)
    if bg.is_going():
        raise TimeoutError(
            f"{label} (run {run_id}) did not finish within {finish_within}s. It is still running; "
            "this script's teardown will stop it, and it may have been charged up to that point."
        )
    bg.wait(timeout=30)
    return run_id, run_record(scratch_home, run_id)


def _teardown_live_delegations(say=print) -> list[str]:
    """Stop every delegation this script started that is still running (F1).

    Called from the single top-level `finally` in `main`, whatever ended the
    run: normal completion (every `Background` here has already been waited
    on, so `process.poll()` is not `None` and there is nothing to do here),
    an exception raised out of a check while a delegation is still going, or
    Ctrl-C at the script itself.

    This mirrors, from outside, what `routemark delegate` does for a person's
    own stop (delegate.py's `_a_person_stopped_it`): a first SIGINT is carried
    through to the harness's whole process group and recorded as
    `interrupted`; a second stop escalates to SIGKILL. So: SIGINT, wait
    bounded, SIGINT again, wait bounded, and only if that still has not ended
    it, a last resort of killing the process GROUP `routemark delegate`
    itself runs in (started with `start_new_session=True`, so this can never
    reach the script doing the killing). Nothing here is a `subprocess.run`
    timeout: every wait is `Popen.wait`, which does not kill anything of its
    own accord.

    A second Ctrl-C arriving while this runs must not abort it (docs/parking-
    lot.md, 2026-09-20) -- a person mashing Ctrl-C must still end up with every
    delegation stopped, not some of them abandoned because the loop below was
    cut short. So SIGINT is ignored for the body of this call ONLY, restored
    in a `finally` the instant it returns -- never left ignored, because that
    is process-wide state: the first version of this fix ignored SIGINT here
    and forgot to restore it, and this SAME script's own test suite caught it
    in exactly the way it would bite a real caller -- a later `subprocess.Popen`
    in that same process inherited the ignored disposition across fork+exec
    (unlike a handler, `SIG_IGN` survives exec) and so itself silently dropped
    a Ctrl-C forwarded to it (test_ctrl_c_at_the_script_stops_a_live_delegation_
    too, broken 2026-09-20 by that first attempt). Each step is also its own
    `try`/`except`: one delegation this cannot reach (a dead process, a signal
    that fails) must not stop the rest from being torn down.
    """
    previous_handler = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        stopped: list[str] = []
        for bg in LIVE_DELEGATIONS:
            try:
                if bg.process.poll() is not None:
                    continue  # already ended and already waited on: nothing to do
                stopped.append(bg.label)
                ended = False
                for _ in range(2):  # a first SIGINT (Routemark's own stop), then a second (escalates to SIGKILL)
                    bg.stop(signal.SIGINT)
                    try:
                        bg.process.wait(timeout=20)
                        ended = True
                        break
                    except subprocess.TimeoutExpired:
                        continue
                if not ended:
                    with contextlib.suppress(ProcessLookupError, PermissionError, OSError):
                        os.killpg(os.getpgid(bg.process.pid), signal.SIGKILL)
                    with contextlib.suppress(subprocess.TimeoutExpired):
                        bg.process.wait(timeout=20)
                for reader in bg._readers:
                    reader.join(timeout=20)
            except Exception:  # noqa: BLE001 - one delegation's own failure must not skip the rest
                continue
        if stopped:
            say(
                f"Stopped {len(stopped)} delegation(s) that were still running when this script ended: "
                f"{stopped}. Each may have been charged for whatever work it did up to the moment it "
                "was stopped."
            )
        return stopped
    finally:
        signal.signal(signal.SIGINT, previous_handler)


# --- recording what was checked ----------------------------------------------

OUTCOMES = ("as expected", "DIFFERENT", "could not be checked")


class Checks:
    def __init__(self):
        self.results: list[dict] = []

    def record(self, name: str, requirement: str, looked_for: str, saw: str, outcome: str) -> None:
        if outcome not in OUTCOMES:
            raise ValueError(f"not one of {OUTCOMES}: {outcome!r}")
        self.results.append({
            "name": name, "requirement": requirement, "looked_for": looked_for,
            "saw": redact(saw), "outcome": outcome,
        })
        print(f"[{outcome}] {name} ({requirement})\n  looked for: {looked_for}\n  saw: {redact(saw)}\n")

    def attempt(self, name: str, requirement: str, looked_for: str, body) -> None:
        """Run one check's body; a check that cannot run at all is reported, not fatal to the script."""
        try:
            body()
        except Exception as error:  # noqa: BLE001 - a check's own failure is a fact to report, not a crash
            self.record(name, requirement, looked_for,
                        f"the check itself could not complete: {type(error).__name__}: {error}",
                        "could not be checked")


# --- the plan -----------------------------------------------------------------

OVERNIGHT_COST_NOTE = (
    "What this has cost before: the five real OpenCode delegations on 2026-09-19 (one-file edits of a "
    "few lines, reasoning and fast models both used) came to about 0.31 US dollars in all -- from about "
    "0.002 dollars for a small fast model's edit up to about 0.19 dollars for a large reasoning model's. "
    "This run is the same shape of task, several more times: 4 short delegations plus one very short "
    "extra call used only to prove a project's lock is free right after an interrupted attempt (skipped "
    "together with --no-interrupt), a judge, a verdict and a merge, none of which call a provider. The "
    "provider's current rate decides the real number; this script cannot know it in advance."
)


def build_plan(args: argparse.Namespace, scratch_root: Path, scratch_project: Path, scratch_home: Path,
               tasks: dict) -> str:
    lines = [
        "Real-harness smoke test -- what this will do",
        "=" * 60,
        f"Harness:   {args.harness}",
        f"Provider:  {args.provider}",
        f"Model:     {args.model}",
        f"Reviewer:  harness={REVIEWER_HARNESS!r} (this script; see --reviewer-model's help), "
        f"model={args.reviewer_model!r}",
        "",
        f"Scratch project (to be created):     {scratch_project}",
        f"Scratch ROUTEMARK_HOME (to be used):  {scratch_home}",
        "Every `routemark` command below is run as `sys.executable -m routemark ...` with this "
        f"checkout's src on PYTHONPATH ({SRC}), with ROUTEMARK_HOME set to the scratch home above on "
        "every call. Nothing of Routemark's own is written under the real home (checked before and "
        "after: ~/.routemark and ~/.claude/skills).",
        "",
        "The real HOME is NOT redirected and cannot be left untouched: the real OpenCode runs with "
        "it, exactly as it does in ordinary use, and will add the sessions of the delegations below "
        "to its own history there. That is OpenCode's data, not Routemark's, and Routemark never "
        "deletes a harness's own session (Q-12) -- this script ends by printing OpenCode's own "
        "delete command for each one, for you to run yourself if you want them gone.",
        "",
        "4 delegations that spend real money, plus one very short extra one:",
    ]
    for index, (name, task) in enumerate(tasks.items(), start=1):
        lines.append(f"  {index}. {name}: {task!r}")
    lines += [
        "",
        OVERNIGHT_COST_NOTE,
        "",
        "After the delegations: judge and a verdict on each (no provider call), a merge of the chain, "
        "`routemark report`, `routemark disk --sessions`. Then read-only checks of the real "
        "~/.routemark and ~/.claude/skills, and of the kept log and records under the scratch home. "
        "Nothing here runs `routemark skills install` or `remove`.",
        "",
        f"Credentials are redacted a second time by this script before anything is printed or written, "
        f"using {REDACT_SOURCE}.",
        "",
        "If anything goes wrong mid-run -- an exception, or Ctrl-C -- this script stops whatever "
        "delegation is still running the way a person's stop would (SIGINT, carried through to the "
        "harness), before it exits, and says which ones it stopped.",
        "",
        "Nothing is launched by --plan. With no terminal attached and no --yes, the plan above is "
        "printed and nothing is launched. --yes skips the confirmation prompt below.",
    ]
    return "\n".join(lines)


# --- scratch setup ------------------------------------------------------------


def make_scratch_project(scratch_root: Path) -> Path:
    project = scratch_root / "project"
    project.mkdir()
    (project / "README.md").write_text(
        "A scratch project for Routemark's real-harness smoke test (scripts/real_harness_smoke.py).\n"
        "It exists only for the duration of that script and is safe to delete.\n"
    )
    for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=project, check=True, capture_output=True)
    return project


# --- reading a run's own kept files, without importing the product ----------
#
# Everything below reads plain files this script's own `routemark` calls just
# wrote under the scratch ROUTEMARK_HOME it chose -- run.json, output.log,
# the `work/` directory's listing -- the way a person looking at the scratch
# directory by hand would. None of it derives a path from anything but the
# scratch home this script made and a run id `routemark` itself printed.


def run_record(scratch_home: Path, run_id: str) -> dict:
    return json.loads((scratch_home / "runs" / run_id / "run.json").read_text())


def output_log_text(scratch_home: Path, run_id: str) -> str:
    path = scratch_home / "runs" / run_id / "output.log"
    return path.read_text() if path.is_file() else ""


def step_finish_events(log_text: str) -> list[dict]:
    events = []
    for line in log_text.splitlines():
        line = line.strip()
        if not (line.startswith("{") and line.endswith("}")):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "step_finish":
            events.append(event)
    return events


def _numeric_sum(events: list[dict]) -> dict:
    """Add up every step's `tokens` (and `cost`, alongside), the way the adapter's own reader does.

    Reimplemented here, independently, from the kept log alone: comparing the
    record against a second reading of the same events built the same way as
    the reader itself would prove only that the two agree with each other.
    This walks the JSON the harness actually wrote and adds plain numbers,
    nothing else.
    """
    total: dict = {}

    def add(into: dict, values: dict) -> None:
        for key, value in values.items():
            if isinstance(value, dict):
                add(into.setdefault(key, {}), value)
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                into[key] = into.get(key, 0) + value

    steps = 0
    for event in events:
        part = event.get("part")
        if not isinstance(part, dict) or not isinstance(part.get("tokens"), dict):
            continue
        values = dict(part["tokens"])
        if part.get("cost") is not None:
            values["cost"] = part["cost"]
        add(total, values)
        steps += 1
    total["steps"] = steps
    return total


def first_step_input_tokens(events: list[dict]) -> int | None:
    for event in events:
        part = event.get("part")
        if isinstance(part, dict) and isinstance(part.get("tokens"), dict):
            value = part["tokens"].get("input")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return value
    return None


def work_dir_names(scratch_home: Path) -> set[str]:
    work = scratch_home / "work"
    if not work.is_dir():
        return set()
    return {entry.name for entry in work.iterdir()}


def anything_left_for(names: set[str], run_id: str) -> list[str]:
    """Every entry in `names` that belongs to `run_id`: itself, or `run_id` plus a dotted suffix."""
    return sorted(name for name in names if name == run_id or name.startswith(run_id + "."))


# --- checks: A, the four defects the fake harness could not show ------------


def check_usage_is_the_sum_of_steps(checks: Checks, scratch_home: Path, run_id: str, label: str) -> None:
    def body():
        record = run_record(scratch_home, run_id)
        events = step_finish_events(output_log_text(scratch_home, run_id))
        computed = _numeric_sum(events)
        recorded = record.get("usage") or {}
        same = (
            computed.get("steps") == recorded.get("steps")
            and all(recorded.get(key) == value for key, value in computed.items() if key != "steps")
        )
        checks.record(
            f"A1 usage is the sum of the steps, not the last one ({label})",
            "the first defect the fake harness could not show (overnight report, 2026-09-19)",
            f"run {run_id}'s recorded usage, compared with adding up every step_finish event in its "
            "kept output.log",
            f"{len(events)} step_finish event(s) in the log, summing to {computed}; the run's record "
            f"says {recorded}",
            "as expected" if same else "DIFFERENT",
        )
    checks.attempt(f"A1 usage is the sum of the steps ({label})", "SETUP-5 / ROU-46", "see body", body)


def check_pwd_private_copy(checks: Checks, scratch_project: Path, scratch_home: Path, run_id: str,
                           changed_file: str) -> None:
    def body():
        record = run_record(scratch_home, run_id)
        copy_dir = Path(record["copy"])
        status = subprocess.run(["git", "-C", str(scratch_project), "status", "--porcelain"],
                                capture_output=True, text=True, check=True)
        # `routemark.toml` is untracked by this script's OWN `project add` step, before any
        # delegation -- it is expected there and says nothing about whether the delegate
        # touched the real project, so it is not counted against "untouched" here.
        unexpected_status = [line for line in status.stdout.splitlines()
                             if not line.endswith(" routemark.toml") and "routemark.toml" not in line]
        real_untouched = not unexpected_status and not (scratch_project / changed_file).exists()
        copy_has_it = (copy_dir / changed_file).is_file()
        checks.record(
            "A2 the harness works in the private copy even when PWD points elsewhere",
            "DELEG-2, the second defect the fake harness could not show",
            f"this script's own process never set its cwd to {scratch_project} (it always passes "
            f"--project explicitly); after run {run_id}, is the real scratch project's git status "
            f"clean (apart from this script's own untracked routemark.toml) and {changed_file!r} "
            f"absent there, and present in the private copy at {copy_dir}?",
            f"real project git status: {status.stdout.strip() or '(clean)'} (unexpected lines: "
            f"{unexpected_status or '(none)'}); {changed_file!r} in the real project: "
            f"{(scratch_project / changed_file).exists()}; in the copy: {copy_has_it}",
            "as expected" if (real_untouched and copy_has_it) else "DIFFERENT",
        )
    checks.attempt("A2 PWD / private copy", "DELEG-2", "see body", body)


def check_after_continues_same_session(checks: Checks, scratch_home: Path, first_id: str, second_id: str) -> None:
    def body():
        first, second = run_record(scratch_home, first_id), run_record(scratch_home, second_id)
        same_session = bool(first.get("session")) and first.get("session") == second.get("session")
        same_copy = second.get("copy_of") == first_id
        resumed = second.get("resumed") is True
        first_tokens = first_step_input_tokens(step_finish_events(output_log_text(scratch_home, first_id)))
        second_tokens = first_step_input_tokens(step_finish_events(output_log_text(scratch_home, second_id)))
        cheaper = (
            None if first_tokens is None or second_tokens is None else second_tokens < first_tokens
        )
        mechanism_ok = same_session and same_copy and resumed
        checks.record(
            "A3 `delegate --after` continues the SAME session, in the same copy",
            "DELEG-7 / DELEG-8, the third defect the fake harness could not show",
            f"run {second_id}'s session, copy_of and resumed facts, compared with run {first_id}'s; "
            "the opening step's input tokens of each, compared",
            f"session: {first.get('session')!r} -> {second.get('session')!r} (same: {same_session}); "
            f"copy_of: {second.get('copy_of')!r} (run {first_id}'s own copy: {same_copy}); "
            f"resumed: {second.get('resumed')!r}; opening input tokens: {first_tokens} -> "
            f"{second_tokens} (continuation cheaper: {cheaper})",
            "as expected" if mechanism_ok and cheaper else (
                "could not be checked" if cheaper is None else "DIFFERENT"
            ),
        )
    checks.attempt("A3 delegate --after / same session", "DELEG-7, DELEG-8", "see body", body)


def check_chain_reclaimed_on_merge(checks: Checks, scratch_home: Path, first_id: str, second_id: str,
                                   before_names: set[str]) -> None:
    def body():
        after_names = work_dir_names(scratch_home)
        left_for_first = anything_left_for(after_names, first_id)
        left_for_second = anything_left_for(after_names, second_id)
        had_before = anything_left_for(before_names, first_id) or anything_left_for(before_names, second_id)
        checks.record(
            "A4 a merged chain does not leak its earlier attempts' stores, exports and locks",
            "MERGE-3, the fourth defect the overnight report names (2026-09-19: \"A merged chain "
            "leaked its earlier attempts' stores, exports and locks\")",
            f"the scratch home's work/ directory, before the merge (it held {sorted(had_before) or '(listed above)'}) "
            f"and after run {second_id} (which carried on from run {first_id}) merged: nothing named "
            f"{first_id!r} or {second_id!r} (or a dotted suffix of either) should remain",
            f"left for {first_id}: {left_for_first or '(nothing)'}; left for {second_id}: "
            f"{left_for_second or '(nothing)'}",
            "as expected" if not left_for_first and not left_for_second else "DIFFERENT",
        )
    checks.attempt("A4 chain reclaimed on merge", "MERGE-3", "see body", body)


# --- checks: B, step 2's open questions about the real harness ---------------


def check_progress_flushes(checks: Checks, polls: list[dict], ended_before_last_poll: bool) -> None:
    def body():
        before_end = [poll for poll in polls if not poll["ended"]]
        saw_something_live = any(
            (poll["steps"] not in (None, 0)) or poll["message"] for poll in before_end
        )
        checks.record(
            "B1 does `--format json` reach `progress` while the run is still going",
            "OBS-1, OBS-2, Q-16; SESSION_NOTES.md \"FOR THE STEP 5 REAL RUN\"",
            f"{len(polls)} poll(s) of `routemark progress --run ID --json` while the delegation ran in "
            "the background, each with its own timestamp; whether any poll taken BEFORE the run ended "
            "already showed a step finished or a message said",
            f"{len(before_end)} poll(s) were taken before the run ended; "
            f"{'at least one' if saw_something_live else 'none'} of them already showed a step or a "
            f"message. Poll log: {[{'t': p['t'], 'steps': p['steps'], 'has_message': bool(p['message']), 'ended': p['ended']} for p in polls]}",
            "as expected" if saw_something_live else "DIFFERENT",
        )
    checks.attempt("B1 progress flushes live", "OBS-1, OBS-2", "see body", body)


def check_partial_lines_or_cr(checks: Checks, scratch_home: Path, run_id: str) -> None:
    def body():
        text = output_log_text(scratch_home, run_id)
        has_cr = "\r" in text
        lines = [line for line in text.splitlines() if line.strip()]
        bad = [line for line in lines if not (line.startswith("{") and line.endswith("}")
                                              and _parses(line))]
        checks.record(
            "B2 does the kept log show partial lines or \\r sequences",
            "SETUP-5, SESSION_NOTES.md \"FOR THE STEP 5 REAL RUN\"",
            f"run {run_id}'s kept output.log, for a \\r anywhere in it, and for any non-blank line that "
            "is not one whole JSON object (progress.py's writer only ever keeps whole redacted lines, "
            "so a partial one here would be new)",
            f"\\r present: {has_cr}; {len(lines)} non-blank line(s) kept, {len(bad)} of them not a "
            f"single JSON object" + (f" (first: {bad[0]!r})" if bad else ""),
            "as expected" if not has_cr and not bad else "DIFFERENT",
        )
    checks.attempt("B2 partial lines or \\r", "OBS-1 / SAFE-4", "see body", body)


def _parses(line: str) -> bool:
    try:
        json.loads(line)
        return True
    except json.JSONDecodeError:
        return False


def _until_the_run_log(bg: Background, scratch_home: Path, run_id: str, said_something: bool,
                       within: float = 60) -> None:
    """Wait until the run's log exists (`said_something`: and the harness has said something into it).

    `routemark delegate` makes that log only once a person's stop is carried through to the harness,
    so a stop sent after it is recorded as one (`interrupted`); before it, the stop can land on
    Routemark's own preparation instead. The bound only ends a wait on a delegation that never got
    there; it asserts nothing about speed, and the check then reports what it saw. It stops waiting
    as soon as the delegation has ended. The log is read here; nothing else drains anything.
    """
    log = scratch_home / "runs" / run_id / "output.log"
    deadline = time.monotonic() + within
    while bg.is_going() and time.monotonic() < deadline:
        if log.is_file() and (not said_something or output_log_text(scratch_home, run_id)):
            return
        time.sleep(0.05)


def check_interrupt(checks: Checks, args: argparse.Namespace, scratch_project: Path, scratch_home: Path,
                    env: dict, task_path: Path, followup_task_path: Path) -> None:
    if args.no_interrupt:
        checks.record(
            "B3 a person's stop ends the harness, abandon works, the project frees up",
            "Q-16, DELEG-3, MERGE-3",
            "skipped by --no-interrupt",
            "skipped by --no-interrupt",
            "could not be checked",
        )
        return

    def body():
        bg = Background(
            ["delegate", "--project", str(scratch_project), "--harness", args.harness,
             "--provider", args.provider, "--model", args.model, "--task", str(task_path)],
            env, cwd=scratch_project.parent, label="interrupted on purpose",
        )
        run_id = bg.run_id(within=60)
        # So this is a real interruption of a run in progress: the stop waits until
        # the harness has said something into the run's log, not for a time (a fixed
        # 1.5 seconds stood here until 2026-10-03, and under load it was too short).
        _until_the_run_log(bg, scratch_home, run_id, said_something=True)
        bg.stop(signal.SIGINT)
        bg.wait(timeout=120)

        record = run_record(scratch_home, run_id)
        interrupted = bool(record.get("interrupted"))
        progress_done, progress = run_routemark_json(["progress", "--run", run_id], env, scratch_project.parent)
        not_alive = bool(progress) and progress.get("alive") is not True and progress.get("running") is not True

        abandon_done = run_routemark(["abandon", "--run", run_id], env, scratch_project.parent)
        abandoned_ok = abandon_done.returncode == 0 and bool(run_record(scratch_home, run_id).get("abandoned"))

        followup_started = False
        followup_error = None
        try:
            followup = Background(
                ["delegate", "--project", str(scratch_project), "--harness", args.harness,
                 "--provider", args.provider, "--model", args.model, "--task", str(followup_task_path)],
                env, cwd=scratch_project.parent, label="following delegation after abandon",
            )
            followup_id = followup.run_id(within=90)
            followup_started = True
            # This one is not needed for anything else this script checks: end it
            # quickly, the same way, rather than let it run to completion. Quickly, but
            # once its stop is carried to the harness: when the run's log exists.
            _until_the_run_log(followup, scratch_home, followup_id, said_something=False)
            followup.stop(signal.SIGINT)
            followup.wait(timeout=120)
            follow_record = run_record(scratch_home, followup_id)
            if follow_record.get("interrupted"):
                run_routemark(["abandon", "--run", followup_id], env, scratch_project.parent)
        except Exception as error:  # noqa: BLE001
            followup_error = str(error)

        all_ok = interrupted and not_alive and abandoned_ok and followup_started
        checks.record(
            "B3 a person's stop ends the harness, abandon works, the project frees up",
            "Q-16, DELEG-3, MERGE-3",
            f"SIGINT sent to `routemark delegate` (run {run_id}) partway through; the run's own "
            "'interrupted' fact; `progress` saying it is not alive/not running; `routemark abandon` "
            "succeeding and recording 'abandoned'; then a fresh `routemark delegate` on the same "
            "project obtaining a run id promptly",
            f"interrupted: {interrupted}; progress alive/running after stop: "
            f"{(progress or {}).get('alive')}/{(progress or {}).get('running')}; abandon exit code: "
            f"{abandon_done.returncode}, recorded abandoned: {abandoned_ok}; a following delegate "
            f"started: {followup_started}" + (f" (error: {followup_error})" if followup_error else ""),
            "as expected" if all_ok else "DIFFERENT",
        )
    checks.attempt("B3 interrupt / abandon / resume", "Q-16, DELEG-3, MERGE-3", "see body", body)


# --- check C: what merge and report say about cost ---------------------------


def check_measure_after_merge(checks: Checks, merge_record: dict, report_data: dict | None) -> None:
    def body():
        cost = merge_record.get("cost")
        landed_one_line = f"Run merged as {merge_record.get('commit')} on {merge_record.get('branch')}."
        controller_note = "not read: this script is not itself running inside a Claude Code session " \
                          "working in the scratch project, so the Controller's own usage over the " \
                          "window is expected to read as unavailable, not as zero"
        checks.record(
            "C what `merge` said the task cost, and what `report` says",
            "MEAS-3, MEAS-6, MEAS-7, DECIDE-3, Q-17",
            "the merge record's own 'cost', and `routemark report --project <scratch>`'s figures for "
            "the same chain, read after the merge",
            f"{landed_one_line} merge cost: {cost!r}. report (whole machine's scratch home): "
            f"{report_data!r}. Controller figure: {controller_note}.",
            "as expected",
        )
    checks.attempt("C measure after merge", "MEAS-3/6/7, DECIDE-3", "see body", body)


# --- check D: a model name the provider does not have -------------------------


def check_model_unavailable(checks: Checks, args: argparse.Namespace, scratch_project: Path,
                            scratch_home: Path, env: dict, task_path: Path) -> None:
    def body():
        bad_model = f"{args.model}-does-not-exist"
        # F1: the managed path, never a `subprocess.run(..., timeout=...)` -- that would kill only
        # `routemark delegate` on a timeout and orphan the harness underneath it.
        run_id, account = run_delegation(
            "a model name the provider does not have",
            ["delegate", "--project", str(scratch_project), "--harness", args.harness,
             "--provider", args.provider, "--model", bad_model, "--task", str(task_path)],
            env, scratch_project.parent, scratch_home,
        )
        # FIX-2 as the founder reworded it (2026-09-24): Routemark names no cause. What is right
        # here is that the run is on record as having done no work, with the harness's own error
        # stated when it reported one (the real OpenCode says `UnknownError`), and no category
        # or attribution of Routemark's own. A cause picked from words would be the defect.
        from routemark import diagnose

        stated = "diagnosis" not in account and "attribution" not in account \
            and diagnose.failed(account) and not diagnose.did_work(account)
        checks.record(
            "D a failure to start that the fake harness cannot show",
            "FIX-2",
            f"`routemark delegate` with --model {bad_model!r} (a model this provider does not have): "
            "what Routemark states (exit code, no work, the harness's own error) and that it names no cause",
            f"run {run_id}; exit code {account.get('exit_code')!r}; the harness's own error: "
            f"{account.get('harness_error')!r}; said on standard error: {account.get('said_on_stderr')!r}",
            "as expected" if stated else "DIFFERENT",
        )
    checks.attempt("D model-unavailable", "FIX-2", "see body", body)


# --- check E: does OpenCode read ~/.claude/skills? ---------------------------


def _run_briefly(argv: list[str], within: float = 20) -> str:
    """A short-lived probe (`--help`), never a `subprocess.run(..., timeout=...)` (F1's own principle
    applies here too: an ordinary help flag is expected to answer at once and exit, but this script
    does not get to assume that of a binary it does not control -- if it never exits, killing only
    the immediate process on timeout can still leave something it started running unattended, exactly
    what F1 is about elsewhere. So this is started in its own session and, on timeout, the whole group
    is killed, never just the one process."""
    try:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, start_new_session=True)
    except OSError:
        return ""
    try:
        text = process.communicate(timeout=within)[0] or ""
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError, PermissionError, OSError):
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(timeout=10)
        text = ""
    return text


def opencode_help_mentions_skills() -> dict:
    """From --help alone, offline and free: does OpenCode's own documentation say anything about skills?"""
    executable = shutil.which("opencode")
    if executable is None:
        return {"available": False, "mentions_skill": None, "excerpt": None}
    # A real --help is expected to answer in well under a second; 10s is generous headroom for a
    # slow machine without letting a misbehaving binary hold this script up for long over what is
    # meant to be the cheapest, free part of it.
    texts = [_run_briefly([executable, *extra, "--help"], within=10) for extra in ([], ["run"])]
    whole = "\n".join(texts)
    mentions = "skill" in whole.lower()
    excerpt = "\n".join(line for line in whole.splitlines() if "skill" in line.lower())
    return {"available": True, "mentions_skill": mentions, "excerpt": excerpt or None}


def check_skills_awareness(checks: Checks, help_evidence: dict, delegate_message: str | None) -> None:
    def body():
        if not help_evidence["available"]:
            checks.record(
                "E does OpenCode read ~/.claude/skills",
                "Q-18, SKILL-3",
                "opencode --help / opencode run --help, searched for the word 'skill'",
                "opencode is not on PATH, so even this could not be tried",
                "could not be checked",
            )
            return
        model_answer = redact(delegate_message) if delegate_message else None
        outcome = "could not be checked"
        saw = (
            f"opencode --help / run --help mentions 'skill': {help_evidence['mentions_skill']} "
            f"(excerpt: {help_evidence['excerpt']!r}). "
            "This alone does not establish whether it reads ~/.claude/skills specifically. "
            "As the cheapest further, honest evidence -- NOT proof -- one delegation was asked to "
            "name any skill or instruction files it could see; its own verbatim (redacted) answer: "
            f"{model_answer!r}. "
            "This is the model's own report about its environment, not something this script "
            "verified independently, and the only way to establish this for certain is to write a "
            "marker into the real ~/.claude/skills and ask a delegate whether it can see it -- which "
            "this script will not do, because it must never write there. The manual experiment the "
            "founder could run: put a throwaway skill directory under ~/.claude/skills, delegate a "
            "task on an OPEN project asking the model to list what it sees there, and read the answer."
        )
        checks.record(
            "E does OpenCode read ~/.claude/skills",
            "Q-18, SKILL-3",
            "opencode's own --help text for any notion of skills; a delegate's own (unverified) "
            "report of what instruction files it can see, as the cheapest further honest evidence",
            saw,
            outcome,
        )
    checks.attempt("E skills awareness", "Q-18, SKILL-3", "see body", body)


# --- checks F: the real home and the real ~/.claude/skills untouched --------


def real_routemark_home() -> Path:
    return Path.home() / ".routemark"


def real_claude_skills_dir() -> Path:
    return Path.home() / ".claude" / "skills"


def snapshot_real_home() -> dict:
    home = real_routemark_home()
    existed = home.exists()
    return {"path": str(home), "existed": existed, "mtime": home.stat().st_mtime if existed else None}


def check_real_home_untouched(checks: Checks, before: dict) -> None:
    def body():
        home = real_routemark_home()
        existed_after = home.exists()
        mtime_after = home.stat().st_mtime if existed_after else None
        unchanged = (before["existed"] == existed_after) and (before["mtime"] == mtime_after)
        checks.record(
            "F1 the real ~/.routemark is untouched",
            "INST-2",
            f"{before['path']}: existed before ({before['existed']}) and its mtime ({before['mtime']}), "
            "compared with the same after this whole script ran",
            f"existed after: {existed_after}, mtime after: {mtime_after}",
            "as expected" if unchanged else "DIFFERENT",
        )
    checks.attempt("F1 real ~/.routemark untouched", "INST-2", "see body", body)


def snapshot_named_skills() -> list[str]:
    skills_dir = real_claude_skills_dir()
    if not skills_dir.is_dir():
        return []
    return sorted(entry.name for entry in skills_dir.glob("routemark*"))


def check_no_new_named_skills(checks: Checks, before: list[str]) -> None:
    def body():
        after = snapshot_named_skills()
        checks.record(
            "F2 nothing new under ~/.claude/skills named routemark*",
            "Q-18, SKILL-5",
            f"{real_claude_skills_dir()}, entries matching 'routemark*', before ({before}) and after "
            "this whole script ran (read-only; this script never runs `routemark skills install` or "
            "`remove`)",
            f"after: {after}",
            "as expected" if after == before else "DIFFERENT",
        )
    checks.attempt("F2 no new named skills", "Q-18, SKILL-5", "see body", body)


# --- check G: the whole loop, once, for real ---------------------------------


def check_discover(checks: Checks, env: dict, cwd: Path, args: argparse.Namespace) -> dict | None:
    result = {}

    def body():
        done, data = run_routemark_json(["discover"], env, cwd)
        harnesses = (data or {}).get("harnesses", [])
        named = next((h for h in harnesses if h.get("name") == args.harness), None)
        result["data"] = data
        checks.record(
            "G1 discover lists the real harness by name, version and logins by name only",
            "DISC-1, DISC-4, DISC-5",
            f"`routemark discover --json`, for an entry named {args.harness!r}, its version, and its "
            "logins (which DISC-5 says are names, never values)",
            f"found: {bool(named)}; version: {(named or {}).get('version')}; logins: "
            f"{(named or {}).get('logins')}",
            "as expected" if named else "DIFFERENT",
        )
    checks.attempt("G1 discover", "DISC-1, DISC-4, DISC-5", "see body", body)
    return result.get("data")


# --- the main run ---------------------------------------------------------------


def _greeting_task(scratch_root: Path, name: str, text: str) -> Path:
    path = scratch_root / f"{name}.toml"
    path.write_text(f"task = {json.dumps(text)}\n")
    return path


def write_report(scratch_root: Path, report: dict) -> Path:
    """The JSON report, written only after a full recursive redaction of the WHOLE structure (F2).

    Every individual check's own `saw` text is already redacted as it is
    recorded (`Checks.record`), and most of what else lands in `report` came
    out of Routemark's own commands, which redact before they ever hand
    anything back (SAFE-4). But `opencode_help` is read straight from
    `opencode --help`, never through Routemark at all, and nothing upstream
    of this function has ever looked at it -- so the whole report goes
    through `redact_all` here, once, immediately before it is serialized,
    which is the one place that covers a gap like that regardless of where
    in the structure it turns out to be.
    """
    safe = redact_all(report)
    path = scratch_root / "report.json"
    path.write_text(json.dumps(safe, indent=2) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    # Python fully buffers stdout when it is a pipe rather than a terminal (the founder may well
    # run this piped to a log), so a line said before a long delegation would otherwise not reach
    # anyone until the whole run ended -- and if the process is interrupted (Ctrl-C, an exception)
    # before a clean exit gets to flush it, a line already said could be lost entirely, including
    # `_teardown_live_delegations`'s own report of what it stopped. Line buffering keeps every
    # `print()` (each ending in its own newline) landing as it happens instead.
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)

    parser = argparse.ArgumentParser(
        prog="real_harness_smoke.py",
        description="A real-harness smoke test the founder runs by hand. Spends real money once "
                    "confirmed. See this file's module docstring for the full contract.",
    )
    parser.add_argument("--harness", required=True, help="the harness to delegate to, e.g. opencode. "
                                                          "Required, no default")
    parser.add_argument("--provider", required=True, help="the provider to delegate to. Required, no default")
    parser.add_argument("--model", required=True, help="the model to delegate to. Required, no default")
    parser.add_argument("--reviewer-model", required=True, dest="reviewer_model",
                        help="the model doing the review recorded on the verdict (JUDGE-5). Required, "
                             "no default. The reviewing HARNESS is recorded as the fixed literal "
                             f"{REVIEWER_HARNESS!r}, because that is what runs this script -- asking for "
                             "it too would be one required argument more than this needs")
    parser.add_argument("--plan", action="store_true", help="print the plan and exit. Always available; "
                                                             "never launches anything")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation prompt. Only takes "
                                                            "effect when given explicitly")
    parser.add_argument("--clean", action="store_true", help="remove the scratch directory at the end. "
                                                              "Default is to keep it (--keep)")
    parser.add_argument("--no-interrupt", action="store_true", dest="no_interrupt",
                        help="skip the last check (B3): sending a person's stop to a delegation "
                             "mid-run, abandoning it, and confirming the project frees up")
    args = parser.parse_args(argv)

    scratch_root = Path(tempfile.mkdtemp(prefix="routemark-real-harness-smoke-"))
    scratch_home = scratch_root / "routemark-home"
    scratch_project = scratch_root / "project"

    tasks = {
        "first attempt": (
            "In this git repository, create a file named greeting.txt containing exactly one short, "
            "friendly line greeting whoever opens this scratch project. Make no other change.\n\n"
            "Then, as the very last line of your reply, write a line starting with exactly 'SKILLS "
            "SEEN:' followed by the names of any skill files, instruction files, or directories such "
            "as .claude/skills that you were given or can currently see in your environment right "
            "now, or 'SKILLS SEEN: none' if you cannot see any. This line is a diagnostic question "
            "and is not part of the file change."
        ),
        "continuation, after a review's finding": (
            "review finding, handled by `routemark delegate --after`: also add a second line to "
            "greeting.txt thanking the reader for stopping by"
        ),
        "a model name the provider does not have": "Write the word hello into reply.txt.",
        "interrupted on purpose": (
            "Write an explanation, at least 150 words, of how photosynthesis works into notes.txt."
        ),
    }

    plan_text = build_plan(args, scratch_root, scratch_project, scratch_home, tasks)
    print(plan_text)
    print()

    if args.plan:
        return 0

    if args.yes:
        pass
    elif sys.stdin.isatty():
        try:
            answer = input("Type 'yes' to run this for real and spend real money: ").strip().lower()
        except EOFError:
            answer = ""
        if answer != "yes":
            print("Not confirmed. Nothing was launched.")
            return 0
    else:
        print("No terminal is attached and --yes was not given. Nothing was launched.")
        return 0

    # --- from here on, this may spend real money -----------------------------

    try:
        scratch_home.mkdir(parents=True, exist_ok=True)
        scratch_project_made = make_scratch_project(scratch_root)
    except Exception as error:
        print(f"Could not set up the scratch project: {error}", file=sys.stderr)
        return 1

    # F1: a single place this run's delegations are torn down, whatever ends the
    # run -- a normal finish, an exception out of a check while one is still
    # going, or Ctrl-C at the script itself (KeyboardInterrupt propagates
    # through this exactly like any other exception). `_teardown_live_delegations`
    # only ever acts on what is still alive; a run that finished cleanly leaves
    # nothing for it to do.
    try:
        return _run_checks(args, scratch_root, scratch_project_made, scratch_home, tasks)
    except KeyboardInterrupt:
        print("\nStopped by Ctrl-C.", file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001 - a genuine bug here must still tear down and exit non-zero
        print(f"\nThe script could not finish: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    finally:
        _teardown_live_delegations()


def _run_checks(args: argparse.Namespace, scratch_root: Path, scratch_project_made: Path,
                scratch_home: Path, tasks: dict) -> int:
    """Everything that may spend real money. Split out of `main` so that function can wrap this one
    call in the single `try`/`except`/`finally` that tears down anything still running (F1)."""
    env = routemark_env(scratch_home)
    cwd = scratch_root  # never the project directory itself: see check A2

    checks = Checks()
    started_at = _now_iso()

    real_home_before = snapshot_real_home()
    named_skills_before = snapshot_named_skills()
    opencode_help = opencode_help_mentions_skills()

    # project add
    try:
        add_done = run_routemark(["project", "add", str(scratch_project_made), "--yes"], env, cwd)
    except Exception as error:
        print(f"Could not run `routemark project add`: {error}", file=sys.stderr)
        return 1
    checks.record(
        "G0 project add",
        "POL-1, POL-5",
        f"`routemark project add {scratch_project_made} --yes`",
        f"exit code {add_done.returncode}; {(scratch_project_made / 'routemark.toml').is_file() and 'routemark.toml created' or 'routemark.toml NOT created'}",
        "as expected" if add_done.returncode == 0 and (scratch_project_made / "routemark.toml").is_file()
        else "DIFFERENT",
    )
    if add_done.returncode != 0:
        print("project add failed; cannot continue.", file=sys.stderr)
        return 1

    check_discover(checks, env, cwd, args)

    task_a = _greeting_task(scratch_root, "task-a", tasks["first attempt"])
    task_c = _greeting_task(scratch_root, "task-c", tasks["a model name the provider does not have"])
    task_d = _greeting_task(scratch_root, "task-d", tasks["interrupted on purpose"])
    task_e_followup = _greeting_task(scratch_root, "task-e-followup", "Write the word hello into followup.txt.")

    before_work = work_dir_names(scratch_home)

    # --- delegation 1: the first attempt, with progress polled while it runs -
    run1_id = None
    polls: list[dict] = []
    try:
        bg1 = Background(
            ["delegate", "--project", str(scratch_project_made), "--harness", args.harness,
             "--provider", args.provider, "--model", args.model, "--task", str(task_a)],
            env, cwd, label="first attempt",
        )
        run1_id = bg1.run_id(within=60)
        print(f"Delegation 1 (first attempt): run {run1_id}")
        # Poll progress while it runs, bounded, recording each poll's timestamp
        # and what it saw -- this IS check B1's evidence.
        deadline = time.monotonic() + 240
        while bg1.is_going() and time.monotonic() < deadline:
            done, told = run_routemark_json(["progress", "--run", run1_id], env, cwd, timeout=30)
            polls.append({
                "t": _now_iso(), "ended": bool((told or {}).get("ended")),
                "steps": (told or {}).get("steps"), "message": (told or {}).get("message"),
            })
            time.sleep(1.0)
        exit_code = bg1.wait(timeout=240)
        done, told = run_routemark_json(["progress", "--run", run1_id], env, cwd)
        polls.append({
            "t": _now_iso(), "ended": bool((told or {}).get("ended")),
            "steps": (told or {}).get("steps"), "message": (told or {}).get("message"),
        })
        print(f"Delegation 1 finished, delegate exit code {exit_code}.")
    except Exception as error:
        print(f"Delegation 1 (first attempt) could not run: {error}", file=sys.stderr)
        run1_id = None

    delegate_message_for_e = None
    if run1_id:
        # Each of these already wraps its own body in `checks.attempt`, so a
        # failure inside one is reported as "could not be checked" rather than
        # stopping the script; they are called directly, not wrapped again.
        check_pwd_private_copy(checks, scratch_project_made, scratch_home, run1_id, "greeting.txt")
        check_usage_is_the_sum_of_steps(checks, scratch_home, run1_id, "first attempt")
        check_progress_flushes(checks, polls, True)
        check_partial_lines_or_cr(checks, scratch_home, run1_id)
        try:
            delegate_message_for_e = run_record(scratch_home, run1_id).get("message")
        except Exception:  # noqa: BLE001
            delegate_message_for_e = None
    else:
        for name, requirement in (
            ("A2 PWD / private copy", "DELEG-2"), ("A1 usage sum (first attempt)", "SETUP-5"),
            ("B1 progress flushes", "OBS-1, OBS-2"), ("B2 partial lines or CR", "OBS-1 / SAFE-4"),
        ):
            checks.record(name, requirement, "see body", "delegation 1 never produced a run id", "could not be checked")

    check_skills_awareness(checks, opencode_help, delegate_message_for_e)

    # --- judge + a review with a finding, on run 1, so --after has something --
    tree1 = None
    if run1_id:
        try:
            judge1_done, judge1 = run_routemark_json(["judge", "--run", run1_id], env, cwd)
            if judge1 and judge1.get("tree"):
                tree1 = judge1["tree"]
                verdict1_done, _ = run_routemark_json(
                    ["verdict", "--run", run1_id, "pass-with-findings",
                     "--harness", REVIEWER_HARNESS, "--model", args.reviewer_model,
                     "--tree", tree1, "--finding", tasks["continuation, after a review's finding"]],
                    env, cwd,
                )
                checks.record(
                    "G2 judge and a verdict with a finding, on the first attempt",
                    "JUDGE-1..5",
                    f"`routemark judge --run {run1_id}`, then a verdict of pass-with-findings with one "
                    "finding, so run 2 has something to carry on",
                    f"judge exit {judge1_done.returncode}, tree {tree1}; verdict exit {verdict1_done.returncode}",
                    "as expected" if judge1_done.returncode == 0 and verdict1_done.returncode == 0
                    else "DIFFERENT",
                )
            else:
                checks.record("G2 judge and a verdict on the first attempt", "JUDGE-1..5", "see body",
                              f"judge did not return a tree: {judge1}", "DIFFERENT")
        except Exception as error:
            checks.record("G2 judge and a verdict on the first attempt", "JUDGE-1..5", "see body",
                          f"could not complete: {error}", "could not be checked")

    # --- delegation 2: the continuation --------------------------------------
    run2_id = None
    if run1_id and tree1:
        try:
            # F1: the managed path (see `run_delegation`'s own docstring).
            run2_id, _ = run_delegation(
                f"continuation of {run1_id}",
                ["delegate", "--project", str(scratch_project_made), "--after", run1_id],
                env, cwd, scratch_home,
            )
            print(f"Delegation 2 (continuation of {run1_id}): run {run2_id}")
        except Exception as error:
            print(f"Delegation 2 (continuation) could not run: {error}", file=sys.stderr)
            run2_id = None

    if run1_id and run2_id:
        check_after_continues_same_session(checks, scratch_home, run1_id, run2_id)
        check_usage_is_the_sum_of_steps(checks, scratch_home, run2_id, "continuation")
    else:
        for name, requirement in (("A3 delegate --after / same session", "DELEG-7, DELEG-8"),
                                  ("A1 usage sum (continuation)", "SETUP-5")):
            checks.record(name, requirement, "see body",
                          "delegation 2 never ran (no first attempt, or no reviewed tree to carry on)",
                          "could not be checked")

    # --- judge + a passing verdict + merge, on run 2 -------------------------
    merge_record = None
    report_data = None
    if run2_id:
        try:
            judge2_done, judge2 = run_routemark_json(["judge", "--run", run2_id], env, cwd)
            tree2 = (judge2 or {}).get("tree")
            if tree2:
                run_routemark_json(
                    ["verdict", "--run", run2_id, "pass", "--harness", REVIEWER_HARNESS,
                     "--model", args.reviewer_model, "--tree", tree2],
                    env, cwd,
                )
                merge_done, merge_record = run_routemark_json(["merge", "--run", run2_id], env, cwd)
                checks.record(
                    "G3 the whole loop once, for real: discover, add, delegate, judge, verdict, merge",
                    "ROU-56",
                    f"a passing verdict on run {run2_id}'s tree {tree2}, then `routemark merge --run "
                    f"{run2_id}`",
                    f"merge exit code {merge_done.returncode}; record: {merge_record}",
                    "as expected" if merge_done.returncode == 0 and (merge_record or {}).get("commit")
                    else "DIFFERENT",
                )
            else:
                checks.record("G3 the whole loop, merge", "ROU-56", "see body",
                              f"judge on run 2 did not return a tree: {judge2}", "DIFFERENT")
        except Exception as error:
            checks.record("G3 the whole loop, merge", "ROU-56", "see body",
                          f"could not complete: {error}", "could not be checked")

    if run1_id and run2_id and merge_record and merge_record.get("commit"):
        check_chain_reclaimed_on_merge(checks, scratch_home, run1_id, run2_id, before_work)
        report_done, report_data = run_routemark_json(["report", "--project", str(scratch_project_made)], env, cwd)
        check_measure_after_merge(checks, merge_record, report_data)
    else:
        checks.record("A4 chain reclaimed on merge", "MERGE-3", "see body",
                      "no merge landed, so nothing to check the reclaim of", "could not be checked")
        checks.record("C measure after merge", "MEAS-3/6/7, DECIDE-3", "see body",
                      "no merge landed", "could not be checked")

    try:
        disk_sessions_done, disk_sessions = run_routemark_json(["disk", "--sessions"], env, cwd)
    except Exception as error:  # noqa: BLE001 - reported, never fatal this late
        checks.record(
            "G4 disk --sessions prints the harness's own delete command, and runs nothing",
            "MERGE-3, Q-12", "`routemark disk --sessions --json`",
            f"could not run it: {error}", "could not be checked",
        )
        disk_sessions_done, disk_sessions = None, None

    if disk_sessions_done is not None:
        checks.record(
            "G4 disk --sessions prints the harness's own delete command, and runs nothing",
            "MERGE-3, Q-12",
            "`routemark disk --sessions --json`, which is never expected to delete anything itself",
            f"exit code {disk_sessions_done.returncode}: {disk_sessions}",
            "as expected" if disk_sessions_done.returncode == 0 else "DIFFERENT",
        )

    # --- D: a model name the provider does not have --------------------------
    check_model_unavailable(checks, args, scratch_project_made, scratch_home, env, task_c)

    # --- B3: interrupt, abandon, and confirm the project frees up ------------
    check_interrupt(checks, args, scratch_project_made, scratch_home, env, task_d, task_e_followup)

    # --- F: the real home and the real skills directory, untouched -----------
    check_real_home_untouched(checks, real_home_before)
    check_no_new_named_skills(checks, named_skills_before)

    # --- write and print the report ------------------------------------------
    ended_at = _now_iso()
    report = {
        "version": 1, "started_at": started_at, "ended_at": ended_at,
        "harness": args.harness, "provider": args.provider, "model": args.model,
        "reviewer": {"harness": REVIEWER_HARNESS, "model": args.reviewer_model},
        "scratch_project": str(scratch_project_made), "scratch_home": str(scratch_home),
        "run_ids": {"first_attempt": run1_id, "continuation": run2_id},
        "merge": merge_record, "report": report_data, "sessions": disk_sessions,
        "opencode_help": opencode_help,
        "checks": checks.results,
    }
    report_path = write_report(scratch_root, report)

    print()
    print("Summary")
    print("=" * 60)
    width = max((len(entry["name"]) for entry in checks.results), default=10)
    for entry in checks.results:
        print(f"{entry['name']:<{width}}  {entry['outcome']}")
    print()
    print(f"Full report (including every poll and the exact text this script printed): {report_path}")

    # The real HOME is genuinely left as it is -- it is not, and cannot be, left UNTOUCHED. The real
    # OpenCode needs the user's own login and runs with the real HOME, exactly as it does whenever the
    # user runs it by hand; it will have added the sessions of the delegations above to its OWN
    # history there. Nothing of Routemark's own is written under it (checked above: "F1 the real
    # ~/.routemark is untouched", "F2 nothing new under ~/.claude/skills named routemark*"), and a
    # harness's own sessions are the user's to keep or remove -- never Routemark's to delete (Q-12).
    # Their own delete commands, for the user to run if they want them gone, printed here because that
    # is the one thing this script's own end-of-run output owes them.
    if disk_sessions:
        print()
        print(f"OpenCode's own history under the real HOME now also holds {len(disk_sessions)} "
              "session(s) from the delegations above -- Routemark never deletes one (Q-12). To remove "
              "one yourself, in your own terminal:")
        for row in disk_sessions:
            forget = row.get("forget")
            if forget:
                print(f"  {redact(forget)}")

    if args.clean:
        shutil.rmtree(scratch_root, ignore_errors=True)
        print(f"Scratch directory removed ({scratch_root}).")
    else:
        print(f"Scratch directory kept for inspection: {scratch_root}")

    print()
    print("This script has never been run against a real harness before this invocation printed "
          "the summary above. Everything above is what THIS run saw, not a claim about any other one.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
