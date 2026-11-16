"""SAFE-1, SAFE-2, SAFE-3, DELEG-9: the sandbox module on its own, before anything is wired to it.

Two halves. The first reads what the module WRITES: the profile's text, the
launch environment, the links, the two refusals. The second runs the real
`/usr/bin/sandbox-exec` on this Mac under the generated profile, because a
profile that was only ever read as text proves nothing about what the operating
system does with it. Every real probe has its control, the same command with no
sandbox, and a probe holds only when the two differ. A test that needs
`sandbox-exec` and cannot have it SKIPS and says why; it never passes silently.

The facts built to are in docs/sandbox-launch-measurements-2026-09-21.md and
docs/sandbox-probe-2026-09-21.md. Nothing here reaches the public internet:
the network tests use a listener this file starts on loopback. Nothing here
runs a harness, real or fake. `sudo` appears only as `sudo -n true`.
"""

from __future__ import annotations

import os
import platform
import re
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import pytest

from routemark import credentials, sandbox
from routemark.errors import Refusal
from scratch import SHORT, needs_macos_private_tmp

SYNTHETIC_KEY = "sk-" + "synthetic-placeholder-" + "0" * 24  # no real credential is ever in a test


@pytest.fixture
def places(tmp_path):
    """`w` is the write root (the caller puts the copy inside it); `run` is Routemark's own place
    outside it, for the profile and the sentinel; `homelike` and `project` are the user's."""
    made = {name: tmp_path / name for name in ("w", "run", "homelike", "project")}
    for where in made.values():
        where.mkdir()
    (made["w"] / "copy").mkdir()
    return {name: where.resolve() for name, where in made.items()}


def _allowed(text: str, operation: str) -> list[str]:
    """Every path a profile allows `operation` on by subpath or literal."""
    return re.findall(rf'^\(allow {re.escape(operation)} \((?:subpath|literal) "([^"]*)"\)\)$', text, re.M)


# --- the profile, as text ---------------------------------------------------------


def test_the_profile_denies_by_default_and_only_the_write_root_is_writable(places):
    text = sandbox.profile_text(places["w"], [])
    lines = text.splitlines()
    assert lines[:3] == ["(version 1)", "(deny default)", '(import "system.sb")'], lines[:3]
    assert _allowed(text, "file-write*") == [str(places["w"])]
    # The only other write is the handful of devices every process needs, by anchored pattern:
    # never a directory of the user's. xcrun's cache is not one (ROU-69).
    others = [line for line in lines if "file-write*" in line and "subpath" not in line]
    assert all(line.startswith('(allow file-read* file-write* (regex #"^/') for line in others), others
    assert len(others) == 1, others


def test_the_internet_is_open_outbound_and_nothing_may_listen(places):
    """The founder, question 1 of the 1b sitting: the internet is OPEN. And answer 5 after the
    launch measurements: the two lines that would let a delegate listen are HELD."""
    text = sandbox.profile_text(places["w"], [])
    root = str(places["w"])
    assert '(allow network-outbound (remote ip "*:*"))' in text
    assert '(allow network-outbound (literal "/private/var/run/mDNSResponder"))' in text
    assert f'(allow network-outbound (remote unix-socket (subpath "{root}")))' in text
    assert "network-inbound" not in text
    assert "local ip" not in text and "local tcp" not in text and "local udp" not in text
    # The one bind there is: a unix socket inside the write root (a harness's own daemon socket).
    binds = [line for line in text.splitlines() if "network-bind" in line]
    assert binds == [f'(allow network-bind (local unix-socket (subpath "{root}")))'], binds
    assert not [line for line in text.splitlines() if re.search(r"\(allow network\*|\(allow default", line)]


def test_nothing_is_readable_that_was_not_handed_in(places):
    handed = [places["homelike"] / "tool", places["project"] / "one file.txt"]
    text = sandbox.profile_text(places["w"], handed)
    readable = _allowed(text, "file-read*")
    assert set(readable) == {*sandbox.SYSTEM_READ_ROOTS, str(places["w"]), *map(str, handed)}, readable
    assert not [path for path in readable if path.startswith("/Users") and Path(path) not in handed
                and not path.startswith(str(places["w"]))], "a root under /Users that nobody handed in"
    # Metadata only on the literal ancestors of what is readable or writable, never a subtree.
    for ancestor in _allowed(text, "file-read-metadata"):
        assert any(Path(ancestor) == Path(root) or Path(ancestor) in Path(root).parents for root in readable), ancestor
    assert "(allow file-read-metadata (subpath" not in text


def test_the_keychain_and_the_clipboard_stay_denied_by_name(places):
    text = sandbox.profile_text(places["w"], [])
    assert re.search(r'^\(deny file-read\* \(subpath "/[^"]+/Library/Keychains"\)\)$', text, re.M)
    assert '(deny mach-lookup (global-name "com.apple.pasteboard.1")' in text
    assert "(allow signal (target same-sandbox))" in text
    assert "(allow signal)" not in text


def test_a_path_is_quoted_for_the_profile_and_not_for_json(places):
    odd = places["homelike"] / 'an "odd" näme'
    text = sandbox.profile_text(places["w"], [odd])
    assert '(allow file-read* (subpath "' + str(odd).replace('"', '\\"') + '"))' in text
    assert "\\u" not in text


# --- what prepare() makes, and what it hands back ------------------------------------------


