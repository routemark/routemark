"""Track A of the round of 2026-10-08: a fresh attempt starts with the judged result's files (DELEG-8).

The founder's answer of 2026-10-07 ("1 A", `docs/requirements.md`, the Acme A5 report): "the fresh
copy starts with the judged result's files in it, as the last attempt left them. Judging and merging
do not change: every check, hidden check and credential scan runs again on the whole result. A clean
start is a delegation without --after, as now. The harness switch is not a Routemark stop". What it
answers: on run `20261007T194735-f599d7` a delegate on another harness was given a fresh copy and only
the NAMES of the fourteen files the last attempt had changed, and rebuilt them in 1,445 seconds.

Driven the way a user does, through the command line, on the pretend machine, against both fake
harnesses. What a fresh copy holds is read from a picture of it taken BEFORE the harness has done
anything (`keeps_a_picture_of_its_copy`), and its tree is worked out here from those files
(`hash_tree`), never taken from Routemark's own word for it.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project, hash_tree  # noqa: E402
from test_merge_guarantees import git  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one

FAKE_PRIME = REPO / "tests" / "fakes" / "bin" / "prime-agent"

REWRITTEN = "rewritten by the first attempt\n"
# Bytes a text conversion would change: a carriage return, a NUL, and no newline at the end.
EXACT_BYTES = b"one\r\ntwo\x00three"


def a_project_with_both_harnesses(machine: Machine) -> Path:
    """A project whose start commit holds two files, on a machine with the fake OpenCode and the fake Prime."""
    repo = a_project(machine)
    shutil.copy2(FAKE_PRIME, machine.bin / "prime-agent")
    (repo / "old.txt").write_text("in the project from the start\n")
    git(repo, "add", "--", "old.txt")
    git(repo, "commit", "-q", "-m", "a second file")
    return repo


def keeps_a_picture_of_its_copy(machine: Machine, executable: str) -> Path:
    """A wrapper first on PATH: started for a run, it copies its directory as it stands, then runs the fake.

    The picture is the copy BEFORE the harness has read or written anything, links kept as links and
    modes as they are. Where it lands is handed back.
    """
    picture = machine.tmp / f"what-{executable}-was-started-in"
    real = machine.bin / f"{executable}-real"
    shutil.move(machine.bin / executable, real)
    wrapper = machine.bin / executable
    wrapper.write_text(f'#!/bin/sh\ncase "$1" in run|-p) cp -RPp . "{picture}" ;; esac\nexec "{real}" "$@"\n')
    wrapper.chmod(0o755)
    return picture


def the_tree_of(picture: Path) -> str:
    """The git tree of a picture's files, worked out here. Its own `.git` is no part of a result."""
    shutil.rmtree(picture / ".git")
    return hash_tree(picture)


def what_the_first_attempt_did(copy: Path) -> None:
    """Every kind of change a result holds: rewritten, deleted, added, executable, deep, exact bytes, a link."""
    (copy / "README.md").write_text(REWRITTEN)
    (copy / "old.txt").unlink()
    (copy / "notes" / "deep").mkdir(parents=True)
    (copy / "notes" / "deep" / "note.txt").write_text("a file two directories down\n")
    (copy / "tool.sh").write_text("#!/bin/sh\necho a tool\n")
    (copy / "tool.sh").chmod(0o755)
    (copy / "data.bin").write_bytes(EXACT_BYTES)
    os.symlink("notes/deep/note.txt", copy / "latest")


def a_judged_attempt(machine: Machine, repo: Path, harness: str, does=None, verdict: str | None = "fail", **more):
    """One run on `harness`, `does` done to its private copy, judged, and reviewed on the tree judged."""
    started, account = routemark.delegate(machine, repo, harness=harness, **more)
    assert started.returncode == 0, started.stdout + started.stderr
    if does is not None:
        does(Path(account["copy"]))
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    if verdict is not None:
        said, _ = routemark.verdict(machine, account["run"], verdict, None, found["tree"],
                                    blocking=["it is not finished"] if verdict == "fail" else ())
        assert said.returncode == 0, said.stdout + said.stderr
    return account, found


# --- the fresh copy holds the judged result before the harness starts ---------------------------------


