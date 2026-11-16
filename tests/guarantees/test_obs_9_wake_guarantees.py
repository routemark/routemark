"""OBS-9, the wake (ROU-169): one message into the Codex Controller's chat for each event, never two.

The founder's answers of 2026-10-16, in his words. Answer 3: "a delegate's question, and the run's end
of any kind (finished, held at its budget, stopped by hand, or its process gone, by the one liveness
rule). One message per event, never two. Not a stall notice." Answer 4: "Routemark's own fixed words,
the run id, which event it was, and the one routemark command to run next; the Controller reads the
question, the judgement or the end through that command. Never a delegate's words. Its own guarantee
test and mutation row." Answer 5: "A new file per run: beside each run, written only by the launcher:
the chat it is bound to, and each event's send and acceptance times." Answer 6: "Fall back, never
resend: before the Controller ends its turn Routemark confirms the wake is set up; if not (no
launcher, an unknown host, Codex refused), it says why in one line and the Controller holds the
nine-minute wait as today. After that an uncertain send is never repeated: `runs`, `progress` and the
console say the run ended and its Controller was not told, and the user asks it to check." And his
"A: one, the end's" of the same day: a question asked just before the harness ended gets no message of
its own; the end's message names the command that prints it.

The fourteen tests are section 12 of `docs/reviews/wake-round-2026-10-16/DESIGN.md`, as revised after
Codex's review. Each is run with its mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.

Written with its module, in `tests/guarantees/` until the founder accepts it. It drives Routemark the
way a user does -- through its command line, on a pretend machine, against the fake harness, the fake
`codex` and a launcher served by hand -- and nothing here spells a flag, a sentence Routemark prints, an
environment variable or a path inside the state home: that is `tests/support/routemark_driver.py`'s.
Where a test must stop a launcher before a moment and serve it again after, it does: the launcher's
child belongs to its run and goes on without it, which is what makes the moment certain.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import fake_harness  # noqa: E402
import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402
from scratch import SHORT  # noqa: E402

WITHIN = 60  # a bound on waiting that asserts nothing about speed (CLAUDE.md)
# Long enough for a launcher that watches once a second to have looked several times.
SEVERAL_LOOKS = 3
LONG = "30s"  # half of what the driver lets one command take: a wait that runs to it fails here, not there
QUESTION = "Which of the two tables should the importer write to?"
MARKER = "MARKER-7f3a-the-delegates-own-words"
# A provider key's own shape, built here so no literal sits in the repository; never a real key.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2
SAYS_ON_STDERR = f"codex could not reach the chat, using key {SYNTHETIC_KEY}"


@pytest.fixture
def machine():
    """A pretend machine, the charter tests' own kind, with paths short enough for the launcher's unix socket
    (a socket's path holds 104 bytes, and pytest's own temporary directories pass that: `scratch.SHORT`)."""
    (SHORT / "rm-wake").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="t", dir=SHORT / "rm-wake"))
    made = Machine(root)
    try:
        yield made
    finally:
        routemark.nothing_of_the_fakes_goes_on(made)
        shutil.rmtree(root, ignore_errors=True)


def _until(condition, why: str, within: float = WITHIN):
    ended = time.monotonic() + within
    while not condition() and time.monotonic() < ended:
        time.sleep(0.1)
    assert condition(), why


def _a_project_whose_run_is_held_going(machine, **codex):
    """A project, the fake harness held running while `hold` is there, and the fake `codex` told how to answer."""
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    hold = machine.tmp / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    fake_harness.takes_its_time(machine, while_this_is_there=hold)
    routemark.install_fake_codex(machine, **codex)
    return repo, hold


def _delegated_with_the_wake(machine, repo, chat) -> str:
    done = routemark.delegate_with_the_wake(machine, repo, chat)
    assert routemark.returned_with_the_wake_set_up(done), (
        "`delegate --wake` did not return with the wake set up:\n" + done.stdout + done.stderr)
    return routemark.run_id_said(done)


def _messages(machine, run_id) -> list[tuple[str, str]]:
    return [(chat, text) for chat, text in routemark.what_codex_was_asked_to_queue(machine)
            if routemark.which_event_a_message_is_about(text, run_id) is not None]


def _kinds(machine, run_id) -> list[str]:
    return [routemark.which_event_a_message_is_about(text, run_id) for _, text in _messages(machine, run_id)]


def _ends(machine, run_id) -> list[str]:
    return [kind for kind in _kinds(machine, run_id) if kind in ("ended", "held", "stopped", "gone")]


def _let_it_end(machine, run_id, hold):
    hold.unlink(missing_ok=True)
    _until(lambda: routemark.run_record(machine, run_id).get("ended"), f"run {run_id} never ended")


def test_obs_9_a_message_carries_fixed_words_and_the_run_id_and_never_the_delegates_own(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    chat = routemark.a_codex_chat()
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, chat)
        try:
            routemark.a_question_from_its_delegate(machine, run_id, f"{MARKER} {QUESTION}")
            _until(lambda: _messages(machine, run_id), "no message was sent when the delegate asked")
            time.sleep(SEVERAL_LOOKS)
            sent = _messages(machine, run_id)
            assert len(sent) == 1, f"one question was sent as {len(sent)} messages: {sent}"
            to, text = sent[0]
            assert to == chat, f"the message went to {to!r}, not the chat that asked ({chat!r})"
            assert routemark.which_event_a_message_is_about(text, run_id) == "question", text
            assert routemark.the_command_a_message_names(text) == f"routemark wait --run {run_id}", text
            assert MARKER not in text, f"the delegate's own words were in the message: {text!r}"
        finally:
            _let_it_end(machine, run_id, hold)


def test_obs_9_a_send_whose_outcome_is_not_known_is_never_sent_again(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine, hangs=True)
    with routemark.the_launcher_serving(machine) as agent:
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        _let_it_end(machine, run_id, hold)
        _until(lambda: _ends(machine, run_id), "the run ended and no send of its end was started")
        agent.kill()  # in the middle of the send: whether Codex took it is never learned
        agent.wait(timeout=WITHIN)
    routemark.codex_lets_go(machine)
    with routemark.the_launcher_serving(machine):
        routemark.until_the_wake_sweep_has_looked(machine, times=2)
        time.sleep(SEVERAL_LOOKS)
        assert len(_ends(machine, run_id)) == 1, (
            f"the end was sent again by the launcher served after the first died mid-send: {_messages(machine, run_id)}")
    kept = routemark.what_the_wake_record_says_of_the_end(machine, run_id)
    assert kept is not None and kept.get("sending") and "exit_code" not in kept, (
        f"the record of the end's send does not say it was started and never finished: {kept}")
    said = routemark.progress_said(machine, run_id).stdout
    assert routemark.said_it_is_not_known_whether_it_was_told(said), f"progress did not say so:\n{said}"
    assert routemark.said_it_is_not_known_whether_it_was_told(routemark.what_runs_says_of_its_controller(
        machine, run_id)), "runs did not say so"


def test_obs_9_delegate_with_the_wake_returns_at_once_and_the_end_is_sent_afterwards(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        done = routemark.delegate_with_the_wake(machine, repo, routemark.a_codex_chat(), wait_up_to="9m")
        run_id = routemark.run_id_said(done)
        try:
            assert routemark.returned_with_the_wake_set_up(done), (
                "`delegate --wake` did not return with the run going, on the wake's line:\n" + done.stdout + done.stderr)
            assert not routemark.ended_on_a_wait_line(done, run_id), done.stdout
            assert routemark.run_record(machine, run_id).get("ended") is None, "the run was over before it returned"
            assert routemark.wake_record(machine, run_id) is not None, (
                "the wake record was not on disk when `delegate --wake` returned")
            assert routemark.how_many_launchers_watch(machine, run_id) >= 1, (
                "no watcher was started before `delegate --wake` returned")
        finally:
            _let_it_end(machine, run_id, hold)
        _until(lambda: _ends(machine, run_id), "the run ended and no message about its end was sent")


def test_obs_9_with_no_chat_or_one_that_is_not_a_chat_the_wake_says_why_and_the_command_waits(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    runs = []
    with routemark.the_launcher_serving(machine):
        try:
            for chat, what in ((routemark.not_a_codex_chat(), "a chat id that is not one"),
                               (None, "no chat at all")):
                done = routemark.delegate_with_the_wake(machine, repo, chat, wait_up_to="2s")
                run_id = routemark.run_id_said(done)
                runs.append(run_id)
                assert routemark.why_the_wake_is_not_set_up(done), (
                    f"the wake was set up for a command told {what}:\n" + done.stdout + done.stderr)
                assert routemark.returned_with_its_run_going(done) and routemark.ended_on_a_wait_line(done, run_id), (
                    f"told {what}, `delegate --wake` did not wait to its bound as it does without the flag:\n"
                    + done.stdout + done.stderr)
                assert routemark.wake_record(machine, run_id) is None, f"a wake record was kept for {what}"
        finally:
            for run_id in runs:
                _let_it_end(machine, run_id, hold)


def test_obs_9_a_launcher_served_again_watches_a_run_it_did_not_set_up_and_sends_its_end_once(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
    with routemark.the_launcher_serving(machine):  # stopped cleanly while the run goes, and served again
        routemark.until_the_wake_sweep_has_looked(machine, times=2)
        _let_it_end(machine, run_id, hold)
        _until(lambda: _ends(machine, run_id), "the run ended and the launcher served again sent nothing about it")
        time.sleep(SEVERAL_LOOKS)
        assert len(_ends(machine, run_id)) == 1, _messages(machine, run_id)


def test_obs_9_a_send_codex_did_not_take_is_tried_once_and_said_as_not_told(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine, queue_exits=1)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        _let_it_end(machine, run_id, hold)
        _until(lambda: "exit_code" in (routemark.what_the_wake_record_says_of_the_end(machine, run_id) or {}),
               "the end's send never finished")
        time.sleep(SEVERAL_LOOKS)
        assert len(_ends(machine, run_id)) == 1, (
            f"a send that was not accepted was tried again: {_messages(machine, run_id)}")
    said = routemark.progress_said(machine, run_id).stdout
    assert routemark.said_its_controller_was_not_told(said, 1), f"progress did not say it:\n{said}"
    assert routemark.said_its_controller_was_not_told(routemark.what_runs_says_of_its_controller(machine, run_id), 1), \
        "runs did not say it"


def test_obs_9_what_codex_says_on_its_error_stream_reaches_no_output_log_or_record_with_a_credential(machine):
    # Set-up: a `codex --version` that fails, and says a credential on stderr.
    repo, hold = _a_project_whose_run_is_held_going(machine, version_exits=1, says_on_stderr=SAYS_ON_STDERR)
    runs = []
    with routemark.the_launcher_serving(machine):
        try:
            done = routemark.delegate_with_the_wake(machine, repo, routemark.a_codex_chat(), wait_up_to="2s")
            runs.append(routemark.run_id_said(done))
            assert routemark.why_the_wake_is_not_set_up(done), done.stdout + done.stderr
            assert SYNTHETIC_KEY not in done.stdout + done.stderr, (
                "the credential codex said at its version reached what `delegate` printed")
            # A send: a `codex queue` that fails, and says the same on stderr.
            routemark.install_fake_codex(machine, queue_exits=1, says_on_stderr=SAYS_ON_STDERR)
            run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
            runs.append(run_id)
            _let_it_end(machine, run_id, hold)
            _until(lambda: "exit_code" in (routemark.what_the_wake_record_says_of_the_end(machine, run_id) or {}),
                   "the end's send never finished")
            kept = routemark.where_the_wake_is_kept(machine, run_id).read_text()
            assert "could not reach the chat" in kept, f"the record kept nothing of what codex said: {kept}"
            assert SYNTHETIC_KEY not in kept, "the credential codex said at its send was kept in the wake record"
            assert SYNTHETIC_KEY not in routemark.progress_said(machine, run_id).stdout
            assert SYNTHETIC_KEY not in routemark.what_runs_says_of_its_controller(machine, run_id)
            # A `codex` that cannot start (an OSError, TRIAGE-BUILD row 10): what the system says is kept and said
            # as data, and the Controller was not told. Its words are the error's and the `codex` path; that path
            # is on a PATH kept only as the remover leaves it (his design answer 5), so no credential reaches them.
            hold.write_text("while this is here the harness keeps running\n")
            routemark.install_fake_codex(machine)
            routemark.install_a_fake_codex_that_will_not_start(machine)
            chat = routemark.a_codex_chat()
            done = routemark.delegate_with_the_wake(machine, repo, chat,
                                                    env=routemark.as_a_codex_chat_finding_that_codex_first(machine, chat))
            assert routemark.returned_with_the_wake_set_up(done), done.stdout + done.stderr
            unstartable = routemark.run_id_said(done)
            runs.append(unstartable)
            routemark.that_codex_can_no_longer_start(machine)
            _let_it_end(machine, unstartable, hold)
            _until(lambda: "exit_code" in (routemark.what_the_wake_record_says_of_the_end(machine, unstartable) or {}),
                   "the end's send never finished")
            problem = routemark.what_the_wake_record_says_of_the_end(machine, unstartable).get("problem") or ""
            assert "could not be started" in problem, f"the record kept nothing of what the system said: {problem!r}"
            assert SYNTHETIC_KEY not in problem
            assert routemark.said_its_controller_was_not_told_as_it_could_not_start(
                routemark.what_runs_says_of_its_controller(machine, unstartable)), "runs did not say it"
        finally:
            for one in runs:
                _let_it_end(machine, one, hold)
    assert SYNTHETIC_KEY not in routemark.what_the_launcher_logged(machine), "the credential reached the launcher's log"


def test_obs_9_a_link_or_a_record_of_another_shape_where_the_wake_record_goes_is_no_wake_record(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    outside = machine.tmp / "outside-the-home" / "wake.json"
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        try:
            routemark.a_wake_record_that_is_a_link(machine, run_id, outside)
            planted = outside.read_text()
            _, told = routemark.progress(machine, run_id)
            assert told is not None and told.get("controller_told") is None, (
                f"a link where the wake record goes was read through by progress: {told and told.get('controller_told')}")
            waited = routemark.wait_said(machine, run_id, "1s")
            assert routemark.ended_on_a_wait_line(waited, run_id), (
                "a link where the wake record goes was read through by wait, which ended on the wake's line:\n"
                + waited.stdout)
            _let_it_end(machine, run_id, hold)
            time.sleep(SEVERAL_LOOKS)
            assert not _messages(machine, run_id), "the launcher read its ledger through a link and sent on it"
            assert outside.read_text() == planted, "the launcher wrote through the link, into a file outside the home"
            routemark.a_wake_record_of_another_shape(machine, run_id)
            _, told = routemark.progress(machine, run_id)
            assert told is not None and told.get("controller_told") is None, (
                f"a wake record of another shape was believed by progress: {told and told.get('controller_told')}")
        finally:
            _let_it_end(machine, run_id, hold)


def test_obs_9_the_wait_a_question_message_names_ends_on_the_wake_line(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        try:
            routemark.a_question_from_its_delegate(machine, run_id, QUESTION)
            _until(lambda: "question" in _kinds(machine, run_id), "no message was sent when the delegate asked")
            waited = routemark.wait_said(machine, run_id, LONG)
            assert routemark.returned_for_a_question(waited) and QUESTION in waited.stdout, (
                "the wait the message names did not print the question:\n" + waited.stdout + waited.stderr)
            assert routemark.returned_with_the_wake_set_up(waited), (
                "the wait the message names ended on a wait line, not the wake's:\n" + waited.stdout)
        finally:
            _let_it_end(machine, run_id, hold)


def test_obs_9_once_its_end_was_sent_runs_and_the_console_say_what_its_controller_was_told(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        _let_it_end(machine, run_id, hold)
        _until(lambda: (routemark.what_the_wake_record_says_of_the_end(machine, run_id) or {}).get("accepted"),
               "the end's message was never accepted")
    assert routemark.said_its_controller_was_told(routemark.what_runs_says_of_its_controller(machine, run_id)), (
        "runs said nothing of what its Controller was told once the run was over")
    with routemark.console(machine) as console:
        console.let_in()
        attention = console.document("/api/attention")
    assert routemark.said_its_controller_was_told(routemark.what_a_document_says_of_its_controller(attention, run_id)), (
        "the console's document said nothing of what its Controller was told once the run was over")


def test_obs_9_a_launcher_answer_about_the_wake_of_another_shape_is_not_believed(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    runs = []
    answer = {"set_up": True, "codex_version": "0.0.0", "and": "something more"}
    with routemark.the_launcher_serving(machine), routemark.in_this_process(), \
            routemark.a_launcher_whose_wake_answer_is(answer):
        try:
            done = routemark.delegate_with_the_wake(machine, repo, routemark.a_codex_chat(), wait_up_to="2s")
            runs.append(routemark.run_id_said(done))
            assert routemark.why_the_wake_is_not_set_up(done), (
                "an answer about the wake of another shape was believed:\n" + done.stdout + done.stderr)
            assert routemark.returned_with_its_run_going(done) and routemark.ended_on_a_wait_line(done, runs[0]), (
                done.stdout + done.stderr)
        finally:
            for run_id in runs:
                _let_it_end(machine, run_id, hold)


def test_obs_9_a_question_the_controllers_own_wait_printed_still_gets_its_one_message(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
    try:
        routemark.a_question_from_its_delegate(machine, run_id, QUESTION)
        printed = routemark.wait_said(machine, run_id, LONG)  # the Controller's own wait, while no launcher looks
        assert routemark.returned_for_a_question(printed), printed.stdout + printed.stderr
        with routemark.the_launcher_serving(machine):
            routemark.until_the_wake_sweep_has_looked(machine, times=2)
            _until(lambda: "question" in _kinds(machine, run_id),
                   "a question the Controller's own wait had printed got no message")
            _let_it_end(machine, run_id, hold)
    finally:
        hold.unlink(missing_ok=True)


def test_obs_9_two_launchers_serving_one_home_send_one_message_for_the_end(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        try:
            with routemark.the_launcher_serving(machine):  # a second, beside the first
                routemark.until_a_launcher_watches(machine, run_id, times=2)
                with routemark.holding_the_wake_send(machine, run_id):  # as one of them holds it while it sends
                    _let_it_end(machine, run_id, hold)
                    time.sleep(SEVERAL_LOOKS)
                    assert not _messages(machine, run_id), (
                        f"a message was sent while another launcher held the run's send: {_messages(machine, run_id)}")
                _until(lambda: _ends(machine, run_id), "no message about the end was sent once the send was let go")
                time.sleep(SEVERAL_LOOKS)
                assert len(_ends(machine, run_id)) == 1, (
                    f"two launchers serving one home sent the end {len(_ends(machine, run_id))} times")
        finally:
            _let_it_end(machine, run_id, hold)


def test_obs_9_a_question_asked_as_the_harness_ended_is_carried_by_the_ends_one_message(machine):
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
    routemark.a_question_from_its_delegate(machine, run_id, QUESTION)  # while no launcher looks
    _let_it_end(machine, run_id, hold)  # and the harness ends with it unanswered
    with routemark.the_launcher_serving(machine):
        routemark.until_the_wake_sweep_has_looked(machine, times=2)
        _until(lambda: _ends(machine, run_id), "the run ended and no message about its end was sent")
        time.sleep(SEVERAL_LOOKS)
        assert _kinds(machine, run_id) == ["ended"], (
            f"a question asked before the harness ended was sent beside the end's message: {_messages(machine, run_id)}")
    (_, text), = _messages(machine, run_id)
    assert routemark.the_command_a_message_names(text) == f"routemark wait --run {run_id}", text
    ended = routemark.wait_said(machine, run_id, LONG)
    assert QUESTION in ended.stdout, "the end's command did not say the question nobody answered:\n" + ended.stdout
    kept = routemark.wake_record(machine, run_id) or {}
    assert not [event for event in kept.get("events") or [] if event.get("event") == "question"], (
        f"the ledger holds an entry for a question asked before the harness ended: {kept}")

    # And when the harness ends between the look that found a question due and that question's send (Codex's
    # B1, TRIAGE-BUILD row 1): two questions are due at one look; the first one's send hangs while the run
    # ends; the second is then no longer due, and is carried by the end's one message, not sent on its own.
    hold.write_text("while this is here the harness keeps running\n")
    routemark.install_fake_codex(machine, hangs=True)
    with routemark.the_launcher_serving(machine):
        raced = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
    try:
        routemark.a_question_from_its_delegate(machine, raced, QUESTION, number=1)
        routemark.a_question_from_its_delegate(machine, raced, f"And {QUESTION.lower()}", number=2)
        with routemark.the_launcher_serving(machine):
            _until(lambda: _kinds(machine, raced) == ["question"], "the first question's send was never started")
            _let_it_end(machine, raced, hold)
            routemark.codex_lets_go(machine)
            _until(lambda: _ends(machine, raced), "the run ended and no message about its end was sent")
            time.sleep(SEVERAL_LOOKS)
            assert _kinds(machine, raced) == ["question", "ended"], (
                f"a question whose run ended before its send was sent beside the end's message: "
                f"{_messages(machine, raced)}")
        kept = routemark.wake_record(machine, raced) or {}
        assert [event.get("question") for event in kept.get("events") or [] if event.get("event") == "question"] \
            == [1], f"the ledger holds an entry for a question whose run ended before its send: {kept}"
    finally:
        hold.unlink(missing_ok=True)
        routemark.codex_lets_go(machine)


def test_obs_9_codex_runs_with_the_asking_commands_path_so_a_shim_that_needs_it_still_sends(machine):
    # The founder's design answer 5 (2026-10-16): "B: the asking command's PATH, kept in the record".
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    hold = machine.tmp / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    fake_harness.takes_its_time(machine, while_this_is_there=hold)
    routemark.install_fake_codex_that_needs_the_asking_path(machine)
    chat = routemark.a_codex_chat()
    with routemark.the_launcher_serving(machine, env=routemark.a_launchd_agents_environment(machine)):
        done = routemark.delegate_with_the_wake(machine, repo, chat, wait_up_to="2s",
                                                env=routemark.as_a_codex_chat_with_its_helper(machine, chat))
        run_id = routemark.run_id_said(done)
        try:
            assert routemark.returned_with_the_wake_set_up(done), (
                "`delegate --wake` did not return with the wake set up for a `codex` that needs the asking "
                "command's PATH:\n" + done.stdout + done.stderr)
        finally:
            _let_it_end(machine, run_id, hold)
        _until(lambda: _ends(machine, run_id), "the run ended and no message about its end was sent")


def test_obs_9_under_the_wake_the_wait_a_message_names_returns_at_once_for_a_question_already_printed(machine):
    # The founder's design answer 6 (2026-10-16): "B: yes, under the wake only": with the run's wake set up,
    # `wait` returns at once for every open unanswered question, printed or not.
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        try:
            routemark.a_question_from_its_delegate(machine, run_id, QUESTION)
            printed = routemark.wait_said(machine, run_id, LONG)  # the Controller's own wait prints it
            assert routemark.returned_for_a_question(printed) and QUESTION in printed.stdout, (
                printed.stdout + printed.stderr)
            waited = routemark.a_wait_with_no_bound(machine, run_id, within=WITHIN)
            assert waited is not None, (
                f"under the wake, the wait the message names held on a question already printed for {WITHIN}s")
            assert routemark.returned_for_a_question(waited) and QUESTION in waited.stdout, (
                waited.stdout + waited.stderr)
            assert routemark.returned_with_the_wake_set_up(waited), waited.stdout
        finally:
            _let_it_end(machine, run_id, hold)


def test_obs_9_a_run_stopped_by_hand_gets_one_message_that_says_it_was_stopped(machine):
    # His answer 3: "the run's end of any kind (finished, held at its budget, stopped by hand, or its process
    # gone)". The stop by hand, end to end (TRIAGE-BUILD row 13).
    repo, hold = _a_project_whose_run_is_held_going(machine)
    with routemark.the_launcher_serving(machine):
        run_id = _delegated_with_the_wake(machine, repo, routemark.a_codex_chat())
        try:
            stopped = routemark.stop(machine, run_id)
            assert stopped.returncode == 0, stopped.stdout + stopped.stderr
            _until(lambda: _ends(machine, run_id), "the run was stopped and no message about its end was sent")
            time.sleep(SEVERAL_LOOKS)
            assert _ends(machine, run_id) == ["stopped"], (
                f"the stop by hand was not said as a stop in one message: {_messages(machine, run_id)}")
            (_, text), = _messages(machine, run_id)
            assert routemark.the_command_a_message_names(text) == f"routemark wait --run {run_id}", text
        finally:
            hold.unlink(missing_ok=True)
