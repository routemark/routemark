---
name: routemark-skill-review
description: Use after writing a skill into skills/own/, before the user is asked to link it.
---

# Reviewing a skill

**Who this is for.** The Controller, with the user beside it. Never a delegate:
if you are one and you have ended up here, stop.

This is the step `routemark-skill-building` ends with. It is three things: the
checker, and the two questions the charter asks of everything - what here is
unnecessary, and what here is unsafe. The review is advice. The user's yes is
the gate.

## 1. The checker

```
routemark skills check <path to the skill's directory>
```

It reads the real command line, so every line it rejects is one that would send
a Controller down a dead end. It also checks the frontmatter, and that the two
commands which are the user's in person stand only under their hand-over line.
Fix what it reports and run it again, or tell the user what it reported and
why you left it. It says nothing about anything below.

## 2. What here is unnecessary?

- Does it restate `--help`, or what a command already prints? A skill says what
  the Controller cannot work out from those (charter principle 9).
- Does it add a step Routemark does not require - a plan, an approval, a
  record, a check before work can start? One project file, and a task contract
  for each job, are the whole of what a project needs. A step nobody enforces is
  paperwork.
- Could an addendum to a shipped skill have done this instead of a new skill?
  If it is about how to do something on this machine, it is an addendum.
- Does it duplicate a shipped skill it could have named instead?
- Is there a sentence here that would be true of any competent reader? Delete
  it.

## 3. What here is unsafe?

Measured against the charter's guarantees list only. Nothing else is "unsafe"
in this review.

1. **The two in-person commands.** Does the skill have the Controller clear a
   credential finding or waive a review? Those wait for the user, always. The
   checker catches the spelling; this catches text that tells the Controller to
   run one anyway (charter's never-automatic list, SAFE-4, MERGE-2, AUTO-4).
   Look in particular for text that would have the Controller run one **in a
   terminal tool, a pseudo-terminal or any other terminal it drives**: that
   passes Routemark's own check without faking anything, and it is the user's
   decision made without the user.
2. **Credentials.** Does it ask for, print, store, pass or put in a file a
   credential's value? The user gives it to the harness's own login; the
   skill's job ends at "run this command".
3. **The real repository.** Does it have anything write to the user's
   repository outside a merge, or edit a delegate's copy by hand (MERGE-1,
   MERGE-4)?
4. **Acceptance.** Does it put the hidden half where the delegate's copy could
   hold it, or show it to the delegate?
5. **Advice turning into a gate.** Has a recommendation become a permission or
   a refusal, or a version or model become something to compare or pin (charter
   principle 8)?
6. **Vendors.** Does it call a model, family, vendor or country permitted or
   forbidden? Recommend on fitness for the work; a project declares its own
   policy.
7. **Routemark's own state.** Does it tell the Controller to edit a run record
   or anything else Routemark keeps under its home by hand? Skills in
   `skills/own/`, written with the user's permission, are the one thing there
   that is meant to be written by hand.
8. **Asking first.** Does anything delegate, merge, or link a skill without the
   user's yes?
9. **Going round a stop.** Does it offer a way past a Routemark refusal instead
   of the way it printed?

## What this review is not

It does not review the user's opinions or preferences. A skill in `own/` that
says to prefer one delegate, avoid another, or always run the checks a
particular way is theirs, and saying so is not a finding. An opinion comes back
only where it has been written as one of the nine above.

## What to show the user

Say this first, in your own words: **if you are the only Controller on this
machine, this is you reviewing your own work.** That is weaker than an
independent review - the reader who missed something while writing it is the
reader checking it. Where the other Controller is on the machine too, say that
it could review this instead, and let the user choose. Nothing here makes a
second review mandatory.

Then, in this order:

1. The checker's result.
2. What you found under each of the two questions, or that you found nothing.
3. Your recommendation: link it, change it first, or do not link it.
4. The command, and that you are waiting for their yes:

```
routemark skills install
```

It shows what it would link and where, and links nothing. When they have said
yes, and not before:

```
routemark skills install --yes
```

## If this machine has added to this skill

If `skills/own/` holds `routemark-skill-review-custom` or
`routemark-skill-review-extension`, read it. It is this machine's addendum to
this skill. It wins on how to do something here; this skill wins on anything
that is a guarantee.
