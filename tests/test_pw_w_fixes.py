"""Track W's fix round of the paperwork round: reviewer findings against `routemark wait`.

Each test names the finding it closes. `test_launcher` and `test_pw_w_wait` hold the fixtures and
helpers this file reuses (`short`, `RUN`, `_a_run`, `_plant`, `WITHIN`, `_until`).
"""

from __future__ import annotations

import signal
import subprocess
import sys
import time
from pathlib import Path

from routemark import cli

from test_launcher import WITHIN, _until  # noqa: F401  (fixture used by `short`, imported for `_until`)
from test_pw_w_wait import RUN, _a_run, _plant, short  # noqa: F401  (fixture and helpers)


# --- Finding 1: `routemark wait`'s own signal handling has no test ------------------------------


def _an_alive_process() -> dict:
    """A live process of this user: `_is_alive` reads it True until the caller kills it."""
    from routemark import progress

    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], stdin=subprocess.DEVNULL)
    since = _until(lambda: progress._started_at(child.pid), "the process never said when it started")
    return child, {"pid": child.pid, "since": since}


def _caught_on_linux(pid: int) -> int | None:
    """The signals `pid` catches, off /proc/<pid>/status's SigCgt mask; None when it cannot be read."""
    try:
        lines = Path(f"/proc/{pid}/status").read_text().splitlines()
    except OSError:
        return None
    (mask,) = [line.split()[1] for line in lines if line.startswith("SigCgt:")]
    return int(mask, 16)


def _caught_on_macos(pid: int) -> int | None:
    """The signals `pid` catches, off the kernel's own `kinfo_proc` (`sysctl` KERN_PROC_PID); None when gone.

    macOS has no /proc, and its `ps` has no keyword for caught signals (measured on macOS 27: "caught",
    "sigcatch": "keyword not found"). The kernel fills `p_sigcatch` in the `extern_proc` it hands back.
    The structure's layout below is the one `<sys/proc.h>` declares, up to that field; the pid read back
    from it must be the pid asked about, or the layout is not this machine's and the test says so.
    """
    import ctypes
    import ctypes.util

    class _Timeval(ctypes.Structure):
        _fields_ = [("tv_sec", ctypes.c_long), ("tv_usec", ctypes.c_int32)]

    class _ExternProc(ctypes.Structure):
        _fields_ = [("p_un", ctypes.c_byte * 16), ("p_vmspace", ctypes.c_void_p), ("p_sigacts", ctypes.c_void_p),
                    ("p_flag", ctypes.c_int), ("p_stat", ctypes.c_char), ("p_pid", ctypes.c_int),
                    ("p_oppid", ctypes.c_int), ("p_dupfd", ctypes.c_int), ("user_stack", ctypes.c_void_p),
                    ("exit_thread", ctypes.c_void_p), ("p_debugger", ctypes.c_int), ("sigwait", ctypes.c_int),
                    ("p_estcpu", ctypes.c_uint), ("p_cpticks", ctypes.c_int), ("p_pctcpu", ctypes.c_uint),
                    ("p_wchan", ctypes.c_void_p), ("p_wmesg", ctypes.c_void_p), ("p_swtime", ctypes.c_uint),
                    ("p_slptime", ctypes.c_uint), ("p_realtimer", _Timeval * 2), ("p_rtime", _Timeval),
                    ("p_uticks", ctypes.c_uint64), ("p_sticks", ctypes.c_uint64), ("p_iticks", ctypes.c_uint64),
                    ("p_traceflag", ctypes.c_int), ("p_tracep", ctypes.c_void_p), ("p_siglist", ctypes.c_int),
                    ("p_textvp", ctypes.c_void_p), ("p_holdcnt", ctypes.c_int), ("p_sigmask", ctypes.c_uint32),
                    ("p_sigignore", ctypes.c_uint32), ("p_sigcatch", ctypes.c_uint32)]

    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    asked = (ctypes.c_int * 4)(1, 14, 1, pid)  # CTL_KERN, KERN_PROC, KERN_PROC_PID, the pid
    held = ctypes.create_string_buffer(4096)
    size = ctypes.c_size_t(len(held))
    if libc.sysctl(asked, 4, held, ctypes.byref(size), None, 0) != 0 or size.value < ctypes.sizeof(_ExternProc):
        return None  # gone, or nothing handed back
    proc = _ExternProc.from_buffer_copy(held.raw[:ctypes.sizeof(_ExternProc)])
    assert proc.p_pid == pid, f"this macOS's kinfo_proc is not the layout read here (pid {proc.p_pid}, not {pid})"
    return proc.p_sigcatch


