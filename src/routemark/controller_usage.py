"""The Controller's own usage, read from its session records, in tokens (MEAS-2).

Claude Code writes one JSON object per transcript line to
`~/.claude/projects/<slug>/<session-uuid>.jsonl`. Codex writes one per rollout
line to `~/.codex/sessions/<yyyy>/<mm>/<dd>/rollout-*.jsonl`. Both are the
harness's own logs, outside anything Routemark writes: these functions only
read them, on the Controller's behalf. Nothing here decides, records or
imposes anything (POL-4); the worst a bad file can do is make `complete` false.

**Double counting.** A real Claude Code transcript repeats one assistant
message's whole-message usage block once per content block that message
has (a tool call, then its text, ...), every repeat under the same
`message.id` and carrying identical numbers. Counting every line would
overstate a message's usage by however many blocks it happened to have, so
only the last copy seen for a given `message.id` is kept (a real repeat is
byte-identical, so last-wins is the same as first-wins). Codex's
`token_usage_record` is a different shape with the same hazard from the other
direction: `payload.thread_token_usage` is that thread's *cumulative running
total*, not a per-event delta, so a window's own usage is the difference
between the last cumulative reading at or before `end` and the last one
strictly before `start` (0 when there was none) -- never a sum of records,
and distinct threads are still summed (a sub-agent thread alongside the root
one is a real second thread, not a duplicate).

**Fresh input.** Claude Code's input and cache-read counters are disjoint.
Codex's `input_tokens` INCLUDES its `cached_input_tokens` (its own
`total_tokens` is input plus output exactly), so the Codex reader hands back
`input` as input less cached input, and the cached part once, as
`cache_read`: both readers' `input` is fresh input (the founder, 2026-10-01).

Passing neither `start` nor `end` counts the whole file. An entry this module
cannot place honestly -- no usage, no timestamp when a window was asked for,
a line that will not parse, a malformed counter, a counter that went
backwards -- is never guessed at: it is excluded or narrowed as far as it
safely can be, named in `notes`, and `complete` reads `False`.

**Which session is a task's** (MEAS-7 as reworded on the founder's yes of
2026-10-08, and his sentence of 2026-10-10). Where the Controller told the
command that delegated the task which session it is, that one, and neither
rule below is needed (`session_told`: each Controller sets one variable in the
environment of every command it starts, and it is believed only for the
Controller the command names). Else by the directory the Controller was started in first
(`find_sessions_and_where`); where nothing is recorded against the project or
a folder containing it, by time: the session whose file was being written
across the moment the task's window opened (`being_written_at`), and the
figure says "matched by time, not by directory". Two being written then are
never told apart. A Codex rollout names the session it was spawned from on its
`session_meta` line (`codex_session_meta`), and a worker spawned after the
window opened is read into its parent's figure (`codex_with_workers`), said.
Nothing of a rollout is read but those lines' types and keys. What the
report-time finder's and the worker lookup's rescans of the session folders
cost, on a machine with many sessions, is unmeasured.

**The version a session was written by** (CON-1 as the founder reworded it,
2026-10-07: "from the Controller's session it already reads, the version each
task was done as"). Checked on real files by the coordinator: every assistant
line of a Claude Code session carries a top-level `version` (one session held
three over its life, as the desktop app updated itself), and a Codex rollout
names one for the whole session, `payload.cli_version` on its `session_meta`
line. It is a fact to show and is never compared (DISC-4). It is text out of
somebody else's file that `routemark report --json` then publishes, so it is
taken only when it is a short version and nothing else (`a_version`).
"""

from __future__ import annotations

import functools
import json
import os
import re
import stat
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import credentials

#: How many days of Codex rollout files find_session() will look through
#: before giving up. Bounded so a machine with years of history cannot make a
#: single lookup scan everything it has ever run.
_MAX_CODEX_FILES_SCANNED = 2000

# The shape a Controller's own version has in its session file: digits and dots, at most four
# numbers, then at most a short pre-release tail (2.1.289, 0.160.0, 0.161.0-alpha.2, 1.0.0rc1).
# Nothing else: no spaces, no epoch, no local label, no capitals. What matches is PUBLISHED, so the
# shape is as narrow as the versions these two Controllers give themselves, the way
# `skills._A_VERSION` is as narrow as this package's own.
_A_VERSION = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6}){0,3}(?:-?[a-z]{1,10}(?:\.?[0-9]{1,6})?)?")


def a_version(said: Any) -> str | None:
    """The version a Controller's session names, when it is one; None for anything else.

    Text out of a file the user's Controller wrote, on its way into what
    `routemark report --json` prints and the console shows. Only a short
    version shape is taken (`_A_VERSION`), whole, and then only when the
    credential remover leaves it exactly as it is: belt and braces, as for the
    version file Routemark reads back (`skills._recorded_version`). Anything
    else is not a version and is not listed anywhere.
    """
    if not isinstance(said, str) or not _A_VERSION.fullmatch(said):
        return None
    return said if credentials.redact(said) == said else None


def _int(container: dict, key: str) -> tuple[int, bool]:
    """The counter at `key`, and whether it was malformed.

    Absent (the key is simply not there) reads as 0 and is not malformed --
    plenty of real entries omit a counter that was zero. Present but not a
    plain int (a string, a float, `null`, a bool, ...) is malformed: still
    read as 0, but the caller must say so and refuse to call the report
    complete.
    """
    if key not in container:
        return 0, False
    value = container[key]
    if isinstance(value, int) and not isinstance(value, bool):
        return value, False
    return 0, True


def _new_report() -> dict[str, Any]:
    return {
        "input": 0,
        "output": 0,
        "cache_read": 0,
        "cache_write": 0,
        "complete": True,
        "notes": [],
    }


def _no_usage_note(start: datetime | None, end: datetime | None) -> str:
    if start is not None or end is not None:
        return "No usage entries were found in the window given."
    return "No usage entries were found."


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _flag(report: dict[str, Any], count: int, message: str) -> None:
    """Append `message` and mark `report` incomplete, if `count` is non-zero."""
    if count:
        report["complete"] = False
        report["notes"].append(message)


# The two sentences `codex` says of a thread's counters, shared with the turn reading (`measure._by_task`
# says them of the turns charged to a task), so a reset or a malformed counter is said the same way whichever
# reading met it (row 3 of track C's fix pass, 2026-10-21). Each follows a count and its noun.
A_RESET_SAID = " had a counter reset inside the window; counted from the in-window value instead of guessing."
MALFORMED_SAID = " were malformed and treated as 0."


def _read_counters(container: dict, keys: tuple[tuple[str, str], ...]) -> tuple[dict[str, int], int]:
    """The four counters named in `keys` (report field -> source key), and how many were malformed."""
    counters: dict[str, int] = {}
    malformed = 0
    for field, key in keys:
        value, bad = _int(container, key)
        counters[field] = value
        malformed += bad
    return counters, malformed


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _in_window(ts: datetime | None, start: datetime | None, end: datetime | None) -> bool | None:
    """Whether `ts` falls in `[start, end]`. `None` when that cannot be decided honestly."""
    if start is None and end is None:
        return True
    if ts is None:
        return None
    try:
        if start is not None and ts < start:
            return False
        if end is not None and ts > end:
            return False
    except TypeError:
        # A naive/aware mismatch cannot be compared. Never guess which side it falls on.
        return None
    return True


# --- what is read out of a session file, kept while the file stands as it was (ROU-168) ----------------
#
# Measured on a scratch home the size of the founder's MacBook (102 tasks, 203 attempts; the method and the
# figures: `docs/reviews/b33-2026-10-13/B-MEASUREMENTS.md`): nearly all of a summary's eight seconds was
# reading the Controllers' session files, a Codex rollout several times over, on every build, and the
# console builds one for each connected organisation every few seconds. So what a reader takes out of a file
# is kept, in memory and for the life of the process alone, beside the file as it stood when it was read:
# its device, inode, size, and modification and change times. A file that stands otherwise when it is next
# asked for is read again, and what was kept for it is dropped. A file changed in the last `_SETTLED`
# seconds is never kept: it may still be being written (the Controller's own live session always is), and a
# file system whose clock counts whole seconds could not tell two writes in one second apart. What is kept is
# what the reader took out of the file and nothing else, it is never written anywhere, and nothing reads it
# as a record: every figure is still worked out, every time, by the one place that works it out, over it.

