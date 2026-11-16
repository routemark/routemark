"""Track D of the round that becomes `0.1.0b25`: the small round's lines (ROU-104).

Five printed lines. Each sentence was shown to the founder and agreed word for word on 2026-10-08
(`docs/requirements.md`, the last "Founder answers" section, "The wordings for b25"):

1. `judge`, for a run whose working copy went with a later, abandoned attempt, offered only `abandon`.
   Since the round of 2026-10-08 `routemark delegate --after` that run gives its judged result back in a
   fresh copy, so there are two ways on and the line names both. A run that was never judged has
   nothing to carry and keeps the line it had.
2. A home that cannot be written was said plainly only where a run's directory is first made. Met at
   the run's lock (`judge`, `verdict`, `merge`, `attribute`, `abandon`, `direct end`, `wait`,
   `clean-up`) or at the first opening of the home, it ended in a Python traceback. It is the same two
   sentences now, by one more call into `state.a_first_write_in`'s words.
3. `routemark stop` takes that lock AFTER its signal has been sent and the process has ended, where
   "Nothing was started" would be untrue. It has two sentences of its own.
4. `routemark progress` gave a budget and nothing of how much of it is used. It says the count the
   hold compares.
5. The README said only a person stops a run, and `0.1.0b24` shipped the hold.

The fake harness only. A home is made unwritable the way `tests/test_r1008_f.py` does it: every write
permission taken off, which a user who is not root is held to, and put back afterwards.
"""

from __future__ import annotations

import contextlib
import json
import re
import shlex
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402
from routemark import cli, judge, merge, progress, state, stop  # noqa: E402
from routemark.errors import Problem  # noqa: E402
from test_console import START, delegated, ended, judged, plant, review, rid  # noqa: E402
from test_deleg_11_hold import _step_finish  # noqa: E402
from test_discover import machine  # noqa: E402,F401  (fixture: a pretend home in this process)
from test_r1005_b import chain, pastes  # noqa: E402,F401  (fixture: attempt 2 carried attempt 1 on, abandoned)
from test_r1008_f import _kept, _said_plainly, read_only  # noqa: E402


def _quiet(*_args, **_kwargs):
    pass


def commands_in(text: str) -> list[str]:
    """Every `routemark ...` command printed between backticks."""
    return re.findall(r"`(routemark [^`]*)`", " ".join(text.split()))


# --- 1. `judge` on a run whose working copy went with a later, abandoned attempt ----------------------


def _copy_gone(first: str, later: str) -> str:
    return (f"Run {first}'s working copy is gone: run {later} carried it on in the same copy and was "
            "abandoned, and the copy was taken back with it.")


def _two_ways_on(run_id: str, project) -> str:
    """The founder's words, with the carry-on command Routemark already builds in its place."""
    return ("It cannot be judged again without that copy. There are two ways on. To carry on from what was "
            f"judged, in a fresh copy: `routemark delegate --project {shlex.quote(str(project))} --after "
            f"{run_id}`. To take it off the list of runs waiting for a decision: `routemark abandon --run "
            f"{run_id}`.")


def _only_abandon(run_id: str) -> str:
    """The line as it was, which a run that was never judged keeps."""
    return ("It cannot be judged again without that copy. Abandoning it takes it off the list of runs "
            f"waiting for a decision: `routemark abandon --run {run_id}`.")


def test_judge_names_both_ways_on_for_a_judged_run_whose_copy_went_with_an_abandoned_attempt(chain):
    machine, run1, run2 = chain
    project = routemark.run_record(machine, run1)["project"]
    done = routemark.judge_said(machine, run1)
    assert routemark.problem(done), done.stdout + done.stderr
    assert done.stderr.splitlines() == [_copy_gone(run1, run2), _two_ways_on(run1, project)], done.stderr


def test_the_carry_on_it_prints_pastes_and_starts_a_fresh_copy_holding_what_was_judged(chain):
    """The sentence says "from what was judged, in a fresh copy": run as printed, that is what happens."""
    machine, run1, _ = chain
    done = routemark.judge_said(machine, run1)
    carry_ons = [command for command in commands_in(done.stderr) if " --after " in command]
    assert len(carry_ons) == 1, f"no carry-on was printed: {done.stderr}"
    (carry_on,) = carry_ons
    pastes(carry_on)
    again = routemark._run(machine, *shlex.split(carry_on)[1:], "--no-judge")
    said = again.stdout + again.stderr
    assert again.returncode == 0, said
    assert f"A fresh private copy of the commit run {run1} started from" in said, said
    assert "It starts with the files of that run's judged result in it" in said, said


