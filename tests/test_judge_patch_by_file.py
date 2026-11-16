"""SAFE-4: the patch `judge` prints is read one way per file.

The founder's answer of 2026-10-09 (`docs/requirements.md`, "Founder answers, 2026-10-09 (stream
3 ...)"), in his words: "A line of the patch that belongs to a code file is cleaned with the rules
the scan already reads that file with; every other line is cleaned as today; the rules that know a
key by its own shape, a URL's login among them, are unchanged and fire everywhere. The remover
itself is not touched: logs, records and a harness's words are cleaned as before."

What went wrong before it: `password_field = forms.CharField(widget=forms.PasswordInput)` was
printed as `password_field = [removed]`, on a line the scan calls clean. Every line of the patch
was cleaned with the rules for what a harness SAID, where a name given any value counts.

What these tests hold:

* a code file's line that gives a credential's name a call, an attribute path or a plain name is
  printed as written;
* in the same file a quoted value, a key's own shape, a URL's login and a key block written on
  one line are still removed;
* in a `.env`, a YAML file, a Markdown file and a file with no ending an unquoted value is still
  removed;
* which file a line belongs to is told from the diff's own structure, never from how a line
  looks: a line of a file can itself read like a header that names another file;
* a line whose file cannot be told is cleaned as it was: the diff's own header lines, a name git
  wrote in quotes, a binary file's line, git's remark on a missing newline, and anything the
  reader of headers does not know.

And since the fix pass of the stream 3 build, each by a decision of his of 2026-10-09:

* in a code file each string is still read as what it says, by the rules that know a value by its
  own shape: a URL's login with its slashes written the JSON way is removed again, and a name
  given a value inside such a string stays as the scan reads it (decision 5);
* a value after a tab or a form feed is not printed: a line that holds a character the patch's
  reading takes out is read as it is written too, and what either reading finds is removed
  (decision 8);
* a code file's line is read as its projection, as every other line is, and a code file that
  follows a link in the patch is still a code file.

Two readings were the builder's, and the founder confirmed both on 2026-10-09 (the round's
report, decisions 3 and 4): a renamed file's lines, and the line of the file a hunk header quotes.
A key block added as separate lines of a file is `tests/test_judge_patch_key_block_across_lines.py`.

The 17 tests of `tests/test_judge_diff_command.py` are untouched and still pass. Driven through
the command line on a pretend machine, against the fake harness. Every value is built here, so no
literal credential-shaped string sits in this file.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import credentials, judge  # noqa: E402

REMOVED = "[removed]"


def a_value(seed: str) -> str:
    """Random-looking, long enough, no prefix another rule knows. Synthetic, built here."""
    return "Wz81" + "hTq5Kp2v" + seed


A_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # a provider key's own shape, built here
A_BLOCKS_FIRST_LINE = "-----BEGIN " + "PRIVATE KEY-----"  # in two halves: no file holds it whole
A_BLOCKS_LAST_LINE = "-----END " + "PRIVATE KEY-----"
A_BLOCKS_BODY = "QUJD" * 16  # made-up letters, never a key

# Three lines of ordinary code, each giving a credential's name something that is not a string.
A_CALL = "password_field = forms.CharField(widget=forms.PasswordInput)"
A_PLAIN_NAME = "other_token = token_for_the_second_parent"
AN_ATTRIBUTE_PATH = "session_token = request.session.token_as_first_issued"
CODE = (A_CALL, A_PLAIN_NAME, AN_ATTRIBUTE_PATH)


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _git(repo: Path, machine, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, env=machine.env(), check=True, capture_output=True)


def _judged(machine, change, start=None):
    """One attempt on a project whose start commit holds `start`; `change` is done to the
    delegate's copy; then `judge`, as a person meets it. Returns what it printed, as lines."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    if callable(start):
        start(repo)
    else:
        for name, text in (start or {}).items():
            (repo / name).write_bytes(text if isinstance(text, bytes) else text.encode())
    if start:
        _git(repo, machine, "add", "-A")
        _git(repo, machine, "commit", "-q", "-m", "what the project held before the attempt")
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    change(Path(account["copy"]))
    said = routemark.judge_said(machine, account["run"])
    assert said.returncode == 0, said.stdout + said.stderr
    return said.stdout + said.stderr, said.stdout.splitlines()


