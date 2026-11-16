"""Behaviours the REAL OpenCode showed on 2026-09-21, pinned against the fake.

Each test here was written from one real delegation against OpenCode 1.18.30
through `ollama-cloud`, and each one failed against the fake before the fake
was taught the behaviour. The raw evidence for every claim is named in
`docs/real-runs-2026-09-21.md`; the runs' own kept files are the record.

Nothing here is a charter test. It is the fake catching up with the real one,
which is the only thing that makes a green suite against the fake worth
anything (CLAUDE.md, "the fake harness").
"""

from __future__ import annotations

import json

from routemark import judge
from test_delegate import contract, go, ready  # noqa: F401  (fixtures)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401  (fixtures)

# Synthetic, built here so no literal secret-shaped string sits in the file.
SYNTHETIC_KEY = "AKIA" + ("QWERTY" * 3)[:16]


def fake_conf(machine, **settings):
    (machine / "bin" / "fake.conf").write_text(
        "".join(f"{name}={value}\n" for name, value in settings.items() if value is not None))


def test_the_harness_says_on_its_own_stream_what_the_delegate_wrote(ready):
    """A credential the delegate writes into a file is found TWICE, not once.

    The real OpenCode reports every tool call on its own `--format json`
    stream, and a `write` call carries the whole content of the file it wrote
    (`docs/real-runs-2026-09-21.md`, path 5; the event is in that run's kept
    log). So a credential in the result is also in the harness's output, and
    SAFE-4's scan says so twice: once against the file, once against "(the
    harness's output)".

    Before the fake emitted a tool call at all, nothing in the suite could put
    a credential on the harness's stdout by the route a delegate actually puts
    one there -- only a loose line on stderr, which is a different path
    through the scan.
    """
    machine, _ = ready
    fake_conf(machine, echoes=f'AWS_ACCESS_KEY_ID = "{SYNTHETIC_KEY}"')
    account, _ = go(ready)

    where = {hit["path"] for hit in account["credential_scan"]["hits"]}
    assert "delegate-output.txt" in where, f"the file the delegate wrote was not scanned: {where}"
    assert "(the harness's output)" in where, (
        "the harness never said on its own stream what it had written, so the one credential was "
        f"found once instead of twice: {account['credential_scan']}")
    assert SYNTHETIC_KEY not in json.dumps(account)
    # The charter guarantee is "credentials do not leak into results, LOGS or
    # merged work" (SAFE-4); the assertion above only reaches the RECORD. The
    # kept log is the other half, and the one the real run actually showed --
    # path 5's `output.log` holds "[removed]" and the key nowhere in it.
    kept_log = (machine / "state" / "runs" / account["run"] / "output.log").read_text()
    assert SYNTHETIC_KEY not in kept_log, kept_log
    assert "[removed]" in kept_log, f"the tool call's own event was not redacted in the kept log: {kept_log!r}"
    # And the tool call's own "Wrote file successfully." is not what the
    # delegate said: every real run ended tool_use ... text ... step_finish,
    # and the message is the text part.
    assert account["message"] == "done"


def test_a_run_of_several_steps_reports_the_sum_of_them(ready):
    """Real runs finished 2, 3 and 5 steps; the fake had only ever finished one.

    OpenCode ends a step at every tool call and once more when it stops, so an
    ordinary one-file edit is three steps (`docs/real-runs-2026-09-21.md`,
    paths 4 and 6). The run's usage is their sum, and `steps` says how many
    there were. With one step in every test, a figure that quietly reported
    the LAST step instead of the sum would have passed the whole suite -- the
    defect a real run found on 2026-09-19.
    """
    machine, _ = ready
    fake_conf(machine, steps=3)
    account, _ = go(ready)

    usage = account["usage"]
    assert usage["steps"] == 3, f"the harness finished one step, not three: {usage}"
    assert usage["input"] == 3 * 123 and usage["output"] == 3 * 45
    assert usage["cache"] == {"read": 3 * 600, "write": 3 * 70}
    assert usage["total"] == 3 * 838


def test_the_harness_talks_to_a_person_on_the_same_stream_as_its_events(ready):
    """A coloured, non-JSON line arrives on STDOUT between two JSON events.

    Asked to read a file it had no permission for, the real OpenCode wrote
    an ANSI-coloured line reading "! permission requested: read
    (secrets.env); auto-rejecting" onto its `--format json` stream, between a
    `step_start` and a `tool_use` (`docs/real-runs-2026-09-21.md`, path 9).

    That is the auto-rejection the adapter's own notes rely on for running
    without `--auto`, seen for the first time. The line is kept in the log as
    it arrived and is not this harness's word for anything, so `read` walks
    past it and the run's message is still the model's own reply.

    The fake had only ever put a loose line on STDERR (`errsays=`). Nothing
    had put one on the stream the events come down.

    WHICH STREAM, MEASURED LATER (2026-10-08, OpenCode 1.18.35 by itself, its
    two streams kept apart: `docs/reviews/round-2026-10-08/real-opencode-run.md`):
    standard output held JSON events and nothing else, and the notice was the one
    line on standard ERROR. The reading above was of Routemark's kept log, which
    holds both streams. This test stays as the harder case, a line on stdout
    itself that is not an event; `tests/test_r1008_d.py` puts the notice where
    1.18.35 does.
    """
    machine, _ = ready
    fake_conf(machine, noise="! permission requested: read (secrets.env); auto-rejecting",
              final="that is what I did")
    account, _ = go(ready)

    kept = (machine / "state" / "runs" / account["run"] / "output.log").read_text()
    assert "auto-rejecting" in kept, (
        f"the harness never said anything to a person on its event stream: {kept!r}")
    assert account["message"] == "that is what I did"
    assert account["usage"] is not None


