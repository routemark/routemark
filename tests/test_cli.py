"""What `routemark --help` prints: the top-level command descriptions.

Parked finding, 2026-09-21 overnight W4 dry run: "routemark --help" showed
internal ids in two command descriptions, "(Q-17)" on `direct` and "(FIX-6)"
on `attribute`. The skills checker reads the parser, not the help text, so
nothing depends on them staying.
"""

from routemark import cli


def test_help_does_not_show_internal_requirement_ids():
    text = cli._parser().format_help()
    assert "(Q-17)" not in text, text
    assert "(FIX-6)" not in text, text


# --- AUTO-4: whether a person is at a terminal is the command line's fact -----


def _what_merge_is_handed(monkeypatch, at_a_terminal, argv):
    from routemark import merge

    handed = {}

    def a_merge(run_id, **kwargs):
        handed.update(kwargs)
        return {"commit": "c0ffee", "cost": None}

    monkeypatch.setattr(merge, "merge", a_merge)
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: at_a_terminal)
    assert cli.main(["merge", "--run", "a-run", "--json", *argv]) == 0
    return handed


def test_merge_is_told_whether_a_person_is_at_a_terminal_and_nothing_else_has_a_say(monkeypatch, capsys):
    waiving = ["--waive-review", "--waived-by", "Sam", "--reason", "I read it"]
    assert _what_merge_is_handed(monkeypatch, True, waiving)["at_a_terminal"] is True
    assert _what_merge_is_handed(monkeypatch, False, waiving)["at_a_terminal"] is False
    # An environment variable is the other place a switch would hide.
    monkeypatch.setenv("ROUTEMARK_IN_PERSON", "1")
    monkeypatch.setenv("ROUTEMARK_AT_A_TERMINAL", "1")
    assert _what_merge_is_handed(monkeypatch, False, waiving)["at_a_terminal"] is False


def test_the_terminal_asked_about_is_standard_input_the_one_skills_install_asks_about(monkeypatch):
    import io
    import sys

    monkeypatch.setattr(sys, "stdin", io.StringIO(""))  # a pipe, a file, /dev/null: not a terminal
    assert cli._at_a_terminal() is False


def test_a_closed_standard_input_is_not_a_terminal_and_does_not_raise(monkeypatch):
    """D3 (parking-lot): with file descriptor 0 CLOSED, `sys.stdin` is None and the old
    `sys.stdin.isatty()` raised `AttributeError`, ending `merge --waive-review` (and
    `skills install`, `project add`, which read the same helper) in a traceback instead of
    the AUTO-4 refusal with its handed-over command."""
    import sys

    monkeypatch.setattr(sys, "stdin", None)
    assert cli._at_a_terminal() is False


def test_the_help_for_the_two_in_person_flags_says_they_need_a_person_at_a_terminal():
    commands = next(action for action in cli._parser()._actions if getattr(action, "choices", None)
                    and "merge" in action.choices)
    said = " ".join(commands.choices["merge"].format_help().split())
    assert said.count("person at a terminal") == 2, said


# --- the launch pack, track L: the help reads as one voice, for a stranger -----


def _flat(text: str) -> str:
    return " ".join(text.split())


def _subcommand(name: str):
    commands = next(action for action in cli._parser()._actions if getattr(action, "choices", None)
                    and name in action.choices)
    return commands.choices[name]


def test_the_top_level_help_says_what_routemark_is_and_defines_the_controller():
    said = _flat(cli._parser().format_help())
    assert "the Controller, the model in charge" in said, said
    assert "delegate" in said and "private copy" in said, said
    assert "never exits by itself" not in said, said
    assert "one task at a time" not in said, said  # several runs can be live at once


def test_every_run_flag_is_described_the_same_way():
    for name in ("progress", "wait", "stop", "answer", "attribute", "judge", "verdict", "merge", "abandon"):
        said = _flat(_subcommand(name).format_help())
        assert "--run RUN_ID the run id, which `delegate` prints first" in said, (name, said)


def test_the_wait_help_says_the_run_flag_repeats():
    """ROU-198, the round's sheet row 6 at the founder's A (2026-10-25): nothing else tells a user the flag repeats."""
    said = _flat(_subcommand("wait").format_help())
    assert ("--run RUN_ID the run id, which `delegate` prints first; give it once for each run to wait on "
            "several, and the wait returns for the first that needs you") in said, said


def test_the_kind_flag_no_longer_says_nothing_reads_it():
    said = _flat(_subcommand("delegate").format_help())
    assert "nothing reads it yet" not in said, said
    assert "track record" in said, said


# --- the overnight of 2026-10-02, track B2, cut 7: `delegate --help` read in a first task -----------


def test_the_delegate_help_says_the_three_flags_rule_once():
    """It was said three times, word for word, once under each of --harness, --provider and --model."""
    said = _flat(_subcommand("delegate").format_help())
    assert said.count("all three or none") == 1, said
    assert "last combination that worked on this project, else on this machine" in said, said
    for flag in ("--provider PROVIDER", "--model MODEL"):
        assert "--harness" in said.rsplit(flag, 1)[1][:30], (flag, said)


def test_the_delegate_help_names_no_requirement_ids():
    """Each id followed a sentence that already states its rule (the sweep's parked row 18, for
    `delegate` alone: the founder has not decided it for every command)."""
    import re

    said = _flat(_subcommand("delegate").format_help())
    assert not re.findall(r"\b[A-Z]+-\d+\b", said), re.findall(r"\b[A-Z]+-\d+\b", said)
