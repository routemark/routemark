"""Track S, the paperwork round (2026-09-26): the shipped skill text for W (the wait), P (printed
commands and the hidden file), D (the defaults) and the skill index (the founder's decision 6).

Skill text only. Nothing in `src/routemark/*.py` changes for this file: it pins what the loop core,
`routemark-claude-code`, `routemark-codex` and `REFERENCE.md` now say, so a later change that
quietly drags the wording back to what W/P/D replaced is caught here rather than by a person
re-reading the whole skill by hand.
"""

from __future__ import annotations

from routemark import skills

LOOP = skills.packaged_dir() / "routemark"
CORE = LOOP / "SKILL.md"
REFERENCE = LOOP / "REFERENCE.md"


def _flat(path) -> str:
    return " ".join(path.read_text().split())


def _core() -> str:
    return _flat(CORE)


def _flat_text(text: str) -> str:
    return " ".join(text.split())


def _reference() -> str:
    return _flat(REFERENCE)


# --- the skill index (decision 6) ---------------------------------------------

SHIPPED_SKILLS = (
    "routemark-claude-code", "routemark-codex", "routemark-opencode", "routemark-prime", "routemark-pi",
    "routemark-setup", "routemark-fix", "routemark-skill-building", "routemark-skill-review",
)


def test_the_core_names_every_other_shipped_skill_and_says_nothing_else_by_default():
    """The review of Track S (2026-09-26): full names, not abbreviations -- a short form like
    `-claude-code` is accepted nowhere here, since it is a substring of the full name anyway and
    pinning it would let an abbreviation-only core pass."""
    text = _core()
    for name in SHIPPED_SKILLS:
        assert name in text, f"the core does not name {name!r} in full"
    assert "nothing else" in text.lower() or "at most one" in text.lower()


def test_the_core_still_forbids_reading_reference_and_names_the_cost():
    text = _core()
    assert "Do not read REFERENCE.md" in text
    assert "per call" in text


# --- Track D: discover need not run every time, and the default delegate template ---


def test_the_core_no_longer_says_discover_first_every_time():
    assert "first, every time" not in _core().lower()


def test_the_core_step_one_says_discover_only_when_nothing_has_worked_yet():
    text = _core()
    assert "nothing has worked" in text
    assert "wait for yes" in text


def test_the_core_delegate_template_does_not_require_harness_provider_model_by_default():
    """DISC-2 (the founder's decision 5, widened by the review of Track S): all three go on only
    when you are not using the delegate the record gives -- nothing has worked yet, a launch was
    refused, or the user chose another -- not only the first of those three cases."""
    text = _core()
    assert "--harness" in text and "--provider" in text and "--model" in text
    assert "whenever you are not using the delegate the record gives" in text
    assert "a launch was refused" in text and "the user chose another" in text


def test_the_core_names_hidden_estimate_and_kind_as_optional():
    text = _core()
    assert "`--hidden`" in text or "--hidden <checks>" in text
    assert "optional" in text.lower()


def test_reference_no_longer_says_discover_first_every_time():
    assert "first, every time" not in _reference().lower()


def test_reference_names_disc_2_and_the_default_combination():
    text = _reference()
    assert "DISC-2" in text
    assert "the last combination that worked" in text


def test_reference_delegate_template_names_when_harness_provider_model_are_required():
    text = _reference()
    assert "required, all three together" in text
    assert "whenever you are not using the delegate the record gives" in text
    assert "a launch was refused" in text and "the user chose another" in text


# --- Track P: hidden shapes and the printed merge/verdict commands ------------


def test_the_core_names_the_three_hidden_shapes():
    text = _core()
    assert "commands = [" in text
    assert "[checks]" in text
    assert "script" in text.lower()


def test_reference_names_the_three_hidden_shapes_and_sizing():
    text = _reference()
    assert "three shapes" in text.lower()
    assert "[checks]" in text
    assert "standard input" in text.lower() or "stdin" in text.lower()


def test_reference_says_a_hidden_check_asserts_only_what_the_task_says():
    """WORDS-182 row 3 (the founder's yes of 2026-10-23): a hidden check that demands an answer the task left open
    fails a delegate that did the work. Seen on the MacBook the same night: a probe expected one of two errors the
    shared contract named without saying which comes first."""
    text = _reference()
    assert ("Write the checks that say whether the work is actually right, and assert only what the task says: "
            "where the task leaves two answers open, such as which of two errors comes first, a check that demands "
            "one fails a delegate that did the work. Settle it in the task, or accept either.") in text
    assert "not the ones you already told the delegate about" not in text


