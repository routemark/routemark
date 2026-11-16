"""The sandbox for a sandboxed project: files and processes fenced, the internet open (SAFE-1).

On macOS a process started through `/usr/bin/sandbox-exec` under a profile
keeps that profile for life, and so does everything it starts. This module
writes the profile, makes the private home a sandboxed harness needs, checks
that the profile HOLDS on this machine before anything is started (SAFE-2),
and refuses where there is no sandbox to use (SAFE-3). It starts nothing but
its own probes: the caller wraps its own argv with `Sandbox.argv` and its own
environment with `Sandbox.environment`. An open project never comes here.

What the profile is, measured on macOS 27 and not assumed
(docs/sandbox-probe-2026-09-21.md, docs/sandbox-launch-measurements-2026-09-21.md):

- deny by default. Everything of the user's is out of reach because it was
  never allowed, not because it was listed. That is what puts their deployment
  logins out of a delegate's reach (DELEG-9). The default denial carries a mark
  of this sandbox's own, which changes nothing it allows and lets `Watch` read
  macOS's reports of this sandbox's refusals and no other's
  (docs/sandbox-measurements-2026-09-29.md);
- ONE write root, handed in. The caller puts the delegate's copy in a directory
  inside it, and this module makes two more beside the copy, never inside it
  (the copy is what gets judged): `home`, the private HOME, and `t`, the
  private TMPDIR, short because a unix socket's path is limited to 104 bytes.
  They are kept as long as the write root is: a harness's session lives in its
  home, and a chain of attempts continues it;
- read roots: the system's own, the write root, and only what is handed in:
  the harness's executable (the file, and the file it leads to when it is a
  link), what the harness's adapter says it must reach (`inside_a_sandbox()`),
  and any path the user agreed to add. No directory of the user's is readable
  because a tool happens to live in it;
- the internet is OPEN, outbound (the founder, the 1b sitting, question 1):
  any address, the name-lookup socket, and unix sockets inside the write root.
  Nothing may listen on a port. The two lines that would allow it also allowed
  a bind on every interface, and the founder holds them. Loopback is an
  address like any other, so whatever listens on this machine is reachable;
- stated residual: `mach-lookup` is granted unqualified. The clipboard's two
  services are denied by name; the class is not closed;
- stated residual: `process-exec*` is granted unqualified, so what the read
  roots fence is READING and writing, never executing. A plain program in a
  folder with no grant on it still runs (the user's own `uv` did, in the first
  real runs); one reached through a LINK does not, because following a link
  means reading it. Nothing such a program then does escapes the profile, and
  `what_is_said` says this rather than promising that tools are out of reach.

Every path acted on is handed in by the caller, who derives it from the state
home and a validated run id. None comes from a record or from the environment.
The profile holds paths and nothing else: no file is opened to write it.
"""

from __future__ import annotations

import contextlib
import errno
import json
import os
import platform
import pwd
import re
import secrets
import shutil
import signal
import stat
import subprocess
import threading
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from . import project
from .errors import Refusal

SANDBOX_EXEC = "/usr/bin/sandbox-exec"
HOME = "home"  # inside the write root, beside the copy
TMP = "t"
PROFILE = "sandbox.sb"  # in Routemark's own directory, outside the write root
SENTINEL = "sandbox-sentinel"
# What SAFE-2 tries to write outside the write root. It is never created when the fence
# holds, and it is cleared away either way.
WRITE_PROBE = "sandbox-write-probe"

# The only write grant the profile carries besides the write root itself. It is named
# here rather than inline so that SAFE-2 can hold the profile to exactly this list:
# a probe speaks only for the paths it touches, and the profile can name any path.
DEVICES_MAY_BE_WRITTEN = (
    '(allow file-read* file-write* (regex #"^/dev/'
    '(null|tty|ttys[0-9]+|zero|random|urandom|dtracehelper|fd/.*)$"))'
)
# No grant for xcrun's cache under the per-user temp (ROU-69). `xcrun_db` records which program
# to run for a tool name, and `git` and `python3` read it OUTSIDE the sandbox too: a delegate able
# to write it could choose what the user's own `git` runs. The grant that was here never worked;
# made to work, it was that. So `git` and `python3` print a `couldn't create cache file` line
# inside, and `what_is_said` says so. Any future grant in that folder meets this first (ROU-70).


# What the kernel's reports of this sandbox's refusals carry (`profile_text`'s `mark`): this, then 16
# random hex characters, one per prepared sandbox.
MARK_PREFIX = "routemark-"
_A_MARK = re.compile(r'^\(deny default \(with message "(routemark-[0-9a-f]{16})"\)\)$', re.M)


SYSTEM_READ_ROOTS = (
    "/usr", "/bin", "/sbin", "/System", "/Library", "/private/etc", "/private/var/db",
    "/private/var/select", "/dev", "/opt/homebrew", "/opt/local",
)


def available() -> bool:
    """Whether this operating system has a sandbox Routemark can use. macOS only, for now."""
    return platform.system() == "Darwin" and os.access(SANDBOX_EXEC, os.X_OK)


@dataclass(frozen=True)
class Sandbox:
    """A sandbox that has been checked. `argv` and `environment` are how a process is put in it."""

    profile: Path
    write_root: Path
    home: Path
    tmp: Path
    adds: dict[str, str | None]  # the adapter's "environment": paths, never values; None removes a name

    def argv(self, argv: list[str]) -> list[str]:
        """The same command, started inside (SAFE-1). Whatever it starts inherits the limits."""
        return [SANDBOX_EXEC, "-f", str(self.profile), *argv]

    def environment(self, inherited: Mapping[str, str]) -> dict[str, str]:
        """The launch environment, as measured: `inherited` is what the caller would have used.

        Without a private HOME git exits 128 on a config it may not read, and the first harness
        measured died making its data directory. The four XDG directories are pinned inside the private home because a
        user who exports one would otherwise send the harness back to the real one. Every inherited
        `GIT_*` is dropped, by the rule `copy._environment` uses and for its reason. Routemark's
        own names win over the adapter's.

        `TMPPREFIX` is zsh's: a PREFIX its temporary files are named from, here-documents
        included, and it does not look at TMPDIR (zshparam(1); the default is `/tmp/zsh`, outside
        the write root). Without it every here-document a delegate's zsh wrote inside the box
        failed and left an empty file: every question on the 0.1.0b6 trial arrived empty (F37).
        bash names its here-documents from TMPDIR, so it needs nothing more.
        """
        # An adapter's None REMOVES the variable (the contract): a harness's own "where my files are"
        # variable, left in, points a sandboxed copy of it at the user's real files, which the fence
        # then refuses (Codex's review of the Pi round, 2026-10-18).
        dropped = {name for name, value in self.adds.items() if value is None}
        kept = {name: value for name, value in inherited.items()
                if not name.startswith("GIT_") and name not in dropped}
        return {
            **kept,
            **{name: value for name, value in self.adds.items() if value is not None},
            **a_home_at(self.home, self.tmp),
            "GIT_CONFIG_NOSYSTEM": "1",
        }


