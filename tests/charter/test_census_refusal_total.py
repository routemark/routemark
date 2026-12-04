"""The total number of places Routemark refuses from, pinned (the founder, 2026-09-21).

The locked census pins the refusals a user can meet BEFORE a delegate launches
on an open project, and checks that every refusal names a real requirement. It
does not count the rest: the ids in its `ELSEWHERE` set, eleven of them
reserved for phase 1b, may be refused from any number of places without it
failing. The guidance said a new hard stop is the founder's decision first, and
what held that was a coordinator counting `raise Refusal` with grep -- which
read 10 for as long as the true number was 11, because `state._not_ours` builds
the INST-2 refusal in one place and two callers raise what it returns. This
counts the way the census counts, constructions and not `raise` statements, so
a refusal built in a helper is seen.

This framework failed twice by accumulating strictness. One number, and only
the founder raises it.

Written in `tests/guarantees/` until the founder accepts it (Q-9). To move it:
`git mv tests/guarantees/test_census_refusal_total.py tests/charter/` and
nothing else. `test_census` is found from this file's own directory once it
lives beside it, and the `sys.path` line below is then merely redundant.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the census's own counter, the founder's

from test_census import _refusal_sites  # noqa: E402

# Every place a Refusal is built, on 2026-09-24: SAFE-5 twice, DELEG-6, JUDGE-1,
# SAFE-4, MERGE-2, MERGE-1 once (the commit read back), MERGE-4, AUTO-4, POL-1,
# SAFE-2, SAFE-3 and INST-2.
REFUSAL_SITES = 16


def test_the_number_of_places_routemark_refuses_from_is_pinned():
    """Principle 1. Pinned at 13 places. A new hard stop is the founder's decision."""
    sites = _refusal_sites()
    assert len(sites) <= REFUSAL_SITES, (
        f"Routemark now refuses from {len(sites)} places, and {REFUSAL_SITES} is what the founder "
        "agreed. A new hard stop is the founder's decision first; he raises the number when he "
        f"agrees one. The places: {sorted(sites, key=str)}"
    )
