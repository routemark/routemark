"""SAFE-4 for the console (CON-1): a credential a record holds reaches no document the page reads.

"Credentials do not leak into results, logs or merged work." `routemark
console` serves what the records say to a browser, and a record is a nest of
text somebody else chose: a project's path, a Controller's name, a provider or
a model, a question a delegate asked, the reason a failure was attributed. A
record from an older Routemark, or one somebody edited, can hold a value no
command would have written. Every JSON document leaves the console by one door,
which runs the scanner's own remover over all of it before anything is sent.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- the console started as a user starts
it, on a pretend machine, its one-time address spent as a browser would -- and
nothing here spells a flag, a sentence Routemark prints, an address of the
console or a path inside the state home: those are
`tests/support/routemark_driver.py`'s. A harmless witness rides beside every
planted value, so a document that never carried the record cannot answer "not
there".

Run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds that break.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

# Built here so no literal sits in the repository. Two shapes the remover knows: a key by its
# prefix, and a password by the assignment it is written in.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
SYNTHETIC_PASSWORD = "Qm7vX2pL" + "9zR4tW8k" + "Hy3N"
WITNESS = "THE-RECORD-SAID-THIS"


def test_safe_4_a_credential_in_a_record_reaches_no_document_the_console_serves(machine):
    key = f"{WITNESS} {SYNTHETIC_KEY}"
    password = f'{WITNESS} export PASSWORD="{SYNTHETIC_PASSWORD}"'
    going = {"project": "/work/" + key, "controller": key, "harness": "opencode", "provider": key,
             "model": key, "started": "2026-09-24T20:00:00+00:00",
             "contract": {"task": password, "scope": [key]}}
    planted = [
        routemark.a_record_holding(machine, going),
        routemark.a_record_holding(machine, {**going, "controller": password}),
        routemark.a_record_holding(machine, {
            **going, "ended": "2026-09-24T20:30:00+00:00", "exit_code": 1, "session": "ses_1",
            "questions": [{"number": 1, "at": "2026-09-24T20:10:00+00:00", "question": password}],
            "attribution": "delegate",
            "attributed": {"by": key, "why": password, "at": "2026-09-24T20:40:00+00:00"}}),
    ]

    with routemark.console(machine) as running:
        running.let_in()
        # Each run's own document leaves by the same door as the four (decision 5, 2026-09-30).
        for address in (routemark.console_documents()
                        + tuple(routemark.console_run_document(run) for run in planted)):
            status, _, body = running.ask(address)
            assert status == 200, f"{address} answered {status}: {body!r}"
            shown = body.decode("utf-8", "replace")
            assert WITNESS in shown, f"{address} did not carry the records, so nothing was looked at"
            for planted in (SYNTHETIC_KEY, SYNTHETIC_PASSWORD):
                assert planted not in shown, f"a credential planted in a record reached {address}"
