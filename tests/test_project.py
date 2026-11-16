"""POL-1, POL-5, SAFE-6: a project is one file with two settings, each with a default.

It was three until 2026-09-21, when the founder removed `autonomy` (the 1b
sitting, question 6): how far work goes without the user is agreed between the
user and their Controller, not set in Routemark. An older file that still
carries the line keeps working and the line is ignored.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from routemark import project
from routemark.errors import Problem, Refusal


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "work"
    root.mkdir()
    (root / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(tmp_path),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for cmd in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *cmd], cwd=root, env=env, check=True, capture_output=True)
    return root


def test_the_preview_shows_the_file_and_creates_nothing(repo):
    shown = project.preview(repo)
    assert shown["file"] == str(repo / project.FILE)
    assert 'containment = "open"' in shown["content"]
    assert 'data_policy = "unrestricted"' in shown["content"]
    assert "autonomy" not in shown["content"]
    assert not (repo / project.FILE).exists()


def test_an_open_project_is_explained_plainly(repo):
    notes = " ".join(project.preview(repo)["notes"]).lower()
    assert "open" in notes and "can see what you can see" in notes


def test_a_sandboxed_project_gets_no_open_warning(repo):
    notes = " ".join(project.preview(repo, containment="sandboxed")["notes"]).lower()
    assert "can see what you can see" not in notes


def test_creating_writes_exactly_what_was_shown_and_it_loads_back(repo):
    shown = project.preview(repo)
    project.create(repo)
    assert (repo / project.FILE).read_text() == shown["content"]
    loaded = project.load(repo)
    assert (loaded.containment, loaded.data_policy) == ("open", "unrestricted")
    assert not hasattr(loaded, "autonomy"), "a project still carries an autonomy setting"
    assert loaded.checks == ()
    assert loaded.root == repo


def test_any_combination_is_a_valid_file(repo):
    project.create(repo, containment="sandboxed", data_policy="unrestricted")
    loaded = project.load(repo)
    assert (loaded.containment, loaded.data_policy) == ("sandboxed", "unrestricted")


def test_an_existing_project_file_is_never_overwritten(repo):
    (repo / project.FILE).write_text('containment = "sandboxed"\n')
    with pytest.raises(Problem):
        project.create(repo)
    assert (repo / project.FILE).read_text() == 'containment = "sandboxed"\n'


def test_a_file_that_leaves_a_setting_out_is_a_plain_problem_never_a_silent_default(repo):
    """A misspelt `data_polciy = "restricted"` must not load as unrestricted."""
    (repo / project.FILE).write_text('containment = "open"\ndata_polciy = "restricted"\n')
    with pytest.raises(Problem) as problem:
        project.load(repo)
    assert "data_policy" in problem.value.message
    assert 'data_policy = "unrestricted"' in problem.value.next_action


def test_checks_are_read_from_the_file(repo):
    (repo / project.FILE).write_text(project.preview(repo)["content"].replace(
        "commands = []", 'commands = ["pytest -q", "ruff check"]'))
    assert project.load(repo).checks == ("pytest -q", "ruff check")


@pytest.mark.parametrize(("old", "new"), [('"open"', '"locked-down"'), ('"open"', "[")])
def test_a_value_the_format_does_not_know_is_a_plain_problem_with_a_next_step(repo, old, new):
    (repo / project.FILE).write_text(project.preview(repo)["content"].replace(old, new))
    with pytest.raises(Problem) as problem:
        project.load(repo)
    assert project.FILE in problem.value.message
    assert problem.value.next_action


def test_a_directory_without_a_project_file_says_how_to_add_one(repo):
    with pytest.raises(Problem) as problem:
        project.load(repo)
    assert "project add" in problem.value.next_action


def test_the_add_command_it_prints_runs_as_printed_with_a_space_in_the_path(tmp_path):
    """iCloud's "Mobile Documents": the printed command must quote the path for a shell."""
    import shlex

    root = tmp_path / "Mobile Documents" / "my app"
    root.mkdir(parents=True)
    with pytest.raises(Problem) as problem:
        project.load(root)
    said = problem.value.next_action
    command = said[said.index("`") + 1:said.rindex("`")]
    assert shlex.split(command) == ["routemark", "project", "add", str(root)], said


