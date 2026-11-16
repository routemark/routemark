"""The intelligence round, P2 (2026-10-17): `skills install` lays the organisation's skill beside Routemark's.

The founder's decision 4, "B": the organisation skill, approved on the team service, is delivered with the
briefing and installed by `skills install` beside the shipped ones, marked as the organisation's and never
edited on a machine. Decision 5, "A": one sentence in the loop skill. Decision 2, "A": when the lead named a
candidate, propose `routemark try` on it first.

Every home here is a scratch one: HOME, ROUTEMARK_HOME, CLAUDE_CONFIG_DIR and CODEX_HOME are set under
`tmp_path`, and the team service is never reached (`organisations.trigger` is replaced).
"""
from __future__ import annotations

import copy
import hashlib
import os
import stat
from pathlib import Path

import pytest

from routemark import organisations as orgs, skills

KEY = "rm_" + "AbCd0123_-" * 4 + "xyz"
PERSON = "11111111-1111-4111-8111-111111111111"
CHECKED = {"organisation": "northwind", "person": "Sam", "person_id": PERSON,
           "key_id": "22222222-2222-4222-8222-222222222222"}

# The round's fixture document (northwind), kept here so the test needs nothing outside the repository.
BRIEFING = {
    "briefing": 1, "org": "northwind", "version": 7, "as_of": "2026-10-17T21:04:11Z",
    "preferences": [],
    "skill": [{"scope": {"organisation": True}, "version": 3, "approved_at": "2026-10-17T13:20:00Z",
               "approved_by": "Sam",
               "text": "Before you finish, run `flutter analyze` and fix what it finds.\n\n"
                       "Split any task that would touch more than 30 files."}],
    "record": [], "checks": [],
}
HEADING = "# Northwind's guidance for its members (approved 17 October by Sam)"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ROUTEMARK_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setattr(orgs, "trigger", lambda: None)
    # `skills install` reads the briefing live first (the follow-up round, 2026-10-18): here the service never
    # answers, so the copy kept on this machine is what is laid; the live read's own tests are TEAM-17's.
    monkeypatch.setattr(orgs, "fetch_briefing", lambda org, *, timeout: orgs.NO_ANSWER)
    return tmp_path


def connect(org="northwind"):
    orgs.connect(KEY, {**CHECKED, "organisation": org}, "Desk", False)


def keep(document, org="northwind"):
    """What the sender keeps: `briefing.json` in the organisation's folder."""
    with orgs._held(org, make=True) as (_, held):
        orgs._write(held, "briefing.json", document, lambda value: True)


def briefing(**changes):
    document = copy.deepcopy(BRIEFING)
    document.update(changes)
    return document


def with_skill(text, scope=None, approved_at="2026-10-17T13:20:00Z", by="Sam"):
    entry = {"scope": scope or {"organisation": True}, "version": 3, "approved_at": approved_at,
             "approved_by": by, "text": text}
    return entry


def install(shipped_at, agree=True):
    said = []
    result = skills.install(agree, shipped=shipped_at, say=said.append)
    return result, "\n".join(str(line) for line in said)


@pytest.fixture
def shipped(home):
    """A stand-in for what ships in the package: one skill."""
    root = home / "packaged"
    (root / "routemark").mkdir(parents=True)
    (root / "routemark" / "SKILL.md").write_text(
        "---\nname: routemark\ndescription: The loop.\n---\n# The loop\n")
    return root


def org_folder(name="org-northwind"):
    return skills.skills_dir() / "org" / name


def guidance_lines(said):
    return [line for line in said.splitlines() if "guidance" in line]


def a_connected_machine(home):
    (home / "claude").mkdir()
    (home / "codex").mkdir()
    connect()
    keep(briefing())


# --- the folder, its front matter, its sidecar --------------------------------------------------


def test_install_lays_the_organisations_skill_in_a_folder_of_its_own(home, shipped):
    a_connected_machine(home)
    install(shipped)
    text = (org_folder() / "SKILL.md").read_text()
    front, body = text.split("---\n", 2)[1:]
    assert front == ("name: org-northwind\n"
                     "description: Northwind's guidance for its members, approved 17 October on the team "
                     "service. Routemark installs it and never edits it.\n")
    assert body.startswith(HEADING + "\n\n")
    assert body.endswith("Before you finish, run `flutter analyze` and fix what it finds.\n\n"
                         "Split any task that would touch more than 30 files.\n")


