"""OBS-4, the asking half: a delegate asks its Controller a question through two plain-text files.

The decision is docs/decisions/delegate-questions.md, option A (the founder,
2026-09-24): the question and its answer travel as two small files in a folder
Routemark makes for the run, beside the private copy and never inside it. The
delegate is told how in every contract, and asks with a few lines of plain
shell -- `routemark` itself cannot start inside the sandbox, because its files
are under the user's home -- writing `$ROUTEMARK_ASK_DIR/<N>/question.txt` and
waiting for `answer.txt` beside it. The Controller answers with `routemark
answer --run <run id> --question <N> --answer <FILE>`.

A question and its answer are facts with times: the number is the folder, when
it was asked and answered are the two files' own times. Nothing here is a
status, a stop, a setting or a wait inside Routemark. Everything read from the
folder is read as narrowly as anything Routemark prints from the state home: no
link is followed at any step, only a regular file, capped, and through the
credential remover before it is shown, written or recorded.

The fake harness's `ask=` does exactly what the contract paragraph tells a
real delegate to do. It is taught from the contract, not yet from a real run.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import test_sandbox
from fake_harness import what_a_sandboxed_harness_logged
from routemark import cli, delegate, progress, project, state
from routemark.errors import Problem
from test_delegate import again, contract, edit_record, go, log_of, ready, record_of  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_launcher import agent, project_here, short  # noqa: F401  (fixtures)
from test_progress import fake_conf, running, until  # noqa: F401  (fixtures and helpers)
from test_project import repo  # noqa: F401  (fixture)

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")

# Built here, so no literal secret-shaped string sits in the repository.
SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2

A_QUESTION = "Which of the two databases should the importer write to?"
AN_ANSWER = "The ledger one. Leave the cache alone."
WITHIN = 60  # the bound on every wait here; nothing asserts how long anything takes


def ask_folder_of(machine, run_id) -> Path:
    """An open project's ask folder, spelt out: the test says where it must be, not the product."""
    return machine / "state" / "work" / f"{run_id}.ask"


def box_of(machine, run_id) -> Path:
    return machine / "state" / "work" / f"{run_id}.box"


def a_question_planted(folder: Path, number="1", text=A_QUESTION) -> Path:
    """What the contract tells a delegate to do, done by hand: the folder, the temporary name, the rename."""
    where = folder / str(number)
    where.mkdir(parents=True, exist_ok=True)
    (where / "question.tmp").write_text(text + "\n")
    (where / "question.tmp").rename(where / "question.txt")
    return where


def a_file(machine, text, name="answer-given.txt") -> Path:
    where = machine / name
    where.write_bytes(text.encode() if isinstance(text, str) else text)
    return where


def the_log_says(machine, name) -> str:
    """The last `<name>=` line the fake harness logged at a launch."""
    return [line for line in log_of(machine).splitlines() if line.startswith(f"{name}=")][-1].split("=", 1)[1]


# --- where the ask folder is, and that the harness is told ----------------------------------------


def test_an_open_runs_ask_folder_is_made_owner_only_beside_the_copy_and_never_inside_it(ready):
    machine, _ = ready
    account, _ = go(ready)
    folder = ask_folder_of(machine, account["run"])
    assert folder.is_dir() and not folder.is_symlink(), "no ask folder was made before the harness started"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700, oct(folder.stat().st_mode)
    copy_dir = Path(account["copy"]).resolve()
    assert copy_dir not in folder.resolve().parents, "inside the copy it would be part of the result"


def test_the_harness_is_told_where_the_ask_folder_is_in_one_variable(ready):
    machine, _ = ready
    account, _ = go(ready)
    assert the_log_says(machine, "askdir") == str(ask_folder_of(machine, account["run"]).resolve())


@needs_a_sandbox
def test_a_sandboxed_runs_ask_folder_is_inside_its_box_beside_the_copy_and_the_harness_is_told(machine, repo):
    install(machine)
    project.create(repo, containment="sandboxed")
    account, _ = go((machine, repo))
    box = box_of(machine, account["run"]).resolve()
    folder = box / "ask" / account["run"]
    assert folder.is_dir() and not folder.is_symlink()
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700 and stat.S_IMODE((box / "ask").stat().st_mode) == 0o700
    assert Path(account["copy"]).resolve() not in folder.parents
    logged = what_a_sandboxed_harness_logged(box / "home")
    assert [line for line in logged.splitlines() if line.startswith("askdir=")][-1] == f"askdir={folder}"


