"""SAFE-4: results are scanned for credentials at stop, judge and clean-up.

This module is the scanner only. It never decides anything: no blocking, no
waiver, no status. It reports hits (path, line, kind) and never the value, and
it says plainly when a scan could not finish.

Every credential below is built at run time by joining fragments, so no
literal secret-shaped string sits in this file for another scanner to trip on.
"""

from __future__ import annotations

import os

import pytest

from routemark import credentials


# --- synthetic secret builders (never a literal secret-shaped string here) --

def _openai_style():
    return "sk-" + "".join(["T", "e", "s", "t"] * 6) + "Zz9Q"  # sk- + 28 chars


def _github_token():
    return "ghp_" + "".join(str((i * 7) % 10) for i in range(36))


def _slack_token():
    return "xoxb-" + "-".join(["1234567890", "abcdefghij", "KLMNOPQRST"])


def _aws_access_key_id():
    return "AKIA" + "".join(["Q", "W", "E", "R", "T", "Y"] * 3)[:16]


def _aws_secret_value():
    import base64
    raw = bytes((i * 37 + 11) % 256 for i in range(30))
    return base64.b64encode(raw).decode().rstrip("=")


def _google_api_key():
    return "AIza" + "".join(["s", "y", "n", "T", "h3", "t1c"] * 6)[:35]


def _private_key_block():
    marker_open = "-----" + "BEGIN" + " " + "PRIVATE" + " " + "KEY" + "-----"
    marker_close = "-----" + "END" + " " + "PRIVATE" + " " + "KEY" + "-----"
    body = "\n".join("Zm9vYmFyYmF6" for _ in range(3))
    return f"{marker_open}\n{body}\n{marker_close}\n"


def _bearer_token():
    return "Bearer " + "".join(chr(97 + (i % 26)) for i in range(10)) + "9x8Y7z6W5v4U"


def _jwt():
    header = "eyJ" + "hbGciOiJIUzI1NiJ9"
    payload = "eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0"
    sig = "".join(chr(97 + (i % 26)) for i in range(20)) + "0123456789ABC"
    return ".".join([header, payload, sig])


def _high_entropy_value(n=24):
    import random
    rng = random.Random(1234567)  # fixed seed: deterministic, still high entropy
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    return "".join(rng.choice(alphabet) for _ in range(n))


def _url_with_credentials():
    return "https://" + "svc-user" + ":" + _high_entropy_value(16) + "@example.invalid/path"


# --- scan_text: one kind at a time -----------------------------------------

def test_openai_style_key_is_a_hit():
    hits = credentials.scan_text(f"OPENAI_KEY = '{_openai_style()}'\n")
    assert [h["kind"] for h in hits] == ["provider API key"]
    assert hits[0]["line"] == 1


def test_github_token_is_a_hit():
    hits = credentials.scan_text(f"auth: {_github_token()}\n")
    assert any(h["kind"] == "GitHub token" for h in hits)


def test_slack_token_is_a_hit():
    hits = credentials.scan_text(f"slack_token={_slack_token()}\n")
    assert any(h["kind"] == "Slack token" for h in hits)


def test_aws_access_key_id_is_a_hit():
    hits = credentials.scan_text(f"id={_aws_access_key_id()}\n")
    assert any(h["kind"] == "AWS access key id" for h in hits)


def test_aws_secret_paired_with_its_id_is_a_hit():
    text = f"aws_access_key_id = {_aws_access_key_id()}\naws_secret_access_key = {_aws_secret_value()}\n"
    kinds = [h["kind"] for h in credentials.scan_text(text)]
    assert "AWS access key id" in kinds
    assert "cloud access key secret" in kinds


def test_google_api_key_is_a_hit():
    hits = credentials.scan_text(f"key: {_google_api_key()}\n")
    assert any(h["kind"] == "Google API key" for h in hits)


def test_private_key_block_is_a_hit():
    hits = credentials.scan_text(_private_key_block())
    assert any(h["kind"] == "private key block" for h in hits)
    assert hits[0]["line"] == 1  # the BEGIN marker line


def test_bearer_token_is_a_hit():
    hits = credentials.scan_text(f"Authorization: {_bearer_token()}\n")
    assert any(h["kind"] == "bearer token" for h in hits)


def test_jwt_is_a_hit():
    hits = credentials.scan_text(f"id_token={_jwt()}\n")
    assert any(h["kind"] == "JWT" for h in hits)


def test_password_assignment_with_high_entropy_value_is_a_hit():
    hits = credentials.scan_text(f'password = "{_high_entropy_value()}"\n')
    assert any(h["kind"] == "password assignment" for h in hits)


def test_token_assignment_with_high_entropy_value_is_a_hit():
    hits = credentials.scan_text(f"token={_high_entropy_value()}\n")
    assert any(h["kind"] == "token assignment" for h in hits)