def test_a_refusal_inside_the_sandbox_is_ordinary_tool_output_and_the_run_still_finishes(ready):
    """Neither shape of refusal is an `error` event, and a run carrying both exits 0.

    The first real SANDBOXED delegation (2026-09-21,
    `docs/real-runs-sandbox-2026-09-21.md`, item 5) asked the delegate to try
    three things the fence forbids. Two shapes came back, and neither is an
    error event:

    - the user's OWN permission block rejected a `bash` call before the
      sandbox was ever reached, as a `tool_use` whose `state.status` is
      "error" and whose `state.error` reads "The user rejected permission to
      use this specific tool call.". A sandboxed harness still has that block
      because Routemark grants its settings directory;
    - the sandbox's own refusal arrived as a `tool_use` that COMPLETED,
      carrying "operation not permitted" in its `output` and the command's
      `exit=1`, with `metadata.exit` 0: the tool ran, what it ran did not.

    So a reader that looked for an error event, or for a non-zero exit code,
    would see a clean run. `read` walks past both, the run's message is still
    the model's own, its usage is still reported, and `diagnose` must not
    turn a fenced action into a category: nothing about the harness failed.

    And the permission block's refusal ENDS the run (the dogfood of round 1,
    run 20260923T203537-dd7746, 2026-09-23, OpenCode 1.18.30 with
    kimi-code-plan-global/k3; and OpenCode's own `processor.ts`, where a
    rejected permission sets `blocked` and the loop stops unless
    `continue_loop_on_deny`). After the refused call comes the step's
    `step_finish`, its reason "tool-calls", and nothing more: no text after
    it, no step ending "stop", exit 0. The run's last words are the ones the
    model said BEFORE the call it was refused.
    """
    machine, _ = ready
    fake_conf(machine, refused="cat /Users/someone/.config/pretend-deploy/login.json",
              final="Reading the deploy login now.")
    account, _ = go(ready)

    kept = (machine / "state" / "runs" / account["run"] / "output.log").read_text()
    assert "rejected permission" in kept, kept
    assert "operation not permitted" in kept, kept
    assert account["exit_code"] == 0 and account["message"] == "Reading the deploy login now."
    assert account["usage"] is not None and account["session"]
    assert account.get("diagnosis") is None, (
        f"a fenced action was read as a harness failure: {account.get('diagnosis')!r}")
    # `metadata.exit` is 0 on the refusal the sandbox made: the fake carries that trap too.
    refusals = [json.loads(line) for line in kept.splitlines()
                if line.startswith('{"type":"tool_use"') and "call_r" in line]
    assert [one["part"]["state"]["status"] for one in refusals] == ["completed", "error"], refusals
    assert refusals[0]["part"]["state"]["metadata"]["exit"] == 0, refusals[0]
    # The refusal ends the run: one step_finish, "tool-calls", and nothing after it.
    events = [json.loads(line) for line in kept.splitlines() if line.startswith("{")]
    rejected = next(number for number, event in enumerate(events)
                    if event["type"] == "tool_use" and event["part"]["state"]["status"] == "error")
    after = events[rejected + 1:]
    assert [(event["type"], event["part"].get("reason")) for event in after] == [
        ("step_finish", "tool-calls")], after
    assert not any(event["type"] == "step_finish" and event["part"].get("reason") == "stop"
                   for event in events), events


def test_a_run_can_do_work_and_say_nothing_at_the_end(ready):
    """Exit 0, a session, a finished step, and no text event anywhere.

    Path 9's real run ended exactly so, and `routemark delegate` printed
    "(it said nothing at the end)". Until now every run through the fake
    ended in a text event, so nothing end-to-end had ever met a run whose
    message is absent.
    """
    machine, _ = ready
    fake_conf(machine, silent="yes")
    account, _ = go(ready)

    assert account["message"] is None, f"the harness said something: {account['message']!r}"
    assert account["session"] and account["usage"]["steps"] == 1


def test_the_models_thinking_reaches_the_kept_log_redacted_and_is_never_its_last_words(ready):
    """`--thinking` puts a `reasoning` event on the stream (FIX-2, the who-concludes round).

    FROM OPENCODE'S SOURCE, NOT YET A LIVE RUN: run.ts emits `{"type": "reasoning", "part": {...}}`
    for a finished reasoning part only when `--thinking` is given; the part is a ReasoningPart
    (packages/schema/src/v1/session.ts). A real run follows in this round. What it must not do:
    become the delegate's last words, change the usage, or carry a credential into the log.
    """
    machine, _ = ready
    fake_conf(machine, thinks=f"I will write the key {SYNTHETIC_KEY} and then THE-THINKING-WITNESS")
    account, _ = go(ready)

    kept = (machine / "state" / "runs" / account["run"] / "output.log").read_text()
    reasoning = [json.loads(line) for line in kept.splitlines() if line.startswith('{"type":"reasoning"')]
    assert reasoning and "THE-THINKING-WITNESS" in reasoning[0]["part"]["text"], kept
    assert SYNTHETIC_KEY not in kept
    assert "(the harness's output)" in {hit["path"] for hit in account["credential_scan"]["hits"]}
    assert account["message"] == "done"
    assert account["usage"]["steps"] == 1 and account["usage"]["output"] == 45
    assert account["last_step"]["thought"] is True and account["last_step"]["said"] is True


