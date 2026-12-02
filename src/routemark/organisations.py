"""TEAM-1/2/4: optional local connections, confirmed receipts and short-lived sending.

Only a completed console connection enables sending. A key check keeps its answer
in the console's memory. The two files per organisation contain connection facts
and fingerprints, never queued copies of task rows. Every file operation is
relative to held, no-follow directory descriptors; malformed team state is absent
for local work. Nothing in this module introduces a local stop.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import http.client
import json
import math
import os
import re
import secrets
import stat
import subprocess
import sys
import threading
import time
import tomllib
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from uuid import UUID

from . import credentials, state

SERVICE = "https://team.routemark.ai"
CREATE_ORGANISATION = SERVICE + "/organisations/new"
RETRY_SECONDS = 30
CAP = 5_000_000
KEY = re.compile(r"rm_[A-Za-z0-9_-]{43}")
DIGEST = re.compile(r"[a-f0-9]{64}")
CONNECTION = "connection.json"
RECEIPTS = "receipts.json"
# The organisation's briefing (the intelligence round, 2026-10-17): the team service's one read-only
# document of the lines its admins set and its own record, kept beside the connection and the receipts in
# the organisation's folder (the record kind "organisations"; no new kind). It states; it never permits or
# refuses. Read live and kept under a cap of 1 MiB; `delegate` waits on the live read for BRIEFING_BOUND
# seconds (the founder's 1c, the figure on the words sheet) and reads the kept copy when the service has
# not answered by then. `discover --project` and `skills install`, which only plan, wait PLANNING_BOUND
# seconds, the send's own bound on each step (his yes of 2026-10-19 to "`discover` and `skills install`
# waiting up to 15 seconds for the live briefing (`delegate` stays at 3)").
BRIEFING = "briefing.json"
BRIEFING_CAP = 1 << 20
BRIEFING_BOUND = 3
PLANNING_BOUND = 15
_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _plain(value):
    return (isinstance(value, str) and bool(value) and "\n" not in value and "\r" not in value
            and credentials.redact(value) == value)


def _uuid(value):
    try:
        return isinstance(value, str) and str(UUID(value)) == value
    except (ValueError, AttributeError):
        return False


def _person(value):
    return (isinstance(value, dict) and set(value) == {"id", "name", "claimed"}
            and _uuid(value["id"]) and _plain(value["name"]) and type(value["claimed"]) is bool)


def recorded_person(account):
    person = account.get("person")
    return dict(person) if _person(person) else None


def _connection(value):
    return (isinstance(value, dict)
            and set(value) == {"key", "organisation", "person", "key_id", "machine_label", "claim_answered", "generation"}
            and isinstance(value["key"], str) and KEY.fullmatch(value["key"]) is not None
            and _plain(value["organisation"]) and _person(value["person"])
            and not value["person"]["claimed"] and _uuid(value["key_id"])
            and (value["machine_label"] is None or isinstance(value["machine_label"], str)
                 and credentials.redact(value["machine_label"]) == value["machine_label"])
            and type(value["claim_answered"]) is bool
            and isinstance(value["generation"], str) and re.fullmatch(r"[a-f0-9]{32}", value["generation"]) is not None)


def _time(value):
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


# What a receipts file holds. `attempts` came with format 3 (M4b): a file written before it has the
# other four alone, and is read as having confirmed no attempt. `waiting` came with format 4 (M6): the
# fingerprint of the `waiting` section the service last acknowledged, with when; a file written
# before it has none, and is read as having confirmed no waiting section.
_RECEIPT_KEYS = frozenset({"tasks", "document", "acknowledged", "failure"})
_RECEIPT_KEYS_SINCE = frozenset({"attempts", "waiting"})


def _a_receipt(value):
    return (isinstance(value, dict) and set(value) == {"fingerprint", "at"}
            and isinstance(value["fingerprint"], str) and DIGEST.fullmatch(value["fingerprint"]) is not None
            and _time(value["at"]))


def _receipts(value):
    if not isinstance(value, dict) or not _RECEIPT_KEYS <= set(value) <= _RECEIPT_KEYS | _RECEIPT_KEYS_SINCE:
        return False
    if value.get("waiting") is not None and not _a_receipt(value["waiting"]):
        return False
    from . import judge
    for rows in (value["tasks"], value.get("attempts", {})):
        if not isinstance(rows, dict):
            return False
        for identity, receipt in rows.items():
            if (not isinstance(identity, str) or judge.RUN_ID.fullmatch(identity) is None
                    or not isinstance(receipt, dict) or set(receipt) != {"fingerprint", "at"}
                    or not isinstance(receipt["fingerprint"], str)
                    or DIGEST.fullmatch(receipt["fingerprint"]) is None
                    or not _time(receipt["at"])):
                return False
    failed = value["failure"]
    return ((value["document"] is None or isinstance(value["document"], str) and DIGEST.fullmatch(value["document"]))
            and (value["acknowledged"] is None or _time(value["acknowledged"]))
            and (failed is None or isinstance(failed, dict) and set(failed) in ({"at", "reason"}, {"at", "reason", "said"})
                 and _time(failed["at"]) and _plain(failed["reason"])
                 and ("said" not in failed or _a_line_said(failed["said"]))))


def _empty_receipts():
    return {"tasks": {}, "attempts": {}, "waiting": None, "document": None, "acknowledged": None, "failure": None}


def _receipts_in(held):
    """The receipts kept for an organisation, or none yet; a file from before format 3 confirmed no
    attempt, and one from before format 4 no waiting section."""
    receipts = _read(held, RECEIPTS, _receipts) or _empty_receipts()
    receipts.setdefault("attempts", {})
    receipts.setdefault("waiting", None)
    return receipts


def _read(held, name, valid, cap=CAP):
    try:
        fd = os.open(name, _FILE, dir_fd=held)
    except FileNotFoundError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_size > cap:
            raise ValueError("not an owned regular file")
        raw = bytearray()
        while len(raw) <= cap:
            part = os.read(fd, min(65536, cap + 1 - len(raw)))
            if not part:
                break
            raw.extend(part)
        if len(raw) > cap:
            raise ValueError("too large")
    finally:
        os.close(fd)
    value = json.loads(raw)
    if not valid(value):
        raise ValueError("unexpected record shape")
    return value


def _write(held, name, value, valid, cap=CAP):
    # Inspect an existing destination before replacing it; a hostile entry is left alone.
    _read(held, name, valid, cap)
    if not valid(value):
        raise ValueError("unexpected record shape")
    data = json.dumps(value, ensure_ascii=True).encode()
    if len(data) > cap:
        raise ValueError("too large")
    temporary = ".writing-" + secrets.token_hex(16)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=held)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, name, src_dir_fd=held, dst_dir_fd=held)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary, dir_fd=held)


def _mkdir(parent, name):
    with contextlib.suppress(FileExistsError):
        os.mkdir(name, 0o700, dir_fd=parent)


@contextlib.contextmanager
def _root(make=False):
    # Hold the home itself before reading or creating its marker. Calling the
    # path-based writer first could mark the target of a substituted home link.
    home = state.home()
    if make:
        home.mkdir(parents=True, exist_ok=True)
    held = os.open(home, _DIR)
    try:
        try:
            marker = os.open(state.MARKER, _FILE, dir_fd=held)
        except FileNotFoundError:
            if not make:
                raise
            if not os.listdir(held):
                try:
                    marker = os.open(state.MARKER, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                     0o600, dir_fd=held)
                except FileExistsError:
                    pass
                else:
                    try:
                        os.write(marker, b"# Routemark keeps its state in this directory.\nlayout = 1\n")
                    finally:
                        os.close(marker)
            marker = os.open(state.MARKER, _FILE, dir_fd=held)
        try:
            info = os.fstat(marker)
            if (not stat.S_ISREG(info.st_mode) or info.st_size > 4096
                    or info.st_uid != os.getuid() or info.st_nlink != 1):
                raise ValueError("not a home marker")
            raw_marker = os.read(marker, 4097)
            if len(raw_marker) > 4096:
                raise ValueError("not a home marker")
            marked = tomllib.loads(raw_marker.decode())
            if set(marked) != {"layout"} or type(marked["layout"]) is not int or marked["layout"] != 1:
                raise ValueError("not a home marker")
        finally:
            os.close(marker)
        if make:
            _mkdir(held, "organisations")
        root = os.open("organisations", _DIR, dir_fd=held)
        try:
            yield root
        finally:
            os.close(root)
    finally:
        os.close(held)


@contextlib.contextmanager
def _held(org, make=False):
    if not _plain(org):
        raise ValueError("not an organisation")
    with _root(make) as root:
        name = hashlib.sha256(org.encode()).hexdigest()
        if make:
            _mkdir(root, name)
        held = os.open(name, _DIR, dir_fd=root)
        try:
            yield root, held
        finally:
            os.close(held)


@contextlib.contextmanager
def _changing(root):
    # Short local critical section only. No DNS, TLS handshake, response or blocking
    # socket write may happen under this lock: removal cannot wait for the network.
    fcntl.flock(root, fcntl.LOCK_EX)
    try:
        yield
    finally:
        fcntl.flock(root, fcntl.LOCK_UN)


def connection(org):
    try:
        with _held(org) as (_, held):
            found = _read(held, CONNECTION, _connection)
            return found if found and found["organisation"] == org else None
    except Exception:
        return None  # optional team facts never stop local work


def connected():
    found = []
    try:
        with _root() as root:
            for name in os.listdir(root):
                if not DIGEST.fullmatch(name):
                    continue
                try:
                    fd = os.open(name, _DIR, dir_fd=root)
                    try:
                        value = _read(fd, CONNECTION, _connection)
                        if value and hashlib.sha256(value["organisation"].encode()).hexdigest() == name:
                            found.append(value["organisation"])
                    finally:
                        os.close(fd)
                except (OSError, ValueError, TypeError):
                    continue
    except Exception:
        pass
    return sorted(found)


def machine_label(org):
    found = connection(org) if org else None
    return found["machine_label"] if found else None


def record_at_start(account):
    from . import project
    try:
        org = project.org_and_name(account).org
        found = connection(org) if org else None
        if found:
            account["person"] = dict(found["person"])
            account["person_org"] = org
    except Exception:
        pass


def _checked(value):
    return (isinstance(value, dict) and set(value) == {"organisation", "person", "key_id", "person_id"}
            and _plain(value["organisation"]) and _plain(value["person"])
            and _uuid(value["person_id"]) and _uuid(value["key_id"]))


# The service's one fixed answer for an organisation that is not subscribed (TEAM-4, M7): HTTP 403 with a
# small JSON object whose `refused` is exactly these two words. Only that key is read; nothing else of the
# body is kept, and every other answer that is not 200 is what it always was.
NOT_SUBSCRIBED = "not subscribed"
_REFUSAL_CAP = 4096


class NotSubscribed(Exception):
    """The service refused a send because the organisation is not subscribed. It carries nothing."""


def _not_subscribed(status, body):
    if status != 403 or len(body) > _REFUSAL_CAP:
        return False
    try:
        value = json.loads(body)
    except (ValueError, RecursionError):
        return False
    return isinstance(value, dict) and value.get("refused") == NOT_SUBSCRIBED


# The service's refusal of a document says why in one line (the founder's 5.8 of 2026-10-18: "A, a later
# round"): HTTP 403 with a JSON object that is exactly `{"error": <string>}`, read under the same small cap.
# The sender keeps that string as the failure's `said`, through the remover and cut to one line of 200
# characters by the reading printed lines use, and nothing else of the body. Any other answer is what it
# always was: the type alone.
SAID_CAP = 200


class ServiceSaid(ValueError):
    """The service refused a send and said why in its one line. It carries that line, already made fit to
    keep, and nothing else; the failure's reason stays the ValueError it always was."""

    def __init__(self, said):
        super().__init__("receipt not confirmed")
        self.said = said


