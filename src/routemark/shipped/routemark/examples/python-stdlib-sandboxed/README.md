# A worked example: a sandboxed stdlib Python task

Two files, the two halves of section 4 of the loop skill, for a small task: a
`tabs.py` that reads a ledger of who paid what and prints balances in cents.

- `task.toml` is the task contract, the visible half the delegate is given.
- `hidden.toml` is the hidden half: checks run at judgement that the delegate
  never sees. It shows how to compare exact output from a fixture, and the one
  stderr line the sandbox adds.

**Where they live on a real machine.** Copy both into your scratch directory
or `$TMPDIR`, outside the project and never under the user's home or
Routemark's home (the loop skill's rule), and rewrite them for the task at hand. Outside the project, because a file inside it is in the
delegate's copy, and Routemark stops before anything is spent. Not under
Routemark's state home (`~/.routemark`, or `ROUTEMARK_HOME` where it is set):
this folder is part of it, replaced whole, read-only, by the next
`routemark skills install`.

**How they are passed.** By path, on the delegate command:

```
routemark delegate --project <the project's directory> --task "$TMPDIR"/<project>/task.toml --hidden "$TMPDIR"/<project>/hidden.toml --began <time> --controller claude-code
```

`<time>` is when you began, ISO 8601, noted before choosing and writing the
task; `--controller` is `claude-code` or `codex`, as the loop skill names you.
Add `--harness <harness> --provider <provider> --model <model>`, all three,
only when you are not taking the delegate the record gives.

Routemark keeps its own copy of the hidden half with the run. It is never
inside the delegate's copy and never in its prompt: the delegate is given
`task`, `scope`, `acceptance` and `allowed` from the contract, with Routemark's
own paragraphs, and nothing of the hidden half.

**What a hidden check runs in.** Each command runs with `sh` in the judged
tree, at the project's root. On a sandboxed project it runs inside a sandbox
like the delegate's, with a private home and temporary folder, so a tool kept
under your home needs the project's `readable` list. Write the fixture
into the command, as this one does, rather than into a file the check would
have to leave somewhere.
