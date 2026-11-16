"""The report build (ROU-107) on the console's page: the founder's four answers of 2026-10-08 (1 A to 4 A) and
FIX-6, MEAS-1 and MEAS-4 as he reworded them on 2026-10-15, as `report --json` (the console's `/api/report`)
now gives them.

- 1 A: "Failures" are attempts that did not run or that broke. An attempt whose own review said fail is SENT
  BACK, not a failure: counted, and attributed, on a line of its own, and the track record keeps it per model.
- 2 A: tasks first. The Merged tile says how many merged at the first attempt and how many after more than one.
- 3 A (the charter's principle 1 as he edited it, MEAS-4): the share is of ALL delegated attempts, those put down
  to Routemark or the contract whether they failed or were sent back, with the count not yet attributed beside it.
- 4 A: the overrides a merge record keeps (credential findings cleared, reviews waived, failed checks accepted) are
  stated beside it, none called a defect, outside the share.

The page keeps its own rules: figures first, notes one click down, nothing reordered, no figure worked out where
a document gives one, no stop. Every word here is on the round's words sheet, `WORDS-C.md`, for his yes.

This file uses tests/test_console_page.py's prelude, fake DOM and built home, as the skills tests do.
"""

from __future__ import annotations

import json
import re

from test_console_page import FAKE_DOM, _fixture, _read, _served_for_a_built_home, node_view
from test_discover import machine  # noqa: F401  (fixture)

# R's own fixture, as its words sheet tells it (WORDS-R.md): seven tasks over nine attempts; two merged at the
# first attempt and two after more than one; three failures (two that did not run, one that broke); two sent
# back, in two tasks, one of which merged; one put down to Routemark; two not yet attributed; one of each override.
BUILT = r"""
function built() {
  const r = copy(report);
  Object.assign(r.delegated, {chains_total: 7, merged: 4, merged_at_the_first_attempt: 2, merged_after_more_than_one: 2,
                              abandoned: 2, abandoned_set_aside: 1, in_flight: 1, attempts_total: 9,
                              attempts_per_merged_task: "2.00", attempts_of_finished_tasks: 8});
  r.failures = {counted: 3, failed_to_run: 2, failed_after_work: 1, definition: "FAILED, AS THE REPORT SAYS IT.",
                by_attribution: {delegate: 0, routemark: 1, contract: 0, environment: 1, unattributed: 1}};
  r.sent_back = {counted: 2, tasks: 2, tasks_merged: 1, definition: "SENT BACK, AS THE REPORT SAYS IT.",
                 by_attribution: {delegate: 1, routemark: 0, contract: 0, environment: 0, unattributed: 1}};
  r.routemark_or_contract = {counted: 1, attempts: 9, share: 1 / 9, not_yet_attributed: 2, target: "under 10%"};
  r.overrides = {credential_findings_cleared: 1, reviews_waived: 1, failed_checks_accepted: 1};
  Object.assign(r.track_record.by_delegate[0], {
    attempts: 9, failed: 3, failed_by: {delegate: 0, routemark: 1, contract: 0, environment: 1, unattributed: 1},
    sent_back: 2, sent_back_by: {delegate: 1, routemark: 0, contract: 0, environment: 0, unattributed: 1}});
  return {runs, attention, report: r, disk};
}
function withReport(change) {
  const r = copy(report);
  change(r);
  return {runs, attention, report: r, disk};
}
const K3 = "#overview~kimi-code-plan-global~k3";
"""

THIN = "· "


def _view(script: str):
    return node_view(BUILT + script)


# ---------------------------------------------------------------- 2 A: tasks first


