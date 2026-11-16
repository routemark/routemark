"""DISC-1, DISC-2, DISC-4, DISC-5: what is on this machine, and what has worked here."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from routemark import cli, discover, state

FAKE = Path(__file__).parent / "fakes" / "bin" / "opencode"
SECRET = "sk-synthetic-placeholder-0000"


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A pretend machine: its own HOME, PATH and state home. No harness yet."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    return tmp_path


def install(machine, version="999.0.0"):
    shutil.copy2(FAKE, machine / "bin" / "opencode")
    (machine / "bin" / "fake.conf").write_text(f"version={version}\n")


def test_an_empty_machine_has_no_harnesses(machine):
    assert discover.harnesses() == []


def test_a_harness_on_the_path_is_found_and_asked_about_itself(machine):
    install(machine, version="12.34.56-nightly")
    (found,) = discover.harnesses()
    assert found["name"] == "opencode"
    assert found["executable"] == str(machine / "bin" / "opencode")
    assert found["version"] == "12.34.56-nightly"  # DISC-4: recorded as said, never parsed
    assert found["models"] == ["fakeprovider/fake-model", "fakeprovider/fake-model-two"]
    assert found["logins"] == ["Fake Provider"]


def test_the_adapter_asks_the_harness_and_opens_no_file():
    """DISC-5: a login is learned by asking the harness. The adapter has no way to read a file at all."""
    import ast
    import inspect

    from routemark.harnesses import opencode
    tree = ast.parse(inspect.getsource(opencode))
    names = {getattr(n, "id", None) or getattr(n, "attr", None) for n in ast.walk(tree)}
    assert not names & {"open", "read_text", "read_bytes", "Path", "os"}, names
    assert "auth.json" not in inspect.getsource(opencode)


def test_a_credential_value_on_the_machine_does_not_appear_in_what_discovery_says(machine):
    """DISC-5."""
    install(machine)
    auth = machine / ".local" / "share" / "opencode" / "auth.json"
    auth.parent.mkdir(parents=True)
    auth.write_text(json.dumps({"fakeprovider": {"type": "api", "key": SECRET}}))
    assert SECRET not in json.dumps(discover.harnesses())


def test_a_harness_that_does_not_answer_is_still_reported(machine):
    broken = machine / "bin" / "opencode"
    broken.write_text("#!/bin/sh\nexit 3\n")
    broken.chmod(0o755)
    (found,) = discover.harnesses()
    assert found["name"] == "opencode"
    assert found["version"] is None
    assert found["problem"]


def test_nothing_has_been_used_on_a_new_machine_and_looking_creates_nothing(machine):
    assert discover.used() == []
    assert not (machine / "state").exists()


def test_what_was_used_for_real_work_is_remembered(machine):
    discover.remember("opencode", "fakeprovider", "fake-model")
    (entry,) = discover.used()
    assert (entry["harness"], entry["provider"], entry["model"]) == ("opencode", "fakeprovider", "fake-model")
    assert entry["last_used"]
    assert "used" in state.RECORD_KINDS


def test_using_the_same_thing_again_is_one_memory_not_two(machine):
    discover.remember("opencode", "fakeprovider", "fake-model")
    discover.remember("opencode", "fakeprovider", "fake-model")
    assert len(discover.used()) == 1


def test_what_was_used_is_checked_against_the_list_as_it_is_now(machine):
    discover.remember("opencode", "fakeprovider", "fake-model")
    discover.remember("opencode", "fakeprovider", "a-model-the-list-does-not-name")
    install(machine)
    report = discover.report()
    listed = {e["model"]: e["listed"] for e in report["used"]}
    assert listed == {"fake-model": True, "a-model-the-list-does-not-name": False}


def test_a_harness_that_is_gone_is_said_so_with_an_offer_to_set_it_up_again(machine):
    discover.remember("opencode", "fakeprovider", "fake-model")
    report = discover.report()  # nothing on PATH now
    (entry,) = report["used"]
    assert entry["harness_found"] is False
    assert entry["listed"] is None, "a list nobody could ask was read as saying something"
    assert "set it up again" in entry["said"].lower()


# --- a list is a fact, never a conclusion (the founder, 2026-09-20) -----------
#
# A harness's list of models can be refreshed, a model can work without being
# listed and a listed one can fail. `discover` said "no longer offers this
# model", which is a conclusion from a list; it says what the list names today,
# and which command settles a name.


def test_a_model_the_list_does_not_name_is_said_as_that_fact_with_the_command_that_settles_it(
        machine, capsys):
    discover.remember("opencode", "fakeprovider", "a-model-the-list-does-not-name")
    install(machine)
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert "no longer" not in out, out
    assert "does not name" in out, out
    assert ("routemark try --harness opencode --provider fakeprovider "
            "--model a-model-the-list-does-not-name") in out, out


def test_when_the_list_could_not_be_read_no_model_is_said_to_be_missing_from_it(machine, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model")
    install(machine)
    with (machine / "bin" / "fake.conf").open("a") as conf:
        conf.write("models=none\n")
    (entry,) = discover.report()["used"]
    assert entry["harness_found"] is True
    assert entry["listed"] is None, "a list that could not be read was read as not naming the model"
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert "could not be read" in out, out
    assert "does not name" not in out and "no longer" not in out, out


def test_the_command_line_reports_as_json(machine, capsys):
    install(machine)
    assert cli.main(["discover", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["harnesses"][0]["name"] == "opencode"
    assert report["used"] == []


def test_the_command_line_says_what_comes_next_on_an_empty_machine(machine, capsys):
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out.lower()
    assert "routemark-setup" in out  # names the setup skill
    assert "routemark skills install" in out  # names the filled-in command
    assert "set" in out  # setting one up is the next step


def test_the_empty_machine_message_names_no_harness(machine, capsys):
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out.lower()
    for name in ("opencode", "claude-code", "codex"):
        assert name not in out


def test_the_json_shape_is_unchanged_on_an_empty_machine(machine, capsys):
    assert cli.main(["discover", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["harnesses"] == []
    assert report["used"] == []


# The plain report counts a harness's models rather than printing hundreds of
# names. A count is not something a person can choose a provider and model out
# of, and only `--json` holds the list -- so the plain report has to say, in the
# user's own next command, where the list is (principle 3, DISC-1).


def test_the_plain_report_says_the_command_that_lists_a_providers_models(machine, capsys):
    # Moved with the paperwork round: no count and no list, one filled-in command for one provider.
    install(machine)
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert out.count("routemark discover --models fakeprovider") == 1, out


def test_nothing_is_said_about_listing_models_when_no_harness_was_found(machine, capsys):
    assert cli.main(["discover"]) == 0
    assert "routemark discover --models" not in capsys.readouterr().out


# --- `discover --models PROVIDER` prints names the way `--model` takes them (the sweep, item 1) --
#
# On the founder's walk (2026-10-01) it printed `kimi-code-plan-global/k3`, and `--model` takes
# `k3`: the user had to strip the provider by hand. The provider is said once, as the heading,
# and each line below it is a name that copies into `routemark try` and `delegate` as it stands.


def test_models_for_one_provider_are_printed_as_model_takes_them(machine, capsys):
    install(machine)
    assert cli.main(["discover", "--models", "fakeprovider"]) == 0
    out = capsys.readouterr().out
    lines = [line.strip() for line in out.splitlines()]
    assert "fake-model" in lines and "fake-model-two" in lines, out
    assert "fakeprovider/fake-model" not in out, out
    heading = [line for line in out.splitlines() if "fakeprovider" in line and line.endswith(":")]
    assert len(heading) == 1 and "--model takes" in heading[0], out
    assert "A list is not a judgement: `routemark try` settles whether a name works." in out, out


def test_the_first_listed_name_is_shown_in_a_try_line_filled_in(machine, capsys):
    install(machine)
    assert cli.main(["discover", "--models", "fakeprovider"]) == 0
    out = capsys.readouterr().out
    assert "routemark try --harness opencode --provider fakeprovider --model fake-model`" in out, out


# --- ROU-88: what `discover` prints, read at a glance (the founder, 2026-10-01) --------------------
#
# On a home of 35 tasks across 7 keys, `discover` opened with ~300-character lines of the track
# record and times to the microsecond, and `--models` printed all of it again above the list asked
# for. The machine now comes first, the record second as rows, and `--models` prints its list alone.

KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


def test_used_before_is_said_to_the_minute_in_utc_and_the_json_keeps_the_recorded_time(machine, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model")
    install(machine)
    recorded = discover.used()[0]["last_used"]
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert re.search(r"used before: opencode fakeprovider/fake-model \(\d{4}-\d\d-\d\d \d\d:\d\d UTC\)", out), out
    assert recorded not in out, out
    assert cli.main(["discover", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["used"][0]["last_used"] == recorded


def test_a_used_time_that_is_not_a_time_is_said_as_recorded(machine, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model")
    (path,) = (machine / "state" / "used").glob("*.json")
    path.write_text(json.dumps({**json.loads(path.read_text()), "last_used": "not a time"}))
    install(machine)
    assert cli.main(["discover"]) == 0
    assert "used before: opencode fakeprovider/fake-model (not a time)" in capsys.readouterr().out


def test_nothing_on_record_is_one_line_and_no_record_heading(machine, capsys):
    install(machine)
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert "On this machine: nothing delegated on record yet." in out, out
    assert "Track record" not in out, out


def test_models_prints_no_harness_line_no_providers_line_and_no_record(machine, capsys):
    discover.remember("opencode", "fakeprovider", "fake-model")
    install(machine)
    assert cli.main(["discover", "--models", "fakeprovider"]) == 0
    out = capsys.readouterr().out
    for elsewhere in ("opencode 999.0.0", "logins:", "Providers in", "On this machine", "used before"):
        assert elsewhere not in out, out


def test_models_says_a_list_that_could_not_be_read_and_what_the_harness_said(machine, capsys):
    install(machine)
    with (machine / "bin" / "fake.conf").open("a") as conf:
        conf.write("models=none\n")
    (found,) = discover.harnesses()
    assert found["models"] == [] and found["problem"]
    assert cli.main(["discover", "--models", "fakeprovider"]) == 0
    out = capsys.readouterr().out
    assert "could not be read" in out and "names no model" not in out, out
    assert found["problem"].splitlines()[0] in out, out


def test_a_credential_shaped_model_name_in_a_used_file_does_not_print(machine, capsys):
    discover.remember("opencode", "fakeprovider", KEY)
    install(machine)
    assert cli.main(["discover"]) == 0
    assert KEY not in capsys.readouterr().out


def _a_record(monkeypatch, **row):
    """The track record `report` hands back, with one row of the given names and figures."""
    from routemark import report
    figures = {"tasks": 1, "merged": 1, "abandoned": 0, "set_aside": 0, "in_flight": 0, "attempts": 1,
               "failed": 0, "failed_by": dict.fromkeys(report.WHOSE, 0), "sent_back": 0,
               "sent_back_by": dict.fromkeys(report.WHOSE, 0), "tokens_moved_to_delegate": None,
               "tokens_moved_to_delegate_tasks": 0, "controller_estimate": None, "controller_estimate_tasks": 0,
               "too_few_to_compare": True, "by_kind": [], "harness": "opencode", "provider": "fakeprovider",
               "model": "fake-model"}
    record = {"by_delegate": [{**figures, **row}],
              "left_out": {"changed_partway": 0, "without_names": 0}, "too_few_under": report.TOO_FEW_TO_COMPARE}
    monkeypatch.setattr(report, "report", lambda root: {"track_record": record})


def _row(out):
    """The table's row: a count follows the model, which no line under the table has (each qualifier names
    the row on a line of its own since ROU-88's last line, 2026-10-03)."""
    (row,) = [line for line in out.splitlines() if line.split()[2:3] == ["fake-model"] and line.split()[3:4]
              and line.split()[3].isdigit()]
    return row


