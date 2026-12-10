"""CON-1 as the founder reworded it on 2026-12-09 (ROU-220): "this machine: each harness with the version installed
now and, beside it, the version the last merged task on this machine ran with (DISC-4)".

`/api/machine` gains ONE key, `versions_ran`, holding `report.versions_ran()`'s answer for the machine; its
`discover` key is untouched, and so is `discover --json`. Each harness's card shows the second fact beside the
installed version, read off the document: the page works out nothing of its own.
"""

from __future__ import annotations

import json
from pathlib import Path

from routemark import cli, console, discover, report, state
from test_console_machine import everything_on_it, here  # noqa: F401  (fixtures)
from test_console_page import FAKE_DOM, node_view
from test_discover import machine  # noqa: F401  (fixture)

LAST_MERGED = "the last merged task on this machine ran "


def _a_merged_task(root: Path, version: str, harness: str = "opencode") -> None:
    run_id = "20261101T100000-aaaaaa"
    where = state.open_home() / "runs" / run_id
    where.mkdir(parents=True)
    (where / "run.json").write_text(json.dumps({
        "run": run_id, "project": str(root), "harness": harness, "provider": "fakeprovider", "model": "fake-model",
        "version": version, "started": "2026-11-01T09:00:00+00:00", "merge": {"at": "2026-11-01T10:00:00+00:00"}}))


# --- the document ---------------------------------------------------------------------------------------------------


def test_the_machine_document_gains_one_key_holding_what_versions_ran_on_this_machine(here, capsys):
    everything_on_it(here)
    _a_merged_task(here / "app", "opencode v1.18.33")
    told = console.machine()
    assert list(told) == ["now", "discover", "versions_ran", "controllers", "could_not_say"]
    assert told["versions_ran"] == report.versions_ran() == [
        {"harness": "opencode", "last_merged": "1.18.33", "in_image": None}]
    # Its `discover` key is untouched, and so is what `discover --json` prints.
    assert cli.main(["discover", "--json"]) == 0
    assert told["discover"] == json.loads(capsys.readouterr().out) == discover.report()
    assert "versions_ran" not in told["discover"]
    assert told["could_not_say"] == []


def test_a_machine_with_nothing_on_record_says_none_ran_and_makes_nothing(here):
    told = console.machine()
    assert told["versions_ran"] == []
    assert not state.home().exists()


def test_a_reader_that_fails_is_null_with_a_line_and_takes_nothing_else_down(here, monkeypatch):
    everything_on_it(here)

    def broken(project_root=None):
        raise OSError("the disk went away")

    monkeypatch.setattr(report, "versions_ran", broken)
    told = console.machine()
    assert told["versions_ran"] is None
    (line,) = told["could_not_say"]
    assert "which versions the merged tasks on this machine ran" in line, line
    assert told["discover"] == discover.report()


# --- the page -------------------------------------------------------------------------------------------------------


def test_each_harness_card_shows_the_last_merged_tasks_version_beside_the_installed_one():
    out = node_view(FAKE_DOM + r"""
function seen(change) {
  const m = copy(machineDoc);
  change(m);
  const docs = Object.assign({}, HELD, {machine: m});
  const drawn = {};
  const cards = {};
  for (const route of ["#delegates", "#machine"]) {
    const page = at(route, docs).page;
    const lines = route === "#delegates" ? page.harnesses : page.delegates.lines;
    cards[route] = lines.map(h => [h.name, h.version, h.lastMerged]);
    mod.draw(at(route, docs));
    drawn[route] = textsOf(hosts["view"]);
  }
  return {cards, drawn};
}
emit({
  held: seen(m => {}),
  none: seen(m => { m.versions_ran = []; }),
  missing: seen(m => { delete m.versions_ran; }),
  unread: seen(m => { m.versions_ran = null; }),
  noNumber: seen(m => { m.versions_ran[0].last_merged = null; }),
});
""")
    for route in ("#delegates", "#machine"):
        assert out["held"]["cards"][route] == [["opencode", "1.18.34", "1.18.33"], ["prime", "0.9.8", None]], route
        drawn = out["held"]["drawn"][route]
        assert any(LAST_MERGED + "1.18.33" in text for text in drawn), (route, drawn)
        assert any("version 1.18.34" in text for text in drawn), route
        for case in ("none", "missing", "unread", "noNumber"):
            assert [card[2] for card in out[case]["cards"][route]] == [None, None], (case, route)
            assert not any(LAST_MERGED in text for text in out[case]["drawn"][route]), (case, route)