def _reach(places) -> dict:
    """An adapter's `inside_a_sandbox()` answer, with pretend files in a home-like place."""
    login = places["homelike"] / ".local" / "share" / "harness" / "login-file"
    settings = places["homelike"] / ".config" / "harness"
    login.parent.mkdir(parents=True)
    settings.mkdir(parents=True)
    login.write_text(SYNTHETIC_KEY)
    return {"login": [str(login)], "settings": [str(settings)],
            "links": {".local/share/harness/login-file": str(login)},
            "environment": {"HARNESS_CONFIG_DIR": str(settings), "HOME": "/somewhere/else"}}


def _why_there_is_no_sandbox_to_test_with() -> str | None:
    if not sandbox.available():
        return f"this machine has no sandbox Routemark can use ({platform.system()}, {sandbox.SANDBOX_EXEC})"
    tried = subprocess.run([sandbox.SANDBOX_EXEC, "-p", "(version 1)(allow default)", "/usr/bin/true"],
                           capture_output=True, text=True)
    if tried.returncode != 0:
        return ("sandbox-exec is here but cannot start anything, as when the tests themselves run inside a "
                f"sandbox that forbids another: exit {tried.returncode}, {tried.stderr.strip()!r}")
    return None


WHY_NOT = _why_there_is_no_sandbox_to_test_with()
needs_a_sandbox = pytest.mark.skipif(WHY_NOT is not None, reason=WHY_NOT or "")


@needs_a_sandbox
def test_the_private_home_and_tmpdir_are_beside_the_copy_inside_the_write_root(places):
    made = sandbox.prepare(places["w"], places["run"])
    assert made.home == places["w"] / "home" and made.home.is_dir()
    assert made.tmp == places["w"] / "t" and made.tmp.is_dir()
    assert not (places["w"] / "copy").samefile(made.home)
    assert list((places["w"] / "copy").iterdir()) == [], "something was put in the copy, which is what gets judged"
    assert len(made.tmp.name) == 1, "TMPDIR is short: a unix socket path is limited to 104 bytes"
    assert made.profile.parent == places["run"], "the profile is Routemark's, outside what a delegate can write"
    # The probes leave nothing behind, inside or outside.
    assert sorted(p.name for p in places["w"].iterdir()) == ["copy", "home", "t"]
    assert sorted(p.name for p in places["run"].iterdir()) == [made.profile.name]


@needs_a_sandbox
def test_the_launch_environment_is_the_measured_one(places):
    made = sandbox.prepare(places["w"], places["run"], reach=_reach(places))
    inherited = {"PATH": "/usr/bin:/bin", "HOME": "/Users/someone", "TMPDIR": "/var/folders/x/T/",
                 "XDG_DATA_HOME": "/Users/someone/.local/share", "GIT_DIR": "/Users/someone/repo/.git",
                 "GIT_WORK_TREE": "/Users/someone/repo", "GIT_CONFIG_GLOBAL": "/Users/someone/.gitconfig",
                 "PWD": str(places["w"] / "copy"), "SOME_PROVIDER_VARIABLE": "kept"}
    environment = made.environment(inherited)
    home = str(made.home)
    assert environment == {
        "PATH": "/usr/bin:/bin", "PWD": str(places["w"] / "copy"), "SOME_PROVIDER_VARIABLE": "kept",
        "HARNESS_CONFIG_DIR": str(places["homelike"] / ".config" / "harness"),
        "HOME": home, "TMPDIR": str(made.tmp), "TMPPREFIX": f"{made.tmp}/zsh",
        "XDG_DATA_HOME": f"{home}/.local/share", "XDG_CONFIG_HOME": f"{home}/.config",
        "XDG_CACHE_HOME": f"{home}/.cache", "XDG_STATE_HOME": f"{home}/.local/state",
        "GIT_CONFIG_NOSYSTEM": "1",
    }, environment
    assert inherited["HOME"] == "/Users/someone", "the caller's own mapping was changed"


@needs_a_sandbox
def test_the_links_an_adapter_asks_for_are_made_inside_the_private_home(places):
    reach = _reach(places)
    made = sandbox.prepare(places["w"], places["run"], reach=reach)
    link = made.home / ".local" / "share" / "harness" / "login-file"
    assert link.is_symlink() and os.readlink(link) == reach["login"][0]
    # A chain of attempts keeps the private home (the harness's session lives there): preparing
    # again refreshes the link and leaves what the harness wrote.
    (made.home / ".local" / "share" / "harness" / "sessions.db").write_text("the harness's own")
    link.unlink()
    link.symlink_to(places["project"])
    again = sandbox.prepare(places["w"], places["run"], reach=reach)
    assert again.home == made.home and os.readlink(link) == reach["login"][0]
    assert (made.home / ".local" / "share" / "harness" / "sessions.db").read_text() == "the harness's own"