def _a_chain_planted(first_account: dict) -> tuple[str, str]:
    """Two records in this process's pretend home: the later attempt carried the first on in the same
    copy, was abandoned, and its working area was taken back."""
    first, later = rid(1), rid(2)
    plant(first, {**first_account, "resumed_as": later, "copy": "/the/working/area/" + first})
    plant(later, ended(after=first, copy_of=first, abandoned={"at": "2026-09-24T21:00:00+00:00"},
                       reclaimed={"at": "2026-09-24T21:00:01+00:00"}))
    return first, later


def _judge_says(run_id: str) -> Problem:
    with pytest.raises(Problem) as raised:
        judge.capture(run_id, say=_quiet)
    return raised.value


def test_the_carry_on_is_the_one_continuation_routemark_already_builds(machine):
    first, later = _a_chain_planted(judged(review=review("fail")))
    said = _judge_says(first)
    assert said.message == _copy_gone(first, later)
    assert said.next_action == _two_ways_on(first, "/Users/me/proj")
    assert f"`{merge._the_continuation(Path('/Users/me/proj'), first)}`" in said.next_action


def test_a_credential_shaped_project_path_is_printed_by_neither_judge_nor_wait(machine, capsys):
    """The carry-on command carries the record's project path. `wait` says the sentence with a plain
    `print`, so the one remover on that path is the continuation builder's own
    (`merge._the_continuation`): a second spelling of the command here would print the value (the
    reviews of b25, which found the test above passes with the builder not called)."""
    key = "sk-" + "e5F6g7H8a1B2c3D4" * 2  # built here, so no literal sits in the repository
    first, later = _a_chain_planted(judged(project=f"/Users/someone/{key}/proj", review=review("fail")))

    assert cli.main(["judge", "--run", first]) == 2
    said = capsys.readouterr()
    assert _copy_gone(first, later) in said.err and "There are two ways on." in said.err, said.err
    assert f"--after {first}`" in said.err, "no carry-on was printed, so this proves nothing"
    assert key not in said.out + said.err, "judge printed the value in the project's path"

    cli.main(["wait", "--run", first])
    said = capsys.readouterr()
    assert "There are two ways on." in said.out and f"--after {first}`" in said.out, said.out
    assert key not in said.out + said.err, "wait printed the value in the project's path"


def test_a_run_that_was_never_judged_has_nothing_to_carry_and_keeps_the_line_it_had(machine):
    first, later = _a_chain_planted(ended(start_commit=START))
    said = _judge_says(first)
    assert said.message == _copy_gone(first, later)
    assert said.next_action == _only_abandon(first)


def test_a_record_that_names_no_project_is_offered_no_carry_on_it_could_not_run(machine):
    """`delegate --after` carries a run on only on the project its record names, so a record that names
    none has no carry-on to print, and no folder is guessed for it."""
    first, _ = _a_chain_planted(judged(project=None, review=review("fail")))
    assert _judge_says(first).next_action == _only_abandon(first)


def test_wait_says_it_as_judge_says_it_and_ends_on_no_one_command(chain):
    """`wait` judges nothing here and says the run as `judge` says it. With two ways on there is no
    one next command, so it prints none after the sentence that carries both. `--json`'s `next` is
    as it was before the round, abandon: the run still waits on a decision, and null would read as
    one that is over (the reviews of b25)."""
    machine, run1, run2 = chain
    project = routemark.run_record(machine, run1)["project"]
    before = routemark.run_record(machine, run1).get("judgement")
    done = routemark._run(machine, "wait", "--run", run1)
    assert done.stdout.splitlines() == [_copy_gone(run1, run2), _two_ways_on(run1, project)], done.stdout + done.stderr
    assert routemark.run_record(machine, run1).get("judgement") == before, "nothing is judged"
    done = routemark._run(machine, "wait", "--run", run1, "--json")
    told = json.loads(done.stdout)
    assert told["next"] == f"routemark abandon --run {run1}" and "judgement" not in told, told


