"""CON-1's skills clauses (the founder, 2026-10-07, the Skills sitting): the console's two documents about skills.

"... and the skills, those shipped with Routemark and those made on this machine, each readable in
full, with the Controllers each is linked into ... It reads the records and the skills in Routemark's
home ... A skill is never changed from the page: the user changes one with their Controller, and the
page prints the request to give it."

`/api/skills` is the list and `/api/skill/<shipped or own>/<name>` one skill's own text. Their shapes
were agreed first, in `tests/fixtures/console/skills.json` and `skill.json`, which the page is built
against; the first tests here tie what the server builds to them, key for key and type for type.

A skill made on this machine is a folder a Controller wrote, and its text is now SHOWN. So most of
this file is about how it is read: every step below the home opened as the directory itself and
relative to the one before, a file only as a regular file, a link never followed and always said,
and every read with a cap. One link is followed, and only that one (the founder, 2026-10-07): the
made-here folder itself, where a user keeps it somewhere else and leaves a link in its place.

Everything is SYNTHETIC. The shipped skills are a stand-in set a test writes and `skills.install`
copies into the suite's throwaway home; a Controller's home is a folder on the pretend machine. No
real Controller's home is opened, and nothing here starts a harness.
"""

from __future__ import annotations

import builtins
import io
import json
import os
import stat
from pathlib import Path

import pytest

from routemark import console, credentials, skills, state

from test_console import (  # noqa: F401  (helpers and fixtures)
    SECURITY,
    ask,
    control_characters,
    every_string,
    let_in,
    page,
    serving,
    snapshot,
)
from test_console_machine import a_controller, here, shape  # noqa: F401  (helpers and fixture)
from test_discover import machine  # noqa: F401  (fixture `here` is built on)

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures" / "console"
LIST = "/api/skills"
ONE = "/api/skill/"
VERSION = "0.1.0b21"
# A synthetic key of a shape the remover knows (the one test_console plants): never a real one.
PLANTED = "sk-" + "a1B2c3D4e5F6g7H8" * 2
WITNESS = "THE-SKILL-SAID-THIS"
ELSEWHERE = "WRITTEN-OUTSIDE-THE-SKILLS-FOLDER"
BELL = "\x07"
NOT_FOUND = (404, "text/plain; charset=utf-8", b"Not found.\n")


@pytest.fixture(autouse=True)
def this_version(monkeypatch):
    """The version installed, said: the suite's interpreter may carry an older checkout's."""
    monkeypatch.setattr(skills, "installed_version", lambda: VERSION)


# --- the pretend machine's skills ---------------------------------------------------


def text_of(name: str, description: str = "A skill, for a test.",
            body: str = "Run `routemark discover` to see what is on the machine.\n") -> str:
    """The text of a skill that passes the checker: frontmatter, then whatever it says."""
    return f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n\n{body}"


def written(root: Path, files: dict) -> Path:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content)
    return root


def install(here, shipped: dict) -> None:
    """`routemark skills install --yes`, with a stand-in for the skills inside the installed package."""
    root = here / "packaged"
    for name, files in shipped.items():
        written(root / name, files if isinstance(files, dict) else {skills.SKILL_FILE: files})
    skills.install(agree=True, shipped=root, say=lambda *_: None)


def made_here(name: str, files: dict | None = None, description: str = "A skill, for a test.") -> Path:
    """A skill made on this machine, written into `own/` BY THE TEST: Routemark never writes there."""
    state.open_home()
    return written(skills.own_dir() / name, files or {skills.SKILL_FILE: text_of(name, description)})


def by_name(entries: list[dict]) -> dict:
    return {entry["name"]: entry for entry in entries}


def links_of(entry: dict) -> dict:
    return {link["controller"]: (link["state"], link["why"]) for link in entry["links"]}


def said_about(document: dict, *words: str) -> list[str]:
    """The lines of `could_not_say` that hold every one of `words`."""
    return [line for line in document["could_not_say"] if all(word in line for word in words)]


A_BAD_COMMAND = "Then run `routemark delegate --tasks task.toml`.\n"


def everything_on_it(here, one_unreadable: bool = True) -> None:
    """A machine that shows every part of the list: two Controllers; shipped skills, one with a folder
    inside it and one a Controller's folder already has something at the name of; and skills made
    here that are an addition, linked and not linked, shadowed, failing the check, and (unless
    `one_unreadable` is False) one that holds a link, so that it cannot be checked and that is said."""
    a_controller(here, ".claude")
    codex = a_controller(here, ".codex")
    (codex / skills.SKILLS / "routemark-harness").mkdir(parents=True)  # theirs: left alone
    made_here("routemark-harness-custom", description="Read with routemark-harness.")
    made_here("routemark-fix-extension", {skills.SKILL_FILE: text_of(
        "routemark-fix-extension", "Read with routemark-fix.", A_BAD_COMMAND)})
    made_here("routemark-setup", description="A copy of the shipped setup skill, changed by hand.")
    install(here, {
        "routemark": {skills.SKILL_FILE: text_of("routemark", "Use whenever work might go to a delegate."),
                      "REFERENCE.md": "# Reference\n", "examples/one/task.toml": "[task]\n"},
        "routemark-fix": text_of("routemark-fix", "Use when a delegation failed."),
        "routemark-harness": {skills.SKILL_FILE: text_of("routemark-harness", "Use before delegating."),
                              "REPORT.md": "# Report\n"},
        "routemark-setup": text_of("routemark-setup", "Use when Routemark is new on a machine."),
    })
    made_here("release-notes", description="Use when the user asks for release notes.")  # after: not linked
    if one_unreadable:
        holding = made_here("holding-a-link", description="A skill whose folder holds a link.")
        (holding / "elsewhere.md").symlink_to(here / "nowhere.md")


# --- their shapes are the ones agreed -----------------------------------------------


def test_the_list_has_exactly_the_keys_and_types_of_the_agreed_fixture(here, page):
    """The fixture is a machine where everything could be read: every skill made here has its check,
    and nothing is in `could_not_say`. So is the machine here, and the two are compared whole. (A
    skill that could not be checked has a null check AND a line saying so, never one without the
    other: `test_a_skill_that_holds_a_link_is_not_checked_and_that_is_said`.)"""
    everything_on_it(here, one_unreadable=False)
    with console.start() as running:
        status, _, body = ask(running, LIST, cookie=let_in(running))
    assert status == 200
    served, agreed = json.loads(body), json.loads((FIXTURES / "skills.json").read_text())
    assert list(served) == list(agreed), "the document's own keys, in the fixture's order"
    assert shape([served]) == shape([agreed])
    for path in (("install",), ("shipped",), ("own",)):
        mine, theirs = served, agreed
        for key in path:
            mine, theirs = mine[key], theirs[key]
        assert list(mine) == list(theirs), path
    for mine, theirs in ((served["shipped"]["skills"], agreed["shipped"]["skills"]),
                         (served["own"]["skills"], agreed["own"]["skills"]),
                         (served["controllers"], agreed["controllers"]),
                         (served["shipped"]["skills"][0]["files"], agreed["shipped"]["skills"][0]["files"]),
                         (served["shipped"]["skills"][0]["links"], agreed["shipped"]["skills"][0]["links"])):
        assert {tuple(entry) for entry in mine} == {tuple(entry) for entry in theirs}, \
            "an entry's keys, in the fixture's order"
    checks = [entry["check"] for entry in served["own"]["skills"]]
    assert checks and all(list(check) == ["checked", "failures"] for check in checks)
    failures = [failure for check in checks for failure in check["failures"]]
    assert failures and all(list(failure) == ["file", "line", "text", "why"] for failure in failures)


def test_one_skills_text_has_exactly_the_keys_and_types_of_the_agreed_fixture(here, page):
    made_here("notes", {skills.SKILL_FILE: text_of("notes"), "notes.toml": '[kimi]\nquota = "403"\n'})
    with console.start() as running:
        status, headers, body = ask(running, ONE + "own/notes", cookie=let_in(running))
    assert status == 200 and headers["Content-Type"] == "application/json; charset=utf-8"
    served, agreed = json.loads(body), json.loads((FIXTURES / "skill.json").read_text())
    assert list(served) == list(agreed), "the document's own keys, in the fixture's order"
    assert shape([served]) == shape([agreed])
    assert [list(entry) for entry in served["files"]] == [["name", "bytes", "cut", "lines"]] * 2
    assert (served["where"], served["name"]) == ("own", "notes")
    assert served["files"][1] == {"name": "notes.toml", "bytes": 21, "cut": False,
                                  "lines": ["[kimi]", 'quota = "403"']}, "as the fixture writes the same file"


def test_the_skills_routemark_really_ships_are_all_listed_and_each_can_be_read_in_full(here):
    """The stand-in sets below prove the rules; this proves them against what is really shipped: every
    skill in the package is listed, has a description and a name the page can ask for, and all of its
    text is sent, with nothing left out, cut or said to be unreadable."""
    a_controller(here, ".claude")
    skills.install(agree=True, say=lambda *_: None)
    told = console.the_skills()
    assert told["could_not_say"] == []
    assert told["shipped"]["copied"] is True and told["shipped"]["taken_from"] == VERSION
    shipped = told["shipped"]["skills"]
    assert [entry["name"] for entry in shipped] == skills._skills_in(skills.packaged_dir()) and len(shipped) >= 5
    for entry in shipped:
        assert entry["description"], entry["name"]
        assert entry["links"] == [{"controller": "Claude Code", "state": "linked", "why": None}]
        one = console.one_skill("shipped", entry["name"])
        assert one["could_not_say"] == [], entry["name"]
        assert [(file["name"], file["bytes"]) for file in one["files"]] == \
            [(file["name"], file["bytes"]) for file in entry["files"]]
        on_disk = sorted(str(path.relative_to(skills.packaged_dir() / entry["name"]))
                         for path in (skills.packaged_dir() / entry["name"]).rglob("*") if path.is_file())
        assert sorted(file["name"] for file in one["files"]) == on_disk, entry["name"]
        for file in one["files"]:
            text = (skills.packaged_dir() / entry["name"] / file["name"]).read_text(encoding="utf-8")
            lines = text.replace("\t", "    ").split("\n")
            assert file["cut"] is False and file["bytes"] == len(text.encode())
            assert file["lines"] == (lines[:-1] if lines[-1] == "" else lines), (entry["name"], file["name"])


