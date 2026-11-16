"""A scratch home the size of a real one, for timing the summary (ROU-168).

    env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/large_home.py [--root DIR] [--profile] [--keep] [--kept]

Builds, under `--root` (default `/private/tmp/b33-B-home`), a home with its own `HOME` (`user/`),
`ROUTEMARK_HOME` (`state/`) and `CODEX_HOME`, never the real ones: 102 delegated tasks over 203 attempts in
eight projects (five of them naming the organisation `northwind`, one of those gone from disk), 88 merged, 9
abandoned and 5 unfinished (judged and waiting for a verdict, one waiting on an answer, one still open with
its harness's log and a process that is gone). The tasks go four at a time on one project, as a day does, and
a block's tasks share its Controller session: a Claude Code transcript in Claude Code's own line shape (about
`--per-task-kb` a task, some with subagent transcripts beside them), or, for two blocks in five, a Codex rollout
in Codex's shape (about `--codex-kb` a task) with one worker spawned from its manager. The oldest Claude Code
tasks carry no session on their records, so the report-time finder looks for theirs; each project's folder holds
sessions of other work too; and six direct runs make the baseline. Every session file's modification time is
its last line's. The people in it are Sam and Alex. Everything is made from one seed, so two homes built with
the same arguments hold the same facts and the same run ids. The default sizes make `routemark summary --json`
take about what it takes on a real home of 102 tasks (7.5 s of processor time on the machine that measured it).

Then it times, in this process, `runs.document()`, `summary.document()`, `summary.document("northwind")`, one card
of the Organisations page (`organisations.delivery`) and `/api/report` (`report.report`), each a first and a second
time, with the record parses of each build counted at `judge._read`, and with `--profile` names the Routemark
functions that took the time, by cumulative seconds. `--index` says what is done with the index of closed tasks
(the speed round, 2026-10-14): `kept` (the default: a home just built has none, so the first build writes it and
the second reads the open runs' records alone), `fresh` (removed first) or `none` (every record parsed every
build, as before the round); its size is printed at the end. `--fixture PATH` builds the
small home (`SMALL`) instead and writes its two documents to PATH: that is how
`tests/fixtures/summary_cheap/before.json` was made, from the code at `work/b33` (recorded again in the round's
fix pass with the organisation named `northwind`: the same documents, the name apart). The one command that
records it again is in `tests/test_summary_cheap.py`'s docstring and `tests/support/sweeps/README.md`.

Not collected by pytest. It gates nothing. `small()` is what `tests/test_summary_cheap.py` builds.
"""

from __future__ import annotations

import argparse
import cProfile
import io
import json
import os
import pstats
import random
import shutil
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

PROJECTS = (  # (name, organisation or None, still on disk)
    ("app", "northwind", True), ("api", "northwind", True), ("site", "northwind", True), ("billing", "northwind", True),
    ("mobile", "northwind", False), ("tools", None, True), ("infra", None, True), ("notes", None, True),
)
PEOPLE = ({"id": "0f0f0f0f-1111-4222-8333-444455556666", "name": "Sam", "claimed": False},
          {"id": "0a0a0a0a-7777-4888-9999-aaaabbbbcccc", "name": "Alex", "claimed": False})
MACHINE_ID = "5a" * 16
EPOCH = datetime(2026, 9, 1, 8, 0, tzinfo=timezone.utc)
CLAUDE_VERSION, CODEX_VERSION = "2.1.40", "0.130.0"
WORDS = ("the reconciler reads each ledger line and nets the refund against the next invoice so that the "
         "balance carried forward matches what the customer was told; tests cover the three cases ").split()


def _slug(path: Path) -> str:
    return "".join("-" if ch in "/." else ch for ch in str(path))


def _iso(at: datetime) -> str:
    return at.isoformat()