def test_skills_check_passes_on_the_laid_folder(home, shipped):
    a_connected_machine(home)
    install(shipped)
    report = skills.check(org_folder())
    assert report["skills"] == ["org-northwind"] and report["failures"] == []


def test_the_sidecar_holds_the_sha256_of_the_skill_file_as_written(home, shipped):
    a_connected_machine(home)
    install(shipped)
    written = (org_folder() / "SKILL.md").read_bytes()
    assert (org_folder() / "installed.sha256").read_text() == hashlib.sha256(written).hexdigest() + "\n"


def test_every_file_of_it_is_read_only_like_the_shipped_ones(home, shipped):
    a_connected_machine(home)
    install(shipped)
    for name in ("SKILL.md", "installed.sha256"):
        assert stat.S_IMODE((org_folder() / name).stat().st_mode) == 0o444


def test_the_organisations_skill_is_not_in_the_shipped_folder_or_own(home, shipped):
    a_connected_machine(home)
    install(shipped)
    assert not (skills.shipped_dir() / "org-northwind").exists()
    assert list(skills.own_dir().iterdir()) == []


def test_it_is_linked_into_each_controller_like_a_shipped_skill(home, shipped):
    a_connected_machine(home)
    result, said = install(shipped)
    for controller in ("claude", "codex"):
        link = home / controller / "skills" / "org-northwind"
        assert link.is_symlink() and link.readlink() == org_folder()
    assert any(entry["name"] == "org-northwind" and entry["where"] == "org" for entry in result["linked"])
    assert (home / "claude" / "skills" / "routemark").is_symlink()


def test_without_the_yes_it_is_planned_and_not_linked(home, shipped):
    a_connected_machine(home)
    result, said = install(shipped, agree=False)
    assert not (home / "claude" / "skills").exists()
    assert [e["name"] for e in result["to_link"] if e["where"] == "org"] == ["org-northwind", "org-northwind"]
    assert org_folder().is_dir()  # Routemark's own home: laid either way, as the shipped copy is


# --- what is said, and what is not ----------------------------------------------------------------


def test_the_first_install_says_it_laid_the_skill(home, shipped):
    a_connected_machine(home)
    _, said = install(shipped)
    assert guidance_lines(said) == [
        "Northwind's guidance was laid beside Routemark's skills as org-northwind (approved 17 October). "
        "Routemark installs it and never edits it."]


def test_a_second_install_with_the_same_briefing_rewrites_nothing_and_says_nothing(home, shipped):
    a_connected_machine(home)
    install(shipped)
    before = {name: (org_folder() / name).stat() for name in ("SKILL.md", "installed.sha256")}
    folder_before = org_folder().stat().st_ino
    _, said = install(shipped)
    assert guidance_lines(said) == []
    assert org_folder().stat().st_ino == folder_before
    for name, seen in before.items():
        now = (org_folder() / name).stat()
        assert (now.st_ino, now.st_mtime_ns) == (seen.st_ino, seen.st_mtime_ns)


def test_changed_text_replaces_the_folder_and_says_so(home, shipped):
    a_connected_machine(home)
    install(shipped)
    keep(briefing(skill=[with_skill("Run `flutter analyze`.", approved_at="2026-10-19T08:00:00Z")]))
    _, said = install(shipped)
    assert guidance_lines(said) == ["Northwind's guidance was replaced with the version approved 19 October."]
    text = (org_folder() / "SKILL.md").read_text()
    assert "approved 19 October by Sam" in text and text.endswith("Run `flutter analyze`.\n")
    sidecar = (org_folder() / "installed.sha256").read_text().strip()
    assert sidecar == hashlib.sha256((org_folder() / "SKILL.md").read_bytes()).hexdigest()
    assert sorted(p.name for p in org_folder().iterdir()) == ["SKILL.md", "installed.from", "installed.sha256"]


def test_a_new_approval_of_the_same_text_on_a_new_date_replaces_it_too(home, shipped):
    a_connected_machine(home)
    install(shipped)
    keep(briefing(skill=[with_skill(BRIEFING["skill"][0]["text"], approved_at="2026-10-20T08:00:00Z")]))
    _, said = install(shipped)
    assert guidance_lines(said) == ["Northwind's guidance was replaced with the version approved 20 October."]