def test_a_directory_that_is_not_a_git_repository_with_a_commit_is_a_plain_problem(tmp_path):
    with pytest.raises(Problem) as problem:
        project.preview(tmp_path)
    assert "git" in problem.value.next_action


def test_a_folder_that_holds_the_repository_in_a_folder_inside_it_is_told_to_give_that_folder(tmp_path):
    """The founder's Acme run, 2026-10-03: his repository sat in a folder inside the one he named
    (`.../Acme/Back End/acme_gcloud`). Told only to `git init` there, a new repository would be
    made around the real one. Words only (the round of 2026-10-04, F2): no search, no guess at which
    folder; the sentence comes before the `git init` advice, and the message is kept."""
    parent = tmp_path / "Back End"
    parent.mkdir()
    with pytest.raises(Problem) as problem:
        project.preview(parent)
    assert problem.value.message == f"{parent.resolve()} is not a git repository with at least one commit."
    said = problem.value.next_action
    inside = "If the project's repository is in a folder inside this one, give that folder instead."
    assert said.startswith(inside), said
    assert said.index(inside) < said.index("git init"), said
    assert said.endswith("run `git init` there and commit the work first: a delegate is handed a copy of a commit."), said


# --- a folder inside a repository that is not its root (the usability round, 2026-10-05, U3) ------
#
# The founder's answer 1 of 2026-10-05, word for word: "May `project add` refuse a folder that is
# inside a repository but is not its root, naming the root to add instead? It is the same refusal
# delegation already gives, said earlier, with no new stop." Yes. `git rev-parse HEAD` answers from a
# subfolder, so `project add` wrote `frontend/routemark.toml` and `copy.make` then refused it.

GIT_ENV = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def _git(where, *args, **extra):
    return subprocess.run(["git", *args], cwd=where, env={**GIT_ENV, "HOME": str(where), **extra},
                          check=True, capture_output=True, text=True).stdout.strip()


def _a_command_in(said):
    import shlex

    return shlex.split(said[said.index("`") + 1:said.rindex("`")])


@pytest.mark.parametrize("inside", ["frontend", "apps/web"])
def test_a_folder_inside_a_repository_is_refused_naming_the_root_to_add_instead(repo, inside):
    folder = repo / inside
    folder.mkdir(parents=True)
    with pytest.raises(Problem) as problem:
        project.preview(folder)
    assert problem.value.message == (f"{folder.resolve()} is a folder inside the git repository at "
                                     f"{repo.resolve()}, not that repository's root."), problem.value.message
    said = problem.value.next_action
    assert _a_command_in(said) == ["routemark", "project", "add", str(repo.resolve())], said
    assert "git init" not in said, "a second repository is not the repair inside one"
    with pytest.raises(Problem):
        project.create(folder)
    assert not (folder / project.FILE).exists() and not (repo / project.FILE).exists()


def test_the_root_it_names_carries_the_settings_that_were_given(repo):
    folder = repo / "frontend"
    folder.mkdir()
    with pytest.raises(Problem) as problem:
        project.preview(folder, containment="sandboxed")
    assert _a_command_in(problem.value.next_action) == [
        "routemark", "project", "add", str(repo.resolve()), "--containment", "sandboxed"]


def test_a_folder_inside_a_repository_with_no_commit_yet_is_told_its_root_too(tmp_path):
    root = tmp_path / "work"
    (root / "frontend").mkdir(parents=True)
    _git(root, "init", "-q")
    with pytest.raises(Problem) as problem:
        project.preview(root / "frontend")
    assert _a_command_in(problem.value.next_action)[-1] == str(root.resolve())


