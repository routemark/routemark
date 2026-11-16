"""The wait is the tool's: `routemark wait`, and `delegate --wait-up-to` on the launcher path.

Two experiments (2026-09-25 and 2026-09-26) saw every headless Controller that started
`routemark delegate` in the background and ended its turn kill its delegate, Sonnet Controllers
against the skill's plain words. The founder: "The waiting failure is the framework's fault. The
solution is a mechanism, not skill text." So a Controller runs `delegate` in the foreground and
does nothing until it returns. Where its tool cannot wait that long (Claude Code's Bash tool caps a
call at ten minutes), the delegate must be the launcher's child (DELEG-10), and the wait returns at
a bound the CALLER gives -- there is no default -- with the facts and the exact line that waits on.

What is said is facts, never a cause (`docs/decisions/who-concludes.md`): whether the run did work
(`diagnose.did_work`, the one answer, through `progress.read`), when its log last grew, and whether
its process is alive (`progress._is_alive`, the one liveness rule, through `progress.read`). Where
that reads "cannot tell" (inside Codex's sandbox `ps` cannot start), the wait says so and watches
the record alone.

A wait is over, too, as soon as the run's delegate has a question open through its ask folder
that no earlier return has printed (the founder, 2026-10-09, and his A of 2026-10-13). A real
sandboxed run of 2026-10-09 (20261009T103555-de7faf): a delegate that asked and was not answered
waited about 100 seconds for its answer, twice, and then went on; a wait that returned only at its
bound printed the question minutes after that. Which questions a wait returns for is `watch`'s to
say; the words are `still_said`'s; which questions have been printed is the one file
`PRINTED`, written by the command that printed them (`printed_now`) and read by `watch`.

`watch` READS. It signals nothing, locks nothing and writes nothing; the launcher's child finishes
the record it watches.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shlex
import stat
import time

from . import diagnose, progress
from .errors import Problem

# A whole number of seconds, minutes or hours: 540, 540s, 9m, 1h. Nothing else, and never zero.
_DURATION = re.compile(r"([1-9][0-9]{0,6})([smh]?)")
_UNIT = {"": 1, "s": 1, "m": 60, "h": 3600}

EXIT_STILL_RUNNING = 3  # the wait returned and the run goes on: 0 is a run that ended well, 1 one that did not

_POLL = 0.2   # seconds between reads of the record, which is one small file
_ASK = 1.0    # seconds between asks of the machine whether the process is there

# Which of a run's questions a return has printed: Routemark's own file beside the run's `run.json`,
# a JSON list of the questions' numbers. Written by the command that printed (`printed_now`, from
# `cli._still_running` and nowhere else), read by `watch` (`_printed`). A question number is at most
# three digits (`asks.A_NUMBER`), so a whole list of them is far below this.
PRINTED = "printed-questions.json"
_PRINTED_AT_MOST = 16 * 1024
_A_DIRECTORY_ITSELF = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW  # as `sandbox` and `asks` open one


def duration(text) -> int:
    """`--wait-up-to`'s value in seconds, or a Problem saying the forms it takes."""
    found = _DURATION.fullmatch(text) if isinstance(text, str) else None
    if found is None:
        raise Problem(f"`--wait-up-to {progress._as_data(str(text), 40)}` is not a length of time to wait.",
                      "Give a whole number of seconds, minutes or hours: 540, 540s, 9m or 1h.")
    return int(found.group(1)) * _UNIT[found.group(2)]


class StillRunning(Exception):
    """The wait returned and the run goes on: its bound passed, a signal ended the wait, or the
    run's delegate asked a question while it was waited on (`asked`).

    Not a Problem and not a Refusal: nothing went wrong and nothing was stopped. `up_to` is the
    bound as the caller typed it (already checked by `duration`), None when there was none.

    `woken` (OBS-9): the run's wake is set up, so the command ends on `wake.WOKEN_SAID` in place of the
    line that waits on. `delegate --wake` raises it before any wait, with no bound: it did not wait.
    """

    def __init__(self, run_id: str, up_to: str | None, signalled: str | None = None, asked: bool = False,
                 woken: bool = False):
        super().__init__(run_id)
        self.run_id, self.up_to, self.signalled, self.asked = run_id, up_to, signalled, asked
        self.woken = woken


