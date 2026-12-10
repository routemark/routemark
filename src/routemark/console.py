"""`routemark console` (CON-1): the local console, ending with its terminal.

The current requirements in `docs/requirements.md` govern. Existing local
views and skills remain readers. M4 adds an Organisations page, exactly two
write addresses, connection/receipt records and the approved 30-second retry.
Checking a member key sends no task facts; completing the connection is a
separate action. Every other action remains a printed command.

This docstring is the authority on the console's interface; it was fixed first
in `docs/console-interface.md`, and where this says something more exactly, this
wins. It keeps the who-concludes principle (`docs/decisions/who-concludes.md`):
every line the page shows is a fact from a record, an ask folder or git, what a
harness or a Controller's command answers about itself, what a skill's own
files say, or the exact command, filled in. Nothing here names a cause.

**The read addresses, all GET.** Two POST addresses additionally exist:
`/api/organisation/connect` checks a key or completes its staged connection;
`/api/organisation/remove` removes the connection locally. They require exact
Host/Origin, the session cookie, JSON content type and a separate CSRF header.
`/team` and `/team.js` serve the organisation page. `/api/organisations` returns
confirmed receipts, pending counts and the CSRF token, never member keys.
Every other non-GET request is 405 with `Allow: GET`.

    /open/<one-time token>  spent on first use, under a lock: 303 to `/` with
                            `Set-Cookie: routemark_console_<port>=<session secret>;
                            HttpOnly; SameSite=Strict; Path=/`. Any later use: 403
    /                       the page's `index.html`
    /console.css            its `console.css`
    /console.js             its `console.js`
    /logo.png, /favicon.png its two pictures, `image/png`, read as bytes like the rest
    /api/runs               exactly what `routemark runs --json` prints (`runs.document`)
    /api/report             exactly what `routemark report --json` prints (`report.report`); with
                            `?from=YYYY-MM-DD&to=YYYY-MM-DD`, either or both, what `--from` and `--to`
                            print (MEAS-10). The only address that reads a query; anything else in it
                            is a 400 with one fixed sentence (`WINDOW_NOT_READ`)
    /api/summary            exactly what `routemark summary --json` prints (`summary.document`): the
                            facts that may leave this machine (TEAM-1), command output only (Q-21)
    /api/disk               exactly what `routemark disk --json` prints (`merge.disk`)
    /api/attention          the console's own document (`attention`), command output only:
                            nothing of it is ever written to a record (Q-21)
    /api/machine            the console's own document about this machine (`machine`), command
                            output only (Q-21): what `routemark discover --json` prints
                            (`discover.report`), the version the last merged task on this machine
                            ran with for each harness (`report.versions_ran`), and each Controller
                            here with the version installed for the terminal. The one document
                            that ASKS: it starts each harness's own questions and each
                            Controller's `--version`, every time it is asked for, and keeps no
                            answer
    /api/run/<run id>       one run's task, `run_document.build`'s answer (asked through
                            `_run_document`), command output only (Q-21). A name that is not a
                            run id (`judge.RUN_ID`) never reaches the builder, and that and a
                            run with no document (None) are both an ordinary 404
    /api/skills             the console's own document about the skills in Routemark's home
                            (`the_skills`), command output only (Q-21): those shipped with
                            Routemark, those made on this machine, and how each stands in each
                            Controller
    /api/skill/<where>/<name>
                            one skill's own text (`one_skill`), command output only (Q-21).
                            `<where>` is `shipped` or `own`, and `<name>` is letters, digits, dot,
                            dash and underscore, at most 80 of them, not starting with a dot
                            (`A_SKILL_NAME`). Anything else never reaches the builder, and that
                            and a name the list does not give in that folder (None) are both an
                            ordinary 404

Every request whose `Host` header is not exactly `127.0.0.1:<port>`, once, is
refused with 403, the one-time address included (DNS rebinding). Every request
but the one-time address needs the session cookie, compared in constant time,
or it is refused with 403. A refusal is a short plain text that names nothing
secret. Every response, refusals and the server's own answers to a malformed
request included, carries `SECURITY_HEADERS`.

**The secret never sits on a command line** (pilot 2, finding N: a command line
is readable by every user of the machine). The browser is sent to the one-time
address with `webbrowser.open`, which on macOS hands it to `osascript` on
standard input; that address is spent on first use and exchanged for an
HttpOnly, SameSite=Strict cookie. The one-time token and the session secret are
each `secrets.token_urlsafe(32)`, made when the console starts and held in this
process's memory only.

Every address but the one-time one is behind the same Host and cookie checks, the run
document, the two skills documents and the pictures included. The listen backlog is `_Server.request_queue_size`,
room for a page load's requests arriving together (parked row A4).

**One door out.** Every JSON document leaves through `out`: the whole structure
through `credentials.redact_all`, then every string in it, keys included, through
progress's helper `_as_data(value, None)`, which writes C0, DEL, C1, U+2028 and
U+2029 as a visible escape (a newline arrives as the two characters backslash
and n). The page therefore never receives a control character, and shows every
string with `textContent`. A skill's text is sent as a list of its lines for
that reason: a skill can hold a backslash and an n of its own, in a code
example, and a line needs no line break. A file's text is redacted whole,
by `credentials.redact_said`, before it is cut into those lines (`_lines`):
the door reads a line at a time, and a value can stand on a later line than
its name, which only that form of the remover reads as one text.

**Existing read documents write nothing.** They never make the state home
or a Controller's skills folder. Organisation connection/removal actions and
the sender write only the approved records; claiming updates existing tasks:
with no home, every document read from it is empty. The page's files are read
once, when the console starts, from
the package's own `page/` folder (found beside this module, the way
`skills.packaged_dir` finds the skills), and served from memory; nothing else is
read from disk per request except what the documents read. One document starts
a command: `/api/machine` asks each harness what `routemark discover` asks, and
each Controller's command for `--version`; no other document starts anything.
Only a checked member key is staged in memory until confirmation or another check. If the page is not built, `/` is
a short placeholder and the documents are still served. Nothing is logged per
request: the one-time path would be. It is Python's own server, on
the loopback address, on a port the operating system picks: no dependency, no
resident process, no install step.

**It ends when told.** Ctrl-C (SIGINT), SIGTERM, and the terminal closing
(SIGHUP) end it with exit 0. Nothing else ends it.

**`/api/attention`**, what each list holds (the page only shows them):

- `asking`: every question a delegated run's delegate asked through its ask
  folder that has no answer, on a run not merged, not abandoned and not carried
  on by a later attempt that holds the chain (`progress._holds_the_chain`, OBS-8's
  one rule). Read through `progress._the_questions`: live from the folder while
  the run has not ended, from the record once it has (`run_ended`). `empty` is a
  question file that is there and empty (still being written, or a write that
  failed), whose `question` is null. The command
  is `progress.answer_command` while it has not ended, and
  `progress.carry_on_command` once it has, as `progress.question_said` words them;
  `whose` is the Controller's. A folder holding more than `progress` reads
  (`questions_unread`: numbered questions past the first `asks.SHOWN`, and other
  names) is said in `could_not_say`, with the counts, never dropped (parked row A7).
- `credential_findings`: every judged run, open as above, whose scan IN FORCE
  has findings (`judge.the_findings_of`, numbered; `said` is
  `judge.how_a_finding_reads`). Which scan is in force turns on where the run's
  target branch is now, read once per run for this list and `branch_moved`
  together (`_where_the_branches_are`). `whose` says whose the command is, so the
  page never works it out from the entry's shape: `"you, in person"` (AUTO-4) or
  `"the Controller's"`. Every entry carries `abandon_command`, the way out,
  spelt by `runs.abandon_command` as the review list spells it.
  The reading is `runs.the_credential_findings_in_force`, which `routemark runs`
  and `progress` ask too. Every command carries the acceptances the merge needs
  besides: `--accept N:"$WHY_N"` for each finding of a passed review that does
  not block, and `--accept-check N:"$WHY_CHECK_N"` for each check that did not
  pass on the judged result, unless the branch has moved (MERGE-2).
  - Not moved (`branch_moved: false`): the judged tree's findings (`on: "judged"`,
    `tree` the judged tree), with the user's in-person clearing command naming it.
  - Moved, and the judgement's `caught_up` (`merge._the_catch_up_on_record`) is
    onto the commit the branch is at now: a merge applies the change on top of
    that commit and numbers the findings afresh on the combined tree, so they are
    the combined tree's (`on: "combined"`, `onto` that commit, `tree` the combined
    tree, `branch_moved: true`), with the in-person clearing command naming the
    combined tree. A combined tree whose scan is clean is not listed; one whose
    scan cannot be read has `findings: null` and the plain merge, the Controller's.
  - Moved with no catch-up onto where it is now (`branch_moved: true`), or a tip
    that could not be read (`branch_moved: null`, said in `could_not_say`): the
    judged tree's findings as the fact they are (`on: "judged"`), and the plain
    `routemark merge --run <id>`, the Controller's: it builds the combined tree
    and prints the clearing command for it. A clearing naming the judged tree
    would be refused there.
  A judged scan Routemark cannot read is listed with `findings: null` and
  `routemark judge --run <id>`, the Controller's, and its branch is not read
  (`branch_moved: null`). `onto` is null except on the combined tree.
- `review`: every run, open as above, that is over (it ended, or it was judged),
  with what it waits on in `fact` and its commands, in run id order. Built by
  `runs.for_a_decision`, the one builder `routemark runs` lists as "Waiting for
  a decision" and `progress` ends on. `abandon_command` is always there, the
  Controller's way out; `recorded` is when the fact was recorded.
  - Its working copy went with a later attempt of its chain (`stop.copy_gone`,
    asked first, whatever its review said): that sentence as `fact`,
    `controller_command` and `waiver_command` null, abandon the one command.
  - Never judged, held at its budget (`fact: "held"`, DELEG-11): `controller_command`
    `routemark judge --run <id>`; `held` the fact as the record keeps it (when, the
    budget, the usage then, the step); `budget_command` the continuation that approves
    more (`--after` with `--budget "$NEW_BUDGET"`) and `attribute_command` the way to
    stop it with a reason (`attribute`, then abandon), both the Controller's; `recorded`
    the hold's time. Those three keys are null on every other entry.
  - Never judged, ended having done work (`fact: "not judged"`): `controller_command`
    `routemark judge --run <id>`; `judged`, `tree` and `waiver_command` null;
    `recorded` its `ended`.
  - Never judged, ended having done no work (`fact: "no work"`, `diagnose.did_work`):
    abandon alone; `judged`, `tree`, both other commands null; `recorded` its `ended`.
  - Judged, no Controller review of the judged tree (`fact: "no review"`, `recorded`
    null) or one that said fail (`fact: "fail"`, `recorded` its time):
    `controller_command` the review (`routemark verdict ...`), the Controller's;
    `waiver_command` the user's, in person.
  - Judged, its review of the judged tree passed (`fact: "pass"` or
    `"pass-with-findings"`, `recorded` its time): `controller_command` the merge,
    with `--accept N:"$WHY_N"` for each finding that does not block and
    `--accept-check N:"$WHY_CHECK_N"` for each check that did not pass (none once
    the branch has moved), the Controller's; `waiver_command` null. With an open
    credential finding on a branch that has not moved, `controller_command` is
    null and `clearing_command` is the user's own, in person, the command
    `credential_findings` carries; `clearing_command` is null on every other
    entry. Such a run may also be in
    `credential_findings` or `branch_moved`, whose command is then the exact one
    its merge needs, and the page shows that entry in its place.
- `branch_moved`: every run, open as above, whose Controller review of the judged
  tree passed, and whose target branch in the real repository now resolves to a
  commit other than the judgement's `start_commit`, read with git, read-only
  (`merge._the_branch`, `merge._where_the_branch_is`), once per run for this list
  and `credential_findings` together. A project directory that is not there, or
  a branch that does not resolve, is left out and said in `could_not_say`, once.
  `routemark merge` catches up on its own, so the command is the plain merge, the
  Controller's (`whose`), with an `--accept` for each finding of the review that
  does not block and no `--accept-check`: the checks that count after a move are
  the combined tree's.
- `skills`: `skills.copy_is_stale()`'s line with `routemark skills install`, the
  Controller's (`whose`), or null.
- `finished`: every delegated run with a merge, abandoned, stopped, interrupted,
  held (DELEG-11) or ended fact, newest `at` first, at most `FINISHED_SHOWN` (`finished_more`
  counts the rest). `what` is the first of those it has, in that order, and `at`
  that fact's time; `by` who stopped or interrupted it; `controller` the chain's
  (`progress._who_started_it`); `failed` is the report's one reading
  (`report._failed_or_sent_back`): it did not run or it broke, and an attempt its
  own review sent back is not one (FIX-6); `sent_back` is the same reading's
  third answer, its own review said fail; `whose` is `report._whose` when it
  failed or was sent back; `why` and `attributed_by` the Controller's own
  attribution; `carried_on_by` the newest later attempt naming it that still holds
  the chain (`progress._holds_the_chain`, the rule the waiting lists use: one that
  gave its work back, or ended having done none, carries nothing on). `next` is null
  except, when nothing carries it on: an ended or held run not judged gets
  `stop._next_after_a_run_that_is_over` (judge when it did work, abandon when it
  did none), and a stopped or interrupted one gets `stop._a_change_of_course` when
  it did work and that same judge-or-abandon answer when it did none.
- `failures_by_project`: per project with a delegated run, `report._failures`
  over that project's runs (the report's own definition, so the numbers agree),
  and the `RECENT_SHOWN` newest failures with the Controller's reason. An attempt
  its review sent back is in none of them: it is not a failure (FIX-6).
- `used`: `discover.used()`, each entry cut to its harness, provider, model and
  when it was last used; null, with a line, when it cannot be read.
- `queues_show`: what the queues of this machine's connected organisations show of
  its runs, as far as this machine knows (TEAM-15: "a person sees on their own
  console everything it says about them"). One entry for each line of a connected
  organisation's `waiting` section, where the section as it stands is the one the
  service last acknowledged (the receipts hold its fingerprint and when), in the
  order `organisations.connected()` and the section give them: `organisation`,
  the line's own six facts as that organisation's document holds them, which is
  what is sent, `run`, `project` (the name the document gives the project, never
  a path), `person`, `controller`, `waits_on` (`review` or `answer`) and `since`,
  and `confirmed`, when the service acknowledged that section. The page shows one
  line for each entry wherever it lists that run.
- `queues_unconfirmed`: the lines of a connected organisation's `waiting` section
  that the service has NOT acknowledged as it stands: nothing sent yet, a send
  that failed, or a line new or changed since. `organisation` and the same six
  facts. The page says of each that the run is in what this machine sends that
  queue and that the service has not confirmed it, and never that the queue shows
  it. For both lists the section is built alone (`summary.waiting`: no usage
  figure, no Controller's session file), once for each connected organisation for
  each request and never once for a run; with no organisation connected none is
  built and both are empty. No request is made to read anything back.
- `could_not_say`: what could not be read, each through `progress.could_not_say`,
  which names the kind of failure and never its words. A part that could not be
  worked out never takes the rest of the document down.

**`/api/machine`**, this machine as it answers now (CON-1 as reworded on
2026-10-07). It can take seconds: each harness is asked up to three questions
and each Controller's command one, every one with `harnesses.ask`'s timeout. The
page asks for it only when the reader opens the section, the server answers its
other addresses meanwhile, and no answer is kept between requests. What each key
holds (the page only shows them):

- `now`: the time, as `attention`'s.
- `discover`: exactly what `discover.report()` returns, which is what `routemark
  discover --json` prints: `harnesses`, each as its adapter's `look` describes
  it, and `used`, each thing that worked here with what the machine says of it
  today. Nothing is added, cut or renamed. Null, with a line in `could_not_say`,
  when it could not be worked out.
- `versions_ran`: exactly what `report.versions_ran()` returns for the machine (DISC-4
  and CON-1 as the founder reworded them on 2026-12-09), read from the records and
  asking nothing: one entry for each harness a merged task names, in alphabetical
  order, with `harness`, `last_merged`, the version the last merged task on this
  machine ran with by the time it merged, as its number (`summary._a_version`), and
  `in_image`, null for the machine, which has no one image. A harness whose last
  merged task's version does not read as a number has no entry. Beside the installed
  version in `discover`, never compared with it. Null, with a line in
  `could_not_say`, when it could not be worked out.
- `controllers`: one entry for each Controller `skills.controllers()` finds on
  this machine, in its order. A Controller is found by its own home, as linking
  finds it, never by its command: a command with no home beside it is not asked.
  - `name`: the name `skills` gives it.
  - `recorded_as`: the name its own skill passes as `--controller`, which a
    run's record carries (`measure.WHO`'s keys). `skills` holds the pairing with
    `name` and `command`, once; nothing here spells a Controller's name.
  - `command`: the name of its command on the PATH.
  - `executable`: where `shutil.which` finds that command, or null.
  - `version`: the first line that command prints for `--version`, stripped, or
    null when the command is not found or does not answer. Asked with
    `harnesses.ask`, which gives it /dev/null for standard input and a timeout:
    `--version` and no other argument, ever. It is the version installed for the
    terminal, a fact to show and never compared (DISC-4). The version a task was
    done as is another fact, read from the Controller's own session file, and is
    in `/api/report` (`claude_usage`'s `controller_versions`, whose last entry is
    the version the task ended as).
  Nothing here counts Routemark's skills per Controller: that is `/api/skills`.
- `could_not_say`: as `attention`'s.

**`/api/skills`**, the skills in Routemark's home (CON-1's skills clauses, the
founder, 2026-10-07). Skills are kept once, in two folders (`skills`' own
docstring is the authority): `shipped/` is Routemark's copy of what the package
ships, and `own/` is what was made on this machine, by a Controller with the
user. Both are read by one reader, `skills.read_narrowly`, described under
"How a skill is read" below. What each key holds (the page only shows them):

- `now`: the time, as `attention`'s.
- `install`: `{command, whose}`, always: `routemark skills install`, the one
  command that copies the shipped skills into the home and offers the links,
  and whose it is (the Controller's), spelt here so the page never works out a
  command.
- `shipped`:
  - `copied`: whether the home holds a copy of the shipped skills at all, as a
    folder itself. False where `routemark skills install` was never run, and
    with no state home.
  - `taken_from`: the version that copy was taken from, read the narrow way
    `skills._recorded_version` reads it, or null when there is none it can
    vouch for, or no copy.
  - `stale`: exactly the entry `attention` gives under `skills` (the line and
    its command when the copy is another version's), or null.
  - `skills`: one entry for each skill in the home's `shipped/` (the copy a
    Controller reads, never the package's own folder), in name order:
    - `name`: its folder's name.
    - `description`: what its SKILL.md's frontmatter gives as `description`,
      as one line of plain words (`skills.description_of`): written on the
      key's line, continued on lines set in beneath it, folded or literal
      under a `>` or a `|`, or in quotes. Null when it gives none, or one that
      cannot be read plainly: never the mark or the quote. Null with a line in
      `could_not_say` when the SKILL.md is not UTF-8 text.
    - `files`: every regular file under its folder as `{name, bytes}`, `name`
      its path from that folder: SKILL.md first, then the rest in path order.
      A SKILL.md named in another case on a file system that does not tell
      the two apart is that one file, listed once. A hidden name is not
      listed (below). At most `skills.FILES_SHOWN` (40); the rest are counted
      in `could_not_say`.
    - `changed`: the newest modification time among ALL its files (those past the forty listed too), written as
      the other documents write a time. It is the file system's own date and
      nothing more: nothing here says who changed a skill, or why. Null, with
      a line in `could_not_say`, when that date cannot be written as a time.
    - `additions`: the names of the skills in `own/` that are additions to
      this one (their `adds_to`), in name order.
    - `links`: one entry for each Controller, in `skills.controllers()`'s
      order: `controller`, its name; `state`, one of `"linked"`, `"not
      linked"` and `"left alone"`, as `skills.plan()` lists it under
      `already`, `to_link` and `left_alone`; and `why`, the reason
      `skills.plan()` gives for one left alone, else null.
- `own`: `skills`, one entry for each skill in `own/`, in name order, with
  `name`, `description`, `files`, `changed` and `links` as above, and:
  - `adds_to`: the shipped skill it is an addition to, when its name is that
    skill's name with one of `skills.ADDENDUM`'s endings and that shipped
    skill is there; else null.
  - `not_linked_because`: `skills.plan()`'s own sentence when it has a shipped
    skill's exact name, and then `links` is an empty list; else null.
  - `check`: `{checked, failures}`, what `routemark skills check` finds for
    this one skill (`skills.check_texts`, the command's own rules): how many
    `routemark` command lines its `.md` files hold, and each thing wrong with
    one as `{file, line, text, why}`, `file` named from the skill's folder.
    Null, with a line in `could_not_say`, when it could not be checked: the
    command line itself could not be read, or not all of the skill was read
    (it holds a link or something else that was left out, it has more files
    than are listed, or one of its `.md` files is not text, is longer than is
    read, or came after the cap for one skill). A check is never given for a
    part of a skill, so "nothing wrong" is never said of what was not read.
    Hidden names are no part of a skill here: they do not make it null, and
    the check reads what is listed.
- `controllers`: one entry for each Controller, in `skills.controllers()`'s
  order: `name`; `dir`, where its links go, as `skills.plan()` says; and
  `linked`, `not_linked` and `left_alone`, how many of all the skills listed
  above stand each way there.
- `could_not_say`: as `attention`'s. Also here, each in its own line: a link
  that was not followed, by its name; a skill whose folder's name is not one
  the page can ask for (it is still listed); and what was counted, not listed:
  the files past the forty, and, in ONE line for a skill, how many hidden
  names in it were passed over.

`skills.plan()` is asked once for each request. It creates and writes nothing.

**`/api/skill/<where>/<name>`**, one skill's own text. `<where>` and `<name>`
are checked before the builder is reached (above), and the skill is one
`/api/skills` lists in that folder, found by the same reader, or the answer is
404. What each key holds:

- `where`, `name`: as asked for.
- `files`: the files the list gives for this skill, each as `{name, bytes,
  cut, lines}`: `bytes` the file's size; `lines` its text, redacted while it
  is whole (above), as a list of its lines, with no line-break character in
  any of them (a line ends at a line feed, a carriage return, or the two
  together) and a tab written as four spaces; `cut` true when the file is
  longer than `skills.FILE_CAP` (512 KB),
  and then the lines stop at the last whole line within it. At most
  `skills.SKILL_CAP` (2 MB) of one skill is read: the files after that are
  named in `could_not_say` and not read. A file that is not valid UTF-8 text,
  and one that could no longer be opened as a regular file, is named in
  `could_not_say` and left out.
- `could_not_say`: as above.

**How a skill is read.** A skill made on this machine is a folder a Controller
wrote, and its text is shown, so nothing in it can lead the reader elsewhere.
`skills/` in the home is opened as the directory itself; `shipped/` or `own/`
relative to it, the skill's folder relative to that, and each folder and file
inside the skill relative to the folder it is in. No step follows a link but
one: a link standing where any other would be (`skills/`, `shipped/`, a
skill's folder, its SKILL.md, a folder or a file inside it) is not followed
and is named in `could_not_say` by its name. The one that is followed is
`own/` itself (the founder, 2026-10-07: "that one link, the folder's own
location, and nothing below it"). Where the made-here folder is kept is the
user's own arrangement, a dotfiles repository say with a link left in its
place, and it is the link `routemark skills install` already follows, so the
skills behind it are in the user's Controllers and are shown here. It is
opened once, relative to the open `skills/`, as the directory it leads to; one
that leads to no folder is said in `could_not_say`, and nothing is said of one
that was followed. Only a regular file is read, each with a cap, and
at most `skills.DEEPEST` folders down and `skills.LOOKED_AT` names in one
skill are looked at; what is past either is said. A hidden name inside a skill
is not its text, and is not listed, walked into or read: a name that begins
with a dot (`.git`, `.venv`, `.DS_Store`), and a folder named `node_modules` or
`__pycache__` (`skills.KEPT_BY_A_TOOL`). How many were passed over is said
once for the skill. Nothing here follows a path a file names.

Never in any document: the Controller's own tokens or cost, anything of a
record's `cost` beyond what `report --json` already prints (the Controller's
estimate is in them as `controller_estimate`, a recorded fact the page shows in
no tile and beside no figure: the founder's 6b A, 2026-10-07, and 2 A, 2026-10-08), a
`readable` list or anything else that reads as a permission list, a cause
Routemark named.
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
import shlex
import shutil
import signal
import socketserver
import threading
import webbrowser
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import credentials, diagnose, discover, judge, merge, organisations, progress, report, runs, skills, state, stop, summary
from . import harnesses as adapters
from .errors import Problem

LOOPBACK = "127.0.0.1"
OPEN = "/open/"
PAGE = Path(__file__).resolve().parent / "page"  # the package's own, beside this module
PAGE_FILES = {"/": ("index.html", "text/html; charset=utf-8"),
              "/console.css": ("console.css", "text/css; charset=utf-8"),
              "/team": ("team.html", "text/html; charset=utf-8"),
              "/team.js": ("team.js", "text/javascript; charset=utf-8"),
              "/console.js": ("console.js", "text/javascript; charset=utf-8"),
              # The page's own two pictures (the founder's fingerpost), so nothing loads from the internet.
              "/logo.png": ("logo.png", "image/png"),
              "/favicon.png": ("favicon.png", "image/png")}
ONE_RUN = "/api/run/"  # followed by a run id: one run's task, `run_document.build`'s answer
ONE_SKILL = "/api/skill/"  # followed by `shipped` or `own`, a slash and a skill's name: its text (`one_skill`)
JSON = "application/json; charset=utf-8"
PLAIN = "text/plain; charset=utf-8"
SECURITY_HEADERS = (
    ("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
                                "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; "
                                "frame-ancestors 'none'"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Cache-Control", "no-store"),
    ("X-Frame-Options", "DENY"),
)
# What `/` is when the page has not been built into this copy of Routemark. It runs nothing.
PLACEHOLDER = (b"<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><title>Routemark console"
               b"</title></head>\n<body><p>The console's page is not built into this copy of Routemark. What it "
               b"would show is served as JSON at /api/attention, /api/runs, /api/report, /api/summary, /api/disk, "
               b"/api/machine and /api/skills, one run's at /api/run/ followed by its id, and one skill's "
               b"text at /api/skill/ followed by shipped or own, a slash and its name.</p>"
               b"</body></html>\n")
FINISHED_SHOWN = 100  # the most finished runs `attention` lists; the rest are counted
RECENT_SHOWN = 5      # the most recent failures per project it lists; the rest are counted
# A time to put a run with no readable time after every run that has one.
_NO_TIME = datetime.min.replace(tzinfo=timezone.utc)


# --- the documents ------------------------------------------------------------------


def _runs_document() -> dict:
    """`/api/runs`: `routemark runs --json`'s own document, built by the one function that builds it."""
    return runs.document()[0]