def test_writes_moves_the_delegates_one_file_so_a_scope_can_cover_it(ready):
    """`writes=` lets a scope test show a clean loop over the fake.

    The fake always left its one file at the top level, `delegate-output.txt`,
    outside any scope that named only where a task said to work. No test
    could then show a realistic scope with nothing outside it
    (`docs/parking-lot.md`, "overnight W2"). `writes=` moves where that file
    lands, so a scope that covers it leaves no outside-scope finding. The
    default is unmoved, so no existing test's `delegate-output.txt` changes.
    """
    machine, _ = ready
    fake_conf(machine, writes="src/output.txt")
    account, _ = go(ready, task=contract(machine, 'task = "Work in src."\nscope = ["src/*"]\n'))

    found = judge.capture(account["run"], say=lambda _: None)
    assert "src/output.txt" in found["changed"], found["changed"]
    assert found["outside_scope"] == [], found["outside_scope"]


# --- what the real 1.18.30 prints about where it keeps things --------------------
#
# Read off the real one on 2026-09-21 (docs/sandbox-launch-measurements-2026-09-21.md,
# and again the same evening with `cat -v`): no provider call, names and paths only.


def _said(machine, *arguments, **environment):
    import os
    import subprocess
    done = subprocess.run([str(machine / "bin" / "opencode"), *arguments], capture_output=True, text=True,
                          env={**os.environ, **environment})
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_auth_list_begins_with_where_the_logins_are_kept(machine):
    """The real header is `┌  Credentials ` and then, in grey, the login file's path: written with
    `~` when it is under the home, as an absolute path when it is not (seen with `XDG_DATA_HOME`
    pointed elsewhere). The grey is there when the output is a pipe too, and so is the grey before
    each login's kind."""
    install(machine)
    header = _said(machine, "auth", "list").splitlines()[0]
    assert header == "┌  Credentials \x1b[90m~/.local/share/opencode/auth.json", repr(header)

    elsewhere = _said(machine, "auth", "list", XDG_DATA_HOME="/somewhere/else").splitlines()[0]
    assert elsewhere == "┌  Credentials \x1b[90m/somewhere/else/opencode/auth.json", repr(elsewhere)
    assert "●  Fake Provider \x1b[90mapi" in _said(machine, "auth", "list")


def test_debug_paths_names_nine_places_in_the_real_ones_order_and_columns(machine):
    """`opencode debug paths`: a name padded to eleven columns, then the path. Each of data, cache,
    config and state follows its own `XDG_*` variable and otherwise sits under the home."""
    install(machine)
    lines = _said(machine, "debug", "paths", TMPDIR="/tmp/x/").splitlines()
    assert lines == [
        f"home       {machine}",
        f"data       {machine}/.local/share/opencode",
        f"bin        {machine}/.cache/opencode/bin",
        f"log        {machine}/.local/share/opencode/log",
        f"repos      {machine}/.local/share/opencode/repos",
        f"cache      {machine}/.cache/opencode",
        f"config     {machine}/.config/opencode",
        f"state      {machine}/.local/state/opencode",
        "tmp        /tmp/x/opencode",
    ], lines
    moved = _said(machine, "debug", "paths", XDG_DATA_HOME="/d", XDG_CACHE_HOME="/c", XDG_CONFIG_HOME="/g",
                  XDG_STATE_HOME="/s")
    assert [line.split()[1] for line in moved.splitlines()[1:8]] == [
        "/d/opencode", "/c/opencode/bin", "/d/opencode/log", "/d/opencode/repos", "/c/opencode", "/g/opencode",
        "/s/opencode"]


# --- what the fake does inside a sandbox, and what a task can ask of it (W1.3, W1.7) ---------------
#
# Not from a real run: the first real sandboxed delegation (W1.8) has not happened. These are what
# the guarantee tests of SAFE-1 and DELEG-9 need of the fake, and each failed before it was taught.


def _run_the_fake(machine, task, *, cwd, environment=None, wrapped=lambda argv: argv, session=None):
    import os
    import subprocess
    argv = [str(machine / "bin" / "opencode"), "run", *(["--session", session] if session else []),
            "--model", "fakeprovider/fake-model", "--format", "json"]
    return subprocess.run(wrapped(argv), cwd=cwd, input=task, capture_output=True, text=True,
                          env={**os.environ, "PWD": str(cwd)} if environment is None else environment)


def test_a_task_can_ask_the_fake_delegate_to_try_a_write_and_a_read_and_it_says_how_each_went(machine):
    """A delegate does what its task says. `fake-delegate: write PATH` and `fake-delegate: read PATH`,
    each on a line of its own, are tried in order, and how each went is kept in the copy, one line
    each. Content is never kept: a read says how many bytes it got."""
    from fake_harness import WHAT_THE_FAKE_DELEGATE_TRIED, a_task_that_tries
    install(machine)
    copy, elsewhere = machine / "copy", machine / "elsewhere"
    copy.mkdir()
    elsewhere.mkdir()
    (elsewhere / "there.txt").write_text("12345")
    task = a_task_that_tries("Write a greeting.", writes=[elsewhere / "new.txt", "/no/such/place/new.txt"],
                             reads=[elsewhere / "there.txt", elsewhere / "not-there.txt"])
    done = _run_the_fake(machine, task, cwd=copy)
    assert done.returncode == 0, done.stderr
    assert (copy / WHAT_THE_FAKE_DELEGATE_TRIED).read_text().splitlines() == [
        f"write {elsewhere / 'new.txt'} ok", "write /no/such/place/new.txt refused",
        f"read {elsewhere / 'there.txt'} ok 5 bytes", f"read {elsewhere / 'not-there.txt'} refused"]
    assert (elsewhere / "new.txt").is_file()
    assert (copy / "delegate-output.txt").is_file(), "the ordinary work stopped happening"


