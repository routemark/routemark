"""CON-1's skills clauses: the console's Skills view, the page's side (the founder's Skills sitting, 2026-10-07).

"User needs the view into the skills - OOTB installed; user's custom copies/user specific/project specific ...
I am of the strong opinion that we do not give user an ability to modify skills free form we recommend them to
work with your controller that can assess the impact of your requested changes and then you both can decide
final shape." And his answers: the full text of every skill can be read in the console, read-only, as rich text
and not as raw markdown; the view is a fourth item under This machine; no editing from the page, which prints
the request to give the Controller.

The page receives two more documents, whose agreed shapes are tests/fixtures/console/skills.json (the list)
and skill.json (one skill's files, each as its lines). The rules tested here, on top of every rule of
tests/test_console_page.py, which this file's tests run under (its prelude, its fake DOM that refuses
anything but text, its wired loop):

- The skills library is shared by This machine, Skills and one skill's page. The last also reads
  its own files. Only an open skill refreshes both from the minute poll. No overlapping requests.
  Neither decides the ended line. A skill has a page of its own only where its name is one the
  console gives a skill's text at.
- Counts first; a line opens in place and stays open across a redraw; a document the page does not hold is
  said to be being read and nothing is a nought; any part of either document can be null or missing. On one
  skill's page each file is such a line: SKILL.md open when the page is first shown, the others closed.
- A skill's text is drawn as rich text by the page's own reader, which builds every element itself and puts
  every word in as text: nothing in a skill is ever HTML, a web address is text and never a link, and nothing
  is dropped.
- Nothing on the page changes a skill. In its place are words to say to the Controller, with a Copy that
  gives exactly those words: neither the user's command nor the Controller's.
"""

from __future__ import annotations

import json
import re

import pytest

from routemark import console
from test_console_page import FAKE_DOM, JS_PRELUDE, WIRED, _fixture, _keys_of, _read, node_view, run_node
from test_discover import machine  # noqa: F401  (fixture)

SKILLS_ASKING = "Reading the skills in Routemark's home…"
SKILLS_FAILED = "The console did not answer when asked for this machine's skills. Reload the page to ask again."
NOT_COPIED = "Routemark's skills are not in its home on this machine yet."
SKILL_ASKING = "Reading this skill's files…"
SKILL_FAILED = "The console did not give this skill's files. The page asks again within a minute."
# What the page says `routemark skills install` does, word for word (the fix pass, 2026-10-07): it replaces
# Routemark's copy of its shipped skills whole, and it links nothing until the user has said yes.
INSTALL_DOES = ("This command brings Routemark's copy of its skills up to this version, shows what it would link, and "
                "links nothing without your yes.")

# The three requests, word for word (the brief of the Skills round): each ends in a colon for the user to
# finish, and carries no blank or placeholder.
NEW = "Write a new Routemark skill for this machine, using routemark-skill-building. What it is for:"
SAY_LABEL = "Say this to your Controller, and finish it in your own words"
SAY_BESIDE = ("Your Controller weighs the change against the shipped skill and the guarantees, and nothing is "
              "linked without your yes.")
SAY_COPY_FAILED = "This browser would not copy. The words are selected: press ⌘C."


def change(name: str) -> str:
    return f"Change the Routemark skill {name}, using routemark-skill-building. What I want changed:"


def add_to(name: str) -> str:
    return f"Add to the Routemark skill {name} for this machine, using routemark-skill-building. What I want added:"


def _page(route: str, docs: str = "SKILLED"):
    return node_view(r"""emit(at("%s", %s).page);""" % (route, docs))


INSTALL = {"key": "skills-install", "text": "routemark skills install", "whose": "controller",
           "label": "The Controller's"}


# ---------------------------------------------------------------- the Skills page: its counts


def test_the_skills_page_opens_with_its_counts():
    """Counts first: how many ship with Routemark and the version the copy was taken from, how many were made
    on this machine and how many of them are additions, and one tile per Controller with how many are linked
    into it and how many are not linked or were left alone."""
    page = _page("#skills")
    assert list(page) == ["kind", "asked", "unsaid", "say", "tiles", "install", "shipped", "own"]
    assert page["kind"] == "skills"
    assert page["asked"] == {"state": "held", "said": None,
                             "at": "The skills in Routemark's home were read today, 17:00."}
    assert page["unsaid"] == []
    tiles = page["tiles"]
    assert list(tiles) == ["shipped", "own", "controllers"]
    assert tiles["shipped"] == {"label": "Shipped with Routemark", "figure": "4", "line": "From 0.1.0b21"}
    assert tiles["own"] == {"label": "Made on this machine", "figure": "4", "line": "2 additions · 2 standalone"}
    assert tiles["controllers"] == [
        {"label": "Claude Code", "figure": "7", "empty": None, "dir": "/Users/someone/.claude/skills",
         "line": None, "notLinked": 0, "leftAlone": 0},
        {"label": "Codex", "figure": "5", "empty": None, "dir": "/Users/someone/.codex/skills",
         "line": "1 not linked · 1 left alone", "notLinked": 1, "leftAlone": 1}]
    # Something is not linked, so the one command that links it is offered once, with whose it is as the
    # document says.
    assert page["install"] == {
        "said": ["1 skill is not linked into Codex. " + INSTALL_DOES],
        "commands": [INSTALL]}
    assert page["say"] == {"key": "say:new", "words": NEW, "label": SAY_LABEL, "beside": SAY_BESIDE}


def test_one_of_a_kind_is_said_in_the_singular_and_a_count_that_is_missing_is_not_a_nought():
    out = node_view(r"""
const one = copy(skillsDoc);
one.own.skills = [one.own.skills[0], one.own.skills[2]];
one.controllers[1].not_linked = 2; one.controllers[1].left_alone = 0;
one.controllers[0].not_linked = 1;
const none = copy(skillsDoc);
none.own.skills = [];
none.shipped.taken_from = null;
none.controllers[0].linked = 0;
delete none.controllers[1].linked;
delete none.controllers[1].not_linked;
delete none.controllers[1].dir;
const linked = copy(skillsDoc);
linked.controllers[1].not_linked = 0;
const page = d => at("#skills", Object.assign({}, HELD, {skills: d})).page;
// The document gives no command: the fact is still said, and no sentence points at a command that is not there.
const bare = copy(skillsDoc);
delete bare.install;
const bareAndGone = copy(bare);
bareAndGone.shipped.copied = false;
const hollow = copy(skillsDoc);
hollow.shipped.skills = [];
emit({one: page(one), none: page(none), linked: page(linked).install, bare: page(bare).install,
      bareAndGone: page(bareAndGone).install, hollow: [page(hollow).tiles.shipped, page(hollow).shipped.empty]});
""")
    one, none = out["one"], out["none"]
    assert one["tiles"]["own"]["line"] == "1 addition · 1 standalone"
    assert one["tiles"]["controllers"][1]["line"] == "2 not linked"
    assert one["install"]["said"] == [
        "1 skill is not linked into Claude Code; 2 skills are not linked into Codex. " + INSTALL_DOES]
    assert "figure" not in none["tiles"]["own"]
    assert none["tiles"]["own"]["empty"] == "No skill has been made on this machine yet."
    assert none["tiles"]["shipped"]["line"] == "Version unknown"
    first, second = none["tiles"]["controllers"]
    assert first["figure"] == "0" and first["empty"] is None
    assert second["figure"] is None and second["empty"] == "Link count unknown"
    assert second["line"] == "1 left alone" and second["dir"] is None
    assert out["linked"] is None, "nothing is not linked: the command is not offered"
    assert out["bare"] == {"said": ["1 skill is not linked into Codex."], "commands": []}
    assert out["bareAndGone"] == {"said": [NOT_COPIED], "commands": []}
    # A copy that is there and holds no skill: said as that, and never as a nought.
    tile, card = out["hollow"]
    assert "figure" not in tile and tile["empty"] == "The copy holds none."
    assert card == "Routemark's copy of its skills holds none."


# ---------------------------------------------------------------- the Skills page: the two sources in the library


def test_the_shipped_list_has_a_line_per_skill_with_its_description_and_additions():
    skills = _fixture("skills.json")
    page = _page("#skills")
    shipped = page["shipped"]
    assert (shipped["loaded"], shipped["count"], shipped["empty"]) == (True, "4 skills", None)
    assert shipped["sub"] == "Read-only: an update of Routemark replaces them."
    assert [row["name"] for row in shipped["rows"]] == [s["name"] for s in skills["shipped"]["skills"]]
    first, fix, opencode, setup = shipped["rows"]
    assert first == {
        "key": "shipped/routemark", "where": "shipped", "name": "routemark",
        "description": "Use when the user wants work delegated to another harness, or asks how a delegation is going.",
        "href": "skill-shipped~routemark", "noPage": None,
        "flags": [], "changed": "today, 09:00", "exceptions": [],
        "additions": [], "addsTo": None,
        "files": [{"name": "SKILL.md", "size": "8.6 kB"}, {"name": "RECOMMENDATIONS.md", "size": "11.3 kB"},
                  {"name": "REFERENCE.md", "size": "87.1 kB"},
                  {"name": "examples/python-stdlib-sandboxed/task.toml", "size": "912 B"}],
        "links": [{"controller": "Claude Code", "state": "linked", "tone": "neutral", "why": None},
                  {"controller": "Codex", "state": "linked", "tone": "neutral", "why": None}],
        "notLinkedBecause": None, "check": None,
        "say": {"key": "say:shipped:routemark", "words": add_to("routemark"), "label": SAY_LABEL,
                "beside": SAY_BESIDE}}
    assert fix["additions"] == [{"name": "routemark-fix-extension", "href": "skill-own~routemark-fix-extension"}]
    # A skill left alone in one Controller: said on its line, and its reason is the server's sentence as given.
    assert opencode["additions"][0]["name"] == "routemark-opencode-custom"
    assert opencode["exceptions"] == [
        {"said": "left alone in Codex", "tone": "quiet"}]
    assert opencode["links"][1] == {
        "controller": "Codex", "state": "left alone", "tone": "quiet",
        "why": "a folder of that name is already there, and it is not a link of Routemark's"}
    # A made-here skill that shares its name is no addition to it.
    assert setup["additions"] == [] and setup["key"] == "shipped/routemark-setup"


def test_local_skills_say_what_each_adds_to_when_it_changed_and_where_it_is_linked():
    skills = _fixture("skills.json")
    page = _page("#skills")
    own = page["own"]
    assert (own["loaded"], own["count"], own["empty"]) == (True, "4 skills", None)
    assert own["sub"] == "An update of Routemark never touches them."
    # "Changed" is the file's own date: said once on the card, in plain words.
    assert own["note"] == ("“Changed” is the date on a skill's files. Nothing records who changed a "
                           "skill, or why.")
    custom, extension, notes, setup = own["rows"]
    assert [(r["name"], r["changed"], r["flags"]) for r in own["rows"]] == [
        ("routemark-opencode-custom", "yesterday, 18:30", []),
        ("routemark-fix-extension", "20 Sep, 11:05", ["Skill check failed"]),
        ("release-notes", "22 Sep, 08:00", []),
        ("routemark-setup", "21 Sep, 16:45", ["Name conflict"])]
    assert extension["addsTo"]["name"] == "routemark-fix"
    assert all(len(r["links"]) == 2 and all(link["state"] == "linked" for link in r["links"])
               for r in (custom, extension))
    assert custom["addsTo"] == {"name": "routemark-opencode", "href": "skill-shipped~routemark-opencode"}
    assert custom["href"] == "skill-own~routemark-opencode-custom" and custom["flags"] == []
    assert custom["say"]["words"] == change("routemark-opencode-custom")
    # Every command it names is one this version has; or what the check found, each as file, line, the
    # line's text and why.
    assert custom["check"] == {"said": "Every command it names is one this version has: 2 command lines read.",
                               "failures": []}
    assert notes["check"]["said"] == "Every command it names is one this version has: 1 command line read."
    assert extension["check"] == {
        "said": "The check found 1 thing wrong. It read 3 command lines.",
        "failures": [{"where": "SKILL.md, line 14", "words": "routemark delegate --tasks task.toml",
                      "why": "--tasks is not an option of `routemark delegate`."}]}
    # A description shaped like markup is a description.
    assert extension["description"].startswith("<img src=x onerror=alert(1)> Read with routemark-fix")
    # One not linked into a Controller says which, on its line.
    assert notes["exceptions"] == [{"said": "not linked into Codex", "tone": "waiting"}]
    assert notes["links"][1] == {"controller": "Codex", "state": "not linked", "tone": "waiting", "why": None}
    # A made-here skill sharing a shipped skill's name: a line of its own, with a key and an address of its
    # own, the server's reason as given, and its check, which the server gives it as it gives any other's.
    assert setup["key"] == "own/routemark-setup" and setup["href"] == "skill-own~routemark-setup"
    assert setup["addsTo"] is None and setup["links"] == [] and setup["exceptions"] == []
    assert setup["notLinkedBecause"] == skills["own"]["skills"][3]["not_linked_because"]
    assert setup["check"] == {"said": "Every command it names is one this version has: 1 command line read.",
                              "failures": []}
    assert setup["say"]["words"] == change("routemark-setup")
    keys = [row["key"] for row in page["shipped"]["rows"] + own["rows"]]
    assert len(keys) == len(set(keys)) == 8, "each line has a key of its own"


