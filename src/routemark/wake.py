"""The wake (OBS-9, ROU-169): one message into the Controller's chat for each event, never two.

The founder's answers of 2026-10-16. A Codex Desktop Controller asks for it with one flag on a
delegation, `delegate --wake`, and ends its turn instead of holding a nine-minute wait. Routemark's
launcher, which is outside every sandbox and outlives the asking command, watches the run's record
once a second, as `routemark wait` watches it, and when the delegate asks a question, or the run ends
in any way (finished, held at its budget, stopped by hand, or its process gone by the one liveness
rule), it runs the host's own command ONCE: `codex queue --thread CHAT --message TEXT`, with
Routemark's fixed words, the run id, which event it was, and the one `routemark` command to run next
(his answer 4). Never a delegate's words: nothing free-text enters a message.

What this module holds, and nothing else does:

* the wake record, `runs/<run id>/wake.json` beside `run.json`, written only by the launcher (his
  answer 5, the sixth kind of record): the chat it is bound to, the `codex` command and the version it
  answered at set-up, and each event's send and acceptance times. It is the LEDGER of what was sent:
  an event in it, with or without an outcome, is never sent again (his answer 6), and the mark of the
  questions a wait printed is never consulted. Written whole under a name of its own and renamed, all
  under ONE directory descriptor opened without following a link; read back with O_NOFOLLOW, a
  regular file, at most `_AT_MOST` bytes, of exactly its own keys and shapes, else "no wake record";
* what the asking command gathers before anything is kept (`asked_for`), what the launcher checks and
  answers (`set_up`), and how the asking command reads that answer (`the_answer`). A wake that cannot
  be set up is said in one line (`not_set_up_said`) and the command goes on as without the flag;
* the watcher, the sweep a launcher makes when it starts, the message (`message`) and the send, each
  made under the run's own lock in the working area, so two launchers serving one home send once;
* `told_said`, the ONE place what the Controller was told is put into sentences, each on its own.

The system's own words from `codex` (its standard error, an OSError's text) are the one free text on
this path: they go through the credential remover and `progress._as_data` BEFORE they are kept,
replied, printed or logged (`_the_systems_words`), and again whenever they are printed.

Routemark concludes nothing here: a zero exit from `codex queue` is that the queue took the message,
which is all the record calls `accepted`, never that the chat read it. Nothing is retried, nothing
backs off, nothing waits longer than its bound, and nothing is a stop.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
from datetime import datetime, timezone

from . import asks, credentials, progress, state

RECORD = "wake.json"          # beside the run's `run.json`: the launcher's alone
LOCK = ".wake.lock"           # `work/<run id>.wake.lock`, beside the run's other lock in the working area
CONTROLLER = "codex"          # the one Controller the wake is built for today (his answer 1)
VERSION_WITHIN = 10           # seconds `codex --version` may take at set-up: a bound, not a speed
SEND_WITHIN = 60              # seconds one `codex queue` may take: it caps a hang, and is never waited on again
LOOK_EVERY = 1.0              # seconds between a watcher's looks at the run's record
_AT_MOST = 64 * 1024          # a wake record: twenty questions and an end are far below this
_RECORD_AT_MOST = 16 << 20    # the run's own record, read by the watcher
_WORDS_AT_MOST = 300          # the system's words kept from one `codex` that did not answer
_PATH_AT_MOST = 4096          # bytes of the asking command's PATH the record keeps (his design answer 5)
_A_DIRECTORY_ITSELF = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

# A chat id as Codex gives one, a UUID. Checked here and only here, for the asking command and for the
# launcher alike: `controller_usage._AN_ID` is wider (hex digits and dashes) and answers a session file.
_A_CHAT = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")

EVENTS = ("question", "ended", "gone")
ENDS = ("ended", "gone")  # one end-kind event per attempt: after it the watcher stops

_KEYS = frozenset({"controller", "chat", "codex", "path", "codex_version", "set_up", "launcher", "events"})
_EVENT_KEYS = frozenset({"event", "question", "sending", "exit_code", "accepted", "problem"})
_ASKED_KEYS = frozenset({"controller", "chat", "codex", "path"})
_SET_UP_ANSWER = frozenset({"set_up", "codex_version"})
_NOT_SET_UP_ANSWER = frozenset({"set_up", "why"})

# The founder's words go here once he has given them (the round's words sheet). Placeholders until then.
WOKEN_SAID = ("The wake is set up for this chat: end your turn. Routemark will send one message into this "
              "chat when the delegate asks a question or the run ends.")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def a_chat(value) -> bool:
    """Whether `value` is a chat id of Codex's shape, which the credential remover leaves as it is."""
    return isinstance(value, str) and bool(_A_CHAT.fullmatch(value)) and credentials.redact(value) == value