def _a_line_said(value):
    """One line the remover leaves unchanged, of at most what `progress._as_data` makes of 200 characters."""
    import unicodedata
    if not isinstance(value, str) or not value or len(value) > SAID_CAP * 6:
        return False
    if any(unicodedata.category(char) in ("Cc", "Zl", "Zp") for char in value):
        return False
    return credentials.redact(value) == value


def _service_said(status, body):
    if status != 403 or len(body) > _REFUSAL_CAP:
        return None
    try:
        value = json.loads(body)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or set(value) != {"error"} or not isinstance(value["error"], str):
        return None
    from . import progress
    said = progress._as_data(value["error"], SAID_CAP)
    return said if _a_line_said(said) else None


def _response(response):
    body = response.read(CAP + 1)
    if _not_subscribed(response.status, body):
        raise NotSubscribed()
    said = _service_said(response.status, body)
    if said is not None:
        raise ServiceSaid(said)
    if response.status != 200 or len(body) > CAP:
        raise ValueError("receipt not confirmed")
    return json.loads(body)


def check_key(key):
    if not isinstance(key, str) or KEY.fullmatch(key) is None:
        raise ValueError("invalid member key")
    address = urlsplit(SERVICE)
    conn = http.client.HTTPSConnection(address.hostname, address.port, timeout=15)
    try:
        conn.request("GET", "/api/v1/key", headers={"Authorization": "Bearer " + key})
        value = _response(conn.getresponse())
        if not _checked(value):
            raise ValueError("invalid key-check response")
        return value
    finally:
        conn.close()