def test_api_key_assignment_with_high_entropy_value_is_a_hit():
    hits = credentials.scan_text(f"api_key={_high_entropy_value()}\n")
    assert any(h["kind"] == "API key assignment" for h in hits)


def test_credential_in_url_is_a_hit():
    hits = credentials.scan_text(f"remote = {_url_with_credentials()}\n")
    assert any(h["kind"] == "credential in URL" for h in hits)


def test_line_numbers_are_reported_for_each_hit():
    text = "one\ntwo\n" + f"token={_high_entropy_value()}\n" + "four\n"
    hits = credentials.scan_text(text)
    assert hits and hits[0]["line"] == 3


# --- placeholders are never hits --------------------------------------------

@pytest.mark.parametrize("value", [
    "YOUR_API_KEY",
    "xxxxxxxxxxxxxxxxxxxx",
    "<token>",
    "{{api_key}}",
    "",
    "CHANGE_ME_PLEASE",
    "$DATABASE_PASSWORD",
    "${TOKEN}",
])
def test_placeholder_assignment_values_are_never_hits(value):
    for keyword in ("password", "token", "api_key", "secret"):
        hits = credentials.scan_text(f'{keyword} = "{value}"\n')
        assert hits == [], f"{keyword}={value!r} should not be a hit, got {hits}"


def test_a_bare_environment_variable_name_is_not_a_hit():
    hits = credentials.scan_text("api_key = API_KEY\n")
    assert hits == []


def test_ordinary_short_low_entropy_assignment_is_not_a_hit():
    hits = credentials.scan_text("token=hello\n")
    assert hits == []


def test_ordinary_prose_is_not_a_hit():
    text = "This function reads the password from the vault and never logs it.\n"
    assert credentials.scan_text(text) == []


# --- an escaped whitespace character ends a value the way whitespace does --
# (a P2 false positive found in an experiment on 2026-09-25: a Python string
# literal's \n after a token's `=` reads as an empty assignment, the way a
# real newline would, not as the start of a value that runs into the next
# assignment on the same source line)

def test_an_escaped_newline_ends_an_empty_value_and_is_not_a_hit():
    line = 'self.write_env("LEDGER_SYNC_TOKEN=\\nLEDGER_FILE=\\n")'
    assert credentials.scan_text(line + "\n") == []


def test_a_real_key_after_an_escaped_newline_in_the_same_string_is_still_a_hit():
    token = _github_token()
    line = f'self.write_env("LEDGER_FILE=\\n leaked: {token}\\n")'
    hits = credentials.scan_text(line + "\n")
    assert any(h["kind"] == "GitHub token" for h in hits)


def test_a_plain_assignment_after_an_escaped_newline_is_still_a_hit():
    secret = _high_entropy_value()
    line = f'echo "one=two\\nTOKEN={secret}"'
    hits = credentials.scan_text(line + "\n")
    assert any(h["kind"] == "token assignment" for h in hits)


def test_a_quoted_name_and_value_in_a_json_file_after_an_escaped_newline_is_still_a_hit(tmp_path):
    secret = _high_entropy_value()
    line = '{"note": "one\\ntwo", "token": "' + secret + '"}'
    (tmp_path / "config.json").write_text(line + "\n")
    assert credentials.scan(tmp_path)["hits"] == [
        {"path": "config.json", "line": 1, "kind": "token assignment (the quoted-name rule, on the name token)"}
    ]


# An escaped tab is whitespace within the line, so between the `=` or `:` and the value it is
# skipped exactly as a real tab is; an escaped newline or carriage return is the line's end, after
# which nothing is that assignment's value (the review of Track D, 2026-09-25: read as ending the
# value there too, `API_KEY=\t<secret>` was lost to the merge gate and to the remover).

def test_an_escaped_tab_directly_after_the_separator_is_skipped_like_a_real_tab():
    secret = _high_entropy_value(32)
    for line in (f"API_KEY=\\t{secret}", f"API_KEY=\t{secret}"):
        hits = credentials.scan_text(line + "\n")
        assert any(h["kind"] == "API key assignment" for h in hits), (line, hits)


def test_an_escaped_tab_directly_after_the_separator_is_removed_by_the_remover():
    secret = _high_entropy_value(32)
    assert secret not in credentials.redact(f"API_KEY=\\t{secret}")


def test_an_escaped_tab_at_the_start_of_a_quoted_value_in_a_harness_line_is_removed():
    secret = _high_entropy_value(32)
    assert secret not in credentials.redact('{"token": "\\t' + secret + '"}')


def test_a_real_tab_at_the_start_of_a_quoted_value_in_a_harness_line_is_removed():
    secret = _high_entropy_value(32)
    assert secret not in credentials.redact('{"token": "\t' + secret + '"}')


def test_a_quoted_name_and_value_in_a_json_file_with_an_escaped_tab_first_is_a_hit(tmp_path):
    secret = _high_entropy_value()
    (tmp_path / "config.json").write_text('{"token": "\\t' + secret + '"}\n')
    assert credentials.scan(tmp_path)["hits"] == [
        {"path": "config.json", "line": 1, "kind": "token assignment (the quoted-name rule, on the name token)"}
    ]