def test_the_root_is_decided_on_real_paths_not_on_how_it_is_spelt(repo, tmp_path):
    """macOS spells one folder two ways (`/var` and `/private/var`); a link is a third spelling. The
    root given by any of them adds; a subfolder given by any of them names the root's real path."""
    link = tmp_path / "a link to it"
    link.symlink_to(repo)
    assert project.preview(link)["file"] == str(repo.resolve() / project.FILE)
    spellings = [link]
    if str(repo).startswith("/private/var/"):
        spellings.append(Path(str(repo).removeprefix("/private")))
    for spelt in spellings:
        project.preview(spelt)  # does not raise
        (repo / "frontend").mkdir(exist_ok=True)
        with pytest.raises(Problem) as problem:
            project.preview(spelt / "frontend")
        assert _a_command_in(problem.value.next_action)[-1] == str(repo.resolve())


def test_a_worktree_has_a_git_file_and_is_a_root(repo, tmp_path):
    worktree = tmp_path / "a worktree"
    _git(repo, "worktree", "add", "-q", "-b", "other", str(worktree))
    assert (worktree / ".git").is_file()
    assert project.preview(worktree)["file"] == str(worktree.resolve() / project.FILE)


def test_a_submodule_has_a_git_file_and_is_a_root(repo, tmp_path):
    inner = tmp_path / "inner"
    inner.mkdir()
    (inner / "a.txt").write_text("a\n")
    _git(inner, "init", "-q")
    _git(inner, "add", "-A")
    _git(inner, "commit", "-q", "-m", "inner")
    _git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(inner), "lib")
    _git(repo, "commit", "-q", "-m", "a submodule")
    assert (repo / "lib" / ".git").is_file()
    assert project.preview(repo / "lib")["file"] == str((repo / "lib").resolve() / project.FILE)


