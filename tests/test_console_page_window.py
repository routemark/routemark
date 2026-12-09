"""CON-1 and MEAS-10: the console's page narrowed to a window of days.

The founder's words, 2026-12-08: the views that give figures over finished tasks can be narrowed to a window
of days, by MEAS-10's one reading: this month, this quarter, the year to date, the last 30, 60 or 90 days, or a
first and a last day. The page says the window wherever it gives a figure and keeps the choice in the page's
address and nowhere else. What is waiting on the user and the live runs are shown whatever the window.

The page turns a choice into two days and asks `/api/report?from=DAY&to=DAY` (either or both); it never places
a task in time itself. A report document with no `window` key is the whole record; under a window the document
says the window it was read for, and a document whose window is not the one asked is never shown under the
window's name. These tests run the page's script under node, as tests/test_console_page.py does, with its
prelude, its fake DOM and its wired loop.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

import pytest

from test_console_page import FAKE_DOM, JS_PRELUDE, ROOT, ROUTES, WIRED, node_view, run_node

NODE = shutil.which("node")

PRESETS = ["this-month", "this-quarter", "year-to-date", "last-30-days", "last-60-days", "last-90-days"]


def run_node_in(script: str, zone: str):
    """The page's script under node with the machine's local zone set to `zone`."""
    if NODE is None:
        pytest.skip("node is not installed")
    env = dict(os.environ, TZ=zone)
    proc = subprocess.run([NODE, "-"], input=script, capture_output=True, text=True, cwd=ROOT, timeout=60,
                          env=env)
    assert proc.returncode == 0, f"node failed:\n{proc.stderr}\nscript:\n{script[-3000:]}"
    return json.loads(proc.stdout)


# A window's document: the whole record's fixture with the window it was read for, and figures of its own
# wherever a view reads one (the tasks, the track record, the reviewers, direct work, the Controller's own
# cost and the delegate's tokens), so that which document the page shows a figure from can be told apart.
WINDOWED = r"""
function windowed(from, to, open, none) {
  const doc = copy(report);
  doc.window = {from: from, to: to, open: open === undefined ? 0 : open, no_closing_time: none === undefined ? 0 : none};
  doc.delegated.merged = 3;
  doc.delegated.chains_total = 3;
  doc.delegated.tasks = doc.delegated.tasks.slice(0, 3);
  doc.delegated.merged_totals.tokens_moved_to_delegate = 123456;
  doc.reviewers.reviews = 7;
  doc.reviewers.by_reviewer = [{harness: "claude-code", model: "claude-opus-5-5", reviews: 7, rejected: 3, adversarial: 2}];
  Object.assign(doc.track_record.by_delegate[0],
                {tasks: 3, merged: 3, attempts: 6, failed: 2, sent_back: 2, tokens_moved_to_delegate: 123456});
  doc.direct = {total: 6, ended: 5};
  doc.claude_usage.headline.loop_per_task = 13579;
  Object.assign(doc.projects[0], {chains_total: 3, merged: 3, tokens_moved_to_delegate: 123456});
  return doc;
}
const NOV = {from: "2026-11-01", to: "2026-11-30"};
const NOV_DOC = windowed("2026-11-01", "2026-11-30", 2, 1);
function inWindow(route, docs, days) {
  return mod.view(docs, null, NOW, {route: route, zone: "UTC", window: days === undefined ? NOV : days});
}
"""


# ---------------------------------------------------------------- 1. each preset, as two days


def _days(zone: str, when: str):
    return run_node_in(JS_PRELUDE + r"""
const now = new Date(%s);
const out = {};
for (const preset of %s) out[preset] = mod.daysOf({preset: preset}, now);
emit(out);
""" % (json.dumps(when), json.dumps(PRESETS)), zone)


def test_each_preset_names_two_local_days_ending_today():
    """Today is the local day of the machine the page runs on; each preset ends today, today included."""
    # The last day of a month.
    out = _days("UTC", "2026-11-30T12:00:00Z")
    assert out == {"this-month": {"from": "2026-11-01", "to": "2026-11-30"},
                   "this-quarter": {"from": "2026-10-01", "to": "2026-11-30"},
                   "year-to-date": {"from": "2026-01-01", "to": "2026-11-30"},
                   "last-30-days": {"from": "2026-11-01", "to": "2026-11-30"},
                   "last-60-days": {"from": "2026-10-02", "to": "2026-11-30"},
                   "last-90-days": {"from": "2026-09-02", "to": "2026-11-30"}}
    # A quarter's first day.
    out = _days("UTC", "2026-07-01T08:00:00Z")
    assert out["this-quarter"] == {"from": "2026-07-01", "to": "2026-07-01"}
    assert out["this-month"] == {"from": "2026-07-01", "to": "2026-07-01"}
    assert out["last-30-days"] == {"from": "2026-06-02", "to": "2026-07-01"}
    # 29 February.
    out = _days("UTC", "2028-02-29T10:00:00Z")
    assert out["this-month"] == {"from": "2028-02-01", "to": "2028-02-29"}
    assert out["this-quarter"] == {"from": "2028-01-01", "to": "2028-02-29"}
    assert out["last-60-days"] == {"from": "2028-01-01", "to": "2028-02-29"}
    assert out["last-30-days"] == {"from": "2028-01-31", "to": "2028-02-29"}
    # 1 January.
    out = _days("UTC", "2027-01-01T00:30:00Z")
    assert out["year-to-date"] == {"from": "2027-01-01", "to": "2027-01-01"}
    assert out["this-quarter"] == {"from": "2027-01-01", "to": "2027-01-01"}
    assert out["last-90-days"] == {"from": "2026-10-04", "to": "2027-01-01"}


def test_a_late_evening_is_still_the_local_day_when_utc_is_already_tomorrow():
    out = _days("America/Los_Angeles", "2026-11-30T23:30:00-08:00")
    assert out["this-month"] == {"from": "2026-11-01", "to": "2026-11-30"}
    assert out["this-quarter"] == {"from": "2026-10-01", "to": "2026-11-30"}
    assert out["last-30-days"] == {"from": "2026-11-01", "to": "2026-11-30"}
    out = _days("Asia/Tokyo", "2026-12-31T16:30:00Z")  # 1 January, 01:30 in Tokyo
    assert out["year-to-date"] == {"from": "2027-01-01", "to": "2027-01-01"}


def test_a_range_is_its_own_two_days():
    out = run_node_in(JS_PRELUDE + r"""
