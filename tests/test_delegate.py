"""DELEG-1, DELEG-3, DELEG-4, DECIDE-4, FIX-6: a task goes to a harness, and what was used is kept."""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest

from routemark import asks, judge, project
from routemark.errors import Problem, Refusal
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)
from test_project import repo  # noqa: F401

# JUDGE-5: a verdict records which harness and which model reviewed, as facts.
# Fake here, like the harness itself -- nothing in these tests reviews anything
# -- so that the tests which are NOT about those two facts need not spell them.
# The tests that are about them spell their own.
A_REVIEWING_HARNESS, A_REVIEWING_MODEL = "opencode", "fake-reviewing-model"


def contract(tmp_path, text='task = "Write a greeting."\n'):
    path = tmp_path / "task.toml"
    path.write_text(text)
    return path


@pytest.fixture
def ready(machine, repo):
    install(machine)
    project.create(repo)
    return machine, repo


def go(ready, **kwargs):
    from routemark import delegate
    machine, repo = ready
    said = []
    task = kwargs.pop("task", None) or contract(machine)  # `or`, so the default never overwrites a given file
    account = delegate.run(repo, task, "opencode", "fakeprovider", "fake-model", say=said.append, **kwargs)
    return account, said


def test_the_contract_needs_only_the_task(machine):
    from routemark import delegate
    read = delegate.read_contract(contract(machine))
    assert read == {"task": "Write a greeting.", "scope": [], "acceptance": [], "allowed": ""}


def test_a_contract_without_a_task_is_a_plain_problem(machine):
    from routemark import delegate
    with pytest.raises(Problem):
        delegate.read_contract(contract(machine, 'scope = ["src"]\n'))


def test_the_delegate_is_given_the_task_the_scope_and_the_visible_acceptance(machine):
    from routemark import delegate
    given = delegate.prompt(delegate.read_contract(contract(
        machine, 'task = "Add a greeting."\nscope = ["src/greet.py"]\nacceptance = ["pytest passes"]\nallowed = "no network"\n')))
    for words in ("Add a greeting.", "src/greet.py", "pytest passes", "no network"):
        assert words in given


def test_a_run_is_kept_with_what_was_used(ready):
    account, said = go(ready)
    machine, repo = ready
    kept = json.loads((machine / "state" / "runs" / account["run"] / "run.json").read_text())
    assert kept == account
    assert (kept["harness"], kept["version"], kept["provider"], kept["model"]) == \
        ("opencode", "999.0.0", "fakeprovider", "fake-model")
    assert kept["project"] == str(repo.resolve())
    assert kept["contract"]["task"] == "Write a greeting."
    assert kept["start_commit"] and kept["started"] and kept["ended"] and "seconds" in kept
    assert "diagnosis" not in kept
    assert any("private copy" in line for line in said), "the user was not told what is happening (OBS-3)"


def test_the_harnesss_output_is_kept_with_the_run(ready):
    account, _ = go(ready)
    assert (ready[0] / "state" / "runs" / account["run"] / "output.log").read_text().strip()


def test_real_work_is_remembered_and_a_failed_start_is_not(ready):
    from routemark import discover
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    failed, _ = go(ready)
    assert failed["exit_code"] == 1 and "diagnosis" not in failed
    assert "attribution" not in failed, "Routemark attributed a failure by itself (FIX-6)"
    assert discover.used() == []
    (machine / "bin" / "fake.conf").write_text("")
    go(ready)
    assert len(discover.used()) == 1


def test_a_model_the_harness_does_not_have_is_stated_as_the_harnesss_own_error(ready):
    """N-1: a harness's model list decides nothing, and now nothing else is guessed either.

    The real OpenCode answers a model it does not have with nothing but its
    `UnknownError: Unexpected server error`, the same words it uses for other
    things. That error is stated, as the harness's own, and the Controller reads
    it (FIX-2); `routemark try` is how a name is settled.
    """
    from routemark import delegate
    machine, repo = ready
    account = delegate.run(repo, contract(machine), "opencode", "fakeprovider",
                           "a-model-this-harness-does-not-have", say=lambda _: None)
    assert account["exit_code"] != 0 and "diagnosis" not in account
    assert account["harness_error"] == {"name": "UnknownError", "status": None,
                                        "message": "Unexpected server error. Please try again."}


def test_a_failure_whose_words_nobody_reads_is_not_attributed_by_guesswork(ready):
    (ready[0] / "bin" / "fake.conf").write_text("fail=garbage\n")
    account, _ = go(ready)
    assert account["exit_code"] == 1 and "diagnosis" not in account
    assert "attribution" not in account
    assert account["said_on_stderr"] == ["zxqv: unexpected wibble in frobnicator"]


def test_a_missing_harness_is_recorded_as_a_run_that_never_launched(machine, repo):
    project.create(repo)
    account, _ = go((machine, repo))
    assert account["harness_not_found"] is True and "diagnosis" not in account
    assert account["version"] is None and "copy" not in account


def test_a_harness_routemark_has_no_skill_for_is_a_plain_problem(ready):
    from routemark import delegate
    with pytest.raises(Problem) as problem:
        delegate.run(ready[1], contract(ready[0]), "no-such-harness", "p", "m", say=lambda _: None)
    assert "opencode" in problem.value.next_action


def test_a_later_phases_project_is_refused_before_anything_is_created(machine, repo):
    install(machine)
    project.create(repo, data_policy="declared-hosts-only")
    with pytest.raises(Refusal) as refused:
        go((machine, repo))
    assert refused.value.requirement == "POL-1"
    assert not (machine / "state").exists()


def test_two_attempts_on_the_same_project_run_side_by_side_and_neither_waits(ready):
    """DELEG-3: "Attempts on a project run side by side, each in its own private copy." """
    machine, _ = ready
    hold = machine / "hold"
    hold.write_text("both attempts keep running while this is here\n")
    (machine / "bin" / "fake.conf").write_text(f"until={hold}\n")
    results: list = []
    workers = [threading.Thread(target=lambda: results.append(go(ready))) for _ in range(2)]
    for worker in workers:
        worker.start()
    harness_log = machine / "bin" / "harness.log"
    try:
        both = wait_until(lambda: harness_log.is_file() and len(cwds_in(log_of(machine))) == 2, 60)
        assert both, "the second attempt was not started while the first was still running"
        assert len(set(cwds_in(log_of(machine)))) == 2, "the two attempts shared a private copy"
    finally:
        hold.unlink(missing_ok=True)
        for worker in workers:
            worker.join(60)
    assert len(results) == 2
    assert all("diagnosis" not in account for account, _ in results)
    assert not any("Waiting" in line for _, said in results for line in said)


def test_when_an_attempt_stops_its_copy_and_output_are_scanned_for_credentials(ready, monkeypatch):
    """SAFE-4: scanned when an attempt stops. A hit is recorded and said, never its value.

    The delegate leaves it in its copy: one the start commit already held, unchanged,
    is not what the attempt brought in (SAFE-4, 2026-09-23), and is the guarantee
    tests' to hold.
    """
    secret = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # synthetic, built here so the repository holds no literal
    _a_delegate_that_leaves_a_secret(monkeypatch, secret)
    account, said = go(ready)
    scan = account["credential_scan"]
    assert scan["complete"] is True
    assert {hit["path"] for hit in scan["hits"]} == {"settings.env"}
    assert secret not in json.dumps(account) and secret not in " ".join(said)
    assert any("credential" in line.lower() for line in said)


def test_a_clean_attempt_has_a_clean_complete_scan(ready):
    account, _ = go(ready)
    assert account["credential_scan"] == {"complete": True, "hits": [], "unscanned": [], "already_there": []}


def test_a_credential_the_harness_prints_is_found_but_its_value_is_never_kept(ready):
    """Charter guarantee: credentials do not leak into results or logs."""
    machine, _ = ready
    secret = "sk-" + "z9Y8x7W6v5U4t3S2" * 2
    noisy = machine / "bin" / "opencode"
    real = machine / "bin" / "opencode-real"
    shutil.move(noisy, real)
    noisy.write_text(f'#!/bin/sh\nif [ "$1" = run ]; then echo "401 Unauthorized: Bearer {secret}" >&2; exit 1; fi\n'
                     f'exec "{real}" "$@"\n')
    noisy.chmod(0o755)
    account, said = go(ready)
    kept = "".join(p.read_text() for p in (machine / "state" / "runs" / account["run"]).iterdir())
    assert secret not in kept and secret not in json.dumps(account) and secret not in " ".join(said)
    assert account["credential_scan"]["hits"], "the credential was removed without being reported"
    assert account["said_on_stderr"] == ["401 Unauthorized: Bearer [removed]"], account["said_on_stderr"]


def _a_delegate_that_leaves_a_secret(monkeypatch, secret: str) -> None:
    """The delegate writes a credential into its copy: brought in by the attempt, so it is a hit."""
    a_delegate_that_builds_a_venv(monkeypatch, how_many=0, and_also={"settings.env": f"API_KEY={secret}\n"})


def test_a_credential_hit_with_a_session_points_at_the_sessions_view(ready, monkeypatch):
    """SAFE-4: the harness's own session may hold the same value; it is the harness's log, not ours."""
    secret = "sk-" + "a1B2c3D4e5F6g7H8" * 2
    _a_delegate_that_leaves_a_secret(monkeypatch, secret)

    account, said = go(ready)

    assert account["session"], "the fixture harness always reports a session"
    spoken = " ".join(said)
    assert account["session"] in spoken
    assert "routemark disk --sessions" in spoken
    assert secret not in spoken


def test_a_clean_scan_says_nothing_about_a_session(ready):
    account, said = go(ready)
    assert account["credential_scan"]["hits"] == []
    assert account["session"]
    assert "routemark disk --sessions" not in " ".join(said)


def test_a_credential_hit_with_no_session_says_nothing_about_one(ready, monkeypatch):
    """A harness that reports no session id for this run has nothing to point the user at."""
    from routemark.harnesses import opencode
    secret = "sk-" + "a1B2c3D4e5F6g7H8" * 2
    _a_delegate_that_leaves_a_secret(monkeypatch, secret)
    real_read = opencode.read
    monkeypatch.setattr(opencode, "read", lambda output: {**real_read(output), "session": None})

    account, said = go(ready)

    assert account["session"] is None
    assert account["credential_scan"]["hits"]
    assert "routemark disk --sessions" not in " ".join(said)


# --- SAFE-4: what is said of an output-only hit is what is true of it --------
#
# The merge gate (judge, then merge) reads a FRESH scan of the judged tree. A
# value that was only ever in what the harness said is not in that tree and can
# never be in it, so "this blocks a merge" was not true of it. The real run of
# 2026-09-21 (docs/real-runs-2026-09-21.md, path 5) found the same key twice,
# in the file AND in the output, and that case does block -- because of the
# file. Nothing here changes what is scanned, what is recorded or what blocks:
# only the sentence.

SYNTHETIC_KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository


def fake_conf(machine, **settings):
    (machine / "bin" / "fake.conf").write_text(
        "".join(f"{name}={value}\n" for name, value in settings.items()))


def test_a_credential_only_in_what_the_harness_said_does_not_claim_to_block_a_merge(ready):
    """`final=` puts the value on the harness's stream and in no file of the result."""
    machine, _ = ready
    fake_conf(machine, final=f"Bearer {SYNTHETIC_KEY}")

    account, said = go(ready)

    where = {hit["path"] for hit in account["credential_scan"]["hits"]}
    assert where == {"(the harness's output)"}, f"the result's own files were not clean: {where}"
    spoken = " ".join(said)
    assert "blocks a merge" not in spoken and "holds the merge" not in spoken, \
        f"a value that can never reach the judged tree was said to block a merge: {said}"
    assert "in what the harness said" in spoken, said
    assert "[removed]" in spoken, "the user was not told what Routemark's own log holds instead"
    assert "routemark judge" in spoken, "the user was not told which scan is the gate"
    assert account["session"] and account["session"] in spoken, \
        "the harness's own session may still hold it, and that sentence is gone"
    assert SYNTHETIC_KEY not in spoken and SYNTHETIC_KEY not in json.dumps(account)
    kept = "".join(p.read_text() for p in (machine / "state" / "runs" / account["run"]).iterdir())
    assert SYNTHETIC_KEY not in kept
    assert "[removed]" in (machine / "state" / "runs" / account["run"] / "output.log").read_text()


def test_a_credential_in_the_result_and_in_the_output_still_blocks_a_merge(ready):
    """`echoes=` is the real run's path 5: the same value in the file and on the stream."""
    machine, _ = ready
    fake_conf(machine, echoes=f'API_KEY = "{SYNTHETIC_KEY}"')

    account, said = go(ready)

    where = {hit["path"] for hit in account["credential_scan"]["hits"]}
    assert where == {"delegate-output.txt", "(the harness's output)"}, where
    blocking = [line for line in said if "holds the merge" in line]
    assert blocking, f"the file in the result no longer blocks: {said}"
    assert all("delegate-output.txt" in line for line in blocking), blocking
    assert not any("(the harness's output)" in line for line in blocking), \
        f"what blocks is the file, not the stream it was also said on: {blocking}"
    assert any("in what the harness said" in line for line in said), \
        f"the output hit was not said as what it is: {said}"
    assert SYNTHETIC_KEY not in " ".join(said) and SYNTHETIC_KEY not in json.dumps(account)


