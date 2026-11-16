"""TEAM-1, TEAM-8, TEAM-15 and TEAM-4 for M6: the `waiting` section, the facts of a merge, and five moments a
waiting line is sent.

TEAM-1 as reworded on 2026-10-12 (the M6 sitting): "Beside those again, under `waiting`, it holds one line
for each thing the latest attempt of an unfinished task in those projects waits on (TEAM-15): that it is
judged and has no verdict, or that a question its delegate asked has no answer. A line is six facts: the
run id, the project's name, the task's person, the Controller that started it, which of the two it waits
on, and since when. Nothing else of an unfinished task is in that section: never a question's words, and
nothing of the result. A line is sent when a judgement ends, when a command returns for a question, when a
question is answered and when a task is carried on, the way a finished task's row is, and nothing waits
for it (TEAM-4); it is gone from the document once the verdict or the answer is recorded, or the task is
merged or abandoned." (The last two moments are the founder's A of 2026-10-13, after the two reviews; it
read "when `wait` returns for a question and when a question is answered".) And of a
merge (TEAM-8): "Never a check's command or what it printed, and never a reason, a finding or a name typed
with a waiver, an acceptance or a clearing." TEAM-15's third rule: "a person sees on their own console
everything it says about them."

Each guarantee has its own test and its rows in `tests/support/guarantee_mutations.py`:

* a run that is judged and has no verdict gives one `review` line with its six facts, gone after the
  verdict; a merged task has none and an abandoned one has none;
* an earlier attempt of a carried-on task has none, whatever it still waits on;
* a question a delegate asked gives one `answer` line whose `since` is the question's time, gone after
  the answer; the question's words and the answer's words are nowhere in the document, the command's
  output and the console's copy alike;
* a project that names another organisation, or none, contributes no line and no `merge` to this
  organisation's document;
* of a merge: a check's command beyond its head (format 5) and what it printed, an accepted check's reason, a
  waiver's reason and the name typed with it, a clearing's name and the finding itself are each planted and
  shown absent;
  the waiver's time, the accepted check's number and the count of cleared findings are present;
* after a move, the record says the commit it merged on top of, the JUDGED tree and that the combined
  tree's checks passed;
* a credential planted in a Controller's name and in a harness's version does not reach the document;
* a harness's version leaves as the first line of what the run recorded, where that line is shaped as a
  version and the credential remover leaves it as it is; a path a harness printed beside its version,
  on that line or a later one, never leaves, and a line of any other shape is said as absent;
* the five moments a line is sent (a judgement ends; `wait` returns for a question; `delegate` on the
  launcher's path returns for one; a question is answered; a task is carried on): each starts no send
  where no organisation is connected and holds nothing up; each starts one where one is connected, once
  the fact it carries is on the machine, and a task carried on starts its own while the attempt that
  carries it on is still going;
* a judgement ending leaves every finished task's fingerprint as it was; a line that goes makes the
  document pending once;
* a document whose LAST line has gone, and which holds nothing else, is sent once more and then never;
* a waiting line's person is the one recorded for that organisation, and never another organisation's;
* the console's line for a waiting run holds the same six facts the document holds for it, and says an
  organisation's queue shows the run only where the service has confirmed that line as it stands.

The fix pass of 2026-10-13 added the second, the last three and the two rows of a `review` line's `since`
(`docs/reviews/team-edition-m6/FIX-PACKAGE-DONE.md`). The final pass of the same day made the three sends
five (`FINAL-PACKAGE-DONE.md` beside it): that test runs on a machine whose paths are short, because the
launcher it serves by hand listens on a unix socket.

Written with its module, in `tests/guarantees/` until the founder accepts it. It drives Routemark the way
a user does: the commands through the driver, against the fake harness, the console started as a user
starts it; but for the two tests at the end, which say why, nothing here spells a flag, a sentence
Routemark prints, an address of the console or a path inside the state home. Nobody here is real: Sam,
northwind, southwind, orders-app.

**No request ever leaves.** A machine is connected here the way the console's Connect leaves it, with a
synthetic key, by the function the console calls. Where a command of the test runs in this process, the
sender's process is a stand-in that sleeps and sends nothing. Where one runs in a process of its own (a
delegation in the background, the console, the launcher's child that finishes a launched run), the
sender's own lock for the organisation is held here from
before that process starts, so a sender started there finds it taken, waits its turn and sends nothing:
the connection is taken off before the lock is let go, and the lock is never let go while a connection
is there.

Run with each mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import shutil
import subprocess
import sys
import tempfile
import time
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))  # the scratch home M4's guarantee tests write their records in
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from scratch import SHORT  # noqa: E402
from test_judge_guarantees import a_project  # noqa: E402
from test_merge_1_catch_up_guarantees import a_reviewed_attempt, the_user_lands  # noqa: E402
from test_organisations import AT, a_question, ended_attempt, fake_upload, local  # noqa: E402,F401  (fixture)
from test_organisations import connect as connect_by_hand  # noqa: E402

from routemark import organisations as orgs  # noqa: E402
from routemark import progress, summary  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

ORG, ANOTHER_ORG = "northwind", "southwind"
OURS = "orders-app"
# Synthetic, built here so no literal sits in the repository: a member key of the shape the service
# makes, and a provider key the remover knows by its prefix.
MEMBER_KEY = "rm_" + "AbCd0123_-" * 4 + "xyz"
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
PERSON = {"id": "11111111-1111-4111-8111-111111111111", "name": "Sam", "claimed": False}
CHECKED = {"organisation": ORG, "person": PERSON["name"], "person_id": PERSON["id"],
           "key_id": "22222222-2222-4222-8222-222222222222"}
CONTROLLER = "claude-code"
LINE = frozenset({"run", "project", "person", "controller", "waits_on", "since"})
WITHIN = 60  # a bound on waiting that asserts nothing about speed (AGENTS.md)
# Sentences nothing else on the machine says, so "absent" is a real answer.
QUESTION = "Which of the two refund ledgers is the one of record for the northwind audit?"
ANSWER = "The newer ledger is the one of record; leave the older one exactly as it stands."


def _ours(machine, checks=None, name=OURS, org=ORG):
    """A project whose own file names the organisation, and gives itself a name there."""
    repo = a_project(machine, checks)
    routemark.name_the_organisation(repo, org=org, name=name)
    return repo


def _another(machine, folder, org=None):
    """One more project on the same machine, naming another organisation, or none."""
    repo = machine.new_repo(folder)
    assert routemark.add_project(machine, repo).returncode == 0
    if org is not None:
        routemark.name_the_organisation(repo, org=org)
    return repo


def _document(machine, org=ORG):
    done, document = routemark.summary(machine, org=org)
    assert done.returncode == 0, done.stdout + done.stderr
    return document


def _judged(machine, repo, **how):
    """One run, delegated and judged, with no verdict: its account and its judgement."""
    started, account = routemark.delegate(machine, repo, **how)
    assert started.returncode == 0, started.stdout + started.stderr
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    return account, found


def _when_it_was_judged(machine, run_id):
    """The judgement's time, as the whole machine's document gives it on the run's own row."""
    [task] = [task for task in _document(machine, org=None)["tasks"] if task["run"] == run_id]
    return task["runs"][-1]["judged"]