def _beside(out):
    """The one line under the table that says what this row's counts cannot carry."""
    lines = out.splitlines()
    assert "  Beside the counts:" in lines, out
    (line,) = [line for line in lines if line.startswith("    opencode fakeprovider fake-model: ")]
    assert lines.index(line) > lines.index("  Beside the counts:") > lines.index(_row(out)), out
    return line


def test_a_credential_shaped_name_in_a_record_row_does_not_print(machine, monkeypatch, capsys):
    # The row has a failure, so its names are printed twice: in the table and under it, beside the counts
    # (Codex, 2026-10-03: with no clause the second place was never exercised).
    from routemark import report
    _a_record(monkeypatch, model=KEY, provider="p\nq", attempts=2, failed=1,
              failed_by={**dict.fromkeys(report.WHOSE, 0), "delegate": 1})
    install(machine)
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert KEY not in out, out
    assert "p\\nq" in out and "p\nq" not in out, out
    beside = out[out.index("  Beside the counts:"):]
    assert "failed: the delegate 1" in beside and "p\\nq" in beside, out
    # One task and two attempts: the row is also named under each qualifier, one line apiece (ROU-88's
    # last line, 2026-10-03), so the names go through the remover there too.
    lines = out.splitlines()
    for heading in ("  Too few to compare (resting on fewer than 3):", "  One is an anecdote, not a record:"):
        under = lines[lines.index(heading) + 1]
        assert under.startswith("    opencode p\\nq ") and KEY not in under, out