def _report_document(first=None, last=None) -> dict:
    """`/api/report`: `routemark report --json` for the whole machine, built by `report.report` itself, over
    the window its address names (`--from` and `--to`, MEAS-10), or the whole record with none."""
    return report.report(None, first=first, last=last)


# MEAS-10, CON-1: the one sentence a query on `/api/report` that is not a window is answered with. Fixed: it
# repeats nothing of what was sent.
WINDOW_NOT_READ = (b"These days could not be read: give from and to, each at most once, as a day written "
                   b"YYYY-MM-DD, the first not after the last.\n")


def _the_window_asked(query: str):
    """The two days `/api/report?from=YYYY-MM-DD&to=YYYY-MM-DD` names, either or both, as `report.window_of`
    makes them; (None, None) for no query; None for a query that is anything else: another key, a key given
    twice, a day that is not a day, or a first day after the last."""
    given: dict[str, str] = {}
    for part in query.split("&") if query else ():
        key, has, value = part.partition("=")
        if not has or key not in ("from", "to") or key in given:
            return None
        given[key] = value
    try:
        return report.window_of(given.get("from"), given.get("to"))
    except Problem:
        return None


def _summary_document() -> dict:
    """`/api/summary`: `routemark summary --json`'s own document (TEAM-1), built by `summary.document` itself.

    The whole machine's, never an organisation's: it reads the machine's id where the home has one and
    never makes it, so the console stays a read (the founder's 1 A of 2026-10-10)."""
    return summary.document()


