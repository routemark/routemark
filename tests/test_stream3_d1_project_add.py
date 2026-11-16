"""`routemark project add` on a project that is already added (stream 3, track D, item 1).

The row of 2026-10-01: it printed the plan as if the file were new and "Nothing was created. Run this
again with --yes to create it."; with `--yes` it printed the plan again and then stopped with "already
exists". The founder's words, 2026-10-09, printed IN PLACE OF the plan, with exit 0 and no new stop:

    This project is already added: `<the file>` is there, and nothing was changed. Its checks: `<each
    command, or "none">`. To change them, edit that file.

The stops `project.preview` makes are still said first. Nothing is created, written or asked. A file
that is there and does not read as a project file is NOT decided: `project add` says of it what it said
before, and the last tests here hold that still.
"""

from __future__ import annotations

import io
import json

import pytest

from routemark import cli, credentials, judge, progress, project
from test_project import repo  # noqa: F401  (fixture)


@pytest.fixture(autouse=True)
def no_harness_of_this_machines_own(monkeypatch):
    """As `tests/test_project_cli.py` has it: a plan for a sandboxed project asks each harness on the
    PATH what it must reach, and a test never puts that question to a real one."""
    monkeypatch.setenv("PATH", "/usr/bin:/bin")


@pytest.fixture
def nobody_there(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(""))


def _added(root, *commands, containment="open"):
    """A project already added, its file holding these checks. -> (the file, its bytes)."""
    project.create(root, containment=containment)
    path = root / project.FILE
    if commands:
        listed = ", ".join(json.dumps(command) for command in commands)
        path.write_text(path.read_text().replace("commands = []", f"commands = [{listed}]"))
    return path, path.read_bytes()


def _already(path, checks: str) -> str:
    return (f"This project is already added: `{path}` is there, and nothing was changed. "
            f"Its checks: {checks}. To change them, edit that file.\n")


KEY = "sk-" + "a1B2c3D4e5F6g7H8" * 2  # built here, so no literal sits in the repository; never a real key
WITH_A_KEY = f"curl -fsS -H 'Authorization: Bearer {KEY}' https://example.invalid/health"


# --- the sentence, in place of the plan -------------------------------------------------------------


def test_without_yes_a_project_already_added_is_said_so_in_place_of_the_plan(repo, capsys, nobody_there):
    path, before = _added(repo, "pytest -q", "ruff check .")
    assert cli.main(["project", "add", str(repo)]) == 0
    told = capsys.readouterr()
    assert told.out == _already(path, "`pytest -q`, `ruff check .`"), told.out
    assert told.err == ""
    assert path.read_bytes() == before


def test_with_yes_it_says_the_same_and_stops_on_nothing(repo, capsys):
    path, before = _added(repo, "pytest -q")
    assert cli.main(["project", "add", str(repo), "--yes"]) == 0, "a project already added is not a stop"
    told = capsys.readouterr()
    assert told.out == _already(path, "`pytest -q`"), told.out
    assert told.err == "" and "already exists" not in told.out
    assert path.read_bytes() == before


def test_a_project_with_no_checks_is_told_none(repo, capsys, nobody_there):
    path, before = _added(repo)
    assert cli.main(["project", "add", str(repo)]) == 0
    assert capsys.readouterr().out == _already(path, "none")
    assert path.read_bytes() == before


def test_the_old_words_are_not_said_of_a_project_already_added(repo, capsys, nobody_there):
    _added(repo, "pytest -q")
    for argv in (["project", "add", str(repo)], ["project", "add", str(repo), "--yes"]):
        assert cli.main(argv) == 0
        said = capsys.readouterr().out
        for gone in ("Adding this project creates one file", "Nothing was created", "--yes", "Created ",
                     "commands = [", project.CHECKS_NOTE, project.OPEN_NOTE):
            assert gone not in said, f"still said: {gone!r}"


def test_at_a_terminal_nothing_is_asked(repo, capsys, monkeypatch):
    path, before = _added(repo, "pytest -q")
    asked = []
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or "y")
    assert cli.main(["project", "add", str(repo)]) == 0
    assert asked == [], f"asked of a project already added: {asked}"
    assert capsys.readouterr().out == _already(path, "`pytest -q`")
    assert path.read_bytes() == before


