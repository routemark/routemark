"""The launcher: a delegate is not the Controller's child (DELEG-10, ROU-67).

A delegate started by `routemark delegate` as that process's own child
inherits whatever the Controller's process is under, and on macOS an inherited
sandbox can only be narrowed: a Controller that runs its commands inside
Codex's `workspace-write` sandbox cannot start a delegate under Routemark's own
profile at all. So Routemark starts the delegate from a component of its own
that is NOT a descendant of the Controller: a small per-user launchd agent,
registered once at a step the user agrees to, listening on a unix socket under
the state home with owner-only permission (Option B of
docs/decisions/launcher-boundary.md, agreed 2026-09-23). `routemark delegate`
connects, sends the run id, and the agent starts the delegate's process as ITS
OWN child.

What each side does:

* `install` shows what it will create -- a plist under
  `~/Library/LaunchAgents/`, the socket, the log -- BEFORE creating it, asks,
  and registers it with `launchctl bootstrap`. Installing software on the
  machine is never automatic (the charter): with standard input closed, or any
  answer but yes, nothing is created and the command says so. `remove` boots it
  out and deletes what install made. Both print the exact commands, filled in,
  and check what they did: install says "Installed" only once a launcher of
  this Routemark answers, remove deletes only once launchd no longer has the
  agent, and neither exits 0 having done nothing (the founder, 2026-09-29).
* A launcher left running an older Routemark replaces itself when the newer
  one asks and is what is installed where it runs from: it finishes what is in
  flight and exits, and launchd's KeepAlive starts it on the new code. Re-running
  what the user already installed is not installing software (his reading,
  agreed 2026-09-29); registering another Python's Routemark is, and stays
  install's, on a yes.
* `serve` is the agent. One JSON line in, one JSON line out, for each
  connection. It never refuses (the founder, 2026-09-23: no refusal here, the
  pinned count stays 14): a request it cannot validate is answered with a
  `Problem`-shaped reply and logged, and nothing about a request -- its size,
  its shape, its silence -- can crash it or hang it.
* Every path the agent acts on is derived from the state home plus the
  validated run id. The request carries the run id, the CLI's version, and
  what the delegate is handed in memory (its arguments after the executable,
  its standard input and the environment it runs in); the executable itself is
  read back from the run's own directory, where `delegate` wrote it.

The socket is the control: a process that can open it for writing can start a
delegate. It is owner-only and lives under the state home, which a sandboxed
delegate can neither read nor write, so a delegate cannot start a sibling. No
token is added on top: one kept in the same state home would have the same
reachability and protect nothing.
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import importlib.metadata
import json
import os
import plistlib
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import credentials, progress, state, wake
from .errors import Problem, the_same_command

LABEL = "co.saar.routemark.launcher"  # plus a short digest of the state home it serves
SOCKET = state.LAUNCHER_SOCKET        # in the state home, owner-only; declared there as an endpoint
LAUNCH = "launch.json"                # in a run's own directory: what `delegate` resolved for the agent
TOKEN = progress.SPAWN_TOKEN          # in the delegate process's ENVIRONMENT, never on a command line
REQUEST_LIMIT = 4 << 20               # one request, at most: an environment and a task fit easily
QUIET_FOR = 10                        # seconds a client may say nothing before it is let go
CHECK_WITHIN = 600                    # SAFE-2's probes, each bounded at 60 seconds, made by the agent
SOCKET_PATH_LIMIT = 103               # a unix socket's path holds 104 bytes, with its terminator
REPLACED_WITHIN = 60                  # how long an asker waits for a launcher to answer: a bound, not a speed
_ROOM_FOR_THE_HOME = SOCKET_PATH_LIMIT - len(f"/{SOCKET}")  # the longest state home the socket fits under


def version() -> str:
    """The installed package's version, read the way `cli.py` reads it, never written a second time."""
    try:
        return importlib.metadata.version("routemark")
    except importlib.metadata.PackageNotFoundError:
        return "unknown (a source tree, not an installed package)"


def label(home: Path) -> str:
    """The agent's launchd label: one agent per state home, so a second home never collides with the first."""
    return f"{LABEL}.{hashlib.sha256(str(home).encode()).hexdigest()[:12]}"


def socket_of(home: Path) -> Path:
    return Path(home) / SOCKET


def plist_of(home: Path) -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{label(home)}.plist"


def log_of(home: Path) -> Path:
    """The agent's log: OUTSIDE the state home, which holds records and nothing chatty."""
    return Path.home() / "Library" / "Logs" / "routemark" / f"{label(home)}.log"


def facts_of(home: Path) -> Path:
    """Which process the agent is, beside its log: enough to tell it is alive without asking launchd."""
    return log_of(home).with_suffix(".json")


def _domain() -> str:
    return f"gui/{os.getuid()}"


def _bootstrap(home: Path) -> list[str]:
    return ["launchctl", "bootstrap", _domain(), str(plist_of(home))]


def _bootout(home: Path) -> list[str]:
    return ["launchctl", "bootout", f"{_domain()}/{label(home)}"]


def _said(command: list[str]) -> str:
    import shlex

    return " ".join(shlex.quote(part) for part in command)


