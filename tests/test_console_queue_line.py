"""M6, the member's own console (TEAM-15's third rule; the founder's A of decision 4, 2026-10-12): wherever
the console lists a run that a connected organisation's document holds in `waiting`, that run carries one
line saying what the machine knows of that organisation's queue and the run, with the same six facts as
sent.

The fix pass of 2026-10-13 made the line true by what the machine knows. The server's half is two lists
in `console.attention()`: `queues_show`, a line of a section the service has acknowledged as it stands,
with when (`confirmed`); and `queues_unconfirmed`, a line of a section it has not (nothing sent yet, a
send that failed, a line new or changed since). The page says of the first that the organisation's queue
shows the run, and of the second that the run is in what this machine sends that queue and the service
has not confirmed it, and never that the queue shows it. The guarantee test is in
`tests/guarantees/test_team_1_format_4_guarantees.py`; the tests of what is confirmed are in
`tests/test_m6_package_fix.py`. This file is the page's half: `console.js`'s pure `view` over hand-made
documents, its drawing against the fake DOM, and the server's own rules for the lists: the section built
alone and once for each organisation, never a whole document, never once for a run, and none with none
connected.
"""

from __future__ import annotations

import json
import re

import pytest

from routemark import console, organisations as orgs, summary
from test_console_page import FAKE_DOM, JS_PRELUDE, _read, run_node  # noqa: F401
from test_organisations import AT, a_question, connect, ended_attempt, local, task  # noqa: F401  (fixture)

REVIEW_RUN = "20260924T180000-11bb22"   # in the fixture: judged, no review yet
ASKING_RUN = "20260924T201500-ab12cd"   # in the fixture: its delegate asked question 1, and it is running
SAM = {"id": "11111111-1111-4111-8111-111111111111", "name": "Sam", "claimed": False}
CONFIRMED = "2026-09-24T20:32:00+00:00"


def _line(organisation, run, waits_on, since, person=SAM, controller="codex", project="orders-app",
          confirmed=CONFIRMED):
    """An entry of `queues_show`: the organisation, the six facts, and when the service confirmed them."""
    return {"organisation": organisation, "run": run, "project": project, "person": person,
            "controller": controller, "waits_on": waits_on, "since": since, "confirmed": confirmed}


def _unconfirmed(organisation, run, waits_on, since, **facts):
    """An entry of `queues_unconfirmed`: the organisation and the six facts."""
    entry = _line(organisation, run, waits_on, since, **facts)
    del entry["confirmed"]
    return entry


def _facts(run, waits_on, since, person, controller, project):
    return (f"run {run}, project {project}, person {person}, Controller {controller}, waiting on {waits_on}, "
            f"since {since}")


def _said(organisation, run, waits_on, since, person="Sam", controller="codex", project="orders-app",
          confirmed="today, 20:32"):
    """The page's line for a run the service has confirmed, word for word (WORDING-PACKAGE.md, 1a)."""
    return (f"The queue of {organisation} shows this run. This machine sent it six facts: "
            f"{_facts(run, waits_on, since, person, controller, project)}. The service confirmed them {confirmed}.")


def _said_unconfirmed(organisation, run, waits_on, since, person="Sam", controller="codex", project="orders-app"):
    """The page's line for a run the service has not confirmed, word for word (WORDING-PACKAGE.md, 1b)."""
    return (f"This run is in what this machine sends the queue of {organisation}, six facts: "
            f"{_facts(run, waits_on, since, person, controller, project)}. The service has not confirmed it yet.")


QUEUED = [_line("northwind", REVIEW_RUN, "review", "2026-09-24T19:45:00+00:00"),
          _line("northwind", ASKING_RUN, "answer", "2026-09-24T20:31:00+00:00", person=None, controller=None)]

VIEW = r"""
const docs = copy(ALL);
docs.attention.queues_show = %s;
docs.attention.queues_unconfirmed = %s;
function of(route) { return at(route, docs).page; }
"""