_SETTLED = 2.0
_KEPT: dict[tuple[str, str], tuple[tuple, Any]] = {}


def _as_it_stands(path, follow: bool) -> tuple | None:
    """The file at `path` as it stands, for telling whether it has changed; None when it is not a regular
    file (or, with `follow` False, when it is a link), which is never kept."""
    try:
        seen = os.stat(path) if follow else os.lstat(path)
    except (OSError, ValueError):
        return None
    if not stat.S_ISREG(seen.st_mode):
        return None
    return (seen.st_dev, seen.st_ino, seen.st_size, seen.st_mtime_ns, seen.st_ctime_ns)


def kept_or_read(what: str, path, read: Callable[[], Any], *, follow: bool = True) -> Any:
    """What `read` takes out of the file at `path`: kept from an earlier call while the file stands as it
    did then, else read now. `what` names the reading, so two readers of one file keep two things.

    The answer is SHARED with every later call that gets it from here, and nobody may change it. It is kept
    only when the file stood the same before and after it was read and was last changed at least
    `_SETTLED` seconds ago; an answer that is text (why the file could not be read) is never kept.
    """
    before = _as_it_stands(path, follow)
    if before is None:
        return read()
    key = (what, str(path))
    held = _KEPT.get(key)
    if held is not None and held[0] == before:
        return held[1]
    value = read()
    if (not isinstance(value, str) and _as_it_stands(path, follow) == before
            and time.time() - before[4] / 1e9 >= _SETTLED):
        _KEPT[key] = (before, value)
    else:
        _KEPT.pop(key, None)
    return value


def _read_lines(session_file: Path) -> list[str] | str:
    """The file's lines, or a plain sentence saying why it could not be read."""
    path = Path(session_file)
    if not path.is_file():
        return f"{path} does not exist."
    try:
        return path.read_text(errors="replace").splitlines()
    except OSError as error:
        return f"{path} could not be read: {error}."


def _claude_code_lines(session_file: Path) -> dict | str:
    """What `claude_code` reads out of a transcript, whatever the window: whether it is one, the lines that
    would not parse, the assistant lines with no usage, and each assistant line's time, four counters (with
    how many were malformed) and message id, in the file's order. Text when the file cannot be read."""
    lines = _read_lines(session_file)
    if isinstance(lines, str):
        return lines
    recognised = False
    bad_json = 0
    without_usage = 0
    entries: list[tuple] = []
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            bad_json += 1
            continue
        if not isinstance(obj, dict):
            continue
        if "sessionId" in obj:
            recognised = True
        if obj.get("type") != "assistant":
            continue
        message = obj.get("message")
        usage = message.get("usage") if isinstance(message, dict) else None
        if not isinstance(usage, dict):
            without_usage += 1
            continue
        counters, malformed = _read_counters(usage, (
            ("input", "input_tokens"),
            ("output", "output_tokens"),
            ("cache_read", "cache_read_input_tokens"),
            ("cache_write", "cache_creation_input_tokens"),
        ))
        message_id = message.get("id")
        entries.append((_parse_timestamp(obj.get("timestamp")), counters, malformed,
                        message_id if isinstance(message_id, str) and message_id else None))
    return {"recognised": recognised, "bad_json": bad_json, "without_usage": without_usage, "entries": entries}


def claude_code(session_file: Path, start: datetime | None = None, end: datetime | None = None) -> dict[str, Any]:
    """Token totals from one Claude Code transcript file, between `start` and `end`.

    Recognised by structure: at least one line carrying a `sessionId` key,
    never the file's name or location. Only `type: "assistant"` lines carry
    usage, under `message.usage`; every other line (user turns, tool
    attachments, ...) is read only far enough to see it is not one of those.
    """
    report = _new_report()
    read = kept_or_read("claude-code", session_file, lambda: _claude_code_lines(session_file))
    if isinstance(read, str):
        report["complete"] = False
        report["notes"].append(read)
        return report

    recognised, bad_json, without_usage = read["recognised"], read["bad_json"], read["without_usage"]
    no_timestamp_included = 0
    no_timestamp_excluded = 0
    malformed_counters = 0
    by_message_id: dict[str, dict[str, int]] = {}
    unkeyed: list[dict[str, int]] = []

    for timestamp, counters, malformed, message_id in read["entries"]:
        included = _in_window(timestamp, start, end)
        if included is None:
            no_timestamp_excluded += 1
            continue
        if timestamp is None:
            no_timestamp_included += 1
        if not included:
            continue
        malformed_counters += malformed
        if message_id is not None:
            by_message_id[message_id] = counters  # last-wins: real repeats are identical
        else:
            unkeyed.append(counters)

    if not recognised:
        report["complete"] = False
        report["notes"].append(f"{session_file} does not look like a Claude Code session record.")
        return report

    counted = (*by_message_id.values(), *unkeyed)
    for counters in counted:
        report["input"] += counters["input"]
        report["output"] += counters["output"]
        report["cache_read"] += counters["cache_read"]
        report["cache_write"] += counters["cache_write"]

    if not counted:
        _flag(report, 1, _no_usage_note(start, end))
    _flag(report, malformed_counters, _plural(malformed_counters, "counter", "counters") + " were malformed and treated as 0.")
    _flag(report, bad_json, _plural(bad_json, "line", "lines") + " did not parse as JSON and were skipped.")
    _flag(
        report, without_usage,
        _plural(without_usage, "assistant entry", "assistant entries") + " had no usage and were excluded.",
    )
    _flag(
        report, no_timestamp_excluded,
        _plural(no_timestamp_excluded, "entry", "entries")
        + " had no timestamp and could not be checked against the window given; excluded.",
    )
    _flag(report, no_timestamp_included, _plural(no_timestamp_included, "entry", "entries") + " had no timestamp.")
    return report


def _codex_lines(session_file: Path) -> dict | str:
    """What `codex` reads out of a rollout, whatever the window: whether it is one, the lines that would not
    parse, the usage records with no usage, and each usage record's time, four cumulative counters (with how
    many were malformed) and thread, in the file's order. Text when the file cannot be read."""
    lines = _read_lines(session_file)
    if isinstance(lines, str):
        return lines
    recognised = False
    bad_json = 0
    without_usage = 0
    entries: list[tuple] = []
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            bad_json += 1
            continue
        if not isinstance(obj, dict):
            continue
        payload = obj.get("payload")
        if not isinstance(payload, dict):
            continue
        if "ordinal" in obj:
            recognised = True
        if obj.get("type") != "token_usage_record":
            continue
        totals = payload.get("thread_token_usage")
        if not isinstance(totals, dict):
            without_usage += 1
            continue
        counters, malformed = _read_counters(totals, (
            ("input", "input_tokens"),
            ("output", "output_tokens"),
            ("cache_read", "cached_input_tokens"),
            ("cache_write", "cache_write_input_tokens"),
        ))
        thread_id = payload.get("thread_id")
        entries.append((_parse_timestamp(obj.get("timestamp")), counters, malformed,
                        thread_id if isinstance(thread_id, str) and thread_id else "_default"))
    return {"recognised": recognised, "bad_json": bad_json, "without_usage": without_usage, "entries": entries}


def _codex_kept(session_file: Path) -> dict | str:
    """`_codex_lines`, kept while the rollout stands as it was: `codex` and `is_codex_session` both ask it."""
    return kept_or_read("codex", session_file, lambda: _codex_lines(session_file))