# --- SAFE-4: what is scanned when an attempt stops is what can merge ----------
#
# The founder's rewording of 2026-09-29, after the MacBook trial: "What can merge -- the files an
# attempt leaves that the project would take in, by the ignore rules of the commit the attempt
# started from -- is scanned for credentials when an attempt stops, when it is judged, and when it
# is cleaned up." On the trial the scan when an attempt stopped walked `node_modules` and `.venv`
# for 5.1 to 5.5 minutes after every web run, set aside thousands of hits there, and called itself
# incomplete over binaries it could not read: none of it could ever merge. Before that, pilot 2
# (2026-09-20) printed ~310 lines a delegation about a `.venv/`, which were then collapsed into one.
# Now they are not read at all, by the rule `judge`'s capture uses (`copy._what_is_there`).

IGNORED_DIRECTORY = ".venv/lib/python3.13/site-packages"


def a_synthetic_secret(n: int) -> str:
    """Twenty-four mixed characters, different every time: high entropy, no literal in the tree."""
    return f"a1B2c3D4e5F6g7H8i9J0k{n:03d}"


def commit_these(machine, repo, *paths: str, force: bool = False) -> None:
    """Named apart from `commit_in` below, which is another thing and comes later in this file."""
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(machine),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    subprocess.run(["git", "add", *(["-f"] if force else []), *paths], cwd=repo, env=env, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "more"], cwd=repo, env=env, check=True)


def a_delegate_that_builds_a_venv(monkeypatch, how_many: int = 30, and_also: dict | None = None):
    """The delegate runs `uv sync`, as every delegate in pilot 2 did, and the copy gains a `.venv/`.

    The fake harness is W1's file and is not taught this here: what is being
    tested is what Routemark SAYS about a copy that holds one, so the copy is
    given one around the real launch.
    """
    from routemark import delegate as delegate_module
    launch = delegate_module._launch

    def and_then_a_venv(argv, feeding, copy, record_dir, say, **rest):
        # `feeding` is what the adapter says goes on the harness's standard
        # input: the task itself, since the task came off the command line.
        # Passed straight through -- this double is about the copy, not the launch
        # -- and so is the rest (the ask folder, OBS-4).
        answered = launch(argv, feeding, copy, record_dir, say, **rest)
        where = Path(copy) / IGNORED_DIRECTORY
        where.mkdir(parents=True, exist_ok=True)
        for n in range(how_many):
            (where / f"library{n}.py").write_text(f'token = "{a_synthetic_secret(n)}"\n')
        for name, body in (and_also or {}).items():
            somewhere = Path(copy) / name
            somewhere.parent.mkdir(parents=True, exist_ok=True)
            somewhere.write_text(body)
        return answered

    monkeypatch.setattr(delegate_module, "_launch", and_then_a_venv)


def said_one_by_one(said: list[str]) -> list[str]:
    return [line for line in said if "A credential may be in what can merge" in line
            or "A credential may be in the attempt's copy" in line]


def test_what_the_projects_own_rules_leave_out_is_not_scanned_when_an_attempt_stops(ready, monkeypatch):
    """Nothing under a `.venv/` the project ignores is read, found, recorded or said."""
    machine, repo = ready
    (repo / ".gitignore").write_text(".venv/\n")
    commit_these(machine, repo, ".gitignore")
    a_delegate_that_builds_a_venv(monkeypatch)

    account, said = go(ready)

    scan = account["credential_scan"]
    assert scan["complete"] is True
    assert scan["hits"] == [], f"what can never merge was scanned: {scan['hits'][:3]}"
    assert said_one_by_one(said) == [], said
    assert not any(".venv" in line for line in said), said


def test_a_file_the_scan_could_not_read_under_an_ignored_path_leaves_the_scan_complete(ready, monkeypatch):
    """The trial's "complete: False" came from binaries over 5 MB in `node_modules`, which cannot merge."""
    machine, repo = ready
    (repo / ".gitignore").write_text(".venv/\n")
    commit_these(machine, repo, ".gitignore")
    a_delegate_that_builds_a_venv(
        monkeypatch, how_many=3, and_also={f"{IGNORED_DIRECTORY}/big.bin": "0" * 400})
    from routemark import credentials as credentials_module
    monkeypatch.setattr(credentials_module, "MAX_SCAN_BYTES", 200)

    account, said = go(ready)

    assert account["credential_scan"]["complete"] is True, account["credential_scan"]
    assert not [line for line in said if "Could not scan" in line], said


def test_a_finding_in_what_can_merge_still_gets_its_own_line(ready, monkeypatch):
    machine, repo = ready
    (repo / ".gitignore").write_text(".venv/\n")
    commit_these(machine, repo, ".gitignore")
    a_delegate_that_builds_a_venv(
        monkeypatch, and_also={"settings.env": f'API_KEY="{a_synthetic_secret(999)}"\n'})

    account, said = go(ready)

    one_by_one = said_one_by_one(said)
    assert len(one_by_one) == 1, one_by_one
    assert "settings.env" in one_by_one[0]
    assert [hit["path"] for hit in account["credential_scan"]["hits"]] == ["settings.env"]
    assert a_synthetic_secret(999) not in " ".join(said) + json.dumps(account)


def test_a_finding_in_what_can_merge_is_said_as_what_is_true_of_it(ready, monkeypatch):
    """The merge gate is `judge`'s scan of what can merge: the line says that, and nothing it cannot keep."""
    machine, repo = ready
    a_delegate_that_builds_a_venv(
        monkeypatch, how_many=0, and_also={"settings.env": f'API_KEY="{a_synthetic_secret(996)}"\n'})

    account, said = go(ready)

    (line,) = said_one_by_one(said)
    assert "until you have looked at it" not in line, line
    assert "routemark judge" in line and "what can merge" in line, line


def test_a_path_the_start_commit_tracked_is_scanned_however_the_rules_read(ready, monkeypatch):
    """`Ignored` never drops a tracked path: it can merge, so it is scanned."""
    machine, repo = ready
    (repo / ".gitignore").write_text(".venv/\n")
    (repo / ".venv").mkdir()
    (repo / ".venv" / "ours.py").write_text(f'token = "{a_synthetic_secret(998)}"\n')
    commit_these(machine, repo, ".gitignore", ".venv/ours.py", force=True)
    # The delegate changes the tracked file's value: brought in, so it is a finding
    # to say. Left unchanged it would be already there and said as a fact (SAFE-4).
    a_delegate_that_builds_a_venv(
        monkeypatch, and_also={".venv/ours.py": f'token = "{a_synthetic_secret(997)}"\n'})

    account, said = go(ready)

    one_by_one = said_one_by_one(said)
    assert len(one_by_one) == 1, one_by_one
    assert ".venv/ours.py" in one_by_one[0]
    assert [hit["path"] for hit in account["credential_scan"]["hits"]] == [".venv/ours.py"]


def test_with_no_ignore_rules_at_all_everything_in_the_copy_can_merge_and_is_scanned(ready, monkeypatch):
    a_delegate_that_builds_a_venv(monkeypatch, how_many=3)

    account, said = go(ready)

    assert len(said_one_by_one(said)) == 3
    assert len(account["credential_scan"]["hits"]) == 3


def test_when_the_rules_cannot_be_read_the_whole_copy_is_scanned(ready, monkeypatch):
    """Never less than before without a rule to read: a start that cannot be read leaves nothing out."""
    machine, repo = ready
    (repo / ".gitignore").write_text(".venv/\n")
    commit_these(machine, repo, ".gitignore")
    a_delegate_that_builds_a_venv(monkeypatch, how_many=3)
    from routemark import copy as copy_module

    def unreadable(*_args, **_kwargs):
        raise OSError("the repository has gone")

    monkeypatch.setattr(copy_module, "rules_at", unreadable)

    account, said = go(ready)

    assert len(account["credential_scan"]["hits"]) == 3, account["credential_scan"]


def test_a_file_in_what_can_merge_that_could_not_be_scanned_is_still_said_in_full(ready, monkeypatch):
    """"Could not scan X" is not a finding: an incomplete scan of what can merge stays loud."""
    machine, repo = ready
    (repo / ".gitignore").write_text(".venv/\n")
    commit_these(machine, repo, ".gitignore")
    a_delegate_that_builds_a_venv(monkeypatch, how_many=3, and_also={"big.bin": "0" * 400})
    from routemark import credentials as credentials_module
    monkeypatch.setattr(credentials_module, "MAX_SCAN_BYTES", 200)

    account, said = go(ready)

    missed = [line for line in said if "Could not scan" in line]
    assert len(missed) == 1, missed
    assert "big.bin" in missed[0] and "The scan is not complete." in missed[0]
    assert account["credential_scan"]["complete"] is False


# --- JUDGE-2: the hidden half of acceptance ----------------------------------


def hidden_file(tmp_path, text='commands = ["test -f delegate-output.txt"]\n'):
    path = tmp_path / "hidden.toml"
    path.write_text(text)
    return path


def test_the_hidden_acceptance_is_kept_with_the_run_and_never_in_the_copy(ready):
    """JUDGE-2: kept outside the delegate's copy, and never in what the delegate is given."""
    machine, _ = ready
    secret_command = "grep -q 'the phrase the delegate is not told' README.md"
    account, _ = go(ready, hidden=hidden_file(machine, f'commands = ["{secret_command}"]\n'))
    kept = machine / "state" / "runs" / account["run"] / "hidden.toml"
    assert secret_command in kept.read_text()
    inside_the_copy = [p for p in Path(account["copy"]).rglob("*") if p.is_file()]
    assert not [p for p in inside_the_copy if secret_command in p.read_bytes().decode("utf-8", "replace")]
    assert secret_command not in machine.joinpath("bin", "harness.log").read_text()
    assert secret_command not in json.dumps(account)


def test_on_an_open_project_the_user_is_told_the_hidden_part_is_out_of_the_way_not_out_of_reach(ready):
    """JUDGE-2 says Routemark must say so. OBS-3: never silent."""
    machine, _ = ready
    _, said = go(ready, hidden=hidden_file(machine))
    spoken = " ".join(said).lower()
    assert "out of the way" in spoken and "out of reach" in spoken


def test_no_hidden_file_is_kept_when_none_was_given(ready):
    account, said = go(ready)
    assert not (ready[0] / "state" / "runs" / account["run"] / "hidden.toml").exists()
    assert not any("out of reach" in line for line in said)


def test_a_hidden_file_that_says_nothing_runnable_is_a_plain_problem(ready):
    machine, _ = ready
    with pytest.raises(Problem):
        go(ready, hidden=hidden_file(machine, 'commands = "not a list"\n'))
    with pytest.raises(Problem):
        go(ready, hidden=hidden_file(machine, "this is not toml at all\n"))


def test_a_credential_written_into_the_task_is_not_kept_with_the_run(ready):
    machine, _ = ready
    secret = "sk-" + "q1W2e3R4t5Y6u7I8" * 2
    account, _ = go(ready, task=contract(machine, f'task = "Deploy using the key {secret} and report."\n'))
    kept = (machine / "state" / "runs" / account["run"] / "run.json").read_text()
    assert secret not in kept
    assert "Deploy using the key" in kept


def test_a_hidden_acceptance_inside_the_project_directory_is_a_loud_problem(ready):
    """JUDGE-2: hidden means the delegate's copy does not have it.

    A file inside the project directory is copied into the copy along with
    everything else the start commit holds, so "hidden" there is not hidden at
    all. It is the Controller's own mistake, loud and retryable, not a refusal.
    """
    machine, repo = ready
    inside = hidden_file(repo)
    with pytest.raises(Problem) as raised:
        go(ready, hidden=inside)
    assert "outside the project directory" in raised.value.next_action
    assert not (machine / "state" / "runs").exists(), "a run was recorded before the mistake was caught"


def test_a_hidden_acceptance_that_is_a_link_into_the_project_is_a_loud_problem(ready):
    """Both paths are resolved, so a name from outside that leads back in does not get round it."""
    machine, repo = ready
    inside = hidden_file(repo)
    pointer = machine / "looks-outside.toml"
    pointer.symlink_to(inside)
    with pytest.raises(Problem):
        go(ready, hidden=pointer)


def test_a_hidden_acceptance_beside_the_project_is_fine(ready):
    """The control. A check that refuses every hidden file is not a check."""
    machine, _ = ready
    account, _ = go(ready, hidden=hidden_file(machine))
    assert (machine / "state" / "runs" / account["run"] / "hidden.toml").is_file()


