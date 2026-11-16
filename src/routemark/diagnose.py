"""What Routemark reads exactly about how an attempt ended, and nothing it would have to guess (FIX-2, FIX-6).

Four readings of a run's own record, each a fact: whether it did work,
whether it ended by a signal, whether its last call ended in the harness's own
reported error, and whether it failed. None of them reads what a harness or a
model WROTE. Until the who-concludes round (the founder,
2026-09-24) this module also sorted a failure into one of seven causes by
matching words anywhere in the transcript, and wrote advice for each; on the
rounds 2 and 3 night the first pattern tried matched words about logins inside
a file the delegate had READ, and a used-up quota was called "not logged in".
The causes are now the Controller's to name, from the evidence Routemark states
(`progress.evidence_said`) and the full record where it needs to; the usual
ones, with what to do about each, are in the loop skill. Nothing here stops,
runs or records anything.
"""

from __future__ import annotations

import signal as signals


def did_work(account: dict) -> bool:
    """Whether a run got as far as doing work, read off what its own record already holds.

    A run did work when the harness answered with a session id, or reported a
    finished step, or reported any non-zero usage at all. Any one of those
    means the harness ran and the provider answered, so the run may hold a
    result worth judging however it ended -- and nothing may call it one that
    never started (N-1, the MacBook pilot of 2026-09-20).

    The account is the run's record as `delegate` builds it: `session` and
    `usage` come from the harness's adapter (`adapter.read`), and `usage`
    carries `steps`. It is read, never written, and a record that says none of
    these things is a run that did nothing, which is a different answer from
    not knowing.
    """
    if not isinstance(account, dict):
        return False
    if account.get("session"):
        return True
    return _any_reported(account.get("usage"))


def _any_reported(usage) -> bool:
    """Any non-zero number the harness reported, including the nested cache counts."""
    if not isinstance(usage, dict):
        return False
    for value in usage.values():
        if isinstance(value, dict):
            if _any_reported(value):
                return True
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and value:
            return True
    return False


def ended_by_signal(exit_code: int | None) -> str | None:
    """How a run ended when its exit code is a signal: "ended by signal 15 (SIGTERM)", else None.

    A negative exit code is the signal the harness died of (see
    routemark.delegate._launch). It is a fact about how the run ended, said in
    words beside the number; it is never a category and never anybody's fault.
    """
    if not isinstance(exit_code, int) or isinstance(exit_code, bool) or exit_code >= 0:
        return None
    number = -exit_code
    try:
        name = signals.Signals(number).name
    except ValueError:
        return f"ended by signal {number}"
    return f"ended by signal {number} ({name})"


def ended_in_error(account: dict) -> bool:
    """Whether the harness's own machine-readable output says its LAST call ended in an error.

    A field the harness reports, set by its adapter as `ended_in_error` (Codex's review of the
    who-concludes round, C4 and C6): each adapter says which of its harness's own events means
    it. Never read off words. An error the harness carried on from -- a retry that then finished
    a call -- is not how it ended.
    """
    return isinstance(account, dict) and account.get("ended_in_error") is True


def failed(account: dict) -> bool:
    """Whether a delegated attempt that has ended failed: its exit code was not 0, it did no work,
    or its last call ended in the harness's own error.

    FIX-2 as the founder reworded it (2026-09-24): "When a run fails, or ends
    having done no work". An exit code is one harness's opinion -- Prime exits
    0 on a provider's refusal, and no flag changes that -- so a run that did no
    work failed whatever its exit code said, and no words are read to decide it.
    For the same reason a run whose LAST call ended in the harness's own
    reported error failed, however much work came before it (`ended_in_error`):
    the same refusal after work exits 0 there too.
    A harness that was never found, or never started, has no exit code of 0 to
    give, and failed. A run that did work and exited non-zero failed too; what
    it left may still be worth judging, which is `did_work`'s to say.

    Not a failure: a run still going (no `ended`), a run a person stopped
    (`interrupted`, `stopped`), a run held at its budget (`held`, DELEG-11: read
    exactly as a stop by hand is, nobody's fault, not counted), and the
    Controller's own work (`direct`). A `diagnosis` on a record written before
    this round is not read at all.
    """
    if not isinstance(account, dict) or not account.get("ended"):
        return False
    if "interrupted" in account or "stopped" in account or "held" in account or account.get("direct"):
        return False
    return account.get("exit_code") != 0 or not did_work(account) or ended_in_error(account)
