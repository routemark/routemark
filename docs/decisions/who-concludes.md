# Who concludes: Routemark states the evidence, the Controller names the cause

_A design note for the founder, written 2026-09-24 after the rounds 2 and 3
report. His answer to its decision 2: "We need to look at this more
holistically - is it just this particular instance or is it a change we need to
do at the framework level ... Controller should also have access to logs beyond
what routemark just communicate - like this time we have to look into the logs
and runs - i guess we still do not know why ollama run failed?" Two read-only
reviews fed it: every place Routemark concludes something rather than states a
fact, and every piece of evidence a run leaves and who can reach it. Nothing in
this note is built. One decision at the end._

## Legend (each term once)

- **A conclusion**: Routemark naming a cause, a category, a blame, success or
  failure, or advice, from evidence it interprets.
- **A fact**: something Routemark reads exactly: an exit code, a tree, a
  commit, a file, or a field the harness itself reports in its machine-readable
  output (an error event with a code, a finish reason, usage numbers, a session
  id).
- **Free text**: what a model or a tool printed. Anything can be in it,
  including words copied from files the delegate read.
- **The harness's own record**: what the harness keeps about a session outside
  Routemark (OpenCode's session store and log; Prime's session files).

## Why the run stopped, now that we know

Two runs on the night, and in both the answer was in the evidence, not in what
Routemark said.

1. **The quota (attempt 1, `kimi-code-plan-global/k3`).** The stream Routemark
   keeps held OpenCode's own `error` event: `APIError`, status 403, "You've
   reached your 5-hour usage limit ...". Routemark's diagnosis did not read that
   event first. It searched the whole transcript for patterns, and the "not
   logged in" pattern, checked first, matched words inside files the delegate had
   READ (the fake harness, the OpenCode adapter's own pattern list, the OpenCode
   skill). It then printed advice to log in again, and left the matching line
   out of what it said. Even reading the status code alone would have misled: a
   generic rule reads 403 as "provider key", and Kimi sends 403 for a quota.
2. **The 62-second continuation (`ollama-cloud/kimi-k3`).** The stream showed a
   last step with 1,080 output tokens, reason "stop", and no text and no tool
   call. The stream never carries the model's thinking; OpenCode's own session
   store does (`opencode export <session>`). There the last step's 4,754
   characters of thinking hold a finished plan, a reply, and a COMPLETE `edit`
   tool call (the file, the old text, the new text), written in Kimi's raw
   template markup (`<|open|>tools<|sep|><|open|>call tool="edit" ...`) inside
   the thinking channel. Ollama Cloud never turned it into a real tool call and
   reported "stop"; OpenCode saw nothing to do and ended the run with exit 0.
   **The model did not give up: the provider failed to parse the model's own tool
   call.** (The first reading, in the chat and in the report, stopped at the
   first 2,500 characters and called it thinking cut off mid-sentence. That was
   wrong.)

Neither answer needed new cleverness in Routemark. Both needed the Controller
to be handed the evidence, and Routemark to say less that it could not know.

## Is it one instance or a pattern? A pattern.

