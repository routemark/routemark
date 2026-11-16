"""OBS-4, the asking half: the folder a delegate asks its Controller through, and the one place it is handled.

The decision is docs/decisions/delegate-questions.md, option A (the founder,
2026-09-24). A delegate that needs a decision it cannot make writes
`<N>/question.txt` in its run's ask folder with a few lines of plain shell, and
waits for `<N>/answer.txt` beside it; the Controller writes that answer with
`routemark answer`. Plain shell and not a command of Routemark's, because
`routemark` cannot start inside the sandbox: its files are under the user's
home, which a sandboxed delegate may not read (measured by the coordinator on
2026-09-24). Plain text and not JSON, because a model writing JSON by hand in a
shell gets its quoting wrong, and Routemark needs nothing from the file but the
words: the number is the folder's name, and when it was asked or answered is
each file's own modification time.

A question and its answer are facts with times, never a status, a stop, a
setting or a wait inside Routemark. Nothing here refuses anything.

**Where.** The folder is DERIVED from the state home and the run id, never
taken from a record: in a sandboxed chain's box, the delegate's one writable
place, beside `copy`, `home` and `t` (`<box>/ask/<run id>`), and on an open
project in the working area beside the copy (`<working area>/<run id>.ask`).
Never inside the private copy, where it would be part of the result and could
merge. It is made owner-only before the harness starts, and it goes when the
run's working area is reclaimed: the box takes the sandboxed one with it, and
`merge.LEAVINGS` names the open one.

**How narrowly.** A delegate can write anything into its own ask folder, and on
an open project it can reach the state home: a LINK standing where the folder,
a question's folder or either file should be leads wherever its author chose.
So everything below the box or the working area is opened without following a
link at every step -- each directory opened as the directory itself and the
next step taken relative to it, as `sandbox._ours` walks -- only a regular file
is read, no more than the cap, and every word goes through the credential
remover before anything is cut, shown, written or kept. Anything that is not
there, is a link or is not a regular file is simply not a question.

**The delegate can answer itself.** Whatever it can write, it can forge a reply
in. That is harmless -- a delegate that answers itself has only its own task to
fool, and what merges is still what was judged -- and it is why the answer file
is never read as a message from anybody in particular.
"""

from __future__ import annotations

import errno
import json
import os
import re
import secrets
import stat
from datetime import datetime, timezone
from pathlib import Path

from . import credentials

VARIABLE = "ROUTEMARK_ASK_DIR"  # the one thing added to the environment a harness is started with
ASK = ".ask"          # an open project's: <working area>/<run id>.ask, beside the copy
IN_THE_BOX = "ask"    # a sandboxed chain's: <box>/ask/<run id>, beside copy, home and t
QUESTION, ANSWER = "question.txt", "answer.txt"

# The most of a question or an answer that is kept or shown. A longer one is cut, and says so.
CAP = 16 * 1024
# Read this far PAST the cap before anything is cut, so that the remover sees the whole of a
# credential that crosses the cut and removes it before a prefix of it could be kept.
MARGIN = 1024
# The most questions read from one folder. Any more are counted, never read.
SHOWN = 20

# A question's folder is its number, 1 to 999, written plainly: never `01`, `+1` or `1.0`.
A_NUMBER = re.compile(r"[1-9][0-9]{0,2}")

_A_DIRECTORY_ITSELF = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _where(run_id: str, account: dict) -> tuple[Path, list[str]]:
    """The directory Routemark made and trusts, and the steps below it to this run's ask folder.

    Which of the two layouts is read off the working area itself, the way
    `judge.where_a_chains_copy_sits` reads where the copy is: a sandboxed chain
    has its box from before its copy exists, and a link standing where the box
    should be is not one. The chain is `copy_of` as the judge confines it: a
    run id, of a run on this same project.
    """
    from . import judge  # judge reaches delegate, which reaches here: asked where the cycle cannot close

    run_id = judge.a_run_id(run_id)
    box = judge.the_box_of(judge._the_chains_copy(run_id, account))
    if box.is_dir() and not box.is_symlink():
        return box, [IN_THE_BOX, run_id]
    return judge.the_working_area(), [run_id + ASK]