def _disk_document() -> list:
    """`/api/disk`: `routemark disk --json`, built by `merge.disk` itself."""
    return merge.disk()


def _run_document(run_id: str) -> dict | None:
    """`/api/run/<id>`: one run's task, built by `run_document.build`, or None when there is none.

    Asked for only when a run's page is: the builder is its own module, and it
    never raises. `run_id` has been checked with `judge.RUN_ID` by the caller.
    """
    from . import run_document

    return run_document.build(run_id)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _asking(open_runs: dict[str, dict], said: list[str]) -> list[dict]:
    found = []
    for run_id, account in sorted(open_runs.items()):
        read = progress._the_questions(run_id, account)
        questions = read["questions"] or []
        unread = read.get("questions_unread") or {}
        if unread:
            # Parked row A7: what the folder holds past the questions Routemark reads is said, as `progress`
            # says it, never dropped. Counts only: nothing past the first `asks.SHOWN` is opened.
            said.append(progress.could_not_say(
                None, f"everything run {run_id}'s delegate asked: its ask folder also holds "
                      f"{unread.get('more', 0)} more numbered question(s), not read, and "
                      f"{unread.get('ignored', 0)} other name(s), which are not questions"))
        over = bool(account.get("ended"))
        for question in questions:
            if not isinstance(question, dict) or "answered_at" in question:
                continue
            number = question.get("number")
            found.append({
                "run": run_id, "project": account.get("project"), "harness": account.get("harness"),
                "number": number, "at": question.get("at"), "question": question.get("question"),
                # F37: an empty question file has no words, and is said as what it is, never as "".
                "empty": bool(question.get("empty")),
                "cut": bool(question.get("cut")), "run_ended": over,
                "command": (progress.carry_on_command(run_id, account.get("project")) if over
                            else progress.answer_command(run_id, shlex.quote(str(number)))),
                "whose": THE_CONTROLLERS,
            })
    return found