def _until_it_catches_sigterm(pid: int) -> None:
    """Wait, with the usual bound, until the process has its own SIGTERM handler, as the machine says.

    Linux says in /proc/<pid>/status's SigCgt mask; macOS in the kernel's `kinfo_proc` (the signals a
    process catches; Python sets none for SIGTERM until a program asks). This is the thing the test
    waits for: once `_wait`'s handler is in place a SIGTERM is `signalled`, and `waiting.watch` ends on
    it wherever the process has got to, so no fixed sleep "to let it get into the watch loop" is needed
    (a half-second one stood here until 2026-10-03; under load the `wait` command took longer than any
    fixed sleep to start, and the signal arrived before the handler and ended the process with -15).
    It never fails by itself: with the handler taken out it gives up at the bound and the test then
    fails on its own assertion, as the test's docstring says.
    """
    caught = _caught_on_linux if Path("/proc/self/status").exists() else _caught_on_macos
    give_up = time.monotonic() + WITHIN
    while time.monotonic() < give_up:
        mask = caught(pid)
        if mask is not None and mask & (1 << (signal.SIGTERM - 1)):
            return
        time.sleep(0.05)


def test_sigterm_to_wait_itself_ends_it_with_exit_3_the_facts_and_the_wait_line(short):
    """The handler in `_wait`: a SIGTERM to `routemark wait` itself ends the wait, changes nothing
    about the run, and says the facts and the exact `routemark wait --run RUN` line, exit 3 -- the
    same as the bound passing. Take the handler out (reverse with the opposite replace, never
    `git checkout`) and this fails on its own assertion: without it SIGTERM kills the process
    outright, well before `WITHIN`, with no output at all.
    """
    child, process = _an_alive_process()
    try:
        _plant(_a_run(delegate_process=process))
        waiting = subprocess.Popen([sys.executable, "-m", "routemark", "wait", "--run", RUN],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True)
        try:
            _until(lambda: waiting.poll() is None, "the wait process never started")
            _until_it_catches_sigterm(waiting.pid)
            waiting.send_signal(signal.SIGTERM)
            out = waiting.communicate(timeout=WITHIN)[0]
        finally:
            if waiting.poll() is None:
                waiting.kill()
                waiting.communicate(timeout=WITHIN)
        assert waiting.returncode == 3, out
        assert f"The wait on run {RUN} ended on SIGTERM; the run goes on." in out, out
        assert "did no work so far" in out or "did work" in out, out
        assert out.strip().splitlines()[-1] == f"routemark wait --run {RUN}", out
    finally:
        child.kill()
        child.wait(timeout=WITHIN)


# --- Finding 2: a `stopped`-only ended run must not read as "finished" --------------------------


def test_wait_on_a_run_stopped_by_routemark_stop_alone_says_it_was_stopped_by_hand(short, capsys):
    """`stopped` (written by `routemark stop`) with no `interrupted`: `_wait` used to look only at
    `interrupted` and fall through to `ended_said`'s "finished". It must use
    `delegate._the_stop_by_hand` and word it from the fact that returns, exactly as a run
    `interrupted` records is worded.
    """
    _plant(_a_run(ended="2026-09-26T10:20:00+00:00", exit_code=-15,
                  stopped={"at": "2026-09-26T10:19:00+00:00", "by": "Sam, `routemark stop`"}))
    code = cli.main(["wait", "--run", RUN])
    out = capsys.readouterr().out
    assert code == 1, out
    assert f"Run {RUN} was stopped by hand at 2026-09-26T10:19:00+00:00 (Sam, `routemark stop`)." in out, out
    assert "finished in" not in out, out
    assert "routemark abandon --run " in out, out


