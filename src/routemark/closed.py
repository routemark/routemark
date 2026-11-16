"""The index of closed tasks: one line per closed task, appended at the close, read with the open runs' records.

The founder's decision 2 A of 2026-10-14 (CON-1, TEAM-1, OBS-5). Every runs document (asked every 5 s by
the console), every summary and every send opened and parsed every `run.json` on the machine: 205 records
in 0.05 s today, about 2.5 s at 10,000, three years at today's rate. A task that has closed (a merged or
abandoned chain of attempts, or an ended direct run) does not change by itself, so its records are read
once more at the close and what the three readers read of them is kept in ONE append-only file in the
state home, `closed` (JSON lines; the kind's name is the file's name, declared in `state.RECORD_KINDS`).

**The records stay the truth; the index is rebuildable from them, so nothing can be lost through it.**
`records()` is the one reader. It walks `runs/` as `report._all_records` does (ids checked with
`judge.RUN_ID`, in sorted order) and, for each record, uses its line only where the record's file on disk
still stands as the line says (one `lstat`: its size and modification time); otherwise the record is read
from disk through `judge._read`, the one door, and a closed task read that way gets a fresh line so the
next read is fast. So a missing index is rebuilt by the first read; one that is behind (a claim, an
attribution, an edit by hand) is corrected by that record's read; a line that will not parse, or is not
the one shape below, is skipped and its records read from disk. The dict handed back is {run id: record},
cut down for a closed attempt and whole for an open one, and `report._chains`, `_tasks`, `_failures`,
`_reviewers`, `_direct`, `_left_out`, `summary._task`, `_attempt`, `_ended_attempt` and
`measure.claude_usage` run over it UNCHANGED: the document built from the index is the document built
from the records, byte for byte but for `made` (`tests/test_closed_index.py`).

**One line**: `{"task": the first attempt's id, "tip": the tip's, "status": merged | abandoned | ended,
"closed": when, as the record holds it, "routemark": the version that wrote the line, "attempts": [{"run",
"size", "mtime_ns", "record"}, ...]}`, every attempt of the chain in order, its record cut down to the keys
the three readers read (`KEPT`, and the nested cuts in `cut_down`): never a check's output, a judgement's
changed list, a question's words or the harness's last words, which is the whole saving. Each line is read
as narrowly as anything read from the home (`_a_line`: key by key), the file is opened without following a
link and must be a regular file, its size is capped (`_FILE_CAP`) and a line's too (`_LINE_CAP`): over
either cap the index is ignored, the records are read, and nothing stops.

**Writes.** A line is appended whole, in one `write`, through `O_APPEND` under an advisory lock
(`fcntl.flock`) on the file, so the console's thread, the sender's child and a merge never interleave one.
When the file holds more than twice as many lines as closed tasks (every claim appends a fresh line for its
task), the reader rewrites it compacted: the latest line of each task as it read them, to a temporary file in
the home, renamed over the index under the same lock; a line appended between that read and the rewrite is
missed by the compaction, and the next read re-makes it from the task's records. A home that cannot be written (Codex on Linux) gets no index
and no error: nothing is said at all, because the index is Routemark's own convenience, and the one place
the unwritable-home words live is `state.a_first_write_in`. Nothing here raises for the index's sake; what
`report._all_records` raises for the home (`state.existing_home`, `judge.not_a_link`) is raised the same.
Nothing that leaves a machine changes.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import secrets
import stat
from pathlib import Path
from typing import NamedTuple

from . import judge, state
from .errors import Problem

FILE = "closed"
_FILE_CAP = 512 * 1024 * 1024  # bytes: three years of closes at today's rate come nowhere near it
_LINE_CAP = 16 * 1024 * 1024  # bytes: one task's line, every attempt cut down
STATUSES = ("merged", "abandoned", "ended")
_LINE_KEYS = frozenset({"task", "tip", "status", "closed", "routemark", "attempts"})
_ATTEMPT_KEYS = frozenset({"run", "size", "mtime_ns", "record"})

# The keys of a closed attempt's record the three readers read (`runs`, `summary`, `organisations.send`),
# kept whole in its line. What is not here is never read of a CLOSED record by them, and is left out:
# a question's words (`questions`), the harness's last words (`message`), the kept log's reading. `cost` is
# kept whole: a closed task's Controller figure is on it (`cost.controller.figure`, his 1 A of 2026-10-14),
# and `measure.claude_usage` reads the rest of it for a task that kept none. `contract` is kept whole too
# (its task, scope and acceptance): the summary sends the task text on the project's opt-in, and the usage
# reading matches the turn that wrote the contract whole (`measure._the_contract`).
KEPT = ("run", "project", "controller", "harness", "provider", "model", "version", "started", "ended",
        "exit_code", "session", "after", "resumed_as", "copy_of", "direct", "task", "contract", "org",
        "project_name", "person", "person_org", "usage", "cost", "merge", "abandoned", "interrupted", "stopped",
        "held", "ended_in_error", "attribution", "attributed", "review", "adversarial_reviews",
        "delegate_process", "controller_session", "controller_session_told", "seconds", "start_commit",
        "containment")  # the containment a run was started with, which a merge sends (TEAM-1 format 5)
_A_CHECK = ("command", "exit_code", "seconds")  # `merge.the_checks_that_did_not_pass`, `how_each_check_ended`
_A_JUDGEMENT = ("judged", "tree", "start_commit")  # `summary._attempt`, `_merge`, `runs._its_review`
_A_CATCH_UP = ("tree", "onto")  # `merge._the_catch_up_on_record`, and its scan and checks beside them


def _checks_cut(checks):
    """A judgement's checks, each cut to the three facts the readers read; an entry that is not a dict is
    kept as it is, because `the_checks_that_did_not_pass` counts it as one that did not pass."""
    if not isinstance(checks, list):
        return checks
    return [{key: check[key] for key in _A_CHECK if key in check} if isinstance(check, dict) else check
            for check in checks]


def _judgement_cut(judgement):
    """A judgement cut to what the readers read: its times and ids, its checks cut, its credential scan as
    `judge.the_findings_of` reads it (complete, hits, unscanned: the scanner never puts a value in a hit) and,
    where a merge after a move left one, the catch-up cut the same way. Never `output`, `changed` or `caught_up`'s
    changed list."""
    if not isinstance(judgement, dict):
        return judgement
    cut = {key: judgement[key] for key in _A_JUDGEMENT if key in judgement}
    for key in ("checks", "hidden_checks"):
        if key in judgement:
            cut[key] = _checks_cut(judgement[key])
    if "credential_scan" in judgement:
        scan = judgement["credential_scan"]
        cut["credential_scan"] = ({key: scan[key] for key in ("complete", "hits", "unscanned") if key in scan}
                                  if isinstance(scan, dict) else scan)
    caught = judgement.get("caught_up")
    if isinstance(caught, dict):
        # The catch-up holds its checks and its scan under the same keys a judgement does: cut the same way.
        its_checks_and_scan = {key: caught[key] for key in ("checks", "hidden_checks", "credential_scan") if key in caught}
        cut["caught_up"] = {**{key: caught[key] for key in _A_CATCH_UP if key in caught},
                            **_judgement_cut(its_checks_and_scan)}
    return cut


def cut_down(account: dict) -> dict:
    """A closed attempt's record cut to what the three readers read of it: `KEPT` whole, `judgement`
    cut (`_judgement_cut`), `reclaimed` as its time alone (its presence is the fact `judge.gave_its_work_back`
    reads) and `last_step` as the two counters `progress._what_the_last_step_was_sent` reads."""
    kept = {key: account[key] for key in KEPT if key in account}
    if "judgement" in account:
        kept["judgement"] = _judgement_cut(account["judgement"])
    if "reclaimed" in account:
        reclaimed = account["reclaimed"]
        kept["reclaimed"] = {"at": reclaimed.get("at")} if isinstance(reclaimed, dict) else reclaimed
    if "last_step" in account:
        step = account["last_step"]
        kept["last_step"] = ({key: step[key] for key in ("input", "cache_read") if key in step}
                             if isinstance(step, dict) else step)
    return kept


# --- the file, read ----------------------------------------------------------------------------------


class _Index(NamedTuple):
    """What the index holds, as read: each attempt's (size, mtime_ns, record) from the latest line that
    holds it, each task's latest line as its text, and how many lines the file held in all."""

    attempts: dict
    by_task: dict
    lines: int