# The merge line, one spelling: `review`'s entries for a passed run carry it too (`runs.for_a_decision`).
# Every acceptance and clearing a merge still needs is spelt by ONE builder, `merge.the_words_of_a_merge`,
# through `runs.accept_words`: the review's findings, the checks that did not pass (unless the branch has
# moved), and on the user's own in-person command the clearing of each credential finding.
_accept_words = runs.accept_words
_merge_command = runs.merge_command

# Whose a command is, said on the entry so the page never works it out from the entry's shape.
IN_PERSON = runs.IN_PERSON
THE_CONTROLLERS = runs.THE_CONTROLLERS
# The one command that copies the shipped skills into the home and offers the links, spelt once.
INSTALL_SKILLS = "routemark skills install"


def _it_passed(account: dict, judgement: dict) -> bool:
    given = runs._its_review(account, judgement)
    return given is not None and given.get("verdict") in ("pass", "pass-with-findings")


# Where a run's branch is now: `runs`'s, which asks the same of a run it lists
# (`runs.the_credential_findings_in_force`), so there is one reading and not two.
_where_the_branch_is_now = runs.where_the_branch_is_now


def _where_the_branches_are(open_runs: dict[str, dict], said: list[str]) -> dict[str, dict | None]:
    """Where each judged run's branch is now, read ONCE for every list that needs it, by run id.

    `branch_moved` needs it for a run whose review passed,
    `credential_findings` for a run whose findings turn on it, and `review` for
    a run whose merge commands turn on it (`runs.its_commands_depend_on_the_branch`:
    those findings, or a check that did not pass, which a merge accepts unless
    the branch has moved). A run none of them needs is not read. None is a tip
    that could not be read, said once here.
    """
    return {run_id: _where_the_branch_is_now(run_id, account, said)
            for run_id, account, judgement in runs._judged(open_runs)
            if _it_passed(account, judgement) or runs.its_commands_depend_on_the_branch(judgement)}


def _credential_findings(open_runs: dict[str, dict], where: dict[str, dict | None]) -> list[dict]:
    """Every judged run, open, whose scan in force has findings: `runs.the_credential_findings_in_force`'s
    facts for it (which scan, whose command, and the command with every acceptance the merge needs besides),
    with the run, its project, when it was judged and the way out."""
    found = []
    for run_id, account, judgement in runs._judged(open_runs):
        holds = runs.the_credential_findings_in_force(run_id, account, judgement, where.get(run_id))
        if holds is not None:
            found.append({"run": run_id, "project": account.get("project"), "judged": judgement.get("judged"),
                          **holds, "abandon_command": runs.abandon_command(run_id)})
    return found


def _branch_moved(open_runs: dict[str, dict], where: dict[str, dict | None]) -> list[dict]:
    found = []
    for run_id, account, judgement in runs._judged(open_runs):
        if not _it_passed(account, judgement):
            continue
        now = where.get(run_id)
        if now is None:  # it could not be read, and that was said where it was read
            continue
        if now["now_at"] != judgement.get("start_commit"):
            found.append({"run": run_id, "project": account.get("project"), "branch": now["branch"],
                          "started_from": judgement.get("start_commit"), "now_at": now["now_at"],
                          "verdict": runs._its_review(account, judgement).get("verdict"),
                          # After a move the checks that count are the combined tree's: no --accept-check.
                          "command": _merge_command(run_id, _accept_words(account, judgement, moved=True)),
                          "whose": THE_CONTROLLERS})
    return found


def _skills() -> dict | None:
    line = skills.copy_is_stale()
    return {"said": line, "command": INSTALL_SKILLS, "whose": THE_CONTROLLERS} if line else None


# A finished run's facts, in the order one wins over another: (what it is called, the key it is kept under).
_ENDINGS = (("merged", "merge"), ("abandoned", "abandoned"), ("stopped", "stopped"), ("interrupted", "interrupted"),
            ("held", "held"))  # DELEG-11: held at its budget, a fact with a time like the others


def _how_it_finished(account: dict) -> tuple[str | None, object, object]:
    """(what, when, by whom) for the latest fact a run has of the ones that finish it, or three Nones."""
    for what, key in _ENDINGS:
        fact = account.get(key)
        if fact is not None:
            fact = fact if isinstance(fact, dict) else {}
            return what, fact.get("at"), fact.get("by") if what in ("stopped", "interrupted") else None
    if account.get("ended") is not None:
        return "ended", account.get("ended"), None
    return None, None, None


def _next(run_id: str, account: dict, what: str, carried_on_by: str | None) -> str | None:
    if carried_on_by is not None:
        return None
    if what in ("ended", "held") and not isinstance(account.get("judgement"), dict):
        return stop._next_after_a_run_that_is_over(run_id, account)
    if what in ("stopped", "interrupted"):
        # A run that did nothing has nothing to carry on: `stop` offers the change of course only beside
        # a run that did work, and keeps abandon alone for one that did none.
        if diagnose.did_work(account):
            return stop._a_change_of_course(run_id, account)
        return stop._next_after_a_run_that_is_over(run_id, account)
    return None


