"""SAFE-4: scan results for credentials. The scanner only.

This module decides nothing. It does not block a merge, waive a finding, or
record a status; it reports what it found and what it could not look at. The
three call sites named in SAFE-4 (an attempt stopping, a result being judged,
a clean-up) are wired up by the coordinator, not here.

A hit is `{"path", "line", "kind"}` (or `{"line", "kind"}` from `scan_text`,
which has no path) and never the credential's value, not even part of it:
"kind" is a description such as "bearer token", never the value that matched.
In a file, a rule that reads a credential's NAME also says which rule it is and
the name it matched, through the remover (`_named_by`): the name is not the value.

"A scan that could not finish is not a clean scan" (SAFE-4): anything this
module could not read goes in `unscanned` and makes `complete` False rather
than being silently left out of `hits`.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Callable, NamedTuple

# A file larger than this is not read at all: scanning it partially would be
# worse than saying plainly that it was not scanned.
REMOVED = "[removed]"  # what stands where a credential-shaped value was; merge.py recognises it

MAX_SCAN_BYTES = 5_000_000

# Directories excluded from every scan, by name, wherever they occur.
#
# `.git`: a delegate's private copy carries one. It is excluded by default,
# never marked `unscanned`: SAFE-4 exists to keep a secret out of *results*
# and *merged work*, and `.git` is neither — MERGE-1 merges the tracked tree,
# not the object store beside it. What this leaves unprotected: a delegate
# that commits a secret and then deletes it, or amends it away, leaves that
# value sitting in a loose or packed git object that this scanner never
# reads. A working-tree scan cannot see it. Report this trade-off plainly
# rather than pay to unpack git's own storage format here.
EXCLUDED_DIRECTORY_NAMES = frozenset({".git"})

_ENTROPY_THRESHOLD = 3.0  # bits/char; below this an assignment's value reads as structured, not random
_MIN_SECRET_LENGTH = 12


def _shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum((n / length) * math.log2(n / length) for n in counts.values())


def _looks_like_a_placeholder(value: str) -> bool:
    """A stand-in, not a credential: empty, bracketed, an env-var reference, or a known word for one."""
    value = value.strip().strip("'\"")
    if not value:
        return True
    if re.fullmatch(r"(.)\1*", value):  # "xxxx", "----", "****", one char repeated
        return True
    if re.fullmatch(r"[<{\[].*[>}\]]", value):  # "<token>", "{{api_key}}", and our own "[removed]"
        return True
    if value[0] in "$%":  # "$TOKEN", "${TOKEN}", "%TOKEN%": a reference, not a value
        return True
    if re.search(r"(?i)your[_-]?api[_-]?key|your[_-]?token|change[_-]?me|replace[_-]?me|"
                 r"\bexample\b|placeholder|\btodo\b|\bfixme\b|\bdummy\b", value):
        return True
    return False


def _looks_like_an_env_var_name(value: str) -> bool:
    """`API_KEY = API_KEY`: the right-hand side names a variable, it is not the secret itself."""
    return bool(re.fullmatch(r"[A-Z][A-Z0-9_]*", value)) and len(value) <= 40


def _is_a_real_secret_value(value: str) -> bool:
    """Used only for the generic `password=`/`token=`/`api_key=` style assignment."""
    if _looks_like_a_placeholder(value) or _looks_like_an_env_var_name(value):
        return False
    return len(value) >= _MIN_SECRET_LENGTH and _shannon_entropy(value) >= _ENTROPY_THRESHOLD


class _Rule(NamedTuple):
    kind: str | Callable[[re.Match], str]
    pattern: "re.Pattern[str]"
    value_group: int | None  # which group holds the candidate secret; None means "always a hit"
    accepts: Callable[[str], bool]
    # SAFE-4's "the same text": True when the rule's value can stop short of the
    # secret as written (an assignment's value ends at '#', ';', ',', a quote or
    # a space), so the whole line is what is compared with the start commit.
    compares_the_line: bool = False


def _always(_value: str) -> bool:
    return True


def _not_a_placeholder(value: str) -> bool:
    return not _looks_like_a_placeholder(value)


def _assignment_kind(match: "re.Match") -> str:
    # The whole identifier (e.g. "aws_secret_access_key"), not just whichever
    # keyword the regex happened to match leftmost: "secret" starts earlier in
    # that name than "access_key" does, but the pairing with an access key id
    # is the more useful thing to tell the user, so it is checked first.
    name = match.group("name").lower()
    if "access" in name and "key" in name:
        return "cloud access key secret"
    if name.startswith(("password", "passwd", "pwd")) or "_password" in name or "-password" in name:
        return "password assignment"
    if "token" in name:
        return "token assignment"
    if "api" in name and "key" in name:
        return "API key assignment"
    return "secret assignment"


# A name a credential is given, and the value after its `=` or `:`. Kept apart so that the
# assignment rules below read a name and a value in exactly one way. The name is a named group
# because one rule captures its opening quote first.
_A_CREDENTIAL_NAME = (
    r"(?P<name>[A-Za-z0-9_-]*(?:password|passwd|pwd|token|api[_-]?key|apikey|access[_-]?key(?:[_-]?id)?"
    r"|secret)[A-Za-z0-9_-]*)")
# A backslash is read with the character after it, and one before a quote ends the value: it
# belongs to the quote, `\"`, as a harness writes one inside a JSON string. Any other backslash is
# part of the value, a lone one at its end included: read as the end, it cut `password=<eleven
# characters>\` to eleven, too few for a secret, and kept the value (Codex's C3, 2026-09-24).
# An escaped whitespace character -- `\n`, `\r` or `\t`, two characters in the source, a backslash
# and a letter -- straight after the separator means the assignment is EMPTY: `TOKEN=\nOTHER=` read
# the six characters after the escape as TOKEN's value, and the assignment looked filled where the
# source meant it empty (a P2 found 2026-09-25). So a value cannot START with one. Once a value has
# begun, an escape is part of it, as before: `TOKEN=abcDEF12345\n<tail>` is one filled assignment
# and was a hit on main; reading the escape as the value's end lost it (Codex, 2026-09-25, S1).
# Before a value, `_A_BLANK`.
# One more way a value may begin (Codex's third look, 2026-09-26, S1): with an escaped newline or
# carriage return, when what follows up to the next space or quote is not itself an assignment.
# `TOKEN=\n<secret>` was a hit on main and is again; `TOKEN=\nLEDGER_FILE=\n` is not, because the
# `=` after the escape says the next line is another assignment and this one is empty.
_A_VALUE = (r"((?:\\[nr](?![^\s\"']*[=:])|[^\s\"'#;,\\]|\\(?![nrt])[^\s\"']|\\(?![\"'nrt]))"
            r"(?:[^\s\"'#;,\\]|\\[^\s\"']|\\(?![\"']))*)")
# What may stand between the `=` or `:` and the value, and between an opening quote and the value:
# whitespace within the line, a real one or an escaped tab, is skipped as a real tab always was.
# An escaped newline or carriage return is the line's end, and nothing after it is that
# assignment's value, as nothing on the next line is: skipped, `TOKEN=\nLEDGER_FILE=` read
# `LEDGER_FILE=` as the value, twelve characters above the entropy threshold (the review of
# Track D, 2026-09-25, which found `API_KEY=\t<secret>` lost while neither escape was skipped).
_A_BLANK = r"(?:\s|\\t)*"
_ITS_VALUE = r"\s*[:=]" + _A_BLANK + r"(?:\\?[\"']" + _A_BLANK + r")?" + _A_VALUE + r"(?:\\?[\"'])?"

# Where a key shape may begin: at a word boundary, or straight after an escaped whitespace
# character, the two characters backslash and n, r or t. `\b` falls between `n` and `s` in
# `TOKEN=\nsk-...` no more than between two letters, and the assignment rule stops at the escape,
# so nothing found that key (Codex's re-check, 2026-09-25, S1); main had found it as the value.
_A_KEY_START = r"(?:\b|(?<=\\[nrt]))"
# The rules that know a key by its own shape. They fire in every file and everything said.
_KEY_SHAPES: tuple[_Rule, ...] = (
    _Rule("Routemark member key", re.compile(_A_KEY_START + r"rm_[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])"), 0, _always),
    _Rule("provider API key", re.compile(_A_KEY_START + r"sk-[A-Za-z0-9_-]{20,}\b"), 0, _not_a_placeholder),
    _Rule("GitHub token", re.compile(_A_KEY_START + r"gh[pousr]_[A-Za-z0-9]{20,}\b"), 0, _not_a_placeholder),
    _Rule("Slack token", re.compile(_A_KEY_START + r"xox[baprs]-[A-Za-z0-9-]{10,}\b"), 0, _not_a_placeholder),
    _Rule("AWS access key id", re.compile(_A_KEY_START + r"(?:AKIA|ASIA)[0-9A-Z]{16}\b"), 0, _not_a_placeholder),
    _Rule("Google API key", re.compile(_A_KEY_START + r"AIza[0-9A-Za-z_-]{35}\b"), 0, _not_a_placeholder),
    _Rule("private key block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"), None, _always),
    _Rule("bearer token", re.compile(_A_KEY_START + r"Bearer\s+([A-Za-z0-9._~+/=-]{20,})"), 1, _not_a_placeholder),
    _Rule("JWT", re.compile(_A_KEY_START + r"eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\b"), 0, _not_a_placeholder),
)
# The name rule: a value given to a credential's name. A quote may be written `\"`, as a harness
# writes one inside a JSON string: the backslash belongs to the quote, never to the value. So a
# backslash is read with the character after it, and one before a quote ends the value. Read as
# part of the value, it found a lone backslash in `password=\"<key>\"` and kept the key, and in
# `get(\"token\")` it removed the backslash and left a line that was no longer JSON (the rounds 2
# and 3 dogfood, 2026-09-24).
_A_NAME_GIVEN_A_VALUE = re.compile(r"(?i)(?:^|[^A-Za-z0-9])" + _A_CREDENTIAL_NAME + _ITS_VALUE)
_A_CREDENTIAL_IN_A_URL = _Rule(
    "credential in URL",
    re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s/:@]{1,64}:([^\s/@]{1,256})@"),
    1,
    _not_a_placeholder,
)
_RULES: tuple[_Rule, ...] = _KEY_SHAPES + (
    _Rule(_assignment_kind, _A_NAME_GIVEN_A_VALUE, 2, _is_a_real_secret_value, True),
    _A_CREDENTIAL_IN_A_URL,
)


# A NAME written in quotes, as JSON and a Python dict write one: `"password": "<key>"`, and in a
# harness's line `\"password\": \"<key>\"`. The quote that closes the name stood between it and
# its `:`, so the rule above never saw the value (the Track M review, 2026-09-24). Two rules read
# one, a wide one for what a harness said and a narrow one for the files of a result.
#
# What a harness SAID, and what Routemark keeps or shows of it (`scan_text`, `redact`): a quoted
# name with any value after it, quoted or not, as a model writes one in prose. A false hit here
# costs a word in a log and a line said, and never blocks a merge on its own; a missed one leaves
# the value kept under the state home.
_A_QUOTED_NAME = _Rule(
    _assignment_kind,
    re.compile(r"(?i)(?:^|[^A-Za-z0-9])" + _A_CREDENTIAL_NAME + r"\\?[\"']" + _ITS_VALUE),
    2,
    _is_a_real_secret_value,
    True,
)
_IN_WHAT_IS_SAID = _RULES + (_A_QUOTED_NAME,)


def _named_by(rule: str) -> Callable[[re.Match], str]:
    """A file finding's kind for a rule that reads a name: what it is, the rule, and the name it matched.

    The founder's answer of 2026-09-29: every finding names the rule and the
    name it matched, never the value. On the trial the finding said only
    "password assignment", and the Controller renamed `password` to `pwd`,
    which the same rule matched. The name is the one on the line, so the same
    line is the same finding, and SAFE-4's start-commit comparison, which reads
    the kind, sorts it as it did. A name can itself hold a key's shape: it goes
    through the remover. Nothing in these words is read by a rule as a name
    given a value, so the remover leaves them as they are where they are printed.
    """
    def kind(match: "re.Match") -> str:
        return f"{_assignment_kind(match)} ({rule}, on the name {redact(match.group('name'))})"
    return kind


# The files of a result (`scan`), where a hit blocks a merge: a quoted name AND a quoted value,
# `"password": "<key>"`, `'api_key': '<key>'` or, as Python allows, `"password": '<key>'` (the
# founder's answer C, 2026-09-24: any quotes; the rule first built wanted the name's own quote
# on the value too, and missed the last, Codex's C2). Measured before he chose, the rule above found ten lines of code such as
# `"input_tokens": input_tokens` in this repository and the scratch projects, none of them a
# credential; this one found none. A look-alike, a tokenizer's class name under the quoted key
# `"tokenizer_class"`, is still found and is cleared in person (not spelled out here, where it
# would be one); by the start-commit rule only a line the attempt adds can block. The value is
# read as the assignment rule reads one, up to its first stop character, so the whole line is
# what is compared with the start.
_A_QUOTED_NAME_AND_VALUE = _Rule(
    _named_by("the quoted-name rule"),
    re.compile(r"(?i)([\"'])" + _A_CREDENTIAL_NAME + r"\\?\1\s*[:=]" + _A_BLANK + r"\\?[\"']" + _A_BLANK
               + _A_VALUE),
    3,
    _is_a_real_secret_value,
    True,
)

# The name rule in a file, by the type of the file (the founder's answer of 2026-09-29): "in a code
# file, only a quoted value counts; unquoted values still count in .env, shell, YAML, INI,
# Dockerfiles, Makefiles, Markdown and any file of a type Routemark does not know; the rules that
# know a key by its own shape are unchanged and fire everywhere". In a code file an unquoted word
# after `=` or `:` is code, not a string: measured over about 205,000 lines of real code, the rule
# read that way found 145 values in code files, every one a call, an attribute path or an identifier
# (`other_token = _make_other_account(...)`, `passwordRef = useRef<HTMLInputElement>(null)`,
# `password: values.password`), and blocked two of the MacBook trial's four merges. A backquote is a
# quote there too: JavaScript's template literal and Go's raw string are literals, and a value
# opened by one was found before. Given up, by his choice: a secret written unquoted in a code file,
# which includes `KEY=<secret>` written inside a longer string literal.
_A_NAME_GIVEN_A_QUOTED_VALUE = re.compile(
    r"(?i)(?:^|[^A-Za-z0-9])" + _A_CREDENTIAL_NAME + r"\s*[:=]" + _A_BLANK + r"\\?[\"'`]" + _A_BLANK + _A_VALUE)
_THE_NAME_RULE = _Rule(_named_by("the name rule"), _A_NAME_GIVEN_A_VALUE, 2, _is_a_real_secret_value, True)
_THE_NAME_RULE_IN_CODE = _Rule(
    _named_by("the name rule"), _A_NAME_GIVEN_A_QUOTED_VALUE, 2, _is_a_real_secret_value, True)
# Every rule of a file but the name rule, in both tuples at once.
_AFTER_THE_NAME_RULE = (_A_CREDENTIAL_IN_A_URL, _A_QUOTED_NAME_AND_VALUE)
_IN_FILES = _KEY_SHAPES + (_THE_NAME_RULE,) + _AFTER_THE_NAME_RULE
_IN_CODE = _KEY_SHAPES + (_THE_NAME_RULE_IN_CODE,) + _AFTER_THE_NAME_RULE

# A code file, by its name's extension: a language where an unquoted literal after `=` or `:` is
# not a string. Anything else -- no extension, a dotfile such as `.env`, `settings.py.example`, a
# template language (`.html`), a type not listed -- is read strictly. A single-file component
# (`.vue`, `.svelte`, `.astro`) is listed: its script block is JavaScript or TypeScript, and what is
# given up is only an unquoted template attribute value holding a secret.
_CODE_SUFFIXES = frozenset({
    ".py", ".pyi", ".pyw",                                          # Python
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts",   # JavaScript and TypeScript
    ".go", ".java", ".kt", ".kts", ".scala", ".groovy",             # Go, the JVM's
    ".rb", ".rs", ".swift", ".dart", ".php", ".cs", ".fs", ".fsx",  # Ruby, Rust, Swift, Dart, PHP, .NET
    ".c", ".h", ".cc", ".cpp", ".cxx", ".c++", ".hh", ".hpp", ".hxx", ".h++", ".m", ".mm",  # C family
    ".vue", ".svelte", ".astro",                                    # single-file components
    ".lua", ".ex", ".exs", ".erl", ".hs", ".clj", ".cljs", ".jl", ".zig",
})


def _rules_for(name: str) -> tuple[_Rule, ...]:
    """The rules a file is read with, by its name: a code file's name rule wants a quoted value."""
    return _IN_CODE if Path(name).suffix.lower() in _CODE_SUFFIXES else _IN_FILES


