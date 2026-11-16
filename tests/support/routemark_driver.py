"""How the charter tests talk to Routemark's command line.

This file is NOT a charter test and is not locked. The charter tests say what
must be true; this says which commands, flags and output keys make it so today.
When the command line changes shape, change this file, never the tests.

**The contract.** The key names a test reads out of what these functions return
-- a run's record, a judgement, a review, a merge record -- are THIS FILE's
names for those facts, not the product's. They happen to be the product's
today, because nothing yet needs them to differ. When the product's record
changes shape, this file maps the new shape onto these names and the locked
tests do not change. The same holds for a command ending in success: `returncode
== 0` is spelt in the tests, and if that ever stops meaning "it worked", this
file grows a helper for it the way `refused` and `problem` already exist for the
two ways a command declines. What a test must never do is spell a flag, an exit
code other than success, a sentence Routemark prints, or a path inside the state
home: none of those is a fact a guarantee is about.

This file is trusted, reviewed code: it changes whenever the command line does,
and the locked tests are built to fail when it makes an honest mistake --
handing back nothing, or names without the contents. They cannot defend against
a driver written to deceive, and no locked test over an unlocked driver could;
review of every change to this file is the control for that.

Every function takes the pretend `machine` from tests/charter/conftest.py and
returns plain facts:

* discover(machine)            -> (exit code, [{"name", "version", "models": [...]}, ...])
* discover_said(machine)       -> CompletedProcess, `discover`'s plain lines
* home(machine)                -> (exit code, path as a string)
* refused(done)                -> the requirement id a command was refused for, or None when it
      was not refused at all (it succeeded, or it ended in a loud, retryable problem). It owns
      the exit code a refusal has and how the requirement id is found in what was printed
* problem(done)                -> True when the command ended with a loud, retryable problem:
      not a refusal, not success, and not the command line rejecting its own arguments
* add_project(machine, repo, agree=True, env=None, containment=None) -> CompletedProcess.
      `containment="sandboxed"` sets the project to sandboxed as a user does, by the flag (SAFE-1)
* add_project_here(machine, cwd) -> CompletedProcess   (no project named: must not guess)
* set_checks(repo, commands, containment="open")   -> None. How this project's checks run (POL-5):
      the Controller's file, in the real repository, spelt here. `containment="sandboxed"` spells
      its first line for a sandboxed project
* the_project_file()           -> what the file a project's policy and acceptance live in is
      called (POL-1, DELEG-6)
* checks(machine, repo, env=None) -> (CompletedProcess, found or None): the
      project's checks as they stand, run now with no delegation and no run (SAFE-1, POL-5). `found`
      is {"project", "containment", "commit", "checks"}, a check being what `judge` hands back for
      one; None when the command printed no document (it was refused, or ended in a problem). A
      check that did not exit 0 is not the command declining anything: see `a_check_did_not_pass`
* checks_said(machine, repo, env=None) -> CompletedProcess: the same, in the lines a person reads
* a_check_did_not_pass(done)   -> True when `checks` ran and some check did not exit 0: not a
      refusal and not a problem
* hidden_acceptance(machine, commands) -> the path of a file holding the hidden half of
      acceptance (JUDGE-2), written from a list of commands, outside the project
* a_controller_session(machine, project, entries) -> Path. A synthetic transcript of the
      Controller's own harness, written under the pretend HOME where that harness keeps one
      for `project`, so the product finds it the way it finds a real one (MEAS-2). `entries`
      is [{"at": datetime, "input", "output", "cache_read", "cache_write"}, ...]; the layout
      and the shape of a line are the harness's, spelt here
* direct_begin(machine, repo, kind=None, env=None) -> (CompletedProcess, account) for work
      the Controller does itself (Q-17, MEAS-7): a run whose worker is the Controller, with no
      working area, no copy and no estimate -- there is no saving to set one against
* direct_end(machine, run_id, env=None) -> (CompletedProcess, account): the run with its end
      time and "cost_recorded", and no cost: every figure on it is the Controller's own and is
      kept on the record, not handed back (ROU-68). `cost_of` reads what was recorded
* mark_interrupted_and_failed(machine, run_id) -> None. A run a person stopped by hand that a
      review then failed: two facts the record states in two keys, written here rather than
      danced through a real stop and a real judgement
* a_record_that_is_a_link_to_one_outside_the_home(machine, account, called=None) -> Path, and
      a_record_whose_run_json_is_a_link_outside_the_home(machine, account, called=None) -> Path.
      Two ways a delegate on an open project can put a link where a record belongs. Nothing
      that walks `runs/` may follow either one
* cost_of(machine, run_id) -> what the run's record says the task cost (MEAS-3, MEAS-7), or
      None when nothing was worked out: {"window", "delegate", "controller", "estimate_tokens",
      "saved_tokens", "approximate"} -- or {"absent": why, "approximate"} when it could not be
* delegate(machine, repo, env=None) -> (CompletedProcess, account) where account has
      "harness", "version", "provider", "model" and, on a failure to start,
      "diagnosis": {"category", "next_action"} with category one of
      not-logged-in, provider-key, model-unavailable, harness-missing-or-broken,
      no-network, quota-or-rate-limit, unknown.
      With `after=<run id>` it carries that run on instead of taking a task file:
      the account then also has "after" and "resumed" (DELEG-7, DELEG-8), and, when it was
      carried on for a stated reason, "continued_because". `instruction=<text>` is the
      Controller's new instruction, handed over in a file as the command line takes it.
      Every account has "copy_of": the id of the run whose directory in the
      working area holds the private copy this attempt worked in. Its own for a
      first attempt; down a chain, the FIRST attempt's, for all of them, because
      a harness session belongs to the directory it was created in and that
      directory is never renamed.
      `task` and `acceptance` spell the visible half of the task contract here,
      so no test spells the contract file's TOML; `task_text` writes that file
      verbatim, for the callers that already did.
      `began`, `estimate` and `kind` are the marks a FIRST attempt carries: when the
      Controller started on the task, what it reckoned doing it itself would cost in its
      own tokens, and a free-text label for the kind of work (MEAS-7, Q-17). They land on
      the record under "task"; `began_text`, `estimate_text` and `kind` go through
      unvalidated, for a test about what a malformed one does.
      `no_sandbox_here=True` runs the same command on a machine whose operating system has no
      sandbox Routemark can use (SAFE-3): the command is started where `/usr/bin/sandbox-exec`
      may not be executed, and nothing inside the product is replaced
* delegating(machine, repo, ...) -> a delegation started in the BACKGROUND, the way the
      Controller runs one. `.run_id()` waits for the id `delegate` says before it hands
      anything over; `.is_going()`, `.stop(<a signal>)`, `.ended()` and `.kill()` are how a
      test watches it, stops it by hand, and never leaves one behind. Which line the id is
      said on, and how, is the command line's shape and lives here
* progress(machine, run_id, env=None) -> (CompletedProcess, facts) where the facts are
      "running" and "alive" -- either of which may be None where the machine will not
      say whether a process is there -- "started" and "ended", "seconds",
      "since_last_said" (None when nothing has been said yet), "steps", "usage",
      "message", and "interrupted" when a person stopped it (OBS-1, OBS-2); plus
      "direct" on work the Controller did itself (Q-17), None otherwise. What the
      task COST is not here (parking-lot D4, doc-only fix 2026-09-23): it is
      what became of the work, read where a merge or an abandonment decides it,
      never here. Reading it changes nothing, locks nothing and stops nothing
* attribute(machine, run_id, whose, reason, by=None, env=None, category=None) -> CompletedProcess.
      `whose` is one of delegate, routemark, contract, environment (FIX-6); the
      run's record then has "attribution" and "attributed": {"by", "why", "at"},
      and "category" in "attributed" where one of the five finding categories was
      given (TEAM-1 format 5)
* record_kinds()               -> {kind: {status field: (values...)}}
* judge(machine, run_id, env=None)   -> (CompletedProcess, judgement or None) where a
      judgement has "tree", "export", "changed", "outside_scope", "excluded",
      "credential_scan", "checks" and "hidden_checks"; a check is
      {"command", "exit_code", "seconds", "output"} or, when it could not run,
      {"command", "exit_code": None, "seconds", "could_not_run"}
* findings_said(done)          -> the numbered credential findings a command printed, as
      [{"number", "path", "kind" or "reason"}, ...], in the order they were printed
* credential_scan_at_stop(machine, run_id) -> what the scan found when the attempt stopped
      (SAFE-4), as it was recorded: {"complete", "hits", "unscanned"}, and "already_there"
      when it was compared with the start commit; "hits" is then only what the attempt
      brought in
* already_there(scan)          -> the hits a recorded scan holds as already in the start commit,
      [{"path", "line", "kind"}, ...], or None when it compared nothing
* already_there_said(done)     -> {"count", "commit", "files", "named"} for the one line a command
      said about hits already in the start commit, or None when it said none
* verdict(machine, run_id, verdict, reviewer, tree, findings=(), blocking=(), env=None,
      harness=..., model=..., adversarial=False)
      -> (CompletedProcess, review or None) with "verdict", "tree", "harness", "model",
      "findings", and "reviewer" when a note was given.
      A verdict is the Controller's review, "review" on the run's record, unless
      `adversarial=True`: then it is one more entry in "adversarial_reviews" (JUDGE-5).
      `tree` is the tree the reviewer reviewed: the command refuses a verdict on any other.
      `harness` and `model` are the reviewer's, recorded facts (JUDGE-5); they have fake
      defaults here so a test that is not about them need not spell them, and either can be
      left out with None to show what happens then. `reviewer` is an optional free-text note
* merge(machine, run_id, accept=(), waive=None, cleared=(), cleared_by=None, tree=None, env=None,
      in_person=True, accept_check=())
      -> (CompletedProcess, merge record or None) where a merge record has "commit", "tree",
      "branch", "at", "accepted", "accepted_checks", "waiver", "cleared", and "merged_on_top_of"
      -- the commit the branch had moved to -- only when the branch had moved and the result was
      caught up on it.
      `accept` is (finding number, reason) pairs; `waive` is {"by": ..., "reason": ...};
      `accept_check` is (check number, reason) pairs, the number being the one the judgement
      gave the check, the project's first and then the hidden ones (MERGE-2, JUDGE-4), and an
      accepted check is kept as {"check", "command", "reason", "at"};
      `cleared` is (credential finding number, reason) pairs, which need `cleared_by` and the
      `tree` the numbers were read on (SAFE-4).
      A merge that waives or clears is the user's, in person, so it is run the way the user runs
      it: with a terminal as its standard input (AUTO-4). `in_person=False` runs the same command
      as a Controller would, with no terminal. The only other command given a terminal is one
      Routemark itself handed over, run through `as_the_user`
* handed_over(done)            -> the command a refusal handed over for the user to run in
      person, as one string, or None when it handed none over (AUTO-4)
* as_the_user(machine, command, env=None) -> CompletedProcess. A command Routemark handed over,
      run as the user would run it: as it was printed, at a terminal
* what_takes_a_finding_number() -> ("a clearing", "an acceptance"): the two things a user
      clears or accepts by a number `judge` printed (SAFE-4, JUDGE-4)
* merge_typing(machine, run_id, what, typed, reason, cleared_by=None, tree=None, env=None,
      in_person=True)
      -> CompletedProcess. A merge where the user typed `typed` where a NUMBER belongs: for
      what the typed helpers above would never produce. Nothing is validated on the way
* abandon(machine, run_id, env=None) -> CompletedProcess
* clean_up(machine, env=None)  -> (CompletedProcess, {"reclaimed", "removed", "found"}) where
      "found" is what the credential scan of each working area removed here saw (SAFE-4)
* what_a_clean_up_found(report, where) -> {"complete", "hits", "unscanned"} for the working
      area at `where`, or None when the report has no entry for it
* credential_scan_at_reclaim(machine, run_id) -> what the scan of a finished run's working
      area found when it was reclaimed, which is kept on that run (SAFE-4)
* report(machine, project=None, env=None) -> (CompletedProcess, report) where `report` is
      {"project", "delegated": {"chains_total", "merged", "merged_at_the_first_attempt",
      "merged_after_more_than_one", "abandoned", "abandoned_set_aside", "in_flight",
      "attempts_total", "attempts_per_merged_task", "attempts_of_finished_tasks", "merged_totals",
      "abandoned_totals", "tasks"},
      "direct": {"total", "ended"},
      "failures": {"counted", "failed_to_run", "failed_after_work", "definition", "by_attribution"},
      "sent_back": {"counted", "tasks", "tasks_merged", "definition", "by_attribution"},
      "routemark_or_contract": {"counted", "attempts", "share", "not_yet_attributed", "target"},
      "overrides": {"credential_findings_cleared", "reviews_waived", "failed_checks_accepted"},
      "reviewers", "asked", "questions", "track_record",
      "left_out": {"unreadable_records", "no_cost_recorded"}, "projects", "approximate",
      "claude_usage"} (MEAS-4, MEAS-6, MEAS-7, DECIDE-3, Q-17). Read-only: it never writes,
      locks or starts anything. `project=None` is the whole machine; given a directory, one
      project's own record. `merged_totals` and `abandoned_totals` are {"tasks",
      "delegate_usage", "delegate_usage_tasks", "no_cost_recorded"}, `merged_totals` adding
      "tokens_moved_to_delegate" (the delegate's input and output, ROU-68, F24),
      "tokens_moved_to_delegate_tasks", "controller_estimate" (the Controller's own
      --estimate, summed over those tasks that have one, F24), "controller_estimate_tasks",
      "saving_left_out", "saving_left_out_reasons". What the Controller spent is under
      "claude_usage" only: `measure.claude_usage`, each task's figure read off the record it
      was kept on at the close (`cost.controller.figure`, the founder's 1 A of 2026-10-14), and
      for a task that kept none worked out at report time from the Controller session its
      records name, over the whole machine, and for a project's report narrowed to its tasks
      with the machine's baseline beside them (MEAS-7). What a
      merge RECORDED of the Controller (its counters, the stored saving, the split) and any
      net are on each run's record and are not in it. Every total is `null`, not `0`, when
      nothing backs it; every total says how many tasks it covers
* disk(machine, env=None)            -> (CompletedProcess, [{"project", "bytes", "runs"}, ...])
* runs(machine, env=None)            -> (CompletedProcess, {"runs", "unreadable", "live_together"}):
      what `routemark runs --json` prints (OBS-5, OBS-8)
* console(machine, env=None)   -> a context manager: `routemark console` (CON-1) started the way a
      user starts it, with a browser that opens nothing, yielding a `Console` with `.port`,
      `.printed` (everything it has said so far), `.ask(address, method="GET", host=<its own>,
      cookie=<the one it set>)` -> (status, headers, body bytes), `.let_in()` (spends the one-time
      address it printed and keeps the cookie that sets), `.document(address)` -> the parsed JSON
      at one of `console_documents()`, and `.stop(a signal)` -> its exit code, or None when it had
      not ended within the bound. How the one-time address is printed and what the cookie is
      called live here, and the process is never left behind
* in_this_process()            -> a context manager: inside it every command of this file is run in
      THIS process, by the command line's own `main`, with the same words, in the pretend machine's
      environment. For a test that counts what a command STARTS (the sender, TEAM-4): its stand-in
      is in this process and would not be in another
* the_launcher_serving(machine, env=None) -> a context manager: Routemark's launcher (DELEG-10),
      its own `serve` started by hand as a plain process for this pretend machine and stopped by its
      pid when the block ends; nothing is registered with launchd. Inside it a `delegate` hands its
      run to the launcher and waits on the run's record. The machine's paths have to be short: a
      unix socket's path holds 104 bytes. Where the machine will not let a process reach a unix
      socket at all, the test declines to run and says why
* returned_with_its_run_going(done) -> True when a command that waits on a run (`wait`, or
      `delegate` with the launcher) came back with the run still going. It owns the exit code that has
* returned_for_a_question(done), ran_to_its_bound(done, up_to) and said_nothing_new(done) -> True
      when a `wait` that came back with its run going came back because its delegate asked a question,
      came back at the bound it was given, or said that nothing was new since it began (OBS-4, the
      founder's A of 2026-10-13). Which sentence says each lives here
* a_question_from_its_delegate(machine, run_id, words, number=1) -> None: the question a delegate
      writes into its run's ask folder, written the way the contract tells a delegate to write one,
      so a test can order a question against two waits. Where the folder is, the product is asked
* where_a_wait_keeps_what_it_printed(machine, run_id) -> Path: the place Routemark keeps which of a
      run's questions a wait has printed (OBS-4)
* a_wait_on_several(machine, run_ids, up_to) -> CompletedProcess: one `wait` on every run in `run_ids`,
      with a bound, as a person meets it (ROU-198); returned_for_a_question_of(done, run_id) -> True when
      it came back for `run_id`, still going, because that run's delegate asked a question
* The wake (OBS-9): install_fake_codex(machine, queue_exits=0, hangs=False, version_exits=None,
      says_on_stderr=None) and codex_lets_go(machine): the fake `codex` and how it answers;
      what_codex_was_asked_to_queue(machine) -> [(chat, message), ...]; a_codex_chat() and
      not_a_codex_chat(); delegate_with_the_wake(machine, repo, chat=None, wait_up_to="9m") ->
      CompletedProcess: `delegate --wake` as a Codex chat runs it; returned_with_the_wake_set_up(done),
      ended_on_a_wait_line(done, run_id) and why_the_wake_is_not_set_up(done); wake_record(machine,
      run_id), where_the_wake_is_kept(machine, run_id) and what_the_wake_record_says_of_the_end(machine,
      run_id); a_wake_record_that_is_a_link(machine, run_id, to) and a_wake_record_of_another_shape(
      machine, run_id); what_the_launcher_logged(machine), until_a_launcher_watches(machine, run_id,
      times) and until_the_wake_sweep_has_looked(machine, times); holding_the_wake_send(machine, run_id):
      the run's send held, as a launcher holds it while it sends; which_event_a_message_is_about(message,
      run_id) and the_command_a_message_names(message); what_runs_says_of_its_controller(machine,
      run_id) and what_a_document_says_of_its_controller(document, run_id) with said_its_controller_was_
      told(text), said_its_controller_was_not_told(text, exit_code) and said_it_is_not_known_whether_it_
      was_told(text) and said_its_controller_was_not_told_as_it_could_not_start(text);
      a_launcher_whose_wake_answer_is(answer), in this process only; nothing_of_the_fakes_goes_on(machine).
      The fix pass's: install_fake_codex_that_needs_the_asking_path(machine), as_a_codex_chat_with_its_
      helper(machine, chat) and a_launchd_agents_environment(machine) (his design answer 5: a shim that
      needs the asking command's PATH, a launcher with the system's PATH alone); a_wait_with_no_bound(
      machine, run_id, within) -> CompletedProcess or None (his answer 6); install_a_fake_codex_that_will_
      not_start(machine), as_a_codex_chat_finding_that_codex_first(machine, chat) and that_codex_can_no_
      longer_start(machine) (an OSError at the send); how_many_launchers_watch counts only the lines that
      start "watching run", and what_a_document_says_of_its_controller reads the waiting-for-a-decision
      entry alone (TRIAGE-BUILD row 10). The launcher's log is appended to, never started afresh
* what_the_console_says_the_queues_show(serving) -> [{"organisation", "run", "project", "person",
      "controller", "waits_on", "since", "confirmed"}, ...]: what a running console says the queues
      of the connected organisations show of this machine's runs (TEAM-15): the lines the service
      has confirmed as they stand, each with when
* what_the_console_says_is_not_confirmed(serving) -> [{"organisation", "run", "project", "person",
      "controller", "waits_on", "since"}, ...]: the lines it says this machine sends a queue that
      the service has not confirmed as they stand
* console_documents()          -> the addresses of the console's JSON documents
* console_page()               -> the addresses of its page
* console_run_document(run_id) -> the address of one run's own document
* console_skills_documents(name) -> the addresses of its two documents about skills, for a skill made
      on this machine called `name`: the list of every skill, then that one skill's own text
* a_record_holding(machine, account, called=None) -> the run id of an ordinary run record written
      by hand, holding exactly `account`, in a home Routemark made. For a record no command
      writes: one from an older Routemark, or one somebody edited
* sessions(machine, env=None)  -> (CompletedProcess, [{"harness", "session", "project", "runs",
      "copy_gone", "forget"}, ...]): the harness sessions Routemark started (MERGE-3, Q-12)
* run_record(machine, run_id)  -> the run's whole record as it is kept
* caught_up(machine, run_id)   -> the second capture a merge after a move made, or None:
      {"onto", "tree", "checks", "hidden_checks", "credential_scan"} (MERGE-1, DELEG-3)
* everything_kept(machine)     -> every path under Routemark's state home and the text of
      everything in it, as one string, so a test can say "this is nowhere under there"
      without knowing how the home is laid out. A link contributes its target's text too
* everything_kept_apart_from(machine, *where) -> the same, leaving out the places named:
      the delegate's own copy and the export written out of it, which ARE the result
* working_area_of(machine, run_id) -> {"copy", "store", "export"}: the three places an
      attempt's work sits in the working area, derived the same way
* a_working_area_a_finished_run_left_behind(machine, run_id, files=None) -> Path.
      What a merge that could not finish reclaiming would leave
* an_orphan_working_area(machine, files=None, called=None) -> Path. A working area no run
      record owns; `called` names it something else, for a name that must never be said back

These put a run's record out of step with itself, on purpose. Driving
Routemark there instead would take a second capture, which deletes the verdict
and the scan with it, and the tests would then pass with the mechanism they are
named for taken out. The surgery is record spelling, so it lives here:

* the_review_names_another_tree(machine, run_id, tree) -> None
* scans_that_are_not_the_scanners_own() -> [(what it is, in words, the record), ...]: shapes
      Routemark's own scanner does not write, which say nothing about the result either way
* the_recorded_scan_is(machine, run_id, scan) -> None

A scan that could NOT FINISH is not among those: it is made for real, by
leaving the scanner a file it will not read.

* more_than_the_scanner_will_read() -> a size of file the credential scanner will not read
      at all, asked of the scanner (SAFE-4)

Skills, and how they reach a Controller (SKILL-5, Q-18):

* where_skills_are(machine)     -> {"shipped", "own", "controller"}: the two folders skills
      are kept in inside the home, and the directory the Controller reads them from. Asked of
      the product, so no test spells the home's layout
* a_skill_of_this_machines_own(machine, name, text=None, files=None) -> Path. A skill made on
      this machine, written into `own/` BY THE TEST. Routemark never writes there
* a_skill_text(name, body=..., description=...) -> the text of a skill that passes the checker.
      `description` is the one line its frontmatter says the skill is for
* skills_that_ship(machine, skills) -> Path: a stand-in for the skills that ship inside the
      installed package, for a test about an update replacing them. `skills` is
      {name: text} or {name: {file name: text}}
* skills_install(machine, agree=True, shipped=None, env=None) -> (done, plan). `agree=False`
      is a user who does not say yes. `shipped` points the refresh at a stand-in for the
      package's own directory: that one argument is not a flag a user ever types, so the call
      goes in-process rather than through the command line
* skills_remove(machine, agree=True, env=None) -> (done, plan)
* skills_check(machine, path, env=None) -> (done, report) with "checked" (how many command
      lines were read) and "failures" ({"file", "line", "text", "why"})
* own_as_it_stands(machine)     -> every path under `own/`, each with its mode and either its
      bytes or where it points. Facts only: what a test compares before and after
"""