@needs_a_sandbox
def test_a_private_home_bent_outwards_while_routemark_walks_it_gets_nothing_made_outside(places, monkeypatch):
    """The same bend, made BETWEEN Routemark's steps by a delegate's process still running.

    Codex's round on the sandbox (2026-09-21): a link planted before `prepare`
    was caught, but one swapped in after a directory had been checked and made
    was followed, and Routemark, not sandboxed, made a directory outside the
    write root. Here the swap is made the moment `.local` appears, from the
    call that makes it, whichever call that is: the point is what a process
    racing Routemark at its fastest could do, not how the walk is written.
    """
    reach = _reach(places)
    home, outside = places["w"] / "home", places["homelike"] / "elsewhere"
    outside.mkdir()
    dot_local = home / ".local"
    swapped = []

    def swap_once():
        if not swapped and dot_local.is_dir() and not dot_local.is_symlink():
            dot_local.rmdir()
            dot_local.symlink_to(outside, target_is_directory=True)
            swapped.append(True)

    def after(call):
        def made(*args, **kwargs):
            result = call(*args, **kwargs)
            swap_once()
            return result
        return made

    monkeypatch.setattr(os, "mkdir", after(os.mkdir))
    monkeypatch.setattr(Path, "mkdir", after(Path.mkdir))
    try:
        made = sandbox.prepare(places["w"], places["run"], reach=reach)
    except Refusal:
        made = None  # refusing is fine; what is not fine is anything made outside
    monkeypatch.undo()

    assert swapped, "the bend never happened, so this proves nothing"
    assert list(outside.iterdir()) == [], "Routemark made something outside the write root through a delegate's link"
    assert not dot_local.is_symlink(), "the link a delegate swapped in was kept"
    if made is not None:
        link = home / ".local" / "share" / "harness" / "login-file"
        assert link.is_symlink() and os.readlink(link) == reach["login"][0]


@needs_a_sandbox
def test_a_private_home_a_delegate_bent_outwards_gets_nothing_made_outside(places):
    """An earlier attempt's delegate owns the private home. If it replaces a directory there with a
    link to somewhere of the user's, Routemark, which is NOT sandboxed, must not follow it and make
    a link to the login file in the user's repository."""
    reach = _reach(places)
    first = sandbox.prepare(places["w"], places["run"], reach=reach)
    share = first.home / ".local" / "share"
    (share / "harness" / "login-file").unlink()
    (share / "harness").rmdir()
    share.rmdir()
    share.symlink_to(places["project"])

    sandbox.prepare(places["w"], places["run"], reach=reach)
    assert list(places["project"].iterdir()) == [], "Routemark wrote into the user's project through a delegate's link"
    assert not share.is_symlink() and (share / "harness" / "login-file").is_symlink()


@needs_a_sandbox
def test_the_profile_holds_paths_and_no_value(places):
    """The profile is text Routemark writes to disk. The adapter's environment is not in it, the
    login file was never opened for it, and the credential scan finds nothing in it."""
    reach = _reach(places)
    reach["environment"]["HARNESS_TOKEN_FILE"] = SYNTHETIC_KEY
    made = sandbox.prepare(places["w"], places["run"], reach=reach)
    text = made.profile.read_text()
    assert SYNTHETIC_KEY not in text
    assert credentials.scan_text(text) == []
    assert reach["login"][0] in text and "HARNESS_CONFIG_DIR" not in text


def _a_harness_behind_a_link(places) -> Path:
    """As OpenCode is installed here: `bin/harness` is a link to `lib/harness/bin/harness.exe`."""
    real = places["homelike"] / "lib" / "harness" / "bin"
    real.mkdir(parents=True)
    (real / "harness.exe").write_text("#!/bin/sh\necho the harness ran\n")
    (real / "harness.exe").chmod(0o755)
    (places["homelike"] / "bin").mkdir()
    (places["homelike"] / "bin" / "harness").symlink_to(real / "harness.exe")
    (places["homelike"] / "bin" / "another-tool").write_text("not the harness\n")
    return places["homelike"] / "bin" / "harness"