def _the_record(run_id: str) -> dict:
    from . import judge  # judge reaches delegate, which reaches here

    try:
        kept = json.loads((judge.where_a_run_is_kept(run_id) / "run.json").read_text())
    except (OSError, ValueError):
        return {}
    return kept if isinstance(kept, dict) else {}


def _open_in(questions) -> set:
    """The numbers of the questions in `progress`'s list that have words and no answer."""
    return {one.get("number") for one in questions or []
            if isinstance(one, dict) and "answered_at" not in one and not one.get("empty")}


def _printed(record_dir) -> set:
    """The numbers in the run's `PRINTED`, read as narrowly as it can be; an empty set otherwise.

    The directory is the run's own (`judge.where_a_run_is_kept`, from the state home and the checked
    run id), opened as the directory itself and the file relative to it: O_NOFOLLOW refuses a link,
    O_NONBLOCK a pipe somebody would have this wait on, the fstat says a regular file, and no more
    than `_PRINTED_AT_MOST` is read. What it holds must be a JSON list of whole numbers. Anything
    else -- missing, a link, too long, another shape -- is "nothing printed yet": a wait then
    returns for every open question, which is what the first wait on a run does. Never raises.
    """
    try:
        held = os.open(record_dir, _A_DIRECTORY_ITSELF)
    except (OSError, TypeError, ValueError):
        return set()
    try:
        descriptor = os.open(PRINTED, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=held)
    except OSError:
        return set()
    finally:
        os.close(held)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return set()
        raw = os.read(descriptor, _PRINTED_AT_MOST + 1)
    except OSError:
        return set()
    finally:
        os.close(descriptor)
    if len(raw) > _PRINTED_AT_MOST:
        return set()
    try:
        numbers = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):  # a bad decode or bad JSON; or nesting a decoder recursed into
        return set()
    if not isinstance(numbers, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in numbers):
        return set()
    return set(numbers)


def not_yet_printed(run_id: str, told: dict) -> set:
    """The questions in `told` with words and no answer that no return has printed. Never raises."""
    from . import judge  # judge reaches delegate, which reaches here

    try:
        record_dir = judge.where_a_run_is_kept(run_id)
    except Problem:
        return set()
    return _open_in(told.get("questions")) - _printed(record_dir)


def printed_now(run_id: str, told: dict) -> None:
    """Mark as printed every question with words and no answer in `told`, which was just printed.

    Called by `cli._still_running` after it has printed, and by nothing else: `watch` only reads the
    mark. Written as the union of what the mark held and what was printed, whole: under a name of
    its own in the run's directory, opened as the directory itself, then renamed over `PRINTED`, so
    a reader never meets half a list and a link standing there is replaced, never written through.
    Nothing printed, nothing written. It never raises: a mark that could not be written leaves the
    next wait to return for the question again, which says it again.
    """
    from . import judge  # judge reaches delegate, which reaches here

    now = {n for n in _open_in(told.get("questions")) if isinstance(n, int) and not isinstance(n, bool)}
    if not now:
        return
    try:
        record_dir = judge.where_a_run_is_kept(run_id)
        held = os.open(record_dir, _A_DIRECTORY_ITSELF)
    except (Problem, OSError):
        return
    temporary = f".{PRINTED}.{secrets.token_hex(8)}.tmp"
    try:
        made = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=held)
        with os.fdopen(made, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(sorted(_printed(record_dir) | now)) + "\n")
        os.rename(temporary, PRINTED, src_dir_fd=held, dst_dir_fd=held)
    except OSError:
        try:
            os.unlink(temporary, dir_fd=held)
        except OSError:
            pass
    finally:
        os.close(held)


def open_questions(run_id: str, record: dict) -> set:
    """The numbers of the questions this run's delegate has asked through its ask folder, in
    words, that nobody has answered yet and that it may still be waiting on.

    Read the one way a run's questions are read while it goes, and no other:
    `progress._the_questions`, which is what `progress.read` hands back as `questions` (live from
    the folder through `asks.questions_of`: every step opened without following a link, a regular
    file, capped, through the credential remover, and it never raises). A question file that holds
    nothing is not one yet: it is still being written, or a write that failed, and a wait that
    returned for it would hand its Controller a question with no words. None at all once the
    harness has ended (`harness_ended` on the record, while Routemark finishes its own checks of
    the copy): nobody is waiting for an answer then, and the end of the run says each question
    still open with the command that carries the run on (`unanswered_said`).
    """
    if record.get("harness_ended"):
        return set()
    return _open_in(progress._the_questions(run_id, record)["questions"])


