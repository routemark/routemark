"""Merging a judged result: exactly the tree that was judged, or its change on top of a branch that moved.

An error here is silent and irreversible, so the whole of it is built to be
checked rather than trusted. The tree comes out of the Controller's own object
store, the one `judge` wrote; neither the delegate's copy nor the export is read
here at all. The commit is built with `commit-tree` over that tree id, so no
working directory is ever staged and none can contribute a byte, and its tree is
read back before the branch moves. The branch moves with a compare-and-swap from
the commit that tree was built on (MERGE-1).

When the branch has moved since the attempt started, what merges is the judged
change -- the start commit to the judged tree -- applied three ways on top of
where the branch is now, in the Controller's own store and never in the user's
repository; that combined tree is captured on the run, scanned and put through
the project's checks before it merges, and the run records the commit it merged
on top of (MERGE-1 as reworded on 2026-09-23, DELEG-3). The charter's "What
merges is exactly what was judged" holds in that sense. A conflict, or a check
that fails on the combined tree, merges nothing and names the continuation that
brings the work up to date (DELEG-8). A combined tree that is the branch's own
tree merges nothing either, before any check, and offers the abandon command:
the branch already holds the change (ROU-197, the founder, 2026-10-22).

It happens at all only with a passed review of that same tree and every
non-blocking finding accepted with a reason, or the user's explicit, named
waiver, which is an exception to the review and to nothing else (MERGE-2,
JUDGE-4). Either way, a check that did not exit 0 on the judged result, or
could not run at all, is accepted on the merge with a reason, as a finding
is, and until each one is nothing merges: the waiver does not cover a check
(the founder, 2026-10-08). After the branch has moved, the checks that count
are the combined tree's, which must all pass.

A credential hit the attempt brought in, or a scan that could not
finish, stops it whatever else is true (one the start commit already held,
unchanged, is said and does not): the only thing past that is the user, named
and in person, clearing every one of the scan's findings in the same call, one at a time, each
with a reason kept on the run, and naming the captured result whose numbering
they read, because a result captured again is numbered afresh (SAFE-4).
A waiver and a clearing are the user's, in person, and a name on a command is
something a Controller can type: each works only when a person is at a real
terminal, which the command line establishes and hands in (AUTO-4).
Afterwards -- and after an abandoned
attempt -- the copy, the store and the export are scanned once more and
removed, while the run's record stays as the track record (MERGE-3). A working
area `clean_up` finds that no run record owns is scanned before it goes too,
and what is found is said and handed back: there is no run to record it on,
which is what makes it an orphan, so saying it is all that happens.

Every path here is the state home plus the run's own id, and the id is checked
before it becomes one: on an open project the record is a file a delegate can
reach, and what this module does to a path is delete it.
"""

from __future__ import annotations

import fcntl
import os
import re
import shlex
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from . import asks, copy, credentials, harnesses, judge, measure, progress, project, runs, skills, state
from .errors import Problem, Refusal
# How every scan of an attempt is compared with the start commit, how what was
# already there is said, and what can merge read by the start commit's ignore
# rules: one rule and one sentence each, never a second reading (SAFE-4; the
# two scans of the same work disagreed in pilot 2 because they were two).
from .delegate import already_there_in_words, scan_against_the_start, scan_what_can_merge
# The lock judge takes on a run, and the way it reads and writes a run's record,
# imported rather than built again: one lock on the record, the store and the
# export, and one writer, not two of each that agree by accident. The lock waits
# for whoever holds it and never refuses; the writer replaces the record whole
# or not at all (U5).
from .judge import _locked, _read, _record_dir, _write

# Who a commit is by when the repository does not say. Routemark made it, and
# saying so is better than borrowing a name from somewhere the user did not set.
ROUTEMARK = ("Routemark", "routemark@localhost")

# What a merge leaves behind in the working area, beside the copy itself. The last is an open
# project's ask folder (OBS-4): a sandboxed chain's is inside its box, and goes with it.
LEAVINGS = (judge.OBJECTS, judge.JUDGED, judge.BUILDING, judge.REPLACED, judge.CHECKS, asks.ASK)

# An unfinished git operation in the target: moving the branch under one would
# have the operation move it back, quietly undoing the merge.
IN_PROGRESS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "REBASE_HEAD",
               "rebase-merge", "rebase-apply", "sequencer")

NO_RUN_RECORD = "(work with no run record)"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --- SAFE-4: nothing merges past a credential the user has not cleared -------

# What the remover puts in a credential's place. Matched here so that a name or
# a reason which is nothing but a credential is not mistaken for one that says
# something: after the removal there would be a word left ("removed") that the
# user never wrote.
REMOVED = credentials.REMOVED


def _in_the_users_own_words(given, what: str, how: str) -> str:
    """A string the user typed, redacted, which still says something of their own.

    Not coerced: a number, None or an object is not a name or a reason, and
    `str()` on one would quietly turn it into text nobody wrote. What is left
    after the remover has been through it has to carry something besides the
    removal itself, or a pasted credential would stand as the name of the
    person accountable for clearing a credential finding (U2, SAFE-4).
    """
    if not isinstance(given, str):
        raise Problem(f"{what} has to be text. {type(given).__name__} is not.", how)
    said = credentials.redact(given).strip()
    if not said:
        raise Problem(f"{what} is missing.", how)
    if not any(letter.isalnum() for letter in said.replace(REMOVED, "")):
        raise Problem(
            f"{what} is a credential, or nothing that reads as words. Routemark removed what it "
            "recognised and there is nothing left that you wrote.",
            how,
        )
    return said


# What only the user can say goes in a printed command as a shell variable in capitals, inside
# double quotes, never as English in angle brackets: a shell reads `<why>` as a redirect, and
# inside double quotes `"<why>"` is no redirect but runs, and records the placeholder as the
# reason (the founder's decision 2 of 2026-10-03, evening). One reason a finding, so one variable
# a finding: a single variable for every one would force one reason on all of them.
def a_clearing_left_blank(number: int) -> str:
    """`N:"$WHY_NOT_A_CREDENTIAL_N"`, credential finding N's clearing with the user's reason left to them."""
    return f'{number}:"$WHY_NOT_A_CREDENTIAL_{number}"'


def an_acceptance_left_blank(number: int) -> str:
    """`N:"$WHY_N"`, review finding N's acceptance with the reason left to the user, as `cli` spells it."""
    return f'{number}:"$WHY_{number}"'


def an_accepted_check_left_blank(number: int) -> str:
    """`N:"$WHY_CHECK_N"`, check N's acceptance with the reason left to whoever accepts it."""
    return f'{number}:"$WHY_CHECK_{number}"'


def the_findings_that_can_be_accepted(findings) -> list[int]:
    """The numbers of a review's findings that do not block: the only ones `--accept` takes (JUDGE-4).

    `_the_acceptances` refuses an acceptance of a finding that blocks, so MERGE-2's stop, the line
    `cli` prints under it and the console all offer `--accept` for these numbers and no others.
    """
    return [number for number, finding in enumerate(findings or [], 1)
            if isinstance(finding, dict) and not finding.get("blocking")]


def the_checks_of(judgement) -> list:
    """Every check of a judged result in the order the judgement numbers them: the project's, then the hidden ones.

    Counting from 1, it is the number `cli._say_the_checks` prints beside each one, for `judge`,
    `delegate`'s own judging and `wait` alike, and so the number `--accept-check` takes.
    """
    judgement = judgement if isinstance(judgement, dict) else {}
    return list(judgement.get("checks") or []) + list(judgement.get("hidden_checks") or [])


def the_checks_that_did_not_pass(judgement) -> list[dict]:
    """Each check of the judged result that did not exit 0, with the number the judgement gave it (MERGE-2).

    One that could not run at all has no exit code, and is one of these (the founder's 5 A,
    2026-10-08). A hidden check counts the same as the project's own. Anything on the record that
    is not a check which exited 0 did not pass: it is no evidence that one did.
    """
    return [{"number": number, "command": check.get("command") if isinstance(check, dict) else None,
             "exit_code": check.get("exit_code") if isinstance(check, dict) else None}
            for number, check in enumerate(the_checks_of(judgement), 1)
            if not (isinstance(check, dict) and type(check.get("exit_code")) is int and check["exit_code"] == 0)]


# How a check of a judged result ended, as the record of a merge says it (TEAM-8): three words, never a
# command and never what one printed.
PASSED, DID_NOT_PASS, COULD_NOT_RUN = "passed", "did_not_pass", "could_not_run"


def how_each_check_ended(judgement) -> list[dict]:
    """Each check of a judged result as three facts and nothing else: its number, whether it is a hidden
    one, and how it ended.

    Built on the two readings above and no third: `number` is `the_checks_of`'s, counting from 1, and the
    hidden ones follow the project's own there; one of `the_checks_that_did_not_pass` is `could_not_run`
    where it has no exit code, as `how_a_check_reads` says it, and `did_not_pass` otherwise; every other
    one `passed`. Anything that works on a judgement works on a catch-up's record, which holds its
    checks under the same two keys.
    """
    judgement = judgement if isinstance(judgement, dict) else {}
    own = len(list(judgement.get("checks") or []))
    failed = {check["number"]: check for check in the_checks_that_did_not_pass(judgement)}
    return [{"number": number, "hidden": number > own,
             "result": (PASSED if number not in failed
                        else COULD_NOT_RUN if failed[number]["exit_code"] is None else DID_NOT_PASS)}
            for number in range(1, len(the_checks_of(judgement)) + 1)]


def how_a_check_reads(check: dict) -> str:
    """`1 (`pytest -q`, exit code 1)`, or `3 (`npm test`, could not run)`: a check that did not pass, as it is said.

    Its number, its command as its head (`judge.check_head`), never whole, and how it ended.
    """
    how = "could not run" if check["exit_code"] is None else f"exit code {check['exit_code']}"
    return f"{check['number']} (`{judge.check_head(str(check['command'] or ''))}`, {how})"


def what_a_merge_still_needs(account: dict, judgement: dict, moved: bool = False, waived=False) -> dict:
    """The acceptances a merge of this judged result still needs, by number, read off the run's record.

    `accept`: every finding that does not block, of a review that passed exactly this tree with
    findings (JUDGE-4). None on a waiver's own command: the waiver is an exception to the review.
    `accept_check`: every check that did not pass on the judged result (MERGE-2). None once the
    branch is known to have moved: the checks that count are then the combined tree's, which must
    all pass, and a check red only on the judged tree needs no acceptance.

    The ONE reading of it: MERGE-2's stop and SAFE-4's, the line `cli` prints after a judgement and
    under a stop, `runs` and the console all build their merge commands from this, through
    `the_words_of_a_merge`, so no two of them can ask for different things.
    """
    review = account.get("review") if isinstance(account.get("review"), dict) else {}
    passed_with_findings = (not waived and review.get("tree") == judgement.get("tree")
                            and review.get("verdict") == "pass-with-findings")
    return {"accept": the_findings_that_can_be_accepted(review.get("findings")) if passed_with_findings else [],
            "accept_check": [] if moved else [check["number"] for check in the_checks_that_did_not_pass(judgement)]}


def _one_shell_word(flag: str, number, reason, blank) -> list[str]:
    """`flag N:reason`, the reason as given, or left as that number's named blank when there is none."""
    return [flag, blank(number) if reason is None else shlex.quote(f"{number}:{reason}")]


def the_words_of_a_merge(accept=(), accept_check=(), clear=(), cleared_by=None, tree=None,
                         waiver=None) -> list[str]:
    """What follows `routemark merge --run ID` for every acceptance and clearing a merge is given or still needs.

    The ONE builder of those words, each already as a shell reads it. `accept`, `accept_check` and
    `clear` are (number, reason) pairs: a reason that was given is said back as one shell word,
    and None leaves that number's named blank, a shell variable in capitals inside double quotes
    (never English in angle brackets: the founder's decision 2 of 2026-10-03, evening). A clearing
    carries who clears it (`cleared_by`, or the blank "$YOUR_NAME") and the tree its numbers were
    read on. `waiver` is the waiver as given ({"by", "reason"}), or True for one left blank.
    What is given is NOT redacted here: whoever prints a given reason puts the whole line through
    the remover.
    """
    words: list[str] = []
    for number, reason in accept:
        words += _one_shell_word("--accept", number, reason, an_acceptance_left_blank)
    for number, reason in accept_check:
        words += _one_shell_word("--accept-check", number, reason, an_accepted_check_left_blank)
    for number, reason in clear:
        words += _one_shell_word("--clear-credential", number, reason, a_clearing_left_blank)
    if clear:
        words += ["--cleared-by", '"$YOUR_NAME"' if cleared_by is None else shlex.quote(cleared_by),
                  "--tree", shlex.quote(str(tree))]
    if waiver is True:
        words += ["--waive-review", "--waived-by", '"$YOUR_NAME"', "--reason", '"$WHY"']
    elif waiver:
        words += ["--waive-review", "--waived-by", shlex.quote(waiver["by"]), "--reason", shlex.quote(waiver["reason"])]
    return words


def the_blanks_a_merge_needs(account: dict, judgement: dict, moved: bool = False, waived=False,
                             clear=(), tree=None) -> list[str]:
    """`the_words_of_a_merge` for what this judged result's merge still needs, every reason left blank.

    `waived` makes it the waiver's own command: True leaves the name and the reason blank, and a
    waiver that was given ({"by", "reason"}) is said back as it was given. `clear` is the
    credential findings the command clears, in person, numbered on `tree`: with them the command
    is the user's own, and it carries the acceptances the merge needs besides, so that following
    it does not meet a second stop (SAFE-4's row of 2026-10-08).
    """
    needs = what_a_merge_still_needs(account, judgement, moved=moved, waived=waived)
    return the_words_of_a_merge(accept=[(number, None) for number in needs["accept"]],
                                accept_check=[(number, None) for number in needs["accept_check"]],
                                clear=[(int(one["number"]), None) for one in clear], tree=tree,
                                waiver=waived or None)