def _a_sentence(words: str) -> str:
    words = words.strip()
    return words if words.endswith((".", "!", "?")) else words + "."


def _the_systems_words(text) -> str:
    """What a program said, as data: through the remover, then `progress._as_data`, cut to size. Before
    anything keeps it, replies with it, prints it or logs it."""
    return progress._as_data(credentials.redact(str(text or "").strip()), _WORDS_AT_MOST)


def _a_regular_file(path) -> bool:
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except (OSError, TypeError, ValueError):
        return False


def _a_command_path(path) -> bool:
    return isinstance(path, str) and os.path.isabs(path) and _a_regular_file(path)


def _a_path_kept(path) -> bool:
    """A PATH the record keeps: a string the credential remover leaves as it is, of at most `_PATH_AT_MOST` bytes."""
    return (isinstance(path, str) and "\0" not in path and credentials.redact(path) == path
            and len(path.encode("utf-8", "surrogateescape")) <= _PATH_AT_MOST)


def _with_the_asking_path(path: str) -> dict:
    """The launcher's own environment, with the asking command's PATH (his design answer 5): `codex` is run in it."""
    return {**os.environ, "PATH": path}


# --- what the asking command gathers, and says ---------------------------------------------------


def asked_for(controller) -> tuple[dict | None, str | None]:
    """The request's `wake` object, from what THIS command was told; or None and why, in one sentence.

    His answer 6: never a stop. `--controller codex` names the Controller the wake is built for (his
    answer 1); the chat is the variable Codex sets for the command it runs, the one the figure reads
    for the same Controller (`controller_usage.TOLD_IN`), believed only because the Controller named
    is Codex; and `codex` is the one on THIS command's PATH, as an absolute path to a regular file: the
    launcher has no PATH worth having, as the harness's executable is resolved here for the same reason.
    That PATH is kept too, and `codex` is run with it (his design answer 5, 2026-10-16: "B: the asking
    command's PATH, kept in the record"): a `codex` that is a shim needs what this command's PATH finds.
    """
    from .controller_usage import TOLD_IN

    if controller != CONTROLLER:
        return None, ("The wake is built for a Codex Desktop Controller today; `--controller codex` was "
                      "not given.")
    told = os.environ.get(TOLD_IN[CONTROLLER])
    if told is None:
        return None, "This command was not told which Codex chat started it (no `CODEX_THREAD_ID`)."
    if not a_chat(told):
        return None, "This command was told a Codex chat id that is not one (`CODEX_THREAD_ID`)."
    found = shutil.which("codex")
    if not _a_command_path(found):
        return None, "No `codex` command is on this command's PATH."
    path = os.environ.get("PATH", os.defpath)
    if credentials.redact(path) != path or "\0" in path:
        return None, "This command's PATH could not be kept."
    if not _a_path_kept(path):
        return None, "This command's PATH is longer than the record keeps."
    return {"controller": CONTROLLER, "chat": told, "codex": found, "path": path}, None


def not_set_up_said(why: str) -> str:
    """The one line `delegate --wake` says when the wake is not set up; the command then goes on as without it."""
    return (f"The wake is not set up for this run: {_a_sentence(why)} This command waits as it does "
            "without `--wake`.")


def the_answer(said) -> dict:
    """The launcher's reply about the wake, read to exactly one of its two shapes; anything else is "not set up"."""
    if isinstance(said, dict) and set(said) == _SET_UP_ANSWER and said["set_up"] is True \
            and isinstance(said["codex_version"], str):
        return {"set_up": True, "codex_version": progress._as_data(said["codex_version"], 40)}
    if isinstance(said, dict) and set(said) == _NOT_SET_UP_ANSWER and said["set_up"] is False \
            and isinstance(said["why"], str):
        return {"set_up": False, "why": _the_systems_words(said["why"])}
    return {"set_up": False, "why": "The launcher's answer about the wake could not be read."}


# --- the record --------------------------------------------------------------------------------