const now = new Date("2026-12-08T12:00:00Z");
emit([mod.daysOf({from: "2026-11-01", to: "2026-11-30"}, now), mod.daysOf({from: "2026-11-01", to: null}, now),
      mod.daysOf({from: null, to: "2026-11-30"}, now), mod.daysOf(null, now)]);
""", "UTC")
    assert out == [{"from": "2026-11-01", "to": "2026-11-30"}, {"from": "2026-11-01", "to": None},
                   {"from": None, "to": "2026-11-30"}, None]


# ---------------------------------------------------------------- 2. the choice, in the address


def test_every_choice_round_trips_through_the_address():
    choices = [{"preset": p} for p in PRESETS] + [
        {"from": "2026-11-01", "to": "2026-11-30"}, {"from": "2026-11-01", "to": None},
        {"from": None, "to": "2026-11-30"}, {"from": "2028-02-29", "to": "2028-02-29"}]
    out = node_view(r"""
const out = [];
for (const route of ["overview", "projects", "project-proj~2", "overview~kimi-code-plan-global~k3", "", "run-20260924T013743-c1d64d"]) {
  for (const choice of %s) {
    const address = mod.addressFor(route, choice);
    out.push({address: address, parsed: mod.parseAddress(address), route: mod.parseRoute("#" + route), choice: choice});
  }
}
emit(out);
""" % json.dumps(choices))
    for one in out:
        assert one["parsed"]["route"] == one["route"], one
        assert one["parsed"]["choice"] == one["choice"], one
        assert one["parsed"]["unreadable"] is False, one
        assert one["address"].startswith("#"), one


ADDRESSES = ["", "#", "#overview", "#runs", "#run-20260924T013743-c1d64d", "#project-proj~2",
             "#delegate-ollama-cloud~kimi-k3", "#waiting-question~x~1", "#overview~ollama-cloud~kimi-k3", "#machine",
             "#nonsense", "#run-<x>", "#run", "#delegates", "#controllers", "#controller", "#controllers-x", "#skills",
             "#skill-own~routemark-opencode-custom", "#skill-shipped~routemark", "#skill-own~a~b", "#skill",
             "#skills-x", "#skill-other~x", "#skill-own~", "#skill-own", "#skill-own~<x>", "#skill-shipped~a b",
             "#skill-own~..", "#skill-shipped~.", "#skill-own~.hidden", "#skill-own~a.b_c-d"] + ROUTES


def test_every_address_without_a_window_reads_as_it_did_and_is_the_whole_record():
    out = node_view(r"""
emit(%s.map(h => ({route: mod.parseRoute(h), parsed: mod.parseAddress(h)})));
""" % json.dumps(ADDRESSES))
    for address, one in zip(ADDRESSES, out):
        assert one["parsed"]["route"] == one["route"], address
        assert one["parsed"]["choice"] is None, address
        assert one["parsed"]["unreadable"] is False, address


UNREADABLE = ["#overview&window=last-7-days", "#overview&window=", "#overview&", "#overview&x=1",
              "#overview&from=2026-13-01", "#overview&from=2026-02-30", "#overview&from=26-11-01",
              "#overview&from=2026-11-30&to=2026-11-01", "#overview&window=this-month&from=2026-11-01",
              "#overview&from=2026-11-01&from=2026-11-02", "#overview&from=", "#overview&to=2026-11-31",
              "#overview&window=this-month&window=this-month", "#overview&from=2026-11-01T00:00"]


def test_a_window_that_cannot_be_read_is_the_whole_record_with_one_line():
    out = node_view(r"""
