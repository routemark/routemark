# Starting recommendations for delegates

Date: 2026-09-19. Advice, not a rule: every number below is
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
  on its memory and processor, and the larger models in the tables below
  usually will not fit.
- **One account that reaches many models from many makers**, for example
  OpenRouter. One key, pay for what is used; a simple way to try several
  models from the tables below without an account with each maker.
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

The evidence below is public benchmark and leaderboard data, dated to when it
was published, not to when it was read. Naming a model identifies which
model was measured; it is not a recommendation to prefer its maker.

### Front end — React, TypeScript, CSS

Source: a human side-by-side preference vote on generated web apps (not a
correctness test against a spec), 2026-09-11.

| Model | Result |
|---|---|
| Kimi K3 | #3 of 127 models |
| Qwen3.8-Flash-Next | #11 of 127 |
| GLM-5.3 | top 15 of 127 |
| GLM-5.3-Flash | top 16 of 127 |
| DeepSeek V4.1 Flash | #17 of 127 |

This shows these models produce plausible, working-looking React apps from a
prompt, in a preference vote. It does not show they will correctly implement
an arbitrary front-end ticket in an existing large codebase.

### Python — well-specified, single- or few-file work

SWE-bench Verified is drawn entirely from 12 Python repositories, nearly half
of them Django — read the row below as "well-specified, few-file Python
bug-fixing," not general Python capability. Figures are vendor-reported, not
independently reproduced, 2026-07-24 to 2026-09-14.

| Model | Result |
|---|---|
| DeepSeek-V4-Pro-Max | 80.6% SWE-bench Verified |
| MiniMax M3 | 80.5% SWE-bench Verified |
| Kimi K2.6 | 80.2% SWE-bench Verified |
| Qwen3.8-Flash-Next | 62.5% SWE-bench Pro (the harder variant) |

This says nothing about open-ended feature work with no test to check
against, or about data-science/ML Python specifically.

### Java

Three independent benchmarks found the same gap, and no lower-cost model was
an exception:

- Amazon's SWE-PolyBench (2110 tasks, Java/JS/TS/Python): current models
  resolve under 10% of non-Python tasks including Java, versus 30-40% of
  Python tasks, same models (2026-04-10).
- IBM's ScarfBench (enterprise Java framework migration): under 10%
  behavioral success across every agent tested (2026-06-30).
- No lower-cost model was found with a credible, dated Java-specific score
  above roughly 60% on any real-issue benchmark; most real-issue Java
  benchmarks put every model, premium included, under 40%.

### Swift (iOS) and Flutter/Dart

The one benchmark built from a real production Swift/Objective-C codebase
found a hard ceiling for every model and harness tested, premium models
included: the best of 22 agent-model combinations reached 12% task success,
and the same model's score swung by up to 6x depending on which of four
harnesses ran it (2026-02-10). No dedicated, statistically robust Flutter/Dart
benchmark was found; the one available check is a single project scored once
per model, which is not strong enough evidence to report as a fitness result
here.

## Well-specified versus long-horizon

- **A benchmark's version matters more than the model, for terminal/agentic
  work.** Terminal-Bench 2.1 is close to saturated (most models score in the
  80s-90s); versions 3.0 and 4.0 are much harder and unsaturated (best scores
  in the 30s-40s as of 2026-09). Always check which version a score is from.
- **The harness swings a model's score as much as the model does, on
  long-horizon work.** The Swift finding above is the clearest evidence: the
  same model swung up to 6x by harness choice alone (2026-02-10). This is why
  the choice of harness and the choice of model are separate questions.
- **No dated, harness-comparable long-horizon trial isolating lower-cost
  models was found, for any language.** Everything above is a short or
  single-attempt measurement; a many-hour, many-commit trial is a gap in the
  public evidence, not a negative finding.

## What Routemark has measured itself

On 2026-09-19, five real delegations ran against OpenCode 1.18.30 and real
providers, on scratch projects with scratch state homes — one machine, a
handful of runs, not a benchmark. Full detail is in
`routemark-opencode/REPORT.md`. What they showed: usage is reported per step
and has to be summed for the whole run, not read off the last step alone;
continuing a session roughly halved the opening step's input tokens on the
same task; and by the harness's own reported cost, the same small,
well-specified edit cost roughly ninety times more on a large reasoning model
than on a small fast one. That, with Prime's ten calls of 2026-09-21
(`routemark-prime/REPORT.md`), is the entire real-run record this document can
currently draw on — everything in the tables above is public evidence
Routemark has not itself observed.

## What is not known

- The SWE-bench Verified and SWE-bench Pro figures above are vendor-reported;
  no independent reproduction was found.
- No dated, harness-comparable long-horizon (many-hour, many-commit) agentic
  trial isolating lower-cost models was found, for any language.
- No statistically robust Flutter/Dart benchmark was found.
- Prices move often enough that a number quoted today can be stale within
  weeks; this document does not carry them. Look them up when they matter, as
  the providers section says, and date what you find.
- OpenCode (five delegations on 2026-09-19, and runs since) and Prime (ten
  calls, 2026-09-21) have been run for real by Routemark, each on one machine
  and one version; every model in the tables above is public evidence, not our
  own observation.

## Sources

- LMArena WebDev/Code Arena — arena.ai/leaderboard/code/webdev (2026-09-11)
- SWE-bench Verified, vendor-aggregated — morphllm.com/best-ai-model-for-coding (2026-07-24)
- SWE-bench Pro — morphllm.com/swe-bench-pro (2026-09-14)
- SWE-PolyBench (Amazon) — agentmarketcap.ai/blog/2026/04/10/swe-polybench-amazon-multi-language-coding-agent-benchmark (2026-04-10)
- ScarfBench (IBM Research) — huggingface.co/blog/ibm-research/scarfbench (2026-06-30)
- SWE-Bench Mobile — arxiv.org/html/2602.09540v1 (2026-02-10)
- Terminal-Bench 3.0 / 4.0 — benlm.ai/benchmarks/terminal-bench-3 (2026-09-18), codingfleet.com/blog/terminal-bench-4-leaderboard-2026 (2026-09-08)
- Routemark's own real runs, 2026-09-19 — `routemark-opencode/REPORT.md`, from five real delegations through OpenCode 1.18.30 that day, on scratch projects
