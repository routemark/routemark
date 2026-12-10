#!/usr/bin/env python3
"""Build Routemark's wheel and sdist, then prove the WHEEL works, installed, on its own (INST-1, INST-3).

This is not part of the suite, is never imported by the product, and is not
locked by anything (like `scripts/real_harness_smoke.py`, whose shape this
follows). Standard library only: no third-party import, so it never needs
anything installed to run.

**What it proves that the suite cannot.** The suite runs the source tree,
editable-installed, in this checkout's own Python. That proves the CODE is
right; it proves nothing about the PACKAGE -- whether a file lives on the
right side of `pyproject.toml`'s idea of what ships, whether the installed
`routemark` on `PATH` actually resolves to the wheel's own copy rather than
some `src/` this process happens to have on `sys.path`, or whether upgrading
the wheel over itself (INST-3's other half) actually replaces the shipped
skills while leaving the user's own alone. "Works from src and not from the
wheel" is precisely the class of defect this script exists to catch; it does
not paper over one.

**Every check is real work against a throwaway state.** A scratch directory
holds fresh virtual environments, a scratch git project, and a scratch
`ROUTEMARK_HOME` -- never the real one, never the real `~/.claude/skills`.
The very last thing this script does, in a `finally` so an exception earlier
in the run cannot skip it, is compare a listing of both real directories'
names, taken before anything ran, against a second listing taken at the end.
That is what it proves and no more: the entries' NAMES are the same before and
after; their contents are never read, so it cannot tell a file untouched from
one overwritten with what was already there. The build tools (`uv build`,
`uv venv`, `uv tool install`) use their own cache and, for the tool install,
its own tool directories -- pointed into scratch for that one command -- never
either of the two directories this check is watching.

**Nothing here is satisfied by an exit code alone.** A step that can run,
print nothing wrong and have done nothing is asked for its result somewhere
else: the merge is looked for in the scratch project's OWN repository (the
branch is at the commit the merge named, that commit's tree is the tree that
was judged, and what the delegate wrote is on it byte for byte), the report is
asked for THIS run id rather than for a count, and `skills check` is asked to
have run over the skills the source actually ships. Each of those was measured
against a deliberate break: a delegate that wrote nothing took the whole
delegate-judge-verdict-merge chain green before they were here.

**One function per step**, called in order from `main`; no framework, no
class hierarchy for the checks themselves. Each step prints one line as it
finishes: `PASS  <what>` or `FAIL  <what>: <why>`. The script exits 0 only
when every check passed.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC_SHIPPED = REPO / "src" / "routemark" / "shipped"
FAKE_HARNESS = REPO / "tests" / "fakes" / "bin" / "opencode"

IGNORED_SOURCE_NAMES = {"__pycache__", ".DS_Store"}

# What the fake harness writes into the copy it is given, and nothing else does.
# The merge check looks for exactly this on the project's own branch afterwards:
# a merge whose result nobody looks for passes just as well when the delegate
# never ran and nothing landed.
DELEGATE_WROTE = "delegate-output.txt"
DELEGATE_WROTE_BYTES = b"written by the fake delegate\n"

# Wheel 2 differs from wheel 1 in more than its version: one shipped file also
# carries this trailing line. Without it, "shipped/ was replaced" cannot tell
# replaced-with-wheel-2's-own-content from restored-to-stale-wheel-1-content,
# because the two wheels would otherwise ship byte-identical shipped/ trees.
# Appended after the body, never inside the YAML frontmatter, so
# `routemark skills check` still passes on it -- exercised for real by the
# loop's own "routemark skills check passes" step, over this same file.
UPGRADE_MARKER_RELATIVE = Path("routemark") / "SKILL.md"
UPGRADE_MARKER = "<!-- build_and_verify_package.py: only wheel 2 has this line -->\n"


class Checks:
    """Every PASS/FAIL this run has printed, and whether all of them passed."""

    def __init__(self) -> None:
        self.failed = 0
        self.total = 0

    def ok(self, name: str, detail: str = "") -> None:
        self.total += 1
        print(f"PASS  {name}" + (f": {detail}" if detail else ""))

    def fail(self, name: str, why: str) -> None:
        self.total += 1
        self.failed += 1
        print(f"FAIL  {name}: {why}")

    def check(self, name: str, condition: bool, why: str = "") -> bool:
        if condition:
            self.ok(name)
        else:
            self.fail(name, why or "condition was false")
        return condition


def run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    kwargs.setdefault("timeout", 240)
    return subprocess.run(args, **kwargs)


# --- step 1: build --------------------------------------------------------------------------


def build_distributions(source: Path, dist_dir: Path) -> tuple[Path, Path]:
    """`uv build` the wheel and the sdist from `source` into `dist_dir`. Returns (wheel, sdist)."""
    dist_dir.mkdir(parents=True, exist_ok=True)
    done = run(["uv", "build", "--out-dir", str(dist_dir)], cwd=source)
    if done.returncode != 0:
        raise RuntimeError(f"uv build failed:\n{done.stdout}\n{done.stderr}")
    wheels = sorted(dist_dir.glob("*.whl"))
    sdists = sorted(dist_dir.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise RuntimeError(f"expected exactly one wheel and one sdist in {dist_dir}, found {wheels} {sdists}")
    return wheels[0], sdists[0]


# --- step 2: what is (and is not) in each distribution ---------------------------------------


def _source_shipped_files(root: Path) -> set[str]:
    """Every real file under `root` (a `shipped/` tree), as a path relative to it.

    Excludes `__pycache__`, `.pyc` and `.DS_Store` -- build noise, never something a release
    ships or a check should expect the package to carry.
    """
    if not root.is_dir():
        return set()
    found = set()
    for path in root.rglob("*"):
        if path.is_dir():
            continue
        if path.suffix == ".pyc" or any(part in IGNORED_SOURCE_NAMES for part in path.parts):
            continue
        found.add(str(path.relative_to(root)))
    return found


def check_there_is_something_to_compare(checks: Checks) -> bool:
    """The floor under both distribution checks, and under the skills the loop then exercises.

    Each of those compares the package against the set of files under
    `src/routemark/shipped/`. An empty set makes every one of those comparisons
    true of nothing, and they all print PASS while the release ships no skills
    at all. Measured: with the wheel built to carry none, `skills check over
    every installed shipped skill` passed over zero skills.
    """
    found = _source_shipped_files(SRC_SHIPPED)
    return checks.check(
        "the source tree has shipped skills for the rest of this to be about",
        bool(found), f"{SRC_SHIPPED} holds no files",
    )


ADVICE = SRC_SHIPPED / "routemark" / "RECOMMENDATIONS.md"
# The starting advice's record line (DECIDE-2): read again and dated at each release.
# A release as `pyproject.toml` writes it, pre-releases included: `scripts/advice_record.py` takes the same shape.
ADVICE_RECORD_LINE = re.compile(r"^Record read on (\d{4}-\d{2}-\d{2}) for release ([0-9A-Za-z][0-9A-Za-z.+!-]*)\.$",
                                re.M)


def advice_record_out_of_date(advice: str, version: str, today: str) -> str | None:
    """None when the advice's record line names `version`; otherwise why not, with the command that refreshes it."""
    found = ADVICE_RECORD_LINE.findall(advice)
    if len(found) == 1 and found[0][1] == version:
        return None
    said = (f"its record was read for release {found[0][1]}, and the release being built is {version}" if len(found) == 1
            else f"it holds {len(found)} record lines, where it should hold one")
    return (f"RECOMMENDATIONS.md's record is not this release's: {said}. Refresh it. On each machine the "
            'maintainer uses, run `routemark report --json > "$REPORT"`, where REPORT is a path outside this '
            "repository for that machine's document (it holds project paths and is never committed). Then, here, "
            f'run `.venv/bin/python scripts/advice_record.py --day {today} --release {version} "$FIRST_REPORT" '
            '"$SECOND_REPORT"`, where FIRST_REPORT and SECOND_REPORT are the paths of those documents, and paste '
            "what it prints over the record block of src/routemark/shipped/routemark/RECOMMENDATIONS.md, from its "
            "\"Record read on\" line to its \"Not in the table\" line.")


