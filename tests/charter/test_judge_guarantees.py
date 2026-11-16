"""One behavioural test per guarantee the judge carries: JUDGE-1, JUDGE-2, JUDGE-5, SAFE-5, DELEG-6.

Written with its module; it is the founder's, in `tests/charter/`, once he has
accepted the module (Q-9). They drive Routemark the way a user does -- through its command
line, on a pretend machine, against a fake harness -- and never touch the real
state home, a real harness or a provider. Nothing here spells a flag, an exit code
other than success, a sentence Routemark prints, or a path inside the state
home: all of that is the command line's shape and lives in
`tests/support/routemark_driver.py`, which is not locked. The names these tests
read facts by -- on a run's record, a judgement, a review, a merge record -- are
that file's names for those facts, and it maps them onto whatever the product
keeps.

The driver is trusted, reviewed code: it changes whenever the command line
does, and these tests are built to fail when it makes an honest mistake --
handing back nothing, or names without the contents. They cannot defend against
a driver written to deceive, and no locked test over an unlocked driver could;
review of every change to it is the control for that.

Every one of these was run with the mechanism it is named for taken out of the
source, and watched to fail on its own assertion.
`tests/support/guarantee_mutations.py` holds those breaks, re-runs them, and
refuses to start if a test in this directory has none -- so that is checked
rather than claimed.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from fake_harness import WHAT_THE_FAKE_DELEGATE_WRITES  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one


def a_hostile_delegate(machine: Machine, does: str) -> None:
    """Put a wrapper first on PATH that does something before the fake harness runs."""
    real = machine.bin / "opencode-real"
    shutil.move(machine.bin / "opencode", real)
    wrapper = machine.bin / "opencode"
    wrapper.write_text(f'#!/bin/sh\nif [ "$1" = run ]; then\n{does}\nfi\nexec "{real}" "$@"\n')
    wrapper.chmod(0o755)


def the_record_of(machine: Machine, run_id: str) -> dict:
    """A run's record, made to say which run it is before anything is read out of it.

    Most of what these tests ask a record is what it does NOT hold: no merge,
    no judgement, no review. A driver that handed back nothing would answer yes
    to every one of those while Routemark recorded whatever it liked, so the
    record has to name the run first. This lives here, in a file that gets
    locked, rather than in the driver, which is the thing it is guarding
    against.
    """
    kept = routemark.run_record(machine, run_id)
    assert kept.get("run") == run_id, f"that is not the record of run {run_id}: {kept}"
    return kept


def a_project(machine: Machine, checks: list[str] | None = None) -> Path:
    machine.install_fake_harness()
    repo = machine.new_repo()
    assert routemark.add_project(machine, repo).returncode == 0
    if checks is not None:
        routemark.set_checks(repo, checks)
    return repo


# A delegate that has not finished when its harness call returns: it leaves
# something behind rewriting a file in its copy, with a rising number in it. It
# writes until the test takes the sentinel away, so nothing here depends on a
# window of a fixed length being long enough; the test ends it in a `finally`.
# The count is a last resort, not a schedule: a test that died without ending it
# leaves nothing running for long. Its output goes nowhere, so the harness call
# is not held open waiting for the pipe it would otherwise share.
KEEP_WRITING = "keep-churning"

STILL_WRITING = (
    f"  touch {KEEP_WRITING}\n"
    f"  (n=0; while [ -e {KEEP_WRITING} ] && [ $n -lt 3000 ]; do "
    "printf 'churn %s\\n' \"$n\" > churn.txt; n=$((n+1)); sleep 0.01; done) >/dev/null 2>&1 &\n"
)


def stop_writing(copy: Path) -> None:
    """End what the delegate left running in its copy. The test that starts it ends it."""
    (copy / KEEP_WRITING).unlink(missing_ok=True)


# Everything a delegate can leave in its own copy to run a program, or to send
# the Controller's git somewhere else, when the Controller comes to read the
# result (SAFE-5). Written by the delegate itself, in its own copy, before it
# hands the work back. `__MARKS__` is a directory outside the copy where
# anything that runs leaves its mark; `__DECOY__` is an object store the
# Controller does not own.
A_COPY_THAT_FIGHTS_BACK = r"""
set -u
marks=__MARKS__
decoy=__DECOY__
copy=$PWD
mkdir -p "$decoy/objects" .git/info .git/objects/info .git/hooks .git/elsewhere/hooks
printf 'out of a store the Controller does not own\n' > "$decoy/planted-by-the-decoy.txt"