# --- MERGE-1: where the attempt started, in the real repository --------------


def test_the_run_records_the_real_repositorys_branch_at_the_start(ready):
    """MERGE-1: "The target must still be where the attempt started."

    The copy's own branch name is not the target: a detached HEAD in the real
    repository still gets one, so a merge reading it would move a branch the
    user never worked on. What the target is has to come from the real
    repository, at the moment the attempt started.
    """
    machine, repo = ready
    account, _ = go(ready)
    on = subprocess.run(["git", "symbolic-ref", "HEAD"], cwd=repo, capture_output=True, text=True)
    assert account["target_branch"] == on.stdout.strip()
    assert account["target_branch"].startswith("refs/heads/")


def test_a_detached_head_in_the_real_repository_records_no_branch(ready):
    """There is nothing to move, and the merge says so rather than guessing one.

    The copy is still made on a branch of its own to work on, which
    `tests/test_copy.py::test_a_detached_head_still_gets_a_named_branch` asks.
    The record no longer says which, and never needed to.
    """
    machine, repo = ready
    subprocess.run(["git", "checkout", "-q", "--detach"], cwd=repo, check=True, capture_output=True)
    account, _ = go(ready)
    assert account["target_branch"] is None
    assert "branch" not in account


# --- DELEG-7, DELEG-8: a new attempt that is given the review's findings -----


FINDINGS = (("the greeting is not capitalised", True), ("no test for the empty name", False))


def reviewed(ready, verdict="fail", findings=FINDINGS, **kwargs):
    """One attempt, captured and reviewed, so there is something to send back."""
    from routemark import judge
    account, _ = go(ready, **kwargs)
    found = judge.capture(account["run"], say=lambda _: None)
    if verdict is not None:
        judge.record_verdict(account["run"], verdict, "controller: a-reviewer",
                             [{"text": text, "blocking": blocking} for text, blocking in findings],
                             tree=found["tree"], say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)
    return account


def again(ready, previous, harness="opencode", provider="fakeprovider", model="fake-model", **kwargs):
    from routemark import delegate
    _, repo = ready
    said: list[str] = []
    account = delegate.run(repo, kwargs.pop("task", None), harness, provider, model,
                           say=said.append, after=previous["run"], **kwargs)
    return account, said


def work_of(machine, run_id) -> Path:
    return machine / "state" / "work" / run_id


def record_of(machine, run_id) -> dict:
    return json.loads((machine / "state" / "runs" / run_id / "run.json").read_text())


def log_of(machine) -> str:
    return (machine / "bin" / "harness.log").read_text()


def test_the_findings_are_what_the_delegate_is_given_with_the_task_for_reference(machine):
    from routemark import delegate
    given = delegate.findings_prompt(
        {"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""},
        {"verdict": "fail", "findings": [{"text": "not capitalised", "blocking": True},
                                         {"text": "no empty-name test", "blocking": False}]})
    assert "1." in given and "2." in given
    assert "not capitalised" in given and "no empty-name test" in given
    assert given.index("not capitalised") < given.index("Add a greeting.")  # findings first, task for reference
    marked = [line for line in given.splitlines() if "not capitalised" in line][0]
    assert "block" in marked.lower()
    assert "block" not in [line for line in given.splitlines() if "no empty-name" in line][0].lower()


def test_each_prompt_a_fresh_copy_can_be_given_says_whether_the_copy_starts_with_the_last_attempts_work():
    """DELEG-8: "the new attempt is given the findings and what the last attempt changed". The paths
    are said the same way in all three prompts, with what is true of the copy: it starts with that
    work, or, as before, it does not have it."""
    from routemark import delegate
    task = {"task": "Add a greeting.", "scope": [], "acceptance": [], "allowed": ""}
    review = {"verdict": "fail", "findings": [{"text": "not capitalised", "blocking": True}]}
    moved = {"from": "a" * 40, "to": "b" * 40}
    landed = {"commits": ["bbbbbbb it landed"], "more_commits": 0, "paths": ["landed.txt"], "more_paths": 0}
    for in_the_copy, words in ((False, "does not have"), (True, "starts with")):
        said = f"What your last attempt changed, which this copy {words}:\n- greet.py\n\nThe task, for reference:"
        for given in (
                delegate.findings_prompt(task, review, ["greet.py"], in_the_copy=in_the_copy),
                delegate.instruction_prompt(task, None, "Go on.", ["greet.py"], in_the_copy=in_the_copy),
                delegate.catch_up_prompt(task, moved, landed, "refs/heads/main", fresh=not in_the_copy,
                                         changed=["greet.py"], in_the_copy=in_the_copy)):
            assert said in given, given
    for as_before in (delegate.findings_prompt(task, review, ["greet.py"]),
                      delegate.instruction_prompt(task, None, "Go on.", ["greet.py"]),
                      delegate.catch_up_prompt(task, moved, landed, "refs/heads/main", fresh=True, changed=["greet.py"])):
        assert "What your last attempt changed, which this copy does not have:\n- greet.py" in as_before


def cwds_in(log: str) -> list[str]:
    """Where the harness was started, once per launch, as the harness itself saw it."""
    return [line[4:] for line in log.splitlines() if line.startswith("cwd=")]


def test_a_resumed_attempt_continues_the_same_session_in_the_one_copy_at_the_one_path(ready):
    """DELEG-8, and the trap a real run found: a session belongs to the directory it began in.

    The copy of a chain keeps the FIRST run's id for the whole chain and is
    never renamed, so the path the harness is started in is the same one it
    was started in the first time. The fake refuses to continue a session
    anywhere else, exactly as the real OpenCode 1.18.30 did.
    """
    machine, _ = ready
    first = reviewed(ready)
    assert first["session"], "the first attempt kept no session id to continue"
    started_in = cwds_in(log_of(machine))
    before = len(log_of(machine))
    second, said = again(ready, first)

    assert second["resumed"] is True and second["after"] == first["run"]
    log = log_of(machine)[before:]
    assert f"session={first['session']}" in log, "the session was not continued"
    # The one assertion this redesign exists for: the same path, before and after.
    assert cwds_in(log) == started_in == [str(work_of(machine, first["run"]).resolve())]
    assert Path(second["copy"]).resolve() == work_of(machine, first["run"]).resolve()
    assert not work_of(machine, second["run"]).exists(), "a second copy was made under the new run's id"
    assert "the greeting is not capitalised" in log, "the delegate was not given the findings"
    assert any("continu" in line.lower() for line in said), said


def test_a_first_attempt_records_its_own_id_as_the_copy_it_worked_in(ready):
    """`copy_of` is a fact on every run: which run's directory holds its copy."""
    machine, _ = ready
    account, _ = go(ready)
    assert account["copy_of"] == account["run"]
    assert record_of(machine, account["run"])["copy_of"] == account["run"]


def test_the_resumed_run_says_which_copy_it_used_and_the_earlier_run_says_who_took_it(ready):
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    assert record_of(machine, second["run"])["copy"] == str(work_of(machine, first["run"]).resolve())
    assert record_of(machine, second["run"])["copy_of"] == first["run"]
    assert record_of(machine, first["run"])["resumed_as"] == second["run"]


def commit_in(machine, repo, name, text="the user moved on\n") -> str:
    env = {"PATH": "/usr/bin:/bin", "HOME": str(machine), "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    (repo / name).write_text(text)
    subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", name], cwd=repo, env=env, check=True, capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


def test_a_chain_keeps_the_first_attempts_start_commit_and_target_branch(ready):
    """MERGE-1: "where the attempt started" is where the FIRST attempt started.

    The real repository is moved on BEFORE the second attempt, so "carried from
    the first run" and "worked out again from HEAD" are two different answers
    and the test can tell them apart.
    """
    machine, repo = ready
    first = reviewed(ready)
    moved_on = commit_in(machine, repo, "moved-on.txt")
    assert moved_on != first["start_commit"], "the real repository did not move"
    second, _ = again(ready, first)
    assert second["resumed"] is True
    assert second["start_commit"] == first["start_commit"] != moved_on
    assert second["target_branch"] == first["target_branch"]
    assert not (Path(second["copy"]) / "moved-on.txt").exists(), "the copy was remade from HEAD"


def test_the_only_branch_on_a_record_is_the_one_the_merge_needs(ready):
    """The private copy's own branch name is not kept on a record (founder, 2026-09-21).

    A copy is still made on a branch of its own, and `copy.make` still says
    which: `tests/test_copy.py` asks that. The record does not, because nothing
    in Routemark ever read it. What the merge does need is `target_branch`, the
    branch in the REAL repository the attempt started from, which is a
    different fact and stays.

    Asked of a first attempt and of an attempt carrying one on, because the
    second used to copy the field forward out of the first rather than write
    its own, so a removal that missed one of the two would show here.
    """
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    for attempt in (first, second):
        assert "branch" not in attempt
        assert "branch" not in record_of(machine, attempt["run"])
        assert attempt["target_branch"].startswith("refs/heads/"), \
            "the branch the merge needs went with the one it does not"
    assert second["target_branch"] == first["target_branch"]


def test_a_record_that_still_carries_a_branch_is_read_the_way_it_always_was(ready):
    """Every record an older home wrote has the field, and reading one must not trip.

    Taking a field out changes what an upgraded home holds against what an
    older one wrote. The question is not whether Routemark writes `branch` any
    more -- the test above asks that -- but whether it still reads a record
    that has it, which every record in a home from before today does.
    """
    from routemark import judge, progress, report
    machine, repo = ready
    account, _ = go(ready)
    kept = record_of(machine, account["run"])
    assert "branch" not in kept, "this plants the field, so it must not already be there"
    kept["branch"] = "refs/heads/routemark/what-an-older-home-wrote"
    (machine / "state" / "runs" / account["run"] / "run.json").write_text(json.dumps(kept))

    found = judge.capture(account["run"], say=lambda _: None)
    assert found["tree"] and found["start_commit"] == account["start_commit"]
    told = progress.read(account["run"])
    assert told["run"] == account["run"] and progress.said(told)
    shown = report.report(repo)
    assert account["run"] in json.dumps(shown) and report.said(shown)


def test_a_third_attempt_continues_the_chain_in_the_one_copy(ready):
    """A chain of three: one copy, one path, one session, and all three say the same id."""
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    review_again(second)
    before = len(log_of(machine))
    third, _ = again(ready, second)
    assert third["resumed"] is True and third["after"] == second["run"]
    assert third["start_commit"] == first["start_commit"]
    # Only private copies are named by a run id alone; a judgement's store and
    # its export sit beside them under the same id with a suffix.
    copies = sorted(p.name for p in (machine / "state" / "work").iterdir()
                    if p.is_dir() and judge.RUN_ID.fullmatch(p.name))
    assert copies == [first["run"]], f"the chain does not have exactly one copy: {copies}"
    assert Path(third["copy"]).resolve() == work_of(machine, first["run"]).resolve()
    # A chain of three all say the same id, which is the first run's.
    assert [record_of(machine, run["run"])["copy_of"] for run in (first, second, third)] == \
        [first["run"]] * 3
    log = log_of(machine)
    assert cwds_in(log) == [str(work_of(machine, first["run"]).resolve())] * 3
    assert f"session={first['session']}" in log[before:], "the third attempt started a new session"


def review_again(account, verdict="fail", findings=FINDINGS):
    from routemark import judge
    found = judge.capture(account["run"], say=lambda _: None)
    judge.record_verdict(account["run"], verdict, "controller: a-reviewer",
                         [{"text": text, "blocking": blocking} for text, blocking in findings],
                         tree=found["tree"], say=lambda _: None, harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL)


def test_the_harness_provider_and_model_default_to_the_previous_runs_and_may_be_changed(ready):
    """DECIDE-4: the choice is per task, so a retry may change it."""
    first = reviewed(ready)
    second, _ = again(ready, first, harness=None, provider=None, model=None)
    assert (second["harness"], second["provider"], second["model"]) == \
        ("opencode", "fakeprovider", "fake-model")
    review_again(second)
    third, _ = again(ready, second, model="fake-model-two")
    assert third["model"] == "fake-model-two" and third["resumed"] is True


# --- the fresh path, and why it was taken (principle 3) ----------------------


def edit_record(machine, run_id, **fields) -> None:
    """Put a run's record into a shape a real machine reaches but this test cannot drive it to."""
    where = machine / "state" / "runs" / run_id / "run.json"
    kept = json.loads(where.read_text())
    kept.update(fields)
    where.write_text(json.dumps(kept, indent=2) + "\n")


def test_a_previous_run_with_no_session_gets_a_fresh_copy_and_the_user_is_told_why(ready):
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)
    second, said = again(ready, first)
    assert second["resumed"] is False and second["after"] == first["run"]
    assert Path(second["copy"]).resolve() == work_of(machine, second["run"]).resolve()
    assert work_of(machine, first["run"]).is_dir(), "the earlier copy was taken away all the same"
    spoken = " ".join(said).lower()
    assert "fresh" in spoken and "session" in spoken


def test_a_different_harness_gets_a_fresh_copy(ready):
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], harness="some-other-harness")
    second, said = again(ready, first, harness="opencode")
    assert second["resumed"] is False
    assert any("harness" in line.lower() and "fresh" in line.lower() for line in said), said