emit(%s.map(h => {
  const parsed = mod.parseAddress(h);
  return {parsed: parsed, bar: mod.windowBar(parsed, null, null, {})};
}));
""" % json.dumps(UNREADABLE))
    for address, one in zip(UNREADABLE, out):
        assert one["parsed"]["route"] == {"name": "overview", "key": None}, address
        assert one["parsed"]["choice"] is None, address
        assert one["parsed"]["unreadable"] is True, address
        assert one["bar"]["value"] == "whole", address
        assert one["bar"]["lines"] == [
            "The days in this address could not be read, so the figures are over the whole record."], address


def test_an_unreadable_window_asks_for_no_window_and_shows_no_window_name():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + r"""
location.hash = "#overview&from=2026-11-30&to=2026-11-01";
load();
answer("/api/runs", runs); answer("/api/attention", attention); answer("/api/report", report); answer("/api/disk", disk);
flush().then(() => {
  const asked = pending.map(r => r.path);
  const said = withClass(hosts["view"], "window-said").length;
  emit({asked: asked, said: said, bar: textsOf(hosts["window"])});
});
""")
    assert all(not path.startswith("/api/report?") for path in out["asked"]), out["asked"]
    assert out["said"] == 0
    assert "The days in this address could not be read, so the figures are over the whole record." in out["bar"]


# ---------------------------------------------------------------- 3. asking for the window's document


ASK = r"""
location.hash = "#machine";
load();
answer("/api/runs", runs); answer("/api/attention", attention); answer("/api/report", report); answer("/api/disk", disk);
const realNow = Date.now;
function change(hash) {
  location.hash = hash;
  for (const fn of window.listeners.hashchange || []) fn();
}
"""


def test_changing_the_window_asks_the_report_with_exactly_its_days_and_nothing_else():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + ASK + r"""
answer("/api/machine", machineDoc);
flush().then(() => {
  // A minute and more later, the machine's answer is old enough to be asked for again by a move to its page:
  // a change of window alone asks for none of it.
  Date.now = () => realNow() + 120000;
  const before = pending.length;
  change("#machine&from=2026-11-01&to=2026-11-30");
  return flush().then(() => {
    const first = pending.slice(before).map(r => r.path);
    const again = pending.length;
    change("#machine&from=2026-11-01");
    return flush().then(() => {
      const second = pending.slice(again).map(r => r.path);
      const third = pending.length;
      change("#machine&to=2026-11-30");
      return flush().then(() => {
        const fourth = pending.length;
        change("#machine");
        return flush().then(() => {
          emit({first: first, second: second, third: pending.slice(third, fourth).map(r => r.path),
                whole: pending.slice(fourth).map(r => r.path),
                methods: pending.map(r => (r.opts || {}).method || "GET")});
        });
      });
    });
  });
});
""")
    assert out["first"] == ["/api/report?from=2026-11-01&to=2026-11-30"]
    assert out["second"] == ["/api/report?from=2026-11-01"]
    assert out["third"] == ["/api/report?to=2026-11-30"]
    assert out["whole"] == [], "going back to the whole record asks nothing: the whole record is held"
    assert set(out["methods"]) == {"GET"}


def test_an_answer_for_an_older_window_or_another_window_is_never_shown_under_this_ones_name():
    out = run_node(JS_PRELUDE + WINDOWED + FAKE_DOM + WIRED + ASK + r"""
function figures() {
  return {said: withClass(hosts["view"], "window-said").map(n => n.textContent),
          merged: withClass(hosts["view"], "tile-merged").map(n => textsOf(n).join("|")).join(""),
          bar: textsOf(hosts["window"]).join("|")};
}
flush().then(() => {
  change("#overview&from=2026-11-01&to=2026-11-30");
  return flush();
}).then(() => {
  change("#overview&from=2026-10-01&to=2026-10-31");
  return flush();
}).then(() => {
  // The November ask answers late: it is not the current ask, and is not taken.
  answer("/api/report?from=2026-11-01&to=2026-11-30", NOV_DOC);
  return flush();
}).then(() => {
  const late = figures();
  // The October ask answers with a document read for November: not this window's, not shown under its name.
  answer("/api/report?from=2026-10-01&to=2026-10-31", NOV_DOC);
  return flush().then(() => {
    const wrong = figures();
    change("#overview&from=2026-10-01&to=2026-10-31&x=1");
    return flush().then(() => {
      change("#overview&from=2026-10-01&to=2026-10-31");
      return flush();
    }).then(() => {
      answer("/api/report?from=2026-10-01&to=2026-10-31", windowed("2026-10-01", "2026-10-31"));
      return flush();
    }).then(() => emit({late: late, wrong: wrong, right: figures()}));
  });
});
""")
    assert "Reading the records…" in out["late"]["merged"], out["late"]
    assert "|3|" not in "|" + out["late"]["merged"] + "|"
    assert all(said == "1 Oct to 31 Oct 2026" for said in out["late"]["said"]), out["late"]
    assert "|3|" not in "|" + out["wrong"]["merged"] + "|", out["wrong"]
    assert "The figures for these days could not be read." in out["wrong"]["bar"]
    assert "1 Oct to 31 Oct 2026" in out["right"]["said"]
    assert "3" in out["right"]["merged"].split("|"), out["right"]


def test_the_view_shows_a_window_document_only_for_the_days_it_was_read_for():
    out = node_view(WINDOWED + r"""
const tiles = docs => inWindow("#overview", docs).page.tiles.merged;
emit({right: tiles({runs, attention, report, disk, windowed: NOV_DOC}),
      other: tiles({runs, attention, report, disk, windowed: windowed("2026-10-01", "2026-10-31")}),
      open: tiles({runs, attention, report, disk, windowed: windowed("2026-11-01", null)}),
      none: tiles({runs, attention, report, disk, windowed: report}),
      whole: mod.view({runs, attention, report: NOV_DOC, disk}, null, NOW, {route: "#overview", zone: "UTC"}).page.tiles.merged});
