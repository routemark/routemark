"""guarantee_mutations.py itself: --list, --only, and restoring on a signal.

Never runs against the real tree: every mutation here targets a throwaway
copy of one file, made in tmp_path and pointed to by monkeypatching the
tool's own REPO constant.
"""

from __future__ import annotations

import os
import signal
import sys

import pytest

import guarantee_mutations as gm


@pytest.fixture
def throwaway(tmp_path, monkeypatch):
    """A tiny fake repository holding one file the tool can safely mutate."""
    target = tmp_path / "thing.py"
    target.write_text("VALUE = 'before'\n")
    monkeypatch.setattr(gm, "REPO", tmp_path)
    return target


def test_list_prints_the_rows_and_runs_nothing(monkeypatch, capsys):
    def must_not_run(*_args, **_kwargs):
        raise AssertionError("--list must not invoke pytest")

    monkeypatch.setattr(gm, "_pytest", must_not_run)
    assert gm.main(["--list"]) == 0
    said = capsys.readouterr().out
    assert str(len(gm.MUTATIONS)) in said
    for mutation in gm.MUTATIONS:
        assert mutation.test.split("::")[-1] in said


def test_only_runs_a_single_named_row(throwaway, monkeypatch):
    calls = []

    def one_mutation_only(test, edits):
        calls.append(test)
        return True, "ok"

    class _Passed:
        returncode = 0
        stdout = "1 passed"
        stderr = ""

    fake_rows = [
        gm.Mutation("first::test_a", "breaks a", "ok", [("thing.py", "before", "after-a")]),
        gm.Mutation("second::test_b", "breaks b", "ok", [("thing.py", "before", "after-b")]),
    ]
    monkeypatch.setattr(gm, "MUTATIONS", fake_rows)
    monkeypatch.setattr(gm, "_check_every_guarantee_has_a_row", lambda: [])
    monkeypatch.setattr(gm, "run", one_mutation_only)
    monkeypatch.setattr(gm, "_pytest", lambda test: _Passed())

    gm.main(["--only", "second::test_b"])

    assert calls == ["second::test_b"]


def test_a_sigterm_mid_mutation_restores_the_file(throwaway, monkeypatch):
    original = throwaway.read_text()

    def interrupted(_test):
        # The mutation is already written to disk at this point. A signal
        # arrives from outside while pytest would still be running.
        os.kill(os.getpid(), signal.SIGTERM)
        raise AssertionError("execution should not reach here: the handler must exit first")

    monkeypatch.setattr(gm, "_pytest", interrupted)
    gm._install_signal_handlers()
    try:
        with pytest.raises(SystemExit):
            gm.run("some::test", [("thing.py", "before", "after")])
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
    assert throwaway.read_text() == original


def test_a_sigint_mid_mutation_restores_the_file(throwaway, monkeypatch):
    original = throwaway.read_text()

    def interrupted(_test):
        os.kill(os.getpid(), signal.SIGINT)
        raise AssertionError("execution should not reach here: the handler must exit first")

    monkeypatch.setattr(gm, "_pytest", interrupted)
    gm._install_signal_handlers()
    try:
        with pytest.raises(SystemExit):
            gm.run("some::test", [("thing.py", "before", "after")])
    finally:
        signal.signal(signal.SIGINT, signal.default_int_handler)
    assert throwaway.read_text() == original


def test_the_handlers_restored_early_row_also_counts_the_timeout_as_caught():
    """The one noted survivor: on a loaded machine this mutation can make the

    guarded test time out instead of failing on the assertion its own row
    names. Both are the same mechanism failing -- `delegate` not carrying a
    stop through -- so the row's `expect` must accept either. This does not
    depend on reproducing the timeout for real: `_verdict_on` is given the
    exact wording the test's own `except subprocess.TimeoutExpired` branch
    raises, and the row must call that CAUGHT.
    """
    mutation = next(
        row for row in gm.MUTATIONS
        if row.test.endswith("::test_a_stop_reaches_a_delegate_that_outlived_its_harness")
        and "handlers are put back" in row.what)
    timeout_message = (
        "E       AssertionError: `routemark delegate` never returned: the stop did not "
        "reach what the harness left holding its streams open")
    how, _ = gm._verdict_on(mutation, passed=False, output=timeout_message)
    assert how == gm.CAUGHT