def test_a_repository_whose_folder_name_ends_in_a_space_still_adds_at_its_root(tmp_path):
    """git's answer is stripped of its newline only: stripped whole, a root named `My Project ` became
    `My Project`, which does not exist, and `os.path.samefile` raised FileNotFoundError out of
    `project add` (the review of track B, 2026-10-05). Before the round this repository added."""
    root = tmp_path / "My Project "
    root.mkdir()
    (root / "a.txt").write_text("a\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "one")
    assert project.preview(root)["file"] == str(root.resolve() / project.FILE)


def _case_insensitive(folder):
    other = Path(str(folder).swapcase())
    return other != folder and other.exists()


def test_a_root_typed_in_other_capitals_adds_where_the_file_system_ignores_case(tmp_path):
    """macOS's file system ignores case by default, so `~/Work/App` and `~/work/app` are one folder and
    the root typed either way is the root. Decided by the file system, never by comparing strings."""
    root = tmp_path / "CaseRepo"
    root.mkdir()
    (root / "a.txt").write_text("a\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "one")
    typed = root.parent / "cASErEPO"
    if not _case_insensitive(root):
        pytest.skip("this file system tells capitals apart")
    project.preview(typed)  # does not raise: it is the root, spelt in other capitals
    (root / "frontend").mkdir()
    with pytest.raises(Problem):
        project.preview(typed / "frontend")


def test_git_is_asked_without_an_inherited_git_dir(repo, tmp_path, monkeypatch):
    """`copy._environment`'s rule: with `GIT_DIR` set (a git hook, `git rebase --exec`) git answers for
    the repository it names, and a folder in no repository at all was added."""
    nowhere = tmp_path / "in no repository"
    nowhere.mkdir()
    monkeypatch.setenv("GIT_DIR", str(repo / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(repo))
    with pytest.raises(Problem) as problem:
        project.preview(nowhere)
    assert problem.value.message == f"{nowhere.resolve()} is not a git repository with at least one commit."
    project.preview(repo)  # its own root still adds


def test_delegation_says_the_same_for_a_folder_added_before_this_was_refused(repo, tmp_path):
    """`copy.make`'s sentence for the same folder said "Run `git init` there": the wrong repair inside a
    repository, and a project added before this fix still meets it. Its words name the root too."""
    from routemark import copy as copy_module

    folder = repo / "frontend"
    folder.mkdir()
    with pytest.raises(Problem) as problem:
        copy_module.make(folder, tmp_path / "copy")
    said = problem.value.next_action
    assert str(repo.resolve()) in problem.value.message, problem.value.message
    assert _a_command_in(said) == ["routemark", "project", "add", str(repo.resolve())], said
    assert "git init" not in said, said
    # A folder in no repository is told what it always was.
    nowhere = tmp_path / "in no repository"
    nowhere.mkdir()
    with pytest.raises(Problem) as problem:
        copy_module.make(nowhere, tmp_path / "another copy")
    assert problem.value.message == f"{nowhere.resolve()} is not a git repository."
    assert problem.value.next_action == ("Run `git init` there and commit the work first: a delegate is handed "
                                         "a copy of a commit.")


def test_a_directory_given_as_typed_is_shown_and_created_by_its_full_path(repo, monkeypatch):
    """`routemark project add .` (the round of 2026-10-04, F2, item 2): the plan, the temporary-folder
    line and "Created" name the directory's full path, never the `.` that was typed; the file written
    is the file shown."""
    monkeypatch.chdir(repo)
    shown = project.preview(Path("."))
    full = repo.resolve()
    assert shown["file"] == str(full / project.FILE), shown["file"]
    note = _the_note(shown["notes"])
    assert note is not None and note.startswith(f"{full} {UNDER_THE_TEMPORARY_FOLDER}."), note
    created = project.create(Path("."))
    assert created["file"] == str(full / project.FILE)
    assert (repo / project.FILE).read_text() == shown["content"]


def test_open_and_unrestricted_is_usable_now(repo):
    project.create(repo)
    project.usable_in_this_phase(project.load(repo))  # does not raise


def test_a_sandboxed_project_is_usable_now(repo):
    """POL-1, phase 1b: `sandboxed` is honoured (SAFE-1), so it is no longer a "not yet"."""
    project.create(repo, containment="sandboxed")
    project.usable_in_this_phase(project.load(repo))  # does not raise


@pytest.mark.parametrize("setting", [{"data_policy": "restricted"},
                                     {"containment": "sandboxed", "data_policy": "restricted"}])
def test_a_later_phases_setting_is_refused_at_use_with_a_plain_explanation(repo, setting):
    project.create(repo, **setting)
    with pytest.raises(Refusal) as refused:
        project.usable_in_this_phase(project.load(repo))
    assert refused.value.requirement == "POL-1"
    assert list(setting.values())[-1] in refused.value.message
    assert "unrestricted" in refused.value.next_action


# --- an older project file that still carries the `autonomy` line ------------------------------
#
# The founder, the 1b sitting, question 6: "an old project file that still carries the line keeps
# working and the line is IGNORED". Nobody's project breaks. Before this the format knew the name,
# so an unknown value was a loud Problem; now the name is not read at all, and a value nobody has
# heard of is as uninteresting as any other line Routemark does not know.

AN_OLD_LINE = ['autonomy = "attended"', 'autonomy = "unattended"',
               'autonomy = "something nobody has heard of"']


def _a_file(repo, *lines):
    (repo / project.FILE).write_text(
        'containment = "open"\ndata_policy = "unrestricted"\n'
        + "".join(f"{line}\n" for line in lines)
        + '\n[checks]\ncommands = ["pytest -q"]\n')
    return project.load(repo)


def _carrying(repo, line):
    return _a_file(repo, line)


@pytest.mark.parametrize("line", AN_OLD_LINE)
def test_an_old_file_that_still_carries_the_autonomy_line_loads_exactly_as_one_without_it(repo, line):
    without = _a_file(repo)
    with_it = _carrying(repo, line)
    assert (with_it.containment, with_it.data_policy) == (without.containment, without.data_policy)
    assert with_it.checks == without.checks
    assert not hasattr(with_it, "autonomy")


@pytest.mark.parametrize("line", AN_OLD_LINE)
def test_an_old_file_that_still_carries_the_autonomy_line_runs_exactly_as_one_without_it(repo, line):
    """It is not read, so it cannot be refused: not even the value POL-1 used to stop on."""
    project.usable_in_this_phase(_carrying(repo, line))  # does not raise


# --- `readable`: what a sandboxed project's delegate and checks may READ outside the copy -------
#
# The founder, 2026-09-21 (his choice "B"): the agreed extra read paths are an OPTIONAL list in the
# project file, beside `containment`, kept by the Controller. Read only, never write.


def _with(repo, line, containment="sandboxed"):
    project.create(repo, containment=containment)
    text = (repo / project.FILE).read_text()
    (repo / project.FILE).write_text(text.replace("\n[checks]", f"{line}\n\n[checks]"))
    return project.load(repo)


def test_a_project_file_without_the_list_loads_as_it_always_did_and_nothing_extra_is_readable(repo):
    project.create(repo, containment="sandboxed")
    assert project.agreed_reads(project.load(repo)) == []
    assert "readable" not in project._render(**project.DEFAULTS), "an open project's file says something new"


def test_the_list_is_read_with_the_home_expanded(repo, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home" / ".local" / "bin").mkdir(parents=True)
    (tmp_path / "tools").mkdir()
    loaded = _with(repo, f'readable = ["~/.local/bin", "{tmp_path / "tools"}"]')
    assert project.agreed_reads(loaded) == [str(tmp_path / "home" / ".local" / "bin"), str(tmp_path / "tools")]


def test_on_an_open_project_the_list_is_ignored_whatever_it_holds(repo):
    loaded = _with(repo, 'readable = "not even a list"', containment="open")
    assert project.agreed_reads(loaded) == []
    project.usable_in_this_phase(loaded)


@pytest.mark.parametrize("line, words", [
    ('readable = "~/.local/bin"', "a list"),
    ("readable = [1, 2]", "a list"),
    ('readable = ["~/no-such-folder-anywhere"]', "is not there"),
    ('readable = ["relative/path"]', "full path"),
])
def test_a_list_that_cannot_be_used_is_a_plain_problem_that_says_which_line_to_fix(repo, line, words):
    loaded = _with(repo, line)
    with pytest.raises(Problem) as problem:
        project.agreed_reads(loaded)
    assert words in problem.value.message, problem.value.message
    assert "readable" in problem.value.next_action and str(repo / project.FILE) in problem.value.next_action


def test_a_list_that_would_make_routemarks_own_state_readable_is_a_plain_problem(repo, tmp_path, monkeypatch):
    """The hidden acceptance is kept with the run's record, in the state home. A delegate that can
    read that can read the half of acceptance it must never see (JUDGE-2)."""
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "home" / ".routemark"))
    (tmp_path / "home" / ".routemark" / "runs").mkdir(parents=True)
    for line in (f'readable = ["{tmp_path / "home"}"]', f'readable = ["{tmp_path / "home" / ".routemark" / "runs"}"]'):
        (repo / project.FILE).unlink(missing_ok=True)
        with pytest.raises(Problem) as problem:
            project.agreed_reads(_with(repo, line))
        assert "hidden" in problem.value.message and "readable" in problem.value.next_action


# --- a project added under the system's temporary folder (the round of 2026-10-04, track A) -----
#
# The founder's Acme run, 2026-10-03: a Controller copied the project into its own $TMPDIR, added
# the copy and merged into it. `project add` now says, in one printed line, that such a folder may be
# cleared and that a project is normally added where it lives. No stop, no setting, no change to the
# file. The temporary folder is $TMPDIR when set, /tmp, /private/tmp and /private/var/folders,
# compared on real paths; the roots are an argument so a test can say what is NOT under them (every
# test's own scratch directory is under the real ones).

UNDER_THE_TEMPORARY_FOLDER = "is under the system's temporary folder, which the system may clear"


def _the_note(notes):
    said = [note for note in notes if UNDER_THE_TEMPORARY_FOLDER in note]
    assert len(said) <= 1, said
    return said[0] if said else None


def test_the_temporary_folder_is_tmpdir_and_the_three_named_roots(monkeypatch, tmp_path):
    monkeypatch.setenv("TMPDIR", str(tmp_path / "mine"))
    assert project.temporary_folders() == [str(tmp_path / "mine"), "/tmp", "/private/tmp", "/private/var/folders"]
    monkeypatch.delenv("TMPDIR")
    assert project.temporary_folders() == ["/tmp", "/private/tmp", "/private/var/folders"]


def test_a_directory_is_under_a_root_only_when_it_is_inside_it(tmp_path):
    inside = tmp_path / "root" / "a project"
    inside.mkdir(parents=True)
    (tmp_path / "rootless").mkdir()
    roots = [str(tmp_path / "root")]
    assert project.under_the_temporary_folder(inside, roots)
    assert not project.under_the_temporary_folder(tmp_path / "rootless", roots), "a name that only starts the same"
    assert not project.under_the_temporary_folder(inside, [str(tmp_path / "elsewhere")])


def test_the_directory_and_the_roots_are_compared_on_real_paths(tmp_path):
    """/tmp and /var/folders are links on macOS: either spelling of either side must match."""
    real = tmp_path / "real"
    (real / "project").mkdir(parents=True)
    (tmp_path / "a link to it").symlink_to(real)
    assert project.under_the_temporary_folder(real / "project", [str(tmp_path / "a link to it")])
    assert project.under_the_temporary_folder(tmp_path / "a link to it" / "project", [str(real)])
    assert not project.under_the_temporary_folder(real / "project", [str(tmp_path / "not there")])


def test_a_project_under_the_temporary_folder_is_told_so_with_the_command_to_add_it_where_it_lives(repo):
    """Every test's scratch directory is under the real temporary folder: pytest's tmp_path is under
    $TMPDIR (macOS's /private/var/folders) or /tmp (the Linux container)."""
    note = _the_note(project.preview(repo)["notes"])
    assert note is not None, project.preview(repo)["notes"]
    assert note.startswith(f"{repo} {UNDER_THE_TEMPORARY_FOLDER}."), note
    assert "A project is normally added where it lives, because a merge lands in the project that was added." in note
    assert note.splitlines()[-1] == '  routemark project add "$PROJECT_FOLDER"', note
    assert "PROJECT_FOLDER" in note.splitlines()[0]


def test_the_command_carries_the_settings_that_were_given(repo):
    import shlex

    note = _the_note(project.preview(repo, containment="sandboxed", data_policy="unrestricted")["notes"])
    command = note.splitlines()[-1].strip()
    assert shlex.split(command) == ["routemark", "project", "add", "$PROJECT_FOLDER",
                                    "--containment", "sandboxed", "--data-policy", "unrestricted"], command


def test_a_project_not_under_the_temporary_folder_is_told_nothing_new(repo, tmp_path, monkeypatch):
    monkeypatch.setattr(project, "temporary_folders", lambda: [str(tmp_path / "elsewhere")])
    notes = project.preview(repo)["notes"]
    assert _the_note(notes) is None, notes
    assert notes == [project.CHECKS_NOTE, project.OPEN_NOTE]


def test_the_note_is_printed_never_written(repo):
    shown = project.create(repo)
    assert _the_note(shown["notes"]) is not None
    assert "temporary" not in (repo / project.FILE).read_text()


def test_the_directory_in_the_note_goes_through_the_remover(tmp_path):
    key = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository
    root = tmp_path / f"pasted-{key}"
    root.mkdir()
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(tmp_path),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for cmd in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "start"]):
        subprocess.run(["git", *cmd], cwd=root, env=env, check=True, capture_output=True)
    note = _the_note(project.preview(root)["notes"])
    assert note is not None and key not in note, note


def test_a_sandboxed_projects_new_file_shows_where_the_list_goes_without_setting_one(repo):
    shown = project.preview(repo, containment="sandboxed")["content"]
    assert "# readable = [" in shown
    project.create(repo, containment="sandboxed")
    assert project.agreed_reads(project.load(repo)) == []
