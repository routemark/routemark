"""Adversarial review of Track M of the who-concludes round (work/wc-habits).

Each test here FAILS on the track's head and says in its docstring what it
shows. None is a charter test: the SAFE-4 ones are candidates for
`tests/guarantees/` only if the coordinator takes the finding.

Values are built from pieces so no credential-shaped literal sits in the
repository.
"""

from __future__ import annotations

import json

import pytest

from routemark import credentials, measure, report, state
from test_controller_never_guessed import BEFORE, END, START, a_claude_code_session, a_codex_session
from test_delegate import go, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

KEY = "Qm7vX2pL" + "9zR4tW8k" + "Hy3N"  # no prefix another rule knows: only the assignment rule can find it
WITNESS = "THE-DELEGATE-SAID-THIS"


# --- SAFE-4: the remover, for a value inside a string a harness wrote as JSON ------------------


def test_a_key_the_model_wrote_between_escaped_quotes_is_removed_from_the_harness_line():
    """The track's fix handles ONE level of escaping. A model that writes an escaped quote
    itself -- a shell line `bash -c "export PASSWORD=\\"<key>\\""`, a JS or Python string
    literal, a JSON value written by hand -- reaches the harness's JSON line as `\\\\\\"`
    (an escaped backslash, then an escaped quote). The rule reads the escaped backslash as
    the whole value (`\\\\`, too short to be a secret) and keeps the key whole."""
    said = 'bash -c "export PASSWORD=\\"' + KEY + '\\""'  # what the model wrote, as it wrote it
    line = json.dumps({"type": "text", "part": {"text": said}})  # as the harness reports it

    kept = credentials.redact(line)

    assert KEY not in credentials.redact(said), "the rule does not find it even undecoded"
    assert KEY not in kept, f"a key between escaped quotes survives in the harness's line: {kept}"
    json.loads(kept)


def test_the_kept_log_holds_no_key_the_model_wrote_between_escaped_quotes(ready):
    """The same, end to end: the fake writes its last words into a JSON string as given, so
    they are given as the harness would write `PASSWORD=\\"<key>\\"` -- `\\\\\\"` on the line.
    The kept `output.log` is redacted line by line as the harness wrote it, and the run's
    `run.json` takes its message off that already-redacted log, so the key is in both.
    (`progress` prints it redacted again, decoded, so what is PRINTED is clean.)"""
    machine, repo_path = ready
    said_on_the_line = 'export PASSWORD=\\\\\\"' + KEY + '\\\\\\" and ' + WITNESS
    (machine / "bin" / "fake.conf").write_text(f"version=999.0.0\nfinal={said_on_the_line}\n")

    account, _ = go(ready)

    home = state.open_home()
    kept = "".join(path.read_text(errors="replace") for path in sorted(home.rglob("*"))
                   if path.is_file())
    assert account["run"] in kept and WITNESS in kept, "nothing kept was looked at"
    where = [str(path.relative_to(home)) for path in home.rglob("*")
             if path.is_file() and KEY in path.read_text(errors="replace")]
    assert not where, f"the key is kept under the state home in {where}"


@pytest.mark.parametrize("said", [
    '{"password": "%s"}',             # JSON, as a model prints a config
    '{"api_key": "%s", "a": 1}',
    "{'password': '%s'}",             # a Python dict
    'config = {"secret": "%s"}',
])
def test_a_key_whose_name_is_quoted_is_found(said):
    """PRE-EXISTING, not made by this track, but it is the brief's 'a key split by an
    escape': the rule wants `name[:=]` with nothing between, so the closing quote of a
    quoted NAME (`"password": ...`, and in a harness's line `\\"password\\": ...`) hid the
    value. Fixed for what a harness SAID: `scan_text` (the harness's output) and `redact`
    (the kept log). The files of a result are the test below."""
    text = said % KEY
    line = json.dumps({"type": "text", "part": {"text": text}})

    assert credentials.scan_text(text), f"no hit in a file holding {text!r}"
    assert KEY not in credentials.redact(line), "kept whole in the harness's line"


