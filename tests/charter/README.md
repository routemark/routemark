# Charter tests

These belong to the founder. Agents do not edit them (`.claude/settings.json`).
A failing charter test is fixed by changing the product, or by a question in
`docs/questions-for-founder.md`. Never by changing the test.

They were written by an agent on 2026-09-19 (ROU-42) and **need the founder's
review before they are trusted.**

They drive Routemark the way a user does, through its command line, with a
pretend HOME, a temporary state home and a fake harness on PATH. Two things
they rely on are deliberately **not** locked, because no requirement fixes
them:

* `tests/support/routemark_driver.py`: which commands, flags and output keys
  the tests use. When the command line changes shape, the driver changes.
* `tests/fakes/bin/opencode`: the fake harness. An adapter may teach it more of
  the real harness's behaviour.

On 2026-09-19 the tests were run against a throwaway stub: 25 of 26 passed and
the SETUP-3 tripwire correctly failed on the stub naming its harness in
`__main__.py`. So they can pass, and they can fail.

## What they pin

| File | Protects |
|---|---|
| `test_census.py` | Principle 9. Refusals before launch on an open project: **1 place** (INST-2, a state home that is not ours). Kinds of record: **3** (`used`, `runs`, `skills`) with **3** status fields (`verdict` 3 values, `attribution` 4, `diagnosis` 7). Settings a user must supply: **0** |
| `test_loop_on_open_project.py` | DISC-1, DISC-4, DECIDE-4, DELEG-2, DELEG-4, FIX-1, FIX-2, INST-3 |
| `test_project_file.py` | POL-1, POL-3, POL-5, SAFE-6, INST-2 |
| `test_source_constraints.py` | DISC-4, SETUP-3. Tripwires for an honest mistake, not proofs |

## When each turns green

The source and census checks: ROU-43. `home`, the foreign state home: ROU-43.
Project tests: ROU-44. Discovery: ROU-45 and ROU-46. Everything that
delegates: ROU-47, with diagnosis from ROU-48.

## What is not protected here

**The guarantees that come after launch have no charter test yet:** credential
scanning (SAFE-4), guarded git (SAFE-5), Controller-owned acceptance (JUDGE-2,
DELEG-6), the exact judged tree (JUDGE-1, MERGE-1), review or waiver before
merge (MERGE-2, JUDGE-5). ROU-42 was scoped to the Constraints. Whether each
guarantee gets a locked test when its module lands is question Q-9 in
`docs/questions-for-founder.md`.

The census reads the source for a class named `Refusal` and for required
environment variables. A stop dressed as something else (a bare `return 1`, a
refusal labelled with the wrong requirement) is not seen by it. The end-to-end
tests and review cover that.

The other tripwires have known gaps too. The state home may hold one
undeclared file and one undeclared directory, and the test cannot tell a
working area from a registry by its name. Two files in one sub-package could
both hard-code a harness and pass the SETUP-3 check. POL-3 is checked in the
default project file only; the starting recommendations (DECIDE-2) are the
founder's and are reviewed by reading them.

Constraints with no mechanical test:

DELEG-3 (needs runs that outlive the command), DECIDE-7, SKILL-2, MEAS-5,
OBS-3, POL-4 (beyond the census), and the second half of INST-3 (updating
Routemark keeps the track record). They are protected by review only.