def plist_text(home: Path) -> bytes:
    """The agent's plist. It runs exactly what installed it: a launchd agent has no PATH worth having.

    The ABSOLUTE interpreter, and the folder the package was imported from on
    PYTHONPATH, so the agent imports the same Routemark that installed it. HOME
    is the installer's own, so the agent's log and facts are where `delegate`
    looks for them. `AbandonProcessGroup`, because a delegate belongs to its
    run and not to the agent: a `bootout` or a crash of the agent must leave
    running delegates alone (they are started in process groups of their own
    as well).
    """
    import routemark as package

    return plistlib.dumps({
        "Label": label(home),
        "ProgramArguments": [sys.executable, "-m", "routemark", "launcher", "serve"],
        "EnvironmentVariables": {
            "ROUTEMARK_HOME": str(home),
            "HOME": str(Path.home()),
            "PYTHONPATH": str(Path(package.__file__).resolve().parent.parent),
        },
        "RunAtLoad": True,
        "KeepAlive": True,
        "AbandonProcessGroup": True,
        "StandardOutPath": str(log_of(home)),
        "StandardErrorPath": str(log_of(home)),
        "ProcessType": "Background",
    })


def _what_it_is(home: Path, say) -> None:
    say("Routemark's launcher is a small background service that macOS's launchd keeps running. It starts "
        "each delegate for Routemark, instead of the Controller starting it, so a delegate runs under "
        "Routemark's own conditions whichever Controller asked, and a Controller inside a sandbox of its own "
        "can still delegate to a sandboxed project (DELEG-10).")
    say(f"  the launchd agent:  {plist_of(home)}  (label {label(home)})")
    say(f"  its socket:         {socket_of(home)}  (owner-only; a sandboxed delegate cannot reach it)")
    say(f"  its log:            {log_of(home)}")
    say(f"  it runs:            {sys.executable} -m routemark launcher serve  (Routemark {version()})")


