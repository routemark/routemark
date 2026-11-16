"""SAFE-4's remover, for a value inside a string a harness wrote as JSON.

"Credentials do not leak into results, logs or merged work." A harness that
reports itself as JSON writes a model's words inside a JSON string, where a
double quote is written `\\"`. The remover's assignment rule read that
backslash as part of the value, and so did two wrong things (the rounds 2 and
3 dogfood, 2026-09-24):

* a key written as `password="..."` arrived as `password=\\"...\\"`, the value
  it found was the lone backslash, and the key itself was kept whole;
* a harmless `token = process.get("token")` lost the backslash that escaped
  its quote, the line stopped being JSON, and the reader skipped the event
  without a word, so the run's last words were not the ones it said.

And two more, from the review of that fix (Track M, 2026-09-24): a key the
MODEL wrote between escaped quotes of its own arrives two levels down
(`\\\\\\"`) and was kept whole, and a key whose NAME is quoted, as JSON and
a Python dict write one (`\\"password\\": \\"...\\"`), was never found.

And three more, from Codex's review of the round (2026-09-24): the model's
words themselves a JSON string holding such a line, three levels down; a name
that reads as a credential's only once decoded (`pass\\u0077ord`), redacted
apart from its value; and a value ending in a lone backslash, cut short of a
secret's length when the JSON fix made every backslash end a value.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and nothing here spells a flag,
a sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s. The fake harness writes its last words
into a JSON string as they are given, so they are given here already escaped,
the way a harness writes them. A harmless witness rides on each line, next to
what is removed, so a search that never read the contents cannot answer "not
there".

Run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

# Built here so no literal sits in the repository. No prefix any other rule
# knows: only the assignment rule can find it, so only that rule is tested.
SYNTHETIC_PASSWORD = "Qm7vX2pL" + "9zR4tW8k" + "Hy3N"
WITNESS = "THE-DELEGATE-SAID-THIS"

# A double quote as a harness writes it inside a JSON string.
QUOTE_IN_JSON = '\\"'


def _delegated_saying(machine, last_words):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    fake_harness.takes_its_time(machine, says_last=last_words)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    return account["run"]


def test_safe_4_a_credential_quoted_inside_a_json_string_is_nowhere_under_the_home(machine):
    run_id = _delegated_saying(
        machine, f"the setting is password={QUOTE_IN_JSON}{SYNTHETIC_PASSWORD}{QUOTE_IN_JSON}, "
                 f"and also {WITNESS}")

    kept = routemark.everything_kept(machine)
    assert run_id in kept, "nothing Routemark kept was looked at"
    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_PASSWORD not in kept, \
        "a value quoted inside a harness's JSON string is somewhere under Routemark's state home"


def test_safe_4_what_the_remover_takes_out_of_a_json_string_leaves_the_harness_line_readable(machine):
    run_id = _delegated_saying(
        machine, f"token = process.get({QUOTE_IN_JSON}token{QUOTE_IN_JSON}), and also {WITNESS}")

    kept = routemark.everything_kept(machine)
    lines = [line for line in kept.splitlines() if WITNESS in line and line.startswith("{")]
    assert lines, f"{WITNESS!r} is in no line of JSON Routemark kept, so nothing was looked at"
    for line in lines:
        try:
            json.loads(line)
        except ValueError:
            raise AssertionError(
                f"the remover broke a harness's line of JSON, and a reader skips it: {line}") from None

    asked, told = routemark.progress(machine, run_id)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    assert WITNESS in (told.get("message") or ""), \
        f"the run's last words were lost after the remover read them: {told.get('message')!r}"


# A double quote the MODEL wrote escaped (a shell line, a string literal), as a
# harness then writes it inside a JSON string: an escaped backslash, then an
# escaped quote (the Track M review, 2026-09-24).
ESCAPED_QUOTE_IN_JSON = '\\\\\\"'


def test_safe_4_a_credential_the_model_wrote_between_escaped_quotes_is_nowhere_under_the_home(machine):
    run_id = _delegated_saying(
        machine, f'bash -c {QUOTE_IN_JSON}export PASSWORD={ESCAPED_QUOTE_IN_JSON}{SYNTHETIC_PASSWORD}'
                 f'{ESCAPED_QUOTE_IN_JSON}{QUOTE_IN_JSON}, and also {WITNESS}')

    kept = routemark.everything_kept(machine)
    assert run_id in kept, "nothing Routemark kept was looked at"
    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_PASSWORD not in kept, \
        "a value the model wrote between escaped quotes is somewhere under Routemark's state home"


def test_safe_4_a_credential_whose_name_is_quoted_in_what_the_harness_said_is_nowhere_under_the_home(
        machine):
    run_id = _delegated_saying(
        machine, f"the config is {{{QUOTE_IN_JSON}password{QUOTE_IN_JSON}: "
                 f"{QUOTE_IN_JSON}{SYNTHETIC_PASSWORD}{QUOTE_IN_JSON}}}, and also {WITNESS}")

    kept = routemark.everything_kept(machine)
    assert run_id in kept, "nothing Routemark kept was looked at"
    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_PASSWORD not in kept, \
        "a value whose name is quoted, as JSON writes it, is somewhere under Routemark's state home"


# --- Codex's review of the who-concludes round (2026-09-24) ------------------------------------------


def _as_the_harness_writes_it(text: str) -> str:
    """The model's words as they stand inside the harness's JSON string: every quote and backslash escaped."""
    return json.dumps(text)[1:-1]


def test_safe_4_a_credential_in_a_json_string_the_model_wrote_is_nowhere_under_the_home(machine):
    """The model's words are ITSELF a JSON string, holding an assignment between escaped quotes.

    That is three levels down on the harness's line, and one decoding of the
    harness's string left the value between escaped quotes of their own
    (Codex's C1, 2026-09-24): it was kept in the run's log and its last words.
    """
    said = json.dumps(json.dumps({"cmd": f'export PASSWORD="{SYNTHETIC_PASSWORD}"'}))
    run_id = _delegated_saying(machine, _as_the_harness_writes_it(f"{said} and also {WITNESS}"))

    kept = routemark.everything_kept(machine)
    assert run_id in kept, "nothing Routemark kept was looked at"
    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_PASSWORD not in kept, \
        "a value in a JSON string the model wrote is somewhere under Routemark's state home"

    asked, told = routemark.progress(machine, run_id)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    assert WITNESS in (told.get("message") or ""), f"the run's last words were lost: {told.get('message')!r}"
    assert SYNTHETIC_PASSWORD not in asked.stdout + asked.stderr, \
        "a value in a JSON string the model wrote is in the run's last words"


def test_safe_4_a_credential_whose_name_is_written_with_an_escape_is_nowhere_under_the_home(machine):
    """`{"pass\\u0077ord": "..."}` names a password only once it is read, and the name beside its value.

    Read, its name and its value were each redacted alone, and neither alone is
    a credential (Codex's C1, 2026-09-24).
    """
    said = '{"pass\\u0077ord":"' + SYNTHETIC_PASSWORD + '","note":"' + WITNESS + '"}'
    run_id = _delegated_saying(machine, _as_the_harness_writes_it(said))

    kept = routemark.everything_kept(machine)
    assert run_id in kept, "nothing Routemark kept was looked at"
    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert SYNTHETIC_PASSWORD not in kept, \
        "a value whose name is written with an escape is somewhere under Routemark's state home"


# Eleven characters: too short to be a secret without the backslash that ends it.
ELEVEN = "Rq5" + "Zt8Wn2" + "Lb"


def test_safe_4_a_credential_ending_in_a_lone_backslash_is_nowhere_under_the_home(machine):
    """A backslash that escapes no quote is part of the value, as it was before the JSON fix.

    Read as the end of the value, it left eleven characters, too few for a
    secret, and the whole value was kept (Codex's C3, 2026-09-24). Said on the
    harness's other stream, which is plain text and not a JSON string.
    """
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    fake_harness.takes_its_time(machine, says_on_its_other_stream=f"{WITNESS} password={ELEVEN}\\")
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr

    kept = routemark.everything_kept(machine)
    assert account["run"] in kept, "nothing Routemark kept was looked at"
    assert WITNESS in kept, (
        f"{WITNESS!r} is not there, so the contents of the place a credential would be in "
        "were never looked at")
    assert ELEVEN not in kept, \
        "a value ending in a lone backslash is somewhere under Routemark's state home"