def a_merge_command(run_id: str, shell_words: list[str]) -> str:
    """`routemark merge --run ID` and words already as a shell reads them (the named blanks in double quotes)."""
    return " ".join(["routemark", "merge", "--run", shlex.quote(run_id)] + list(shell_words))


def _and(said: list[str]) -> str:
    """`a`, `a and b`, `a, b and c`."""
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


# Each kind of named blank a printed merge command carries: the blank as it is spelt, what ONE of
# them stands for, what each of SEVERAL stands for, and a second blank the same command then has.
_BLANKS = (
    (r'--accept [0-9]+:"\$(WHY_[0-9]+)"',
     "why that finding of the review does not block, in your words",
     "why each of those findings of the review does not block, in your words", ""),
    (r'--accept-check [0-9]+:"\$(WHY_CHECK_[0-9]+)"',
     "why that check not passing is acceptable, in your words",
     "why each of those checks not passing is acceptable, in your words", ""),
    (r'--clear-credential [0-9]+:"\$(WHY_NOT_A_CREDENTIAL_[0-9]+)"',
     "your reason that finding is not a credential",
     "your reason each of those findings is not a credential", ", and $YOUR_NAME for your own name"),
)


def the_blanks_said(command: str) -> list[str]:
    """One sentence for each kind of named blank a printed merge command carries: what it stands for.

    Read off the command itself, so the sentence beside a command can never name a blank the
    command does not have. `--accept N:"$WHY_N"` is a finding of the review, `--accept-check
    N:"$WHY_CHECK_N"` a check that did not pass, and `--clear-credential
    N:"$WHY_NOT_A_CREDENTIAL_N"` a credential finding, cleared by `"$YOUR_NAME"`.
    """
    said = []
    for blank, one, several, and_also in _BLANKS:
        names = ["$" + name for name in re.findall(blank, command)]
        if len(names) == 1 and not and_also:
            said.append(f"{names[0]} stands for {one}, and goes in place of the variable.")
        elif names:
            said.append(f"{_and(names)} {'stands' if len(names) == 1 else 'stand'} for "
                        f"{one if len(names) == 1 else several}{and_also}. Each goes in place of its variable.")
    return said


_ONE_CLEARING_FOR_EACH_FINDING = (
    f"Add --clear-credential {a_clearing_left_blank(1)} for finding 1, and one like it for each finding "
    "`routemark judge` numbered, with your reason it is not a credential in place of each variable")


def _the_clearings(given, cleared_by, on_tree) -> tuple[list[dict], str, str]:
    """SAFE-4's one way past a credential finding: the user, named, clearing each with a reason.

    Only the shape of what was asked for is settled here. Which findings exist
    is the judged result's own scan to say, and that is read inside the lock.

    A number means nothing on its own: it is the place of a finding in the scan
    of one captured result, and a result captured again is scanned afresh, in
    its own order. So a clearing carries the tree its numbers were read on, the
    way a verdict carries the tree it was given on, and the two are compared
    before a single finding is cleared.

    The name and the reasons go through the redactor here, where they come in,
    rather than on the way to the record: they are said as the merge happens,
    and a credential pasted into a reason is a credential in a terminal and a
    log before any record is written (U2).
    """
    # SAFE-4 also says "never in an unattended session". Routemark has no
    # session and no autonomy to ask about (the founder, 2026-09-21): what it
    # can know is whether a person is at a terminal, and `merge` asks that
    # once this has settled what is being cleared, before a finding is cleared
    # and before anything is said (`_only_with_a_person_at_a_terminal`, AUTO-4).
    by = _in_the_users_own_words(
        cleared_by, "The name of the person clearing a credential finding",
        'Give a name, for example --cleared-by "Sam".') if cleared_by is not None else ""
    asked: list[dict] = []
    for entry in given:
        try:
            number, why = entry
        except (TypeError, ValueError):
            raise Problem(
                "Clearing a credential finding is the finding's number and a reason for clearing it.",
                'Give each one as --clear-credential 1:"a test fixture, not a key".',
            ) from None
        if not isinstance(number, int) or isinstance(number, bool):
            raise Problem(
                f"There is no credential finding {number!r}.",
                "Clear the findings `routemark judge` numbered, by those numbers.",
            )
        said = _in_the_users_own_words(
            why, f"The reason for clearing credential finding {number}",
            'Give one, for example --clear-credential 1:"a test fixture, not a key".')
        asked.append({"number": number, "why": said})
    if asked and not by:
        raise Problem(
            "A credential finding is cleared by the user in person, by name, and the run records who.",
            'Add --cleared-by "$YOUR_NAME", with your own name in place of the variable, or take the '
            "credential out of the work instead.",
        )
    if by and not asked:
        raise Problem(
            "A name was given for clearing a credential finding, but no finding was cleared.",
            _ONE_CLEARING_FOR_EACH_FINDING + ", or leave --cleared-by out.",
        )
    if asked and not on_tree:
        raise Problem(
            "Clearing a credential finding needs the tree its numbers were read on: a result captured "
            "again is scanned again, and finding 1 is then whatever that scan found first.",
            'Add --tree "$JUDGED_TREE", with the tree `routemark judge` reported in place of the variable: '
            "the one whose numbered findings you read.",
        )
    if on_tree and not asked:
        raise Problem(
            "A tree was given for clearing a credential finding, but no finding was cleared.",
            _ONE_CLEARING_FOR_EACH_FINDING + ", or leave --tree out.",
        )
    return asked, by, str(on_tree or "")


def _the_cleared(findings: list[dict], asked: list[dict], by: str, tree: str) -> list[dict]:
    """Each clearing matched to the finding it names, as facts to keep on the run.

    Anything that is not a clearing of a finding that is there is loud: a
    number nobody listed, the same one twice. A silent skip would read to the
    user as a finding cleared and leave the merge refused, or worse, let a
    typo stand for a finding they never looked at.

    Each fact carries the tree, so the record says which captured result the
    number was a number of. There is no time on a clearing: the merge record
    around it already says when, and one merge is one moment.
    """
    cleared: list[dict] = []
    for entry in asked:
        number = entry["number"]
        if not 1 <= number <= len(findings):
            raise Problem(
                f"There is no credential finding {number} on the result judged for this run. It has "
                f"{len(findings)}.",
                "Read what `routemark judge` numbered, and clear those findings by those numbers.",
            )
        if any(already["number"] == number for already in cleared):
            raise Problem(f"Credential finding {number} was cleared twice.",
                          "Clear each finding once, with one reason.")
        cleared.append({**findings[number - 1], "why": entry["why"], "by": by, "tree": tree})
    return cleared


def _the_numbers_must_be_of_the_judged_result(run_id: str, judgement: dict, asked: list[dict],
                                              on_tree: str) -> None:
    """A clearing's numbers are the numbering of one captured result, and only that one.

    Without this, a command prepared while reading one capture clears findings
    of another: the delegate writes a real credential, the result is captured
    again and reviewed, and "finding 1" is no longer the fixture the user
    looked at. The same trap `verdict` is held to, and the same answer.
    """
    if not asked or on_tree == judgement["tree"]:
        return
    raise Problem(
        f"The findings numbered {', '.join(str(entry['number']) for entry in asked)} were read on the "
        f"tree {on_tree}, and the result of run {run_id} was captured again since: it is now the tree "
        f"{judgement['tree']}, whose scan has its own findings in its own order.",
        f"Read the numbered findings of {judgement['tree']} (`routemark judge --run {run_id}` reported "
        "them, and the refusal below lists them again), then clear those, naming that tree.",
    )


def _the_scan_of_the_judged_tree_must_be_clean(run_id: str, judgement: dict, asked: list[dict],
                                               by: str, with_the_rest) -> list[dict]:
    """SAFE-4: a hit the attempt brought in, or a file that could not be scanned, blocks until cleared.

    "A hit the attempt brought in, or a file that could not be scanned, blocks
    the merge until the user, named and in person, clears that finding with a
    reason, one finding at a time, recorded on the run. Never in an unattended
    session and never by a review waiver." (SAFE-4, as the founder reworded it
    on 2026-09-23.) The judgement's scan sorted every hit when it was taken:
    its `hits` are what was brought in, and what the start commit already held
    is beside them, said by the caller and never read here.

    Every finding, or none: a merge goes past this only when each hit and each
    thing left unscanned has been cleared in this call. The clearings are this
    call's arguments and nothing keeps them, so a result captured again is
    scanned afresh and its findings have been cleared by nobody.

    A record that is not a scan Routemark's own scanner wrote holds no findings
    at all. Nothing in it can be cleared, and it is not evidence that the result
    is clean either, so it fails closed exactly as it did before.

    This is the one place SAFE-4 stops a merge. A waiver does not reach it, and
    a verdict does not.

    `with_the_rest(findings, tree)` is the caller's: the words of the merge that
    clears those findings on that tree AND carries what the merge needs besides
    (`the_blanks_a_merge_needs`) -- the review's findings to accept, the checks
    that did not pass, a waiver that was given. The clearing command printed
    here is that one, so that following it does not meet MERGE-2's stop next
    (the row parked on 2026-10-08).
    """
    findings = judge.the_findings_of(judgement.get("credential_scan"))
    cleared = [] if findings is None else _the_cleared(findings, asked, by, judgement["tree"])
    still_open = [] if findings is None else [
        one["number"] for one in findings
        if not any(entry["number"] == one["number"] for entry in cleared)]
    if findings is not None and not still_open:
        return cleared  # a clean scan, or every one of its findings cleared in person

    said = ([judge.how_a_finding_reads(one) for one in findings] if findings else
            ["the record does not hold a scan of the result that Routemark's own scanner wrote"])
    left = (f". Still open: {', '.join(str(number) for number in still_open)}" if cleared else "")
    # The tree is in the command because the numbers above are that tree's.
    command = "" if findings is None else a_merge_command(run_id, with_the_rest(findings, judgement["tree"]))
    besides = [said for said in the_blanks_said(command) if "$WHY_NOT_A_CREDENTIAL_" not in said]
    clearing = ("" if findings is None else
                f" Or clear each of them yourself, one at a time: `{command}`. Every finding is cleared in "
                "the one command, so the ones you have already given a reason for go in again."
                + ("" if not besides else " The command carries what this merge needs besides the clearing: "
                   + " ".join(besides)))
    raise Refusal(
        "SAFE-4",
        f"the result judged for run {run_id} does not have a clean credential scan: " + "; ".join(said)
        + left + ". Merging it would put that into the project's history, where it cannot be taken back.",
        "Take the credential out of the work (or the file that could not be scanned), then capture the "
        "result again with `routemark judge` and review it, or start a new attempt." + clearing
        + " A review waiver does not clear one of these, and neither does a verdict. It is never done "
        "for you.",
    )


# --- MERGE-2 and JUDGE-4: a passed review, accepted findings, or a waiver ----


def _the_waiver(given) -> dict | None:
    """A waiver is a person's name and their reason. Anything less is not one.

    Both go through the redactor here, where they come in, rather than on the
    way to the record: they are said as the merge happens, and a credential
    pasted into a reason is a credential in a terminal and a log before any
    record is written (U2).
    """
    if given is None:
        return None
    by = credentials.redact(str(given.get("by") or "")).strip()
    reason = credentials.redact(str(given.get("reason") or "")).strip()
    if not by or not reason:
        raise Problem(
            "A review waiver says who is waiving the review and why.",
            'Give both, for example --waive-review --waived-by "Sam" --reason "I read it myself".',
        )
    return {"by": by, "reason": reason, "at": _now()}


def _the_acceptances(review: dict | None, asked) -> list[dict]:
    """JUDGE-4: findings that do not block, accepted one by one, each with a reason."""
    findings = (review or {}).get("findings") or []
    accepted: list[dict] = []
    for entry in asked:
        try:
            number, reason = entry
        except (TypeError, ValueError):
            raise Problem("An acceptance is a finding's number and a reason for accepting it.",
                          'Give each one as --accept 2:"the empty case cannot happen here".') from None
        if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= len(findings):
            raise Problem(
                f"There is no finding {number!r} on this review. It has {len(findings)}.",
                "Read the review with `routemark judge`'s record, and accept the findings it lists.",
            )
        if any(already["finding"] == number for already in accepted):
            raise Problem(f"Finding {number} was accepted twice.", "Accept each finding once.")
        finding = findings[number - 1]
        if finding.get("blocking"):
            raise Problem(
                f"Finding {number} blocks a merge, so it cannot be accepted at merge: "
                f"{finding.get('text')}",
                "Fix it and judge the attempt again. A blocking finding is not accepted in passing; "
                "if it is to be merged anyway, that is an explicit, named waiver of the review.",
            )
        # Redacted here, where it comes in: the reason is said as the merge
        # happens, long before anything is written down (U2).
        said = credentials.redact(str(reason)).strip()
        if not said:
            raise Problem(f"Accepting finding {number} needs a reason.",
                          'Give one, for example --accept 2:"the empty case cannot happen here".')
        accepted.append({"finding": number, "text": finding.get("text"),
                         "reason": said, "at": _now()})
    return accepted


