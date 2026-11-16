"""TEAM-1 format 5: the finding category on an attempt, each judged attempt's checks with each check's head, and
the containment of a merge.

TEAM-1 as reworded on 2026-10-18 (the founder's "yes to 1, 2 and 3"; his 3a, "Yes, with the list", and 3b, "Yes
to both"): "Format 5 is format 4 with three additions. Each attempt in a task's `runs` also carries `category`:
one label the Controller picks at `attribute` from a fixed list, `tests-missing`, `wrong-file-touched`,
`did-not-run-the-check`, `did-not-follow-the-task` or `other`, and `null` where none was picked; never free text
and never the reviewer's words. Each check, on a merge and on an attempt, also carries `head`: the first word of
its command as the run recorded it, or `null` for a hidden script and for a first word holding a `/` or an `=`;
and each attempt in a task's `runs` carries `checks`, each check of its judged result in order as `number`,
`hidden`, `head` and `result` (one of `passed`, `did_not_pass` and `could_not_run`), or `null` where the attempt
was not judged. `merge` also carries `containment`, `open` or `sandboxed`, as the attempt whose result merged was
started, or `null` where its record does not say." And of a check, as before: "Never a check's command beyond
its head or what it printed, and never a reason".

Each guarantee has its own test and its rows in `tests/support/guarantee_mutations.py`:

* an attempt its review sent back, attributed with a category and a reason that names a file and holds a
  credential: the category leaves, the reason does not; another sent back that nobody attributed has no
  category;
* a judged attempt's checks leave by number with their heads and how each ended, and never the rest of a
  command or a file name: `pytest src/billing/customer_acme_refunds.py` sends `pytest`, a first word that is
  `./scripts/check.sh` or `API_TOKEN=x` sends `null`, a hidden check's head is `null`; the merge's checks carry
  the same heads; an attempt that was not judged has no checks; a first word with shell punctuation in it
  (`pytest;customer_acme_refunds.py`, `pytest<customer_acme_refunds.py`) sends `null`;
* a merge's containment is the word its run's record holds, `open` for an open project's run, and `null` on a
  record with no word, or with something there that is not one of the two;
* an open project's run a sandboxed floor raised merges as `sandboxed`: the word is the run's as it was started,
  after the raise, and never the project file's.

Written with its module, in `tests/guarantees/` until the founder accepts it. It drives Routemark the way a user
does, through the driver, against the fake harness; nothing here spells a flag or a sentence Routemark prints.
Nobody here is real: Sam, northwind, orders-app.

Run with each mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_1_catch_up_guarantees import a_reviewed_attempt  # noqa: E402
from test_sandbox_guarantees import needs_the_real_sandbox  # noqa: E402
from test_team_5_floors_guarantees import _connected, a_briefing, team  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

ORG, OURS = "northwind", "orders-app"
# Synthetic, built here so no literal sits in the repository: a provider key the remover knows by its prefix.
SYNTHETIC_KEY = "sk-" + "q9W8e7R6t5Y4u3I2" * 2
CHECK_RESULTS = frozenset({"passed", "did_not_pass", "could_not_run"})
# A file of the project's, named in a check's command and in a reason: words nothing else on the machine says.
REFUND_FILE = "customer_acme_refunds.py"
REFUND_PATH = f"src/billing/{REFUND_FILE}"
REASON = f"it left the tests out of {REFUND_PATH} and pasted {SYNTHETIC_KEY} into it"
REVIEWERS_WORDS = "the refunds module has no test for a partial refund at all"


def _ours(machine, checks=None):
    """A project whose own file names the organisation, and gives itself a name there."""
    repo = a_project(machine, checks)
    routemark.name_the_organisation(repo, org=ORG, name=OURS)
    return repo


def _the_task_of(document, run_id):
    [task] = [task for task in document["tasks"] if task["run"] == run_id]
    return task


def _attempt_of(document, run_id):
    [attempt] = [attempt for task in document["tasks"] for attempt in task["runs"] if attempt["run"] == run_id]
    return attempt


def _results(found) -> list[str]:
    """How each check of a judgement ended, as the summary words it: the project's own, then the hidden ones."""
    return ["passed" if check.get("exit_code") == 0 else "could_not_run" if check.get("exit_code") is None
            else "did_not_pass" for check in [*found["checks"], *found["hidden_checks"]]]


