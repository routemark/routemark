# Routemark

**Keep your best model in charge. Make your plan go further.**

Your Claude Code or Codex plan runs low before the work does. Routemark lets Claude
Code or Codex hand the bulk of the coding to a lower-cost coding agent on your own
machine, then review the result and merge only what passed.

You never needed your best model for everything. You needed it in charge of
everything.

[![One task, from request to merge: the 75-second walkthrough](https://routemark.ai/routemark-walkthrough-poster.jpg)](https://routemark.ai/#walkthrough)

## Why

- **The models you trust are rationed.** By the end of the week the plan is low and
  the work is not.
- **The usual fix promotes the wrong model.** Point Claude Code or Codex at a cheaper
  model and that model now writes your memories, your skills and your project's
  direction.
- **Routemark promotes the right one.** Execution goes to a delegate. Strategy, the
  task, the review and the merge stay with the model you trust.

## What you get

- **More work, same trusted Controller.** You never leave Claude Code or Codex. Ask
  in plain words; it delegates, waits, reviews and merges.
- **No second harness to learn.** The delegate is OpenCode, Pi or Prime with a model
  you choose. Your Controller drives it, not you.
- **Your repository is never the workbench.** The delegate works in a private copy.
  Want a fence? Run it in a macOS sandbox or a container.
  [What each one fences](https://routemark.ai/docs.html#sandbox)
- **The model you trust has the last word.** Nothing merges without a review on
  record, unless you waive it yourself. What merges is exactly what was judged.
  [How a merge works](https://routemark.ai/docs.html#merge)
- **Tests the delegate never sees.** Your Controller can keep checks hidden, so the
  work is not judged by the delegate's own tests alone.
- **A credential it finds stops the merge.** One the delegate brought in holds the merge
  until you clear it, in person.
- **Your numbers, not our claims.** `routemark report` shows what each merged task
  cost your Controller, read from its own records, and `routemark console` shows it
  in your browser. Figures vary with your project, your technology and the kind of
  task, and Routemark shows you yours. [What it measures](https://routemark.ai/docs.html#cost) ·
  [What we measured on our own tasks](https://routemark.ai/measured)
- **Your models, your logins, your machine.** Free, Apache 2.0, no account.
  Routemark picks no model, never sees a login, and calls no service of its own
  unless you connect an organisation's key.

## Install

You need git, [uv](https://docs.astral.sh/uv/), and Claude Code or Codex, on macOS,
Linux or Windows through WSL2.

```
uv tool install routemark
```

```
routemark skills install
```

It shows what it would link. When it asks, answer `y`.

Then open a new Claude Code or Codex session in a git project and say, to check
everything is connected:

> Using Routemark, delegate this to Pi: add a short Getting started section to
> README.md. Review it and merge it if it is good.

A first task with checks, and what it cost, is on [routemark.ai](https://routemark.ai/#install).

No delegate on the machine yet? Your Controller offers to set one up with you. The
login to it is yours to do; Routemark never handles it.

[Quickstart, step by step](https://github.com/routemark/routemark/blob/main/docs/quickstart.md) ·
[Every command](https://routemark.ai/docs.html#commands) ·
[What a run looks like](https://routemark.ai/docs.html#run)

## Before you install

- **Version `0.1`.** Run on macOS, Linux and Windows through WSL2,
  on real providers.
- **A project is open by default:** the delegate runs as you and can see what you
  can see. Choose sandboxed or image when you want it fenced.
- **The sandbox is macOS only, and OpenCode 2.x does not run in it.** Use Pi or
  Prime there, or OpenCode in a container.

[Platforms and limits, in full](https://routemark.ai/docs.html#platforms)

## More

[Docs](https://routemark.ai/docs.html) ·
[Tell us how it went](https://github.com/routemark/routemark/issues/new?template=how-it-went.yml) ·
[Report a problem](https://github.com/routemark/routemark/issues) ·
[Report a security issue privately](https://github.com/routemark/routemark/blob/main/SECURITY.md) ·
[Contributing](https://github.com/routemark/routemark/blob/main/CONTRIBUTING.md) ·
[Charter](https://github.com/routemark/routemark/blob/main/CHARTER.md)

Apache License 2.0, copyright Saar Inc. The name Routemark is Saar Inc.'s mark. The
paid part is an optional service for teams, reached from the console.