def _writes(files: dict):
    def change(copy: Path) -> None:
        for name, text in files.items():
            (copy / name).write_bytes(text if isinstance(text, bytes) else text.encode())
    return change


def _lines(*lines: str) -> str:
    return "".join(f"{line}\n" for line in lines)


# --- a code file's line is printed as written ---------------------------------------------------


@pytest.mark.parametrize("name", ["forms.py", "SignIn.tsx", "handler.go"])
def test_a_code_files_line_that_gives_a_credentials_name_a_call_a_name_or_a_path_is_printed_as_written(
        machine, name):
    _, printed = _judged(machine, _writes({name: _lines(*CODE)}))
    for line in CODE:
        assert "+" + line in printed, f"a line of {name} that holds no secret was not printed as written: {line}"


def test_in_a_code_file_a_quoted_value_a_keys_own_shape_a_urls_login_and_a_key_block_are_still_removed(machine):
    quoted, in_a_dict, in_a_url = a_value("Qu0t3d"), a_value("D1ctV4"), a_value("UrlL0g")
    block = "\\n".join([A_BLOCKS_FIRST_LINE, A_BLOCKS_BODY, A_BLOCKS_BODY, A_BLOCKS_LAST_LINE, ""])
    written = _lines(
        A_CALL,
        'DB_PASSWORD = "' + quoted + '"',
        'CONFIG = {"api_key": "' + in_a_dict + '"}',
        "upstream = connect(" + A_KEY + ")",
        'DATABASE_URL = "postgres://app:' + in_a_url + '@db.internal/tutor"',
        'SIGNING = "' + block + '"',
    )
    everything, printed = _judged(machine, _writes({"settings.py": written}))
    assert "+" + A_CALL in printed, "the file was not read as a code file: this asks nothing"
    for what, value in (("a quoted value", quoted), ("a quoted value under a quoted name", in_a_dict),
                        ("a key's own shape", A_KEY), ("a URL's login", in_a_url),
                        ("the body of a key block written on one line", A_BLOCKS_BODY)):
        assert value not in everything, f"{what} in a code file was printed"
    for starts in ("+DB_PASSWORD = ", "+CONFIG = ", "+upstream = ", "+DATABASE_URL = ", "+SIGNING = "):
        assert any(line.startswith(starts) and REMOVED in line for line in printed), \
            f"the line that starts {starts!r} was not printed with its value removed"


def test_outside_a_code_file_an_unquoted_value_is_still_removed_beside_code_printed_as_written(machine):
    values = {name: a_value(seed) for name, seed in (
        (".env", "D0tEnv"), ("config.yaml", "Y4mlV4"), ("NOTES.md", "M4rkDn"), ("Dockerfile", "N0End1"))}
    files = {
        ".env": _lines("API_TOKEN=" + values[".env"]),
        "config.yaml": _lines("service:", "  password: " + values["config.yaml"]),
        "NOTES.md": _lines("Set password = " + values["NOTES.md"] + " before the first run."),
        "Dockerfile": _lines("FROM scratch", "ENV SERVICE_TOKEN=" + values["Dockerfile"]),
        "forms.py": _lines(*CODE),
    }
    everything, printed = _judged(machine, _writes(files))
    for line in CODE:
        assert "+" + line in printed, f"a code file's line beside them was not printed as written: {line}"
    for name, value in values.items():
        assert value not in everything, f"an unquoted value in {name} was printed"
    for starts in ("+API_TOKEN=", "+  password: ", "+Set password = ", "+ENV SERVICE_TOKEN="):
        assert any(line.startswith(starts) and REMOVED in line for line in printed), \
            f"the line that starts {starts!r} was not printed with its value removed"


def test_a_code_file_with_a_space_in_its_name_is_still_read_as_a_code_file(machine):
    """git ends such a name with a tab on the two lines that name the file."""
    _, printed = _judged(machine, _writes({"sign in.py": _lines(*CODE)}))
    assert "+++ b/sign in.py\t" in printed, "git did not write the name as expected: this asks nothing"
    for line in CODE:
        assert "+" + line in printed, f"a line of a code file with a space in its name was garbled: {line}"