""")
    assert out["right"]["loaded"] is True and out["right"]["merged"] == 3
    assert out["right"]["window"] == "1 Nov to 30 Nov 2026"
    for name in ("other", "open", "none"):
        assert out[name]["loaded"] is False, name
    assert out["whole"]["loaded"] is False, "a document read for a window is never shown as the whole record"


# ---------------------------------------------------------------- 4. the window said wherever a figure is


def _drawn(route: str, windowed: bool):
    return node_view(WINDOWED + FAKE_DOM + r"""
const docs = Object.assign({}, HELD, {windowed: NOV_DOC});
const v = %s ? inWindow(%s, docs) : at(%s, HELD);
mod.draw(v);
// Each place that says a window is named by what holds it: a tile by its label, a card by its title, a line
// that opens by its title.
function first(node, test) {
  let found = null;
  walk(node, n => { if (!found && test(n)) found = n; });
  return found;
}
function nameOf(up) {
  if (up.classes.includes("tile")) return "tile:" + first(up, n => n.classes && n.classes.includes("label")).textContent;
  if (up.classes.includes("card")) return "card:" + first(up, n => n.tagName === "H2").textContent;
  return "fold:" + first(up, n => n.classes && n.classes.includes("fold-title")).textContent;
}
const said = {};
walk(hosts["view"], n => {
  if (n.classes && n.classes.includes("window-said")) {
    let up = n.parent;
    while (up && !(up.classes && (up.classes.includes("tile") || up.classes.includes("card") ||
                                  up.classes.includes("fold-top")))) up = up.parent;
    const where = up ? nameOf(up) : "page";
    (said[where] = said[where] || []).push(n.textContent);
  }
});
emit({said: said, texts: textsOf(hosts["view"])});
""" % (json.dumps(windowed), json.dumps(route), json.dumps(route)))


WINDOW = "1 Nov to 30 Nov 2026"
WHOLE = "Whole record"

# Each view, and each place on it that gives a figure from the report document. A figure from another
# document beside them that is over the whole record says so.
OVERVIEW = {"tile:Claude's own cost of delegating per merged task": WINDOW, "tile:Merged": WINDOW,
            "tile:The delegate's tokens on those tasks": WINDOW, "tile:Routemark or contract": WINDOW,
            "card:Tasks by the day they finished": WINDOW, "card:Failed or sent back": WINDOW,
            "card:Delegates": WINDOW, "card:Projects": WINDOW}
SAID = {
    "#overview": dict(OVERVIEW, **{"tile:Attempts per merged task": WINDOW}),
    "#overview~kimi-code-plan-global~k3": dict(OVERVIEW, **{"tile:Attempts per finished task": WINDOW}),
    "#runs": {"tile:Failed attempts": WINDOW, "tile:Sent back by review": WINDOW, "card:Finished": WINDOW},
    "#projects": {"tile:Projects": WHOLE, "tile:Tasks merged": WINDOW, "tile:Failed attempts": WINDOW,
                  "card:Projects": WINDOW},
    "#project-proj": {"page": WINDOW, "tile:Tasks": WINDOW, "tile:Attempts": WINDOW, "tile:Failed attempts": WHOLE,
                      "tile:The delegates spent": WINDOW, "card:Tasks": WINDOW,
                      "card:Failed attempts, in your Controller's words": WHOLE},
    "#delegates": {"tile:Tasks": WINDOW, "tile:Failed attempts": WINDOW, "tile:Sent back by review": WINDOW,
                   "card:Every model used, side by side": WINDOW, "card:opencode": {WINDOW, WHOLE}},
    "#delegate-kimi-code-plan-global~k3": {"tile:Tasks": WINDOW, "tile:Merged": WINDOW,
                                           "tile:Attempts per finished task": WINDOW, "tile:Failed attempts": WINDOW,
                                           "tile:Sent back by review": WINDOW, "tile:This delegate spent": WINDOW,
                                           "card:By kind of task": WINDOW, "card:Its tasks": WINDOW},
    "#machine": {"card:Reviewers": WINDOW, "card:Skills and records": WINDOW, "fold:opencode": {WINDOW, WHOLE},
                 "fold:Claude Code": WINDOW, "fold:Codex": WINDOW},
    "#controllers": {"tile:Tasks merged": WINDOW, "tile:Pieces of work done directly": WINDOW,
                     "card:Claude Code": WINDOW, "card:Codex": WINDOW},
}


# Figures each view draws from the window's document, and what the same place says from the whole record's: the
# fixture's two documents differ there, so a figure read from the whole record under a window is caught.
MARKS = {
    "#overview": (["13,579 fresh tokens per task: the delegation itself (input, output and cache writes)",
                   "123,456 tokens, as the delegate's own harness counted them.", "3 of 3 merged", "of 3 tasks"],
                  ["246,572 tokens, as the delegate's own harness counted them.", "4 of 4 merged", "of 4 tasks"]),
    "#overview~kimi-code-plan-global~k3": (["6 attempts", "Failures: 2 attempts.", "Sent back by review: 2 attempts."],
                                           ["5 attempts", "Failures: none.", "Sent back by review: 1 attempt."]),
    "#runs": (["6 pieces of work your Controller did itself, not delegated."], []),
    "#projects": (["3 of 3 merged", "of 3 tasks"], ["4 of 4 merged", "of 4 tasks"]),
    "#project-proj": (["All three merged"], ["All four merged"]),
    "#delegates": (["1 Nov to 30 Nov 2026: 3 tasks \u00b7 2.0 attempts per task \u00b7 2 failed attempts \u00b7 2 sent back by review"],
                   ["All four merged"]),
    "#delegate-kimi-code-plan-global~k3": (["6 attempts", "123k"], ["5 attempts", "247k"]),
    "#machine": (["7 reviews", "6 pieces of work your Controller did itself, not delegated; 5 ended.",
                  "13,579 fresh tokens per task: the delegation itself (input, output and cache writes)"],
                 ["5 reviews", "0 pieces of work your Controller did itself, not delegated; 0 ended."]),
    "#controllers": (["5 ended", "13,579 fresh tokens per task: the delegation itself (input, output and cache writes)"],
                     ["None is recorded."]),
}


@pytest.mark.parametrize("route", sorted(SAID))
def test_under_a_window_every_figure_from_the_report_says_the_window(route):
    out = _drawn(route, True)
    for where, words in SAID[route].items():
        assert where in out["said"], (route, where, out["said"])
        if isinstance(words, set):
            assert set(out["said"][where]) == words, (route, where, out["said"][where])
        else:
            assert all(said == words for said in out["said"][where]), (route, where, out["said"][where])
    assert set(out["said"]) <= set(SAID[route]), (route, out["said"])
    # And each figure is the window's document's, not the whole record's.
    whole = _drawn(route, False)["texts"]
    window, not_window = MARKS[route]
    for mark in window:
        assert mark in out["texts"], (route, mark)
        assert mark not in whole, (route, mark, "the fixture's two documents do not differ here")
    for mark in not_window:
        assert mark not in out["texts"], (route, mark)


@pytest.mark.parametrize("route", ["#waiting", "#run-20260924T013743-c1d64d", "#skills", "#nonsense"])
def test_a_view_with_no_figure_from_the_report_says_no_window(route):
    assert _drawn(route, True)["said"] == {}


# What a sentence drawn under a window is labelled with: the label at its head, or none.
LABELLED = r"""
function labelOf(words) {
  const found = [];
  walk(hosts["view"], n => {
    if (n.tagName === "P" && n.textContent.includes(words)) {
      const head = n.children[0];
      found.push(head && head.classes && head.classes.includes("window-said") ? head.textContent : null);
    }
  });
  return found;
}
"""


def test_under_a_window_the_whole_machines_own_notes_say_whole_record():
    """The reading's own notes on the Controller's cost card, how it was read, and the records that could not be
    read are the whole machine's, which no window narrows: they say "Whole record", never the window."""
    out = node_view(WINDOWED + FAKE_DOM + LABELLED + r"""
const noFigure = copy(NOV_DOC);
noFigure.claude_usage.headline.fresh_per_task = null;
noFigure.claude_usage.notes = ["A note of the machine's own reading."];
const wholeWindow = copy(NOV_DOC);
wholeWindow.claude_usage.reading = "whole window";
const unreadable = copy(NOV_DOC);
unreadable.left_out.unreadable_records = 2;
const out = {};
mod.draw(inWindow("#overview", Object.assign({}, HELD, {windowed: noFigure})));
out.note = labelOf("A note of the machine's own reading.");
mod.draw(inWindow("#overview", Object.assign({}, HELD, {windowed: wholeWindow})));
out.reading = labelOf("Read from a Codex session over whole windows");
mod.draw(inWindow("#machine", Object.assign({}, HELD, {windowed: unreadable})));
out.unreadable = labelOf("could not be read and are left out of the report.");
// With no window, the same sentences carry no label at all.
const whole = Object.assign({}, HELD);
whole.report = Object.assign(copy(report), {left_out: {unreadable_records: 2, no_cost_recorded: 0}});
whole.report.claude_usage.headline.fresh_per_task = null;
whole.report.claude_usage.notes = ["A note of the machine's own reading."];
mod.draw(at("#overview", whole));
out.noteWhole = labelOf("A note of the machine's own reading.");
mod.draw(at("#machine", whole));
out.unreadableWhole = labelOf("could not be read and are left out of the report.");
emit(out);
""")
    assert out["note"] == ["Whole record"], out
    assert out["reading"] == ["Whole record"], out
    assert out["unreadable"] == ["Whole record"], out
    assert out["noteWhole"] == [None] and out["unreadableWhole"] == [None], out