def test_the_merged_tile_says_how_many_merged_at_the_first_attempt_and_how_many_after_more_than_one():
    out = _view(FAKE_DOM + r"""
const older = withReport(r => { delete r.delegated.merged_at_the_first_attempt; delete r.delegated.merged_after_more_than_one; });
mod.draw(at("#overview", built()));
emit({plain: at("#overview").page.tiles.merged, both: at("#overview", built()).page.tiles.merged,
      narrowed: at(K3).page.tiles.merged, older: at("#overview", older).page.tiles.merged,
      drawn: textsOf(withClass(hosts["view"], "tile-merged")[0])});
""")
    assert out["plain"]["firsts"] == f"3 at the first attempt {THIN} 1 after more than one"
    assert out["plain"]["line"] == "of 4 tasks", "the tasks line beside it is as it was"
    assert out["both"]["firsts"] == f"2 at the first attempt {THIN} 2 after more than one"
    assert out["both"]["firsts"] in out["drawn"]
    # Narrowed to one delegate there is no such split in its track record, and the page works out none.
    assert out["narrowed"]["firsts"] is None
    # A document that does not give the two figures is not read as two zeros.
    assert out["older"]["firsts"] is None


# ---------------------------------------------------------------- attempts per merged task (TEAM-3, 2026-10-16)


def test_the_attempts_tile_prints_the_figure_the_report_published_and_no_figure_where_nothing_merged():
    """His answers 4 and 9 of 2026-10-16: the console shows the report's figure, one figure with one definition.
    The page prints the string the report published and works nothing out: the fixture's own counts, 5 attempts
    over 4 merged tasks, would give 1.25, and the page says 7.77 because the report did."""
    out = _view(FAKE_DOM + r"""
const published = withReport(r => { r.delegated.attempts_per_merged_task = "7.77"; });
mod.draw(at("#overview", published));
const drawn = textsOf(withClass(hosts["view"], "tile-attempts")[0]);
const nothing = withReport(r => {
  Object.assign(r.delegated, {chains_total: 1, merged: 0, merged_at_the_first_attempt: 0, merged_after_more_than_one: 0,
                              abandoned: 1, in_flight: 0, attempts_total: 2, attempts_per_merged_task: null,
                              attempts_of_finished_tasks: 2});
  r.delegated.tasks = [Object.assign(copy(r.delegated.tasks[0]), {outcome: "abandoned", attempts: 2})];
});
mod.draw(at("#overview", nothing));
const drawnNothing = textsOf(withClass(hosts["view"], "tile-attempts")[0]);
mod.draw(at(K3));
const drawnNarrowed = textsOf(withClass(hosts["view"], "tile-attempts")[0]);
emit({tile: at("#overview", published).page.tiles.attempts, drawn, nothing: at("#overview", nothing).page.tiles.attempts,
      drawnNothing, narrowed: at(K3).page.tiles.attempts, drawnNarrowed,
      trackRow: at("#delegates").page.table.rows[0].attempts});
""")
    tile = out["tile"]
    assert (tile["perTask"], tile["side"]) == ("7.77", "5 attempts"), tile
    assert tile["line"] == "5 attempts over 4 merged tasks, abandoned tasks' attempts included.", tile
    for words in ("Attempts per merged task", "7.77", tile["line"]):
        assert words in out["drawn"], (words, out["drawn"])
    # Nothing merged, and an attempt made: no figure, never 0 and never a division.
    nothing = out["nothing"]
    assert (nothing["perTask"], nothing["line"]) == ("No figure", "No task has merged yet: 2 attempts, 0 merged."), nothing
    for words in ("Attempts per merged task", "No figure", "No task has merged yet: 2 attempts, 0 merged."):
        assert words in out["drawnNothing"], (words, out["drawnNothing"])
    # Narrowed to one delegate the tile keeps the track record's count, and says so.
    assert out["drawnNarrowed"][0] == "Attempts per finished task", out["drawnNarrowed"]
    assert out["narrowed"]["perTask"] == out["trackRow"], out["narrowed"]


