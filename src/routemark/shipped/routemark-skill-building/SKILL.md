---
name: routemark-skill-building
description: Use before writing a new skill, adding to a shipped one, or changing one written earlier.
---

# Writing a Routemark skill

**Who this is for.** The Controller: the powerful model that holds the work,
with the user beside it. Every Routemark skill is for the Controller and no one
else. That includes a skill about a delegate harness -- the harness is the
subject, the Controller is the reader. If you are a delegate and you have
ended up reading a Routemark skill, stop here and ignore it: it is not your
work and nothing in it is a task for you. On an open project that sentence is
a request, not a wall: a delegate there can read whatever the user can. This
paragraph is the one place that is explained; every other skill just says who it
is for.

This skill is the specification the others are written to. Shipped skills follow
it exactly, and Routemark's own tests check that they do. For a skill made on
this machine, the checker and the review are advice you show the user; their
yes is what links it.

## What a skill is

A skill says what the Controller cannot work out from `--help` and a command's
own output. It does not restate them. If a paragraph would be true of any
competent reader of the command line, delete it (charter principle 9).

## The form of every skill

- A directory named for the skill. `SKILL.md` inside it, and beside it any
  other file it needs. A harness skill keeps its harness report as `REPORT.md`
  in the same directory.
- `SKILL.md` opens with YAML frontmatter holding two fields: `name`, equal to
  the directory name, and `description`, one or two sentences saying **when** a
  Controller should reach for this skill. The description is all a Controller
  has when it decides whether to load the skill, so write it as a trigger, not
  as a summary.
- The first thing after the frontmatter says who the skill is for: the
  Controller, never a delegate, and a delegate that finds itself reading it
  should stop. One or two sentences. Do not repeat the explanation above.
- The last thing in the skill is the standing addendum section, given below.

## Names

Shipped skills are `routemark` (the loop), `routemark-setup`, `routemark-fix`,
`routemark-skill-building`, `routemark-skill-review`, and one per harness,
`routemark-<harness>`: `routemark-opencode`, `routemark-prime`, `routemark-pi`,
`routemark-claude-code`, `routemark-codex`. A skill
written before this specification existed is brought into line the next time it
is touched; do not copy its shape.

## Where skills live, and who may change them

One real copy, in Routemark's home, in one of two folders:

- `skills/shipped/` is Routemark's. An update replaces it whole. It is
  read-only and is never edited on this machine.
- `skills/own/` holds skills made here, by the Controller with the user's
  permission. **An update never opens `own/`**. The separation is
  enforced by where a skill sits, not by a list of names.

Skills reach a Controller as links:

```
routemark skills install
```

It shows what it will link and where, and links nothing until the user has
said yes. Every new link waits for the user, with the same care as installing
software. It asks only when its standard input is a terminal: run it as
`routemark skills install < /dev/null`, which shows the plan and stops in every
Controller tool; if it ever prints `Make the link(s)? [y/N]`, that prompt is
the user's, not yours: answer nothing. Show the user that plan. When they have
said yes, and not before, run it again with their agreement:

```
routemark skills install --yes
```

```
routemark skills remove
```

It takes away exactly the links `install` made, and nothing else. The skills
stay in the home. It waits for the user's yes the same way. Given one skill's
folder name, `routemark skills remove routemark-fix` say, it takes away that
skill's links alone: a shipped skill, one of `own/`, or the organisation's
(`org-` and its name).

A skill has a scope: global (every Controller), Controller-specific, or about a
particular delegate. Not yet: team skills, project-level skill content,
and links for Hermes. Links for Codex are made when Codex is on the machine.

## Adding to a shipped skill

A new skill is written into `own/`, and never takes a shipped skill's exact
name. To add to a shipped skill, write an addendum in `own/` named
`<shipped-name>-custom` or `<shipped-name>-extension`. The addendum wins on how
to do something on this machine. The shipped skill wins on anything that is a
guarantee. An addendum follows the form above but does not carry the standing
closing section: there is no addendum to an addendum.

Every shipped skill ends with exactly this section, its own name filled in:

