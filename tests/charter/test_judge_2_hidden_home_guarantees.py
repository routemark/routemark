"""JUDGE-2 and JUDGE-3: on a SANDBOXED project a hidden check starts in a fresh, EMPTY home of its own.

The founder, 2026-09-27 (docs/requirements.md, "Founder answers, 2026-09-27", first row): "yes, a
fresh empty home for the hidden checks only. The cost is accepted: a hidden check loses any cache
an earlier check filled." The project's own checks run first, and they run code the delegate wrote.
They used to share their private home and temporary directory with the hidden checks, kept between
checks and between judgements, so what a project check left there was what a hidden check's own
`git` or `python3` read first. That private home is a sandboxed project's: on an OPEN project the
checks never had one and run in the user's own home, and the hidden checks still do.

Written with its module, in `tests/guarantees/` until the founder accepts it. Like the other
guarantee tests these drive Routemark the way a user does -- through its command line, on a pretend
machine under `scratch.SHORT` (short paths; on macOS `/private/tmp`, outside the per-user temporary
directory), against the
fake harness -- and nothing here spells a path inside the state home: where a hidden check's home
was is read off what the hidden check itself printed. The sandboxed half runs the REAL
`/usr/bin/sandbox-exec`; a machine that cannot have it SKIPS and says why.

Nothing is planted but a harmless marker: a project check writes a plain text file holding the
word "marker" into its own HOME, TMPDIR and each XDG_* directory it has, and a hidden check prints
where its own are and lists them. Each test was run with the mechanism taken out and watched to
fail on its own assertion; `tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import os
import shutil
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

# Every variable a check's home is made of: the home, the temporary directory, zsh's prefix for its
# temporary files, and the XDG directories. What a check prints of them is `NAME=value` lines.
WHERE = 'env | grep -E "^(HOME|TMPDIR|TMPPREFIX|XDG_[A-Z_]*)="'
# A project check: the marker into its own HOME, TMPDIR and every XDG_* directory it has, then where
# they are.
PLANT = ('for d in "$HOME" "$TMPDIR" $(env | sed -n "s/^XDG_[A-Z_]*=//p"); do '
         'mkdir -p "$d" && echo marker > "$d/marker.txt"; done; ' + WHERE)
# A hidden check: where its own are, then what is in each of them, as `IN NAME: entry`. zsh's
# prefix names files IN a directory, so that directory is what is listed for it.
LOOK = (WHERE + '; for v in HOME TMPDIR TMPPREFIX $(env | sed -n "s/^\\(XDG_[A-Z_]*\\)=.*/\\1/p"); do '
        'eval d=\\"\\$$v\\"; [ -n "$d" ] || continue; [ "$v" = TMPPREFIX ] && d=$(dirname "$d"); '
        'ls -A "$d" 2>/dev/null | sed "s|^|IN $v: |"; done')
NAMES = ("HOME", "TMPDIR", "TMPPREFIX", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
         "XDG_STATE_HOME")


@pytest.fixture
def machine():
    where = Path(tempfile.mkdtemp(dir=SHORT, prefix="rm-hh-"))
    try:
        yield Machine(where)
    finally:
        shutil.rmtree(where, ignore_errors=True)


def _env(machine) -> dict[str, str]:
    """The pretend machine's environment, with a temporary directory of its own.

    On an open project a check's TMPDIR is the user's, so the marker would otherwise land in this
    machine's real per-user temporary directory.
    """
    tmp = machine.tmp / "users-tmp"
    tmp.mkdir(exist_ok=True)
    return {**machine.env(), "TMPDIR": str(tmp)}


def _delegated(machine, containment, checks, hidden):
    machine.install_fake_harness()
    repo = machine.new_repo()
    added = routemark.add_project(machine, repo, containment=containment, env=_env(machine))
    assert added.returncode == 0, added.stdout + added.stderr
    routemark.set_checks(repo, checks, containment=containment)
    done, account = routemark.delegate(machine, repo, env=_env(machine),
                                       hidden=routemark.hidden_acceptance(machine, hidden))
    assert done.returncode == 0, done.stdout + done.stderr
    return repo, account


def _judged(machine, account):
    done, found = routemark.judge(machine, account["run"], env=_env(machine))
    assert done.returncode == 0, done.stdout + done.stderr
    return found


def where_they_are(check) -> dict[str, str]:
    """What a check printed of where its home, temporary directory and XDG directories are."""
    assert check["exit_code"] == 0, check
    return {name: value for name, _, value in (line.partition("=") for line in check["output"].splitlines())
            if name in NAMES or name.startswith("XDG_")}


def what_is_in(check) -> dict[str, list[str]]:
    """What a LOOK check listed in each of them, by name."""
    found: dict[str, list[str]] = {}
    for line in check["output"].splitlines():
        if line.startswith("IN "):
            name, _, entry = line[3:].partition(": ")
            found.setdefault(name, []).append(entry)
    return found


def its_own_directory(check) -> Path:
    """The directory a hidden check's home was made in: the one its HOME and TMPDIR share."""
    said = where_they_are(check)
    home, tmp = Path(said["HOME"]), Path(said["TMPDIR"])
    assert home.parent == tmp.parent, said
    return home.parent


