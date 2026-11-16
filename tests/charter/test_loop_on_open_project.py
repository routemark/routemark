"""From nothing to a delegation, on an open project, with nothing certified first.

Protects DISC-1, DISC-4, DECIDE-4, DELEG-2, DELEG-4, FIX-1, FIX-2, INST-3.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import routemark_driver as routemark


def _kept(directory: Path) -> str:
    """Everything written under a directory of the state home, as text."""
    return "\n".join(p.read_text(errors="replace") for p in sorted(directory.rglob("*")) if p.is_file())


def _launched_in(machine) -> list[Path]:
    return [Path(line[4:]).resolve() for line in machine.harness_log().splitlines() if line.startswith("cwd=")]


def test_discovery_finds_the_harness_on_an_empty_state_home(machine):
    """DISC-1: look at the machine and ask the harness. No list of what should be there."""
    machine.install_fake_harness(version="999.0.0")
    code, harnesses = routemark.discover(machine)
    assert code == 0
    harness = next((h for h in harnesses if h["name"] == "opencode"), None)
    assert harness is not None, harnesses
    assert harness["version"] == "999.0.0"
    assert any("fake-model" in m for m in harness["models"]), "the harness was not asked which models it has"


def test_discovery_with_no_harness_is_not_an_error(machine):
    """DISC-1, charter loop step 2: an empty machine is where setup starts, not a failure."""
    code, harnesses = routemark.discover(machine)
    assert code == 0
    assert harnesses == []


@pytest.mark.parametrize("version", ["999.0.0", "0.0.1", "not-even-a-version"])
def test_a_delegation_goes_whatever_version_the_harness_reports(machine, version):
    """DISC-4, FIX-1, DECIDE-4: nothing is compared, certified or registered before a run.

    An empty state home, a harness, provider and model never seen before, a
    version nobody tested. The real job is the test.
    """
    machine.install_fake_harness(version=version)
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    assert _launched_in(machine), "the harness was never launched"
    # DELEG-4: the run records what was actually used.
    assert account["harness"] == "opencode"
    assert account["version"] == version
    assert account["provider"] == "fakeprovider"
    assert account["model"] == "fake-model"
    # ...and keeps it: said once on the way out is not a record (MEAS-1, DISC-2).
    run_record = _kept(machine.state / "runs")
    for fact in ("opencode", version, "fakeprovider", "fake-model"):
        assert fact in run_record, f"the run record does not hold {fact!r}"
    assert "fake-model" in _kept(machine.state / "used"), "what worked here was not remembered"


def test_updating_the_harness_changes_nothing(machine):
    """INST-3, DISC-4: a second run after the harness's version changes goes like the first."""
    repo = machine.new_repo()
    machine.install_fake_harness(version="1.0.0")
    assert routemark.add_project(machine, repo).returncode == 0
    first, _ = routemark.delegate(machine, repo)
    machine.install_fake_harness(version="2.0.0")
    second, account = routemark.delegate(machine, repo)
    assert first.returncode == 0 and second.returncode == 0, second.stdout + second.stderr
    assert account["version"] == "2.0.0"


def test_the_delegate_works_in_a_private_copy(machine):
    """DELEG-2: the delegate is launched outside the real repository and never writes to it."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    status = ["git", "status", "--porcelain", "--ignored"]
    before = subprocess.run(status, cwd=repo, capture_output=True, text=True).stdout
    done, _ = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    launched = _launched_in(machine)
    assert launched, "the harness was never launched"
    for cwd in launched:
        assert not cwd.is_relative_to(repo.resolve()), f"the delegate ran inside the real repository: {cwd}"
        assert not repo.resolve().is_relative_to(cwd), f"the delegate ran above the real repository: {cwd}"
    assert "readme=A project." in machine.harness_log(), "the delegate was not given a copy of the project"
    assert subprocess.run(status, cwd=repo, capture_output=True, text=True).stdout == before
    assert not (repo / "delegate-output.txt").exists()


@pytest.mark.parametrize(
    ("fail", "its_own_words"),
    [("not-logged-in", "Error: not authenticated. Run 'opencode auth login'."),
     ("garbage", "zxqv: unexpected wibble in frobnicator")],
)
def test_a_failure_to_start_comes_back_as_the_facts_never_a_bare_refusal(machine, fail, its_own_words):
    """FIX-2: Routemark states what it saw and names no cause. Never a bare refusal.

    The exit code, that the run did no work, the harness's own words quoted as
    data, and where the full record is. The cause is the Controller's to name.
    """
    machine.install_fake_harness(fail=fail)
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode != 0
    assert routemark.refused(done) is None, "a failure to start became a hard stop"
    assert account["exit_code"] not in (0, None)
    assert account["session"] is None and account["usage"] is None, "the run did work"
    assert "diagnosis" not in account, "a cause was named"
    assert "attribution" not in account, "Routemark attributed the failure by itself (FIX-6)"
    kept_log = Path(account["log"])
    assert its_own_words in kept_log.read_text(), "the kept log does not hold what the harness said"
    said = routemark.progress_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    assert f'"{its_own_words}"' in said.stdout, "the harness's own words are not quoted"
    assert str(kept_log) in said.stdout, "where the full record is was not said"
    assert "did no work" in said.stdout


def test_a_missing_harness_is_said_as_what_it_is_with_what_to_do_next(machine):
    """FIX-2, charter loop step 5: a harness that is not on this machine is a fact Routemark reads
    exactly, said as what it is, with what to do next. Never a dead end."""
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode != 0
    assert routemark.refused(done) is None, "a missing harness became a hard stop"
    assert account.get("harness_not_found") is True, "the record does not say the harness was not found"
    assert "diagnosis" not in account and "attribution" not in account
    said = routemark.progress_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    assert "opencode was not found on this machine's PATH" in said.stdout
    assert "routemark discover" in said.stdout, "what to do next was not said"