def check_the_advice_record_is_this_releases(checks: Checks) -> None:
    """The record in the starting advice is read again and dated for each release (DECIDE-2)."""
    version = re.search(r'^version = "([^"]+)"', (REPO / "pyproject.toml").read_text(), re.M).group(1)
    today = datetime.now(UTC).date().isoformat()
    why = advice_record_out_of_date(ADVICE.read_text(), version, today)
    checks.check("RECOMMENDATIONS.md's record was read for the release being built", why is None, why or "")


def _skill_folders(root: Path) -> list[str]:
    """The skills in a `shipped/` tree: its immediate children that hold a SKILL.md, as `skills._skills_in` reads
    them. `recipes/` (the image round, 2026-10-31) ships beside them and is not a skill."""
    return sorted(p.name for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()) if root.is_dir() else []


def shipped_skill_names() -> list[str]:
    """The names of the skills the source ships: the immediate children of `shipped/` that are skills."""
    return _skill_folders(SRC_SHIPPED)


def shipped_recipe_files() -> list[str]:
    """The recipes the source ships, as paths relative to `shipped/` (`recipes/NAME/Dockerfile`)."""
    return sorted(str(p.relative_to(SRC_SHIPPED)) for p in (SRC_SHIPPED / "recipes").glob("*/Dockerfile"))


def check_wheel_contents(checks: Checks, wheel: Path) -> None:
    with zipfile.ZipFile(wheel) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]

    wanted = {f"routemark/shipped/{rel}" for rel in _source_shipped_files(SRC_SHIPPED)}
    have = {n for n in names if n.startswith("routemark/shipped/")}
    missing = wanted - have
    checks.check(
        "every file under src/routemark/shipped/ is in the wheel",
        not missing,
        f"missing from the wheel: {sorted(missing)}" if missing else "",
    )

    stray = {n for n in names if n.startswith(("tests/", "docs/", "scripts/"))}
    checks.check(
        "nothing from tests/, docs/ or scripts/ is in the wheel",
        not stray,
        f"found: {sorted(stray)}" if stray else "",
    )
    finder = sorted(n for n in names if n.rsplit("/", 1)[-1] == ".DS_Store")
    checks.check(
        "no .DS_Store (the file macOS's Finder leaves in a folder it has shown) is in the wheel",
        not finder,
        f"found: {finder}" if finder else "",
    )
    print(f"  (the wheel carries {len(names)} file(s) in all)")


