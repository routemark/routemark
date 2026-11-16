"""Review of Track S (SAFE-4, already there vs brought in), and the fix it led to.

The reviewer's tests (findings R1 to R4, all fixed in `credentials._each_value`)
are each a credential the attempt BROUGHT IN that the change first sorted as
"already there", so it did not block the merge and nobody cleared it. Three
pins beside them show the fix did not over-reach: the same text is still
already there. The rule
(the founder, 2026-09-23): already there means the same text, in the same file,
no more often. Every credential is built at run time from fragments.

The reviewer's whole-loop test (a swapped key in a Python fixture blocks the
merge) is a guarantee test now, beside one for the password changed after a
stop character, in `tests/charter/test_safe_4_already_there_guarantees.py`,
each with its mutation row.
"""

from __future__ import annotations

import os
import subprocess

from routemark import copy, credentials

HEADER = "-----" + "BEGIN RSA" + " PRIVATE " + "KEY" + "-----"
FOOTER = "-----" + "END RSA" + " PRIVATE " + "KEY" + "-----"


def _body(seed: str) -> list[str]:
    # Two base64-shaped lines, different for every seed: stand-ins for a key's body.
    return [("MIIEow" + seed * 8)[:64], (seed[::-1] * 8)[:64]]


def _python_fixture(seed: str) -> str:
    """A PEM key written the way Python test fixtures commonly hold one: one quoted string per line."""
    lines = [HEADER, *_body(seed), FOOTER]
    return "KEY = (\n" + "".join(f'    "{line}\\n"\n' for line in lines) + ")\n"


def _encrypted_pem(seed: str) -> str:
    """A legacy encrypted PEM key: two header lines with '-' and ':' sit between the header and the body."""
    return "\n".join([HEADER, "Proc-Type: 4,ENCRYPTED", "DEK-Info: AES-128-CBC,0011223344556677",
                      "", *_body(seed), FOOTER]) + "\n"


def _start(files: dict[str, bytes]):
    def before(path: bytes):
        name = os.fsdecode(path)
        return ("file", files[name]) if name in files else None
    return before


def _where(entries) -> list[tuple[str, int]]:
    return sorted((one["path"], one["line"]) for one in entries)


# --- a private key replaced under the same header ------------------------------


def test_a_private_key_swapped_inside_a_python_string_fixture_is_brought_in(tmp_path):
    # The start holds a fixture key; the attempt replaces its body with a different
    # key, same header, same count. The compared "block" stops at the closing quote
    # after the header, so both keys compare as the header alone.
    (tmp_path / "fixture.py").write_text(_python_fixture("QkJCQkJC"))
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": _python_fixture("QUFBQUFB").encode()}))
    assert _where(scan["hits"]) == [("fixture.py", 2)], scan


def test_an_encrypted_pem_key_swapped_under_the_same_header_is_brought_in(tmp_path):
    # `Proc-Type:` holds a '-' the body pattern does not take, so the block compared is
    # the header plus "\nProc" whatever key follows.
    (tmp_path / "id_rsa").write_text(_encrypted_pem("QkJCQkJC"))
    scan = credentials.scan(tmp_path, before=_start({"id_rsa": _encrypted_pem("QUFBQUFB").encode()}))
    assert _where(scan["hits"]) == [("id_rsa", 1)], scan


def test_the_real_start_sorts_a_swapped_python_fixture_key_as_brought_in(tmp_path):
    # The same, through copy.AtTheStart reading a real repository.
    repo = tmp_path / "project"
    repo.mkdir()
    (repo / "fixture.py").write_text(_python_fixture("QUFBQUFB"))
    env = {"PATH": "/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin", "HOME": str(tmp_path),
           "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()
    result = tmp_path / "result"
    result.mkdir()
    (result / "fixture.py").write_text(_python_fixture("QkJCQkJC"))
    with copy.AtTheStart(repo, head, most=credentials.MAX_SCAN_BYTES) as start:
        scan = credentials.scan(result, before=start)
    assert _where(scan["hits"]) == [("fixture.py", 2)], scan


# --- a value changed where the compared text cannot see it ---------------------


def test_a_password_changed_in_bytes_utf8_cannot_decode_is_brought_in(tmp_path):
    # A Latin-1 file: two different passwords whose last byte differs decode to the
    # same text (U+FFFD), and the assignment rule's value takes U+FFFD.
    before = b'password = "Xk29fLq8Vm3z\xe9"\n'
    after = b'password = "Xk29fLq8Vm3z\xe8"\n'
    (tmp_path / "settings.py").write_bytes(after)
    scan = credentials.scan(tmp_path, before=_start({"settings.py": before}))
    assert _where(scan["hits"]) == [("settings.py", 1)], scan


def test_a_password_changed_after_a_character_the_rule_stops_at_is_brought_in(tmp_path):
    # The assignment rule's value stops at '#', ';', ',' or a quote. The line
    # changed and so did the secret on it; the compared text did not.
    before = b'password = "Xk29fLq8Vm3z#Tail0ld"\n'
    after = b'password = "Xk29fLq8Vm3z#N3wTa1l"\n'
    (tmp_path / "settings.py").write_bytes(after)
    scan = credentials.scan(tmp_path, before=_start({"settings.py": before}))
    assert _where(scan["hits"]) == [("settings.py", 1)], scan


# --- the fix does not over-reach: the same text is still already there -------
# (added with the fix, by the triage agent: the comparison is wider now, and an
# unchanged fixture of each shape must still not block)


def test_an_unchanged_python_string_fixture_key_is_still_already_there(tmp_path):
    (tmp_path / "fixture.py").write_text(_python_fixture("QUFBQUFB"))
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": _python_fixture("QUFBQUFB").encode()}))
    assert scan["hits"] == [] and _where(scan["already_there"]) == [("fixture.py", 2)], scan


def test_an_unchanged_encrypted_pem_key_is_still_already_there(tmp_path):
    (tmp_path / "id_rsa").write_text(_encrypted_pem("QUFBQUFB"))
    scan = credentials.scan(tmp_path, before=_start({"id_rsa": _encrypted_pem("QUFBQUFB").encode()}))
    assert scan["hits"] == [] and _where(scan["already_there"]) == [("id_rsa", 1)], scan


def test_an_unchanged_password_line_with_a_stop_character_is_still_already_there(tmp_path):
    line = b'password = "Xk29fLq8Vm3z#Tail0ld"\n'
    (tmp_path / "settings.py").write_bytes(b"# settings\n" + line)
    scan = credentials.scan(tmp_path, before=_start({"settings.py": line}))
    assert scan["hits"] == [] and _where(scan["already_there"]) == [("settings.py", 2)], scan
