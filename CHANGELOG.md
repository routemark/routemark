# Changelog

What changed in each version of Routemark, newest first, in the words of someone
using it. Dates are the day the version reached PyPI (UTC). Every version before
`0.1.0` was a pre-release of it: an alpha (`a`) or a beta (`b`).

## 0.1.7 (2026-12-17)

- **Codex's own cost of delegating counts the commands it runs through a saved helper.** Recent versions of Codex
  save a small function and run their commands through it, and Routemark did not read those, so the figure could come
  out far too low. It now reads a command that is written out in plain text. Where it cannot find the command that
  started one of a task's attempts, it gives no figure for that task and says why. A figure kept before this stays as
  it was.
- **What you ask for is one task, however your Controller carries it out.** The skills now leave it to the Controller
  to delegate the work whole or in parts, side by side or one after another, and to report back once on the whole.
- **When reviews keep failing a task, your Controller decides how to finish it and tells you.** It can send the work
  back, carry it on with a different delegate, or finish it itself. The skills now say how to do that last one inside
  Routemark, so the result still merges under the same run.
- **A long break no longer counts as a cost of delegating.** When you come back after your Controller's cache has run
  out, it reads the whole session again, whoever was doing the work. If nobody was working when the cache ran out,
  `routemark report` and the console now leave that out, for delegated tasks and for your Controller's own direct work,
  and say how much it was on a line of its own. If a delegate was still working, it stays in the cost. A Codex session
  does not say how long its cache lasts, so nothing is left out there. A figure kept before this stays as it was.
- **The starting advice was checked again on 2026-12-17.** The Flutter team's benchmark now has results, so the advice
  says what they show for Flutter and Dart; until now it said there were none. The findings from the other five public
  sources are unchanged, and the counts from both machines are four tasks higher. Run `routemark skills install` after
  upgrading: this version also changes what the skills tell your Controller.

## 0.1.6 (2026-12-14)

- **See what needs your attention first.** Open `routemark console` to see questions and decisions,
  work in progress and the results of delegation. Open a project or run for its details.
- **Check how this machine is set up.** The Delegates, Controllers and Skills pages show a summary
  first. Open an item to see its record and setup details.
- **Use the same controls in light and dark themes.** Date filters, menus and navigation are easier
  to use with a keyboard and on smaller screens.
- **The starting advice was checked again on 2026-12-14.** The counts from both machines and the
  findings from all six public sources are unchanged. Run `routemark skills install` after upgrading
  if you want the new dates in your installed copy.

## 0.1.5 (2026-12-13)

Nothing in how Routemark behaves has changed since `0.1.4`: no command, and no skill's instructions.

- **The package's page on PyPI says what Routemark is in one line, and links to the documentation and to where
  problems are reported.** The line now reads: "A command-line tool and skills for Claude Code and Codex: hand
  coding work to a lower-cost coding agent on your machine, review it, and merge only what passed."
- **The record in the starting advice was read again for this release.** Every count in `RECOMMENDATIONS.md` is
  what it was on 2026-12-10, and each public source it cites was read again on 2026-12-13 with no finding
  changed. Only its dates moved. Run `routemark skills install` after upgrading if you want your installed copy
  to carry them.

## 0.1.4 (2026-12-10)

- **`routemark discover --project` says which version of each harness the last merged task on the project ran
  with, beside the one installed now.** A harness's line reads, for example, "pi 1.7.0 (the last merged task on
  this project ran 1.4.0) at ...". On a project that runs its delegates in an image, the second version is the
  image's, as the last run there read it. The two are said side by side and never compared: whether a newer
  version is out is yours to look up. Where there is no second version to say, the line is as before. Plain
  `routemark discover` and `--json` are unchanged.
- **The combination `delegate` takes on a project now comes with its own record there.** After the line naming
  it, `routemark discover --project` says that combination's counts on the project (tasks, merged, abandoned, set
  aside, attempts, failed, sent back), or that it has none there yet. Which combination is taken is unchanged.
- **The console's Delegates cards show the version the last merged task on this machine ran with,** beside the
  version installed now.
- **The starting advice your Controller reads now rests on a real record, not on public score tables.**
  `RECOMMENDATIONS.md` holds the record of real delegated work on the two Macs Routemark's maintainer uses, with
  the counts each line rests on (tasks, merged), read again and dated at each release; it compares no
  line with another and says what it cannot show. The tables that ranked named models on public benchmarks are
  gone. What is known about a kind of work (Java, Swift, Flutter, long-horizon work) stays, each finding with its
  source and the day it was last checked. Where a model stands today is your Controller's to look up when you
  ask, and its skills now say so. Run `routemark skills install` after upgrading to get the new words.

## 0.1.3 (2026-12-09)

- **`routemark report` and the console can count the tasks of chosen days.** `routemark report --from
  2026-11-01 --to 2026-11-30` counts only the tasks that closed in those days, each placed whole, with every
  attempt it had, by the day it closed on this machine's own clock; either day can be left out. The console
  offers this month, this quarter, the year to date, the last 30, 60 or 90 days, or days you choose, says the
  days beside every figure, and keeps the choice in the page's address. With no days given, both show the
  whole record, as before. `routemark discover` and what a machine sends to an organisation are unchanged.
- **Your Controller now tells you whether a task is worth delegating before it writes the task, on a measured
  line.** The skill's old rule compared the Controller's estimate with its own cost of delegating, and sent out
  small tasks that cost more delegated. It now says what eight paired tasks measured in December 2026: above
  about 200,000 tokens, delegate; under about 125,000, the Controller's own subagent; between, a toss-up on
  tokens, and it asks you. Figures vary with your project, your technology and the kind of task, and your word
  still decides either way. Run `routemark skills install` after upgrading to get the new words.
- **The effort level is asked with the model.** `--effort` has been on `delegate` and `try` since the Pi round;
  the skill a Controller reads each session now names it.

## 0.1.2 (2026-12-04)

Two things Routemark now catches, and pages put right after two installs on a machine with nothing on it.

- **A project with a git submodule is refused before a delegate starts.** A delegate's private copy records
  files only, so merging its result took the submodule's entry out of your branch, and no printed line named it.
  `routemark delegate` now stops first and names the path, for example: "this project's commit holds a submodule
  at vendor/library, and a delegate's private copy records files only, so merging its result would take the
  submodule out of your branch. Nothing was started." `routemark merge` stops the same way when the branch it
  would merge onto holds one. Such a task is your Controller's to do directly.
- **A check that changes a file it is checking is said.** A check that rewrote a tracked file (a formatter run
  as a check, say) left later checks running on the changed file and the review reading it, while what merged
  was the tree that was judged. `routemark judge` now says which check changed which files and writes the
  checks' folder out again from the judged tree, and `routemark merge` says it again. Nothing is stopped: what
  merges was always the judged tree.
- **The pages say what the credential scan does, and no more.** They said no credential's value is ever
  printed. They now say: a credential the scan finds, brought in by the delegate, stops the merge; Routemark
  takes a credential's value out of what it prints wherever its rules know it; the rules know a credential by
  its shape or its name and can miss one, so the fence for what a delegate can reach is containment, not the
  scan. The charter carries the same note.
- **A Claude subscription's token is no longer described as a way to pay for a sandboxed delegate.** Seven
  sentences on the docs page and in the skills said it; they are gone. What Routemark does is unchanged,
  including the line it prints at a run's start when such a variable is set.
- **Waiving a review and clearing a credential finding: the pages say what is checked.** Both are refused when
  the command is not run at a terminal. Routemark cannot tell a person at a terminal from a tool that drives
  one, so the rest is an instruction to the Controller. The check is unchanged.
- **A first task on the landing page.** After the setup request there is a second one to paste: a small task
  with a test command, asked for with its check before the run and `routemark report` after it. The README's
  one example is named as a check that everything is connected. The examples name Pi, which runs on open and
  sandboxed projects; the quickstart's by-hand path names Pi too, with the output of a real run.
- **The install says what it will ask.** The README says to answer `y` when `routemark skills install` asks;
  the request asks before `uv` is installed; the page says Claude Code may ask to read outside the folder.
- **One table for the launcher**, on the docs page: what a delegate's question and a long run do with the
  launcher, without it, and on Linux and WSL2. The landing page no longer says a question is always answered
  while the delegate waits.
- **Removal and upgrade.** The quickstart's removal starts with `routemark launcher remove` and says what
  Routemark does not remove, and it gives an upgrade command. `routemark skills remove` no longer says, of a
  folder in your Controller's skills directory that is not Routemark's, that nothing was linked in its place:
  it says the folder was left as it is.

## 0.1.1 (2026-12-03)

A short README, and one line put right for a machine just connected to an organisation. Nothing else in how
Routemark behaves has changed since `0.1.0`.

- **The README is short.** It is now the pitch, what you get, two commands to install and one thing to say, and
  three limits to know before you rely on it. Everything else is on routemark.ai, and each link names the section
  of the docs page that has it. This is the page PyPI shows. Three facts only the README said are now where
  their subject is: the two keys Routemark's proxy keeps outside a container (the docs page, on the image), what
  `routemark disk` says for an image project (the docs page, on the files), and what pipx needs (the quickstart).