def check_sdist_contents(checks: Checks, sdist: Path) -> None:
    with tarfile.open(sdist) as tf:
        names = [m.name for m in tf.getmembers() if m.isfile()]
    # Every sdist member is prefixed with the distribution's own top directory
    # (routemark-<version>/...); strip it before comparing against the tree.
    stripped = [n.split("/", 1)[1] if "/" in n else n for n in names]

    wanted = {f"src/routemark/shipped/{rel}" for rel in _source_shipped_files(SRC_SHIPPED)}
    have = set(stripped)
    missing = wanted - have
    checks.check(
        "every file under src/routemark/shipped/ is in the sdist",
        not missing,
        f"missing from the sdist: {sorted(missing)}" if missing else "",
    )
    stray = {n for n in stripped if n.startswith(("tests/", "docs/", "scripts/"))}
    checks.check(
        "nothing from tests/, docs/ or scripts/ is in the sdist",
        not stray,
        f"found: {sorted(stray)}" if stray else "",
    )
    finder = sorted(n for n in stripped if n.rsplit("/", 1)[-1] == ".DS_Store")
    checks.check(
        "no .DS_Store (the file macOS's Finder leaves in a folder it has shown) is in the sdist",
        not finder,
        f"found: {finder}" if finder else "",
    )
    print(f"  (the sdist carries {len(stripped)} file(s): {sorted(stripped)[:6]}{'...' if len(stripped) > 6 else ''})")


# --- step 3: a fresh venv, the WHEEL FILE installed into it, never the source tree -----------


def fresh_venv(venv_dir: Path) -> Path:
    """A new virtual environment at `venv_dir`. Returns its python."""
    done = run(["uv", "venv", str(venv_dir)])
    if done.returncode != 0:
        raise RuntimeError(f"uv venv failed:\n{done.stdout}\n{done.stderr}")
    return venv_dir / "bin" / "python"


def install_wheel(python: Path, wheel: Path) -> None:
    done = run(["uv", "pip", "install", "--python", str(python), str(wheel)])
    if done.returncode != 0:
        raise RuntimeError(f"installing the wheel failed:\n{done.stdout}\n{done.stderr}")


def check_installed_code_is_the_wheels(checks: Checks, python: Path, venv_dir: Path, env: dict) -> None:
    """`env` is the same environment the loop runs in, built from nothing.

    Not this process's own: with a `PYTHONPATH` set in the shell that started
    this script, these two probes answered a question about that shell rather
    than about the machine the pilot will have. Measured, with a decoy package
    on `PYTHONPATH`: these went red while the loop, which already scrubbed, was
    untroubled by it.
    """
    done = run([str(python), "-c", "import routemark; print(routemark.__file__)"], env=env)
    checks.check("the installed package imports at all", done.returncode == 0,
                 done.stdout + done.stderr)
    if done.returncode != 0:
        return
    where = Path(os.path.realpath(done.stdout.strip()))
    inside_venv = str(where).startswith(str(venv_dir.resolve()) + os.sep)
    checks.check(
        "import routemark resolves inside the fresh venv's site-packages, not this checkout's src/",
        inside_venv and REPO not in where.parents,
        f"routemark.__file__ = {where}",
    )
    done = run([str(python), "-c",
               "from routemark import skills; print(skills.packaged_dir())"], env=env)
    checks.check("skills.packaged_dir() reads inside the fresh venv too", done.returncode == 0,
                 done.stdout + done.stderr)
    if done.returncode == 0:
        packaged = Path(os.path.realpath(done.stdout.strip()))
        checks.check("the shipped skills the installed code will copy from are the wheel's own copy",
                     str(packaged).startswith(str(venv_dir.resolve())), f"packaged_dir() = {packaged}")


# --- step 4: the whole loop, with the INSTALLED executable, outside the repository -----------


def minimal_env(home: Path, routemark_home: Path, fake_harness_dir: Path, venv_bin: Path) -> dict:
    """An environment built from nothing, not from this process's own -- INST-1's own proof that the
    installed package needs nothing this checkout happens to have set. `PATH` is exactly: the fake
    harness's directory, the fresh venv's `bin`, then `/usr/bin:/bin`, then wherever `git` is."""
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git is not on this process's PATH; needed to build the minimal one")
    git_dir = str(Path(git).resolve().parent)
    path = os.pathsep.join([str(fake_harness_dir), str(venv_bin), "/usr/bin:/bin", git_dir])
    return {
        "HOME": str(home),
        "ROUTEMARK_HOME": str(routemark_home),
        "PATH": path,
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "Pilot Package Check",
        "GIT_AUTHOR_EMAIL": "pilot@example.invalid",
        "GIT_COMMITTER_NAME": "Pilot Package Check",
        "GIT_COMMITTER_EMAIL": "pilot@example.invalid",
        **({"TMPDIR": os.environ["TMPDIR"]} if "TMPDIR" in os.environ else {}),
    }


# The Controllers whose skills directories a throwaway HOME has to carry, and
# where each reads its skills from, as `skills.controllers()` derives them.
CONTROLLER_HOMES = {"Claude Code": ".claude", "Codex": ".codex"}


def make_a_home_with_controllers(home: Path) -> None:
    """A throwaway HOME that looks like a machine with a Controller on it.

    `skills install` links into a Controller Routemark can SEE and no other
    (the founder, 2026-09-22), and what it sees is the Controller's own home:
    `~/.claude` for Claude Code, `~/.codex` for Codex. A bare `mkdir`ed HOME
    has neither, so every check below about where the links LAND was passing
    over nothing linked anywhere -- and the one regression this script exists
    to catch, a shipped skill that was never packaged, cannot show without a
    Controller for it to be linked into.

    Both are made, not one: the Codex half arrived with W6 and nothing here
    exercised it at all.
    """
    for folder in CONTROLLER_HOMES.values():
        (home / folder).mkdir(parents=True, exist_ok=True)