def test_an_escaped_newline_directly_after_the_separator_still_ends_the_assignment():
    # Were the escape skipped, the value read would be `LEDGER_FILE=`: twelve characters, just
    # above the entropy threshold, and the reported false positive would be back.
    for line in ('self.write_env("LEDGER_SYNC_TOKEN=\\nLEDGER_FILE=\\n")',
                 'self.write_env("LEDGER_SYNC_TOKEN=\\r\\nLEDGER_FILE=\\n")'):
        assert credentials.scan_text(line + "\n") == [], line


# --- a hit never contains the credential's value -----------------------------

def test_a_hit_never_contains_the_secret_value():
    secret = _openai_style()
    hits = credentials.scan_text(f"key = {secret}\n")
    assert hits
    assert secret not in repr(hits)
    for hit in hits:
        assert set(hit) == {"line", "kind"}


def test_scan_result_never_contains_the_secret_value(tmp_path):
    secret = _bearer_token()
    (tmp_path / "leak.txt").write_text(f"Authorization: {secret}\n")
    result = credentials.scan(tmp_path)
    assert result["complete"] is True
    assert result["hits"]
    assert secret not in repr(result)
    for hit in result["hits"]:
        assert set(hit) == {"path", "line", "kind"}


# --- scan(root): walking a directory ----------------------------------------

def test_scan_reports_path_line_and_kind(tmp_path):
    secret = _openai_style()
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "config.py").write_text(f"KEY = '{secret}'\n")
    result = credentials.scan(tmp_path)
    assert result["complete"] is True
    assert result["unscanned"] == []
    assert result["hits"] == [{"path": "sub/config.py", "line": 1, "kind": "provider API key"}]


def test_a_clean_tree_scans_complete_with_no_hits(tmp_path):
    (tmp_path / "readme.txt").write_text("nothing interesting here\n")
    result = credentials.scan(tmp_path)
    assert result == {"complete": True, "hits": [], "unscanned": []}


def test_an_unreadable_file_makes_the_scan_incomplete(tmp_path):
    target = tmp_path / "secret.txt"
    target.write_text(f"token={_high_entropy_value()}\n")
    target.chmod(0o000)
    try:
        if os.access(target, os.R_OK):
            pytest.skip("running as a user that ignores file permissions")
        result = credentials.scan(tmp_path)
    finally:
        target.chmod(0o644)
    assert result["complete"] is False
    assert result["hits"] == []
    assert len(result["unscanned"]) == 1
    assert result["unscanned"][0]["path"] == "secret.txt"
    assert result["unscanned"][0]["reason"]


def test_an_unlistable_directory_makes_the_scan_incomplete(tmp_path):
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / "inside.txt").write_text("hello\n")
    blocked.chmod(0o000)
    try:
        if os.access(blocked, os.R_OK):
            pytest.skip("running as a user that ignores directory permissions")
        result = credentials.scan(tmp_path)
    finally:
        blocked.chmod(0o755)
    assert result["complete"] is False
    assert any(u["path"] == "blocked" for u in result["unscanned"])


def test_an_oversized_file_is_unscanned_and_makes_the_scan_incomplete(tmp_path):
    big = tmp_path / "big.bin"
    with open(big, "wb") as handle:
        handle.seek(credentials.MAX_SCAN_BYTES + 1)
        handle.write(b"\0")
    result = credentials.scan(tmp_path)
    assert result["complete"] is False
    assert result["hits"] == []
    assert len(result["unscanned"]) == 1
    assert result["unscanned"][0]["path"] == "big.bin"
    assert "large" in result["unscanned"][0]["reason"] or "size" in result["unscanned"][0]["reason"]


def test_a_symlink_pointing_outside_the_root_is_not_followed(tmp_path):
    outside = tmp_path.parent / f"outside-{tmp_path.name}"
    outside.mkdir()
    secret = _openai_style()
    try:
        (outside / "real-secret.txt").write_text(f"KEY = '{secret}'\n")
        root = tmp_path / "root"
        root.mkdir()
        link = root / "escape"
        link.symlink_to(outside)
        result = credentials.scan(root)
        # A link merges as a link, never as what it points at, so what is outside is
        # not part of the result: it is not read, and the scan is still a whole scan.
        assert result == {"complete": True, "hits": [], "unscanned": []}
    finally:
        import shutil
        shutil.rmtree(outside, ignore_errors=True)


def test_a_symlink_pointing_inside_the_root_is_skipped_but_stays_complete(tmp_path):
    root = tmp_path
    real = root / "real.txt"
    secret = _openai_style()
    real.write_text(f"KEY = '{secret}'\n")
    link = root / "alias.txt"
    link.symlink_to(real)
    result = credentials.scan(root)
    assert result["complete"] is True
    assert result["unscanned"] == []
    # the real file is scanned; the alias is not walked as a second copy
    paths = [h["path"] for h in result["hits"]]
    assert paths == ["real.txt"]


