"""OpenCode 2.0 on a sandboxed project (ROU-181): SAFE-1 and SETUP-2, held as the harness changed shape.

The founder's direction, in his words (ROU-181, 2026-10-17): "A user upgrades a tool and Routemark stops
with no way through; telling users to downgrade is unacceptable ... an absolute stop is not acceptable."
And on 2026-10-18: "No new setting": Routemark reads OpenCode's own `debug paths`; the stop says which
command ran, what shape it printed, what was needed, and the way through.

What the real OpenCode 2.0.31 printed and did is docs/reviews/night-2026-10-18/MEASURE-PA.md: `auth list`
became a table that names no file, and the logins moved into OpenCode's own database, which a private
home's new database never imports the old file into. So on 2.0 the sandboxed delegate is given none of the
user's logins, and that is SAID, never a stop.

Held here, each by its own test:

* on 2.0's shape a sandboxed run starts, inside the sandbox, and says it has none of the user's logins;
* a credential in `auth list`'s table is never said by `discover` (SETUP-2: a login's name is said, never
  a value; SAFE-4: what a harness printed goes through the remover);
* when the harness's own command does not name what a sandboxed run needs, the stop says which command
  Routemark ran and tells the user to run it;
* `discover` says, of a harness that cannot run on a sandboxed project, that it is for open projects only.

Driven the way a user drives it, through the command line on a pretend machine and the fake harness in
2.0's shapes (`shape=2` in its fake.conf, pinned to the real one in
tests/test_fake_harness_matches_the_real_one.py). Every sentence matched is spelt in
`tests/support/routemark_driver.py`.

Written with its module, in `tests/guarantees/` until the founder accepts it. Run with each mechanism
taken out and watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds those
breaks.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from test_sandbox_guarantees import a_project, needs_the_real_sandbox  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

SYNTHETIC_KEY = "AKIA" + ("QWERTY" * 3)[:16]  # built here: no secret-shaped literal in the file
PRIME_FAKE = REPO / "tests" / "fakes" / "bin" / "prime-agent"


def _opencode_2(machine: Machine, **settings) -> None:
    machine.install_fake_harness()
    (machine.bin / "fake.conf").write_text(
        "".join(f"{name}={value}\n" for name, value in {"version": "2.0.31", "shape": "2", **settings}.items()))


@needs_the_real_sandbox
def test_safe_1_a_sandboxed_run_on_opencode_2_starts_and_says_it_has_none_of_your_logins(machine):
    _opencode_2(machine)
    repo = a_project(machine, "fenced", "sandboxed")
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, (
        f"a sandboxed run on OpenCode 2's shape did not start:\n{done.stdout}\n{done.stderr}")
    assert (Path(account["copy"]) / WHAT_THE_FAKE_DELEGATE_WRITES).is_file(), \
        "the delegate did not do its work in its copy"
    assert routemark.said_it_runs_with_none_of_your_logins(done, "opencode"), (
        f"the run did not say it has none of the user's logins:\n{done.stdout}")


def test_setup_2_a_credential_in_auth_lists_table_is_never_said_by_discover(machine):
    _opencode_2(machine, loginname=f"Fake {SYNTHETIC_KEY}")
    done = routemark.discover_plain(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "opencode" in done.stdout, "a witness: discover said nothing about the harness at all"
    assert SYNTHETIC_KEY not in done.stdout + done.stderr, (
        f"a credential in auth list's table was said by discover:\n{done.stdout}")


def test_safe_1_the_stop_says_which_command_it_ran_and_tells_the_user_to_run_it(machine):
    _opencode_2(machine, paths="nodata")
    repo = a_project(machine, "fenced", "sandboxed")
    done = routemark.delegate_said(machine, repo)
    assert routemark.problem(done), f"expected a plain problem:\n{done.stdout}\n{done.stderr}"
    assert routemark.the_stop_named_the_command_it_ran(done, "opencode debug paths"), (
        f"the stop did not say which command it ran:\n{done.stdout}\n{done.stderr}")


def test_safe_1_discover_says_a_harness_that_cannot_run_sandboxed_is_for_open_projects_only(machine):
    machine.install_fake_harness()
    shutil.copy2(PRIME_FAKE, machine.bin / "prime-agent")
    # A Prime that cannot run sandboxed: one whose `--help` lists no `prompt` command, so its adapter has
    # no answer (the Pi round, track M: Prime's adapter answers by what Prime itself names).
    (machine.bin / "fake-prime.conf").write_text("prompt=absent\n")
    done = routemark.discover_plain(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not routemark.said_it_runs_on_open_projects_only(done, "opencode"), (
        f"a harness that can run sandboxed was said to be for open projects only:\n{done.stdout}")
    assert routemark.said_it_runs_on_open_projects_only(done, "prime"), (
        f"discover did not say prime runs on open projects only:\n{done.stdout}")
