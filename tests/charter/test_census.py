"""The census: three pinned counts. Charter principle 9, "Small".

Every refusal, every kind of record and every setting a user must supply is a
cost. Adding one fails here until the founder raises the count. An agent never
edits this file: a failure is fixed by changing the product or by a question in
docs/questions-for-founder.md.

What the product must provide for the census to read it:

* a class named `Refusal`, anywhere in the package: the only way Routemark
  declines to do what it was asked. Its first argument is a literal
  requirement ID.
* a declaration of the kinds of record kept in the state home, which
  tests/support/routemark_driver.py knows how to find:
  kind -> {field with a fixed set of values -> those values}.

The source scans are tripwires for an honest mistake. They cannot see a stop
that is dressed as something else; review and the end-to-end tests cover that.
"""

from __future__ import annotations

import ast
import importlib
import pytest
import routemark_driver as routemark

from conftest import package_dir, parsed_sources, requirement_kinds

# --- 1. Refusals -----------------------------------------------------------

# Refusals a user can meet BEFORE a delegate launches on an OPEN project, by
# requirement, with the most places each may be raised from.
#   INST-2   the state home holds something that is not ours: never read or
#            written; the user is told and asked where to keep state.
# DELEG-3 (attempts on a project run side by side) is not here: nothing about
# it waits or refuses.
BEFORE_LAUNCH_ON_AN_OPEN_PROJECT = {"INST-2": 1, "DELEG-12": 2}

# Refusals that can only be met after launch (judging, merging), or only on a
# project that is not open, unrestricted and attended.
ELSEWHERE = {
    "DELEG-6",
    "JUDGE-1",
    "JUDGE-2",
    "SAFE-4",
    "SAFE-5",
    "MERGE-1",
    "MERGE-2",
    "MERGE-4",  # 1a, after launch
    "POL-1",  # a 1b setting value used before 1b exists; never on an open project
    "DECIDE-5",
    "POL-2",
    "SAFE-1",
    "SAFE-2",
    "SAFE-3",
    "SAFE-7",
    "SAFE-8",  # 1b
    "JUDGE-3",
    "JUDGE-5",
    "JUDGE-6",
    "AUTO-4",  # 1b
    "TEAM-5",  # a floor the organisation pinned, met at the merge: his edit of 2026-10-18
}


def _refusal_classes(trees) -> set[str]:
    names = {"Refusal"}
    grew = True
    while grew:
        grew = False
        for _, tree in trees:
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name not in names:
                    bases = {
                        getattr(b, "id", getattr(b, "attr", None)) for b in node.bases
                    }
                    if bases & names:
                        names.add(node.name)
                        grew = True
    return names


def _refusal_sites() -> list[tuple[str, str | None]]:
    trees = parsed_sources()
    classes = _refusal_classes(trees)
    sites = []
    for path, tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", None))
                if name in classes:
                    first = node.args[0] if node.args else None
                    rid = (
                        first.value
                        if isinstance(first, ast.Constant)
                        and isinstance(first.value, str)
                        else None
                    )
                    sites.append((f"{path.name}:{node.lineno}", rid))
            if (
                isinstance(node, ast.Raise)
                and isinstance(node.exc, ast.Name)
                and node.exc.id in classes
            ):
                sites.append((f"{path.name}:{node.lineno}", None))
    return sites


def test_every_refusal_names_its_requirement():
    known = requirement_kinds()
    for where, rid in _refusal_sites():
        assert (
            rid is not None
        ), f"{where}: a Refusal must name a requirement ID as a literal first argument"
        assert (
            rid in known
        ), f"{where}: {rid} is not a requirement in docs/requirements.md"


def test_refusals_before_launch_on_an_open_project_are_pinned():
    """Principle 1, FIX-1. Pinned at 1 place. A new one needs the founder."""
    counts: dict[str, int] = {}
    for where, rid in _refusal_sites():
        if rid in ELSEWHERE or rid is None:
            continue
        assert (
            rid in BEFORE_LAUNCH_ON_AN_OPEN_PROJECT
        ), f"{where}: a refusal for {rid} is new. A new hard stop is the founder's decision."
        counts[rid] = counts.get(rid, 0) + 1
    for rid, count in counts.items():
        assert (
            count <= BEFORE_LAUNCH_ON_AN_OPEN_PROJECT[rid]
        ), f"{rid} is refused from {count} places"


def test_a_refusal_is_the_only_way_to_stop():
    """Process exits live in one file, so a stop cannot hide from the census as a bare exit."""
    exiting = set()
    for path, tree in parsed_sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", None))
                if name in {"exit", "_exit", "SystemExit", "quit"}:
                    exiting.add(path.name)
            if (
                isinstance(node, ast.Raise)
                and getattr(node.exc, "id", None) == "SystemExit"
            ):
                exiting.add(path.name)
    assert len(exiting) <= 1, f"process exits are spread over {sorted(exiting)}"