def test_under_a_window_a_harness_says_its_models_used_here_are_the_whole_records():
    """On the delegates and machine pages a harness's line gives its tasks from the window's document and the
    models used here from `/api/attention`, over the whole record: that part says so."""
    out = node_view(WINDOWED + FAKE_DOM + r"""
function partsOf(node) {
  return node.children.map(c => c.nodeType === 3 ? c.textContent
                                : (c.classes.includes("window-said") ? "[" + c.textContent + "]" : c.textContent)).join("");
}
const out = {};
// A harness's line: a card's sub-line on the delegates page, a fold's counts on the machine page.
for (const [route, className] of [["#delegates", "card-sub"], ["#machine", "fold-counts"]]) {
  mod.draw(inWindow(route, Object.assign({}, HELD, {windowed: NOV_DOC})));
  const found = [];
  walk(hosts["view"], n => {
    if (n.classes && n.classes.includes(className) && n.textContent.includes(" used here")) found.push(partsOf(n));
  });
  out[route] = found;
}
mod.draw(at("#delegates", HELD));
const plain = [];
walk(hosts["view"], n => { if (n.classes && n.classes.includes("card-sub") && n.textContent.includes("used here")) plain.push(partsOf(n)); });
out.whole = plain;
emit(out);
""")
    said = "4 providers listed \u00b7 [Whole record] 3 models used here \u00b7 3 tasks \u00b7 2 failed attempts \u00b7 2 sent back by review"
    for route in ("#delegates", "#machine"):
        assert out[route][0] == said, out
        # A harness whose line gives tasks says its models used here are the whole record's; one whose line
        # gives none says no window, and so nothing of a whole record either.
        for one in out[route]:
            assert ("task" in one) == ("[Whole record] " in one), one
    assert out["whole"][0] == ("4 providers listed \u00b7 3 models used here \u00b7 4 tasks \u00b7 0 failed attempts \u00b7 "
                            "1 sent back by review"), out
    assert not [one for one in out["whole"] if "[" in one], out