def test_a_harness_that_cannot_continue_a_session_gets_a_fresh_copy(ready, monkeypatch):
    """The adapter contract's way of saying so: `command` does not take a session."""
    from routemark.harnesses import opencode
    machine, _ = ready
    first = reviewed(ready)
    monkeypatch.setattr(opencode, "command", lambda executable, task, provider, model: (
        [executable, "run", "--model", f"{provider}/{model}", "--format", "json"], task))
    second, said = again(ready, first)
    assert second["resumed"] is False
    assert any("fresh" in line.lower() for line in said), said


def test_a_copy_that_is_no_longer_there_gets_a_fresh_one(ready):
    machine, _ = ready
    first = reviewed(ready)
    shutil.rmtree(work_of(machine, first["run"]))
    second, said = again(ready, first)
    assert second["resumed"] is False
    assert any("copy" in line.lower() and "fresh" in line.lower() for line in said), said


def _the_retry_for_a_checks_file_under_the_wrong_name(ready, first, **kwargs) -> str:
    machine, _ = ready
    checks_txt = machine / "checks.txt"
    checks_txt.write_text('commands = ["true"]\n')
    with pytest.raises(Problem) as raised:
        again(ready, first, hidden=checks_txt, **kwargs)
    return raised.value.next_action


def test_the_retry_for_a_checks_file_under_the_wrong_name_keeps_new_session_as_typed(ready):
    """Triage 18 of round 0.1.0b33 (Codex), his yes: the retry printed when a hidden checks file needs
    renaming is the command as typed, so an explicit `--new-session` stays on it; and D2's line, the
    same without its session, does not follow a command that already sheds it."""
    first = reviewed(ready)
    fix = _the_retry_for_a_checks_file_under_the_wrong_name(ready, first, new_session=True)
    command = fix.split("`")[1]
    assert f"--after {first['run']}" in command and command.endswith(" --new-session"), fix
    assert "The same without its session" not in fix, fix


def test_the_retry_for_a_checks_file_under_the_wrong_name_is_followed_by_the_same_without_its_session(ready):
    """DELEG-8, MEAS-9 (D2's line, his A of 2026-10-13): where the session's size is known, the retry
    is followed by the same command with `--new-session`, as every other printed `--after` command is."""
    from routemark import progress
    machine, _ = ready
    first = reviewed(ready)
    fix = _the_retry_for_a_checks_file_under_the_wrong_name(ready, first)
    command = fix.split("`")[1]
    assert f"--after {first['run']}" in command and "--new-session" not in command, fix
    line = progress.without_its_session_said(record_of(machine, first["run"]), command)
    assert line is not None, "the fake's run should carry a session and its size"
    assert fix.endswith(f"delegate again: `{command}`. {line}"), fix


def test_a_fresh_attempt_is_given_the_findings_and_what_the_last_attempt_changed(ready):
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)
    before = len(log_of(machine))
    second, _ = again(ready, first)
    log = log_of(machine)[before:]
    assert "the greeting is not capitalised" in log
    assert "delegate-output.txt" in log, "the delegate was not told what the last attempt changed"


def as_a_fresh_copy_was_always_said(run_id: str, given: str = "the findings") -> str:
    """The line for a fresh copy with nothing to start it with: the words it had before 2026-10-08."""
    return (f"A fresh private copy of the project's current HEAD, because run {run_id} kept no session id to "
            f"continue. A fresh attempt costs more: the delegate is given {given} and what the last attempt "
            "changed, and pays again to learn the rest of the task.")


def test_a_fresh_attempt_with_no_judged_result_to_start_with_starts_from_the_projects_current_head(ready):
    """As it always did, in the words it always had: the last attempt's judged result is gone from
    Routemark's own store for the run, so there is nothing to start the fresh copy with. Never a stop."""
    machine, repo = ready
    fake_conf(machine, writes="first.txt")
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)
    shutil.rmtree(machine / "state" / "work" / f"{first['run']}.git")
    commit_in(machine, repo, "moved-on.txt", "newer work\n")
    fake_conf(machine, writes="second.txt")
    before = len(log_of(machine))
    second, said = again(ready, first)
    assert second["start_commit"] != first["start_commit"]
    assert (Path(second["copy"]) / "moved-on.txt").is_file()
    assert not (Path(second["copy"]) / "first.txt").exists()
    assert as_a_fresh_copy_was_always_said(first["run"]) in said, said
    assert "What your last attempt changed, which this copy does not have:\n- first.txt" in log_of(machine)[before:]


def test_a_result_that_could_not_be_written_out_is_never_handed_over_half_written(ready, monkeypatch):
    """Whatever stops the judged result being laid over the fresh copy, the attempt goes ahead as it
    always did, in a copy without that work, and is told so: the copy it was half written into is
    taken away, not handed to a delegate as if it were the result."""
    from routemark import copy as copy_module
    machine, _ = ready
    fake_conf(machine, writes="first.txt")
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)

    def half_written(copy_dir, _store, _tree):
        (Path(copy_dir) / "half-a-result.txt").write_text("part of what was judged\n")
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(copy_module, "lay_over", half_written)
    fake_conf(machine, writes="second.txt")
    before = len(log_of(machine))
    second, said = again(ready, first)
    assert second["resumed"] is False and second["exit_code"] == 0
    held = sorted(path.name for path in Path(second["copy"]).iterdir() if path.name != ".git")
    assert held == ["README.md", "second.txt"], f"a copy the result was half written into was handed over: {held}"
    assert as_a_fresh_copy_was_always_said(first["run"]) in said, said
    assert "which this copy does not have:" in log_of(machine)[before:]


@pytest.mark.parametrize("which", ["the judged tree", "the start commit"])
def test_an_id_out_of_a_record_that_is_not_one_is_never_handed_to_git(ready, monkeypatch, which):
    """The tree a run was judged as and the commit it started from are read out of its record, and a
    record is written by whoever last wrote it. Neither goes onto a git command line unless it has
    the shape of an id; the attempt then goes ahead as it always did."""
    from routemark import copy as copy_module
    from routemark import delegate
    machine, repo = ready
    first = reviewed(ready)
    kept = record_of(machine, first["run"])
    not_an_id = "--not-an-id"
    if which == "the judged tree":
        kept["judgement"]["tree"] = not_an_id
    else:
        kept["start_commit"] = not_an_id
    asked: list[list[str]] = []
    real_run = copy_module._run

    def watched(args, **more):
        asked.append(list(args))
        return real_run(args, **more)

    monkeypatch.setattr(copy_module, "_run", watched)
    made = delegate._a_fresh_copy_of_the_judged_result(first["run"], kept, repo, machine / "a-fresh-copy", None, judge)
    assert made is None
    assert not [args for args in asked if any(not_an_id in str(word) for word in args)], asked
    assert not (machine / "a-fresh-copy").exists()


def test_a_start_commit_that_is_no_longer_in_the_project_leaves_the_attempt_as_it_always_was(ready):
    """The judged result is a change against the commit the last attempt started from. With that
    commit gone from the project there is nothing to stand the result on, and it is never a stop."""
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None, start_commit="0" * 40)  # the shape of an id, and no commit
    second, said = again(ready, first)
    assert second["resumed"] is False and second["exit_code"] == 0
    assert second["start_commit"] != "0" * 40, "the fresh copy was not made from where the project is"
    assert as_a_fresh_copy_was_always_said(first["run"]) in said, said
    copies = sorted(path.name for path in (machine / "state" / "work").iterdir()
                    if path.is_dir() and judge.RUN_ID.fullmatch(path.name))
    assert copies == sorted([first["run"], second["run"]]), f"a copy that could not be finished was left: {copies}"


def test_a_judged_result_that_is_gone_costs_no_copy_made_and_thrown_away(ready, monkeypatch):
    """A copy is the whole project, cloned. With no store to read the result from, none is made for it."""
    from routemark import copy as copy_module
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)
    shutil.rmtree(machine / "state" / "work" / f"{first['run']}.git")
    made: list = []
    real_make = copy_module.make

    def counted(*args, **more):
        made.append(more.get("at"))
        return real_make(*args, **more)

    monkeypatch.setattr(copy_module, "make", counted)
    again(ready, first)
    assert made == [None], f"copies were made at {made}: one for a result that could not be read"


def test_a_link_standing_where_a_runs_store_should_be_is_not_read_as_its_judged_result(ready):
    """The store is derived from the state home and the run's id. On an open project a delegate can
    reach the state home, and a link named like the store leads wherever its author chose."""
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)
    store = machine / "state" / "work" / f"{first['run']}.git"
    store.rename(machine / "somewhere-else.git")
    store.symlink_to(machine / "somewhere-else.git")
    second, said = again(ready, first)
    assert as_a_fresh_copy_was_always_said(first["run"]) in said, said


def test_a_fresh_attempt_that_starts_with_the_judged_result_stands_where_the_last_attempt_started(ready):
    """DELEG-8 (the founder, 2026-10-07): the fresh copy starts with the judged result's files, so it
    stands on the commit that result is a change against, as the chain's own copy would. Laid over
    where the project is NOW, the result's whole files would take back what landed since; a merge
    after the branch has moved is DELEG-3's, as for any chain."""
    machine, repo = ready
    fake_conf(machine, writes="first.txt")
    first = reviewed(ready)
    edit_record(machine, first["run"], session=None)
    commit_in(machine, repo, "moved-on.txt", "newer work\n")
    fake_conf(machine, writes="second.txt")
    second, _ = again(ready, first)
    assert second["resumed"] is False
    assert second["start_commit"] == first["start_commit"]
    assert second["target_branch"] == first["target_branch"]
    assert (Path(second["copy"]) / "first.txt").read_text() == "written by the fake delegate\n", \
        "the fresh copy does not start with what the last attempt was judged as"
    assert not (Path(second["copy"]) / "moved-on.txt").exists(), "the judged result was laid over a later commit"


# --- a new session on purpose (DELEG-8, the founder's A of 2026-10-13) --------


def as_a_new_session_is_said(run_id: str, where) -> str:
    """The line for a continuation that starts a new session in the chain's copy, as asked."""
    return (f"Carrying run {run_id} on in a new session, in the chain's private copy at {where}, as asked. The "
            "delegate is given the findings and what the last attempt changed, and reads the task again.")


def test_a_new_session_on_a_continuation_starts_in_the_chains_copy_without_the_old_session(ready):
    """`--new-session`: the same copy, the same task, a new harness session, the findings and the changes."""
    machine, _ = ready
    fake_conf(machine, writes="first.txt")
    first = reviewed(ready)
    assert first["session"], "the first attempt kept no session id"
    chains_copy = work_of(machine, first["run"]).resolve()
    before = len(log_of(machine))
    fake_conf(machine, writes="second.txt")
    second, said = again(ready, first, new_session=True)

    log = log_of(machine)[before:]
    # Started in THE chain's copy, at the one path, and never handed the old session.
    assert cwds_in(log) == [str(chains_copy)], log
    started = [line for line in log.splitlines() if line.startswith("args=")]
    assert len(started) == 1 and "--session" not in started[0], started
    [minted] = [line[len("session="):] for line in log.splitlines() if line.startswith("session=")]
    assert minted != first["session"], "the harness carried the old session on"
    # The harness's own record of its sessions: the new one, made in the chain's copy.
    assert f"{minted} {chains_copy}" in (machine / "bin" / "sessions").read_text().splitlines()
    assert Path(second["copy"]).resolve() == chains_copy
    assert not work_of(machine, second["run"]).exists(), "a fresh copy was made under the new run's id"
    # The copy still holds the last attempt's work, and this attempt's went in beside it.
    assert (chains_copy / "first.txt").is_file() and (chains_copy / "second.txt").is_file()
    # The findings, and what the last attempt changed, which this copy has.
    assert "the greeting is not capitalised" in log, "the delegate was not given the findings"
    assert "What your last attempt changed, which this copy starts with:\n- first.txt" in log, log
    # The fact on the run, beside `resumed`.
    assert second["resumed"] is False and second["new_session"] is True
    kept = record_of(machine, second["run"])
    assert kept["new_session"] is True and kept["resumed"] is False and kept["after"] == first["run"]
    assert kept["copy_of"] == first["run"] and kept["session"] == minted
    assert record_of(machine, first["run"])["resumed_as"] == second["run"]
    # Said once, where the resumed line is said; neither the resumed line nor the fresh copy's.
    assert said.count(as_a_new_session_is_said(first["run"], chains_copy)) == 1, said
    assert not any(line.startswith(f"Continuing run {first['run']}'s session") for line in said), said
    assert not any(line.startswith("A fresh private copy") for line in said), said