def watch(run_id: str, up_to: int | None = None, signalled: list | None = None,
          asked: list | None = None, every_open_question: bool = False) -> dict:
    """Wait on a run's record, reading only, and hand back `progress.read` of it when the wait is over.

    Over when the record says the run ended, when its process is gone with no end recorded, when
    `up_to` seconds have passed, or when something is put in `signalled`. A process that cannot be
    told about (`_is_alive` None) is watched through its record alone, with no limit but `up_to`.

    Over, too, at once and on its first look as well, when the run's delegate has a question open
    through its ask folder, with words and no answer, that NO EARLIER RETURN HAS PRINTED (the
    founder's A of 2026-10-13: "a wait also returns at once for a question that is open and that
    no earlier return has printed. The asking command marks a question as printed when it prints
    it; the watcher only reads that mark."). Until then a wait returned only for a question new
    since it began, and W03's question 2, asked three seconds after one wait returned at its bound
    and three seconds before the next began, was printed when that next wait reached its bound,
    nine minutes later; its delegate waits about 100 seconds for an answer, once or twice. The
    numbers of those questions are then put in `asked`, sorted, which is how the caller knows why
    the wait is over: nothing is added to what is handed back. A question in the mark never ends a
    wait by itself, however many waits follow: a Controller that saw a question and chose to wait
    again is not handed the same return at once, and the question is still said when the wait
    returns another way (`still_said`).

    `every_open_question` (OBS-9; the founder's design answer 6, 2026-10-16: "B: yes, under the wake
    only"): with the run's wake set up, a question with words and no answer ends the wait at once
    whatever the mark says; `asked` carries the numbers as without it. Without it, as above.

    The mark is `PRINTED`, beside the run's record, written by the print path only
    (`printed_now`, from `cli._still_running`); this reads it (`_printed`) and writes nothing. The
    folder and the mark are looked at as often as the machine is asked about the process, once a
    second, through `open_questions`; a record that could not be read just then is not looked
    behind, because which folder is the run's is read off it.

    The one-run case of `watch_several` (ROU-198), whose one loop does all of the above.
    """
    watch_several([run_id], up_to, signalled, asked, {run_id} if every_open_question else frozenset())
    return progress.read(run_id)


def watch_several(run_ids: list, up_to: int | None = None, signalled: list | None = None,
                  asked: list | None = None, every_open_question=frozenset()) -> str | None:
    """Wait on the records of every run in `run_ids`, reading only, and hand back the id of the FIRST that needs
    the Controller, or None when `up_to` seconds passed or something was put in `signalled` first (ROU-198, the
    founder's A of 2026-10-24: "routemark wait takes --run more than once and returns on the first that needs
    the Controller").

    A run needs the Controller exactly when a one-run wait on it would be over (`watch`, above): its record says
    it ended, its process is gone by the one liveness rule with no end recorded, or its delegate has a question
    open, with words and no answer, that no earlier return printed; under the run's wake (its id in
    `every_open_question`, OBS-9) any such question. The numbers of the questions a wait returned for are put in
    `asked`, sorted. One loop, one tick for every run: on each tick the runs are looked at in the order given,
    each through every way it can be over before the next, and the first found is returned. Each run is looked
    at in the one-run loop's order: its record, then (when due) its process, then the bound, which returns None
    before any question is looked for, then (when due) a question; so a wait on one run is what it was. Every
    run is checked to be one before any is watched (`judge.where_a_run_is_kept`, loud for a run nobody has
    heard of).

    It reads, and nothing else: it signals nothing, locks nothing and writes nothing.
    """
    from . import judge

    record_dirs = {run_id: judge.where_a_run_is_kept(run_id) for run_id in run_ids}  # loud, before any is watched
    signalled = [] if signalled is None else signalled
    asked = [] if asked is None else asked
    began, looked = time.monotonic(), float("-inf")
    while not signalled:
        due = None  # once a tick, where the one-run loop asked it: after the first record is read
        for run_id in run_ids:
            record = _the_record(run_id)
            if record.get("ended"):
                return run_id
            if due is None:
                due = time.monotonic() - looked >= _ASK
                if due:
                    looked = time.monotonic()
            if due and progress._is_alive(record.get("delegate_process")) is False:
                return run_id  # read again by the caller: an end written as the process went is still an end
            if up_to is not None and time.monotonic() - began >= up_to:
                return None  # before the look below: a wait whose bound has passed says so, whatever was asked
            if due and record:
                unprinted = open_questions(run_id, record) - (set() if run_id in every_open_question
                                                              else _printed(record_dirs[run_id]))
                if unprinted:
                    asked.extend(sorted(unprinted))
                    return run_id
        time.sleep(_POLL)
    return None