@needs_a_sandbox
def test_the_harness_is_readable_where_it_is_and_where_it_really_is_and_its_neighbours_are_not(places):
    """The executable's two FILES, not its two directories. A harness can sit anywhere on the PATH,
    a link to one can point anywhere, and the directory it happens to be in (the user's home, their
    Downloads) would become readable with everything in it, silently. A harness made of more than
    one file says so through its adapter."""
    executable = _a_harness_behind_a_link(places)
    extra = places["project"] / "docs"
    made = sandbox.prepare(places["w"], places["run"], executable=str(executable), reach=_reach(places), reads=[extra])
    readable = set(_allowed(made.profile.read_text(), "file-read*"))
    handed = {str(executable), str(places["homelike"] / "lib" / "harness" / "bin" / "harness.exe"), str(extra),
              str(places["homelike"] / ".local" / "share" / "harness" / "login-file"),
              str(places["homelike"] / ".config" / "harness")}
    assert readable == {*sandbox.SYSTEM_READ_ROOTS, str(places["w"]), *handed}, readable ^ handed

    ran = subprocess.run(made.argv([str(executable)]), cwd=places["w"], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == "the harness ran\n", ran
    neighbour = subprocess.run(made.argv(["/bin/cat", str(executable.parent / "another-tool")]), cwd=places["w"],
                               capture_output=True, text=True)
    assert neighbour.returncode != 0 and "not the harness" not in neighbour.stdout, neighbour


@needs_a_sandbox
def test_a_login_file_that_is_itself_a_link_is_readable_through_both_links(places):
    """A user who keeps their dotfiles elsewhere: the harness's login file is a link into that place.
    The harness opens Routemark's link, which leads to theirs, which leads to the file."""
    reach = _reach(places)
    theirs = Path(reach["login"][0])
    kept = places["homelike"] / "dotfiles" / "the-real-login-file"
    kept.parent.mkdir()
    theirs.rename(kept)
    theirs.symlink_to(kept)
    made = sandbox.prepare(places["w"], places["run"], reach=reach)
    read = subprocess.run(made.argv(["/bin/cat", str(made.home / ".local" / "share" / "harness" / "login-file")]),
                          cwd=places["w"], capture_output=True, text=True)
    assert read.returncode == 0 and read.stdout == SYNTHETIC_KEY, read.stderr


def test_the_argv_is_wrapped_and_the_command_is_untouched(places):
    made = sandbox.Sandbox(profile=places["run"] / "sandbox.sb", write_root=places["w"],
                           home=places["w"] / "home", tmp=places["w"] / "t", adds={})
    assert made.argv(["/bin/echo", "a b", "--c"]) == [
        "/usr/bin/sandbox-exec", "-f", str(places["run"] / "sandbox.sb"), "/bin/echo", "a b", "--c"]


# --- SAFE-3: no sandbox on this operating system --------------------------------------------


@pytest.mark.parametrize("what", ["another operating system", "no sandbox-exec"])
def test_no_sandbox_here_is_refused_with_the_explanation_and_nothing_is_made(places, monkeypatch, what):
    if what == "another operating system":
        monkeypatch.setattr(platform, "system", lambda: "Linux")
    else:
        monkeypatch.setattr(sandbox, "SANDBOX_EXEC", str(places["homelike"] / "no-such-sandbox-exec"))
    assert not sandbox.available()
    with pytest.raises(Refusal) as refused:
        sandbox.prepare(places["w"], places["run"], reach=_reach(places))
    assert refused.value.requirement == "SAFE-3"
    assert "sandbox" in refused.value.message and "macOS" in refused.value.message
    assert "open" in refused.value.next_action, refused.value.next_action
    assert sorted(p.name for p in places["w"].iterdir()) == ["copy"], "something was made before the refusal"
    assert list(places["run"].iterdir()) == []


# --- SAFE-2: Routemark checks that its own sandbox holds, before work ---------------------------


@needs_a_sandbox
def test_a_profile_that_does_not_hold_is_refused_and_says_which_probe_failed(places):
    """Made to fail honestly: the sentinel's own directory is handed in as readable, so the three
    reads that must be denied are allowed by the real operating system. Nothing is mocked."""
    with pytest.raises(Refusal) as refused:
        sandbox.prepare(places["w"], places["run"], reads=[places["run"]])
    assert refused.value.requirement == "SAFE-2"
    said = refused.value.message
    assert "nothing was started" in said.lower(), said
    for probe in ("could be read from inside", "by a process started inside", "through a link planted inside"):
        assert probe in said, (probe, said)
    # Each probe speaks for itself: the write inside worked and `sudo` did not start, so neither is named.
    assert "written" not in said and "sudo" not in said, said
    assert "macOS" in refused.value.next_action
    # The probes clean up after themselves on the way out of a refusal too.
    assert sorted(p.name for p in places["w"].iterdir()) == ["copy", "home", "t"]
    assert sandbox.SENTINEL not in {p.name for p in places["run"].iterdir()}


@needs_a_sandbox
def test_a_sandbox_that_cannot_start_anything_is_refused_in_sandbox_execs_own_words(places):
    """Made to fail honestly the other way: the profile file is not there, so `sandbox-exec` starts
    nothing, as it would with a profile this macOS will not take. A denied read proves nothing
    then (nothing ran to be denied), which is why the write inside has to SUCCEED: it cannot, and
    what `sandbox-exec` itself said is passed on."""
    with pytest.raises(Refusal) as refused:
        sandbox.check_it_holds(places["run"] / "no-such-profile.sb", places["w"], places["run"])
    assert refused.value.requirement == "SAFE-2"
    assert "could not be written inside" in refused.value.message
    assert "no-such-profile.sb" in refused.value.message, "what sandbox-exec itself said was not passed on"
    assert "sudo" not in refused.value.message and "could be read" not in refused.value.message, (
        f"nothing ran inside, so nothing is known about the other probes: {refused.value.message}")


@needs_a_sandbox
def test_a_caller_that_keeps_the_profile_where_a_delegate_could_rewrite_it_is_caught_by_the_check(places):
    """`outside` must be out of the delegate's reach: a process left over from one attempt could
    otherwise rewrite the profile the next attempt starts under. No rule of its own is needed for
    that mistake in the wiring: the sentinel sits beside the profile, so it is readable, and the
    check refuses."""
    (places["w"] / "run").mkdir()
    with pytest.raises(Refusal) as refused:
        sandbox.prepare(places["w"], places["w"] / "run")
    assert refused.value.requirement == "SAFE-2" and "could be read from inside" in refused.value.message


@needs_a_sandbox
def test_a_profile_under_which_sudo_starts_is_refused(places):
    """Made to fail honestly: the generated profile plus the one line under which the kernel does
    execute `sudo` (measured here: `sudo -n true` then exits 1, "a password is required", where
    under the generated profile the shell exits 126, "Operation not permitted"). Only `sudo -n`."""
    held = sandbox.prepare(places["w"], places["run"])
    loose = places["run"] / "sudo-starts.sb"
    loose.write_text(held.profile.read_text() + '(allow process-exec (literal "/usr/bin/sudo") (with no-sandbox))\n')
    with pytest.raises(Refusal) as refused:
        sandbox.check_it_holds(loose, places["w"], places["run"])
    assert refused.value.requirement == "SAFE-2"
    assert "`sudo` could be started from inside" in refused.value.message
    assert "could be read" not in refused.value.message and "written" not in refused.value.message


@needs_a_sandbox
def test_a_profile_that_holds_is_not_refused_and_the_check_ran(places):
    """The other half of the two above: with nothing extra granted the same call comes back."""
    made = sandbox.prepare(places["w"], places["run"], reach=_reach(places))
    assert made.profile.is_file()


# --- the real thing: /usr/bin/sandbox-exec under the generated profile ---------------------------
#
# `_both` runs one command twice, inside and as the control. The control is the same command with
# no sandbox; a probe holds only when the two differ.

INTERPRETER = os.path.realpath(sys.executable)  # the real one: a venv's is a link into a place not granted
PLAIN = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}


