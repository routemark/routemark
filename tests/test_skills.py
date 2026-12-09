"""SKILL-5, INST-3, Q-18: skills are kept once in the home and linked into a Controller.

Two folders. `shipped/` is Routemark's, replaced whole by an update. `own/` is
what was made on this machine, and an update never opens it. Linking into a
Controller waits for the user, every new link of it.
"""

from __future__ import annotations

import importlib.util
import io
import os
import stat
from pathlib import Path

import pytest
import routemark_driver as routemark

from routemark import cli

REPO = Path(__file__).resolve().parent.parent


def _pretend_machine():
    """The pretend machine the charter tests use: one definition, loaded by path.

    The charter's conftest is a conftest, so it is imported here by its file
    rather than by a name that would collide with pytest's own loading of it.
    """
    where = REPO / "tests" / "charter" / "conftest.py"
    spec = importlib.util.spec_from_file_location("the_pretend_machine", where)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Machine


@pytest.fixture
def machine(tmp_path):
    """A pretend machine with Claude Code on it.

    Routemark links into the Controllers it can SEE (the founder, 2026-09-22),
    and what it sees is a Controller's own home. So a machine that these tests
    describe as having Claude Code has to have one; a test about a machine
    WITHOUT a Controller makes its own.
    """
    made = _pretend_machine()(tmp_path)
    (made.user_home / ".claude").mkdir(parents=True, exist_ok=True)
    return made


@pytest.fixture
def bare_machine(tmp_path):
    """A pretend machine with no Controller on it at all."""
    return _pretend_machine()(tmp_path)


@pytest.fixture
def in_process(machine, monkeypatch):
    """The command line run in this process, on the pretend machine, with somebody there.

    `project add` is asked for agreement this way already: the question and the
    `--yes` that stands in for it are the command line's, so this is where the
    asking is watched.
    """
    monkeypatch.setenv("HOME", str(machine.user_home))
    monkeypatch.setenv("ROUTEMARK_HOME", str(machine.state))
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    return machine


def nothing_ships(machine):
    """A stand-in for a release that ships no skills at all: the set is then the test's."""
    return routemark.skills_that_ship(machine, {})


def links_in(where: Path) -> dict:
    """What is in the Controller's skills directory: name -> where it points, or what it is."""
    if not where.is_dir():
        return {}
    found = {}
    for path in sorted(where.iterdir()):
        found[path.name] = str(path.readlink()) if path.is_symlink() else "not a link"
    return found


def a_controller(plan, name) -> dict:
    """One Controller's entry in a plan, by name. Fails plainly when it is not in it."""
    found = [c for c in plan["controllers"] if c["name"] == name]
    assert len(found) == 1, f"{name} is not the one Controller in {plan['controllers']}"
    return found[0]


def codex_is_on_this_machine(machine) -> Path:
    """Make the sign Routemark reads to know Codex is here: Codex's own home.

    Never `shutil.which`: the suite would then answer differently on a machine
    that happens to have Codex installed, and the pretend machine's whole point
    is that it does not depend on what is really here.
    """
    home = machine.user_home / ".codex"
    home.mkdir(parents=True, exist_ok=True)
    return home


# --- 1. where skills are kept ------------------------------------------------


def test_the_home_keeps_shipped_and_own_in_two_folders(machine):
    where = routemark.where_skills_are(machine)
    assert where["shipped"].parent == where["own"].parent
    assert where["shipped"] != where["own"]
    assert machine.state in where["shipped"].parents, where["shipped"]


def test_the_controller_is_found_through_the_environments_home(machine):
    """Never a hard-coded absolute path: the pretend machine's HOME redirects it."""
    where = routemark.where_skills_are(machine)
    assert machine.user_home in where["claude"].parents, where["claude"]


def test_looking_at_the_skills_creates_nothing(machine):
    routemark.where_skills_are(machine)
    assert not machine.state.exists()


# --- 2. install shows first, and waits ---------------------------------------


def test_install_shows_what_it_will_link_and_does_nothing_without_the_yes(machine):
    routemark.a_skill_of_this_machines_own(machine, "a-skill")
    where = routemark.where_skills_are(machine)
    done, plan = routemark.skills_install(machine, agree=False)
    assert done.returncode == 0, done.stdout + done.stderr
    assert [entry["name"] for entry in plan["linked"]] == []
    assert "a-skill" in [entry["name"] for entry in plan["to_link"]]
    assert not where["claude"].exists(), "a link was made before anyone said yes"


def test_what_it_will_link_says_where_each_link_would_point(machine):
    routemark.a_skill_of_this_machines_own(machine, "a-skill")
    _, plan = routemark.skills_install(machine, agree=False)
    (entry,) = [e for e in plan["to_link"] if e["name"] == "a-skill"]
    assert entry["points_at"].endswith("a-skill")
    assert str(machine.state) in entry["points_at"]