def test_every_count_of_a_row_is_said_as_the_record_has_it(machine, monkeypatch, capsys):
    from routemark import report
    failed_by = {**dict.fromkeys(report.WHOSE, 0), "delegate": 2, "environment": 1}
    _a_record(monkeypatch, tasks=5, merged=3, abandoned=2, set_aside=4, in_flight=1, attempts=9, failed=3,
              failed_by=failed_by, tokens_moved_to_delegate=48210, tokens_moved_to_delegate_tasks=2,
              controller_estimate=9000, controller_estimate_tasks=1, too_few_to_compare=False)
    install(machine)
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    row = _row(out)
    # The founder, 2026-10-03 (his look at 154 columns: a row with its clause ran to 210 and wrapped): a row
    # is its counts alone, the figures with their digits grouped, and what the counts cannot carry is said
    # under the table, one line for each row that has something to say.
    assert row.split() == ["opencode", "fakeprovider", "fake-model", "5", "3", "2", "4", "9", "3", "0",
                           "48,210"], row
    beside = _beside(out)
    assert "failed: the delegate 2, the environment 1" in beside, beside
    assert "1 in flight, not counted" in beside, beside
    assert "tokens moved over 2 of 3 merged" in beside, beside
    # The Controller's estimate is on the record and in no line (MEAS-6; the founder's 2 A, 2026-10-08).
    assert "estimate" not in out.lower() and "9,000" not in out, out
    assert "too few" not in out and "anecdote" not in out, out


