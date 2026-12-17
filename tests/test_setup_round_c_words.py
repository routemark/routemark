"""The words brought level with 0.1.0b52 (the setup round, track C, 2026-11-02): the README, the four public pages,
the fix and Codex skills' sandbox sentences and the loop skill's REFERENCE.md, each sentence true of the code that
shipped as 0.1.0b52 (`docs/reviews/setup-round-2026-11-02/CLAIMS-2026-11-02.md` is the check; `WORDS-C.md` the
sheet, old and new, for the founder's yes).

What they rest on, read in the code: `project.CONTAINMENT` holds `open`, `sandboxed` and `image` (the founder's 0 A of
2026-10-29); `project._render` prints the file's comment "open, sandboxed or image"; the image's fence and what goes
in are REFERENCE.md section 1b's, measured 2026-10-30 on colima; `judge` runs every check, hidden ones included, in a
fresh container of the run's image (`judge.checked_in_an_image`, the fence passed to `run_hidden_checks`); the
headline is the loop's mean "over K of N merged task(s)" (`report.py`, his A of 2026-10-29, 0.1.0b51); `wait` takes
`--run` more than once (0.1.0b50); `routemark disk` says an image project's image (`image.on_disk_said`, 0.1.0b52);
the summary sends the containment word the run's record holds, `image` among them (`summary.py`, `state.RECORD_KINDS`).
No assertion here says a string is absent from a whole page: each reads the section or cell it means.
"""
from __future__ import annotations

import re
from pathlib import Path

from routemark import project, skills

REPO = Path(__file__).resolve().parents[1]
DOCS_PAGE = REPO / "site" / "docs.html"
SITE = REPO / "site" / "index.html"
TEAM_PAGE = REPO / "site" / "team.html"
SHIPPED = skills.packaged_dir()
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"
FIX = SHIPPED / "routemark-fix" / "SKILL.md"
CODEX = SHIPPED / "routemark-codex" / "SKILL.md"
RECIPES = SHIPPED / "recipes"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _between(text: str, start: str, end: str) -> str:
    assert start in text, start
    after = text[text.index(start):]
    assert end in after, end
    return after[:after.index(end)]


def _docs() -> str:
    return _flat(DOCS_PAGE.read_text())


# --- the developer docs page ------------------------------------------------------------------------------------


def test_the_docs_page_prints_the_project_file_as_project_add_writes_it():
    section = _between(_docs(), '<section id="projects">', "</section>")
    written = project._render(containment="open", data_policy="unrestricted")
    for line in written.splitlines():
        if line.strip():
            assert _flat(line).replace('"', "&quot;") in section or _flat(line) in section, line
    assert "asks open, sandboxed or image, and asks before creating it." in section


def test_the_docs_pages_project_table_names_the_image():
    section = _between(_docs(), '<section id="projects">', "</section>")
    assert ("Or <code>image</code>: it runs in a container from an image, and can change only its own private copy "
            "(<a href=\"#image\">the image</a>). Set it when you add the project, with <code>--containment "
            "sandboxed</code> or <code>--containment image</code>.") in section
    assert ("<tr><td><code>readable</code></td><td>Optional, sandboxed and image projects only: folders outside the "
            "copy that a delegate, and the project's checks, may read and never write. On an image project each is "
            "mounted read-only at its own path inside the container.</td></tr>") in section
    row = _between(section, "<tr><td><code>[image] recipe</code></td>", "</tr>")
    shipped = sorted(path.name for path in RECIPES.iterdir() if (path / "Dockerfile").is_file())
    named = sorted(re.findall(r"<code>([a-z-]+)</code>", row.split("each with a README")[0]))
    assert named == shipped, (named, shipped)
    assert ("Routemark never builds or pulls an image: the first delegation on a recipe whose image is not on the "
            "machine stops with the exact <code>docker build</code> command, filled in.") in row


def test_the_docs_page_says_an_image_delegate_is_told_it_works_in_a_container():
    section = _between(_docs(), '<section id="task">', "</section>")
    assert ("A sandboxed delegate is also told what the sandbox allows, and an image project's delegate that it "
            "works inside a container.") in section


