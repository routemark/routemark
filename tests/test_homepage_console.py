"""The homepage uses the labelled sample captures, with a usable default before JavaScript."""
from pathlib import Path
import struct


SITE = Path(__file__).resolve().parents[1] / "site"


def test_console_previews_ship_both_sizes_in_each_theme():
    for view in ("runs", "overview"):
        for theme in ("dark", "light"):
            for device, size in (("desktop", (2560, 1840)), ("phone", (960, 1920))):
                image = SITE / f"console-{view}-{theme}-{device}.png"
                with image.open("rb") as capture:
                    header = capture.read(24)
                assert header.startswith(b"\x89PNG\r\n\x1a\n"), image
                assert struct.unpack(">II", header[16:24]) == size, image


def test_console_defaults_to_dark_runs_and_identifies_the_sample():
    page = (SITE / "index.html").read_text()
    figure = page.split('<figure class="console-capture">')[1].split("</figure>")[0]
    assert "Sample data" in figure
    assert "Sample activity · One Mac’s November 2026 results" in figure
    assert "59,610 fresh tokens per merge for delegation alone" in figure
    assert "7,182,558 tokens across all 20 merges" in figure
    assert 'name="console-view" value="runs" checked' in figure
    assert 'name="console-theme" value="dark" checked' in figure
    assert 'srcset="console-runs-dark-phone.png"' in figure
    assert 'src="console-runs-dark-desktop.png"' in figure
    for view in ("runs", "overview"):
        for theme in ("dark", "light"):
            assert f'href="console-{view}-{theme}-desktop.png"' in figure