def test_what_a_check_says_when_it_read_nothing_or_holds_no_count():
    out = node_view(r"""
function check(c) {
  const d = copy(skillsDoc);
  d.own.skills[0].check = c;
  return at("#skills", Object.assign({}, HELD, {skills: d})).page.own.rows[0].check;
}
emit([check({checked: 0, failures: []}), check({failures: []}), check({checked: 4}),
      check({checked: 1, failures: [{why: "No name."}, {file: "REPORT.md", line: 2, text: "x", why: "y"}, 7]}),
      check(null), check({checked: 2, failures: [{file: "SKILL.md", line: 3, text: "x", why: "y"}]}),
      check({failures: [{file: "SKILL.md", line: 3, text: "x", why: "y"}]})]);
""")
    assert out[0] == {"said": "The check read no routemark command in it.", "failures": []}
    assert out[1] == {"said": "Every command it names is one this version has.", "failures": []}
    assert out[2] == {"said": "What the check found is not in the console's answer.", "failures": []}
    # A skill the console could not check (it says why among what it could not say) has a null check.
    assert out[4] == {"said": "The console's answer holds no check of this skill.", "failures": []}
    # What it found is counted as things wrong, never as lines: two can be on one line.
    assert out[5]["said"] == "The check found 1 thing wrong. It read 2 command lines."
    assert out[6]["said"] == "The check found 1 thing wrong."
    assert out[3] == {"said": "The check found 2 things wrong. It read 1 command line.",
                      "failures": [{"where": "a file the answer does not name", "words": None, "why": "No name."},
                                   {"where": "REPORT.md, line 2", "words": "x", "why": "y"}]}


def test_a_skill_whose_name_is_not_a_bare_token_has_a_line_and_no_address():
    """Its page would need its name in the address, and an address is a bare token: the line opens in place,
    says so, and leads nowhere."""
    out = node_view(FAKE_DOM + r"""
const d = copy(skillsDoc);
d.own.skills[2].name = "release notes";
d.own.skills[3].name = null;
d.shipped.skills[0].additions = ["an addition/with a slash", "ok-custom"];
d.shipped.skills[1].name = "..";
const docs = Object.assign({}, HELD, {skills: d});
const page = at("#skills", docs).page;
mod.draw(at("#skills", docs));
const links = [];
walk(hosts["view"], n => { if (n.tagName === "A") links.push(n.attributes.href); });
emit({spaced: page.own.rows[2], nameless: page.own.rows[3], additions: page.shipped.rows[0].additions, links,
      dots: [page.shipped.rows[1].name, page.shipped.rows[1].href, page.shipped.rows[1].noPage],
      texts: textsOf(hosts["view"])});
""")
    spaced, nameless = out["spaced"], out["nameless"]
    assert (spaced["name"], spaced["href"]) == ("release notes", None)
    assert spaced["noPage"] == "Its name cannot be written in this page's address, so it has no page of its own here."
    assert spaced["say"]["words"] == change("release notes")
    assert (nameless["name"], nameless["href"], nameless["say"]) == ("not recorded", None, None)
    assert nameless["noPage"] is None
    assert out["dots"] == ["..", None, spaced["noPage"]]
    assert out["additions"] == [{"name": "an addition/with a slash", "href": None},
                                {"name": "ok-custom", "href": "skill-own~ok-custom"}]
    assert spaced["noPage"] in out["texts"] and "an addition/with a slash" in out["texts"]
    assert all(href.startswith("#") and " " not in href and "/" not in href for href in out["links"])


def test_a_skill_has_a_page_of_its_own_only_where_its_name_is_one_the_console_gives_its_text_at():
    """The console gives a skill's text at a name of letters, digits, dot, dash and underscore, at most 80 of
    them, not starting with a dot (`console.A_SKILL_NAME`), and lists every other skill with a line saying it
    cannot show its text on this page. The page's pattern for a name in an address is that one, so it offers
    no "Read it" that leads to "the console has no skill named ...". A skill outside it keeps its line and its
    request, and says it has no page of its own."""
    names = [".parked", "old~release-notes", "n" * 81, "n" * 80, "a.b_c-d", "..", "naïve", "semi;colon", "-dash",
             "_under", "release notes"]
    out = node_view(r"""
const names = %s;
const d = copy(skillsDoc);
d.own.skills = names.map(name => Object.assign(copy(skillsDoc.own.skills[2]), {name}));
const rows = at("#skills", Object.assign({}, HELD, {skills: d})).page.own.rows;
emit({rows: rows.map(r => [r.name, r.href, r.noPage, r.say.words]),
      routes: names.map(name => mod.parseRoute("#skill-own~" + name).name)});
""" % json.dumps(names))
    no_page = "Its name cannot be written in this page's address, so it has no page of its own here."
    assert [name for name, _, _, _ in out["rows"]] == names
    for (name, href, said, words), route in zip(out["rows"], out["routes"]):
        fits = console.A_SKILL_NAME.fullmatch(name) is not None
        assert href == ("skill-own~" + name if fits else None), name
        assert said == (None if fits else no_page), name
        assert words == change(name), "it keeps its line and its request"
        assert route == ("skill" if fits else "missing"), name
    assert [name for name in names if console.A_SKILL_NAME.fullmatch(name)] == ["n" * 80, "a.b_c-d", "-dash", "_under"]
    # One rule, written once on each side: the page's pattern holds the console's own, character for character.
    assert console.A_SKILL_NAME.pattern in _read("console.js")


def test_skills_opens_with_counts_then_review_then_one_library():
    skills = _fixture("skills.json")
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#skills", SKILLED));
const view = hosts.view;
const folds = withClass(view, "skills-item");
const links = [];
walk(view, n => { if (n.tagName === "A") links.push(n.attributes.href); });
const lines = {};
for (const f of folds) lines[f.getAttribute("data-open")] = textsOf(f.children[0]);
emit({first: view.children.map(c => c.classes[1]), labels: headings(withClass(view,"skills-summary")[0],"H2"), h1: headings(view, "H1"),
      h2: headings(view, "H2"), closed: withClass(view,"fold").every(f => !f.open && f.tagName === "DETAILS" &&
          f.children[0].tagName === "SUMMARY"), links, lines, texts: textsOf(view), codes: codes(view),
      dateHidden: hosts.window.hidden, promptHidden: withClass(view, "skills-prompt")[0].hidden,
      pills: withClass(view, "pill").map(q => q.textContent), imgs: made.filter(el => el.tagName === "IMG").length});
""")
    assert out["first"] == ["skills-summary", "skills-review", "skills-library", "machine-details"]
    assert out["closed"] and out["dateHidden"] and out["promptHidden"]
    assert out["h1"] == ["Skills"] and out["h2"] == out["labels"] + ["Skill library"]
    assert out["labels"] == ["Shipped with Routemark", "Made on this machine", "Claude Code", "Codex"]
    lines = out["lines"]
    assert list(lines) == ["skills/" + kind + "/" + row["name"]
                           for kind in ("shipped", "own") for row in skills[kind]["skills"]]
    assert lines["skills/shipped/routemark-opencode"] == [
        "routemark-opencode", "Use before delegating through OpenCode, and when OpenCode misbehaves.",
        "Shipped", "Claude Code", "Linked", "Codex", "Left alone"]
    assert lines["skills/own/routemark-opencode-custom"] == [
        "routemark-opencode-custom", skills["own"]["skills"][0]["description"], "Addition", "to routemark-opencode",
        "Claude Code", "Linked", "Codex", "Linked"]
    assert lines["skills/own/release-notes"][-5:] == ["Made here", "Claude Code", "Linked", "Codex", "Not linked"]
    assert "Skill check failed" in lines["skills/own/routemark-fix-extension"]
    assert "Name conflict" in lines["skills/own/routemark-setup"]
    assert "Name conflict" not in lines["skills/shipped/routemark-setup"]
    texts = out["texts"]
    for words in ("4", "From 0.1.0b21", "2 additions · 2 standalone", "7", "5", "4 skills to review",
                  "1 not linked · 1 left alone", "/Users/someone/.codex/skills",
                  "Read-only: an update of Routemark replaces them.", "An update of Routemark never touches them.",
                  "“Changed” is the date on a skill's files. Nothing records who changed a skill, or why.",
                  # Opened: the description in full, the files with their sizes, each Controller's state.
                  skills["own"]["skills"][1]["description"], "REFERENCE.md", "87.1 kB",
                  "examples/python-stdlib-sandboxed/task.toml", "912 B", "Changed today, 09:00, by the date on its files.",
                  "a folder of that name is already there, and it is not a link of Routemark's",
                  skills["own"]["skills"][3]["not_linked_because"],
                  # What the check found: file, line, the line's text, and why.
                  "The check found 1 thing wrong. It read 3 command lines.", "SKILL.md, line 14",
                  "routemark delegate --tasks task.toml", "--tasks is not an option of `routemark delegate`.",
                  "Every command it names is one this version has: 2 command lines read.",
                  "1 skill is not linked into Codex. " + INSTALL_DOES,
                  "The Controller's", "The skills in Routemark's home were read today, 17:00.",
                  SAY_LABEL, SAY_BESIDE, NEW, add_to("routemark-fix"), change("routemark-fix-extension")):
        assert words in texts, words
    assert out["imgs"] == 0, "a description shaped like markup made a picture"
    # Each skill has a way to its own page, and each addition leads to what it adds to and back.
    for skill in skills["shipped"]["skills"]:
        assert out["links"].count("#skill-shipped~" + skill["name"]) >= 1, skill["name"]
    for skill in skills["own"]["skills"]:
        assert "#skill-own~" + skill["name"] in out["links"], skill["name"]
    assert out["links"].count("#skill-shipped~routemark-opencode") == 2
    assert out["links"].count("#skill-own~routemark-opencode-custom") == 2
    assert texts.count("Read full skill →") == 8
    # The one command on the page is the document's own, drawn as a command; a check's line of text is text.
    assert out["codes"] == ["routemark skills install"]
    assert set(out["pills"]) == {"linked", "left alone", "not linked"}


def test_skill_filters_and_review_shortcuts_open_the_right_copy_without_changing_the_document():
    out = node_view(FAKE_DOM + r"""
const before = JSON.stringify(SKILLED);
mod.draw(at("#skills", SKILLED));
const parts = key => withClass(hosts.view, "skills-" + key);
const picker = withClass(hosts.view, "window-pick")[0].children[0];
const visible = () => parts("item").filter(n => !n.hidden);
function show(value) {
  picker.value = value;
  picker.listeners.change[0]();
  return visible().map(n => n.getAttribute("data-open"));
}
const counts = ["all", "own", "review", "shipped"].map(k => show(k).length);
const request = parts("request")[0];
request.click();
const shown = [request.getAttribute("aria-expanded"), parts("prompt")[0].hidden];
request.click();
const shortcut = parts("jump").find(b => b.textContent === "routemark-setup");
shortcut.click();
const chosen = visible().find(n => n.open);
const focused = chosen.children[0] === document.activeElement;
const detail = textsOf(chosen.children[1]);
const review = picker.value;
mod.draw(at("#skill-" + SKILL_KEY, SKILLED));
const hidden = hosts.window.hidden;
mod.draw(at("#skills", SKILLED));
const back = [visible().length, visible().filter(n=>n.open).map(n=>n.getAttribute("data-open"))];
mod.draw(at("#controllers", SKILLED));
emit({counts, shown, closed:request.getAttribute("aria-expanded"), focused, review, detail, back,
      hidden, restored:!hosts.window.hidden, unchanged:JSON.stringify(SKILLED) === before});
""")
    assert out["counts"] == [8, 4, 4, 4] and out["review"] == "review"
    assert out["shown"] == ["true", False] and out["closed"] == "false"
    assert out["focused"] and out["back"] == [4, ["skills/own/routemark-setup"]]
    assert out["detail"][0] == "Controllers" and "already called" in out["detail"][1]
    assert out["hidden"] and out["restored"] and out["unchanged"]


def test_skill_review_counts_each_skill_once_and_never_infers_missing_links_or_a_command():
    out = node_view(FAKE_DOM + r"""
const d = copy(skillsDoc);
const failure = d.own.skills[1].check.failures[0];
d.own.skills = [d.own.skills[0]];
d.shipped.skills = [d.shipped.skills[0]];
d.controllers.forEach(c => Object.assign(c, {linked:2, not_linked:0, left_alone:0}));
function snapshot() {
  mod.draw(at("#skills", {...SKILLED, skills:copy(d)}));
  const view = hosts.view;
  const review = withClass(view, "skills-review")[0];
  const row = withClass(view, "skills-item")[1];
  return {title:review ? textsOf(review.children[0].children[0]) : [], commands:codes(view),
          shortcuts:withClass(view, "skills-jump").map(b => b.textContent),
          links:withClass(row, "skills-state").map(n => n.textContent),
          allLinked:textsOf(view).filter(t => t === "All skills linked").length};
}
const healthy = snapshot();
d.own.skills[0].links.pop();
const partial = snapshot();
d.own.skills[0].check.failures = [failure, failure];
d.own.skills[0].links.push({controller:"Codex", state:"left alone", why:"A folder is there."});
Object.assign(d.controllers[1], {linked:1, left_alone:1});
const combined = snapshot();
d.own.skills[0].links[1].state = "not linked";
Object.assign(d.controllers[1], {left_alone:0, not_linked:1});
emit({healthy, partial, combined, missing:snapshot()});
""")
    assert out["healthy"]["allLinked"] == 2 and not out["healthy"]["title"]
    assert out["partial"]["allLinked"] == 1 and out["partial"]["links"] == ["Linked", "Unknown"]
    assert out["combined"]["title"] == ["1 skill to review", "1 left alone in Codex · 1 skill check failed"]
    assert out["combined"]["shortcuts"] == ["routemark-opencode-custom"]
    assert out["combined"]["commands"] == [] and out["missing"]["commands"] == ["routemark skills install"]
    assert out["missing"]["title"] == ["1 skill to review", "1 not linked to Codex · 1 skill check failed"]


def test_nothing_on_the_skills_pages_changes_a_skill_and_no_word_says_the_reader_can():
    """The library can filter and reveal requests. It has no editor and makes no changes."""
    out = node_view(FAKE_DOM + r"""