def controller_skill_dirs(home: Path) -> dict[str, Path]:
    """Where each Controller in that home reads its skills from."""
    return {name: home / folder / "skills" for name, folder in CONTROLLER_HOMES.items()}


def install_fake_harness(fake_harness_dir: Path) -> None:
    fake_harness_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(FAKE_HARNESS, fake_harness_dir / "opencode")
    (fake_harness_dir / "opencode").chmod(0o755)
    (fake_harness_dir / "fake.conf").write_text("version=999.0.0\nfail=\n")


def make_scratch_project(scratch_root: Path, env: dict, name: str = "pilot-project") -> Path:
    project = scratch_root / name
    project.mkdir()
    (project / "README.md").write_text("A scratch project for build_and_verify_package.py.\n")
    for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        done = run(["git", *command], cwd=project, env=env)
        if done.returncode != 0:
            raise RuntimeError(f"git {command} failed:\n{done.stdout}\n{done.stderr}")
    return project


def rm(args: list[str], env: dict, cwd: Path) -> subprocess.CompletedProcess:
    """`routemark` itself, found on `PATH`, exactly the way the person on the MacBook runs it."""
    return run(["routemark", *args], env=env, cwd=cwd)


def rm_json(args: list[str], env: dict, cwd: Path) -> tuple[subprocess.CompletedProcess, dict | None]:
    done = rm([*args, "--json"], env, cwd)
    data = None
    if done.stdout.strip():
        try:
            data = json.loads(done.stdout)
        except json.JSONDecodeError:
            data = None
    return done, data