def test_the_counts_beside_a_window_are_said_only_on_views_that_give_figures_from_the_report():
    """What is waiting, a run's own page and the skills are fed by other documents and say nothing of a window:
    the bar shows the control there, and nothing about the counts beside it."""
    with_figures = ["overview", "overview~kimi-code-plan-global~k3", "runs", "projects", "project-proj",
                    "delegates", "delegate-kimi-code-plan-global~k3", "machine", "controllers"]
    without = ["waiting", "waiting-question~x~1", "run-20260924T013743-c1d64d", "skills",
               "skill-shipped~routemark", "nonsense"]
    out = node_view(WINDOWED + r"""
const res = {};
for (const route of %s) {
  res[route] = mod.windowBar(mod.parseAddress("#" + route + "&from=2026-11-01&to=2026-11-30"), NOV_DOC, NOV, {}).lines;
}
res["unread"] = mod.windowBar(mod.parseAddress("#waiting&x=1"), null, null, {}).lines;
res["backwards"] = mod.windowBar(mod.parseAddress("#skills"), null, null, {days: true, backwards: true}).lines;
res["failed"] = mod.windowBar(mod.parseAddress("#waiting&from=2026-11-01&to=2026-11-30"), false, NOV, {}).lines;
emit(res);
""" % json.dumps(with_figures + without))
    counts = ["2 tasks still open are not counted in these days.", "1 closed task has no closing time on record and is not counted in these days."]
    for route in with_figures:
        assert out[route] == counts, route
    for route in without:
        assert out[route] == [], route
    assert out["unread"] == ["The days in this address could not be read, so the figures are over the whole record."]
    assert out["backwards"] == ["The first day is after the last day. Choose a first day on or before the last."]
    assert out["failed"] == ["The figures for these days could not be read."]


def test_a_projects_tasks_cell_keeps_a_long_sentence_inside_itself():
    """Seen in a browser under a window: "No task closed in these days." ran into the disk figure beside it,
    because the words beside a project's bar neither shrank nor wrapped. They may shrink, and so wrap."""
    css = (ROOT / "src" / "routemark" / "page" / "console.css").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    bodies = [body for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
              if ".t-projects .bar-figure.wide" in [one.strip() for one in sel.split(",")]]
    assert bodies, "no rule for the words beside a project's bar"
    assert any(re.search(r"flex:\s*0\s+1\s+auto\s*;", body) for body in bodies)
    assert any(re.search(r"min-width:\s*0\s*;", body) for body in bodies)


def test_with_no_window_nothing_says_a_window():
    out = node_view(FAKE_DOM + r"""
const found = [];
for (const route of %s) {
  const v = at(route, HELD);
  mod.draw(v);
  if (JSON.stringify(v).includes("\"window\"")) found.push(route + " model");
  if (withClass(hosts["view"], "window-said").length) found.push(route + " drawn");
}
emit(found);
""" % json.dumps(ROUTES))
    assert out == []


# ---------------------------------------------------------------- 5. what waits and what runs, under any window


def test_what_is_waiting_and_the_live_runs_are_the_same_under_any_window():
    out = node_view(WINDOWED + r"""
const docs = {runs, attention, report, disk, windowed: NOV_DOC};
function parts(v, names) { const o = {}; for (const n of names) o[n] = v.page[n]; return o; }
const result = {};
for (const days of [null, NOV, {from: "2026-11-01", to: null}]) {
  const key = JSON.stringify(days);
  const d = days ? Object.assign({}, docs, {windowed: windowed(days.from, days.to)}) : docs;
  const o = days ? inWindow("#overview", d, days) : at("#overview", d);
  const w = days ? inWindow("#waiting", d, days) : at("#waiting", d);
  const r = days ? inWindow("#runs", d, days) : at("#runs", d);
  result[key] = {overview: Object.assign(parts(o, ["bar", "running", "waiting", "finished"]),
                                         {waitingTile: o.page.tiles.waiting, runningTile: o.page.tiles.running}),
                 waiting: w.page, runs: Object.assign(parts(r, ["running", "decisions"]),
                                                      {tiles: [r.page.tiles.running, r.page.tiles.decisions, r.page.tiles.finished],
                                                       rows: r.page.finished.rows}),
                 waitingCount: o.waiting};
}
emit(result);
""")
    values = list(out.values())
    assert all(value == values[0] for value in values[1:])