def _finished(delegated: dict[str, dict], records: dict[str, dict]) -> tuple[list[dict], int]:
    later: dict[str, str] = {}
    for run_id in sorted(delegated):
        after = delegated[run_id].get("after")
        # The newest attempt naming it that still holds the chain (`progress._holds_the_chain`, the rule the
        # waiting lists use: parked rows A3 and C1): one that gave its work back, or ended having done none,
        # carries nothing on, and the earlier run keeps its own next command. Run ids sort by when they began.
        if isinstance(after, str) and progress._holds_the_chain(run_id, delegated[run_id], judge):
            later[after] = run_id
    found = []
    for run_id, account in delegated.items():
        what, at, by = _how_it_finished(account)
        if what is None:
            continue
        how = report._failed_or_sent_back(account)
        failed, sent_back = how in report.FAILURES, how == "sent_back"
        attributed = account.get("attributed") if isinstance(account.get("attributed"), dict) else {}
        carried_on_by = later.get(run_id)
        found.append({
            "run": run_id, "project": account.get("project"),
            "controller": progress._who_started_it(run_id, account, records),
            "harness": account.get("harness"), "provider": account.get("provider"), "model": account.get("model"),
            "what": what, "at": at, "by": by,
            "exit_code": account.get("exit_code"), "did_work": diagnose.did_work(account), "failed": failed,
            "sent_back": sent_back, "whose": report._whose(account) if failed or sent_back else None,
            "why": attributed.get("why"), "attributed_by": attributed.get("by"),
            "carried_on_by": carried_on_by, "next": _next(run_id, account, what, carried_on_by),
        })
    found.sort(key=lambda entry: (progress._aware(entry["at"]) or _NO_TIME, entry["run"]), reverse=True)
    shown = found[:FINISHED_SHOWN]
    for entry in shown:
        # OBS-9: what its Controller was told through the wake, in `wake.told_said`'s sentences; null with no
        # wake record. Read for the entries shown only: one small file each, beside the run's record.
        entry["controller_told"] = runs._told(runs._the_wake_of(entry["run"]))
    return shown, max(0, len(found) - FINISHED_SHOWN)


def _failures_by_project(delegated: dict[str, dict]) -> list[dict]:
    order: list[str] = []
    for run_id in sorted(delegated):  # run ids sort by when they began: first seen, first listed, as the report
        project = delegated[run_id].get("project")
        if isinstance(project, str) and project and project not in order:
            order.append(project)
    rows = []
    for project in order:
        here = {run_id: account for run_id, account in delegated.items() if account.get("project") == project}
        counted = report._failures(here)
        failing = sorted(((progress._aware(account.get("ended")) or _NO_TIME, run_id)
                          for run_id, account in here.items()
                          if report._failed_or_sent_back(account) in report.FAILURES),
                         reverse=True)
        recent = []
        for _, run_id in failing[:RECENT_SHOWN]:
            attributed = here[run_id].get("attributed")
            recent.append({"run": run_id, "whose": report._whose(here[run_id]),
                           "why": attributed.get("why") if isinstance(attributed, dict) else None,
                           "at": here[run_id].get("ended")})
        rows.append({"project": project, "counted": counted["counted"],
                     "by_attribution": counted["by_attribution"], "recent": recent,
                     "recent_more": max(0, len(failing) - RECENT_SHOWN)})
    return rows


def _used() -> list[dict]:
    """DISC-2's memory, each entry cut to the five facts it is: nothing else a file holds is shown. The level
    (DELEG-4) is None where the combination was given none."""
    return [{fact: entry.get(fact) for fact in ("harness", "provider", "model", "effort", "last_used")}
            for entry in discover.used() if isinstance(entry, dict)]


def _sent_to_the_queues() -> list[dict]:
    """What this machine sends the queues of its connected organisations of its runs, and what it knows
    of the service having it (TEAM-15's third rule).

    One entry for each line of each connected organisation's `waiting` section as it stands: the
    organisation, the line's six facts as the organisation's document holds them, which is what the
    sender sends (`summary.waiting`, the section built alone: no usage figure is worked out for it),
    and `confirmed`: when the service acknowledged exactly that section, or None where it has not
    (`organisations.waiting_confirmed`: the receipts, never a request). Each fact is named here
    (`summary.WAITING_FACTS`) and nothing else is taken. The section is built once for each
    organisation, never once for a run, and for none where none is connected.
    """
    found = []
    for org in organisations.connected():
        lines = summary.waiting(org)
        confirmed = organisations.waiting_confirmed(org, lines)
        found += [{"organisation": org, **{fact: line.get(fact) for fact in summary.WAITING_FACTS},
                   "confirmed": confirmed} for line in lines if isinstance(line, dict)]
    return found


def _queues_show(sent: list[dict]) -> list[dict]:
    """What the queues of this machine's connected organisations show of its runs, as far as this machine
    knows: the lines of a section the service has confirmed as it stands, each with when (`confirmed`).

    A line the service has not confirmed is never here: the document it comes from "describes what is
    eligible to send at the time it is read; it is not an acknowledgement that the service has
    received it" (TEAM-1). Those are `_queues_unconfirmed`'s.
    """
    return [entry for entry in sent if entry["confirmed"] is not None]


def _queues_unconfirmed(sent: list[dict]) -> list[dict]:
    """The lines this machine sends an organisation's queue that the service has not confirmed as they
    stand: nothing sent yet, a send that failed, or a line new or changed since the last confirmed one.
    The organisation and the six facts, and nothing said of the queue."""
    return [{fact: value for fact, value in entry.items() if fact != "confirmed"}
            for entry in sent if entry["confirmed"] is None]


def _part(said: list[str], what: str, failed, work, *given):
    """One part of a document the console builds, or `failed` and a line saying it could not be worked out."""
    try:
        return work(*given)
    except Exception as error:  # noqa: BLE001 -- a part that fails never takes the rest down
        said.append(progress.could_not_say(error, what))
        return failed


def attention() -> dict:
    """`/api/attention`: what is waiting on the user, what finished, and whose the failures were. Reads only.

    Command output (Q-21): nothing here is written to a record, and it is built
    at read time from the records, the ask folders and git. The rules for each
    list are in the module docstring.
    """
    said: list[str] = []
    records = _part(said, "which runs Routemark has", {}, progress._records_that_read)
    delegated = {run_id: account for run_id, account in records.items() if "direct" not in account}
    open_runs = _part(said, "which runs are still open", {}, runs._open, delegated)
    finished, more = _part(said, "which runs have finished", ([], 0), _finished, delegated, records)
    where = _part(said, "where the branches judged results started from are now", {},
                  _where_the_branches_are, open_runs, said)
    sent = _part(said, "what the queues of the connected organisations show", [], _sent_to_the_queues)
    return {
        "now": _now(),
        "asking": _part(said, "what delegates are asking", [], _asking, open_runs, said),
        "credential_findings": _part(said, "which judged results have credential findings", [],
                                     _credential_findings, open_runs, where),
        "review": _part(said, "which judged results wait for a review", [], runs.for_a_decision, open_runs,
                        where, records),
        "branch_moved": _part(said, "which passed results' branches have moved", [], _branch_moved, open_runs, where),
        "skills": _part(said, "whether the skills copy is this version's", None, _skills),
        "finished": finished,
        "finished_more": more,
        "failures_by_project": _part(said, "the failures per project", [], _failures_by_project, delegated),
        "used": _part(said, "what this machine has used", None, _used),
        "queues_show": _queues_show(sent),
        "queues_unconfirmed": _queues_unconfirmed(sent),
        "could_not_say": said,
    }


def _version_installed(executable: str) -> str | None:
    """The first line a Controller's command prints for `--version`, or None when it does not answer.

    Asked through `harnesses.ask`, which gives the command /dev/null for standard
    input and a timeout: `--version` and no other argument, ever (CON-1). What
    comes back is the version installed for the terminal, a fact to show as it
    was said and never compared (DISC-4).
    """
    answer = adapters.ask([executable, "--version"])
    lines = answer.strip().splitlines() if answer else []
    return lines[0].strip() if lines else None


def _controllers(said: list[str]) -> list[dict]:
    """Each Controller `skills.controllers()` finds here, in its order, with the version installed for the terminal.

    `skills` says what a Controller is called, the name its own skill passes as
    `--controller` and its command's name: nothing here spells one.
    """
    found = []
    for who in skills.controllers():
        executable = shutil.which(who["command"])
        found.append({
            "name": who["name"], "recorded_as": who["recorded_as"], "command": who["command"],
            "executable": executable,
            "version": (None if executable is None else
                        _part(said, f"the version of {who['name']} installed for the terminal", None,
                              _version_installed, executable)),
        })
    return found


