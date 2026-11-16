"""DELEG-4, FIX-4, DISC-1, DECIDE-3, MEAS-1: the effort level, an optional fourth part of a delegate's name.

The founder's decisions of 2026-10-18 (the Pi round, 3 A to 6 A): `--effort LEVEL` on `delegate` and
`try`, passed to the harness's own flag as the user spelt it; recorded on the run as `effort`, and as
`effort_applied` where the harness's own machine-readable events say the level it used; the used map,
the track record and the console keyed on four names; nothing new leaves the machine (the summary
stays format 5). Routemark names no levels and validates none: a level the harness or the provider
refuses is their answer, stated with the other facts of a failure, never a stop of Routemark's.
"""

from __future__ import annotations

import inspect
import json
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import credentials, discover, state  # noqa: E402
from routemark import harnesses  # noqa: E402
from routemark.errors import Problem  # noqa: E402
from routemark.harnesses import opencode  # noqa: E402

SECRET = "sk-test-" + ("e" * 40)  # synthetic: a key pasted where a level belongs


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _a_project(machine):
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _the_harness_was_asked_for(machine) -> list[str]:
    """Each `run`'s arguments, as the fake harness itself logged them: asked of the harness."""
    return [line[len("args="):] for line in machine.harness_log().splitlines() if line.startswith("args=")]


def _the_record(machine, run_id) -> dict:
    return json.loads((machine.state / "runs" / run_id / "run.json").read_text())


# --- the contract (C1, C2): the adapter's `command()` and `read()` -----------------------------------


def test_the_contract_names_the_level_on_command_and_the_applied_level_on_read():
    told = harnesses.__doc__
    assert "command(executable, task, provider, model, session=None, effort=None)" in told
    assert '"effort_applied"' in told


def test_opencode_without_a_level_runs_exactly_the_command_it_always_ran():
    for session in (None, "ses_0123456789"):
        for sandboxed in (False, True):
            before = opencode.command("opencode", "a task", "fakeprovider", "fake-model",
                                      session=session, sandboxed=sandboxed)
            assert opencode.command("opencode", "a task", "fakeprovider", "fake-model", session=session,
                                    sandboxed=sandboxed, effort=None) == before
            assert "#" not in before[0][before[0].index("--model") + 1]


def test_opencode_takes_the_level_as_the_variant_suffix_of_its_model_as_typed():
    """OpenCode 2.0.31's own help, read 2026-10-18: "Model to use in the format provider/model#variant"."""
    plain, _ = opencode.command("opencode", "a task", "fakeprovider", "fake-model")
    argv, feeding = opencode.command("opencode", "a task", "fakeprovider", "fake-model", effort="High")
    assert argv[argv.index("--model") + 1] == "fakeprovider/fake-model#High"  # as spelt: nothing mapped
    assert feeding == "a task"
    assert [word for word in argv if word != "fakeprovider/fake-model#High"] == \
        [word for word in plain if word != "fakeprovider/fake-model"]


def test_opencode_says_no_applied_level_on_a_stream_that_carried_one():
    """The measured 2.0.31 stream with `#max` (2026-10-18): no event names the level OpenCode used."""
    stream = "\n".join([
        '{"type":"step_start","timestamp":1,"sessionID":"ses_a","part":{"type":"step-start"}}',
        '{"type":"text","timestamp":2,"sessionID":"ses_a","part":{"type":"text","text":"OK"}}',
        '{"type":"step_finish","timestamp":3,"sessionID":"ses_a","part":{"type":"step-finish",'
        '"reason":"stop","tokens":{"input":10,"output":1,"reasoning":0,"cache":{"read":0,"write":0}}}}',
    ]) + "\n"
    assert "effort_applied" not in opencode.read(stream)


# --- delegate --------------------------------------------------------------------------------------


def test_a_level_is_passed_to_the_harness_as_typed_and_kept_on_the_run(machine):
    repo = _a_project(machine)
    done, account = routemark.delegate(machine, repo, effort="high")
    assert done.returncode == 0, done.stdout + done.stderr
    (args,) = _the_harness_was_asked_for(machine)
    assert "--model fakeprovider/fake-model#high " in args + " "
    assert account["effort"] == "high"
    assert _the_record(machine, account["run"])["effort"] == "high"
    assert "effort_applied" not in account  # OpenCode does not say the level it used