def test_binary_content_is_still_scanned_for_ascii_patterns(tmp_path):
    secret = _openai_style()
    payload = b"\x00\x01\xfe\xff" + f"prefix {secret} suffix".encode() + b"\x00\x02\xfd"
    (tmp_path / "blob.bin").write_bytes(payload)
    result = credentials.scan(tmp_path)
    assert result["complete"] is True
    assert result["hits"] == [{"path": "blob.bin", "line": 1, "kind": "provider API key"}]


def test_the_git_directory_is_not_scanned_by_default(tmp_path):
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_text(f"token={_high_entropy_value()}\n")
    (tmp_path / "readme.txt").write_text("hello\n")
    result = credentials.scan(tmp_path)
    assert result == {"complete": True, "hits": [], "unscanned": []}


def test_a_missing_root_is_reported_as_incomplete_not_raised(tmp_path):
    result = credentials.scan(tmp_path / "does-not-exist")
    assert result["complete"] is False
    assert result["hits"] == []
    assert result["unscanned"]


def test_multiple_files_are_all_scanned(tmp_path):
    (tmp_path / "a.py").write_text(f"A = '{_openai_style()}'\n")
    (tmp_path / "b.py").write_text(f"B = '{_bearer_token()}'\n")
    (tmp_path / "c.py").write_text("nothing here\n")
    result = credentials.scan(tmp_path)
    assert result["complete"] is True
    paths = sorted(h["path"] for h in result["hits"])
    assert paths == ["a.py", "b.py"]


# --- a quoted name in a result's files: the founder's answer C to M-2 (2026-09-24) ---
#
# The scan of what can merge reads a quoted name only beside a quoted literal
# value, in either kind of quote (Codex's C2: the answer says any quotes); what a
# harness said is read more widely.


@pytest.mark.parametrize("line, kind, name", [
    ('{"password": "<v>"}', "password assignment", "password"),
    ("{'api_key': '<v>'}", "API key assignment", "api_key"),
    ('  "db_token" : "<v>",', "token assignment", "db_token"),
    ("{\"password\": '<v>'}", "password assignment", "password"),               # valid Python
])
def test_scan_finds_a_quoted_name_beside_a_quoted_value_in_a_file(tmp_path, line, kind, name):
    (tmp_path / "config.json").write_text(line.replace("<v>", _high_entropy_value()) + "\n")
    assert credentials.scan(tmp_path)["hits"] == [
        {"path": "config.json", "line": 1, "kind": f"{kind} (the quoted-name rule, on the name {name})"}]


@pytest.mark.parametrize("line", [
    '{"input_tokens": input_tokens, "output_tokens": output_tokens}',  # a variable, not a literal
    '{"token": "YOUR_API_KEY"}',                                     # a placeholder
    '{"api_key": "${API_KEY}"}',
    '{"secret": "hello"}',                                           # too short to be one
])
def test_scan_does_not_read_a_quoted_name_without_a_quoted_real_value_beside_it(tmp_path, line):
    (tmp_path / "config.py").write_text(line.replace("<v>", _high_entropy_value()) + "\n")
    assert credentials.scan(tmp_path)["hits"] == []


def test_what_a_harness_said_still_reads_a_quoted_name_beside_any_value():
    said = '{"password": ' + _high_entropy_value() + "}"  # unquoted, as a model may write it in prose
    assert credentials.scan_text(said) == [{"line": 1, "kind": "password assignment"}]
    assert _high_entropy_value() not in credentials.redact(said)


def test_a_links_own_text_is_scanned_because_that_is_what_merges(tmp_path):
    secret = _openai_style()
    (tmp_path / "link").symlink_to(f"/nowhere/{secret}")
    result = credentials.scan(tmp_path)
    assert [h["path"] for h in result["hits"]] == ["link"]
    assert secret not in repr(result)


def test_redacting_removes_each_value_and_keeps_the_rest_of_the_line():
    secret = _openai_style()
    line = f"Error: request failed, Authorization: Bearer {secret} was rejected (401)"
    cleaned = credentials.redact(line)
    assert secret not in cleaned
    assert cleaned.startswith("Error: request failed") and "(401)" in cleaned
    assert "[removed]" in cleaned


def test_redacting_leaves_ordinary_text_and_placeholders_alone():
    text = "Set API_KEY=YOUR_API_KEY and run the tests.\nAll 12 passed."
    assert credentials.redact(text) == text


def test_what_redaction_leaves_has_nothing_left_to_find():
    secret = _openai_style()
    text = f"token = '{secret}'\nhttps://user:{secret}@example.invalid/x\n"
    assert credentials.scan_text(credentials.redact(text)) == []