# The founder's yes of 2026-10-23 to docs/reviews/controller-pattern-2026-10-23/WORDS.md rows 1 to 3, after the
# Acme delegation on the MacBook the same night.

def test_reference_says_no_hidden_check_fails_a_file_outside_the_scope():
    """Row 1, as reworded: a change outside the scope is a finding for the reviewer, so a hidden check that fails on it
    turns the finding into a failure that every later attempt carries to the merge."""
    text = _reference()
    assert ("A change outside it is a finding the reviewer sees, never a refusal. So do not write a hidden check that "
            "fails when a file outside the scope changes: it turns that finding into a failure that every later "
            "attempt carries to the merge. Read each such file at review instead.") in text
    assert "then costs a new task" not in text


def test_reference_says_two_halves_of_one_interface_name_every_shared_field():
    """Row 2: two tasks building the two sides of one interface share a plan that names every field both read or
    write; a field left open is filled differently by each delegate."""
    text = _reference()
    assert ("When two tasks build the two sides of one interface, the shared plan names every field both sides read "
            "or write, including the field an error's reason is carried in: each delegate fills a gap in it its own "
            "way.") in text


def test_reference_says_to_abandon_the_chain_a_new_task_replaced():
    """Row 3: once a new task's run merges, the chain it replaced is abandoned rather than left waiting."""
    text = _reference()
    assert ("to judge against something different, start a new task. When the new task's run merges, judge the old "
            "chain's last run if it is not judged, then abandon it with `routemark abandon --run <run id>`: left open, it stays in `runs` and the console "
            "as waiting for a decision, and every later delegation on the project names it as live.") in text


def test_reference_says_the_first_turn_backs_cache_write_is_its_own_line():
    """docs/reviews/run-note-2026-10-23/WORDS.md row 2 (the founder's yes of 2026-10-23): the reference says the
    figure in the words `report` prints, not "the session written again"."""
    text = _reference()
    assert ("what else you spent inside the task's window is one number beside it, never in it, and the cache write "
            "on your first turn back after each attempt ended is its own line.") in text
    assert "session written again" not in text


def test_reference_open_project_note_matches_the_shortened_printed_line():
    text = _reference()
    assert ("The hidden acceptance is kept with the run, never in the copy or the prompt: on an "
            "open project that is out of the way, not out of reach.") in text


def test_reference_merge4_and_merge2_say_they_print_the_merge_again():
    text = _reference()
    assert "MERGE-4" in text and "MERGE-2" in text
    assert "merge again" in text.lower()


def test_the_core_verdict_section_names_the_three_complete_commands():
    text = _core()
    assert "routemark merge --run <run id> --verdict pass" in text
    assert "pass-with-findings" in text
    assert "routemark verdict --run <run id> fail" in text


# --- Track W: the wait is the tool's ------------------------------------------


def test_the_core_forbids_backgrounding_and_monitor_and_names_the_launcher():
    text = _core()
    assert "never background it" in text.lower()
    assert "never monitor it" in text.lower()
    assert "routemark launcher install" in text
    assert "--wait-up-to" in text


def test_claude_code_skill_gives_the_foreground_wait_recipe():
    """The review of Track S (2026-09-26): a bare 'never' matches almost any sentence in the file,
    so pin the actual forbidding phrase, not just the word.

    CHANGED 2026-10-16 (the wake round, ROU-169, the founder's answer 1 of that day): in the desktop app a
    background command outlived the end of the turn and woke the session (2026-10-13 and 2026-10-15), so the
    skill starts the `routemark wait` line in the background there. `delegate` itself still runs in the
    foreground, and the forbidding phrase now names it (`tests/test_wake_skills.py` pins the rest)."""
    text = _flat(LOOP.parent / "routemark-claude-code" / "SKILL.md")
    assert "timeout: 600000" in text
    assert "--wait-up-to 9m" in text
    assert "Never `run_in_background` for `delegate`, never the Monitor tool" in text
    assert "never the monitor tool" in text.lower()