const seen = {};
for (const route of ["#skills", "#skill-" + SKILL_KEY, "#machine"]) {
  mod.draw(at(route, SKILLED));
  const view = hosts["view"];
  const tags = {};
  walk(view, n => { if (n.nodeType === 1) tags[n.tagName] = true; });
  const buttons = [];
  walk(view, n => { if (n.tagName === "BUTTON") buttons.push(n.classes.join(" ")); });
  seen[route] = {tags: Object.keys(tags), buttons, text: view.textContent};
}
emit(seen);
""")
    for route, seen in out.items():
        for tag in ("INPUT", "TEXTAREA", "FORM"):
            assert tag not in seen["tags"], (route, tag)
        assert ("SELECT" in seen["tags"]) == (route != "#machine")
        allowed = {"copy", "skills-request", "skills-jump"} if route == "#skills" else {"copy", "tile-jump"}
        if route.startswith("#skill-"):
            allowed = {"copy", "skills-request", "reader-file", "reader-section", "reader-top"}
        assert set(seen["buttons"]) <= allowed, route
        assert not re.search(r"\b(edit|edits|edited|editing|modify|modified|configure|configured)\b", seen["text"],
                             re.I), route
    js = _read("console.js")
    assert not re.search(r"\b(edit|modify|configure)\b", js, re.I), "a word the page never says of the reader"


# ---------------------------------------------------------------- the copy is not there; the document is not held


def test_when_the_copy_is_not_in_the_home_the_page_says_so_with_the_command_and_nothing_is_a_nought():
    out = node_view(FAKE_DOM + r"""
const d = copy(skillsDoc);
d.shipped = {copied: false, taken_from: null, stale: null, skills: []};
d.own.skills = [];
d.controllers = [{name: "Claude Code", dir: "/Users/someone/.claude/skills", linked: 0, not_linked: 0, left_alone: 0}];
const docs = Object.assign({}, HELD, {skills: d});
const page = at("#skills", docs).page;
mod.draw(at("#skills", docs));
const skills = textsOf(hosts["view"]);
const skillsCodes = codes(hosts["view"]);
mod.draw(at("#machine", docs));
let tileNode = null;
walk(hosts["view"], n => { if (n.classes && n.classes.includes("tile-skills")) tileNode = n; });
const withOne = copy(d);
withOne.own.skills = [skillsDoc.own.skills[2]];
emit({page, skills, skillsCodes, machine: at("#machine", docs).page.tiles.skills, tile: textsOf(tileNode),
      withOwn: at("#machine", Object.assign({}, HELD, {skills: withOne})).page.tiles.skills});
""")
    page = out["page"]
    command = dict(INSTALL)
    assert page["install"] == {
        "said": [NOT_COPIED + " " + INSTALL_DOES],
        "commands": [command]}
    assert page["tiles"]["shipped"] == {"label": "Shipped with Routemark", "empty": "Not in Routemark's home yet."}
    assert page["shipped"]["rows"] == [] and page["shipped"]["count"] is None
    assert page["shipped"]["empty"] == NOT_COPIED and not page["shipped"]["copied"]
    assert "Set up your Routemark skills" in out["skills"] and "Skill library" not in out["skills"]
    assert page["tiles"]["controllers"][0]["figure"] == "0"
    assert page["own"]["empty"] == "No skill has been made on this machine yet."
    assert page["unsaid"] == [], "that the copy is not there is said once, and not as something unread"
    assert out["skillsCodes"] == ["routemark skills install"], "the command is offered once"
    for texts in (out["skills"], out["tile"]):
        assert not [t for t in texts if re.search(r"(^|\s)0(\s|$)|\b0 (skill|addition|shipped|made)", t)], texts
    assert out["machine"] == {"loaded": True, "label": "Skills", "side": None, "notes": [],
                              "empty": "Routemark's skills are not in its home yet.",
                              "jump": {"href": "skills", "label": "Skills"}}
    assert out["withOwn"]["notes"] == ["1 skill was made on this machine."]


def test_a_stale_copy_says_the_servers_sentence_and_its_command_once():
    """`shipped.stale` is the server's own sentence, shown as given, with its command drawn as the page draws
    that command today. With something not linked too, the one command is still offered once."""
    out = node_view(FAKE_DOM + r"""
const STALE = "Routemark's copy of its skills in /Users/someone/.routemark/skills/shipped was taken from 0.1.0b20, " +
  "and 0.1.0b21 is installed, so a Controller is reading that release's guidance. Run `routemark skills install` " +
  "to bring it up to this version.";
function shown(change) {
  const d = copy(skillsDoc);
  change(d);
  const docs = Object.assign({}, HELD, {skills: d});
  mod.draw(at("#skills", docs));
  return {install: at("#skills", docs).page.install, codes: codes(hosts["view"]), texts: textsOf(hosts["view"])};
}
emit({STALE,
  both: shown(d => { d.shipped.stale = {said: STALE, command: "routemark skills install", whose: "the Controller's"}; }),
  alone: shown(d => { d.shipped.stale = {said: STALE, command: "routemark skills install", whose: "you, in person"};
                      d.controllers[1].not_linked = 0; }),
  other: shown(d => { d.shipped.stale = {said: STALE, command: "routemark skills install --yes", whose: "the Controller's"}; }),
  bare: shown(d => { d.shipped.stale = {said: STALE}; d.controllers[1].not_linked = 0; }),
  odd: shown(d => { d.shipped.stale = "text"; d.controllers[1].not_linked = 0; })});
""")
    stale = out["STALE"]
    linking = "1 skill is not linked into Codex. " + INSTALL_DOES
    assert out["both"]["install"]["said"] == [stale, linking]
    assert out["both"]["codes"] == ["routemark skills install"], "the same command, offered once"
    assert stale in out["both"]["texts"], "the server's sentence, whole and as given"
    assert out["alone"]["install"] == {"said": [stale], "commands": [
        {"key": "skills-stale", "text": "routemark skills install", "whose": "person",
         "label": "Yours, in person, in a terminal of your own"}]}
    assert out["other"]["codes"] == ["routemark skills install --yes", "routemark skills install"]
    # A sentence with no command of its own gets the document's one command for the copy.
    assert out["bare"]["install"] == {"said": [stale], "commands": [INSTALL]}
    assert out["odd"]["install"] is None


def test_until_the_list_of_skills_comes_the_page_says_it_is_being_read_and_states_nothing_as_a_nought():
    out = node_view(FAKE_DOM + r"""
const failed = Object.assign({skills: false}, HELD);
function drawn(route, docs) { mod.draw(at(route, docs)); return textsOf(hosts["view"]); }
emit({asking: at("#skills", HELD).page, failed: at("#skills", failed).page,
      askingTexts: drawn("#skills", HELD), failedTexts: drawn("#skills", failed), nothingTexts: drawn("#skills", {}),
      machineAsking: at("#machine", HELD).page.tiles.skills, machineFailed: at("#machine", failed).page.tiles.skills,
      machineHeld: at("#machine", SKILLED).page.tiles.skills});
""")
    asking, failed = out["asking"], out["failed"]
    assert asking["asked"] == {"state": "asking", "said": SKILLS_ASKING, "at": None}
    assert failed["asked"] == {"state": "failed", "said": SKILLS_FAILED, "at": None}
    # A card whose list did not come says so, and is not said to be being read.
    unanswered = "The console did not answer, so none is shown."
    for page, said, card_says in ((asking, "Reading the skills…", None),
                                  (failed, "The console did not answer.", unanswered)):
        tiles = page["tiles"]
        assert tiles["shipped"] == {"loaded": True, "label": "Shipped with Routemark", "side": None, "notes": [],
                                    "empty": said, "jump": None}
        assert tiles["own"] == {"loaded": True, "label": "Made on this machine", "side": None, "notes": [],
                                "empty": said, "jump": None}
        assert tiles["controllers"] == [] and page["install"] is None and page["unsaid"] == []
        for card in (page["shipped"], page["own"]):
            assert (card["loaded"], card["rows"], card["count"], card["empty"]) == (False, [], None, card_says)
        # The request for a new skill needs no document.
        assert page["say"]["words"] == NEW
    assert SKILLS_ASKING in out["askingTexts"] and SKILLS_FAILED in out["failedTexts"]
    assert out["failedTexts"].count(SKILLS_FAILED) == 1 and "Reading the records…" not in out["failedTexts"]
    assert out["askingTexts"].count(SKILLS_ASKING) == 1 and "Skill library" not in out["askingTexts"]
    for texts in (out["askingTexts"], out["failedTexts"], out["nothingTexts"]):
        assert not [t for t in texts if re.search(r"\d", t)], "a figure with no document behind it"
        assert NEW in texts
    assert out["machineAsking"] == {"loaded": True, "label": "Skills", "side": None, "notes": [],
                                    "empty": "Reading the skills…", "jump": {"href": "skills", "label": "Skills"}}
    assert out["machineFailed"]["empty"] == "The console did not answer."
    # The overview's tile: how many shipped and how many made on this machine, leading to the Skills page.
    assert out["machineHeld"] == {"loaded": True, "label": "Skills", "figure": "8", "review": 4, "side": None,
                                  "line": "4 shipped with Routemark · 4 made on this machine", "notes": [],
                                  "jump": {"href": "skills", "label": "Skills"}}


def test_what_the_list_of_skills_could_not_say_is_said_and_a_part_that_is_not_there_is_named():
    out = node_view(FAKE_DOM + r"""
const d = copy(skillsDoc);
d.could_not_say = ["The skill release-notes could not be read (PermissionError).", 7, ""];
d.shipped.skills = null;
delete d.own;
d.controllers = "none";
const docs = Object.assign({}, HELD, {skills: d});
const page = at("#skills", docs).page;
mod.draw(at("#skills", docs));
emit({page, texts: textsOf(hosts["view"]), machine: at("#machine", docs).page.tiles.skills});
""")
    page = out["page"]
    assert page["unsaid"] == [
        "The skill release-notes could not be read (PermissionError).",
        "The console's answer does not say which skills ship with Routemark, so none of them is shown.",
        "The console's answer does not say which skills were made on this machine, so none of them is shown.",
        "The console's answer does not say which Controllers the skills are linked into."]
    for line in page["unsaid"]:
        assert line in out["texts"]
    assert page["tiles"]["shipped"]["empty"] == "The console's answer does not say."
    assert page["tiles"]["own"]["empty"] == "The console's answer does not say."
    assert "figure" not in page["tiles"]["shipped"] and "figure" not in page["tiles"]["own"]
    assert page["tiles"]["controllers"] == []
    assert out["machine"]["empty"] == "The console's answer does not say which skills are here."


# ---------------------------------------------------------------- any part can be missing; every field is read


ODD = r"""
const odd = [null, undefined, 7, "text", [], {}, [null], [7, "x", {}], {a: 1}, true];
const bad = [];
let drawn = 0;
function put(doc, path, value) {
  let at_ = doc;
  for (const step of path.slice(0, -1)) at_ = at_[step];
  if (value === undefined) delete at_[path[path.length - 1]]; else at_[path[path.length - 1]] = value;
}
function look(path, value, route, docs) {
  try {
    const v = at(route, docs);
    const text = JSON.stringify(v);
    if (text !== JSON.stringify(JSON.parse(text)) || /undefined|\[object Object\]|NaN/.test(text)) {
      bad.push([path.join("."), JSON.stringify(value), route, "the view"]);
    }
    mod.draw(v);
    drawn += 1;
    if (/undefined|\[object Object\]|NaN/.test(hosts["view"].textContent)) {
      bad.push([path.join("."), JSON.stringify(value), route, "the drawing"]);
    }
  } catch (error) {
    bad.push([path.join("."), JSON.stringify(value), route, String(error && error.stack)]);
  }
}
"""


def test_any_part_of_the_list_of_skills_can_be_null_or_missing_and_the_pages_still_draw():
    out = node_view(FAKE_DOM + ODD + r"""
const paths = [["now"], ["install"], ["install", "command"], ["install", "whose"], ["shipped"], ["shipped", "copied"],
  ["shipped", "taken_from"], ["shipped", "stale"], ["shipped", "skills"], ["shipped", "skills", 2],
  ["shipped", "skills", 2, "name"], ["shipped", "skills", 2, "description"], ["shipped", "skills", 2, "files"],
  ["shipped", "skills", 2, "files", 0], ["shipped", "skills", 2, "files", 0, "name"],
  ["shipped", "skills", 2, "files", 0, "bytes"], ["shipped", "skills", 2, "changed"],
  ["shipped", "skills", 2, "additions"], ["shipped", "skills", 2, "additions", 0], ["shipped", "skills", 2, "links"],
  ["shipped", "skills", 2, "links", 1], ["shipped", "skills", 2, "links", 1, "controller"],
  ["shipped", "skills", 2, "links", 1, "state"], ["shipped", "skills", 2, "links", 1, "why"],
  ["own"], ["own", "skills"], ["own", "skills", 1], ["own", "skills", 1, "name"], ["own", "skills", 1, "description"],
  ["own", "skills", 1, "adds_to"], ["own", "skills", 3, "not_linked_because"], ["own", "skills", 1, "files"],
  ["own", "skills", 1, "changed"], ["own", "skills", 1, "links"], ["own", "skills", 1, "check"],
  ["own", "skills", 1, "check", "checked"], ["own", "skills", 1, "check", "failures"],
  ["own", "skills", 1, "check", "failures", 0], ["own", "skills", 1, "check", "failures", 0, "file"],
  ["own", "skills", 1, "check", "failures", 0, "line"], ["own", "skills", 1, "check", "failures", 0, "text"],
  ["own", "skills", 1, "check", "failures", 0, "why"],
  ["controllers"], ["controllers", 1], ["controllers", 1, "name"], ["controllers", 1, "dir"],
  ["controllers", 1, "linked"], ["controllers", 1, "not_linked"], ["controllers", 1, "left_alone"], ["could_not_say"]];