def _the_run_directory(run_id) -> int | None:
    """The run's own directory, from the state home and the checked run id, each step opened as the directory
    itself without following a link; None otherwise. Never raises."""
    from . import judge

    if not isinstance(run_id, str) or not judge.RUN_ID.fullmatch(run_id):
        return None
    try:
        home = state.existing_home()
        runs = os.open(home / "runs", _A_DIRECTORY_ITSELF) if home is not None else None
    except Exception:  # noqa: BLE001 -- a home that is not Routemark's, or none: no wake record
        return None
    if runs is None:
        return None
    try:
        return os.open(run_id, _A_DIRECTORY_ITSELF, dir_fd=runs)
    except OSError:
        return None
    finally:
        os.close(runs)


def _read_in(held: int, name: str, at_most: int) -> bytes | None:
    """A regular file in the directory `held`, opened without following a link, at most `at_most` bytes."""
    try:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=held)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        chunks, total = [], 0
        while total <= at_most:
            chunk = os.read(descriptor, min(1 << 20, at_most + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
    except OSError:
        return None
    finally:
        os.close(descriptor)
    raw = b"".join(chunks)
    return None if len(raw) > at_most else raw


def _a_time(value) -> bool:
    if not isinstance(value, str) or len(value) > 40:
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def _a_count(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _an_event(event) -> bool:
    """One entry of a record's events, of exactly one of its shapes: started (the intent alone), or finished."""
    if not isinstance(event, dict) or not set(event) <= _EVENT_KEYS or event.get("event") not in EVENTS:
        return False
    if (event["event"] == "question") != ("question" in event):
        return False
    if "question" in event and not (_a_count(event["question"]) and asks.A_NUMBER.fullmatch(str(event["question"]))):
        return False
    if "problem" in event and not isinstance(event["problem"], str):
        return False
    finished = "exit_code" in event
    if finished != ("accepted" in event):
        return False
    if not finished:
        return _a_time(event.get("sending")) and "problem" not in event
    if event["exit_code"] is not None and not _a_count(event["exit_code"]):
        return False
    if event["accepted"] is not None and not _a_time(event["accepted"]):
        return False
    return _a_time(event.get("sending")) or (event.get("sending") is None and "problem" in event)


def _shaped(kept) -> dict | None:
    """A wake record of exactly its own keys and shapes, or None."""
    if not isinstance(kept, dict) or set(kept) != _KEYS:
        return None
    launcher = kept["launcher"]
    if not (kept["controller"] == CONTROLLER and a_chat(kept["chat"])
            and isinstance(kept["codex"], str) and os.path.isabs(kept["codex"]) and _a_path_kept(kept["path"])
            and isinstance(kept["codex_version"], str) and _a_time(kept["set_up"])
            and isinstance(launcher, dict) and set(launcher) == {"pid", "since"} and _a_count(launcher["pid"])
            and (launcher["since"] is None or isinstance(launcher["since"], str))
            and isinstance(kept["events"], list) and all(_an_event(event) for event in kept["events"])):
        return None
    return kept


def _record_in(held: int) -> dict | None:
    raw = _read_in(held, RECORD, _AT_MOST)
    if raw is None:
        return None
    try:
        return _shaped(json.loads(raw.decode("utf-8")))
    except (ValueError, RecursionError):
        return None


def read_record(run_id) -> dict | None:
    """The run's wake record, read as narrowly as it can be; None for "no wake record". Never raises."""
    held = _the_run_directory(run_id)
    if held is None:
        return None
    try:
        return _record_in(held)
    finally:
        os.close(held)


def _write_in(held: int, record: dict) -> None:
    """The whole record, under a name of its own, flushed to disk and renamed over the old, all relative to
    ONE open directory: a link standing where the record goes is replaced, never written through."""
    temporary = f".{RECORD}.{secrets.token_hex(8)}.tmp"
    made = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=held)
    try:
        with os.fdopen(made, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.rename(temporary, RECORD, src_dir_fd=held, dst_dir_fd=held)
    except BaseException:
        try:
            os.unlink(temporary, dir_fd=held)
        except OSError:
            pass
        raise
    try:
        os.fsync(held)  # the rename itself
    except OSError:
        pass


def _the_run_record_in(held: int) -> dict | None:
    raw = _read_in(held, "run.json", _RECORD_AT_MOST)
    if raw is None:
        return None
    try:
        kept = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        return None
    return kept if isinstance(kept, dict) else None


# --- the launcher's side: set-up, the watcher, the sweep, the send ---------------------------------


def _the_version_of(codex: str, path: str) -> tuple[str | None, str | None]:
    """The version number `codex --version` answers on its first line, or None and why, in the system's words."""
    from .summary import _a_version

    try:
        done = subprocess.run([codex, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=VERSION_WITHIN,
                              env=_with_the_asking_path(path))
    except subprocess.TimeoutExpired:
        return None, f"`codex --version` did not answer within {VERSION_WITHIN} seconds."
    except OSError as error:
        return None, f"`codex --version` could not be started: {_the_systems_words(error)}"
    found = _a_version(done.stdout) if done.returncode == 0 else None
    if found is None:
        words = _the_systems_words(done.stderr or done.stdout)
        return None, (f"`codex --version` exited {done.returncode} and said no version"
                      + (f": {words}" if words else "."))
    return found, None


def set_up(run_id: str, asked, launcher: dict, log) -> dict:
    """The launcher's set-up, BEFORE it replies: check what it was asked, ask `codex --version` once, write the
    wake record and start the watcher. Its answer, of one of `the_answer`'s two shapes. Never raises."""
    if not (isinstance(asked, dict) and set(asked) == _ASKED_KEYS and asked["controller"] == CONTROLLER
            and a_chat(asked["chat"]) and _a_command_path(asked["codex"]) and _a_path_kept(asked["path"])):
        return {"set_up": False, "why": "The launcher was not told a Codex chat and a `codex` command it could use."}
    found, why = _the_version_of(asked["codex"], asked["path"])
    if found is None:
        log(f"the wake of run {run_id} is not set up: {why}")
        return {"set_up": False, "why": why}
    record = {"controller": CONTROLLER, "chat": asked["chat"], "codex": asked["codex"], "path": asked["path"],
              "codex_version": found, "set_up": _now(), "launcher": {"pid": launcher.get("pid"), "since": launcher.get("since")},
              "events": []}
    if _shaped(record) is None:
        return {"set_up": False, "why": "The launcher could not make a wake record of its own shape."}
    held = _the_run_directory(run_id)
    if held is None:
        return {"set_up": False, "why": f"The launcher could not open run {run_id}'s own directory."}
    try:
        _write_in(held, record)
    except OSError as error:
        return {"set_up": False, "why": f"The launcher could not write the wake's record: {_the_systems_words(error)}"}
    finally:
        os.close(held)
    watch(run_id, log)
    return {"set_up": True, "codex_version": found}


_WATCHING: set[str] = set()
_WATCHING_LOCK = threading.Lock()


def watch(run_id: str, log) -> bool:
    """Watch the run for its Controller's chat, in a thread of its own; False when this process already does."""
    with _WATCHING_LOCK:
        if run_id in _WATCHING:
            return False
        _WATCHING.add(run_id)
    log(f"watching run {run_id} for its Controller's chat")
    threading.Thread(target=_watching, args=(run_id, log), daemon=True).start()
    return True


def _said_once(log):
    """`log`, for a state a watcher looks at every second: a line is said when it changes, not each look.
    None is the ordinary state, said by nothing, so the next time a look cannot read is said again."""
    last: list = [None]

    def said(line: str | None) -> None:
        if line is not None and line != last[0]:
            log(line)
        last[0] = line

    return said


def _watching(run_id: str, log) -> None:
    """The run's watcher (TRIAGE-BUILD row 3): it stops only when the run's own directory cannot be opened
    (the run is gone) or its ledger holds an end-kind event. A record that cannot be read just then, or a
    look an `OSError` cut short, is looked at again next second, said once in the log."""
    once = _said_once(log)
    try:
        while True:
            try:
                if not _one_look(run_id, log, once):
                    break
            except OSError as error:
                once(f"run {run_id} could not be looked at just now ({type(error).__name__}); it is looked at "
                     "again")
            time.sleep(LOOK_EVERY)
    except Exception as error:  # noqa: BLE001 -- the launcher outlives anything one watcher meets
        log(f"the watcher of run {run_id} ended with {type(error).__name__}")
    finally:
        with _WATCHING_LOCK:
            _WATCHING.discard(run_id)
        log(f"no longer watching run {run_id}")


def _already(events: list, event: str, question=None) -> bool:
    """Whether the ledger holds this event, with or without an outcome: then it is never sent again."""
    if event in ENDS:
        return any(one["event"] in ENDS for one in events)
    return any(one["event"] == event and one.get("question") == question for one in events)


def _what_is_due(run_id: str, held: int, record: dict, events: list) -> list[tuple[str, int | None]]:
    """The events the run's record shows that the ledger does not hold, in the order they are sent."""
    if record.get("ended"):
        return [] if _already(events, "ended") else [("ended", None)]
    if progress._is_alive(record.get("delegate_process")) is False:
        again = _the_run_record_in(held)  # an end written as the process went is still an end
        return [("ended", None)] if (again or {}).get("ended") else [("gone", None)]
    if record.get("harness_ended"):
        # His "A: one, the end's" (2026-10-16): nobody waits for an answer now, and the end's command
        # prints every question nobody answered.
        return []
    questions = progress._the_questions(run_id, record)["questions"] or []
    return [("question", one["number"]) for one in questions
            if isinstance(one, dict) and _a_count(one.get("number")) and "answered_at" not in one
            and not one.get("empty") and not _already(events, "question", one["number"])]


def _one_look(run_id: str, log, once=None) -> bool:
    """One look at the run: send what is due. False only once the run's own directory cannot be opened (the
    run is gone) or its ledger holds an end-kind event: there is then nothing more to watch for."""
    once = once or log
    held = _the_run_directory(run_id)
    if held is None:
        return False
    try:
        kept = _record_in(held)
        if kept is None:
            once(f"run {run_id} has no wake record this launcher can read just now, so nothing is sent on it; "
                 "it is looked at again")
            return True
        if _already(kept["events"], "ended"):
            return False
        record = _the_run_record_in(held)
        if record is None:
            once(f"run {run_id}'s own record cannot be read just now; it is looked at again")
            return True
        due = _what_is_due(run_id, held, record, kept["events"])
    finally:
        os.close(held)
    once(None)
    for event, question in due:
        _send(run_id, event, question, log, once)
    return True


def _the_lock(run_id: str) -> tuple[int, int] | None:
    """The working area, opened as the directory itself, and the run's send lock in it: (area, lock), or None."""
    from . import delegate, judge
    from .errors import Problem, Refusal

    try:
        home = state.existing_home()
        work = judge.not_a_link(home / delegate.WORK) if home is not None else None
        if work is None or not work.is_dir():
            return None
        area = os.open(work, _A_DIRECTORY_ITSELF)
    except (Problem, Refusal, OSError):
        return None
    try:
        return area, os.open(f"{run_id}{LOCK}", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=area)
    except OSError:
        os.close(area)
        return None


def _still_the_lock(area: int, run_id: str, lock: int) -> bool:
    """Whether the lock held is still the file at its name in the working area (TRIAGE-BUILD row 2): the
    reclaim unlinks it, and a lock whose file was unlinked or made again under its holder guards nothing."""
    try:
        named = os.stat(f"{run_id}{LOCK}", dir_fd=area, follow_symlinks=False)
    except OSError:
        return False
    mine = os.fstat(lock)
    return (named.st_dev, named.st_ino) == (mine.st_dev, mine.st_ino)


def _send(run_id: str, event: str, question, log, once=None) -> None:
    """One event's one message, under the run's own lock, around the read, the intent, the command and the outcome."""
    once = once or log
    found = _the_lock(run_id)
    if found is None:
        return
    area, lock = found
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return  # another launcher holds this run's send; it is in the ledger when it lets go
        if not _still_the_lock(area, run_id, lock):
            once(f"run {run_id}: its send lock was taken away while it was held, so nothing was sent; it is "
                 "looked at again")
            return
        held = _the_run_directory(run_id)
        if held is None:
            return
        try:
            _send_under_the_lock(run_id, held, event, question, log)
        finally:
            os.close(held)
    finally:
        os.close(lock)  # which lets it go
        os.close(area)


def _send_under_the_lock(run_id: str, held: int, event: str, question, log) -> None:
    kept = _record_in(held)
    if kept is None or _already(kept["events"], event, question) or _already(kept["events"], "ended"):
        return
    record = _the_run_record_in(held)
    # TRIAGE-BUILD row 1: decided again here, under the lock, on the run's record as it is NOW. A question the
    # look found due whose harness has since ended is no longer due (his "A: one, the end's"), and nothing is
    # sent or written for it.
    if record is None or (event, question) not in _what_is_due(run_id, held, record, kept["events"]):
        return
    entry = {"event": event, **({"question": question} if event == "question" else {})}
    try:
        text = message(run_id, event, question, record)
    except Exception as error:  # noqa: BLE001 -- a part that fails its check is not sent, and the record says so
        _not_sent(run_id, held, kept, entry, f"The message was not sent: "
                  f"{_the_systems_words(error) or type(error).__name__}", "as its words could not be made", log)
        return
    if credentials.redact(text) != text:  # OBS-9: the message goes through the remover before it is sent
        _not_sent(run_id, held, kept, entry, "The message was not sent: its words did not pass the remover",
                  "as its words did not pass the remover", log)
        return
    entry["sending"] = _now()
    kept["events"].append(entry)
    try:
        _write_in(held, kept)  # the intent, on disk BEFORE the command starts: a send is never made twice
    except OSError as error:
        log(f"run {run_id}: the intent to send the message about {_about(entry)} could not be written "
            f"({type(error).__name__}), so it was not sent; it is looked at again")
        return
    entry.update(_the_queue(kept["codex"], kept["chat"], text, kept["path"]))
    try:
        _write_in(held, kept)
    except OSError as error:
        log(f"run {run_id}: what came of the message about {_about(entry)} could not be written "
            f"({type(error).__name__}); the record keeps that it was started")
    log(f"run {run_id}: the message about {_about(entry)} was " + (
        "accepted by codex queue" if entry["accepted"]
        else "handed to codex queue, and the outcome is not known: " + entry["problem"] if _timed_out(entry)
        else "not accepted: " + str(entry.get("problem") or entry["exit_code"])))


def _not_sent(run_id: str, held: int, kept: dict, entry: dict, problem: str, because: str, log) -> None:
    """An event whose message was not sent, kept in the ledger as such so it is never tried again."""
    entry.update(sending=None, exit_code=None, accepted=None, problem=problem)
    kept["events"].append(entry)
    try:
        _write_in(held, kept)
    except OSError as error:
        log(f"run {run_id}: that no message about {_about(entry)} was sent could not be written "
            f"({type(error).__name__}); it is looked at again")
        return
    log(f"run {run_id}: no message about {_about(entry)} was sent, {because}")


_A_TIMEOUT = re.compile(r"codex did not exit within [0-9]+ seconds")


def _timed_out(event: dict) -> bool:
    """A `codex queue` cut at its bound (TRIAGE-BUILD row 7): it may have queued the message before it hung, so
    what came of it is not known, as for a send whose outcome was never written."""
    return event.get("exit_code") is None and isinstance(event.get("problem"), str) \
        and bool(_A_TIMEOUT.fullmatch(event["problem"])) and event.get("sending") is not None


def _the_queue(codex: str, chat: str, text: str, path: str) -> dict:
    """`codex queue`, once, with the asking command's PATH as the record keeps it: its exit code, when the queue
    took the message, and the system's words when it did not."""
    try:
        done = subprocess.run([codex, "queue", "--thread", chat, "--message", text], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=SEND_WITHIN, env=_with_the_asking_path(path))
    except subprocess.TimeoutExpired:
        return {"exit_code": None, "accepted": None, "problem": f"codex did not exit within {SEND_WITHIN} seconds"}
    except OSError as error:
        return {"exit_code": None, "accepted": None, "problem": f"codex could not be started: {_the_systems_words(error)}"}
    if done.returncode == 0:
        return {"exit_code": 0, "accepted": _now()}
    words = _the_systems_words(done.stderr or done.stdout)
    return {"exit_code": done.returncode, "accepted": None, **({"problem": words} if words else {})}


def sweep(log) -> None:
    """What a launcher does once it is listening: every run with a wake record and no end-kind event in its
    ledger gets a watcher, so a run that asked, ended or whose process went while no launcher looked gets
    its one message now. An event already in the ledger is never sent again. Never raises."""
    from . import judge

    looked = watching = 0
    try:
        home = state.existing_home()
        runs = judge.not_a_link(home / "runs") if home is not None else None
        names = sorted(entry.name for entry in runs.iterdir()) if runs is not None and runs.is_dir() else []
        for name in names:
            if not judge.RUN_ID.fullmatch(name):
                continue
            kept = read_record(name)
            if kept is None:
                continue
            looked += 1
            if not _already(kept["events"], "ended") and watch(name, log):
                watching += 1
    except Exception as error:  # noqa: BLE001 -- said in the log; the launcher serves on
        log(f"the wake sweep stopped part way: {type(error).__name__}")
    log(f"the wake sweep looked at {looked} run(s) with a wake and watches {watching}")


# --- the message ---------------------------------------------------------------------------------


def message(run_id: str, event: str, question=None, record: dict | None = None) -> str:
    """The one message for one event: Routemark's fixed words, the run id, the event, and the one command to
    run next, derived HERE from the event and the id (section 3 of the round's design). Nothing free-text
    enters: `record` is read only for which kind of end it was and whether the run did work."""
    from . import delegate, judge, waiting

    if not isinstance(run_id, str) or not judge.RUN_ID.fullmatch(run_id):
        raise ValueError("not a run id")
    if event not in EVENTS:
        raise ValueError("not an event")
    then = f"routemark wait --run {run_id}"
    if event == "question":
        if not (_a_count(question) and asks.A_NUMBER.fullmatch(str(question))):
            raise ValueError("not a question's number")
        what = f"asked question {question}"
    elif event == "ended":
        record = record if isinstance(record, dict) else {}
        what = ("was held at its budget" if isinstance(record.get("held"), dict)
                else "was stopped" if delegate._the_stop_by_hand(record) is not None
                else "has ended")
    else:
        what = "recorded no end and its process is gone"
        then = waiting._the_next_when_it_is_over(progress.read(run_id))
    return f"Routemark: run {run_id} {what}. Run: {then}"


# --- what `runs`, `progress` and the console say -----------------------------------------------


def told(run_id) -> dict | None:
    """`progress.read`'s `controller_told`: the chat and the ledger as kept, or None with no wake record."""
    kept = read_record(run_id)
    if kept is None:
        return None
    return {"controller": kept["controller"], "chat": kept["chat"], "events": kept["events"]}


def woken(run_id) -> bool:
    """Whether the run's wake is set up and its end has not been sent: a wait on it then ends on `WOKEN_SAID`."""
    kept = read_record(run_id)
    return kept is not None and not _already(kept["events"], "ended")


def _clock(at) -> str:
    try:
        return datetime.fromisoformat(at).astimezone(timezone.utc).strftime("%H:%M:%S UTC")
    except (TypeError, ValueError):
        return progress._as_data(str(at), 40)


def _that(event: dict) -> str:
    if event["event"] == "question":
        return f"it asked question {event['question']}"
    return "it ended" if event["event"] == "ended" else "its process was gone with no end recorded"


def _about(event: dict) -> str:
    if event["event"] == "question":
        return f"question {event['question']}"
    return "its end" if event["event"] == "ended" else "its process being gone"


def told_said(fact) -> list[str]:
    """What the run's Controller was told, from `controller_told`, each sentence on its own. Facts, never a
    cause: why Codex did not take a message is said only in the system's own words, as data."""
    if not isinstance(fact, dict) or not isinstance(fact.get("events"), list):
        return []
    events = [event for event in fact["events"] if _an_event(event)]
    lines = []
    taken = [event for event in events if event.get("accepted")]
    if taken:
        each = [f"at {_clock(event['accepted'])} that {_that(event)}" for event in taken]
        joined = each[0] if len(each) == 1 else ", ".join(each[:-1]) + ", and " + each[-1]
        lines.append(f"Its Controller (Codex chat {progress._as_data(str(fact.get('chat')), 8)}…) was told "
                     f"{joined}.")
    for event in events:
        if "exit_code" not in event or _timed_out(event):
            lines.append(f"A message about {_about(event)} was started at {_clock(event['sending'])} and whether "
                         "Codex took it is not known. It was not sent again. Ask the Controller to look at this run.")
        elif not event.get("accepted"):
            words = progress._as_data(event.get("problem") or "", _WORDS_AT_MOST)
            if event["exit_code"] is not None:
                why = f"`codex queue` exited {event['exit_code']}" + (f" ({words})" if words else "")
            else:
                why = words or "nothing was sent"
            lines.append(f"Its Controller was not told that {_that(event)}: {why}. Ask the Controller to look at "
                         "this run.")
    return lines