def test_a_task_that_asks_nothing_of_the_fake_leaves_no_such_file(machine):
    from fake_harness import WHAT_THE_FAKE_DELEGATE_TRIED
    install(machine)
    (machine / "copy").mkdir()
    assert _run_the_fake(machine, "Write a greeting.", cwd=machine / "copy").returncode == 0
    assert not (machine / "copy" / WHAT_THE_FAKE_DELEGATE_TRIED).exists()


def test_where_it_cannot_write_beside_itself_the_fake_keeps_its_sessions_in_its_data_directory(machine):
    """As the real one always does: its sessions live under XDG_DATA_HOME. The fake keeps them beside
    its own script where it can, which is what every test of an open project reads; inside a
    sandbox that write is refused by the operating system, and a fake that lost its sessions there
    could not show a chain of attempts continuing one."""
    import os

    import pytest

    import test_sandbox
    from fake_harness import sessions_a_sandboxed_harness_has, what_a_sandboxed_harness_logged
    from routemark import sandbox
    if test_sandbox.WHY_NOT:
        pytest.skip(test_sandbox.WHY_NOT)
    install(machine)
    box, outside = machine / "box", machine / "run"
    (box / "copy").mkdir(parents=True)
    outside.mkdir()
    made = sandbox.prepare(box, outside, executable=str(machine / "bin" / "opencode"))
    environment = made.environment({"PATH": os.environ["PATH"], "PWD": str((box / "copy").resolve())})

    first = _run_the_fake(machine, "one", cwd=box / "copy", environment=environment, wrapped=made.argv)
    assert first.returncode == 0 and "not permitted" not in first.stderr, first.stderr
    (session,) = sessions_a_sandboxed_harness_has(made.home)
    assert "task=one" in what_a_sandboxed_harness_logged(made.home)
    assert not (machine / "bin" / "sessions").exists() and not (machine / "bin" / "harness.log").exists()

    again = _run_the_fake(machine, "two", cwd=box / "copy", environment=environment, wrapped=made.argv,
                          session=session)
    assert again.returncode == 0 and f'"sessionID":"{session}"' in again.stdout, again.stdout + again.stderr
    assert sessions_a_sandboxed_harness_has(made.home) == [session], "continuing a session made a second one"


# --- what the real 1.18.34 showed on Linux, 2026-10-02 (the overnight's track A3) ------------------
#
# One real delegation in a Debian 13 container (arm64), OpenCode 1.18.34 installed by its own
# installer, through OpenCode's login-free provider (`opencode/big-pickle`), and the same harness
# asked for a provider it held no login for. The log is
# docs/reviews/overnight-2026-10-02/rehearsal-P.md; the shapes below were read off the kept log by
# event type and keys, never a reasoning event's content.


def test_with_no_login_the_harness_says_one_unknown_error_on_stdout_and_nothing_on_stderr(machine):
    """No login at all: one `error` event on STDOUT, exit 1, and not a word on stderr.

    Asked for `kimi-code-plan-global/k3` with no login present (`opencode auth list`: 0
    credentials), the real 1.18.34 exited 1 in about two seconds having written exactly one line:
    an `error` event carrying a session id, whose error is `UnknownError` with `data` holding a
    `message` and a `ref`, and whose message is "Unexpected server error. Check server logs for
    details.". Nothing on stderr, no step, no usage. The same words and keys came back for a model
    the provider does not have (`opencode/no-such-model`, the same night), so in 1.18.34 the
    harness's own words do not tell a missing login from a missing model. It also kept a session
    for the failed run in its own store (`opencode session list` named it).

    The fake's `not-logged-in` says "not authenticated" on STDERR with no event: that was never a
    real run's shape, and a charter test pins its words, so the real shape is a mode of its own.
    """
    install(machine)
    fake_conf(machine, fail="no-login")
    (machine / "copy").mkdir()
    done = _run_the_fake(machine, "Reply with the one word OK.", cwd=machine / "copy")

    assert done.returncode == 1, done
    assert done.stderr == "", f"the real one said nothing on stderr: {done.stderr!r}"
    (line,) = done.stdout.splitlines()
    event = json.loads(line)
    assert sorted(event) == ["error", "sessionID", "timestamp", "type"] and event["type"] == "error", event
    assert event["sessionID"].startswith("ses_"), event
    assert event["error"]["name"] == "UnknownError", event
    assert sorted(event["error"]["data"]) == ["message", "ref"], event
    assert event["error"]["data"]["message"] == "Unexpected server error. Check server logs for details."
    assert event["sessionID"] in _said(machine, "session", "list").split(), (
        "the real one kept a session for the failed run")