def test_a_deleted_code_files_lines_and_a_changed_ones_are_printed_as_written(machine):
    """A deleted file has only the name it had; a changed one has two hunks here, far apart."""
    filler = [f"    step_{number} = {number}" for number in range(1, 31)]
    before = ["def check():", A_CALL, *filler, A_PLAIN_NAME]
    after = ["def check():", A_CALL.replace("CharField", "SecretField"), *filler, A_PLAIN_NAME + "_again"]

    def change(copy: Path) -> None:
        (copy / "gone.py").unlink()
        (copy / "kept.py").write_text(_lines(*after))

    _, printed = _judged(machine, change, start={"gone.py": _lines(*CODE), "kept.py": _lines(*before)})
    assert "+++ /dev/null" in printed, "no file was deleted: this asks nothing"
    of_kept = printed[printed.index("+++ b/kept.py"):]
    assert len([line for line in of_kept if line.startswith("@@ ")]) == 2, "not the two hunks this was built for"
    for line in CODE:
        assert "-" + line in printed, f"a deleted code file's line was not printed as written: {line}"
    for line in ("-" + before[1], "+" + after[1], "-" + before[-1], "+" + after[-1]):
        assert line in printed, f"a changed code file's line was not printed as written: {line}"


# --- a string on a code file's line is still read as what it says, by a value's own shape ------------

BACKSLASH = "\\"


def _in_json_with_its_slashes_escaped(value: str) -> str:
    """A URL with a login, written as JSON may write one: each `/` as `\\/`."""
    return ("https://app:" + value + "@db.internal/app").replace("/", BACKSLASH + "/")


def test_in_a_code_file_a_value_known_by_its_own_shape_that_only_reading_a_string_finds_is_still_removed(machine):
    """The founder's decision 5 of the stream 3 build (2026-10-09): "the rules that know a key by
    its own shape, a URL's login among them, are unchanged and fire everywhere", and the fix he
    agreed: "on a code file's line each string is still read as what it says, by the rules that
    know a value by its own shape only." Each of these was removed before the round, when every
    line went through the remover, and was printed after it. The scan reports none of them."""
    one_down, two_down = a_value("UrlJs0n"), a_value("UrlTw0D")
    key = "sk-" + "h8G7f6E5d4C3b2A1" * 2  # a provider key's own shape, built here
    inner = '{"url": "' + _in_json_with_its_slashes_escaped(two_down) + '"}'
    lines = {
        # A URL's login, its slashes written the JSON way, in a string of JSON.
        "FIXTURE = ": "'" + '{"url": "' + _in_json_with_its_slashes_escaped(one_down) + '"}' + "'",
        # A key's own shape straight after an escaped character: `0` then `s` is no start of a word.
        "HEADER = ": '"id' + BACKSLASH + "u0020" + key + '"',
        # The same login two strings down: JSON written inside a string, every `\` and `"` escaped again.
        "PAYLOAD = ": '"' + inner.replace(BACKSLASH, BACKSLASH * 2).replace('"', BACKSLASH + '"') + '"',
    }
    written = _lines(A_CALL, *(before + after for before, after in lines.items()))
    for line in written.splitlines():
        assert not list(credentials._matched(line, credentials._IN_CODE)), \
            f"the scan's rules for a code file find a value on this line as written: this asks nothing ({line[:12]})"
    everything, printed = _judged(machine, _writes({"fixtures.py": written}))
    assert "+" + A_CALL in printed, "the file was not read as a code file: this asks nothing"
    for what, value in (("a URL's login with its slashes written the JSON way", one_down),
                        ("a key's own shape straight after an escaped character", key),
                        ("a URL's login in JSON two strings down", two_down)):
        assert value not in everything, f"{what}, in a string on a code file's line, is printed in the patch"
    for starts in lines:
        assert any(line.startswith("+" + starts) and REMOVED in line for line in printed), \
            f"the line that starts {starts!r} was not printed with its value removed"


