"""OBS-1, OBS-2, SAFE-4 while a run is going: what the harness says, and reading it back.

`delegate` is still one foreground process. What changed is that it no longer
holds everything the harness said until the harness has exited: each line is
appended to the run's log as it arrives, redacted before it touches the disk,
and `routemark progress --run <id>` reads that log and the run's record and
says what is true. It says facts and never an opinion, and it never stops,
locks, signals or stops anything (Q-16: facts only, nothing stops).

Waiting here is always waiting for a condition with a bound, never a bare
sleep: a fixed sleep asserts a schedule, and a schedule is the one thing a
harness does not have.
"""

from __future__ import annotations

import json
import os
import pty
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from routemark import project
from routemark.errors import Problem
from test_delegate import contract, go, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

# Synthetic, built here so no literal secret-shaped string sits in the file.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
WITNESS = "THE-DELEGATE-SAID-THIS"

WITHIN = 30  # the bound on every wait below. Nothing asserts how long anything takes.


def fake_conf(machine, **settings):
    """What the fake harness does this time. The same shape as the file it already reads."""
    (machine / "bin" / "fake.conf").write_text(
        "".join(f"{name}={value}\n" for name, value in settings.items() if value is not None))


def until(condition, what, within=WITHIN):
    """Wait for something to become true, and say what it was if it never did."""
    ended = time.monotonic() + within
    while time.monotonic() < ended:
        answer = condition()
        if answer:
            return answer
        time.sleep(0.02)
    raise AssertionError(f"waited {within}s and {what} never happened")


def _this_machine_will(*argv) -> bool:
    """Whether this machine lets us ask it something with that command.

    A sandbox may not permit looking at processes at all. Routemark's answer
    to that is to say it cannot tell (`progress` does), and a test that is
    about the answer it gives WHEN it can ask has nothing to say there: it
    skips, with the reason, rather than failing for the machine's reasons.
    """
    try:
        done = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=WITHIN)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0 and bool(done.stdout.strip())


def only_where_processes_can_be_looked_at(*argv):
    """Skip, saying why, on a machine that will not answer about its own processes."""
    if not _this_machine_will(*argv):
        pytest.skip(f"this machine does not permit `{argv[0]}`, so it cannot be asked about "
                    "its own processes; progress says it cannot tell, which is its own test")


