"""The one-command round (the founder's sitting of 2026-09-30): the Controller's first Routemark call
returns the thing to review.

* Decision 1 (B): a `--task` file not named `.toml` is the task, in its own words; a `.toml` file is
  the contract as before. A file not named `.toml` that is really a contract is refused, the way
  `--hidden` refuses a checks file under the wrong name.
* Decision 2 (A): Routemark tells every delegate the standing rules itself -- deploy nothing live,
  install nothing machine-wide -- beside the asking paragraph. A contract's own `allowed` is said too.
* Decisions 3, 4, 5 (C, A, A): `delegate` and `wait` judge a run that ended having done work, and
  print what `judge` prints after the run's facts; `--no-judge` stops short and prints the `judge`
  line as before. The exit code stays the run's outcome, whatever the checks said.
"""

from __future__ import annotations

import json
import re

import pytest

from routemark import cli, delegate, judge, project
from routemark.errors import Problem
from test_delegate import contract, fake_conf, ready  # noqa: F401  (fixtures)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401


def _a_plain_task(where, text, name="task.txt"):
    path = where / name
    path.write_bytes(text if isinstance(text, bytes) else text.encode())
    return path


# --- 3a. the task as a plain-text file -----------------------------------------------------------


def test_a_task_file_not_named_toml_is_the_task_in_its_own_words(machine):
    read = delegate.read_contract(_a_plain_task(machine, "\n  Add a greeting to greet.py.\n\nThen stop.  \n"))
    assert read == {"task": "Add a greeting to greet.py.\n\nThen stop.", "scope": [], "acceptance": [],
                    "allowed": ""}


def test_a_task_file_of_any_other_name_is_plain_text_too(machine):
    read = delegate.read_contract(_a_plain_task(machine, "Fix the typo in README.md.", name="the-task"))
    assert read["task"] == "Fix the typo in README.md."


def test_plain_text_that_happens_to_parse_as_toml_without_a_task_string_is_still_the_task(machine):
    read = delegate.read_contract(_a_plain_task(machine, "retries = 3\n", name="task.md"))
    assert read["task"] == "retries = 3"


@pytest.mark.parametrize("text", ["", "   \n\t\n"])
def test_an_empty_plain_task_is_the_task_required_problem(machine, text):
    where = _a_plain_task(machine, text)
    with pytest.raises(Problem) as raised:
        delegate.read_contract(where)
    assert "does not say what to do" in raised.value.message
    assert str(where) in raised.value.message


def test_a_plain_task_that_is_not_utf8_is_a_problem_that_names_the_file_and_asks_for_text(machine):
    where = _a_plain_task(machine, b"\xff\xfe\x00W\x00r\x00i\x00t\x00e")
    with pytest.raises(Problem) as raised:
        delegate.read_contract(where)
    said = raised.value.message + " " + raised.value.next_action
    assert str(where) in said
    assert "UTF-8" in said and "as plain UTF-8 text" in raised.value.next_action


def test_a_contract_under_another_name_is_refused_with_the_hidden_checks_refusals_shape(machine):
    where = _a_plain_task(machine, 'task = "Write a greeting."\nallowed = "no network"\n', name="task.txt")
    with pytest.raises(Problem) as raised:
        delegate.read_contract(where)
    assert "is really a contract" in raised.value.message
    assert str(where) in raised.value.message
    assert "name it `.toml` and delegate again" in raised.value.next_action.lower() or \
        "name it .toml and delegate again" in raised.value.next_action.lower()


def test_a_toml_contract_is_read_as_before(machine):
    read = delegate.read_contract(contract(machine, 'task = "Add a greeting."\nscope = ["src"]\n'))
    assert read == {"task": "Add a greeting.", "scope": ["src"], "acceptance": [], "allowed": ""}


def test_the_task_flags_help_says_both_forms_in_one_sentence():
    parser = cli._parser()
    hand = next(action for action in parser._subparsers._group_actions[0].choices["delegate"]._actions
                if "--task" in action.option_strings)
    words = hand.help.lower()
    assert "plain text" in words and ".toml" in words, hand.help


def test_a_plain_text_task_reaches_the_delegate_and_the_record(ready):
    machine, repo = ready
    task = _a_plain_task(machine, "Write a greeting into greeting.txt, in the words of the brief.\n")
    account = delegate.run(repo, task, "opencode", "fakeprovider", "fake-model", say=lambda _: None)
    assert account["contract"] == {"task": "Write a greeting into greeting.txt, in the words of the brief.",
                                   "scope": [], "acceptance": [], "allowed": ""}
    assert account["exit_code"] == 0