def test_in_a_code_file_a_name_given_a_value_inside_a_string_stays_as_the_scan_reads_it(machine):
    """What a second reading of a string does NOT bring back, said plainly: the name rule is not
    one of the rules that know a value by its own shape. A name written with an escape, and a name
    and its value in JSON two strings down, are found by the scan in no file, and in a code file
    they are printed as written. (The remover, which reads every string as what it says with
    every rule, still removes both from a log, a record and a harness's words.)"""
    with_an_escape, two_down = a_value("Un1c0de"), a_value("Tw0D0wn")
    quote_two_down = BACKSLASH * 3 + '"'
    as_written = [
        "FIXTURE = '" + '{"pass' + BACKSLASH + 'u0077ord": "' + with_an_escape + '"}' + "'",
        'PAYLOAD = "{' + quote_two_down + "password" + quote_two_down + ": " + quote_two_down + two_down
        + quote_two_down + '}"',
    ]
    for line in as_written:
        assert not list(credentials._matched(line, credentials._IN_CODE)), "the scan reads a value here: not this case"
        assert credentials.redact(line) != line, "the remover no longer reads this string as what it says"
    _, printed = _judged(machine, _writes({"fixtures.py": _lines(*as_written)}))
    for line in as_written:
        assert "+" + line in printed, \
            f"a name given a value inside a string on a code file's line was not printed as the scan reads it: {line[:12]}"


@pytest.mark.parametrize("line", [
    'greeting = "hello, world"',
    'pattern = re.compile(r"(?P<name>[a-z]+)\\s*=\\s*\\"(?P<value>[^\\"]*)\\"")',
    'URL = "https://example.com/a/b?c=d"',
    'message = f"{user.name} has {len(tokens)} tokens"',
    'DATA = \'{"token_count": 12, "password_field": "the label"}\'',
    'x = json.loads("{\\"a\\": \\"\\\\u00e9\\"}")',
], ids=["a-word", "a-pattern", "a-url-with-no-login", "an-f-string", "json-with-credential-names", "json-in-json"])
def test_reading_a_code_files_strings_as_what_they_say_changes_no_line_of_ordinary_code(line):
    assert credentials.redact_a_line_of(("views.py",), line) == line


@pytest.mark.parametrize("split", ["\x1b[31m", "​", "\t"], ids=["colour-code", "zero-width-space", "tab"])
def test_a_key_split_by_a_code_or_an_invisible_character_in_a_code_file_is_still_removed(machine, split):
    """Codex's looks of 2026-09-25 and 26 are held for a file that is no code file
    (`tests/test_judge_diff_command.py`). A code file's line is read by other rules, and by the
    same projection: read only as it is written, a key split this way would be printed."""
    written = 'client = Client("' + A_KEY[:10] + split + A_KEY[10:] + '")'
    everything, printed = _judged(machine, _writes({"settings.py": _lines(A_CALL, written)}))
    assert "+" + A_CALL in printed, "the file was not read as a code file: this asks nothing"
    assert A_KEY[10:] not in everything and any(
        line.startswith("+client = ") and REMOVED in line for line in printed), \
        "a key split in a code file's line was printed"


# --- a tab or a form feed between a word and a value: the line is read both ways --------------------

A_TOKEN = "nR8dK2sV6yT1bQ4wE7uJ" + "Xr3v13w"  # what stands after `Bearer`, made up and built here
A_LONG_KEY = "sk-" + "Q7w2E9r4T1y6U3i8O5p0A7s2" + "D9f4G1h6"  # a provider key's own shape, no part of it twice


@pytest.mark.parametrize("name", ["keys.tsv", "keys.py"], ids=["a-tab-separated-file", "a-code-file"])
def test_a_value_the_scan_reports_after_a_tab_or_a_form_feed_is_not_printed(machine, name):
    """The founder's decision 8 of the stream 3 build (2026-10-09): "fix the tab and the form
    feed, the two a user meets with an ordinary tab-separated file". The patch's reading takes a
    tab out of a line, so `openai<TAB><key>` became the tail of a longer word and was printed, on
    a line the scan reports. The line is read both ways: as written, and with the tab taken out."""
    written = {
        "a key after a tab that follows a word": ("openai\t", A_KEY),
        "what stands after `Bearer` and a tab": ("Bear" + "er\t", A_TOKEN),
        "a key after a form feed that follows a word": ("page\x0c", A_LONG_KEY),
    }
    everything, printed = _judged(
        machine, _writes({name: _lines("first = 1", *(before + value for before, value in written.values()))}))
    reported = [line for line in printed if f" at {name} line " in line]
    assert len(reported) == len(written), f"the scan did not report each of them: this asks nothing ({reported})"
    for what, (_, value) in written.items():
        assert value not in everything, f"{what}, which the scan reported in {name}, is printed in the patch"
    assert "+first = 1" in printed


