"""The review of the console's two skills documents (round console-skills, 2026-10-07, the server track).

Each test here is a finding, and FAILS on the builder's branch on its own assertion: an honest, ordinary
skill folder, of the kinds a user really has (kept in git, described over two lines, named in the wrong
case), for which the documents say something the skill's own files do not support. Nothing here is fixed:
the coordinator triages. Everything is synthetic, in the suite's throwaway home.
"""

from __future__ import annotations

import json
import os
import subprocess

import pytest

from routemark import console, credentials, skills

from test_console import page  # noqa: F401  (fixture)
from test_console_machine import here  # noqa: F401  (fixture)
from test_console_skills import (  # noqa: F401  (helpers and fixture)
    A_BAD_COMMAND,
    by_name,
    made_here,
    text_of,
    this_version,
)
from test_discover import machine  # noqa: F401  (fixture `here` is built on)

# No inherited GIT_*: with one set (a hook, a rebase) a commit made here would land somewhere else.
GIT_ENV = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def git(where, home, *words) -> None:
    subprocess.run(["git", "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", *words], cwd=where,
                   env={**GIT_ENV, "HOME": str(home)}, check=True, capture_output=True)


# --- 1. a skill kept in git ----------------------------------------------------------------------
#
# "each readable in full" (CON-1). A user keeps a skill they made in git, as people keep anything they
# write: `git init` in its folder, and a commit when it changes. Every file under the folder is listed
# in path order and a dot sorts before a letter, so git's own files (its sample hooks, its logs, one
# file for each object) take the forty places, and the skill's own REFERENCE.md and examples are
# counted, not listed, and cannot be read on the page. What the page shows as the skill's text is
# SKILL.md and git's sample hooks.


def test_a_skill_kept_in_git_can_still_be_read_in_full(here):
    where = made_here("release-notes", {
        skills.SKILL_FILE: text_of("release-notes", "Use when the user asks for release notes."),
        "REFERENCE.md": "# Reference\n\nThe long part.\n",
        "examples/one.md": "# An example\n"})
    git(where, here, "init", "-q")
    for change in range(10):
        (where / "REFERENCE.md").write_text(f"# Reference\n\nThe long part, as changed {change} times.\n")
        git(where, here, "add", "-A")
        git(where, here, "commit", "-q", "-m", f"change {change}")

    listed = by_name(console.the_skills()["own"]["skills"])["release-notes"]
    names = [file["name"] for file in listed["files"]]
    of_gits = [name for name in names if name.startswith(".git/")]
    assert "REFERENCE.md" in names and "examples/one.md" in names, \
        (f"{len(of_gits)} of the {len(names)} files listed are git's own, and the skill's own "
         "REFERENCE.md and examples were counted, not listed")
    one = console.one_skill("own", "release-notes")
    assert {"SKILL.md", "REFERENCE.md", "examples/one.md"} <= {file["name"] for file in one["files"]}
    assert listed["check"] is not None, "a skill kept in git is never checked: git's files are past the forty"


# --- 2. a description written over more than one line ----------------------------------------------
#
# YAML lets a value run over lines: folded (`>-`), literal (`|`), or simply continued on an indented
# line. A description of "one or two sentences" is often longer than a line, all three are YAML a
# reader of YAML takes whole, and `routemark skills check` finds nothing wrong with any of them. The
# list shows the first line's own characters: `>-`, `|`, or the sentence cut where the line ended.

SAID_OVER_LINES = {
    "folded": "description: >-\n  Use when the user asks for release notes,\n  and the repository has a CHANGELOG.",
    "literal": "description: |\n  Use when the user asks for release notes and the repository has a CHANGELOG.",
    "continued": "description: Use when the user asks for release notes, and the\n  repository has a CHANGELOG.",
}


@pytest.mark.parametrize("how", sorted(SAID_OVER_LINES))
def test_a_description_written_over_more_than_one_line_is_the_description_or_is_not_said(here, how):
    made_here("release-notes", {
        skills.SKILL_FILE: f"---\nname: release-notes\n{SAID_OVER_LINES[how]}\n---\n\n# Release notes\n"})
    (entry,) = console.the_skills()["own"]["skills"]
    assert entry["check"] == {"checked": 0, "failures": []}, "the checker finds nothing wrong with it"
    said = entry["description"]
    assert said is None or said.endswith("repository has a CHANGELOG."), \
        f"the list gives {said!r} as what this skill is for"


