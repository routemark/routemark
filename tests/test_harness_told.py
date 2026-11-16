"""F36: what a run's own harness tells its delegate, given beside the asking paragraph.

OpenCode refuses, unattended, a command that names a path outside the project, and the refusal
ends the run (Codex's settle delegate ran `cd /private/tmp` after nine minutes of good work;
streaks did `cp` to `/tmp` on 2026-09-23). That is harness knowledge: the adapter says it
(`told_to_the_delegate`), and `delegate` passes it on without naming the harness.
"""

from __future__ import annotations

from pathlib import Path

from routemark import delegate
from test_delegate import again, contract, log_of, ready  # noqa: F401
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixture)


def test_an_opencode_delegate_is_told_its_harness_rule_before_how_to_ask(machine):
    from routemark.harnesses import opencode
    plain = delegate.read_contract(contract(machine))
    said = opencode.told_to_the_delegate()
    assert isinstance(said, str) and said.strip(), said
    for words in ("outside the current directory", "ends your run", "/tmp", "mkdir -p work && cd work",
                  "ask folder"):
        assert words in said, words
    for fenced in (False, True):
        given = delegate.prompt(plain, fenced, adapter=opencode)
        assert said in given, "the adapter's paragraph was not given"
        assert given.index(said) < given.index(delegate.ASKING), "it does not come before ASKING"


def test_a_harness_whose_adapter_says_nothing_gives_its_delegate_no_paragraph(machine):
    import types

    from routemark.harnesses import opencode, prime
    plain = delegate.read_contract(contract(machine))
    bare = delegate.prompt(plain, False)
    assert opencode.told_to_the_delegate() not in bare
    assert delegate.prompt(plain, False, adapter=prime) == bare, "prime's adapter added words"
    assert delegate.prompt(plain, False, adapter=types.SimpleNamespace(NAME="other")) == bare


def test_a_delegated_opencode_run_and_its_continuation_are_given_the_paragraph(ready):
    from routemark.harnesses import opencode
    from test_continuation_reason import last_task_given
    from test_delegate import reviewed
    machine, _ = ready
    said = opencode.told_to_the_delegate()
    asking = delegate.ASKING
    first = reviewed(ready)
    given = last_task_given(machine, 0)
    assert said in given and given.index(said) < given.index(asking), given[:400]
    before = len(log_of(machine))
    again(ready, first)
    given = last_task_given(machine, before)
    reference = given.split("The task, for reference")[1]
    assert said in reference and reference.index(said) < reference.index(asking)


def test_delegate_py_never_names_a_harness_outside_its_comments():
    import io
    import tokenize
    source = (Path(delegate.__file__)).read_text()
    named = [token.string for token in tokenize.generate_tokens(io.StringIO(source).readline)
             if token.type != tokenize.COMMENT and "opencode" in token.string.lower()]
    assert named == [], named


def test_a_run_carried_on_with_an_instruction_is_given_the_paragraph_too(ready):
    """Review of F36: `instruction_prompt` took the adapter untested; a stopped run carried on with
    `--instruction` must be told the harness's rule like a first attempt."""
    from routemark.harnesses import opencode
    from test_continuation_reason import instruction_file, last_task_given, stopped_by_hand
    machine, _ = ready
    said, asking = opencode.told_to_the_delegate(), delegate.ASKING
    first = stopped_by_hand(ready)
    before = len(log_of(machine))
    again(ready, first, instruction=instruction_file(machine))
    reference = last_task_given(machine, before).split("The task, for reference")[1]
    assert said in reference and reference.index(said) < reference.index(asking), reference[:400]