def wait_line(run_ids, up_to: str | None) -> str:
    """The line that waits on: `routemark wait` with a `--run` for each run, in the order given, and the bound
    as the caller typed it (already checked by `duration`), where one was given. Every `routemark wait` line a
    return prints comes from here, for one run and for several."""
    return "routemark wait" + "".join(f" --run {run_id}" for run_id in run_ids) + \
        (f" --wait-up-to {up_to}" if up_to else "")


def _listed(run_ids) -> str:
    return ", ".join(run_ids[:-1]) + " and " + run_ids[-1] if len(run_ids) > 1 else "".join(run_ids)


def returned_for_said(run_id: str, waited_on) -> str:
    """The one line a wait on several runs says before the lines of the run it returned for (ROU-198): which run
    of those it watched it returned for, and that the others were left as they were, named. Built as drafted
    on the round's sheet (`docs/reviews/wait-many-2026-10-25/WORDS.md`); it changes on the founder's word."""
    others = [one for one in waited_on if one != run_id]
    left = (f"Run {others[0]} was left as it was." if len(others) == 1
            else f"Runs {_listed(others)} were left as they were.")
    return f"This wait watched runs {_listed(list(waited_on))} and returned for run {run_id}. {left}"


def _the_next_when_it_is_over(told: dict) -> str:
    """Judge a run that did work, abandon one that did none: `diagnose.did_work`'s answer, as `progress` read it."""
    return f"routemark {'judge' if told['did_work'] else 'abandon'} --run {told['run']}"


def still_said(told: dict, up_to: str | None, signalled: str | None, asked: bool = False,
               unprinted: bool = False, woken: bool = False) -> tuple[list[str], str]:
    """The facts about a run the wait left going, in one line, and the exact line that waits on.

    Then each question its delegate asked through its ask folder and has not had answered, a line
    each, in `progress`'s words (`progress.question_said`, the one place a question is put into
    words, with `routemark answer` filled in), and a folder that holds more than is read, as
    `progress` says it (U4, the usability round of 2026-10-05: a Controller on the launcher's bounded
    waits was told to wait again while its delegate waited on it). The wait line stays the caller's
    LAST line: both Controller skills say to run the line printed last.

    `asked` is a wait that is over because the delegate asked while it was waited on (`watch`, and
    `delegate`'s own wait on a launched run). Its first sentence is the founder's, agreed
    2026-10-09, and is held HERE and nowhere else, so a change to it is one edit.
    A signal that ended the wait is said as that, whatever was asked meanwhile.

    A return at the bound with no signal and nothing new ends its first line with one more
    sentence, the founder's (ROU-169, his A of 2026-10-13: "one factual line when it returns with
    nothing new (a fact for the Controller, never a rule)"), held here and nowhere else. `unprinted`
    is a question open that no earlier return printed, asked after the wait's last look: something
    new, so the sentence is not said; nor is it while the harness is finishing.

    `woken` (OBS-9): the run's wake is set up. The last line is then `wake.WOKEN_SAID` in place of the
    line that waits on, and everything above it is as without it; but for `delegate --wake`, which
    returns before any wait (no `up_to`), whose first sentence says that instead of a bound passing.
    """
    from . import wake

    run_id = told["run"]
    at_once = woken and not signalled and not asked and up_to is None  # `delegate --wake`: it did not wait
    if signalled:
        first = f"The wait on run {run_id} ended on {signalled}; the run goes on."
    elif at_once:
        first = f"Run {run_id} goes on, and this command did not wait for it."
    elif asked:
        # The bound as it was given, where one was: the wait did not run to it.
        first = (f"Run {run_id} has not ended: its delegate asked a question, so this wait returned"
                 + (f" before its {up_to} were up." if up_to else "."))
    else:
        # The only other way this is reached is the bound passing, so `up_to` is always there when
        # the wait was neither signalled nor over for a question: there is no fourth way out.
        first = f"Run {run_id} has not ended after {up_to} of waiting."
    # The founder's sentence (ROU-169), at a return at the bound with nothing new, and only there;
    # never while the harness is finishing, which the line already says has ended (his yes, 2026-10-13).
    nothing_new = ("" if signalled or asked or unprinted or at_once or told.get("finishing")
                   else " Nothing new since this wait began: no new question and no end.")
    so_far = "" if told.get("finishing") else " so far"  # a harness that has ended did what it did
    work = f"It did work{so_far}." if told["did_work"] else f"It did no work{so_far}."
    if told.get("finishing"):
        # The MacBook trial of 2026-09-29: a log that stopped growing read as a hang, when the
        # harness had ended and Routemark was doing its own checks of the copy.
        quiet = progress.finishing_said(told["harness"], told["finishing"])
    else:
        quiet = ("Its harness has said nothing yet." if told["since_last_said"] is None
                 else f"Its log last grew {progress._how_long(told['since_last_said'])} ago.")
    alive = {True: "Its process is alive.",
             False: "Its process is not alive."}.get(
                 told["alive"], "Whether its process is alive cannot be told here, so this wait watched the "
                                "run's record alone.")
    command = wait_line([run_id], up_to)
    if woken:
        command = wake.WOKEN_SAID  # OBS-9: in place of the line that waits on, and only there
    question_lines = [progress.question_said(question, run_id, waiting=True, project=told.get("project"))
                      for question in told.get("questions") or [] if "answered_at" not in question]
    return [f"{first} {work} {quiet} {alive}{nothing_new}", *question_lines, *progress.questions_unread_said(told)], \
        command