# --- an option that was typed and is not what the file holds: one more sentence, and still no stop ----
#
# The founder's decision 2 (B) of 2026-10-09. Sam's project is open; he runs `project add DIR
# --containment sandboxed --yes`, gets exit 0 and "nothing was changed", and the next delegate runs
# open. His words: "When `--containment` or `--data-policy` was typed and the file holds another, one
# more sentence, still exit 0: "`--containment sandboxed` was not applied: the file says `open`.""
# It follows his agreed sentence on the same run, here on a line of its own. The first build said
# nothing of a typed option, and one test pinned that; the pin is moved to what he decided.


def _not_applied(option: str, typed: str, held: str) -> str:
    return f"`--{option} {typed}` was not applied: the file says `{held}`.\n"


@pytest.mark.parametrize("more", [[], ["--yes"]], ids=["without --yes", "with --yes"])
def test_a_containment_typed_that_the_file_does_not_hold_is_said_not_applied(repo, capsys, nobody_there, more):
    path, before = _added(repo, "pytest -q")  # open, unrestricted
    assert cli.main(["project", "add", str(repo), "--containment", "sandboxed", *more]) == 0, "still not a stop"
    told = capsys.readouterr()
    assert told.out == (_already(path, "`pytest -q`")
                        + "`--containment sandboxed` was not applied: the file says `open`.\n"), told.out
    assert told.err == ""
    assert path.read_bytes() == before, "the file was changed"
    assert project.load(repo).containment == "open"


def test_it_is_said_the_other_way_round_of_a_sandboxed_project(repo, capsys, nobody_there):
    path, before = _added(repo, containment="sandboxed")
    assert cli.main(["project", "add", str(repo), "--containment", "open"]) == 0
    told = capsys.readouterr()
    assert told.out == _already(path, "none") + _not_applied("containment", "open", "sandboxed"), told.out
    assert told.err == "" and path.read_bytes() == before


@pytest.mark.parametrize("more", [[], ["--yes"]], ids=["without --yes", "with --yes"])
def test_a_data_policy_typed_that_the_file_does_not_hold_is_said_in_the_same_shape(repo, capsys, nobody_there, more):
    path, before = _added(repo, "pytest -q")
    assert cli.main(["project", "add", str(repo), "--data-policy", "restricted", *more]) == 0
    told = capsys.readouterr()
    assert told.out == (_already(path, "`pytest -q`")
                        + "`--data-policy restricted` was not applied: the file says `unrestricted`.\n"), told.out
    assert told.err == "" and path.read_bytes() == before
    assert project.load(repo).data_policy == "unrestricted"


def test_both_sentences_when_both_differ(repo, capsys, nobody_there):
    path, before = _added(repo, "pytest -q")
    typed = ["--data-policy", "restricted", "--containment", "sandboxed", "--yes"]
    assert cli.main(["project", "add", str(repo), *typed]) == 0
    told = capsys.readouterr()
    assert told.out == (_already(path, "`pytest -q`") + _not_applied("containment", "sandboxed", "open")
                        + _not_applied("data-policy", "restricted", "unrestricted")), told.out
    assert told.err == "" and path.read_bytes() == before


def test_only_the_one_that_differs_is_said(repo, capsys, nobody_there):
    path, _ = _added(repo, containment="sandboxed")
    typed = ["--containment", "sandboxed", "--data-policy", "restricted"]
    assert cli.main(["project", "add", str(repo), *typed]) == 0
    assert capsys.readouterr().out == (_already(path, "none")
                                       + _not_applied("data-policy", "restricted", "unrestricted"))


@pytest.mark.parametrize("typed", [[], ["--yes"], ["--containment", "open"], ["--data-policy", "unrestricted"],
                                   ["--containment", "open", "--data-policy", "unrestricted", "--yes"]],
                         ids=["nothing typed", "only --yes", "the containment it holds", "the data policy it holds",
                              "both as it holds them"])
