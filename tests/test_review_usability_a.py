"""Review of Track A of the usability round (ROU-93), 2026-10-05: one claim of the new skill text,
tested against the code as it stands on `work/round-usability-a`.

The loop skill's step 1 now says: "Else `delegate` takes the one that last did work on this
project, else on this machine (did work, not passed review): the first time on a project, say
which and from where (`discover --project <dir>` shows both), ask once; a yes stands."

So a Controller is to NAME the remembered delegate before it launches, reading it off
`routemark discover --project <dir>`. `delegate` picks it by `discover.default_combination`: the
combination with the latest per-project `last_used` on this project. `discover` prints this
project's track record in alphabetical order, never ranked (`cli._worked`), and its `used before:`
lines carry each combination's MACHINE-wide last use. When two combinations have done work on the
project and the earlier of them has since worked on another project, nothing `discover` prints
singles out the one `delegate` will take, and the only times it prints point at the other one.

The last assertion was first on the order of those `used before:` times, and was moved (the round of
2026-10-08, ROU-94) to the one line the founder's answer adds, "One printed line; no stop, setting,
default or `--json` key": a line does not and should not change a machine-wide time.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _a_project(machine, name):
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def test_discover_project_says_which_remembered_delegate_delegate_will_take(machine):
    machine.install_fake_harness()
    p = _a_project(machine, "p")
    q = _a_project(machine, "q")

    # fake-model works on P, then fake-model-two works on P, then fake-model works on Q.
    for repo, model in ((p, "fake-model"), (p, "fake-model-two"), (q, "fake-model")):
        done, _ = routemark.delegate(machine, repo, harness="opencode", provider="fakeprovider", model=model)
        assert done.returncode == 0

    shown = routemark._run(machine, "discover", "--project", str(p))
    assert shown.returncode == 0, shown.stdout + shown.stderr

    # What `delegate` takes on P with no flags: fake-model-two, the last that worked on P.
    said = routemark.delegate_said(machine, p, harness=None, provider=None, model=None)
    assert said.returncode == 0, said.stdout + said.stderr
    top = said.stdout.splitlines()[0]
    assert "fake-model-two" in top and "this project" in top, top

    # The only times `discover --project` prints are the `used before:` lines, machine-wide. (They
    # are said to the minute, and fake-model's machine-wide time is its later run on Q, so they
    # either tie or point at fake-model: both leave the Controller unable to say "which".)
    used_before = re.findall(r"used before: opencode fakeprovider/(\S+) \(([^)]*)\)", shown.stdout)
    assert len(used_before) == 2, shown.stdout
    # The skill sends the Controller to `discover --project` to say "which and from where" before
    # the launch: ONE line of it names the combination `delegate` takes on this project, in the
    # words `delegate`'s own first line names it by (the combination, where the choice came from,
    # the run), and names no other as that.
    takes = [line for line in shown.stdout.splitlines() if "`routemark delegate`" in line]
    assert len(takes) == 1, (
        "discover --project does not single out the delegate `delegate` will take: no one line of it "
        f"says which, and its `used before:` times are {used_before}, but delegate took fake-model-two."
        f"\n--- discover --project said ---\n{shown.stdout}\n--- delegate's first line ---\n{top}")
    chosen = top.split(": using ", 1)[1]
    assert chosen in takes[0], f"{takes[0]}\n--- delegate's first line ---\n{top}"
    assert re.findall(r"fake-model[a-z-]*", takes[0]) == ["fake-model-two"], takes[0]
