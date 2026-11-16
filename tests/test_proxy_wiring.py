"""The proxy for API keys wired into a sandboxed delegation (ROU-186; SETUP-2's exception, SAFE-1, SETUP-3).

The founder's words: SETUP-2 as reworded on 2026-10-19, and his design answers of the same day -- 1 A, "the
address only, never a key, rewritten for each attempt; never a file of the user's"; 2 A, "OpenRouter,
Anthropic and OpenAI; any other provider runs as today, with the key inside the sandbox, and one line says
so"; 3 A, "the other keys in a sandboxed delegate's environment are left as today, and the same line says so".
And the brief's: anything else (an open project, a provider not covered, the variable unset, the proxy could
not start) goes exactly as today, never a stop.

The guarantees themselves are in tests/guarantees/test_setup_2_proxy_guarantees.py. Here: the models file
written in the private home anchored to one descriptor, the proxy stopped on every path, the runs that go as
today, and the words. No test lets the proxy reach a real provider: a run that forwards anything runs in this
process with the proxy's connection the stand-in's (`tests/support/upstream_stand_in.py`).
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import secrets
import shutil
import socket
import stat
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
import test_sandbox  # noqa: E402
from upstream_stand_in import StandIn  # noqa: E402

from routemark import delegate, proxy, sandbox  # noqa: E402
from routemark.harnesses import pi  # noqa: E402

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")
FAKES = REPO / "tests" / "fakes" / "bin"


def a_key() -> str:
    return "sk-test-" + secrets.token_hex(16)


# --- the models file, anchored to one descriptor ----------------------------------------------------------


def test_the_models_file_is_written_whole_owner_only_and_its_folders_made(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    made = sandbox.a_file_of_ours(home, ".pi/agent/models.json", '{"providers":{}}')
    assert made == home / ".pi/agent/models.json"
    assert made.read_text() == '{"providers":{}}'
    assert stat.S_IMODE(made.stat().st_mode) == 0o600
    sandbox.a_file_of_ours(home, ".pi/agent/models.json", "{}")
    assert made.read_text() == "{}", "the file was not replaced whole"


def test_a_link_in_the_files_place_is_taken_away_never_followed(tmp_path):
    home, theirs = tmp_path / "home", tmp_path / "the-users-own.json"
    (home / ".pi" / "agent").mkdir(parents=True)
    theirs.write_text("the user's own file\n")
    (home / ".pi" / "agent" / "models.json").symlink_to(theirs)
    sandbox.a_file_of_ours(home, ".pi/agent/models.json", "{}")
    assert theirs.read_text() == "the user's own file\n", "the write followed a link out of the private home"
    assert not (home / ".pi" / "agent" / "models.json").is_symlink()


def test_a_hard_link_in_the_files_place_leaves_the_other_file_as_it_was(tmp_path):
    home = tmp_path / "home"
    (home / ".prime" / "agent").mkdir(parents=True)
    other = home / "elsewhere.txt"
    other.write_text("kept\n")
    os.link(other, home / ".prime" / "agent" / "models.json")
    sandbox.a_file_of_ours(home, ".prime/agent/models.json", "{}")
    assert other.read_text() == "kept\n"


def test_a_link_where_a_folder_belongs_is_taken_away_and_the_folder_made(tmp_path):
    home, outside = tmp_path / "home", tmp_path / "outside"
    home.mkdir()
    outside.mkdir()
    (home / ".pi").symlink_to(outside)
    sandbox.a_file_of_ours(home, ".pi/agent/models.json", "{}")
    assert list(outside.iterdir()) == [], "the write went through a link to a folder outside"
    assert (home / ".pi").is_dir() and not (home / ".pi").is_symlink()


def test_a_folder_in_the_files_place_is_replaced(tmp_path):
    home = tmp_path / "home"
    (home / ".pi" / "agent" / "models.json" / "inside").mkdir(parents=True)
    sandbox.a_file_of_ours(home, ".pi/agent/models.json", "{}")
    assert (home / ".pi" / "agent" / "models.json").read_text() == "{}"


def test_taking_ours_away_leaves_a_link_elsewhere_alone_and_makes_nothing(tmp_path):
    home, outside = tmp_path / "home", tmp_path / "outside"
    home.mkdir()
    outside.mkdir()
    (outside / "models.json").write_text("not ours\n")
    (home / ".pi").symlink_to(outside)
    sandbox.no_file_of_ours(home, "agent/models.json")
    sandbox.no_file_of_ours(home, ".pi/models.json")
    assert (outside / "models.json").read_text() == "not ours\n"
    assert not (home / "agent").exists()
    (home / ".prime" / "agent").mkdir(parents=True)
    (home / ".prime" / "agent" / "models.json").write_text("{}")
    sandbox.no_file_of_ours(home, ".prime/agent/models.json")
    assert not (home / ".prime" / "agent" / "models.json").exists()


# --- the proxy around one attempt (`delegate._the_key_kept_outside`) --------------------------------------


class _Fence:
    def __init__(self, home: Path):
        self.home = home


def _said():
    lines: list[str] = []
    return lines, lines.append


def test_an_open_attempt_is_given_no_proxy(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", a_key())
    lines, say = _said()
    with delegate._the_key_kept_outside(pi, "openrouter", None, say) as keyed:
        assert keyed is None
    assert lines == []


def test_a_provider_not_covered_is_given_no_proxy_and_no_file(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", a_key())
    lines, say = _said()
    with delegate._the_key_kept_outside(pi, "google", _Fence(tmp_path), say) as keyed:
        assert keyed is None
    assert lines == [] and list(tmp_path.iterdir()) == []


def test_with_the_key_exported_the_attempt_gets_a_proxy_and_the_address_in_its_private_home(tmp_path, monkeypatch):
    key = a_key()
    monkeypatch.setenv("OPENROUTER_API_KEY", key)
    lines, say = _said()
    with delegate._the_key_kept_outside(pi, "openrouter", _Fence(tmp_path), say) as keyed:
        written = json.loads((tmp_path / ".pi/agent/models.json").read_text())
        assert written == {"providers": {"openrouter": {"baseUrl": f"http://127.0.0.1:{keyed.port}/api/v1"}}}
        assert key not in (tmp_path / ".pi/agent/models.json").read_text()
        port = keyed.port
    assert lines == [], "nothing is said here when the proxy starts: the launch said it"
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=5).close()


def test_the_proxy_stops_however_the_attempt_ends(tmp_path, monkeypatch):
    """A person's stop, a hold and a crash all leave `_launch` one way or another: the proxy goes with them."""
    monkeypatch.setenv("OPENROUTER_API_KEY", a_key())
    port = None
    with pytest.raises(KeyboardInterrupt):
        with delegate._the_key_kept_outside(pi, "openrouter", _Fence(tmp_path), lambda _line: None) as keyed:
            port = keyed.port
            raise KeyboardInterrupt
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=5).close()