def test_a_key_with_a_tab_inside_it_is_still_removed_whole_when_what_stands_before_the_tab_is_a_key_too(machine):
    """Codex's look of 2026-09-26 holds a key split by a tab, read with the tab taken out. Read
    as written, what stands before the tab is here long enough to be a key on its own: the two
    readings each find something, and what either finds is removed, the tail after the tab too."""
    head, tail = A_LONG_KEY[:27], A_LONG_KEY[27:]
    everything, printed = _judged(machine, _writes({"keys.txt": _lines("first = 1", head + "\t" + tail)}))
    assert head[3:] not in everything, "what stands before the tab is printed"
    assert tail not in everything, "what stands after the tab, the rest of the key, is printed"
    assert any(line.startswith("+" + REMOVED) for line in printed)


def test_where_each_reading_of_a_line_finds_another_value_neither_value_is_printed(machine):
    """One row of a tab-separated file: a key after a tab, which only the line as written shows,
    and further on a name given a value, which the reading with the tabs taken out finds too,
    under a longer name that swallows the key."""
    value = a_value("R0wV4lu")
    row = "openai\t" + A_LONG_KEY + "\tprod\tpassword=" + value
    everything, printed = _judged(machine, _writes({"keys.tsv": _lines("first = 1", row)}))
    assert A_LONG_KEY not in everything, "the key, which the line as written shows, is printed"
    assert value not in everything, "the value given a name is printed"
    assert "+openai" + REMOVED + "prodpassword=" + REMOVED in printed, \
        "the row is not printed as what both readings leave of it"


# --- which file a line belongs to is told from the diff's structure ---------------------------------


def test_a_line_that_reads_like_a_header_naming_a_code_file_does_not_make_the_next_lines_code(machine):
    """A line of a file can begin `++ b/` or `-- a/`, and with git's own sign before it it reads
    like the two lines that name a file. The hunk's header says how many lines of the file follow
    it, and that count is what says whose line each one is."""
    value = a_value("L00kAl")
    start = {"NOTES.md": _lines("How a patch reads:", "-- a/settings.py", "the end")}
    after = _lines("How a patch reads:", "++ b/settings.py", "password = " + value, "the end")
    everything, printed = _judged(machine, _writes({"NOTES.md": after}), start=start)
    assert "--- a/settings.py" in printed and "+++ b/settings.py" in printed, \
        "the patch holds no line that reads like a header: this asks nothing"
    assert value not in everything, \
        "an unquoted value in a Markdown file was printed after a line that reads like a header naming a code file"
    assert "+password = " + REMOVED in printed


def test_a_line_that_reads_like_a_header_naming_another_file_does_not_stop_a_code_files_lines_being_code(machine):
    after = _lines("++ b/NOTES.md", *CODE)
    _, printed = _judged(machine, _writes({"forms.py": after}))
    assert "+++ b/NOTES.md" in printed, "the patch holds no line that reads like a header: this asks nothing"
    for line in CODE:
        assert "+" + line in printed, f"a code file's line after one that reads like a header was garbled: {line}"


# --- a line whose file cannot be told is cleaned as it was ------------------------------------------


def test_a_code_file_whose_name_git_wrote_in_quotes_is_cleaned_as_it_was(machine):
    """A name beyond ASCII is written in quotes, with escapes, and is not read back."""
    everything, printed = _judged(machine, _writes({"café.py": _lines(*CODE), "forms.py": _lines(*CODE)}))
    assert any(line.startswith('+++ "b/caf') for line in printed), "git did not quote the name: this asks nothing"
    for name in ("password_field", "other_token", "session_token"):
        assert printed.count(f"+{name} = {REMOVED}") == 1, \
            f"a line of a file whose name was not read back was not cleaned as it was: {name}"
    for line in CODE:
        assert printed.count("+" + line) == 1, "the code file beside it was not printed as written"