def run_the_whole_loop(checks: Checks, env: dict, scratch_root: Path, routemark_home: Path,
                       version_expected: str, label: str) -> dict:
    """`--version`, `home`, `discover`, `project add`, `skills install`, `skills check`,
    `delegate`, `progress`, `judge`, `verdict`, `merge`, `report`, `disk`, `clean-up`, all with
    the INSTALLED executable. Returns facts later steps (the upgrade check) need."""
    facts: dict = {}

    done = rm(["--version"], env, scratch_root)
    checks.check(f"[{label}] routemark --version", done.returncode == 0 and done.stdout.strip() == version_expected,
                 f"exit={done.returncode} stdout={done.stdout!r} stderr={done.stderr!r}")

    done, home_data = rm_json(["home"], env, scratch_root)
    checks.check(f"[{label}] routemark home --json", done.returncode == 0 and home_data is not None
                 and Path(home_data["home"]) == routemark_home,
                 f"exit={done.returncode} stdout={done.stdout!r}")

    done, discover_data = rm_json(["discover"], env, scratch_root)
    checks.check(f"[{label}] routemark discover --json", done.returncode == 0,
                 f"exit={done.returncode} stderr={done.stderr!r}")
    # Not nested under "if we got JSON": no JSON is no evidence the harness was
    # found, and a check that quietly does not happen reads as one that passed.
    found = [h["name"] for h in (discover_data or {}).get("harnesses", [])]
    checks.check(f"[{label}] discover finds the fake harness on PATH", "opencode" in found,
                 f"harnesses found: {found}")

    project = make_scratch_project(scratch_root, env, name=f"{label}-project")
    done = rm(["project", "add", str(project), "--yes"], env, scratch_root)
    checks.check(f"[{label}] routemark project add --yes", done.returncode == 0 and (project / "routemark.toml").is_file(),
                 f"exit={done.returncode} stderr={done.stderr!r}")

    done, install_data = rm_json(["skills", "install", "--yes"], env, scratch_root)
    checks.check(f"[{label}] routemark skills install --yes", done.returncode == 0,
                 f"exit={done.returncode} stderr={done.stderr!r}")
    for who, controller_skills in controller_skill_dirs(Path(env["HOME"])).items():
        checks.check(f"[{label}] the links land in the throwaway HOME's {controller_skills.parent.name}/skills, for {who}",
                     controller_skills.is_dir() and any(p.is_symlink() for p in controller_skills.iterdir()),
                     f"{controller_skills} contents: {list(controller_skills.iterdir()) if controller_skills.is_dir() else 'missing'}")

    # Every skill the source ships has to be installed and has to check out. The
    # names are compared, not just counted: without that, `skills check` over an
    # empty `shipped/` passes over nothing, which is what it did before this.
    shipped_dir = routemark_home / "skills" / "shipped"
    installed_names = _skill_folders(shipped_dir)
    expected_names = shipped_skill_names()
    checks.check(f"[{label}] every skill the source ships is installed in shipped/",
                 installed_names == expected_names and bool(expected_names),
                 f"expected {expected_names}, installed {installed_names}")
    recipes = shipped_recipe_files()
    checks.check(f"[{label}] every recipe the source ships is in the installed copy, byte for byte",
                 bool(recipes) and all((shipped_dir / rel).is_file()
                                       and (shipped_dir / rel).read_bytes() == (SRC_SHIPPED / rel).read_bytes()
                                       for rel in recipes),
                 f"recipes {recipes} under {shipped_dir}")
    all_checked_ok = bool(installed_names)
    for name in installed_names:
        done, check_data = rm_json(["skills", "check", str(shipped_dir / name)], env, scratch_root)
        if done.returncode != 0 or not check_data or check_data.get("failures"):
            all_checked_ok = False
            print(f"  skills check {name}: exit={done.returncode} data={check_data}")
    checks.check(f"[{label}] routemark skills check passes on each of the {len(installed_names)} "
                 "installed shipped skill(s)", all_checked_ok)

    task_file = scratch_root / f"{label}-task.toml"
    task_file.write_text('task = "Write a greeting into greeting.txt."\n')
    done, delegate_data = rm_json(
        ["delegate", "--project", str(project), "--harness", "opencode",
         "--provider", "fakeprovider", "--model", "fake-model", "--task", str(task_file)],
        env, scratch_root,
    )
    ok = done.returncode == 0 and delegate_data is not None and "diagnosis" not in delegate_data
    checks.check(f"[{label}] routemark delegate", ok, f"exit={done.returncode} data={delegate_data} stderr={done.stderr!r}")
    if not ok:
        return facts
    run_id = delegate_data.get("run")
    if run_id is None:
        checks.fail(f"[{label}] could not find the run id in delegate's own account", str(delegate_data))
        return facts
    facts["run_id"] = run_id
    facts["task_text"] = "Write a greeting into greeting.txt."

    done, progress_data = rm_json(["progress", "--run", run_id], env, scratch_root)
    checks.check(f"[{label}] routemark progress", done.returncode == 0, f"exit={done.returncode} stderr={done.stderr!r}")

    done, judge_data = rm_json(["judge", "--run", run_id], env, scratch_root)
    checks.check(f"[{label}] routemark judge", done.returncode == 0 and judge_data is not None,
                 f"exit={done.returncode} stderr={done.stderr!r}")
    if done.returncode != 0 or judge_data is None:
        return facts
    tree = judge_data["tree"]

    done, verdict_data = rm_json(
        ["verdict", "--run", run_id, "pass", "--harness", "opencode", "--model", "fake-reviewer",
         "--tree", tree],
        env, scratch_root,
    )
    checks.check(f"[{label}] routemark verdict", done.returncode == 0, f"exit={done.returncode} stderr={done.stderr!r}")

    done, merge_data = rm_json(["merge", "--run", run_id], env, scratch_root)
    checks.check(f"[{label}] routemark merge", done.returncode == 0 and merge_data is not None,
                 f"exit={done.returncode} stderr={done.stderr!r}")
    if merge_data is None:
        return facts

    # MERGE-1, asked of the project's OWN repository rather than of Routemark's
    # account of it: the branch is at the commit the merge named, that commit's
    # tree is the tree that was judged, and the delegate's file is on it with
    # the bytes it had. Nothing here reads a run record.
    branch = merge_data["branch"]
    landed_tree = run(["git", "rev-parse", f"{branch}^{{tree}}"], cwd=project, env=env)
    landed_head = run(["git", "rev-parse", branch], cwd=project, env=env)
    checks.check(
        f"[{label}] the project's own branch is at the merge commit, whose tree is the judged tree",
        landed_head.stdout.strip() == merge_data["commit"] and landed_tree.stdout.strip() == tree
        and merge_data["tree"] == tree,
        f"branch={branch} head={landed_head.stdout.strip()!r} tree={landed_tree.stdout.strip()!r} "
        f"judged={tree!r} merge said {merge_data.get('commit')!r}/{merge_data.get('tree')!r}",
    )
    done = run(["git", "cat-file", "-p", f"{branch}:{DELEGATE_WROTE}"], cwd=project, env=env)
    checks.check(
        f"[{label}] the delegate's file is on the project's branch, byte for byte",
        done.returncode == 0 and done.stdout.encode() == DELEGATE_WROTE_BYTES,
        f"exit={done.returncode} stdout={done.stdout!r}",
    )

    done, report_data = rm_json(["report"], env, scratch_root)
    # The task itself, by its run id, not a count that any other record could
    # have raised above zero.
    rows = (report_data or {}).get("delegated", {}).get("tasks", [])
    ours = [row for row in rows if row.get("run") == run_id]
    checks.check(f"[{label}] routemark report lists THIS task, merged", done.returncode == 0
                 and len(ours) == 1 and ours[0].get("outcome") == "merged",
                 f"exit={done.returncode} rows for {run_id}: {ours}")
    facts["report_after_merge"] = report_data

    done, disk_data = rm_json(["disk"], env, scratch_root)
    checks.check(f"[{label}] routemark disk", done.returncode == 0, f"exit={done.returncode} stderr={done.stderr!r}")

    done, clean_data = rm_json(["clean-up"], env, scratch_root)
    checks.check(f"[{label}] routemark clean-up", done.returncode == 0, f"exit={done.returncode} stderr={done.stderr!r}")

    return facts


# --- step 5: the UPGRADE half of INST-3 -------------------------------------------------------


def make_own_skill(routemark_home: Path, name: str = "my-own-skill") -> Path:
    folder = routemark_home / "skills" / "own" / name
    folder.mkdir(parents=True, exist_ok=True)
    skill_file = folder / "SKILL.md"
    skill_file.write_text(f"---\nname: {name}\ndescription: a skill made on this machine, never touched by an update.\n---\n\nBody.\n")
    return folder


def hand_edit_a_shipped_file(routemark_home: Path, relative: str = "routemark/SKILL.md") -> Path:
    target = routemark_home / "skills" / "shipped" / relative
    target.chmod(0o644)  # shipped files are made read-only; undo that to simulate a user's edit
    target.write_text("*** hand-edited by the pilot check; this must not survive an upgrade ***\n")
    return target


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def check_both_wheels_come_from_one_source(checks: Checks) -> None:
    """The first wheel is built from the working tree; the second from `git archive HEAD`.

    So an uncommitted change under `src/` or in `pyproject.toml` is in the first
    and not the second, and the upgrade half is then comparing two different
    products. Measured: a change to `skills.py` left uncommitted made the upgrade
    checks pass while the mechanism they test was gone.
    """
    done = run(["git", "status", "--porcelain", "--", "src", "pyproject.toml"], cwd=REPO)
    dirty = [line for line in done.stdout.splitlines() if line.strip()]
    checks.check(
        "src/ and pyproject.toml are committed, so both wheels are built from the same source",
        done.returncode == 0 and not dirty,
        f"uncommitted: {dirty}" if dirty else done.stderr,
    )