def node_view(body: str, queued=QUEUED, unconfirmed=()):
    return run_node(JS_PRELUDE + VIEW % (json.dumps(queued), json.dumps(list(unconfirmed))) + body)


def test_the_fixtures_two_runs_are_listed_where_this_file_looks_for_them():
    out = node_view(r"""
emit({review: of("#waiting").items.filter(i => i.run === %s).map(i => i.kind),
      asking: of("#waiting").items.filter(i => i.run === %s).map(i => i.kind),
      running: of("#runs").running.rows.map(r => r.run)});
""" % (json.dumps(REVIEW_RUN), json.dumps(ASKING_RUN)))
    assert out["review"] == ["review"] and out["asking"] == ["question"] and ASKING_RUN in out["running"], out


def test_a_waiting_item_carries_one_line_for_what_the_queue_shows_of_its_run():
    out = node_view(r"""
const items = of("#waiting").items;
emit({review: items.filter(i => i.run === %s)[0].queued, asking: items.filter(i => i.run === %s)[0].queued,
      others: items.filter(i => i.run !== %s && i.run !== %s).filter(i => "queued" in i).length,
      overview: of("#overview").waiting.items.filter(i => i.queued).map(i => i.queued),
      detail: of("#waiting-review~" + %s).detail.queued});
""" % (json.dumps(REVIEW_RUN), json.dumps(ASKING_RUN), json.dumps(REVIEW_RUN), json.dumps(ASKING_RUN),
       json.dumps(REVIEW_RUN)))
    review = _said("northwind", REVIEW_RUN, "a review", "today, 19:45")
    assert out["review"] == [review]
    assert out["asking"] == [_said("northwind", ASKING_RUN, "an answer", "today, 20:31", person="not recorded",
                                   controller="not recorded")]
    assert out["others"] == 0, "a run no queue shows carries no line, and no empty one"
    # The overview lists the first four that wait: the question is among them, with its line.
    assert out["asking"] in out["overview"]
    assert out["detail"] == [review]


def test_a_line_the_service_has_not_confirmed_never_says_the_queue_shows_the_run():
    """The fix pass of M6: the list the service has not confirmed is said in other words, everywhere."""
    waiting = [_unconfirmed("northwind", REVIEW_RUN, "review", "2026-09-24T19:45:00+00:00"),
               _unconfirmed("northwind", ASKING_RUN, "answer", "2026-09-24T20:31:00+00:00", person=None,
                            controller=None)]
    out = node_view(r"""
const items = of("#waiting").items;
emit({review: items.filter(i => i.run === %s)[0].queued, asking: items.filter(i => i.run === %s)[0].queued,
      detail: of("#waiting-review~" + %s).detail.queued,
      running: of("#runs").running.rows.filter(r => r.run === %s)[0].queued,
      everything: JSON.stringify([items, of("#overview"), of("#runs"), of("#run-" + %s)])});
""" % (json.dumps(REVIEW_RUN), json.dumps(ASKING_RUN), json.dumps(REVIEW_RUN), json.dumps(ASKING_RUN),
       json.dumps(ASKING_RUN)), queued=[], unconfirmed=waiting)
    review = _said_unconfirmed("northwind", REVIEW_RUN, "a review", "today, 19:45")
    asking = _said_unconfirmed("northwind", ASKING_RUN, "an answer", "today, 20:31", person="not recorded",
                               controller="not recorded")
    assert out["review"] == [review] and out["detail"] == [review]
    assert out["asking"] == [asking] and out["running"] == [asking]
    assert "shows this run" not in out["everything"] and "This machine sent it" not in out["everything"], (
        "the page said a queue shows a run, or that its facts were sent, of a line the service has not confirmed")


@pytest.mark.parametrize("confirmed", [None, "", 7, True, ["2026-09-24T20:32:00+00:00"], {"at": CONFIRMED},
                                       "yesterday", "not a time"])
