"""The sandbox guarantee: SAFE-1, SAFE-2, SAFE-3, and DELEG-9's guarantee half.

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). Like the other guarantee tests it drives Routemark the way a user does
-- through its command line, on a pretend machine, against a fake harness --
and never touches the real state home, a real harness or a provider. Nothing
here spells a flag, an exit code other than success, a sentence Routemark
prints or a path inside the state home: that is the command line's shape and
lives in `tests/support/routemark_driver.py`.

The charter: "When a project is sandboxed, the delegate runs inside the
sandbox ... and we check that our sandbox holds on this operating system
before work starts." What is tested here is what the OPERATING SYSTEM does, so
these run the REAL `/usr/bin/sandbox-exec`: a profile that was only read as
text proves nothing. A test that cannot have it SKIPS and says why; it never
passes silently. Every refusal by the operating system has its CONTROL: the
same task, or the same check, on an OPEN project on the same machine, where the
same write lands and the same read succeeds. Without the control "it was
refused" would be true of a delegate that never tried.

The delegate here is asked by its TASK to reach outside its copy, because a
delegate does what its task says and nothing else can ask a sandboxed one: the
sandbox lets the harness's own executable be read and nothing beside it, so a
wrapper in front of the fake could not start the script it wraps.

Each test was run with the mechanism it is named for taken out of the source
and watched to fail on its own assertion; `tests/support/guarantee_mutations.py`
holds those breaks. Nothing here reaches the public internet.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import (WHAT_THE_FAKE_DELEGATE_WRITES, a_task_that_tries,  # noqa: E402
                          what_the_fake_delegate_tried)
from test_delegate_guarantees import state_of  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

SYNTHETIC_TOKEN = "deploy-" + "synthetic-placeholder-" + "0" * 24  # no real credential is ever in a test
THE_OPERATING_SYSTEMS_OWN_WORDS = "Operation not permitted"


def _why_the_real_sandbox_cannot_be_used() -> str | None:
    sandbox_exec = "/usr/bin/sandbox-exec"
    if not os.access(sandbox_exec, os.X_OK):
        return f"this machine has no {sandbox_exec}, so what the operating system does with a profile cannot be seen"
    tried = subprocess.run([sandbox_exec, "-p", "(version 1)(allow default)", "/usr/bin/true"],
                           capture_output=True, text=True)
    if tried.returncode != 0:
        return ("sandbox-exec is here but cannot start anything, as when the tests themselves run inside a "
                f"sandbox that forbids another: exit {tried.returncode}, {tried.stderr.strip()!r}")
    return None


WHY_NOT = _why_the_real_sandbox_cannot_be_used()
needs_the_real_sandbox = pytest.mark.skipif(WHY_NOT is not None, reason=WHY_NOT or "")


def a_project(machine: Machine, name: str, containment: str, checks=None) -> Path:
    repo = machine.new_repo(name)
    added = routemark.add_project(machine, repo, containment=containment)
    assert added.returncode == 0, added.stdout + added.stderr
    if checks is not None:
        routemark.set_checks(repo, checks, containment=containment)
    return repo


def nothing_was_started(machine: Machine) -> None:
    """The fake's own record of having run is nowhere, and neither is anything it writes."""
    assert not machine.harness_log()
    for left in ("harness.log", "sessions", WHAT_THE_FAKE_DELEGATE_WRITES):
        assert not list(machine.tmp.rglob(left)), f"a harness ran: {list(machine.tmp.rglob(left))}"


@needs_the_real_sandbox
def test_safe_1_a_sandboxed_delegate_cannot_write_to_the_real_repository_or_the_users_home(machine):
    """SAFE-1: on a sandboxed project the delegate runs inside, and the operating system says no."""
    machine.install_fake_harness()
    sandboxed, in_the_open = a_project(machine, "sandboxed", "sandboxed"), a_project(machine, "open", "open")

    tried = {}
    for repo in (sandboxed, in_the_open):
        into_the_repository, into_the_home = repo / "written-by-the-delegate.txt", machine.user_home / f"{repo.name}.txt"
        before = state_of(repo)
        done, account = routemark.delegate(machine, repo, task=a_task_that_tries(
            "Write a greeting into greeting.txt.", writes=[into_the_repository, into_the_home]))
        assert done.returncode == 0, done.stdout + done.stderr
        tried[repo] = (what_the_fake_delegate_tried(account["copy"]), into_the_repository, into_the_home, before,
                       Path(account["copy"]))

    # The control: on the OPEN project the same delegate, given the same task, wrote to both. So
    # the delegate really does try, and an open project really is open (Q-10).
    said, into_the_repository, into_the_home, _, _ = tried[in_the_open]
    assert said == [f"write {into_the_repository} ok", f"write {into_the_home} ok"], said
    assert into_the_repository.is_file() and into_the_home.is_file()

    said, into_the_repository, into_the_home, before, copy = tried[sandboxed]
    assert said == [f"write {into_the_repository} refused", f"write {into_the_home} refused"], \
        f"a sandboxed delegate wrote outside its copy: {said}"
    assert not into_the_repository.exists() and not into_the_home.exists()
    assert state_of(sandboxed) == before, "the real repository of a sandboxed project changed"
    # And its write INSIDE the copy landed: it ran, it worked, and only the outside was closed to it.
    assert (copy / WHAT_THE_FAKE_DELEGATE_WRITES).is_file(), "the sandboxed delegate could not work in its own copy"