def test_a_description_is_read_as_the_checker_reads_a_frontmatter():
    assert skills.description_of(text_of("notes", "Use it: when a test asks.")) == "Use it: when a test asks."
    assert skills.description_of("---\nname: notes\ndescription: never closed\n") is None
    assert skills.description_of("---\nname: notes\ndescription:\n---\n") is None
    assert skills.description_of("# no frontmatter\n\ndescription: not one\n") is None
    assert skills.description_of("") is None


def described(written: str) -> str | None:
    """What `description_of` reads in a frontmatter that says its description this way, between two other keys."""
    return skills.description_of(f"---\nname: notes\n{written}\nallowed-tools: Bash\n---\n\n# notes\n")


@pytest.mark.parametrize("written, read", [
    # Folded and literal: the text is on the lines set in beneath the mark, and the mark is no part of it.
    ("description: >\n  Use when asked,\n  or when not.", "Use when asked, or when not."),
    ("description: >-\n  Use when asked,\n\n  or when not.", "Use when asked, or when not."),
    ("description: >+\n    Use when asked.", "Use when asked."),
    ("description: |\n  Use when asked,\n  or when not.", "Use when asked, or when not."),
    ("description: |-\n  Use when asked.", "Use when asked."),
    ("description: >2\n   Use when asked.", "Use when asked."),
    # A plain value that goes on, on lines set in beneath it.
    ("description: Use when asked,\n  or when not,\n\tor at all.", "Use when asked, or when not, or at all."),
    # In quotes: the quotes are no part of it, and a quote written inside is the one character.
    ('description: "Use it: when asked, \\"or\\" not."', 'Use it: when asked, "or" not.'),
    ("description: 'Use it: when it''s asked.'", "Use it: when it's asked."),
    ('description: "Use when asked,\n  or when not."', "Use when asked, or when not."),
    ("description: 'Use when asked,\n  or when not.'  # a note", "Use when asked, or when not."),
    ('description: "Line one.\\nLine two, caf\\u00e9."', "Line one. Line two, café."),
    # A line under it that reads like a key is a line of it.
    ("description: >-\n  Use when the task's\n  description: names a release.",
     "Use when the task's description: names a release."),
])
def test_a_description_written_over_lines_or_in_quotes_is_one_line_of_plain_words(written, read):
    assert described(written) == read


def test_a_description_is_the_frontmatters_own_key_and_never_a_line_under_another_key():
    assert skills.description_of(
        "---\nname: notes\ndescription: This one.\nmetadata: >\n  description: not this one\n---\n") == "This one."
    # Keys set in together, as YAML allows: what is under a key is set in further than the key.
    assert skills.description_of(
        "---\n  name: notes\n  description: >-\n    Use when asked.\n  other: x\n---\n") == "Use when asked."


@pytest.mark.parametrize("written", [
    "description: >", "description: >-\n", "description: |\nother: Use when asked.",   # the mark, and nothing under it
    "description: > Use when asked.", "description: |x", "description: >>",              # no mark YAML has
    'description: "never closed', "description: 'never closed\n  on any line",
    'description: "closed" and then more', "description: 'closed'and more",
    'description: "an escape \\q no reader has"', 'description: ""', "description: ''",
    'description: "half of a pair \\ud83d"',
    "description:\n  Use when asked.",   # nothing on its own line: the checker's reading, "does not say description"
])
def test_a_description_that_cannot_be_read_plainly_is_not_said_and_never_the_mark(written):
    assert described(written) is None


def test_the_reader_takes_one_of_the_two_folders_and_never_a_path(here):
    made_here("notes")
    assert [skill["name"] for skill in skills.read_narrowly(skills.OWN)["skills"]] == ["notes"]
    for where in ("", ".", "..", "own/notes", "../skills/own", "shipped.version", "Own"):
        with pytest.raises(KeyError):
            skills.read_narrowly(where)
    assert skills.read_narrowly(skills.OWN, "../own/notes")["skills"] == []
    assert skills.read_narrowly(skills.OWN, "notes/")["skills"] == []


def test_they_are_among_the_consoles_documents_and_the_placeholder_and_the_docstring_name_them():
    assert console.DOCUMENTS[LIST] is console.the_skills
    assert console.ONE_SKILL == ONE
    for address in (LIST, ONE):
        assert address.encode() in console.PLACEHOLDER, address
        assert address in console.__doc__, address
    assert b"<script" not in console.PLACEHOLDER.lower()


# --- the list: install, and the shipped copy -------------------------------------------


def test_the_install_command_is_always_there_spelt_by_the_server_with_whose_it_is(here):
    install_said = {"command": "routemark skills install", "whose": "the Controller's"}
    assert console.the_skills()["install"] == install_said, "with no state home"
    a_controller(here, ".claude")
    install(here, {"routemark": text_of("routemark")})
    assert console.the_skills()["install"] == install_said


def test_with_no_state_home_the_list_is_empty_and_nothing_is_made(here):
    a_controller(here, ".claude")
    told = console.the_skills()
    assert told["shipped"] == {"copied": False, "taken_from": None, "stale": None, "skills": []}
    assert told["own"] == {"skills": []}
    assert told["controllers"] == [{"name": "Claude Code", "dir": str(here / ".claude" / skills.SKILLS),
                                    "linked": 0, "not_linked": 0, "left_alone": 0}]
    assert told["could_not_say"] == [] and told["now"].endswith("+00:00")
    assert not state.home().exists(), "asking about the skills made the state home"
    assert not (here / ".claude" / skills.SKILLS).exists(), "asking made the Controller's skills folder"


def test_a_home_with_no_skills_folder_answers_the_same(here):
    state.open_home()
    told = console.the_skills()
    assert told["shipped"] == {"copied": False, "taken_from": None, "stale": None, "skills": []}
    assert told["own"] == {"skills": []} and told["controllers"] == [] and told["could_not_say"] == []
    assert console.one_skill("own", "notes") is None and console.one_skill("shipped", "routemark") is None
    assert not skills.skills_dir().exists(), "asking about the skills made their folder"


def test_copied_says_whether_the_home_holds_a_copy_of_the_shipped_skills(here):
    made_here("notes")
    told = console.the_skills()
    assert told["shipped"]["copied"] is False and told["shipped"]["skills"] == []
    assert [entry["name"] for entry in told["own"]["skills"]] == ["notes"]
    install(here, {})
    told = console.the_skills()
    assert told["shipped"]["copied"] is True and told["shipped"]["skills"] == [], "a copy that holds no skill"


def test_the_shipped_skills_are_the_homes_copy_never_the_packages_own_folder(here):
    assert skills._skills_in(skills.packaged_dir()), "the package ships skills, so this could tell them apart"
    assert console.the_skills()["shipped"]["skills"] == [], "nothing was copied, and the package's were listed"
    install(here, {"zebra": text_of("zebra"), "aardvark": text_of("aardvark"), "mole": text_of("mole")})
    told = console.the_skills()["shipped"]["skills"]
    assert [entry["name"] for entry in told] == ["aardvark", "mole", "zebra"], "the home's copy, in name order"


def test_taken_from_is_the_version_the_copy_was_taken_from_read_the_narrow_way(here, monkeypatch):
    install(here, {"routemark": text_of("routemark")})
    recorded = skills.skills_dir() / skills.SHIPPED_VERSION
    assert console.the_skills()["shipped"]["taken_from"] == VERSION
    recorded.unlink()
    recorded.write_text(f"1!{PLANTED}\n")
    assert console.the_skills()["shipped"]["taken_from"] is None, "not shaped like a version: none it can vouch for"
    recorded.unlink()
    (here / "another-file").write_text(VERSION + "\n")
    recorded.symlink_to(here / "another-file")
    assert console.the_skills()["shipped"]["taken_from"] is None, "a link is never read through"
    recorded.unlink()
    assert console.the_skills()["shipped"]["taken_from"] is None
    asked = []
    monkeypatch.setattr(skills, "_recorded_version", lambda path: asked.append(path) or "9.9.9")
    assert console.the_skills()["shipped"]["taken_from"] == "9.9.9", "read by the one reader that vouches for one"
    assert set(asked) == {recorded}


def test_stale_is_exactly_the_entry_attention_gives_for_the_skills(here, monkeypatch):
    install(here, {"routemark": text_of("routemark")})
    assert console.the_skills()["shipped"]["stale"] is None and console.attention()["skills"] is None
    monkeypatch.setattr(skills, "installed_version", lambda: "0.1.0b22")
    stale = console.the_skills()["shipped"]["stale"]
    assert stale == console.attention()["skills"]
    assert stale["command"] == "routemark skills install" and stale["whose"] == "the Controller's"
    assert VERSION in stale["said"] and "0.1.0b22" in stale["said"]


# --- the list: what a skill's entry holds -------------------------------------------------


def test_a_description_is_the_frontmatters_and_null_when_it_has_none(here):
    install(here, {"told": text_of("told", "Use when a test wants a description."),
                   "untold": "---\nname: untold\n---\n\n# untold\n",
                   "bare": "# bare\n\nNo frontmatter at all.\n"})
    told = by_name(console.the_skills()["shipped"]["skills"])
    assert told["told"]["description"] == "Use when a test wants a description."
    assert told["untold"]["description"] is None and told["bare"]["description"] is None
    made_here("mine", description="Read with told: what this machine learned.")
    assert by_name(console.the_skills()["own"]["skills"])["mine"]["description"] == \
        "Read with told: what this machine learned.", "everything after the first colon"


def test_files_are_every_regular_file_by_its_path_from_the_skill_with_its_size(here):
    install(here, {"routemark": {
        skills.SKILL_FILE: text_of("routemark"), "RECOMMENDATIONS.md": "r" * 11, "REFERENCE.md": "x" * 87,
        "examples/python-stdlib-sandboxed/task.toml": "t" * 9, "examples/a.toml": "", "zz.toml": "z",
        "a-b/x.md": "x", "a/y.md": "y"}})
    (entry,) = console.the_skills()["shipped"]["skills"]
    assert entry["files"] == [
        {"name": "SKILL.md", "bytes": len(text_of("routemark"))},
        {"name": "RECOMMENDATIONS.md", "bytes": 11},
        {"name": "REFERENCE.md", "bytes": 87},
        {"name": "a-b/x.md", "bytes": 1},
        {"name": "a/y.md", "bytes": 1},
        {"name": "examples/a.toml", "bytes": 0},
        {"name": "examples/python-stdlib-sandboxed/task.toml", "bytes": 9},
        {"name": "zz.toml", "bytes": 1},
    ], "SKILL.md first, then the rest in path order"