def test_the_docs_page_has_a_section_on_the_image():
    section = _between(_docs(), '<section id="image">', "</section>")
    for said in (
        "On an image project, the delegate and the project's checks, hidden ones included, run in containers from "
        "an image, on whatever container runtime answers <code>docker</code> on this machine",
        "Routemark installs no runtime and never builds or pulls an image.",
        "with no runtime, or without the image, work is refused with the exact step to take, and never moved to "
        "the sandbox in its place.",
        "Nothing else of your environment goes in: no <code>GIT_*</code>, no other key, and never a login.",
        "Every image run says what went in, in one line at its start.",
        "<strong>What a delegate does through an integration</strong>, an MCP server's own authority, is not "
        "fenced.",
        "the proxy's pass is what protects your key there.",
        "So the image containment is made for macOS runtimes today.",
    ):
        assert said in section, said


def test_the_docs_pages_skills_table_lists_the_ten_shipped_skills_by_their_own_descriptions():
    section = _between(_docs(), '<section id="skills">', "</section>")
    names = re.findall(r"<tr><td><code>(routemark[a-z-]*)</code></td>", section)
    shipped = sorted(path.name for path in SHIPPED.iterdir() if (path / "SKILL.md").is_file())
    assert sorted(names) == shipped, (names, shipped)
    assert "Ten ship with it:" in section
    assert ("<tr><td><code>routemark-pi</code></td><td>Setting Pi up as a delegate on an open or a sandboxed "
            "project, or after a run with it failed.</td></tr>") in section
    assert ("<tr><td><code>routemark-prime</code></td><td>Setting Prime up as a delegate on an open or a sandboxed "
            "project, or after a run with it failed.</td></tr>") in section


def test_the_docs_pages_platforms_say_where_image_projects_run():
    section = _between(_docs(), '<section id="platforms">', "</section>")
    assert ("<li><strong>macOS:</strong> open, sandboxed and image projects, and the launcher. Image projects are "
            "measured on colima; Docker Desktop and OrbStack are not measured yet.</li>") in section
    assert ("<li><strong>Linux:</strong> open projects. No sandbox and no launcher yet. Image projects run wherever "
            "<code>docker</code> answers, but have been run only in the test suite, against a stand-in for the "
            "runtime: on a Linux machine's own Docker the files a delegate makes in a container from Routemark's "
            "recipes are root's (<a href=\"#image\">the image</a>).</li>") in section
    assert ("<strong>Delegates:</strong> Pi and Prime on open and sandboxed projects; OpenCode on open projects and, "
            "in a container, on image projects, and on sandboxed ones only up to 1.x: 2.0 does not run sandboxed "
            "until OpenCode offers a way to run without listening on a port.") in section


def test_the_docs_page_says_the_headline_is_over_the_tasks_with_a_reading():
    section = _between(_docs(), '<section id="cost">', "</section>")
    assert ("It is the mean over the merged tasks that have a reading of the delegation itself: \"over K of N merged "
            "task(s)\" says how many, and those left out are counted beneath it.") in section


def test_the_docs_page_says_what_a_pause_leaves_out_of_the_figure():
    """The founder's "Yes, as worded" of 2026-12-16, for 0.1.7; the rule itself is `tests/test_pause_reread.py`'s."""
    section = _between(_docs(), '<section id="cost">', "</section>")
    assert ("<p>If you come back after a long break, your Controller may have to read the whole session again, whoever "
            "was doing the work. Where nobody was working when its cache ran out, that is left out of the figure and "
            "said on a line of its own, for delegated tasks and for your Controller's own direct work. Where a "
            "delegate was still working, it stays in the figure. A Codex session does not say how long its cache "
            "lasts, so nothing is left out there.</p>") in section


def test_the_docs_page_says_a_wait_can_watch_several_runs():
    row = _between(_docs(), "<tr><td><code>routemark wait</code></td>", "</tr>")
    assert "Give <code>--run</code> once for each run to wait on several: it returns for the first that needs you." \
        in row


# --- the landing page and the team page -------------------------------------------------------------------------


def test_the_landing_pages_delegates_table_and_limits_say_opencode_runs_on_image_projects():
    text = _flat(SITE.read_text())
    assert "<tr><td>OpenCode</td><td>Open and image projects; sandboxed up to 1.x</td></tr>" in text
    limits = _between(text, '<section class="band limits" id="limits">', "</section>")
    assert ("All three run on open projects; Pi and Prime are the sandboxed harnesses, and OpenCode 2.0 runs on open "
            "projects and, in a container, on image projects, but not sandboxed until OpenCode offers a way to run "
            "without listening on a port.") in limits
    assert ("On a sandboxed or image project, an API key you exported can be put on its calls by Routemark's proxy "
            "on your machine.") in limits


