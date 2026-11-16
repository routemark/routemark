"""FIX-4: the trial call. One short prompt, one word back, in a throwaway directory.

A model name is something somebody typed, or read off a list, and the second
MacBook pilot (2026-09-20) showed what it costs to find out it was wrong only
after four minutes of a delegation. Routemark's own code concludes nothing from
a harness's model list, so the only honest way to confirm a name is to USE it.
This is that, made small: `routemark try` asks the harness for a single word
and says what came back and how long it took.

It is never required. Nothing in Routemark calls it, no run, project or merge
waits on it, and FIX-1 stands: there is no check that must pass before a run on
an open project.

These tests run it against the FAKE harness and call no provider.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, package_dir  # noqa: E402

SECRET = "sk-test-" + ("e" * 40)  # synthetic; the remover exempts anything that says "placeholder"


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _the_module():
    """`routemark.trial` itself, imported when a test asks for it rather than at collection."""
    import importlib

    return importlib.import_module("routemark.trial")


def _a_harness_that_replies(machine, word="OK"):
    machine.install_fake_harness()
    (machine.bin / "fake.conf").write_text(f"version=999.0.0\nfinal={word}\n")


def _a_harness_that_fails(machine, how):
    machine.install_fake_harness()
    (machine.bin / "fake.conf").write_text(f"version=999.0.0\nfail={how}\n")


def _where_the_harness_ran(machine) -> str:
    """The directory the harness itself says it was in. Asked of the harness, not of Routemark."""
    lines = [line for line in machine.harness_log().splitlines() if line.startswith("cwd=")]
    assert len(lines) == 1, machine.harness_log()
    return lines[0][len("cwd="):]


# --- what it says ------------------------------------------------------------


def test_a_trial_says_what_came_back_and_how_long_it_took(machine):
    _a_harness_that_replies(machine, word="OK")

    done, said = routemark.try_a_model(machine)

    assert done.returncode == 0, done.stdout + done.stderr
    assert said["words"] == "OK"
    assert said["exit_code"] == 0
    assert said["did_work"] is True
    assert isinstance(said["seconds"], float)


def test_the_plain_report_names_the_harness_the_model_the_exit_code_and_the_reply(machine):
    _a_harness_that_replies(machine, word="OK")

    done = routemark.try_a_model_said(machine)

    assert done.returncode == 0, done.stdout + done.stderr
    for word in ("opencode", "fakeprovider/fake-model", "exited 0", '"OK"'):
        assert word in done.stdout, done.stdout


def test_the_prompt_asks_for_one_word_and_nothing_else(machine):
    """Cheap by construction (FIX-4): there is nothing in what it asks for to make it grow."""
    trial = _the_module()
    assert len(trial.ASK) < 200, trial.ASK
    assert "single word" in trial.ASK.lower(), trial.ASK


# --- what it says is what it saw: no cause is named (FIX-2, the founder 2026-09-24) ---
#
# An exit code of 0 is not an answer. The real Prime exits 0 on a provider
# failure, and `try` printed "answered in 16.6s: 404 model ... not found". What
# the harness answered is said as the facts it is: the exit code, whether it
# reported a finished step, and its own words, quoted as data.


def test_an_exit_code_of_0_with_no_work_done_is_not_called_an_answer(machine):
    _a_harness_that_fails(machine, "provider-exit-0")

    done, said = routemark.try_a_model(machine)

    assert done.returncode != 0, "a harness that did no work was taken to have answered"
    assert routemark.refused(done) is None, "a trial that failed is not a hard stop"
    assert said["exit_code"] == 0
    assert said["did_work"] is False
    assert "404 model not found" in said["words"]


def test_prime_s_provider_failure_with_exit_code_0_is_not_called_an_answer(machine):
    """THE REAL CASE (docs/real-runs-prime-2026-09-21.md, item 3): Prime exits 0 on a provider
    failure, and `try` printed "answered in 16.6s: 404 model ... not found"."""
    import shutil

    shutil.copy2(Path(__file__).resolve().parent / "fakes" / "bin" / "prime-agent",
                 machine.bin / "prime-agent")
    (machine.bin / "fake-prime.conf").write_text("fail=provider\n")

    done, said = routemark.try_a_model(machine, harness="prime")

    assert done.returncode != 0, "Prime's exit code of 0 on a provider failure was taken for an answer"
    assert said["exit_code"] == 0, said
    assert said["did_work"] is False, said


def test_the_plain_words_for_an_exit_code_of_0_with_no_work_are_the_facts(machine):
    _a_harness_that_fails(machine, "provider-exit-0")

    done = routemark.try_a_model_said(machine)

    assert "answered" not in done.stdout, done.stdout
    for word in ("exited 0", "no finished step", '"404 model not found"'):
        assert word in done.stdout, done.stdout


def test_a_failure_is_said_in_the_harness_s_own_words_and_names_no_cause(machine):
    _a_harness_that_fails(machine, "not-logged-in")

    done, said = routemark.try_a_model(machine)

    assert done.returncode != 0
    assert said["exit_code"] == 1
    assert said["did_work"] is False
    assert "not authenticated" in said["words"], said
    assert "diagnosis" not in said, "a trial named a cause from the harness's words"


def test_words_nobody_recognises_are_said_as_they_are(machine):
    _a_harness_that_fails(machine, "garbage")

    done = routemark.try_a_model_said(machine)

    assert done.returncode != 0
    assert "exited 1" in done.stdout, done.stdout
    assert "unexpected wibble in frobnicator" in done.stdout, done.stdout


def test_a_failure_points_at_the_skill_that_lists_the_usual_causes(machine):
    """The overnight of 2026-10-02, night 3's P-4 (the final pass, item 7): the failure line said
    "The routemark skill lists the usual ones", and the loop skill lists none; `routemark-fix`
    does."""
    _a_harness_that_fails(machine, "garbage")

    done = routemark.try_a_model_said(machine)

    assert done.returncode != 0
    assert "Routemark names no cause." in done.stdout, done.stdout
    assert "routemark-fix" in done.stdout, done.stdout
    assert "The routemark skill lists the usual ones" not in done.stdout, done.stdout


def test_what_the_harness_said_is_printed_as_data(machine):
    """Its words can hold anything a model wrote: a terminal code never reaches the terminal raw."""
    _a_harness_that_replies(machine, word="\\u001b[31mOK")

    done = routemark.try_a_model_said(machine)

    assert "\x1b" not in done.stdout, repr(done.stdout)
    assert "OK" in done.stdout, done.stdout


def test_a_harness_that_is_not_on_this_machine_is_said_to_be_not_found(machine):
    done, said = routemark.try_a_model(machine)  # nothing installed

    assert done.returncode != 0
    assert said["found"] is False
    assert "exit_code" not in said, "a harness that never ran has no exit code"
    assert "diagnosis" not in said
    plain = routemark.try_a_model_said(machine)
    assert "not found" in plain.stdout, plain.stdout


def test_a_harness_name_that_routemark_has_no_skill_for_is_a_plain_problem(machine):
    done = routemark.try_a_model_said(machine, harness="not-a-harness")
    assert routemark.problem(done), done.stdout + done.stderr
    assert routemark.refused(done) is None


# --- the throwaway directory, and the state home ------------------------------


def test_the_directory_it_ran_in_is_thrown_away_afterwards(machine):
    _a_harness_that_replies(machine)

    _, said = routemark.try_a_model(machine)

    assert _where_the_harness_ran(machine) == said["where"], "it ran somewhere other than it said"
    assert not Path(said["where"]).exists(), "the throwaway directory outlived the trial"


def test_it_runs_in_neither_the_state_home_nor_the_user_s_home(machine):
    _a_harness_that_replies(machine)

    _, said = routemark.try_a_model(machine)

    where = Path(said["where"])
    assert not where.is_relative_to(machine.state), where
    assert not where.is_relative_to(machine.user_home), where


def test_a_trial_keeps_nothing_at_all(machine):
    """It prints. No record of any kind is made, so the census's three kinds stand."""
    _a_harness_that_replies(machine)

    done, _ = routemark.try_a_model(machine)

    assert done.returncode == 0, done.stdout + done.stderr
    assert not machine.state.exists(), sorted(p.name for p in machine.state.iterdir())