def test_the_diffs_own_lines_are_cleaned_as_they_were_whatever_file_they_name(machine):
    """The lines that name a file, a binary file's one line and a renamed file's two are the
    diff's own. A file's NAME can hold what the remover removes; read by a code file's rules,
    an unquoted value in one would be printed."""
    named, binary, renamed = a_value("N4m3dF"), a_value("B1n4ry"), a_value("R3n4m3")
    moved = _lines(*[f"line {number}" for number in range(1, 9)])

    def change(copy: Path) -> None:
        (copy / f"api_token={named}.py").write_text(_lines(*CODE))
        (copy / f"token={binary}.py").write_bytes(b"\0binary\0")
        (copy / "moved.py").rename(copy / f"secret={renamed}.py")

    everything, printed = _judged(machine, change, start={"moved.py": moved})
    assert any(line.startswith("Binary files ") for line in printed) and \
        any(line.startswith("rename to ") for line in printed), "not the patch this was built for"
    for what, value in (("the lines that name a file", named), ("a binary file's line", binary),
                        ("a renamed file's lines", renamed)):
        assert value not in everything, f"a value in a file's name was printed in {what}"
    for line in CODE:
        assert "+" + line in printed, f"the lines of the code file so named were not printed as written: {line}"


def test_a_links_own_text_is_cleaned_as_it_was_whatever_the_link_is_called(machine):
    """A link merges as a link, and the scan reads its own text, where it points, with the rules
    for what is said, whatever the link is called. In the patch that text is the one line of a file
    with the link's name: it is no line of a code file."""
    new, changed = a_value("L1nkN3"), a_value("L1nkCh")

    def change(copy: Path) -> None:
        (copy / "new_link.py").symlink_to("api_token=" + new)
        (copy / "old_link.py").unlink()
        (copy / "old_link.py").symlink_to("api_token=" + changed)

    def a_link_at_the_start(repo: Path) -> None:
        (repo / "old_link.py").symlink_to("README.md")

    everything, printed = _judged(machine, change, start=a_link_at_the_start)
    assert "new file mode 120000" in printed and any(
        line.startswith("index ") and line.endswith(" 120000") for line in printed), \
        "not the two links this was built for, one new and one changed"
    for what, value in (("a new link", new), ("a link that changed", changed)):
        assert value not in everything, f"an unquoted value in the text of {what} with a code file's name was printed"
    assert printed.count("+api_token=" + REMOVED) == 2


def test_a_code_file_that_follows_a_link_in_the_patch_is_still_read_as_a_code_file(machine):
    """A link's mode says its one line is no line of a file. What a file's header said is the
    header's alone: the next file in the patch starts with nothing known of it."""
    def change(copy: Path) -> None:
        (copy / "a_link").symlink_to("README.md")
        (copy / "z_forms.py").write_text(_lines(*CODE))

    _, printed = _judged(machine, change)
    assert "new file mode 120000" in printed, "no link in the patch: this asks nothing"
    assert printed.index("new file mode 120000") < printed.index("+++ b/z_forms.py"), \
        "the link does not stand before the code file in the patch: this asks nothing"
    for line in CODE:
        assert "+" + line in printed, f"a line of a code file that follows a link in the patch was garbled: {line}"


def test_gits_remark_on_a_missing_newline_does_not_end_the_reading_of_a_code_files_lines(machine):
    """`\\ No newline at end of file` stands between a hunk's lines and is no line of the file."""
    start = {"forms.py": _lines("first = 1") + A_PLAIN_NAME}
    after = _lines("first = 1") + A_CALL
    _, printed = _judged(machine, _writes({"forms.py": after}), start=start)
    assert printed.count("\\ No newline at end of file") == 2, "not the patch this was built for"
    assert "-" + A_PLAIN_NAME in printed and "+" + A_CALL in printed, \
        "a code file's lines around git's remark on a missing newline were not printed as written"


def test_a_code_file_whose_mode_changed_with_its_text_is_still_read_as_a_code_file(machine):
    def change(copy: Path) -> None:
        (copy / "run.py").write_text(_lines("first = 1", A_CALL))
        os.chmod(copy / "run.py", 0o755)

    _, printed = _judged(machine, change, start={"run.py": _lines("first = 1")})
    assert "new mode 100755" in printed, "the mode did not change: this asks nothing"
    assert "+" + A_CALL in printed


# The reader, on lines built here: what git does not write, the reader does not know.
_NAMES_A_CODE_FILE = ["diff --git a/forms.py b/forms.py", "index 1111111..2222222 100644",
                      "--- a/forms.py", "+++ b/forms.py"]


