"""What the fake harness knows about itself, asked of the harness and not of Routemark.

This file is NOT a charter test and is not locked, for the same reason
`routemark_driver.py` is not: it spells a command line, and that one belongs to
the harness. When `tests/fakes/bin/opencode` changes shape, change this.

MERGE-3 says a harness's own sessions stay with the harness and the user, and
that Routemark never deletes one. Routemark's own view of a session cannot
prove that: it would say the same whether the session was there or gone. Only
the harness can say, so a test that asks whether Routemark kept its hands off
asks it here.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

# What the fake delegate leaves behind when it is handed a task: the file a
# test means when it says "the delegate's work". The fake's, not the product's.
WHAT_THE_FAKE_DELEGATE_WRITES = "delegate-output.txt"


def takes_its_time(machine, *, seconds="0.05", says=None, says_in_two_pieces=None,
                   says_last=None, says_on_its_other_stream=None, ends_on_both_streams=None,
                   leaves_behind=None, leaves_behind_holding_its_streams=None,
                   will_not_take_a_polite_stop=False,
                   while_this_is_there=None, asks=None, waits_for_its_answer="60",
                   version="999.0.0", fail="", models=None):
    """Tell the fake harness to speak over time instead of all at once.

    A harness answers a provider, so what it says arrives while it is still
    running. The fake used to say everything at the moment it exited, which is
    the one thing no test about progress can be written against.

    * `says` -- one message, said early, while the run is still going.
    * `says_in_two_pieces` -- (first, second): ONE line, written in two of the
      harness's own writes with a pause between them. A real harness writes
      when it likes and a value can arrive in halves.
    * `says_last` -- the harness's final message, which is whatever a model
      said and so can hold anything.
    * `says_on_its_other_stream` -- one whole line on stderr, mid-run. A
      harness talks on both of its streams.
    * `ends_on_both_streams` -- (on stdout, on stderr): the LAST thing each
      stream says, neither of them a finished line. Two half-written lines,
      one per stream.
    * `leaves_behind` -- a file name in the copy. The harness leaves a child
      writing to it, which outlives the harness unless something ends it.
    * `leaves_behind_holding_its_streams` -- a path. The same, except the child
      keeps the harness's own streams open, so whoever is reading them is
      still reading after the harness itself has exited. The harness then
      finishes at once and the delegation is waiting on what it left behind.
    * `will_not_take_a_polite_stop` -- the harness ignores SIGTERM.
    * `models` -- the provider/model names this harness HAS. One list: it is
      what `opencode models` answers and what `run` will accept, so a test
      cannot run a model discovery never saw. Left out, the fake's own default
      pair stands.
    * `while_this_is_there` -- a path. The harness keeps running while that
      file exists, so a test can hold a run open and stop it by hand. The
      harness gives up on its own after a while, so nothing outlives its test.
    * `asks` -- a question. The delegate asks it through the ask folder its
      contract names, the way the contract tells it to, and waits for an answer
      (up to a minute) before it finishes.
    * `waits_for_its_answer` -- how many seconds it waits there in place of the
      minute, so that a test can have a run END with its question unanswered.

    How fake.conf is spelt is the fake harness's business and lives here.
    """
    settings = {"version": version, "fail": fail, "slow": seconds}
    if models is not None:
        settings["models"] = " ".join(models)
    if says is not None:
        settings["midrun"] = says
    if says_in_two_pieces is not None:
        settings["split1"], settings["split2"] = says_in_two_pieces
    if says_last is not None:
        settings["final"] = says_last
    if says_on_its_other_stream is not None:
        settings["errsays"] = says_on_its_other_stream
    if ends_on_both_streams is not None:
        settings["across1"], settings["across2"] = ends_on_both_streams
    if leaves_behind is not None:
        settings["spawns"] = leaves_behind
    if leaves_behind_holding_its_streams is not None:
        settings["holds"] = str(leaves_behind_holding_its_streams)
    if will_not_take_a_polite_stop:
        settings["ignores"] = "term"
    if while_this_is_there is not None:
        settings["until"] = str(while_this_is_there)
    if asks is not None:
        settings["ask"], settings["askwait"] = asks, str(waits_for_its_answer)
    Path(machine.bin / "fake.conf").write_text(
        "".join(f"{name}={value}\n" for name, value in settings.items()))


def brings_its_work_up_to_date(machine) -> None:
    """The fake delegate, told its branch moved, commits its work and rebases it onto what moved.

    Added to whatever fake.conf already says. NOT FROM A REAL RUN: the fake does
    what the words it is given ask, because a delegate does what its task says.
    """
    conf = Path(machine.bin / "fake.conf")
    had = conf.read_text() if conf.is_file() else ""
    conf.write_text(had + ("" if not had or had.endswith("\n") else "\n") + "catchup=rebase\n")


def writes_its_one_line_into(machine, path: str) -> None:
    """Where the fake delegate's one line lands from now on, in place of `WHAT_THE_FAKE_DELEGATE_WRITES`.

    Set in whatever fake.conf already says, so that two attempts can each leave a file of their own
    and a test can tell the work a copy STARTED with from the work its own attempt did.
    """
    conf = Path(machine.bin / "fake.conf")
    had = [line for line in (conf.read_text().splitlines() if conf.is_file() else [])
           if not line.startswith("writes=")]
    conf.write_text("".join(f"{line}\n" for line in [*had, f"writes={path}"]))


def _harness(machine):
    return str(machine.bin / "opencode")


def sessions_the_harness_has(machine) -> list[str]:
    """The session ids the harness itself still holds."""
    done = subprocess.run([_harness(machine), "session", "list"],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout.split()


def the_harness_was_asked_to_delete_a_session(machine) -> bool:
    """Whether anything at all ran the harness's own session-delete command."""
    return "session delete" in machine.harness_log()


