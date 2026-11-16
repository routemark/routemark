"""Adversarial review of Track C (DECIDE-3, the track record), 2026-09-24.

Each test here FAILS on the builder's code (work/0924-C, 5725af6) and names a
finding. They are the reviewer's, committed on review/0924-C for the
coordinator's triage; none of them is a guarantee test. No real harness, no
provider call: the fake harness and a pretend machine, as tests/test_report.py.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

HERE = Path(__file__).resolve().parent


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def _an_added_project(machine, name="project"):
    machine.install_fake_harness()
    repo = machine.new_repo(name)
    assert routemark.add_project(machine, repo).returncode == 0
    return repo


def _merged(machine, repo, kind=None):
    done, account = routemark.delegate(machine, repo, kind=kind)
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = account["run"]
    _, judgement = routemark.judge(machine, run_id)
    said, _ = routemark.verdict(machine, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    done, _ = routemark.merge(machine, run_id)
    assert done.returncode == 0, done.stdout + done.stderr
    return run_id


def _row_line(text: str, names: str) -> str:
    return next(line for line in text.splitlines() if line.strip().startswith(names + ":"))


def test_a_failure_the_record_attributes_to_the_environment_is_not_counted_against_the_delegate(machine):
    """Finding 1. The first delegation on a new machine fails because the harness is not
    logged in. The Controller reads the facts and records `attribution: "environment"`
    (FIX-6: since 2026-09-24 Routemark attributes nothing by itself), and the user
    abandons that attempt, as Routemark tells them to. Then three tasks merge.

    The track record, which the loop skill now tells the Controller to weigh ABOVE the
    starting recommendations, says of that model "3 merged, 1 abandoned; ... 1 failed"
    with no word that the failure and the abandonment were the login's, not the model's.
    The failures section tells them apart (FIX-6); the track record read only the one
    reading of how an attempt failed (`report._failed_or_sent_back` today) and never
    `attribution`, so it counted a setup mistake as evidence
    about how well the delegate does the work. DECIDE-3: only comparable work counts.
    """
    repo = _an_added_project(machine)
    (machine.bin / "fake.conf").write_text("fail=not-logged-in\n")
    _, not_logged_in = routemark.delegate(machine, repo)
    assert routemark.attribute(machine, not_logged_in["run"], "environment",
                               "opencode was not logged in").returncode == 0
    assert routemark.run_record(machine, not_logged_in["run"])["attribution"] == "environment", \
        "the premise: the Controller recorded the failure as the environment's"
    assert routemark.abandon(machine, not_logged_in["run"]).returncode == 0

    machine.install_fake_harness()
    for _ in range(3):
        _merged(machine, repo)

    _, told = routemark.report(machine)
    assert told["failures"]["by_attribution"]["environment"] == 1, "the premise: the failures section knows"
    row = next(row for row in told["track_record"]["by_delegate"] if row["model"] == "fake-model")
    plain = routemark.report_said(machine)
    line = _row_line(plain.stdout + plain.stderr, "opencode / fakeprovider / fake-model")
    assert "environment" in line or (row["failed"], row["abandoned"]) == (0, 0), (
        "the track record counts a failure the record attributes to the environment (not logged "
        f"in) against the delegate's names, and says nothing of whose it was: {row} / {line!r}")


def test_the_track_record_basis_does_not_say_no_harness_reports_its_model_when_prime_does():
    """Finding 2. The brief asked for the track record keyed by the model "as the harness
    REPORTED it". The builder keyed it by the names each run was started with and gave as
    the reason that "the harnesses Routemark reads today report no model name of their
    own". That is false for Prime: every assistant `message_end` on its `--mode json`
    stream carries `provider` and `model` (the fake, taught from the real one, emits
    them; the real source's `AssistantMessage` also has `responseModel`, the concrete
    model when it differs from the one asked for, e.g. OpenRouter `auto`). The same
    claim is shipped in the loop skill's "What is not here yet", where a Controller
    reads it as a fact about its harnesses.
    """
    from routemark import report, skills

    fake_prime = (HERE / "fakes" / "bin" / "prime-agent").read_text()
    assert re.search(r'"role":"assistant".*"provider":"%s","model":"%s"', fake_prime), \
        "the premise: Prime's assistant message_end names its provider and model"

    claim = re.compile(r"report no model name", re.IGNORECASE)
    skill = "\n".join(path.read_text() for path in sorted((skills.packaged_dir() / "routemark").glob("*.md")))
    said_where = [where for where, text in (("TRACK_RECORD_BASIS", report.TRACK_RECORD_BASIS),
                                            ("the loop skill", " ".join(skill.split())))
                  if claim.search(text)]
    assert not said_where, (
        f"{said_where} say the harnesses Routemark reads report no model name of their own; "
        "Prime's stream reports one on every assistant message")


def test_the_loop_skill_tells_the_controller_to_reuse_a_kind_already_on_record(machine):
    """Finding 3. `--kind` is the Controller's own words ("there is no list of kinds"),
    and the track record compares kinds by their exact text. Two Controllers, or one
    Controller on two days, write "python tests" and "Python tests" for the same work:
    that is two rows, each "too few to compare", and the record never reaches the three
    finished tasks at which the skill says it outweighs the starting recommendations.
    The skill now has the Controller read the track record BEFORE it delegates, so it has
    the kinds on record in front of it, but nothing tells it to give the same words again
    for the same kind of work.

    It was parked on 2026-09-24 (S4, L1, P3: `docs/parking-lot.md`, "Kinds are compared by exact
    free text") and waited here under a strict xfail marker. The founder's sentence of 2026-10-09
    is in the loop skill's step 4, so the marker is off (`tests/test_loop_skill_size.py` holds the
    sentence to the letter).
    """
    repo = _an_added_project(machine)
    _merged(machine, repo, kind="python tests")
    _merged(machine, repo, kind="Python tests")
    _, told = routemark.report(machine)
    row = next(row for row in told["track_record"]["by_delegate"] if row["model"] == "fake-model")
    assert [entry["kind"] for entry in row["by_kind"]] == ["Python tests", "python tests"], \
        "the premise: the same kind of work in two spellings is two rows"

    from routemark import skills

    skill = " ".join(" ".join(path.read_text().split())
                     for path in sorted((skills.packaged_dir() / "routemark").glob("*.md")))
    assert re.search(r"(reuse|give the same|use the same|same words|same label)[^.]{0,120}kind"
                     r"|kind[^.]{0,120}(reuse|give the same|use the same|same words|same label)",
                     skill, re.IGNORECASE), \
        "the loop skill never tells the Controller to reuse a kind label the track record already shows"
