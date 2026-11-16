"""POL-1 at the command line: show first, create on agreement, one question (containment) with a
default, and the data policy written as its one value, unrestricted, until policies exist (F8)."""

from __future__ import annotations

import io

import pytest

from routemark import cli, project
from test_project import repo  # noqa: F401  (fixture)


@pytest.fixture(autouse=True)
def no_harness_of_this_machines_own(monkeypatch):
    """Setting a project to sandboxed asks each harness ON THE PATH what it must reach from inside, so
    that the files a delegate will be able to read are named. A test must never put that question
    to a real harness the developer happens to have: the PATH here holds the system's tools only,
    and a test that wants a harness installs the fake."""
    monkeypatch.setenv("PATH", "/usr/bin:/bin")


def test_without_agreement_it_shows_and_creates_nothing(repo, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # nobody there
    assert cli.main(["project", "add", str(repo)]) == 0
    said = capsys.readouterr().out
    assert str(repo / project.FILE) in said
    assert 'containment = "open"' in said
    assert "--yes" in said
    assert not (repo / project.FILE).exists()


def test_with_yes_it_creates_and_says_what_open_means(repo, capsys):
    assert cli.main(["project", "add", str(repo), "--yes"]) == 0
    assert (repo / project.FILE).is_file()
    assert "can see what you can see" in capsys.readouterr().out


def test_settings_can_be_given_as_options(repo):
    assert cli.main(["project", "add", str(repo), "--yes", "--containment", "sandboxed"]) == 0
    assert project.load(repo).containment == "sandboxed"


def test_at_a_terminal_it_asks_one_question_and_return_takes_the_default(repo, capsys, monkeypatch):
    """The founder, the 1b sitting, question 6: `autonomy` is gone. And F8, decision 3 option A
    (2026-09-25): the data policy is not asked either. It is written as unrestricted, and one line
    says so, says anything else is refused when work starts, and that policies come with team
    licences."""
    asked = []
    answers = iter(["", "y"])
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or next(answers))
    assert cli.main(["project", "add", str(repo)]) == 0
    assert len(asked) == 2, asked  # containment, then "create it?"
    assert not any("attended" in question or "data" in question for question in asked), asked
    said = [line for line in capsys.readouterr().out.splitlines() if "data_policy" in line and "#" not in line]
    assert len(said) == 1, said
    assert "unrestricted" in said[0] and "refused" in said[0] and "team licences" in said[0], said
    loaded = project.load(repo)
    assert (loaded.containment, loaded.data_policy) == ("open", "unrestricted")


def test_the_question_and_the_option_name_the_three_containments(repo, monkeypatch, capsys):
    """`image` is the third value (the founder's 0 A of 2026-10-29): the one question and `--containment`'s help
    name all three, and an answer of `image` is taken."""
    asked = []
    answers = iter(["image", "y"])
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or next(answers))
    assert cli.main(["project", "add", str(repo)]) == 0
    assert asked[0] == "What may a delegate reach: open, sandboxed or image? [open] ", asked
    assert project.load(repo).containment == "image"
    capsys.readouterr()
    with pytest.raises(SystemExit):
        cli.main(["project", "add", "--help"])
    said = " ".join(capsys.readouterr().out.split())
    assert ("or image, where it runs in a container from an image and can change only its own private copy"
            in said), said


def test_at_a_terminal_an_answer_is_used_and_no_means_no(repo, monkeypatch):
    answers = iter(["sandboxed", "n"])
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert cli.main(["project", "add", str(repo)]) == 0
    assert not (repo / project.FILE).exists()


def _input_closed(prompt=""):
    """Ctrl-D at the question: standard input is closed before anything is typed."""
    raise EOFError


@pytest.mark.parametrize("answers", [[], [""]], ids=["closed at the first question", "closed at create it"])
def test_at_a_terminal_a_closed_input_is_no_and_creates_nothing(repo, monkeypatch, answers):
    """The stranger run of 2026-10-15 (the founder's yes to the fix): Ctrl-D printed a Python traceback."""
    given = iter(answers)

    def typed(prompt=""):
        for answer in given:
            return answer
        return _input_closed()

    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", typed)
    assert cli.main(["project", "add", str(repo)]) == 0
    assert not (repo / project.FILE).exists()