def test_codex_skill_mentions_wait_up_to_and_the_sandboxed_ps():
    text = _flat(LOOP.parent / "routemark-codex" / "SKILL.md")
    assert "--wait-up-to" in text
    assert "ps" in text.lower() and "cannot start" in text.lower()


# Two pins since ROU-198 (2026-10-25): the sheet's row 7 sentence goes between them
# (`test_codex_skill_says_to_wait_on_two_runs_in_one_cell_with_run_twice` pins it there).
CODEX_WAIT_BOUND = (
    "With the launcher pass `--wait-up-to 9m`, and run the `routemark wait --run <run id> --wait-up-to 9m` line "
    "it prints the same way; without one it is refused at once with nothing started, and the line it prints "
    "then runs without it.")
CODEX_WAIT_BOUND_MEASURED = (
    "In that cell one call held a nine-minute wait to its end under Codex Desktop (its "
    "bundled 0.162.0-alpha), in a task (2026-10-13) and in a subagent (2026-10-14); the CLI alone is not "
    "measured.")
# The figures of the cell that handed control back (31 s, then one `wait` of 506 s) are the record's, not the
# skill's (Codex's review of the round, finding 6: history a Controller does not need to follow the recipe).
CODEX_WAIT_BOUND_HISTORY = "one `wait` on it held the other 506 s"
# Track F's measurement of 2026-10-13 (`docs/reviews/b33-2026-10-13/F-MEASUREMENTS.md`, section 1): every `9m`
# wait on the MacBook ran under Codex Desktop's bundled Codex 0.162.0-alpha.17.2, ten of W03's twenty at the full
# 540 s, each in ONE cell that polled inside itself (`docs/reviews/codex-wait-2026-10-14/MEASUREMENTS.md`); no
# Codex CLI session there ran a wait with a bound in minutes.
CODEX_WAIT_BOUND_BEFORE = "Nine minutes ran its full length on Codex CLI 0.154.0."
# The sentence of 2026-10-13, true of the process and read as "passing the bound is enough": W04F's Controller
# passed it and was handed control back every 30 seconds (the same record).
CODEX_WAIT_BOUND_SAID_BEFORE = "Nine minutes ran its full length under Codex Desktop"

# The recipe the Codex skill gives for holding a wait in one tool call (the same record, sections 2 and 3), pinned
# WHOLE: Codex's review of the round (finding 1) dropped the `exec_command` line, put `true` for the command, and
# dropped either `text(...)` line, and each left every test passing while only the header and the loop were pinned.
CODEX_CELL = "\n".join((
    '// @exec: {"yield_time_ms": 600000, "max_output_tokens": 6000}',
    'let r=await tools.exec_command({cmd:"<the routemark command>",yield_time_ms:1000,max_output_tokens:6000});',
    'if(r.output)text(r.output);',
    'while(r.session_id){r=await tools.write_stdin({session_id:r.session_id,chars:"",yield_time_ms:30000,'
    'max_output_tokens:6000});if(r.output)text(r.output);}',
    'text({exit_code:r.exit_code});',
))
CODEX_THIRTY_SECONDS = ("In Codex Desktop's code cells, `exec_command` gives a running command back after at most "
                        "30 seconds whatever yield you ask for, so poll it inside the cell and give the cell itself "
                        "ten minutes:")
# Finding 3: a printed command holding `"` or `\` breaks the cell, or changes silently, pasted between the quotes.
CODEX_CMD_AS_JSON = "`cmd` is the whole shell command written the way JSON writes a string: each `\"` and `\\` in it escaped."
# Finding 2: the section above says to run the command outside the sandbox where Routemark says the sandbox stopped
# it; in a cell, asking is a parameter of `exec_command` (named in Codex Desktop's bundled Codex; not measured in a
# run, since every Controller session on record ran with full access).
CODEX_ESCALATE = ("To run it outside your sandbox, where the section above says to (Routemark says your sandbox "
                  "stopped it), add `sandbox_permissions:\"require_escalated\",justification:\"<one line: why>\"` to "
                  "the `exec_command` call and run the same cell again; the user approves.")
# Finding 5: the cell's id, not the shell's session; and a Controller with no cell resumes the same session.
# The skills audit of 2026-10-15 (row 15, his yes): a `wait` that itself returns with the command still going
# is waited on again, on the same cell, never by running the cell a second time.
CODEX_NEVER_OUTSIDE = ("If the cell hands control back anyway, call `wait` with that cell's id and `yield_time_ms` "
                       "600000, and again on the same cell until it returns an exit code; never run the cell a "
                       "second time. Never poll from outside the cell (with `write_stdin` or a short `wait`), and "
                       "never run `routemark progress` instead: each is one more return.")