# --- what every delegate is told ---------------------------------------------------------------


def test_every_contract_tells_the_delegate_how_to_ask_open_or_sandboxed(machine):
    plain = delegate.read_contract(contract(machine))
    for fenced in (False, True):
        given = delegate.prompt(plain, fenced)
        assert delegate.ASKING in given
        for words in ('mkdir -p "$ROUTEMARK_ASK_DIR/N"', "question.tmp", "question.txt", "answer.txt",
                      "Do not ask again"):
            assert words in given, words
        assert given.index(delegate.ASKING) < given.index("Work only in the current directory")
    # The folder is never spelt out: a path named outside the copy is what a harness asks
    # permission for, and unattended that refusal ends the run.
    assert "/" not in delegate.ASKING.replace("$ROUTEMARK_ASK_DIR/", "").replace("N/", "")


def test_the_asking_paragraph_says_its_folder_is_the_one_place_outside_the_copy_to_write():
    """The sandboxed paragraph and the closing line say to work only in the current directory, and
    this paragraph tells the delegate to write outside it. It says so, and only for its question."""
    said = delegate.ASKING
    assert "the one place outside the current directory you may write" in said, said
    assert "only your question" in said, said


# --- the fake harness does what the paragraph says --------------------------------------------------


def test_a_delegate_that_asks_and_is_never_answered_gives_up_waiting_and_its_question_is_recorded(ready):
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    (asked,) = account["questions"]
    assert asked["number"] == 1 and asked["question"].strip() == A_QUESTION and asked["at"], asked
    assert "answered_at" not in asked and "answer" not in asked
    assert account["message"] == "No answer yet."
    assert "diagnosis" not in account, "asking is not failing"
    kept = record_of(machine, account["run"])
    assert kept["questions"] == account["questions"]


def test_nothing_new_is_a_kind_of_record_or_a_status(ready):
    before = json.loads(json.dumps(state.RECORD_KINDS))
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    go(ready)
    assert json.loads(json.dumps(state.RECORD_KINDS)) == before
    assert "questions" not in json.dumps(state.RECORD_KINDS)


# --- reading what a delegate asked: narrowly, and never through a link ------------------------------


def _asked_after(ready):
    """One finished run, and its ask folder, for questions planted by hand."""
    machine, _ = ready
    account, _ = go(ready)
    return account, ask_folder_of(machine, account["run"])


def test_only_folders_named_by_a_plain_number_are_questions_and_the_rest_are_counted(ready):
    from routemark import asks
    account, folder = _asked_after(ready)
    for name in ("1", "01", "1000", "x"):
        a_question_planted(folder, name)
    (folder / "2").mkdir()  # the delegate has made the folder and not yet renamed its question in
    found = asks.questions_of(account["run"], account)
    assert [one["number"] for one in found["questions"]] == [1], found
    assert found["ignored"] == 3, found


