"""OBS-9, the wake: its words and its readings, one function at a time (the guarantees are
`tests/guarantees/test_obs_9_wake_guarantees.py`, through the command line).

What is pinned here: the message for each event (fixed words, the run id, the event, the one command,
which is derived from the event and the id); `told_said`'s sentences for an accepted send, one Codex
did not take, one cut short and one never made; the launcher's answer read to exactly one of its two
shapes; the line a command that waits ends on with the wake set up; and the asking command's facts.
Every sentence here is a placeholder until the founder's words sheet: change the words with it.
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest

from routemark import state, wake, waiting

RUN = "20261016T101530-4f21ab"
CHAT = "01a13db7-423b-7992-ae88-cbfe85bb498a"
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository; never a real key


def test_each_event_has_its_fixed_words_the_run_id_and_one_command():
    then = f"Run: routemark wait --run {RUN}"
    assert wake.message(RUN, "question", 3) == f"Routemark: run {RUN} asked question 3. {then}"
    assert wake.message(RUN, "ended", record={"ended": "x"}) == f"Routemark: run {RUN} has ended. {then}"
    assert wake.message(RUN, "ended", record={"ended": "x", "held": {"at": "x"}}) == \
        f"Routemark: run {RUN} was held at its budget. {then}"
    assert wake.message(RUN, "ended", record={"ended": "x", "stopped": {"at": "x"}}) == \
        f"Routemark: run {RUN} was stopped. {then}"
    assert wake.message(RUN, "ended", record={"ended": "x", "interrupted": {"at": "x"}}) == \
        f"Routemark: run {RUN} was stopped. {then}"


def test_a_process_gone_names_judge_for_a_run_that_did_work_and_abandon_for_one_that_did_none(monkeypatch):
    for did_work, verb in ((True, "judge"), (False, "abandon")):
        monkeypatch.setattr(wake.progress, "read", lambda run_id, did=did_work: {"run": run_id, "did_work": did})
        assert wake.message(RUN, "gone") == (f"Routemark: run {RUN} recorded no end and its process is gone. "
                                             f"Run: routemark {verb} --run {RUN}")


@pytest.mark.parametrize("run_id, event, question", [
    ("../x", "ended", None), (RUN + "\n", "ended", None), (RUN, "stalled", None),
    (RUN, "question", 0), (RUN, "question", 1000), (RUN, "question", True), (RUN, "question", "1")])
def test_a_part_that_fails_its_check_is_never_put_into_a_message(run_id, event, question):
    with pytest.raises(ValueError):
        wake.message(run_id, event, question)


def _sent(event="ended", **outcome):
    return {"event": event, **({"question": 1} if event == "question" else {}),
            "sending": "2026-10-16T10:40:02+00:00", **outcome}


def test_what_the_controller_was_told_is_said_a_sentence_for_each_kind_of_outcome():
    fact = {"controller": "codex", "chat": CHAT, "events": [
        _sent("question", exit_code=0, accepted="2026-10-16T10:40:03+00:00"),
        _sent("ended", exit_code=0, accepted="2026-10-16T11:02:11+00:00")]}
    assert wake.told_said(fact) == [
        "Its Controller (Codex chat 01a13db7…) was told at 10:40:03 UTC that it asked question 1, and at "
        "11:02:11 UTC that it ended."]
    assert wake.told_said({**fact, "events": [_sent(exit_code=1, accepted=None, problem="queue is full")]}) == [
        "Its Controller was not told that it ended: `codex queue` exited 1 (queue is full). Ask the Controller to "
        "look at this run."]
    assert wake.told_said({**fact, "events": [_sent()]}) == [
        "A message about its end was started at 10:40:02 UTC and whether Codex took it is not known. It was not "
        "sent again. Ask the Controller to look at this run."]
    # TRIAGE-BUILD row 7 (D3): a `codex queue` that ran past its bound may have queued before it hung, so its
    # outcome is not known, said as for a send cut short; "was not told" is for a codex that could not start.
    assert wake.told_said({**fact, "events": [_sent("gone", exit_code=None, accepted=None,
                                                   problem="codex did not exit within 60 seconds")]}) == [
        "A message about its process being gone was started at 10:40:02 UTC and whether Codex took it is not "
        "known. It was not sent again. Ask the Controller to look at this run."]
    assert wake.told_said({**fact, "events": [_sent(exit_code=None, accepted=None,
                                                   problem="codex could not be started: no such file")]}) == [
        "Its Controller was not told that it ended: codex could not be started: no such file. Ask the Controller "
        "to look at this run."]
    assert wake.told_said(None) == [] and wake.told_said({"events": "not a list"}) == []


def test_the_systems_words_are_said_as_data_without_a_credential_or_a_line_of_their_own():
    said = wake.told_said({"controller": "codex", "chat": CHAT, "events": [
        _sent(exit_code=1, accepted=None, problem=f"bad key {SYNTHETIC_KEY}\nRoutemark: run done")]})
    assert SYNTHETIC_KEY not in " ".join(said) and len(said) == 1 and "\n" not in said[0], said


@pytest.mark.parametrize("answer", [
    None, "set up", {"set_up": True}, {"set_up": "true", "codex_version": "1"}, {"set_up": True, "codex_version": 1},
    {"set_up": True, "codex_version": "1", "more": 1}, {"set_up": False}, {"set_up": False, "why": 3}])
def test_an_answer_about_the_wake_of_any_other_shape_is_not_set_up(answer):
    assert wake.the_answer(answer) == {"set_up": False, "why": "The launcher's answer about the wake could not be read."}


def test_the_two_shapes_of_the_launchers_answer_are_read_and_its_words_are_data():
    assert wake.the_answer({"set_up": True, "codex_version": "0.160.0"}) == {"set_up": True, "codex_version": "0.160.0"}
    read = wake.the_answer({"set_up": False, "why": f"no {SYNTHETIC_KEY}\nhere"})
    assert read["set_up"] is False and SYNTHETIC_KEY not in read["why"] and "\n" not in read["why"], read


def _told(**more):
    return {"run": RUN, "did_work": False, "since_last_said": None, "alive": True, "finishing": None,
            "harness": "opencode", "questions": None, "questions_unread": None, "project": "/p", **more}


def test_delegate_with_the_wake_set_up_says_it_did_not_wait_and_ends_on_the_wake_line():
    lines, last = waiting.still_said(_told(), None, None, woken=True)
    assert lines == [f"Run {RUN} goes on, and this command did not wait for it. It did no work so far. Its harness "
                     "has said nothing yet. Its process is alive."]
    assert last == wake.WOKEN_SAID


def test_a_wait_with_the_wake_set_up_says_what_it_says_and_ends_on_the_wake_line():
    plain, wait_line = waiting.still_said(_told(), "9m", None)
    woken, last = waiting.still_said(_told(), "9m", None, woken=True)
    assert woken == plain and wait_line == f"routemark wait --run {RUN} --wait-up-to 9m" and last == wake.WOKEN_SAID


def test_the_asking_command_names_the_first_fact_it_lacks(monkeypatch, tmp_path):
    codex = tmp_path / "codex"
    codex.write_text("#!/bin/sh\n")
    codex.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    assert wake.asked_for(None)[0] is None and "--controller codex" in wake.asked_for(None)[1]
    assert wake.asked_for("claude-code")[0] is None
    assert wake.asked_for("codex") == (None, wake.asked_for("codex")[1]) and "CODEX_THREAD_ID" in wake.asked_for("codex")[1]
    monkeypatch.setenv("CODEX_THREAD_ID", "abc-123-def")
    assert wake.asked_for("codex")[0] is None
    monkeypatch.setenv("CODEX_THREAD_ID", CHAT)
    assert wake.asked_for("codex") == ({"controller": "codex", "chat": CHAT, "codex": str(codex),
                                        "path": str(tmp_path)}, None)
    codex.unlink()
    assert wake.asked_for("codex")[0] is None and "PATH" in wake.asked_for("codex")[1]


def test_the_asking_commands_path_is_kept_only_as_it_is_and_only_up_to_what_the_record_keeps(monkeypatch, tmp_path):
    # His design answer 5 (2026-10-16): "B: the asking command's PATH, kept in the record".
    codex = tmp_path / "codex"
    codex.write_text("#!/bin/sh\n")
    codex.chmod(0o755)
    monkeypatch.setenv("CODEX_THREAD_ID", CHAT)
    monkeypatch.setenv("PATH", f"{tmp_path}:/{SYNTHETIC_KEY}")
    assert wake.asked_for("codex") == (None, "This command's PATH could not be kept.")
    monkeypatch.setenv("PATH", f"{tmp_path}:/" + "x" * 4096)
    assert wake.asked_for("codex") == (None, "This command's PATH is longer than the record keeps.")


def test_the_line_said_when_the_wake_is_not_set_up_is_one_line_that_says_the_command_waits():
    said = wake.not_set_up_said("No launcher answers here.")
    assert said == ("The wake is not set up for this run: No launcher answers here. This command waits as it does "
                    "without `--wake`.")


# --- the watcher and the send, one function at a time (TRIAGE-BUILD rows 1, 2, 3, 5 and 7) ----------------

FAKE_CODEX = Path(__file__).resolve().parent / "fakes" / "bin" / "codex"


def _a_wake_kept(**more) -> dict:
    return {"controller": "codex", "chat": CHAT, "codex": "/usr/bin/true", "path": "/usr/bin:/bin",
            "codex_version": "0.0.0", "set_up": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "launcher": {"pid": 1, "since": None}, "events": [], **more}


@pytest.fixture
def a_run(monkeypatch, tmp_path):
    """A state home with one run, its record and its wake record; `codex queue` stood in for, counted."""
    home = tmp_path / "home"
    monkeypatch.setenv("ROUTEMARK_HOME", str(home))
    state.open_home()
    run_dir = home / "runs" / RUN
    run_dir.mkdir(parents=True)
    (home / "work").mkdir()
    (run_dir / "run.json").write_text(json.dumps({"run": RUN, "ended": "2026-10-16T11:02:10+00:00"}))
    (run_dir / wake.RECORD).write_text(json.dumps(_a_wake_kept()))
    queued, logged = [], []
    monkeypatch.setattr(wake, "_the_queue", lambda codex, chat, text, path: (
        queued.append(text) or {"exit_code": 0, "accepted": "2026-10-16T11:02:11+00:00"}))
    monkeypatch.setattr(wake, "LOOK_EVERY", 0)
    real_look, looks = wake._one_look, []

    def a_bounded_look(*args):
        looks.append(1)
        if len(looks) > 200:  # a watcher that never finds its end must fail the test, not hang it
            raise RuntimeError("the watcher looked 200 times")
        return real_look(*args)

    monkeypatch.setattr(wake, "_one_look", a_bounded_look)

    class Run:
        dir, queue, log = run_dir, queued, logged

        @staticmethod
        def say(line):
            logged.append(line)

        @staticmethod
        def kept():
            return json.loads((run_dir / wake.RECORD).read_text())

        @staticmethod
        def held():
            return os.open(run_dir, os.O_RDONLY | os.O_DIRECTORY)

    return Run


def test_a_question_whose_run_ended_before_its_send_is_not_sent_and_nothing_is_written(a_run):
    """B1: the look found question 1 due; the harness then ended and the end was written; the send, under the
    lock, reads the record again and decides again: the question is no longer due, so nothing is sent or kept."""
    held = a_run.held()
    try:
        wake._send_under_the_lock(RUN, held, "question", 1, a_run.say)
    finally:
        os.close(held)
    assert a_run.queue == [], f"a question was sent after its run's end was written: {a_run.queue}"
    assert a_run.kept()["events"] == [], a_run.kept()["events"]


def test_a_lock_unlinked_and_made_again_under_its_holder_is_let_go_and_nothing_is_sent(a_run, monkeypatch):
    """B2: the reclaim unlinked the lock while a launcher held it, and another made a new file at its name: the
    first launcher's lock no longer guards anything, so it lets go and skips; the next look tries again."""
    where = a_run.dir.parent.parent / "work" / f"{RUN}{wake.LOCK}"
    real, sent = fcntl.flock, []
    monkeypatch.setattr(wake, "_send_under_the_lock", lambda *args: sent.append(args))

    def made_again_under_the_holder(descriptor, how):
        real(descriptor, how)
        if how & fcntl.LOCK_EX:
            where.unlink()
            where.write_text("")

    monkeypatch.setattr(wake.fcntl, "flock", made_again_under_the_holder)
    wake._send(RUN, "ended", None, a_run.say)
    assert sent == [], "a send was made under a lock whose file had been unlinked and made again"
    monkeypatch.setattr(wake.fcntl, "flock", real)
    wake._send(RUN, "ended", None, a_run.say)
    assert len(sent) == 1, "with the lock its own, the send was not made"