def test_install_links_every_shipped_and_own_skill(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.a_skill_of_this_machines_own(machine, "also-mine")
    shipped = routemark.skills_that_ship(
        machine, {"theirs": routemark.a_skill_text("theirs")})
    done, plan = routemark.skills_install(machine, shipped=shipped)
    assert done.returncode == 0
    where = routemark.where_skills_are(machine)
    assert set(links_in(where["claude"])) == {"mine", "also-mine", "theirs"}


def test_every_link_points_into_the_home(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    shipped = routemark.skills_that_ship(
        machine, {"theirs": routemark.a_skill_text("theirs")})
    routemark.skills_install(machine, shipped=shipped)
    where = routemark.where_skills_are(machine)
    for name, points_at in links_in(where["claude"]).items():
        assert str(machine.state) in points_at, f"{name} points outside the home: {points_at}"
        assert Path(points_at).is_dir(), f"{name} points at nothing"


def test_a_second_install_with_nothing_new_changes_nothing(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    shipped = nothing_ships(machine)
    routemark.skills_install(machine, shipped=shipped)
    where = routemark.where_skills_are(machine)
    before = links_in(where["claude"])
    _, plan = routemark.skills_install(machine, shipped=shipped)
    assert plan["to_link"] == []
    assert [e["name"] for e in plan["already"]] == ["mine"]
    assert links_in(where["claude"]) == before


def test_a_new_skill_is_the_only_one_asked_about_the_second_time(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    shipped = nothing_ships(machine)
    routemark.skills_install(machine, shipped=shipped)
    routemark.a_skill_of_this_machines_own(machine, "newer")
    _, plan = routemark.skills_install(machine, agree=False, shipped=shipped)
    assert [e["name"] for e in plan["to_link"]] == ["newer"]


def test_install_creates_the_controllers_directory_only_after_the_yes(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    where = routemark.where_skills_are(machine)
    routemark.skills_install(machine, agree=False, shipped=nothing_ships(machine))
    assert not where["claude"].exists()
    routemark.skills_install(machine, agree=True, shipped=nothing_ships(machine))
    assert where["claude"].is_dir()


def test_install_creates_own_when_it_is_missing_and_leaves_it_empty(machine):
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    assert where["own"].is_dir()
    assert list(where["own"].iterdir()) == []


# --- the asking itself, the way `project add` asks ---------------------------


def test_at_a_terminal_it_asks_before_linking_and_no_means_no(in_process, monkeypatch, capsys):
    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    asked = []
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or "n")
    assert cli.main(["skills", "install"]) == 0
    assert len(asked) == 1, asked
    assert "mine" in capsys.readouterr().out
    assert not routemark.where_skills_are(machine)["claude"].exists()


def test_at_a_terminal_yes_links_them(in_process, monkeypatch):
    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    assert cli.main(["skills", "install"]) == 0
    assert "mine" in links_in(routemark.where_skills_are(machine)["claude"])


def test_with_nothing_new_to_link_it_says_so_and_asks_nothing(in_process, monkeypatch, capsys):
    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    assert cli.main(["skills", "install"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", _nobody_should_be_asked)
    assert cli.main(["skills", "install"]) == 0
    assert "nothing new" in capsys.readouterr().out.lower()


def _nobody_should_be_asked(prompt=""):
    raise AssertionError(f"the user was asked something with nothing new to link: {prompt!r}")


def test_the_install_says_how_many_skills_this_version_ships(in_process):
    """Principle 3, parked finding from the MacBook pilot upgrade, 2026-09-21.

    After an upgrade, `skills install --yes` refreshed the shipped skills and
    then said only "There is nothing new to link", so there was no way to tell
    the shipped skills had changed. One line, built from what the refresh
    itself returns, is said either way.
    """
    from routemark import skills

    machine = in_process
    shipped = routemark.skills_that_ship(
        machine, {"a": routemark.a_skill_text("a"), "b": routemark.a_skill_text("b")})
    said: list[str] = []
    skills.install(agree=True, shipped=shipped, say=said.append)
    assert any("2" in line and "brought up to this version" in line for line in said), said


def test_with_nobody_there_it_shows_and_says_how_to_agree(in_process, monkeypatch, capsys):
    """`project add`'s precedent: no terminal means it shows, creates nothing, and says --yes."""
    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: False)
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert cli.main(["skills", "install"]) == 0
    assert "--yes" in capsys.readouterr().out
    assert not routemark.where_skills_are(machine)["claude"].exists()


# --- 3. what it never touches ------------------------------------------------


@pytest.mark.parametrize("what", ["a directory", "a file", "a link elsewhere"])
def test_something_of_the_same_name_that_is_not_ours_is_left_alone(machine, what, tmp_path):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    where = routemark.where_skills_are(machine)
    where["claude"].mkdir(parents=True)
    theirs = where["claude"] / "mine"
    if what == "a directory":
        theirs.mkdir()
        (theirs / "SKILL.md").write_text("The user's own skill.\n")
        before = (theirs / "SKILL.md").read_bytes()
    elif what == "a file":
        theirs.write_text("not a skill at all\n")
        before = theirs.read_bytes()
    else:
        somewhere = tmp_path / "somewhere-else"
        somewhere.mkdir()
        theirs.symlink_to(somewhere)
        before = str(theirs.readlink())

    done, plan = routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert done.returncode == 0
    assert [e["name"] for e in plan["left_alone"]] == ["mine"]
    assert plan["left_alone"][0]["why"]
    assert [e["name"] for e in plan["linked"]] == []
    _, gone = routemark.skills_remove(machine)
    assert [e["name"] for e in gone["removed"]] == []

    if what == "a link elsewhere":
        assert theirs.is_symlink() and str(theirs.readlink()) == before
    elif what == "a directory":
        assert (theirs / "SKILL.md").read_bytes() == before
    else:
        assert theirs.read_bytes() == before


def test_an_own_skill_with_a_shipped_name_is_never_linked_over_the_shipped_one(machine):
    routemark.a_skill_of_this_machines_own(machine, "the-loop")
    shipped = routemark.skills_that_ship(
        machine, {"the-loop": routemark.a_skill_text("the-loop")})
    _, plan = routemark.skills_install(machine, shipped=shipped)
    where = routemark.where_skills_are(machine)
    points_at = links_in(where["claude"])["the-loop"]
    assert str(where["shipped"]) in points_at, points_at
    (said,) = plan["shadowed"]
    assert said["name"] == "the-loop"
    assert "-custom" in said["why"] or "-extension" in said["why"]


# --- 4. the refresh of shipped/ ----------------------------------------------


def test_a_refresh_replaces_shipped_whole(machine):
    first = routemark.skills_that_ship(machine, {
        "goes-away": routemark.a_skill_text("goes-away"),
        "changes": routemark.a_skill_text("changes", body="The first wording.\n"),
    })
    routemark.skills_install(machine, shipped=first)
    where = routemark.where_skills_are(machine)
    assert {p.name for p in where["shipped"].iterdir()} == {"goes-away", "changes"}

    second = routemark.skills_that_ship(machine, {
        "changes": routemark.a_skill_text("changes", body="The second wording.\n"),
        "arrives": routemark.a_skill_text("arrives"),
    })
    routemark.skills_install(machine, shipped=second)
    assert {p.name for p in where["shipped"].iterdir()} == {"changes", "arrives"}
    assert "The second wording." in (where["shipped"] / "changes" / "SKILL.md").read_text()


def test_the_shipped_files_are_read_only(machine):
    shipped = routemark.skills_that_ship(machine, {"theirs": routemark.a_skill_text("theirs")})
    routemark.skills_install(machine, shipped=shipped)
    where = routemark.where_skills_are(machine)
    written = (where["shipped"] / "theirs" / "SKILL.md")
    assert not stat.S_IMODE(written.lstat().st_mode) & stat.S_IWUSR, oct(written.lstat().st_mode)


def test_read_only_shipped_does_not_stop_the_next_refresh(machine):
    shipped = routemark.skills_that_ship(
        machine, {"theirs": {"SKILL.md": routemark.a_skill_text("theirs"),
                             "REPORT.md": "What it is good at.\n"}})
    routemark.skills_install(machine, shipped=shipped)
    done, _ = routemark.skills_install(machine, shipped=shipped)
    assert done.returncode == 0
    where = routemark.where_skills_are(machine)
    assert (where["shipped"] / "theirs" / "REPORT.md").is_file()


def test_shipped_being_a_link_is_a_loud_problem_and_nothing_is_replaced(machine, tmp_path):
    from routemark.errors import Problem

    routemark.a_skill_of_this_machines_own(machine, "mine")
    where = routemark.where_skills_are(machine)
    somewhere = tmp_path / "not-the-homes"
    somewhere.mkdir()
    where["shipped"].parent.mkdir(parents=True, exist_ok=True)
    where["shipped"].symlink_to(somewhere)
    with pytest.raises(Problem) as loud:
        routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert loud.value.next_action
    assert where["shipped"].is_symlink(), "the link was followed or replaced"


# --- 5. own/ is untouched (Q-18) ---------------------------------------------


def test_own_is_untouched_by_an_install_a_refresh_and_a_remove(machine):
    """Q-18: an update never opens `own/`. Every path, mode, bytes and link target.

    Facts only, and the shape of the folder is asked for rather than spelt, so
    this test can be locked as it stands.
    """
    routemark.a_skill_of_this_machines_own(
        machine, "mine", files={"NOTES.md": "Mine.\n", "run.sh": "#!/bin/sh\n"})
    routemark.a_skill_of_this_machines_own(machine, "the-loop")  # a shipped name too
    before = routemark.own_as_it_stands(machine)
    assert len(before) > 1, before

    first = routemark.skills_that_ship(machine, {"the-loop": routemark.a_skill_text("the-loop")})
    routemark.skills_install(machine, shipped=first)
    assert routemark.own_as_it_stands(machine) == before, "install changed own/"

    second = routemark.skills_that_ship(machine, {"other": routemark.a_skill_text("other")})
    routemark.skills_install(machine, shipped=second)
    assert routemark.own_as_it_stands(machine) == before, "a refresh of shipped/ changed own/"

    routemark.skills_remove(machine)
    assert routemark.own_as_it_stands(machine) == before, "remove changed own/"


# --- 6. remove ---------------------------------------------------------------


def test_remove_takes_away_exactly_our_links_and_nothing_else(machine, tmp_path):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    shipped = routemark.skills_that_ship(machine, {"theirs": routemark.a_skill_text("theirs")})
    routemark.skills_install(machine, shipped=shipped)
    where = routemark.where_skills_are(machine)

    somewhere = tmp_path / "somebody-elses"
    somewhere.mkdir()
    (where["claude"] / "not-ours").symlink_to(somewhere)
    (where["claude"] / "a-real-one").mkdir()

    done, gone = routemark.skills_remove(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert sorted(e["name"] for e in gone["removed"]) == ["mine", "theirs"]
    assert set(links_in(where["claude"])) == {"not-ours", "a-real-one"}


def test_remove_shows_first_and_does_nothing_without_the_yes(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    done, plan = routemark.skills_remove(machine, agree=False)
    assert done.returncode == 0
    assert [e["name"] for e in plan["to_remove"]] == ["mine"]
    assert plan["removed"] == []
    assert "mine" in links_in(where["claude"])


def test_a_dangling_link_of_ours_is_ours_and_goes(machine):
    made = routemark.a_skill_of_this_machines_own(machine, "went-away")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    for path in sorted(made.rglob("*"), reverse=True):
        path.unlink()
    made.rmdir()
    assert (where["claude"] / "went-away").is_symlink()

    _, gone = routemark.skills_remove(machine)
    assert [e["name"] for e in gone["removed"]] == ["went-away"]
    assert not (where["claude"] / "went-away").is_symlink()


def test_a_relative_link_of_ours_is_recognised_and_not_made_twice(machine):
    """Where a link leads is read from where the link sits, never from where we happen to be."""
    routemark.a_skill_of_this_machines_own(machine, "mine")
    where = routemark.where_skills_are(machine)
    where["claude"].mkdir(parents=True)
    link = where["claude"] / "mine"
    link.symlink_to(os.path.relpath(where["own"] / "mine", where["claude"]))

    _, plan = routemark.skills_install(machine, agree=False, shipped=nothing_ships(machine))
    assert plan["to_link"] == [], plan
    assert [e["name"] for e in plan["already"]] == ["mine"]
    _, gone = routemark.skills_remove(machine)
    assert [e["name"] for e in gone["removed"]] == ["mine"]


def test_remove_leaves_the_skills_themselves_in_the_home(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    shipped = routemark.skills_that_ship(machine, {"theirs": routemark.a_skill_text("theirs")})
    routemark.skills_install(machine, shipped=shipped)
    where = routemark.where_skills_are(machine)
    routemark.skills_remove(machine)
    assert (where["own"] / "mine" / "SKILL.md").is_file()
    assert (where["shipped"] / "theirs" / "SKILL.md").is_file()


def test_at_a_terminal_remove_asks_and_no_means_no(in_process, monkeypatch):
    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    assert cli.main(["skills", "install"]) == 0
    asked = []
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or "n")
    assert cli.main(["skills", "remove"]) == 0
    assert len(asked) == 1, asked
    assert "mine" in links_in(routemark.where_skills_are(machine)["claude"])


def _input_closed(prompt=""):
    """Ctrl-D at the question: standard input is closed before anything is typed."""
    raise EOFError


def test_at_a_terminal_a_closed_input_is_no_and_links_nothing(in_process, monkeypatch):
    """The stranger run of 2026-10-15 (the founder's yes to the fix): Ctrl-D printed a Python traceback."""
    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    monkeypatch.setattr("builtins.input", _input_closed)
    assert cli.main(["skills", "install"]) == 0
    assert not routemark.where_skills_are(machine)["claude"].exists()


def test_at_a_terminal_a_closed_input_is_no_and_remove_takes_nothing_away(in_process, monkeypatch):
    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    assert cli.main(["skills", "install"]) == 0
    monkeypatch.setattr("builtins.input", _input_closed)
    assert cli.main(["skills", "remove"]) == 0
    assert "mine" in links_in(routemark.where_skills_are(machine)["claude"])


# --- 7. the real home is never touched ---------------------------------------


# --- 7a. a link is ours only if it is exactly the link we would make ---------


def test_a_link_we_never_made_that_points_into_own_is_not_ours(machine):
    """Ours means an immediate child of the same name, not anything under the folder."""
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    theirs = where["claude"] / "a-name-routemark-never-installed"
    theirs.symlink_to(where["own"] / "mine")
    before = str(theirs.readlink())

    _, shown = routemark.skills_remove(machine, agree=False)
    assert [e["name"] for e in shown["to_remove"]] == ["mine"]
    _, gone = routemark.skills_remove(machine)
    assert [e["name"] for e in gone["removed"]] == ["mine"]
    assert theirs.is_symlink() and str(theirs.readlink()) == before


def test_a_link_that_points_deeper_inside_a_skill_is_not_ours(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    deeper = where["claude"] / "deeper"
    deeper.symlink_to(where["own"] / "mine" / "SKILL.md")

    _, gone = routemark.skills_remove(machine)
    assert [e["name"] for e in gone["removed"]] == ["mine"]
    assert deeper.is_symlink()


# --- 7b. install only ever adds ----------------------------------------------


def test_install_never_re_points_a_link_of_ours(machine):
    """A link is added or it is left. Re-pointing one is `remove`, then install again."""
    routemark.a_skill_of_this_machines_own(machine, "the-loop")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    link = where["claude"] / "the-loop"
    before = str(link.readlink())
    assert str(where["own"]) in before

    shipped = routemark.skills_that_ship(
        machine, {"the-loop": routemark.a_skill_text("the-loop")})
    _, shown = routemark.skills_install(machine, shipped=shipped)
    assert str(link.readlink()) == before, "install re-pointed a link it had made"
    assert [e["name"] for e in shown["linked"]] == []
    (said,) = [e for e in shown["left_alone"] if e["name"] == "the-loop"]
    assert "remove" in said["why"], said["why"]


def test_an_entry_that_appears_after_the_plan_was_made_is_left_alone(in_process, tmp_path):
    """Between the preview and the linking, what is there is looked at again."""
    from routemark import skills

    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    where = routemark.where_skills_are(machine)
    somewhere = tmp_path / "somebody-elses"
    somewhere.mkdir()

    def yes_but_something_appears_first():
        where["claude"].mkdir(parents=True, exist_ok=True)
        (where["claude"] / "mine").symlink_to(somewhere)
        return True

    said = []
    done = skills.install(agree=yes_but_something_appears_first,
                          shipped=nothing_ships(machine), say=said.append)
    link = where["claude"] / "mine"
    assert str(link.readlink()) == str(somewhere), "install replaced what appeared"
    assert done["linked"] == []
    assert any("mine" in line for line in said), said


# --- 7c. remove looks again at the moment it takes a link away ---------------


@pytest.mark.parametrize("swap_for", ["a link elsewhere", "a file"])
def test_remove_looks_again_at_each_link_as_it_takes_it_away(in_process, tmp_path, swap_for):
    from routemark import skills

    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    skills.install(agree=True, shipped=nothing_ships(machine), say=lambda line: None)
    where = routemark.where_skills_are(machine)
    link = where["claude"] / "mine"
    somewhere = tmp_path / "somebody-elses"
    somewhere.mkdir()

    def yes_but_it_is_swapped_first():
        link.unlink()
        if swap_for == "a link elsewhere":
            link.symlink_to(somewhere)
        else:
            link.write_text("not a link at all\n")
        return True

    said = []
    done = skills.remove(agree=yes_but_it_is_swapped_first, say=said.append)
    assert done["removed"] == [], done
    if swap_for == "a link elsewhere":
        assert link.is_symlink() and str(link.readlink()) == str(somewhere)
    else:
        assert link.read_text() == "not a link at all\n"
    assert any("mine" in line for line in said), said


# --- 7c, again: what is not Routemark's is said to be left, and nothing more -----


@pytest.mark.parametrize("theirs", ["directory", "file"])
def test_remove_says_of_what_is_not_routemarks_only_that_it_was_left(in_process, theirs):
    """On the founder's by-hand walk (2026-12-04 UTC) `skills remove` said of the Controller's own `synced`
    folder that "nothing was linked in its place" and to "rename it if you want Routemark's skill of that
    name": the install's sentence, at a removal, about a name Routemark has no skill for."""
    from routemark import skills

    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    skills.install(agree=True, shipped=nothing_ships(machine), say=lambda line: None)
    there = routemark.where_skills_are(machine)["claude"] / "synced"
    if theirs == "directory":
        there.mkdir()
    else:
        there.write_text("theirs\n")

    said = []
    done = skills.remove(agree=True, say=said.append)
    about_it = [line for line in said if "synced" in line]
    assert len(about_it) == 1 and about_it[0].startswith("  left alone: ") and about_it[0].endswith(
        f"/synced is a {theirs} that Routemark did not make, so it was left exactly as it is."), said
    assert not any("linked in its place" in line or "Rename it" in line for line in said), said
    assert there.exists() and [entry["name"] for entry in done["removed"]] == ["mine"]


# --- 7d. where the Controller's directory really lands -----------------------


def test_the_plan_says_where_the_controllers_directory_really_lands(in_process, tmp_path):
    """A dotfiles setup links ~/.claude/skills elsewhere. That is the user's arrangement,
    and it is supported; the user is shown where the links will actually land."""
    from routemark import skills

    machine = in_process
    routemark.a_skill_of_this_machines_own(machine, "mine")
    where = routemark.where_skills_are(machine)
    really = tmp_path / "dotfiles" / "claude-skills"
    really.mkdir(parents=True)
    where["claude"].parent.mkdir(parents=True, exist_ok=True)
    where["claude"].symlink_to(really)

    said = []
    done = skills.install(agree=True, shipped=nothing_ships(machine), say=said.append)
    assert a_controller(done, "Claude Code")["settles_at"] == str(really.resolve())
    assert any(str(really.resolve()) in line for line in said), said
    assert (really / "mine").is_symlink(), "the link did not land where it was said it would"


@pytest.mark.parametrize("linked", ["the skills folder", "own"])
def test_the_users_own_arrangement_of_the_home_is_supported(in_process, tmp_path, linked):
    """A symlinked <home>/skills, or a symlinked skills/own, is the user's own business."""
    from routemark import state

    machine = in_process
    state.open_home()  # marked as ours first, so the arrangement below is not a stranger's
    elsewhere = tmp_path / f"elsewhere-{linked.replace(' ', '-')}"
    elsewhere.mkdir()
    where = routemark.where_skills_are(machine)
    if linked == "the skills folder":
        where["own"].parent.symlink_to(elsewhere)
    else:
        where["own"].parent.mkdir(parents=True, exist_ok=True)
        where["own"].symlink_to(elsewhere)
    routemark.a_skill_of_this_machines_own(machine, "mine")

    _, shown = routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert [e["name"] for e in shown["linked"]] == ["mine"]
    _, again = routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert [e["name"] for e in again["already"]] == ["mine"], again
    _, gone = routemark.skills_remove(machine)
    assert [e["name"] for e in gone["removed"]] == ["mine"], gone


def test_a_plain_controllers_directory_says_nothing_about_settling(machine):
    routemark.a_skill_of_this_machines_own(machine, "mine")
    _, shown = routemark.skills_install(machine, agree=False, shipped=nothing_ships(machine))
    assert "settles_at" not in a_controller(shown, "Claude Code"), shown


# --- 7e. the refresh survives a failure half way -----------------------------


def what_is_under(root: Path) -> dict:
    return {str(p.relative_to(root)): (p.is_dir() or p.read_bytes())
            for p in sorted(root.rglob("*"))}


def test_a_refresh_whose_copy_fails_leaves_the_old_shipped_exactly_as_it_was(in_process, monkeypatch):
    from routemark import skills

    machine = in_process
    first = routemark.skills_that_ship(machine, {"theirs": routemark.a_skill_text("theirs")})
    skills.install(agree=True, shipped=first, say=lambda line: None)
    where = routemark.where_skills_are(machine)
    before = what_is_under(where["shipped"])

    def the_disk_goes_away(*args, **kwargs):
        raise OSError("the disk went away half way through")

    monkeypatch.setattr("shutil.copytree", the_disk_goes_away)
    second = routemark.skills_that_ship(machine, {"other": routemark.a_skill_text("other")})
    with pytest.raises(OSError):
        skills.refresh_shipped(second)
    assert what_is_under(where["shipped"]) == before
    left_behind = [p.name for p in where["shipped"].parent.iterdir() if p.name.startswith(".")]
    assert left_behind == [], left_behind


def test_a_refresh_whose_swap_fails_puts_the_old_shipped_back(in_process, monkeypatch):
    from routemark import skills

    machine = in_process
    first = routemark.skills_that_ship(machine, {"theirs": routemark.a_skill_text("theirs")})
    skills.install(agree=True, shipped=first, say=lambda line: None)
    where = routemark.where_skills_are(machine)
    before = what_is_under(where["shipped"])

    renaming = Path.rename

    def all_but_the_swap(self, target):
        if self.name == ".shipped-new":
            raise OSError("the rename went away")
        return renaming(self, target)

    monkeypatch.setattr(Path, "rename", all_but_the_swap)
    second = routemark.skills_that_ship(machine, {"other": routemark.a_skill_text("other")})
    with pytest.raises(OSError):
        skills.refresh_shipped(second)
    assert where["shipped"].is_dir(), "shipped/ was left absent"
    assert what_is_under(where["shipped"]) == before


# --- 8. the checker (Q-18) ---------------------------------------------------


def a_skill_that_says(machine, body, name="a-skill", front=None):
    """A skill whose text is `body`, written where the checker can be pointed at it."""
    where = machine.tmp / "to-check" / name
    where.mkdir(parents=True, exist_ok=True)
    head = "---\nname: {name}\ndescription: A skill, for a test.\n---\n" if front is None else front
    where.joinpath("SKILL.md").write_text(head.format(name=name) + "\n" + body)
    return where


def why(report) -> str:
    return "\n".join(f"{f['file']}:{f['line']} {f['text']} -- {f['why']}" for f in report["failures"])


FENCED = "```sh\n{line}\n```\n"


def test_a_good_skill_passes_and_says_how_many_lines_it_read(machine):
    where = a_skill_that_says(machine, FENCED.format(line="routemark discover --json")
                              + "\nAnd `routemark home` says where state lives.\n")
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 0, done.stdout + done.stderr
    assert report["failures"] == [], why(report)
    assert report["checked"] == 2, report


def test_a_skill_with_nothing_to_run_says_it_read_none(machine):
    where = a_skill_that_says(machine, "This skill runs nothing at all.\n")
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 0
    assert report["checked"] == 0


@pytest.mark.parametrize("line,wrong", [
    ("routemark skils install", "not a command"),
    ("routemark delegate --projekt /tmp/x", "not an option"),
    ("routemark home --deep", "not an option"),
    ("routemark skills install --force", "not an option"),
])
def test_a_command_or_option_routemark_does_not_have_fails_with_its_line(machine, line, wrong):
    where = a_skill_that_says(machine, "Before.\n\n" + FENCED.format(line=line))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2, done.stdout + done.stderr
    (fault,) = report["failures"]
    assert fault["file"].endswith("SKILL.md")
    # Four lines of frontmatter, a blank, "Before.", a blank, the fence: the
    # line said is the line the command is actually on.
    assert fault["line"] == 9, report
    assert fault["text"] == line
    assert wrong in fault["why"], fault["why"]


def test_an_in_person_flag_outside_a_hand_over_block_fails(machine):
    where = a_skill_that_says(
        machine, FENCED.format(line="routemark merge --run <run> --waive-review --waived-by <name>"))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2
    (fault,) = report["failures"]
    assert "--waive-review" in fault["why"] and "in person" in fault["why"]


def test_an_in_person_flag_under_the_hand_over_line_passes(machine):
    where = a_skill_that_says(
        machine,
        "**For the user to run, in person:**\n\n"
        + FENCED.format(line="routemark merge --run <run> --waive-review --waived-by <name>"))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 0, why(report)
    assert report["checked"] == 1


def test_an_in_person_flag_in_an_inline_span_fails(machine):
    where = a_skill_that_says(
        machine, "Tell them to run `routemark merge --run <run> --waive-review` themselves.\n")
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2
    (fault,) = report["failures"]
    assert "--waive-review" in fault["why"]


def test_a_flag_on_its_own_in_an_inline_span_is_prose_and_is_not_checked(machine):
    where = a_skill_that_says(
        machine, "The `--waive-review` flag is the user's, and `--not-a-flag-at-all` is prose.\n")
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 0, why(report)
    assert report["checked"] == 0


def test_an_in_person_flag_in_a_second_fenced_block_still_fails(machine):
    where = a_skill_that_says(
        machine,
        "**For the user to run, in person:**\n\n"
        + FENCED.format(line="routemark merge --run <run> --waive-review --waived-by <name>")
        + "\nSomething else entirely:\n\n"
        + FENCED.format(line="routemark merge --run <run> --clear-credential 1:<why>"))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2
    (fault,) = report["failures"]
    assert "--clear-credential" in fault["why"]


def test_placeholders_choices_continuations_and_dots_are_not_false_failures(machine):
    where = a_skill_that_says(machine, FENCED.format(line=(
        "routemark verdict --run <the run id> (pass|pass-with-findings|fail) \\\n"
        "    --tree <the tree judge reported> --harness <harness> --model <model> ...")))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 0, why(report)
    assert report["checked"] == 1


def test_a_choice_the_command_does_not_accept_fails(machine):
    where = a_skill_that_says(machine, FENCED.format(
        line="routemark verdict --run <run> (pass|maybe) --tree <tree>"))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2
    (fault,) = report["failures"]
    assert "maybe" in fault["why"]


def test_a_placeholder_where_a_subcommand_stands_is_a_value_and_help_is_always_valid(machine):
    where = a_skill_that_says(machine, FENCED.format(line="routemark <subcommand> --help"))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 0, why(report)
    assert report["checked"] == 1


def test_an_in_person_flag_on_a_placeholder_subcommand_still_fails(machine):
    where = a_skill_that_says(machine, FENCED.format(line="routemark <subcommand> --waive-review"))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2
    (fault,) = report["failures"]
    assert "--waive-review" in fault["why"]


def test_help_is_an_option_of_every_command(machine):
    where = a_skill_that_says(machine, FENCED.format(line="routemark skills install --help")
                              + "\n" + FENCED.format(line="routemark merge -h"))
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 0, why(report)


def test_an_indented_code_block_is_read_as_code(machine):
    where = a_skill_that_says(machine, "Run it like this:\n\n    routemark discover --nope\n")
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2, done.stdout
    (fault,) = report["failures"]
    assert "--nope" in fault["why"]


def test_the_hand_over_form_needs_a_fenced_block_not_an_indented_one(machine):
    where = a_skill_that_says(
        machine,
        "**For the user to run, in person:**\n\n    routemark merge --run <run> --waive-review\n")
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2
    assert "--waive-review" in report["failures"][0]["why"]


@pytest.mark.parametrize("front,wrong", [
    ("", "frontmatter"),
    ("---\nname: a-skill\n---\n", "description"),
    ("---\ndescription: no name at all\n---\n", "name"),
    ("---\nname: another-name\ndescription: A skill.\n---\n", "directory"),
])
def test_the_form_of_a_skill_is_checked(machine, front, wrong):
    where = a_skill_that_says(machine, "Nothing to run.\n", front=front)
    done, report = routemark.skills_check(machine, where)
    assert done.returncode == 2, done.stdout + done.stderr
    assert any(wrong in fault["why"] for fault in report["failures"]), why(report)


def test_a_skill_with_no_skill_md_at_all_fails(machine):
    where = machine.tmp / "to-check" / "empty-one"
    where.mkdir(parents=True)
    (where / "NOTES.md").write_text("Nothing.\n")
    done, report = routemark.skills_check(machine, where.parent)
    assert done.returncode == 2
    assert "SKILL.md" in report["failures"][0]["why"]


def test_a_directory_of_skills_is_read_skill_by_skill(machine):
    a_skill_that_says(machine, "Fine.\n", name="first")
    a_skill_that_says(machine, FENCED.format(line="routemark nope"), name="second")
    done, report = routemark.skills_check(machine, machine.tmp / "to-check")
    assert done.returncode == 2
    assert sorted(report["skills"]) == ["first", "second"]
    assert all("second" in fault["file"] for fault in report["failures"]), why(report)


def test_the_checker_writes_nothing(machine):
    where = a_skill_that_says(machine, FENCED.format(line="routemark nope"))
    before = {p: p.lstat().st_mtime_ns for p in sorted(where.rglob("*"))}
    routemark.skills_check(machine, where)
    assert {p: p.lstat().st_mtime_ns for p in sorted(where.rglob("*"))} == before
    assert not machine.state.exists(), "the checker made the state home"


def test_a_path_that_is_not_a_directory_is_a_loud_problem(machine):
    done, _ = routemark.skills_check(machine, machine.tmp / "nowhere-at-all")
    assert routemark.problem(done), done.stderr


def test_the_skills_that_ship_inside_the_package_pass_the_checker(machine):
    """When the shipped texts land, this is what fails if one names a command we do not have."""
    from routemark import skills

    packaged = skills.packaged_dir()
    if not packaged.is_dir() or not skills._skills_in(packaged):
        pytest.skip(f"no skills ship inside the package yet ({packaged} is empty or missing); "
                    "this test starts checking them the moment they land")
    done, report = routemark.skills_check(machine, packaged)
    assert done.returncode == 0, why(report)


# --- 9. the real home is never touched ---------------------------------------


def test_nothing_here_reaches_the_real_home(machine):
    """safe_home catches a write; this catches a read of the user's own Controller."""
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    assert str(where["claude"]).startswith(str(machine.tmp))
    assert str(Path(os.environ["HOME"])) not in str(where["claude"])


# --- 10. W6: what the second pilot taught the skill text ---------------------
#
# DELEG-9 and five worked lessons from the MacBook pilot (2026-09-20), added to
# the shipped skills in one pass so `routemark skills check` runs once over all
# of them (below). These read the packaged text directly rather than through
# `skills_check`, because they are about what the words say, not their shape.


def _shipped_text(name: str) -> str:
    from routemark import skills

    return (skills.packaged_dir() / name / "SKILL.md").read_text()


def _loop_reference() -> str:
    """F3: the loop skill is a short core; the detail and the evidence moved beside it."""
    from routemark import skills

    return (skills.packaged_dir() / "routemark" / "REFERENCE.md").read_text()


def _loop_all() -> str:
    """Everything shipped for the loop: what no part of it may still say is checked here."""
    return _shipped_text("routemark") + "\n" + _loop_reference()


def test_the_task_contract_advice_forbids_tooling_and_deployment():
    """(a) DELEG-9, and the pilot's own worked example: a delegate driving Chrome.

    The core says what goes in `allowed`; the worked example is evidence, so it is in
    the reference. The core says the rule without the id since the founder's yes of
    2026-10-19 (ROU-190): no line Routemark prints shows DELEG-9."""
    text = _shipped_text("routemark")
    assert ("Routemark tells every delegate to deploy nothing live and install nothing machine-wide; "
            "`allowed` adds what this task needs.") in " ".join(text.split())
    assert "deploy" in text.lower()
    assert "puppeteer" in _loop_reference().lower()


def _allowed_advice_paragraph(text: str) -> str:
    """Just the paragraph telling the Controller what to write into `allowed` --
    not the whole skill file, so a check here cannot be satisfied by some other
    section mentioning the same words for an unrelated reason."""
    return text.split("`allowed` also carries", 1)[1].split("**Before delegating", 1)[0]


def test_the_tooling_advice_forbids_what_deleg_9_means_and_no_more():
    """Finding 12 (Codex, a3 round): 'install no tooling', read literally, forbids
    `uv sync` and `npm install` -- ordinary project-local installs every delegate in
    pilot 2 ran (see `a_delegate_that_builds_a_venv`, tests/test_delegate.py). DELEG-9
    itself is only about deploying, publishing or releasing to anything live. The
    advice must forbid that, plus installing for the whole machine and reaching for
    outside tooling the task did not ask for -- and must not forbid ordinary
    project-local dependencies."""
    text = _loop_reference()
    section = _allowed_advice_paragraph(text).lower()

    assert "install no tooling" not in section, (
        "this blanket phrase forbids ordinary project-local installs like `uv sync` "
        "or `npm install`, not just what DELEG-9 actually asks for"
    )
    # Still forbids what DELEG-9 means: deploying, publishing, releasing to anything live.
    assert "deploy" in section
    assert "publish" in section
    assert "release" in section
    # Forbids installing machine-wide, not installing for the project.
    assert "whole machine" in section
    # Forbids reaching for outside tooling or applications the task did not ask for.
    assert "outside" in section
    # Explicitly PERMITS the project-local dependencies a task needs.
    assert "uv sync" in section or "npm install" in section
    # Keeps the worked example and the open-project caveat. The citation "(DELEG-9)" is gone since the
    # founder's yes of 2026-10-19 (ROU-190): an id stays only where a line Routemark prints shows it.
    assert "deleg-9" not in section
    assert "puppeteer" in section
    assert "sandbox" in section


def test_anything_with_a_screen_is_looked_at_before_the_verdict():
    """(b) headless acceptance passed a page an overlay made unusable."""
    assert "looked at before the verdict" in _flat(_shipped_text("routemark")).lower()
    assert "overlay" in _loop_reference().lower()


def test_the_loop_is_told_to_run_lean():
    """(c) a small subagent or a fresh session, polling rarely, the window kept narrow."""
    text = _shipped_text("routemark-claude-code")
    assert "subagent" in text.lower()
    # The night-2 rewrite (ROU-174): the pilot's figure moved to REFERENCE.md, with a pointer.
    assert "31.6 million" not in text
    assert "REFERENCE.md, \"What was measured: routemark-claude-code\"" in " ".join(text.split())
    assert "31.6 million" in _loop_reference()


def test_a_busy_or_rate_limited_provider_is_put_to_the_user_as_a_choice():
    """(d) the founder's principle: propagate faithfully, decide together."""
    text = _shipped_text("routemark-fix")
    assert "Out of quota or rate limited" in text
    quota_section = text.split("**Out of quota or rate limited.**", 1)[1].split("\n- **", 1)[0]
    assert "choice" in quota_section.lower()
    assert "propagates the failure faithfully" in text.lower()


def test_finding_a_model_name_uses_the_trial_call_in_order():
    """(e) ask, look up, try it, note it -- `routemark try` is FIX-4, now phase 1a."""
    text = _loop_reference()
    assert "routemark try --harness" in text
    # "(FIX-4)" is gone since the founder's yes of 2026-10-19 (ROU-190): no line Routemark prints shows it.
    # The sentence it tagged still says what the call costs.
    assert "at the cost of one short prompt. It is never required" in " ".join(text.split())


def test_a_premium_model_request_is_explained_then_obeyed():
    """(f) told what it does and does not save, then obeyed -- the user's call."""
    text = _loop_reference()
    assert "does not make the tokens cheap" in text.lower()


def test_deleg_9_is_in_requirements_md():
    text = (REPO / "docs" / "requirements.md").read_text()
    assert "DELEG-9" in text
    assert "never asked to deploy, publish or release to anything live" in text


def test_a_listed_login_is_not_promised_to_hold_for_the_next_run():
    """Parked row, scheduled 2026-09-21 (A-3): discover lists a login for a
    harness whose next run then fails not-logged-in, and nothing said a listed
    login was a promise. One sentence, where the Controller reads about
    `opencode auth list`, says so."""
    text = _shipped_text("routemark-opencode")
    section = text.split("## Configure a provider", 1)[1].split("## Launch without interaction", 1)[0]
    assert "not a promise" in section.lower()
    assert "not logged in" in section


def test_the_shipped_skills_still_pass_the_checker_after_w6(machine):
    """One pass over the skills, one run of the checker, as the brief asked."""
    from routemark import skills

    packaged = skills.packaged_dir()
    done, report = routemark.skills_check(machine, packaged)
    assert done.returncode == 0, why(report)


# --- 11: F2, shipped guidance that lagged fixes already made -----------------
#
# The founder decided 2026-09-20 (docs/questions-for-founder.md, "N-1 is not
# ratified as built; it is replaced") that a harness's model list decides
# nothing: a model can work without being listed and a listed one can fail;
# `routemark try` is how a name is settled (diagnose.py). Three shipped files
# still made list membership a condition of a model being a candidate.


def _shipped_file(skill: str, name: str) -> str:
    from routemark import skills

    return (skills.packaged_dir() / skill / name).read_text()


def test_the_provider_list_decides_nothing_in_recommendations():
    text = _shipped_file("routemark", "RECOMMENDATIONS.md")
    assert "is only a candidate once it appears there" not in text
    assert "decides nothing" in text
    assert "routemark try" in text


def test_the_provider_list_decides_nothing_in_the_loop_skill():
    assert "only a candidate if" not in _loop_all()
    assert "not a gate" in _loop_reference()


def test_the_provider_list_decides_nothing_in_setup():
    text = _shipped_text("routemark-setup")
    assert "the ones that can actually be used" not in text
    assert "not a gate" in text


# The task now goes to OpenCode on standard input, not as a positional argv
# element (pilot 2 finding N, CLAUDE.md: readable through `ps`, killable by a
# `pkill -f` matching any phrase of it). Three shipped places still showed the
# old positional `<task>` invocation.


def test_the_opencode_skill_shows_the_task_piped_on_stdin():
    text = _shipped_text("routemark-opencode")
    launch = text.split("## Launch without interaction", 1)[1].split("## Read progress", 1)[0]
    assert "<task>" not in launch
    assert "standard input" in launch.lower()


def test_the_opencode_report_how_to_use_it_shows_stdin_not_a_positional_task():
    text = _shipped_file("routemark-opencode", "REPORT.md")
    how_to_use = text.split("## How to use it", 1)[1].split("## What it is good at", 1)[0]
    assert "<task>" not in how_to_use
    assert "standard input" in how_to_use.lower()


def test_the_opencode_report_no_longer_advises_the_positional_message():
    text = _shipped_file("routemark-opencode", "REPORT.md")
    assert "positional message is one argv element" not in text
    assert "2026-09-21" in text


# --- 12. Decision 9a, the founder's morning-after wording (2026-09-21) -------


def test_a_backgrounded_child_can_outlive_the_run():
    """Real run path 8, docs/real-runs-2026-09-21.md: a delegate's own
    `sleep 600 >/dev/null 2>&1 &` reparented to pid 1 and was still sitting in
    the run's private copy after `routemark delegate` returned 0. Told where
    the skill already talks about what happens when a run ends -- 'Afterwards',
    beside merge/abandon reclaiming the working area -- not where the contract
    is written."""
    text = _loop_reference()
    section = text.split("## 13. Afterwards", 1)[1].split("## What is not here yet", 1)[0]
    assert "outlive the run" in section.lower()
    assert "does not track or stop it" in section.lower()
    assert "`ps`" in section
    assert "copy's path" in section.lower()


# --- 13. ROU-68, the founder's one figure (2026-09-22) -----------------------
#
# Decision 9f's range, and the net it was a range of, are gone from what a user
# sees. The one figure was approximate premium tokens saved, the delegate's own
# input and output; since F3's round (2026-09-25) it is worded as what it is,
# "Tokens moved to the delegate's plan: N", and since the founder's 6b A of
# 2026-10-07 and 2 A of 2026-10-08 the bracket that held the Controller's own
# estimate ("you estimated doing it yourself at M") is gone from it: the estimate
# is recorded and never shown. The skills must say that, and must not tell a
# Controller to read out a figure Routemark no longer prints.

NEW_HEADLINE = "Tokens moved to the delegate's plan: N"
GONE_BRACKET = "you estimated doing it yourself at"


def test_the_loop_skill_reads_out_the_headline_and_nothing_else():
    section = _flat(_loop_reference().split("## 12. Read the user", 1)[1]
                    .split("## 13. Afterwards", 1)[0])
    assert NEW_HEADLINE in section
    assert GONE_BRACKET not in section, "step 12 still quotes the estimate beside the figure"
    assert "approximate premium tokens saved" not in section.lower()
    assert "it is not a saving" in section.lower()
    assert "never negative" in section.lower(), "the figure's blind spot is not said"
    assert "do not work out a net yourself" in section.lower()
    for gone in ("as a range", "It can be negative", "against your estimate",
                 "what you used over that window"):
        assert gone not in section, f"step 12 still describes what is no longer printed: {gone!r}"


def test_no_shipped_skill_says_the_controllers_figure_is_shown_or_read_back():
    for name in ("routemark", "routemark-claude-code", "routemark-codex"):
        text = _flat(_loop_all() if name == "routemark" else _shipped_text(name))
        for gone in ("what it saved against your estimate", "reads these same figures back",
                     "so that what the job saved can be worked out against it",
                     "no saving can be given afterwards, and the merge says so"):
            assert gone not in text, f"{name} still says: {gone!r}"


# --- 14. W4: the phase 1b sitting's skill paragraphs, and what the real runs
# earned (2026-09-21) -------------------------------------------------------
#
# Words, not mechanism: every sentence pinned here is something already true of
# the product, said where a Controller reads it. The sitting's answers are in
# docs/questions-for-founder.md, "The phase 1b sitting (2026-09-21)"; the real
# runs are docs/real-runs-sandbox-2026-09-21.md and
# docs/real-runs-prime-2026-09-21.md.


def _flat(text: str) -> str:
    """The text with its line wrapping taken out, so a sentence can be looked for.

    Skill text is wrapped at about 78 columns, so a phrase that reads as one
    sentence is split across two lines as often as not. Every assertion below
    is about what the words SAY, never about where the line ends.
    """
    return " ".join(text.split())


def _loop_section(heading: str, until: str) -> str:
    return _flat(_loop_reference().split(heading, 1)[1].split(until, 1)[0])


def test_the_loop_skill_says_what_a_sandboxed_project_fences_and_what_it_does_not():
    """SAFE-1 as the founder reworded it, plus the three things the first real
    sandboxed delegation showed: the internet is open, no port can be listened
    on, and a tool under the user's home still RUNS while its bytes are fenced."""
    section = _loop_section("### 1a. What a sandboxed project fences", "## 2. Decide")
    assert "internet is open" in section.lower()
    assert "cannot listen on a port" in section.lower()
    assert "a check that starts one fails" in section.lower()
    assert "still runs" in section.lower()
    assert "symbolic link" in section.lower()
    assert "bare name" in section.lower()
    assert "DELEG-9" not in section  # gone at the founder's yes of 2026-10-19 (ROU-190)


def test_the_loop_skill_says_the_readable_list_is_the_only_place_and_who_keeps_it():
    """The founder, 2026-09-21: option B, the Controller in charge of it; and
    the follow-up that took `--allow-read` away again.

    WHO KEEPS IT MOVED, 2026-10-07 (his "1 yes"; the fix pass of the round of 2026-10-08): adding a
    folder changes the project's policy and waits for the user in every mode, so the list is the
    user's to widen, and the Controller asks. The section had still said "It is yours to keep"."""
    section = _loop_section("### 1a. What a sandboxed project fences", "## 2. Decide")
    assert "readable" in section
    assert "--allow-read" in section
    assert "read only, never write" in section.lower()
    assert "logins or keys" in section.lower()
    assert "It is the user's to widen, with you beside them" in section
    assert "It is yours to keep" not in section


def test_the_loop_skill_carries_the_say_what_you_needed_flow():
    """Question 1's addition. The contract tells the delegate; the Controller
    asks the user, widens the list, and continues the SAME run with --after."""
    section = _loop_section("### 5a. When a sandboxed delegate says it needed",
                            "## 6. If it did not start")
    assert "exactly what" in section.lower()
    assert "routemark delegate --project <the project's directory> --after <run id>" in section
    assert "rebuilt from the list" in section.lower()
    assert "no option that grants a path for one run" in section.lower()


def test_the_loop_skill_says_there_are_three_kinds_of_review():
    """The founder's own framing during the build: delivery, the Controller's
    review, and an optional adversarial one recorded as such."""
    section = _loop_section("### 8a. Three kinds of review", "## 9. If the review fails")
    assert "delivery" in section.lower()
    assert "--adversarial" in section
    assert "does not block a merge by itself" in section.lower()
    assert "another family" in section.lower()
    assert "changed the result yourself" in section.lower()


def test_the_loop_skill_hands_a_doubted_reviewer_a_change_with_a_known_flaw():
    """JUDGE-6 as reworded: no exam, the record instead, and this one move."""
    section = _loop_section("### 8a. Three kinds of review", "## 9. If the review fails")
    assert "a flaw you already know about" in section.lower()
    assert "no history" in section.lower()
    assert "JUDGE-6" not in section  # gone at the founder's yes of 2026-10-19 (ROU-190)


def test_the_loop_skill_has_the_unattended_paragraph():
    """Question 6, point 3. No session record, no code; the report's days since his yes of 2026-12-08 (MEAS-10)."""
    section = _loop_section("### 3a. When the user has told you to work on without them",
                            "## 4. Write the task")
    assert "routemark never runs unattended" in section.lower()
    # AUTO-4 stays: the stop for a waiver or a clearing not run by a person prints it. "(AUTO-6)" is gone at
    # the founder's yes of 2026-10-19 (ROU-190): no line Routemark prints shows it.
    assert "AUTO-4" in section and "AUTO-6" not in section
    assert "--from" in section and "--since" not in section
    assert "moves on" in section.lower() or "move on" in section.lower()


def test_a_premium_model_through_a_delegate_saves_no_premium_capacity():
    """Question 11: do as asked, after saying what it means; the report is the
    argument, not a refusal."""
    section = _loop_section("## 3. Ask before delegating", "### 3a.")
    assert "saves no premium capacity" in section.lower()
    assert "routemark report" in section
    assert "nothing in routemark that refuses it" in section.lower()


def test_a_missing_tool_or_mcp_server_is_settled_with_the_user_before_delegating():
    """Question 3: no discovery call and no contract field -- two lines of text."""
    section = _loop_section("## 3. Ask before delegating", "### 3a.")
    assert "before" in section.lower() and "mcp server" in section.lower()
    assert "opencode mcp list" in section


def test_the_opencode_skill_names_the_mcp_listing():
    text = _flat(_shipped_text("routemark-opencode"))
    assert "opencode mcp list" in text


# The founder's A of 2026-10-09 (a Controller's own tools and keys, and what a delegate has): two
# paragraphs of skill text, as he agreed them, with no word added. No code, no stop, no setting,
# and no discovery call: his answer of 2026-09-21 stands.
_YOUR_OWN_TOOLS = ("Your own tools are not the delegate's. An MCP server, plugin or skill configured in you is "
                   "yours alone; the harness has its own list. Before you delegate, name the ones you would "
                   "have used on this task and look for each in the harness's list.")
_NEVER_A_KEY = ("Never carry a key across. Put the two ways to the user and do as they say: they add the server "
                "to the harness themselves (`opencode mcp add`, `opencode mcp auth`, which exist in 1.18.35), "
                "or you keep the tool, use it yourself, and put what it returned into the task or into your "
                "answer when the delegate asks.")


def test_a_controllers_own_tools_are_not_the_delegates_said_straight_after_a_missing_tool():
    section = _loop_section("## 3. Ask before delegating", "### 3a.")
    assert "Finding out afterwards costs a whole attempt. " + _YOUR_OWN_TOOLS in section


def test_a_key_is_never_carried_across_and_the_two_ways_are_put_to_the_user():
    section = _loop_section("## 3. Ask before delegating", "### 3a.")
    assert _YOUR_OWN_TOOLS + " " + _NEVER_A_KEY + " **Before you delegate, read" in section


def test_the_loop_skill_no_longer_says_the_sandbox_is_not_here_yet():
    """Two sentences the 1b work made false, named in the W4 brief."""
    text = _flat(_loop_all())
    assert "it is not here yet" not in text
    assert "no route to any of these" not in text
    assert "No sandbox, no enforced tool limits" not in text


def test_the_in_person_commands_are_never_run_in_a_terminal_the_controller_drives():
    """The coordinator's finding, confirmed by Codex: a Controller with a tool
    that types into a real terminal passes AUTO-4's check without faking
    anything. merge.py's own refusal says this; the skills must agree."""
    for name in ("routemark", "routemark-skill-building", "routemark-skill-review"):
        text = _flat(_shipped_text(name)).lower()
        assert "pseudo-terminal" in text, name
        assert "terminal tool" in text, name
        assert "terminal you drive" in text or "terminal it drives" in text, name


def test_the_skill_building_spec_knows_auto_4_is_built():
    text = _flat(_shipped_text("routemark-skill-building"))
    assert "has no mechanism that can tell a person apart" not in text
    assert "AUTO-4" in text


def test_the_prime_skill_says_prime_works_in_its_real_directory():
    text = _flat(_shipped_text("routemark-prime"))
    assert "REAL directory" in text
    assert "opposite of OpenCode" in text


def test_the_prime_skill_says_the_service_is_left_for_the_user_to_stop():
    text = _shipped_text("routemark-prime")
    section = _flat(text.split("## Prime's background service", 1)[1].split("## Sessions stay with Prime", 1)[0])
    assert "leaves a background service running" in section.lower()
    assert "prime-agent shutdown" in section
    assert "stopping it is the user" in section.lower()


def test_the_prime_skill_says_an_exit_code_of_zero_is_not_proof_it_reached_a_model():
    text = _flat(_shipped_text("routemark-prime"))
    assert "read the kept log" in text.lower()


def test_the_fix_skill_says_an_exit_code_of_zero_is_not_proof_a_model_answered():
    text = _flat(_shipped_text("routemark-fix"))
    assert "has not necessarily reached a model" in text.lower()


def test_the_fix_skill_says_a_sandboxed_check_cannot_start_a_server():
    text = _shipped_text("routemark-fix")
    section = _flat(text.split("## On a sandboxed project", 1)[1].split("## Retry", 1)[0])
    assert "cannot bind a port" in section.lower()
    assert "bare name" in section.lower()


def test_the_fix_skill_says_the_per_user_temp_is_refused_and_is_not_the_delegates_doing():
    """ROU-69: `mktemp -d` and the `xcrun_db` stderr line are the sandbox's, not the delegate's."""
    text = _shipped_text("routemark-fix")
    section = _flat(text.split("## On a sandboxed project", 1)[1].split("## Retry", 1)[0])
    assert "mktemp -d" in section and "xcrun_db" in section
    # The same form the loop skill gives (tests/test_loop_skill_size.py), so the two read alike.
    assert 'Make temporary files only with `mktemp [-d] "${TMPDIR:-/tmp}/NAME.XXXXXX"`' in section
    assert "bare `mktemp` lands outside the sandbox and is refused" in section
    assert "compares stderr exactly" in section


def test_a_sandboxed_chains_session_goes_with_its_box():
    """The finding left open after W1.8: `disk --sessions` offers a delete
    command that cannot work. Until the view is fixed, the skills say so."""
    for name in ("routemark", "routemark-opencode"):
        text = _flat(_loop_reference() if name == "routemark" else _shipped_text(name)).lower()
        assert "went with" in text and "box" in text, name


def test_the_setup_skill_no_longer_says_no_real_run_stands_behind_prime():
    text = _flat(_shipped_text("routemark-setup"))
    assert "no real run stands behind" not in text
    assert "open projects" in text.lower()


def test_the_setup_skill_names_the_readable_list_as_the_optional_fourth_line():
    text = _flat(_shipped_text("routemark-setup"))
    assert "readable" in text
    assert "sandboxed" in text


# --- 8. Codex as a second Controller (SKILL-2, SETUP-3) ----------------------
#
# Codex fills the Controller role in 1b, and keeps its skills the way Claude
# Code does: a folder under its own home. So this is one more place to link
# into, and nothing else about linking changes.


def test_no_guidance_still_promises_a_controller_cost_that_is_no_longer_shown():
    """ROU-68, Codex's review: guidance lags the fix. Three places still said a cost or a
    Controller's cache reads were shown after both stopped being shown."""
    from routemark import errors, measure

    assert "shown beside" not in _flat(_shipped_text("routemark-claude-code")).lower()
    loop = _flat(_loop_all()).lower()
    assert "what it cost and what is waiting" not in loop
    assert "tokens moved to the delegates' plans, and what is waiting" in loop
    with pytest.raises(errors.Problem) as raised:
        measure.not_a_delegation("r", {"direct": {"controller": "claude-code"}}, "judge")
    assert "says what it cost" not in raised.value.next_action


def test_codex_is_linked_into_as_well_when_codex_is_on_this_machine(machine):
    codex_is_on_this_machine(machine)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    shipped = routemark.skills_that_ship(
        machine, {"theirs": routemark.a_skill_text("theirs")})
    done, plan = routemark.skills_install(machine, shipped=shipped)
    where = routemark.where_skills_are(machine)
    assert set(links_in(where["claude"])) == {"mine", "theirs"}
    assert set(links_in(where["codex"])) == {"mine", "theirs"}, "Codex was not set up"


def test_the_summary_names_only_the_controllers_that_get_a_new_link():
    """ROU-69: "9 new link(s), in the skills directory of Claude Code, Codex" when all nine went to one."""
    from routemark import skills

    said: list[str] = []
    skills._say_the_plan({
        "controllers": [{"name": "Claude Code", "dir": "/c"}, {"name": "Codex", "dir": "/x"}],
        "to_link": [{"controller": "Codex", "link": "/x/a", "points_at": "/h/a"}],
        "already": [{"controller": "Claude Code", "link": "/c/a"}],
        "left_alone": [], "shadowed": []}, said.append)
    (summary,) = [line for line in said if "new link(s)" in line]
    assert "the skills directory of Codex." in summary, summary
    assert "Claude Code" not in summary, summary


def test_the_codex_skill_says_which_approval_prompts_are_expected():
    """ROU-69: on its default policy Codex asks before the task contract and the hidden acceptance,
    both written outside the project on purpose, and before every merge, because its sandbox
    protects `.git/`. Undocumented, each read like something going wrong."""
    text = _flat(_shipped_text("routemark-codex")).lower()
    assert "task contract" in text and "hidden acceptance" in text and "twice" in text
    assert "protects `.git/`" in text
    assert "expected" in text


def test_the_codex_skill_says_to_add_and_merge_the_project_where_it_lives():
    """The founder's Acme run, 2026-10-03: a Codex Controller copied the project into its own
    $TMPDIR, added the copy, and merged into it; nothing merged into the real repository. His rule,
    as he said it, beside the approvals it belongs with (the round of 2026-10-04, track A)."""
    text = _flat(_shipped_text("routemark-codex")).lower()
    rule = ("Add and merge the project where it lives. Never copy it to a folder the sandbox can write to "
            "run Routemark there, because the merge then lands in the copy and not in the user's "
            "repository. When `merge` asks to run outside the sandbox, approve it.")
    assert rule.lower() in text
    approvals = _flat(_shipped_text("routemark-codex").split("## Where a skill's instructions sit", 1)[1]
                      .split("\n## ", 1)[0]).lower()
    assert rule.lower() in approvals, "said once, where the merge approval is"
    assert text.count("add and merge the project where it lives") == 1


def test_the_setup_skill_says_the_project_is_added_where_it_lives():
    """Where `project add` is first given: the project is added where it lives, never a copy of it."""
    step_one = _flat(_shipped_text("routemark-setup").split("1. **Is the project added?**", 1)[1]
                     .split("2. **No repository yet.**", 1)[0])
    assert "added where it lives, never a copy of it" in step_one, step_one


def test_the_setup_skill_says_to_look_for_the_repository_in_a_folder_inside_first():
    """The founder's Acme run, 2026-10-03: the repository sat in a folder inside the one he named,
    and step 2 told the Controller to `git init` there itself, around the real repository (the round
    of 2026-10-04, F2, item 1). The step's other words stay."""
    step_two = _flat(_shipped_text("routemark-setup").split("2. **No repository yet.**", 1)[1]
                     .split("3. **The containment, then the file.**", 1)[0])
    rule = ("Look first for the repository in a folder inside the one the user named, and if it is there, "
            "add THAT folder: `git init` is only for a project that has no repository at all.")
    assert rule in step_two, step_two
    assert step_two.index(rule) < step_two.index("Do that yourself"), step_two
    # The quote of what `project add` prints is what it prints now.
    assert ("If the project's repository is in a folder inside this one, give that folder instead. If there "
            "is no repository at all, run `git init` there and commit the work first: a delegate is handed a "
            "copy of a commit.") in step_two, step_two


def test_the_evaluation_says_the_temporary_folder_line_is_expected_for_its_scratch_project():
    """SETUP-6's scratch directory is usually under the temporary folder, so `project add` prints its
    "may be cleared ... added where it lives" line there (the round of 2026-10-04, F2, item 3)."""
    section = _flat(_shipped_text("routemark-setup").split("## The evaluation task", 1)[1])
    clause = ("`project add`'s line saying the scratch directory is under the system's temporary folder is "
              "expected for this scratch project and needs nothing done")
    assert clause in section, section
    assert section.index("routemark project add <scratch directory> --yes") < section.index(clause)


def test_a_machine_with_no_codex_gets_no_codex_folder(machine):
    """Routemark does not make a home for software this machine does not have."""
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    assert set(links_in(where["claude"])) == {"mine"}
    assert not (machine.user_home / ".codex").exists(), "Codex's home was made for it"
    assert list(where["controllers"]) == ["Claude Code"]


def test_every_codex_link_points_into_the_home(machine):
    codex_is_on_this_machine(machine)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    found = links_in(where["codex"])
    assert set(found) == {"mine"}, "Codex was not set up, so there was nothing to check"
    for name, points_at in found.items():
        assert str(machine.state) in points_at, f"{name} points outside the home: {points_at}"
        assert Path(points_at).is_dir(), f"{name} points at nothing"


def test_the_plan_names_every_controller_it_will_link_into(machine):
    codex_is_on_this_machine(machine)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    _, shown = routemark.skills_install(machine, agree=False, shipped=nothing_ships(machine))
    assert [c["name"] for c in shown["controllers"]] == ["Claude Code", "Codex"]
    assert a_controller(shown, "Codex")["dir"].endswith(".codex/skills")
    assert {e["controller"] for e in shown["to_link"]} == {"Claude Code", "Codex"}, shown
    assert sorted(e["link"] for e in shown["to_link"]) == sorted(
        str(machine.user_home / folder / "skills" / "mine") for folder in (".claude", ".codex"))


def test_nothing_is_linked_into_codex_without_the_yes(machine):
    codex_is_on_this_machine(machine)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    _, shown = routemark.skills_install(machine, agree=False, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    assert [e["controller"] for e in shown["to_link"]].count("Codex") == 1, shown
    assert not where["codex"].exists(), "a link was made in Codex before anyone said yes"
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert set(links_in(where["codex"])) == {"mine"}, "the yes did not link it"


def test_codexs_home_moves_with_codex_home(machine, tmp_path):
    """CODEX_HOME moves Codex's whole home, so it moves where its skills are read from."""
    elsewhere = tmp_path / "scratch-codex"
    elsewhere.mkdir()
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(
        machine, shipped=nothing_ships(machine), codex_home=str(elsewhere))
    assert set(links_in(elsewhere / "skills")) == {"mine"}
    assert not (machine.user_home / ".codex").exists(), "~/.codex was used, not CODEX_HOME"


def test_remove_takes_away_the_links_in_both_controllers(machine):
    codex_is_on_this_machine(machine)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    routemark.skills_install(machine, shipped=nothing_ships(machine))
    where = routemark.where_skills_are(machine)
    assert links_in(where["codex"]), "nothing to remove: the install did not set Codex up"
    done, gone = routemark.skills_remove(machine)
    assert done.returncode == 0, done.stdout + done.stderr
    assert {e["controller"] for e in gone["removed"]} == {"Claude Code", "Codex"}, gone
    assert links_in(where["claude"]) == {} and links_in(where["codex"]) == {}
    assert (where["own"] / "mine" / "SKILL.md").is_file(), "the skill itself went"


def test_something_of_another_s_in_codexs_folder_is_left_alone(machine):
    """The rule that guards Claude Code's folder guards Codex's, by the same code."""
    codex_is_on_this_machine(machine)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    where = routemark.where_skills_are(machine)
    where["codex"].mkdir(parents=True)
    theirs = where["codex"] / "mine"
    theirs.mkdir()
    theirs.joinpath("SKILL.md").write_text("somebody else's skill of the same name\n")
    _, plan = routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert theirs.joinpath("SKILL.md").read_text() == "somebody else's skill of the same name\n"
    assert [e["controller"] for e in plan["left_alone"]] == ["Codex"], plan
    assert [e["controller"] for e in plan["linked"]] == ["Claude Code"], plan


# --- 9. only the Controllers that are here (the founder, 2026-09-22) ---------
#
# He decided against setting Claude Code up unconditionally: Routemark links
# into a Controller it can see and no other. What it sees is that Controller's
# own home -- `CLAUDE_CONFIG_DIR` or `~/.claude`, `CODEX_HOME` or `~/.codex` --
# never the executable on PATH, which would make the answer depend on the
# machine the tests happen to run on.


def test_a_machine_with_no_controller_at_all_is_linked_into_nowhere_and_told_why(bare_machine):
    machine = bare_machine
    routemark.a_skill_of_this_machines_own(machine, "mine")
    _, shown = routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert shown["controllers"] == [], shown
    assert shown["linked"] == [] and shown["to_link"] == []
    assert not (machine.user_home / ".claude").exists(), "a home was made for a Controller"
    assert not (machine.user_home / ".codex").exists(), "a home was made for a Controller"
    said = shown["said"].lower()
    assert "claude code" in said and "codex" in said, shown["said"]
    assert "could not" in said or "no controller" in said, shown["said"]


def test_a_machine_with_only_codex_gets_no_claude_code_folder(bare_machine):
    machine = bare_machine
    codex_is_on_this_machine(machine)
    routemark.a_skill_of_this_machines_own(machine, "mine")
    _, shown = routemark.skills_install(machine, shipped=nothing_ships(machine))
    assert [c["name"] for c in shown["controllers"]] == ["Codex"], shown
    where = routemark.where_skills_are(machine)
    assert set(links_in(where["codex"])) == {"mine"}
    assert not (machine.user_home / ".claude").exists(), \
        "Claude Code's home was made on a machine that has no Claude Code"


def test_claude_codes_home_moves_with_claude_config_dir(bare_machine, tmp_path):
    """Claude Code keeps its configuration wherever CLAUDE_CONFIG_DIR says.

    Gating on a sign of a Controller would otherwise link nothing at all for
    somebody whose Claude Code is not under `~/.claude` -- which is the risk
    the founder accepted when he chose the gate, and this is what answers it.
    """
    machine = bare_machine
    elsewhere = tmp_path / "somewhere-else"
    elsewhere.mkdir()
    routemark.a_skill_of_this_machines_own(machine, "mine")
    _, shown = routemark.skills_install(
        machine, shipped=nothing_ships(machine), claude_config_dir=str(elsewhere))
    assert [c["name"] for c in shown["controllers"]] == ["Claude Code"], shown
    assert set(links_in(elsewhere / "skills")) == {"mine"}
    assert not (machine.user_home / ".claude").exists(), "~/.claude was used, not CLAUDE_CONFIG_DIR"


def test_the_codex_skill_says_a_denied_network_is_the_other_half_of_a_hidden_delegate():
    """Two separate things in Codex's own sandbox stop a delegate, not one.

    W6 found the first: a harness cannot write its own state directory, so
    `discover` reports nothing and a delegation dies before it starts. The
    session that found it happened to be running with the network enabled, so
    it never met the second, and the skill was written from that session alone.

    Measured on 2026-09-22 against the real Codex 0.154.0: under a plain
    `--sandbox workspace-write` the header says no network, and `curl
    https://example.com` inside it answers `Could not resolve host`. A harness
    that CAN write its state and cannot reach a provider fails differently, and
    a Controller told only the first cause will give the user the wrong one.
    """
    text = _shipped_text("routemark-codex")
    section = _flat(text.split("## Your own sandbox can hide every delegate", 1)[1]
                    .split("## Run `delegate` without holding the session", 1)[0])
    assert "network" in section.lower(), "the skill does not mention the network at all"
    assert "workspace-write" in section, "the skill does not name the sandbox mode that denies it"
    assert "could not resolve host" in section.lower(), \
        "the skill does not say what a denied network actually looks like"


def test_the_loop_says_a_hidden_check_asserts_the_result_without_the_delegates_own_test():
    """Step 2 of the loop, as `main` had it before the hold's round compressed it to "one asserts the
    result, not its tests" (restored by the round's fix pass, 2026-10-09): where the only test of a task
    would be one the delegate writes, at least one hidden check asserts the result WITHOUT that test. A
    check that runs the delegate's own test proves the test, not the result."""
    from routemark import skills

    text = " ".join((skills.packaged_dir() / "routemark" / "SKILL.md").read_text().split())
    assert ("If the only test of this task would be one the delegate writes, at least one hidden check "
            "asserts the result without that test.") in text