# What a line's record may hold, and no more: `KEPT`, and the three keys `cut_down` cuts.
_RECORD_KEYS = frozenset(KEPT) | {"judgement", "reclaimed", "last_step"}
_JUDGEMENT_KEYS = frozenset(_A_JUDGEMENT) | {"checks", "hidden_checks", "credential_scan", "caught_up"}
_SCAN_KEYS = frozenset({"complete", "hits", "unscanned"})
_CATCH_UP_KEYS = frozenset(_A_CATCH_UP) | {"checks", "hidden_checks", "credential_scan"}


def _checks_within_the_cut(checks) -> bool:
    return not isinstance(checks, list) or all(
        not isinstance(check, dict) or set(check) <= set(_A_CHECK) for check in checks)


def _judgement_within_the_cut(judgement, keys) -> bool:
    if not isinstance(judgement, dict):
        return True
    if not set(judgement) <= keys:
        return False
    if not all(_checks_within_the_cut(judgement.get(key)) for key in ("checks", "hidden_checks")):
        return False
    scan = judgement.get("credential_scan")
    if isinstance(scan, dict) and not set(scan) <= _SCAN_KEYS:
        return False
    caught = judgement.get("caught_up")
    return caught is None or _judgement_within_the_cut(caught, _CATCH_UP_KEYS)


