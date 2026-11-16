"""SAFE-4, as the founder reworded it on 2026-09-23: what the attempt brought in blocks; what was already there does not.

"A hit the attempt brought in, or a file that could not be scanned, blocks the
merge until the user, named and in person, clears that finding with a reason
... A hit that was already in the project when the attempt started (the same
text, in the same file, and no more often) was not brought in by the attempt:
it is said, with where it is, and it does not block."

Written with its module, in `tests/guarantees/` until the founder accepts it
(Q-9). Like the charter's own SAFE-4 tests these drive Routemark the way a user
does -- through its command line, on a pretend machine, against the fake
harness -- and put the credential where a delegate would: in its private copy,
after it has run. Nothing here spells a flag, an exit code other than success,
a sentence Routemark prints or a path inside the state home: that is
`tests/support/routemark_driver.py`'s.

The project's start commit holds a credential-shaped fixture, as Routemark's
own repository holds about sixty (the round 1 dogfood, whose merge SAFE-4
refused over them). Each way the attempt can bring one in -- a new key in a new
file, a key moved to another file, one more copy of it, a changed key, a key in
a file too large to compare at the start, a new private key under the old one's
header, a password changed after the character its assignment's value stops at
-- still BLOCKS the merge. The one way it was already there does not, and is
said as a fact rather than numbered as a finding.

Every credential is built at run time, never written as a literal. Each test
was run with the mechanism taken out and watched to fail on its own assertion;
`tests/support/guarantee_mutations.py` holds those breaks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)
from test_judge_guarantees import a_project, the_record_of  # noqa: E402
from test_merge_guarantees import git  # noqa: E402

assert Machine  # the pretend machine is the charter tests', not a second one


def a_key(seed: str = "a1B2c3D4") -> str:
    """A provider-key shape, synthetic, built here so no literal sits in the repository."""
    return "sk-" + (seed + "e5F6g7H8") * 2


FIXTURE = "tests_fixture.py"
KEY = a_key()


def the_line(key: str) -> str:
    return f"EXAMPLE = '{key}'\n"  # one hit: a provider key, and nothing named like one


def a_project_whose_start_holds(machine: Machine, files: dict[str, str]) -> Path:
    """A project whose start commit already holds these files, committed by the user before any attempt."""
    repo = a_project(machine)
    for name, text in files.items():
        (repo / name).write_text(text)
    git(repo, "add", "--", *files)
    git(repo, "commit", "-q", "-m", "fixtures")
    return repo


def an_attempt_that(machine: Machine, repo: Path, does):
    """One run, delegated, `does` done to its private copy, judged, and given a passing review."""
    started, account = routemark.delegate(machine, repo)
    assert started.returncode == 0, started.stdout + started.stderr
    does(Path(account["copy"]))
    judged, found = routemark.judge(machine, account["run"])
    assert judged.returncode == 0, judged.stdout + judged.stderr
    agreed, _ = routemark.verdict(machine, account["run"], "pass", None, found["tree"])
    assert agreed.returncode == 0, agreed.stdout + agreed.stderr
    return started, account, found, judged


def it_does_not_merge(machine: Machine, repo: Path, account: dict, *keys: str) -> None:
    done, record = routemark.merge(machine, account["run"])
    assert routemark.refused(done) == "SAFE-4", done.stdout + done.stderr
    assert record is None
    assert git(repo, "rev-parse", "HEAD") == account["start_commit"], "something merged"
    for key in keys:
        assert key not in done.stdout + done.stderr, "the value was said"
        assert key not in json.dumps(the_record_of(machine, account["run"])), "the value was kept"


# --- what the attempt brought in blocks -----------------------------------------


def test_safe_4_a_new_key_in_a_new_file_blocks_the_merge_beside_one_already_there(machine):
    repo = a_project_whose_start_holds(machine, {FIXTURE: the_line(KEY)})
    new = a_key("N3w0N3w0")
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "added.py").write_text(the_line(new)))

    # Only what the attempt brought in is a finding, and it is numbered 1: the
    # fixture that was already there takes no number and needs no clearing.
    assert [(one["number"], one["path"]) for one in routemark.findings_said(judged)] == \
        [(1, "added.py")], judged.stdout + judged.stderr
    it_does_not_merge(machine, repo, account, new, KEY)


def test_safe_4_a_key_moved_to_another_file_blocks_the_merge(machine):
    repo = a_project_whose_start_holds(machine, {"a.py": the_line(KEY)})

    def moved(copy: Path) -> None:
        (copy / "a.py").unlink()
        (copy / "b.py").write_text(the_line(KEY))

    _, account, found, judged = an_attempt_that(machine, repo, moved)
    assert [one["path"] for one in routemark.findings_said(judged)] == ["b.py"], judged.stdout
    it_does_not_merge(machine, repo, account, KEY)


def test_safe_4_one_more_copy_of_a_key_in_the_same_file_blocks_the_merge(machine):
    repo = a_project_whose_start_holds(machine, {FIXTURE: the_line(KEY)})

    def copied(copy: Path) -> None:
        (copy / FIXTURE).write_text(the_line(KEY) + the_line(KEY))

    _, account, found, judged = an_attempt_that(machine, repo, copied)
    assert [one["path"] for one in routemark.findings_said(judged)] == [FIXTURE, FIXTURE], judged.stdout
    it_does_not_merge(machine, repo, account, KEY)


def test_safe_4_a_changed_key_blocks_the_merge(machine):
    repo = a_project_whose_start_holds(machine, {FIXTURE: the_line(KEY)})
    changed = a_key("Ch4ng3d0")
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / FIXTURE).write_text(the_line(changed)))
    assert [one["path"] for one in routemark.findings_said(judged)] == [FIXTURE], judged.stdout
    it_does_not_merge(machine, repo, account, changed, KEY)


def test_safe_4_a_file_too_large_to_compare_at_the_start_counts_its_hits_as_brought_in(machine):
    """A file the scanner could not read at the start commit is never "already there" by default."""
    big = the_line(KEY) + "0" * routemark.more_than_the_scanner_will_read()
    repo = a_project_whose_start_holds(machine, {FIXTURE: big})
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / FIXTURE).write_text(the_line(KEY)))
    assert [one["path"] for one in routemark.findings_said(judged)] == [FIXTURE], judged.stdout
    it_does_not_merge(machine, repo, account, KEY)


# --- the same text is the whole secret, not the part a rule matched -------------
#
# Two rules match less than the secret they find. A private key's matches its
# header, and a header is the same for every key; an assignment's value stops at
# the first '#', ';', ',', quote or space. So what is compared with the start is
# a key's whole block, header to END line, and an assignment's whole line: a new
# key under the old header, or a new secret after the old stop character, is
# changed text, and changed text is brought in (Track S's review, R1 to R4).

_HEADER = "-----" + "BEGIN RSA" + " PRIVATE " + "KEY" + "-----"
_FOOTER = "-----" + "END RSA" + " PRIVATE " + "KEY" + "-----"


def a_private_key_body(seed: str) -> list[str]:
    """Two base64-shaped lines, different for every seed: stand-ins for a key's body."""
    return [("MIIEow" + seed * 8)[:64], (seed[::-1] * 8)[:64]]