class Delegating:
    """`routemark delegate`, started in the background, as the Controller runs it.

    Both its streams are read by a thread each, from the moment it starts, so
    "has it said the run id yet?" is a question about what has ARRIVED and can
    be asked with a real bound. A blocking `readline` cannot be: it waits as
    long as the run does, and then the answer comes back looking prompt.
    """

    def __init__(self, machine, repo, task=None, as_json=True, at_a_terminal=False):
        self.machine = machine
        where = task or contract(machine)
        # A person's Ctrl-C comes with a terminal on standard input; a tool's signal comes with none
        # (the founder's decision A, 2026-09-26). A test of a person's stop gives it a terminal.
        self._terminal, stdin = pty.openpty() if at_a_terminal else (None, subprocess.DEVNULL)
        self.process = subprocess.Popen(
            [sys.executable, "-m", "routemark", "delegate", "--project", str(repo),
             "--task", str(where), "--harness", "opencode", "--provider", "fakeprovider",
             "--model", "fake-model", *(["--json"] if as_json else [])],
            stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if at_a_terminal:
            os.close(stdin)  # the child holds its own copy of the terminal's other end
        self._out, self._err = [], []
        self._readers = [
            threading.Thread(target=self._drain, args=(handle, into), daemon=True)
            for handle, into in ((self.process.stdout, self._out), (self.process.stderr, self._err))]
        for reader in self._readers:
            reader.start()

    @staticmethod
    def _drain(handle, into):
        for line in handle:
            into.append(line)

    def run_id(self):
        """The id `delegate` says before it launches the harness, wherever it says it."""
        from routemark.judge import RUN_ID

        def arrived():
            found = RUN_ID.search("".join(self._out) + "".join(self._err))
            return found.group(0) if found else None

        return until(arrived, "the run id never arrived")

    def stop(self, how=signal.SIGINT):
        self.process.send_signal(how)

    def ended(self, within=WITHIN):
        code = self.process.wait(timeout=within)
        for reader in self._readers:
            reader.join(timeout=within)
        if self._terminal is not None:
            os.close(self._terminal)
            self._terminal = None
        return code

    def said(self):
        return "".join(self._out) + "".join(self._err)


@pytest.fixture
def running(ready):
    """A delegation held open by the fake harness until the test lets it finish."""
    machine, repo = ready
    started = []
    hold = machine / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    fake_conf(machine, until=str(hold))

    def start(as_json=True, at_a_terminal=False, **settings):
        if settings:
            fake_conf(machine, until=str(hold), **settings)
        going = Delegating(machine, repo, as_json=as_json, at_a_terminal=at_a_terminal)
        started.append((going, hold))
        return going, going.run_id()

    yield start
    for going, held in started:
        held.unlink(missing_ok=True)
        if going.process.poll() is None:
            going.process.kill()
        going.process.communicate(timeout=WITHIN)


def facts(machine, run_id):
    from routemark import progress
    return progress.read(run_id)


def kept_log(machine, run_id):
    from routemark import progress
    return (machine / "state" / "runs" / run_id / progress.LOG)


# --- the run id comes first --------------------------------------------------


def test_the_run_id_is_said_before_the_harness_is_launched(ready):
    account, said = go(ready)
    assert said, "nothing was said at all"
    assert account["run"] in said[0], f"the run id was not the first thing said: {said}"
    handing = [at for at, line in enumerate(said) if "private copy" in line]
    assert handing and handing[0] > 0, "the harness was handed the task before the id was said"


def test_the_run_id_reaches_the_caller_while_the_harness_is_still_running(running):
    going, run_id = running()
    assert going.process.poll() is None, "the harness had already finished"
    assert facts(going.machine, run_id)["run"] == run_id


def test_the_run_id_reaches_a_caller_that_is_reading_ordinary_output_too(running):
    """Not only in --json. The Controller backgrounds this and reads what it prints.

    Whatever is said as a delegation goes along has to LEAVE the process when
    it is said. Python holds back what is printed to a pipe until the buffer
    fills or the process ends, and a run id that arrives when the run is over
    is no use to anybody (charter principle 3: nothing is silent).
    """
    going, run_id = running(as_json=False)
    assert going.process.poll() is None, "the id only arrived once the run had finished"
    assert facts(going.machine, run_id)["run"] == run_id


def test_the_json_document_is_still_the_only_thing_on_stdout(ready):
    """The early line goes where the other said lines go, so --json is unchanged."""
    machine, repo = ready
    where = contract(machine)
    done = subprocess.run(
        [sys.executable, "-m", "routemark", "delegate", "--project", str(repo), "--task", str(where),
         "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model", "--json"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=WITHIN)
    assert done.returncode == 0, done.stdout + done.stderr
    account = json.loads(done.stdout)  # one document, nothing else
    assert account["run"] in done.stderr


# --- what is on disk while the run is going ---------------------------------


def test_what_the_harness_says_is_on_disk_while_it_is_still_running(running):
    going, run_id = running(slow="0.05", midrun="a word from the delegate")
    log = kept_log(going.machine, run_id)
    until(lambda: log.exists() and "a word from the delegate" in log.read_text(),
          "the harness's words never reached the log while it was running")
    assert going.process.poll() is None, "it only arrived because the run had finished"


def test_the_log_written_while_it_runs_is_the_log_that_is_kept(ready):
    account, _ = go(ready)
    machine, _ = ready
    kept = kept_log(machine, account["run"])
    assert kept.read_text().strip(), "nothing was kept"
    assert account["message"] in kept.read_text()


def _so_far(log: Path) -> str:
    return log.read_text() if log.exists() else ""


# --- the invariant: there is nothing left in the log to redact ---------------
#
# Redacting what Routemark kept AGAIN must change nothing. It is the whole of
# SAFE-4 for the log in one line, and it holds whatever the harness did with
# its two streams: it cannot be satisfied by a value that is only half there,
# by one that arrived in pieces, or by one that crossed from one stream to the
# other.


def test_safe_4_redacting_the_kept_log_again_changes_nothing(ready):
    """The invariant. If anything is left to remove, something was written raw."""
    machine, _ = ready
    half = len(SYNTHETIC_KEY) // 2
    fake_conf(machine, slow="0.05",
              midrun=f"here is the key: {SYNTHETIC_KEY}, and also {WITNESS}",
              split1=f"the key is {SYNTHETIC_KEY[:half]}",
              split2=f"{SYNTHETIC_KEY[half:]} and also {WITNESS}",
              errsays=f"on stderr: {SYNTHETIC_KEY}, and also {WITNESS}",
              final=f"I signed off with {SYNTHETIC_KEY} and also {WITNESS}")
    account, _ = go(ready)
    kept = kept_log(machine, account["run"]).read_text()
    assert WITNESS in kept, "nothing of what the harness said was kept, so this asks nothing"
    from routemark import credentials
    assert credentials.redact(kept) == kept, "there was still something in the kept log to remove"


def test_safe_4_the_two_streams_last_words_never_join_into_one_value(running):
    """N1: two unfinished lines, one per stream, must not become one line.

    Each stream keeps its own half-written line. If what is kept is a single
    file, two of those flushed one after the other put two harmless halves
    side by side and make a whole value out of them -- one Routemark built
    itself, which no scan of either stream on its own would ever find.
    """
    half = len(SYNTHETIC_KEY) // 2
    going, run_id = running(
        slow="0.05",
        across1='{"type":"text","sessionID":"ses_x","part":{"type":"text","text":"key '
                + SYNTHETIC_KEY[:half],
        across2=SYNTHETIC_KEY[half:] + f' and also {WITNESS}"' + "}}\n")
    going.machine.joinpath("hold").unlink()
    assert going.ended() == 0, going.said()

    log = kept_log(going.machine, run_id)
    kept = log.read_text()
    assert WITNESS in kept, "neither stream's last words were kept, so this asks nothing"
    assert SYNTHETIC_KEY not in kept, "two halves were joined into one value in Routemark's own log"
    from routemark import credentials
    assert credentials.redact(kept) == kept, "there was still something in the kept log to remove"

    told = facts(going.machine, run_id)
    from routemark import progress
    shown = json.dumps(told) + " ".join(progress.said(told))
    assert SYNTHETIC_KEY not in shown, "progress printed a value Routemark had joined together"


def test_safe_4_the_scan_reads_the_same_text_the_log_holds(ready):
    """The scan when the attempt stops and the kept log cannot disagree.

    The scan used to read stdout whole and then stderr whole, while the log
    held the two of them interleaved as they arrived. So the line a finding
    named was not the line the user would find it on, and -- the way the two
    came apart in the first place -- the log could hold something the scan had
    never looked at. What is scanned is now what would have been kept, in the
    order it would have been kept, so a finding's line is a line of the log.
    """
    machine, _ = ready
    fake_conf(machine, slow="0.05", midrun="an ordinary thing to say",
              errsays=f"on stderr: {SYNTHETIC_KEY}, and also {WITNESS}",
              final="that is all")
    account, _ = go(ready)

    said = [hit for hit in account["credential_scan"]["hits"]
            if hit["path"] == "(the harness's output)"]
    assert said, f"what the harness said on stderr was never scanned: {account['credential_scan']}"
    lines = kept_log(machine, account["run"]).read_text().splitlines()
    for hit in said:
        found = lines[hit["line"] - 1] if 0 < hit["line"] <= len(lines) else None
        assert found is not None and WITNESS in found, (
            f"the scan called it line {hit['line']}, and line {hit['line']} of the kept log is "
            f"{found!r}: the scan read the streams in an order the log does not have")
    assert SYNTHETIC_KEY not in json.dumps(account)


def test_safe_4_what_is_scanned_is_what_would_have_been_kept(tmp_path):
    """The two are one text, and the only difference between them is the removing."""
    from routemark import credentials, progress
    where = tmp_path / progress.LOG
    writing = progress.Writing(where)
    out, err = writing.stream("stdout"), writing.stream("stderr")
    out.wrote(f"a line of json, and also {WITNESS}\n")
    err.wrote(f"a warning about {SYNTHETIC_KEY}\n")
    out.wrote("the last thing, unfinished")
    err.wrote("and so is this")
    out.ended()
    err.ended()
    writing.close()

    kept = where.read_text()
    assert WITNESS in writing.transcript(), "nothing was read at all, so this asks nothing"
    assert credentials.redact(writing.transcript()) == kept, \
        "what is scanned is not what would have been kept"
    assert SYNTHETIC_KEY in writing.transcript(), "the scan would have had nothing to find"
    assert SYNTHETIC_KEY not in kept


def test_a_credential_said_mid_run_is_redacted_before_it_reaches_the_disk(running):
    going, run_id = running(slow="0.05",
                            midrun=f"here is the key: {SYNTHETIC_KEY}, and also {WITNESS}")
    log = kept_log(going.machine, run_id)

    def watching():
        assert SYNTHETIC_KEY not in _so_far(log), "the raw value was on disk while the run went on"
        return WITNESS in _so_far(log)

    until(watching, "the harness's mid-run words never reached the log")
    assert going.process.poll() is None, "it only arrived because the run had finished"
    going.machine.joinpath("hold").unlink()
    going.ended()
    assert SYNTHETIC_KEY not in log.read_text() and WITNESS in log.read_text()


def test_a_credential_in_the_harnesss_final_message_is_not_kept_on_the_record(ready):
    """What a run's record keeps of the harness's words is not the log; it is its own path.

    The log is redacted as it is written. The record's copy of the final
    message comes from the text held in memory, so it has its own remover, and
    a harness whose last word carries a value is where that one shows.
    """
    machine, _ = ready
    fake_conf(machine, final=f"I used the key {SYNTHETIC_KEY} and also {WITNESS}")
    account, said = go(ready)
    assert WITNESS in (account["message"] or ""), "the final message was not read at all"
    kept = (machine / "state" / "runs" / account["run"] / "run.json").read_text()
    assert SYNTHETIC_KEY not in kept, "the value the harness signed off with is on the run's record"
    assert SYNTHETIC_KEY not in json.dumps(account) and SYNTHETIC_KEY not in " ".join(said)


def test_a_credential_split_across_two_writes_of_one_line_is_still_redacted(running):
    """A value the harness wrote in halves, within one line, is still one value."""
    half = len(SYNTHETIC_KEY) // 2
    going, run_id = running(slow="0.3", split1=f"the key is {SYNTHETIC_KEY[:half]}",
                            split2=f"{SYNTHETIC_KEY[half:]} and also {WITNESS}")
    log = kept_log(going.machine, run_id)

    def watching():
        # Sampled all the way through the gap between the harness's two writes:
        # half a value written out now could not be taken back when the rest came.
        assert SYNTHETIC_KEY[:half] not in _so_far(log), "half the value was written on its own"
        return WITNESS in _so_far(log)

    until(watching, "the split line never reached the log")
    assert SYNTHETIC_KEY not in log.read_text()


# --- progress: the facts, and nothing else ----------------------------------


def test_progress_is_safe_the_instant_after_the_run_id_was_said(ready):
    """There is a moment with a record and no copy, no harness and nothing said."""
    from routemark import progress, state
    machine, repo = ready
    home = state.open_home()
    run_id = "20260919T101530-4f21ab"
    (home / "runs" / run_id).mkdir(parents=True)
    (home / "runs" / run_id / "run.json").write_text(json.dumps(
        {"run": run_id, "harness": "opencode", "started": "2026-09-19T10:15:30+00:00",
         "delegate_process": {"pid": os.getpid(), "since": None}}))
    told = progress.read(run_id)
    assert told["run"] == run_id
    assert told["since_last_said"] is None
    assert told["message"] is None and told["steps"] is None


def test_progress_on_a_running_attempt_says_what_is_true(running):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="halfway through")
    told = until(lambda: (facts(going.machine, run_id)["message"] == "halfway through")
                 and facts(going.machine, run_id), "the harness's mid-run message never showed")
    assert told["running"] is True and told["alive"] is True
    assert told["ended"] is None
    assert told["seconds"] >= 0
    assert told["since_last_said"] is not None
    assert told["steps"] is None, "no step had finished yet"
    assert going.process.poll() is None, "reading progress ended the run"


def test_progress_on_a_finished_attempt_says_finished(ready):
    account, _ = go(ready)
    told = facts(ready[0], account["run"])
    assert told["running"] is False
    assert told["ended"] == account["ended"]
    assert told["message"] == "done"
    assert told["steps"] == 1
    assert told["usage"]["input"] == 123 and told["usage"]["output"] == 45


def test_once_the_delegate_process_has_gone_progress_says_it_is_not_alive(running):
    """`go` runs in this process, which is alive by definition. A real one is not."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running()
    assert facts(going.machine, run_id)["alive"] is True
    going.machine.joinpath("hold").unlink()
    assert going.ended() == 0, going.said()
    told = facts(going.machine, run_id)
    assert told["alive"] is False and told["running"] is False


def test_progress_reads_the_steps_and_tokens_said_so_far(running):
    going, run_id = running(slow="0.05", midrun="working")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    going.machine.joinpath("hold").unlink()
    assert going.ended() == 0
    told = facts(going.machine, run_id)
    assert told["steps"] == 1 and told["usage"]["cost"] == pytest.approx(0.0021)


def test_progress_never_says_whether_a_run_is_stuck(running):
    going, run_id = running(slow="0.05", midrun="working")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    from routemark import progress
    words = " ".join(progress.said(progress.read(run_id))).lower()
    for opinion in ("stall", "stuck", "too long", "should", "recommend", "hung", "probably"):
        assert opinion not in words, f"progress gave an opinion: {opinion!r} in {words!r}"


def test_progress_says_plainly_how_long_since_the_harness_last_said_anything(ready):
    from routemark import progress
    account, _ = go(ready)
    words = " ".join(progress.said(progress.read(account["run"])))
    assert "said" in words.lower()


def test_progress_does_not_lock_signal_or_stop_a_run(running):
    going, run_id = running(slow="0.05", midrun="working")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    for _ in range(20):
        facts(going.machine, run_id)
        assert going.process.poll() is None, "reading progress ended the run"
    going.machine.joinpath("hold").unlink()
    assert going.ended() == 0, going.said()


def test_progress_takes_no_lock_a_delegation_could_wait_on(running):
    """OBS-1: reading progress never gets in a run's way. It takes nothing at all."""
    import ast
    import inspect

    from routemark import progress
    source = ast.parse(inspect.getsource(progress))
    names = {getattr(n, "id", None) or getattr(n, "attr", None) for n in ast.walk(source)}
    assert not names & {"flock", "_locked", "LOCK_EX", "LOCK_SH"}, names
    going, run_id = running()
    facts(going.machine, run_id)
    assert going.process.poll() is None, "reading progress got in the run's way"


def test_a_run_nobody_has_heard_of_is_a_plain_problem_with_what_to_do(ready):
    from routemark import progress
    go(ready)
    with pytest.raises(Problem) as problem:
        progress.read("20200101T000000-abcdef")
    assert problem.value.next_action


def test_progress_still_answers_once_the_working_area_has_been_reclaimed(ready):
    from routemark import merge
    account, _ = go(ready)
    merge.abandon(account["run"], say=lambda _: None)
    assert not Path(account["copy"]).exists()
    told = facts(ready[0], account["run"])
    assert told["message"] == "done" and told["running"] is False


def test_the_command_line_says_the_same_facts_plainly_and_as_json(ready):
    account, _ = go(ready)
    plain = subprocess.run([sys.executable, "-m", "routemark", "progress", "--run", account["run"]],
                           capture_output=True, text=True, timeout=WITHIN)
    assert plain.returncode == 0, plain.stdout + plain.stderr
    assert account["run"] in plain.stdout
    asked = subprocess.run(
        [sys.executable, "-m", "routemark", "progress", "--run", account["run"], "--json"],
        capture_output=True, text=True, timeout=WITHIN)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    told = json.loads(asked.stdout)
    assert told["run"] == account["run"] and told["running"] is False


# --- whether the process is alive -------------------------------------------


def test_the_record_says_which_process_this_attempt_is_and_when_it_started(ready):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    account, _ = go(ready)
    this = account["delegate_process"]
    assert this["pid"] == os.getpid()
    assert this["since"], "nothing identifies the process's start, so a reused pid would read as alive"


def test_when_the_machine_will_not_say_when_a_process_started_aliveness_is_unknown(ready):
    """Never a guess. A pid with nothing to check it against is not evidence of anything.

    A machine that will not answer "when did this process start?" -- a
    sandbox that does not permit it -- leaves a bare pid, and a bare pid is
    reused. Saying "it is alive" on that is the guess this is here to stop.
    """
    from routemark import progress
    machine, _ = ready
    account, _ = go(ready)
    record = machine / "state" / "runs" / account["run"] / "run.json"
    kept = json.loads(record.read_text())
    del kept["ended"]  # a run that never recorded an end
    kept["delegate_process"] = {"pid": os.getpid(), "since": None}
    record.write_text(json.dumps(kept))

    told = progress.read(account["run"])
    assert told["alive"] is None, "a pid with nothing to check it against was read as alive"
    assert told["running"] is None, "whether it is still going was answered from a guess"
    words = " ".join(progress.said(told)).lower()
    assert "cannot be told" in words, f"it did not say that it cannot be told: {words!r}"


def test_a_record_that_says_nothing_about_a_process_cannot_be_asked(ready):
    from routemark import progress
    machine, _ = ready
    account, _ = go(ready)
    record = machine / "state" / "runs" / account["run"] / "run.json"
    kept = json.loads(record.read_text())
    del kept["ended"], kept["delegate_process"]
    record.write_text(json.dumps(kept))
    told = progress.read(account["run"])
    assert told["alive"] is None and told["running"] is None


def test_progress_says_only_what_observing_a_run_is_about(ready):
    """OBS-1 and OBS-2 and no more. A merge, an abandonment and a reclaim are elsewhere."""
    from routemark import merge, progress
    account, _ = go(ready)
    merge.abandon(account["run"], say=lambda _: None)
    told = progress.read(account["run"])
    for name in ("abandoned", "merged", "reclaimed", "said_anything"):
        assert name not in told, f"progress still reports {name!r}, which is not what it is for"
    words = " ".join(progress.said(told)).lower()
    for name in ("abandon", "merged", "reclaim"):
        assert name not in words, f"progress still says {name!r}"


def test_nothing_said_yet_is_said_by_there_being_no_time_since_it_was(ready):
    """One representation, not two. `since_last_said` being nothing IS "nothing yet"."""
    from routemark import progress, state
    machine, repo = ready
    home = state.open_home()
    run_id = "20260919T101530-4f21ab"
    (home / "runs" / run_id).mkdir(parents=True)
    (home / "runs" / run_id / "run.json").write_text(json.dumps(
        {"run": run_id, "harness": "opencode", "started": "2026-09-19T10:15:30+00:00",
         "delegate_process": {"pid": os.getpid(), "since": None}}))
    told = progress.read(run_id)
    assert told["since_last_said"] is None
    assert "said nothing yet" in " ".join(progress.said(told))


def test_a_pid_that_has_been_reused_does_not_read_as_alive(ready):
    """A pid alone is not evidence: the process that has it now may be anything."""
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    from routemark import progress
    machine, _ = ready
    account, _ = go(ready)
    record = machine / "state" / "runs" / account["run"] / "run.json"
    kept = json.loads(record.read_text())
    del kept["ended"]  # a run that never recorded an end
    kept["delegate_process"] = {"pid": os.getpid(), "since": "Thu Jan  1 00:00:00 1970"}
    record.write_text(json.dumps(kept))
    told = progress.read(account["run"])
    assert told["alive"] is False, "a live pid with another process's start time read as this attempt"
    assert told["running"] is False


def test_a_delegate_killed_outright_leaves_progress_telling_the_truth(running):
    only_where_processes_can_be_looked_at("ps", "-o", "lstart=", "-p", str(os.getpid()))
    going, run_id = running(slow="0.05", midrun="got this far")
    until(lambda: facts(going.machine, run_id)["message"] == "got this far",
          "the harness never said anything")
    going.stop(signal.SIGKILL)
    going.process.wait(timeout=WITHIN)
    told = until(lambda: facts(going.machine, run_id)["alive"] is False and facts(going.machine, run_id),
                 "the process stayed alive after being killed")
    assert told["ended"] is None, "a record that was never written claims an end"
    assert told["running"] is False
    assert told["message"] == "got this far"
    assert told["since_last_said"] is not None


# --- stopped by hand --------------------------------------------------------


def test_an_interrupted_delegate_records_that_it_was_interrupted_and_when(running):
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    going.stop(signal.SIGINT)
    assert going.ended() != 0, "stopping by hand looked like success"
    kept = json.loads((going.machine / "state" / "runs" / run_id / "run.json").read_text())
    assert kept["interrupted"]["at"], "nothing says it was interrupted"
    assert kept["interrupted"]["by"]
    assert kept["ended"], "the attempt ended and the record does not say so"


def test_an_interrupted_delegate_keeps_what_was_said_up_to_then(running):
    going, run_id = running(slow="0.05",
                            midrun=f"here is the key: {SYNTHETIC_KEY}, and also {WITNESS}")
    log = kept_log(going.machine, run_id)
    until(lambda: log.exists() and WITNESS in log.read_text(), "nothing was said")
    going.stop(signal.SIGINT)
    going.ended()
    assert WITNESS in log.read_text()
    assert SYNTHETIC_KEY not in log.read_text()


def _the_harness_is_still_running(machine) -> bool:
    """Whether this pretend machine's harness is still a process anywhere.

    Asked of the machine, not of Routemark: the question is whether a delegate
    outlived the `routemark delegate` that started it, and Routemark's own
    record cannot answer that.
    """
    done = subprocess.run(["pgrep", "-f", str(machine / "bin" / "opencode")],
                          capture_output=True, text=True)
    return done.returncode == 0 and bool(done.stdout.strip())


def test_an_interrupted_delegate_does_not_leave_its_harness_running(running):
    """A person's stop is carried through: no delegate left writing into a copy."""
    only_where_processes_can_be_looked_at("pgrep", "-f", "python")
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    assert _the_harness_is_still_running(going.machine), "the harness was not running to begin with"
    going.stop(signal.SIGINT)
    going.ended()
    until(lambda: not _the_harness_is_still_running(going.machine),
          "the harness outlived the `routemark delegate` that started it")


def _a_delegate_that_outlived_its_harness(machine, repo, keeps_writing):
    """A harness that finishes at once, leaving a child holding its streams open.

    `delegate` is then waiting on the end of streams nothing will close, which
    is the window a person's stop has to work in. Nothing here needs to ask
    the machine which processes exist: the child holds the streams, so
    `delegate` CANNOT return while it is alive, and the fact that it returns
    is the fact that the child is gone.
    """
    fake_conf(machine, slow="0.05", holds=str(keeps_writing))
    going = Delegating(machine, repo)
    run_id = going.run_id()
    until(lambda: keeps_writing.exists() and keeps_writing.stat().st_size > 0,
          "the child the harness left never wrote anything")
    grew = keeps_writing.stat().st_size
    until(lambda: keeps_writing.stat().st_size > grew, "the child stopped writing on its own")
    assert going.process.poll() is None, (
        "`routemark delegate` had already returned, so it was never waiting on what the "
        "harness left behind and this proves nothing")
    return going, run_id


def test_a_stop_reaches_a_delegate_that_outlived_its_harness(ready):
    """P1: the window where `delegate` waits, with no limit, on a held-open stream.

    The harness exits 0 and leaves a child holding its streams. `delegate` is
    then waiting for an end that will not come on its own, and the founder has
    been told a person's stop reaches the whole group -- so it has to reach it
    HERE, which is the one place the wait is unbounded. If the handlers are
    put back when the harness leader exits, the stop lands on Python's default
    instead and the child goes on writing into the copy.

    That the child is GONE needs nothing asked of the machine. `delegate`
    finishes the run's record only after both its readers have reached the end
    of the harness's streams, and those streams cannot end while something is
    holding them. So a record with an end, an interruption and what the
    harness said IS the streams having closed, which is the child having gone.
    A `delegate` that merely died of the stop leaves none of it.
    """
    machine, repo = ready
    keeps_writing = machine / "left-behind.txt"
    going, run_id = _a_delegate_that_outlived_its_harness(machine, repo, keeps_writing)

    going.stop(signal.SIGINT)
    try:
        code = going.ended()
    except subprocess.TimeoutExpired:
        raise AssertionError(
            "`routemark delegate` never returned: the stop did not reach what the harness "
            "left holding its streams open") from None
    assert code != 0, "stopping by hand looked like success"
    assert "Traceback" not in going.said(), (
        "`routemark delegate` died of the stop rather than carrying it through:\n" + going.said())

    kept = json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())
    assert kept["interrupted"]["at"] and kept["interrupted"]["by"], "nothing says it was interrupted"
    assert kept["ended"], "the attempt ended and the record does not say so"
    assert kept["message"] == "done", "what the harness said before it went was not kept"