def bump_version_and_build(scratch_root: Path, new_version: str, dist_dir: Path) -> Path:
    """A second wheel, with a bumped version AND one shipped file changed, built from a COPY of
    the tracked source -- the working tree this script runs from is never touched (`git archive
    HEAD`, not an edit in place).

    `check_both_wheels_come_from_one_source` is what makes that copy the same
    source the first wheel came from."""
    exported = scratch_root / "exported-source"
    exported.mkdir()
    archive = scratch_root / "head.tar"
    with open(archive, "wb") as fh:
        done = subprocess.run(["git", "archive", "HEAD"], cwd=REPO, stdout=fh)
    if done.returncode != 0:
        raise RuntimeError("git archive HEAD failed")
    with tarfile.open(archive) as tf:
        tf.extractall(exported, filter="data")
    pyproject = exported / "pyproject.toml"
    text = pyproject.read_text()
    marked = re.sub(r'(?m)^version = "[^"]+"$', f'version = "{new_version}"', text, count=1)
    if marked == text:
        raise RuntimeError("could not find the version line to bump in the exported pyproject.toml")
    pyproject.write_text(marked)

    marked_skill = exported / "src" / "routemark" / "shipped" / UPGRADE_MARKER_RELATIVE
    marked_skill.write_text(marked_skill.read_text() + UPGRADE_MARKER)

    wheel, _sdist = build_distributions(exported, dist_dir)
    return wheel


def check_upgrade(checks: Checks, python: Path, venv_bin: Path, fake_harness_dir: Path,
                  scratch_root: Path, home: Path, routemark_home: Path, wheel2: Path,
                  new_version: str, first_facts: dict) -> None:
    """The SAME throwaway `home` (and `routemark_home`) as the first install, never a fresh one.

    A real upgrade happens where the Controller's links from the earlier `skills install --yes`
    already exist; a fresh home would run `skills install` over nothing and never meet that case
    at all.
    """
    env = minimal_env(home, routemark_home, fake_harness_dir, venv_bin)

    own_folder = make_own_skill(routemark_home)
    own_before = _snapshot_tree(own_folder.parent)  # the whole own/ folder, not just the one skill
    hand_edit_a_shipped_file(routemark_home)

    install_wheel(python, wheel2)

    done, install_data = rm_json(["skills", "install", "--yes"], env, scratch_root)
    checks.check("[upgrade] skills install --yes runs again, in the SAME home, over the "
                 "already-linked install",
                 done.returncode == 0, f"exit={done.returncode} stderr={done.stderr!r}")

    shipped_dir = routemark_home / "skills" / "shipped"
    expected_names = shipped_skill_names()
    for who, controller_skills in controller_skill_dirs(Path(env["HOME"])).items():
        still_linked = bool(expected_names) and all(
            (controller_skills / name).is_symlink()
            and os.path.realpath(controller_skills / name) == os.path.realpath(shipped_dir / name)
            for name in expected_names
        )
        checks.check(
            f"[upgrade] every link in {who}'s directory still points at a shipped skill, "
            "after an install that found them all already there",
            still_linked,
            f"expected {expected_names}, controller_skills contents: "
            f"{list(controller_skills.iterdir()) if controller_skills.is_dir() else 'missing'}",
        )
    # `already` is flat across Controllers and each entry says which one it is
    # for, so the names are compared per Controller: a run that linked one of
    # them and forgot the other would otherwise still hold the whole set.
    already_by_controller = {
        who: sorted(e["name"] for e in (install_data or {}).get("already", []) if e.get("controller") == who)
        for who in CONTROLLER_HOMES
    }
    checks.check(
        "[upgrade] skills install --yes said something sensible when every link already existed: "
        "nothing new to link, nothing left alone, every name already correct for each Controller",
        install_data is not None and not install_data.get("to_link") and not install_data.get("left_alone")
        and bool(expected_names)
        and all(names == expected_names for names in already_by_controller.values()),
        f"install_data={install_data}",
    )

    own_after = _snapshot_tree(own_folder.parent)
    checks.check("[upgrade] own/ is byte-identical after the upgrade", own_before == own_after,
                 f"before={sorted(own_before)} after={sorted(own_after)}"
                 if own_before != own_after else "")

    edited = routemark_home / "skills" / "shipped" / "routemark" / "SKILL.md"
    with zipfile.ZipFile(wheel2) as zf:
        wheel_content = zf.read("routemark/shipped/routemark/SKILL.md")
    checks.check(
        "[upgrade] shipped/ was replaced: the hand-edit is gone and content matches the new wheel",
        edited.is_file() and edited.read_bytes() == wheel_content,
        f"edited file reads: {edited.read_text()[:80] if edited.is_file() else 'MISSING'}",
    )
    checks.check(
        "[upgrade] shipped/ carries wheel 2's OWN change, not wheel 1's content restored: the "
        "marker line is present",
        edited.is_file() and UPGRADE_MARKER.strip() in edited.read_text(),
        f"edited file reads: {edited.read_text()[-200:] if edited.is_file() else 'MISSING'}",
    )

    run_id = first_facts.get("run_id")
    checks.check(
        "[upgrade] the run record from before the upgrade is still there",
        run_id is not None and (routemark_home / "runs" / run_id / "run.json").is_file(),
        f"run_id={run_id}",
    )

    done, report_data = rm_json(["report"], env, scratch_root)
    rows = (report_data or {}).get("delegated", {}).get("tasks", [])
    ours = [row for row in rows if row.get("run") == run_id]
    checks.check(
        "[upgrade] report still lists THAT task, merged",
        done.returncode == 0 and len(ours) == 1 and ours[0].get("outcome") == "merged",
        f"exit={done.returncode} rows for {run_id}: {ours}",
    )

    done = rm(["--version"], env, scratch_root)
    checks.check(
        "[upgrade] routemark --version now says the bumped version",
        done.returncode == 0 and done.stdout.strip() == new_version,
        f"exit={done.returncode} stdout={done.stdout!r}",
    )


