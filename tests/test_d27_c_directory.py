"""A hidden check's own directory is made and taken away through ONE descriptor (JUDGE-2).

On a sandboxed project each hidden check's HOME and temporary directory sit in a directory of its
own, `hidden-<16 hex>`, inside the checks' write root, `<state home>/work/<run id>.checks`. These are
ordinary file-handling tests with harmless directories: the write root, or a directory above it,
turned into a link to somewhere else; a name already taken; a hard link, inside a directory left
read-only, to a file that also has a name outside. In each, nothing outside the hidden check's own
directory is made, removed or changed, and nothing this call did not make is removed.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from routemark import judge, sandbox, state

RUN = "20260927T000000-abcdef"
TAKEN = "0" * 16  # the random part a test makes the next hidden directory's name collide with


def _quiet(_):
    pass


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    where = tmp_path.resolve() / "state"
    monkeypatch.setenv("ROUTEMARK_HOME", str(where))
    state.open_home()
    (where / "work").mkdir()
    return where


@pytest.fixture
def export(tmp_path) -> Path:
    where = tmp_path / "export"
    where.mkdir()
    return where


def _the_next_name_is_taken(monkeypatch) -> str:
    monkeypatch.setattr(judge, "secrets", SimpleNamespace(token_hex=lambda _n: TAKEN))
    return judge.HIDDEN_HOME + TAKEN


def _snapshot(top: Path) -> dict[str, tuple[int, str | None]]:
    """Every entry under `top`: its mode and, for a file, what it holds."""
    seen = {}
    for path in sorted(top.rglob("*")):
        facts = path.lstat()
        seen[str(path.relative_to(top))] = (
            facts.st_mode, path.read_text() if stat.S_ISREG(facts.st_mode) else None)
    return seen


def test_a_write_root_that_is_a_link_leads_nowhere_and_what_it_points_at_is_left_as_it_was(
        home, export, tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    taken = _the_next_name_is_taken(monkeypatch)
    (elsewhere / taken / "inner").mkdir(parents=True)
    (elsewhere / taken / "inner" / "kept.txt").write_text("the user's own\n")
    (elsewhere / "notes.txt").write_text("the user's notes\n")
    before = _snapshot(elsewhere)
    root = home / "work" / (RUN + judge.CHECKS)
    root.symlink_to(elsewhere)
    ran = export / "it-ran.txt"
    check = judge._run_check(f"touch {ran}", export, _quiet, own_home_in=root)
    assert check["exit_code"] is None and "could not be started" in check["could_not_run"], check
    assert not ran.exists(), "the check was started with its home behind a link"
    assert _snapshot(elsewhere) == before, "what the write root's link points at was changed"


def test_a_directory_above_the_write_root_turned_into_a_link_makes_nothing_in_the_other_tree(
        home, export, tmp_path):
    other = tmp_path / "other-tree"
    (other / (RUN + judge.CHECKS)).mkdir(parents=True)
    (other / "notes.txt").write_text("the user's notes\n")
    before = _snapshot(other)
    (home / "work").rmdir()
    (home / "work").symlink_to(other)
    root = home / "work" / (RUN + judge.CHECKS)
    ran = export / "home.txt"
    check = judge._run_check(f'echo "$HOME" > {ran}', export, _quiet, own_home_in=root)
    assert check["exit_code"] is None and "could not be started" in check["could_not_run"], check
    assert not ran.exists(), "the check was started with its home in another tree"
    assert _snapshot(other) == before, "a hidden check's directory was made in the other tree"


def test_the_write_root_named_by_its_real_path_is_still_taken(home, export):
    """The path the sandbox module hands over is resolved already; that is the ordinary case."""
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()
    check = judge._run_check('echo "HOME=$HOME"', export, _quiet, own_home_in=root)
    assert check["exit_code"] == 0, check
    said = check["output"].split("=", 1)[1]
    assert Path(said).parent.parent == root.resolve()
    assert list(root.iterdir()) == []


def test_a_write_root_that_is_not_where_routemark_keeps_them_is_not_taken(export, tmp_path, home):
    somewhere = tmp_path / "somewhere" / (RUN + judge.CHECKS)
    somewhere.mkdir(parents=True)
    ran = export / "it-ran.txt"
    check = judge._run_check(f"touch {ran}", export, _quiet, own_home_in=somewhere)
    assert check["exit_code"] is None and "could not be started" in check["could_not_run"], check
    assert not ran.exists()
    assert list(somewhere.iterdir()) == []


def test_when_the_directory_cannot_be_made_nothing_anywhere_is_removed(home, export, monkeypatch):
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()
    taken = _the_next_name_is_taken(monkeypatch)
    (root / taken / "inner").mkdir(parents=True)
    (root / taken / "inner" / "kept.txt").write_text("already here\n")
    before = _snapshot(root)
    ran = export / "it-ran.txt"
    check = judge._run_check(f"touch {ran}", export, _quiet, own_home_in=root)
    assert check["exit_code"] is None and "could not be started" in check["could_not_run"], check
    assert not ran.exists()
    assert _snapshot(root) == before, "a directory this call did not make was taken away"


def test_taking_away_never_changes_the_mode_of_a_file_with_a_name_outside(home, export, tmp_path):
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("the user's own\n")
    os.chmod(outside, 0o400)
    try:
        check = judge._run_check(f'mkdir "$HOME/ro" && ln {outside} "$HOME/ro/hard" && chmod a-w "$HOME/ro"',
                                 export, _quiet, own_home_in=root)
        assert check["exit_code"] == 0, check
        assert oct(stat.S_IMODE(outside.stat().st_mode)) == oct(0o400), \
            "the mode of a file outside was changed through its hard link"
        assert outside.read_text() == "the user's own\n"
        assert outside.stat().st_nlink == 1
        assert list(root.iterdir()) == [], "the hidden check's directory was left behind"
    finally:
        os.chmod(outside, 0o600)


def test_a_directory_a_check_left_with_no_permissions_at_all_is_still_taken_away(home, export):
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()
    check = judge._run_check('mkdir -p "$HOME/x/y" && echo marker > "$HOME/x/y/m.txt" && chmod 000 "$HOME/x/y" '
                             '"$HOME/x"', export, _quiet, own_home_in=root)
    assert check["exit_code"] == 0, check
    assert list(root.iterdir()) == []


def test_the_write_root_itself_is_never_changed(home, export):
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()
    os.chmod(root, 0o755)
    judge._run_check('mkdir "$HOME/x" && chmod a-w "$HOME/x"', export, _quiet, own_home_in=root)
    assert oct(stat.S_IMODE(root.stat().st_mode)) == oct(0o755)
    assert list(root.iterdir()) == []


def test_a_link_inside_the_hidden_directory_is_removed_as_a_link(home, export, tmp_path):
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()
    outside = tmp_path / "outside-dir"
    (outside / "inner").mkdir(parents=True)
    (outside / "inner" / "kept.txt").write_text("kept\n")
    os.chmod(outside / "inner", 0o555)
    try:
        before = _snapshot(outside)
        check = judge._run_check(f'ln -s {outside} "$HOME/out" && ln -s {outside}/inner "$TMPDIR/in" && '
                                 f'chmod a-w "$HOME" "$TMPDIR"', export, _quiet, own_home_in=root)
        assert check["exit_code"] == 0, check
        assert _snapshot(outside) == before
        assert list(root.iterdir()) == []
    finally:
        os.chmod(outside / "inner", 0o755)


def test_the_home_and_its_temporary_directory_are_inside_the_hidden_directory(home, export):
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()
    check = judge._run_check('echo "$HOME"; echo "$TMPDIR"', export, _quiet, own_home_in=root)
    here, there = map(Path, check["output"].splitlines())
    assert here.name == sandbox.HOME and there.name == sandbox.TMP
    assert here.parent == there.parent and here.parent.parent == root.resolve()


def _open_descriptors() -> int:
    return len(os.listdir("/dev/fd"))


def test_a_removal_that_raises_still_closes_the_write_root_s_descriptor(home, export, monkeypatch):
    """The write root's descriptor is the anchor for the whole call: whatever the removal does
    with an error of its own, that descriptor must not outlive this call."""
    root = home / "work" / (RUN + judge.CHECKS)
    root.mkdir()

    def _breaks(anchor, own):
        raise RuntimeError("the removal itself broke")

    monkeypatch.setattr(judge, "_take_away_a_home", _breaks)
    before = _open_descriptors()
    with pytest.raises(RuntimeError, match="the removal itself broke"):
        judge._run_check("true", export, _quiet, own_home_in=root)
    assert _open_descriptors() == before, "the write root's descriptor leaked"