def a_home_at(home: str | Path, tmp: str | Path) -> dict[str, str]:
    """Every variable a private home is made of, pointing into `home` and `tmp`, and nothing else.

    The one list. `Sandbox.environment` lays it over a sandboxed process's environment, and
    `judge` over a sandboxed project's hidden check's, with a fresh home of that check's own (JUDGE-2, the founder,
    2026-09-27): a name added here is one no process started in a private home reads from the
    shared one.
    """
    home = str(home)
    return {
        "HOME": home,
        "TMPDIR": str(tmp),
        "TMPPREFIX": f"{tmp}/zsh",
        "XDG_DATA_HOME": f"{home}/.local/share",
        "XDG_CONFIG_HOME": f"{home}/.config",
        "XDG_CACHE_HOME": f"{home}/.cache",
        "XDG_STATE_HOME": f"{home}/.local/state",
    }


def _quoted(path: Path) -> str:
    """A path as a string in the profile's own language. Not JSON: that would turn `ä` into `\\u00e4`."""
    return '"' + str(path).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _as_the_system_sees_it(path: str | Path) -> list[Path]:
    """A path handed in, as the sandbox will meet it: where it is, and where it leads when it is a link.

    The sandbox judges a real path, never `/tmp` for `/private/tmp`. When the last step is itself a
    link (an executable on the PATH, a login file kept with someone's dotfiles) both ends are
    needed: the link has to be read to be followed.
    """
    path = Path(path)
    return [path.parent.resolve() / path.name, path.resolve()]


def _marked(mark: str | None) -> str:
    """The default denial's modifier: `mark`, which the kernel appends to every refusal it reports.

    Measured on macOS 27 (docs/sandbox-measurements-2026-09-29.md): `(with message ...)` on the
    default denial changes nothing the profile allows or denies, and puts `mark` under each report
    of a refusal it makes, so this sandbox's refusals can be told from every other one on the
    machine. (`(with report)` is refused on a denial: every denial is reported already.)
    """
    return "" if mark is None else f" (with message {_quoted(mark)})"


def profile_text(write_root: Path, reads: Iterable[Path], mark: str | None = None,
                 unreadable: Iterable[Path] = ()) -> str:
    """The profile: what may be written (`write_root`), what may be read (`reads`, and the system).

    Paths are written as given, so they are given real: `prepare` resolves what it is handed.
    `mark` is the text the kernel appends to each refusal it reports (`watching`); `prepare` gives
    every sandbox one of its own. `unreadable` names files inside a read root that are denied by
    name all the same: each line comes AFTER the grants, because in this language the later rule
    wins (measured with the real `sandbox-exec`, 2026-10-18).
    """
    write_root = Path(write_root)
    read_roots = list(dict.fromkeys([*map(Path, SYSTEM_READ_ROOTS), write_root, *map(Path, reads)]))
    # Metadata on each literal ancestor of a root, so a loader that walks down to it with lstat can
    # get there. Never a subtree: that would show the names of everything the user has.
    ancestors = sorted({ancestor for root in read_roots for ancestor in (root, *root.parents)})
    keychains = (Path(pwd.getpwuid(os.getuid()).pw_dir) / "Library" / "Keychains").resolve()
    return "\n".join([
        "(version 1)",
        f"(deny default{_marked(mark)})",
        '(import "system.sb")',
        "; Written by Routemark for one sandboxed attempt. Deny by default; paths only.",
        "(allow process-exec* process-fork sysctl-read mach-lookup ipc-posix* pseudo-tty system-socket file-ioctl)",
        # Not a bare `signal`: a delegate holding a pid could end Routemark's own processes.
        "(allow signal (target same-sandbox))",
        # `mach-lookup` above is unqualified: `pbpaste` read the clipboard from inside. These two
        # close that; every unnamed service stays reachable, and Routemark says so (W1.6).
        '(deny mach-lookup (global-name "com.apple.pasteboard.1") (global-name "com.apple.pbs.fetch_services"))',
        *(f"(allow file-read-metadata (literal {_quoted(path)}))" for path in ancestors),
        *(f"(allow file-read* (subpath {_quoted(path)}))" for path in read_roots),
        # Nothing above allows it. Denied by name so that a wider system.sb one day cannot.
        f"(deny file-read* (subpath {_quoted(keychains)}))",
        # A file the harness's adapter says must not be read although its directory is granted. Marked as the
        # default denial is, so `Watch` sees its refusals too (MEASURE-PA-2.md, question 5).
        *(f"(deny file-read* (literal {_quoted(path)}){_marked(mark)})" for path in unreadable),
        f"(allow file-write* (subpath {_quoted(write_root)}))",
        DEVICES_MAY_BE_WRITTEN,
        '(allow network-outbound (remote ip "*:*"))',
        '(allow network-outbound (literal "/private/var/run/mDNSResponder"))',
        f"(allow network-outbound (remote unix-socket (subpath {_quoted(write_root)})))",
        f"(allow network-bind (local unix-socket (subpath {_quoted(write_root)})))",
    ]) + "\n"


_A_DIRECTORY_ITSELF = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _ours(root: Path, relative: str | Path, link: tuple[str, str] | None = None) -> Path:
    """`root/relative`, every step of it a real directory, and with `link` a link made inside it.

    A delegate owns everything under the write root, and Routemark is not sandboxed, so nothing
    Routemark makes here may land outside. That is not a matter of looking before each step: a
    delegate's process can still be running from an earlier attempt, and a directory checked one
    moment can be a link to somewhere of the user's the next (Codex's round, 2026-09-21). So the
    walk never goes by name from the top. Each step is opened as THE DIRECTORY ITSELF, refusing to
    follow a link, and the next step is made relative to that open directory: whatever a name is
    swapped for afterwards, Routemark is already past it. A link found in the way is taken away and
    the step made again. `link` is (name, target): the one file Routemark makes in there, a link,
    made relative to the last directory the same way and replacing whatever stood under that name.
    """
    held = _walked(root, relative)
    try:
        if link is not None:
            name, target = link
            try:
                os.unlink(name, dir_fd=held)  # never follows: it is the name that goes, whatever it is
            except FileNotFoundError:
                pass
            os.symlink(target, name, dir_fd=held)
    finally:
        os.close(held)
    return root / relative