def _within_the_cut(record: dict) -> bool:
    """Whether a line's record holds no key outside what `cut_down` keeps, the nested cuts included: a line
    holding more than a line is written with is not one Routemark wrote."""
    if not set(record) <= _RECORD_KEYS:
        return False
    if not _judgement_within_the_cut(record.get("judgement"), _JUDGEMENT_KEYS):
        return False
    reclaimed = record.get("reclaimed")
    if isinstance(reclaimed, dict) and not set(reclaimed) <= {"at"}:
        return False
    step = record.get("last_step")
    return not isinstance(step, dict) or set(step) <= {"input", "cache_read"}


def _says_what_the_status_says(status: str, record: dict) -> bool:
    """Whether the tip's record carries the fact the line's status names, as `_status_of` reads it."""
    if status == "ended":
        return "direct" in record and bool(record.get("ended"))
    return "direct" not in record and ("merge" if status == "merged" else "abandoned") in record


def _a_line(parsed) -> dict | None:
    """The parsed line where it is exactly the shape a line has, key by key, else None.

    Each attempt's record must carry the attempt's own `run`, a `project` that is a string or none, and no
    key outside what a line keeps (`_within_the_cut`); the tip's record must carry the fact the status
    names (`_says_what_the_status_says`). A line that fails any of these is skipped and its records read
    from disk (the speed round's review, 2026-10-15: a planted line whose record said `direct` for a merged
    run stood in for the record until it changed).
    """
    if not isinstance(parsed, dict) or set(parsed) != _LINE_KEYS:
        return None
    if not all(isinstance(parsed[key], str) and judge.RUN_ID.fullmatch(parsed[key]) for key in ("task", "tip")):
        return None
    if parsed["status"] not in STATUSES:
        return None
    if not all(value is None or isinstance(value, str) for value in (parsed["closed"], parsed["routemark"])):
        return None
    attempts = parsed["attempts"]
    if not isinstance(attempts, list) or not attempts:
        return None
    tip = None
    for attempt in attempts:
        if not isinstance(attempt, dict) or set(attempt) != _ATTEMPT_KEYS:
            return None
        if not (isinstance(attempt["run"], str) and judge.RUN_ID.fullmatch(attempt["run"])):
            return None
        if not all(type(attempt[key]) is int for key in ("size", "mtime_ns")):
            return None
        record = attempt["record"]
        if not isinstance(record, dict):
            return None  # a record that is not a dict says nothing, as `progress._records_that_read` skips it
        if record.get("run") != attempt["run"] or not (record.get("project") is None or isinstance(record["project"], str)):
            return None
        if not _within_the_cut(record):
            return None
        if attempt["run"] == parsed["tip"]:
            tip = record
    if tip is None or not _says_what_the_status_says(parsed["status"], tip):
        return None
    return parsed