# Row 15's second sentence: the recipe the Claude Code skill had for `checks`, `judge` and `merge`, in the cell's terms.
CODEX_SAME_CELL = ("Run `routemark checks`, `routemark judge` and `routemark merge` in this same cell, with the same "
                   "ten-minute header; a cell that ends during the checks loses only time: run "
                   "`routemark judge --run <run id>` again, and `routemark clean-up` takes back a working area the "
                   "cell's end left.")
CODEX_NO_CELL = ("Where your shell tool is not a code cell, give it the longest wait it accepts, and when it hands "
                 "the still-running command back, wait on that same session again: never start the command a second "
                 "time.")
CODEX_HOLD_BEFORE = "let your shell tool wait for it to end. If it yields anyway, wait on that session again"


def test_codex_skill_holds_a_wait_in_one_cell_that_polls_inside_itself():
    """W04F (2026-10-13, `docs/reviews/codex-wait-2026-10-14/MEASUREMENTS.md`): the Controller was told to let
    its shell tool wait, `exec_command` gave the command back after 30 seconds, and 248 of its 317 responses
    were polls from outside the cell, each re-reading its whole context. W03's Controller, on the same Codex,
    held each nine-minute wait in one call: a cell with a ten-minute yield that polled inside itself."""
    whole = (LOOP.parent / "routemark-codex" / "SKILL.md").read_text()
    text = " ".join(whole.split())
    assert "then hold it in ONE tool call until it returns." in text
    assert CODEX_THIRTY_SECONDS in text
    assert f"\n```\n{CODEX_CELL}\n```\n" in whole, "the cell is not given whole"
    assert CODEX_CMD_AS_JSON in text
    assert CODEX_ESCALATE in text
    assert CODEX_NEVER_OUTSIDE in text
    assert CODEX_NO_CELL in text
    assert CODEX_SAME_CELL in text
    assert "give it the longest timeout it accepts" not in text, "the fallback that did not say to resume is still said"
    assert CODEX_HOLD_BEFORE not in text, "the instruction W04F followed is still said"
    assert CODEX_WAIT_BOUND_SAID_BEFORE not in text, "the sentence read as 'the bound is enough' is still said"
    assert CODEX_WAIT_BOUND_HISTORY not in text, "the record's figures are still in the skill"


# W04G under 0.1.0b35 (2026-10-14, `docs/reviews/quiet-wait-2026-10-14/FINDING.md`): with no word from the user,
# the Controller took the skill's cell and fitted every number to Codex Desktop's own rule of an update at least
# every 60 seconds (a 1000 ms header, `--wait-up-to 50s`). The user's word outranks that rule, so the skill has the
# Controller ask for it once, before the first delegation (his "A", 2026-10-14; his rule of 2026-10-08: a
# delegate-Controller-user handshake, and the Controller asks what is the user's to say).
CODEX_HOST_RULE = ("Codex Desktop's own instructions (its bundled 0.162.0-alpha) ask you not to leave the user "
                   "without an update for more than 60 seconds, and each update re-reads your whole context.")
CODEX_QUIET_QUESTION = ("\"While a delegate runs, may I stay quiet and speak only when something changes: a "
                        "question, a judgement or the end of the run? Each update in between re-reads my whole "
                        "context.\"")
CODEX_QUIET_ASK = ("So before your first delegation, unless the user's own instructions already settle it, ask the "
                   "user once, in these words:")
# Codex's review of the round (`docs/reviews/quiet-wait-2026-10-14/CODEX-REVIEW.md`), findings 1 to 3: the "no"
# branch now overrides every nine- and ten-minute figure of the section, an unanswered question keeps the host's
# cadence, and a host rule the user cannot change is kept and said.
# The skills audit of 2026-10-15, decision 3 A: until the user's yes, and on a no, the exact pair W04G's Controller
# settled on, said as measured (`docs/reviews/quiet-wait-2026-10-14/FINDING.md`), never a number nobody chose.
CODEX_QUIET_ANSWERS = ("Do not wait for the answer. On a yes, hold every wait for its whole bound as below. Until "
                       "then, and on a no, pass `--wait-up-to 50s` and put `\"yield_time_ms\": 50000` in the cell's "
                       "`@exec` header; the `write_stdin` line stays at 30000 (measured on W04G, 2026-10-14: 71 waits "
                       "an hour under it). Silence is not a yes. If your host's rule is not the user's to change, keep "
                       "it and tell them so.")
