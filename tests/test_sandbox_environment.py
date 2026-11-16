"""The launch environment a sandbox gives: an adapter's None removes a variable (the Pi round)."""

from __future__ import annotations

from pathlib import Path

from routemark import sandbox


def test_an_adapters_none_removes_the_variable_from_the_launch_environment(tmp_path):
    """The contract (harnesses/__init__.py): a None in "environment" REMOVES that name. Pi's own
    `PI_CODING_AGENT_DIR`, left in, points a sandboxed Pi at the user's real directory, which the fence
    refuses (Codex's review of the Pi round, 2026-10-18, finding 2)."""
    fence = sandbox.Sandbox(profile=tmp_path / "p.sb", write_root=tmp_path, home=tmp_path / "home",
                            tmp=tmp_path / "tmp", adds={"PI_CODING_AGENT_DIR": None, "OPENCODE_CONFIG_DIR": "/x"})
    inherited = {"PI_CODING_AGENT_DIR": str(Path.home() / "elsewhere"), "PATH": "/usr/bin", "GIT_DIR": "/g"}
    environment = fence.environment(inherited)
    assert "PI_CODING_AGENT_DIR" not in environment and "GIT_DIR" not in environment
    assert environment["OPENCODE_CONFIG_DIR"] == "/x" and environment["PATH"] == "/usr/bin"
    assert environment["HOME"] == str(tmp_path / "home")