def codex(session_file: Path, start: datetime | None = None, end: datetime | None = None) -> dict[str, Any]:
    """Token totals from one Codex rollout file, between `start` and `end`.

    Recognised by structure: at least one line carrying an `ordinal` key
    beside a `payload` object. `token_usage_record` carries
    `payload.thread_token_usage`, a cumulative running total per `thread_id`
    -- see the module docstring for why a window's own usage is the
    difference between two cumulative readings, never a sum of records.

    `input` is FRESH input, as Claude Code's is: Codex's `input_tokens`
    includes its `cached_input_tokens`, so the cached part is taken out of it
    and reported once, as `cache_read`.
    """
    report = _new_report()
    read = _codex_kept(session_file)
    if isinstance(read, str):
        report["complete"] = False
        report["notes"].append(read)
        return report

    recognised, bad_json, without_usage = read["recognised"], read["bad_json"], read["without_usage"]
    no_timestamp_included = 0
    no_timestamp_excluded = 0
    malformed_counters = 0
    window_given = start is not None or end is not None
    before_start: dict[str, dict[str, int]] = {}
    latest: dict = {}
    went_down: set = set()
    at_or_before_end: dict[str, dict[str, int]] = {}

    for timestamp, counters, malformed, key in read["entries"]:
        if window_given and timestamp is None:
            no_timestamp_excluded += 1
            continue
        if timestamp is None:
            no_timestamp_included += 1
        try:
            is_before_start = start is not None and timestamp is not None and timestamp < start
            is_at_or_before_end = end is None or timestamp is None or timestamp <= end
        except TypeError:
            # A naive/aware mismatch cannot be compared. Never guess which side it falls on.
            no_timestamp_excluded += 1
            continue

        malformed_counters += malformed
        earlier = latest.get(key)
        if earlier is not None and any(counters[field] < earlier[field] for field in counters):
            went_down.add(key)  # a cumulative total never falls: the thread's counter was reset
        latest[key] = counters
        if is_before_start:
            before_start[key] = counters  # last-wins: the cumulative total as of just before the window
        if is_at_or_before_end:
            at_or_before_end[key] = counters  # last-wins: the cumulative total as of the window's last record

    if not recognised:
        report["complete"] = False
        report["notes"].append(f"{session_file} does not look like a Codex session record.")
        return report

    zero_counters = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    reset_threads = 0
    cached_above_input = 0
    for thread_id, end_counters in at_or_before_end.items():
        start_counters = before_start.get(thread_id, zero_counters)
        reset = False
        deltas = {}
        for field in zero_counters:
            delta = end_counters[field] - start_counters[field]
            if delta < 0:
                delta = end_counters[field]  # a reset: count from the in-window value, never a negative guess
                reset = True
            deltas[field] = delta
        # Codex's `input_tokens` INCLUDES `cached_input_tokens` (its `total_tokens` is input plus
        # output exactly), where Claude Code's are disjoint. The fresh input is the difference, so
        # the cached part is reported once, as `cache_read`, and never also billed inside `input`
        # (the founder, 2026-10-01, answer A). More cached than input is malformed: never a
        # negative input; the input is counted as read and it is said.
        if deltas["cache_read"] > deltas["input"]:
            cached_above_input += 1
        else:
            deltas["input"] -= deltas["cache_read"]
        for field, delta in deltas.items():
            report[field] += delta
        if reset or thread_id in went_down:
            reset_threads += 1

    if not at_or_before_end:
        _flag(report, 1, _no_usage_note(start, end))
    _flag(report, reset_threads, _plural(reset_threads, "thread", "threads") + A_RESET_SAID)
    _flag(
        report, cached_above_input,
        _plural(cached_above_input, "thread", "threads")
        + " reported more cached input than input; its input was counted as read, not less its cached input.",
    )
    _flag(report, malformed_counters, _plural(malformed_counters, "counter", "counters") + MALFORMED_SAID)
    _flag(report, bad_json, _plural(bad_json, "line", "lines") + " did not parse as JSON and were skipped.")
    _flag(
        report, without_usage,
        _plural(without_usage, "usage entry", "usage entries") + " had no usage and were excluded.",
    )
    _flag(
        report, no_timestamp_excluded,
        _plural(no_timestamp_excluded, "entry", "entries")
        + " had no timestamp and could not be checked against the window given; excluded.",
    )
    _flag(report, no_timestamp_included, _plural(no_timestamp_included, "entry", "entries") + " had no timestamp.")
    return report


def is_codex_session(session_file: Path) -> bool:
    """Whether a file is a Codex rollout, by the structure `codex` recognises it by. Never raises.

    `measure.by_task` asks, and then reads the rollout turn by turn
    (`codex_turns`); where its turns cannot be told apart, the tasks are read
    over their whole windows instead.
    """
    read = _codex_kept(session_file)
    return not isinstance(read, str) and read["recognised"]


# --- A Codex session read turn by turn (ROU-191, the loop round, 2026-10-21) ------------------------
#
# Measured on this Mac's 78 real rollouts before this was written, by line TYPE and KEYS only
# (`docs/reviews/loop-2026-10-21/REPORT-C.md`): every `token_usage_record` carries a `turn_id`; its
# `turn_token_usage` is a running total WITHIN the turn (its last value per turn sums to the thread's
# total in all 78, across every one of the 28 compactions; the sum over records does not); and the
# differences between consecutive `thread_token_usage` records on a thread sum to the same total in all
# 78, no thread's total ever falling. So one turn here is ONE MODEL ANSWER, which is what a turn is in
# `measure._assistant_turns` too: one usage record, charged the difference between it and the record
# before it on its thread, the mechanism `codex` reads a window by. `turn_token_usage` is not read.
# A turn's tool calls are the `custom_tool_call` and `function_call` items written since the record
# before it; their answers are the `*_output` items, found by `call_id`; the model is the `turn_context`
# line's for that `turn_id`; the version is the rollout's one (`codex_version`). Nothing else of a line
# is read: a `reasoning` item carries `encrypted_content`, never decoded, never counted.

# Codex's custom tool names, mapped to the names `measure._what_a_turn_was_doing` places by, and the
# key the text it reads goes under: by the tool's NAME in the rollout, never by its content. Read off this
# Mac's 78 rollouts (2026-10-21): `exec` is the only custom tool met there, and it is a code cell, not the
# shell (every one of its 4,091 calls carries JavaScript, measured by shape). The founder's B of 2026-10-24
# (ROU-194; `docs/reviews/cell-reading-2026-10-24/WORDS.md`): what a cell hands its shell is read, the
# `cmd` string of each `tools.exec_command({...})` call in it (`_command_strings`), since ROU-223 the command
# it gives a function the session stored (`_through_stored_functions`), and nothing else in the cell: each is
# handed on as a shell command, so `measure` places it, names a run by it and finds the turn that made a run by
# it as it does a shell turn's, with no rule of its own. A cell that hands its shell no
# command string, and a name not here, is handed back as the rollout names it, with its text under
# `input`, and places nothing: `_runs_named` and `_wrote` read it no more than `_what_a_turn_was_doing`
# does. A `function_call` keeps its namespace in front of its name (`mcp__a_server` and `js` make
# `mcp__a_server__js`, the MCP shape `measure._AN_MCP_TOOL` reads) and its arguments object as given.
# The one place a name is mapped.
CODEX_TOOLS: dict[str, tuple[str, str]] = {"exec": ("Bash", "command")}
# A model's name as a Codex rollout names it, taken only in this shape: a fact to show, never compared.
_A_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")
_A_ROLLOUT_NOT_READ = "The rollout could not be read as a plain file."


def _plain_lines(path: Path) -> list[str] | None:
    """A file's lines, opened without following a link and only as a regular file; None otherwise.

    The path comes off a record, and a record is data: the way `codex_version`
    opens the same file, and `measure._plain_text` a Claude Code session.
    """
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except (OSError, ValueError):
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        held = []
        while True:
            more = os.read(descriptor, 1 << 20)
            if not more:
                break
            held.append(more)
        return b"".join(held).decode(errors="replace").splitlines()
    except OSError:
        return None
    finally:
        os.close(descriptor)


# The escapes a quoted literal decodes by one letter, as JavaScript decodes them.
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}
_A_NAME = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
_A_HEX = re.compile(r"[0-9A-Fa-f]+")


def _a_literal(cell: str, at: int) -> tuple[str | None, int]:
    """One quoted or template literal starting at `at`: its text with its escapes decoded, and where it ends.

    The text is None where it cannot be read as text: a template literal with a `${` in it (a string built
    from a variable), an escape that is not one, or a literal never closed. A backslash before a line break
    is kept as the backslash and the break, which `measure._commands` reads as the space it stands for. In
    a template with a `${`, the expression is skipped to its closing brace (`_skip_expression`).
    """
    quote, at, text = cell[at], at + 1, []
    readable = True
    while at < len(cell):
        char = cell[at]
        if char == quote:
            return ("".join(text) if readable else None), at + 1
        if char == "\\" and at + 1 < len(cell):
            nxt = cell[at + 1]
            if nxt in "\r\n":
                text.append("\\\n")
                at += 3 if cell.startswith("\r\n", at + 1) else 2
                continue
            if nxt in "xu":
                width = 2 if nxt == "x" else 4
                body = cell[at + 2:at + 2 + width]
                if nxt == "u" and cell.startswith("{", at + 2):
                    close = cell.find("}", at + 3)
                    body = cell[at + 3:close] if close > 0 else ""
                    width = len(body) + 2
                if not (_A_HEX.fullmatch(body) and int(body, 16) <= 0x10FFFF):
                    readable = False
                    at += 2
                    continue
                text.append(chr(int(body, 16)))
                at += 2 + width
                continue
            text.append(_ESCAPES.get(nxt, nxt))
            at += 2
            continue
        if quote == "`" and cell.startswith("${", at):
            readable = False
            at = _skip_expression(cell, at + 2)
            continue
        if quote != "`" and char in "\r\n":
            return None, at  # a quoted literal never closed on its line is not one
        text.append(char)
        at += 1
    return None, at


