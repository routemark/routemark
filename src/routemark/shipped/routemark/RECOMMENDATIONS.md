# Starting recommendations for delegates

Date: 2026-12-17. Advice, not a rule: every number below is
sourced and dated, ages within weeks, and this machine's own track record
(`routemark report`) comes to outweigh it as that record grows. Nothing here
permits or forbids a harness, model or vendor. This document takes no
position on where a model or company is based, hosted, or headquartered, or
on any country — Routemark's rule that it ships no opinion on vendors, model
families or countries covers that ground, not this file. A project states its
own policy on where its data may go, separately from this document.

## How to use it

In the decide step, first run
`routemark report --project <the project's directory>` and read its track
record: for each harness, provider and model this project's work went to, and
by kind of work, what merged, what was abandoned, what failed and the tokens
moved to the delegate's plan, each with the count it rests on. Then read
this file for what is known about which delegate and model suit the kind of
work in front of you. Where the track record has three or more finished tasks
of comparable work on one harness, provider and model, it outweighs this
document for that choice; where it has fewer, this document leads and the
record is said beside it. Show the user both, say which you relied on and
why, and say how old this file's advice is. The user decides either way, and
a stated preference is honoured.

This file covers a few stacks and nothing else. **When it has nothing on the
work in front of you, that is the answer: say there is no evidence here.** Ask
the user whether they have a model they prefer for that stack from their own
experience. Only if they have none, or ask for a recommendation, offer to look
for current evidence, with their yes, and keep what you find as this machine's
own dated note, in its custom skill under `skills/own/` (`routemark-skill-building`
says how). Nothing in this file is a
default: Routemark never chooses a model when the user has not.

## Getting access to models: providers

A model reaches a delegate through a provider, and a machine new to this may
have none configured. `routemark discover` lists the providers each harness's
own model list names; whether the user is logged in to one is the harness's to
say (`routemark try` settles it). If there is none, look at the providers in the harness's own
list before sending the user to buy anything. Ask first whether they already
have an account somewhere; if they do, start there. If not, these are common
ways to get access, listed by kind, not ranked and not endorsed (written
2026-09-20; none of this is from Routemark's own runs, so check it):

- **Models run on the user's own machine**, for example Ollama. No per-token
  bill and nothing leaves the machine; what can be run, and how fast, depends
  on its memory and processor, and larger models usually will not fit.
- **One account that reaches many models from many makers**, for example
  OpenRouter. One key, pay for what is used; a simple way to try several
  models without an account with each maker.
- **A model maker's or lab's own service**, for example Nous Portal for Nous
  Research's models, or the API of whichever maker's model the user wants.
- **A subscription the user already pays for**, where the harness can log in
  with it.
- **A harness's own hosted models that need no login**, where it has them. On
  2026-10-09 OpenCode 1.18.35 listed eleven under its own provider, `opencode`;
  `routemark discover --models opencode` shows what it lists today. Nothing to
  buy and nothing to log in to, so it is the quickest way to see one delegation
  through. It is a way to try Routemark, not a recommendation for real work:
  which models are offered changes, one can be slow, and what its provider
  keeps of the code it is sent is the provider's to say. Tell the user that
  before the first run, and let them choose.

Whether a harness supports a given provider is for the harness to say, and
which models that provider actually offers TODAY is for the provider and the
harness to say: after the user has logged in, run
`routemark discover --models <provider>` and read the models it lists. That
list is a fact, and decides nothing: a
model can work without appearing there, and a listed one can still fail --
`routemark try` is how a name is actually settled. If the model the
user wants is not offered by the provider they have, say so, and with their
yes look up which providers carry it. Anything not listed here can be looked
up the same way. Where a provider sends or keeps a project's data is that
project's data policy to decide, not this file's.

**Price is part of that lookup, and only of that lookup.** A provider or a
subscription the user already has is their choice: use it, and do not suggest
a cheaper one unless they ask. But when you are looking up where to get a
model for them, the same model is often priced differently by different
providers, so compare: each provider's own published price for THAT model,
with its unit (usually per million input and per million output tokens), the
date you read it, and where. Say what else differs when the provider states
it, because the same name is not always the same thing served: the context
length offered, whether it is a reduced-precision version, rate limits, what
cached input costs. A subscription is a flat fee and compares differently from
pay-per-token: say so rather than forcing one number. Then the user chooses.
This file carries no prices because they move within weeks.

## Harnesses

Routemark ships three harness skills: `routemark-opencode`, `routemark-prime` and `routemark-pi`.
What is known about OpenCode from real use — what it is good and bad at, and
what a real run has shown about `PWD`, session resume and usage reporting — is
kept separately in `routemark-opencode/REPORT.md`, not repeated here.
`routemark-prime/REPORT.md` rests on ten real calls through Routemark on
2026-09-21 (prime-agent 0.9.1, `ollama-cloud/kimi-k3`) and on Prime's own
source, and marks what was read in the source rather than seen on a run.
`routemark-pi/REPORT.md` rests on Routemark's first real runs with Pi, in the
round of 2026-10-18 (pi 1.3.0, `openrouter/~deepseek/deepseek-flash-latest`),
and its skill marks what was read in Pi's documentation rather than seen on a run. No other harness has a shipped skill
yet. On an image project the harness is the one in the image, at the version its recipe pins where it is built from
one of Routemark's recipes (they hold OpenCode 2.2.5; its proxy way for the Kimi coding plan was measured on 2.1.3,
and a run says both versions), or whatever an image named by digest, tag or id holds; the run records the version
inside.

