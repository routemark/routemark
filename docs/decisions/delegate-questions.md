# Delegate questions: how a delegate asks, and how the answer gets back

_A design note for the founder. Written 2026-09-23, overnight, Track B, for
OBS-4 ("A delegate that stops to ask something is not a failure. The
Controller answers or asks the user, and the session resumes."). One decision
at the end. Nothing in this note is built: no code for the `ask` verb exists.
What IS built tonight is the other half, described first so the decision has
its context._

## Legend (each term once)

- **Delegate** -- the cheaper model, working in its harness (OpenCode, say) in
  a private copy of the project.
- **Controller** -- the premium model the user talks to (Claude Code or Codex),
  which hands work to delegates and takes it back.
- **Harness event** -- a line the harness itself prints in its machine-readable
  mode, in its own fixed shape. It is the harness speaking, not the model.
  Everything OBS-4 reads comes from these, never from what the model wrote.
- **Write root** -- on a sandboxed project, the one folder the delegate may
  write into. It holds the private copy and, beside it, the delegate's private
  home. On an open project there is no fence and the delegate can write
  anywhere its user can.
- **Launcher socket** -- the file Track A's launcher listens on, under
  Routemark's state home, with owner-only permissions. A sandboxed delegate
  cannot reach it, on purpose: that is what keeps a delegate from asking the
  launcher to start something outside its own fence.

## What is built tonight: Routemark NOTICES when a delegate asked

`harnesses/opencode.read` records, on the run, each time the delegate asked:
the time, the tool, and the delegate's words, quoted as data. It is a fact with
a time, like `interrupted` or `merged`, never a status, so the census does not
move and "did this run do work" is still `diagnose.did_work` alone.
`routemark progress` shows it while the run is going and after;
`routemark report` lists it, and `report --json` carries it as command output.
The loop skill (section 5b) tells the Controller to read it as data, answer or
ask the user, and continue the same session with `routemark delegate --after`.
A continuation today is given the earlier run's REVIEW FINDINGS, and `--after`
stops with a `Problem` on a run with no review that found anything, so the answer
travels as a finding of a `fail` review: `judge`, `verdict`, then `--after`.
It is `fail`, not `pass-with-findings`, because nobody has read that tree: a
passing verdict would be recorded as the Controller's gate review of it and
would open its merge if the continuation never ran (review of Track B). The
price is that `report` counts the attempt among failed reviews. That is three
commands for one answer, and it is one of the things the `ask` verb below
makes unnecessary.

**What OpenCode actually lets a delegate ask, read from its source** (the
1.18.25 checkout at `~/Development/opencode/opencode` and the installed 1.18.30
binary agree on every line that matters here):

1. **A permission.** When a tool call needs the user's say-so (the user's own
   `permission` block says `ask` for it, or it reaches outside the project),
   `opencode run` without `--auto` answers no on the user's behalf, prints
   `! permission requested: ... ; auto-rejecting` for a person, and the tool
   call's own event reports `"status": "error"` with OpenCode's fixed words
   "The user rejected permission to use this specific tool call." **Real runs
   have shown this** (the real runs of 2026-09-21, on an open project
   and on a sandboxed one). This is what Routemark
   reads today.
2. **A question, through OpenCode's own `question` tool.** Under `opencode run`
   this cannot happen. `run` gives every session it creates a `question: deny`
   rule for every pattern (`packages/opencode/src/cli/cmd/run.ts`, the `rules`
   list), and a tool denied for every pattern is taken out of the model's tool
   list altogether (`Permission.disabled` in
   `packages/opencode/src/permission/index.ts`, applied in
   `packages/opencode/src/session/llm/request.ts`). The model is never offered
   the tool. `read` still reads that tool's shape, so the day a harness does
   offer it the question is not lost, but no real run has shown it and the
   source says `run` never will. This corrects the brief, which expected a
   question-tool event with its denial in it.

So under OpenCode's `run`, a delegate that wants to ask a real question (which
database, keep the old endpoint or not) has no structured way to do it. It
asks in its final words and ends its turn, and prose is never the signal.
**That is the gap the `ask` verb closes.**

## The full answer: a `routemark ask` verb the delegate runs

The shape is Orca's, which solved exactly this (the Orca study of
2026-09-23, section 3B and appendix item 12):

- The delegate runs `routemark ask --question "..."` through its ordinary shell
  tool. The command **blocks the delegate's turn** until the Controller answers,
  then prints the answer, which the delegate reads as the tool's output and
  carries on with. It needs nothing from the harness's own interface: any
  harness that can run a command can ask.
- Routemark tells the delegate to use it in the contract it already writes for
  every delegation, as Orca's preamble does ("NEVER use AskUserQuestion; use
  `orchestration ask`": `src/main/runtime/orchestration/preamble.ts`, lines
  104-114, under `~/Development/Orca/orca`). That instruction is a request;
  the mechanism that makes the run continue is the reply, which is Routemark's.
- **Timeout, then resume by id.** A harness's shell tool gives up on a command
  after a while (OpenCode's default is two minutes, which the model may raise).
  On timeout the question STAYS pending, and the command prints the exact
  `routemark ask --resume <question id>` to run next and says "do not ask
  again", as Orca does (`src/cli/handlers/orchestration/question-handler.ts`,
  lines 93-121). Asking twice never makes two questions.
- **An idempotent reply.** The Controller answers with
  `routemark answer --run <run id> --question <id> "..."`. Answering the same
  question with the same words again changes nothing; a second, different
  answer to an answered question is a `Problem` that says what was already
  answered. Orca's version: `src/main/runtime/orchestration/db/questions/question-threads.ts`
  and the blocking loop in
  `src/main/runtime/rpc/methods/orchestration/messaging/ask-methods.ts`,
  lines 118-166.
