"""DISC-4 as the founder reworded it on 2026-12-09 (ROU-220): a version read off a run's record is said in a new
place, beside the installed one on a harness's line of `routemark discover --project`.

What a record holds in its `version` is what a harness printed about itself, or what was read inside an image:
text somebody else chose. It is said there as the version NUMBER in its first line and nothing else
(`summary._a_version`, the one narrow reading, through `report.versions_ran`), and not at all where the credential
remover would change that number. The line is printed with no remover of its own, so the narrow reading is the
one mechanism between a record's text and the terminal: each of its two uses (the last merged task's, and the
image's) has a row in `tests/support/guarantee_mutations.py`, and each was watched to fail on this test's own
assertion with its reading taken out.

The stand-ins have the real shapes: a merged task's tip and an image run, each holding a credential-shaped value
BARE in its `version`, beside a record whose version is said the way a harness says it (`opencode v2.2.5`).
Synthetic placeholders only. Written with its module, in `tests/guarantees/` until the founder accepts it.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import machine  # noqa: E402,F401  (fixture: the pretend machine)

SYNTHETIC_KEY = "sk-" + "q1W2e3R4t5Y6u7I8" * 2


def _a_project(machine, name, image=False) -> Path:
    root = machine.tmp / name
    root.mkdir()
    if image:
        (root / "routemark.toml").write_text('containment = "image"\ndata_policy = "unrestricted"\n')
    return root


def _a_run(machine, run_id, root, version, **more) -> str:
    return routemark.a_record_holding(machine, {
        "run": run_id, "project": str(root.resolve()), "harness": "opencode", "provider": "fakeprovider",
        "model": "fake-model", "version": version, "started": "2026-11-01T09:00:00+00:00", **more}, called=run_id)


def _the_harness_line(done) -> str:
    (line,) = [one for one in done.stdout.splitlines() if one.startswith("opencode ")]
    return line


def test_disc_4_a_version_off_a_record_is_said_as_its_number_and_a_credential_in_it_never(machine):
    machine.install_fake_harness(version="2.4.2")
    merged = {"ended": "2026-11-01T09:30:00+00:00", "exit_code": 0, "session": "ses_1"}
    # A host project whose last merged task holds a credential bare, and one whose holds a harness's own words.
    keyed, plain = _a_project(machine, "keyed"), _a_project(machine, "plain")
    _a_run(machine, "20261101T090000-aaaaaa", keyed, SYNTHETIC_KEY, merge={"at": "2026-11-01T10:00:00+00:00"},
           **merged)
    _a_run(machine, "20261101T090000-bbbbbb", plain, "opencode v2.2.5", merge={"at": "2026-11-01T10:00:00+00:00"},
           **merged)
    # An image project whose newest image run holds a credential bare, and one whose holds a number.
    image_keyed, image_plain = _a_project(machine, "image-keyed", True), _a_project(machine, "image-plain", True)
    _a_run(machine, "20261101T090000-cccccc", image_keyed, SYNTHETIC_KEY, containment="image")
    _a_run(machine, "20261101T090000-dddddd", image_plain, "2.2.6", containment="image")

    said = {root.name: _the_harness_line(routemark.discover_said(machine, root))
            for root in (keyed, plain, image_keyed, image_plain)}
    for name, line in said.items():
        assert SYNTHETIC_KEY not in line, f"a credential in a run's recorded version was printed ({name})"
    assert "opencode v2.2.5" not in said["plain"], "what the harness printed beside its version number was said"
    assert "2.2.5" in said["plain"] and "2.2.6" in said["image-plain"], (
        f"a version on a record was not said as its number: {said}")
    # Where the record's version does not read as a number, nothing is said beside the installed one.
    alone = _the_harness_line(routemark.discover_plain(machine))
    assert said["keyed"] == said["image-keyed"] == alone, (said, alone)