# --- step 6: the pilot's own install path, `uv tool install` -----------------------------------


def uv_tool_env(tool_dir: Path, tool_bin_dir: Path) -> dict:
    """The environment for the `uv tool install` command itself.

    Only `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` are overridden, into scratch, so the install can land
    nowhere near the real `~/.local`. Everything else -- `HOME`, `PATH`, `UV_CACHE_DIR` -- is left
    as this process's own, so `uv` can still find a Python to build the tool's venv from and use
    its real cache; neither is package state, and neither is one of the two directories the final
    check watches.
    """
    env = dict(os.environ)
    env["UV_TOOL_DIR"] = str(tool_dir)
    env["UV_TOOL_BIN_DIR"] = str(tool_bin_dir)
    return env


def check_uv_tool_install(checks: Checks, scratch_root: Path, fake_harness_dir: Path,
                          wheel: Path, wheel2: Path, wheel_version: str, new_version: str) -> None:
    """The pilot installs with `uv tool install <wheel file>`, not `uv venv` + `uv pip install`.

    That is its own install path -- its own venv, its own entry-point script, its own idea of
    where the package's own data lives relative to `sys.prefix` -- and nothing above this exercises
    it at all.
    """
    tool_dir = scratch_root / "uv-tool"
    tool_bin_dir = scratch_root / "uv-tool-bin"
    tool_env = uv_tool_env(tool_dir, tool_bin_dir)

    done = run(["uv", "tool", "install", str(wheel)], env=tool_env)
    checks.check("[uv tool install] uv tool install <wheel 1>, into a scratch tool dir, succeeds",
                 done.returncode == 0, f"exit={done.returncode} stdout={done.stdout} stderr={done.stderr}")

    routemark_exe = tool_bin_dir / "routemark"
    checks.check("[uv tool install] the routemark executable lands in the scratch tool bin dir",
                 routemark_exe.is_file(),
                 f"{routemark_exe} missing; {tool_bin_dir} holds: "
                 f"{list(tool_bin_dir.iterdir()) if tool_bin_dir.is_dir() else 'nothing'}")

    home = scratch_root / "uv-tool-home"
    home.mkdir(exist_ok=True)
    make_a_home_with_controllers(home)
    routemark_home = scratch_root / "uv-tool-state"
    env = minimal_env(home, routemark_home, fake_harness_dir, tool_bin_dir)

    done = rm(["--version"], env, scratch_root)
    checks.check("[uv tool install] routemark --version says the wheel's own version",
                 done.returncode == 0 and done.stdout.strip() == wheel_version,
                 f"exit={done.returncode} stdout={done.stdout!r} stderr={done.stderr!r}")

    done, home_data = rm_json(["home"], env, scratch_root)
    checks.check("[uv tool install] routemark home answers inside the throwaway HOME",
                 done.returncode == 0 and home_data is not None and Path(home_data["home"]) == routemark_home,
                 f"exit={done.returncode} stdout={done.stdout!r}")

    done, install_data = rm_json(["skills", "install", "--yes"], env, scratch_root)
    expected_names = shipped_skill_names()
    linked_by_controller = {
        who: sorted(e["name"] for e in (install_data or {}).get("linked", []) if e.get("controller") == who)
        for who in CONTROLLER_HOMES
    }
    checks.check(
        "[uv tool install] skills install --yes finds the packaged shipped skills and links all "
        "of them into every Controller (package data works under a tool install)",
        done.returncode == 0 and install_data is not None and bool(expected_names)
        and all(names == expected_names for names in linked_by_controller.values()),
        f"exit={done.returncode} expected {expected_names} per Controller, install_data={install_data}",
    )

    done = run(["uv", "tool", "install", "--force", str(wheel2)], env=tool_env)
    checks.check("[uv tool install] uv tool install --force <wheel 2> over it succeeds",
                 done.returncode == 0, f"exit={done.returncode} stdout={done.stdout} stderr={done.stderr}")

    done = rm(["--version"], env, scratch_root)
    checks.check(
        "[uv tool install] routemark --version now says the bumped version",
        done.returncode == 0 and done.stdout.strip() == new_version,
        f"exit={done.returncode} stdout={done.stdout!r}",
    )


# --- step 7: the real home, untouched ----------------------------------------------------------


def real_routemark_home() -> Path:
    return Path.home() / ".routemark"


def real_claude_skills_dir() -> Path:
    return Path.home() / ".claude" / "skills"


def _names(path: Path) -> list[str]:
    return sorted(p.name for p in path.iterdir()) if path.is_dir() else []