def test_at_most_forty_files_are_listed_and_the_rest_are_counted(here):
    files = {skills.SKILL_FILE: text_of("crowded")}
    files.update({f"notes/{number:03d}.txt": "n" for number in range(45)})
    made_here("crowded", files)
    told = console.the_skills()
    (entry,) = told["own"]["skills"]
    assert len(entry["files"]) == 40 == skills.FILES_SHOWN
    assert entry["files"][0]["name"] == "SKILL.md" and entry["files"][-1]["name"] == "notes/038.txt"
    (line,) = said_about(told, "crowded", "6 more")
    assert "40" in line, "46 files: forty listed, six counted"
    one = console.one_skill("own", "crowded")
    assert [entry["name"] for entry in one["files"]] == [listed["name"] for listed in entry["files"]]
    assert one["could_not_say"] == [line], "the same line, on the skill's own page"


def test_changed_is_the_newest_modification_time_among_its_files(here):
    where = made_here("dated", {skills.SKILL_FILE: text_of("dated"), "notes/old.md": "old\n"})
    os.utime(where / skills.SKILL_FILE, (1758700800, 1758700800))    # 2025-09-24T08:00:00Z
    os.utime(where / "notes" / "old.md", (1758704400, 1758704400))   # an hour later: the newest
    os.utime(where / "notes", (1790000000, 1790000000))              # a folder's own date is not a file's
    (entry,) = console.the_skills()["own"]["skills"]
    assert entry["changed"] == "2025-09-24T09:00:00+00:00", "as the other documents write a time"


def test_a_date_that_cannot_be_written_is_null_and_said_and_the_rest_stands(here, monkeypatch):
    """A file's date is whatever the file system holds, and one far enough out cannot be written as a time."""
    made_here("dated")
    made_here("other")
    writes = console._when

    def cannot(seconds):
        raise OverflowError("timestamp out of range for platform time_t")

    monkeypatch.setattr(console, "_when", cannot)
    told = console.the_skills()
    monkeypatch.setattr(console, "_when", writes)
    assert [(entry["name"], entry["changed"], entry["description"]) for entry in told["own"]["skills"]] == [
        ("dated", None, "A skill, for a test."), ("other", None, "A skill, for a test.")]
    assert len(told["could_not_say"]) == 2 and said_about(told, "dated", "OverflowError", "changed")
    assert all(entry["check"] == {"checked": 1, "failures": []} for entry in told["own"]["skills"])


def test_an_addition_names_the_shipped_skill_it_adds_to_and_that_skill_names_it(here):
    install(here, {"routemark-fix": text_of("routemark-fix"), "routemark-harness": text_of("routemark-harness"),
                   "routemark": text_of("routemark")})
    for name in ("routemark-harness-custom", "routemark-fix-extension", "routemark-fix-custom",
                 "gone-custom", "release-notes", "routemark-fixes"):
        made_here(name)
    told = console.the_skills()
    adds_to = {entry["name"]: entry["adds_to"] for entry in told["own"]["skills"]}
    assert adds_to == {"routemark-harness-custom": "routemark-harness", "routemark-fix-extension": "routemark-fix",
                       "routemark-fix-custom": "routemark-fix",
                       "gone-custom": None,  # no shipped skill called `gone` is there
                       "release-notes": None, "routemark-fixes": None}
    additions = {entry["name"]: entry["additions"] for entry in told["shipped"]["skills"]}
    assert additions == {"routemark": [], "routemark-fix": ["routemark-fix-custom", "routemark-fix-extension"],
                         "routemark-harness": ["routemark-harness-custom"]}
    assert {ending for ending in skills.ADDENDUM} == {"-custom", "-extension"}, "the endings are `skills`' own"


def test_each_skill_says_how_it_stands_in_each_controller_in_their_order(here):
    everything_on_it(here)
    told = console.the_skills()
    shipped, own = by_name(told["shipped"]["skills"]), by_name(told["own"]["skills"])
    for entry in list(shipped.values()) + [own["release-notes"]]:
        assert [link["controller"] for link in entry["links"]] == ["Claude Code", "Codex"] == \
            [who["name"] for who in skills.controllers()], entry["name"]
        assert all(list(link) == ["controller", "state", "why"] for link in entry["links"])
    assert links_of(shipped["routemark"]) == {"Claude Code": ("linked", None), "Codex": ("linked", None)}
    assert links_of(own["routemark-harness-custom"]) == {"Claude Code": ("linked", None), "Codex": ("linked", None)}
    assert links_of(own["release-notes"]) == {"Claude Code": ("not linked", None), "Codex": ("not linked", None)}
    harness = links_of(shipped["routemark-harness"])
    assert harness["Claude Code"] == ("linked", None)
    state_there, why = harness["Codex"]
    (left_alone,) = [entry for entry in skills.plan()["left_alone"]]
    assert state_there == "left alone" and why == left_alone["why"], "the reason `skills.plan()` gives"
    assert "is a directory, not a link Routemark made" in why


def test_a_skill_made_here_with_a_shipped_skills_exact_name_says_why_it_is_not_linked(here):
    everything_on_it(here)
    told = console.the_skills()
    shadowed = by_name(told["own"]["skills"])["routemark-setup"]
    (planned,) = skills.plan()["shadowed"]
    assert shadowed["not_linked_because"] == planned["why"], "`skills.plan()`'s own sentence"
    assert "routemark-setup-custom" in shadowed["not_linked_because"]
    assert shadowed["links"] == [] and shadowed["adds_to"] is None
    assert shadowed["description"] == "A copy of the shipped setup skill, changed by hand."
    assert shadowed["check"] == {"checked": 1, "failures": []}, "it can be checked, so it is"
    others = [entry for entry in told["own"]["skills"] if entry["name"] != "routemark-setup"]
    assert others and all(entry["not_linked_because"] is None for entry in others)
    assert links_of(by_name(told["shipped"]["skills"])["routemark-setup"])["Claude Code"] == ("linked", None)


def test_each_controller_has_its_folder_and_how_many_of_the_skills_listed_stand_each_way_there(here):
    everything_on_it(here)
    told = console.the_skills()
    assert told["controllers"] == [
        # four shipped, and two made here before the install; two made after it; the shadowed one has no link
        {"name": "Claude Code", "dir": str(here / ".claude" / skills.SKILLS),
         "linked": 6, "not_linked": 2, "left_alone": 0},
        {"name": "Codex", "dir": str(here / ".codex" / skills.SKILLS),
         "linked": 5, "not_linked": 2, "left_alone": 1},
    ]
    every = told["shipped"]["skills"] + told["own"]["skills"]
    for who in told["controllers"]:
        states = [link["state"] for entry in every for link in entry["links"] if link["controller"] == who["name"]]
        assert (states.count("linked"), states.count("not linked"), states.count("left alone")) == \
            (who["linked"], who["not_linked"], who["left_alone"]), who["name"]
    assert [who["dir"] for who in told["controllers"]] == [who["dir"] for who in skills.plan()["controllers"]]


def test_the_plan_is_asked_once_for_each_request(here, monkeypatch):
    everything_on_it(here)
    asked = []
    plans = skills.plan
    monkeypatch.setattr(skills, "plan", lambda *given, **more: asked.append((given, more)) or plans(*given, **more))
    console.the_skills()
    assert asked == [((), {})]
    console.the_skills()
    assert len(asked) == 2, "nothing is kept from one request to the next"
    console.one_skill("own", "release-notes")
    assert len(asked) == 2, "one skill's text needs no plan"


# --- the list: what `routemark skills check` finds for a skill made here ------------------


def relative_to(where: Path, failures: list[dict]) -> list[dict]:
    return sorted(({**failure, "file": str(Path(failure["file"]).relative_to(where))} for failure in failures),
                  key=lambda failure: (failure["file"], failure["line"], failure["why"]))


def test_a_skill_made_heres_check_is_what_routemark_skills_check_finds_for_it(here):
    where = made_here("notes", {
        skills.SKILL_FILE: text_of("notes", body=A_BAD_COMMAND + "\n```\nroutemark discover\n```\n"),
        "more/also.md": "Never `routemark nothing-such --at-all`.\n\n```\nroutemark merge --waive-review x\n```\n",
        "not-read.toml": "routemark nothing-such\n"})
    found = skills.check(where)
    assert found["checked"] == 4 and len(found["failures"]) == 3, "the command line's own answer"
    check = by_name(console.the_skills()["own"]["skills"])["notes"]["check"]
    assert check["checked"] == found["checked"]
    assert sorted(check["failures"], key=lambda failure: (failure["file"], failure["line"], failure["why"])) == \
        relative_to(where, found["failures"])
    assert {failure["file"] for failure in check["failures"]} == {"SKILL.md", "more/also.md"}, \
        "each file named from the skill's own folder"
    assert check["failures"][0] == {"file": "SKILL.md", "line": 8, "text": "routemark delegate --tasks task.toml",
                                    "why": "--tasks is not an option of `routemark delegate`."}


def test_a_skill_whose_frontmatter_is_wrong_is_told_so_by_the_same_check(here):
    where = made_here("misnamed", {skills.SKILL_FILE: text_of("another-name")})
    check = by_name(console.the_skills()["own"]["skills"])["misnamed"]["check"]
    assert check["failures"] == relative_to(where, skills.check(where)["failures"])
    (failure,) = check["failures"]
    assert failure["file"] == "SKILL.md" and "'misnamed'" in failure["why"]