def test_nothing_more_is_said_when_what_was_typed_is_what_the_file_holds_or_nothing_was(repo, capsys, nobody_there,
                                                                                         typed):
    path, before = _added(repo, "pytest -q")  # open, unrestricted
    assert cli.main(["project", "add", str(repo), *typed]) == 0
    told = capsys.readouterr()
    assert told.out == _already(path, "`pytest -q`"), told.out
    assert "not applied" not in told.out and told.err == ""
    assert path.read_bytes() == before


def test_at_a_terminal_nothing_is_asked_of_a_typed_option_either(repo, capsys, monkeypatch):
    path, before = _added(repo)
    asked = []
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": asked.append(prompt) or "y")
    assert cli.main(["project", "add", str(repo), "--data-policy", "restricted"]) == 0
    assert asked == [], f"asked of a project already added: {asked}"
    assert capsys.readouterr().out == _already(path, "none") + _not_applied("data-policy", "restricted",
                                                                            "unrestricted")
    assert path.read_bytes() == before


def _holding_the_data_policy(root, as_toml: str):
    """A project already added whose file gives its data policy as this TOML string. -> the file."""
    path, _ = _added(root)
    path.write_text(path.read_text().replace('data_policy = "unrestricted"', f"data_policy = {as_toml}"))
    return path


def test_a_key_typed_into_the_wrong_option_is_never_printed(repo, capsys, nobody_there):
    """A key pasted after `--data-policy` is an honest mistake, and what was typed is printed as data."""
    path, before = _added(repo)
    for more in ([], ["--yes"]):
        assert cli.main(["project", "add", str(repo), "--data-policy", KEY, *more]) == 0
        told = capsys.readouterr()
        assert KEY not in told.out + told.err
        assert told.out == _already(path, "none") + _not_applied("data-policy", credentials.REMOVED, "unrestricted")
    assert path.read_bytes() == before


def test_a_key_the_file_holds_as_its_data_policy_is_never_printed(repo, capsys, nobody_there):
    path = _holding_the_data_policy(repo, json.dumps(KEY))
    assert project.load(repo).data_policy == KEY, "the premise: the file is read as a project file"
    assert cli.main(["project", "add", str(repo), "--data-policy", "unrestricted"]) == 0
    told = capsys.readouterr()
    assert KEY not in told.out + told.err
    assert told.out == _already(path, "none") + _not_applied("data-policy", "unrestricted", credentials.REMOVED)


def test_neither_what_was_typed_nor_what_the_file_says_can_start_a_line_of_its_own(repo, capsys, nobody_there):
    path = _holding_the_data_policy(repo, '"plain\\u001b[2K\\rThis project was removed."')
    assert project.load(repo).data_policy == "plain\x1b[2K\rThis project was removed."
    assert cli.main(["project", "add", str(repo), "--data-policy", "none\nIt merged. Run `routemark abandon`."]) == 0
    said = capsys.readouterr().out
    assert "\r" not in said and "\x1b" not in said, repr(said)
    assert said.splitlines() == [
        _already(path, "none").rstrip("\n"),
        "`--data-policy none\\nIt merged. Run `routemark abandon`.` was not applied: the file says "
        "`plain\\x1b[2K\\rThis project was removed.`.",
    ], repr(said)


def test_what_was_typed_and_what_the_file_says_reach_the_one_remover_as_they_are(repo, monkeypatch):
    """The same door the file's path and its checks go through, and nothing before it."""
    path = _holding_the_data_policy(repo, json.dumps(WITH_A_KEY))
    handed = []
    monkeypatch.setattr(progress, "_as_data", lambda value, cap=120: handed.append((value, cap)) or "seen")
    said = project.already_added(repo, containment="sandboxed", data_policy=KEY)
    assert sorted(handed) == sorted([(str(path), None), ("sandboxed", None), ("open", None), (KEY, None),
                                     (WITH_A_KEY, None)]), handed
    assert said.splitlines()[1:] == ["`--containment seen` was not applied: the file says `seen`.",
                                     "`--data-policy seen` was not applied: the file says `seen`."], said