# A terminal's control code (a colour, say: ESC[31m), raw or as a harness writes it inside a JSON
# string. Glued to a value it hides it: a rule finds a key where its word starts, and the letter
# that ends the code (the `m`) makes the key part of a longer word (the Track R3 review, 2026-09-24).
_A_TERMINAL_CODE = re.compile(r"(?:(?:\x1b|\\u001[bB]|\\x1[bB]|\\033)\[|\x9b)[0-?]*[ -/]*[@-~]")


def _blanked(line: str) -> str:
    """The line with each terminal code read as blanks of its own length, so every place is unchanged."""
    return _A_TERMINAL_CODE.sub(lambda code: " " * len(code.group()), line)


def _matched(line: str, rules: tuple[_Rule, ...] = _RULES):
    """Every credential-shaped value in a line, as (its rule, kind, where its value starts, where it ends)."""
    seen = _blanked(line)
    for rule in rules:
        for match in rule.pattern.finditer(seen):
            group = 0 if rule.value_group is None else rule.value_group
            if rule.accepts(match.group(group)):
                yield rule, (rule.kind(match) if callable(rule.kind) else rule.kind), \
                    match.start(group), match.end(group)


def _found(line: str, rules: tuple[_Rule, ...] = _RULES):
    """Every credential-shaped value in a line, as (kind, where its value starts, where it ends)."""
    for _, kind, begins, ends in _matched(line, rules):
        yield kind, begins, ends