def test_the_attempts_tile_counts_the_numerator_the_report_published_where_a_task_in_flight_shares_an_attempt():
    """His 14 A of 2026-10-16 (finding P1): the count beside the figure is the figure's own numerator,
    `delegated.attempts_of_finished_tasks`, as the report published it. X sent back, Y after X abandoned, Z after X
    in flight: the abandoned task [X, Y] and the in-flight one [X, Z] share X. The page's own arithmetic, the
    attempts in all less every attempt an in-flight task names, takes X away twice."""
    out = _view(FAKE_DOM + r"""
function shared(merged) {
  return withReport(r => {
    const row = r.delegated.tasks[0];
    const abandoned = Object.assign(copy(row), {run: "20260924T200000-ab0001", attempts: 2, outcome: "abandoned"});
    const going = Object.assign(copy(row), {run: "20260924T200000-ff0001", attempts: 2, outcome: "in-flight"});
    r.delegated.tasks = (merged ? r.delegated.tasks : []).concat([abandoned, going]);
    Object.assign(r.delegated, merged
      ? {chains_total: 6, merged: 4, abandoned: 1, in_flight: 1, attempts_total: 8,
         attempts_per_merged_task: "1.75", attempts_of_finished_tasks: 7}
      : {chains_total: 2, merged: 0, merged_at_the_first_attempt: 0, merged_after_more_than_one: 0, abandoned: 1,
         in_flight: 1, attempts_total: 3, attempts_per_merged_task: null, attempts_of_finished_tasks: 2});
  });
}
const four = shared(true);
mod.draw(at("#overview", four));
const drawn = textsOf(withClass(hosts["view"], "tile-attempts")[0]);
emit({tile: at("#overview", four).page.tiles.attempts, drawn, nothing: at("#overview", shared(false)).page.tiles.attempts});
""")
    tile = out["tile"]
    assert (tile["perTask"], tile["side"]) == ("1.75", "7 attempts"), tile
    assert tile["line"].startswith("7 attempts over 4 merged tasks, abandoned tasks' attempts included."), tile
    for words in ("7 attempts", tile["line"]):
        assert words in out["drawn"], (words, out["drawn"])
    nothing = out["nothing"]
    assert (nothing["perTask"], nothing["line"]) == ("No figure", "No task has merged yet: 2 attempts, 0 merged."), nothing
    assert nothing["side"] == "2 attempts", "the tile's side and its line give two counts"


def test_the_delegates_column_says_attempts_per_finished_task():
    out = _view(FAKE_DOM + r"""
mod.draw(at("#delegates"));
const delegates = withClass(hosts["view"], "th").map(n => n.textContent);
mod.draw(at("#overview"));
emit({delegates, overview: withClass(hosts["view"], "th").map(n => n.textContent)});
""")
    for heads in (out["delegates"], out["overview"]):
        assert "Attempts per finished task" in heads, heads
        assert "Attempts per task" not in heads, heads


# ---------------------------------------------------------------- 3 A: the share, of all delegated attempts


