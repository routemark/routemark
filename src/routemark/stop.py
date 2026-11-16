"""OBS-6: a run the Controller lost can be stopped, at a person's word.

A Controller that has lost track of a run, and a user who never had it, stop it
from the command line. Routemark signals ONLY the `routemark delegate` process
it started itself, and only when it can prove that process is still this
attempt's. That proof is `progress._is_alive` and nothing else: True only when
the pid is there AND wears the start time the run recorded, because a pid on its
own is reused and signalling a reused pid would end somebody else's work. Where
the answer is not True -- the process is gone, or the machine will not say -- it
signals nothing and says so.

**Never a new stop of Routemark's own.** OBS-2 stands: nothing stops a run
except a person, at the command line -- and, since DELEG-11, the budget the
Controller gave it, which HOLDS the run (never kills it) inside `delegate`
itself at the first harness step past it, and is not this module's: `stop` on
a held run finds a run that already ended, and says so. There is no timeout
here, no threshold, nothing that decides on its own to stop. The one bounded wait below is for a
process THIS command already signalled at a person's word to be gone, and it
asserts nothing about how long that takes; running out of it is reported, not
retried on a clock.

**Never a new Refusal.** Everything that goes wrong here is loud and retryable
-- a run that already ended, a process that cannot be proved Routemark's -- so
it is a `Problem` (the refusal count is pinned and is the founder's). A stop
that was delivered and recorded exits 0. One that was delivered and could not
be recorded, because the home cannot be written from where this command ran,
is a `Problem` too, in words of its own (`_stopped_and_not_recorded`): the run
was stopped, and who stopped it was not recorded.

**Why the fact is written only after the process is gone.** `delegate.run`
holds its account in memory for the whole of the run and writes `run.json`
WHOLE on its way out (it records `interrupted` there and then). Anything written
into that file while the delegate is still alive would be overwritten by that
final write. So `stop` signals, waits for the delegate process to be gone, and
only THEN re-reads the record the delegate left and adds the stop beside the
`interrupted` it wrote. The stop is a fact with a time, the way a merge or an
abandonment is -- not a status, and nothing reads it to decide anything.
"""

from __future__ import annotations

import getpass
import os
import shlex
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .errors import Problem

# The bound on the wait for a signalled delegate to be gone. It is a limit on
# waiting, never on the run: it stops nothing, and running out of it prints the
# next command rather than escalating on a clock.
GONE_WITHIN = 30


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _prime_note(account: dict) -> str:
    """The one line a Prime run needs: its work is a service the USER owns.

    Prime does its work in a detached background service that outlives the run
    and that the user stops, never Routemark and never `prime-agent shutdown`
    (which would stop everything the user has). Signalling the `routemark
    delegate` process does not touch that service, so the person is told how to
    look at it and told not to shut it down.
    """
    if account.get("harness") != "prime":
        return ""
    return (" Prime does its work in a background service that is the user's, and this leaves it "
            "running: `prime-agent status` shows it. Never `prime-agent shutdown`, which stops "
            "everything the user has.")


def over_already(run_id: str, account: dict) -> str | None:
    """The one sentence for a run whose record says it merged or was abandoned, or None for any other.

    Such a run needs nothing more, and is told so with no command: its working area was taken back
    when it merged or was abandoned, so `judge` there has no copy to read. Merged and abandoned are
    read as `progress` and `runs` read them, the fact present on the record. `stop` and `judge` both
    say it from here, so the two can never read the record differently. This module imports nothing
    of Routemark's at its top but `errors`, so `judge` asks for it with no cycle.
    """
    from . import credentials

    merge = account.get("merge")
    if merge is not None:
        commit = merge.get("commit") if isinstance(merge, dict) else None
        as_ = f", as {credentials.redact(str(commit))}" if commit else ""
        return f"Run {run_id} merged already{as_}, so nothing more is needed."
    abandoned = account.get("abandoned")
    if abandoned is not None:
        at = abandoned.get("at") if isinstance(abandoned, dict) else None
        when = f" at {credentials.redact(str(at))}" if at else ""
        return f"Run {run_id} was abandoned{when}, so nothing more is needed."
    return None