The first review went through every module and found about forty places where
Routemark concludes something. Most rest on facts and are sound (exit codes,
trees, `did_work`, the harness's structured usage and session). The ones that
rest on free text or on an assumption about a provider cluster in one design
choice and a few habits:

**The design choice, FIX-2's diagnosis.** A seven-way cause is picked by
matching patterns anywhere in the transcript, first match wins, in three places
(OpenCode's patterns, Prime's, and a generic list). What depends on it:

- the census-pinned `diagnosis` field;
- the `attribution` field, set automatically to "the environment" whenever a
  cause was found, and so the charter's own figure (Routemark's and the
  contract's share of failures, target under 10%);
- the advice `delegate` prints;
- for Prime, which exits 0 on a provider failure, WHETHER THE RUN FAILED AT ALL,
  and so whether it is remembered as real work on this machine (`used/`).

It was wrong on the quota. It can be wrong on Prime: that adapter's own pattern
"No API key found for" is written in its source, so a delegate that read that
file and then failed is "provider key"; and Prime repeats the task on its
stream, so a contract that mentions "API key" is diagnosed from the Controller's
own words.

**The habits, the same shape in smaller places:**

- a run that did no work before the harness started is attributed to Routemark
  automatically, though some of those are the environment's (a full disk);
- **a continuation that failed is told "abandon this attempt"** on the
  assumption that its session could not continue. There is no `did_work` check,
  so a continuation that did real work and then hit a quota is told to throw it
  away, and abandoning takes the chain's copy with it. Read off the code, not
  seen. It is the most dangerous line of the lot;
- `routemark try` calls exit 0 "answered", which Prime's exit 0 on a provider
  failure makes untrue;
- `routemark discover` concludes a model "is no longer offered" from the
  harness's model list, against the founder's 2026-09-20 rule that nothing is
  concluded from a list;
- the Controller of a run is picked by the most recently modified session file,
  and the Controller's cost is read from the newest session and marked
  complete (wrong for a Workflow agent on the dogfood);
- reasoning tokens are assumed to be inside "output" (Kimi counts them apart:
  the saving reads about 5% low).

**What must stay mechanical, because it is the charter's.** The credential scan
(SAFE-4), the sandbox's own self-check (SAFE-2), the exact-tree merge and its
readback (MERGE-1), MERGE-2 and MERGE-4, AUTO-4's terminal check, and `stop`'s
liveness rule. They check the Controller's and the delegate's work, so neither
can be the one who decides them, and each rests on exact bytes and trees or
fails closed. Nothing below touches them.

## What a Controller can reach today, and what it cannot

The second review mapped the evidence.

- **Routemark keeps** the run record (`<home>/runs/<id>/run.json`) and
  everything the harness printed, redacted line by line as it arrived
  (`<home>/runs/<id>/output.log`). The quota's error event and the silent last
  step were both there. But **nothing tells a Controller where the log is**
  (the skills say "read the kept log" five times and never say where), and
  `progress` prints neither the log's path, nor the session id, nor the last
  step's finish reason. It reported "The last thing opencode said: My oldString
  had a typo ... Let me check", which was step 4's text, and the run was
  recorded as a clean finish.
- **The redactor can break a line of the kept log** (it swallowed a JSON escape
  inside a tool result), and the reader then skips that event without saying
  so. Harmless on the night; had it been an error or a refusal event, the last
  words or an ask would have vanished.
- **Only the harness's own record has the thinking.** OpenCode's `run` emits
  thinking only with `--thinking`, which Routemark does not pass. Retries are
  only in OpenCode's own log.
- **The harness's own record is the user's, raw.** It holds tool outputs
  Routemark's remover never saw. Reading it narrowly, for one session, is the
  user's own tool read by the user's own agent: Routemark leaks nothing by
  pointing at it, and it must not keep or print it unredacted. A Controller must
  never be sent to browse the harness's data folder: its login files and token
  tables are there. On a sandboxed chain that record lives inside the box and is
  deleted at merge or abandon.
- **The rule "Routemark never reads the harness's own session"** (the stop
  scan's docstring) is about the credential scan's scope; the founder's Q-12
  decided only that Routemark never DELETES it. Printing the harness's own read
  command, as `disk --sessions` already prints its delete command, stays within
  it.

## The decision: one principle for the framework

**The principle.** Routemark concludes only what it can enforce or measure
exactly: the guarantees, git and file facts, and the fields a harness reports
in its machine-readable output. Everything else it STATES as evidence, quoted as
data, with where the full record is; the Controller reads it, names the cause,
and records it. It is the 1b test applied to Routemark's own words: can
Routemark know this? If not, it says what it saw and where to look.

**What that means, built as one round (about a day):**

1. **Evidence to the Controller.**
   - `progress` and `delegate` print the kept log's path, the session id, the
     harness's own error event when there is one (its name, code and words,
     quoted), and the last step's finish reason. A step that produced output
     with no text and no tool call is said as a fact.
   - Each harness adapter gives the exact read-only command for its own record
     of a session (OpenCode: `opencode export <session>` with a narrow query;
     Prime: its session file), and Routemark prints it and never runs it, beside
     the delete command it already prints.
   - The skills say how to read the log and the harness's record narrowly,
     never to dump or browse them, and to read a sandboxed chain's record before
     merge or abandon.
   - OpenCode is started with `--thinking`, so the thinking reaches the kept log,
     redacted and credential-scanned (it closes a blind spot of the scan too).
     One real run, and the fake taught it.
   - The redactor stops breaking a JSON line, and the reader says when it
     skipped one.
2. **No cause named from free text.** The pattern lists go, in all three
   places. The pinned seven-way `diagnosis` field either goes, or becomes the
   Controller's to set: it records the cause with the attribution it already
   records (`routemark attribute`). A run's failure is stated from facts: the
   exit code, whether it did work, and the harness's own error. The automatic
   attributions stop; a failure is the Controller's to attribute, and until it
   does the report says "unattributed".
3. **The smaller habits.** The "abandon this attempt" line after a failed
   continuation is replaced by `stop`'s one rule (a run that did work is offered
   judge, never abandon). `try` says what the harness answered, not "answered"
   on exit 0. `discover` states the list as a fact, as the 2026-09-20 rule
   says. The Controller and its cost are recorded only from what the Controller
   says (`--controller`) or marked "not read", never guessed from file times.
4. **Unchanged:** the guarantee mechanisms listed above.

**Options.**

- **A. Adopt the principle and build the round**, with the diagnosis field
  going (the census drops one pinned status field) and the Controller's
  attribution carrying the cause in words. Cost: about a day, one real run.
  New stops: none. One census change: yours.
- **A2. The same, with the seven categories kept as the Controller's to set**
  through `routemark attribute`. The same cost; the census is unchanged in
  count, only in who sets it.
- **B. Evidence only** (item 1), keeping Routemark's diagnosis but reading it
  from the harness's error event first. About half a day. The pattern lists stay
  and will be wrong the next time a provider words a failure differently.
- **C. The narrow fix only**: the diagnosis reads the error event and not tool
  output. About 45 minutes.

**Recommendation: A.** The night showed both halves: Routemark's one
conclusion from prose was wrong, and the evidence that answered both questions
was already on disk or one command away, unused. A seven-way vocabulary was
built for a pattern list to choose from; a Controller can say the cause in a
sentence, and the report's track record already rests on whose fault a failure
was, which is the Controller's. The "abandon" line should be fixed whichever
option is chosen: it can throw away a delegate's work before anyone has judged
it.