def test_wait_on_a_run_never_judged_whose_copy_is_gone_still_ends_on_abandon(machine, capsys):
    first, later = _a_chain_planted(ended(start_commit=START))
    cli.main(["wait", "--run", first])
    assert capsys.readouterr().out.splitlines() == [_copy_gone(first, later), f"routemark abandon --run {first}"]
    cli.main(["wait", "--run", first, "--json"])
    assert json.loads(capsys.readouterr().out)["next"] == f"routemark abandon --run {first}"


# --- 2. a home that cannot be written, at the run's lock and at the first opening of the home ----------


@pytest.fixture
def a_judged_run(tmp_path):
    """A pretend machine with one run that ended having done work and was judged, and its tree."""
    machine = Machine(tmp_path)
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    return machine, repo, account["run"], found["tree"]


def _the_command_it_printed(second: str) -> list[str]:
    (again,) = re.findall(r"run it outside that sandbox: `(routemark [^`]*)`\. Otherwise", second)
    return shlex.split(again)


def _typed(command: str, run: str, tree: str) -> list[str]:
    """Each command that takes the run's lock first, as a Controller types it."""
    return {
        "judge": ["judge", "--run", run],
        "verdict": ["verdict", "--run", run, "pass", "--harness", "a-harness", "--model", "a-model",
                    "--tree", tree],
        "merge": ["merge", "--run", run],
        "attribute": ["attribute", "--run", run, "delegate", "--reason", "it left the test out"],
        "abandon": ["abandon", "--run", run],
    }[command]


@pytest.mark.parametrize("command", ["judge", "verdict", "merge", "attribute", "abandon"])
def test_a_command_that_takes_the_runs_lock_says_the_two_sentences_and_keeps_nothing(a_judged_run, command):
    machine, _, run, tree = a_judged_run
    typed = _typed(command, run, tree)
    before = _kept(machine)
    with read_only(machine.state):
        done = routemark._run(machine, *typed)
        second = _said_plainly(machine, done)
        assert _kept(machine) == before, "something was kept in a home that could not be written"
    assert done.stdout == "", done.stdout
    # The command it printed is the command as it was typed, and where the home can be written it no
    # longer meets this.
    assert _the_command_it_printed(second) == ["routemark", *typed], second
    again = routemark._run(machine, *typed)
    assert "cannot be written from here" not in again.stderr and "Traceback" not in again.stderr, again.stderr


def test_direct_end_says_the_same_at_its_lock(a_judged_run):
    machine, repo, _, _ = a_judged_run
    done, began = routemark.direct_begin(machine, repo)
    assert done.returncode == 0, done.stderr
    before = _kept(machine)
    with read_only(machine.state):
        done = routemark._run(machine, "direct", "end", "--run", began["run"])
        second = _said_plainly(machine, done)
        assert _kept(machine) == before
    assert _the_command_it_printed(second) == ["routemark", "direct", "end", "--run", began["run"]], second
    assert "ended" not in routemark.run_record(machine, began["run"]), "an end was recorded"


def test_clean_up_says_the_same_at_the_lock_of_a_finished_run_it_would_take_back(a_judged_run):
    machine, _, run, _ = a_judged_run
    assert routemark.abandon(machine, run).returncode == 0
    left = routemark.a_working_area_a_finished_run_left_behind(machine, run)
    with read_only(machine.state):
        done = routemark._run(machine, "clean-up")
        second = _said_plainly(machine, done)
    assert _the_command_it_printed(second) == ["routemark", "clean-up"], second
    assert left.is_dir(), "something was taken away from a home that could not be written"


def test_wait_says_the_same_of_its_judging_with_the_judge_line_as_the_command(a_judged_run):
    """`wait` judges the run it waited on, under `judge`'s lock. What stopped is the judging, which the
    one line first says; the command to run outside the sandbox is the `judge` line, never `wait`."""
    machine, repo, _, _ = a_judged_run
    done, account = routemark.delegate(machine, repo, task="Write a second greeting into second.txt.")
    assert done.returncode == 0, done.stdout + done.stderr
    run = account["run"]
    with read_only(machine.state):
        done = routemark._run(machine, "wait", "--run", run)
    assert "Traceback" not in done.stderr, done.stderr
    lead, first, second = done.stderr.splitlines()
    assert lead == f"Run {run} ended as said above; only the judging of it stopped here:", lead
    assert first == (f"Routemark's home at {machine.state} cannot be written from here (the operating system "
                     "said: Permission denied). Nothing was started and nothing was recorded."), first
    assert _the_command_it_printed(second) == ["routemark", "judge", "--run", run], second
    assert done.stdout.splitlines()[-1] == f"routemark judge --run {run}", done.stdout
    assert "judgement" not in routemark.run_record(machine, run)