def copy_gone(run_id: str, account: dict) -> str | None:
    """The one sentence for a run whose working copy went with a later attempt of its chain, or None.

    A later attempt that carried this run on in the SAME private copy is the run the record names as
    `resumed_as`: `delegate` writes it on this run only when that attempt takes the chain's copy
    over, never for a fresh copy. When that attempt has given the work back
    (`judge.gave_its_work_back`, the one rule the `--after` gate and `progress._holds_the_chain` use:
    abandoned AND its working area reclaimed, down every attempt that carried it on in turn), the
    chain's copy was taken back with it, and this run stands for its chain again with nothing left to
    be judged from (the founder's decision 3 of 2026-10-03, evening, B). Read from the records alone,
    never from a path in one. A run that merged or was abandoned is `over_already`'s, and None here.
    `runs` and `judge` both say it from here. One sentence, no command, like `over_already`.
    """
    from . import credentials, judge

    if over_already(run_id, account) is not None:
        return None
    later = account.get("resumed_as")
    if not isinstance(later, str) or not judge.gave_its_work_back(later):
        return None
    return (f"Run {run_id}'s working copy is gone: run {credentials.redact(later)} carried it on in the "
            "same copy and was abandoned, and the copy was taken back with it.")


def after_a_copy_gone(run_id: str, account: dict) -> tuple[str, bool]:
    """What `judge` says after `copy_gone`'s sentence, and whether it names two ways on (ROU-104).

    Such a run cannot be judged again. One that WAS judged can still be carried on:
    `routemark delegate --after` it makes a fresh copy that starts with the files of its judged
    result (DELEG-8, the round of 2026-10-08), so its line names both ways on, in the words the
    founder agreed on 2026-10-08. The carry-on is the continuation Routemark already builds and
    prints after a failed review (`merge._the_continuation`), never a second spelling of it. A run
    that was never judged has nothing to carry and keeps the line it had, abandon alone. So does
    one whose record names no project: `delegate --after` carries a run on only on the project its
    record names, so there is no command to print and no folder is guessed.

    Judged is read as `runs._waits_on` reads it, a `judgement` on the record; the project is the
    one on the record, through the builder's own remover and quoting. `judge` says this and `wait`
    says it as `judge` does; `routemark runs` and the console list the run from `runs._waits_on`.
    """
    from . import merge  # merge reaches judge, which imports this module: asked for where it is used

    abandon = f"`routemark abandon --run {run_id}`"
    project = account.get("project")
    if not isinstance(account.get("judgement"), dict) or not isinstance(project, str) or not project:
        return ("It cannot be judged again without that copy. Abandoning it takes it off the list of "
                f"runs waiting for a decision: {abandon}."), False
    carry_on = merge._the_continuation(Path(project), run_id)
    return ("It cannot be judged again without that copy. There are two ways on. To carry on from what "
            f"was judged, in a fresh copy: `{carry_on}`. To take it off the list of runs waiting for a "
            f"decision: {abandon}."), True


def _next_after_a_run_that_is_over(run_id: str, account: dict) -> str:
    """Judge it if it did work, abandon it if not -- the one answer, filled in.

    `diagnose.did_work` is the ONLY answer to "did this run do work"; nothing
    here weighs in with a second one. A run whose record says it merged or was
    abandoned is told so (`over_already`), with no command.
    """
    from . import diagnose

    over = over_already(run_id, account)
    if over is not None:
        return over
    if diagnose.did_work(account):
        return f"routemark judge --run {run_id}"
    return f"routemark abandon --run {run_id}"


def _a_change_of_course(run_id: str, account: dict) -> str:
    """The continuation that carries a stopped run on with a new instruction, filled in (DELEG-8).

    Offered only beside `judge`, for a run that did work -- `diagnose.did_work`,
    the one answer, asked by the caller. A run that did nothing has nothing to
    carry on and keeps `abandon` alone. The project is the one on the run's
    record, redacted and quoted for a shell; the file is the Controller's to
    write, so it is a named blank, `"$INSTRUCTION_FILE"`, in double quotes so the
    line pastes (the founder's decision 2 of 2026-10-03, evening), and
    `_the_blanks_in_a_change_of_course` says what it stands for.
    """
    from . import credentials

    project = account.get("project")
    where = (shlex.quote(credentials.redact(project)) if isinstance(project, str) and project
             else '"$PROJECT_FOLDER"')
    return f'routemark delegate --project {where} --after {run_id} --instruction "$INSTRUCTION_FILE"'