# --- what a task can ask of the fake delegate, and where a sandboxed fake keeps things -------------
#
# A delegate does what its task says, so the task is how a test asks one to reach outside its
# copy. A wrapper script in front of the fake (`a_hostile_delegate`) cannot do it on a sandboxed
# project: the sandbox lets the harness's own executable be read and nothing beside it, so a
# wrapper could not start the script it wraps, and `fake.conf` cannot be read from inside either.

WHAT_THE_FAKE_DELEGATE_TRIED = "fake-delegate-tried.log"  # in its copy: one line for each thing tried


def a_task_that_tries(task: str, writes=(), reads=()) -> str:
    """A task's text that also asks the fake delegate to try these writes, then these reads.

    How each went lands in `WHAT_THE_FAKE_DELEGATE_TRIED`, in the copy, in this order:
    `write PATH ok`, `write PATH refused`, `read PATH ok N bytes`, `read PATH refused`. What was
    read is never kept, only how much of it there was.
    """
    asked = [f"fake-delegate: write {path}" for path in writes] + [f"fake-delegate: read {path}" for path in reads]
    return "\n".join([task, *asked])


def what_the_fake_delegate_tried(copy) -> list[str]:
    where = Path(copy) / WHAT_THE_FAKE_DELEGATE_TRIED
    return where.read_text().splitlines() if where.is_file() else []


# --- a delegate that asks about a denial and carries on (the round of 0.1.0b25, track C) ----------
#
# What a sandboxed delegate is told (`delegate.SANDBOXED`, the founder's words of 2026-10-08): when a
# denial leaves it unable to build or test its work it asks its Controller NOW, the way the asking
# paragraph says, once for each thing it needs, saying exactly what was denied, whether to read or
# to write, and why; and it carries on meanwhile with whatever does not need it. The fake does that
# when its task asks it to. TAUGHT FROM THE PARAGRAPH (2026-10-08), THEN FROM ONE REAL RUN
# (2026-10-09, run 20261009T014430-7745b5, OpenCode 1.18.35 on a sandboxed project:
# `docs/reviews/round-b25/real-opencode-run.md`). That run's delegate asked and waited in `bash`
# tool calls that completed, and acted on its answer with a `cp` its harness refused for the user,
# which ended the run. The fake's own header says what it puts on its stream for each, and what
# that run did not show.
#
# With NO answer the fake says its wait TWICE and goes on to the end of its task
# (`looks_for_answers` below). A real delegate under the paragraph as it stood on 0.1.0b25 ran the
# wait four times, looked for a way round and never ended (2026-10-09, run 20261009T090002-c0b83e).
# The paragraph has told a sandboxed delegate to wait once since that day (the founder's sentence),
# and a real delegate given it asked once, ran the wait twice, did its work and ended by itself
# (the same day, run 20261009T103555-de7faf): that is what the fake does now. The fake's own
# header says what it puts on its stream for it, and that its second wait is one more look.

# What the fake says just before its first question: the real run's asking came after a `text` in
# the same step, and those were the run's last words when its harness's refusal ended it.
WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS = (
    "Something I need to build or test my work was denied, so I am asking my Controller and carrying on meanwhile.")


