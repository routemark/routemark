"""A hidden check's own home, the edges (JUDGE-2, the founder, 2026-09-27).

`tests/charter/test_judge_2_hidden_home_guarantees.py` holds the guarantee through the command
line. These hold the edges of the one mechanism, `judge.run_hidden_checks` and the `own_home_in`
it hands `judge._run_check`: what is started when the home is not empty or is a link, what the
home is made as, that it goes when the check is stopped or left read-only, that an open project's
hidden checks have exactly the ordinary environment, and that nothing of the environment but the
home's own variables changes.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from routemark import judge, sandbox, state


def _quiet(_):
    pass


def _said(check) -> dict[str, str]:
    return dict(line.split("=", 1) for line in check["output"].splitlines() if "=" in line)


@pytest.fixture
def held(tmp_path, monkeypatch) -> Path:
    """The checks' write root where Routemark keeps it: `<state home>/work/<run id>.checks`."""
    home = tmp_path.resolve() / "state"
    monkeypatch.setenv("ROUTEMARK_HOME", str(home))
    state.open_home()
    where = home / "work" / ("20260927T000000-abcdef" + judge.CHECKS)
    where.mkdir(parents=True)
    return where


@pytest.fixture
def export(tmp_path) -> Path:
    where = tmp_path / "export"
    where.mkdir()
    return where


def test_a_home_that_is_not_empty_when_the_check_is_to_start_is_a_check_that_could_not_be_started(
        held, export, monkeypatch):
    made = judge._make_a_home

    def and_something_arrives(anchor, own):
        made(anchor, own)
        (held / own / sandbox.HOME / "arrived.txt").write_text("marker\n")

    monkeypatch.setattr(judge, "_make_a_home", and_something_arrives)
    ran = export / "it-ran.txt"
    check = judge._run_check(f"touch {ran}", export, _quiet, own_home_in=held)
    assert check["exit_code"] is None and "could not be started" in check["could_not_run"], check
    assert "not empty" in check["could_not_run"]
    assert not ran.exists(), "the check was started in a home that was not empty"
    assert list(held.iterdir()) == [], "the home that was not empty was left behind"


def test_something_beside_the_home_and_its_temporary_directory_is_not_empty_either(held, export, monkeypatch):
    made = judge._make_a_home

    def and_something_arrives_beside(anchor, own):
        made(anchor, own)
        (held / own / "beside.txt").write_text("marker\n")

    monkeypatch.setattr(judge, "_make_a_home", and_something_arrives_beside)
    check = judge._run_check("true", export, _quiet, own_home_in=held)
    assert check["exit_code"] is None and "not empty" in check["could_not_run"], check


def test_a_link_where_the_home_was_made_is_never_followed_and_the_check_is_not_started(
        held, export, tmp_path, monkeypatch):
    elsewhere = tmp_path / "somewhere-else"
    (elsewhere / sandbox.HOME).mkdir(parents=True)
    (elsewhere / sandbox.TMP).mkdir()
    made = judge._make_a_home

    def and_it_turns_into_a_link(anchor, own):
        made(anchor, own)
        judge._take_away(held / own)
        (held / own).symlink_to(elsewhere)

    monkeypatch.setattr(judge, "_make_a_home", and_it_turns_into_a_link)
    ran = export / "it-ran.txt"
    check = judge._run_check(f"touch {ran}", export, _quiet, own_home_in=held)
    assert check["exit_code"] is None and "could not be started" in check["could_not_run"], check
    assert not ran.exists()
    assert (elsewhere / sandbox.HOME).is_dir(), "the link was followed and what it led to taken away"
    assert list(held.iterdir()) == [], "the link was left in the write root"


def test_the_home_is_made_0700_under_a_name_nobody_can_guess_and_a_new_one_each_time(held, export):
    # `ls -ld` reads the same on BSD's and GNU's `ls` (their `stat`s take different flags): the first
    # ten characters, `drwx------`, are a directory of mode 700 with no special bit.
    look = 'echo "HOME=$HOME"; echo "MODE=$(ls -ld "$(dirname "$HOME")" | cut -c1-10)"'
    first, second = (_said(judge._run_check(look, export, _quiet, own_home_in=held)) for _ in range(2))
    assert first["MODE"] == "drwx------" and second["MODE"] == "drwx------", (first, second)
    names = [Path(said["HOME"]).parent.name for said in (first, second)]
    assert all(re.fullmatch(judge.HIDDEN_HOME + "[0-9a-f]{16}", name) for name in names), names
    assert names[0] != names[1]
    assert all(Path(said["HOME"]).parent.parent == held for said in (first, second))


def test_a_check_stopped_at_the_bound_takes_its_home_with_it(held, export, monkeypatch):
    monkeypatch.setattr(judge, "CHECK_TIMEOUT_SECONDS", 1)
    check = judge._run_check('echo x > "$HOME/left.txt"; sleep 5', export, _quiet, own_home_in=held)
    assert check["exit_code"] is None and "was stopped" in check["could_not_run"], check
    assert list(held.iterdir()) == []