def test_without_a_level_nothing_is_passed_and_nothing_is_recorded(machine):
    repo = _a_project(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    (args,) = _the_harness_was_asked_for(machine)
    assert "--model fakeprovider/fake-model " in args + " " and "#" not in args
    assert "effort" not in account and "effort_applied" not in account


def test_a_key_given_as_a_level_never_reaches_the_record_or_what_is_said(machine):
    repo = _a_project(machine)
    done = routemark.delegate_said(machine, repo, effort=SECRET)
    run_id = routemark.run_id_said(done)
    assert run_id, done.stdout + done.stderr
    record = (machine.state / "runs" / run_id / "run.json").read_text()
    assert SECRET not in record and SECRET not in done.stdout + done.stderr
    assert _the_record(machine, run_id)["effort"] == "[removed]"


def test_the_level_the_harness_says_it_applied_is_kept_beside_the_one_passed(machine, monkeypatch):
    """C2: `read()`'s optional `effort_applied`, off the harness's own event, reaches the run as a second
    fact, through the remover. A stand-in reading, in this process, for a harness that says one."""
    repo = _a_project(machine)
    real = opencode.read

    def says_it_applied(output):
        return {**real(output), "effort_applied": "medium"}

    monkeypatch.setattr(opencode, "read", says_it_applied)
    with routemark.in_this_process():
        done, account = routemark.delegate(machine, repo, effort="max")
    assert done.returncode == 0, done.stdout + done.stderr
    assert (account["effort"], account["effort_applied"]) == ("max", "medium")
    assert _the_record(machine, account["run"])["effort_applied"] == "medium"


def test_the_applied_level_is_kept_only_beside_a_level_that_was_passed(machine, monkeypatch):
    """DELEG-4 as accepted: "Left out, nothing is passed and nothing is recorded." A harness that names the level
    of every answer (Pi does, on each `message_end`) says one with no level asked; the record keeps it only beside
    a passed one (the join of the Pi round, track P's finding 2)."""
    repo = _a_project(machine)
    real = opencode.read

    def says_it_applied(output):
        return {**real(output), "effort_applied": "medium"}

    monkeypatch.setattr(opencode, "read", says_it_applied)
    with routemark.in_this_process():
        done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "effort" not in account and "effort_applied" not in account
    record = _the_record(machine, account["run"])
    assert "effort" not in record and "effort_applied" not in record


def test_a_continuation_keeps_its_runs_level_unless_given_again(machine):
    repo = _a_project(machine)
    _, first = routemark.delegate(machine, repo, effort="high")
    _, judged = routemark.judge(machine, first["run"])
    assert routemark.verdict(machine, first["run"], "fail", tree=judged["tree"])[0].returncode == 0
    _, kept = routemark.delegate(machine, repo, after=first["run"])
    assert kept["effort"] == "high"
    assert _the_harness_was_asked_for(machine)[-1].count("fake-model#high") == 1
    _, judged = routemark.judge(machine, kept["run"])
    assert routemark.verdict(machine, kept["run"], "fail", tree=judged["tree"])[0].returncode == 0
    _, changed = routemark.delegate(machine, repo, after=kept["run"], effort="low")
    assert changed["effort"] == "low"
    assert "fake-model#low" in _the_harness_was_asked_for(machine)[-1]


def test_a_level_alone_applies_to_the_combination_that_worked_here(machine):
    repo = _a_project(machine)
    _, first = routemark.delegate(machine, repo, effort="high")
    done = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None)
    assert done.returncode == 0, done.stdout + done.stderr
    first_line = done.stdout.splitlines()[0]
    assert first_line.startswith("No --harness/--provider/--model given: using opencode / fakeprovider / "
                                 "fake-model at effort level high, the last combination that worked on this "
                                 "project"), first_line
    assert "fake-model#high" in _the_harness_was_asked_for(machine)[-1]
    done = routemark.delegate_said(machine, repo, harness=None, provider=None, model=None, effort="max")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "The effort level is the one this command gives: max." in done.stdout, done.stdout
    assert "fake-model#max" in _the_harness_was_asked_for(machine)[-1]


def _an_adapter_that_takes_no_level():
    def command(executable, task, provider, model, session=None):
        return [executable, "run"], task
    return types.SimpleNamespace(NAME="older", command=command)


def test_a_harness_whose_adapter_takes_no_level_is_given_none_when_none_is_asked():
    from routemark import delegate

    adapter = _an_adapter_that_takes_no_level()
    assert delegate.the_level_asked(adapter, None, "older") == {}
    assert delegate.the_level_asked(types.SimpleNamespace(NAME="opencode", command=opencode.command),
                                    "high", "opencode") == {"effort": "high"}