# ---------------------------------------------------------------- 6. narrowed to one delegate, over the window's rows


def test_narrowed_to_one_delegate_the_counts_are_over_the_window_documents_rows():
    out = node_view(WINDOWED + r"""
const doc = windowed("2026-09-01", "2026-09-30");
doc.delegated.tasks = [report.delegated.tasks[0], report.delegated.tasks[1],
                       Object.assign(copy(report.delegated.tasks[2]), {provider: "ollama-cloud", model: "glm-5.3"})];
const docs = {runs, attention, report, disk, windowed: doc};
const days = {from: "2026-09-01", to: "2026-09-30"};
const narrowed = inWindow("#overview~kimi-code-plan-global~k3", docs, days).page;
const whole = at("#overview~kimi-code-plan-global~k3", {runs, attention, report, disk}).page;
emit({windowTotal: narrowed.days.total, wholeTotal: whole.days.total,
      windowSplit: inWindow("#overview", docs, days).page.days.total});
""")
    assert out == {"windowTotal": 2, "wholeTotal": 4, "windowSplit": 3}


# ---------------------------------------------------------------- 7. nowhere but the address


def test_the_window_touches_no_storage_and_writes_nothing():
    out = run_node(JS_PRELUDE + WINDOWED + FAKE_DOM + r"""
const touched = [];
function trap(name) {
  return new Proxy({}, {get(target, key) { touched.push(name + "." + String(key)); return () => null; },
                        set(target, key) { touched.push(name + "." + String(key) + "="); return true; }});
}
Object.defineProperty(globalThis, "localStorage", {get() { touched.push("localStorage"); return trap("localStorage"); }, configurable: true});
Object.defineProperty(globalThis, "sessionStorage", {get() { touched.push("sessionStorage"); return trap("sessionStorage"); }, configurable: true});
window.localStorage = trap("window.localStorage");
window.sessionStorage = trap("window.sessionStorage");
""" + WIRED + ASK + r"""
flush().then(() => {
  const cookiesBefore = written.length;
  change("#overview&window=last-30-days");
  return flush().then(() => {
    change("#overview&from=2026-11-01&to=2026-11-30");
    answer("/api/report?from=2026-11-01&to=2026-11-30", NOV_DOC);
    return flush();
  }).then(() => {
    change("#overview");
    return flush();
  }).then(() => emit({touched: touched, cookies: written.slice(cookiesBefore),
                      methods: pending.map(r => (r.opts || {}).method || "GET")}));
});
""")
    assert out["touched"] == []
    assert all("window" not in c and "2026-11" not in c for c in out["cookies"]), out["cookies"]
    assert set(out["methods"]) == {"GET"}


# ---------------------------------------------------------------- the control


def test_the_control_offers_the_owners_list_and_says_the_counts_beside_once_each_when_not_zero():
    out = node_view(WINDOWED + r"""
const nov = mod.parseAddress("#overview&from=2026-11-01&to=2026-11-30");
const preset = mod.parseAddress("#projects&window=this-quarter");
emit({options: mod.windowBar(mod.parseAddress("#overview"), null, null, {}).options,
      whole: mod.windowBar(mod.parseAddress("#overview"), null, null, {}),
      nov: mod.windowBar(nov, NOV_DOC, NOV, {}),
      zeros: mod.windowBar(nov, windowed("2026-11-01", "2026-11-30", 0, 0), NOV, {}),
      ones: mod.windowBar(nov, windowed("2026-11-01", "2026-11-30", 1, 1), NOV, {}),
      other: mod.windowBar(nov, windowed("2026-10-01", "2026-10-31", 5, 5), NOV, {}),
      failed: mod.windowBar(nov, false, NOV, {}),
      preset: mod.windowBar(preset, null, {from: "2026-10-01", to: "2026-12-08"}, {}),
      backwards: mod.windowBar(mod.parseAddress("#overview"), null, null, {days: true, backwards: true})});
""")
    assert [o["label"] for o in out["options"]] == [
        "The whole record", "This month", "This quarter", "The year to date", "The last 30 days", "The last 60 days",
        "The last 90 days", "Days you choose"]
    assert out["whole"]["value"] == "whole" and out["whole"]["lines"] == [] and out["whole"]["showDays"] is False
    assert out["nov"]["value"] == "days" and out["nov"]["showDays"] is True
    assert out["nov"]["from"] == "2026-11-01" and out["nov"]["to"] == "2026-11-30"
    assert out["nov"]["lines"] == ["2 tasks still open are not counted in these days.",
                                   "1 closed task has no closing time on record and is not counted in these days."]
    assert out["zeros"]["lines"] == []
    assert out["ones"]["lines"] == ["1 task still open is not counted in these days.",
                                    "1 closed task has no closing time on record and is not counted in these days."]
    assert out["other"]["lines"] == []
    assert out["failed"]["lines"] == ["The figures for these days could not be read."]
    assert out["preset"]["value"] == "this-quarter" and out["preset"]["showDays"] is False
    assert out["backwards"]["lines"] == ["The first day is after the last day. Choose a first day on or before the last."]


