"""FIX-2, FIX-6, DISC-2: Routemark states what it saw and names no cause; the Controller concludes.

The founder's option A (docs/decisions/who-concludes.md, 2026-09-24). A run that
fails, or ends having done no work, is said as its facts: the exit code, whether
it did work, the harness's own error in its own words, how its last step ended,
what it said last on standard error, and where the full record is -- the kept
log, and the harness's own read command, printed and never run. No category, no
advice picked from words, and no attribution Routemark made by itself.

Three shapes the result of this round has to be able to show, each taken from a
real night: a quota after work (the rounds 2 and 3 dogfood), a run that did no
work and exited 0 (Prime's provider refusal), and a harness that is not there.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from routemark import project
from test_delegate import contract, go, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

WITHIN = 60
QUOTA_WORDS = "You've reached your 5-hour usage limit."


def fake_conf(machine, **settings):
    (machine / "bin" / "fake.conf").write_text(
        "".join(f"{name}={value}\n" for name, value in settings.items() if value is not None))


def routemark(*argv, check=None):
    done = subprocess.run([sys.executable, "-m", "routemark", *argv], capture_output=True, text=True,
                          timeout=WITHIN, env=dict(os.environ))
    if check is not None:
        assert done.returncode == check, done.stdout + done.stderr
    return done


def delegate_said(ready, *extra):
    """`routemark delegate` as a person meets it: its closing lines, not `--json`."""
    machine, repo = ready
    task = contract(machine)
    return routemark("delegate", "--project", str(repo), "--task", str(task), "--harness", "opencode",
                     "--provider", "fakeprovider", "--model", "fake-model", *extra)


def the_run(done) -> str:
    line = next(line for line in (done.stdout + done.stderr).splitlines() if line.startswith("Run "))
    return line.split()[1].rstrip(".")


def record(machine, run_id) -> dict:
    return json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())


NO_CAUSE_WORDS = ("not-logged-in", "provider-key", "quota-or-rate-limit", "model-unavailable",
                  "no-network", "harness-missing-or-broken", "as Routemark reads it")


# --- (i) a quota after work --------------------------------------------------


def test_a_quota_after_work_is_said_as_its_facts_and_judge_comes_first(ready):
    machine, _ = ready
    fake_conf(machine, **{"fail": "quota-after-work"})
    done = delegate_said(ready, "--no-judge")  # judged by default: tests/test_delegate_one_command.py
    said = done.stdout
    assert done.returncode == 1, said + done.stderr
    run_id = the_run(done)
    assert "exited 1" in said
    assert "It did work" in said
    assert f'opencode\'s own error: APIError, status 403: "{QUOTA_WORDS}' in said, said
    assert f"routemark judge --run {run_id}" in said
    assert "routemark abandon" not in said, "a run that did work was offered abandon"
    assert str(machine / "state" / "runs" / run_id / "output.log") in said
    assert "opencode export ses_fake" in said and "jq -c" in said
    assert "never runs it" in said
    for word in NO_CAUSE_WORDS:
        assert word not in said, f"a cause was named: {word!r}"
    kept = record(machine, run_id)
    assert "diagnosis" not in kept and "attribution" not in kept
    assert kept["harness_error"] == {"name": "APIError", "status": 403,
                                     "message": kept["harness_error"]["message"]}
    assert kept["harness_error"]["message"].startswith(QUOTA_WORDS)


def test_progress_says_the_same_facts_and_json_carries_them_as_command_output(ready):
    machine, _ = ready
    fake_conf(machine, **{"fail": "quota-after-work"})
    run_id = the_run(delegate_said(ready))
    plain = routemark("progress", "--run", run_id, check=0).stdout
    assert f'opencode\'s own error: APIError, status 403: "{QUOTA_WORDS}' in plain, plain
    assert "exited 1" in plain and "It did work" in plain
    assert "opencode export ses_fake" in plain
    assert "routemark attribute --run" in plain, "the Controller is not told how to record whose it was"
    told = json.loads(routemark("progress", "--run", run_id, "--json", check=0).stdout)
    assert told["exit_code"] == 1 and told["did_work"] is True and told["failed"] is True
    assert told["harness_error"]["status"] == 403
    assert told["log"] == str(machine / "state" / "runs" / run_id / "output.log")
    # F30: the printed command exports to a temp file first, then jq reads the file -- a piped
    # `opencode export | jq` truncates at 64 KB on OpenCode 1.18.32 (measured).
    assert told["read_command"].startswith("f=$(mktemp \"${TMPDIR:-/tmp}/routemark-export.XXXXXX\") && opencode export ses_fake")
    assert told["last_step"]["reason"] == "stop"


# --- (ii) no work, and exit 0 --------------------------------------------------


def test_a_run_that_did_no_work_and_exited_0_failed_and_is_said_so(ready):
    """FIX-2: "fails, or ends having done no work". No words decide it; the facts do."""
    machine, _ = ready
    fake_conf(machine, fail="quiet-exit-0")
    done = delegate_said(ready)
    said = done.stdout
    assert done.returncode == 1, said + done.stderr
    run_id = the_run(done)
    assert "exited 0" in said and "did no work" in said
    assert f"routemark abandon --run {run_id}" in said
    assert "routemark delegate --project" in said, "the retry is not printed filled in"
    for word in NO_CAUSE_WORDS:
        assert word not in said
    kept = record(machine, run_id)
    assert "diagnosis" not in kept and "attribution" not in kept
    assert not (machine / "state" / "used").exists() or not list((machine / "state" / "used").iterdir()), \
        "a run that did no work was remembered as real work (DISC-2)"


def test_what_a_harness_said_on_standard_error_is_quoted_as_data(ready):
    machine, _ = ready
    fake_conf(machine, fail="not-logged-in")
    done = delegate_said(ready)
    run_id = the_run(done)
    assert "exited 1" in done.stdout and "did no work" in done.stdout
    assert "\"Error: not authenticated. Run 'opencode auth login'.\"" in done.stdout, done.stdout
    assert record(machine, run_id)["said_on_stderr"] == ["Error: not authenticated. Run 'opencode auth login'."]
    for word in NO_CAUSE_WORDS:
        assert word not in done.stdout


# --- (iii) a harness that is not there ----------------------------------------


def test_a_harness_that_is_not_there_is_said_as_what_it_is_with_what_to_do(machine, repo):
    project.create(repo)
    done = routemark("delegate", "--project", str(repo), "--task", str(contract(machine)), "--harness",
                     "opencode", "--provider", "fakeprovider", "--model", "fake-model")
    said = done.stdout
    assert done.returncode == 1, said + done.stderr
    run_id = the_run(done)
    assert "opencode was not found on this machine's PATH, so nothing was started." in said, said
    assert "routemark discover" in said and "routemark-opencode" in said
    assert f"routemark abandon --run {run_id}" in said
    assert "The kept log:" not in said, "a log that was never written was pointed at"
    kept = record(machine, run_id)
    assert kept["harness_not_found"] is True and "diagnosis" not in kept and "attribution" not in kept


def test_a_harness_that_worked_here_before_and_is_gone_is_said_with_when(ready):
    """DISC-2: Routemark's own memory of real work, said beside the fact the harness is gone."""
    machine, _ = ready
    go(ready)
    (machine / "bin" / "opencode").unlink()
    done = delegate_said(ready)
    assert "This machine used opencode for real work before, last on " in done.stdout, done.stdout