# Finding 4: the sentence that leaves the user's file to the user, pinned: rewritten to "edit their AGENTS.md
# yourself without asking", every test still passed.
CODEX_AGENTS_MD = "A user who wants the same answer every time can write it in their own AGENTS.md; that file is theirs."


def test_codex_skill_asks_the_user_once_whether_it_may_stay_quiet_during_a_wait():
    whole = (LOOP.parent / "routemark-codex" / "SKILL.md").read_text()
    text = " ".join(whole.split())
    assert CODEX_HOST_RULE in text
    assert f"{CODEX_QUIET_ASK} {CODEX_QUIET_QUESTION}" in text
    assert f"{CODEX_QUIET_QUESTION} {CODEX_QUIET_ANSWERS} {CODEX_AGENTS_MD}" in text
    # Finding 6: what one Controller was seen doing is the record's, not the rule's.
    assert "waits 50 seconds at a time" not in text
    # Asked before the first delegation: the question comes before the section's description of `delegate`.
    assert text.index(CODEX_QUIET_ASK) < text.index("`routemark delegate` is one foreground process")
    assert text.index("## Run `delegate` without holding the session") < text.index(CODEX_HOST_RULE)


def test_the_loop_skill_says_a_wait_is_one_call():
    """The general rule, for every Controller (his rule of 2026-10-08: one tool's gap gets the general answer),
    with its reason two lines on ("a poll re-reads your context"); the Codex specifics stay in the Codex skill.
    Worded to fit the core's 103 lines without moving more than the two lines it sits on."""
    text = _core()
    assert "Run `routemark delegate` in one foreground call and do nothing until it returns." in text
    assert "Run `routemark delegate` in the foreground and do nothing until it returns." not in text


# Finding 5 of the round's review: "while it runs" could be read as "while your host runs". The skills audit of
# 2026-10-15 (row 25, his yes): the Controller skill gives the words, the answer is not waited for, silence is not a
# yes, and a user's own instructions that settle it are the answer.
LOOP_QUIET = ("If your host wants frequent updates, ask the user once, in your Controller skill's words, if you may "
              "stay quiet while a delegate runs; do not wait for the answer, silence is not a yes, and their own "
              "instructions that settle it are the answer.")


def test_the_loop_skill_has_every_controller_ask_once_to_stay_quiet_during_a_wait():
    """His "A" of 2026-10-14 (`docs/reviews/quiet-wait-2026-10-14/FINDING.md`): the general answer to Codex
    Desktop's rule of an update every 60 seconds, for any host that has one; the Codex skill gives its words. Said
    straight after the one-call rule, and before the Claude Code specifics."""
    text = _core()
    assert (f"Run `routemark delegate` in one foreground call and do nothing until it returns. {LOOP_QUIET} "
            "Claude Code: the Bash tool") in text


def test_codex_skill_gives_the_measured_nine_minutes_in_its_sentence_and_its_template():
    """His "A, all six on the sheet" of 2026-10-13, the W03 retrospective's point 4a (ROU-169): the
    Codex skill gave no bound ("you may also pass `--wait-up-to`") and its Controller polled every 50
    seconds. The bound is the measured one, in the sentence and in the one template."""
    whole = (LOOP.parent / "routemark-codex" / "SKILL.md").read_text()
    text = " ".join(whole.split())
    assert CODEX_WAIT_BOUND in text
    assert CODEX_WAIT_BOUND_MEASURED in text
    assert CODEX_WAIT_BOUND_BEFORE not in text, "the sentence says what was never measured"
    assert "you may also pass `--wait-up-to`" not in text
    assert ("\nroutemark delegate --project <dir> --task <file> --began <time> --controller codex "
            "--wait-up-to 9m\n") in whole


# ROU-198, the round's sheet row 7 at the founder's A (2026-10-25): the Codex Desktop Controller of 2026-10-23 held a
# wait on one run while the other ended. Straight after the sentence on the line `delegate` prints.
CODEX_WAIT_MANY = (
    "With two runs in flight, wait on both in that one cell with `--run` twice: `routemark wait --run <run id> "
    "--run <other run id> --wait-up-to 9m`. It returns for the first that needs you and names it in its first "
    "line; act on that run as on any return, then wait again the same way on every run still going.")