def gone_said(told: dict) -> tuple[list[str], str]:
    """A run whose process is gone and whose record has no end: the facts, and the one next command."""
    work = ("It did work: a session, a finished step or some usage." if told["did_work"]
            else "It did no work: no session, no finished step and no usage.")
    return ([f"Run {told['run']} recorded no end, and its process is not alive. {work}"],
            _the_next_when_it_is_over(told))


def unanswered_said(run_id: str, told: dict) -> list[str]:
    """Each question a run's delegate asked through its ask folder that nobody answered, for a run
    that HAS ENDED: a line each, in the sentence `progress` says for one then
    (`progress.question_said`, the one place a question is put into words): nobody is waiting, and
    the command that carries the run on with the answer. One already answered is not said again.
    A delegate's own words: quoted and redacted there, as at a wait's bound.

    The one place the end of a run takes them from: `ended_said` for a run that ended by itself or
    was held, and `wait` after its own words for a run that was stopped by hand (`cli._wait`; the
    founder's U2 of 2026-10-09, after a `wait` on a stopped run said nothing of a question
    `progress` showed). `still_said` says one while the run goes, with `routemark answer`.

    An entry of the list that is not an object is passed over, as `delegate._the_question_it_asked`
    passes over it: Routemark never writes one, and a record somebody edited must not end `wait` on
    a stopped run in a traceback where it used to print the stop's own line.
    """
    return [progress.question_said(question, run_id, waiting=False, project=told.get("project"), record=told)
            for question in told.get("questions") or []
            if isinstance(question, dict) and "answered_at" not in question]


