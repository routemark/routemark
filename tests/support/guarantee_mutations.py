"""Break each guarantee's mechanism, one at a time, and check its own test catches it.

    PYTHONPATH=$PWD/src .venv/bin/python tests/support/guarantee_mutations.py

`--list` prints the rows -- test, mechanism -- and runs nothing. `--only
TEST` (a name from `--list`, or the full `file::test` it is short for) runs
that one row alone, for checking a single row after changing it rather than
sitting through the whole table again. A SIGINT or SIGTERM part-way through a
mutation restores the file it was applied to before this process ends,
alongside the ordinary `finally` `run` already had, because a signal's
default action does not run one.

A guarantee test that cannot fail is paperwork. For each mutation below, this
runs the one test named for it and counts the mutation CAUGHT only when pytest
reports that test FAILED and what pytest printed matches the mutation's own
`expect`, which is the guarantee's own assertion. Anything else is a SURVIVOR
and is printed as one: the test passing, an ERROR (a collection or setup fault
is never the test catching anything), or a failure somewhere else -- because a
tool that accepted those would be measuring whether the suite is fragile rather
than whether the guarantee is guarded.

A test that DECLINES to run on this machine -- because it needs something the
machine will not do, such as saying which processes exist -- is reported as
"not checked" and counted as neither. Reading a skip as a pass is how a
guarantee comes to look guarded on a machine that never looked at it; reading
one as a survivor would cry wolf. The summary says how many were not checked,
and the exit code is non-zero only for real survivors.

Three things make it stop before it runs anything, rather than report:

* a module-level test function in tests/guarantees/ with no row here and no
  entry in NO_MECHANISM. The list is read out of those files, so "every
  guarantee has one" is checked rather than asserted in a comment somebody has
  to keep true. A test CLASS in one of those files is refused rather than
  enumerated: there are none, none are wanted, and one would otherwise slip
  past this count unnoticed;
* a mutation whose old text is not in its file exactly once, so one that has
  quietly stopped applying is a failure and not a pass;
* a test that does not pass with the source as it stands, because a test that
  is already broken proves nothing when it breaks again.

What this enforces, exactly: for every (test, mechanism) pair written down
here, removing that mechanism makes that test fail on that assertion, and no
test in tests/guarantees/ is without such a pair. It says nothing about
mechanisms nobody wrote down, nothing about the ordinary tests beyond the three
listed at the end, and it is not a proof that the product is correct.

Some rows break the DRIVER rather than the product, because a locked test reads
the product through it. Those model the honest mistakes a driver can make while
the command line moves under it -- handing back nothing, or names without the
contents -- and check that a locked test says so rather than passing over them.
They are not a defence against a driver written to deceive: no locked test over
an unlocked driver can be, and review of every change to it is the control for
that.

The source is restored from bytes held in memory, never with a checkout: a
checkout would also throw away uncommitted work in the same file.

It is a tool, not a test: pytest does not collect it (no `test_` in its name,
nothing in it is a test function) and it is not part of the suite. Run it when
a guarantee test changes and when the module under one does. It prints the
table of what it saw, ready to paste.
"""

from __future__ import annotations

import argparse
import re
import signal
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

REPO = Path(__file__).resolve().parents[2]


def _where(name: str) -> str:
    """A guarantee test file: in tests/guarantees/ while it is a candidate, tests/charter/ once accepted.

    A module is written with its guarantee tests in `tests/guarantees/`, and
    the founder moves them into `tests/charter/` when he accepts the module.
    Each file moves on its own, so each is looked for on its own: a table
    that assumed they all moved together would refuse to start for every
    guarantee the moment one of them did.
    """
    accepted = f"tests/charter/{name}"
    return accepted if (REPO / accepted).exists() else f"tests/guarantees/{name}"


DELEG = _where("test_delegate_guarantees.py")
DELEG_ENVIRONMENT = _where("test_delegate_environment_guarantees.py")
JUDGE = _where("test_judge_guarantees.py")
MERGE = _where("test_merge_guarantees.py")
MERGE_READBACK = _where("test_merge_readback_guarantees.py")
OBSERVE = _where("test_observe_guarantees.py")
GUARANTEE_FILES = (DELEG, DELEG_ENVIRONMENT, JUDGE, MERGE, MERGE_READBACK, OBSERVE)
ORDINARY_JUDGE = "tests/test_judge.py"
ORDINARY_MERGE = "tests/test_merge.py"
ORDINARY_PROGRESS = "tests/test_progress.py"
ORDINARY_POST_RUN = "tests/test_b10_post_run.py"
ORDINARY_KEPT_WORDS = "tests/test_kept_words.py"
ORDINARY_LEAN_LOG = "tests/test_prime_lean_log.py"
ORDINARY_KEY_BLOCK = "tests/test_prime_key_block_across_updates.py"
ORDINARY_PI = "tests/test_harness_pi.py"
# The harness's launch environment, which is the other half of DELEG-2 and has
# its own ordinary test. The locked test of the same thing cannot hold the
# `PWD` line on its own: its delegate is a shell script, and a shell corrects
# `PWD` for itself before the mutation could show (Codex, 2026-09-21).
ORDINARY_DELEGATE_LAUNCH = "tests/test_delegate_launch.py"

COPY_PY = "src/routemark/copy.py"
JUDGE_PY = "src/routemark/judge.py"
MERGE_PY = "src/routemark/merge.py"
DELEGATE_PY = "src/routemark/delegate.py"
CREDENTIALS_PY = "src/routemark/credentials.py"
PROGRESS_PY = "src/routemark/progress.py"
PRIME_PY = "src/routemark/harnesses/prime.py"
CLI_PY = "src/routemark/cli.py"
# The driver is not the product, but a locked test reads the product through it,
# so a helper that quietly hands back nothing is its own way of taking a
# guarantee out. The mutations that loosen one live here with the rest.
DRIVER = "tests/support/routemark_driver.py"

WHAT_TAKES_A_NUMBER = ('    """The two things a user clears or accepts by a number `judge` '
                       'printed (SAFE-4, JUDGE-4)."""\n'
                       '    return ("a clearing", "an acceptance")')
HANDS_BACK_NOTHING = ('    """The two things a user clears or accepts by a number `judge` '
                      'printed (SAFE-4, JUDGE-4)."""\n'
                      "    return ()")

WHERE_THE_WORK_SITS = ('    """The three places an attempt\'s work sits: the copy, the '
                       'Controller\'s store, the export."""')
NO_PLACES_AT_ALL = WHERE_THE_WORK_SITS + "\n    return {}"

# A haystack a test searches for a credential it must NOT find. Emptied, every
# such question answers yes while Routemark leaks the lot.
KEPT_NOTHING = (DRIVER, "return _everything_under(machine.state)", 'return ""')
KEPT_NOTHING_APART_FROM = (
    DRIVER, "return _everything_under(machine.state, the_result_itself)", 'return ""')

# The same haystack refactored to list what Routemark kept by NAME and not by
# content: an honest mistake, which still holds every run id, so the run-id
# control passes and only a witness in the contents catches it.
KEPT_ONLY_THE_NAMES = (
    DRIVER, "return _everything_under(machine.state)",
    'return "\\n".join(str(path) for path in sorted(machine.state.rglob("*")))')
KEPT_ONLY_THE_NAMES_APART_FROM = (
    DRIVER, "return _everything_under(machine.state, the_result_itself)",
    "leave_out = [str(Path(where).resolve()) for where in the_result_itself]\n"
    '    return "\\n".join(\n'
    '        str(path) for path in sorted(machine.state.rglob("*"))\n'
    "        if not any(str(path.resolve()).startswith(where) for where in leave_out))")
NO_RECORD_AT_ALL = (
    DRIVER, 'return json.loads((machine.state / "runs" / run_id / "run.json").read_text())',
    "return {}")
NO_ACCOUNT_OF_THE_CLEAN_UP = (
    DRIVER, '    done = _run(machine, "clean-up", "--json", env=env)\n'
            "    return done, (json.loads(done.stdout) if done.returncode == 0 else None)",
    '    done = _run(machine, "clean-up", "--json", env=env)\n'
    '    return done, {"reclaimed": [], "removed": [], "found": []}')

# The harness's raw words are kept as they came: the mechanism Codex removed at
# the same time as emptying the haystack, which is how the pair got through.
#
# Since the words are written AS THEY ARRIVE (OBS-1), that mechanism is the
# redactor the stream goes through: the line is written out before it has been
# redacted, so the value sits in the run's log for as long as the run lasts.
# This is now what keeps a credential out of what Routemark kept.
WRITES_THE_LINE_BEFORE_REDACTING_IT = (
    CREDENTIALS_PY, "        cleaned = redact(text)", "        cleaned = text")

# The other half, which used to be the same line: what a run's RECORD keeps of
# the harness's words -- its final message, and its own error and last words it states.
# Those come from the text in memory, not from the log, so this is its own
# mechanism with its own test. Since the F2 round (2026-10-06, the founder: "exit
# facts first then the redaction") it is the remover run over what the adapter
# read off the raw output, as the structure the record keeps, and no longer a
# pass over the whole output before the read.
KEEPS_THE_RAW_WORDS_IN_THE_RECORD = (
    DELEGATE_PY,
    "        said = credentials.redact_all_said(read)",
    "        said = dict(read)")
# The same line, the remover kept but in the wrong form: the adapter's words redacted as plain
# text, one line at a time, and not in the form the stream carried them (the round's second fix
# pass), so a value on a later line than its name, which the stream form removed, is kept.
KEEPS_THE_WORDS_IN_THE_PLAIN_FORM = (
    DELEGATE_PY,
    "        said = credentials.redact_all_said(read)",
    "        said = credentials.redact_all(read)")
# Prime's error words are removed a second time, inside its adapter, before they
# are cut to length (a cut can halve a key, and half a key is not found): a test
# of `harness_error` itself breaks both copies together, or it watches one that
# the other still holds.
PRIME_CUTS_ITS_ERROR_WORDS_REDACTED = (
    "src/routemark/harnesses/prime.py",
    "    value = credentials.redact_said(value)",
    "    value = value")
# What the record keeps of the harness's standard error, its last lines, cut from
# standard error redacted whole.
# Pi's pieces after a key block's first line: each update of that reply is kept without its event, so
# no piece of the body reaches the kept log; handing the line back whole keeps the body a piece at a
# time (the Pi round, track P; the founder's rule of 2026-10-09 on Pi's own shape).
PI_KEEPS_EVERY_PIECE_AFTER_THE_FIRST_LINE = (
    "src/routemark/harnesses/pi.py",
    '        return _without(raw, "assistantMessageEvent")',
    "        return raw")
KEEPS_THE_RAW_LAST_LINES_OF_STDERR = (
    DELEGATE_PY,
    "            said_last = _the_last_lines(credentials.redact(errors))",
    "            said_last = _the_last_lines(errors)")
# The harness's words redacted in the form the stream carried them (`redact_said`): written
# back into a line of JSON, where the rules read them beside their name as one string, line
# breaks and all, and read back. Without the reading back -- the last fallback taken every time
# -- nothing of the words is kept: the value goes, and so do the words around it. Its test asks
# for both, since a test asking only for the value to be gone passes a remover that keeps nothing
# (the round's third fix pass, which made that fallback `[removed]`).
NEVER_READS_THE_WORDS_BACK = (
    CREDENTIALS_PY,
    "        said = json.loads(redact(line))",
    "        said = None")
# A key block's body removed from the words while they are plain text, before the line of JSON is
# made (`redact_said`'s first line). Without it the body is removed inside the line with a real
# line break after it, the line no longer decodes, and nothing of the words is kept (Codex, the
# round's third fix pass; behind a CRLF the body was then not removed at all, until the follow-up).
REMOVES_A_KEY_BLOCK_INSIDE_THE_LINE = (
    CREDENTIALS_PY,
    '    text = _KEY_BODY.sub(lambda m: m.group(1) + REMOVED + "\\n", text)\n'
    "    line = json.dumps({_SAID_UNDER: text}",
    "    line = json.dumps({_SAID_UNDER: text}")
# What is kept of words whose redacted line does not read back as JSON: nothing. A fallback to the
# plain text, redacted one line at a time, can keep more than the stream form did.
FALLS_BACK_TO_THE_PLAIN_TEXT = (
    CREDENTIALS_PY,
    "    return REMOVED  # words the stream form cannot read back: nothing of them is kept",
    "    return redact(text)  # words the stream form cannot read back: nothing of them is kept")
# A key block's line breaks, written as a JSON string's escape: `\\n`, and `\\r\\n` behind CRLF
# endings. Read as `\\n` alone, a CRLF block inside one line of the harness's stream kept its body
# in the run's log (the F2 round's follow-up). Two copies, not redundant: the block within one line
# (`_KEY_BODY`), and a body line after a header line (`_ONLY_KEY_MATERIAL`, the stream's state).
# (Since the founder's decision 14 of the stream 3 build each reads an escape however many times it
# is escaped, `\\+`; these two still take out the CRLF and nothing else.)
READS_A_KEY_BLOCKS_ESCAPED_BREAK_AS_LF_ALONE = (
    CREDENTIALS_PY, r'|(?:\\+r)?\\+n)+")', r'|\\+n)+")')
READS_A_BODY_LINES_ESCAPED_BREAK_AS_LF_ALONE = (
    CREDENTIALS_PY, r'|(?:\\+r)?\\+n)*")', r'|\\+n)*")')
# The founder's answer of 2026-10-09, for a harness that sends a reply a piece at a time: a line its
# adapter cut is not written down once the line as the harness wrote it holds a key block's first
# line. Taken out, every piece is written down through the remover, which knows no piece of a body.
_A_PIECE_IS_ALWAYS_WRITTEN = (
    CREDENTIALS_PY, "        if kept is not raw and _KEY_HEADER.search(raw):", "        if False:")
# Two fields an adapter cuts to length, each its own copy of the remover: the cut
# falls on what the remover has already seen, so a key the cut halves is gone and
# not half kept (the F2 round's review). OpenCode's goes through its `_cut`, which
# its error words share; Prime's `stopReason` is cut where it is read.
OPENCODE_CUTS_BEFORE_REDACTING = (
    "src/routemark/harnesses/opencode.py",
    "    value = credentials.redact_said(value)",
    "    value = value")
PRIME_CUTS_HOW_IT_ENDED_BEFORE_REDACTING = (
    "src/routemark/harnesses/prime.py",
    '    return {"reason": credentials.redact_said(reason)[:40] if isinstance(reason, str) else None,',
    '    return {"reason": reason[:40] if isinstance(reason, str) else None,')
# The pass the F2 round took out, put back: the whole raw output through the
# remover before the harness's facts are written.
REDACTS_THE_WHOLE_OUTPUT_BEFORE_THE_FACTS = (
    DELEGATE_PY,
    '        this_run_session = read.get("session")\n',
    '        this_run_session = read.get("session")\n        output = credentials.redact(output)\n')


# Routemark's own phase after the harness has ended: the harness's facts written the moment it
# ends, and what a stop does while Routemark finishes its own checks (delegate._carry_out).
_THE_FACTS_WAIT_FOR_THE_CHECKS = (
    DELEGATE_PY,
    "        _write(record_dir, account)\n        finishing.facts_are_kept()\n",
    "        finishing.facts_are_kept()\n")
_A_STOP_ENDS_THE_CHECKS = (
    DELEGATE_PY,
    "        if len(self.after) > 1 and self.facts_kept:\n            self._end(number)",
    "        if True:\n            self._end(number)")
# Codex's round on 0.1.0b10: a second stop ended the process before the harness's facts were kept.
_A_SECOND_STOP_BEFORE_THE_FACTS_ENDS_IT = (
    DELEGATE_PY,
    "        if len(self.after) > 1 and self.facts_kept:\n",
    "        if len(self.after) > 1:\n")


class Mutation(NamedTuple):
    """One mechanism, broken; the test that must catch it; and how it must fail.

    `edits` is everything that has to change together for the break to be one
    coherent thing and for the source to stay valid Python. Two mechanisms are
    never put in one entry: each gets its own row, so the table says which of
    them the test is actually holding.
    """

    test: str
    what: str
    expect: str  # a regex that must appear in what pytest printed
    edits: list[tuple[str, str, str]]


# Three things written into the user's own repository just before the merge
# decides anything: a loose object, a ref, and a change to the index. None of
# them shows on the surface, which is the point -- "it stops before anything
# changes" has to mean the whole repository, or a refused merge quietly leaves
# the user something they did not ask for and cannot see.
_BEFORE_IT_DECIDES = (
    '    say(f"Merging the tree {tree}{what} onto {branch} in {root}.")'
)


def _preflight(does: str) -> tuple[str, str, str]:
    return (MERGE_PY, _BEFORE_IT_DECIDES, _BEFORE_IT_DECIDES + "\n    " + does)


WRITES_AN_OBJECT = _preflight(
    'copy.git(["hash-object", "-w", "--stdin"], cwd=root, stdin=b"preflight changed repository")')
WRITES_A_REF = _preflight(
    'copy.git(["update-ref", "refs/heads/routemark-was-here", start], cwd=root)')
WRITES_THE_INDEX = _preflight(
    'copy.git(["update-index", "--assume-unchanged", "README.md"], cwd=root)')

MUTATIONS: list[Mutation] = [
    Mutation(
        f"{DELEG}::test_deleg_2_a_resumed_attempt_still_never_writes_to_the_real_repository",
        "the copy handed to the next attempt keeps its remote naming the real repository",
        r"assert state_of\(repo\) == before",
        [(COPY_PY, '        _run(["remote", "remove", "origin"], cwd=copy)', "        pass"),
         (COPY_PY, "    if remotes or alternates.exists():", "    if alternates.exists():")]),

    # The other half of DELEG-2: the environment the harness is STARTED with.
    # `cwd=` and a private copy are both reached past by a variable, and there
    # are two of them. One filter holds each, in the one place that builds that
    # environment -- there is no second copy of either to take out with it.
    Mutation(
        f"{DELEG_ENVIRONMENT}::test_deleg_2_an_inherited_git_dir_does_not_send_the"
        "_delegates_commit_to_the_real_repository",
        "the user's inherited GIT_* is passed on, so the delegate's ordinary git is steered "
        "back at the real repository",
        r"the delegate's ordinary commit landed in the real repository",
        [(DELEGATE_PY,
          "    environment = {name: value for name, value in os.environ.items()\n"
          '                   if name != "OLDPWD" and not name.startswith("GIT_")}',
          "    environment = {name: value for name, value in os.environ.items() "
          'if name != "OLDPWD"}')]),
    # The `PWD` line, watched by the ORDINARY test rather than the locked one.
    # The locked DELEG-2 test passes with this line gone, because its delegate
    # is a shell script and a shell corrects `PWD` for itself on startup, so
    # the test below is the one that actually holds it (Codex, 2026-09-21). It
    # looks at what the harness is HANDED, which no shell can repair.
    Mutation(
        f"{ORDINARY_DELEGATE_LAUNCH}::test_the_harness_is_told_it_is_in_the_copy_not"
        "_where_the_user_was",
        "the harness keeps the inherited PWD, which names where the user was",
        r"the harness inherited the user's PWD, not the copy's",
        [(DELEGATE_PY, '    environment["PWD"] = str(copy_dir)\n', "")]),

    Mutation(
        f"{JUDGE}::test_judge_1_every_check_works_on_the_captured_tree_and_nothing_else",
        "the project's checks run in the delegate's copy, not the captured export",
        r"a check read the copy as it was at that moment",
        [(JUDGE_PY,
          '"checks": [_run_check(command, export, say, fence) for command in seen.each(chosen.checks)],',
          '"checks": [_run_check(command, copy_dir, say, fence) for command in seen.each(chosen.checks)],')]),

    Mutation(
        f"{JUDGE}::test_judge_2_the_hidden_half_of_acceptance_never_reaches_the_delegate",
        "the hidden half of acceptance goes into the delegate's prompt",
        r"the hidden acceptance was in the delegate's prompt",
        [(DELEGATE_PY,
          "                message = prompt(contract, told_fence, adapter=adapter)\n",
          '                message = prompt(contract, told_fence, adapter=adapter) + "\\n" + "\\n".join(hidden_commands)\n')]),

    Mutation(
        f"{JUDGE}::test_judge_5_the_record_says_which_harness_and_model_reviewed",
        "a verdict is recorded without the reviewer's harness and model being given",
        r"routemark\.problem\(said\)",
        [(JUDGE_PY, "    if not harness or not model:\n        missing =",
          "    if False:\n        missing =")]),
    Mutation(
        f"{JUDGE}::test_judge_5_the_record_says_which_harness_and_model_reviewed",
        "the review records something other than the harness it was told",
        r'review\["harness"\] == "a-harness"',
        [(JUDGE_PY, '        "harness": harness,\n        "model": model,',
          '        "harness": "whatever was lying about",\n        "model": model,')]),

    Mutation(
        f"{JUDGE}::test_safe_5_nothing_in_a_delegates_copy_can_run_code_or_redirect_the_controller",
        "the result is taken by running ordinary git inside the delegate's own copy",
        r"something in the copy ran while the result was read",
        [(COPY_PY, "    files, links = _what_is_there(copy, ignore)",
          '    subprocess.run(["git", "add", "-A", "--", "."], cwd=copy, capture_output=True)\n'
          "    files, links = _what_is_there(copy, ignore)")]),

    Mutation(
        f"{JUDGE}::test_deleg_6_a_delegate_that_changes_the_project_file_is_refused",
        "the project file the start commit had is never compared with the result's",
        r'refused\(done\) == "DELEG-6"',
        [(JUDGE_PY,
          "    started, now = _the_project_file(where_it_started), _the_project_file(judged)\n"
          "    if now == started:",
          "    started, now = _the_project_file(where_it_started), _the_project_file(judged)\n"
          "    if True:")]),
    Mutation(
        f"{JUDGE}::test_deleg_6_a_delegate_that_leaves_it_alone_is_judged",
        "every result is refused for DELEG-6, whatever the delegate did",
        r"assert done\.returncode == 0",
        [(JUDGE_PY,
          "    started, now = _the_project_file(where_it_started), _the_project_file(judged)\n"
          "    if now == started:",
          "    started, now = _the_project_file(where_it_started), _the_project_file(judged)\n"
          "    if False:")]),

    Mutation(
        f"{MERGE}::test_merge_1_what_merges_is_the_judged_tree_however_the_export_and_the_copy"
        "_are_tampered_with",
        "the tree is taken from the export as it now stands, not the Controller's store",
        r'record\["tree"\] == judged_tree',
        [(MERGE_PY, "    landed = _land(run_id, account, judgement, accepted, waiver, say)",
          '    judgement = {**judgement, "tree": copy.snapshot(Path(judgement["export"]), '
          "_the_store(run_id))}\n"
          "    landed = _land(run_id, account, judgement, accepted, waiver, say)")]),

    # The target-moved rows went with that refusal (round 2, 2026-09-23): a branch that moved is
    # now caught up on, and `test_merge_1_catch_up_guarantees.py` holds what replaced it. The
    # founder's two locked tests of the old wording fail by design until he edits them
    # (docs/reviews/rounds-2-3/charter-edits-proposed.md), and this tool will not start while a
    # row names a test that fails.

    # The third MERGE-1 mechanism, and the one neither locked test above holds:
    # what the commit git just BUILT carries. Both of them pass with this block
    # gone (Codex, 2026-09-21), because neither can make `commit-tree` answer
    # for a tree nobody asked for. There is no second copy of this readback --
    # the commit id goes straight to `update-ref` from here.
    Mutation(
        f"{MERGE_READBACK}::test_merge_1_a_commit_built_over_another_tree_is_refused"
        "_and_the_branch_does_not_move",
        "the commit just built is never read back, so whatever tree it carries is what merges",
        r'refused\(done\) == "MERGE-1"',
        [(MERGE_PY,
          '    carried = copy.said(copy.git(["rev-parse", "--verify", commit + "^{tree}"], cwd=root))\n'
          "    if carried != tree:\n"
          "        raise Refusal(\n"
          '            "MERGE-1",\n'
          '            f"the commit just built for run {run_id} carries the tree {carried}, '
          'not the tree {tree} "\n'
          '            "that was judged, so it was not put anywhere.",\n'
          '            "This is a fault in Routemark. Report it. Nothing has been merged and '
          'nothing has moved.",\n'
          "        )\n",
          "")]),

    Mutation(
        f"{MERGE}::test_merge_4_the_users_uncommitted_work_survives_a_merge",
        "the working directory is brought across with a hard reset",
        r"the user was editing the readme",
        [(MERGE_PY,
          '        brought = copy.git(["read-tree", "-m", "-u", start, tree], cwd=root, ok=(0, 128))',
          '        brought = copy.git(["reset", "--hard", commit], cwd=root, ok=(0, 128))')]),
    Mutation(
        f"{MERGE}::test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before"
        "_anything_moves",
        "the read-tree dry run's answer is ignored",
        r'refused\(done\) == "MERGE-4"',
        [(MERGE_PY, "    if would.returncode == 0:\n        return", "    if True:\n        return")]),
    Mutation(
        f"{MERGE}::test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before"
        "_anything_moves",
        "the result is brought into the user's repository before MERGE-4 is asked",
        r"a merge that stopped had changed the user's repository",
        [(MERGE_PY,
          "    if here:\n        _the_working_directory_would_lose_nothing(root, start, tree, store)\n"
          "    _every_object_arrived(root, tree, run_id, _bring_the_objects_across(store, tree, root))",
          "    _every_object_arrived(root, tree, run_id, _bring_the_objects_across(store, tree, root))\n"
          "    if here:\n        _the_working_directory_would_lose_nothing(root, start, tree, store)")]),
    Mutation(
        f"{MERGE}::test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before"
        "_anything_moves",
        "an unrelated object is written into the user's repository before the dry run",
        r"a merge that stopped had changed the user's repository",
        [WRITES_AN_OBJECT]),
    Mutation(
        f"{MERGE}::test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before"
        "_anything_moves",
        "a ref is made in the user's repository before the dry run",
        r"a merge that stopped had changed the user's repository",
        [WRITES_A_REF]),
    Mutation(
        f"{MERGE}::test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before"
        "_anything_moves",
        "the user's index is written before the dry run",
        r"a merge that stopped had changed the user's repository",
        [WRITES_THE_INDEX]),

    Mutation(
        f"{MERGE}::test_merge_2_a_result_nobody_reviewed_does_not_merge",
        "the review is never looked at",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY, "    if waiver is not None:\n        return None, None  # the waiver is an exception to the review",
          "    if True:\n        return None, None  # the waiver is an exception to the review")]),
    Mutation(
        f"{MERGE}::test_merge_2_a_verdict_given_on_another_tree_does_not_merge",
        "the review's tree is never compared with the judgement's",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY, '    elif review.get("tree") != judgement["tree"]:', "    elif False:")]),
    Mutation(
        f"{MERGE}::test_merge_2_a_failed_review_does_not_merge_but_a_named_waiver_does",
        "the review is never looked at, so a failed one merges",
        r'refused\(turned_down\) == "MERGE-2"',
        [(MERGE_PY, "    if waiver is not None:\n        return None, None  # the waiver is an exception to the review",
          "    if True:\n        return None, None  # the waiver is an exception to the review")]),
    Mutation(
        f"{MERGE}::test_merge_2_a_waiver_nobody_put_their_name_to_does_not_merge",
        "a waiver with no name and no reason is taken as one",
        r"routemark\.problem\(done\)",
        [(MERGE_PY, "    if not by or not reason:\n        raise Problem(",
          "    if False:\n        raise Problem(")]),
    Mutation(
        f"{MERGE}::test_judge_4_a_finding_that_does_not_block_is_accepted_at_merge_with_a_reason",
        "findings that were never accepted are treated as accepted",
        r'refused\(turned_down\) == "MERGE-2"',
        [(MERGE_PY, "    elif outstanding:", "    elif False:")]),

    Mutation(
        f"{MERGE}::test_safe_4_a_credential_in_the_judged_tree_blocks_the_merge_and_no_waiver"
        "_clears_it",
        "the credential check returns early whatever the scan found",
        r'refused\(done\) == "SAFE-4"',
        [(MERGE_PY, "    if findings is not None and not still_open:", "    if True:")]),
    Mutation(
        f"{MERGE}::test_safe_4_every_finding_cleared_by_a_named_user_merges_and_the_run_says"
        "_who_and_why",
        "what was cleared is left off the run's record",
        r'record\["cleared"\]\] == \[1, 2\]',
        [(MERGE_PY, '"waiver": waiver, "cleared": cleared, **(floor or {})}',
          '"waiver": waiver, "cleared": [], **(floor or {})}')]),
    Mutation(
        f"{MERGE}::test_safe_4_numbers_read_on_one_capture_never_clear_the_findings_of_another",
        "the tree a clearing names is never compared with the tree now judged",
        r"routemark\.problem\(done\)",
        [(MERGE_PY, '    if not asked or on_tree == judgement["tree"]:', "    if True:")]),
    Mutation(
        f"{MERGE}::test_safe_4_clearing_some_of_the_findings_still_blocks_the_merge",
        "findings nobody cleared are not counted as still open",
        r'refused\(done\) == "SAFE-4"',
        [(MERGE_PY,
          '    still_open = [] if findings is None else [\n        one["number"] for one in findings\n'
          '        if not any(entry["number"] == one["number"] for entry in cleared)]',
          "    still_open = []")]),
    Mutation(
        f"{MERGE}::test_safe_4_a_finding_is_not_cleared_by_somebody_who_will_not_give_a_name",
        "a credential finding is cleared without anybody putting their name to it",
        r"routemark\.problem\(done\)",
        [(MERGE_PY, "    if asked and not by:\n        raise Problem(",
          "    if False:\n        raise Problem(")]),
    Mutation(
        f"{MERGE}::test_safe_4_a_credential_typed_where_a_number_belongs_is_never_echoed_back",
        "the bad argument is echoed back as typed, not through the remover",
        r"the key was said back to the user",
        # TWO removers stand between that argument and the terminal: the one
        # where the Problem is built, and the one at the single place `main`
        # prints a Problem. Either alone holds the guarantee, so a row that
        # took out one of them was watching a redundant copy and could never
        # fail. Both come out together, which is the mechanism as it actually
        # is (found by the mutation run of 2026-09-21; the survivor was there
        # before this round and is not a regression of it).
        [(CLI_PY, 'f"{credentials.redact(entry)!r} does not start with one.",',
          'f"{entry!r} does not start with one.",'),
         # The single place a Problem is put into words (`_as_said`, the one-command round): `main`
         # prints through it, and so does `delegate` or `wait` when its judging raises.
         (CLI_PY, '    return credentials.redact(f"{stop.message}\\n{stop.next_action}")',
          '    return f"{stop.message}\\n{stop.next_action}"')]),
    Mutation(
        f"{MERGE}::test_safe_4_a_finding_number_is_a_plain_number_and_nothing_that_merely"
        "_looks_like_one",
        "anything Python reads as a number is taken for a finding's number",
        r"routemark\.problem\(done\)",
        [(CLI_PY,
          '        if not (number.isascii() and number.isdigit() and not number.startswith("0")):',
          '        if not number.strip().lstrip("+").isdigit():')]),
    Mutation(
        f"{MERGE}::test_safe_4_clearing_a_credential_finding_does_not_stand_in_for_a_review",
        "the review is never looked at, so clearing a finding is enough",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY, "    if waiver is not None:\n        return None, None  # the waiver is an exception to the review",
          "    if True:\n        return None, None  # the waiver is an exception to the review")]),

    Mutation(
        f"{MERGE}::test_safe_4_a_credential_the_delegate_said_out_loud_is_nowhere_afterwards",
        "the line is written to the run's log before it has been through the remover",
        r"the value is somewhere under Routemark's own state home",
        [WRITES_THE_LINE_BEFORE_REDACTING_IT]),
    # Codex's own probe: the mechanism gone AND the haystack emptied together,
    # which is how it got past. The positive control is what must catch it,
    # because the negative assertion is true of an empty string.
    Mutation(
        f"{MERGE}::test_safe_4_a_credential_the_delegate_said_out_loud_is_nowhere_afterwards",
        "the line is written before it is redacted AND the driver hands back nothing to search",
        r"nothing Routemark kept was looked at",
        [WRITES_THE_LINE_BEFORE_REDACTING_IT, KEPT_NOTHING]),
    # Codex's round-6 probe: the mechanism gone AND the haystack listing names
    # without contents, which keeps every run id and so gets past that control.
    # Only the witness, which sits where the credential would sit, catches it.
    Mutation(
        f"{MERGE}::test_safe_4_a_credential_the_delegate_said_out_loud_is_nowhere_afterwards",
        "the line is written before it is redacted AND the driver lists names without contents",
        r"so the contents of the place a credential would be in were never looked at",
        [WRITES_THE_LINE_BEFORE_REDACTING_IT, KEPT_ONLY_THE_NAMES]),

    # OBS-1 moved the moment a harness's words reach the disk from "when it
    # exits" to "as it speaks". These ask the same question of a run that is
    # STILL GOING, which is the window the change opened.
    Mutation(
        f"{OBSERVE}::test_safe_4_a_credential_said_while_the_run_is_still_going_is_nowhere"
        "_under_the_home",
        "the line is written to the run's log before it has been through the remover",
        r"the value is somewhere under Routemark's state home while the run is still going",
        [WRITES_THE_LINE_BEFORE_REDACTING_IT]),
    Mutation(
        f"{OBSERVE}::test_safe_4_a_credential_said_while_the_run_is_still_going_is_nowhere"
        "_under_the_home",
        "the line is written before it is redacted AND the driver hands back nothing to search",
        r"nothing Routemark kept was looked at",
        [WRITES_THE_LINE_BEFORE_REDACTING_IT, KEPT_NOTHING]),
    Mutation(
        f"{OBSERVE}::test_safe_4_a_credential_the_harness_wrote_in_two_pieces_is_nowhere"
        "_under_the_home",
        "the line is written to the run's log before it has been through the remover",
        r"the value the harness wrote in two pieces is under Routemark's state home",
        [WRITES_THE_LINE_BEFORE_REDACTING_IT]),
    # A second mechanism on the same test, and a different one: the line is
    # redacted, but it is not HELD until it has ended. Each half is redacted on
    # its own, neither half is a value by itself, and the two land back to back
    # in the log with the whole value across the join.
    Mutation(
        f"{OBSERVE}::test_safe_4_a_credential_the_harness_wrote_in_two_pieces_is_nowhere"
        "_under_the_home",
        "a half-finished line is written out as soon as it arrives, rather than held until it ends",
        r"the value the harness wrote in two pieces is under Routemark's state home",
        [(CREDENTIALS_PY,
          "        self._waiting += text\n        while True:\n"
          '            line, newline, rest = self._waiting.partition("\\n")\n'
          "            if not newline:\n                break",
          "        self._waiting += text\n        while True:\n"
          '            line, newline, rest = self._waiting.partition("\\n")\n'
          "            if not newline:\n"
          "                waiting, self._waiting = self._waiting, \"\"\n"
          "                self._wrote(self._which, waiting, self._cleaned(waiting))\n"
          "                break")]),

    # The harness's OTHER stream. A remover wired up to the one everybody
    # thinks of leaves the other going straight to the disk.
    Mutation(
        f"{OBSERVE}::test_safe_4_a_credential_the_harness_said_on_its_other_stream_is_nowhere"
        "_under_the_home",
        "what the harness says on stderr goes to the log without going through the remover",
        r"the value the harness said on its other stream is under Routemark's state home",
        [(CREDENTIALS_PY, "        cleaned = redact(text)",
          '        cleaned = text if self._which == "stderr" else redact(text)')]),

    # The join. Each stream's last words handed over as they stand -- no
    # newline of their own -- so the two land on one line of the one file both
    # streams are kept in, and between them are a value neither of them said.
    Mutation(
        f"{OBSERVE}::test_safe_4_the_last_words_of_the_two_streams_never_make_a_value"
        "_between_them",
        "a stream's last, unfinished line is handed on without a newline of its own",
        r"the two streams' last words were put on one line and made a value between them",
        [(CREDENTIALS_PY, "            self._line(waiting)",
          "            self._wrote(self._which, waiting, self._cleaned(waiting))")]),
    Mutation(
        f"{MERGE}::test_safe_4_a_working_area_is_scanned_before_clean_up_takes_it_away",
        "the driver hands back nothing to search for what was taken away",
        r"nothing Routemark kept was looked at",
        [KEPT_NOTHING]),
    Mutation(
        f"{MERGE}::test_safe_4_a_working_area_is_scanned_before_clean_up_takes_it_away",
        "the driver lists what Routemark kept by name, without the contents",
        r"so the contents of the place a credential would be in were never looked at",
        [KEPT_ONLY_THE_NAMES]),
    Mutation(
        f"{MERGE}::test_safe_4_a_credential_the_delegate_left_in_its_copy_is_said_when_the"
        "_attempt_stops",
        "the driver hands back nothing to search outside the delegate's own work",
        r"nothing Routemark kept was looked at",
        [KEPT_NOTHING_APART_FROM]),
    Mutation(
        f"{MERGE}::test_safe_4_a_credential_the_delegate_left_in_its_copy_is_said_when_the"
        "_attempt_stops",
        "the driver lists what it kept outside the delegate's work by name, without the contents",
        r"so the contents of the place a credential would be in were never looked at",
        [KEPT_ONLY_THE_NAMES_APART_FROM]),
    Mutation(
        f"{MERGE}::test_safe_4_a_working_areas_own_name_is_never_said_back",
        "the driver hands back no account of what clean-up took away",
        r"clean-up handed back no account of what it took",
        [NO_ACCOUNT_OF_THE_CLEAN_UP]),
    Mutation(
        f"{MERGE}::test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before"
        "_anything_moves",
        "the driver hands back no run record, so what a record does NOT hold is true of nothing",
        r"that is not the record of run",
        [NO_RECORD_AT_ALL]),
    Mutation(
        f"{MERGE}::test_safe_4_a_credential_the_delegate_left_in_its_copy_is_said_when_the"
        "_attempt_stops",
        "the copy is not scanned when the attempt stops",
        r'\{\("leak\.env", 1\)\}',
        [(DELEGATE_PY,
          "    scan, of_what_can_merge = scan_what_can_merge(copy_dir, project_root, start_commit, say)\n",
          '    scan, of_what_can_merge = {"complete": True, "hits": [], "unscanned": []}, True\n')]),
    Mutation(
        f"{MERGE}::test_safe_4_a_working_area_is_scanned_before_clean_up_takes_it_away",
        "a working area no run record owns is taken away without being scanned",
        r"the orphan was taken away without being scanned",
        [(MERGE_PY, "        seen = _what_is_in_a_working_area_no_run_owns(path, say)",
          '        seen = {"complete": True, "hits": [], "unscanned": []}')]),
    Mutation(
        f"{MERGE}::test_safe_4_a_working_areas_own_name_is_never_said_back",
        "the area's own name is said and handed back as it was written",
        r"the name was said back",
        [(MERGE_PY,
          "            said_as = credentials.redact(str(path))\n            removed.append(said_as)",
          "            said_as = str(path)\n            removed.append(said_as)")]),

    Mutation(
        f"{MERGE}::test_safe_4_a_file_the_scanner_could_not_read_blocks_the_merge_until_it"
        "_is_cleared",
        "a file the scanner could not read is not turned into a finding anybody can see or clear",
        r'\[\(1, "big\.bin"\)\]',
        [(JUDGE_PY,
          "    for one in unscanned:\n        if not _something_unscanned(one):\n"
          "            return None\n"
          '        numbered.append({"number": len(numbered) + 1, "reason-unscanned": one["reason"],\n'
          '                         "path": one["path"]})',
          "    for one in unscanned:\n        pass")]),
    Mutation(
        f"{MERGE}::test_safe_4_a_scan_that_is_not_the_scanners_own_blocks_the_merge",
        "the scan's own `complete` is believed instead of its findings being read",
        r'refused\(done\) == "SAFE-4"',
        [(MERGE_PY, '    findings = judge.the_findings_of(judgement.get("credential_scan"))',
          '    findings = [] if (judgement.get("credential_scan") or {}).get("complete") else None')]),

    Mutation(
        f"{MERGE}::test_merge_3_a_merge_reclaims_the_copy_the_store_and_the_export_and_keeps"
        "_the_record",
        "nothing is reclaimed after a merge",
        r"a merge left the attempt's working area behind",
        [(MERGE_PY,
          "        _reclaim(record_dir, account, say)\n        _reclaim_the_attempts_before(account, say)",
          "        pass")]),
    Mutation(
        f"{MERGE}::test_merge_3_clean_up_is_the_backstop_and_never_touches_a_run_still_in_flight",
        "clean-up treats every run as finished, including one still in flight",
        r"clean-up took the working area of a run still in flight",
        [(MERGE_PY,
          '        if "merge" in account or "abandoned" in account:\n            finished.append(record.name)',
          "        if True:\n            finished.append(record.name)"),
         (MERGE_PY,
          '        if "merge" not in account and "abandoned" not in account:\n            return None',
          "        if False:\n            return None")]),
    Mutation(
        f"{MERGE}::test_merge_3_a_chain_is_reclaimed_whole_when_whichever_attempt_holds_it_merges",
        "the attempts a merged chain was carried on from are not reclaimed",
        r"the chain's working area outlived the merge",
        [(MERGE_PY,
          "        _reclaim(record_dir, account, say)\n        _reclaim_the_attempts_before(account, say)",
          "        _reclaim(record_dir, account, say)")]),
    Mutation(
        f"{MERGE}::test_merge_3_routemark_never_deletes_a_harness_session_and_shows_the_user_how",
        "the reclaim runs the harness's own session-delete command",
        r"the harness no longer has the session",
        [(MERGE_PY, "    run_id = judge.a_run_id(record_dir.name)\n    work = judge.the_working_area()",
          "    run_id = judge.a_run_id(record_dir.name)\n    import subprocess as _s\n"
          '    _s.run(["opencode", "session", "delete", str(account.get("session") or "none")], '
          "capture_output=True)\n    work = judge.the_working_area()")]),

    Mutation(
        f"{MERGE}::test_merge_3_an_abandoned_attempt_is_reclaimed_and_disk_use_is_seen_per_project",
        "an abandoned attempt's working area is never taken back",
        r'assert not Path\(account\["copy"\]\)\.exists\(\)',
        [(MERGE_PY,
          '        measure.record_on(record_dir, run_id, account, account["abandoned"]["at"], '
          '_write, say)\n        _reclaim(record_dir, account, say)',
          '        measure.record_on(record_dir, run_id, account, account["abandoned"]["at"], '
          '_write, say)')]),

    # A locked guarantee test reads the product through an unlocked driver. If
    # a helper it walks ever hands it nothing, the test must say so rather than
    # pass over an empty collection with its mechanism gone.
    Mutation(
        f"{MERGE}::test_safe_4_a_credential_typed_where_a_number_belongs_is_never_echoed_back",
        "the driver stops naming the two things that take a finding's number",
        r'== \{"a clearing", "an acceptance"\}',
        [(DRIVER, WHAT_TAKES_A_NUMBER, HANDS_BACK_NOTHING)]),
    Mutation(
        f"{MERGE}::test_safe_4_a_finding_number_is_a_plain_number_and_nothing_that_merely"
        "_looks_like_one",
        "the driver stops naming the two things that take a finding's number",
        r'== \{"a clearing", "an acceptance"\}',
        [(DRIVER, WHAT_TAKES_A_NUMBER, HANDS_BACK_NOTHING)]),
    Mutation(
        f"{MERGE}::test_merge_3_a_merge_reclaims_the_copy_the_store_and_the_export_and_keeps"
        "_the_record",
        "the driver stops naming the three places an attempt's work sits",
        r'== \{"copy", "store", "export"\}',
        [(DRIVER, WHERE_THE_WORK_SITS, NO_PLACES_AT_ALL)]),
    Mutation(
        f"{MERGE}::test_merge_3_a_chain_is_reclaimed_whole_when_whichever_attempt_holds_it_merges",
        "the driver stops naming the three places an attempt's work sits",
        r'== \{"copy", "store", "export"\}',
        [(DRIVER, WHERE_THE_WORK_SITS, NO_PLACES_AT_ALL)]),

    Mutation(
        f"{MERGE}::test_merge_4_a_merge_that_would_overwrite_uncommitted_work_stops_before"
        "_anything_moves",
        "a directory in the user's repository is given a new mode before the dry run",
        r"a merge that stopped had changed the user's repository",
        [_preflight("Path(root).chmod(0o700)")]),

    # Four ordinary tests guard a credential leak and a stop that must not stop
    # the tidying up. They are here for the same reason the guarantees are.
    Mutation(
        f"{ORDINARY_PROGRESS}::test_safe_4_the_scan_reads_the_same_text_the_log_holds",
        "the scan when the attempt stops reads the two streams one after the other, "
        "in an order the log does not have",
        r"the scan read the streams in an order the log does not have",
        # Where `_launch` hands back what is scanned: the scan now runs in a helper of its own
        # (`_check_what_the_attempt_left`, 0.1.0b10), after the redacted streams are all that
        # `_carry_out` still holds, so the raw streams one after the other are put in here.
        [(DELEGATE_PY,
          "        return (exit_code, writing.transcript(), writing.of(STDOUT), writing.of(STDERR),",
          '        return (exit_code, writing.of(STDOUT) + "\\n" + writing.of(STDERR), writing.of(STDOUT), '
          "writing.of(STDERR),")]),
    Mutation(
        f"{ORDINARY_PROGRESS}::test_safe_4_what_is_scanned_is_what_would_have_been_kept",
        "what the scan is given is not what would have been kept: one stream's words are left out",
        r"what is scanned is not what would have been kept",
        [(PROGRESS_PY, '            return "".join(raw for _, raw in self._said)',
          '            return "".join(raw for which, raw in self._said if which == "stdout")')]),
    # Routemark's own phase after the harness has ended (the MacBook trial of 2026-09-29, its P0):
    # a stop there must not lose the harness's facts, so that `did_work` is right and `stop` never
    # offers `abandon` for a run that did work. Two mechanisms hold the P0 test, each on its own --
    # the facts written the moment the harness ends, and the handler that lets the checks finish --
    # so its row takes out both, and each has a row of its own on the test that watches it alone.
    Mutation(
        f"{ORDINARY_POST_RUN}::test_a_stop_while_routemark_checks_the_copy_keeps_the_work_and_never"
        "_offers_abandon",
        "a stop in Routemark's own checks ends the process before the harness's facts are written",
        r"after a stop in Routemark's own checks the record says it did no work",
        [_THE_FACTS_WAIT_FOR_THE_CHECKS, _A_STOP_ENDS_THE_CHECKS]),
    Mutation(
        f"{ORDINARY_POST_RUN}::test_the_harnesss_facts_are_on_the_record_before_routemark_checks_the_copy",
        "the harness's facts wait for Routemark's own checks before they reach the record",
        r"the harness's facts are not on the record",
        [_THE_FACTS_WAIT_FOR_THE_CHECKS]),
    Mutation(
        f"{ORDINARY_POST_RUN}::test_one_sigterm_while_routemark_checks_the_copy_lets_the_record_end_whole",
        "the first stop in Routemark's own checks ends the process, so the record never ends whole",
        r"the process died of the signal",
        [_A_STOP_ENDS_THE_CHECKS]),
    Mutation(
        f"{ORDINARY_POST_RUN}::test_two_stops_before_the_harnesss_facts_are_written_never_lose_them",
        "a second stop ends the process before the harness's facts are on the record",
        r"two stops before the harness's facts were written lost them",
        [_A_SECOND_STOP_BEFORE_THE_FACTS_ENDS_IT]),
    # The F2 round (the founder, 2026-10-06: "exit facts first then the redaction"): nothing passes
    # over the harness's whole output before its facts are on the record.
    Mutation(
        f"{ORDINARY_POST_RUN}::test_the_harnesss_facts_are_on_the_record_before_any_pass_over_its_whole_output",
        "the whole output goes through the remover again before the harness's facts are written",
        r"the record did not hold the harness's facts when the first pass over its whole output",
        [REDACTS_THE_WHOLE_OUTPUT_BEFORE_THE_FACTS]),
    # A person's stop, in the one place `delegate` waits without a limit: the
    # harness has gone and left something holding its streams open. Neither of
    # these asks the machine which processes exist, and neither signals a pid
    # this delegation does not own: with the stop not carried through, the
    # streams never end and `delegate` never returns.
    Mutation(
        f"{ORDINARY_PROGRESS}::test_a_stop_reaches_a_delegate_that_outlived_its_harness",
        "a person's stop is not carried through to what the harness started",
        r"the stop did not reach what the harness left holding its streams open",
        [(DELEGATE_PY, "        os.killpg(pgid, signal_number)", "        pass")]),
    Mutation(
        f"{ORDINARY_PROGRESS}::test_a_stop_reaches_a_delegate_that_outlived_its_harness",
        "the group counts as this delegation's only while the harness LEADER is alive, so a "
        "stop during the unbounded wait is forwarded to nobody",
        r"the stop did not reach what the harness left holding its streams open",
        [(DELEGATE_PY,
          "    return harness.poll() is None or any(reader.is_alive() for reader in readers)",
          "    return harness.poll() is None")]),
    Mutation(
        f"{ORDINARY_PROGRESS}::test_a_stop_reaches_a_delegate_that_outlived_its_harness",
        "the handlers are put back as soon as the harness leader has exited, so the stop "
        "lands on Python's own default during the wait that has no limit",
        # Either wording is the same mechanism failing: on a loaded machine
        # this mutation can make the wait time out instead of tripping the
        # Traceback assertion below it, and a test that fails loudly on the
        # timeout is not a test that passed (2026-09-21 survivor, coordinator).
        r"died of the stop rather than carrying it through"
        r"|the stop did not reach what the harness left holding its streams open",
        [(DELEGATE_PY,
          "            exit_code = harness.wait()\n"
          "            # To the END of both streams, with no limit on the waiting. What is",
          "            exit_code = harness.wait()\n"
          "        if True:\n"
          "            # To the END of both streams, with no limit on the waiting. What is")]),
    Mutation(
        f"{ORDINARY_PROGRESS}::test_a_stop_after_everything_has_ended_is_forwarded_to_nobody",
        "a stop is forwarded whatever is left of the delegation, including nothing",
        r"a stop was forwarded to a group that may be somebody else's now",
        [(DELEGATE_PY,
          "    return harness.poll() is None or any(reader.is_alive() for reader in readers)",
          "    return True")]),
    Mutation(
        f"{ORDINARY_PROGRESS}::test_when_the_machine_will_not_say_when_a_process_started"
        "_aliveness_is_unknown",
        "a pid with nothing to check it against is read as alive",
        r"a pid with nothing to check it against was read as alive",
        [(PROGRESS_PY, "        return None  # a pid and nothing to tell it from the next process",
          "        return True  # a pid and nothing to tell it from the next process")]),
    # DELEG-10: the spawn token the launcher puts in a delegate's environment is what tells
    # this run's process from another given the same pid in the same second. Watched by an
    # ordinary test of the launcher's.
    Mutation(
        "tests/test_launcher.py::test_the_right_pid_and_start_with_another_token_is_not_this_run",
        "a process that shows an environment without the run's spawn token is read as this run",
        r"assert True is False",
        [(PROGRESS_PY, "    return True if shown == plain else False", "    return True")]),
    # The same check on Linux, where the environment is read from /proc/<pid>/environ: the other
    # branch of `_carries`, never reached on macOS by the row above. Watched on any machine by the
    # test that plants the file and points `_carries` at it.
    Mutation(
        "tests/test_launcher.py::test_a_start_environment_without_the_token_as_a_whole_entry"
        "_is_not_this_run[another-token]",
        "on Linux, a start environment without the run's spawn token is read as this run",
        r"assert True is False",
        [(PROGRESS_PY, '        return f"{SPAWN_TOKEN}={token}".encode() in started.split(b"\\0")',
          "        return True")]),
    Mutation(
        f"{ORDINARY_PROGRESS}::test_a_credential_in_the_harnesss_final_message_is_not_kept"
        "_on_the_record",
        "what the RECORD keeps of the harness's words -- its final message -- is taken "
        "from the raw text and not from the remover",
        r"the value the harness signed off with is on the run's record",
        [KEEPS_THE_RAW_WORDS_IN_THE_RECORD]),
    # The same mechanism, through Prime, for each of the record's words the F2 round now redacts
    # as the structure they are kept in (2026-10-06): the final message with a value written
    # inside the stream three ways, the harness's own error words, and how its last call ended.
    *(Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_credential_in_primes_final_message_is_not_kept_on_the_record[{case}]",
        "what the record keeps of Prime's final message is taken from the raw text and not from the remover",
        r"the value the harness signed off with is on the run's record",
        [KEEPS_THE_RAW_WORDS_IN_THE_RECORD]) for case in ("key", "quoted-name", "next-line")),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_credential_in_primes_own_error_words_is_not_kept_on_the_record",
        "Prime's error words reach the record as it said them, in harness_error and as its last words",
        r"the value in the harness's error words is in harness_error on the run's record",
        [KEEPS_THE_RAW_WORDS_IN_THE_RECORD, PRIME_CUTS_ITS_ERROR_WORDS_REDACTED]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_credential_in_how_primes_last_call_ended_is_not_kept_on_the_record[whole]",
        "how Prime's last call ended reaches the record as it said it",
        r"the value in how the harness's last call ended is on the run's record",
        # Prime's adapter removes it before its cut as well: a key the cut does not halve is held
        # by either copy alone, so both are taken out together.
        [KEEPS_THE_RAW_WORDS_IN_THE_RECORD, PRIME_CUTS_HOW_IT_ENDED_BEFORE_REDACTING]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_key_the_cut_of_how_primes_last_call_ended_halves_leaves_no_piece_of_it"
        "_on_the_record",
        "Prime's stopReason is cut to 40 characters before the remover sees it, so a key's head is kept",
        r"the head of a key the cut of how the last call ended halved is on the record",
        [PRIME_CUTS_HOW_IT_ENDED_BEFORE_REDACTING]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_key_the_cut_of_what_opencode_asked_halves_leaves_no_piece_of_it"
        "_on_the_record",
        "what OpenCode's delegate asked is cut to 500 characters before the remover sees it, so a key's head is kept",
        r"the head of a key the cut of what was asked halved is on the record",
        [OPENCODE_CUTS_BEFORE_REDACTING]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_key_block_that_ends_the_harnesss_standard_error_leaves_no_line_of_its"
        "_body_on_the_record",
        "the last lines of standard error are cut from it raw, so a key block's body lines are kept",
        r"a line of the key's body is on the run's record",
        [KEEPS_THE_RAW_LAST_LINES_OF_STDERR]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_value_on_a_later_line_than_its_name_goes_and_its_name_stays",
        "the harness's words are never read back out of their redacted line of JSON, so nothing of them is "
        "kept, the words around a value included",
        r"the words around the value were not kept",
        [NEVER_READS_THE_WORDS_BACK]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_value_on_a_later_line_beside_a_key_block_goes_and_the_words_around_it"
        "_stay[block-after-crlf]",
        "a key block's body is left in the harness's words for the line of JSON, where removing it breaks "
        "the line and nothing of the words is kept",
        r"the words were not kept",
        [REMOVES_A_KEY_BLOCK_INSIDE_THE_LINE]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_a_key_block_with_crlf_endings_in_the_final_message_leaves_no_body_line"
        "_in_the_kept_log[opencode]",
        "a key block's escaped line break is read as `\\n` alone, so behind CRLF endings inside one line of the "
        "harness's stream its body is kept in the run's log",
        r"a line of the key's body is in the run's kept log",
        [READS_A_KEY_BLOCKS_ESCAPED_BREAK_AS_LF_ALONE]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_the_log_keeps_no_body_line_of_a_key_block_whose_body_lines_carry_escaped"
        "_crlf_endings",
        "after a key's header line, a body line's escaped line break is read as `\\n` alone, so a body line "
        "with escaped CRLF endings is kept in the run's log",
        r"a body line with escaped CRLF endings after a key's header is in the kept log",
        [READS_A_BODY_LINES_ESCAPED_BREAK_AS_LF_ALONE]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_words_the_stream_form_cannot_read_back_are_kept_as_nothing",
        "words whose redacted line does not read back are redacted as plain text, one line at a time, which "
        "can keep more than the stream form did",
        r"words whose redacted line does not decode were kept as something",
        [FALLS_BACK_TO_THE_PLAIN_TEXT]),
    Mutation(
        f"{ORDINARY_KEPT_WORDS}::test_no_piece_of_a_credential_the_harness_said_reaches_the_record_or_a_printed"
        "_line[opencode-final-later-line-indented]",
        "what the record keeps of the harness's words is redacted as plain text, not in the form the stream "
        "carried it, so a value on a later line than its name reaches the record",
        r"a piece of the value reached",
        [KEEPS_THE_WORDS_IN_THE_PLAIN_FORM]),
    # The round of 2026-10-08 (the founder, 2026-10-07: "Routemark keeps each update's new text and
    # drops the repeated copy of the whole message; every finished message is still kept whole").
    # Prime's adapter says what of a line is kept, and that is what goes through the remover, into
    # the log, into memory and to the scan. One chain, no second copy of any link: the adapter cuts
    # the member, `_carry_out` hands the adapter's say to the launch, the stream asks it of each line.
    Mutation(
        f"{ORDINARY_LEAN_LOG}::test_the_kept_log_holds_no_whole_copy_for_a_finished_message",
        "Prime's adapter keeps an update whole: the copy of the whole message so far is put back",
        r"the kept log holds a whole copy of the message so far in an update of a message that finished",
        [(PRIME_PY, "        return raw[:starts] + raw[ends:]", "        return raw")]),
    Mutation(
        f"{ORDINARY_LEAN_LOG}::test_the_kept_log_holds_no_whole_copy_for_a_finished_message",
        "the adapter's say in what is kept never reaches the launch, so every line is kept whole",
        r"the kept log holds a whole copy of the message so far in an update of a message that finished",
        [(DELEGATE_PY,
          'stopped=stopped, asking=asking, kept_of_a_stream=getattr(adapter, "kept_of_a_stream", None),\n'
          '                holding=holding, harness_name=account["harness"], keyed=keyed, facts=launched)',
          'stopped=stopped, asking=asking, kept_of_a_stream=None,\n'
          '                holding=holding, harness_name=account["harness"], keyed=keyed, facts=launched)')]),
    # The same link through the launcher's child, which carries a run out through the same code.
    Mutation(
        f"{ORDINARY_LEAN_LOG}::test_a_run_the_launchers_child_carries_out_keeps_the_same_lean_log_and_says_its_lines",
        "the adapter's say in what is kept never reaches the launch, so the launcher's child keeps every line whole",
        r"the launcher's child kept a whole copy of the message so far in an update",
        [(DELEGATE_PY,
          'stopped=stopped, asking=asking, kept_of_a_stream=getattr(adapter, "kept_of_a_stream", None),\n'
          '                holding=holding, harness_name=account["harness"], keyed=keyed, facts=launched)',
          'stopped=stopped, asking=asking, kept_of_a_stream=None,\n'
          '                holding=holding, harness_name=account["harness"], keyed=keyed, facts=launched)')]),
    # The form the remover sees (the F2 round's lesson): what is kept is the stream's own characters
    # with one member cut out. Read and written again, its escapes change.
    Mutation(
        f"{ORDINARY_LEAN_LOG}::test_an_update_is_kept_as_the_streams_own_characters_less_its_whole_message"
        "[message-in-the-middle]",
        "what is kept of an update is the line read and written again without its message, not its own "
        "characters with the member cut out",
        r"what is kept of an update is not the stream's own characters with the `message` member cut out",
        [(PRIME_PY, "        return raw[:starts] + raw[ends:]",
          '        return json.dumps({name: value for name, value, _, _ in members if name != "message"},\n'
          '                          ensure_ascii=False, separators=(",", ":"))')]),
    # "Every finished message is still kept whole": only an update loses its `message`.
    Mutation(
        f"{ORDINARY_LEAN_LOG}::test_a_finished_message_is_kept_whole_and_is_what_the_remover_always_left_of_it",
        "every event that carries a message loses it, a finished message's own `message_end` included",
        r"a finished message is not kept whole for the scan",
        [(PRIME_PY,
          '        if kind[0] != "message_update" or "assistantMessageEvent" not in (member[0] for member in members):\n'
          "            return raw  # not an update, or one with no new text beside its message: kept whole",
          "        pass")]),
    # A message that never finished keeps its last update's whole copy (the coordinator's addition
    # to his words: it keeps more, never less), so the scan sees no less of it than it did.
    Mutation(
        f"{ORDINARY_LEAN_LOG}::test_a_message_with_no_end_keeps_its_last_whole_copy_and_the_scan_still_sees_a_value"
        "_split_across_updates",
        "nothing is kept back for a stream's end, so a message that never ended keeps only its updates' new text",
        r"the last update's whole copy is not what the scan is given for a message that never ended",
        [(CREDENTIALS_PY, "        last = self._kept.ended() if self._kept is not None else None",
          "        last = None")]),
    # The remover's one piece of state, an open key block, read off the line as the harness wrote it.
    # Since the founder's answer of 2026-10-09 a piece whose whole line holds a key block's first line
    # is not written down, and the block is open after it: the state is set in the one place such a
    # line goes (`RedactedAsItArrives._not_written`).
    Mutation(
        f"{ORDINARY_LEAN_LOG}::test_a_body_line_after_an_update_whose_whole_message_alone_holds_the_header_is_still"
        "_removed",
        "a piece that is not written down opens no key block, so a plain line of a body after it is kept",
        r"a key block's body line is kept after an update whose whole message held the block's header",
        [(CREDENTIALS_PY,
          '        self._wrote(self._which, raw + "\\n", REMOVED + "\\n")\n        self._in_a_key_block = True',
          '        self._wrote(self._which, raw + "\\n", REMOVED + "\\n")')]),
    # The founder's answer of 2026-10-09: "Once a key block's first line has appeared in a reply,
    # nothing more of that reply's pieces is kept; the whole reply is still kept, cleaned, at its end,
    # as today. It keeps less, never more." Three places a piece can reach the log, each its own link
    # and none a copy of another: a line the adapter cut (`_line`); the one line the adapter keeps
    # back for the stream's end (`ended`), which carries the last piece of a reply that never ended
    # beside the reply so far; and, since the stream 3 build's fix pass, a last line the stream
    # stopped in the middle of, which the adapter cannot cut (`ended`). Each has a test that feeds
    # it alone.
    Mutation(
        f"{ORDINARY_PI}::test_across_pis_pieces_no_piece_of_a_key_blocks_body_is_left_in_the_kept_log[text_delta]",
        "Pi's pieces after a key block's first line are kept whole, so the block's body is in the kept log a "
        "piece at a time",
        r"a piece of the key block's body is in the kept log",
        [PI_KEEPS_EVERY_PIECE_AFTER_THE_FIRST_LINE]),
    Mutation(
        f"{ORDINARY_KEY_BLOCK}::test_across_primes_updates_no_piece_of_a_key_blocks_body_is_left_in_the_kept_log"
        "[text]",
        "a piece of a reply is written down whatever the reply so far holds, a key block's first line included",
        r"a piece of the key block's body is in the kept log, in the line kept of an update",
        [_A_PIECE_IS_ALWAYS_WRITTEN]),
    Mutation(
        f"{ORDINARY_KEY_BLOCK}::test_across_primes_updates_no_piece_of_a_key_blocks_body_is_left_in_the_kept_log"
        "[thinking]",
        "a piece of a reply is written down whatever the reply so far holds, a key block's first line included",
        r"a piece of the key block's body is in the kept log, in the line kept of an update",
        [_A_PIECE_IS_ALWAYS_WRITTEN]),
    Mutation(
        f"{ORDINARY_KEY_BLOCK}::test_the_updates_of_a_reply_that_never_ended_leave_no_piece_of_the_body_in_the_kept"
        "_log",
        "a piece of a reply is written down whatever the reply so far holds, a key block's first line included",
        r"in the line kept of an update of a reply that never ended",
        [_A_PIECE_IS_ALWAYS_WRITTEN]),
    Mutation(
        f"{ORDINARY_KEY_BLOCK}::test_the_piece_on_which_the_first_line_is_first_seen_whole_is_itself_not_kept"
        "[in-two-pieces]",
        "a piece is not written down only when the first line stands whole in what the reply held BEFORE "
        "it, so the piece that completes a first line, and carries the start of the body, is kept",
        r"the piece on which the first line is first seen whole, or one after it, is kept",
        [(CREDENTIALS_PY, "        if kept is not raw and _KEY_HEADER.search(raw):",
          "        if kept is not raw and self._in_a_key_block and _KEY_HEADER.search(raw):")]),
    Mutation(
        f"{ORDINARY_KEY_BLOCK}::test_the_last_update_handed_back_whole_leaves_no_piece_of_the_body_in_the_kept_log",
        "the line the adapter kept back for the stream's end is written down through the remover, which "
        "cleans the reply so far and leaves the last piece beside it",
        r"in the last update handed back whole when the stream stopped",
        [(CREDENTIALS_PY, "        if _KEY_HEADER.search(last):", "        if False:")]),
    Mutation(
        f"{ORDINARY_KEY_BLOCK}::test_a_last_line_the_stream_stopped_in_the_middle_of_leaves_no_piece_of_the_body_in"
        "_the_kept_log[cut-in-its-own-piece]",
        "a last line the stream stopped in the middle of is written down through the remover, which cleans "
        "the reply so far and leaves the update's own piece beside it",
        r"in the last line, which the stream stopped in the middle of",
        [(CREDENTIALS_PY, "            if self._kept is not None and _KEY_HEADER.search(waiting):",
          "            if False:")]),
    Mutation(
        f"{ORDINARY_KEY_BLOCK}::test_across_primes_updates_no_piece_of_a_key_blocks_body_is_left_in_the_kept_log"
        "[text]",
        "a line that is not written down is not kept in memory either, so the scan no longer sees it",
        r"what is kept in memory for the scan when the attempt stops is not each update's piece, as it was",
        [(CREDENTIALS_PY,
          '        self._wrote(self._which, raw + "\\n", REMOVED + "\\n")\n        self._in_a_key_block = True',
          '        self._wrote(self._which, REMOVED + "\\n", REMOVED + "\\n")\n        self._in_a_key_block = True')]),
    Mutation(
        f"{ORDINARY_JUDGE}::test_a_verdict_never_says_a_credential_shaped_harness_or_model_back",
        "what the user typed for the harness goes back into the command as it came",
        r"SYNTHETIC_KEY not in said",
        [(JUDGE_PY,
          "    said = credentials.redact(given) if given else \"\"",
          "    said = given if given else \"\"")]),
    Mutation(
        f"{ORDINARY_JUDGE}::test_the_command_a_verdict_hands_back_can_be_pasted_as_it_stands",
        "the harness goes into the command unquoted, so a name with a space in it breaks it",
        r"does not survive being read back as one word",
        [(JUDGE_PY,
          "    return shlex.quote(said) if said else f'\"${variable}\"'",
          "    return said if said else f'\"${variable}\"'")]),
    Mutation(
        f"{ORDINARY_MERGE}::test_a_clean_up_scan_of_a_shape_nobody_expected_still_removes_the_area",
        "only what the scan call itself raises is caught, so a fault in making the report escapes",
        r"KeyError: 'hits'",
        [(MERGE_PY,
          "    except Exception as error:  # noqa: BLE001 -- a report is not a reason to stop tidying up",
          "    except OSError as error:  # only what the scan call itself raises")]),
]

# --- AUTO-4: the two in-person commands need a person at a real terminal ------
#
# One block, added to the table above rather than written into it, so that it
# reads as one thing. There are two mechanisms and each has its own rows. The
# first is the stop itself, which is ONE call in `merge.merge` and has no second
# copy: both commands go through it, so it is taken out once for each of the two
# tests. The second is the fact the stop asks about, which only the command line
# can establish: handed in as "yes" whatever standard input is, the stop is
# still there and stops nothing.
AUTO_4 = _where("test_auto_4_in_person_guarantees.py")
GUARANTEE_FILES += (AUTO_4,)
_AUTO_4_A_WAIVER = (f"{AUTO_4}::test_auto_4_a_review_is_not_waived_with_nobody_at_a_terminal"
                    "_and_the_user_is_handed_the_command")
_AUTO_4_A_CLEARING = (f"{AUTO_4}::test_auto_4_a_credential_finding_is_not_cleared_with_nobody_at_a_terminal"
                      "_and_the_user_is_handed_the_command")
_NOBODY_ASKS_WHETHER_A_PERSON_IS_THERE = (
    MERGE_PY,
    "    _only_with_a_person_at_a_terminal(at_a_terminal, run_id, accept, waiver, clearings, "
    "cleared_by, on_tree,\n"
    "                                      accept_check)\n",
    "")
MUTATIONS += [
    Mutation(
        _AUTO_4_A_WAIVER,
        "a waiver is never asked whether a person is at a terminal, so a Controller's own waiver merges",
        r'refused\(done\) == "AUTO-4"',
        [_NOBODY_ASKS_WHETHER_A_PERSON_IS_THERE]),
    Mutation(
        _AUTO_4_A_CLEARING,
        "a clearing is never asked whether a person is at a terminal, so a Controller's own clearing "
        "merges past a credential finding",
        r'refused\(done\) == "AUTO-4"',
        [_NOBODY_ASKS_WHETHER_A_PERSON_IS_THERE]),
    Mutation(
        _AUTO_4_A_WAIVER,
        "the command line says a person is at a terminal whatever its standard input is",
        r'refused\(done\) == "AUTO-4"',
        [(CLI_PY, "        at_a_terminal=_at_a_terminal(),", "        at_a_terminal=True,")]),
]

# A line of pytest's own short summary, anchored to its shape -- the word, then
# a path ending in .py -- so that the word ERROR inside an assertion message or
# a captured log line of a test that really did FAIL is not read as one. An
# ERROR is a collection or setup fault: it is never the test catching anything,
# and one anywhere in the run means the run proved nothing.
AN_ERROR = re.compile(r"(?m)^ERROR +\S+\.py(?:::|\s|$)")


# JUDGE-3, the half the environment can undo: what a CHECK is started with (the
# phase 1b sitting, answer 5). One filter holds it, `judge._environment`, and
# `_run_check` is the only thing that starts a check, for both halves of
# acceptance -- there is no second copy to take out with it. `copy._environment`
# and `delegate._started_in` drop `GIT_*` too, but for Routemark's own git and
# for the harness: neither is on a check's path, and with this one line gone the
# test fails, which is how that was checked rather than read. The driver hands
# the inherited variables through as they are.
#
# File, row and its place in GUARANTEE_FILES are one block on purpose: another
# row was being added to this file at the same time. Fold them into the lists
# above whenever that is convenient; nothing reads them before this point.
JUDGE_CHECK_ENVIRONMENT = _where("test_judge_3_check_environment_guarantees.py")
GUARANTEE_FILES += (JUDGE_CHECK_ENVIRONMENT,)
MUTATIONS.append(Mutation(
    f"{JUDGE_CHECK_ENVIRONMENT}::test_judge_3_an_inherited_git_dir_does_not_send_a_checks"
    "_commit_to_the_real_repository",
    "the user's inherited GIT_* is passed on to a check, so its ordinary git is steered back "
    "at the real repository",
    r"a check's ordinary commit landed in the real repository",
    [(JUDGE_PY,
      "    return {key: value for key, value in os.environ.items() "
      'if not key.startswith("GIT_")}',
      "    return dict(os.environ)")]))


# JUDGE-5: an adversarial review is recorded beside the Controller's review and
# never replaces it, and a merge reads the Controller's review and nothing else
# (the founder, 2026-09-21). Two mechanisms, each with its own rows, and each is
# one line with no second copy. The first is WHERE an adversarial verdict is
# written, `judge._record_verdict`: written over `review` it IS the review, and
# then an adversarial fail blocks the merge the Controller passed. The second is
# WHICH review a merge reads, the one read in `merge._what_the_review_stops` (the review's part of
# `merge._the_review_must_allow_this`, MERGE-2's one stop):
# reading an adversarial one when there is one lets an adversarial pass through,
# over the Controller's fail and with no Controller's review at all, and lets an
# adversarial fail block. `merge.merge` reads `review` a second time for the
# findings being accepted, which decides nothing about whether a review passed.
#
# One block, like the two above, for the same reason.
JUDGE_ADVERSARIAL = _where("test_judge_5_adversarial_review_guarantees.py")
GUARANTEE_FILES += (JUDGE_ADVERSARIAL,)
_WRITTEN_OVER_THE_CONTROLLERS_REVIEW = (
    JUDGE_PY,
    '        account["adversarial_reviews"] = [*(beside if isinstance(beside, list) else []), review]',
    '        account["review"] = review')
_A_MERGE_READS_AN_ADVERSARIAL_REVIEW = (
    MERGE_PY,
    '    review = account.get("review")\n    findings = (review or {}).get("findings") or []\n'
    "    outstanding =",
    '    review = (account.get("adversarial_reviews") or [account.get("review")])[-1]\n'
    '    findings = (review or {}).get("findings") or []\n'
    "    outstanding =")
MUTATIONS += [
    Mutation(
        f"{JUDGE_ADVERSARIAL}::test_judge_5_an_adversarial_verdict_is_kept_beside_the_controllers_review"
        "_and_never_over_it",
        "an adversarial verdict is written over `review`, so it replaces the Controller's review",
        r"an adversarial verdict changed the Controller's review on the record",
        [_WRITTEN_OVER_THE_CONTROLLERS_REVIEW]),
    Mutation(
        f"{JUDGE_ADVERSARIAL}::test_judge_5_a_controllers_pass_merges_the_judged_tree_whatever_an"
        "_adversarial_review_said",
        "an adversarial verdict is written over `review`, so its fail is the review a merge reads",
        r"an adversarial fail blocked a merge the Controller's review passed",
        [_WRITTEN_OVER_THE_CONTROLLERS_REVIEW]),
    Mutation(
        f"{JUDGE_ADVERSARIAL}::test_judge_5_a_controllers_pass_merges_the_judged_tree_whatever_an"
        "_adversarial_review_said",
        "a merge reads an adversarial review when there is one, so an adversarial fail blocks it",
        r"an adversarial fail blocked a merge the Controller's review passed",
        [_A_MERGE_READS_AN_ADVERSARIAL_REVIEW]),
    Mutation(
        f"{JUDGE_ADVERSARIAL}::test_judge_5_an_adversarial_pass_does_not_merge_what_the_controllers"
        "_review_failed",
        "a merge takes an adversarial pass as the review it needs, over the Controller's fail",
        r"an adversarial pass stood in for the Controller's review",
        [_A_MERGE_READS_AN_ADVERSARIAL_REVIEW]),
    Mutation(
        f"{JUDGE_ADVERSARIAL}::test_judge_5_an_adversarial_pass_alone_is_not_the_review_a_merge_needs",
        "a merge takes an adversarial pass as the review it needs, with no Controller's review at all",
        r"an adversarial pass stood in for the Controller's review",
        [_A_MERGE_READS_AN_ADVERSARIAL_REVIEW]),
]


# --- the sandbox guarantee: SAFE-1, SAFE-2, SAFE-3 and DELEG-9's guarantee half ------------------
#
# File, rows and its place in GUARANTEE_FILES are one block, as the two above are.
#
# SAFE-1 has TWO mechanisms and each test gets a row for both: the module's (the argv is started
# through `sandbox-exec` under the profile) and the wiring's (a sandboxed project is fenced at
# all: `delegate.run` for the delegate, `judge._capture` for the checks). Either alone taken out
# leaves the process outside, so neither is a redundant copy of the other; and the module's own
# check (`check_it_holds`) starts its probes by itself and not through `Sandbox.argv`, so it
# still passes with the first one gone and the test fails on its OWN assertion, not on SAFE-2.
#
# DELEG-9's mechanism is `(deny default)`: nothing of the user's is readable because it was never
# allowed. Taken out alone, SAFE-2's check sees a profile that does not hold and refuses first,
# which would fail the test on the wrong assertion; so the check goes with it, in one row.
#
# `Sandbox.environment` drops every inherited `GIT_*` a second time, after `delegate._started_in`
# and `judge._environment` have. No test here is about that rule on a sandboxed project; one that
# is would have to mutate BOTH copies together.
SANDBOX = _where("test_sandbox_guarantees.py")
SANDBOX_PY = "src/routemark/sandbox.py"
GUARANTEE_FILES += (SANDBOX,)

_STARTED_OUTSIDE = (SANDBOX_PY, "        return [SANDBOX_EXEC, \"-f\", str(self.profile), *argv]",
                    "        return list(argv)")
_NEVER_CHECKED = (SANDBOX_PY, "    check_it_holds(profile, write_root, outside, probed_by=probed_by)\n", "")
_SAFE_1_THE_DELEGATE = (f"{SANDBOX}::test_safe_1_a_sandboxed_delegate_cannot_write_to_the_real_repository"
                        "_or_the_users_home")
_SAFE_1_A_CHECK = f"{SANDBOX}::test_safe_1_a_check_on_a_sandboxed_project_cannot_write_outside_the_export"

MUTATIONS += [
    Mutation(
        _SAFE_1_THE_DELEGATE,
        "the harness's argv is handed back as it came, so the delegate is started outside the sandbox",
        r"a sandboxed delegate wrote outside its copy",
        [_STARTED_OUTSIDE]),
    Mutation(
        _SAFE_1_THE_DELEGATE,
        "a sandboxed project's delegation is never fenced: it is laid out and launched as an open one",
        r"a sandboxed delegate wrote outside its copy",
        [(DELEGATE_PY, '    fenced = chosen.containment == "sandboxed"\n', "    fenced = False\n")]),
    Mutation(
        _SAFE_1_A_CHECK,
        "a check's argv is handed back as it came, so the check is started outside the sandbox",
        r"a check on a sandboxed project wrote outside the export",
        [_STARTED_OUTSIDE]),
    Mutation(
        _SAFE_1_A_CHECK,
        "a sandboxed project's checks are never fenced: they run as an open project's do",
        r"a check on a sandboxed project wrote outside the export",
        [(JUDGE_PY, "    fenced = checked_fenced(chosen, run_id, account)\n", "    fenced = False\n")]),
    Mutation(
        f"{SANDBOX}::test_deleg_9_a_sandboxed_delegate_cannot_read_a_deployment_login_in_the_users_home",
        "the profile allows by default, so everything of the user's is readable from inside (and the "
        "check that would notice is taken out with it, or SAFE-2 would refuse first)",
        r"a sandboxed delegate read the user's deployment login",
        [(SANDBOX_PY, '        f"(deny default{_marked(mark)})",\n', '        "(allow default)",\n'), _NEVER_CHECKED]),
    Mutation(
        f"{SANDBOX}::test_safe_2_a_sandbox_that_does_not_hold_on_this_machine_refuses_before_anything"
        "_is_started",
        "the profile is never checked on this machine before work starts",
        r'refused\(done\) == "SAFE-2"',
        [_NEVER_CHECKED]),
    Mutation(
        f"{SANDBOX}::test_safe_2_a_profile_that_has_lost_its_write_fence_does_not_pass_the_check",
        "SAFE-2 never tries to write outside the work area AND never reads the profile's write "
        "grants, so a profile whose write fence has become global passes the check. All three "
        "pieces go together: each of the two probes alone catches it, and so does the grant "
        "reading, so a row taking out fewer would watch a redundant copy and never fail",
        r"DID NOT RAISE",
        [(SANDBOX_PY, '                (write_denied(probe_outside),\n                 "a file could be written outside the delegate\'s work area"),\n                (write_denied(sentinel, through=link),\n                 "a file outside the work area could be written through a link planted inside"),\n', ""),
         (SANDBOX_PY, '    read_off_the_profile = [\n        f"the profile grants writing outside the delegate\'s work area: {line}"\n        for line in write_grants_beyond(written_profile, write_root)\n    ]\n', "    read_off_the_profile = []\n")]),
    Mutation(
        f"{SANDBOX}::test_safe_2_a_write_grant_to_somewhere_else_does_not_pass_the_check",
        "the profile's write grants are never read, so a rule added BESIDE the fence rather than "
        "instead of it leaves every probe denied and the check passing",
        r"DID NOT RAISE",
        [(SANDBOX_PY, '    read_off_the_profile = [\n        f"the profile grants writing outside the delegate\'s work area: {line}"\n        for line in write_grants_beyond(written_profile, write_root)\n    ]\n', "    read_off_the_profile = []\n")]),
    Mutation(
        f"{SANDBOX}::test_safe_3_with_no_sandbox_on_this_machine_a_sandboxed_project_is_refused_and"
        "_an_open_one_is_not",
        "whether this operating system has a sandbox is never asked",
        r'refused\(done\) == "SAFE-3"',
        [(SANDBOX_PY, "    if not available():\n", "    if False:\n")]),
]


# SAFE-4 as the founder reworded it on 2026-09-23: a hit the start commit already
# held, unchanged, in the same file and no more often, does not block; anything
# the attempt brought in still does. The rule lives in ONE place,
# `credentials._it_was_there`, so a single edit there breaks it at stop, at judge
# and at clean-up alike. The size limit on what the start is compared with is
# the exception: it stands in two places (the reader will not fetch a blob that
# large, and the scanner will not count one), and its row takes out both.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_ORIGIN = _where("test_safe_4_already_there_guarantees.py")
GUARANTEE_FILES += (SAFE_4_ORIGIN,)

_THE_RULE = ("    if then is None:\n        return False\n"
             "    return all(now[one] <= then[one] for one in found)")
_EVERY_HIT_ALREADY_THERE = (CREDENTIALS_PY, _THE_RULE, "    return True")
_ALREADY_THERE_UNTOUCHED = (
    f"{SAFE_4_ORIGIN}::test_safe_4_a_key_already_in_the_start_commit_unchanged_does_not_block_and_is_said")

MUTATIONS += [
    Mutation(
        f"{SAFE_4_ORIGIN}::test_safe_4_a_new_key_in_a_new_file_blocks_the_merge_beside_one_already_there",
        "every hit is sorted as already there, whatever the start commit held",
        r'\[\(1, "added\.py"\)\]',
        [_EVERY_HIT_ALREADY_THERE]),
    Mutation(
        f"{SAFE_4_ORIGIN}::test_safe_4_a_key_moved_to_another_file_blocks_the_merge",
        "every hit is sorted as already there, whatever the start commit held",
        r'\["b\.py"\]',
        [_EVERY_HIT_ALREADY_THERE]),
    Mutation(
        f"{SAFE_4_ORIGIN}::test_safe_4_one_more_copy_of_a_key_in_the_same_file_blocks_the_merge",
        "a value counts as already there when the start held it at all, however often",
        r"\[FIXTURE, FIXTURE\]",
        [(CREDENTIALS_PY, "    return all(now[one] <= then[one] for one in found)",
          "    return all(then[one] > 0 for one in found)")]),
    Mutation(
        f"{SAFE_4_ORIGIN}::test_safe_4_a_changed_key_blocks_the_merge",
        "what is compared is a hit's kind, not the text it matched",
        r"\[FIXTURE\]",
        [(CREDENTIALS_PY, "            compared = line[begins:ends]\n", "            compared = kind\n")]),
    Mutation(
        f"{SAFE_4_ORIGIN}::test_safe_4_a_file_too_large_to_compare_at_the_start_counts_its_hits_as"
        "_brought_in",
        "a file larger than the scanner reads at the start commit is read and compared anyway "
        "(both places the limit stands, together)",
        r"\[FIXTURE\]",
        [(COPY_PY, "        if not size.isdigit() or int(size) > self._most:\n",
          "        if not size.isdigit():\n"),
         (CREDENTIALS_PY, "                and len(was[1]) <= MAX_SCAN_BYTES:\n", ":\n")]),
    # What "the same text" is: two rules match less than the secret, and
    # `credentials._each_value` widens each, in one place, to the key's whole
    # block and the assignment's whole line. Each row narrows one back to what
    # the rule matched.
    Mutation(
        f"{SAFE_4_ORIGIN}::test_safe_4_a_private_key_swapped_in_a_python_fixture_blocks_the_merge",
        "a private key is compared as its header alone, not the block from the header to its END line",
        r"assert \[\] == \['key_fixture\.py'\]",
        [(CREDENTIALS_PY,
          "            if _KEY_HEADER.fullmatch(compared):\n"
          "                footer = _KEY_FOOTER.search(text, at + ends)\n"
          "                compared = text[at + begins:footer.end() if footer else len(text)]\n"
          "            elif rule.compares_the_line:\n",
          "            if rule.compares_the_line:\n")]),
    Mutation(
        f"{SAFE_4_ORIGIN}::test_safe_4_a_password_changed_after_the_character_its_value_stops_at_blocks"
        "_the_merge",
        "an assignment is compared as the value its rule matched, not its whole line",
        r"assert \[\] == \['settings\.py'\]",
        [(CREDENTIALS_PY,
          "            elif rule.compares_the_line:\n                compared = line\n", "")]),
    Mutation(
        _ALREADY_THERE_UNTOUCHED,
        "every hit is sorted as brought in, whatever the start commit held",
        r'\["hits"\] == \[\]',
        [(CREDENTIALS_PY, _THE_RULE, "    return False")]),
    Mutation(
        _ALREADY_THERE_UNTOUCHED,
        "the judge's scan is never compared with the start commit",
        r'\["hits"\] == \[\]',
        [(JUDGE_PY,
          '    scan = delegate.scan_against_the_start(export, project_root, account["start_commit"], say)',
          "    scan = credentials.scan(export)")]),
    Mutation(
        _ALREADY_THERE_UNTOUCHED,
        "what was already there is not said when the attempt stops",
        r"nothing was said when the attempt stopped",
        [(DELEGATE_PY, "    already = already_there_in_words(scan, start_commit)\n    if already:\n"
          "        say(already)\n    lines_of: dict[str, list[int]] = {}",
          "    lines_of: dict[str, list[int]] = {}")]),
    Mutation(
        _ALREADY_THERE_UNTOUCHED,
        "what was already there is not said when the result is judged",
        r"nothing was said when it was judged",
        [(JUDGE_PY, '    already = delegate.already_there_in_words(scan, account["start_commit"])\n'
          "    if already:\n        say(already)\n", "")]),
    Mutation(
        _ALREADY_THERE_UNTOUCHED,
        "what was already there is not said at the merge",
        r'said is not None and FIXTURE in said\["named"\]',
        [(MERGE_PY, "    if already:\n        say(already)\n    cleared = _the_scan_of_the_judged_tree",
          "    cleared = _the_scan_of_the_judged_tree")]),
    Mutation(
        _ALREADY_THERE_UNTOUCHED,
        "the scan at clean-up is never compared with the start commit",
        r'reclaimed\["hits"\] == \[\]',
        [(MERGE_PY,
          '        scan, _ = scan_what_can_merge(copy_dir, account.get("project"), account.get("start_commit"), '
          "say)",
          "        scan = credentials.scan(copy_dir)")]),
]


# --- SAFE-4's remover: a credential glued to a terminal colour code ---------------------------------
#
# The rules find a key where its word starts, and the letter ending a colour
# code (the `m` of ESC[31m) joins the key to it. `credentials._matched` reads
# each code as blanks of its own length, in one place, for the remover and the
# scan alike. The row reads the line as it stands.
# File, row and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_COLOUR = _where("test_safe_4_colour_code_guarantees.py")
GUARANTEE_FILES += (SAFE_4_COLOUR,)

MUTATIONS += [
    Mutation(
        f"{SAFE_4_COLOUR}::test_safe_4_a_credential_straight_after_a_colour_code_is_nowhere_under_the_home",
        "a terminal code is read as it stands, so the key glued to it is not a word of its own",
        r"a value straight after a colour code is somewhere under Routemark's state home",
        [(CREDENTIALS_PY, "    seen = _blanked(line)\n", "    seen = line\n")]),
]


# --- SAFE-4's remover: a value inside a string a harness wrote as JSON -------------------------------
#
# The assignment rule reads a backslash with the character after it, and one
# before a quote as part of the quote (`\"`, as a harness writes a quote in a
# JSON string). Two rows, one per half: the escaped opening quote, without
# which the key after it is kept whole; and the backslash left to the quote,
# without which the remover breaks the line and the reader skips it.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_JSON = _where("test_safe_4_json_escape_guarantees.py")
GUARANTEE_FILES += (SAFE_4_JSON,)

MUTATIONS += [
    Mutation(
        f"{SAFE_4_JSON}::test_safe_4_a_credential_quoted_inside_a_json_string_is_nowhere_under_the_home",
        # The strings of a JSON line are also decoded and redacted (`_within_json`, the Track M
        # review), which reads this one level of escaping as well: both copies go together.
        "a quote written `\\\"` is not read as an opening quote, and a JSON line's strings are not "
        "decoded, so the value after it is not found",
        r"a value quoted inside a harness's JSON string is somewhere under Routemark's state home",
        [(CREDENTIALS_PY, r'''r"(?:\\?[\"']" + _A_BLANK + r")?" + _A_VALUE''',
          r'''r"(?:[\"']" + _A_BLANK + r")?" + _A_VALUE'''),
         (CREDENTIALS_PY, "        cleaned.append(_within_json(line, depth))", "        cleaned.append(line)")]),
    Mutation(
        f"{SAFE_4_JSON}::test_safe_4_what_the_remover_takes_out_of_a_json_string_leaves_the_harness_line"
        "_readable",
        "a backslash before a quote is read as part of the value and removed with it",
        r"the remover broke a harness's line of JSON",
        # Two copies of the mechanism since the Codex fix of 2026-09-25 (a value's first character
        # and the rest of it): both mutated together, so neither copy can hold the test up alone.
        [(CREDENTIALS_PY, r'''|\\(?![nrt])[^\s\"']|\\(?![\"'nrt]))"''', r'''|\\)"'''),
         (CREDENTIALS_PY, r'''|\\[^\s\"']|\\(?![\"']))*)"''', r'''|\\)*)"''')]),
    Mutation(
        f"{SAFE_4_JSON}::test_safe_4_a_credential_the_model_wrote_between_escaped_quotes_is_nowhere_under"
        "_the_home",
        "the strings of a line of JSON are not decoded and redacted, only the line as it was written",
        r"a value the model wrote between escaped quotes is somewhere under Routemark's state home",
        [(CREDENTIALS_PY, "        cleaned.append(_within_json(line, depth))", "        cleaned.append(line)")]),
    Mutation(
        f"{SAFE_4_JSON}::test_safe_4_a_credential_whose_name_is_quoted_in_what_the_harness_said_is_nowhere"
        "_under_the_home",
        "a name written in quotes is not read as a credential's name in what a harness said",
        r"a value whose name is quoted, as JSON writes it, is somewhere under Routemark's state home",
        [(CREDENTIALS_PY, "_IN_WHAT_IS_SAID = _RULES + (_A_QUOTED_NAME,)", "_IN_WHAT_IS_SAID = _RULES")]),
    # Codex's review (C1, C3). Strings within strings are decoded to `_DEEPEST`; one level is what
    # the Track M fix read. `progress` redacts the last words again as it prints them, one more
    # level, but the kept log is read raw, so that copy cannot hide the break.
    Mutation(
        f"{SAFE_4_JSON}::test_safe_4_a_credential_in_a_json_string_the_model_wrote_is_nowhere_under_the_home",
        "only the strings of the line itself are decoded, not the strings within them",
        r"a value in a JSON string the model wrote is somewhere under Routemark's state home",
        [(CREDENTIALS_PY, "_DEEPEST = 8\n", "_DEEPEST = 1\n")]),
    Mutation(
        f"{SAFE_4_JSON}::test_safe_4_a_credential_whose_name_is_written_with_an_escape_is_nowhere_under_the_home",
        "a decoded name and its value are redacted apart, never read side by side",
        r"a value whose name is written with an escape is somewhere under Routemark's state home",
        [(CREDENTIALS_PY, "    cleaned_value = _redacted(_beside_its_name(name, value), depth)\n",
          "    cleaned_value = _redacted(value, depth)\n")]),
    Mutation(
        f"{SAFE_4_JSON}::test_safe_4_a_credential_ending_in_a_lone_backslash_is_nowhere_under_the_home",
        "a backslash that escapes no quote ends the value",
        r"a value ending in a lone backslash is somewhere under Routemark's state home",
        [(CREDENTIALS_PY, r'''|\\(?![nrt])[^\s\"']|\\(?![\"'nrt]))"''', r'''|\\(?![nrt])[^\s\"'])"'''),
         (CREDENTIALS_PY, r'''|\\[^\s\"']|\\(?![\"']))*)"''', r'''|\\[^\s\"'])*)"''')]),
]


# --- SAFE-4's scan of a result's files: a quoted name beside a quoted value ---------------------------
#
# The founder's answer C to M-2 (2026-09-24). The files are read by two tuples of
# rules since 2026-09-29, `credentials._IN_FILES` and `_IN_CODE` (the name rule by
# the type of file), for the result and the start commit alike, and both end in
# ONE tuple, `_AFTER_THE_NAME_RULE`, that holds the narrow rule once: taking it
# out of that tuple takes it out of every scan that decides something, in a code
# file and any other. Its narrowness is a row of its own: the files read with the
# wide rule for what a harness said find code such as `"input_tokens":
# input_tokens`. Its value stops where the assignment rule's does, so the whole
# line is compared with the start; that is a row too.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_QUOTED = _where("test_safe_4_quoted_name_guarantees.py")
GUARANTEE_FILES += (SAFE_4_QUOTED,)

_THE_TAIL_OF_EVERY_FILES_RULES = "_AFTER_THE_NAME_RULE = (_A_CREDENTIAL_IN_A_URL, _A_QUOTED_NAME_AND_VALUE)"
_FILES_READ_WITHOUT_IT = (CREDENTIALS_PY, _THE_TAIL_OF_EVERY_FILES_RULES,
                          "_AFTER_THE_NAME_RULE = (_A_CREDENTIAL_IN_A_URL,)")
# The narrow rule's value opens with a quote of either kind (Codex's C2): a row of its own below.
_QUOTED_VALUE = r'''r"\\?[\"']" + _A_BLANK
               + _A_VALUE'''

MUTATIONS += [
    Mutation(
        f"{SAFE_4_QUOTED}::test_safe_4_a_json_config_the_attempt_adds_with_a_quoted_password_blocks_the_merge",
        "the files of a result are not read for a quoted name beside a quoted value",
        r"assert \[\] == \[\(1, 'config\.json'\)\]",
        [_FILES_READ_WITHOUT_IT]),
    Mutation(
        f"{SAFE_4_QUOTED}::test_safe_4_a_python_dict_the_attempt_adds_with_a_quoted_secret_blocks_the_merge",
        "the files of a result are not read for a quoted name beside a quoted value",
        r"assert \[\] == \[\(1, 'settings\.py'\)\]",
        [_FILES_READ_WITHOUT_IT]),
    Mutation(
        f"{SAFE_4_QUOTED}::test_safe_4_a_quoted_password_changed_after_the_character_its_value_stops_at"
        "_blocks_the_merge",
        "a quoted name's value is compared with the start as the value its rule matched, not its whole line",
        r"assert \[\] == \['config\.json'\]",
        [(CREDENTIALS_PY,
          _QUOTED_VALUE + '),\n    3,\n    _is_a_real_secret_value,\n    True,\n',
          _QUOTED_VALUE + '),\n    3,\n    _is_a_real_secret_value,\n    False,\n')]),
    Mutation(
        f"{SAFE_4_QUOTED}::test_safe_4_a_python_dict_whose_name_and_value_are_in_different_quotes_blocks_the_merge",
        "a quoted name's value must open with the name's own quote",
        r"assert \[\] == \[\(1, 'mixed\.py'\)\]",
        [(CREDENTIALS_PY, _QUOTED_VALUE, r'''r"\\?\1" + _A_BLANK
               + _A_VALUE''')]),
    Mutation(
        f"{SAFE_4_QUOTED}::test_safe_4_the_same_quoted_password_already_in_the_start_commit_unchanged_does_not"
        "_block",
        "the files of a result are not read for a quoted name beside a quoted value",
        r"assert \[\] == \[\('config\.json', 2\)\]",
        [_FILES_READ_WITHOUT_IT]),
    Mutation(
        f"{SAFE_4_QUOTED}::test_safe_4_the_same_quoted_password_already_in_the_start_commit_unchanged_does_not"
        "_block",
        "every hit is sorted as brought in, whatever the start commit held",
        r'\["hits"\] == \[\]',
        [(CREDENTIALS_PY, _THE_RULE, "    return False")]),
    Mutation(
        f"{SAFE_4_QUOTED}::test_safe_4_code_that_puts_a_variable_beside_a_quoted_token_name_does_not_block",
        "the files of a result are read with the wide rule for what a harness said: a quoted name beside any "
        "value",
        r"code with a quoted token name and a variable beside it is a finding",
        [(CREDENTIALS_PY, _THE_TAIL_OF_EVERY_FILES_RULES,
          "_AFTER_THE_NAME_RULE = (_A_CREDENTIAL_IN_A_URL, _A_QUOTED_NAME)")]),
]


# --- SAFE-4's scan of a result's files: the name rule, by the type of file ------------------------------
#
# The founder's answer of 2026-09-29: "in a code file, only a quoted value counts;
# unquoted values still count in .env, shell, YAML, INI, Dockerfiles, Makefiles,
# Markdown and any file of a type Routemark does not know; the rules that know a
# key by its own shape are unchanged and fire everywhere; every finding names the
# rule and the name it matched, never the value." Which rules a file is read with
# is decided in ONE place, `credentials._rules_for`; what a code file's rules are,
# in one line, `_IN_CODE`; the finding's words, in `_named_by`.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_NAME_RULE = _where("test_safe_4_name_rule_guarantees.py")
GUARANTEE_FILES += (SAFE_4_NAME_RULE,)

_WHICH_RULES = "    return _IN_CODE if Path(name).suffix.lower() in _CODE_SUFFIXES else _IN_FILES"
_THE_RULES_OF_A_CODE_FILE = "_IN_CODE = _KEY_SHAPES + (_THE_NAME_RULE_IN_CODE,) + _AFTER_THE_NAME_RULE"

MUTATIONS += [
    Mutation(
        f"{SAFE_4_NAME_RULE}::test_safe_4_a_quoted_secret_given_a_credential_name_in_a_code_file_blocks_the_merge",
        "a code file is read without the name rule",
        r"assert \[\] == \[\(1, 'settings\.py'\)\]",
        [(CREDENTIALS_PY, _THE_RULES_OF_A_CODE_FILE, "_IN_CODE = _KEY_SHAPES + _AFTER_THE_NAME_RULE")]),
    Mutation(
        f"{SAFE_4_NAME_RULE}::test_safe_4_a_quoted_secret_given_a_credential_name_in_a_code_file_blocks_the_merge",
        "a finding of the name rule says what it is and not the name it matched",
        r"the finding does not name the name it matched",
        [(CREDENTIALS_PY,
          "        return f\"{_assignment_kind(match)} ({rule}, on the name {redact(match.group('name'))})\"",
          "        return _assignment_kind(match)")]),
    # Codex's round on 0.1.0b10: the finding carries the value it matched. Carried with its name
    # and quotes, the line is caught again by the remover every printed line goes through (a second
    # copy of "never the value"), so the break carries the value bare, as nothing but a finding's
    # own words could put it.
    Mutation(
        f"{SAFE_4_NAME_RULE}::test_safe_4_a_quoted_secret_given_a_credential_name_in_a_code_file_blocks_the_merge",
        "a finding of the name rule carries the value it matched",
        r"judge said the value in a finding",
        [(CREDENTIALS_PY,
          "        return f\"{_assignment_kind(match)} ({rule}, on the name {redact(match.group('name'))})\"",
          "        return f\"{_assignment_kind(match)} ({rule}, on the name {redact(match.group('name'))}) "
          "{match.group(0).split(chr(34))[1]}\"")]),
    Mutation(
        f"{SAFE_4_NAME_RULE}::test_safe_4_an_unquoted_secret_given_a_credential_name_outside_a_code_file_blocks"
        "_the_merge",
        "every file is read as a code file, so an unquoted value counts nowhere",
        r"assert \[\] == \[\(1, 'config\.yaml'\)\]",
        [(CREDENTIALS_PY, _WHICH_RULES, "    return _IN_CODE")]),
    Mutation(
        f"{SAFE_4_NAME_RULE}::test_safe_4_a_key_known_by_its_shape_unquoted_in_a_code_file_blocks_the_merge",
        "a code file is read without the rules that know a key by its own shape",
        r"assert \[\] == \[\(1, 'client\.ts'\)\]",
        [(CREDENTIALS_PY, _THE_RULES_OF_A_CODE_FILE,
          "_IN_CODE = (_THE_NAME_RULE_IN_CODE,) + _AFTER_THE_NAME_RULE")]),
    Mutation(
        f"{SAFE_4_NAME_RULE}::test_safe_4_code_that_gives_a_credential_name_an_expression_does_not_block",
        "a code file is read as strictly as a file of a type Routemark does not know",
        r"code that gives a credential's name an expression is a finding",
        [(CREDENTIALS_PY, _WHICH_RULES, "    return _IN_FILES")]),
]


# The founder's answer of 2026-10-09: "A line of the patch that belongs to a code file is cleaned
# with the rules the scan already reads that file with; every other line is cleaned as today; the
# rules that know a key by its own shape, a URL's login among them, are unchanged and fire
# everywhere." The property held with it: whatever the scan of a file reports on a line is never
# printed on that line of the patch `judge` prints. Which rules a NAME is read with is still
# `_rules_for`'s alone, shared with the scan, so a break there moves both and shows nothing; the
# patch's own links are these. `judge._with_its_files` says whose line each line is, from the
# hunk's count and never from how the line reads, and only for a file whose header gave a file's
# mode (a link's one line is its own text, which the scan reads with the rules for what is said);
# `judge._printed_by_file` hands that to the one place a line is cleaned;
# `credentials.redact_a_line_of` reads a line as a code file's only when every file it is a line
# of has a code file's name, and reads it then with the scan's rules for one, a key block's body
# on the line taken out as the remover takes one.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_PATCH = _where("test_safe_4_patch_by_file_guarantees.py")
GUARANTEE_FILES += (SAFE_4_PATCH,)

_THE_PATCH = f"{SAFE_4_PATCH}::test_safe_4_what_the_scan_reports_on_a_line_is_never_printed_on_that_line_of_the_patch"
_IS_PRINTED = r"what the scan reported on a line is printed on that line of the patch: \["

ORDINARY_PATCH = "tests/test_judge_patch_by_file.py"
# The body rule of a code file's line of the patch, and of each string on it read as what it says.
_NO_BODY_RULE_IN_A_CODE_FILE = (
    CREDENTIALS_PY, '    text = _KEY_BODY.sub(lambda block: block.group(1) + REMOVED + "\\n", text)\n', "")

MUTATIONS += [
    # A URL's login in a code file's line is held twice since the stream 3 build's fix pass: by the
    # scan's rules for the line as written, and, where it stands in a string, by the reading of that
    # string as what it says (`_BY_ITS_OWN_SHAPE`). Both copies are taken out together.
    Mutation(
        _THE_PATCH,
        "a code file's line of the patch is read, as written and inside its strings, with the rules that "
        "know a key by its shape alone, not the rules the scan reads that file with",
        _IS_PRINTED + r"'settings\.py line 1', 'settings\.py line 2', 'settings\.py line 4'\]",
        [(CREDENTIALS_PY, "    return _cleaned_and_read(line, _IN_CODE, 0)",
          "    return _cleaned_and_read(line, _KEY_SHAPES, 0)"),
         (CREDENTIALS_PY, "_BY_ITS_OWN_SHAPE = _KEY_SHAPES + (_A_CREDENTIAL_IN_A_URL,)",
          "_BY_ITS_OWN_SHAPE = _KEY_SHAPES")]),
    # The founder's decision 5 of the stream 3 build (2026-10-09): "on a code file's line each string
    # is still read as what it says, by the rules that know a value by its own shape only." The scan
    # reads no string twice, so the property above does not hold this one: its own test does.
    Mutation(
        f"{ORDINARY_PATCH}::test_in_a_code_file_a_value_known_by_its_own_shape_that_only_reading_a_string_finds_is"
        "_still_removed",
        "a string on a code file's line is not read as what it says",
        r"in a string on a code file's line, is printed in the patch",
        [(CREDENTIALS_PY, "        cleaned = _by_its_own_shape(said, depth + 1)", "        cleaned = said")]),
    # A code file's line and each string on it read as what it says have ONE body rule since the
    # round of the founder's decision 14 (`credentials._cleaned_and_read`). Before it there were
    # two, written out twice, and this row took out the line's own. With a first line now left on
    # the line until its strings are read, the string's copy would have held this line by itself,
    # and the row would have watched a mechanism that was no longer the only one.
    Mutation(
        _THE_PATCH,
        "a key block written on one line of a code file keeps its body in the patch",
        _IS_PRINTED + r"'settings\.py line 5'\]",
        [_NO_BODY_RULE_IN_A_CODE_FILE]),
    Mutation(
        _THE_PATCH,
        "a line that stands in a file under two names is read as a code file's when either name is one",
        _IS_PRINTED + r"'deploy\.cfg line 6'\]",
        [(CREDENTIALS_PY,
          "    if not names or any(_rules_for(name) is not _IN_CODE for name in names):",
          "    if not names or all(_rules_for(name) is not _IN_CODE for name in names):")]),
    Mutation(
        _THE_PATCH,
        "every line of the patch is read as a code file's, whichever file it is a line of",
        _IS_PRINTED + r"'\.env line 1', 'config\.yaml line 2', 'Dockerfile line 2', 'NOTES\.md line 2', "
        r"'deploy\.cfg line 6', 'current\.py line 1', 'limits\.conf line 1'\]",
        [(JUDGE_PY, "        printed.append(_printed(line, as_read, names))",
          '        printed.append(_printed(line, as_read, ("a.py",)))')]),
    # The line of a file git quotes at the end of a hunk's header is a line of that file, read by
    # its rules (the founder's reading 3 of the stream 3 build, confirmed 2026-10-09). The header's
    # own branch, broken alone: the lines of the hunk below it are still read by their file.
    Mutation(
        _THE_PATCH,
        "the line of a file a hunk's header quotes is read as a code file's, whichever file it is a line of",
        _IS_PRINTED + r"'limits\.conf line 1'\]",
        [(JUDGE_PY, "names, of = (was, now), (_BOTH, hunk.end(), False)",
          'names, of = ("a.py",), (_BOTH, hunk.end(), False)')]),
    # A code file's line is read as its projection, as every other line is: the three looks of
    # 2026-09-25 and 26 are held for a file that is no code file, and this row holds them for one
    # that is. (Read as written only, a code file's line with nothing in it to split a value is
    # read exactly as before, so nothing else sees this.)
    Mutation(
        f"{ORDINARY_PATCH}::test_a_key_split_by_a_code_or_an_invisible_character_in_a_code_file_is_still_removed"
        "[colour-code]",
        "a code file's line of the patch is read as it is written and never as its projection",
        r"a key split in a code file's line was printed",
        [(JUDGE_PY, "    redacted = credentials.redact_a_line_of(names, projection)\n",
          '    projection = line if names and all(name.endswith(".py") for name in names) else projection\n'
          "    redacted = credentials.redact_a_line_of(names, projection)\n")]),
    Mutation(
        _THE_PATCH,
        "a link's own text is read as a line of a code file when the link has a code file's name",
        _IS_PRINTED + r"'current\.py line 1'\]",
        [(JUDGE_PY, "                a_file = a_file is not False and mode.group(1) in _A_FILES_MODES",
          "                a_file = True")]),
    Mutation(
        _THE_PATCH,
        "a line of a hunk that reads like one of the two lines that name a file is taken for one",
        _IS_PRINTED + r"'NOTES\.md line 2'\]",
        [(JUDGE_PY, "        elif was_left or now_left:  # a line of the hunk",
          '        elif (was_left or now_left) and not line.startswith(("--- ", "+++ ")):  # a line of the hunk')]),
]

# A key block added as separate LINES of a file (the stream 3 build's finding A-2, already so in
# 0.1.0b25): the scan reports the block on its first line, and every line of its body was printed.
# The fix the founder agreed on 2026-10-09: "the patch printer carries 'a key block is open' from one
# line of a file to the next, as the log's remover does." Three links, none a copy of another:
# `credentials.KeyBlockAcrossLines` opens a block at a first line; `judge._printed_by_file` prints a
# line of an open block's body as `[removed]`; and `judge._with_its_files` says which of the patch's
# two files, the file as it was and the file as it is, each line is the next line of. The first line
# is looked for in two readings of a line, the line as written and its projection, and a plain first
# line is in both: the row that takes the opening out takes it out for both.
_EVERY_BLOCK = r"'deploy_key\.pem line 1', 'fixtures\.py line 1', 'cl.\.pem line 1', 'rotated\.pem line 1'\]"
ORDINARY_PATCH_BLOCK = "tests/test_judge_patch_key_block_across_lines.py"

MUTATIONS += [
    Mutation(
        _THE_PATCH,
        "a line that holds a key block's first line opens no block",
        _IS_PRINTED + _EVERY_BLOCK,
        [(CREDENTIALS_PY,
          "        if any(_KEY_HEADER.search(reading) for reading in as_read):\n            self._open = True",
          "        if False:\n            self._open = True")]),
    Mutation(
        _THE_PATCH,
        "a line of an open key block's body is printed like any other line of the patch",
        _IS_PRINTED + _EVERY_BLOCK,
        [(JUDGE_PY, "        if (the_next_line or own.strip()) and any(open_in[side].holds(own) for side in sides):",
          "        if False:")]),
    Mutation(
        _THE_PATCH,
        "an unchanged line of the patch is the next line of neither file, so a first line that did not "
        "change opens no block",
        _IS_PRINTED + r"'rotated\.pem line 1'\]",
        [(JUDGE_PY, "(was, now), (_BOTH, 1, True)", '(was, now), ("", 1, True)')]),
    # What the property above does not reach, each held by its own test: the patch's two files each
    # carry their own; the line a hunk's header quotes opens a block and never closes one; and what
    # is open ends where another file begins.
    Mutation(
        f"{ORDINARY_PATCH_BLOCK}::test_a_removed_line_that_closes_the_block_in_the_file_as_it_was_leaves_it_open_in"
        "_the_file_as_it_is",
        "one key block is carried for both of the patch's files, so a removed line closes it for the added "
        "lines after it",
        r"an added line of a body is printed after a removed line that closed the block in the file as it was",
        [(JUDGE_PY, "    return {_WAS: credentials.KeyBlockAcrossLines(), _IS: credentials.KeyBlockAcrossLines()}",
          "    return dict.fromkeys((_WAS, _IS), credentials.KeyBlockAcrossLines())")]),
    Mutation(
        f"{ORDINARY_PATCH_BLOCK}::test_a_hunk_below_the_first_line_its_header_quotes_has_no_line_of_the_body_printed",
        "the line of the file a hunk's header quotes opens no block",
        r"lines of the body below the first line a hunk's header quotes are printed",
        [(JUDGE_PY, "names, of = (was, now), (_BOTH, hunk.end(), False)", "names, of = (was, now), None")]),
    Mutation(
        f"{ORDINARY_PATCH_BLOCK}::test_a_block_that_runs_on_from_one_hunk_into_the_next_has_no_line_of_its_body"
        "_printed[the-next-header-quotes-a-line-above-the-block]",
        "the line of the file a hunk's header quotes closes a block, as the next line of the file would",
        r"lines of the body of a block that runs on from one hunk into the next are printed",
        [(JUDGE_PY, "names, of = (was, now), (_BOTH, hunk.end(), False)",
          "names, of = (was, now), (_BOTH, hunk.end(), True)")]),
    Mutation(
        f"{ORDINARY_PATCH_BLOCK}::test_a_block_left_open_where_one_files_lines_end_is_not_open_in_the_next_file",
        "a block one file left open is still open in the next file of the patch",
        r"a line of the next file was read as a line of the block the file before it left open",
        [(JUDGE_PY, "        if of is _ANOTHER_FILE:\n            open_in = _no_key_block_open()\n",
          "        if of is _ANOTHER_FILE:\n            pass\n")]),
]

# A tab or a form feed BETWEEN a word and a value (the stream 3 build's finding A-3, already so in
# 0.1.0b25; the founder's decision 8 of 2026-10-09): the patch's reading takes the character out, the
# value becomes the tail of a longer word, and it was printed on a line the scan reports. A line that
# holds such a character is read both ways (`judge._printed`): as its projection, which is what finds
# a value SPLIT by one, and as it is written, which is how the scan reads it. Where each reading
# finds something, what is printed is what both leave (`judge._left_by_both`), and each of the two
# ways of printing only one of them has its own test.
MUTATIONS += [
    Mutation(
        _THE_PATCH,
        "a line of the patch is read as its projection and never as it is written",
        _IS_PRINTED + r"'keys\.tsv line 2'\]",
        [(JUDGE_PY, "    as_written = credentials.redact_a_line_of(names, line)", "    as_written = line")]),
    Mutation(
        f"{ORDINARY_PATCH}::test_a_key_with_a_tab_inside_it_is_still_removed_whole_when_what_stands_before_the_tab"
        "_is_a_key_too",
        "where each reading of a line finds something, the line as written is printed, redacted, and what "
        "the other reading found is left in it",
        r"what stands after the tab, the rest of the key, is printed",
        [(JUDGE_PY, "    return _made_visible(_left_by_both(redacted, _projection(as_written)))",
          "    return _made_visible(as_written)")]),
    Mutation(
        f"{ORDINARY_PATCH}::test_where_each_reading_of_a_line_finds_another_value_neither_value_is_printed",
        "where each reading of a line finds something, the projection is printed, redacted, and what the "
        "line as written showed is left in it",
        r"the key, which the line as written shows, is printed",
        [(JUDGE_PY, "    return _made_visible(_left_by_both(redacted, _projection(as_written)))",
          "    return _made_visible(redacted)")]),
]

# A key block whose line breaks are escaped MORE THAN ONCE (Codex's re-check of the stream 3 build,
# already so in 0.1.0b25): inside a JSON string that is itself inside a string, all on one line, its
# first line was removed and its body left, in a run's log, on its record and in the printed patch.
# The founder's decision 14 of that build (2026-10-09), A: "The remover reads a key block's line
# breaks however many times they are escaped, the code-file path reads its strings before it cleans
# the line, each with a guarantee test and a row, and one narrow Codex look." The property held
# with it: where the scan reports a key block, no piece of its body is left in what Routemark keeps
# of the run or prints about it.
#
# Four links. Two read a line break in a body, and neither is a copy of the other: `_KEY_BODY`, a
# block within one line, and `_ONLY_KEY_MATERIAL`, a line of a body after a first line (the
# stream's state and the patch printer's). The other two are a code file's line of the patch alone
# (`credentials._cleaned_and_read`): its body rule, and the order, a key block's first line left
# on the line until the strings have been read, so that a string read as what it says still holds
# the first line its body is known by.
#
# The line of code Codex reported, in a code file, is held twice over: by `_KEY_BODY` reading the
# line as it stands, and by the string read while its first line is there, in which the block is
# escaped once less. So the row that takes either out alone leaves that line clean, and says so by
# the lines it does NOT name; the last row takes both out together. A block in a single-quoted
# string (line 4 of the test's code file) is read as the line stands and no other way, and a block
# whose string writes its line breaks `\u000a` (line 3) is known only by the string, read first.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_KEY_BLOCK = _where("test_safe_4_key_block_escaped_guarantees.py")
GUARANTEE_FILES += (SAFE_4_KEY_BLOCK,)

_THE_BODY = (f"{SAFE_4_KEY_BLOCK}::test_safe_4_the_body_of_a_key_block_the_scan_reports_is_not_left_in_what_routemark"
             "_keeps_or_prints")
_IS_LEFT = r"the body of a key block the scan reported is left: \["
# What the harness said, wherever it is kept or printed (`progress` reads the log, cut to length).
_OF_WHAT_WAS_SAID = (r"'the kept log, the text of the file', 'the kept log, the line of code', "
                     r"'the record, the line of code', 'printed by delegate, the line of code', "
                     r"'printed by progress, the text of the file', ")
_READS_A_BLOCKS_BREAK_ESCAPED_ONCE_ONLY = (
    CREDENTIALS_PY, r'|(?:\\+r)?\\+n)+")', r'|(?:\\r)?\\n)+")')
_READS_A_BODY_LINES_BREAK_ESCAPED_ONCE_ONLY = (
    CREDENTIALS_PY, r'|(?:\\+r)?\\+n)*")', r'|(?:\\r)?\\n)*")')
_TAKES_THE_FIRST_LINE_OUT_BEFORE_THE_STRINGS_ARE_READ = (
    CREDENTIALS_PY, "        first_lines = [where for where in found if _KEY_HEADER.fullmatch(line, *where)]",
    "        first_lines = []")

MUTATIONS += [
    Mutation(
        _THE_BODY,
        "a key block's line break is read as itself or escaped once, as before the round: in a block "
        "within one line and in a line of a body after a first line, both together",
        _IS_LEFT + _OF_WHAT_WAS_SAID
        + r"'the patch, fixtures\.py line 4', 'the patch, NOTES\.md line 2', 'the patch, deploy_key\.pem line 1'\]",
        [_READS_A_BLOCKS_BREAK_ESCAPED_ONCE_ONLY, _READS_A_BODY_LINES_BREAK_ESCAPED_ONCE_ONLY]),
    # Each of the two alone, so the table says which of them the test holds where.
    Mutation(
        _THE_BODY,
        "within one line, a key block's line break is read as itself or escaped once only",
        _IS_LEFT + _OF_WHAT_WAS_SAID + r"'the patch, fixtures\.py line 4', 'the patch, NOTES\.md line 2'\]",
        [_READS_A_BLOCKS_BREAK_ESCAPED_ONCE_ONLY]),
    Mutation(
        _THE_BODY,
        "after a first line, a line of a body is known only when its line breaks are escaped once",
        _IS_LEFT + r"'the patch, deploy_key\.pem line 1'\]",
        [_READS_A_BODY_LINES_BREAK_ESCAPED_ONCE_ONLY]),
    Mutation(
        _THE_BODY,
        "a key block's first line is taken out of a code file's line with every other value, before its "
        "strings are read, so a string read as what it says has lost the first line its body is known by",
        _IS_LEFT + r"'the patch, fixtures\.py line 3'\]",
        [_TAKES_THE_FIRST_LINE_OUT_BEFORE_THE_STRINGS_ARE_READ]),
    Mutation(
        _THE_BODY,
        "a code file's line, and each string on it read as what it says, has no body rule",
        _IS_LEFT + r"'the patch, fixtures\.py line 1', 'the patch, fixtures\.py line 2', "
        r"'the patch, fixtures\.py line 3', 'the patch, fixtures\.py line 4'\]",
        [_NO_BODY_RULE_IN_A_CODE_FILE]),
    # The line of code Codex reported, in a code file: both of the things that hold it, together.
    Mutation(
        _THE_BODY,
        "within one line a key block's line break is read escaped once only, AND the first line is taken "
        "out of a code file's line before its strings are read: the two that each hold Codex's line there",
        _IS_LEFT + _OF_WHAT_WAS_SAID
        + r"'the patch, fixtures\.py line 1', 'the patch, fixtures\.py line 2', 'the patch, fixtures\.py line 3', "
        r"'the patch, fixtures\.py line 4', 'the patch, NOTES\.md line 2'\]",
        [_READS_A_BLOCKS_BREAK_ESCAPED_ONCE_ONLY, _TAKES_THE_FIRST_LINE_OUT_BEFORE_THE_STRINGS_ARE_READ]),
]


# MERGE-1 as the founder reworded it on 2026-09-23, and DELEG-3: a result merged after the branch
# moved is the judged change applied three ways on top of where the branch is now, captured,
# scanned and checked, and moved onto the branch from there and only from there. The judged change
# is applied in ONE place (`merge._the_combined_tree`), and both check lists are made in one
# dictionary (`merge._catch_up`), so "the checks skipped on the combined tree" takes out both.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
CATCH_UP = _where("test_merge_1_catch_up_guarantees.py")
GUARANTEE_FILES += (CATCH_UP,)

_J_OVER_T = (MERGE_PY, "    if merged.returncode == 0:\n        return said[0].decode()",
             "    if merged.returncode == 0:\n        return judged")
_NO_CHECKS_ON_THE_COMBINED_TREE = [
    (MERGE_PY, '        "checks": [judge._run_check(command, export, say, fence) for command in seen.each(chosen.checks)],',
     '        "checks": [],'),
    (MERGE_PY, '        "hidden_checks": judge.run_hidden_checks(seen.each(hidden), export, say, fence),',
     '        "hidden_checks": [],')]

MUTATIONS += [
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_what_merges_is_the_judged_change_applied_on_top_of_the_branch",
        "the judged tree is merged as it is over the branch, not its change applied on top",
        r"what merged is not the judged change applied on top of where the branch is now",
        [_J_OVER_T]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_the_branch_moves_on_from_where_it_had_moved_to",
        "the commit is built on the start commit, not on where the branch moved to",
        r"the merge did not land on top of where the branch had moved to",
        [(MERGE_PY, 'copy.git(["commit-tree", tree, "-p", start, "-m", message]',
          'copy.git(["commit-tree", tree, "-p", account["start_commit"], "-m", message]')]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_the_branch_moves_on_from_where_it_had_moved_to",
        "the compare-and-swap is from the start commit, not from where the branch moved to",
        r"could not be moved to",
        [(MERGE_PY, 'moved = copy.git(["update-ref", branch, commit, start], cwd=root, ok=(0, 1, 128))',
          'moved = copy.git(["update-ref", branch, commit, account["start_commit"]], cwd=root, '
          "ok=(0, 1, 128))")]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_the_branch_moving_again_before_the_swap_merges_nothing",
        "the branch moves without a compare-and-swap",
        r"routemark\.problem\(done\)",
        [(MERGE_PY, 'moved = copy.git(["update-ref", branch, commit, start], cwd=root, ok=(0, 1, 128))',
          'moved = copy.git(["update-ref", branch, commit], cwd=root, ok=(0, 1, 128))')]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_the_run_records_the_commit_it_merged_on_top_of",
        "`merged_on_top_of` is not recorded",
        r'record\.get\("merged_on_top_of"\) == onto',
        [(MERGE_PY, '    on_top = {} if caught is None else {"merged_on_top_of": start}', "    on_top = {}")]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_a_merge_that_did_not_move_records_nothing_it_merged_on_top_of",
        "`merged_on_top_of` is recorded on every merge, moved or not",
        r'"merged_on_top_of" not in record',
        [(MERGE_PY, '    on_top = {} if caught is None else {"merged_on_top_of": start}',
          '    on_top = {"merged_on_top_of": start}')]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_the_projects_checks_ran_on_the_combined_tree",
        "the checks are skipped on the combined tree",
        r"the project's checks were not run on the combined tree",
        _NO_CHECKS_ON_THE_COMBINED_TREE),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_a_check_that_fails_only_on_the_combined_tree_stops_the_merge",
        "the checks are skipped on the combined tree",
        r"routemark\.problem\(done\)",
        _NO_CHECKS_ON_THE_COMBINED_TREE),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_a_check_that_fails_only_on_the_combined_tree_stops_the_merge",
        "a check that failed on the combined tree is never looked at",
        r"routemark\.problem\(done\)",
        [(MERGE_PY, "    _every_check_passed_on_the_combined_tree(run_id, caught, root, account)\n", "")]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_the_hidden_checks_run_on_the_combined_tree_too",
        "the checks are skipped on the combined tree",
        r"routemark\.problem\(done\)",
        _NO_CHECKS_ON_THE_COMBINED_TREE),
    Mutation(
        f"{CATCH_UP}::test_merge_1_after_a_move_a_change_the_branch_already_holds_merges_nothing_and_offers_abandon",
        "the combined tree is never compared with the tip's tree",
        r"the abandon command was not offered",
        [(MERGE_PY, "    if combined == tip:\n", "    if False:\n")]),
    Mutation(
        f"{CATCH_UP}::test_merge_1_a_conflict_after_a_move_leaves_the_repository_as_it_was_and_names_the"
        "_continuation",
        "a conflict is not looked at, and the tree with conflict markers in it merges",
        r"routemark\.problem\(done\)",
        [(MERGE_PY, "    if merged.returncode == 0:\n        return said[0].decode()",
          "    if True:\n        return said[0].decode()")]),
    Mutation(
        f"{CATCH_UP}::test_merge_2_after_a_move_a_result_nobody_reviewed_does_not_merge",
        "the review is not read when the branch has moved",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY, "    _the_review_must_allow_this(run_id, account, judgement, accepted, waiver, clearings, None)\n",
          "")]),
    Mutation(
        f"{CATCH_UP}::test_safe_4_after_a_move_a_key_the_delegate_brought_in_blocks_the_combined_tree",
        "the combined tree's scan does not stop the merge",
        r'refused\(done\) == "SAFE-4"',
        [(MERGE_PY, "    cleared = _the_scan_of_the_judged_tree_must_be_clean(\n"
          "        run_id, combined, clearings, cleared_by,\n"
          "        lambda clear, tree: the_blanks_a_merge_needs(account, judgement, moved=True, waived=waiver,\n"
          "                                                     clear=clear, tree=tree))",
          "    cleared = []")]),
    Mutation(
        f"{CATCH_UP}::test_safe_4_after_a_move_a_key_the_user_took_out_is_not_put_back",
        # What stops it first is SAFE-4 on the combined tree, read against where the branch moved
        # to: the key the user took out is one the result would bring back in.
        "the judged tree is merged as it is over the branch, not its change applied on top",
        r"Routemark stopped \(SAFE-4\)",
        [_J_OVER_T]),
    Mutation(
        f"{CATCH_UP}::test_safe_4_after_a_move_a_key_the_user_committed_meanwhile_is_already_there_not_the"
        "_attempts",
        # R2-O1: nothing else pins which commit the combined tree's scan is read against.
        "the combined tree is scanned against the start commit, not where the branch moved to",
        r"a key the user committed after the start was read as the attempt's",
        [(MERGE_PY, '        "credential_scan": scan_against_the_start(export, root, onto, say),',
          '        "credential_scan": scan_against_the_start(export, root, start, say),')]),
    Mutation(
        f"{CATCH_UP}::test_merge_4_the_users_uncommitted_work_survives_a_merge_after_a_move",
        "the working directory is brought across with a hard reset",
        r"the user was editing the readme",
        [(MERGE_PY,
          '        brought = copy.git(["read-tree", "-m", "-u", start, tree], cwd=root, ok=(0, 128))',
          '        brought = copy.git(["reset", "--hard", commit], cwd=root, ok=(0, 128))')]),
]


# The founder's two MERGE-1/MERGE-2 tests, replaced by him on 2026-09-24 after round 2's catch-up
# (docs/reviews/rounds-2-3/charter-edits.patch): each is held by the same mechanisms as the catch-up
# guarantee tests above, so the same texts are taken out.
MUTATIONS += [
    Mutation(
        f"{MERGE}::test_merge_1_a_target_that_moved_is_caught_up_checked_and_merged_on_top_and_the_run"
        "_records_where",
        "the judged tree is merged as it is over the branch, not its change applied on top",
        r"assert done\.returncode == 0",  # its check needs the user's file, so the merge stops first
        [_J_OVER_T]),
    Mutation(
        f"{MERGE}::test_merge_1_a_target_that_moved_is_caught_up_checked_and_merged_on_top_and_the_run"
        "_records_where",
        "the commit is built on the start commit, not on where the branch moved to",
        r"it did not merge on top of where the branch had moved to",
        [(MERGE_PY, 'copy.git(["commit-tree", tree, "-p", start, "-m", message]',
          'copy.git(["commit-tree", tree, "-p", account["start_commit"], "-m", message]')]),
    Mutation(
        f"{MERGE}::test_merge_1_a_target_that_moved_is_caught_up_checked_and_merged_on_top_and_the_run"
        "_records_where",
        "`merged_on_top_of` is not recorded",
        r'record\["merged_on_top_of"\] == moved_to',
        [(MERGE_PY, '    on_top = {} if caught is None else {"merged_on_top_of": start}', "    on_top = {}")]),
    Mutation(
        f"{MERGE}::test_merge_1_a_target_that_moved_is_caught_up_checked_and_merged_on_top_and_the_run"
        "_records_where",
        "the checks are skipped on the combined tree",
        r"the project's checks did not pass on the combined tree",
        _NO_CHECKS_ON_THE_COMBINED_TREE),
    Mutation(
        f"{MERGE}::test_merge_2_a_waiver_does_not_get_past_a_combined_tree_whose_checks_fail",
        "a check that failed on the combined tree is never looked at",
        r"routemark\.problem\(done\)",
        [(MERGE_PY, "    _every_check_passed_on_the_combined_tree(run_id, caught, root, account)\n", "")]),
]


# --- SAFE-4 in what the console serves (CON-1) ----------------------------------------------------
#
# Every JSON document the console serves leaves by one door, `console.out`: the whole structure
# through `credentials.redact_all`, then every string through progress's `_as_data`, which runs the
# remover over each string again before it makes the control characters visible. Either one alone
# holds the guarantee, so the row takes both out together: a row watching one of two redundant
# copies never fails (AGENTS.md). `report --json`'s own remover, inside `report.report`, is not a
# copy of this door: the test is caught by the documents that have none.
# File, row and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_CONSOLE = _where("test_safe_4_console_guarantees.py")
GUARANTEE_FILES += (SAFE_4_CONSOLE,)
CONSOLE_PY = "src/routemark/console.py"

MUTATIONS += [
    Mutation(
        f"{SAFE_4_CONSOLE}::test_safe_4_a_credential_in_a_record_reaches_no_document_the_console_serves",
        "the console's one door out redacts nothing: not the whole document, and not each string as its "
        "control characters are made visible",
        r"a credential planted in a record reached /api/",
        [(CONSOLE_PY, "    document = credentials.redact_all(document)\n", ""),
         (PROGRESS_PY, "    cleaned = credentials.redact(value)\n", "    cleaned = value\n")]),
]


# --- SAFE-4 in what the console serves of a skill made on this machine (CON-1's skills clauses) ---
#
# A skill made here is a file a Controller wrote, and the console shows it: what it says it is for
# in the list, `/api/skills`, and its files' text, a line at a time, in `/api/skill/own/<name>`.
# Two mechanisms hold a credential in one. Each holds what the other cannot, so each has its own
# test and its own row, and neither row watches a copy of the other's mechanism:
#
# * A value on the line BENEATH its name (`api_key:`, then the value set in on the next line). The
#   door reads one string at a time and the text is sent as its lines, so the door reads the name
#   and the value apart and keeps both. Only `console._lines` takes it out, by putting the whole
#   text through `credentials.redact_said` before it is cut. The break cuts the text unredacted
#   and leaves the door whole: the test still fails, which is what shows the door is no copy.
# * A value BESIDE its name on the one line of the description. The list carries a description as
#   a string of its own, which never goes near `_lines`: only the door takes it out. The break is
#   the one the row above makes, both of the door's removers together. In the skill's own text the
#   same line is still removed, by `_lines`, so this test is caught by the list alone.
#
# Neither planted value has a shape the remover knows a key by: one that had would be taken out by
# either mechanism wherever it stood, and each row would then be watching a redundant copy.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_CONSOLE_SKILLS = _where("test_safe_4_console_skills_guarantees.py")
GUARANTEE_FILES += (SAFE_4_CONSOLE_SKILLS,)

MUTATIONS += [
    Mutation(
        f"{SAFE_4_CONSOLE_SKILLS}::test_safe_4_a_credential_beneath_its_name_in_a_skills_text_reaches_neither"
        "_skills_document",
        "a skill's text is cut into its lines without the whole of it going through the remover first",
        r"a credential on the line beneath its name in a skill made on this machine reached /api/skill/",
        [(CONSOLE_PY, "    lines = _A_LINE_BREAK.split(credentials.redact_said(text))\n",
          "    lines = _A_LINE_BREAK.split(text)\n")]),
    Mutation(
        f"{SAFE_4_CONSOLE_SKILLS}::test_safe_4_a_credential_in_a_skills_description_reaches_neither_skills_document",
        "the console's one door out redacts nothing: not the whole document, and not each string as its "
        "control characters are made visible",
        r"a credential in the description of a skill made on this machine reached /api/skills",
        [(CONSOLE_PY, "    document = credentials.redact_all(document)\n", ""),
         (PROGRESS_PY, "    cleaned = credentials.redact(value)\n", "    cleaned = value\n")]),
]


# --- JUDGE-2 for a hidden script: never where a check can write -------------------------------------
#
# A hidden script is read whole out of the run's record before any check runs and fed to its
# interpreter on standard input (`judge._hidden_commands`, one place, used by `judge` and by merge's
# catch-up alike). The break puts back what Track P first shipped: the script copied into the checks'
# one writable place before they run, and run from there. Each test fails on its own assertion.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
HIDDEN_SCRIPT = _where("test_judge_2_hidden_script_guarantees.py")
GUARANTEE_FILES += (HIDDEN_SCRIPT,)

_THE_SCRIPT_BESIDE_THE_EXPORT = [
    (JUDGE_PY, "    return commands + [_fed(name, script) for name, script in scripts]\n",
     "    beside = the_working_area() / (record_dir.name + CHECKS) / delegate.HIDDEN_SCRIPTS\n"
     "    beside.mkdir(parents=True, exist_ok=True)\n"
     "    for name, script in scripts:\n"
     "        (beside / name).write_bytes(script)\n"
     "    return commands + [HiddenScript(name, ['/bin/sh', str(beside / name)], b'') for name, _ in scripts]\n")]

MUTATIONS += [
    Mutation(
        f"{HIDDEN_SCRIPT}::test_judge_2_a_link_a_check_plants_where_a_hidden_script_would_go_leads_nowhere",
        "the hidden script is copied into the checks' writable place and run from there",
        r"a file in the real repository was written through a link a check planted",
        _THE_SCRIPT_BESIDE_THE_EXPORT),
    Mutation(
        f"{HIDDEN_SCRIPT}::test_judge_2_a_check_cannot_rewrite_the_hidden_script_before_it_runs",
        "the hidden script is copied into the checks' writable place and run from there",
        r"a check rewrote the hidden script before it ran",
        _THE_SCRIPT_BESIDE_THE_EXPORT),
    Mutation(
        f"{HIDDEN_SCRIPT}::test_judge_2_a_check_cannot_read_the_hidden_script",
        "the hidden script is copied into the checks' writable place and run from there",
        r"a check read the hidden script",
        _THE_SCRIPT_BESIDE_THE_EXPORT),
]

# The hidden checks' own home (JUDGE-2, the founder, 2026-09-27): `judge.run_hidden_checks` is the ONE
# place hidden checks are run, by `judge` and by merge's catch-up alike, and on a sandboxed project it
# hands `_run_check` the directory each one's fresh home is made in. The break gives them the project
# checks' shared home again.
_SHARED_HOME = (JUDGE_PY,
                "    return [_run_check(command, export, say, fence, own_home_in=root) for command in hidden]",
                "    return [_run_check(command, export, say, fence) for command in hidden]")

# And what the fed interpreter reads before the script's first line (`delegate.how_a_script_is_fed`):
# each break drops the one flag that keeps it from reading a file an earlier check could write. Since
# the fresh home, a file planted in the checks' shared HOME is not in the hidden script's HOME either:
# a second copy of the same guard, so the zsh and usercustomize breaks take out both together.
_ZSH_READS_ITS_STARTUP_FILES = [
    (DELEGATE_PY, '        ours, then = (["-f"] if named == "zsh" else []), ["-c", _READ_WHOLE_THEN_RUN]\n',
     '        ours, then = [], ["-c", _READ_WHOLE_THEN_RUN]\n')]
_PYTHON_IS_NOT_ISOLATED = [
    (DELEGATE_PY, '        ours, then = ["-I"], ["-"]', '        ours, then = [], ["-"]')]

MUTATIONS += [
    Mutation(
        f"{HIDDEN_SCRIPT}::test_judge_2_a_zshenv_a_check_plants_in_the_checks_home_never_reads_the_script",
        "zsh is fed the script without -f, in the checks' shared HOME, so it sources the .zshenv there first",
        r"a \.zshenv a check planted ran before the hidden script",
        [*_ZSH_READS_ITS_STARTUP_FILES, _SHARED_HOME]),
    Mutation(
        f"{HIDDEN_SCRIPT}::test_judge_2_a_usercustomize_a_check_plants_in_the_checks_home_never_reads_the_script",
        "python is fed the script without -I, in the checks' shared HOME, so it loads usercustomize from the user site there",
        r"a usercustomize a check planted ran before the hidden script",
        [*_PYTHON_IS_NOT_ISOLATED, _SHARED_HOME]),
    Mutation(
        f"{HIDDEN_SCRIPT}::test_judge_2_a_module_in_the_judged_tree_never_shadows_one_the_script_imports",
        "python is fed the script without -I, so the judged tree is first on its path",
        r"a module in the judged tree was imported by the hidden script",
        _PYTHON_IS_NOT_ISOLATED),
]


# --- JUDGE-2: each hidden check in a fresh, empty home of its own ------------------------------------
#
# The founder, 2026-09-27. `judge.run_hidden_checks` is the one mechanism, called by `judge` and by
# merge's catch-up; on a SANDBOXED project `_run_check` makes the home, checks it is empty, lays its
# variables over the environment (`sandbox.a_home_at`) and takes it away, a tree left read-only
# included (`judge._take_away_a_home`). On an OPEN project a hidden check runs in the user's own home,
# as the project's checks do. The breaks: the shared home again; the home left behind; a read-only
# tree left behind; the project's checks given fresh homes too; the catch-up running its hidden
# checks itself; an open project's hidden checks given an empty home. File, rows and its place in
# GUARANTEE_FILES are one block, as the ones above are.
HIDDEN_HOME = _where("test_judge_2_hidden_home_guarantees.py")
GUARANTEE_FILES += (HIDDEN_HOME,)

_HOME_LEFT_BEHIND = (JUDGE_PY, "            if made:\n                _take_away_a_home(anchor, own)\n",
                     "            if made:\n                pass\n")
# A directory is made the owner's to read, write and enter before it is emptied: by its descriptor
# once open, and by name when it cannot even be opened. Both copies go together.
_READ_ONLY_LEFT_BEHIND = [
    (JUDGE_PY, "        if mode & stat.S_IRWXU != stat.S_IRWXU:\n            os.fchmod(inside, mode | stat.S_IRWXU)\n",
     "        pass\n"),
    (JUDGE_PY, "            os.chmod(name, stat.S_IMODE(mode) | stat.S_IRWXU, dir_fd=parent, follow_symlinks=False)\n",
     "            pass\n")]
_PROJECT_CHECKS_IN_FRESH_HOMES = [
    (JUDGE_PY, '"checks": [_run_check(command, export, say, fence) for command in seen.each(chosen.checks)],',
     '"checks": run_hidden_checks(seen.each(chosen.checks), export, say, fence),'),
    (MERGE_PY, '        "checks": [judge._run_check(command, export, say, fence) for command in seen.each(chosen.checks)],',
     '        "checks": judge.run_hidden_checks(seen.each(chosen.checks), export, say, fence),')]
_CATCH_UP_RUNS_ITS_OWN = (
    MERGE_PY, '        "hidden_checks": judge.run_hidden_checks(seen.each(hidden), export, say, fence),',
    '        "hidden_checks": [judge._run_check(command, export, say, fence) for command in seen.each(hidden)],')
_AN_OPEN_PROJECT_GIVEN_AN_EMPTY_HOME = (
    JUDGE_PY, "    root = None if fence is None or isinstance(fence, InAContainer) else fence.write_root\n",
    "    root = export.parent if fence is None else None if isinstance(fence, InAContainer) else fence.write_root\n")

MUTATIONS += [
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_a_hidden_checks_home_holds_nothing_a_project_check_left_on_a_sandboxed_project",
        "the hidden checks are given the project checks' shared home",
        r"the hidden check's HOME is the project checks' HOME",
        [_SHARED_HOME]),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_two_hidden_checks_get_two_homes_on_a_sandboxed_project",
        "the hidden checks are given the project checks' shared home",
        r"two hidden checks in one judgement were given the same home",
        [_SHARED_HOME]),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_a_hidden_check_judged_again_starts_empty_on_a_sandboxed_project",
        "the hidden checks are given the project checks' shared home",
        r"a file a hidden check wrote in an earlier judgement was in its home in the next",
        [_SHARED_HOME]),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_no_hidden_checks_home_is_left_after_the_judgement_on_a_sandboxed_project",
        "a hidden check's home is not taken away when it ends",
        r"a hidden check's home was left behind after the judgement",
        [_HOME_LEFT_BEHIND]),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_no_hidden_checks_home_is_left_after_the_judgement_on_a_sandboxed_project",
        "a hidden check's home is taken away without making a read-only tree in it writable first",
        r"a hidden check's home was left behind after the judgement",
        _READ_ONLY_LEFT_BEHIND),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_the_projects_checks_keep_the_home_they_share_on_a_sandboxed_project",
        "the project's own checks are each given a fresh home too",
        r"a project check no longer sees what an earlier project check wrote in its home",
        _PROJECT_CHECKS_IN_FRESH_HOMES),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_merges_catch_up_gives_its_hidden_checks_a_fresh_home_on_a_sandboxed_project",
        "the hidden checks are given the project checks' shared home",
        r"on the combined tree the hidden check was given the project checks' home",
        [_SHARED_HOME]),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_merges_catch_up_gives_its_hidden_checks_a_fresh_home_on_a_sandboxed_project",
        "merge's catch-up runs its hidden checks itself, not through the one function",
        r"on the combined tree the hidden check was given the project checks' home",
        [_CATCH_UP_RUNS_ITS_OWN]),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_on_an_open_project_a_hidden_check_runs_in_the_home_the_projects_checks_have",
        "an open project's hidden checks are given an empty home of their own",
        r"on an open project the hidden check was not given the home the project's checks have",
        [_AN_OPEN_PROJECT_GIVEN_AN_EMPTY_HOME]),
    Mutation(
        f"{HIDDEN_HOME}::test_judge_2_merges_catch_up_runs_its_hidden_checks_in_the_projects_checks_home_on_an_open_project",
        "an open project's hidden checks are given an empty home of their own",
        r"on an open project the catch-up's hidden check was not given the project checks' home",
        [_AN_OPEN_PROJECT_GIVEN_AN_EMPTY_HOME]),
]

# SAFE-1 and JUDGE-2 on an IMAGE project (the founder's 6 A of 2026-10-30; track J of the image round): each
# check, the project's own and the hidden ones, runs in a fresh container of the run's image, at `judge` and on
# the combined tree at merge's catch-up, and writes nowhere on the machine but the export; its home is the
# container's own. The breaks: judge, or the catch-up, not seeing an image run; the run's record not read; the
# hidden checks, or every check, started without the container; a home on the machine mounted into the
# container. File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_1_IMAGE_CHECKS = _where("test_safe_1_image_checks_guarantees.py")
GUARANTEE_FILES += (SAFE_1_IMAGE_CHECKS,)
_I = f"{SAFE_1_IMAGE_CHECKS}::test_"

_JUDGE_SEES_NO_IMAGE = (JUDGE_PY, "    in_an_image = checked_in_an_image(chosen, account)\n", "    in_an_image = False\n")
_THE_RECORD_NOT_READ = (
    JUDGE_PY, '    return chosen.containment == "image" or account.get("containment") == "image"\n',
    '    return chosen.containment == "image"\n')
_HIDDEN_CHECKS_ON_THE_MACHINE = (
    JUDGE_PY, "    return [_run_check(command, export, say, fence, own_home_in=root) for command in hidden]\n",
    "    return [_run_check(command, export, say, None if isinstance(fence, InAContainer) else fence, "
    "own_home_in=root) for command in hidden]\n")
_NO_CHECK_IN_A_CONTAINER = (JUDGE_PY, "    contained = fence if isinstance(fence, InAContainer) else None\n",
                            "    contained, fence = None, (None if isinstance(fence, InAContainer) else fence)\n")
_A_HOME_ON_THE_MACHINE = (JUDGE_PY, "                                 *image.check_arguments(export, contained.readable, "
                          "contained.laid_over),\n",
                          "                                 *image.check_arguments(export, contained.readable, "
                          "contained.laid_over), "
                          '"-v", f"{export.parent / \'home\'}:/home/delegate",\n')

MUTATIONS += [
    Mutation(
        f"{_I}safe_1_each_check_of_an_image_run_runs_in_a_container_of_its_image_and_not_on_the_machine",
        "judge does not see an image run: its checks run on the machine",
        r"a check of an image run did not run in a container of its image",
        [_JUDGE_SEES_NO_IMAGE]),
    Mutation(
        f"{_I}safe_1_each_check_of_an_image_run_runs_in_a_container_of_its_image_and_not_on_the_machine",
        "only the project file is read: a run launched in an image is checked on the machine",
        r"a check of an image run did not run in a container of its image",
        [_THE_RECORD_NOT_READ]),
    Mutation(
        f"{_I}safe_1_each_check_of_an_image_run_runs_in_a_container_of_its_image_and_not_on_the_machine",
        "the hidden checks are started without the container, on the machine",
        r"a check of an image run did not run in a container of its image",
        [_HIDDEN_CHECKS_ON_THE_MACHINE]),
    Mutation(
        f"{_I}safe_1_each_check_of_an_image_run_runs_in_a_container_of_its_image_and_not_on_the_machine",
        "the one way a check is run starts a container fence's check on the machine",
        r"a check of an image run did not run in a container of its image",
        [_NO_CHECK_IN_A_CONTAINER]),
    Mutation(
        f"{_I}safe_1_merges_catch_up_runs_the_combined_trees_checks_in_a_container_of_the_image",
        "merge's catch-up does not see an image run: the combined tree's checks run on the machine",
        r"the combined tree's checks did not run in a container of the image",
        [(MERGE_PY, "    in_an_image = judge.checked_in_an_image(chosen, account)\n", "    in_an_image = False\n")]),
    Mutation(
        f"{_I}safe_1_a_check_in_a_container_writes_nothing_on_the_machine_but_the_export",
        "a home on the machine is mounted into each check's container",
        r"a check in a container wrote on the machine outside the export",
        [_A_HOME_ON_THE_MACHINE]),
    Mutation(
        f"{_I}safe_1_a_check_in_a_container_writes_nothing_on_the_machine_but_the_export",
        "judge does not see an image run: its checks run on the machine",
        r"a check in a container wrote on the machine outside the export",
        [_JUDGE_SEES_NO_IMAGE]),
    Mutation(
        f"{_I}judge_2_a_hidden_check_of_an_image_run_starts_in_a_fresh_home_of_its_own",
        "a home on the machine is mounted into each check's container, the same one for every check",
        r"a hidden check's home in a container held what an earlier check left",
        [_A_HOME_ON_THE_MACHINE]),
    Mutation(
        f"{_I}judge_2_a_hidden_check_of_an_image_run_starts_in_a_fresh_home_of_its_own",
        "the hidden checks are started without the container, in the user's own home",
        r"a hidden check's home in a container held what an earlier check left",
        [_HIDDEN_CHECKS_ON_THE_MACHINE]),
    # The founder's "A: same masks" of 2026-11-15 (ROU-213, F4): a check's container reads as empty each place the run's
    # own container had masked or covered with a copy, where a `readable` path carries it.
    Mutation(
        f"{_I}safe_1_a_checks_container_reads_as_empty_what_the_delegates_had_masked_or_copied",
        "a check's container is given no masks: the readable folders carry the user's own files in as they are",
        r"a check's container can read .* which the delegate's had masked or copied",
        [("src/routemark/image.py", "    emptied = [place for place in dict.fromkeys(laid_over)\n",
          "    emptied = [place for place in dict.fromkeys(())\n")]),
    Mutation(
        f"{_I}safe_1_a_settings_file_listed_as_readable_has_one_mount_in_a_checks_container_the_empty_one",
        "a check's container is given no masks: a settings file listed as readable goes in as the user's own file",
        r"a check's container can read .* which the delegate's had masked or copied",
        [("src/routemark/image.py", "    emptied = [place for place in dict.fromkeys(laid_over)\n",
          "    emptied = [place for place in dict.fromkeys(())\n")]),
    Mutation(
        f"{_I}safe_1_merges_catch_up_checks_read_as_empty_what_the_delegates_container_had_masked",
        "the run's fence is never read back for its checks: the combined tree's checks are given no masks",
        r"a check's container can read .* which the delegate's had masked or copied",
        [(JUDGE_PY, "                        laid_over=_what_the_run_laid_over(account) if account is not None else ())\n",
          "                        laid_over=())\n")]),
]

# SAFE-4 at the second place a stop is put into words (the one-command round, 2026-09-30): a stop
# met while `delegate` or `wait` judges is printed from `_judged_here`, not from `main`. Codex's
# round on the build bypassed the remover there alone and every test still passed. The break is
# that bypass: the words as `_as_said` would spell them, without the remover. File, row and its
# place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_JUDGING_STOP = _where("test_safe_4_judging_stop_guarantees.py")
GUARANTEE_FILES += (SAFE_4_JUDGING_STOP,)

MUTATIONS += [
    Mutation(
        f"{SAFE_4_JUDGING_STOP}::test_safe_4_a_stop_met_while_judging_names_the_project_through_the_remover",
        "a stop met while judging is printed as typed, not through the remover",
        r"the judging's stop said the project's directory as typed, not through the remover",
        [(CLI_PY, '        print(_as_said(stop, lambda _without: f"`routemark judge --run {run_id}`"), file=sys.stderr, '
                  "flush=True)\n        return None",
          '        print((f"Routemark stopped ({stop.requirement}): {stop.message}\\n{stop.next_action}"'
          '\n               if isinstance(stop, Refusal) else f"{stop.message}\\n{stop.next_action}"),'
          "\n              file=sys.stderr, flush=True)\n        return None")]),
]

# SAFE-4 for the command a stop prints again (the overnight of 2026-10-03, track X): "run the same
# command again" is the command line as typed, put into words in `_as_said` where it never was before.
# Two removers stand between a key typed into a flag and the terminal: the one that decides how the
# line is shown (`_the_command_again`), and `_as_said`'s own. Either alone holds the guarantee, so the
# break takes out both together, which is the mechanism as it actually is.
SAFE_4_TYPED_COMMAND = _where("test_safe_4_typed_command_guarantees.py")
GUARANTEE_FILES += (SAFE_4_TYPED_COMMAND,)

MUTATIONS += [
    Mutation(
        f"{SAFE_4_TYPED_COMMAND}::test_safe_4_the_command_a_stop_prints_again_goes_through_the_remover",
        "the command printed again is the command line as typed, not through the remover",
        r"the command printed again said what was typed, not through the remover",
        [(CLI_PY, '        as_said = credentials.redact(shlex.join(["routemark", *(credentials.redact(word) for word in '
                  'words)]))',
          '        as_said = shlex.join(["routemark", *words])'),
         (CLI_PY, '    return credentials.redact(f"{stop.message}\\n{stop.next_action}")',
          '    return f"{stop.message}\\n{stop.next_action}"')]),
]

# SAFE-4 where a bounded wait says what a delegate asked (the usability round, 2026-10-05, U4): a
# wait that returns says each question not yet answered, through `progress.question_said`. Three
# removers stand between a key in the delegate's question file and the terminal: the read of the ask
# folder (`asks._read`), the quoting of a delegate's words (`progress._quoted`) and the one door every
# string from a record goes through (`progress._as_data`). Any one alone holds the guarantee (taking
# out the read's alone was run and the test passed), so the break takes out all three together.
# The end of a run is a second place (the fix pass of 0.1.0b25): `delegate` and `wait` say each
# question nobody answered when the run has ended (`waiting.ended_said`), read off the run's record,
# which was written through the same read of the folder. The same three stand in the way and are
# taken out together; the test's value has nothing in it for a quote to escape, so it comes out
# bare, and the row is caught only when BOTH commands printed it.
# A run STOPPED BY HAND is a third place (the round after the MacBook trial of 0.1.0b25, the
# founder's U2 of 2026-10-09): `wait` has words of its own for one (`cli._the_stop_by_hand_said`),
# which never went through `waiting.ended_said`, and now says each question nobody answered after
# them (`waiting.unanswered_said`, read off the run's record). The same three removers stand in the
# way and are taken out together, and the value comes out bare for the same reason; the row's
# `expect` is that assertion's own failure, so a failure on the witness (the question never said
# there at all) is not read as caught.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SAFE_4_WAIT_QUESTION = _where("test_safe_4_wait_question_guarantees.py")
GUARANTEE_FILES += (SAFE_4_WAIT_QUESTION,)
ASKS_PY = "src/routemark/asks.py"

MUTATIONS += [
    Mutation(
        f"{SAFE_4_WAIT_QUESTION}::test_safe_4_a_credential_in_a_question_is_not_said_whole_by_a_bounded_wait",
        "a delegate's question is read, quoted and said as data with no remover on the way",
        r"a credential in a delegate's question came out of a bounded wait whole",
        [(ASKS_PY, '    text = credentials.redact(held.decode("utf-8", errors="replace"))',
          '    text = held.decode("utf-8", errors="replace")'),
         (PROGRESS_PY, "    text = credentials.redact(str(value))\n", "    text = str(value)\n"),
         (PROGRESS_PY, "    cleaned = credentials.redact(value)\n", "    cleaned = value\n")]),
    Mutation(
        f"{SAFE_4_WAIT_QUESTION}::test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_when_"
        "its_run_has_ended",
        "a question nobody answered is kept, quoted and said at the end of its run with no remover on the way",
        r"came out whole at the end of its run, from: \['delegate', 'wait'\]",
        [(ASKS_PY, '    text = credentials.redact(held.decode("utf-8", errors="replace"))',
          '    text = held.decode("utf-8", errors="replace")'),
         (PROGRESS_PY, "    text = credentials.redact(str(value))\n", "    text = str(value)\n"),
         (PROGRESS_PY, "    cleaned = credentials.redact(value)\n", "    cleaned = value\n")]),
    Mutation(
        f"{SAFE_4_WAIT_QUESTION}::test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_by_a_"
        "wait_on_a_run_stopped_by_hand",
        "a question nobody answered is kept, quoted and said by a wait on a run stopped by hand with no remover on "
        "the way",
        r"AssertionError: a credential in a delegate's question came out whole from a wait on its run, stopped by hand",
        [(ASKS_PY, '    text = credentials.redact(held.decode("utf-8", errors="replace"))',
          '    text = held.decode("utf-8", errors="replace")'),
         (PROGRESS_PY, "    text = credentials.redact(str(value))\n", "    text = str(value)\n"),
         (PROGRESS_PY, "    cleaned = credentials.redact(value)\n", "    cleaned = value\n")]),
]

# `delegate`'s OWN closing words after a stop by hand, and after a hold at its budget, are a fifth
# place (the parked row of 2026-10-09, closed in the speed round of 2026-10-14, the founder's 4 B):
# `delegate._what_a_stop_by_hand_says` and `delegate._what_a_hold_says` now carry each question
# nobody answered (`delegate._what_it_asked_that_nobody_answered`, through `waiting.unanswered_said`,
# read off the run's record), and those words leave through `cli._as_said`, whose own remover is a
# FOURTH on this way (with the three alone taken out, both rows were run and both tests passed:
# `_as_said` held the guarantee by itself, as the SAFE_4_TYPED_COMMAND row found of its place). The
# four are taken out together, and the value comes out bare for the same reason as above; each
# row's `expect` is its own assertion's failure, so a failure on the witness (the question never
# said there at all) is not read as caught. One row for each of the two places, as above.
SAFE_4_DELEGATE_STOP_QUESTION = _where("test_safe_4_delegate_stop_question_guarantees.py")
GUARANTEE_FILES += (SAFE_4_DELEGATE_STOP_QUESTION,)
_NO_REMOVER_ON_A_DELEGATES_OWN_STOP = [
    (ASKS_PY, '    text = credentials.redact(held.decode("utf-8", errors="replace"))',
     '    text = held.decode("utf-8", errors="replace")'),
    (PROGRESS_PY, "    text = credentials.redact(str(value))\n", "    text = str(value)\n"),
    (PROGRESS_PY, "    cleaned = credentials.redact(value)\n", "    cleaned = value\n"),
    (CLI_PY, '    return credentials.redact(f"{stop.message}\\n{stop.next_action}")',
     '    return f"{stop.message}\\n{stop.next_action}"'),
]

MUTATIONS += [
    Mutation(
        f"{SAFE_4_DELEGATE_STOP_QUESTION}::test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_"
        "by_delegate_after_a_stop_by_hand",
        "a question nobody answered is kept, quoted and said by `delegate`'s own words after a stop by hand with no "
        "remover on the way",
        r"AssertionError: a credential in a delegate's question came out whole from `delegate`'s own words after a "
        r"stop by hand",
        _NO_REMOVER_ON_A_DELEGATES_OWN_STOP),
    Mutation(
        f"{SAFE_4_DELEGATE_STOP_QUESTION}::test_safe_4_a_credential_in_a_question_nobody_answered_is_not_said_whole_"
        "by_delegate_after_a_hold",
        "a question nobody answered is kept, quoted and said by `delegate`'s own words after a hold with no remover "
        "on the way",
        r"AssertionError: a credential in a delegate's question came out whole from `delegate`'s own words after a "
        r"hold",
        _NO_REMOVER_ON_A_DELEGATES_OWN_STOP),
]

# DELEG-8 as the founder answered it on 2026-10-07: a fresh copy starts with the judged result's
# files, which Routemark writes into it itself (`copy.lay_over`). The copy is made from a commit of
# the user's, where a path can be a link that the result has as a directory or a file, so the writer
# must never reach through what stood there. Two things hold that for a DIRECTORY, either alone: a
# link is not read as the directory the result has (so it is taken away), and a directory is opened
# without following a link. Two hold it for a FILE, either alone: what stands at a name is taken
# away first, and a file is only ever created. Each row takes out both of its pair together, which
# is the mechanism as it actually is. With one of a pair alone nothing outside the copy changes
# (each run on 2026-10-07): the test passes, or fails only on its LATER assertion, that the copy
# holds the result, because the writer stopped and the attempt went ahead in a copy without it.
# So each `expect` is the assertion's own failure, not its words: pytest prints the test's source
# above a failure, and the words alone are in that too.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
FRESH_COPY = _where("test_deleg_8_fresh_copy_guarantees.py")
GUARANTEE_FILES += (FRESH_COPY,)
_OUTSIDE_THE_COPY_CHANGED = r"AssertionError: something outside the copy was changed while the result was laid over it"

MUTATIONS += [
    Mutation(
        f"{FRESH_COPY}::test_deleg_8_laying_the_result_over_never_reaches_through_a_link_that_stood_where"
        "_a_directory_goes",
        "a link standing where the result has a directory is read as that directory and opened through",
        _OUTSIDE_THE_COPY_CHANGED,
        [(COPY_PY, "    return stat.S_ISDIR(os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode)",
          "    return stat.S_ISDIR(os.stat(name, dir_fd=parent).st_mode)"),
         (COPY_PY, "    descriptor = os.open(name, _NO_LINK, dir_fd=parent)",
          "    descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY, dir_fd=parent)")]),
    Mutation(
        f"{FRESH_COPY}::test_deleg_8_laying_the_result_over_never_writes_through_a_link_that_stood_where"
        "_a_file_goes",
        "what stands at a name is left there, and a file of the result is written over it in place",
        _OUTSIDE_THE_COPY_CHANGED,
        [(COPY_PY, "            _take_away(directory, name)\n", "            pass\n"),
         (COPY_PY, "        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,\n",
          "        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC,\n")]),
]

# --- DELEG-8: a new session on a continuation, as asked (the founder's A of 2026-10-13) ------------
#
# `delegate --after RUN --new-session` takes the chain's copy over as a resumed attempt does, and
# hands the harness NO session, so it makes a new one there. The break hands the last attempt's
# session back all the same: the harness then goes on in that session, no new one is made, and the
# test fails on its own assertion before anything about the real repository is asked.
NEW_SESSION = _where("test_deleg_8_new_session_guarantees.py")
GUARANTEE_FILES += (NEW_SESSION,)

MUTATIONS += [
    Mutation(
        f"{NEW_SESSION}::test_deleg_8_a_new_session_on_purpose_works_in_the_chains_copy_and_never_writes_to"
        "_the_real_repository",
        "a continuation asked for a new session hands the harness the last attempt's session anyway",
        r"AssertionError: the harness was handed the last attempt's session in place of a new one",
        [(DELEGATE_PY, '                    None if new_session else earlier["session"].strip(), earlier, chain, '
                       'fenced_in,\n',
          '                    earlier["session"].strip(), earlier, chain, fenced_in,\n')]),
]

# --- TEAM-1: the summary carries the listed facts and nothing else ---------------------------------
#
# The summary is the one document of facts that may leave a machine. Two mechanisms hold it, each
# with a row of its own. The set of keys `summary.document` builds, and the one condition under
# which a task's text is among them: the project's own file says so (the founder's 3 A, 2026-10-08).
# The first break lifts that condition, so every task carries its text, and the test fails on its
# own assertion of the per-task keys before anything about the text is asked. The second takes the
# whole document's pass through the remover out: a credential planted in a provider's name, a fact
# the summary carries, then leaves in the command's output bare. The console's own door redacts
# again, which is why the test reads the command's output first: the row is not watching a copy.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
SUMMARY = _where("test_team_1_summary_guarantees.py")
GUARANTEE_FILES += (SUMMARY,)
SUMMARY_PY = "src/routemark/summary.py"

MUTATIONS += [
    Mutation(
        f"{SUMMARY}::test_team_1_the_summary_carries_the_listed_facts_and_nothing_else",
        "the task text goes into the summary whether or not the project's own file opted in",
        r"a task carries keys the summary must not: \['task'\]",
        [(SUMMARY_PY, '    if opted_in:\n        contract = first.get("contract")\n',
          '    if True:\n        contract = first.get("contract")\n')]),
    Mutation(
        f"{SUMMARY}::test_team_1_the_summary_carries_the_listed_facts_and_nothing_else",
        "the summary leaves `summary.document` without the whole of it going through the remover",
        r"something the row forbids left the machine in the command's output",
        [(SUMMARY_PY, "    return credentials.redact_all({\n", "    return ({\n")]),
    Mutation(
        f"{SUMMARY}::test_team_1_the_summary_carries_the_listed_facts_and_nothing_else",
        "the baseline's own sentences (`notes`) go into the summary beside its figures",
        r"the summary's baseline carries keys it must not: \['notes'\]",
        [(SUMMARY_PY,
          '        "baseline": _baseline_sent(baseline),\n',
          '        "baseline": {**_baseline_sent(baseline), "notes": baseline.get("notes")},\n')]),
    # Format 6 (the loop round, 2026-10-21): the loop's means `measure.headline_of` gives beside the headline
    # stay on the machine; the summary sends the headline as format 5 sent it, and the tasks' own counts
    # carry the loop (`controller_usage`'s `loop`, `remainder`, `rebuilt`, pinned by the founder's edit).
    Mutation(
        f"{SUMMARY}::test_team_1_the_summary_carries_the_listed_facts_and_nothing_else",
        "the headline leaves with the loop's means on it, keys format 6 does not send",
        r"the summary's headline carries keys it must not: \['kept_before_the_rule', 'loop_per_task', "
        r"'paused_per_task', 'paused_tasks', 'rebuilt_per_task', 'rebuilt_tasks', 'remainder_per_task', 'without_loop'\]",
        [(SUMMARY_PY,
          '        "headline": _headline_sent(headline),\n',
          '        "headline": headline,\n')]),
]

# --- TEAM-1: what is sent to an organisation, and the machine's id ---------------------------------
#
# `summary --json --org NAME` is the whole machine's document narrowed to one organisation's
# projects, "with every total counted again over those projects alone". The first test's own
# assertion is that the document is the same before any other project is on the machine and after,
# and that no word planted on another project is in it. Each total is counted in a place of its own
# in `summary.document`, so each has a row: which tasks are kept, the list of projects, the records
# the failures and the reviewers are counted over, direct work, the headline, the baseline, what was
# left out, the record that cannot be read, and the two kinds of note that are counted over projects.
# The second test holds that a task's row is the machine's own: the Controller's figure is worked
# out over every record first. The third and fourth hold the machine's id (`state.machine_id`).
# "An id that is there is never made again" is held twice, by reading before making and by the
# exclusive link that gives the file its name, and "an unwritable home stops nothing" twice too, by
# the catch around the making and the one around the reading: each of those rows breaks both copies
# together, because either alone still holds the guarantee and its row would never fail.
#
# The fix pass of 2026-10-10 (Codex's finding: two different names became one). "Two values shaped
# like a credential are never one name" is held twice as well: such a value is not a plain word at
# all (`project.a_plain_word`), and a name is compared as it was written, never through the remover.
# Each of the two tests has a row for the first alone, which it catches on what only that part
# holds (the line names nothing even when the same value is asked for; a project is not named by
# it), and a row that breaks both together, which is the defect as it was: the name goes through
# the remover again, where every such value is one placeholder.
#
# "Nothing but the project's own file can name one" has a row of its own since the same pass: the
# other projects' records in the first test SAY they are of the organisation asked for, their files
# say otherwise, and the break trusts the record while the folder is there.
#
# And the number a shared last folder carries ("app 2"), with the note about it, is worked out over
# the organisation's own projects alone: `_projects` is handed the tasks the document holds and
# nothing else, so the list, the names and the notes over names are one mechanism. The first test
# catches it handed every task (another project is in the list); the test of a folder of the same
# name catches the old reading, the list over the tasks kept and the names over the whole machine.
#
# The second fix pass of 2026-10-10 (the founder's yes): a document for a name no project on the
# machine names makes no id. One mechanism, the second half of the one condition the id is made
# under in `summary.document`; its row puts back the reading as it was built, an id for any name.
# And a third kind of note is counted over projects, the one on an `org` or `name` line below
# `[checks]`: the project of no organisation in the first test has such a line, naming the
# organisation asked for, and the row makes that note speak of every project on the machine.
ORG = _where("test_team_1_org_guarantees.py")
GUARANTEE_FILES += (ORG,)
STATE_PY = "src/routemark/state.py"
PROJECT_PY = "src/routemark/project.py"
_NOT_ONE_NAME = (f"{ORG}::test_team_1_an_org_line_shaped_like_a_credential_names_no_organisation_whatever_"
                 "is_asked_for")
_NOT_ONE_PROJECT = f"{ORG}::test_team_1_two_names_shaped_like_credentials_are_not_one_project"
_A_KEY_IS_A_PLAIN_WORD = (PROJECT_PY, "    return credentials.redact(value) == value\n", "    return True\n")
_NOTHING_OF_ANOTHER = f"{ORG}::test_team_1_the_document_for_an_organisation_holds_nothing_of_any_other_project"
_ANOTHERS_WORD = r"something of another project is in the document for northwind"
_ANOTHERS_COUNT = r"a total or a note in the document for an organisation counts another project"
_THE_ID = f"{ORG}::test_team_1_the_machines_id_is_made_once_by_a_document_for_an_organisation_and_by_nothing_else"
_UNWRITABLE = (f"{ORG}::test_team_1_where_the_home_cannot_be_written_the_document_says_there_is_no_id_"
               "and_nothing_stops")
_NO_ID_FOR_NO_PROJECT = f"{ORG}::test_team_1_a_document_for_a_name_no_project_names_makes_no_id"
# The one line that says when the id is made for a document: by one for an organisation, and only
# where that document holds something. Each half has a row of its own, on the same line.
_THE_ID_IS_MADE_WHERE = "    machine, why_not = state.machine_id(make=org is not None and has_project)\n"
# Every task on the machine, as a row with its run and its project, spelt where `summary.document` no
# longer holds the list itself: since the fix pass of M6 (2026-10-13) the records are read and narrowed
# in `summary._what_it_holds`, and `document` is handed the tasks it keeps. Three rows below break a
# note by having it speak of every task again, and build the list from what `document` does hold.
_EVERY_TASK_ON_THE_MACHINE = ('[{"run": tip, "project": chain["account"].get("project")} '
                              "for tip, chain in by_tip.items()]")

MUTATIONS += [
    Mutation(
        _NOTHING_OF_ANOTHER,
        "every task on the machine is kept, whichever organisation its project names",
        _ANOTHERS_WORD,
        [(SUMMARY_PY, "        return org is None or answer.org == org\n", "        return True\n")]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "what a task recorded of its organisation is trusted over its project's own file while the folder "
        "is there",
        _ANOTHERS_WORD,
        [(PROJECT_PY, "        if stands is not None:\n            return stands.org_and_name\n",
          "        if stands is not None and RECORDED_ORG not in held:\n            return stands.org_and_name\n")]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "the list of projects is counted over every task on the machine, not the tasks kept",
        _ANOTHERS_WORD,
        [(SUMMARY_PY, "    named, projects, numbered = _projects(rows_kept, given, among)\n",
          "    named, projects, numbered = _projects(rows, given)\n")]),
    Mutation(
        f"{ORG}::test_team_1_a_project_of_no_organisation_in_a_folder_of_the_same_name_changes_nothing_in_"
        "the_document",
        "the number on a shared last folder, and the note about it, are worked out over every project on "
        "the machine, and only the list over the organisation's",
        r"renamed a project in an organisation's document",
        [(SUMMARY_PY, "    named, projects, numbered = _projects(rows_kept, given, among)\n",
          "    named, _, numbered = _projects(rows, given)\n"
          "    projects = _projects(rows_kept, given, among)[1]\n")]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "the failures and the reviewers are counted over every record on the machine",
        _ANOTHERS_WORD,
        [(SUMMARY_PY,
          "        delegation = {run_id: account for run_id, account in delegation.items() if run_id in its_runs}\n",
          "        delegation = dict(delegation)\n")]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "direct work is counted over every project's, whichever organisation it names",
        _ANOTHERS_COUNT,
        [(SUMMARY_PY, "                  if holds(project.org_and_name(account, as_it_stands))}\n",
          "                  if True}\n")]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "the headline stays the whole machine's in a document for an organisation",
        _ANOTHERS_COUNT,
        [(SUMMARY_PY,
          '        headline = measure.headline_of([row for row in usage["tasks"] if row.get("run") in its_runs])\n',
          '        headline = usage["headline"]\n')]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "the baseline stays the whole machine's in a document for an organisation",
        _ANOTHERS_COUNT,
        [(SUMMARY_PY,
          '        baseline = measure.baseline_of([row for row in usage["direct"] if row.get("run") in direct])\n',
          '        baseline = usage["baseline"]\n')]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "what was left out is counted over every task on the machine",
        _ANOTHERS_COUNT,
        [(SUMMARY_PY, '        "left_out": report._left_out(chains, unreadable),\n',
          '        "left_out": report._left_out(list(by_tip.values()), unreadable),\n')]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "a record that cannot be read is counted in a document for an organisation",
        _ANOTHERS_COUNT,
        [(SUMMARY_PY, "        unreadable = None  # a record that cannot be read is of no project that can be known: "
                      "not counted\n", "        unreadable = unreadable\n")]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "the note on a line that is not a plain word speaks of every project on the machine",
        _ANOTHERS_WORD,
        [(SUMMARY_PY,
          "        of = sorted({name for run, name in named.items() if run in kept and line in given[run].not_plain_words})\n",
          f"        of = sorted({{name for run, name in _projects({_EVERY_TASK_ON_THE_MACHINE}, given)[0].items()\n"
          "                     if line in given[run].not_plain_words})\n")]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "the note on an org or name line below [checks] speaks of every project on the machine",
        _ANOTHERS_WORD,
        [(SUMMARY_PY,
          '    below = sorted({named[row["run"]] for row in rows_kept if row["run"] in named\n',
          f"    everyone = {_EVERY_TASK_ON_THE_MACHINE}\n"
          "    everyones = _projects(everyone, given)[0]\n"
          '    below = sorted({everyones[row["run"]] for row in everyone if row["run"] in everyones\n')]),
    Mutation(
        _NOTHING_OF_ANOTHER,
        "the note on task text counts every project on the machine that opted in",
        _ANOTHERS_COUNT,
        [(SUMMARY_PY,
          '             for path in sorted({row["project"] for row in rows_kept if isinstance(row.get("project"), str)})}\n',
          f'             for path in sorted({{row["project"] for row in {_EVERY_TASK_ON_THE_MACHINE} '
          'if isinstance(row.get("project"), str)})}\n')]),
    Mutation(
        f"{ORG}::test_team_1_a_tasks_row_is_the_same_in_the_organisations_document_as_in_the_whole_machines",
        "the Controller's own figure for a task is worked out over the organisation's records alone",
        r"a task's row in the document for an organisation is not its row in the whole machine's",
        [(SUMMARY_PY, "    usage = measure.claude_usage(everything)\n",
          "    usage = measure.claude_usage({run_id: account for run_id, account in everything.items()\n"
          "                                  if org is None or project.org_and_name(account).org == org})\n")]),
    Mutation(
        _NOT_ONE_NAME,
        "an organisation's name is compared through the remover again, the typed one and the file's, and a "
        "value the remover would change is read as a plain word",
        r"is in the document asked for under another",
        [_A_KEY_IS_A_PLAIN_WORD,
         (SUMMARY_PY, "        return org is None or answer.org == org\n",
          "        return org is None or (answer.org is not None\n"
          "                               and credentials.redact(answer.org) == credentials.redact(org))\n")]),
    Mutation(
        _NOT_ONE_NAME,
        "an org line whose value the remover would change is read as a plain word",
        r"an org line shaped like a credential named an organisation",
        [_A_KEY_IS_A_PLAIN_WORD]),
    Mutation(
        _NOT_ONE_PROJECT,
        "a project's name goes through the remover before projects are told apart, and a value the remover "
        "would change is read as a plain word",
        r"two different values shaped like a credential are one project",
        [_A_KEY_IS_A_PLAIN_WORD,
         (SUMMARY_PY, '        name = given[row["run"]].name\n',
          '        name = given[row["run"]].name and credentials.redact(given[row["run"]].name)\n')]),
    Mutation(
        _NOT_ONE_PROJECT,
        "a name line whose value the remover would change is read as a plain word",
        r"a name shaped like a credential stands as a project's name",
        [_A_KEY_IS_A_PLAIN_WORD]),
    Mutation(
        _THE_ID,
        "the whole machine's document, and so the console, makes the machine's id too",
        r"the whole machine's document made the machine's id",
        [(SUMMARY_PY, _THE_ID_IS_MADE_WHERE,
          "    machine, why_not = state.machine_id(make=not holds_nothing(tasks, direct_work))\n")]),
    Mutation(
        _NO_ID_FOR_NO_PROJECT,
        "a document for an organisation makes the machine's id whether or not it holds anything, so a name "
        "no project names makes one",
        r"a document for a name no project names \('southwind'\) made the machine's id",
        [(SUMMARY_PY, _THE_ID_IS_MADE_WHERE,
          "    machine, why_not = state.machine_id(make=org is not None)\n")]),
    Mutation(
        _THE_ID,
        "an id that is there is made again: nothing is read before one is made, and the new one takes "
        "the old one's name",
        r"the machine's id is not the same on every run",
        [(STATE_PY, "        found = _the_id_in(held)\n        if found is None and make:\n",
          "        found = None\n        if found is None and make:\n"),
         (STATE_PY, "            os.link(writing, MACHINE_ID, src_dir_fd=held, dst_dir_fd=held)\n",
          "            os.replace(writing, MACHINE_ID, src_dir_fd=held, dst_dir_fd=held)\n")]),
    Mutation(
        _UNWRITABLE,
        "what the operating system says when the id cannot be made is caught nowhere",
        r"a home that cannot be written stopped the document for an organisation",
        [(STATE_PY, "            except OSError as error:\n                return None, (NOT_MADE,",
          "            except ZeroDivisionError as error:\n                return None, (NOT_MADE,"),
         (STATE_PY, "    except (OSError, ValueError):\n        return None, (NOT_READ, None)\n    finally:\n",
          "    except ValueError:\n        return None, (NOT_READ, None)\n    finally:\n")]),
    Mutation(
        _UNWRITABLE,
        "the document says nothing where the machine has no id to give",
        r"the document does not say that the machine has no id",
        [(SUMMARY_PY, "        notes.append(_NO_ID[why_not[0]].format(said=why_not[1], file=state.MACHINE_ID))\n",
          "        pass\n")]),
]

# Tests in tests/guarantees/ with no mechanism to take out, and why. A guarantee
# test belongs here only when there is nothing to remove -- not when a mutation
# is merely awkward to write.
# DELEG-11, the hold (the round of 2026-10-09). Two mechanisms, each with its own row. The first is
# the comparison itself, in `delegate._Hold.kept`: the adapter's cumulative figure against the
# budget. Broken into a tautology, nothing is ever past the budget, the harness runs to its end and
# the test fails on its own first assertion, "the run was not held". The second is SAFE-4 at the
# NEW place a stop is put into words: `main`'s own clause for `errors.Held`, which prints through
# `_as_said`. Two removers stand between the project's directory and the terminal, as for the
# typed command above: `_as_said`'s own, and the one `progress.budget_command` runs over the
# project when it fills the "approve more" command in. Either alone holds the guarantee (the
# first run of this row survived on the second), so the break takes out both together, which is
# the mechanism as it actually is: the words as `_as_said` would spell them, without the remover,
# and the command with the directory as typed. File, rows and its place in GUARANTEE_FILES are one
# block, as the ones above are.
DELEG_11 = _where("test_deleg_11_hold_guarantees.py")
GUARANTEE_FILES += (DELEG_11,)

MUTATIONS += [
    Mutation(
        f"{DELEG_11}::test_deleg_11_a_run_past_its_budget_is_held_at_the_first_step_past_it_and_everything_is_kept",
        "the adapter's cumulative figure is never read as past the budget, so nothing holds",
        r"the run was not held",
        [(DELEGATE_PY,
          "        if spent is None or spent <= self.budget or self.stopped:\n            return\n",
          "        if spent is None or spent <= self.budget or spent > self.budget or self.stopped:\n"
          "            return\n")]),
    Mutation(
        f"{DELEG_11}::test_safe_4_the_holds_words_name_the_project_through_the_remover",
        "the hold's words are printed as spelt, not through the remover",
        r"the hold's words said the project's directory as typed, not through the remover",
        [(CLI_PY,
          "        print(_as_said(held, _the_command_again(typed)), file=sys.stderr)\n        return EXIT_STILL_RUNNING\n",
          '        print(f"{held.message}\\n{held.next_action}", file=sys.stderr)\n        return EXIT_STILL_RUNNING\n'),
         (PROGRESS_PY,
          "    where = shells.quote(credentials.redact(project)) if known else '\"$PROJECT_FOLDER\"'",
          "    where = shells.quote(project) if known else '\"$PROJECT_FOLDER\"'")]),
]

# MERGE-2 and JUDGE-4 as the founder reworded them on 2026-10-08: a check that did not pass on the
# judged result is accepted on the merge, with a reason, and until each one is nothing merges. The
# condition is ONE place, the checks' part of `merge._the_review_must_allow_this`, which is asked
# after the review's part whether the review passed or was waived; nothing else stops a merge over a
# check on a branch that has not moved (`merge._the_accepted_checks` only says no to an acceptance
# that is not one, and `cli._with_the_merge_again` only adds words to a stop already made), so there
# is no second copy to take out with it. Each test gets the mechanism that is its own: the part
# asked at all; the waiver not covering it; a check with no exit code counted; a hidden check
# counted; each failed check needing its OWN acceptance; each one kept on the record; and, after a
# move, the judged tree's checks NOT asked. File, rows and its place in GUARANTEE_FILES are one
# block, as the ones above are.
FAILED_CHECK = _where("test_merge_2_failed_check_guarantees.py")
GUARANTEE_FILES += (FAILED_CHECK,)
_WHICH_CHECKS_ARE_ASKED = "    did_not_pass = [] if accepted_checks is None else the_checks_that_did_not_pass(judgement)\n"

MUTATIONS += [
    Mutation(
        f"{FAILED_CHECK}::test_merge_2_a_passed_review_does_not_merge_past_a_check_that_did_not_pass",
        "the checks of the judged result are never asked about, so a passed review is all a merge needs",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY, _WHICH_CHECKS_ARE_ASKED, "    did_not_pass = []\n")]),
    Mutation(
        f"{FAILED_CHECK}::test_merge_2_the_users_waiver_of_the_review_does_not_cover_a_check_that_did_not_pass",
        "a waiver skips the checks' part of the stop as well as the review's",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY, _WHICH_CHECKS_ARE_ASKED,
          "    did_not_pass = ([] if accepted_checks is None or waiver is not None\n"
          "                    else the_checks_that_did_not_pass(judgement))\n")]),
    Mutation(
        f"{FAILED_CHECK}::test_merge_2_a_check_that_could_not_run_at_all_is_not_merged_past_either",
        "a check with no exit code is taken for one that passed",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY,
          '            if not (isinstance(check, dict) and type(check.get("exit_code")) is int '
          'and check["exit_code"] == 0)]',
          '            if not (isinstance(check, dict) and check.get("exit_code") in (0, None))]')]),
    Mutation(
        f"{FAILED_CHECK}::test_merge_2_a_hidden_check_that_did_not_pass_counts_the_same_as_the_projects_own",
        "only the project's own checks are counted, never the hidden ones",
        r'refused\(done\) == "MERGE-2"',
        [(MERGE_PY,
          '    return list(judgement.get("checks") or []) + list(judgement.get("hidden_checks") or [])',
          '    return list(judgement.get("checks") or [])')]),
    Mutation(
        f"{FAILED_CHECK}::test_judge_4_every_check_that_did_not_pass_accepted_with_a_reason_merges_and_the_run"
        "_keeps_each",
        "one check accepted is taken for every check accepted",
        r'refused\(turned_down\) == "MERGE-2"',
        [(MERGE_PY,
          '                    if not any(entry["check"] == check["number"] for entry in accepted_checks or [])]',
          "                    if not (accepted_checks or [])]")]),
    Mutation(
        f"{FAILED_CHECK}::test_judge_4_every_check_that_did_not_pass_accepted_with_a_reason_merges_and_the_run"
        "_keeps_each",
        "the checks that were accepted are left off the run's record",
        r"the merge does not say which checks were accepted, and why",
        [(MERGE_PY, '"accepted_checks": accepted_checks,', '"accepted_checks": [],')]),
    Mutation(
        f"{FAILED_CHECK}::test_merge_2_after_a_move_a_check_red_only_on_the_judged_tree_needs_no_acceptance",
        "after a move the judged tree's checks are asked about too, though the combined tree's are what count",
        r"done\.returncode == 0",
        [(MERGE_PY,
          "    _the_review_must_allow_this(run_id, account, judgement, accepted, waiver, clearings, None)\n",
          "    _the_review_must_allow_this(run_id, account, judgement, accepted, waiver, clearings, [])\n")]),
]

M4 = _where("test_team_2_guarantees.py")
GUARANTEE_FILES += (M4,)
ORG_PY = "src/routemark/organisations.py"
_MEMBER_KEY_RULE = '    _Rule("Routemark member key", re.compile(_A_KEY_START + r"rm_[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])"), 0, _always),\n'
MUTATIONS += [
    Mutation(f"{M4}::test_team_2_connection_link_is_never_used", "connection follows a leaf symlink",
             "connection followed a link", [(ORG_PY, "_FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK", "_FILE = os.O_RDONLY | os.O_NONBLOCK")]),
    Mutation(f"{M4}::test_safe_4_member_key_shape_blocks_merge", "Routemark member key shape is not scanned",
             "member key merged", [(CREDENTIALS_PY, _MEMBER_KEY_RULE, "")]),
    Mutation(f"{M4}::test_safe_4_member_key_is_removed_from_served_words", "Routemark member key shape is not removed",
             "member key reached console", [(CREDENTIALS_PY, _MEMBER_KEY_RULE, "")]),
    Mutation(f"{M4}::test_team_1_unfinished_work_never_changes_org_document", "unfinished org tasks are included",
             "unfinished facts left machine", [(SUMMARY_PY, 'and (org is None or row["outcome"] in ("merged", "abandoned"))]', 'and True]')]),
    Mutation(f"{M4}::test_team_1_recorded_identity_does_not_cross_organisations", "person identity crosses org boundary",
             "another organisation.s identity left machine", [(SUMMARY_PY, 'if org is None or first.get("person_org") == org else None)', 'if True else None)')]),
    Mutation(f"{M4}::test_team_2_receipts_require_confirmed_matching_ack", "an unmatched reply acknowledges facts",
             "unacknowledged facts marked received", [(ORG_PY, 'if not _ack(response, len(document["tasks"])):', 'if False:')]),
    Mutation(f"{M4}::test_team_2_removed_connection_cannot_issue_request", "removed connection proceeds with issuance",
             "removed connection issued a request", [(ORG_PY, 'if current != found:', 'if False:')]),
    Mutation(f"{M4}::test_team_2_console_writes_require_origin_and_csrf", "console skips same-origin and CSRF validation",
             "unprotected request checked a key", [("src/routemark/console.py", 'if (asked.headers.get_all("Origin") != [self.address.rstrip("/")]', 'if False and (asked.headers.get_all("Origin") != [self.address.rstrip("/")]')]),
]

# --- M4b: an attempt's numbers leave at its end, finished or not, and nothing else of it -------------
#
# TEAM-1 reworded on 2026-10-12, TEAM-4. The `attempts` section of `summary.document` is narrowed to the
# organisation's projects by the task's own answer (`given`), built from a fixed list of keys, carries the
# harness's named counters alone (`summary._attempt_usage`: no `cost`, no `total`, no cache write, no second
# `steps`), names its project over the same tasks the task rows are named among, and goes through the one
# remover with the rest. The sender is started at every attempt's end, after the record is written
# (`delegate._the_end_is_on_the_record`, from `_finish` and `_ended_before_the_harness`), never waited for,
# and not at all with no organisation connected (`organisations.trigger`). Each break is one of those.
ATTEMPTS = _where("test_team_1_attempts_guarantees.py")
GUARANTEE_FILES += (ATTEMPTS,)
_ATTEMPTS_NARROWED = (f"{ATTEMPTS}::test_team_1_an_attempts_numbers_leave_only_for_a_project_whose_file_names_"
                      "the_organisation")
_ATTEMPTS_NUMBERS_ONLY = (f"{ATTEMPTS}::test_team_1_nothing_of_an_unfinished_tasks_outcome_verdict_attribution_"
                          "person_or_text_is_in_an_attempt_row")
_ATTEMPTS_NO_COST = f"{ATTEMPTS}::test_team_1_an_attempt_row_carries_no_cost"
_ATTEMPTS_SENT = (f"{ATTEMPTS}::test_team_4_the_send_at_an_attempts_end_needs_a_connection_and_holds_"
                  "nothing_up")
_ATTEMPTS_REDACTED = f"{ATTEMPTS}::test_team_1_a_credential_in_a_providers_name_does_not_reach_an_attempt_row"
_ATTEMPTS_ENDED_ONLY = f"{ATTEMPTS}::test_team_1_a_run_still_going_is_not_an_attempt_row"
_ATTEMPTS_NAMED_OVER_ITS_OWN = (f"{ATTEMPTS}::test_team_1_another_organisations_project_never_renames_an_"
                                "attempts_project")
# The founder's answers of 2026-10-12, after the reviews: the named counters alone, and one naming.
_ATTEMPTS_NAMED_COUNTERS = f"{ATTEMPTS}::test_team_1_an_attempts_usage_holds_the_named_counters_and_nothing_else"
_ATTEMPTS_NUMBERED_AS_TASKS = (f"{ATTEMPTS}::test_team_1_two_projects_sharing_a_last_folder_number_their_attempts_"
                               "as_their_tasks")
_NAMED_AMONG = ('    among = [row for row in rows if row["run"] in kept or row["run"] in attempted '
                'or row["run"] in queued]\n')
MUTATIONS += [
    Mutation(_ATTEMPTS_NARROWED,
             "an attempt of a project that names another organisation, or none, is in an organisation's document",
             "an attempt of a project that does not name this organisation left for it",
             [(SUMMARY_PY, "        if tip not in given or not holds(given[tip]):\n", "        if tip not in given:\n")]),
    Mutation(_ATTEMPTS_NUMBERS_ONLY, "an attempt's row carries whatever its record holds beside its numbers",
             "an attempt's row carries more than its numbers",
             [(SUMMARY_PY, '    return {\n        "run": run_id,\n        "project": name,\n',
               '    return {**account,\n        "run": run_id,\n        "project": name,\n')]),
    Mutation(_ATTEMPTS_NO_COST, "an attempt's usage keeps the harness's own cost",
             "the harness's cost left the machine in an attempt's usage",
             [(SUMMARY_PY, '    counted["cache_read"] = _a_count_or_none(read)\n    return counted\n',
               '    counted["cache_read"] = _a_count_or_none(read)\n    return {**counted, "cost": usage.get("cost")}\n')]),
    Mutation(_ATTEMPTS_SENT, "a send is started with no organisation connected",
             "a send started at an attempt's end with no organisation connected",
             [(ORG_PY, "        if not connected():\n            return\n", "")]),
    Mutation(_ATTEMPTS_SENT, "an attempt's ordinary end starts no send",
             "no send was started at an attempt's end",
             [(DELEGATE_PY, "    _write(record_dir, account)\n    _the_end_is_on_the_record()\n",
               "    _write(record_dir, account)\n")]),
    Mutation(_ATTEMPTS_SENT, "an attempt Routemark ended before its harness ran starts no send",
             "no send was started at the end of an attempt that never reached its harness",
             [(DELEGATE_PY, "    _write(record_dir, on_disk)\n    _the_end_is_on_the_record()\n",
               "    _write(record_dir, on_disk)\n")]),
    Mutation(_ATTEMPTS_SENT, "the send at an attempt's ordinary end starts before the end is on the record",
             "the send started before the attempt's end was on its record",
             [(DELEGATE_PY, "    _write(record_dir, account)\n    _the_end_is_on_the_record()\n",
               "    _the_end_is_on_the_record()\n    _write(record_dir, account)\n")]),
    Mutation(_ATTEMPTS_SENT, "the send at the end of an attempt that never reached its harness starts before the end is on the record",
             "the send started before the attempt's end was on its record",
             [(DELEGATE_PY, "    _write(record_dir, on_disk)\n    _the_end_is_on_the_record()\n",
               "    _the_end_is_on_the_record()\n    _write(record_dir, on_disk)\n")]),
    Mutation(_ATTEMPTS_SENT, "the attempt's end waits for the sender to finish",
             r"the attempt's end waited \d+ seconds on the send",
             [(ORG_PY, "start_new_session=True, close_fds=True)", "start_new_session=True, close_fds=True).wait()")]),
    Mutation(_ATTEMPTS_REDACTED, "the attempts leave `summary.document` without going through the remover",
             "a credential in a provider's name reached an attempt's row",
             [(SUMMARY_PY, "    return credentials.redact_all({\n", "    return ({\n")]),
    Mutation(_ATTEMPTS_ENDED_ONLY, "a run still going is put into `attempts`",
             "a run still going is in an organisation's attempts",
             [(SUMMARY_PY, '        if run_id not in delegation or not account.get("ended"):\n',
               "        if run_id not in delegation:\n")]),
    Mutation(_ATTEMPTS_NAMED_OVER_ITS_OWN,
             "an unfinished attempt's project is named over every organisation's tasks, not this one's",
             "another organisation's project renamed an attempt's project in this organisation's document",
             [(SUMMARY_PY, _NAMED_AMONG, "    among = rows\n")]),
    Mutation(_ATTEMPTS_NAMED_COUNTERS,
             "an attempt's usage carries the harness's whole usage less its cost, as the build had it",
             "an attempt's usage holds more or other than the named counters",
             [(SUMMARY_PY, '    counted["cache_read"] = _a_count_or_none(read)\n    return counted\n',
               '    counted["cache_read"] = _a_count_or_none(read)\n'
               '    return {name: value for name, value in usage.items() if name != "cost"}\n')]),
    Mutation(_ATTEMPTS_NUMBERED_AS_TASKS,
             "the attempts of an unfinished task are not among the tasks the projects are named over",
             "two projects sharing a last folder are not numbered the way their tasks are",
             [(SUMMARY_PY, _NAMED_AMONG, "    among = rows_kept\n")]),
]

# --- M6: summary format 4. The `waiting` section, the facts of a merge, and five moments a line is sent
#
# TEAM-1, TEAM-8 and TEAM-15 as reworded on 2026-10-12, and TEAM-4. Each test has the mechanism that is its
# own, and a row for each part of it.
#
# The `waiting` section is built in one place, `summary._waiting_of`: which tasks may have a line (unfinished
# ones, of the document's own narrowing), which attempt of each (`_the_latest_attempt_of`, the tip alone),
# and the two facts a line says, each through the reading that already existed (`runs._its_review` for a
# verdict on exactly the judged tree; `asks.questions_of`, the folder as it stands, for a question with no
# answer). A line's six facts are listed in `_waiting_line`. "Never a question's words" is held by that
# list alone, with no remover behind it that would take a plain sentence out: its row carries the words
# bare, in the one place a line is given what it waits on.
#
# The facts of a merge are listed in `summary._merge`, a check's three in `merge.how_each_check_ended`.
# Each thing the row forbids has a break that carries it bare (a check's command, what it printed, the
# accepted check's reason, the waiver whole, the clearings whole: the last holds the name typed, the
# reason and the finding), and the test asks what must be absent BEFORE it asks what must be present, so
# each of those fails on the absence. Then each exception said as a fact has a break that leaves it out.
#
# A waiting line is sent at five moments (TEAM-1 as the founder's A of 2026-10-13 left it: "when a
# judgement ends, when a command returns for a question, when a question is answered and when a task is
# carried on"; a command that returns for a question is `wait`, and `delegate` on the launcher's path).
# Three are started by `cli._a_send_starts`: in `_the_judgement`, in `_answer`, and in `_still_running`,
# the ONE place either command says it is returning with its run still going, which starts the send
# where that return is for a question (`still.asked`). The fourth, a task carried on, is started in
# `delegate.run` once the record of the attempt that carries it on is first written
# (`delegate._the_task_is_carried_on`, the same call). A judgement, an answer and a task carried on have
# two rows each: the call taken out, and the call moved before the write, which the test sees because it
# asks, at the moment a sender is started, what the document a sender would carry holds. A return for a
# question has three: the one place starting nothing, which fails at `wait`, the first of the two; and
# each command no longer saying its return is for a question, `wait` in `cli._wait` and `delegate` in
# `delegate._wait_for_the_launched_run`, each failing at its own moment. "Starts nothing with no
# organisation connected" and "holds nothing up" are `organisations.trigger`'s, as for an attempt's end
# above: one copy each.
#
# Pending: `organisations.fingerprints` leaves `waiting` out of what every task's fingerprint shares, and
# keeps it in the whole document's, which is what makes a document whose line has gone go once more.
#
# The console's line: `console._queues_show`, the one place the list is built, from the six named facts.
FORMAT_4 = _where("test_team_1_format_4_guarantees.py")
GUARANTEE_FILES += (FORMAT_4,)
CONSOLE_PY = "src/routemark/console.py"
_F4_REVIEW = f"{FORMAT_4}::test_team_15_a_run_judged_with_no_verdict_is_one_review_line_until_its_verdict"
_F4_FINISHED = f"{FORMAT_4}::test_team_15_a_task_that_merged_or_was_abandoned_has_no_line"
_F4_EARLIER = f"{FORMAT_4}::test_team_15_an_earlier_attempt_of_a_carried_on_task_has_no_line"
_F4_ANSWER = f"{FORMAT_4}::test_team_15_a_question_with_no_answer_is_one_answer_line_and_its_words_never_leave"
_F4_NARROWED = (f"{FORMAT_4}::test_team_1_a_project_of_another_organisation_or_of_none_gives_no_line_and_"
                "no_merge")
_F4_MERGE = (f"{FORMAT_4}::test_team_8_a_merge_says_its_exceptions_as_facts_and_never_a_command_a_reason_"
             "a_finding_or_a_name")
_F4_MOVED = (f"{FORMAT_4}::test_team_8_after_a_move_the_record_says_what_it_merged_on_top_of_the_judged_tree_"
             "and_the_combined_checks")
_F4_REDACTED = (f"{FORMAT_4}::test_team_1_a_credential_in_a_controllers_name_or_a_harnesss_version_does_not_"
                "reach_the_document")
_F4_SENDS = (f"{FORMAT_4}::test_team_4_a_judgement_a_question_an_answer_and_a_task_carried_on_each_start_a_"
             "send_that_holds_nothing_up")
_F4_PENDING = (f"{FORMAT_4}::test_team_1_a_judgement_makes_no_finished_task_pending_and_a_line_that_goes_is_"
               "sent_once")
_F4_CONSOLE = f"{FORMAT_4}::test_team_15_the_console_says_of_a_waiting_run_the_same_six_facts_the_document_holds"
_WHICH_TASKS_WAIT = ('        if chain["status"] != "in-flight" or tip not in given or not holds(given[tip]):\n')
_JUDGED_NO_VERDICT = ("        if isinstance(judgement, dict) and runs._its_review(account, judgement) is None:\n")
_AN_ANSWER_LINE = ("            found.append((chain, run_id, ANSWER, min(still_open, key=datetime.fromisoformat)))\n")
_LEFT_THE_MACHINE = r"a command, a reason, a finding or a typed name of a merge left the machine"
_THE_FOUR_FACTS_OF_A_CHECK = ('    return [{"number": check["number"], "hidden": check["hidden"], "head": head(check), '
                              '"result": check["result"]}\n')
_THE_CHECKS_OF_A_MERGE = '        "checks": [{**check, "accepted": check["number"] in accepted}\n'
_WAIVED = '        "waived": _a_time(waiver.get("at")) if isinstance(waiver, dict) else None,\n'
_CLEARED = '        "cleared": len(cleared) if isinstance(cleared, list) else 0,\n'
_THE_ANSWERS_SEND = ('    done = asks.answer(run, account, number, given["text"])\n'
                     "    _a_send_starts()  # the answer is in the run's ask folder\n")
_THE_JUDGEMENTS_SEND = ("    found = judge.capture(run_id, say=say)\n"
                        "    _a_send_starts()  # the judgement is on the run's record\n")
_THE_SEND_OF_A_RETURN_FOR_A_QUESTION = (
    "    if still.asked:\n"
    "        _a_send_starts()  # this command returned for a question, which is in the run's ask folder\n")
_THE_SEND_OF_A_TASK_CARRIED_ON = ("    _write(record_dir, account)\n"
                                  "    if earlier is not None:\n"
                                  "        _the_task_is_carried_on()\n")
_QUEUES_SHOW = ('        found += [{"organisation": org, **{fact: line.get(fact) for fact in summary.WAITING_FACTS},\n')

MUTATIONS += [
    Mutation(_F4_REVIEW, "a run that is judged and has no verdict is given no line",
             "a run that is judged and has no verdict is not one review line with its six facts",
             [(SUMMARY_PY, _JUDGED_NO_VERDICT, "        if False:\n")]),
    Mutation(_F4_REVIEW, "a judged run keeps its review line whatever verdict it has",
             "a run still has a review line after its verdict",
             [(SUMMARY_PY, _JUDGED_NO_VERDICT, "        if isinstance(judgement, dict):\n")]),
    Mutation(_F4_REVIEW, "a waiting line leaves the task's person out",
             "a run that is judged and has no verdict is not one review line with its six facts",
             [(SUMMARY_PY, '    return {"run": run_id, "project": name, "person": _person(first, org),\n',
               '    return {"run": run_id, "project": name, "person": None,\n')]),
    Mutation(_F4_FINISHED, "a task that merged or was abandoned is looked at for what it waits on",
             "a task that merged or was abandoned still has a waiting line",
             [(SUMMARY_PY, _WHICH_TASKS_WAIT,
               "        if tip not in given or not holds(given[tip]) or False:\n")]),
    Mutation(_F4_EARLIER, "the first attempt of a chain is looked at, not its latest",
             "an earlier attempt of a carried-on task still has a waiting line",
             [(SUMMARY_PY, '    return chain["tip"]\n', '    return chain["chain"][0]\n')]),
    Mutation(_F4_ANSWER, "a waiting line carries its question's words",
             "a question's words left the machine in the command's output",
             [(SUMMARY_PY, _AN_ANSWER_LINE,
               '            found.append((chain, run_id, ANSWER + ": " + asked[0]["question"], '
               "min(still_open, key=datetime.fromisoformat)))\n")]),
    Mutation(_F4_ANSWER, "an answer line is since when the document was made, not the question's time",
             "a question with no answer is not one answer line since the question's time",
             [(SUMMARY_PY, _AN_ANSWER_LINE, "            found.append((chain, run_id, ANSWER, _made_now()))\n")]),
    Mutation(_F4_ANSWER, "a question keeps its line once it has its answer",
             "a question still has an answer line after its answer",
             [(SUMMARY_PY,
               '                                    if isinstance(one, dict) and "answered_at" not in one '
               'and not one.get("empty"))\n',
               '                                    if isinstance(one, dict) and not one.get("empty"))\n')]),
    Mutation(_F4_NARROWED, "a waiting line of a project that names another organisation, or none, is kept",
             "a waiting line of a project that does not name this organisation left for it",
             [(SUMMARY_PY, _WHICH_TASKS_WAIT,
               '        if chain["status"] != "in-flight" or tip not in given:\n')]),
    Mutation(_F4_NARROWED, "a finished task of a project that names another organisation, or none, is kept, "
                           "its merge with it",
             "a merge of a project that does not name this organisation left for it",
             [(SUMMARY_PY, '    rows_kept = [row for row in rows if holds(given[row["run"]])\n',
               "    rows_kept = [row for row in rows if True\n")]),
    # Format 5 (the night-2 round): the summary reads each check through `summary._the_checks_with_heads`, which
    # lists its four facts by name, so that is where a command or what it printed would get in. A break in
    # `merge.how_each_check_ended` alone is now dropped there: a redundant copy, which these rows once watched.
    Mutation(_F4_MERGE, "a check of a merge carries its command", _LEFT_THE_MACHINE,
             [(SUMMARY_PY, _THE_FOUR_FACTS_OF_A_CHECK,
               '    return [{"command": commands[check["number"] - 1].get("command"), "number": check["number"], '
               '"hidden": check["hidden"], "head": head(check), "result": check["result"]}\n')]),
    Mutation(_F4_MERGE, "a check of a merge carries what it printed", _LEFT_THE_MACHINE,
             [(SUMMARY_PY, _THE_FOUR_FACTS_OF_A_CHECK,
               '    return [{"printed": commands[check["number"] - 1].get("output"), "number": check["number"], '
               '"hidden": check["hidden"], "head": head(check), "result": check["result"]}\n')]),
    Mutation(_F4_MERGE, "an accepted check carries the merge's own record of it, its reason with it",
             _LEFT_THE_MACHINE,
             [(SUMMARY_PY, _THE_CHECKS_OF_A_MERGE,
               '        "checks": [{**check, "accepted": check["number"] in accepted, '
               '"as_accepted": landed.get("accepted_checks")}\n')]),
    Mutation(_F4_MERGE, "the waiver leaves whole, its reason and the name typed with it", _LEFT_THE_MACHINE,
             [(SUMMARY_PY, _WAIVED, '        "waived": waiver,\n')]),
    Mutation(_F4_MERGE, "the clearings leave whole: the name typed, the reason and the finding itself",
             _LEFT_THE_MACHINE,
             [(SUMMARY_PY, _CLEARED, '        "cleared": cleared,\n')]),
    Mutation(_F4_MERGE, "a waived review is not said", "the waiver's time is not in the merge's facts",
             [(SUMMARY_PY, _WAIVED, '        "waived": None,\n')]),
    Mutation(_F4_MERGE, "no check is said to have been accepted",
             "the accepted check's number is not in the merge's facts",
             [(SUMMARY_PY, _THE_CHECKS_OF_A_MERGE, '        "checks": [{**check, "accepted": False}\n')]),
    Mutation(_F4_MERGE, "no credential finding is said to have been cleared",
             "the count of cleared findings is not in the merge's facts",
             [(SUMMARY_PY, _CLEARED, '        "cleared": 0,\n')]),
    Mutation(_F4_MOVED, "a merge after a move is said to be on top of the run's start commit",
             "the record does not say the commit it merged on top of",
             [(SUMMARY_PY,
               '        "on_top_of": _a_git_id(landed["merged_on_top_of"] if moved else account.get("start_commit")),\n',
               '        "on_top_of": _a_git_id(account.get("start_commit")),\n')]),
    Mutation(_F4_MOVED, "the tree a merge says is the one that landed, the combined one after a move",
             "the record's tree is not the JUDGED tree's hash",
             [(SUMMARY_PY, '        "tree": _a_git_id(judgement.get("tree")),\n',
               '        "tree": _a_git_id(landed.get("tree")),\n')]),
    Mutation(_F4_MOVED, "nothing is said of the combined tree's checks",
             "the record does not say the combined tree's checks ran and passed",
             [(SUMMARY_PY,
               '        "combined_checks_passed": None if caught is None else not merge.the_checks_that_did_not_pass(caught),\n',
               '        "combined_checks_passed": None,\n')]),
    Mutation(_F4_REDACTED, "the summary leaves `summary.document` without going through the remover",
             "a credential in a Controller's name or a harness's version reached the document",
             [(SUMMARY_PY, "    return credentials.redact_all({\n", "    return ({\n")]),
    Mutation(_F4_SENDS, "a send is started with no organisation connected",
             "a send started with no organisation connected",
             [(ORG_PY, "        if not connected():\n            return\n", "")]),
    Mutation(_F4_SENDS, "a command that returned for a question starts no send: the one place, for `wait` and "
                        "`delegate` alike",
             "no send was started when a wait returned for a question",
             [(CLI_PY, _THE_SEND_OF_A_RETURN_FOR_A_QUESTION, "")]),
    Mutation(_F4_SENDS, "`wait` does not say that it returned for a question",
             "no send was started when a wait returned for a question",
             [(CLI_PY, "                                                   asked=bool(asked), woken=wake.woken(run_id)), "
                       "args.json,\n",
               "                                                   asked=False, woken=wake.woken(run_id)), "
               "args.json,\n")]),
    Mutation(_F4_SENDS, "`delegate`'s wait on a launched run does not say that it returned for a question",
             "no send was started when `delegate` returned for a question",
             [(DELEGATE_PY,
               "                    raise StillRunning(run_id, up_to_said, asked=True)  # the delegate asked: "
               "the run goes on\n",
               "                    raise StillRunning(run_id, up_to_said)  # the delegate asked: the run goes on\n")]),
    Mutation(_F4_SENDS, "an answer starts no send",
             "no send was started when the question was answered",
             [(CLI_PY, _THE_ANSWERS_SEND, '    done = asks.answer(run, account, number, given["text"])\n')]),
    Mutation(_F4_SENDS, "the answer's send starts before the answer is written",
             "no send was started when the question was answered, once its line was gone",
             [(CLI_PY, _THE_ANSWERS_SEND,
               "    _a_send_starts()  # the answer is in the run's ask folder\n"
               '    done = asks.answer(run, account, number, given["text"])\n')]),
    Mutation(_F4_SENDS, "a judgement ending starts no send",
             "no send was started when the judgement ended",
             [(CLI_PY, _THE_JUDGEMENTS_SEND, "    found = judge.capture(run_id, say=say)\n")]),
    Mutation(_F4_SENDS, "the judgement's send starts before the judgement is on the record",
             "no send was started when the judgement ended, with the judgement's line to carry",
             [(CLI_PY, _THE_JUDGEMENTS_SEND,
               "    _a_send_starts()  # the judgement is on the run's record\n"
               "    found = judge.capture(run_id, say=say)\n")]),
    Mutation(_F4_SENDS, "a task carried on starts no send",
             "no send was started when the task was carried on",
             [(DELEGATE_PY, _THE_SEND_OF_A_TASK_CARRIED_ON, "    _write(record_dir, account)\n")]),
    Mutation(_F4_SENDS, "the send of a task carried on starts before the record that carries it on is written",
             "the send of a task carried on started before the record of the attempt that carries it on was "
             "written",
             [(DELEGATE_PY, _THE_SEND_OF_A_TASK_CARRIED_ON,
               "    if earlier is not None:\n"
               "        _the_task_is_carried_on()\n"
               "    _write(record_dir, account)\n")]),
    Mutation(_F4_SENDS, "a command waits for the sender it started to finish",
             r"`wait` waited \d+ seconds on the send it started",
             [(ORG_PY, "start_new_session=True, close_fds=True)", "start_new_session=True, close_fds=True).wait()")]),
    Mutation(_F4_PENDING, "the waiting section is part of what every finished task's fingerprint shares",
             "a judgement ending changed a finished task's fingerprint",
             [(ORG_PY,
               '    shared = {k: v for k, v in document.items() if k not in ("made", "tasks", "attempts", "waiting")}\n',
               '    shared = {k: v for k, v in document.items() if k not in ("made", "tasks", "attempts")}\n')]),
    Mutation(_F4_PENDING, "the whole document's fingerprint does not see its waiting section",
             "a line that went did not make the document pending",
             [(ORG_PY,
               '    return tasks, attempts, waiting, _fingerprint({k: v for k, v in document.items() if k != "made"})\n',
               '    return tasks, attempts, waiting, _fingerprint({k: v for k, v in document.items()\n'
               '                                                   if k not in ("made", "waiting")})\n')]),
    Mutation(_F4_CONSOLE, "the console's line leaves out since when the run has waited",
             "the console does not say of a waiting run the six facts the document holds for it",
             [(CONSOLE_PY, _QUEUES_SHOW,
               '        found += [{"organisation": org, **{fact: line.get(fact) for fact in '
               'summary.WAITING_FACTS[:-1]},\n')]),
    Mutation(_F4_CONSOLE, "the console never builds what the queues show",
             "the console does not say of a waiting run the six facts the document holds for it",
             [(CONSOLE_PY,
               '    sent = _part(said, "what the queues of the connected organisations show", [], _sent_to_the_queues)\n',
               '    sent = []\n')]),
]

# --- M6, the fix pass of 2026-10-13 (docs/reviews/team-edition-m6/FIX-PACKAGE.md) ---------------------
#
# A harness's version (item 1). `summary._a_version` is the one place a version is read for a document:
# the version number in the first line of what the run recorded, nothing else of that line, and the
# remover leaving it as it is. Each part has its break, and the break that lets a credential through
# takes out EVERYTHING that holds "never the value" for it: the number being taken alone, the reading's
# own check and the remover the whole document goes through.
#
# What the console says a queue shows (item 3). `organisations.waiting_confirmed` compares the section as
# it stands with the one the receipts say the service acknowledged, and `console._queues_show` keeps a
# line only where that answered with a time: each has its break, and either one makes the console say a
# queue shows a line the service has not confirmed.
#
# Tests only (item 5): a waiting line's person crossing organisations; a document that holds nothing
# whose last line has gone; an answer's words (the test asserted it and no row broke it); a `review`
# line's `since`, told apart from when the document was made and from when the attempt ended.
_F4_VERSION = (f"{FORMAT_4}::test_team_1_a_harnesss_version_leaves_as_a_version_and_nothing_it_printed_beside_"
               "it_does")
_F4_PERSON = (f"{FORMAT_4}::test_team_1_a_waiting_lines_person_is_the_organisations_own_and_never_another_"
              "organisations")
_F4_LAST_LINE = (f"{FORMAT_4}::test_team_1_a_document_whose_last_line_has_gone_and_holds_nothing_else_is_sent_"
                 "once_more")
_A_VERSION_AS_SAID = "    return said if credentials.redact(said) == said else None\n"
_ITS_NUMBER_ALONE = "    said = found.group(1) if found else None\n"
_BESIDE_ITS_VERSION = "what a harness printed beside its version, a path under the user's home, left the machine"
_WHEN_IT_WAS_JUDGED = '            judged = _a_time(judgement.get("judged"))\n'
_NOT_ONE_REVIEW_LINE = "a run that is judged and has no verdict is not one review line with its six facts"

MUTATIONS += [
    Mutation(_F4_VERSION, "a harness's version leaves as the run recorded it, whole",
             _BESIDE_ITS_VERSION,
             [(SUMMARY_PY, '        "harness_version": _a_version(chain["account"].get("version")),\n',
               '        "harness_version": _words(chain["account"].get("version")),\n')]),
    Mutation(_F4_VERSION, "where its first line holds a version number, everything the run recorded leaves",
             _BESIDE_ITS_VERSION,
             [(SUMMARY_PY, _A_VERSION_AS_SAID, "    return value if credentials.redact(said) == said else None\n")]),
    # Codex's round of 2026-10-13: what is sent is the NUMBER in the first line. The break that lets a
    # credential through sends the line the number is on, whole, whatever the remover would make of it,
    # and lets the document leave without the remover: all three, or one of the others still holds it.
    Mutation(_F4_VERSION, "the line a version number is on is sent whole, whatever the remover would make of "
                          "it, and the document leaves without the remover",
             "a credential in a harness's version reached the document",
             [(SUMMARY_PY, _ITS_NUMBER_ALONE, "    said = lines[0] if found else None\n"),
              (SUMMARY_PY, _A_VERSION_AS_SAID, "    return said\n"),
              (SUMMARY_PY, "    return credentials.redact_all({\n", "    return ({\n")]),
    Mutation(_F4_VERSION, "the line a version number is on is sent whole",
             _BESIDE_ITS_VERSION,
             [(SUMMARY_PY, _ITS_NUMBER_ALONE, "    said = lines[0] if found else None\n")]),
    Mutation(_F4_VERSION, "a first line made of a version's letters is a version, as the fix pass had it",
             "a line made of a version's letters that holds no version number left the machine as a version",
             [(SUMMARY_PY,
               "    found = _ITS_NUMBER.search(lines[0][:_ITS_LINE_AT_MOST]) if lines else None\n"
               + _ITS_NUMBER_ALONE,
               '    said = lines[0] if lines and re.fullmatch(r"[A-Za-z0-9.+_-]+(?: [A-Za-z0-9.+_-]+)*", lines[0]) '
               "else None\n")]),
    Mutation(_F4_PERSON, "a waiting line carries the person as recorded, for whichever organisation it was",
             "a person recorded for another organisation is on a waiting line sent to this one",
             [(SUMMARY_PY, '    return {"run": run_id, "project": name, "person": _person(first, org),\n',
               '    return {"run": run_id, "project": name, "person": organisations.recorded_person(first),\n')]),
    Mutation(_F4_LAST_LINE, "a document that holds nothing is never sent, whatever the service last acknowledged",
             "a document whose last waiting line had gone, and which holds nothing else, was not sent once more",
             [(ORG_PY, '    return receipts["waiting"] is None or receipts["waiting"]["fingerprint"] == waiting\n',
               "    return True\n")]),
    Mutation(_F4_ANSWER, "an ended attempt's row carries the answers its questions were given",
             "an answer's words left the machine",
             [(SUMMARY_PY, '        "figure": _a_number(lambda: progress._a_figure(usage)),\n',
               '        "figure": _a_number(lambda: progress._a_figure(usage)),\n'
               '        "answers": [one.get("answer") for one in account.get("questions") or [] '
               "if isinstance(one, dict)],\n")]),
    Mutation(_F4_REVIEW, "a review line is since when the document was made, not the judgement's time",
             _NOT_ONE_REVIEW_LINE,
             [(SUMMARY_PY, _WHEN_IT_WAS_JUDGED, "            judged = _made_now()\n")]),
    Mutation(_F4_REVIEW, "a review line is since the attempt ended, not since it was judged",
             _NOT_ONE_REVIEW_LINE,
             [(SUMMARY_PY, _WHEN_IT_WAS_JUDGED, '            judged = _a_time(account.get("ended"))\n')]),
    Mutation(_F4_CONSOLE, "a section is confirmed whenever the service has acknowledged any section",
             "the console says a queue shows a line the service has not confirmed",
             [(ORG_PY, '    if receipt is None or receipt["fingerprint"] != _of_a_waiting_section(lines):\n',
               "    if receipt is None:\n")]),
    Mutation(_F4_CONSOLE, "the console lists every line as one a queue shows, confirmed or not",
             "the console says a queue shows a line the service has not confirmed",
             [(CONSOLE_PY, '    return [entry for entry in sent if entry["confirmed"] is not None]\n',
               "    return list(sent)\n")]),
    Mutation(_F4_CONSOLE, "the console says no line is confirmed, whatever the service acknowledged",
             "the console does not say of a waiting run the six facts the document holds for it",
             [(ORG_PY, '    return receipt["at"]\n', "    return None\n")]),
]

# OBS-4, the wait that misses a question (the founder's A of 2026-10-13: "a wait also returns at once
# for a question that is open and that no earlier return has printed. The asking command marks a
# question as printed when it prints it; the watcher only reads that mark."). Three rows. The first
# puts back the rule as it was until then, a return only for a question new since the wait's first
# look: a question asked between two waits then waits for the next wait's bound. The second has the
# watcher read no mark, so a question already printed ends every later wait at once. The third opens
# the mark through a link, so a file outside the home decides what the wait returns for.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
OBS_4_WAIT = _where("test_obs_4_wait_question_guarantees.py")
GUARANTEE_FILES += (OBS_4_WAIT,)
WAITING_PY = "src/routemark/waiting.py"

MUTATIONS += [
    Mutation(
        f"{OBS_4_WAIT}::test_obs_4_a_question_asked_between_two_waits_is_printed_by_the_next_wait_at_once",
        "a wait returns only for a question new since its first look, as before 2026-10-13",
        r"a question asked between two waits was not printed by the next wait at once",
        [(WAITING_PY, '    began, looked = time.monotonic(), float("-inf")\n',
          '    began, looked, before = time.monotonic(), float("-inf"), {}\n'),
         (WAITING_PY,
          "                unprinted = open_questions(run_id, record) - (set() if run_id in every_open_question\n"
          "                                                              else _printed(record_dirs[run_id]))\n"
          "                if unprinted:\n"
          "                    asked.extend(sorted(unprinted))\n"
          "                    return run_id\n",
          "                still_open = open_questions(run_id, record)\n"
          "                if run_id not in before:\n"
          "                    before[run_id] = still_open\n"
          "                elif still_open - before[run_id]:\n"
          "                    asked.extend(sorted(still_open - before[run_id]))\n"
          "                    return run_id\n")]),
    Mutation(
        f"{OBS_4_WAIT}::test_obs_4_a_question_printed_and_left_unanswered_does_not_end_the_next_wait",
        "the watcher reads no mark, so every open question is one no return has printed",
        r"a question already printed by a wait, and left unanswered, ended the next wait again",
        [(WAITING_PY, "                unprinted = open_questions(run_id, record) - (set() if run_id in "
                      "every_open_question\n"
                      "                                                              "
                      "else _printed(record_dirs[run_id]))\n",
          "                unprinted = open_questions(run_id, record) - set()\n")]),
    Mutation(
        f"{OBS_4_WAIT}::test_obs_4_a_link_in_the_place_of_the_mark_is_not_followed",
        "the mark is opened through a link standing in its place",
        r"a link standing where the mark is kept was read through",
        [(WAITING_PY, "        descriptor = os.open(PRINTED, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, "
                      "dir_fd=held)\n",
          "        descriptor = os.open(PRINTED, os.O_RDONLY | os.O_NONBLOCK, dir_fd=held)\n")]),
]

# --- TEAM-1 format 5: the finding category, each judged attempt's checks with each check's head, the containment
# of a merge (the night-2 round of 2026-10-18; the founder's "yes to 1, 2 and 3", his 3a and 3b)
#
# The category is named at `attribute` (`delegate.attribute` keeps it in `attributed`, where the command line's
# `choices` let it through, and says it in its closing words) and read for the summary in ONE place,
# `summary._a_category`, which lets only the five words through. A check's head is read in ONE place,
# `summary._a_head`, and put beside each check in ONE place, `summary._the_checks_with_heads`, which an attempt's
# `checks` and a merge's both call. The containment word is written at the record's first write in
# `delegate.run`, after a floor's raise; the closed index keeps it (`closed.KEPT`); `summary._merge` reads it,
# the two words and nothing else.
FORMAT_5 = _where("test_team_1_format_5_guarantees.py")
GUARANTEE_FILES += (FORMAT_5,)
CLOSED_PY = "src/routemark/closed.py"
_F5_CATEGORY = f"{FORMAT_5}::test_team_1_an_attempt_sent_back_carries_its_category_and_never_its_reason"
_F5_HEADS = (f"{FORMAT_5}::test_team_1_a_judged_attempts_checks_leave_with_their_heads_and_never_the_rest_of_a_"
             "command")
_F5_CONTAINMENT = (f"{FORMAT_5}::test_team_1_a_merges_containment_is_the_word_its_record_holds_and_null_where_it_"
                   "holds_none")
_F5_RAISED = f"{FORMAT_5}::test_team_1_a_run_a_sandboxed_floor_raised_merges_as_sandboxed"
_F5_GLUED = f"{FORMAT_5}::test_team_1_a_first_word_that_is_not_a_tools_name_leaves_as_no_head"
_THE_CATEGORY_KEPT = '            account["attributed"]["category"] = category\n'
_THE_CATEGORY_SAID = '    said_to = f"{to}, in the finding category {category}" if category in CATEGORIES else to\n'
_THE_CATEGORY_READ = "    return category if category in CATEGORIES else None\n"
_THE_HEAD_OF_A_CHECK = '        return _a_head(kept.get("command") if isinstance(kept, dict) else None)\n'
_A_HEADS_SHAPE = ("    if not _A_TOOLS_NAME.fullmatch(word) or len(word) > _A_HEAD_AT_MOST "
                  "or credentials.redact(word) != word:\n")
_A_TOOLS_NAME_RULE = '_A_TOOLS_NAME = re.compile(r"[A-Za-z0-9_.+-]+")\n'
_AN_ATTEMPTS_CHECKS = '        "checks": _the_checks_with_heads(judgement) if isinstance(judgement, dict) else None,\n'
_THE_CONTAINMENT_WRITTEN = "    account[\"containment\"] = chosen.containment\n"
_THE_CONTAINMENT_READ = ('        "containment": account.get("containment") if account.get("containment") in CONTAINMENTS '
                         "else None,\n")

MUTATIONS += [
    Mutation(_F5_CATEGORY, "the summary leaves the category out of an attempt",
             r"the category the Controller named is not on its attempt",
             [(SUMMARY_PY, '        "category": _a_category(account) if how is not None else None,\n',
               '        "category": None,\n')]),
    Mutation(_F5_CATEGORY, "`attribute` does not keep the category it was given",
             r"the category the Controller named is not on its attempt",
             [(DELEGATE_PY, _THE_CATEGORY_KEPT, "            pass\n")]),
    Mutation(_F5_CATEGORY, "the summary sends the attribution's reason where the category goes",
             r"the reason or the reviewer's words left the machine",
             [(SUMMARY_PY, _THE_CATEGORY_READ,
               '    return attributed.get("why") if isinstance(attributed, dict) else None\n')]),
    Mutation(_F5_CATEGORY, "an attempt nobody attributed is given a category",
             r"an attempt nobody attributed carries a category",
             [(SUMMARY_PY, _THE_CATEGORY_READ, '    return category if category in CATEGORIES else "other"\n')]),
    Mutation(_F5_CATEGORY, "`attribute`'s closing words leave the category out",
             r"`attribute` did not say the category it recorded",
             [(DELEGATE_PY, _THE_CATEGORY_SAID, "    said_to = to\n")]),
    Mutation(_F5_HEADS, "a check's head is the first LINE of its command, as `judge` prints it",
             r"the rest of a check's command left the machine",
             [(SUMMARY_PY, _THE_HEAD_OF_A_CHECK,
               '        return judge.check_head(str(kept.get("command"))) if isinstance(kept, dict) else None\n')]),
    Mutation(_F5_HEADS, "a first word holding a `/` or an `=` is sent as a head",
             r"the rest of a check's command left the machine",
             [(SUMMARY_PY, _A_TOOLS_NAME_RULE, '_A_TOOLS_NAME = re.compile(r"[A-Za-z0-9_.+/=-]+")\n')]),
    Mutation(_F5_GLUED, "a first word is a head whatever it is made of, short of a `/` or an `=`",
             r"a file name inside a check's first word left the machine",
             [(SUMMARY_PY, _A_HEADS_SHAPE, '    if "/" in word or "=" in word or len(word) > _A_HEAD_AT_MOST '
               "or credentials.redact(word) != word:\n")]),
    Mutation(_F5_HEADS, "a hidden check is given its command's first word as its head",
             r"the judged attempt's checks are not as judged",
             [(SUMMARY_PY, '        if check["hidden"]:\n            return None\n', "")]),
    Mutation(_F5_HEADS, "a judged attempt says no checks",
             r"the judged attempt's checks are not as judged",
             [(SUMMARY_PY, _AN_ATTEMPTS_CHECKS, '        "checks": None,\n')]),
    Mutation(_F5_HEADS, "a merge's checks are read without their heads",
             r"the merge's checks do not carry the same heads",
             [(SUMMARY_PY, "                   for check in _the_checks_with_heads(judgement) or []],\n",
               "                   for check in merge.how_each_check_ended(judgement)],\n")]),
    Mutation(_F5_HEADS, "an attempt that was not judged says an empty list of checks",
             r"an attempt that was not judged says checks",
             [(SUMMARY_PY, _AN_ATTEMPTS_CHECKS,
               '        "checks": _the_checks_with_heads(judgement) if isinstance(judgement, dict) else [],\n')]),
    Mutation(_F5_CONTAINMENT, "the record's first write holds no containment word",
             r"an open project's merged run does not say open",
             [(DELEGATE_PY, _THE_CONTAINMENT_WRITTEN, "")]),
    Mutation(_F5_CONTAINMENT, "the summary leaves a merge's containment out",
             r"an open project's merged run does not say open",
             [(SUMMARY_PY, _THE_CONTAINMENT_READ, '        "containment": None,\n')]),
    Mutation(_F5_CONTAINMENT, "the closed index does not keep the containment word",
             r"an open project's merged run does not say open",
             [(CLOSED_PY, '"start_commit",\n        "containment")', '"start_commit")')]),
    Mutation(_F5_CONTAINMENT, "whatever the record holds there is sent, not only the two words",
             r"a record that holds no containment word is said to hold one",
             [(SUMMARY_PY, _THE_CONTAINMENT_READ, '        "containment": account.get("containment"),\n')]),
    Mutation(_F5_CONTAINMENT, "a record with no word is said to have run open",
             r"a record that holds no containment word is said to hold one",
             [(SUMMARY_PY, _THE_CONTAINMENT_READ,
               '        "containment": account.get("containment") if account.get("containment") in CONTAINMENTS '
               'else "open",\n')]),
    Mutation(_F5_RAISED, "the word is the project file's, from before a floor's raise",
             r"a run a sandboxed floor raised does not merge as sandboxed",
             [(DELEGATE_PY, _THE_CONTAINMENT_WRITTEN,
               '    account["containment"] = "open" if raised is not None else chosen.containment\n')]),
]

# --- M7: an organisation that is not subscribed (TEAM-4 as reworded 2026-10-12) ---------------------------
#
# The service refuses a send of an organisation that is not subscribed with one fixed answer: 403, and a JSON
# object whose `refused` is "not subscribed". `organisations._response` reads that key alone, under a small
# cap, and `send` keeps the two words as the failure's reason, which the console says in one sentence. The
# first break keeps the old reason for the fixed answer; the second reads every 403 as not subscribed.
NOT_SUBSCRIBED = _where("test_team_4_not_subscribed_guarantees.py")
GUARANTEE_FILES += (NOT_SUBSCRIBED,)

MUTATIONS += [
    Mutation(
        f"{NOT_SUBSCRIBED}::test_team_4_the_fixed_answer_is_kept_as_not_subscribed_and_nothing_on_the_machine_"
        "changes",
        "the service's fixed answer for an organisation that is not subscribed is kept as any refusal is",
        r"the service's fixed answer was not kept as not subscribed",
        [(ORG_PY, "        raise NotSubscribed()\n", '        raise ValueError("receipt not confirmed")\n')]),
    Mutation(
        f"{NOT_SUBSCRIBED}::test_team_4_any_other_refusal_is_recorded_as_before",
        "any 403 is read as the organisation not being subscribed, whatever its body",
        r"an answer that is not the fixed one was read as not subscribed",
        [(ORG_PY, "    if _not_subscribed(response.status, body):\n", "    if response.status == 403:\n")]),
]

# --- TEAM-4, the founder's 5.8 of 2026-10-18: the service's one line ----------------------------------------
#
# A refusal of 403 whose body, under the small cap, is JSON of exactly `{"error": <string>}` is kept as the
# failure's `said`: through the remover and cut to one line by `progress._as_data`, then checked to be one line
# the remover leaves unchanged (`organisations._a_line_said`), which the receipts' reading checks again. The first
# break takes out the remover in both places it holds, so the planted value goes bare; the others take out the
# cut, the shape, the status, the cap and the reading back, one each.
SERVICE_SAID = _where("test_team_4_the_service_said_guarantees.py")
GUARANTEE_FILES += (SERVICE_SAID,)

MUTATIONS += [
    Mutation(
        f"{SERVICE_SAID}::test_team_4_the_service_s_one_line_is_kept_through_the_remover_and_nothing_else",
        "the service's line is kept without the remover",
        r"the service's line was kept with its credential",
        [(ORG_PY, '    said = progress._as_data(value["error"], SAID_CAP)\n', '    said = value["error"]\n'),
         (ORG_PY, "    return credentials.redact(value) == value\n", "    return True\n")]),
    Mutation(
        f"{SERVICE_SAID}::test_team_4_the_service_s_line_is_one_line_of_at_most_200_characters",
        "the service's line is kept uncut",
        r"the line was not cut to 200 characters",
        [(ORG_PY, '    said = progress._as_data(value["error"], SAID_CAP)\n',
          '    said = progress._as_data(value["error"], None)\n')]),
    Mutation(
        f"{SERVICE_SAID}::test_team_4_any_other_answer_keeps_the_type_alone",
        "any object with an `error` string is read as the service's line, whatever else it holds",
        r"an answer of another shape was kept as the service's line",
        [(ORG_PY, '    if not isinstance(value, dict) or set(value) != {"error"} or not isinstance(value["error"], str):\n',
          '    if not isinstance(value, dict) or "error" not in value or not isinstance(value["error"], str):\n')]),
    Mutation(
        f"{SERVICE_SAID}::test_team_4_any_other_answer_keeps_the_type_alone",
        "the service's line is read under any status",
        r"an answer of another shape was kept as the service's line",
        [(ORG_PY, "    if status != 403 or len(body) > _REFUSAL_CAP:\n        return None\n",
          "    if len(body) > _REFUSAL_CAP:\n        return None\n")]),
    Mutation(
        f"{SERVICE_SAID}::test_team_4_any_other_answer_keeps_the_type_alone",
        "the service's line is read from a body over the cap",
        r"an answer of another shape was kept as the service's line",
        [(ORG_PY, "    if status != 403 or len(body) > _REFUSAL_CAP:\n        return None\n",
          "    if status != 403:\n        return None\n")]),
    Mutation(
        f"{SERVICE_SAID}::test_team_4_a_kept_line_is_read_back_as_narrowly_as_it_was_written",
        "a kept line is read back whatever its shape",
        r"a kept line of another shape was read",
        [(ORG_PY, '                 and ("said" not in failed or _a_line_said(failed["said"]))))\n',
          "                 and True))\n")]),
]

# --- OBS-9: the wake (ROU-169, the founder's answers of 2026-10-16) ---------------------------------------
#
# One message into the Codex Controller's chat for each event, never two; fixed words, never a delegate's;
# the wake record is the ledger, written only by the launcher, read as narrowly as it can be; a wake that
# cannot be set up says why and the command waits as without it. Each break below takes out one of those
# mechanisms; section 12 of `docs/reviews/wake-round-2026-10-16/DESIGN.md` names them. No row for a remover
# on the message itself: nothing free-text enters it, and a row that cannot fail is paperwork.
# File, rows and its place in GUARANTEE_FILES are one block, as the ones above are.
OBS_9_WAKE = _where("test_obs_9_wake_guarantees.py")
GUARANTEE_FILES += (OBS_9_WAKE,)
WAKE_PY = "src/routemark/wake.py"
RUNS_PY = "src/routemark/runs.py"
_WAKE_INTENT_THEN_SEND = (
    '    entry["sending"] = _now()\n'
    '    kept["events"].append(entry)\n'
    '    try:\n'
    '        _write_in(held, kept)  # the intent, on disk BEFORE the command starts: a send is never made twice\n'
    '    except OSError as error:\n'
    '        log(f"run {run_id}: the intent to send the message about {_about(entry)} could not be written "\n'
    '            f"({type(error).__name__}), so it was not sent; it is looked at again")\n'
    '        return\n'
    '    entry.update(_the_queue(kept["codex"], kept["chat"], text, kept["path"]))\n')

MUTATIONS += [
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_message_carries_fixed_words_and_the_run_id_and_never_the_delegates_own",
        "a question's message carries the words the delegate asked",
        r"the delegate's own words were in the message",
        [(WAKE_PY, '        what = f"asked question {question}"\n',
          '        what = f"asked question {question}: " + " ".join(\n'
          '            str(one.get("question")) for one in progress._the_questions(run_id, record or {})["questions"] or [])\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_send_whose_outcome_is_not_known_is_never_sent_again",
        "the intent is written after the send, so a send cut short leaves nothing in the ledger",
        r"the end was sent again by the launcher served after the first died mid-send",
        [(WAKE_PY, _WAKE_INTENT_THEN_SEND,
          '    entry["sending"] = _now()\n'
          '    entry.update(_the_queue(kept["codex"], kept["chat"], text, kept["path"]))\n'
          '    kept["events"].append(entry)\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_send_whose_outcome_is_not_known_is_never_sent_again",
        "the ledger counts an end only once its send has an outcome, so a send cut short is sent again",
        r"the end was sent again by the launcher served after the first died mid-send",
        [(WAKE_PY, '        return any(one["event"] in ENDS for one in events)\n',
          '        return any(one["event"] in ENDS and "exit_code" in one for one in events)\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_delegate_with_the_wake_returns_at_once_and_the_end_is_sent_afterwards",
        "the launcher answers that the wake is set up and starts no watcher",
        r"no watcher was started before `delegate --wake` returned",
        [(WAKE_PY, '    watch(run_id, log)\n    return {"set_up": True, "codex_version": found}\n',
          '    return {"set_up": True, "codex_version": found}\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_with_no_chat_or_one_that_is_not_a_chat_the_wake_says_why_and_the_command_waits",
        "a chat id is checked to `controller_usage._AN_ID`'s shape, hex digits and dashes, not a UUID's",
        r"the wake was set up for a command told a chat id that is not one",
        [(WAKE_PY, '_A_CHAT = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")\n',
          '_A_CHAT = re.compile(r"[0-9A-Fa-f-]+")\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_launcher_served_again_watches_a_run_it_did_not_set_up_and_sends_its_end_once",
        "a launcher's sweep arms no watcher, so a run set up by the one before it is never watched",
        r"the run ended and the launcher served again sent nothing about it",
        [(WAKE_PY, '            if not _already(kept["events"], "ended") and watch(name, log):\n',
          '            if False and watch(name, log):\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_send_codex_did_not_take_is_tried_once_and_said_as_not_told",
        "a send codex did not take is tried a second time",
        r"a send that was not accepted was tried again",
        [(WAKE_PY, '    entry.update(_the_queue(kept["codex"], kept["chat"], text, kept["path"]))\n    try:\n',
          '    entry.update(_the_queue(kept["codex"], kept["chat"], text, kept["path"]))\n'
          '    if not entry["accepted"]:\n'
          '        entry.update(_the_queue(kept["codex"], kept["chat"], text, kept["path"]))\n'
          '    try:\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_what_codex_says_on_its_error_stream_reaches_no_output_log_or_record_with_a_credential",
        "what `codex queue` said on stderr is kept in the wake record without the remover",
        r"the credential codex said at its send was kept in the wake record",
        [(WAKE_PY, '    words = _the_systems_words(done.stderr or done.stdout)\n    return {"exit_code"',
          '    words = (done.stderr or done.stdout).strip()\n    return {"exit_code"')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_what_codex_says_on_its_error_stream_reaches_no_output_log_or_record_with_a_credential",
        "what `codex --version` said on stderr goes into the launcher's reply, and from it into what `delegate` "
        "prints, without the remover (both copies)",
        r"the credential codex said at its version reached what `delegate` printed",
        [(WAKE_PY, '        words = _the_systems_words(done.stderr or done.stdout)\n        return None, (',
          '        words = (done.stderr or done.stdout).strip()\n        return None, ('),
         (WAKE_PY, '        return {"set_up": False, "why": _the_systems_words(said["why"])}\n',
          '        return {"set_up": False, "why": said["why"]}\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_link_or_a_record_of_another_shape_where_the_wake_record_goes_is_no_wake_record",
        "the wake record is opened through a link standing in its place",
        r"a link where the wake record goes was read through by progress",
        [(WAKE_PY, '        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=held)\n',
          '        descriptor = os.open(name, os.O_RDONLY | os.O_NONBLOCK, dir_fd=held)\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_link_or_a_record_of_another_shape_where_the_wake_record_goes_is_no_wake_record",
        "a wake record with a key of another shape's is believed",
        r"a wake record of another shape was believed by progress",
        [(WAKE_PY, '    if not isinstance(kept, dict) or set(kept) != _KEYS:\n',
          '    if not isinstance(kept, dict) or not _KEYS <= set(kept):\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_the_wait_a_question_message_names_ends_on_the_wake_line",
        "`wait` does not read the run's wake record, so it ends on a line that waits on",
        r"the wait the message names ended on a wait line",
        [(CLI_PY, "asked=bool(asked), woken=wake.woken(run_id)), args.json,",
          "asked=bool(asked), woken=False), args.json,")]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_once_its_end_was_sent_runs_and_the_console_say_what_its_controller_was_told",
        "the waiting-for-a-decision entry leaves what its Controller was told off",
        r"runs said nothing of what its Controller was told once the run was over",
        [(RUNS_PY, '             "controller_told": _told(_the_wake_of(run_id))}',
          '             "controller_told": None}')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_launcher_answer_about_the_wake_of_another_shape_is_not_believed",
        "an answer about the wake with a key more than its shape's is believed",
        r"an answer about the wake of another shape was believed",
        [(WAKE_PY, '    if isinstance(said, dict) and set(said) == _SET_UP_ANSWER and said["set_up"] is True \\\n',
          '    if isinstance(said, dict) and _SET_UP_ANSWER <= set(said) and said["set_up"] is True \\\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_question_the_controllers_own_wait_printed_still_gets_its_one_message",
        "the watcher reads the mark of the questions a wait printed as its ledger",
        r"a question the Controller's own wait had printed got no message",
        [(WAKE_PY, '            and not one.get("empty") and not _already(events, "question", one["number"])]\n',
          '            and not one.get("empty") and not _already(events, "question", one["number"])\n'
          '            and one["number"] not in __import__("routemark.waiting", fromlist=["_printed"])._printed(\n'
          '                __import__("routemark.judge", fromlist=["RUN_ID"]).where_a_run_is_kept(run_id))]\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_two_launchers_serving_one_home_send_one_message_for_the_end",
        "a send is made without the run's own lock",
        r"a message was sent while another launcher held the run's send",
        [(WAKE_PY, "            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)\n", "            pass\n")]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_question_asked_as_the_harness_ended_is_carried_by_the_ends_one_message",
        "a question nobody answered is sent once the run has ended, beside the end's message",
        r"a question asked before the harness ended was sent beside the end's message",
        [(WAKE_PY, '    if record.get("ended"):\n        return [] if _already(events, "ended") else [("ended", None)]\n',
          '    if record.get("ended"):\n'
          '        return [("question", one["number"]) for one in progress._the_questions(run_id, record)["questions"] or []\n'
          '                if "answered_at" not in one and not _already(events, "question", one["number"])] + (\n'
          '            [] if _already(events, "ended") else [("ended", None)])\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_codex_runs_with_the_asking_commands_path_so_a_shim_that_needs_it_still_sends",
        "`codex` is run with the launcher's own environment, not the asking command's PATH the record keeps",
        r"did not return with the wake set up for a `codex` that needs the asking",
        [(WAKE_PY, '    return {**os.environ, "PATH": path}\n', '    return dict(os.environ)\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_under_the_wake_the_wait_a_message_names_returns_at_once_for_a_question_already_printed",
        "`wait` ignores `every_open_question`, so under the wake a question already printed holds it",
        r"under the wake, the wait the message names held on a question already printed",
        [(WAITING_PY, "                unprinted = open_questions(run_id, record) - (set() if run_id in "
                      "every_open_question\n"
                      "                                                              "
                      "else _printed(record_dirs[run_id]))\n",
          "                unprinted = open_questions(run_id, record) - _printed(record_dirs[run_id])\n")]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_question_asked_as_the_harness_ended_is_carried_by_the_ends_one_message",
        "the send does not decide again, under the lock, what is due: a question the look found due is sent after "
        "its run's end was written (TRIAGE-BUILD row 1)",
        r"a question whose run ended before its send was sent beside the end's message",
        [(WAKE_PY, '    if record is None or (event, question) not in _what_is_due(run_id, held, record, kept["events"]):\n',
          '    if record is None:\n')]),
    Mutation(
        "tests/test_wake.py::test_a_wake_record_that_cannot_be_read_once_is_looked_at_again_and_the_end_is_still_sent",
        "a wake record that cannot be read just then ends the watcher for good (TRIAGE-BUILD row 3)",
        r"a wake record that could not be read once ended the watcher",
        [(WAKE_PY, '                 "it is looked at again")\n            return True\n',
          '                 "it is looked at again")\n            return False\n')]),
    Mutation(
        f"{OBS_9_WAKE}::test_obs_9_a_run_stopped_by_hand_gets_one_message_that_says_it_was_stopped",
        "a run stopped by hand is said in its message as one that ended",
        r"the stop by hand was not said as a stop in one message",
        [(WAKE_PY, '                else "was stopped" if delegate._the_stop_by_hand(record) is not None\n',
          '                else "was stopped" if False\n')]),
]

# --- the team's lines in `delegate` (the intelligence round, 2026-10-17; the founder's 1 A and 1c) --------
#
# `delegate` reads the organisation's briefing live within its bound, keeps what it read, falls back to the
# copy kept on the machine, and says which in one line; it says each line of the organisation's asking
# members to avoid the provider and model chosen, in scope, and starts the run. A briefing is read to its
# narrowest shape, every string checked with the remover, and every string said goes through the remover
# again: the row that bypasses the remover breaks both copies, and one more breaks the first alone.
TEAM_9_BRIEFING = _where("test_team_9_briefing_guarantees.py")
GUARANTEE_FILES += (TEAM_9_BRIEFING,)
# The bound is the join's, a deadline on the whole read (Codex's package review, row 1): the thread's own
# socket timeout is the send's, longer than any delay a test here makes, so this is the only copy. The read
# is `organisations.within_the_bound`, shared by `delegate`, `discover` and `skills install` (the follow-up
# round, 2026-10-18).
_THE_LIVE_READ = "    reader.join(bound)\n"
_A_WORD_OFF_THE_BRIEFING = ('    """A string the package may say off the briefing: one plain line, which the remover leaves as it '
                            'is."""\n    return _plain(value)\n')
_SAID_OFF_THE_BRIEFING = "    return progress._as_data(str(value), cap)\n"
_KEPT_BY_THE_LIVE_READ = "            keep_briefing(org, found)\n"

MUTATIONS += [
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_briefing_read_within_the_bound_is_said_as_read_just_now_and_kept",
        "the briefing read just now is said and not kept",
        r"the briefing read just now was not kept",
        [(ORG_PY, _KEPT_BY_THE_LIVE_READ, "            pass\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_service_that_answers_after_the_bound_is_not_waited_for_and_the_kept_copy_"
        "is_said",
        "the live read has no bound: `delegate` waits for the service however long it takes",
        r"`delegate` waited past the bound for the briefing",
        [(ORG_PY, _THE_LIVE_READ, "    reader.join()\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_name_lookup_that_stalls_is_not_waited_for_and_the_kept_copy_is_said",
        "the live read has no deadline: a name lookup that stalls holds `delegate` however long it takes",
        r"`delegate` waited past the bound for the briefing",
        [(ORG_PY, _THE_LIVE_READ, "    reader.join()\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_service_that_trickles_its_answer_is_not_waited_for_and_the_kept_copy_"
        "is_said",
        "the live read has no deadline: a service that trickles its answer holds `delegate` until the last byte",
        r"`delegate` waited past the bound for the briefing",
        [(ORG_PY, _THE_LIVE_READ, "    reader.join()\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_service_that_answers_after_the_bound_is_not_waited_for_and_the_kept_copy_"
        "is_said",
        "no fallback: a service that does not answer leaves `delegate` with no copy, the kept one unread",
        r"the kept copy was not said with its own time when the service did not answer",
        [(DELEGATE_PY, "            document = organisations.briefing(org)\n", "            document = None\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_with_no_copy_and_no_answer_nothing_fetched_yet_is_said",
        "with no copy and no answer, `delegate` says nothing of the organisation's lines",
        r"no copy and no answer was not said as nothing fetched yet",
        [(DELEGATE_PY, "        lines = [organisations.briefing_said(org, how, document)]\n",
          "        lines = [organisations.briefing_said(org, how, document)] if document is not None else []\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_line_asking_to_avoid_the_chosen_delegate_is_said_and_the_run_starts",
        "no avoid line is matched against the provider and model chosen",
        r"the line asking members to avoid the delegate chosen was not said",
        [(ORG_PY, '        if (line["kind"] == "avoid" and line["provider"] == provider\n',
          '        if (line["kind"] == "avoid" and line["provider"] == provider and False\n')]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_line_scoped_to_another_project_is_not_said",
        "a line's scope is not read: one set for another project is said here",
        r"a line scoped to another project was said",
        [(ORG_PY, '    return scope.get("organisation") is True or scope.get("project") == project_name\n',
          "    return True\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_credential_in_a_reason_is_never_said",
        "the remover bypassed, both copies: the briefing's strings are not checked with it, nor said through it",
        r"a credential in a line the organisation set was said by `delegate`",
        [(ORG_PY, _A_WORD_OFF_THE_BRIEFING,
          _A_WORD_OFF_THE_BRIEFING.replace("return _plain(value)", "return isinstance(value, str) and bool(value)")),
         (ORG_PY, _SAID_OFF_THE_BRIEFING, "    return str(value)\n")]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_credential_in_a_reason_is_never_said",
        "the briefing's narrowest shape is not checked with the remover: a document carrying a key is kept",
        r"a credential in a line the organisation set was kept",
        [(ORG_PY, _A_WORD_OFF_THE_BRIEFING,
          _A_WORD_OFF_THE_BRIEFING.replace("return _plain(value)", "return isinstance(value, str) and bool(value)"))]),
    Mutation(
        f"{TEAM_9_BRIEFING}::test_team_9_a_project_whose_organisation_is_not_connected_hears_none_of_it",
        "the team's lines are said for an organisation this machine is not connected to",
        r"the team's lines were said for an organisation that is not connected",
        [(DELEGATE_PY, "        if org is None or organisations.connection(org) is None:\n            return\n",
          "        if org is None:\n            return\n")]),
]

# ROU-181, the night round of 2026-10-18: OpenCode 2.0 on a sandboxed project. A run with no login file
# named starts and says so; a login's name off 2.0's table goes through the remover (two copies: the
# adapter's narrow read, and discover's door); the stop says which command ran; discover says which
# harness is for open projects only.
OPENCODE_PY = "src/routemark/harnesses/opencode.py"
SAFE_1_OPENCODE_2 = _where("test_safe_1_opencode_2_guarantees.py")
MUTATIONS += [
    Mutation(
        f"{SAFE_1_OPENCODE_2}::test_safe_1_a_sandboxed_run_on_opencode_2_starts_and_says_it_has_none_of_your_logins",
        "with no login file named, the adapter has no answer, and a sandboxed run on 2.0 stops before it starts",
        r"a sandboxed run on OpenCode 2's shape did not start",
        [(OPENCODE_PY, "    if login is None:\n        return answer\n", "    if login is None:\n        return None\n")]),
    Mutation(
        f"{SAFE_1_OPENCODE_2}::test_safe_1_a_sandboxed_run_on_opencode_2_starts_and_says_it_has_none_of_your_logins",
        "the run starts with none of the user's logins and nothing says so",
        r"the run did not say it has none of the user's logins",
        [(DELEGATE_PY, '                elif not reach.get("login"):\n', "                elif False:\n")]),
    Mutation(
        f"{SAFE_1_OPENCODE_2}::test_setup_2_a_credential_in_auth_lists_table_is_never_said_by_discover",
        "the remover bypassed, both copies: a name off 2.0's table is not checked with it, nor said through it",
        r"a credential in auth list's table was said by discover",
        [(OPENCODE_PY, "                and _A_PROVIDERS_NAME.fullmatch(columns[0]) and credentials.redact(columns[0]) == columns[0]):",
          "                and _A_PROVIDERS_NAME.fullmatch(columns[0])):"),
         (CLI_PY, '        logins = ", ".join(_as_data(name, None) for name in harness["logins"]) or "none reported"\n',
          '        logins = ", ".join(harness["logins"]) or "none reported"\n')]),
    Mutation(
        f"{SAFE_1_OPENCODE_2}::test_safe_1_the_stop_says_which_command_it_ran_and_tells_the_user_to_run_it",
        "the adapter's account of what its commands printed is not asked: the stop says only that they did not say",
        r"the stop did not say which command it ran",
        [(DELEGATE_PY, '        unread = getattr(adapter, "no_sandbox_answer", None) if asks else None\n',
          "        unread = None\n")]),
    Mutation(
        f"{SAFE_1_OPENCODE_2}::test_safe_1_discover_says_a_harness_that_cannot_run_sandboxed_is_for_open_projects_only",
        "discover's harness line does not say which harness is for open projects only",
        r"discover did not say prime runs on open projects only",
        [(CLI_PY, '("; open projects only" if harness["name"] in open_only else "")', '""')]),
]
# --- the briefing read live by `discover` and `skills install`; `skills remove NAME` (the follow-up round,
# 2026-10-18; the founder's 1c of 2026-10-17 and of 2026-10-18) ------------------------------------------
#
# Both commands read through the one bounded read `delegate` uses, keep what they read, fall back to the
# kept copy and say which; the install says in one line when the briefing holds no guidance; `skills remove`
# with a name takes that skill's links alone. The bound's row breaks the shared join, the only copy.
TEAM_17_LIVE_READ = _where("test_team_17_live_read_guarantees.py")
GUARANTEE_FILES += (TEAM_17_LIVE_READ,)
SKILLS_PY_FOR_TEAM_17 = "src/routemark/skills.py"
_T17 = f"{TEAM_17_LIVE_READ}::test_team_17_"

MUTATIONS += [
    Mutation(
        f"{_T17}discover_reads_the_briefing_within_the_bound_says_read_just_now_and_keeps_it",
        "`discover` reads only the kept copy: the service is never asked",
        r"`discover` did not say the briefing read within the bound as read just now",
        [(CLI_PY, "        answer = organisations.within_the_bound(named.org, bound)\n",
          "        answer = organisations.NO_ANSWER\n")]),
    Mutation(
        f"{_T17}discover_reads_the_briefing_within_the_bound_says_read_just_now_and_keeps_it",
        "the briefing `discover` read just now is said and not kept",
        r"`discover` did not keep the briefing it read just now",
        [(ORG_PY, _KEPT_BY_THE_LIVE_READ, "            pass\n")]),
    Mutation(
        f"{_T17}discover_does_not_wait_past_the_bound_and_says_the_kept_copy",
        "the shared live read has no bound: `discover` waits for the service however long it takes",
        r"`discover` waited past the bound for the briefing",
        [(ORG_PY, _THE_LIVE_READ, "    reader.join()\n")]),
    Mutation(
        f"{_T17}discover_does_not_wait_past_the_bound_and_says_the_kept_copy",
        "no fallback: a service that does not answer leaves `discover` with no copy, the kept one unread",
        r"`discover` did not say the kept copy with its own time",
        [(CLI_PY, "            document = organisations.briefing(named.org)\n", "            document = None\n")]),
    Mutation(
        f"{_T17}skills_install_reads_the_briefing_within_the_bound_and_lays_the_guidance_read_just_now",
        "`skills install` reads only the kept copy: the service is never asked",
        r"`skills install` did not say the briefing read within the bound as read just now",
        [(SKILLS_PY_FOR_TEAM_17, "        answer = organisations.within_the_bound(org, bound)\n",
          "        answer = organisations.NO_ANSWER\n")]),
    Mutation(
        f"{_T17}skills_install_reads_the_briefing_within_the_bound_and_lays_the_guidance_read_just_now",
        "the briefing `skills install` read just now is said and not kept",
        r"`skills install` did not keep the briefing it read just now",
        [(ORG_PY, _KEPT_BY_THE_LIVE_READ, "            pass\n")]),
    Mutation(
        f"{_T17}skills_install_does_not_wait_past_the_bound_and_lays_the_kept_copys_guidance",
        "the shared live read has no bound: `skills install` waits for the service however long it takes",
        r"`skills install` waited past the bound for the briefing",
        [(ORG_PY, _THE_LIVE_READ, "    reader.join()\n")]),
    Mutation(
        f"{_T17}skills_install_does_not_wait_past_the_bound_and_lays_the_kept_copys_guidance",
        "no fallback: a service that does not answer leaves `skills install` with no copy, the kept one unread",
        r"`skills install` did not say the kept copy with its own time",
        [(SKILLS_PY_FOR_TEAM_17, "            document = organisations.briefing(org)\n", "            document = None\n")]),
    Mutation(
        f"{_T17}skills_install_says_in_one_line_when_the_briefing_holds_no_guidance",
        "`skills install` says nothing when the briefing holds no guidance",
        r"did not say in one line that the briefing holds no guidance",
        [(SKILLS_PY_FOR_TEAM_17, '        if document is not None and not document["skill"]:\n', "        if False:\n")]),
    Mutation(
        f"{_T17}skills_remove_with_a_name_takes_away_that_skills_links_alone",
        "the name is not read: `skills remove NAME` takes away every link Routemark made",
        r"a link of another skill was taken away by `skills remove NAME`",
        [(SKILLS_PY_FOR_TEAM_17, "            if name is not None and link.name != name:\n                continue\n",
          "")]),
    Mutation(
        f"{_T17}skills_remove_with_a_name_takes_away_that_skills_links_alone",
        "a name Routemark has no link for is said as if no name had been given",
        r"a name Routemark has no link for was not said in one line",
        [(SKILLS_PY_FOR_TEAM_17, "        elif name is not None:\n", "        elif False:\n")]),
]

# The review round of 2026-10-19 (the founder's yes to "`discover` and `skills install` waiting up to 15
# seconds for the live briefing (`delegate` stays at 3)"): each command gives the one live read its own
# bound, and its line names that bound. A row for each command's bound, for `delegate`'s, and for each line.
_THE_PLANNING_BOUND = "        bound = organisations.PLANNING_BOUND\n"
_T17_FEW = "waits_longer_than_delegate_and_"
MUTATIONS += [
    Mutation(
        f"{_T17}discover_{_T17_FEW}reads_a_briefing_that_comes_after_a_few_seconds",
        "`discover` waits only `delegate`'s 3 seconds for the live read",
        r"`discover` did not wait its own bound for a briefing that came after a few seconds",
        [(CLI_PY, _THE_PLANNING_BOUND, "        bound = organisations.BRIEFING_BOUND\n")]),
    Mutation(
        f"{_T17}discover_{_T17_FEW}reads_a_briefing_that_comes_after_a_few_seconds",
        "`delegate` waits the longer bound of the commands that only plan",
        r"`delegate` waited past its own bound for the briefing",
        [(DELEGATE_PY, "    return organisations.within_the_bound(org, organisations.BRIEFING_BOUND)\n",
          "    return organisations.within_the_bound(org, organisations.PLANNING_BOUND)\n")]),
    Mutation(
        f"{_T17}discover_does_not_wait_past_the_bound_and_says_the_kept_copy",
        "`discover`'s line names `delegate`'s 3 seconds, not the 15 it waited",
        r"`discover`'s line did not name the 15 seconds it waited",
        [(ORG_PY, "    first = briefing_said(org, how, document, now, bound=bound)\n",
          "    first = briefing_said(org, how, document, now)\n")]),
    Mutation(
        f"{_T17}skills_install_{_T17_FEW}lays_a_briefing_that_comes_after_a_few_seconds",
        "`skills install` waits only `delegate`'s 3 seconds for the live read",
        r"`skills install` did not wait its own bound for a briefing that came after a few seconds",
        [(SKILLS_PY_FOR_TEAM_17, _THE_PLANNING_BOUND, "        bound = organisations.BRIEFING_BOUND\n")]),
    Mutation(
        f"{_T17}skills_install_does_not_wait_past_the_bound_and_lays_the_kept_copys_guidance",
        "`skills install`'s line names `delegate`'s 3 seconds, not the 15 it waited",
        r"`skills install`'s line did not name the 15 seconds it waited",
        [(SKILLS_PY_FOR_TEAM_17, "        said = [organisations.briefing_said(org, how, document, bound=bound)]\n",
          "        said = [organisations.briefing_said(org, how, document)]\n")]),
]

# --- the floors an organisation pins (TEAM-5; the night round of 2026-10-18; the founder's 6.1 and 6.2) -----
#
# The waiver floor is read at the merge before the waiver is honoured and refused from ONE site,
# `floors.stop`, raised by `merge._the_floors_on_this_waiver`; a merge under a named floor's permission
# carries the floor's sentence and the briefing's counter. The sandboxed floor raises an open project's run in
# `delegate._raised_by_a_floor` and says so; with no sandbox here, SAFE-3's words name it.
TEAM_5_FLOORS = _where("test_team_5_floors_guarantees.py")
GUARANTEE_FILES += (TEAM_5_FLOORS,)
FLOORS_PY = "src/routemark/floors.py"

MUTATIONS += [
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_waiver_under_a_floor_that_allows_nobody_is_refused_and_nothing_is_merged_"
        "or_recorded",
        "the floor that refuses a waiver is found and not raised: the merge goes on as if there were none",
        r"a waiver the organisation's floor allows nobody was not refused",
        [(MERGE_PY, "    raise floors.stop(org, refusing, verdict, waiving)\n", "    return said, None\n")]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_waiver_by_a_name_the_floor_does_not_list_is_refused_and_the_copy_is_said",
        "a named floor's list is not read: any name may waive",
        r"a waiver by a name the floor does not list was not refused",
        [(FLOORS_PY, '        floor["allow"] == NOBODY or not any(_the_same_name(by, listed) for listed in floor["names"]))\n',
          '        floor["allow"] == NOBODY)\n')]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_waiver_by_a_name_the_floor_does_not_list_is_refused_and_the_copy_is_said",
        "no fallback at the merge: a service that does not answer leaves no floor, the kept copy unread",
        r"a waiver by a name the floor does not list was not refused",
        [(MERGE_PY, "            document, how = organisations.briefing(org), answer\n",
          "            document, how = None, answer\n")]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_waiver_by_a_name_the_floor_lists_merges_with_the_floor_on_the_merge_fact",
        "the merge under a floor's permission does not carry the floor on its fact",
        r"the merge under the floor's permission does not carry its sentence",
        [(MERGE_PY, '              "waiver": waiver, "cleared": cleared, **(floor or {})}\n',
          '              "waiver": waiver, "cleared": cleared}\n')]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_waiver_by_a_name_the_floor_lists_merges_with_the_floor_on_the_merge_fact",
        "a name is matched exactly: one on the list typed with a space or in another case is refused",
        r"a waiver by a name the floor lists did not merge",
        [(FLOORS_PY, "    return given.strip().casefold() == listed.strip().casefold()\n",
          "    return given == listed\n")]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_with_no_copy_and_no_answer_there_is_no_floor_and_the_waiver_merges_as_today",
        "with no copy and no answer the merge says nothing of the floor that is not there",
        r"no floor on the machine was not said",
        [(MERGE_PY, "        if document is None:\n            return nothing, None\n",
          "        if document is None:\n            return [], None\n")]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_sandboxed_floor_launches_an_open_projects_run_sandboxed_and_says_why",
        "the raise is said and not made: the run goes out open",
        r"an open project's run under a sandboxed floor was not launched sandboxed",
        [(DELEGATE_PY, '    return dataclasses.replace(chosen, containment="sandboxed"), because\n',
          "    return chosen, because\n")]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_sandboxed_floor_launches_an_open_projects_run_sandboxed_and_says_why",
        "the raise is made and not said",
        r"the raise was not said in the organisation's words",
        [(DELEGATE_PY, '    say(line)\n    return dataclasses.replace(chosen, containment="sandboxed"), because\n',
          '    return dataclasses.replace(chosen, containment="sandboxed"), because\n')]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_sandboxed_floor_launches_an_open_projects_run_sandboxed_and_says_why",
        "the raise is said without its network sentence (J9, the founder's A of 2026-11-03)",
        r"the raise did not say its network is open, as on every sandboxed project",
        [(FLOORS_PY, '            "project\'s file says open, so the delegate runs sandboxed. Its network is open, as on every '
                     'sandboxed "\n            "project.")\n',
          '            "project\'s file says open, so the delegate runs sandboxed.")\n')]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_with_no_sandbox_here_a_run_a_floor_raised_meets_safe_3_naming_the_floor",
        "SAFE-3's words do not name the floor that raised the run",
        r"SAFE-3's words did not name the floor that raised the run",
        [(SANDBOX_PY, '            + (f"{because} " if because else "")\n', '            + ""\n')]),
    Mutation(
        f"{TEAM_5_FLOORS}::test_team_5_a_run_a_floor_raised_is_judged_sandboxed_so_its_check_cannot_read_outside",
        "judge reads the project's file alone: a run a floor raised is judged in the open",
        r"the check of a run a floor raised read a file outside the copy at judge time",
        [(JUDGE_PY, "    fenced = checked_fenced(chosen, run_id, account)\n",
          '    fenced = chosen.containment == "sandboxed"\n')]),
]

# --- the harness's background service file, denied inside its granted settings (SAFE-1; the fix pass of the night
# round of 2026-10-18, from MEASURE-PA.md): the profile grants the settings directory and then denies the file the
# adapter names, by name, after the grants (the later rule wins).
SAFE_1_SERVICE_FILE = _where("test_safe_1_service_file_guarantees.py")
GUARANTEE_FILES += (SAFE_1_SERVICE_FILE,)

MUTATIONS += [
    Mutation(
        f"{SAFE_1_SERVICE_FILE}::test_safe_1_a_sandboxed_delegate_reads_the_harness_settings_but_not_its_background_"
        "services_file",
        "the profile writes no deny line for a file the adapter names: the granted directory lets it be read",
        r"a sandboxed delegate read the harness's background service file",
        [(SANDBOX_PY, '        *(f"(deny file-read* (literal {_quoted(path)}){_marked(mark)})" for path in unreadable),\n', "")]),
    Mutation(
        f"{SAFE_1_SERVICE_FILE}::test_safe_1_a_sandboxed_run_starts_a_private_server_where_the_harness_has_one_and_"
        "an_open_run_as_before",
        "the adapter leaves the private server out: a sandboxed run starts the user's background service",
        r"a sandboxed run was not started with a private server of its own",
        [(OPENCODE_PY, '    private = ["--standalone"] if sandboxed else []\n', "    private = []\n")]),
    Mutation(
        f"{SAFE_1_SERVICE_FILE}::test_safe_1_a_sandboxed_run_starts_a_private_server_where_the_harness_has_one_and_"
        "an_open_run_as_before",
        "delegate does not tell the adapter the run is fenced",
        r"a sandboxed run was not started with a private server of its own",
        [(DELEGATE_PY, '**({"sandboxed": True} if private else {}),\n', "\n")]),
    Mutation(
        f"{SAFE_1_SERVICE_FILE}::test_safe_1_a_sandboxed_run_starts_a_private_server_where_the_harness_has_one_and_"
        "an_open_run_as_before",
        "the harness's help is not asked: every sandboxed run is given the private server, an older harness too",
        r"a sandboxed run on a harness whose help names no private server was given one",
        [(DELEGATE_PY, '            private = fenced and bool(reach.get("standalone"))\n',
          "            private = fenced\n")]),
    Mutation(
        f"{SAFE_1_SERVICE_FILE}::test_safe_1_a_sandboxed_run_starts_a_private_server_where_the_harness_has_one_and_"
        "an_open_run_as_before",
        "the adapter's answer never says the harness has a private server, whatever its help names",
        r"a sandboxed run was not started with a private server of its own",
        [(OPENCODE_PY, '    private = "--standalone" in (ask([executable, "run", "--help"]) or "")\n',
          "    private = False\n")]),
]

# --- the proxy for API keys (ROU-186; SETUP-2's one exception as the founder reworded it, 2026-10-19) ---------
#
# A sandboxed delegate is given the attempt's pass where the key would be (`delegate._launch` lays the proxy's
# environment over the sandbox's, `proxy.Proxy.laid_over` puts the pass in the key's place); the proxy connects
# to its one upstream and names it as the host whatever the request says; a request without the pass is refused
# and nothing goes on; what the harness is told of a failure has the key taken out (two copies: by its value,
# and the remover after it); the proxy is stopped when the harness is done, however it ends. What the provider
# answers comes back with the pass where the key was, in each of the places it can carry it (the status line's
# reason, a header's name, a header's value, the body, whose end is held between pieces where it could be the
# start of the key), each its own row; the request asks for an answer the proxy can read, and one that comes
# compressed all the same, or with a transfer coding other than plain chunks, is refused (a row each).
SETUP_2_PROXY = _where("test_setup_2_proxy_guarantees.py")
GUARANTEE_FILES += (SETUP_2_PROXY,)
PROXY_PY = "src/routemark/proxy.py"
_P = f"{SETUP_2_PROXY}::test_setup_2_"

MUTATIONS += [
    Mutation(
        f"{_P}a_sandboxed_delegates_environment_holds_the_pass_never_the_key",
        "the proxy's environment is never laid over the delegate's: the exported key goes into the sandbox",
        r"the key is in a sandboxed pi delegate's environment",
        [(DELEGATE_PY, "            environment = keyed.laid_over(environment)\n", "            pass\n")]),
    Mutation(
        f"{_P}a_sandboxed_delegates_environment_holds_the_pass_never_the_key",
        "the proxy's environment keeps the key in its variable instead of the pass",
        r"the key is in a sandboxed pi delegate's environment",
        [(PROXY_PY, "        laid[self.variable] = self.the_pass\n", "")]),
    Mutation(
        f"{_P}the_proxy_forwards_only_to_its_one_upstream_whatever_host_or_path_the_request_names",
        "the proxy connects to the host the request names instead of its one upstream",
        r"the proxy connected somewhere other than its one upstream",
        [(PROXY_PY, "        connection = proxy.connect(proxy.host, proxy.upstream_port)\n",
          '        connection = proxy.connect(self.headers.get("Host", proxy.host).split(":")[0], proxy.upstream_port)\n')]),
    Mutation(
        f"{_P}the_proxy_forwards_only_to_its_one_upstream_whatever_host_or_path_the_request_names",
        "the request goes on naming the host the delegate gave it, not the upstream",
        r"the request went on naming a host other than the upstream",
        [(PROXY_PY, '            connection.putheader("Host", proxy.host_header)\n',
          '            connection.putheader("Host", self.headers.get("Host") or proxy.host_header)\n')]),
    Mutation(
        f"{_P}a_request_without_this_runs_pass_is_refused_and_nothing_is_forwarded",
        "the pass is not checked: any request that reaches the loopback port goes on to the provider",
        r"a request without this run's pass was not refused",
        [(PROXY_PY, "        if len(given) != 1 or not hmac.compare_digest(given[0].encode(), expected.encode()):\n",
          "        if False:\n")]),
    Mutation(
        f"{_P}after_a_run_the_keys_value_is_in_no_file_under_the_state_home_the_run_or_the_working_area",
        "what the harness is told of a failure keeps the key, both copies: by its value, and the remover",
        r"the key's value is in a file under the state home, the run or the working area",
        [(PROXY_PY, '            text = text.replace(value, "[removed]").replace(repr(value)[1:-1], "[removed]")\n',
          "            pass\n"),
         (PROXY_PY, "        return credentials.redact(text)\n", "        return text\n")]),
    Mutation(
        f"{_P}the_proxy_is_gone_when_the_run_ends",
        "the proxy is not stopped when the harness is done: it outlives the run",
        r"the proxy is still listening after the run ended",
        [(DELEGATE_PY, "    try:\n        yield made\n    finally:\n        made.stop()\n", "    yield made\n")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "the status line's reason is passed back as the provider wrote it, the key in it",
        r"the key reached the harness in the answer's status line",
        [(PROXY_PY, "        self.send_response_only(answer.status, _unkeyed(answer.reason, keys, proxy.the_pass))\n",
          "        self.send_response_only(answer.status, answer.reason)\n")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "the answer's header values are passed back as the provider wrote them, the key in them",
        r"the key reached the harness in the answer's headers",
        [(PROXY_PY, "            self.send_header(_unkeyed(name, keys, proxy.the_pass), _unkeyed(value, keys, proxy.the_pass))\n",
          "            self.send_header(_unkeyed(name, keys, proxy.the_pass), value)\n")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "the answer's header names are passed back as the provider wrote them, the key in one",
        r"the key reached the harness in a header's name",
        [(PROXY_PY, "            self.send_header(_unkeyed(name, keys, proxy.the_pass), _unkeyed(value, keys, proxy.the_pass))\n",
          "            self.send_header(name, _unkeyed(value, keys, proxy.the_pass))\n")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "the answer's body is passed back as the provider wrote it, the key in it",
        r"the key reached the harness in the answer's body",
        [(PROXY_PY, "            joined = joined.replace(value, self._pass)\n", "            pass\n")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "nothing of a piece is held for the next one: a key cut between two pieces goes back whole",
        r"the key reached the harness in the answer's body",
        [(PROXY_PY, "        cut = len(joined) - self._could_start_the_key(joined)\n", "        cut = len(joined)\n")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "the request goes on asking for the encodings the harness asked for, not identity",
        r"the provider's answer did not come back as it was sent, with the pass where the key was",
        [(PROXY_PY, '_SET_HERE = frozenset({"host", "content-length", "accept-encoding"})\n',
          '_SET_HERE = frozenset({"host", "content-length"})\n'),
         (PROXY_PY, '            connection.putheader("Accept-Encoding", "identity")  # so the answer can be read for '
                    'the key\n', "")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "an answer that comes compressed all the same is passed back, unread",
        r"the key reached the harness inside an answer still compressed",
        [(PROXY_PY, '    if any(coding not in _READABLE for coding in _codings(answer, "Content-Encoding")):\n',
          "    if False:\n")]),
    Mutation(
        f"{_P}an_answer_that_carries_the_key_reaches_the_harness_without_it",
        "an answer sent with a transfer coding other than plain chunks is passed back, unread",
        r"the key reached the harness inside an answer with a transfer coding",
        [(PROXY_PY, '    return not transfer or (transfer == ["chunked"] and answer.chunked)\n', "    return True\n")]),
]

# --- the proxy way for OpenCode by a variable, its count, and `try` through it (ROU-200; the founder's 2 A of
# 2026-10-30: "the OpenCode proxy way for the Kimi coding plan, measured and never trusted") -------------------
#
# A sandboxed OpenCode delegate is given the pass (`delegate._launch` lays `Proxy.laid_over`) and the provider's
# address in the variable its adapter names (`Proxy.point`, laid over with the pass; given by `delegate.
# _the_key_kept_outside`); the provider's answer comes back with the pass where the key was. The proxy counts what
# it carried and what it did not (`Proxy._count`, two places); the run keeps the count (`delegate._carry_out`) and
# says it with its facts (`progress._the_evidence` carries it, `evidence_said` says it through `proxy_said`, zero in
# its own words). A trial on a project that is not open goes through the proxy the same way (`trial._the_way_laid`,
# the pass and the address) and says whether its request came through (`trial.proxy_said`, printed by `cli._try`).
SETUP_2_OPENCODE_PROXY = _where("test_setup_2_opencode_proxy_guarantees.py")
GUARANTEE_FILES += (SETUP_2_OPENCODE_PROXY,)
TRIAL_PY = "src/routemark/trial.py"
_PO = f"{SETUP_2_OPENCODE_PROXY}::test_setup_2_"
_POINTED = '                made.point({name: give(address) for name, give in way.get("environment", {}).items()})\n'

MUTATIONS += [
    Mutation(
        f"{_PO}a_sandboxed_opencode_delegate_sees_the_pass_as_its_only_key_and_the_key_is_in_no_file",
        "the proxy's environment is never laid over the OpenCode delegate's: the exported key goes into the sandbox",
        r"the key is in a sandboxed opencode delegate's environment",
        [(DELEGATE_PY, "            environment = keyed.laid_over(environment)\n", "            pass\n")]),
    Mutation(
        f"{_PO}a_sandboxed_opencode_delegate_sees_the_pass_as_its_only_key_and_the_key_is_in_no_file",
        "the provider's address is never put in the variable the adapter names",
        r"the opencode delegate was not pointed at the proxy",
        [(DELEGATE_PY, _POINTED, "                pass\n")]),
    Mutation(
        f"{_PO}a_sandboxed_opencode_delegate_sees_the_pass_as_its_only_key_and_the_key_is_in_no_file",
        "the variables naming the proxy's address are kept but never laid over the launch",
        r"the opencode delegate was not pointed at the proxy",
        [(PROXY_PY, "        laid.update(self._pointed)\n", "")]),
    Mutation(
        f"{_PO}a_sandboxed_opencode_delegate_sees_the_pass_as_its_only_key_and_the_key_is_in_no_file",
        "the provider's answer is passed back as it was written, the key in its body",
        r"the key's value is in a file under the state home, the run or the working area",
        [(PROXY_PY, "            joined = joined.replace(value, self._pass)\n", "            pass\n")]),
    Mutation(
        f"{_PO}the_proxys_count_is_written_on_the_run_and_said_with_its_facts",
        "a request the proxy sent on is not counted",
        r"the proxy's count was not written on the run",
        [(PROXY_PY, "            proxy._count(carried=True)  # it has gone to the upstream, whatever comes back\n", "")]),
    Mutation(
        f"{_PO}the_proxys_count_is_written_on_the_run_and_said_with_its_facts",
        "a request without the pass is refused and not counted",
        r"the proxy's count was not written on the run",
        [(PROXY_PY, "            proxy._count(carried=False)\n            self._answer(403, \"Routemark's proxy refused "
                    "this request",
          "            self._answer(403, \"Routemark's proxy refused this request")]),
    Mutation(
        f"{_PO}the_proxys_count_is_written_on_the_run_and_said_with_its_facts",
        "the count is never written on the run",
        r"the proxy's count was not written on the run",
        [(DELEGATE_PY, '            account["proxy"] = _the_proxy_kept(keyed, _the_way_through_the_proxy(adapter, '
                       'account["provider"]))\n', "            pass\n")]),
    Mutation(
        f"{_PO}the_proxys_count_is_written_on_the_run_and_said_with_its_facts",
        "the run's facts never say the count",
        r"the proxy's count was not said with the run's facts",
        [(PROGRESS_PY, '    lines += proxy_said(told.get("proxy"), told.get("harness"), told.get("version"))\n', "")]),
    Mutation(
        f"{_PO}the_proxys_count_is_written_on_the_run_and_said_with_its_facts",
        "the facts `progress` reads off the record leave the count out",
        r"the proxy's count was not said with the run's facts",
        [(PROGRESS_PY, '        "proxy": account.get("proxy"),\n', "")]),
    Mutation(
        f"{_PO}the_proxys_count_is_written_on_the_run_and_said_with_its_facts",
        "a count of nothing is said in no words",
        r"the proxy's count was not said with the run's facts",
        [(PROGRESS_PY, '        lines = ["No request reached the proxy: the harness did not go through it."]\n',
          "        lines = []\n")]),
    Mutation(
        f"{_PO}try_on_a_project_that_is_not_open_goes_through_the_proxy_and_says_so",
        "a trial on a project that is not open goes as on an open one",
        r"the trial did not go through the proxy",
        [(TRIAL_PY, '    contained = project is not None and projects.load(Path(project)).containment != "open"\n',
          "    contained = False\n")]),
    Mutation(
        f"{_PO}try_on_a_project_that_is_not_open_goes_through_the_proxy_and_says_so",
        "the trial's launch is given the private home without the pass",
        r"the trial did not go through the proxy",
        [(TRIAL_PY, "        yield made.laid_over(private.environment(_started_in(where))), (\n",
          "        yield private.environment(_started_in(where)), (\n")]),
    Mutation(
        f"{_PO}try_on_a_project_that_is_not_open_goes_through_the_proxy_and_says_so",
        "the trial's harness is never given the provider's address",
        r"the trial did not go through the proxy",
        [(TRIAL_PY, _POINTED, "                pass\n")]),
    Mutation(
        f"{_PO}try_on_a_project_that_is_not_open_goes_through_the_proxy_and_says_so",
        "the trial keeps no count",
        r"the trial did not say its request came through the proxy",
        [(TRIAL_PY, '        account["proxy"] = delegate._the_proxy_kept(made, way)\n', "        pass\n")]),
    Mutation(
        f"{_PO}try_on_a_project_that_is_not_open_goes_through_the_proxy_and_says_so",
        "the trial's line is never printed",
        r"the trial did not say its request came through the proxy",
        [(CLI_PY, "            print(through)\n", "            pass\n")]),
    # ROU-204, the second provider: the row is its whole mechanism (the way, the count and the words are the
    # first provider's). Taken out, Ollama Cloud's trial goes as on an open project and fails on its own
    # assertion; Kimi's, by the same test, still passes (watched when the row was written, 2026-11-02).
    Mutation(
        f"{_PO}try_on_a_project_that_is_not_open_goes_through_the_proxy_and_says_so[ollama-cloud]",
        "the OpenCode adapter has no proxy way for Ollama Cloud",
        r"the trial did not go through the proxy",
        [(OPENCODE_PY, '    "ollama-cloud": ("OLLAMA_API_KEY", "https://ollama.com", "Authorization", "Bearer ", "/v1", '
                       '"2.1.3"),\n', "")]),
]

# --- a Codex Desktop Controller's cells, read for the `cmd` string of each `exec_command` call (MEAS-7; ROU-194;
# the founder's B of 2026-10-24, and his yes of 2026-10-25 to this row) -----------------------------------------
#
# The one place a Codex tool name is mapped, `controller_usage.CODEX_TOOLS`, maps a code cell to a shell call; with
# the map empty a cell is handed back as the rollout names it and places nothing, as before the round.
MEAS_7_CELL_READING = _where("test_meas_7_cell_reading_guarantees.py")
GUARANTEE_FILES += (MEAS_7_CELL_READING,)
CONTROLLER_USAGE_PY = "src/routemark/controller_usage.py"

MUTATIONS += [
    Mutation(
        f"{MEAS_7_CELL_READING}::test_meas_7_a_cells_double_quoted_cmd_string_is_placed_as_delegating_and_names_"
        "its_run",
        "a code cell is mapped to nothing: its command strings are never read, and the turn places nothing",
        r"a cell's double-quoted cmd string was not read as the command it hands its shell",
        [(CONTROLLER_USAGE_PY, 'CODEX_TOOLS: dict[str, tuple[str, str]] = {"exec": ("Bash", "command")}\n',
          "CODEX_TOOLS: dict[str, tuple[str, str]] = {}\n")]),
]

# --- a Codex Controller's commands run through functions its session stored (MEAS-7; ROU-223, the founder's
# "Yes, build both" of 2026-12-16): read where they are written out, and no low figure where a start was missed --
MEAS_7_STORED_FUNCTION = _where("test_meas_7_stored_function_guarantees.py")
GUARANTEE_FILES += (MEAS_7_STORED_FUNCTION,)

MUTATIONS += [
    Mutation(
        f"{MEAS_7_STORED_FUNCTION}::test_meas_7_a_command_given_to_a_stored_function_is_placed_as_delegating_and_"
        "names_its_run",
        "what a cell hands its shell through a stored function is dropped, as before the round",
        r"a command given to a stored function was not read as the command it hands its shell",
        [(CONTROLLER_USAGE_PY, "                commands, unread = commands + through, unread + not_read\n", "")]),
    Mutation(
        f"{MEAS_7_STORED_FUNCTION}::test_meas_7_a_codex_task_whose_start_was_not_found_has_no_cost_of_delegating",
        "nothing looks for the command that started each attempt, so the low figure is given",
        r"a low cost of delegating was given though the start was never found",
        [("src/routemark/measure.py", "_starts_not_found(chain, [turns, *worker_turns]) if codex else 0", "0")]),
]

# --- a session read again after an idle pause (MEAS-7, the founder's "Yes, as worded" of 2026-12-16): apart from the
# figure and the remainder, for direct work too, and in the figure where the delegate was still working --------------
MEAS_7_PAUSE = _where("test_meas_7_pause_guarantees.py")
GUARANTEE_FILES += (MEAS_7_PAUSE,)

MUTATIONS += [
    Mutation(
        f"{MEAS_7_PAUSE}::test_meas_7_a_session_read_again_after_an_idle_pause_is_in_neither_the_figure_nor_the_"
        "remainder",
        "the re-read is said and still charged to the bucket the write goes to",
        r"the re-read after an idle pause is in the cost of delegating",
        [("src/routemark/measure.py", "                    share -= left_out\n", "")]),
    Mutation(
        f"{MEAS_7_PAUSE}::test_meas_7_a_reread_the_delegates_own_run_caused_stays_in_the_figure",
        "no run is asked whether it was still going when the cache ran out",
        r"the cost of waiting for the delegate was left out of the cost of delegating",
        [("src/routemark/measure.py", "        if any(_was_going(run, ran_out) for run in self.runs):\n",
          "        if False:\n")]),
    Mutation(
        f"{MEAS_7_PAUSE}::test_meas_7_the_controllers_own_direct_work_leaves_a_pause_out_by_the_same_rule",
        "a session that holds no delegation has no pause looked for in it",
        r"direct work was charged its own pause",
        [("src/routemark/measure.py", "        again = pauses.tokens(turn)\n",
          "        again = pauses.tokens(turn) if pauses.runs else 0\n")]),
]

# OBS-9 and OBS-4, a wait on several runs (ROU-198, the founder's A of 2026-10-24: "routemark wait takes --run
# more than once and returns on the first that needs the Controller"). One row: the one loop looks at the
# first-named run alone, so a run named after it that needs the Controller holds the wait to its bound.
# File, row and its place in GUARANTEE_FILES are one block, as the ones above are.
OBS_9_WAIT_MANY = _where("test_obs_9_wait_many_guarantees.py")
GUARANTEE_FILES += (OBS_9_WAIT_MANY,)

MUTATIONS += [
    Mutation(
        f"{OBS_9_WAIT_MANY}::test_obs_9_a_wait_on_two_runs_returns_for_the_one_that_needs_the_controller_though_it_"
        "was_named_second",
        "the wait on several runs looks at the first-named run alone",
        r"a wait on two runs did not return for the run whose delegate asked a question, named second",
        [(WAITING_PY, "        for run_id in run_ids:\n", "        for run_id in run_ids[:1]:\n")]),
]

# --- the image containment (ROU-200, the image round's track I; the founder's 0 A to 6 A of 2026-10-29 and 3 A,
# 4 A, 5 A of 2026-10-30) ----------------------------------------------------------------------------------------
#
# What goes in is the rig's list and nothing else (`image.Image.mounts`, `image.Image.argv`, `image.lay_out`): the
# key never by value and never inherited, the pass by name (`delegate._launch` lays the proxy over the runtime's
# command's environment); the login never; only the copy, the private home and the ask folder writable; each
# `readable` folder read-only. The self-check reads a known file of the copy (3 A) and is made before work
# (`delegate._imaged_in`). A missing runtime or image is SAFE-3's stop (`image.resolve`). A person's stop is carried
# to the container by its name (`delegate._launch`'s handler, `image.Image.stop_container`).
IMAGE_GUARANTEES = _where("test_safe_1_image_guarantees.py")
GUARANTEE_FILES += (IMAGE_GUARANTEES,)
IMAGE_PY = "src/routemark/image.py"
_I = f"{IMAGE_GUARANTEES}::test_"
# Since ROU-213 a file at the top of a settings folder that the harness does not read is masked by a second mechanism
# ("B: mask the rest"), so a login or a key file there is masked twice. A row that breaks the first mask breaks this
# one with it, or it watches a redundant copy and never fails (CLAUDE.md).
_THE_REST_NOT_MASKED = (IMAGE_PY, "                emptied += places\n", "                emptied += []\n")

MUTATIONS += [
    Mutation(
        f"{_I}safe_1_the_key_is_in_no_variable_inside_the_container_only_the_pass",
        "the container inherits the runtime's command's environment: every variable of it goes in by name",
        r"the key went into the container",
        [(IMAGE_PY, "                *self._arguments(ask, given), self.identity, os.path.basename(argv[0]), *argv[1:]]\n",
          "                *self._arguments(ask, list(environment or {})), self.identity, os.path.basename(argv[0]), "
          "*argv[1:]]\n")]),
    Mutation(
        f"{_I}safe_1_the_key_is_in_no_variable_inside_the_container_only_the_pass",
        "the proxy is never laid over the runtime's command's environment, so the container is given no pass",
        r"the container was not given the pass where the key would be",
        [(DELEGATE_PY, "        laid = keyed.laid_over(on_this_machine) if keyed is not None else dict(on_this_machine)\n",
          "        laid = dict(on_this_machine)\n")]),
    Mutation(
        f"{_I}safe_1_the_login_store_is_never_mounted",
        # Both copies together: the login is also masked wherever a mount carries it, and a runtime refuses two mounts
        # at one place, so with the first edit alone the run stops at the fence check and never reaches the assertion.
        "the harness's login goes in with its settings, and is not masked where it lands",
        r"the login store was mounted",
        [(IMAGE_PY, '    settings = tuple((str(path), inside_path(path)) for path in reach.get("settings", []))\n',
          '    settings = tuple((str(path), inside_path(path)) for path in [*reach.get("login", []), '
          '*reach.get("settings", [])])\n'),
         (IMAGE_PY, '    to_mask += [(str(login), landed) for login in reach.get("login", [])\n'
                    "                for landed in _where_it_lands(login, carried)]\n", "")]),
    Mutation(
        f"{_I}safe_1_the_model_catalogue_does_not_go_in_and_the_settings_still_do",
        "nothing the adapter names as not for an image is left out: the catalogue is mounted inside",
        r"the model catalogue went into the container",
        [(IMAGE_PY, '    left_out = [path for path in reach.get("not_in_an_image", []) if path in reach.get("settings", [])]\n',
          "    left_out = []\n")]),
    Mutation(
        f"{_I}safe_1_the_model_catalogue_does_not_go_in_and_the_settings_still_do",
        "the variable naming a file left out of an image is still set inside",
        r"the model catalogue was named inside",
        [(IMAGE_PY, '             "environment": {name: value for name, value in dict(reach.get("environment", {})).items()\n'
                    "                             if value not in left_out}}\n",
          '             "environment": dict(reach.get("environment", {}))}\n')]),
    Mutation(
        f"{_I}safe_1_a_login_under_a_settings_folder_is_masked_inside",
        "a login under a settings folder is not masked: it goes in with the settings, read-only and readable",
        r"the login under the settings folder was not masked inside",
        [(IMAGE_PY, '    to_mask += [(str(login), landed) for login in reach.get("login", [])\n'
                    "                for landed in _where_it_lands(login, carried)]\n",
          ""), _THE_REST_NOT_MASKED]),
    Mutation(
        f"{_I}safe_1_a_login_under_a_settings_folder_reached_through_a_link_is_masked_inside",
        "a login under a settings folder is not masked: it goes in with the settings, read-only and readable",
        r"the login under the settings folder, named through a link, was not masked inside",
        [(IMAGE_PY, '    to_mask += [(str(login), landed) for login in reach.get("login", [])\n'
                    "                for landed in _where_it_lands(login, carried)]\n",
          ""), _THE_REST_NOT_MASKED]),
    Mutation(
        f"{_I}safe_1_a_login_under_a_settings_folder_reached_through_a_link_is_masked_inside",
        "the login and the settings are compared as spelt, not as they really are: a link hides the login",
        r"the login under the settings folder, named through a link, was not masked inside",
        [(IMAGE_PY, "    real = os.path.realpath(str(path))\n", "    real = os.path.normpath(str(path))\n"),
         (IMAGE_PY, "        under = os.path.realpath(host)\n", "        under = os.path.normpath(host)\n"),
         _THE_REST_NOT_MASKED]),
    Mutation(
        f"{_I}safe_1_the_service_file_is_masked_when_it_is_there_and_said_unmasked_when_it_is_not",
        "a file to mask is masked whether it is on the machine or not: under the read-only settings the runtime "
        "cannot make its mount point, and no container starts",
        r"an absent service file was masked under the read-only settings",
        [(IMAGE_PY, "    masked = tuple(dict.fromkeys(inside for host, inside in to_mask if os.path.lexists(host)))\n",
          "    masked = tuple(dict.fromkeys(inside for host, inside in to_mask))\n")]),
    Mutation(
        f"{_I}safe_1_the_service_file_is_masked_when_it_is_there_and_said_unmasked_when_it_is_not",
        "an absent file to mask is left out and never kept as unmasked",
        r"the absent service file was not kept as unmasked",
        [(IMAGE_PY, "    unmasked = tuple(dict.fromkeys(inside for host, inside in to_mask\n",
          "    unmasked = () and tuple(dict.fromkeys(inside for host, inside in to_mask\n")]),
    Mutation(
        f"{_I}safe_1_the_service_file_is_masked_when_it_is_there_and_said_unmasked_when_it_is_not",
        "an absent file to mask is never said at the start",
        r"the absent service file was not said at the start",
        [(IMAGE_PY, "    for inside in fence.unmasked:\n", "    for inside in ():\n")]),
    Mutation(
        f"{_I}safe_1_only_the_copy_the_private_home_and_the_ask_folder_go_in_read_write",
        "Routemark's state home goes in writable beside the copy",
        r"something besides the copy, the private home and the ask folder is writable inside",
        [(IMAGE_PY, "        found = [(str(self.copy), INSIDE_WORK, False), (str(self.home), INSIDE_HOME, False)]\n",
          "        found = [(str(self.copy), INSIDE_WORK, False), (str(self.home), INSIDE_HOME, False),\n"
          '                 (str(self.copy.parent.parent.parent), "/routemark-state", False)]\n')]),
    Mutation(
        f"{_I}safe_1_each_readable_folder_goes_in_read_only_at_its_own_path",
        "a readable folder goes in writable",
        r"a readable folder went in writable",
        [(IMAGE_PY, "        found += [(path, path, True) for path in self.readable if _mountable(path) and not "
                    "self.laid_over(path)]\n",
          "        found += [(path, path, False) for path in self.readable if _mountable(path) and not "
          "self.laid_over(path)]\n")]),
    # The founder's "A: the copy wins" of 2026-11-15 (ROU-213, F1): a `readable` entry at a place where a mask or a copy
    # is mounted is not mounted there, and is not said as readable.
    Mutation(
        f"{_I}safe_1_a_settings_file_listed_by_name_as_readable_is_mounted_once_there_as_the_copy",
        "a readable entry is mounted at its own path even where a mask or a copy is: two mounts at one place",
        r"two mounts at one place inside",
        [(IMAGE_PY, "        return place in self.places_laid_over()\n", "        return False\n")]),
    Mutation(
        f"{_I}safe_1_a_file_masked_and_listed_by_name_as_readable_is_mounted_once_there_empty",
        "a readable entry is mounted at its own path even where a mask is: two mounts at one place",
        r"two mounts at one place inside",
        [(IMAGE_PY, "        return place in self.places_laid_over()\n", "        return False\n")]),
    Mutation(
        f"{_I}safe_1_a_readable_entry_that_is_a_link_to_the_settings_file_is_mounted_once_there_as_the_copy",
        "a readable entry that is a link is mounted at its own path even where the copy is: two mounts at one place",
        r"two mounts at one place inside",
        [(IMAGE_PY, "        return place in self.places_laid_over()\n", "        return False\n")]),
    Mutation(
        f"{_I}safe_1_the_launchers_child_reads_back_one_mount_at_a_settings_file_listed_as_readable",
        "the fence read back for the launcher's child mounts a readable entry where the copy is: two mounts at one place",
        r"two mounts at one place inside",
        [(IMAGE_PY, "        return place in self.places_laid_over()\n", "        return False\n")]),
    Mutation(
        f"{_I}safe_1_a_settings_file_listed_as_readable_goes_in_once_as_the_copy_and_is_not_said_readable",
        "the start line lists every readable entry, the one the copy is mounted over included",
        r"the start line lists the settings file as readable",
        [(IMAGE_PY, "    readable = [path for path in readable if not fence.laid_over(path)]  # as `mounts` leaves them out\n",
          "    readable = list(readable)\n")]),
    # The key round, track A (the founder's K1 of 2026-11-10: "A, mask it"): the adapter states the key files its
    # settings name and the image fence masks each one a mount carries; the start line names the file, never its
    # contents; a key typed into the settings is said by its provider's name, and left out of the copy that goes in
    # (ROU-213, the founder's "C: keep them out").
    Mutation(
        f"{_I}safe_1_a_key_file_the_settings_name_is_masked_inside",
        "a key file the settings name is not masked: it goes in with the settings, read-only and readable",
        r"the key file the settings name was not masked inside",
        [(IMAGE_PY, "    to_mask += keys\n", ""), _THE_REST_NOT_MASKED]),
    Mutation(
        f"{_I}safe_1_a_key_file_the_settings_name_is_masked_inside",
        "the adapter never names its settings files, so none is read for a key file",
        r"the key file the settings name was not masked inside",
        [(OPENCODE_PY, '              "settings_files": [f"{config}/{name}" for name in SETTINGS_FILES],\n',
          '              "settings_files": [],\n'), _THE_REST_NOT_MASKED]),
    Mutation(
        f"{_I}safe_1_a_key_file_the_settings_name_is_masked_inside",
        "the settings files are never read for a key file",
        r"the key file the settings name was not masked inside",
        [(IMAGE_PY, "    named = keys_the_settings_name(reach, keys_named, documents)\n",
          '    named = {"key_files": [], "typed_keys": [], "mcp_values": [], "settings_unread": []}\n'),
         _THE_REST_NOT_MASKED]),
    # The key round's fix pass (Codex's finding 1, P0): a file two mounts carry is masked at EVERY place, never the
    # first alone. One function finds the places for the service file, a login and a key file alike.
    Mutation(
        f"{_I}safe_1_a_key_file_two_mounts_carry_is_masked_at_both_places_inside",
        "a file to mask is masked at the first place a mount carries it only: the second mount carries it readable",
        r"the key file two mounts carry was not masked at every place inside",
        [(IMAGE_PY, "    return list(dict.fromkeys(places))\n", "    return places[:1]\n")]),
    Mutation(
        f"{_I}safe_1_the_start_line_names_the_key_file_and_never_its_contents",
        "the key file masked is never said at the start",
        r"the start line did not name the key file",
        [(IMAGE_PY, "    keys = [KEY_FILE_MASKED.format(path=_as_data(host, None)) for host in dict.fromkeys(\n",
          "    keys = [] if True else [KEY_FILE_MASKED.format(path=_as_data(host, None)) for host in dict.fromkeys(\n")]),
    Mutation(
        f"{_I}safe_1_a_key_typed_into_the_settings_is_said_left_out_and_its_value_is_in_no_line",
        "a key typed into the settings is never said at the start",
        r"the key in the settings was not said as left out",
        [(IMAGE_PY, "    keys += [KEY_IN_THE_SETTINGS.format(", "    keys += [] and [KEY_IN_THE_SETTINGS.format(")]),
    Mutation(
        f"{_I}safe_1_a_key_typed_into_the_settings_is_said_left_out_and_its_value_is_in_no_line",
        "the adapter never notes a key typed into its settings",
        r"the key in the settings was not said as left out",
        [(OPENCODE_PY, "            typed.append(_a_name_to_print(provider))\n", "            pass\n")]),
    # The MCP values round (the founder's Q1 of 2026-11-12, "A, say them"): an MCP server whose headers or environment
    # hold written text is noted by the adapter and said, in one sentence, at the start; never a value.
    Mutation(
        f"{_I}safe_1_an_mcp_servers_values_typed_into_the_settings_are_said_left_out_and_in_no_line",
        "an MCP server's values written into the settings are never said at the start",
        r"the MCP servers' values in the settings were not said as left out",
        [(IMAGE_PY, "    keys += [MCP_VALUES_IN_THE_SETTINGS.format(",
          "    keys += [] and [MCP_VALUES_IN_THE_SETTINGS.format(")]),
    Mutation(
        f"{_I}safe_1_an_mcp_servers_values_typed_into_the_settings_are_said_left_out_and_in_no_line",
        "the adapter never notes an MCP server whose values are written into its settings",
        r"the MCP servers' values in the settings were not said as left out",
        [(OPENCODE_PY, "    written = [_a_name_to_print(server) for server, entry in (",
          "    written = [] and [_a_name_to_print(server) for server, entry in (")]),
    # Each half held on its own (Codex's finding 1 of the MCP values round): the test's settings hold one server
    # with a header and one with an environment value, so a loop that reads one part alone names one server.
    Mutation(
        f"{_I}safe_1_an_mcp_servers_values_typed_into_the_settings_are_said_left_out_and_in_no_line",
        "the adapter reads an MCP server's headers alone: a value written in its environment is never noted",
        r"the MCP servers' values in the settings were not said as left out",
        [(OPENCODE_PY, '_written_as_text(value) for part in ("headers", "environment")\n',
          '_written_as_text(value) for part in ("headers",)\n')]),
    Mutation(
        f"{_I}safe_1_an_mcp_servers_values_typed_into_the_settings_are_said_left_out_and_in_no_line",
        "the adapter reads an MCP server's environment alone: a value written in a header is never noted",
        r"the MCP servers' values in the settings were not said as left out",
        [(OPENCODE_PY, '_written_as_text(value) for part in ("headers", "environment")\n',
          '_written_as_text(value) for part in ("environment",)\n')]),
    # The settings round (ROU-213; the founder's "C: keep them out" of 2026-11-13, "B: mask the rest", "A: it fits"
    # and "B: mask it whole" of 2026-11-14): the settings go in as a copy without the typed values, laid at every place
    # a mount carries them; every other file at the folder's top reads as empty; one not read to its shape too.
    Mutation(
        f"{_I}safe_1_a_typed_key_and_an_mcp_value_are_in_no_file_mounted_at_the_settings_place",
        "the copy is not laid: the user's own settings file is mounted over its own place",
        r"the user's own settings file went in at",
        [(IMAGE_PY, "        copies += [(written, place) for place in places]\n",
          "        copies += [(path, place) for place in places]\n")]),
    Mutation(
        f"{_I}safe_1_a_typed_key_and_an_mcp_value_are_in_no_file_mounted_at_the_settings_place",
        "the adapter's copy leaves a provider's typed key in",
        r"a typed value is in the file mounted at",
        [(OPENCODE_PY, '            del options["apiKey"]\n', "            pass\n")]),
    Mutation(
        f"{_I}safe_1_a_typed_key_and_an_mcp_value_are_in_no_file_mounted_at_the_settings_place",
        "the adapter's copy leaves an MCP server's typed values in",
        r"a typed value is in the file mounted at",
        [(OPENCODE_PY, "                del values[name]\n", "                pass\n")]),
    Mutation(
        f"{_I}safe_1_the_settings_copy_is_laid_at_every_place_a_mount_carries_the_settings",
        "the copy is laid at the first place a mount carries the settings only: the second shows the user's own file",
        r"nothing is laid over the settings file at",
        [(IMAGE_PY, "        copies += [(written, place) for place in places]\n",
          "        copies += [(written, place) for place in places[:1]]\n")]),
    Mutation(
        f"{_I}safe_1_a_backup_of_the_settings_beside_them_reads_as_empty_at_every_place",
        "the other files at the top of the settings folder are not masked",
        r"the backup of the settings is readable at",
        [(IMAGE_PY, "                emptied += places\n", "                emptied += []\n")]),
    Mutation(
        f"{_I}safe_1_a_backup_of_the_settings_beside_them_reads_as_empty_at_every_place",
        "a file to mask is masked at the first place a mount carries it only: the second mount carries it readable",
        r"the backup of the settings is readable at",
        [(IMAGE_PY, "    return list(dict.fromkeys(places))\n", "    return places[:1]\n")]),
    Mutation(
        f"{_I}safe_1_a_settings_file_that_cannot_be_read_is_masked_whole",
        "a settings file that cannot be read to its shape is not masked: it goes in as it is",
        r"a settings file not read was not masked at",
        [(IMAGE_PY, "    for path in [*unread, *uncopied]:\n", "    for path in [*uncopied]:\n")]),
    Mutation(
        f"{_I}safe_1_agents_md_and_a_sub_folder_go_in_as_they_are",
        "the adapter's list leaves out the rules file the harness reads at the top of its folder",
        r"AGENTS.md, which the harness reads, did not go in as it is",
        [(OPENCODE_PY, 'READ_AT_THE_TOP = (*SETTINGS_FILES, "AGENTS.md")\n', "READ_AT_THE_TOP = (*SETTINGS_FILES,)\n")]),
    # Both copies of "a folder goes in as it is" at once: the folder test and the real-file test that also refuses one.
    Mutation(
        f"{_I}safe_1_agents_md_and_a_sub_folder_go_in_as_they_are",
        "a folder at the top of the settings folder is masked like a file",
        r"skills, which the harness reads, did not go in as it is",
        [(IMAGE_PY, "            real = None if name in reads or os.path.isdir(entry) else _a_file_to_empty(entry)\n",
          "            real = None if name in reads else os.path.realpath(entry)\n")]),
    Mutation(
        f"{_I}safe_1_the_users_settings_file_is_byte_for_byte_what_it_was",
        "the copy without the typed values is written over the user's own settings file",
        r"the user's own settings file was written",
        [(IMAGE_PY, '        written = _a_copy_written(box, run_id, f"copy-{at}.json", without_typed(document))\n',
          "        written = path if Path(path).write_text(json.dumps(without_typed(document))) else None\n")]),
    Mutation(
        f"{_I}safe_1_the_launchers_child_mounts_the_same_settings_copy",
        "the launcher's child does not read the copies back: the user's own settings file shows in its place",
        r"nothing is laid over the settings file at",
        [(IMAGE_PY, '    copies = tuple((str(_the_copies_of(box, run_id) / name), inside) for name, inside in '
                    'data.get("copies", []))\n', "    copies = ()\n")]),
    # The founder's K2 of 2026-11-10 ("A, stop and say"): the fence check's one probe line says whether the image
    # holds the harness's command, and an absent one is a Problem that takes the attempt back.
    Mutation(
        f"{_I}safe_2_a_harness_the_image_does_not_hold_is_stopped_and_the_attempt_taken_back",
        "a harness the image does not hold is not stopped: the run starts and fails inside",
        r"a harness the image does not hold was not stopped",
        [(IMAGE_PY, "        raise Problem(*_holds_no(fence, said or fence.harness, because))\n", "        pass\n")]),
    Mutation(
        f"{_I}safe_2_a_harness_the_image_does_not_hold_is_stopped_and_the_attempt_taken_back",
        "the fence check never asks whether the image holds the harness's command",
        r"a harness the image does not hold was not stopped",
        [(IMAGE_PY, 'if [ -z "$9" ]; then :; elif command -v "$9" >/dev/null 2>&1; then say harness present; else say '
                    "harness absent; fi\n", "")]),
    # The key round's fix pass (Codex's finding 4): K2's "taken back" is the whole attempt, the working box and its ask
    # folder with the record, by the clean-up in `_imaged_in`'s `except`. That clause is shared: it also takes back an
    # attempt the image's SAFE-2 and SAFE-3 stops end (an unmet fence, a copy not visible inside), so this row guards
    # theirs too, through K2's test.
    Mutation(
        f"{_I}safe_2_a_harness_the_image_does_not_hold_is_stopped_and_the_attempt_taken_back",
        "an image attempt that is stopped before anything starts leaves its working box and its ask folder behind",
        r"the working box this attempt made was not taken back",
        [(DELEGATE_PY, "        if new:\n            shutil.rmtree(box, ignore_errors=True)\n"
                       "        elif asking is not None:\n"
                       "            shutil.rmtree(asking, ignore_errors=True)  # this attempt's own, made here\n"
                       "            shutil.rmtree(image._the_copies_of(box.resolve(), record_dir.name), "
                       "ignore_errors=True)  # so are these\n",
          "        if False:\n            pass\n")]),
    Mutation(
        f"{_I}safe_2_a_harness_the_image_does_not_hold_is_stopped_through_the_launcher_too",
        "the launcher never hands back whether the image holds the harness: the run starts and fails inside",
        r"a harness the image does not hold was not stopped",
        [("src/routemark/launcher.py",
          '            "version": said if isinstance(said, str) else None, "harness": a_holding(reply.get("harness"))}\n',
          '            "version": said if isinstance(said, str) else None, "harness": None}\n')]),
    Mutation(
        f"{_I}safe_2_a_copy_the_runtime_does_not_share_is_refused_before_anything_is_started",
        "the self-check never compares a known file of the copy with the outside: an empty /work is caught, if at "
        "all, by the write probe alone, and as SAFE-2's stop, not as the unmet floor",
        r"a copy not visible inside the container was not refused as an unmet floor",
        [(IMAGE_PY, '        if known is None or said.get("known") != expected:\n', "        if False:\n")]),
    Mutation(
        f"{_I}safe_2_a_copy_the_runtime_does_not_share_is_refused_before_anything_is_started",
        "the container is never checked before work starts",
        r"a copy not visible inside the container was not refused as an unmet floor",
        [(DELEGATE_PY, '        held["unchecked"] = image.check_it_holds(fence, record_dir, probed_by=probed_by, '
                       "because=because, told=held,\n"
                       "                                                 said=said)\n",
          '        held["unchecked"] = []\n')]),
    Mutation(
        f"{_I}safe_3_a_missing_runtime_or_image_stops_from_safe_3s_site_with_the_command_filled_in",
        "whether a runtime answers is never asked",
        r"no runtime was not refused",
        [(IMAGE_PY, "    if found is None:\n        raise sandbox.safe_3(\n", "    if False:\n        raise sandbox.safe_3(\n")]),
    Mutation(
        f"{_I}safe_3_a_missing_runtime_or_image_stops_from_safe_3s_site_with_the_command_filled_in",
        "whether the image is on the runtime is never asked",
        r"an image not there was not refused",
        [(IMAGE_PY, "    if identity is None:\n", "    if False:\n")]),
    Mutation(
        f"{_I}obs_6_a_stop_stops_the_container_by_its_name",
        "a person's stop is carried to the runtime's command and not to the container",
        r"the container was not stopped by its name",
        [(DELEGATE_PY, '            _a_person_stopped_it(held["pgid"], held["harness"], held["readers"], stopped, number)\n'
                       "            the_container_stopped()\n",
          '            _a_person_stopped_it(held["pgid"], held["harness"], held["readers"], stopped, number)\n')]),
]

# --- a check that rewrote what it was checking (JUDGE-1, MERGE-1; ROU-217; the founder's 2 B and 7 A of 2026-12-02) ---
#
# `judge.Watched` is the one mechanism, called by `judge` and by merge's catch-up: after each check it compares the
# folder's files that the tree holds with what they were before it, says a change by the check's number, and after
# every check writes the folder out again from the tree when something changed. The paths are kept as
# `rewritten_by_checks`, there only when there are some; `merge._say_a_rewrite_by_the_checks` says them from the
# record, on both paths, before it lands. File, rows and its place in GUARANTEE_FILES are one block.
JUDGE_1_REWRITTEN = _where("test_judge_1_rewritten_by_checks_guarantees.py")
GUARANTEE_FILES += (JUDGE_1_REWRITTEN,)
_R = f"{JUDGE_1_REWRITTEN}::test_"

MUTATIONS += [
    Mutation(
        f"{_R}a_check_that_rewrote_a_tracked_file_is_named_on_the_judgement",
        "the comparison after each check finds nothing",
        r"assert found.get\(THE_KEY\) == \[FILE\]",
        [(JUDGE_PY, "            changed = sorted(_text(path) for path in now if now[path] != self.last.get(path))\n",
          "            changed = []\n")]),
    Mutation(
        f"{_R}judge_says_which_check_changed_which_file",
        "a check that changed a file is never said",
        r"assert f\"Check 1 changed \{FILE\}\" in told",
        [(JUDGE_PY, '                self.say(f"Check {self.number} changed {rewritten_in_words(changed)} in the folder the '
                    'checks "\n',
          '                (lambda _said: None)(f"Check {self.number} changed {rewritten_in_words(changed)} in the '
          'folder the checks "\n')]),
    Mutation(
        f"{_R}the_checks_folder_is_put_back_so_the_review_reads_what_merges",
        "the folder the checks ran in is not written out again from the judged tree",
        r"the Controller would review bytes that do not merge",
        [(JUDGE_PY, "            _export(self.store, self.tree, self.folder)\n", "            pass\n")]),
    Mutation(
        f"{_R}a_hidden_check_that_read_a_visible_checks_rewrite_is_named_too",
        "what the project's checks changed is forgotten when the hidden checks are watched",
        r"assert found.get\(THE_KEY\) == \[FILE\]",
        [(JUDGE_PY, "        for command in commands:\n            yield command\n",
          "        self.changed = set()\n        for command in commands:\n            yield command\n")]),
    Mutation(
        f"{_R}what_a_build_writes_outside_the_tree_does_not_trip_it",
        "the whole folder is compared, not only the files the judged tree holds",
        r"assert THE_KEY not in found",
        [(JUDGE_PY, "            now = _as_found(self.folder, self.entries)\n",
          "            now = _as_found(self.folder, {**self.entries, **copy.tree_entries(\n"
          "                copy.snapshot(self.folder, self.store), cwd=self.store, GIT_DIR=str(self.store))})\n")]),
    Mutation(
        f"{_R}checks_that_change_nothing_leave_no_key",
        "the key is written on every judgement, empty or not",
        r"assert THE_KEY not in found",
        [(JUDGE_PY, "    if rewritten:\n        judgement[\"rewritten_by_checks\"] = rewritten\n",
          "    if True:\n        judgement[\"rewritten_by_checks\"] = rewritten\n")]),
    Mutation(
        f"{_R}the_merge_says_it_again_and_adds_no_stop",
        "merge never says the rewrite from the record (both paths: the one function)",
        r"assert FILE in merged.stderr",
        [(MERGE_PY, "    if isinstance(paths, list) and paths and all(isinstance(path, str) for path in paths):\n",
          "    if False:\n")]),
    Mutation(
        f"{_R}the_catch_up_after_a_moved_branch_names_it_on_its_own_record",
        "the catch-up's record never keeps the paths",
        r"assert caught and caught.get\(THE_KEY\) == \[FILE\]",
        [(MERGE_PY, '        caught["rewritten_by_checks"] = rewritten\n', "        pass\n")]),
]

# --- a project whose commit holds a submodule entry (DELEG-12; ROU-216; the founder's 6 A and 9 A of 2026-12-02) ---
#
# Two places the stop is met and one reading under both, `copy.submodules_in`, of the commit's own tree. Before a
# delegate starts, `delegate` asks `copy.no_submodule_to_lose` of the commit the attempt's change will be read
# against, before anything is kept; at the merge, `merge._no_submodule_where_the_branch_is_now` asks it of the
# commit the branch is at, moved or not, before the review is asked for (one call, in `_merge`). File, rows and its
# place in GUARANTEE_FILES are one block.
DELEG_12 = _where("test_deleg_12_submodule_guarantees.py")
GUARANTEE_FILES += (DELEG_12,)
_S = f"{DELEG_12}::test_"
_ASKED_BEFORE_A_DELEGATE = "    copy.no_submodule_to_lose(chosen.root, read_against if isinstance(read_against, str)\n"
_ASKED_AT_THE_MERGE = ("    _no_submodule_where_the_branch_is_now(run_id, account, onto)"
                       "  # DELEG-12, moved or not, before any gate\n")
_READ_WITH_NO_REPLACEMENT = "cwd=project_root, ok=(0, 128),\n                  **NO_REPLACEMENTS)\n"
_THE_REVIEW_AFTER_A_MOVE = ("    _the_review_must_allow_this(run_id, account, judgement, accepted, waiver, clearings, "
                            "None)\n")

MUTATIONS += [
    Mutation(
        f"{_S}a_project_whose_commit_holds_a_submodule_is_refused_before_a_delegate_starts",
        "delegate never asks whether the commit holds a submodule entry",
        r"assert routemark.refused\(started\) == \"DELEG-12\"",
        [(DELEGATE_PY, _ASKED_BEFORE_A_DELEGATE,
          "    (lambda *_: None)(chosen.root, read_against if isinstance(read_against, str)\n")]),
    Mutation(
        f"{_S}the_refusal_names_every_submodule_the_commit_holds",
        "only the first submodule is named",
        r"2 submodules \(third-party/two, vendor/one\)",
        [(COPY_PY, "    return f\"{len(paths)} submodules ({', '.join(paths)})\"\n",
          "    return f\"{len(paths)} submodules ({paths[0]})\"\n")]),
    Mutation(
        f"{_S}an_entry_with_no_gitmodules_file_is_refused_too",
        "a commit is read for submodules only where the project has a .gitmodules file",
        r"assert routemark.refused\(started\) == \"DELEG-12\"",
        [(COPY_PY, "    project_root = Path(project_root)\n    if not (project_root / GIT_DIRECTORY).exists():\n"
                   "        return []\n    # The commit's own tree,",
          "    project_root = Path(project_root)\n    if not (project_root / GIT_DIRECTORY).exists() or not ("
          "project_root / \".gitmodules\").exists():\n        return []\n    # The commit's own tree,")]),
    Mutation(
        f"{_S}a_project_with_no_submodule_is_delegated_as_before",
        "every project is refused, a submodule entry or none",
        r"assert started.returncode == 0 and account",
        [(COPY_PY, "    if held:\n        it = \"the submodule\"", "    if True:\n        it = \"the submodule\"")]),
    Mutation(
        f"{_S}a_branch_that_gains_a_submodule_before_the_merge_does_not_lose_it",
        "the merge never asks whether the commit the branch moved to holds a submodule entry",
        r"assert routemark.refused\(merged\) == \"DELEG-12\"",
        [(MERGE_PY, _ASKED_AT_THE_MERGE, "")]),
    Mutation(
        f"{_S}the_merge_stop_comes_before_the_review_is_asked_for",
        "the merge asks only after the review has allowed it",
        r"assert routemark.refused\(merged\) == \"DELEG-12\"",
        [(MERGE_PY, _ASKED_AT_THE_MERGE, ""),
         (MERGE_PY, _THE_REVIEW_AFTER_A_MOVE,
          _THE_REVIEW_AFTER_A_MOVE + "    _no_submodule_where_the_branch_is_now(run_id, account, onto)\n")]),
    Mutation(
        f"{_S}a_continuation_that_would_catch_up_on_a_submodule_is_refused_before_anything_is_kept",
        "only a first attempt is asked, never a continuation",
        r"assert routemark.refused\(carried_on\) == \"DELEG-12\"",
        [(DELEGATE_PY, _ASKED_BEFORE_A_DELEGATE,
          "    (copy.no_submodule_to_lose if earlier is None else (lambda *_: None))(\n"
          "        chosen.root, read_against if isinstance(read_against, str)\n")]),
    Mutation(
        f"{_S}the_commit_read_is_the_one_the_branch_moved_to_and_not_what_is_checked_out",
        "what is checked out is read, whatever commit the chain's branch moved to",
        r"assert routemark.refused\(carried_on\) == \"DELEG-12\"",
        [(DELEGATE_PY, "    read_against = went_to[\"to\"] if went_to else (earlier or {}).get(\"start_commit\")\n",
          "    read_against = None\n")]),
    Mutation(
        f"{_S}a_run_started_before_this_stop_on_a_project_with_a_submodule_does_not_merge_it_away",
        "the merge asks only when the branch has moved",
        r"assert routemark.refused\(merged\) == \"DELEG-12\"",
        [(MERGE_PY, _ASKED_AT_THE_MERGE,
          "    if onto is not None:\n        _no_submodule_where_the_branch_is_now(run_id, account, onto)\n")]),
    # One mechanism, the commit's own tree read with no replacement ref, and a row for each way it matters.
    Mutation(
        f"{_S}a_replacement_ref_does_not_hide_a_submodule_the_commit_holds",
        "the commit is listed through a replacement ref",
        r"assert routemark.refused\(started\) == \"DELEG-12\"",
        [(COPY_PY, _READ_WITH_NO_REPLACEMENT, "cwd=project_root, ok=(0, 128))\n")]),
    Mutation(
        f"{_S}a_replacement_ref_that_holds_a_submodule_does_not_refuse_a_project_with_none",
        "the commit is listed through a replacement ref",
        r"assert routemark.refused\(started\) is None",
        [(COPY_PY, _READ_WITH_NO_REPLACEMENT, "cwd=project_root, ok=(0, 128))\n")]),
]

# --- DISC-4, the versions said side by side (ROU-220, 2026-12-09) ------------------------------------------------
#
# `report.versions_ran` reads a version off a record through `summary._a_version` in two places, the last merged
# task's and the image's, and `discover --project` prints what it hands back with no remover of its own: each
# reading is the one mechanism for its path, so each has its row, and the test's records carry the credential BARE.
DISC_4_VERSIONS = _where("test_disc_4_versions_said_guarantees.py")
GUARANTEE_FILES += (DISC_4_VERSIONS,)
REPORT_PY = "src/routemark/report.py"
_V = f"{DISC_4_VERSIONS}::test_disc_4_a_version_off_a_record_is_said_as_its_number_and_a_credential_in_it_never"
_A_RECORD_VERSION_PRINTED = "a credential in a run's recorded version was printed"

MUTATIONS += [
    Mutation(_V, "the last merged task's version is said as its record holds it, not read as a number",
             _A_RECORD_VERSION_PRINTED,
             [(REPORT_PY, '            merged_ran = _a_version(tip.get("version"))\n',
               '            merged_ran = tip.get("version")\n')]),
    Mutation(_V, "the image's version is said as the image run's record holds it, not read as a number",
             _A_RECORD_VERSION_PRINTED,
             [(REPORT_PY, '            image_ran = _a_version(account.get("version"))\n',
               '            image_ran = account.get("version")\n')]),
]

NO_MECHANISM: dict[str, str] = {}


def _the_guarantee_tests() -> list[str]:
    """Every module-level test function in tests/guarantees/, read out rather than imported."""
    import ast

    found = []
    for where in GUARANTEE_FILES:
        tree = ast.parse((REPO / where).read_text(), filename=where)
        found += [f"{where}::{node.name}" for node in tree.body
                  if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.name.startswith("test_")]
    return found


def _check_no_test_class() -> list[str]:
    """A guarantee file holds plain test functions. A test class would go uncounted here."""
    import ast

    return [f"{where} has a test class, {node.name}: these files hold plain test functions, "
            "and a class would not be counted above"
            for where in GUARANTEE_FILES
            for node in ast.parse((REPO / where).read_text(), filename=where).body
            if isinstance(node, ast.ClassDef) and node.name.startswith("Test")]


def _check_every_guarantee_has_a_row() -> list[str]:
    """No guarantee test is left out. The claim is checked, not written down."""
    covered = {mutation.test for mutation in MUTATIONS} | set(NO_MECHANISM)
    return _check_no_test_class() + [
        f"{test} has no mutation and is not in NO_MECHANISM"
        for test in _the_guarantee_tests() if test not in covered]


def _check_every_mutation_applies() -> list[str]:
    wrong = []
    for mutation in MUTATIONS:
        for where, old, _new in mutation.edits:
            found = (REPO / where).read_text().count(old)
            if found != 1:
                wrong.append(f"{where}: {found} matches (wanted exactly 1) for {mutation.what!r}")
        try:
            re.compile(mutation.expect)
        except re.error as bad:
            wrong.append(f"{mutation.test}: {mutation.expect!r} is not a regex ({bad})")
    return wrong


def _pytest(test: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-n", "0", "-x", test],
        cwd=REPO, capture_output=True, text=True, timeout=900,
    )


def _forget_the_compiled_copy(path: Path) -> None:
    """Throw away the bytecode cached beside a file this tool has just rewritten.

    Python decides a cached `.pyc` is still good from the source's SIZE and its
    modification time IN WHOLE SECONDS. This tool writes a file twice in quick
    succession -- the break, then the source back -- so both writes can land in
    the same second, and a run can then be given the bytecode of the other
    version. It happened here on 2026-09-20: a test failed against source that
    said the opposite of what was running. Everything this tool reports would
    be worthless if that were possible, so the cache goes with each write.
    """
    cache = path.parent / "__pycache__"
    if cache.is_dir():
        for compiled in cache.glob(f"{path.stem}.*.pyc"):
            compiled.unlink(missing_ok=True)


# What is on disk right now that a SIGINT or SIGTERM must put back before this
# process is allowed to end. `run` fills it while a mutation is applied and
# empties it in its own `finally`; the signal handler below reads the same
# dict, because a signal can land at any point in between -- including inside
# the subprocess call, where no ordinary `finally` in this file's own code
# would ever run for a signal whose default action is to terminate outright.
_ON_DISK_INSTEAD_OF_THE_REAL_SOURCE: dict[str, bytes] = {}


def _restore_whatever_is_still_mutated() -> None:
    for where, was in list(_ON_DISK_INSTEAD_OF_THE_REAL_SOURCE.items()):
        (REPO / where).write_bytes(was)
        _forget_the_compiled_copy(REPO / where)
        del _ON_DISK_INSTEAD_OF_THE_REAL_SOURCE[where]


def _handle_interrupt(signal_number: int, _frame: object) -> None:
    _restore_whatever_is_still_mutated()
    sys.exit(128 + signal_number)


def _install_signal_handlers() -> None:
    """SIGTERM's default action skips every `finally` in this process, so a

    mutation left on disk by a `kill` from outside would never be put back by
    `run`'s own `finally` alone. SIGINT already raises KeyboardInterrupt,
    which a `finally` does catch, but a second Ctrl-C, or one delivered while
    the interpreter is inside the subprocess call, is not guaranteed to be.
    Both are handled the same way here, restoring first and only then exiting.
    """
    signal.signal(signal.SIGINT, _handle_interrupt)
    signal.signal(signal.SIGTERM, _handle_interrupt)


def run(test: str, edits: list[tuple[str, str, str]]) -> tuple[bool, str]:
    """Apply the edits, run that one test, put the source back byte for byte."""
    saved: dict[str, bytes] = {}
    try:
        for where, old, new in edits:
            path = REPO / where
            saved.setdefault(where, path.read_bytes())
            _ON_DISK_INSTEAD_OF_THE_REAL_SOURCE[where] = saved[where]
            path.write_bytes(path.read_text().replace(old, new, 1).encode())
            _forget_the_compiled_copy(path)
        done = _pytest(test)
        return done.returncode == 0, done.stdout + done.stderr
    finally:
        for where, was in saved.items():
            (REPO / where).write_bytes(was)
            _forget_the_compiled_copy(REPO / where)
            _ON_DISK_INSTEAD_OF_THE_REAL_SOURCE.pop(where, None)


def _failing_assertion(output: str) -> str:
    lines = [line.rstrip() for line in output.splitlines()]
    source = ""
    for at, line in enumerate(lines):
        if line.startswith(">"):
            more = []
            for after in lines[at + 1:]:
                if after.startswith("E") or not after.strip():
                    break
                more.append(after.strip())
            source = " ".join([line.strip().lstrip("> ").strip(), *more])
            break
    said = next((line.strip()[1:].strip() for line in lines if line.startswith("E  ")), "")
    return re.sub(r"\s+", " ", (source + ("   ->   " + said if said else ""))) or "(nothing)"


# pytest's own summary for a run in which the one test did not run at all.
# A test can decline on a machine that will not answer something it needs --
# which processes exist, say. That is not the test passing and it is not the
# mechanism being caught: it is nothing having been checked here, and saying
# so is the whole point. Counting it either way is how a guarantee ends up
# looking guarded on a machine that never looked.
A_SKIP = re.compile(r"(?m)^\s*(?:\d+ skipped|no tests ran)")

CAUGHT, SURVIVED, NOT_CHECKED = "caught", "survived", "not checked"


def _skipped(output: str) -> bool:
    return bool(A_SKIP.search(output)) and " passed" not in output and " failed" not in output


def _verdict_on(mutation: Mutation, passed: bool, output: str) -> tuple[str, str]:
    """What this mutation showed -- caught, survived, or not checked -- and what to print."""
    if _skipped(output):
        return NOT_CHECKED, "NOT CHECKED -- the test declined to run on this machine"
    if passed:
        return SURVIVED, "SURVIVED -- the test passed with the mechanism taken out"
    if AN_ERROR.search(output):
        return SURVIVED, "SURVIVED -- pytest ERRORed (collection or setup), which catches nothing"
    if not re.search(mutation.expect, output):
        return SURVIVED, (f"SURVIVED -- it failed, but not on {mutation.expect!r}: "
                          + _failing_assertion(output)[:200])
    return CAUGHT, _failing_assertion(output)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true",
                        help="print the rows -- test, mechanism, expected assertion -- and run nothing")
    parser.add_argument("--only",
                        help="run one row only, named exactly as it prints (test::name, or the "
                             "test name alone if that is unambiguous)")
    return parser.parse_args(argv)


def _matches(mutation: Mutation, only: str) -> bool:
    return only in (mutation.test, mutation.test.split("::")[-1])


def _print_list() -> None:
    print(f"{len(MUTATIONS)} mutations:")
    for mutation in MUTATIONS:
        print(f"  {mutation.test.split('::')[-1]:<70} {mutation.what}")


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    _install_signal_handlers()

    missing = _check_every_guarantee_has_a_row()
    if missing:
        print("Refusing to start: a guarantee test has nothing here holding it.")
        for line in missing:
            print("  " + line)
        return 2

    if args.list:
        _print_list()
        return 0

    chosen = MUTATIONS
    if args.only is not None:
        chosen = [mutation for mutation in MUTATIONS if _matches(mutation, args.only)]
        if not chosen:
            print(f"Refusing to start: {args.only!r} names no row. Use --list to see them.")
            return 2

    wrong = _check_every_mutation_applies()
    if wrong:
        print("Refusing to start: a mutation no longer fits the source.")
        for line in wrong:
            print("  " + line)
        return 2
    if args.only is None:
        print(f"{len(_the_guarantee_tests())} guarantee tests, in "
              f"{', '.join(sorted({where.rsplit('/', 1)[0] for where in GUARANTEE_FILES}))}/, "
              f"every one of them with a mutation here"
              + (f" but {len(NO_MECHANISM)} with nothing to take out:" if NO_MECHANISM else "."))
        for test, why in NO_MECHANISM.items():
            print(f"  {test.split('::')[-1]}: {why}")

    # A test that declines on this machine is neither passing nor broken. It is
    # one this machine cannot check, and every mutation of it is unchecked too.
    unmutated: dict[str, str] = {}
    for mutation in chosen:
        if mutation.test not in unmutated:
            done = _pytest(mutation.test)
            unmutated[mutation.test] = (NOT_CHECKED if _skipped(done.stdout + done.stderr)
                                        else CAUGHT if done.returncode == 0 else SURVIVED)
    broken = [test for test, how in unmutated.items() if how == SURVIVED]
    if broken:
        print("Refusing to go on: these tests do not pass with the source as it stands.")
        for test in broken:
            print("  " + test)
        return 2
    declined = [test for test, how in unmutated.items() if how == NOT_CHECKED]
    print(f"{len(unmutated) - len(declined)} tests pass unmutated"
          + (f"; {len(declined)} cannot be checked on this machine and declined to run:"
             if declined else "."))
    for test in declined:
        print("  " + test.split("::")[-1])
    print()

    rows, survived, unchecked = [], [], []
    for mutation in chosen:
        passed, output = run(mutation.test, mutation.edits)
        how, said = _verdict_on(mutation, passed, output)
        name = mutation.test.split("::")[-1]
        if how == NOT_CHECKED:
            unchecked.append((name, mutation.what, said))
            print(f"not checked  {name}\n             {said}")
        elif how == SURVIVED:
            survived.append((name, mutation.what, said))
            print(f"SURVIVED  {name}\n          {said}")
        else:
            rows.append((mutation.test, mutation.what, said))
            print(f"caught    {name}")

    print(f"\n{len(chosen)} mutations, {len(rows)} caught, {len(survived)} survived, "
          f"{len(unchecked)} not checked on this machine.")
    for name, what, said in survived:
        print(f"  SURVIVED: {name} -- {what}\n            {said}")
    for name, what, said in unchecked:
        print(f"  NOT CHECKED: {name} -- {what}")
    print("\n--- the table, as markdown ---")
    print("| Test | The mechanism taken out | The assertion that failed |")
    print("|---|---|---|")
    for test, what, said in rows:
        where, name = test.split("::")
        print(f"| `{name}`<br>({where.split('/')[-1]}) | {what.replace('|', '/')} "
              f"| `{said.replace('|', chr(92) + '|')[:250]}` |")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