class _Sends:
    """The senders started in this process while a machine is connected: stand-ins that send nothing.

    `seen` holds what `then` answered at the moment each was started, for a test that asks whether the
    send started after the fact it carries was on the machine. It is asked inside the sender's own
    start, which swallows whatever goes wrong there, so it is recorded here and asserted outside.
    """

    def __init__(self):
        self.started, self.seen, self.then, self.at = [], [], None, []

    def stand_in(self, argv, **how):
        self.seen.append(self.then() if self.then is not None else None)
        self.at.append(time.monotonic())
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(100)"], **how)
        self.started.append(child)
        return child

    def held_nothing_up(self, command, before):
        """A command that started a sender came back without waiting for it: timed from the moment the
        sender was started, so that how long the command's own work took is no part of it. The
        stand-in takes 100 seconds to finish."""
        if len(self.at) > before:
            took = time.monotonic() - self.at[before]
            assert took < 60, f"`{command}` waited {took:.0f} seconds on the send it started"

    def stop(self):
        for child in self.started:
            child.kill()
            child.wait(WITHIN)


def _the_senders_stood_in(machine, monkeypatch):
    """Where a sender would be started in this process, a stand-in is; the pretend machine's home is this
    process's too, for the calls made here in place of the console's. Connected to nothing yet."""
    monkeypatch.setenv("HOME", str(machine.user_home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    monkeypatch.setenv("CODEX_HOME", str(machine.tmp / "codex"))
    kept = _Sends()
    monkeypatch.setattr(orgs, "subprocess", types.SimpleNamespace(Popen=kept.stand_in, DEVNULL=subprocess.DEVNULL))
    # The organisation's briefing, which `delegate` and a confirmed send read from the service: none here.
    monkeypatch.setattr(orgs, "fetch_briefing", lambda org, *, timeout: None)
    return kept


@pytest.fixture
def sends(machine, monkeypatch):
    kept = _the_senders_stood_in(machine, monkeypatch)
    yield kept
    kept.stop()


@pytest.fixture
def a_machine_with_short_paths():
    """A pretend machine, the charter tests' own kind, whose paths are short enough for a unix socket: the
    launcher listens on one under the state home, a socket's path holds 104 bytes, and pytest's own
    temporary directories pass that before anything is added (`scratch.SHORT`)."""
    (SHORT / "rm-m6").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="t", dir=SHORT / "rm-m6"))
    try:
        yield Machine(root)
    finally:
        shutil.rmtree(root, ignore_errors=True)


@pytest.fixture
def sends_there(a_machine_with_short_paths, monkeypatch):
    """`sends`, on the machine with short paths."""
    kept = _the_senders_stood_in(a_machine_with_short_paths, monkeypatch)
    yield kept
    kept.stop()


