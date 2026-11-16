"""SAFE-4: where a hit came from. Brought in by the attempt, or already there at the start commit.

The founder's wording (2026-09-23): "A hit that was already in the project when
the attempt started (the same text, in the same file, and no more often) was
not brought in by the attempt: it is said, with where it is, and it does not
block." Everything else is brought in: new text, text moved to another file,
changed text, one more copy of it. When unsure, brought in.

These drive `credentials.scan` with a stand-in for the start commit: a callable
that answers what was at a path. The real one reads the project's own
repository (`copy.AtTheStart`); here a dict stands in for it, so the rule is
tested on its own and nothing here runs git.

Every credential is built at run time from fragments, never a literal.
"""

from __future__ import annotations

import os
import subprocess

import pytest

from routemark import copy, credentials
from routemark.errors import Problem


def _key(seed: str = "a1B2c3D4") -> str:
    return "sk-" + (seed + "e5F6g7H8") * 2  # a provider-key shape, synthetic


def _private_key(body: str) -> str:
    opens = "-----" + "BEGIN" + " PRIVATE " + "KEY" + "-----"
    closes = "-----" + "END" + " PRIVATE " + "KEY" + "-----"
    return f"{opens}\n{body}\n{body}\n{closes}\n"


def _start(files: dict[str, str] | None = None, links: dict[str, str] | None = None,
           unreadable: tuple[str, ...] = (), too_large: tuple[str, ...] = ()):
    """What the start commit held, as the scanner asks it: path -> (what, bytes) or None."""
    files, links = files or {}, links or {}
    directories = {"/".join(path.split("/")[:n]) for path in [*files, *links]
                   for n in range(1, path.count("/") + 1)}
    asked: list[bytes] = []

    def before(path: bytes):
        asked.append(path)
        name = os.fsdecode(path)
        if name in unreadable:
            raise OSError("could not be read")
        if name in too_large:
            return ("file", b"0" * (credentials.MAX_SCAN_BYTES + 1))
        if name in files:
            return ("file", files[name].encode())
        if name in links:
            return ("link", links[name].encode())
        if name in directories:
            return ("directory", None)
        return None

    before.asked = asked
    return before


def _where(entries) -> list[tuple[str, int]]:
    return sorted((one["path"], one["line"]) for one in entries)


# --- the one case that does not block ------------------------------------------


def test_the_same_key_in_the_same_file_no_more_often_is_already_there(tmp_path):
    (tmp_path / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": f"KEY = '{_key()}'\n"}))
    assert scan["hits"] == [], scan
    assert _where(scan["already_there"]) == [("fixture.py", 1)], scan
    assert scan["complete"] is True


def test_already_there_keeps_kind_path_and_line_and_never_the_value(tmp_path):
    (tmp_path / "fixture.py").write_text(f"\n\nKEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": f"KEY = '{_key()}'\n"}))
    assert {tuple(sorted(one)) for one in scan["already_there"]} == {("kind", "line", "path")}
    assert {one["line"] for one in scan["already_there"]} == {3}, "a moved line is still the same file"
    assert _key() not in repr(scan)


def test_fewer_copies_than_at_the_start_are_already_there(tmp_path):
    (tmp_path / "fixture.py").write_text(f"A = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": f"A = '{_key()}'\nB = '{_key()}'\n"}))
    assert scan["hits"] == [] and scan["already_there"], scan


# --- everything else is brought in ---------------------------------------------


def test_a_new_key_in_a_new_file_is_brought_in(tmp_path):
    (tmp_path / "new.py").write_text(f"KEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start({"README.md": "A project.\n"}))
    assert _where(scan["hits"]) == [("new.py", 1)], scan
    assert scan["already_there"] == []


def test_a_key_moved_to_another_file_is_brought_in(tmp_path):
    (tmp_path / "b.py").write_text(f"KEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start({"a.py": f"KEY = '{_key()}'\n"}))
    assert _where(scan["hits"]) == [("b.py", 1)], scan
    assert scan["already_there"] == []


def test_one_more_copy_in_the_same_file_brings_every_copy_in(tmp_path):
    # Which copy is the new one cannot be told, so none of them is excused.
    (tmp_path / "fixture.py").write_text(f"A = '{_key()}'\nB = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": f"A = '{_key()}'\n"}))
    assert _where(scan["hits"]) == [("fixture.py", 1), ("fixture.py", 2)], scan
    assert scan["already_there"] == []


def test_a_changed_key_is_brought_in(tmp_path):
    (tmp_path / "fixture.py").write_text(f"KEY = '{_key('Z9y8X7w6')}'\n")
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": f"KEY = '{_key()}'\n"}))
    assert _where(scan["hits"]) == [("fixture.py", 1)], scan
    assert scan["already_there"] == []