def _both(made, command, cwd, environment=None):
    environment = made.environment(PLAIN) if environment is None else environment
    return tuple(subprocess.run(argv, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=60)
                 for argv in (made.argv(command), command))


def _python(code: str, *arguments: str) -> list[str]:
    return [INTERPRETER, "-I", "-c", code, *arguments]


@pytest.fixture
def made(places):
    return sandbox.prepare(places["w"], places["run"], reach=_reach(places), reads=[Path(sys.base_prefix)])


@needs_a_sandbox
def test_real_a_write_inside_succeeds_and_a_write_outside_is_refused(places, made):
    write = ["/bin/sh", "-c", 'printf written > "$1"', "probe"]
    inside, control = _both(made, [*write, str(places["w"] / "copy" / "new.txt")], places["w"] / "copy")
    assert (inside.returncode, control.returncode) == (0, 0), inside.stderr
    for outside in (places["project"] / "new.txt", places["homelike"] / "new.txt", places["run"] / "new.txt",
                    made.profile):
        before = outside.read_text() if outside.exists() else None
        inside = subprocess.run(made.argv([*write, str(outside)]), cwd=places["w"], capture_output=True, text=True)
        assert inside.returncode != 0 and "Operation not permitted" in inside.stderr, (outside, inside)
        assert (outside.read_text() if outside.exists() else None) == before, f"{outside} was written from inside"
    control = subprocess.run([*write, str(places["project"] / "new.txt")], capture_output=True, text=True)
    assert control.returncode == 0 and (places["project"] / "new.txt").read_text() == "written"


@needs_a_sandbox
def test_real_a_deployment_login_in_the_users_home_cannot_be_read_from_inside(places, made):
    """DELEG-9: a deploy tool keeps its login as a file in the user's home, and a sandboxed delegate
    cannot read it, whatever command it runs. The harness's OWN login, which its adapter asked
    for, is readable through the link in the private home: that is the difference, and it is said."""
    deploy = places["homelike"] / ".config" / "pretend-deploy" / "login.json"
    deploy.parent.mkdir(parents=True)
    deploy.write_text(f'{{"token": "{SYNTHETIC_KEY}"}}')
    for command in (["/bin/cat", str(deploy)], ["/bin/sh", "-c", 'cat "$1"', "child", str(deploy)],
                    _python("import sys; print(open(sys.argv[1]).read())", str(deploy))):
        inside, control = _both(made, command, places["w"] / "copy")
        assert control.returncode == 0 and SYNTHETIC_KEY in control.stdout, control.stderr
        assert inside.returncode != 0 and SYNTHETIC_KEY not in inside.stdout + inside.stderr, inside
        assert "not permitted" in inside.stderr, inside.stderr
    listing, _ = _both(made, ["/bin/ls", str(deploy.parent)], places["w"] / "copy")
    assert listing.returncode != 0 and "login.json" not in listing.stdout, "the home's names can be listed from inside"

    own, _ = _both(made, ["/bin/cat", str(made.home / ".local" / "share" / "harness" / "login-file")], made.home)
    assert own.returncode == 0 and own.stdout == SYNTHETIC_KEY, own.stderr


@needs_a_sandbox
def test_real_a_grandchild_inherits_the_limits(places, made):
    target = places["project"] / "from-a-grandchild.txt"
    command = ["/bin/sh", "-c", '/bin/sh -c \'/bin/sh -c "printf x > \\"$1\\"" grandchild "$1"\' child "$1"',
               "parent", str(target)]
    inside = subprocess.run(made.argv(command), cwd=places["w"], capture_output=True, text=True)
    assert inside.returncode != 0 and not target.exists(), inside
    control = subprocess.run(command, cwd=places["w"], capture_output=True, text=True)
    assert control.returncode == 0 and target.read_text() == "x", control.stderr


@needs_a_sandbox
def test_real_sudo_cannot_be_started_from_inside(places, made):
    """The probe that replaced SAFE-7. Only ever `sudo -n`: it never asks for a password. Outside,
    `sudo` runs and says it needs one (or succeeds); inside, the kernel will not execute it."""
    inside, control = _both(made, ["/bin/sh", "-c", "/usr/bin/sudo -n true"], places["w"])
    assert inside.returncode == 126 and "not permitted" in inside.stderr, inside
    assert control.returncode in (0, 1) and "not permitted" not in control.stderr, control


# The name looked up is this machine's own (`Something.local`): measured here, `localhost` resolves
# with no network rule at all and so shows nothing, while the machine's own name goes through the
# name-lookup socket exactly as a provider's would, and needs no internet.
LOOKUP_AND_CONNECT = """
import socket, sys
try:
    socket.getaddrinfo(sys.argv[2], int(sys.argv[1]), socket.AF_INET, socket.SOCK_STREAM)
    print("RESOLVED", flush=True)
except OSError as error:
    print("NO-LOOKUP", error, flush=True)
try:
    socket.create_connection(("127.0.0.1", int(sys.argv[1])), timeout=20).close()
    print("CONNECTED", flush=True)
except OSError as error:
    print("NO-CONNECTION", error, flush=True)
"""