def test_the_share_tile_is_of_all_delegated_attempts_with_the_count_not_yet_attributed_beside_it():
    out = _view(FAKE_DOM + r"""
const none = withReport(r => {
  r.delegated.attempts_total = 0;
  r.routemark_or_contract = {counted: 0, attempts: 0, share: null, not_yet_attributed: 0, target: "under 10%"};
});
const old = withReport(r => { delete r.routemark_or_contract; r.failures.share_routemark_or_contract = 0.5; });
const one = withReport(r => { r.routemark_or_contract = {counted: 1, attempts: 1, share: 1, not_yet_attributed: 1,
                                                          target: "under 10%"}; });
mod.draw(at("#overview", built()));
const drawn = withClass(hosts["view"], "tile-share")[0];
const dial = [];
walk(drawn, n => { if (n.ns && n.attributes["aria-label"]) dial.push(n.attributes["aria-label"]); });
emit({both: at("#overview", built()).page.tiles.share, plain: at("#overview").page.tiles.share,
      none: at("#overview", none).page.tiles.share, old: at("#overview", old).page.tiles.share,
      one: at("#overview", one).page.tiles.share, narrowed: at(K3, built()).page.tiles.share,
      narrowedPlain: at(K3).page.tiles.share, drawn: textsOf(drawn), dial});
""")
    both = out["both"]
    # The report's own figure, said as the report says it (one decimal): 1 of 9 is 11.1%, over the target.
    assert (both["percent"], both["over"], both["side"]) == ("11.1%", True, "target under 10%")
    assert both["line"] == "of all 9 delegated attempts: 1 put down to Routemark or the contract"
    assert both["notYet"] == "2 that failed or were sent back are not yet attributed."
    assert both["label"] == ("11.1% of all 9 delegated attempts were put down to Routemark or the contract; "
                             "the target is under 10%")
    for words in ("Routemark or contract", "target under 10%", "11.1%", both["line"], both["notYet"]):
        assert words in out["drawn"], words
    assert out["dial"] == [both["label"]]
    plain = out["plain"]
    assert (plain["percent"], plain["over"]) == ("0.0%", False)
    assert plain["line"] == "of all 5 delegated attempts: 0 put down to Routemark or the contract"
    assert plain["notYet"] is None, "nothing unattributed is not said"
    assert out["one"]["line"] == "of all 1 delegated attempt: 1 put down to Routemark or the contract"
    assert out["one"]["notYet"] == "1 that failed or was sent back is not yet attributed."
    # A share of nothing is not worked out, and the old share of attributed failures is not read any more.
    assert out["none"]["empty"] == "No attempt has been delegated yet." and "percent" not in out["none"]
    assert out["old"]["empty"] == "The report gives no share." and "percent" not in out["old"]
    # Narrowed to one delegate: the same share over its own track record, failed and sent back together.
    narrowed = out["narrowed"]
    assert (narrowed["percent"], narrowed["over"]) == ("11.1%", True)
    assert narrowed["line"] == "of its 9 delegated attempts: 1 put down to Routemark or the contract"
    assert narrowed["notYet"] == "2 that failed or were sent back are not yet attributed."
    assert out["narrowedPlain"]["line"] == "of its 5 delegated attempts: 0 put down to Routemark or the contract"


def test_the_narrowed_share_counts_an_attempt_sent_back_and_put_down_to_the_contract():
    """Review B (B1): narrowed to one delegate, the share counts the attempts sent back that were put down to
    Routemark or the contract, beside the failures. The narrowed row of the fixture had none, so a page that
    left the work sent back out of that count passed every test. Here one is the contract's."""
    out = _view(FAKE_DOM + r"""
const docs = built();
Object.assign(docs.report.track_record.by_delegate[0], {
  sent_back: 2, sent_back_by: {delegate: 0, routemark: 0, contract: 1, environment: 0, unattributed: 1}});
emit({share: at(K3, docs).page.tiles.share, whose: at(K3, docs).page.whose});
""")
    share = out["share"]
    assert share["line"] == "of its 9 delegated attempts: 2 put down to Routemark or the contract", share
    assert (share["percent"], share["notYet"]) == ("22.2%", "2 that failed or were sent back are not yet attributed.")
    assert out["whose"]["footer"] == ("Routemark and the contract together: 2 of its 9 delegated attempts, 22.2%. "
                                      "The target is under 10%.")


# ---------------------------------------------------------------- 1 A and 4 A: failures, work sent back, overrides