def _the_file_held_in(home_fd: int) -> int | None:
    """The index opened for reading, or None: never through a link, a regular file, no larger than the cap."""
    try:
        descriptor = os.open(FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=home_fd)
    except OSError:
        return None
    try:
        found = os.fstat(descriptor)
        if not stat.S_ISREG(found.st_mode) or found.st_size > _FILE_CAP:
            raise OSError("not an index")
        return descriptor
    except OSError:
        os.close(descriptor)
        return None


def _read_index(home: Path) -> _Index:
    """Everything the index holds that is the shape of a line (`_a_line`); an index that is not there,
    cannot be read, or is over its cap holds nothing. Never raises."""
    found = _Index({}, {}, 0)
    try:
        home_fd = os.open(home, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return found
    try:
        descriptor = _the_file_held_in(home_fd)
        if descriptor is None:
            return found
        try:
            fcntl.flock(descriptor, fcntl.LOCK_SH)
        except OSError:
            os.close(descriptor)  # the lock refused (a filesystem without advisory locks): nothing read, nothing leaked
            return found
        try:
            with os.fdopen(descriptor, "rb") as handle:
                raw = handle.read(_FILE_CAP + 1)
        except OSError:
            return found
    finally:
        os.close(home_fd)
    if len(raw) > _FILE_CAP:
        return found
    for line in raw.split(b"\n"):
        if not line.strip():
            continue
        found = found._replace(lines=found.lines + 1)
        if len(line) > _LINE_CAP:
            continue
        try:
            parsed = _a_line(json.loads(line))
        except (ValueError, TypeError):
            continue
        if parsed is None:
            continue
        found.by_task[parsed["task"]] = line.decode("utf-8")
        for attempt in parsed["attempts"]:
            found.attempts[attempt["run"]] = (attempt["size"], attempt["mtime_ns"], attempt["record"])
    return found


def _as_it_stands(entry: Path) -> tuple[int, int] | None:
    """A record file's size and modification time, neither the directory nor the file followed as a link;
    None where either is one, or the file is not a regular file: `judge._read` then says what it says."""
    try:
        if stat.S_ISLNK(os.lstat(entry).st_mode):
            return None
        found = os.lstat(entry / "run.json")
    except OSError:
        return None
    return (found.st_size, found.st_mtime_ns) if stat.S_ISREG(found.st_mode) else None


# --- the file, written ---------------------------------------------------------------------------------


def _opened_for_appending(home_fd: int) -> int | None:
    """The index opened for appending and locked, or None where the home cannot be written.

    Opened without following a link and without waiting (`O_NONBLOCK`: a FIFO in the index's place is
    refused where it would hold the open until something read it, as `sandbox._A_DIRECTORY_ITSELF` opens),
    made owner-only when it is not there, checked on the descriptor to be a regular file before anything
    else, and locked; then checked to be the file the name still holds, because a compaction renames a new
    file over the old one, and a lock on the old inode guards nothing. Three tries, then None: a line not
    written costs the next read a parse.
    """
    for _ in range(3):
        try:
            descriptor = os.open(FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 0o600, dir_fd=home_fd)
        except OSError:
            return None
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                os.close(descriptor)
                return None  # not a file: nothing of Routemark's is written there
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            here, there = os.fstat(descriptor), os.stat(FILE, dir_fd=home_fd, follow_symlinks=False)
            if (here.st_dev, here.st_ino) == (there.st_dev, there.st_ino):
                return descriptor
        except OSError:
            os.close(descriptor)
            return None
        os.close(descriptor)
    return None


def _write_lines(home: Path, lines: list[str], compact: dict | None = None) -> None:
    """Append `lines`, each whole in one `write`, under the file's lock; with `compact` (the latest line of
    each task, by task id, `lines` already among them) the file is rewritten as those lines instead, to a
    temporary file in the home renamed over the index under the same lock. Never raises."""
    try:
        home_fd = os.open(home, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return
    try:
        descriptor = _opened_for_appending(home_fd)
        if descriptor is None:
            return
        try:
            if compact is None:
                for line in lines:
                    os.write(descriptor, (line + "\n").encode("utf-8"))
                return
            writing = f".{FILE}.{secrets.token_hex(8)}.tmp"
            fresh = os.open(writing, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=home_fd)
            try:
                with os.fdopen(fresh, "wb") as handle:
                    for line in compact.values():
                        handle.write((line + "\n").encode("utf-8"))
                    handle.flush()
                    os.fsync(handle.fileno())
                os.rename(writing, FILE, src_dir_fd=home_fd, dst_dir_fd=home_fd)
            except OSError:
                with contextlib.suppress(OSError):
                    os.unlink(writing, dir_fd=home_fd)
        finally:
            os.close(descriptor)
    except OSError:
        return
    finally:
        os.close(home_fd)


def _version() -> str | None:
    from . import skills  # asked for here: nothing else in this module reads it

    return skills.installed_version()


def _status_of(account: dict) -> tuple[str, str | None] | None:
    """(the status, when it closed) of a tip or direct run that has closed, else None: merged, abandoned,
    or the Controller's own work ended, read as `report._chains` and `measure.claude_usage` read them."""
    if "direct" in account:
        ended = account.get("ended")
        return ("ended", ended if isinstance(ended, str) else None) if ended else None
    for status in ("merge", "abandoned"):
        if status in account:
            at = account[status].get("at") if isinstance(account[status], dict) else None
            return ("merged" if status == "merge" else status, at if isinstance(at, str) else None)
    return None


def _line_of(task: str, tip: str, status: tuple[str, str | None], attempts: list[dict]) -> str | None:
    """The line, or None where the reader would not take it (`_a_line`: a record with no `run` of its own,
    one made by hand): such a task has no line and its records are read each time, as before the index."""
    line = json.dumps({"task": task, "tip": tip, "status": status[0], "closed": status[1], "routemark": _version(),
                       "attempts": attempts}, separators=(",", ":"))
    return line if _a_line(json.loads(line)) is not None else None


# --- the one reader ------------------------------------------------------------------------------------


def records() -> tuple[dict[str, dict], list[str]]:
    """Every run record Routemark has, by id, in id order: a closed attempt's from the index where its record
    on disk stands as its line says, else read from disk through `judge._read`; and the ids of the records
    that could not be read as a record (none, a link in a record's place, one that will not parse, or one
    that parses as something that is not a record), listed, never dropped (OBS-5; `summary` counts them).

    A closed task whose records were read from disk gets a fresh line; an index holding more than twice as
    many lines as closed tasks is compacted. Raises only what `report._all_records` raises for the home.
    """
    home = state.existing_home()
    found: dict[str, dict] = {}
    unreadable: list[str] = []
    if home is None:
        return found, unreadable
    where = judge.not_a_link(home / "runs")
    if not where.is_dir():
        return found, unreadable
    index = _read_index(home)
    from_disk: dict[str, tuple[int, int] | None] = {}
    for entry in sorted(where.iterdir()):
        name = entry.name
        if not judge.RUN_ID.fullmatch(name):
            continue  # not a run id, so not Routemark's; never counted either way
        kept = index.attempts.get(name)
        if kept is not None and _as_it_stands(entry) == kept[:2]:
            found[name] = kept[2]
            continue
        before = _as_it_stands(entry)
        try:
            _, account = judge._read(name)
        except Problem:
            unreadable.append(name)
            continue
        if not isinstance(account, dict):
            unreadable.append(name)  # it parsed, as a list or a string or a number: not a record
            continue
        found[name] = account
        from_disk[name] = before if before == _as_it_stands(entry) else None  # as it stood when read
    _keep(home, found, from_disk, index)
    return found, unreadable


def _keep(home: Path, found: dict, from_disk: dict, index: _Index) -> None:
    """A fresh line for every closed task any of whose records was read from disk, and the compaction when
    the file has outgrown its tasks. Never raises: the index is a convenience."""
    try:
        from . import report  # report reads this module's answer: asked for where the cycle cannot close

        fresh: dict[str, str] = {}
        delegation = {run_id: account for run_id, account in found.items() if "direct" not in account}
        for chain in report._chains(delegation):
            status = _status_of(chain["account"])
            if status is None:
                continue
            ids = [run_id for run_id in chain["chain"] if run_id in found]
            if chain["tip"] not in ids:
                ids.append(chain["tip"])  # a recorded chain that leaves its tip out: the tip is still the task's
            if not any(run_id in from_disk for run_id in ids):
                continue
            attempts = [_an_attempt(run_id, found[run_id], from_disk, index) for run_id in ids]
            attempts = [one for one in attempts if one is not None]
            line = _line_of(ids[0], chain["tip"], status, attempts) if attempts else None
            if line is not None:
                fresh[ids[0]] = line
        for run_id, account in found.items():
            if "direct" in account and run_id in from_disk:
                status = _status_of(account)
                one = _an_attempt(run_id, account, from_disk, index) if status is not None else None
                line = _line_of(run_id, run_id, status, [one]) if one is not None else None
                if line is not None:
                    fresh[run_id] = line
        tasks = len(set(index.by_task) | set(fresh))
        if index.lines > 2 * tasks and tasks:
            _write_lines(home, list(fresh.values()), compact={**index.by_task, **fresh})
        elif fresh:
            _write_lines(home, list(fresh.values()))
    except Exception:  # noqa: BLE001 -- the records have been read; the index is never a reason to stop
        return


def _an_attempt(run_id: str, account: dict, from_disk: dict, index: _Index) -> dict | None:
    """One attempt's entry of a line: from the index where its record came from there, else from the read
    just made, with the file as it stood; None where the file changed while it was read."""
    if run_id in from_disk:
        stands = from_disk[run_id]
        if stands is None:
            return None
        return {"run": run_id, "size": stands[0], "mtime_ns": stands[1], "record": cut_down(account)}
    kept = index.attempts[run_id]
    return {"run": run_id, "size": kept[0], "mtime_ns": kept[1], "record": kept[2]}


# --- at the close ----------------------------------------------------------------------------------------


def note(run_id: str) -> None:
    """A fresh line for the task `run_id` is the tip of, where that task has closed; nothing otherwise.

    Called after a close has been written (`measure.record_on`: a merge, an abandonment, a direct end) and
    after a claim has written `person` on a closed task's first record (`organisations._claim_one`). The
    chain is the one the tip's cost names (`report._recorded_chain`), else walked back by `after`; every
    attempt is read from disk through the one door, as it stands. Never raises, and never says anything.
    """
    try:
        from . import report

        home = state.existing_home()
        if home is None:
            return
        where = judge.not_a_link(home / "runs")
        tip = _as_read(run_id, where)
        if tip is None:
            return
        status = _status_of(tip[0])
        if status is None:
            return
        if "direct" in tip[0]:
            ids = [run_id]
        else:
            ids = report._recorded_chain(tip[0]) or _walked_back(run_id, tip[0], where)
        attempts = []
        for one in ids:
            read = tip if one == run_id else _as_read(one, where)
            if read is None or read[1] is None:
                continue
            attempts.append({"run": one, "size": read[1][0], "mtime_ns": read[1][1], "record": cut_down(read[0])})
        line = _line_of(ids[0] if ids else run_id, run_id, status, attempts) if attempts else None
        if line is not None:
            _write_lines(home, [line])
    except Exception:  # noqa: BLE001 -- a close has happened and stands; the index is a convenience
        return


def _as_read(run_id: str, where: Path) -> tuple[dict, tuple[int, int] | None] | None:
    """A record read from disk through the one door with the file as it stood, or None where it cannot be
    read as a record."""
    entry = where / run_id
    before = _as_it_stands(entry)
    try:
        _, account = judge._read(run_id)
    except Problem:
        return None
    if not isinstance(account, dict):
        return None
    return account, (before if before == _as_it_stands(entry) else None)


def _walked_back(run_id: str, account: dict, where: Path) -> list[str]:
    """The chain's ids oldest first, walked back by `after` from the tip, reading from disk; a loop or a
    missing record ends the walk, as `report._chains` ends its own."""
    ids, seen, current = [run_id], {run_id}, account
    while True:
        after = current.get("after")
        if not isinstance(after, str) or after in seen or not judge.RUN_ID.fullmatch(after):
            break
        read = _as_read(after, where)
        if read is None:
            break
        seen.add(after)
        ids.append(after)
        current = read[0]
    ids.reverse()
    return ids