- **A machine just connected to an organisation says the team service has not been asked yet.** A machine
  that has sent nothing yet has no id to ask with, so no request for an organisation's lines is made. `routemark
  delegate`, `routemark discover --project` and `routemark skills install` used to give the reason as "the
  service's answer was not lines this Routemark reads", though nothing had been asked. They now say, with your
  organisation's name where Northwind stands: "No lines from Northwind yet: nothing has been fetched from the
  team service on this machine; it has not been asked, because this machine has sent Northwind nothing yet. It
  asks from its first send on." Every other case reads as before.
- **The README and the site call this release `0.1`.** They said `0.1.0`. The shorter number is true of every
  release in the series; PyPI and this file give the exact one.

## 0.1.0 (2026-11-16)

The first release. Nothing in how Routemark behaves has changed since `0.1.0b58`.

- **The source is public** at github.com/routemark/routemark, where a report from your machine is read.
  `CONTRIBUTING.md` there says what is asked for and why pull requests are not taken yet.
- **The words no longer say beta.** The README, the page and the docs call this an early release: it can
  still have defects, and a later release can change how a command behaves.
- **This changelog**: one reference to a file that is not published came out of the `0.1.0b55` entry.

## 0.1.0b58 (2026-11-15)

On an image project a key typed into OpenCode's settings no longer goes into the container.

- **Your settings go in as a copy, without the values typed into them.** Each of OpenCode's settings files
  (`config.json`, `opencode.json`, `opencode.jsonc` in its settings folder) goes into an image run as a copy made
  when the run starts. A provider's key written in the file as text, and each value written as text in an MCP
  server's headers or environment, is left out of the copy. A value given as a `{file:}` or `{env:}` reference
  stays as it is, and so does everything else. Your own file is never written. The run's first line names each
  provider and server this happened to, never a value. `0.1.0b55` said such a key was inside; now it is not.
- **A settings file Routemark cannot read reads as empty inside.** One it cannot read to its shape, or cannot
  write a copy of, is not readable in the container, the harness there runs without it, and the first line says
  which file.
- **Every other file at the top of OpenCode's settings folder reads as empty inside**, `AGENTS.md` apart: a
  backup of the settings file, a package file. The first line names them. The folders there go in as they are.
- **Listing one of these files as `readable` does not bring it back.** A settings file, or a file Routemark
  empties, that a project lists by name as `readable` is not mounted as your own file at that path, and the first
  line does not list it as readable. A folder listed as `readable` is unchanged, and such a file inside it reads
  the same way: the copy, or empty.
- **A check run in a container sees the same.** When a run's checks are run in a container (at `judge`, and the
  checks `merge` runs after a move), every place the delegate's container had emptied or covered with a copy reads
  as empty to the check.
- **The recipes' READMEs no longer say** that a remote server with a key in those settings works as it does on
  your machine. For OpenCode it now may not: an MCP server that needs a value typed into the settings is sent
  nothing inside the container.

What this version does not do: a key written in the settings where Routemark does not look (a provider's headers,
an MCP server's address) still goes in, where the delegate can read it. The same content under another name, a
hard link or a plain copy, in a folder listed as `readable` goes in as it is. `routemark checks` with no run has
no run's container to follow, and a run whose record of it cannot be read back is checked without these empty
places and nothing says so. What is emptied is decided when the run starts: a file made later is not covered. Not
measured: a real task on a real provider on this version.

## 0.1.0b57 (2026-11-15)

The three recipes hold OpenCode 2.2.5, and the words about a model newer than the image's OpenCode are put right.

- **The recipes hold OpenCode 2.2.5.** They held 2.1.3, whose own build does not have some newer models (the Kimi
  coding plan's `k3.1-pro` among them), and inside an image the build's own list is what counts. Measured on all
  three recipes built with 2.2.5, with the network off and no provider called: that model started 7 times of 7. A
  changed recipe is a new image: the first `routemark delegate` on a recipe project after the upgrade stops with
  the `docker build` command, filled in, and the image is rebuilt once. A project that names an image of its own
  is not touched.
- **The words, corrected.** `0.1.0b56` said that with no catalogue file inside, a model newer than the image's
  OpenCode "usually works". It usually does not: OpenCode fetches the public catalogue in the background after it
  starts, and a newer model starts only when that fetch lands first. The OpenCode skill and each recipe's README
  now say to count on the models built into the image's OpenCode, and give the measurement (on 2.1.3, unavailable
  9 times of 9 on an idle machine, started 3 of 3 on a busy one).

What this version does not do: the line at a proxy run's end still says each proxy way was measured on 2.1.3,
beside the version that ran. A model newer than 2.2.5's own build is still "Model unavailable" inside a recipe's
image, and the README's build command is the way to an image that holds a newer OpenCode. Not measured: a real
task on a real provider in an image built from these recipes.

## 0.1.0b56 (2026-11-15)

On an image project OpenCode's catalogue file from your machine no longer goes into the container, so a model newer
than that file can start inside, and the run's first line says which OpenCode is inside.

- **The catalogue file stays out of an image.** Routemark used to give the container the model catalogue file from
  your machine. Inside a container OpenCode 2.x takes that file in place of every other list it has, and the file
  can be weeks old: a model added since was "Model unavailable" inside while it worked on the machine. A file
  written by OpenCode 2.2.5 on the machine is also one a 2.1.3 in the image cannot read. The file no longer goes
  into an image run, and no variable names it inside. With no file, OpenCode has the models built into its own
  build. It also fetches the public catalogue in the background after it starts, which can land too late:
  measured on 2.1.3, with no provider called, a model newer than the build was unavailable 9 times of 9 on an idle
  machine and started 3 of 3 on a busy one. A sandboxed project is unchanged.
- **The first line says which OpenCode is inside.** It now opens "Image: opencode 2.1.3, the one in the image, runs
  in a container from ...", with the version the OpenCode in the image gave when the run's fence was checked, or
  "(it did not say its version)".
- **The words.** The OpenCode skill, the setup skill and the reference say it. Each recipe's README gains "A model
  newer than this OpenCode", with the `docker build` line for an image of your own that holds a newer one. No
  recipe changed, so no image is rebuilt.
- **The README** says why Routemark exists, and that pull requests are not taken yet.
- **The package** no longer carries macOS's `.DS_Store` files.

What this version does not do: `routemark try` and `routemark discover --models` still ask the OpenCode on your
machine, never the one in the image, so on an image project a model's name is settled by the first delegation. A
project that lists the catalogue file under its own `readable` still has it inside, at its own path, with no
variable naming it. Not measured: a run on a real provider with a model newer than the image's OpenCode. The
OpenCode skill and the recipes' READMEs in this version say a model newer than the image's OpenCode "usually
works" inside: it usually does not, and the next version's words say so.

## 0.1.0b55 (2026-11-13)

On an image project the run's first line now says when an MCP server's values typed into your harness's settings go
into the container with them.

- **An MCP server's typed values are said.** OpenCode's settings folder goes into an image project's container
  whole. Where an MCP server in those settings has a value written as text in its `headers` or its `environment` (an
  API key typed in, say), the run's first line now says so in one sentence and names the servers: "Your settings
  file holds values as written text in the headers or environment of 2 MCP servers (search, files), so those values,
  and any key among them, are inside with it: Routemark cannot mask them without taking your settings with it." A
  value that is wholly an `{env:NAME}` or `{file:PATH}` reference is not counted. The line never carries a value, a
  header's name or a variable's name, and a server whose name is not plain is counted and not named. Nothing is
  masked, nothing is added to a run's record and nothing is sent.
- **The words.** The README's limits, the reference and the OpenCode skill say the same.

What this version does not do: it masks none of these values. A key in an MCP server's `url` or `command`, in a
provider's own headers, or in a project's own `opencode.json` inside the copy goes in as before and is not said.

## 0.1.0b54 (2026-11-12)

On an image project a key file your harness's settings name stays on your machine, a harness the image does not
hold is stopped before anything starts, and pnpm's store stays out of the run's copy.

- **A key file OpenCode's settings name is masked inside.** Where a provider's `apiKey` in OpenCode's settings is
  `{file:PATH}`, that file is masked at every place a mount would carry it into the container, and the run's first
  line names it: "As your settings stood when this run started, they name a key file, PATH; it stays on this machine
  and is not readable inside." A key typed into the settings as text still goes in with them, and the first line now
  says so and names the provider. A settings file Routemark could not read is named too, and nothing in it is
  masked. The harness's service file and a login file are masked at every such place as well. Measured on OpenCode
  2.1.3: with the file masked the harness starts and sends no key.
- **A harness the image does not hold is a stop, said plainly.** A delegation to Pi or Prime on a project whose
  image holds OpenCode alone used to start and fail inside with a stack trace. It now stops before anything starts,
  names the image and the command it lacks, and gives the two ways on: a harness the image holds, or an image of
  your own that holds the one you asked for. `routemark discover --project` marks such a harness "not in this
  project's image".
- **pnpm's store is out of the copy.** The `python-node` and `node` recipes gain one line that keeps pnpm's store in
  the delegate's private home (it was landing in the project's copy: 652 MB on one web app, and in front of the
  credential scan). A changed recipe is a new image: the first `routemark delegate` after the upgrade stops with the
  `docker build` command, filled in, and the image is rebuilt once.
- **The floor's line.** Where an organisation's floor raises an open project's run to sandboxed, the line now ends
  "Its network is open, as on every sandboxed project."
- **The words.** The README, the OpenCode skill and its report say the Ollama Cloud proxy was measured on a real
  account inside a container (2026-11-09: 118 requests carried, none refused, the container held the pass and never
  the key).

What this version does not do: the settings are read once, when a run starts, and the settings folder is mounted
live, so settings you edit during a run to name another key file leave that file readable inside (the delegate
cannot make that edit; the mount is read-only inside). A key in any other place in the harness's settings (an MCP
server's header, a provider's header, a project's own `opencode.json` in the copy) goes in as before. On a sandboxed
project, as distinct from an image one, a key file under the settings folder is still readable by the delegate.

## 0.1.0b53 (2026-11-08)

Before a delegation the Controller says what the task needs and what the machine has; an image project's three
first steps are said at once; Ollama Cloud reaches OpenCode through Routemark's proxy from inside a container; and
the words everywhere are level with the image containment.

- **Readiness before a delegation.** The setup skill gains a readiness step the core skill points at: the
  Controller reads what the task and the project need (the project's tools, its MCP servers, the provider
  connection) and what the machine or the image has, and says it plainly before anything starts. Routemark states
  the evidence (`discover`, `try`, `checks`, the ask files); the Controller names what is missing and asks you.
  Nothing is installed without your yes, and a missing thing never widens the fence: a failed command is no reason to
  open a folder, expose a socket or widen the network. A sandboxed project reads no runtime under the home until it is
  `readable`, and a check that uses the tool is the probe inside.
- **An image project's first steps, said up front.** `routemark project add --containment image` prints the three
  things a first run needs at once: a container runtime that answers `docker` (Routemark installs none), the recipes
  Routemark ships (`python-node`, `python`, `node`, each with a README), and that the first delegation prints the
  `docker build` command for the one named. The setup skill offers the runtime's install on your yes, as it does the
  build. No new stop, default or setting.
- **Ollama Cloud through the proxy on OpenCode.** The second provider beside the Kimi coding plan: with
  `OLLAMA_API_KEY` exported in the shell your Controller starts from, Routemark's proxy keeps it outside the
  container and puts it on the delegate's requests to `https://ollama.com` alone; the delegate holds a pass that
  works nowhere else. Measured on OpenCode 2.1.3 against a stand-in for the provider (the stand-in received the key
  and never the pass; the pass in no stream event and no line of standard error); the first run on a real Ollama
  account is next, and the README says so.
- **`routemark checks` on an image project** says, as data, when the image the project names is not on the runtime
  by that name, and keeps today's words for every other reason.
- **The words, level with 0.1.0b52.** The README, the docs page, the quickstart, the Codex and Claude Code skills and
  the reference name the image containment where they named two; a recipe's delegate runs as root and an image of
  your own as its Dockerfile's user, said in the README and the docs page; the terms page's proxy and credential
  sentences; the landing page shows the image on its front and says a person walked the three walks through, and that
  0.1.0 comes when it is ready. 859 public statements were read against the code, 805 held, and 39 of the 50 that did
  not were fixed here; the rest are listed in the review record.

What this version does not do: mask a key file your harness's own settings name with `{file:PATH}` under the
settings folder, which the settings mount carries into the container (found on 2026-11-08, P0, the next round's
first item). Until then, on an image or sandboxed project, give a key to the proxy by its
variable and keep none in the harness's settings.

## 0.1.0b52 (2026-10-31)

A third containment, `image`: the delegate and the project's checks run in containers from an image, on a
container runtime you already have, and OpenCode on the Kimi coding plan reaches its provider through Routemark's
proxy from inside, with the key never in the container.

- **`containment = "image"`.** `routemark project add --containment image` writes the project file with an
  `[image]` table: a recipe Routemark ships as text (`python-node`, `python` or `node`, each with a README), or an
  image of your own by name and digest, a tag your runtime has, or an image id. Routemark never builds or pulls an
  image: the first `delegate` on a recipe whose image is not on the machine stops with the exact `docker build`
  command, filled in, under a tag of Routemark's own (the recipe's name and its digest, so a changed recipe is a new
  image). Any runtime that answers `docker` serves: Docker Desktop, colima, OrbStack, podman with its `docker`
  command. Measured on colima on macOS; on a Linux machine's own Docker, files a delegate makes are root-owned
  outside, said plainly, and running as your own id inside is measured in a later round.
- **What goes into the container, and nothing else.** The run's copy and a private home read-write; the harness's
  settings and model catalogue from this machine read-only, its service file masked, a login file under them masked
  too, and a masked file that is not on the machine said as unmasked; each `readable` folder read-only at its own
  path; the run's ask folder for the delegate's questions; the proxy's pass in the key's variable and the name the
  runtime gives this machine. No login file ever, no `GIT_*`, no key of yours. Every image run says what went in,
  in one line at its start, and which of your local MCP servers the harness connected, from its own log.
- **The fence is checked before anything starts** (SAFE-2): a throwaway container from the image with the run's
  own mounts, reading a known file of the copy from inside and comparing it with the outside, writing in the copy,
  probing writes at `/`, `/tmp` and the home, the marker, the state home, `routemark`, keys and `GIT_*` inside, and
  a listener tried from this machine. A copy the runtime does not share is SAFE-3's stop with the runtime's own
  shared-folders command. The harness's version inside the image is what the run records.
- **The checks run in a fresh container of the same image at judge time**, each on the judged export, so this
  machine needs none of the project's toolchain; a check that outlasts its time is stopped with its container, and
  one that could not be stopped says so with the runtime's exit code.
- **OpenCode on the Kimi coding plan goes through the proxy** on a sandboxed or image project: `KIMI_API_KEY`
  exported in your shell stays on this machine, the delegate is given a pass that works nowhere else, and the proxy
  counts the requests that reached it and went on; the run states the count, zero in plain words. On every run that
  used the proxy way, both version facts are said side by side: the version the way was measured on and the
  version this run's harness is. `routemark try --project` goes through the proxy on such projects and says whether
  the request came through. Your own exported `OPENCODE_CONFIG_CONTENT` stays as it was, and the proxy steps aside
  with one line saying so.
- **`routemark disk`** says what an image project's image takes, as docker lists it, with the remove command
  printed and never run. The READMEs say the same and how to remove an image.
- **Team edition:** an organisation's lead can pin the image floor for the organisation or a project, the lead's
  image by name and digest or Routemark's recipe; a run under it is raised to the image containment and says why.
- Fixes on the way: OpenCode 2.1.3's step start before its own authentication error no longer reads as work done;
  the MCP servers said at a run's end are read from this run's own logs; the runtime's real path is run even where
  it looks like a key, and redacted where printed.

## 0.1.0b51 (2026-10-29)

The sender reaches the service again once an organisation's document has grown, and the headline figure is no
longer lost to a few tasks with no reading.

- **A large document reaches the service.** The sender issued the whole request in one non-blocking write on the
  TLS connection, and a TLS connection writes a record whole or not at all: once an organisation's document outgrew
  the socket's send buffer (about 128 KB, some hundred tasks) every send failed with `SSLWantWriteError`, the
  Organisations page said "Receipt was not confirmed" every 30 seconds, and no fact reached the service. The first
  write is now one small record and the rest follows with the timeout. Nothing was lost: the document is cumulative,
  and the tasks that waited go on the first good send.
- **The headline figure leads with the tasks it can read.** Your own cost of delegating per merged task is the
  loop's mean over the merged tasks that have a reading of the delegation itself, shown as "over K of N merged
  tasks", with how many are left out said beneath it; "No figure" only where none has one. Until now one such task
  made the whole headline "No figure", and on a machine whose Codex tasks kept their figure before the cell reading
  that was for good. The same words in `report`, `discover`'s per-delegate line, the console's card, its split by
  Controller and the Controllers page.