def test_team_1_an_attempt_sent_back_carries_its_category_and_never_its_reason(machine):
    repo = _ours(machine, checks=["true"])
    account, found = a_reviewed_attempt(machine, repo, verdict=None)
    said, _ = routemark.verdict(machine, account["run"], "fail", None, found["tree"], blocking=[REVIEWERS_WORDS])
    assert said.returncode == 0, said.stdout + said.stderr
    done = routemark.attribute(machine, account["run"], "delegate", REASON, by="Sam", category="tests-missing")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "tests-missing" in done.stdout, f"`attribute` did not say the category it recorded:\n{done.stdout}"
    assert REFUND_PATH in json.dumps(routemark.run_record(machine, account["run"])), (
        "the run's record does not hold the reason, so nothing was looked at")
    # One more attempt of the same project, judged, sent back by its review and abandoned with nobody attributing
    # it: an attempt a category could go on (only one that failed or was sent back carries one), with none named.
    other, judged = a_reviewed_attempt(machine, repo, verdict=None)
    said, _ = routemark.verdict(machine, other["run"], "fail", None, judged["tree"], blocking=[REVIEWERS_WORDS])
    assert said.returncode == 0, said.stdout + said.stderr
    for run_id in (account["run"], other["run"]):
        assert routemark.abandon(machine, run_id).returncode == 0

    for org in (ORG, None):
        shown, document = routemark.summary(machine, org=org)
        assert shown.returncode == 0, shown.stdout + shown.stderr
        for words in (REFUND_FILE, SYNTHETIC_KEY, "pasted", REVIEWERS_WORDS):
            assert words not in shown.stdout, f"the reason or the reviewer's words left the machine: {words!r}"
        assert _attempt_of(document, account["run"])["category"] == "tests-missing", (
            f"the category the Controller named is not on its attempt: {_attempt_of(document, account['run'])}")
        assert _attempt_of(document, other["run"])["category"] is None, (
            f"an attempt nobody attributed carries a category: {_attempt_of(document, other['run'])}")


def test_team_1_a_judged_attempts_checks_leave_with_their_heads_and_never_the_rest_of_a_command(machine):
    repo = _ours(machine, checks=[f"pytest {REFUND_PATH}", "./scripts/check.sh", "API_TOKEN=x pytest"])
    hidden = routemark.hidden_acceptance(machine, ["true"])
    started, account = routemark.delegate(machine, repo, hidden=hidden)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    ended = _results(found)
    assert len(ended) == 4 and ended[3] == "passed", ended
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    to_accept = [(number, "a synthetic reason") for number, how in enumerate(ended, 1) if how != "passed"]
    merged, _ = routemark.merge(machine, account["run"], accept_check=to_accept)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    # A second attempt, delegated and never judged: it has no checks to say.
    started, unjudged = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr

    heads = ["pytest", None, None, None]
    wanted = [{"number": number, "hidden": number == 4, "head": head, "result": how}
              for number, (head, how) in enumerate(zip(heads, ended), 1)]
    for org in (ORG, None):
        shown, document = routemark.summary(machine, org=org)
        assert shown.returncode == 0, shown.stdout + shown.stderr
        for words in (REFUND_FILE, "src/billing", "scripts/check.sh", "check.sh", "API_TOKEN"):
            assert words not in shown.stdout, f"the rest of a check's command left the machine: {words!r}"
        assert _attempt_of(document, account["run"])["checks"] == wanted, (
            f"the judged attempt's checks are not as judged: {_attempt_of(document, account['run'])['checks']}")
        merge = _the_task_of(document, account["run"])["merge"]
        assert [{key: check.get(key) for key in ("number", "hidden", "head")} for check in merge["checks"]] == [
            {key: check[key] for key in ("number", "hidden", "head")} for check in wanted], (
            f"the merge's checks do not carry the same heads: {merge['checks']}")
    document = routemark.summary(machine)[1]
    assert _attempt_of(document, unjudged["run"])["checks"] is None, (
        f"an attempt that was not judged says checks: {_attempt_of(document, unjudged['run'])}")


# Two commands a check can honestly be written as, each with the project's file name inside its first
# whitespace-delimited "word" (Codex's review of night-2, phase A; the triage's P0): shell punctuation hard
# against the tool's name.
GLUED = [f"pytest;{REFUND_FILE}", f"pytest<{REFUND_FILE}"]