def test_a_new_session_whose_chains_copy_is_gone_takes_the_fresh_copy_and_says_why(ready):
    machine, _ = ready
    first = reviewed(ready)
    shutil.rmtree(work_of(machine, first["run"]))
    second, said = again(ready, first, new_session=True)
    assert second["resumed"] is False and second["new_session"] is False
    assert Path(second["copy"]).resolve() == work_of(machine, second["run"]).resolve()
    assert any(line.startswith("A fresh private copy of ") and "is no longer there" in line for line in said), said
    assert not any(line.startswith("Carrying run ") for line in said), said


def test_a_new_session_for_a_different_harness_takes_the_fresh_copy_and_says_why(ready):
    machine, _ = ready
    first = reviewed(ready)
    edit_record(machine, first["run"], harness="some-other-harness")
    second, said = again(ready, first, harness="opencode", new_session=True)
    assert second["resumed"] is False and second["new_session"] is False
    assert Path(second["copy"]).resolve() == work_of(machine, second["run"]).resolve()
    assert any(line.startswith("A fresh private copy of ") and "different delegate's memory" in line
               for line in said), said


def test_without_the_flag_every_continuation_says_it_took_no_new_session(ready):
    """The default stays the resumed session, and the fact is on every continuation."""
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    assert second["resumed"] is True and second["new_session"] is False
    assert record_of(machine, second["run"])["new_session"] is False
    review_again(second)
    edit_record(machine, second["run"], session=None)
    third, _ = again(ready, second)
    assert third["resumed"] is False and third["new_session"] is False


def test_a_first_attempt_carries_neither_fact(ready):
    account, _ = go(ready)
    assert "new_session" not in account and "resumed" not in account


def test_the_resumed_line_says_every_step_sends_the_session_again(ready):
    """The stale "pays nothing to relearn the task" is gone from the one place it was said (DELEG-8 reworded)."""
    machine, _ = ready
    first = reviewed(ready)
    _, said = again(ready, first)
    [line] = [line for line in said if line.startswith(f"Continuing run {first['run']}'s session ")]
    assert line.endswith(f" in the chain's private copy at {work_of(machine, first['run']).resolve()}, which is "
                         "where that session began and so the only place it can go on. The delegate keeps what "
                         "it has already read; every step of this attempt sends all of that again (DELEG-8)."), line
    assert "relearn" not in line


def test_the_command_line_starts_a_new_session_on_a_continuation(ready, capsys):
    from routemark import cli
    machine, repo = ready
    first = reviewed(ready)
    before = len(log_of(machine))
    assert cli.main(["delegate", "--project", str(repo), "--after", first["run"], "--new-session", "--json"]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["after"] == first["run"] and second["new_session"] is True and second["resumed"] is False
    assert "--session" not in next(line for line in log_of(machine)[before:].splitlines()
                                   if line.startswith("args="))


def test_the_command_line_refuses_a_new_session_with_no_run_to_carry_on(ready, capsys):
    """argparse's own error: no new Refusal, no new Problem, and nothing is kept or started."""
    from routemark import cli
    machine, repo = ready
    with pytest.raises(SystemExit) as ended:
        cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)), "--new-session"])
    assert ended.value.code == 2
    err = capsys.readouterr().err
    assert "--new-session" in err and "--after" in err, err
    runs = machine / "state" / "runs"
    assert not runs.exists() or not any(runs.iterdir())


def test_a_new_session_that_cannot_start_never_tells_the_controller_to_run_the_same_command(ready, monkeypatch):
    """The chain's copy is claimed (`resumed_as`) whether or not a session is carried on, so the same
    `--after` would meet that claim: the words are a resumed attempt's, "delegate the task again"."""
    from routemark import asks as asks_module
    machine, _ = ready
    first = reviewed(ready)

    def full(_run_id, _account):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(asks_module, "made_for", full)
    with pytest.raises(Problem) as raised:
        again(ready, first, new_session=True)
    assert "delegate the task again." in raised.value.next_action, raised.value.next_action
    assert "the same command" not in raised.value.next_action, raised.value.next_action


# --- what cannot start a second attempt --------------------------------------


def test_a_run_nobody_reviewed_has_no_findings_to_send_back(ready):
    first = reviewed(ready, verdict=None)
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert first["run"] in raised.value.message


def test_a_run_that_passed_has_no_findings_to_send_back(ready):
    first = reviewed(ready, verdict="pass", findings=())
    with pytest.raises(Problem):
        again(ready, first)


def test_a_review_that_passed_with_findings_does_start_another_attempt(ready):
    """The control: pass-with-findings has findings, so it can be sent back."""
    first = reviewed(ready, verdict="pass-with-findings", findings=(("a nit", False),))
    second, _ = again(ready, first)
    assert second["after"] == first["run"]


def test_a_merged_run_is_not_continued(ready):
    from routemark import merge
    first = reviewed(ready, verdict="pass", findings=())
    merge.merge(first["run"], say=lambda _: None)
    with pytest.raises(Problem):
        again(ready, first)


def test_an_abandoned_run_is_not_continued(ready):
    from routemark import merge
    first = reviewed(ready)
    merge.abandon(first["run"], say=lambda _: None)
    with pytest.raises(Problem):
        again(ready, first)


def test_a_run_whose_copy_another_attempt_took_over_is_not_continued_twice(ready):
    first = reviewed(ready)
    again(ready, first)
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert "copy" in raised.value.message


def test_another_projects_run_is_not_continued_here(ready, machine, tmp_path):
    from routemark import delegate
    machine_, repo = ready
    first = reviewed(ready)
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / "README.md").write_text("another project.\n")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(machine_), "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *args], cwd=other, env=env, check=True, capture_output=True)
    project.create(other)
    with pytest.raises(Problem) as raised:
        delegate.run(other, None, "opencode", "fakeprovider", "fake-model",
                     say=lambda _: None, after=first["run"])
    assert str(repo.resolve()) in raised.value.message


def test_a_run_id_that_is_not_one_is_a_plain_problem(ready):
    from routemark import delegate
    _, repo = ready
    with pytest.raises(Problem):
        delegate.run(repo, None, "opencode", "fakeprovider", "fake-model",
                     say=lambda _: None, after="../../../etc")


def test_a_credential_pasted_into_a_finding_never_reaches_the_prompt_or_the_record(ready):
    """SAFE-4: the findings go through the redactor on their way to the delegate."""
    machine, _ = ready
    secret = "sk-" + "m1N2b3V4c5X6z7A8" * 2  # synthetic, built here
    first = reviewed(ready)
    hostile = record_of(machine, first["run"])
    hostile["review"]["findings"][0]["text"] = f"the key {secret} is hard-coded"
    (machine / "state" / "runs" / first["run"] / "run.json").write_text(json.dumps(hostile, indent=2))
    before = len(log_of(machine))
    second, said = again(ready, first)
    kept = "".join(p.read_text() for p in (machine / "state" / "runs" / second["run"]).iterdir())
    assert secret not in log_of(machine)[before:], "the credential reached the delegate's prompt"
    assert secret not in kept and secret not in json.dumps(second) and secret not in " ".join(said)


def test_the_hidden_half_of_acceptance_carries_across_the_chain(ready):
    """JUDGE-2: a chain does not quietly lose the acceptance the delegate is not given."""
    machine, _ = ready
    first = reviewed(ready, hidden=hidden_file(machine))
    second, _ = again(ready, first)
    carried = machine / "state" / "runs" / second["run"] / "hidden.toml"
    assert carried.is_file() and "delegate-output.txt" in carried.read_text()


def test_a_run_records_how_many_hidden_commands_it_had(ready):
    """The fact that makes a chain able to tell "none" from "lost"."""
    machine, _ = ready
    plain, _ = go(ready)
    assert record_of(machine, plain["run"])["hidden"] == 0
    guarded, _ = go(ready, hidden=hidden_file(machine))
    assert record_of(machine, guarded["run"])["hidden"] == 1


def test_a_continuation_adds_to_the_hidden_acceptance_and_never_drops_it(ready):
    """JUDGE-2: acceptance the delegate is not given cannot leave a chain, only grow."""
    from routemark import delegate
    machine, _ = ready
    first = reviewed(ready, hidden=hidden_file(machine, 'commands = ["test -f delegate-output.txt"]\n'))
    more = machine / "more-hidden.toml"
    more.write_text('commands = ["test -f delegate-output.txt", "test -d .git"]\n')
    second, said = again(ready, first, hidden=more)
    where = machine / "state" / "runs" / second["run"] / "hidden.toml"
    assert delegate.read_hidden(where) == ["test -f delegate-output.txt", "test -d .git"]
    assert record_of(machine, second["run"])["hidden"] == 2
    spoken = " ".join(said).lower()
    assert "carries across" in spoken and "never drops it" in spoken


def test_the_hidden_acceptance_a_chain_carries_is_what_the_judgement_runs(ready):
    """The point of carrying it: it is run on the new result, not just kept."""
    machine, _ = ready
    first = reviewed(ready, hidden=hidden_file(machine, 'commands = ["test -f delegate-output.txt"]\n'))
    second, _ = again(ready, first)
    found = judge.capture(second["run"], say=lambda _: None)
    assert [check["command"] for check in found["hidden_checks"]] == ["test -f delegate-output.txt"]
    assert found["hidden_checks"][0]["exit_code"] == 0


def test_a_continuation_stops_when_the_earlier_hidden_acceptance_cannot_be_read(ready):
    machine, _ = ready
    first = reviewed(ready, hidden=hidden_file(machine))
    (machine / "state" / "runs" / first["run"] / "hidden.toml").unlink()
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert first["run"] in raised.value.message and "hidden" in raised.value.message.lower()


def test_a_continuation_stops_when_the_earlier_hidden_acceptance_does_not_parse(ready):
    machine, _ = ready
    first = reviewed(ready, hidden=hidden_file(machine))
    (machine / "state" / "runs" / first["run"] / "hidden.toml").write_text("this is not toml at all\n")
    with pytest.raises(Problem):
        again(ready, first)


def test_a_continuation_of_a_run_that_had_no_hidden_acceptance_needs_none(ready):
    """The control: a missing file is only a problem when the run had one."""
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    assert record_of(machine, second["run"])["hidden"] == 0
    assert not (machine / "state" / "runs" / second["run"] / "hidden.toml").exists()


# --- MERGE-3, DELEG-2: a run that has started is a run, while it is working --


WORKING = ".delegate-is-working"  # the slow fake says so from inside the copy, then pauses


def slow_harness(machine, seconds="1") -> None:
    """The fake, saying from inside the copy that it is at work, then pausing there."""
    slow = machine / "bin" / "opencode"
    real = machine / "bin" / "opencode-real"
    shutil.move(slow, real)
    slow.write_text(f'#!/bin/sh\nif [ "$1" = run ]; then : > "$PWD/{WORKING}"; sleep {seconds}; fi\n'
                    f'exec "{real}" "$@"\n')
    slow.chmod(0o755)


def wait_for_a_working_copy(machine, seconds=60.0) -> Path:
    """The copy of the attempt the slow fake is in right now: made, handed over, being worked in."""
    work = machine / "state" / "work"
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        found = [p for p in work.iterdir()
                 if judge.RUN_ID.fullmatch(p.name) and (p / WORKING).exists()] if work.is_dir() else []
        if found:
            return found[0]
        time.sleep(0.02)
    raise AssertionError("no delegate got as far as working in a private copy")


def test_clean_up_while_a_first_attempt_is_still_working_leaves_its_copy_alone(ready):
    """MERGE-3: never the working area of a run that is neither merged nor abandoned."""
    from routemark import merge
    machine, _ = ready
    slow_harness(machine)
    results: list = []
    worker = threading.Thread(target=lambda: results.append(go(ready)))
    worker.start()
    copy_dir = wait_for_a_working_copy(machine)
    merge.clean_up(say=lambda _: None)
    assert copy_dir.is_dir(), "clean-up took away the copy a delegate is working in"
    worker.join()
    account, _ = results[0]
    assert "diagnosis" not in account and account["ended"]
    assert record_of(machine, account["run"])["ended"]


def test_clean_up_while_a_resumed_attempt_is_still_working_leaves_its_copy_alone(ready):
    from routemark import merge
    machine, _ = ready
    first = reviewed(ready)
    slow_harness(machine)
    results: list = []
    worker = threading.Thread(target=lambda: results.append(again(ready, first)))
    worker.start()
    copy_dir = wait_for_a_working_copy(machine)
    merge.clean_up(say=lambda _: None)
    assert copy_dir.is_dir(), "clean-up took away the copy a resumed delegate is working in"
    worker.join()
    second, _ = results[0]
    assert second["resumed"] is True and second["ended"]
    assert Path(second["copy"]).resolve() == copy_dir.resolve()


