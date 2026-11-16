"""OpenCode 2.0 on this machine (ROU-181): its logins read in both shapes, a sandboxed run that starts
with none of the user's logins and says so, and a stop that says which command ran and what it printed.

What the real 2.0.31 prints is pinned against the fake in tests/test_fake_harness_matches_the_real_one.py;
what was measured, and why no login file is granted on 2.0, is docs/reviews/night-2026-10-18/MEASURE-PA.md.
The guarantee half is tests/guarantees/test_safe_1_opencode_2_guarantees.py.
"""

from __future__ import annotations

import json

import pytest

from routemark import cli, sandbox
from routemark.errors import Problem
from routemark.harnesses import opencode
from test_delegate import contract, go  # noqa: F401
from test_delegate_sandboxed import needs_a_sandbox
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_fake_harness_matches_the_real_one import (REAL_2_AUTH_LIST_ENVIRONMENT, REAL_2_AUTH_LIST_NONE,
                                                    REAL_2_AUTH_LIST_STORED, fake_conf)
from test_project import repo  # noqa: F401  (fixture)

SYNTHETIC_KEY = "AKIA" + ("QWERTY" * 3)[:16]  # built here: no secret-shaped literal in the file


def _two(machine, **settings):
    install(machine)
    fake_conf(machine, version="2.0.31", **settings)
    return str(machine / "bin" / "opencode")


# --- the logins, in both shapes -----------------------------------------------------------------


def test_the_2_0_table_is_read_as_names_and_nothing_else():
    assert opencode._logins(REAL_2_AUTH_LIST_STORED) == ["Ollama Cloud", "OpenCode Console"]
    assert opencode._logins(REAL_2_AUTH_LIST_ENVIRONMENT) == ["Google"], "a variable's name is not a login's"
    assert opencode._logins(REAL_2_AUTH_LIST_NONE) == []


def test_the_1_x_block_is_still_read():
    listing = ("┌  Credentials \x1b[90m~/.local/share/opencode/x\n│\n●  Fake Provider \x1b[90mapi\n│\n"
               "└  1 credentials\n")
    assert opencode._logins(listing) == ["Fake Provider"]


def test_an_answer_in_a_shape_nobody_reads_is_not_read_as_no_logins():
    assert opencode._logins("Logins: see the new place they are kept\n") is None
    assert opencode._logins("\n") == [], "an empty answer is an answer (test_harness_opencode.py)"


def test_a_name_holding_a_credential_is_never_taken_and_the_table_is_then_unread():
    table = f"{SYNTHETIC_KEY}  API key                     stored\n"
    assert opencode._logins(table) is None


def test_look_says_when_auth_list_answered_in_a_shape_it_did_not_read(machine):
    _two(machine, shape="unread")
    found = opencode.look()
    assert found["logins"] == []
    assert "`opencode auth list`" in found["problem"], found["problem"]
    assert "shape Routemark does not read" in found["problem"], found["problem"]
    assert 'none reported" above means they could not be read' in found["problem"], found["problem"]


def test_look_reads_2_0_logins_and_says_no_problem(machine):
    _two(machine, shape="2")
    found = opencode.look()
    assert found["logins"] == ["Ollama Cloud", "OpenCode Console"] and "problem" not in found, found
    _two(machine, shape="2-env")
    found = opencode.look()
    assert found["logins"] == ["Google"] and "problem" not in found, found
    _two(machine, shape="2-none")
    found = opencode.look()
    assert found["logins"] == [] and "problem" not in found, found


# --- what a sandboxed 2.0 must reach ------------------------------------------------------------


def test_on_2_0_the_answer_has_no_login_and_still_the_settings_and_the_catalogue(machine):
    answer = opencode.inside_a_sandbox(_two(machine, shape="2"))
    config, catalogue = f"{machine}/.config/opencode", f"{machine}/.cache/opencode/models.json"
    assert answer == {
        "login": [],
        "settings": [config, catalogue],
        "links": {},
        "unreadable": [f"{config}/service.json"],
        "environment": {"OPENCODE_CONFIG_DIR": config, "OPENCODE_MODELS_PATH": catalogue},
        "standalone": True,  # its own `run --help` names `--standalone`
        # The key round (K1): which settings files there are; Routemark reads them for the keys they name.
        "settings_files": [f"{config}/config.json", f"{config}/opencode.json", f"{config}/opencode.jsonc"],
        # ROU-213 ("B: mask the rest", 2026-11-14): what it reads at the top of its settings folder, measured.
        "read_at_the_top": {config: ["config.json", "opencode.json", "opencode.jsonc", "AGENTS.md"]},
        # ROU-209 ("A, take it out", 2026-11-13): the catalogue stays out of an image run; a sandbox keeps it.
        "not_in_an_image": [catalogue],
    }