def test_a_level_for_a_harness_whose_adapter_takes_none_is_a_loud_problem_naming_its_skill():
    from routemark import delegate

    with pytest.raises(Problem) as said:
        delegate.the_level_asked(_an_adapter_that_takes_no_level(), "high", "older")
    assert "older" in said.value.message and "level" in said.value.message
    assert "Nothing was started" in said.value.message
    assert "--effort" in said.value.next_action


# --- try (FIX-4) -----------------------------------------------------------------------------------


def test_a_trial_passes_the_level_and_names_it(machine):
    machine.install_fake_harness()
    done, said = routemark.try_a_model(machine, effort="high")
    assert done.returncode == 0, done.stdout + done.stderr
    assert said["effort"] == "high"
    assert "fake-model#high" in _the_harness_was_asked_for(machine)[-1]
    plain = routemark.try_a_model_said(machine, effort="high")
    assert "opencode (fakeprovider/fake-model, effort level high)" in plain.stdout, plain.stdout


def test_a_trial_without_a_level_is_as_it_was(machine):
    machine.install_fake_harness()
    done, said = routemark.try_a_model(machine)
    assert done.returncode == 0 and "effort" not in said
    assert "#" not in _the_harness_was_asked_for(machine)[-1]
    plain = routemark.try_a_model_said(machine)
    assert "opencode (fakeprovider/fake-model) exited 0" in plain.stdout, plain.stdout


def test_a_key_given_to_a_trial_as_a_level_is_not_said_back(machine):
    machine.install_fake_harness()
    done = routemark.try_a_model_said(machine, effort=SECRET)
    said = done.stdout + done.stderr
    assert SECRET not in said and "[removed]" in said, said


# --- the used map and the default (C3) --------------------------------------------------------------


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    return tmp_path


def test_every_used_file_already_on_a_machine_keeps_its_name():
    assert discover._used_file_name("opencode", "kimi-code-plan-global", "k3") == "opencode--kimi-code-plan-global--k3"
    assert discover._used_file_name("opencode", "kimi-code-plan-global", "k3", None) == \
        "opencode--kimi-code-plan-global--k3"
    assert discover._used_file_name("opencode", "org/model", "x") == \
        discover._used_file_name("opencode", "org/model", "x", effort=None)
    assert discover._used_file_name("opencode", "kimi-code-plan-global", "k3", "high") == \
        "opencode--kimi-code-plan-global--k3--high"


def test_a_file_main_wrote_is_still_read_and_merged(home):
    used = state.open_home() / "used"
    used.mkdir()
    (used / "opencode--p--m.json").write_text(json.dumps({
        "harness": "opencode", "provider": "p", "model": "m", "last_used": "2026-10-01T00:00:00+00:00",
        "run": "20261001T000000-000001", "projects": {"/elsewhere": {"last_used": "2026-10-01T00:00:00+00:00"}}}))
    discover.remember("opencode", "p", "m", project="/here", run="20261018T000000-000002")
    kept = json.loads((used / "opencode--p--m.json").read_text())
    assert set(kept["projects"]) == {"/elsewhere", "/here"} and "effort" not in kept
    assert sorted(path.name for path in used.iterdir()) == ["opencode--p--m.json"]


def test_a_level_is_a_combination_of_its_own_in_the_used_map(home):
    discover.remember("opencode", "p", "m", project="/here", run="20261018T000000-000001")
    discover.remember("opencode", "p", "m", project="/here", run="20261018T000000-000002", effort="high")
    used = state.open_home() / "used"
    assert sorted(path.name for path in used.iterdir()) == ["opencode--p--m--high.json", "opencode--p--m.json"]
    assert json.loads((used / "opencode--p--m--high.json").read_text())["effort"] == "high"
    default = discover.default_combination("/here")
    assert (default["model"], default["effort"]) == ("m", "high")
    discover.remember("opencode", "p", "m", project="/here", run="20261018T000000-000003")
    default = discover.default_combination("/here")
    assert default["effort"] is None


def test_a_used_entry_whose_level_is_not_a_word_is_not_trusted(home):
    used = state.open_home() / "used"
    used.mkdir()
    (used / "opencode--p--m--x.json").write_text(json.dumps({
        "harness": "opencode", "provider": "p", "model": "m", "last_used": "2026-10-01T00:00:00+00:00",
        "effort": ["high"]}))
    assert discover.used() == []


