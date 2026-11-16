#!/usr/bin/env python3
"""A READING of a Controller transcript, not a meter (W7, docs/next-session-a3.md).

Takes a Claude Code Controller transcript (the JSONL session file Routemark's
own `routemark.controller_usage.claude_code` already reads for its counters),
walks each assistant turn in a given window, works out what that turn was
DOING from the first tool call it made, and adds the turn's tokens to that
activity. It exists so the founder's question E-3 ("may `report` classify the
Controller's own turns by what they did?") can be judged against real
transcripts before anything like it is built into `report` itself, and so the
overnight of 2026-10-02 (track B) could measure where a Controller's own spend
goes per delegated task before anything is cut.

This is a heuristic read of a handful of tool names and Bash command strings,
not an understanding of what the Controller was actually doing -- it can only
be as good as the small set of patterns below, and it will be wrong about
turns those patterns do not cover. So it never guesses: a turn whose first
tool call this script does not recognise is put in its own explicit
UNCLASSIFIED row rather than folded into some other, better-sounding label.
The printed table's totals only ever add up to what fell inside the window
that was given; nothing is claimed about tokens the window excluded.

**What is counted.** A turn's FRESH tokens are its input, output and cache
writes -- the figure Routemark itself records (the founder, 2026-09-21). Cache
reads are printed beside them and are never in that figure. A turn's input,
output and cache reads go to what that turn DID. Its cache write goes to what
the turn before it RETURNED, because a cache write is that result entering the
context; a turn that ran `routemark delegate`, `wait` or `judge` returned the
judgement and the patch, so the cache write after it goes to its own row. A
cache write after a gap of over an hour goes to a row of its own as well: the
prompt cache had expired and the whole context was written again. A
Bash command is labelled by the work it does FIRST (the earliest pattern in
the command's text), so a command that writes the contract and then runs
`delegate` is contract work that returned a judgement. Reading files, running
tests, an MCP tool and looking into the state home are marked
"[before the delegate]" until a turn has run
`delegate`, `wait` or `judge`, then "[delegate to merge]" until a `merge`,
`verdict` or `abandon` turn, then "[before the delegate]" again.

**What each tool call brought back** (`--calls`) is measured in characters
from the transcript's own tool results (a Skill call counts the skill file
Claude Code adds after it), and said as APPROXIMATE tokens: characters divided
by four. That is a rule of thumb, not a tokenizer.

**What it takes, all as arguments -- nothing here is hard-wired:**

  --transcript PATH          the Controller's JSONL session file to read
  --window-from / --window-to
                              the window's two ends, ISO 8601 (ISO, "Z" or an
                              explicit offset)
  --window-run-id ID [ID...] with --runs-dir: read the window from one or more
                              runs' own `run.json` (`cost.window.from`/`.to`)
                              instead -- the earliest `from` to the latest `to`
                              across a chain of attempts
  --runs-dir DIR              the directory holding `<run id>/run.json`,
                              required together with --window-run-id
  --routemark-run-id ID       (repeatable) a run id whose `routemark ...`
                              commands should be recognised as that activity;
                              a `routemark ...` command naming a different run
                              id is left as plain shell. Give none to
                              recognise any `routemark ...` command regardless
                              of which run id it names
  --turns                     also list every turn in the window: its time,
                              message id, the row its own tokens went to, the
                              row its cache write went to, its four counters
                              and its tool NAMES (never a command's text)
  --calls                     also print what each kind of tool call brought
                              back, in characters and approximate tokens

Give either (--window-from and --window-to) or (--window-run-id and
--runs-dir), never neither.

**What it does not do.** It does not import anything from `src/routemark` --
it is a standalone reading tool, not part of the product. It never reads the
real state home (`~/.routemark`) or looks anywhere under the user's real home
except the exact paths it is given as arguments. It writes nothing anywhere:
it only reads its inputs and prints a table to stdout. It never prints a
command's text, a tool's input or a tool's result, only labels, names and
sizes, so nothing a transcript holds is copied out by it.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

READING_NOT_A_METER = (
    "This is a READING of a transcript, not a meter: a heuristic guess at what each turn was "
    "doing, from its first tool call. A turn this script did not recognise is counted under "
    "UNCLASSIFIED, never folded into another row -- so this never claims to have accounted for "
    "tokens it has not."
)

# `routemark` where a command starts: the start of the command, or after `;`, `&`, `|`, `(`, a
# newline, `$(`, `do ` or `then `, optionally through a path (`.venv/bin/routemark`). Never the word
# inside a log line or a path (`~/.routemark/`). A command started through `env`, `time`, `xargs`
# and the like is not recognised: it is plain shell here.
_RM = r"(?:^|(?<=[;&|(\n])|(?<=\$\()|(?<=\bdo )|(?<=\bthen ))\s*(?:[\w.~/-]*/)?routemark\s+"

# Bash command pattern -> activity label. Every pattern is searched for in the
# whole command and the EARLIEST match wins (a tie goes to the pattern listed
# first), so a command is labelled by the work it does first. `routemark`
# patterns count only when the run ids given recognise the command.
_ROUTEMARK_PATTERNS: tuple[tuple[str, str], ...] = (
    (_RM + r"(?:[\w-]+\s+)*?--help\b", "--help read"),
    (_RM + r"--version\b", "routemark --version"),
    (_RM + r"delegate\b", "delegate (start an attempt)"),
    (_RM + r"wait\b", "wait (on the run)"),
    (_RM + r"progress\b", "observe (progress)"),
    (_RM + r"judge\b", "judge"),
    (_RM + r"verdict\b", "verdict"),
    (_RM + r"merge\b", "merge"),
    (_RM + r"abandon\b", "abandon"),
    (_RM + r"attribute\b", "attribute"),
    (_RM + r"direct\b", "direct begin/end"),
    (_RM + r"report\b", "report"),
    (_RM + r"discover\b", "discover"),
    (_RM + r"skills\b", "skills install"),
    (_RM + r"project\b", "project add"),
    (_RM + r"(?:runs|console|launcher)\b", "look at runs / console / launcher"),
    (_RM, "other routemark"),
)

CONTRACT_ROW = "write the contract and hidden checks"
TRIAL_ROW = "trial paperwork (its log and feedback files)"

# A file name that is a task contract or a hidden checks file.
_CONTRACT_NAME = r"\b(?:task|hidden)[\w-]*\.(?:toml|sh|py)\b"
# A file name that is a trial's own log or feedback file (the experiments under ~/Reviews keep them).
_TRIAL_NAME = r"\b(?:TRIAL|FIXES)-(?:LOG|FEEDBACK)\b"

# Patterns that are not a `routemark` command but are searched for in the same
# earliest-wins way: WRITING, running or loading the task contract or a hidden
# checks file, and WRITING a trial's own log or feedback file. Only naming one
# (reading an earlier run's `hidden.toml`, say) decides nothing.
_WORK_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"(?:>>?\s*|\btee\s+(?:-a\s+)?|\b(?:sh|bash|zsh)\s+|\bopen\(\s*)['\"]?\S*?" + _CONTRACT_NAME, CONTRACT_ROW),
    (r"(?:>>?\s*|\btee\s+(?:-a\s+)?)\S*?" + _TRIAL_NAME, TRIAL_ROW),
)

# Running the result -- tests, the app, a browser test -- wherever it runs.
_RUNNING = re.compile(
    r"\bpytest\b|uvicorn|\bcurl\b|\bnpm\s+(?:run|test)\b|\bnpx\b|\bvitest\b|\bplaywright\b"
    r"|\bfirebase\s+emulators\b")
_READ_TOOLS = re.compile(r"(?:cat|sed|grep|head|tail|nl|wc|ls|find)\b")

_TOOL_ROWS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("Write", "Edit", "MultiEdit"), "edit files"),
    (("Read",), "read files"),
    (("AskUserQuestion",), "ask the user"),
    (("BashOutput", "TaskOutput", "Monitor", "KillShell", "TaskStop"), "wait on / read the background delegate"),
)

NO_TOOL_ROW = "talk to the user / think (no tool)"
UNCLASSIFIED_ROW = "UNCLASSIFIED"
START_OF_WINDOW_ROW = "start of window"
JUDGEMENT_ROW = "read what delegate / wait / judge printed"
# A cache write after a gap longer than the prompt cache lives re-writes the whole context: not
# what the turn before returned. An hour, as the 0.1.0b9 trial's ten-hour pause showed
# (125,125 tokens re-written) while gaps of minutes re-wrote nothing.
PAUSE_ROW = "cache re-written after a gap of over an hour"
PAUSE_SECONDS = 3600
MCP_ROW = "look at the result (MCP tool)"

# A command that RUNS one of these returns the run's judgement and patch.
_RETURNS_THE_JUDGEMENT = re.compile(_RM + r"(?:delegate|wait|judge)\b(?![^\n;|&]*--help)")
# A turn whose first tool is one of these closes the stretch from delegate to merge.
_CLOSES_A_REVIEW = {"merge", "verdict", "abandon"}
# Rows split by where in the loop they fall.
_SPLIT_AT_THE_DELEGATE = {"read files", "read files (shell)", "run tests / server itself", MCP_ROW,
                          "inspect the run / copy / logs"}
BEFORE = " [before the delegate]"
REVIEWING = " [delegate to merge]"


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _a_count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _result_chars(content: Any) -> int:
    """How many characters a tool result carried: its text, never an image's encoding."""
    if isinstance(content, str):
        return len(content)
    if isinstance(content, list):
        total = 0
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                total += len(block["text"])
        return total
    return 0


