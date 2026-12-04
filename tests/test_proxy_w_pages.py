"""The proxy round's words on the two public pages (ROU-186, track W, 2026-10-19): what the README's limits and
`sandbox.what_is_said` now say, said there too. The decisions are those of `test_proxy_w_words.py`. The pages are
live only when the founder deploys them.
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site" / "index.html"
DOCS_PAGE = REPO / "site" / "docs.html"
TERMS_PAGE = REPO / "site" / "terms.html"


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_the_page_says_what_the_readme_says():
    text = _flat(SITE.read_text())
    assert "<tr><td>OpenCode</td><td>Open and sandboxed projects</td></tr>" not in text
    # The setup round's track C (2026-11-02): OpenCode 2 runs on image projects since 0.1.0b52.
    assert "<tr><td>OpenCode</td><td>Open and image projects; sandboxed up to 1.x</td></tr>" in text
    assert "All three run on open and sandboxed projects" not in text
    assert ("All three run on open projects; Pi and Prime are the sandboxed harnesses, and OpenCode 2.0 runs on "
            "open projects and, in a container, on image projects, but not sandboxed until OpenCode offers a way to "
            "run without listening on a port.") in text
    assert ("A delegate paid by a subscription login runs on open projects only, except on an OpenCode 1.x, which is "
            "given its saved logins; on a sandboxed project the way is an API key you export yourself, and for "
            "OpenRouter, Anthropic and OpenAI on Pi or Prime, Routemark keeps that key outside the sandbox, unless "
            "your environment also holds another credential the harness takes before that key: then both are "
            "inside, and Routemark says so when the run starts.") in text
    # The pre-pilot round (his decision 3 "A", 2026-12-02; the words his "Yes, all parts", 2026-12-03): the
    # warning is kept and names no subscription's token.
    assert "ANTHROPIC_OAUTH_TOKEN" not in text and "subscription's token" not in text
    assert "Routemark does not sit in between." not in text


def test_the_docs_page_says_what_the_sandbox_words_and_the_readme_say():
    text = _flat(DOCS_PAGE.read_text())
    assert "It runs without your global instructions and skills." not in text
    assert ("Your global instructions and skills reach it only where they are among the harness's own files "
            "below.") in text
    assert ("<strong>The harness's own files (its settings, its code), and for some harnesses its login, can be "
            "read</strong>, because the harness needs them to start and to call a provider.") in text
    assert ("On Pi or Prime, an OpenRouter, Anthropic or OpenAI key you exported for the run's provider stays "
            "outside the sandbox: the delegate is given a stand-in, unless your environment also holds another "
            "credential the harness takes before that key: then both are inside, and Routemark says so when the "
            "run starts.") in text
    assert "<strong>Delegates:</strong> OpenCode on open and sandboxed projects; Prime on open" not in text
    # The setup round's track C (2026-11-02): OpenCode 2 runs on image projects since 0.1.0b52.
    assert ("<strong>Delegates:</strong> Pi and Prime on open and sandboxed projects; OpenCode on open projects "
            "and, in a container, on image projects, and on sandboxed ones only up to 1.x: 2.0 does not run "
            "sandboxed until OpenCode offers a way to run without listening on a port. A delegate paid by a "
            "subscription login runs on open projects only, "
            "except on OpenCode 1.x, which is given its saved logins.</li>") in text
    # The pre-pilot round: the exported token is no longer said to be a way in, here or anywhere on the page.
    assert "ANTHROPIC_OAUTH_TOKEN" not in text and "subscription's token" not in text


def test_the_terms_page_says_the_proxy_in_the_founders_words():
    """Word sheet 3 of the proxy round, his A of 2026-10-19: the terms' sentence on what a provider receives, and the
    page's date with it."""
    text = _flat(TERMS_PAGE.read_text())
    assert "Routemark does not sit in between and does not change that." not in text
    assert ("Routemark does not change that. On a sandboxed project, when Pi or Prime calls OpenRouter, Anthropic or "
            "OpenAI, the call passes through a small proxy of Routemark's on your own machine, which adds the API key "
            "you exported and sends it on to that provider alone; the proxy keeps nothing of what passes through "
            "it.") in text
    # His J5 (A) of 2026-11-03 (the setup round, `docs/reviews/setup-round-2026-11-02/WORDS-JOIN.md` section 5):
    # after his sentence, left word for word, in the same list item. The date moves on the day he deploys it.
    item = text[text.index("<li><strong>They receive what the delegate reads.</strong>"):]
    item = item[:item.index("</li>")]
    assert ("the proxy keeps nothing of what passes through it. On a sandboxed or image project, when OpenCode calls "
            "the Kimi coding plan or Ollama Cloud, the same proxy does the same.") in item
    assert "Last changed 16 November 2026." in text
