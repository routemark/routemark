"""The review of the round console-machine's server track (2026-10-07): what it found, each as a failing test.

Written by the reviewer, who fixes nothing. Each test here FAILED on the builder's branch
(`work/console-machine-server`), on its own assertion, for the reason its docstring gives. The
coordinator triaged them and the founder agreed a fix pass the same day, which is why they pass now:
a task's versions are listed by the time each was last named (the first two tests; the second was
renamed to say that rule), and the per-Controller counts of skills were taken out of the document
(the third test was replaced by one that says the key is gone).

Everything is SYNTHETIC, as in the builder's own two files: session files under a temporary HOME, a
pretend machine with no real Controller on its PATH, no state home but the suite's throwaway one.
"""

from __future__ import annotations

import json

from routemark import console, measure, skills, state

from test_claude_usage import A1, _attempt, _session, _turn, home  # noqa: F401  (helpers and fixture)
from test_console_machine import a_controller, here  # noqa: F401  (helper and fixture)
from test_discover import machine  # noqa: F401  (fixture `here` is built on)

KEY = "controller_versions"


def test_the_last_version_listed_is_the_one_the_tasks_last_line_names(home):
    """The founder's answer (2026-10-07, C): the page says "Did its last task as", with its date, "read
    from the Controller's own session file ... (exact, and true for the desktop app)".

    The page built beside this track (`work/console-machine-page` at aa8421cd, `controllerLine` in
    `console.js`) says it from the row's LAST entry: `"Did its last task as " +
    newest.versions[newest.versions.length - 1]`, and, when there is more than one, `"That task's
    session ran as " + newest.versions.join(", then ")`. The list this track builds is each version
    once in the order it FIRST appears, as its brief said, so its last entry is the last version to
    appear for the first time, which is not the version the task was last done as whenever a session
    goes back to one it named before. His own machine has both copies at once (the terminal's 2.1.288,
    the desktop app's 2.1.289), and a session carried from one to the other and back does exactly that.

    Here the task's lines name 2.1.288, then 2.1.289, then 2.1.288 again. It was last done as 2.1.288;
    a reader of the list's last entry is told 2.1.289. Which side moves is the coordinator's: the two
    tracks read one key two ways, and nothing in the row says which version the task ended as.
    """
    session = _session(
        home,
        {**_turn("m1", "2026-09-29T10:16:00.000Z", output=10), "version": "2.1.288"},
        {**_turn("m2", "2026-09-29T10:20:00.000Z", output=10), "version": "2.1.289"},
        {**_turn("m3", "2026-09-29T10:25:00.000Z", output=10), "version": "2.1.288"},
    )
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=session)}
    [task] = measure.claude_usage(records)["tasks"]
    assert task["fresh"] == 30, "all three lines were charged to the task"
    assert sorted(task[KEY]) == ["2.1.288", "2.1.289"], "both versions are listed, each once"
    assert task[KEY][-1] == "2.1.288", "the task's last line names 2.1.288, and the list ends on another version"


def test_a_tasks_versions_are_in_the_order_each_was_last_named_a_subagents_earlier_line_included(home):
    """The founder's reason for a list is one session that went 2.1.286, then 2.1.288, then 2.1.289: an
    order in TIME. (The builder's brief had said "in the order they first appear"; the rule since the
    fix pass is the time each was LAST named, and this test's name was changed to say it.)

    What was built listed the session's own lines first and each subagent file's after them, whatever
    their times (`by_task`'s docstring said so: "in the order the reading meets them"). So a version a
    subagent's line named EARLIER in the task than the session's own first line inside the window came
    out LAST, and the list read as a move from the newer version back to the older one (the page
    named its last entry as the version the task was done as).

    Here the task's window is 10:15 to 10:30. A subagent's line at 10:20 names 2.1.288; the session's
    own line at 10:25 names 2.1.289. By the time each was last named that is 2.1.288, then 2.1.289.
    """
    session = _session(home, {**_turn("m1", "2026-09-29T10:25:00.000Z", output=10), "version": "2.1.289"})
    folder = session.parent / session.stem / "subagents"
    folder.mkdir(parents=True)
    earlier = {**_turn("s1", "2026-09-29T10:20:00.000Z", output=5), "version": "2.1.288"}
    (folder / "agent-one.jsonl").write_text(json.dumps(earlier) + "\n")
    records = {A1: _attempt(A1, "2026-09-29T10:15:00+00:00", merged="2026-09-29T10:30:00+00:00",
                            session=session)}
    [task] = measure.claude_usage(records)["tasks"]
    assert task["fresh"] == 15 and task["subagents"]["fresh"] == 5, "both lines were charged to the task"
    assert task[KEY] == ["2.1.288", "2.1.289"], "the version named first in the task is listed last"


def test_no_controllers_entry_counts_routemarks_skills(here):
    """In the place of the reviewer's third test, which found that each Controller's entry counted
    Routemark's skills as "0 linked, 0 not linked, 0 left alone" on a machine where the skills were
    never installed (the count was taken against the copy in the state home, and there was none): it
    said nothing was left to link when every skill was.

    The fix pass took the counts out, on both sides. No requirement asks for them (CON-1 names each
    Controller's two versions and what it started), and what is true of the skills is already said
    once, by `/api/attention`'s `skills` line. So the test is that the key is gone, on that same
    machine and on one that has the copy.
    """
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    assert not skills.shipped_dir().exists(), "this machine has a copy of the skills, so nothing was looked at"
    for entry in console.machine()["controllers"]:
        assert "skills" not in entry, entry["name"]
    a_skill = state.open_home() / skills.SKILLS / skills.SHIPPED / "routemark"
    a_skill.mkdir(parents=True)
    (a_skill / skills.SKILL_FILE).write_text("---\nname: routemark\ndescription: a skill\n---\n")
    assert skills.shipped_dir().exists()
    told = console.machine()
    assert [entry["name"] for entry in told["controllers"]] == ["Claude Code", "Codex"]
    for entry in told["controllers"]:
        assert "skills" not in entry, entry["name"]
    assert told["could_not_say"] == []