def _skip_expression(cell: str, at: int) -> int:
    """Past the `}` that closes a template's `${`, stepping over the literals and comments inside it."""
    depth = 1
    while at < len(cell):
        char = cell[at]
        if char in "\"'`":
            at = _a_literal(cell, at)[1]
            continue
        if cell.startswith("//", at) or cell.startswith("/*", at):
            at = _past_a_comment(cell, at)
            continue
        depth += {"{": 1, "}": -1}.get(char, 0)
        at += 1
        if depth == 0:
            break
    return at


def _past_a_comment(cell: str, at: int) -> int:
    end = cell.find("\n", at) if cell.startswith("//", at) else cell.find("*/", at + 2)
    return len(cell) if end < 0 else (end if cell.startswith("//", at) else end + 2)


# Where a `/` begins a regex literal rather than dividing: after nothing, after one of these marks, or after
# one of these words. After any other name, a literal, a `)` or a `]`, it divides.
_BEFORE_A_REGEX_MARKS = set("(,=:[!&|?{};+-*%<>~^")
_BEFORE_A_REGEX_WORDS = {"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case",
                         "do", "else"}


def _a_regex_may_start(tokens: list[tuple[str, str | None]]) -> bool:
    if not tokens:
        return True
    kind, value = tokens[-1]
    return (kind == "mark" and value in _BEFORE_A_REGEX_MARKS) or (kind == "name" and value in _BEFORE_A_REGEX_WORDS)


def _past_a_regex(cell: str, at: int) -> int | None:
    """Past the closing `/` and the flags of a regex literal starting at `at`; None when it is not closed on
    its line. A backslash escapes the next character, and a `[...]` class may hold a `/`."""
    at, in_class = at + 1, False
    while at < len(cell):
        char = cell[at]
        if char in "\r\n":
            return None
        if char == "\\":
            at += 2
            continue
        if char == "[":
            in_class = True
        elif char == "]":
            in_class = False
        elif char == "/" and not in_class:
            flags = _A_NAME.match(cell, at + 1)
            return flags.end() if flags else at + 1
        at += 1
    return None


def _cell_tokens(cell: str) -> list[tuple[str, str | None]]:
    """A cell as tokens: `("name", word)`, `("text", literal or None)`, `("regex", None)` and `("mark", one
    character)`.

    Only what finding a `cmd` value needs: names, the three kinds of literal (`_a_literal`), a regex literal
    skipped whole and kept as one token (`_past_a_regex`), so a quote inside it opens nothing, comments
    skipped, white space dropped, and every other character a mark of its own.
    """
    tokens: list[tuple[str, str | None]] = []
    at = 0
    while at < len(cell):
        char = cell[at]
        if char.isspace():
            at += 1
        elif cell.startswith("//", at) or cell.startswith("/*", at):
            at = _past_a_comment(cell, at)
        elif char == "/" and _a_regex_may_start(tokens) and (end := _past_a_regex(cell, at)) is not None:
            tokens.append(("regex", None))
            at = end
        elif char in "\"'`":
            text, at = _a_literal(cell, at)
            tokens.append(("text", text))
        elif named := _A_NAME.match(cell, at):
            tokens.append(("name", named.group()))
            at = named.end()
        else:
            tokens.append(("mark", char))
            at += 1
    return tokens


def _command_strings(tokens: list[tuple[str, str | None]]) -> tuple[list[str], int]:
    """The command strings a cell (its `_cell_tokens`) hands its shell, in order, and how many of its calls hand
    one not read.

    A command string is the `cmd` value of a `tools.exec_command({...})` call when it is one literal
    alone: double-quoted, single-quoted, or a template with no `${`, its escapes decoded. Nothing else in
    the cell is read: not `workdir`, not `write_stdin`'s `chars`, not any other string. A call with a `cmd`
    key of its own whose value is anything else (a template with a `${`, a name, a sum) hands its shell a
    command that could not be read as text, and is counted; a call with no `cmd` key of its own is not.
    """
    found: list[str] = []
    unread = 0
    at = 0
    while at < len(tokens):
        if tokens[at:at + 4] != [("name", "tools"), ("mark", "."), ("name", "exec_command"), ("mark", "(")]:
            at += 1
            continue
        at += 4
        command, keyed = None, False
        if at < len(tokens) and tokens[at] == ("mark", "{"):
            depth, at, key_here = 1, at + 1, True
            while at < len(tokens) and depth:
                kind, value = tokens[at]
                if key_here and depth == 1 and tokens[at:at + 2] == [("name", "cmd"), ("mark", ":")]:
                    after = tokens[at + 3] if at + 3 < len(tokens) else None
                    literal = tokens[at + 2] if at + 2 < len(tokens) else None
                    if (literal and literal[0] == "text" and literal[1] is not None
                            and after in (("mark", ","), ("mark", "}"))):
                        command = literal[1]
                    at += 2
                    key_here, keyed = False, True
                    continue
                if kind == "mark" and value in "{[(":
                    depth += 1
                elif kind == "mark" and value in "}])":
                    depth -= 1
                key_here = depth == 1 and (kind, value) == ("mark", ",")
                at += 1
        if command is not None:
            found.append(command)
        elif keyed:
            unread += 1
    return found, unread


# --- commands run through a function the session stored (ROU-223, the founder's "Yes, build both" of 2026-12-16)
#
# Since Codex 0.177.4 a session keeps text between its cells with `store(name, text)` and reads it back with
# `load(name)`, a small function's source among it: a later cell runs `await eval(load("hold"))("routemark wait
# ...")`, often with stored text in front (`load("env") + "..."`). Met by shape in 7 of the 8 sessions since
# 2026-12-13 on both his Macs. Nothing is run here and no JavaScript is worked out: what is followed is text
# written out in the rollout itself, joined by `+`, and where it was stored.

_STORED_TEXT_CAP = 100_000  # characters: a session that adds a stored text to itself doubles it each time


def _written_out(tokens: list[tuple[str, str | None]], at: int, stored: dict[str, str]) -> str | None:
    """The text an argument starting at `at` is, where it is literals and `load("...")` joined by `+` and
    nothing else, up to its `,` or `)`; else None.

    Stored text that is not known (kept by another session, or built from a variable) stands as a line
    break, so what is written out after it is still read as a command of its own. None when no part of the
    argument is written out.
    """
    parts, read, length = [], False, 0
    while at < len(tokens):
        kind, value = tokens[at]
        if kind == "text":
            if value is None:
                return None
            parts.append(value)
            read, at = True, at + 1
        elif (tokens[at:at + 2] == [("name", "load"), ("mark", "(")] and tokens[at + 2:at + 3]
              and tokens[at + 2][0] == "text" and tokens[at + 3:at + 4] == [("mark", ")")]):
            known = stored.get(tokens[at + 2][1])
            parts.append("\n" if known is None else known)
            read, at = read or known is not None, at + 4
        else:
            return None
        length += len(parts[-1])
        if length > _STORED_TEXT_CAP:
            return None
        if tokens[at:at + 1] == [("mark", "+")]:
            at += 1
            continue
        ends = tokens[at:at + 1] in ([("mark", ",")], [("mark", ")")])
        return "".join(parts) if read and ends else None
    return None


def _a_stored_function_at(tokens: list[tuple[str, str | None]], at: int) -> str | None:
    """The name in `eval(load("name"))` at `at`, else None."""
    shape = tokens[at:at + 7]
    if (len(shape) == 7 and shape[:4] == [("name", "eval"), ("mark", "("), ("name", "load"), ("mark", "(")]
            and shape[4][0] == "text" and shape[4][1] is not None
            and shape[5:] == [("mark", ")"), ("mark", ")")]):
        return shape[4][1]
    return None


