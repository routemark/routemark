"""`scripts/controller_tokens_by_activity.py`: a reading, not a meter (W7, docs/next-session-a3.md).

Drives the script over a small SYNTHETIC Controller transcript written here as a
handful of JSONL lines -- never a real transcript, and never anything under
`~/.claude` or `~/.routemark`. The shapes below (message id, usage keys,
`content` blocks, a `tool_use` block's `name`/`input`) mirror the structure
`routemark.controller_usage.claude_code` already reads for its own counters
(confirmed by reading that module, not by importing it: this script may not
import from `src/routemark` at all).

What is proved here is narrow and mechanical: given a window and a synthetic
transcript, the script attributes each turn's tokens to the row its tool call
says it was doing, excludes a turn outside the window entirely, and never
folds a turn it could not place into some other row -- it says UNCLASSIFIED
instead. It is not a test that this heuristic is *right* about any real
transcript; the script's own docstring says so.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "controller_tokens_by_activity.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("_controller_tokens_by_activity_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _assistant_line(*, message_id, timestamp, output_tokens=0, cache_write_tokens=0, tool=None):
    """One assistant turn. `tool` is `(name, input_dict)` or `None` for a turn with no tool call."""
    content = []
    if tool is not None:
        name, tool_input = tool
        content.append({"type": "tool_use", "id": f"toolu_{message_id}", "name": name, "input": tool_input})
    else:
        content.append({"type": "text", "text": "thinking out loud"})
    return {
        "type": "assistant",
        "timestamp": timestamp,
        "message": {
            "id": message_id,
            "usage": {
                "output_tokens": output_tokens,
                "cache_creation_input_tokens": cache_write_tokens,
            },
            "content": content,
        },
    }


RUN_ID = "20260920T184054-15faad"

# In the window (2026-09-20T18:40:00Z .. 2026-09-20T19:00:00Z):
DELEGATE_LINE = _assistant_line(
    message_id="msg_delegate", timestamp="2026-09-20T18:41:00Z",
    output_tokens=100, cache_write_tokens=10,
    tool=("Bash", {"command": f"routemark delegate --project . --run {RUN_ID} --task task.toml"}),
)
TEST_LINE = _assistant_line(
    message_id="msg_tests", timestamp="2026-09-20T18:42:00Z",
    output_tokens=50, cache_write_tokens=5,
    tool=("Bash", {"command": ".venv/bin/python -m pytest -q"}),
)
NO_TOOL_LINE = _assistant_line(
    message_id="msg_think", timestamp="2026-09-20T18:43:00Z",
    output_tokens=25, cache_write_tokens=0,
    tool=None,
)
# Outside the window entirely (an hour later): must not appear in any row's total.
OUTSIDE_LINE = _assistant_line(
    message_id="msg_outside", timestamp="2026-09-20T20:00:00Z",
    output_tokens=99999, cache_write_tokens=99999,
    tool=("Bash", {"command": "echo not in the window"}),
)


def _write_transcript(tmp_path: Path, *lines: dict) -> Path:
    path = tmp_path / "transcript.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return path


WINDOW_FROM = "2026-09-20T18:40:00Z"
WINDOW_TO = "2026-09-20T19:00:00Z"


# --- RED: the module functions, called directly -------------------------------------------


def test_delegate_and_test_and_no_tool_turns_land_in_their_own_rows_and_outside_is_excluded(tmp_path):
    module = _load_module()
    transcript = _write_transcript(tmp_path, DELEGATE_LINE, TEST_LINE, NO_TOOL_LINE, OUTSIDE_LINE)

    turns = module.read_transcript(transcript)
    window = module.resolve_window_from_times(WINDOW_FROM, WINDOW_TO)
    report = module.build_report(turns, window, routemark_run_ids=[RUN_ID])

    rows = {row["activity"]: row for row in report["rows"]}

    assert rows["delegate (start an attempt)"]["output"] == 100
    assert rows["delegate (start an attempt)"]["turns"] == 1

    # Running the tests after the delegate ran is reviewing its result (track B1's split).
    assert rows["run tests / server itself [delegate to merge]"]["output"] == 50
    assert rows["run tests / server itself [delegate to merge]"]["turns"] == 1

    assert rows["talk to the user / think (no tool)"]["output"] == 25
    assert rows["talk to the user / think (no tool)"]["turns"] == 1

    # The turn outside the window must not be counted anywhere, under any label,
    # including UNCLASSIFIED -- it is excluded entirely, not misfiled.
    total_output_counted = sum(row["output"] for row in report["rows"])
    assert total_output_counted == 100 + 50 + 25, (
        "a turn outside the window leaked into the totals"
    )
    assert "UNCLASSIFIED" in rows, "the UNCLASSIFIED row must always be present, even at zero"
    assert rows["UNCLASSIFIED"]["output"] == 0
    assert rows["UNCLASSIFIED"]["turns"] == 0


def test_a_tool_call_this_script_does_not_recognise_is_marked_unclassified_not_guessed(tmp_path):
    module = _load_module()
    mystery = _assistant_line(
        message_id="msg_mystery", timestamp="2026-09-20T18:44:00Z",
        output_tokens=7, cache_write_tokens=0,
        tool=("SomeFutureTool", {"anything": "at all"}),
    )
    transcript = _write_transcript(tmp_path, mystery)
    turns = module.read_transcript(transcript)
    window = module.resolve_window_from_times(WINDOW_FROM, WINDOW_TO)
    report = module.build_report(turns, window, routemark_run_ids=[])

    rows = {row["activity"]: row for row in report["rows"]}
    assert rows["UNCLASSIFIED"]["output"] == 7
    assert rows["UNCLASSIFIED"]["turns"] == 1


def test_a_routemark_command_not_naming_a_recognised_run_id_falls_back_to_other_shell(tmp_path):
    """The run ids to recognise are an argument, not a guess: a `routemark ...` command whose
    run id was not on the list given is not attributed to a routemark activity."""
    module = _load_module()
    other_run = _assistant_line(
        message_id="msg_other_run", timestamp="2026-09-20T18:45:00Z",
        output_tokens=13, cache_write_tokens=0,
        tool=("Bash", {"command": "routemark delegate --run 20260101T000000-aaaaaa --task t.toml"}),
    )
    transcript = _write_transcript(tmp_path, other_run)
    turns = module.read_transcript(transcript)
    window = module.resolve_window_from_times(WINDOW_FROM, WINDOW_TO)
    report = module.build_report(turns, window, routemark_run_ids=[RUN_ID])

    rows = {row["activity"]: row for row in report["rows"]}
    assert "delegate (start an attempt)" not in rows or rows["delegate (start an attempt)"]["output"] == 0
    assert rows["other shell"]["output"] == 13


def test_the_first_in_window_turns_cache_write_never_vanishes_from_the_total(tmp_path):
    """The very first turn in the whole transcript falls inside the window, so there is
    no earlier turn to carry the label its cache-write tokens would normally be filed
    under. Those tokens must still land in a printed row and count toward the total --
    the printed rows must always sum to the window's own total, never less."""
    module = _load_module()
    transcript = _write_transcript(tmp_path, DELEGATE_LINE, TEST_LINE, NO_TOOL_LINE)
    turns = module.read_transcript(transcript)
    window = module.resolve_window_from_times(WINDOW_FROM, WINDOW_TO)
    report = module.build_report(turns, window, routemark_run_ids=[RUN_ID])

    window_start, window_end = window
    total_cache_write_the_window_holds = sum(
        turn["cw"] for turn in turns if window_start <= turn["t"] <= window_end
    )
    assert total_cache_write_the_window_holds == 15, "fixture drifted; expected DELEGATE(10) + TEST(5) + NO_TOOL(0)"

    assert report["total_cache_write"] == total_cache_write_the_window_holds, (
        "the window held these cache-write tokens but the printed total is short -- "
        "the first in-window turn's cache write must never be dropped"
    )
    assert sum(row["cache_write"] for row in report["rows"]) == total_cache_write_the_window_holds, (
        "a row was excluded after tokens were already counted into it -- every counted "
        "token must appear in a row that is actually printed"
    )