- **Both directions cross the credential remover.** Credentials do not leak
  into results or logs (the charter), and a question and its answer are both
  free text. The question the delegate wrote goes through
  `credentials.redact`, the remover the output log already uses, before
  `progress`, `runs` or `report` shows it and before it is recorded on the
  run. The answer goes through the same `credentials.redact` before it is
  written where the delegate reads it and before it is recorded, so a key
  pasted into an answer never reaches the delegate's write root, the record
  or a log. A credential a delegate needs is given to the harness's own
  login, never carried in an answer.
- `routemark progress` and `routemark runs` show a pending question, quoted,
  exactly as they show tonight's `asked` fact. It is still a fact with a time,
  never a status: "asked at", "answered at".
- **No new stop.** Nothing here refuses anything. A question nobody answers
  leaves the delegate waiting, which `progress` shows and a person ends with
  `routemark stop`, the way any run is ended today.

Two things the verb must still settle, found while writing this, and neither is
the founder's unless he wants it:

- **Running `routemark` inside the sandbox.** The sandbox fences reading, not
  executing, so a Python program whose own files live under the user's home
  may start and then fail to import itself. Either the verb's install place is
  readable from inside, or the delegate's side of the protocol is simple
  enough to be a few lines of plain shell (write a file, wait for another).
  To be measured before building.
- **The delegate can write its own answer.** Whatever channel it can write to,
  it can forge a reply in. That is harmless -- a delegate that answers itself
  has only its own contract to fool, and what merges is still what was judged
  -- but the note says it so nobody later mistakes the answer file for an
  authenticated message.

## The one decision: where the question and the answer travel

The delegate must be able to hand a question OUT and get an answer IN. On an
open project that is easy, because it can write anywhere. On a sandboxed
project it can reach only its own write root. So the channel has to be
something a sandboxed delegate can reach, and nothing else it should not.

**The question for you:** should a sandboxed delegate's question and its
answer travel as **two small files in the delegate's own write root**, or
through **a socket** the delegate is allowed to reach?

What goes wrong without a channel at all: the delegate hits "which of the two
databases?", guesses or stops, ends its turn with the question buried in its
last words, and the run is judged as if it had finished. The Controller finds
the question only by reading prose, and a guess it made may already be in the
result.

- **A. Two files in the write root (recommended).** `routemark ask` writes
  `question.json` in a Routemark folder of the write root, BESIDE the private
  copy and never inside it (inside, it would be part of the result and could
  merge). It then waits for `answer.json` beside it. `progress` and `runs`,
  running outside, read the question and show it as data; the Controller's
  `routemark answer` writes the answer file. Nothing is widened: the delegate
  already writes there. The test put to any write a delegate makes --
  does something outside the sandbox read what it wrote? -- answers yes, the
  question text, which Routemark shows to the Controller as data exactly as it
  shows the delegate's output today; nothing outside the sandbox EXECUTES it
  or takes a program name or a setting from it. **One gap to close when it is
  built** (parked, 2026-09-23): the delegate can put a
  LINK where either file should be, and a reader or writer outside that
  follows it would show the Controller a file the link points at, or write the
  answer into one. So Routemark opens both without following a link
  (`O_NOFOLLOW`, as `sandbox._A_DIRECTORY_ITSELF` already does), takes only a
  regular file, and reads a capped size. The same files work unchanged on an
  open project.
- **B. A socket the delegate can reach.** Track A's launcher socket is out of a
  delegate's reach by design, and making it reachable would let a delegate ask
  the launcher to start things. A second socket just for questions, placed in
  the write root, needs NO new grant: the profile Routemark writes for every
  sandboxed attempt already lets a delegate bind and connect to a unix socket
  anywhere under its write root (`sandbox.profile_text`). (An earlier draft of
  this note said it would need one; that was wrong, and the review of Track B
  caught it.) What B costs instead: something outside the sandbox has to be
  LISTENING for the whole run, and a question asked while nothing listens (the
  `routemark delegate` process gone, the machine asleep) is lost, where a file
  waits; the delegate can remove the socket and put its own in its place, as it
  can replace a file; and a socket's path must fit in 104 characters, which a
  write root under the user's home does not always leave room for.

**DECIDED 2026-09-24 (the founder): A, the two files.** The build waits for its own round; the parked 5b accounting row closes with it.

**Recommendation was: A, the two files.** Neither option needs a new grant. A needs
no listener, keeps a question that nobody is there to read yet, and has no
path-length limit, and the resume-by-id above is simply reading the same file
again. Neither needs a new stop, a new setting or a new kind of record; the
question and its answer are facts with times on the run.

## For the next real run (goes on the MacBook trial checklist)

_Built on 2026-09-24 (round 3):
the delegate's side is plain shell on plain-text files under
`$ROUTEMARK_ASK_DIR`, the Controller answers with `routemark answer`, and the
loop skill tells a Controller to look at `progress` every few minutes while a
delegation runs, because nothing else tells it a question is waiting. The
founder chose that on 2026-09-24 and asked for this real run to show whether it
is enough: does a real delegate ask through the files, does OpenCode leave the
`$ROUTEMARK_ASK_DIR` commands alone as its source says, and does the Controller
see the question in time._

**Delegate a task that must ask.** No real run has yet shown a delegate asking
under Routemark: the only evidence of the permission shape is from runs that
were testing something else, and the question-tool shape is from source alone.
Give a real OpenCode delegate a task it cannot finish without a decision (two
equally plausible places to put a file, say), on a scratch project with a
scratch `ROUTEMARK_HOME`, and read what `routemark progress --run <id>` and the
kept `output.log` show. That settles whether a real delegate under `run` asks
only in prose, tries the denied `question` tool anyway, or asks for a
permission, and teaches the fake what it did.