@pytest.mark.parametrize("said", [
    '{"password": "%s"}',
    "{'api_key': '%s'}",
])
def test_a_key_whose_name_is_quoted_is_found_in_a_file_of_the_result(tmp_path, said):
    """The merge half of the same gap: `scan`, which reads the files that can merge, wanted
    `name[:=]` with nothing between, so a delegate that wrote a JSON config holding a
    random-looking secret brought it in without a finding. Fixed by the founder's answer C
    (2026-09-24): a quoted name beside a quoted value, either quote (Codex's C2)."""
    (tmp_path / "config.json").write_text(said % KEY + "\n")

    found = credentials.scan(tmp_path)

    assert found["hits"], f"no hit in a file of the result holding {said % KEY!r}"


# --- The Controller's cost is never guessed ----------------------------------------------------


@pytest.mark.xfail(strict=True, reason=(
    "who-concludes Track M review, P3, awaiting the coordinator: with no session spending, the name on a nought is still the newest file's"))
def test_the_controller_named_on_a_nought_is_not_picked_by_file_time(machine, monkeypatch):
    """When no session spent in the window, the fallback takes the session written LAST, from
    either Controller, and records its name on the cost: `max(found, key=at)`. That is the
    'newest session file' rule decision A retired. The run was told nothing."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    project_root = machine / "project"
    project_root.mkdir()
    a_codex_session(machine, project_root, before=100, after=100)  # spent nothing inside
    a_claude_code_session(machine, project_root, [(BEFORE, 5)])     # nor this; written last

    part = measure._controller(project_root, START.isoformat(), END.isoformat())

    assert part["name"] is None, f"a Controller was named by which file was written last: {part}"


@pytest.mark.xfail(strict=True, reason=(
    "who-concludes Track M review, P3, awaiting the coordinator: a --controller name outside CONTROLLERS reads every Controller"))
def test_a_run_that_said_its_controller_in_other_words_is_not_charged_another_controllers_session(
        machine, monkeypatch):
    """`--controller` is free text (the skill says 'e.g. claude-code or codex'). A Controller
    that says `claude` is not a key of CONTROLLERS, so `_who_drove` reads EVERY Controller and
    charges the one session that spent -- here a Codex session in another window. The run's
    record then says 'claude' and its cost is Codex's."""
    monkeypatch.delenv("CODEX_HOME", raising=False)
    project_root = machine / "project"
    project_root.mkdir()
    a_codex_session(machine, project_root, before=0, after=350)

    part = measure._controller(project_root, START.isoformat(), END.isoformat(), "claude")

    assert part["name"] != "codex" and part["tokens"] is None, \
        f"a run that said 'claude' was charged a Codex session: {part}"


# --- Reasoning in the figure, and the words beside it -------------------------------------------


APART = {"input": 100, "output": 200, "reasoning": 80, "cache": {"read": 300, "write": 0},
         "total": 680}                                    # Kimi's shape: reasoning apart
INSIDE_OUTPUT = {"input": 50, "output": 100, "reasoning": 40, "cache": {"read": 0, "write": 0},
                 "total": 150}                            # reasoning inside output


def _merged(usage) -> dict:
    return {"status": "merged", "account": {"cost": {"delegate": {"usage": usage}, "notes": []}}}


@pytest.mark.xfail(strict=True, reason=(
    "who-concludes Track M review, P3, awaiting the coordinator: a total over mixed harnesses asks the sum whether reasoning is apart"))
def test_the_reports_merged_total_does_not_say_reasoning_is_left_out_when_it_is_in():
    """Per task the figure is right: 380 + 150. The report sums the tasks' usage and asks
    `_reasoning_apart` of the SUM, which a mix cannot answer, so its words say the reasoning
    'is not in the figure' beside a figure that holds the first task's 80."""
    totals = report._totals_of([_merged(APART), _merged(INSIDE_OUTPUT)], "merged")
    assert totals["tokens_moved_to_delegate"] == 380 + 150

    said = " ".join(report._said_merged_totals(totals))

    assert "not in the figure" not in said, \
        f"the report says reasoning is out of a figure that counts 80 of it: {said}"


def test_the_reports_merged_total_names_reasoning_when_the_figure_counts_it():
    """One Kimi task: the figure is input + output + reasoning (380), the reasoning is taken
    out of what is said beside it, and the report's own sentence still says 'input and
    output' (report.py ~887). The 80 tokens are in the number and in no word."""
    totals = report._totals_of([_merged(APART)], "merged")
    assert totals["tokens_moved_to_delegate"] == 380

    said = " ".join(report._said_merged_totals(totals))

    assert "reasoning" in said, f"the figure counts reasoning and the sentence never says so: {said}"