for (const path of paths) {
  for (const value of odd) {
    const d = copy(skillsDoc);
    put(d, path, value);
    for (const docs of [Object.assign({}, HELD, {skills: d}), {skills: d}]) {
      for (const route of ["#skills", "#machine"]) look(path, value, route, docs);
    }
  }
}
emit({bad: bad.slice(0, 8), count: bad.length, drawn, paths: paths.length});
""")
    assert out["count"] == 0, out["bad"]
    assert out["drawn"] == out["paths"] * 10 * 2 * 2 and out["paths"] == 50


def test_any_part_of_one_skills_document_can_be_null_or_missing_and_its_page_still_draws():
    out = node_view(FAKE_DOM + ODD + r"""
const paths = [["where"], ["name"], ["files"], ["files", 0], ["files", 0, "name"], ["files", 0, "bytes"],
  ["files", 0, "cut"], ["files", 0, "lines"], ["files", 0, "lines", 0], ["files", 0, "lines", 7],
  ["files", 1, "lines", 1], ["could_not_say"]];
for (const path of paths) {
  for (const value of odd) {
    const d = copy(skillDoc);
    put(d, path, value);
    for (const docs of [Object.assign({}, HELD, {skill: {[SKILL_KEY]: d}}), {skill: {[SKILL_KEY]: d}}]) {
      look(path, value, "#skill-" + SKILL_KEY, docs);
    }
  }
}
for (const held of odd.concat([false, 0, ""])) look(["the document"], held, "#skill-" + SKILL_KEY, {skill: {[SKILL_KEY]: held}});
emit({bad: bad.slice(0, 8), count: bad.length, drawn});
""")
    assert out["count"] == 0, out["bad"]
    assert out["drawn"] == 12 * 10 * 2 + 13


SKILLS_FIELDS = r"""
const changes = {
  "now": d => { d.now = "2026-09-23T10:00:00+00:00"; },
  "could_not_say": d => { d.could_not_say = ["A thing could not be read."]; },
  "install.command": d => { d.install.command = "routemark skills install --yes"; },
  "install.whose": d => { d.install.whose = "you, in person"; },
  "shipped.copied": d => { d.shipped.copied = false; },
  "shipped.taken_from": d => { d.shipped.taken_from = "0.1.0b20"; },
  "shipped.stale": d => { d.shipped.stale = {said: "The copy is another release's.", command: "routemark skills install",
                                             whose: "the Controller's"}; },
  "shipped.skills": d => { d.shipped.skills.pop(); },
  "own.skills": d => { d.own.skills.pop(); },
  "skill.name": d => { d.shipped.skills[0].name = "another"; },
  "skill.description": d => { d.shipped.skills[0].description = "Another description."; },
  "skill.files": d => { d.shipped.skills[0].files.pop(); },
  "skill.changed": d => { d.shipped.skills[0].changed = "2026-09-20T09:00:00+00:00"; },
  "skill.additions": d => { d.shipped.skills[0].additions = ["another-custom"]; },
  "skill.links": d => { d.shipped.skills[0].links.pop(); },
  "file.name": d => { d.shipped.skills[0].files[1].name = "ANOTHER.md"; },
  "file.bytes": d => { d.shipped.skills[0].files[1].bytes = 5; },
  "link.controller": d => { d.shipped.skills[0].links[1].controller = "Another"; },
  "link.state": d => { d.shipped.skills[0].links[1].state = "not linked"; },
  "link.why": d => { d.shipped.skills[2].links[1].why = "another reason"; },
  "own.adds_to": d => { d.own.skills[2].adds_to = "routemark"; },
  "own.not_linked_because": d => { d.own.skills[3].not_linked_because = "Another reason."; },
  "own.check": d => { d.own.skills[0].check = null; },
  "check.checked": d => { d.own.skills[0].check.checked = 5; },
  "check.failures": d => { d.own.skills[1].check.failures = []; },
  "failure.file": d => { d.own.skills[1].check.failures[0].file = "REPORT.md"; },
  "failure.line": d => { d.own.skills[1].check.failures[0].line = 2; },
  "failure.text": d => { d.own.skills[1].check.failures[0].text = "routemark another"; },
  "failure.why": d => { d.own.skills[1].check.failures[0].why = "Another reason."; },
  "controllers": d => { d.controllers.pop(); },
  "controller.name": d => { d.controllers[1].name = "Another"; },
  "controller.dir": d => { d.controllers[1].dir = "/another/skills"; },
  "controller.linked": d => { d.controllers[1].linked = 6; },
  "controller.not_linked": d => { d.controllers[1].not_linked = 2; },
  "controller.left_alone": d => { d.controllers[1].left_alone = 2; },
};
function shown(d) { return JSON.stringify(at("#skills", Object.assign({}, HELD, {skills: d})).page); }
"""


def test_each_field_of_the_list_of_skills_changes_what_the_page_shows():
    """The proof, field by field, as for the other documents: a field the page names and does not use fails
    here, and so does a field the agreed shape gains that this test does not change."""
    out = node_view(SKILLS_FIELDS + r"""
const base = shown(skillsDoc);
const moved = {};
for (const name of Object.keys(changes)) { const d = copy(skillsDoc); changes[name](d); moved[name] = shown(d) !== base; }
emit(moved);
""")
    assert {name: changed for name, changed in out.items() if not changed} == {}, "a field that changes nothing"
    skills = _fixture("skills.json")
    shipped, own = skills["shipped"]["skills"], skills["own"]["skills"]
    files = [f for s in shipped + own for f in s["files"]]
    links = [link for s in shipped + own for link in s["links"]]
    checks = [s["check"] for s in own]
    sent = {"now", "could_not_say", "controllers"} | {f"install.{key}" for key in skills["install"]} \
        | {f"shipped.{key}" for key in skills["shipped"]} | {f"own.{key}" for key in skills["own"]} \
        | {f"skill.{key}" for key in _keys_of(shipped)} | {f"own.{key}" for key in _keys_of(own) - _keys_of(shipped)} \
        | {f"file.{key}" for key in _keys_of(files)} | {f"link.{key}" for key in _keys_of(links)} \
        | {f"check.{key}" for key in _keys_of(checks)} \
        | {f"failure.{key}" for key in _keys_of([f for c in checks for f in c["failures"]])} \
        | {f"controller.{key}" for key in _keys_of(skills["controllers"])}
    assert sent == set(out) and set(skills) == {"now", "install", "shipped", "own", "controllers", "could_not_say"}, \
        "a field of the agreed shape this test does not change"
    assert _keys_of(own) >= _keys_of(shipped) - {"additions"}


def test_each_field_of_one_skills_document_changes_what_its_page_shows():
    out = node_view(r"""
function shown(d) { return JSON.stringify(at("#skill-" + SKILL_KEY, Object.assign({}, HELD, {skill: {[SKILL_KEY]: d}})).page); }
const changes = {
  "where": d => { d.where = "shipped"; },
  "name": d => { d.name = "another"; },
  "could_not_say": d => { d.could_not_say = ["A file could not be read."]; },
  "files": d => { d.files.pop(); },
  "file.name": d => { d.files[1].name = "notes.md"; },
  "file.bytes": d => { d.files[1].bytes = 22; },
  "file.cut": d => { d.files[1].cut = true; },
  "file.lines": d => { d.files[1].lines.push("more = 1"); },
};
const base = shown(skillDoc);
const moved = {};
for (const name of Object.keys(changes)) { const d = copy(skillDoc); changes[name](d); moved[name] = shown(d) !== base; }
emit(moved);
""")
    assert {name: changed for name, changed in out.items() if not changed} == {}, "a field that changes nothing"
    skill = _fixture("skill.json")
    assert {"where", "name", "could_not_say", "files"} | {f"file.{key}" for key in _keys_of(skill["files"])} == set(out)
    assert set(skill) == {"where", "name", "files", "could_not_say"}


def _named_in_the_page(keys: set[str]) -> list[str]:
    js = _read("console.js")
    return sorted(key for key in keys if not re.search(r"[.]%s\b|\"%s\"" % (re.escape(key), re.escape(key)), js))


def _keys_of_the_list(skills: dict) -> set[str]:
    listed = [s for part in ("shipped", "own") for s in (skills.get(part) or {}).get("skills") or []]
    checks = [s["check"] for s in listed if isinstance(s.get("check"), dict)]
    return set(skills) | set(skills.get("install") or {}) | set(skills.get("shipped") or {}) \
        | set(skills.get("own") or {}) | _keys_of(listed) \
        | _keys_of([f for s in listed for f in s.get("files") or []]) \
        | _keys_of([link for s in listed for link in s.get("links") or []]) | _keys_of(checks) \
        | _keys_of([f for c in checks for f in c.get("failures") or []]) | _keys_of(skills.get("controllers") or [])


def test_every_field_of_the_two_skills_documents_is_named_on_the_page():
    """A tripwire, as for the other documents: a key the agreed shapes carry that console.js never names."""
    skill = _fixture("skill.json")
    keys = _keys_of_the_list(_fixture("skills.json")) | set(skill) | _keys_of(skill["files"])
    assert len(keys) > 30
    assert _named_in_the_page(keys) == [], "fields of the skills documents the page never reads"


# ---------------------------------------------------------------- one skill's page


def test_one_skills_page_says_where_it_lives_and_holds_each_file_skill_md_first():
    out = node_view(r"""
const page = at("#skill-" + SKILL_KEY, SKILLED).page;
const d = copy(skillDoc);
d.files = [d.files[1], {name: "REPORT.md", bytes: 12, cut: false, lines: ["# A report"]}, d.files[0]];
d.where = "shipped"; d.name = "routemark-opencode";
emit({page, shipped: at("#skill-shipped~routemark-opencode", {skill: {"shipped~routemark-opencode": d}}).page});
""")
    page, shipped = out["page"], out["shipped"]
    assert list(page) == ["kind", "key", "where", "name", "entry", "readingLinks", "version", "lives", "livesNote",
                          "state", "said", "unsaid", "say", "files", "empty"]
    assert (page["kind"], page["key"], page["where"], page["name"]) == (
        "skill", "own~routemark-opencode-custom", "own", "routemark-opencode-custom")
    assert page["entry"]["addsTo"]["href"] == "skill-shipped~routemark-opencode"
    assert page["version"] is None and not page["readingLinks"]
    assert (page["lives"], page["livesNote"]) == ("Made on this machine", "An update of Routemark never touches it.")
    assert (page["state"], page["said"], page["unsaid"], page["empty"]) == ("held", None, [], None)
    assert page["say"] == {"key": "say:own:routemark-opencode-custom", "words": change("routemark-opencode-custom"),
                           "label": SAY_LABEL, "beside": SAY_BESIDE}
    md, toml = page["files"]
    assert (md["name"], md["size"], md["cut"], md["rich"], md["lines"], md["empty"]) == (
        "SKILL.md", "793 B", None, True, None, None)
    # A file whose name does not end in .md is plain text, every line kept exactly. Each file has a key of its
    # own for the line that opens to it, and only SKILL.md is open when the page is first shown.
    assert toml == {"name": "notes.toml", "size": "21 B", "cut": None, "rich": False, "blocks": None,
                    "lines": ["[kimi]", 'quota = "403"'], "empty": None,
                    "key": "own~routemark-opencode-custom/notes.toml", "opens": False}
    assert (md["key"], md["opens"]) == ("own~routemark-opencode-custom/SKILL.md", True)
    assert (shipped["lives"], shipped["livesNote"]) == (
        "Shipped with Routemark", "This copy is read-only. A Routemark update replaces it.")
    assert shipped["say"]["words"] == add_to("routemark-opencode")
    assert [f["name"] for f in shipped["files"]] == ["SKILL.md", "notes.toml", "REPORT.md"], \
        "SKILL.md first, the others in the document's order"
    assert [f["rich"] for f in shipped["files"]] == [True, False, True]


def _spans(*parts):
    """Spans as the reader gives them: a plain string, ("code", s), ("bold", s) or ("bold code", s)."""
    out = []
    for part in parts:
        if isinstance(part, str):
            out.append({"text": part})
        else:
            span = {"text": part[1]}
            for flag in part[0].split():
                span[flag] = True
            out.append(span)
    return out


def test_the_reader_turns_a_skills_lines_into_blocks_of_every_kind():
    """Frontmatter as a small name-and-description header; headings; paragraphs of consecutive lines joined;
    bullet and numbered lists; a fenced code block with every line kept exactly; inline code and bold; and
    everything else as its own plain line: a table's rows, a web address as text, raw markup as text."""
    skill = _fixture("skill.json")
    out = node_view(r"""
emit({blocks: at("#skill-" + SKILL_KEY, SKILLED).page.files[0].blocks,
      direct: mod.readerBlocks(skillDoc.files[0].lines, true),
      notASkillFile: mod.readerBlocks(skillDoc.files[0].lines.slice(0, 5), false)});
""")
    assert out["direct"] == out["blocks"]
    assert out["blocks"] == [
        {"kind": "front", "name": "routemark-opencode-custom",
         "description": "Read with routemark-opencode: what this machine has learned about Kimi on the coding plan.",
         "fields": [], "loose": []},
        {"kind": "heading", "level": 1, "spans": _spans("Kimi on the coding plan")},
        {"kind": "para", "spans": _spans(("bold", "Who this is for."), " The Controller, never a delegate.")},
        {"kind": "para", "spans": _spans(
            "A 403 from this provider has meant a used-up quota here, not a login problem. Check the plan's page "
            "before running ", ("code", "routemark try"), " again.")},
        {"kind": "heading", "level": 2, "spans": _spans("What to do")},
        {"kind": "list", "items": [
            {"depth": 0, "marker": None, "spans": _spans("Wait for the quota to come back, or")},
            {"depth": 0, "marker": None, "spans": _spans("use ", ("code", "ollama-cloud/kimi-k3"), ", which ",
                                                         ("bold", "has worked here"), ".")}]},
        {"kind": "list", "items": [
            {"depth": 0, "marker": "1.", "spans": _spans("Say what you saw to the user.")},
            {"depth": 0, "marker": "2.", "spans": _spans("Record whose failure it was:")}]},
        {"kind": "code", "info": "", "lines": [skill["files"][0]["lines"][21]]},
        {"kind": "plain", "lines": ["| When | What it meant |", "|---|---|", "| 403 | quota |"]},
        {"kind": "para", "spans": _spans("The plan's page is https://example.com/plan and it is not a link here.")},
        {"kind": "plain", "lines": ["<script>alert(1)</script>"]}]
    # Frontmatter is read at the top of a SKILL.md and nowhere else: in another file the same lines are text.
    assert [block["kind"] for block in out["notASkillFile"]] == ["plain", "para", "plain"]
    assert out["notASkillFile"][1]["spans"][0]["text"].startswith("name: routemark-opencode-custom description: Read")


