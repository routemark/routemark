"""SAFE-4, OBS-1, FIX-2: what a run's record keeps of the harness's words, redacted as what is kept.

The F2 round (ROU-95), the founder's decision of 2026-10-06 in his words: "exit facts first then
the redaction." Until then `delegate._carry_out` put the harness's whole raw output through the
remover a second time (every line had already gone through it as it arrived) and read the
record's words -- the final message, `harness_error`, `last_step` -- off the redacted stream: on a
374 MB Prime log that pass took 24 minutes, with the harness's facts not yet on the record. Now
the adapter reads the raw output once and what it hands back, a small structure, goes through
`credentials.redact_all_said` on its way onto the record.

The one subtlety (the round's brief): the final message used to be redacted INSIDE the JSON
stream and then extracted. It is extracted first now, and then redacted in the form the stream
carried it (`credentials.redact_said`): written back into a line of JSON, redacted as that line,
and read out again, so what the record keeps is what it kept before the round. Redacted as plain
text, one line at a time, it kept a value on a later line than its name; a rule added to read
plain text across its line breaks then caught more than the stream had in every text the remover
is given, a reviewer's finding included (the round's second fix pass). So every value below is
tried in both forms: inside the stream as the fake harness writes it, and as the words the
adapter extracts. And a field an adapter cuts to length is redacted before the cut, so a key the
cut halves leaves no head behind.

Every value here is synthetic, built in the file so no literal secret-shaped string sits in it.
"""

from __future__ import annotations

import json

import pytest
import routemark_driver as routemark

from routemark import credentials
from routemark.harnesses import opencode, prime
from test_harness_prime import install, machine, project  # noqa: F401  (fixtures)

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
SYNTHETIC_PASSWORD = "Synth3tic" + "Pa55wOrdQ7xZ"
LONG_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 3  # 51 characters: longer than any cut it is meant to straddle
WITNESS = "THE-DELEGATE-SAID-THIS"
PADDED = "Qz7Lm2Vt9Rk4" + "Wp8Xn3BcYd6F=="  # base64 with its padding: its own `=` is no assignment


def _kept(machine, account) -> str:
    return (machine.state / "runs" / account["run"] / "run.json").read_text()


def _delegated(machine, project, **settings):
    install(machine, **settings)
    done, account = routemark.delegate(machine, project, harness="prime", task="Write a greeting.")
    assert account is not None, done.stdout + done.stderr
    return done, account


# --- through the fake Prime: the value inside the JSON stream, as a harness writes it ---------


@pytest.mark.parametrize("final, secret", [
    (f"I used the key {SYNTHETIC_KEY} and also {WITNESS}", SYNTHETIC_KEY),
    # A quoted name in the delegate's prose: inside the stream its quotes are written \".
    (f'the config says \\"password\\": \\"{SYNTHETIC_PASSWORD}\\" and also {WITNESS}', SYNTHETIC_PASSWORD),
    # A value on the line after its name: inside the stream the line break is the two characters \n.
    (f"password=\\n{SYNTHETIC_PASSWORD} and also {WITNESS}", SYNTHETIC_PASSWORD),
], ids=["key", "quoted-name", "next-line"])
def test_a_credential_in_primes_final_message_is_not_kept_on_the_record(machine, project, final, secret):
    done, account = _delegated(machine, project, final=final)
    assert WITNESS in (account["message"] or ""), f"the final message was not read at all: {account['message']!r}"
    assert secret not in _kept(machine, account), "the value the harness signed off with is on the run's record"
    assert secret not in done.stdout + done.stderr


def test_a_credential_in_primes_own_error_words_is_not_kept_on_the_record(machine, project):
    """Prime's `errorMessage` is kept twice: as `harness_error` and, the run having ended in it, as
    the run's last words."""
    done, account = _delegated(machine, project, fail="quota-after-work",
                               refusal=f"429 the key {SYNTHETIC_KEY} is over its limit")
    error = account.get("harness_error") or {}
    assert "429" in (error.get("message") or ""), f"Prime's own error words were not read: {error}"
    kept = json.loads(_kept(machine, account))
    assert SYNTHETIC_KEY not in json.dumps(kept.get("harness_error")), \
        "the value in the harness's error words is in harness_error on the run's record"
    assert SYNTHETIC_KEY not in json.dumps(kept), "the value in the harness's error words is on the run's record"
    assert SYNTHETIC_KEY not in done.stdout + done.stderr