def test_a_stop_after_everything_has_ended_is_forwarded_to_nobody(ready):
    """The other half: once the leader has gone AND the streams have closed, signal nothing.

    The group's id is the leader's pid, which the machine may give to somebody
    else once nothing is left in that group. A reader still alive means
    something still holds those streams, so the group still has a member and
    is still this delegation's -- and that is the only reason it is safe to
    signal it at all.
    """
    from routemark import delegate

    forwarded = []
    was = delegate._end_what_the_harness_left
    delegate._end_what_the_harness_left = lambda pgid, number: forwarded.append((pgid, number))
    try:
        over = _AFinishedHarness()
        stopped = []
        delegate._a_person_stopped_it(4242, over, [], stopped, signal.SIGINT)
        assert forwarded == [], "a stop was forwarded to a group that may be somebody else's now"
        assert stopped == ["SIGINT"], "the person's stop was not recorded"

        # The control: while something still holds the streams, it IS forwarded.
        holding = threading.Event()
        reader = threading.Thread(target=holding.wait, daemon=True)
        reader.start()
        try:
            delegate._a_person_stopped_it(4242, over, [reader], stopped, signal.SIGINT)
            assert [pgid for pgid, _ in forwarded] == [4242], \
                "a stop was not forwarded while something still held the harness's streams"
        finally:
            holding.set()
            reader.join(timeout=WITHIN)
    finally:
        delegate._end_what_the_harness_left = was