def test_window_from_run_ids_takes_the_earliest_from_and_latest_to_across_a_chain(tmp_path):
    module = _load_module()
    runs_dir = tmp_path / "runs"
    (runs_dir / "run-a").mkdir(parents=True)
    (runs_dir / "run-b").mkdir(parents=True)
    (runs_dir / "run-a" / "run.json").write_text(json.dumps(
        {"cost": {"window": {"from": "2026-09-20T18:00:00Z", "to": "2026-09-20T18:30:00Z"}}}
    ))
    (runs_dir / "run-b" / "run.json").write_text(json.dumps(
        {"cost": {"window": {"from": "2026-09-20T18:20:00Z", "to": "2026-09-20T19:00:00Z"}}}
    ))

    window = module.resolve_window_from_run_ids(runs_dir, ["run-a", "run-b"])
    assert window[0].isoformat().startswith("2026-09-20T18:00:00")
    assert window[1].isoformat().startswith("2026-09-20T19:00:00")


# --- the printed table itself says it is a reading, not a meter ----------------------------


def test_printed_output_names_itself_a_reading_not_a_meter_and_shows_unclassified(tmp_path):
    module = _load_module()
    transcript = _write_transcript(tmp_path, DELEGATE_LINE, TEST_LINE, NO_TOOL_LINE)
    turns = module.read_transcript(transcript)
    window = module.resolve_window_from_times(WINDOW_FROM, WINDOW_TO)
    report = module.build_report(turns, window, routemark_run_ids=[RUN_ID])
    text = module.format_report(report, transcript_path=transcript)

    assert "reading" in text.lower() and "not a meter" in text.lower()
    assert "UNCLASSIFIED" in text
    assert "delegate (start an attempt)" in text