from __future__ import annotations

import contextlib
import http.client
import importlib
import json
import os
import pty
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

# The reviewer's harness and model, for the callers that are not about them
# (JUDGE-5). Fake, like the harness itself: nothing here reviews anything.
A_REVIEWING_HARNESS = "opencode"
A_REVIEWING_MODEL = "fake-reviewing-model"


@contextlib.contextmanager
def _standard_input(a_terminal):
    """What a command gets as its standard input: nothing, or a terminal (AUTO-4).

    Only standard input. Standard output and standard error stay the captured
    pipes they are for every command, so what a test reads is read the same way
    whoever ran it. Nothing is ever typed into the terminal and nothing is read
    from it: that it IS one is the whole of what Routemark asks.
    """
    if not a_terminal:
        yield subprocess.DEVNULL
        return
    ours, the_commands = pty.openpty()
    try:
        yield the_commands
    finally:
        os.close(the_commands)
        os.close(ours)


# A machine whose operating system has no sandbox Routemark can use (SAFE-3), made honestly: the
# whole command is started where `/usr/bin/sandbox-exec` may not be executed, which is what the
# product looks at, and everything else is allowed. Nothing inside the product is replaced. On a
# machine that has no `sandbox-exec` at all there is nothing to take away and the command runs as it is.
_SANDBOX_EXEC = "/usr/bin/sandbox-exec"
_WHERE_IT_MAY_NOT_BE_EXECUTED = f'(version 1)(allow default)(deny process-exec* (literal "{_SANDBOX_EXEC}"))'


# Whether the commands of this file are run in THIS process just now (`in_this_process`), innermost last.
_HERE: list[bool] = []


@contextlib.contextmanager
def in_this_process():
    """Inside the block, every command this file runs is run in THIS process: the command line's own
    `main`, given the same words, in the pretend machine's environment and directory, with what it
    printed handed back as a finished command's is.

    For the one thing a separate process cannot show a test: what a command STARTS. A test that
    counts the sender a command starts (TEAM-4) puts a harmless stand-in where that process is
    started, and a stand-in in this process is not there in another. Nothing a command is given
    changes: the words are the ones a user types, spelt by the same functions. A command that needs
    a terminal gets one here as it does in its own process: a real pseudo-terminal as its standard
    input, nothing typed into it and nothing read from it (`_standard_input`). A machine with no
    sandbox is not made this way.
    """
    _HERE.append(True)
    try:
        yield
    finally:
        _HERE.pop()


def _run_here(args, settings, cwd, at_a_terminal=False):
    """One command, in this process: `routemark.cli.main` with the words given, and what it printed.

    `at_a_terminal`: its standard input is a real pseudo-terminal for the length of the command, as a
    command in its own process gets one (`_standard_input`); nothing else about it changes."""
    import io
    from unittest import mock

    said, complained = io.StringIO(), io.StringIO()
    with _standard_input(at_a_terminal) as given, \
            (open(given, closefd=False) if at_a_terminal else contextlib.nullcontext(sys.stdin)) as stdin, \
            mock.patch.object(sys, "stdin", stdin), \
            mock.patch.dict(os.environ, settings, clear=True), contextlib.chdir(cwd), \
            contextlib.redirect_stdout(said), contextlib.redirect_stderr(complained):
        try:
            code = importlib.import_module("routemark.cli").main([str(word) for word in args])
        except SystemExit as stopped:  # the command line rejecting its own arguments
            code = stopped.code if isinstance(stopped.code, int) else 2
    return _Done(code, said.getvalue(), complained.getvalue())


def _run(machine, *args, env=None, cwd=None, at_a_terminal=False, no_sandbox_here=False):
    settings = dict(env if env is not None else machine.env())
    # The pretend machine scrubs the environment, PYTHONPATH with it, so a
    # subprocess would import whichever `routemark` is installed in the
    # interpreter rather than the source being tested -- in a git worktree,
    # that is another checkout's. Carry it through, and nothing else.
    source = os.environ.get("PYTHONPATH")
    if source and "PYTHONPATH" not in settings:
        settings["PYTHONPATH"] = source
    if _HERE:
        assert not no_sandbox_here, "not a command that is run in this process"
        return _run_here(args, settings, cwd or machine.tmp, at_a_terminal)
    command = [sys.executable, "-m", "routemark", *args]
    if no_sandbox_here and os.access(_SANDBOX_EXEC, os.X_OK):
        command = [_SANDBOX_EXEC, "-p", _WHERE_IT_MAY_NOT_BE_EXECUTED, *command]
    with _standard_input(at_a_terminal) as stdin:
        return subprocess.run(
            command,
            env=settings,
            cwd=cwd or machine.tmp,
            stdin=stdin,
            capture_output=True,
            text=True,
            timeout=60,
        )