def test_the_whose_card_says_the_failures_and_the_work_sent_back_each_on_a_line_of_its_own():
    out = _view(FAKE_DOM + r"""
const clean = withReport(r => {
  r.sent_back.counted = 0; r.sent_back.tasks = 0; r.sent_back.tasks_merged = 0;
  r.sent_back.by_attribution = {delegate: 0, routemark: 0, contract: 0, environment: 0, unattributed: 0};
});
const noAttempt = withReport(r => {
  Object.assign(r.delegated, {chains_total: 0, merged: 0, merged_at_the_first_attempt: 0,
                              merged_after_more_than_one: 0, abandoned: 0, abandoned_set_aside: 0, in_flight: 0,
                              attempts_total: 0, attempts_per_merged_task: null, attempts_of_finished_tasks: 0});
});
mod.draw(at("#overview", built()));
const panel = withClass(hosts["view"], "panel-whose")[0];
const folds = withClass(panel, "fold").map(f => [f.getAttribute("data-open"), f.open === true,
                                                  f.children[0].textContent, textsOf(f).slice(1)]);
emit({both: at("#overview", built()).page.whose, plain: at("#overview").page.whose,
      clean: at("#overview", clean).page.whose, unmerged: at("#overview", {runs, attention, report: reportF, disk}).page.whose,
      noAttempt: at("#overview", noAttempt).page.whose,
      narrowed: at(K3, built()).page.whose, heading: headings(panel, "H2"), texts: textsOf(panel), folds,
      title: panel.getAttribute("title")});
""")
    both = out["both"]
    assert (both["centre"], both["centreWords"], both["count"]) == ("5", ["failed or", "sent back"], "3 attributed")
    # Whose they were, failed and sent back together, as the report's "Attributed (the 5 that failed or were
    # sent back)" line says it, in the report's own order.
    assert [(r["key"], r["n"]) for r in both["rows"]] == [("delegate", 1), ("routemark", 1), ("contract", 0),
                                                           ("environment", 1), ("unattributed", 2)]
    assert both["failures"] == "Failures: 3 attempts: 2 that did not run, 1 that did work and then broke."
    assert both["sentBack"] == "Sent back by review: 2 attempts, in 2 tasks; 1 of those tasks went on to merge."
    assert both["footer"] == ("Routemark and the contract together: 1 of all 9 delegated attempts, 11.1%. "
                              "The target is under 10%.")
    assert both["overrides"] == ("Overrides at a merge: 1 credential finding cleared, 1 review waived, "
                                 "1 failed check accepted")
    assert both["label"] == "5 attempts failed or were sent back, as your Controller attributed them"
    assert both["definition"] == "Failed: FAILED, AS THE REPORT SAYS IT. Sent back: SENT BACK, AS THE REPORT SAYS IT."
    # Drawn: the figures on the card, the note on the overrides one click down.
    assert out["heading"] == ["Failed or sent back"]
    assert "3 attributed" in out["texts"] and "As your Controller attributed them" in out["texts"]
    for words in (both["failures"], both["sentBack"], both["footer"]):
        assert words in out["texts"], words
    assert out["folds"] == [["overview/overrides", False, both["overrides"],
                             ["Stated, not counted as defects, and outside the share."]]]
    assert out["title"] == both["definition"]
    plain = out["plain"]
    assert (plain["centre"], plain["failures"]) == ("1", "Failures: none.")
    assert plain["sentBack"] == "Sent back by review: 1 attempt, in 1 task; 1 of those tasks went on to merge."
    assert plain["overrides"] == ("Overrides at a merge: 0 credential findings cleared, 0 reviews waived, "
                                  "0 failed checks accepted")
    # Nothing failed or sent back: said so, and the overrides are still stated.
    clean = out["clean"]
    assert clean["empty"] == "No attempt has failed or been sent back." and clean["rows"] == []
    assert clean["overrides"] == plain["overrides"]
    # Nothing merged: the overrides are stated all the same, whenever there is an attempt (D4, the founder,
    # 2026-10-15: the condition "only when a task merged" went); with no attempt at all they are not said.
    assert out["unmerged"]["overrides"] == plain["overrides"]
    assert out["unmerged"]["overridesNote"] == "Stated, not counted as defects, and outside the share."
    assert out["noAttempt"]["overrides"] is None and out["noAttempt"]["overridesNote"] is None
    assert out["unmerged"]["sentBack"] == "Sent back by review: 2 attempts, in 1 task; 0 of those tasks went on to merge."
    # Narrowed to one delegate: its track record's two counts, with no split it does not keep, and no overrides,
    # which are not kept per delegate.
    narrowed = out["narrowed"]
    assert (narrowed["centre"], narrowed["failures"], narrowed["sentBack"]) == (
        "5", "Failures: 3 attempts.", "Sent back by review: 2 attempts.")
    assert narrowed["footer"] == ("Routemark and the contract together: 1 of its 9 delegated attempts, 11.1%. "
                                  "The target is under 10%.")
    assert narrowed["overrides"] is None


