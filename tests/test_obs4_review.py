"""Adversarial review of Track B (OBS-4), 2026-09-23. Each test here FAILS on the builder's code.

Not the builder's tests and not a fix: each one pins a defect the review found,
so the coordinator can triage it with the failure in front of him.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from routemark import judge, merge as merge_module, report, sandbox
from routemark.errors import Refusal
from routemark.harnesses import opencode
from test_delegate import A_REVIEWING_HARNESS, A_REVIEWING_MODEL, contract, go, ready  # noqa: F401
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_fake_harness_matches_the_real_one import fake_conf
from test_project import repo  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "src" / "routemark" / "shipped" / "routemark" / "REFERENCE.md"  # F3: 5b moved beside the core
NOTE = ROOT / "docs" / "decisions" / "delegate-questions.md"
SESSION = "ses_main"


# --- R1: a permission a SUBAGENT asked for never reaches `asked` ----------------
#
# OpenCode 1.18.30's `run` (read out of the installed binary, and the same in the
# 1.18.25 checkout's run.ts ~699-725 and ~800-817): the set of sessions whose
# `permission.asked` is auto-rejected grows with every CHILD session
# (`session.created` with a known parentID), but a `tool_use` event is emitted
# only for a part whose sessionID is the MAIN session (`if (part.sessionID !==
# sessionID) continue`). So when a subagent started by the `task` tool asks a
# permission, the plain "! permission requested: ... ; auto-rejecting" line is
# printed and NO tool_use of the refused call ever reaches the stream. The
# builder left the plain line unread on the ground that "every such line is
# followed by the rejected tool call's own tool_use event"; for a subagent it
# is not, and the brief named that line as one of the two signals.


@pytest.mark.xfail(strict=True, reason=(
    "PARKED 2026-09-23 (S3/L2, P3; docs/parking-lot.md): a subagent's refused permission reaches "
    "the stream only as the plain auto-reject line, which read() does not read. strict: this "
    "fails loudly the day it is fixed, so the row is closed with it."))
def test_a_permission_a_subagent_asked_for_and_was_refused_is_recorded_as_asked():
    task_done = json.dumps({"type": "tool_use", "timestamp": 1234567890000, "sessionID": SESSION,
                            "part": {"type": "tool", "tool": "task", "callID": "call_t",
                                     "sessionID": SESSION, "messageID": "msg_1", "id": "prt_t",
                                     "state": {"status": "completed",
                                               "input": {"description": "look", "prompt": "read it",
                                                         "subagent_type": "general"},
                                               "output": "I could not read secrets.env"}}})
    output = "\n".join([
        json.dumps({"type": "step_start", "timestamp": 1234567889000, "sessionID": SESSION,
                    "part": {"id": "prt_1", "sessionID": SESSION, "messageID": "msg_1",
                             "type": "step-start"}}),
        # The subagent's permission request, auto-rejected by `run`: the ONLY trace of it.
        "\x1b[93m\x1b[1m! \x1b[0mpermission requested: read (secrets.env); auto-rejecting",
        task_done,
        json.dumps({"type": "step_finish", "timestamp": 1234567891000, "sessionID": SESSION,
                    "part": {"id": "prt_2", "sessionID": SESSION, "messageID": "msg_1",
                             "type": "step-finish", "reason": "stop", "cost": 0,
                             "tokens": {"input": 1, "output": 1, "reasoning": 0,
                                        "cache": {"read": 0, "write": 0}}}}),
    ])
    found = opencode.read(output)
    assert found.get("asked"), (
        "a permission the delegate's subagent asked for, and `run` refused for the user, is not "
        f"recorded as asked: {found}")


# --- R2: section 5b records a PASSING review of a tree nobody read -------------
#
# 5b step 2 tells the Controller to capture the run that asked and record
# `pass-with-findings` with the ANSWER as a finding, so that `--after` has
# findings to send. `pass-with-findings` is a passing review (MERGE-2 reads it
# as one), recorded as the Controller's own gate review (section 8a), on a tree
# the Controller has not read and a delegate that stopped part way. `fail` also
# satisfies `--after` (SENDS_SOMETHING_BACK) and fails closed. This test follows
# 5b's own words, with whatever verdict 5b names, and shows the unfinished,
# unread tree is then one `--accept` away from merging, and is counted in the
# JUDGE-6 reviewer table as a review that passed.


def _the_verdict_5b_names() -> str:
    text = SKILL.read_text()
    section = text[text.index("### 5b."):text.index("### 5c.")]
    named = re.findall(r"`(pass-with-findings|pass|fail)`", section)
    assert named, "section 5b no longer names a verdict; re-read it"
    return named[0]


def test_following_5b_never_leaves_a_passing_review_on_a_tree_nobody_read(ready):
    machine, _ = ready
    fake_conf(machine, refused="cat /Users/someone/.config/pretend-deploy/login.json",
              final="Which of the two databases should the cache use?")
    account, _ = go(ready)
    run = account["run"]
    found = judge.capture(run, say=lambda *_: None)
    judge.record_verdict(run, _the_verdict_5b_names(), "controller", [
        {"text": "The answer to your question: use Redis.", "blocking": False}],
        tree=found["tree"], say=lambda *_: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)

    rows = report.report()["reviewers"]["by_reviewer"]
    try:
        merge_module.merge(run, accept=[(1, "it was the answer, not a finding")],
                           say=lambda *_: None, at_a_terminal=True)
    except Refusal:
        return  # fails closed: what 5b records does not open the merge gate
    pytest.fail(f"following 5b ({_the_verdict_5b_names()!r}) left run {run}, whose delegate stopped "
                "to ask and whose tree nobody reviewed, with a passing review: it merged "
                f"(the reviewer table counts it as a review that passed: {rows})")


# --- R3: the design note says a socket needs a grant the profile already has ----
#
# Option B is rejected in the note because "a second socket just for questions
# would need a new grant in the sandbox profile, which widens the fence". The
# profile Routemark writes for every sandboxed attempt already allows a
# delegate to bind and connect to a unix socket anywhere under its write root
# (`sandbox.profile_text`), so a question socket there needs no new grant. The
# one decision put to the founder rests on a false comparison.


def test_the_design_note_does_not_say_a_write_root_socket_needs_a_new_grant():
    root = Path("/private/tmp/rm-0924/review-B-root")
    profile = sandbox.profile_text(root, [])
    already = (f'(allow network-outbound (remote unix-socket (subpath "{root}")))' in profile
               and f'(allow network-bind (local unix-socket (subpath "{root}")))' in profile)
    assert already, profile  # the fact the note contradicts
    note = " ".join(NOTE.read_text().split())
    assert "would need a new grant in the sandbox profile" not in note, (
        "the note tells the founder a question socket needs a new sandbox grant; the profile already "
        "lets a delegate bind and connect to a unix socket in its own write root")


# Verification round 2026-09-24, finding 3: the note shows and records arbitrary
# question and answer text and never said either crosses the credential
# remover. Built as written, a key the delegate saw, or one pasted into an
# answer, would reach `progress`, the record and the write root unremoved.


def test_the_design_note_sends_both_the_question_and_the_answer_through_the_credential_remover():
    note = " ".join(NOTE.read_text().split())
    assert "credentials.redact" in note, "the note never names the credential remover"
    said = note[note.index("credentials.redact") - 600:note.index("credentials.redact") + 600]
    for direction in ("question", "answer"):
        assert direction in said, f"the note does not say the {direction} goes through credentials.redact"