def _json(done):
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError:
        raise AssertionError(
            f"expected JSON.\nexit={done.returncode}\nstdout={done.stdout}\nstderr={done.stderr}"
        ) from None


def discover(machine):
    done = _run(machine, "discover", "--json")
    return done.returncode, _json(done)["harnesses"]


def discover_plain(machine):
    """`discover` as a person reads it (not `--json`), with no project: the CompletedProcess."""
    return _run(machine, "discover")


# --- OpenCode 2.0 on a sandboxed project (ROU-181): the sentences, spelt here -----------------------

_ONLY_OPEN = "; open projects only"
_NO_LOGIN_OF_YOURS = ("'s own commands named no login file, so the delegate runs with none of your saved "
                      "logins. A login reaches it as the provider's environment variable you export yourself "
                      "(the harness's skill names the variable for each provider) in the shell you start your Controller "
                      "from: the delegate is given the environment Routemark runs in. Without one, a model that "
                      "needs a login will fail as not logged in.")


def said_it_runs_on_open_projects_only(done, harness: str) -> bool:
    """True when `discover`'s line for that harness says it cannot run on a sandboxed project."""
    return any(line.startswith(f"{harness} ") and line.endswith(_ONLY_OPEN) for line in done.stdout.splitlines())


def said_it_runs_with_none_of_your_logins(done, harness: str) -> bool:
    """True when `delegate` said, as the run started, that the delegate has none of the user's logins."""
    return f"{harness}{_NO_LOGIN_OF_YOURS}" in (done.stdout + "\n" + done.stderr).splitlines()


def the_stop_named_the_command_it_ran(done, command: str) -> bool:
    """True when a stop said which of the harness's commands Routemark ran and told the user to run it."""
    said = done.stdout + done.stderr
    return f"Routemark ran `{command}`" in said and f"Run `{command}` yourself, in your own terminal" in said


def home(machine):
    done = _run(machine, "home", "--json")
    return done.returncode, _json(done)["home"]


# --- how a command ends ------------------------------------------------------
#
# A hard stop is a refusal naming a requirement; anything loud and retryable is
# a problem. Which exit code each has, and how the requirement id is spelt in
# what was printed, is the command line's shape and lives here.

REFUSED, PROBLEM = 1, 2
STILL_GOING = 3  # a command that waits on a run came back, and the run goes on (`returned_with_its_run_going`)

_STOPPED = re.compile(r"Routemark stopped \(([A-Z]+-[0-9]+)\)")


def refused(done):
    """The requirement a command was refused for, or None when it was not refused.

    None for a command that succeeded, for one that ended in a loud, retryable
    problem, and for one that failed some other way: a test asking "was this
    refused, and for what" must never read a yes out of any of those.
    """
    if done.returncode != REFUSED:
        return None
    found = _STOPPED.search(done.stderr)
    return found.group(1) if found else None


def problem(done):
    """True when the command ended with a loud, retryable problem.

    Not success, not a refusal, and not argparse rejecting the arguments before
    anything ran: the command line says that its own way, and a test that took
    it for a problem would pass on a flag it had simply misspelt.
    """
    return done.returncode == PROBLEM and not done.stderr.lstrip().startswith("usage:")


def add_project(machine, repo, agree=True, env=None, containment=None):
    args = ["project", "add", str(repo)] + (["--yes"] if agree else [])
    if containment is not None:
        args += ["--containment", containment]
    return _run(machine, *args, env=env)


def add_project_here(machine, cwd):
    return _run(machine, "project", "add", "--yes", cwd=cwd)


def set_checks(repo, commands, containment="open"):
    """How this project's checks run (POL-5). The Controller's file, in the real repository.

    `containment` spells the first line of that file for a sandboxed project (SAFE-1). Left out,
    the file is the open project's it always was.
    """
    lines = ", ".join(json.dumps(command) for command in commands)
    Path(repo).joinpath("routemark.toml").write_text(
        f'containment = "{containment}"\ndata_policy = "unrestricted"\n'
        f"\n[checks]\ncommands = [{lines}]\n"
    )


def _checks_args(repo):
    return ["checks", "--project", str(repo)]


def checks(machine, repo, env=None):
    """The project's checks as they stand, run now (SAFE-1, POL-5). What the command did, and what it found.

    It keeps no record, so what it printed is all there is. A check that did not exit 0 makes the
    command exit non-zero with the document still printed: `a_check_did_not_pass` owns which code
    that is, and how it is told from a refusal.
    """
    done = _run(machine, *_checks_args(repo), "--json", env=env)
    return done, (_json(done) if done.stdout.strip() else None)


def checks_said(machine, repo, env=None):
    """The same checks, in the plain lines a person reads (not `--json`)."""
    return _run(machine, *_checks_args(repo), env=env)


def a_check_did_not_pass(done):
    """True when `checks` ran its checks and at least one did not exit 0.

    The exit code `try` has when its model did not answer, which is also a refusal's, so what was
    said tells them apart: a refusal names the requirement that stopped it, and checks that merely
    failed name none.
    """
    return done.returncode == REFUSED and refused(done) is None


def hidden_acceptance(machine, commands):
    """The hidden half of acceptance (JUDGE-2), written where `delegate --hidden` reads it.

    Outside the project directory, because that is what "hidden" means: a file
    inside it would be in the delegate's copy.
    """
    where = machine.tmp / "hidden.toml"
    where.write_text("commands = [" + ", ".join(json.dumps(command) for command in commands) + "]\n")
    return where


def _a_task_contract(task, acceptance):
    """The visible half of the contract (DELEG-1, JUDGE-2), as the file `--task` reads."""
    spelt = f"task = {json.dumps(task)}\n"
    if acceptance:
        spelt += "acceptance = [" + ", ".join(json.dumps(line) for line in acceptance) + "]\n"
    return spelt


def _delegate_args(machine, repo, task_text=None, hidden=None, after=None, task=None, acceptance=(),
                   began=None, estimate=None, kind=None,
                   harness="opencode", provider="fakeprovider", model="fake-model", instruction=None,
                   json_output=True, judging=False, controller=None, wait_up_to=None, budget=None,
                   new_session=False, wake=False, effort=None):
    # Track D (the paperwork round, 2026-09-26): a caller wanting the default that
    # `delegate` now takes off the record (DISC-2) passes harness/provider/model as
    # None, and the flag is left off the command line rather than given empty.
    # `--no-judge` (the one-command round, 2026-09-30): `delegate` judges a run that did work by
    # default, and every locked test judges through `judge()` below when it means to. Stopping short
    # keeps each test's meaning and its running time: the project's checks run once, not twice.
    # `judging=True` is the default a user meets: the run judged in the same call.
    args = ["delegate", "--project", str(repo)] + ([] if judging else ["--no-judge"])
    if harness is not None:
        args += ["--harness", harness]
    if provider is not None:
        args += ["--provider", provider]
    if model is not None:
        args += ["--model", model]
    if effort is not None:
        args += ["--effort", effort]  # DELEG-4: the level, passed to the harness as typed; left out, nothing
    if json_output:
        args += ["--json"]
    if after is None:
        where = machine.tmp / "task.toml"
        where.write_text(task_text if task_text is not None else _a_task_contract(
            task or "Write a greeting into greeting.txt.", acceptance))
        args += ["--task", str(where)]
    else:
        args += ["--after", after]
        if new_session:
            args += ["--new-session"]  # DELEG-8: a new harness session in the chain's copy, as asked
    if instruction is not None:
        # The Controller's new instruction goes in a file, never on the command line (DELEG-8).
        where = machine.tmp / "instruction.txt"
        where.write_text(instruction)
        args += ["--instruction", str(where)]
    if hidden is not None:
        args += ["--hidden", str(hidden)]
    args += _task_mark_args(began, estimate, kind)
    if controller is not None:
        args += ["--controller", controller]  # who started the run (OBS-7): free text, as typed
    if wait_up_to is not None:
        args += ["--wait-up-to", wait_up_to]  # a bound on the waiting, as typed: with the launcher only
    if budget is not None:
        args += ["--budget", str(budget)]  # DELEG-11: a budget in the delegate's own tokens; none holds nothing
    if wake:
        args += ["--wake"]  # OBS-9: the launcher sends one message into the Controller's chat for each event
    return args


def _task_mark_args(began=None, estimate=None, kind=None):
    """The marks a first attempt carries (MEAS-7, Q-17), as flags.

    A `datetime` is spelt in ISO 8601 here; anything else goes through as it was
    given, so a test about a time that does not parse can hand one over.
    """
    args = []
    if began is not None:
        args += ["--began", began.isoformat() if hasattr(began, "isoformat") else str(began)]
    if estimate is not None:
        args += ["--estimate", str(estimate)]
    if kind is not None:
        args += ["--kind", str(kind)]
    return args


def delegate(machine, repo, env=None, task_text=None, hidden=None, after=None,
             task=None, acceptance=(), began=None, estimate=None, kind=None,
             harness="opencode", provider="fakeprovider", model="fake-model", no_sandbox_here=False,
             instruction=None, judging=False, budget=None, controller=None, new_session=False,
             effort=None):
    done = _run(machine, *_delegate_args(machine, repo, task_text, hidden, after, task, acceptance,
                                         began, estimate, kind, harness, provider, model, instruction,
                                         judging=judging, budget=budget, controller=controller,
                                         new_session=new_session, effort=effort),
                env=env, no_sandbox_here=no_sandbox_here)
    # A delegation that failed still reports its account, with the facts of how
    # it ended in it (FIX-2), and beside them the kept log's path and the
    # harness's read command. One that ended in a loud problem printed no
    # account at all, and there is nothing to hand back.
    return done, (_json(done) if done.stdout.strip() else None)


def delegate_said(machine, repo, env=None, task_text=None, hidden=None, after=None,
                  task=None, acceptance=(), began=None, estimate=None, kind=None,
                  harness="opencode", provider="fakeprovider", model="fake-model", no_sandbox_here=False,
                  instruction=None, judging=False, controller=None, wait_up_to=None, budget=None,
                  new_session=False, effort=None):
    """The same delegation as a person meets it: what it printed, rather than the JSON.

    Track D's default says which combination it chose and where the choice came
    from in the FIRST line of plain output; `--json` puts that on stderr instead
    (Q-21), so the default's own test reads stdout here rather than the account.
    """
    return _run(machine, *_delegate_args(machine, repo, task_text, hidden, after, task, acceptance,
                                         began, estimate, kind, harness, provider, model, instruction,
                                         json_output=False, judging=judging, controller=controller,
                                         wait_up_to=wait_up_to, budget=budget, new_session=new_session,
                                         effort=effort),
                env=env, no_sandbox_here=no_sandbox_here)


def run_id_said(done):
    """The run id a plain `delegate` said, wherever it said it; None when none was."""
    found = _A_RUN_ID.search(done.stdout + done.stderr)
    return found.group(0) if found else None


def kept_log(machine, run_id):
    """The run's kept log, as the state home holds it (OBS-1)."""
    return (machine.state / "runs" / run_id / "output.log").read_text()


def harness_sessions(machine):
    """The session ids the fake harness still has, asked of the fake's own record of them (Q-12)."""
    kept = machine.bin / "sessions"
    return [line.split(" ", 1)[0] for line in kept.read_text().splitlines() if line.strip()] if kept.exists() else []


# --- the trial call (FIX-4) ---
#
# `routemark try` is not part of the loop: nothing requires it and nothing else
# runs it. It is here because it is a command on the command line, and this
# file is where the command line's shape lives.


def _try_args(harness, provider, model, effort=None, project=None):
    return ["try", "--harness", harness, "--provider", provider, "--model", model] + (
        ["--effort", effort] if effort is not None else []) + (  # FIX-4: a level is tried the same way
        ["--project", str(project)] if project is not None else [])  # through the proxy (2 A of 2026-10-30)


def try_a_model(machine, harness="opencode", provider="fakeprovider", model="fake-model", env=None, effort=None,
                project=None):
    """Ask a harness for a one-word reply (FIX-4). Returns what the command did and what it said.

    A trial keeps no record, so what it said is all there is: whether the
    harness was found, its exit code, whether it did work, its own last words
    and how long it took. It names no cause. With `project`, one that is not
    open, it goes through Routemark's proxy and says whether the request came
    through it.
    """
    done = _run(machine, *_try_args(harness, provider, model, effort, project), "--json", env=env)
    return done, (_json(done) if done.stdout.strip() else None)


def try_a_model_said(machine, harness="opencode", provider="fakeprovider", model="fake-model", env=None,
                     effort=None, project=None):
    """The same trial, in the plain lines a person reads (not `--json`)."""
    return _run(machine, *_try_args(harness, provider, model, effort, project), env=env)


# --- what a task cost, and work the Controller did itself (MEAS-3, MEAS-7, Q-17) ---


def _controller_session_dir(machine, project):
    """Where the Controller's own harness keeps its session records for `project`.

    Claude Code's layout, spelt here rather than asked of the product: a helper
    that asks the product where to write and then checks the product reads it
    proves only that the two agree with each other.
    """
    slug = "".join("-" if ch in "/." else ch for ch in str(Path(project).resolve()))
    return machine.user_home / ".claude" / "projects" / slug


def a_controller_session(machine, project, entries):
    """A synthetic transcript of the Controller's own session for `project` (MEAS-2).

    One line per entry, each its own message, so nothing here is the repeated
    content-block shape the reader has to fold together -- a test about the
    window wants each entry counted once and can say so plainly.
    """
    where = _controller_session_dir(machine, project)
    where.mkdir(parents=True, exist_ok=True)
    path = where / "a-session.jsonl"
    lines = []
    for number, entry in enumerate(entries, start=1):
        at = entry["at"]
        lines.append(json.dumps({
            "type": "assistant",
            "sessionId": "a-controller-session",
            "timestamp": at.isoformat() if hasattr(at, "isoformat") else str(at),
            "message": {
                "id": f"msg_{number}",
                "usage": {
                    "input_tokens": entry.get("input", 0),
                    "output_tokens": entry.get("output", 0),
                    "cache_read_input_tokens": entry.get("cache_read", 0),
                    "cache_creation_input_tokens": entry.get("cache_write", 0),
                },
            },
        }))
    path.write_text("\n".join(lines) + "\n")
    return path