def _the_accepted_checks(judgement: dict, asked) -> list[dict]:
    """JUDGE-4: checks that did not pass, accepted one by one, each with a reason, as a finding is.

    Shaped and checked the way `_the_acceptances` treats a finding's. Anything that is not an
    acceptance of a check that did not pass on the judged result is loud: a number that is no
    check of it, the same one twice, a check that passed, no reason. A silent skip would read as
    a check accepted and leave the merge stopped, or let a typo stand for a check nobody looked at.
    The reason is redacted here, where it comes in (U2). Each one kept is the check's number, its
    command and the reason, with the time.
    """
    ran = the_checks_of(judgement)
    did_not_pass = {check["number"]: check for check in the_checks_that_did_not_pass(judgement)}
    accepted: list[dict] = []
    for entry in asked:
        number, reason = entry if isinstance(entry, (tuple, list)) and len(entry) == 2 else (entry, None)
        if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= len(ran):
            raise Problem(
                f"There is no check {number!r} on the result judged for this run. It has {len(ran)}.",
                "Read what `routemark judge` numbered, and accept the checks that did not pass by those "
                'numbers, for example --accept-check 2:"it needs a port the sandbox keeps closed".',
            )
        if any(already["check"] == number for already in accepted):
            raise Problem(f"Check {number} was accepted twice.", "Accept each check once.")
        if number not in did_not_pass:
            raise Problem(
                f"Check {number} passed on the judged result, so there is nothing of it to accept.",
                "Accept only the checks that did not pass, by the numbers `routemark judge` gave them.",
            )
        said = credentials.redact(str(reason if reason is not None else "")).strip()
        if not said:
            raise Problem(f"Accepting check {number} needs a reason.",
                          'Give one, for example --accept-check 2:"it needs a port the sandbox keeps closed".')
        accepted.append({"check": number, "command": did_not_pass[number]["command"],
                         "reason": said, "at": _now()})
    return accepted


# MERGE-2's one rule sentence, said after every reason that stop gives (the founder, 2026-10-08).
A_RUN_MERGES_ONLY = (
    "A run merges only after a review has passed the result that was judged and every finding it raised has "
    "been accepted, or after the user has waived the review in person; and, either way, only after every check "
    "that did not pass has been accepted with a reason.")


def _what_the_review_stops(account: dict, judgement: dict, accepted: list[dict],
                           waiver: dict | None) -> tuple[str | None, list[int] | None]:
    """The review's part of MERGE-2: why the review does not allow this merge, or None when it does.

    With it, the numbers of the findings an acceptance is offered for, once a passed review of
    this exact tree gave them; None until then.
    """
    if waiver is not None:
        return None, None  # the waiver is an exception to the review, and to nothing else
    review = account.get("review")
    findings = (review or {}).get("findings") or []
    outstanding = [str(number) for number in range(1, len(findings) + 1)
                   if not any(entry["finding"] == number for entry in accepted)]
    numbered = None  # the numbers of the findings to accept, once a passed review of this tree gave them
    if not review:
        # `review` is the Controller's and the only one read here. An adversarial
        # review is recorded beside it and is never the review a merge needs
        # (JUDGE-5), and "nobody has reviewed it" would be untrue to somebody
        # who has just recorded one.
        beside = _the_adversarial_reviews(account)
        why = ("nobody has reviewed it" if not beside else
               f"the Controller has not reviewed it. The {len(beside)} adversarial review(s) on record "
               "stand beside the Controller's review and never in its place")
    elif review.get("tree") != judgement["tree"]:
        why = (f"the verdict on record is on the tree {review.get('tree')}, and the result now judged is "
               f"the tree {judgement['tree']}, so nobody has reviewed what would merge")
    elif review.get("verdict") not in ("pass", "pass-with-findings"):
        # Fails closed: a failed verdict, and anything that is not a verdict at all.
        # Named by the facts the review records (JUDGE-5); the free-text note, if
        # the reviewer left one, comes after them.
        who = " ".join(str(review.get(fact)) for fact in ("harness", "model") if review.get(fact))
        note = review.get("reviewer")
        why = f"its verdict is {review.get('verdict')!r} ({who}{': ' + note if note else ''})"
    elif outstanding:
        why = (f"the review passed with {len(findings)} finding(s) and "
               f"{len(outstanding)} of them {'has' if len(outstanding) == 1 else 'have'} not been "
               "accepted: " + ", ".join(outstanding))
        # Only a finding that does not block can be accepted (`_the_acceptances`); where every one
        # blocks there is no accept line to offer, and the review again or the waiver is what is left.
        numbered = the_findings_that_can_be_accepted(findings)
    else:
        return None, None
    return why, numbered


def _the_review_must_allow_this(run_id: str, account: dict, judgement: dict, accepted: list[dict],
                                waiver: dict | None, cleared: list[dict],
                                accepted_checks: list[dict] | None) -> None:
    """MERGE-2: a passed review of this exact tree, or the user's explicit, named waiver; and, either way,
    every check that did not pass on the judged result accepted with a reason (JUDGE-4).

    One stop at a time, and one place it is built. The review's part is asked first, as it always
    was (`_what_the_review_stops`). When the review allows the merge, or is waived, the checks'
    part is asked: a waiver is an exception to the review and to nothing else, so it does not
    cover a check that did not pass (the founder's 6 A of 2026-10-08), and neither does a passed
    review. `accepted_checks` is None when the branch has moved: the checks that count are then
    the combined tree's, which must all pass (`_every_check_passed_on_the_combined_tree`), and a
    check that was red only on the judged tree needs no acceptance.

    Whichever part stops it, every merge command the stop prints carries everything that merge
    still needs, so that following it does not meet this stop a second time: under the review's
    part a blank for each check that did not pass, and under the checks' part the merge as it was
    asked for, with a blank for each check nobody accepted.
    """
    why, numbered = _what_the_review_stops(account, judgement, accepted, waiver)
    did_not_pass = [] if accepted_checks is None else the_checks_that_did_not_pass(judgement)
    not_accepted = [check for check in did_not_pass
                    if not any(entry["check"] == check["number"] for entry in accepted_checks or [])]
    if why is None and not not_accepted:
        return
    # Clearings are this call's arguments and nothing keeps them (SAFE-4).
    cleared_again = (" The credential findings you cleared in this command are not kept: give the same "
                     "`--clear-credential`, `--cleared-by` and `--tree` again on that merge." if cleared else "")
    if why is None:
        why, then = _the_checks_must_be_accepted(run_id, judgement, accepted, waiver, cleared,
                                                 accepted_checks, not_accepted)
    else:
        then = _the_review_first(run_id, judgement, numbered, accepted, did_not_pass) + cleared_again
    raise Refusal("MERGE-2", f"run {run_id} cannot merge because {why}. Nothing was merged. {A_RUN_MERGES_ONLY}",
                  then)


def _the_checks_must_be_accepted(run_id: str, judgement: dict, accepted: list[dict], waiver: dict | None,
                                 cleared: list[dict], accepted_checks: list[dict],
                                 not_accepted: list[dict]) -> tuple[str, str]:
    """MERGE-2's words when a check that did not pass has not been accepted: why, and the command filled in.

    The command is the merge as it was asked for -- every acceptance, clearing and waiver given,
    said back through the remover -- with a blank for each check nobody accepted, so it is all
    that merge needs.
    """
    one = len(not_accepted) == 1
    why = (f"{len(not_accepted)} of its checks did not pass on the judged result and "
           f"{'has' if one else 'have'} not been accepted: "
           + ", ".join(how_a_check_reads(check) for check in not_accepted))
    command = credentials.redact(a_merge_command(run_id, the_words_of_a_merge(
        accept=[(entry["finding"], entry["reason"]) for entry in accepted],
        accept_check=[(entry["check"], entry["reason"]) for entry in accepted_checks]
        + [(check["number"], None) for check in not_accepted],
        clear=[(entry["number"], entry["why"]) for entry in cleared],
        cleared_by=cleared[0]["by"] if cleared else None, tree=judgement["tree"], waiver=waiver)))
    stands = (f"$WHY_CHECK_{not_accepted[0]['number']} stands" if one else "each $WHY_CHECK stands")
    return why, (f"Accept {'it' if one else 'each one'} on the merge, by the number the judgement gave it: "
                 f"`{command}`, where {stands} for why that check not passing is acceptable, in your words.")


def a_verdict_in_words(run_id: str, judgement: dict) -> str:
    """The verdict on this run's judged tree, as `routemark verdict` takes it, with its named blanks said.

    The ONE place it is worded for a stop: MERGE-2's review part and TEAM-5's floor ask for it the same way.
    """
    # What Routemark cannot know is a shell variable, not English in angle
    # brackets: a shell reads `<the` as a redirect, so a line with one in it
    # cannot be pasted at all, and `"<why>"` in double quotes runs and records
    # the placeholder as the reason. A choice among fixed words is a variable
    # too, with the words said beside the command.
    # The tree comes out of the run's record: printed in a runnable line only in an object id's shape.
    tree = judgement.get("tree")
    shaped = isinstance(tree, str) and _AN_OBJECT_ID.fullmatch(tree) is not None
    shown = tree if shaped else '"$TREE"'
    return (f'`routemark verdict --run {run_id} "$VERDICT" --harness "$REVIEWER_HARNESS" --model "$REVIEWER_MODEL" '
            f"--tree {shown}` -- $VERDICT is pass, pass-with-findings or "
            "fail, and $REVIEWER_HARNESS and $REVIEWER_MODEL stand for the two things Routemark cannot know, the "
            "harness the review ran in and the model that reviewed; each goes in place of its variable."
            + ("" if shaped else " $TREE is the judged tree's id as `routemark judge` printed it."))


# A git object id: 40 hex characters, or 64 in a repository that names objects by SHA-256.
_AN_OBJECT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def _the_review_first(run_id: str, judgement: dict, numbered, accepted: list[dict],
                      did_not_pass: list[dict]) -> str:
    """MERGE-2's next step when the review is what stops the merge: review it, accept its findings, or waive it.

    Each merge command here carries a blank for each check that did not pass on the judged result
    as well, and one sentence says so: the review is not all that merge will need.
    """
    checks = the_words_of_a_merge(accept_check=[(check["number"], None) for check in did_not_pass])
    accepting = ("" if numbered == [] else
                 " Each finding that does not block is accepted on THAT command, not on the "
                 f"verdict{_the_acceptances_left_blank(run_id, numbered, accepted, checks)}.")
    one = len(did_not_pass) == 1
    the_checks_too = "" if not did_not_pass else (
        f" {len(did_not_pass)} of its checks did not pass on the judged result: "
        f"{_and([how_a_check_reads(check) for check in did_not_pass])}. A merge needs "
        f"{'it' if one else 'each one'} accepted with a reason, whatever the review says; each merge command "
        f"here has a blank for {'it' if one else 'each'}, where "
        + (f"$WHY_CHECK_{did_not_pass[0]['number']} stands" if one else "each $WHY_CHECK stands")
        + " for why that check not passing is acceptable, in your words.")
    return (f"Review the tree {judgement['tree']} and record a verdict with {a_verdict_in_words(run_id, judgement)} "
            f"Then merge again.{accepting} Or waive the review explicitly, which is the user's own, in person: "
            f"`{a_merge_command(run_id, [*checks, *the_words_of_a_merge(waiver=True)])}`, "
            "where $YOUR_NAME stands for the name of the person waiving it and $WHY stands for their reason, "
            "each in place of its variable." + the_checks_too)


def _the_acceptances_left_blank(run_id: str, numbered, accepted: list[dict], checks: list[str]) -> str:
    """MERGE-2's merge that accepts the review's findings, each number filled in where the review gave it.

    `numbered` is None until a passed review of this tree has numbered its
    findings; the command then shows the form with finding 1. Otherwise it is
    the numbers of the findings that do not block, never empty here (the caller
    offers no accept line when every finding blocks). An acceptance is this
    call's argument and nothing keeps it, so the command names every one of
    them, the ones already given a reason as well. `checks` is the blank for
    each check that did not pass, which the same merge needs.
    """
    if numbered is None:
        asked = a_merge_command(run_id, ["--accept", an_acceptance_left_blank(1), *checks])
        return (f", by the number the review gave it: `{asked}` for finding 1, and one --accept like it for "
                "each further finding, where $WHY_1 stands for why finding 1 does not block, in your words, "
                "in place of the variable")
    names = [f"$WHY_{number}" for number in numbered]
    named = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    asked = a_merge_command(run_id, the_words_of_a_merge(accept=[(number, None) for number in numbered]) + checks)
    return (f": `{asked}"
            + f"`, where {named} {'stands' if len(names) == 1 else 'stand'} for why "
            + ("that finding does not block" if len(names) == 1 else "each of those findings does not block")
            + ", in your words, in place of "
            + ("the variable" if len(names) == 1 else "the variables")
            + (". Every finding is accepted in the one command, so the ones you have already given a reason "
               "for go in again" if accepted else ""))


def _the_adversarial_reviews(account: dict) -> list[dict]:
    """The adversarial reviews on a run (JUDGE-5). Read here to word MERGE-2's refusal, and for nothing else.

    A merge that goes through says nothing of them: they are on the record and
    in the report, an adversarial fail does not block a merge by itself (the
    founder, 2026-09-21), and a line said before the work lands is one more
    thing that can stop a merge the Controller's review allowed.
    """
    beside = account.get("adversarial_reviews")
    return [review for review in beside if isinstance(review, dict)] if isinstance(beside, list) else []


# --- MERGE-1: the target, and the one commit that carries the judged tree ----


def _the_store(run_id: str) -> Path:
    """Where `judge` put the objects of the tree it captured. Derived, never read out of the record."""
    return judge.the_working_area() / (run_id + judge.OBJECTS)