def test_team_1_a_first_word_that_is_not_a_tools_name_leaves_as_no_head(machine):
    """A head is only ever made of what a tool's name is made of: letters, digits, `_`, `-`, `.` and `+`. A
    first word with shell punctuation in it is `null`, on the judged attempt and on its merge alike."""
    repo = _ours(machine, checks=GLUED)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert [check["command"] for check in found["checks"]] == GLUED, (
        f"the judgement does not hold the planted commands, so nothing was looked at: {found['checks']}")
    said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    to_accept = [(number, "a synthetic reason") for number, how in enumerate(_results(found), 1) if how != "passed"]
    merged, _ = routemark.merge(machine, account["run"], accept_check=to_accept)
    assert merged.returncode == 0, merged.stdout + merged.stderr

    for org in (ORG, None):
        shown, document = routemark.summary(machine, org=org)
        assert shown.returncode == 0, shown.stdout + shown.stderr
        assert REFUND_FILE not in shown.stdout and "customer_acme" not in shown.stdout, (
            "a file name inside a check's first word left the machine")
        attempt = _attempt_of(document, account["run"])["checks"]
        merge = _the_task_of(document, account["run"])["merge"]["checks"]
        assert len(attempt) == len(merge) == len(GLUED), (attempt, merge)
        assert [check["head"] for check in attempt] == [None] * len(GLUED), (
            f"a first word that is not a tool's name was sent as the attempt's head: {attempt}")
        assert [check["head"] for check in merge] == [None] * len(GLUED), (
            f"a first word that is not a tool's name was sent as the merge's head: {merge}")


def _a_merged_record(repo, containment):
    """A judged and merged run's record, written by hand, holding `containment` as given; none where `...`."""
    account = {"project": str(repo.resolve()), "controller": "claude-code", "harness": "opencode",
               "provider": "fakeprovider", "model": "fake-model", "started": "2026-10-18T09:00:00+00:00",
               "ended": "2026-10-18T09:10:00+00:00", "exit_code": 0, "session": "ses_1", "start_commit": "a0" * 20,
               "judgement": {"tree": "3f" * 20, "judged": "2026-10-18T09:12:00+00:00",
                             "checks": [{"command": "true", "exit_code": 0}]},
               "review": {"verdict": "pass", "tree": "3f" * 20, "recorded": "2026-10-18T09:13:00+00:00"},
               "merge": {"at": "2026-10-18T09:14:00+00:00", "commit": "c0" * 20, "tree": "3f" * 20,
                         "accepted": [], "accepted_checks": [], "waiver": None, "cleared": []}}
    if containment is not ...:
        account["containment"] = containment
    return account


def test_team_1_a_merges_containment_is_the_word_its_record_holds_and_null_where_it_holds_none(machine):
    repo = _ours(machine, checks=["true"])
    account, _ = a_reviewed_attempt(machine, repo)
    merged, _ = routemark.merge(machine, account["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr
    without = routemark.a_record_holding(machine, _a_merged_record(repo, ...))
    unshaped = routemark.a_record_holding(machine, _a_merged_record(repo, f"sandboxed {SYNTHETIC_KEY}"))
    for org in (ORG, None):
        shown, document = routemark.summary(machine, org=org)
        assert shown.returncode == 0, shown.stdout + shown.stderr
        assert _the_task_of(document, account["run"])["merge"]["containment"] == "open", (
            f"an open project's merged run does not say open: {_the_task_of(document, account['run'])['merge']}")
        for run_id in (without, unshaped):
            merge = _the_task_of(document, run_id)["merge"]
            assert merge is not None and merge["containment"] is None, (
                f"a record that holds no containment word is said to hold one: {merge}")


@needs_the_real_sandbox
def test_team_1_a_run_a_sandboxed_floor_raised_merges_as_sandboxed(team):
    """The word is the run's as it was started, after the floor's raise (TEAM-5), never the project file's."""
    _connected()
    team.answers(a_briefing("sandboxed"))
    assert 'containment = "open"' in (team.repo / routemark.the_project_file()).read_text()
    done = team.delegates()
    run_id = routemark.run_id_said(done)
    assert done.returncode == 0 and run_id and routemark.runs_sandboxed(team.machine, run_id), (
        done.stdout + done.stderr)
    judged, found = routemark.judge(team.machine, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(team.machine, run_id, "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged, _ = team.merges(run_id, waive=None)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    with routemark.in_this_process():
        shown, document = routemark.summary(team.machine, org=ORG)
    assert shown.returncode == 0, shown.stdout + shown.stderr
    merge = _the_task_of(document, run_id)["merge"]
    assert merge is not None and merge["containment"] == "sandboxed", (
        f"a run a sandboxed floor raised does not merge as sandboxed: {merge}")