@functools.lru_cache(maxsize=256)
def _a_source(source: str) -> tuple[tuple[str, ...], int, tuple[str, ...]]:
    """One stored function's source: the commands written out in it, how many shell calls it holds, and the
    stored functions it calls. Kept, because a session calls the same few functions over and over."""
    tokens = _cell_tokens(source)
    calls = (_a_stored_function_at(tokens, at) for at in range(len(tokens)))
    return (tuple(_command_strings(tokens)[0]), tokens.count(("name", "exec_command")),
            tuple(name for name in calls if name is not None))


def _what_it_runs(function: str, stored: dict[str, str]) -> tuple[list[str], bool]:
    """The commands written out in a stored function and in those it calls, and whether one of them may run
    the command it is given: it holds a shell call whose command is not written out, or is not known."""
    commands, may, seen, left = [], False, set(), [function]
    while left:
        name = left.pop()
        if name in seen:
            continue
        seen.add(name)
        source = stored.get(name)
        if source is None:
            may = True
            continue
        written, shells, calls = _a_source(source)
        commands += written
        may = may or shells > len(written)
        left += calls
    return commands, may


def _through_stored_functions(tokens: list[tuple[str, str | None]], stored: dict[str, str]) -> tuple[list[str], int]:
    """The command strings a cell hands its shell through functions the session stored, and how many of its
    calls hand one not read; `stored` is what the session has stored so far, and gains what this cell stores.

    At each call of a stored function: the commands written out in it, and, where it may run what it is given
    (`_what_it_runs`), its first argument if that is written out (`_written_out`). One that runs neither (it
    polls, or writes a patch) hands its shell nothing. One whose source is not known has its argument read as
    a command, the direction `CODEX_CELL` says.
    """
    found: list[str] = []
    unread = 0
    called: dict[str, str] = {}  # a name this cell gave a stored function -> the name it is stored under
    for at, (kind, value) in enumerate(tokens):
        if kind != "name":
            continue
        if value == "store" and tokens[at + 1:at + 2] == [("mark", "(")]:
            name = tokens[at + 2] if at + 2 < len(tokens) else ("mark", "")
            if name[0] == "text" and name[1] is not None and tokens[at + 3:at + 4] == [("mark", ",")]:
                text = _written_out(tokens, at + 4, stored)
                if text is None:
                    stored.pop(name[1], None)
                else:
                    stored[name[1]] = text
            continue
        function = _a_stored_function_at(tokens, at)
        if function is not None:
            opens = at + 7
            if at >= 2 and tokens[at - 1] == ("mark", "=") and tokens[at - 2][0] == "name":
                called[tokens[at - 2][1]] = function
        elif value in called and tokens[at - 1:at] != [("mark", ".")]:
            function, opens = called[value], at + 1
        else:
            continue
        if tokens[opens:opens + 1] != [("mark", "(")]:
            continue
        handed, may = _what_it_runs(function, stored)
        argument = _written_out(tokens, opens + 1, stored) if may else None
        if argument is not None:
            handed.append(argument)
        found += handed
        unread += 1 if may and not handed else 0
    return found, unread


def _codex_tool(payload: dict, stored: dict[str, str] | None = None) -> tuple[list[tuple[str, dict]], int] | None:
    """One tool call of a rollout as `measure` reads a Claude Code one: its `(name, given)` pairs, by
    `CODEX_TOOLS`, and 1 for a cell that handed its shell a command not read (`_command_strings`,
    `_through_stored_functions`) and no command string read, else 0. `stored` is what the session has stored
    so far, which this call may add to.

    A mapped cell gives one pair for each command string it hands its shell, as two shell calls in one
    turn give two, and is not counted; with none, the cell is handed back as the rollout names it.
    """
    name = payload.get("name")
    if not isinstance(name, str) or not name:
        return None
    if payload.get("type") == "custom_tool_call":
        text = payload.get("input")
        text = text if isinstance(text, str) else ""
        mapped = CODEX_TOOLS.get(name)
        commands, unread = [], 0
        if mapped:
            try:
                tokens = _cell_tokens(text)
                commands, unread = _command_strings(tokens)
                through, not_read = _through_stored_functions(tokens, {} if stored is None else stored)
                commands, unread = commands + through, unread + not_read
            except RecursionError:  # literals nested hundreds deep: this one cell is not read, and is counted
                commands, unread = [], 1
        if commands:
            return [(mapped[0], {mapped[1]: command}) for command in commands], 0
        return [(name, {"input": text})], 1 if unread else 0
    namespace = payload.get("namespace")
    full = f"{namespace}__{name}" if isinstance(namespace, str) and namespace else name
    arguments = payload.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except (ValueError, RecursionError):
            arguments = None
    return [(full, arguments if isinstance(arguments, dict) else {})], 0


def _read_codex_turns(session_file: Path) -> list[dict] | str | None:
    """`codex_turns`, read from the rollout itself: text when it could not be read (never kept), None when
    it is not a rollout or its turns cannot be told apart (kept), else the turns."""
    lines = _plain_lines(Path(session_file))
    if lines is None:
        return _A_ROLLOUT_NOT_READ
    recognised, told_apart = False, True
    turns: list[dict] = []
    pending: list[tuple[str, dict]] = []
    pending_calls: list[str | None] = []
    pending_called: list[datetime | None] = []
    pending_unread = 0  # the cells since the last record that handed their shell a command not read
    stored: dict[str, str] = {}  # what this session's cells stored and could be read, by name, so far
    answered: dict[str, datetime | None] = {}
    models: dict[str, str | None] = {}
    last: dict[str, dict[str, int]] = {}
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        if not isinstance(obj, dict):
            continue
        payload = obj.get("payload")
        if not isinstance(payload, dict):
            continue
        if "ordinal" in obj:
            recognised = True
        kind = obj.get("type")
        if kind == "turn_context":
            turn_id, model = payload.get("turn_id"), payload.get("model")
            if isinstance(turn_id, str) and turn_id:
                models[turn_id] = model if isinstance(model, str) and _A_MODEL_NAME.fullmatch(model) else None
        elif kind == "response_item":
            item = payload.get("type")
            if item in ("custom_tool_call", "function_call"):
                tools = _codex_tool(payload, stored)
                if tools is not None:
                    call_id = payload.get("call_id")
                    for tool in tools[0]:
                        pending.append(tool)
                        pending_calls.append(call_id if isinstance(call_id, str) and call_id else None)
                        pending_called.append(_parse_timestamp(obj.get("timestamp")))
                    pending_unread += 1 if tools[1] else 0
            elif item in ("custom_tool_call_output", "function_call_output"):
                call_id = payload.get("call_id")
                if isinstance(call_id, str) and call_id:
                    answered.setdefault(call_id, _parse_timestamp(obj.get("timestamp")))
        elif kind == "token_usage_record":
            totals = payload.get("thread_token_usage")
            if not isinstance(totals, dict):
                continue  # an entry with no usage, as `codex` excludes it; its calls go with the next
            turn_id = payload.get("turn_id")
            if not isinstance(turn_id, str) or not turn_id:
                told_apart = False
            # `codex`'s counter rules, mirrored (row 3 of track C's fix pass, 2026-10-21): a malformed
            # counter is counted as 0 and said; a cumulative value below 0 is malformed too, counted as 0
            # and said, so a negative value never reaches a turn; a counter that fell was reset, is counted
            # from its own value, and the turn says so. Each flag is carried on the turn to the task's notes.
            counters, malformed = _read_counters(totals, (
                ("input", "input_tokens"),
                ("output", "output_tokens"),
                ("cache_read", "cached_input_tokens"),
                ("cache_write", "cache_write_input_tokens"),
            ))
            for field, value in counters.items():
                if value < 0:
                    counters[field] = 0
                    malformed += 1
            thread = payload.get("thread_id")
            thread = thread if isinstance(thread, str) and thread else "_default"
            before = last.get(thread)
            deltas, reset = {}, False
            for field, value in counters.items():
                earlier = before[field] if before else 0
                if value >= earlier:
                    deltas[field] = value - earlier
                else:
                    deltas[field], reset = value, True
            last[thread] = counters
            # Fresh input is input less cached input, as `codex` reads a window (the founder, 2026-10-01);
            # more cached than input is malformed, and the input is then counted as read.
            read = deltas["cache_read"]
            fresh = deltas["input"] - read if read <= deltas["input"] else deltas["input"]
            turns.append({"at": _parse_timestamp(obj.get("timestamp")), "own": fresh + deltas["output"],
                          "write": deltas["cache_write"], "input": fresh, "output": deltas["output"],
                          "read": read, "tools": pending, "calls": pending_calls, "called": pending_called, "answered": None,
                          "model": models.get(turn_id) if isinstance(turn_id, str) else None,
                          "version": None, "reset": reset, "malformed": malformed, "unread": pending_unread})
            pending, pending_calls, pending_called, pending_unread = [], [], [], 0
    if not recognised or not told_apart or not turns:
        return None
    version = codex_version(session_file)
    for turn in turns:
        turn["answered"] = [answered.get(call) if call else None for call in turn["calls"]]
        turn["version"] = version
    return turns