def test_a_continuation_on_another_harness_starts_with_the_earlier_attempts_files_byte_for_byte(machine):
    repo = a_project_with_both_harnesses(machine)
    first, found = a_judged_attempt(machine, repo, "prime", does=what_the_first_attempt_did)
    picture = keeps_a_picture_of_its_copy(machine, "opencode")

    done, second = routemark.delegate(machine, repo, after=first["run"], harness="opencode")

    assert done.returncode == 0, done.stdout + done.stderr
    assert second["resumed"] is False and second["copy"] != first["copy"], "another harness did not get a fresh copy"
    # The fake OpenCode reads README.md as its first act and logs what it read.
    assert f"readme={REWRITTEN.strip()}\n" in machine.harness_log(), \
        "the harness did not read the earlier attempt's file in the copy it was started in"
    assert (picture / "README.md").read_text() == REWRITTEN
    assert not (picture / "old.txt").exists(), "a file the judged result deleted is in the fresh copy"
    assert (picture / "notes" / "deep" / "note.txt").read_text() == "a file two directories down\n"
    assert (picture / "data.bin").read_bytes() == EXACT_BYTES, "a file's bytes were changed on the way"
    assert os.access(picture / "tool.sh", os.X_OK), "an executable came across without its executable bit"
    assert os.readlink(picture / "latest") == "notes/deep/note.txt", "a link did not come across as a link"
    assert git(picture, "rev-parse", "HEAD") == first["start_commit"], \
        "something was committed into the copy, or it does not stand on the commit the earlier attempt started from"
    assert the_tree_of(picture) == found["tree"], \
        "the files the harness was started with are not the judged result, byte for byte"
    assert second["start_commit"] == first["start_commit"], \
        "the next judgement would not read the whole result against the commit the earlier attempt started from"


def test_the_other_way_round_a_prime_attempt_starts_with_what_opencode_was_judged_as(machine):
    repo = a_project_with_both_harnesses(machine)
    first, found = a_judged_attempt(machine, repo, "opencode", does=what_the_first_attempt_did)
    picture = keeps_a_picture_of_its_copy(machine, "prime-agent")

    done, second = routemark.delegate(machine, repo, after=first["run"], harness="prime")

    assert done.returncode == 0, done.stdout + done.stderr
    assert second["resumed"] is False and second["harness"] == "prime"
    assert the_tree_of(picture) == found["tree"], \
        "the files the harness was started with are not the judged result, byte for byte"


# --- what is said of it, to the user and to the delegate ----------------------------------------------


def test_the_user_is_told_the_fresh_copy_starts_with_the_judged_result_and_the_delegate_is_told_too(machine):
    repo = a_project_with_both_harnesses(machine)
    first, _ = a_judged_attempt(machine, repo, "prime", does=what_the_first_attempt_did)
    before = len(machine.harness_log())

    done, second = routemark.delegate(machine, repo, after=first["run"], harness="opencode")

    assert done.returncode == 0, done.stdout + done.stderr
    run = first["run"]
    assert (f"A fresh private copy of the commit run {run} started from, because this attempt goes to opencode "
            f"and run {run} went to prime, which is a different delegate's memory. It starts with the files of "
            "that run's judged result in it, as the last attempt left them. A fresh attempt costs more: the "
            "delegate is given the findings and what the last attempt changed, and pays again to learn the "
            "rest of the task.") in done.stderr, done.stderr
    told = machine.harness_log()[before:].rsplit("task=", 1)[1]
    listed = told.split("What your last attempt changed, which this copy starts with:\n", 1)
    assert len(listed) == 2, f"the delegate was not told its copy starts with the last attempt's work:\n{told}"
    named = listed[1].split("\n\n", 1)[0].splitlines()
    assert named == ["- README.md", "- data.bin", "- delegate-output.txt", "- latest", "- notes/deep/note.txt",
                     "- old.txt", "- tool.sh"], named
    assert "does not have" not in told


# --- judging does not change: the whole result is read against the same start --------------------------


def a_key() -> str:
    """A provider-key shape, synthetic, built here so no literal sits in the repository."""
    return "sk-" + "r1T2y3U4i5O6p7A8" * 2