def test_there_is_no_autonomy_option_and_asking_for_one_is_loud(repo, capsys):
    """A user who still types the old flag is told, and nothing is created."""
    with pytest.raises(SystemExit) as stopped:
        cli.main(["project", "add", str(repo), "--yes", "--autonomy", "unattended"])
    assert stopped.value.code != 0
    assert "autonomy" in capsys.readouterr().err
    assert not (repo / project.FILE).exists()


def test_a_problem_is_said_plainly_with_its_next_step(tmp_path, capsys):
    assert cli.main(["project", "add", str(tmp_path / "nowhere"), "--yes"]) == 2
    said = capsys.readouterr().err
    assert "nowhere" in said and "git init" in said


def test_a_folder_inside_a_repository_is_refused_at_the_command_line_naming_the_root(repo, capsys):
    """The founder's answer 1 of 2026-10-05: the same refusal delegation gives, said earlier."""
    import shlex

    folder = repo / "frontend"
    folder.mkdir()
    assert cli.main(["project", "add", str(folder), "--yes"]) == 2
    said = capsys.readouterr().err
    assert f"is a folder inside the git repository at {repo.resolve()}" in said, said
    command = said[said.index("`") + 1:said.rindex("`")]
    assert shlex.split(command) == ["routemark", "project", "add", str(repo.resolve())], said
    assert not (folder / project.FILE).exists() and not (repo / project.FILE).exists()


# --- The setup skill's own recipe for a folder with no repository (the usability round, U1) -------
#
# Its commands are read out of the skill file and run, as a Controller runs them, against a real
# directory and a real git; then `project add`. With nothing in the folder, `git add -A` stages nothing
# and the commit exited 1 (probe `empty_folder`).

PLACEHOLDER = "<the project's directory>"


def _step_two():
    from test_skills import _shipped_text

    return (_shipped_text("routemark-setup").split("2. **No repository yet.**", 1)[1]
            .split("3. **The containment, then the file.**", 1)[0])


def _recipes():
    """Each fenced block of step 2 with the prose just before it, in the skill's order."""
    parts = _step_two().split("```")
    return [(" ".join(parts[i - 1].split()), [line.strip() for line in parts[i].splitlines() if line.strip()])
            for i in range(1, len(parts), 2)]


def _run(line, folder, env):
    import shlex
    import subprocess

    argv = shlex.split(line.replace(PLACEHOLDER, shlex.quote(str(folder))))
    return subprocess.run(argv, env=env, capture_output=True, text=True)