class _AFinishedHarness:
    """A harness handle that has exited, for asking what a stop does afterwards."""

    def poll(self):
        return 0


def test_a_harness_that_will_not_take_sigterm_ends_on_the_second_stop(running):
    """A person saying it again is the escalation. Routemark has no clock for it.

    The harness ignores SIGTERM. That it survived the first stop is shown by
    it going on saying things, not by waiting a while and finding it alive.
    """
    going, run_id = running(slow="0.4", midrun="part of the way", ignores="term",
                            final="all the way to the end")
    going.machine.joinpath("hold").unlink()  # only its own pauses keep it going now
    log = kept_log(going.machine, run_id)
    until(lambda: log.exists() and log.read_text(), "nothing was ever said")
    before = log.read_text()

    going.stop(signal.SIGINT)
    until(lambda: log.read_text() != before,
          "the harness said nothing more, so it took a SIGTERM it was told to ignore")
    going.stop(signal.SIGINT)
    assert going.ended() != 0, "the harness finished on its own before the second stop"
    kept = json.loads((going.machine / "state" / "runs" / run_id / "run.json").read_text())
    assert kept["interrupted"]["at"], "the second stop left no record"


def test_a_delegate_stopped_with_sigterm_is_recorded_the_same_way(running):
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    going.stop(signal.SIGTERM)
    assert going.ended() != 0
    kept = json.loads((going.machine / "state" / "runs" / run_id / "run.json").read_text())
    assert kept["interrupted"]["at"]


