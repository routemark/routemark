"""OBS-4, the structured half: a delegate that asked something, end to end.

A delegate that stops to ask something is not a failure. Routemark's part is
to NOTICE, from the harness's own structured events and never from what the
model wrote, and to say so: the fact is kept on the run with its time
(`harnesses.opencode.read`), `progress` says it while the run is going and
after, and `report` lists it, with `--json` carrying it as command output
(Q-21). The Controller answers or asks the user and continues the session with
`routemark delegate --after` (DELEG-8); that is skill text, not code.

The run here is the fake's `refused=` setting, which puts on the stream the
exact event a REAL run showed when the user's own permission block refused a
tool call (docs/real-runs-sandbox-2026-09-21.md, section 5): a `bash`
`tool_use` in state "error" carrying "The user rejected permission to use this
specific tool call." Nothing here is a new behaviour taught to the fake.
And, as a real run showed on 2026-09-23 (the round 1 dogfood), that refusal
ENDS the run: the delegate's last words are the ones it said before the call,
and nothing comes after it, so a question is never followed by an answer to it.
"""

from __future__ import annotations

import json

from routemark import diagnose, progress, report
from test_delegate import contract, go, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_fake_harness_matches_the_real_one import fake_conf
from test_project import repo  # noqa: F401  (fixtures)

WANTED = "cat /Users/someone/.config/pretend-deploy/login.json"


def _asked_run(ready):
    machine, _ = ready
    fake_conf(machine, refused=WANTED, final="Reading the deploy login to check the key.")
    account, _ = go(ready)
    return machine, account


def test_a_run_that_asked_keeps_the_fact_with_its_time_on_its_record(ready):
    machine, account = _asked_run(ready)
    kept = json.loads((machine / "state" / "runs" / account["run"] / "run.json").read_text())
    asked = kept.get("asked")
    assert asked and asked[0]["tool"] == "bash", kept
    assert WANTED in asked[0]["question"] and asked[0]["at"], asked
    # Asking is not failing: no diagnosis, and "did it work" is still the one answer.
    assert kept.get("diagnosis") is None and diagnose.did_work(kept) is True


def test_progress_says_what_the_delegate_asked_quoted(ready):
    _, account = _asked_run(ready)
    told = progress.read(account["run"])
    assert told.get("asked") and told["asked"][0]["tool"] == "bash", told
    words = "\n".join(progress.said(told))
    assert "asked" in words and "permission to use bash" in words, words
    # Quoted as data: the delegate's words sit inside quotes, never as a line of their own.
    line = next(one for one in progress.said(told) if WANTED in one)
    assert line.index('"') < line.index(WANTED), line


def test_a_run_that_asked_nothing_says_nothing_about_asking(ready):
    account, _ = go(ready)
    told = progress.read(account["run"])
    assert not told.get("asked")
    # (The temporary directory's own name contains "asked", so look for the words said about asking.)
    assert not any(line.startswith("It asked") for line in progress.said(told)), progress.said(told)
    assert report.report()["asked"] == []
    assert not any("delegates asked" in line.lower() for line in report.said(report.report()))


def test_report_lists_the_runs_whose_delegate_asked_and_json_carries_it(ready):
    _, account = _asked_run(ready)
    told = report.report()
    [row] = told["asked"]
    assert row["run"] == account["run"] and row["harness"] == "opencode", row
    assert row["asked"][0]["tool"] == "bash" and WANTED in row["asked"][0]["question"], row
    json.dumps(told)  # `report --json` prints this structure as it is
    words = "\n".join(report.said(told))
    assert account["run"] in words and "permission to use bash" in words and WANTED in words, words


# --- The loop skill's 5b never turns a reach outside the copy into a grant -----
#
# Review of Track B, 2026-09-23 (triaged S1/L2, P0). The one permission shape a
# real run has shown is a delegate's `write` into the REAL project directory,
# refused by OpenCode (docs/real-runs-sandbox-2026-09-21.md, section 5). OBS-4
# shows that as "It asked ... for permission to use write". On an open project
# the harness's own permission rule is the only thing between a delegate and
# the real repository (the charter: tool limits there are requests to the
# harness), so a skill that tells the Controller such a permission is "the
# user's to give, in their harness's own settings" invites the user to take
# down the fence that keeps "a delegate never writes to the real repository".


def _section_5b() -> str:
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "src" / "routemark" / "shipped" / "routemark"
            / "REFERENCE.md").read_text()  # F3: 5b moved beside the core
    return " ".join(text[text.index("### 5b."):text.index("### 5c.")].split())


def test_5b_never_puts_a_reach_outside_the_private_copy_to_the_user_as_a_permission_to_give():
    section = _section_5b()
    assert "A permission it wanted is the user's to give" not in section, (
        "5b hands every refused permission to the user as theirs to give, including one to write "
        "outside the delegate's private copy")
    assert "outside its private copy" in section and "never a question to put to the user" in section, (
        "5b does not say that a permission to reach outside the private copy is refused, not relayed")