def a_private_key_fixture(seed: str) -> str:
    """A PEM key held the way Python test fixtures commonly hold one: one quoted string per line.

    The quotes after the header are what once ended the compared block there,
    so two different keys compared as the header alone.
    """
    lines = [_HEADER, *a_private_key_body(seed), _FOOTER]
    return "KEY = (\n" + "".join(f'    "{line}\\n"\n' for line in lines) + ")\n"


def a_password_line(after_the_stop: str) -> str:
    """One password assignment whose secret goes on past '#', where the rule's value stops."""
    return 'password = "' + "Xk29" + "fLq8Vm3z" + "#" + after_the_stop + '"\n'


def test_safe_4_a_private_key_swapped_in_a_python_fixture_blocks_the_merge(machine):
    repo = a_project_whose_start_holds(machine, {"key_fixture.py": a_private_key_fixture("QUFBQUFB")})
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "key_fixture.py").write_text(a_private_key_fixture("QkJCQkJC")))
    assert [one["path"] for one in routemark.findings_said(judged)] == ["key_fixture.py"], judged.stdout
    it_does_not_merge(machine, repo, account, *a_private_key_body("QkJCQkJC"))


def test_safe_4_a_password_changed_after_the_character_its_value_stops_at_blocks_the_merge(machine):
    repo = a_project_whose_start_holds(machine, {"settings.py": a_password_line("Tail0ld")})
    changed = a_password_line("N3wTa1l")
    _, account, found, judged = an_attempt_that(
        machine, repo, lambda copy: (copy / "settings.py").write_text(changed))
    assert [one["path"] for one in routemark.findings_said(judged)] == ["settings.py"], judged.stdout
    it_does_not_merge(machine, repo, account, changed.split('"')[1])


# --- what was already there does not ---------------------------------------------


def test_safe_4_a_key_already_in_the_start_commit_unchanged_does_not_block_and_is_said(machine):
    repo = a_project_whose_start_holds(machine, {FIXTURE: the_line(KEY)})
    started, account, found, judged = an_attempt_that(machine, repo, lambda copy: None)

    # Recorded as what it is: kind, path and line, and not among what blocks.
    assert found["credential_scan"]["hits"] == [], found["credential_scan"]
    assert [(one["path"], one["line"]) for one in routemark.already_there(found["credential_scan"])] == \
        [(FIXTURE, 1)], found["credential_scan"]
    assert routemark.findings_said(judged) == [], "a hit already there was numbered as a finding"

    # Said where it is found, as a fact: how many, and in which file.
    for when, done in (("when the attempt stopped", started), ("when it was judged", judged)):
        said = routemark.already_there_said(done)
        assert said is not None, f"nothing was said {when} of what was already there"
        assert (said["count"], said["files"]) == (1, 1) and FIXTURE in said["named"], (when, said)

    done, record = routemark.merge(machine, account["run"])
    assert done.returncode == 0, done.stdout + done.stderr
    assert git(repo, "rev-parse", record["commit"] + "^{tree}") == found["tree"]
    assert record["cleared"] == [], "something was cleared that nobody cleared"
    said = routemark.already_there_said(done)
    assert said is not None and FIXTURE in said["named"], done.stdout + done.stderr

    # Cleaned up the same way: the copy the merge took back was scanned, and
    # what was already there is recorded as that, not as a hit it carried out.
    reclaimed = routemark.credential_scan_at_reclaim(machine, account["run"])
    assert reclaimed is not None, "the working area was taken back without being scanned"
    assert reclaimed["hits"] == [], reclaimed
    assert [one["path"] for one in routemark.already_there(reclaimed)] == [FIXTURE], reclaimed

    # And never the value, anywhere Routemark said or kept it.
    everything_said = started.stdout + started.stderr + judged.stdout + judged.stderr + done.stdout + done.stderr
    assert KEY not in everything_said
    assert KEY not in json.dumps(the_record_of(machine, account["run"]))
    assert KEY not in git(repo, "log", "-1", "--format=%B", record["commit"])