def claim_offer(org, document):
    existing = connection(org)
    if existing and existing["claim_answered"]:
        return []
    return [task for task in document["tasks"] if task["person"] is None]


def earlier_tasks(org):
    from . import summary
    return [task for task in summary.document(org)["tasks"] if task["person"] is None]


def _claim(org, person, tasks):
    from . import judge
    for task in tasks:
        first_id = task["runs"][0]["run"]
        try:
            with judge._locked(first_id, lambda _: None):
                home_fd = os.open(state.home(), _DIR)
                try:
                    runs_fd = os.open("runs", _DIR, dir_fd=home_fd)
                finally:
                    os.close(home_fd)
                try:
                    run_fd = os.open(first_id, _DIR, dir_fd=runs_fd)
                finally:
                    os.close(runs_fd)
                with contextlib.ExitStack() as stack:
                    stack.callback(os.close, run_fd)
                    valid = lambda row: (isinstance(row, dict) and row.get("run") == first_id
                                         and isinstance(row.get("project"), str))
                    account = _read(run_fd, "run.json", valid)
                    if account is None:
                        continue
                    _claim_one(org, person, first_id, run_fd, account, valid)
        except Exception:
            continue


def _claim_one(org, person, first_id, run_fd, account, valid):
    from . import closed, project, report
    # Fresh records inside the existing run lock: never overwrite an identity,
    # never claim an active task or one moved to another organisation meanwhile.
    # Read through the index of closed tasks (`closed.records`): a claim is on a closed task, and
    # the record it writes is read again from disk by the fresh line appended below.
    all_records, _ = closed.records()
    chain = next((c for c in report._chains(all_records) if c["chain"][0] == first_id), None)
    if (chain is not None and chain["status"] in ("merged", "abandoned")
            and project.org_and_name(account).org == org and account.get("person") is None):
        account["person"] = {**person, "claimed": True}
        account["person_org"] = org
        _write(run_fd, "run.json", account, valid)
        closed.note(chain["tip"])  # the task's line again, with `person` on its first record

def connect(key, checked, label, claim, offered=None):
    if not isinstance(key, str) or KEY.fullmatch(key) is None or not _checked(checked):
        raise ValueError("unchecked connection")
    if not isinstance(label, str) or type(claim) is not bool:
        raise ValueError("invalid connection")
    org = checked["organisation"]
    value = {"key": key, "organisation": org,
             "person": {"id": checked["person_id"], "name": checked["person"], "claimed": False},
             "key_id": checked["key_id"], "machine_label": credentials.redact(label.strip()) or None,
             "claim_answered": True, "generation": secrets.token_hex(16)}
    existing = connection(org)
    tasks = ([] if existing and existing["claim_answered"] else
             earlier_tasks(org) if offered is None else offered)
    with _held(org, make=True) as (root, held):
        with _changing(root):
            _write(held, CONNECTION, value, _connection)
    if claim:
        _claim(org, value["person"], tasks)
    trigger()


def remove(org):
    with _held(org) as (root, held):
        with _changing(root):
            found = _read(held, CONNECTION, _connection)
            if found is not None and found["organisation"] == org:
                os.unlink(CONNECTION, dir_fd=held)


def _fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fingerprints(document):
    # Include all shared facts (label, direct comparison, totals, project names, etc.)
    # in each task's receipt; regenerated `made` is deliberately excluded. An ended
    # attempt (format 3) has a fingerprint of its own row alone, so a new or changed
    # attempt makes the document pending without making every finished task wait. The
    # `waiting` section (format 4) is no part of what the tasks share either, and has
    # one fingerprint of its own for the whole section: a judgement ending, or a
    # question asked or answered, makes the document pending and no finished task.
    shared = {k: v for k, v in document.items() if k not in ("made", "tasks", "attempts", "waiting")}
    tasks = {task["runs"][0]["run"]: _fingerprint({"task": task, "summary": shared})
             for task in document["tasks"]}
    attempts = {row["run"]: _fingerprint({"attempt": row}) for row in document.get("attempts", [])}
    waiting = _of_a_waiting_section(document.get("waiting", []))
    return tasks, attempts, waiting, _fingerprint({k: v for k, v in document.items() if k != "made"})


def _of_a_waiting_section(lines):
    """The fingerprint of a `waiting` section: the ONE way it is worked out, for what the receipts keep
    of the section the service acknowledged and for what `waiting_confirmed` compares with it."""
    return _fingerprint({"waiting": lines})


