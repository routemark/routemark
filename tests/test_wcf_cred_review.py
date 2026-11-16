"""Codex's review of the who-concludes round: three holes in SAFE-4's scanner and remover.

C1: a string inside a string a harness wrote as JSON, decoded as deep as it
goes, and a credential NAMED in a key found beside its value. C2: the scan of a
result's files finds a quoted name beside a quoted value in either kind of
quote. C3: a value ending in a lone backslash keeps its backslash, and so
stays long enough to be a secret.

The guarantee tests are in `tests/charter/test_safe_4_json_escape_guarantees.py`
and `tests/charter/test_safe_4_quoted_name_guarantees.py`; these are the same
holes at the module's own level, with the cases that worked before them.
Values are built from pieces so no credential-shaped literal sits here.
"""

from __future__ import annotations

import json

import pytest

from routemark import credentials
from routemark.harnesses import opencode

KEY = "Qm7vX2pL" + "9zR4tW8k" + "Hy3N"  # no prefix another rule knows: only the assignment rules find it
ELEVEN = "Rq5" + "Zt8Wn2" + "Lb"  # too short to be a secret on its own
WITNESS = "THE-DELEGATE-SAID-THIS"


def _event(text: str) -> str:
    """A harness's text event, one line of JSON, as OpenCode writes one."""
    return json.dumps({"type": "text", "part": {"type": "text", "text": text}})


# --- C1: strings within strings ---------------------------------------------------------------


def test_a_value_in_a_json_string_the_model_wrote_is_removed_from_the_line_and_the_last_words():
    said = json.dumps(json.dumps({"cmd": f'export PASSWORD="{KEY}"'}))
    line = _event(f"{said} and also {WITNESS}")

    kept = credentials.redact(line)

    assert KEY not in kept, kept
    assert json.loads(kept)["part"]["text"].endswith(WITNESS), "the line is no longer the harness's JSON"
    assert KEY not in (opencode.read(kept)["message"] or "")
    assert WITNESS in opencode.read(kept)["message"]


@pytest.mark.parametrize("levels", [1, 2, 3, 4, 5])
def test_a_value_is_removed_however_many_strings_deep_it_is(levels):
    said = f'export PASSWORD="{KEY}"'
    for _ in range(levels):
        said = json.dumps({"cmd": said})
    line = _event(said)

    kept = credentials.redact(line)

    assert KEY not in kept, f"kept at {levels} levels: {kept}"
    json.loads(kept)


def test_a_value_in_a_json_string_within_prose_is_removed():
    said = "the command was " + json.dumps(f'PASSWORD="{KEY}"') + ", then " + WITNESS
    kept = credentials.redact(_event(said))
    assert KEY not in kept
    assert WITNESS in kept


def test_a_credential_named_in_a_key_written_with_an_escape_is_found_beside_its_value():
    line = '{"pass\\u0077ord":"' + KEY + '"}'

    kept = credentials.redact(line)

    assert KEY not in kept, kept
    assert json.loads(kept) == {"password": credentials.REMOVED}


def test_a_credential_named_in_a_key_is_found_beside_its_value_inside_the_models_words():
    said = '{"pass\\u0077ord":"' + KEY + '","note":"' + WITNESS + '"}'
    kept = credentials.redact(_event(said))
    assert KEY not in kept, kept
    assert WITNESS in kept
    json.loads(kept)


def test_a_line_with_nothing_removed_is_left_byte_for_byte():
    for line in (_event('he said "hello" and "goodbye"'),
                 '{"a": "b",   "nested": {"list": ["x", "\\u00e9"]}, "n": 1}',
                 '{"input_tokens": 12, "token": "short"}',
                 'not json at all "but \\"quoted\\"" here',
                 '{"broken": "json'):
        assert credentials.redact(line) == line


def test_a_rewritten_line_is_valid_json_and_redacting_it_again_changes_nothing():
    said = json.dumps(json.dumps({"cmd": f'export PASSWORD="{KEY}"'}))
    for line in (_event(said), '{"pass\\u0077ord":"' + KEY + '"}'):
        kept = credentials.redact(line)
        json.loads(kept)
        assert credentials.redact(kept) == kept


# --- C2: a quoted name and a quoted value, any quotes -----------------------------------------


@pytest.mark.parametrize("written", [
    '{"password": \'%s\'}',
    "{'password': \"%s\"}",
    '{"password": "%s"}',
    "{'api_key': '%s'}",
])
def test_a_quoted_name_beside_a_quoted_value_in_either_quote_is_found_in_a_file(tmp_path, written):
    (tmp_path / "settings.py").write_text(written % KEY + "\n")
    assert credentials.scan(tmp_path)["hits"], f"no hit in a file holding {written % KEY!r}"


def test_a_quoted_name_beside_a_variable_is_still_not_found_in_a_file(tmp_path):
    (tmp_path / "usage.py").write_text('totals = {"input_tokens": input_tokens, \'output_tokens\': n}\n')
    assert credentials.scan(tmp_path)["hits"] == []


# --- C3: a lone backslash is part of the value --------------------------------------------------


def test_a_value_ending_in_a_lone_backslash_is_found_and_removed(tmp_path):
    line = f"password={ELEVEN}\\"
    (tmp_path / "env.sh").write_text(line + "\n")

    assert credentials.scan(tmp_path)["hits"], "not found in a file"
    assert credentials.scan_text(line), "not found in what a harness said"
    assert ELEVEN not in credentials.redact(line)


def test_a_json_escaped_quote_still_ends_a_value():
    said = _event(f'password="{KEY}", and also {WITNESS}')
    kept = credentials.redact(said)
    assert KEY not in kept and WITNESS in kept
    json.loads(kept)


def test_a_backslash_that_escapes_a_quote_is_still_left_to_the_quote():
    line = _event(f'token = process.get("token"), and also {WITNESS}')
    kept = credentials.redact(line)
    assert json.loads(kept)["part"]["text"].endswith(WITNESS), "the remover broke the harness's line"
    assert '\\"token\\")' in kept, "the backslash before the quote went with the value"


def test_a_value_between_escaped_quotes_the_model_wrote_is_still_removed():
    line = _event(f'bash -c "export PASSWORD=\\"{KEY}\\""')
    kept = credentials.redact(line)
    assert KEY not in kept
    json.loads(kept)