def test_a_stop_signalled_with_no_terminal_is_worded_the_same_way_by_wait(short, capsys):
    """The other half of `_the_stop_by_hand`: `interrupted` with `terminal` False (a tool's signal,
    the founder's decision A, 2026-09-26) is worded as that, not as a person's stop, by `wait` too.
    """
    _plant(_a_run(ended="2026-09-26T10:20:00+00:00", exit_code=-15,
                  interrupted={"at": "2026-09-26T10:19:00+00:00", "by": "SIGTERM", "terminal": False}))
    code = cli.main(["wait", "--run", RUN])
    out = capsys.readouterr().out
    assert code == 1, out
    assert "without a terminal" in out, out


# --- Finding 3: the retry, not just abandon, for an ended run that did no work -------------------


def test_wait_on_an_ended_run_that_did_no_work_prints_the_same_retry_delegate_does(short, capsys):
    """`wait` used to print only `routemark abandon --run ID` for a run that ended having done no
    work; `delegate` prints the filled-in retry first. Both now come from `waiting.retry_said`,
    built from the record.
    """
    _plant(_a_run(ended="2026-09-26T10:20:00+00:00", exit_code=1, project="/tmp/p"))
    code = cli.main(["wait", "--run", RUN])
    out = capsys.readouterr().out
    assert code == 1, out
    assert "This attempt did no work, so it never became a reviewed attempt" in out, out
    assert "routemark delegate --project /tmp/p --harness opencode --provider fakeprovider " \
           "--model fake-model" in out, out
    assert f"And because run {RUN} has nothing to keep, reclaim it:" in out, out
    assert out.strip().splitlines()[-1] == f"routemark abandon --run {RUN}", out


def test_the_retry_built_from_the_record_alone_carries_its_marks_and_controller(short, capsys):
    """`--began`/`--estimate`/`--kind` live on the record as `task` marks (MEAS-7), and `controller`
    is its own field: `wait`, with no `args` to read, can still put all three into the retry."""
    _plant(_a_run(ended="2026-09-26T10:20:00+00:00", exit_code=1, project="/tmp/p",
                  controller="claude code", task={"began": "2026-09-20T09:15:00+00:00",
                                                  "estimate_tokens": 50000, "kind": "bugfix"}))
    code = cli.main(["wait", "--run", RUN])
    out = capsys.readouterr().out
    assert "--began 2026-09-20T09:15:00+00:00" in out, out
    assert "--estimate 50000" in out, out
    assert "--kind bugfix" in out, out
    assert "--controller 'claude code'" in out, out
    assert "--task" not in out, "wait has no typed --task path to put back in the retry"


# --- Finding 4 is the fixed assertion in test_pw_w_wait.py itself (no test of its own here) ------


# --- Finding 5: report's wording for an interrupted attempt covers both halves ------------------


def test_the_failures_line_covers_both_halves_of_an_interrupted_attempt():
    from routemark import report

    assert "signalled with no terminal" in report.FAILED_ATTEMPT_DEFINITION


# --- Finding 6: `still_said`'s unreachable branch is gone ---------------------------------------


def test_still_said_words_the_bound_case_as_before():
    from routemark import waiting

    lines, command = waiting.still_said({"run": RUN, "did_work": False, "since_last_said": None, "alive": True},
                                        "9m", None)
    assert lines == [f"Run {RUN} has not ended after 9m of waiting. It did no work so far. Its harness has "
                     "said nothing yet. Its process is alive. Nothing new since this wait began: no new "
                     "question and no end."]
    assert command == f"routemark wait --run {RUN} --wait-up-to 9m"


# --- Finding 7: the launcher child's transcript is not reprinted --------------------------------


def test_wait_on_an_ended_run_says_nothing_that_is_not_in_the_ending_lines_or_the_next_command(
        short, capsys):
    """A said.log that holds something (as the launcher's child would leave behind) is not reprinted."""
    from routemark import delegate, judge, state

    where = state.open_home() / "runs" / RUN
    where.mkdir(parents=True, exist_ok=True)
    account = {**_a_run(ended="2026-09-26T10:20:00+00:00", exit_code=0, session="ses_1",
                        usage={"steps": 1, "output": 10}, seconds=5.0, copy="/tmp/copy")}
    (where / "run.json").write_text(__import__("json").dumps(account))
    (where / delegate.SAID).write_text("Handing the task to opencode (fakeprovider/fake-model) in a "
                                       "private copy at /tmp/copy.\n")
    judge.where_a_run_is_kept(RUN)  # sanity: the run is where the helper above put it
    code = cli.main(["wait", "--run", RUN])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "Handing the task to" not in out, out