# --- the module docstring itself says it is a reading, not a meter -------------------------


def test_module_docstring_says_it_is_a_reading_not_a_meter():
    module = _load_module()
    assert module.__doc__, "the script must carry its own module docstring"
    assert "reading" in module.__doc__.lower()
    assert "not a meter" in module.__doc__.lower()


def test_does_not_import_from_routemark_package():
    source = SCRIPT.read_text()
    assert "import routemark" not in source
    assert "from routemark" not in source
    assert "from src.routemark" not in source
    assert "from .. import" not in source


# --- CLI end to end, over a subprocess, exactly as a build-team member would run it ---------


def test_cli_end_to_end_over_explicit_window_and_run_ids(tmp_path):
    transcript = _write_transcript(tmp_path, DELEGATE_LINE, TEST_LINE, NO_TOOL_LINE, OUTSIDE_LINE)
    done = subprocess.run(
        [sys.executable, str(SCRIPT),
         "--transcript", str(transcript),
         "--window-from", WINDOW_FROM, "--window-to", WINDOW_TO,
         "--routemark-run-id", RUN_ID],
        capture_output=True, text=True, timeout=30,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "delegate (start an attempt)" in done.stdout
    assert "run tests / server itself" in done.stdout
    assert "UNCLASSIFIED" in done.stdout
    assert "99999" not in done.stdout, "the out-of-window turn's huge tokens must never appear"
    assert "reading" in done.stdout.lower() and "not a meter" in done.stdout.lower()


def test_cli_requires_a_window_one_way_or_the_other(tmp_path):
    transcript = _write_transcript(tmp_path, NO_TOOL_LINE)
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--transcript", str(transcript)],
        capture_output=True, text=True, timeout=30,
    )
    assert done.returncode != 0
    assert "--window-from" in (done.stdout + done.stderr) or "--window-run-id" in (done.stdout + done.stderr)


def test_cli_never_writes_anything(tmp_path):
    """It writes nothing: run it from inside a fresh directory and confirm nothing new appears."""
    before = set(tmp_path.iterdir())
    transcript = _write_transcript(tmp_path, NO_TOOL_LINE)
    after_write = set(tmp_path.iterdir())
    subprocess.run(
        [sys.executable, str(SCRIPT), "--transcript", str(transcript),
         "--window-from", WINDOW_FROM, "--window-to", WINDOW_TO],
        capture_output=True, text=True, cwd=tmp_path, timeout=30,
    )
    after_run = set(tmp_path.iterdir())
    assert after_run == after_write, f"the script wrote something: {after_run - after_write}"