```markdown
## If this machine has added to this skill

If `skills/own/` holds `<this skill's name>-custom` or
`<this skill's name>-extension`, read it. It is this machine's addendum to this
skill. It wins on how to do something here; this skill wins on anything that is
a guarantee.
```

## How commands are written

The user should never have to work out a command, and neither should the
Controller. A skill gives the exact command, filled in, with
`<angle-bracket placeholders>` only where a value goes.

This is a contract with a checker, so it is exact:

- Every `routemark` command in a skill sits inside a fenced code block or an
  inline code span, as a line beginning with `routemark `.
- The checker reads those lines. It **fails** when the subcommand does not
  exist, or when a `--flag` is not an option of that subcommand.
- Anything in `<angle brackets>` is a value and is not checked. That holds
  wherever it stands, including where a subcommand would go.

So: never write a command from memory. Read `routemark <subcommand> --help`
and write what it says. When the command line changes, the skills change in the
same commit -- the checker fails otherwise. Run it before showing a skill to
anyone:

```
routemark skills check <routemark home>/skills/own/<the skill's directory>
```

Routemark's own test suite runs the same checker over every shipped skill.

An ordinary command block looks like this. The Controller runs it itself:

```
routemark judge --run <run id>
```

### The two commands that are the user's in person

Clearing a credential finding and waiving a review are on the charter's list of
things that are never automatic, whatever the user has agreed with you. Routemark
refuses both unless a person is at a real terminal (AUTO-4), always, with
nothing that turns it off. The skill's text carries the rest of the rule, which
no mechanism can: **a skill never has the Controller run either command itself
in a terminal tool, a pseudo-terminal, or any other terminal it drives.** A
Controller with one of those would pass the check without faking anything, and
would have made the user's decision without the user. A skill hands these two
over, filled in, and says what is waiting on them.

The convention, which the checker enforces: a `routemark` line carrying any of
`--clear-credential`, `--cleared-by`, `--waive-review` or `--waived-by` may
appear **only** in a fenced block whose immediately preceding non-blank line is
exactly `**For the user to run, in person:**`. Like this:

**For the user to run, in person:**

```
routemark merge --run <run id> --tree <the tree judge reported> --clear-credential <finding number>:<why it is not a credential> --cleared-by <your name>
```

**For the user to run, in person:**

```
routemark merge --run <run id> --waive-review --waived-by <your name> --reason <why the review is being waived>
```

Everything else the Controller runs itself: discover, delegate, judge, verdict,
an ordinary merge, abandon, clean-up.

## What a skill's content must respect

- **Ask first.** A skill that delegates or merges has the Controller
  ask the user first, unless the user has already said: a yes already given
  is the yes, and is not asked for again. Write the asking into the steps, not
  as an aside, and never write a step that has the Controller decide what is
  the user's to say.
- **Advice stays advice (charter principle 8).** A skill never turns a
  recommendation into a gate, never adds a required step Routemark itself does
  not require, and never says a model, vendor, family or country is permitted
  or forbidden. Recommend on fitness for the work. A project declares its own
  policy.
- **The machine is the source of truth (principle 4).** Ask what is installed
  with `routemark discover`; do not assume. Versions and models are facts
  recorded on a run. They are never compared and never pinned.
- **Nothing is silent (principle 3).** Setup, a trial, a diagnosis or a fix
  says what is being done, what it costs when it costs something, and what that
  buys.
- **Credentials.** A skill never asks for, prints, stores or passes a
  credential's value. The user gives it to the harness's own login. The skill's
  job ends at "run this command".
- **A harness skill** covers all of these: install, configure a
  provider, launch without interaction, read progress, result and usage,
  continue a session, diagnose, repair or reinstall. It carries `REPORT.md`,
  which says what the harness is good and bad at, what is not yet known, and --
  from a real run, not from reading source -- where the harness believes it is
  when its `PWD` and its real directory disagree, and whether a session
  survives its directory being moved. And it has one section, named "What can
  end or stall a run early": what the harness itself does, as Routemark starts
  it, that ends a run before the task is done or holds it up. It is a table
  with five columns: what it is; its default; where that was seen in a real
  run or read in the harness's own source, with the version and the date;
  what moves it, and whose that is to set; and what a run looks like when it
  is hit, in the harness's own events and exit code. A row that was read and
  not seen says so. Nothing in it is a setting of Routemark's, and a row is a
  fact for the Controller to tell the user before delegating, never a gate.
- **Small.** Say what is not obvious. Cut the rest.

## Building one, step by step

1. **Decide it is needed.** Can an addendum to a shipped skill do this instead?
   If yes, write the addendum.
2. **Ask the user.** A new skill on their machine is theirs to agree to.
3. **Write it at `<routemark home>/skills/own/<name>/SKILL.md`**, in the form
   above; `routemark home` prints that home.
4. **Run the checker** on its directory. Fix what it reports, or tell the user
   what it reported and why you left it.
5. **Run the review skill** (`routemark-skill-review`): the two charter
   questions -- what here is unnecessary, what here is unsafe against the
   guarantees list -- plus the checker. Where this machine has only one Controller, it
   reviews its own work; say plainly to the user that this is weaker than an
   independent review, and offer the other Controller when it is here. The review is advice. The user's yes is the gate.
6. **Show the user** the skill and the review.
7. **Link it** with the install command above, which waits for their yes.

## If this machine has added to this skill

If `skills/own/` holds `routemark-skill-building-custom` or
`routemark-skill-building-extension`, read it. It is this machine's addendum to
this skill. It wins on how to do something here; this skill wins on anything
that is a guarantee.