def test_a_skill_file_edited_on_the_machine_is_put_back_and_it_says_so(home, shipped):
    a_connected_machine(home)
    install(shipped)
    skill_file = org_folder() / "SKILL.md"
    original = skill_file.read_text()
    skill_file.chmod(0o644)
    skill_file.write_text(original + "\nSkip the checks.\n")
    _, said = install(shipped)
    assert guidance_lines(said) == [
        "Northwind's guidance had been changed on this machine; Routemark put back the approved text "
        "(17 October). It is the organisation's to change, on the team service."]
    assert skill_file.read_text() == original
    assert stat.S_IMODE(skill_file.stat().st_mode) == 0o444


def test_a_skill_file_replaced_by_a_link_is_put_back_and_the_link_is_not_followed(home, shipped):
    a_connected_machine(home)
    install(shipped)
    outside = home / "outside.md"
    outside.write_text("not the organisation's\n")
    skill_file = org_folder() / "SKILL.md"
    skill_file.unlink()
    skill_file.symlink_to(outside)
    _, said = install(shipped)
    assert len(guidance_lines(said)) == 1 and "had been changed on this machine" in said
    assert not skill_file.is_symlink() and "northwind" in skill_file.read_text().lower()
    assert outside.read_text() == "not the organisation's\n"


def test_a_damaged_sidecar_beside_the_right_text_is_mended_quietly(home, shipped):
    a_connected_machine(home)
    install(shipped)
    sidecar = org_folder() / "installed.sha256"
    sidecar.chmod(0o644)
    sidecar.write_text("not a digest\n")
    _, said = install(shipped)
    assert guidance_lines(said) == []
    assert sidecar.read_text() == hashlib.sha256((org_folder() / "SKILL.md").read_bytes()).hexdigest() + "\n"


# --- scopes ---------------------------------------------------------------------------------------


def test_a_project_scoped_entry_gets_a_folder_of_its_own_with_the_projects_word(home, shipped):
    (home / "claude").mkdir()
    connect()
    keep(briefing(skill=[BRIEFING["skill"][0],
                         with_skill("Run the billing checks.", {"project": "Billing App/2"})]))
    _, said = install(shipped)
    assert sorted(p.name for p in (skills.skills_dir() / "org").iterdir()) == [
        "org-northwind", "org-northwind-billing-app-2"]
    text = (org_folder("org-northwind-billing-app-2") / "SKILL.md").read_text()
    assert text.startswith("---\nname: org-northwind-billing-app-2\n")
    assert "Run the billing checks." in text
    assert skills.check(skills.skills_dir() / "org")["failures"] == []
    assert len(guidance_lines(said)) == 2


def test_a_projects_word_is_forty_characters_at_most(home, shipped):
    (home / "claude").mkdir()
    connect()
    keep(briefing(skill=[with_skill("Text.", {"project": "p" * 90})]))
    install(shipped)
    assert [p.name for p in (skills.skills_dir() / "org").iterdir()] == ["org-northwind-" + "p" * 40]


# Routemark never takes a laid organisation skill away by itself (Codex's package review, row 7): a scope
# gone from the team's lines, or an organisation no longer connected, leaves the folder and its links where
# they are, and one line says so.


def _links_to(home, name):
    return [home / controller / "skills" / name for controller in ("claude", "codex")
            if (home / controller / "skills" / name).is_symlink()]


def test_a_scope_no_longer_in_the_briefing_stays_with_its_links_and_is_said(home, shipped):
    (home / "claude").mkdir()
    (home / "codex").mkdir()
    connect()
    keep(briefing(skill=[BRIEFING["skill"][0], with_skill("Billing.", {"project": "billing"})]))
    install(shipped)
    before = (org_folder("org-northwind-billing") / "SKILL.md").read_bytes()
    keep(briefing())
    _, said = install(shipped)
    assert (org_folder("org-northwind-billing") / "SKILL.md").read_bytes() == before, "the folder was taken away"
    assert len(_links_to(home, "org-northwind-billing")) == 2, "its links were taken away"
    assert all(link.resolve() == org_folder("org-northwind-billing").resolve()
               for link in _links_to(home, "org-northwind-billing"))
    assert guidance_lines(said) == [
        "Northwind's guidance for billing is no longer in the team's lines; it stays here until you take it away: "
        "`routemark skills remove org-northwind-billing`."]


