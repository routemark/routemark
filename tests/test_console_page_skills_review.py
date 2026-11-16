"""The review of the page track of round console-skills (2026-10-07): what the Skills pages say, or go on
showing, that nothing they hold supports.

Each test but the last is RED on the builder's tip (work/console-skills-page at 8ee95d24) on its own
assertion. The last needs the server's track beside the page's: alone on this branch it skips, and against
work/console-skills-server's `src` joined with this page it is RED on its own assertion too. They use the page
tests' own harness: the pure `view`, the drawing against the fake DOM, and the wired loop.
"""

from __future__ import annotations

import json
import os
import re

import pytest

from routemark import console
from test_console_page import FAKE_DOM, JS_PRELUDE, WIRED, node_view, run_node
from test_console_page_skills import SKILLS_LOOP
from test_discover import machine  # noqa: F401  (fixture)

# The one command the Skills page prints, and whose it says it is (tests/fixtures/console/skills.json).
PRINTED = "routemark skills install"
WHOSE = "The Controller's"


# ---------------------------------------------------------------- what the page says the command does


def _what_the_page_says_of_the_command() -> dict:
    """The page's own sentences beside `routemark skills install`: where a skill is not linked (the fixture,
    as it is), and where the shipped copy is not in the home."""
    return node_view(r"""
const notLinked = at("#skills", SKILLED).page;
const d = copy(skillsDoc);
d.shipped.copied = false; d.shipped.taken_from = null; d.shipped.skills = [];
const notCopied = at("#skills", Object.assign({}, SKILLED, {skills: d})).page;
emit({notLinked: notLinked.install.said, notCopied: notCopied.install.said,
      commands: notLinked.install.commands.concat(notCopied.install.commands).map(c => [c.text, c.label])});
""")


def _a_machine_with_one_skill_made_here_and_not_linked(machine, monkeypatch):
    """Two pretend Controllers with every shipped skill linked, and then one skill made here that nobody has
    said yes to yet: the ordinary state in which the page offers the command. The command is then run exactly
    as the page prints it, by whose the page says it is: a Controller has no terminal to be asked at."""
    from routemark import cli, skills

    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(machine / "claude-home"))
    monkeypatch.setenv("CODEX_HOME", str(machine / "codex-home"))
    (machine / "claude-home").mkdir()
    (machine / "codex-home").mkdir()
    monkeypatch.setattr(cli, "_at_a_terminal", lambda: False)
    assert cli.main(["skills", "install", "--yes"]) == 0
    made = skills.own_dir() / "release-notes"
    made.mkdir(parents=True)
    (made / "SKILL.md").write_text("---\nname: release-notes\ndescription: Use for release notes.\n---\n\nText.\n")
    return cli, skills, [machine / home / "skills" / "release-notes" for home in ("claude-home", "codex-home")]


def test_the_page_never_says_the_install_command_replaces_nothing(machine, monkeypatch):
    """Beside `routemark skills install` the page says, in its own words: "This command links what is not
    linked, and replaces nothing." No document says what the command does, and the command replaces
    Routemark's copy of its shipped skills WHOLE every time it runs (`skills.install` begins with
    `refresh_shipped`; `skills`' docstring: "an update REPLACES IT WHOLE"). On the same card, when the copy is
    another version's, the server's sentence asks for the command for exactly that."""
    cli, skills, _ = _a_machine_with_one_skill_made_here_and_not_linked(machine, monkeypatch)
    before = skills.shipped_dir().stat().st_ino
    assert cli.main(PRINTED.split()[1:]) == 0
    assert skills.shipped_dir().stat().st_ino != before, "the command replaced the shipped copy: a new folder"
    said = _what_the_page_says_of_the_command()
    assert [PRINTED, WHOSE] in said["commands"]
    for sentence in said["notLinked"] + said["notCopied"]:
        assert "replaces nothing" not in sentence, sentence


def test_the_page_never_says_the_install_command_links_without_saying_it_waits_for_the_yes(machine, monkeypatch):
    """The page labels the command "The Controller's" and says "This command links what is not linked" (and,
    where the copy is not in the home, "puts them there and links them into your Controllers"). Run as
    printed by a Controller it links nothing: it shows what it would link and stops, and the links are made by
    a second run with the user's yes (routemark-skill-building: "Run by a Controller there is no terminal to
    ask at, so it shows the plan and stops"; SKILL-5, Q-18). The page's own next box says so: "nothing is
    linked without your yes"."""
    cli, _, links = _a_machine_with_one_skill_made_here_and_not_linked(machine, monkeypatch)
    assert cli.main(PRINTED.split()[1:]) == 0
    assert not any(os.path.lexists(link) for link in links), "as printed, by a Controller, it linked nothing"
    assert cli.main(PRINTED.split()[1:] + ["--yes"]) == 0
    assert all(os.path.islink(link) for link in links), "the yes is what links"
    said = _what_the_page_says_of_the_command()
    for sentence in said["notLinked"] + said["notCopied"]:
        assert "links" not in sentence or "yes" in sentence, sentence


# ---------------------------------------------------------------- a skill's page that is left open