def test_a_line_whose_confirmation_the_page_cannot_read_as_a_time_is_said_as_not_confirmed(confirmed):
    """The page says "shows" only with a time of confirmation it can read; the server never sends one of
    these in `queues_show`, and a server of another shape is not taken at its word."""
    entry = _line("northwind", REVIEW_RUN, "review", "2026-09-24T19:45:00+00:00", confirmed=confirmed)
    out = node_view(r"""emit(of("#waiting").items.filter(i => i.run === %s)[0].queued);""" % json.dumps(REVIEW_RUN),
                    queued=[entry])
    assert out == [_said_unconfirmed("northwind", REVIEW_RUN, "a review", "today, 19:45")]


def test_an_entry_of_the_unconfirmed_list_is_never_said_as_shown_whatever_it_carries():
    entry = _line("northwind", REVIEW_RUN, "review", "2026-09-24T19:45:00+00:00")  # a `confirmed` it should not have
    out = node_view(r"""emit(of("#waiting").items.filter(i => i.run === %s)[0].queued);""" % json.dumps(REVIEW_RUN),
                    queued=[], unconfirmed=[entry])
    assert out == [_said_unconfirmed("northwind", REVIEW_RUN, "a review", "today, 19:45")]


def test_a_running_row_and_a_finished_row_carry_the_line_too_and_so_does_the_runs_own_page():
    ended = "20260924T153000-55aa77"  # in the fixture's finished list: ended, not judged
    out = node_view(r"""
const runsPage = of("#runs");
emit({running: runsPage.running.rows.filter(r => r.run === %s)[0].queued,
      quiet: runsPage.running.rows.filter(r => r.run !== %s).filter(r => "queued" in r).length,
      finished: runsPage.finished.rows.filter(r => r.queued).map(r => [r.run, r.queued]),
      live: of("#run-" + %s).live.queued,
      onItsPage: of("#run-" + %s).waiting.map(i => i.queued)});
""" % (json.dumps(ASKING_RUN), json.dumps(ASKING_RUN), json.dumps(ASKING_RUN), json.dumps(REVIEW_RUN)),
        queued=QUEUED, unconfirmed=[_unconfirmed("southwind", ended, "review", "2026-09-24T14:30:00+00:00")])
    asking = _said("northwind", ASKING_RUN, "an answer", "today, 20:31", person="not recorded",
                   controller="not recorded")
    review = _said("northwind", REVIEW_RUN, "a review", "today, 19:45")
    assert out["running"] == [asking] and out["live"] == [asking] and out["quiet"] == 0
    assert out["onItsPage"] == [[review]]
    assert out["finished"] == [[ended, [_said_unconfirmed("southwind", ended, "a review", "today, 14:30")]]]


def test_two_organisations_and_two_things_waited_on_are_a_line_each_the_confirmed_ones_first():
    lee = {"id": "x", "name": "Lee", "claimed": False}
    shown = [_line("northwind", REVIEW_RUN, "review", "2026-09-24T19:45:00+00:00"),
             _line("northwind", REVIEW_RUN, "answer", "2026-09-23T08:05:00+00:00", confirmed="2026-09-23T08:06:00+00:00")]
    not_yet = [_unconfirmed("southwind", REVIEW_RUN, "review", "2026-09-24T19:45:00+00:00", person=lee)]
    out = node_view(r"""emit(of("#waiting").items.filter(i => i.run === %s)[0].queued);""" % json.dumps(REVIEW_RUN),
                    queued=shown, unconfirmed=not_yet)
    assert out == [_said("northwind", REVIEW_RUN, "a review", "today, 19:45"),
                   _said("northwind", REVIEW_RUN, "an answer", "yesterday, 08:05", confirmed="yesterday, 08:06"),
                   _said_unconfirmed("southwind", REVIEW_RUN, "a review", "today, 19:45", person="Lee")]