# --- the facts of a last step, and a log line that could not be read -----------


def test_a_last_step_that_produced_output_and_neither_said_nor_called_is_said_in_one_line(ready):
    """The 62-second continuation: 1,080 output tokens, reason "stop", no text and no tool call."""
    machine, _ = ready
    fake_conf(machine, silent="yes")
    account, _ = go(ready)
    plain = routemark("progress", "--run", account["run"], check=0).stdout
    assert ('Its last step ended "stop" with 45 output token(s). That step produced output and '
            "neither said anything nor called a tool.") in plain, plain


def test_progress_says_how_many_lines_of_the_kept_log_could_not_be_read(ready):
    machine, _ = ready
    account, _ = go(ready)
    log = machine / "state" / "runs" / account["run"] / "output.log"
    log.write_text('{"type":"text","part":{"text":"a \\[removed]"}}\n' + log.read_text())
    plain = routemark("progress", "--run", account["run"], check=0).stdout
    assert "1 line(s) of the kept log looked like opencode's events and could not be read" in plain, plain


def test_a_run_that_worked_prints_where_its_record_is_and_no_failure_words(ready):
    account, _ = go(ready)
    plain = routemark("progress", "--run", account["run"], check=0).stdout
    assert "opencode export ses_fake" in plain and "output.log" in plain
    assert "routemark attribute" not in plain and "names no cause" not in plain