def test_a_private_key_whose_body_changed_under_the_same_header_is_brought_in(tmp_path):
    # The rule matches the header line alone, and a header is the same for every
    # key: what is compared is the key's whole block, header and body.
    (tmp_path / "id").write_text(_private_key("QkJCQkJCQkJCQkJC"))
    scan = credentials.scan(tmp_path, before=_start({"id": _private_key("QUFBQUFBQUFBQUFB")}))
    assert _where(scan["hits"]) == [("id", 1)], scan
    same = credentials.scan(tmp_path, before=_start({"id": _private_key("QkJCQkJCQkJCQkJC")}))
    assert same["hits"] == [] and _where(same["already_there"]) == [("id", 1)], same


def test_a_file_the_start_could_not_be_read_for_brings_its_hits_in(tmp_path):
    (tmp_path / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start({"fixture.py": f"KEY = '{_key()}'\n"},
                                                    unreadable=("fixture.py",)))
    assert _where(scan["hits"]) == [("fixture.py", 1)], scan
    assert scan["complete"] is True, "the result was scanned whole; only the comparison failed"


def test_a_file_too_large_to_scan_at_the_start_brings_its_hits_in(tmp_path):
    (tmp_path / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start(too_large=("fixture.py",)))
    assert _where(scan["hits"]) == [("fixture.py", 1)], scan


def test_a_file_that_was_a_link_at_the_start_is_brought_in(tmp_path):
    (tmp_path / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path, before=_start(links={"fixture.py": f"KEY = '{_key()}'\n"}))
    assert _where(scan["hits"]) == [("fixture.py", 1)], scan


# --- names and links -----------------------------------------------------------


def test_a_name_is_already_there_only_when_the_start_had_that_exact_path(tmp_path):
    (tmp_path / f"{_key()}.txt").write_text("nothing\n")
    there = credentials.scan(tmp_path, before=_start({f"{_key()}.txt": "nothing\n"}))
    assert there["hits"] == [] and len(there["already_there"]) == 1, there
    elsewhere = credentials.scan(tmp_path, before=_start({f"old/{_key()}.txt": "nothing\n"}))
    assert len(elsewhere["hits"]) == 1 and elsewhere["already_there"] == [], elsewhere


def test_a_directory_name_is_already_there_when_the_start_had_that_directory(tmp_path):
    (tmp_path / _key()).mkdir()
    (tmp_path / _key() / "plain.txt").write_text("nothing\n")
    there = credentials.scan(tmp_path, before=_start({f"{_key()}/plain.txt": "nothing\n"}))
    assert there["hits"] == [], there
    new = credentials.scan(tmp_path, before=_start({"README.md": "x\n"}))
    assert new["hits"] and new["already_there"] == [], new


def test_a_link_is_already_there_only_with_the_same_text_at_the_same_path(tmp_path):
    (tmp_path / "to").symlink_to(f"/nowhere/{_key()}")
    same = credentials.scan(tmp_path, before=_start(links={"to": f"/nowhere/{_key()}"}))
    assert same["hits"] == [] and len(same["already_there"]) == 1, same
    other = credentials.scan(tmp_path, before=_start(links={"to": f"/elsewhere/{_key()}"}))
    assert len(other["hits"]) == 1 and other["already_there"] == [], other
    was_a_file = credentials.scan(tmp_path, before=_start({"to": f"/nowhere/{_key()}"}))
    assert len(was_a_file["hits"]) == 1 and was_a_file["already_there"] == [], was_a_file


# --- nothing to compare with ---------------------------------------------------