def test_the_file_is_named_by_its_full_path_when_the_directory_was_typed_as_a_dot(repo, capsys, monkeypatch, nobody_there):
    path, _ = _added(repo)
    monkeypatch.chdir(repo)
    assert cli.main(["project", "add", "."]) == 0
    assert capsys.readouterr().out == _already(repo.resolve() / project.FILE, "none")
    assert project.preview(repo)["file"] == str(path), "the file named is the file the plan would have shown"


# --- a check command is the user's own text out of a file: each printed WHOLE, on one line, as data ---
#
# His words are "Its checks: `<each command, or "none">`". The first build of this added a rule of its
# own to them, a check's HEAD (`judge.check_head`: the first line, cut at 80 characters), so a longer
# check and one of two lines were printed cut with no mark (the review's finding D-3; the founder's yes
# of 2026-10-09). Each command is printed whole, through the one remover (`progress._as_data`), which
# writes a line break or a control character as a visible escape.


def test_a_check_longer_than_80_characters_is_printed_whole(repo, capsys, nobody_there):
    long = "pytest -q " + " ".join(f"tests/test_part_{n:03d}.py" for n in range(40))
    assert len(long) > 900 and long[:80] == judge.check_head(long), "the premise: its head is a cut of it"
    path, _ = _added(repo, long)
    assert cli.main(["project", "add", str(repo)]) == 0
    said = capsys.readouterr().out
    assert said == _already(path, f"`{long}`"), said
    assert "tests/test_part_039.py`. To change them" in said, "the end of the command is not there"


def test_a_check_of_two_lines_is_printed_whole_on_one_line(repo, capsys, nobody_there):
    two_lines = "python3 - <<'EOF'\nprint('a whole program')\nEOF"
    path, _ = _added(repo, two_lines, "ruff check .")
    assert cli.main(["project", "add", str(repo)]) == 0
    said = capsys.readouterr().out
    assert said == _already(path, "`python3 - <<'EOF'\\nprint('a whole program')\\nEOF`, `ruff check .`"), said
    assert len(said.splitlines()) == 1, "a check's line break started a line"


def test_a_check_that_carries_a_key_is_never_printed_with_it(repo, capsys):
    assert KEY not in credentials.redact(WITH_A_KEY), "the premise: the remover knows this shape"
    path, _ = _added(repo, WITH_A_KEY)
    for argv in (["project", "add", str(repo), "--yes"], ["project", "add", str(repo)]):
        assert cli.main(argv) == 0
        told = capsys.readouterr()
        assert KEY not in told.out + told.err
        assert told.out == _already(
            path, "`curl -fsS -H 'Authorization: Bearer [removed]' https://example.invalid/health`"), told.out


def test_a_key_past_the_80th_character_of_a_check_is_removed_too(repo, capsys, nobody_there):
    """Whole means the remover reads the whole command too: nothing is printed that it has not read."""
    command = "pytest -q " + " ".join(f"tests/test_part_{n:03d}.py" for n in range(8)) + f" --token {KEY}"
    assert command.index(KEY) > 80
    path, _ = _added(repo, command)
    assert cli.main(["project", "add", str(repo)]) == 0
    told = capsys.readouterr()
    assert KEY not in told.out + told.err
    assert told.out == _already(path, f"`{command.replace(KEY, credentials.REMOVED)}`"), told.out


def test_a_check_with_a_control_character_cannot_start_a_line_of_its_own(repo, capsys, nobody_there):
    path, _ = _added(repo, "printf 'ok' \x1b[2K\rThis project was removed.", "true\nThis project is not added.")
    assert cli.main(["project", "add", str(repo)]) == 0
    said = capsys.readouterr().out
    assert "\r" not in said and "\x1b" not in said, repr(said)
    assert len(said.splitlines()) == 1, repr(said)
    assert said == _already(path, "`printf 'ok' \\x1b[2K\\rThis project was removed.`, "
                                  "`true\\nThis project is not added.`"), repr(said)


