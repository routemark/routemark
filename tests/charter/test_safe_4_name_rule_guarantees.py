"""SAFE-4's scan of a result's files: the name rule, read by the type of file.

"Credentials do not leak into results, logs or merged work." The name rule
finds a value given to a name holding `password`, `pwd`, `token`, `secret`,
`api_key` or `access_key`. On the MacBook trial of 0.1.0b9 it blocked two of
four merges on ordinary code (`other_token = _make_other_account(...)`,
`const passwordRef = useRef<HTMLInputElement>(null)`, `password:
values.password`): measured over about 205,000 lines of real code, 147 hits,
every one a code expression and none a quoted value.

The founder's answer (`docs/requirements.md`, "Founder answers, 2026-09-29"):
"in a code file, only a quoted value counts; unquoted values still count in
.env, shell, YAML, INI, Dockerfiles, Makefiles, Markdown and any file of a type
Routemark does not know; the rules that know a key by its own shape are
unchanged and fire everywhere; every finding names the rule and the name it
matched, never the value." Given up, by his choice: a secret written unquoted in
a code file.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and puts the credential where a
delegate would, in its private copy after it has run; the helpers are the ones
SAFE-4's start-commit tests use. Nothing here spells a flag, a sentence
Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

Every value is built at run time, never written as a literal. Each test was run
with the mechanism taken out and watched to fail on its own assertion;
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
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_guarantees import git  # noqa: E402
from test_safe_4_already_there_guarantees import a_key, an_attempt_that, it_does_not_merge  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one


def a_value(seed: str = "Nm4rQ") -> str:
    """Random-looking, long enough, no prefix another rule knows. Synthetic, built here."""
    return "Wz81" + "hTq5Kp2v" + seed


VALUE = a_value()


# --- what still blocks ----------------------------------------------------------------


def test_safe_4_a_quoted_secret_given_a_credential_name_in_a_code_file_blocks_the_merge(machine):
    repo = a_project(machine)
    added = 'DB_PASSWORD = "' + VALUE + '"\n'
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "settings.py").write_text(added))

    said = routemark.findings_said(judged)
    assert [(one["number"], one["path"]) for one in said] == [(1, "settings.py")], \
        judged.stdout + judged.stderr
    assert "DB_PASSWORD" in said[0]["kind"], f"the finding does not name the name it matched: {said[0]}"
    # The finding names the rule and the name, never the value: not where judge says it, and not
    # in what it hands back (Codex's round on 0.1.0b10: without this, a finding that carried its
    # line whole passed, because only the merge's words and the record were read).
    assert VALUE not in judged.stdout + judged.stderr, "judge said the value in a finding"
    assert VALUE not in json.dumps(found), "judge handed the value back in a finding"
    it_does_not_merge(machine, repo, account, VALUE)


def test_safe_4_an_unquoted_secret_given_a_credential_name_outside_a_code_file_blocks_the_merge(machine):
    repo = a_project(machine)
    added = "service:\n  password: " + VALUE + "\n"
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "config.yaml").write_text(added))

    assert [(one["number"], one["path"]) for one in routemark.findings_said(judged)] == \
        [(1, "config.yaml")], judged.stdout + judged.stderr
    assert VALUE not in judged.stdout + judged.stderr, "judge said the value in a finding"
    assert VALUE not in json.dumps(found), "judge handed the value back in a finding"
    it_does_not_merge(machine, repo, account, VALUE)


def test_safe_4_a_key_known_by_its_shape_unquoted_in_a_code_file_blocks_the_merge(machine):
    repo = a_project(machine)
    key = a_key("Sh4peK3y")
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "client.ts").write_text(f"const upstream = {key};\n"))

    assert [(one["number"], one["path"]) for one in routemark.findings_said(judged)] == \
        [(1, "client.ts")], judged.stdout + judged.stderr
    it_does_not_merge(machine, repo, account, key)


# --- what no longer blocks ------------------------------------------------------------


def test_safe_4_code_that_gives_a_credential_name_an_expression_does_not_block(machine):
    """The trial's three lines. Each names a credential's word and holds none."""
    repo = a_project(machine)

    def written(copy: Path) -> None:
        (copy / "test_accounts.py").write_text(
            "def test_two_parents(client):\n"
            "    other_token = _make_other_account(client, email_for_the_second_parent)\n")
        (copy / "SignIn.tsx").write_text(
            "export function SignIn() {\n"
            "  const passwordRef = useRef<HTMLInputElement>(null);\n"
            "  return submit({\n"
            "      password: values.password_as_typed_by_the_parent,\n"
            "  });\n"
            "}\n")

    _, account, found, judged = an_attempt_that(machine, repo, written)

    assert found["credential_scan"]["hits"] == [], \
        f"code that gives a credential's name an expression is a finding: {found['credential_scan']}"
    assert routemark.findings_said(judged) == [], judged.stdout + judged.stderr

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert record["cleared"] == [], "something was cleared that nobody cleared"
