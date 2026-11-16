"""F16: a worked example of a contract and its hidden half, shipped with the loop skill.

On the 0.1.0b6 MacBook trial a fresh Controller learnt how to write a contract
and hidden checks for a sandboxed stdlib Python project by reading earlier
trials' records in the state home. A new machine has none, so the loop skill
ships one complete example beside it, and section 4 points at it.

Nothing here runs a harness. The example's hidden check is run by the same
function `judge` runs a check with, on a tiny implementation written here.
"""

from __future__ import annotations

import importlib.util
import textwrap
from pathlib import Path

import pytest
import routemark_driver as routemark

from routemark import delegate, judge, skills

REPO = Path(__file__).resolve().parent.parent
EXAMPLE = Path("examples") / "python-stdlib-sandboxed"
INSTALLED = "<routemark home>/skills/shipped/routemark/examples/python-stdlib-sandboxed/"


def _shipped(name: str) -> Path:
    return skills.packaged_dir() / "routemark" / EXAMPLE / name


def _pretend_machine():
    spec = importlib.util.spec_from_file_location("the_pretend_machine",
                                                  REPO / "tests" / "charter" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Machine


@pytest.fixture
def machine(tmp_path):
    return _pretend_machine()(tmp_path)


# --- the two files are the two files Routemark reads -------------------------


def test_the_example_contract_is_an_ordinary_task_contract():
    contract = delegate.read_contract(_shipped("task.toml"))
    assert contract["task"] and contract["scope"] and contract["acceptance"]
    assert "tabs.py" in contract["task"]


def test_the_example_contract_keeps_scratch_files_inside_the_copy():
    text = " ".join(_shipped("task.toml").read_text().split())
    assert "keep scratch files inside" in text.lower() and "/tmp included" in text, text


def test_the_example_hidden_half_loads_as_hidden_acceptance():
    commands = delegate.read_hidden(_shipped("hidden.toml"))
    assert len(commands) >= 1, commands


def test_the_example_hidden_half_says_never_to_assert_an_empty_stderr():
    text = _shipped("hidden.toml").read_text()
    comments = " ".join(line for line in text.splitlines() if line.lstrip().startswith("#"))
    assert "xcrun_db" in comments, comments
    assert "never assert an empty stderr" in comments.lower(), comments
    assert any('grep -v "cache file.*xcrun_db"' in command for command in delegate.read_hidden(_shipped("hidden.toml")))


def test_the_readme_says_where_the_files_live_and_how_they_are_passed():
    text = " ".join(_shipped("README.md").read_text().split())
    for said in ("outside the project", "~/.routemark", "--hidden", "--task",
                 "never inside the delegate's copy", "its prompt"):
        assert said in text, f"the example's README does not say {said!r}"


# --- the loop skill points at it -----------------------------------------------


def test_section_4_of_the_loop_skill_names_the_example_by_its_installed_path():
    text = (skills.packaged_dir() / "routemark" / "REFERENCE.md").read_text()  # F3: section 4 moved
    section = text.split("## 4. Write the task", 1)[1].split("## 5. Delegate", 1)[0]
    assert INSTALLED in section, "section 4 does not point at the worked example"


def test_skills_install_puts_the_example_under_the_installed_skill(machine):
    routemark.skills_install(machine, shipped=skills.packaged_dir())
    where = routemark.where_skills_are(machine)["shipped"] / "routemark" / EXAMPLE
    for name in ("task.toml", "hidden.toml", "README.md"):
        assert (where / name).is_file(), f"{name} was not installed at {where}"


# --- the hidden check tells a right answer from a wrong one -------------------

RIGHT = """
    import sys

    def balances(lines):
        owed = {}
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            payer, _, amount, _, names = line.split()
            cents = int(amount.replace(".", ""))
            names = names.split(",")
            share, left = divmod(cents, len(names))
            owed[payer] = owed.get(payer, 0) + cents
            for place, name in enumerate(names):
                owed[name] = owed.get(name, 0) - share - (1 if place < left else 0)
        return owed

    for name, cents in sorted(balances(sys.stdin).items()):
        print(name, f"{cents:+d}" if cents else "0")
"""

# Every share rounded down: the odd cent goes nowhere.
FLOORED = RIGHT.replace(" - (1 if place < left else 0)", "")
CRASHES = "raise SystemExit('tabs: not written yet')\n"
NOISY = "import sys\nprint(\"xcrun: error: couldn't create cache file '/var/folders/x/T/xcrun_db-1'\", file=sys.stderr)\n" \
        + textwrap.dedent(RIGHT)


def _hidden_checks_exit(where: Path, program: str) -> list:
    (where / "tabs.py").write_text(textwrap.dedent(program))
    said = []
    return [judge._run_check(command, where, said.append)["exit_code"]
            for command in delegate.read_hidden(_shipped("hidden.toml"))]


def test_the_hidden_check_passes_a_right_implementation(tmp_path):
    assert set(_hidden_checks_exit(tmp_path, RIGHT)) == {0}


def test_the_hidden_check_passes_through_the_sandboxs_xcrun_line(tmp_path):
    assert set(_hidden_checks_exit(tmp_path, NOISY)) == {0}


@pytest.mark.parametrize("program", [FLOORED, CRASHES], ids=["floored", "crashes"])
def test_the_hidden_check_fails_a_wrong_implementation(tmp_path, program):
    assert any(code != 0 for code in _hidden_checks_exit(tmp_path, program))


MENTIONS = textwrap.dedent(RIGHT) + "print('xcrun_db wrong extra output')\n"


def test_the_hidden_check_fails_a_wrong_line_that_merely_mentions_xcrun_db(tmp_path):
    """Codex, b7: `grep -v xcrun_db` let any line with that word through, so wrong extra output
    that mentioned it passed. The filter names the sandbox's own line."""
    assert any(code != 0 for code in _hidden_checks_exit(tmp_path, MENTIONS))
