"""Track A2 of the overnight of 2026-10-02 (brief-P's night 2): Routemark's words on Linux.

Nothing new is built. What Linux means at 0.1.0 (SAFE-3, the founder): open projects work, a
sandboxed project is refused with SAFE-3's sentence, and there is no launcher, because the launcher
is a launchd agent and launchd is macOS's. This file pins the sentences that say so, each true on
both systems (one sentence for both, not a branch on the platform):

* `routemark launcher install` on a machine without launchd: its one existing Problem says there is
  no launcher for Linux yet, and that `delegate` starts each delegate from its own process.
* `delegate --wait-up-to` with no launcher: its one existing Problem no longer tells a Linux user to
  install a launcher that does not exist; installing one is said to be macOS's.
* The setup, OpenCode, Codex and fix skills, and the README's install line and limits bullet.

Measured in a python:3.13-slim container (Debian, arm64) on 2026-10-02 with OpenCode 1.18.34 from
its own installer: the installer wrote its PATH line into ~/.bashrc alone, and a login shell that is
not interactive (`bash -lc`) did not find `opencode` until the line was in ~/.profile too.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from routemark import cli, launcher, skills
from routemark.errors import Problem
from test_launcher import project_here, short  # noqa: F401  (fixtures)
from test_pw_w_wait import _delegate_args

SHIPPED = skills.packaged_dir()
README = Path(__file__).resolve().parents[1] / "README.md"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _skill(name: str) -> str:
    return _flat((SHIPPED / name / "SKILL.md").read_text())


def _section(name: str, heading: str) -> str:
    """One `## ` section of a shipped skill, from its heading to the next `## ` heading, flattened."""
    text = (SHIPPED / name / "SKILL.md").read_text()
    start = text.index(f"## {heading}\n")
    end = text.find("\n## ", start + 1)
    return _flat(text[start:end if end != -1 else len(text)])


# --- 1. `routemark launcher install` where there is no launchd -----------------------------------


@pytest.mark.parametrize("no_launchd", ["linux", "a mac with no launchctl on the PATH"])
def test_launcher_install_without_launchd_says_there_is_none_for_linux_and_how_delegate_runs(
        no_launchd, monkeypatch, tmp_path):
    if no_launchd == "linux":
        monkeypatch.setattr(sys, "platform", "linux")
    else:
        monkeypatch.setattr(sys, "platform", "darwin")
        monkeypatch.setattr(shutil, "which", lambda *_, **__: None)
    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    asked = []
    with pytest.raises(Problem) as raised:
        launcher.install(answer=lambda question: asked.append(question), say=lambda *_: None)
    said = _flat(raised.value.message)
    after = _flat(raised.value.next_action)
    assert "this machine has none (on Linux there is no launcher yet)" in said, said
    assert "Nothing was installed." in said, said
    assert "`routemark delegate` starts each delegate itself, from its own process" in after, after
    assert asked == [], "it asked a question it cannot act on"
    assert not (tmp_path / "h").exists(), "something was made under the home"


# --- 2. `delegate --wait-up-to` with no launcher ---------------------------------------------------


def test_wait_up_to_without_a_launcher_says_installing_one_is_macos_s(short, project_here, capsys):
    code = cli.main(_delegate_args(short, project_here, "--wait-up-to", "9m"))
    seen = capsys.readouterr()
    said = _flat(seen.err + seen.out)
    assert code == 2, said
    assert ("On macOS the user can instead install the launcher in their own terminal (it asks them "
            "first): `routemark launcher install`; there is no launcher for Linux yet.") in said, said
    assert "Or the user installs the launcher" not in said, said


# --- 3. the skills -------------------------------------------------------------------------------


def test_the_opencode_skill_gives_a_linux_user_the_install_paths_they_have():
    text = _section("routemark-opencode", "Install")
    assert "The first two work on macOS and Linux alike" in text, text
    assert "`brew install sst/tap/opencode` on a Mac with Homebrew already set up." in text, text


def test_the_opencode_skill_repairs_the_path_for_bash_as_measured_on_linux():
    text = _section("routemark-opencode", "Install")
    # the measured zsh paragraph is kept as it was
    assert "Both, because a login shell that is not interactive reads `~/.zprofile` and not `~/.zshrc`." \
        in text, text
    # the bash case, measured on Linux
    # the final pass, item 5: the installer's whole list, and bash's own login order
    assert ("adds its line to the first file of its own list that exists, and to that one alone: "
            "`~/.bashrc`, `~/.bash_profile`, `~/.profile`, then two files under "
            "`$XDG_CONFIG_HOME/bash/`") in text, text
    assert ("A login shell that is not interactive reads the first of `~/.bash_profile`, "
            "`~/.bash_login` and `~/.profile` that exists, and not `~/.bashrc`.") in text, text
    # the measured paragraph moved to the OpenCode report with the night-2 rewrite (ROU-174), a pointer left
    report = _flat((SHIPPED / "routemark-opencode" / "REPORT.md").read_text())
    assert ("Measured on a fresh Debian account on 2026-10-02 (OpenCode 1.18.34): the line went into "
            "`~/.bashrc` alone; `bash -ilc 'command -v opencode'` found it and `bash -lc` did not.") \
        in report, report
    assert "and not `~/.bashrc`. Measured: REPORT.md," in text, text
    assert """printf '\\nexport PATH="$HOME/.opencode/bin:$PATH"\\n' >> ~/.profile""" in text, text


def test_the_opencode_skill_says_its_files_are_in_the_same_places_on_both():
    text = _section("routemark-opencode", "Install")
    assert ("OpenCode keeps its files in the same places on macOS and Linux: its settings under "
            "`~/.config/opencode`, and its data under `~/.local/share/opencode`") in text, text


def test_the_setup_skill_says_the_launcher_is_macos_s_alone():
    text = _section("routemark-setup", "Routemark's launcher: offered, asked, and installed by the user")
    assert text.startswith("## Routemark's launcher: offered, asked, and installed by the user The "
                           "launcher is macOS's alone: it runs under launchd, which Linux does not "
                           "have."), text
    assert ("On Linux there is no launcher yet: `routemark launcher install` says so and installs "
            "nothing, and `routemark delegate` starts each run from its own process, as it does "
            "without one.") in text, text


def test_the_codex_skill_s_launcher_section_says_none_of_it_applies_on_linux():
    text = _section("routemark-codex", "A sandboxed project, and Routemark's launcher")
    assert ("This section is macOS's: on Linux a sandboxed project is refused and there is no "
            "launcher, so none of it applies there, and `routemark delegate` starts each run from "
            "its own process.") in text, text


def test_the_fix_skill_s_sandbox_section_says_it_is_macos_s_sandbox():
    text = _section("routemark-fix", "On a sandboxed project: how a refusal by the sandbox looks")
    assert ("A sandboxed project exists on macOS only today (on Linux one is refused before "
            "anything starts), so this section is about macOS's sandbox.") in text, text


# --- 4. the README -------------------------------------------------------------------------------


def test_the_readme_install_line_is_true_on_macos_and_linux():
    text = _flat(README.read_text())
    assert "You need macOS, Linux or Windows with WSL2, git, uv (or pipx), and Claude Code or Codex." in text, text
    assert "on a Mac, the stock `/usr/bin/python3` is 3.9" in text, text


def test_the_readme_limits_say_open_projects_on_all_three_and_sandboxed_on_macos():
    """The founder's line of 2026-10-06, after Walk 4 (Windows through WSL2)."""
    text = _flat(README.read_text())
    assert "- **Open projects: macOS, Linux, and Windows through WSL2.**" in text, text
    assert "a Controller inside WSL2 (Claude Code, the Claude desktop app's WSL setting, Codex's command line) is measured" in text, text
    assert "**Sandboxed projects: macOS today.**" in text, text
    assert "Windows: not supported" not in text, text
    assert "Linux is next" not in text, text