def _meta_text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text", "") for block in content
                       if isinstance(block, dict) and block.get("type") == "text"
                       and isinstance(block.get("text"), str))
    return ""


def read_transcript(path: Path) -> list[dict[str, Any]]:
    """Every assistant turn in `path`, oldest first, each carrying its timestamp,
    message id, its four counters, the tool calls it made and what each brought back.

    A real Claude Code transcript repeats one assistant message's whole usage
    block once per content block that message has, every repeat under the
    same `message.id`: this keeps the LAST copy seen for a given id (a real
    repeat is byte-identical) and accumulates that message's tool calls across
    its repeats, exactly as `routemark.controller_usage.claude_code` treats
    the same shape -- read independently here, never imported from it. A
    turn with no timestamp is dropped: it cannot be placed in any window
    honestly.

    What a tool call brought back is the character count of its `tool_result`
    in the user line that answers it, by the call's id. A Skill call's result
    is one line; Claude Code then adds the skill file itself as a meta user
    line beginning "Base directory for this skill", and that is counted to the
    Skill call it follows.
    """
    by_id: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    brought: collections.Counter = collections.Counter()
    last_skill_call: str | None = None
    with open(path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            raw = raw.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            message = obj.get("message")
            if not isinstance(message, dict):
                continue
            if obj.get("type") == "user":
                content = message.get("content")
                for block in content if isinstance(content, list) else []:
                    if (isinstance(block, dict) and block.get("type") == "tool_result"
                            and isinstance(block.get("tool_use_id"), str)):
                        brought[block["tool_use_id"]] += _result_chars(block.get("content"))
                if obj.get("isMeta") and last_skill_call is not None:
                    text = _meta_text(message)
                    if text.startswith("Base directory for this skill"):
                        brought[last_skill_call] += len(text)
                        last_skill_call = None
                continue
            if obj.get("type") != "assistant":
                continue
            message_id = message.get("id")
            if not isinstance(message_id, str) or not message_id:
                continue
            usage = message.get("usage") if isinstance(message.get("usage"), dict) else {}
            content = message.get("content") if isinstance(message.get("content"), list) else []
            tools = [block for block in content if isinstance(block, dict) and block.get("type") == "tool_use"]
            for tool in tools:
                if tool.get("name") == "Skill" and isinstance(tool.get("id"), str):
                    last_skill_call = tool["id"]
            previous = by_id.get(message_id)
            record = {
                "id": message_id,
                "t": _parse_timestamp(obj.get("timestamp")),
                "in": _a_count(usage.get("input_tokens")),
                "out": _a_count(usage.get("output_tokens")),
                "cw": _a_count(usage.get("cache_creation_input_tokens")),
                "cr": _a_count(usage.get("cache_read_input_tokens")),
                "tools": (previous["tools"] if previous else []) + tools,
            }
            if previous is None:
                order.append(message_id)
            by_id[message_id] = record
    turns = [by_id[i] for i in order if by_id[i]["t"] is not None]
    for turn in turns:
        turn["brought"] = [brought.get(tool.get("id"), 0) if isinstance(tool.get("id"), str) else 0
                           for tool in turn["tools"]]
    turns.sort(key=lambda d: d["t"])
    return turns


def resolve_window_from_times(window_from: str, window_to: str) -> tuple[datetime, datetime]:
    start, end = _parse_timestamp(window_from), _parse_timestamp(window_to)
    if start is None:
        raise SystemExit(f"--window-from {window_from!r} is not a time this script can parse (ISO 8601).")
    if end is None:
        raise SystemExit(f"--window-to {window_to!r} is not a time this script can parse (ISO 8601).")
    return start, end


def resolve_window_from_run_ids(runs_dir: Path, run_ids: list[str]) -> tuple[datetime, datetime]:
    """The window from one or more runs' own `run.json`: earliest `from` to latest `to`.

    Reads only `<runs_dir>/<run id>/run.json`, never anything else -- `runs_dir`
    is whatever the caller passed as `--runs-dir`, never a default that points
    at the real state home.
    """
    froms: list[datetime] = []
    tos: list[datetime] = []
    for run_id in run_ids:
        run_json = Path(runs_dir) / run_id / "run.json"
        if not run_json.is_file():
            raise SystemExit(f"no run.json for run id {run_id!r} at {run_json}")
        try:
            data = json.loads(run_json.read_text(errors="replace"))
        except ValueError as error:
            raise SystemExit(f"{run_json} did not parse as JSON: {error}") from error
        window = ((data.get("cost") or {}).get("window")) or {}
        start, end = _parse_timestamp(window.get("from")), _parse_timestamp(window.get("to"))
        if start is None or end is None:
            raise SystemExit(f"{run_json} has no usable cost.window.from/.to for run id {run_id!r}")
        froms.append(start)
        tos.append(end)
    if not froms:
        raise SystemExit("--window-run-id was given but named no run ids")
    # A run writes its times to the second, and the turn that merged it is stamped later in that
    # same second: the end is taken as the whole of its second, as Routemark's own reading takes it
    # (`measure._to_the_end_of_its_second`). A time recorded with a fraction is left as it is.
    end = max(tos)
    return min(froms), (end if end.microsecond else end.replace(microsecond=999_999))


def _earliest(command: str, routemark_run_ids: list[str]) -> str | None:
    """The label of the earliest pattern in `command`, or None when none matches.

    A `routemark` command whose run id the caller did not recognise wins its
    place like any other, and then makes the command plain shell: it is left
    for another reading, never given to a pattern that comes after it.
    """
    best: tuple[int, int] | None = None
    winner: tuple[str, bool] | None = None
    recognised = (not routemark_run_ids) or any(run_id in command for run_id in routemark_run_ids)
    table = [(p, label, True) for p, label in _ROUTEMARK_PATTERNS] + [(p, label, False) for p, label in _WORK_PATTERNS]
    for order, (pattern, label, is_routemark) in enumerate(table):
        found = re.search(pattern, command)
        if found and (best is None or (found.start(), order) < best):
            best, winner = (found.start(), order), (label, is_routemark)
    if winner is None:
        return None
    label, is_routemark = winner
    if is_routemark and not recognised:
        return "other shell"
    return label


def _shell_of(command: str) -> str:
    """The command with every here-document's BODY taken out, its opening and closing lines kept.

    A here-document's body is data handed to a program -- a contract, a log
    entry, a script -- never a command this shell runs, so a line in it that
    begins with `routemark` runs nothing and decides nothing here.
    """
    kept: list[str] = []
    closing: str | None = None
    for line in command.split("\n"):
        if closing is not None:
            if line.strip() == closing:
                closing = None
                kept.append(line)
            continue
        kept.append(line)
        opened = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if opened:
            closing = opened.group(1)
    return "\n".join(kept)


def _first_command_reads(command: str) -> bool:
    """Whether the command's first step is a plain read (`cat -n`, `sed -n`, `grep`, ...) writing nothing."""
    text = re.sub(r"\d?>&\d", "", command).strip()
    text = re.sub(r"^cd\s+\S+\s*(?:&&|;)\s*", "", text)
    first = re.split(r"\|\||&&|[|;\n]", text, maxsplit=1)[0]
    return bool(_READ_TOOLS.match(first)) and ">" not in first


def classify(tools: list[dict[str, Any]], routemark_run_ids: list[str]) -> str:
    """What the turn that made `tools` (its tool calls, in order) appears to have been doing.

    Only the FIRST tool call is looked at, exactly as the one-sitting version
    this was built from did: an assistant turn is read here as one action, not
    several. Never guesses at a tool call this script has not been taught --
    that returns UNCLASSIFIED, not a label made up on the spot.
    """
    if not tools:
        return NO_TOOL_ROW
    first = tools[0]
    name = first.get("name")
    tool_input = first.get("input") if isinstance(first.get("input"), dict) else {}

    if name == "Bash":
        command = tool_input.get("command", "") or ""
        if not isinstance(command, str):
            return "other shell"
        command = _shell_of(command)
        label = _earliest(command, routemark_run_ids)
        if label is not None:
            return label
        if _RUNNING.search(command):
            return "run tests / server itself"
        if ".routemark" in command and re.search(r"\b(cat|sed|head|tail|grep|ls|wc|find|cd)\b", command):
            return "inspect the run / copy / logs"
        if command.strip().startswith("git") or " git " in command:
            return "git"
        if _first_command_reads(command):
            return "read files (shell)"
        return "other shell"

    if name == "Skill":
        skill = tool_input.get("skill")
        return f"read a skill ({skill})" if isinstance(skill, str) and skill else "read a skill"

    if isinstance(name, str) and name.startswith("mcp__"):
        return MCP_ROW

    if name in ("Write", "Edit", "MultiEdit"):
        where = tool_input.get("file_path")
        if isinstance(where, str) and re.search(_CONTRACT_NAME, Path(where).name):
            return CONTRACT_ROW
        if isinstance(where, str) and re.search(_TRIAL_NAME, Path(where).name):
            return TRIAL_ROW

    for names, label in _TOOL_ROWS:
        if name in names:
            return label

    return UNCLASSIFIED_ROW


def _returns_the_judgement(tool: dict[str, Any]) -> bool:
    if tool.get("name") != "Bash":
        return False
    given = tool.get("input") if isinstance(tool.get("input"), dict) else {}
    command = given.get("command")
    return isinstance(command, str) and bool(_RETURNS_THE_JUDGEMENT.search(_shell_of(command)))


def build_report(
    turns: list[dict[str, Any]],
    window: tuple[datetime, datetime],
    routemark_run_ids: list[str],
) -> dict[str, Any]:
    """The activity table for `turns` that fall inside `window`.

    A turn's INPUT, OUTPUT and CACHE-READ tokens count toward its own
    activity's row. Its CACHE-CREATION tokens count toward what the PREVIOUS
    turn returned instead (the cache write happens because of what the
    previous turn's result added to context): that is the previous turn's own
    activity, or JUDGEMENT_ROW when any of its tool calls ran `delegate`,
    `wait` or `judge`. A turn just before the window sets that starting label
    without itself being counted, exactly as the one-sitting version did.
    When the FIRST in-window turn has no earlier turn at all to carry that
    label (the window opens at the very start of the transcript), its
    cache-write tokens go to the explicit START_OF_WINDOW row instead of
    vanishing -- that row is printed like any other, so the printed rows
    always sum to exactly what the window held. Every row this script knows
    how to name appears in the result even at zero, so the UNCLASSIFIED row is
    never silently absent.

    `calls` lists what each tool call in the window brought back, by what
    that call RETURNED (a call that ran `delegate` brought back the judgement),
    in characters and approximate tokens.
    """
    start, end = window
    counters = {key: collections.Counter() for key in ("input", "output", "cache_write", "cache_read")}
    turn_count: collections.Counter = collections.Counter()
    call_count: collections.Counter = collections.Counter()
    call_chars: collections.Counter = collections.Counter()
    listed: list[dict[str, Any]] = []
    returned: str | None = None
    reviewing = False
    previous_at: datetime | None = None

    for turn in turns:
        did = classify(turn["tools"], routemark_run_ids)
        label = did + (REVIEWING if reviewing else BEFORE) if did in _SPLIT_AT_THE_DELEGATE else did
        gave_judgement = any(_returns_the_judgement(tool) for tool in turn["tools"])
        inside = start <= turn["t"] <= end
        paused = previous_at is not None and (turn["t"] - previous_at).total_seconds() > PAUSE_SECONDS
        previous_at = turn["t"]
        if inside:
            write_to = PAUSE_ROW if paused else (returned or START_OF_WINDOW_ROW)
            counters["input"][label] += turn["in"]
            counters["output"][label] += turn["out"]
            counters["cache_read"][label] += turn["cr"]
            counters["cache_write"][write_to] += turn["cw"]
            turn_count[label] += 1
            for tool, chars in zip(turn["tools"], turn["brought"]):
                kind = JUDGEMENT_ROW if _returns_the_judgement(tool) else classify([tool], routemark_run_ids)
                call_count[kind] += 1
                call_chars[kind] += chars
            listed.append({"t": turn["t"], "id": turn["id"], "activity": label, "cache_write_to": write_to,
                           "in": turn["in"], "out": turn["out"], "cw": turn["cw"], "cr": turn["cr"],
                           "tools": [str(tool.get("name")) for tool in turn["tools"]]})
        returned = JUDGEMENT_ROW if gave_judgement else label
        if gave_judgement:
            reviewing = True
        elif did in _CLOSES_A_REVIEW:
            reviewing = False

    # Every label a turn in the window actually got, plus UNCLASSIFIED always --
    # so its row is never silently absent just because nothing landed there.
    # START_OF_WINDOW_ROW stays in too: the first in-window turn's cache-write
    # tokens are real tokens the window held, and dropping their row would drop
    # them from every total below -- exactly the silent absorption this tool
    # exists to refuse.
    all_labels = set().union(*counters.values()) | {UNCLASSIFIED_ROW}

    rows = []
    for label in all_labels:
        row = {"activity": label, "turns": turn_count.get(label, 0)}
        for key, counter in counters.items():
            row[key] = counter.get(label, 0)
        row["fresh"] = row["input"] + row["output"] + row["cache_write"]
        rows.append(row)
    rows.sort(key=lambda row: (-row["fresh"], row["activity"]))

    calls = [{"activity": kind, "calls": call_count[kind], "chars": call_chars[kind],
              "approx_tokens": call_chars[kind] // 4} for kind in call_count]
    calls.sort(key=lambda row: (-row["chars"], row["activity"]))

    totals = {f"total_{key}": sum(row[key] for row in rows)
              for key in ("input", "output", "cache_write", "cache_read", "fresh")}
    return {"window": {"from": start, "to": end}, "rows": rows, "calls": calls, "turns": listed, **totals}


def format_report(report: dict[str, Any], transcript_path: Path) -> str:
    fresh = report["total_fresh"] or 1
    lines = [
        READING_NOT_A_METER,
        "",
        f"transcript: {transcript_path}",
        f"window:     {report['window']['from'].isoformat()} -> {report['window']['to'].isoformat()}",
        "fresh = input + output + cache_write; cache_read is beside it and never in it.",
        "",
        f"{'activity':52s} {'turns':>5s} {'input':>6s} {'output':>8s} {'cache_write':>11s} "
        f"{'fresh':>8s} {'share':>6s} {'cache_read':>11s}",
    ]
    for row in report["rows"]:
        lines.append(f"{row['activity']:52s} {row['turns']:5d} {row['input']:6d} {row['output']:8d} "
                     f"{row['cache_write']:11d} {row['fresh']:8d} {row['fresh'] / fresh:6.1%} "
                     f"{row['cache_read']:11d}")
    lines.append("")
    lines.append(f"total output tokens counted:      {report['total_output']}")
    lines.append(f"total cache-write tokens counted:  {report['total_cache_write']}")
    lines.append(f"total input tokens counted:       {report['total_input']}")
    lines.append(f"total fresh tokens counted:       {report['total_fresh']}")
    lines.append(f"total cache-read tokens (beside):  {report['total_cache_read']}")
    return "\n".join(lines)


def format_calls(report: dict[str, Any]) -> str:
    lines = [
        "What each kind of tool call brought back, by what it returned. Characters are counted from "
        "the transcript; tokens are APPROXIMATE (characters divided by four), not a tokenizer's count.",
        "",
        f"{'returned':52s} {'calls':>5s} {'chars':>9s} {'~tokens':>8s}",
    ]
    for row in report["calls"]:
        lines.append(f"{row['activity']:52s} {row['calls']:5d} {row['chars']:9d} {row['approx_tokens']:8d}")
    return "\n".join(lines)


def format_turns(report: dict[str, Any]) -> str:
    """Every in-window turn by time, message id, rows and tool names. Never a command's text."""
    lines = ["Every turn in the window (tool names only, never a command's text or a tool's input):", ""]
    for turn in report["turns"]:
        lines.append(f"{turn['t'].isoformat()} {turn['id']} in={turn['in']} out={turn['out']} "
                     f"cw={turn['cw']} cr={turn['cr']} | {turn['activity']} | cache write to: "
                     f"{turn['cache_write_to']} | tools: {', '.join(turn['tools']) or '-'}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="controller_tokens_by_activity.py",
        description="A reading of a Controller transcript, by activity -- not a meter. See the "
                     "module docstring for what each argument means and what this deliberately "
                     "does not do.",
    )
    parser.add_argument("--transcript", required=True, type=Path,
                         help="the Controller's JSONL session transcript to read")
    parser.add_argument("--window-from", help="ISO 8601 timestamp: window start (with --window-to)")
    parser.add_argument("--window-to", help="ISO 8601 timestamp: window end (with --window-from)")
    parser.add_argument("--window-run-id", action="append", default=[], metavar="RUN_ID",
                         help="a run id to take the window from (repeat for a chain); needs --runs-dir")
    parser.add_argument("--runs-dir", type=Path,
                         help="directory holding <run id>/run.json; required with --window-run-id; "
                              "never defaults to the real state home")
    parser.add_argument("--routemark-run-id", action="append", default=[], metavar="RUN_ID",
                         help="(repeatable) a run id whose 'routemark ...' commands are recognised; "
                              "omit to recognise any 'routemark ...' command")
    parser.add_argument("--turns", action="store_true",
                         help="also list every turn in the window (tool names only)")
    parser.add_argument("--calls", action="store_true",
                         help="also print what each kind of tool call brought back (approximate tokens)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    have_times = args.window_from or args.window_to
    have_run_ids = bool(args.window_run_id)
    if have_times and have_run_ids:
        parser.error("give either --window-from/--window-to or --window-run-id, not both")
    if have_times:
        if not (args.window_from and args.window_to):
            parser.error("--window-from and --window-to must be given together")
        window = resolve_window_from_times(args.window_from, args.window_to)
    elif have_run_ids:
        if not args.runs_dir:
            parser.error("--window-run-id needs --runs-dir")
        window = resolve_window_from_run_ids(args.runs_dir, args.window_run_id)
    else:
        parser.error("give a window: --window-from/--window-to, or --window-run-id with --runs-dir")
        return 2  # pragma: no cover - parser.error exits already

    if not args.transcript.is_file():
        print(f"{args.transcript} does not exist.", file=sys.stderr)
        return 1

    turns = read_transcript(args.transcript)
    report = build_report(turns, window, args.routemark_run_id)
    print(format_report(report, args.transcript))
    if args.calls:
        print()
        print(format_calls(report))
    if args.turns:
        print()
        print(format_turns(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