def scan_text(text: str) -> list[dict]:
    """Scan a string (a harness's captured output) for credential-shaped content.

    Returns hits in the shape `{"line": int, "kind": str}`, in line order. A
    hit never carries the matched text: only that something of that kind was
    found, and where.
    """
    hits: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for kind in dict.fromkeys(kind for kind, _, _ in _found(line, _IN_WHAT_IS_SAID)):  # once per line
            hits.append({"line": lineno, "kind": kind})
    return hits


# A key's body is base64 lines after its header. Only that run is removed, so a header with no
# end (or one quoted inside a JSON string, with its newlines written as \\n) cannot swallow the rest.
# A line break is either spelling: a real one (`\s` holds `\r` and `\n`) or the escape a JSON
# string writes, `\\n`, and `\\r\\n` behind CRLF endings, where the body was kept in the run's log
# (the F2 round's follow-up, 2026-10-06).
# The escape is read however many times it is escaped (the founder's decision 14 of the stream 3
# build, 2026-10-09: "The remover reads a key block's line breaks however many times they are
# escaped"). A block in a JSON string that is itself inside a string, as a harness's stream line
# carries a JSON file a delegate wrote, has TWO backslashes before each `n`, and four one string
# further down. Read as one backslash only, the body was not known where the text stood, the
# first line was then taken out as a value of its own, and the string, read as what it says, held
# a body nothing knew: the first line went and the body stayed, in a log, a record and the printed
# patch alike (already so in 0.1.0b25). Any run of backslashes is read, so three, which no
# escaping of a line break writes, are read too: more of a body goes, never less. A text that
# holds no first line is read as it was, since a body is only ever looked for after one.
# Not read, and said to him as left: any other character of a body that a string writes with an
# escape. `\\t` for a tab, `\\/` for a slash and `\\u000a` for a line break each end the body there.
_KEY_BODY = re.compile(r"(-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----)(?:[A-Za-z0-9+/=\s]|(?:\\+r)?\\+n)+")


