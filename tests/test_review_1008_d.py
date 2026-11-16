"""The review of track D of the round of 2026-10-08 (the skill text, and the fake OpenCode's switch).

Each test asserts what is correct and FAILS on the writer's commit (`ecaa8c7d`). Nothing of the
writer's is edited here. Two findings are about behaviour or about words a test can hold; the
review's other findings are about sentences, and are proven in the review's report by the code
line, the source quote or the measurement that contradicts each.

1. The founder, 2026-10-07 ("1 yes", `docs/requirements.md`, the row answered "4 C"): adding a
   folder to `readable` changes a project's policy and waits for the user in every mode. Track D
   took the old leave out of `routemark-fix` ("Tell the user what you granted; ask them first for
   anything that could hold logins or keys") and pinned it gone there
   (`tests/test_r1008_d_skills.py`, "no skill has the controller grant a folder and tell the user
   afterwards"). The same leave is still alive, word for word, in the loop skill's REFERENCE.md,
   section 1a, and its trace in section 5a, which `routemark-fix` sends a Controller to.

2. `docs/reviews/round-2026-10-08/real-opencode-run.md`, "The shape of the events, for the fake":
   with OpenCode's own switch the refused step was followed by TWO more steps, the first holding a
   `tool_use` that completed and ending "tool-calls", the second ending "stop". The fake was taught
   one step, with no tool call after the refusal, and its comment gives that as the real run's.
"""

from __future__ import annotations

from routemark import skills
from test_delegate import contract, go, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)
from test_r1008_d import CARRY_ON, _a_refusing_harness, _delegated, _events, _the_refused_call

REFERENCE = skills.packaged_dir() / "routemark" / "REFERENCE.md"


def _flat(path) -> str:
    return " ".join(path.read_text().split())


# --- 1. `readable` is the user's yes in every mode, in the reference too ----------------------------


def test_the_reference_no_longer_has_the_controller_grant_a_readable_folder_and_tell_the_user_afterwards():
    """Section 1a still reads "grant the one folder a tool actually needs ...; **tell the user what you
    granted** ...; and for anything that could hold logins or keys, ask them first and wait": a folder
    that could hold neither is the Controller's to add and say afterwards. Section 5a keeps the same
    leave by implication ("Anything that could hold logins or keys is theirs to say yes to, and you
    wait for the yes rather than assume it") and ends "Then tell the user what you granted"."""
    text = _flat(REFERENCE)
    assert "tell the user what you granted" not in text.lower(), \
        "REFERENCE.md still has the Controller grant a `readable` folder and tell the user afterwards"
    assert "for anything that could hold logins or keys, ask them first and wait" not in text, \
        "REFERENCE.md still asks first only for a folder that could hold logins or keys"
    assert "you wait for the yes rather than assume it" not in text, \
        "REFERENCE.md, section 5a, still names logins and keys as the case where the yes is waited for"


# --- 2. the fake goes on after a refusal the way the real run did ------------------------------------


def test_with_the_switch_the_fake_goes_on_as_the_real_run_did_a_finished_tool_call_then_a_last_step(ready):  # noqa: F811
    """Runs 6 and 8 of the real run, by event TYPE, a step's reason and a tool call's status, never
    content: after the refused call, that step's `step_finish` ("tool-calls"); a second step
    (`step_start`, `reasoning`, a `tool_use` that completed, `text`, `step_finish` "tool-calls");
    and a third (`step_start`, `reasoning`, `text`, `step_finish` "stop")."""
    machine, _ = ready  # noqa: F811
    _a_refusing_harness(machine)
    _, account, kept = _delegated(ready, CARRY_ON)
    after = _events(kept)[_the_refused_call(kept)[0] + 1:]
    shape = [(event["type"],
              event["part"].get("reason") if event["type"] == "step_finish"
              else (event["part"].get("state") or {}).get("status"))
             for event in after]
    assert shape == [("step_finish", "tool-calls"),
                     ("step_start", None), ("reasoning", None), ("tool_use", "completed"), ("text", None),
                     ("step_finish", "tool-calls"),
                     ("step_start", None), ("reasoning", None), ("text", None), ("step_finish", "stop")], shape
    assert account["usage"]["steps"] == 3, account["usage"]