def test_cli_does_not_touch_the_real_state_home_unless_pointed_at_one(tmp_path, monkeypatch):
    """No default ever points at ~/.routemark or ~; only an explicit --runs-dir does."""
    fake_home = tmp_path / "not-the-real-home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    transcript = _write_transcript(tmp_path, NO_TOOL_LINE)
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--transcript", str(transcript),
         "--window-from", WINDOW_FROM, "--window-to", WINDOW_TO],
        capture_output=True, text=True, timeout=30,
        env={**__import__("os").environ, "HOME": str(fake_home)},
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert not (fake_home / ".routemark").exists()


# --- the overnight of 2026-10-02, track B1: the patterns the measure needs --------------------
#
# Fresh tokens are input, output and cache writes (the founder, 2026-09-21; `controller_usage`),
# cache reads beside them and never in the figure. What a turn's tool calls brought back is
# measured in characters from the transcript's own `tool_result` blocks, and said as
# approximate tokens (characters divided by four), never as a count.


def _turn(message_id, timestamp, *tools, input_tokens=0, output_tokens=0, cache_write_tokens=0,
          cache_read_tokens=0):
    """One assistant turn making `tools` (each `(name, input_dict)`), in order, with all four counters."""
    content = [{"type": "tool_use", "id": f"toolu_{message_id}_{i}", "name": name, "input": given}
               for i, (name, given) in enumerate(tools)]
    if not content:
        content = [{"type": "text", "text": "a summary for the user"}]
    return {
        "type": "assistant",
        "timestamp": timestamp,
        "message": {
            "id": message_id,
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cache_creation_input_tokens": cache_write_tokens,
                "cache_read_input_tokens": cache_read_tokens,
            },
            "content": content,
        },
    }


def _result(tool_use_id, timestamp, text):
    """The user line carrying one tool call's result, as Claude Code writes it."""
    return {
        "type": "user",
        "timestamp": timestamp,
        "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": tool_use_id, "content": text},
        ]},
    }


def _skill_text(timestamp, text):
    """The meta user line Claude Code adds after a Skill call: the skill file itself."""
    return {
        "type": "user",
        "timestamp": timestamp,
        "isMeta": True,
        "message": {"role": "user", "content": [{"type": "text", "text": text}]},
    }


def _bash(command):
    return ("Bash", {"command": command})


def _label_of(module, *tools):
    return module.classify([{"type": "tool_use", "name": name, "input": given} for name, given in tools], [])


def _rows_of(module, path, window=(WINDOW_FROM, WINDOW_TO), run_ids=()):
    turns = module.read_transcript(path)
    report = module.build_report(turns, module.resolve_window_from_times(*window), list(run_ids))
    return {row["activity"]: row for row in report["rows"]}, report


def test_fresh_is_input_output_and_cache_write_with_cache_reads_beside(tmp_path):
    module = _load_module()
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:41:00Z", _bash("git status"),
              input_tokens=3, output_tokens=100, cache_write_tokens=0, cache_read_tokens=5000),
        _turn("m2", "2026-09-20T18:42:00Z", _bash("git diff"),
              input_tokens=2, output_tokens=50, cache_write_tokens=700, cache_read_tokens=6000),
    )
    rows, report = _rows_of(module, transcript)
    # m2's cache write follows what m1 returned (both git), so the whole window is one row.
    assert rows["git"]["input"] == 5
    assert rows["git"]["fresh"] == 3 + 100 + 2 + 50 + 700
    assert rows["git"]["cache_read"] == 11000
    assert report["total_fresh"] == 855
    assert report["total_cache_read"] == 11000
    assert report["total_fresh"] == report["total_input"] + report["total_output"] + report["total_cache_write"]


