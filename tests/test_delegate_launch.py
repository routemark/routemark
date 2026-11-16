"""DELEG-2, found by the first real delegation (2026-09-19): a harness must be STARTED in the copy in
every sense a harness may look at.

`subprocess.run(cwd=copy)` changes the process's directory but leaves the inherited `PWD` variable
saying where the user was. The real OpenCode believed `PWD` and edited the user's real repository;
the private copy was untouched. A shell-script fake cannot show this, because a shell quietly
corrects `PWD` when it starts, so this test looks at what the harness is actually given.
"""

from __future__ import annotations

import subprocess

from routemark import delegate
from test_delegate import contract, go, log_of, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)


def test_the_harness_is_told_it_is_in_the_copy_not_where_the_user_was(ready, monkeypatch):
    machine, repo = ready
    monkeypatch.setenv("PWD", str(repo))      # where the user ran `routemark delegate` from
    monkeypatch.setenv("OLDPWD", str(repo))
    launches = []
    started = subprocess.Popen

    def watching(argv, **kwargs):
        if isinstance(argv, list) and len(argv) > 1 and argv[1] == "run":
            launches.append(kwargs)
        return started(argv, **kwargs)

    # The harness is started with Popen now, because what it says is read as it
    # arrives rather than captured at exit (OBS-1). What it is TOLD is the same
    # question, asked of the same call.
    monkeypatch.setattr(delegate.subprocess, "Popen", watching)
    account, _ = go(ready)
    (launch,) = launches
    assert str(launch["cwd"]) == account["copy"]
    env = launch.get("env") or {}
    assert env.get("PWD") == account["copy"], "the harness inherited the user's PWD, not the copy's"
    assert str(repo) not in (env.get("OLDPWD") or ""), "the harness was told where the real repository is"


# --- Finding N (pilot 2): the task is not on the harness's command line ------


def _what_the_harness_was_given(machine) -> str:
    """Everything the fake logged after its `task=` marker: what arrived on standard input.

    `task=` is the last field the fake writes for a launch, so this is the
    whole of it however many lines it runs to.
    """
    log = log_of(machine)
    assert "task=" in log, "the fake logged no task: nothing reached it on standard input"
    return log.split("task=", 1)[1]


def test_the_task_reaches_the_harness_on_standard_input_not_on_its_command_line(ready):
    """Finding N, pilot 2, both halves of it.

    The whole contract sat on `opencode.exe`'s command line. Every user of the
    machine could read it through `ps`; and a `pkill -f` matching any phrase of
    it, run from outside the harness's own process tree, ended the harness with
    exit -15 and nothing said. This contract's acceptance line is the one that
    did it: `pkill -f "uvicorn streaks"` matches `uv run uvicorn streaks.main:app`.
    """
    machine, _ = ready
    phrase = "uv run uvicorn streaks.main:app"
    go(ready, task=contract(machine, f'task = "Write a greeting."\nacceptance = ["{phrase}"]\n'))
    argv_lines = [line for line in log_of(machine).splitlines() if line.startswith("args=")]
    assert argv_lines, "the fake logged no launch"
    for line in argv_lines:
        for word in ("uvicorn streaks", "Write a greeting"):
            assert word not in line, f"{word!r} is on the harness's command line: {line}"
    assert phrase in _what_the_harness_was_given(machine)


def test_a_task_bigger_than_the_pipe_arrives_whole(ready):
    """A pipe holds about 64 kB, and a real contract is easily that big.

    The harness does not read its standard input until it has started, so a
    naive write from the one thread that then goes on to drain the harness's
    output deadlocks both sides: Routemark waiting for the pipe to drain, the
    harness waiting for the output Routemark is not yet reading.
    """
    machine, _ = ready
    padding = "x" * 70000
    go(ready, task=contract(machine, f'task = "START {padding} END"\n'))
    assert f"START {padding} END" in _what_the_harness_was_given(machine)


def test_a_harness_that_takes_nothing_on_standard_input_still_gets_none_of_it(ready, monkeypatch):
    """SETUP-3: an adapter says so by handing back no text, and does not pay for this.

    Feeding a harness that reads nothing would leave Routemark holding a pipe
    nobody drains. The one that takes nothing keeps what it had: `/dev/null`.
    """
    from routemark.harnesses import opencode

    machine, _ = ready
    takes_the_task = opencode.command
    monkeypatch.setattr(opencode, "command",
                        lambda *args, **kwargs: (takes_the_task(*args, **kwargs)[0], None))
    launches = []
    started = subprocess.Popen

    def watching(argv, **kwargs):
        if isinstance(argv, list) and len(argv) > 1 and argv[1] == "run":
            launches.append(kwargs)
        return started(argv, **kwargs)

    monkeypatch.setattr(delegate.subprocess, "Popen", watching)
    go(ready)
    (launch,) = launches
    assert launch["stdin"] == subprocess.DEVNULL
    assert "task=\n" in log_of(machine), "the harness was fed something it never asked for"