def test_only_the_making_of_the_lock_is_inside_the_words(machine):
    """What a command does once it holds the lock is not the home refusing a first write, and is never
    said as one: an error there goes on as the error it is."""
    run_id = rid(1)
    plant(run_id, ended())
    with pytest.raises(PermissionError):
        with judge._locked(run_id, _quiet):
            raise PermissionError(13, "Permission denied")


def test_the_words_for_a_home_that_cannot_be_written_are_in_one_place():
    """Not a second copy at the lock, at the opening of the home, or in `stop`'s own sentence, which is
    built around the clause `state.a_first_write_in` hands it."""
    holding = sorted(path.name for path in (REPO / "src" / "routemark").rglob("*.py")
                     if "cannot be written from here" in path.read_text())
    assert holding == ["state.py"], holding


def _the_two_sentences(home: Path) -> tuple[str, str]:
    return (f"Routemark's home at {home} cannot be written from here (the operating system said: Permission "
            "denied). Nothing was started and nothing was recorded.",
            "If the Controller ran this command inside its own sandbox, which can make Routemark's home "
            "read-only, run it outside that sandbox: \x00the same command again\x00. Otherwise fix what the "
            "operating system said, and run it again.")


@contextlib.contextmanager
def _no_writing_in(directory: Path):
    was = directory.stat().st_mode & 0o777
    directory.chmod(was & ~0o222)
    try:
        yield
    finally:
        directory.chmod(was)


def test_a_home_that_cannot_be_made_is_said_in_the_same_words_at_its_first_opening(tmp_path, monkeypatch):
    """No home yet, and the folder it would be made in cannot be written: the first Routemark command
    a Controller runs inside its own sandbox on a machine that has never had one."""
    parent = tmp_path / "someone"
    parent.mkdir()
    home = parent / ".routemark"
    monkeypatch.setenv("ROUTEMARK_HOME", str(home))
    with _no_writing_in(parent):
        with pytest.raises(Problem) as raised:
            state.open_home()
    assert (raised.value.message, raised.value.next_action) == _the_two_sentences(home)
    assert not home.exists()


def test_a_home_that_is_there_and_empty_and_cannot_be_marked_is_said_the_same(tmp_path, monkeypatch):
    home = tmp_path / "state"
    home.mkdir()
    monkeypatch.setenv("ROUTEMARK_HOME", str(home))
    with _no_writing_in(home):
        with pytest.raises(Problem) as raised:
            state.open_home()
    assert (raised.value.message, raised.value.next_action) == _the_two_sentences(home)
    assert list(home.iterdir()) == []


def test_a_home_that_is_there_and_marked_still_opens_without_a_write(tmp_path, monkeypatch):
    """Not said as a home that cannot be written: opening it writes nothing, and a command that only
    reads goes on reading (`a_first_write_in` lets a name already there through as it is)."""
    home = tmp_path / "state"
    monkeypatch.setenv("ROUTEMARK_HOME", str(home))
    assert state.open_home() == home
    with read_only(home):
        assert state.open_home() == home


def test_a_command_says_it_at_the_first_opening_of_the_home_and_never_as_a_python_error(tmp_path):
    machine = Machine(tmp_path)
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    parent = tmp_path / "someone"
    parent.mkdir()
    machine.state = parent / ".routemark"
    with _no_writing_in(parent):
        done, _ = routemark.direct_begin(machine, repo)
        second = _said_plainly(machine, done)
    assert _the_command_it_printed(second) == ["routemark", "direct", "begin", "--project", str(repo), "--json"]
    assert not machine.state.exists()


# --- 3. `routemark stop`, when the home cannot be written after the stop was sent ----------------------

PID = 424242
STOP_RUN = "20260101T000000-abcdef"