def codex_turns(session_file: Path) -> list[dict] | None:
    """Every turn of one Codex rollout, in the file's order, which is the order they happened.

    Each turn is one model answer (the section comment above), in the shape
    `measure._assistant_turns` gives a Claude Code turn: `at` (the usage
    record's time), `own` (fresh input plus output), `write`, `input` (fresh,
    cached input taken out as `codex` takes it), `output`, `read`, `tools`
    (`(name, given)` pairs, by `CODEX_TOOLS`), `calls`, `called` (when each call was
    made, which is a moment before `at`), `answered` (when each
    call's output was written, by `call_id`, None when it never was), `model`
    and `version` (the rollout's one), and the two flags `codex`'s counter
    rules carry: `reset` (a counter fell, and the turn is counted from its own
    value) and `malformed` (how many counters were not a plain int at or above
    0, each counted as 0), and `unread`: how many of the turn's cells handed
    their shell a command that could not be read as text, and none that could
    (`_command_strings`).
    The turns add up to what `codex` reads over the
    whole file when no counter fell: across a reset `codex` counts a thread
    from its last value alone, where every turn here is counted.

    None when the file is not there, is a link (never followed: the path comes
    off a record), is not a rollout, or its turns cannot be told apart: a
    usage record with no `turn_id`, or no usage record at all. The whole-window
    reading then stands (`measure._by_task_whole_windows`). Never raises.

    Kept while the file stands as it was (`kept_or_read`, ROU-168), shared with
    every later reading of the same file: nothing changes a turn but what
    `measure` keeps on it of its own working.
    """
    turns = kept_or_read("codex turns", session_file, lambda: _read_codex_turns(session_file), follow=False)
    return None if isinstance(turns, str) else turns


def _slug(path: Path) -> str:
    """Claude Code's own directory name for a working directory: `/` and `.` become `-`.

    This is a GUESS at somebody else's escaping rule, and it is only ever the fast path:
    `_claude_code_session_cwd` below reads what a session says its own directory was, so a
    character this does not know about costs a directory scan rather than the answer. The
    founder's first real trial, 2026-09-22, ran in iCloud Drive
    (`~/Library/Mobile Documents/com~apple~CloudDocs/...`), where a space and two tildes
    are also replaced -- and 34 real session directories across both of his machines show
    no example of an underscore, a bracket or a quote either way. Guessing wider than the
    evidence is how this broke; asking the file is how it stopped mattering.
    """
    return "".join("-" if ch in "/." else ch for ch in str(path))


def _containing(working_directory: Path, home: Path) -> list[Path]:
    """The project's own directory, then the folders that contain it, nearest first.

    A Controller records its session against the directory it was STARTED in,
    and Codex is commonly started at a workspace root above the project. So
    where nothing is recorded against the project itself, a folder containing
    it may count (the founder, 2026-09-22).

    It stops at the user's home and anything holding it. A session started in
    the home directory, or above it, contains every project on the machine and
    so says nothing about which one it was for.
    """
    home = Path(home).expanduser()
    too_broad = {home, *home.parents}
    return [working_directory] + [p for p in working_directory.parents if p not in too_broad]


def _claude_code_session_cwd(path: Path, *, max_lines: int = 40) -> str | None:
    """`cwd` off the first line of a Claude Code transcript that carries one.

    The same idea as `_codex_session_cwd`, and for the same reason: what a session says
    about itself beats anything derived from its file name. Further in than Codex's ten
    lines because the key is not on a header line of its own.
    """
    try:
        with path.open("r", errors="replace") as handle:
            for _ in range(max_lines):
                line = handle.readline()
                if not line:
                    break
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if isinstance(obj, dict) and isinstance(obj.get("cwd"), str):
                    return obj["cwd"]
    except OSError:
        return None
    return None


def _sessions_in(directory: Path) -> list[Path]:
    """Every session file directly in `directory`, the most recently written first. An ORDER, never a choice."""
    try:
        candidates = [p for p in directory.iterdir() if p.is_file() and p.suffix == ".jsonl"]
        return sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []


def _claude_code_sessions(home: Path, working_directory: Path) -> list[tuple[Path, Path]]:
    """EVERY session Claude Code kept for this directory, or for the nearest one containing it, best first.

    The slug is tried first, because it is one `is_dir()` and it is right for every path
    made of ordinary characters. When it finds nothing, the directories are asked what
    they are FOR -- each session records its own `cwd` -- rather than the name being
    guessed harder. That fallback is what makes a project with a space, a tilde or
    anything else in its path measurable at all (the founder's first trial, 2026-09-22:
    the session was there, and Routemark reported it could read no Controller).

    All of them are handed back, not the newest alone: which session drove a task
    can only be told by what each one spent inside its window, and where more than
    one did, by nothing on the machine (`measure._who_drove`). The newest file in a
    directory is the session written last, which is whatever was open last -- a
    Workflow agent's parent, or another task altogether.
    """
    projects = home / ".claude" / "projects"
    wanted = _containing(working_directory, home)
    for where in wanted:
        found = _sessions_in(projects / _slug(where))
        if found:  # the nearest directory with a session wins
            return [(path, where) for path in found]

    # Nothing under the names we can spell. Ask each directory which working directory it
    # belongs to, and keep the same order of preference: nearest containing folder first.
    try:
        directories = sorted(p for p in projects.iterdir() if p.is_dir())
    except OSError:
        return []
    by_cwd: dict[str, list[Path]] = {}
    for directory in directories:
        found = _sessions_in(directory)
        said = _claude_code_session_cwd(found[0]) if found else None
        if said is not None and said not in by_cwd:
            by_cwd[said] = found
    for where in wanted:
        if by_cwd.get(str(where)):
            return [(path, where) for path in by_cwd[str(where)]]
    return []


def _find_claude_code_session(home: Path, working_directory: Path) -> tuple[Path | None, Path | None]:
    """The first of `_claude_code_sessions`: the one written most recently, and where it is recorded."""
    found = _claude_code_sessions(home, working_directory)
    return found[0] if found else (None, None)


def claude_code_kept_for(session_file: Path, working_directory: Path, home: Path | None = None) -> Path | None:
    """Which of the project's own directory and the folders containing it ONE Claude Code session is
    kept for, the nearest first; None where it is kept for none of them.

    `_claude_code_sessions` asked the other way round: that starts from the project and finds the
    sessions, this starts from one session (the one a Controller told the command, MEAS-7) and says
    which of the same folders it belongs to, by the same two signs in the same order. The folder the
    file is in bears the name Claude Code gives that directory (`_slug`); else the session says what
    its own directory was (`_claude_code_session_cwd`). And over the same folders (`_containing`): the
    project's own, then each folder that contains it, short of the user's home, which contains every
    project and so says nothing about which one a session was for.

    `measure` reads it to keep one refusal (the founder's 3 B of 2026-10-10): a session kept for a
    folder ABOVE the project is not read as this task's. Never raises: a file that cannot be read
    says nothing of its own directory, and is then kept for whatever its folder's name says, or none.
    """
    home = Path(home) if home is not None else Path.home()
    session_file = Path(session_file)
    wanted = _containing(Path(working_directory), home)
    for where in wanted:
        if session_file.parent.name == _slug(where):
            return where
    said = _claude_code_session_cwd(session_file)
    for where in wanted:
        if said is not None and said == str(where):
            return where
    return None