def test_codex_skill_says_to_wait_on_two_runs_in_one_cell_with_run_twice():
    text = _flat(LOOP.parent / "routemark-codex" / "SKILL.md")
    assert f"then runs without it. {CODEX_WAIT_MANY} In that cell one call held" in text, (
        "the Codex skill does not say to wait on two runs in one cell, straight after the line `delegate` prints")


# ROU-198, the round's sheet row 9 at the founder's A (2026-10-25; question 4, A: here, the core and its cap
# unchanged). Section 5, straight after the sentence on a wait for a question no earlier return has printed.
REFERENCE_WAIT_MANY = (
    "With two or more runs in flight, one `routemark wait` takes `--run` once for each (`routemark wait --run "
    "<run id> --run <other run id> --wait-up-to <bound>`) and returns for the first that needs you, by the same "
    "rule as for one run: its end, its process gone, or a question no earlier return has printed. Its first line "
    "names the run it returned for and the runs it left as they were; what follows is exactly a wait on that run "
    "alone, its judging included. Act on that run, then wait again with `--run` for each run still going. At the "
    "bound with none needing you it prints each run's facts and, last, one line that waits on them all.")


def test_reference_says_one_wait_takes_run_once_for_each_run_in_flight():
    text = _reference()
    assert (f"and so does a `routemark wait` for a question no earlier return has printed. {REFERENCE_WAIT_MANY} "
            "If it printed a question") in text, (
        "REFERENCE.md section 5 does not say one wait takes `--run` once for each run in flight, in its place")


def test_reference_stop_section_names_the_founders_decision_a():
    text = _reference()
    assert "decision A" in text
    assert "signalled without a terminal" in text.lower()


# --- decision 4: the hand-fix rule ---------------------------------------------


# The skills audit of 2026-10-15 (row 26, his yes; JUDGE-5 as reworded: the second review is the user's call, asked
# for and never mandatory): the Controller says so and offers it, once; it never decides to run one.
HAND_FIX_RULE = ("If you changed the result yourself, or fixed it after the merge, say so and offer the user a review "
                 "by a model of another family (JUDGE-5), once; it is theirs to ask for. Unattended, say in your "
                 "account that you changed it.")


def test_the_core_states_the_hand_fix_rule():
    text = _core()
    assert HAND_FIX_RULE in text
    assert "one question or your call unattended" not in text, "the sentence that read as the Controller's decision"


# --- the review of Track S, closed in the paperwork round's last fix pass -----


def test_the_core_index_says_when_for_the_harness_and_delegate_skills():
    """S2: a Claude Code Controller delegating to OpenCode must still be told, unconditionally,
    to read its own harness skill before its first delegation -- not only the delegate's skill,
    which is where the old index left it and where the wait recipe (--wait-up-to 9m) was missed."""
    text = _core()
    assert "before delegating" in text
    assert "only to set up or after a failed run" in text


def test_the_core_waiting_section_carries_the_claude_code_specifics_in_one_clause():
    text = _core()
    assert "Claude Code: the Bash tool" in text
    assert "timeout: 600000" in text
    assert "--wait-up-to 9m" in text


# The skills audit of 2026-10-15 (row 8, his yes): on the ordinary path (the three flags left off) `delegate` says
# the remembered combination first (`delegate.run`, "No --harness/--provider/--model given: using ..."), and the run id
# is the line beginning `Run ` in every case; the core and both Controller skills say that order.
# Condensed in the core on 2026-10-17 (the intelligence round, P2) to make room under the caps for the sentence
# that sends a Controller to the organisation's skill: "No flags" follows "pass all three flags" in step 1, and
# the two Controller skills kept the full sentence. On `WORDS-P2.md` for the founder's yes. The night-2 rewrite
# (ROU-174, 2026-10-18) took it out of the two Controller skills: the core says it to every Controller.
# And again on 2026-10-17 (Codex's package review, row 8): the six characters "wait, " needs come from here,
# within step 1, so the caps hold.
FIRST_LINE = "No flags: `delegate`'s first line names the combination; keep the `Run ` line's id."