@pytest.mark.parametrize("stops, piece", [
    (f"stop {SYNTHETIC_KEY}", SYNTHETIC_KEY),
    # The cut at 40 falls inside the key: what is kept of it is its head, too short to be a key.
    (f"stop; the provider said {LONG_KEY}", LONG_KEY[:16]),
], ids=["whole", "straddling-the-cut"])
def test_a_credential_in_how_primes_last_call_ended_is_not_kept_on_the_record(machine, project, stops, piece):
    """`last_step.reason` is Prime's `stopReason`, redacted, then cut to 40 characters."""
    done, account = _delegated(machine, project, stops=stops)
    reason = (account.get("last_step") or {}).get("reason") or ""
    assert reason.startswith("stop"), f"how the last call ended was not read: {account.get('last_step')}"
    assert piece not in _kept(machine, account), \
        "the value in how the harness's last call ended is on the run's record"
    assert piece not in done.stdout + done.stderr


def test_a_key_block_that_ends_the_harnesss_standard_error_leaves_no_line_of_its_body_on_the_record(
        machine, project):
    """`said_on_stderr` keeps the last few lines of standard error, and a key's body lines say
    nothing of being one on their own: its header is many lines up. What is kept is cut from the
    redacted text, so the block is seen whole."""
    body = [f"FAKEKEYBODYLINE{line:02d}" + "AbCd" * 12 for line in range(10)]
    said = machine.tmp / "said-on-stderr.txt"
    said.write_text("\n".join(["the harness could not go on", "-----BEGIN RSA PRIVATE KEY-----", *body,
                               "-----END RSA PRIVATE KEY-----"]) + "\n")
    done, account = _delegated(machine, project, fail="quota-after-work", errfile=str(said))
    assert account.get("said_on_stderr"), f"nothing of standard error was kept: {sorted(account)}"
    kept = _kept(machine, account)
    assert not [line for line in body if line in kept], \
        f"a line of the key's body is on the run's record: {account['said_on_stderr']}"


# --- the plain string the adapter extracts, and the stream it came from ------------------------


def _prime_stream(parts, stop="stop", error=None) -> str:
    message = {"role": "assistant", "content": parts, "stopReason": stop,
               "usage": {"input": 1, "output": 1, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 2}}
    if error is not None:
        message["errorMessage"] = error
    return "\n".join(json.dumps(event) for event in (
        {"type": "session", "id": "01fake00-0000-7000-8000-000000000001"},
        {"type": "message_end", "message": message})) + "\n"


def _opencode_stream(text=None, error=None) -> str:
    events = [{"type": "step_start", "sessionID": "ses_fake"}]
    if text is not None:
        events.append({"type": "text", "sessionID": "ses_fake", "part": {"type": "text", "text": text}})
    events.append({"type": "step_finish", "sessionID": "ses_fake",
                   "part": {"type": "step-finish", "reason": "stop", "tokens": {"input": 1, "output": 1}}})
    if error is not None:
        events.append({"type": "error", "sessionID": "ses_fake",
                       "error": {"name": "APIError", "data": {"message": error, "statusCode": 403}}})
    return "\n".join(json.dumps(event) for event in events) + "\n"


