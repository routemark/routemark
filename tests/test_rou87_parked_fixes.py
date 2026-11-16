"""The parked fixes the founder scheduled for the ROU-87 round (his answer 6, option B, 2026-10-01).

* A UTF-8 byte-order mark at the start of a task file or a hidden checks file is not part of what
  the file says (the one-command round's finding 3): a contract under a plain name is refused as
  one with or without it, and a plain task starts with its first word, not with U+FEFF.
* A judging that stops on something other than a Problem or a Refusal still leaves the filled-in
  `judge` line printed before the error goes on (finding 6 of the same review). The error is not
  swallowed: Routemark does not hide its own bugs.
* A number in a record that is not finite reaches the run page's document as null, so the
  document stays valid JSON (Codex's finding 4 of the console round).
* What the harness said that may hold a credential is said once per KIND, with every line number,
  not once per hit (b7's F39).
"""

from __future__ import annotations

import json

import pytest

from routemark import cli, console, credentials, delegate, judge, run_document, state
from routemark.errors import Problem
from test_delegate import ready  # noqa: F401  (fixture)
from test_delegate_one_command import _a_plain_task, _delegate, _the_run
from test_discover import machine  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)

BOM = b"\xef\xbb\xbf"


# --- 1. a byte-order mark is not part of what a file says ----------------------------------------


def test_a_contract_under_a_plain_name_is_refused_as_one_with_a_byte_order_mark_too(machine):
    text = b'task = "Write a greeting."\nallowed = "no network"\n'
    for name, given in (("plain.txt", text), ("marked.txt", BOM + text)):
        with pytest.raises(Problem) as raised:
            delegate.read_contract(_a_plain_task(machine, given, name=name))
        assert "is really a contract" in raised.value.message, (name, raised.value.message)


def test_a_plain_task_with_a_byte_order_mark_starts_with_its_first_word(machine):
    read = delegate.read_contract(_a_plain_task(machine, BOM + b"Fix the typo in README.md.\n"))
    assert read["task"] == "Fix the typo in README.md."


def test_a_checks_file_under_a_plain_name_is_one_with_a_byte_order_mark_too(machine):
    assert delegate._the_checks_it_holds(BOM + b'commands = ["true"]\n') == ["true"]
    where = _a_plain_task(machine, BOM + b'commands = ["true"]\n', name="checks.txt")
    with pytest.raises(Problem) as raised:
        delegate.read_hidden_script(where)
    assert "checks file saved under the wrong name" in raised.value.message


# --- 2. a judging that stops on anything else still leaves the judge line ------------------------


def _breaks(run_id, say=print):
    raise RuntimeError("a bug in the judging")


@pytest.mark.parametrize("more", [(), ("--json",)])
def test_delegate_whose_judging_raises_prints_the_judge_line_before_the_error_goes_on(ready, capsys,
                                                                                    monkeypatch, more):
    machine, repo = ready
    monkeypatch.setattr(judge, "capture", _breaks)
    with pytest.raises(RuntimeError, match="a bug in the judging"):
        cli.main(_delegate(machine, repo, *more))
    said = capsys.readouterr()
    run_id = _the_run(machine)["run"]
    judge_line = f"routemark judge --run {run_id}"
    if more:
        assert json.loads(said.out)["next"] == judge_line, said.out
    else:
        assert said.out.strip().splitlines()[-1] == judge_line, said
    assert f"Run {run_id} ended as said above; only the judging of it stopped here:" in said.err, said.err


@pytest.mark.parametrize("more", [(), ("--json",)])
def test_wait_whose_judging_raises_prints_the_judge_line_before_the_error_goes_on(ready, capsys,
                                                                                monkeypatch, more):
    machine, repo = ready
    cli.main(_delegate(machine, repo, "--no-judge"))
    capsys.readouterr()
    run_id = _the_run(machine)["run"]
    monkeypatch.setattr(judge, "capture", _breaks)
    with pytest.raises(RuntimeError, match="a bug in the judging"):
        cli.main(["wait", "--run", run_id, *more])
    said = capsys.readouterr()
    judge_line = f"routemark judge --run {run_id}"
    if more:
        assert json.loads(said.out)["next"] == judge_line, said.out
    else:
        assert said.out.strip().splitlines()[-1] == judge_line, said
    assert f"Run {run_id} ended as said above; only the judging of it stopped here:" in said.err, said.err


# --- 3. a number that is not finite is null in the run page's document ---------------------------