def test_a_scan_root_swapped_for_a_link_is_not_a_clean_scan(tmp_path):
    secret = _openai_style()
    real_copy = tmp_path / "hidden"
    real_copy.mkdir()
    (real_copy / "leak.env").write_text(f"API_KEY={secret}\n")
    clean = tmp_path / "clean"
    clean.mkdir()
    (tmp_path / "copy").symlink_to(clean)
    result = credentials.scan(tmp_path / "copy")
    assert result["complete"] is False and result["unscanned"]


def test_a_credential_in_a_files_name_is_reported_without_its_value(tmp_path):
    secret = _openai_style()
    (tmp_path / f"backup-{secret}.txt").write_text("nothing here\n")
    (tmp_path / f"token={secret}").mkdir()
    (tmp_path / f"token={secret}" / "inner.txt").write_text(f"API_KEY={secret}\n")
    result = credentials.scan(tmp_path)
    assert result["hits"], "a credential in a file name is still a credential in the result"
    assert secret not in repr(result)


def test_a_value_two_rules_both_find_is_removed_once_and_the_line_survives():
    secret = _openai_style()
    line = '{"type":"text","part":{"text":"api_key=' + secret + ' was used"},"sessionID":"ses_abc"}'
    cleaned = credentials.redact(line)
    assert secret not in cleaned
    assert cleaned == line.replace(secret, "[removed]")


def test_a_key_header_with_no_end_does_not_swallow_the_rest_of_the_output():
    text = "-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA7synthetic\n" + '{"type":"text","sessionID":"ses_abc"}\nall done\n'
    cleaned = credentials.redact(text)
    assert "MIIEpAIBAAKCAQEA7synthetic" not in cleaned
    assert '{"type":"text","sessionID":"ses_abc"}' in cleaned and "all done" in cleaned


# --- redact_all: whole records, not just the one string somebody remembered --


def test_redact_all_walks_a_record_and_takes_every_credential_out_of_it():
    """A judgement is a nest of lists and dicts. Every string in it is written down."""
    secret = _openai_style()
    record = {
        "changed": [f"key-{secret}.env", "src/ordinary.py"],
        "credential_scan": {"hits": [{"path": f"key-{secret}.env", "line": 1, "kind": "provider API key"}]},
        "checks": [{"command": "true", "output": f"Bearer {secret}"}],
        "reviewer": f"controller pasted {secret}",
        "findings": [{"text": f"the key {secret} is in the diff", "blocking": True}],
        "exit_code": 0,
        "clean": None,
    }
    cleaned = credentials.redact_all(record)
    assert secret not in repr(cleaned)
    assert "[removed]" in cleaned["changed"][0]
    assert cleaned["changed"][1] == "src/ordinary.py"
    assert cleaned["exit_code"] == 0 and cleaned["clean"] is None
    assert cleaned["credential_scan"]["hits"][0]["kind"] == "provider API key"
    assert cleaned["findings"][0]["blocking"] is True


def test_redact_all_leaves_a_tree_id_and_a_commit_id_alone():
    """MERGE-1 merges the tree the record names. A rule that ate an id would be silent."""
    import hashlib

    ids = [hashlib.sha1(str(n).encode()).hexdigest() for n in range(500)]
    ids += ["0" * 40, "f" * 40, "1234567890" * 4]
    for identifier in ids:
        assert credentials.redact(identifier) == identifier, identifier
    kept = credentials.redact_all({"tree": ids[0], "start_commit": ids[1], "trees": ids})
    assert kept == {"tree": ids[0], "start_commit": ids[1], "trees": ids}


# --- SAFE-4 on a stream: the raw words never reach the writer ----------------
#
# `delegate` appends what the harness says to the run's log as it arrives, so
# there is no moment at which the raw text is on disk. What is redacted is a
# LINE: a machine-readable harness stream is one object per line, and a value
# split across two of the harness's own writes is still one line.
#
# A harness has two streams and they are kept in ONE file, so what comes out of
# here always ends in a newline -- including the last thing a stream says. Two
# unfinished lines, one from each stream, must never become one.


def _written():
    """A writer that keeps every (stream, raw, cleaned) it was given, in order."""
    wrote = []
    return wrote, lambda which, raw, cleaned: wrote.append((which, raw, cleaned))


def _kept(wrote):
    """What would reach the disk: the cleaned half of everything written."""
    return "".join(cleaned for _, _, cleaned in wrote)


def _raw(wrote):
    """What is kept in memory for the scan: the raw half, in arrival order."""
    return "".join(raw for _, raw, _ in wrote)