def test_one_skills_page_is_drawn_as_rich_text_and_everything_in_it_is_text():
    skill = _fixture("skill.json")
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#skill-" + SKILL_KEY, SKILLED));
const view = hosts["view"];
const tags = {};
walk(view, n => { if (n.nodeType === 1) tags[n.tagName] = (tags[n.tagName] || 0) + 1; });
const links = [];
walk(view, n => { if (n.tagName === "A") links.push(n.attributes.href); });
const of = tag => { const out = []; walk(view, n => { if (n.tagName === tag) out.push(n.textContent); }); return out; };
const file = withClass(view, "card-file");
emit({tags, links, h1: of("H1"), h2: file.map(f => f.children[0].children[0].children[0].textContent),
      h3: of("H3"), h4: of("H4"), strong: of("STRONG"), code: of("CODE"),
      pre: of("PRE"), li: of("LI"), back: withClass(view, "detail-back")[0].getAttribute("href"),
      front: withClass(view, "md-front").map(f => textsOf(f)), texts: textsOf(view),
      sizes: file.map(f => withClass(f, "card-count")[0].textContent),
      plain: withClass(view, "file-text").map(p => [p.tagName, p.textContent]),
      first: view.children.map(c => c.classes.join(" ")),
      says: withClass(view, "say-words").map(s => s.textContent),
      imgs: made.filter(el => el.tagName === "IMG").length});
""")
    lines = skill["files"][0]["lines"]
    assert out["back"] == "#skills"
    assert out["h1"] == ["Skills/routemark-opencode-custom"]
    assert out["h2"] == ["SKILL.md", "notes.toml"], "each file is a section, under its own name"
    assert out["sizes"] == ["793 B", "21 B"]
    assert out["first"] == ["brief-results reader-brief", "reader-body"]
    assert "Made on this machine" in out["texts"] and "An update of Routemark never touches it." in out["texts"]
    # The frontmatter is a small header, not raw lines.
    assert out["front"] == [["routemark-opencode-custom", lines[2][len("description: "):]]]
    assert "---" not in out["texts"] and lines[1] not in out["texts"] and lines[2] not in out["texts"]
    # Headings, bold, inline code, lists, the code block.
    assert out["h3"] == ["Kimi on the coding plan"] and out["h4"] == ["What to do"]
    assert out["strong"][-2:] == ["Who this is for.", "has worked here"]
    assert out["code"] == ["routemark try", "ollama-cloud/kimi-k3"]
    assert out["li"] == ["•Wait for the quota to come back, or",
                         "•use ollama-cloud/kimi-k3, which has worked here.",
                         "1.Say what you saw to the user.", "2.Record whose failure it was:"]
    assert out["pre"] == [lines[21], "| When | What it meant |\n|---|---|\n| 403 | quota |", "<script>alert(1)</script>",
                          '[kimi]\nquota = "403"']
    assert out["plain"] == [["PRE", '[kimi]\nquota = "403"']]
    # A web address is text and never a link; raw markup is the text it is.
    assert "The plan's page is https://example.com/plan and it is not a link here." in out["texts"]
    assert sorted(set(out["links"])) == ["#skill-shipped~routemark-opencode", "#skills"]
    assert "<script>alert(1)</script>" in out["texts"]
    for tag in ("SCRIPT", "IMG", "TABLE", "IFRAME", "INPUT", "TEXTAREA"):
        assert tag not in out["tags"], tag
    assert out["imgs"] == 0
    assert out["says"] == [change("routemark-opencode-custom")]


def test_a_file_that_was_cut_an_empty_file_and_a_file_with_no_text_each_say_so():
    out = node_view(FAKE_DOM + r"""
const d = copy(skillDoc);
d.files[0].cut = true;
d.files[1].lines = [];
d.files.push({name: "gone.md", bytes: 9, cut: false, lines: null});
d.files.push({name: "sizeless.txt", lines: ["a"]});
d.could_not_say = ["gone.md could not be read (PermissionError)."];
const docs = {skill: {[SKILL_KEY]: d}};
const page = at("#skill-" + SKILL_KEY, docs).page;
mod.draw(at("#skill-" + SKILL_KEY, docs));
const none = copy(skillDoc);
none.files = [];
emit({files: page.files.map(f => [f.name, f.size, f.cut, f.empty]), unsaid: page.unsaid, texts: textsOf(hosts["view"]),
      none: at("#skill-" + SKILL_KEY, {skill: {[SKILL_KEY]: none}}).page.empty});
""")
    cut = "This file was too long to send whole, so not all of it is shown."
    assert out["files"] == [["SKILL.md", "793 B", cut, None], ["notes.toml", "21 B", None, "This file is empty."],
                            ["gone.md", "9 B", None, "Its text is not in the console's answer."],
                            ["sizeless.txt", None, None, None]]
    assert out["unsaid"] == ["gone.md could not be read (PermissionError)."]
    for words in (cut, "This file is empty.", "Its text is not in the console's answer.",
                  "gone.md could not be read (PermissionError)."):
        assert words in out["texts"], words
    assert out["none"] == "The console's answer holds no file of this skill."


def test_a_skills_page_says_it_is_being_read_then_not_found_or_that_the_console_did_not_give_it():
    """While the document has not come the page says it is being read; the console's plain 404 is the page's
    ordinary "not found" with a way back to Skills; anything else that did not give it is said, and the page's
    own ways stay."""
    out = node_view(FAKE_DOM + r"""
const key = "#skill-" + SKILL_KEY;
function seen(docs, route) {
  const v = at(route || key, docs);
  mod.draw(v);
  const links = [];
  walk(hosts["view"], n => { if (n.tagName === "A") links.push([n.attributes.href, n.textContent]); });
  return {page: v.page, texts: textsOf(hosts["view"]), links, title: v.title, nav: [v.nav, v.sub]};
}
const other = copy(skillDoc);
other.name = "another-skill";
emit({asking: seen(HELD), nothing: seen({}), gone: seen({skill: {[SKILL_KEY]: null}}),
      goneShipped: seen({skill: {"shipped~nothing": null}}, "#skill-shipped~nothing"),
      failed: seen({skill: {[SKILL_KEY]: false}}), anothers: seen({skill: {[SKILL_KEY]: other}}),
      unnamed: seen({skill: {[SKILL_KEY]: {files: skillDoc.files}}})});