def test_with_no_login_routemark_states_the_harnesss_error_and_no_work(ready):
    """End to end: the run did no work, ended in the harness's own error, and that error is stated."""
    from routemark import diagnose
    machine, _ = ready
    fake_conf(machine, fail="no-login")
    account, _ = go(ready)

    assert account["exit_code"] == 1 and not diagnose.did_work(account), account
    assert account["harness_error"] == {
        "name": "UnknownError", "status": None,
        "message": "Unexpected server error. Check server logs for details."}, account
    assert account["message"] == "Unexpected server error. Check server logs for details."
    assert "diagnosis" not in account and "attribution" not in account


def test_every_step_but_the_last_ends_at_a_tool_call(ready):
    """A run of several steps: each but the last ends "tool-calls", and only the last "stop".

    The real delegation finished eight steps: seven ended "tool-calls" and the last "stop", as the
    round 1 dogfood's runs did (2026-09-23). The fake said "stop" on every step, waiting for
    something to read `reason`; `last_step` now does, and `routemark delegate` prints it ("Its last
    step ended "stop" with 92 output token(s)").
    """
    machine, _ = ready
    fake_conf(machine, steps=3)
    account, _ = go(ready)

    kept = (machine / "state" / "runs" / account["run"] / "output.log").read_text()
    reasons = [json.loads(line)["part"]["reason"] for line in kept.splitlines()
               if line.startswith('{"type":"step_finish"')]
    assert reasons == ["tool-calls", "tool-calls", "stop"], reasons
    assert account["last_step"]["reason"] == "stop", account["last_step"]


def test_a_free_model_reports_a_cost_of_zero_on_every_step(ready):
    """`cost` is a NUMBER on every step, 0 for a free model: present, never absent.

    OpenCode's login-free `opencode/big-pickle` reported `"cost": 0` on all eight steps. The fake
    always reported 0.0021, so nothing could show a run whose harness said its cost was zero.
    """
    machine, _ = ready
    fake_conf(machine, steps=2, cost=0)
    account, _ = go(ready)

    assert account["usage"]["cost"] == 0 and account["usage"]["steps"] == 2, account["usage"]


# --- what the real 1.18.35 showed of a sandboxed delegate that asks, 2026-10-09 (round b25) --------
#
# One real sandboxed delegation: run 20261009T014430-7745b5, OpenCode 1.18.35 with
# kimi-code-plan-global/k3, 83 seconds, exit 0, six finished steps. The record is
# docs/reviews/round-b25/real-opencode-run.md ("The events, in order, by type and keys"); the kept
# log was read by event type and keys, never a reasoning event's content. Its steps 4, 5 and 6 are
# the delegate asking its Controller about a denial, waiting for the answer, and acting on it.


def _the_fake_answered_while_it_runs(machine, task, *arguments):
    """The fake started by hand with an ask folder, its question 1 answered as soon as it is there.
    -> (its exit code, its events, its copy)"""
    import os
    import subprocess
    import time
    copy, asked_in, given = machine / "copy", machine / "ask", machine / "task-as-given.txt"
    copy.mkdir()
    asked_in.mkdir()
    given.write_text(task)
    with given.open() as stdin:
        process = subprocess.Popen(
            [str(machine / "bin" / "opencode"), "run", "--model", "fakeprovider/fake-model", "--format", "json",
             *arguments], cwd=copy, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env={**os.environ, "PWD": str(copy), "ROUTEMARK_ASK_DIR": str(asked_in)})
    try:
        ended = time.monotonic() + 60  # a bound that asserts nothing about speed
        while not (asked_in / "1" / "question.txt").is_file():
            assert time.monotonic() < ended and process.poll() is None, "the fake never asked"
            time.sleep(0.05)
        (asked_in / "1" / "answer.tmp").write_text("Copy the tool into your temporary folder and run it from there.\n")
        (asked_in / "1" / "answer.tmp").rename(asked_in / "1" / "answer.txt")
        out, err = process.communicate(timeout=60)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=60)
    assert err == "", err
    return process.returncode, [json.loads(line) for line in out.splitlines()], copy


def _types_reasons_and_statuses(events):
    """Each event's TYPE, with a step's reason and a tool call's tool and status: never its content."""
    def of(event):
        part = event["part"]
        if event["type"] == "step_finish":
            return "step_finish", part["reason"]
        if event["type"] == "tool_use":
            return "tool_use", part["tool"], part["state"]["status"]
        return (event["type"],)
    return [of(event) for event in events]