@contextlib.contextmanager
def _connected(hold_the_senders_lock=True):
    """The machine connected to northwind as the console's Connect leaves it, for the length of the block.

    With the sender's own lock held, a sender started in ANOTHER process (a delegation in the
    background, the console) finds it taken, waits its turn and sends nothing: the connection is
    taken off before the lock is let go, so its turn comes with nothing to send for. A test that
    sends from this process first, with a stand-in where the upload would be, asks for the lock
    later with what the block is given, before it starts anything in a process of its own; the
    lock is never let go while the connection is there.
    """
    orgs.connect(MEMBER_KEY, CHECKED, "Workshop laptop", False)
    with contextlib.ExitStack() as stack:

        def hold_the_lock():
            _, held = stack.enter_context(orgs._held(ORG))
            fcntl.flock(held, fcntl.LOCK_EX)

        try:
            if hold_the_senders_lock:
                hold_the_lock()
            yield hold_the_lock
        finally:
            orgs.remove(ORG)


# --- the `waiting` section ---------------------------------------------------------------------------


def _a_later_second_than(at):
    """Waits until the clock, read to the second as a run's own times are written, is past `at`."""
    while datetime.now(timezone.utc).isoformat(timespec="seconds") <= at:
        time.sleep(0.05)


def test_team_15_a_run_judged_with_no_verdict_is_one_review_line_until_its_verdict(machine, sends):
    repo = _ours(machine)
    with _connected():
        started, account = routemark.delegate(machine, repo, controller=CONTROLLER)
        assert started.returncode == 0, started.stdout + started.stderr
        run = account["run"]
        # The judgement is made in a later second than the attempt ended in, and the document in a later
        # second than the judgement: "since the judgement's time", "since the attempt ended" and "since
        # the document was made" are then three different answers (the fix pass, after review B).
        ended = routemark.run_record(machine, run)["ended"]
        _a_later_second_than(ended)
        judged, found = routemark.judge(machine, run)
        assert judged.returncode == 0, judged.stdout + judged.stderr
        since = _when_it_was_judged(machine, run)
        assert since > ended, "the judgement was made in the second the attempt ended in"
        _a_later_second_than(since)
        waiting = _document(machine)["waiting"]
        assert waiting == [{"run": run, "project": OURS, "person": PERSON, "controller": CONTROLLER,
                            "waits_on": "review", "since": since}], (
            f"a run that is judged and has no verdict is not one review line with its six facts: {waiting}")
        assert set(waiting[0]) == LINE and waiting[0]["since"], waiting
        said, _ = routemark.verdict(machine, run, "pass", None, found["tree"])
        assert said.returncode == 0, said.stdout + said.stderr
        assert _document(machine)["waiting"] == [], "a run still has a review line after its verdict"


def test_team_15_a_task_that_merged_or_was_abandoned_has_no_line(machine):
    repo = _ours(machine)
    merged, found = _judged(machine, repo)
    abandoned, _ = _judged(machine, repo)
    assert {line["run"] for line in _document(machine)["waiting"]} == {merged["run"], abandoned["run"]}, (
        "the two judged runs were not waiting, so nothing was looked at")
    # Merged on the user's own waiver, so the run has no verdict even once it has merged; and abandoned.
    done, _ = routemark.merge(machine, merged["run"], waive={"by": "Sam", "reason": "Read by hand."})
    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.abandon(machine, abandoned["run"]).returncode == 0
    for document in (_document(machine), _document(machine, org=None)):
        assert document["waiting"] == [], (
            f"a task that merged or was abandoned still has a waiting line: {document['waiting']}")


def test_team_15_an_earlier_attempt_of_a_carried_on_task_has_no_line(machine):
    repo = _ours(machine)
    fake_harness.takes_its_time(machine, asks=QUESTION, waits_for_its_answer="1")
    first, _ = _judged(machine, repo)  # it ended with its question open, and was judged
    before = _document(machine)["waiting"]
    assert sorted(line["waits_on"] for line in before) == ["answer", "review"] and \
        {line["run"] for line in before} == {first["run"]}, (
        f"the first attempt was not waiting on both a review and an answer, so nothing was looked at: {before}")
    machine.install_fake_harness()  # the attempt that carries it on asks nothing
    carried, later = routemark.delegate(machine, repo, after=first["run"], instruction=ANSWER)
    assert carried.returncode == 0, carried.stdout + carried.stderr
    for document in (_document(machine), _document(machine, org=None)):
        assert [line for line in document["waiting"] if line["run"] == first["run"]] == [], (
            "an earlier attempt of a carried-on task still has a waiting line")