def test_a_merged_row_with_no_figure_says_there_is_none(machine, monkeypatch, capsys):
    _a_record(monkeypatch)
    install(machine)
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert _row(out).split()[10:] == ["-"], out
    assert "A dash is no figure on record" in out, out


def test_the_legend_under_the_heading_says_what_set_aside_is(machine, monkeypatch, capsys):
    """Track C1's review (2026-10-02): the table's "set aside" column stood bare beside "abandoned", while
    `report` says what it is in its own sentence. The legend says it once, under the two lines there were."""
    _a_record(monkeypatch, tasks=1, merged=1, set_aside=2)
    install(machine)
    assert cli.main(["discover"]) == 0
    lines = capsys.readouterr().out.splitlines()
    heading = next(n for n, line in enumerate(lines) if line.startswith("Track record"))
    assert lines[heading + 1].startswith("  tokens moved: ") and "A dash is no figure on record" in lines[heading + 1]
    assert lines[heading + 2] == ("  set aside: stopped, asked and not continued, or never ran: nothing about the "
                                  "model; not counted in tasks."), lines
    # The report build (the founder's 1 A of 2026-10-08): the column beside "failed" said once too.
    assert lines[heading + 3] == "  sent back: attempts whose own review said fail; not counted in failed.", lines
    assert lines[heading + 4] == "On this machine:", lines


def test_no_row_of_the_table_is_wider_than_its_heading_line(machine, monkeypatch, capsys):
    """ROU-88, the founder's look of 2026-10-03: at 154 columns a row with its clause wrapped. The table's
    lines are all one width, whatever a row has to say beside its counts."""
    from routemark import report
    failed_by = {name: 7 for name in report.WHOSE}
    _a_record(monkeypatch, tasks=40, merged=30, abandoned=10, in_flight=3, attempts=90, failed=35,
              failed_by=failed_by, tokens_moved_to_delegate=1843211, tokens_moved_to_delegate_tasks=20,
              controller_estimate=420000, controller_estimate_tasks=10, too_few_to_compare=False)
    install(machine)
    assert cli.main(["discover"]) == 0
    lines = capsys.readouterr().out.splitlines()
    heading = next(line for line in lines if line.split()[:3] == ["harness", "provider", "model"])
    row = _row("\n".join(lines))
    assert len(row) == len(heading), (heading, row)
    assert row.split()[10:] == ["1,843,211"], row


def test_a_row_with_nothing_beside_its_counts_gets_no_line_under_the_table(machine, monkeypatch, capsys):
    _a_record(monkeypatch, tasks=3, attempts=3, merged=3, too_few_to_compare=False,
              tokens_moved_to_delegate=900, tokens_moved_to_delegate_tasks=3,
              controller_estimate=800, controller_estimate_tasks=3)
    install(machine)
    assert cli.main(["discover"]) == 0
    out = capsys.readouterr().out
    assert "Beside the counts" not in out, out
    assert _row(out).split()[10:] == ["900"], out