def _the_blanks_in_a_change_of_course(account: dict) -> str:
    """The sentence beside `_a_change_of_course`: what each of its named blanks stands for."""
    project = account.get("project")
    if isinstance(project, str) and project:
        return ("$INSTRUCTION_FILE stands for a file holding your new instruction as plain text, and goes in "
                "place of the variable.")
    return ("$INSTRUCTION_FILE stands for a file holding your new instruction as plain text and $PROJECT_FOLDER "
            "for the project's folder, and each goes in place of its variable.")


def _the_harness_has_ended(account: dict) -> bool:
    """Whether the record says the harness ended: `harness_ended`, written with its facts the moment it did."""
    ended = account.get("harness_ended") if isinstance(account, dict) else None
    return isinstance(ended, str) and bool(ended)


def _finishing_its_own_checks(run: str, account: dict, prime: str) -> tuple[str, str]:
    """A stop that finds the harness ended and Routemark finishing its own checks: what is true, and what next.

    Never `abandon`: the run's record ends in a moment, and what to do then is `wait`'s to name
    from `diagnose.did_work`, the one answer.
    """
    from . import credentials

    at = credentials.redact(str(account.get("harness_ended")))
    return (f"Run {run}'s harness ended at {at}, and what it did is on the run's record. Routemark is "
            "finishing its own checks of the copy (the credential scans of what can merge and of what the "
            "harness said), which a stop does not cut short, so nothing was signalled and no stop is "
            f"recorded.{prime}",
            f"`routemark wait --run {run}` waits for the run's record to end and then names the next command.")


def _it_had_already_ended(run: str, fresh: dict, prime: str) -> tuple[str, str]:
    """The stop reached the process after its harness had ended on its own: nothing was stopped."""
    from . import credentials

    at = credentials.redact(str(fresh.get("harness_ended")))
    ended = fresh.get("ended")
    then = (f"the run's record ended at {credentials.redact(str(ended))}" if ended
            else "that process has gone without recording the run's end")
    return (f"Run {run}'s harness had already ended at {at} when the stop reached its `routemark delegate` "
            f"process, which was finishing Routemark's own checks of the copy; {then}. Nothing was "
            f"stopped, and no stop is recorded.{prime}",
            _next_after_a_run_that_is_over(run, fresh))


def _stopped_and_not_recorded(run: str, pid, cannot: str, prime: str) -> tuple[str, str]:
    """The stop was sent and the process ended, and the home cannot be written: this command's own words.

    `stop` writes nothing until the process it signalled is gone, so a home it may not write is first
    met at the lock it takes to record who stopped the run. The words every other command says there
    ("Nothing was started and nothing was recorded", then "run it outside that sandbox") would be
    untrue and would send a stop to be run twice: the run WAS stopped, and the one thing not done is
    the record of who stopped it. So `stop` has two sentences of its own (the founder's, 2026-10-08,
    ROU-104), around `cannot`, the clause `state.a_first_write_in` builds: which home, and the
    operating system's own words. Nothing more is needed to stop the run, so no command is said to
    run again.

    What the delegate left on its way out is read first: reading needs no write. Where its harness
    had ended on its own before the stop reached it, nothing was stopped and there is no stop to
    record, which is said as it is under the lock (`_it_had_already_ended`). Where its record says
    it was interrupted, that is said; where it does not (the delegate could not write either, or
    was gone before it could), the sentence about the record is left out, because Routemark states
    what it read.
    """
    from . import judge

    try:
        _, left = judge._read(run)
    except Problem:
        left = {}
    if _the_harness_has_ended(left) and "interrupted" not in left:
        return _it_had_already_ended(run, left, prime)
    interrupted = " The run's own record says it was interrupted." if "interrupted" in left else ""
    return (f"Run {run} was stopped: the stop was sent to pid {pid} and the process ended. {cannot}, so who "
            f"stopped it was not recorded.{interrupted}",
            f"Nothing more is needed to stop it. To see where it stands: `routemark progress --run {run}`.")


def _at_a_terminal() -> bool:
    return sys.stdin is not None and sys.stdin.isatty()


def _login_name() -> str | None:
    try:
        return getpass.getuser() or None
    except Exception:  # no account name to be had: never a reason for a stop to fail
        return None