def made_for(run_id: str, account: dict) -> Path:
    """The run's ask folder, made owner-only before the harness starts. Its path, to hand the harness.

    Every step is opened as the directory itself and the next made relative to
    it, so nothing made here can land outside through a link swapped in on the
    way. A link or a file standing where a step belongs is taken away and the
    step made again, as `sandbox._ours` does: the folder is Routemark's, and
    nothing already standing in its place is used as what it claims to be. Each
    step is owner-only whether it was made now or found: `<box>/ask` is shared
    by the attempts of a chain.
    """
    return _made(*_where(run_id, account))


def made_in_the_box(box: Path, run_id: str, under: str = IN_THE_BOX) -> Path:
    """An image run's ask folder, `<box>/ask/<run id>`, made as `made_for` makes it, before the self-check, so the
    container checked is given it as the run's container is (the founder's 3 A of 2026-10-31). `under` names another
    folder of the box, made the same way for one attempt: `image.lay_out` keeps its settings copies there (ROU-213)."""
    from . import judge

    return _made(box, [under, judge.a_run_id(run_id)])


def _made(root: Path, steps: list[str]) -> Path:
    held = os.open(root, _A_DIRECTORY_ITSELF)
    try:
        for step in steps:
            for _ in range(3):  # made, or found in the way and made again; a third time is somebody else's
                try:
                    os.mkdir(step, 0o700, dir_fd=held)
                except FileExistsError:
                    pass
                try:
                    below = os.open(step, _A_DIRECTORY_ITSELF, dir_fd=held)
                    break
                except OSError as error:  # a link (ELOOP) or a file (ENOTDIR) where a directory belongs
                    if error.errno not in (errno.ELOOP, errno.ENOTDIR):
                        raise
                    os.unlink(step, dir_fd=held)
            else:
                raise OSError(errno.ELOOP, f"{root.joinpath(*steps)} keeps turning into something that is not "
                                           "a directory")
            os.fchmod(below, 0o700)
            os.close(held)
            held = below
    finally:
        os.close(held)
    return root.joinpath(*steps)


def _opened(run_id: str, account: dict) -> int | None:
    """The run's ask folder, open as the directory itself, never through a link. None when it cannot be."""
    from .errors import Problem

    try:
        root, steps = _where(run_id, account)
        held = os.open(root, _A_DIRECTORY_ITSELF)
    except (Problem, OSError):
        return None
    try:
        for step in steps:
            below = os.open(step, _A_DIRECTORY_ITSELF, dir_fd=held)
            os.close(held)
            held = below
    except OSError:
        os.close(held)
        return None
    return held


def _below(directory: int, name: str) -> int | None:
    """The folder `name` inside the open `directory`, opened as the directory itself, or None."""
    try:
        return os.open(name, _A_DIRECTORY_ITSELF, dir_fd=directory)
    except OSError:
        return None