def waiting_confirmed(org, lines):
    """When the service acknowledged exactly these lines as this organisation's `waiting` section, or None.

    For the member's own console (TEAM-15), which may say an organisation's queue shows a run only
    where this machine knows the service has that run's line. What it knows is in the receipts: the
    fingerprint of the section the service last acknowledged, and when. Where the section as it
    stands is that one, the time; where it is not (nothing sent yet, a send that failed, a line new or
    changed since), None. Receipts that are not there, are from before the section was kept, or
    cannot be read confirm nothing. Nothing is asked of the service, and nothing is written.
    """
    try:
        with _held(org) as (_, held):
            receipt = _receipts_in(held)["waiting"]
    except Exception:
        return None  # optional team facts never stop local work
    if receipt is None or receipt["fingerprint"] != _of_a_waiting_section(lines):
        return None
    return receipt["at"]


def _pending(document, receipts):
    tasks, attempts, waiting, fingerprint = fingerprints(document)
    unconfirmed = [identity for identity, value in tasks.items()
                   if receipts["tasks"].get(identity, {}).get("fingerprint") != value]
    return unconfirmed, tasks, attempts, waiting, fingerprint


def _nothing_to_send(document, receipts, waiting):
    """A document that holds no task, no attempt and no waiting line is not sent, as before, unless the
    service last acknowledged a `waiting` section that is not this one: its last line has gone, and
    the document goes once more so that the service's queue loses it (TEAM-1, reworded for M6)."""
    if document["tasks"] or document["attempts"] or document.get("waiting"):
        return False
    return receipts["waiting"] is None or receipts["waiting"]["fingerprint"] == waiting


def delivery(org):
    from . import summary
    document = summary.document(org)
    try:
        with _held(org) as (_, held):
            receipts = _receipts_in(held)
    except Exception:
        receipts = _empty_receipts()
    # `pending` counts finished tasks waiting for a confirmed receipt, as the console says it: an
    # attempt's numbers are sent with the document and are not tasks.
    unconfirmed, _, _, _, _ = _pending(document, receipts)
    return {"organisation": org, "machine_label": machine_label(org), "eligible": len(document["tasks"]),
            "pending": len(unconfirmed), "waiting_since": None,
            "acknowledged": receipts["acknowledged"], "failure": receipts["failure"]}


# How much of the request the first send carries, in bytes. A TLS socket writes a record whole or not at
# all, so a non-blocking send of the WHOLE request raised SSLWantWriteError, and sent nothing, as soon as
# the document outgrew the socket's send buffer: the MacBook's 157,925-byte organisation document against
# a 131,072-byte buffer failed every attempt from 2026-10-27 for three days, and no fact reached the
# service. A record of this size fits a fresh socket's send buffer as macOS and Linux set it; where it
# does not, `issue` raises as before and nothing was sent. `finish` sends the rest with the timeout.
FIRST_SEND = 4096


class _Upload:
    """Connect first without credentials. Issue under the short removal lock.

    The first nonblocking send is the point the request leaves the machine: the
    request's first bytes, one small TLS record (`FIRST_SEND`), which carry the
    key. If the socket cannot accept them immediately there is no request, and
    the next trigger retries. The remaining network work, the rest of the
    request included, holds no removal lock.
    """
    def __init__(self, key, document):
        address = urlsplit(SERVICE)
        self.conn = http.client.HTTPSConnection(address.hostname, address.port, timeout=15)
        try:
            self.conn.connect()
        except Exception:
            self.conn.close()
            raise
        body = json.dumps(document).encode()
        header = ("POST /api/v1/summaries HTTP/1.1\r\nHost: " + address.netloc +
                  "\r\nAuthorization: Bearer " + key + "\r\nContent-Type: application/json\r\n" +
                  "Content-Length: " + str(len(body)) + "\r\nConnection: close\r\n\r\n")
        self.data = header.encode("ascii") + body
        self.sent = 0

    def issue(self):
        self.conn.sock.setblocking(False)
        self.sent = self.conn.sock.send(self.data[:FIRST_SEND])
        if self.sent == 0:
            raise OSError("request not issued")

    def finish(self):
        self.conn.sock.settimeout(15)
        self.conn.sock.sendall(self.data[self.sent:])
        response = http.client.HTTPResponse(self.conn.sock)
        response.begin()
        return _response(response)

    def close(self):
        self.conn.close()


def _ack(value, count):
    return (isinstance(value, dict) and set(value) == {"received", "created", "changed", "unchanged"}
            and value["received"] is True
            and all(type(value[k]) is int and value[k] >= 0 for k in ("created", "changed", "unchanged"))
            and sum(value[k] for k in ("created", "changed", "unchanged")) == count)


# How long a sender that finds another send under way for the same organisation waits for it, in
# seconds, before it gives up as it always did (TEAM-2: "Sends for the same organisation do not
# overlap"). About a minute: one send at the sender's own limits is its document, then 15 seconds to
# connect, 15 to send and 15 for the reply, so a minute outlasts the send it waits for and nothing
# waits for longer than that. It is the DETACHED child that waits (`trigger`), never a command.
WAITS_ITS_TURN = 60
_LOOKS_AGAIN_AFTER = 0.2


def _its_turn(held) -> bool:
    """Take the organisation's lock for this send, waiting for a send that is under way to finish.

    A send that starts while another is under way used to give up at once, and the other's document
    was built before whatever started this one: `delegate` and `wait` judge a run straight after its
    attempt ends, so the judgement's send found the attempt's own still going, and the run that is
    judged and unreviewed never reached the service (the fix pass of M6, 2026-10-13). So it waits its
    turn, and `send` builds its document only once it has the lock: fresh, with every fact that was on
    the machine when this sender started. A file lock has no timed wait, so the wait is a look at the
    lock every fifth of a second until `WAITS_ITS_TURN` has passed; False then, and the sender gives up
    as before. Nothing is sent twice for it and no send is tried again: this waits for a lock.
    """
    gives_up = time.monotonic() + WAITS_ITS_TURN
    while True:
        try:
            # The directory inode is stable across connection/receipt replacements.
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if time.monotonic() >= gives_up:
                return False
            time.sleep(_LOOKS_AGAIN_AFTER)