def install(answer, say=print) -> dict:
    """Show what the launcher is, ask, and only on a yes register it with launchd; then see that it answers.

    `answer` asks the question and returns what was typed, or None when
    standard input is closed. Nothing is created without a yes, and nothing is
    called installed until a launcher of THIS Routemark answers on the socket
    (the founder, 2026-09-29: install checks what it did and never reports
    success when it did nothing). Already installed for this Routemark and
    answering as it: nothing to do, and it says so. Installed, but for another
    Routemark (moved to another Python) or not answering: that registration is
    shown, and replaced only on a yes.
    """
    home = state.home()
    _a_mac_with_launchd()
    socket_path = socket_of(home)
    if len(os.fsencode(str(socket_path))) > SOCKET_PATH_LIMIT:
        raise Problem(
            f"The launcher's socket would be {socket_path}, which is longer than the {SOCKET_PATH_LIMIT} bytes "
            "a unix socket's path can hold, so it could not be opened. Nothing was installed.",
            f"Routemark's state home needs a folder whose full path is at most {_ROOM_FOR_THE_HOME} bytes: the "
            f"socket's own name (`/{SOCKET}`) takes the rest. Which folder is yours to choose. Set "
            "SHORTER_FOLDER to it, then run these in your own terminal:\n"
            '  export ROUTEMARK_HOME="$SHORTER_FOLDER"\n'
            "  routemark launcher install\n"
            "Every routemark command reads ROUTEMARK_HOME, so keep it set wherever you set your environment.")
    plist = plist_of(home)
    _what_it_is(home, say)
    there = os.path.lexists(plist)
    if there:
        _made_by_install(home, plist, "install")  # anything else at that path is not Routemark's to replace
        registered = plist.read_bytes()
        if registered == plist_text(home):
            reply = _its_answer(socket_path, 0)
            if reply is not None and reply.get("replacing") is True:
                say(_restarting_said(reply))
                reply = _its_answer(socket_path, REPLACED_WITHIN)
            if reply is not None and reply.get("ok") is True:
                say(f"The launcher is already installed and answering as Routemark {version()}, so nothing "
                    "was changed. Nothing to do.")
                return {"installed": True, "already": True, "plist": str(plist)}
            why = credentials.redact(str(reply.get("problem"))) if reply else "nothing answers there"
            say(f"The launcher is installed ({plist}), but it is not answering as Routemark {version()} at "
                f"{socket_path}: {why}")
        else:
            was = plistlib.loads(registered)
            say(f"The launcher installed here is for another Routemark: {plist} runs {_runs(was)}. This "
                f"Routemark would register {_runs(plistlib.loads(plist_text(home)))} instead.")
        say(f"Installing it again first takes that one out of launchd: {_said(_bootout(home))}")
    say(f"Installing it runs: {_said(_bootstrap(home))}")
    agreed = (answer("Install Routemark's launcher? [y/N] ") or "").strip().lower() in ("y", "yes")
    if not agreed:
        raise Problem("Nothing was installed. The launcher is installed only when you answer yes yourself.",
                      "To install it, run `routemark launcher install` in your own terminal and answer y.")
    if there:
        _made_by_install(home, plist, "install")  # looked at again at the moment of replacing it
        _booted_out(home, "install")
    state.open_home()
    log_of(home).parent.mkdir(parents=True, exist_ok=True)
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plist_text(home))
    done = subprocess.run(_bootstrap(home), stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if done.returncode != 0:
        plist.unlink(missing_ok=True)
        raise Problem(
            f"launchd did not take the launcher: `{_said(_bootstrap(home))}` exited {done.returncode}: "
            f"{credentials.redact((done.stderr or done.stdout).strip())}. The plist was taken away again, so "
            "nothing is left half installed.",
            "Run `routemark launcher install` again. If launchd says it is already loaded, run "
            "`routemark launcher remove` first.")
    reply = _its_answer(socket_path, REPLACED_WITHIN)
    if reply is None or reply.get("ok") is not True:
        why = f": {credentials.redact(str(reply.get('problem')))}" if reply else ""
        raise Problem(
            f"launchd took the launcher, but no launcher of Routemark {version()} answered at {socket_path} "
            f"within {REPLACED_WITHIN} seconds{why}. It is registered, and it is not working.",
            f"To read its log, run:\n  {_said(['tail', '-n', '50', str(log_of(home))])}\n"
            "To take it away again, run `routemark launcher remove`.")
    say(f"Installed, and answering as Routemark {version()}. launchd keeps it running, and from now on "
        f"`routemark delegate` hands each run to it. Nothing else to do. Its log is {log_of(home)}.")
    return {"installed": True, "plist": str(plist), "socket": str(socket_path), "log": str(log_of(home))}


def _runs(written: dict) -> str:
    """What a plist runs, in the words a person can compare: its interpreter and where it imports Routemark from."""
    program = list(written.get("ProgramArguments") or [])[:1]
    path = (written.get("EnvironmentVariables") or {}).get("PYTHONPATH")
    return credentials.redact(f"{program[0] if program else '(nothing)'} with PYTHONPATH {path}")


def remove(answer, say=print) -> dict:
    """Boot the agent out, see that launchd no longer has it, and delete what install made.

    Running delegates are left alone. Declined, or with launchd still holding
    the agent, it is a Problem and nothing is deleted: remove never reports
    success when it did nothing (the founder, 2026-09-29).
    """
    home = state.home()
    plist = plist_of(home)
    if not os.path.lexists(plist):
        if _registered(home):
            raise Problem(
                f"There is no {plist}, but launchd still has Routemark's launcher for {home} ({label(home)}).",
                f"To take it out of launchd, run:\n  {_said(_bootout(home))}")
        say(f"The launcher is not installed for {home} (there is no {plist}). Nothing to remove.")
        return {"removed": False, "installed": False}
    say(f"Removing the launcher runs: {_said(_bootout(home))}")
    say(f"and deletes {plist}, {socket_of(home)} and {log_of(home)}. A delegate it has already started "
        "keeps running until its run ends.")
    _made_by_install(home, plist, "remove")
    agreed = (answer("Remove Routemark's launcher? [y/N] ") or "").strip().lower() in ("y", "yes")
    if not agreed:
        raise Problem("Nothing was removed. The launcher is removed only when you answer yes yourself.",
                      "To remove it, run `routemark launcher remove` in your own terminal and answer y.")
    _made_by_install(home, plist, "remove")  # looked at again at the moment of removal
    _booted_out(home, "remove")
    plist.unlink(missing_ok=True)
    _take_away_the_socket(socket_of(home))
    for made in (facts_of(home), log_of(home)):
        made.unlink(missing_ok=True)
    with contextlib.suppress(OSError):
        log_of(home).parent.rmdir()  # only when nothing else is in it
    say("Removed. From now on `routemark delegate` starts each delegate itself, as it did before the "
        "launcher. Nothing else to do.")
    return {"removed": True}


def _registered(home: Path) -> bool:
    """Whether launchd has this state home's agent, as `launchctl print` says. No launchctl: it has nothing."""
    try:
        return subprocess.run(["launchctl", "print", f"{_domain()}/{label(home)}"], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True).returncode == 0
    except OSError:
        return False


def _booted_out(home: Path, again: str) -> None:
    """Boot the agent out and see that launchd no longer has it; a Problem with the command when it still does.

    `launchctl bootout` returns before the agent is gone, so a bootout that
    succeeded is waited for, bounded. One that failed is looked at once.
    `again` is the launcher command that asked (`install` or `remove`), to run again afterwards.
    """
    done = subprocess.run(_bootout(home), stdin=subprocess.DEVNULL, capture_output=True, text=True)
    until = time.monotonic() + (REPLACED_WITHIN if done.returncode == 0 else 0)
    while _registered(home):
        if time.monotonic() >= until:
            exited = (f", which exited {done.returncode}: "
                      f"{credentials.redact((done.stderr or done.stdout).strip())}" if done.returncode else "")
            raise Problem(
                f"launchd still has Routemark's launcher ({label(home)}) after `{_said(_bootout(home))}`{exited}. "
                "Nothing of it was changed or deleted.",
                "Take it out of launchd yourself with the command below, then run "
                f"`routemark launcher {again}` again:\n  {_said(_bootout(home))}")
        time.sleep(0.25)


def _made_by_install(home: Path, plist: Path, again: str) -> None:
    """Remove deletes what install made, and nothing else: the file at the plist's path must be ours.

    Ours is a plain file (never a link, which is not followed) that reads as the
    plist `install` writes for THIS state home: its label, `-m routemark
    launcher serve`, and this home. The interpreter is not compared, so the
    restart after an upgrade that moved it still removes. Anything else is left
    as it is, with the log and facts beside it, and nothing is booted out.
    `again` is the launcher command that asked (`install` or `remove`), to run again once it is moved.
    """
    why = None
    try:
        if not stat.S_ISREG(os.lstat(plist).st_mode):
            why = "it is not a plain file"
        else:
            written = plistlib.loads(plist.read_bytes())
            ours = (isinstance(written, dict) and written.get("Label") == label(home)
                    and list(written.get("ProgramArguments") or [])[1:] == ["-m", "routemark", "launcher", "serve"]
                    and (written.get("EnvironmentVariables") or {}).get("ROUTEMARK_HOME") == str(home))
            why = None if ours else "it is not the plist Routemark's install writes for this state home"
    except Exception as error:  # noqa: BLE001 -- whatever sits there, it is not read as ours
        why = f"it could not be read as Routemark's plist ({type(error).__name__})"
    if why:
        raise Problem(
            f"{plist} is where Routemark's launcher would be, but {why}, so Routemark does not treat it as its "
            "own: nothing was removed, and nothing was taken out of launchd.",
            # `ls -l`, never `cat`: Routemark itself reads this path without following a link, and a link
            # here would have `cat` print whatever file it leads to into the Controller's context.
            f"To see what it is, run `{_said(['ls', '-l', str(plist)])}`. If it is Routemark's, move it aside with "
            f"`{_said(['mv', '-n', str(plist), str(Path.home() / (plist.name + '.aside'))])}` and run "
            f"`routemark launcher {again}` again. If it is not, it is yours and nothing is needed.")


def _a_mac_with_launchd() -> None:
    if sys.platform != "darwin" or not shutil.which("launchctl"):
        raise Problem(
            "Routemark's launcher runs under launchd, which only macOS has, and this machine has none "
            "(on Linux there is no launcher yet). Nothing was installed.",
            "Nothing to do: `routemark delegate` starts each delegate itself, from its own process, as it "
            "always has.")


def _take_away_the_socket(where: Path, bound: tuple[int, int] | None = None) -> None:
    """Remove the socket file, and only a socket: a file or a link in its place is somebody else's.

    `bound`, the device and inode of the socket an agent bound itself: on its
    way out an agent removes that socket and no other, so an old agent whose
    exit lags a new one's start never takes the new one's socket away.
    """
    with contextlib.suppress(OSError):
        found = os.lstat(where)
        if stat.S_ISSOCK(found.st_mode) and (bound is None or (found.st_dev, found.st_ino) == bound):
            os.unlink(where)


# --- the agent ---------------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _log(message: str) -> None:
    """One line in the agent's log (its standard error, which launchd sends to the log file)."""
    print(f"{_now()} {credentials.redact(message)}", file=sys.stderr, flush=True)


def _problem(message: str, next_action: str) -> dict:
    """A request the agent could not act on: answered, logged, and never a stop of its own."""
    _log(f"problem: {message}")
    return {"ok": False, "version": _running(), "problem": message, "next": next_action}


def _running() -> str:
    """The version this agent IS: read once, when it started, and never again from disk.

    A package manager replaces the installed metadata under a running agent, so
    `version()` asked later names the NEW Routemark while this process still
    runs the old code. The mismatch below exists for exactly that moment.
    """
    return _ME.get("version") or version()


def serve() -> None:
    """The agent. Listens until launchd stops it; never exits on a client's account."""
    home = state.open_home()  # marked first: a socket in an unmarked directory would make it not ours
    where = socket_of(home)
    _take_away_the_socket(where)  # one left by an agent that died is stale; anything else is not ours
    listening = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    was = os.umask(0o177)
    try:
        listening.bind(str(where))
    finally:
        os.umask(was)
    os.chmod(where, 0o600)
    made = os.lstat(where)
    bound = (made.st_dev, made.st_ino)
    listening.listen(16)
    me = progress.this_process()
    _ME.update(pid=me['pid'], since=me['since'], version=version())
    facts = facts_of(home)
    facts.parent.mkdir(parents=True, exist_ok=True)
    facts.write_text(json.dumps({**me, "version": _running(), "socket": str(where)}) + "\n")
    _log(f"listening on {where}, pid {me['pid']}, Routemark {_running()}")
    # OBS-9: every run whose wake no launcher has sent the end of gets a watcher again, after a restart (a
    # crash, a bootout, launchd's KeepAlive). Its own thread, so nothing here waits on it; watchers are not
    # in flight, so an agent making way for a newer Routemark exits and the new one's sweep takes them over.
    threading.Thread(target=wake.sweep, args=(_log,), daemon=True).start()
    stopping = threading.Event()

    def stop(_number, _frame):
        stopping.set()
        with contextlib.suppress(OSError):
            listening.shutdown(socket.SHUT_RDWR)
        with contextlib.suppress(OSError):
            listening.close()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    listening.settimeout(1)  # so an agent making way for a newer Routemark sees when nothing is in flight
    try:
        while not stopping.is_set():
            if _REPLACING and not _IN_FLIGHT:
                _log(f"replacing itself: nothing is in flight, so this agent (Routemark {_running()}) exits and "
                     f"launchd starts it again on Routemark {_REPLACING['with']}")
                break
            try:
                client, _ = listening.accept()
            except OSError:
                if stopping.is_set():
                    break
                continue
            if not _REPLACING:  # one that comes after can start nothing: it is answered, and never waited for
                with _IN_FLIGHT_LOCK:
                    _IN_FLIGHT.append(client)  # counted here, before its thread, so the loop never misses it
            threading.Thread(target=_one_client, args=(client,), daemon=True).start()
    finally:
        _take_away_the_socket(where, bound)
        with contextlib.suppress(OSError, ValueError):
            if json.loads(facts.read_text()).get("pid") == me["pid"]:  # this agent's, never a newer one's
                facts.unlink()
        _log("stopped")


# The requests this agent is answering now, and, once a newer Routemark asked and is what is installed
# where this agent runs from, the version it makes way for: it answers every request after that one
# with "replacing", finishes those in flight, and exits; launchd's KeepAlive starts it again, on the
# new code, only once this process has gone.
_IN_FLIGHT: list = []
_IN_FLIGHT_LOCK = threading.Lock()
_REPLACING: dict = {}


def _one_client(client: socket.socket) -> None:
    """Read one line, answer one line, close. Nothing a client sends escapes this function."""
    try:
        with client:
            client.settimeout(QUIET_FOR)
            reply = _answer(_one_line(client))
            with contextlib.suppress(OSError):
                client.sendall((json.dumps(reply) + "\n").encode())
    except Exception as error:  # noqa: BLE001 -- the agent outlives anything one client does
        _log(f"a connection ended with {type(error).__name__}: {error}")
    finally:
        with _IN_FLIGHT_LOCK, contextlib.suppress(ValueError):
            _IN_FLIGHT.remove(client)


def _one_line(client: socket.socket) -> bytes | None:
    """At most REQUEST_LIMIT bytes, up to the first newline. None when the client said too much."""
    received = bytearray()
    while b"\n" not in received:
        try:
            chunk = client.recv(65536)
        except socket.timeout:
            break
        if not chunk:
            break
        received += chunk
        if len(received) > REQUEST_LIMIT:
            return None
    return bytes(received.split(b"\n", 1)[0])


def _answer(line: bytes | None) -> dict:
    if line is None:
        return _problem(f"The request was longer than {REQUEST_LIMIT} bytes, so it was not read.",
                        "Send one JSON line.")
    try:
        request = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return _problem("The request was not one JSON line.", "Send one JSON object on one line.")
    if not isinstance(request, dict):
        return _problem("The request was not a JSON object.", "Send one JSON object on one line.")
    theirs, mine = request.get("version"), _running()
    if not isinstance(theirs, str):
        return _problem("The request did not say which version of Routemark sent it.",
                        'Send {"version": "<the version of the routemark that asks>"} with the request.')
    if _REPLACING:
        return _replacing(mine)
    if theirs != mine:
        # The founder, 2026-09-29: a newer Routemark asking, with that version now installed where this
        # agent runs from, and it makes way; never otherwise, since a restart would run the same code again.
        on_disk = version()
        if on_disk == theirs:
            _REPLACING["with"] = on_disk
            _log(f"replacing itself: Routemark {credentials.redact(theirs)} asked, and is what is installed "
                 f"where this agent (Routemark {mine}) runs from")
            return _replacing(mine)
        return _problem(
            f"Your launcher is running Routemark {mine}, and this command is Routemark "
            f"{credentials.redact(theirs)}. The launcher runs from {sys.executable}, where Routemark "
            f"{credentials.redact(on_disk)} is installed, so a restart would not bring it to Routemark "
            f"{credentials.redact(theirs)}, and it was not restarted.",
            "To register the launcher for this command's Routemark, run this (it shows what it would change "
            "and asks you first):\n  routemark launcher install")
    if "check" in request:
        return _check_image(request) if request.get("image") is True else _check(request)
    if "run" not in request:
        return {"ok": True, "version": mine}  # a hello: are you there, and are you the same Routemark
    return _start(request)


def _replacing(mine: str) -> dict:
    """The answer while this agent makes way for a newer Routemark: nothing is started, and why is said."""
    new = credentials.redact(_REPLACING["with"])
    return {"ok": False, "version": mine, "replacing": True,
            "problem": f"Your launcher is running Routemark {mine}, and Routemark {new} is now installed. It "
                       "is restarting itself on the new version as soon as what it is doing now is done, so it "
                       "started nothing for this command.",
            "next": f"Once the launcher is back on Routemark {new}, run {the_same_command()}: `routemark "
                    f"delegate` waits for that by itself, up to {REPLACED_WITHIN} seconds."}


def _check(request: dict) -> dict:
    """SAFE-2's probes for one laid-out run, made HERE, where its delegate will be started.

    The asking command may be inside a sandbox of its own, where `sandbox-exec`
    cannot start anything, so its own probes would say nothing true about
    Routemark's profile. This agent is outside it, as the delegate will be.
    What the probes found is answered as facts: the stop, if there is one, is
    SAFE-2's, raised by the command that asked (`sandbox.check_it_holds`).
    Every path is the state home plus a validated run id: the profile beside
    the run's record, and the box of the chain it works in.
    """
    from . import judge, sandbox

    try:
        run_id = judge.a_run_id(request.get("check"))
        chain = judge.a_run_id(request.get("chain"))
        where = judge.where_a_run_is_kept(run_id)
        box = judge.the_box_of(chain)
    except Problem as problem:
        return _problem(problem.message, problem.next_action)
    profile = where / sandbox.PROFILE
    if profile.is_symlink() or not profile.is_file() or box.is_symlink() or not box.is_dir():
        return _problem(f"Run {run_id} has no sandbox laid out to check, so nothing was checked.",
                        f"Run {the_same_command()}.")
    failed = sandbox.what_does_not_hold(profile.resolve(), box.resolve(), where.resolve())
    _log(f"checked the sandbox of run {run_id}: " + ("it holds" if not failed else "; ".join(failed)))
    return {"ok": True, "version": _running(), "failed": failed}


def _check_image(request: dict) -> dict:
    """SAFE-2's probes for an image run (ROU-200), made HERE, where its delegate will be started, as `_check` makes
    the sandbox's: the container's fence as `image.lay_out` wrote it beside the run's record, read to its shape, and
    the copy and the private home derived from the chain's box. What was found is answered as facts; the stop is
    the asking command's (`image.check_it_holds`)."""
    from . import image, judge

    try:
        run_id = judge.a_run_id(request.get("check"))
        chain = judge.a_run_id(request.get("chain"))
        where = judge.where_a_run_is_kept(run_id)
        box = judge.the_box_of(chain)
    except Problem as problem:
        return _problem(problem.message, problem.next_action)
    fence = image.kept(run_id, where, box.resolve()) if box.is_dir() and not box.is_symlink() else None
    if fence is None:
        return _problem(f"Run {run_id} has no container laid out to check, so nothing was checked.",
                        f"Run {the_same_command()}.")
    found = image.what_does_not_hold(fence, where.resolve())
    _log(f"checked the container of run {run_id}: " + ("it holds" if not (found["unseen"] or found["failed"])
                                                       else "; ".join([*filter(None, [found["unseen"]]), *found["failed"]])))
    return {"ok": True, "version": _running(), **found}


_ME: dict = {}  # this agent's own pid, start time and version, recorded on every run it starts


def _start(request: dict) -> dict:
    """Start the delegate of one prepared run as this agent's own child. Every path from the run id.

    The delegate's pid, its start time and a spawn token are on the run's
    record BEFORE this replies, and before the child is given anything to do:
    a stop that comes at any moment after the reply finds a process it can
    prove is this run's (`progress._is_alive`). The token is in the child's
    ENVIRONMENT, never its command line (`ps` shows a command line to every
    user of the machine). The child is started in a session, and so a process
    group, of its own: a restart, crash or `bootout` of this agent leaves it
    running, because it belongs to its run.
    """
    from . import judge

    try:
        run_id = judge.a_run_id(request.get("run"))
        where = judge.where_a_run_is_kept(run_id)
    except Problem as problem:
        return _problem(problem.message, problem.next_action)
    arguments, stdin, environment = request.get("arguments"), request.get("stdin"), request.get("environment")
    if not (isinstance(arguments, list) and all(isinstance(one, str) for one in arguments)
            and (stdin is None or isinstance(stdin, str))
            and isinstance(environment, dict)
            and all(isinstance(k, str) and isinstance(v, str) for k, v in environment.items())):
        return _problem(f"The request for run {run_id} did not say what the delegate is handed in a form this "
                        "launcher reads, so it started nothing.",
                        f"Run {the_same_command()}.")
    try:
        account = json.loads((where / "run.json").read_text())
        launch = json.loads((where / LAUNCH).read_text())
    except (OSError, ValueError):
        return _problem(f"Run {run_id} was not prepared for the launcher, so it started nothing.",
                        "Delegate the task with `routemark delegate`, which prepares a run before it asks.")
    if not isinstance(account, dict) or not isinstance(launch, dict):
        return _problem(f"Run {run_id}'s record cannot be read, so it started nothing.",
                        f"Run {the_same_command()}.")
    if account.get("ended") or "launcher" in account:
        return _problem(f"Run {run_id} has already been started, so it was not started again.",
                        f"See `routemark progress --run {run_id}`.")
    token = secrets.token_hex(16)
    child_environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    child_environment[TOKEN] = token
    try:
        child = subprocess.Popen([sys.executable, "-m", "routemark.launcher", "carry-out", run_id],
                                 stdin=subprocess.PIPE, cwd=str(where), env=child_environment,
                                 start_new_session=True)
    except OSError as error:
        # The asking command says the abandon first (`start`): this says the log and the same command.
        return _problem(f"The launcher could not start run {run_id}'s delegate: {error}.",
                        f"To read the launcher's log, run:\n  {_said(['tail', '-n', '50', str(log_of(state.home()))])}"
                        f"\nThen run {the_same_command()}.")
    # Reaped the moment it ends: a finished child left unreaped is a zombie, and `_is_alive` would
    # read a zombie as a process still there.
    threading.Thread(target=child.wait, daemon=True).start()
    process = {"pid": child.pid, "since": progress._started_at(child.pid), "token": token}
    try:
        account = json.loads((where / "run.json").read_text())
        account["delegate_process"] = process
        account["launcher"] = dict(_ME) or {**progress.this_process(), "version": _running()}
        judge._write(where, account)
    except (OSError, ValueError) as error:
        with contextlib.suppress(OSError):
            child.stdin.close()  # given nothing, it does nothing
        return _problem(f"Run {run_id}'s record could not be written, so its delegate was not given the run: "
                        f"{error}.", f"Run {the_same_command()}.")
    # Handed over in full BEFORE the reply: the child reads it the moment it starts, and once the
    # asker hears back, this agent may be restarted or stopped without the run losing anything.
    _hand(child.stdin, json.dumps({"arguments": arguments, "stdin": stdin, "environment": environment}).encode())
    _log(f"started run {run_id}: pid {child.pid}")
    reply = {"ok": True, "version": _running(), "launcher": account["launcher"]["pid"], "pid": child.pid,
             "since": process["since"], "token": token}
    if "wake" in request:
        # OBS-9: the wake record written and its watcher started BEFORE this replies, so the asking command
        # may say the Controller can end its turn. A request without `wake` is answered exactly as before.
        reply["wake"] = wake.set_up(run_id, request["wake"], account["launcher"], _log)
    return reply


def _hand(pipe, handed: bytes) -> None:
    with contextlib.suppress(OSError, ValueError):
        with pipe:
            pipe.write(handed)


# --- what `routemark delegate` asks -------------------------------------------------------------


def _exchange(where: Path, request: dict, within: float = 60) -> dict:
    """Connect, send one line, read one line. OSError when the connection itself fails."""
    sent = json.dumps(request).encode() + b"\n"
    if len(sent) > REQUEST_LIMIT:
        raise Problem(f"What this delegate would be handed is more than the launcher reads at once "
                      f"({REQUEST_LIMIT} bytes), so it was not sent, and the launcher started nothing.",
                      f"Make the task contract shorter, then run {the_same_command()}. Or remove the launcher "
                      "with `routemark launcher remove`: `routemark delegate` then starts each delegate itself.")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(within)
        client.connect(str(where))
        client.sendall(sent)
        received = bytearray()
        while not received.endswith(b"\n"):
            chunk = client.recv(65536)
            if not chunk:
                break
            received += chunk
    reply = json.loads(bytes(received).decode("utf-8"))
    if not isinstance(reply, dict):
        raise ValueError("not an object")
    return reply


def _the_agent_may_be_there(home: Path) -> bool:
    """Whether the agent's own recorded process is alive, or cannot be told to be gone.

    Inside Codex's sandbox `ps` itself is denied (measured 2026-09-23), so the
    one liveness rule answers "cannot tell" there. That is not "gone", and a
    process that cannot be shown gone is treated as there.
    """
    try:
        facts = json.loads(facts_of(home).read_text())
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True
    return progress._is_alive(facts if isinstance(facts, dict) else None) is not False


def reachable(say=print) -> Path | None:
    """The launcher's socket when a launcher of this same Routemark answers there; None to start as a child.

    None, and the delegate starts as this command's own child exactly as it
    always has, when no launcher is installed or the one installed is not
    answering. A launcher replacing itself on this Routemark's code is waited
    for, up to REPLACED_WITHIN seconds; one of another version that will not
    become this one is a Problem that prints the command, never a quiet fall
    back. A connection THIS process's own sandbox
    refused, with the agent there, is a Problem said in that sandbox's terms.
    """
    home = state.home()
    where = socket_of(home)
    try:
        if not stat.S_ISSOCK(os.lstat(where).st_mode):
            return None
    except OSError:
        return None  # no launcher installed for this state home
    try:
        reply = _exchange(where, {"version": version()}, within=QUIET_FOR)
    except PermissionError:
        if _the_agent_may_be_there(home):
            raise Problem(*_blocked(where)) from None
        reply = None
    except (OSError, ValueError):
        reply = None
    if reply is None:
        say(f"Routemark's launcher is installed but not answering at {where}, so this command starts the "
            "delegate itself, as it did before the launcher. To register the launcher again, run "
            "`routemark launcher install` (it shows what it would change and asks you first).")
        return None
    if reply.get("replacing") is True:
        say(_restarting_said(reply))
        reply = _its_answer(where, REPLACED_WITHIN)
        if reply is None or reply.get("replacing") is True:
            raise Problem(
                f"Your launcher said it was restarting itself on Routemark {version()}, and it did not answer "
                f"as that version at {where} within {REPLACED_WITHIN} seconds. Nothing was started.",
                f"To read its log, run:\n  {_said(['tail', '-n', '50', str(log_of(home))])}\n"
                "Then run `routemark launcher install`: it shows what is registered and asks you before it "
                "registers the launcher again.")
    if reply.get("ok") is not True:
        raise Problem(f"{reply.get('problem')} Nothing was started.", str(reply.get("next")))
    return where


def _restarting_said(reply: dict) -> str:
    return credentials.redact(
        f"You installed Routemark {version()}. Your launcher was running {reply.get('version')} and is "
        f"restarting itself on the new version. Waiting up to {REPLACED_WITHIN} seconds for it to come back.")


def _its_answer(where: Path, within: float) -> dict | None:
    """Ask the launcher at `where` who it is, again and again for up to `within` seconds, until it says.

    A launcher making way for a newer Routemark answers "replacing", and then
    nothing at all, until launchd has started it again; its answer is the first
    one that is neither. When the bound passes first: its last "replacing"
    answer, or None when nothing answered.
    """
    until = time.monotonic() + within
    while True:
        try:
            reply = _exchange(where, {"version": version()}, within=QUIET_FOR)
        except (OSError, ValueError):
            reply = None
        if reply is not None and reply.get("replacing") is not True:
            return reply
        if time.monotonic() >= until:
            return reply
        time.sleep(0.25)


def said_of_another_version() -> str | None:
    """One line when the launcher answering for this state home is not this Routemark; None otherwise.

    For `report` and `skills install` (the founder, 2026-09-29: a mismatch is
    said there, not first at `delegate`). Asking is a hello, so a launcher
    running older code than is now installed where it runs from makes way for
    it (`_answer`): that is said, and not waited for. Advice: it never raises.
    """
    try:
        where = socket_of(state.home())
        if not stat.S_ISSOCK(os.lstat(where).st_mode):
            return None
        reply = _exchange(where, {"version": version()}, within=QUIET_FOR)
    except Exception:  # noqa: BLE001 -- no launcher, or none answering: nothing to say here
        return None
    if reply.get("ok") is True:
        return None
    if reply.get("replacing") is True:
        return credentials.redact(
            f"You installed Routemark {version()}. Your launcher was running {reply.get('version')} and is "
            "restarting itself on the new version. Nothing to do. `routemark delegate` waits for the restart "
            "to finish.")
    return credentials.redact(f"{reply.get('problem')}\n{reply.get('next')}")


def _blocked(where: Path) -> tuple[str, str]:
    """A connection this process's own sandbox refused: said in that sandbox's terms, and never a stop."""
    if os.environ.get("CODEX_SANDBOX"):
        return (f"Codex's sandbox blocked this command from connecting to Routemark's launcher at {where}: "
                "under workspace-write with network access off, Codex does not let a command connect to a "
                "local socket. Nothing was started.",
                f"Run {the_same_command()} and approve it when Codex asks to run it outside its sandbox. "
                "Approving is correct, the same as for `routemark merge`: the launcher is Routemark's own, and "
                "it starts the delegate under Routemark's conditions, in the delegate's own sandbox where the "
                "project is sandboxed.")
    return (f"This command's own sandbox blocked it from connecting to Routemark's launcher at {where}. "
            "Nothing was started.",
            f"Run {the_same_command()} outside that sandbox.")


def check(where: Path, run_id: str, chain: str) -> list[str]:
    """Ask the launcher to make SAFE-2's probes for a laid-out run; what failed, as facts.

    Only asked when the launcher answered this command's hello, and before the
    run is announced or anything is started: whatever goes wrong here ends an
    attempt that never began (`delegate._fenced_in` takes it back).
    """
    try:
        reply = _exchange(where, {"version": version(), "check": run_id, "chain": chain}, within=CHECK_WITHIN)
    except (OSError, ValueError) as error:
        raise Problem(
            f"Routemark's launcher did not answer while it checked the sandbox for run {run_id} "
            f"({type(error).__name__}), so nothing was started.",
            f"Run {the_same_command()}. If it happens again, restart the launcher: `routemark launcher remove`, "
            "then `routemark launcher install`.") from None
    failed = reply.get("failed")
    if reply.get("ok") is not True or not (isinstance(failed, list) and all(isinstance(one, str) for one in failed)):
        raise Problem(str(reply.get("problem") or "Routemark's launcher did not say what its check found."),
                      str(reply.get("next") or f"Run {the_same_command()}."))
    return failed


def check_image(where: Path, run_id: str, chain: str) -> dict:
    """Ask the launcher to make SAFE-2's probes for a laid-out image run (ROU-200): `image.what_does_not_hold`'s
    answer, `{"unseen", "failed", "unchecked"}`, each read to its shape. As `check`, only once the launcher has
    answered this command's hello, and before the run is announced."""
    try:
        reply = _exchange(where, {"version": version(), "check": run_id, "chain": chain, "image": True},
                          within=CHECK_WITHIN)
    except (OSError, ValueError) as error:
        raise Problem(
            f"Routemark's launcher did not answer while it checked the container for run {run_id} "
            f"({type(error).__name__}), so nothing was started.",
            f"Run {the_same_command()}. If it happens again, restart the launcher: `routemark launcher remove`, "
            "then `routemark launcher install`.") from None
    unseen, failed, unchecked = reply.get("unseen"), reply.get("failed"), reply.get("unchecked")
    said = reply.get("version")  # the harness inside the image's version (5 A of 2026-10-31), read by `image`

    def sentences(value) -> bool:
        return isinstance(value, list) and all(isinstance(one, str) for one in value)

    if (reply.get("ok") is not True or not (unseen is None or isinstance(unseen, str))
            or not sentences(failed) or not sentences(unchecked)):
        raise Problem(str(reply.get("problem") or "Routemark's launcher did not say what its check found."),
                      str(reply.get("next") or f"Run {the_same_command()}."))
    from .image import a_holding

    # Whether the image holds the harness's command (the founder's K2 of 2026-11-10), read to its shape as `image`
    # reads it, so the stop is the same whichever process made the probes.
    return {"unseen": unseen, "failed": failed, "unchecked": unchecked,
            "version": said if isinstance(said, str) else None, "harness": a_holding(reply.get("harness"))}


def start(where: Path, run_id: str, arguments: list[str], stdin: str | None, environment: dict,
          wake_asked: dict | None = None) -> dict:
    """Ask the launcher to start one prepared run. Its reply, or a Problem that names what to do next.

    Never a quiet fall back once the request is on its way: a launcher that
    took it may have started the delegate, and a second one started here would
    work in the same copy.

    `wake_asked` (OBS-9) is `wake.asked_for`'s object: the launcher is asked, in the same request, to
    watch the run for that chat, and the reply's `wake` is read to exactly one of its two shapes
    (`wake.the_answer`); anything else is "not set up", and the run goes on all the same.
    """
    request = {"version": version(), "run": run_id, "arguments": arguments, "stdin": stdin,
               "environment": environment, **({"wake": wake_asked} if wake_asked is not None else {})}
    try:
        reply = _exchange(where, request)
    except (OSError, ValueError) as error:
        raise Problem(
            f"Routemark's launcher did not answer about run {run_id} ({type(error).__name__}). It may or may "
            "not have started the delegate.",
            # A run that did work is judged, never abandoned first: only one that did none is offered both.
            f"See `routemark progress --run {run_id}`. If it is still running, `routemark wait --run {run_id}` "
            f"waits for it. If it is not running and did work, run `routemark judge --run {run_id}`. If it is not "
            f"running and did no work, run `routemark abandon --run {run_id}`, then {the_same_command()}. "
            "`routemark launcher remove` then `routemark launcher install` restarts the launcher.") from None
    if reply.get("ok") is not True:
        then = str(reply.get("next"))
        if then[:1].isupper() and then[1:2].islower():
            then = then[0].lower() + then[1:]  # one sentence after "Then,": "Once ..." reads "once ..."
        raise Problem(str(reply.get("problem")),
                      f"`routemark abandon --run {run_id}` reclaims the prepared run. Then, {then}")
    if wake_asked is not None:
        reply["wake"] = wake.the_answer(reply.get("wake"))
    return reply


# --- the launcher's child ---------------------------------------------------------------------


def _carry_out(argv: list[str]) -> None:
    """The process the agent starts for one run. Its stop handling is in place before anything else.

    Given, on standard input and never on its command line, what the delegate
    is handed; then the run is carried out by `delegate`, with the environment
    of the command that asked, so the harness runs as it always has. The state
    home is the agent's own: the run lives there.
    """
    stopped: list[str] = []

    def early(number, _frame):
        stopped.append(signal.Signals(number).name)

    signal.signal(signal.SIGTERM, early)
    signal.signal(signal.SIGINT, early)
    try:
        run_id = argv[1] if len(argv) == 2 and argv[0] == "carry-out" else None
        hand = json.loads(sys.stdin.buffer.read() or b"null")
        if run_id is None or not isinstance(hand, dict):
            _log("a child was started with nothing to do, and did nothing")
            return
        home = os.environ.get("ROUTEMARK_HOME")
        os.environ.clear()
        os.environ.update(hand["environment"])
        if home:
            os.environ["ROUTEMARK_HOME"] = home
        from . import delegate

        delegate.carry_out_for_the_launcher(run_id, hand, stopped)
    except Problem as problem:
        _log(f"problem: {problem.message}")
    except Exception as error:  # noqa: BLE001 -- said in the log; the record shows no end for `progress`
        import traceback

        _log(f"the child ended with {type(error).__name__}: {error}\n{traceback.format_exc()}")


if __name__ == "__main__":
    _carry_out(sys.argv[1:])