# --- (a) and (b): nothing a project check left is in a hidden check's home --------------------------


def _nothing_a_project_check_left(machine, containment):
    _, account = _delegated(machine, containment, [PLANT], [LOOK])
    found = _judged(machine, account)
    (planted,), (looked,) = found["checks"], found["hidden_checks"]
    theirs, its = where_they_are(planted), where_they_are(looked)
    for name in ("HOME", "TMPDIR"):
        assert its[name] != theirs[name], f"the hidden check's {name} is the project checks' {name}: {its[name]}"
    assert set(NAMES) <= set(its), f"the hidden check was not given all of its own: {its}"
    for name in NAMES:
        assert its[name] != theirs.get(name), \
            f"the hidden check's {name} is the project checks' {name}: {its[name]}"
    assert what_is_in(looked) == {}, \
        f"the hidden check's own home holds what a project check left: {what_is_in(looked)}"
    for name, value in its.items():
        if name.startswith("XDG_"):
            assert value.startswith(its["HOME"] + "/"), f"the hidden check's {name} is outside its home: {value}"


@needs_a_sandbox
def test_judge_2_a_hidden_checks_home_holds_nothing_a_project_check_left_on_a_sandboxed_project(machine):
    _nothing_a_project_check_left(machine, "sandboxed")


def test_judge_2_on_an_open_project_a_hidden_check_runs_in_the_home_the_projects_checks_have(machine):
    """An open project's checks never had a private home: they run in the user's own, and so do the
    hidden ones, as they did before JUDGE-2's fresh home (which is for a sandboxed project, where the
    project checks' private home persists). An empty home here would take away the user's own tools'
    homes: modules installed with `pip install --user`, the git identity, uv's cache and Pythons."""
    _, account = _delegated(machine, "open", [PLANT], [LOOK])
    found = _judged(machine, account)
    (planted,), (looked,) = found["checks"], found["hidden_checks"]
    assert where_they_are(looked)["HOME"] == where_they_are(planted)["HOME"], \
        f"on an open project the hidden check was not given the home the project's checks have: {looked}"
    assert "marker.txt" in what_is_in(looked).get("HOME", []), \
        f"on an open project the hidden check did not see what the project check left in its home: {looked}"


# --- (c): two hidden checks, two homes --------------------------------------------------------------

FIRST = 'echo first > "$HOME/first.txt"; echo first > "$TMPDIR/first.txt"; ' + WHERE


def _two_hidden_checks_two_homes(machine, containment):
    _, account = _delegated(machine, containment, [], [FIRST, LOOK])
    first, second = _judged(machine, account)["hidden_checks"]
    assert where_they_are(first)["HOME"] != where_they_are(second)["HOME"], \
        "two hidden checks in one judgement were given the same home"
    assert what_is_in(second) == {}, \
        f"the second hidden check's home holds what the first wrote: {what_is_in(second)}"


@needs_a_sandbox
def test_judge_2_two_hidden_checks_get_two_homes_on_a_sandboxed_project(machine):
    _two_hidden_checks_two_homes(machine, "sandboxed")


# --- (d): judged twice ------------------------------------------------------------------------------

LEAVES = LOOK + '; echo was-here > "$HOME/left-by-a-hidden-check.txt"'


def _judged_twice(machine, containment):
    _, account = _delegated(machine, containment, [], [LEAVES])
    for _ in range(2):
        (looked,) = _judged(machine, account)["hidden_checks"]
        assert "left-by-a-hidden-check.txt" not in what_is_in(looked).get("HOME", []), \
            "a file a hidden check wrote in an earlier judgement was in its home in the next"
    assert what_is_in(looked) == {}, what_is_in(looked)