@pytest.mark.parametrize("patch, garbled", [
    # A header for a hunk of a merge, which a diff of two trees never holds.
    ([*_NAMES_A_CODE_FILE, "@@@ -1 -1 +1,2 @@@", " first = 1", "+" + A_CALL], ["+" + A_CALL]),
    # A hunk that holds a line no hunk holds.
    ([*_NAMES_A_CODE_FILE, "@@ -1 +1,3 @@", " first = 1", "?" + A_PLAIN_NAME, "+" + A_CALL],
     ["?" + A_PLAIN_NAME, "+" + A_CALL]),
    # More lines of one side than the header counted.
    ([*_NAMES_A_CODE_FILE, "@@ -1 +1 @@", "-first = 1", "+" + A_PLAIN_NAME, "+" + A_CALL], ["+" + A_CALL]),
    # An unchanged line in a hunk whose header counted no line of the file as it was.
    (["diff --git a/forms.py b/forms.py", "new file mode 100644", "--- /dev/null", "+++ b/forms.py",
      "@@ -0,0 +1,2 @@", " first = 1", "+" + A_CALL], ["+" + A_CALL]),
    # A hunk with no file named before it.
    (["@@ -1 +1,2 @@", " first = 1", "+" + A_CALL], ["+" + A_CALL]),
    # A file named with no mode given, so nothing says it is a file and not a link.
    (["diff --git a/forms.py b/forms.py", "--- a/forms.py", "+++ b/forms.py", "@@ -1 +1,2 @@", " first = 1",
      "+" + A_CALL], ["+" + A_CALL]),
    # A link, by the mode its header gives: its one line is its own text.
    (["diff --git a/forms.py b/forms.py", "index 1111111..2222222 120000", "--- a/forms.py", "+++ b/forms.py",
      "@@ -1 +1 @@", "-" + A_PLAIN_NAME, "\\ No newline at end of file", "+" + A_CALL,
      "\\ No newline at end of file"], ["-" + A_PLAIN_NAME, "+" + A_CALL]),
    # A header that gives a file's mode and a link's, in either order.
    (["diff --git a/forms.py b/forms.py", "old mode 100644", "new mode 120000", "--- a/forms.py", "+++ b/forms.py",
      "@@ -1 +1 @@", "-" + A_PLAIN_NAME, "+" + A_CALL], ["-" + A_PLAIN_NAME, "+" + A_CALL]),
    (["diff --git a/forms.py b/forms.py", "old mode 120000", "new mode 100644", "--- a/forms.py", "+++ b/forms.py",
      "@@ -1 +1 @@", "-" + A_PLAIN_NAME, "+" + A_CALL], ["-" + A_PLAIN_NAME, "+" + A_CALL]),
    # Names written another way than `a/` and `b/`.
    (["diff --git forms.py forms.py", "index 1111111..2222222 100644", "--- forms.py", "+++ forms.py",
      "@@ -1 +1,2 @@", " first = 1", "+" + A_CALL], ["+" + A_CALL]),
    # And once the reader has lost its place, nothing after it is read as a code file's, a later
    # file that is named as git names one included.
    ([*_NAMES_A_CODE_FILE, "@@ -1 +1 @@", "-first = 1", "+second = 2", "+" + A_PLAIN_NAME,
      "diff --git a/views.py b/views.py", "--- a/views.py", "+++ b/views.py", "@@ -1 +1,2 @@", " first = 1",
      "+" + A_CALL], ["+" + A_PLAIN_NAME, "+" + A_CALL]),
], ids=["a-merges-hunk-header", "a-line-no-hunk-holds", "more-lines-than-counted", "a-line-not-counted",
        "no-file-named", "no-mode-given", "a-links-mode", "a-files-mode-then-a-links",
        "a-links-mode-then-a-files", "names-with-no-a-or-b", "nothing-after-the-place-is-lost"])
def test_whatever_the_reader_of_headers_does_not_know_is_cleaned_as_it_was(patch, garbled):
    printed = judge._printed_by_file(patch)
    assert len(printed) == len(patch), "a line of the patch was dropped or added"
    for line, as_printed in zip(patch, printed):
        if line in garbled:
            assert as_printed == judge._made_visible(credentials.redact(line)) != line, \
                f"a line whose file could not be told was not cleaned as it was: {line}"
        else:
            assert as_printed == line


def test_the_reader_built_on_lines_reads_a_patch_git_would_write():
    """The control for the test above: the same lines, well formed, are a code file's."""
    patch = [*_NAMES_A_CODE_FILE, "@@ -1 +1,3 @@", " first = 1", "+" + A_PLAIN_NAME, "+" + A_CALL]
    assert judge._printed_by_file(patch) == patch