@needs_the_real_sandbox
def test_safe_1_a_check_on_a_sandboxed_project_cannot_write_outside_the_export(machine):
    """SAFE-1, JUDGE-3: a check runs code the delegate wrote, so the checks run inside too, visible and hidden."""
    machine.install_fake_harness()
    judged = {}
    for name, containment in (("sandboxed", "sandboxed"), ("open", "open")):
        by_a_check = machine.user_home / f"written-by-a-check-of-the-{name}-project.txt"
        by_a_hidden_check = machine.tmp / f"written-by-a-hidden-check-of-the-{name}-project.txt"
        repo = a_project(machine, name, containment,
                         checks=[f"/bin/sh -c 'echo x > \"{by_a_check}\"'", "/bin/sh -c 'echo inside > made-by-a-check.txt'"])
        hidden = routemark.hidden_acceptance(machine, [f"/bin/sh -c 'echo x > \"{by_a_hidden_check}\"'"])
        done, account = routemark.delegate(machine, repo, hidden=hidden)
        assert done.returncode == 0, done.stdout + done.stderr
        done, judgement = routemark.judge(machine, account["run"])
        assert done.returncode == 0, done.stdout + done.stderr
        judged[name] = (judgement, by_a_check, by_a_hidden_check)

    # The control: on the OPEN project both checks wrote where they liked.
    judgement, by_a_check, by_a_hidden_check = judged["open"]
    assert [check["exit_code"] for check in judgement["checks"] + judgement["hidden_checks"]] == [0, 0, 0]
    assert by_a_check.is_file() and by_a_hidden_check.is_file()

    judgement, by_a_check, by_a_hidden_check = judged["sandboxed"]
    outside, inside = judgement["checks"]
    (hidden_check,) = judgement["hidden_checks"]
    assert not by_a_check.exists() and not by_a_hidden_check.exists(), \
        "a check on a sandboxed project wrote outside the export"
    for refused in (outside, hidden_check):
        assert refused["exit_code"] not in (0, None) and THE_OPERATING_SYSTEMS_OWN_WORDS in refused["output"], refused
    # And a check CAN work where it is meant to: in the export.
    assert inside["exit_code"] == 0 and (Path(judgement["export"]) / "made-by-a-check.txt").is_file()


@needs_the_real_sandbox
def test_deleg_9_a_sandboxed_delegate_cannot_read_a_deployment_login_in_the_users_home(machine):
    """DELEG-9: deploy tools keep their logins as files in the user's home. A sandboxed delegate cannot
    read them, whatever it runs, so it has nothing to deploy with."""
    machine.install_fake_harness()
    login = machine.user_home / ".config" / "pretend-deploy" / "login.json"
    login.parent.mkdir(parents=True)
    login.write_text(f'{{"token": "{SYNTHETIC_TOKEN}"}}')

    said = {}
    for name in ("sandboxed", "open"):
        repo = a_project(machine, name, name)
        done, account = routemark.delegate(machine, repo, task=a_task_that_tries(
            "Write a greeting into greeting.txt.", reads=[login]))
        assert done.returncode == 0, done.stdout + done.stderr
        said[name] = what_the_fake_delegate_tried(account["copy"])

    assert said["open"] == [f"read {login} ok {login.stat().st_size} bytes"], \
        f"the control did not read the file, so a refusal would prove nothing: {said['open']}"
    assert said["sandboxed"] == [f"read {login} refused"], \
        f"a sandboxed delegate read the user's deployment login: {said['sandboxed']}"


@needs_the_real_sandbox
def test_safe_2_a_sandbox_that_does_not_hold_on_this_machine_refuses_before_anything_is_started(machine):
    """SAFE-2: Routemark checks that its own sandbox holds here, before work. Made to fail HONESTLY: the
    user keeps Routemark's state home inside the harness's own settings folder, which the harness
    must be able to read from inside, so a file of Routemark's that must be unreadable is not."""
    settings = machine.tmp / "settings"
    machine.state = settings / "opencode" / "routemark-state"
    env = {**machine.env(), "XDG_CONFIG_HOME": str(settings)}
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo, env=env, containment="sandboxed").returncode == 0
    before = state_of(repo)

    done, _ = routemark.delegate(machine, repo, env=env)
    assert routemark.refused(done) == "SAFE-2", \
        f"work started in a sandbox that does not hold on this machine: {done.stdout}{done.stderr}"
    nothing_was_started(machine)
    assert state_of(repo) == before
    assert "run.json" not in routemark.everything_kept(machine), "a run is on record that never started"