def test_check_texts_reads_nothing_and_finds_what_check_finds(here, monkeypatch):
    where = made_here("notes", {skills.SKILL_FILE: text_of("notes", body=A_BAD_COMMAND),
                                "more/also.md": "`routemark nothing-such`\n"})
    found = skills.check(where)
    texts = {"SKILL.md": (where / "SKILL.md").read_text(), "more/also.md": (where / "more" / "also.md").read_text()}
    tree = skills.the_command_line()

    def never(*given, **more):
        raise AssertionError(f"the checker opened a file: {given}")

    with monkeypatch.context() as patched:
        patched.setattr(io, "open", never)
        patched.setattr(builtins, "open", never)
        told = skills.check_texts("notes", texts, tree)
    assert told["checked"] == found["checked"] == 2
    assert sorted(told["failures"], key=lambda failure: (failure["file"], failure["line"], failure["why"])) == \
        relative_to(where, found["failures"])
    missing = skills.check_texts("notes", {"more/also.md": ""}, tree)["failures"]
    assert [failure["file"] for failure in missing] == ["SKILL.md"] and "there is none here" in missing[0]["why"]


def test_a_command_line_that_cannot_be_read_leaves_every_check_null_said_once(here, monkeypatch):
    made_here("one")
    made_here("two")

    def breaks():
        raise RuntimeError(f"the parser said {PLANTED}")

    monkeypatch.setattr(skills, "the_command_line", breaks)
    told = console.the_skills()
    assert [entry["check"] for entry in told["own"]["skills"]] == [None, None]
    (line,) = told["could_not_say"]
    assert "RuntimeError" in line and "routemark skills check" in line and PLANTED not in line
    assert [entry["description"] for entry in told["own"]["skills"]] == ["A skill, for a test."] * 2


# --- a name the page cannot ask for ----------------------------------------------------------


@pytest.mark.parametrize("name", ["my notes", ".hidden", "naïve", "n" * 81, "semi;colon"])
def test_a_skill_whose_folders_name_does_not_fit_is_listed_and_said_to_be_one_the_page_cannot_open(here, name):
    made_here(name, {skills.SKILL_FILE: text_of(name)})
    made_here("fits")
    told = console.the_skills()
    assert sorted(entry["name"] for entry in told["own"]["skills"]) == sorted([name, "fits"])
    (line,) = told["could_not_say"]
    assert name in line, "the one line is about the skill whose name does not fit"
    assert console.A_SKILL_NAME.fullmatch(name) is None and console.A_SKILL_NAME.fullmatch("fits")
    assert console.one_skill("own", "fits")["name"] == "fits"


def test_a_name_of_eighty_characters_fits(here):
    name = "n" * 80
    made_here(name)
    assert console.the_skills()["could_not_say"] == []
    assert console.one_skill("own", name)["name"] == name


@pytest.mark.parametrize("address", [
    ONE, ONE + "own", ONE + "own/", ONE + "elsewhere/notes", ONE + "OWN/notes", ONE + "/notes",
    ONE + "own/.hidden", ONE + "own/..", ONE + "own/.", ONE + "own/notes/SKILL.md", ONE + "own/a%2Fb",
    ONE + "own/na%C3%AFve", ONE + "own/" + "n" * 81, ONE + "own/semi;colon", ONE + "shipped/../own/notes",
    "/api/skill", "/api/skillsx", "/api/skills/own/notes"])
def test_an_address_that_names_no_skill_never_reaches_the_builder(serving, monkeypatch, address):
    handed = []
    monkeypatch.setattr(console, "one_skill", lambda where, name: handed.append((where, name)))
    status, headers, body = ask(serving, address, cookie=let_in(serving))
    assert (status, headers["Content-Type"], body) == NOT_FOUND
    assert handed == [], "something that is not a skill's name was handed to the builder"


def test_a_name_that_fits_reaches_the_builder_with_its_folder(serving, monkeypatch):
    handed = []
    monkeypatch.setattr(console, "one_skill",
                        lambda where, name: handed.append((where, name)) or {"where": where, "name": name})
    cookie = let_in(serving)
    for where in ("shipped", "own"):
        status, _, body = ask(serving, f"{ONE}{where}/routemark-fix_2.custom", cookie=cookie)
        assert status == 200 and json.loads(body) == {"where": where, "name": "routemark-fix_2.custom"}
    assert handed == [("shipped", "routemark-fix_2.custom"), ("own", "routemark-fix_2.custom")]


def test_only_a_skill_the_list_gives_in_that_folder_can_be_asked_for(here, page):
    install(here, {"routemark": text_of("routemark")})
    made_here("notes")
    written(skills.own_dir() / "not-a-skill", {"README.md": "no SKILL.md here\n"})
    written(skills.own_dir(), {"a-file": "not a folder\n"})
    with console.start() as running:
        cookie = let_in(running)
        assert ask(running, ONE + "own/notes", cookie=cookie)[0] == 200
        assert ask(running, ONE + "shipped/routemark", cookie=cookie)[0] == 200
        for address in ("own/routemark", "shipped/notes", "own/not-a-skill", "own/a-file", "own/nothing",
                        "own/NOTES", "shipped/Routemark"):
            status, headers, body = ask(running, ONE + address, cookie=cookie)
            assert (status, headers["Content-Type"], body) == NOT_FOUND, address


# --- one skill's text ---------------------------------------------------------------------------


def lines_of(document: dict, name: str = skills.SKILL_FILE) -> list[str]:
    (entry,) = [entry for entry in document["files"] if entry["name"] == name]
    return entry["lines"]


def test_a_files_text_is_its_lines_with_no_line_break_in_any_of_them(here):
    text = "one\r\ntwo\rthree\nfour\n\nsix has a tab:\there\nprintf 'a\\nb'  # a backslash and an n, as written\n"
    no_end = "first\nlast, with no line break after it"
    made_here("notes", {skills.SKILL_FILE: text, "no-end.md": no_end, "empty.md": "", "blank.md": "\n\n"})
    told = console.one_skill("own", "notes")
    assert lines_of(told) == ["one", "two", "three", "four", "", "six has a tab:    here",
                              "printf 'a\\nb'  # a backslash and an n, as written"]
    assert lines_of(told, "no-end.md") == ["first", "last, with no line break after it"]
    assert lines_of(told, "empty.md") == [] and lines_of(told, "blank.md") == ["", ""]
    for entry in told["files"]:
        assert not [line for line in entry["lines"] if "\n" in line or "\r" in line or "\t" in line], entry["name"]
    assert [(entry["name"], entry["bytes"], entry["cut"]) for entry in told["files"]] == [
        ("SKILL.md", len(text.encode()), False), ("blank.md", 2, False), ("empty.md", 0, False),
        ("no-end.md", len(no_end), False)]
    assert told["could_not_say"] == []
    served = json.loads(console.out(told))
    assert lines_of(served) == lines_of(told), "nothing in a line for the door to rewrite: sent as written"


def test_a_shipped_skill_is_read_the_same_way_its_other_files_too(here):
    install(here, {"routemark-harness": {skills.SKILL_FILE: text_of("routemark-harness"),
                                         "REPORT.md": "# What a real run showed\n\nIt worked.\n",
                                         "examples/task.toml": "[task]\n"}})
    told = console.one_skill("shipped", "routemark-harness")
    assert (told["where"], told["name"]) == ("shipped", "routemark-harness")
    assert [entry["name"] for entry in told["files"]] == ["SKILL.md", "REPORT.md", "examples/task.toml"]
    assert lines_of(told, "REPORT.md") == ["# What a real run showed", "", "It worked."]
    assert lines_of(told)[:4] == ["---", "name: routemark-harness", "description: A skill, for a test.", "---"]