def test_a_skill_call_is_read_a_skill_with_its_name():
    module = _load_module()
    assert _label_of(module, ("Skill", {"skill": "routemark-claude-code"})) == "read a skill (routemark-claude-code)"


@pytest.mark.parametrize("command, label", [
    ("routemark --help 2>&1 | head -60; routemark delegate --help", "--help read"),
    ("routemark merge --help | sed -n 1,40p", "--help read"),
    ("date -u && routemark --version 2>&1; ls", "routemark --version"),
    ("routemark skills install --yes", "skills install"),
    ("routemark wait --run R --wait-up-to 9m 2>&1 | tee w.out", "wait (on the run)"),
    ("routemark attribute --run R delegate --reason why", "attribute"),
    ("routemark abandon --run R", "abandon"),
    ("routemark runs 2>&1 | tail -10", "look at runs / console / launcher"),
    ("(routemark console --no-open > c.out 2>&1 &) ; sleep 3", "look at runs / console / launcher"),
    ("routemark launcher install", "look at runs / console / launcher"),
    ("S=/tmp/t1\ncat > $S/task.toml <<'EOF'\ntask = 'x'\nEOF", "write the contract and hidden checks"),
    ("cat > $S/hidden.sh <<'EOF'\nexit 0\nEOF", "write the contract and hidden checks"),
    ("printf '%s END task 1\\n' \"$T\" >> FIXES-LOG.md", "trial paperwork (its log and feedback files)"),
    ("cat >> TRIAL-FEEDBACK.md <<'EOF'\nnotes\nEOF", "trial paperwork (its log and feedback files)"),
    ("cat -n src/app.py | sed -n 1,80p", "read files (shell)"),
    ("cd /work/tutor/web && grep -n signOut src/*.tsx", "read files (shell)"),
    ("cd web && npm run test:e2e 2>&1 | tail", "run tests / server itself"),
    ("npx vitest run src/a.test.ts", "run tests / server itself"),
    ("firebase emulators:exec --only auth 'uv run pytest'", "run tests / server itself"),
    ("cat -n ~/.routemark/runs/R/run.json", "inspect the run / copy / logs"),
    ("ls ~/.routemark 2>/dev/null", "inspect the run / copy / logs"),
    ("cat > notes.txt <<'EOF'\nhello\nEOF", "other shell"),
])
def test_the_bash_patterns_the_measure_needs(command, label):
    module = _load_module()
    assert _label_of(module, _bash(command)) == label


def test_running_the_result_in_the_state_home_is_running_tests_not_inspecting_the_run():
    """A judged tree lives under the state home, so running its tests there names `.routemark`:
    running the result is review wherever it is run (measure.py's own rule, its difference 2)."""
    module = _load_module()
    command = "cd ~/.routemark/work/R.checks/export && ls -a backend | head; uv run pytest -q"
    assert _label_of(module, _bash(command)) == "run tests / server itself"


def test_the_work_a_command_does_first_decides_its_label():
    """One command that writes the contract and then runs `delegate` is contract work; the
    order of the patterns in the table does not decide it, the order in the command does."""
    module = _load_module()
    command = ("S=/tmp/t6; mkdir -p $S\ncat > $S/task.toml <<'EOF'\ntask = 'x'\nEOF\n"
               "routemark delegate --project /p --task $S/task.toml --estimate 20000")
    assert _label_of(module, _bash(command)) == "write the contract and hidden checks"
    assert _label_of(module, _bash("routemark merge --run R --finding 'see task.toml'")) == "merge"


def test_a_write_or_edit_of_the_contract_or_hidden_checks_is_contract_work():
    module = _load_module()
    assert _label_of(module, ("Write", {"file_path": "/tmp/s/tasks/task1.toml", "content": "x"})) == \
        "write the contract and hidden checks"
    assert _label_of(module, ("Write", {"file_path": "/tmp/s/tasks/task1-hidden.toml", "content": "x"})) == \
        "write the contract and hidden checks"
    assert _label_of(module, ("Edit", {"file_path": "/p/src/app.py"})) == "edit files"
    assert _label_of(module, ("Edit", {"file_path": "/p/TRIAL-LOG.md"})) == \
        "trial paperwork (its log and feedback files)"