def redact(text: str) -> str:
    """The same text with every credential-shaped value replaced by [removed].

    For what Routemark keeps or shows of a harness's output. It removes what
    `scan_text` can find and nothing else: a short, ordinary-looking password
    is beyond any scanner, which is why the user gives a credential to the
    harness's own login and never to the task. A plain text is read one line at
    a time; the harness's words a record keeps go through `redact_said`.
    """
    return _redacted(text, 0)


# The one name the harness's words are written beside in `redact_said`'s line of JSON. The rules
# read a JSON string beside its name (`_beside_its_name`), and a name matters to them only when it
# is itself a credential's name: none of the fields a harness writes its words under is one
# (`text`, `message`, `errorMessage`, `reason`, `stopReason`, OBS-4's `question`), and `text` is the
# field that carries the delegate's final message in both harnesses' streams.
_SAID_UNDER = "text"


def redact_said(text: str) -> str:
    """The harness's words as a run's record keeps them: redacted in the form its stream carried them.

    Until the F2 round (ROU-95) the record's words were read out of the
    harness's JSON stream after the whole output had been through `redact`,
    so each was redacted as a JSON string in a line, beside its name: the rules
    read the decoded string there as one text, line breaks and all
    (`_within_json`, `_beside_its_name`), and `token:` with its value indented
    on the next line went. The adapter now reads the raw output, and what it
    hands back is redacted here in that same form, so the record keeps what it
    kept before, by construction and with no rule of its own: the words are
    written as a one-line JSON object, `{"text":"..."}`, as the harnesses
    write theirs (JavaScript's `JSON.stringify`: no spaces, anything beyond
    ASCII written as itself), that line goes through `redact`, and the words
    are read back out of it. Redacted as plain text instead, one line at a
    time, they kept a value on a later line than its name; a rule that read
    plain text across its line breaks then caught more than the stream had,
    in every text the remover is given (the round's second fix pass).

    A key block's body is removed from the words FIRST, as `redact` removes
    one (`_KEY_BODY`, with a line break after `[removed]`), while they are
    still plain text: the line break is then a character of the words, written
    `\\n` in the line of JSON, which still decodes. Removed inside the line, as
    `redact` does it, it is a REAL line break in the middle of a JSON string,
    and the line no longer decodes (Codex, the round's third fix pass: the
    plain text was then redacted one line at a time, and a value on a later
    line than its name beside a key block was kept). Here alone the record
    differs from the stream form: around a key block it keeps the words, where
    the stream form broke the line and the adapter read nothing of them.

    When the redacted line still does not read back as JSON, nothing of the
    words is kept: `[removed]` stands for all of them. That is what the stream
    form kept of a line it broke (the adapter read nothing of it), and a
    fallback to the plain text, redacted one line at a time, can keep more
    than the stream form did, which is the leak this form is here to close.
    """
    text = _KEY_BODY.sub(lambda m: m.group(1) + REMOVED + "\n", text)
    line = json.dumps({_SAID_UNDER: text}, ensure_ascii=False, separators=(",", ":"))
    try:
        said = json.loads(redact(line))
    except ValueError:
        said = None
    if isinstance(said, dict) and isinstance(said.get(_SAID_UNDER), str):
        return said[_SAID_UNDER]
    return REMOVED  # words the stream form cannot read back: nothing of them is kept


def _redacted(text: str, depth: int) -> str:
    """`redact`, for a text that is `depth` JSON strings down from what the harness wrote."""
    text = _KEY_BODY.sub(lambda m: m.group(1) + REMOVED + "\n", text)
    cleaned = []
    for line in text.split("\n"):
        line = _without(line, (found[1:] for found in _found(line, _IN_WHAT_IS_SAID)))
        cleaned.append(_within_json(line, depth))
    return "\n".join(cleaned)


def _without(text: str, found) -> str:
    """The text with each (begins, ends) found in it replaced by [removed], overlapping ones as one."""
    spans: list[list[int]] = []
    for begins, ends in sorted(found):
        if spans and begins <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], ends)  # two rules found overlapping values: one removal
        else:
            spans.append([begins, ends])
    for begins, ends in reversed(spans):
        text = text[:begins] + REMOVED + text[ends:]
    return text


def redact_a_line_of(names, line: str) -> str:
    """One line of a change to a file, with every credential-shaped value in it replaced by [removed].

    For the patch `judge` prints, and nothing else. The founder's answer of
    2026-10-09 (SAFE-4): "A line of the patch that belongs to a code file is
    cleaned with the rules the scan already reads that file with; every other
    line is cleaned as today; the rules that know a key by its own shape, a
    URL's login among them, are unchanged and fire everywhere. The remover
    itself is not touched: logs, records and a harness's words are cleaned as
    before." Until then every line of the patch went through `redact`, the
    rules for what a harness SAID, where a name given any value counts, and
    `password_field = forms.CharField(widget=forms.PasswordInput)` was printed
    as `password_field = [removed]`, on a line the scan calls clean.

    `names` are the names of the files the line is a line of: one, two for a
    line that stands in a file both under the name it had and under the name
    it has now, or none when that could not be told. Which rules a name is
    read with is `_rules_for`'s to say, as it is for the scan, so the patch and
    the scan cannot come to read one file two ways. Only a line whose every
    name is a code file's is read here; any other line, and a line of no file
    that could be told, is `redact`'s, exactly as it was.

    A code file's line is read as the scan reads one, each rule's value taken
    out (`_found`, `_without`), and a key block written on one line loses its
    body as `redact` takes one out (`_KEY_BODY`): the scan reports the block
    on that line, by its first line alone.

    And each string in the line is read as what it says, as `redact` reads
    one, but by the rules that know a value by its own shape and no other
    (`_strings_by_their_own_shape`). His decision 5 of the stream 3 build
    (2026-10-09), on a value that only reading a string a second time finds,
    such as a URL's login with its slashes written the JSON way: "the rules
    that know a key by its own shape, a URL's login among them, are unchanged
    and fire everywhere", so "on a code file's line each string is still read
    as what it says, by the rules that know a value by its own shape only."
    A NAME given a value inside such a string stays as the scan reads it: the
    name rule is not one of those, and the scan reads no file's strings twice.

    The line is cleaned and then its strings are read, with one value that
    waits for the strings: a key block's first line, by which a body is
    known (his decision 14 of that build; `_cleaned_and_read`).

    Given up, by his answer: a line written the `.env` way inside a
    multi-line string in a code file is printed as written, unless its value
    has a key's own shape.
    """
    if not names or any(_rules_for(name) is not _IN_CODE for name in names):
        return redact(line)
    return _cleaned_and_read(line, _IN_CODE, 0)