## Fitness by kind of work

The findings below are public, each about a kind of work: a language or a
stack, well-specified or long-horizon. None names a model. Each says its
source, the day the source was published or last updated, and the day it was
last checked.

### Java and other languages that are not Python

- Multi-SWE-Bench (seven languages, 1,632 tasks), as reported in an article
  on Amazon's SWE-PolyBench (2,110 tasks in Java, JavaScript, TypeScript and
  Python): an average resolve rate below 10% on the languages that are not
  Python, where the same models score above 30 to 40% on Python tasks. That is
  an average over the languages that are not Python, not a figure for Java.
  Source: agentmarketcap.ai/blog/2026/04/10/swe-polybench-amazon-multi-language-coding-agent-benchmark
  (2026-04-10), last checked 2026-12-17.
- IBM Research's ScarfBench (migrating enterprise Java applications from one
  framework to another): even the strongest agents tested achieved under 10%
  behavioral success. Source: huggingface.co/blog/ibm-research/scarfbench
  (2026-06-30), last checked 2026-12-17.

### Swift (iOS) and Flutter/Dart

- The one benchmark built from a real production Swift/Objective-C codebase
  found a hard ceiling for every model and harness tested, premium models
  included: the best of 22 agent-model combinations reached 12% task success,
  and the same model's score swung by up to 6x depending on which of four
  harnesses ran it. Source: SWE-Bench Mobile,
  arxiv.org/html/2602.09540v1 (2026-02-10), last checked 2026-12-17.
- The Flutter team's own benchmark, Flutter Bench: 14 tasks, each run five
  times by 22 pairings of a coding tool and a model. No pairing passed more
  than 9 of the 14 even once in its five tries, and none passed every try on
  more than 6. Most runs passed on state management (96%), a whole app from a
  specification (78%), adding tests (78%), and routes and deep links (75%). No
  run passed on signing in with Firebase, Firebase Storage, a Genkit endpoint
  on Cloud Run, or adapting an app to Material and Cupertino. It covers
  Google's, Anthropic's and OpenAI's own tools and models only. Source:
  flutter.dev/flutterbench/insights (run published 2026-12-10), last checked
  2026-12-17.

## Well-specified versus long-horizon

- **A score from one version of a benchmark is not comparable with another
  version's.** Terminal-Bench 4.0 removed 8 tasks and fixed 19 more, and its
  scores are not comparable with those of 3.0 or 2.x. Always check which
  version a score is from. Source:
  codingfleet.com/blog/terminal-bench-4-leaderboard-2026 (updated 2026-11-13),
  last checked 2026-12-17.
- **The harness swings a model's score as much as the model does, on
  long-horizon work.** The Swift finding above is the clearest evidence: the
  same model swung up to 6x by harness choice alone. This is why
  the choice of harness and the choice of model are separate questions.
  Source: SWE-Bench Mobile, arxiv.org/html/2602.09540v1 (2026-02-10), last
  checked 2026-12-17.
- **No many-hour, many-commit repository trial that sets lower-cost models
  apart was found.** The nearest is Long-Horizon Terminal-Bench: its 2.0
  results (October 2026) are 15 models on 77 terminal tasks, one trial each,
  with a 3-hour budget. The most any model solved was 36 of 77, and runs that
  never pass still keep improving for hours. It is terminal tasks, not a
  repository trial over many commits. Source: github.com/zli12321/lhtb (2.0
  results, October 2026), last checked 2026-12-17.

