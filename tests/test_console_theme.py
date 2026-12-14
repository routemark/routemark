"""The local console takes the site's palette (ROU-178, the founder's 5.7 A of 2026-10-18: one set of tokens, the
site's, in both consoles). The stylesheet's `:root` begins with the site's palette block verbatim, and its two dark
blocks begin with the site's dark values; every other colour in the stylesheet is drawn from those tokens. The
values are held here literally, as the service's own suite holds them: the site's `site/site.css` is the source,
and a change there is a change here."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "src/routemark/page/console.css"

LIGHT = [
    ("--paper", "#f1f4ef"),
    ("--paper-2", "#e6e9e4"),
    ("--ink", "#14231d"),
    ("--muted", "#4c5a53"),
    ("--edge", "#000b06"),
    ("--hair", "#c3c8c3"),
    ("--green", "#1e5a45"),
    ("--blaze", "#f2b21b"),
    ("--on-blaze", "#14231d"),
    ("--stop", "#ba1a1a"),
    ("--code", "#e0e3de"),
    ("--sans", 'Chivo, "Avenir Next", "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif'),
    ("--mono", 'ui-monospace, "SF Mono", SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace'),
]

DARK = [
    ("--paper", "#0f1814"),
    ("--paper-2", "#131e19"),
    ("--ink", "#e7ece6"),
    ("--muted", "#9daba2"),
    ("--edge", "#3a4a43"),
    ("--hair", "#2a3830"),
    ("--green", "#5fb08f"),
    ("--stop", "#ff8a80"),
    ("--code", "#1c2a23"),
]

_BLOCKS = {
    "light": r"(?<![\w\]\)])\s:root\s*\{([^}]*)\}",
    "dark, the machine's choice": r':root:not\(\[data-theme="light"\]\)\s*\{([^}]*)\}',
    "dark, the reader's choice": r':root\[data-theme="dark"\]\s*\{([^}]*)\}',
}


def _declarations(body: str):
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    return [(name.strip(), value.strip()) for name, value in
            (part.split(":", 1) for part in body.split(";") if part.strip())]


def _css() -> str:
    return "\n" + CSS.read_text()


def test_each_root_block_begins_with_the_sites_palette_verbatim():
    css = _css()
    for which, pattern in _BLOCKS.items():
        found = re.findall(pattern, css)
        assert len(found) == 1, f"the {which} block, once"
        palette = LIGHT if which == "light" else DARK
        assert _declarations(found[0])[:len(palette)] == palette, f"the {which} block does not begin with the site's palette"


def test_no_colour_in_the_stylesheet_but_the_palettes_and_white():
    css = _css()
    rest = css
    for which, pattern in _BLOCKS.items():
        body = re.search(pattern, css).group(1)
        palette = LIGHT if which == "light" else DARK
        kept = _declarations(body)[len(palette):]
        rest = rest.replace(body, "\n".join(f"{name}: {value};" for name, value in kept), 1)
    others = sorted(set(re.findall(r"#[0-9A-Fa-f]{3,8}\b", rest)) - {"#FFFFFF"})
    assert not others, f"a hex colour outside the site's palette and #FFFFFF: {others}"
    assert not re.search(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(", rest), "a colour that is not a token"


def test_every_tiles_figure_is_kept_whole_in_the_sites_wider_face():
    """Seen on the page in the site's face (2026-10-18): "2.00" in the attempts tile broke after "2.0" beside its
    picture at a desktop width. The share tile's rule holds for every tile: the figure is kept on one line, and
    where the tile is too narrow for it and its picture side by side, the picture goes beneath."""
    css = re.sub(r"/\*.*?\*/", "", CSS.read_text(), flags=re.S)
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)

    def said(selector):
        return " ".join(body for sel, body in rules if sel.strip() == selector)

    assert "white-space: nowrap" in said(".figure"), "a tile's figure can break inside its number"
    assert "overflow-wrap: anywhere" not in said(".figure"), "a tile's figure can break inside its number"
    assert "flex-wrap: wrap" in said(".tile-body"), "a kept-whole figure would push its picture out"


def test_a_big_waiting_figure_reads_in_the_waiting_ink_and_strong_text_on_dark_is_paper():
    """Seen on the page (the night round's looks, 2026-10-18): the light theme's big waiting figure was blaze on
    paper, hard to read, and white on the dark theme's green read at about 2.6:1. A figure in the waiting state
    takes `--waiting-ink`; chips and bars keep `--waiting`. On dark, strong text is the dark paper."""
    css = _css()
    bare = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", bare)
    waiting_text = " ".join(body for sel, body in rules if sel.strip() == ".tone-text-waiting")
    assert "color: var(--waiting-ink)" in waiting_text, waiting_text
    for which, pattern in _BLOCKS.items():
        declared = dict(_declarations(re.search(pattern, css).group(1)))
        assert declared["--on-strong"] == ("#FFFFFF" if which == "light" else "var(--paper)"), (which, declared)


def test_normal_text_uses_the_readable_palette_on_cards_chips_and_tinted_rows():
    css = _css()
    for which, pattern in _BLOCKS.items():
        tokens = dict(_declarations(re.search(pattern, css).group(1)))
        assert tokens["--ink-3"] == "var(--muted)", which
        if which == "light":
            assert tokens["--waiting-ink"] == "color-mix(in srgb, var(--blaze) 40%, var(--ink))"
    for selector, ink in [(".waiting-count", "--on-blaze"), (".mini-step.is-asked .mini-label", "--waiting-ink")]:
        body = re.search(re.escape(selector) + r"\s*\{([^}]+)\}", css).group(1)
        assert dict(_declarations(body))["color"] == f"var({ink})"