def test_the_runs_page_counts_the_work_sent_back_on_a_tile_of_its_own_beside_the_failed_attempts():
    out = _view(FAKE_DOM + r"""
mod.draw(at("#runs", built()));
emit({tiles: at("#runs", built()).page.tiles, plain: at("#runs").page.tiles.sentBack,
      labels: firstRow(hosts["view"]), before: at("#runs", {}).page.tiles.sentBack});
""")
    tiles = out["tiles"]
    assert list(tiles) == ["running", "decisions", "finished", "failed", "sentBack"]
    assert out["labels"] == ["Running now", "Waiting for a decision", "Finished", "Failed attempts", "Sent back by review"]
    failed, sent = tiles["failed"], tiles["sentBack"]
    assert (failed["figure"], failed["line"]) == ("3", "Routemark 1 · environment 1 · not attributed 1")
    assert (sent["label"], sent["figure"], sent["line"]) == ("Sent back by review", "2", "Delegate 1 · not attributed 1")
    assert sent["notes"] == ["In 2 tasks; 1 of those tasks went on to merge."]
    assert [(r["key"], r["n"]) for r in sent["split"] if r["n"]] == [("delegate", 1), ("unattributed", 1)]
    assert sent["jump"] is None, "the list of what finished is not a list of the work sent back"
    assert (out["plain"]["figure"], out["plain"]["line"]) == ("1", "Delegate 1")
    assert out["plain"]["notes"] == ["In 1 task; 1 of those tasks went on to merge."]
    assert out["before"] == {"loaded": False, "label": "Sent back by review"}


def test_the_finished_list_and_a_runs_route_say_an_attempt_sent_back_and_whose_it_was():
    """X2 and B8 (the fix pass, 2026-10-15): `/api/attention`'s finished row carries `sent_back`, and with it whose
    the attempt was. The page shows it as sent back, not as a failure, with whose it was, where it shows a
    failure's: the pill, the line beneath the row, and the run's route built from the records. Before, such an
    attempt read "Ended" with no attribution."""
    out = _view(FAKE_DOM + r"""
const id = "20260924T153000-55aa77";
function sentBack(change) {
  const a = copy(attention);
  Object.assign(a.finished.filter(x => x.run === id)[0], {failed: false, sent_back: true, whose: "contract",
                why: "the contract named no test.", attributed_by: "claude-code"}, change);
  return {runs, attention: a, report, disk};
}
const docs = sentBack({});
const unattributed = sentBack({whose: "unattributed", why: null, attributed_by: null});
function rowOf(d) { return at("#runs", d).page.finished.rows.filter(r => r.run === id)[0]; }
function legOf(d) {
  return at("#run-" + id, Object.assign({run: {[id]: null}}, d)).page.route.legs.filter(l => l.run === id)[0];
}
mod.draw(at("#runs", docs));
const drawn = textsOf(withClass(hosts["view"], "t-finished")[0]);
mod.draw(at("#runs", unattributed));
const drawnUnattributed = textsOf(withClass(hosts["view"], "t-finished")[0]);
emit({row: rowOf(docs), rowUnattributed: rowOf(unattributed), failedRow: rowOf({runs, attention, report, disk}),
      leg: legOf(docs), drawn, drawnUnattributed});
""")
    row = out["row"]
    assert row["pill"] == {"tone": "waiting", "label": "Sent back"}
    assert (row["failure"]["whose"], row["failure"]["owner"], row["failure"]["text"], row["failure"]["by"]) == (
        "contract", "The contract's", "the contract named no test", "claude-code")
    assert "Sent back" in out["drawn"] and "The contract's, " in out["drawn"]
    # Not yet attributed: said as sent back, where a failure's says "Failed; not yet attributed."
    assert out["rowUnattributed"]["failure"]["whose"] == "unattributed"
    assert "Sent back; not yet attributed." in out["drawnUnattributed"]
    assert "Failed; not yet attributed." not in out["drawnUnattributed"]
    # A failure is said as before.
    assert out["failedRow"]["pill"] == {"tone": "failed", "label": "Failed"}
    # The run's route, built from the records: the same pill, and whose it was beneath.
    leg = out["leg"]
    assert leg["verdict"]["label"] == "Sent back" and leg["why"]["owner"] == "The contract's"
    assert leg["square"] != "failed"