## 0.1.0b50 (2026-10-25)

A cost of delegating for Codex, a wait that watches more than one run, and a failed review's card that leads with
the way on.

- **Codex Desktop and Codex CLI get a cost of delegating.** Codex runs each command inside a code cell, which
  Routemark did not read, so every Codex task showed "No figure". Routemark now reads the command string each cell
  hands its shell, and nothing else in the cell, and places the turn by it as it places a shell command. The task's
  note says so, and says the one direction its error can take: a `routemark` line inside a quoted block, or in a
  part of a cell that did not run, reads as run, so the figure reads high where that happens. A figure kept before
  this reading keeps "No figure". The Codex skill says what is read.
- **`routemark wait` takes `--run` more than once.** With two delegations in flight, one wait on both returns for
  the first that ends, asks a question or holds at its budget, says which in its first line, and then prints and
  does exactly what a wait on that run alone would, the other runs left as they were. At the bound with neither
  needing you, each run's facts and one line that waits on both. With one `--run` nothing changes. The Codex skill
  and the reference say how to use it; `--help` says the flag repeats.
- **A failed review's card leads with the way on.** For a run whose review said fail, `runs`, `progress` and the
  console now offer carrying the attempt on with the findings first, then abandon, then correcting the review, with
  your waiver last; before, they led with recording a review that was already on record and never offered carrying
  on. Where a later run on the same project merged after this one was judged, the card says so.
- **A run hard-killed and then carried on is not "running now".** When a foreground delegation died with its
  Controller's process, was judged, failed and carried on in the same copy, `routemark runs` kept listing the first
  attempt as not finished. It no longer does; the later attempt is listed itself while it runs.
- **The run's note says the first turn back for what it is.** The note on a task's record and the reference use the
  same words `report` uses for the cache write on your Controller's first turn back after each attempt ended.

## 0.1.0b49 (2026-10-23)

Clearer words for the cost of delegating, a merge that knows when there is nothing left to merge, and skills that
keep your Controller on its own cache and its own organisation.

- **The console says the cost of delegating the way `report` does.** The Overview card leads with your Controllers'
  own cost of delegating per merged task, with the rest of their usage inside each task's window beside it, never
  in it. Where a counted task has no reading of the delegation itself, the card says "No figure" and how many, and
  names the window's usage as such. The Controllers page and a run's page use the same names.
- **The first turn back is said for what it is.** `report` and the console said a share of the figure was "the
  session written again after a wait past the cache's life", which nothing measured. They now say it is the cache
  write on your Controller's first turn back after each attempt ended; a wait that outlives the session's cache
  shows there as the session's size.
- **A merge with nothing left to merge says so.** When the branch moved and already holds the attempt's change
  byte for byte, `routemark merge` stops before running any check, says the branch already has it, and prints the
  `abandon` command for the run. It used to run the checks on the branch's tip and tell you to carry the attempt
  on.
- **Claude Code waits without losing its cache.** In the desktop app and the terminal, the skill now backgrounds
  `routemark wait` with `--wait-up-to 50m`, under the cache's life (an hour where it was measured), so your session is read again rather
  than written again when the wait comes back. Headless, it waits in the foreground as before.
- **Your Controller reads only your project's organisation's skill.** On a machine connected to more than one
  organisation, the skills now say to read the skill of the organisation the project's file names, and no other
  organisation's.
- **Hidden checks ask only what the task says.** The skills say a hidden check never demands an answer the task
  left open, such as which of two errors comes first, so a delegate that did the work is not failed for a choice
  nobody gave it. They also say that an instruction to the delegate is not a gate, and that the tree a check runs
  on holds no `.git`.
- **One piece of work stays one task.** When a fix contradicts a hidden check already on the chain, your Controller
  carries the chain on and accepts that check at merge with its reason, instead of starting a new task and leaving the
  first attempt open. The skills also say not to write a hidden check that fails on files outside the task's scope
  (Routemark already marks each one for review), that two tasks building the two sides of one interface name every
  field both sides use, and that a chain a new task did replace is judged, then abandoned.

## 0.1.0b48 (2026-10-22)

The figure that says what delegating cost your Controller, and nothing else.

- **Your Controller's own cost of delegating, per merged task.** `report` and `discover --project` used to show
  everything your Controller spent while a task was open, from the moment it began to the merge, which on a long
  afternoon was mostly conversation. The figure is now the delegation itself: writing the task and its checks,
  starting and waiting on the delegate, reading and running the result, merging. It is placed by when each turn
  happened and what it did, never by what it said. Reading the task and the project before the first attempt is
  the task's own cost whoever does it, and stays out. What else your Controller spent in those windows is said
  beside the figure as one number, never in it.
- **The session written again after a long wait is said.** A wait that outlives your session's cache costs the
  session's size once when your Controller comes back; the figure carries it and says how much, with the wait's
  length. Three waits under an hour on this machine cost under 800 tokens each; one of 72 minutes cost 168,237.
- **A Codex session is read turn by turn**, like a Claude Code one, so two tasks open at once no longer each carry
  the whole overlap. In Codex Desktop your commands run inside a code cell Routemark does not read, so there the
  cost of delegating is absent and the report says why, with your usage inside the window beside it.
- **The summary is format 6**: each task's Controller figure carries `loop`, `remainder` and `rebuilt`, null where
  the figure was kept before this rule and its session is gone, or where the Controller's turns are not placed.
  Nothing else moved. The team service's ledger leads with the loop and reads the rest beside it.
- The public docs page and the summary's help say the figure by its new name.

## 0.1.0b47 (2026-10-20)

Delegation advice that weighs the right things, and team guidance that arrives on time.

- **The estimate compares against your own subagent.** Before delegating, your Controller weighs what the task
  would cost your plan through its own subagent against its overhead times the attempts that delegate has needed
  on this project. A task too small for a subagent it does itself, and says delegating isn't advised. It's advice:
  tell it to delegate, or not, and it does as you say.
- **`discover --project` shows what delegating has cost your Controller there**: its own usage per merged task
  under each delegate, once three of that delegate's tasks have merged.
- **The team's guidance arrives sooner.** `discover --project` and `skills install` wait up to 15 seconds for your
  organisation's latest lines instead of 3, so a team service waking from idle no longer leaves you on an old copy.
  `delegate` still waits at most 3.
- **Taking away an organisation skill sticks.** When your organisation removes one, `skills install` prints the
  exact command to take it away, and once you have, it isn't linked again.
- **Skills a stranger can read.** The shipped skills no longer carry requirement ids that nothing Routemark prints
  explains, or point at documents that aren't on your machine.

## 0.1.0b46 (2026-10-20)

Your API key stays outside the sandbox.

- **The proxy for API keys.** On a sandboxed project, a delegate on Pi or Prime using OpenRouter, Anthropic or
  OpenAI no longer holds the key you exported. It gets a stand-in made for the run. Routemark's proxy, on your
  machine, puts your key on the delegate's requests to that provider alone, and takes it out of anything the
  provider sends back. Any other key you export is inside the sandbox as before, and the launch says which is which.
- **Subscription logins are for open projects.** A delegate paid by a subscription login runs on open projects only
  (OpenCode 1.x apart). On a sandboxed project, use an API key.
- **OpenCode 2.0 runs open-only on sandboxed projects** until OpenCode can run without listening on a port. Pi and
  Prime are the sandboxed harnesses.
- **Clearer sandbox line.** It names the harness's own files (its settings, its code) and says where your global
  instructions and skills reach it.

## 0.1.0b45 (2026-10-19)

Pi as a third delegate harness, an effort level as the fourth part of a delegate's name, Prime on sandboxed projects,
and one tighter rule for what a sandboxed delegate may read.

- **Pi runs your tasks.** `routemark delegate --harness pi --provider openrouter --model MODEL` works like the other
  two: the task on Pi's standard input, its session continued with `--after`, a budget hold at the end of each of
  its calls, its stop and its provider failures read off its own events (a failed Pi run exits 0, and Routemark
  reads the stop, not the exit code). `routemark discover` and the console list Pi with its version, providers and
  models. The new `routemark-pi` skill says how Pi is installed, logged in and read; its report says what twelve real
  runs showed. Pi runs on open and on sandboxed projects; inside the sandbox its agent folder is private, your
  settings, catalogue, extensions and skills are linked in read-only when they are real entries, and it has none of
  your saved logins unless you export the provider's variable yourself.
- **A level, when you want one.** `routemark delegate --effort LEVEL` and `routemark try --effort LEVEL` pass the word
  you typed to the harness's own flag: OpenCode's `#variant`, Prime's and Pi's `--thinking`. The run records what was
  passed as `effort` and, where the harness says which level it applied (Pi does, on every answer), that beside it as
  `effort_applied`; left out, nothing is passed and nothing is recorded. The track record, `routemark discover` and
  the console keep a row per level. A level the harness refuses is its answer, stated in its words, never a stop of
  Routemark's; a level given to a harness whose skill does not pass one yet stops before anything starts and says
  so. Nothing new leaves your machine.