def test_the_control_is_labelled_and_a_first_day_after_the_last_is_not_asked_for():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + ASK + r"""
flush().then(() => {
  const bar = hosts["window"];
  const selects = []; const inputs = []; const labels = [];
  walk(bar, n => { if (n.tagName === "SELECT") selects.push(n); if (n.tagName === "INPUT") inputs.push(n);
                   if (n.tagName === "LABEL") labels.push(n); });
  const labelled = inputs.concat(selects).map(n => labels.some(l => l.attributes["for"] === n.attributes.id ||
                                                                    l.children.includes(n)));
  const select = selects[0];
  select.value = "days";
  for (const fn of select.listeners.change || []) fn();
  const before = pending.length;
  inputs[0].value = "2026-11-30"; inputs[1].value = "2026-11-01";
  for (const fn of inputs[1].listeners.change || []) fn();
  return flush().then(() => {
    const backwards = {asked: pending.slice(before).map(r => r.path), said: textsOf(bar), hash: location.hash};
    inputs[1].value = "2026-12-01";
    for (const fn of inputs[1].listeners.change || []) fn();
    for (const fn of window.listeners.hashchange || []) fn();
    return flush().then(() => {
      emit({selects: selects.length, inputs: inputs.map(n => n.attributes.type), labelled: labelled,
            backwards: backwards, hash: location.hash, asked: pending.slice(before).map(r => r.path),
            classes: bar.classes});
    });
  });
});
""")
    assert out["selects"] == 1 and out["inputs"] == ["date", "date"]
    assert all(out["labelled"])
    assert out["backwards"]["asked"] == [] and out["backwards"]["hash"] == "#machine"
    assert "The first day is after the last day. Choose a first day on or before the last." in out["backwards"]["said"]
    assert out["hash"] == "#machine&from=2026-11-30&to=2026-12-01"
    assert out["asked"] == ["/api/report?from=2026-11-30&to=2026-12-01"]


def test_the_pages_links_carry_the_window_and_with_none_are_as_they_were():
    out = run_node(JS_PRELUDE + FAKE_DOM + WIRED + ASK + r"""
const hrefs = () => document.querySelectorAll("[data-view]").concat(document.querySelectorAll("[data-sub]"))
  .map(a => a.getAttribute("href"));
flush().then(() => {
  const before = hrefs();
  change("#overview&window=last-90-days");
  return flush().then(() => {
    const links = [];
    walk(hosts["view"], n => { if (n.tagName === "A") links.push(n.getAttribute("href")); });
    const under = hrefs();
    change("#overview");
    return flush().then(() => emit({before: before, under: under, links: links, after: hrefs()}));
  });
});
""")
    assert out["before"] == out["after"]
    assert all(not href.endswith("&window=last-90-days") for href in out["before"])
    assert out["under"] and all(href.endswith("&window=last-90-days") for href in out["under"])
    assert out["links"] and all(href.endswith("&window=last-90-days") for href in out["links"])


def test_the_window_is_worded_in_one_place():
    out = node_view(r"""
emit([mod.windowWords({from: "2026-11-01", to: "2026-11-30"}), mod.windowWords({from: "2025-12-01", to: "2026-01-31"}),
      mod.windowWords({from: "2026-11-01", to: null}), mod.windowWords({from: null, to: "2026-11-30"}),
      mod.windowWords({from: "2026-11-30", to: "2026-11-30"})]);
""")
    assert out == ["1 Nov to 30 Nov 2026", "1 Dec 2025 to 31 Jan 2026", "Since 1 Nov 2026", "Up to 30 Nov 2026",
                   "30 Nov 2026"]
    js = (ROOT / "src" / "routemark" / "page" / "console.js").read_text(encoding="utf-8")
    assert js.count("function windowWords(") == 1


# ---------------------------------------------------------------- the words of his yes of 2026-12-08


def test_no_direct_work_in_the_days_says_none_ended_in_them():
    """Row 3 of the words sheet: under a window the baseline is the direct work that ended in its days, so
    none there is not "none measured on this machine". With no window the sentence is as it was."""
    out = node_view(WINDOWED + r"""
const none = copy(NOV_DOC);
none.claude_usage.baseline = {fresh_per_task: null, notes: []};
const whole = copy(report);
whole.claude_usage.baseline = {fresh_per_task: null, notes: []};
const said = view => JSON.stringify(view);
emit({narrowed: said(inWindow("#overview", Object.assign({}, HELD, {windowed: none}))),
      whole: said(mod.view(Object.assign({}, HELD, {report: whole}), null, NOW, {route: "#overview", zone: "UTC"}))});
""")
    ended = "No direct work ended in these days, so nothing measured stands beside it."
    measured = "No direct work has been measured on this machine yet, so nothing measured stands beside it."
    assert ended in out["narrowed"] and measured not in out["narrowed"]
    assert measured in out["whole"] and ended not in out["whole"]


def test_no_line_of_the_page_says_window_for_the_days():
    """The one rule through the sheet: the page says "days", never "window", to the person reading it."""
    out = node_view(WINDOWED + r"""
emit({bar: mod.windowBar(mod.parseAddress("#overview&from=2026-11-01&to=2026-11-30"), NOV_DOC, NOV, {}).lines
        .concat(mod.windowBar(mod.parseAddress("#overview&from=2026-13-01"), null, null, {}).lines)});
""")
    assert out["bar"] and not [line for line in out["bar"] if "window" in line], out