@needs_a_sandbox
def test_judge_2_a_hidden_check_judged_again_starts_empty_on_a_sandboxed_project(machine):
    _judged_twice(machine, "sandboxed")


# --- (e): nothing is left afterwards, a failed check's included --------------------------------------


# Go's module cache is stored read-only, and a tree like it is what a check can leave in its home.
READ_ONLY = LEAVES + '; mkdir -p "$HOME/x/y" && echo marker > "$HOME/x/y/marker.txt" && chmod -R a-w "$HOME/x"'


def _nothing_left(machine, containment):
    _, account = _delegated(machine, containment, [], [LEAVES, LEAVES + "; exit 3", READ_ONLY])
    ran = _judged(machine, account)["hidden_checks"]
    assert [check["exit_code"] for check in ran] == [0, 3, 0], ran
    for check in ran:
        check = {**check, "exit_code": 0}  # where it was is what it printed, whatever it exited with
        where = its_own_directory(check)
        assert not os.path.lexists(where), f"a hidden check's home was left behind after the judgement: {where}"


@needs_a_sandbox
def test_judge_2_no_hidden_checks_home_is_left_after_the_judgement_on_a_sandboxed_project(machine):
    _nothing_left(machine, "sandboxed")


# --- (f): the project's own checks keep the home they have ------------------------------------------

READS_BACK = 'cat "$HOME/marker.txt" "$TMPDIR/marker.txt"; ' + WHERE


def _the_project_checks_share_theirs(machine, containment):
    _, account = _delegated(machine, containment, [PLANT, READS_BACK], [LOOK])
    planted, read_back = _judged(machine, account)["checks"]
    assert read_back["exit_code"] == 0 and read_back["output"].splitlines()[:2] == ["marker", "marker"], \
        f"a project check no longer sees what an earlier project check wrote in its home: {read_back}"
    assert where_they_are(planted) == where_they_are(read_back)


@needs_a_sandbox
def test_judge_2_the_projects_checks_keep_the_home_they_share_on_a_sandboxed_project(machine):
    _the_project_checks_share_theirs(machine, "sandboxed")


# --- (g): merge's catch-up does the same ------------------------------------------------------------


def _merged_after_the_user_landed_work(machine, containment):
    repo, account = _delegated(machine, containment, [PLANT], [LOOK])
    found = _judged(machine, account)
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"], env=_env(machine))
    assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    (repo / "landed.txt").write_text("the user's own work\n")
    for step in (["add", "landed.txt"], ["commit", "-q", "-m", "The user landed work meanwhile"]):
        subprocess.run(["git", *step], cwd=repo, env=machine.env(), check=True, capture_output=True)
    done, _ = routemark.merge(machine, account["run"], env=_env(machine))
    assert done.returncode == 0, done.stdout + done.stderr
    caught = routemark.caught_up(machine, account["run"])
    return caught["checks"], caught["hidden_checks"]


def _caught_up(machine, containment):
    (planted,), (looked,) = _merged_after_the_user_landed_work(machine, containment)
    theirs, its = where_they_are(planted), where_they_are(looked)
    assert its["HOME"] != theirs["HOME"] and its["TMPDIR"] != theirs["TMPDIR"], \
        f"on the combined tree the hidden check was given the project checks' home: {its}"
    assert what_is_in(looked) == {}, \
        f"on the combined tree the hidden check's home holds what a project check left: {what_is_in(looked)}"
    assert not os.path.lexists(its_own_directory(looked)), "the catch-up left a hidden check's home behind"


@needs_a_sandbox
def test_judge_2_merges_catch_up_gives_its_hidden_checks_a_fresh_home_on_a_sandboxed_project(machine):
    _caught_up(machine, "sandboxed")


def test_judge_2_merges_catch_up_runs_its_hidden_checks_in_the_projects_checks_home_on_an_open_project(machine):
    (planted,), (looked,) = _merged_after_the_user_landed_work(machine, "open")
    assert where_they_are(looked)["HOME"] == where_they_are(planted)["HOME"], \
        f"on an open project the catch-up's hidden check was not given the project checks' home: {looked}"
    assert "marker.txt" in what_is_in(looked).get("HOME", []), \
        f"on an open project the catch-up's hidden check did not see the project check's marker: {looked}"