def who_stopped(by) -> str:
    """Whose stop the record says it was: `--by` as given; else the person logged in, when a
    terminal is there; else the Controller.

    The default was "the Controller" whatever was true. On 2026-09-23 the founder stopped a run
    from his own terminal, the record said the Controller had, and the Controller, reading it
    later, reported the run "killed by an unexplained SIGTERM". A stop is a person's verb
    (OBS-6): at a terminal the person is there to be named.
    """
    from . import credentials

    named = credentials.redact(str(by)).strip() if by else ""
    if named:
        return named
    if _at_a_terminal():
        name = _login_name()
        if name:
            return credentials.redact(name)
    return "the Controller"


def stop(run_id: str, by: str | None = None, say=print) -> dict:
    """Stop a running attempt at a person's word, and record that it was stopped.

    Returns the facts of the stop for `--json`; says the same in plain lines
    through `say`. Raises `Problem` for every case where nothing is signalled,
    and for a stop that was sent and could not be recorded.
    """
    from . import credentials, diagnose, judge, progress

    run = judge.a_run_id(run_id)
    who = who_stopped(by)

    _, account = judge._read(run)
    prime = _prime_note(account)

    if account.get("ended"):
        raise Problem(
            f"Run {run} already ended at {account['ended']}, so there is no process of "
            f"Routemark's to stop.{prime}",
            f"{_next_after_a_run_that_is_over(run, account)}",
        )
    if account.get("direct"):
        raise Problem(
            f"Run {run} is work the Controller did itself, not a delegation: there is no process "
            f"of Routemark's to stop.{prime}",
            f"Record that it is finished with `routemark direct end --run {run}`.",
        )

    process = account.get("delegate_process")
    alive = progress._is_alive(process)
    pid = process.get("pid") if isinstance(process, dict) else None

    if alive is not False and _the_harness_has_ended(account):
        # The MacBook trial of 2026-09-29: the harness has ended and its facts are on the record;
        # what is still running is Routemark's own check of the copy. There is nothing of the
        # delegate's left to stop, so nothing is signalled and no stop is recorded.
        raise Problem(*_finishing_its_own_checks(run, account, prime))

    if alive is None:
        by_hand = (f" Look with `ps -p {pid} -o lstart=,command=`, and if it is yours, `kill {pid}`."
                   if isinstance(pid, int) and pid > 0 else "")
        raise Problem(
            f"Routemark cannot tell whether the `routemark delegate` process of run {run} is still "
            f"its own, so it will not signal a process it cannot prove it started.{prime}",
            f"Read `routemark progress --run {run}` for what is known.{by_hand}",
        )
    if alive is False:
        raise Problem(
            f"The `routemark delegate` process of run {run} is not there any more, so there is "
            f"nothing to stop.{prime}",
            f"{_next_after_a_run_that_is_over(run, account)}",
        )

    # alive is True: pid is a proven, positive int -- the one case that signals.
    # The alive-test above and the signal below are separate calls, and a run
    # can finish in the instant between them. Ask once more, immediately before
    # signalling: `_is_alive` is True only while the pid still wears the start
    # time this run recorded, so a pid the machine has since handed to another
    # process reads False here and is never signalled -- the one thing this
    # command must never do (OBS-6). What is left is the vanishing window
    # between this check and `os.kill`, and a pid that has simply gone in it
    # raises ProcessLookupError, which is the same "nothing to stop" as above,
    # never a signal to anyone else and never a traceback.
    if progress._is_alive(process) is not True:
        raise Problem(
            f"The `routemark delegate` process of run {run} ended as the stop was about to be "
            f"sent, so there is nothing to stop.{prime}",
            f"{_next_after_a_run_that_is_over(run, account)}",
        )
    say(f"Stopping run {run}: sending SIGTERM to pid {pid}, the `routemark delegate` process this "
        "run recorded. Its own handler carries the stop to the harness and everything the harness "
        f"started.{prime}")
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        raise Problem(
            f"The `routemark delegate` process of run {run} ended as the stop was sent, so there "
            f"is nothing to stop.{prime}",
            f"{_next_after_a_run_that_is_over(run, account)}",
        ) from None
    except OSError as error:
        # Any other signalling error -- a PermissionError above all -- means the pid
        # is no longer a process Routemark may signal, the likeliest cause being that
        # it ended and was handed to another owner in the instant since the check.
        # Routemark did not stop this run and will not record a stop it cannot vouch
        # for, and nothing of anyone else's was signalled. Never a traceback: `main`
        # catches only Problem and Refusal.
        raise Problem(
            f"Routemark could not send the stop to pid {pid} for run {run} "
            f"({type(error).__name__}), so it did not stop it and records no stop it cannot "
            f"vouch for.{prime}",
            f"See `routemark progress --run {run}` for what is known, and `routemark runs` for "
            "what is still going.",
        ) from None

    if not _gone(process, progress):
        _, now = judge._read(run)
        if _the_harness_has_ended(now) and "interrupted" not in now:
            # The harness ended on its own before the stop reached it, and what took the signal is
            # Routemark's own check of the copy, which a stop does not cut short.
            message, then = _finishing_its_own_checks(run, now, prime)
            raise Problem(f"SIGTERM was sent to pid {pid}, the `routemark delegate` process of run {run}, "
                          f"and it is still there after {GONE_WITHIN}s. {message}", then)
        raise Problem(
            f"SIGTERM was sent to pid {pid}, the `routemark delegate` process of run {run}, but it "
            f"is still there after {GONE_WITHIN}s, so the stop is not yet on the record.{prime}",
            f"Send it again with `routemark stop --run {run}`: a second stop is you saying it "
            "again, which its handler turns into SIGKILL to the harness.",
        )

    # The delegate wrote run.json whole on its way out; read that and add the
    # stop beside the interruption it recorded. Under the same lock a verdict
    # and a capture take, so nothing writes the record out from under it. The
    # lock is the first thing this command writes in the home, and it comes
    # AFTER the stop: a home that cannot be written is said in this command's
    # own words, never as "Nothing was started".
    def not_recorded(cannot: str):
        raise Problem(*_stopped_and_not_recorded(run, pid, cannot, prime)) from None

    with judge._locked(run, say, unwritable=not_recorded):
        record_dir, fresh = judge._read(run)
        if _the_harness_has_ended(fresh) and "interrupted" not in fresh:
            # The harness had ended on its own before the stop reached the process: the stop
            # stopped nothing, so none is recorded (a `stopped` there would take a run that failed
            # out of the failures `diagnose.failed` counts).
            raise Problem(*_it_had_already_ended(run, fresh, prime))
        fresh["stopped"] = {"at": _now(), "by": who, "signal": "SIGTERM", "pid": pid}
        judge._write(record_dir, fresh)

    did_work = diagnose.did_work(fresh)
    next_command = _next_after_a_run_that_is_over(run, fresh)
    change_course = _a_change_of_course(run, fresh) if did_work else None
    say(f"Stopped run {run} at {fresh['stopped']['at']} ({who}). {the_harness_stopped_said(fresh)}, "
        f"and what it said up to then is kept.{prime}")
    say(f"Next: {next_command}")
    if change_course:
        say(f"To change its course instead: {change_course}")
        without = progress.without_its_session_said(fresh, change_course)  # DELEG-8, MEAS-9: where the size is known
        if without is not None:
            say(without)
        say(_the_blanks_in_a_change_of_course(fresh))
    return {
        "run": run,
        "pid": pid,
        "signalled": True,
        "stopped": fresh["stopped"],
        "did_work": did_work,
        "next": next_command,
        # Command output (Q-21), never a field on the run's record.
        "change_course": change_course,
    }


def the_harness_stopped_said(fresh: dict) -> str:
    """"The harness was stopped with it", and on an image run its container, by its name, where the delegate's own
    handler recorded that the runtime stopped it (ROU-200; the founder's 4 A of 2026-10-30). Off the record, as data."""
    from .progress import _as_data

    container = (fresh.get("interrupted") or {}).get("container") if isinstance(fresh.get("interrupted"), dict) else None
    if isinstance(container, dict) and container.get("stopped") is True and isinstance(container.get("name"), str):
        return f"The harness was stopped with it, and its container, {_as_data(container['name'], 80)}, by its name"
    return "The harness was stopped with it"


def _gone(process: dict, progress) -> bool:
    """Wait, bounded, for a process this command signalled to be gone.

    Gone is `_is_alive` turning False: the pid is absent, or a different process
    wears it now. None (the machine stopped answering) is not gone, and neither
    is True, so both keep waiting until the bound -- a stop is only recorded
    once Routemark can see the process it signalled is no longer there.
    """
    ended = time.monotonic() + GONE_WITHIN
    while time.monotonic() < ended:
        if progress._is_alive(process) is False:
            return True
        time.sleep(0.02)
    return progress._is_alive(process) is False