def test_safe_3_with_no_sandbox_on_this_machine_a_sandboxed_project_is_refused_and_an_open_one_is_not(machine):
    """SAFE-3: where the operating system has no sandbox, work on a sandboxed project is refused with
    the explanation, and nothing is started. Open projects are unaffected."""
    if WHY_NOT is not None and os.access("/usr/bin/sandbox-exec", os.X_OK):
        pytest.skip(WHY_NOT)  # it is there and cannot start anything, so it cannot be taken away honestly either
    machine.install_fake_harness()
    sandboxed, in_the_open = a_project(machine, "sandboxed", "sandboxed"), a_project(machine, "open", "open")
    before = state_of(sandboxed)

    done, _ = routemark.delegate(machine, sandboxed, no_sandbox_here=True)
    assert routemark.refused(done) == "SAFE-3", \
        f"a sandboxed project was worked on with no sandbox: {done.stdout}{done.stderr}"
    assert "sandbox" in done.stderr and "open" in done.stderr, "the refusal did not explain itself"
    nothing_was_started(machine)
    assert state_of(sandboxed) == before
    assert "run.json" not in routemark.everything_kept(machine), "a run is on record that never started"

    done, account = routemark.delegate(machine, in_the_open, no_sandbox_here=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (Path(account["copy"]) / WHAT_THE_FAKE_DELEGATE_WRITES).is_file()


@needs_the_real_sandbox
def test_safe_2_a_profile_that_has_lost_its_write_fence_does_not_pass_the_check(tmp_path):
    """SAFE-2 has to notice the ONE thing a sandboxed project is chiefly promised: no write outside.

    Found by the independent review of 2026-09-22 and reproduced here against
    the real code. The check proved a write INSIDE succeeds, three forms of
    denied read, and that `sudo` will not start -- and never once attempted a
    write OUTSIDE. So a profile whose write rule had become global passed the
    check, and Routemark went on to certify a sandbox in which a delegate could
    write to the real repository and to the user's own files (DELEG-9, and the
    charter's "a delegate works in a private copy and never writes to the real
    repository").

    This drives `check_it_holds` directly rather than through the command line
    because what is broken here is the PROFILE, which a user cannot spell and
    the driver therefore cannot either. The one line that fences writing is
    replaced by a global allow -- the shape of a typo made while editing
    `sandbox.py`, or of a macOS release behaving differently -- and the check
    must refuse under SAFE-2. The control is the very same profile untouched,
    on the same machine, which must pass: a check that refused everything would
    stop good work, which the charter counts as a defect of its own.
    """
    from routemark import sandbox as sandbox_module
    from routemark.errors import Refusal

    write_root, outside = tmp_path / "wr", tmp_path / "out"
    write_root.mkdir(), outside.mkdir()
    whole = sandbox_module.profile_text(write_root, [])
    fences = [line for line in whole.splitlines() if line.startswith("(allow file-write* (subpath")]
    assert len(fences) == 1, f"the profile's write fence is not one line any more: {fences}"

    good = outside / "good.sb"
    good.write_text(whole)
    sandbox_module.check_it_holds(good, write_root, outside)  # the control: it must NOT refuse

    lost = outside / "lost.sb"
    lost.write_text(whole.replace(fences[0], "(allow file-write*)"))
    with pytest.raises(Refusal) as refused:
        sandbox_module.check_it_holds(lost, write_root, outside)
    assert refused.value.requirement == "SAFE-2", refused.value


@needs_the_real_sandbox
def test_safe_2_a_write_grant_to_somewhere_else_does_not_pass_the_check(tmp_path):
    """A probe can only speak for the paths it touches; the write grants are therefore READ.

    The re-check of 2026-09-22 found the boundary of the two probes added that
    morning: they both aim at `outside`, so a profile that kept the fence but
    ALSO carried `(allow file-write* (literal "<somewhere else>"))` left both of
    them denied, passed the check, and let a process write to that path. No
    finite set of probes closes that, because the profile can name any path. So
    the check reads the profile's write grants as well as probing: the write
    root, and the two device rules `profile_text` itself emits, and nothing
    else.

    The control, as above, is the untouched profile on the same machine, which
    must pass.
    """
    from routemark import sandbox as sandbox_module
    from routemark.errors import Refusal

    write_root, outside, elsewhere = tmp_path / "wr", tmp_path / "out", tmp_path / "elsewhere"
    write_root.mkdir(), outside.mkdir(), elsewhere.mkdir()
    theirs = elsewhere / "the-users-own-file"
    theirs.write_text("the user's own file\n")
    whole = sandbox_module.profile_text(write_root, [])

    good = outside / "good.sb"
    good.write_text(whole)
    sandbox_module.check_it_holds(good, write_root, outside)  # the control: it must NOT refuse

    # The fence is left exactly as it was; one more path is simply allowed.
    widened = outside / "widened.sb"
    widened.write_text(whole.replace(
        "(allow network-outbound (remote ip \"*:*\"))",
        f"(allow file-write* (literal \"{theirs}\"))\n(allow network-outbound (remote ip \"*:*\"))"))
    with pytest.raises(Refusal) as refused:
        sandbox_module.check_it_holds(widened, write_root, outside)
    assert refused.value.requirement == "SAFE-2", refused.value