def _strict(body: bytes):
    def refuse(constant):
        raise ValueError(f"{constant} is not JSON")
    return json.loads(body, parse_constant=refuse)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_a_number_in_a_record_that_is_not_finite_is_null_and_the_document_is_valid_json(machine, value):
    run_id = "20261001T010203-00abcd"
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    usage = {"input": value, "output": 4, "cache": {"read": 1}}
    cost = {"delegate": {"usage": usage}, "estimate_tokens": 10}
    (where / "run.json").write_text(json.dumps(
        {"run": run_id, "seconds": value, "usage": usage, "cost": cost, "merge": {"at": "x"}},
        allow_nan=True))
    document = run_document.build(run_id)
    told = _strict(console.out(document))
    (attempt,) = told["attempts"]
    assert attempt["seconds"] is None
    assert attempt["delegate_usage"]["moved"] is None
    assert told["tokens_moved_to_delegate"] is None


# --- 4. what the harness said is said once per kind of hit ---------------------------------------


def test_hits_in_what_the_harness_said_are_said_once_per_kind_with_every_line(tmp_path):
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository
    other = "AKIA" + "QWERTYUIOPASDFGH"
    lines = ["nothing", f"key {key}", "nothing", f"again {key}", f"and {key}", f"aws {other}"]
    output = "\n".join(lines) + "\n"
    kinds = {}
    for hit in credentials.scan_text(output):
        kinds.setdefault(hit["kind"], []).append(hit["line"])
    assert len(kinds) == 2 and sorted(len(found) for found in kinds.values()) == [1, 3], kinds
    copy = tmp_path / "copy"
    copy.mkdir()
    said: list[str] = []
    delegate._scan(copy, output, said.append)
    about = [line for line in said if line.startswith("A credential may be in what the harness said")]
    assert len(about) == 2, said
    (three,) = [found for found in kinds.values() if len(found) == 3]
    (one,) = [found for found in kinds.values() if len(found) == 1]
    (kind_of_three,) = [kind for kind, found in kinds.items() if found == three]
    (kind_of_one,) = [kind for kind, found in kinds.items() if found == one]
    (of_three,) = [line for line in about if f": {kind_of_three} " in line]
    (of_one,) = [line for line in about if f": {kind_of_one} " in line]
    assert f"on lines {three[0]}, {three[1]} and {three[2]} of its output" in of_three, of_three
    assert f"on line {one[0]} of its output" in of_one, of_one
    for line in about:
        assert line.count("of its output") == 1 and credentials.REMOVED in line, line
    assert key not in " ".join(said) and other not in " ".join(said)


# --- 5, 6, 7. the wording rows ------------------------------------------------------------------


def _shipped_loop(name: str) -> str:
    from routemark import skills

    return " ".join((skills.packaged_dir() / "routemark" / name).read_text().split())


def test_the_loop_skill_says_how_a_check_that_did_not_pass_is_accepted_and_that_judge_takes_no_corrected_one():
    """Until 2026-10-08 it said "a failed hidden check is a finding a merge can accept". The founder's 4 B of
    that day made the code true: a check that did not pass, hidden or the project's own, is accepted on the
    merge by its own flag (MERGE-2, JUDGE-4). The rest of the sentence stands as it was."""
    core = _shipped_loop("SKILL.md")
    squeezed = " ".join(core.split())
    assert ("A check that did not pass, hidden too, needs `--accept-check <N>:<why>` at merge unless the branch "
            "moved (the combined tree must pass all); `judge` takes no corrected `--hidden`.") in squeezed, core


def test_the_loop_skill_says_to_dry_run_a_hidden_check_before_delegating():
    core = _shipped_loop("SKILL.md")
    assert ("Dry-run each hidden check on the project as it stands before delegating: a wrong assertion "
            "shows then, not in the review.") in core, core


def test_the_example_readme_names_the_state_home_wherever_it_is():
    readme = _shipped_loop("examples/python-stdlib-sandboxed/README.md")
    assert "Not under Routemark's state home (`~/.routemark`, or `ROUTEMARK_HOME` where it is set)" in readme, readme
    assert "Not under `~/.routemark`:" not in readme


def test_the_reference_says_the_sandbox_refusals_are_stated_for_every_run_and_where_the_kept_ones_are_shown():
    """Until 0.1.0b25 it said the record was read "only when the run failed, by design", which this test
    pinned; the founder's 2 A of 2026-10-08 made it every sandboxed run's (tests/test_b25_refusals_kept.py)."""
    section = _shipped_loop("REFERENCE.md").split("## 6. If it did not start, or failed", 1)[1]
    section = section.split("## 7. Judge", 1)[0]
    assert "what macOS recorded the sandbox refusing while the harness ran, for every run" in section, section
    assert ("A run that did not fail is given one line by `routemark delegate`, the count by kind and the command "
            "that shows the ones kept: `routemark progress --run <run id>`") in section, section
    assert "only when the run failed" not in section, section