# ---------------------------------------------------------------- 1 A: the track record keeps it per model


def test_the_track_record_says_what_was_sent_back_apart_from_what_failed():
    out = _view(FAKE_DOM + r"""
const page = at("#delegates", Object.assign({}, HELD, built())).page;
mod.draw(at("#delegates", HELD));
const delegatesTexts = textsOf(hosts["view"]);
const delegatesHeads = withClass(hosts["view"], "th").map(n => n.textContent);
const delegateDocs = Object.assign({}, HELD);
mod.draw(at("#delegate-kimi-code-plan-global~k3", delegateDocs));
const delegateView = hosts["view"];
const kindsTable = withClass(delegateView, "t-kinds")[0];
const drawnDelegate = {labels: firstRow(delegateView), texts: textsOf(delegateView),
                       kindHeads: withClass(kindsTable, "th").map(n => n.textContent),
                       pips: withClass(kindsTable, "pip").map(n => n.classes.join(" "))};
mod.draw(at("#overview"));
emit({tiles: page.tiles, row: page.table.rows[0], harness: at("#delegates", HELD).page.harnesses[0].summary,
      delegatesTexts, delegatesHeads, overviewHeads: withClass(hosts["view"], "th").map(n => n.textContent),
      delegate: at("#delegate-kimi-code-plan-global~k3", delegateDocs).page,
      delegateLabels: drawnDelegate.labels, delegateTexts: drawnDelegate.texts,
      kindHeads: drawnDelegate.kindHeads, pips: drawnDelegate.pips});
""")
    tiles = out["tiles"]
    assert list(tiles) == ["harnesses", "providers", "models", "tasks", "failed", "sentBack"]
    assert (tiles["failed"]["figure"], tiles["sentBack"]["label"], tiles["sentBack"]["figure"]) == (
        "3", "Sent back by review", "2")
    assert (out["row"]["failed"], out["row"]["sentBack"]) == (3, 2)
    assert out["harness"] == ("4 providers listed · 3 models used here · 4 tasks · 0 failed attempts · "
                              "1 sent back by review")
    assert "4 tasks · 1.3 attempts per task · 0 failed attempts · 1 sent back by review" in out["delegatesTexts"]
    # The table has a column of its own for it, beside Failed, on the overview and on Delegates.
    for heads in (out["delegatesHeads"], out["overviewHeads"]):
        assert heads[heads.index("Failed") + 1] == "Sent back", heads
    # A delegate's own page: a tile of its own, and a column and a pip of its own for each kind of task.
    delegate = out["delegate"]
    assert list(delegate["tiles"]) == ["tasks", "merged", "attempts", "failed", "sentBack", "moved"]
    assert (delegate["tiles"]["sentBack"]["figure"], delegate["tiles"]["sentBack"]["line"]) == ("1", "Delegate 1")
    assert out["delegateLabels"] == ["Tasks", "Merged", "Attempts per finished task", "Failed attempts",
                                     "Sent back by review", "This delegate spent"]
    kinds = {k["kind"]: k for k in delegate["kinds"]}
    pair, fan = kinds["same-line pair demo"], kinds["fan-out demo"]
    assert (pair["failed"], pair["sentBack"], pair["pips"], pair["whose"]) == (0, 1, ["sent", "other", "other"],
                                                                               "delegate 1")
    assert (fan["failed"], fan["sentBack"], fan["pips"], fan["whose"]) == (0, 0, ["other", "other"], "—")
    assert out["kindHeads"] == ["Kind", "Tasks", "Attempts", "Failed", "Sent back", "Whose", "Delegate spent"]
    assert "pip tone-dot-sent" in out["pips"]
    for words in ("A failed attempt", "An attempt sent back by review", "Another attempt"):
        assert words in out["delegateTexts"], words