def test_a_question_longer_than_the_cap_is_cut_and_says_so(ready):
    from routemark import asks
    account, folder = _asked_after(ready)
    a_question_planted(folder, text="why " * (asks.CAP // 2))
    (one,) = asks.questions_of(account["run"], account)["questions"]
    assert asks.CAP - 4 <= len(one["question"]) <= asks.CAP and one["cut"] is True  # cut, then trimmed


def test_a_credential_that_crosses_the_cap_is_removed_before_it_is_cut(ready):
    from routemark import asks
    account, folder = _asked_after(ready)
    a_question_planted(folder, text="a" * (asks.CAP - 12) + " " + SYNTHETIC_KEY + " " + "b" * 200)
    (one,) = asks.questions_of(account["run"], account)["questions"]
    assert "sk-" not in one["question"] and SYNTHETIC_KEY[:12] not in one["question"], one["question"][-40:]


def test_a_link_where_a_question_its_folder_or_its_answer_should_be_is_never_followed(ready):
    from routemark import asks
    machine, _ = ready
    account, folder = _asked_after(ready)
    outside = machine / "outside"
    (outside / "d").mkdir(parents=True)
    (outside / "d" / "question.txt").write_text("OUTSIDE-MARKER-FOLDER\n")
    (outside / "q.txt").write_text("OUTSIDE-MARKER-QUESTION\n")
    (outside / "a.txt").write_text("OUTSIDE-MARKER-ANSWER\n")
    folder.mkdir(exist_ok=True)
    (folder / "1").symlink_to(outside / "d")                        # a question's folder that is a link
    (folder / "2").mkdir()
    (folder / "2" / "question.txt").symlink_to(outside / "q.txt")   # a question that is a link
    real = a_question_planted(folder, "3")
    (real / "answer.txt").symlink_to(outside / "a.txt")             # an answer that is a link
    found = asks.questions_of(account["run"], account)
    assert "OUTSIDE-MARKER" not in json.dumps(found), found
    assert [one["number"] for one in found["questions"]] == [3]
    assert "answer" not in found["questions"][0], "a link standing where the answer belongs was read as one"


def test_a_link_where_the_ask_folder_itself_should_be_is_never_followed(ready):
    from routemark import asks
    machine, _ = ready
    account, folder = _asked_after(ready)
    outside = machine / "elsewhere"
    a_question_planted(outside, text="OUTSIDE-MARKER-ASK-FOLDER")
    folder.rmdir()
    folder.symlink_to(outside)
    assert asks.questions_of(account["run"], account)["questions"] == []


# --- what shows it: progress, runs and report, as facts with times --------------------------------


def _the_ask_folder_once_made(machine, run_id) -> Path:
    folder = ask_folder_of(machine, run_id)
    return until(lambda: folder if folder.is_dir() else None, "the ask folder was never made", within=WITHIN)


def test_progress_shows_a_live_runs_question_as_data_with_its_time_and_the_command_to_answer_it(ready, running):
    machine, _ = ready
    _, run_id = running()
    # A space between the colour code and the key: `credentials.redact` does not see a key glued to the
    # letter before it (`\x1b[31msk-...` stays whole). That is the remover's own gap, reported, not this.
    a_question_planted(_the_ask_folder_once_made(machine, run_id), text=f"Keep \x1b[31m {SYNTHETIC_KEY} or not?")
    told = progress.read(run_id)
    (one,) = told["questions"]
    assert one["number"] == 1 and one["at"] and "answered_at" not in one
    said = progress.said(told)
    line = next(line for line in said if "question 1" in line)
    assert f"It asked question 1 at {one['at']}" in line, line
    assert "not yet answered" in line
    assert f"routemark answer --run {run_id} --question 1 --answer" in line
    assert SYNTHETIC_KEY not in "\n".join(said) and "\x1b" not in "\n".join(said), "not shown as data"
    assert "\\x1b" in line, "a control character in the question was not made visible"


def test_runs_shows_a_line_under_a_run_whose_question_is_waiting_for_an_answer(ready, running):
    from routemark import runs
    machine, _ = ready
    _, run_id = running()
    a_question_planted(_the_ask_folder_once_made(machine, run_id))
    listed, unreadable = runs.unfinished()
    (mine,) = [run for run in listed if run["run"] == run_id]
    assert mine["waiting"] == [1], mine
    lines = runs.said(listed, unreadable)
    assert any("question 1" in line and f"routemark answer --run {run_id} --question 1" in line
               for line in lines), lines


def test_once_the_run_has_ended_its_questions_are_read_from_its_record_and_the_report_lists_them(ready):
    from routemark import report
    machine, _ = ready
    fake_conf(machine, ask=f"{A_QUESTION} {SYNTHETIC_KEY}", askwait="1")
    account, _ = go(ready)
    told = progress.read(account["run"])
    assert told["questions"] == account["questions"]
    line = next(said for said in progress.said(told) if "question 1" in said)
    assert "not yet answered" in line and "--after" in line and "--instruction" in line, line
    data = report.report()
    (row,) = data["questions"]
    assert row["run"] == account["run"] and row["questions"] == account["questions"]
    plain = "\n".join(report.said(data))
    assert A_QUESTION in plain and SYNTHETIC_KEY not in plain + json.dumps(data)


# --- the Controller's answer: `routemark answer` ---------------------------------------------------


def answer(run_id, number, given: Path) -> int:
    return cli.main(["answer", "--run", run_id, "--question", str(number), "--answer", str(given)])


def a_live_question(ready, running, text=A_QUESTION) -> tuple[str, Path]:
    """A run held open by the fake harness, with a question planted where its delegate would write it."""
    machine, _ = ready
    _, run_id = running()
    return run_id, a_question_planted(_the_ask_folder_once_made(machine, run_id), text=text)


def test_routemark_answer_writes_the_answer_redacted_beside_the_question_while_the_delegate_waits(
        ready, running, capsys):
    machine, _ = ready
    run_id, where = a_live_question(ready, running)
    given = a_file(machine, f"{AN_ANSWER} The key is {SYNTHETIC_KEY}\n")
    assert answer(run_id, 1, given) == 0
    written = (where / "answer.txt").read_text()
    assert AN_ANSWER in written and SYNTHETIC_KEY not in written, written
    assert stat.S_IMODE((where / "answer.txt").stat().st_mode) == 0o600
    assert sorted(path.name for path in where.iterdir()) == ["answer.txt", "question.txt"], "a temporary was left"
    out = capsys.readouterr()
    assert AN_ANSWER in out.out and SYNTHETIC_KEY not in out.out + out.err
    assert "waiting" in out.out.lower(), out.out


def test_where_it_cannot_be_told_whether_the_run_is_going_answer_says_so_once_and_gives_the_command_once(
        ready, running, capsys, monkeypatch):
    """Inside a Controller's own sandbox no process can be asked about (AGENTS.md), so this is every
    answer a Codex Controller gives. The answer is written; the agreed sentence carries the command
    that carries the run on; and one more line says what could not be told and where it is shown
    (the founder's words, 2026-10-09). The command is not printed a second time in another form."""
    machine, _ = ready
    run_id, where = a_live_question(ready, running)
    given = a_file(machine, AN_ANSWER)
    monkeypatch.setattr(progress, "_is_alive", lambda *_: None)
    assert answer(run_id, 1, given) == 0
    assert AN_ANSWER in (where / "answer.txt").read_text()
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith(f"Wrote your answer to question 1 of run {run_id}: "), lines
    assert lines[1:] == [f"Whether run {run_id} is still going cannot be told from this machine: "
                         f"`routemark progress --run {run_id}` shows it."], lines
    assert "\n".join(lines).count("--instruction") == 1, lines


def test_the_same_answer_again_changes_nothing_and_says_so(ready, running, capsys):
    machine, _ = ready
    run_id, where = a_live_question(ready, running)
    given = a_file(machine, AN_ANSWER)
    assert answer(run_id, 1, given) == 0
    before = (where / "answer.txt").stat()
    capsys.readouterr()
    assert answer(run_id, 1, given) == 0
    after = (where / "answer.txt").stat()
    assert (before.st_ino, before.st_mtime_ns) == (after.st_ino, after.st_mtime_ns), "it was written again"
    assert "already" in capsys.readouterr().out.lower()


def test_a_different_second_answer_is_a_problem_that_says_what_was_already_answered(ready, running, capsys):
    machine, _ = ready
    run_id, where = a_live_question(ready, running)
    assert answer(run_id, 1, a_file(machine, AN_ANSWER)) == 0
    capsys.readouterr()
    assert answer(run_id, 1, a_file(machine, "Use the cache after all.", "second.txt")) == 2
    said = capsys.readouterr().err
    assert "already answered" in said and AN_ANSWER in said, said
    assert AN_ANSWER in (where / "answer.txt").read_text()


def test_the_answer_already_given_is_quoted_with_its_own_characters(ready, running, capsys):
    """F25: a euro sign in the stored answer came back as an escape sequence."""
    machine, _ = ready
    run_id, _ = a_live_question(ready, running)
    priced = "Keep it under 5 € a month, and café prices as they are."
    assert answer(run_id, 1, a_file(machine, priced)) == 0
    capsys.readouterr()
    assert answer(run_id, 1, a_file(machine, "Use the cache after all.", "second.txt")) == 2
    said = capsys.readouterr().err
    assert priced in said, said


def test_an_answer_to_a_question_that_is_not_there_is_a_problem(ready, running, capsys):
    machine, _ = ready
    run_id, _ = a_live_question(ready, running)
    assert answer(run_id, 2, a_file(machine, AN_ANSWER)) == 2
    said = capsys.readouterr().err
    assert "no question 2" in said and f"routemark progress --run {run_id}" in said, said


def test_a_question_number_that_is_not_written_plainly_is_a_problem(ready, running, capsys):
    machine, _ = ready
    run_id, _ = a_live_question(ready, running)
    for number in ("01", "0", "1000", "+1", "one"):
        assert answer(run_id, number, a_file(machine, AN_ANSWER)) == 2, number
    assert not (ask_folder_of(machine, run_id) / "1" / "answer.txt").exists()


def test_the_answer_file_is_read_as_narrowly_as_an_instruction(ready, running, capsys):
    machine, _ = ready
    run_id, where = a_live_question(ready, running)
    real = a_file(machine, AN_ANSWER)
    link = machine / "a-link.txt"
    link.symlink_to(real)
    assert answer(run_id, 1, link) == 2
    assert "a link is not followed" in capsys.readouterr().err
    assert answer(run_id, 1, a_file(machine, "  \n", "empty.txt")) == 2
    assert "empty" in capsys.readouterr().err
    assert not (where / "answer.txt").exists()


def test_a_link_standing_where_the_answer_goes_is_replaced_never_written_through(ready, running):
    machine, _ = ready
    run_id, where = a_live_question(ready, running)
    outside = a_file(machine, "OUTSIDE-UNTOUCHED\n", "outside.txt")
    (where / "answer.txt").symlink_to(outside)
    assert answer(run_id, 1, a_file(machine, AN_ANSWER)) == 0
    assert outside.read_text() == "OUTSIDE-UNTOUCHED\n", "the answer was written through a link"
    assert not (where / "answer.txt").is_symlink() and AN_ANSWER in (where / "answer.txt").read_text()


def test_a_link_standing_where_a_questions_folder_should_be_is_never_answered_through(ready, running, capsys):
    machine, _ = ready
    _, run_id = running()
    folder = _the_ask_folder_once_made(machine, run_id)
    outside = machine / "outside"
    a_question_planted(outside, "1")
    (folder / "1").symlink_to(outside / "1")
    assert answer(run_id, 1, a_file(machine, AN_ANSWER)) == 2
    assert not (outside / "1" / "answer.txt").exists()


def test_an_answer_to_a_run_that_is_not_running_is_a_problem_that_prints_the_continuation(ready, capsys):
    machine, repo = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    given = a_file(machine, AN_ANSWER)
    assert answer(account["run"], 1, given) == 2
    said = capsys.readouterr().err
    assert "not running" in said.lower(), said
    assert (f"routemark delegate --project {account['project']} --after {account['run']} --instruction {given}"
            in said), said
    assert not (ask_folder_of(machine, account["run"]) / "1" / "answer.txt").exists(), "an answer nobody reads"


def test_when_whether_it_is_running_cannot_be_told_the_answer_is_written_and_that_is_said(ready, capsys):
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    where = machine / "state" / "runs" / account["run"] / "run.json"
    kept = json.loads(where.read_text())
    kept.pop("ended")
    kept["delegate_process"] = {"pid": True, "since": "not a time"}  # a record this machine cannot ask about
    where.write_text(json.dumps(kept))
    assert answer(account["run"], 1, a_file(machine, AN_ANSWER)) == 0
    assert AN_ANSWER in (ask_folder_of(machine, account["run"]) / "1" / "answer.txt").read_text()
    assert "cannot be told" in capsys.readouterr().out


# DELEG-8 and MEAS-9 (his A of 2026-10-13): each command `answer` prints that carries the run on is followed
# by the same with `--new-session`, beside the size the session stands at, where that size is known.


def test_an_answer_to_a_run_that_is_not_running_says_the_same_without_its_session_after_the_continuation(
        ready, capsys):
    from test_meas_9_at_a_runs_end import without_its_session

    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    size = account["last_step"]["input"] + account["last_step"]["cache_read"]
    given = a_file(machine, AN_ANSWER)
    assert answer(account["run"], 1, given) == 2
    said = " ".join(capsys.readouterr().err.split())
    carry_on = f"routemark delegate --project {account['project']} --after {account['run']} --instruction {given}"
    assert f"`{carry_on}`. {without_its_session(carry_on, size)} The delegate is told first" in said, said


def test_an_answer_written_where_the_run_may_have_ended_says_the_same_without_its_session(ready, capsys):
    from test_meas_9_at_a_runs_end import without_its_session

    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    size = account["last_step"]["input"] + account["last_step"]["cache_read"]
    where = machine / "state" / "runs" / account["run"] / "run.json"
    kept = json.loads(where.read_text())
    kept.pop("ended")
    kept["delegate_process"] = {"pid": True, "since": "not a time"}  # a record this machine cannot ask about
    where.write_text(json.dumps(kept))
    assert answer(account["run"], 1, a_file(machine, AN_ANSWER)) == 0
    said = " ".join(capsys.readouterr().out.split())
    carry_on = progress.carry_on_command(account["run"], account["project"])
    assert f"`{carry_on}`. {without_its_session(carry_on, size)} {progress.ANSWER_FILE_SAID}" in said, said


def test_a_run_that_asked_carried_on_without_the_answer_is_told_the_same_without_its_session(ready):
    from test_meas_9_at_a_runs_end import without_its_session

    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    first, _ = go(ready)
    size = first["last_step"]["input"] + first["last_step"]["cache_read"]
    with pytest.raises(Problem) as raised:
        again(ready, first)
    carry_on = progress.carry_on_command(first["run"], first["project"])
    assert f"`{carry_on}`. {without_its_session(carry_on, size)} $ANSWER_FILE stands for" in \
        raised.value.next_action, raised.value.next_action


# --- what the shipped skills tell a Controller ------------------------------------------------------

SHIPPED = Path(__file__).resolve().parents[1] / "src" / "routemark" / "shipped"


def _section_5b() -> str:
    text = (SHIPPED / "routemark" / "REFERENCE.md").read_text()  # F3: the detail moved beside the core
    return " ".join(text[text.index("### 5b."):text.index("### 5c.")].split())


def test_the_loop_skill_answers_a_question_with_routemark_answer_and_never_through_a_review():
    section = _section_5b()
    assert "routemark answer --run <run id> --question <N> --answer <a file holding your answer>" in section
    assert ("routemark delegate --project <the project's directory> --after <run id> --instruction <a file "
            "holding your answer>") in section, "a run that ended after asking is not carried on with the answer"
    assert "never through a `fail` review" in section.lower()
    assert "--finding" not in section and "routemark judge --run" not in section, \
        "5b still sends the answer through a captured, reviewed tree"
    # What the review of Track B pinned stays: a reach outside the copy is refused, never relayed.
    assert "outside its private copy" in section and "never a question to put to the user" in section


def test_the_opencode_skill_says_why_the_ask_folder_is_named_by_its_variable():
    text = (SHIPPED / "routemark-opencode" / "SKILL.md").read_text()
    # The night-2 rewrite (ROU-174, 2026-10-18): where it was read in OpenCode's source moved to its report.
    assert "ROUTEMARK_ASK_DIR" in text and "a delegate that spelt the path out would be refused" in " ".join(
        text.split())
    assert "shell.ts" in (SHIPPED / "routemark-opencode" / "REPORT.md").read_text()


# --- the ask folder goes with the rest of the working area -----------------------------------------


def test_an_open_runs_ask_folder_is_taken_away_when_the_run_is_abandoned(ready):
    from routemark import merge
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    account, _ = go(ready)
    assert ask_folder_of(machine, account["run"]).is_dir()
    merge.abandon(account["run"], say=lambda _: None)
    assert not ask_folder_of(machine, account["run"]).exists(), "the ask folder outlived its run"
    assert record_of(machine, account["run"])["questions"], "the record keeps what was asked"


def test_through_the_launcher_the_harness_is_told_where_the_ask_folder_is_as_well(agent, project_here):
    """The launcher's child starts the harness with the asker's environment: the variable is added after."""
    from test_progress import Delegating
    process, home, _ = agent
    short = home.parent
    going = Delegating(short, project_here, as_json=False)
    run_id = going.run_id()
    assert going.ended() == 0, going.said()
    assert "launcher" in json.loads((home / "runs" / run_id / "run.json").read_text()), "not through the launcher"
    logged = [line for line in (short / "bin" / "harness.log").read_text().splitlines()
              if line.startswith("askdir=")][-1]
    assert logged == f"askdir={(home / 'work' / f'{run_id}.ask').resolve()}"


# --- end to end: the delegate asks, the Controller answers, the delegate carries on -----------------


def test_a_delegate_asks_the_controller_answers_and_the_delegate_carries_on_with_the_answer(ready):
    from test_progress import Delegating
    machine, repo = ready
    fake_conf(machine, ask=f"{A_QUESTION} {SYNTHETIC_KEY}", askwait=str(WITHIN))
    going = Delegating(machine, repo)
    try:
        run_id = going.run_id()
        asked = ask_folder_of(machine, run_id) / "1" / "question.txt"
        until(asked.is_file, "the delegate never asked", within=WITHIN)
        shown = subprocess.run([sys.executable, "-m", "routemark", "progress", "--run", run_id],
                               capture_output=True, text=True, timeout=WITHIN)
        assert A_QUESTION in shown.stdout and SYNTHETIC_KEY not in shown.stdout, shown
        given = a_file(machine, f"{AN_ANSWER} {SYNTHETIC_KEY}")
        done = subprocess.run([sys.executable, "-m", "routemark", "answer", "--run", run_id, "--question", "1",
                               "--answer", str(given)], capture_output=True, text=True, timeout=WITHIN)
        assert done.returncode == 0, done
        assert going.ended() == 0, going.said()
    finally:
        if going.process.poll() is None:
            going.process.kill()
    kept = record_of(machine, run_id)
    (question,) = kept["questions"]
    assert A_QUESTION in question["question"] and AN_ANSWER in question["answer"] and question["answered_at"]
    assert kept["message"].startswith("The answer: " + AN_ANSWER), kept["message"]
    # What Routemark wrote: the record, the log, and the answer. The question file is the delegate's own
    # writing in its own folder, as the copy is, and is not Routemark's to change.
    written = [*(machine / "state" / "runs" / run_id).rglob("*"), ask_folder_of(machine, run_id) / "1" / "answer.txt"]
    everything = "".join(path.read_text(errors="replace") for path in written if path.is_file())
    assert SYNTHETIC_KEY not in everything, "a key in a question or an answer reached what Routemark keeps"


# --- carrying on a run that asked: the answer is the instruction, never a review --------------------


def test_a_run_that_asked_through_its_folder_is_carried_on_with_the_answer_as_its_instruction(ready):
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    first, _ = go(ready)
    fake_conf(machine)
    before = len(log_of(machine))
    second, _ = again(ready, first, instruction=a_file(machine, AN_ANSWER))
    assert second["continued_because"] == {"asked": {"at": first["questions"][0]["at"]}, "instruction": AN_ANSWER}
    assert second["resumed"] is True, "the answer did not go back into the same session"
    given = log_of(machine)[before:].rsplit("task=", 1)[1]
    assert json.dumps(A_QUESTION) in given, "the delegate was not given its own question, quoted"
    assert given.index(A_QUESTION) < given.index(AN_ANSWER) < given.index("The task, for reference"), given
    assert "review" not in record_of(machine, first["run"]), "a review was recorded to get an answer through"


def test_a_run_that_asked_through_its_harness_is_carried_on_with_the_answer_as_its_instruction(ready):
    machine, _ = ready
    fake_conf(machine, refused="cat /Users/someone/.config/pretend-deploy/login.json")
    first, _ = go(ready)
    assert first["asked"], "the fake's refusal is OBS-4's asked"
    fake_conf(machine)
    second, _ = again(ready, first, instruction=a_file(machine, "No. Work only inside your copy."))
    assert second["continued_because"] == {"asked": {"at": first["asked"][-1]["at"]},
                                           "instruction": "No. Work only inside your copy."}


def test_a_run_that_asked_is_never_carried_on_without_the_answer(ready):
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    first, _ = go(ready)
    with pytest.raises(Problem) as raised:
        again(ready, first)
    words = f"{raised.value.message} {raised.value.next_action}"
    assert "asked" in words and f"--after {first['run']} --instruction" in words, words
    assert "Never record a review" in words


def test_a_run_whose_question_was_answered_within_the_run_is_carried_on_with_an_instruction_all_the_same(ready):
    """The founder's "3 - A" of 2026-10-09. Until then this test was named for the rule it pinned,
    that a question answered within the run is no reason to carry it on: the run was refused an
    instruction ("no review that found anything") and needed a review like any other. A real run
    that day showed an answer written after its delegate had stopped waiting is never read, so the
    same answer has to be able to go back. The reason kept says when the question was answered.
    Through the command line: `tests/test_after_b25_q.py`."""
    machine, _ = ready
    fake_conf(machine, ask=A_QUESTION, askwait="1")
    first, _ = go(ready)
    (asked,) = first["questions"]
    answered_at = "2026-10-09T10:41:36+00:00"
    edit_record(machine, first["run"], questions=[{**asked, "answered_at": answered_at, "answer": AN_ANSWER}])
    fake_conf(machine)
    second, _ = again(ready, first, instruction=a_file(machine, "Now do more."))
    assert second["continued_because"] == {"asked": {"at": asked["at"], "answered_at": answered_at},
                                           "instruction": "Now do more."}
    assert "review" not in record_of(machine, first["run"]), "a review was recorded to get an instruction through"


def test_what_a_carried_on_delegate_is_told_about_its_question_goes_through_the_remover(machine):
    given = delegate.instruction_prompt(
        {"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""}, None,
        f"Use {SYNTHETIC_KEY}", asked={"at": "2026-09-24T01:00:00+00:00", "question": f"Which? {SYNTHETIC_KEY}"})
    assert SYNTHETIC_KEY not in given
    assert "you asked" in given.lower() and "2026-09-24T01:00:00+00:00" in given
    assert given.lower().index("you asked") < given.index("Use ") < given.index("The task, for reference")


# --- an EMPTY question file is a fact of its own, never a question "" (F37, 2026-09-25) -------------
#
# On the 0.1.0b6 trial every sandboxed delegate's question arrived as an empty file (zsh could not
# make its here-document's temporary file), and Routemark reported `It asked question 1` with "".
# An empty file is either still being written or a write that failed; it is said as exactly that.

EMPTY_SAID = "question 1's file is there and empty: still being written, or a write that failed"


def an_empty_question_planted(folder: Path, number="1") -> Path:
    where = folder / str(number)
    where.mkdir(parents=True, exist_ok=True)
    (where / "question.txt").write_bytes(b"")
    return where


def test_an_empty_question_file_is_read_as_empty_with_its_time_and_no_words(ready):
    from routemark import asks
    account, folder = _asked_after(ready)
    an_empty_question_planted(folder)
    (one,) = asks.questions_of(account["run"], account)["questions"]
    assert one.get("empty") is True and one["number"] == 1 and one["at"], one
    assert "question" not in one, f"an empty file was read as a question with words: {one!r}"


def test_an_empty_question_is_said_as_empty_by_progress_and_runs_and_the_console_and_can_be_answered(
        ready, running, capsys):
    from routemark import console, runs
    machine, _ = ready
    _, run_id = running()
    where = an_empty_question_planted(_the_ask_folder_once_made(machine, run_id))

    assert cli.main(["progress", "--run", run_id, "--json"]) == 0
    (one,) = json.loads(capsys.readouterr().out)["questions"]
    assert one.get("empty") is True and "question" not in one, one
    line = next(line for line in progress.said(progress.read(run_id)) if "question 1" in line)
    assert EMPTY_SAID in line.lower() and '""' not in line, line
    assert f"routemark answer --run {run_id} --question 1 --answer" in line, line

    assert cli.main(["runs", "--json"]) == 0
    (mine,) = [run for run in json.loads(capsys.readouterr().out)["runs"] if run["run"] == run_id]
    assert mine["waiting"] == [1] and mine["waiting_empty"] == [1], mine
    listed, unreadable = runs.unfinished()
    said = [line for line in runs.said(listed, unreadable) if "question 1" in line.lower()]
    assert said and all(EMPTY_SAID in line.lower() for line in said), said
    assert any(f"routemark answer --run {run_id} --question 1" in line for line in said), said

    (asking,) = [entry for entry in console.attention()["asking"] if entry["run"] == run_id]
    assert asking["empty"] is True and asking["question"] is None, asking
    assert asking["command"].startswith(f"routemark answer --run {run_id} --question 1"), asking

    # The Controller may want to tell the delegate its question arrived empty: that still writes.
    assert answer(run_id, 1, a_file(machine, "Your question arrived empty. Ask it again as 2.")) == 0
    assert (where / "answer.txt").read_text().startswith("Your question arrived empty.")


def test_an_empty_question_on_an_ended_runs_record_is_said_as_empty_with_the_continuation():
    line = progress.question_said({"number": 1, "at": "2026-09-25T10:00:00+00:00", "empty": True},
                                  "20260925T100000-aa11bb", waiting=False, project="/p")
    assert EMPTY_SAID in line.lower() and '""' not in line and "None" not in line, line
    assert "--after 20260925T100000-aa11bb" in line, line

