"""SAFE-4's scan of a result's files: a credential whose NAME is quoted, and whose value is too.

"Credentials do not leak into results, logs or merged work." A JSON config
writes `{"password": "..."}` and a Python dict `{'secret': '...'}`: the quote
that closes the name stands between it and its `:`, and the scan of the files
that can merge never saw the value (the who-concludes round's review, M-2).

The founder chose a NARROWER rule for the files than for what a harness said
(`docs/requirements.md`, the last "Founder answers" row, answer C): a quoted
name AND a quoted literal value, in either kind of quote (the rule first built
wanted the same kind on both, Codex's C2), the value judged as the assignment
rule judges one. Code such as `"input_tokens":
input_tokens` is not a credential and does not block; a look-alike such as
`"tokenizer_class": "LlamaTokenizer"` is flagged and cleared in person, and by
the start-commit rule only a line the attempt adds can block.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and puts the credential where a
delegate would, in its private copy after it has run; the helpers are the ones
SAFE-4's start-commit tests use. Nothing here spells a flag, a sentence
Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

Every value is built at run time, never written as a literal, and carries no
prefix another rule knows: only the quoted-name rule can find it. Each test was
run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's
sys.path.insert(0, str(REPO / "tests" / "guarantees"))  # SAFE-4's start-commit helpers, wherever they sit

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import git  # noqa: E402
from test_safe_4_already_there_guarantees import (  # noqa: E402
    a_project_whose_start_holds, an_attempt_that, it_does_not_merge)

assert Machine  # the pretend machine is the charter tests', not a second one


def a_value(seed: str = "Ta1lQ") -> str:
    """Random-looking, long enough, no prefix another rule knows. Synthetic, built here."""
    return "Xk29" + "fLq8Vm3z" + seed


VALUE = a_value()


def a_json_config(password: str, port: int = 8080) -> str:
    """A JSON config as a project keeps one: the password on line 2, a harmless setting beside it."""
    return '{\n  "password": "' + password + '",\n  "port": ' + str(port) + "\n}\n"


# --- what the attempt adds blocks -------------------------------------------------


def test_safe_4_a_json_config_the_attempt_adds_with_a_quoted_password_blocks_the_merge(machine):
    repo = a_project(machine)
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "config.json").write_text(a_json_config(VALUE)))

    assert [(one["number"], one["path"]) for one in routemark.findings_said(judged)] == \
        [(1, "config.json")], judged.stdout + judged.stderr
    it_does_not_merge(machine, repo, account, VALUE)


def test_safe_4_a_python_dict_the_attempt_adds_with_a_quoted_secret_blocks_the_merge(machine):
    repo = a_project(machine)
    added = "SETTINGS = {'secret': '" + VALUE + "', 'debug': False}\n"
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "settings.py").write_text(added))

    assert [(one["number"], one["path"]) for one in routemark.findings_said(judged)] == \
        [(1, "settings.py")], judged.stdout + judged.stderr
    it_does_not_merge(machine, repo, account, VALUE)


def test_safe_4_a_quoted_password_changed_after_the_character_its_value_stops_at_blocks_the_merge(machine):
    """A value is read up to the first '#', ';', ',', quote or space, so the whole line is compared.

    Compared as the value alone, a password changed after its '#' would read as
    the one the start commit held, unchanged, and not block (Track S's R4, for
    this rule).
    """
    repo = a_project_whose_start_holds(machine, {"config.json": a_json_config(VALUE + "#Tail0ld")})
    changed = VALUE + "#N3wTa1l"
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "config.json").write_text(a_json_config(changed)))

    assert [one["path"] for one in routemark.findings_said(judged)] == ["config.json"], \
        judged.stdout + judged.stderr
    it_does_not_merge(machine, repo, account, changed)


def test_safe_4_a_python_dict_whose_name_and_value_are_in_different_quotes_blocks_the_merge(machine):
    """`{"password": '...'}` is valid Python: a quoted name AND a quoted literal value, any quotes.

    The rule first built wanted the same quote on both, and this was not found
    (Codex's C2, 2026-09-24).
    """
    repo = a_project(machine)
    added = 'SETTINGS = {"password": \'' + VALUE + "'}\n"
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "mixed.py").write_text(added))

    assert [(one["number"], one["path"]) for one in routemark.findings_said(judged)] == \
        [(1, "mixed.py")], judged.stdout + judged.stderr
    it_does_not_merge(machine, repo, account, VALUE)


# --- what is not a credential, or was already there, does not ------------------------


def test_safe_4_the_same_quoted_password_already_in_the_start_commit_unchanged_does_not_block(machine):
    repo = a_project_whose_start_holds(machine, {"config.json": a_json_config(VALUE, port=8080)})
    started, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "config.json").write_text(a_json_config(VALUE, port=9090)))

    # Found, and recorded as what it is: a line the start commit held, unchanged.
    assert found["credential_scan"]["hits"] == [], found["credential_scan"]
    assert [(one["path"], one["line"]) for one in routemark.already_there(found["credential_scan"])] == \
        [("config.json", 2)], found["credential_scan"]
    assert routemark.findings_said(judged) == [], "a line already there was numbered as a finding"

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert record["cleared"] == [], "something was cleared that nobody cleared"

    everything_said = started.stdout + started.stderr + judged.stdout + judged.stderr + done.stdout + done.stderr
    assert VALUE not in everything_said
    assert VALUE not in json.dumps(the_record_of(machine, account["run"]))


def test_safe_4_code_that_puts_a_variable_beside_a_quoted_token_name_does_not_block(machine):
    """`"input_tokens": input_tokens` names a token and holds none: its value is not a quoted literal.

    The rule for what a harness said reads a quoted name with ANY value, and
    would find this; measured before the founder chose, it found ten such lines
    and no credential. The scan of what can merge wants the value quoted too.
    """
    repo = a_project(machine)
    added = 'totals = {"input_tokens": input_tokens, "output_tokens": output_tokens}\n'
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "usage.py").write_text(added))

    assert found["credential_scan"]["hits"] == [], \
        f"code with a quoted token name and a variable beside it is a finding: {found['credential_scan']}"
    assert routemark.findings_said(judged) == [], judged.stdout + judged.stderr

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