@pytest.mark.parametrize("queued", [None, "a string", [None, 7, "text", [], {}], [{"run": 7}],
                                     [{"run": REVIEW_RUN}], [{"run": REVIEW_RUN, "person": "Sam", "since": 5,
                                                              "waits_on": {"x": 1}, "organisation": None}],
                                     [{"run": REVIEW_RUN, "confirmed": CONFIRMED}]])
@pytest.mark.parametrize("which", ["queues_show", "queues_unconfirmed"])
def test_a_list_of_any_other_shape_is_read_as_what_it_holds_and_never_drawn_as_what_it_turns_into(queued, which):
    lists = {"queues_show": [], "queues_unconfirmed": [], which: queued}
    out = node_view(r"""
const items = of("#waiting").items;
const text = JSON.stringify([items, of("#runs"), of("#overview")]);
emit({bad: /undefined|\[object Object\]|NaN/.test(text), lines: items.filter(i => i.queued).map(i => i.queued)});
""", queued=lists["queues_show"], unconfirmed=lists["queues_unconfirmed"] or ())
    assert out["bad"] is False
    for lines in out["lines"]:
        for line in lines:
            assert "not recorded" in line and line.startswith(
                ("The queue of ", "This run is in what this machine sends the queue of ")), line
            assert which == "queues_show" or "shows this run" not in line, line


def test_the_page_draws_the_line_in_each_list_as_text():
    ended = "20260924T153000-55aa77"
    out = run_node(JS_PRELUDE + FAKE_DOM + VIEW % (
        json.dumps(QUEUED), json.dumps([_unconfirmed("northwind", ended, "review", "2026-09-24T14:30:00+00:00")])) + r"""
function drawn(route) {
  mod.draw(at(route, docs));
  return hosts["view"].textContent;
}
emit({waiting: drawn("#waiting-review~" + %s), overview: drawn("#overview"), runs: drawn("#runs"),
      run: drawn("#run-" + %s)});
""" % (json.dumps(REVIEW_RUN), json.dumps(ASKING_RUN)))
    review = _said("northwind", REVIEW_RUN, "a review", "today, 19:45")
    asking = _said("northwind", ASKING_RUN, "an answer", "today, 20:31", person="not recorded",
                   controller="not recorded")
    assert out["waiting"].count(review) == 2, "once in the queue's list and once in the detail beside it"
    assert out["waiting"].count(asking) == 1
    assert asking in out["overview"], "the overview lists the first four that wait, the question among them"
    assert asking in out["runs"] and _said_unconfirmed("northwind", ended, "a review", "today, 14:30") in out["runs"]
    assert out["run"].count(asking) == 2, "on the run's own page: on its question, and on the run going now"


def test_a_finished_rows_queue_line_is_drawn_on_the_class_that_spans_the_row_not_as_a_failure():
    """Parked 2026-10-13: under a finished row the line was a `row-failure` paragraph inside the row's grid,
    drawn in its narrow first cell. It is drawn as a direct child of the row on `row-queue`, the class
    whose rule spans the row (`test_console_page.py`), and never as a failure."""
    ended = "20260924T153000-55aa77"
    out = run_node(JS_PRELUDE + FAKE_DOM + VIEW % (
        json.dumps([]), json.dumps([_unconfirmed("northwind", ended, "review", "2026-09-24T14:30:00+00:00")])) + r"""
function withClass(el, cls) {
  const out = [];
  (function walk(n) { if (n.classes && n.classes.includes(cls)) out.push(n); for (const c of n.children || []) walk(c); })(el);
  return out;
}
function queueLinesIn(route) {
  mod.draw(at(route, docs));
  const lines = [];
  const overview = route === "#overview";
  for (const table of withClass(hosts["view"], overview ? "brief-recent" : "runs-list")) {
    for (const node of withClass(table, "queue-shows")) {
      lines.push({tag: node.tagName, classes: node.classes,
                  inRow: node.parent.classes.includes(overview ? "brief-row" : "runs-note")});
    }
  }
  return lines;
}
emit({overview: queueLinesIn("#overview"), runs: queueLinesIn("#runs")});
""")
    for where in ("overview", "runs"):
        assert out[where], f"no queue line under a finished row on {where}"
        for line in out[where]:
            assert line["inRow"] and line["tag"] == "P", line
            assert "row-queue" in line["classes"], f"{where}: the line is not on the class that spans the row"
            assert "row-failure" not in line["classes"] and "failure" not in line["classes"], (
                f"{where}: a queue line is drawn as a failure")