- **Prime runs on sandboxed projects.** Inside the fence it starts a private service of its own, reads its own
  program folder and nothing of yours, and takes a key only from the provider's environment variable; its skill says
  which variables work and that its Python tool needs a `uv` the sandbox can read (your project's `readable` list).
- **What a sandboxed delegate may read is held a little tighter.** No harness is ever granted your home folder,
  a folder above it, or anything directly under it, however its own layout arrived there; a link at the top of Pi's
  agent folder is not followed into the sandbox (a skills folder you keep with your dotfiles reaches the delegate
  through `readable`, your decision); and before a sandboxed Pi run starts, if you have a shared `~/.agents/skills`
  folder, Routemark says that Pi also reads skills there, that the delegate cannot see it and cannot tell a skill is
  missing, and that the `readable` line is yours.
- **Smaller.** `routemark discover` says "open projects only" by what a harness's adapter answers, not by whether it
  has the function. OpenCode 2.0's own error words now reach the record (they were read as empty). The retry line
  printed after a failed run carries your `--effort`. The no-login line sends you to the harness's skill for the
  variable's name instead of naming Ollama's for every harness. The setup skill says the research method was tried
  once, for Pi, and what it gave; the fix skill says reading a harness's repository for an unknown failure is untried.

## 0.1.0b44 (2026-10-18)

One sentence in the loop skill every Controller reads first, after the day's walkthroughs on 0.1.0b43.

- **The core skill now tells a Controller that a floor exists before it meets one.** In the merge paragraph, after the
  in-person waiver sentence: "A floor the organisation pinned can refuse a waiver or raise the delegate to sandboxed;
  Routemark says so, and it is the organisation's, not yours to lower." A Controller that read only the core used to
  meet a floor's refusal with no sentence that told it one exists. The core is 115 lines; nothing was cut. Nothing
  else changes: no stop, no default, no setting.

## 0.1.0b43 (2026-10-18)

Format 5 of the summary, the skills read before acting made shorter, and two small things the night before left.

- **What leaves a machine says more about each attempt, and nothing more about people (TEAM-1 format 5).** When you
  put a failed or sent-back attempt down to someone with `routemark attribute`, you may add `--category` with one of
  five words (`tests-missing`, `wrong-file-touched`, `did-not-run-the-check`, `did-not-follow-the-task`, `other`);
  that one word leaves for the project's organisation, and your reason stays on the machine. Each judged attempt's
  checks leave by number with how each ended and the first word of its command (`pytest`, `npm`; nothing for a hidden
  check, and nothing for a first word that is not a plain tool's name), and so do a merge's; a merged task says
  whether its run was started open or sandboxed. The team ledger shows findings by category and checks by head, by
  organisation and by project, never by person, and its Floors fold can now list a task that merged open under a
  sandboxed floor. A team service that has not been updated refuses the new shape, which stops nothing on your
  machine.
- **The skills a Controller reads before acting are shorter**: the measured history and mechanism moved into
  `REFERENCE.md` and the harness reports, each rule still where the Controller reads it, and a rule one Controller
  read twice is said once (ROU-174).
- **The local console says the team service's own words when it refused a send**: "The service said: …", the one
  line the service answered, through the credential remover; before, the Organisations page said only the error's
  kind.
- **On OpenCode 2.0 a sandboxed delegate's login**: the line that says the delegate runs with none of your saved
  logins now says the way through, the provider's environment variable you export yourself. Measured and not changed:
  a sandboxed 2.0 run still cannot reach a model, because the harness listens on a port and macOS's sandbox cannot
  hold a listener to this machine alone; that is the founder's decision, recorded in the round's measurements.

## 0.1.0b42 (2026-10-18)

A night's round of four: OpenCode 2.0 on a sandboxed project, the team's lines read live by every command that uses
them, the first two floors a team can pin, and the local console in the site's colours.

- **OpenCode 2.0 on a sandboxed project starts, and says what it has.** OpenCode 2.0 no longer names its login file,
  and keeps its logins in a database a private home does not share. `routemark delegate` on a sandboxed project no
  longer stops over that: the delegate starts with the harness's own settings and model catalogue, and one line says
  it runs with none of your logins, so a model that needs one will fail as not logged in. Where the harness's own
  commands do not name its directories, the stop says which command Routemark ran, what it printed, what was needed
  and the way through (run that command yourself and read what it says). `routemark discover` reads 2.0's listing of
  logins (a table, not the old block), says when a listing came in a shape it does not read, and marks a harness that
  cannot run on a sandboxed project (Prime) with "open projects only"; the fix skill never sends a sandboxed project's
  task there. Measured and not changed: on 2.0.31 a sandboxed run still cannot reach a model, because the harness
  listens on a port and the sandbox lets nothing listen; that is the founder's sandbox decision, recorded in the
  round's measurements. Three narrowings came with it: a sandboxed run passes `--standalone` where the harness's own
  `run --help` names it, so it never starts your background service on your port; the sandbox denies the harness's
  `service.json` (on 2.0 it holds your service's port and password); and a run launched sandboxed is judged sandboxed,
  whatever the project's file says by then.
- **The team's lines are read live by `discover --project` and `skills install`**, within the same three-second bound
  `delegate` keeps, kept on the machine, and each says which copy it used, in `delegate`'s words. An approval on the
  service now reaches the next install on a machine, not the one after the next send. The install says in one line
  when a connected organisation has no approved guidance yet. A record line with no kind of work matches a project
  whose tasks recorded none ("(no kind given)"). A check that passed on every judged result prints no line; one line
  says "every check passed on the judged result in N merges". `routemark skills remove NAME` takes away one skill's
  links alone (`org-northwind`, say); without a name it is unchanged.
- **The first two floors (TEAM-5).** An admin can pin, for the organisation or one project, that a review cannot be
  waived, or only by named people; and that the delegate runs sandboxed. The floors come with the team's lines.
  `routemark merge --waive-review` reads them before the waiver and refuses one the floor does not allow, nothing
  merged and nothing recorded, in the organisation's words ("Northwind does not allow a review to be waived on this
  project (set by Sam, 17 October)"), with the verdict command as the way through; a waiver by a name on the list
  merges, and the merge's record carries the floor's sentence. Under a sandboxed floor an open project's run goes
  sandboxed anyway and one line says why; the project's file is not touched. A machine that could read no lines has no
  floor: nothing waits on the network. This is the fourteenth place Routemark refuses from, by the founder's own edit
  of the census.
- **The local console takes the site's palette**, light and dark: one set of colour and type tokens, routemark.ai's,
  in the console and the team ledger alike. Every figure stays on one line in the wider face.

## 0.1.0b41 (2026-10-17)

A machine connected to a team now hears back from it. The team service hands each member's machine the team's lines,
a dated document called the briefing, and `delegate` and `discover` read it. Nothing new leaves a machine.

- **The team's lines, on your machine.** After each confirmed send, the sender fetches the organisation's briefing
  and keeps it beside the connection: the lines an admin set (prefer or avoid a provider and model, with the admin's
  reason, name and date, for the organisation or one project), the organisation's approved guidance, its own record
  by kind of work, harness, provider and model as counts with dates, and its merged tasks' checks by number. It
  states; it never permits or refuses anything.
- **`routemark delegate` reads them live, within three seconds.** Once the provider and model are settled, it asks the
  team service for the current lines and waits at most three seconds; past that it uses the copy on the machine and
  says so in one line ("Northwind's lines as of yesterday 22:10, from the copy on this machine; the service did not
  answer within 3 seconds"). When the settled delegate is one the organisation asked members to avoid, it says that
  line with its reason, who set it and when, and starts the run as asked. No command waits beyond the bound; a fetch
  that fails stops nothing. A project in no organisation sees none of this.
- **`routemark discover --project` prints the team's section** after the machine's own record: each line in force,
  the record for this project's kinds of work with its counts and dates and the count of other lines, this project's
  checks by number (how often each did not pass on the judged result and was accepted at the merge, with the dates),
  and whether the organisation's guidance is installed. `--json` is unchanged.
- **`routemark skills install` lays the organisation's guidance beside Routemark's skills**, under `org/` in
  Routemark's home, named for the organisation (and a project where the admin scoped it), marked with its approval
  date and approver, and linked into each Controller's skills folder like the shipped ones. Routemark replaces it
  when the approved text changes, puts back a copy edited on the machine and says so, and never removes it by itself:
  a scope gone from the team's lines, or an organisation disconnected, leaves it and says it stays until you take it
  away. A text that carries anything shaped like a credential is not installed.
- **The skills.** The loop skill's first step says to read the organisation's guidance when it is installed; the
  Claude Code and Codex skills and the reference say how to read the team's lines: as data, like the machine's own
  record; when a line says which check did not pass most often here with this delegate, put its fix into the task;
  when the lead named a candidate, propose `routemark try` on it first; a line asking members to avoid a delegate is
  advice with a reason, said to the user, who chooses.
- **On the team service** (deployed separately): a Policy page where an admin sets those lines and approves the
  organisation's guidance in kept, dated versions, and may ask a drafting model for a first draft from the
  organisation's facts about work alone; `GET /api/v1/briefing` for a member key, each fetch kept; and three new
  folds on the Ledger: runs that went against a line while it was in force and whether the lines had been served to
  that machine before the run started, the two lead figures by month with the guidance's approval dates as markers,
  and checks by project. A summary naming a person the organisation does not list is now kept, that person shown
  as not listed, instead of refusing the whole summary.

## 0.1.0b40 (2026-10-16)

A Codex Desktop Controller can end its turn while a delegate runs: Routemark sends one message into its chat when
the delegate asks a question or the run ends. And the report and the console say how many attempts each merged task
took, the same way the team ledger does.

- **`routemark delegate --wake`.** With Routemark's launcher and a Codex Desktop Controller (`--controller codex`),
  the launcher watches the run and sends one message into the chat that asked, through Codex's own `codex queue`,
  when the delegate asks a question and when the run ends in any way: finished, held at its budget, stopped by
  hand, or its process gone. The message carries Routemark's words, the run id, what happened and the one
  `routemark` command to run next, never the delegate's words. `delegate` returns at once, exit 3, ending on one line
  that says to end the turn. Where the wake cannot be set up (no launcher, another Controller, no chat id, no
  `codex` on the PATH, a `codex` that does not answer), it says why in one line and waits as it does without the
  flag. Nothing changes without the flag.
- **What was sent is kept with the run.** A new record beside each run, written only by the launcher, holds the
  chat and each message's send and acceptance. A message is sent once: one whose outcome is not known is never sent
  again, and `routemark runs`, `routemark progress` and the console say what the Controller was told, what it was
  not, and when Codex's answer is not known.
- **`routemark wait` under the wake** ends on the same line and returns at once for every open question nobody has
  answered.
- **The skills.** The Codex skill says how to use the wake in Codex Desktop; the Claude Code skill's rule is now
  "Never `run_in_background` for `delegate`", and in the desktop app and the terminal the `routemark wait` line is
  started in the background and the turn ended. The loop skill points at the Controller skill.
- **Attempts per merged task.** `routemark report`'s tasks line ends with the figure: every attempt of a finished
  task, abandoned tasks' included, over the tasks that merged, to two decimals; "no figure yet, nothing has merged"
  until one does. `report --json` carries it as `delegated.attempts_per_merged_task` with its numerator,
  `delegated.attempts_of_finished_tasks`, beside it. The console's overview tile is now "Attempts per merged task"
  and prints what the report published; the by-delegate column keeps the track record's own count and says
  "Attempts per finished task". Nothing new leaves a machine: the summary is unchanged.

## 0.1.0b39 (2026-10-15)

The report says what a review sent back apart from what failed, leads with tasks, and works the charter's share
out over every attempt; the README, the quickstart and the site were each checked against what the tool does.

- **Work a review sent back is not a failure.** `routemark report` opens with the delegated tasks (merged at the
  first attempt, merged after more than one, abandoned, in flight). Beneath them, on lines of their own: the
  attempts sent back by review, the failures (attempts that did not run or that broke), whose each was, and the
  share of all delegated attempts put down to Routemark or the task contract, against the charter's target of
  under 10%. The overrides at a merge (credential findings cleared, reviews waived, failed checks accepted) are
  stated beside it and kept outside the share. An attempt two tasks share is counted once. `report --json`
  carries the new names (`sent_back`, `routemark_or_contract`, `overrides`, and
  `delegated.merged_at_the_first_attempt` and `merged_after_more_than_one`); `failures` now counts failures only.
  `discover` gains a "sent back" column; `attribute` says an attempt was sent back; the console shows the work
  sent back on tiles and columns of its own and in the finished list.
- **What leaves a machine is unchanged.** `routemark summary --json` sends `failures` and each attempt's `failed`
  as before, so a connected organisation's service reads it as it did.
- **Ctrl-D at a question is no answer.** `skills install`, `skills remove` and `project add` read a closed input
  as no, where they printed a Python traceback; nothing is linked, removed or made.
- **The README and the quickstart say what is printed,** followed start to finish on macOS and Debian: the
  questions `skills install` and `project add` ask at a terminal, the index and connections the console keeps,
  the service a connected key sends to, `routemark home` before the uninstall, and `apt-get update` on Debian.
  The "ten minutes" is gone.

## 0.1.0b38 (2026-10-15)

The skills say one thing in one way: every shipped skill was read for room to interpret, rules
said two ways and claims gone stale, by thirteen readers and by Codex in a fresh context, and
the 27 rows the founder said yes to were rewritten, each sentence on a words sheet he read.

- **Where an instruction left room, it now gives the form.** The fix skill names the
  `routemark answer` line; the harness skills give a `grep` for the kept log by its own event
  keys; a check run outside the sandbox names the tree it runs in (the delegate's copy mid-run,
  said provisional; the judged export before the verdict); the reviewer's `--harness` and
  `--model` have a named form so one reviewer is never counted as three; the OpenCode
  permission file is checked with `grep -c`, never read whole; `--instruction` is said to take a
  file; the skill-building skill names `own/` as a path and the one way `skills install` asks.
- **Where two skills said one rule two ways, one rule stands.** The skills' copy is refreshed
  when `report` or `runs` says it is stale, not "after every upgrade"; the delegate is asked
  about once and a standing yes stands; the run id is the line beginning `Run `, after the line
  that names the combination taken; the quiet-wait question is asked in the Controller skill's
  words, without waiting for the answer; a second review by another family is offered to the
  user and is theirs to ask for, never the Controller's own call.
- **Where a claim had gone stale, it says what the code does.** A task that closed before
  0.1.0b37 gets its figure kept once at the first close after the upgrade; a continuation keeps
  the copy and resends the session every step, with the measured cost beside it; the summary may
  write Routemark's own index; a stop that cannot prove the process is its own signals nothing
  and records no stop; the evidence summaries say which harnesses were run for real and when.
- **If your tool cut what `delegate` or `wait` printed**, run `routemark progress --run <run id>`
  before you wait again: it says every open question with its `routemark answer` line, and so
  does every return. Said in the loop skill, both Controller skills, the reference and the fix
  skill.
- **On Codex, before the user has answered the quiet-wait question**, the skill gives the
  measured pair, `--wait-up-to 50s` and a 50-second cell header, instead of "a little under".
- **The sessions view prints no delete command for a session that went with the box**, and says
  so; the worked example sends its files to your scratch directory and carries `--began`; the
  evaluation task's checks no longer turn on a final newline.

Nothing else changes. After upgrading, run `routemark skills install`.

## 0.1.0b37 (2026-10-15)

The console stays quick on a machine with a year of runs: the records are read once, the
Controller's figure is kept when a task closes, and closed tasks are read from an index.

- **The runs page's document reads every run record once, not once per project** (ROU-165). On a
  home of 199 records and 19 projects it made 4,511 record reads every five seconds; now about a
  dozen. The console's page also asks for a document again only once its last ask has answered or
  failed, and asks again on its own after a minute if an answer never comes, so slow answers no
  longer pile up behind each other.
- **What you spent on a task is worked out once, when the task closes, and kept on its record**
  (MEAS-7 as the founder reworded it, 2026-10-14). At the merge, or at `direct end`, Routemark reads
  your Controller's session once and keeps the task's figure, with the Routemark version that made
  it; `report`, the summary and the console then open no session for a task that has one, so the
  figure outlives the session log Claude Code deletes after 30 days. A task that closed before this
  version gets its figure kept once, at the first merge, abandonment or direct end after the
  upgrade, while its session is still there; a task whose session is already gone stays absent, and
  says so. An abandoned task still has no figure. A session whose every task is kept is not opened:
  `report` says how many were read for their own totals and how many were not. Where two tasks of one
  session share a turn, the odd token of an equal division now goes to the task with the earlier
  first attempt, so a task from before this version can read one token different from before.
- **Closed tasks are read from an index** (the founder's decision of 2026-10-14): one file in
  Routemark's home, `closed`, one line per closed task with its attempts' records cut down to what
  the runs listing, the summary and the sender read, appended when a task closes and rebuilt from the
  records whenever it is missing or behind. The records stay the truth; a read may append or compact
  the index, which is Routemark's own convenience and never a record of anything. On the same home
  `routemark runs --json` takes 0.1 s instead of 1 s; at ten thousand records the saving is the
  difference between seconds and a blink. `routemark report` still reads every record.
- **Three things the merge and the stop now say** (the parked rows of 2026-10-09, closed): after a
  stop by hand or a hold at its budget, `routemark delegate`'s own closing words list each question
  the delegate asked that nobody answered, as `wait` and `progress` already did; a merge after the
  branch moved says, for each check that failed on the combined tree, what it printed and what the
  sandbox refused, and `routemark progress` shows the combined tree's checks beside the judged tree's;
  and once a merge has taken a sandboxed run's working area back, `progress` and the run's page print
  no command to read the harness's own record of the session, and say it went with the area.

After upgrading, run `routemark skills install`.

## 0.1.0b36 (2026-10-14)

A Controller asks you once whether it may stay quiet while a delegate runs.

- **Codex Desktop asks its model to update you at least every 60 seconds**, and each
  update re-reads the Controller's whole conversation. With nothing said, a Codex
  Controller therefore waited 50 seconds at a time whatever Routemark's skill said: on
  one real task, about 15 responses for every nine minutes of waiting. Your word
  outranks that rule: after it, the same task held each nine-minute wait in one call.
  The Codex skill now has the Controller ask you once, before its first delegation:
  "While a delegate runs, may I stay quiet and speak only when something changes: a
  question, a judgement or the end of the run?" Until you say yes, and if you say no,
  it keeps the cadence you or Codex want. You can put the answer in your own AGENTS.md
  so it is not asked again.
- **The loop skill says the same for every Controller**: if your host wants frequent
  updates, ask the user once whether you may stay quiet while a delegate runs.

Nothing else changes. After upgrading, run `routemark skills install`.

## 0.1.0b35 (2026-10-14)

The console now connects to the team service at team.routemark.ai, and a Codex
Controller waits for a delegate in one tool call, instead of being woken every 30 seconds.

- **The console checks keys and sends to `https://team.routemark.ai`.** Earlier
  versions reached the service's test address, which does not know a key made at
  team.routemark.ai. The Organisations page's link for creating an organisation opens
  team.routemark.ai too. A key from the test address is not known there: press "Remove
  key" on that organisation's card, then paste a key made at team.routemark.ai.
- **The Codex skill gives the exact cell to wait in.** Codex Desktop hands a running
  command back to the model after 30 seconds, whatever wait it is asked for. A Controller
  that then polled from outside its cell paid one model response each time: on one real
  task, 248 of its 317 responses did nothing but poll. The skill now gives the cell
  whole. It has a ten-minute header, starts the command inside the cell and polls inside
  it too, so a nine-minute wait costs one call (measured in a top-level task and in a
  subagent). It also says how to write the command into the cell, how to ask to run it
  outside Codex's sandbox when Routemark says the sandbox stopped it, and what to do
  with a tool that has no cells.
- **The loop skill says to run `routemark delegate` in one foreground call**, for every
  Controller.

Nothing else changes. After upgrading, run `routemark skills install`: the skills are a
copy in Routemark's home, and an upgrade does not replace that copy by itself.

## 0.1.0b34 (2026-10-13)

The console's Organisations card says in one sentence when the team service has refused
a send because the organisation is not subscribed, and that nothing on the machine is
affected. The sender reads only the service's one fixed answer for it; every other refusal
is recorded as before. Nothing else in the package changes: the paying itself is the team
service's (M7), deployed separately.

## 0.1.0b33 (2026-10-13)

A wait no longer misses a question asked between two waits; a continuation can start a
new session; the summary is cheap to build again; and the skills say what the W03
retrospective found missing.

- **A wait returns at once for a question no earlier return has printed.** Until now a
  wait returned only for a question asked after it began, so one asked in the seconds
  between two waits sat until the next bound. The command that prints a question now
  marks it, beside the run's record; a printed question you have not answered lets the
  next wait run to its bound. A wait that reaches its bound with nothing new says so:
  "Nothing new since this wait began: no new question and no end."
- **`routemark delegate --after RUN --new-session`** carries a task on in the same
  private copy with a new harness session, given the findings and what the last attempt
  changed, instead of resuming a session that has grown; which was taken is on the run.
  Every carry-on command Routemark prints is followed by the same with `--new-session`
  and the session's size, where it is known.
- **The summary is cheap after the first build in a process.** What Routemark reads out
  of a Controller's session file is kept in memory while the file stands as it was; a
  card on the console's Organisations page takes under a second on a home of a hundred
  tasks, not eight. Nothing that leaves a machine changes.
- **At an attempt's end, where the harness gives no figure,** the task's total so far is
  said by count: "By the same count, this task so far is N tokens moved to the delegate
  and M cache reads over K attempts."
- **The skills say six more things:** a check that cannot run in the sandbox is named in
  the task and the delegate asks for its result; a task is one a review can read in one
  sitting; a fail names every blocking finding at once; Codex waits nine minutes at a
  time, measured; why loopback stays closed; and a continued session keeps what the
  delegate read while every step resends it.
- **The console's "Finished since you last looked"** no longer wraps the queue's sentence
  one letter to a line.

## 0.1.0b32 (2026-10-13)

The summary an organisation receives now carries the facts of each merge and the runs
that are waiting, for the team service's record of each merge and its queue.

- **Each merged task carries the facts of its merge.** The merge's own commit, the
  commit it was merged on top of, the judged tree's hash, each check by its number as
  passed, did not pass or could not run and whether it was accepted on the merge,
  whether the combined tree's checks passed where the branch had moved, the time a
  review was waived, and how many credential findings were cleared. Never a check's
  command or what it printed, and never a reason, a finding or a name typed with one.
  With them, the Controller that started the task and the harness's version number.
  The summary's format is now 4.
- **Runs that are waiting are sent too, one line each.** For a project that names an
  organisation: a run that is judged and has no verdict, and a run whose delegate
  asked a question nobody has answered. Six facts a line: the run, the project's
  name, the person, the Controller that started it, which of the two it waits on, and
  since when. Never a question's words, and nothing of the result. The line goes when
  the verdict or the answer is recorded, or the task is merged or abandoned.
- **Sending starts at four more moments:** when a judgement ends, when a command
  returns for a question, when a question is answered and when a task is carried on.
  As before, nothing waits for it and a send that fails stops nothing. A send that
  starts while another is under way now waits its turn and is no longer lost.
- **The console says what your organisation's queue shows about a run of yours,** and
  whether the service has confirmed it yet.
- **The Organisations page says it is reading while it reads,** and its Check key
  button waits until the page is ready, so a key pasted early is no longer refused
  and lost.
- **A harness's version is sent as its number alone:** `0.4.2`, and nothing else of
  the line a harness printed it on.

## 0.1.0b31 (2026-10-12)

An attempt's numbers reach your organisation when the attempt ends, so the team
service can tell you when a delegate's spend doubles.

- **Every ended attempt's numbers go with the summary.** For projects that name an
  organisation, each attempt that has ended, whether or not its task is finished,
  adds one row of numbers to what is sent: the run, the project's name, harness,
  provider and model, when it started and ended, the steps, the tokens moved to the
  delegate and the cache reads, the size the session stood at, and the harness's own
  figure where it reported one. Numbers only: nothing of an unfinished task's
  outcome, verdicts, attribution, person or text. The summary's format is now 3.
- **Sending starts when an attempt ends,** the way it starts after a merge: nothing
  waits for it, nothing is printed, and a send that fails stops nothing.
- **The Organisations page says so.** The preview shows how many ended attempts
  would go, and its sentences name an attempt's end among the sends.
- **Projects sharing a last folder are numbered the same way everywhere** in the
  summary, for their attempts as for their tasks.
- **Codex reviewers name their model one way.** The Codex skill says what to write
  when the exact model name cannot be seen, so one reviewer is no longer counted
  as four.

## 0.1.0b30 (2026-10-12)

The console's Organisations page is in the console's own style, and a removed key
stays removed on the page.

- **Figures first on the Organisations page.** Each connected organisation is a card
  showing how many finished tasks are eligible to send, how many are waiting for a
  confirmed receipt and when the last receipt was confirmed; the explanation of how
  sending works is one click down. The key check, the machine label, a readable
  preview of what would be sent (projects and their finished tasks, with the complete
  document one click down) and the one connect action follow in order.
- **You can see that a button is working.** Check key, Connect and Remove key show
  an in-progress indicator and a short status while their request is out, and the
  page's controls stay frozen until the reply arrives.
- **Plainer failure facts.** When a send was not confirmed, the reason the sender
  recorded is shown as data under the existing sentence, and the waiting count says
  that it counts tasks whose current facts the service has not yet confirmed.
- **A removed key no longer reappears.** A refresh that began before you removed a
  key could draw the old connection card again for a moment; the page now ignores
  reads that started before a change.

## 0.1.0b29 (2026-10-11)

A machine can now connect to its organisation through the local console and send
finished-task summaries automatically. The free package still works without an
organisation or a member key.

- **Check the key, then connect.** The console first says which person and
  organisation the member key belongs to, without sending task records. You can
  type a machine label, inspect the local summary preview and answer whether the
  offered earlier finished tasks were yours before starting automatic sending.
  The label is never taken from the computer's name.
- **The person is recorded when a task starts.** The stable person id and name
  stay with that task through later attempts and replacement keys. Earlier tasks
  claimed explicitly are marked as claimed; an unknown person stays unknown.
- **An organisation's summary contains finished tasks only:** merged or
  abandoned, with delegated totals counted over those tasks. Unfinished work
  remains visible in the whole-machine summary and local console. The direct-work
  comparison stays within the organisation.
- **Sending does not hold up local work.** Connecting and a merge, abandonment,
  attribution or verdict start a short-lived sender. The console also retries at
  startup and every 30 seconds while it is running. Commands do not wait for the
  network or print sender messages. With the console stopped, the next trigger
  retries; there is no continuously running sender.
- **The console shows confirmed receipts and pending work.** Only an acknowledged
  submission marks its facts as received. Changed facts remain pending, unchanged
  documents are not sent again, and a lost reply can be retried without making a
  duplicate task at the service. Waiting time is shown as unknown when it is not
  recorded. The local preview shows current eligible facts, not a previous upload.
- **Removing the key stops new sends from this Routemark home.** A request already
  sent may still arrive. Service history and keys on other machines remain.
  Removing or replacing a connection cannot be undone by an older sender.
- **Summary format 2 adds `machine_label` and task `person`.** Each can be null;
  a recorded person has exactly `id`, `name` and `claimed`. The service continues
  accepting format 1. Missing team facts never stop local work. Summary task text
  still leaves only where the project explicitly allows it; contracts, file
  names, diffs, questions and logs are not included.
- **Member keys are covered by the credential scan and remover.** Enter a member
  key in the console, never in chat or on a command line. Connections and delivery
  receipts are kept in separate checked files for each organisation.

## 0.1.0b28 (2026-10-11)

Nothing needs doing after the upgrade, and nothing is sent anywhere by this version. When a
delegate's attempt ends, Routemark now says what it used. It is information only: nothing stops,
holds or waits on any of it.

- **At the end of every attempt, `delegate` and `wait` say what it used**, straight after the
  first line of their closing words, in up to four sentences. With one real attempt's numbers:
  "This attempt: 87,320 tokens moved to the delegate and 24,566,072 cache reads, as opencode
  counted them." "Its session now stands at 704,234 tokens. Every further step in this session
  sends all of that again." "opencode's own figure for this attempt is 8.07. That is opencode's sum
  from its own price list, not your bill." "By the same figure, this task so far is 32.12 over 5
  attempts, and this machine's last 24 hours are 158.88 over 26 attempts. The most in any 24 hours
  before those was 20.39." A run held at its budget and a run you stopped say them too. `routemark
  progress --run ID` says them of one run, the first three with "so far" while it is going.
- **Why the second sentence is there.** A harness sends the whole session again at every step, and
  carrying an attempt on (`--after`) keeps the session. So a long session makes every further step
  cost more, whatever the step does, and a provider that bills by the token bills for those cache
  reads. A continuation now says the size before its harness starts: "This carries on a session of
  652,090 tokens. Every step of this attempt sends all of that again." Whether to carry a session
  on or start a fresh task is yours and your Controller's.
- **The figure is the harness's, not a bill.** Routemark knows no prices. It repeats the figure the
  harness worked out from its own price list, and adds up that same harness's figures for the task
  and for this machine's last 24 hours, in every project. Your plan, credits or discounts may make
  what you pay different. Where a harness reports no figure, or 0, as on a flat plan, the two
  sentences about the figure are left out.
- **Each sentence stands on its own.** One that cannot be worked out is left out and the others
  are said. A run ends exactly as it would have.
- **`progress` no longer prints "reported a cost of N, in its own unit".** The third sentence takes
  its place. Anything that read that line can read the new one, or `usage.cost` in `progress
  --json`, which is unchanged.
- **`last_step` carries two more numbers**, on a run's record and in `progress --json`: `input`
  and `cache_read`, what the harness's last step was sent. A run recorded before this version has
  neither, so carrying such a run on says no size the first time.

## 0.1.0b27 (2026-10-11)

Nothing needs doing after the upgrade, and nothing is sent anywhere by this version. One figure
shows where it was blank; a project's file may carry two new optional lines; and `routemark
summary` can print the document for one organisation.

- **Your Controller's own usage is read from the session that delegated, where several sessions
  were open.** Claude Code and Codex each tell every command they start which session started it.
  With `--controller` on `delegate` (the shipped skills pass it), on a first attempt that carries
  `--began` or `--estimate`, that session is the one your figure is read from, whatever other
  sessions of the same Controller are open. Until now, with several open and none recorded for the
  project's folder, the figure was absent. Two limits: only tasks delegated on this version gain
  it; and a Claude Code session kept only for a folder above the project is still not read,
  because a subagent's command is told its parent's session. `routemark direct begin` takes
  `--controller` for the same reason, so the baseline is read from the right session.
- **Two optional lines at the top of a project's `routemark.toml`: `name` and `org`.** `name =
  "orders-app"` names the project in `routemark summary` in place of its last folder, so copies of
  one project at different paths are one project there. `org = "northwind"` names the organisation
  the project's facts are for. `routemark project add` writes neither. A line that is not a plain
  word (one line in quotes that is not empty and not shaped like a credential), or that sits below
  `[checks]`, is not read, and the whole machine's summary says so in a note. Neither line changes
  anything about delegating, judging or merging.
- **`routemark summary --json --org NAME` prints the document for one organisation**: only the
  projects whose own file says `org = "NAME"`, exactly as written, with every total counted again
  over those projects alone. It is what would be sent to that organisation; this version sends
  nothing. A name no project names prints the empty document, says so in one line on the error
  stream, and ends with exit 0.
- **Every summary now says five things about itself**: `format`, `routemark` (the version that
  made it), `made` (when), `org` and `machine`. `machine` is a random id of this Routemark home
  that says nothing else about the machine. It is kept in a small file in Routemark's home, made
  the first time a document for an organisation that a project here names is asked for; plain
  `routemark summary` never makes it. Anything that reads the summary's JSON by its exact set of
  keys will see five more.

## 0.1.0b26 (2026-10-09)

Nothing needs doing after the upgrade. Two things answer differently from `0.1.0b25`: with the
launcher, `delegate` and `wait` can now return with exit 3 because the delegate asked a question,
with a time limit or without one; and `project add --yes` on a project already added ends with exit
0, where it ended with 2.

- **With the launcher, a wait returns as soon as the delegate asks a question.** Until now a wait
  returned only at its time limit, so a question asked a minute into a nine-minute wait was first
  printed after the delegate had stopped waiting for the answer. Now `delegate`, waiting on the run
  it launched, and `routemark wait`, for a question asked while it waits, return at once with exit
  3: "Run X has not ended: its delegate asked a question, so this wait returned before its 9m were
  up.", then the question with its `routemark answer` line filled in, and the `routemark wait` line
  last. This holds with no time limit as well, which is how a Codex Controller runs `delegate`: it
  returns at the first question and the run goes on (`routemark stop --run X` stops it; Ctrl-C no
  longer reaches it). A question that was already open when a wait began does not end that wait.
  Without the launcher nothing changes: `delegate` owns the run to its end, and a question is
  first printed then.
- **A run whose delegate asked a question is carried on with your answer whether or not the
  question was answered while it ran.** `routemark delegate --after X --instruction FILE`, with no
  review needed. Before, answering a question closed that door: an answer the delegate never came
  back to read could reach it again only through a review that said fail, of work that had not
  failed. `routemark answer` now says what it can know: "Its delegate reads it only if it is still
  waiting for an answer. When the run has ended, its final words say whether it had one; if it did
  not, carry the run on with the same answer:" and the command. Where it cannot tell whether the run
  is still going (inside a Controller's own sandbox), it adds one line: "Whether run X is still
  going cannot be told from this machine: `routemark progress --run X` shows it." A run carried on
  this way records when the question was asked and, if it was, when it was answered
  (`continued_because.asked`, which `delegate --json` prints with the record).
- **A sandboxed delegate waits for its answer once, and then finishes without it.** It is now told:
  "Wait for the answer once. If none has come, do not wait again and do not look for another way
  round: finish what you can, and say in your final words what you could not build or test." On a
  trial of `0.1.0b25` a delegate nobody answered waited four times, then built its way round the
  denial and never ended by itself. On a real run of this version (OpenCode 1.18.35) a delegate
  nobody answered waited twice, about 100 seconds each, did its work, looked for no way round, and
  ended by itself after 410 seconds, saying what it had asked and what it could not test.
- **`routemark wait` on a run that was stopped by hand says each question still open**, with the
  command that carries the run on with the answer. Before, only `routemark progress` showed it.
- **The console's first card shows figures, and its notes open on a click.** The card for your
  Controller's own usage carried every note about a task with no figure as a line of its own. The
  figures now stand alone; the notes and the caveats are under one line that says what is under it
  ("Why 12 have no figure, and how the figure is counted"). And a question on a run still going is
  no longer said to have a delegate waiting on it: "The run is still going; the delegate may still
  be waiting for the answer."
- **The patch `judge` prints reads each line as a line of its own file.** A line of code that holds
  no secret is printed as written: `password_field = forms.CharField(widget=forms.PasswordInput)`
  used to be printed as `password_field = [removed]`, on a line the credential scan called clean.
  Every other line is cleaned as before, and the scan itself is unchanged.
- **A private key block no longer leaves its body behind.** Added as lines of a file, its body is
  no longer printed in the patch. Inside JSON that is itself inside a string, as when a harness's
  output carries the text of a service-account file, its body is no longer kept in a run's log, a
  record or the printed patch. Both were so in `0.1.0b25` and before it. A value that follows a tab
  or a form feed is removed from the patch. And under Prime, once a key block's first line has
  appeared in a reply, no later piece of that reply is written to the run's log; the whole reply is
  still kept, cleaned, at its end.
- **`routemark project add` on a project already added says so.** "This project is already added:
  `.../routemark.toml` is there, and nothing was changed. Its checks: ... To change them, edit that
  file.", and for each option typed that the file does not hold, one more sentence, such as
  "`--containment sandboxed` was not applied: the file says `open`." Before, it printed its plan for
  adding the project, and `--yes` then ended with "... already exists." and exit 2.
- **Smaller lines.** A permission the harness refused for you is said with what was wanted quoted
  once, not twice. OpenCode's own command for reading a session's record is no longer called
  read-only.
- **In the skills.** A first run can be seen through on a hosted model that needs no login. Your
  Controller's own tools are not the delegate's: an MCP server, plugin or skill configured in the
  Controller is its alone, so before delegating it names the ones the task would have used and looks
  for each in the harness's own list; and it never carries a key across, but puts the two ways to
  you. The loop skill tells it to give the same `--kind` words again for the same kind of work, and
  the OpenCode skill says which OpenCode has `--thinking` (1.1.50).

## 0.1.0b25 (2026-10-09)

- **A check that did not pass is accepted on the merge, with a reason, or nothing merges.** Until now
  a merge on a branch that had not moved read the review and never the checks, while the setup words
  said a change that breaks a test never merges. Now every check of the judged result that did not
  exit 0, or could not run at all, a hidden check the same as the project's own, has to be accepted on
  the merge: `routemark merge --run X --accept-check 2:"$WHY_CHECK_2"`, the number being the one
  `judge` prints beside each check. A passed review does not cover it, and neither does a waiver of
  the review. It is your Controller's to type, as accepting a review's finding is. Until each one is
  accepted the merge stops and says "run X cannot merge because 2 of its checks did not pass on the
  judged result and have not been accepted: 1 (`pytest -q`, exit code 1), 3 (`npm test`, could not
  run). Nothing was merged.", with the command filled in. After a judgement, `delegate`, `judge` and
  `wait` say "2 of the 5 checks did not pass on this result: ... A merge needs each one accepted with
  a reason, whatever the review says; the merge line below has a blank for each." Each accepted check
  is kept on the run's merge record with its number, its command and the reason (`accepted_checks`,
  which `merge --json` prints). After the branch has moved nothing changes: the combined tree must
  pass every check, as before, and a check that was red only on the judged tree needs no acceptance.
  **If you have an open run that was judged before this version and whose checks did not pass, its
  merge now needs the acceptance.** The setup skill's words are true again: a change that breaks a
  test does not merge unless that failure is accepted on the merge, with a reason that is kept.
- **Every merge command Routemark prints carries everything that merge still needs.** The review's
  findings to accept, the checks to accept, and, on the command that clears a credential finding in
  person, both of those as well. Before, the command printed for clearing a credential finding left
  out the acceptance the review's finding still needed, so following it met a second stop.
- **`routemark runs` and `progress` say an open credential finding.** For a reviewed run whose result
  holds one, in place of "To merge it (the Controller's)": "A credential finding the delegate brought
  in holds this merge until you clear it, in person and with a reason.", with the in-person command
  whole. `runs --json` has it as `clearing_command` on each entry that waits for a decision (null
  where there is none), and its `controller_command` and `waiver_command` carry an `--accept-check`
  blank for each check that did not pass.
- **What the sandbox refused is said on every sandboxed run and check, and the ten lines kept are the
  ones worth reading (macOS).** Until now refusals were said only beside a failure, and the list kept
  the first ten distinct refusals for a check and the last ten for a delegate, which macOS's own
  noise filled: on one measured project the refusal that explained a failure was among "480 not
  kept". Now every kind of refusal is kept before any kind is kept twice, the latest of each; the
  rest are counted by kind, fewest first ("and 309 more not kept: 46 user-preference-read, 48
  file-read-metadata, 215 system-info"); and a run or a check that did not fail gets one line,
  "macOS recorded 3185 refusals by the sandbox while it ran (facts; Routemark names no cause): 18
  file-read-data, 18 sysctl-write, 58 file-read-metadata, 84 user-preference-read, 3007 system-info.
  To see the ten kept: `routemark progress --run X`." A run or check that failed prints its ten lines
  as before. `progress` shows the kept lines for the run and for each check of a judged result
  (`checks_refused_by_the_sandbox` in `progress --json`). The kind is read from the first `deny` of a
  report, so a file's name cannot set it. Facts only: Routemark names no cause. On a real run of this
  version, among 3,996 reports, the one refusal that explained the run was the rarest kind, said
  first, and among the ten kept. The record gains `by_kind` and `of_other_kinds` and no longer writes
  `the_last`; a record written by an earlier version is read and said as that version said it.
- **A sandboxed delegate asks your Controller mid-run when a denial stops it building or testing its
  work.** Once for each thing it needs, saying exactly what was denied and why it needs it, and it
  carries on meanwhile with whatever does not need it. Before, it was told to carry on and say so in
  its final words. Your Controller sees the question in `routemark progress`, and at a wait's bound,
  with the `routemark answer` line filled in. A question still open when the run has ended is now
  said by `delegate` and `wait` as well, with the command that carries the run on with the answer;
  before, only `progress` showed it. The skills give your Controller its three answers: another way
  inside the sandbox; go on without it and say what could not be built or tested, which the
  Controller then verifies itself; or stop there while you are asked. Anything that changes what the
  sandbox allows stays yours. They also say to run the project's checks inside the sandbox when they
  are agreed, and that a check which cannot run there (one that listens on a port, for example) is
  not listed as one: your Controller proposes that to you, and the list is yours.
- **With OpenCode, "copy the tool into the temporary folder" is not an answer for a running
  delegate.** Seen on one real run (OpenCode 1.18.35): a sandboxed delegate asked once, about the one
  denial that stopped it testing its work; told to copy a tool's folder into its private temporary
  folder and run it from the copy, it ran a `cp` that named that folder, OpenCode's own rule about
  paths outside the project refused it for the user, and the run ended there with the task's work
  not done. The skills now say so wherever they give that copy: it belongs in a check command, or in
  a script of the project's own that the delegate runs by name, or it waits until you have allowed
  the folder in your own OpenCode settings.
- **A home Routemark cannot write is said in plain words by more commands.** `judge`, `verdict`,
  `merge`, `attribute`, `abandon`, `direct end`, `wait` (of its judging) and `clean-up`, and the
  first command on a machine with no Routemark home yet, now say "Routemark's home at ... cannot be
  written from here (the operating system said: ...). Nothing was started and nothing was recorded."
  and print the same command to run outside your Controller's own sandbox. Under Codex on Linux and
  WSL2 they used to end in a Python error. `routemark stop` has words of its own, because by then
  the stop has been sent: "Run X was stopped: the stop was sent to pid N and the process ended. ...
  so who stopped it was not recorded." `routemark answer`, and `skills install` on a home that is
  already there, can still end in a Python error.
- **`routemark progress` says how much of a budget is used.** "A budget of 300000 tokens, the
  delegate's (this attempt's), is on this attempt, and 87412 of them are used so far (input, output
  and reasoning; cache reads are never counted): at the first harness step past it the harness is
  stopped and the run is held, judgeable as it stands." It is the count the hold compares.
- **`judge` and `wait` name both ways on for a run whose working copy went with a later, abandoned
  attempt.** "There are two ways on. To carry on from what was judged, in a fresh copy: `routemark
  delegate --project DIR --after X`. To take it off the list of runs waiting for a decision:
  `routemark abandon --run X`." A run that was never judged has nothing to carry and keeps its line.
- **The README says what stops a run.** "Nothing stops a run except a person, or the budget your
  Controller gave it."

## 0.1.0b24 (2026-10-08)

- **Your Controller's own usage is found by time when it cannot be found by directory.** Until now
  a task's figure came only from a session recorded against the project's directory or a folder
  containing it, so a Controller working on a copy under the temp folder (every project of the
  overnight of 2026-10-08) left no figure at all. Now, where nothing is recorded that way, the one
  session being written at the moment the task's window opened is read, and the record and the report
  say "matched by time, not by directory". Two sessions being written at that moment are not told
  apart: the figure is absent and the note names the time, as Routemark never guesses between
  sessions. The same rule runs when `routemark report` is asked for, over a merged task whose
  record carries no session, and the row says how it was matched; and a first attempt that carries a
  mark (`--began` or `--estimate`) now records the session found spending at the moment of delegation
  (`controller_session`, a fact beside `controller`), so the report need not look again. A run
  delegated by hand, with neither mark, records no session and is charged nothing at report time, as
  the merge charges it nothing; and where the merge read two sessions spent inside a task's window and
  charged neither, that stands at report time over a session recorded at delegation. The directory
  match stays first and unchanged.
- **A Codex worker is read into the session that spawned it.** A Codex rollout names the session it
  was spawned from, and a worker spawned after a task's window opened is that session's own work on the
  task: its usage over the window is read into the figure, which says "includes N worker session(s)
  spawned from it". A session that was itself spawned from another (the overnight's Controllers, each a
  worker of one manager) is read as its own figure, and the note names the session that spawned it,
  which is not read for it. A Codex session Routemark cannot tie to a task's that way is still in no
  figure, and the notes say so in those words. Nothing of a rollout is read but its `session_meta`
  line's `id`, `timestamp`, `cwd`, `cli_version` and parent id, and its usage lines' timestamps and
  totals.
- **A run can be given a budget, and is held at it, never killed.** `routemark delegate --budget N`
  names a budget in the delegate's own tokens (input, output and reasoning, as "tokens moved to the
  delegate" counts them; never cache reads). Without it nothing changes. At the first harness step
  whose reported usage passes the budget, Routemark stops the harness the way a person's stop reaches
  it and holds the run: the private copy and the harness's session are kept, nothing is deleted, and
  the run can be judged as it stands. The overshoot is at most one step, and Routemark says so. The
  command returns with exit 3 and prints, filled in: the `judge` line; "To approve more", `routemark
  delegate --project DIR --after RUN --budget "$NEW_BUDGET"` (the same session goes on in the same
  copy, no instruction needed, and the new budget is read against that attempt's own log from zero);
  and "To stop it with a reason", `routemark attribute ...` then `routemark abandon`. `progress`,
  `runs`, `wait` and the console say "held at N tokens, the delegate's, past the budget of B" with
  the two commands, and a hold under `--wait-up-to` ends the wait as an ended run does. A held run is
  not a failure and is not counted as one; `attribute` takes it, so a reason can be recorded.
  `--after` a held run without `--budget` is refused in one line. Measured on the fake harness: a
  budget of 500 held a run at its third step (504 tokens), with no further step emitted; reading the
  usage as the run goes costs about 0.03 ms a step, on a 2 MB log as on a small one.
- **The loop skill says what `--wait-up-to` is for.** With the launcher, the bound is your
  Controller's own observation cadence: it returns with the facts, and the Controller looks once.
- **One document of what may leave this machine for a team's record: `routemark summary --json`.** It holds
  facts only: run ids, each project's name (its last folder alone, never its path; where two projects share
  it each is numbered, "app" and "app 2", and a note says so: nothing above the last folder leaves the
  machine), harness, provider, model, what each delegate used,
  your Controller's own usage per task, outcomes, attempts, attributions, timings, verdicts, and whether each
  credential scan was clean. Never the task text, the contract, file names, diffs, a delegate's questions or
  any log, and all of it goes through the same remover every printed line does. A task's kind is given as a
  hash of its label, so a team's record can still pool by kind without the word; a project that wants its
  task text and its kinds sent as written says so in its own `routemark.toml`, `task_text_in_summary = true`,
  and nothing else can turn that on. The console serves the same document at `/api/summary`. Nothing is sent
  anywhere by this version: the command prints the document, and that is all.
- **Your Controller's up-front estimate is no longer shown anywhere; it is still recorded.** The
  console's "delegate's tokens" tile, a project's and a delegate's "spent" tiles, the task and kind
  tables, the run page's facts and spend card, the merge line and `routemark report`'s plain lines
  used to put the estimate your Controller gave with `--estimate` beside the delegate's figure
  ("Tokens moved to the delegate's plan: N (you estimated doing it yourself at M)"), and `routemark
  discover`'s track record had an estimate column beside "tokens moved". In the founder's words, the
  estimate line is "a pure buzzkill for the team trying to justify to finance". The merge line is now
  "Tokens moved to the delegate's plan: N"; `discover`'s table has no estimate column; the delegate's tokens
  stand under your Controller's own usage per merged task as a plain fact set against nothing; and
  the estimate stays on every run's record, in `merge --json`, `report --json` and the console's
  documents (`controller_estimate`), for whoever wants to read it back. `--estimate` and `--began`
  are unchanged as flags. The skills and the reference say so.

## 0.1.0b23 (2026-10-08)

- **A second attempt on another harness starts with the work, not only the names of its files.** When
  `routemark delegate --after RUN` cannot continue the last attempt's session (a different harness, a
  harness that cannot continue one, no session kept, the copy gone, or the project changed between open
  and sandboxed), the fresh private copy now starts with the files of that run's judged result, as the
  last attempt left them, including what it deleted. Before, the delegate was given only the names of
  the files the last attempt had changed and built them again (1,445 seconds on one real run, with new
  omissions). Nothing is committed into the copy: it stands on the commit the last attempt started
  from, so `judge` reads the whole result against that commit, every check, hidden check and credential
  scan runs again on all of it, and a merge after the branch has moved works as it does for any
  attempt. A run that was never judged, or whose judged result can no longer be read, gets the fresh
  copy it always did: judge a run first if its work should carry across. To start clean, delegate
  without `--after`, as before.
- **A long Prime run no longer leaves a huge log or a long wait after it ends.** Prime repeats the whole
  message so far in every update it streams: one real run's kept log was 819 MB, and Routemark was busy
  for 16 minutes 47 seconds after Prime had ended. Routemark now keeps each update's new text and drops
  the repeated copy; every finished message is still kept whole, and a reply cut short when the run was
  stopped keeps its last whole copy. What `progress`, the run's record and the report say is unchanged.
  Measured on a 143 MB test stream, not yet on a real Prime run: a 0.8 MB log in place of 143 MB, the
  stream read in about 1 second in place of 155, and no wait after the harness ends in place of 46
  seconds.
- **New: `routemark checks --project DIR`.** Runs your project's checks now, as they stand, where a
  judgement will run them: inside Routemark's sandbox on a sandboxed project, in the open on an open
  one. Run it once before the first delegation on a sandboxed project: a check that needs a tool kept
  under your home (uv, node, pyenv) fails inside the sandbox, and this shows it before a delegate has
  been paid, with the check's exit code, what macOS recorded the sandbox refusing, and which entries of
  the check's PATH are under your home. It runs on the project's committed HEAD, starts no delegate,
  records nothing, takes away what it made, and is never required. It exits 1 when a check did not
  exit 0. `--json` prints the same facts as one document.
- `routemark clean-up` leaves alone, and says, a working area that a command which is running now
  holds, so it never takes the checks' folder from under them.
- `routemark discover --project DIR` now ends with one line saying which remembered delegate
  `routemark delegate` will take on that project when you give it none of `--harness`, `--provider`
  and `--model`, and where that choice comes from. `--json` is unchanged.
- When Routemark's own folder cannot be written, which is what happens when a Controller runs the
  command inside its own sandbox (Codex on Linux, and on Windows through WSL2), `routemark delegate`,
  `routemark direct begin` and `routemark checks` now say so in two plain lines and print the command
  to run again, in place of a Python traceback. The other commands that write still end in a bare
  error there.
- The skills. A Controller's own mode or access does not carry over to a delegate, and what waits for
  you waits in every mode, adding a folder to `readable` included. `routemark-opencode` gives the one
  line that passes OpenCode's own switch for a run, so that a refused permission no longer ends it when
  you have said to keep going. Both harness skills gain "What can end or stall a run early". A hidden
  check written in Python adds the directory it runs in to `sys.path` first, or is a shell line.

## 0.1.0b22 (2026-10-08)

- The console is four things now: Overview, This machine, Projects and Runs. Each opens with its
  counts and gives the detail on a click; Runs and Projects gained a first row of tiles.
- This machine is new, with three pages under it.
  - Delegates: each harness on the machine with its version and the logins it reports, the
    providers it lists and how many of their models were used here, opening down to each model
    and its track record. The page says a harness "lists" a model, never that one is configured
    or available, and "used" is the one indicator.
  - Controllers: Claude Code and Codex, each with the version it did its last task as (read from
    its own session, so it is true for the desktop app too), the version installed for the
    terminal, what it started, its own usage per merged task and the models it ran on.
  - Skills: the skills shipped with Routemark and those made on this machine, each readable in
    full as formatted text, with the Controllers each is linked into and, for a skill made here,
    where it names a command this version no longer has. Nothing on the page changes a skill: it
    gives the words to say to your Controller. A made-here folder kept as a link is followed,
    as `routemark skills install` follows it; no link inside a skill is.
- Opening This machine asks your harnesses what `routemark discover` asks, and each Controller's
  command for its version. `routemark console` says so when it starts. It still writes nothing.
- `routemark report --json` gains `controller_versions` on each task's row under `claude_usage`:
  the version, or versions, of the Controller that did it, the one it ended as last.
- A credential in a skill made on this machine, on the line beside its name or the line beneath
  it, is taken out before the console shows the skill.

## 0.1.0b21 (2026-10-06)

- Windows, through WSL2. Routemark now says it runs on Windows inside the Windows Subsystem
  for Linux, with the project, Routemark and the delegate harness all on the Linux side, and
  it was walked there end to end on 2026-10-06: from Claude Code's command line, from the
  Claude desktop app with its session set to WSL, and from Codex's command line, with each
  Controller's own usage read as on a Mac. A project kept on the Windows disk goes through the
  whole loop too. Nothing in Routemark changed to make this so; the README's two lines and the
  walk-through (`docs/walkthrough-windows-wsl2.md`) are what is new. A Controller running on
  the Windows side can drive Routemark through `wsl` with an approval per command, but its own
  usage is not measured.

## 0.1.0b20 (2026-10-06)

- When a delegate's harness ends, what it did (its exit code, how long it ran, its session, its
  usage and its last step) is on the run's record within a second or two, before Routemark scans
  what it said for credentials. On a very long run it used to be written only after that scan: a
  374 MB Prime log kept `routemark progress`, `wait` and `stop` saying "finishing its own checks"
  for 24 minutes with the facts not yet on the record. The line they say now names both scans, of
  what can merge and of what the harness said. What the record keeps of the harness's words is
  redacted exactly as before.
- Fixed: a private key written with Windows line endings (CRLF) in what a delegate said kept its
  body lines in the run's log; the log now holds `[removed]` there, as it does for a key with
  ordinary line endings.

## 0.1.0b19 (2026-10-05)

- Fixed, on Linux with git 2.43 (Ubuntu 24.04 LTS): a merge after your branch had
  moved never worked. It said "0 path(s) conflict ()", merged nothing and offered
  a continuation for a conflict that was not there. It now lands on top of your
  commit with every check run again, as on a Mac.
- `routemark runs` lists every run that finished and is neither merged nor
  abandoned, with what it waits on and the command for it. The console and the
  end of `routemark progress` say the same.
- `routemark project add` on a folder inside a repository that is not the
  repository's root is refused, and names the root to add instead. It used to
  write `routemark.toml` there, and the first delegation then said the folder was
  not a git repository. A project added at such a folder earlier is told the same
  by `routemark delegate`.
- Setting up in an empty folder works. The setup skill makes an empty first commit
  there and tells you so; where git has no name and email yet, it sets the ones
  you give and then makes the commit.
- A `routemark wait`, or a `routemark delegate --wait-up-to`, that returns before
  its run has ended prints each question the delegate asked and has not had
  answered, with `routemark answer` filled in. The line that waits on is still
  the last line printed.
- The loop skill: the first time a remembered delegate would be used on a
  project, your Controller says which it is and where it comes from, and asks
  once. Before delegating it reads `git status`, and if the task rests on work you
  have not committed, it tells you the delegate will not see it and asks what you
  want. The ordinary `delegate` line carries `--began` and `--controller`, so the
  Controller's own usage is measured from when it started on the task. A project
  with no tests is not asked about its checks again. Run `routemark skills
  install` after upgrading.
- Beside any figure read from a Codex Controller, `routemark report` and the
  console say that only the Codex session the task names is read: a worker Codex
  started in a session of its own is not in it.
- The README and the quickstart open with one request you can paste into Claude
  Code or Codex to install Routemark and set it up in a folder. The steps by hand
  are still there, below it.
- `routemark project add` no longer lets a `GIT_DIR` set by a git hook answer for
  another repository.

## 0.1.0b18 (2026-10-04)

- Every command Routemark prints can be pasted. Where a line used to hold a
  placeholder in angle brackets (`--instruction <a file holding your new
  instruction>`, `<pass|pass-with-findings|fail>`), it now holds a named blank in
  capitals inside double quotes (`"$INSTRUCTION_FILE"`, `"$VERDICT"`), and the
  sentence beside the command says what each blank stands for. Whatever Routemark
  knows is filled in: the run, the tree, the project's folder, a finding's number.
- Fixed: the waiver line and the credential-clearing line used to run when pasted
  as printed, and recorded `<your name>` and `<why>` as the name and the reason. A
  blank left unset is now refused.
- The stop that says a review must allow a merge no longer offers to accept a
  finding the review marked as blocking; nor do the console and the "merge again"
  line under the stop.
- After a later attempt is abandoned, the first attempt of that chain stays listed
  by `routemark runs` and on the console, says its working copy is gone, and is
  offered only `abandon`. `routemark judge` and `routemark wait` on it say the same,
  where `judge` used to end in a raw "could not be read" line.
- Two projects in folders of the same name are told apart: `routemark report` and
  the console print the folder above the name (`Front End/app`, `Back End/app`),
  and only where two projects share one.
- The loop and setup skills say that a yes you have already given is the yes: when
  you asked for the delegation, or said to merge if the result is clean, your
  Controller does not ask again, and never says it will ask and then not. Git's
  identity, the model, containment and the checks are still asked. Run `routemark
  skills install` after upgrading.
- An answer or instruction file that is a folder or a link is no longer printed
  back to "give it again"; the retry names the file as a blank.

## 0.1.0b17 (2026-10-03)

- A project is added and merged where it lives. The Codex skill now says so in
  plain words: never copy a project to a folder Codex's sandbox can write in order
  to run Routemark there, because the merge then lands in the copy; approve the
  `merge` when Codex asks to run it outside its sandbox. `routemark project add` on
  a directory under the system's temporary folder says that folder may be cleared,
  and prints the command to add the project where it lives.
- `routemark project add` on a folder that is not a repository says to give the
  folder inside it that is, before it suggests `git init`. `project add .` prints
  the full path.
- Fifteen more stops that ended "delegate again" print the exact command to run.
- `routemark judge` and `routemark wait` on a run that already merged, or was
  abandoned, say so and offer no command; before, `judge` ended in a raw "could not
  be read" line.
- After a merge, the line to look at the commit is `git -C '<project>' show ...`,
  so it works from any directory.
- With the launcher installed: when the launcher's side of a delegation failed
  after the delegate had started, the run's record could lose what the delegate had
  done, and the run was then offered `abandon` instead of `judge`. The record now
  keeps it.
- `routemark skills install` says what is true about a name already taken by a link
  that is not Routemark's, and prints the command to move it aside.

## 0.1.0b16 (2026-10-03)

- When Routemark stops and you must run something, it prints the exact command,
  filled in and quoted: the `delegate` command again without `--wait-up-to`, the
  launcher's log to read, a plist to move aside, the stash or commit commands when a
  merge would overwrite your work, and more. A command that cannot be printed as
  typed (it read standard input, or something on it looked like a credential) says
  so instead.
- On Linux, a run the launcher started can be seen to be alive or not (its spawn
  token is read from `/proc`); before, it read "cannot tell" there.
- `routemark discover`'s "too few to compare" and "one is an anecdote" lines are one
  row per line, so they no longer wrap.
- `routemark stop` on a run that already merged says so instead of pointing at a
  `judge` that fails; `project add`'s printed command quotes a path with a space.
- The contract sentence of the loop skill is back to its fuller form: measured, the
  shorter one gave shorter contracts and more retries, not fewer tokens. Every other
  cut of 0.1.0b15 stays.
- The README's credential line says what Routemark does: no credential's value is
  ever printed, and one the delegate brought in stops the merge. `SECURITY.md` says
  how to report a security problem privately. The quickstart covers Linux (open
  projects). Two printed examples no longer use a person's name.

## 0.1.0b15 (2026-10-03)

- The Controller skills say what not to read, and the loop skill, the Claude Code
  and Codex skills and the skill descriptions are shorter: less of your Controller's
  plan spent reading Routemark itself.
- The delegate's last words are quoted up to 300 characters, with the kept log's
  path for the rest.
- `routemark discover` prints the machine first (harnesses, logins, providers), then
  the track record as aligned rows; `--models PROVIDER` prints one provider's list.
- Linux: the test suite runs honestly in a container, the skills and printed lines
  are true on Linux, and `docs/walkthrough-linux.md` is the walk-through for a
  Linux virtual machine. Open projects run on macOS and Linux; the sandbox is macOS.
- A delegation whose attempt did no work offers the exact retry; the merge-next line
  and a line printed twice are shorter.

## 0.1.0b14 (2026-10-01)

- Every printed line read by the founder on a MacBook walk was made plain: who does
  what, and the exact command when you must run one.
- The console's headline is named for the Controller it was read from ("Claude's
  own usage", "Codex's own usage", or both).
- Routemark prints the harness's own read-only command for a run's session on every
  run.

## 0.1.0b13 (2026-10-01)

- Routemark is now free software under the Apache License 2.0, copyright Saar Inc.
  (`LICENSE`, `NOTICE`). Versions published before this one stay as they were
  published.
- A rewritten README, a quickstart (`docs/quickstart.md`) and this changelog.
- The package's description, keywords, classifiers and links on PyPI say what it
  is to someone who has never heard of it.
- `routemark --help` reads as one voice: the Controller and the delegate are
  defined where they first appear, and the help for `--began` and `--kind` says
  what they now do.
- Other fixes from the same round: see the notes.

## 0.1.0b12 (2026-10-01)

- `routemark report` and the console lead with **Claude's own usage per merged
  task**: what your Controller spent on each delegated task, read from its own
  session records, by model, with cache reads beside and never in.
- Beside it, only something measured on this machine: the same figure over work
  the Controller did itself (`routemark direct begin` and `direct end`), with how
  many tasks it rests on and the date of the latest. Nothing is netted.
- A task's window opens at the earlier of `--began` and the Controller turn that
  wrote the task, so the time spent writing it is counted.
- Claude Code's subagents are counted in; a Codex session's cached input is taken
  out of its input, so both Controllers' figures are on the same footing.
- A task file saved with a byte-order mark no longer carries it into the task and
  the merge's commit message.
- "A credential may be in what the harness said" is said once, with every line
  number, instead of once per line.

## 0.1.0b11 (2026-09-30)

- **One command per delegation**: `routemark delegate` and `routemark wait` now
  judge a run that did work as soon as it ends. `--no-judge` stops short.
- A task can be a plain text file in your own words; a `.toml` contract still works
  when you want scope and acceptance spelled out.
- Routemark tells the delegate the standing rules itself, so the Controller no
  longer writes them into every task.
- The console is redesigned: what is waiting on you first, then what is running,
  what finished and the track record, with a page for each run.
- Everything that was in 0.1.0b10, below.

## 0.1.0b10 (never published; its changes went out in 0.1.0b11)

- A second Ctrl-C while a run ends no longer loses what the harness reported.
- A failed run or check on a sandboxed project says what macOS recorded the sandbox
  refusing, so a missing `readable` folder is visible.
- A launcher left on an older version replaces itself when a newer Routemark asks.
- Fewer false credential alarms in code: Vue, Svelte and Astro components are read
  as code, where only a quoted value counts.

## 0.1.0b9 (2026-09-28)

- On a sandboxed project each hidden check runs in a fresh, empty home of its own.
- A checks file saved under a name that does not end `.toml` is caught when you
  delegate, not when you judge.

## 0.1.0b8 (2026-09-27)

- `routemark wait` waits on a run for you, so the Controller does not poll.
- `delegate` without `--harness`, `--provider` and `--model` uses the last
  combination that worked on this project, else on this machine.
- `--hidden` takes a bare commands list, the project file's `[checks]` table, or a
  script.
- `judge` ends with the merge command, filled in with the tree it judged; a merge
  that stops prints itself again, filled in.
- `discover` leads with what has worked here, and lists models only for a provider
  you name.

## 0.1.0b7 (2026-09-26)

- `judge` prints the patch itself (up to 400 lines), so the review needs no second
  command.
- `merge --verdict pass` records the Controller's review and merges in one step.
- `project add` no longer asks about a data policy.
- `routemark console --no-open` prints the console's address instead of opening a
  browser.
- The delegate's figure is named for what it is: tokens moved to the delegate's
  plan.
- A delegate's question reaches its Controller intact inside the sandbox, and zsh
  here-documents work there.

## 0.1.0b6 (2026-09-25)

- **The console**: `routemark console`, a read-only page of your runs in the
  browser.
- A run you stopped (with `routemark stop` or Ctrl-C) can be carried on with a new
  instruction: `delegate --after RUN --instruction FILE`.
- If your branch moved while a delegate worked, its change is brought up to date,
  checked again and merged on top.
- A delegate can ask its Controller a question mid-run; `routemark answer` replies.
- A credential that was already in your project, unchanged, is said and does not
  block the merge.
- Routemark states what happened in a failed run and lets the Controller name the
  cause, instead of guessing a category.

## 0.1.0b5 (2026-09-23)

- `routemark delegate --project .` works from inside the project.
- A failure before the harness even started is recorded and counted.
- `routemark stop` records who stopped the run.
- Six fixes from the first MacBook trial, and the skills' version file is read more
  narrowly before anything of it is printed.

## 0.1.0b4 (2026-09-23)

- **Routemark's launcher** (`routemark launcher install`): delegates start outside
  the Controller's process, so a Codex Controller can reach a sandboxed project.
- `routemark report` gains a track record by harness, provider, model and kind of
  work, and says whose each failed attempt was.
- `progress` and `report` say what a delegate asked for.
- Skills for learning a harness Routemark has never met.
- `report` and `runs` say when the Controller's copy of the skills is from another
  version.

## 0.1.0b3 (2026-09-23)

- `routemark runs` lists what is running, and `routemark stop` stops a run you
  started. Routemark never stops a run on its own.
- A run records which Controller started it.
- `merge` shows one figure: the tokens the delegate spent.
- One sandbox grant that let a delegate write somewhere read from outside the
  sandbox is removed.

## 0.1.0b2 (2026-09-22)

- A project whose path has a space in it can be measured.

## 0.1.0b1 (2026-09-22)

- **Sandboxed projects on macOS**: the delegate, the checks and the reviewer run in
  a sandbox, and Routemark checks the sandbox holds before work starts. A
  `readable` list in `routemark.toml` lets them read folders outside the copy.
- **Prime** joins OpenCode as a delegate harness, on open projects.
- **Codex** as a Controller: the skills link into every Controller Routemark can
  see.
- An optional adversarial review is kept beside the Controller's, never in its
  place, and the report shows each reviewer's record.
- Waiving a review and clearing a credential finding need a person at a terminal.
- A run that reported a failure and did no work counts as failed, whatever its exit
  code. The autonomy setting is gone.

## 0.1.0a5 (2026-09-21)

- A credential seen only in what the harness said is reported as that, and no
  longer said to block a merge it cannot reach.
- The skills say a delegate's background work can outlive the run.
- See the notes for the rest.

## 0.1.0a4 (2026-09-21)

- The harness is started without any inherited `GIT_*`, so a delegate's ordinary
  `git commit` cannot land in your real repository from inside a git hook.
- The Controller's review is counted as review wherever it happens.
- The skills no longer say a model must be on the harness's list.

## 0.1.0a3 (built 2026-09-21; reached PyPI on 2026-09-26)

- A run that did work is never reported as one that never started.
- The task goes to the harness on standard input, not its command line, where
  other users of the machine could read it.
- `routemark try` asks a harness for a one-word reply, to check a model name.
- Credential findings under paths the project ignores are one line, not hundreds.
- Routemark concludes nothing from a harness's list of models.