def _the_branch(account: dict, run_id: str) -> str:
    """The branch in the real repository the attempt started from."""
    branch = account.get("target_branch")
    if not branch:
        raise Problem(
            f"Run {run_id} names no branch of {account['project']} that it started from: the project "
            "was on a detached HEAD, or the record does not say. Either way there is no branch for the "
            "result to merge onto.",
            'Put the work on a branch in the project (`git switch -c "$A_NAME_YOU_CHOOSE"`, or that '
            "name typed straight in), then delegate the task again from there.",
        )
    # Spelt in full, and a name git itself agrees is a ref (U4). `HEAD` is the
    # one that matters: `update-ref HEAD` moves whatever branch is current,
    # which is not the target this attempt started from.
    if (not isinstance(branch, str) or not branch.startswith("refs/heads/")
            or copy.git(["check-ref-format", branch], cwd=Path(account["project"]),
                        ok=(0, 1, 128)).returncode != 0):
        raise Problem(
            f"The record of run {run_id} names {branch!r} as the branch it started from, which is not "
            "the name of a branch, so nothing was moved.",
            "Look at the run's record. Delegate the task again if it cannot be trusted: a merge moves "
            "one branch, the one the attempt started from.",
        )
    return branch


def _where_the_branch_is(root: Path, branch: str) -> str | None:
    found = copy.git(["rev-parse", "--verify", "--quiet", branch + "^{commit}"], cwd=root, ok=(0, 1))
    return copy.said(found) or None


def _the_continuation(root: Path, run_id: str) -> str:
    """The command that carries a run on to bring its work up to date with what landed (DELEG-8), filled in."""
    return f"routemark delegate --project {shlex.quote(credentials.redact(str(root)))} --after {run_id}"


def _the_merge_that_already_landed(root: Path, branch: str, tree: str, start: str,
                                   message: str) -> str | None:
    """The target, when the target is this run's own merge and nobody recorded it (U5).

    Between `update-ref` and the line that writes the record, the merge has
    happened and nothing says so; a retry would read the target as moved and
    catch up on its own merge. So the target is asked whether it *is* this
    merge: the tree that was to merge, the commit it was built on as its only
    parent, and this run's message, which is fixed for the purpose. Less than
    all three is somebody else's.
    """
    at = _where_the_branch_is(root, branch)
    if at is None or at == start:
        return None
    said = copy.said(copy.git(["show", "-s", "--format=%T%n%P%n%B", at], cwd=root, ok=(0, 1, 128)))
    carried, parents, body = (said.split("\n", 2) + ["", ""])[:3]
    if carried == tree and parents == start and body.strip() == message.strip():
        return at
    return None


def _the_catch_up_on_record(judgement: dict) -> dict | None:
    """The second capture a merge after a move made (`_catch_up`), when the record holds one whole."""
    caught = judgement.get("caught_up")
    return caught if (isinstance(caught, dict) and isinstance(caught.get("tree"), str)
                      and isinstance(caught.get("onto"), str)) else None


def _a_landed_merge_nobody_recorded(run_id: str, account: dict) -> str | None:
    """The same question, asked of a run's record alone, for `abandon` and before a merge catches up.

    A merge lands either the judged tree on the start commit or, after the
    branch moved, the combined tree on the commit it moved to: both are asked.
    """
    judgement = account.get("judgement")
    if not judgement or "merge" in account:
        return None
    try:
        branch = _the_branch(account, run_id)
    except Problem:
        return None  # no target we would name, so no merge of ours landed on one
    root, message = Path(account["project"]), _the_message(run_id, account)
    caught = _the_catch_up_on_record(judgement)
    return (_the_merge_that_already_landed(root, branch, judgement["tree"], account["start_commit"], message)
            or (caught and _the_merge_that_already_landed(root, branch, caught["tree"], caught["onto"], message))
            or None)


# --- MERGE-1 and DELEG-3: a result merged after the branch moved -------------
#
# The judged change -- the start commit to the judged tree -- applied on top of
# where the branch is now, three ways, in Routemark's own store: never the
# judged tree laid over the branch, which would take back whatever landed
# meanwhile. The combined tree is captured on the run as a second capture,
# written out, scanned against the commit it is built on, and put through the
# project's checks exactly as `judge` runs them. The Controller's review stands:
# it was a review of the delegate's change, and that change is what is applied.

# Where the combined tree is written out: inside the run's own checks area, so a
# sandboxed project's checks of it run in the same fence as its checks of the
# judged tree, and it is taken back with the rest of the attempt (MERGE-3).
CAUGHT_UP = "caught-up"


def _into_the_store(root: Path, store: Path, trees: list[str]) -> None:
    """Put what these trees of the REAL repository are made of into Routemark's own store.

    The user's repository is read and never written: its objects are listed and
    packed there, and unpacked in the store. Only what the store has not got is
    sent, and that is little: the store already holds the judged tree, which is
    almost all of the start commit.
    """
    everything = _object_ids(copy.git(["rev-list", "--objects", *trees], cwd=root).stdout)
    wanted = _missing_from(store, everything, GIT_DIR=str(store))
    if wanted:
        pack = copy.git(["pack-objects", "--stdout", "-q"], cwd=root, stdin=b"\n".join(wanted) + b"\n").stdout
        copy.git(["unpack-objects", "-q"], cwd=store, stdin=pack, GIT_DIR=str(store))


def _a_commit_of_our_own(store: Path, tree: str) -> str:
    """`tree` in a commit of Routemark's own, made in its own store, for `merge-tree` to be asked about.

    git 2.43 (Ubuntu 24.04 LTS's) takes only commits in `merge-tree --write-tree`, where later gits
    take trees too, so each of the three trees is handed over in a commit. It has no parent and a
    fixed message, and it is by Routemark's own fixed identity, given in this one call's
    environment: `copy.git` reads no configuration, and without one git would guess a name from the
    machine, or, where it cannot (a fresh Linux machine), refuse. It is made in Routemark's store
    and stays there: what goes into the user's repository is the combined tree's objects alone
    (`_bring_the_objects_across`), and no ref anywhere names this commit, which goes when the store
    does (MERGE-3).
    """
    name, email = ROUTEMARK
    return copy.said(copy.git(["commit-tree", tree, "-m", "Routemark: a tree to merge\n"],
                              cwd=store, GIT_DIR=str(store),
                              GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email,
                              GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email))


def _the_combined_tree(run_id: str, account: dict, judgement: dict, root: Path, onto: str) -> str:
    """The judged change applied on top of `onto`, three ways, with the start commit as the base (MERGE-1).

    `git merge-tree` is given three trees, each in a commit of Routemark's own
    (`_a_commit_of_our_own`), and works in Routemark's own store, so no working
    directory, no index and no repository of the user's is touched. A
    conflict is a `Problem` that says which paths conflicted and names the
    continuation that brings the work up to date (DELEG-8): nothing is merged
    and the user's repository is exactly as it was.
    """
    store = _the_store(run_id)
    start, judged = account["start_commit"], judgement["tree"]
    base, theirs = (copy.said(copy.git(["rev-parse", "--verify", f"{commit}^{{tree}}"], cwd=root))
                    for commit in (start, onto))
    _into_the_store(root, store, [base, theirs])
    asked = [_a_commit_of_our_own(store, tree) for tree in (base, theirs, judged)]
    merged = copy.git(["merge-tree", "--write-tree", "-z", "--name-only", f"--merge-base={asked[0]}", *asked[1:]],
                      cwd=store, ok=(0, 1), GIT_DIR=str(store))
    said = merged.stdout.split(b"\0\0", 1)[0].strip(b"\0\n").split(b"\0")
    if merged.returncode == 0:
        return said[0].decode()
    conflicted = sorted({credentials.redact(os.fsdecode(name)) for name in said[1:] if name})
    carry_on = _the_continuation(root, run_id)
    raise Problem(
        f"The branch moved since run {run_id} started, to {onto}, and the change that was judged does not "
        f"apply on top of it: {len(conflicted)} path(s) conflict ({', '.join(conflicted)}). Nothing was "
        "merged, and your repository is as it was.",
        f"Carry the attempt on to bring its work up to date with what landed: `{carry_on}`."
        f"{progress.and_without_its_session(account, carry_on)} Then judge, review and merge what it produces.",
    )


def _catch_up(run_id: str, record_dir: Path, account: dict, judgement: dict, root: Path, branch: str,
              onto: str, say) -> dict:
    """Capture the combined tree as a second capture on the run, and put every check on it (DELEG-3).

    The same capture `judge` makes of a result, made of the combined tree: it
    is written out of Routemark's own store and proved to be that tree
    (`judge._export`), scanned for credentials against the commit it is built
    on (SAFE-4: what that commit already held is not the attempt's), and put
    through the project's checks and the hidden ones, sandboxed when the
    project is, with the same fence (`judge._run_check`), and on a sandboxed
    project each hidden check in a fresh home of its own
    (`judge.run_hidden_checks`); on an image project each check in a fresh
    container of the run's image (`judge._the_checks_container`). Called, never copied.
    The capture is kept on the run's judgement as `caught_up`, and goes with
    that judgement if the result is captured again.

    When the combined tree is the tree of `onto` itself, the branch already holds the change:
    a `Problem` before any export or check, nothing written on the run, and the abandon command
    offered, never a continuation (ROU-197, the founder's A of 2026-10-22).
    """
    start = account["start_commit"]
    chosen = project.load(root)  # the checks are the real project's, as `judge` reads them
    readable = project.agreed_reads(chosen)
    hidden = judge._hidden_commands(record_dir)
    say(f"{branch} moved since run {run_id} started: it is at {onto} now, not at {start}. The change that "
        "was judged is applied on top of it in Routemark's own working area, and the combined tree is "
        "checked before anything of yours is touched (DELEG-3).")
    combined = _the_combined_tree(run_id, account, judgement, root, onto)
    tip = copy.said(copy.git(["rev-parse", "--verify", f"{onto}^{{tree}}"], cwd=root))
    if combined == tip:
        raise Problem(
            f"On top of {onto}, where {branch} is now, the judged change changes nothing: the branch already "
            "holds it. Nothing was merged, and your repository is as it was.",
            f"Close the attempt: `{runs.abandon_command(run_id)}`.",
        )
    held = judge.the_working_area() / (run_id + judge.CHECKS)
    export = held / CAUGHT_UP
    judge._export(_the_store(run_id), combined, export)
    fenced = judge.checked_fenced(chosen, run_id, account)  # a run launched fenced is checked fenced (TEAM-5)
    # An image project's (or a run launched in one): each check in a fresh container of the run's image (6 A).
    in_an_image = judge.checked_in_an_image(chosen, account)
    fence = (judge._the_checks_container(chosen, account, readable) if in_an_image
             else judge._the_checks_sandbox(held, record_dir, readable) if fenced else None)
    say(f"On top of {onto}, the judged change is the tree {combined}. Running the project's checks on it.")
    seen = judge.Watched(_the_store(run_id), combined, export, say, len(chosen.checks) + len(hidden),
                         "the combined tree", ", which is what merges.")
    caught = {
        "onto": onto,
        "tree": combined,
        "caught_up": _now(),
        "export": str(export),
        "credential_scan": scan_against_the_start(export, root, onto, say),
        "checks": [judge._run_check(command, export, say, fence) for command in seen.each(chosen.checks)],
        "hidden_checks": judge.run_hidden_checks(seen.each(hidden), export, say, fence),
        **({"readable": readable} if readable else {}),
    }
    # JUDGE-1 on the combined tree's own folder, as `judge` does it on the judged tree's (7 A: on this record too).
    rewritten = seen.put_back()
    if rewritten:
        caught["rewritten_by_checks"] = rewritten
    caught = credentials.redact_all(caught)
    caught["export"] = str(export)  # a path Routemark made, as the judgement's own export is kept
    account["judgement"] = {**judgement, "caught_up": caught}
    _write(record_dir, account)
    return caught


def _say_what_failed_on_the_combined_tree(run_id: str, caught: dict, say) -> None:
    """Before the stop names each check that failed on the combined tree: under each, what it said
    and what the sandbox refused.

    The parked row of 2026-10-09 (the MacBook trial of `0.1.0b25`, T1), closed in the speed round of
    2026-10-14 (the founder's 4 B): the stop named a failed check by its head alone, with neither
    what it printed nor what the sandbox refused, both kept on the run's judgement as `caught_up`.
    Said here, through `say` as the merge's other lines are, before the stop is built, whose own
    words are exactly what they were (`_every_check_passed_on_the_combined_tree`). One block for
    each check that did not exit 0, numbered as `_catch_up` ran them (the project's first, then the
    hidden ones): its head as `judge` prints a check's command (`judge.check_head`, never a hidden
    check's source), its exit code and seconds, the last lines of what it said cut as `judge` cuts a
    failed check's output (`judge.check_said`), and what macOS recorded the sandbox refusing while it
    ran, in `judge`'s own words for a check (`judge.sandbox_said`). Facts off the record, each as
    data; Routemark names no cause. A check that could not run was said as it went (`judge._run_check`).
    """
    ran = list(caught.get("checks") or []) + list(caught.get("hidden_checks") or [])
    for number, check in enumerate(ran, start=1):
        if not isinstance(check, dict) or check.get("exit_code") in (0, None):
            continue
        say(f"Check {number} ({judge.check_head(str(check.get('command') or ''))}) exited {check['exit_code']} in "
            f"{check.get('seconds')}s when the judged change was checked on top of "
            f"{progress._as_data(str(caught.get('onto')), 40)}.")
        said = judge.check_said(check.get("output"))
        for line in said or ["It printed nothing."]:
            say(f"  {line}")
        for line in judge.sandbox_said(check, run_id):
            say(f"  {line}")