# --- the briefing (the intelligence round, 2026-10-17; BRIEFING.md is the contract) -----------------------
#
# Read as narrowly as it can be: format 1, this organisation's, every field the package says checked for its
# shape, and every string one plain line the remover leaves as it is. Anything else is absent, and absent is
# said, never a stop. The policy counter is read and kept as the service gave it, and compared with nothing
# (DISC-4's tripwire): which copy is newer is never asked.


class _Outcome:
    """What the live read hands back when it has no briefing to give, by what it measured: the caller words
    its line by it (Codex's package review, row 3), and nothing is kept or said of the answer itself."""

    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return self.name


# The service answered in a briefing format this package does not read.
NEWER_FORMAT = _Outcome("NEWER_FORMAT")
# The read ran out of time: the service did not answer within the bound.
TIMED_OUT = _Outcome("TIMED_OUT")
# Anything else: a refused connection, an answer that is not a 200, or not a briefing this package reads.
NO_ANSWER = _Outcome("NO_ANSWER")
# Never asked: a connection, and no machine id yet (none made, none looked for), so no request was made.
NOT_ASKED = _Outcome("NOT_ASKED")


def _a_word(value):
    """A string the package may say off the briefing: one plain line, which the remover leaves as it is."""
    return _plain(value)


def _a_count(value):
    return type(value) is int and value >= 0


def _a_figure(value):
    """A count, or None: a figure no machine measured is absent, never 0."""
    return value is None or _a_count(value)


def _a_ratio(value):
    return value is None or (type(value) in (int, float) and math.isfinite(value) and value >= 0)