def a_codex_session(machine, project, entries, session_id="sess-codex"):
    """A synthetic Codex rollout record for `project` (MEAS-2), Codex's own layout.

    Spelt here rather than asked of the product, the way Claude Code's is.
    **Each entry's counters are CUMULATIVE**, because a real
    `token_usage_record` carries that thread's running total and not a delta;
    a test that wants 700 tokens inside a window writes the total before it and
    the total after it, and the reader takes the difference.

    **An entry's `input` is FRESH input**, as a Claude Code entry's is. Codex's own
    `input_tokens` counts its `cached_input_tokens` inside it (its `total_tokens` is
    input plus output exactly), so it is written here as `input` plus `cache_read`,
    the shape a real rollout has, and the reader takes the cached part back out.
    """
    at = entries[0]["at"] if entries else datetime.now(timezone.utc)
    day = at if hasattr(at, "strftime") else datetime.now(timezone.utc)
    where = (machine.user_home / ".codex" / "sessions"
             / day.strftime("%Y") / day.strftime("%m") / day.strftime("%d"))
    where.mkdir(parents=True, exist_ok=True)
    path = where / f"rollout-{day.strftime('%Y-%m-%dT%H-%M-%S')}-{session_id}.jsonl"
    lines = [json.dumps({
        "type": "session_meta",
        "timestamp": _codex_time(day),
        "ordinal": 0,
        "payload": {"session_id": session_id, "cwd": str(Path(project).resolve())},
    })]
    for number, entry in enumerate(entries, start=1):
        when = entry["at"]
        lines.append(json.dumps({
            "type": "token_usage_record",
            "timestamp": _codex_time(when),
            "ordinal": number,
            "payload": {
                "thread_id": entry.get("thread", "thread-1"),
                "turn_id": f"turn-{number}",
                "thread_token_usage": {
                    "input_tokens": entry.get("input", 0) + entry.get("cache_read", 0),
                    "output_tokens": entry.get("output", 0),
                    "cached_input_tokens": entry.get("cache_read", 0),
                    "cache_write_input_tokens": entry.get("cache_write", 0),
                },
            },
        }))
    path.write_text("\n".join(lines) + "\n")
    return path


def _codex_time(when) -> str:
    """Codex writes its timestamps in milliseconds with a Z, not an offset."""
    if not hasattr(when, "isoformat"):
        return str(when)
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + \
        f"{when.microsecond // 1000:03d}Z"


def a_controller_session_that_will_not_parse(machine, project):
    """A transcript where the Controller's own harness keeps one, holding nothing readable."""
    where = _controller_session_dir(machine, project)
    where.mkdir(parents=True, exist_ok=True)
    path = where / "a-session.jsonl"
    path.write_text("this is not JSON\n{half an object\n")
    return path


def direct_begin(machine, repo, kind=None, env=None):
    """Start recording work the Controller does itself: a run whose worker is the Controller.

    No estimate: doing the work yourself saves nothing to set one against
    (MEAS-7), so `direct begin` does not take one.
    """
    args = ["direct", "begin", "--project", str(repo), "--json"] + _task_mark_args(kind=kind)
    done = _run(machine, *args, env=env)
    return done, (_json(done) if done.returncode == 0 else None)


def direct_end(machine, run_id, env=None):
    done = _run(machine, "direct", "end", "--run", run_id, "--json", env=env)
    return done, (_json(done) if done.returncode == 0 else None)


def cost_of(machine, run_id):
    """What the run's record says the task cost, or None when nothing was worked out."""
    return run_record(machine, run_id).get("cost")


def task_marks_of(machine, run_id):
    """The marks the first attempt of a chain carries: when it began, the estimate, the kind."""
    return run_record(machine, run_id).get("task")


# The id a run has. `delegate` makes it and says it before it hands anything
# over; which line it is on and how it is worded is the command line's shape.
_A_RUN_ID = re.compile(r"\b[0-9]{8}T[0-9]{6}-[0-9a-f]{6}\b")