def test_a_failed_trial_keeps_nothing_either(machine):
    _a_harness_that_fails(machine, "not-logged-in")

    routemark.try_a_model(machine)

    assert not machine.state.exists()


# --- what the harness is told -------------------------------------------------


def test_the_harness_is_told_it_is_in_the_throwaway_directory(machine, monkeypatch):
    """DELEG-2's trap: `cwd=` moves the process, but a harness that believes the inherited
    PWD acts where the user was. A shell fake corrects PWD for itself, so this looks at
    what the harness is actually given."""
    trial = _the_module()
    _a_harness_that_replies(machine)
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("PWD", str(machine.tmp))       # where the user ran `routemark try` from
    monkeypatch.setenv("OLDPWD", str(machine.tmp))
    launches = []
    ran = trial.subprocess.run

    def watching(argv, **kwargs):
        # Only the launch that asks for the word. Looking the harness up asks
        # it about itself first, through the same module's `run`.
        if isinstance(argv, list) and len(argv) > 1 and argv[1] == "run":
            launches.append(kwargs)
        return ran(argv, **kwargs)

    monkeypatch.setattr(trial.subprocess, "run", watching)
    said = trial.call("opencode", "fakeprovider", "fake-model", say=lambda _line: None)

    (launch,) = launches
    assert str(launch["cwd"]) == said["where"]
    given = launch.get("env") or {}
    assert given.get("PWD") == said["where"], "the harness inherited the user's PWD, not the throwaway's"
    assert str(machine.tmp) not in (given.get("OLDPWD") or ""), "it was told where the user was"