def test_an_mcp_tool_is_looking_at_the_result():
    module = _load_module()
    assert _label_of(module, ("mcp__Claude_Browser__browser_batch", {"actions": []})) == \
        "look at the result (MCP tool)"


def test_the_cache_write_after_delegate_wait_or_judge_is_reading_what_it_printed(tmp_path):
    """The turn after a `delegate` takes in the judgement and the patch: that cache write is its
    own row, whatever the turn that ran `delegate` was labelled (here contract work first)."""
    module = _load_module()
    contract_then_delegate = ("cat > $S/task.toml <<'EOF'\ntask = 'x'\nEOF\n"
                              "routemark delegate --project /p --task $S/task.toml")
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:41:00Z", _bash(contract_then_delegate), output_tokens=3000),
        _turn("m2", "2026-09-20T18:45:00Z", _bash("routemark merge --run R --verdict pass"),
              output_tokens=400, cache_write_tokens=9000),
        _turn("m3", "2026-09-20T18:46:00Z", _bash("routemark wait --run R --wait-up-to 9m --help"),
              output_tokens=10, cache_write_tokens=600),
    )
    rows, report = _rows_of(module, transcript)
    assert rows["write the contract and hidden checks"]["output"] == 3000
    assert rows["write the contract and hidden checks"]["cache_write"] == 0
    assert rows["read what delegate / wait / judge printed"]["cache_write"] == 9000
    assert rows["read what delegate / wait / judge printed"]["turns"] == 0
    # A `--help` names the command but does not run it: m3's write follows m2 (merge).
    assert rows["merge"]["cache_write"] == 600
    assert report["total_cache_write"] == 9600


def test_reading_and_running_are_split_at_the_delegate_and_the_merge(tmp_path):
    """Before a delegate runs, reading the code is learning the task; from the delegate to the
    merge it is reviewing the result; after the merge it is before the next delegate again."""
    module = _load_module()
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:41:00Z", _bash("cat -n src/a.py"), output_tokens=11),
        _turn("m2", "2026-09-20T18:42:00Z", _bash("routemark delegate --project /p --task t.txt"), output_tokens=5),
        _turn("m3", "2026-09-20T18:43:00Z", ("Read", {"file_path": "/p/src/a.py"}), output_tokens=13),
        _turn("m4", "2026-09-20T18:44:00Z", _bash("npm run test"), output_tokens=17),
        _turn("m5", "2026-09-20T18:45:00Z", _bash("routemark merge --run R --verdict pass"), output_tokens=7),
        _turn("m6", "2026-09-20T18:46:00Z", _bash("grep -n x src/b.py"), output_tokens=19),
    )
    rows, _ = _rows_of(module, transcript)
    assert rows["read files (shell) [before the delegate]"]["output"] == 11 + 19
    assert rows["read files [delegate to merge]"]["output"] == 13
    assert rows["run tests / server itself [delegate to merge]"]["output"] == 17
    assert rows["delegate (start an attempt)"]["output"] == 5
    assert rows["merge"]["output"] == 7