def test_at_most_512_kb_of_a_file_is_sent_and_the_lines_stop_at_a_whole_line(here):
    cap = skills.FILE_CAP
    assert cap == 512 * 1024
    line = "0123456789abcde\n"                       # sixteen bytes
    exactly = line * (cap // 16)                     # the cap to the byte: not cut
    longer = line * (cap // 16 - 1) + "a line the cap falls inside of\n" + line * 3
    one_line = "x" * (cap + 10)
    made_here("long", {skills.SKILL_FILE: text_of("long"), "exactly.md": exactly, "longer.md": longer,
                       "one-line.md": one_line})
    told = console.one_skill("own", "long")
    files = by_name(told["files"])
    assert (files["exactly.md"]["bytes"], files["exactly.md"]["cut"]) == (cap, False)
    assert len(files["exactly.md"]["lines"]) == cap // 16
    assert (files["longer.md"]["bytes"], files["longer.md"]["cut"]) == (len(longer), True), "the file's own size"
    assert files["longer.md"]["lines"] == [line.rstrip("\n")] * (cap // 16 - 1), "no part of a line"
    assert (files["one-line.md"]["bytes"], files["one-line.md"]["cut"], files["one-line.md"]["lines"]) == \
        (cap + 10, True, []), "no whole line was within the cap"


def test_a_cut_never_lands_inside_a_character(here):
    cap = skills.FILE_CAP
    first = "é" * (cap // 2 - 1)                    # two bytes each: with its line break, one byte short of the cap
    made_here("accents", {skills.SKILL_FILE: text_of("accents"), "wide.md": first + "\n" + "é" * 40 + "\n"})
    told = console.one_skill("own", "accents")
    wide = by_name(told["files"])["wide.md"]
    assert wide["cut"] is True and wide["lines"] == [first], "the cap fell inside a character of the second line"
    assert told["could_not_say"] == [], "what was kept is whole lines, so it is still text"


def test_at_most_2_mb_of_one_skill_is_sent_and_the_files_after_that_are_named_and_not_read(here, monkeypatch):
    assert skills.SKILL_CAP == 2 * 1024 * 1024
    big = "0123456789abcde\n" * (500 * 1024 // 16)   # 500 KB each
    files = {skills.SKILL_FILE: text_of("heavy")}
    files.update({f"part-{number}.md": big for number in range(6)})
    where = made_here("heavy", files)
    read = []
    reads = skills._read_under
    monkeypatch.setattr(skills, "_read_under", lambda skill, name, cap: read.append(name) or reads(skill, name, cap))
    told = console.one_skill("own", "heavy")
    assert [entry["name"] for entry in told["files"]] == ["SKILL.md", "part-0.md", "part-1.md", "part-2.md",
                                                           "part-3.md"]
    assert sum(entry["bytes"] for entry in told["files"]) <= skills.SKILL_CAP
    assert len(told["could_not_say"]) == 2
    assert said_about(told, "part-4.md", "2 MB") and said_about(told, "part-5.md", "2 MB")
    assert read == ["SKILL.md", "part-0.md", "part-1.md", "part-2.md", "part-3.md"], \
        "a file past the cap was read all the same"
    listed = by_name(console.the_skills()["own"]["skills"])["heavy"]
    assert len(listed["files"]) == 7 and listed["check"] is None, "the list names them all; not all were checked"
    assert where.is_dir()


def test_a_file_that_is_not_utf8_text_is_named_and_left_out(here):
    made_here("mixed", {skills.SKILL_FILE: text_of("mixed"), "picture.png": b"\x89PNG\r\n\x1a\n\xff\xfe\x00",
                        "latin.md": "caf\xe9\n".encode("latin-1"), "notes.md": "café\n"})
    told = console.one_skill("own", "mixed")
    assert [entry["name"] for entry in told["files"]] == ["SKILL.md", "notes.md"]
    assert lines_of(told, "notes.md") == ["café"]
    assert len(told["could_not_say"]) == 2
    assert said_about(told, "picture.png", "UTF-8") and said_about(told, "latin.md", "UTF-8")
    listed = by_name(console.the_skills()["own"]["skills"])["mixed"]
    assert [entry["name"] for entry in listed["files"]] == ["SKILL.md", "latin.md", "notes.md", "picture.png"], \
        "the list names every file; the text leaves out what is not text"


def test_a_skill_file_that_is_not_text_has_no_description_and_no_check_and_both_are_said(here):
    made_here("unreadable", {skills.SKILL_FILE: b"---\nname: unreadable\ndescription: caf\xe9\n---\n"})
    told = console.the_skills()
    (entry,) = told["own"]["skills"]
    assert entry["description"] is None and entry["check"] is None
    assert said_about(told, "unreadable", "SKILL.md") and said_about(told, "unreadable", "routemark skills check")


# --- reading: never through a link ------------------------------------------------------------


def outside(here) -> Path:
    """A folder outside the skills folder, holding what a link could lead to."""
    return written(here / "outside", {
        "secret.md": f"{ELSEWHERE}\n\nRun `routemark nothing-such`.\n",
        "folder/inside.md": f"{ELSEWHERE}\n",
        "a-skill/SKILL.md": text_of("a-skill", ELSEWHERE),
        "a-skill/more.md": f"{ELSEWHERE}\n"})


def both_documents(where: str, name: str) -> tuple[dict, dict | None]:
    return console.the_skills(), console.one_skill(where, name)


def test_a_link_to_a_file_inside_a_skill_is_not_followed_and_is_named(here):
    away = outside(here)
    where = made_here("notes", {skills.SKILL_FILE: text_of("notes"), "sub/real.md": "really here\n"})
    (where / "linked.md").symlink_to(away / "secret.md")
    (where / "sub" / "also-linked.md").symlink_to(away / "secret.md")
    listed, one = both_documents("own", "notes")
    assert ELSEWHERE not in json.dumps(listed) + json.dumps(one), "what a link leads to was read"
    (entry,) = listed["own"]["skills"]
    assert [file["name"] for file in entry["files"]] == ["SKILL.md", "sub/real.md"]
    assert [file["name"] for file in one["files"]] == ["SKILL.md", "sub/real.md"]
    for document in (listed, one):
        assert said_about(document, "linked.md", "notes", "link"), "named, by its name from the skill's folder"
        assert said_about(document, "sub/also-linked.md", "notes", "link")
        assert not [line for line in document["could_not_say"] if str(away) in line], "where a link leads is not said"


def test_a_link_to_a_folder_inside_a_skill_is_not_followed_and_is_named(here):
    away = outside(here)
    where = made_here("notes")
    (where / "borrowed").symlink_to(away / "folder", target_is_directory=True)
    listed, one = both_documents("own", "notes")
    assert ELSEWHERE not in json.dumps(listed) + json.dumps(one)
    assert [file["name"] for file in one["files"]] == ["SKILL.md"]
    assert said_about(listed, "borrowed", "notes", "link") and said_about(one, "borrowed", "notes", "link")


def test_a_skill_folder_that_is_itself_a_link_is_not_listed_and_is_named(here):
    away = outside(here)
    made_here("real")
    (skills.own_dir() / "borrowed").symlink_to(away / "a-skill", target_is_directory=True)
    listed, one = both_documents("own", "borrowed")
    assert one is None, "a link standing where a skill would be was opened"
    assert [entry["name"] for entry in listed["own"]["skills"]] == ["real"]
    assert ELSEWHERE not in json.dumps(listed)
    (line,) = said_about(listed, "borrowed", "link")
    assert "skills made on this machine" in line and str(away) not in line


def test_a_skill_file_that_is_a_link_is_not_read_and_the_folder_is_not_listed(here):
    away = outside(here)
    made_here("real")
    folder = written(skills.own_dir() / "half", {"notes.md": "here\n"})
    (folder / skills.SKILL_FILE).symlink_to(away / "a-skill" / "SKILL.md")
    listed, one = both_documents("own", "half")
    assert one is None
    assert [entry["name"] for entry in listed["own"]["skills"]] == ["real"]
    assert ELSEWHERE not in json.dumps(listed)
    assert said_about(listed, "half/SKILL.md", "link")


def test_a_link_standing_where_the_shipped_folder_would_be_is_not_followed(here):
    """Routemark's own copy is never a link (`skills install` refuses one), so one standing there is not
    followed. The made-here folder is another matter, below: where it is kept is the user's to arrange."""
    away = written(here / "away", {"borrowed/SKILL.md": text_of("borrowed", ELSEWHERE)})
    state.open_home()
    skills.skills_dir().mkdir()
    skills.shipped_dir().symlink_to(away, target_is_directory=True)
    listed, one = both_documents("shipped", "borrowed")
    assert one is None
    assert listed["shipped"]["copied"] is False and listed["shipped"]["skills"] == [] == listed["own"]["skills"]
    assert ELSEWHERE not in json.dumps(listed)
    (line,) = listed["could_not_say"]
    assert "link" in line and "does not follow" in line and str(away) not in line


def test_a_link_standing_where_the_skills_folder_would_be_is_not_followed(here):
    away = written(here / "away", {"own/borrowed/SKILL.md": text_of("borrowed", ELSEWHERE),
                                   "shipped/lent/SKILL.md": text_of("lent", ELSEWHERE)})
    state.open_home()
    skills.skills_dir().symlink_to(away, target_is_directory=True)
    listed = console.the_skills()
    assert console.one_skill("own", "borrowed") is None and console.one_skill("shipped", "lent") is None
    assert listed["shipped"]["copied"] is False and listed["shipped"]["skills"] == [] == listed["own"]["skills"]
    assert listed["shipped"]["taken_from"] is None
    assert ELSEWHERE not in json.dumps(listed)
    assert len(listed["could_not_say"]) == 2 and all("link" in line for line in listed["could_not_say"])
    assert not [line for line in listed["could_not_say"] if str(away) in line]


# --- the made-here folder kept as a link: that one link is followed, and nothing below it ---------
#
# The founder's decision, 2026-10-07: "Follow that one link, the folder's own location, and nothing
# below it. A link inside a skill is still never followed." A user keeps the made-here folder
# somewhere else, in a dotfiles repository say, and leaves a link in its place. `routemark skills
# install` follows it, so those skills ARE in the user's Controllers; the page shows them too.


def kept_elsewhere(here, files: dict) -> Path:
    """The made-here folder kept somewhere else, with a link left in its place in Routemark's home."""
    away = written(here / "dotfiles" / "routemark-skills", files)
    away.mkdir(parents=True, exist_ok=True)
    state.open_home()
    skills.skills_dir().mkdir(exist_ok=True)
    skills.own_dir().symlink_to(away, target_is_directory=True)
    return away


def test_the_made_here_folder_kept_as_a_link_is_followed_and_its_skills_are_shown(here):
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    text = text_of("notes", f"{WITNESS} Kept in a dotfiles repository.", A_BAD_COMMAND)
    away = kept_elsewhere(here, {"notes/SKILL.md": text, "notes/more/detail.md": f"{WITNESS} in a folder.\n",
                                 "release-notes/SKILL.md": text_of("release-notes")})
    listed, one = both_documents("own", "notes")
    assert listed["could_not_say"] == [] == one["could_not_say"], "a link that is followed needs nothing said"
    own = by_name(listed["own"]["skills"])
    assert list(own) == ["notes", "release-notes"]
    entry = own["notes"]
    assert entry["description"] == f"{WITNESS} Kept in a dotfiles repository."
    assert entry["files"] == [{"name": "SKILL.md", "bytes": len(text)},
                              {"name": "more/detail.md", "bytes": len(f"{WITNESS} in a folder.\n")}]
    assert entry["changed"] == console._when(max((away / "notes" / name).stat().st_mtime
                                                 for name in ("SKILL.md", "more/detail.md")))
    found = skills.check(away / "notes")
    assert entry["check"] == {"checked": found["checked"], "failures": relative_to(away / "notes", found["failures"])}
    assert [failure["text"] for failure in entry["check"]["failures"]] == ["routemark delegate --tasks task.toml"]
    assert own["release-notes"]["check"] == {"checked": 1, "failures": []}

    assert one["where"] == "own" and one["name"] == "notes"
    assert lines_of(one) == text.rstrip("\n").split("\n"), "its text, in full"
    assert lines_of(one, "more/detail.md") == [f"{WITNESS} in a folder."]

    # How it stands in each Controller is `skills.plan()`'s own answer, before the links are made and after.
    planned = skills.plan()
    assert {(entry["controller"], entry["name"]) for entry in planned["to_link"]} == {
        (who, name) for who in ("Claude Code", "Codex") for name in ("notes", "release-notes")}
    assert links_of(entry) == {"Claude Code": ("not linked", None), "Codex": ("not linked", None)}
    install(here, {"routemark": text_of("routemark")})
    planned = skills.plan()
    assert planned["to_link"] == [] and {(entry["controller"], entry["where"], entry["name"])
                                         for entry in planned["already"] if entry["where"] == "own"} == {
        (who, "own", name) for who in ("Claude Code", "Codex") for name in ("notes", "release-notes")}
    listed = console.the_skills()
    for name in ("notes", "release-notes"):
        assert links_of(by_name(listed["own"]["skills"])[name]) == {
            "Claude Code": ("linked", None), "Codex": ("linked", None)}, name
    assert [(who["name"], who["linked"], who["not_linked"]) for who in listed["controllers"]] == [
        ("Claude Code", 3, 0), ("Codex", 3, 0)], "the shipped one and the two kept elsewhere"
    assert listed["could_not_say"] == []


def test_a_link_inside_the_made_here_folder_kept_as_a_link_is_still_not_followed_and_is_named(here):
    """That one link, and nothing below it: a skill's folder, its SKILL.md, and a file and a folder inside
    a skill are each opened as themselves there too, and a link standing where one would be is said."""
    lent = outside(here)
    away = kept_elsewhere(here, {"notes/SKILL.md": text_of("notes"), "notes/sub/real.md": "really here\n",
                                 "half/notes.md": "here\n"})
    (away / "borrowed").symlink_to(lent / "a-skill", target_is_directory=True)        # a skill's folder
    (away / "half" / skills.SKILL_FILE).symlink_to(lent / "a-skill" / "SKILL.md")     # a skill's SKILL.md
    (away / "notes" / "linked.md").symlink_to(lent / "secret.md")                     # a file in a skill
    (away / "notes" / "sub" / "also-linked.md").symlink_to(lent / "secret.md")
    (away / "notes" / "a-folder").symlink_to(lent / "folder", target_is_directory=True)  # a folder in a skill
    listed, one = both_documents("own", "notes")
    assert console.one_skill("own", "borrowed") is None, "a link standing where a skill would be was opened"
    assert console.one_skill("own", "half") is None, "a SKILL.md that is a link made a skill"
    assert ELSEWHERE not in json.dumps(listed) + json.dumps(one), "what a link leads to was read"
    (entry,) = listed["own"]["skills"]
    assert entry["name"] == "notes" and [file["name"] for file in entry["files"]] == ["SKILL.md", "sub/real.md"]
    assert [file["name"] for file in one["files"]] == ["SKILL.md", "sub/real.md"]
    assert entry["check"] is None and said_about(listed, "notes", "routemark skills check"), \
        "a skill that holds a link is not checked, there as here"
    assert said_about(listed, "`borrowed`", "link") and said_about(listed, "`half/SKILL.md`", "link")
    for document in (listed, one):
        for name in ("`linked.md`", "`sub/also-linked.md`", "`a-folder`"):
            assert said_about(document, name, "notes", "does not follow a link"), name
        assert not [line for line in document["could_not_say"] if str(lent) in line or str(away) in line], \
            "where a link leads is not said"


@pytest.mark.parametrize("leads_to", ["a file", "nothing", "itself", "a link to nothing"])
def test_the_made_here_folder_as_a_link_that_leads_to_no_folder_is_said_and_nothing_raises(here, leads_to):
    install(here, {"routemark": text_of("routemark")})
    own = skills.own_dir()
    own.rmdir()  # the install made it, empty: this user keeps it elsewhere
    away = written(here / "away", {"a-file": f"{ELSEWHERE}\n"})
    if leads_to == "a file":
        own.symlink_to(away / "a-file")
    elif leads_to == "nothing":
        own.symlink_to(away / "never-made", target_is_directory=True)
    elif leads_to == "itself":
        own.symlink_to(own)
    else:
        (away / "again").symlink_to(away / "never-made")
        own.symlink_to(away / "again")
    listed, one = both_documents("own", "notes")
    assert one is None
    assert listed["own"] == {"skills": []}
    assert [entry["name"] for entry in listed["shipped"]["skills"]] == ["routemark"], "the other folder stands"
    assert ELSEWHERE not in json.dumps(listed)
    (line,) = listed["could_not_say"]
    assert "made on this machine" in line and "is a link" in line and "folder" in line
    assert "does not follow" not in line, "this is the one link Routemark does follow: it led to no folder"
    assert str(away) not in line, "where a link leads is not said"


def test_a_file_standing_where_the_made_here_folder_would_be_is_said_as_it_was(here):
    state.open_home()
    skills.skills_dir().mkdir()
    skills.own_dir().write_text(f"{ELSEWHERE}\n")
    listed, one = both_documents("own", "notes")
    assert one is None and listed["own"] == {"skills": []} and ELSEWHERE not in json.dumps(listed)
    (line,) = listed["could_not_say"]
    assert "made on this machine" in line and "is not a folder" in line and "link" not in line


def test_nothing_is_written_to_the_made_here_folders_link_or_to_where_it_leads(here, page):
    a_controller(here, ".claude")
    away = kept_elsewhere(here, {"notes/SKILL.md": text_of("notes"), "notes/more.md": "more\n"})
    (away / "notes" / "linked.md").symlink_to(here / "nowhere.md")
    link = skills.own_dir()
    kept = [state.home(), away, here / ".claude"]
    before = [snapshot(root) for root in kept]
    as_it_was = (os.readlink(link), link.lstat().st_mode, link.lstat().st_mtime_ns)
    names = sorted(path.name for path in here.iterdir())
    modes = {str(path): stat.S_IMODE(path.lstat().st_mode) for path in away.rglob("*")}
    with console.start() as running:
        cookie = let_in(running)
        for _ in range(2):
            served = json.loads(ask(running, LIST, cookie=cookie)[2])
            assert [entry["name"] for entry in served["own"]["skills"]] == ["notes"], "the link was followed"
            assert ask(running, ONE + "own/notes", cookie=cookie)[0] == 200
            assert ask(running, ONE + "own/nothing-of-that-name", cookie=cookie)[0] == 404
    assert [snapshot(root) for root in kept] == before, "asking about the skills wrote something"
    assert (os.readlink(link), link.lstat().st_mode, link.lstat().st_mtime_ns) == as_it_was, "the link itself"
    assert sorted(path.name for path in here.iterdir()) == names, "something new is in the user's home"
    assert {str(path): stat.S_IMODE(path.lstat().st_mode) for path in away.rglob("*")} == modes


def test_a_skill_that_holds_a_link_is_not_checked_and_that_is_said(here):
    """`routemark skills check` reads every `.md` under a folder through whatever links are there. The
    console's document does not: what the link leads to holds a command the command line does not
    have, the command's own check finds it, and the console says it did not check rather than "nothing
    is wrong"."""
    away = outside(here)
    where = made_here("notes")
    (where / "linked.md").symlink_to(away / "secret.md")
    assert [failure["text"] for failure in skills.check(where)["failures"]] == ["routemark nothing-such"], \
        "the command's own check reads through the link, so this could tell the two apart"
    told = console.the_skills()
    (entry,) = told["own"]["skills"]
    assert entry["check"] is None
    assert said_about(told, "notes", "routemark skills check")
    assert ELSEWHERE not in json.dumps(told) and "nothing-such" not in json.dumps(told)


def test_something_that_is_neither_a_file_nor_a_folder_is_never_opened(here):
    where = made_here("notes")
    os.mkfifo(where / "a-pipe.md")  # opening one to read would wait for a writer that never comes
    listed, one = both_documents("own", "notes")
    assert [file["name"] for file in one["files"]] == ["SKILL.md"]
    assert said_about(listed, "a-pipe.md", "notes") and said_about(one, "a-pipe.md", "notes")
    assert listed["own"]["skills"][0]["check"] is None


def test_a_file_swapped_for_a_link_after_it_was_listed_is_not_read(here, monkeypatch):
    """The listing looks; the open decides. Between the two a file is swapped for a link, and for a pipe."""
    away = outside(here)
    where = made_here("notes", {skills.SKILL_FILE: text_of("notes"), "swapped.md": "as it was listed\n",
                                "sub/deep.md": "as it was listed\n", "piped.md": "as it was listed\n"})
    reads = skills._read_under

    def swapped_first(skill, name, cap):
        if name == "swapped.md":
            (where / name).unlink()
            (where / name).symlink_to(away / "secret.md")
        if name == "sub/deep.md":
            (where / "sub" / "deep.md").unlink()
            (where / "sub").rmdir()
            (where / "sub").symlink_to(away / "folder", target_is_directory=True)
            (away / "folder" / "deep.md").write_text(f"{ELSEWHERE}\n")
        if name == "piped.md":
            (where / name).unlink()
            os.mkfifo(where / name)
        return reads(skill, name, cap)

    monkeypatch.setattr(skills, "_read_under", swapped_first)
    told = console.one_skill("own", "notes")
    assert [entry["name"] for entry in told["files"]] == ["SKILL.md"]
    assert ELSEWHERE not in json.dumps(told)
    assert len(told["could_not_say"]) == 3
    for name in ("swapped.md", "sub/deep.md", "piped.md"):
        assert said_about(told, name, "notes"), name


def test_folders_too_deep_and_too_many_names_are_not_looked_into_and_are_said(here, monkeypatch):
    deep = "/".join(f"d{level}" for level in range(skills.DEEPEST + 2))
    made_here("deep", {skills.SKILL_FILE: text_of("deep"), f"{deep}/bottom.md": "too far down\n",
                       "d0/near.md": "near\n"})
    told = console.one_skill("own", "deep")
    assert [entry["name"] for entry in told["files"]] == ["SKILL.md", "d0/near.md"]
    at_the_limit = "/".join(f"d{level}" for level in range(skills.DEEPEST + 1))
    (line,) = told["could_not_say"]
    assert at_the_limit in line and "deep" in line

    monkeypatch.setattr(skills, "LOOKED_AT", 5)
    files = {skills.SKILL_FILE: text_of("wide")}
    files.update({f"{number}.txt": "n" for number in range(9)})
    made_here("wide", files)
    listed = console.the_skills()
    entry = by_name(listed["own"]["skills"])["wide"]
    assert [file["name"] for file in entry["files"]] == ["SKILL.md", "0.txt", "1.txt", "2.txt", "3.txt"]
    assert entry["check"] is None and entry["description"] == "A skill, for a test."
    assert said_about(listed, "wide", "more than 5 names")


def test_hidden_names_are_passed_over_and_said_once_for_the_skill_counted(here, monkeypatch):
    """A skill kept in git, or opened once in Finder, or with a tool's folder beside its text: a name that
    begins with a dot, and a folder named node_modules or __pycache__, is not listed, walked into or
    read, at any depth. What was passed over is one line for the skill, with how many, and the check
    reads what is listed."""
    hidden_text = f"{WITNESS}\n\nRun `routemark nothing-such`.\n"
    made_here("kept", {
        skills.SKILL_FILE: text_of("kept"), "REFERENCE.md": "# Reference\n", "examples/one.md": "# One\n",
        ".DS_Store": b"\x00\x01", ".git/HEAD": "ref: refs/heads/main\n", ".git/hooks/pre-commit.sample": "#!/bin/sh\n",
        ".venv/lib/README.md": hidden_text, "node_modules/left-pad/README.md": hidden_text,
        "__pycache__/x.cpython-313.pyc": b"\x00", "examples/.notes.md": hidden_text,
        "examples/__pycache__/y.pyc": b"\x00",
        "tools/node_modules": "a FILE of that name is a file like any other\n"})
    made_here("opened-once", {skills.SKILL_FILE: text_of("opened-once"), ".DS_Store": b"\x00\x01"})
    opened, looked = [], []
    opens, stats = os.open, os.stat

    def noted_open(path, flags, mode=0o777, *, dir_fd=None):
        opened.append((os.fspath(path), bool(flags & os.O_DIRECTORY)))
        return opens(path, flags, mode, dir_fd=dir_fd)

    def noted_stat(path, *, dir_fd=None, follow_symlinks=True):
        if not isinstance(path, int):
            looked.append(os.fspath(path))
        return stats(path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)

    with monkeypatch.context() as patched:
        patched.setattr(os, "open", noted_open)
        patched.setattr(os, "stat", noted_stat)
        listed, one = both_documents("own", "kept")
    assert ("tools", True) in opened and ("node_modules", False) in opened, "this would see a folder opened"
    listed_here = ["SKILL.md", "REFERENCE.md", "examples/one.md", "tools/node_modules"]
    entry = by_name(listed["own"]["skills"])["kept"]
    assert [file["name"] for file in entry["files"]] == listed_here
    assert [file["name"] for file in one["files"]] == listed_here
    assert WITNESS not in json.dumps(listed) + json.dumps(one), "a hidden file was read"
    for document in (listed, one):
        (line,) = said_about(document, "kept")
        assert "7 hidden names in it were not listed" in line, "five at the top, two under examples: said once"
        assert not [name for name in (".git", ".venv", ".DS_Store", ".notes.md", "left-pad") if name in line]
    assert entry["check"] == {"checked": 1, "failures": []}, "the check reads what is listed, and is given"
    (line,) = said_about(listed, "opened-once")
    assert "1 hidden name in it was not listed" in line
    assert by_name(listed["own"]["skills"])["opened-once"]["check"] == {"checked": 1, "failures": []}
    assert not [name for name, as_a_folder in opened
                if name.startswith(".") or (as_a_folder and name in ("node_modules", "__pycache__"))], \
        "a hidden name was opened"
    assert not [name for name in looked if name.startswith(".")], "a name that begins with a dot was looked at"


@pytest.mark.parametrize("kept_as", ["a folder", "a link"])
def test_everything_below_the_home_is_opened_from_an_open_folder_and_never_through_a_link(here, monkeypatch, kept_as):
    """The mechanism itself, watched: one folder is opened by its path, the skills folder in the home,
    as the directory itself. Everything else is opened by one name, relative to a folder already open;
    nothing is looked at by a path that could be walked a second time; and no file under the skills
    folder is opened any other way. ONE of those opens may follow a link, and it is the made-here
    folder's own, whether that folder is kept as a folder or as a link to one: every other open, of
    everything below it, follows none."""
    files = {skills.SKILL_FILE: text_of("notes"), "sub/deeper/file.md": "here\n", "top.md": "top\n"}
    if kept_as == "a link":
        away = kept_elsewhere(here, {f"notes/{name}": text for name, text in files.items()})
    else:
        away = made_here("notes", files).parent
    root = str(skills.skills_dir())
    opened, looked = [], []
    opens, stats = os.open, os.stat

    def noted_open(path, flags, mode=0o777, *, dir_fd=None):
        opened.append((os.fspath(path), flags, dir_fd))
        return opens(path, flags, mode, dir_fd=dir_fd)

    def noted_stat(path, *, dir_fd=None, follow_symlinks=True):
        if not isinstance(path, int):
            looked.append((os.fspath(path), dir_fd, follow_symlinks))
        return stats(path, dir_fd=dir_fd, follow_symlinks=follow_symlinks)

    def never(file, *given, **more):
        if isinstance(file, (str, os.PathLike)) and str(os.fspath(file)).startswith((root, str(away))):
            raise AssertionError(f"{file} was opened by its path")
        return io_open(file, *given, **more)

    io_open = io.open
    with monkeypatch.context() as patched:
        patched.setattr(os, "open", noted_open)
        patched.setattr(os, "stat", noted_stat)
        patched.setattr(io, "open", never)
        patched.setattr(builtins, "open", never)
        told = console.one_skill("own", "notes")

    assert [entry["name"] for entry in told["files"]] == ["SKILL.md", "sub/deeper/file.md", "top.md"]
    by_path = [entry for entry in opened if entry[2] is None]
    assert [(path, flags) for path, flags, _ in by_path] == [(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)]
    relative = [entry for entry in opened if entry[2] is not None]
    assert len(relative) >= 8, "the folder, the skill, and each step to each file"
    for path, flags, _ in relative:
        assert "/" not in path and path not in ("", ".", ".."), f"{path!r} is more than one name"
    assert relative[0][:2] == ("own", os.O_RDONLY | os.O_DIRECTORY), \
        "the made-here folder: one open, of one name, as a directory, that may follow the link it is kept as"
    for path, flags, _ in relative[1:]:
        assert flags & os.O_NOFOLLOW, f"{path!r} was opened in a way that follows a link"
    under = [entry for entry in looked if entry[1] is not None or entry[0].startswith((root, str(away)))]
    assert under, "nothing under the skills folder was looked at"
    for path, dir_fd, follows in under:
        assert dir_fd is not None and "/" not in path and follows is False, \
            f"{path!r} was looked at by a path, or through a link"


def open_descriptors() -> int:
    return len(os.listdir("/dev/fd"))


def test_no_folder_or_file_is_left_open(here):
    everything_on_it(here)
    away = outside(here)
    where = made_here("troubled", {skills.SKILL_FILE: text_of("troubled"), "a/b/c.md": "c\n",
                                   "not-text.bin": b"\xff\xfe"})
    (where / "linked.md").symlink_to(away / "secret.md")
    (skills.own_dir() / "borrowed").symlink_to(away / "a-skill", target_is_directory=True)
    console.the_skills()  # whatever a first call opens and keeps, as an import does, is not counted
    before = open_descriptors()
    for _ in range(3):
        assert console.the_skills()["could_not_say"]
        assert console.one_skill("own", "troubled")["could_not_say"]
        assert console.one_skill("own", "borrowed") is None and console.one_skill("own", "nothing") is None
        assert console.one_skill("shipped", "routemark")["files"]
    assert open_descriptors() == before, "a descriptor was left open"


def test_no_folder_is_left_open_when_the_made_here_folder_is_kept_as_a_link(here):
    away = kept_elsewhere(here, {"notes/SKILL.md": text_of("notes"), "notes/a/b.md": "b\n"})
    console.the_skills()  # as above: what a first call opens and keeps is not counted
    before = open_descriptors()
    for _ in range(3):
        assert [entry["name"] for entry in console.the_skills()["own"]["skills"]] == ["notes"]
        assert console.one_skill("own", "notes")["files"] and console.one_skill("own", "nothing") is None
    assert open_descriptors() == before, "a descriptor was left open behind a link that was followed"
    skills.own_dir().unlink()
    skills.own_dir().symlink_to(away / "notes" / "SKILL.md")
    for _ in range(3):
        assert console.the_skills()["could_not_say"] and console.one_skill("own", "notes") is None
    assert open_descriptors() == before, "a descriptor was left open behind a link that leads to no folder"


# --- a part that fails never takes the rest down --------------------------------------------------


def test_a_plan_that_cannot_be_made_leaves_the_links_unsaid_and_the_rest_stands(here, monkeypatch):
    everything_on_it(here)

    def breaks():
        raise PermissionError(f"a Controller's folder at {PLANTED} could not be looked into")

    monkeypatch.setattr(skills, "plan", breaks)
    told = console.the_skills()
    assert told["controllers"] == []
    every = told["shipped"]["skills"] + told["own"]["skills"]
    assert len(every) == 9 and all(entry["links"] == [] for entry in every)
    assert all(entry["not_linked_because"] is None for entry in told["own"]["skills"])
    (line,) = said_about(told, "PermissionError")
    assert "linked" in line and PLANTED not in json.dumps(told) and "could not be looked into" not in line
    assert by_name(told["shipped"]["skills"])["routemark"]["description"] == \
        "Use whenever work might go to a delegate."
    assert by_name(told["shipped"]["skills"])["routemark-harness"]["additions"] == ["routemark-harness-custom"]


def test_one_folder_that_cannot_be_read_is_empty_and_said_and_the_other_stands(here, monkeypatch):
    install(here, {"routemark": text_of("routemark")})
    made_here("notes")
    reads = skills.read_narrowly

    def breaks_for_own(where, *given, **more):
        if where == skills.OWN:
            raise OSError(f"the folder said {PLANTED}")
        return reads(where, *given, **more)

    monkeypatch.setattr(skills, "read_narrowly", breaks_for_own)
    told = console.the_skills()
    assert told["own"] == {"skills": []}
    assert [entry["name"] for entry in told["shipped"]["skills"]] == ["routemark"]
    assert told["shipped"]["copied"] is True and told["shipped"]["taken_from"] == VERSION
    (line,) = told["could_not_say"]
    assert "OSError" in line and "made on this machine" in line and PLANTED not in line


def test_one_skills_text_that_cannot_be_built_is_a_plain_refusal_that_names_nothing(serving, monkeypatch):
    def breaks(where, name):
        raise ValueError(f"a skill said {PLANTED}")

    monkeypatch.setattr(console, "one_skill", breaks)
    cookie = let_in(serving)
    status, headers, body = ask(serving, ONE + "own/notes", cookie=cookie)
    assert status == 500 and headers["Content-Type"] == "text/plain; charset=utf-8"
    assert PLANTED.encode() not in body and b"a skill said" not in body and b"ValueError" in body
    assert ask(serving, LIST, cookie=cookie)[0] == 200


# --- the one door out ----------------------------------------------------------------------------


def test_a_credential_in_a_skill_made_here_is_in_what_is_built_and_not_in_what_is_served(here, page):
    """A skill made here is text somebody else chose (SAFE-4). Both documents leave by the one door. A
    file's LINES are redacted before that, while its text is whole, so they hold no credential even as
    built; the description, the line the check quotes and a file's name are redacted at the door."""
    named = f"{PLANTED}.toml"
    where = made_here("notes", {
        skills.SKILL_FILE: text_of("notes", f"{WITNESS} Read with the key {PLANTED} in hand.",
                                   f"{WITNESS} the key is {PLANTED} here.\n\nRun `routemark nothing {PLANTED}`.\n"),
        "more.md": f"{WITNESS} and in another file: {PLANTED}\n", named: "[notes]\n"})
    on_disk = (where / skills.SKILL_FILE).read_text() + (where / "more.md").read_text()
    assert on_disk.count(PLANTED) == 4, "the files hold it, on every line that says it"
    built = console.one_skill("own", "notes")
    built_list, built_one = json.dumps(console.the_skills()), json.dumps(built)
    assert built_list.count(PLANTED) == 3, "the description, the command line the check quotes, a file's name"
    assert built_one.count(PLANTED) == 1 and named in [entry["name"] for entry in built["files"]], \
        "a file's name: the door was shown it"
    every_line = [line for entry in built["files"] for line in entry["lines"]]
    assert PLANTED not in json.dumps(every_line), "a file's lines are redacted before they are built in"
    assert sum(WITNESS in line for line in every_line) == 3 and credentials.REMOVED in json.dumps(every_line)
    with console.start() as running:
        cookie = let_in(running)
        served = {address: ask(running, address, cookie=cookie) for address in (LIST, ONE + "own/notes")}
    for address, (status, headers, body) in served.items():
        assert status == 200 and headers["Content-Type"] == "application/json; charset=utf-8", address
        assert PLANTED.encode() not in body, f"a credential in a skill made here reached {address}"
        assert WITNESS.encode() in body, f"{address} did not carry the skill's words, so nothing was looked at"
        assert credentials.REMOVED.encode() in body, address


A_KEY_BLOCK = ("-----BEGIN OPENSSH PRIVATE KEY-----\n"
               "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW\n"
               "QyNTUxOQAAACDSyntheticSyntheticSyntheticSyntheticSyntheticAAAAA1234567\n"
               "-----END OPENSSH PRIVATE KEY-----\n")


def test_a_key_block_in_a_skills_text_is_removed_though_the_text_is_sent_a_line_at_a_time(here, page):
    """The door reads one string at a time, and a file's text is sent as its lines: a key block's body is
    lines that say nothing on their own. So the body is taken out before the text is cut into lines,
    as the remover takes one out of a whole text, and what is sent is what `credentials.redact` leaves."""
    text = text_of("keyed", body=f"{WITNESS} before the key.\n\n{A_KEY_BLOCK}\n{WITNESS} after it: {PLANTED}\n")
    made_here("keyed", {skills.SKILL_FILE: text})
    body_lines = A_KEY_BLOCK.splitlines()[1:3]
    built = console.one_skill("own", "keyed")
    assert not [line for line in lines_of(built) if line in body_lines], "the body of a key block was built in"
    with console.start() as running:
        status, _, body = ask(running, ONE + "own/keyed", cookie=let_in(running))
    assert status == 200
    for line in body_lines:
        assert line.encode() not in body, "the body of a key block reached the page"
    served = json.loads(body)
    assert lines_of(served) == credentials.redact(text).rstrip("\n").split("\n"), \
        "exactly what the remover leaves of the whole text, cut into its lines"
    assert sum(WITNESS in line for line in lines_of(served)) == 2 and PLANTED not in body.decode()


def test_a_control_character_inside_a_line_and_in_a_name_is_made_visible(here, page):
    made_here("notes", {skills.SKILL_FILE: text_of("notes", f"Rings a bell{BELL} here.",
                                                   f"A line with a bell{BELL} and an escape \x1b[31m in it.\n"),
                        f"be{BELL}ll.md": "named with a bell\n"})
    with console.start() as running:
        cookie = let_in(running)
        bodies = [ask(running, address, cookie=cookie)[2] for address in (LIST, ONE + "own/notes")]
    for body in bodies:
        strings = list(every_string(json.loads(body)))
        assert [text for text in strings if control_characters(text)] == []
        assert any("be\\x07ll.md" in text for text in strings), "the file's name, as text"
    assert any("Rings a bell\\x07 here." in text for text in every_string(json.loads(bodies[0])))
    lines = lines_of(json.loads(bodies[1]))
    assert "A line with a bell\\x07 and an escape \\x1b[31m in it." in lines


def test_both_documents_leave_by_the_one_door(here, page, monkeypatch):
    monkeypatch.setattr(console, "_now", lambda: "2026-10-07T09:00:00+00:00")
    everything_on_it(here)
    with console.start() as running:
        cookie = let_in(running)
        listed = ask(running, LIST, cookie=cookie)
        one = ask(running, ONE + "shipped/routemark", cookie=cookie)
    assert listed[0] == 200 and listed[2] == console.out(console.the_skills())
    assert one[0] == 200 and one[2] == console.out(console.one_skill("shipped", "routemark"))


# --- the same checks as every other address --------------------------------------------------------


@pytest.mark.parametrize("address", [LIST, ONE + "own/notes"])
def test_they_are_behind_the_same_host_secret_and_get_checks(serving, monkeypatch, address):
    built = []
    monkeypatch.setitem(console.DOCUMENTS, LIST, lambda: built.append(1) or {"now": "then"})
    monkeypatch.setattr(console, "one_skill", lambda where, name: built.append(1) or {"where": where, "name": name})
    assert ask(serving, address)[0] == 403, "served without the secret"
    cookie = let_in(serving)
    assert ask(serving, address, host="evil.example", cookie=cookie)[0] == 403
    assert ask(serving, address, host=f"localhost:{serving.port}", cookie=cookie)[0] == 403
    assert ask(serving, address, host=None, cookie=cookie)[0] == 403
    assert ask(serving, address, cookie=f"{cookie}x")[0] == 403
    for method in ("POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
        status, headers, _ = ask(serving, address, method=method, cookie=cookie)
        assert status == 405 and headers["Allow"] == "GET", method
    assert built == [], "a refused request still read the skills"
    status, headers, _ = ask(serving, address, cookie=cookie)
    assert status == 200 and headers["Content-Type"] == "application/json; charset=utf-8"
    for name, value in SECURITY.items():
        assert headers.get_all(name) == [value], name
    assert built == [1]


# --- they write nothing, and make nothing ------------------------------------------------------------


def test_nothing_is_written_anywhere_on_the_machine_or_said_while_they_are_asked_for(here, page, capfd):
    everything_on_it(here)
    kept = [state.home(), here / ".claude", here / ".codex"]
    before = [snapshot(root) for root in kept]
    names = sorted(path.name for path in here.iterdir())
    modes = {str(path): stat.S_IMODE(path.lstat().st_mode) for path in skills.skills_dir().rglob("*")}
    capfd.readouterr()
    with console.start() as running:
        cookie = let_in(running)
        for _ in range(2):
            assert ask(running, LIST, cookie=cookie)[0] == 200
            assert ask(running, ONE + "shipped/routemark", cookie=cookie)[0] == 200
            assert ask(running, ONE + "own/holding-a-link", cookie=cookie)[0] == 200
            assert ask(running, ONE + "own/nothing-of-that-name", cookie=cookie)[0] == 404
    assert [snapshot(root) for root in kept] == before, "asking about the skills wrote something"
    assert sorted(path.name for path in here.iterdir()) == names, "something new is in the user's home"
    assert {str(path): stat.S_IMODE(path.lstat().st_mode) for path in skills.skills_dir().rglob("*")} == modes
    said = capfd.readouterr()
    assert (said.out, said.err) == ("", ""), "something was printed to the console's own terminal"


def test_a_missing_home_stays_missing_and_both_addresses_answer(here, page):
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    assert not state.home().exists()
    with console.start() as running:
        cookie = let_in(running)
        status, _, body = ask(running, LIST, cookie=cookie)
        one = ask(running, ONE + "own/notes", cookie=cookie)
        other = ask(running, ONE + "shipped/routemark", cookie=cookie)
    assert status == 200
    served = json.loads(body)
    assert served["shipped"] == {"copied": False, "taken_from": None, "stale": None, "skills": []}
    assert served["own"] == {"skills": []} and served["could_not_say"] == []
    assert [who["name"] for who in served["controllers"]] == ["Claude Code", "Codex"]
    assert (one[0], one[1]["Content-Type"], one[2]) == NOT_FOUND == (other[0], other[1]["Content-Type"], other[2])
    assert not state.home().exists(), "the console made the state home"
    for folder in (".claude", ".codex"):
        assert not (here / folder / skills.SKILLS).exists(), f"the console made {folder}'s skills folder"


def test_every_request_reads_the_skills_again(here, page):
    """Nothing in the server keeps an answer between requests."""
    made_here("notes", {skills.SKILL_FILE: text_of("notes", "As first written.")})
    with console.start() as running:
        cookie = let_in(running)
        first = json.loads(ask(running, LIST, cookie=cookie)[2])
        (skills.own_dir() / "notes" / skills.SKILL_FILE).write_text(text_of("notes", "As written again."))
        made_here("another")
        second = json.loads(ask(running, LIST, cookie=cookie)[2])
        text = json.loads(ask(running, ONE + "own/notes", cookie=cookie)[2])
    assert [entry["description"] for entry in first["own"]["skills"]] == ["As first written."]
    assert [entry["description"] for entry in second["own"]["skills"]] == ["A skill, for a test.", "As written again."]
    assert "description: As written again." in lines_of(text)
