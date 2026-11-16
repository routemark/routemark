"""Summary format 5: the readings taken where TEAM-1's words leave room, each pinned here.

The guarantees are in `tests/guarantees/test_team_1_format_5_guarantees.py` and the founder's locked test. This
file holds the edges of the three additions (the founder's "yes to 1, 2 and 3" of 2026-10-18): what a check's
head is for commands of every shape a record can hold, what an attempt's category and checks and a merge's
containment say of a record that holds less, or something of another shape. Records are written by hand, as an
older Routemark or an edited file would leave them; nobody here is real.
"""

from __future__ import annotations

import json

import pytest

from routemark import summary
from test_organisations import task, local  # noqa: F401  (fixture)
from test_summary_format_4 import FAILS, JUDGED, PASSES, TREE, _merged, _rewritten, _the_merge

SYNTHETIC_KEY = "sk-" + "z1X2c3V4b5N6m7Q8" * 2


@pytest.mark.parametrize("command, head", [
    ("pytest", "pytest"),
    ("pytest -q tests/", "pytest"),
    ("  npm   test  ", "npm"),
    ("make check\nmake lint", "make"),  # a check of several lines: the first word of the first
    ("\tuv run pytest", "uv"),
    ("./scripts/check.sh", None),  # a first word holding a `/` names a file
    ("/usr/bin/env pytest", None),
    ("API_TOKEN=x pytest", None),  # a first word holding an `=` is a variable's value
    ("", None), ("   \n ", None), (None, None), (7, None), (["pytest"], None),
    ("p" * 80, "p" * 80), ("p" * 81, None),  # the shape the service holds a head to
    (f"{SYNTHETIC_KEY} --check", None),  # a word the credential remover would change is not a head
    # A head is made only of what a tool's name is made of (the triage's P0 of night-2): ASCII letters and
    # digits, `_`, `-`, `.` and `+`. Shell punctuation, a quote, a `$`, a glob or a control character: null.
    ("python3.12 -m pytest", "python3.12"), ("g++ -o x x.cc", "g++"), ("cargo test", "cargo"), ("make", "make"),
    ("pre-commit run", "pre-commit"), ("go_vet_all", "go_vet_all"),
    ("pytest;customer_acme_refunds.py", None), ("pytest<customer_acme_refunds.py", None),
    ("pytest|tee out.txt", None), ("pytest&&make", None), ("pytest>out.txt", None), ("pytest(x)", None),
    ('"pytest" -q', None), ("'pytest' -q", None), ("`pytest`", None), ("$TOOL -q", None), ("${TOOL}", None),
    ("*.sh", None), ("check?.sh", None), ("[ab]", None), ("~user", None), ("pytest#x", None), ("a,b", None),
    ("pytest\\x", None), ("pytest\x00", None), ("pytest\x07 -q", None), ("pytest\x1b[0m", None),
    ("pytest\x7f", None), ("p\u00fftest", None), ("\uff50ytest", None),
])
def test_a_checks_head_is_the_first_word_of_its_command_where_it_has_that_shape(command, head):
    assert summary._a_head(command) == head


def test_a_hidden_checks_head_is_null_whatever_its_command(local):
    _merged(local, judgement={"checks": [PASSES], "hidden_checks": [{"command": "pytest", "exit_code": 0}]})
    assert [check["head"] for check in _the_merge()["checks"]] == ["true", None]


def test_a_check_the_record_holds_in_another_shape_has_no_head_and_never_stops_the_document(local):
    _merged(local, judgement={"checks": ["pytest", {"exit_code": 0}, {"command": ["pytest"], "exit_code": 0}]})
    assert [check["head"] for check in _the_merge()["checks"]] == [None, None, None]


def _attempt(org="northwind"):
    [row] = summary.document(org)["tasks"]
    [attempt] = row["runs"]
    return attempt


def test_an_attempt_that_was_not_judged_says_no_checks_and_one_judged_with_none_says_an_empty_list(local):
    run, where = task(local)
    assert _attempt()["checks"] is None
    _rewritten(where, judgement={"tree": TREE, "judged": JUDGED})
    assert _attempt()["checks"] == []
    _rewritten(where, judgement={"tree": TREE, "judged": JUDGED, "checks": [FAILS]})
    assert _attempt()["checks"] == [{"number": 1, "hidden": False, "head": "false", "result": "did_not_pass"}]


@pytest.mark.parametrize("attributed, said", [
    ({"by": "Sam", "why": "x", "at": "2026-10-18T09:00:00+00:00", "category": "wrong-file-touched"},
     "wrong-file-touched"),
    ({"by": "Sam", "why": "x", "at": "2026-10-18T09:00:00+00:00"}, None),  # an attribution before format 5
    ({"category": "Tests-Missing"}, None), ({"category": "tests missing"}, None),
    ({"category": f"other {SYNTHETIC_KEY}"}, None), ({"category": ["other"]}, None), ("other", None), (None, None),
])
def test_a_category_is_one_of_the_five_words_or_null(local, attributed, said):
    run, where = task(local)
    _rewritten(where, attribution="delegate", attributed=attributed)
    assert _attempt()["category"] == said
    assert SYNTHETIC_KEY not in json.dumps(summary.document("northwind"))


@pytest.mark.parametrize("containment, said", [
    ("open", "open"), ("sandboxed", "sandboxed"), ("Sandboxed", None), ("fenced", None), (True, None),
    ({"containment": "open"}, None), (f"open {SYNTHETIC_KEY}", None),
])
def test_a_merges_containment_is_the_records_word_or_null(local, containment, said):
    _merged(local, containment=containment)
    assert _the_merge()["containment"] == said
    assert SYNTHETIC_KEY not in json.dumps(summary.document("northwind"))


@pytest.mark.parametrize("judged", [
    {"checks": 7}, {"checks": [PASSES], "hidden_checks": 7}, {"checks": "pytest"}, {"checks": {"command": "true"}},
    {"checks": [PASSES], "hidden_checks": "true"},
])
def test_a_judgement_whose_checks_are_not_a_list_says_no_checks_and_never_stops_the_document(local, judged):
    """A record Routemark did not write this way (Codex's review of night-2, row 3): the attempt's checks are
    null and the merge's are none, never a crash of the whole document."""
    _merged(local, judgement=judged)
    assert _the_merge()["checks"] == []
    assert _attempt()["checks"] is None