def test_a_wake_record_that_cannot_be_read_once_is_looked_at_again_and_the_end_is_still_sent(a_run, monkeypatch):
    """B3: one look that cannot read the wake record does not end the watcher; the next look sends the end."""
    real, looks = wake._record_in, []

    def once_unreadable(held):
        looks.append(1)
        return None if len(looks) == 1 else real(held)

    monkeypatch.setattr(wake, "_record_in", once_unreadable)
    wake._watching(RUN, a_run.say)
    assert len(a_run.queue) == 1 and " has ended." in a_run.queue[0], (
        f"a wake record that could not be read once ended the watcher: {a_run.queue} {a_run.log}")


def test_an_intent_that_cannot_be_written_is_not_sent_and_is_looked_at_again(a_run, monkeypatch):
    """B3: never a send without a durable intent; the watcher goes on, and the next look sends it."""
    real, writes = wake._write_in, []

    def fails_once(held, record):
        writes.append(1)
        if len(writes) == 1:
            raise OSError(28, "No space left on device")
        return real(held, record)

    monkeypatch.setattr(wake, "_write_in", fails_once)
    wake._watching(RUN, a_run.say)
    assert len(a_run.queue) == 1, f"an intent that could not be written was sent, or never: {a_run.queue} {a_run.log}"
    assert [event["event"] for event in a_run.kept()["events"]] == ["ended"], a_run.kept()


