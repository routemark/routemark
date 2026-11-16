"""Track A1 of the round of 2026-10-05: every printed command pastes, in `stop`, `cli`, `delegate`,
`progress` and `asks`.

The founder's decision 2 of 2026-10-03, evening, A: "one sweep to named blanks in capitals, as `merge`
already prints `"$REVIEWER_HARNESS"`". A placeholder in angle brackets is a redirect to a shell: the
line is a syntax error, or worse, it runs and records the placeholder as the value. A value only the
user or the Controller can choose is a shell variable in capitals inside double quotes, and the
sentence beside the command says what it stands for; whatever Routemark knows is filled in.

The test of a printed command (the round's `common.md`): it parses (`sh -n -c`) AND no token of it,
split the way a shell splits punctuation, is a shell operator outside quotes. `sh -n` alone is not
enough: `--harness <name> --provider x` parses, as two redirects.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
from pathlib import Path

import pytest

from routemark import cli, delegate, judge, progress, skills, state, stop
from routemark.errors import Problem
from test_delegate import again, go, ready, reviewed  # noqa: F401  (fixtures and helpers)
from test_discover import machine  # noqa: F401  (fixture)
from test_launcher import short  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)
from test_x_exact_commands import spaced  # noqa: F401  (fixture)

RUN = "20261005T000000-a1a1a1"
OPERATORS = set("<>|();&")


def pastes(command: str) -> str:
    """The test of a printed command: it parses, and it holds no shell operator outside quotes."""
    done = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
    assert done.returncode == 0, f"{command!r} does not parse: {done.stderr}"
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    operators = [token for token in lexer if token and set(token) <= OPERATORS]
    assert not operators, f"{command!r} holds {operators} outside quotes"
    return command


def commands_in(text: str) -> list[str]:
    """Every `routemark ...` command printed between backticks."""
    found = re.findall(r"`(routemark [^`]*)`", " ".join(text.split()))
    assert found, f"no command in {text!r}"
    return found


def all_paste(text: str) -> list[str]:
    return [pastes(command) for command in commands_in(text)]


# --- 1. the continuation with a new instruction -----------------------------------------------------


def test_a_change_of_course_names_the_instruction_file_as_a_blank_and_fills_in_the_project():
    account = {"run": RUN, "project": "/a project/here"}
    command = pastes(stop._a_change_of_course(RUN, account))
    assert command == (f"routemark delegate --project '/a project/here' --after {RUN} "
                       '--instruction "$INSTRUCTION_FILE"'), command
    said = stop._the_blanks_in_a_change_of_course(account)
    assert "$INSTRUCTION_FILE stands for" in said and "$PROJECT_FOLDER" not in said, said


def test_a_change_of_course_with_no_project_on_the_record_names_the_project_folder_as_a_blank():
    account = {"run": RUN}
    command = pastes(stop._a_change_of_course(RUN, account))
    assert command == f'routemark delegate --project "$PROJECT_FOLDER" --after {RUN} --instruction "$INSTRUCTION_FILE"'
    said = stop._the_blanks_in_a_change_of_course(account)
    assert "$INSTRUCTION_FILE" in said and "$PROJECT_FOLDER" in said, said


A_STOP = {"at": "2026-10-05T01:00:00+00:00", "by": "SIGINT"}


def _stopped_after_work(**more) -> dict:
    return {"run": RUN, "project": "/a project", "harness": "opencode", "session": "ses_1",
            "interrupted": A_STOP, **more}


def test_the_delegates_own_words_after_a_stop_offer_a_change_of_course_that_pastes():
    message, then = delegate._what_a_stop_by_hand_says(_stopped_after_work())
    commands = all_paste(then)
    assert any('--instruction "$INSTRUCTION_FILE"' in command for command in commands), commands
    assert "$INSTRUCTION_FILE stands for" in then, then


def test_waits_words_after_a_stop_by_hand_offer_a_change_of_course_that_pastes():
    account = _stopped_after_work()
    _, then = cli._the_stop_by_hand_said(account, account["interrupted"])
    commands = all_paste(then)
    assert any('--instruction "$INSTRUCTION_FILE"' in command for command in commands), commands
    assert "$INSTRUCTION_FILE stands for" in then, then


# --- 1 and 2. a question: answered while it waits, carried on once the run has ended ----------------


A_QUESTION = {"number": 1, "at": "2026-10-05T01:00:00+00:00", "question": "Which file?"}


def test_a_waiting_question_prints_an_answer_line_that_pastes():
    said = progress.question_said(A_QUESTION, RUN, waiting=True, project="/a project")
    (command,) = all_paste(said)
    assert command == f'routemark answer --run {RUN} --question 1 --answer "$ANSWER_FILE"', command
    assert "$ANSWER_FILE stands for" in said, said


@pytest.mark.parametrize("project", ["/a project", None])
def test_a_question_on_a_run_that_ended_prints_a_carry_on_line_that_pastes(project):
    said = progress.question_said(A_QUESTION, RUN, waiting=False, project=project)
    (command,) = all_paste(said)
    where = "'/a project'" if project else '"$PROJECT_FOLDER"'
    assert command == f'routemark delegate --project {where} --after {RUN} --instruction "$ANSWER_FILE"', command
    assert "$ANSWER_FILE stands for" in said, said
    assert ("$PROJECT_FOLDER for the project's folder" in said) == (project is None), said


def _a_record(**fields) -> Path:
    record_dir = state.open_home() / "runs" / RUN
    record_dir.mkdir(parents=True, exist_ok=True)
    (record_dir / "run.json").write_text(json.dumps({"run": RUN, "harness": "opencode", **fields}))
    return record_dir


def test_an_answer_that_cannot_be_used_prints_the_same_file_typed(short, capsys):
    answer = short / "my answer.txt"  # not there
    assert cli.main(["answer", "--run", RUN, "--question", "2", "--answer", str(answer)]) == 2
    said = capsys.readouterr().err
    (command,) = all_paste(said)
    assert command == f"routemark answer --run {RUN} --question 2 --answer {shlex.quote(str(answer))}", said


def test_an_answer_left_blank_prints_the_answer_file_as_a_blank_not_an_empty_path(short, capsys):
    """`--answer "$ANSWER_FILE"` pasted with the variable unset: there is no typed file to rewrite."""
    assert cli.main(["answer", "--run", RUN, "--question", "1", "--answer", ""]) == 2
    said = capsys.readouterr().err
    (command,) = all_paste(said)
    assert command == f'routemark answer --run {RUN} --question 1 --answer "$ANSWER_FILE"', said
    assert "$ANSWER_FILE stands for" in said, said


def test_a_question_number_not_written_plainly_names_the_run_it_was_given(short, capsys):
    answer = short / "answer.txt"
    answer.write_text("the first one\n")
    assert cli.main(["answer", "--run", RUN, "--question", "one", "--answer", str(answer)]) == 2
    said = capsys.readouterr().err
    (command,) = all_paste(said)
    assert command == f"routemark progress --run {RUN}", said


def test_an_answer_to_a_run_that_ended_with_no_project_on_its_record_prints_a_carry_on_that_pastes(short, capsys):
    _a_record(ended="2026-10-05T01:05:00+00:00")
    answer = short / "my answer.txt"
    answer.write_text("the first one\n")
    assert cli.main(["answer", "--run", RUN, "--question", "1", "--answer", str(answer)]) == 2
    said = capsys.readouterr().err
    (command,) = all_paste(said)
    assert command == (f'routemark delegate --project "$PROJECT_FOLDER" --after {RUN} --instruction '
                       f"{shlex.quote(str(answer))}"), said
    assert "$PROJECT_FOLDER stands for" in said, said


# --- 1. the stops of a continuation ------------------------------------------------------------------


def _carry_on_refused(earlier: dict, instruction: dict | None) -> Problem:
    with pytest.raises(Problem) as raised:
        delegate._the_reason_to_carry_on(RUN, earlier, instruction)
    return raised.value


@pytest.mark.parametrize("project", ["/a project", None])
def test_a_stopped_run_given_no_instruction_prints_a_continuation_that_pastes(project):
    earlier = _stopped_after_work(**({} if project else {"project": None}))
    told = _carry_on_refused(earlier, None).next_action
    (command,) = all_paste(told)
    assert command.endswith('--instruction "$INSTRUCTION_FILE"'), command
    assert "$INSTRUCTION_FILE stands for" in told, told
    assert ('--project "$PROJECT_FOLDER"' in command) == (project is None), command
    assert ("$PROJECT_FOLDER for the project's folder" in told) == (project is None), told


def test_a_run_whose_delegate_asked_given_no_answer_prints_a_continuation_that_pastes():
    earlier = {"run": RUN, "project": "/a project", "harness": "opencode",
               "questions": [{"number": 1, "at": "2026-10-05T01:00:00+00:00", "question": "Which?"}]}
    told = _carry_on_refused(earlier, None).next_action
    (command,) = all_paste(told)
    assert command == f"routemark delegate --project '/a project' --after {RUN} --instruction \"$ANSWER_FILE\""
    assert "$ANSWER_FILE stands for" in told, told


def test_an_instruction_that_cannot_be_used_prints_the_same_file_typed(short):
    typed = short / "my instruction.txt"
    told = _carry_on_refused(_stopped_after_work(), delegate.read_instruction(typed)).next_action
    (command,) = all_paste(told)
    assert command == (f"routemark delegate --project '/a project' --after {RUN} --instruction "
                       f"{shlex.quote(str(typed))}"), command


def test_a_run_with_nothing_to_send_back_prints_a_verdict_line_with_named_blanks():
    told = _carry_on_refused({"run": RUN, "project": "/a project", "harness": "opencode"}, None).next_action
    judge_line, verdict_line = all_paste(told)
    assert judge_line == f"routemark judge --run {RUN}"
    assert verdict_line == (f'routemark verdict --run {RUN} fail --harness "$REVIEWER_HARNESS" --model '
                            '"$REVIEWER_MODEL" --tree "$JUDGED_TREE" --blocking "$WHAT_BLOCKS"'), verdict_line
    for blank in ("$REVIEWER_HARNESS", "$REVIEWER_MODEL", "$JUDGED_TREE", "$WHAT_BLOCKS"):
        assert told.count(blank) >= 2, f"{blank} is not said in words beside the command: {told}"


# --- 3. the attribute line ---------------------------------------------------------------------------


def test_the_attribute_line_pastes_and_says_its_two_blanks():
    said = progress.attribute_line(RUN)
    (command,) = all_paste(said)
    assert command == f'routemark attribute --run {RUN} "$WHOSE" --reason "$WHY"', command
    assert "delegate, routemark, contract or environment" in said, said
    assert "$WHOSE stands for" in said and "$WHY" in said.split(f"`{command}`")[1], said


def test_an_attribution_with_no_name_prints_the_whole_command_with_your_name_as_a_blank(capsys):
    assert cli.main(["attribute", "--run", RUN, "delegate", "--reason", "it ignored the task", "--by", " "]) == 2
    said = capsys.readouterr().err
    (command,) = all_paste(said)
    assert command == (f"routemark attribute --run {RUN} delegate --reason 'it ignored the task' "
                       '--by "$YOUR_NAME"'), command
    assert "$YOUR_NAME stands for" in said, said


def _a_failed_review_said(ready, capsys, drop_the_project=False) -> tuple[str, str]:
    machine, _ = ready
    account, _ = go(ready)
    found = judge.capture(account["run"], say=lambda _: None)
    if drop_the_project:
        kept = machine / "state" / "runs" / account["run"] / "run.json"
        kept.write_text(json.dumps({**json.loads(kept.read_text()), "project": None}))
    capsys.readouterr()
    assert cli.main(["verdict", "--run", account["run"], "fail", "--harness", "opencode", "--model", "a-reviewer",
                     "--tree", found["tree"], "--blocking", "the greeting is wrong"]) == 0
    return account["run"], capsys.readouterr().out


def test_a_failed_review_names_the_attribute_blanks_as_the_attribute_line_does(ready, capsys):
    run, out = _a_failed_review_said(ready, capsys)
    # The third is the carry-on without its session, beside its size (DELEG-8, MEAS-9: his A of 2026-10-13).
    attribute, carry_on, without = all_paste(out)
    assert attribute == f'routemark attribute --run {run} "$WHOSE" --reason "$WHY"', attribute
    assert without == f"{carry_on} --new-session", without
    assert "$WHOSE stands for" in out and "$WHY for what the record showed" in out, out


def test_a_failed_review_asks_whose_it_was_that_the_work_was_sent_back_never_whose_failure(ready, capsys):
    """The report build (ROU-107, the founder's 1 A of 2026-10-08): an attempt its own review sent back is not a
    failure, so the line after a review that said fail does not call it one."""
    _, out = _a_failed_review_said(ready, capsys)
    assert "failure" not in out, out
    assert "sent the work back" in out, out


def test_a_failed_review_with_no_project_names_the_project_folder_as_every_line_does(ready, capsys):
    run, out = _a_failed_review_said(ready, capsys, drop_the_project=True)
    _, carry_on, without = all_paste(out)
    assert carry_on == f'routemark delegate --project "$PROJECT_FOLDER" --after {run}', carry_on
    assert without == f"{carry_on} --new-session", without
    assert "$PROJECT_FOLDER stands for" in out, out


# --- 4. the try line and the three names -------------------------------------------------------------


def test_no_combination_anywhere_prints_a_try_line_that_pastes(spaced, capsys):
    repo, task = spaced
    assert cli.main(["delegate", "--project", str(repo), "--task", str(task)]) == 2
    said = capsys.readouterr().err
    commands = all_paste(said)
    assert set(commands) == {"routemark discover",
                             'routemark try --harness "$HARNESS" --provider "$PROVIDER" --model "$MODEL"'}, commands
    assert "$HARNESS, $PROVIDER and $MODEL stand for" in said, said


def test_some_of_the_three_names_print_a_delegate_line_with_the_others_as_blanks(spaced, capsys):
    repo, task = spaced
    assert cli.main(["delegate", "--project", str(repo), "--task", str(task), "--harness", "opencode"]) == 2
    said = capsys.readouterr().err
    all_three, none_of_them = all_paste(said)
    assert all_three == (f"routemark delegate --project {shlex.quote(str(repo))} --task {shlex.quote(str(task))} "
                         '--harness opencode --provider "$PROVIDER" --model "$MODEL"'), all_three
    assert "$PROVIDER and $MODEL stand for" in said and "$HARNESS" not in said, said


def test_a_checks_file_named_as_a_script_on_a_continuation_prints_the_continuation(ready):
    machine, _ = ready
    earlier = reviewed(ready)
    misnamed = machine / "hidden checks.txt"
    misnamed.write_text('commands = ["true"]\n')
    with pytest.raises(Problem) as raised:
        again(ready, earlier, hidden=misnamed)
    # Since b33 the same command with --new-session follows a carry-on command where the session's size is
    # known (progress.without_its_session_said); here the earlier run carries a size, so two commands paste.
    command, *without = all_paste(raised.value.next_action)
    assert f"--after {earlier['run']}" in command and "--task" not in command, command
    assert f"--hidden {shlex.quote(str(misnamed) + '.toml')}" in command, command
    assert without in ([], [command + " --new-session"]), without


# --- 6. anything else printed: the skills check's own stop ---------------------------------------------


def test_the_skills_check_names_a_help_command_that_pastes(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(skills, "check", lambda path: {
        "checked": 1, "skills": ["x"],
        "failures": [{"file": "x/SKILL.md", "line": 1, "text": "routemark nothing", "why": "no such command"}]})
    assert cli.main(["skills", "check", str(tmp_path)]) == 2
    said = capsys.readouterr()
    all_paste(said.err)


def test_the_test_of_a_printed_command_catches_an_angle_bracket():
    """The check above, shown to fail on the shape it is there to keep out."""
    with pytest.raises(AssertionError):
        pastes("routemark try --harness <name> --provider x")
    with pytest.raises(AssertionError):
        pastes("routemark answer --run X --question 1 --answer <a file holding your answer>")
    assert judge.RUN_ID.fullmatch(RUN)
