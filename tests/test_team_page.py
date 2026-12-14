"""Exercise the shipped team page with controlled HTTP completion order, without a server."""
from pathlib import Path
import re
import shutil
import subprocess

import pytest


@pytest.mark.parametrize("case", [
    "switch_theme", "slow_poll", "pending_remove", "stale_success", "stale_failure",
    "remove_retry", "refresh_failure", "connect_refresh", "connect_retry",
    "connect_stale", "claim_choice",
    # ROU-162: in-progress words, frozen controls, the pending count, the failure's reason, the preview.
    "busy_check", "busy_connect", "busy_remove", "stale_frozen", "pending_words", "failure_reason",
    "receipt_states", "first_connection", "cancel_setup", "preview_text", "preview_summary", "preview_empty", "poll_keeps_cards",
    # The fix pass: the removal limit stays in view beside its button.
    "removal_words_in_view",
    # M4b: the preview counts the ended attempts the document holds.
    "preview_attempts", "preview_attempts_absent",
    # The final pass: the founder's two sentences of 2026-10-12.
    "sending_words",
    # M6: the preview counts the waiting lines the document holds, beside its ended attempts.
    "preview_waiting", "preview_waiting_absent",
    # M6, the final pass (the founder, 2026-10-13: "When something is being fetched - we should show a
    # progress indicator"): the place of the cards says the page is reading until its first answer is
    # shown, in each of the three outcomes; a key typed meanwhile stays; a later read is not said.
    "reading_then_cards", "reading_then_none", "reading_then_failure",
    "reading_first_read_only", "reading_not_again_after_failure",
    # What the founder met on 2026-10-13 (`docs/reviews/team-edition-m6/NOTES-PACKAGE.md`, 41): a key checked
    # before the page's first read had answered went without the console's token, was refused, and was gone
    # from the box. While the page holds no token the Check key button cannot send a check; what is typed
    # meanwhile stays; the button is on the moment a read's answer brings the token, and a check then carries
    # it; a read that failed brought none; a connected organisation's card and its removal are as they were.
    # Two earlier cases are gone with the order of events they were of, a check sent before the first answer
    # (`initial_failure`, `reading_until_shown`): the page no longer allows it. What was left of the first,
    # that no organisation need be connected to check and connect a key, is `token_with_none_connected`.
    "token_button_waits", "token_click_sends_nothing", "token_key_kept", "token_check_carries_it",
    "token_after_a_failed_read", "token_with_none_connected", "token_card_and_removal_as_before",
    # M7 (TEAM-4 as reworded 2026-10-12): the service's one fixed answer, kept as the reason "not subscribed", is
    # said in the founder's one sentence in the place of the failure's lines; every other reason as before.
    "not_subscribed_sentence", "not_subscribed_only_for_that_reason",
    # The founder's 5.8 of 2026-10-18: the service's one line, when the sender kept it, in one sentence.
    "service_said_sentence", "service_said_absent",
    # Codex's review of night-2, row 6: the page's period only where the service's line has no mark of its own.
    "service_said_ends_its_sentence_once",
])
def test_team_page_ordering(case):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [node, str(root / "tests/support/team_page_ordering.cjs"),
         str(root / "src/routemark/page/team.js"), case],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_team_page_hides_what_it_marks_hidden_and_shows_a_request_under_way():
    """ROU-162: the checked section uses `display: grid`, which would override `hidden` and show an
    empty preview before any key is checked; a button with a request out is marked busy for the eye too."""
    root = Path(__file__).resolve().parents[1] / "src/routemark/page"
    html, css = (root / "team.html").read_text(), (root / "console.css").read_text()
    assert '<main id="view" class="org-page">' in html
    assert '<section id="checked" class="org-checked" hidden>' in html
    rule = re.search(r"\.org-page \[hidden\]\s*\{([^}]*)\}", css)
    assert rule and "display: none" in rule.group(1)
    assert re.search(r'\.org-button\[aria-busy="true"\]::before\s*\{', css)
    for element_id in ("check-status", "connect-status", "preview-summary", "message"):
        assert f'id="{element_id}"' in html, element_id
    assert "style=" not in html and "<style" not in html and html.count("<script") == 1


def test_the_place_of_the_cards_holds_the_line_that_says_the_page_is_reading():
    """The final pass of M6. The line is in the place where the cards will appear, empty until the page's
    own script says it is reading; it is the console's own line for a read under way (`reading`, with its
    `skeleton`, from the one stylesheet), and a `status` line, which is how this page announces a change:
    no image, no inline style, no second script."""
    root = Path(__file__).resolve().parents[1] / "src/routemark/page"
    html, css, script = ((root / name).read_text() for name in ("team.html", "console.css", "team.js"))
    assert ('<div id="connections" class="org-list"><p id="reading" class="reading" role="status"></p></div>'
            in html), "the line is not in the place where the cards will appear, as a status line"
    for rule in (r"^\.reading\s*\{", r"^\.skeleton\s*\{", r"^\.org-page \[hidden\]\s*\{"):
        assert re.search(rule, css, re.M), f"the page's own stylesheet has no rule {rule}"
    # The cards stand in columns; the line is across the whole of their place, never squeezed into one.
    across = re.search(r"^\.org-list > \.reading\s*\{([^}]*)\}", css, re.M)
    assert across and "grid-column: 1 / -1" in across.group(1), "the line is not across the place of the cards"
    assert "style=" not in html and "<style" not in html and html.count("<script") == 1
    assert "<img" not in html.split("</header>", 1)[1], "an image stands in the page's body"
    assert script.count('"Reading the organisations this machine is connected to\u2026"') == 1, (
        "the words are not in the page's own script, once")
    assert "createElement(\"img\")" not in script and "new Image" not in script and "style." not in script
