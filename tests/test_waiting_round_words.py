"""The waiting round's words (ROU-193, step 2; `docs/reviews/waiting-2026-10-22/WORDS-193.md`, the founder's yes
of 2026-10-23 to rows 1 to 4 with "almost always" in row 2).

Measured on both Macs (`MEASURE-193.md`): the desktop app and the terminal `claude` wake on a background exit and
hold their prompt cache across a 50-minute idle wait; the desktop app writes the whole session again after an hour;
headless, a backgrounded command holds the call. So the backgrounded `routemark wait` keeps a bound under the
cache's life, and the Claude Code skill says why with the measured figures. Skill text, no product change.
"""
from pathlib import Path

SHIPPED = Path(__file__).resolve().parents[1] / "src" / "routemark" / "shipped"


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


def test_the_claude_code_skill_backgrounds_the_wait_with_a_bound_under_the_caches_life():
    """Row 2: the desktop and terminal point keeps `--wait-up-to 50m` on the backgrounded wait, names the bound
    among what wakes the session, and gives the arithmetic with the measured figures."""
    text = _flat(SHIPPED / "routemark-claude-code" / "SKILL.md")
    point = text[text.index("**With the launcher installed**"):text.index("**Without the launcher**")]
    assert "with `--wait-up-to 50m` in place of `9m`, with `run_in_background: true`, and end your turn" in point
    assert "A question, the run's end or the bound makes that wait exit" in point
    assert "start the `routemark wait --run <run id> --wait-up-to 50m` line it printed last the same way" in point
    assert ("The bound is under your cache's life, an hour on this host: a return inside it almost always finds the "
            "cache, reads your session once and writes under 500 tokens; a wait with no bound once came back after "
            "72 minutes and wrote the whole session again, 168,237 tokens.") in point
    assert "without its `--wait-up-to 9m`" not in text, "the unbounded background wait is gone"
    # Headless and any host not named stay on the foreground nine-minute cells (row 3, unchanged).
    assert "Anywhere else, run the `routemark wait --run <run id> --wait-up-to 9m` line it prints last" in point


def test_the_claude_code_skill_says_what_was_measured_on_each_host():
    """Row 1: the measurement paragraph names both interactive hosts, the three dates and the cache's life, and
    says the headless case plainly."""
    text = _flat(SHIPPED / "routemark-claude-code" / "SKILL.md")
    assert ("In the desktop app and the terminal `claude` a background command outlived the end of the turn and "
            "woke the session when it exited (2026-10-13, 2026-10-15 and 2026-10-22, the Mac Studio), and both "
            "held their prompt cache across a 50-minute idle wait while the desktop app wrote the whole session "
            "again after 61 minutes: the first point below rests on that.") in text
    assert ("Headless (`claude -p`, measured 2026-10-22), a command started in the background does not free your "
            "call: the call is held until the command exits or Claude Code's own ten-minute cap on a background "
            "command ends it, and you are woken inside the call with your cache warm; so headless you wait in the "
            "foreground, one bounded call after another, and backgrounding buys nothing.") in text
    assert "(2026-10-13 and 2026-10-15, the Mac Studio)" not in text


def test_the_reference_says_the_wake_is_bounded_under_the_caches_life():
    """Row 4: the reference's one sentence on the wake, with the headless case in brackets."""
    text = _flat(SHIPPED / "routemark" / "REFERENCE.md")
    assert ("in Claude Code's desktop app and terminal, a `routemark wait --run <run id> --wait-up-to` bounded "
            "under your cache's life and started in the background wakes the session when it exits, before the "
            "cache is gone (headless, a backgrounded command holds the call instead, so there you wait in the "
            "foreground). With the launcher, that bound is your own observation cadence") in text
    assert "in Claude Code's desktop app, a `routemark wait --run <run id>` started in the background wakes" not in text