def test_a_check_that_cannot_be_started_at_all_takes_its_home_with_it(held, tmp_path):
    check = judge._run_check("true", tmp_path / "no-such-export", _quiet, own_home_in=held)
    assert check["exit_code"] is None, check
    assert list(held.iterdir()) == []


def test_only_the_home_s_own_variables_differ_from_an_ordinary_check_and_no_git_variable_is_added(
        held, export, monkeypatch):
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("THE_USERS_OWN_SETTING", "still-here")
    ordinary = _said(judge._run_check("env", export, _quiet))
    hidden = _said(judge._run_check("env", export, _quiet, own_home_in=held))
    differ = {name for name in set(ordinary) | set(hidden) if ordinary.get(name) != hidden.get(name)}
    assert differ <= set(sandbox.a_home_at("h", "t")), differ
    assert {"HOME", "TMPDIR", "TMPPREFIX"} <= differ
    assert not [name for name in hidden if name.startswith("GIT_")], hidden
    assert hidden["THE_USERS_OWN_SETTING"] == "still-here"


def test_on_an_open_project_a_hidden_check_has_exactly_the_environment_an_ordinary_check_has(export):
    """An open project's checks run in the user's own home, and its hidden checks with them: an empty
    home there would take away `pip install --user` modules, the git identity and uv's cache."""
    ordinary = _said(judge._run_check("env", export, _quiet))
    (hidden,) = judge.run_hidden_checks(["env"], export, _quiet, None)
    assert _said(hidden) == ordinary
    assert _said(hidden)["HOME"] == os.environ["HOME"]


def test_no_hidden_check_on_an_open_project_makes_nothing(export):
    assert judge.run_hidden_checks([], export, _quiet, None) == []
    assert list(export.iterdir()) == []


def test_a_home_a_check_left_read_only_is_still_taken_away(held, export):
    """Go's module cache is stored read-only; `chmod -R a-w` leaves the same shape."""
    check = judge._run_check('mkdir -p "$HOME/x/y" && echo marker > "$HOME/x/y/marker.txt" && '
                             'chmod -R a-w "$HOME/x" && chmod a-w "$TMPDIR"', export, _quiet, own_home_in=held)
    assert check["exit_code"] == 0, check
    assert list(held.iterdir()) == [], "a hidden check's home left read-only was left behind"


def test_taking_a_read_only_home_away_never_follows_a_link_out_of_it(held, export, tmp_path):
    outside = tmp_path / "outside"
    (outside / "inner").mkdir(parents=True)
    (outside / "inner" / "kept.txt").write_text("the user's\n")
    kept_mode = os.stat(outside / "inner" / "kept.txt").st_mode & 0o777
    os.chmod(outside / "inner", 0o555)
    os.chmod(outside, 0o555)
    try:
        check = judge._run_check(f'ln -s {outside} "$HOME/out" && ln -s {outside}/inner/kept.txt "$HOME/kept" && '
                                 'mkdir -p "$HOME/x" && ln -s ../out "$HOME/x/out" && chmod a-w "$HOME/x" "$HOME"',
                                 export, _quiet, own_home_in=held)
        assert check["exit_code"] == 0, check
        assert list(held.iterdir()) == []
        assert (outside / "inner" / "kept.txt").read_text() == "the user's\n"
        assert oct(os.stat(outside).st_mode & 0o777) == oct(0o555)
        assert oct(os.stat(outside / "inner").st_mode & 0o777) == oct(0o555)
        assert oct(os.stat(outside / "inner" / "kept.txt").st_mode & 0o777) == oct(kept_mode)
    finally:
        os.chmod(outside, 0o755)
        os.chmod(outside / "inner", 0o755)


def test_the_sandbox_environment_is_what_it_was_before_the_list_was_shared(tmp_path):
    fence = sandbox.Sandbox(profile=tmp_path / "p.sb", write_root=tmp_path, home=tmp_path / "home",
                            tmp=tmp_path / "t", adds={"ADDED": "by-the-adapter"})
    home = str(tmp_path / "home")
    assert fence.environment({"KEPT": "yes", "GIT_DIR": "/x", "HOME": "/real"}) == {
        "KEPT": "yes",
        "ADDED": "by-the-adapter",
        "HOME": home,
        "TMPDIR": str(tmp_path / "t"),
        "TMPPREFIX": f"{tmp_path / 't'}/zsh",
        "XDG_DATA_HOME": f"{home}/.local/share",
        "XDG_CONFIG_HOME": f"{home}/.config",
        "XDG_CACHE_HOME": f"{home}/.cache",
        "XDG_STATE_HOME": f"{home}/.local/state",
        "GIT_CONFIG_NOSYSTEM": "1",
    }