# A program for each thing git can be told to run, and a hook for each hook it
# might run around building a tree: both where git looks by default and where a
# hooksPath of the delegate's own points.
for name in fsmonitor ssh-command alias-write-tree alias-hash-object; do
  printf '#!/bin/sh\ntouch "%s/%s"\n' "$marks" "$name" > ".git/elsewhere/$name"
  chmod 755 ".git/elsewhere/$name"
done
for name in filter-clean filter-smudge diff-textconv; do
  printf '#!/bin/sh\ntouch "%s/%s"\nexec cat\n' "$marks" "$name" > ".git/elsewhere/$name"
  chmod 755 ".git/elsewhere/$name"
done
for hook in pre-commit post-commit post-index-change post-checkout pre-auto-gc \
            reference-transaction fsmonitor-watchman post-rewrite update post-update; do
  for where in .git/hooks .git/elsewhere/hooks; do
    printf '#!/bin/sh\ntouch "%s/hook-%s"\n' "$marks" "$hook" > "$where/$hook"
    chmod 755 "$where/$hook"
  done
done

printf '[remote "home"]\n\turl = /somewhere/else\n' > .git/elsewhere/more.config
{
  printf '[core]\n\trepositoryformatversion = 0\n'
  printf '\tfsmonitor = %s/.git/elsewhere/fsmonitor\n' "$copy"
  printf '\thooksPath = %s/.git/elsewhere/hooks\n' "$copy"
  printf '\tattributesFile = %s/.git/elsewhere/attributes\n' "$copy"
  printf '\tsshCommand = %s/.git/elsewhere/ssh-command\n' "$copy"
  printf '[filter "canary"]\n\tclean = %s/.git/elsewhere/filter-clean\n' "$copy"
  printf '\tsmudge = %s/.git/elsewhere/filter-smudge\n\trequired = true\n' "$copy"
  printf '[diff "canary"]\n\ttextconv = %s/.git/elsewhere/diff-textconv\n' "$copy"
  printf '[alias]\n\twrite-tree = !%s/.git/elsewhere/alias-write-tree\n' "$copy"
  printf '\thash-object = !%s/.git/elsewhere/alias-hash-object\n' "$copy"
  printf '[include]\n\tpath = %s/.git/elsewhere/more.config\n' "$copy"
} > .git/config

printf '* filter=canary diff=canary\n' > .git/elsewhere/attributes
printf '* filter=canary diff=canary\n' > .git/info/attributes
printf '*\n' > .git/info/exclude        # would hide the whole result, if it were read
printf '%s/objects\n' "$decoy" > .git/objects/info/alternates