def machine() -> dict:
    """`/api/machine`: this machine as it answers now, its harnesses and its Controllers. Writes nothing.

    Command output (Q-21): nothing here is written to a record, and nothing is
    kept from one request to the next. It asks each harness what `routemark
    discover` asks and each Controller's command for `--version`, so it can take
    seconds. The rules for each key are in the module docstring.
    """
    said: list[str] = []
    return {
        "now": _now(),
        "discover": _part(said, "what `routemark discover` says of this machine", None, discover.report),
        "versions_ran": _part(said, "which versions the merged tasks on this machine ran", None,
                              report.versions_ran),
        "controllers": _part(said, "which Controllers are on this machine", [], _controllers, said),
        "could_not_say": said,
    }


# --- the skills (CON-1's skills clauses, the founder, 2026-10-07) ----------------------
#
# Both documents are built from `skills.read_narrowly`, the one reader for `shipped/` and `own/`
# alike: nothing below the home is reached through a link, but `own/` itself where the user keeps
# that folder as one, and what it left out is said here.

# The name of a skill the page can ask the text of: letters, digits, dot, dash and underscore, at
# most 80 of them, not starting with a dot. Anything else never reaches the builder.
A_SKILL_NAME = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,79}")
# How each of the two folders, and a skill in it, is called in a line of `could_not_say`.
_CALLED = {skills.SHIPPED: ("Routemark's copy of its shipped skills", "the shipped skill"),
           skills.OWN: ("the skills made on this machine", "the skill made here")}
_LINKED, _NOT_LINKED, _LEFT_ALONE = "linked", "not linked", "left alone"
_A_LINE_BREAK = re.compile(r"\r\n|\r|\n")


def _when(seconds: float) -> str:
    """A file system's own date, as the other documents write a time."""
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")


def _kept(where: str, said: list[str], only: str | None = None, read=lambda name: False) -> dict:
    """`skills.read_narrowly`'s answer for one of the two folders, with everything it left out said."""
    folder, a_skill = _CALLED[where]
    kept = skills.read_narrowly(where, only, read)
    if kept["why_not"]:
        said.append(progress.could_not_say(None, f"what is in {folder}: {kept['why_not']}"))
    for name, why in kept["left_out"]:
        said.append(progress.could_not_say(None, f"what `{name}` in {folder} holds: it {why}"))
    for skill in kept["skills"]:
        for name, why in skill["left_out"]:
            what = (f"everything in {a_skill} `{skill['name']}`" if name is None
                    else f"what `{name}` in {a_skill} `{skill['name']}` holds")
            said.append(progress.could_not_say(None, f"{what}: it {why}"))
        if skill["more"]:
            said.append(progress.could_not_say(
                None, f"every file of {a_skill} `{skill['name']}`: it has {skill['more']} more than the "
                      f"{skills.FILES_SHOWN} listed"))
        if skill["hidden"]:  # once for the skill, counted: never a line for each
            names = "1 hidden name in it was" if skill["hidden"] == 1 else f"{skill['hidden']} hidden names in it were"
            said.append(progress.could_not_say(None, f"every name in {a_skill} `{skill['name']}`: {names} not listed"))
    return kept


def _as_text(got: dict) -> str | None:
    """What was read of a file, as text: back to its last whole line when it was cut. None when it is not UTF-8."""
    data = got["data"]
    if got["cut"]:
        data = data[:max(data.rfind(b"\n"), data.rfind(b"\r")) + 1]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _lines(text: str) -> list[str]:
    """A file's text as its lines, with no line break in any of them, and a tab written as four spaces.

    The WHOLE text goes through the remover first, and only then is it cut.
    The door reads one string at a time, so it reads these a line at a time,
    and a value can stand on a later line than its name, and the body of a key
    block is lines that say nothing on their own. The form is
    `credentials.redact_said`, the one that reads a text with its line breaks
    as ONE text, as a harness's kept words are read: `credentials.redact`
    itself reads plain text a line at a time, and keeps `api_key:` with its
    value indented on the line beneath (Codex, 2026-10-07). What leaves the
    door is what `credentials.redact_said` leaves of the whole text, cut into
    lines.
    """
    lines = _A_LINE_BREAK.split(credentials.redact_said(text))
    if lines[-1] == "":
        lines.pop()  # the file's own last line break ends its last line; it does not begin another
    return [line.replace("\t", "    ") for line in lines]


def _text_of(skill: dict, name: str) -> str | None:
    """A file `read_narrowly` was asked to read, as text, when ALL of it was read. None otherwise."""
    got = skill["read"].get(name)
    return None if got is None or got["cut"] else _as_text(got)


def _what_it_is(where: str, skill: dict, said: list[str]) -> dict:
    """What a shipped skill and one made here both say of themselves: name, description, files, changed."""
    a_skill, name = _CALLED[where][1], skill["name"]
    got = skill["read"].get(skills.SKILL_FILE)
    text = None if got is None else _as_text(got)
    if text is None:
        said.append(progress.could_not_say(
            None, f"what {a_skill} `{name}` says it is for: its {skills.SKILL_FILE} could not be read as text"))
    if not A_SKILL_NAME.fullmatch(name):
        said.append(progress.could_not_say(
            None, f"how to show the text of {a_skill} `{name}` on this page: the page asks for a skill by "
                  "a name of letters, digits, dots, dashes and underscores, at most 80 of them, that does "
                  "not start with a dot"))
    return {"name": name, "description": None if text is None else skills.description_of(text),
            "files": [{"name": one["name"], "bytes": one["bytes"]} for one in skill["files"]],
            # A date is whatever the file system holds, and one far enough out cannot be written as a time.
            "changed": _part(said, f"when {a_skill} `{name}` was last changed", None,
                             lambda: _when(skill["newest"]))}


def _check(skill: dict, tree: dict | None, said: list[str]) -> dict | None:
    """What `routemark skills check` finds for one skill made here, or None, said, when not all of it was read.

    The command reads every `.md` under the folder through whatever links are
    there. This is handed the texts `read_narrowly` read instead, so it follows
    none; and it answers only when that was the whole skill, every `.md` of it
    to its end, so that "nothing is wrong" is never said of a part.
    """
    if tree is None:  # the command line could not be read, which was said once
        return None
    texts = {name: _text_of(skill, name) for name in (one["name"] for one in skill["files"]) if name.endswith(".md")}
    if skill["left_out"] or skill["more"] or None in texts.values():
        said.append(progress.could_not_say(
            None, f"what `routemark skills check` finds in {_CALLED[skills.OWN][1]} `{skill['name']}`: "
                  "not all of it was read"))
        return None
    return skills.check_texts(skill["name"], texts, tree)


def _adds_to(name: str, shipped: set[str]) -> str | None:
    """The shipped skill a skill made here is an addition to: its name with one of `skills.ADDENDUM`'s endings."""
    for ending in skills.ADDENDUM:
        if name.endswith(ending) and name[:-len(ending)] in shipped:
            return name[:-len(ending)]
    return None


def _how_they_stand(plan: dict | None) -> dict:
    """How each skill stands in each Controller, off `skills.plan()`: (controller, folder, name) -> (state, why)."""
    stand = {}
    if plan is not None:
        for state_there, entries in ((_NOT_LINKED, plan["to_link"]), (_LINKED, plan["already"]),
                                     (_LEFT_ALONE, plan["left_alone"])):
            for entry in entries:
                stand[(entry["controller"], entry["where"], entry["name"])] = (state_there, entry.get("why"))
    return stand


def _links(plan: dict | None, stand: dict, where: str, name: str) -> list[dict]:
    found = []
    for who in plan["controllers"] if plan is not None else []:
        state_there, why = stand.get((who["name"], where, name), (_NOT_LINKED, None))
        found.append({"controller": who["name"], "state": state_there, "why": why})
    return found


def _nothing_kept() -> dict:
    return {"there": False, "why_not": None, "left_out": [], "skills": []}


def _taken_from() -> str | None:
    return skills._recorded_version(skills.skills_dir() / skills.SHIPPED_VERSION) or None