def ended_said(account: dict, told: dict) -> tuple[list[str], str | None]:
    """How a run that ENDED is said, for `delegate` and `wait` alike: lines, then the one next command.

    The next command is `judge` for a run that did work, finished or not (a run that did work is
    offered judge first and never abandon), and None for one that did none: `delegate` then prints
    its filled-in retry, and `wait` its abandon.

    A run HELD at its budget (DELEG-11) is said as `delegate` says it when it holds in this
    process: the fact (`progress.hold_said`, the one place), the facts, then the two ways on
    (`progress.hold_next_said`); the next command is `judge`, which the caller does not run in
    place for a held run.

    However it ended, each question its delegate asked through its ask folder that nobody answered
    is said, a line each, in the sentence `progress` says for one once the run has ended
    (`unanswered_said`, above). A sandboxed delegate is told to ask about a denial and carry on
    meanwhile (the founder, 2026-10-08), so a run can end with a question nobody saw, and
    `still_said` says one only while the run goes.

    However it ended having done work, what the attempt used is said straight after the first of
    those lines (MEAS-9, the founder, 2026-10-11): after the hold's own sentence, after "finished
    in", after "ran for". The sentences and their numbers are `progress.used_said`'s, the one place
    they are worded, worked out here where they are said, from the record and from `told`, the
    adapter's reading of the kept log. A sentence that cannot be worked out is left out, on its
    own (his "2 A" of 2026-10-11), and it never raises: every other line here is exactly what it
    was before these existed. A run that did no work is said nothing new of.
    """
    run_id = account["run"]
    # What the delegate asked, and the harness answered no to for the user, is said here as `progress`
    # says it (W-9, the second rehearsal): a refused read otherwise ended on "(it said nothing at the end)".
    facts = progress.all_asked_said(told) + unanswered_said(run_id, told) + progress.evidence_said(told)
    if isinstance(account.get("held"), dict):
        lines = [f"Run {run_id} was {progress.hold_said(account['held'], account.get('harness'))}"]
        lines += progress.used_said(account, told)
        return lines + facts + progress.hold_next_said(run_id, account.get("project"), account), _the_next_when_it_is_over(told)
    if not told["failed"]:
        lines = [f"{account['harness']} finished in {account.get('seconds')}s. Its copy is at {account.get('copy')}.",
                 *progress.used_said(account, told),
                 f"Its last words: {progress._quoted(account['message'])}" if account.get("message")
                 else "(it said nothing at the end)"]
        return lines + facts, f"routemark judge --run {run_id}"
    if diagnose.did_work(account):
        steps = (account.get("usage") or {}).get("steps") or 0
        lines = [f"{account['harness']} ran for {account.get('seconds')}s and {steps} step(s) finished."]
        lines += progress.used_said(account, told)
        lines += facts
        lines.append(f"Its private copy at {account.get('copy')} may hold a result. Look at what is there before "
                     "deciding anything else:")
        return lines, f"routemark judge --run {run_id}"
    return facts, None


def retry_said(account: dict, task: str | None = None, hidden: str | None = None) -> list[str]:
    """The honest retry after a run that ended having done no work: the paragraph, the command, and
    the lead-in to reclaiming it (the abandon command is the caller's own next line, exactly as
    `ended_said`'s command is: `wait` and `delegate` say the same two lines this way, PW-round F3).

    Built from the record (SAFE-4: it keeps the harness/provider/model actually run with, and the
    marks -- began, estimate, kind -- already redacted when they were written), plus `task` and
    `hidden` when the caller still has the paths as typed for this attempt. `delegate` has them;
    `wait`, working from the record alone, does not, and leaves them out of the retry it prints.
    """
    from . import credentials

    def typed(value: str) -> str:
        return shlex.quote(credentials.redact(value))

    retry = "routemark delegate --project " + typed(account["project"])
    if task:
        retry += " --task " + typed(task)
    retry += (f" --harness {shlex.quote(account['harness'])} --provider {shlex.quote(account['provider'])}"
              f" --model {shlex.quote(account['model'])}")
    if isinstance(account.get("effort"), str):
        retry += " --effort " + typed(account["effort"])  # DELEG-4: the level is a fourth name of the run's
    if hidden:
        retry += " --hidden " + typed(hidden)
    marks = account.get("task") if isinstance(account.get("task"), dict) else {}
    for flag, value in (("--began", marks.get("began")), ("--estimate", marks.get("estimate_tokens")),
                        ("--kind", marks.get("kind"))):
        if value:
            retry += f" {flag} {typed(str(value))}"
    if isinstance(account.get("controller"), str) and account["controller"].strip():
        retry += " --controller " + typed(account["controller"])
    return ["This attempt did no work, so it never became a reviewed attempt that `--after` could carry on "
            "from. The honest retry, once you have found and fixed the cause, is a new first attempt with "
            "the same marks so nothing already spent is lost. It repeats this run's harness, provider and "
            "model: if one of those was the cause, change it in the command before you run it:",
            retry, "",
            f"And because run {account['run']} has nothing to keep, reclaim it:"]