def test_what_each_tool_call_brought_back_is_measured_and_a_skill_counts_its_file(tmp_path):
    module = _load_module()
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:41:00Z", ("Skill", {"skill": "routemark"}), output_tokens=20),
        _result("toolu_m1_0", "2026-09-20T18:41:01Z", "Launching skill: routemark"),
        _skill_text("2026-09-20T18:41:01Z", "Base directory for this skill: /x\n\n" + "y" * 400),
        _turn("m2", "2026-09-20T18:42:00Z",
              _bash("routemark delegate --help"), _bash("routemark delegate --project /p --task t.txt"),
              output_tokens=30, cache_write_tokens=500),
        _result("toolu_m2_0", "2026-09-20T18:42:01Z", "h" * 800),
        _result("toolu_m2_1", "2026-09-20T18:45:00Z", "j" * 4000),
        _turn("m3", "2026-09-20T18:46:00Z", output_tokens=40, cache_write_tokens=1200),
    )
    turns = module.read_transcript(transcript)
    report = module.build_report(turns, module.resolve_window_from_times(WINDOW_FROM, WINDOW_TO), [])
    calls = {row["activity"]: row for row in report["calls"]}
    skill_chars = len("Launching skill: routemark") + len("Base directory for this skill: /x\n\n") + 400
    assert calls["read a skill (routemark)"]["chars"] == skill_chars
    assert calls["read a skill (routemark)"]["approx_tokens"] == skill_chars // 4
    assert calls["--help read"]["chars"] == 800
    assert calls["--help read"]["calls"] == 1
    # A call is listed by what it RETURNED: the delegate call brought back the judgement.
    assert calls["read what delegate / wait / judge printed"]["chars"] == 4000
    # A turn that ran several tools hands its next cache write to the judgement when any of them
    # ran delegate, wait or judge (that output is the large one).
    rows = {row["activity"]: row for row in report["rows"]}
    assert rows["read what delegate / wait / judge printed"]["cache_write"] == 1200


def test_the_turn_listing_names_each_turn_by_time_id_and_tool_never_its_command(tmp_path):
    module = _load_module()
    secret_looking = "export TOKEN=placeholder-not-a-real-value && do-something"
    transcript = _write_transcript(
        tmp_path,
        _turn("msg_mystery", "2026-09-20T18:41:00Z", ("SomeFutureTool", {"x": secret_looking}), output_tokens=7),
        _turn("msg_shell", "2026-09-20T18:42:00Z", _bash(secret_looking), output_tokens=9),
    )
    turns = module.read_transcript(transcript)
    report = module.build_report(turns, module.resolve_window_from_times(WINDOW_FROM, WINDOW_TO), [])
    listing = module.format_turns(report)
    assert "msg_mystery" in listing and "SomeFutureTool" in listing and "UNCLASSIFIED" in listing
    assert "msg_shell" in listing and "Bash" in listing
    assert "placeholder-not-a-real-value" not in listing, "a command's text is never printed"
    assert "TOKEN" not in listing


@pytest.mark.parametrize("command, label", [
    # The word in a log line is not a command: only `routemark` where a command starts is one.
    ("T=$(date -u) && printf '%s END task 1 arm routemark landed yes\\n' \"$T\" >> FIXES-LOG.md",
     "trial paperwork (its log and feedback files)"),
    # A heredoc's body is data: a line in it that starts with `routemark` runs nothing.
    ("cat >> FIXES-FEEDBACK.md <<'EOF'\nroutemark delegate printed the patch\nEOF",
     "trial paperwork (its log and feedback files)"),
    # Reading an earlier run's checks is looking into the state home, not writing a contract.
    ("cd ~/.routemark/runs && cat R/launch.json | head -30; cat R/hidden.toml", "inspect the run / copy / logs"),
    # Dry-running or loading the contract or checks is contract work.
    ("S=/tmp/t2; cd /p\nsh $S/hidden.sh; echo \"exit $?\"", "write the contract and hidden checks"),
    ("python3 -c \"import tomllib;d=tomllib.load(open('$S/task.toml','rb'))\"", "write the contract and hidden checks"),
    # Reading a trial's own files is reading, not the trial's paperwork.
    ("cat routemark.toml; cat TRIAL-FEEDBACK.md | head -150", "read files (shell)"),
    ("(routemark console --no-open > c.out 2>&1 &)", "look at runs / console / launcher"),
    (".venv/bin/routemark report --json", "report"),
])
def test_only_what_runs_or_writes_decides_a_label(command, label):
    module = _load_module()
    assert _label_of(module, _bash(command)) == label


def test_a_word_in_a_log_line_never_returns_a_judgement(tmp_path):
    """The cache write after a turn whose log line merely MENTIONS `routemark wait` follows that
    turn's own label, not the judgement row: nothing ran `wait`."""
    module = _load_module()
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:41:00Z",
              _bash("printf '%s END task 3, one 9m wait + routemark wait\\n' \"$T\" >> FIXES-LOG.md"),
              output_tokens=10),
        _turn("m2", "2026-09-20T18:42:00Z", _bash("git status"), output_tokens=5, cache_write_tokens=300),
    )
    rows, _ = _rows_of(module, transcript)
    assert rows["trial paperwork (its log and feedback files)"]["cache_write"] == 300
    assert "read what delegate / wait / judge printed" not in rows