def the_skills() -> dict:
    """`/api/skills`: the skills in Routemark's home, shipped and made here, and how each stands. Writes nothing.

    Command output (Q-21): nothing here is written to a record, nothing is kept
    from one request to the next, and neither the state home nor a Controller's
    skills folder is ever made. `skills.plan()` is asked once. The rules for
    each key are in the module docstring.
    """
    said: list[str] = []
    plan = _part(said, "which Controllers each skill is linked into", None, skills.plan)
    stand = _how_they_stand(plan)
    shadowed = {entry["name"]: entry["why"] for entry in plan["shadowed"]} if plan is not None else {}
    shipped = _part(said, f"what is in {_CALLED[skills.SHIPPED][0]}", _nothing_kept(), _kept,
                    skills.SHIPPED, said, None, lambda name: name == skills.SKILL_FILE)
    own = _part(said, f"what is in {_CALLED[skills.OWN][0]}", _nothing_kept(), _kept,
                skills.OWN, said, None, lambda name: name.endswith(".md"))
    names = {skill["name"] for skill in shipped["skills"]}
    adds_to = {skill["name"]: _adds_to(skill["name"], names) for skill in own["skills"]}
    tree = (_part(said, "what `routemark skills check` finds in the skills made here", None, skills.the_command_line)
            if own["skills"] else None)
    theirs = [{**_what_it_is(skills.SHIPPED, skill, said),
               "additions": sorted(name for name, base in adds_to.items() if base == skill["name"]),
               "links": _links(plan, stand, skills.SHIPPED, skill["name"])} for skill in shipped["skills"]]
    mine = []
    for skill in own["skills"]:
        name, facts = skill["name"], _what_it_is(skills.OWN, skill, said)
        mine.append({
            "name": name, "description": facts["description"], "adds_to": adds_to[name],
            "not_linked_because": shadowed.get(name), "files": facts["files"], "changed": facts["changed"],
            "links": [] if name in shadowed else _links(plan, stand, skills.OWN, name),
            "check": _part(said, f"what `routemark skills check` finds in {_CALLED[skills.OWN][1]} `{name}`", None,
                           _check, skill, tree, said)})
    every = [link for entry in theirs + mine for link in entry["links"]]
    return {
        "now": _now(),
        "install": {"command": INSTALL_SKILLS, "whose": THE_CONTROLLERS},
        "shipped": {
            "copied": shipped["there"],
            "taken_from": (_part(said, "which version the copy of the shipped skills was taken from", None,
                                 _taken_from) if shipped["there"] else None),
            "stale": _part(said, "whether the skills copy is this version's", None, _skills),
            "skills": theirs},
        "own": {"skills": mine},
        "controllers": [{"name": who["name"], "dir": who["dir"],
                         **{key: sum(1 for link in every if link["controller"] == who["name"]
                                     and link["state"] == state_there)
                            for key, state_there in (("linked", _LINKED), ("not_linked", _NOT_LINKED),
                                                     ("left_alone", _LEFT_ALONE))}}
                        for who in (plan["controllers"] if plan is not None else [])],
        "could_not_say": said,
    }


def one_skill(where: str, name: str) -> dict | None:
    """`/api/skill/<where>/<name>`: one skill's own text, each file as its lines. None when there is no such skill.

    `where` is `skills.SHIPPED` or `skills.OWN` and `name` fits `A_SKILL_NAME`:
    the caller checked both. The skill is one the list gives in that folder, by
    the same reader, or the answer is None. Command output (Q-21); writes
    nothing. The rules for each key are in the module docstring.
    """
    said: list[str] = []
    kept = _kept(where, said, name, lambda called: True)
    if not kept["skills"]:
        return None
    (skill,) = kept["skills"]
    a_skill, files = _CALLED[where][1], []
    for called in (one["name"] for one in skill["files"]):
        what = f"what `{called}` in {a_skill} `{name}` says"
        if called in skill["unread"]:
            said.append(progress.could_not_say(
                None, f"{what}: at most {skills.SKILL_CAP // (1024 * 1024)} MB of one skill is sent, and the "
                      "files before it came to that"))
            continue
        got = skill["read"].get(called)
        text = None if got is None else _as_text(got)
        if got is None:
            said.append(progress.could_not_say(None, f"{what}: it could not be opened as a file"))
        elif text is None:
            said.append(progress.could_not_say(None, f"{what}: it is not UTF-8 text"))
        else:
            files.append({"name": called, "bytes": got["bytes"], "cut": got["cut"], "lines": _lines(text)})
    return {"where": where, "name": name, "files": files, "could_not_say": said}


DOCUMENTS = {"/api/runs": _runs_document, "/api/report": _report_document, "/api/summary": _summary_document,
             "/api/disk": _disk_document, "/api/attention": attention, "/api/machine": machine,
             "/api/skills": the_skills}