""")
    for name in ("asking", "nothing"):
        page = out[name]["page"]
        assert (page["kind"], page["state"], page["said"], page["files"], page["empty"]) == (
            "skill", "asking", SKILL_ASKING, [], None)
        assert SKILL_ASKING in out[name]["texts"] and "routemark-opencode-custom" in out[name]["texts"]
        assert ["#skills", "Skills"] in out[name]["links"]
        assert not [t for t in out[name]["texts"] if re.search(r"\d", t)], "a figure with no document behind it"
    gone = out["gone"]
    assert gone["page"] == {
        "kind": "missing",
        "words": "The console has no skill named routemark-opencode-custom among those made on this machine.",
        "back": {"label": "Skills", "href": "skills"}}
    assert ["#skills", "Back to Skills →"] in gone["links"]
    assert gone["nav"] == ["machine", "skills"], "still in the section, so the strip stays"
    assert out["goneShipped"]["page"]["words"] == ("The console has no skill named nothing among those shipped with "
                                                    "Routemark.")
    failed = out["failed"]["page"]
    assert (failed["kind"], failed["state"], failed["said"], failed["files"]) == ("skill", "failed", SKILL_FAILED, [])
    assert SKILL_FAILED in out["failed"]["texts"]
    # A document that names another skill is not this skill's: it is not used.
    assert out["anothers"]["page"]["state"] == "failed" and out["anothers"]["page"]["files"] == []
    # One that names none is taken as the asked one's.
    assert out["unnamed"]["page"]["state"] == "held" and len(out["unnamed"]["page"]["files"]) == 2


# ---------------------------------------------------------------- the reader, on odd input


READER = r"""
function kinds(lines, front) { return mod.readerBlocks(lines, front === undefined ? true : front).map(b => b.kind); }
function said(block) {
  if (block.kind === "front") {
    return [block.name || "", block.description || ""].concat(block.fields.map(f => f.key + f.value), block.loose).join("");
  }
  if (block.kind === "list") return block.items.map(i => (i.marker || "") + i.spans.map(s => s.text).join("")).join("");
  if (block.kind === "code") return block.info + block.lines.join("");
  if (block.kind === "plain") return block.lines.join("");
  return block.spans.map(s => s.text).join("");
}
function flat(blocks) { return blocks.map(said).join(""); }
function letters(words) { return String(words).replace(/[^A-Za-z0-9<>|=()\[\]!.,:;'"\/]/g, ""); }
"""


def test_the_reader_on_odd_input_never_breaks_and_shows_what_it_was_given():
    out = node_view(READER + r"""
const r = (lines, front) => mod.readerBlocks(lines, front === undefined ? true : front);
emit({
  empty: r([]),
  notAList: [r(null), r(undefined), r("text"), r(7), r({})],
  onlyFront: r(["---", "name: x", "description: y", "---"]),
  frontNeverClosed: r(["---", "name: x", "description: y", "", "# T"]),
  frontWithMore: r(["---", "name: x", "description: >", "  Use when the user asks,", "  or does not.",
                    "allowed-tools: Bash", "  and more", "a line with no key", "", "---", "body"]),
  frontFirstOnly: r(["text", "---", "name: x", "---"]),
  fenceNeverClosed: r(["a", "```sh", "one", "", "  two", "# not a heading"]),
  tildes: r(["~~~", "```", "x", "~~~", "after"]),
  fenceWithAWord: r(["```toml", "[a]", "```", "b"]),
  backticksOnOneLine: r(["```routemark x``` and more"]),
  unclosed: r(["a `b and **c", "", "** not bold ** and *single* and ****", "", "`", "", "**", "", "**bold to the end"]),
  acrossLines: r(["a `span over", "two lines` and **bold over", "two** too"]),
  nested: r(["**Exit 126 with `Operation not permitted`**", "use `**not bold**` here", "``a ` b`` c"]),
  onlySpaces: kinds(["a", "   ", "b", "\t", "c"]),
  markup: r(["<img src=x onerror=alert(1)>", "text <b>bold</b> & more", "![a picture](x.png)", "> quoted", "---"]),
  list: r(["- a", "  - b", "    1. c", "  - d", "- e", "  continued", "", "* f", "10. g", "-not a list", "*nor this*"]),
  headings: r(["#no", "####### seven", "###### six", "#", "# ", "   ## indented"]),
  indented: r(["para", "    not code, the paragraph goes on", "", "    code one", "      code two", "", "after"]),
  notStrings: r([null, 7, {}, "ok", [1], true]),
  placeholders: r(["Run `routemark answer --run", "<run id>` and wait.", "", "- an item that goes on",
                   "  <here> with a placeholder", "", "<div>", "markup at the start of a block"]),
});
""")
    assert out["empty"] == [] and out["notAList"] == [[], [], [], [], []]
    assert out["onlyFront"] == [{"kind": "front", "name": "x", "description": "y", "fields": [], "loose": []}]
    # Frontmatter never closed is not frontmatter: every line is shown as the text it is.
    assert out["frontNeverClosed"] == [
        {"kind": "plain", "lines": ["---"]}, {"kind": "para", "spans": _spans("name: x description: y")},
        {"kind": "heading", "level": 1, "spans": _spans("T")}]
    # A value folded over the lines beneath it, another key, and a line the reader does not know: all kept.
    assert out["frontWithMore"] == [
        {"kind": "front", "name": "x", "description": "Use when the user asks, or does not.",
         "fields": [{"key": "allowed-tools", "value": "Bash and more"}], "loose": ["a line with no key"]},
        {"kind": "para", "spans": _spans("body")}]
    assert [b["kind"] for b in out["frontFirstOnly"]] == ["para", "plain", "para", "plain"]
    # An unclosed code fence runs to the end of the file, every line kept exactly.
    assert out["fenceNeverClosed"] == [
        {"kind": "para", "spans": _spans("a")},
        {"kind": "code", "info": "sh", "lines": ["one", "", "  two", "# not a heading"]}]
    assert out["tildes"] == [{"kind": "code", "info": "", "lines": ["```", "x"]},
                             {"kind": "para", "spans": _spans("after")}]
    assert out["fenceWithAWord"] == [{"kind": "code", "info": "toml", "lines": ["[a]"]},
                                     {"kind": "para", "spans": _spans("b")}]
    assert out["backticksOnOneLine"] == [{"kind": "para", "spans": _spans(("code", "routemark x"), " and more")}]
    # Backticks and asterisks that never close are the characters they are.
    assert out["unclosed"] == [{"kind": "para", "spans": _spans(words)} for words in (
        "a `b and **c", "** not bold ** and *single* and ****", "`", "**", "**bold to the end")]
    # A paragraph is its lines joined, so a mark opened on one line can close on the next.
    assert out["acrossLines"] == [{"kind": "para", "spans": _spans(
        "a ", ("code", "span over two lines"), " and ", ("bold", "bold over two"), " too")}]
    assert out["nested"] == [{"kind": "para", "spans": _spans(
        ("bold", "Exit 126 with "), ("code bold", "Operation not permitted"), " use ", ("code", "**not bold**"),
        " here ", ("code", "a ` b"), " c")}]
    assert out["onlySpaces"] == ["para", "para", "para"]
    assert out["markup"] == [
        {"kind": "plain", "lines": ["<img src=x onerror=alert(1)>"]},
        {"kind": "para", "spans": _spans("text <b>bold</b> & more")},
        {"kind": "plain", "lines": ["![a picture](x.png)", "> quoted", "---"]}]
    # A nested item is kept as an item, with how deep it sits; a line under an item goes on with it.
    assert out["list"] == [
        {"kind": "list", "items": [
            {"depth": 0, "marker": None, "spans": _spans("a")}, {"depth": 1, "marker": None, "spans": _spans("b")},
            {"depth": 2, "marker": "1.", "spans": _spans("c")}, {"depth": 1, "marker": None, "spans": _spans("d")},
            {"depth": 0, "marker": None, "spans": _spans("e continued")}]},
        {"kind": "list", "items": [
            {"depth": 0, "marker": None, "spans": _spans("f")},
            {"depth": 0, "marker": "10.", "spans": _spans("g -not a list *nor this*")}]}]
    assert out["headings"] == [
        {"kind": "para", "spans": _spans("#no ####### seven")},
        {"kind": "heading", "level": 6, "spans": _spans("six")},
        {"kind": "para", "spans": _spans("# #")},
        {"kind": "heading", "level": 2, "spans": _spans("indented")}]
    # Lines set in by four spaces after a gap are kept exactly, as plain lines; inside a paragraph they go on with it.
    assert out["indented"] == [
        {"kind": "para", "spans": _spans("para not code, the paragraph goes on")},
        {"kind": "plain", "lines": ["    code one", "      code two"]},
        {"kind": "para", "spans": _spans("after")}]
    assert out["notStrings"] == [{"kind": "para", "spans": _spans("7")}, {"kind": "para", "spans": _spans("ok")}]
    # Routemark's own skills wrap their lines, and a wrapped line often begins with a <placeholder>: inside
    # a paragraph or an item it is the next line of it. Only at the start of a block is it kept as markup.
    assert out["placeholders"] == [
        {"kind": "para", "spans": _spans("Run ", ("code", "routemark answer --run <run id>"), " and wait.")},
        {"kind": "list", "items": [{"depth": 0, "marker": None,
                                    "spans": _spans("an item that goes on <here> with a placeholder")}]},
        {"kind": "plain", "lines": ["<div>"]},
        {"kind": "para", "spans": _spans("markup at the start of a block")}]


def test_the_reader_drops_nothing_whatever_the_lines_are():
    """Over thousands of files made of odd lines: every letter, digit and mark of markup the lines hold is in
    what the reader gives back, in the same order. Only the marks it reads as structure are not text: the
    hashes of a heading, a bullet, the backticks and asterisks that closed, and the fences."""
    out = node_view(READER + r"""
const pool = ["", "   ", "# Heading `code` **bold**", "## Two", "plain words here", "more plain words",
  "- item one", "  - nested `x`", "    - deeper **b**", "* star item", "1. first", "2. second", "12) not a marker",
  "```", "```sh", "~~~", "routemark try --harness opencode", "| a | b |", "|---|---|", "<script>alert(1)</script>",
  "<img src=x onerror=alert(2)>", "![image](x.png)", "> a quote", "---", "***", "a `tick never closes",
  "two ** stars never close", "**bold with `code` inside** and after", "``double `tick` span`` after",
  "    four spaces in", "name: value", "see [the docs](docs/site.md) for more", "a\\tb and a\\nb as written",
  "trailing spaces   ", "****", "` `", "**", "*", "`", "#", "-", "1.", "####### seven hashes", "#hashtag"];
let seed = 20261007;
function next(n) { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % n; }
const failures = [];
let files = 0;
for (let round = 0; round < 3000; round++) {
  const lines = [];
  const count = next(14);
  for (let i = 0; i < count; i++) lines.push(pool[next(pool.length)]);
  const blocks = mod.readerBlocks(lines, false);
  files += 1;
  if (letters(flat(blocks)) !== letters(lines.join(""))) failures.push(lines);
  if (JSON.stringify(blocks) !== JSON.stringify(JSON.parse(JSON.stringify(blocks)))) failures.push(lines);
}
emit({failures: failures.slice(0, 3), count: failures.length, files});
""")
    assert out["count"] == 0, out["failures"]
    assert out["files"] == 3000


def test_the_reader_reads_a_very_long_line_quickly_and_whole():
    out = node_view(READER + r"""
const long = "x".repeat(300000);
const openers = "**a ".repeat(60000);
const ticks = "`a ".repeat(60001);
const started = Date.now();
const blocks = [mod.readerBlocks([long], true), mod.readerBlocks([openers], true), mod.readerBlocks([ticks], true),
                mod.readerBlocks(["- " + openers, "```", long, ticks], true)];
emit({ms: Date.now() - started, whole: [flat(blocks[0]) === long, letters(flat(blocks[1])) === letters(openers),
                                        letters(flat(blocks[2])) === letters(ticks),
                                        letters(flat(blocks[3])) === letters(openers + long + ticks)],
      kinds: blocks.map(b => b.map(x => x.kind))});
""")
    assert out["whole"] == [True, True, True, True]
    assert out["kinds"] == [["para"], ["para"], ["para"], ["list", "code"]]
    assert out["ms"] < 5000, "a long line of marks that never close took the reader too long"


def test_markup_shaped_text_in_a_skill_is_drawn_as_text_in_every_kind_of_block():
    """Whatever kind of block holds it. The fake DOM refuses a script, a picture from anywhere but the page's
    logo, any address that leaves the page and every handler, so drawing would throw."""
    out = node_view(FAKE_DOM + r"""
const X = '<img src=x onerror=alert(1)><script>alert(2)</script><a href="javascript:alert(3)">x</a>';
const lines = ["---", "name: " + X, "description: " + X, "other: " + X, X, "---", "# " + X, X + " in a paragraph",
               "- " + X, "1. " + X, "`" + X + "`", "**" + X + "**", "```" , X, "```", "| " + X + " |", "    " + X];
const d = {where: "own", name: "routemark-opencode-custom",
           files: [{name: "SKILL.md", bytes: 1, cut: false, lines}, {name: X, bytes: 2, cut: false, lines: [X]},
                   {name: "x.md", bytes: 3, cut: false, lines: [X]}], could_not_say: [X]};
mod.draw(at("#skill-" + SKILL_KEY, {skill: {[SKILL_KEY]: d}}));
const view = hosts["view"];
const texts = textsOf(view);
const links = [];
walk(view, n => { if (n.tagName === "A") links.push(n.attributes.href); });
emit({count: texts.filter(t => t.includes(X)).length, links, imgs: made.filter(el => el.tagName === "IMG").length,
      X, whole: view.textContent.split(X).length - 1});
""")
    assert out["imgs"] == 0
    assert sorted(set(out["links"])) == ["#skills"]
    assert out["whole"] >= 17, "each place the text stood shows it, whole"


# ---------------------------------------------------------------- the words to say to the Controller, and Copy


def test_the_three_requests_are_word_for_word_and_copy_gives_exactly_the_sentence():
    skills = _fixture("skills.json")
    out = node_view(FAKE_DOM + r"""
(async () => {
  const seen = {};
  for (const route of ["#skills", "#skill-" + SKILL_KEY, "#skill-shipped~routemark"]) {
    mod.draw(at(route, Object.assign({}, SKILLED, {skill: {[SKILL_KEY]: skillDoc,
        "shipped~routemark": {where: "shipped", name: "routemark", files: [], could_not_say: []}}})));
    const boxes = withClass(hosts["view"], "say");
    const before = copied.length;
    const said = [];
    for (const box of boxes) {
      const words = withClass(box, "say-words")[0];
      const button = withClass(box, "copy")[0];
      said.push({label: withClass(box, "say-label")[0].textContent, words: words.textContent, tag: words.tagName,
                 beside: withClass(box, "say-beside")[0].textContent, codes: codes(box).length,
                 button: [button.tagName, button.textContent, button.attributes["aria-label"], button.attributes.type],
                 commandLabel: withClass(box, "command-label").length});
      button.click();
    }
    await flush();
    seen[route] = {said, copied: copied.slice(before),
                   after: boxes.map(box => withClass(box, "copy")[0].textContent)};
  }
  emit(seen);
})();
""")
    shipped = [add_to(s["name"]) for s in skills["shipped"]["skills"]]
    own = [change(s["name"]) for s in skills["own"]["skills"]]
    on_the_list = out["#skills"]
    assert [box["words"] for box in on_the_list["said"]] == [NEW] + shipped + own
    assert on_the_list["copied"] == [NEW] + shipped + own, "Copy gives exactly the sentence"
    assert set(on_the_list["after"]) == {"Copied"}
    assert [box["words"] for box in out["#skill-own~routemark-opencode-custom"]["said"]] == [
        change("routemark-opencode-custom")]
    assert out["#skill-own~routemark-opencode-custom"]["copied"] == [change("routemark-opencode-custom")]
    assert out["#skill-shipped~routemark"]["copied"] == [add_to("routemark")]
    for address, route in out.items():
        for box in route["said"]:
            # Words to say, not a command to run: no command box, no label of whose a command is.
            assert box["label"] == SAY_LABEL and box["beside"] == SAY_BESIDE
            assert box["codes"] == 0 and box["commandLabel"] == 0 and box["tag"] == "BLOCKQUOTE"
            # (The same words copied a moment ago on the list still say Copied on the skill's own page.)
            said = ["Copy"] if address == "#skills" else ["Copy", "Copied"]
            assert box["button"][1] in said
            assert [box["button"][0]] + box["button"][2:] == ["BUTTON", "Copy these words", "button"]
            assert box["words"].endswith(":") and not re.search(r"[<>\[\]{}_]|\.\.\.|NAME", box["words"])
    assert SAY_LABEL != "The Controller's" and "command" not in SAY_LABEL.lower()


def test_a_refused_copy_of_the_words_selects_them_and_says_so_in_their_own_line():
    out = node_view(FAKE_DOM + r"""
(async () => {
  clipboardRefuses = true;
  mod.draw(at("#skills", SKILLED));
  const box = withClass(hosts["view"], "say")[0];
  const words = withClass(box, "say-words")[0];
  const message = withClass(box, "copy-failed")[0];
  const before = message.hidden;
  withClass(box, "copy")[0].click();
  await flush();
  emit({before, hidden: message.hidden, message: message.textContent, selected: selected[selected.length - 1] === words,
        marked: words.classes.includes("is-selected"), button: withClass(box, "copy")[0].textContent,
        command: mod.COPY_FAILED});
})();
""")
    assert out == {"before": True, "hidden": False, "message": SAY_COPY_FAILED, "selected": True, "marked": True,
                   "button": "Copy", "command": out["command"]}
    assert "command" not in SAY_COPY_FAILED and "command" in out["command"]


# ---------------------------------------------------------------- opened lines stay open


def test_a_skills_line_the_reader_opened_is_still_open_after_the_page_is_drawn_again():
    out = node_view(FAKE_DOM + r"""
function fold(key) { return withClass(hosts["view"], "fold").filter(f => f.getAttribute("data-open") === key)[0]; }
const KEY = "skills/own/routemark-fix-extension";
const SAME_NAME = ["skills/shipped/routemark-setup", "skills/own/routemark-setup"];
const seen = {};
mod.draw(at("#skills", SKILLED));
const first = fold(KEY);
seen.atFirst = withClass(hosts["view"], "fold").filter(f => f.open === true).length;
first.open = true;
fold(SAME_NAME[1]).open = true;
// The list is read again and something in it changed, so the whole view is drawn again.
const changed = copy(skillsDoc);
changed.controllers[1].linked = 6;
mod.draw(at("#skills", Object.assign({}, SKILLED, {skills: changed})));
seen.drawnAgain = fold(KEY) !== first;
seen.stillOpen = [fold(KEY).open === true, fold(SAME_NAME[1]).open === true, fold(SAME_NAME[0]).open === true];
fold(KEY).open = false;
mod.draw(at("#skills", SKILLED));
seen.closedStays = [fold(KEY).open === true, fold(SAME_NAME[1]).open === true];
// To the skill's own page and back: the line is open again.
mod.draw(at("#skill-" + SKILL_KEY, SKILLED));
mod.draw(at("#skills", SKILLED));
seen.back = [fold(KEY).open === true, fold(SAME_NAME[1]).open === true, fold(SAME_NAME[0]).open === true];
emit(seen);
""")
    assert out == {"atFirst": 0, "drawnAgain": True, "stillOpen": [True, True, False], "closedStays": [False, True],
                   "back": [False, True, False]}


def test_each_file_of_a_skill_opens_in_place_with_skill_md_open_at_first_and_the_others_closed():
    """One skill's page drew every file open at once, and Routemark's own main skill was then a page about
    forty-seven screens tall (its REFERENCE.md alone is 87 kB). Each file's section is a line that opens in
    place, in the page's own manner: SKILL.md open when the page is first shown and every other file closed,
    each saying its name and size while closed; and what the reader opened or closed stays so when the page is
    drawn again, as the once-a-minute reading of an open skill now does."""
    out = node_view(FAKE_DOM + r"""
const ROUTE = "#skill-" + SKILL_KEY;
function folds() { return withClass(hosts["view"], "fold"); }
function fold(name) { return folds().filter(f => f.getAttribute("data-open") === "skill/" + SKILL_KEY + "/" + name)[0]; }
const NAMES = ["SKILL.md", "notes.toml", "REFERENCE.md"];
const open = () => NAMES.map(n => fold(n).open === true);
const d = copy(skillDoc);
d.files.push({name: "REFERENCE.md", bytes: 87124, cut: true, lines: ["# Reference", "", "The long part."]});
const docs = Object.assign({}, HELD, {skill: {[SKILL_KEY]: d}});
const seen = {};
seen.files = at(ROUTE, docs).page.files.map(f => [f.name, f.key, f.opens]);
mod.draw(at(ROUTE, docs));
seen.folds = folds().map(f => [f.tagName, f.getAttribute("data-open"), f.children[0].tagName, textsOf(f.children[0])]);
seen.cards = withClass(hosts["view"], "card-file").map(c => c.children.map(k => k.tagName + "." + k.classes[0]));
seen.atFirst = open();
// Its text is under the line, with what was said of it: nothing of a file stands outside its own line.
seen.under = textsOf(fold("REFERENCE.md")).slice(-3);
// The reader closes SKILL.md and opens the long file. Then the skill is read again, and its text has changed.
const first = fold("SKILL.md");
first.open = false;
fold("REFERENCE.md").open = true;
const changed = copy(d);
changed.files[1].lines.push("more = 1");
mod.draw(at(ROUTE, Object.assign({}, HELD, {skill: {[SKILL_KEY]: changed}})));
seen.drawnAgain = fold("SKILL.md") !== first;
seen.afterARedraw = open();
// To the list of skills and back.
mod.draw(at("#skills", SKILLED));
mod.draw(at(ROUTE, docs));
seen.back = open();
// The reader opens SKILL.md again, and it stays open.
fold("SKILL.md").open = true;
mod.draw(at(ROUTE, Object.assign({}, HELD, {skill: {[SKILL_KEY]: changed}})));
seen.openedAgain = open();
// Another skill's page: its SKILL.md is open at first, whatever was closed on this one.
fold("SKILL.md").open = false;
const other = {where: "shipped", name: "routemark", could_not_say: [],
               files: [{name: "REFERENCE.md", bytes: 5, cut: false, lines: ["x"]},
                       {name: "SKILL.md", bytes: 9, cut: false, lines: ["# Routemark"]},
                       {name: "REFERENCE.md", bytes: 5, cut: false, lines: ["x, a second time"]}]};
mod.draw(at("#skill-shipped~routemark", {skill: {"shipped~routemark": other}}));
seen.other = folds().map(f => [f.getAttribute("data-open"), f.open === true]);
emit(seen);
""")
    key = "own~routemark-opencode-custom"
    assert out["files"] == [["SKILL.md", f"{key}/SKILL.md", True], ["notes.toml", f"{key}/notes.toml", False],
                            ["REFERENCE.md", f"{key}/REFERENCE.md", False]]
    # Each file is one line that opens: its name and its size stand on the line, so they show while it is closed.
    assert out["folds"] == [["DETAILS", f"skill/{key}/SKILL.md", "SUMMARY", ["SKILL.md", "793 B"]],
                            ["DETAILS", f"skill/{key}/notes.toml", "SUMMARY", ["notes.toml", "21 B"]],
                            ["DETAILS", f"skill/{key}/REFERENCE.md", "SUMMARY", ["REFERENCE.md", "87.1 kB"]]]
    assert out["cards"] == [["DETAILS.fold"]] * 3, "nothing of a file stands outside the line that opens to it"
    assert out["atFirst"] == [True, False, False], "SKILL.md open, every other file closed"
    assert out["under"] == ["This file was too long to send whole, so not all of it is shown.", "Reference",
                            "The long part."]
    assert out["drawnAgain"] is True
    assert out["afterARedraw"] == [False, False, True], "what the reader closed stays closed, and what they opened, open"
    assert out["back"] == [False, False, True]
    assert out["openedAgain"] == [True, False, True]
    # A name met twice has a key of its own, so one of the two can be opened without the other.
    assert out["other"] == [["skill/shipped~routemark/SKILL.md", True], ["skill/shipped~routemark/REFERENCE.md", False],
                            ["skill/shipped~routemark/REFERENCE.md~2", False]]


# ---------------------------------------------------------------- the loop: when the two documents are asked for


SKILLS_LOOP = r"""
let clock = 1700000000000;
Date.now = () => clock;
function go(hash) { location.hash = hash; for (const fn of window.listeners.hashchange) fn(); }
const asks = path => pending.filter(r => r.path === (path || "/api/skills"));
const drawn = () => hosts["view"].textContent;
function four() {
  answer("/api/runs", runs); answer("/api/attention", attention); answer("/api/report", report); answer("/api/disk", disk);
}
const ONE = "/api/skill/own/routemark-opencode-custom";
"""


def test_the_library_is_shared_by_the_three_pages_showing_it_without_overlapping_requests():
    """Re-entry uses a recent library. The overview and library themselves do not poll it."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + SKILLS_LOOP + r"""
(async () => {
  load();
  const seen = {};
  four();
  await flush();
  const fast = timers.filter(t => t.ms === 5000)[0];
  const slow = timers.filter(t => t.ms === 60000)[0];
  seen.timers = timers.map(t => t.ms);
  function polls() { fast.fn(); slow.fn(); four(); }
  polls();
  await flush();
  for (const hash of ["#runs", "#projects", "#waiting", "#delegates", "#controllers", "#overview"]) go(hash);
  polls();
  await flush();
  seen.outside = asks().length;
  go("#skills");
  seen.entering = [asks().length, asks()[0].opts.cache, asks()[0].opts.credentials, "method" in asks()[0].opts,
                   "body" in asks()[0].opts];
  seen.saysItIsReading = drawn().includes(%s);
  go("#machine"); go("#skills");
  polls();
  await flush();
  seen.whileOneIsOut = asks().length;
  answer("/api/skills", skillsDoc);
  await flush();
  seen.shown = drawn().includes("From 0.1.0b21") && !drawn().includes(%s);
  go("#machine");
  seen.tile = drawn().includes("4 shipped with Routemark");
  go("#skills");
  polls();
  await flush();
  seen.heldAndYoung = asks().length;
  clock += 61000;
  polls();
  await flush();
  seen.oldButNoPollAsks = asks().length;
  go("#runs"); go("#delegates");
  seen.oldAndElsewhere = asks().length;
  go("#skill-" + SKILL_KEY);
  seen.oldAndOnSkill = asks().length;
  go("#machine");
  seen.oldAndOnTheOverview = asks().length;
  seen.heldWhileAskedAgain = drawn().includes("4 shipped with Routemark");
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""" % (json.dumps(SKILLS_ASKING), json.dumps(SKILLS_ASKING)))
    assert out["timers"].count(5000) == 1 and out["timers"].count(60000) == 1, "no third poll was added"
    assert out["outside"] == 0, "asked where no page shows it"
    assert out["entering"] == [1, "no-store", "same-origin", False, False]
    assert out["saysItIsReading"] is True
    assert out["whileOneIsOut"] == 1, "a second ask while one was out, or a poll asked"
    assert out["shown"] is True and out["tile"] is True
    assert out["heldAndYoung"] == 1, "asked again within a minute"
    assert out["oldButNoPollAsks"] == 1, "a poll asked"
    assert out["oldAndElsewhere"] == 1
    assert out["oldAndOnSkill"] == 2, "a skill shows the Controller links and check"
    assert out["oldAndOnTheOverview"] == 2, "an outstanding request is shared across pages"
    assert out["heldWhileAskedAgain"] is True


def test_a_failed_ask_of_the_list_of_skills_leaves_what_the_page_holds_and_never_says_the_console_ended():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + SKILLS_LOOP + r"""
(async () => {
  location.hash = "#skills";
  load();
  const ended = document.getElementById("ended");
  const status = () => document.getElementById("status-text").textContent;
  const FAILED = %s;
  const seen = {};
  seen.atLoad = pending.map(r => r.path);
  four();
  answer("/api/skills", null);
  await flush();
  seen.firstFailed = {says: drawn().includes(FAILED), ended: ended.hidden, reading: !status().startsWith("Not reading")};
  go("#machine");
  seen.askedAgain = [asks().length, drawn().includes("Reading the skills")];
  answer("/api/skills", 500);
  await flush();
  seen.refused = {says: drawn().includes("The console did not answer."), ended: ended.hidden};
  go("#skills");
  seen.andAgain = [asks().length, drawn().includes(FAILED)];
  answer("/api/skills", skillsDoc);
  await flush();
  seen.held = drawn().includes("From 0.1.0b21") && !drawn().includes(FAILED);
  clock += 61000;
  go("#machine"); go("#skills");
  seen.again = asks().length;
  answer("/api/skills", null);
  await flush();
  seen.afterALaterFailure = {held: drawn().includes("From 0.1.0b21"), says: drawn().includes(FAILED),
                             ended: ended.hidden, reading: !status().startsWith("Not reading")};
  go("#machine"); go("#skills");
  answer("/api/skills", {now: NOW, shipped: null, own: null, controllers: null, could_not_say: ["x could not be read."]});
  await flush();
  seen.replaced = !drawn().includes("From 0.1.0b21") && drawn().includes("x could not be read.");
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""" % json.dumps(SKILLS_FAILED))
    assert sorted(out["atLoad"]) == ["/api/attention", "/api/disk", "/api/report", "/api/runs", "/api/skills"], \
        "the Skills page asks for the list and not for what the harnesses answer"
    assert out["firstFailed"] == {"says": True, "ended": True, "reading": True}
    assert out["askedAgain"] == [2, True], "it holds none, so the next page that shows it asks again"
    assert out["refused"] == {"says": True, "ended": True}, "the overview's tile says the console did not answer"
    assert out["andAgain"] == [3, False]
    assert out["held"] is True
    assert out["again"] == 4
    assert out["afterALaterFailure"] == {"held": True, "says": False, "ended": True, "reading": True}
    assert out["replaced"] is True, "an answer replaces what was held, whatever it holds"


def test_one_skills_document_is_asked_when_its_page_is_opened_and_each_minute_while_it_stays_open():
    """Asked when the page is opened, at its own address, once. While the page stays open the once-a-minute
    poll asks for it again, exactly as it does an open run's document: the user changes a skill with their
    Controller and comes back to the tab they left on it. The one held stays until another answer replaces it,
    and a failed ask leaves what the page holds; a 404 and a failure are said on the page and never as the
    console having ended; the five-second poll never asks for it, no poll asks while its page is not open, and
    it is never asked for twice at once."""
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + SKILLS_LOOP + r"""
(async () => {
  location.hash = "#skill-" + SKILL_KEY;
  load();
  const ended = document.getElementById("ended");
  const READING = %s, FAILED = %s;
  const seen = {};
  seen.atLoad = pending.map(r => r.path);
  seen.opts = [asks(ONE)[0].opts.cache, asks(ONE)[0].opts.credentials, "method" in asks(ONE)[0].opts, "body" in asks(ONE)[0].opts];
  seen.reading = drawn().includes(READING);
  four();
  await flush();
  const fast = timers.filter(t => t.ms === 5000)[0];
  const slow = timers.filter(t => t.ms === 60000)[0];
  async function everyFiveSeconds() { fast.fn(); answer("/api/runs", runs); answer("/api/attention", attention); await flush(); }
  async function everyMinute() { clock += 60000; slow.fn(); answer("/api/report", report); answer("/api/disk", disk); await flush(); }
  go("#skills"); go("#skill-" + SKILL_KEY);
  await everyFiveSeconds();
  await everyMinute();
  seen.whileOneIsOut = asks(ONE).length;
  answer(ONE, skillDoc);
  await flush();
  seen.shown = drawn().includes("Kimi on the coding plan") && drawn().includes("has worked here");
  go("#skills"); go("#skill-" + SKILL_KEY);
  seen.openedAgainAtOnce = asks(ONE).length;
  await everyFiveSeconds();
  seen.theFiveSecondPollNeverAsks = asks(ONE).length;
  // The Controller changes the skill. The page is still open, and a minute on the poll reads its files again.
  await everyMinute();
  seen.askedByThePoll = asks(ONE).length;
  seen.heldWhileAskedAgain = drawn().includes("has worked here") && !drawn().includes(READING);
  await everyMinute();
  seen.neverTwoAtOnce = asks(ONE).length;
  const changed = copy(skillDoc);
  changed.files[0].lines = changed.files[0].lines.map(line => line.replace("has worked here", "worked here again today"));
  answer(ONE, changed);
  await flush();
  seen.theNewTextIsShown = drawn().includes("worked here again today") && !drawn().includes("has worked here");
  await everyMinute();
  seen.andAgainTheNextMinute = asks(ONE).length;
  answer(ONE, null);
  await flush();
  seen.afterAFailedAskAgain = drawn().includes("worked here again today") && !drawn().includes(FAILED) && ended.hidden;
  // Its page is not open: no poll asks for it.
  go("#skills");
  await everyMinute();
  await everyFiveSeconds();
  seen.notWhileElsewhere = asks(ONE).length;
  // Opened again more than a minute after its answer came: asked for again, the one held shown meanwhile.
  go("#skill-" + SKILL_KEY);
  seen.openedAgainLater = asks(ONE).length;
  seen.heldWhileOpenedAgain = drawn().includes("worked here again today");
  go("#skill-shipped~nothing");
  seen.other = pending[pending.length - 1].path;
  answer("/api/skill/shipped/nothing", 404);
  await flush();
  const NOT_FOUND = "The console has no skill named nothing among those shipped with Routemark.";
  seen.notFound = {says: drawn().includes(NOT_FOUND), ended: ended.hidden};
  // A skill that was not there is asked for again too: the Controller may have written it since.
  await everyMinute();
  seen.aMissingOneIsAskedAgainByThePoll = [asks("/api/skill/shipped/nothing").length, drawn().includes(NOT_FOUND)];
  go("#skill-own~a.b_c");
  seen.dotted = pending[pending.length - 1].path;
  answer("/api/skill/own/a.b_c", null);
  await flush();
  seen.failed = {says: drawn().includes(FAILED), ended: ended.hidden};
  // One that did not come: opening its page again asks again and says it is being read; the poll asks again
  // too, and the page goes on saying it did not come until an answer does.
  go("#skills"); go("#skill-own~a.b_c");
  seen.aFailedOneIsAskedAgain = [asks("/api/skill/own/a.b_c").length, drawn().includes(READING)];
  answer("/api/skill/own/a.b_c", 500);
  await flush();
  await everyMinute();
  seen.andByThePoll = [asks("/api/skill/own/a.b_c").length, drawn().includes(FAILED), drawn().includes(READING)];
  seen.status = document.getElementById("status-text").textContent;
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""" % (json.dumps(SKILL_ASKING), json.dumps(SKILL_FAILED)))
    assert sorted(out["atLoad"]) == ["/api/attention", "/api/disk", "/api/report", "/api/runs",
                                     "/api/skill/own/routemark-opencode-custom", "/api/skills"]
    assert out["opts"] == ["no-store", "same-origin", False, False]
    assert out["reading"] is True
    assert out["whileOneIsOut"] == 1, "a second ask while the first was out"
    assert out["shown"] is True
    assert out["openedAgainAtOnce"] == 1, "opened again within a minute of its answer: not asked for again"
    assert out["theFiveSecondPollNeverAsks"] == 1
    assert out["askedByThePoll"] == 2, "a minute open, and the skill's files were not read again"
    assert out["heldWhileAskedAgain"] is True, "what the page holds stays until the new answer comes"
    assert out["neverTwoAtOnce"] == 2
    assert out["theNewTextIsShown"] is True
    assert out["andAgainTheNextMinute"] == 3
    assert out["afterAFailedAskAgain"] is True, "a failed ask leaves what the page holds, and says nothing of it"
    assert out["notWhileElsewhere"] == 3, "a poll asked for a skill whose page is not open"
    assert out["openedAgainLater"] == 4 and out["heldWhileOpenedAgain"] is True
    assert out["other"] == "/api/skill/shipped/nothing"
    assert out["notFound"] == {"says": True, "ended": True}
    assert out["aMissingOneIsAskedAgainByThePoll"] == [2, True]
    assert out["dotted"] == "/api/skill/own/a.b_c"
    assert out["failed"] == {"says": True, "ended": True}
    assert out["aFailedOneIsAskedAgain"] == [2, True]
    assert out["andByThePoll"] == [3, True, False]
    assert not out["status"].startswith("Not reading")


# ---------------------------------------------------------------- the stylesheet


def test_the_reader_and_the_words_to_say_have_their_styles_in_both_themes_and_at_phone_width():
    """No colour of their own: the reader and the box of words use the page's tokens, which each have a dark
    twin (tests/test_console_page.py). A long line of code scrolls inside its block and never widens the page."""
    css = _read("console.css")
    for rule in (r"\.md-pre", r"\.md-code", r"\.md-list", r"\.md-front", r"\.say", r"\.say-words", r"\.file-text"):
        assert re.search(rule + r"[^{]*\{", css), rule
    pre = re.search(r"\.md-pre,\s*\.file-text\s*\{([^}]*)\}", css).group(1)
    assert "overflow-x: auto" in pre and "white-space: pre" in pre
    for depth in range(1, 6):
        assert f".md-depth-{depth}" in css, "a nested item's indent is a class: the page sets no inline style"
    mine = css[css.index("the skills"):]
    assert not re.findall(r"#[0-9A-Fa-f]{3,8}\b", mine), "a colour that is not a token, with no dark twin"
    phone = css[css.index("@media (max-width: 700px)"):]
    assert re.search(r"\.say-row\s*\{[^}]*flex-direction: column", phone)
    js = _read("console.js")
    assert js.count('"md-depth-"') == 1 and "Math.min(" in js


# ---------------------------------------------------------------- what the server builds, read by the page


def test_the_page_reads_the_skills_documents_the_server_builds_without_a_gap(machine, monkeypatch):
    """The tie to the server's own documents, as for the other documents (B16). It runs once the server's
    track of this round is beside the page's: until `/api/skills` is an address the console answers, there is
    nothing to tie and the test says so. It goes through the console's own door, over HTTP, so it holds
    whatever the functions behind the two addresses are called."""
    from routemark import cli, skills
    from test_console import ask, let_in

    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(machine / "claude-home"))
    monkeypatch.setenv("CODEX_HOME", str(machine / "codex-home"))
    (machine / "claude-home").mkdir()
    (machine / "codex-home").mkdir()
    assert cli.main(["skills", "install", "--yes"]) == 0
    made = skills.own_dir() / "routemark-fix-extension"
    made.mkdir(parents=True)
    (made / "SKILL.md").write_text(
        "---\nname: routemark-fix-extension\ndescription: Read with routemark-fix.\n---\n\n# Here\n\n"
        "Run `routemark runs` first.\n\n```\nroutemark delegate --tasks task.toml\n```\n")
    (made / "notes.toml").write_text("[notes]\nkept = true\n")
    with console.start() as serving:
        cookie = let_in(serving)
        status, _, body = ask(serving, "/api/skills", cookie=cookie)
        if status == 404:
            pytest.skip("the console does not answer /api/skills here: the server's track is not integrated yet")
        assert status == 200
        listed = json.loads(body)
        documents = {}
        for where in ("shipped", "own"):
            for skill in listed[where]["skills"]:
                status, _, body = ask(serving, f"/api/skill/{where}/{skill['name']}", cookie=cookie)
                assert status == 200, (where, skill["name"])
                documents[f"{where}~{skill['name']}"] = json.loads(body)
        assert ask(serving, "/api/skill/own/nothing-of-that-name", cookie=cookie)[0] == 404
    out = node_view(FAKE_DOM + r"""
const docs = {skills: %s, skill: %s};
const bad = [];
const kinds = {};
const NOW_ = docs.skills.now;
function look(route) {
  const v = mod.view(docs, null, NOW_, {route, zone: "UTC"});
  const text = JSON.stringify(v);
  if (/undefined|\[object Object\]|NaN/.test(text) || text !== JSON.stringify(JSON.parse(text))) bad.push(route);
  mod.draw(v);
  if (/undefined|\[object Object\]|NaN/.test(hosts["view"].textContent)) bad.push(route + " drawn");
  kinds[route] = v.page.kind === "skill" ? v.page.state : v.page.kind;
  return v.page;
}
const page = look("#skills");
look("#machine");
const files = {};
for (const key of Object.keys(docs.skill)) {
  const one = look("#skill-" + key);
  files[key] = one.files.map(f => [f.name, f.rich, f.blocks ? f.blocks.map(b => b.kind) : null]);
}
emit({bad, kinds, shipped: page.shipped.rows.map(r => r.name), own: page.own.rows.map(r => r.name),
      hrefs: page.shipped.rows.concat(page.own.rows).map(r => r.href), tiles: page.tiles, unsaid: page.unsaid,
      check: page.own.rows.map(r => r.check), files});
""" % (json.dumps(listed), json.dumps(documents)))
    assert out["bad"] == []
    assert out["shipped"] == [s["name"] for s in listed["shipped"]["skills"]] and out["shipped"]
    assert out["own"] == [s["name"] for s in listed["own"]["skills"]] == ["routemark-fix-extension"]
    assert all(out["hrefs"]), "a skill the server lists that the page gives no address"
    assert set(out["kinds"].values()) == {"skills", "machine", "held"}
    assert out["tiles"]["shipped"]["figure"] == str(len(listed["shipped"]["skills"]))
    assert [tile["label"] for tile in out["tiles"]["controllers"]] == ["Claude Code", "Codex"]
    # Every skill's SKILL.md is read as rich text, opening with its frontmatter as the small header.
    for key, files in out["files"].items():
        assert files and files[0][0] == "SKILL.md" and files[0][1] is True and files[0][2][0] == "front", key
    assert out["check"][0]["failures"], "the made-here skill names an option the command line does not have"
    keys = _keys_of_the_list(listed)
    for document in documents.values():
        keys |= set(document) | _keys_of(document["files"])
    assert _named_in_the_page(keys) == [], "fields of the skills documents the server sends and the page never reads"


def test_skill_brief_uses_the_matching_folder_and_keeps_the_two_choices_across_refreshes():
    out = node_view(FAKE_DOM + r"""
const route = "#skill-" + SKILL_KEY;
const row = skillsDoc.own.skills[0];
skillsDoc.shipped.skills.unshift({name: row.name, links: [{controller: "Wrong folder", state: "linked"}]});
row.links[1].state = "not linked";
row.check.failures.push({file: "SKILL.md", line: 14, text: "routemark example", why: "Unknown command"});
mod.draw(at(route, SKILLED));
const view = hosts.view;
const first = cls => withClass(view, cls)[0];
const choices = () => withClass(first("reader-brief"), "skills-request");
const panels = () => [first("skills-prompt").hidden, first("reader-meta").hidden,
                     ...choices().map(b => b.getAttribute("aria-expanded"))];
const seen = {source: first("reader-source").textContent, purpose: first("reader-purpose").textContent,
              links: withClass(view, "skills-link").map(n => n.textContent),
              alert: textsOf(first("reader-alert")), initial: panels(),
              header: withClass(first("reader-meta"), "md-front").length,
              inBody: withClass(first("reader-text"), "md-front").length};
choices()[1].click();
seen.details = panels();
choices()[0].click();
row.check.failures = [];
skillDoc.files[0].lines.push("", "Revised text.");
mod.draw(at(route, SKILLED));
seen.after = [panels(), withClass(view, "reader-alert").length, first("reader-text").textContent.includes("Revised text.")];
emit(seen);
""")
    assert out["source"] == "Local addition"
    assert out["purpose"].startswith("Read with routemark-opencode")
    assert out["links"] == ["Claude CodeLinked", "CodexNot linked"]
    assert out["alert"] == ["Skill check failed", "SKILL.md, line 14 · Unknown command", "routemark example"]
    assert (out["header"], out["inBody"]) == (1, 0)
    assert out["initial"] == [True, True, "false", "false"]
    assert out["details"] == [True, False, "false", "true"]
    assert out["after"] == [[False, False, "true", "true"], 0, True]


def test_skill_navigator_and_phone_menu_reopen_files_and_focus_the_exact_target():
    out = node_view(FAKE_DOM + r"""
mod.draw(at("#skill-" + SKILL_KEY, SKILLED));
const view = hosts.view;
const folds = withClass(view, "fold-file");
const menu = withClass(view, "reader-compact")[0].children[0].children[0];
function choose(index) {
  menu.selectedIndex = index;
  menu.listeners.change[0]();
}
function landed(file, node) {
  return [file.open, scrolled[scrolled.length - 1] === node, document.activeElement === node];
}
const seen = {};
const heading = withClass(view, "md-h2")[0];
folds[0].open = false;
withClass(view, "reader-section")[1].click();
seen.section = landed(folds[0], heading);
withClass(view, "reader-file")[1].click();
seen.file = landed(folds[1], folds[1].children[0]);
folds[1].open = false;
choose(4);
seen.phoneFile = landed(folds[1], folds[1].children[0]);
folds[0].open = false;
choose(3);
seen.phoneSection = landed(folds[0], heading);
seen.reset = menu.selectedIndex;
emit(seen);
""")
    for name in ("section", "file", "phoneSection", "phoneFile"):
        assert out[name] == [True, True, True], name
    assert out["reset"] == 0


def test_an_open_skill_refreshes_links_independently_and_a_failed_library_leaves_the_reader_usable():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + SKILLS_LOOP + r"""
(async () => {
  location.hash = "#skill-" + SKILL_KEY;
  load();
  four();
  answer(ONE, skillDoc);
  await flush();
  const seen = {};
  function snapshot() {
    return [drawn().includes("Kimi on the coding plan"), drawn().includes("Controller links unavailable"),
            withClass(hosts.view, "skills-state").map(n => n.textContent), asks().length];
  }
  seen.waiting = [drawn().includes("Reading Controller links"), snapshot()];
  answer("/api/skills", skillsDoc);
  await flush();
  seen.loaded = snapshot();
  const slow = timers.find(t => t.ms === 60000);
  async function refresh(library) {
    clock += 60000;
    slow.fn();
    answer("/api/report", report);
    answer("/api/disk", disk);
    answer(ONE, skillDoc);
    answer("/api/skills", library);
    await flush();
    return snapshot();
  }
  seen.failed = await refresh(null);
  skillsDoc.own.skills[0].links[1].state = "not linked";
  seen.recovered = await refresh(skillsDoc);
  emit(seen);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
""")
    assert out["waiting"] == [True, [True, False, [], 1]]
    assert out["loaded"] == [True, False, ["Linked", "Linked"], 1]
    assert out["failed"] == [True, True, [], 2]
    assert out["recovered"] == [True, False, ["Linked", "Not linked"], 3]