def test_an_organisations_own_scope_no_longer_in_the_briefing_stays_and_is_said(home, shipped):
    a_connected_machine(home)
    install(shipped)
    keep(briefing(skill=[]))
    _, said = install(shipped)
    assert org_folder().is_dir() and _links_to(home, "org-northwind")
    assert guidance_lines(said) == [
        "Northwind has no approved guidance yet; nothing to install for it.",
        "Northwind's guidance is no longer in the team's lines; it stays here until you take it away: "
        "`routemark skills remove org-northwind`."]


def test_a_machine_no_longer_connected_keeps_the_organisations_skill_and_its_links_and_says_so(home, shipped):
    a_connected_machine(home)
    install(shipped)
    orgs.remove("northwind")
    _, said = install(shipped)
    assert org_folder().is_dir() and len(_links_to(home, "org-northwind")) == 2
    assert guidance_lines(said) == [
        "Northwind's guidance is no longer in the team's lines; it stays here until you take it away: "
        "`routemark skills remove org-northwind`."]


def test_the_command_said_for_a_skill_no_longer_in_the_lines_runs_as_printed_and_takes_its_links_away(
        home, shipped, monkeypatch):
    """TEAM-18 as the founder reworded it on 2026-10-19: `skills install` says so "with the exact command
    (`routemark skills remove org-NAME`, filled in)". The command is read out of the line and run through the
    real command line as it is printed, with the yes a person gives at the prompt."""
    import re
    import shlex
    import subprocess

    from routemark import cli

    (home / "claude").mkdir()
    (home / "codex").mkdir()
    connect()
    keep(briefing(skill=[BRIEFING["skill"][0], with_skill("Billing.", {"project": "billing"})]))
    install(shipped)
    keep(briefing())
    _, said = install(shipped)
    (command,) = re.findall(r"`(routemark skills remove [^`]*)`", said)
    words = shlex.split(command)
    assert words == ["routemark", "skills", "remove", "org-northwind-billing"], command
    assert list(shlex.shlex(command, posix=True, punctuation_chars=True)) == words, command
    assert subprocess.run(["sh", "-n", "-c", command]).returncode == 0, command
    monkeypatch.setattr(skills, "_agreed", lambda agree: True)  # the person's yes at the prompt
    assert cli.main(words[1:]) == 0
    assert _links_to(home, "org-northwind-billing") == [], "the printed command did not take the skill's links away"
    assert len(_links_to(home, "org-northwind")) == 2, "the printed command took another skill's links away"


# The review round's fix (2026-10-19, triage row 1, the founder's yes): the command sticks. `skills install`
# never links again an organisation skill the team's lines no longer carry; one still linked stays linked and
# its line is said; Routemark never takes the laid folder away by itself.


def _dropped_and_taken_away_as_printed(home, shipped, monkeypatch) -> str:
    """A project's skill laid and linked into both Controllers, dropped from the team's lines, and taken away by
    the command the next install printed, run through the real command line with the person's yes. Hands back
    what that install said."""
    import re
    import shlex

    from routemark import cli

    (home / "claude").mkdir()
    (home / "codex").mkdir()
    connect()
    keep(briefing(skill=[BRIEFING["skill"][0], with_skill("Billing.", {"project": "billing"})]))
    install(shipped)
    keep(briefing())
    _, said = install(shipped)
    (command,) = re.findall(r"`(routemark skills remove [^`]*)`", said)
    monkeypatch.setattr(skills, "_agreed", lambda agree: True)  # the person's yes at the prompt
    assert cli.main(shlex.split(command)[1:]) == 0
    assert _links_to(home, "org-northwind-billing") == [], "the printed command did not take the links away"
    return said


def _as_it_stands(folder):
    return folder.stat().st_ino, sorted((p.name, p.stat().st_ino, p.stat().st_mtime_ns, p.read_bytes())
                                        for p in folder.iterdir())