def _a_day(value):
    if not _a_word(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _a_scope(value):
    """The organisation, or one project by name."""
    if not isinstance(value, dict) or len(value) != 1:
        return False
    if "organisation" in value:
        return value["organisation"] is True
    return "project" in value and _a_word(value["project"])


def _a_preference(value):
    return (isinstance(value, dict) and value.get("kind") in ("prefer", "avoid")
            and _a_word(value.get("provider")) and (value.get("model") is None or _a_word(value.get("model")))
            and _a_word(value.get("reason")) and _a_word(value.get("set_at")) and _time(value.get("set_at"))
            and _a_word(value.get("set_by")) and _a_scope(value.get("scope")))


def _a_skill(value):
    # The text is Markdown, many lines: it is the skill's to lay out (`skills install`), and is checked there.
    return (isinstance(value, dict) and _a_scope(value.get("scope")) and _a_count(value.get("version"))
            and _a_word(value.get("approved_at")) and _time(value.get("approved_at"))
            and _a_word(value.get("approved_by")) and isinstance(value.get("text"), str))


def _a_kind(value):
    return (value is None or isinstance(value, dict) and len(value) == 1
            and any(name in value and _a_word(value[name]) for name in ("word", "hash")))


def _a_record_line(value):
    most = value.get("check_not_passed_most") if isinstance(value, dict) else None
    return (isinstance(value, dict) and _a_kind(value.get("kind"))
            and all(_a_word(value.get(name)) for name in ("harness", "provider", "model"))
            and all(_a_figure(value.get(name)) for name in ("tasks", "merged", "attempts", "merged_first_time"))
            and _a_ratio(value.get("attempts_per_merged"))
            and (most is None or isinstance(most, dict) and _a_count(most.get("number"))
                 and _a_count(most.get("count")))
            and _a_day(value.get("first")) and _a_day(value.get("last")))


def _a_check(value):
    return (isinstance(value, dict) and _a_count(value.get("number")) and type(value.get("hidden")) is bool
            and all(_a_figure(value.get(name))
                    for name in ("merges", "did_not_pass", "could_not_run", "accepted_at_merge")))


def _a_projects_checks(value):
    return (isinstance(value, dict) and _a_word(value.get("project")) and _a_day(value.get("first"))
            and _a_day(value.get("last")) and _a_figure(value.get("merges"))
            and isinstance(value.get("checks"), list) and all(_a_check(check) for check in value["checks"]))


_NAMES_ON_A_FLOOR, _A_NAMES_LENGTH = 20, 80


# An image a lead pins (ROU-200; 1 A of 2026-10-29: "pinned by a lead by name and digest"): a registry name, `@`,
# and a sha256 digest, on one line; nothing else of a floor's text is ever run or pulled.
_AN_IMAGE_BY_ITS_DIGEST = re.compile(r"[a-z0-9][a-z0-9._/:-]{0,199}@sha256:[0-9a-f]{64}")


def _an_image_by_its_digest(value) -> bool:
    return isinstance(value, str) and bool(_AN_IMAGE_BY_ITS_DIGEST.fullmatch(value)) and _a_word(value)


def _a_floor(value):
    """A floor the organisation pinned (TEAM-5; the night round's join 1): a waiver floor that allows nobody,
    or only the people it names; a sandboxed floor; or an image floor, its `image` the lead's by name and digest or
    absent (ROU-200). `names` is empty unless the floor allows the named."""
    if not isinstance(value, dict) or not _a_word(value.get("floor")):
        return False
    allow, names = value.get("allow"), value.get("names")
    shaped = (value["floor"] == "waiver" and _a_word(allow) and allow in ("nobody", "named")
              or value["floor"] == "sandboxed" and allow is None
              # ROU-200 (the founder's 0 A of 2026-10-29): the image floor, with the lead's image by name and
              # digest, or none for the recipe path.
              or value["floor"] == "image" and allow is None
              and (value.get("image") is None or _an_image_by_its_digest(value.get("image"))))
    return (shaped and isinstance(names, list) and len(names) <= _NAMES_ON_A_FLOOR
            and all(_a_word(name) and len(name) <= _A_NAMES_LENGTH for name in names)
            and (allow == "named" or not names)
            and _a_word(value.get("set_at")) and _time(value.get("set_at"))
            and _a_word(value.get("set_by")) and _a_scope(value.get("scope")))


_SECTIONS = (("preferences", _a_preference), ("skill", _a_skill), ("record", _a_record_line),
             ("checks", _a_projects_checks))
# Sections a briefing may leave out: a service from before them sends none (format 1 throughout).
_SECTIONS_SINCE = (("floors", _a_floor),)


def _briefing(value, org):
    """Whether `value` is a briefing of `org` this package reads (format 1), every part it uses in shape."""
    return (isinstance(value, dict) and type(value.get("briefing")) is int and value.get("briefing") == 1
            and _plain(org) and value.get("org") == org
            and _a_word(value.get("as_of")) and _time(value.get("as_of"))
            and all(isinstance(value.get(name), list) and all(valid(entry) for entry in value[name])
                    for name, valid in _SECTIONS)
            and all(name not in value or isinstance(value[name], list) and all(valid(entry) for entry in value[name])
                    for name, valid in _SECTIONS_SINCE))


def floors_in(document) -> list:
    """The floors a briefing read to its shape carries, in the order set; [] for one from before them."""
    return list(document.get("floors") or []) if isinstance(document, dict) else []


def _of_a_newer_format(value):
    return isinstance(value, dict) and type(value.get("briefing")) is int and value.get("briefing") != 1


def briefing(org):
    """The briefing kept for `org` on this machine, or None: none kept, no connection, or not one this package
    reads. Never raises: the team's lines never stop local work."""
    try:
        with _held(org) as (_, held):
            if _read(held, CONNECTION, _connection) is None:
                return None
            return _read(held, BRIEFING, lambda value: _briefing(value, org), BRIEFING_CAP)
    except Exception:
        return None


def keep_briefing(org, document) -> bool:
    """Keep `document` as `org`'s briefing, through the safe write the receipts use, while the connection is
    there. Whether it was kept; never raises."""
    try:
        with _held(org) as (root, held):
            with _changing(root):
                found = _read(held, CONNECTION, _connection)
                if found is None or found["organisation"] != org:
                    return False
                _write(held, BRIEFING, document, lambda value: _briefing(value, org), BRIEFING_CAP)
                return True
    except Exception:
        return False


def _briefing_answer(response, org):
    body = response.read(BRIEFING_CAP + 1)
    if response.status != 200 or len(body) > BRIEFING_CAP:
        return NO_ANSWER
    value = json.loads(body)
    if _briefing(value, org):
        return value
    return NEWER_FORMAT if _of_a_newer_format(value) else NO_ANSWER


def fetch_briefing(org, *, timeout):
    """`org`'s briefing as the team service answers it now; else NEWER_FORMAT, TIMED_OUT, NO_ANSWER or
    NOT_ASKED.

    `GET /api/v1/briefing?machine=<this machine's id>` with the connection's key as the bearer, exactly as
    the summary is sent: the key and the machine's id both leave today, and nothing else does (TEAM-1). A
    format this package does not read: NEWER_FORMAT. No answer within `timeout` on a step of the read:
    TIMED_OUT. A connection and no machine id yet (none made, none looked for), so no request is made:
    NOT_ASKED. No connection, an id that could not be read, a refused connection, an answer that is not a 200
    or not a briefing this package reads: NO_ANSWER. Never None, never raises, and records nothing about a
    fetch that failed.
    """
    try:
        found = connection(org)
        machine, why = state.machine_id()
        if found is not None and machine is None and why is None:
            return NOT_ASKED  # no id made yet: the request carries one, so none is made
        if found is None or not _plain(machine):
            return NO_ANSWER
        address = urlsplit(SERVICE)
        conn = http.client.HTTPSConnection(address.hostname, address.port, timeout=timeout)
        try:
            conn.request("GET", "/api/v1/briefing?" + urlencode({"machine": machine}),
                         headers={"Authorization": "Bearer " + found["key"]})
            return _briefing_answer(conn.getresponse(), org)
        finally:
            conn.close()
    except TimeoutError:
        return TIMED_OUT
    except Exception:
        return NO_ANSWER


# The thread the live read of the briefing runs in, named so a test can wait for one left going.
_A_LIVE_READ = "routemark-briefing"


def within_the_bound(org: str, bound: float = BRIEFING_BOUND):
    """`org`'s briefing read live, waited for `bound` seconds and not a moment more: what the read answered,
    or `TIMED_OUT` when it has not finished by then. `delegate`, `discover --project` and `skills install`
    each read the briefing through this one function (the follow-up round, 2026-10-18): `delegate` (and the
    merge's floors, through it) for `BRIEFING_BOUND`, the two that only plan for `PLANNING_BOUND` (the
    founder's yes of 2026-10-19). The line a command says of it names the bound that command gave here.

    The bound is a deadline on the whole read, held by the join (Codex's package review, row 1): a socket
    timeout holds each step of a read and nothing else, so a name lookup that stalls, or a service that
    trickles its answer, would hold the command past it. The read runs in a daemon thread with the send's own
    socket timeout, and the thread prints nothing. A briefing it gets after the bound is kept by the thread
    only while the command's process is still running: a daemon thread ends with its process, so a command
    that ends first takes the read with it, and nothing of it is kept for the next command.
    """
    answered = []

    def read():
        found = fetch_briefing(org, timeout=15)  # the send's own bound on each step
        if isinstance(found, dict):
            keep_briefing(org, found)
        answered.append(found)

    reader = threading.Thread(target=read, name=_A_LIVE_READ, daemon=True)
    reader.start()
    reader.join(bound)
    return answered[0] if answered else TIMED_OUT


def _keep_the_briefing_after_a_receipt(org):
    """Once the service has confirmed a receipt: its briefing, fetched within the send's own bound and kept
    when it is one. Anything else changes nothing and is kept nowhere."""
    try:
        answer = fetch_briefing(org, timeout=15)
        if isinstance(answer, dict):
            keep_briefing(org, answer)
    except Exception:
        pass


# --- the briefing's words ---------------------------------------------------------------------------------
#
# Every string off the document is said through `progress._as_data` (redacted, cut, control characters
# escaped), on top of the shape it was read to: "never the value" is held twice. Times and dates as the
# console says them: a time today or yesterday says so; any other day is its date.

_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")
LIVE = "live"


def _said(value, cap=200):
    from . import progress

    return progress._as_data(str(value), cap)


def _named(org):
    """An organisation's short name as a sentence begins with it."""
    said = _said(org, 80)
    return said[:1].upper() + said[1:]


def _now(now):
    return now if now is not None else datetime.now().astimezone()


def _a_date(day, now):
    return f"{day.day} {_MONTHS[day.month - 1]}" + ("" if day.year == now.year else f" {day.year}")


def when_said(at, now=None):
    """A time off the briefing, in this machine's own zone: "21:04 today", "yesterday 22:10", "3 October 08:05"."""
    now = _now(now)
    when = datetime.fromisoformat(at).astimezone(now.tzinfo)
    clock = when.strftime("%H:%M")
    if when.date() == now.date():
        return f"{clock} today"
    if (now.date() - when.date()).days == 1:
        return f"yesterday {clock}"
    return f"{_a_date(when.date(), now)} {clock}"


def day_said(at, now=None):
    """The day of a time off the briefing, in this machine's own zone: "17 October"."""
    now = _now(now)
    return _a_date(datetime.fromisoformat(at).astimezone(now.tzinfo).date(), now)


def _short_day(day, now):
    found = date.fromisoformat(day)
    return f"{found.day} {_MONTHS[found.month - 1][:3]}" + ("" if found.year == now.year else f" {found.year}")


def briefing_said(org, how, document, now=None, *, bound=BRIEFING_BOUND):
    """A command's one line on which copy of the organisation's briefing it read, and the time it is as of.

    `how` is LIVE (read just now) or what the live read answered instead: TIMED_OUT (the service did not
    answer within the bound), NO_ANSWER (it refused, or its answer was not a briefing this package reads),
    NEWER_FORMAT or NOT_ASKED (no machine id yet, so no request was made); `document` is what was read, or
    None. Each line names only the cause that was measured. NOT_ASKED with a copy kept has no sentence of its
    own and is said as NO_ANSWER is. `bound` is the one the command gave `within_the_bound`, and the line
    names it.
    """
    name = _named(org)
    newer = "the team service answered in a newer briefing format than this Routemark reads."
    why = (newer if how is NEWER_FORMAT
           else f"the service did not answer within {bound:g} seconds." if how is TIMED_OUT
           else f"it has not been asked, because this machine has sent {name} nothing yet. It asks from its first "
                "send on." if how is NOT_ASKED and document is None
           else "the service's answer was not lines this Routemark reads.")
    if document is None:
        return f"No lines from {name} yet: " + (
            newer if how is NEWER_FORMAT else f"nothing has been fetched from the team service on this machine; {why}")
    as_of = _said(when_said(document["as_of"], now))
    if how == LIVE:
        return f"{name}'s lines as of {as_of}, read just now."
    return f"{name}'s lines as of {as_of}, from the copy on this machine; {why}"


def _in_scope(scope, project_name):
    return scope.get("organisation") is True or scope.get("project") == project_name


def avoided_said(org, document, provider, model, project_name, now=None):
    """`delegate`'s line for each line of the organisation's asking members to avoid the provider and model
    this run was given, in the organisation's scope or this project's by name. Said, and the run starts."""
    if document is None:
        return []
    name, lines = _named(org), []
    for line in document["preferences"]:
        if (line["kind"] == "avoid" and line["provider"] == provider
                and (line["model"] is None or line["model"] == model) and _in_scope(line["scope"], project_name)):
            what = (f"any model on {_said(line['provider'])}" if line["model"] is None
                    else f"{_said(line['model'])} on {_said(line['provider'])}")
            where = f", on {_said(line['scope']['project'])}" if "project" in line["scope"] else ""
            lines.append(f'{name} asked members to avoid {what}{where}: "{_said(line["reason"])}" '
                         f"({_said(line['set_by'])}, {day_said(line['set_at'], now)}). The run starts as asked.")
    return lines


def _counted(count, one, many):
    return f"{count} {one if count == 1 else many}"


def _a_figure_said(value, words, one=None):
    if value is None:
        return f"no figure for {words}"
    if one is not None:
        return _counted(value, one, words)
    return f"{value} {words}"


# The word a record line with no kind is said under, as `report` says a task with none.
NO_KIND = "(no kind given)"


def discover_said(org, document, kinds, project_name, skill_installed, now=None, *, how, unkinded=False,
                  bound=BRIEFING_BOUND):
    """`discover`'s section for an organisation this project names: which copy of its briefing was read, its
    lines, its record for the kinds of work this project has recorded, this project's checks, and its skill
    where one is installed.

    `how` is what the live read answered, and `bound` how long it was waited for, as for `briefing_said`,
    whose line is the section's first. `kinds`
    is the kinds of work this project's own record holds (the word, as the task was marked); `unkinded` says
    whether it also holds a task marked with none, which a record line with no kind matches (the first real
    use, item 2). The record's lines are in the service's order; the others are counted, and with none of
    this project's kinds among them the count is all that is said. A check's line is said only when it did
    not pass at least once, or has no figure; when every check of this project passed, one line says so
    (item 3).
    """
    from . import summary

    name = _named(org)
    first = briefing_said(org, how, document, now, bound=bound)
    if document is None:
        return [first]
    now = _now(now)
    lines = [first]
    for line in document["preferences"]:
        model = _said(line["model"]) if line["model"] is not None else "any model"
        where = f", on {_said(line['scope']['project'])}" if "project" in line["scope"] else ""
        lines.append(f'  {line["kind"].capitalize()} {_said(line["provider"])}, {model}{where}: '
                     f'"{_said(line["reason"])}" ({_said(line["set_by"])}, {day_said(line["set_at"], now)})')
    hashed = {summary._hashed(kind): kind for kind in kinds}

    def ours(line):
        kind = line["kind"]
        if kind is None:
            return NO_KIND if unkinded else None
        if "word" in kind:
            return kind["word"] if kind["word"] in kinds else None
        return hashed.get(kind.get("hash"))

    record = document["record"]
    shown = [(line, ours(line)) for line in record if ours(line) is not None]
    for line, word in shown:
        ratio = line["attempts_per_merged"]
        figures = ", ".join([
            _a_figure_said(line["tasks"], "tasks", "task"), _a_figure_said(line["merged"], "merged"),
            _a_figure_said(line["attempts"], "attempts", "attempt"),
            f"{ratio:.2f} attempts per merged task" if ratio is not None else "no figure for attempts per merged task",
            _a_figure_said(line["merged_first_time"], "merged first time"),
            f"{_short_day(line['first'], now)} to {_short_day(line['last'], now)}"])
        # The check that most often did not pass on the judged result of this line's merged tasks, said as
        # data with its count over them (Codex's package review, row 6); a line with none says nothing of it.
        most = line["check_not_passed_most"]
        if most is not None:
            merged = line["merged"]
            figures += (f"; check {most['number']} did not pass most often: in {most['count']} of "
                        + (_counted(merged, "merged task", "merged tasks") if merged is not None
                           else "no figure of merged tasks"))
        lines.append(f"  {_said(word)}: {_said(line['harness'])} {_said(line['provider'])}/"
                     f"{_said(line['model'])}: {figures}")
    more = len(record) - len(shown)
    if more:
        lines.append(f"  and {more} more {'line' if more == 1 else 'lines'} for other kinds of work")
    for entry in document["checks"]:
        if entry["project"] != project_name:
            continue
        said_before = len(lines)
        for check in entry["checks"]:
            which = ("hidden check" if check["hidden"] else "check") + f" {check['number']}"
            failed, merges, accepted = check["did_not_pass"], check["merges"], check["accepted_at_merge"]
            if failed == 0:
                continue  # it passed on the judged result in every merge: said once for all, below
            lines.append(
                f"  {which}: did not pass on the judged result in "
                + (f"{failed} of {merges} merges" if failed is not None and merges is not None else "no figure of merges")
                + ", accepted at the merge "
                + (_counted(accepted, "time", "times") if accepted is not None else "no figure")
                + f", {_short_day(entry['first'], now)} to {_short_day(entry['last'], now)}")
        if entry["checks"] and len(lines) == said_before:
            merges = entry["merges"]
            lines.append("  every check passed on the judged result "
                         + (f"in {_counted(merges, 'merge', 'merges')}" if merges is not None
                            else "(no figure of merges)"))
    if skill_installed:
        scoped = [entry for entry in document["skill"] if _in_scope(entry["scope"], project_name)]
        if scoped:
            approved = max(scoped, key=lambda entry: datetime.fromisoformat(entry["approved_at"]))["approved_at"]
            lines.append(f"  {name}'s skill (approved {day_said(approved, now)}) is installed beside Routemark's; "
                         "read it first.")
    return lines


def send(org):
    from . import summary
    try:
        with _held(org) as (root, held):
            if not _its_turn(held):
                return
            found = _read(held, CONNECTION, _connection)
            if found is None or found["organisation"] != org:
                return
            receipts = _receipts_in(held)
            document = summary.document(org)
            _, tasks, attempts, waiting, fingerprint = _pending(document, receipts)
            if (_nothing_to_send(document, receipts, waiting) or document["machine"] is None
                    or receipts["document"] == fingerprint):
                return
            transport, confirmed = None, False
            try:
                transport = _Upload(found["key"], document)
                with _changing(root):
                    current = _read(held, CONNECTION, _connection)
                    if current != found:
                        return
                    transport.issue()
                response = transport.finish()
                if not _ack(response, len(document["tasks"])):
                    raise ValueError("receipt not confirmed")
                at = now()
                receipts["tasks"].update({identity: {"fingerprint": value, "at": at}
                                           for identity, value in tasks.items()})
                receipts["attempts"].update({identity: {"fingerprint": value, "at": at}
                                              for identity, value in attempts.items()})
                receipts.update(waiting={"fingerprint": waiting, "at": at},
                                document=fingerprint, acknowledged=at, failure=None)
                confirmed = True
            except Exception as error:
                # Never keep response text, URLs, headers or exception arguments. The service's one fixed
                # answer is kept as its two words, which the console says in its one sentence (TEAM-4); its
                # refusal's one line, through the remover, beside the ValueError it always was (5.8).
                if isinstance(error, NotSubscribed):
                    receipts["failure"] = {"at": now(), "reason": NOT_SUBSCRIBED}
                elif isinstance(error, ServiceSaid):
                    receipts["failure"] = {"at": now(), "reason": "ValueError", "said": error.said}
                else:
                    receipts["failure"] = {"at": now(), "reason": type(error).__name__}
            finally:
                if transport is not None:
                    transport.close()
            # Receipts cannot create a connection. A replacement or removed connection
            # invalidates this sender, including its failure/acknowledgement writes.
            with _changing(root):
                kept = _read(held, CONNECTION, _connection) == found
                if kept:
                    _write(held, RECEIPTS, receipts, _receipts)
            # After the receipts are on disk, outside the removal lock, while this send still holds its turn:
            # the briefing the service gives now, kept when it is one (the intelligence round, 2026-10-17).
            if kept and confirmed:
                _keep_the_briefing_after_a_receipt(org)
    except Exception:
        pass


def send_all():
    for org in connected():
        send(org)


def trigger():
    """No network on the command path; a detached, short-lived child owns it.

    Nothing is printed and no key/org appears on argv. The module reads the
    same state home. Closed console: it exits after this attempt, no retry loop.
    """
    try:
        if not connected():
            return
        # Isolated interpreter: the caller's project cannot inject sitecustomize or
        # a shadow package into a process that reads the member key. Keep this
        # exact source tree even in a builder's worktree. No credential on argv.
        source = str(Path(__file__).resolve().parent.parent)
        code = ("import sys; sys.path.insert(0, " + repr(source) +
                "); from routemark.organisations import send_all; send_all()")
        subprocess.Popen([sys.executable, "-I", "-c", code], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, close_fds=True)
    except Exception:
        pass


if __name__ == "__main__":
    send_all()