def _codex_session_cwd(path: Path, *, max_lines: int = 10) -> str | None:
    """`payload.cwd` off the file's `session_meta` line, read only that far in."""
    try:
        with path.open("r", errors="replace") as handle:
            for _ in range(max_lines):
                line = handle.readline()
                if not line:
                    break
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(obj, dict) or obj.get("type") != "session_meta":
                    continue
                payload = obj.get("payload")
                cwd = payload.get("cwd") if isinstance(payload, dict) else None
                return cwd if isinstance(cwd, str) else None
    except OSError:
        return None
    return None


def codex_version(session_file: Path, *, max_lines: int = 10) -> str | None:
    """The one version a Codex session names for itself: `payload.cli_version` on its `session_meta` line.

    Read only that far in, as `_codex_session_cwd` reads the same line for its
    `cwd`, and only out of a regular file opened without following a link: the
    path comes off a record, and a record is data. None when the file is not
    there, is not a plain file, has no such line that near its top, or names
    something that is not a version (`a_version`). Never raises.
    """
    try:
        descriptor = os.open(session_file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except (OSError, ValueError):
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        with os.fdopen(descriptor, "r", encoding="utf-8", errors="replace", closefd=False) as handle:
            for _ in range(max_lines):
                line = handle.readline()
                if not line:
                    break
                try:
                    obj = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(obj, dict) or obj.get("type") != "session_meta":
                    continue
                payload = obj.get("payload")
                return a_version(payload.get("cli_version")) if isinstance(payload, dict) else None
    except OSError:
        return None
    finally:
        os.close(descriptor)
    return None


def codex_session_meta(session_file: Path, *, max_lines: int = 10) -> dict | None:
    """The facts a Codex rollout's `session_meta` line carries that Routemark reads, and nothing else of it.

    Five keys, by name: `id`; `timestamp`, the line's own (else the payload's),
    as a time; `cwd`; `cli_version`, only when it is a version (`a_version`);
    and `parent`, the id of the session this one was spawned from
    (`payload.source.subagent.thread_spawn.parent_thread_id`), None when it was
    not spawned from one. Read the way `codex_version` reads the same line:
    only that far in, only out of a regular file opened without following a
    link. No other line of a rollout, and no content of any line, is read, kept,
    printed or recorded (the founder's 5 A of 2026-10-08: track 1 less its item
    4). None when there is no such line that near the top. Never raises.
    """
    try:
        descriptor = os.open(session_file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except (OSError, ValueError):
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        with os.fdopen(descriptor, "r", encoding="utf-8", errors="replace", closefd=False) as handle:
            for _ in range(max_lines):
                line = handle.readline()
                if not line:
                    break
                try:
                    obj = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(obj, dict) or obj.get("type") != "session_meta":
                    continue
                payload = obj.get("payload")
                if not isinstance(payload, dict):
                    return None
                source = payload.get("source")
                spawn = source.get("subagent") if isinstance(source, dict) else None
                spawn = spawn.get("thread_spawn") if isinstance(spawn, dict) else None
                parent = spawn.get("parent_thread_id") if isinstance(spawn, dict) else None
                return {"id": payload["id"] if isinstance(payload.get("id"), str) and payload["id"] else None,
                        "timestamp": _parse_timestamp(obj.get("timestamp")) or _parse_timestamp(payload.get("timestamp")),
                        "cwd": payload["cwd"] if isinstance(payload.get("cwd"), str) else None,
                        "cli_version": a_version(payload.get("cli_version")),
                        "parent": parent if isinstance(parent, str) and parent else None}
    except OSError:
        return None
    finally:
        os.close(descriptor)
    return None


def _codex_home(home: Path) -> Path:
    """Codex's own home: `CODEX_HOME` when it is set, else `~/.codex`.

    The same rule `skills` links by, so the two never disagree about where
    Codex is. `home` still decides it whenever the variable is not set, which
    is what keeps a test off the real one.
    """
    moved = os.environ.get("CODEX_HOME", "").strip()
    return Path(moved).expanduser() if moved else home / ".codex"


def _codex_rollouts(home: Path) -> list[Path]:
    """Every rollout under Codex's home, newest first by name, as far as the scan is bounded.

    The yyyy/mm/dd layout and the timestamp in each file's own name both sort
    lexically, which is how `_MAX_CODEX_FILES_SCANNED` bounds it.
    """
    root = _codex_home(home) / "sessions"
    if not root.is_dir():
        return []
    files = sorted((p for p in root.rglob("rollout-*.jsonl") if p.is_file()), reverse=True)
    return files[:_MAX_CODEX_FILES_SCANNED]


def codex_workers_of(session_id: str, home: Path) -> list[tuple[Path, dict]]:
    """Every rollout whose `session_meta` names `session_id` as the session it was spawned from, with its facts."""
    found = []
    for path in _codex_rollouts(home):
        facts = codex_session_meta(path)
        if facts is not None and facts["parent"] == session_id:
            found.append((path, facts))
    return found


def _after(when: datetime | None, moment: datetime | None) -> bool | None:
    """Whether `when` is after `moment`. None when either is missing or they cannot be compared."""
    if when is None or moment is None:
        return None
    try:
        return when > moment
    except TypeError:
        return None


def codex_with_workers(session_file: Path, start: datetime | None = None, end: datetime | None = None, *,
                       workers: list[tuple[Path, dict]] | None = None) -> dict[str, Any]:
    """`codex` over one session, with the worker sessions spawned from it read in and said (MEAS-7, 2026-10-08).

    A worker is a rollout whose `session_meta` names this session as the one
    it was spawned from (`codex_session_meta`). One spawned AFTER `start`, the
    moment the task's window opened, is this session's own work on the task
    and never a session of its own: its usage over the window is added into
    this figure, and the figure says so. One already being written when the
    window opened may be a Controller of its own (the night of 2026-10-08:
    three Controllers, each spawned from one manager session) and is not read
    here, and that is said too. With no `start`, every worker is read in.

    A session that is itself a worker is read as its own figure, and the note
    names the session it was spawned from, which is not read for it: the
    manager is beside the figure, never in it.

    `workers` is what `codex_workers_of` gives for this session, when the
    caller already has it; else it is looked up under this user's Codex home.
    The founder's words: "A Codex worker's rollout spawned from the Controller's
    session is read into the Controller's figure and said so."
    """
    report = codex(session_file, start, end)
    facts = codex_session_meta(session_file)
    if facts is None or facts["id"] is None:
        return report
    if workers is None:
        workers = codex_workers_of(facts["id"], Path.home())
    read_in, left = [], 0
    for path, spawned in workers:
        if start is not None and _after(spawned["timestamp"], start) is not True:
            left += 1
            continue
        read_in.append(path)
    nothing = [_no_usage_note(start, end)]
    for number, path in enumerate(read_in, start=1):
        one = codex(path, start, end)
        if one["notes"] == nothing and not any(one[field] for field in ("input", "output", "cache_read", "cache_write")):
            continue  # a worker with nothing in the window adds nothing, and is not missing anything
        for field in ("input", "output", "cache_read", "cache_write"):
            report[field] += one[field]
        if not one["complete"]:
            report["complete"] = False
        report["notes"] += [f"Worker session {number} spawned from it: {note}" for note in one["notes"]]
    report["workers"] = len(read_in)
    if read_in:
        report["notes"].append(
            f"This figure includes {len(read_in)} worker session(s) spawned from it"
            + (" after this task's window opened" if start is not None else "")
            + ": what each spent inside the window is read in.")
    if left:
        report["notes"].append(
            f"{left} worker session(s) spawned from it before this task's window opened are not in this figure: "
            "a session already being written when the window opened may be a Controller of its own.")
    if facts["parent"]:
        report["notes"].append(
            f"This session was itself spawned from session {facts['parent']}, which is not read for this figure.")
    return report


def _claude_code_first_timestamp(path: Path, *, max_lines: int = 40) -> datetime | None:
    """The first timestamp a Claude Code transcript carries, read only that far in: when it was begun."""
    try:
        with path.open("r", errors="replace") as handle:
            for _ in range(max_lines):
                line = handle.readline()
                if not line:
                    break
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if isinstance(obj, dict) and "timestamp" in obj:
                    return _parse_timestamp(obj.get("timestamp"))
    except OSError:
        return None
    return None


def being_written_at(controller: str, moment: datetime, home: Path) -> list[tuple[Path, dict]]:
    """Every session of `controller` whose file was being written across `moment`, with its facts.

    Being written across the moment: its first timestamp, read by type and key
    (a rollout's `session_meta` line; a transcript's first line that carries
    one), at or before the moment, and its last write (the file's own
    modification time) at or after it. A session begun after the moment, or
    last written before it, is not one. Nothing here chooses between them:
    `measure._who_drove` takes exactly one and calls two `ambiguous`.

    The facts are `codex_session_meta`'s five keys for a rollout; for a
    transcript the same keys, with only `timestamp` and `cwd` filled. A Claude
    Code subagent's transcript (`agent-*.jsonl`) is read beside its session by
    `measure.by_task` and is not a session here.
    """
    try:
        since = moment.timestamp()
    except (AttributeError, OverflowError, ValueError, OSError):
        return []
    found: list[tuple[Path, dict]] = []
    if controller == "codex":
        for path in _codex_rollouts(home):
            try:
                if path.stat().st_mtime < since:
                    continue
            except OSError:
                continue
            facts = codex_session_meta(path)
            if facts is None or _after(facts["timestamp"], moment) is not False:
                continue
            found.append((path, facts))
    elif controller == "claude-code":
        projects = home / ".claude" / "projects"
        try:
            directories = sorted(p for p in projects.iterdir() if p.is_dir())
        except OSError:
            return []
        for directory in directories:
            for path in _sessions_in(directory):
                if path.name.startswith("agent-"):
                    continue
                try:
                    if path.stat().st_mtime < since:
                        continue
                except OSError:
                    continue
                first = _claude_code_first_timestamp(path)
                if _after(first, moment) is not False:
                    continue
                found.append((path, {"id": None, "timestamp": first, "cwd": _claude_code_session_cwd(path),
                                     "cli_version": None, "parent": None}))
    return found


def _codex_sessions(home: Path, working_directory: Path) -> list[tuple[Path, Path]]:
    """EVERY Codex session recorded against the project or a folder containing it, best first.

    Best is nearest folder first and, within one folder, the file written most
    recently -- the same rule Claude Code's lookup uses, rather than the file
    name. All of them are handed back, not only the best, because which session
    SPENT inside a run's window can only be told by reading each one's window
    (the founder, 2026-09-22; parking lot W7): a later, unrelated session for
    the same directory is written more recently than the one that did the work.
    """
    nearness = {str(where): -level
                for level, where in enumerate(_containing(working_directory, home))}
    found = []
    for path in _codex_rollouts(home):
        cwd = _codex_session_cwd(path)
        if cwd is None or cwd not in nearness:
            continue
        try:
            key = (nearness[cwd], path.stat().st_mtime)
        except OSError:
            continue
        found.append((key, path, Path(cwd)))
    found.sort(key=lambda one: one[0], reverse=True)
    return [(path, against) for _, path, against in found]


def _find_codex_session(home: Path, working_directory: Path) -> tuple[Path | None, Path | None]:
    found = _codex_sessions(home, working_directory)
    return found[0] if found else (None, None)


# --- the session a Controller told the command it started (MEAS-7, the founder, 2026-10-10) ----------
#
# Measured 2026-10-08 (`docs/team-edition-plan-2026-10-08.md`, section 3): each Controller sets one
# variable in the environment of every command it starts, naming the session that started it. A
# Claude Code subagent's command is told its parent's; a Codex worker's is told its own. The ids are
# INHERITED by whatever a command starts (a Codex command was seen carrying a Claude Code id from
# another, earlier session), so one is believed only for the Controller the command names: this
# table is the whole of that rule. Read with `.get`: no variable is required.
TOLD_IN = {"claude-code": "CLAUDE_CODE_SESSION_ID", "codex": "CODEX_THREAD_ID"}
# The shape checked before anything else is done with what was told: an id of hex digits and dashes.
_AN_ID = re.compile(r"[0-9A-Fa-f-]+")


def _a_plain_file(path) -> bool:
    """Whether `path` is a regular file, opened without following a link to find out. Never raises."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except (OSError, ValueError):
        return False
    try:
        return stat.S_ISREG(os.fstat(descriptor).st_mode)
    except OSError:
        return False
    finally:
        os.close(descriptor)


def _claude_code_files_named(name: str, home: Path) -> list[Path]:
    """Every plain file called `name` directly in a folder of Claude Code's `projects`.

    Picked by its own name out of what each folder lists: the name is compared,
    and nothing told is ever joined into a path. A link of that name is not a
    session file and is not followed (`_a_plain_file`).
    """
    found = []
    with os.scandir(home / ".claude" / "projects") as folders:
        for folder in folders:
            try:
                with os.scandir(folder.path) as entries:
                    found += [Path(entry.path) for entry in entries if entry.name == name]
            except OSError:
                continue  # not a folder, or one that cannot be listed
    return [path for path in found if _a_plain_file(path)]


def _codex_rollouts_of(session_id: str, home: Path) -> list[Path]:
    """Every rollout whose name ends with `session_id` and whose own `session_meta` line carries the same id.

    That line is read as `codex_session_meta` reads it: by type and keys, only
    that far in, out of a regular file opened without following a link.
    """
    found = []
    for path in _codex_rollouts(home):
        if not path.stem.endswith(session_id):
            continue
        facts = codex_session_meta(path)
        if facts is not None and facts["id"] == session_id:
            found.append(path)
    return found


def session_told(controller, home: Path | None = None) -> Path | None:
    """The ONE session file the Controller named told this command it is, or None.

    The founder's sentence (MEAS-7, 2026-10-10): "Where the Controller told the
    command that delegated the task which session it is, that session is the
    one read and neither rule is needed; what it told is believed only for the
    Controller the command names." So only the variable of the Controller
    named is looked at (`TOLD_IN`), and with no Controller named, or any other
    name, neither is.

    What was told is checked to be an id of hex digits and dashes before
    anything else is done with it. It then picks one file out of that
    Controller's own session folder, the folder this module already reads: for
    Claude Code the session file of that name under `~/.claude/projects`; for
    Codex the rollout whose name ends with the id and whose own `session_meta`
    line carries the same id. A plain file, never a link. None for a value of
    another shape, for an id that names no file, and for one that names two
    (Routemark never guesses between sessions: his decision A, 2026-09-24);
    the caller then finds the session as it did before. Nothing is said and
    nothing is raised: a figure is never a reason to stop work (POL-4).
    """
    variable = TOLD_IN.get(controller) if isinstance(controller, str) else None
    if variable is None:
        return None
    told = os.environ.get(variable)
    if not isinstance(told, str) or not _AN_ID.fullmatch(told):
        return None
    home = Path(home) if home is not None else Path.home()
    try:
        found = (_claude_code_files_named(told + ".jsonl", home) if controller == "claude-code"
                 else _codex_rollouts_of(told, home))
    except OSError:
        return None
    return found[0] if len(found) == 1 else None


def find_sessions_and_where(controller: str, working_directory: Path,
                            home: Path | None = None) -> list[tuple[Path, Path]]:
    """Every session record that could be this project's, best first, each with where it is recorded.

    Both Controllers hand back every eligible session, so that the caller can
    weigh their windows instead of trusting whichever was written last. The
    first is always what `find_session_and_where` says.
    """
    home = Path(home) if home is not None else Path.home()
    working_directory = Path(working_directory)
    if controller == "codex":
        return _codex_sessions(home, working_directory)
    if controller == "claude-code":
        return _claude_code_sessions(home, working_directory)
    return []


def find_session_and_where(controller: str, working_directory: Path,
                           home: Path | None = None) -> tuple[Path | None, Path | None]:
    """The session record, and the directory it is recorded AGAINST.

    The second is the project's own directory in the ordinary case, and a
    folder containing it when that is where the Controller was started. It is
    handed back so that the reading can say so rather than quietly charge a
    session the user did not know was being read.
    """
    home = Path(home) if home is not None else Path.home()
    working_directory = Path(working_directory)
    if controller == "claude-code":
        return _find_claude_code_session(home, working_directory)
    if controller == "codex":
        return _find_codex_session(home, working_directory)
    return None, None


def find_session(controller: str, working_directory: Path, home: Path | None = None) -> Path | None:
    """Where `controller` keeps its current or most recent session record for `working_directory`.

    `controller` is `"claude-code"` or `"codex"` -- a harness name, never a
    vendor or model. `home` is the user's home directory and defaults to it;
    it is a parameter so a test never touches the real one. Returns `None`
    when there is no such record, never a guess at one.
    """
    return find_session_and_where(controller, working_directory, home)[0]