# How many JSON strings deep `_within_json` reads. A string inside a string at least doubles the
# backslashes before each quote in it, so the eighth holds 255 of them before one quote: nothing a
# harness or a model writes. Past it the rules still read the text as it stands.
_DEEPEST = 8

# A JSON string, and, when a `:` follows it, the string after that: a name, and its value.
_A_JSON_STRING = r'"(?:[^"\\]|\\.)*"'
_A_STRING_OR_A_NAME_AND_ITS_VALUE = re.compile(
    "(" + _A_JSON_STRING + r")(?:(\s*:\s*)(" + _A_JSON_STRING + "))?", re.DOTALL)


def _within_json(line: str, depth: int) -> str:
    """A line with every JSON string in it read as it says, and redacted as that, as deep as they go.

    A harness writes a model's words inside a JSON string, one level of
    escaping down. The rules read one level (`\\"`), but a model that wrote an
    escaped quote itself -- a shell line, a string literal -- arrives two levels
    down (`\\\\\\"`), and the value inside was kept whole in the run's log and,
    from there, in its record (the Track M review, 2026-09-24). And a model's
    words can themselves be a JSON string holding one of those, three levels
    down (Codex's C1, 2026-09-24). So each string in the line, whether the line
    is JSON or prose quoting some, is decoded and redacted like any other text,
    which reads the strings inside it the same way, to `_DEEPEST`.

    A string followed by `:` is a NAME, and it is read beside its value, as the
    rules read `"password": "<key>"`: decoded apart, `{"pass\\u0077ord": "<key>"}`
    was a harmless name and a harmless value (Codex's C1).

    Only a string that lost something is written again, as ASCII JSON (a
    string can hold a lone surrogate, `\\ud800` decodes to one, which no UTF-8
    log could hold written out as itself): a line with nothing removed is left
    byte for byte, and a line of JSON stays JSON, every string still a string.
    """
    if depth >= _DEEPEST or '"' not in line:
        return line
    return _A_STRING_OR_A_NAME_AND_ITS_VALUE.sub(lambda found: _read_and_redacted(found, depth + 1), line)


def _read_and_redacted(found: "re.Match", depth: int) -> str:
    """One string, or a name and its value, as `_within_json` found them: written again only if redacted."""
    name, value = _read(found.group(1)), _read(found.group(3))
    if name is None:
        return found.group(0)  # not a JSON string after all: the rules read it as it stands
    cleaned_name = _redacted(name, depth)
    if value is None:
        if cleaned_name == name:
            return found.group(0)
        return json.dumps(cleaned_name) + found.group(0)[len(found.group(1)):]
    cleaned_value = _redacted(_beside_its_name(name, value), depth)
    if cleaned_name == name and cleaned_value == value:
        return found.group(0)
    return json.dumps(cleaned_name) + found.group(2) + json.dumps(cleaned_value)


def _read(written: str | None) -> str | None:
    """What a JSON string says, or None when it is not one."""
    if written is None:
        return None
    try:
        said = json.loads(written, strict=False)
    except ValueError:
        return None
    return said if isinstance(said, str) else None


def _beside_its_name(name: str, value: str) -> str:
    """The value with whatever the rules find in it when it is written beside its name, removed."""
    said = f'"{name}": "{value}"'
    at = len(said) - len(value) - 1  # where the value starts in it
    return _without(value, ((max(begins, at) - at, min(ends, at + len(value)) - at)
                            for _, begins, ends in _found(said, _IN_WHAT_IS_SAID)
                            if ends > at and begins < at + len(value)))


# A string on a code file's line, for `redact_a_line_of` and nothing else: read as what it says, as
# `_within_json` reads one for `redact`, by the rules that know a value by its own shape. Written
# beside the remover's own reading, which is not changed by it: `redact` answers every text as it
# did. No rule here reads a name, so a name and its value are each a string on its own.
_BY_ITS_OWN_SHAPE = _KEY_SHAPES + (_A_CREDENTIAL_IN_A_URL,)
_A_STRING = re.compile(_A_JSON_STRING, re.DOTALL)


def _strings_by_their_own_shape(line: str, depth: int) -> str:
    """A line with every JSON string in it read as it says, as deep as they go, by a value's own shape.

    Only a string that lost something is written again, as `_within_json`
    writes one; a line with nothing removed is left byte for byte.
    """
    if depth >= _DEEPEST or '"' not in line:
        return line

    def read_and_cleaned(found: "re.Match") -> str:
        said = _read(found.group(0))
        if said is None:
            return found.group(0)  # not a JSON string after all: the rules have read it as it stands
        cleaned = _by_its_own_shape(said, depth + 1)
        return found.group(0) if cleaned == said else json.dumps(cleaned)

    return _A_STRING.sub(read_and_cleaned, line)


def _by_its_own_shape(text: str, depth: int) -> str:
    """What a string says, `depth` strings down, with each value known by its own shape replaced by [removed]."""
    return _cleaned_and_read(text, _BY_ITS_OWN_SHAPE, depth)


