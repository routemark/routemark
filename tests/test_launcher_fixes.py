"""DELEG-10's fix round (2026-09-24): the sandbox check runs where the delegate will run.

SAFE-2 is Routemark's own check that its sandbox holds on this operating system
before work starts. It runs `sandbox-exec`, and a process inside a sandbox of
its own -- a Codex Controller's command under `workspace-write` -- cannot start
one, so a check made THERE says the sandbox does not hold when it is the asker's
own sandbox that stopped it. With the launcher installed, the probes are run by
the launcher, outside the asker's sandbox and where the delegate itself will be
started, and the command that asked still raises SAFE-2's one refusal, with its
own words, when they fail. The launcher answers what it found as facts: it
never refuses (the founder, 2026-09-23).

These tests VERIFY THAT ROUTEMARK'S OWN CONTAINMENT HOLDS through that path:
a profile that holds is said to hold, one that does not is found out and
refused before anything is started, and the launcher's answer is facts. They
reuse `tests/test_launcher.py`'s fixtures, so nothing touches the real
~/.routemark or ~/Library/LaunchAgents.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from test_launcher import WHY_NO_SANDBOX, WITHIN, _ask, _hello, agent, project_here, short  # noqa: F401

needs_the_real_sandbox = pytest.mark.skipif(WHY_NO_SANDBOX is not None, reason=WHY_NO_SANDBOX or "")

RUN = "20260101T000000-abcdef"


def _laid_out(home, profile_text: str | None) -> None:
    """A run's record and its chain's box as `delegate` lays them out before the check."""
    from routemark import judge, sandbox

    where = home / "runs" / RUN
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps({"run": RUN, "started": "x", "copy_of": RUN}) + "\n")
    box = home / "work" / (RUN + judge.BOX)
    box.mkdir(parents=True)
    if profile_text is not None:
        (where / sandbox.PROFILE).write_text(profile_text)


def _check(home, run=RUN, chain=RUN) -> dict:
    from routemark import launcher

    return _ask(home, json.dumps({"version": launcher.version(), "check": run, "chain": chain}).encode() + b"\n")


@needs_the_real_sandbox
def test_the_launcher_checks_a_laid_out_sandbox_where_it_runs_and_answers_that_it_holds(agent):
    from routemark import judge, sandbox

    _, home, _ = agent
    box = home / "work" / (RUN + judge.BOX)
    _laid_out(home, None)
    (home / "runs" / RUN / sandbox.PROFILE).write_text(sandbox.profile_text(box.resolve(), []))
    answered = _check(home)
    assert answered == {"ok": True, "version": answered.get("version"), "failed": []}, answered


@needs_the_real_sandbox
def test_a_profile_that_does_not_hold_is_answered_as_facts_and_never_refused_by_the_launcher(agent):
    _, home, log = agent
    _laid_out(home, "(version 1)(allow default)\n")
    answered = _check(home)
    assert answered.get("ok") is True, answered
    assert any("could be read" in failed for failed in answered.get("failed", [])), answered
    assert "SAFE-2" not in json.dumps(answered), "the launcher refused; it answers what it found"
    assert _hello(home).get("ok") is True, "the agent did not go on after a check"


@pytest.mark.parametrize("run, chain, profile", [
    ("not-a-run", RUN, "(version 1)\n"),
    (RUN, "../elsewhere", "(version 1)\n"),
    (RUN, RUN, None),  # nothing laid out to check
])
def test_a_check_it_cannot_make_is_a_problem_reply_and_the_agent_goes_on(agent, run, chain, profile):
    _, home, _ = agent
    _laid_out(home, profile)
    answered = _check(home, run, chain)
    assert answered.get("ok") is False and answered.get("problem"), answered
    assert "failed" not in answered, answered
    assert _hello(home).get("ok") is True


@needs_the_real_sandbox
def test_through_the_launcher_a_sandbox_that_does_not_hold_is_still_refused_before_anything_starts(
        agent, short):
    """SAFE-2 through the new path: the asking command raises the one refusal, and nothing is kept."""
    from routemark import project
    from test_delegate import contract
    from test_discover import install

    _, home, log = agent
    install(short)
    repo = short / "r"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(short / "h"),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)
    project.create(repo, containment="sandboxed")
    # The asking command writes a profile that allows everything: the launcher's probes must find it out.
    script = (
        "import sys\n"
        "from pathlib import Path\n"
        "from routemark import cli, sandbox\n"
        "sandbox.profile_text = lambda write_root, reads, **_: '(version 1)(allow default)\\n'\n"
        "sys.exit(cli.main(sys.argv[1:]))\n")
    done = subprocess.run([sys.executable, "-c", script, "delegate", "--project", str(repo),
                           "--task", str(contract(short)), "--harness", "opencode",
                           "--provider", "fakeprovider", "--model", "fake-model"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=WITHIN * 3)
    said = done.stdout + done.stderr
    assert "SAFE-2" in said and "could be read" in said, said
    assert done.returncode != 0, said
    kept = list((home / "runs").glob("*/run.json")) if (home / "runs").is_dir() else []
    assert kept == [], f"a refused attempt left a record: {kept}"
    assert "checked the sandbox of run" in log.read_text(), "the check was not the launcher's"


# --- the same refusal, without a launcher, when it is the ASKER'S sandbox that stopped the check ------

THE_ASKERS_OWN = ("a file could not be written inside the delegate's work area (sandbox-exec said: "
                  "sandbox-exec: sandbox_apply: Operation not permitted)")


def _refused(failed):
    from pathlib import Path

    from routemark import sandbox
    from routemark.errors import Refusal

    nowhere = Path("/nonexistent-rm-0924")
    with pytest.raises(Refusal) as raised:
        sandbox.check_it_holds(nowhere / "p", nowhere / "r", nowhere / "o", probed_by=lambda *_: list(failed))
    return raised.value


def test_a_check_this_commands_own_sandbox_stopped_says_so_and_never_points_at_open():
    """`sandbox_apply: Operation not permitted` is sandbox-exec inside a sandbox of the asker's own.

    SAFE-2 still stops -- nothing can be checked, so nothing starts -- but the words
    must not blame Routemark's profile or macOS, and must not send the user to
    `containment = "open"`, a false reason to lower containment.
    """
    refusal = _refused([THE_ASKERS_OWN])
    assert refusal.requirement == "SAFE-2"
    said = refusal.message + "\n" + refusal.next_action
    assert 'containment = "open"' not in said, said
    assert "routemark launcher install" in refusal.next_action, said
    assert "outside" in refusal.next_action, said


def test_a_profile_that_does_not_hold_still_says_what_it_always_said():
    refusal = _refused(["a file outside the work area could be read from inside"])
    assert refusal.requirement == "SAFE-2"
    assert 'containment = "open"' in refusal.next_action and "sw_vers" in refusal.next_action