def _when(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")


def _read(directory: int, name: str) -> dict | None:
    """`name` in the open `directory`, read as narrowly as it can be, or None when it is not a plain file.

    O_NOFOLLOW refuses a link, O_NONBLOCK a pipe somebody would have this wait
    on, and the fstat of what was opened says a regular file and when it was
    last written. A margin past the cap is read, decoded, put through the
    remover WHOLE, and only then cut to the cap: a credential that crosses the
    cut is removed before any of it is kept, and a cut one says so.
    """
    try:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except OSError:
        return None
    try:
        seen = os.fstat(descriptor)
        if not stat.S_ISREG(seen.st_mode):
            return None
        held = b""
        while len(held) < CAP + MARGIN:
            more = os.read(descriptor, CAP + MARGIN - len(held))
            if not more:
                break
            held += more
    except OSError:
        return None
    finally:
        os.close(descriptor)
    text = credentials.redact(held.decode("utf-8", errors="replace"))
    cut = len(held) > CAP or len(text) > CAP
    return {"text": text[:CAP] if cut else text, "at": _when(seen.st_mtime), "cut": cut}


def questions_of(run_id: str, account: dict) -> dict:
    """What this run's delegate has asked so far, with any answers: facts with times, read from the folder.

    `questions` is in number order, each {number, at, question} and, once
    answered, answered_at and answer; `cut` or `answer_cut` is there when one
    was longer than the cap. A question file that holds nothing but blanks is
    {number, at, empty: true}, with no `question`: it is still being written,
    or a write that failed, and it can still be answered. Only folders named 1 to 999 plainly are looked in;
    `ignored` counts every other name in the folder, and `more` the numbered
    folders past the first SHOWN, which are never read. A numbered folder with
    no question in it yet (the delegate is still writing it) is neither. It
    never raises: nothing a delegate puts in its own folder stops a reader.
    """
    found: dict = {"questions": [], "ignored": 0, "more": 0}
    folder = _opened(run_id, account)
    if folder is None:
        return found
    try:
        names = os.listdir(folder)
        numbered = sorted((int(name), name) for name in names if A_NUMBER.fullmatch(name))
        found["ignored"] = len(names) - len(numbered)
        found["more"] = max(0, len(numbered) - SHOWN)
        for number, name in numbered[:SHOWN]:
            inside = _below(folder, name)
            if inside is None:
                continue  # a link, or a file wearing a number: not a question
            try:
                question, answer = _read(inside, QUESTION), _read(inside, ANSWER)
            finally:
                os.close(inside)
            if question is None:
                continue
            words = question["text"].strip()
            # An empty file is a fact of its own, never a question with no words: still being
            # written, or a write that failed (F37: a refused here-document left one on the trial).
            one = {"number": number, "at": question["at"], **({"question": words} if words else {"empty": True})}
            if question["cut"]:
                one["cut"] = True
            if answer is not None:
                one.update(answered_at=answer["at"], answer=answer["text"].strip())
                if answer["cut"]:
                    one["answer_cut"] = True
            found["questions"].append(one)
    except OSError:
        pass
    finally:
        os.close(folder)
    return found


def a_question_number(given, run_id: str) -> int:
    """The number a person typed for a question, 1 to 999 written plainly, or a Problem saying so.

    `run_id` is the run the question was asked in, already checked to be a run id, so the
    command that shows the number is printed filled in.
    """
    from .errors import Problem

    if not isinstance(given, str) or not A_NUMBER.fullmatch(given):
        raise Problem(
            f"A question is numbered 1 to 999, written plainly, and {credentials.redact(str(given))!r} is not.",
            f"Give the number `routemark progress --run {run_id}` shows beside the question.")
    return int(given)


def answer(run_id: str, account: dict, number: int, text: str) -> dict:
    """Write the Controller's answer beside the question it answers, never through a link. What was done.

    The words go through the remover FIRST: everything after this sees only the
    removed ones. The question's folder is reached as `questions_of` reaches it,
    each step opened as the directory itself, and the question must be there as
    a plain file. An answer already there answers for itself: the same words
    again change nothing and say so; different ones are a Problem that says what
    was already answered, because a delegate that has read one answer is not
    given a second in its place. A new answer is written to a name of its own
    in that same folder and renamed onto `answer.txt`: a rename replaces a link
    standing there and never writes through it, and the delegate never reads
    half an answer.

    It writes the answer and nothing else. The run's record is its delegate's to
    write, whole, when the harness has gone (and it records the answer then).
    """
    from .errors import Problem

    words = credentials.redact(text).strip()
    folder = _opened(run_id, account)
    inside = _below(folder, str(number)) if folder is not None else None
    if folder is not None:
        os.close(folder)
    try:
        question = _read(inside, QUESTION) if inside is not None else None
        if question is None:
            raise Problem(
                f"Run {run_id}'s delegate has asked no question {number}: there is none in its ask folder "
                "(or what stands there is not a plain file), so there is nothing to answer.",
                f"See what it asked, and each question's number, with `routemark progress --run {run_id}`.")
        given = _read(inside, ANSWER)
        if given is not None:
            if given["text"].strip() == words:
                return {"number": number, "answer": words, "already": given["at"]}
            raise Problem(
                f"Question {number} of run {run_id} was already answered at {given['at']}, and a second "
                "answer is not given in its place. The answer it has: "
                f"{json.dumps(given['text'].strip(), ensure_ascii=False)}.",  # F25: a euro sign as itself
                f"If the delegate needs more, it asks again with the next number: watch for it with "
                f"`routemark progress --run {run_id}`.")
        temporary = f".answer-{secrets.token_hex(8)}.tmp"
        made = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=inside)
        try:
            with os.fdopen(made, "w", encoding="utf-8") as handle:
                handle.write(words + "\n")
            os.rename(temporary, ANSWER, src_dir_fd=inside, dst_dir_fd=inside)
        except BaseException:
            try:
                os.unlink(temporary, dir_fd=inside)
            except OSError:
                pass
            raise
        return {"number": number, "answer": words, "question": question["text"]}
    finally:
        if inside is not None:
            os.close(inside)