# --- 3b. the standing rules, said by Routemark to every delegate ---------------------------------


def test_every_delegate_is_told_the_standing_rules_even_with_no_allowed_line():
    given = delegate.prompt({"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""})
    assert delegate.STANDING in given
    assert "Deploy, publish or release nothing to anything live." in given
    assert "Install nothing on this machine outside the current directory" in given


def test_the_standing_rules_come_after_the_contracts_parts_and_before_the_sandbox_and_asking():
    given = delegate.prompt({"task": "Add a greeting.", "scope": ["src"], "acceptance": ["tests pass"],
                             "allowed": "no network"}, fenced=True)
    assert given.index("Allowed: no network") < given.index(delegate.STANDING)
    assert given.index(delegate.STANDING) < given.index(delegate.SANDBOXED)
    assert given.index(delegate.SANDBOXED) < given.index(delegate.ASKING)


def test_a_second_attempt_is_told_the_standing_rules_in_the_task_for_reference():
    given = delegate.findings_prompt({"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""},
                                     {"verdict": "fail", "findings": [{"text": "no test", "blocking": True}]})
    reference = given.split("The task, for reference:", 1)[1]
    assert delegate.STANDING in reference


# --- 3c. delegate judges by default --------------------------------------------------------------


def _delegate(machine, repo, *more, task=None):
    return ["delegate", "--project", str(repo), "--task", str(task or contract(machine)),
            "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model", *more]


def _the_run(machine) -> dict:
    (record,) = (machine / "state" / "runs").glob("*/run.json")
    return json.loads(record.read_text())


def test_delegate_judges_a_run_that_did_work_and_ends_on_the_merge_command(ready, capsys):
    machine, repo = ready
    code = cli.main(_delegate(machine, repo))
    out = capsys.readouterr().out
    assert code == 0, out
    kept = _the_run(machine)
    run_id = kept["run"]
    assert "judgement" in kept, "delegate did not judge the run"
    lines = out.rstrip().splitlines()
    assert f"routemark judge --run {run_id}" not in lines, out
    # The run's facts first, then a blank line, then the judgement; the verdict and merge last.
    facts_end = next(n for n, line in enumerate(lines) if line.startswith("opencode finished in"))
    judged_at = next(n for n, line in enumerate(lines) if line.startswith("It is written out at"))
    assert facts_end < judged_at, out
    assert "" in lines[facts_end:judged_at], out
    assert f"routemark merge --run {run_id} --verdict pass" in lines[-1], out


def test_the_merge_next_line_is_short_and_carries_both_commands_whole(ready, capsys):
    """Track B2 of the overnight of 2026-10-02, cut 3: the line after the judgement was 702 characters
    a run on the tutor session and is read on every judged run. Its words around the two commands were
    423 characters and are now at most 280, as short as they go without dropping what they state: what
    the user agrees to, that the review is yours, the findings form, and what the two variables stand
    for. The commands stay filled in and whole."""
    machine, repo = ready
    code = cli.main(_delegate(machine, repo))
    out = capsys.readouterr().out
    assert code == 0, out
    kept = _the_run(machine)
    run_id, tree = kept["run"], kept["judgement"]["tree"]
    last = out.rstrip().splitlines()[-1]
    facts = f'--harness "$REVIEWER_HARNESS" --model "$REVIEWER_MODEL" --tree {tree}'
    merge = f"`routemark merge --run {run_id} --verdict pass {facts}`"
    fail = f'`routemark verdict --run {run_id} fail {facts} --blocking "$WHAT_BLOCKS"`'
    assert merge in last and fail in last, last
    words = last.replace(merge, "").replace(fail, "")
    assert len(words) <= 280, f"{len(words)} characters around the commands: {words}"
    assert "once the user agrees" in words.lower(), words
    assert "your review" in words, words
    for said in ("--verdict pass-with-findings", '--finding "..."', '--accept N:"why it does not block"',
                 "$REVIEWER_HARNESS", "$REVIEWER_MODEL", "cannot know", "JUDGE-5"):
        assert said in words, f"{said!r} is gone from: {words}"


def _a_start_commit_holding_a_key(repo):
    """The start commit holds one credential-shaped fixture, built here, never a literal."""
    import subprocess

    (repo / "fixture.py").write_text("EXAMPLE = '" + "sk-" + "a1B2c3D4e5F6g7H8" * 2 + "'\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(repo.parent),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for command in (["add", "-A"], ["commit", "-q", "-m", "a fixture"]):
        subprocess.run(["git", *command], cwd=repo, env=env, check=True, capture_output=True)


def _already_there_lines(out: str) -> list[str]:
    return [line for line in out.splitlines() if "credential-shaped string" in line and "already in" in line]


def test_a_judged_delegate_says_what_was_already_there_once(ready, capsys):
    """Track B2 of the overnight of 2026-10-02, cut 4: "N credential-shaped strings were already in
    <commit>, unchanged" was said twice in one judged `delegate` output, once by the scan when the
    attempt stopped and again by the judgement's own scan. Each command that can run alone keeps its
    own (`delegate --no-judge` at the stop, `judge` at the judgement); a `delegate` that judges says the
    line once, at the stop, where it was said first."""
    machine, repo = ready
    _a_start_commit_holding_a_key(repo)
    code = cli.main(_delegate(machine, repo))
    out = capsys.readouterr().out
    assert code == 0, out
    assert "judgement" in _the_run(machine), out
    assert len(_already_there_lines(out)) == 1, _already_there_lines(out)


def test_delegate_with_no_judge_and_judge_alone_each_still_say_what_was_already_there(ready, capsys):
    machine, repo = ready
    _a_start_commit_holding_a_key(repo)
    cli.main(_delegate(machine, repo, "--no-judge"))
    stopped = capsys.readouterr().out
    assert len(_already_there_lines(stopped)) == 1, stopped
    cli.main(["judge", "--run", _the_run(machine)["run"]])
    judged = capsys.readouterr().out
    assert len(_already_there_lines(judged)) == 1, judged


def test_no_judge_stops_short_and_prints_the_judge_line_last(ready, capsys):
    machine, repo = ready
    code = cli.main(_delegate(machine, repo, "--no-judge"))
    out = capsys.readouterr().out
    assert code == 0, out
    kept = _the_run(machine)
    assert "judgement" not in kept, "delegate judged although told not to"
    assert out.strip().splitlines()[-1] == f"routemark judge --run {kept['run']}", out


def test_delegate_json_carries_the_judgement_under_one_key(ready, capsys):
    machine, repo = ready
    code = cli.main(_delegate(machine, repo, "--json"))
    printed = json.loads(capsys.readouterr().out)
    assert code == 0
    kept = _the_run(machine)
    assert printed["judgement"] == kept["judgement"]
    assert set(printed) - set(kept) == {"log", "read_command", "judgement"} - set(kept)


def test_delegate_json_with_no_judge_has_no_judgement_key(ready, capsys):
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--json", "--no-judge"))
    printed = json.loads(capsys.readouterr().out)
    assert "judgement" not in printed
    assert "judgement" not in _the_run(machine)


def _failing_checks(repo):
    (repo / project.FILE).write_text('containment = "open"\ndata_policy = "unrestricted"\n\n'
                                     '[checks]\ncommands = ["false"]\n')


def test_the_exit_code_is_the_runs_outcome_whatever_the_checks_said(ready, capsys):
    machine, repo = ready
    _failing_checks(repo)
    code = cli.main(_delegate(machine, repo))
    out = capsys.readouterr().out
    assert "exited 1" in out, out
    assert code == 0, out


def test_a_problem_while_judging_is_said_and_the_judge_line_follows(ready, capsys, monkeypatch):
    machine, repo = ready

    def cannot(run_id, say=print):
        raise Problem("The judgement could not be made just now.", "Try it again in a moment.")

    monkeypatch.setattr(judge, "capture", cannot)
    code = cli.main(_delegate(machine, repo))
    said = capsys.readouterr()
    run_id = _the_run(machine)["run"]
    assert code == 0, said
    assert "The judgement could not be made just now." in said.err and "Try it again" in said.err, said
    assert said.out.strip().splitlines()[-1] == f"routemark judge --run {run_id}", said


def test_a_refusal_while_judging_is_said_in_its_form_and_the_judge_line_follows(ready, capsys):
    """DELEG-6 is met at judgement: the delegate wrote the project file. The run itself ended well."""
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text(f"version=999.0.0\nwrites={project.FILE}\n")
    code = cli.main(_delegate(machine, repo))
    said = capsys.readouterr()
    run_id = _the_run(machine)["run"]
    assert code == 0, said
    assert "Routemark stopped (DELEG-6)" in said.err, said
    assert said.out.strip().splitlines()[-1] == f"routemark judge --run {run_id}", said


def test_a_run_that_did_work_and_then_failed_is_judged_and_keeps_its_exit_code(ready, capsys):
    """"Finished or not": the MacBook pilot's run that worked for four minutes and then died."""
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("version=999.0.0\ndies=after-work\n")
    code = cli.main(_delegate(machine, repo))
    out = capsys.readouterr().out
    kept = _the_run(machine)
    assert code == 1, out
    assert "judgement" in kept, out
    assert "routemark abandon" not in out, out
    assert f"routemark merge --run {kept['run']} --verdict pass" in out.rstrip().splitlines()[-1], out


def test_a_run_a_person_stopped_is_not_judged(ready, capsys, monkeypatch):
    """`routemark stop` on the launcher's path records `stopped` and nothing raises: judged, it would be
    a result nobody asked for. It is said as before, with the `judge` line to run when chosen."""
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    stopped = {**_the_run(machine), "stopped": {"at": "2026-09-30T10:00:00+00:00", "by": "the user"}}
    (machine / "state" / "runs" / stopped["run"] / "run.json").write_text(json.dumps(stopped))
    monkeypatch.setattr(delegate, "run", lambda *args, **kwargs: stopped)
    code = cli.main(_delegate(machine, repo))
    out = capsys.readouterr().out
    assert code == 0, out
    assert "judgement" not in _the_run(machine), out
    assert out.strip().splitlines()[-1] == f"routemark judge --run {stopped['run']}", out


def test_a_run_that_did_no_work_is_not_judged(ready, capsys):
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("version=999.0.0\nfail=not-logged-in\n")
    code = cli.main(_delegate(machine, repo))
    out = capsys.readouterr().out
    kept = _the_run(machine)
    assert code == 1, out
    assert "judgement" not in kept
    assert out.strip().splitlines()[-1] == f"routemark abandon --run {kept['run']}", out


def _without_times(text: str) -> str:
    return re.sub(r"in [0-9.]+s\b", "in Ns", text)


def test_delegate_and_judge_print_the_judgement_the_same_way(ready, capsys):
    machine, repo = ready
    cli.main(_delegate(machine, repo))
    delegated = capsys.readouterr().out
    run_id = _the_run(machine)["run"]
    cli.main(["judge", "--run", run_id])
    judged = capsys.readouterr().out
    written_out = judged[judged.index("It is written out at"):]
    assert _without_times(delegated).endswith(_without_times(written_out)), (delegated, judged)


# --- 3c. wait judges the same way ----------------------------------------------------------------


def test_wait_on_a_run_that_ended_having_done_work_judges_it(ready, capsys):
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    run_id = _the_run(machine)["run"]
    code = cli.main(["wait", "--run", run_id])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "judgement" in _the_run(machine), "wait did not judge the run"
    assert "It is written out at" in out, out
    assert f"routemark merge --run {run_id} --verdict pass" in out.rstrip().splitlines()[-1], out


def test_wait_with_no_judge_prints_the_judge_line_and_writes_nothing(ready, capsys):
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    before = _the_run(machine)
    code = cli.main(["wait", "--run", before["run"], "--no-judge"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert _the_run(machine) == before
    assert out.strip().splitlines()[-1] == f"routemark judge --run {before['run']}", out


def test_wait_json_carries_the_judgement(ready, capsys):
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    run_id = _the_run(machine)["run"]
    cli.main(["wait", "--run", run_id, "--json"])
    printed = json.loads(capsys.readouterr().out)
    assert printed["judgement"] == _the_run(machine)["judgement"]


def test_wait_json_with_no_judge_has_no_judgement_key(ready, capsys):
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    run_id = _the_run(machine)["run"]
    cli.main(["wait", "--run", run_id, "--json", "--no-judge"])
    assert "judgement" not in json.loads(capsys.readouterr().out)


def test_wait_keeps_the_runs_exit_code_whatever_the_checks_said(ready, capsys):
    machine, repo = ready
    _failing_checks(repo)
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    code = cli.main(["wait", "--run", _the_run(machine)["run"]])
    out = capsys.readouterr().out
    assert "exited 1" in out, out
    assert code == 0, out


def test_both_commands_have_the_no_judge_flag():
    assert cli._parser().parse_args(["delegate", "--project", "p", "--task", "t", "--no-judge"]).no_judge
    assert cli._parser().parse_args(["wait", "--run", "r", "--no-judge"]).no_judge
    assert not cli._parser().parse_args(["wait", "--run", "r"]).no_judge


def test_a_stop_while_judging_first_says_the_run_ended_and_only_the_judging_stopped(ready, capsys):
    """Review finding 1 (2026-09-30): under a Codex Controller SAFE-2's refusal says "Nothing was started"
    and "run the same command": read after a run that did work, that starts a second delegation. One line
    before the stop's own words says what actually stopped."""
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text(f"version=999.0.0\nwrites={project.FILE}\n")
    code = cli.main(_delegate(machine, repo))
    said = capsys.readouterr()
    run_id = _the_run(machine)["run"]
    assert code == 0, said
    first, rest = said.err.split("\n", 1)
    assert first == f"Run {run_id} ended as said above; only the judging of it stopped here:", said.err
    assert "Routemark stopped (DELEG-6)" in rest, said.err


def test_wait_json_once_judged_has_no_next_to_judge_again(ready, capsys):
    """Review finding 5 (2026-09-30): with the judgement in the document, a `next` that still said
    `judge` would have a JSON reader judge twice. Once judged there is no next command, as
    `delegate --json` has none; with --no-judge it stays the `judge` line."""
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    run_id = _the_run(machine)["run"]
    cli.main(["wait", "--run", run_id, "--json"])
    printed = json.loads(capsys.readouterr().out)
    assert "judgement" in printed and printed["next"] is None, printed
    cli.main(["wait", "--run", run_id, "--json", "--no-judge"])
    assert json.loads(capsys.readouterr().out)["next"] == f"routemark judge --run {run_id}"


def test_delegate_json_whose_judging_stopped_carries_the_judge_line_as_next(ready, capsys):
    """Codex's round (2026-09-30, finding 2): with the judging stopped there was neither a judgement
    nor the filled-in `judge` line in the document. `next` carries it, as `wait --json` does; a
    document with a judgement has no `next`, and one made with --no-judge is as it was."""
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text(f"version=999.0.0\nwrites={project.FILE}\n")
    code = cli.main(_delegate(machine, repo, "--json"))
    said = capsys.readouterr()
    printed = json.loads(said.out)
    run_id = _the_run(machine)["run"]
    assert code == 0, said
    assert "judgement" not in printed and printed["next"] == f"routemark judge --run {run_id}", printed
    assert "Routemark stopped (DELEG-6)" in said.err
    cli.main(_delegate(machine, repo, "--json", "--no-judge"))
    assert "next" not in json.loads(capsys.readouterr().out)


# --- W-9: the end of `delegate` and `wait` says what the delegate asked, as `progress` does ---------


_OUTSIDE_READ = "cat /private/tmp/somewhere-outside/marker.txt"


def _the_asked_line(machine) -> str:
    from routemark import progress

    kept = _the_run(machine)
    told = progress.read(kept["run"])
    assert told["asked"], "the fake's refusal is OBS-4's asked"
    (asked,) = told["asked"]
    return progress.asked_said(asked, told["harness"])


def test_delegate_ends_saying_the_harness_answered_no_for_the_user(ready, capsys):
    machine, repo = ready
    fake_conf(machine, refused=_OUTSIDE_READ)
    cli.main(_delegate(machine, repo, "--no-judge"))
    out = capsys.readouterr().out
    line = _the_asked_line(machine)
    assert "for permission to use" in line and "answered no for the user" in line, line
    assert line in out.splitlines(), out
    assert out.index(line) < out.index(f"routemark judge --run {_the_run(machine)['run']}"), out


def test_wait_ends_saying_the_harness_answered_no_for_the_user(ready, capsys):
    machine, repo = ready
    fake_conf(machine, refused=_OUTSIDE_READ)
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    assert cli.main(["wait", "--run", _the_run(machine)["run"], "--no-judge"]) == 0
    out = capsys.readouterr().out
    assert _the_asked_line(machine) in out.splitlines(), out


def test_a_run_that_asked_nothing_ends_as_before(ready, capsys):
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    out = capsys.readouterr().out
    assert "for permission to use" not in out and "answered no for the user" not in out, out