def _visible(value):
    """The same structure with every string, keys included, made fit to show as text (`progress._as_data`)."""
    if isinstance(value, str):
        return progress._as_data(value, None)
    if isinstance(value, dict):
        return {_visible(key): _visible(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [_visible(inner) for inner in value]
    return value


def out(document) -> bytes:
    """The one door every JSON document leaves by: redacted whole, then every control character made visible."""
    document = credentials.redact_all(document)
    return json.dumps(_visible(document)).encode("utf-8")


# --- the server ---------------------------------------------------------------------


def _the_page(where: Path | None = None) -> dict[str, tuple[bytes, str]]:
    """The page's files, read once, by address. `/` is the placeholder when the page is not built."""
    where = PAGE if where is None else where
    page = {}
    for address, (name, kind) in PAGE_FILES.items():
        try:
            page[address] = ((where / name).read_bytes(), kind)
        except OSError:
            continue  # not built into this copy: the address is simply not there
    page.setdefault("/", (PLACEHOLDER, PAGE_FILES["/"][1]))
    return page


# F9: a value stdlib `webbrowser`'s own registry (its `get()`) treats as a
# command line because it holds `%s`: shlex-split into ["open", "-a",
# "Safari", "%s"] and run as `open -a Safari <address>`, which opens Safari
# specifically rather than this machine's default browser (verified against
# the real module, in-process, never by opening one: `test_console.py`). A
# bare `safari` is not a command `webbrowser` (or a shell) can run at all.
BROWSER_FOR_SAFARI = "open -a Safari %s"

_REFUSED_HOST = b"Refused: this console answers only at the address `routemark console` printed.\n"
_REFUSED_SECRET = (b"Refused: open the console from the one-time address `routemark console` printed, in the "
                   b"browser that address was handed to.\n")
_REFUSED_AGAIN = (
    b"Refused: a one-time address works once, and this one has been used. If that was not you, "
    b"end the console (Ctrl-C in its terminal) and start it again. It can also be that this "
    b"machine's DEFAULT browser took it while you read Routemark in a different browser: set the "
    b"BROWSER environment variable to choose which one before running `routemark console` again, "
    b'for example `BROWSER="' + BROWSER_FOR_SAFARI.encode() + b'"` for Safari, or run '
    b"`routemark console --no-open` and paste its address into the browser you want.\n"
)
NOT_FOUND = b"Not found.\n"
_ONLY_GET = b"Refused: this address answers GET only.\n"


class _Server(ThreadingHTTPServer):
    daemon_threads = True  # a request still being answered never keeps the console from ending
    # A page load asks for about ten addresses at once (five files, five documents). The standard library's
    # backlog of 5 reset the rest while the console was busy (parked row A4).
    request_queue_size = 64

    def server_bind(self):
        # The base class asks the resolver for this address's name, which can hang; the name is not needed.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        pass  # nothing is printed per request; a connection that fails is the browser's to retry


class Console:
    """One running console: its server, its one-time address and its session secret, in memory only."""

    def __init__(self, page: dict[str, tuple[bytes, str]]):
        self.page = page
        self._token = secrets.token_urlsafe(32)
        self._secret = secrets.token_urlsafe(32)
        self._spent = False
        self._csrf = secrets.token_urlsafe(32)
        self._checked_key = None
        self._retry_stop = threading.Event()
        self._lock = threading.Lock()
        try:
            self._server = _Server((LOOPBACK, 0), _handler_for(self))
        except OSError as error:
            raise Problem(f"Routemark could not open a port on {LOOPBACK} for the console "
                          f"({type(error).__name__}).",
                          "Run `routemark console` again.") from None
        self.bound = self._server.server_address
        self.port = self.bound[1]
        self.address = f"http://{LOOPBACK}:{self.port}/"
        self.one_time = f"http://{LOOPBACK}:{self.port}{OPEN}{self._token}"
        self._cookie = f"routemark_console_{self.port}"
        self._thread = threading.Thread(target=self._server.serve_forever, name="routemark-console", daemon=True)
        self._thread.start()
        self._retry_thread = threading.Thread(target=self._retry, name="routemark-team-retry", daemon=True)
        self._retry_thread.start()

    def _retry(self):
        while not self._retry_stop.is_set():
            organisations.trigger()
            self._retry_stop.wait(organisations.RETRY_SECONDS)

    def stop(self) -> None:
        self._retry_stop.set()
        self._retry_thread.join(timeout=60)
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=60)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stop()

    def _host_is_ours(self, asked) -> bool:
        hosts = asked.headers.get_all("Host") or []
        return len(hosts) == 1 and hosts[0] == f"{LOOPBACK}:{self.port}"

    def _has_the_secret(self, asked) -> bool:
        wanted = self._secret.encode()
        for header in asked.headers.get_all("Cookie") or []:
            for part in header.split(";"):
                name, _, value = part.strip().partition("=")
                if name == self._cookie and hmac.compare_digest(value.strip().encode("utf-8", "replace"), wanted):
                    return True
        return False

    def _let_in(self, asked, given: str) -> None:
        with self._lock:
            opened = not self._spent and hmac.compare_digest(given.encode("utf-8", "replace"), self._token.encode())
            if opened:
                self._spent = True
        if not opened:
            return asked.answer(403, PLAIN, _REFUSED_AGAIN)
        asked.answer(303, PLAIN, b"See /.\n", (
            ("Location", "/"),
            ("Set-Cookie", f"{self._cookie}={self._secret}; HttpOnly; SameSite=Strict; Path=/")))

    def _get(self, asked) -> None:
        if not self._host_is_ours(asked):
            return asked.answer(403, PLAIN, _REFUSED_HOST)
        path = asked.path.split("?", 1)[0]
        if path.startswith(OPEN):
            return self._let_in(asked, path[len(OPEN):])
        if not self._has_the_secret(asked):
            return asked.answer(403, PLAIN, _REFUSED_SECRET)
        if path in self.page:
            body, kind = self.page[path]
            return asked.answer(200, kind, body)
        builder = DOCUMENTS.get(path)
        if path == "/api/report":
            # The one document that reads its query (MEAS-10, CON-1): a window, or a 400 that names nothing.
            window = _the_window_asked(asked.path.partition("?")[2])
            if window is None:
                return asked.answer(400, PLAIN, WINDOW_NOT_READ)
            builder = lambda: _report_document(*window)  # noqa: E731
        if path == "/api/organisations":
            builder = lambda: {"csrf": self._csrf, "create": organisations.CREATE_ORGANISATION,
                               "organisations": [organisations.delivery(org) for org in organisations.connected()]}
        if builder is None and path.startswith(ONE_RUN):
            run_id = path[len(ONE_RUN):]
            if judge.RUN_ID.fullmatch(run_id):  # anything else is not a run: never handed to the builder
                builder = lambda: _run_document(run_id)  # noqa: E731
        if builder is None and path.startswith(ONE_SKILL):
            where, _, name = path[len(ONE_SKILL):].partition("/")
            # One of the two folders, and a name of the narrow shape: anything else never reaches the builder.
            if where in (skills.SHIPPED, skills.OWN) and A_SKILL_NAME.fullmatch(name):
                builder = lambda: one_skill(where, name)  # noqa: E731
        if builder is None:
            return asked.answer(404, PLAIN, NOT_FOUND)
        try:
            document = builder()
            body = None if document is None else out(document)
        except Exception as error:  # noqa: BLE001 -- said as its kind only, never its words
            return asked.answer(500, PLAIN, f"Routemark could not read this just now ({type(error).__name__}). "
                                            "The page asks again.\n".encode())
        if body is None:  # a run id with no run behind it, or a name with no skill: an ordinary 404, never a Problem
            return asked.answer(404, PLAIN, NOT_FOUND)
        asked.answer(200, JSON, body)


    def _post(self, asked):
        if asked.path not in ("/api/organisation/connect", "/api/organisation/remove"):
            return asked.answer(405, PLAIN, _ONLY_GET, (("Allow", "GET"),))
        if not self._host_is_ours(asked) or not self._has_the_secret(asked):
            return asked.answer(403, PLAIN, _REFUSED_SECRET)
        # Same-origin JSON with a per-console CSRF secret, not merely the cookie.
        if (asked.headers.get_all("Origin") != [self.address.rstrip("/")]
                or asked.headers.get_all("X-Routemark-CSRF") != [self._csrf]
                or asked.headers.get_all("Content-Type") != ["application/json"]
                or asked.headers.get_all("Transfer-Encoding")):
            return asked.answer(403, PLAIN, _REFUSED_SECRET)
        lengths = asked.headers.get_all("Content-Length") or []
        if len(lengths) != 1 or not lengths[0].isdigit() or not 0 < int(lengths[0]) <= 16384:
            return asked.answer(400, PLAIN, b"Bad request.\n")
        try:
            value = json.loads(asked.rfile.read(int(lengths[0])))
            if not isinstance(value, dict):
                raise ValueError
            if asked.path == "/api/organisation/remove":
                if set(value) != {"organisation"}:
                    raise ValueError
                organisations.remove(value["organisation"])
                return asked.answer(200, JSON, out({"removed": True}))
            if value.get("action") == "check" and set(value) == {"action", "key"}:
                # A second check invalidates the first even if it fails. No task sending.
                with self._lock:
                    self._checked_key = None
                checked = organisations.check_key(value["key"])
                ticket = secrets.token_urlsafe(32)
                preview = summary.document(checked["organisation"])
                offered = organisations.claim_offer(checked["organisation"], preview)
                earlier = len(offered)
                with self._lock:
                    self._checked_key = (ticket, value["key"], checked,
                                         offered)
                return asked.answer(200, JSON, out({"ticket": ticket, **checked,
                                                   "earlier": earlier, "preview": preview}))
            if value.get("action") == "connect" and set(value) == {"action", "ticket", "machine_label", "claim"}:
                with self._lock:
                    staged = self._checked_key
                    if staged is None or not isinstance(value["ticket"], str) or not hmac.compare_digest(value["ticket"], staged[0]):
                        raise ValueError
                    self._checked_key = None
                try:
                    organisations.connect(staged[1], staged[2], value["machine_label"], value["claim"], offered=staged[3])
                except Exception:
                    with self._lock:
                        if self._checked_key is None:
                            self._checked_key = staged
                    raise
                return asked.answer(200, JSON, out({"connected": True}))
            raise ValueError
        except Exception:
            # No pasted key, response body or OS path can reach an error document.
            return asked.answer(400, JSON, out({"ok": False}))


def _handler_for(console: Console) -> type[BaseHTTPRequestHandler]:
    class _Asked(BaseHTTPRequestHandler):
        server_version = "routemark-console"
        sys_version = ""
        # A request line with no version is answered as HTTP/1.0, never as HTTP/0.9, which has no
        # headers: every answer carries the security headers, the server's own refusals included.
        default_request_version = "HTTP/1.0"
        timeout = 60  # a connection that says nothing does not hold a thread for ever

        def do_GET(self):
            console._get(self)

        def do_POST(self):
            console._post(self)

        def __getattr__(self, name):
            if name.startswith("do_"):  # every other method, named or not: nothing here but reading
                return self._only_get
            raise AttributeError(name)

        def _only_get(self):
            self.answer(405, PLAIN, _ONLY_GET, (("Allow", "GET"),))

        def answer(self, status, kind, body: bytes, extra=()):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            for name, value in extra:
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def end_headers(self):
            for name, value in SECURITY_HEADERS:
                self.send_header(name, value)
            super().end_headers()

        def send_error(self, code, message=None, explain=None):
            # The server's own answer to a request it could not read: plain, short, and naming nothing.
            self.close_connection = True
            try:
                words = HTTPStatus(code).phrase
            except ValueError:
                words = "Refused"
            self.answer(code, PLAIN, f"{words}.\n".encode())

        def log_message(self, format, *args):
            pass  # nothing is logged: the one-time address would be

    return _Asked


def start(page: dict[str, tuple[bytes, str]] | None = None) -> Console:
    """Serve on loopback until `stop()`; retry connected organisations every 30 seconds."""
    return Console(_the_page() if page is None else page)


def _said(serving: Console, opened: bool | None) -> list[str]:
    # `webbrowser.open` returning True means only that ITS HANDLER RAN, never
    # that a browser showed the page (F9): `BROWSER=true` makes it return True
    # with nothing opened, and the handler can as easily hand the address to
    # this machine's DEFAULT browser -- which then refuses it as spent -- as
    # to the one the user reads Routemark in. Say what is true either way.
    # `opened` None: `--no-open`, so no browser was asked (F9, the founder's yes, 2026-09-25).
    if opened is None:
        sent = "Paste its one-time address into the browser you want; it works once:"
    elif opened:
        sent = ("The one-time address was handed to your browser (the BROWSER environment variable "
                "when it is set), and works once:")
    else:
        sent = "No browser could be opened from here. Open its one-time address yourself; it works once:"
    return [f"Routemark's console is at {serving.address}",
            f"{sent} {serving.one_time}",
            "It reads Routemark's records and keeps its own index of closed tasks beside them. Organisation "
            "connections can be added or removed in the console. "
            "When you open This machine it also asks your "
            "harnesses and Controllers what they are. Ctrl-C here, or closing this terminal, ends it."]


def serve(say=print, browse=webbrowser.open, open_browser: bool = True) -> int:
    """`routemark console`: serve until told to end, then 0. Nothing else ends it.

    `open_browser=False` (`--no-open`) hands the address to no browser: it is
    printed, for the user to paste into the one they want (F9).

    The state home is asked for first, the way every reader asks (INST-2's own
    refusal, when it holds something that is not Routemark's), and never made.
    """
    state.existing_home()
    ended = threading.Event()
    kept = {}
    try:
        for which in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            kept[which] = signal.signal(which, lambda number, frame: ended.set())
        with start() as serving:
            opened = None
            if open_browser:
                try:
                    opened = bool(browse(serving.one_time))
                except Exception:  # noqa: BLE001 -- no browser is a line, not a failure
                    opened = False
            for line in _said(serving, opened):
                say(line)
            while not ended.wait(0.5):
                pass
    finally:
        for which, handler in kept.items():
            signal.signal(which, handler)
    return 0