def test_on_2_0_nothing_under_the_data_directory_is_granted_even_when_a_login_file_is_there(machine):
    """2.0 keeps its logins in its database and imports the old file only into a database that was
    made by 1.x, never into a new one (measured): a private home's would never read it."""
    executable = _two(machine, shape="2")
    data = machine / ".local" / "share" / "opencode"
    data.mkdir(parents=True)
    (data / ("auth" + ".json")).write_text(json.dumps({"fakeprovider": {"type": "api", "key": SYNTHETIC_KEY}}))
    answer = opencode.inside_a_sandbox(executable)
    granted = [*answer["login"], *answer["settings"], *answer["links"].values()]
    assert not [path for path in granted if path.startswith(str(data))], granted
    assert SYNTHETIC_KEY not in json.dumps(answer)


def test_without_a_data_directory_there_is_no_answer_and_the_shape_is_said(machine):
    executable = _two(machine, shape="2", paths="nodata")
    assert opencode.inside_a_sandbox(executable) is None
    said, command = opencode.no_sandbox_answer(executable)
    assert command == "opencode debug paths"
    assert "`opencode debug paths`" in said and "no data directory" in said, said
    assert "home, cache, config" in said, said


def test_a_debug_paths_that_does_not_answer_is_said_as_that(machine):
    silent = machine / "bin" / "opencode"
    silent.write_text("#!/bin/sh\nexit 3\n")
    silent.chmod(0o755)
    said, command = opencode.no_sandbox_answer(str(silent))
    assert command == "opencode debug paths" and "did not answer" in said, said


def test_a_credential_printed_as_a_place_name_is_never_said(machine):
    stand_in = machine / "bin" / "opencode"
    stand_in.write_text(f"#!/bin/sh\nprintf 'home       /h\\n{SYNTHETIC_KEY} /x\\n'\n")
    stand_in.chmod(0o755)
    said, _ = opencode.no_sandbox_answer(str(stand_in))
    assert SYNTHETIC_KEY not in said, said
    assert "home" in said, said  # a witness: the other names are still said


# --- delegate: the run starts with none of the user's logins, and the stop's words -------------------


@pytest.fixture
def fenced_two(machine, repo):
    from routemark import project
    _two(machine, shape="2")
    project.create(repo, containment="sandboxed")
    return machine, repo


@needs_a_sandbox
def test_a_sandboxed_run_on_2_0_starts_and_says_it_has_none_of_your_logins(fenced_two):
    machine, _ = fenced_two
    account, said = go(fenced_two)
    assert account["exit_code"] == 0, account
    line = [line for line in said if "none of your saved logins" in line]
    assert line == ["opencode's own commands named no login file, so the delegate runs with none of your saved "
                    "logins. A login reaches it as the provider's environment variable you export yourself "
                    "(the harness's skill names the variable for each provider) in the shell you start your Controller "
                    "from: the delegate is given the environment Routemark runs in. Without one, a model that "
                    "needs a login will fail as not logged in."], said
    sandboxed = [line for line in said if line.startswith("Sandboxed:")]
    assert sandboxed and "own files (its settings, its code) at " in sandboxed[0], sandboxed
    assert "login and files" not in sandboxed[0], sandboxed


def test_the_short_sandbox_line_names_the_login_only_when_there_is_one():
    with_one = sandbox.what_is_said({"h": {"login": ["/l"], "settings": ["/s"]}}, starting="h")[0]
    without = sandbox.what_is_said({"h": {"login": [], "settings": ["/s"]}}, starting="h")[0]
    assert "own login and files (its settings, its code) at /l, /s" in with_one, with_one
    assert "own files (its settings, its code) at /s" in without, without
    assert "login" not in without.split("(")[0].split("read")[-1], without


def test_a_sandboxed_run_gets_a_private_server_and_an_open_run_is_as_it_was():
    """MEASURE-PA-2.md, question 3: without `--standalone` a sandboxed 2.0 run starts the background service on the
    USER's fixed port with the user's password, read from the granted settings, and that service outlives the
    run. With it the server is private: loopback, a port chosen at random, a password made for the run, gone at
    the end. Open runs are unchanged."""
    open_argv, task = opencode.command("/x/opencode", "the task", "p", "m")
    fenced_argv, _ = opencode.command("/x/opencode", "the task", "p", "m", sandboxed=True)
    assert "--standalone" not in open_argv and task == "the task"
    assert fenced_argv == [open_argv[0], "run", "--standalone", *open_argv[2:]], fenced_argv
    resumed, _ = opencode.command("/x/opencode", "the task", "p", "m", session="ses_1", sandboxed=True)
    assert resumed[:5] == ["/x/opencode", "run", "--standalone", "--session", "ses_1"], resumed


