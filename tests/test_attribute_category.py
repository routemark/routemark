"""`attribute --category` (TEAM-1 format 5, the founder's "yes to 1, 2 and 3" of 2026-10-18; his 3a, "Yes, with
the list"): one finding category the Controller may name for an attempt that failed or that its review sent
back, one of five words, optional, never free text. The command line itself refuses any other word, as
`--containment` is refused at `project add`: no new refusal and no new Problem. Kept in the record's
`attributed`, absent when not given; `attribute`'s closing words say it; the printed attribute line and the
line after a review that said fail say it in plain words, with a named blank in capitals.
"""

from __future__ import annotations

import json

import pytest

from routemark import cli, delegate, judge, progress, state
from test_delegate import go, ready  # noqa: F401  (fixtures and helpers)
from test_discover import machine  # noqa: F401  (fixture)
from test_project import repo  # noqa: F401  (fixture)
from test_r1005_a1 import _a_failed_review_said, all_paste

FIVE = ("tests-missing", "wrong-file-touched", "did-not-run-the-check", "did-not-follow-the-task", "other")
RUN = "20261018T000000-c5c5c5"


def test_the_five_words_are_the_declared_status_fields_values():
    assert delegate.CATEGORIES == state.RECORD_KINDS["runs"]["category"] == FIVE


def _sent_back(ready, capsys) -> str:
    run, _ = _a_failed_review_said(ready, capsys)
    return run


def test_a_category_given_is_kept_beside_the_reason_and_said(ready, capsys):
    run = _sent_back(ready, capsys)
    assert cli.main(["attribute", "--run", run, "delegate", "--reason", "it left the tests out",
                     "--category", "tests-missing"]) == 0
    said = capsys.readouterr().out
    assert "attributed to the delegate, in the finding category tests-missing, by the Controller" in said, said
    _, account = judge._read(run)
    assert account["attribution"] == "delegate"
    assert account["attributed"]["category"] == "tests-missing" and account["attributed"]["why"] == (
        "it left the tests out"), account["attributed"]


def test_without_a_category_none_is_kept_and_none_is_said(ready, capsys):
    run = _sent_back(ready, capsys)
    assert cli.main(["attribute", "--run", run, "delegate", "--reason", "it left the tests out"]) == 0
    said = capsys.readouterr().out
    assert "finding category" not in said, said
    _, account = judge._read(run)
    assert "category" not in account["attributed"], account["attributed"]


def test_a_later_attribution_without_a_category_keeps_none_from_the_earlier_one(ready, capsys):
    """The record keeps the latest attribution, with who said so and why (FIX-6): the category goes with it."""
    run = _sent_back(ready, capsys)
    assert cli.main(["attribute", "--run", run, "delegate", "--reason", "first", "--category", "other"]) == 0
    assert cli.main(["attribute", "--run", run, "contract", "--reason", "second"]) == 0
    _, account = judge._read(run)
    assert account["attribution"] == "contract" and "category" not in account["attributed"], account


def test_any_other_word_is_refused_by_the_command_line_and_nothing_is_written(ready, capsys):
    run = _sent_back(ready, capsys)
    _, before = judge._read(run)
    with pytest.raises(SystemExit) as stopped:
        cli.main(["attribute", "--run", run, "delegate", "--reason", "it left the tests out",
                  "--category", "the tests were missing"])
    assert stopped.value.code == 2
    said = capsys.readouterr().err
    assert "invalid choice" in said and all(word in said for word in FIVE), said
    _, after = judge._read(run)
    assert json.dumps(after, sort_keys=True) == json.dumps(before, sort_keys=True)


def test_the_help_says_the_five_words_and_that_it_is_optional(capsys):
    with pytest.raises(SystemExit):
        cli.main(["attribute", "--help"])
    said = " ".join(capsys.readouterr().out.split())
    assert all(word in said for word in FIVE) and "Optional" in said, said
    assert "<" not in said.split("--category", 1)[1].split("--", 1)[0], said


def _the_category_sentence_in(said: str) -> None:
    flat = " ".join(said.split())
    assert '`--category "$CATEGORY"`' in flat, flat
    assert "$CATEGORY stands for" in flat and all(word in flat for word in FIVE), flat
    assert "<" not in flat, flat


def test_the_attribute_line_says_the_category_as_a_named_blank_and_still_pastes_one_command():
    said = progress.attribute_line(RUN)
    (command,) = all_paste(said)
    assert command == f'routemark attribute --run {RUN} "$WHOSE" --reason "$WHY"', command
    _the_category_sentence_in(said)


def test_the_line_after_a_review_that_said_fail_says_the_category_the_same_way(ready, capsys):
    _, out = _a_failed_review_said(ready, capsys)
    _the_category_sentence_in(out)
    assert progress.category_said() in " ".join(out.split()), out


def test_the_controller_skills_and_the_reference_say_when_to_give_the_category():
    """Brief PB's step 6: one sentence each on when to give `--category` (an attempt that failed or was sent
    back, after reading the kept output; one of the five words; `other` when none fits; never the reviewer's
    words)."""
    from routemark import skills

    for name in ("routemark-claude-code/SKILL.md", "routemark-codex/SKILL.md", "routemark/REFERENCE.md"):
        text = " ".join((skills.packaged_dir() / name).read_text().split())
        said = [sentence for sentence in text.split(". ") if "--category" in sentence]
        assert len(said) == 1, f"{name} says --category in {len(said)} sentences: {said}"
        [sentence] = said
        for words in (*FIVE, "kept output", "sent back", "when none fits", "never the reviewer's words"):
            assert words in sentence, f"{name}'s sentence does not say {words!r}: {sentence}"