def test_every_fact_of_an_entry_is_named_in_the_page_and_the_fixture_carries_the_keys(local):
    """The page's tripwire, for these lists: a fact the server sends that console.js never names."""
    js = _read("console.js")
    sent = {"organisation", *summary.WAITING_FACTS, "confirmed"}
    unread = sorted(key for key in sent if not re.search(r"[.]%s\b|\"%s\"" % (re.escape(key), re.escape(key)), js))
    assert unread == [], "facts of `queues_show` the page never reads"
    assert "queues_show" in js and "queues_unconfirmed" in js
    from test_console_page import _fixture
    agreed = _fixture("attention.json")
    assert agreed["queues_show"] == [] and agreed["queues_unconfirmed"] == [], (
        "the agreed shape of /api/attention carries both lists")
    assert set(console.attention()) == set(agreed), "the agreed shape and the document have the same keys"


# --- the server's half --------------------------------------------------------------------------------


def _never(what):
    return lambda org=None: pytest.fail(what)


def test_with_no_organisation_connected_nothing_is_built_and_the_lists_are_empty(local, monkeypatch):
    ended_attempt(local, judgement={"tree": "3f" * 20, "judged": AT})
    monkeypatch.setattr(summary, "document", _never("a document was built for nobody"))
    monkeypatch.setattr(summary, "waiting", _never("a waiting section was built for nobody"))
    told = console.attention()
    assert told["queues_show"] == [] and told["queues_unconfirmed"] == [] and told["could_not_say"] == []


def test_the_section_is_built_once_for_each_organisation_however_many_runs_wait_and_no_document_is(
        local, monkeypatch):
    for _ in range(3):
        ended_attempt(local, judgement={"tree": "3f" * 20, "judged": AT})
    a_question(local)
    connect()
    real, built = summary.waiting, []
    monkeypatch.setattr(summary, "waiting", lambda org=None: built.append(org) or real(org))
    whole = summary.document
    monkeypatch.setattr(summary, "document", _never("the organisation's whole document was built for one request"))
    told = console.attention()
    assert built == ["northwind"], f"the organisation's section was built {len(built)} times for one request"
    lines = whole("northwind")["waiting"]
    assert len(lines) == 4 and told["queues_show"] == []  # nothing has been sent: none is confirmed
    assert told["queues_unconfirmed"] == [{"organisation": "northwind", **line} for line in lines]
    assert all(list(entry) == ["organisation", *summary.WAITING_FACTS] for entry in told["queues_unconfirmed"])


def test_a_project_of_another_organisation_is_in_no_connected_organisations_queue(local):
    ended_attempt(local, org="southwind", judgement={"tree": "3f" * 20, "judged": AT})
    ours, _ = ended_attempt(local, judgement={"tree": "3f" * 20, "judged": AT})
    connect()
    told = console.attention()
    assert [entry["run"] for entry in told["queues_show"] + told["queues_unconfirmed"]] == [ours]


def test_a_section_that_cannot_be_built_is_said_and_takes_nothing_else_down(local, monkeypatch):
    task(local)
    connect()
    monkeypatch.setattr(summary, "waiting", lambda org=None: 1 / 0)
    told = console.attention()
    assert told["queues_show"] == [] and told["queues_unconfirmed"] == []
    assert any("what the queues of the connected organisations show" in line for line in told["could_not_say"])
    assert told["finished"], "the rest of the document stands"