def test_discover_says_the_level_of_what_worked_and_the_try_line_carries_it(machine, monkeypatch):
    """On the pretend machine, never this one's PATH: the gate's Linux suites found no `opencode` where
    this Mac's PATH had the real one, and the line differs (the fix after the Pi round's gate)."""
    for name, value in machine.env().items():
        monkeypatch.setenv(name, value)
    machine.install_fake_harness()
    discover.remember("opencode", "p", "m", effort="high")
    (entry,) = discover.report()["used"]
    assert entry["effort"] == "high" and entry["harness_found"] is True
    # The fake's list does not name p/m, so the line gives the `routemark try` command, filled in, level and all.
    assert "--effort high" in entry["said"], entry["said"]


# --- the track record (C3) -------------------------------------------------------------------------


def _plant(run_id: str, account: dict) -> None:
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").write_text(json.dumps({"run": run_id, **account}))


def _attempt(n: int, **facts) -> tuple[str, dict]:
    return (f"20261018T{100000 + n:06d}-{n:06x}",
            {"project": "/Users/someone/proj", "harness": "opencode", "provider": "kimi-code-plan-global",
             "model": "k3", "started": "2026-10-18T10:00:00+00:00", "ended": "2026-10-18T10:30:00+00:00",
             "exit_code": 0, "session": "ses_1", "merged": {"at": "2026-10-18T11:00:00+00:00"}, **facts})


def test_the_track_record_keys_a_task_by_four_names(home):
    from routemark import report

    for n, effort in ((1, None), (2, "high"), (3, "high")):
        run_id, account = _attempt(n)
        if effort:
            account["effort"] = effort
        _plant(run_id, account)
    rows = report.report()["track_record"]["by_delegate"]
    assert [(row["model"], row["effort"]) for row in rows] == [("k3", None), ("k3", "high")]
    assert [row["attempts"] for row in rows] == [1, 2]


def test_a_task_whose_level_changed_partway_is_compared_with_nothing(home):
    from routemark import report

    first_id, first = _attempt(1, effort="low")
    first.pop("merged")
    second_id, second = _attempt(2, effort="high", after=first_id, copy_of=first_id)
    _plant(first_id, first)
    _plant(second_id, second)
    record = report.report()["track_record"]
    assert record["left_out"]["changed_partway"] == 1


def test_the_report_says_the_level_on_its_row_and_nothing_where_none(home):
    from routemark import report

    for n, effort in ((1, None), (2, "high")):
        run_id, account = _attempt(n)
        if effort:
            account["effort"] = effort
        _plant(run_id, account)
    lines = report.said(report.report())
    assert any(line.startswith("  opencode / kimi-code-plan-global / k3: ") for line in lines), lines
    assert any(line.startswith("  opencode / kimi-code-plan-global / k3, effort level high: ") for line in lines), \
        lines


def test_discovers_table_has_an_effort_column_blank_where_none(home):
    from routemark import cli

    for n, effort in ((1, None), (2, "high")):
        run_id, account = _attempt(n)
        if effort:
            account["effort"] = effort
        _plant(run_id, account)
    lines = cli._record_rows(cli._worked(None))
    heading, plain, levelled = lines[:3]
    assert heading.split()[:4] == ["harness", "provider", "model", "effort"]
    assert plain.split()[:3] == ["opencode", "kimi-code-plan-global", "k3"] and plain.split()[3].isdigit()
    assert levelled.split()[:4] == ["opencode", "kimi-code-plan-global", "k3", "high"]
    assert heading.index("effort") == levelled.index("high")


# --- the console (C3) ------------------------------------------------------------------------------


def test_the_consoles_used_list_carries_the_level(home):
    from routemark import console

    discover.remember("opencode", "p", "m")
    discover.remember("opencode", "p", "m", effort="high")
    used = sorted(console._used(), key=lambda entry: entry["effort"] or "")
    assert [(entry["model"], entry["effort"]) for entry in used] == [("m", None), ("m", "high")]
    assert all(set(entry) == {"harness", "provider", "model", "effort", "last_used"} for entry in used)


def test_nothing_new_leaves_the_machine(home):
    """5 B: the summary stays format 5. `summary.py` is not touched, and a run with a level sends what a run
    without one would."""
    from routemark import summary

    assert "effort" not in inspect.getsource(summary)


# --- what the measurements of 2026-10-18 showed, taught to the fake (REPORT-E.md) --------------------


