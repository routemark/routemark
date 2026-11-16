"""Which sandbox refusals are kept, and stated on every sandboxed run (the founder's 2 A and 9 A, 2026-10-08).

Track B of the round that became 0.1.0b25 (ROU-108's second part, SAFE-1 and OBS-2). What he decided:

1. every kind of refusal is shown before any kind is shown twice (the kind is macOS's own word for the
   operation), and a check's watch keeps the latest, as a delegate's already did;
2. what is not kept is counted by kind, fewest first;
3. a run or a check that did NOT fail is given one line, the count by kind and the command that shows the
   kept ones, and one that failed is given a line for each kept as before; so macOS's record is read for
   every sandboxed attempt and every sandboxed check;
4. the kind is read from the FIRST `(digits) deny(digits)` of a report, so that a file's name cannot set it.

The measurement is docs/reviews/launch-gate-2026-10-08/refusals-keep-rule.md. The lists replayed here are
built from the SHAPE of what it captured, with neutral paths and pids; nothing was copied across.

How a list is replayed: through the real `sandbox.Watch`, reader and all, with `log` replaced by a stand-in
that writes what `log stream --style ndjson` writes (measured the same day: one plain first line, then one
event a report, its `eventMessage` the report with the profile's mark on a second line). No sandbox is
started, so these run where `sandbox-exec` cannot; a watch reads macOS's `log`, so they run on macOS only.
The tests that need the real sandbox keep to the skip rule the others have.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import test_sandbox
from fake_harness import a_task_that_tries
from routemark import cli, judge, progress, project, sandbox, waiting
from test_delegate import contract, go, ready, record_of  # noqa: F401  (fixture)
from test_discover import install, machine  # noqa: F401  (fixtures)
from test_judge_sandboxed import a_project, hidden_file
from test_launcher import WITHIN
from test_project import repo  # noqa: F401  (fixture)

needs_a_sandbox = pytest.mark.skipif(test_sandbox.WHY_NOT is not None, reason=test_sandbox.WHY_NOT or "")
on_macos = pytest.mark.skipif(sys.platform != "darwin",
                              reason="a watch reads macOS's own `log`; Routemark makes no watch anywhere else")

A_RUN = "20261008T101500-ab12cd"
MARK = "routemark-0123456789abcdef"

# --- lists of reports, in the shape macOS writes them --------------------------------------------------------------

TMP = "/private/var/folders/xx/someone/T"
XCODE = "/Applications/Xcode.app/Contents/Developer"
SPACE, PREFERENCES, GLOBAL = "vfs.disk-space", "kcfpreferencesanyapplication", "/pkg/env/global"


def _said(process: str, pid: int, kind: str, target: str = "", again: int = 0) -> list[str]:
    """One refusal as macOS reports it, then its `again` repeats folded into one line, as macOS folds them."""
    report = f"Sandbox: {process}({pid}) deny(1) {kind}" + (f" {target}" if target else "")
    return [report] + ([f"{again} duplicate report{'' if again == 1 else 's'} for {report}"] if again else [])


def _a_flutter_test_refused_its_listener() -> list[str]:
    """`flutter test` inside the sandbox, which fails because the port it listens on is refused.

    The shape measured on 2026-10-08: 169 report lines, 447 reports, 21 distinct refusals of six kinds. The one
    refusal that explains the failure, `network-bind`, is the only one of its kind and the 19th of the 21 to be
    first reported, among reads, `system-info` and preference reads that a PASSING run is refused as well.
    """
    vm = 4100
    said = _said("bash", 4101, "file-read-metadata", GLOBAL)
    said += _said("dartvm", vm, "system-info", SPACE, 3) + _said("dartvm", vm, "system-info", SPACE)
    said += _said("dartvm", vm, "user-preference-read", PREFERENCES, 3)
    said += _said("dartvm", vm, "system-info", SPACE) + _said("dartvm", vm, "system-info", SPACE, 5)
    said += _said("dartvm", vm, "user-preference-read", PREFERENCES, 11)
    said += _said("which", 4102, "file-read-metadata", GLOBAL) + _said("which", 4103, "file-read-metadata", GLOBAL)
    said += _said("which", 4103, "file-read-metadata", "/Users/someone/Library/Android/sdk/platform-tools/adb")
    said += _said("dartvm", vm, "user-preference-read", PREFERENCES, 1) + _said("dartvm", vm, "system-info", SPACE)
    said += _said("dart", 4104, "system-info", SPACE, 3) + _said("dart", 4104, "system-info", SPACE)
    said += _said("dart", 4104, "user-preference-read", PREFERENCES, 3) + _said("dart", 4104, "system-info", SPACE)
    for n in range(8):  # `xcrun`, asked eight times over, each time by a new process
        pid = 4110 + n
        said += _said("arch", pid, "sysctl-write", "kern.curproc_arch_affinity", 1)
        said += _said("xcrun", pid, "file-read-metadata", XCODE, 1)
        said += _said("xcrun", pid, "file-read-metadata", XCODE + "/usr/lib/libxcrun.dylib")
        said += 2 * (_said("xcrun", pid, "file-read-data", TMP + "/xcrun_db")
                     + _said("xcrun", pid, "file-read-metadata", TMP))
        said += _said("xcrun", pid, "system-info", SPACE, 1) + _said("xcrun", pid, "file-read-metadata", GLOBAL)
        if n == 2:
            said += _said("dartvm", vm, "system-info", SPACE)
        if n == 5:
            said += _said("dartvm", vm, "system-info", SPACE) + _said("dartvm", vm, "system-info", "net.link.addr", 161)
    said += _said("dartvm", vm, "system-info", SPACE, 22)
    said += _said("impellerc", 4120, "system-info", SPACE, 1) + _said("impellerc", 4121, "system-info", SPACE, 1)
    said += _said("dartvm", vm, "system-info", SPACE, 8)
    said += _said("dartaotruntime", 4122, "system-info", SPACE, 3) + _said("dartaotruntime", 4122, "system-info", SPACE)
    said += (_said("dartaotruntime", 4122, "user-preference-read", PREFERENCES, 3)
             + _said("dartaotruntime", 4122, "system-info", SPACE))
    said += _said("dartvm", vm, "system-info", SPACE, 17)
    said += _said("dartvm", vm, "network-bind", "local:*:0")  # the listener `flutter test` cannot do without
    said += _said("dartvm", vm, "system-info", SPACE) + _said("dartvm", vm, "user-preference-read", PREFERENCES, 3)
    for pid in (4123, 4124, 4125):
        said += (_said("sw_vers", pid, "system-info", SPACE, 4) + _said("sw_vers", pid, "user-preference-read", PREFERENCES, 3)
                 + _said("sw_vers", pid, "system-info", SPACE, 3) + _said("sw_vers", pid, "user-preference-read", PREFERENCES, 9))
    return said + _said("dartvm", vm, "system-info", SPACE, 2)


class _NoSandbox:
    """Stands in for a prepared sandbox where only its record is under test.

    A real profile, so the watch finds its mark; and Routemark's own test refusal is never really made (the
    stand-in `log` reports it), so nothing here starts `sandbox-exec`.
    """

    def __init__(self, profile, write_root):
        self.profile, self.write_root = profile, write_root

    def argv(self, argv: list[str]) -> list[str]:
        return ["/bin/sh", "-c", ":"]


def _replayed(tmp_path, monkeypatch, reports: list[str]) -> dict:
    """What a watch hands back when macOS's record held `reports`, in this order, while it watched.

    The stand-in `log` writes the plain first line the real one writes, Routemark's own test refusal (which
    shows the watch is attached), every report, and then the test refusal again and again: so the closing
    one a watch waits for when it is read always arrives after every report, as the real one's does.
    """
    write_root, profile = tmp_path / "w", tmp_path / "sandbox.sb"
    write_root.mkdir(exist_ok=True)
    profile.write_text(sandbox.profile_text(write_root, [], mark=MARK))
    own = f"Sandbox: cat(4000) deny(1) file-read-data {os.path.realpath(profile)}"

    def event(report: str) -> str:
        return json.dumps({"eventMessage": f"{report}\n{MARK}", "eventType": "logEvent", "messageType": "Error",
                           "processID": 0, "processImagePath": "/kernel", "senderImagePath": "/Sandbox"})

    before, after, log = tmp_path / "before.ndjson", tmp_path / "after.ndjson", tmp_path / "log"
    before.write_text("\n".join(['Filtering the log data using "sender == "Sandbox""', event(own),
                                 *(event(report) for report in reports)]) + "\n")
    after.write_text(event(own) + "\n")
    log.write_text(f"#!/bin/sh\ncat '{before}'\nwhile :; do cat '{after}'; sleep 0.05; done\n")
    log.chmod(0o755)
    monkeypatch.setattr(sandbox, "LOG", str(log))
    # The watch waits on the thing itself; these bounds only end a hung test (AGENTS.md), and nothing here
    # is about speed.
    monkeypatch.setattr(sandbox, "_OPENING_SECONDS", WITHIN)
    monkeypatch.setattr(sandbox, "_CLOSING_SECONDS", WITHIN)
    watch = sandbox.watching(_NoSandbox(profile, write_root))
    refused = watch.ended(read=True)
    assert "could_not_read" not in refused and "incomplete" not in refused, refused
    return refused


def _lines(refused: dict) -> list[tuple]:
    return [(one["process"], one["pid"], one["operation"], one["target"], one["times"]) for one in refused["recorded"]]


def _kinds(refused: dict) -> list[str]:
    return [one["operation"] for one in refused["recorded"]]


# --- 4. the kind is read from the first `(digits) deny(digits)` of a report ----------------------------------------


@on_macos
def test_the_kind_is_read_from_the_first_deny_of_a_report_whatever_a_file_is_named(tmp_path, monkeypatch):
    """A refused read of a file deliberately named like the middle of a report was recorded as an operation of
    the file's own making (`made-up-operation`): the pattern took the LAST `(digits) deny(digits)`. Under a
    rule keyed on the kind, a file name could mint kinds and take lines from real ones."""
    odd = "/Users/someone/work/x(1) deny(1) made-up-operation y"
    refused = _replayed(tmp_path, monkeypatch, _said("cat", 4201, "file-read-data", odd, 2))
    assert _lines(refused) == [("cat", 4201, "file-read-data", odd, 3)], refused


@needs_a_sandbox
def test_a_refused_read_of_a_file_named_like_a_report_is_recorded_as_the_read_it_was(tmp_path, monkeypatch):
    """The same, with the real sandbox and macOS's real record of it."""
    monkeypatch.setattr(sandbox, "_OPENING_SECONDS", WITHIN)
    monkeypatch.setattr(sandbox, "_CLOSING_SECONDS", WITHIN)
    write_root, outside = tmp_path / "w", tmp_path / "o"
    write_root.mkdir()
    outside.mkdir()
    fence = sandbox.prepare(write_root, outside)
    odd = tmp_path / "x(1) deny(1) made-up-operation y"
    odd.write_text("the user's own\n")
    watch = sandbox.watching(fence)
    subprocess.run(fence.argv(["/bin/cat", str(odd)]), cwd=write_root, env={"PATH": "/usr/bin:/bin"},
                   stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    refused = watch.ended(read=True)
    assert "could_not_read" not in refused, refused
    assert ("file-read-data", str(odd.resolve())) in {(one["operation"], one["target"]) for one in refused["recorded"]}, refused
    assert "made-up-operation" not in _kinds(refused), refused


# --- 1. which ten are kept -----------------------------------------------------------------------------------------


@on_macos
def test_the_refused_listener_of_a_failing_flutter_test_is_kept_among_the_noise(tmp_path, monkeypatch):
    reports = _a_flutter_test_refused_its_listener()
    assert len(reports) == 169, "the list is not the shape that was measured"
    refused = _replayed(tmp_path, monkeypatch, reports)
    kept = _lines(refused)
    assert ("dartvm", 4100, "network-bind", "local:*:0", 1) in kept, f"the refusal that explains the failure was not kept: {kept}"
    assert set(_kinds(refused)) == {"network-bind", "sysctl-write", "file-read-data", "file-read-metadata",
                                    "user-preference-read", "system-info"}, f"a kind was reported and is not shown: {kept}"
    # Ten lines, in the order each was last reported, as a watch does it one report at a time: a line the
    # watch let go and took again counts from when it was taken again (the measurement's own result).
    assert kept == [
        ("arch", 4110, "sysctl-write", "kern.curproc_arch_affinity", 16),
        ("xcrun", 4110, "file-read-data", TMP + "/xcrun_db", 16),
        ("xcrun", 4117, "file-read-metadata", TMP, 2),
        ("xcrun", 4117, "file-read-metadata", GLOBAL, 1),
        ("dartaotruntime", 4122, "user-preference-read", PREFERENCES, 4),
        ("dartvm", 4100, "network-bind", "local:*:0", 1),
        ("dartvm", 4100, "user-preference-read", PREFERENCES, 4),
        ("sw_vers", 4123, "system-info", SPACE, 27),
        ("sw_vers", 4123, "user-preference-read", PREFERENCES, 42),
        ("dartvm", 4100, "system-info", SPACE, 69),
    ], kept
    assert refused["not_kept"] == 265 and refused["not_kept"] + sum(line[4] for line in kept) == 447, refused


@on_macos
def test_a_watch_that_holds_ten_lets_go_the_oldest_line_of_the_kind_it_holds_most_lines_of(tmp_path, monkeypatch):
    """One report at a time, and never more than ten held. A repeat moves its line to the end: the latest."""
    def read(n):
        return _said("cat", 4300 + n, "file-read-data", f"/Users/someone/notes/{n}.txt")

    bind = _said("perl", 4390, "network-bind", "local:*:47311")
    reports = bind + _said("arch", 4391, "sysctl-write", "kern.curproc_arch_affinity")
    for n in range(1, 9):
        reports += read(n)   # ten lines held: the two above, which are the oldest, and eight reads
    for n in range(9, 13):
        reports += read(n)   # each one more than ten: the oldest READ is let go, never the two above
    reports += read(6)       # reported again: the latest now, with its count raised
    reports += bind          # and so is this
    refused = _replayed(tmp_path, monkeypatch, reports)
    assert [(line[2], line[3].rsplit("/", 1)[-1], line[4]) for line in _lines(refused)] == [
        ("sysctl-write", "kern.curproc_arch_affinity", 1),
        ("file-read-data", "5.txt", 1),
        *(("file-read-data", f"{n}.txt", 1) for n in range(7, 13)),
        ("file-read-data", "6.txt", 2),
        ("network-bind", "local:*:47311", 2),
    ], refused
    assert refused["not_kept"] == 4, refused


@on_macos
def test_every_kind_reported_is_shown_before_any_kind_is_shown_twice(tmp_path, monkeypatch):
    """One refusal each of three kinds, early and among thirty refused reads: neither the first ten refusals
    nor the last ten hold all three (what a check's watch and a delegate's kept until 0.1.0b25)."""
    once = {3: _said("perl", 4490, "network-bind", "local:*:47311"),
            8: _said("arch", 4491, "sysctl-write", "kern.curproc_arch_affinity"),
            14: _said("defaults", 4492, "user-preference-read", PREFERENCES)}
    reports = []
    for n in range(30):
        reports += once.get(n, []) + _said("cat", 4400 + n, "file-read-data", f"/Users/someone/notes/{n}.txt")
    refused = _replayed(tmp_path, monkeypatch, reports)
    kinds = _kinds(refused)
    assert len(kinds) == 10, refused
    assert {"network-bind", "sysctl-write", "user-preference-read"} <= set(kinds), \
        f"a kind was reported and is not shown, while another is shown {kinds.count('file-read-data')} times"
    # The reads kept are the latest seven.
    assert [line[3] for line in _lines(refused) if line[2] == "file-read-data"] == [
        f"/Users/someone/notes/{n}.txt" for n in range(23, 30)], refused
    assert refused["not_kept"] == 23, refused


@on_macos
def test_with_more_kinds_than_lines_no_kind_is_shown_twice(tmp_path, monkeypatch):
    reports = []
    for n in range(15):
        reports += _said("cat", 4500 + n, "file-read-data", f"/Users/someone/notes/{n}.txt")
    others = ["file-read-metadata", "file-read-xattr", "file-write-create", "file-write-data", "ipc-posix-shm-read-data",
              "mach-lookup", "network-bind", "network-outbound", "sysctl-write", "system-info", "user-preference-read"]
    for n, kind in enumerate(others):
        reports += _said("tool", 4550 + n, kind, f"target-{n}", 2)
    refused = _replayed(tmp_path, monkeypatch, reports)
    kinds = _kinds(refused)
    assert len(kinds) == 10 and len(set(kinds)) == 10, f"a kind is shown twice while another is not shown: {kinds}"
    assert kinds == others[1:], "what is kept is not the latest"
    assert (refused.get("by_kind") or {}).get("file-read-data") == 15, refused


@on_macos
def test_repeats_folded_by_macos_are_counted_on_their_line_and_in_the_count_by_kind(tmp_path, monkeypatch):
    reports = (_said("dartvm", 4600, "system-info", "net.link.addr", 161) + _said("dartvm", 4600, "system-info", SPACE, 1)
               + _said("dartvm", 4600, "network-bind", "local:*:0"))
    refused = _replayed(tmp_path, monkeypatch, reports)
    assert _lines(refused) == [("dartvm", 4600, "system-info", "net.link.addr", 162),
                               ("dartvm", 4600, "system-info", SPACE, 2),
                               ("dartvm", 4600, "network-bind", "local:*:0", 1)], refused
    assert refused.get("by_kind") == {"system-info": 164, "network-bind": 1}, refused
    assert refused["not_kept"] == 0, refused


@on_macos
def test_what_is_kept_is_redacted_as_it_is_read_the_count_by_kind_too(tmp_path, monkeypatch):
    key = "ghp_" + "".join(str((i * 7) % 10) for i in range(36))  # a synthetic placeholder's shape
    reports = _said("cat", 4700, "file-read-data", f"/Users/someone/{key}") + _said("tool", 4701, key, "somewhere")
    refused = _replayed(tmp_path, monkeypatch, reports)
    assert len(refused["recorded"]) == 2 and isinstance(refused.get("by_kind"), dict), refused
    assert key not in json.dumps(refused), refused


@on_macos
def test_a_process_name_is_redacted_as_it_is_read(tmp_path, monkeypatch):
    key = "ghp_" + "".join(str((i * 7) % 10) for i in range(36))  # a synthetic placeholder's shape
    refused = _replayed(tmp_path, monkeypatch, _said(key, 4702, "file-read-data", "/Users/someone/notes/a.txt"))
    assert len(refused["recorded"]) == 1 and key not in json.dumps(refused), refused


# --- 2. what is said of the rest -----------------------------------------------------------------------------------


def _the_measurements_own_example() -> dict:
    """The failing `flutter test` as the measurement shows it kept: ten lines, and 309 reports not kept."""
    recorded = [
        ("bash", 4101, "file-read-metadata", GLOBAL, 1),
        ("dartvm", 4100, "system-info", SPACE, 69),
        ("dartvm", 4100, "user-preference-read", PREFERENCES, 22),
        ("which", 4102, "file-read-metadata", GLOBAL, 2),
        ("which", 4103, "file-read-metadata", "/Users/someone/Library/Android/sdk/platform-tools/adb", 1),
        ("dart", 4104, "system-info", SPACE, 6),
        ("dart", 4104, "user-preference-read", PREFERENCES, 4),
        ("arch", 4110, "sysctl-write", "kern.curproc_arch_affinity", 16),
        ("xcrun", 4110, "file-read-data", TMP + "/xcrun_db", 16),
        ("dartvm", 4100, "network-bind", "local:*:0", 1),
    ]
    return {"recorded": [dict(zip(("process", "pid", "operation", "target", "times"), one)) for one in recorded],
            "not_kept": 309,
            "by_kind": {"network-bind": 1, "sysctl-write": 16, "file-read-data": 16, "file-read-metadata": 52,
                        "user-preference-read": 72, "system-info": 290}}


def test_what_is_not_kept_is_counted_by_kind_fewest_first_in_the_words_he_agreed():
    said = sandbox.refusals_said(_the_measurements_own_example())
    assert said[0] == ("macOS recorded these refusals by the sandbox while it ran, as it wrote them (facts; Routemark "
                       "names no cause):"), said
    assert said[9:] == [f"  xcrun (4110) file-read-data {TMP}/xcrun_db (16 times)",
                        "  dartvm (4100) network-bind local:*:0",
                        "  and 309 more not kept: 46 user-preference-read, 48 file-read-metadata, 215 system-info"], said


@on_macos
def test_the_rest_of_a_replayed_list_is_counted_by_kind_and_adds_up(tmp_path, monkeypatch):
    refused = _replayed(tmp_path, monkeypatch, _a_flutter_test_refused_its_listener())
    assert refused.get("by_kind") == {"network-bind": 1, "sysctl-write": 16, "file-read-data": 16, "file-read-metadata": 52,
                                      "user-preference-read": 72, "system-info": 290}, refused
    said = sandbox.refusals_said(refused)
    assert said[-1] == "  and 265 more not kept: 22 user-preference-read, 49 file-read-metadata, 194 system-info", said
    assert len(said) == 12, said


@on_macos
def test_the_kinds_a_watch_counts_by_name_have_a_ceiling_and_the_rest_are_one_count(tmp_path, monkeypatch):
    """So that what a watch holds stays bounded over a run of hours, whatever is reported to it."""
    reports = []
    for n in range(23):
        reports += _said("tool", 4800 + n, f"made-up-kind-{n:02d}", f"target-{n}", n)  # kind n is reported n + 1 times
    refused = _replayed(tmp_path, monkeypatch, reports)
    counted = refused.get("by_kind") or {}
    assert sorted(counted) == [f"made-up-kind-{n:02d}" for n in range(20)], refused
    assert refused.get("of_other_kinds") == 21 + 22 + 23, refused
    assert len(refused["recorded"]) == 10 and refused["not_kept"] == sum(range(1, 14)), refused
    said = sandbox.refusals_said(refused)
    assert said[-1].startswith("  and 91 more not kept: 1 made-up-kind-00, 2 made-up-kind-01, "), said
    assert "made-up-kind-13" not in said[-1] and "made-up-kind-20" not in said[-1], said
    (line,) = sandbox.refusals_in_one_line(refused)
    assert line.endswith("19 made-up-kind-18, 20 made-up-kind-19, and 66 of other kinds (only the first 20 kinds "
                         "reported are counted by name)."), line
    assert line.startswith("macOS recorded 276 refusals by the sandbox while it ran"), line


def test_a_record_written_before_the_count_by_kind_is_said_as_it_was_then():
    """0.1.0b24 and earlier, on users' machines: a check's first ten, a delegate's last ten, no kinds."""
    one = {"process": "perl", "pid": 41, "operation": "network-bind", "target": "local:*:47311", "times": 3}
    a_checks = sandbox.refusals_said({"recorded": [one], "not_kept": 302})
    assert a_checks[1:] == ["  perl (41) network-bind local:*:47311 (3 times)", "  and 302 more not kept"], a_checks
    a_delegates = sandbox.refusals_said({"recorded": [one], "not_kept": 266, "the_last": True})
    assert a_delegates[1:] == ["  perl (41) network-bind local:*:47311 (3 times)", "  and 266 earlier ones not kept"], a_delegates
    # Asked for in one line, such a record has no count by kind to give: it is said in full, and nothing fails.
    assert sandbox.refusals_in_one_line({"recorded": [one], "not_kept": 302}, A_RUN) == a_checks


def test_a_count_by_kind_that_does_not_add_up_is_not_said():
    """A record is a file on a disk. What is said of the rest is the number it holds, and kinds only when
    they account for exactly that number."""
    record = _the_measurements_own_example()
    for by_kind in ({"system-info": "many", "file-read-data": 16}, {"system-info": 290}, {"system-info": -1}, "many", None):
        assert sandbox.refusals_said({**record, "by_kind": by_kind})[-1] == "  and 309 more not kept", by_kind
    assert sandbox.refusals_said({**record, "of_other_kinds": "some"})[-1] == "  and 309 more not kept"
    # And nothing in a record's shape makes saying it fail.
    odd = {"recorded": [{"process": "cat", "pid": 1, "operation": ["not", "a", "kind"], "target": None, "times": 2}, "a line"],
           "not_kept": 3, "by_kind": {"file-read-data": 5}}
    assert sandbox.refusals_said(odd)[-1] == "  and 3 more not kept", sandbox.refusals_said(odd)
    assert sandbox.refusals_in_one_line({**odd, "recorded": "nonsense"}, A_RUN) == [
        "macOS recorded 5 refusals by the sandbox while it ran (facts; Routemark names no cause): 5 file-read-data."]


def test_kinds_are_said_of_the_rest_only_when_they_add_up_to_the_number_the_record_gives():
    record = _the_measurements_own_example()   # its kinds leave 309 once the kept lines are taken away
    assert sandbox.refusals_said({**record, "not_kept": 300})[-1] == "  and 300 more not kept"


# --- 3. a run or a check that did not fail is given one line -------------------------------------------------------


def _a_passing_analyze() -> dict:
    """A passing `flutter analyze` as measured: 3185 reports, five kinds, ten lines kept."""
    kept = [("dartvm", 5100, "system-info", SPACE, 2749), ("dartvm", 5100, "user-preference-read", PREFERENCES, 40),
            ("xcrun", 5110, "file-read-data", TMP + "/xcrun_db", 18), ("arch", 5110, "sysctl-write", "kern.curproc_arch_affinity", 18),
            ("xcrun", 5110, "file-read-metadata", TMP, 18), ("xcrun", 5117, "file-read-metadata", GLOBAL, 9),
            ("dart", 5104, "system-info", SPACE, 6), ("dart", 5104, "user-preference-read", PREFERENCES, 4),
            ("sw_vers", 5123, "system-info", SPACE, 27), ("sw_vers", 5123, "user-preference-read", PREFERENCES, 40)]
    by_kind = {"system-info": 3007, "user-preference-read": 84, "file-read-metadata": 58, "file-read-data": 18,
               "sysctl-write": 18}
    return {"recorded": [dict(zip(("process", "pid", "operation", "target", "times"), one)) for one in kept],
            "not_kept": 3185 - sum(one[4] for one in kept), "by_kind": by_kind}


THE_ONE_LINE = ("macOS recorded 3185 refusals by the sandbox while it ran (facts; Routemark names no cause): 18 "
                "file-read-data, 18 sysctl-write, 58 file-read-metadata, 84 user-preference-read, 3007 system-info.")
THE_COMMAND = f" To see the ten kept: `routemark progress --run {A_RUN}`."


def _an_attempt(**facts) -> dict:
    """What `progress.read` hands back for an ended sandboxed attempt, as far as the evidence reads it."""
    return {"run": A_RUN, "harness": "opencode", "ended": "2026-10-08T10:20:00+00:00", "exit_code": 0,
            "did_work": True, "failed": False, "refused_by_the_sandbox": _a_passing_analyze(), **facts}


def test_an_attempt_that_did_not_fail_is_given_one_line_in_the_words_he_agreed():
    said = progress.evidence_said(_an_attempt())
    about = [line for line in said if "macOS" in line or line.startswith("  ")]
    assert about == [THE_ONE_LINE + THE_COMMAND], said


def test_kinds_that_tie_are_said_by_name_whatever_order_they_were_first_reported_in():
    as_a_watch_writes_it = {"recorded": [], "not_kept": 3043, "by_kind": {"sysctl-write": 18, "system-info": 3007,
                                                                      "file-read-data": 18}}
    assert sandbox.refusals_in_one_line(as_a_watch_writes_it) == [
        "macOS recorded 3043 refusals by the sandbox while it ran (facts; Routemark names no cause): 18 file-read-data, "
        "18 sysctl-write, 3007 system-info."]


def test_a_run_held_at_its_budget_or_stopped_by_a_person_did_not_fail_and_is_given_the_one_line(ready):
    """Read from a record, through `progress.read`. Whether a run failed is `diagnose.failed`'s to say: handed
    `failed=False`, this passed whatever that said of a held or a stopped run (the reviews of b25)."""
    account, _ = go(ready)
    where = ready[0] / "state" / "runs" / account["run"] / "run.json"
    record = json.loads(where.read_text())
    the_one_line = THE_ONE_LINE + f" To see the ten kept: `routemark progress --run {account['run']}`."
    for fact in ({"held": {"at": "2026-10-08T10:19:00+00:00", "budget": 42000, "step": 3, "usage": {}}},
                 {"interrupted": {"at": "2026-10-08T10:19:00+00:00", "by": "Sam"}},
                 {"stopped": {"at": "2026-10-08T10:19:00+00:00", "by": "Sam"}}):
        # Ended by a signal, as such a run is, and with what a sandboxed run's record carries.
        where.write_text(json.dumps({**record, "exit_code": -15, "refused_by_the_sandbox": _a_passing_analyze(), **fact}))
        told = progress.read(account["run"])
        said = progress.evidence_said(told)
        assert [line for line in said if "macOS" in line or line.startswith("  ")] == [the_one_line], (fact, said)
        assert told["failed"] is False, (fact, told)


def test_an_attempt_that_failed_is_given_a_line_for_each_refusal_kept_as_before():
    said = progress.evidence_said(_an_attempt(exit_code=1, failed=True,
                                              path_under_your_home=["/Users/someone/.local/bin"]))
    start = said.index("macOS recorded these refusals by the sandbox while it ran, as it wrote them (facts; Routemark "
                       "names no cause):")
    assert said[start + 1] == "  dartvm (5100) system-info vfs.disk-space (2749 times)", said
    assert said[start + 11] == "  and 256 more not kept: 31 file-read-metadata, 225 system-info", said
    assert said[start + 12].startswith("Entries of the harness's PATH under your home"), said
    assert not any("To see the" in line for line in said), said


def test_progress_shows_the_refusals_kept_for_a_run_that_did_not_fail(ready):
    """`routemark progress` is where the one line points, so it shows them for ANY sandboxed run."""
    account, _ = go(ready)
    where = ready[0] / "state" / "runs" / account["run"] / "run.json"
    record = json.loads(where.read_text())
    assert record["exit_code"] == 0
    where.write_text(json.dumps({**record, "refused_by_the_sandbox": _a_passing_analyze()}))  # as a sandboxed run has it
    told = progress.read(account["run"])
    shown = progress.said(told)
    assert "  dartvm (5100) system-info vfs.disk-space (2749 times)" in shown, shown
    assert "  and 256 more not kept: 31 file-read-metadata, 225 system-info" in shown, shown
    # The same run, as `delegate` and `wait` say it when it ends: the one line, naming this run.
    lines, _ = waiting.ended_said(record_of(ready[0], account["run"]), told)
    assert [line for line in lines if "macOS" in line] == [
        THE_ONE_LINE + f" To see the ten kept: `routemark progress --run {account['run']}`."], lines


def test_a_check_that_passed_is_given_the_one_line_and_one_that_did_not_a_line_for_each_kept():
    passed = {"command": "flutter analyze", "exit_code": 0, "seconds": 9.1, "output": "",
              "refused_by_the_sandbox": _a_passing_analyze()}
    assert judge.sandbox_said(passed) == [THE_ONE_LINE], "`routemark checks` has no run, so it names no command"
    failed = {**passed, "exit_code": 1, "path_under_your_home": ["/Users/someone/.local/bin"]}
    said = judge.sandbox_said(failed)
    assert len(said) == 13 and said[1] == "  dartvm (5100) system-info vfs.disk-space (2749 times)", said
    assert said[-1].startswith("Entries of this check's PATH under your home"), said


def test_judge_prints_a_passed_checks_one_line_with_the_command_and_checks_prints_it_without(capsys):
    passed = {"command": "flutter analyze", "exit_code": 0, "seconds": 9.1, "output": "",
              "refused_by_the_sandbox": _a_passing_analyze()}
    on_an_open_project = {"command": "true", "exit_code": 0, "seconds": 0.1, "output": ""}
    cli._say_the_checks([passed, on_an_open_project], said_above=True, run_id=A_RUN)
    assert capsys.readouterr().out.splitlines() == [
        "  check 1 (flutter analyze) exited 0 in 9.1s", "    " + THE_ONE_LINE + THE_COMMAND,
        "  check 2 (true) exited 0 in 0.1s"]
    cli._say_the_checks([passed], said_above=False)
    assert capsys.readouterr().out.splitlines() == ["  check 1 (flutter analyze) exited 0 in 9.1s", "    " + THE_ONE_LINE]


def test_the_one_line_says_one_refusal_as_one_and_no_refusal_as_none():
    one = {"recorded": [{"process": "perl", "pid": 41, "operation": "network-bind", "target": "local:*:47311", "times": 1}],
           "not_kept": 0, "by_kind": {"network-bind": 1}}
    assert sandbox.refusals_in_one_line(one, A_RUN) == [
        "macOS recorded 1 refusal by the sandbox while it ran (facts; Routemark names no cause): 1 network-bind. "
        f"To see the 1 kept: `routemark progress --run {A_RUN}`."]
    assert sandbox.refusals_in_one_line({"recorded": [], "not_kept": 0, "by_kind": {}}, A_RUN) == [
        "macOS recorded no refusal by the sandbox while it ran."]
    could_not = {"could_not_read": "/usr/bin/log stream ended, exit 1, and said: Must be admin"}
    assert sandbox.refusals_in_one_line(could_not, A_RUN) == sandbox.refusals_said(could_not)
    missing = {**one, "incomplete": "Routemark's own test refusal did not appear in macOS's record within 5 seconds"}
    (line,) = sandbox.refusals_in_one_line(missing)
    assert line == ("macOS recorded 1 refusal by the sandbox while it ran (facts; Routemark names no cause): 1 "
                    "network-bind. macOS's record may be missing some: Routemark's own test refusal did not appear in "
                    "macOS's record within 5 seconds."), line


# --- progress shows what was kept for each check of a judged run, which is where a check's line points -------------


def _judged_with(ready, per_check: list) -> str:
    """An open project's run, judged, and then its record given what a sandboxed project's checks would carry."""
    machine_dir, repo_dir = ready
    file = repo_dir / project.FILE
    file.write_text(file.read_text().replace("commands = []", 'commands = ["true", "exit 3"]'))
    account, _ = go(ready)
    judge.capture(account["run"], say=lambda _: None)
    where = machine_dir / "state" / "runs" / account["run"] / "run.json"
    record = json.loads(where.read_text())
    for check, refused in zip(record["judgement"]["checks"], per_check):
        if refused is not None:
            check["refused_by_the_sandbox"] = refused
    where.write_text(json.dumps(record))
    return account["run"]


def test_progress_shows_what_was_kept_for_each_check_of_a_judged_run(ready):
    run = _judged_with(ready, [_a_passing_analyze(), _the_measurements_own_example()])
    told = progress.read(run)
    shown = progress.said(told)
    first = shown.index("Check 1 (true), when this run's result was judged:")
    second = shown.index("Check 2 (exit 3), when this run's result was judged:")
    assert shown[first + 2] == "  dartvm (5100) system-info vfs.disk-space (2749 times)", shown
    assert shown[second - 1] == "  and 256 more not kept: 31 file-read-metadata, 225 system-info", shown
    assert shown[second + 11] == "  dartvm (4100) network-bind local:*:0", shown
    assert shown[-1] == "  and 309 more not kept: 46 user-preference-read, 48 file-read-metadata, 215 system-info", shown
    assert [one["check"] for one in told["checks_refused_by_the_sandbox"]] == [1, 2], told["checks_refused_by_the_sandbox"]
    # An attempt's own evidence, as `delegate` and `wait` say it, is about the attempt and has no check in it.
    assert not any(line.startswith("Check ") for line in progress.evidence_said(told)), progress.evidence_said(told)


def test_a_record_written_by_an_earlier_build_is_still_said_without_a_crash(ready):
    """0.1.0b24 kept macOS's record only for what failed: a check's first ten, with no count by kind."""
    earlier = {"recorded": [{"process": "perl", "pid": 41, "operation": "network-bind", "target": "local:*:47311",
                             "times": 1}], "not_kept": 302}
    run = _judged_with(ready, [None, earlier])
    where = ready[0] / "state" / "runs" / run / "run.json"
    record = json.loads(where.read_text())
    where.write_text(json.dumps({**record, "refused_by_the_sandbox": {**earlier, "not_kept": 266, "the_last": True}}))
    told = progress.read(run)
    shown = progress.said(told)
    assert "  and 266 earlier ones not kept" in shown, shown
    assert shown[-3:] == ["macOS recorded these refusals by the sandbox while it ran, as it wrote them (facts; Routemark "
                          "names no cause):", "  perl (41) network-bind local:*:47311", "  and 302 more not kept"], shown
    assert [one["check"] for one in told["checks_refused_by_the_sandbox"]] == [2], told
    assert not any("Check 1 " in line for line in shown), shown
    for check in record["judgement"]["checks"]:
        judge.sandbox_said(check)  # and `judge`'s own words for them


def test_a_run_never_judged_and_an_open_projects_run_have_no_checks_to_show(ready):
    account, _ = go(ready)
    told = progress.read(account["run"])
    assert told["checks_refused_by_the_sandbox"] is None, told
    assert not any("macOS" in line for line in progress.said(told)), progress.said(told)


# --- the guidance moved with it ------------------------------------------------------------------------------------


def test_the_skills_say_what_is_stated_for_every_sandboxed_run_and_where_the_kept_refusals_are_shown():
    shipped = Path(sandbox.__file__).parent / "shipped"
    fix, reference, setup = (" ".join((shipped / name).read_text().split()) for name in (
        "routemark-fix/SKILL.md", "routemark/REFERENCE.md", "routemark-setup/SKILL.md"))
    assert "A check or an attempt that did NOT fail is given one line" in fix
    assert "`routemark progress --run <run id>` shows them for any sandboxed run, and for each check of its judgement" in fix
    assert "A run that did not fail is given one line by `routemark delegate`" in reference
    assert "`routemark progress --run <run id>`, which shows them for any sandboxed run and for each check" in reference
    assert "counted by kind" in fix and "counted by kind" in reference
    assert "under one that passed, one line, the count by kind" in setup, "what `routemark checks` prints"
    # What was true until 0.1.0b25, and is not now.
    assert "read only when the run failed" not in reference and "shows no such list" not in reference
    assert "last ten distinct refusals" not in fix and "the earlier ones counted" not in fix
    assert "under one that failed, what macOS recorded" not in setup


# --- the real sandbox: macOS's record is read for every sandboxed check and attempt ---------------------------------


def _waits_that_only_end_a_hung_test(monkeypatch) -> None:
    monkeypatch.setattr(sandbox, "_OPENING_SECONDS", WITHIN)
    monkeypatch.setattr(sandbox, "_CLOSING_SECONDS", WITHIN)


@needs_a_sandbox
def test_a_passing_check_on_a_sandboxed_project_records_what_macos_recorded_and_no_path_entries(machine, repo, monkeypatch):
    _waits_that_only_end_a_hung_test(monkeypatch)
    kept = repo / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    account, _ = go(a_project(machine, repo, [f"cat {kept}; true"]))
    (check,) = judge.capture(account["run"], say=lambda _: None)["checks"]
    assert check["exit_code"] == 0, check
    refused = check.get("refused_by_the_sandbox")
    assert isinstance(refused, dict) and "could_not_read" not in refused, check
    assert ("file-read-data", str(kept.resolve())) in {(one["operation"], one["target"]) for one in refused["recorded"]}, check
    assert refused["by_kind"].get("file-read-data", 0) >= 1, refused
    assert "path_under_your_home" not in check, "the PATH entries are a failed check's alone"


@needs_a_sandbox
def test_judge_gives_a_passing_check_one_line_and_the_command_in_it_shows_what_was_kept(machine, repo, monkeypatch, capsys):
    """The line must be TRUE where it is printed: `routemark progress` shows a judged run's checks' refusals."""
    _waits_that_only_end_a_hung_test(monkeypatch)
    kept = repo / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    account, _ = go(a_project(machine, repo, [f"cat {kept}; true"]))
    capsys.readouterr()
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out.splitlines()
    at = next(n for n, line in enumerate(said) if line.startswith("  check 1 ("))
    assert re.fullmatch(r"    macOS recorded \d+ refusals? by the sandbox while it ran \(facts; Routemark names no cause\): "
                        r".*\d+ file-read-data.*\. To see the (ten|\d) kept: `routemark progress --run "
                        + re.escape(account["run"]) + r"`\.", said[at + 1]), said[at:at + 3]
    assert not said[at + 2].startswith("    "), f"a check that passed is given ONE line: {said[at:at + 4]}"
    assert cli.main(["progress", "--run", account["run"]]) == 0
    shown = capsys.readouterr().out
    after = shown[shown.index("Check 1 ("):]
    assert re.search(r"  cat \(\d+\) file-read-data " + re.escape(str(kept.resolve())), after), shown


@needs_a_sandbox
def test_progress_shows_what_was_kept_for_a_hidden_check_under_the_number_judge_gave_it(machine, repo, monkeypatch, capsys):
    monkeypatch.setattr(sandbox, "_OPENING_SECONDS", WITHIN)
    monkeypatch.setattr(sandbox, "_CLOSING_SECONDS", WITHIN)
    kept = repo / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    ready = a_project(machine, repo, ["true"])
    account, _ = go(ready, hidden=hidden_file(machine, [f"cat {kept}; true"]))
    capsys.readouterr()
    assert cli.main(["judge", "--run", account["run"]]) == 0
    said = capsys.readouterr().out.splitlines()
    at = next(n for n, line in enumerate(said) if line.startswith("  check 2 ("))
    assert said[at + 1].endswith(f"To see the 1 kept: `routemark progress --run {account['run']}`."), said[at:at + 2]
    assert cli.main(["progress", "--run", account["run"]]) == 0
    shown = capsys.readouterr().out
    assert "Check 2 (" in shown, "the command a hidden check's line ends on does not show that check"
    assert f"file-read-data {kept.resolve()}" in shown[shown.index("Check 2 ("):], shown


@needs_a_sandbox
def test_routemark_checks_gives_a_passing_check_the_count_by_kind_and_names_no_command(machine, repo, monkeypatch, capsys):
    _waits_that_only_end_a_hung_test(monkeypatch)
    kept = repo / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    a_project(machine, repo, [f"cat {kept}; true"])
    capsys.readouterr()
    assert cli.main(["checks", "--project", str(repo)]) == 0
    said = capsys.readouterr().out.splitlines()
    at = next(n for n, line in enumerate(said) if line.startswith("  check 1 ("))
    under = "\n".join(said[at + 1:at + 2])
    assert re.fullmatch(r"    macOS recorded \d+ refusals? by the sandbox while it ran \(facts; Routemark names no cause\): "
                        r".*\d+ file-read-data.*\.", under), said
    assert "routemark progress" not in "\n".join(said), "`routemark checks` has no run to show"


@needs_a_sandbox
def test_a_sandboxed_delegate_that_did_not_fail_records_what_macos_recorded_and_is_given_one_line(machine, repo, monkeypatch):
    _waits_that_only_end_a_hung_test(monkeypatch)
    kept = repo / "kept-by-the-user.txt"
    kept.write_text("the user's own\n")
    monkeypatch.setenv("PATH", f"{os.path.expanduser('~')}/.routemark-test-not-there/bin{os.pathsep}{os.environ['PATH']}")
    install(machine)
    project.create(repo, containment="sandboxed")
    task = contract(machine, "task = " + json.dumps(a_task_that_tries("Write a greeting.", reads=[kept])) + "\n")
    account, _ = go((machine, repo), task=task)
    assert account["exit_code"] == 0
    record = record_of(machine, account["run"])
    refused = record.get("refused_by_the_sandbox")
    assert isinstance(refused, dict) and "could_not_read" not in refused, record
    assert ("file-read-data", str(kept.resolve())) in {(one["operation"], one["target"]) for one in refused["recorded"]}, refused
    assert "the_last" not in refused and refused["by_kind"].get("file-read-data", 0) >= 1, refused
    assert "path_under_your_home" not in record, "the PATH entries are a failed attempt's alone"
    told = progress.read(account["run"])
    lines, _ = waiting.ended_said(record, told)
    (line,) = [line for line in lines if "macOS" in line]
    assert line.startswith("macOS recorded ") and line.endswith(f"kept: `routemark progress --run {account['run']}`."), lines
    assert str(kept.resolve()) not in "\n".join(lines), "a run that did not fail is given the count, not the list"
    assert any(str(kept.resolve()) in shown for shown in progress.said(told)), "`progress` does not show what was kept"