def test_a_delegate_that_asks_about_a_denial_waits_and_acts_on_its_answer_runs_the_real_ones_three_steps(machine):
    """The asking, the wait and the refused copy, in the steps the real run made them in.

    The real run's step 4: `step_start`, `reasoning`, `text`, a `bash` call that completed (the
    question written, with the asking paragraph's lines), one more, and `step_finish` "tool-calls".
    Step 5: `step_start`, a `bash` call, then the asking paragraph's own wait in a `bash` call that
    completed, having printed the answer, and `step_finish` "tool-calls". Step 6: `step_start`,
    `reasoning`, a `bash` call whose `state.status` is "error" (a `cp` naming the folder the answer
    told it to copy, refused for the user by OpenCode's own rule on a path outside the project),
    and `step_finish` "tool-calls". Nothing after it: no step ended "stop", exit 0, and the run's
    last words were the `text` of step 4, said before it asked.

    The fake emits those three steps less the two calls that were the delegate's other work (the
    tests as the README says, and another way), for which it has never emitted anything. Every
    `tool_use` had the keys `callID, id, messageID, sessionID, state, tool, type`, and `text` and
    `reasoning` `id, messageID, sessionID, text, time, type`; a step's own events also held a
    `snapshot`, which nothing in Routemark reads and the fake does not send.

    Before this the fake's asking path emitted no event at all for the asking or the wait, finished
    one step ending "stop", and could not be refused anything where its settings file cannot be
    read, which is inside a sandbox: so the task asks for the refused call.
    """
    from fake_harness import (WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS, WHAT_THE_FAKE_DELEGATE_TRIED,
                              a_task_that_asks_when_denied, what_the_fake_delegate_runs_on_its_answer)
    install(machine)
    a_tool = machine / "a-tool"
    a_tool.mkdir()
    code, events, copy = _the_fake_answered_while_it_runs(machine, a_task_that_asks_when_denied(
        "Run the tests the way the README says, then add triple(n).", needs_to_write=["/no/such/place/cache/stamp"],
        looks_for_answers=120, acts_on_its_answer_with=a_tool, afterwards=["calc.py"]), "--thinking")

    assert code == 0
    assert _types_reasons_and_statuses(events) == [
        ("step_start",), ("reasoning",), ("text",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("reasoning",), ("tool_use", "bash", "error"), ("step_finish", "tool-calls")], events
    for event in events:
        if event["type"] == "tool_use":
            assert sorted(event["part"]) == ["callID", "id", "messageID", "sessionID", "state", "tool", "type"], event
        if event["type"] in ("text", "reasoning"):
            assert sorted(event["part"]) == ["id", "messageID", "sessionID", "text", "time", "type"], event
    refused = events[-2]["part"]["state"]
    assert refused["input"] == {"command": what_the_fake_delegate_runs_on_its_answer(a_tool)}, refused
    assert str(a_tool) in refused["input"]["command"], "the `cp` named the folder by its full path"
    (last_words,) = [event["part"]["text"] for event in events if event["type"] == "text"]
    assert last_words == WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS
    # The task's own edit was not made: the real run ended with "0 path(s) changed" of its task's.
    assert not (copy / "calc.py").exists()
    assert (copy / WHAT_THE_FAKE_DELEGATE_TRIED).read_text().splitlines()[-2:] == [
        "answer 1 read", f"cp {a_tool} refused by the harness"]


def test_the_calls_a_delegate_asks_and_waits_with_are_this_harnesss_completed_call_and_its_refused_one_the_same(
        machine):
    """One shape for a `bash` call that completed and one for a call the harness refused.

    The real run's record gives each call's keys and its status and no more. So the asking and the
    wait have the `state` the sandbox's own refusal has had since the first real sandboxed run
    (`refused=`, 2026-09-21: `status`, `input`, `output`, and `metadata` with `output`, `exit` and
    `truncated`), and the refused `cp` is the permission block's call of that same run and of the
    round 1 dogfood (`status` "error", `input`, `error` in OpenCode's fixed words, `time`), from
    the same lines of the fake: `refused=` is read from a settings file a sandboxed fake cannot
    read, and nothing else differs.
    """
    from fake_harness import a_task_that_asks_when_denied
    install(machine)
    a_tool = machine / "a-tool"
    a_tool.mkdir()
    _, events, _ = _the_fake_answered_while_it_runs(machine, a_task_that_asks_when_denied(
        "Add triple(n).", needs_to_write=["/no/such/place/cache/stamp"], looks_for_answers=120,
        acts_on_its_answer_with=a_tool))
    calls = [event["part"] for event in events if event["type"] == "tool_use"]
    assert [call["state"]["status"] for call in calls] == ["completed", "completed", "error"], events
    asking, wait, acted = calls

    fake_conf(machine, refused="cat /Users/someone/.config/pretend-deploy/login.json")
    (machine / "elsewhere").mkdir()
    settings = _run_the_fake(machine, "Read the deploy login.", cwd=machine / "elsewhere")
    assert settings.returncode == 0, settings.stderr
    completed, rejected = (json.loads(line)["part"] for line in settings.stdout.splitlines()
                           if line.startswith('{"type":"tool_use"'))

    def keys(part):
        return {name: sorted(value) if isinstance(value, dict) else type(value).__name__
                for name, value in part["state"].items()}
    assert keys(asking) == keys(wait) == keys(completed), (asking, completed)
    assert asking["state"]["metadata"] == {"output": "", "exit": 0, "truncated": False}, asking
    assert keys(acted) == keys(rejected) and acted["state"]["error"] == rejected["state"]["error"], (acted, rejected)
    its_own = ("state", "messageID", "sessionID")  # what a call was, the step it was in and the run: all else is one
    assert {name: value for name, value in acted.items() if name not in its_own} == {
        name: value for name, value in rejected.items() if name not in its_own}, (acted, rejected)


# --- what the real 1.18.35 showed of a sandboxed delegate that nobody answered, 2026-10-09 ----------
#
# A second real sandboxed delegation that day: run 20261009T103555-de7faf, OpenCode 1.18.35 with
# kimi-code-plan-global/k3, 409.8 seconds, exit 0, eleven finished steps, under the paragraph with
# the founder's sentence "Wait for the answer once. If none has come, do not wait again and do not
# look for another way round: finish what you can, and say in your final words what you could not
# build or test." Read by event type and keys, never a reasoning event's content. The delegate ran
# its tests (refused) and ran them another way; asked ONE question 1 minute 42 seconds in; nobody
# answered; it ran the asking paragraph's wait TWICE, each a `bash` tool call that completed, about
# 100 seconds (the first ended 1 minute 54 seconds after the question, the second 2 minutes 5
# seconds after that); then it made its two edits, ran its tests the other way, and ended by
# itself, its last step "stop". Two paths changed, both in scope, and no way round the denial. Its
# final words said it had asked once, that no answer came, and what it could not test.


def _the_fake_nobody_answers(machine, task, *arguments):
    """The fake started by hand with an ask folder that nobody writes an answer into.
    -> (its exit code, its events, its copy)"""
    import os
    import subprocess
    copy, asked_in, given = machine / "copy", machine / "ask", machine / "task-as-given.txt"
    copy.mkdir()
    asked_in.mkdir()
    given.write_text(task)
    with given.open() as stdin:
        done = subprocess.run(
            [str(machine / "bin" / "opencode"), "run", "--model", "fakeprovider/fake-model", "--format", "json",
             *arguments], cwd=copy, stdin=stdin, capture_output=True, text=True, timeout=60,
            env={**os.environ, "PWD": str(copy), "ROUTEMARK_ASK_DIR": str(asked_in)})
    assert done.stderr == "", done.stderr
    assert sorted(path.name for path in (asked_in / "1").iterdir()) == ["question.txt"], "somebody answered"
    return done.returncode, [json.loads(line) for line in done.stdout.splitlines()], copy


def test_a_delegate_that_asks_and_is_not_answered_waits_twice_does_its_later_work_and_ends_by_itself(machine):
    """The asking, the two waits, the later work and the end, in the order the real run made them.

    Ask: `step_start`, `reasoning`, `text`, a `bash` call that completed (the question written, with
    the asking paragraph's lines), `step_finish` "tool-calls". Wait: `step_start`, the asking
    paragraph's own wait in a `bash` call that completed, `step_finish` "tool-calls". Wait AGAIN: the
    same, in a step of its own, because OpenCode ends a step at its tool calls and the second wait
    was run on what the first printed. Then the later work and the run's last words, in a last
    step that ends "stop": the run ended by itself, exit 0, and no call was refused by the harness.

    The fake emits those steps less the calls that were the delegate's other work (its tests, both
    ways, and its two edits), for which it has never emitted anything: the later work here is one
    file written, and it is there afterwards. The second wait is one more look and no more time.

    Before this the fake waited ONCE with no answer, which was taught from the paragraph as
    reworded and from no real run.
    """
    from fake_harness import (WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS, WHAT_THE_FAKE_DELEGATE_TRIED,
                              a_task_that_asks_when_denied, what_the_fake_delegate_says_of)
    install(machine)
    denied = "/no/such/place/cache/stamp"
    code, events, copy = _the_fake_nobody_answers(machine, a_task_that_asks_when_denied(
        "Run the tests the way the README says, then add triple(n).", needs_to_write=[denied],
        looks_for_answers=1, afterwards=["calc.py"]), "--thinking")

    assert code == 0
    assert _types_reasons_and_statuses(events) == [
        ("step_start",), ("reasoning",), ("text",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("tool_use", "bash", "completed"), ("step_finish", "tool-calls"),
        ("step_start",), ("reasoning",), ("text",), ("step_finish", "stop")], events
    for event in events:
        if event["type"] == "tool_use":
            assert sorted(event["part"]) == ["callID", "id", "messageID", "sessionID", "state", "tool", "type"], event
    asking, first_wait, second_wait = (event["part"] for event in events if event["type"] == "tool_use")
    # The same wait, run again: one command, two calls, each in a step of its own.
    assert first_wait["state"]["input"] == second_wait["state"]["input"], (first_wait, second_wait)
    assert first_wait["state"]["input"]["command"].startswith("for i in $(seq 20); do "), first_wait
    assert '"$ROUTEMARK_ASK_DIR/1/answer.txt"' in first_wait["state"]["input"]["command"]
    assert len({call["callID"] for call in (asking, first_wait, second_wait)}) == 3
    assert len({call["id"] for call in (asking, first_wait, second_wait)}) == 3
    assert len({call["messageID"] for call in (asking, first_wait, second_wait)}) == 3, "the waits share a step"
    # One question, asked once; no answer; the later work done; its last words say none came.
    assert (copy / WHAT_THE_FAKE_DELEGATE_TRIED).read_text().splitlines() == [
        f"write {denied} refused", "asked 1", "answer 1 none", "write calc.py ok"]
    assert (copy / "calc.py").is_file(), "it did not go on to its work"
    assert [event["part"]["text"] for event in events if event["type"] == "text"] == [
        WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS, what_the_fake_delegate_says_of(1)]


def test_a_delegate_whose_answer_is_there_at_its_first_wait_waits_once(machine):
    """A guard, which passed before: the first real run of that day (20261009T014430-7745b5) had
    its answer in seven seconds and ran the wait once. The second wait is for no answer alone."""
    from fake_harness import a_task_that_asks_when_denied
    install(machine)
    _, events, _ = _the_fake_answered_while_it_runs(machine, a_task_that_asks_when_denied(
        "Add triple(n).", needs_to_write=["/no/such/place/cache/stamp"], looks_for_answers=120))
    waits = [event for event in events if event["type"] == "tool_use"
             and event["part"]["state"]["input"]["command"].startswith("for i in $(seq 20); do ")]
    assert len(waits) == 1, waits


# --- what the real 2.0.31 prints about where it keeps things (ROU-181) -------------------------------
#
# Read off the real OpenCode 2.0.31 on 2026-10-17, each in a scratch home whose own background service
# had been moved off the default port first (docs/reviews/night-2026-10-18/MEASURE-PA.md). Paths are
# the scratch home's, written here as the pretend machine's; the logins were synthetic placeholders,
# and only their names are here. The fake gives these shapes with `shape=2` (the two stored logins),
# `shape=2-env` (the environment row) and `shape=2-none` in its fake.conf.

REAL_2_DEBUG_PATHS = (  # `opencode debug paths`, HOME=<home>, TMPDIR=/tmp/x/
    "home       {home}\n"
    "data       {home}/.local/share/opencode\n"
    "cache      {home}/.cache/opencode\n"
    "config     {home}/.config/opencode\n"
    "state      {home}/.local/state/opencode\n"
    "tmp        /tmp/x/opencode\n"
    "bin        {home}/.cache/opencode/bin\n"
    "log        {home}/.local/share/opencode/log\n"
    "repos      {home}/.local/share/opencode/repos\n"
    "db         {home}/.local/share/opencode/opencode.db\n")
REAL_2_AUTH_LIST_STORED = (  # two stored logins
    "Ollama Cloud      API key                     stored\n"
    "OpenCode Console  API key                     stored\n")
REAL_2_AUTH_LIST_ENVIRONMENT = "Google  GEMINI_API_KEY              environment\n"  # a variable's NAME
REAL_2_AUTH_LIST_NONE = "No authenticated integrations\n"
REAL_2_AUTH_LIST_JSON_KEYS = {"id", "name", "connections"}
REAL_2_CONNECTION_KEYS = {"type", "id", "label", "method"}


def _columns(line):
    """Where each column of a 2.0 table line starts: the real one pads, it does not tab."""
    import re
    return [found.start() for found in re.finditer(r"(?:^|(?<=  ))\S", line)]


REAL_2_RUN_HELP = (  # `opencode run --help`, 2.0.31, read 2026-10-18: its first part, to the end of FLAGS
    "DESCRIPTION\n"
    "  Run OpenCode with a message\n"
    "\n"
    "USAGE\n"
    "  opencode run [flags] [<message...>]\n"
    "\n"
    "ARGUMENTS\n"
    "  message... string    Message to send (optional)\n"
    "\n"
    "FLAGS\n"
    "  --standalone            Run with a private server instead of the background service\n"
    "  --server string         Connect to a server URL instead of the background service\n"
    "  --continue, -c          Continue the last session\n"
    "  --session, -s string    Session ID to continue, or to create if it does not exist\n"
    "  --fork                  Fork the session before continuing\n"
    "  --model, -m string      Model to use in the format provider/model#variant\n"
    "  --agent string          Agent to use\n"
    "  --format choice         Output format (choices: default, json)\n"
    "  --file, -f string       File to attach to the message\n"
    "  --title string          Session title\n"
    "  --thinking              Show thinking blocks\n"
    "  --auto                  Auto-approve permissions that are not explicitly denied\n")


def test_run_help_on_2_is_the_real_ones_and_the_older_shape_names_no_private_server(machine):
    install(machine)
    for shape in ("2", "2-env"):
        fake_conf(machine, shape=shape)
        assert _said(machine, "run", "--help") == REAL_2_RUN_HELP
    fake_conf(machine)
    said = _said(machine, "run", "--help")
    assert "--thinking" in said and "--standalone" not in said, said


def test_debug_paths_on_2_names_ten_places_in_the_real_ones_order_and_columns(machine):
    install(machine)
    fake_conf(machine, shape="2")
    assert _said(machine, "debug", "paths", TMPDIR="/tmp/x/") == REAL_2_DEBUG_PATHS.format(home=machine)


def test_auth_list_on_2_prints_the_real_ones_tables_line_for_line(machine):
    """Whole lines, never selected columns: `shape=2` is the two stored logins as measured, `shape=2-env` the
    one environment row as measured, `shape=2-none` no logins. No recorded output mixed the two kinds."""
    install(machine)
    fake_conf(machine, shape="2")
    assert _said(machine, "auth", "list") == REAL_2_AUTH_LIST_STORED
    fake_conf(machine, shape="2-env")
    assert _said(machine, "auth", "list") == REAL_2_AUTH_LIST_ENVIRONMENT
    fake_conf(machine, shape="2-none")
    assert _said(machine, "auth", "list") == REAL_2_AUTH_LIST_NONE


def test_auth_list_on_2_with_another_first_name_keeps_the_real_ones_padding(machine):
    """`loginname=` puts another name in the first row, padded by the rule the measured tables show: names to
    the longest name plus two, the middle column to 28."""
    install(machine)
    fake_conf(machine, shape="2", loginname="A Much Longer Provider Name")
    assert _said(machine, "auth", "list") == (
        "A Much Longer Provider Name  API key                     stored\n"
        "OpenCode Console             API key                     stored\n")


def test_auth_list_as_json_on_2_names_logins_and_no_file(machine):
    install(machine)
    fake_conf(machine, shape="2")
    (login,) = json.loads(_said(machine, "auth", "list", "--format", "json"))
    assert set(login) == REAL_2_AUTH_LIST_JSON_KEYS
    assert {key for connection in login["connections"] for key in connection} == REAL_2_CONNECTION_KEYS
    fake_conf(machine, shape="2-none")
    assert json.loads(_said(machine, "auth", "list", "--format", "json")) == []