def test_the_private_server_is_asked_of_the_harness_and_never_assumed(machine):
    """`standalone` is in the answer only when the harness's own `run --help` names `--standalone`: on 2.0's
    shapes it does; the older shape's help does not, and its answer has no such key."""
    assert opencode.inside_a_sandbox(_two(machine, shape="2"))["standalone"] is True
    assert opencode.inside_a_sandbox(_two(machine, shape="2-env"))["standalone"] is True
    install(machine)
    fake_conf(machine, version="1.18.30")
    assert "standalone" not in opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))


SERVICE_FILE_SAID = ("The harness's own settings are readable but its background service's file is not: a delegate "
                     "cannot reach the service that runs with your full access.")


def test_both_sandbox_explanations_say_the_service_file_is_not_readable_when_the_adapter_names_one():
    named = {"h": {"login": [], "settings": ["/s"], "unreadable": ["/s/service.json"]}}
    plain = {"h": {"login": [], "settings": ["/s"]}}
    assert SERVICE_FILE_SAID in sandbox.what_is_said(named, starting="h")[0]
    assert any(SERVICE_FILE_SAID in line for line in sandbox.what_is_said(named))
    assert SERVICE_FILE_SAID not in sandbox.what_is_said(plain, starting="h")[0]
    assert not any(SERVICE_FILE_SAID in line for line in sandbox.what_is_said(plain))


def test_the_stop_names_the_command_it_ran_what_it_printed_and_the_way_through(machine, repo):
    from routemark import delegate, project
    _two(machine, shape="2", paths="nodata")
    project.create(repo, containment="sandboxed")
    with pytest.raises(Problem) as stopped:
        delegate.run(repo, contract(machine), "opencode", "fakeprovider", "fake-model", say=lambda _: None)
    message, way = stopped.value.message, stopped.value.next_action
    assert "`opencode debug paths`" in message and "no data directory" in message, message
    assert "Routemark needed its data directory and its settings directory" in message, message
    assert "Nothing was started." in message, message
    assert way.startswith("Run `opencode debug paths` yourself, in your own terminal, and read what it says."), way
    assert "the same command again" in way, way
    assert 'containment = "open"' in way and "the user's own decision" in way, way
    assert not (machine / "state").exists(), "something was kept for an attempt that could not begin"


def test_prime_on_a_sandboxed_project_is_pointed_at_discovers_open_projects_only(machine, repo, monkeypatch):
    import shutil
    from pathlib import Path

    from routemark import delegate, project
    from routemark.harnesses import prime
    # A harness whose adapter has no sandbox answer: Prime's answers since the Pi round, so the function is
    # taken away for this test and the fake Prime is installed, which keeps the words under test the same.
    monkeypatch.delattr(prime, "inside_a_sandbox")
    shutil.copy2(Path(__file__).parent / "fakes" / "bin" / "prime-agent", machine / "bin" / "prime-agent")
    (machine / "bin" / "fake-prime.conf").write_text("")
    project.create(repo, containment="sandboxed")
    with pytest.raises(Problem) as stopped:
        delegate.run(repo, contract(machine), "prime", "p", "m", say=lambda _: None)
    assert '"open projects only"' in stopped.value.next_action, stopped.value.next_action


# --- discover: a harness that cannot run sandboxed says so -----------------------------------------


def test_discover_says_open_projects_only_for_a_harness_with_no_sandbox_answer(machine, capsys, monkeypatch):
    install(machine)
    assert cli.main(["discover"]) == 0
    line = [line for line in capsys.readouterr().out.splitlines() if line.startswith("opencode ")][0]
    assert "open projects only" not in line, line
    monkeypatch.delattr(opencode, "inside_a_sandbox")
    assert cli.main(["discover"]) == 0
    line = [line for line in capsys.readouterr().out.splitlines() if line.startswith("opencode ")][0]
    assert line.endswith("; open projects only"), line


def test_discover_says_a_login_name_through_the_remover(machine, capsys):
    install(machine)
    fake_conf(machine, version="2.0.31", shape="2", loginname=f"Fake {SYNTHETIC_KEY}")
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert SYNTHETIC_KEY not in out, out
    assert "`opencode auth list`" in out, "a table Routemark did not take whole was not said as unread"