def _codex_time(at: datetime) -> str:
    return at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{at.microsecond // 1000:03d}Z"


class _Writer:
    """One Claude Code transcript, written line by line in Claude Code's own shape."""

    def __init__(self, path: Path, session_id: str, cwd: Path, rnd: random.Random):
        self.path, self.id, self.cwd, self.rnd = path, session_id, str(cwd), rnd
        self.lines: list[str] = []
        self.n = 0

    def _text(self, size: int) -> str:
        out, total = [], 0
        while total < size:
            word = self.rnd.choice(WORDS)
            out.append(word)
            total += len(word) + 1
        return " ".join(out)

    def turn(self, at: datetime, tool=None, given=None, result_size=0, text_size=300, sidechain=False):
        """An assistant message (a text block and, where given, a tool call, one line per block as Claude
        Code writes them, each repeating the usage), and the user line that carries the tool's result."""
        self.n += 1
        message_id = f"msg_{self.id[:8]}_{self.n:05d}"
        usage = {"input_tokens": self.rnd.randint(2, 40), "output_tokens": self.rnd.randint(80, 1600),
                 "cache_read_input_tokens": self.rnd.randint(20_000, 180_000),
                 "cache_creation_input_tokens": self.rnd.randint(200, 9_000)}
        blocks = [{"type": "text", "text": self._text(text_size)}]
        call = None
        if tool is not None:
            call = f"toolu_{self.id[:6]}{self.n:06d}"
            blocks.append({"type": "tool_use", "id": call, "name": tool, "input": given or {}})
        for block in blocks:
            self.lines.append(json.dumps({
                "parentUuid": str(uuid.UUID(int=self.rnd.getrandbits(128))), "isSidechain": sidechain,
                "userType": "external", "cwd": self.cwd, "sessionId": self.id, "version": CLAUDE_VERSION,
                "gitBranch": "main", "type": "assistant", "timestamp": _iso(at),
                "uuid": str(uuid.UUID(int=self.rnd.getrandbits(128))), "requestId": f"req_{self.n:08d}",
                "message": {"id": message_id, "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                            "content": [block], "stop_reason": None, "usage": usage}}))
        if call is not None:
            output = self._text(result_size)
            self.lines.append(json.dumps({
                "parentUuid": None, "isSidechain": sidechain, "userType": "external", "cwd": self.cwd,
                "sessionId": self.id, "version": CLAUDE_VERSION, "type": "user",
                "timestamp": _iso(at + timedelta(seconds=self.rnd.randint(2, 40))),
                "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call,
                                                         "content": output}]},
                "toolUseResult": {"stdout": output, "stderr": "", "interrupted": False}}))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("\n".join(self.lines) + "\n")


class _Rollout:
    """One Codex rollout, in Codex's own shape: a `session_meta` line, then items and cumulative usage."""

    def __init__(self, root: Path, at: datetime, session_id: str, cwd: Path, rnd: random.Random, parent=None):
        folder = root / at.strftime("%Y") / at.strftime("%m") / at.strftime("%d")
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / f"rollout-{at.strftime('%Y-%m-%dT%H-%M-%S')}-{session_id}.jsonl"
        self.rnd, self.ordinal = rnd, 0
        self.totals = {"input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0}
        source = {"subagent": {"thread_spawn": {"parent_thread_id": parent}}} if parent else "cli"
        self.lines = [json.dumps({"type": "session_meta", "timestamp": _codex_time(at), "ordinal": 0, "payload": {
            "id": session_id, "timestamp": _codex_time(at), "cwd": str(cwd), "cli_version": CODEX_VERSION,
            "source": source}})]

    def step(self, at: datetime, size: int):
        self.ordinal += 1
        text = " ".join(self.rnd.choice(WORDS) for _ in range(size // 6))
        self.lines.append(json.dumps({"type": "response_item", "timestamp": _codex_time(at), "ordinal": self.ordinal,
                                      "payload": {"type": "message", "role": "assistant",
                                                  "content": [{"type": "output_text", "text": text}]}}))
        cached = self.rnd.randint(10_000, 90_000)
        self.totals["cached_input_tokens"] += cached
        self.totals["input_tokens"] += cached + self.rnd.randint(500, 4_000)
        self.totals["output_tokens"] += self.rnd.randint(100, 1_500)
        self.ordinal += 1
        self.lines.append(json.dumps({"type": "token_usage_record", "timestamp": _codex_time(at),
                                      "ordinal": self.ordinal, "payload": {
                                          "thread_id": "thread-1", "turn_id": f"turn-{self.ordinal}",
                                          "thread_token_usage": dict(self.totals)}}))

    def save(self):
        self.path.write_text("\n".join(self.lines) + "\n")


def _a_harness_log(account: dict, kb: int, rnd: random.Random) -> str:
    """An OpenCode JSON event log of about `kb` KB, in the shape the fake harness writes: steps, each a
    start, a tool call with its output and a finish with its tokens."""
    session, lines, size, step = account["session"], [], 0, 0
    while size < kb * 1024:
        step += 1
        ts = 1_790_000_000_000 + step * 1000
        output = " ".join(rnd.choice(WORDS) for _ in range(300))
        for line in (
                {"type": "step_start", "timestamp": ts, "sessionID": session,
                 "part": {"id": f"prt_s{step}", "sessionID": session, "messageID": f"msg_{step}", "type": "step-start"}},
                {"type": "tool_use", "timestamp": ts, "sessionID": session,
                 "part": {"type": "tool", "tool": "bash", "callID": f"call_{step}",
                          "state": {"status": "completed", "input": {"command": "pytest -q"}, "output": output,
                                    "metadata": {"output": output, "exit": 0, "truncated": False}},
                          "id": f"prt_t{step}", "sessionID": session, "messageID": f"msg_{step}"}},
                {"type": "step_finish", "timestamp": ts, "sessionID": session,
                 "part": {"id": f"prt_f{step}", "sessionID": session, "messageID": f"msg_{step}", "type": "step-finish",
                          "reason": "tool-calls", "cost": 0,
                          "tokens": {"total": 838, "input": 123, "output": 45, "reasoning": 0,
                                     "cache": {"read": 600, "write": 70}}}}):
            text = json.dumps(line)
            lines.append(text)
            size += len(text) + 1
    return "\n".join(lines) + "\n"


def _run_id(at: datetime, rnd: random.Random) -> str:
    return at.strftime("%Y%m%dT%H%M%S") + "-" + "".join(rnd.choice("0123456789abcdef") for _ in range(6))


def build(root: Path, tasks: int = 102, attempts: int = 203, per_task_kb: int = 2600, codex_kb: int = 9000,
          others: int = 6, log_kb: int = 3000, seed: int = 7, projects: int = len(PROJECTS),
          record_kb: int = 0, kept: bool = False) -> dict:
    """Make the home under `root` (emptied first) and hand back the environment that points at it.

    `projects` beyond the eight named ones adds `p9`, `p10`, ... (every other one naming the organisation);
    `record_kb` pads each ended attempt's record with check output so the records weigh what a real
    home's do (the speed round, 2026-10-14: a median around `record_kb` KB, a long tail to about 60 times
    it), which is where the time of reading every record goes. `kept` keeps on every merged task's tip and
    every direct run the Controller's figure the close would have kept (`measure.figure_at_the_close`, the
    founder's 1 A of 2026-10-14), worked out over the home's own records and sessions once they are written:
    a home as if every task had closed under that rule."""
    global PROJECTS
    PROJECTS = tuple(PROJECTS[:8]) + tuple((f"p{n}", "northwind" if n % 2 else None, True)
                                           for n in range(9, projects + 1))
    root = Path(root)
    if root.exists():
        shutil.rmtree(root)
    user, state, work = root / "user", root / "state", root / "work"
    for folder in (user, work):
        folder.mkdir(parents=True)
    from unittest import mock

    from routemark import state as the_state
    with mock.patch.dict(os.environ, {"HOME": str(user), "ROUTEMARK_HOME": str(state)}):
        the_state.open_home()  # the home is made by Routemark's own code, as the driver's records are
    (state / "runs").mkdir(exist_ok=True)
    (state / "work").mkdir(exist_ok=True)  # the working area, where an open project's ask folders are
    rnd = random.Random(seed)
    (state / "machine-id").write_text(MACHINE_ID + "\n")

    paths = {}
    for name, org, there in PROJECTS:
        path = work / name
        paths[name] = path
        if not there:
            continue
        path.mkdir()
        lines = ['containment = "open"', 'data_policy = "unrestricted"']
        if org:
            lines.append(f'org = "{org}"')
        (path / "routemark.toml").write_text("\n".join(lines) + "\n\n[checks]\ncommands = [\"pytest -q\"]\n")

    # How many attempts each task has: as many with three as the total asks, then twos, then ones.
    counts = [1] * tasks
    extra = attempts - tasks
    for n in range(tasks):
        if extra <= 0:
            break
        add = 2 if extra >= 2 and n % 5 == 0 else 1
        counts[n] += add
        extra -= add
    rnd.shuffle(counts)

    codex_root = user / ".codex" / "sessions"
    records: dict[str, dict] = {}
    clock = EPOCH
    session = None  # the Claude Code session being written: (writer, project, tasks so far)
    rollout = None
    questioned = None
    logs: dict[str, int] = {}  # run id -> KB of harness log to write beside its record
    unfinished_at = set(range(tasks - 5, tasks))
    abandoned_at = {n for n in range(tasks) if n % 11 == 5}
    # Four tasks at a time on one project, as a day's work goes; two blocks in five driven by Codex; the
    # oldest Claude Code tasks from before a session was recorded on a run, so the finder looks for theirs.
    codex_at = {n for n in range(tasks) if (n // 4) % 5 in (1, 3) and n not in unfinished_at}
    unrecorded_at = {n for n in range(16) if n not in codex_at}

    for n in range(tasks):
        name, org, _ = PROJECTS[(n // 4) % len(PROJECTS)]
        project = paths[name]
        person = PEOPLE[n % 2] if org else None
        controller = "codex" if n in codex_at else "claude-code"
        clock += timedelta(minutes=rnd.randint(20, 90))
        began = clock
        task_text = f"Task {n}: " + " ".join(rnd.choice(WORDS) for _ in range(30))
        kind = rnd.choice(("tests", "refactor", "feature", "fix"))

        # The Controller's session: the tasks of one block share one Claude Code session, or one Codex rollout,
        # and the second Codex task of a block has a worker spawned from its manager.
        if controller == "claude-code":
            if session is None or session[1] != name or session[2] >= 4:
                if session is not None:
                    session[0].save()
                sid = str(uuid.UUID(int=rnd.getrandbits(128)))
                writer = _Writer(user / ".claude" / "projects" / _slug(project) / f"{sid}.jsonl", sid, project, rnd)
                writer.turn(began - timedelta(minutes=30), "Read", {"file_path": str(project / "README.md")}, 4000)
                session = [writer, name, 0]
            session[2] += 1
            writer = session[0]
        else:
            if rollout is None or rollout[2] != name or rollout[1] >= 4:
                if rollout is not None:
                    rollout[0].save()
                rollout = [_Rollout(codex_root, began - timedelta(minutes=10), str(uuid.UUID(int=rnd.getrandbits(128))),
                                    project, rnd), 0, name]
            rollout[1] += 1

        ids, at = [], began + timedelta(minutes=3)
        if controller == "claude-code":
            heredoc = (f"cat > /tmp/task-{n}.txt <<'EOF'\n{task_text}\nEOF\n"
                       f".venv/bin/routemark delegate --began {_iso(began)} --kind {kind} < /tmp/task-{n}.txt")
            writer.turn(at - timedelta(seconds=30), "Bash", {"command": heredoc}, 2000)
        for a in range(counts[n]):
            run_id = _run_id(at, rnd)
            while run_id in records:
                run_id = _run_id(at, rnd)
            started, ended = at, at + timedelta(minutes=rnd.randint(8, 25))
            last_of_task = a == counts[n] - 1
            still_going = n in unfinished_at and last_of_task
            account = {
                "run": run_id, "project": str(project), "controller": controller, "harness": "opencode",
                "provider": "fakeprovider", "model": "fake-model", "version": "1.18.35",
                "started": _iso(started), "session": f"ses_{run_id[-6:]}",
                "contract": {"task": task_text, "scope": ["src/"], "acceptance": ["pytest -q passes"]},
            }
            if a == 0:
                account["task"] = {"kind": kind}
                account["task"]["began"] = _iso(began)
                account["task"]["estimate_tokens"] = rnd.randint(40_000, 400_000)
                if org:
                    account.update({"org": org, "project_name": name})
                if person:
                    account.update({"person": dict(person), "person_org": org})
                if controller == "claude-code" and n not in unrecorded_at:
                    account["controller_session"] = str(writer.path)
                    account["controller_session_told"] = True
            else:
                account["after"] = ids[-1]
            if not (still_going and n % 5 == 0):
                account.update({"ended": _iso(ended), "exit_code": 0,
                                "usage": {"input": rnd.randint(20_000, 400_000), "output": rnd.randint(2_000, 40_000),
                                          "cache_read": rnd.randint(100_000, 4_000_000)}})
                tree = "%040x" % rnd.getrandbits(160)
                start_commit = "%040x" % rnd.getrandbits(160)
                account["start_commit"] = start_commit
                account["judgement"] = {
                    "tree": tree, "start_commit": start_commit, "judged": _iso(ended + timedelta(minutes=1)),
                    "changed": ["src/x.py"], "credential_scan": {"complete": True, "hits": [], "unscanned": []},
                    "checks": [{"command": "pytest -q", "exit_code": 0 if last_of_task else 1, "seconds": 3.0,
                                "output": "ok"}]}
                if not (still_going and n % 5 != 0):
                    verdict = "pass" if last_of_task else "fail"
                    account["review"] = {"verdict": verdict, "tree": tree, "harness": "opencode",
                                         "model": "fake-reviewing-model",
                                         "recorded": _iso(ended + timedelta(minutes=4)), "findings": []}
            ids.append(run_id)
            records[run_id] = account
            if controller == "claude-code":
                steps = max(6, per_task_kb * 1024 // counts[n] // 4200)
                for s in range(steps):
                    moment = started + (ended - started) * (s / steps)
                    tool = ("Bash", {"command": f".venv/bin/routemark wait --run {run_id} --wait-up-to 540"}) \
                        if s % 4 == 0 else ("Read", {"file_path": str(project / "src" / f"m{s}.py")})
                    writer.turn(moment, *tool, result_size=rnd.randint(1500, 5000))
                writer.turn(ended + timedelta(minutes=2), "Bash", {"command": f".venv/bin/routemark judge --run {run_id}"},
                            6000)
                writer.turn(ended + timedelta(minutes=4), "Bash",
                            {"command": f".venv/bin/routemark verdict --run {run_id} --verdict pass"}, 800)
            else:
                steps = max(4, codex_kb * 1024 // counts[n] // 6000)
                for s in range(steps):
                    rollout[0].step(started + (ended - started) * (s / steps), 5000)
            at = ended + timedelta(minutes=6)

        tip = records[ids[-1]]
        if n in unfinished_at:
            # A run still open keeps its harness's log, as every run does, and the process it recorded.
            # A pid past the largest any system hands out (Linux's limit is 2**22), so it is gone everywhere.
            tip["delegate_process"] = {"pid": 2**22 + 1000 + n, "since": "Tue Sep  9 10:00:00 2026"}
            logs[ids[-1]] = log_kb
            if n == tasks - 3:
                questioned = ids[-1]  # its delegate asks a question nobody has answered, below
            clock = at
            continue
        end_at = at + timedelta(minutes=1)
        cost = {"window": {"from": _iso(began), "to": _iso(end_at)},
                "delegate": {"usage": {"input": 1, "output": 1}, "attempts": len(ids), "chain": list(ids)},
                "controller": {"name": controller}, "estimate_tokens": records[ids[0]]["task"]["estimate_tokens"]}
        if controller == "claude-code" and n not in unrecorded_at:
            cost["controller"]["session"] = str(writer.path)
        elif controller == "codex":
            cost["controller"]["session"] = str(rollout[0].path)
            if rollout[1] == 2:  # a worker spawned from the manager inside this task's window
                worker = _Rollout(codex_root, began + timedelta(minutes=5), str(uuid.UUID(int=rnd.getrandbits(128))),
                                  project, rnd, parent=rollout[0].path.stem.split("-", 6)[-1])
                for s in range(40):
                    worker.step(began + timedelta(minutes=6, seconds=10 * s), 5000)
                worker.save()
        tip["cost"] = cost
        if n in abandoned_at:
            tip["abandoned"] = {"at": _iso(end_at), "why": "not needed"}
        else:
            tip["merge"] = {"at": _iso(end_at), "commit": "%040x" % rnd.getrandbits(160),
                            "tree": tip.get("judgement", {}).get("tree"), "accepted": [], "accepted_checks": [],
                            "waiver": None, "cleared": [], "branch": "main"}
            if controller == "claude-code":
                writer.turn(end_at - timedelta(seconds=20), "Bash",
                            {"command": f".venv/bin/routemark merge --run {ids[-1]}"}, 1200)
        clock = end_at
    if session is not None:
        session[0].save()
    if rollout is not None:
        rollout[0].save()

    # Subagent transcripts beside a few sessions, as Claude Code keeps them.
    sessions = sorted((user / ".claude" / "projects").rglob("*.jsonl"))
    for path in sessions[::6]:
        folder = path.parent / path.stem / "subagents"
        folder.mkdir(parents=True, exist_ok=True)
        first = json.loads(path.read_text().splitlines()[0])
        start = datetime.fromisoformat(first["timestamp"]) + timedelta(hours=1)
        for k in range(2):
            agent = _Writer(folder / f"agent-{k:04x}.jsonl", first["sessionId"], Path(first["cwd"]), rnd)
            for s in range(24):
                agent.turn(start + timedelta(minutes=s), "Grep", {"pattern": "def "}, 3000, sidechain=True)
            agent.save()

    # Sessions of other work in each project's folder, as a real one has: none of them recorded on a run.
    for name, _, _ in PROJECTS:
        for k in range(others):
            at = EPOCH + timedelta(hours=rnd.randint(0, 24 * 9))
            sid = str(uuid.UUID(int=rnd.getrandbits(128)))
            other = _Writer(user / ".claude" / "projects" / _slug(paths[name]) / f"{sid}.jsonl", sid, paths[name], rnd)
            for s in range(90):
                other.turn(at + timedelta(minutes=s), "Read", {"file_path": f"docs/o{s}.md"}, 4000)
            other.save()

    # Six direct runs, each its own short session.
    for d in range(6):
        clock += timedelta(hours=2)
        name = PROJECTS[d % 3][0]
        sid = str(uuid.UUID(int=rnd.getrandbits(128)))
        writer = _Writer(user / ".claude" / "projects" / _slug(paths[name]) / f"{sid}.jsonl", sid, paths[name], rnd)
        run_id = _run_id(clock, rnd)
        writer.turn(clock - timedelta(seconds=10), "Bash", {"command": ".venv/bin/routemark direct begin"}, 300)
        for s in range(30):
            writer.turn(clock + timedelta(minutes=s), "Edit", {"file_path": f"src/d{s}.py"}, 2500)
        ended = clock + timedelta(minutes=31)
        writer.turn(ended - timedelta(seconds=5), "Bash", {"command": f".venv/bin/routemark direct end --run {run_id}"}, 300)
        writer.save()
        records[run_id] = {"run": run_id, "project": str(paths[name]), "direct": {"controller": "claude-code",
                                                                                   "began": _iso(clock)},
                           "started": _iso(clock), "ended": _iso(ended), "org": "northwind", "project_name": name,
                           "controller_session": str(writer.path), "controller_session_told": True,
                           "cost": {"window": {"from": _iso(clock), "to": _iso(ended)}, "delegate": None,
                                    "controller": {"name": "claude-code", "session": str(writer.path)}}}

    for run_id, account in records.items():
        folder = state / "runs" / run_id
        folder.mkdir(parents=True, exist_ok=True)
        if record_kb and isinstance(account.get("judgement"), dict):
            # Lognormal about the median, capped: a real home's records (the MacBook, 2026-10-12) had a
            # median of 28 KB, a mean of 78 KB and one of 1.7 MB.
            size = min(int(record_kb * 1024 * rnd.lognormvariate(0, 1.4)), record_kb * 1024 * 60)
            account["judgement"]["checks"][0]["output"] = " ".join(
                rnd.choice(WORDS) for _ in range(size // 6))
        (folder / "run.json").write_text(json.dumps(account, indent=2) + "\n")
        if run_id in logs:
            (folder / "output.log").write_text(_a_harness_log(account, logs[run_id], rnd))

    # Each session file as last written when its last line was, the way a real one's time stands.
    for path in list((user / ".claude" / "projects").rglob("*.jsonl")) + list((user / ".codex").rglob("*.jsonl")):
        last = json.loads(path.read_text().splitlines()[-1])
        stamp = datetime.fromisoformat(last["timestamp"].replace("Z", "+00:00")).timestamp()
        os.utime(path, (stamp, stamp))

    # The question, in the ask folder Routemark makes for the run, as a delegate leaves it there.
    from routemark import asks
    with mock.patch.dict(os.environ, {"HOME": str(user), "ROUTEMARK_HOME": str(state)}):
        folder = asks.made_for(questioned, records[questioned]) / "1"
    folder.mkdir()
    (folder / "question.txt").write_text("Which of the two ledgers is the one of record?\n")
    asked_at = (clock - timedelta(minutes=5)).timestamp()  # when it was asked is the file's own time
    os.utime(folder / "question.txt", (asked_at, asked_at))
    env = {"HOME": str(user), "ROUTEMARK_HOME": str(state), "CODEX_HOME": str(user / ".codex")}
    if kept:
        keep_figures(records, state, env)
    return env


def keep_figures(records: dict, state: Path, env: dict) -> int:
    """Keep on every merged task's tip and every ended direct run the figure its close would have kept, through
    the one function the close uses over the home the environment points at; how many were kept.

    Every task has closed, so each figure is worked out over the whole closed group of its session: the
    same number the closes would have kept one by one (`tests/test_figure_kept.py`). A task whose figure
    cannot be worked out (no session read at its merge) keeps none, as at a real close."""
    from unittest import mock

    from routemark import measure

    kept = 0
    with mock.patch.dict(os.environ, env):
        for run_id, account in records.items():
            cost = account.get("cost")
            closed = "merge" in account or ("direct" in account and account.get("ended"))
            if not closed or not isinstance(cost, dict) or not isinstance(cost.get("controller"), dict):
                continue
            session = cost["controller"].get("session")
            if not isinstance(session, str):
                continue
            figure, _ = measure.figure_at_the_close(run_id, account, cost["window"]["to"], session)
            if figure is None:
                continue
            cost["controller"]["figure"] = figure
            (state / "runs" / run_id / "run.json").write_text(json.dumps(account, indent=2) + "\n")
            kept += 1
    return kept


def _size(root: Path) -> str:
    total = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    sessions = list((root / "user").rglob("*.jsonl"))
    return f"{len(sessions)} session files, {sum(p.stat().st_size for p in sessions) / 1e6:.1f} MB of them; {total / 1e6:.1f} MB in all"


# The small home `tests/test_summary_cheap.py` builds, and the recorded documents it is compared with were
# made from: the same shape as the large one, a quarter of the tasks and a fraction of the sizes.
SMALL = {"tasks": 24, "attempts": 48, "per_task_kb": 60, "codex_kb": 150, "others": 2, "log_kb": 16}


def small(root: Path) -> dict:
    """The small home, under `root`: what `build` makes with `SMALL`."""
    return build(root, **SMALL)


def documents() -> dict:
    """The whole machine's document and the organisation's, each without `made`, from the home the
    environment points at: what the fixture records and what the test compares with it."""
    from routemark import skills, summary

    return {"routemark": skills.installed_version(),
            "documents": {str(org): {k: v for k, v in summary.document(org).items() if k != "made"}
                          for org in (None, "northwind")}}


def _timed(what, profile):
    began, cpu = time.perf_counter(), time.process_time()
    if profile:
        profiler = cProfile.Profile()
        profiler.enable()
    what()
    if profile:
        profiler.disable()
    return time.perf_counter() - began, time.process_time() - cpu, (profiler if profile else None)


def top_functions(profiler, count: int = 15) -> list[str]:
    stats = pstats.Stats(profiler, stream=io.StringIO())
    rows = [(v[3], v[1], f"{Path(k[0]).name}:{k[1]}({k[2]})") for k, v in stats.stats.items()
            if "routemark" in k[0] or k[0].startswith("~")]
    return [f"{name}: {cum:.2f}s cumulative, {calls} call(s)" for cum, calls, name in sorted(rows, reverse=True)[:count]]


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("--root", default="/private/tmp/b33-B-home")
    ask.add_argument("--profile", action="store_true")
    ask.add_argument("--keep", action="store_true", help="leave the scratch home in place")
    ask.add_argument("--reuse", action="store_true", help="time the home already at --root, do not build it")
    ask.add_argument("--per-task-kb", type=int, default=2600, help="Claude Code transcript per task (default 2600)")
    ask.add_argument("--codex-kb", type=int, default=9000, help="Codex rollout per task (default 9000)")
    ask.add_argument("--tasks", type=int, default=102)
    ask.add_argument("--attempts", type=int, default=203)
    ask.add_argument("--projects", type=int, default=len(PROJECTS), help="how many projects (default 8)")
    ask.add_argument("--record-kb", type=int, default=0, help="pad each record's check output: the median in KB")
    ask.add_argument("--kept", action="store_true",
                     help="keep on every merged task's tip and every direct run the Controller's figure its close "
                          "would have kept (the founder's 1 A of 2026-10-14)")
    ask.add_argument("--fixture", help="build the SMALL home at --root and write its two documents, as JSON, here")
    ask.add_argument("--index", choices=("kept", "fresh", "none"), default="kept",
                     help="the index of closed tasks (the speed round): as the home has it (kept, the default; a "
                          "home just built has none, so the first build writes it), removed first (fresh), or "
                          "neither read nor written, every record parsed every build (none)")
    args = ask.parse_args()
    root = Path(args.root)
    if args.fixture:
        os.environ.update(small(root))
        Path(args.fixture).write_text(json.dumps(documents(), indent=1, sort_keys=True) + "\n")
        shutil.rmtree(root, ignore_errors=True)
        return
    if not args.reuse:
        env = build(root, tasks=args.tasks, attempts=args.attempts, per_task_kb=args.per_task_kb,
                    codex_kb=args.codex_kb, projects=args.projects, record_kb=args.record_kb, kept=args.kept)
    else:
        env = {"HOME": str(root / "user"), "ROUTEMARK_HOME": str(root / "state"), "CODEX_HOME": str(root / "user" / ".codex")}
    os.environ.update(env)
    print(f"# The scratch home\n\n{_size(root)}\n")
    from routemark import closed, judge, organisations, report, runs, summary

    # Every parse of a record goes through `judge._read`, the one door: counted per build, so the index of
    # closed tasks (`closed`, the speed round) shows as the open runs' parses alone from the second build on.
    parses = {"count": 0}
    the_door = judge._read

    def counting(run_id):
        parses["count"] += 1
        return the_door(run_id)

    judge._read = counting
    index = root / "state" / closed.FILE
    if args.index == "none":
        index.unlink(missing_ok=True)
        closed._read_index = lambda home: closed._Index({}, {}, 0)
        closed._write_lines = lambda home, lines, compact=None: None
    elif args.index == "fresh":
        index.unlink(missing_ok=True)
    asks = [("runs.document(), the console's /api/runs", lambda: runs.document())]
    asks += [(f"summary.document({org!r})", lambda org=org: summary.document(org)) for org in (None, "northwind")]
    asks += [("organisations.delivery('northwind'), one card of the Organisations page", lambda: organisations.delivery("northwind")),
             ("report.report(None), the console's /api/report", lambda: report.report(None))]
    for said, what in asks:
        for which in ("first", "second"):
            parses["count"] = 0
            wall, cpu, profiler = _timed(what, args.profile and which == "first" and said.startswith("summary"))
            print(f"- {said}, {which} build in this process: {wall:.2f}s wall, {cpu:.2f}s processor, "
                  f"{parses['count']} record parses")
            if profiler is not None:
                print("\n  Top functions by cumulative time (that build, under cProfile):\n")
                for line in top_functions(profiler):
                    print(f"  - {line}")
                print()
    if index.is_file():
        print(f"\nThe index of closed tasks ({closed.FILE}): {index.stat().st_size / 1e6:.2f} MB, "
              f"{sum(1 for line in index.read_text().splitlines() if line.strip())} lines")
    if not args.keep:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "src"))
    main()