# --- the harness's own record, and a sandboxed chain's -------------------------


def test_a_sandboxed_chains_read_command_points_at_its_private_home_and_says_it_goes_with_the_box(ready):
    from routemark import judge, progress, state

    go(ready)  # a state home with a working area in it
    run_id = state.new_run_id()
    box = judge.the_box_of(run_id)
    box.mkdir()
    command, boxed = progress.read_command_for("opencode", "ses_abc", run_id)
    assert boxed is True
    # F30: the env prefix sits immediately before `opencode`, never before the mktemp step --
    # `mktemp` writes to the user's own temp, not the sandboxed home.
    assert command.startswith(
        f"f=$(mktemp \"${{TMPDIR:-/tmp}}/routemark-export.XXXXXX\") && XDG_DATA_HOME={box / 'home'}/.local/share opencode export ses_abc")
    lines = progress.read_command_said("opencode", command, boxed)
    assert "read it before merge or abandon: it goes with the box" in " ".join(lines)
    open_one, boxed = progress.read_command_for("opencode", "ses_abc", state.new_run_id())
    assert boxed is False and open_one.startswith("f=$(mktemp \"${TMPDIR:-/tmp}/routemark-export.XXXXXX\") && opencode export ses_abc")
    assert progress.read_command_for("no-such-harness", "ses_abc", run_id) == (None, False)


def test_the_read_command_exports_to_a_file_before_jq_reads_it(ready):
    """F30: a piped `opencode export | jq` was cut at a 64 KB boundary on OpenCode 1.18.32,
    measured twice on one session (65,536 and 131,072 bytes of a 430,083-byte record), and `jq`
    then said "parse error: Unfinished string at EOF". The printed command now exports to a
    temporary file first and runs jq on the file, so the whole record is read.
    """
    from routemark import progress

    command, boxed = progress.read_command_for("opencode", "ses_abc", "not-a-real-run-id")
    assert boxed is False
    assert command.startswith("f=$(mktemp \"${TMPDIR:-/tmp}/routemark-export.XXXXXX\") && ")
    assert 'opencode export ses_abc > "$f"' in command
    assert 'jq -c' in command and command.rstrip().endswith('"$f"; s=$?; rm -f "$f"; (exit $s)')
    # No shell pipe carries the export's output to jq any more (jq's own filter has pipes in it,
    # so check the export step alone and that a redirect, not a pipe, closes it).
    export_step = command.split(" && ")[1]
    assert "|" not in export_step and export_step.rstrip().endswith('"$f"')


def test_disk_sessions_prints_the_read_command_beside_the_delete_command(ready):
    go(ready)
    plain = routemark("disk", "--sessions", check=0).stdout
    assert "forget it: opencode session delete ses_fake" in plain
    # F30: the printed read command exports to a temp file first (see test_the_read_command_...).
    assert "read it: f=$(mktemp \"${TMPDIR:-/tmp}/routemark-export.XXXXXX\") && opencode export ses_fake" in plain, plain
    rows = json.loads(routemark("disk", "--sessions", "--json", check=0).stdout)
    assert rows[0]["read"].startswith("f=$(mktemp \"${TMPDIR:-/tmp}/routemark-export.XXXXXX\") && opencode export ses_fake")