def test_a_credential_the_last_attempt_left_is_found_again_as_brought_in_by_the_next_judgement(machine):
    """"Every check, hidden check and credential scan runs again on the whole result": nothing is
    committed into the fresh copy, so a key the last attempt left is still the chain's to answer for."""
    repo = a_project_with_both_harnesses(machine)

    def leaves_a_key(copy: Path) -> None:
        (copy / "settings.env").write_text(f"API_KEY={a_key()}\n")

    first, found = a_judged_attempt(machine, repo, "prime", does=leaves_a_key)
    assert {hit["path"] for hit in found["credential_scan"]["hits"]} == {"settings.env"}, \
        "the first judgement did not find the key, so this proves nothing"

    done, second = routemark.delegate(machine, repo, after=first["run"], harness="opencode")
    assert done.returncode == 0, done.stdout + done.stderr
    judged, again = routemark.judge(machine, second["run"])

    assert judged.returncode == 0, judged.stdout + judged.stderr
    scan = again["credential_scan"]
    assert scan["hits"] == found["credential_scan"]["hits"], \
        "a key the last attempt left in a file the fresh copy started with was not found again as it was"
    assert routemark.already_there(scan) == [], \
        "the key was read as already in the project when the attempt started, so it would not block a merge"
    assert "settings.env" in again["changed"] and "delegate-output.txt" in again["changed"], \
        "the next judgement does not read the last attempt's work as part of the result"


def test_a_fresh_attempt_made_after_the_branch_moved_merges_on_top_of_where_the_branch_is(machine):
    """"Merging does not change." The fresh copy stands on the commit the last attempt started from,
    as the chain's own copy would, so what landed on the branch since is not in it and is not taken
    back by it: the result is the same change, and its merge is DELEG-3's, on top of the branch."""
    repo = a_project_with_both_harnesses(machine)
    first, _ = a_judged_attempt(machine, repo, "prime", does=what_the_first_attempt_did)
    (repo / "landed.txt").write_text("the user's own work, landed meanwhile\n")
    git(repo, "add", "--", "landed.txt")
    git(repo, "commit", "-q", "-m", "The user landed this between the two attempts")
    moved_to = git(repo, "rev-parse", "HEAD")

    done, second = routemark.delegate(machine, repo, after=first["run"], harness="opencode")
    assert done.returncode == 0, done.stdout + done.stderr
    assert second["start_commit"] == first["start_commit"] != moved_to
    judged, found = routemark.judge(machine, second["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    assert "landed.txt" not in found["changed"], "the result reads as changing what landed since it started"
    said, _ = routemark.verdict(machine, second["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged, record = routemark.merge(machine, second["run"])

    assert merged.returncode == 0, merged.stdout + merged.stderr
    assert record.get("merged_on_top_of") == moved_to
    assert (repo / "landed.txt").read_text() == "the user's own work, landed meanwhile\n"
    assert (repo / "README.md").read_text() == REWRITTEN and not (repo / "old.txt").exists()
    assert (repo / "data.bin").read_bytes() == EXACT_BYTES


def test_nothing_of_the_hidden_acceptance_is_in_the_fresh_copy(machine):
    """JUDGE-2: the hidden half is kept with the run. What a hidden check left in the export it ran on
    is no part of the judged tree, and the fresh copy is written from that tree and nothing else."""
    repo = a_project_with_both_harnesses(machine)
    hidden = routemark.hidden_acceptance(
        machine, ["echo the-hidden-check-was-here > left-by-the-hidden-check.txt"])
    first, found = a_judged_attempt(machine, repo, "prime", hidden=hidden)
    assert Path(found["export"], "left-by-the-hidden-check.txt").is_file(), \
        "the hidden check left nothing where it ran, so this proves nothing"
    picture = keeps_a_picture_of_its_copy(machine, "opencode")

    done, second = routemark.delegate(machine, repo, after=first["run"], harness="opencode")

    assert done.returncode == 0, done.stdout + done.stderr
    assert routemark.run_record(machine, second["run"])["hidden"] == 1, "the hidden half did not carry across"
    assert not (picture / "left-by-the-hidden-check.txt").exists(), \
        "what a hidden check left in the export is in the delegate's fresh copy"
    held = b"".join(path.read_bytes() for path in picture.rglob("*") if path.is_file() and not path.is_symlink()
                    and ".git" not in path.relative_to(picture).parts)
    assert b"the-hidden-check-was-here" not in held and b"left-by-the-hidden-check" not in held, \
        "the hidden acceptance reached the delegate's copy"
