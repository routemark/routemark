"""SAFE-4 for the console's skills (CON-1): a credential in a skill made on this machine reaches neither
document the page reads about skills.

"Credentials do not leak into results, logs or merged work." `routemark
console` shows the skills in Routemark's home: the list of them, with what each
says it is for, and one skill's own text. A skill made on this machine is a
file a Controller wrote, with the user, about what went wrong on this machine,
and what went wrong is often a login or a key: a value can be pasted into one.
Nothing Routemark runs ever wrote that file, so nothing has looked at it before
the console shows it.

Two mechanisms hold it, and each holds what the other cannot, so each has its
own test here:

- A value on the line BENEATH its name. A skill's text is sent as its lines,
  and every string leaves the console by one door that reads a string at a
  time: it reads the name and the value apart, and neither is a credential on
  its own. So the whole text goes through the remover while it is still one
  text, before it is cut into lines.
- A value BESIDE its name in the description. The list carries a skill's
  description as a string of its own, which never goes near the text's
  remover: only the door takes it out.

Each value is a credential only by the name it is written under. Neither has a
shape the remover knows a key by, because a key known by its shape would be
taken out by either mechanism, wherever it stood, and a test of one would then
pass with that one taken out.

Written with its module, in `tests/guarantees/` until the founder accepts it.
It drives Routemark the way a user does -- the console started as a user starts
it, on a pretend machine, its one-time address spent as a browser would -- and
nothing here spells a flag, a sentence Routemark prints, an address of the
console, a path inside the state home or how a skill's file is laid out: those
are `tests/support/routemark_driver.py`'s. The skill is put where skills made on
this machine are kept by the driver, because Routemark itself never writes
there. A harmless witness rides beside each planted value, so a document that
never carried the skill, or carried its name without its words, cannot answer
"not there".

Run with each mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds the two breaks.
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

# Built here so no literal sits in the repository. Synthetic, both: random-looking, and a credential
# only by the name each is written under.
BENEATH_ITS_NAME = "Qm7vX2pL" + "9zR4tW8k" + "Hy3N"
BESIDE_ITS_NAME = "Zk4wT9nB" + "2hV7cX5q" + "Jd8M"
IN_ITS_TEXT = "THE-SKILLS-TEXT-SAID-THIS"
IN_ITS_DESCRIPTION = "THE-SKILLS-DESCRIPTION-SAID-THIS"
SKILL = "what-went-wrong-here"


def _both_documents_about_a_skill_holding_them(machine) -> dict[str, str]:
    """A skill made on this machine with a credential in two places, and what the console serves of it.

    {address: the document as text, exactly as it came off the wire}, the list
    first and the skill's own text second.
    """
    described = f"{IN_ITS_DESCRIPTION} Use when the login fails with api_key={BESIDE_ITS_NAME} set."
    said = f"{IN_ITS_TEXT} The key that worked is on the line beneath its name.\n\napi_key:\n  {BENEATH_ITS_NAME}\n"
    routemark.a_skill_of_this_machines_own(
        machine, SKILL, text=routemark.a_skill_text(SKILL, body=said, description=described))

    served = {}
    with routemark.console(machine) as running:
        running.let_in()
        for address in routemark.console_skills_documents(SKILL):
            status, _, body = running.ask(address)
            assert status == 200, f"{address} answered {status}: {body!r}"
            served[address] = body.decode("utf-8", "replace")
    assert len(served) == 2, "the list of skills, and the one skill's own text"
    return served


def test_safe_4_a_credential_beneath_its_name_in_a_skills_text_reaches_neither_skills_document(machine):
    served = _both_documents_about_a_skill_holding_them(machine)
    the_list, its_text = served
    assert IN_ITS_DESCRIPTION in served[the_list], f"{the_list} did not carry the skill, so nothing was looked at"
    assert IN_ITS_TEXT in served[its_text], f"{its_text} did not carry the skill's text, so nothing was looked at"
    for address, shown in served.items():
        assert BENEATH_ITS_NAME not in shown, (
            f"a credential on the line beneath its name in a skill made on this machine reached {address}")


def test_safe_4_a_credential_in_a_skills_description_reaches_neither_skills_document(machine):
    served = _both_documents_about_a_skill_holding_them(machine)
    for address, shown in served.items():
        assert IN_ITS_DESCRIPTION in shown, (
            f"{address} did not carry the skill's description, so nothing was looked at")
        assert BESIDE_ITS_NAME not in shown, (
            f"a credential in the description of a skill made on this machine reached {address}")