def _a_stop_whose_home_then_cannot_be_written(monkeypatch, later, left: dict) -> Path:
    """A planted live run, and a `stop` on it that goes as far as the record of who stopped it.

    The signal is not sent to anything: `os.kill` is replaced. In its place the delegate's own last
    write is made, as that process makes it on its way out (`left`), and from then on the home cannot
    be written. `_is_alive` is True at the gate and at the re-check before the signal, and False after
    it: the process has ended.
    """
    home = state.open_home()
    where = home / "runs" / STOP_RUN
    where.mkdir(parents=True)
    record = where / "run.json"
    record.write_text(json.dumps({"run": STOP_RUN, "started": "2026-01-01T00:00:00+00:00", "harness": "opencode",
                                  "session": "ses_1", "delegate_process": {"pid": PID, "since": "irrelevant"}}))
    answers = iter([True, True])
    monkeypatch.setattr(progress, "_is_alive", lambda process: next(answers, False))

    def sent(pid, number):
        assert pid == PID
        record.write_text(json.dumps({**json.loads(record.read_text()), **left}))
        later.enter_context(read_only(home))

    monkeypatch.setattr(stop.os, "kill", sent)
    return home


INTERRUPTED = {"interrupted": {"at": "2026-01-01T00:04:00+00:00", "by": "SIGTERM"},
               "harness_ended": "2026-01-01T00:04:00+00:00", "ended": "2026-01-01T00:04:01+00:00"}


def _stopped_and_not_recorded(home: Path, interrupted: bool = True) -> tuple[str, str]:
    return (f"Run {STOP_RUN} was stopped: the stop was sent to pid {PID} and the process ended. Routemark's "
            f"home at {home} cannot be written from here (the operating system said: Permission denied), so "
            "who stopped it was not recorded."
            + (" The run's own record says it was interrupted." if interrupted else ""),
            f"Nothing more is needed to stop it. To see where it stands: `routemark progress --run {STOP_RUN}`.")


def test_stop_says_its_own_two_sentences_when_the_home_cannot_be_written_after_the_stop_was_sent(
        machine, monkeypatch):
    with contextlib.ExitStack() as later:
        home = _a_stop_whose_home_then_cannot_be_written(monkeypatch, later, INTERRUPTED)
        with pytest.raises(Problem) as raised:
            stop.stop(STOP_RUN, by="Sam", say=_quiet)
        kept = json.loads((home / "runs" / STOP_RUN / "run.json").read_text())
    assert (raised.value.message, raised.value.next_action) == _stopped_and_not_recorded(home)
    assert "Nothing was started" not in raised.value.message, "untrue here: the run WAS stopped"
    assert "stopped" not in kept and kept["interrupted"] == INTERRUPTED["interrupted"], kept


def test_through_the_command_line_it_is_those_two_lines_and_never_a_python_error(machine, monkeypatch, capsys):
    with contextlib.ExitStack() as later:
        home = _a_stop_whose_home_then_cannot_be_written(monkeypatch, later, INTERRUPTED)
        assert cli.main(["stop", "--run", STOP_RUN, "--by", "Sam"]) == 2
    said = capsys.readouterr()
    assert said.err.splitlines() == list(_stopped_and_not_recorded(home)), said.err
    assert f"sending SIGTERM to pid {PID}" in said.out, said.out
    assert "Stopped run" not in said.out, "a stop nobody recorded was said as recorded"


def test_a_record_that_does_not_say_it_was_interrupted_is_not_said_to(machine, monkeypatch):
    """Routemark states what it read: where the delegate left no `interrupted` (it could not write
    either, or it was killed before it could), the sentence about the record is left out."""
    with contextlib.ExitStack() as later:
        home = _a_stop_whose_home_then_cannot_be_written(monkeypatch, later, {})
        with pytest.raises(Problem) as raised:
            stop.stop(STOP_RUN, say=_quiet)
    assert (raised.value.message, raised.value.next_action) == _stopped_and_not_recorded(home, interrupted=False)


def test_a_harness_that_had_ended_on_its_own_is_still_said_as_nothing_stopped(machine, monkeypatch):
    """The stop reached the process after its harness had ended on its own: nothing was stopped, so
    there is no stop to record and the home has nothing to do with what is said."""
    ended_alone = {"harness_ended": "2026-01-01T00:04:00+00:00", "ended": "2026-01-01T00:04:01+00:00"}
    with contextlib.ExitStack() as later:
        _a_stop_whose_home_then_cannot_be_written(monkeypatch, later, ended_alone)
        with pytest.raises(Problem) as raised:
            stop.stop(STOP_RUN, say=_quiet)
    assert "harness had already ended at 2026-01-01T00:04:00+00:00" in raised.value.message, raised.value.message
    assert "Nothing was stopped, and no stop is recorded." in raised.value.message
    assert "was stopped:" not in raised.value.message and "cannot be written" not in raised.value.message
    assert raised.value.next_action == f"routemark judge --run {STOP_RUN}"