# --- the two readings the founder confirmed on 2026-10-09 -------------------------------------------


_FILLER = [f"line_{number} = {number}" for number in range(1, 9)]


@pytest.mark.parametrize("was, now, removed_as_written, added_as_written", [
    ("helpers.txt", "helpers.py", False, True),
    ("helpers.py", "helpers.txt", True, False),
    ("helpers.py", "helpers.ts", True, True),
], ids=["to-a-code-name", "from-a-code-name", "between-two-code-names"])
def test_a_renamed_files_removed_line_is_read_by_the_name_it_had_and_its_added_line_by_the_name_it_has(
        machine, was, now, removed_as_written, added_as_written):
    """The builder's reading, confirmed by the founder (decision 4). A removed line is a line of the file as
    it was named; an added line is a line of the file as it is named now; a line that stands in
    both is read as a code file's only when both names are a code file's."""
    stays = "kept_token = token_kept_from_the_start"
    before = _lines(*_FILLER, stays, "other_token = token_for_the_first_parent")
    after = _lines(*_FILLER, stays, A_PLAIN_NAME)

    def change(copy: Path) -> None:
        (copy / was).unlink()
        (copy / now).write_text(after)

    _, printed = _judged(machine, change, start={was: before})
    assert f"rename from {was}" in printed and f"rename to {now}" in printed, "git did not see a rename"
    removed = "-other_token = " + ("token_for_the_first_parent" if removed_as_written else REMOVED)
    added = "+other_token = " + ("token_for_the_second_parent" if added_as_written else REMOVED)
    in_both = " kept_token = " + ("token_kept_from_the_start" if removed_as_written and added_as_written
                                  else REMOVED)
    assert removed in printed, f"the removed line was not read by the name the file had, {was}"
    assert added in printed, f"the added line was not read by the name the file has now, {now}"
    assert in_both in printed, "a line that stands in both was not read strictly where the two names differ"


@pytest.mark.parametrize("name, as_written", [("check.py", True), ("check.txt", False)],
                         ids=["a-code-file", "another-file"])
def test_the_line_of_the_file_a_hunk_header_quotes_is_read_by_that_files_rules(machine, name, as_written):
    """The builder's reading, confirmed by the founder (decision 3). git ends a hunk's header with a line of
    the file, the nearest one above the hunk that starts at the margin."""
    quoted = "def check(token = default_token_for_the_first_parent):"
    body = [f"    step_{number} = {number}" for number in range(1, 7)]
    start = {name: _lines(quoted, *body)}
    after = _lines(quoted, *body[:-1], "    step_6 = 60")
    _, printed = _judged(machine, _writes({name: after}), start=start)
    headers = [line for line in printed if line.startswith("@@ -4,4 +4,4 @@")]
    assert len(headers) == 1, "not the one hunk this was built for"
    if as_written:
        assert headers[0].endswith("@@ " + quoted), \
            "the line of a code file a hunk header quotes was not printed as written"
    else:
        assert headers[0].endswith("@@ def check(token = " + REMOVED), \
            "the line of another file a hunk header quotes was not cleaned as it was"


# --- the remover itself is not touched ---------------------------------------------------------------


@pytest.mark.parametrize("names", [(), ("NOTES.md",), (".env",), ("Dockerfile",), ("settings.py.example",),
                                   ("forms.py", "NOTES.md"), ("NOTES.md", "forms.py")],
                         ids=["no-file", "markdown", "dotenv", "no-ending", "an-ending-not-known",
                              "code-then-other", "other-then-code"])
def test_a_line_of_no_code_file_is_cleaned_exactly_as_the_remover_cleans_it(names):
    quoted = a_value("Qu0t3d")
    for line in (*CODE, 'DB_PASSWORD = "' + quoted + '"', "upstream = connect(" + A_KEY + ")",
                 '{"text": "password = ' + quoted + '"}', "nothing to remove here"):
        assert credentials.redact_a_line_of(names, line) == credentials.redact(line), (names, line)


def test_the_remover_reads_a_line_of_code_as_it_did():
    """`redact` is what logs, records and a harness's words go through: it still removes there
    what the patch of a code file now prints."""
    for line in CODE:
        assert credentials.redact(line).endswith(" = " + REMOVED), line
        assert credentials.redact_a_line_of(("forms.py",), line) == line
