"""The five shareable pages point to the same version of the website card."""
from pathlib import Path
import re

import pytest


SITE = Path(__file__).resolve().parents[1] / "site"


@pytest.mark.parametrize("page", ["index", "docs", "measured", "team", "eight-tasks"])
def test_website_social_preview(page):
    head = (SITE / f"{page}.html").read_text().split("</head>")[0]
    images = re.findall(r'<meta property="og:image" content="([^"]+)"', head)
    assert images == ["https://routemark.ai/routemark-card.jpg?v=3"]
    assert (SITE / "routemark-card.jpg").is_file()
    assert '<meta property="og:image:width" content="1200">' in head
    assert '<meta property="og:image:height" content="630">' in head
    assert '<meta name="twitter:card" content="summary_large_image">' in head