# --- 4. `progress` says how much of a budget is used ---------------------------------------------------


def test_the_budget_line_is_the_sentence_he_agreed_with_the_count_the_hold_compares():
    usage = {"input": 80000, "output": 7000, "reasoning": 412, "total": 587412, "steps": 9,
             "cache": {"read": 500000, "write": 0}}
    assert progress.tokens_of(usage) == 87412
    assert progress.budget_said(300000, usage) == (
        "A budget of 300000 tokens, the delegate's (this attempt's), is on this attempt, and 87412 of them are "
        "used so far (input, output and reasoning; cache reads are never counted): at the first harness step "
        "past it the harness is stopped and the run is held, judgeable as it stands.")


TODAYS = ("A budget of 900 tokens, the delegate's (this attempt's), is on this attempt: at the first harness "
          "step past it the harness is stopped and the run is held, judgeable as it stands.")


def test_where_no_usage_is_known_yet_the_sentence_stands_as_it_was():
    assert progress.budget_said(900) == TODAYS
    assert progress.budget_said(900, None) == TODAYS
    assert progress.budget_said(900, {"steps": 0}) == TODAYS, "no counter reported is not a count of zero"


def test_progress_says_it_of_a_run_still_going_from_that_attempts_own_log(machine, capsys):
    run_id = rid(1)
    where = plant(run_id, delegated(budget=300000))
    (where / progress.LOG).write_text("".join(_step_finish(number) + "\n" for number in range(2)))
    assert cli.main(["progress", "--run", run_id]) == 0
    lines = capsys.readouterr().out.splitlines()
    # Two steps of the fake's: 123 in and 45 out each; the 600 read from the cache at each is not in it,
    # and neither is the harness's own total of 838 a step.
    assert ("A budget of 300000 tokens, the delegate's (this attempt's), is on this attempt, and 336 of them are "
            "used so far (input, output and reasoning; cache reads are never counted): at the first harness step "
            "past it the harness is stopped and the run is held, judgeable as it stands.") in lines, lines
    assert cli.main(["progress", "--run", run_id, "--json"]) == 0
    told = json.loads(capsys.readouterr().out)
    assert progress.tokens_of(told["usage"]) == 336 and told["budget"] == 300000, told


def test_progress_on_a_run_that_has_said_nothing_yet_gives_the_budget_alone(machine, capsys):
    run_id = rid(2)
    plant(run_id, delegated(budget=900))
    assert cli.main(["progress", "--run", run_id]) == 0
    assert TODAYS in capsys.readouterr().out.splitlines()


# --- 5. the README's sentence on what stops a run ------------------------------------------------------


def test_the_readme_says_a_person_or_the_budget_stops_a_run():
    text = " ".join((REPO / "README.md").read_text().split())
    assert "Routemark never stops a run on its own" not in text
    assert "only a person stops it" not in text
    assert ("- **Nothing stops a run except a person, or the budget your Controller gave it.** A run that looks "
            "stuck is reported, with the facts. ##") in text, "the sentence he agreed, and nothing after it"


# --- the guidance moved with the lines ------------------------------------------------------------------

REFERENCE = REPO / "src" / "routemark" / "shipped" / "routemark" / "REFERENCE.md"


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


def test_the_reference_says_judge_and_wait_name_the_second_way_on():
    """It said such a run "offers `routemark abandon` alone", which is still what `routemark runs` lists
    and no longer all that `judge` and `wait` say."""
    text = _flat(REFERENCE)
    assert "says so, and offers `routemark abandon` alone; `--json` has its other two commands as null." in text
    assert ("`routemark judge` and `routemark wait` on such a run, once it was judged, name a second way on "
            "beside it: `routemark delegate --after` it, which carries on from what was judged in a fresh "
            "copy.") in text


def test_the_reference_says_progress_gives_how_much_of_a_budget_is_used():
    assert ("While the run goes, `routemark progress` says how much of the budget is used so far, in that "
            "same count.") in _flat(REFERENCE)