def test_an_interrupted_attempt_is_not_diagnosed_as_a_failure_of_anybodys(running):
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    going.stop(signal.SIGINT)
    going.ended()
    kept = json.loads((going.machine / "state" / "runs" / run_id / "run.json").read_text())
    assert "diagnosis" not in kept, "a person stopping a run was sorted into a failure category"
    assert kept.get("attribution") is None


def test_a_harness_killed_by_hand_records_the_signal_and_blames_nobody(ready):
    """The delegate is left alone; its harness is killed. The exit is the fact it is."""
    machine, _ = ready
    killer = machine / "bin" / "opencode"
    real = machine / "bin" / "opencode-real"
    import shutil
    shutil.move(killer, real)
    killer.write_text('#!/bin/sh\nif [ "$1" = run ]; then kill -9 $$; fi\nexec "' + str(real) + '" "$@"\n')
    killer.chmod(0o755)
    fake_conf(machine)
    account, _ = go(ready)
    assert account["exit_code"] == -9, account["exit_code"]
    assert "diagnosis" not in account, "a signal was guessed into a category"
    assert "attribution" not in account, "a stop was blamed on somebody"


def test_an_interrupted_attempt_can_still_be_abandoned_and_reclaimed(running):
    from routemark import merge
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    going.stop(signal.SIGINT)
    going.ended()
    kept = json.loads((going.machine / "state" / "runs" / run_id / "run.json").read_text())
    merge.abandon(run_id, say=lambda _: None)
    assert not Path(kept["copy"]).exists(), "the working area of an interrupted attempt was left behind"