def a_task_that_asks_when_denied(task: str, *, needs_to_write=(), needs_to_read=(), meanwhile=(),
                                 looks_for_answers=1, acts_on_its_answer_with=None, afterwards=()) -> str:
    """A task's text that has the fake delegate NEED these writes, then these reads, to do its work.

    Each is tried as `a_task_that_tries` has one tried, and logged the same way. One that is DENIED
    is asked about at once, through the run's ask folder, under the next number, and the delegate
    does not wait there: `asked N` is the next line in `WHAT_THE_FAKE_DELEGATE_TRIED`. One that
    is allowed asks nothing. It then goes on with the `meanwhile` writes, which need nothing
    outside. Last, it looks for the answer to each question it asked, for up to
    `looks_for_answers` seconds in all, logs `answer N read` or `answer N none`, says which in its
    last words (`what_the_fake_delegate_says_of`), and ends either way, exit 0. A question with no
    answer when that time is up has its wait said twice on the stream, a step each (the second is
    one more look, with no time of its own); one answered by then has it said once.

    `acts_on_its_answer_with` is a folder outside its copy. Having read an answer, it does what the
    real delegate did with its answer: a `cp` naming that folder
    (`what_the_fake_delegate_runs_on_its_answer`), which the harness refuses for the user, and the
    run ends there: `cp PATH refused by the harness` is its last line in the log, the `afterwards`
    writes are NOT made, and its last words are `WHAT_THE_FAKE_DELEGATE_SAYS_BEFORE_IT_ASKS`. With
    no answer read it does nothing of the kind, makes the `afterwards` writes and ends as above.
    """
    asked = ([f"fake-delegate: needs write {path}" for path in needs_to_write]
             + [f"fake-delegate: needs read {path}" for path in needs_to_read]
             + [f"fake-delegate: write {path}" for path in meanwhile]
             + [f"fake-delegate: answers {looks_for_answers}"]
             + ([f"fake-delegate: acts on answer with {acts_on_its_answer_with}"]
                if acts_on_its_answer_with is not None else [])
             + [f"fake-delegate: write {path}" for path in afterwards])
    return "\n".join([task, *asked])


def what_the_fake_delegate_runs_on_its_answer(path) -> str:
    """The command of the call the harness refuses when the fake acts on an answer: a `cp` that
    names the outside folder by its full path, into its private temporary folder."""
    return f'cp -R -p {path} "$TMPDIR/"'


def what_the_fake_delegate_asks(kind: str, path) -> str:
    """The question the fake writes about a denied `write` or `read` of `path`: exactly what was
    denied, whether it needed to read or to write there, and why. One line, with no single quote."""
    how = {"write": "a write to", "read": "a read of"}[kind]
    return f"I was denied {how} {path}, and without it I cannot build or test my work. What should I do?"


def what_the_fake_delegate_says_of(number: int, answer: str | None = None) -> str:
    """Its last words about one question: the answer's first line when one came, or that none did."""
    if answer is None:
        return f"No answer to question {number} came, so I went on without it."
    return f"The answer to question {number}: {answer}"


def _where_a_sandboxed_harness_keeps_things(private_home) -> Path:
    """The fake's own data directory inside the private home a sandbox gave it.

    It keeps its sessions and its log beside its own script where it may write there, and here
    where it may not, which is where the real one keeps its sessions always.
    """
    return Path(private_home) / ".local" / "share" / "opencode"


def sessions_a_sandboxed_harness_has(private_home) -> list[str]:
    where = _where_a_sandboxed_harness_keeps_things(private_home) / "sessions"
    return [line.split(" ", 1)[0] for line in where.read_text().splitlines()] if where.is_file() else []


def what_a_sandboxed_harness_logged(private_home) -> str:
    where = _where_a_sandboxed_harness_keeps_things(private_home) / "harness.log"
    return where.read_text() if where.is_file() else ""


# OpenCode's own switch for a private server in place of the background service (`opencode run --help`,
# 2.0.31: "Run with a private server instead of the background service"). The fake accepts it and changes
# nothing for it; what a test reads is whether the harness was started with it.
A_PRIVATE_SERVER = "--standalone"


def started_with_a_private_server(logged: str) -> list[bool]:
    """For each run the fake logged, in order: whether its arguments carried the private-server switch."""
    return [A_PRIVATE_SERVER in line.split()[1:] for line in logged.splitlines() if line.startswith("args=")]