def test_the_landing_pages_what_it_is_says_the_proxy_on_a_sandboxed_or_image_project():
    text = _flat(SITE.read_text())
    assert ("login, except that on a sandboxed or image project an API key you exported can be put on its calls by "
            "Routemark's proxy on your machine.") in text


def test_the_team_page_says_the_containment_a_merged_run_was_started_with():
    page = TEAM_PAGE.read_text()
    section = _flat(page[page.index('<section id="leaves">'):].split("</section>")[0])
    assert "whether its run was started open or sandboxed" not in section
    assert "the containment its run was started with (open, sandboxed or image)" in section


# --- the fix and Codex skills -----------------------------------------------------------------------------------


def test_the_fix_skill_says_an_image_project_is_fenced_by_its_container():
    text = _flat(FIX.read_text())
    assert ("A sandboxed project exists on macOS only today (on Linux one is refused before anything starts), so "
            "this section is about macOS's sandbox. An image project's delegate and checks run in containers "
            "instead: what goes in, and what fails inside for want of something, is in the loop skill's "
            "REFERENCE.md, section 1b.") in text


def test_the_codex_skill_says_what_an_image_projects_delegate_can_reach():
    text = _flat(CODEX.read_text())
    assert ("is set by the project (on an open one what the user can reach, on a sandboxed one Routemark's sandbox, "
            "on an image one its container)") in text
    assert ("A floor the user's organisation pinned can refuse a waiver, or run a project's delegate sandboxed or in "
            "a container from an image, and Routemark says so in the organisation's words") in text


# --- the loop skill's REFERENCE.md ------------------------------------------------------------------------------


def test_the_reference_says_what_is_not_here_yet_with_the_image_and_the_proxy():
    section = _between(_flat(REFERENCE.read_text()), "## What is not here yet", "## If this machine has added")
    assert ("A sandboxed or image project is what makes them hold against that (sections 1a and 1b).") in section
    assert ("There is no list of destinations, and Routemark's proxy carries a key to one provider without limiting "
            "where else a delegate goes: on a sandboxed or image project the internet is open.") in section
    assert "There is no egress proxy" not in section


def test_the_reference_names_the_headline_by_its_name_and_says_over_k_of_n():
    text = _flat(REFERENCE.read_text())
    assert ("the only thing Routemark sets beside your own cost of delegating per merged task.") in text
    assert "beside your own usage per merged task." not in text
    assert ("after each attempt ended is its own line. A session read again after a pause, when nobody was working as "
            "its cache ran out, is left out of both and said on its own line, for your own direct work too; where a "
            "delegate was still working, it stays in the figure. The headline is the mean over the merged tasks that have a "
            "reading of the delegation itself, said as \"over K of N merged task(s)\" when some have none, with how "
            "many are left out on the line beneath; \"no figure\" only where none has one.") in text


def test_the_reference_says_image_containment_where_it_offers_sandboxed_as_the_answer():
    text = _flat(REFERENCE.read_text())
    assert "a sandboxed or image project is the answer if that matters to them." in text
    assert ("On an image project each check, hidden ones included, runs in a fresh container of the run's image "
            "(section 1b).") in text
    assert ("choose sandboxed or image containment for work where that matters. Inside the sandbox the delegate "
            "cannot read the file at all, and Routemark refuses a `readable` entry that would reach its own state "
            "home for the same reason; an image's container is never given it.") in text


# --- the briefing (0.1.0b41): a connected machine reads the organisation's lines back -----------------------------


def test_the_docs_page_says_a_connected_machine_reads_the_organisations_lines_back():
    idea = _between(_docs(), '<section id="idea">', "</section>")
    assert ("With one, it sends the facts of the projects that name an organisation to that organisation's record, "
            "and reads that organisation's lines back.") in idea


def test_the_landing_pages_guarantees_say_an_image_project_as_the_readme_does():
    text = _flat(SITE.read_text())
    guarantees = _between(text, '<ul class="held short">', '<p class="open">Two more things')
    assert guarantees.count("not against a delegate deliberately attacking Routemark's own files; a sandboxed or "
                            "image project is where they hold against that.") == 2
    assert "the sandbox is where they hold against that" not in guarantees
    first = _between(guarantees, "<li><strong>A delegate works in its own private copy and never writes to your "
                                 "real repository.</strong> <span>", "</span></li>")
    assert ("On an image project it runs in a container that can write, outside the container's own throwaway "
            "files, only that copy, a private home and the run's question folder Routemark makes beside it, and "
            "Routemark checks that fence in a throwaway container from the same image before any work starts."
            ) in first