# What the delegate's prose can hold, as the plain text the adapter extracts it to.
_SAID = {
    "key": (f"I used {SYNTHETIC_KEY} there", SYNTHETIC_KEY),
    "quoted-name": (f'the config says "password": "{SYNTHETIC_PASSWORD}" there', SYNTHETIC_PASSWORD),
    "single-quoted-name": (f"the config says 'api_key': '{SYNTHETIC_PASSWORD}' there", SYNTHETIC_PASSWORD),
    "name-given-a-value": (f"export API_TOKEN={SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    "escaped-quotes-in-prose": (f'run: echo \\"password\\": \\"{SYNTHETIC_PASSWORD}\\"', SYNTHETIC_PASSWORD),
    "json-in-prose": (json.dumps({"password": SYNTHETIC_PASSWORD}), SYNTHETIC_PASSWORD),
    "next-line": (f"password=\n{SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    "next-line-crlf": (f"token:\r\n{SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    # A value on a LATER line than its name, as a model lays one out. Inside the stream the rules
    # read the message beside its name as one string, `\s` crossing the break (`_beside_its_name`);
    # read one line at a time, the plain string kept every one of these (the F2 round's review).
    "later-line-indented": (f"token:\n    {SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    "later-line-blank-between": (f"API_TOKEN=\n\n{SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    "later-line-quoted-name": (f'"password":\n"{SYNTHETIC_PASSWORD}"', SYNTHETIC_PASSWORD),
    "later-line-backquoted": (f"api_key:\n\n`{SYNTHETIC_PASSWORD}`", SYNTHETIC_PASSWORD),
    "later-line-nested": (f"auth:\n  token:\n    {SYNTHETIC_PASSWORD}\n", SYNTHETIC_PASSWORD),
    "later-line-tab": (f"password =\n\t{SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    "later-line-separator": (f"password\n= {SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    "later-line-bearer": (f"Authorization: Bearer\n{SYNTHETIC_PASSWORD * 2}", SYNTHETIC_PASSWORD * 2),
    "later-line-crlf-indented": (f"token:\r\n    {SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
    # Codex's cases against the first fix pass's rule (2026-10-06): a base64 value whose padding
    # was read as "another assignment", a value behind a Markdown fence, and several blank lines.
    "later-line-base64-padded": (f"password:\n{PADDED}", PADDED),
    "later-line-fenced": (f"password:\n```text\n{SYNTHETIC_PASSWORD}\n```", SYNTHETIC_PASSWORD),
    "later-line-many-blanks": (f"token:\n\n\n\n{SYNTHETIC_PASSWORD}", SYNTHETIC_PASSWORD),
}

# Words the stream form did NOT redact, or redacted only in part, kept beside the cases above for
# the comparison below: what the record keeps of them is what it kept before the round, no more.
_SAID_AS_BEFORE = {
    # A Markdown heading line between the name and its value: neither form ever removed this one.
    "later-line-behind-a-heading": f"token:\n# Production\n{SYNTHETIC_PASSWORD}",
    "ordinary-prose": "The parser reports token:\nconfiguration remains unchanged.",
    "an-empty-assignment-then-another": "LEDGER_SYNC_TOKEN=\nLEDGER_FILE=\n",
    "no-credential": "I wrote the greeting.\nIt is in hello.txt.",
}


def _as_the_stream_kept_it(text: str) -> str:
    """The words as the record kept them before the F2 round: a line of OpenCode's stream holding
    them, redacted as it stood, and the words read back out of it."""
    line = _opencode_stream(text).split("\n")[1]
    return json.loads(credentials.redact(line))["part"]["text"]


@pytest.mark.parametrize("name", sorted(_SAID))
def test_what_the_delegate_said_is_redacted_in_the_form_the_stream_carried_it(name):
    text, secret = _SAID[name]
    assert secret not in credentials.redact_said(text), f"{name}: the words as the record keeps them keep the value"
    # The same words as the run's kept log holds them, a line of the stream redacted as it arrived.
    line = _opencode_stream(text).split("\n")[1]
    assert secret not in credentials.redact(line), f"{name}: the stream's line, as the log keeps it, keeps the value"
    for adapter, stream in ((prime, _prime_stream([{"type": "text", "text": text}])),
                            (opencode, _opencode_stream(text))):
        read = adapter.read(stream)
        assert read["message"], f"{name}: {adapter.NAME} read no final message"
        assert secret not in json.dumps(credentials.redact_all_said(read)), \
            f"{name}: {adapter.NAME}'s read, redacted as it is kept, keeps the value"


def test_a_value_behind_a_markdown_fence_goes_with_the_fence_as_the_stream_form_took_it():
    """Inside the stream the value after `password:` ran on through the escaped line breaks and the
    fence to the end of the string, and all of it went: the record keeps exactly that."""
    assert credentials.redact_said(_SAID["later-line-fenced"][0]) == "password:[removed]"


@pytest.mark.parametrize("name", sorted(_SAID) + sorted(_SAID_AS_BEFORE))
def test_the_record_keeps_the_harnesss_words_as_the_stream_form_kept_them(name):
    """What the record keeps of the harness's words is, by construction, what it kept before the
    F2 round, when they were redacted inside a line of the stream and read out: no less, and no
    more either (the founder's standing no to widening the remover)."""
    text = _SAID[name][0] if name in _SAID else _SAID_AS_BEFORE[name]
    assert credentials.redact_said(text) == _as_the_stream_kept_it(text), \
        f"{name}: the record's words differ from what the stream form kept"


def test_a_value_on_a_later_line_than_its_name_goes_and_its_name_stays():
    """The stream form takes the value and keeps the words around it. A `redact_said` that kept
    nothing of the harness's words would keep nothing of the value either, and the test above,
    which asks only for the value to be gone, would pass it: this one asks for both."""
    kept = credentials.redact_said(f"token:\n    {SYNTHETIC_PASSWORD}")
    assert SYNTHETIC_PASSWORD not in kept, f"the value on a later line than its name is kept: {kept!r}"
    assert kept.startswith("token:"), f"the words around the value were not kept: {kept!r}"


# Codex's case against the second fix pass (2026-10-06): a key block in the harness's words. Its
# body was removed with a REAL line break after it inside the one-line JSON form, the line no longer
# decoded, the words were redacted as plain text one line at a time, and a value on a later line
# than its name, which the stream form removed, was kept. Behind a CRLF the stream form itself kept
# the block's body, its `\\n` not being `\\r\\n`, until the follow-up below. The key's header is a credential's shape of its own
# and always goes; its footer is ordinary words.
_PEM_BODY = "AbCd1234" * 6
_PEM_BLOCK = ["-----BEGIN RSA PRIVATE KEY-----", _PEM_BODY, "-----END RSA PRIVATE KEY-----"]
_BESIDE_A_KEY_BLOCK = {
    "block-after": ["password:", SYNTHETIC_PASSWORD, *_PEM_BLOCK],
    "block-before": [*_PEM_BLOCK, "password:", SYNTHETIC_PASSWORD],
}


@pytest.mark.parametrize("ending", ["\n", "\r\n"], ids=["lf", "crlf"])
@pytest.mark.parametrize("name", sorted(_BESIDE_A_KEY_BLOCK))
def test_a_value_on_a_later_line_beside_a_key_block_goes_and_the_words_around_it_stay(name, ending):
    kept = credentials.redact_said(ending.join(_BESIDE_A_KEY_BLOCK[name]))
    assert SYNTHETIC_PASSWORD not in kept, \
        f"{name}: a value on a later line than its name is kept beside a key block: {kept!r}"
    assert _PEM_BODY not in kept, f"{name}: the key block's body is kept: {kept!r}"
    assert "password:" in kept and _PEM_BLOCK[-1] in kept, f"{name}: the words were not kept: {kept!r}"


def test_words_the_stream_form_cannot_read_back_are_kept_as_nothing(monkeypatch):
    """When the redacted line of JSON does not decode, nothing of the words is kept: that is what
    the stream form kept of such a line (the adapter read nothing of it), and a fallback to the
    plain text, redacted one line at a time, can keep more than the stream form did."""
    monkeypatch.setattr(credentials, "redact", lambda text: '{"text":"cut short')
    assert credentials.redact_said(f"token:\n    {SYNTHETIC_PASSWORD}") == credentials.REMOVED, \
        "words whose redacted line does not decode were kept as something"


def test_the_remover_reads_a_plain_text_one_line_at_a_time_as_it_did_before_the_round():
    """`redact` on a plain text is what it was before the F2 round. The first fix pass made it read
    the whole text as one string, and `token:` at the end of one line of ordinary prose then took
    the next line's first word for its value, in every text the remover is given: a reviewer's
    finding said at judge time as much as the harness's words (Codex, 2026-10-06). And
    `LEDGER_SYNC_TOKEN=` with `LEDGER_FILE=` under it is an empty assignment and another one."""
    for text in ("The parser reports token:\nconfiguration remains unchanged.",
                 "LEDGER_SYNC_TOKEN=\nLEDGER_FILE=\n", "LEDGER_SYNC_TOKEN=\r\nLEDGER_FILE=\n",
                 "LEDGER_SYNC_TOKEN:\n    LEDGER_FILE=\n"):
        assert credentials.redact(text) == text, f"the remover read across a line break: {text!r}"


def test_a_key_the_stream_wrote_in_two_parts_is_one_value_once_the_parts_are_read_together():
    """Inside the stream each of Prime's text parts is its own JSON string, and half a key in each
    is too short for the remover; the adapter joins them, and the record's words are redacted after."""
    half = len(SYNTHETIC_KEY) // 2
    read = prime.read(_prime_stream([{"type": "text", "text": f"the key {SYNTHETIC_KEY[:half]}"},
                                     {"type": "text", "text": f"{SYNTHETIC_KEY[half:]} there"}]))
    assert SYNTHETIC_KEY in read["message"], "the parts were not joined: this test no longer tries anything"
    assert SYNTHETIC_KEY not in json.dumps(credentials.redact_all_said(read))


@pytest.mark.parametrize("adapter, stream", [
    (prime, _prime_stream([], stop="error", error=f"429 the key {SYNTHETIC_KEY} is over its limit")),
    (opencode, _opencode_stream(error=f"403 the key {SYNTHETIC_KEY} is over its limit")),
], ids=["prime", "opencode"])
def test_a_credential_in_the_harnesss_error_words_is_redacted_as_the_record_keeps_them(adapter, stream):
    read = adapter.read(stream)
    assert read["harness_error"]["message"], "the harness's error words were not read"
    assert SYNTHETIC_KEY not in json.dumps(credentials.redact_all_said(read))


# --- a field an adapter cuts to length: the remover first, then the cut ------------------------
#
# The F2 round's review: once the record's words were read off the RAW output, two cuts ran before
# the remover, and a cut that halves a key leaves a head too short for any rule to know. Each
# adapter's own `_cut` already redacted first for this reason; these two are the same thing.


def _opencode_refused(command: str) -> str:
    events = [
        {"type": "step_start", "sessionID": "ses_fake"},
        {"type": "tool_use", "sessionID": "ses_fake", "timestamp": 0,
         "part": {"type": "tool", "tool": "bash", "state": {
             "status": "error", "input": {"command": command},
             "error": opencode._PERMISSION_REFUSED + " ..."}}},
        {"type": "step_finish", "sessionID": "ses_fake",
         "part": {"type": "step-finish", "reason": "stop", "tokens": {"input": 1, "output": 1}}},
    ]
    return "\n".join(json.dumps(event) for event in events) + "\n"


def test_a_key_the_cut_of_what_opencode_asked_halves_leaves_no_piece_of_it_on_the_record():
    """OBS-4's `asked`: the input of a refused call, kept to 500 characters."""
    command = "x" * (500 - len('{"command": "') - 14) + " " + LONG_KEY + " done"
    said = json.dumps({"command": command}, sort_keys=True)
    assert said.index(LONG_KEY) < 500 < said.index(LONG_KEY) + len(LONG_KEY), \
        "the cut no longer falls inside the key: this test no longer tries anything"
    read = opencode.read(_opencode_refused(command))
    assert read["asked"][0]["question"], "what the delegate asked was not read"
    assert LONG_KEY[:13] not in json.dumps(credentials.redact_all_said(read)), \
        "the head of a key the cut of what was asked halved is on the record"


def test_a_key_the_cut_of_how_primes_last_call_ended_halves_leaves_no_piece_of_it_on_the_record():
    """FIX-2's `last_step.reason`: Prime's `stopReason`, kept to 40 characters."""
    reason = "length; the request with " + LONG_KEY
    assert reason.index(LONG_KEY) < 40 < reason.index(LONG_KEY) + len(LONG_KEY), \
        "the cut no longer falls inside the key: this test no longer tries anything"
    read = prime.read(_prime_stream([{"type": "text", "text": "hi"}], stop=reason))
    assert read["last_step"]["reason"], "how the last call ended was not read"
    assert LONG_KEY[:15] not in json.dumps(credentials.redact_all_said(read)), \
        "the head of a key the cut of how the last call ended halved is on the record"


# --- end to end: nothing of the value in the record or in any line Routemark prints -------------
#
# The F2 round's adversarial review (its probe, made the regression test): each case runs a real
# `routemark delegate` against a fake harness and reads `delegate --json`, the run's `run.json`,
# `progress` (--json and plain), `report` (--json and plain) and `judge`. A fake's settings go
# INSIDE a JSON string as they stand: `\\n` there is the JSON escape for a line break, `\\"` an
# escaped quote.

_GITHUB_TOKEN = "ghp_" + "Qz7Lm2Vt9Rk4Wp8Xn3BcYd6F"
_KEY_BODY_LINES = [f"FAKEKEYBODYLINE{line:02d}" + "AbCd" * 12 for line in range(6)]
_KEY_BLOCK_IN_JSON = "\\n".join(["-----BEGIN RSA PRIVATE KEY-----", *_KEY_BODY_LINES,
                                  "-----END RSA PRIVATE KEY-----"])
_PW = SYNTHETIC_PASSWORD

# (harness, the fake's settings, what must appear nowhere)
_EVERYWHERE = {
    # the delegate's final message
    "prime-final-key": ("prime", {"final": f"done, I used {SYNTHETIC_KEY} there"}, [SYNTHETIC_KEY]),
    "opencode-final-key": ("opencode", {"final": f"done, I used {SYNTHETIC_KEY} there"}, [SYNTHETIC_KEY]),
    "prime-final-github": ("prime", {"final": f"token {_GITHUB_TOKEN} ok"}, [_GITHUB_TOKEN]),
    "prime-final-key-block": ("prime", {"final": "here it is\\n" + _KEY_BLOCK_IN_JSON + "\\nend"},
                              _KEY_BODY_LINES),
    "opencode-final-key-block": ("opencode", {"final": "here it is\\n" + _KEY_BLOCK_IN_JSON + "\\nend"},
                                 _KEY_BODY_LINES),
    # a quoted name in the final message's prose
    "prime-final-quoted-name": ("prime", {"final": f'cfg \\"password\\": \\"{_PW}\\" ok'}, [_PW]),
    "opencode-final-quoted-name": ("opencode", {"final": f'cfg \\"password\\": \\"{_PW}\\" ok'}, [_PW]),
    "opencode-final-single-quoted-name": ("opencode", {"final": f"cfg 'api_key': '{_PW}' ok"}, [_PW]),
    # a value split by a JSON escape
    "prime-final-key-u-escaped": ("prime", {"final": "x " + SYNTHETIC_KEY[:6] + "\\u00"
                                            + format(ord(SYNTHETIC_KEY[6]), "x") + SYNTHETIC_KEY[7:] + " y"},
                                  [SYNTHETIC_KEY]),
    "opencode-final-name-u-escaped": ("opencode", {"final": f"pass\\u0077ord={_PW}"}, [_PW]),
    # a value on the line after its name, and on a later one
    "opencode-final-next-line": ("opencode", {"final": f"API_TOKEN=\\n{_PW}"}, [_PW]),
    "prime-final-later-line-indented": ("prime", {"final": f"token:\\n    {_PW}"}, [_PW]),
    "opencode-final-later-line-indented": ("opencode", {"final": f"token:\\n    {_PW}"}, [_PW]),
    "opencode-final-later-line-blank-between": ("opencode", {"final": f"API_TOKEN=\\n\\n{_PW}"}, [_PW]),
    "opencode-final-later-line-quoted": ("opencode", {"final": f'\\"password\\":\\n\\"{_PW}\\"'}, [_PW]),
    # Codex's cases against the first fix pass (2026-10-06): base64 padding, a Markdown fence
    "prime-final-later-line-base64-padded": ("prime", {"final": f"password:\\n{PADDED}"}, [PADDED]),
    "opencode-final-later-line-base64-padded": ("opencode", {"final": f"password:\\n{PADDED}"}, [PADDED]),
    "prime-final-later-line-fenced": ("prime", {"final": f"password:\\n```text\\n{_PW}\\n```"}, [_PW]),
    "opencode-final-later-line-fenced": ("opencode", {"final": f"password:\\n```text\\n{_PW}\\n```"}, [_PW]),
    # Codex's case against the second fix pass (2026-10-06): a key block beside the value, after or before
    "prime-final-later-line-key-block-after": ("prime", {"final": f"password:\\n{_PW}\\n" + _KEY_BLOCK_IN_JSON},
                                               [_PW, *_KEY_BODY_LINES]),
    "opencode-final-later-line-key-block-after": ("opencode",
                                                  {"final": f"password:\\n{_PW}\\n" + _KEY_BLOCK_IN_JSON},
                                                  [_PW, *_KEY_BODY_LINES]),
    "prime-final-later-line-key-block-before": ("prime", {"final": _KEY_BLOCK_IN_JSON + f"\\npassword:\\n{_PW}"},
                                                [_PW, *_KEY_BODY_LINES]),
    "opencode-final-later-line-key-block-before": ("opencode",
                                                   {"final": _KEY_BLOCK_IN_JSON + f"\\npassword:\\n{_PW}"},
                                                   [_PW, *_KEY_BODY_LINES]),
    # the harness's own error words (Prime's errorMessage; the fake OpenCode's are fixed words)
    "prime-error-key": ("prime", {"fail": "quota-after-work", "refusal": f"429 key {SYNTHETIC_KEY} over limit"},
                        [SYNTHETIC_KEY]),
    "prime-error-later-line-indented": ("prime", {"fail": "quota-after-work",
                                                  "refusal": f"429 token:\\n    {_PW}"}, [_PW]),
    # the last lines of standard error
    "opencode-stderr-key": ("opencode", {"fail": "quota-after-work", "errsays": f"the key {SYNTHETIC_KEY} failed"},
                            [SYNTHETIC_KEY]),
    # a value an adapter cuts to length: Prime's stopReason at 40, OpenCode's refused call at 500
    "prime-stop-reason-key-cut": ("prime", {"stops": "the provider stopped here: " + LONG_KEY}, [LONG_KEY[:13]]),
    "opencode-asked-key-cut": ("opencode", {"refused": "x" * 469 + " " + LONG_KEY}, [LONG_KEY[:17]]),
}


def _everything_said(machine, account, done) -> dict:
    run_id = account["run"]
    said = {"delegate --json": done.stdout + done.stderr, "run.json": _kept(machine, account)}
    for name, finished in (("progress --json", routemark.progress(machine, run_id)[0]),
                           ("progress", routemark.progress_said(machine, run_id)),
                           ("report --json", routemark.report(machine)[0]),
                           ("report", routemark.report_said(machine)),
                           ("judge", routemark.judge_said(machine, run_id))):
        said[name] = finished.stdout + finished.stderr
    return said


@pytest.mark.parametrize("case", sorted(_EVERYWHERE))
def test_no_piece_of_a_credential_the_harness_said_reaches_the_record_or_a_printed_line(machine, project, case):
    harness, settings, secrets = _EVERYWHERE[case]
    if harness == "prime":
        install(machine, **settings)
    else:
        machine.install_fake_harness()
        (machine.bin / "fake.conf").write_text("".join(f"{name}={value}\n" for name, value in settings.items()))
    done, account = routemark.delegate(machine, project, harness=harness, task="Write a greeting.")
    assert account is not None, done.stdout + done.stderr
    where = {name: [secret[:8] + "..." for secret in secrets if secret in text]
             for name, text in _everything_said(machine, account, done).items()}
    where = {name: found for name, found in where.items() if found}
    assert not where, f"{case}: a piece of the value reached {where}"


# --- a key block behind CRLF line endings, in the run's kept LOG --------------------------------
#
# The F2 round's follow-up (the founder's decision 2 of docs/reviews/round-2026-10-06/REPORT.md).
# The log is written line by line as the output arrives (`RedactedAsItArrives`), and a key block
# inside one line of the harness's JSON stream has its line breaks written as escapes: `\\n`, or
# `\\r\\n` behind CRLF endings. The remover's key-block body read the first and stopped at the
# second, so a CRLF block's body lines were kept in `output.log` while the record's words, read
# back as plain text, were clean. Body lines are built here so no literal key sits in the file.

_CRLF_BODY_LINES = [f"FAKECRLFBODYLINE{line:02d}" + "WxYz" * 12 for line in range(6)]
_CRLF_BLOCK = ["-----BEGIN RSA PRIVATE KEY-----", *_CRLF_BODY_LINES, "-----END RSA PRIVATE KEY-----"]
_CRLF_BLOCK_IN_JSON = "\\r\\n".join(_CRLF_BLOCK)  # as a fake writes it inside a JSON string


def _log(machine, account) -> str:
    return (machine.state / "runs" / account["run"] / "output.log").read_text()


def _delegated_to(machine, project, harness, settings):
    if harness == "prime":
        install(machine, **settings)
    else:
        machine.install_fake_harness()
        (machine.bin / "fake.conf").write_text("".join(f"{name}={value}\n" for name, value in settings.items()))
    done, account = routemark.delegate(machine, project, harness=harness, task="Write a greeting.")
    assert account is not None, done.stdout + done.stderr
    return done, account


def _no_body_line_kept(machine, account, done, body) -> None:
    log = _log(machine, account)
    assert not [line for line in body if line in log], \
        "a line of the key's body is in the run's kept log"
    assert not [line for line in body if line in _kept(machine, account)], \
        "a line of the key's body is on the run's record"
    assert not [line for line in body if line in done.stdout + done.stderr], \
        "a line of the key's body is in what delegate --json printed"


@pytest.mark.parametrize("harness", ["prime", "opencode"])
def test_a_key_block_with_crlf_endings_in_the_final_message_leaves_no_body_line_in_the_kept_log(
        machine, project, harness):
    done, account = _delegated_to(machine, project, harness,
                                  {"final": "here it is\\r\\n" + _CRLF_BLOCK_IN_JSON + "\\r\\nend"})
    assert "here it is" in (account.get("message") or ""), \
        f"the final message was not read at all: {account.get('message')!r}"
    assert "here it is" in _log(machine, account), \
        "the final message never reached the kept log: this test no longer tries anything"
    _no_body_line_kept(machine, account, done, _CRLF_BODY_LINES)


def test_a_key_block_with_crlf_endings_on_primes_standard_error_leaves_no_body_line_in_the_kept_log(
        machine, project):
    """Standard error as plain text with real CRLF endings, and a line of JSON on it holding a
    block with its CRLF endings escaped, as a harness logging an error object writes one."""
    plain = [f"FAKECRLFPLAINLINE{line:02d}" + "QrSt" * 12 for line in range(4)]
    said = machine.tmp / "said-on-stderr-crlf.txt"
    said.write_bytes(("the harness could not go on\r\n" + "\r\n".join(
        ["-----BEGIN RSA PRIVATE KEY-----", *plain, "-----END RSA PRIVATE KEY-----"]) + "\r\n"
        + '{"level":"error","message":"' + _CRLF_BLOCK_IN_JSON + '"}\n').encode())
    done, account = _delegated_to(machine, project, "prime", {"fail": "quota-after-work", "errfile": str(said)})
    assert "the harness could not go on" in _log(machine, account), \
        "standard error never reached the kept log: this test no longer tries anything"
    _no_body_line_kept(machine, account, done, plain + _CRLF_BODY_LINES)


def test_a_key_block_with_crlf_endings_on_opencodes_standard_error_leaves_no_body_line_in_the_kept_log(
        machine, project):
    done, account = _delegated_to(machine, project, "opencode", {
        "fail": "quota-after-work", "errsays": '{"level":"error","message":"' + _CRLF_BLOCK_IN_JSON + '"}'})
    assert '"level":"error"' in _log(machine, account), \
        "standard error never reached the kept log: this test no longer tries anything"
    _no_body_line_kept(machine, account, done, _CRLF_BODY_LINES)


_LF_JSON_LINE = json.dumps({"type": "text", "part": {"text": "here: " + "\n".join(_CRLF_BLOCK) + "\ndone"}})
_CRLF_JSON_LINE = json.dumps({"type": "text", "part": {"text": "here: " + "\r\n".join(_CRLF_BLOCK) + "\r\ndone"}})


def test_the_remover_takes_a_key_blocks_body_behind_crlf_endings_in_a_line_of_json_and_in_plain_text():
    assert "\\r\\n" in _CRLF_JSON_LINE, "the line does not carry an escaped CRLF: this test no longer tries anything"
    kept = credentials.redact(_CRLF_JSON_LINE)
    assert not [line for line in _CRLF_BODY_LINES if line in kept], \
        f"the key block's body behind an escaped CRLF is kept in a line of JSON: {kept!r}"
    assert kept.startswith('{"type": "text", "part": {"text": "here: ') and kept.endswith('done"}}'), \
        f"the words around the key block were not kept: {kept!r}"
    plain = credentials.redact("here:\r\n" + "\r\n".join(_CRLF_BLOCK) + "\r\ndone")
    assert not [line for line in _CRLF_BODY_LINES if line in plain], \
        f"the key block's body behind a real CRLF is kept in plain text: {plain!r}"


def test_the_remover_reads_a_key_block_with_lf_endings_as_it_did_before():
    """Byte for byte what `redact` made of these before the follow-up: the widening is to `\\r\\n`
    and touches nothing else."""
    assert credentials.redact(_LF_JSON_LINE) == (
        '{"type": "text", "part": {"text": "here: [removed][removed]\n-----END RSA PRIVATE KEY-----\\ndone"}}')
    assert credentials.redact("here:\n" + "\n".join(_CRLF_BLOCK) + "\ndone") == (
        "here:\n[removed][removed]\n-----END RSA PRIVATE KEY-----\ndone")


def _as_it_arrives(text: str) -> list[str]:
    kept: list[str] = []
    stream = credentials.RedactedAsItArrives(lambda which, raw, cleaned: kept.append(cleaned))
    stream.wrote(text)
    stream.ended()
    return kept


def test_the_log_keeps_no_body_line_of_a_key_block_whose_body_lines_carry_escaped_crlf_endings():
    """The stream's one piece of state: after a header line, a line of nothing but key material is
    the block's body and is not written. Key material includes a line break written as an escape,
    `\\n` and, behind CRLF endings, `\\r\\n`."""
    kept = "".join(_as_it_arrives("-----BEGIN RSA PRIVATE KEY-----\n" + "\\r\\n".join(_CRLF_BODY_LINES[:3])
                                  + "\\r\\n\n" + "\\r\\n".join(_CRLF_BODY_LINES[3:]) + "\n"
                                  + "-----END RSA PRIVATE KEY-----\n"))
    assert not [line for line in _CRLF_BODY_LINES if line in kept], \
        f"a body line with escaped CRLF endings after a key's header is in the kept log: {kept!r}"
    assert kept.endswith("-----END RSA PRIVATE KEY-----\n"), f"the block's footer was not kept: {kept!r}"
    # The same with LF escapes, as before.
    kept = "".join(_as_it_arrives("-----BEGIN RSA PRIVATE KEY-----\n" + "\\n".join(_CRLF_BODY_LINES) + "\n"
                                  + "-----END RSA PRIVATE KEY-----\n"))
    assert kept == "[removed]\n[removed]\n-----END RSA PRIVATE KEY-----\n", kept