def _say_a_rewrite_by_the_checks(record: dict, say, what_merges: str = "the judged tree") -> None:
    """JUDGE-1, MERGE-1 (the founder's 7 A of 2026-12-02): said before it lands, from the record, and nothing held.

    `record` is the judgement on the ordinary path and the catch-up's record after a move: whichever
    holds the checks that count. Its `rewritten_by_checks`, only a list of strings, each path said as
    data (`judge.rewritten_in_words`).
    """
    paths = record.get("rewritten_by_checks") if isinstance(record, dict) else None
    if isinstance(paths, list) and paths and all(isinstance(path, str) for path in paths):
        say(f"The checks on this result ran in a folder where one of them had changed "
            f"{judge.rewritten_in_words(paths)}. What is merging is {what_merges}, without that change.")


def _every_check_passed_on_the_combined_tree(run_id: str, caught: dict, root: Path, account=None) -> None:
    """DELEG-3: "the combined tree passes the project's checks before it merges."

    Every check and every hidden check, by its exit code. One that failed sends
    the work back to its delegate through the continuation, followed by the same
    without its session where the run's `account` gives its size
    (`progress.without_its_session_said`); one that could not run is not the
    delegate's failure (JUDGE-7), and the merge is tried again once it can.
    Either way nothing is merged.
    """
    ran = list(caught.get("checks") or []) + list(caught.get("hidden_checks") or [])
    failed = [check["command"] for check in ran if check.get("exit_code") not in (0, None)]
    could_not = [check["command"] for check in ran if check.get("exit_code") is None]
    if not failed and not could_not:
        return
    if failed:
        carry_on = _the_continuation(root, run_id)
        raise Problem(
            f"The judged change applied on top of {caught['onto']}, where the branch is now, is the tree "
            f"{caught['tree']}, and {len(failed)} of the project's checks failed on it: "
            + "; ".join(f"`{judge.check_head(command)}`" for command in failed) + ". Nothing was merged, and your repository "
            "is as it was.",
            f"Carry the attempt on to bring its work up to date with what landed: "
            f"`{carry_on}`.{progress.and_without_its_session(account, carry_on)} Then judge, review and merge "
            "what it produces.",
        )
    raise Problem(
        f"{len(could_not)} of the project's checks could not run on the combined tree {caught['tree']}: "
        + "; ".join(f"`{judge.check_head(command)}`" for command in could_not) + ". That is not the delegate's failure, and "
        "nothing was merged.",
        f"Fix what stopped it, then merge again: `routemark merge --run {run_id}`.",
    )


# --- MERGE-1 and MERGE-4: the tree brought across, and the one commit --------


def _bring_the_objects_across(store: Path, tree: str, root: Path) -> list[bytes]:
    """Put the judged tree's objects into the real repository, from the Controller's store.

    The store is ours: `judge` built it without ever letting git read the
    copy's `.git` (SAFE-5). The copy itself is never a source -- fetching from
    a repository the delegate can write to would let it choose what arrives.
    Only what the real repository has not got is packed and sent: almost all of
    a result is the project it started from.
    """
    listed = copy.git(["rev-list", "--objects", tree], cwd=store, GIT_DIR=str(store)).stdout
    everything = _object_ids(listed)
    wanted = _missing_from(root, everything)
    if wanted:
        pack = copy.git(["pack-objects", "--stdout", "-q"], cwd=store, stdin=b"\n".join(wanted) + b"\n",
                        GIT_DIR=str(store)).stdout
        copy.git(["unpack-objects", "-q"], cwd=root, stdin=pack)
    return everything


def _missing_from(root: Path, ids: list[bytes], **settings: str) -> list[bytes]:
    """Which of these objects the repository at `root` has not got. One question, one call."""
    if not ids:
        return []
    said = copy.git(["cat-file", "--batch-check"], cwd=root, stdin=b"\n".join(ids) + b"\n", **settings).stdout
    return [line.split(b" ", 1)[0] for line in said.split(b"\n") if line.endswith(b"missing")]


def _object_ids(listed: bytes) -> list[bytes]:
    """The object ids out of `rev-list --objects`, without trusting the names beside them.

    A path in the result may hold a newline, so the lines are not records to
    be read: only what looks like an object id at the start of one is taken.
    """
    digits = set(b"0123456789abcdef")
    ids = []
    for line in listed.split(b"\n"):
        name = line.split(b" ", 1)[0]
        if len(name) in (40, 64) and set(name) <= digits:
            ids.append(name)
    return ids


def _every_object_arrived(root: Path, tree: str, run_id: str, everything: list[bytes]) -> None:
    """Every object the judged tree is made of is in the real repository.

    Without this a commit could be built whose tree the repository cannot
    produce: one that says it is the judged tree and cannot show it.
    """
    missing = [name.decode() for name in _missing_from(root, everything)]
    if missing:
        raise Problem(
            f"The judged tree {tree} did not arrive whole in {root}: {len(missing)} object(s) are "
            f"missing, the first being {missing[0]}.",
            f"This is a fault in Routemark. Report it, and judge run {run_id} again. Nothing has been "
            "merged.",
        )


def _the_working_directory_would_lose_nothing(root: Path, start: str, tree: str, store: Path) -> None:
    """MERGE-4: bringing the working directory across never overwrites the user's work.

    Git's own two-way merge decides, in a dry run, before anything moves. It
    keeps changes to files this merge does not touch, and refuses when a file
    it does touch has been edited or when an untracked file stands where an
    incoming one lands. There is no hard reset anywhere in this module.

    A git operation half finished is asked about first, because the way a
    rebase or a merge ends is by moving this branch itself, which would undo
    the merge without anybody seeing it. That one is loud and retryable and is
    not MERGE-4's stop: the user finishes or aborts the operation and merges
    again, and nothing of theirs was at stake. The git directory is asked for
    rather than assumed to be `.git`: a project in a linked worktree is an
    ordinary project.

    This runs before a single object of the result is written into the user's
    repository, so that "it stops before anything changes" is true of the whole
    repository and not only of its branches and its working directory. Git is
    shown the judged tree for this one call through `store`, the Controller's
    own object store, as a read-only alternate. That store is the one `judge`
    built without ever letting git read the delegate's copy, so nothing of the
    delegate's is being pointed at here and SAFE-5 is not in play.
    """
    git_dir = Path(copy.said(copy.git(["rev-parse", "--absolute-git-dir"], cwd=root)))
    for name in IN_PROGRESS:
        if (git_dir / name).exists():
            raise Problem(
                f"There is a git operation half finished in {root} ({name}), which would move the "
                "branch again when it ends.",
                "Finish it or abort it, then merge again.",
            )
    would = copy.git(["read-tree", "-m", "-u", "--dry-run", start, tree], cwd=root, ok=(0, 128),
                     GIT_ALTERNATE_OBJECT_DIRECTORIES=str(Path(store) / "objects"))
    if would.returncode == 0:
        return
    raise Refusal(
        "MERGE-4",
        f"nothing was merged, because {root} has work of yours that this merge would overwrite. Git says: "
        f"{credentials.redact(would.stderr.decode(errors='replace').strip())}",
        "Routemark never overwrites work you have not committed, and never resets your working directory. "
        "Commit or stash that work, then merge again: that is the user's to do, never the Controller's.",
    )