def test_an_attempt_still_running_does_not_hold_the_project_against_the_next_one(running):
    """DELEG-3: attempts on a project run side by side. The next one goes ahead while one is running."""
    going, run_id = running(slow="0.05", midrun="part of the way")
    until(lambda: facts(going.machine, run_id)["since_last_said"] is not None, "nothing was ever said")
    fake_conf(going.machine)  # the next attempt is not held open; the first read its settings already
    account, said = go((going.machine, Path(json.loads(
        (going.machine / "state" / "runs" / run_id / "run.json").read_text())["project"])))
    assert "diagnosis" not in account
    assert going.process.poll() is None, "the first attempt was not still running while the next one ran"
    assert not any("Waiting" in line for line in said), said


# --- the adapter reads a stream that has not finished -----------------------


def test_the_adapter_reads_a_stream_whose_last_line_has_not_ended():
    from routemark.harnesses import opencode
    whole = ('{"type":"step_start","sessionID":"ses_1"}\n'
             '{"type":"text","sessionID":"ses_1","part":{"type":"text","text":"so far"}}\n')
    partial = whole + '{"type":"text","sessionID":"ses_1","part":{"type":"text","text":"half'
    assert opencode.read(partial) == opencode.read(whole)
    assert opencode.read(partial)["message"] == "so far"
    assert opencode.read("")["message"] is None