def test_a_run_is_on_record_from_the_moment_it_starts(ready):
    """Its record is what says the working area is not nobody's. Written before the copy exists."""
    machine, _ = ready
    slow_harness(machine)
    results: list = []
    worker = threading.Thread(target=lambda: results.append(go(ready)))
    worker.start()
    copy_dir = wait_for_a_working_copy(machine)
    started = record_of(machine, copy_dir.name)
    assert started["run"] == copy_dir.name and started["started"]
    assert "ended" not in started, "a run that has not ended says it has"
    assert "status" not in started
    worker.join()
    assert record_of(machine, copy_dir.name)["ended"]


# --- what an interruption leaves, at each point of a take-over ---------------


def test_a_continuation_that_never_got_as_far_as_a_copy_is_abandoned_cleanly(ready):
    """Crash point one: the successor's record exists and nothing else does."""
    from routemark import merge
    machine, repo = ready
    first = reviewed(ready)
    half = "20260101T000000-000001"
    where = machine / "state" / "runs" / half
    where.mkdir()
    (where / "run.json").write_text(json.dumps(
        {"run": half, "project": str(repo.resolve()), "contract": {"task": "t"}, "harness": "opencode",
         "provider": "fakeprovider", "model": "fake-model", "hidden": 0, "after": first["run"],
         "resumed": False, "started": "2026-01-01T00:00:00+00:00"}))
    merge.abandon(half, say=lambda _: None)
    assert record_of(machine, half)["abandoned"]
    assert work_of(machine, first["run"]).is_dir(), "it took the earlier run's copy with it"
    assert merge.clean_up(say=lambda _: None)["removed"] == []


def test_a_crash_before_the_earlier_run_was_told_leaves_it_able_to_carry_on(ready):
    """Crash point two: the successor has a record, and the earlier run has not been told.

    Nothing has moved, because nothing moves any more, so the earlier run is
    simply still the run with the copy: it can be carried on without anything
    being abandoned at all.
    """
    from routemark import merge
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    edit_record(machine, second["run"], abandoned={"at": "2026-09-19T00:00:00+00:00"})
    where = machine / "state" / "runs" / first["run"] / "run.json"
    kept = json.loads(where.read_text())
    kept.pop("resumed_as")
    where.write_text(json.dumps(kept, indent=2))

    assert work_of(machine, first["run"]).is_dir(), "the chain's copy is not where the chain left it"
    third, _ = again(ready, first)
    assert third["resumed"] is True, "the copy was there and the session was not continued in it"
    assert Path(third["copy"]).resolve() == work_of(machine, first["run"]).resolve()


def test_a_crash_before_the_successor_claimed_the_copy_leaves_the_chain_whole(ready):
    """Crash point three: the earlier run says who took over; the successor has no copy yet.

    This is the window `resumed_as` is written in, and it is ordered that way
    round on purpose: at no point do two runs both claim the one copy.
    Abandoning the successor takes nothing away, and the earlier run carries
    on in the copy that was never touched.
    """
    from routemark import merge
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    half = record_of(machine, second["run"])
    for gone in ("copy", "copy_of", "start_commit", "branch", "target_branch", "session", "ended"):
        half.pop(gone, None)
    (machine / "state" / "runs" / second["run"] / "run.json").write_text(json.dumps(half, indent=2))

    # The earlier run is blocked, and says which run to abandon.
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert second["run"] in raised.value.message + raised.value.next_action

    merge.abandon(second["run"], say=lambda _: None)
    assert work_of(machine, first["run"]).is_dir(), "abandoning a successor with no copy took the chain's"
    third, _ = again(ready, first)
    assert third["resumed"] is True
    assert Path(third["copy"]).resolve() == work_of(machine, first["run"]).resolve()
    assert merge.clean_up(say=lambda _: None)["removed"] == []


def test_abandoning_a_successor_takes_the_chains_copy_back_exactly_once(ready):
    """Crash point four and after: the successor holds the chain's copy, and abandoning ends it."""
    from routemark import merge
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    assert work_of(machine, first["run"]).is_dir()
    merge.abandon(second["run"], say=lambda _: None)
    # The copy is the chain's, and it lives under the FIRST run's id.
    assert not work_of(machine, first["run"]).exists(), "the chain's copy outlived its last attempt"
    assert not work_of(machine, second["run"]).exists()
    assert record_of(machine, first["run"])["resumed_as"] == second["run"]
    # And the second run's own ask folder beside it (OBS-4), which is its own.
    assert record_of(machine, second["run"])["reclaimed"]["removed"] == \
        sorted([str(work_of(machine, first["run"])), str(work_of(machine, second["run"] + asks.ASK))])
    assert merge.clean_up(say=lambda _: None)["removed"] == []

    # The earlier run's own work is untouched: its judged tree is in its own
    # store, so it still merges. Judging it again is what has become
    # impossible, and that is a plain Problem, not a wrong answer.
    with pytest.raises(Problem) as raised:
        judge.capture(first["run"], say=lambda _: None)
    assert not isinstance(raised.value, Refusal)
    assert "copy" in raised.value.message.lower()
    assert (machine / "state" / "work" / (first["run"] + judge.OBJECTS)).is_dir()


def test_abandoning_a_superseded_earlier_run_leaves_the_chain_working(ready):
    """The copy is named after the first run and is still the LIVE run's to work in."""
    from routemark import merge
    machine, _ = ready
    first = reviewed(ready)
    second, _ = again(ready, first)
    merge.abandon(first["run"], say=lambda _: None)
    assert work_of(machine, first["run"]).is_dir(), "abandoning the first run took the live chain's copy"
    assert Path(second["copy"]).is_dir()
    # Its own store and export, which are its own; not the copy, which is not.
    taken = record_of(machine, first["run"])["reclaimed"]["removed"]
    assert str(work_of(machine, first["run"])) not in taken
    assert taken == sorted(str(work_of(machine, first["run"] + suffix))
                           for suffix in (judge.OBJECTS, judge.JUDGED, asks.ASK))
    # And it is still only removed once, by the run that holds it.
    assert merge.clean_up(say=lambda _: None)["removed"] == []
    assert work_of(machine, first["run"]).is_dir()


# --- eligibility is read again under the locks -------------------------------


def wait_until(condition, seconds: float = 5.0) -> bool:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if condition():
            return True
        time.sleep(0.02)
    return condition()


def carrying_on_in_a_thread(ready, first, said):
    """A second attempt started in a thread, whose Problem is kept rather than raised."""
    from routemark import delegate
    _, repo = ready
    outcome: list = []

    def carry_on():
        try:
            outcome.append(delegate.run(repo, None, "opencode", "fakeprovider", "fake-model",
                                        say=said.append, after=first["run"]))
        except Problem as problem:
            outcome.append(problem)

    return outcome, threading.Thread(target=carry_on)


def test_a_run_taken_over_while_a_second_attempt_waited_for_the_lock_is_seen(ready):
    """What was true before the locks can have stopped being true by the time they are held."""
    machine, _ = ready
    first = reviewed(ready)
    winner = "20260101T000000-abcdef"
    said: list[str] = []
    outcome, worker = carrying_on_in_a_thread(ready, first, said)

    with judge._locked(first["run"], lambda _: None):
        worker.start()
        assert wait_until(lambda: any("Waiting" in line for line in said)), said
        assert not outcome, "it did not wait for the lock at all"
        where = machine / "state" / "runs" / first["run"] / "run.json"
        kept = json.loads(where.read_text())
        kept["resumed_as"] = winner
        where.write_text(json.dumps(kept, indent=2))
    worker.join()

    assert isinstance(outcome[0], Problem), outcome
    assert winner in outcome[0].message + outcome[0].next_action
    assert not any(line.startswith("A fresh private copy") for line in said), \
        "it quietly started afresh instead of saying the run had been taken over"


def test_a_run_abandoned_while_a_second_attempt_waited_for_the_lock_is_seen(ready):
    from routemark import merge
    machine, _ = ready
    first = reviewed(ready)
    said: list[str] = []
    outcome, worker = carrying_on_in_a_thread(ready, first, said)

    with judge._locked(first["run"], lambda _: None):
        worker.start()
        assert wait_until(lambda: any("Waiting" in line for line in said)), said
        where = machine / "state" / "runs" / first["run"] / "run.json"
        kept = json.loads(where.read_text())
        kept["abandoned"] = {"at": "2026-09-19T00:00:00+00:00"}
        where.write_text(json.dumps(kept, indent=2))
    worker.join()

    assert isinstance(outcome[0], Problem), outcome
    assert "abandoned" in outcome[0].message