def test_team_15_a_question_with_no_answer_is_one_answer_line_and_its_words_never_leave(machine):
    repo = _ours(machine)
    fake_harness.takes_its_time(machine, asks=QUESTION)  # and waits up to a minute for its answer
    going = routemark.delegating(machine, repo)
    try:
        run = going.run_id()
        ended = time.monotonic() + WITHIN
        while not routemark.questions_asked(machine, run) and time.monotonic() < ended:
            time.sleep(0.1)
        [asked] = routemark.questions_asked(machine, run)
        # The document is made in a later second than the question was asked in, so that "since the
        # question's time" and "since the document was made" are two different answers.
        while datetime.now(timezone.utc).isoformat(timespec="seconds") <= asked["at"]:
            time.sleep(0.05)
        done, document = routemark.summary(machine, org=ORG)
        with routemark.console(machine) as running:
            running.let_in()
            status, _, body = running.ask(routemark.console_summary_document())
            assert status == 200, f"the console answered {status}: {body!r}"
            asking = {"the command's output": done.stdout, "the whole machine's document":
                      routemark.summary(machine)[0].stdout, "the console's copy": body.decode("utf-8", "replace")}
        assert all(run in shown for shown in asking.values()), "the run was not in a document, so nothing was looked at"
        for where, shown in asking.items():
            assert QUESTION not in shown, f"a question's words left the machine in {where}"
        waiting = document["waiting"]
        assert waiting == [{"run": run, "project": OURS, "person": None, "controller": None,
                            "waits_on": "answer", "since": asked["at"]}], (
            f"a question with no answer is not one answer line since the question's time: {waiting}")

        answered = routemark.answer(machine, run, 1, ANSWER)
        assert answered.returncode == 0, answered.stdout + answered.stderr
        assert _document(machine)["waiting"] == [], "a question still has an answer line after its answer"
        going.ended(WITHIN)  # it read its answer and finished: the record now holds both, in words
    finally:
        going.kill()
    record = json.dumps(routemark.run_record(machine, run))
    assert QUESTION in record and ANSWER in record, "the record holds neither, so nothing was looked at"
    with routemark.console(machine) as running:
        running.let_in()
        status, _, body = running.ask(routemark.console_summary_document())
        assert status == 200, f"the console answered {status}: {body!r}"
    said = {"the command's output": routemark.summary(machine, org=ORG)[0].stdout,
            "the whole machine's document": routemark.summary(machine)[0].stdout,
            "the console's copy": body.decode("utf-8", "replace")}
    for where, shown in said.items():
        assert run in shown, f"the run is not in {where}, so nothing was looked at"
        assert QUESTION not in shown, f"a question's words left the machine in {where} once its run had ended"
        assert ANSWER not in shown, f"an answer's words left the machine in {where}"


def test_team_1_a_project_of_another_organisation_or_of_none_gives_no_line_and_no_merge(machine):
    repo = _ours(machine)
    others = [_another(machine, "ledger-app", org=ANOTHER_ORG), _another(machine, "scratchpad")]
    waiting, merged = {}, {}
    for where in (repo, *others):
        account, found = _judged(machine, where)
        said, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
        done, _ = routemark.merge(machine, account["run"])
        assert said.returncode == 0 and done.returncode == 0, said.stderr + done.stdout + done.stderr
        merged[where], waiting[where] = account["run"], _judged(machine, where)[0]["run"]
    whole = _document(machine, org=None)
    assert {line["run"] for line in whole["waiting"]} == set(waiting.values()) and \
        {task["run"] for task in whole["tasks"] if task["merge"]} == set(merged.values()), (
        "the three projects' lines and merges are not all on the machine, so nothing was looked at")
    document = _document(machine)
    assert [line["run"] for line in document["waiting"]] == [waiting[repo]], (
        "a waiting line of a project that does not name this organisation left for it")
    assert [task["run"] for task in document["tasks"] if task["merge"] is not None] == [merged[repo]], (
        "a merge of a project that does not name this organisation left for it")
    shown = json.dumps(document)
    for where in others:
        assert waiting[where] not in shown and merged[where] not in shown and where.name not in shown, (
            f"something of {where.name}, which does not name this organisation, is in its document")


# --- the facts of a merge ----------------------------------------------------------------------------

# What a merge's record holds that the row forbids: each a phrase nothing else on the machine says.
CHECK_COMMAND_WORD = "the-nightly-reconciliation-suite"
CHECK_PRINTED = "RECONCILIATION-OUTPUT-FOR-THE-AUDITOR"
CHECK_REASON = "the reconciliation suite needs the warehouse feed, which is down today"
WAIVER_REASON = "read line by line at the standing desk on Friday"
WAIVER_NAME = "Lee Okonkwo-Baptiste"
CLEARED_REASON = "a made-up value from the vendor's own sample page"
CLEARED_BY = "Sam Achterberg-Quist"
FINDING_FILE = "vendor-sample-for-the-warehouse.txt"


def test_team_8_a_merge_says_its_exceptions_as_facts_and_never_a_command_a_reason_a_finding_or_a_name(machine):
    repo = _ours(machine, checks=["true", f"echo {CHECK_PRINTED}; : {CHECK_COMMAND_WORD}; exit 3"])
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    (Path(account["copy"]) / FINDING_FILE).write_text(SYNTHETIC_KEY + "\n")
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    done, landed = routemark.merge(
        machine, account["run"], waive={"by": WAIVER_NAME, "reason": WAIVER_REASON},
        accept_check=[(2, CHECK_REASON)], cleared=[(1, CLEARED_REASON)], cleared_by=CLEARED_BY, tree=found["tree"])
    assert done.returncode == 0, done.stdout + done.stderr
    kept = json.dumps(routemark.run_record(machine, account["run"]))
    planted = (CHECK_COMMAND_WORD, CHECK_PRINTED, CHECK_REASON, WAIVER_REASON, WAIVER_NAME, CLEARED_REASON,
               CLEARED_BY, FINDING_FILE)
    assert all(words in kept for words in planted), "the run's record does not hold what was planted"

    for org in (ORG, None):
        done, document = routemark.summary(machine, org=org)
        [task] = [task for task in document["tasks"] if task["run"] == account["run"]]
        merge = task["merge"]
        assert merge["commit"] == landed["commit"], "the merge is not in the document, so nothing was looked at"
        for words in (*planted, SYNTHETIC_KEY):
            assert words not in done.stdout, (
                f"a command, a reason, a finding or a typed name of a merge left the machine: {words!r}")
        # The exceptions, as facts: the waiver's time, the accepted check's number, the count cleared.
        assert merge["waived"] == landed["waiver"]["at"], f"the waiver's time is not in the merge's facts: {merge}"
        # Format 5 (the founder's 3b of 2026-10-18): each check also carries its head, its command's first word.
        assert merge["checks"] == [
            {"number": 1, "hidden": False, "head": "true", "result": "passed", "accepted": False},
            {"number": 2, "hidden": False, "head": "echo", "result": "did_not_pass", "accepted": True}], (
            f"the accepted check's number is not in the merge's facts: {merge['checks']}")
        assert merge["cleared"] == 1, f"the count of cleared findings is not in the merge's facts: {merge}"
        assert merge["tree"] == found["tree"], merge