def _cleaned_and_read(text: str, rules: tuple[_Rule, ...], depth: int) -> str:
    """A code file's line, or what a string on one says: cleaned by `rules`, each string in it read as what it says.

    For `redact_a_line_of` and nothing else. Three things are done to the
    text, in this order: a key block's body is taken out where it stands
    (`_KEY_BODY`); each value `rules` find on a line as it is written is
    taken out; and each string on the line is read as what it says.

    One value waits for the strings: a key block's first line (the founder's
    decision 14 of the stream 3 build, 2026-10-09: "the code-file path reads
    its strings before it cleans the line"). The body rule knows a body by
    the first line before it. Taken out with the rest, the first line was
    gone before a string that held it was read, and the string, read as what
    it says, held a body nothing knew. So a first line stays where it is
    while the strings are read: one that stands in a string is taken out
    there, after the body that follows it in what the string says, however
    the string wrote its line breaks; and whichever is still on the line
    afterwards, in no string that reads as JSON, is taken out last.

    Everything else is as it was. Every other value is still taken out of
    the line as it is WRITTEN, which is how the scan reads it, before any
    string is read and written again; and a line with no first line on it
    is cleaned and then read exactly as before, and printed byte for byte.
    """
    text = _KEY_BODY.sub(lambda block: block.group(1) + REMOVED + "\n", text)
    cleaned = []
    for line in text.split("\n"):
        found = [tuple(where) for _, *where in _found(line, rules)]
        first_lines = [where for where in found if _KEY_HEADER.fullmatch(line, *where)]
        line = _without(line, (where for where in found if where not in first_lines))
        line = _strings_by_their_own_shape(line, depth)
        if first_lines:  # whichever of them no string held is still on the line
            line = _without(line, (first.span() for first in _KEY_HEADER.finditer(line)))
        cleaned.append(line)
    return "\n".join(cleaned)


_KEY_HEADER = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
_ONLY_KEY_MATERIAL = re.compile(r"(?:[A-Za-z0-9+/=\s]|(?:\\+r)?\\+n)*")  # line breaks as `_KEY_BODY` reads them


class KeyBlockAcrossLines:
    """Whether a private key block is open, carried from one line of a file to the next.

    For the patch `judge` prints, which is cleaned a line at a time
    (`redact_a_line_of`). A block added as separate lines of a file had its
    first line removed and every line of its body printed: a line of a body is
    letters on their own, and no rule knows it. The founder's answer of
    2026-10-09: "the patch printer carries 'a key block is open' from one line
    of a file to the next, as the log's remover does". So this is the stream's
    one piece of state and its rule (`RedactedAsItArrives._cleaned`), for a
    reader that cleans each line by another route: a line that holds a block's
    first line opens it, a line that is only key material is a line of its
    body while it is open, and any other line closes it.
    """

    def __init__(self) -> None:
        self._open = False

    def holds(self, line: str) -> bool:
        """Whether this line is a line of the open block's body, of which nothing is to be shown."""
        return self._open and _ONLY_KEY_MATERIAL.fullmatch(line) is not None

    def after(self, *as_read: str, closes: bool = True) -> None:
        """A line that is no line of a body has gone by; `as_read` is each way it was read.

        It closes a block, and opens one when any reading of it holds a
        block's first line. `closes` is False for a line that is not the next
        line of the file: it stands somewhere above the next, perhaps above
        the open block's own first line, so it can open a block and cannot
        close one.
        """
        if closes:
            self._open = False
        if any(_KEY_HEADER.search(reading) for reading in as_read):
            self._open = True


class RedactedAsItArrives:
    """`redact`, applied to ONE of a harness's streams as it arrives, so the raw words never land.

    SAFE-4: what the delegate said is appended to the run's log while the run
    is going, and the words Routemark keeps are the redacted ones from the
    first moment. Nothing raw touches the disk, not for an instant and not in a
    file beside it.

    A line is the unit. A harness reporting itself in a machine-readable stream
    writes one object per line, so a line is the harness's own unit, and a
    value split across two of its `write()` calls is still within one line. A
    line is HELD until it ends, because half a credential written out now
    cannot be taken back when the rest of it arrives. A harness that never ends
    a line therefore has nothing written down, and shows nothing in `progress`,
    until it stops.

    **Whole lines only, always.** Everything handed on ends in a newline,
    including the last thing a stream says before it stops. A harness has two
    streams and they are kept in one place; two unfinished lines written one
    after the other would otherwise stand side by side as a single line, and
    two halves that are each harmless would become one value -- one Routemark
    built itself, which no scan of either stream alone would ever find.

    A key block's body spans lines, so the one piece of state here is whether a
    block is open: `redact` reads the whole text at once and can see the block;
    a stream sees a line.

    `wrote` is called back as `wrote(which stream, the raw line, the redacted
    line)`. The raw line goes to what is kept IN MEMORY for the credential scan
    when the attempt stops; only the redacted one is ever written down.

    `kept` is the harness's own say in what of a line is kept at all (its
    adapter's `kept_of_a_stream()`, for a harness whose stream repeats itself;
    None keeps every line whole). It is asked BEFORE the remover: what it
    hands back is the raw line from there on, to the remover, the log, the
    memory and the scan alike. It hands back the line's own characters with a
    part cut out, never the line written again, so the remover still reads
    the form the stream carried. Whether a key block is open is read off the
    line as the harness wrote it, whole, as it always was.

    A harness whose adapter cuts a line sends a reply a PIECE at a time, and a
    piece of a key block's body is a line of JSON holding letters on their
    own: no rule knows it, and it is never only key material. The founder's
    answer of 2026-10-09: "Once a key block's first line has appeared in a
    reply, nothing more of that reply's pieces is kept; the whole reply is
    still kept, cleaned, at its end, as today. It keeps less, never more." So
    a line the adapter cut is not written down when the line as the harness
    wrote it holds a key block's first line (`_not_written`): `[removed]`
    stands for it, on a line of its own, as it stands for a line of a body.
    The adapter keeps the piece and cuts the reply so far, so the line as it
    was written is where the first line shows, on the update that completes
    it and on every update of that reply after it. The reply's end is a line
    the adapter keeps whole, and goes through the remover as it did. A line
    the adapter kept back for the stream's end is the last piece of a reply
    that never ended, beside the reply so far, and is not written down either
    when it holds a first line. Nor is a last line the stream stopped in the
    middle of: the adapter cuts a whole line and cannot cut half a one, so a
    piece of the reply is still in it. What is kept in memory for the scan
    is, in every case, what it was. A harness whose adapter has no say in
    what is kept of a line has none of this: every line of it goes through
    the remover, as it did.
    """

    def __init__(self, wrote, which: str = "", kept=None):
        self._wrote, self._which, self._kept = wrote, which, kept
        self._waiting = ""
        self._in_a_key_block = False

    def wrote(self, text: str) -> None:
        """The harness wrote this much. Whatever is now a whole line is redacted and handed on."""
        self._waiting += text
        while True:
            line, newline, rest = self._waiting.partition("\n")
            if not newline:
                break
            self._waiting = rest
            self._line(line)

    def ended(self) -> None:
        """This stream has stopped. Whatever is left is a last line the harness never ended."""
        if self._waiting:
            waiting, self._waiting = self._waiting, ""
            if self._kept is not None and _KEY_HEADER.search(waiting):
                # The adapter cuts a whole line and cannot cut half a one: a piece of the reply is still in it.
                self._not_written(self._kept.line(waiting))
            else:
                self._line(waiting)
        last = self._kept.ended() if self._kept is not None else None
        if last is None:
            return
        # What the harness's adapter kept back for the stream's end, whole: a reply that never ended.
        if _KEY_HEADER.search(last):
            self._not_written(last)  # its own piece is beside the reply so far, and is a piece like any other
        else:
            self._out(last)

    def _line(self, raw: str) -> None:
        """One whole line, in: what is kept of it goes out."""
        kept = raw if self._kept is None else self._kept.line(raw)
        if kept is not raw and _KEY_HEADER.search(raw):
            self._not_written(kept)  # a piece of a reply in which a key block's first line has appeared
        else:
            self._out(kept)

    def _out(self, raw: str) -> None:
        """One whole line, out. The newline is added here and is never optional."""
        self._wrote(self._which, raw + "\n", self._cleaned(raw) + "\n")

    def _not_written(self, raw: str) -> None:
        """One whole line that is kept in memory for the scan and not written down: `[removed]` stands for it.

        One line in, one line out: this adds no line to the log and takes
        none from it. (The log's lines are still not the scan's by number
        wherever the remover took a block's body out of ONE line, the reply's
        end among them: `redact` writes a line break after `[removed]` there,
        as it always did, so that line of the scan's is two of the log's.) A
        key block is open after it, as it was after a first line in the part
        of a line that was not kept: plain lines of a body that follow go as
        they went.
        """
        self._wrote(self._which, raw + "\n", REMOVED + "\n")
        self._in_a_key_block = True

    def _cleaned(self, text: str) -> str:
        if self._in_a_key_block:
            if _ONLY_KEY_MATERIAL.fullmatch(text):
                return REMOVED  # the body of a key block: nothing of it is written
            self._in_a_key_block = False
        cleaned = redact(text)
        if _KEY_HEADER.search(text):
            self._in_a_key_block = True
        return cleaned


