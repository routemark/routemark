"""SAFE-4's remover, for a credential glued to a terminal colour code.

"Credentials do not leak into results, logs or merged work." A harness that
colours its output puts a code such as ESC[31m straight in front of what it
prints, and a model can be shown a coloured line and repeat it. The remover's
rules find a key by where its word starts, and the `m` that ends a colour code
is a letter: the key after it was not a word of its own, and was kept whole
(the Track R3 review, 2026-09-24, through a delegate's question).

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- through its command line, on a
pretend machine, against the fake harness -- and nothing here spells a flag,
a sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

Both ways a code reaches Routemark are asked at once. On standard output the
harness speaks JSON, where the code is written out as `\\u001b[31m`; on its
other stream it is the raw escape character. A harmless witness rides on each
line, next to the key, so a search that never read the contents cannot answer
"not there".

Run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds that break.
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

# Built here so no literal sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
WITNESS = "THE-DELEGATE-SAID-THIS"
WITNESS_ON_THE_OTHER_STREAM = "AND-THIS-ON-ITS-OTHER-STREAM"

# Red, as a harness writes it inside a JSON string, and as a terminal gets it.
RED_IN_JSON = "\\u001b[31m"
RED = "\x1b[31m"


def test_safe_4_a_credential_straight_after_a_colour_code_is_nowhere_under_the_home(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    fake_harness.takes_its_time(
        machine,
        says_last=f"the key is {RED_IN_JSON}{SYNTHETIC_KEY}, and also {WITNESS}",
        says_on_its_other_stream=f"the key is {RED}{SYNTHETIC_KEY}, and also {WITNESS_ON_THE_OTHER_STREAM}")
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    run_id = account["run"]

    kept = routemark.everything_kept(machine)
    assert run_id in kept, "nothing Routemark kept was looked at"
    for witness in (WITNESS, WITNESS_ON_THE_OTHER_STREAM):
        assert witness in kept, (
            f"{witness!r} is not there, so the contents of the place a credential would be in "
            "were never looked at")
    assert SYNTHETIC_KEY not in kept, \
        "a value straight after a colour code is somewhere under Routemark's state home"

    asked, told = routemark.progress(machine, run_id)
    assert asked.returncode == 0, asked.stdout + asked.stderr
    shown = json.dumps(told) + asked.stdout + asked.stderr
    assert WITNESS in shown, f"{WITNESS!r} is not in what progress said, so nothing was read"
    assert SYNTHETIC_KEY not in shown, "a value straight after a colour code was shown by progress"