def test_two_attempts_carrying_on_the_same_run_end_with_exactly_one_successor(ready):
    machine, _ = ready
    first = reviewed(ready)
    slow_harness(machine)
    outcomes: list = []

    def carry_on():
        try:
            outcomes.append(again(ready, first)[0])
        except Problem as problem:
            outcomes.append(problem)

    workers = [threading.Thread(target=carry_on) for _ in range(2)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    successors = [one for one in outcomes if isinstance(one, dict)]
    refused = [one for one in outcomes if isinstance(one, Problem)]
    assert len(successors) == 1 and len(refused) == 1, outcomes
    assert successors[0]["resumed"] is True
    assert successors[0]["run"] in refused[0].message + refused[0].next_action
    assert record_of(machine, first["run"])["resumed_as"] == successors[0]["run"]


def test_a_first_attempts_record_exists_before_its_copy_is_made(ready, monkeypatch):
    """MERGE-3: the window where a copy exists and no record owns it must not exist at all.

    `clean-up` takes back what no run record owns. While a copy is being made,
    or renamed, with nothing on record, that is the copy a delegate is about to
    be handed.
    """
    from routemark import delegate
    machine, _ = ready
    seen: list[bool] = []
    honest = delegate.copy.make

    def watch(project_root, destination):
        seen.append((machine / "state" / "runs" / Path(destination).name / "run.json").is_file())
        return honest(project_root, destination)

    monkeypatch.setattr(delegate.copy, "make", watch)
    go(ready)
    assert seen == [True], "the copy was made before any record owned it"


def test_a_continuations_record_exists_before_the_earlier_run_is_told_anything(ready):
    """The same window on the resume path, and the point of ordering it that way."""
    from routemark import merge
    machine, _ = ready
    first = reviewed(ready)
    said: list[str] = []
    outcome, worker = carrying_on_in_a_thread(ready, first, said)

    with judge._locked(first["run"], lambda _: None):
        worker.start()
        assert wait_until(lambda: any("Waiting" in line for line in said)), said
        # It holds the project's lock, is waiting for this one, and has not
        # touched the copy. Its record is already there to own what comes next.
        started = [p.name for p in (machine / "state" / "runs").iterdir() if p.name != first["run"]]
        assert len(started) == 1, started
        successor = record_of(machine, started[0])
        assert successor["after"] == first["run"] and successor["started"]
        assert "copy" not in successor and "ended" not in successor
        merge.clean_up(say=lambda _: None)
        assert work_of(machine, first["run"]).is_dir(), "clean-up took the copy about to be handed on"
    worker.join()
    assert outcome[0]["resumed"] is True


def test_a_record_that_names_another_run_cannot_make_a_second_attempt_take_that_runs_copy(ready):
    """U1: what is carried on is the run that was asked for, whatever its record says inside.

    On an open project a run's record is a file a delegate can reach. A record
    that claims to be another run must not hand that run's private copy, which
    a delegate may be working in right now, to somebody else's continuation.
    """
    machine, _ = ready
    first = reviewed(ready)
    live, _ = go(ready)  # another attempt, delegated, neither merged nor abandoned
    live_copy = work_of(machine, live["run"])
    assert live_copy.is_dir()
    hostile = record_of(machine, first["run"])
    hostile["run"] = live["run"]
    (machine / "state" / "runs" / first["run"] / "run.json").write_text(json.dumps(hostile, indent=2))

    second, _ = again(ready, first)

    assert live_copy.is_dir(), "a record took another run's private copy"
    assert "resumed_as" not in record_of(machine, live["run"])
    assert second["after"] == first["run"]
    assert record_of(machine, first["run"])["resumed_as"] == second["run"]


def test_a_link_standing_where_the_earlier_copy_should_be_is_not_followed(ready):
    machine, repo = ready
    first = reviewed(ready)
    where = work_of(machine, first["run"])
    shutil.rmtree(where)
    where.symlink_to(repo)
    second, said = again(ready, first)
    assert second["resumed"] is False
    assert Path(second["copy"]).resolve() != repo.resolve()
    assert where.is_symlink(), "the link was followed, and what it pointed at was moved"


def test_a_run_that_never_handed_anything_to_a_delegate_is_not_carried_on(ready):
    machine, _ = ready
    first = reviewed(ready)
    hostile = record_of(machine, first["run"])
    hostile.pop("copy"), hostile.pop("start_commit")
    (machine / "state" / "runs" / first["run"] / "run.json").write_text(json.dumps(hostile, indent=2))
    with pytest.raises(Problem) as raised:
        again(ready, first)
    assert first["run"] in raised.value.message


# --- a harness that could not continue the session (DELEG-8, principle 3) ----


def test_a_harness_that_cannot_continue_the_session_says_so_and_loses_nothing(ready):
    """The real failure of 2026-09-19, and what the user is told to do about it.

    The fake refuses a session it cannot open here, exactly as the real one
    does. Nothing of the chain is lost by that: the copy is as the earlier run
    left it, and once the failed attempt is abandoned the earlier run is
    carried on again -- as a fresh attempt, because the chain's copy went with
    the attempt that was abandoned.
    """
    machine, _ = ready
    first = reviewed(ready)
    copy_dir = work_of(machine, first["run"])
    was_there = sorted(p.name for p in copy_dir.iterdir())
    # The session the earlier run started is no longer one this harness knows.
    (machine / "bin" / "sessions").write_text("")

    second, said = again(ready, first)

    assert second["resumed"] is True and second["exit_code"] != 0
    assert "diagnosis" not in second  # no cause is named, only what happened
    spoken = " ".join(said)
    assert "was to carry on run" in spoken and "did no work" in spoken
    assert f"routemark abandon --run {second['run']}" in spoken
    assert f"delegate again with `--after {first['run']}`" in spoken
    assert "--harness" in spoken and "fresh" in spoken.lower()

    # The chain is recoverable: the copy is untouched by the attempt that failed.
    assert sorted(p.name for p in copy_dir.iterdir()) == was_there

    from routemark import merge
    merge.abandon(second["run"], say=lambda _: None)
    third, _ = again(ready, first)
    assert third["after"] == first["run"] and third["resumed"] is False
    assert third["exit_code"] == 0, "the fresh attempt did not run"


def test_a_continuation_that_did_work_and_then_failed_is_never_told_to_abandon(ready):
    """A continuation that did work before it failed is judged first, never abandoned unjudged.

    The rounds 2 and 3 dogfood (2026-09-24): a real delegate worked for 43
    steps and then its provider's quota ended the run with exit 1. Had that
    been a continuation, Routemark said "this attempt did nothing" and "Abandon
    this attempt" to every continuation that failed, whatever it had done, and
    abandoning takes the chain's private copy, and the work in it, with it.
    `stop`'s one rule holds here too: a run that did work is offered `judge`,
    never `abandon` (`diagnose.did_work`, the one answer).
    """
    machine, _ = ready
    first = reviewed(ready)
    (machine / "bin" / "fake.conf").write_text("fail=quota-after-work\n")

    second, said = again(ready, first)

    assert second["resumed"] is True and second["exit_code"] != 0
    from routemark import diagnose
    assert diagnose.did_work(second), "the fake did no work, so this tests nothing"
    spoken = " ".join(said)
    assert "did nothing" not in spoken, spoken
    assert f"routemark abandon --run {second['run']}" not in spoken, spoken


# --- `copy_of` comes out of a record, so it is confined ----------------------


def test_a_copy_of_that_is_not_a_run_id_is_a_plain_problem(ready):
    machine, _ = ready
    account, _ = go(ready)
    edit_record(machine, account["run"], copy_of="../../../etc")
    with pytest.raises(Problem) as raised:
        judge.capture(account["run"], say=lambda _: None)
    assert "no run called" in raised.value.message


def test_a_copy_of_naming_no_run_at_all_is_a_plain_problem(ready):
    machine, _ = ready
    account, _ = go(ready)
    edit_record(machine, account["run"], copy_of="20260101T000000-abcdef")
    with pytest.raises(Problem) as raised:
        judge.capture(account["run"], say=lambda _: None)
    assert "no run called" in raised.value.message


def test_a_copy_of_naming_another_projects_run_is_a_plain_problem(ready, tmp_path):
    """The cheap confinement: a chain of attempts is one project's work."""
    machine, _ = ready
    mine, _ = go(ready)
    elsewhere = record_of(machine, mine["run"])
    edit_record(machine, mine["run"], project=str((tmp_path / "somewhere-else").resolve()))
    other, _ = go(ready)  # a run of the real project, whose copy must not be reached
    edit_record(machine, mine["run"], project=elsewhere["project"], copy_of=other["run"])
    edit_record(machine, other["run"], project=str((tmp_path / "somewhere-else").resolve()))

    with pytest.raises(Problem) as raised:
        judge.capture(mine["run"], say=lambda _: None)
    assert other["run"] in raised.value.message
    assert work_of(machine, other["run"]).is_dir()


# --- FIX-6: every failed attempt is attributed -------------------------------


def test_a_failure_is_attributed_with_who_said_so_and_why(ready):
    from routemark import delegate
    machine, _ = ready
    first = reviewed(ready)
    said: list[str] = []
    delegate.attribute(first["run"], "delegate", "it ignored the acceptance", by="Sam", say=said.append)
    kept = record_of(machine, first["run"])
    assert kept["attribution"] == "delegate"
    assert kept["attributed"]["by"] == "Sam"
    assert kept["attributed"]["why"] == "it ignored the acceptance"
    assert kept["attributed"]["at"]
    assert "status" not in kept


def test_an_attribution_is_corrected_and_only_the_latest_is_kept(ready):
    from routemark import delegate
    machine, _ = ready
    first = reviewed(ready)
    delegate.attribute(first["run"], "delegate", "I thought it was the model", say=lambda _: None)
    delegate.attribute(first["run"], "contract", "the task never said which file", by="Sam",
                       say=lambda _: None)
    kept = record_of(machine, first["run"])
    assert kept["attribution"] == "contract"
    assert kept["attributed"]["why"] == "the task never said which file"


def test_a_failure_to_start_is_attributed_by_the_controller_and_never_by_routemark(ready):
    """FIX-6 as the founder reworded it (2026-09-24): "Routemark attributes nothing by itself"."""
    from routemark import delegate
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    account, _ = go(ready)
    assert "attribution" not in account
    delegate.attribute(account["run"], "environment", "opencode was not logged in", say=lambda _: None)
    assert record_of(machine, account["run"])["attribution"] == "environment"


def test_a_value_that_is_not_one_of_the_four_is_a_plain_problem(ready):
    from routemark import delegate
    first = reviewed(ready)
    with pytest.raises(Problem) as raised:
        delegate.attribute(first["run"], "the weather", "because", say=lambda _: None)
    assert "delegate" in raised.value.next_action and "environment" in raised.value.next_action
    assert "attribution" not in record_of(ready[0], first["run"])


def test_an_attribution_needs_a_reason(ready):
    from routemark import delegate
    first = reviewed(ready)
    with pytest.raises(Problem):
        delegate.attribute(first["run"], "delegate", "   ", say=lambda _: None)


def test_a_run_with_nothing_to_attribute_is_left_alone(ready):
    """FIX-6 is about failed attempts. A run that passed has no failure to blame."""
    from routemark import delegate
    machine, _ = ready
    passed = reviewed(ready, verdict="pass", findings=())
    with pytest.raises(Problem) as raised:
        delegate.attribute(passed["run"], "delegate", "because", say=lambda _: None)
    assert passed["run"] in raised.value.message
    assert "attribution" not in record_of(machine, passed["run"])


def test_a_reason_that_ends_its_own_sentence_is_not_given_a_second_full_stop(ready):
    """F11: "the key had expired.. This permits" read as a typo of Routemark's."""
    from routemark import delegate
    said = []
    first = reviewed(ready)
    delegate.attribute(first["run"], "environment", "the provider's quota ran out.", say=said.append)
    assert "the provider's quota ran out. This permits" in said[0], said
    assert ".." not in said[0], said


def test_a_credential_in_the_reason_is_not_kept(ready):
    from routemark import delegate
    machine, _ = ready
    secret = "sk-" + "p1O2i3U4y5T6r7E8" * 2
    first = reviewed(ready)
    delegate.attribute(first["run"], "environment", f"the key {secret} had expired", say=lambda _: None)
    assert secret not in (machine / "state" / "runs" / first["run"] / "run.json").read_text()


# --- the command line ---------------------------------------------------------


def test_the_command_line_carries_a_run_on(ready, capsys):
    from routemark import cli
    machine, repo = ready
    first = reviewed(ready)
    assert cli.main(["delegate", "--project", str(repo), "--after", first["run"], "--json"]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["after"] == first["run"] and second["resumed"] is True
    assert (second["harness"], second["provider"], second["model"]) == \
        ("opencode", "fakeprovider", "fake-model")


def test_a_controller_finishes_a_task_its_reviews_keep_failing_in_the_runs_own_copy(ready, capsys):
    """What both Controller skills say since the founder's "Yes, add it" of 2026-12-16: edit the private copy
    once the delegate has ended, judge the run again, review it and merge. The edit lands under the same run,
    and an attempt already reviewed as failed does not stand in the way."""
    from routemark import cli, judge
    machine, repo = ready
    first = reviewed(ready)
    assert cli.main(["delegate", "--project", str(repo), "--after", first["run"], "--json"]) == 0
    run = json.loads(capsys.readouterr().out)["run"]
    found = judge.capture(run, say=lambda _: None)
    judge.record_verdict(run, "fail", "a reader", [{"text": "still wrong", "blocking": True}], tree=found["tree"],
                         harness=A_REVIEWING_HARNESS, model=A_REVIEWING_MODEL, say=lambda _: None)
    (work_of(machine, first["run"]) / "finished.txt").write_text("by the Controller\n")
    capsys.readouterr()
    assert cli.main(["judge", "--run", run, "--json"]) == 0
    tree = json.loads(capsys.readouterr().out)["tree"]
    assert tree != found["tree"], "the edit is not in the tree that was judged"
    assert cli.main(["merge", "--run", run, "--verdict", "pass", "--harness", A_REVIEWING_HARNESS,
                     "--model", A_REVIEWING_MODEL, "--tree", tree]) == 0, capsys.readouterr().err
    record = record_of(machine, run)
    assert "merge" in record and "abandoned" not in record
    landed = subprocess.run(["git", "-C", str(repo), "show", f"{record['merge']['commit']}:finished.txt"],
                            capture_output=True, text=True)
    assert landed.stdout == "by the Controller\n", landed.stderr


def test_the_command_line_says_plainly_when_an_attempt_names_nothing_to_run(ready, capsys):
    from routemark import cli
    assert cli.main(["delegate", "--project", str(ready[1])]) == 2
    assert "task" in capsys.readouterr().err


def test_a_failure_to_start_prints_the_exact_retry_and_abandon_commands(ready, capsys):
    """D4, D5: the honest retry is a NEW first attempt, not --after, plus abandoning the old one."""
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    task = contract(machine)
    assert cli.main(["delegate", "--project", str(repo), "--task", str(task),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model"]) == 1
    out = capsys.readouterr().out
    assert f"--project {repo}" in out
    assert f"--task {task}" in out
    assert "--harness opencode --provider fakeprovider --model fake-model" in out
    assert "routemark abandon --run " in out


def test_the_printed_retry_names_the_failed_runs_controller(ready, capsys):
    """F33 part 1: a pasted retry without --controller records "not recorded" for the new attempt."""
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model",
                     "--controller", "claude code"]) == 1
    out = capsys.readouterr().out
    retry = next(line for line in out.splitlines() if line.startswith("routemark delegate --project"))
    assert retry.endswith(" --controller 'claude code'"), retry


def test_the_printed_retry_leaves_out_a_controller_the_run_never_recorded(ready, capsys):
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model"]) == 1
    out = capsys.readouterr().out
    assert "routemark delegate --project" in out and "--controller" not in out


def test_the_printed_retry_says_its_harness_provider_and_model_are_this_runs(ready, capsys):
    """F33 part 2: the model is repeated, and it may be the very thing to fix."""
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model"]) == 1
    out = capsys.readouterr().out
    assert "if one of those was the cause, change it in the command" in out, out


def test_a_credential_pasted_into_a_mark_is_not_said_back_in_the_printed_retry(ready, capsys):
    """SAFE-4: the retry is built from what was typed, and a key pasted into the wrong flag is
    something that was typed. The record keeps the removed value; the printed command must too
    (Codex, 2026-09-21: `--kind` went back out verbatim)."""
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model",
                     "--kind", key]) == 1
    said = capsys.readouterr()
    assert "routemark delegate --project" in said.out, "there is no printed retry to look in"
    assert "--kind" in said.out, "the mark was dropped from the retry instead of being removed from it"
    assert key not in said.out + said.err


def test_a_credential_pasted_where_a_path_belongs_is_not_said_back_by_the_complaint(ready, capsys):
    """SAFE-4: a key pasted into --task, --hidden or --project names a file that is not there, and
    the complaint about it used to say the key back (Codex, 2026-09-21). Every Problem and every
    Refusal leaves the command line through one door, and the remover stands in it."""
    from routemark import cli
    machine, repo = ready
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository
    for flags in (["--project", str(repo), "--task", key],
                  ["--project", str(repo), "--task", str(contract(machine)), "--hidden", key],
                  ["--project", key, "--task", str(contract(machine))]):
        assert cli.main(["delegate", *flags, "--harness", "opencode", "--provider", "fakeprovider",
                         "--model", "fake-model"]) != 0
        said = capsys.readouterr()
        assert said.err.strip(), "nothing was said at all, so there is nothing to look in"
        assert key not in said.out + said.err, flags