def test_team_8_after_a_move_the_record_says_what_it_merged_on_top_of_the_judged_tree_and_the_combined_checks(
        machine):
    repo = _ours(machine, checks=["true"])
    account, found = a_reviewed_attempt(machine, repo)
    moved_to = the_user_lands(repo, {"landed.txt": "Work the user landed meanwhile.\n"})
    done, landed = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert landed["merged_on_top_of"] == moved_to and landed["tree"] != found["tree"], (
        "the merge did not catch up on a moved branch, so nothing was looked at")
    [task] = _document(machine)["tasks"]
    merge = task["merge"]
    assert merge["on_top_of"] == moved_to, f"the record does not say the commit it merged on top of: {merge}"
    assert merge["tree"] == found["tree"], f"the record's tree is not the JUDGED tree's hash: {merge}"
    assert merge["combined_checks_passed"] is True, (
        f"the record does not say the combined tree's checks ran and passed: {merge}")
    # And a merge on a branch that had not moved says nothing of a combined tree.
    still, judged = a_reviewed_attempt(machine, repo)
    done, _ = routemark.merge(machine, still["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    [task] = [task for task in _document(machine)["tasks"] if task["run"] == still["run"]]
    assert task["merge"]["combined_checks_passed"] is None, task["merge"]


def test_team_1_a_credential_in_a_controllers_name_or_a_harnesss_version_does_not_reach_the_document(machine):
    repo = _ours(machine)
    routemark.a_record_holding(machine, {
        "project": str(repo.resolve()), "started": "2026-10-12T16:00:00+00:00", "ended": "2026-10-12T16:09:00+00:00",
        "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
        "controller": f"witness-controller {SYNTHETIC_KEY}", "version": f"witness-version {SYNTHETIC_KEY}",
        "abandoned": {"at": "2026-10-12T16:10:00+00:00"}})
    routemark.a_record_holding(machine, {
        "project": str(repo.resolve()), "started": "2026-10-12T17:00:00+00:00", "ended": "2026-10-12T17:09:00+00:00",
        "harness": "opencode", "provider": "fakeprovider", "model": "fake-model",
        "controller": f"witness-of-a-line {SYNTHETIC_KEY}",
        "judgement": {"tree": "3f" * 20, "judged": "2026-10-12T17:12:00+00:00"}})
    for org in (ORG, None):
        shown = routemark.summary(machine, org=org)[0].stdout
        # A Controller's name is free text (OBS-7): it is said, less the credential. A harness's version
        # the remover would change is not said at all (the test below).
        for witness in ("witness-controller", "witness-of-a-line"):
            assert witness in shown, f"{witness!r} is not in the document, so nothing was looked at"
        assert SYNTHETIC_KEY not in shown, (
            "a credential in a Controller's name or a harness's version reached the document")


# What a harness printed beside its version: a path under a home, in words nothing else on the machine says.
BESIDE_ITS_VERSION = "/Users/someone/witness-of-a-path/opencode.json"


def test_team_1_a_harnesss_version_leaves_as_a_version_and_nothing_it_printed_beside_it_does(machine):
    repo = _ours(machine)
    # As a user meets it: a harness that answers with a notice on its version's own line.
    fake_harness.takes_its_time(machine, version=f"1.18.35 (settings read from {BESIDE_ITS_VERSION})")
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    assert routemark.abandon(machine, account["run"]).returncode == 0
    assert BESIDE_ITS_VERSION in routemark.run_record(machine, account["run"])["version"], (
        "the run's own record does not keep what the harness printed, so nothing was looked at")
    # And three records as a run leaves them: a notice on a LATER line; a credential beside the number; and
    # a line that is made of a version's letters and holds no version number (a host's name and a file's:
    # Codex's round of 2026-10-13).

    def a_finished_run(version):
        return routemark.a_record_holding(machine, {
            "project": str(repo.resolve()), "started": "2026-10-12T16:00:00+00:00",
            "ended": "2026-10-12T16:09:00+00:00", "harness": "opencode", "provider": "fakeprovider",
            "model": "fake-model", "version": version, "abandoned": {"at": "2026-10-12T16:10:00+00:00"}})

    on_a_later_line = a_finished_run(f"9.8.7-fake\nA newer version was saved beside {BESIDE_ITS_VERSION}")
    keyed = a_finished_run(f"9.8.7 {SYNTHETIC_KEY}")
    no_number = a_finished_run("witness-host-14 config2.toml")
    for org in (ORG, None):
        done, document = routemark.summary(machine, org=org)
        said = {task["run"]: task["harness_version"] for task in document["tasks"]}
        assert set(said) == {account["run"], on_a_later_line, keyed, no_number}, (
            "the four tasks are not in the document")
        assert SYNTHETIC_KEY not in done.stdout, "a credential in a harness's version reached the document"
        assert "witness-of-a-path" not in done.stdout, (
            "what a harness printed beside its version, a path under the user's home, left the machine")
        assert "witness-host-14" not in done.stdout, (
            "a line made of a version's letters that holds no version number left the machine as a version")
        assert said == {account["run"]: "1.18.35", on_a_later_line: "9.8.7-fake", keyed: "9.8.7", no_number: None}, (
            f"a harness's version is not the version number in the first line of what the run recorded: {said}")


# --- five moments a waiting line is sent ----------------------------------------------------------------


def _after_the_waits_first_look(monkeypatch, then):
    """Has `then()` run straight after a wait's FIRST look at its run's ask folder, inside that look, so
    that what it sets going is new to that wait whatever the machine's load (`tests/test_after_b25_q_wait.py`)."""
    real, looks = progress._the_questions, []

    def looking(run_id, account):
        found = real(run_id, account)
        looks.append(run_id)
        if len(looks) == 1:
            then()
        return found

    monkeypatch.setattr(progress, "_the_questions", looking)


def _the_five_moments(machine, repo, sends, monkeypatch):
    """Two tasks through the five moments, each command run in this process. The first: a wait that
    returns for a question, the question answered, the run judged, the task carried on. The second is
    delegated with Routemark's launcher serving, and its `delegate` returns for a question. After each,
    a sender it started held nothing up. What the senders each moment started found, under the
    moment's name, and the three runs."""
    found = {}
    gate = machine.tmp / "not-asking-yet"
    gate.write_text("")
    fake_harness.takes_its_time(machine, while_this_is_there=gate, asks=QUESTION)
    going = routemark.delegating(machine, repo)
    try:
        run = found["run"] = going.run_id()
        _after_the_waits_first_look(monkeypatch, gate.unlink)
        with routemark.in_this_process():
            before = len(sends.at)
            waited = routemark.wait_said(machine, run, "300s")
            sends.held_nothing_up("wait", before)
            assert routemark.questions_asked(machine, run), waited.stdout + waited.stderr
            found["wait"] = sends.seen[before:]
            before = len(sends.at)
            answered = routemark.answer(machine, run, 1, ANSWER)
            sends.held_nothing_up("answer", before)
            assert answered.returncode == 0, answered.stdout + answered.stderr
            found["answer"] = sends.seen[before:]
        going.ended(WITHIN)
        with routemark.in_this_process():
            before = len(sends.at)
            judged, _ = routemark.judge(machine, run)
            sends.held_nothing_up("judge", before)
            assert judged.returncode == 0, judged.stdout + judged.stderr
            found["judge"] = sends.seen[before:]
            # The task is carried on: a run whose delegate asked is carried on with an instruction, whether
            # or not its question was answered while it went. The attempt that carries it on asks nothing.
            machine.install_fake_harness()
            before = len(sends.at)
            carried, later = routemark.delegate(machine, repo, after=run, instruction=ANSWER)
            sends.held_nothing_up("delegate", before)
            assert carried.returncode == 0, carried.stdout + carried.stderr
            found["carried on"], found["carried"] = sends.seen[before:], later["run"]
    finally:
        going.kill()
    # The launcher's path: `delegate` waits on a run it did not start, and returns for a question as
    # `wait` does. Its delegate asks at once and waits up to a minute for an answer.
    fake_harness.takes_its_time(machine, asks=QUESTION)
    with routemark.the_launcher_serving(machine), routemark.in_this_process():
        launched = None
        try:
            before = len(sends.at)
            returned = routemark.delegate_said(machine, repo, wait_up_to="300s")
            sends.held_nothing_up("delegate", before)
            launched = found["launched"] = routemark.run_id_said(returned)
            assert routemark.returned_with_its_run_going(returned) and routemark.questions_asked(machine, launched), (
                "`delegate` with the launcher did not return for the question its delegate asked:\n"
                + returned.stdout + returned.stderr)
            found["delegate"] = sends.seen[before:]
        finally:
            # Whatever was found, the launched run is answered so that it ends inside its test, with the
            # launcher still there to finish its record. The answer's own send is no part of this moment.
            if launched is not None:
                routemark.answer(machine, launched, 1, ANSWER)
                ended = time.monotonic() + WITHIN
                while not routemark.run_record(machine, launched).get("ended") and time.monotonic() < ended:
                    time.sleep(0.1)
    return found


def test_team_4_a_judgement_a_question_an_answer_and_a_task_carried_on_each_start_a_send_that_holds_nothing_up(
        a_machine_with_short_paths, sends_there, monkeypatch):
    """TEAM-1: "A line is sent when a judgement ends, when a command returns for a question, when a
    question is answered and when a task is carried on". Five moments: a command that returns for a
    question is `wait`, and `delegate` on the launcher's path."""
    machine, sends = a_machine_with_short_paths, sends_there
    repo = _ours(machine)
    _the_five_moments(machine, repo, sends, monkeypatch)
    assert sends.started == [], "a send started with no organisation connected"

    def at_a_senders_start():
        """Asked at the moment a sender is started: what the document that sender would carry holds, as
        each waiting line's run and what it waits on, and how many attempts it says have ended."""
        with routemark.in_this_process():
            document = _document(machine)
        return {"waiting": sorted((line["run"], line["waits_on"]) for line in document["waiting"]),
                "ended": len(document["attempts"])}

    def lines_of(run, sent):
        return [waits_on for its_run, waits_on in sent["waiting"] if its_run == run]

    with _connected():
        sends.then = at_a_senders_start  # connecting started a send of its own, before this: not one of the five
        found = _the_five_moments(machine, repo, sends, monkeypatch)
        run, launched = found["run"], found["launched"]
        sent = found["wait"]
        assert len(sent) == 1 and lines_of(run, sent[0]) == ["answer"], (
            f"no send was started when a wait returned for a question, with the question's line to carry: {sent}")
        sent = found["answer"]
        assert len(sent) == 1 and lines_of(run, sent[0]) == [], (
            f"no send was started when the question was answered, once its line was gone: {sent}")
        sent = found["judge"]
        assert len(sent) == 1 and lines_of(run, sent[0]) == ["review"], (
            f"no send was started when the judgement ended, with the judgement's line to carry: {sent}")
        # A task carried on starts two: this moment's, while the attempt that carries it on is still
        # going, and that attempt's own at its end (M4b), by when one more attempt has ended.
        sent = found["carried on"]
        assert len(sent) == 2 and sent[0]["ended"] + 1 == sent[1]["ended"], (
            "no send was started when the task was carried on, while the attempt that carries it on was "
            f"still going: {sent}")
        assert lines_of(run, sent[0]) == [], (
            "the send of a task carried on started before the record of the attempt that carries it on was "
            f"written: the earlier attempt's line was still in the document: {sent}")
        sent = found["delegate"]
        assert len(sent) == 1 and lines_of(launched, sent[0]) == ["answer"], (
            "no send was started when `delegate` returned for a question, with the question's line to "
            f"carry: {sent}")


# --- pending, and sending ------------------------------------------------------------------------------


def _a_service_that_acknowledges(monkeypatch):
    """Where the sender would open its connection, a stand-in that keeps the document and acknowledges
    it as the service does. What was sent, in order."""
    sent = []

    class Upload:
        def __init__(self, key, document):
            assert key == MEMBER_KEY
            self.document = json.loads(json.dumps(document))

        def issue(self):
            sent.append(self.document)

        def finish(self):
            return {"received": True, "created": len(self.document["tasks"]), "changed": 0, "unchanged": 0}

        def close(self):
            pass

    monkeypatch.setattr(orgs, "_Upload", Upload)
    return sent


def test_team_1_a_judgement_makes_no_finished_task_pending_and_a_line_that_goes_is_sent_once(
        machine, sends, monkeypatch):
    repo = _ours(machine)
    sent = _a_service_that_acknowledges(monkeypatch)
    with routemark.in_this_process(), _connected(hold_the_senders_lock=False):
        finished, _ = _judged(machine, repo)
        assert routemark.abandon(machine, finished["run"]).returncode == 0
        orgs.send(ORG)
        assert len(sent) == 1 and orgs.delivery(ORG)["pending"] == 0, "the finished task was not acknowledged"
        before = orgs.fingerprints(_document(machine))[0]

        waiting, found = _judged(machine, repo)  # a judgement ends: one line more, and nothing else
        document = _document(machine)
        assert [line["run"] for line in document["waiting"]] == [waiting["run"]]
        assert orgs.fingerprints(document)[0] == before, (
            "a judgement ending changed a finished task's fingerprint")
        assert orgs.delivery(ORG)["pending"] == 0, "a judgement ending made a finished task read as pending"
        orgs.send(ORG)
        assert len(sent) == 2 and [line["run"] for line in sent[1]["waiting"]] == [waiting["run"]], (
            "a document with a new waiting line was not sent")
        orgs.send(ORG)
        assert len(sent) == 2, "a document whose waiting section had not changed was sent again"

        said, _ = routemark.verdict(machine, waiting["run"], "pass", None, found["tree"])
        assert said.returncode == 0, said.stdout + said.stderr
        orgs.send(ORG)
        assert len(sent) == 3 and sent[2]["waiting"] == [], (
            "a line that went did not make the document pending, so the service's queue keeps it")
        orgs.send(ORG)
        assert len(sent) == 3, "a line that went made the document pending more than once"


# --- the member's own console --------------------------------------------------------------------------


def test_team_15_the_console_says_of_a_waiting_run_the_same_six_facts_the_document_holds(
        machine, sends, monkeypatch):
    """And it says an organisation's queue SHOWS a run only where the service has confirmed that run's
    line as it stands (TEAM-1: what is eligible to send "is not an acknowledgement that the service has
    received it"); a line the service has not confirmed is said as sent and not confirmed."""
    repo = _ours(machine)
    sent = _a_service_that_acknowledges(monkeypatch)
    with _connected(hold_the_senders_lock=False) as hold_the_lock:
        with routemark.in_this_process():  # its senders are stand-ins, and the one below sends to one
            account, _ = _judged(machine, repo, controller=CONTROLLER)
            [line] = _document(machine)["waiting"]
            assert line["run"] == account["run"] and line["person"] == PERSON, line
            before = datetime.now(timezone.utc).isoformat(timespec="seconds")
            orgs.send(ORG)  # the service acknowledges the document that holds the line
            after = datetime.now(timezone.utc).isoformat(timespec="seconds")
            assert [waits["run"] for waits in sent[-1]["waiting"]] == [account["run"]], "the line was not sent"
        hold_the_lock()  # from here a console runs in a process of its own, and so would its senders
        with routemark.console(machine) as running:
            running.let_in()
            shown = routemark.what_the_console_says_the_queues_show(running)
            assert [{fact: said for fact, said in entry.items() if fact != "confirmed"} for entry in shown] == [
                {"organisation": ORG, **line}], (
                f"the console does not say of a waiting run the six facts the document holds for it: {shown}")
            assert before <= shown[0]["confirmed"] <= after, (
                f"the console does not say when the service confirmed the line: {shown}")
            assert routemark.what_the_console_says_is_not_confirmed(running) == []
            # One more run is judged, and nothing is sent: the section as it stands is not the one the
            # service acknowledged, so this machine cannot say what the queue shows of either run.
            later, _ = _judged(machine, repo, controller=CONTROLLER)
            lines = _document(machine)["waiting"]
            assert sorted(waits["run"] for waits in lines) == sorted([account["run"], later["run"]])
            assert routemark.what_the_console_says_the_queues_show(running) == [], (
                "the console says a queue shows a line the service has not confirmed")
            not_confirmed = routemark.what_the_console_says_is_not_confirmed(running)
            assert not_confirmed == [{"organisation": ORG, **waits} for waits in lines], (
                f"the console does not say of a waiting run the six facts the document holds for it: {not_confirmed}")


# --- two guarantees of what is sent, on records written by hand -----------------------------------------
#
# These two are of the document and the sender alone, on a scratch home whose records are written as a
# run leaves them (`test_organisations.local`, where a live connection fails the test and the sender's
# start is a no-op), as M4's guarantee tests are: the state each needs cannot be reached through the
# commands without a process of its own that would start a real sender.


def test_team_1_a_waiting_lines_person_is_the_organisations_own_and_never_another_organisations(local):
    person = {"id": PERSON["id"], "name": PERSON["name"], "claimed": False}
    run, _ = ended_attempt(local, person=person, person_org=ORG, judgement={"tree": "3f" * 20, "judged": AT})
    [line] = summary.document(ORG)["waiting"]
    assert line["run"] == run and line["person"] == person, (
        "the line does not carry the person recorded for its own organisation, so nothing was looked at")
    # The project's own file now names another organisation: its facts are that one's, the person is not.
    its_file = local / ORG / "routemark.toml"
    its_file.write_text(its_file.read_text().replace(f'"{ORG}"', f'"{ANOTHER_ORG}"'))
    assert summary.document(ORG)["waiting"] == []
    [line] = summary.document(ANOTHER_ORG)["waiting"]
    assert line["run"] == run, "the line is not in the other organisation's document, so nothing was looked at"
    assert line["person"] is None, (
        "a person recorded for another organisation is on a waiting line sent to this one")
    assert PERSON["id"] not in json.dumps(summary.document(ANOTHER_ORG))
    [line] = summary.document()["waiting"]
    assert line["person"] == person, "the whole machine's document does not carry the person as recorded"


def test_team_1_a_document_whose_last_line_has_gone_and_holds_nothing_else_is_sent_once_more(local, monkeypatch):
    """A project's first run asks, is answered, and is still going: no task has finished and no attempt
    has ended, so once the line is gone the document holds nothing at all. It goes once more, so that
    the service's queue loses the line (TEAM-1: "it is gone from the document once ... the answer is
    recorded"), and then never again."""
    run, _, its_folder = a_question(local)
    connect_by_hand()
    uploads = fake_upload(monkeypatch)
    orgs.send(ORG)
    assert [[(line["run"], line["waits_on"]) for line in document["waiting"]] for document in uploads] == [
        [(run, "answer")]], "the question's line was not sent, so nothing was looked at"
    (its_folder / "answer.txt").write_text("The newer one.\n")
    orgs.send(ORG)
    assert len(uploads) == 2, (
        "a document whose last waiting line had gone, and which holds nothing else, was not sent once more: "
        "the service's queue keeps the line")
    assert (uploads[1]["tasks"], uploads[1]["attempts"], uploads[1]["waiting"]) == ([], [], [])
    orgs.send(ORG)
    assert len(uploads) == 2, "a document that holds nothing was sent again with nothing changed"