# --- 2. Records and their statuses -------------------------------------------

# Kinds of record kept in the state home, and their fields that take one of a
# fixed set of values, with how many values.
#   used     DISC-2   what this machine has set up and used for real work
#   runs     MEAS-1   one per run: contract, what was used, usage, verdict, attribution
#   skills   SKILL-5, SETUP-5  skills kept per machine, a harness skill with its report
#   organisations TEAM-2   connections, delivery receipts and the kept briefing, per organisation
# There is no record of routes, readiness, certification or approval (DECIDE-4, POL-5).
RECORD_KINDS = {
    "used": {},
    "runs": {"verdict": 3, "attribution": 4, "category": 5, "containment": 3},  # JUDGE-4, FIX-6; TEAM-1 format 5
    "skills": {},
    "organisations": {},
    "closed": {},  # the index of closed tasks (the speed round, the founder's 2 A of 2026-10-14)
    "wake": {},  # OBS-9: the wake record beside each run, written only by the launcher (the founder's 5 A of 2026-10-16)
}


def _declared_kinds() -> dict:
    package_dir()
    try:
        return routemark.record_kinds()
    except (ImportError, AttributeError):
        missing = True
    if missing:
        pytest.fail("the kinds of record are not declared yet (INST-2)", pytrace=False)


def test_kinds_of_record_and_their_statuses_are_pinned():
    """Principle 9, DECIDE-4, POL-5. Pinned at 6 kinds and 4 status fields (the finding category and a run's
    containment: the founder's yes to TEAM-1 format 5, 2026-10-18)."""
    declared = {
        kind: {field: len(values) for field, values in fields.items()}
        for kind, fields in _declared_kinds().items()
    }
    extra_kinds = set(declared) - set(RECORD_KINDS)
    assert (
        not extra_kinds
    ), f"new kinds of record: {sorted(extra_kinds)}. This is the founder's decision."
    for kind, fields in declared.items():
        for field, count in fields.items():
            assert (
                field in RECORD_KINDS[kind]
            ), f"{kind}.{field} is a new status. This is the founder's decision."
            assert (
                count <= RECORD_KINDS[kind][field]
            ), f"{kind}.{field} has grown to {count} values"


def test_the_state_home_holds_only_declared_records(machine):
    """INST-2: whatever a delegation leaves in the state home is a declared kind.

    Besides the record kinds, the home may hold one file, its layout marker,
    and one directory, the working area for private copies, which is reclaimed
    (MERGE-3), not kept.
    """
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, _ = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    declared = set(_declared_kinds()) | set(
        importlib.import_module("routemark.state").ENDPOINTS
    )
    others = [p for p in machine.state.iterdir() if p.name not in declared]
    assert (
        len([p for p in others if not p.is_dir()]) <= 1
    ), f"undeclared files in the state home: {others}"
    assert (
        len([p for p in others if p.is_dir()]) <= 1
    ), f"undeclared directories in the state home: {others}"
    kept = {p.name for p in machine.state.iterdir()} & declared
    assert {
        "runs",
        "used",
    } <= kept, (
        f"MEAS-1 and DISC-2: a run and what was used are remembered; found {kept}"
    )


# --- 3. Settings a user must supply ------------------------------------------

# Pinned at 0. Every question has a default and no environment variable is required.


def test_no_setting_is_required(machine):
    """INST-1, POL-1: a project is added and a task delegated with nothing typed and nothing exported."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    env = machine.env()
    del env["ROUTEMARK_HOME"]  # the default location, under the pretend HOME
    added = routemark.add_project(machine, repo, env=env)
    assert added.returncode == 0, added.stdout + added.stderr
    done, _ = routemark.delegate(machine, repo, env=env)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (
        not machine.state.exists()
    ), "state went somewhere other than the default home"
    kept = [p for p in machine.user_home.rglob("*") if p.is_file()]
    assert (
        kept
    ), "with no ROUTEMARK_HOME nothing was kept under the user's home (INST-2)"


def test_no_required_environment_variable():
    """What a command acts on (a project, a task) is an argument, not a setting."""
    required = []
    for path, tree in parsed_sources():
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Subscript)
                and isinstance(node.ctx, ast.Load)
                and getattr(node.value, "attr", getattr(node.value, "id", None))
                == "environ"
            ):
                required.append(
                    f"{path.name}:{node.lineno} reads a required environment variable"
                )
    assert not required, required