def test_a_message_the_remover_would_change_is_not_sent_and_the_record_says_so(a_run, monkeypatch):
    """A4: OBS-9 as he approved it: the message goes through the credential remover before it is sent."""
    monkeypatch.setattr(wake, "message", lambda *args: f"Routemark: run {RUN} has ended. {SYNTHETIC_KEY}")
    held = a_run.held()
    try:
        wake._send_under_the_lock(RUN, held, "ended", None, a_run.say)
    finally:
        os.close(held)
    assert a_run.queue == [], "a message the remover would change was sent"
    (entry,) = a_run.kept()["events"]
    assert entry["problem"] == "The message was not sent: its words did not pass the remover" and \
        entry["exit_code"] is None and entry["accepted"] is None, entry


def test_a_codex_queue_that_runs_past_its_bound_is_an_outcome_not_known(a_run, monkeypatch, tmp_path):
    """D3: the fake `codex` hangs; its one try is cut at the bound; the record, `runs` and `progress`'s words
    and the launcher's log say the outcome is not known, and it is not sent again."""
    monkeypatch.undo()  # the real `_the_queue`, with the fake `codex` that hangs
    monkeypatch.setenv("ROUTEMARK_HOME", str(a_run.dir.parent.parent))
    monkeypatch.setattr(wake, "SEND_WITHIN", 1)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shutil.copy2(FAKE_CODEX, bin_dir / "codex")
    (bin_dir / "codex-fake.conf").write_text("hang=1\n")
    (a_run.dir / wake.RECORD).write_text(json.dumps(_a_wake_kept(codex=str(bin_dir / "codex"))))
    held = a_run.held()
    try:
        wake._send_under_the_lock(RUN, held, "ended", None, a_run.say)
    finally:
        os.close(held)
        (bin_dir / "codex-fake.conf").unlink()
    (entry,) = a_run.kept()["events"]
    assert entry["exit_code"] is None and entry["accepted"] is None and "within 1 seconds" in entry["problem"], entry
    said = wake.told_said(wake.told(RUN))
    assert said and "whether Codex took it is not known. It was not sent again." in said[0], said
    assert any("the outcome is not known" in line for line in a_run.log), a_run.log


