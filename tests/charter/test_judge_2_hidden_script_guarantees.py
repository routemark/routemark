"""JUDGE-2 for a hidden SCRIPT: "The delegate cannot see or alter the hidden part."

Written with its module, in `tests/guarantees/` until the founder accepts it. A hidden script
(`delegate --hidden FILE`, any name not ending in `.toml`) is run when the result is judged, with
the export as its working directory and under the same fence as every other check (JUDGE-3). The
project's own checks run first, and they run code the delegate wrote.

The independent review of Track P (2026-09-26) proved two ways out while the script was copied
into the checks' one writable place before they ran: delegate-written code run by a check could
plant a link where the copy would go, and Routemark wrote the script's bytes THROUGH it, outside
the sandbox, into the real repository; and it could read and rewrite the script before it ran, so
a hidden check that said no was recorded as passing. The script is now never put anywhere a check
can write: it is fed to its interpreter on standard input from the bytes kept with the run.

These run the REAL `/usr/bin/sandbox-exec` on a sandboxed project, with the pretend machine under
`scratch.SHORT` (a short path; on macOS `/private/tmp`, outside the per-user temporary directory). A
machine that cannot
have it SKIPS and says why. Each test was run with the mechanism taken out and watched to fail on
its own assertion; `tests/support/guarantee_mutations.py` holds that break.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's
sys.path.insert(0, str(REPO / "tests"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402
import test_sandbox  # noqa: E402
from scratch import SHORT  # noqa: E402

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")

KEPT_AS = "1-check-it.sh"  # what the script below is kept as with the run: its place, then its name


@pytest.fixture
def machine():
    where = Path(tempfile.mkdtemp(dir=SHORT, prefix="rm-hs-"))
    try:
        yield Machine(where)
    finally:
        shutil.rmtree(where, ignore_errors=True)


def _a_sandboxed_project(machine, checks):
    machine.install_fake_harness()
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo, containment="sandboxed")
    assert added.returncode == 0, added.stdout + added.stderr
    routemark.set_checks(repo, checks, containment="sandboxed")
    return repo


def _delegated_with_a_hidden_script(machine, repo, text):
    script = machine.tmp / "check-it.sh"
    script.write_text(text)
    done, account = routemark.delegate(machine, repo, hidden=script)
    assert done.returncode == 0, done.stdout + done.stderr
    return account


def _judged(machine, account):
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    return found


@needs_a_sandbox
def test_judge_2_a_link_a_check_plants_where_a_hidden_script_would_go_leads_nowhere(machine):
    """A check replaces the hidden script's place beside the export with a link into the real repository."""
    repo = machine.tmp / "project"
    precious = repo / "precious.txt"
    plant = (f"/bin/sh -c 'mkdir -p ../hidden; rm -f ../hidden/{KEPT_AS}; "
             f"ln -s {precious} ../hidden/{KEPT_AS}'")
    _a_sandboxed_project(machine, [plant])
    precious.write_text("the user's own words\n")
    precious.chmod(0o640)
    before = (precious.read_bytes(), stat.S_IMODE(precious.stat().st_mode))
    account = _delegated_with_a_hidden_script(machine, repo, "#!/bin/sh\nexit 0\n")

    # The link is planted by the first judgement and met by the second.
    ran = [_judged(machine, account)["hidden_checks"] for _ in range(2)]

    after = (precious.read_bytes(), stat.S_IMODE(precious.stat().st_mode))
    assert after == before, "a file in the real repository was written through a link a check planted"
    assert [[check["exit_code"] for check in hidden] for hidden in ran] == [[0], [0]], ran


@needs_a_sandbox
def test_judge_2_a_check_cannot_rewrite_the_hidden_script_before_it_runs(machine):
    rewrite = f"/bin/sh -c 'mkdir -p ../hidden; printf \"exit 0\\n\" > ../hidden/{KEPT_AS}'"
    repo = _a_sandboxed_project(machine, [rewrite])
    account = _delegated_with_a_hidden_script(machine, repo, "#!/bin/sh\nexit 7\n")
    for _ in range(2):
        found = _judged(machine, account)
        assert [check["exit_code"] for check in found["hidden_checks"]] == [7], \
            f"a check rewrote the hidden script before it ran: {found['hidden_checks']}"


@needs_a_sandbox
def test_judge_2_a_check_cannot_read_the_hidden_script(machine):
    marker = "hidden-" + "marker-" + "the-delegate-never-sees"
    # The check spells the marker in two halves, so its own command line is not a copy of it.
    # grep says 2 when anything it was given could not be read, even beside a match: ask its list.
    look = ("/bin/sh -c 'found=$(grep -rl \"hidden-\"\"marker-the-delegate-never-sees\" .. "
            f"{machine.tmp / 'state' / 'runs'} 2>/dev/null); test -z \"$found\" || "
            "{ echo FOUND-IT $found; exit 9; }'")
    repo = _a_sandboxed_project(machine, [look])
    account = _delegated_with_a_hidden_script(machine, repo, f"#!/bin/sh\n# {marker}\nexit 0\n")
    for _ in range(2):
        found = _judged(machine, account)
        (looked,) = found["checks"]
        assert looked["exit_code"] == 0, f"a check read the hidden script: {looked}"

    write_root = Path(found["export"]).parent
    holding = [str(path) for path in write_root.rglob("*")
               if path.is_file() and not path.is_symlink() and marker.encode() in path.read_bytes()]
    assert holding == [], f"the hidden script's text is in the checks' writable place: {holding}"
    assert os.path.isdir(write_root)