def snapshot_real_dirs() -> dict[str, list[str]]:
    """Names only, never contents, of the two real directories this script must never write to."""
    return {"routemark_home": _names(real_routemark_home()), "claude_skills": _names(real_claude_skills_dir())}


def check_real_dirs_untouched(checks: Checks, before: dict[str, list[str]]) -> None:
    """Compares each real directory's entry NAMES from before this run to after -- and no more.

    A name unchanged does not mean a file's bytes are unchanged: this never reads either
    directory's contents, so it cannot tell an entry left alone from one overwritten with what was
    already there under the same name. It is called from `main`'s `finally`, so an exception
    raised anywhere earlier in the run still leaves this comparison made.
    """
    after = snapshot_real_dirs()
    checks.check(
        f"the real {real_routemark_home()}'s entries have the same NAMES before and after "
        "(contents not read)",
        before["routemark_home"] == after["routemark_home"],
        f"before={before['routemark_home']} after={after['routemark_home']}",
    )
    checks.check(
        f"the real {real_claude_skills_dir()}'s entries have the same NAMES before and after "
        "(contents not read)",
        before["claude_skills"] == after["claude_skills"],
        f"before={before['claude_skills']} after={after['claude_skills']}",
    )


# --- main --------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", action="store_true", help="do not remove the scratch directories at the end")
    parser.add_argument("--out", metavar="DIR", help="leave a copy of the first wheel and sdist here")
    args = parser.parse_args(argv)

    scratch = Path(tempfile.mkdtemp(prefix="routemark-package-check-"))
    print(f"Scratch directory: {scratch}")
    checks = Checks()
    before_real = snapshot_real_dirs()

    try:
        print("\n-- what this run is about --")
        there_is = check_there_is_something_to_compare(checks)
        check_both_wheels_come_from_one_source(checks)
        check_the_advice_record_is_this_releases(checks)
        if not there_is:
            # Everything below compares the package against those files. With
            # none, every comparison is true of nothing and prints PASS.
            print("  nothing below would be about anything. Stopping here.")
            raise SystemExit  # caught below, so the tally is still printed

        print("\n-- building the wheel and the sdist --")
        wheel, sdist = build_distributions(REPO, scratch / "dist1")
        checks.ok("built the wheel and the sdist", f"{wheel.name}, {sdist.name}")

        if args.out:
            out_dir = Path(args.out)
            out_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(wheel, out_dir / wheel.name)
            shutil.copy2(sdist, out_dir / sdist.name)
            print(f"  kept a copy in {out_dir}")

        print("\n-- what is (and is not) in each distribution --")
        check_wheel_contents(checks, wheel)
        check_sdist_contents(checks, sdist)

        print("\n-- a fresh venv, the WHEEL FILE installed, never the source tree --")
        venv_dir = scratch / "venv"
        python = fresh_venv(venv_dir)
        install_wheel(python, wheel)
        checks.ok("installed the wheel into a fresh venv")

        # The pilot's environment, built here because every probe from now on --
        # not only the loop -- has to be answered in it rather than in whatever
        # shell started this script.
        fake_harness_dir = scratch / "fake-harness"
        install_fake_harness(fake_harness_dir)
        loop_root = scratch / "loop"
        loop_root.mkdir()
        home = loop_root / "home"
        home.mkdir()
        make_a_home_with_controllers(home)
        routemark_home = loop_root / "state"
        env = minimal_env(home, routemark_home, fake_harness_dir, venv_dir / "bin")
        check_installed_code_is_the_wheels(checks, python, venv_dir, env)

        print("\n-- the whole loop, with the INSTALLED executable, outside the repository --")
        # What the wheel says it is, not what this script's own interpreter
        # happens to have installed: the second is not always the first, and
        # need not be installed at all.
        wheel_version = wheel.name.split("-")[1]
        first_facts = run_the_whole_loop(checks, env, loop_root, routemark_home,
                                         wheel_version, label="first")

        print("\n-- a second wheel: version bumped, one shipped file changed, from the tracked source --")
        # One step on from whatever this wheel is, so the script never has to be
        # edited when the package's version moves: 0.1.0a2 -> 0.1.0a3.
        new_version = re.sub(r"(\d+)$", lambda last: str(int(last.group(1)) + 1), wheel_version)
        if new_version == wheel_version:
            raise RuntimeError(f"do not know how to bump the version {wheel_version!r}")
        wheel2 = bump_version_and_build(scratch, new_version, scratch / "dist2")
        checks.ok("built the second wheel", wheel2.name)

        print("\n-- the UPGRADE half of INST-3 --")
        check_upgrade(checks, python, venv_dir / "bin", fake_harness_dir, loop_root, home,
                     routemark_home, wheel2, new_version, first_facts)

        print("\n-- uv tool install, the pilot's own install path --")
        check_uv_tool_install(checks, scratch, fake_harness_dir, wheel, wheel2, wheel_version, new_version)

    except SystemExit:
        pass  # a step said there was nothing below it worth running

    finally:
        # In `finally`, not after the `try`: an exception raised anywhere above
        # -- not only the deliberate `SystemExit` -- must not skip this run's
        # answer to the one question that matters most, whether the real
        # directories were touched.
        print("\n-- the real home, untouched --")
        try:
            check_real_dirs_untouched(checks, before_real)
        finally:
            if not args.keep:
                shutil.rmtree(scratch, ignore_errors=True)
                print(f"\nScratch directory removed: {scratch}")
            else:
                print(f"\nScratch directory kept: {scratch}")

    print(f"\n{checks.total - checks.failed}/{checks.total} check(s) passed.")
    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
