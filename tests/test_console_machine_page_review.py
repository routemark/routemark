"""The review of the page track of round console-machine (2026-10-07): three things the page says that the
documents it holds do not.

Each test is RED on the builder's tip (work/console-machine-page at 222d8ef8) on its own assertion. They use the
page tests' own harness: the pure `view` and the drawing against the fake DOM, over the fixtures.
"""

from __future__ import annotations

from test_console_page import FAKE_DOM, node_view

UNREAD = "Its list of models was not read, so nothing is said here about what it lists."


def test_a_harness_whose_list_was_not_read_and_was_never_used_is_never_said_to_list_no_model():
    """The brief, and the founder's rule of 2026-09-20: a harness with a "problem" has its list said to be
    unread, "never shown as an empty list or a zero". The fixture's unread harness (prime) was used here once,
    so its card has a provider line and the gap does not show. Take that one use away -- a harness that is on
    the machine, whose `model list` did not answer, and that nothing was ever delegated through -- and the
    card says its list was not read and, on the next line, that it lists no model."""
    out = node_view(FAKE_DOM + r"""
const m = copy(machineDoc);
m.discover.used = m.discover.used.filter(u => u.harness !== "prime");
const docs = Object.assign({}, HELD, {machine: m});
const seen = {};
for (const route of ["#delegates", "#machine"]) {
  const page = at(route, docs).page;
  const prime = (route === "#delegates" ? page.harnesses : page.delegates.lines).filter(h => h.name === "prime")[0];
  mod.draw(at(route, docs));
  seen[route] = {unread: prime.unread, summary: prime.summary, empty: prime.empty,
                 drawn: hosts["view"].textContent.includes("It lists no model")};
}
emit(seen);
""")
    for route in ("#delegates", "#machine"):
        seen = out[route]
        assert seen["unread"] == UNREAD, route
        assert seen["summary"].startswith("its list was not read"), route
        assert seen["empty"] is None, f"{route}: an unread list is said to be an empty one: {seen['empty']!r}"
        assert seen["drawn"] is False, route


def test_a_controllers_card_states_no_count_from_a_document_the_page_does_not_hold():
    """The page's own rule: an absent figure is not a zero, and a panel whose document has not come says it is
    being read. The Controllers page's tiles keep it ("Reading the records..."); the cards beneath them do not.
    `/api/report` reads every Controller session on the machine and can be the last document to arrive, and
    until it does each card states "0 tasks merged", "0 pieces of work done directly" and "No task of its in
    the report names a version yet." The same for "running now" before `/api/runs` has come."""
    out = node_view(FAKE_DOM + r"""
const seen = {};
function drawn(route, docs) { mod.draw(at(route, docs)); return hosts["view"].textContent; }
const noReport = {runs, attention, disk, machine: machineDoc};
const noRuns = {attention, report, disk, machine: machineDoc};
seen.tilesSayReading = at("#controllers", noReport).page.tiles.merged.loaded === false &&
                       at("#controllers", noReport).page.tiles.direct.loaded === false;
seen.noReport = {"#controllers": drawn("#controllers", noReport), "#machine": drawn("#machine", noReport)};
seen.noRuns = {"#controllers": drawn("#controllers", noRuns), "#machine": drawn("#machine", noRuns)};
emit(seen);
""")
    assert out["tilesSayReading"] is True, "the tiles above the cards do say the report is still being read"
    stated = {}
    for route, text in out["noReport"].items():
        for words in ("0 tasks merged", "0 pieces of work done directly", "in the report names a version"):
            if words in text:
                stated.setdefault("without the report, " + route, []).append(words)
    for route, text in out["noRuns"].items():
        if "0 running now" in text:
            stated.setdefault("without the runs, " + route, []).append("0 running now")
    assert stated == {}, "a card states a count, or an absence, from a document the page does not hold"


def test_a_merged_task_that_names_no_controller_is_said_where_the_controllers_counts_are():
    """The Controllers page's first row counts every merged task; each card counts the merged tasks whose row
    in the report names that Controller. A row with no Controller name (`controller` null: the task's cost
    found no session to name, or its record is older than the name) is in the tile and on no card, and nothing
    says so: 4 above, 2 and 1 below. The page already has the line for work that names no Controller, said
    once under "Other names on the records"; it is fed only by a run's "not recorded"."""
    out = node_view(r"""
const r = copy(report);
r.claude_usage.tasks[3].controller = null;
delete r.claude_usage.tasks[3].who;
r.claude_usage.tasks[2].controller = "codex";
r.claude_usage.tasks[2].who = "Codex";
const page = at("#controllers", Object.assign({}, HELD, {report: r})).page;
emit({tile: page.tiles.merged.figure, cards: page.controllers.map(c => [c.name, c.merged]), others: page.others});
""")
    assert out["tile"] == "4"
    assert out["cards"] == [["Claude Code", "2 tasks merged"], ["Codex", "1 task merged"]]
    assert any(other["name"] is None for other in out["others"]), (
        "one merged task is counted in the first row and on no card, and the page does not say that work on "
        f"the records names no Controller: {out['others']}")


def test_a_newer_task_without_a_version_does_not_make_an_older_version_the_last_task():
    """Codex's finding of 2026-10-07, with its own test: a newer row that names no version must not leave an
    older task's version standing as the one the Controller "did its last task as"."""
    card = node_view(
        r"""
const r = copy(report);
const newer = copy(r.claude_usage.tasks[0]);
newer.run = "newer";
newer.merged_at = "2026-09-24T02:00:00+00:00";
newer.controller_versions = [];
r.claude_usage.tasks.unshift(newer);
const page = at("#controllers", Object.assign({}, HELD, {report: r})).page;
emit(page.controllers.find(function (c) { return c.recordedAs === "claude-code"; }));
"""
    )
    assert not card["last"].startswith("Did its last task as 2.1.289"), (
        "2.1.289 belongs to an older task; the newer task names no version"
    )
    assert card["last"] == ("The last task of its that names a version was done as 2.1.289, today, 01:52. "
                            "Its newer work names none.")
