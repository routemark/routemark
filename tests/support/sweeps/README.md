# The five sweeps

Scripts beside the mutation tool (`tests/support/guarantee_mutations.py`). They **gate nothing**: pytest does
not collect them (no `test_` in a name, nothing in them is a test), no test imports them (but one:
`tests/test_summary_cheap.py` builds its small home with `large_home.small()`), and a run of the suite never
starts one. Run each **once per release**, read what it prints, and keep the result beside the
release's review (the first results are `docs/reviews/b10-2026-09-29/sweeps-baseline.md`).

They find what the fake harness and the tests cannot: the problems of the MacBook trial of 2026-09-29 were
found by a real run, and each sweep is a way to look for the next one of its kind before a user does
(`~/Reviews/routemark/experiments/macbook-trial-2026-09-29/ROOT-CAUSES.md`, "How to find the next ones").

Run them from the repository root with the project's interpreter and an ABSOLUTE `PYTHONPATH` (in a worktree
there is no `.venv`: use the main checkout's interpreter). Each prints markdown.

```
env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/false_alarms.py [ROOT ...] [--list]
env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/cost.py [--sizes 4000,16000] [--profile]
env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/truth.py [--sentences | --phases] [--docstrings]
env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/sandbox_toolchains.py [--tools node,npm]
env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/waits.py
env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/large_home.py [--profile] [--keep] [--reuse]
```

`large_home.py --fixture` also records `tests/fixtures/summary_cheap/before.json`, the two documents
`tests/test_summary_cheap.py` compares a build with. That test fails on any honest change to a summary figure;
after one, record the fixture again with this one command, check the change in it by eye, and commit it:

```
env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/large_home.py --root /private/tmp/summary-cheap-home --fixture tests/fixtures/summary_cheap/before.json
```

| script | question it answers | aim |
|---|---|---|
| `false_alarms.py` | Over real code with no secrets in it, how often does a rule that can block a merge fire, on what kind of value? Hits per 10,000 lines by kind, file type and the SHAPE of the value (a call, an attribute path, an identifier, a quoted literal, other). A value is never printed. | close to none |
| `cost.py` | On a project whose copy holds thousands of ignored dependency files and one over 5 MB, how long does each phase of delegate, judge, verdict and merge take, at two sizes of copy? A phase that is not the harness and grows with the copy is flagged; `--profile` names the functions. | nothing but the harness grows with the copy |
| `truth.py` | Which sentences in `src/routemark` promise an outcome, for a person to trace to the code that makes each true (`--sentences`)? What do `progress` and `stop` say, and what does the record hold, in each phase of a run (`--phases`)? | every promise true |
| `sandbox_toolchains.py` | Does each toolchain on this machine (node and npm through every PATH entry, python3, uv, bun, npx) run as a project check does, under the real check profile, with the user's PATH and a private HOME? The same command is run outside the box, so a tool broken in both is told from one the sandbox breaks. | nothing fails in the box that works outside without a word said |
| `large_home.py` | How long do the runs document and the summary take to build on a home the size of a real one (102 tasks, 203 attempts, Controller sessions shared by a day's tasks, Codex rollouts with a worker), the first time in a process and after, how many records each build parses, and which functions take it (`--profile`)? It builds the home under `/private/tmp/b33-B-home` with its own `HOME`, `ROUTEMARK_HOME` and `CODEX_HOME` (ROU-168; the first results are `docs/reviews/b33-2026-10-13/B-MEASUREMENTS.md`). `--index none` parses every record every build, as before the speed round's index of closed tasks; `--projects` and `--record-kb` give it the MacBook's shape (`docs/reviews/speed-2026-10-14/MEASUREMENTS.md`). | about a second for a build after the first; from the second build on, the open runs' records parsed alone |
| `waits.py` | Every place Routemark makes the Controller stop for a person: each `Refusal`, each `Problem` whose next action is a person's, and each shipped-skill sentence that tells the Controller to stop and ask; and the requirement and charter line each rests on. | each wait is a guarantee the charter names, or is removed |

What they touch. `cost.py` and `truth.py --phases` build a scratch project under `/private/tmp` with its own `HOME`
and `ROUTEMARK_HOME` and the fake harness (`tests/fakes/bin/opencode`, behind a three-line wrapper that grows the
ignored trees and stamps its start and end). No provider is called, no launcher is started (so a `stop` there is the
no-launcher kind), nothing is written under the real home, and the scratch directory is removed at the end.
`sandbox_toolchains.py` writes only under `/private/tmp` and skips, saying so, where `sandbox-exec` is not usable
(it cannot start under Codex's `workspace-write` sandbox, for one). `false_alarms.py`, `truth.py --sentences` and
`waits.py` only read.

What they are not. They are plain heuristics, and each says where: the phase of a run is read from the wrapper's
stamps, "promises an outcome" and "tells the Controller to stop and ask" are patterns on the words, and "the charter
line it rests on" is the guarantee bullet that shares the most words with the requirement (the charter names no
requirement ids). A person reads each result and confirms it. `cost.py` times a real machine, so run it when nothing
else is busy; a ratio near 1.0 means the phase does not grow with the copy.