# --- whose failure: the Controller's alone (FIX-6) ------------------------------


def test_a_failure_is_attributed_only_by_the_controller(ready):
    from routemark import delegate

    machine, _ = ready
    fake_conf(machine, fail="quiet-exit-0")
    account, _ = go(ready)
    assert "attribution" not in record(machine, account["run"])
    delegate.attribute(account["run"], "environment", "the provider refused the model", say=lambda _: None)
    kept = record(machine, account["run"])
    assert kept["attribution"] == "environment" and kept["attributed"]["by"] == "the Controller"


def test_a_run_that_worked_has_nothing_to_attribute(ready):
    from routemark import delegate
    from routemark.errors import Problem

    account, _ = go(ready)
    with pytest.raises(Problem):
        delegate.attribute(account["run"], "delegate", "why not", say=lambda _: None)


def _skill_text(name: str, file: str = "SKILL.md") -> str:
    from routemark import skills

    return " ".join((skills.packaged_dir() / name / file).read_text().split())


def _everything_shipped_for(name: str) -> str:
    """F3: the loop skill is a core and a REFERENCE.md beside it; nothing in either may lag."""
    from routemark import skills

    return " ".join(" ".join(path.read_text().split())
                    for path in sorted((skills.packaged_dir() / name).glob("*.md")))


def test_the_skills_say_routemark_names_no_cause_and_the_controller_attributes():
    """Guidance moves with the fix: no shipped skill still says Routemark sorts or attributes."""
    for name in ("routemark", "routemark-fix", "routemark-opencode", "routemark-prime", "routemark-pi",
                 "routemark-codex"):
        text = _everything_shipped_for(name)
        for old in ("sorts a failure", "sorts the failure", "Read the diagnosis", "`not-logged-in`",
                    "`quota-or-rate-limit`", "already recorded as the environment's", "diagnoses the delegation"):
            assert old not in text, f"{name} still says {old!r}"
    for name, file in (("routemark", "REFERENCE.md"), ("routemark-fix", "SKILL.md")):
        text = _skill_text(name, file)
        assert "Routemark names no cause" in text, name
        assert "Routemark attributes nothing by itself" in text, name
        assert "output.log" in text, f"{name} does not say where the kept log is"


def test_the_fix_skill_lists_the_usual_causes_with_what_to_do_about_each():
    """FIX-2: "The loop skill lists the usual causes ... with what to do about each"."""
    text = _skill_text("routemark-fix")
    for cause in ("Not logged in.", "Provider key missing or rejected.", "Model not available.",
                  "Harness missing or broken.", "No network.", "Out of quota or rate limited."):
        assert f"**{cause}**" in text, cause


def test_the_harness_skills_say_how_to_read_their_own_record_narrowly():
    for name in ("routemark-opencode", "routemark-prime", "routemark-pi"):
        text = _skill_text(name)
        assert "Never dump the whole" in text, name
        assert "never browse" in text.lower(), name
        assert "never paste a raw value" in text.lower(), name
    assert "read it before merge or abandon" in _skill_text("routemark-opencode").lower()
    assert "never a `prime-agent` subcommand" in _skill_text("routemark-prime")
    assert "never a `pi` subcommand" in _skill_text("routemark-pi")


def test_an_attempt_that_ended_before_the_harness_keeps_routemarks_words_and_blames_nobody(ready, monkeypatch):
    from routemark import asks, delegate
    from routemark.errors import Problem

    machine, _ = ready

    def cannot(run_id, account):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(asks, "made_for", cannot)
    with pytest.raises(Problem):
        go(ready)
    (run_id,) = [path.name for path in (machine / "state" / "runs").iterdir()]
    kept = record(machine, run_id)
    assert "No space left on device" in kept["before_the_harness"]
    assert "attribution" not in kept and "diagnosis" not in kept
    from routemark import diagnose
    assert diagnose.failed(kept) is True
    del delegate