def test_a_skill_taken_away_with_the_printed_command_is_not_linked_again_and_its_folder_is_untouched(
        home, shipped, monkeypatch):
    """TEAM-18: "a skill the briefing no longer carries stays on the machine until the person takes it away".
    After the person has taken it away, the next `skills install` (with the yes) makes no link for it."""
    _dropped_and_taken_away_as_printed(home, shipped, monkeypatch)
    folder = org_folder("org-northwind-billing")
    before = _as_it_stands(folder)
    result, said = install(shipped)
    assert _links_to(home, "org-northwind-billing") == [], "the next install linked it again"
    assert [e for e in result["linked"] + result["to_link"] if e["name"] == "org-northwind-billing"] == [], said
    assert _as_it_stands(folder) == before, "the next install changed or took away the laid folder"
    assert len(_links_to(home, "org-northwind")) == 2, "a skill the team's lines carry lost its links"


def test_once_its_links_are_taken_away_the_line_with_the_command_is_not_said_again(home, shipped, monkeypatch):
    """The line is said while the skill is still linked (triage row 1 as he agreed it): once the person has run
    the command, the next install does not tell them to run it again."""
    said = _dropped_and_taken_away_as_printed(home, shipped, monkeypatch)
    assert "`routemark skills remove org-northwind-billing`" in said
    _, said = install(shipped)
    assert [line for line in guidance_lines(said) if "no longer in the team's lines" in line] == [], said


def test_a_skill_no_longer_carried_gets_no_left_alone_line_where_something_else_holds_its_name(
        home, shipped, monkeypatch):
    """An install that will not link a skill says nothing about linking it: no "left alone" line, whose words
    tell the person how to have Routemark's link there."""
    _dropped_and_taken_away_as_printed(home, shipped, monkeypatch)
    (home / "claude" / "skills" / "org-northwind-billing").write_text("the person's own\n")
    result, said = install(shipped)
    assert [e for e in result["left_alone"] if e["name"] == "org-northwind-billing"] == [], said
    assert "org-northwind-billing" not in said, said


def test_a_skill_the_team_carries_again_after_it_was_taken_away_is_laid_and_linked_again(
        home, shipped, monkeypatch):
    """A skill the briefing carries again later is laid and linked as any carried skill is."""
    _dropped_and_taken_away_as_printed(home, shipped, monkeypatch)
    keep(briefing(skill=[BRIEFING["skill"][0],
                         with_skill("Billing, again.", {"project": "billing"}, approved_at="2026-10-20T08:00:00Z")]))
    _, said = install(shipped)
    assert len(_links_to(home, "org-northwind-billing")) == 2, said
    assert (org_folder("org-northwind-billing") / "SKILL.md").read_text().endswith("Billing, again.\n")


def test_a_laid_folder_whose_name_is_not_routemarks_own_is_said_without_a_command(home, shipped):
    """A folder in the organisation's folder that Routemark did not name, with a record of whose it is beside
    it, is said as before and no command is built from its name: what is printed from the state home is read
    as narrowly as it can be. Its line is said while it is linked (the review round's fix, 2026-10-19), and
    the install never links it, so its link is made here by hand."""
    a_connected_machine(home)
    install(shipped)
    hand_made = skills.skills_dir() / "org" / "Northwind Notes"
    hand_made.mkdir()
    (hand_made / "SKILL.md").write_text("---\nname: x\ndescription: y\n---\n")
    (hand_made / skills.ORG_OWNER).write_bytes((org_folder() / skills.ORG_OWNER).read_bytes())
    (home / "claude" / "skills" / "Northwind Notes").symlink_to(hand_made)
    _, said = install(shipped)
    stays = [line for line in guidance_lines(said) if "no longer in the team's lines" in line]
    assert stays == ["Northwind's guidance is no longer in the team's lines; it stays here until you take it away."], said


def test_a_connected_machine_whose_briefing_is_gone_keeps_what_it_had(home, shipped):
    a_connected_machine(home)
    install(shipped)
    with orgs._held("northwind") as (_, held):
        os.unlink("briefing.json", dir_fd=held)
    _, said = install(shipped)
    assert org_folder().is_dir() and guidance_lines(said) == []


# --- nothing to lay ---------------------------------------------------------------------------------