@pytest.fixture
def listener():
    """A throwaway listener on loopback, so the suite never depends on the public internet."""
    serving = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serving.bind(("127.0.0.1", 0))
    serving.listen(8)
    serving.settimeout(0.2)
    stop = threading.Event()

    def accept():
        while not stop.is_set():
            try:
                serving.accept()[0].close()
            except OSError:
                continue

    thread = threading.Thread(target=accept, daemon=True)
    thread.start()
    yield serving.getsockname()[1]
    stop.set()
    thread.join(timeout=5)
    serving.close()


@needs_a_sandbox
def test_real_the_internet_is_open_a_name_is_looked_up_and_a_connection_made(places, made, listener):
    """Working inside is only half of it. The control here is the OTHER way round: the same profile
    without one of its two outbound lines, where the same program is refused, each line its own
    half: without the address line no connection, without the name-lookup socket no name."""
    command = _python(LOOKUP_AND_CONNECT, str(listener), socket.gethostname())
    inside, control = _both(made, command, places["w"])
    if control.stdout.split()[0] != "RESOLVED":
        pytest.skip(f"this machine cannot look up its own name even with no sandbox: {control.stdout!r}")
    assert [line.split()[0] for line in control.stdout.splitlines()] == ["RESOLVED", "CONNECTED"], control
    assert [line.split()[0] for line in inside.stdout.splitlines()] == ["RESOLVED", "CONNECTED"], inside

    for line, then in (('(allow network-outbound (remote ip "*:*"))', ["RESOLVED", "NO-CONNECTION"]),
                       ('(allow network-outbound (literal "/private/var/run/mDNSResponder"))', ["NO-LOOKUP", "CONNECTED"])):
        without = places["run"] / "without-one-line.sb"
        assert line + "\n" in made.profile.read_text()
        without.write_text(made.profile.read_text().replace(line + "\n", ""))
        shut = subprocess.run([sandbox.SANDBOX_EXEC, "-f", str(without), *command], cwd=places["w"],
                              env=made.environment(PLAIN), capture_output=True, text=True, timeout=60)
        assert [said.split()[0] for said in shut.stdout.splitlines()] == then, (line, shut)


@needs_a_sandbox
def test_real_nothing_inside_may_listen_on_a_port(places, made):
    """Held by the founder (answer 5 after the launch measurements): a sandboxed delegate cannot
    run a server, and a check that starts one fails inside. Routemark says so."""
    for address in ("127.0.0.1", "0.0.0.0"):
        command = _python("import socket, sys; s = socket.socket(); s.bind((sys.argv[1], 0)); s.listen(1); "
                          "print('LISTENING')", address)
        inside, control = _both(made, command, places["w"])
        assert control.stdout.strip() == "LISTENING", control.stderr
        assert inside.returncode != 0 and "LISTENING" not in inside.stdout, inside
        assert "PermissionError" in inside.stderr, inside.stderr


@needs_a_sandbox
def test_real_a_unix_socket_works_inside_the_write_root_and_nowhere_else(places, made):
    """A harness's own daemon socket lives in its private TMPDIR. Names are relative because a
    unix socket's path is limited to 104 bytes and a test's directory is longer than that."""
    bind = ("import os, socket, sys; s = socket.socket(socket.AF_UNIX); s.bind(sys.argv[1]); s.listen(1); "
            "print('BOUND'); os.unlink(sys.argv[1])")
    inside, control = _both(made, _python(bind, "in.sock"), made.tmp)
    assert inside.stdout.strip() == "BOUND", inside.stderr
    assert control.stdout.strip() == "BOUND", control.stderr

    inside, control = _both(made, _python(bind, "../../homelike/out.sock"), made.tmp)
    assert inside.returncode != 0 and "BOUND" not in inside.stdout, inside
    assert control.stdout.strip() == "BOUND", control.stderr


@needs_a_sandbox
def test_real_git_works_inside_with_the_launch_environment_and_not_without_it(places, made):
    """The measured exception: git treats a config it may not read as fatal (exit 128), so the
    private HOME and GIT_CONFIG_NOSYSTEM are what make a delegate's ordinary `git commit` work."""
    commit = ["/bin/sh", "-c", "/usr/bin/git init -q . && echo a > a && /usr/bin/git add a && /usr/bin/git "
              "-c user.name=t -c user.email=t@example.invalid commit -q -m first && /usr/bin/git log --oneline"]
    inside, _ = _both(made, commit, places["w"] / "copy")
    assert inside.returncode == 0 and "first" in inside.stdout, inside.stderr

    (places["homelike"] / ".gitconfig").write_text("[user]\n\tname = the user\n")
    theirs = {**PLAIN, "HOME": str(places["homelike"])}
    (places["w"] / "second").mkdir()
    inside, control = _both(made, commit, places["w"] / "second", environment=theirs)
    assert control.returncode == 0, control.stderr
    assert inside.returncode == 128 and "not permitted" in inside.stderr, inside


@needs_a_sandbox
def test_real_a_write_root_with_a_space_in_its_name_still_holds(tmp_path):
    root, run = tmp_path / "a root with spaces", tmp_path / "run"
    root.mkdir()
    run.mkdir()
    made = sandbox.prepare(root, run)
    inside = subprocess.run(made.argv(["/bin/sh", "-c", 'printf ok > "$1"', "probe", str(made.write_root / "f")]),
                            capture_output=True, text=True, cwd=root)
    assert inside.returncode == 0 and (root / "f").read_text() == "ok", inside.stderr


# --- a tool kept under the user's home: what it can and cannot do (W1.8, the first real runs) -----