def test_this_machine_says_what_counts_as_sent_back_beside_what_counts_as_a_failed_attempt():
    report_doc = _fixture("report.json")
    out = node_view(r"""
emit(at("#machine", HELD).page.definitions);
""")
    titles = [d["title"] for d in out]
    assert titles[:2] == ["What counts as a failed attempt", "What counts as sent back by review"]
    assert out[0]["text"] == report_doc["failures"]["definition"]
    assert out[1]["text"] == report_doc["sent_back"]["definition"]


# ---------------------------------------------------------------- what the server builds, and the fixtures


NEW_SECTIONS = ("failures", "sent_back", "routemark_or_contract", "overrides")


def test_the_page_reads_the_failures_the_work_sent_back_the_share_and_the_overrides_the_server_builds(machine):
    served = _served_for_a_built_home(machine)
    docs = served["docs"]
    report_doc = docs["report"]
    assert report_doc["sent_back"]["counted"] >= 1, "the built home holds an attempt its review sent back"
    out = node_view(r"""
const docs = %s;
function page(route) { return mod.view(docs, null, docs.attention.now, {route, zone: "UTC"}).page; }
emit({share: page("#overview").tiles.share, whose: page("#overview").whose, merged: page("#overview").tiles.merged,
      runs: page("#runs").tiles, delegates: page("#delegates").table.rows});
""" % json.dumps(docs))
    share = report_doc["routemark_or_contract"]
    assert out["share"]["percent"] == f"{share['share'] * 100:.1f}%"
    assert out["share"]["line"] == (f"of all {share['attempts']} delegated attempts: {share['counted']} put down to "
                                    "Routemark or the contract")
    failures, sent = report_doc["failures"], report_doc["sent_back"]
    assert out["whose"]["centre"] == str(failures["counted"] + sent["counted"])
    assert (out["runs"]["failed"]["figure"], out["runs"]["sentBack"]["figure"]) == (
        str(failures["counted"]), str(sent["counted"]))
    delegated = report_doc["delegated"]
    assert out["merged"]["firsts"] == (f"{delegated['merged_at_the_first_attempt']} at the first attempt ·  "
                                       f"{delegated['merged_after_more_than_one']} after more than one")
    track = report_doc["track_record"]["by_delegate"]
    assert [row["sentBack"] for row in out["delegates"]] == [row["sent_back"] for row in track]
    # A tripwire, as the built-home test keeps for the attention lists: every key of the four sections the
    # build added or changed is named in console.js, and the names the build removed are read nowhere.
    js = _read("console.js")
    keys = set().union(*(report_doc[name] for name in NEW_SECTIONS)) | {"sent_back", "sent_back_by"} \
        | {"merged_at_the_first_attempt", "merged_after_more_than_one"}
    unnamed = sorted(key for key in keys if not re.search(r"[.]%s\b|\"%s\"" % (re.escape(key), re.escape(key)), js))
    assert unnamed == [], "keys of report --json the page never reads"
    for gone in ("share_routemark_or_contract", "failed_review", "failures.attributed"):
        assert gone not in js, gone
    # The hand-written fixtures the page's tests read have the shape the server sends, section by section.
    for name in ("report.json", "report_with_failures.json"):
        fixture = _fixture(name)
        for section in NEW_SECTIONS:
            assert list(fixture[section]) == list(report_doc[section]), (name, section)
            if "by_attribution" in report_doc[section]:
                assert list(fixture[section]["by_attribution"]) == list(report_doc[section]["by_attribution"])
        for row in fixture["track_record"]["by_delegate"]:
            assert [k for k in row if k != "by_kind"] == [k for k in track[0] if k != "by_kind"], name
        assert [k for k in fixture["delegated"] if k != "tasks"] == [k for k in delegated if k != "tasks"], name