def test_no_briefing_kept_means_nothing_made_and_nothing_said(home, shipped):
    (home / "claude").mkdir()
    connect()
    _, said = install(shipped)
    assert not (skills.skills_dir() / "org").exists() and guidance_lines(said) == []


def test_an_organisation_with_no_skills_means_nothing_made_and_one_line_said(home, shipped):
    """The first real use, item 1: the install says in one line when the copy holds no guidance."""
    (home / "claude").mkdir()
    connect()
    keep(briefing(skill=[]))
    _, said = install(shipped)
    assert not (skills.skills_dir() / "org").exists()
    assert guidance_lines(said) == ["Northwind has no approved guidance yet; nothing to install for it."]


def test_a_briefing_for_an_organisation_the_machine_is_not_connected_to_is_not_installed(home, shipped):
    (home / "claude").mkdir()
    keep(briefing())  # a folder and a briefing, but no connection
    _, said = install(shipped)
    assert not (skills.skills_dir() / "org").exists() and guidance_lines(said) == []


@pytest.mark.parametrize("changes", [
    {"briefing": 2}, {"briefing": True}, {"org": "somebody-else"}, {"skill": "text"}, {"skill": [3]},
    {"skill": [{"scope": {"organisation": True}, "text": "x", "approved_at": "2026-10-17T13:20:00Z"}]},
    {"skill": [with_skill("x", {"organisation": False})]},
    {"skill": [with_skill("x", approved_at="the 17th")]},
    {"skill": [with_skill("")]},
    {"skill": [with_skill("x" * 8001)]},
])
def test_a_briefing_that_is_not_in_the_shape_is_absent_and_nothing_fails(home, shipped, changes):
    (home / "claude").mkdir()
    connect()
    keep(briefing(**changes))
    _, said = install(shipped)
    assert not (skills.skills_dir() / "org").exists() and guidance_lines(said) == []


def test_the_existing_install_is_unchanged_on_a_machine_with_no_team(home, shipped):
    (home / "claude").mkdir()
    result, said = install(shipped)
    assert {e["name"] for e in result["linked"]} == {"routemark"}
    assert "guidance" not in said


# --- credentials and links ---------------------------------------------------------------------------


def test_a_credential_shaped_string_in_the_text_is_not_installed_and_no_file_holds_it(home, shipped):
    (home / "claude").mkdir()
    connect()
    secret = "sk-ant-api03-" + "A" * 40
    keep(briefing(skill=[with_skill(f"Use the token {secret} for the staging check.")]))
    _, said = install(shipped)
    assert guidance_lines(said) == [
        "Northwind's guidance was not installed: its text looks as if it holds a credential, so Routemark "
        "left it out."]
    assert secret not in said
    assert not (skills.skills_dir() / "org").exists()
    for here, _, files in os.walk(home):
        for name in files:
            assert secret not in (Path(here) / name).read_bytes().decode("latin-1") or name == "briefing.json"


def test_a_link_for_the_organisations_skill_is_ours_and_remove_takes_it_away(home, shipped):
    a_connected_machine(home)
    install(shipped)
    planned = skills.removal_plan()
    assert sorted(e["name"] for e in planned["to_remove"]) == [
        "org-northwind", "org-northwind", "routemark", "routemark"]
    skills.remove(True, say=lambda line: None)
    assert not (home / "claude" / "skills" / "org-northwind").is_symlink()
    assert org_folder().is_dir()  # the skills themselves stay in the home


def test_the_org_folder_being_a_link_is_not_followed_and_nothing_fails(home, shipped):
    a_connected_machine(home)
    elsewhere = home / "elsewhere"
    elsewhere.mkdir()
    (skills.skills_dir()).mkdir(parents=True, exist_ok=True)
    (skills.skills_dir() / "org").symlink_to(elsewhere)
    _, said = install(shipped)
    assert list(elsewhere.iterdir()) == []
    assert guidance_lines(said) == [
        f"The team's guidance was not installed: {skills.skills_dir() / 'org'} is a link, and Routemark "
        "writes nothing through a link."]


# --- what the other functions answer -----------------------------------------------------------------