def test_opencode_2s_own_refusal_of_a_level_is_read_in_its_own_words():
    """Run 20261019T012355-4d6bf2 (OpenCode 2.0.31, opencode/deepseek-v4.1-flash-free#medium): 2.0's error
    event has `type` and `message` where 1.x had `name` and `data.message`, and they were read as nothing."""
    stream = ('{"type":"error","timestamp":1792373036745,"sessionID":"ses_eae3dea3fffepvFyCKjpHniROR",'
              '"error":{"type":"provider.no-route","message":"Variant unavailable for '
              'opencode/deepseek-v4.1-flash-free: medium"}}\n')
    told = opencode.read(stream)
    assert told["harness_error"] == {"name": "provider.no-route", "status": None,
                                     "message": "Variant unavailable for opencode/deepseek-v4.1-flash-free: medium"}
    assert told["session"] is None  # an error event's id is never a session that did work


def test_opencode_2s_provider_error_keeps_its_status_code():
    """The probe of 2026-10-18 (google/gemini-2.5-flash-lite#high): 2.0 carries the provider's status beside
    its words, as `status`."""
    stream = ('{"type":"error","timestamp":1,"sessionID":"ses_x","error":{"type":"provider.invalid-request",'
              '"message":"This model is no longer available to new users.","status":404}}\n')
    assert opencode.read(stream)["harness_error"] == {
        "name": "provider.invalid-request", "status": 404, "message": "This model is no longer available to new users."}


def _a_harness_with_variants(machine, variants):
    machine.install_fake_harness()
    with (machine.bin / "fake.conf").open("a") as conf:
        conf.write(f"variants={variants}\n")


def test_a_level_the_harness_refuses_is_stated_as_its_own_answer_and_never_a_stop(machine):
    """Measurement (a): exit 1, one error event in the harness's words, no work; said, attributable."""
    repo = _a_project(machine)
    _a_harness_with_variants(machine, "low high max")
    done = routemark.delegate_said(machine, repo, effort="medium")
    said = done.stdout + done.stderr
    run_id = routemark.run_id_said(done)
    record = _the_record(machine, run_id)
    assert record["exit_code"] == 1 and record["effort"] == "medium"
    assert record["harness_error"]["message"] == "Variant unavailable for fakeprovider/fake-model: medium"
    assert ("opencode's own error: provider.no-route: \"Variant unavailable for fakeprovider/fake-model: medium\""
            in said), said
    assert "It did no work" in said and "routemark attribute --run" in said
    # The honest retry repeats the level with the other names, so changing it is the user's edit.
    (retry,) = [line for line in said.splitlines() if line.startswith("routemark delegate ")]
    assert "--effort medium" in retry, retry


def test_a_level_the_harness_has_runs_as_any_run_does(machine):
    repo = _a_project(machine)
    _a_harness_with_variants(machine, "low high max")
    done, account = routemark.delegate(machine, repo, effort="max")
    assert done.returncode == 0 and account["effort"] == "max", done.stdout + done.stderr


def test_the_remover_leaves_a_real_level_unchanged():
    for level in ("off", "minimal", "low", "medium", "high", "xhigh", "max", "adaptive-low"):
        assert credentials.redact(level) == level


def test_the_consoles_delegates_list_has_a_level_column_and_a_row_for_each_level():
    """C3: two rows of the track record that differ only in their level are two delegates on the page, each
    with its own address; the column is blank where none was given."""
    from test_console_page import node_view

    out = node_view(r"""
const r = copy(report);
const plain = copy(r.track_record.by_delegate[0]);
const levelled = Object.assign(copy(plain), {effort: "high"});
plain.effort = null;
r.track_record.by_delegate = [plain, levelled];
const docs = {runs, attention, report: r, disk};
const rows = at("#delegates", docs).page.table.rows;
emit({effort: rows.map(row => row.effort), hrefs: rows.map(row => row.href)});
""")
    assert out["effort"] == ["", "high"]
    assert len(set(out["hrefs"])) == 2 and out["hrefs"][1].endswith("~high"), out["hrefs"]


def test_a_step_that_thought_its_reply_away_is_counted_and_the_run_goes_on(machine):
    """Measurement (c), run 20261019T013152-497671 (OpenCode 2.0.31, deepseek-v4.1-flash-free#max): the first step
    ended "length" with no output and 32,000 reasoning tokens, and OpenCode went on to a new step in the same run,
    did the work and exited 0. The step is counted in the run's usage like any other; nothing stops."""
    repo = _a_project(machine)
    with (machine.bin / "fake.conf").open("a") as conf:
        conf.write("thinksaway=yes\n")
    done, account = routemark.delegate(machine, repo, effort="max")
    assert done.returncode == 0, done.stdout + done.stderr
    assert account["exit_code"] == 0 and account["effort"] == "max"
    assert account["usage"]["reasoning"] == 32000 and account["usage"]["steps"] == 2
    assert '"reason":"length"' in routemark.kept_log(machine, account["run"])