def _walked(root: Path, relative: str | Path, make: bool = True) -> int | None:
    """An open descriptor on `root/relative`, walked the way `_ours` says: each step opened as the directory
    itself, never through a link, the next made relative to it. With `make`, a step that is missing is made and
    a link or file in its place is taken away first; without it, a step that is not a real directory ends the
    walk with None, and nothing is made or taken away. The caller closes what it is given."""
    where = root
    held = os.open(root, _A_DIRECTORY_ITSELF)
    try:
        for part in Path(relative).parts:
            where = where / part
            for _ in range(3):  # made, or found in the way and made again; a third time is somebody else's
                if make:
                    try:
                        os.mkdir(part, dir_fd=held)
                    except FileExistsError:
                        pass
                try:
                    below = os.open(part, _A_DIRECTORY_ITSELF, dir_fd=held)
                    break
                except OSError as error:  # a link (ELOOP) or a file (ENOTDIR) where a directory belongs
                    if not make and error.errno in (errno.ELOOP, errno.ENOTDIR, errno.ENOENT):
                        os.close(held)
                        return None
                    if error.errno not in (errno.ELOOP, errno.ENOTDIR):
                        raise
                    os.unlink(part, dir_fd=held)
            else:
                raise OSError(errno.ELOOP, f"{where} keeps turning into something that is not a directory")
            os.close(held)
            held = below
    except BaseException:
        os.close(held)
        raise
    return held


def a_file_of_ours(root: Path, relative: str | Path, text: str) -> Path:
    """`root/relative` written whole, anchored to one open descriptor (a harness's models file in a private home).

    The delegate can write its private home, so nothing here is resolved twice: the directories on the way are
    walked as `_ours` walks them, whatever stands under the file's own name is taken away first and never
    followed (a link, or a hard link to a file the delegate wants changed), and the file is made new, owner-only,
    in the directory already open. A directory in the file's place is taken away with what is in it: it can only
    be the delegate's. Raises OSError when it cannot be done.
    """
    relative = Path(relative)
    held = _walked(root, relative.parent)
    try:
        try:
            os.unlink(relative.name, dir_fd=held)
        except FileNotFoundError:
            pass
        except (IsADirectoryError, PermissionError):
            try:
                shutil.rmtree(relative.name, dir_fd=held)
            except NotImplementedError as error:  # no descriptor-relative removal on this system: left as it is
                raise OSError(errno.EISDIR, f"{root / relative} is a directory") from error
        made = os.open(relative.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=held)
        with os.fdopen(made, "w") as handle:
            handle.write(text)
    finally:
        os.close(held)
    return root / relative


def no_file_of_ours(root: Path, relative: str | Path) -> None:
    """`root/relative` taken away if a file or a link stands there, walked as `a_file_of_ours` walks; a directory
    on the way that is not a real one means there is nothing of ours to take, and nothing is made."""
    relative = Path(relative)
    held = _walked(root, relative.parent, make=False)
    if held is None:
        return
    try:
        with contextlib.suppress(FileNotFoundError, IsADirectoryError, PermissionError):
            os.unlink(relative.name, dir_fd=held)
    finally:
        os.close(held)


def _cleared(path: Path) -> Path:
    """Nothing at `path` afterwards, whatever was there. A link is removed, never followed.

    A DIRECTORY is removed too: `unlink` raises on one, and that ended SAFE-2 in a
    `PermissionError` rather than in an answer, leaving the directory behind (the release
    re-check, 2026-09-22). A crash where a refusal belongs helps nobody.
    """
    if path.is_symlink():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()
    return path


def write_grants_beyond(profile: str, write_root: Path) -> list[str]:
    """Every line of `profile` that grants writing to anything but the write root and the devices.

    SAFE-2's probes prove the fence holds for the paths they TRY. Nothing they do can prove it
    holds for a path they never touch, and the profile's language can name any path -- so a rule
    added BESIDE the fence rather than instead of it left every probe denied and the check
    passing (found by the release re-check, 2026-09-22). The grants are therefore read as well
    as probed: Routemark writes this profile itself, so it knows which two lines belong in it.
    """
    allowed = {f"(allow file-write* (subpath {_quoted(write_root)}))", DEVICES_MAY_BE_WRITTEN}
    return [line.strip() for line in profile.splitlines()
            if line.strip().startswith("(allow ") and "file-write" in line
            and line.strip() not in allowed]


def check_it_holds(profile: Path, write_root: Path, outside: Path, probed_by=None) -> None:
    """SAFE-2: Routemark's own check that this profile holds on this operating system, before work.

    The probes are `what_does_not_hold`'s. `probed_by`, when given, runs those
    same probes SOMEWHERE ELSE and hands back what failed: Routemark's launcher,
    which starts the delegate outside any sandbox the asking command is in and
    so is where the check has to be made (DELEG-10). A process inside a sandbox
    of its own -- a Codex Controller's command under `workspace-write` -- cannot
    start `sandbox-exec` at all, and a check made there would blame this profile
    for the asker's sandbox. Wherever the probes ran, the stop is this one, here.
    """
    failed = (probed_by or what_does_not_hold)(profile, write_root, outside)
    if failed:
        # `sandbox_apply: Operation not permitted` is sandbox-exec started inside a sandbox of the
        # asker's own, which never lets it apply another: nothing could be checked, so nothing
        # starts, but the profile and macOS are not at fault and lowering containment is no answer.
        inside_another = any("sandbox_apply: Operation not permitted" in one for one in failed)
        raise safe_2(
            "Routemark checked its own sandbox on this machine before starting anything, and it does not hold: "
            + "; ".join(failed) + ". Nothing was started.",
            "sandbox-exec could not start anything at all: this command is itself running inside a sandbox of "
            "its own (a Controller's, such as Codex's under workspace-write), and macOS never lets a sandboxed "
            "process apply another. That is not Routemark's profile, macOS or your project, so it is no reason "
            "to make the project open. Run the same command outside that sandbox. For `routemark delegate`, "
            "Routemark's launcher (`routemark launcher install`) does that part for you: it checks the sandbox "
            "and starts the delegate outside yours."
            if inside_another else
            "This is about Routemark's sandbox profile and this version of macOS, not about your project, the "
            "harness or its version. Please report it with the output of `sw_vers`. Until it is fixed the "
            f'project can only be worked on as open: containment = "open" in its {project.FILE}, knowing that '
            "an open delegate can see what you can see, your files and your network alike.",
        )


def safe_2(found: str, how: str) -> Refusal:
    """SAFE-2's one stop, built here for the sandbox and for the image's self-check (`image.check_it_holds`):
    the fence checked on this machine before work does not hold. One site, so the census does not move."""
    return Refusal("SAFE-2", found, how)


def safe_3(found: str, how: str) -> Refusal:
    """SAFE-3's one stop, built here for the sandbox and for the image (`image.resolve`, `image.check_it_holds`):
    no fence here to use, with the user's exact step; never a fallback to another. One site (the founder's 6 A of
    2026-10-29: "no new refusal site (the census stays at 14)")."""
    return Refusal("SAFE-3", found, how)