## Where a model stands today

Where a named model stands today on public benchmarks is not in this file:
public scores of named models age within weeks. That is the Controller's to
look up at the user's word, never unasked, the way section 2b of
`REFERENCE.md` beside this file says.

## Routemark's own record

This is the record of real delegated work on the machines Routemark's
maintainer uses, two Macs today, as `routemark report` reads it. It holds the
projects the maintainer works on and the models the maintainer chose, and
nothing else. The tasks differ from row to row, so no row is compared with
another, and the rows are in alphabetical order, never best first. When you
show it to a user, show every row in this order or none: do not pick rows by
their counts. A model that is not in the table was tried on fewer than three
tasks or not at all: its absence says nothing about it. The counts are tasks
and merged as `routemark report` counts them: a task is one piece of delegated
work that was merged or abandoned and stayed on one harness, provider and
model throughout; merged is how many of those merged. Work still in flight is
not counted, and neither is abandoned work the report sets aside: stopped by a
person, a question asked and not continued, or a run that never did work. A
row is shown where it holds at least three tasks. The record cannot show how a
model will do on your project, your stack or your kind of task: your own
`routemark report` is that, and it comes to outweigh this one as it grows.

Record read on 2026-12-17 for release 0.1.7.

| Harness | Provider | Model | Tasks | Merged |
|---|---|---|---|---|
| opencode | kimi-code-plan-global | k3 | 26 | 26 |
| opencode | kimi-code-plan-global | k3.1-pro | 31 | 31 |
| opencode | ollama-cloud | deepseek-v4-pro | 3 | 2 |
| opencode | ollama-cloud | deepseek-v4.1-flash | 17 | 14 |
| opencode | ollama-cloud | glm-5.3 | 11 | 11 |
| opencode | ollama-cloud | glm-5.3-flash | 11 | 10 |
| opencode | ollama-cloud | kimi-k3 | 34 | 26 |
| opencode | opencode | glm-5.3-flash-free | 3 | 3 |
| pi | kimi-coding | k3 | 5 | 4 |
| pi | kimi-coding | k3.1-pro | 4 | 3 |
| pi | ollama-cloud | glm-5.3 | 13 | 12 |

Not in the table: 11 more combinations with fewer than 3 tasks each, 9 tasks between them, and 14 tasks that changed harness, provider, model or effort level partway and are in no row.

What Routemark's first real runs showed about the harnesses themselves (how
usage is reported, what continuing a session saves) is in
`routemark-opencode/REPORT.md` and `routemark-prime/REPORT.md`, not repeated
here.

## What is not known

- No many-hour, many-commit repository trial that sets lower-cost models apart
  was found, for any language.
- The Flutter team's benchmark says nothing about any other maker's model or
  tool, so for Flutter and Dart this file holds no result for those.
- Prices move often enough that a number quoted today can be stale within
  weeks; this document does not carry them. Look them up when they matter, as
  the providers section says, and date what you find.
- Where a named model stands today on public benchmarks: this file does not
  carry it, as the section above on that says.
- Routemark's own record is one maintainer's work on two machines. It cannot
  show how a model does on another project, stack or kind of task, and a
  model's absence from it says nothing about that model.

## Sources

- Multi-SWE-Bench, as reported in an article on SWE-PolyBench (Amazon) — agentmarketcap.ai/blog/2026/04/10/swe-polybench-amazon-multi-language-coding-agent-benchmark (2026-04-10), last checked 2026-12-17
- ScarfBench (IBM Research) — huggingface.co/blog/ibm-research/scarfbench (2026-06-30), last checked 2026-12-17
- SWE-Bench Mobile — arxiv.org/html/2602.09540v1 (2026-02-10), last checked 2026-12-17
- Flutter Bench (the Flutter team) — flutter.dev/flutterbench/insights (run published 2026-12-10), last checked 2026-12-17
- Terminal-Bench 4.0 — codingfleet.com/blog/terminal-bench-4-leaderboard-2026 (updated 2026-11-13), last checked 2026-12-17
- Long-Horizon Terminal-Bench — github.com/zli12321/lhtb (2.0 results, October 2026), last checked 2026-12-17
- Routemark's own record — `routemark report --json` on the two Macs Routemark's maintainer uses, read 2026-12-17 for release 0.1.7
- Routemark's own real runs, 2026-09-19 — `routemark-opencode/REPORT.md`, from five real delegations through OpenCode 1.18.30 that day, on scratch projects