def _who_the_commit_is_by(root: Path) -> dict[str, str]:
    """The user's own git identity, or Routemark's when they have not set one.

    Asked of plain git, not the scrubbed runner: almost nobody sets an
    identity per repository, it is in their own `~/.gitconfig`, and that runner
    exists to stop configuration deciding what a *judgement* is, not whose name
    a commit carries. Reading two values runs nothing.
    """
    asked = []
    for setting in ("user.name", "user.email"):
        said = subprocess.run(["git", "-C", str(root), "config", "--get", setting],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        asked.append(said.stdout.strip() if said.returncode == 0 else "")
    name, email = asked if all(asked) else ROUTEMARK
    return {"GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email,
            "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email}


def _the_message(run_id: str, account: dict) -> str:
    """What the commit says it is: the run, and what the task was. Nothing else.

    Who reviewed, what was waived and why, and which findings were accepted
    are on the run's record, where they can be read and corrected. A commit
    message cannot be taken back, so nothing anybody typed goes into it beyond
    the task, redacted and cut. It is fixed, too: `merge` knows a merge of this
    run that landed and was never recorded by building this line again (U5).
    """
    task = credentials.redact(account.get("contract", {}).get("task") or "a delegated task")
    first = task.splitlines()[0].strip() if task.splitlines() else ""
    return f"Routemark run {run_id}: {first[:72]}\n"


def _land(run_id: str, account: dict, judgement: dict, accepted: list[dict], waiver: dict | None,
          say, caught: dict | None = None) -> dict:
    """Bring the tree that merges into the real repository as one commit, and move the branch.

    That tree is the judged one, on the start commit, or -- with `caught`, the
    capture `_catch_up` made after the branch moved -- the combined tree, on
    the commit the branch moved to. Either way the commit is built over that
    tree and read back before anything moves, and the branch moves by a
    compare-and-swap from the commit it is built on and from nowhere else: at
    the moment of the merge the branch must still be where that tree was built
    from (MERGE-1). A branch that moved again meanwhile merges nothing, and the
    merge is run again.
    """
    root = Path(account["project"])
    tree, start = (judgement["tree"], account["start_commit"]) if caught is None else (caught["tree"], caught["onto"])
    branch = _the_branch(account, run_id)
    message = _the_message(run_id, account)
    on_top = {} if caught is None else {"merged_on_top_of": start}  # MERGE-1, DELEG-3: a fact, when it is one

    already = _the_merge_that_already_landed(root, branch, tree, start, message)
    recorded = _the_catch_up_on_record(judgement) if caught is None else None
    if already is None and recorded is not None:
        # This run's merge may have landed on top of a branch that had moved, and not been recorded.
        already = _the_merge_that_already_landed(root, branch, recorded["tree"], recorded["onto"], message)
        if already is not None:
            tree, on_top = recorded["tree"], {"merged_on_top_of": recorded["onto"]}
    if already is not None:
        # Asked before the store, because after a merge the store is not needed
        # and may already have been taken back.
        say(f"Run {run_id} had already merged as {already} on {branch}, and the record did not say so. "
            "Recording it now; nothing new has been committed. Its working directory may be behind the "
            "branch: `git status` there says.")
        return {"commit": already, "tree": tree, "branch": branch, **on_top}

    store = _the_store(run_id)
    if not (store / "HEAD").exists() or copy.git(
            ["cat-file", "-e", tree + "^{tree}"], cwd=store, ok=(0, 1, 128), GIT_DIR=str(store)
    ).returncode != 0:
        raise Problem(
            f"The tree {tree} that was judged is no longer in Routemark's own store for run {run_id}, "
            "so there is nothing it can merge that it knows was judged.",
            f"Judge the attempt again (`routemark judge --run {run_id}`), review the tree it captures, "
            "and merge that.",
        )

    # The combined tree was caught up and checked, never judged: it is not called judged (R2-O2).
    what = f", judged for run {run_id}," if caught is None else \
        f" (the judged change applied on top of {start}), for run {run_id},"
    say(f"Merging the tree {tree}{what} onto {branch} in {root}.")
    here = copy.head_branch(root) == branch  # is the target the branch this working directory is on?

    # MERGE-4 first, while the user's repository still has nothing of ours in
    # it: a stop that had already written the result into their object database
    # has changed it, however unreachable what it left behind is.
    if here:
        _the_working_directory_would_lose_nothing(root, start, tree, store)
    _every_object_arrived(root, tree, run_id, _bring_the_objects_across(store, tree, root))

    commit = copy.said(copy.git(["commit-tree", tree, "-p", start, "-m", message],
                                cwd=root, **_who_the_commit_is_by(root)))
    carried = copy.said(copy.git(["rev-parse", "--verify", commit + "^{tree}"], cwd=root))
    if carried != tree:
        raise Refusal(
            "MERGE-1",
            f"the commit just built for run {run_id} carries the tree {carried}, not the tree {tree} "
            "that was judged, so it was not put anywhere.",
            "This is a fault in Routemark. Report it. Nothing has been merged and nothing has moved.",
        )

    # Compare-and-swap: a target that moved since it was last read loses
    # nothing, because git refuses to move a branch that is not where we last
    # saw it. What is there now is somebody else's, and the next merge catches
    # up on it afresh.
    moved = copy.git(["update-ref", branch, commit, start], cwd=root, ok=(0, 1, 128))
    if moved.returncode != 0:
        now = _where_the_branch_is(root, branch)
        if now != start:
            raise Problem(
                f"{branch} in {root} moved again, to {now or 'nowhere'}, while run {run_id} was being merged "
                f"on top of {start}, so nothing was merged.",
                f"Merge again: `routemark merge --run {run_id}`. It brings the work up to date afresh on top "
                "of where the branch is then.",
            )
        raise Problem(
            f"{branch} in {root} could not be moved to {commit}: "
            f"{credentials.redact(moved.stderr.decode(errors='replace').strip())}",
            "Nothing has been merged. Look at what git reports, then merge again.",
        )

    if here:
        brought = copy.git(["read-tree", "-m", "-u", start, tree], cwd=root, ok=(0, 128))
        if brought.returncode != 0:
            raise Problem(
                f"{branch} now points at {commit}, which carries exactly the tree that was to merge, but "
                f"the working directory in {root} could not be brought to it: "
                f"{credentials.redact(brought.stderr.decode(errors='replace').strip())}",
                "Nothing is lost: the merge is in the branch's history. Look at `git status` there and "
                "bring your working directory across yourself.",
            )
    else:
        say(f"{branch} is not checked out in {root}, so no working directory there was changed.")
    return {"commit": commit, "tree": tree, "branch": branch, **on_top}


# --- AUTO-4: the two in-person commands need a person at a real terminal -----


def _the_command_for_the_user(run_id: str, accept, waiver: dict | None, clearings: list[dict],
                              cleared_by: str, on_tree: str, accept_check=()) -> str:
    """The merge that was just asked for, as the user types it: filled in, quoted for a shell.

    Built from what was asked rather than echoed from what was typed, so the
    name and the reasons are the redacted ones and the Controller's own
    `--json` is not handed on to a person. The whole of it goes through the
    remover once more: an acceptance's reason and the tree have not been yet.
    An `--accept-check` that was typed is carried as an `--accept` is: the
    command handed over is the whole of what was asked.
    """
    return credentials.redact(a_merge_command(run_id, the_words_of_a_merge(
        accept=accept, accept_check=accept_check,
        clear=[(entry["number"], entry["why"]) for entry in clearings], cleared_by=cleared_by, tree=on_tree,
        waiver=waiver)))


def _only_with_a_person_at_a_terminal(at_a_terminal: bool, run_id: str, accept, waiver: dict | None,
                                      clearings: list[dict], cleared_by: str, on_tree: str,
                                      accept_check=()) -> None:
    """AUTO-4: waiving a review and clearing a credential finding wait for the user, in person.

    "Never automatic, whatever the setting: waiving a review, accepting a
    blocking finding, merging after a credential hit..." A blocking finding is
    accepted only through the waiver, so these two are all three. A name typed
    onto the command is something a Controller can type, so the name is not
    what makes it in person: a person at a real terminal is. Always on. There
    is no setting, flag or variable that turns it off, because Routemark does
    not know whether anybody is watching (the founder, 2026-09-21).

    This is the one place AUTO-4 stops anything, and it is met after what was
    asked for has been found to be a waiver or a clearing at all -- so what is
    handed over is whole -- and before the lock, before a finding is cleared,
    before anything is said and before anything is recorded.

    It holds against a Controller running the command itself, by mistake or
    in the ordinary way of misbehaving. One that deliberately fakes a terminal
    is outside the charter's standard, like a delegate attacking Routemark's
    own files on an open project.

    Accepting a check that did not pass is not one of the two: it is the
    Controller's to type, as accepting a finding is (the founder, 2026-10-08),
    and this never asks about it. `accept_check` is here only so that the
    command handed over is the whole of what was asked.
    """
    if at_a_terminal or (waiver is None and not clearings):
        return
    what = " and ".join(name for name, asked in (("clearing a credential finding", clearings),
                                                  ("waiving a review", waiver is not None)) if asked)
    raise Refusal(
        "AUTO-4",
        f"this merge asks for {what}, which only the user does, in person, and it was not run by a "
        f"person at a terminal. Nothing was merged, and nothing was cleared, waived or recorded on run "
        f"{run_id}.",
        "This is never done for the user, whatever they have agreed with you, and no setting changes "
        "it. Hand the user the command below exactly as it is, to run in a terminal of their own: it "
        "is the one just given, filled in. Do not run it yourself, in a terminal tool, a "
        "pseudo-terminal or any other terminal you drive: that is the user's decision made without "
        "the user. Go on with other work meanwhile.\n\n"
        f"{skills.HANDOVER}\n\n```\n"
        f"{_the_command_for_the_user(run_id, accept, waiver, clearings, cleared_by, on_tree, accept_check)}\n```",
    )


# --- merge -------------------------------------------------------------------


def merge(run_id: str, accept=(), waiver: dict | None = None, cleared=(), cleared_by=None,
          tree=None, say=print, at_a_terminal: bool = False, accept_check=()) -> dict:
    """Merge exactly the tree that was judged, then reclaim the attempt's working area.

    When the branch has moved since the attempt started, what merges is the
    judged change on top of where it is now, captured and checked first
    (`_merge_on_top_of`).

    `accept` is (finding number, reason) pairs and `accept_check` (check
    number, reason) pairs, the number being the one the judgement gave the
    check: the project's first and then the hidden ones (MERGE-2, JUDGE-4).

    `at_a_terminal` is whether a person is at a real terminal. Only the command
    line can know that, so it settles it and hands it in; a caller that does
    not say is taken to have nobody there (AUTO-4).
    """
    waiver = _the_waiver(waiver)  # before the lock: a waiver that is not one is nobody's business
    # Nor is a clearing that is not one. `tree` is the tree whose numbered
    # findings the user read, and belongs to the clearings alone (SAFE-4).
    clearings, cleared_by, on_tree = _the_clearings(cleared, cleared_by, tree)
    # TEAM-5: the organisation's floors on a waiver, read before the waiver is honoured, and before AUTO-4
    # hands the user a command a floor would refuse. A floor that does not allow it stops the merge here.
    floor_lines, floor = _the_floors_on_this_waiver(run_id, waiver, say)
    _only_with_a_person_at_a_terminal(at_a_terminal, run_id, accept, waiver, clearings, cleared_by, on_tree,
                                      accept_check)
    for line in floor_lines:
        say(line)
    with _locked(run_id, say):
        return _merge(run_id, accept, waiver, clearings, cleared_by, on_tree, say, accept_check, floor)


def _the_floors_on_this_waiver(run_id: str, waiver: dict | None, say) -> tuple[list[str], dict | None]:
    """The floors the run's organisation pinned on a waiver (TEAM-5): the lines to say, and what a merge that
    goes under a floor's permission writes on its fact; or TEAM-5's stop, from `floors.stop`.

    Read only when a waiver is given and the run's project names an organisation: the briefing as `delegate`
    reads it, live within `organisations.BRIEFING_BOUND`, else the copy kept on this machine. With no
    connection, no answer and no copy there is no floor, and one line says so (the founder's 1c of
    2026-10-17: nothing waits on the network). Nothing read here is a reason to stop anything else: what
    cannot be read is as if no floor were there, and the merge says its own problems as it always has.
    The refusal says which copy it read first; a waiver a floor allows says it once AUTO-4 has passed.
    """
    if waiver is None:
        return [], None
    from . import delegate, floors, organisations

    try:
        _, account = _read(run_id)
        judgement = account.get("judgement")
        named = project.org_and_name(account)
        if named.org is None or not isinstance(judgement, dict) or not judgement.get("tree"):
            return [], None
        org = named.org
        nothing = [f"No floor was on this machine: {organisations._named(org)}'s lines could not be read."]
        if organisations.connection(org) is None:
            return nothing, None
        answer = delegate._the_briefing_within_the_bound(org)
        if isinstance(answer, dict):
            document, how = answer, organisations.LIVE
        else:
            document, how = organisations.briefing(org), answer
        if document is None:
            return nothing, None
        # This project as the summary names it: the name its own file gives it, else its last folder.
        name = named.name or Path(account["project"]).resolve().name
        said = [organisations.briefing_said(org, how, document)]
        found = organisations.floors_in(document)
        refusing = floors.waiver_allowed(found, name, waiver["by"])
        if refusing is None:
            under = floors.permitting(found, name)
            counter = document.get("version")  # the briefing's counter: read and kept, never compared
            return said, ({"floor_said": " ".join(floors.floor_said(org, floor) for floor in under),
                           "floor_counter": counter if type(counter) is int else None} if under else None)
        verdict = a_verdict_in_words(run_id, judgement) + " Then merge again, without the waiver."
        waiving = credentials.redact(a_merge_command(run_id, the_blanks_a_merge_needs(account, judgement, waived=True)))
    except Exception:  # noqa: BLE001 -- a team fact never stops a merge; only a floor read whole does
        return [], None
    for line in said:
        say(line)
    raise floors.stop(org, refusing, verdict, waiving)


def _merge(run_id: str, accept, waiver: dict | None, clearings: list[dict], cleared_by: str,
           on_tree: str, say, accept_check=(), floor: dict | None = None) -> dict:
    record_dir, account = _read(run_id)  # inside the lock: nothing read here is already stale
    if "merge" in account:
        raise Problem(
            f"Run {run_id} merged already, as {account['merge']['commit']} on {account['merge']['branch']}.",
            "Look at that commit. A second merge of one result is a second commit of the same work.",
        )
    if "abandoned" in account:
        raise Problem(f"Run {run_id} was abandoned at {account['abandoned']['at']}.",
                      "Delegate the task again if it still needs doing.")
    measure.not_a_delegation(run_id, account, "merge")
    # Whose private copy this is. A run a later attempt carried on from has
    # none, and merging it would put its tree over the chain still going in it.
    judge.a_copy_of_its_own(run_id, account)
    judgement = account.get("judgement")
    if not judgement:
        raise Problem(f"Run {run_id} has not been judged, so there is no tree to merge.",
                      f"Run `routemark judge --run {run_id}`, review what it captures, and merge that.")
    onto = _a_move_to_catch_up_on(run_id, account)
    _no_submodule_where_the_branch_is_now(run_id, account, onto)  # DELEG-12, moved or not, before any gate
    if onto is not None:
        # MERGE-1, DELEG-3: the branch moved. What would merge is the judged change on top of it,
        # and every gate below is met there, on that tree, by `_merge_on_top_of`.
        return _merge_on_top_of(onto, run_id, record_dir, account, judgement, accept, waiver, clearings,
                                cleared_by, on_tree, say, accept_check, floor)

    # SAFE-4, before anything else, and the only thing past it is the user
    # clearing every finding in person, in this call, on the result they read.
    _the_numbers_must_be_of_the_judged_result(run_id, judgement, clearings, on_tree)
    # What the start commit already held is said as the fact it is, and plays no
    # part in what follows: the check below reads the scan's `hits` alone.
    already = already_there_in_words(judgement.get("credential_scan"), judgement.get("start_commit"))
    if already:
        say(already)
    cleared = _the_scan_of_the_judged_tree_must_be_clean(
        run_id, judgement, clearings, cleared_by,
        lambda clear, tree: the_blanks_a_merge_needs(account, judgement, waived=waiver, clear=clear, tree=tree))
    for entry in cleared:
        say(f"Cleared by {entry['by']}: {judge.how_a_finding_reads(entry)} -- {entry['why']}")
    if cleared:
        say("Nothing was taken out of the result and the scan still says what it said: what those "
            "clear is this merge only. They are written on the run when it merges, not before; if "
            "the merge is stopped, clear them again on the next attempt. The review still has to "
            "pass or be waived, which is a separate thing.")
    accepted = _the_acceptances(account.get("review"), accept)
    accepted_checks = _the_accepted_checks(judgement, accept_check)
    _the_review_must_allow_this(run_id, account, judgement, accepted, waiver, cleared, accepted_checks)
    if waiver is not None:
        say(f"The review is waived by {waiver['by']}: {waiver['reason']}. The waiver is recorded on the run. "
            "The credential checks still hold, and what merges is still exactly what was judged (MERGE-1).")
    for entry in accepted:
        say(f"Finding {entry['finding']} accepted: {entry['text']} -- {entry['reason']}")
    did_not_pass = {check["number"]: check for check in the_checks_that_did_not_pass(judgement)}
    for entry in accepted_checks:
        say(f"Check {how_a_check_reads(did_not_pass[entry['check']])} accepted -- {entry['reason']}")
    # DELEG-8: said again as the fact it is, before it lands. Judge named it for the reviewer, and
    # the review is the gate: nothing here stops the merge.
    takes_back = judgement.get("takes_back")
    if isinstance(takes_back, list) and takes_back:
        say(judge.takes_back_in_words(takes_back) + " Judge named this for the reviewer, and the "
            "review lets it through.")
    _say_a_rewrite_by_the_checks(judgement, say)

    landed = _land(run_id, account, judgement, accepted, waiver, say)
    return _the_merge_is_done(run_id, record_dir, account, landed, accepted, waiver, cleared, say,
                              accepted_checks, floor)


def _a_move_to_catch_up_on(run_id: str, account: dict) -> str | None:
    """Where the branch has moved to, when a merge has to catch up on it; None when it has not moved.

    The branch is read from the REAL repository. A branch still at the start
    commit merges as it always has, and so does one whose tip IS this run's own
    merge that landed and was never recorded (U5): that is recorded, not caught
    up on. A branch that is gone is loud: there is nothing to merge onto.
    """
    root, branch = Path(account["project"]), _the_branch(account, run_id)
    at = _where_the_branch_is(root, branch)
    if at is None:
        raise Problem(
            f"{branch} is gone from {root}, so there is no branch for run {run_id}'s result to merge onto. "
            "Nothing was merged.",
            f"Put the branch back where it was, or start a new attempt from where the work is now "
            "(`routemark delegate` again).",
        )
    if at == account["start_commit"] or _a_landed_merge_nobody_recorded(run_id, account) is not None:
        return None
    return at


def _no_submodule_where_the_branch_is_now(run_id: str, account: dict, onto: str | None) -> None:
    """DELEG-12 at the merge: the commit the branch is at holds a submodule entry, so nothing is merged.

    `onto` is where the branch moved to, or None when it has not moved. Moved: the attempt started
    on a commit `delegate` let through, and the user's branch gained the entry while the delegate
    worked. The combined tree would carry it, and a checks folder records files only, so the proof
    that the folder is that tree (JUDGE-1) stopped the merge every time in words that called it a
    fault of Routemark's, which it is not (the founder's "A: stop, right words", 2026-12-02). Not
    moved: a run a release before this stop started on a commit that already held the entry, whose
    judged tree holds files only, so landing it would take the entry out and no line would name the
    path (his "Yes, stop it too", 2026-12-03). The branch is read where it is now, never taken from
    the record: a merge of this run's own that landed and was never recorded is a tip with no
    entry, and is recorded as it always was.

    Said before the review is asked for and before anything is built: no review or check gets this
    result merged. The branch is not touched and keeps the entry.
    """
    root = Path(account["project"])
    held = copy.submodules_in(onto or _where_the_branch_is(root, _the_branch(account, run_id))
                              or account["start_commit"], root)
    if not held:
        return
    there_at_the_start = set(copy.submodules_in(account["start_commit"], root))
    gained = [path for path in held if path not in there_at_the_start]
    raise Refusal(
        "DELEG-12",
        (f"your branch gained {copy.submodules_said(gained)} since this run started" if gained else
         f"your branch holds {copy.submodules_said(held)}")
        + ", and Routemark does not merge into a project with a submodule yet. Nothing was merged, and your "
        "repository is as it was.",
        f"Close the attempt: `{runs.abandon_command(run_id)}`.",
    )


def _merge_on_top_of(onto: str, run_id: str, record_dir: Path, account: dict, judgement: dict, accept,
                     waiver: dict | None, clearings: list[dict], cleared_by: str, on_tree: str, say,
                     accept_check=(), floor: dict | None = None) -> dict:
    """Merge a result whose branch moved: the judged change on top of where the branch is now (MERGE-1).

    MERGE-1 as the founder reworded it (2026-09-23): "The tree that merges is
    exactly the tree that was judged, or, when the branch has moved since the
    attempt started, the judged change applied on top of the branch as it is
    now, captured and passed through the project's checks." The charter's
    "What merges is exactly what was judged" holds in that sense: what merges
    is the change that was judged, and the combined tree is captured and
    checked before it merges.

    In this order, and nothing is written into the user's repository before
    the last of them: the review and the accepted findings, which were a
    review of the delegate's change and stand (MERGE-2, JUDGE-4); the combined
    tree built and captured (`_catch_up`), or a conflict that says so; SAFE-4
    on what would merge, read against the commit it is built on, where a
    clearing names the combined tree; every check passed on it; then `_land`,
    with MERGE-4 against the commit the branch moved to and the
    compare-and-swap from there.

    A check that did not pass on the judged tree needs no acceptance here: the
    checks that count are the combined tree's, and every one of them must pass
    (the reading put to the founder on 2026-10-08, and not overruled). So an
    `--accept-check` given on a merge whose branch turns out to have moved
    stops nothing: it is said in one line not to be needed, and no check is
    recorded as accepted. That line is said once the combined tree's checks
    have all passed and never before: a check that is red there too stops the
    merge, and an acceptance cannot be given for it on this merge at all.
    """
    root, branch = Path(account["project"]), _the_branch(account, run_id)
    accepted = _the_acceptances(account.get("review"), accept)
    # None: the branch moved, so the checks of the judged tree are not the ones that count.
    _the_review_must_allow_this(run_id, account, judgement, accepted, waiver, clearings, None)
    if waiver is not None:
        say(f"The review is waived by {waiver['by']}: {waiver['reason']}. The credential checks and "
            "the checks on the combined tree still hold, and this is recorded on the run.")
    for entry in accepted:
        say(f"Finding {entry['finding']} accepted: {entry['text']} -- {entry['reason']}")
    caught = _catch_up(run_id, record_dir, account, judgement, root, branch, onto, say)

    # SAFE-4 on what would merge. The numbers a clearing gives are the combined tree's own.
    if clearings and on_tree != caught["tree"]:
        say(f"The credential findings cleared in this command were numbered on the tree {on_tree}. What "
            f"would merge is the combined tree {caught['tree']}, whose scan is numbered on its own, so none "
            "of them is cleared here.")
        clearings = []
    there = already_there_in_words(caught["credential_scan"], onto)
    if there:
        say(there)
    combined = {"tree": caught["tree"], "credential_scan": caught["credential_scan"]}
    cleared = _the_scan_of_the_judged_tree_must_be_clean(
        run_id, combined, clearings, cleared_by,
        lambda clear, tree: the_blanks_a_merge_needs(account, judgement, moved=True, waived=waiver,
                                                     clear=clear, tree=tree))
    for entry in cleared:
        say(f"Cleared by {entry['by']}: {judge.how_a_finding_reads(entry)} -- {entry['why']}")
    _say_what_failed_on_the_combined_tree(run_id, caught, say)  # what each failed check said, before the stop
    _every_check_passed_on_the_combined_tree(run_id, caught, root, account)
    if accept_check:
        # Only now: said before the line above, it told the user their acceptance was not needed one
        # line before that same check, red on the combined tree too, stopped the merge.
        say("The --accept-check given on this merge is not needed: the branch moved, so the checks that "
            "count are the combined tree's, which must all pass. No check is recorded as accepted.")

    _say_a_rewrite_by_the_checks(caught, say, "the combined tree")
    landed = _land(run_id, account, account["judgement"], accepted, waiver, say, caught=caught)
    return _the_merge_is_done(run_id, record_dir, account, landed, accepted, waiver, cleared, say, [], floor)


def _the_merge_is_done(run_id: str, record_dir: Path, account: dict, landed: dict, accepted: list[dict],
                       waiver: dict | None, cleared: list[dict], say, accepted_checks: list[dict],
                       floor: dict | None = None) -> dict:
    """The merge on record, said, measured, and the attempt's working area taken back.

    `accepted_checks` is each check that did not pass on the judged result and was accepted on
    this merge, with its number, its command and the reason (MERGE-2, JUDGE-4): kept beside the
    accepted findings, the waiver and the clearings, and empty after a move, where none is needed.
    `floor` is what a waiver that went under a floor's permission carries (TEAM-5): the floor's
    sentence as text and the briefing's counter. Nothing sends either (TEAM-1 unchanged).
    """
    record = {**landed, "at": _now(), "accepted": accepted, "accepted_checks": accepted_checks,
              "waiver": waiver, "cleared": cleared, **(floor or {})}
    account["merge"] = credentials.redact_all(record)
    _write(record_dir, account)
    if "merged_on_top_of" in record:
        judged = account["judgement"]["tree"]
        say(f"Run {run_id} merged as {record['commit']} on {record['branch']}, on top of "
            f"{record['merged_on_top_of']}, where the branch had moved to. What merged is the change that was "
            f"judged (the tree {judged}, against {account['start_commit']}) applied on top of it: the tree "
            f"{record['tree']}, which the project's checks passed on.")
    else:
        say(f"Run {run_id} merged as {record['commit']} on {record['branch']}. What merged is the tree that "
            f"was judged: {record['tree']}.")
    # MEAS-3: the merge has landed and is on record, and the window closes here.
    # `record_on` never raises: a figure that cannot be worked out is absent
    # with its reason, and a merge is never unmade by measuring it (POL-4).
    measure.record_on(record_dir, run_id, account, account["merge"]["at"], _write, say)
    # The merge has landed and cannot be undone. Taking the working area back
    # is housekeeping, and housekeeping that trips must not make a landed merge
    # read as a failed one -- the next thing anybody does with a failed merge is
    # try it again. `clean-up` is the backstop for exactly this.
    try:
        _reclaim(record_dir, account, say)
        _reclaim_the_attempts_before(account, say)
    except Exception as error:  # noqa: BLE001 -- the merge is done; say it, never raise over it
        say(f"The merge landed. Taking the attempt's working area back did not finish "
            f"({type(error).__name__}: {credentials.redact(str(error))}). Run `routemark clean-up` "
            "when you can; nothing about the merge depends on it.")
    # After the reclaim's write, the record's last: the task's line into the index of closed tasks, then the
    # figures of the tasks that closed before the rule that keeps one (`measure.after_the_close`).
    measure.after_the_close(run_id)
    # The merge fact and, beside it, what the task saved. The record keeps the
    # whole cost; what is handed back holds none of the Controller's side
    # (ROU-68): `merge --json` prints it, and what it prints is published.
    return {**account["merge"], "saved": measure.handed_back(account.get("cost"))}


def abandon(run_id: str, say=print) -> dict:
    """End an attempt that will not merge, and take its working area back (MERGE-3)."""
    with _locked(run_id, say):
        record_dir, account = _read(run_id)
        if "merge" in account:
            raise Problem(f"Run {run_id} merged already, as {account['merge']['commit']}.",
                          "There is nothing to abandon. Revert the commit if it should not have merged.")
        measure.not_a_delegation(run_id, account, "abandon")
        landed = _a_landed_merge_nobody_recorded(run_id, account)
        if landed is not None:
            raise Problem(
                f"Run {run_id} has already merged, as {landed} on {account['target_branch']}, even "
                "though its record does not say so yet. Recording it as abandoned would say that "
                "nothing merged.",
                f"Run `routemark merge --run {run_id}` again to finish recording it.",
            )
        account.setdefault("abandoned", {"at": _now()})
        _write(record_dir, account)  # said once, by the command line, after the reclaim
        # MEAS-3: an abandoned chain cost what it cost. Nothing was saved, and
        # the account says so rather than setting it against the estimate.
        measure.record_on(record_dir, run_id, account, account["abandoned"]["at"], _write, say)
        _reclaim(record_dir, account, say)
        measure.after_the_close(run_id)  # after the reclaim's write, the record's last
        # The abandonment, and beside it what the delegate used anyway. The
        # record keeps the whole cost (ROU-68).
        return {**account["abandoned"], "saved": measure.handed_back(account.get("cost"))}


# --- MERGE-3: the working area goes; the record stays ------------------------


def _reclaim_a_finished_run(run_id: str, say) -> dict | None:
    """Take back the working area of a run that has merged or been abandoned.

    There is deliberately no way to ask for this from outside: reclaiming a
    run still in flight deletes the copy a delegate is working in. Only a
    merge, an abandonment and `clean_up` reach it, and the record is read again
    inside the lock so a run that is not finished is left alone.
    """
    with _locked(run_id, say):
        record_dir, account = _read(run_id)
        if "merge" not in account and "abandoned" not in account:
            return None
        return _reclaim(record_dir, account, say)


def _reclaim_the_attempts_before(account: dict, say) -> None:
    """Once a chain has merged, take back what its earlier attempts left: their stores, exports and locks.

    An attempt that was carried on is neither merged nor abandoned, so nothing else would ever reclaim
    it. Its judged tree has no further use: the target has moved on to the merge. (An ABANDONED chain is
    different: the earlier attempt gets its work back, so its store stays.) Each id is a run id out of a
    record, so it is validated and its paths are derived, and a chain is walked at most as far as it is long.
    """
    seen, earlier = set(), account.get("after")
    while earlier and earlier not in seen:
        seen.add(earlier)
        try:
            run_id = judge.a_run_id(earlier)
            with _locked(run_id, say):
                record_dir, before = _read(run_id)
                _reclaim(record_dir, before, say)
        except Problem:
            return
        earlier = before.get("after")


def _reclaim(record_dir: Path, account: dict, say) -> dict:
    # Every path here is the state home plus the id of the run that was asked for: the name of its
    # record's directory, never what is written inside the record, which could name another run.
    run_id = judge.a_run_id(record_dir.name)
    work = judge.the_working_area()
    # This run's OWN store and export, under its own id. Only the copy is the
    # chain's, and `a_copy_of_its_own` is the single place that says whose it
    # is: it refuses for a run a later attempt is still working in it, which is
    # exactly the run that must not take it away, and for a `copy_of` that does
    # not confine, which is a path this would otherwise delete. Either way
    # there is nothing here to reclaim but the leavings.
    leavings = [work / (run_id + suffix) for suffix in LEAVINGS]
    try:
        chain = judge.a_copy_of_its_own(run_id, account)
        copy_dir = judge.where_a_chains_copy_sits(chain)
        # On a sandboxed project the copy sits in the chain's one writable place, with the private
        # home and temporary directory beside it (SAFE-1). They go with the copy, after it has
        # been scanned: a harness's session there belongs to a copy that is about to be gone.
        leavings.append(judge.the_box_of(chain))
    except Problem:
        copy_dir = None

    scan = None
    if copy_dir is not None and (copy_dir.is_symlink() or copy_dir.exists()):
        # SAFE-4: what can merge is scanned when it is cleaned up, while there is still something to
        # scan, by the start commit's ignore rules and compared with the start commit, as the scans
        # at stop and at judge are (the founder's rewording of 2026-09-29: the MacBook trial's
        # clean-up walked `node_modules` and `.venv` again, for minutes, over what can never merge).
        scan, _ = scan_what_can_merge(copy_dir, account.get("project"), account.get("start_commit"), say)
        for hit in scan["hits"]:
            say(f"A credential may be in what run {run_id} leaves behind: {hit['kind']} at {hit['path']} "
                f"line {hit['line']}. It is being removed with the copy; look at where it came from.")
        # What the start commit already held is recorded with the scan and not said here:
        # it was said when the attempt stopped, when it was judged and at the merge, and
        # "it does not block" means nothing to a working area that is going anyway.
        for missed in scan["unscanned"]:
            say(f"Could not scan {missed['path']} before removing it: {missed['reason']}. "
                "The scan is not complete.")
    earlier = account.get("reclaimed") or {}
    removed = [str(path) for path in ([copy_dir] if copy_dir is not None else []) + leavings
               if _take_away(path)]
    reclaimed = {"at": _now(), "credential_scan": scan or earlier.get("credential_scan"),
                 "removed": sorted(set(removed) | set(earlier.get("removed") or []))}
    account["reclaimed"] = credentials.redact_all(reclaimed)
    _write(record_dir, account)
    if removed:
        say(f"Reclaimed the working area of run {run_id}: {len(removed)} thing(s) removed. Its record "
            "stays.")
    # Last, and only once the record says the area is gone: until here a second
    # attempt at this must be able to take the same lock and finish the job.
    _take_away(work / (run_id + ".lock"))
    _take_away(work / (run_id + ".wake.lock"))  # OBS-9: the wake's send lock goes with the run's other lock
    return account["reclaimed"]


def _take_away(path: Path) -> bool:
    """Remove a file, a link or a whole directory. True when it was there."""
    if path.is_symlink() or path.is_file():
        path.unlink(missing_ok=True)
        return True
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
        return True
    return False


def _what_is_in_a_working_area_no_run_owns(path: Path, say) -> dict:
    """SAFE-4: scan a working area nobody owns before it is taken away, and say what is in it.

    A report, and only a report. `_reclaim` does this for the working area of a
    run that has finished, and writes what it found onto that run; an orphan is
    an orphan because there is no record to write it on, so what is found is
    said and handed back, and nothing else follows from it. It never stops the
    removal and never skips it, and it records nothing.

    What is guarded is the scan itself and the reading of what it came back
    with -- the walk, the files, the lines said about what was found -- so that
    none of those is what leaves a working area behind. Three things are
    outside it: the area's own name is put through the remover before the
    guard, and again while saying that the scan failed, so a remover that threw
    would still be loud; `_take_away` is the caller's and looks after itself;
    and a `say` that is itself broken is not survived, because a report nobody
    can be told is not a report, and Routemark should be loud about that rather
    than tidy in silence.

    Kind, path and line, exactly as everywhere else, and never a value. The
    area's OWN name goes through the remover too: a directory's name is text
    somebody chose, and on an open project a delegate chose it.
    """
    said_as = credentials.redact(str(path))
    try:
        scan = credentials.scan(path)
        for hit in scan["hits"]:
            say(f"A credential may be in {said_as}, which no run record owns: {hit['kind']} at "
                f"{hit['path']} line {hit['line']}. It is being removed with it; look at where it "
                "came from.")
        for missed in scan["unscanned"]:
            say(f"Could not scan {missed['path']} in {said_as} before removing it: "
                f"{missed['reason']}. The scan is not complete.")
        return credentials.redact_all(scan)
    except Exception as error:  # noqa: BLE001 -- a report is not a reason to stop tidying up
        reason = f"the scan itself failed ({type(error).__name__}: {credentials.redact(str(error))})"
        say(f"Could not scan {said_as} for credentials before removing it: {reason}. "
            "The scan is not complete.")
        return {"complete": False, "hits": [], "unscanned": [{"path": ".", "reason": reason}]}


def _held_now(path: Path) -> bool:
    """Whether a command that is running now holds this directory of the working area under a lock.

    `routemark checks` has no run, so no run record owns what it makes. It holds its directory
    under a lock for as long as it lasts (`checks.run`), and the kernel lets go of that lock however
    the command ends, so what a killed one left is not held. Asked without waiting and without
    following a link; what is not a directory, or cannot be asked, is not held.
    """
    try:
        asked = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return False
    try:
        fcntl.flock(asked, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except OSError:
        return False
    finally:
        os.close(asked)
    return False


def clean_up(say=print) -> dict:
    """The backstop (MERGE-3): take back what a merge or an abandoned attempt left.

    Nothing of a run that is neither merged nor abandoned is touched, however
    old it looks: a working area is where a delegate may be working right now.
    A lock is left alone too: pulling one out from under whoever holds it is
    worse than a file left behind. So is a working area no run record owns that
    a command which is running now holds (`_held_now`): it is said, and left.
    """
    home = state.existing_home()
    if home is None:
        say("Routemark has kept no state on this machine yet, so there is nothing to clean up.")
        return {"reclaimed": [], "removed": [], "found": []}
    work, runs = judge.the_working_area(), judge.not_a_link(home / "runs")
    known, finished, claimed = set(), [], set()
    for record in sorted(runs.iterdir()) if runs.is_dir() else []:
        # A record directory not named like a run is not one of ours, and its
        # name never becomes a path to remove (U1).
        if not (record / "run.json").is_file() or not judge.RUN_ID.fullmatch(record.name):
            continue
        known.add(record.name)
        try:
            # The one door every reader of a record goes through: it refuses a
            # record directory, or a `run.json`, that is a LINK to something
            # nobody put in the home (Q-10). A working area is never taken away
            # on the word of a record read any other way -- a forged "direct"
            # record here used to cost a live delegate its private copy.
            _, account = judge._read(record.name)
        except Problem:
            continue  # unreadable: a record all the same, and its working area is not ours to tidy
        if "direct" in account:
            # Q-17: work the Controller did itself. It is a run, but it has no
            # copy, no store and no export, so its id owns nothing in the
            # working area: a directory wearing that name is owned by nobody
            # and is exactly what this command takes back.
            known.discard(record.name)
            continue
        if "merge" in account or "abandoned" in account:
            finished.append(record.name)
        else:
            # A run that is neither merged nor abandoned may be working in a
            # copy that carries an EARLIER run's id: down a chain there is one
            # copy and it keeps the first attempt's name (DELEG-8). So "no run
            # record owns it" is not the working area's names any more. A copy
            # a live run points at through `copy_of` is owned, even when the
            # record it is named after has gone missing.
            chain = account.get("copy_of")
            if isinstance(chain, str) and judge.RUN_ID.fullmatch(chain):
                claimed.add(chain)

    left: dict[str, list[Path]] = {}
    for path in sorted(work.iterdir()) if work.is_dir() else []:
        if path.suffix != ".lock":  # a lock is not bulk, and not ours to pull from under whoever holds it
            left.setdefault(path.name.partition(".")[0], []).append(path)
    reclaimed, removed, found, held = [], [], [], False
    for run_id in finished:
        if left.get(run_id):
            if _reclaim_a_finished_run(run_id, say) is not None:
                reclaimed.append(run_id)
    for path in [path for name, paths in sorted(left.items())
                 if name not in known and name not in claimed for path in paths]:
        if _held_now(path):
            held = True
            say(f"Left {credentials.redact(str(path))} alone: a command that is running now holds it, as "
                "`routemark checks` holds what it makes while its checks run.")
            continue
        # SAFE-4: scanned while there is still something to scan. Said, and
        # handed back beside what was removed; there is no run to record it on.
        seen = _what_is_in_a_working_area_no_run_owns(path, say)
        if _take_away(path):
            # The name is the delegate's or the user's to choose, so it is said
            # and handed back the way anything else from outside is.
            said_as = credentials.redact(str(path))
            removed.append(said_as)
            found.append({"path": said_as, **seen})
            say(f"Removed {said_as}: no run record owns it.")
    if not reclaimed and not removed and not held:
        say("Nothing was left behind: every merged or abandoned attempt has already been reclaimed.")
    return {"reclaimed": reclaimed, "removed": removed, "found": found}


# --- MERGE-3: disk use per project -------------------------------------------


def disk() -> list[dict]:
    """What Routemark is using under its state home, per project: records and working areas; and, for an image
    project, its image on the runtime (`image.on_disk`), which is outside the state home."""
    home = state.existing_home()
    if home is None:
        return []
    work, runs = judge.the_working_area(), judge.not_a_link(home / "runs")
    working_areas: dict[str, list[Path]] = {}
    for path in sorted(work.iterdir()) if work.is_dir() else []:
        working_areas.setdefault(path.name.partition(".")[0], []).append(path)
    per: dict[str, dict] = {}
    for record in sorted(runs.iterdir()) if runs.is_dir() else []:
        if not judge.RUN_ID.fullmatch(record.name) or not (record / "run.json").is_file():
            continue
        try:
            _, account = judge._read(record.name)  # never through a link (Q-10)
        except Problem:
            account = {}  # counted, under the name for work no record accounts for
        name = account.get("project") or NO_RUN_RECORD
        row = per.setdefault(name, {"project": name, "bytes": 0, "runs": 0})
        row["runs"] += 1
        # A working area is taken out as it is counted, so what is left at the
        # end is exactly what no run record owns.
        row["bytes"] += _bytes_under(record) + sum(_bytes_under(path)
                                                   for path in working_areas.pop(record.name, []))
    left = sum(_bytes_under(path) for paths in working_areas.values() for path in paths)
    if left:
        per.setdefault(NO_RUN_RECORD, {"project": NO_RUN_RECORD, "bytes": 0, "runs": 0})
        per[NO_RUN_RECORD]["bytes"] += left
    from . import image  # image reaches merge's neighbours: asked where the cycle cannot close

    for name, row in per.items():
        # The founder's 11b of 2026-10-31: an image project's image, which is the user's own and outside the state
        # home, said beside what Routemark keeps; command output (Q-21).
        held = image.on_disk(name) if name != NO_RUN_RECORD else None
        if held is not None:
            row["image"] = held
    return sorted(per.values(), key=lambda row: (-row["bytes"], row["project"]))


def _bytes_under(path: Path) -> int:
    """How much room this takes. Links are counted as themselves and never followed."""
    try:
        if path.is_symlink() or not path.is_dir():
            return path.lstat().st_size
        return sum(_bytes_under(Path(entry.path)) for entry in os.scandir(path))
    except OSError:
        return 0


# --- Q-12: a harness's own sessions, shown but never touched -----------------


def _in_chain_order(run_ids: list[str], after: dict) -> list[str]:
    """`run_ids`, in the order the chain actually ran, by `after` rather than by name or time.

    Two attempts in one chain can land in the same wall-clock second -- a run
    id's timestamp is only that precise, and so is `started` -- so nothing
    here sorts by either. `after` is the fact `delegate --after` itself
    records on each run, and following it is exact regardless of timing.
    """
    remaining = list(run_ids)
    ordered: list[str] = []
    current = next((run_id for run_id in remaining if after.get(run_id) not in remaining), None)
    while current is not None:
        ordered.append(current)
        remaining.remove(current)
        current = next((run_id for run_id in remaining if after.get(run_id) == ordered[-1]), None)
    return ordered + remaining  # never drops one, even if a chain looked broken


def _forget_command(harness_name, session: str) -> str | None:
    """The named harness's own command for deleting `session`, or None when it offers no such thing.

    The adapter is found the one way anything here names a harness: by asking
    `harnesses.adapters()`, the same list `delegate._adapter` uses. Nothing
    below ever writes a harness's name itself (SETUP-3): a harness Routemark
    has never heard of, or one whose adapter has not grown this optional entry,
    simply has nothing to offer here.
    """
    for adapter in harnesses.adapters():
        if adapter.NAME == harness_name:
            maker = getattr(adapter, "forget_command", None)
            return maker(session) if maker else None
    return None


def sessions() -> list[dict]:
    """Every harness session Routemark started (Q-12, MERGE-3): a view over `runs/`, nothing new kept.

    A harness's own sessions stay with the harness and the user, exactly as
    they do when the founder works in it by hand: Routemark never deletes one.
    To be accountable for what its own work leaves behind, it shows them
    instead and lets the user decide.

    One row per distinct (harness, session id): a chain of attempts that
    carried one session on (`delegate --after` on the resume path) shares one
    session id, and is one row listing its run ids in the order the chain
    actually ran -- by each run's own `after`, not by a run id's timestamp:
    two attempts in one chain can land in the same wall-clock second, where a
    run id no longer says which came first. A run with no session id at all is
    not a harness session and is not listed.

    `copy_gone` is true when none of the row's run ids still has its private
    copy in the working area: the session then belongs to a directory that no
    longer exists, so the harness can still show it but cannot usefully
    continue it. Every path here is the working area plus a run id already
    checked to be one -- never a path a record itself names (U1).

    Everything that came out of a record passes through the redactor before
    it is returned, the same as any other view over `runs/`.
    """
    home = state.existing_home()
    if home is None:
        return []
    work, runs = judge.the_working_area(), judge.not_a_link(home / "runs")
    by_session: dict[tuple, dict] = {}
    order: list[tuple] = []
    for record in sorted(runs.iterdir()) if runs.is_dir() else []:
        if not judge.RUN_ID.fullmatch(record.name) or not (record / "run.json").is_file():
            continue
        try:
            _, account = judge._read(record.name)  # never through a link (Q-10)
        except Problem:
            continue  # a session out of a record read unsafely is not one Routemark started
        session = account.get("session")
        if not isinstance(session, str) or not session.strip():
            continue
        key = (account.get("harness"), session)
        row = by_session.get(key)
        if row is None:
            row = {"harness": account.get("harness"), "session": session, "project": account.get("project"),
                   "runs": [], "after": {}, "last_used": "", "_copy": False}
            by_session[key] = row
            order.append(key)
        row["runs"].append(record.name)
        row["after"][record.name] = account.get("after")
        row["last_used"] = max(row["last_used"], account.get("ended") or account.get("started") or "")
        row["_copy"] = row["_copy"] or judge.where_the_copy_is(record.name, account) is not None
    rows = []
    for key in order:
        row = by_session[key]
        copy_gone = not row.pop("_copy")
        run_ids = _in_chain_order(row.pop("runs"), row.pop("after"))
        rows.append(credentials.redact_all({
            **row, "runs": run_ids, "copy_gone": copy_gone,
            "forget": _forget_command(row["harness"], row["session"]),
        }))
    return rows