def test_an_attempt_without_the_proxy_takes_an_earlier_attempts_address_away(tmp_path, monkeypatch):
    """His 1 A: rewritten for each attempt. An address left by an earlier attempt of the chain points at a proxy
    that has stopped; an attempt that goes as today must not be sent there."""
    (tmp_path / ".pi" / "agent").mkdir(parents=True)
    (tmp_path / ".pi" / "agent" / "models.json").write_text('{"providers":{"openrouter":{"baseUrl":"x"}}}')
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with delegate._the_key_kept_outside(pi, "openrouter", _Fence(tmp_path), lambda _line: None) as keyed:
        assert keyed is None
    assert not (tmp_path / ".pi" / "agent" / "models.json").exists()


def test_a_variable_the_harness_takes_first_sends_the_attempt_as_today(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", a_key())
    monkeypatch.setenv("ANTHROPIC_OAUTH_TOKEN", a_key())
    with delegate._the_key_kept_outside(pi, "anthropic", _Fence(tmp_path), lambda _line: None) as keyed:
        assert keyed is None
    assert not (tmp_path / ".pi" / "agent" / "models.json").exists()


def test_a_proxy_that_cannot_start_sends_the_attempt_as_today_and_says_so(tmp_path, monkeypatch):
    key = a_key()
    monkeypatch.setenv("OPENROUTER_API_KEY", key)

    def cannot(*_args, **_kwargs):
        raise OSError(48, "Address already in use")

    monkeypatch.setattr(proxy, "start", cannot)
    lines, say = _said()
    with delegate._the_key_kept_outside(pi, "openrouter", _Fence(tmp_path), say) as keyed:
        assert keyed is None
    assert not (tmp_path / ".pi" / "agent" / "models.json").exists()
    (line,) = lines
    assert "OPENROUTER_API_KEY" in line and "inside the sandbox" in line and "Address already in use" in line
    assert key not in line


def test_a_models_file_that_cannot_be_written_stops_the_proxy_and_the_attempt_goes_as_today(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", a_key())
    started = []
    real_start = proxy.start

    def keeping(*args, **kwargs):
        started.append(real_start(*args, **kwargs))
        return started[-1]

    monkeypatch.setattr(proxy, "start", keeping)
    monkeypatch.setattr(sandbox, "a_file_of_ours", lambda *_a: (_ for _ in ()).throw(OSError(28, "No space left")))
    lines, say = _said()
    with delegate._the_key_kept_outside(pi, "openrouter", _Fence(tmp_path), say) as keyed:
        assert keyed is None
    assert len(lines) == 1 and "No space left" in lines[0]
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", started[0].port), timeout=5).close()


# --- whole runs ---------------------------------------------------------------------------------------------


@pytest.fixture
def machine(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("the_pretend_machine", REPO / "tests" / "charter" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pretend = module.Machine(tmp_path)
    for name, value in pretend.env().items():
        monkeypatch.setenv(name, value)
    shutil.copy2(FAKES / "pi", pretend.bin / "pi")
    (pretend.bin.parent / "install").mkdir()
    return pretend


def _project(machine, containment="sandboxed"):
    repo = machine.new_repo()
    done = routemark.add_project(machine, repo, containment=containment)
    assert done.returncode == 0, done.stdout + done.stderr
    return repo


def _run(machine, repo, provider="openrouter", exported=None, *asked):
    return routemark.delegate_said(machine, repo, env={**machine.env(), **(exported or {})}, harness="pi",
                                   provider=provider, model="a-model",
                                   task="\n".join(["Write a greeting.", "fake-delegate: env", *asked]))


def _the_copy(machine) -> Path:
    (copy,) = [found.parent for found in (machine.state / "work").rglob("fake-delegate-env.txt")]
    return copy


def _environment(copy: Path) -> dict:
    return dict(line.split("=", 1) for line in (copy / "fake-delegate-env.txt").read_text().splitlines() if "=" in line)


@needs_a_sandbox
def test_a_sandboxed_run_with_the_key_exported_says_it_stays_outside_and_keeps_loopback_off_a_proxy(machine):
    key = a_key()
    repo = _project(machine)
    done = _run(machine, repo, "openrouter", {"OPENROUTER_API_KEY": key, "HTTP_PROXY": "http://127.0.0.1:9",
                                              "GITHUB_TOKEN": "kept-as-today"})
    said = done.stdout + done.stderr
    assert ("Your OPENROUTER_API_KEY stays outside the sandbox: Routemark's proxy, on this machine, puts it on the "
            "delegate's requests to openrouter.ai as they leave, and the delegate is given a stand-in that works only "
            "for this run. Any other key you exported is inside the sandbox, as before.") in said, said
    assert "none of your saved logins" not in said, "the no-login line was said beside the proxy's"
    environment = _environment(_the_copy(machine))
    assert environment["OPENROUTER_API_KEY"].startswith("sk-rm-") and key not in str(environment)
    assert environment["GITHUB_TOKEN"] == "kept-as-today", "his 3 A: another key is left as today"
    assert environment["NO_PROXY"].split(",")[-2:] == ["127.0.0.1", "localhost"]
    assert environment["no_proxy"].split(",")[-2:] == ["127.0.0.1", "localhost"]
    models = machine.state.rglob(".pi/agent/models.json")
    (written,) = list(models)
    assert re.fullmatch(r'\{"providers": \{"openrouter": \{"baseUrl": "http://127\.0\.0\.1:\d+/api/v1"\}\}\}',
                        written.read_text()), written.read_text()


@needs_a_sandbox
def test_a_sandboxed_run_on_a_provider_not_covered_goes_as_today_and_says_the_key_is_inside(machine):
    key = a_key()
    repo = _project(machine)
    done = _run(machine, repo, "google", {"GEMINI_API_KEY": key})
    said = done.stdout + done.stderr
    assert "none of your saved logins" in said, "the no-login line is said as before"
    assert ("Any key you exported, google's included, is inside the sandbox with the rest of your environment: "
            "Routemark's proxy does not carry google's key for pi.") in said, said
    assert _environment(_the_copy(machine))["GEMINI_API_KEY"] == key, "the run did not go as today"
    assert not list(machine.state.rglob("models.json"))


@needs_a_sandbox
def test_a_sandboxed_run_whose_key_is_not_exported_says_where_it_would_go(machine):
    repo = _project(machine)
    done = _run(machine, repo, "openrouter")
    said = done.stdout + done.stderr
    assert "none of your saved logins" in said
    assert ("Exported, your OPENROUTER_API_KEY would stay outside the sandbox: Routemark's proxy would put it on the "
            "delegate's requests to openrouter.ai as they leave. Any other key you exported is inside the sandbox, "
            "as before.") in said, said
    assert "OPENROUTER_API_KEY" not in _environment(_the_copy(machine))


@needs_a_sandbox
def test_a_sandboxed_run_whose_harness_takes_another_variable_first_goes_as_today_and_says_why(machine):
    key, token = a_key(), a_key()
    repo = _project(machine)
    done = _run(machine, repo, "anthropic", {"ANTHROPIC_API_KEY": key, "ANTHROPIC_OAUTH_TOKEN": token})
    said = done.stdout + done.stderr
    assert ("Your ANTHROPIC_OAUTH_TOKEN is set, and pi takes it before ANTHROPIC_API_KEY, so Routemark's proxy is not "
            "used for this run: both are inside the sandbox with the rest of your environment, as before.") in said
    environment = _environment(_the_copy(machine))
    assert environment["ANTHROPIC_API_KEY"] == key and environment["ANTHROPIC_OAUTH_TOKEN"] == token


def test_an_open_project_is_given_no_proxy_and_nothing_new_is_said(machine):
    key = a_key()
    repo = _project(machine, containment="open")
    done = _run(machine, repo, "openrouter", {"OPENROUTER_API_KEY": key})
    said = done.stdout + done.stderr
    assert "proxy" not in said, said
    (copy,) = [found.parent for found in (machine.state / "work").rglob("fake-delegate-env.txt")]
    assert _environment(copy)["OPENROUTER_API_KEY"] == key, "an open run changed"
    assert not list(machine.state.rglob("models.json"))


@needs_a_sandbox
def test_the_harness_is_handed_the_pass_and_the_provider_gets_the_key(machine, monkeypatch):
    """The whole path, in this process, to the stand-in: what the provider receives is the key, in its header."""
    key = a_key()
    repo = _project(machine)
    with StandIn() as stand_in, routemark.in_this_process():
        monkeypatch.setattr(proxy, "_to_the_upstream", stand_in.connect)
        _run(machine, repo, "openrouter", {"OPENROUTER_API_KEY": key}, "fake-delegate: call the provider")
    (request,) = stand_in.requests
    assert stand_in.asked == [("openrouter.ai", 443)]
    assert request["method"] == "POST" and request["target"] == "/api/v1/chat/completions"
    assert stand_in.header(request, "Authorization") == [f"Bearer {key}"]
    answers = (_the_copy(machine) / "fake-delegate-answers.txt").read_text()
    assert "the stand-in does not know this key" in answers, "the provider's answer did not come back"


def test_a_command_the_tests_start_can_never_carry_a_key_to_a_real_provider():
    """The suite's own net (tests/support/offline): in a process a test starts, the proxy's connection is to a
    loopback port where nothing listens, so a sandboxed run driven through the command line forwards nowhere."""
    import subprocess

    done = subprocess.run([sys.executable, "-c", "import routemark.proxy as p; c = p._to_the_upstream('openrouter.ai', "
                                                 "443); print(type(c).__name__, c.host, c.port)"],
                          env=dict(os.environ), capture_output=True, text=True, timeout=60)
    assert done.stdout.split() == ["HTTPConnection", "127.0.0.1", "1"], done.stdout + done.stderr


@pytest.fixture
def short_machine():
    """A pretend machine with paths short enough for the launcher's unix socket (`scratch.SHORT`)."""
    import importlib.util
    import tempfile

    from scratch import SHORT

    spec = importlib.util.spec_from_file_location("the_pretend_machine", REPO / "tests" / "charter" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (SHORT / "rm-proxy").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="t", dir=SHORT / "rm-proxy"))
    made = module.Machine(root)
    shutil.copy2(FAKES / "pi", made.bin / "pi")
    (made.bin.parent / "install").mkdir()
    try:
        yield made
    finally:
        shutil.rmtree(root, ignore_errors=True)


@needs_a_sandbox
def test_a_run_the_launchers_child_carries_out_gets_its_own_proxy_from_the_environment_it_was_handed(short_machine):
    """DELEG-10: the launcher's child runs the delegation with the asking command's environment (delegate.py,
    launcher.py): the proxy there reads the key from it, and the delegate it starts holds the pass."""
    machine, key = short_machine, a_key()
    repo = _project(machine)
    with routemark.the_launcher_serving(machine):
        done = _run(machine, repo, "openrouter", {"OPENROUTER_API_KEY": key},
                    "fake-delegate: call the provider without its key")
    said = done.stdout + done.stderr
    assert "Handed to Routemark's launcher" in said, said
    copy = _the_copy(machine)
    environment = _environment(copy)
    assert environment["OPENROUTER_API_KEY"].startswith("sk-rm-") and key not in str(environment)
    assert re.search(r"^call http://127\.0\.0\.1:\d+/api/v1/chat/completions 403$",
                     (copy / "fake-delegate-tried.log").read_text(), re.M)