class Delegating:
    """`routemark delegate`, started in the background, the way the Controller runs it.

    The Controller does not sit and wait for a delegation: it starts it, is
    given the run id, and asks how it is going. This is that, so a test can
    look at a run while it is still a run.

    Both streams are read by a thread each from the moment it starts, so
    neither can fill its pipe, and "has it said the id yet?" is a question
    about what has ARRIVED, which can be asked with a real bound. A blocking
    read cannot be: it waits as long as the run does and then answers as
    though it had been prompt.
    """

    def __init__(self, machine, args, env=None):
        settings = dict(env if env is not None else machine.env())
        source = os.environ.get("PYTHONPATH")
        if source and "PYTHONPATH" not in settings:
            settings["PYTHONPATH"] = source
        self.machine = machine
        self._said = []
        self.process = subprocess.Popen(
            [sys.executable, "-m", "routemark", *args], env=settings, cwd=machine.tmp,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self._readers = [threading.Thread(target=self._drain, args=(handle,), daemon=True)
                         for handle in (self.process.stdout, self.process.stderr)]
        for reader in self._readers:
            reader.start()

    def _drain(self, handle):
        for line in handle:
            self._said.append(line)

    def run_id(self, within=60):
        """The id `delegate` says before it launches the harness, wherever it says it."""
        ended = time.monotonic() + within
        while time.monotonic() < ended:
            found = _A_RUN_ID.search(self.said())
            if found:
                return found.group(0)
            time.sleep(0.02)
        raise AssertionError(f"no run id was said in {within}s: {self.said()}")

    def is_going(self):
        return self.process.poll() is None

    def stop(self, how=signal.SIGINT):
        """Stop it the way a person does: Ctrl-C, `kill`, or `kill -9`."""
        self.process.send_signal(how)

    def ended(self, within=60):
        code = self.process.wait(timeout=within)
        for reader in self._readers:
            reader.join(timeout=within)
        return code

    def kill(self):
        if self.process.poll() is None:
            self.process.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.process.wait(timeout=60)
        for reader in self._readers:
            reader.join(timeout=60)

    def said(self):
        return "".join(list(self._said))


def delegating(machine, repo, env=None, task_text=None, hidden=None, after=None,
               task=None, acceptance=()):
    """Start a delegation in the background. The caller ends it."""
    return Delegating(
        machine, _delegate_args(machine, repo, task_text, hidden, after, task, acceptance), env=env)


def progress(machine, run_id, env=None):
    """How a run is going, or how it went (OBS-1, OBS-2). Facts only; it changes nothing.

    -> (CompletedProcess, {"run", "running", "alive", "started", "ended", "seconds",
    "since_last_said", "steps", "usage", "message", "interrupted"})
    """
    done = _run(machine, "progress", "--run", run_id, "--json", env=env)
    return done, (_json(done) if done.returncode == 0 else None)


def progress_said(machine, run_id, env=None):
    """`progress` as a person meets it: its plain lines, not `--json` (FIX-2's facts are said there)."""
    return _run(machine, "progress", "--run", run_id, env=env)


def questions_asked(machine, run_id, env=None) -> list:
    """What the run's delegate has asked through its ask folder so far, as `progress --json` reads it."""
    _, told = progress(machine, run_id, env=env)
    return (told or {}).get("questions") or []


def answer(machine, run_id, number, words, env=None):
    """`routemark answer` (OBS-4): the Controller's answer to the question its delegate asked under `number`.

    The words go in a file, never on the command line, which is how the command takes them. What it
    printed, and its exit code.
    """
    where = machine.tmp / f"answer-to-{number}.txt"
    where.write_text(words)
    return _run(machine, "answer", "--run", run_id, "--question", str(number), "--answer", str(where), env=env)


def wait_said(machine, run_id, up_to, env=None):
    """`routemark wait` with a bound, as a person meets it: its plain lines, not `--json`."""
    return _run(machine, "wait", "--run", run_id, "--wait-up-to", up_to, env=env)


def a_wait_on_several(machine, run_ids, up_to, env=None):
    """`routemark wait` on several runs at once, with a bound, as a person meets it: its plain lines (ROU-198)."""
    return _run(machine, "wait", *(part for run_id in run_ids for part in ("--run", run_id)), "--wait-up-to", up_to,
                env=env)


def a_wait_with_no_bound(machine, run_id, within=60, env=None):
    """`routemark wait --run ID` with no bound, as a message of the wake names it: what it printed, or None
    when it had not returned within `within` seconds (it is then stopped, so nothing outlives the test)."""
    settings = dict(env if env is not None else machine.env())
    source = os.environ.get("PYTHONPATH")
    if source and "PYTHONPATH" not in settings:
        settings["PYTHONPATH"] = source
    command = [sys.executable, "-m", "routemark", "wait", "--run", run_id]
    waiting = subprocess.Popen(command, env=settings, cwd=machine.tmp, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        stdout, stderr = waiting.communicate(timeout=within)
    except subprocess.TimeoutExpired:
        waiting.kill()
        waiting.communicate()
        return None
    return subprocess.CompletedProcess(command, waiting.returncode, stdout, stderr)


def returned_with_its_run_going(done):
    """True when a command that waits on a run (`wait`, or `delegate` with the launcher) came back
    with the run still going: at its bound, on a signal, or because the run's delegate asked a
    question. Which exit code says so is the command line's shape and lives here."""
    return done.returncode == STILL_GOING


def _the_first_line(done) -> str:
    return (done.stdout.strip().splitlines() or [""])[0]


def returned_for_a_question(done) -> bool:
    """True when a command that waits on a run came back, the run still going, because the run's
    delegate asked a question (OBS-4). The sentence that says so is the command line's and lives here."""
    return returned_with_its_run_going(done) and "its delegate asked a question, so this wait returned" in \
        _the_first_line(done)


def returned_for_a_question_of(done, run_id) -> bool:
    """True when a wait on several runs came back for `run_id`, still going, because that run's delegate asked a
    question (ROU-198): its first line names the run it returned for, and the run's own first line follows."""
    lines = done.stdout.strip().splitlines()
    return (returned_with_its_run_going(done) and len(lines) > 1 and f"and returned for run {run_id}." in lines[0]
            and lines[1].startswith(f"Run {run_id} has not ended: its delegate asked a question, so this wait "
                                    "returned"))


def ran_to_its_bound(done, up_to) -> bool:
    """True when a `wait --wait-up-to UP_TO` came back, the run still going, because its bound passed."""
    return returned_with_its_run_going(done) and f"has not ended after {up_to} of waiting." in _the_first_line(done)


def said_nothing_new(done) -> bool:
    """True when a wait that came back at its bound said nothing was new since it began: no question, no end."""
    return "Nothing new since this wait began" in _the_first_line(done)


def a_question_from_its_delegate(machine, run_id, words, number=1, within=60):
    """The question a delegate asks: `NUMBER/question.txt` in its run's ask folder, written under a
    name of its own and renamed into place, as the contract's paragraph tells a delegate to.

    Written here rather than by the fake delegate so that a test can say exactly when a question
    is asked against two waits. Where the run's ask folder is, the product is asked; it is made
    before the harness starts, and this waits for it up to `within` seconds."""
    with _asking_the_product_about(machine):
        asks = importlib.import_module("routemark.asks")
        root, steps = asks._where(run_id, run_record(machine, run_id))
        folder = root.joinpath(*steps)
        ended = time.monotonic() + within
        while not folder.is_dir() and time.monotonic() < ended:
            time.sleep(0.05)
        assert folder.is_dir(), f"run {run_id}'s ask folder was never made"
        (folder / str(number)).mkdir()
        (folder / str(number) / "question.tmp").write_text(words + "\n")
        (folder / str(number) / "question.tmp").rename(folder / str(number) / asks.QUESTION)


def where_a_wait_keeps_what_it_printed(machine, run_id):
    """The file beside a run's record that says which of its questions a wait has printed (OBS-4)."""
    return machine.state / "runs" / run_id / importlib.import_module("routemark.waiting").PRINTED


def _a_unix_socket_can_be_reached(where) -> bool:
    """Whether this machine lets a process listen on a unix socket and connect to it. A sandbox the
    suite itself is run in may not (Codex's own does not)."""
    import socket

    path = str(Path(where) / "can-a-socket-be-reached")
    listening = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    asking = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        listening.bind(path)
        listening.listen(1)
        asking.settimeout(5)
        asking.connect(path)
        return True
    except OSError:
        return False
    finally:
        asking.close()
        listening.close()
        with contextlib.suppress(OSError):
            os.unlink(path)


@contextlib.contextmanager
def the_launcher_serving(machine, env=None):
    """Routemark's launcher (DELEG-10), answering for this pretend machine for the length of the block.

    Its own `serve`, started by hand as a plain process in the pretend machine's environment: nothing
    is registered with launchd, and it is stopped by its pid when the block ends, never by name. While
    it serves, a `delegate` on this machine hands its run over to it: the delegate is then the
    launcher's child, and the command waits on the run's record and can return while the run goes on.
    The machine's paths have to be SHORT: the launcher listens on a unix socket under the state home,
    a socket's path holds 104 bytes, and pytest's own temporary directories pass that before anything
    is added (`scratch.SHORT`); a machine whose paths are too long fails here, loudly. Whether the
    launcher listens yet is asked of the product, which writes what it is once it does.

    On a machine that will not let a process reach a unix socket at all, the test DECLINES to run and
    says why: nothing there could show what a command does with a launcher.
    """
    with _asking_the_product_for(machine, "routemark.launcher") as launcher:
        its_socket = str(launcher.socket_of(machine.state))
        assert len(its_socket.encode()) <= launcher.SOCKET_PATH_LIMIT, (
            f"this pretend machine's paths are too long for the launcher's socket ({its_socket})")
    if not _a_unix_socket_can_be_reached(machine.tmp):
        import pytest

        pytest.skip("this machine does not let a process reach a unix socket (a sandbox the suite itself "
                    "is run in), so Routemark's launcher cannot be served here")
    settings = dict(env if env is not None else machine.env())
    source = os.environ.get("PYTHONPATH")
    if source and "PYTHONPATH" not in settings:
        settings["PYTHONPATH"] = source

    def listens() -> bool:
        with _asking_the_product_for(machine, "routemark.launcher") as launcher:
            try:
                return isinstance(json.loads(launcher.facts_of(machine.state).read_text()), dict)
            except (OSError, ValueError):
                return False  # not there yet, or half written

    said = machine.tmp / "launcher-said.log"
    # Appended to, never started afresh: a second launcher served beside the first, or one served again
    # after it was stopped, writes after what the first said (OBS-9's tests read the whole of it).
    with open(said, "a") as written:
        agent = subprocess.Popen([sys.executable, "-m", "routemark", "launcher", "serve"], env=settings,
                                 cwd=machine.tmp, stdin=subprocess.DEVNULL, stdout=written, stderr=written)
    try:
        ended = time.monotonic() + 60  # a bound on waiting, never on the launcher
        while not listens() and agent.poll() is None and time.monotonic() < ended:
            time.sleep(0.05)
        assert agent.poll() is None and listens(), f"the launcher never began to listen:\n{said.read_text()}"
        yield agent
    finally:
        if agent.poll() is None:
            agent.terminate()
        try:
            agent.wait(timeout=60)
        except subprocess.TimeoutExpired:
            agent.kill()
            agent.wait(timeout=60)


# --- OBS-9: the wake, for a Codex Desktop Controller ---------------------------------------------
#
# With `delegate --wake`, Routemark's launcher sends one message into the chat of the Codex Controller
# that asked, through Codex's own `codex queue`, when the run's delegate asks a question and when the
# run ends. Here: the fake `codex` a test's machine has, how a command is told which chat it was started
# from, what a message and the record of the messages say, and which sentence says what. A test spells
# none of these itself.

FAKE_CODEX = Path(__file__).resolve().parents[1] / "fakes" / "bin" / "codex"
_CODEX_CONF = "codex-fake.conf"   # beside the fake, as its own header says
_CODEX_QUEUE_LOG = "codex-queue.log"


def a_codex_chat() -> str:
    """A chat id of the shape Codex gives one: a UUID."""
    import uuid

    return str(uuid.uuid4())


def not_a_codex_chat() -> str:
    """Hex digits and dashes that are not a UUID: what a Controller's session id could also look like."""
    return "abc-123-def"


def install_fake_codex(machine, *, queue_exits=0, hangs=False, version_exits=None, says_on_stderr=None):
    """The fake `codex` on the pretend machine's PATH, told how to answer.

    `queue_exits` is the exit code of every `codex queue`; `hangs` keeps a `codex queue` from exiting
    until `codex_lets_go`; `version_exits` makes `codex --version` exit with it and print no version;
    `says_on_stderr` is said on stderr by `--version` and by `queue` alike.
    """
    import shutil

    shutil.copy2(FAKE_CODEX, machine.bin / "codex")
    settings = {"exit": str(queue_exits)}
    if hangs:
        settings["hang"] = "1"
    if version_exits is not None:
        settings["versionexit"] = str(version_exits)
    if says_on_stderr is not None:
        settings["versionerr"] = settings["queueerr"] = says_on_stderr
    (machine.bin / _CODEX_CONF).write_text("".join(f"{name}={value}\n" for name, value in settings.items()))


_ONLY_ON_THE_ASKING_PATH = "only-on-the-asking-path"
_CODEX_HELPER = "codex-helper"


def install_fake_codex_that_needs_the_asking_path(machine, **codex) -> None:
    """The fake `codex` as an installed one can be (the founder's design answer 5, 2026-10-16): on the
    machine's PATH a `#!/bin/sh` shim that runs a helper found ONLY in a folder the asking command has on
    its PATH (`as_a_codex_chat_with_its_helper`), as an npm shim runs `node`. A process that has no more
    than the system's PATH cannot start it. It answers as `install_fake_codex` says, with the same log."""
    install_fake_codex(machine, **codex)
    itself = machine.bin / "codex-itself"
    (machine.bin / "codex").replace(itself)
    folder = machine.tmp / _ONLY_ON_THE_ASKING_PATH
    folder.mkdir(exist_ok=True)
    helper = folder / _CODEX_HELPER
    helper.write_text(f'#!/bin/sh\nexec "{itself}" "$@"\n')
    helper.chmod(0o755)
    shim = machine.bin / "codex"
    shim.write_text(f'#!/bin/sh\nexec {_CODEX_HELPER} "$@"\n')
    shim.chmod(0o755)


def as_a_codex_chat_with_its_helper(machine, chat) -> dict:
    """The environment of a command a Codex chat started, whose PATH also has the folder the shim's helper is in."""
    told = as_a_codex_chat(machine, chat)
    return {**told, "PATH": f"{machine.tmp / _ONLY_ON_THE_ASKING_PATH}:{told['PATH']}"}


# A second fake `codex`, found first, which a test then makes a file that is not a program (TRIAGE-BUILD row 10).
_A_FOLDER_OF_A_CODEX_THAT_WILL_NOT_START = "codex-that-will-not-start"


def install_a_fake_codex_that_will_not_start(machine) -> None:
    """A second fake `codex`, in a folder of its own: found first by `as_a_codex_chat_finding_that_codex_first`;
    it answers as a fake does until `that_codex_can_no_longer_start`."""
    import shutil

    folder = machine.tmp / _A_FOLDER_OF_A_CODEX_THAT_WILL_NOT_START
    folder.mkdir(exist_ok=True)
    shutil.copy2(FAKE_CODEX, folder / "codex")


def as_a_codex_chat_finding_that_codex_first(machine, chat) -> dict:
    told = as_a_codex_chat(machine, chat)
    return {**told, "PATH": f"{machine.tmp / _A_FOLDER_OF_A_CODEX_THAT_WILL_NOT_START}:{told['PATH']}"}


def that_codex_can_no_longer_start(machine) -> None:
    """The second fake `codex` made a file that is not a program: starting it is an OSError."""
    (machine.tmp / _A_FOLDER_OF_A_CODEX_THAT_WILL_NOT_START / "codex").chmod(0o644)


def a_launchd_agents_environment(machine) -> dict:
    """The environment a launcher has when launchd starts it: the machine's, with no more than the system's PATH."""
    return {**machine.env(), "PATH": "/usr/bin:/bin"}


def codex_lets_go(machine) -> None:
    """A `codex queue` that hangs exits now (within a tenth of a second), with the exit code it was given."""
    conf = machine.bin / _CODEX_CONF
    kept = [line for line in conf.read_text().splitlines() if not line.startswith("hang=")]
    conf.write_text("".join(f"{line}\n" for line in kept))


def what_codex_was_asked_to_queue(machine) -> list[tuple[str, str]]:
    """Every `codex queue` started on the pretend machine, as (chat, message), in order."""
    log = machine.bin / _CODEX_QUEUE_LOG
    if not log.is_file():
        return []
    return [tuple(line.split("\t", 1)) for line in log.read_text().splitlines() if "\t" in line]


def as_a_codex_chat(machine, chat) -> dict:
    """The environment of a command a Codex chat started: the machine's, with the chat it is told it is in."""
    return {**machine.env(), "CODEX_THREAD_ID": chat}


def delegate_with_the_wake(machine, repo, chat=None, wait_up_to="9m", controller="codex", json_output=False,
                           env=None):
    """`delegate --wake`, as a Codex Controller in the chat `chat` runs it, with `--wait-up-to` beside it,
    as the shipped skill passes it. `chat=None` is a command that was not told which chat started it."""
    settings = env if env is not None else (as_a_codex_chat(machine, chat) if chat is not None else machine.env())
    return _run(machine, *_delegate_args(machine, repo, json_output=json_output, controller=controller,
                                         wait_up_to=wait_up_to, wake=True), env=settings)


# The one line a command that waits on a run ends on when the wake is set up for it, in place of the
# `routemark wait` line; and the one line `delegate --wake` says when it cannot be set up.
_THE_WAKE_IS_SET_UP = "The wake is set up for this chat: end your turn."
_THE_WAKE_IS_NOT_SET_UP = "The wake is not set up for this run: "


def returned_with_the_wake_set_up(done) -> bool:
    """True when a command that waits on a run came back with the run going and ended on the wake's line."""
    lines = done.stdout.strip().splitlines()
    return returned_with_its_run_going(done) and bool(lines) and lines[-1].startswith(_THE_WAKE_IS_SET_UP)


def ended_on_a_wait_line(done, run_id) -> bool:
    """True when what a command printed ends on the exact `routemark wait` line for the run."""
    lines = done.stdout.strip().splitlines()
    return bool(lines) and lines[-1].startswith(f"routemark wait --run {run_id}")


def why_the_wake_is_not_set_up(done) -> str | None:
    """The reason `delegate --wake` gave for a wake it could not set up, or None when it said none."""
    for line in (done.stdout + done.stderr).splitlines():
        if line.startswith(_THE_WAKE_IS_NOT_SET_UP):
            return line[len(_THE_WAKE_IS_NOT_SET_UP):]
    return None


def where_the_wake_is_kept(machine, run_id) -> Path:
    """The record of a run's wake, beside the run's own record."""
    return machine.state / "runs" / run_id / importlib.import_module("routemark.wake").RECORD


def wake_record(machine, run_id) -> dict | None:
    """The run's wake record as it is kept, or None when there is none."""
    where = where_the_wake_is_kept(machine, run_id)
    return json.loads(where.read_text()) if where.is_file() and not where.is_symlink() else None


def what_the_wake_record_says_of_the_end(machine, run_id) -> dict | None:
    """The wake record's entry for the run's end, as kept, or None when there is none yet."""
    kept = wake_record(machine, run_id) or {}
    return next((event for event in kept.get("events") or [] if event.get("event") in ("ended", "gone")), None)


def a_wake_record_that_is_a_link(machine, run_id, to: Path) -> None:
    """A link where the run's wake record goes, to a file outside the home that holds one of the right shape:
    a wake set up for a chat, which has told it nothing yet."""
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_text(json.dumps(_a_wake_record_of_the_right_shape()) + "\n")
    where = where_the_wake_is_kept(machine, run_id)
    where.unlink(missing_ok=True)
    where.symlink_to(to)


def a_wake_record_of_another_shape(machine, run_id) -> None:
    """A plain file where the run's wake record goes, of the right shape but for one key it has no business with."""
    where = where_the_wake_is_kept(machine, run_id)
    where.unlink(missing_ok=True)
    where.write_text(json.dumps({**_a_wake_record_of_the_right_shape(), "send_to": "somewhere else"}) + "\n")


def _a_wake_record_of_the_right_shape() -> dict:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return {"controller": "codex", "chat": "01a13db7-423b-7992-ae88-cbfe85bb498a",
            "codex": "/usr/bin/true", "path": "/usr/bin:/bin", "codex_version": "0.0.0", "set_up": now,
            "launcher": {"pid": 1, "since": None}, "events": []}


def what_the_launcher_logged(machine) -> str:
    """Everything the launchers served by hand on this machine wrote to their log."""
    said = machine.tmp / "launcher-said.log"
    return said.read_text() if said.is_file() else ""


def how_many_launchers_watch(machine, run_id) -> int:
    """How many times a launcher served on this machine has said it watches the run for its Controller's chat:
    the lines that START with it, after the time each line begins with, so "no longer watching run ..." is
    never counted (TRIAGE-BUILD row 10)."""
    said = f"watching run {run_id} for its Controller's chat"
    return sum(1 for line in what_the_launcher_logged(machine).splitlines()
               if line.split(" ", 1)[-1].startswith(said))


def until_a_launcher_watches(machine, run_id, times=1, within=60) -> None:
    ended = time.monotonic() + within
    while how_many_launchers_watch(machine, run_id) < times and time.monotonic() < ended:
        time.sleep(0.05)
    assert how_many_launchers_watch(machine, run_id) >= times, (
        f"no launcher said it watches run {run_id} {times} time(s):\n" + what_the_launcher_logged(machine))


def how_many_wake_sweeps(machine) -> int:
    """How many times a launcher served on this machine has said its start-up sweep of the wakes is done."""
    return what_the_launcher_logged(machine).count("the wake sweep looked at ")


def until_the_wake_sweep_has_looked(machine, times=1, within=60) -> None:
    """Wait until `times` launchers served on this machine, in all, have made their start-up sweep."""
    ended = time.monotonic() + within
    while how_many_wake_sweeps(machine) < times and time.monotonic() < ended:
        time.sleep(0.05)
    assert how_many_wake_sweeps(machine) >= times, (
        f"no launcher said it made its sweep {times} time(s):\n" + what_the_launcher_logged(machine))


def nothing_of_the_fakes_goes_on(machine) -> None:
    """A fake `codex` that hangs exits, and a fake harness held running ends: nothing outlives its test for long."""
    (machine.bin / _CODEX_CONF).unlink(missing_ok=True)
    (machine.tmp / "hold").unlink(missing_ok=True)


def what_a_document_says_of_its_controller(document, run_id) -> str:
    """What a `runs` or console document says the run's Controller was told, every sentence, joined; "" for none.

    Read off the run's waiting-for-a-decision entry ALONE (`runs`' `waiting_for_a_decision`, which the
    console's attention document lists as `review`), so a field missing there is not hidden by the same words
    on another list (TRIAGE-BUILD row 10)."""
    said = []
    for listed in ("waiting_for_a_decision", "review"):
        for entry in (document or {}).get(listed) or []:
            if isinstance(entry, dict) and entry.get("run") == run_id:
                said += [str(line) for line in entry.get("controller_told") or []]
    return " ".join(said)


def what_runs_says_of_its_controller(machine, run_id) -> str:
    """What `runs --json` says the run's Controller was told, every sentence, joined; "" for none."""
    done, document = runs(machine)
    assert document is not None, done.stdout + done.stderr
    return what_a_document_says_of_its_controller(document, run_id)


@contextlib.contextmanager
def holding_the_wake_send(machine, run_id):
    """For the length of the block, the run's send is held as a launcher holds it while it sends."""
    import fcntl

    where = machine.state / "work" / f"{run_id}.wake.lock"
    where.parent.mkdir(parents=True, exist_ok=True)
    with open(where, "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(held, fcntl.LOCK_UN)


# Which event a message is about, by the words Routemark's message says for it.
_A_MESSAGE_SAYS = {"question": " asked question ", "ended": " has ended.", "held": " was held at its budget.",
                   "stopped": " was stopped.", "gone": " recorded no end and its process is gone."}


def which_event_a_message_is_about(message: str, run_id: str) -> str | None:
    """'question', 'ended', 'held', 'stopped' or 'gone', for a message about this run; None otherwise."""
    if not message.startswith(f"Routemark: run {run_id} "):
        return None
    return next((event for event, words in _A_MESSAGE_SAYS.items() if words in message), None)


def the_command_a_message_names(message: str) -> str | None:
    """The one `routemark` command a message tells its Controller to run, or None."""
    found = re.search(r"Run: (routemark [a-z]+ --run [0-9]{8}T[0-9]{6}-[0-9a-f]{6})$", message)
    return found.group(1) if found else None


def said_its_controller_was_told(text: str) -> bool:
    """True when a command said a message about the run reached its Controller's queue."""
    return "was told at" in text


def said_its_controller_was_not_told(text: str, exit_code: int) -> bool:
    """True when a command said its Controller was not told, with the exit code of the one try."""
    return "was not told that" in text and f"exited {exit_code}" in text


def said_its_controller_was_not_told_as_it_could_not_start(text: str) -> bool:
    """True when a command said its Controller was not told, because the `codex` it was to run could not start."""
    return "was not told that" in text and "codex could not be started" in text


def said_it_is_not_known_whether_it_was_told(text: str) -> bool:
    """True when a command said a message was started, whether Codex took it is not known, and it was not sent again."""
    return "whether Codex took it is not known" in text and "It was not sent again." in text


@contextlib.contextmanager
def a_launcher_whose_wake_answer_is(answer):
    """In THIS process (`in_this_process`), the launcher's answer about the wake reads as `answer`, whatever
    the launcher said: for a reply of a shape the asking command must not believe."""
    from unittest import mock

    launcher = importlib.import_module("routemark.launcher")
    real = launcher._exchange

    def exchanged(where, request, within=60):
        reply = real(where, request, within)
        if isinstance(request, dict) and "wake" in request and isinstance(reply, dict):
            reply = {**reply, "wake": answer}
        return reply

    with mock.patch.object(launcher, "_exchange", exchanged):
        yield


def stop(machine, run_id, by=None, env=None):
    """`routemark stop` (OBS-6), as a person runs it: what it printed and its exit code."""
    args = ["stop", "--run", run_id]
    if by is not None:
        args += ["--by", by]
    return _run(machine, *args, env=env)


def attribute(machine, run_id, whose, reason, by=None, env=None, category=None):
    """`routemark attribute` (FIX-6): whose a failed attempt, or one its review sent back, was; with
    `category`, the one finding category the Controller names for it (TEAM-1 format 5)."""
    args = ["attribute", "--run", run_id, whose, "--reason", reason]
    if by is not None:
        args += ["--by", by]
    if category is not None:
        args += ["--category", category]
    return _run(machine, *args, env=env)


def judge(machine, run_id, env=None):
    done = _run(machine, "judge", "--run", run_id, "--json", env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


def judge_said(machine, run_id, env=None):
    """`judge` as a person meets it: what it printed, rather than the JSON."""
    return _run(machine, "judge", "--run", run_id, env=env)


# The line `judge` prints for reading the result. The sentence that introduces
# it, and the command being the next line on its own, are the command line's
# shape and so live here.
_BEFORE_THE_DIFF_COMMAND = "writes nothing anywhere:"


def how_to_read_the_diff(done):
    """The one runnable command `judge` printed for reading the judged tree, or None.

    A test asking "was the user given a command they can run" must read a no
    out of a `judge` that printed none, so this hands back None rather than
    guessing at some other line.
    """
    _, marker, rest = (done.stdout + done.stderr).partition(_BEFORE_THE_DIFF_COMMAND)
    if not marker:
        return None
    for line in rest.splitlines():
        if line.strip():
            return line.strip()
    return None


# One numbered credential finding as `judge` and `merge` print it (SAFE-4).
_A_FINDING = re.compile(
    r"(?m)^\s*([0-9]+)\. (?:(?P<kind>.+) at (?P<at>.+) line (?P<line>[0-9]+)"
    r"|(?P<path>.+) could not be scanned \((?P<reason>.+)\))$"
)


def findings_said(done):
    """The numbered credential findings a command printed, in the order it printed them.

    The numbers are what SAFE-4 lets the user clear a finding by, so they have
    to reach the person where the finding is found. What each one is called and
    how the line reads is the command line's business, not a guarantee's.
    """
    said = []
    for found in _A_FINDING.finditer(done.stdout + done.stderr):
        if found.group("kind") is not None:
            said.append({"number": int(found.group(1)), "kind": found.group("kind"),
                         "path": found.group("at"), "line": int(found.group("line"))})
        else:
            said.append({"number": int(found.group(1)), "path": found.group("path"),
                         "reason": found.group("reason")})
    return said


def verdict(machine, run_id, verdict, reviewer=None, tree=None, findings=(), blocking=(), env=None,
            harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL, adversarial=False):
    """Record a verdict. `harness` and `model` are the reviewer's, and are facts (JUDGE-5).

    They are given fake defaults so the many callers that are about something
    else need not spell them; `harness=None` or `model=None` leaves one out, for
    a test that is about what happens then.

    A verdict is the Controller's review unless `adversarial` says it is an
    adversarial one, recorded beside that review (JUDGE-5).
    """
    args = ["verdict", "--run", run_id, verdict] + (["--adversarial"] if adversarial else [])
    for flag, value in (("--reviewer", reviewer), ("--tree", tree),
                        ("--harness", harness), ("--model", model)):
        if value is not None:
            args += [flag, value]
    for text in findings:
        args += ["--finding", text]
    for text in blocking:
        args += ["--blocking", text]
    done = _run(machine, *args, "--json", env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


# The two commands that are the user's, in person (AUTO-4): a merge that waives
# the review, and one that clears a credential finding.
THE_USERS_IN_PERSON = ("--waive-review", "--clear-credential")


def _the_users(args, in_person):
    """Whether this command is run at a terminal: one of the user's two, unless told otherwise."""
    return in_person and any(flag in args for flag in THE_USERS_IN_PERSON)


def merge(machine, run_id, accept=(), waive=None, cleared=(), cleared_by=None, tree=None, env=None,
          in_person=True, accept_check=()):
    args = ["merge", "--run", run_id]
    for number, reason in accept:
        args += ["--accept", f"{number}:{reason}"]
    # A check that did not pass, accepted by the number the judgement gave it (MERGE-2, JUDGE-4).
    for number, reason in accept_check:
        args += ["--accept-check", f"{number}:{reason}"]
    for number, why in cleared:
        args += ["--clear-credential", f"{number}:{why}"]
    if cleared_by is not None:
        args += ["--cleared-by", cleared_by]
    if tree is not None:
        args += ["--tree", tree]
    if waive is not None:
        args += ["--waive-review"]
        if "by" in waive:
            args += ["--waived-by", waive["by"]]
        if "reason" in waive:
            args += ["--reason", waive["reason"]]
    done = _run(machine, *args, "--json", env=env, at_a_terminal=_the_users(args, in_person))
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


def handed_over(done):
    """The command a refusal handed over for the user to run in person, or None (AUTO-4).

    How a handed-over command is marked is the product's to choose, so the line
    that marks it is asked of the product. The command is the one line fenced
    under it.
    """
    marked = importlib.import_module("routemark.skills").HANDOVER
    found = re.search(re.escape(marked) + r"\n+```\n(routemark [^\n]*)\n```", done.stderr)
    return found.group(1) if found else None


def as_the_user(machine, command, env=None):
    """Run a command Routemark handed over as the user would: as it was printed, at a terminal."""
    words = shlex.split(command)
    assert words[:1] == ["routemark"], f"not a routemark command: {command!r}"
    return _run(machine, *words[1:], env=env, at_a_terminal=True)


def merge_typing(machine, run_id, what, typed, reason, cleared_by=None, tree=None, env=None,
                 in_person=True):
    """A merge where the user typed `typed` where a finding's NUMBER belongs.

    `what` is "a clearing" or "an acceptance": which of the two takes a number
    is the command line's business, and so is what a number and its reason look
    like when they are typed together. This is for what the typed helpers above
    would never produce -- a number with a space in it, a key pasted over one --
    so nothing is validated on the way through: it goes as it was typed.
    """
    flags = {"a clearing": "--clear-credential", "an acceptance": "--accept"}
    args = ["merge", "--run", run_id, flags[what], f"{typed}:{reason}"]
    if cleared_by is not None:
        args += ["--cleared-by", cleared_by]
    if tree is not None:
        args += ["--tree", tree]
    return _run(machine, *args, env=env, at_a_terminal=_the_users(args, in_person))


def what_takes_a_finding_number():
    """The two things a user clears or accepts by a number `judge` printed (SAFE-4, JUDGE-4)."""
    return ("a clearing", "an acceptance")


def the_project_file():
    """What the file a project's policy and its acceptance live in is called (POL-1, DELEG-6).

    The Controller's file, in the real repository. Its name is the product's to
    choose, so a test that says "the delegate changed the project file" asks
    here rather than spelling it.
    """
    return importlib.import_module("routemark.project").FILE


def abandon(machine, run_id, env=None):
    return _run(machine, "abandon", "--run", run_id, env=env)


def clean_up(machine, env=None):
    done = _run(machine, "clean-up", "--json", env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


def disk(machine, env=None):
    done = _run(machine, "disk", "--json", env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


def sessions(machine, env=None):
    done = _run(machine, "disk", "--sessions", "--json", env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


def runs(machine, env=None):
    """Every run Routemark started that has not finished, as `runs --json` prints it (OBS-5, OBS-8)."""
    done = _run(machine, "runs", "--json", env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


# --- CON-1: the console, as a user meets it ----------------------------------

CONSOLE_DOCUMENTS = ("/api/runs", "/api/report", "/api/disk", "/api/attention", "/api/summary")
CONSOLE_PAGE = ("/", "/console.css", "/console.js", "/logo.png", "/favicon.png")
# The one-time address, as `routemark console` prints it: the loopback address, its port, and
# `/open/` with the token. Read off what it printed, the only place it is ever given.
_ONE_TIME = re.compile(r"http://127\.0\.0\.1:(\d+)(/open/[A-Za-z0-9_-]+)")


def console_documents():
    return CONSOLE_DOCUMENTS


def console_page():
    return CONSOLE_PAGE


def console_run_document(run_id):
    """The address of one run's own document (decision 5 of the redesign, 2026-09-30)."""
    return f"/api/run/{run_id}"


def console_skills_documents(name):
    """The addresses of the console's two documents about skills, for a skill made on this machine.

    The list of every skill in the home, then the own text of the one called
    `name` (CON-1's skills clauses, 2026-10-07). Addresses only: a test asks for
    each with `Console.ask` and reads what came back.
    """
    return ("/api/skills", f"/api/skill/own/{name}")


class Console:
    """`routemark console` running in the background, as a user starts it, with no browser opened.

    `BROWSER` is set to `true`, a program that reads no address and exits 0, so the standard
    library's opener reports success and nothing opens. What the console prints is drained from
    ONE place, a thread reading its one merged stream, so a test never has two readers on a pipe.
    """

    def __init__(self, machine, env=None):
        settings = dict(env if env is not None else machine.env())
        source = os.environ.get("PYTHONPATH")
        if source and "PYTHONPATH" not in settings:
            settings["PYTHONPATH"] = source
        settings["BROWSER"] = "true"
        self._process = subprocess.Popen(
            [sys.executable, "-m", "routemark", "console"], env=settings, cwd=machine.tmp,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self._said: list[str] = []
        self._lock = threading.Lock()
        self._found = threading.Event()
        self.port = None
        self._one_time = None
        self.cookie = None
        self._reader = threading.Thread(target=self._drain, daemon=True)
        self._reader.start()
        # A bound on waiting, never on the console: under load a start can be slow (60, not 5).
        self._found.wait(60)
        if self.port is None:
            self.kill()
            raise AssertionError(f"`routemark console` printed no one-time address:\n{self.printed}")

    def _drain(self):
        for line in self._process.stdout:
            with self._lock:
                self._said.append(line)
            found = _ONE_TIME.search(line)
            if found and self.port is None:
                self.port, self._one_time = int(found[1]), found[2]
                self._found.set()
        self._found.set()  # it ended: nobody waits for a line that will never come

    @property
    def printed(self) -> str:
        with self._lock:
            return "".join(self._said)

    def ask(self, address, method="GET", host=..., cookie=...):
        """One request, exactly as given. `host=None` sends no Host header; `cookie=None` no cookie."""
        host = f"127.0.0.1:{self.port}" if host is ... else host
        cookie = self.cookie if cookie is ... else cookie
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            connection.putrequest(method, address, skip_host=True, skip_accept_encoding=True)
            if host is not None:
                connection.putheader("Host", host)
            if cookie is not None:
                connection.putheader("Cookie", cookie)
            connection.endheaders()
            answer = connection.getresponse()
            return answer.status, answer.headers, answer.read()
        finally:
            connection.close()

    def let_in(self):
        """Spend the one-time address, as the browser would, and keep the cookie it set."""
        status, headers, body = self.ask(self._one_time, cookie=None)
        assert status == 303, f"the one-time address answered {status}: {body!r}"
        self.cookie = headers["Set-Cookie"].split(";", 1)[0]
        return status

    def document(self, address):
        status, _, body = self.ask(address)
        assert status == 200, f"{address} answered {status}: {body!r}"
        return json.loads(body)

    def stop(self, which=signal.SIGINT, within=60):
        """Tell it to end, as Ctrl-C or a closing terminal does. Its exit code, or None past the bound."""
        self._process.send_signal(which)
        try:
            return self._process.wait(timeout=within)
        except subprocess.TimeoutExpired:
            return None

    def kill(self):
        if self._process.poll() is None:
            self._process.kill()
            self._process.wait(timeout=60)
        self._reader.join(timeout=60)


@contextlib.contextmanager
def console(machine, env=None):
    """`routemark console`, started and never left behind."""
    started = Console(machine, env)
    try:
        yield started
    finally:
        started.kill()


def a_record_holding(machine, account, called=None):
    """An ordinary run record, written by hand, holding exactly `account`. Its run id.

    The home is made by Routemark's own code, so what marks it as Routemark's is the product's
    to say, not this file's. The record is a file in `runs/` like any other, and nothing that
    reads records can tell it from one a command wrote.
    """
    from unittest import mock

    with mock.patch.dict(os.environ, {"ROUTEMARK_HOME": str(machine.state)}):
        importlib.import_module("routemark.state").open_home()
    run_id = called or f"20200103T040506-{os.urandom(3).hex()}"
    where = machine.state / "runs" / run_id
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps(account))
    return run_id


def report(machine, project=None, env=None):
    """What delegation has cost and saved, and whose the failures and the work sent back were (MEAS-4, MEAS-6,
    MEAS-7).

    Read-only. `project=None` is the whole machine; a directory reports one
    project's own record.
    """
    args = ["report", "--json"] + (["--project", str(project)] if project is not None else [])
    done = _run(machine, *args, env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


def report_said(machine, project=None, env=None):
    """The same report, in the plain lines a person reads (not `--json`)."""
    args = ["report"] + (["--project", str(project)] if project is not None else [])
    return _run(machine, *args, env=env)


def _for_the_organisation(org):
    """How `summary` is asked for one organisation's document: nothing more when it is the whole machine's."""
    return ("--org", org) if org is not None else ()


def summary(machine, env=None, org=None):
    """TEAM-1: the one read-only document of this machine's facts, as `summary --json` prints it.

    With `org`, the document for that organisation: the same one, narrowed to the projects whose own
    file names it, which is what is sent to it.
    """
    done = _run(machine, "summary", "--json", *_for_the_organisation(org), env=env)
    return done, (json.loads(done.stdout) if done.returncode == 0 else None)


def summary_said(machine, env=None, org=None):
    """The same document as `summary` prints it for a person (not `--json`)."""
    return _run(machine, "summary", *_for_the_organisation(org), env=env)


def name_the_organisation(repo, org=None, name=None):
    """The project's own file, saying which organisation its facts are for and, where one is given,
    the name the project has there (TEAM-1: nothing but the project's own file can name one). Put at
    the top of the file, as a person adds them: a key written after `[checks]` would belong to that table."""
    project = importlib.import_module("routemark.project")
    where = Path(repo) / the_project_file()
    lines = [f'{key} = "{value}"\n' for key, value in ((project.NAME, name), (project.ORG, org))
             if value is not None]
    where.write_text("".join(lines) + where.read_text())


def the_machines_id_file(machine):
    """Where the state home keeps the machine's id (TEAM-1): its own small file, named by the product."""
    return machine.state / importlib.import_module("routemark.state").MACHINE_ID


def console_summary_document():
    """The address the console serves the summary at (TEAM-1): the same document `summary --json` prints."""
    return "/api/summary"


def what_the_console_says_the_queues_show(serving) -> list:
    """What a running console says the queues of this machine's connected organisations show (TEAM-15):
    one entry for each waiting line the service has confirmed as it stands, the organisation's name,
    the line's own six facts and when the service confirmed them. Which of its documents carries
    them, and under what name, is this file's."""
    return serving.document("/api/attention")["queues_show"]


def what_the_console_says_is_not_confirmed(serving) -> list:
    """The waiting lines a running console says this machine sends an organisation's queue and the
    service has not confirmed as they stand: the organisation's name and the line's own six facts."""
    return serving.document("/api/attention")["queues_unconfirmed"]


def opt_in_to_task_text_in_summary(repo):
    """The project's own file, saying its task text goes in the summary (TEAM-1; the founder's 3 A: the
    project's own file is the only switch). Put at the top of the file: a key written after `[checks]`
    would belong to that table."""
    key = importlib.import_module("routemark.project").TASK_TEXT_IN_SUMMARY
    where = Path(repo) / the_project_file()
    where.write_text(f"{key} = true\n" + where.read_text())


def run_record(machine, run_id):
    return json.loads((machine.state / "runs" / run_id / "run.json").read_text())


def caught_up(machine, run_id):
    """The second capture a merge after the branch moved made on the run, or None when there is none.

    {"onto", "tree", "checks", "hidden_checks", "credential_scan"}: the commit the branch had moved
    to, the combined tree, and what the project's checks and the credential scan said of that tree
    (MERGE-1, DELEG-3). Where the record keeps it is this file's business.
    """
    judgement = run_record(machine, run_id).get("judgement") or {}
    return judgement.get("caught_up")


def strip_measurement(machine, run_id):
    """Make a merged or abandoned run look like one from before this machine measured tasks.

    Every existing scratch home has runs like this: `report` (MEAS-4, MEAS-6,
    MEAS-7) has to be robust to them, counted as "no cost recorded", never as
    zero cost.
    """
    _rewrite(machine, run_id, lambda written: (written.pop("task", None), written.pop("cost", None)))


def corrupt_record(machine, run_id):
    """Make a run's own record unreadable, the way a half-written or damaged file would be.

    `report` walks every record under the home; one it cannot parse is skipped
    and counted, never silently dropped.
    """
    (machine.state / "runs" / run_id / "run.json").write_text("{not json\n")


def mark_interrupted_and_failed(machine, run_id):
    """Make a run look like one a person stopped by hand that a review then failed.

    Driving Routemark there means stopping a real attempt and then judging what
    it left, which is a slow, timing-bound dance for a fact the record states in
    two keys. A person's stop is never a failure, whatever a later review says
    about what it left, and this is the record that says both at once.
    """
    def _both(written):
        written["interrupted"] = {"at": "2026-09-20T00:00:00+00:00", "by": "a person, by hand"}
        written["review"] = {"verdict": "fail", "tree": "0" * 40, "harness": "opencode",
                             "model": "fake-reviewing-model", "findings": [],
                             "recorded": "2026-09-20T00:00:01+00:00"}
    _rewrite(machine, run_id, _both)


def a_record_that_is_a_link_to_one_outside_the_home(machine, account, called=None):
    """A record directory under `runs/`, named like a run, that is a LINK to somewhere else.

    On an open project a delegate can reach the state home and can make one of
    these. Nothing that walks `runs/` may follow it: what it points at is
    outside the home, and a reader that reads through it reads a file nobody
    put there and prints whatever is in it.
    """
    outside = machine.tmp / "outside-the-home" / "planted"
    outside.mkdir(parents=True, exist_ok=True)
    (outside / "run.json").write_text(json.dumps(account))
    where = machine.state / "runs" / (called or "20200102T030405-abcdef")
    where.parent.mkdir(parents=True, exist_ok=True)
    where.symlink_to(outside, target_is_directory=True)
    return where


def a_record_whose_run_json_is_a_link_outside_the_home(machine, account, called=None):
    """An ordinary record directory whose `run.json` is a LINK to a file outside the home."""
    outside = machine.tmp / "outside-the-home"
    outside.mkdir(parents=True, exist_ok=True)
    planted = outside / "planted-run.json"
    planted.write_text(json.dumps(account))
    where = machine.state / "runs" / (called or "20200102T030406-abcdef")
    where.mkdir(parents=True, exist_ok=True)
    (where / "run.json").symlink_to(planted)
    return where


def _everything_under(root, leave_out=()):
    """Every path under `root` and the text of every file, as one string.

    What a test does with this is search it, so it is text: bytes that are not
    UTF-8 are replaced character by character, which keeps every ASCII run --
    and a credential is an ASCII run -- findable where it sits. A link is
    listed by its own name AND by where it points, because a link's target is
    text somebody chose and can carry a value like any other.
    """
    leave_out = [Path(where).resolve() for where in leave_out]
    parts = []
    for path in sorted(root.rglob("*")) if root.is_dir() else []:
        here = path.resolve()
        if any(here == where or where in here.parents for where in leave_out):
            continue
        parts.append(str(path))
        if path.is_symlink():
            parts.append(str(path.readlink()))
        elif path.is_file():
            parts.append(path.read_bytes().decode("utf-8", "replace"))
    return "\n".join(parts)


def everything_kept(machine):
    """Every path under Routemark's state home, and the text of everything in it.

    For a test that has to say a value is nowhere under it. Where the home puts
    things is this file's business, so the test walks nothing and names no
    directory.
    """
    return _everything_under(machine.state)


def everything_kept_apart_from(machine, *the_result_itself):
    """The same, leaving out the places named: the delegate's own work.

    A delegate's private copy is the result, and so is the export written out
    of it, and a result is exactly where SAFE-4 expects a credential to be:
    Routemark blocks the merge rather than reaching into the delegate's work
    and editing it. What must never hold a value is everything else -- the
    run's record, the output Routemark kept of what the delegate said, and
    whatever else lives under the home.

    The caller gives those places, out of what Routemark handed it: the copy
    from `delegate`'s account, the export from what `judge` reported. Nothing
    here asks the product where they are, because a helper that asks the
    product and then agrees with it proves nothing.
    """
    return _everything_under(machine.state, the_result_itself)


def credential_scan_at_stop(machine, run_id):
    """What the credential scan found when the attempt stopped (SAFE-4), as it was recorded."""
    return run_record(machine, run_id)["credential_scan"]


# The one line `judge`, `merge` and a stopping attempt say for credential-shaped
# strings the start commit already held, unchanged (SAFE-4, 2026-09-23).
_ALREADY_THERE = re.compile(
    r"(?P<count>[0-9]+) credential-shaped strings? (?:was|were) already in (?P<commit>\S+), unchanged, "
    r"in (?P<files>[0-9]+) files? \((?P<named>[^\n]*)\); (?:it is|they are) not what this attempt "
    r"brought in"
)


def already_there_said(done):
    """What a command said of hits already in the start commit, or None when it said nothing.

    {"count": how many, "commit": the start commit as said, "files": how many
    files, "named": the files as they were named, in one string}. A hit said
    this way is a fact and not a finding: it has no number and nothing clears it.
    """
    found = _ALREADY_THERE.search(done.stdout + done.stderr)
    if found is None:
        return None
    return {"count": int(found.group("count")), "commit": found.group("commit"),
            "files": int(found.group("files")), "named": found.group("named")}


def already_there(scan):
    """The hits a recorded scan holds as already in the start commit, [] when it compared and found none.

    None when the scan compared nothing with the start commit (a record written
    before SAFE-4's 2026-09-23 wording, or a start that could not be read).
    """
    return scan.get("already_there")


def what_a_clean_up_found(report, where):
    """What `clean-up` reported finding in the working area at `where`, or None.

    `where` is a path a test made, so this finds its entry by that and hands
    back the hits and what went unscanned, however the report spells them.
    """
    for entry in report["found"]:
        if entry["path"] == str(where):
            return {"complete": entry["complete"], "hits": entry["hits"],
                    "unscanned": entry["unscanned"]}
    return None


def credential_scan_at_reclaim(machine, run_id):
    """What the scan of a run's working area found when it was reclaimed (SAFE-4).

    A run that has finished has a record to keep its scan on, which is where
    the reclaim puts it; an orphan has none, and `what_a_clean_up_found` is
    where that one is.
    """
    return (run_record(machine, run_id).get("reclaimed") or {}).get("credential_scan")


def more_than_the_scanner_will_read():
    """A size of file the credential scanner will not read at all, so its scan cannot finish.

    Asked of the scanner rather than written down here, so a test that wants an
    unfinished scan gets a real one however that limit moves.
    """
    return importlib.import_module("routemark.credentials").MAX_SCAN_BYTES + 1


def record_kinds():
    return importlib.import_module("routemark.state").RECORD_KINDS


# --- the working area --------------------------------------------------------
#
# Where an attempt's copy, its store and its export sit is derived from the
# state home and the run's id, never taken from a record. Rather than spell that
# derivation a second time here, the product is asked: the answers below are the
# ones it will act on.


@contextlib.contextmanager
def _asking_the_product_about(machine):
    """The product's own modules, pointed at this pretend machine's state home."""
    was = os.environ.get("ROUTEMARK_HOME")
    os.environ["ROUTEMARK_HOME"] = str(machine.state)
    try:
        yield importlib.import_module("routemark.judge")
    finally:
        if was is None:
            os.environ.pop("ROUTEMARK_HOME", None)
        else:
            os.environ["ROUTEMARK_HOME"] = was


def working_area_of(machine, run_id):
    """The three places an attempt's work sits: the copy, the Controller's store, the export."""
    with _asking_the_product_about(machine) as judge:
        account = run_record(machine, run_id)
        work = judge.the_working_area()
        return {"copy": work / judge.a_copy_of_its_own(run_id, account),
                "store": work / (run_id + judge.OBJECTS),
                "export": work / (run_id + judge.JUDGED)}


def _a_working_area(machine, name, files):
    with _asking_the_product_about(machine) as judge:
        where = judge.the_working_area() / name
    where.mkdir(parents=True, exist_ok=True)
    for called, content in (files or {"bulk.bin": "0" * 1024}).items():
        where.joinpath(called).write_text(content)
    return where


def a_working_area_a_finished_run_left_behind(machine, run_id, files=None):
    """What a merge that could not finish taking the working area back would leave."""
    return _a_working_area(machine, run_id, files)


def an_orphan_working_area(machine, files=None, called=None):
    """A working area no run record owns: named like a run that this machine has never had.

    `called` names it something else. A directory's own name is text somebody
    chose, and a test may need it to be text that must never be said back.
    """
    return _a_working_area(machine, called or "20200101T000000-abcdef", files)


# --- putting a run's record out of step with itself, on purpose --------------


def _rewrite(machine, run_id, change):
    where = machine.state / "runs" / run_id / "run.json"
    written = run_record(machine, run_id)
    change(written)
    where.write_text(json.dumps(written))


def the_review_names_another_tree(machine, run_id, tree):
    """Make the run's review name `tree`, leaving the judgement where it is.

    The review moves rather than the judgement, so what the run is judged on
    stays a result Routemark actually has: with the comparison taken out, the
    merge then goes all the way through, and the test that says it must not can
    see that it did.
    """
    _rewrite(machine, run_id, lambda written: written["review"].__setitem__("tree", tree))


def scans_that_are_not_the_scanners_own():
    """Recorded scans of shapes Routemark's own scanner does not write, and what each one is.

    Not a scan that could not finish -- that one is made for real, by leaving
    the scanner a file it will not read -- but records that say nothing at all
    about whether the result is clean, and so are not evidence that it is.
    """
    return [
        ("a record that says it finished and lists something it could not look at",
         {"complete": True, "hits": [],
          "unscanned": [{"path": "big.bin", "reason": "the file is larger than 5000000 bytes"}]}),
        ("a record with no list of what went unscanned at all",
         {"complete": True, "hits": []}),
        ("a record whose `complete` is a word rather than an answer",
         {"complete": "yes", "hits": [], "unscanned": []}),
        ("a record whose hits are not a list of hits",
         {"complete": True, "hits": "none", "unscanned": []}),
        ("a record with nothing in it", {}),
    ]


def the_recorded_scan_is(machine, run_id, scan):
    """Make the credential scan recorded with the run's judgement be exactly `scan`."""
    _rewrite(machine, run_id,
             lambda written: written["judgement"].__setitem__("credential_scan", scan))


# --- skills, and how they reach a Controller (SKILL-5, Q-18) -----------------
#
# Where the two folders sit inside the home, and where the Controller reads its
# skills, are the product's to decide. They are asked for rather than spelt
# here, the same way the working area is above.


@contextlib.contextmanager
def _asking_the_product_for(machine, module, also=None):
    """A product module, with HOME and the state home pointed at this pretend machine.

    `CODEX_HOME` and `CLAUDE_CONFIG_DIR` move a Controller's whole home, so
    both are cleared here unless the test sets one: a real one in the
    environment running the suite would otherwise point the product at the
    founder's own Codex or Claude Code. `also` sets any other variable for the
    duration, and None in it clears one.
    """
    managed = {"HOME": str(machine.user_home), "ROUTEMARK_HOME": str(machine.state),
               "CODEX_HOME": None, "CLAUDE_CONFIG_DIR": None, **(also or {})}
    was = {name: os.environ.get(name) for name in managed}
    for name, value in managed.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = str(value)
    try:
        yield importlib.import_module(module)
    finally:
        for name, before in was.items():
            if before is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = before


def where_skills_are(machine, codex_home=None, claude_config_dir=None):
    """The two folders skills are kept in, and the directory each Controller reads.

    `controllers` is every Controller Routemark can see on this machine, by
    name; `claude` and `codex` are the two by the names the tests use, whether
    or not Routemark can see them, so that a test can look at a folder that
    should NOT have been made.
    """
    with _asking_the_product_for(
            machine, "routemark.skills",
            also={"CODEX_HOME": codex_home, "CLAUDE_CONFIG_DIR": claude_config_dir}) as skills:
        return {"shipped": skills.shipped_dir(), "own": skills.own_dir(),
                "controllers": {c["name"]: c["dir"] for c in skills.controllers()},
                "claude": skills.controller_dir(), "codex": skills.codex_dir()}


def a_skill_text(name, body="Run `routemark discover` to see what is on the machine.\n",
                 description="A skill, for a test."):
    """The text of a skill that passes the checker: frontmatter, then whatever it says.

    `description` is what its frontmatter says the skill is for, on that one line.
    """
    return f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n\n{body}"


def a_skill_of_this_machines_own(machine, name, text=None, files=None):
    """A skill made on this machine, written into `own/` BY THE TEST.

    Routemark never writes anything under `own/` (Q-18), so a test that needs
    one there puts it there itself. The home is opened first, through the
    product's own function, so that what the test leaves is marked as
    Routemark's state rather than a stranger's directory (INST-2).
    """
    with _asking_the_product_for(machine, "routemark.skills") as skills:
        importlib.import_module("routemark.state").open_home()
        where = skills.own_dir() / name
    where.mkdir(parents=True, exist_ok=True)
    where.joinpath("SKILL.md").write_text(text if text is not None else a_skill_text(name))
    for called, content in (files or {}).items():
        where.joinpath(called).write_text(content)
    return where


def skills_that_ship(machine, skills):
    """A stand-in for the directory of skills that ships inside the installed package.

    `skills` is {name: text} or {name: {file name: text}}. A test about an
    update replacing the shipped skills hands one of these to `skills_install`.
    """
    root = Path(tempfile.mkdtemp(prefix="packaged-", dir=machine.tmp))
    for name, content in skills.items():
        where = root / name
        where.mkdir(parents=True)
        files = content if isinstance(content, dict) else {"SKILL.md": content}
        for called, text in files.items():
            where.joinpath(called).write_text(text)
    return root


class _Done:
    """What an in-process call hands back, shaped like a command that has finished."""

    def __init__(self, returncode, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def skills_install(machine, agree=True, shipped=None, env=None, codex_home=None,
                   claude_config_dir=None):
    """Link the skills in the home into the Controller, on the user's yes.

    With no `shipped`, this is the command a user runs. `shipped` points the
    refresh at a stand-in for the directory inside the installed package, which
    is not something a user ever names -- there is no flag for it and no setting
    -- so that one call goes straight to the function the command line calls.
    """
    if shipped is None:
        args = ["skills", "install"] + (["--yes"] if agree else [])
        done = _run(machine, *args, "--json", env=env)
        return done, (_json(done) if done.returncode == 0 else None)
    with _asking_the_product_for(
            machine, "routemark.skills",
            also={"CODEX_HOME": codex_home, "CLAUDE_CONFIG_DIR": claude_config_dir}) as skills:
        said = []
        plan = skills.install(agree=agree, shipped=Path(shipped), say=said.append)
        plan = {**plan, "said": "\n".join(str(line) for line in said)}
    return _Done(0), plan


def skills_remove(machine, agree=True, env=None, name=None):
    """Take away the links Routemark made, on the user's yes: every one, or, with `name`, that one skill's
    alone (the skill's folder name, as the user types it)."""
    args = ["skills", "remove"] + ([name] if name is not None else []) + (["--yes"] if agree else [])
    done = _run(machine, *args, "--json", env=env)
    return done, (_json(done) if done.returncode == 0 else None)


def skills_check(machine, path, env=None):
    """Read a skill, or a directory of skills, and report what it gets wrong."""
    done = _run(machine, "skills", "check", str(path), "--json", env=env)
    return done, (_json(done) if done.stdout.strip() else None)


def own_as_it_stands(machine):
    """Every path under `own/`, with its mode and either its bytes or where it points.

    Facts, and only facts: a test compares one of these with another and says
    nothing about how the folder is laid out. A link is recorded by where it
    points and never followed, so a link swapped for a copy of the same bytes
    shows up as the change it is.
    """
    root = where_skills_are(machine)["own"]
    if not root.is_dir():
        return {"there": False}
    standing = {"there": True}
    for path in sorted(root.rglob("*")):
        name = str(path.relative_to(root))
        mode = path.lstat().st_mode
        if path.is_symlink():
            standing[name] = (mode, "points at", str(path.readlink()))
        elif path.is_dir():
            standing[name] = (mode, "a folder")
        else:
            standing[name] = (mode, "holds", path.read_bytes())
    return standing


# --- the team's lines, as `delegate` says them (the intelligence round, 2026-10-17) ------------------------


def the_kept_briefing_file(machine, org):
    """Where the state home keeps an organisation's briefing: its folder of the organisation's, the file
    named by the product, beside the connection and the receipts."""
    import hashlib

    organisations = importlib.import_module("routemark.organisations")
    return machine.state / "organisations" / hashlib.sha256(org.encode()).hexdigest() / organisations.BRIEFING


def _as_said(org):
    """An organisation's short name as a sentence begins with it."""
    return org[:1].upper() + org[1:]


def the_briefing_line(done, org):
    """The one line `delegate` says of an organisation's briefing, or None: which copy of it the command read,
    and the time the copy is as of."""
    name = _as_said(org)
    for line in (done.stdout + done.stderr).splitlines():
        if line.startswith(f"{name}'s lines as of ") or line.startswith(f"No lines from {name} yet"):
            return line
    return None


def read_just_now(line) -> bool:
    """The briefing line says the copy was read from the team service by this command."""
    return line is not None and line.endswith(", read just now.")


def from_the_kept_copy(line) -> bool:
    """The briefing line says the copy kept on this machine was read, the team service not having answered
    within the bound."""
    return line is not None and ", from the copy on this machine; the service did not answer within " in line


def the_wait_it_names(line) -> int | None:
    """The seconds a briefing line says the command waited for the team service ("did not answer within N
    seconds."), or None where it names no wait (the review round of 2026-10-19: each command's own bound)."""
    found = re.search(r"; the service did not answer within ([0-9]+) seconds\.$", line or "")
    return int(found.group(1)) if found else None


def no_lines_yet(line) -> bool:
    """The briefing line says nothing has been fetched for the organisation on this machine (and then why the
    live read gave none)."""
    return line is not None and ": nothing has been fetched from the team service on this machine; " in line


def the_avoid_lines(done, org) -> list:
    """Each line `delegate` said of a line the organisation set asking members to avoid the delegate chosen."""
    name = _as_said(org)
    return [line for line in (done.stdout + done.stderr).splitlines()
            if line.startswith(f"{name} asked members to avoid ")]


def the_run_starts_as_asked(line) -> bool:
    """The avoid line says, as its last words, that the run goes ahead."""
    return line.endswith(" The run starts as asked.")


# --- the team's lines read live by `discover` and `skills install` (the follow-up round, 2026-10-18) -------


def discover_said(machine, repo):
    """`discover --project` as a person runs it, not `--json`: what it printed, the organisation's section
    among it. Its first line is the one `the_briefing_line` finds, in the words `delegate` uses."""
    return _run(machine, "discover", "--project", str(repo))


def no_guidance_yet(done, org) -> list:
    """Each line `skills install` said that the organisation's briefing holds no guidance to lay."""
    name = _as_said(org)
    return [line for line in (done.stdout + done.stderr).splitlines()
            if line == f"{name} has no approved guidance yet; nothing to install for it."]


def the_laid_guidance(machine, org):
    """The text of the organisation's guidance as `skills install` laid it for the whole organisation, or None
    where nothing is laid: read from the folder the product names for it."""
    with _asking_the_product_for(machine, "routemark.skills") as skills:
        where = skills.org_dir() / ("org-" + skills._word(org)) / skills.SKILL_FILE
    return where.read_text() if where.is_file() else None


def no_link_for(done, name) -> list:
    """Each line `skills remove NAME` said that Routemark has no link for that skill to take away."""
    return [line for line in (done.stdout + done.stderr).splitlines()
            if line.startswith(f"Routemark has no link for the skill {name} ")]

# --- the floors an organisation pins (TEAM-5; the night round of 2026-10-18) ---------------------------------


def from_the_copy(line) -> bool:
    """The briefing line says the copy kept on this machine was read, whatever the live read answered."""
    return line is not None and ", from the copy on this machine; " in line


def no_floor_on_this_machine(done, org) -> bool:
    """`merge` said, of a waiver, that no floor of the organisation's was on this machine: its lines could
    not be read live and no copy of them is kept."""
    return f"No floor was on this machine: {_as_said(org)}'s lines could not be read" in done.stdout + done.stderr


def the_waiver_floor_said(done, org, names=()) -> bool:
    """A stop said the organisation's floor on a waiver in its own words: who set it, and, for a floor that
    names who may waive, those names."""
    said = done.stdout + done.stderr
    who = " or ".join(names)
    return ((f"{_as_said(org)} does not allow a review to be waived on this project (set by " in said)
            if not names else
            (f"{_as_said(org)} allows a review on this project to be waived only by {who} (set by " in said
             and "The name given was not one of them." in said))


def a_verdict_is_asked_for(done, run_id) -> bool:
    """The stop's way through is a verdict for this run, as `routemark verdict` takes it."""
    return f"routemark verdict --run {run_id} " in done.stdout + done.stderr


def the_floor_on_the_merge(machine, run_id):
    """(the floor's sentence, the briefing's counter) the merge of this run wrote on its record, each None
    where it wrote none."""
    merged = run_record(machine, run_id).get("merge") or {}
    return merged.get("floor_said"), merged.get("floor_counter")


def the_raised_line(done, org):
    """The one line `delegate` says when a floor of the organisation's raises an open project's run to
    sandboxed, or None."""
    for line in (done.stdout + done.stderr).splitlines():
        if line.startswith(f"{_as_said(org)} requires a sandboxed delegate on this project ("):
            return line
    return None


def runs_sandboxed(machine, run_id) -> bool:
    """The run's private copy is a sandboxed run's: inside the box of its own the state home keeps for it
    (`work/<id>.box/copy`), never beside it."""
    copy = run_record(machine, run_id).get("copy")
    return isinstance(copy, str) and Path(copy).parent.name == f"{run_id}.box"


def the_stop_said(done):
    """The words of the stop a command ended in, from its first word to the end; None when it ended in none."""
    found = _STOPPED.search(done.stderr)
    return done.stderr[found.start():] if found else None