def test_is_alive_says_cannot_tell_for_a_pid_it_cannot_ask_about():
    """Codex should-fix: a record's pid may be a JSON `true` (bool) or larger than the
    machine can be asked about. `os.kill(10**100, 0)` raises OverflowError; a bool is an
    int and would be read as pid 1. Both must read as 'cannot tell' (None), never a crash
    and never a wrong answer -- one bad record must not abort a `runs` listing.
    """
    from routemark import progress

    assert progress._is_alive({"pid": 10 ** 100, "since": "x"}) is None
    assert progress._is_alive({"pid": True, "since": "x"}) is None
    assert progress._is_alive({"pid": False, "since": "x"}) is None


def test_the_delegates_last_words_are_cut_at_three_hundred_and_point_at_the_kept_log(ready):
    """The founder's decision 2 of 2026-10-03 (the overnight's measure: the last words averaged 1,668
    characters a run, 1.3% of a task, and the loop skill says never to review on them): a finished run's
    last words are quoted up to 300 characters, the cut says the whole is in the kept log, and the kept
    log is named below. Questions, answers and errors keep the 2,000-character bound."""
    from routemark import progress
    account, _ = go(ready)
    told = progress.read(account["run"])
    told["message"] = "w" * 1000
    lines = progress.said(told)
    last = next(line for line in lines if line.startswith("The last thing "))
    quoted = last[last.index('"') + 1:last.rindex('"')]
    assert quoted == "w" * progress.LAST_WORDS and progress.LAST_WORDS == 300, last
    assert "(cut here: the whole is in the kept log, named below)" in last, last
    kept = [n for n, line in enumerate(lines) if line.startswith("The kept log: ")]
    assert kept and kept[0] > lines.index(last), lines
    assert progress._quoted("w" * 1000).count("w") == 1000, "the general bound moved"