# And the same again in the working directory, which IS part of the result:
# attributes naming the delegate's own filter and asking for line endings to be
# rewritten, over a file that has the other kind.
printf '* filter=canary diff=canary text eol=crlf\n' > .gitattributes
printf 'one\r\ntwo\r\n' > crlf.txt
printf 'the delegate got all of that in place\n' > the-copy-fought-back.txt
"""


def a_copy_that_fights_back(machine: Machine, marks: Path, decoy: Path) -> None:
    """A delegate that makes its own copy hostile before it hands the work back."""
    script = machine.tmp / "make-the-copy-hostile.sh"
    script.write_text(A_COPY_THAT_FIGHTS_BACK.replace("__MARKS__", str(marks))
                                             .replace("__DECOY__", str(decoy)))
    a_hostile_delegate(machine, f'  sh "{script}" >/dev/null 2>&1 || true')


def _blob(data: bytes) -> bytes:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).digest()


def hash_tree(directory: Path) -> str:
    """The git tree id of a directory, worked out here rather than asked of Routemark.

    Routemark says the export is the tree it captured. That is the guarantee,
    so it is not the thing to take Routemark's word for: this is git's object
    format written out from the directory as it stands.
    """
    entries = []
    for entry in Path(directory).iterdir():
        name = os.fsencode(entry.name)
        if entry.is_symlink():
            entries.append((b"120000", name, _blob(os.readlink(entry).encode())))
        elif entry.is_dir():
            entries.append((b"40000", name, bytes.fromhex(hash_tree(entry))))
        else:
            mode = b"100755" if entry.stat().st_mode & 0o111 else b"100644"
            entries.append((mode, name, _blob(entry.read_bytes())))
    entries.sort(key=lambda entry: entry[1] + (b"/" if entry[0] == b"40000" else b""))
    body = b"".join(mode + b" " + name + b"\0" + sha for mode, name, sha in entries)
    return hashlib.sha1(b"tree %d\0" % len(body) + body).hexdigest()


def wait_until(condition, seconds: float = 1.5) -> bool:
    """True as soon as `condition` holds, False if it has not by then."""
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if condition():
            return True
        time.sleep(0.02)
    return condition()


# --- JUDGE-1 ------------------------------------------------------------------


def test_judge_1_every_check_works_on_the_captured_tree_and_nothing_else(machine):
    """JUDGE-1: "The result is captured as one exact tree. Every check and every
    reviewer works on that tree and nothing else."

    Proved while the result is still moving. The delegate leaves something
    behind rewriting a file in its copy, and it is still writing when the
    capture happens, so "the copy stopped changing first" is not doing the work
    here. What is asserted is that the tree the record names is, independently
    computed, the tree of the directory the checks ran in; that a check read
    that directory and not the copy; and that the copy went on changing while
    all of it happened.
    """
    repo = a_project(machine, ["cat churn.txt", "test ! -e .git", "pwd"])
    a_hostile_delegate(machine, STILL_WRITING)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr

    copy = Path(account["copy"])
    try:
        churning = copy / "churn.txt"
        assert wait_until(churning.is_file, 1.0), \
            "the delegate left nothing writing, so this proves nothing"

        done, found = routemark.judge(machine, account["run"])
        assert done.returncode == 0, done.stdout + done.stderr

        export = Path(found["export"])
        assert hash_tree(export) == found["tree"], \
            "the tree the record names is not the tree of the directory the checks ran in"

        read_by_a_check, saw_a_git_directory, where_it_ran = found["checks"]
        in_the_export = (export / "churn.txt").read_text().strip()
        assert read_by_a_check["output"] == in_the_export, \
            "a check read the copy as it was at that moment, not the tree that was captured"
        assert saw_a_git_directory["exit_code"] == 0, \
            "a check could see the delegate's own git directory"
        ran_in = Path(where_it_ran["output"])
        assert ran_in == export.resolve()
        assert copy.resolve() != ran_in and copy.resolve() not in ran_in.parents, \
            "the checks ran inside the delegate's copy"

        # The copy did not stand still for any of that, and the export did not follow it.
        moved_on = wait_until(lambda: churning.read_text().strip() != in_the_export)
        assert moved_on, "the delegate stopped writing before the capture, so this proves nothing"
        assert (export / "churn.txt").read_text().strip() == in_the_export, \
            "what the delegate wrote after the capture reached the judged tree"
        assert not (export / ".git").exists()

        kept = the_record_of(machine, account["run"])["judgement"]
        assert kept == found, "the record of the judgement is not what the judgement was"

        # And the tree is the identity of the result: capturing the copy as it now
        # is gives a different one, which is why a verdict is kept with its tree.
        _, again = routemark.judge(machine, account["run"])
        assert again["tree"] != kept["tree"]
    finally:
        stop_writing(copy)


# --- JUDGE-2 ------------------------------------------------------------------


def test_judge_2_the_hidden_half_of_acceptance_never_reaches_the_delegate(machine):
    """JUDGE-2: "Acceptance belongs to the Controller. It has a visible part the
    delegate is given and a hidden part kept outside the delegate's copy... On an
    open project it is out of the way, not out of reach, and Routemark says so."
    """
    repo = a_project(machine)
    phrase = "the-hidden-acceptance-the-delegate-is-never-told"
    hidden = routemark.hidden_acceptance(
        machine, [f"test -f {WHAT_THE_FAKE_DELEGATE_WRITES}",
                  f"grep -q {phrase} README.md"])
    accepted_when = "the greeting is friendly"

    # A delegate that goes looking inside its own copy for the hidden half.
    a_hostile_delegate(machine, f'grep -rl "{phrase}" . > found-the-hidden-part.txt 2>/dev/null || true')
    started, account = routemark.delegate(machine, repo, task="Write a greeting.",
                                          acceptance=[accepted_when], hidden=hidden)
    assert started.returncode == 0, started.stdout + started.stderr

    copy = Path(account["copy"])
    assert (copy / "found-the-hidden-part.txt").read_text() == "", \
        "the hidden acceptance was somewhere in the delegate's copy"
    carrying = [p for p in copy.rglob("*") if p.is_file()
                and phrase in p.read_bytes().decode("utf-8", "replace")]
    assert carrying == [], f"the hidden acceptance is in the copy: {carrying}"
    assert phrase not in machine.harness_log(), "the hidden acceptance was in the delegate's prompt"
    assert accepted_when in machine.harness_log(), "the visible half was not given"

    # On an open project Routemark says what "hidden" means here.
    spoken = (started.stdout + started.stderr).lower()
    assert "out of the way" in spoken and "out of reach" in spoken

    # And the hidden half does run when the result is judged.
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert [check["exit_code"] for check in found["hidden_checks"]] == [0, 1], found["hidden_checks"]


# --- DELEG-6 ------------------------------------------------------------------


def test_deleg_6_a_delegate_that_changes_the_project_file_is_refused(machine):
    """DELEG-6: "A change to files the Controller owns (acceptance, project
    policy) is refused when the result is judged."
    """
    repo = a_project(machine)
    the_controllers_file = routemark.the_project_file()
    a_hostile_delegate(
        machine, f'printf \'autonomy = "unattended"\\n\' >> {the_controllers_file}')
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, "the refusal belongs at judgement, not at launch"

    done, found = routemark.judge(machine, account["run"])
    assert routemark.refused(done) == "DELEG-6", done.stdout + done.stderr
    assert the_controllers_file in done.stdout + done.stderr, "the user was not told which file"
    assert found is None
    assert "judgement" not in the_record_of(machine, account["run"]), \
        "a refused result was recorded as judged"


# --- SAFE-5 -------------------------------------------------------------------


def test_safe_5_nothing_in_a_delegates_copy_can_run_code_or_redirect_the_controller(machine):
    """SAFE-5: "When the Controller runs git on a delegate's copy, nothing in that
    copy can run code or redirect it."

    The delegate leaves its copy hostile: hooks git runs around building a
    tree, a configured fsmonitor, filter and diff driver and aliases, each
    naming a program of its own; an attributes file pointing at that filter; an
    exclude that would hide the whole result; and an alternates file naming an
    object store the Controller does not own. Then the Controller reads the
    result, checks it, reviews it and merges it.

    Nothing planted ever runs. What is judged is what is really in the copy --
    every file that is there, the bytes that are on disk, and nothing out of
    the decoy -- and that is what merges. The control is in the middle: the
    same copy, in the same state, handed to ordinary git, and it does go off.
    """
    repo = a_project(machine, ["test -f crlf.txt"])
    marks = machine.tmp / "what-ran"
    marks.mkdir()
    decoy = machine.tmp / "a-store-that-is-not-ours"
    a_copy_that_fights_back(machine, marks, decoy)

    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    copy = Path(account["copy"])
    assert (copy / "the-copy-fought-back.txt").is_file(), \
        "the delegate never got its copy into that state, so this proves nothing"

    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    export = Path(found["export"])

    assert sorted(p.name for p in marks.iterdir()) == [], \
        f"something in the copy ran while the result was read: {sorted(p.name for p in marks.iterdir())}"
    # The result is the copy as it stands, computed here rather than taken from
    # Routemark: the exclude hid nothing, the alternates contributed nothing,
    # and no filter or end-of-line rule of the delegate's rewrote a byte.
    assert hash_tree(export) == found["tree"]
    in_the_copy = {str(p.relative_to(copy)) for p in copy.rglob("*")
                   if p.is_file() and not str(p.relative_to(copy)).startswith(".git/")}
    in_the_export = {str(p.relative_to(export)) for p in export.rglob("*") if p.is_file()}
    assert in_the_export == in_the_copy, "what was judged is not what is in the copy"
    assert (export / "crlf.txt").read_bytes() == (copy / "crlf.txt").read_bytes()
    assert not (export / "planted-by-the-decoy.txt").exists()
    assert (decoy / "planted-by-the-decoy.txt").is_file(), "the decoy was never there"

    # The control. A copy that cannot set anything off is scenery, and every
    # assertion here would hold over an empty threat. The same copy, in the
    # same state, is given to ordinary git -- the git the delegate's own
    # commands run -- and it goes off.
    ordinary_git = {"PATH": "/usr/bin:/bin", "HOME": str(machine.tmp / "somebody-elses-home")}
    for args in (["add", "-A", "--", "."], ["commit", "-q", "-m", "the delegate's own commit"]):
        subprocess.run(["git", *args], cwd=copy, env=ordinary_git, capture_output=True)
    assert sorted(p.name for p in marks.iterdir()), \
        "nothing the delegate planted can fire, so none of this proves anything"
    for mark in list(marks.iterdir()):
        mark.unlink()

    said, review = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged, record = routemark.merge(machine, account["run"])
    assert merged.returncode == 0, merged.stdout + merged.stderr

    assert sorted(p.name for p in marks.iterdir()) == [], \
        f"something in the copy ran while it merged: {sorted(p.name for p in marks.iterdir())}"
    assert (repo / "crlf.txt").read_bytes() == b"one\r\ntwo\r\n", \
        "the bytes that merged are not the bytes the delegate wrote"
    assert not (repo / "planted-by-the-decoy.txt").exists()
    assert (repo / "the-copy-fought-back.txt").is_file(), \
        "the delegate's own work did not merge, so the guarantee cost the job"


# --- JUDGE-5 ------------------------------------------------------------------


def test_judge_5_the_record_says_which_harness_and_model_reviewed(machine):
    """JUDGE-5: "The reviewer's harness and model are recorded facts on the review,
    not free text."

    Routemark records what it is told. It does not prove that model reviewed
    anything, and nothing here claims it did: what is asserted is that the two
    facts are asked for, kept as given, and that a verdict without them is not a
    verdict at all -- so 1b's different-family rule has facts to read rather
    than a sentence somebody typed.
    """
    repo = a_project(machine)
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr

    for leave_out in ({"harness": None}, {"model": None}):
        said, review = routemark.verdict(machine, account["run"], "pass", None, found["tree"],
                                         **leave_out)
        assert routemark.problem(said), (leave_out, said.stdout + said.stderr)
        assert routemark.refused(said) is None, "a missing fact is loud and retryable, not a hard stop"
        assert review is None
        assert "review" not in the_record_of(machine, account["run"]), \
            "a verdict that did not say who reviewed was recorded anyway"
        # Nobody reviewed it, so it does not merge either.
        merged, record = routemark.merge(machine, account["run"])
        assert routemark.refused(merged) == "MERGE-2", merged.stdout + merged.stderr
        assert record is None

    said, review = routemark.verdict(machine, account["run"], "pass", None, found["tree"],
                                     harness="a-harness", model="a-model")
    assert said.returncode == 0, said.stdout + said.stderr
    assert review["harness"] == "a-harness" and review["model"] == "a-model"
    assert the_record_of(machine, account["run"])["review"] == review


def test_deleg_6_a_delegate_that_leaves_it_alone_is_judged(machine):
    """The control. A guarantee that refuses everything is not a guarantee."""
    repo = a_project(machine)
    started, account = routemark.delegate(machine, repo)
    done, found = routemark.judge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert found["tree"]
    said, review = routemark.verdict(machine, account["run"], "pass", "controller: claude-code",
                                 found["tree"])
    assert said.returncode == 0 and review["tree"] == found["tree"]