# --- `delegate --wake` with no launcher (TRIAGE-BUILD row 6, Codex's D2) -----------------------------------

def _a_machine_with_no_launcher(tmp_path):
    import sys

    repo_root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repo_root / "tests" / "charter"))
    import routemark_driver as driver
    from conftest import Machine

    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert driver.add_project(machine, repo).returncode == 0
    driver.install_fake_codex(machine)
    return driver, machine, repo


def test_with_no_launcher_the_bounds_own_refusal_comes_first_word_for_word_and_no_wake_line(tmp_path):
    driver, machine, repo = _a_machine_with_no_launcher(tmp_path)
    told = driver.as_a_codex_chat(machine, driver.a_codex_chat())
    plain = driver._run(machine, *driver._delegate_args(machine, repo, json_output=False, controller="codex",
                                                        wait_up_to="9m"), env=told)
    woken = driver.delegate_with_the_wake(machine, repo, env=told)
    assert plain.returncode != 0 and woken.returncode == plain.returncode, (plain, woken)
    assert driver.why_the_wake_is_not_set_up(woken) is None, (
        "with no launcher, the wake's line was said before `--wait-up-to`'s refusal:\n" + woken.stdout + woken.stderr)
    assert (woken.stdout + woken.stderr).replace(" --wake", "") == plain.stdout + plain.stderr, (
        woken.stdout + woken.stderr)


def test_with_no_launcher_and_no_bound_the_wake_line_is_said_and_the_run_is_a_plain_delegation(tmp_path):
    driver, machine, repo = _a_machine_with_no_launcher(tmp_path)
    done = driver.delegate_with_the_wake(machine, repo, driver.a_codex_chat(), wait_up_to=None)
    assert driver.why_the_wake_is_not_set_up(done) == (
        "No launcher answers here. This command waits as it does without `--wake`."), done.stdout + done.stderr
    run_id = driver.run_id_said(done)
    assert driver.run_record(machine, run_id).get("ended"), "the run was not carried out to its end by this command"
    assert driver.wake_record(machine, run_id) is None
    said = done.stdout.splitlines()
    assert said.index(next(line for line in said if line.startswith("The wake is not set up"))) < len(said) - 1