def test_the_core_step_one_names_the_project_flag_and_asks_once():
    """S3, decision 5: discover is run with --project, says what worked, and is asked once --
    not polled or re-asked on every delegation."""
    text = _core()
    assert "`routemark discover --project <dir>`" in text
    assert "ask once" in text
    assert FIRST_LINE in text


def test_the_core_step_one_sends_a_project_not_added_or_without_checks_through_setup_first():
    """Question 7 of the launch sitting (the founder, 2026-10-01): a project not yet added, or whose
    checks are empty, goes through the setup skill's "Add the project" sequence first, and the
    Controller runs it itself; the user types nothing. The section it names must be there."""
    lines = CORE.read_text().splitlines()
    step_one = _flat_text(" ".join(lines[lines.index("## The loop") + 1:][:3]))
    assert step_one.startswith("1. ") and "routemark discover --project <dir>" in step_one
    assert "Not added, or checks empty?" in step_one
    assert 'routemark-setup\'s "Add the project" yourself' in step_one
    assert "## Add the project" in (LOOP.parent / "routemark-setup" / "SKILL.md").read_text()


def test_the_core_step_two_makes_the_projects_own_checks_the_normal_case():
    """The founder's decision 5 of 2026-09-27 (the small change): the project's own checks are the
    normal case and hidden checks the exception, added only for what those checks cannot tell you --
    not the other way round, and the delegate template's hidden-check sentence is conditional on
    having written any."""
    text = _core()
    assert "checks judge the work" in text
    assert "hidden checks add only what" in text
    assert "they miss" in text
    assert "If you wrote hidden checks, pass them with" in text
    assert "`--hidden <checks>`" in text


ESTIMATE_SECTION = (
    "Execution goes; strategy stays with you. A task too small to hand your own subagent you do "
    "yourself; tell the user delegating is not advised. Otherwise estimate the fresh tokens it would "
    "cost your plan through your own subagent, its work and yours (input, output and cache writes, not "
    "cache reads), tell the user the number and why, and pass it as `--estimate`, with `--began` set to "
    "when you started. It is recorded and never shown; made afterwards, it is not an estimate. Above "
    "about 200,000, delegate; under about 125,000, use your own subagent; between, it is a toss-up on "
    "tokens: say so and ask. That line is eight tasks measured in December 2026, each merged at the "
    "first attempt (routemark.ai/measured.html); figures vary with your project, your technology and "
    "the kind of task. Work you keep starts with `routemark direct begin`. This is advice: when the "
    "user asks you to delegate, or not to, do as they say."
)


def test_the_core_estimate_section_matches_the_founders_original_wording_exactly():
    """S4: 'The estimate, before you delegate' is the founder's own text, word for word. Since his
    "yes" of 2026-10-19 (decision 1 of the estimate sitting, ROU-189) it is the paragraph on ROU-189:
    the comparison is the Controller's own subagent, never the Controller alone; the user can override
    it; and "(MEAS-7)" is gone, an id that means nothing on a stranger's machine. It replaced the text
    of 848e517 as his 6b A of 2026-10-07 had left it ("recorded (MEAS-7) and never shown"). His yes of
    2026-12-08 (the words sheet of his seven items, row 3) replaced its rule sentence, "Delegate when it
    beats your overhead times that delegate's attempts in `discover`; otherwise use your own subagent.",
    with the line his paired tasks of December measured."""
    text = CORE.read_text()
    start = text.index("## The estimate, before you delegate")
    heading, _, rest = text[start:].partition("\n")
    assert heading == "## The estimate, before you delegate"
    body = rest.split("\n## ", 1)[0]
    assert _flat(CORE)  # sanity: the fixture reads
    assert " ".join(body.split()) == ESTIMATE_SECTION


def test_the_core_names_a_few_exact_output_commands_beside_the_shapes():
    """S6: the hidden-check sizing rule of thumb, stated with no number, beside the three shapes."""
    text = _core()
    assert "A few exact-output commands are usually enough" in text
    assert "a script only for a larger task" in text
    assert "never re-test what the project's own checks already cover" in text