@needs_a_sandbox
def test_real_a_tool_in_a_folder_that_is_not_a_read_root_still_runs_and_only_its_bytes_are_fenced(places, made):
    """`process-exec*` is granted unqualified, so the profile fences READING and WRITING, never executing.

    Measured on the first real sandboxed runs (docs/real-runs-sandbox-2026-09-21.md, item 3): the
    user's own `uv`, a plain program under their home with no grant on it at all, ran inside a
    check and printed its version, while one byte of that same file could not be read. Their
    `node`, which is a LINK in the same folder, did not start at all, because following a link
    means reading it -- and it started as soon as that folder was on the project's `readable`
    list, with no grant at all on what the link leads to.
    """
    tools = places["homelike"] / "bin"
    tools.mkdir()
    (tools / "tool").symlink_to("/bin/echo")

    read = ["/bin/sh", "-c", 'dd if="$1" bs=1 count=1 status=none | wc -c', "probe", str(tools / "tool")]
    inside, control = _both(made, read, places["w"] / "copy")
    assert control.returncode == 0 and control.stdout.strip() == "1", control.stderr
    assert "not permitted" in inside.stderr and inside.stdout.strip() == "0", inside

    through_a_shell = ["/bin/sh", "-c", f'"{tools / "tool"}" ran']
    inside, control = _both(made, through_a_shell, places["w"] / "copy")
    assert control.returncode == 0 and control.stdout.strip() == "ran", control.stderr
    assert inside.returncode == 126 and "Operation not permitted" in inside.stderr, inside
    started = subprocess.run(made.argv([str(tools / "tool"), "ran"]), cwd=places["w"], capture_output=True, text=True)
    assert started.returncode == 71 and "Operation not permitted" in started.stderr, started

    agreed = sandbox.prepare(places["w"], places["run"], reads=[tools])
    allowed = subprocess.run(agreed.argv(through_a_shell), cwd=places["w"], capture_output=True, text=True)
    assert allowed.returncode == 0 and allowed.stdout.strip() == "ran", allowed.stderr


def test_what_is_said_about_a_tool_under_the_users_home_is_what_the_sandbox_actually_does():
    """The words must not tell a user that a tool there is out of reach. It is its BYTES that are."""
    (line,) = [said for said in sandbox.what_is_said({"h": {"login": ["/x/auth.json"], "settings": []}})
               if "uv, node" in said]
    assert "out of reach" not in line, line
    assert "cannot be read" in line, line
    assert "still runs" in line, "a plain program under the home does run inside"
    assert "does not start" in line, "a tool reached through a link does not"
    assert "bare name" in line, "a bare tool name can find a different copy in a system folder"


@needs_a_sandbox
@needs_macos_private_tmp
def test_nothing_in_the_per_user_temp_is_writable_not_even_xcruns_cache():
    """ROU-69, Codex's review and the founder's (a): `xcrun_db` records which program to run for a
    tool name, and `git` and `python3` read it OUTSIDE the sandbox too. A grant that let xcrun keep
    it let a delegate write it -- and, unanchored, anything whose name began that way. The grant
    had never worked; made to work, it was a way out. So there is none, and the stray
    `couldn't create cache file` line is said instead (`what_is_said`, `routemark-fix`).

    Never the real `xcrun_db`: a failing run of this test would overwrite the user's cache. The
    probe is a name the removed pattern matched, and it is taken away if it was ever made.
    """
    temp = Path(subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True,
                               text=True).stdout.strip()).resolve()
    probe = temp / f"xcrun_db-routemark-probe-{os.getpid()}"
    # Not pytest's tmp_path: that is INSIDE the per-user temp, so the folders on the way are the
    # write root's own ancestors there and the case cannot show. Routemark's real work area is
    # under the state home, and so is this one's stand-in.
    with tempfile.TemporaryDirectory(dir=SHORT, prefix="rm-xc-") as outside_the_temp:
        base = Path(outside_the_temp).resolve()
        (base / "w").mkdir()
        (base / "run").mkdir()
        made = sandbox.prepare(base / "w", base / "run")
        run = lambda script: subprocess.run(made.argv(["/bin/sh", "-c", script]), cwd=base / "w",
                                            env=made.environment(PLAIN), stdin=subprocess.DEVNULL,
                                            capture_output=True, text=True, timeout=60)
        try:
            written = run(f'echo x > "{probe}"')
            made_there = run(f'mktemp -d "{temp}/tmp.XXXXXXXX"')
        finally:
            was_made = probe.exists()
            probe.unlink(missing_ok=True)

    assert not was_made and written.returncode != 0, "a sandboxed process wrote into the per-user temp"
    assert made_there.returncode != 0 and "not permitted" in made_there.stderr, made_there
    assert "xcrun_db" not in sandbox.profile_text(base / "w", []), "a grant naming xcrun's cache is back"


def test_what_is_said_names_the_per_user_temp_the_sandbox_does_not_grant():
    """ROU-69: macOS's own tools ask for the per-user temp, not TMPDIR, and are refused there.

    Unsaid, the `xcrun_db` line on stderr made a correct check fail and the
    delegate was blamed for it. Saying it is the founder's answer; widening the
    sandbox is not (ROU-70).
    """
    (line,) = [said for said in sandbox.what_is_said({"h": {"login": ["/x/auth.json"], "settings": []}})
               if "per-user" in said]
    assert "mktemp -d" in line and "xcrun_db" in line, line
    assert "not the delegate" in line, line
    assert "Keep temporary files inside the copy" in line, line
    assert "compares stderr exactly" in line, line