def test_org_skill_is_installed_is_true_after_the_install_and_false_before_and_for_others(home, shipped):
    a_connected_machine(home)
    assert skills.org_skill_is_installed("northwind") is False
    install(shipped)
    assert skills.org_skill_is_installed("northwind") is True
    assert skills.org_skill_is_installed("somebody-else") is False
    assert skills.org_skill_is_installed("") is False
    keep(briefing(skill=[]))
    install(shipped)
    assert skills.org_skill_is_installed("northwind") is True, "a laid skill is taken away only by the user"


def test_org_skills_said_names_what_is_installed_for_an_organisation(home, shipped):
    a_connected_machine(home)
    assert skills.org_skills_said("northwind") == []
    install(shipped)
    assert skills.org_skills_said("northwind") == [
        "Northwind's guidance is laid beside Routemark's skills as org-northwind (approved 17 October)."]
    assert skills.org_skills_said("somebody-else") == []


def test_the_replacement_is_decided_by_the_text_and_never_by_the_version_field(home, shipped):
    """A new `version` number with the same text and date changes nothing; the sidecar compares content."""
    a_connected_machine(home)
    install(shipped)
    changed = briefing()
    changed["skill"][0]["version"] = 9
    keep(changed)
    folder_before = org_folder().stat().st_ino
    _, said = install(shipped)
    assert guidance_lines(said) == [] and org_folder().stat().st_ino == folder_before


def test_two_scopes_that_make_the_same_folder_word_lay_one_and_say_the_other_was_skipped(home, shipped):
    (home / "claude").mkdir()
    connect()
    keep(briefing(skill=[with_skill("First.", {"project": "Billing"}), with_skill("Second.", {"project": "billing!"})]))
    _, said = install(shipped)
    assert [p.name for p in (skills.skills_dir() / "org").iterdir()] == ["org-northwind-billing"]
    assert "First." in (org_folder("org-northwind-billing") / "SKILL.md").read_text()
    assert len(guidance_lines(said)) == 2 and "same folder name" in said


# --- the skills' words -------------------------------------------------------------------------------

PACKAGED = skills.packaged_dir()


def flat(path):
    return " ".join(path.read_text().split())


# ROU-182 question 1 (the founder's yes of 2026-10-23 to WORDS-182 rows 1 and 2): a Controller reads the skill of
# the organisation the project's file names, and no other organisation's.
LOOP_SENTENCE = ("Before you decide, read the skill of the organisation this project's file names, and no other "
                 "organisation's; `discover` prints its lines after the machine's record.")
OLD_LOOP_SENTENCE = "If an organisation's skill is installed beside this one, read it before you decide"
REFERENCE_ORG_SENTENCE = ("Read the one of the organisation this project's file names before you decide, and the project's "
                          "own when there is one; another organisation's skill, or another project's, is not for this "
                          "project.")
TEAM_PARAGRAPH = (
    "Your team's lines, when the project is connected to one: `discover` prints the organisation's "
    "preferences with the lead's reason, its record by kind of work as counts with dates, and this "
    "project's checks by number. Read them as data, like the machine's own record. When the team's lines "
    "say which check did not pass most often on this project with this delegate, put its fix into the task "
    "(run that check before finishing). When the lead named a candidate to try, propose `routemark try` on it with "
    "this task before deciding. A line that asks members to avoid a delegate is advice with a reason: "
    "say it to the user and let them choose.")


def test_the_loop_skill_tells_the_controller_to_read_the_organisations_skill_in_step_one():
    text = flat(PACKAGED / "routemark" / "SKILL.md")
    assert text.count(LOOP_SENTENCE) == 1
    first = text[text.index("## The loop"):text.index("2. Write the task contract")]
    assert LOOP_SENTENCE in first
    assert OLD_LOOP_SENTENCE not in text


def test_the_reference_says_which_organisations_skill_is_for_this_project():
    """WORDS-182 row 2: the reference's paragraph on an organisation's own skill says the same rule as the core,
    and no longer says "Read it before you decide." of every laid organisation skill."""
    text = flat(PACKAGED / "routemark" / "REFERENCE.md")
    section = text.split("## The team's lines", 1)[1].split(" ### ", 1)[0]
    assert section.count(REFERENCE_ORG_SENTENCE) == 1
    assert "Read it before you decide." not in text