def _env(home, identity=True):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_CONFIG_NOSYSTEM": "1"}
    if identity:
        return {**env, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    # A fresh machine: no name and no email anywhere, and git not allowed to guess them.
    return {**env, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "user.useConfigOnly", "GIT_CONFIG_VALUE_0": "true"}


def _the_empty_folders_recipe():
    """The last block of step 2 that commits: the empty folder's, said after the folder-with-files one."""
    said, lines = [(said, lines) for said, lines in _recipes() if any(" commit" in line for line in lines)][-1]
    return said, lines


def test_the_setup_skills_recipe_makes_a_first_commit_in_an_empty_folder(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "an empty folder"
    folder.mkdir()
    said, lines = _the_empty_folders_recipe()
    for line in lines:
        done = _run(line, folder, _env(tmp_path))
        assert done.returncode == 0, (line, done.stdout, done.stderr)
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # nobody there
    assert cli.main(["project", "add", str(folder)]) == 0, capsys.readouterr().err
    assert "Nothing was created" in capsys.readouterr().out
    assert "nothing in it" in said, "the recipe is said as the one for an empty folder"


def test_the_empty_commit_is_said_to_the_user_as_what_it_is():
    said, lines = _the_empty_folders_recipe()
    assert any("--allow-empty" in line for line in lines), lines
    assert "a commit that holds no file" in said, said


def test_the_setup_skills_recipe_for_a_folder_with_files_still_commits_them(tmp_path, monkeypatch):
    folder = tmp_path / "a folder with files"
    folder.mkdir()
    (folder / "app.py").write_text("print('hello')\n")
    said, lines = _recipes()[0]
    assert "add -A" in " ".join(lines), lines
    for line in lines:
        assert _run(line, folder, _env(tmp_path)).returncode == 0, line
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # nobody there
    assert cli.main(["project", "add", str(folder)]) == 0
    import subprocess
    assert subprocess.run(["git", "-C", str(folder), "ls-files"], capture_output=True, text=True,
                          env=_env(tmp_path)).stdout.split() == ["app.py"]


def test_with_no_git_identity_the_skills_next_paragraph_finishes_the_empty_folders_recipe(tmp_path, monkeypatch, capsys):
    """The recipe's next paragraph: git says it does not know who is committing; the name and email are
    set for this repository alone, the commit is run again, and then `project add`."""
    import re

    folder = tmp_path / "an empty folder"
    folder.mkdir()
    _, lines = _the_empty_folders_recipe()
    commit = [line for line in lines if " commit" in line][0]
    for line in lines:
        done = _run(line, folder, _env(tmp_path, identity=False))
        if line == commit:
            assert done.returncode != 0 and "who you are" in done.stderr.lower(), done.stderr
    paragraph = " ".join(_step_two().split("If git says it does not know who is committing", 1)[1].split())
    name = re.search(r"`(git -C <the project's directory> config user\.name \"<name>\")`", paragraph).group(1)
    for setting in (name.replace("<name>", "A Name"),
                    name.replace("user.name", "user.email").replace("<name>", "a@example.invalid")):
        assert _run(setting, folder, _env(tmp_path, identity=False)).returncode == 0, setting
    assert "run the commit again" in paragraph, paragraph
    assert _run(commit, folder, _env(tmp_path, identity=False)).returncode == 0
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # nobody there
    assert cli.main(["project", "add", str(folder)]) == 0, capsys.readouterr().err


def test_the_setup_skill_quotes_the_refusal_of_a_folder_inside_a_repository_as_it_is_printed(repo):
    """Guidance moves with the fix: the skill's quote is what `project add` prints, the paths as blanks.
    Said beside the reverse case, after the recipe, with how a check for that folder is written."""
    folder = repo / "frontend"
    folder.mkdir()
    with pytest.raises(project.Problem) as problem:
        project.preview(folder)
    blanks = lambda said: said.replace(str(folder.resolve()), "<directory>").replace(str(repo.resolve()), "<root>")
    step = " ".join(_step_two().split())
    assert blanks(problem.value.message) in step, blanks(problem.value.message)
    assert blanks(problem.value.next_action) in step, blanks(problem.value.next_action)
    case = step.split("**A folder inside a repository.**", 1)[1]
    assert "run from the root, so a check for the folder the user named is written as a command that goes there" in case


def test_the_setup_skill_asks_the_user_which_folder_is_the_project_and_adds_the_root_only_on_their_word():
    """Routemark cannot tell `frontend/` of a project from a new project that sits under some other
    repository (a home folder kept in git): which folder it is, is the user's (the review of track B,
    2026-10-05). Either answer has its way on: the root, or this folder after `git init` there."""
    case = " ".join(_step_two().split()).split("**A folder inside a repository.**", 1)[1]
    assert "which folder the project is, is the user's to say" in case, case
    assert "Read the user those two lines and ask which they mean." in case, case
    assert "Add the root only on the user's word." in case, case
    assert ("Or this folder as a project of its own: follow the recipe above in this folder; after "
            "`git init` there, it is its own root.") in case, case
    assert "tell the user you did and why" not in case, "the root is not added before the user says so"


def test_a_project_must_be_named(repo, monkeypatch):
    monkeypatch.chdir(repo)
    with pytest.raises(SystemExit) as stopped:
        cli.main(["project", "add", "--yes"])
    assert stopped.value.code != 0
    assert not (repo / project.FILE).exists()


# --- W1.6, charter principle 3: what is SAID when a project is set to sandboxed -----------------

# Each is one of the things the founder said must be SAID (the 1b sitting, questions 1 and 4, and his
# five answers after the launch measurements), in words a user understands.
WHAT_MUST_BE_SAID = {
    "the delegate can touch only its own copy": "only its own private copy",
    "the internet is open, so the copy's contents can still leave the machine": "can still leave this machine",
    "the user's deployment logins are out of reach": "deployment logins are out of its reach",
    "a token in the environment or in the project is not covered (DELEG-9)": "token in your environment, or in the project",
    "the delegate CAN read the harness's own files, its settings and its code, and for some harnesses its login":
        "CAN read the harness's own files (its settings, its code), and for some harnesses its login",
    "it can reach this machine's localhost": "localhost",
    "it cannot run a server or listen on a port, and a check that starts one fails": "check that starts one fails",
    "the user's global instructions and skills reach the harness only through its own files":
        "your global instructions and skills reach it only where they are among the harness's own files",
    "a login that renews its own token cannot save the new one": "cannot save the new one",
    "the stated residual, in words a user understands": "macOS itself offers to every program",
    "where what may also be read is kept": "readable",
}


def test_setting_a_project_to_sandboxed_says_plainly_what_that_does_and_does_not_cover(repo, capsys, monkeypatch, tmp_path):
    from test_discover import install
    (tmp_path / "bin").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:/usr/bin:/bin")
    install(tmp_path)
    assert cli.main(["project", "add", str(repo), "--yes", "--containment", "sandboxed"]) == 0
    said = capsys.readouterr().out
    for what, words in WHAT_MUST_BE_SAID.items():
        assert words in said, f"not said: {what}"
    # The paths are the harness's own answer, named, never opened and never a value.
    assert f"{tmp_path}/.local/share/opencode/auth.json" in said and f"{tmp_path}/.config/opencode" in said
    assert "mach-lookup" not in said, "the residual is said in the profile's words, not a user's"
    assert "can see what you can see" not in said, "a sandboxed project was told it is open"


def test_the_sandboxed_plan_is_true_on_every_operating_system(repo, capsys, monkeypatch):
    """The overnight of 2026-10-02, night 3's P-2 (the final pass, item 8): on Linux the plan said
    "On this Mac a delegate ... run inside a sandbox", and every `delegate` then stopped at SAFE-3.
    One sentence true on both systems, with no branch on the platform: the sandbox is macOS's, and
    on another operating system a sandboxed project is refused when work starts."""
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # nobody there
    assert cli.main(["project", "add", str(repo), "--containment", "sandboxed"]) == 0
    said = " ".join(capsys.readouterr().out.split())
    assert "On this Mac" not in said, said
    assert "run inside macOS's sandbox" in said, said
    assert "on another operating system a sandboxed project is refused when work starts (SAFE-3)" in said, said
    assert not (repo / project.FILE).exists()


def test_it_is_said_by_the_question_too_and_before_the_file_is_agreed(repo, capsys, monkeypatch):
    answers = iter(["sandboxed", "", "n"])
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert cli.main(["project", "add", str(repo)]) == 0
    assert "only its own private copy" in capsys.readouterr().out
    assert not (repo / project.FILE).exists()


def test_an_open_project_is_said_nothing_new(repo, capsys):
    assert cli.main(["project", "add", str(repo), "--yes"]) == 0
    said = capsys.readouterr().out
    # The file's comment line names the three values (ROU-200): that is said to every project, open ones too.
    for as_it_always_said in ("sandboxed containment", "open, sandboxed or image", "open or sandboxed",
                              "is not sandboxed"):
        said = said.replace(as_it_always_said, "")
    assert "sandbox" not in said, said
    assert "readable" not in said


def test_data_policy_help_says_what_may_be_typed(capsys):
    with pytest.raises(SystemExit):
        cli.main(["project", "add", "--help"])
    said = capsys.readouterr().out
    assert '"unrestricted"' in said
    # Moved with the sweep (item 5): "this phase" was a term only the builders knew. The rule is
    # said in words, the id after it.
    flat = " ".join(said.split())
    assert "the only value this version honours" in flat and "(POL-1)" in flat, said


# --- Question 7 of the launch sitting (the founder, 2026-10-01): the checks are empty and the
# Controller fills them. One printed sentence, after the file's content; the file keeps its shape.

CHECKS_ARE_EMPTY = ("is empty", "Controller", "test command", "[checks] commands", "explains",
                    "before the first delegation", "every result")


def test_the_plan_says_the_checks_are_empty_and_who_fills_them(repo, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # nobody there
    assert cli.main(["project", "add", str(repo)]) == 0
    said = capsys.readouterr().out
    after_the_file = said.split("commands = []", 1)[1]
    for words in CHECKS_ARE_EMPTY:
        assert words in after_the_file, f"not said after the file's content: {words!r}"
    assert not (repo / project.FILE).exists()


# --- The round of 2026-10-04, track A: a directory under the system's temporary folder ----------

UNDER_THE_TEMPORARY_FOLDER = "is under the system's temporary folder, which the system may clear"


@pytest.fixture
def spaced(tmp_path):
    """A repository under the temporary folder whose path has a space, like the founder's Acme run."""
    root = tmp_path / "Back End"
    root.mkdir()
    return _a_repo(root)


def _a_repo(where):
    import subprocess

    root = where / "my app"
    root.mkdir()
    (root / "README.md").write_text("hello\n")
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": str(where),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for cmd in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *cmd], cwd=root, env=env, check=True, capture_output=True)
    return root


def test_the_plan_says_a_directory_under_the_temporary_folder_may_be_cleared(spaced, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # nobody there
    assert cli.main(["project", "add", str(spaced)]) == 0
    said = capsys.readouterr().out
    assert f"{spaced} {UNDER_THE_TEMPORARY_FOLDER}." in said, said
    assert '\n  routemark project add "$PROJECT_FOLDER"\n' in said, said
    assert said.rstrip().endswith("Nothing was created. Run this again with --yes to create it."), said
    assert not (spaced / project.FILE).exists()


def test_adding_with_yes_says_it_too_and_still_creates_the_file(spaced, capsys):
    assert cli.main(["project", "add", str(spaced), "--yes"]) == 0
    said = capsys.readouterr().out
    assert f"{spaced} {UNDER_THE_TEMPORARY_FOLDER}." in said, said
    assert said.rstrip().endswith(f"Created {spaced / project.FILE}."), said
    assert project.load(spaced).containment == "open"


def test_a_directory_not_under_the_temporary_folder_is_said_nothing_new(repo, capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(project, "temporary_folders", lambda: [str(tmp_path / "elsewhere")])
    assert cli.main(["project", "add", str(repo), "--yes"]) == 0
    said = capsys.readouterr().out
    assert "temporary" not in said and "PROJECT_FOLDER" not in said, said


def test_project_add_dot_prints_the_full_path_in_all_three_lines(repo, capsys, monkeypatch):
    """The round of 2026-10-04, F2, item 2: `routemark project add .` printed ". is under the system's
    temporary folder", "creates one file, routemark.toml" and "Created routemark.toml.": the
    directory as typed. Each now names the full path, and the file is made where the plan said."""
    monkeypatch.chdir(repo)
    assert cli.main(["project", "add", ".", "--yes"]) == 0
    said = capsys.readouterr().out
    full = repo.resolve()
    assert said.startswith(f"Adding this project creates one file, {full / project.FILE}:\n"), said
    assert f"\n{full} {UNDER_THE_TEMPORARY_FOLDER}." in said, said
    assert said.rstrip().endswith(f"Created {full / project.FILE}."), said
    assert ". is under" not in said and "Created routemark.toml" not in said, said
    assert project.load(repo).containment == "open"


def test_adding_with_yes_says_it_too_and_the_file_keeps_its_shape(repo, capsys):
    shown = project.preview(repo)
    assert cli.main(["project", "add", str(repo), "--yes"]) == 0
    said = capsys.readouterr().out
    for words in CHECKS_ARE_EMPTY:
        assert words in said, f"not said with --yes: {words!r}"
    written = (repo / project.FILE).read_text()
    assert written == shown["content"]
    assert "before the first delegation" not in written, "the sentence is printed, never written"
