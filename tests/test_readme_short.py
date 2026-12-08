"""The README is the short page; the detail lives on the site.

The founder's shape for it (2026-12-02): factual but salesy, the critical points as
bullets, the install and the first words to say, and a link to the site for the rest.
His "A: yes, as recommended" the same day retired the tests that pinned the long
README's sentences: sixteen pinned facts the docs page or the landing page already
says, three facts moved to the docs page and the quickstart (pinned below, where they
now live), and two were dropped.

What is held here is what keeps a short page honest: every link lands somewhere that
exists, every command it names is a command, and no sentence an earlier round took out
of the README has come back.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from routemark import cli

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
DOCS_PAGE = REPO / "site" / "docs.html"
LANDING = REPO / "site" / "index.html"
QUICKSTART = REPO / "docs" / "quickstart.md"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _page(path: Path) -> str:
    return _flat(re.sub(r"<[^>]+>", " ", path.read_text()))


# --- the links: the detail a short page sends its reader to has to be there ---------------------------


def test_every_link_to_the_docs_page_names_a_section_that_page_has():
    sections = set(re.findall(r'<section id="([a-z-]+)"', DOCS_PAGE.read_text()))
    named = re.findall(r"https://routemark\.ai/docs\.html#([a-z-]+)", README.read_text())
    assert len(set(named)) >= 5, "the README sends its reader to the docs page for the detail"
    assert set(named) <= sections, sorted(set(named) - sections)


def test_the_walkthrough_link_and_its_picture_are_the_sites_own():
    readme = README.read_text()
    assert "https://routemark.ai/#walkthrough" in readme
    assert 'id="walkthrough"' in LANDING.read_text()
    pictured = re.findall(r"https://routemark\.ai/([a-z0-9-]+\.(?:jpg|png))", readme)
    assert pictured, "the README shows one picture"
    for name in pictured:
        assert (REPO / "site" / name).is_file(), name


def test_the_link_to_the_measured_tasks_lands_on_a_page_the_site_has():
    """His "Yes, add the link" (2026-12-08): a link and no figure; the figures stay on the page."""
    readme = README.read_text()
    assert "[What we measured on our own tasks](https://routemark.ai/measured)" in readme
    assert (REPO / "site" / "measured.html").is_file()
    assert "Routemark promises no saving: it measures." in _flat(readme)


def test_every_file_the_readme_links_to_in_the_repository_is_in_the_tree():
    named = re.findall(r"https://github\.com/routemark/routemark/blob/main/([^)\s#]+)", README.read_text())
    assert named
    for path in named:
        assert (REPO / path).is_file(), path


# --- the commands: what it tells a reader to type is a command ---------------------------------------


def test_every_routemark_command_the_readme_names_is_one(capsys):
    named = set(re.findall(r"(?:`|^)routemark ([a-z-]+)", README.read_text(), flags=re.M))
    assert {"skills", "report", "console"} <= named, named
    for command in sorted(named):
        with pytest.raises(SystemExit) as ended:
            cli.main([command, "--help"])
        assert ended.value.code == 0, command
    capsys.readouterr()


def test_the_install_is_two_commands_and_one_thing_to_say():
    install = _flat(README.read_text()).split("## Install", 1)[1].split("## ", 1)[0]
    assert "uv tool install routemark" in install
    assert "routemark skills install" in install
    assert "Using Routemark, delegate this" in install


# --- sentences earlier rounds took out of the README stay out ----------------------------------------

TAKEN_OUT = (
    "Windows: not supported",
    "Linux is next",
    "Routemark never stops a run on its own",
    "only a person stops it",
    "OpenCode and Prime are the delegates",
    "Prime and Pi on open projects only",
    "All three run on open and sandboxed projects",
    "none of your saved logins unless you export",
    "estimate your Controller gave of doing the work itself",
    "the sandbox is where they hold against that",
    "OpenCode 2.0 runs on open projects only",
    "has no key inside",
    "from the moment it started on the task to the merge",
    "the Controller's own usage per merged task",
)


def test_no_sentence_an_earlier_round_took_out_has_come_back():
    readme = _flat(README.read_text())
    for said in TAKEN_OUT:
        assert said not in readme, said


# --- the three facts that moved, where they live now -------------------------------------------------


def test_the_docs_page_names_the_two_keys_the_proxy_carries_into_a_container():
    image = _page(DOCS_PAGE).split("The image", 1)[1]
    assert ("For the Kimi coding plan on OpenCode, KIMI_API_KEY stays on your machine and the delegate is "
            "given a pass that works nowhere else, and the same for Ollama Cloud (provider ollama-cloud , "
            "OLLAMA_API_KEY ).") in image


def test_the_docs_page_says_disk_names_an_image_projects_image():
    assert ("routemark disk says how much each project is using, and for an image project what its image takes "
            "as docker lists it, with the command that removes it printed and never run.") in _page(DOCS_PAGE)


def test_the_quickstart_says_what_pipx_needs():
    assert ("or `pipx install routemark`. uv brings its own Python; pipx needs Python 3.11 or later (on a Mac, "
            "the stock `/usr/bin/python3` is 3.9).") in _flat(QUICKSTART.read_text())
