"""The homepage explains delegation even without motion, and plays on first sight."""
from pathlib import Path
import re
import shutil
import subprocess

import pytest


SITE = Path(__file__).resolve().parents[1] / "site"


def test_homepage_ships_the_route_with_the_original_actions():
    page = (SITE / "index.html").read_text()
    opening = page.split('<section class="band" id="split">')[0]
    assert 'href="hero.css"' in opening
    assert 'src="hero.js"' in page
    assert "drafts/" not in page
    assert "Keep your best model in charge." in " ".join(re.sub(r"<[^>]+>", " ", opening).split())
    for target in ("install", "how", "why"):
        assert f'href="#{target}"' in opening
        assert page.count(f'id="{target}"') == 1
    assert 'role="img" aria-label="The Controller plans the task.' in opening
    for label in ("Controller", "Delegate", "Review"):
        assert f">{label}<span>" in opening
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    assert "prefers-reduced-motion" in (SITE / "hero.css").read_text()


def test_hero_playback():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    result = subprocess.run(
        [node, str(Path(__file__).parent / "support" / "homepage_hero.cjs"), str(SITE / "hero.js")],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
