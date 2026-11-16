"""Shared fixtures for the charter tests.

These tests belong to the founder. They drive Routemark the way a user does,
through its command line, against temporary directories and a fake harness. The
command line's shape is not theirs to pin: it lives in
tests/support/routemark_driver.py, which is not locked.
They never touch the real state home, a real harness or a provider.
"""

from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # routemark_driver: the command line's shape, unlocked
FAKE_HARNESS = REPO / "tests" / "fakes" / "bin" / "opencode"


def package_dir() -> Path:
    """Where the `routemark` package lives. Fails plainly while it does not exist."""
    import importlib.util

    spec = importlib.util.find_spec("routemark")
    if spec is None or spec.origin is None:
        pytest.fail("the `routemark` package cannot be imported yet (INST-1)", pytrace=False)
    return Path(spec.origin).resolve().parent


def source_files() -> list[Path]:
    return sorted(package_dir().rglob("*.py"))


def parsed_sources() -> list[tuple[Path, ast.Module]]:
    return [(p, ast.parse(p.read_text(), filename=str(p))) for p in source_files()]


def requirement_kinds() -> dict[str, str]:
    """Requirement ID -> kind, read from docs/requirements.md."""
    kinds = {}
    for line in (REPO / "docs" / "requirements.md").read_text().splitlines():
        m = re.match(r"\|\s*([A-Z]+-\d+)\s*\|.*\|\s*(Guarantee|Advice|Capability|Constraint)\s*\|", line)
        if m:
            kinds[m.group(1)] = m.group(2)
    assert kinds, "could not read any requirement from docs/requirements.md"
    return kinds


class Machine:
    """A pretend machine: its own HOME, state home, PATH and one project."""

    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.user_home = tmp / "user"
        self.state = tmp / "state"
        self.bin = tmp / "bin"
        self.user_home.mkdir()
        self.bin.mkdir()

    def env(self) -> dict[str, str]:
        return {
            "HOME": str(self.user_home),
            "ROUTEMARK_HOME": str(self.state),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            **({"TMPDIR": os.environ["TMPDIR"]} if "TMPDIR" in os.environ else {}),
        }

    def install_fake_harness(self, version: str = "999.0.0", fail: str = "") -> None:
        shutil.copy2(FAKE_HARNESS, self.bin / "opencode")
        (self.bin / "fake.conf").write_text(f"version={version}\nfail={fail}\n")

    def harness_log(self) -> str:
        log = self.bin / "harness.log"
        return log.read_text() if log.exists() else ""

    def new_repo(self, name: str = "project") -> Path:
        repo = self.tmp / name
        repo.mkdir()
        (repo / "README.md").write_text("A project.\n")
        for cmd in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
            subprocess.run(["git", *cmd], cwd=repo, env=self.env(), check=True, capture_output=True)
        return repo


@pytest.fixture
def machine(tmp_path: Path) -> Machine:
    package_dir()  # fail early and plainly on the empty tree
    return Machine(tmp_path)


# Words that would be an opinion about a vendor, a model family or a country.
OPINIONS = (
    "anthropic", "openai", "google", "gemini", "gpt", "qwen", "deepseek", "kimi", "moonshot",
    "glm", "zhipu", "minimax", "mistral", "llama", "alibaba", "china", "chinese", "country",
)