def test_a_value_split_across_two_writes_of_one_line_is_still_removed():
    secret = _openai_style()
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    stream.wrote('{"text":"here is ' + secret[: len(secret) // 2])
    stream.wrote(secret[len(secret) // 2 :] + ' and A-WITNESS"}\n')
    stream.ended()
    assert secret not in _kept(wrote), "the value was written out in two halves"
    assert "A-WITNESS" in _kept(wrote), "the rest of the line was lost with it"
    assert "[removed]" in _kept(wrote)


def test_nothing_of_a_line_is_written_before_the_line_has_ended():
    """Half a credential written out now cannot be taken back when the rest arrives."""
    secret = _openai_style()
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    stream.wrote('{"text":"here is ' + secret[: len(secret) // 2])
    assert wrote == [], "a half-finished line reached the writer"


def test_a_finished_line_is_written_as_soon_as_it_ends():
    """OBS-1: progress is readable while the run is going, so a line is not held back."""
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    stream.wrote('{"type":"step_start"}\n{"type":"text","part":{"text":"half')
    assert _kept(wrote) == '{"type":"step_start"}\n'


def test_every_line_handed_on_ends_in_a_newline_including_the_last():
    """Two streams share one file: an unfinished line must not be able to join another."""
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    stream.wrote("one\ntwo\nthree, which the harness never finished")
    stream.ended()
    for _, raw, cleaned in wrote:
        assert raw.endswith("\n") and cleaned.endswith("\n"), (raw, cleaned)
    assert _kept(wrote) == "one\ntwo\nthree, which the harness never finished\n"


def test_two_streams_halves_cannot_stand_on_one_line():
    """Neither half is a value. Put side by side without a newline, the two are one."""
    secret = _openai_style()
    wrote, write = _written()
    out = credentials.RedactedAsItArrives(write, "stdout")
    err = credentials.RedactedAsItArrives(write, "stderr")
    out.wrote("the key is " + secret[: len(secret) // 2])
    err.wrote(secret[len(secret) // 2 :] + " and A-WITNESS")
    out.ended()
    err.ended()
    assert secret not in _kept(wrote), "the two streams' last words made one value"
    assert secret not in _raw(wrote), "what the scan reads holds a value neither stream said"
    assert "A-WITNESS" in _kept(wrote)


def test_which_stream_said_it_is_kept_with_each_line():
    wrote, write = _written()
    credentials.RedactedAsItArrives(write, "stdout").wrote("out\n")
    credentials.RedactedAsItArrives(write, "stderr").wrote("err\n")
    assert [which for which, _, _ in wrote] == ["stdout", "stderr"]


def test_the_raw_line_is_handed_on_beside_the_cleaned_one():
    """The scan when the attempt stops reads the raw words; only the cleaned ones are written."""
    secret = _openai_style()
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    stream.wrote(f"api_key={secret}\n")
    assert secret in _raw(wrote) and secret not in _kept(wrote)


def test_a_private_key_written_over_many_lines_is_removed_line_by_line():
    """`redact` spans newlines for a key block; a stream sees one line at a time."""
    body = "MIIEpAIBAAKCAQEA7synthetic"
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    for line in ("-----BEGIN RSA PRIVATE KEY-----", body, body + "abc",
                 "-----END RSA PRIVATE KEY-----", "A-WITNESS after the block"):
        stream.wrote(line + "\n")
    stream.ended()
    assert body not in _kept(wrote), "the key's body was written out"
    assert "A-WITNESS after the block" in _kept(wrote), "everything after the block was swallowed"


def test_what_the_stream_writes_is_what_redact_would_have_written():
    secret = _openai_style()
    text = (f"token = '{secret}'\nordinary line\nhttps://user:{secret}@example.invalid/x\n"
            "API_KEY=YOUR_API_KEY\n")
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    for character in text:  # one character at a time: the worst a harness can do
        stream.wrote(character)
    stream.ended()
    assert _kept(wrote) == credentials.redact(text)


def test_redacting_what_the_stream_wrote_again_changes_nothing():
    """The invariant the kept log has to satisfy, asked of the stream itself."""
    secret = _openai_style()
    wrote, write = _written()
    stream = credentials.RedactedAsItArrives(write)
    for piece in (f"token = '{secret}'\n", "-----BEGIN RSA PRIVATE KEY-----\n",
                  "MIIEpAIBAAKCAQEA7synthetic\n", f"Bearer {secret}\n", "A-WITNESS"):
        stream.wrote(piece)
    stream.ended()
    assert "A-WITNESS" in _kept(wrote)
    assert credentials.redact(_kept(wrote)) == _kept(wrote)


def test_a_value_that_continues_past_an_escaped_newline_is_still_a_hit():
    """Codex, 2026-09-25 (S1, L2): `TOKEN=abcDEF12345\\n<tail>` was a hit on main and not after
    the escape fix. Value material before the escape means the assignment is filled: the value
    is read through the escape, as main read it. Only an escape straight after the separator
    ends an empty value (the false positive the fix was for)."""
    tail = "Q7wZ2xL9pK4mN8vB3cR6tY1uH5jG0dF"
    assert credentials.scan_text(f"TOKEN=abcDEF12345\\n{tail}") == [{"line": 1, "kind": "token assignment"}]
    assert credentials.scan_text('{"token": "abcDEF12345\\n' + tail + '"}') != []
    assert tail not in credentials.redact(f"TOKEN=abcDEF12345\\n{tail}")
    assert credentials.scan_text('self.write_env("LEDGER_SYNC_TOKEN=\\nLEDGER_FILE=\\n")') == []


def test_a_key_shaped_credential_straight_after_an_escaped_newline_is_still_a_hit():
    """Codex's re-check, 2026-09-25 (S1, L2): `TOKEN=\\nsk-<key>` was a hit on main through the
    assignment rule. The assignment now ends at the escape, and the key rule's word boundary does
    not fall between the `n` of the escape and the `s` of the key, so nothing found it. A key
    shape begins after an escaped whitespace character as it begins after a real one."""
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2
    aws = "AKIA" + "ABCDEFGHIJKLMNOP"
    for line in (f"TOKEN=\\n{key}", f"TOKEN=\\r{key}", f'{{"token": "\\n{key}"}}', f"KEY=\\t{aws}"):
        assert credentials.scan_text(line) != [], line
        assert key not in credentials.redact(line) and aws not in credentials.redact(line), line


def test_a_generic_secret_on_the_line_after_an_escaped_newline_is_still_a_hit(tmp_path):
    """Codex's third look, 2026-09-26 (S1, L2): `TOKEN=\\n<high-entropy value>` was a hit on main,
    the escape read as part of the value, and after the escape fix nothing found it: the
    assignment ended at the escape and a bare high-entropy string is no key shape. The value may
    begin with an escaped newline when what follows is not itself an assignment; when it is
    (`TOKEN=\\nLEDGER_FILE=\\n`, the false positive the round fixed), the assignment is empty."""
    secret = _high_entropy_value(28)
    for line in (f"TOKEN=\\n{secret}", f"TOKEN=\\r{secret}", f'{{"token": "\\n{secret}"}}'):
        assert credentials.scan_text(line) != [], line
        assert secret not in credentials.redact(line), line
    # In a file read strictly. In a code file the same text, written inside a longer string literal
    # (`ENV = "TOKEN=\\n<secret>"` in a .py), is a value the name rule no longer reads: only a quoted
    # value counts there (the founder's answer of 2026-09-29, which gives up a secret written
    # unquoted in a code file).
    (tmp_path / "write_env.sh").write_text(f'printf "TOKEN=\\n{secret}" > .env\n')
    assert credentials.scan(tmp_path)["hits"], "the file scan finds it too"
    assert credentials.scan_text('self.write_env("LEDGER_SYNC_TOKEN=\\nLEDGER_FILE=\\n")') == []
    assert credentials.scan_text("TOKEN=\\nOTHER_NAME=\\n") == []


# --- the name rule by the type of file: the founder's answer of 2026-09-29 ---------------------------
#
# "in a code file, only a quoted value counts; unquoted values still count in .env, shell, YAML, INI,
# Dockerfiles, Makefiles, Markdown and any file of a type Routemark does not know; the rules that know
# a key by its own shape are unchanged and fire everywhere; every finding names the rule and the name
# it matched, never the value." Measured first: 147 hits over about 205,000 lines of real code, every
# one a code expression. The first three below are the MacBook trial's, the ones that blocked merges.


@pytest.mark.parametrize("name, line", [
    ("test_accounts.py", "    other_token = _make_other_account(client, email_for_the_second_parent)"),
    ("SignIn.tsx", "  const passwordRef = useRef<HTMLInputElement>(null);"),
    ("SignIn.tsx", "      password: values.password_as_typed_by_the_parent,"),
    ("client.go", "\tsessionToken = strings.TrimSpace(response.Header.Get(headerName))"),
    ("Auth.java", "        this.refreshToken = tokenStore.readTheRefreshToken(accountId);"),
    # The script blocks of a single-file component are JavaScript or TypeScript (a reviewer, 2026-09-29).
    ("Form.vue", "      password: this.form.password_typed,"),
    ("Form.svelte", "  let password = values.password_typed;"),
    ("Page.astro", "const token = Astro.cookies.get(cookieName);"),
])
def test_a_code_expression_given_to_a_credential_name_in_a_code_file_is_not_a_hit(tmp_path, name, line):
    (tmp_path / name).write_text(line + "\n")
    assert credentials.scan(tmp_path)["hits"] == []


@pytest.mark.parametrize("name, line", [
    ("settings.py", 'DB_PASSWORD = "<v>"'),
    ("settings.py", "db_password = '<v>'"),
    ("config.ts", 'export const apiKey = "<v>";'),
    ("config.ts", "const client = connect({ token: '<v>' });"),
    ("config.js", "const secret = `<v>`;"),
    ("main.go", 'var accessKey = "<v>"'),
    ("Main.kt", 'val password = "<v>"'),
    ("app.rb", "client = Api.new(api_key: '<v>')"),
    ("Form.vue", "  const password = '<v>';"),
    ("Form.svelte", 'let apiKey = "<v>";'),
    ("Page.astro", "const secret = `<v>`;"),
])
def test_a_quoted_literal_given_to_a_credential_name_in_a_code_file_is_still_a_hit(tmp_path, name, line):
    secret = _high_entropy_value()
    (tmp_path / name).write_text(line.replace("<v>", secret) + "\n")
    hits = credentials.scan(tmp_path)["hits"]
    assert [(h["path"], h["line"]) for h in hits] == [(name, 1)], hits
    assert secret not in repr(hits)


@pytest.mark.parametrize("name, line", [
    (".env", "DB_PASSWORD=<v>"),
    ("deploy.sh", "export API_TOKEN=<v>"),
    ("config.yaml", "  password: <v>"),
    ("config.yml", "secret: <v>"),
    ("settings.ini", "access_key = <v>"),
    ("Dockerfile", "ENV API_KEY=<v>"),
    ("Makefile", "API_TOKEN = <v>"),
    ("README.md", "Set `token=<v>` in your shell."),
    ("notes.txt", "password: <v>"),
    ("secrets.unknownext", "token=<v>"),
    ("settings.py.example", "PASSWORD=<v>"),
])
def test_an_unquoted_value_given_to_a_credential_name_outside_a_code_file_is_still_a_hit(tmp_path, name, line):
    secret = _high_entropy_value()
    (tmp_path / name).write_text(line.replace("<v>", secret) + "\n")
    hits = credentials.scan(tmp_path)["hits"]
    assert [(h["path"], h["line"]) for h in hits] == [(name, 1)], hits
    assert secret not in repr(hits)


@pytest.mark.parametrize("name, made", [
    ("keys.py", lambda: f"other_token = {_openai_style()}"),       # unquoted, as no Python would have it
    ("keys.ts", lambda: f"const auth = {_github_token()};"),
    ("keys.go", lambda: f"id := {_aws_access_key_id()}"),
    ("keys.rs", lambda: f"let header = {_bearer_token()};"),
    ("keys.java", lambda: f"String jwt = {_jwt()};"),
    ("keys.swift", lambda: f"let url = {_url_with_credentials()}"),
    ("keys.vue", lambda: f"const auth = {_github_token()};"),
    ("keys.svelte", lambda: f"let header = {_bearer_token()};"),
    ("keys.astro", lambda: f"const id = {_aws_access_key_id()};"),
])
def test_a_key_known_by_its_own_shape_is_a_hit_in_a_code_file_quoted_or_not(tmp_path, name, made):
    (tmp_path / name).write_text(made() + "\n")
    hits = credentials.scan(tmp_path)["hits"]
    assert hits and {h["path"] for h in hits} == {name}, hits


def test_a_private_key_block_is_a_hit_in_a_code_file(tmp_path):
    (tmp_path / "fixture.py").write_text("KEY = '''\n" + _private_key_block() + "'''\n")
    assert [h["kind"] for h in credentials.scan(tmp_path)["hits"]] == ["private key block"]


def test_a_finding_of_the_name_rule_names_the_rule_and_the_name_it_matched_never_the_value(tmp_path):
    secret = _high_entropy_value()
    (tmp_path / ".env").write_text(f"DB_PASSWORD={secret}\n")
    (tmp_path / "settings.py").write_text(f'upstream_api_key = "{secret}"\n')
    (tmp_path / "config.json").write_text('{"refresh_token": "' + secret + '"}\n')
    kinds = {h["path"]: h["kind"] for h in credentials.scan(tmp_path)["hits"]}
    assert set(kinds) == {".env", "settings.py", "config.json"}, kinds
    for path, name, rule in ((".env", "DB_PASSWORD", "the name rule"),
                             ("settings.py", "upstream_api_key", "the name rule"),
                             ("config.json", "refresh_token", "the quoted-name rule")):
        assert name in kinds[path] and rule in kinds[path], kinds[path]
        assert secret not in kinds[path]
        assert credentials.redact(kinds[path]) == kinds[path], "a finding's words would change where printed"


def test_a_name_that_is_itself_credential_shaped_is_removed_from_the_finding(tmp_path):
    key = _openai_style()
    (tmp_path / "leak.env").write_text(f"{key}_token={_high_entropy_value()}\n")
    hits = credentials.scan(tmp_path)["hits"]
    assert len(hits) == 2 and key not in repr(hits), hits


def test_the_same_line_already_there_is_still_already_there_in_a_code_file(tmp_path):
    """The kind is part of what SAFE-4's start-commit comparison reads: the same line, the same finding."""
    line = f'db_password = "{_high_entropy_value()}"\n'
    (tmp_path / "settings.py").write_text(line)
    at_the_start = {b"settings.py": ("file", line.encode())}
    scanned = credentials.scan(tmp_path, before=lambda path: at_the_start.get(path))
    assert scanned["hits"] == [] and [h["path"] for h in scanned["already_there"]] == ["settings.py"], scanned