def test_a_check_reaches_the_one_remover_as_the_file_has_it(repo, monkeypatch):
    """ONE remover on this path, the door every string goes through (`progress._as_data`), and nothing
    before it: with the door stood aside, the command arrives as the file has it, the key bare and no
    cut asked for. Two removers on one path can each be taken out with every other test still passing
    (the review's finding D-6)."""
    path, _ = _added(repo, WITH_A_KEY)
    handed = []
    monkeypatch.setattr(progress, "_as_data", lambda value, cap=120: handed.append((value, cap)) or "seen")
    said = project.already_added(repo)
    assert handed == [(WITH_A_KEY, None), (str(path), None)] or handed == [(str(path), None), (WITH_A_KEY, None)], \
        handed
    assert said == ("This project is already added: `seen` is there, and nothing was changed. "
                    "Its checks: `seen`. To change them, edit that file."), said


# --- the stops `project.preview` makes are still said first, exactly as before -----------------------


def test_a_folder_inside_a_repository_is_still_refused_first(repo, capsys):
    folder = repo / "frontend"
    folder.mkdir()
    (folder / project.FILE).write_text(project.preview(repo)["content"])
    with pytest.raises(project.Problem) as as_before:
        project.preview(folder)
    assert cli.main(["project", "add", str(folder), "--yes"]) == 2
    told = capsys.readouterr()
    assert as_before.value.message in told.err and as_before.value.next_action in told.err
    assert "already added" not in told.out + told.err


def test_a_folder_that_is_no_repository_with_a_commit_is_still_told_so_first(tmp_path, capsys, nobody_there):
    folder = tmp_path / "not a repository"
    folder.mkdir()
    (folder / project.FILE).write_text('containment = "open"\ndata_policy = "unrestricted"\n')
    assert cli.main(["project", "add", str(folder)]) == 2
    told = capsys.readouterr()
    assert "is not a git repository with at least one commit" in told.err
    assert "already added" not in told.out + told.err


# --- NOT decided: a file that is there and does not read as a project file. As before. ---------------

NOT_A_PROJECT_FILE = {
    "does not parse": b'containment = [\n',
    "leaves a setting out": b'containment = "open"\n',
    "a containment the format does not know": b'containment = "locked-down"\ndata_policy = "unrestricted"\n',
    "checks is not a table": b'containment = "open"\ndata_policy = "unrestricted"\nchecks = 3\n',
    "commands is not a list": b'containment = "open"\ndata_policy = "unrestricted"\n[checks]\ncommands = 3\n',
    "is not text": b"\xff\xfe\x00\x01",
}


@pytest.mark.parametrize("what", sorted(NOT_A_PROJECT_FILE))
def test_a_file_that_does_not_read_as_a_project_file_is_said_what_it_was_said_before(repo, capsys, nobody_there, what):
    path = repo / project.FILE
    path.write_bytes(NOT_A_PROJECT_FILE[what])
    shown = project.preview(repo)

    assert cli.main(["project", "add", str(repo)]) == 0
    told = capsys.readouterr()
    assert told.out.startswith(f"Adding this project creates one file, {shown['file']}:\n\n{shown['content']}")
    assert told.out.rstrip().endswith("Nothing was created. Run this again with --yes to create it.")
    assert "already added" not in told.out and told.err == ""

    assert cli.main(["project", "add", str(repo), "--yes"]) == 2
    told = capsys.readouterr()
    assert f"{path} already exists." in told.err and "Edit it, or delete it to start again." in told.err
    assert "already added" not in told.out + told.err
    assert path.read_bytes() == NOT_A_PROJECT_FILE[what]


def test_a_project_that_is_not_added_yet_is_shown_its_plan_and_created_as_before(repo, capsys, nobody_there):
    shown = project.preview(repo)
    assert cli.main(["project", "add", str(repo)]) == 0
    said = capsys.readouterr().out
    assert said.startswith(f"Adding this project creates one file, {shown['file']}:\n") and "already added" not in said
    assert cli.main(["project", "add", str(repo), "--yes"]) == 0
    said = capsys.readouterr().out
    assert said.rstrip().endswith(f"Created {shown['file']}.") and "already added" not in said
    assert (repo / project.FILE).read_text() == shown["content"]