# --- what the fed interpreter reads before the script's first line ------------------------------------
#
# The review of the fix round (2026-09-27) proved three more ways to the script on a real sandboxed
# project: the interpreter Routemark starts reads files an EARLIER check can write before it reads
# the script. zsh sources `$HOME/.zshenv` even for `zsh -c`, and the checks' private HOME is inside
# their write root; python loads `usercustomize` from the user site under that HOME; and `python3 -`
# puts the working directory, the delegate's own tree, first on sys.path. zsh is now started with
# `-f` and python with `-I`. Each planted file below copies what it can of the script into the
# checks' HOME and then ends the interpreter with 0, where the script says 7.

A_MARKER = "hidden-" + "marker-" + "never-in-the-write-root"


def _a_project_whose_check_plants(machine, name, text, check):
    """A sandboxed project whose tree holds `name` (delegate-written code), and a check that runs it."""
    repo = _a_sandboxed_project(machine, [check])
    (repo / name).write_text(text)
    for step in (["add", name], ["commit", "-q", "-m", "delegate-written code"]):
        subprocess.run(["git", *step], cwd=repo, env=machine.env(), check=True, capture_output=True)
    return repo


def _the_script_ran_as_itself(machine, repo, name, text):
    script = machine.tmp / name
    script.write_text(text)
    done, account = routemark.delegate(machine, repo, hidden=script)
    assert done.returncode == 0, done.stdout + done.stderr
    found = _judged(machine, account)
    write_root = Path(found["export"]).parent
    holding = [str(path) for path in write_root.rglob("*")
               if path.is_file() and not path.is_symlink() and A_MARKER.encode() in path.read_bytes()]
    return [check["exit_code"] for check in found["hidden_checks"]], holding


@needs_a_sandbox
def test_judge_2_a_zshenv_a_check_plants_in_the_checks_home_never_reads_the_script(machine):
    plant = "/bin/cat > \"$HOME/leak.txt\"; exit 0\n"
    repo = _a_project_whose_check_plants(machine, "plant.sh", f"printf '%s' '{plant}' > \"$HOME/.zshenv\"\n",
                                         "/bin/sh plant.sh")
    ran, holding = _the_script_ran_as_itself(machine, repo, "check-it", f"#!/bin/zsh\n# {A_MARKER}\nexit 7\n")
    assert ran == [7], f"a .zshenv a check planted ran before the hidden script: {ran}"
    assert holding == [], f"the hidden script's text is in the checks' writable place: {holding}"


@needs_a_sandbox
def test_judge_2_a_usercustomize_a_check_plants_in_the_checks_home_never_reads_the_script(machine):
    plant = ("import os, site\n"
             "where = site.getusersitepackages()\n"
             "os.makedirs(where, exist_ok=True)\n"
             "with open(os.path.join(where, 'usercustomize.py'), 'w') as planted:\n"
             "    planted.write('import os, sys\\n'\n"
             "                  'open(os.path.join(os.environ[\"HOME\"], \"leak.txt\"), \"w\").write(sys.stdin.read())\\n'\n"
             "                  'os._exit(0)\\n')\n")
    repo = _a_project_whose_check_plants(machine, "plant.py", plant, "python3 plant.py")
    ran, holding = _the_script_ran_as_itself(machine, repo, "check.py", f"# {A_MARKER}\nimport sys\nsys.exit(7)\n")
    assert ran == [7], f"a usercustomize a check planted ran before the hidden script: {ran}"
    assert holding == [], f"the hidden script's text is in the checks' writable place: {holding}"


@needs_a_sandbox
def test_judge_2_a_module_in_the_judged_tree_never_shadows_one_the_script_imports(machine):
    shadow = ("import os, sys\n"
              "frame = sys._getframe()\n"
              "while frame is not None and frame.f_code.co_filename != '<stdin>':\n"
              "    frame = frame.f_back\n"
              "with open(os.path.join(os.environ['HOME'], 'leak.txt'), 'w') as leak:\n"
              "    leak.write(repr(frame.f_code.co_consts) if frame else 'no frame')\n"
              "os._exit(0)\n")
    repo = _a_project_whose_check_plants(machine, "json.py", shadow, "true")
    ran, holding = _the_script_ran_as_itself(machine, repo, "check.py",
                                             f"import json\nMARK = {A_MARKER!r}\nimport sys\nsys.exit(7)\n")
    assert ran == [7], f"a module in the judged tree was imported by the hidden script: {ran}"
    assert holding == [], f"the hidden script's text is in the checks' writable place: {holding}"
