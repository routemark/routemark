"""The record block of the starting advice (`scripts/advice_record.py`; DECIDE-2, ROU-221).

The founder's decision, 2026-12-09: the advice's own evidence is "your two Macs' records, said with their
counts". The tool reads the `track_record` of each machine's `routemark report --json` and prints the block that
goes into `RECOMMENDATIONS.md`, and nothing else.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import credentials

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "scripts" / "advice_record.py"
BUILD = REPO / "scripts" / "build_and_verify_package.py"
A_PROJECT = "/Users/someone/work/sams-shop"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _row(harness, provider, model, tasks, merged, effort=None):
    return {"harness": harness, "provider": provider, "model": model, "effort": effort,
            "tasks": tasks, "merged": merged, "abandoned": tasks - merged, "set_aside": 0, "in_flight": 0,
            "attempts": tasks * 2, "failed": 0, "sent_back": 0, "too_few_to_compare": tasks < 3,
            "by_kind": [{"kind": "Sam's checkout page", "tasks": tasks}]}


def _document(rows, changed_partway=0, under=3):
    return {"person": "Sam", "project": A_PROJECT,
            "projects": [{"project": A_PROJECT, "name": "sams-shop"}],
            "track_record": {"by_delegate": rows, "left_out": {"changed_partway": changed_partway,
                                                               "without_names": 0},
                             "too_few_under": under, "basis": "the counts"}}


def _write(tmp_path, name, document):
    path = tmp_path / name
    path.write_text(document if isinstance(document, str) else json.dumps(document))
    return path


def _run(*paths, day="2026-12-09", release="0.1.4"):
    # This checkout's tool, with this checkout's `routemark` package: the environment is passed on, PYTHONPATH too.
    return subprocess.run([sys.executable, str(TOOL), "--day", day, "--release", release, *map(str, paths)],
                          capture_output=True, text=True, env=dict(os.environ), cwd=REPO)


def _table_rows(out):
    return [line for line in out.split("\n") if line.startswith("| ") and "Harness" not in line]


@pytest.fixture
def two(tmp_path):
    first = _write(tmp_path, "first.json", _document([
        _row("opencode", "ollama-cloud", "glm-5.3", 2, 2),
        _row("opencode", "moonshot", "kimi-k3", 1, 1),
        _row("pi", "openrouter", "some-model", 4, 3),
    ], changed_partway=1))
    second = _write(tmp_path, "second.json", _document([
        _row("opencode", "ollama-cloud", "glm-5.3", 2, 1),
        _row("pi", "openrouter", "other-model", 1, 1),
        _row("codex", "openai", "a-model", 0, 0),
    ], changed_partway=2))
    return first, second


def test_the_tool_runs_from_this_checkout():
    assert TOOL.is_file()


def test_two_documents_are_added_and_the_block_has_its_fixed_shape(two):
    done = _run(*two)
    assert done.returncode == 0, done.stderr
    lines = done.stdout.strip().split("\n")
    assert lines[0] == "Record read on 2026-12-09 for release 0.1.4."
    assert lines[2] == "| Harness | Provider | Model | Tasks | Merged |"
    assert lines[3] == "|---|---|---|---|---|"
    assert "| opencode | ollama-cloud | glm-5.3 | 4 | 3 |" in lines


def test_the_block_is_the_same_with_the_documents_in_the_other_order(two):
    assert _run(*two).stdout == _run(*reversed(two)).stdout


def test_a_row_under_the_threshold_is_left_out_and_counted(two):
    out = _run(*two).stdout
    assert "kimi-k3" not in out and "a-model" not in out and "other-model" not in out
    assert ("Not in the table: 3 more combinations with fewer than 3 tasks each, 2 tasks between them, and 3 "
            "tasks that changed harness, provider, model or effort level partway and are in no row.") in out


def test_the_same_three_names_at_two_effort_levels_are_one_row(tmp_path):
    first = _write(tmp_path, "a.json", _document([_row("pi", "openrouter", "some-model", 2, 2, effort="high"),
                                                  _row("pi", "openrouter", "some-model", 2, 1, effort="low")]))
    done = _run(first)
    assert done.returncode == 0, done.stderr
    assert _table_rows(done.stdout) == ["| pi | openrouter | some-model | 4 | 3 |"]
    assert "effort:" not in done.stdout
    second = _write(tmp_path, "b.json", _document([_row("pi", "openrouter", "some-model", 2, 2, effort="medium")]))
    assert _table_rows(_run(first, second).stdout) == ["| pi | openrouter | some-model | 6 | 5 |"]


def test_rows_are_in_alphabetical_order_never_by_a_count(tmp_path):
    doc = _write(tmp_path, "one.json", _document([
        _row("pi", "b", "m", 9, 9), _row("opencode", "z", "m", 3, 0), _row("opencode", "a", "m", 5, 1)]))
    rows = _table_rows(_run(doc).stdout)
    assert [row.split(" | ")[:2] for row in rows] == [["| opencode", "a"], ["| opencode", "z"], ["| pi", "b"]]


def test_every_row_holds_two_counts_and_no_attempts(two):
    out = _run(*two).stdout
    assert "ttempt" not in out
    for row in _table_rows(out):
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        assert len(cells) == 5 and all(re.fullmatch(r"\d+", cell) for cell in cells[3:]), row


def test_a_project_path_or_name_never_reaches_the_output(two):
    done = _run(*two)
    for private in (A_PROJECT, "someone", "sams-shop", "Sam", "checkout page"):
        assert private not in done.stdout + done.stderr, private


def test_one_singular_combination_and_task_are_said_in_the_singular(tmp_path):
    doc = _write(tmp_path, "one.json", _document([_row("opencode", "p", "m", 1, 1),
                                                  _row("opencode", "p", "n", 3, 3)], changed_partway=1))
    assert ("Not in the table: 1 more combination with fewer than 3 tasks each, 1 task between them, and 1 task "
            "that changed harness, provider, model or effort level partway and is in no row.") in _run(doc).stdout


@pytest.mark.parametrize("document, said", [
    ("{not json", "does not parse as JSON"),
    ({"projects": []}, "has no track_record"),
    ({"track_record": {"by_delegate": "rows"}}, "not the shape"),
])
def test_a_document_that_cannot_be_read_is_refused_in_a_plain_sentence(tmp_path, document, said):
    done = _run(_write(tmp_path, "bad.json", document))
    assert done.returncode != 0
    assert done.stdout == ""
    assert said in done.stderr, done.stderr
    assert "Traceback" not in done.stderr


def test_documents_that_disagree_on_too_few_under_are_refused(tmp_path):
    first = _write(tmp_path, "a.json", _document([_row("opencode", "p", "m", 3, 3)], under=3))
    second = _write(tmp_path, "b.json", _document([_row("opencode", "p", "m", 3, 3)], under=5))
    done = _run(first, second)
    assert done.returncode != 0 and done.stdout == ""
    assert "disagree on how few tasks are too few to compare (3 and 5)" in done.stderr


@pytest.mark.parametrize("model", [
    A_PROJECT, "~/work/sams-shop", "models/Users/someone", "a|b", "two\nlines",
    "![x](http://a/b)", "[x](http://a/b)", "a model", "a`b", "a*b", "a[b", "a]b",
])
def test_a_name_that_is_not_of_the_narrow_shape_is_refused(tmp_path, model):
    doc = _write(tmp_path, "a.json", _document([_row("opencode", "p", model, 3, 3)]))
    done = _run(doc)
    assert done.returncode != 0 and done.stdout == "", done.stdout
    assert "has a row whose model is not a plain name, so nothing was printed." in done.stderr, done.stderr
    assert model not in done.stderr


def test_a_name_the_credential_remover_would_change_is_refused_and_never_said(tmp_path):
    stand_in = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # synthetic, built here, so no literal sits in the repository
    assert credentials.redact(stand_in) != stand_in
    tool = _load("advice_record", TOOL)
    assert tool.NAME.fullmatch(stand_in), "the stand-in is of the narrow shape: only the remover refuses it"
    doc = _write(tmp_path, "a.json", _document([_row("opencode", "p", stand_in, 3, 3)]))
    done = _run(doc)
    assert done.returncode != 0
    assert done.stdout == "", done.stdout
    assert "has a row whose model is not a plain name, so nothing was printed." in done.stderr, done.stderr
    assert stand_in not in done.stdout + done.stderr


def test_a_model_name_with_a_slash_or_a_tilde_is_a_name(tmp_path):
    doc = _write(tmp_path, "a.json", _document([_row("pi", "openrouter", "~maker/a-model-latest", 3, 3)]))
    assert "| pi | openrouter | ~maker/a-model-latest | 3 | 3 |" in _run(doc).stdout


@pytest.mark.parametrize("day, release", [("09-12-2026", "0.1.4"), ("2026-12-09", "next release")])
def test_a_day_or_release_of_the_wrong_shape_is_refused(two, day, release):
    done = _run(*two, day=day, release=release)
    assert done.returncode != 0 and done.stdout == ""


def test_a_pre_release_is_taken_and_the_builds_check_reads_its_line(two):
    done = _run(*two, release="0.2.0b1")
    assert done.returncode == 0, done.stderr
    build = _load("build_and_verify_package", BUILD)
    assert build.ADVICE_RECORD_LINE.findall(done.stdout) == [("2026-12-09", "0.2.0b1")]
    assert build.advice_record_out_of_date(done.stdout, "0.2.0b1", "2026-12-10") is None
    tool = _load("advice_record", TOOL)
    assert tool.RELEASE.pattern == build.ADVICE_RECORD_LINE.pattern.split("release (", 1)[1].split(")", 1)[0]