def redact_all(value):
    """The same structure with `redact` applied to every string in it.

    A record is a nest of dicts and lists, and a credential can be anywhere in
    it: a file name in what changed, a line a reviewer pasted, a finding's
    text. Redacting the one field somebody remembered leaves the rest, so the
    whole thing goes through this on its way to being written or returned.

    Keys are strings too and are redacted with the values; nothing here is ever
    keyed on anything a delegate or a reviewer supplies, so two keys cannot
    collapse into one. Numbers, booleans and None come back as they are, and so
    does a 40-character object id: no rule matches one on its own, which is
    what the merge relies on.
    """
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {redact_all(key): redact_all(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_all(inner) for inner in value]
    return value


def redact_all_said(value):
    """`redact_all`'s walk with `redact_said` on every string: the harness's words, as a record keeps them.

    For what an adapter read of a harness's output (its final message, its own
    error words, how its last call ended, what the delegate asked) and nothing
    else: every string in it was the harness's, inside its stream. A record as
    a whole goes through `redact_all`.
    """
    if isinstance(value, str):
        return redact_said(value)
    if isinstance(value, dict):
        return {redact_all_said(key): redact_all_said(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_all_said(inner) for inner in value]
    return value


def _read_as_text(data: bytes) -> str:
    """Binary content is scanned too: undecodable bytes are replaced, ASCII patterns survive intact."""
    return data.decode("utf-8", errors="replace")


# --- SAFE-4: brought in by the attempt, or already there at the start commit --
#
# "A hit that was already in the project when the attempt started (the same
# text, in the same file, and no more often) was not brought in by the attempt:
# it is said, with where it is, and it does not block." (SAFE-4, reworded by the
# founder on 2026-09-23.) Everything else is brought in, and brought in is the
# default: new text, text moved to another file, changed text, one more copy of
# it, and anything the start commit could not be asked about.
#
# The start commit is not read here. `scan` is handed `before`, which answers
# what stood at one path of the start commit: None for nothing, ("directory",
# None), ("file", its bytes), ("link", the text it points at), or anything else
# for something that cannot be compared; and it raises when it could not read
# that path. The one that reads the real repository is `copy.AtTheStart`, so
# this module stays free of git. Whatever it is handed is compared in memory
# and never kept: an entry records kind, path and line, as a hit does.


_KEY_FOOTER = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY-----")


def _each_value(text: str, rules: tuple[_Rule, ...] = _IN_FILES):
    """Every credential-shaped value in a text, as (line number, kind, the text compared).

    `rules` are the file's, by its name (`_rules_for`): the result and the
    start commit at one path are read with the same ones.

    Lines are numbered as `scan_text` numbers them. What is compared is the
    value the rule matched and accepted, exactly, with two exceptions where
    that value is narrower than the secret:

    - a private key, whose rule matches its header alone. A header is the same
      for every key, so everything from the header to the first END line after
      it, verbatim, is compared (to the end of the text when there is none).
      Whatever sits between -- quotes of a string fixture, an encrypted key's
      `Proc-Type:` lines -- is part of it, so a new key under an old header is
      a changed key, and changed text is brought in;
    - an assignment, whose value stops at the first '#', ';', ',', quote or
      space: the whole line is compared.

    Text that could not be decoded (U+FFFD stands for it) cannot be compared:
    two different bytes read as the same character. Such a value is compared
    as something the start can never have held, so it is brought in.
    """
    at = 0
    for lineno, (line, whole) in enumerate(zip(text.splitlines(), text.splitlines(keepends=True)), start=1):
        for rule, kind, begins, ends in _matched(line, rules):
            compared = line[begins:ends]
            if _KEY_HEADER.fullmatch(compared):
                footer = _KEY_FOOTER.search(text, at + ends)
                compared = text[at + begins:footer.end() if footer else len(text)]
            elif rule.compares_the_line:
                compared = line
            if "\ufffd" in compared:
                compared = object()  # equal to nothing, at the start or anywhere else
            yield lineno, kind, compared
        at += len(whole)


def _counted(text: str, rules: tuple[_Rule, ...]) -> Counter:
    """How often each (kind, value) occurs in a text: the unit "no more often" is read in."""
    return Counter((kind, compared) for _, kind, compared in _each_value(text, rules))


def _it_was_there(now: Counter, then: Counter | None, found) -> bool:
    """SAFE-4's one rule for where a hit came from. True only when it was already there.

    `now` counts what is in the result at one path, `then` what the start
    commit held at the same path (None when there was nothing there to
    compare, or it could not be read), and `found` is what this one hit is. A
    hit was already there when every value in it occurs at the start at least
    as often as it does now. When the result holds one more copy than the
    start did, which copy is new cannot be told, so none of them is excused.
    """
    if then is None:
        return False
    return all(now[one] <= then[one] for one in found)


def scan(root: Path, before=None, only=None) -> dict:
    """Scan every file under `root` (a delegate's private copy, or a run's logs).

    Returns `{"complete": bool, "hits": [...], "unscanned": [...]}`. `complete`
    is False the moment anything could not be read, listed or safely followed:
    an incomplete scan is not reported as a clean one.

    With `before` (see above), every hit is sorted by where it came from, and
    the scan has one more list, `already_there`: the hits the start commit held
    at the same path, no more often. `hits` is then only what the attempt
    brought in. Without it nothing is compared, there is no such list, and
    every hit is in `hits`, as it always was.

    With `only`, the paths under `root` to read (relative, `/`-separated, as a
    hit names them): a file or link not named is not read, and a directory that
    holds none of them is not entered at all, so nothing below it is listed,
    named or read. Which paths those are is the caller's to say (what can merge,
    `delegate.scan_what_can_merge`); nothing here decides it. Without it every
    file is read, as it always was.
    """
    root = Path(root)
    wanted = None if only is None else frozenset(only)
    leading = None if wanted is None else frozenset(
        "/".join(parts[:n]) for parts in (one.split("/") for one in wanted) for n in range(1, len(parts)))
    hits: list[dict] = []
    already: list[dict] = []
    unscanned: list[dict] = []
    answers: dict[bytes, object] = {}

    def mark(rel: str, reason: str) -> None:
        unscanned.append({"path": rel, "reason": reason})

    def at_the_start(raw: str):
        """What the start commit held at this path, asked once. An exception stands for "could not tell"."""
        if before is None:
            return None
        path = os.fsencode(raw)
        if path not in answers:
            try:
                answers[path] = before(path)
            except Exception as error:  # noqa: BLE001 -- not read at the start is brought in, never a crash
                answers[path] = error
        answer = answers[path]
        return None if isinstance(answer, Exception) else answer

    def sort(entry: dict, now: Counter, then: Counter | None, found) -> None:
        (already if _it_was_there(now, then, found) else hits).append(entry)

    try:
        if root.is_symlink():  # a delegate can swap its copy for a link to somewhere clean
            raise NotADirectoryError(str(root))
        if not root.resolve(strict=True).is_dir():
            raise NotADirectoryError(str(root))
    except OSError as error:
        mark(".", f"the scan root could not be opened ({error.__class__.__name__})")
        return {"complete": False, "hits": [], "unscanned": unscanned,
                **({"already_there": []} if before is not None else {})}

    def rel_of(path: Path) -> str:
        """The path as reported. A name can itself hold a credential: it is a hit, and its value is removed."""
        raw = path.relative_to(root).as_posix()
        named = scan_text(path.name)
        if named:
            # A name is the same text at the same path only when the start had
            # an entry at exactly this path, whatever sort of entry it was.
            here = Counter({raw: 1})
            then = here if at_the_start(raw) is not None else None
            for hit in named:
                sort({"path": redact(raw), "line": 0, "kind": f"{hit['kind']} in a file name"},
                     here, then, [raw])
        return redact(raw)

    def scan_file(path: Path, rel: str) -> None:
        try:
            size = path.stat().st_size
        except OSError as error:
            mark(rel, f"could not read the file's size ({error.__class__.__name__})")
            return
        if size > MAX_SCAN_BYTES:
            mark(rel, f"the file is larger than {MAX_SCAN_BYTES} bytes; not scanned")
            return
        try:
            data = path.read_bytes()
        except OSError as error:
            mark(rel, f"could not read the file ({error.__class__.__name__})")
            return
        rules = _rules_for(path.name)  # and the start commit's text at this path with the same rules
        found: dict[tuple[int, str], list] = {}
        for lineno, kind, compared in _each_value(_read_as_text(data), rules):
            found.setdefault((lineno, kind), []).append((kind, compared))  # each kind once per line
        if not found:
            return
        now = Counter(one for values in found.values() for one in values)
        then = None
        was = at_the_start(path.relative_to(root).as_posix())
        if isinstance(was, tuple) and len(was) == 2 and was[0] == "file" and isinstance(was[1], bytes) \
                and len(was[1]) <= MAX_SCAN_BYTES:
            then = _counted(_read_as_text(was[1]), rules)  # a start too large to scan is not compared with
        for (lineno, kind), values in found.items():
            sort({"path": rel, "line": lineno, "kind": kind}, now, then, values)

    def scan_link(entry: Path, rel: str) -> None:
        # Never followed. A link merges as a link, so its own text is the result, not its target.
        try:
            link_text = str(entry.readlink())
            target = os.readlink(os.fsencode(entry))
        except OSError as error:
            mark(rel, f"could not read the link ({error.__class__.__name__})")
            return
        named = scan_text(link_text)
        if not named:
            return
        # The same link is the same text at the same path, and still a link.
        here = Counter({target: 1})
        was = at_the_start(entry.relative_to(root).as_posix())
        then = Counter({was[1]: 1}) if isinstance(was, tuple) and len(was) == 2 and was[0] == "link" \
            and isinstance(was[1], bytes) else None
        for hit in named:
            sort({"path": rel, "line": 1, "kind": hit["kind"]}, here, then, [target])

    def walk(directory: Path) -> None:
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name)
        except OSError as error:
            rel = rel_of(directory) or "."
            mark(rel, f"the directory could not be listed ({error.__class__.__name__})")
            return
        for entry in entries:
            if wanted is not None:
                raw = entry.relative_to(root).as_posix()
                if raw not in wanted and (raw not in leading or entry.is_symlink() or not entry.is_dir()):
                    continue  # not among what the caller named, and holds nothing that is
            rel = rel_of(entry)
            if entry.is_symlink():
                scan_link(entry, rel)
                continue
            if entry.is_dir():
                if entry.name in EXCLUDED_DIRECTORY_NAMES:
                    continue
                walk(entry)
            elif entry.is_file():
                scan_file(entry, rel)
            else:
                mark(rel, "not a regular file or directory")

    walk(root)
    scanned = {"complete": not unscanned, "hits": hits, "unscanned": unscanned}
    if before is not None:
        scanned["already_there"] = already
    return scanned