def test_a_skills_page_left_open_asks_again_or_says_when_its_files_were_read():
    """What the page is for: read a skill, copy the words, say them to the Controller, look at the skill
    again. The reader comes back to the tab they left on that skill's page. Every other page of the console
    either reads again while it is open (a run's own document, every minute) or says when it was read (This
    machine, the list of skills). One skill's page does neither: ten minutes on it shows the text as it was
    before the Controller changed it, under a header saying "Reading records · updated just now", and only
    leaving the page and opening it again (or a reload) reads the files again."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + SKILLS_LOOP + r"""
(async () => {
  location.hash = "#skill-" + SKILL_KEY;
  load();
  four();
  answer(ONE, skillDoc);
  await flush();
  const fast = timers.filter(t => t.ms === 5000)[0];
  const slow = timers.filter(t => t.ms === 60000)[0];
  const seen = {shown: drawn().includes("has worked here")};
  // The Controller changes the skill. Ten minutes pass with the page open, its two polls running.
  for (let minute = 0; minute < 10; minute++) {
    clock += 60000;
    fast.fn(); slow.fn(); four();
    await flush();
  }
  seen.asked = asks(ONE).length;
  seen.drawn = drawn();
  seen.status = document.getElementById("status-text").textContent;
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out["shown"] is True
    assert out["status"].startswith("Reading records"), "the header goes on saying the page is reading"
    says_when = re.search(r"\bread\b[^.]*\d{1,2}:\d{2}", out["drawn"])
    assert out["asked"] > 1 or says_when, \
        "ten minutes open: the skill's files were asked for once, and nothing on the page says when"


# ---------------------------------------------------------------- what the check found, counted


def test_what_the_check_found_is_not_counted_as_lines_it_did_not_find():
    """`check.failures` holds one entry for each thing wrong, not for each line: a command with two options
    this version does not have is two entries on one line, and a frontmatter with no description is an entry
    on line 1 that is no command at all (`skills.check_texts`). The page counts the entries and calls them
    lines: "The check found 3 lines, with 1 command line read." """
    out = node_view(r"""
const d = copy(skillsDoc);
const skill = d.own.skills.filter(s => s.name === "routemark-fix-extension")[0];
skill.check = {checked: 1, failures: [
  {file: "SKILL.md", line: 1, text: "", why: "the frontmatter of SKILL.md does not say description."},
  {file: "SKILL.md", line: 10, text: "routemark delegate --tasks task.toml --nope",
   why: "--tasks is not an option of `routemark delegate`."},
  {file: "SKILL.md", line: 10, text: "routemark delegate --tasks task.toml --nope",
   why: "--nope is not an option of `routemark delegate`."}]};
const row = at("#skills", Object.assign({}, SKILLED, {skills: d})).page.own.rows
    .filter(r => r.name === "routemark-fix-extension")[0];
emit({said: row.check.said, failures: row.check.failures.length});
""")
    assert out["failures"] == 3, "each thing wrong is still shown"
    counted = re.search(r"found (\d+) lines?\b", out["said"])
    assert not counted or int(counted.group(1)) == 2, \
        f"three things wrong on two lines, one of them no command, said as: {out['said']!r}"


# ---------------------------------------------------------------- the two tracks, side by side


def test_a_skill_the_page_offers_to_show_is_one_the_console_gives(machine, monkeypatch):
    """The page gives a skill a page of its own when its name is letters, digits, dot, underscore, tilde and
    hyphen and not only dots (`BARE`, `SKILL_KEY`). The console gives a skill's text for a narrower name: no
    tilde, not starting with a dot, at most 80 characters (`console.A_SKILL_NAME`), and it lists the others
    with a line saying it cannot show their text on this page. For such a skill the page still offers "Read
    it", and what it then says is false: "The console has no skill named .parked among those made on this
    machine." It runs once the server's track is beside the page's, as the builder's own tie does."""
    from routemark import cli, skills
    from test_console import ask, let_in

    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(machine / "claude-home"))
    monkeypatch.setenv("CODEX_HOME", str(machine / "codex-home"))
    (machine / "claude-home").mkdir()
    (machine / "codex-home").mkdir()
    assert cli.main(["skills", "install", "--yes"]) == 0
    for name in ("release-notes", ".parked", "old~release-notes"):
        made = skills.own_dir() / name
        made.mkdir(parents=True)
        (made / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Use for release notes.\n---\n\nText.\n")
    with console.start() as serving:
        cookie = let_in(serving)
        status, _, body = ask(serving, "/api/skills", cookie=cookie)
        if status == 404:
            pytest.skip("the console does not answer /api/skills here: the server's track is not integrated yet")
        assert status == 200
        listed = json.loads(body)
        rows = node_view(r"""
const page = mod.view({skills: %s}, null, NOW, {route: "#skills", zone: "UTC"}).page;
emit(page.own.rows.map(r => [r.name, r.href]));
""" % json.dumps(listed))
        assert [name for name, _ in rows] == [".parked", "old~release-notes", "release-notes"]
        refused = []
        for name, href in rows:
            if href is not None:
                assert href == "skill-own~" + name
                status = ask(serving, "/api/skill/own/" + name, cookie=cookie)[0]
                if status != 200:
                    refused.append((name, status))
    assert refused == [], "skills the page gives an address, whose text the console does not give at it"
