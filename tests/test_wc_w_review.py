"""A fresh adversarial review of Track W (who concludes), 2026-09-24. Each test here FAILED on
work/wc-core at b0028df, on its own assertion. Triaged: W-R1 (P1) is fixed and its test passes;
W-R3 (P3) is marked xfail(strict) until the coordinator schedules it; W-R4 (P2) is fixed. W-R2
was fixed with Codex's C4 and C6 (`diagnose.ended_in_error`, tests/test_wcf_rest.py).

W-R1  A sandboxed chain's printed read command gives OpenCode a HOME the delegate wrote.
W-R2  A Prime run that did work and whose last call ended in Prime's own error, exit 0, is not a
      failure: `attribute` refuses it, while the same event under OpenCode (exit 1) is one.
W-R3  `progress` reads the harness's events off the kept log, which interleaves standard error,
      so a stderr line that starts with "{" is said to be one of the harness's events that
      could not be read, and the record (stdout only) disagrees.
W-R4  A failure `routemark attribute` accepts, and that `delegate` asks the Controller to
      attribute, is never counted by `report`: the Controller's attribution is dropped.
"""

from __future__ import annotations

import json
import shlex

import pytest

from routemark import diagnose
from routemark.harnesses import opencode, prime
from test_delegate import go, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixtures)
from test_evidence import delegate_said, fake_conf, record, routemark, the_run
from test_harness_prime import _assistant, _ended, _header
from test_project import repo  # noqa: F401  (fixtures)


def _assignments(command: str) -> dict[str, str]:
    """The NAME=value words a shell command line sets for the program it starts.

    F30: the printed command now begins with a `mktemp` step (`f=$(mktemp ...) && `), so the
    env assignments that matter here -- the ones right before `opencode` -- no longer sit at the
    very front of the line. Walk the words after the LAST `&&` that still precedes `opencode`.
    """
    words = shlex.split(command.replace("&&", " "))
    if "opencode" in words:
        words = words[:words.index("opencode")]
    found = {}
    for word in reversed(words):
        name, equals, value = word.partition("=")
        if not equals or not name.replace("_", "").isalnum():
            break
        found[name] = value
    return found


# --- W-R1 ------------------------------------------------------------------------------------


def test_a_sandboxed_chains_read_command_never_hands_opencode_a_home_the_delegate_wrote(ready):
    """The printed command is run by the Controller OUTSIDE the sandbox, with the user's rights.

    OpenCode loads configuration and PLUGINS (any `{plugin,plugins}/*.{js,ts}`, executed) from
    `$HOME/.opencode` always, and from `$XDG_CONFIG_HOME/opencode` (`$HOME/.config/opencode` when
    that is unset), and runs `npm install` in each such directory -- on EVERY command that makes an
    instance, `export` among them (packages/opencode/src/config/paths.ts `directories`,
    config/config.ts, config/plugin.ts `load`, cli/effect-cmd.ts `instance` defaults to true;
    1.18.25 checkout). A sandboxed delegate's private home is the one place it may write. Pointing
    `HOME` there turns a file the delegate left in its box into code the Controller runs unboxed.
    """
    from routemark import judge, progress, state

    go(ready)
    run_id = state.new_run_id()
    box = judge.the_box_of(run_id)
    box.mkdir()
    command, boxed = progress.read_command_for("opencode", "ses_abc", run_id)
    assert boxed is True
    for name, value in _assignments(command).items():
        if name in ("HOME", "XDG_CONFIG_HOME"):
            assert not value.startswith(str(box)), (
                f"the read command sets {name}={value}, inside the delegate's box: OpenCode loads "
                f"plugins from there and the Controller runs this outside the sandbox: {command}")
    # It still finds the record: the session store is under the data directory alone.
    assert _assignments(command).get("XDG_DATA_HOME") == f"{box}/home/.local/share", command
    # The adapter itself, whoever asks it.
    direct = opencode.read_command("ses_abc", home=str(box / "home"))
    assert "HOME" not in _assignments(direct), direct
    assert "XDG_CONFIG_HOME" not in _assignments(direct), direct


# --- W-R2 ------------------------------------------------------------------------------------


def test_a_prime_run_that_worked_and_whose_last_call_ended_in_primes_own_error_failed():
    """FIX-2/FIX-6 with Prime, which exits 0 on a provider's refusal whatever happened before.

    One finished step of real work, then the provider refuses (a quota), and Prime's own last
    message says `stopReason: "error"` with its `errorMessage`: a field Prime reports, not words
    read out of a transcript. Under OpenCode the same night's event exits 1 and is a failure the
    Controller is asked to attribute. Under Prime it is "finished", and `routemark attribute`
    answers "it neither failed ... nor failed a review".
    """
    stream = "\n".join([
        _header(),
        _ended(_assistant("editing the file", stop="toolUse")),
        _ended(_assistant("", stop="error", error="You've reached your 5-hour usage limit.",
                          input_tokens=0, output_tokens=0, cache_read=0, cache_write=0, cost=0)),
    ])
    account = {"ended": "2026-09-24T00:00:00+00:00", "exit_code": 0, **prime.read(stream)}
    assert diagnose.did_work(account)
    assert account["last_step"]["reason"] == "error"
    assert diagnose.failed(account), (
        "Prime's own last call ended in an error and the run is not a failure, so it cannot be "
        "attributed; the same event under OpenCode is one")


# --- W-R3 ------------------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason=(
    "who-concludes Track W review, P3, awaiting the coordinator: progress reads the interleaved kept log and prefers it to the record, so a stderr line starting with a brace counts as unreadable"))
def test_a_line_on_standard_error_is_never_counted_as_an_event_that_could_not_be_read(ready):
    """The kept log holds BOTH streams, interleaved and unmarked (`progress.Writing`), and
    `progress` hands the whole of it to the adapter's reader. A runtime's object dump on standard
    error begins with "{". Every event on standard output was whole, and the record, read off
    standard output alone, says so; `progress` says a line of opencode's events was lost."""
    machine, _ = ready
    fake_conf(machine, errsays="{ name: 'ProviderInitError', data: [Object] }")
    account, _ = go(ready)
    assert "unreadable" not in record(machine, account["run"]), "the harness's stdout itself had a broken line"
    plain = routemark("progress", "--run", account["run"], check=0).stdout
    assert "could not be read" not in plain, plain
    told = json.loads(routemark("progress", "--run", account["run"], "--json", check=0).stdout)
    assert not told.get("unreadable"), told.get("unreadable")


# --- W-R4 ------------------------------------------------------------------------------------


def test_a_failure_the_controller_was_asked_to_attribute_is_counted_by_the_report(ready):
    """`delegate` tells the Controller "Routemark names no cause ... record whose failure it was:
    routemark attribute", `attribute` accepts it (`diagnose.failed`), and `report` -- the track
    record and the charter's framework-failure share -- never counts it unless a review later says
    fail. A quota after 43 steps that is looked at and abandoned is then no failure at all."""
    machine, _ = ready
    fake_conf(machine, fail="quota-after-work")
    done = delegate_said(ready)
    assert done.returncode == 1, done.stdout + done.stderr
    run_id = the_run(done)
    assert "routemark attribute" in done.stdout
    routemark("attribute", "--run", run_id, "environment", "--reason", "the provider's quota ran out", check=0)
    data = json.loads(routemark("report", "--json", check=0).stdout)
    failures = data["failures"]
    assert failures["counted"] >= 1 and failures["by_attribution"]["environment"] == 1, (
        f"the attribution the Controller recorded is not counted anywhere: {failures}")