def test_the_harness_is_not_handed_the_git_variables_the_user_had(machine, monkeypatch):
    """The same trap through git rather than through PWD (DELEG-2).

    `git` takes its repository from `GIT_DIR`, its working tree from
    `GIT_WORK_TREE` and its index from `GIT_INDEX_FILE` before it looks at the
    directory it is standing in, so those reach past `cwd=` exactly as the
    inherited `PWD` does. A user has them set without knowing it inside a git
    hook, under `git rebase --exec` or from a `!` alias. A trial should touch
    nothing at all, so the throwaway directory is the only place it could.
    """
    trial = _the_module()
    _a_harness_that_replies(machine)
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)
    somewhere = machine.tmp / "the-users-own-repository"
    monkeypatch.setenv("GIT_DIR", str(somewhere / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(somewhere))
    monkeypatch.setenv("GIT_INDEX_FILE", str(somewhere / ".git" / "index"))
    launches = []
    ran = trial.subprocess.run

    def watching(argv, **kwargs):
        if isinstance(argv, list) and len(argv) > 1 and argv[1] == "run":
            launches.append(kwargs)
        return ran(argv, **kwargs)

    monkeypatch.setattr(trial.subprocess, "run", watching)
    trial.call("opencode", "fakeprovider", "fake-model", say=lambda _line: None)

    (launch,) = launches
    given = launch.get("env") or {}
    steering = sorted(name for name in given if name.startswith("GIT_"))
    assert steering == [], f"the harness was handed the user's git variables: {steering}"


# --- SAFE-4, and never being required ----------------------------------------


def test_a_model_name_that_is_really_a_key_is_not_said_back(machine):
    """SAFE-4: a key pasted into the wrong flag is something that was typed."""
    _a_harness_that_replies(machine)  # it HAS models, and this is not one of them

    done = routemark.try_a_model_said(machine, model=SECRET)

    assert done.returncode == 1, done.stdout + done.stderr  # it ran, and it did not answer
    said = done.stdout + done.stderr
    assert SECRET not in said, said
    assert "[removed]" in said, said


def test_nothing_else_in_routemark_reaches_for_a_trial(machine):
    """FIX-4, FIX-1: it is a command a person runs. Nothing requires it and nothing calls it.

    Asked of the imports rather than of the prose: another module is free to
    MENTION a trial in a comment, and only reaching for the module is the thing
    that would make a trial part of something.
    """
    import ast

    reaching = []
    for path in package_dir().rglob("*.py"):
        if path.name in ("trial.py", "cli.py"):  # the module itself, and the command that runs it
            continue
        for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
            imported = getattr(node, "names", []) if isinstance(node, (ast.Import, ast.ImportFrom)) else []
            if any(name.name.split(".")[-1] == "trial" for name in imported):
                reaching.append(f"{path.name}:{node.lineno}")
    assert reaching == [], reaching


def test_the_help_says_plainly_that_it_calls_the_provider(capsys):
    """It spends a person's money when they run it for real, so its own help says so."""
    from routemark import cli

    with pytest.raises(SystemExit) as left:
        cli.main(["try", "--help"])

    assert left.value.code == 0
    # argparse wraps the help to the terminal's width (COLUMNS=120 put a break inside the words):
    # read it with its whitespace folded, as the other help tests do.
    assert "calls the provider" in " ".join(capsys.readouterr().out.lower().split())