def test_a_window_from_run_records_runs_to_the_end_of_its_last_second(tmp_path):
    """A run records its window to the whole second, and the merge turn that closed it is
    stamped later in that same second: Routemark's own reading counts it
    (`measure._to_the_end_of_its_second`), and so does this one."""
    module = _load_module()
    runs_dir = tmp_path / "runs"
    (runs_dir / "run-a").mkdir(parents=True)
    (runs_dir / "run-a" / "run.json").write_text(json.dumps(
        {"cost": {"window": {"from": "2026-09-20T18:40:00+00:00", "to": "2026-09-20T18:44:00+00:00"}}}
    ))
    window = module.resolve_window_from_run_ids(runs_dir, ["run-a"])
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:44:00.159Z", _bash("routemark merge --run run-a --verdict pass"),
              output_tokens=42),
    )
    report = module.build_report(module.read_transcript(transcript), window, [])
    assert report["total_output"] == 42


def test_looking_into_the_state_home_is_split_at_the_delegate_too(tmp_path):
    """Before a delegate, looking into the state home is reading earlier runs; from the delegate
    to the merge it is looking at THIS run's copy and logs, which is reviewing its result."""
    module = _load_module()
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:41:00Z", _bash("cat ~/.routemark/runs/OLD/run.json"), output_tokens=11),
        _turn("m2", "2026-09-20T18:42:00Z", _bash("routemark delegate --project /p --task t.txt"), output_tokens=5),
        _turn("m3", "2026-09-20T18:43:00Z", _bash("cat ~/.routemark/work/R.judged/src/a.py"), output_tokens=13),
    )
    rows, _ = _rows_of(module, transcript)
    assert rows["inspect the run / copy / logs [before the delegate]"]["output"] == 11
    assert rows["inspect the run / copy / logs [delegate to merge]"]["output"] == 13


def test_a_cache_write_after_a_gap_of_over_an_hour_is_its_own_row(tmp_path):
    """The prompt cache had expired: the first call after the gap re-writes the whole context.
    That is not what the turn before returned, so it is never filed under the turn before."""
    module = _load_module()
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T08:00:00Z", output_tokens=10),
        _turn("m2", "2026-09-20T09:00:01Z", _bash("git status"), output_tokens=5, cache_write_tokens=125125),
        _turn("m3", "2026-09-20T09:59:00Z", _bash("git diff"), output_tokens=5, cache_write_tokens=300),
    )
    rows, report = _rows_of(module, transcript, window=("2026-09-20T07:00:00Z", "2026-09-20T11:00:00Z"))
    assert rows["cache re-written after a gap of over an hour"]["cache_write"] == 125125
    assert rows["talk to the user / think (no tool)"]["cache_write"] == 0
    assert rows["git"]["cache_write"] == 300, "a gap under an hour is an ordinary write"
    assert report["total_cache_write"] == 125425


def test_cli_prints_the_turn_listing_and_the_calls_table_when_asked(tmp_path):
    transcript = _write_transcript(
        tmp_path,
        _turn("m1", "2026-09-20T18:41:00Z", ("Skill", {"skill": "routemark"}), output_tokens=20),
        _result("toolu_m1_0", "2026-09-20T18:41:01Z", "Launching skill: routemark"),
        OUTSIDE_LINE,
    )
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--transcript", str(transcript),
         "--window-from", WINDOW_FROM, "--window-to", WINDOW_TO, "--turns", "--calls"],
        capture_output=True, text=True, timeout=30,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "fresh" in done.stdout and "cache_read" in done.stdout
    assert "m1" in done.stdout and "read a skill (routemark)" in done.stdout
    assert "approx" in done.stdout.lower()
    assert "msg_outside" not in done.stdout, "a turn outside the window is never listed"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