def test_the_printed_abandon_command_actually_reclaims_a_failed_to_start_run(ready, capsys):
    """The retry message tells the user to abandon the old run; check that command really works."""
    from routemark import cli
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    failed, _ = go(ready)
    assert failed["exit_code"] == 1
    assert cli.main(["abandon", "--run", failed["run"]]) == 0
    assert record_of(machine, failed["run"])["abandoned"]


def test_the_command_line_attributes_a_failure_and_says_it_permits_nothing(ready, capsys):
    from routemark import cli
    machine, _ = ready
    first = reviewed(ready)
    assert cli.main(["attribute", "--run", first["run"], "delegate",
                     "--reason", "it ignored the visible acceptance", "--by", "Sam"]) == 0
    assert "refuses nothing" in capsys.readouterr().out
    kept = record_of(machine, first["run"])
    assert kept["attribution"] == "delegate" and kept["attributed"]["by"] == "Sam"


def test_the_command_line_says_an_unknown_attribution_plainly(ready, capsys):
    from routemark import cli
    first = reviewed(ready)
    assert cli.main(["attribute", "--run", first["run"], "the weather", "--reason", "a hunch"]) == 2
    assert "environment" in capsys.readouterr().err


def test_the_four_attributions_are_the_ones_the_record_declares():
    from routemark import delegate, state
    assert delegate.ATTRIBUTIONS == state.RECORD_KINDS["runs"]["attribution"]


def test_the_run_record_is_written_whole_or_not_at_all(ready, monkeypatch):
    """U5: an interrupted write leaves no half record behind for the judge to read."""
    machine, repo = ready
    from routemark import delegate

    def trips(*_args, **_kwargs):
        raise OSError("the power went off")

    monkeypatch.setattr(delegate.os, "replace", trips)
    with pytest.raises(OSError):
        go(ready)
    records = list((machine / "state" / "runs").iterdir())
    assert records, "no run was started"
    assert not (records[0] / "run.json").exists(), "half a record was left where the judge would read it"


def test_a_run_can_be_carried_on_again_once_the_attempt_that_carried_it_on_is_abandoned(ready):
    """The copy went with the abandoned attempt, so this is a fresh attempt, and it says so."""
    from routemark import merge as merge_module
    first = reviewed(ready)
    second, _ = again(ready, first)
    merge_module.abandon(second["run"], say=lambda _: None)
    third, said = again(ready, first)
    assert third["after"] == first["run"] and third["resumed"] is False
    assert third["exit_code"] == 0


# --- what the command line says, by what the run actually did (N-1, N-3) -----


def test_a_run_that_did_work_before_it_died_is_offered_judge_first(ready, capsys):
    """The MacBook pilot of 2026-09-20: a run that had worked for four minutes and held a
    complete, passing result was told "It did not start", "never reached the harness" and
    "abandon it". All three were false, and following them would have destroyed the work."""
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("dies=after-work\n")
    # --no-judge: the judge line OFFERED. Judged by default instead: tests/test_delegate_one_command.py.
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "fake-model", "--no-judge"]) == 1
    out = capsys.readouterr().out
    run = out.split("Run ", 1)[1].split(".", 1)[0]

    assert f"routemark judge --run {run}" in out, out
    assert "It did not start" not in out, out
    assert "never reached" not in out, out
    assert "never became a reviewed attempt" not in out, out
    assert "routemark abandon" not in out, out
    assert "step(s) finished" in out, out
    assert "signal 15 (SIGTERM)" in out, out
    assert "It did work" in out, out


def test_a_run_that_did_work_keeps_the_signal_and_the_steps_on_its_record(ready):
    from routemark import diagnose
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("dies=after-work\n")
    account, _ = go(ready)
    assert account["exit_code"] == -15
    assert account["usage"]["steps"] >= 1 and account["session"]
    assert diagnose.did_work(account) is True
    # How it ended is the exit code, said in words where it is printed; no cause is kept.
    assert "diagnosis" not in account and "attribution" not in account


def test_a_harness_that_is_not_on_this_machine_is_told_so(ready, capsys, monkeypatch):
    """A harness that is not on this machine: nothing ever ran and there is no exit code to read.
    A harness that DID start and was refused is told something else (the test below)."""
    from routemark import cli
    machine, repo = ready
    monkeypatch.setenv("PATH", "/usr/bin:/bin")  # the fake harness is no longer findable
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "fake-model"]) == 1
    out = capsys.readouterr().out
    assert "opencode was not found on this machine's PATH, so nothing was started." in out, out
    assert "routemark abandon --run " in out, out
    assert "routemark judge" not in out, out


def test_a_harness_that_ran_and_said_it_was_not_logged_in_did_start(ready, capsys):
    """It ran, it answered, and it did no work. "It did not start" was untrue of this one too
    (the founder, 2026-09-22): what is said is its exit code and its own words."""
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=not-logged-in\n")
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "fake-model"]) == 1
    out = capsys.readouterr().out
    assert "not found on this machine" not in out, out
    assert "opencode exited 1." in out and "It did no work" in out, out
    assert "Error: not authenticated" in out, out
    assert "routemark abandon --run " in out, out
    assert "routemark judge" not in out, out


def test_a_wrong_model_name_did_no_work_and_is_not_offered_judge(ready, capsys):
    """Codex finding 3: an error-only answer is not a run that did work.

    A model name the provider does not have is an ordinary thing for a user to
    type. The real OpenCode answers it with one error event carrying a session
    id and exits 1 in under a second: nothing ran, nothing was written. Before
    this, `read` took the session off that error event, `diagnose.did_work`
    said the run had worked, and the command line gave a run that did literally
    nothing the treatment built for a run that did four minutes of work.
    """
    from routemark import cli
    machine, repo = ready
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "a-model-this-harness-does-not-have"]) == 1
    out = capsys.readouterr().out
    assert "opencode exited 1." in out and "It did no work" in out, out  # it ran and was refused
    assert "routemark abandon --run " in out, out
    assert "routemark judge" not in out, out
    assert "may hold a result" not in out, out


def test_the_json_output_is_unchanged_by_what_the_run_did(ready, capsys):
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("dies=after-work\n")
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "fake-model", "--json"]) == 1
    account = json.loads(capsys.readouterr().out)
    assert account["exit_code"] == -15 and "diagnosis" not in account
    assert account["log"].endswith(f"{account['run']}/output.log")  # where the full record is (FIX-2)
    # F30: exports to a temp file first (a piped export|jq truncated at 64 KB on 1.18.32).
    assert account["read_command"].startswith("f=$(mktemp \"${TMPDIR:-/tmp}/routemark-export.XXXXXX\") && opencode export ")


# --- a failure the exit code did not report (the founder, 2026-09-21) --------
#
# Measured on the real Prime 0.9.1 and confirmed in its 0.9.3 source
# (docs/real-runs-prime-2026-09-21.md item 3, docs/prime-source-study-2026-09-21.md
# question 1): in `--mode json` a provider failure retries three times and EXITS 0.
# `delegate.run` sorted a failure by the exit code alone, which is what OpenCode
# taught it, so such a run was called finished, carried no diagnosis, was offered
# neither judge nor abandon, and its model was remembered as having done real
# work. The founder's rule is about harnesses and not about Prime, so it is put
# here, against the fake OpenCode, which has been asked for the same shape.


def test_a_harness_that_reported_a_failure_and_did_no_work_failed_whatever_its_exit_code(ready):
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("fail=provider-exit-0\n")
    account, _ = go(ready)
    assert account["exit_code"] == 0, "the fake is meant to exit 0 here"
    from routemark import diagnose
    assert diagnose.failed(account), "a run whose only answer was the provider's refusal was called finished"
    assert account["harness_error"]["name"] == "ProviderModelNotFoundError"
    assert "attribution" not in account and "diagnosis" not in account


def test_an_error_only_answer_with_a_session_id_still_did_no_work(ready):
    """An OpenCode error event carries a session id like any other event. Taking it made a run
    that did nothing look like one that did, so `read` never takes one from an error -- and
    `did_work` is the one answer this rule is allowed to use."""
    from routemark import diagnose
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("fail=provider-exit-0\n")
    account, _ = go(ready)
    assert account["session"] is None and account["usage"] is None
    assert diagnose.did_work(account) is False


def test_such_a_run_is_not_remembered_as_having_used_that_model(ready):
    """DISC-2's memory is of what did REAL work. A run that never reached the model must not
    leave `routemark discover` saying "used before: opencode fakeprovider/fake-model"."""
    from routemark import discover
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("fail=provider-exit-0\n")
    go(ready)
    assert discover.last_used("opencode") is None
    assert discover.used() == []


def test_a_step_that_started_before_the_harnesss_own_auth_error_is_no_work_and_is_offered_abandon(ready, capsys):
    """OpenCode 2.1.3, open, with a key its provider refused (MEASURE-P, "Seen on the way"): a `step_start` with a
    session id, then its `provider.auth` error event, exit 1, no model reached. The record says no session,
    `did_work` says False, and the run is offered `abandon`, never `judge`."""
    from routemark import cli, diagnose
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=auth-2x\n")
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "fake-model"]) == 1
    out = capsys.readouterr().out
    (account,) = [json.loads(path.read_text()) for path in (machine / "state" / "runs").glob("*/run.json")]
    assert account["harness_error"]["name"] == "provider.auth", account
    assert account["session"] is None and diagnose.did_work(account) is False, account
    assert "routemark judge" not in out and "routemark abandon --run " in out, out


def test_such_a_run_is_not_offered_judge(ready, capsys):
    from routemark import cli
    machine, repo = ready
    (machine / "bin" / "fake.conf").write_text("fail=provider-exit-0\n")
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "fake-model"]) == 1
    out = capsys.readouterr().out
    assert "routemark judge" not in out, out
    assert "may hold a result" not in out, out
    assert "routemark abandon --run " in out, out


def test_a_harness_that_exits_0_having_really_worked_is_untouched(ready):
    """The other half of the rule: work done is work done, and nothing about this run changes."""
    from routemark import discover
    account, _ = go(ready)
    assert account["exit_code"] == 0
    assert "diagnosis" not in account and "attribution" not in account
    assert account["usage"]["steps"] == 1 and account["session"]
    assert discover.last_used("opencode") is not None


def test_a_run_that_did_nothing_and_named_no_failure_failed_too(ready):
    """FIX-2 as the founder reworded it (2026-09-24): "When a run fails, or ends having done no
    work". Until then a run that did no work, said nothing naming a failure and exited 0 was left
    as a clean finish, because the rule asked its words; no words are read now."""
    from routemark import diagnose
    machine, _ = ready
    (machine / "bin" / "fake.conf").write_text("fail=quiet-exit-0\n")
    account, _ = go(ready)
    assert account["exit_code"] == 0 and account["session"] is None and account["usage"] is None
    assert diagnose.failed(account) and "diagnosis" not in account


def test_a_harness_that_exits_non_zero_behaves_exactly_as_it_did(ready):
    """Nothing about the exit-code path moves: it is still a failure, stated as its facts."""
    machine, repo = ready
    from routemark import delegate
    said = []
    account = delegate.run(repo, contract(machine), "opencode", "fakeprovider",
                           "a-model-this-harness-does-not-have", say=said.append)
    from routemark import diagnose
    assert account["exit_code"] == 1 and diagnose.failed(account) and "diagnosis" not in account
    assert account["session"] is None and account["usage"] is None



def test_a_harness_that_ran_and_was_refused_is_not_told_it_did_not_start(ready, capsys):
    """The founder, 2026-09-22. "It did not start" was written for a harness that never ran, and
    is right for that one only. A run refused by the provider is a harness that DID start: the
    real Prime ran 16.6 seconds and retried three times before it gave up, and what it never
    reached was the model. The record already tells the two apart -- there is no exit code at all
    when the harness could not be started -- so the words follow the record."""
    from routemark import cli
    machine, repo = ready
    assert cli.main(["delegate", "--project", str(repo), "--task", str(contract(machine)),
                     "--harness", "opencode", "--provider", "fakeprovider",
                     "--model", "a-model-this-harness-does-not-have"]) == 1
    out = capsys.readouterr().out
    assert "not found on this machine" not in out, out
    assert "opencode exited 1." in out and "It did no work" in out, out
    assert "opencode's own error: UnknownError" in out, out
    # Everything true of any failure that did no work is still said.
    assert "routemark abandon --run " in out, out
    assert "routemark judge" not in out and "may hold a result" not in out, out
    assert "routemark delegate --project " in out, "the honest retry is not offered"