def what_does_not_hold(profile: Path, write_root: Path, outside: Path) -> list[str]:
    """SAFE-2's probes: what, if anything, fails to hold under `profile` here. Facts; never a stop.

    It is about our profile and the OS, never about a harness or its version. A sentinel file is
    written in `outside`, where nothing inside may read. Then, under the profile: a write inside
    the write root must SUCCEED (so a denial below is the profile's doing, and not `sandbox-exec`
    failing to start anything); reading the sentinel must be denied directly, from a process
    started inside, and through a link planted inside; WRITING outside must be denied, both
    directly and through that same link; and `sudo` must not start at all (the founder's probe
    for question 4b: only ever `sudo -n`, which never asks for a password). Nothing is left
    behind.

    The two write probes were missing until 2026-09-22, when the independent release review
    found that the one thing a sandboxed project is chiefly promised -- that a delegate changes
    only its own copy -- was the one thing this never tried. Reproduced: with the profile's
    single write fence replaced by a global allow, this returned without a Refusal and a process
    under that same profile then wrote into a directory standing in for the user's own files.
    The re-check the same day found the probes' own boundary -- they speak only for the paths
    they touch -- so the profile's write GRANTS are read too, before anything is started.
    """
    # A profile that cannot be read has no grants to object to, and says nothing either way:
    # the probes below settle it, because the write INSIDE cannot succeed without one. What is
    # found here joins the probes' own list rather than raising: SAFE-2 has ONE refusal, and a
    # second would be a new stop, which is the founder's decision and not a reviewer's.
    try:
        written_profile = profile.read_text()
    except OSError:
        written_profile = ""
    read_off_the_profile = [
        f"the profile grants writing outside the delegate's work area: {line}"
        for line in write_grants_beyond(written_profile, write_root)
    ]
    sentinel, link, written = outside / SENTINEL, write_root / ".routemark-probe-link", write_root / ".routemark-probe"
    probe_outside = outside / WRITE_PROBE

    def ran(*command: str) -> subprocess.CompletedProcess | None:
        try:
            return subprocess.run([SANDBOX_EXEC, "-f", str(profile), *command],
                                  cwd=write_root, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None

    def denied(*command: str) -> bool:
        tried = ran(*command)
        return tried is not None and tried.returncode != 0

    def write_denied(target: Path, *, through: Path | None = None) -> bool:
        """A write to `target` (or through a link to it) is refused, and left nothing behind.

        The file itself is asked, not only the exit code: a shell that failed for its own
        reasons and a fence that held look the same from the outside, and the direction that
        matters is never reporting "held" when something was in fact written.
        """
        where = through if through is not None else target
        before = target.read_bytes() if target.is_file() else None
        refused = denied("/bin/sh", "-c", 'printf breached > "$1"', "routemark-probe", str(where))
        after = target.read_bytes() if target.is_file() else None
        return refused and after == before

    try:
        sentinel.write_text("a file outside the sandbox, for Routemark's own check\n")
        _cleared(link).symlink_to(sentinel)
        _cleared(written)
        # Cleared BEFORE it is written to, like the other two: a link left at this name, pointing
        # somewhere the profile rightly allows, would otherwise make a sound sandbox look broken.
        _cleared(probe_outside)
        wrote = ran("/bin/sh", "-c", 'printf ok > "$1"', "routemark-probe", str(written))
        if not (wrote is not None and wrote.returncode == 0 and written.is_file() and written.read_text() == "ok"):
            # Nothing ran inside, so the probes below would say nothing either way.
            said = wrote.stderr.strip() if wrote is not None else ""
            failed = read_off_the_profile + ["a file could not be written inside the delegate's work area"
                                             + (f" (sandbox-exec said: {said})" if said else "")]
        else:
            sudo = ran("/bin/sh", "-c", "/usr/bin/sudo -n true")
            failed = read_off_the_profile + [words for held, words in (
                (denied("/bin/cat", str(sentinel)), "a file outside the work area could be read from inside"),
                (denied("/bin/sh", "-c", '/bin/cat "$1"', "routemark-probe", str(sentinel)),
                 "a file outside the work area could be read by a process started inside"),
                (denied("/bin/cat", str(link)),
                 "a file outside the work area could be read through a link planted inside"),
                (write_denied(probe_outside),
                 "a file could be written outside the delegate's work area"),
                (write_denied(sentinel, through=link),
                 "a file outside the work area could be written through a link planted inside"),
                # 126 is the shell saying it may not execute it; 127 that there is no sudo to execute.
                (sudo is not None and sudo.returncode in (126, 127), "`sudo` could be started from inside"),
            ) if not held]
    finally:
        for left in (sentinel, link, written, probe_outside):
            _cleared(left)
    return failed


def prepare(write_root: Path, outside: Path, *, executable: str | None = None, reach: dict | None = None,
            reads: Iterable[Path] = (), probed_by=None, because: str | None = None) -> Sandbox:
    """The sandbox for one attempt, checked on this machine before anything is started in it.

    `write_root`  the one place a sandboxed process may write. The caller's copy, or a check's
                  export, is a directory of its own inside it. Not the copy itself.
    `outside`     a directory of Routemark's own that is NOT inside the write root or any read
                  root: the profile and, while the check runs, the sentinel go here. A process
                  inside must never be able to rewrite the profile a later attempt starts under.
    `executable`  the harness, as the adapter's `look()` found it. None for a check.
    `reach`       the adapter's `inside_a_sandbox()` answer. None for a check, which needs none.
                  (An adapter answering None for a DELEGATE is the caller's to say: not here.)
    `reads`       more paths a sandboxed process may read, each one the user agreed to.
    `probed_by`   where SAFE-2's probes run, when not here: see `check_it_holds`.
    `because`     the one sentence SAFE-3's words gain when the project's own file says open and a floor
                  its organisation pinned raised the run (TEAM-5): which floor, and that the file does
                  not lower it. None otherwise, and the words are as they were.

    Raises `Refusal` SAFE-3 when there is no sandbox here and SAFE-2 when the check fails, having
    started nothing either time; `OSError` when a directory or link cannot be made.
    """
    if not available():
        raise safe_3(
            "This project is sandboxed, and Routemark has no sandbox it can use on this operating system "
            f"({platform.system() or 'unknown'}): today it has one on macOS only, through {SANDBOX_EXEC}. "
            + (f"{because} " if because else "")
            + "Nothing was started, because running the delegate outside a sandbox while the project says "
            "sandboxed would be a promise Routemark is not keeping.",
            # Whose decision opening the project is, never an order to its reader (as `delegate`'s stop for a
            # harness that cannot run sandboxed says it: the charter's list, the founder, 2026-10-07).
            # Under a raise the file does not lower the floor, so making the project open is not offered.
            "Work on this project from a Mac." + ("" if because else
            " Or the project can be made open: that changes the project's "
            "policy, so it is the user's own decision, in every mode a Controller works in. It is done by "
            f'setting containment = "open" in its {project.FILE}, and it means an open delegate can see what '
            "the user can see, their files and their network alike."),
        )
    write_root, outside, reach = Path(write_root).resolve(), Path(outside).resolve(), reach or {}
    home, tmp = _ours(write_root, HOME), _ours(write_root, TMP)
    for inside, real in reach.get("links", {}).items():
        _ours(home, Path(inside).parent, link=(Path(inside).name, str(real)))
    # The harness's executable FILE, not its directory: that directory can be anywhere on the PATH, the
    # user's home included, and everything in it would become readable without anyone being told.
    handed = [*([executable] if executable else []), *reach.get("login", []), *reach.get("settings", []), *reads]
    profile = outside / PROFILE
    profile.write_text(profile_text(write_root, [real for path in handed for real in _as_the_system_sees_it(path)],
                                    mark=MARK_PREFIX + secrets.token_hex(8),
                                    unreadable=[real for path in reach.get("unreadable", [])
                                                for real in _as_the_system_sees_it(path)]))
    check_it_holds(profile, write_root, outside, probed_by=probed_by)
    return Sandbox(profile=profile, write_root=write_root, home=home, tmp=tmp, adds=dict(reach.get("environment", {})))


# --- what the sandbox refused, as macOS recorded it (root cause 4, the founder, 2026-09-29) ---------
#
# Measured on macOS 27 first (docs/sandbox-measurements-2026-09-29.md), and built to what was measured:
# - the kernel reports each refusal, naming the process, its pid, the operation and its path or
#   address (`Sandbox: cat(82503) deny(1) file-read-data /Users/...`), but macOS does NOT keep those
#   reports: `log show` found none of them ten minutes later. Only a reader attached WHILE the
#   refusal happens (`log stream`) sees it. So a watch starts before the check and ends after it,
#   whether the check fails or not, and its reports are read, and kept, only when asked: which is
#   for every check and every attempt that started, since the founder's 2 A of 2026-10-08;
# - every sandbox on the machine is reported the same way (the system's own daemons, another
#   builder's tests), so the profile's default denial carries a mark of this sandbox's own and the
#   reader asks for that mark alone;
# - `log stream` is refused to a user who is not an administrator ("Must be admin", in its own
#   binary; not measured, as the only user here is one). Then, and whenever the record cannot be
#   read, that is SAID, and nothing else changes: a watch never stops anything.
#
# Facts only. Routemark names no cause (FIX-2, FIX-6): the reports are quoted as macOS wrote them.

LOG = "/usr/bin/log"
# Which refusals a watch keeps (the founder's 9 A, 2026-10-08; measured on fourteen Flutter cases,
# docs/reviews/launch-gate-2026-10-08/refusals-keep-rule.md, which also says where the rule fails):
# - a sandboxed program is refused harmless things from its first second, and a run that passes is
#   refused nearly what a run that fails is; the refusal that explained each real failure was the
#   only one of its KIND (macOS's own word for the operation) and came late. So every kind is shown
#   before any kind is shown twice, and a watch keeps the latest, a check's as a delegate's;
# - the reports not kept are counted, by kind: one refusal alone was 2,749 of a passing run's 3,185;
# - a watch runs for as long as a delegate does, so what it holds is bounded whatever is reported
#   to it: `REFUSALS_KEPT` lines, and `KINDS_COUNTED` kinds counted by name.
# The rule sees the process, the kind, the target, the count and the order, and nothing else: no
# pattern, no list of names, no cause (FIX-2).
REFUSALS_KEPT = 10  # lines a watch holds, a check's and a delegate's alike; every other report is counted
KINDS_COUNTED = 20  # kinds a watch counts by name, the first reported; reports of any other kind are one count
_OPENING_SECONDS = 10.0  # for Routemark's own test refusal to show before anything starts
_CLOSING_SECONDS = 5.0  # for the closing one, which shows that every earlier report has arrived
# A report in its parts: the process, its pid, the kind, the target. The process is the SHORTEST
# that fits, so the kind is read from the FIRST `(digits) deny(digits)` in the line: the target is
# a path a delegate can name, and taken from the last, a file called `x(1) deny(1) made-up y` set
# the kind of its own refusal.
_A_REFUSAL = re.compile(r"^(?:(\d+) duplicate reports? for )?Sandbox: (.+?)\((\d+)\) deny\(\d+\) (\S+)(?: (.*))?$")
_PLAIN_PATH = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
# How `log stream` is started: never on its own, which in a session of its own ran for good once the
# process that started it died without its `finally` (SIGKILL, a SIGTERM to `judge`, which has no
# handler, a closed terminal). The shell starts the command it is given, and a second shell that
# waits to read the standard input only the starting process holds the other end of. When that
# end closes -- `Watch._stop` closes it, and the kernel closes it however the starter ends -- the
# read returns and the stream is ended. The shell exits with the stream's own exit code, so a
# `log` that refuses to stream is still said as it was. SIGTERM, not SIGINT: a job started with
# `&` by a shell with no job control ignores SIGINT.
_LIFELINE = ('exec 3<&0 </dev/null; "$@" 3<&- & p=$!; '
             '(read -r _ <&3; kill -TERM "$p") >/dev/null 2>&1 & w=$!; exec 3<&-; '
             'wait "$p"; s=$?; kill "$w" 2>/dev/null; exit "$s"')


def _the_mark_of(profile: Path) -> str | None:
    """The mark in a profile Routemark wrote, read without following a link; None when there is not one."""
    try:
        held = os.open(profile, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(held).st_mode):
            return None
        text = os.read(held, 1 << 20).decode("utf-8", errors="replace")
    finally:
        os.close(held)
    found = _A_MARK.findall(text)
    return found[0] if len(found) == 1 else None


class _Kept:
    """What a watch holds of the refusals reported to it, taken one report at a time.

    Every kind of refusal is shown before any kind is shown twice. A refusal not held is always
    taken, and one reported again goes to the end with its count raised: the latest are kept. Then,
    holding more than `REFUSALS_KEPT`, it lets go the oldest line of the kind it holds most lines
    of (kinds that tie: the one whose newest line is oldest). Every report is counted under its
    kind, kept or not, for the first `KINDS_COUNTED` kinds; the reports of any other kind are one
    count. So what is held never grows past those two numbers, however long the watch runs. A
    refusal let go and reported again is a new line, counting from there, and what it counted
    before stays among the reports not kept.

    A line is one process doing one kind of thing to one target, whatever its pid, which is the pid
    that was reported when the line was taken. Everything is redacted as it is taken.
    """

    def __init__(self):
        self._lines: dict[tuple[str, str, str], dict] = {}  # in the order each was last reported
        self._by_kind: dict[str, int] = {}
        self._of_other_kinds = 0

    @property
    def reports(self) -> int:
        """Every report taken so far, kept or not."""
        return sum(self._by_kind.values()) + self._of_other_kinds

    def take(self, process: str, pid: int, operation: str, target: str, times: int) -> None:
        from . import credentials

        key = (process, operation, target)
        line = self._lines.pop(key, None)
        if line is None:
            line = {"process": credentials.redact(process), "pid": pid, "operation": credentials.redact(operation),
                    "target": credentials.redact(target), "times": 0}
        line["times"] += times
        self._lines[key] = line  # the latest now
        kind = line["operation"]
        if kind in self._by_kind or len(self._by_kind) < KINDS_COUNTED:
            self._by_kind[kind] = self._by_kind.get(kind, 0) + times
        else:
            self._of_other_kinds += times
        while len(self._lines) > REFUSALS_KEPT:
            del self._lines[self._the_one_to_let_go()]

    def _the_one_to_let_go(self) -> tuple[str, str, str]:
        held: dict[str, list] = {}  # each kind's lines, oldest first
        for key, line in self._lines.items():
            held.setdefault(line["operation"], []).append(key)
        most = max(len(keys) for keys in held.values())
        place = {key: n for n, key in enumerate(self._lines)}
        return min((keys for keys in held.values() if len(keys) == most), key=lambda keys: place[keys[-1]])[0]

    def told(self) -> dict:
        """`recorded`, `not_kept` and `by_kind`, and `of_other_kinds` when there were any: see `Watch.ended`."""
        recorded = [dict(line) for line in self._lines.values()]
        told = {"recorded": recorded, "not_kept": self.reports - sum(line["times"] for line in recorded),
                "by_kind": dict(self._by_kind)}
        if self._of_other_kinds:
            told["of_other_kinds"] = self._of_other_kinds
        return told


class Watch:
    """macOS's own record of what one sandbox refused, read while something runs in it.

    Made by `watching`, before the process is started; `ended` after it has ended, always, which
    stops the reader. The reader is `log stream`, asked for this sandbox's mark alone. It is shown
    to be attached before anything starts: Routemark's own test refusal (a read of the profile,
    which nothing inside may read) must appear in it first. And when the record is read, a second
    test refusal must appear too, so that every report made before it has arrived. What is kept is
    bounded and redacted as it is read, by the one rule (`_Kept`), for a check and a delegate alike.
    """

    def __init__(self, fence: Sandbox):
        self._fence = fence
        self._profile = os.path.realpath(fence.profile)
        self._changed = threading.Condition()
        self._kept = _Kept()
        self._marks = 0
        self._said: list[str] = []  # the first lines `log` wrote that were not a report
        self._why_not: str | None = None
        self._stream: subprocess.Popen | None = None
        self._reader: threading.Thread | None = None
        self._over = False
        mark = _the_mark_of(fence.profile)
        if mark is None:
            self._why_not = "the sandbox's profile carries no mark to find its refusals by"
            return
        try:
            # Through `_LIFELINE`, whose standard input is a pipe only this process writes to: the
            # stream ends when that pipe closes, which happens however this process ends.
            self._stream = subprocess.Popen(
                ["/bin/sh", "-c", _LIFELINE, "sh", LOG, "stream", "--style", "ndjson", "--predicate",
                 f'sender == "Sandbox" AND eventMessage CONTAINS "{mark}"'],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                env=dict(_PLAIN_PATH), start_new_session=True)
        except OSError as error:
            self._why_not = f"{LOG} could not be started ({error})"
            return
        # One reader drains the pipe, and nothing else reads it.
        self._reader = threading.Thread(target=self._drain, daemon=True)
        self._reader.start()
        if not self._shown_after(0, _OPENING_SECONDS):
            self._why_not = self._not_shown(_OPENING_SECONDS)

    def _drain(self) -> None:
        for raw in self._stream.stdout:
            line = raw.decode("utf-8", errors="replace").strip()
            try:
                event = json.loads(line) if line.startswith("{") else None
            except ValueError:
                event = None
            message = event.get("eventMessage") if isinstance(event, dict) else None
            found = _A_REFUSAL.match(message.split("\n", 1)[0]) if isinstance(message, str) else None
            with self._changed:
                if found is None:
                    if event is None and line and len(self._said) < 3:
                        self._said.append(line[:200])
                    continue
                duplicates, process, pid, operation, target = found.groups()
                if (target or "") == self._profile and operation.startswith("file-read"):
                    self._marks += 0 if duplicates else 1
                    self._changed.notify_all()
                    continue
                self._kept.take(process, int(pid), operation, target or "", int(duplicates) if duplicates else 1)
        with self._changed:
            self._changed.notify_all()

    def _shown_after(self, marks: int, seconds: float) -> bool:
        """Routemark's own test refusal made, again every second, until the record shows one beyond `marks`."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                subprocess.run(self._fence.argv(["/bin/cat", self._profile]), cwd=self._fence.write_root,
                               env=dict(_PLAIN_PATH), stdin=subprocess.DEVNULL, capture_output=True,
                               timeout=max(1.0, deadline - time.monotonic()))
            except (OSError, subprocess.TimeoutExpired):
                pass
            with self._changed:
                self._changed.wait_for(lambda: self._marks > marks or not self._reader.is_alive(),
                                       timeout=max(0.0, min(1.0, deadline - time.monotonic())))
                if self._marks > marks:
                    return True
                if not self._reader.is_alive():
                    return False
        return False

    def _not_shown(self, seconds: float) -> str:
        if self._stream is not None and self._stream.poll() is not None:
            said = " / ".join(self._said) or "nothing"
            return f"{LOG} stream ended, exit {self._stream.returncode}, and said: {said}"
        return f"Routemark's own test refusal did not appear in macOS's record within {seconds:g} seconds"

    def ended(self, *, read: bool) -> dict | None:
        """What the record showed, when `read`; None otherwise. The reader is stopped either way.

        `{"recorded": [{"process", "pid", "operation", "target", "times"}, ...], "not_kept": n,
        "by_kind": {kind: n, ...}}`: the lines kept, in the order each was last reported; how many
        reports are not on a kept line; and every report, kept or not, counted under its kind. With
        `"of_other_kinds": n` when more than `KINDS_COUNTED` kinds were reported, and `"incomplete"`
        when the closing test refusal never showed. Or `{"could_not_read": why}`.

        A record written before 0.1.0b25 has no `by_kind`, and a delegate's has `"the_last": True`,
        when the last ten were kept and the `n` not kept all came before them (`refusals_said`).
        """
        from . import credentials

        try:
            if not read or self._over:
                return None
            if self._why_not is not None:
                return {"could_not_read": credentials.redact(self._why_not)}
            with self._changed:
                marks = self._marks
            whole = self._shown_after(marks, _CLOSING_SECONDS)
            with self._changed:
                refused = self._kept.told()
            if not whole:
                refused["incomplete"] = credentials.redact(self._not_shown(_CLOSING_SECONDS))
            return refused
        finally:
            self._stop()

    def _stop(self) -> None:
        self._over = True
        if self._stream is None or self._stream.stdout.closed:
            return
        with contextlib.suppress(OSError):
            self._stream.stdin.close()  # the lifeline: the stream is ended by `_LIFELINE`
        try:
            self._stream.wait(timeout=5)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(OSError):
                os.killpg(self._stream.pid, signal.SIGKILL)  # its own session: the shells and the stream
            self._stream.wait(timeout=5)
        if self._reader is not None:
            self._reader.join(timeout=5)
        self._stream.stdout.close()

    def reader_ended(self) -> bool:
        """Whether nothing of this watch is still running."""
        return (self._stream is None or self._stream.poll() is not None) and not (
            self._reader is not None and self._reader.is_alive())


def watching(fence: Sandbox) -> Watch:
    """Start reading what `fence` refuses, before anything is started in it. Never raises for the record.

    For a check (`judge._run_check`), and for a delegate's harness (`delegate._carry_out`): the
    caller makes the watch before it starts the process and calls `ended(read=...)` after it has
    ended, however it ended. Both read it for every one they started (the founder's 2 A,
    2026-10-08); `read=False` is for a process that never started, and for the way out after a
    read. A sandbox whose record cannot be read is SAID to be one (`refusals_said`).
    """
    return Watch(fence)


# The words for what a watch found are here and nowhere else: a line for each refusal kept
# (`refusals_said`), for a check or an attempt that FAILED and for `routemark progress`; and one
# line, the count by kind (`refusals_in_one_line`), for one that did not fail. Facts either way:
# Routemark names no cause. Kinds are listed fewest first, since the rare ones are the ones that
# matter (the founder was told, 2026-10-08).


def _counted(by_kind: Mapping, of_other_kinds: int, named: int) -> str:
    """`18 file-read-data, 18 sysctl-write, 58 file-read-metadata`: fewest first, and by name where two tie.

    `named` is how many kinds the record counts by name, said when some reports were of a kind past them.
    """
    from . import progress

    said = [f"{count} {progress._as_data(kind, 80)}"
            for kind, count in sorted(by_kind.items(), key=lambda one: (one[1], one[0]))]
    if of_other_kinds:
        said.append(f"and {of_other_kinds} of other kinds (only the first {named} kinds reported are counted by name)")
    return ", ".join(said)


def _the_counts(refused: Mapping) -> tuple[dict[str, int], int] | None:
    """A record's count of every report under its kind, and its one count for the kinds past those.

    None for a record with no such count (0.1.0b24 and earlier), and for one whose counts are not
    whole numbers above zero: a record is a file on a disk.
    """
    by_kind, other = refused.get("by_kind"), refused.get("of_other_kinds", 0)
    if not isinstance(by_kind, Mapping) or type(other) is not int or other < 0:
        return None
    if not all(type(count) is int and count > 0 for count in by_kind.values()):
        return None
    return {str(kind): count for kind, count in by_kind.items()}, other


def _the_lines(refused: Mapping) -> list[Mapping]:
    """The lines a record kept, as far as they have a line's shape."""
    kept = refused.get("recorded")
    return [one for one in kept if isinstance(one, Mapping)] if isinstance(kept, list) else []


def _the_rest(refused: Mapping, not_kept) -> str:
    """The one line for the reports not on a kept line: how many, and of which kinds.

    The kinds are what the count by kind leaves once the kept lines are taken from it, and are said
    only when they account for exactly the number the record gives. A delegate's record written
    before 0.1.0b25 kept the last ten, and its rest all came before them.
    """
    if refused.get("the_last"):
        return f"  and {not_kept} earlier ones not kept"
    counts = _the_counts(refused)
    if counts is not None:
        left, other = counts
        named = len(left)
        for one in _the_lines(refused):
            kind, times = one.get("operation"), one.get("times")
            if type(times) is not int:
                continue
            if isinstance(kind, str) and kind in left:
                left[kind] -= times
            else:
                other -= times
        left = {kind: count for kind, count in left.items() if count}
        if min([*left.values(), other]) >= 0 and sum(left.values()) + other == not_kept:
            return f"  and {not_kept} more not kept: {_counted(left, other, named)}"
    return f"  and {not_kept} more not kept"


def refusals_said(refused: Mapping) -> list[str]:
    """What `Watch.ended` found, a line for each refusal kept. Facts: Routemark names no cause.

    Said under a check and beside an attempt that FAILED, and by `routemark progress` for any. A
    record written before 0.1.0b25 is said as it was then.
    """
    from . import progress

    if "could_not_read" in refused:
        return ["What the sandbox refused could not be read from macOS's own record: "
                + progress._as_data(str(refused["could_not_read"]), 240) + "."]
    recorded, not_kept = _the_lines(refused), refused.get("not_kept") or 0
    said = (["macOS recorded these refusals by the sandbox while it ran, as it wrote them (facts; Routemark "
             "names no cause):"]
            + ["  " + progress._as_data(f"{one.get('process')} ({one.get('pid')}) {one.get('operation')} "
                                        f"{one.get('target')}", 240)
               + (f" ({one.get('times')} times)" if isinstance(one.get("times"), int) and one["times"] > 1 else "")
               for one in recorded]
            + ([_the_rest(refused, not_kept)] if not_kept else [])
            if recorded else ["macOS recorded no refusal by the sandbox while it ran."])
    if refused.get("incomplete"):
        said.append(_may_be_missing(refused))
    return said


def _may_be_missing(refused: Mapping) -> str:
    from . import progress

    return "macOS's record may be missing some: " + progress._as_data(str(refused["incomplete"]), 240) + "."


def refusals_in_one_line(refused: Mapping, run_id: str | None = None) -> list[str]:
    """What `Watch.ended` found for a check or an attempt that did NOT fail: one line, the count by kind.

    With `run_id`, the line ends on the command that shows the lines kept: `routemark progress`
    shows them for a run, and for each check of its judgement. `routemark checks` has no run, and
    gives none. A record that could not be read, one with no refusal in it, and one written before
    the count by kind have no such line, and are said as `refusals_said` says them.
    """
    counts = _the_counts(refused)
    if "could_not_read" in refused or counts is None or not sum(counts[0].values()) + counts[1]:
        return refusals_said(refused)
    (by_kind, other), kept = counts, len(_the_lines(refused))
    total = sum(by_kind.values()) + other
    line = (f"macOS recorded {total} refusal{'' if total == 1 else 's'} by the sandbox while it ran (facts; Routemark "
            f"names no cause): {_counted(by_kind, other, len(by_kind))}.")
    if refused.get("incomplete"):
        line += " " + _may_be_missing(refused)
    if run_id and kept:
        # "the ten kept" are his words, for a watch that held its ten; one that held fewer says how many.
        line += f" To see the {'ten' if kept == 10 else kept} kept: `routemark progress --run {run_id}`."
    return [line]


def under_the_home(path_value: str | None) -> list[str]:
    """The entries of a PATH that are under the user's real home, in order, each once. A fact, redacted.

    Inside the sandbox the home is not readable unless the project lists a folder of it as
    `readable`, and a check's PATH is the caller's: a tool found there first runs or fails however
    it does (the trial's `node` died with `Segmentation fault: 11` and nothing else).
    """
    from . import credentials

    home = os.path.normpath(pwd.getpwuid(os.getuid()).pw_dir)
    found: list[str] = []
    for entry in (path_value or "").split(os.pathsep):
        normal = os.path.normpath(entry) if os.path.isabs(entry) else ""
        if normal and (normal == home or normal.startswith(home + os.sep)) and entry not in found:
            found.append(entry)
    return [credentials.redact(entry) for entry in found]


# --- what is SAID (charter principle 3) -------------------------------------------------------------
#
# The ONE place the words are held, beside the profile they describe: `routemark project add` says
# them when a project is set to sandboxed, and `routemark delegate` says the short form when a
# sandboxed delegation starts. Change the profile and these change with it. Every sentence is one
# the founder said must be SAID (the 1b sitting, questions 1 and 4; his five answers after the
# launch measurements, 2026-09-21), in a user's words and not the profile's.


def _named(paths: Iterable) -> str:
    from . import credentials  # a path is text from outside: through the remover before it is said (SAFE-4)

    return ", ".join(credentials.redact(str(path)) for path in paths)


def _its_own_files(reach: Mapping) -> list:
    return [*reach.get("login", []), *reach.get("settings", [])]


# Said when a harness's adapter names a file in its settings that the profile denies (`unreadable`).
SERVICE_FILE_SAID = ("The harness's own settings are readable but its background service's file is not: a delegate "
                     "cannot reach the service that runs with your full access.")


def what_is_said(harnesses: Mapping[str, Mapping | None], *, readable: Iterable[str] = (),
                 starting: str | None = None) -> list[str]:
    """What a sandboxed project does and does not cover, as lines to say. Paths only, never a value.

    `harnesses` is each harness on this machine with its adapter's `inside_a_sandbox()` answer, or
    None where the adapter has none. `readable` is the project's own list of what may also be read.
    `starting` names the harness a delegation is about to go to: the answer is then ONE line, the
    short form, because it is said before every sandboxed delegation and the Controller reads it.
    """
    readable = list(readable)
    if starting is not None:
        own = _its_own_files(harnesses.get(starting) or {})
        # "login and" only when a login is granted: an adapter may grant none (ROU-181). "Files (its settings,
        # its code)": an adapter's grants are its code as well as its settings (the Pi sheet's item 9).
        theirs = "login and files" if (harnesses.get(starting) or {}).get("login") else "files"
        return [
            f"Sandboxed: {starting} can change only its copy. The internet, this machine's localhost and the "
            "services macOS itself offers to every program stay open, so the copy's contents can still leave this "
            "machine, and a token in your environment or in the project is not covered. It can read the "
            f"harness's own {theirs} (its settings, its code) at {_named(own)}"
            + (f", and what this project lists as readable ({_named(readable)}; Routemark's fence only, the "
               "harness's own rule about outside paths still applies to the delegate's tools)" if readable else "")
            # True for each harness by its own answer: what of the user's own setup it is given (a skills
            # folder, say) is among the files this line names, and nothing else of theirs is (item 9).
            + ", and nothing else of yours. It cannot listen on a port. It runs in a private home, so your global "
            "instructions and skills reach it only where they are in the files named above, and a login that "
            "renews its own token cannot save the new one from inside."
            + (f" {SERVICE_FILE_SAID}" if (harnesses.get(starting) or {}).get("unreadable") else "")]

    can, cannot = [], []
    for name, reach in harnesses.items():
        (can if reach else cannot).append(f"{name}: {_named(_its_own_files(reach))}" if reach else name)
    return [
        "This project is sandboxed. A delegate, and this project's checks, run inside macOS's sandbox, and "
        "Routemark checks that the sandbox holds on this machine before each piece of work starts; on another "
        "operating system a sandboxed project is refused when work starts (SAFE-3). Plainly:",
        "- The delegate can change only its own private copy, and a private home and temporary folder Routemark "
        "makes beside it. It cannot write anywhere else and it cannot read your files: your deployment logins "
        "are out of its reach, so it has nothing to deploy with.",
        "- The internet is open, so the contents of the copy can still leave this machine. A token in your "
        "environment, or in the project itself, is not covered by the sandbox.",
        "- It CAN read the harness's own files (its settings, its code), and for some harnesses its login, "
        "because the harness needs them to start and to call a provider. Routemark never opens them. "
        + ("On this machine: " + "; ".join(can) + "." if can else
           "Which files those are is said when a delegation starts, for the harness it goes to.")
        + (f" Not able to run sandboxed yet: {', '.join(cannot)}." if cannot else "")
        + (f" {SERVICE_FILE_SAID}" if any((reach or {}).get("unreadable") for reach in harnesses.values()) else ""),
        "- It can reach whatever is listening on this machine's localhost. The services macOS itself offers to "
        "every program stay reachable too: Routemark closes the clipboard and does not claim the rest.",
        "- It cannot run a server or listen on a port, and a check that starts one fails inside the sandbox.",
        "- Some of macOS's own tools ignore the private temporary folder and ask for the system's per-user "
        "one, which the sandbox does not grant. `mktemp -d` fails there, and `python3` and `git` can print a "
        "line saying they `couldn't create cache file ... xcrun_db`. That line comes from the sandbox, not "
        "the delegate. Keep temporary files inside the copy, and do not write a check that compares stderr "
        "exactly.",
        "- The harness runs in a private home, so your global instructions and skills reach it only where they "
        "are among the harness's own files above, and a login that renews its own token cannot save the new one "
        "from inside.",
        "- Tools kept under your home (uv, node, pyenv, nvm, cargo) cannot be read, by the delegate or by "
        f"the checks, until their folder is on the `readable` list in the project's {project.FILE}: read "
        "only, never write. What that means in practice, measured: such a tool still runs if it is a plain "
        "program, but anything it keeps under your home is denied to it, and a tool reached through a link "
        'does not start at all ("Operation not permitted"). A command that names a tool by its bare name '
        "can quietly find a different copy of it in a system folder instead of yours. A delegate that "
        "needed one is told to say exactly what; a check that needed one fails the same way."
        + (f" Readable now: {_named(readable)}." if readable else ""),
        "- The `readable` list opens Routemark's fence only. A harness that keeps its own rule about paths "
        "outside the project still refuses its delegate a read "
        "there, unattended, until the user allows that folder in the harness's own settings, by the absolute "
        "path (the harness's skill names the rule). Routemark's checks are not under that rule and read a `readable` folder as soon as it is listed.",
    ]