def test_without_a_start_to_compare_with_every_hit_is_brought_in_as_before(tmp_path):
    (tmp_path / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    scan = credentials.scan(tmp_path)
    assert _where(scan["hits"]) == [("fixture.py", 1)]
    assert "already_there" not in scan, "a scan compared with nothing says nothing was already there"


def test_the_start_is_asked_only_about_paths_with_something_found(tmp_path):
    (tmp_path / "plain.py").write_text("nothing here\n")
    (tmp_path / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    before = _start({"fixture.py": f"KEY = '{_key()}'\n"})
    credentials.scan(tmp_path, before=before)
    assert set(before.asked) == {b"fixture.py"}, before.asked


# --- the real start: read out of the project's own repository ------------------


def _repository(tmp_path, files: dict[str, bytes], links: dict[str, str] | None = None):
    repo = tmp_path / "project"
    repo.mkdir()
    for name, body in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_bytes(body)
    for name, target in (links or {}).items():
        (repo / name).symlink_to(target)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, env=env, check=True,
                          capture_output=True, text=True).stdout.strip()
    return repo, head


def test_the_start_is_read_out_of_the_real_repository_by_path(tmp_path):
    repo, head = _repository(tmp_path, {"a.py": b"one\n", "sub/b.py": b"two\n"}, {"to": "/nowhere"})
    (repo / "a.py").write_bytes(b"changed since, and not committed\n")  # the start is the commit, not the disk
    with copy.AtTheStart(repo, head, most=credentials.MAX_SCAN_BYTES) as start:
        assert start(b"a.py") == ("file", b"one\n")
        assert start(b"sub/b.py") == ("file", b"two\n")
        assert start(b"to") == ("link", b"/nowhere")
        assert start(b"sub") == ("directory", None)
        assert start(b"missing.py") is None
        assert start(b"a.py") == ("file", b"one\n"), "asked twice, answered the same"


def test_a_file_too_large_at_the_start_is_not_read_and_cannot_be_compared(tmp_path):
    repo, head = _repository(tmp_path, {"big.bin": b"0" * 64, "small.py": b"x\n"})
    with copy.AtTheStart(repo, head, most=16) as start:
        with pytest.raises(LookupError):
            start(b"big.bin")
        assert start(b"small.py") == ("file", b"x\n")


def test_a_start_commit_that_is_not_there_cannot_be_read_at_all(tmp_path):
    repo, _ = _repository(tmp_path, {"a.py": b"one\n"})
    with pytest.raises(Problem):
        copy.AtTheStart(repo, "0" * 40, most=credentials.MAX_SCAN_BYTES)


def test_the_real_start_sorts_a_fixture_already_there_and_a_new_one_brought_in(tmp_path):
    repo, head = _repository(tmp_path, {"fixture.py": f"KEY = '{_key()}'\n".encode()})
    result = tmp_path / "result"
    result.mkdir()
    (result / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    (result / "new.py").write_text(f"KEY = '{_key('Q1w2E3r4')}'\n")
    with copy.AtTheStart(repo, head, most=credentials.MAX_SCAN_BYTES) as start:
        scan = credentials.scan(result, before=start)
    assert _where(scan["hits"]) == [("new.py", 1)], scan
    assert _where(scan["already_there"]) == [("fixture.py", 1)], scan


# --- the wiring every deciding scan goes through, and the one line it says ------


def test_a_start_that_cannot_be_read_brings_every_hit_in_and_says_so_in_one_line(tmp_path):
    from routemark import delegate
    repo, _ = _repository(tmp_path, {"fixture.py": f"KEY = '{_key()}'\n".encode()})
    result = tmp_path / "result"
    result.mkdir()
    (result / "fixture.py").write_text(f"KEY = '{_key()}'\n")
    said: list[str] = []
    scan = delegate.scan_against_the_start(result, repo, "0" * 40, said.append)
    assert _where(scan["hits"]) == [("fixture.py", 1)], scan
    assert "already_there" not in scan, scan
    assert len(said) == 1 and "brought in" in said[0], said
    assert _key() not in said[0]


def test_already_there_is_said_as_one_fact_with_a_handful_of_files_named():
    from routemark import delegate
    many = {"already_there": [{"path": f"f{n}.py", "line": 1, "kind": "provider API key"}
                              for n in range(8)] + [{"path": "f0.py", "line": 2, "kind": "JWT"}]}
    said = delegate.already_there_in_words(many, "c4c68b5" + "0" * 33)
    assert said.startswith("9 credential-shaped strings were already in c4c68b5, unchanged, in 8 files ("), said
    assert "f0.py, f1.py, f2.py, f3.py, f4.py and 3 more" in said, said
    one = delegate.already_there_in_words(
        {"already_there": [{"path": f"{_key()}.txt", "line": 0, "kind": "provider API key in a file name"}]},
        "c4c68b5")
    assert one.startswith("1 credential-shaped string was already in c4c68b5, unchanged, in 1 file ("), one
    assert _key() not in one, "a name that is a credential was said back"
    for nothing in ({}, {"already_there": []}, {"already_there": "all of it"}, {"already_there": [3]}, None):
        assert delegate.already_there_in_words(nothing, "c4c68b5") is None, nothing


def test_whatever_the_already_there_list_holds_a_blocking_hit_stays_a_numbered_finding():
    # A pin, not a new behaviour: the numbering reads `hits` and `unscanned` and
    # nothing beside them, so no shape of that list can excuse a hit that blocks.
    from routemark import judge
    hit = {"path": "added.py", "line": 1, "kind": "provider API key"}
    for beside in ("junk", [hit], [{"path": 3}], None):
        scan = {"complete": True, "hits": [hit], "unscanned": [], "already_there": beside}
        assert [(one["number"], one["path"]) for one in judge.the_findings_of(scan)] == [(1, "added.py")]