def test_the_core_delegate_template_carries_began_and_controller_and_requires_neither():
    """S7, MOVED with the text by the usability round (2026-10-05, U7): the template once left out
    --began and --controller, and on Codex the probe's 130 preparation tokens read as 30 without
    --began. Both are in the template now (`tests/test_usability_a_skills.py` pins the sentence
    beside it); neither is said to be required, and nothing is refused for its absence."""
    text = _core()
    assert "`routemark delegate --project <dir> --task <contract> --began <time> --controller <you>`" in text
    assert "--began is required" not in text and "--controller is required" not in text


def test_reference_judge_prints_two_commands_and_says_the_third_in_words():
    """S9: judge's own closing prints the pass merge and the fail verdict complete, and says the
    pass-with-findings form in words -- it never prints three complete commands."""
    text = _reference()
    assert "three complete commands" not in text
    assert "prints two complete commands" in text
    assert "in words" in text


def test_reference_section_one_no_longer_says_never_recommend_without_asking():
    """S10: recommend from the record or a discover just run, never from memory of a list."""
    text = _reference()
    assert "Never recommend a harness, provider or model without having just asked." not in text
    assert "never from memory of a list" in text


def test_setup_and_recommendations_point_at_discover_models():
    for path in (LOOP.parent / "routemark-setup" / "SKILL.md", LOOP / "RECOMMENDATIONS.md"):
        text = _flat(path)
        assert "routemark discover --models <provider>" in text


def test_the_core_hands_the_stash_and_merge_commands_over_rather_than_running_them():
    """S12: the Controller hands over the printed stash-and-pop commands and the merge again,
    theirs to choose -- it does not act on the user's uncommitted work itself."""
    text = _core()
    assert "hand them over" in text


def test_reference_names_the_hidden_scripts_interpreter_rule_and_the_wait_output():
    """S13: a hidden script's #! line may only name sh, bash, zsh or python; without one a .py goes
    to python3 and anything else to /bin/sh; fed on stdin, so $0 is the interpreter's own name.
    And `routemark wait` on an ended run prints the ending lines, then judges a run that did work (the
    one-command round, 2026-09-30: `wait` judges as `delegate` does), never the transcript."""
    text = _reference()
    assert "sh, bash, zsh or python" in text
    assert "python3" in text and "/bin/sh" in text
    assert "$0" in text
    assert "prints the ending lines, then judges a run that did work" in text
    assert "only the ending lines and the next command" not in text
    assert "never the delegate's transcript" in text


# --- every shipped skill still checks out -------------------------------------


def test_every_shipped_skill_still_passes_the_checker():
    result = skills.check(skills.packaged_dir())
    assert not result["failures"], result["failures"]


def test_the_core_says_a_contract_is_the_task_in_your_words_in_full():
    """The overnight of 2026-10-02, track B2, cut 2, shortened the sentence that says what a contract
    is to "a few sentences ... checks do the rest". The overnight of 2026-10-03, track M, measured it
    against 0.1.0b14 on the same six tasks: contracts a third shorter, and the only two first attempts
    that failed, whose retries cost more than the shorter contracts saved. The founder reverted the one
    sentence on 2026-10-03 (decision 9); every other cut of that round stays."""
    text = _core()
    assert ("The contract is plain text, the task in your words (its first line is the merge commit's "
            "subject), or a `.toml` with `task` to add `scope`, `acceptance` or `allowed`.") in text
    assert "a few sentences" not in text
    assert "checks do the rest" not in text


def test_setup_proposes_the_checks_languages_build_output_for_the_first_gitignore():
    """The overnight of 2026-10-02, track B2, cut 9 (the founder's yes of 2026-10-01): the Claude
    walk's merge carried two `.pyc` files (the sweep's row 4). "Add the project", step 2, proposes
    for the `.gitignore` at the first commit the build output of the language the project's FILES
    show, since the checks are agreed only in step 4, after that commit (the final pass, item 1);
    step 4 proposes the build output of a language the agreed checks name that it did not cover."""
    text = _flat(LOOP.parent / "routemark-setup" / "SKILL.md")
    step = text.split("2. **No repository yet.**", 1)[1].split("If git says it does not know", 1)[0]
    assert "the build output of the language the project's files show" in step
    assert "the project's checks" not in step
    assert "`__pycache__/` and `*.pyc` for Python" in step and "`node_modules/` for Node" in step
    assert "say what you kept out" in step
    checks = text.split("4. **The project's checks.**", 1)[1].split("A project with no test command", 1)[0]
    assert "When the agreed checks name a language" in checks
    assert "the first commit's `.gitignore` did not cover" in checks