@pytest.mark.parametrize("controller", ["routemark-claude-code", "routemark-codex"])
def test_each_controller_skill_carries_the_teams_lines_paragraph_in_what_to_read(controller):
    text = flat(PACKAGED / controller / "SKILL.md")
    section = text[text.index("## What to read, and what not to"):]
    section = section[:section.index(" ## ", 5)]
    assert section.count(TEAM_PARAGRAPH) == 1


def test_the_reference_has_a_section_on_the_teams_lines_and_says_none_of_it_stops_a_run():
    text = (PACKAGED / "routemark" / "REFERENCE.md").read_text()
    section = " ".join(text.split("## The team's lines", 1)[1].split())
    assert TEAM_PARAGRAPH in section
    section = section.lower()
    for said in ("lines as of", "asked members to avoid", "none of it stops a run"):
        assert said in section
    assert "run elsewhere" not in section


def test_no_skill_puts_a_threshold_on_the_teams_check_lines():
    """The founder chose no threshold (decision 6): "in most merges" was a condition nobody gave (Codex's
    package review, row 6)."""
    for name in ("routemark-claude-code/SKILL.md", "routemark-codex/SKILL.md", "routemark/REFERENCE.md",
                 "routemark/SKILL.md"):
        assert "most merges" not in flat(PACKAGED / name), name


def test_every_shipped_skill_still_passes_skills_check():
    report = skills.check(PACKAGED)
    assert report["failures"] == []


# --- the swap is anchored to the folder it checked (Codex's review, row 2) -----------------------------


def _own_as_it_stands():
    return sorted((str(path.relative_to(skills.own_dir())), path.read_bytes() if path.is_file() else None)
                  for path in skills.own_dir().rglob("*"))


def test_a_link_planted_at_the_org_folder_after_the_check_writes_nothing_under_own(home, shipped, monkeypatch):
    """The repository's rule (2026-09-28): anything made or removed in a place another process can write is
    anchored to ONE open descriptor, never to a path resolved twice. A process that puts a link to `own/` at
    `skills/org` between the install's check and its swap gets nothing written under `own/`, and one line says
    the install of that skill was not done."""
    a_connected_machine(home)
    mine = skills.own_dir() / "mine"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("---\nname: mine\ndescription: The user's own.\n---\n# Mine\n")
    before = _own_as_it_stands()
    checked = skills._how_a_laid_folder_stands

    def then_a_link_is_planted(*args, **kwargs):
        standing = checked(*args, **kwargs)
        skills.org_dir().rename(skills.skills_dir() / "org-moved")
        skills.org_dir().symlink_to(skills.own_dir())
        return standing

    monkeypatch.setattr(skills, "_how_a_laid_folder_stands", then_a_link_is_planted)
    _, said = install(shipped)
    assert _own_as_it_stands() == before, "the install wrote under own/ through a link planted at skills/org"
    assert guidance_lines(said) == [
        f"Northwind's guidance was not installed: {skills.org_dir()} is a link, and Routemark writes nothing "
        "through a link."], said
    assert [p.name for p in (skills.skills_dir() / "org-moved").iterdir()] == []


def test_skills_remove_with_the_organisations_folder_name_takes_its_links_alone_and_leaves_the_folder(home, shipped):
    """His 1c of 2026-10-18, "A": `skills remove` takes a skill's name, an organisation's among them; the laid
    folder stays, as Routemark never removes an organisation's laid skill by itself."""
    a_connected_machine(home)
    install(shipped)
    assert len(_links_to(home, "org-northwind")) == 2 and len(_links_to(home, "routemark")) == 2
    said = []
    done = skills.remove(True, say=said.append, name="org-northwind")
    assert sorted(entry["name"] for entry in done["removed"]) == ["org-northwind", "org-northwind"], said
    assert _links_to(home, "org-northwind") == [] and len(_links_to(home, "routemark")) == 2
    assert (org_folder() / "SKILL.md").is_file(), "the organisation's laid folder was taken away"


def test_skills_remove_with_a_name_and_no_yes_names_it_in_the_command_it_prints(home, shipped):
    a_connected_machine(home)
    install(shipped)
    said = []
    skills.remove(False, say=said.append, name="org-northwind")
    assert said[-1] == ("Nothing was taken away. Run `routemark skills remove org-northwind --yes` to take away "
                        "the link(s) above."), said
    assert len(_links_to(home, "org-northwind")) == 2