# --- 3. the door, and a line that ends at a carriage return alone -----------------------------------
#
# `console._lines` says: "what leaves the door is then what `credentials.redact` leaves of the whole
# text, cut into lines", and the builder's test pins that for lines ending in a line feed. The remover
# cuts a text at line feeds ONLY, and reads a name's value across any other white space, a carriage
# return among it; `_lines` cuts at a lone carriage return too. So in a file whose lines end that way
# (or that holds one stray carriage return) a value the remover takes out of the whole text is served.

SYNTHETIC = "a1B2c3D4e5F6g7H8z9"  # never a real one: random-looking, so the name rule reads it as a value


def test_what_is_served_of_a_file_is_what_the_remover_leaves_of_its_whole_text(here, page):
    text = text_of("notes", body=f"Set it so:\rapi_key:\r    {SYNTHETIC}\rand carry on.\n")
    made_here("notes", {skills.SKILL_FILE: text})
    assert SYNTHETIC not in credentials.redact(text), "the remover takes it out of the whole text"
    served = json.loads(console.out(console.one_skill("own", "notes")))
    assert SYNTHETIC not in json.dumps(served), \
        "a value the remover takes out of the whole text left the door, in a line of its own"


# --- 4. SKILL.md written in another case ------------------------------------------------------------
#
# On the file system macOS has by default, `skill.md` IS the skill's SKILL.md: Routemark links the
# folder, a Controller reads it, and `routemark skills check` reads the file once. The reader lists it
# twice, once as the SKILL.md that makes the folder a skill and once under the name it has, so the
# page shows two files and the check counts every command line, and every failure, twice.


def test_a_skill_file_named_in_another_case_is_one_file_checked_once(here):
    where = made_here("lower", {"skill.md": text_of("lower", body=A_BAD_COMMAND)})
    if not (where / skills.SKILL_FILE).is_file():
        pytest.skip("this file system tells SKILL.md from skill.md, so this folder is no skill here")
    found = skills.check(where)
    assert (found["checked"], len(found["failures"])) == (1, 1), "the command's own answer"
    (entry,) = console.the_skills()["own"]["skills"]
    assert len(entry["files"]) == 1, f"one file, listed as {[file['name'] for file in entry['files']]}"
    assert (entry["check"]["checked"], len(entry["check"]["failures"])) == (1, 1)


# --- 5. Codex's two findings on the integrated round, 2026-10-07 --------------------------------------
#
# A value on the line beneath its name: `credentials.redact` reads plain text a line at a time and keeps
# it; the remover's stream form, `credentials.redact_said`, is the one that reads a name and the value on
# a later line as one text (the F2 round's lesson). A skill's text is shown, so it is redacted that way.


def test_a_value_on_the_line_beneath_its_name_is_not_served(here, page):
    text = text_of("notes", body=f"api_key:\n    {SYNTHETIC}\n\nAnd carry on.\n")
    made_here("notes", {skills.SKILL_FILE: text})
    assert SYNTHETIC not in credentials.redact_said(text), "the remover's stream form takes it out"
    built = console.one_skill("own", "notes")
    assert SYNTHETIC not in json.dumps(built), "the value is in the lines the builder made"
    assert SYNTHETIC not in console.out(built).decode()
    (file,) = built["files"]
    assert "And carry on." in file["lines"] and "api_key:" in file["lines"], "the rest of the text is all there"


def test_changed_is_the_newest_file_of_all_of_them_not_only_of_the_forty_listed(here):
    files = {skills.SKILL_FILE: text_of("many")}
    files.update({f"f{number:02d}.txt": "words\n" for number in range(45)})
    where = made_here("many", files)
    for name in files:
        os.utime(where / name, (1758700800, 1758700800))             # 2025-09-24T08:00:00Z
    os.utime(where / "f44.txt", (1768464000, 1768464000))            # 2026-01-15T08:00:00Z: the newest, not listed
    (entry,) = console.the_skills()["own"]["skills"]
    assert len(entry["files"]) == skills.FILES_SHOWN and "f44.txt" not in [file["name"] for file in entry["files"]]
    assert entry["changed"] == "2026-01-15T08:00:00+00:00", "the date of a file the list does not show"