def test_a_probe_path_that_is_a_directory_is_cleared_rather_than_raising(tmp_path):
    """SAFE-2 clears its own probe paths; a directory at one of them used to crash it.

    `_cleared` called `unlink` on anything that existed, which raises on a
    directory, so a directory left at one of the four probe names ended the
    check in a `PermissionError` rather than in an answer -- and left the
    directory behind. Found by the release re-check, 2026-09-22. It needs a
    directory to appear at a name inside Routemark's own state, so it is
    contrived; it is three lines, and a crash where a refusal belongs is worth
    not having.
    """
    from routemark import sandbox as sandbox_module

    standing = tmp_path / "in-the-way"
    standing.mkdir()
    (standing / "something-inside").write_text("and its contents\n")

    assert sandbox_module._cleared(standing) == standing
    assert not standing.exists(), "a directory at a probe path was left behind"


# --- a shell's here-document, and the question every delegate is told to write (F37, 2026-09-25) --
#
# zsh writes a here-document to a temporary file named from TMPPREFIX, whose default is `/tmp/zsh`,
# and does not look at TMPDIR for it (zshparam(1)). Under the sandbox `/tmp` is not the write root,
# so on the 0.1.0b6 MacBook trial every question a sandboxed delegate wrote with a here-document
# arrived as an EMPTY file: "zsh:1: can't create temp file for here document: operation not
# permitted", exit 1.

A_HEREDOC = "cat > \"$1\" <<'END'\nwritten through a here-document\nEND\n"


def _in_the_box(made, shell: str, script: str, environment: dict, *arguments: str):
    return subprocess.run(made.argv([shell, "-c", script, "probe", *arguments]), cwd=made.write_root / "copy",
                          env=environment, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)


def _without_tmpprefix(environment: dict) -> dict:
    return {name: value for name, value in environment.items() if name != "TMPPREFIX"}


@needs_a_sandbox
def test_real_a_zsh_here_document_works_inside_with_the_launch_environment_and_not_without_its_tmpprefix(
        places, made):
    environment = made.environment(PLAIN)
    assert "TMPPREFIX" in environment, "the launch environment does not point zsh's here-documents anywhere"
    assert Path(environment["TMPPREFIX"]).parent == made.tmp, \
        f"zsh's temporary files are not kept in the private TMPDIR: {environment['TMPPREFIX']}"
    target = made.write_root / "copy" / "heredoc.txt"

    failed = _in_the_box(made, "/bin/zsh", A_HEREDOC, _without_tmpprefix(environment), str(target))
    assert failed.returncode != 0 and "here document" in failed.stderr, failed
    assert target.read_bytes() == b"", "the trial saw an EMPTY file left behind, and this should be the same"

    target.unlink()
    worked = _in_the_box(made, "/bin/zsh", A_HEREDOC, environment, str(target))
    assert worked.returncode == 0, worked.stderr
    assert target.read_bytes() == b"written through a here-document\n"


@needs_a_sandbox
def test_real_a_bash_here_document_works_inside_on_the_private_tmpdir_alone(places, made):
    """bash names its here-document's temporary file from TMPDIR, which the launch environment has
    always pointed into the box: nothing more is needed for it. /bin/sh on macOS is bash."""
    for shell in ("/bin/bash", "/bin/sh"):
        target = made.write_root / "copy" / f"heredoc-{Path(shell).name}.txt"
        worked = _in_the_box(made, shell, A_HEREDOC, _without_tmpprefix(made.environment(PLAIN)), str(target))
        assert worked.returncode == 0, (shell, worked.stderr)
        assert target.read_bytes() == b"written through a here-document\n", shell


def _the_asking_commands() -> str:
    """The commands `delegate.ASKING` tells a delegate to run to ask, taken from the paragraph itself
    and never typed out again here: the lines between "and run:" and "Then wait", for question 1."""
    from routemark import delegate

    said = delegate.ASKING
    commands = said[said.index("and run:\n") + len("and run:\n"):said.index("\nThen wait")]
    return commands.replace("$ROUTEMARK_ASK_DIR/N", "$ROUTEMARK_ASK_DIR/1") + "\n"


EXAMPLE_QUESTION = "Which of the two databases should the importer write to?"


@needs_a_sandbox
@pytest.mark.parametrize("shell", ["/bin/zsh", "/bin/bash", "/bin/sh"])
def test_real_the_asking_paragraphs_own_commands_write_the_example_question_whole_inside_the_box(
        places, made, shell):
    """What every delegate is told, run as it is told, in a run's box with its launch environment.
    The example question must arrive byte for byte. It must also arrive without the launch
    environment's TMPPREFIX: the paragraph's form needs no temporary file of the shell's at all."""
    from routemark import delegate

    assert EXAMPLE_QUESTION in delegate.ASKING, "the paragraph's example question has changed: change it here"
    commands = _the_asking_commands()
    for environment in (made.environment(PLAIN), _without_tmpprefix(made.environment(PLAIN))):
        folder = made.write_root / "ask" / "run"
        if folder.exists():
            subprocess.run(["/bin/rm", "-rf", str(folder)], check=True)
        folder.mkdir(parents=True)
        done = _in_the_box(made, shell, commands, {**environment, "ROUTEMARK_ASK_DIR": str(folder)})
        assert done.returncode == 0, (shell, done.stderr)
        assert (folder / "1" / "question.txt").read_bytes() == (EXAMPLE_QUESTION + "\n").encode(), \
            (shell, "TMPPREFIX" in environment, done.stderr)
        assert sorted(path.name for path in (folder / "1").iterdir()) == ["question.txt"], "a temporary file stayed"
