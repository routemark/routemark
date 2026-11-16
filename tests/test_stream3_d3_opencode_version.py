"""Which OpenCode has `--thinking` is said in its skill, beside its command line (stream 3, track D, item 3).

The row of 2026-09-24: Routemark always passes `--thinking`, and nothing said which OpenCode has it or
what an older one does. The founder's words, 2026-10-09, with the version he agreed that day (1.1.50:
the `thinking` option is in OpenCode's `run.ts` at v1.1.50 and not at v1.1.49).

Said, never checked: Routemark compares no versions (DISC-4), so nothing in the code changes.
"""

from __future__ import annotations

from routemark import skills
from routemark.harnesses import opencode

SKILL = skills.packaged_dir() / "routemark-opencode" / "SKILL.md"

SAID = ("Routemark always passes `--thinking`, which OpenCode has had since 1.1.50. On an older OpenCode "
        "every run ends at once with OpenCode's own error, which Routemark quotes; the answer is to update "
        "OpenCode.")


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_the_opencode_skill_says_which_opencode_has_thinking_and_what_an_older_one_does():
    assert SAID in _flat(SKILL.read_text())


def test_it_is_said_beside_the_command_line_routemark_runs():
    """In "Launch without interaction", after the command line and what its two flags do, and before
    what happens without `--auto`."""
    launch = SKILL.read_text().split("## Launch without interaction", 1)[1].split("\n## ", 1)[0]
    assert "<executable> run --model <provider>/<model> --format json --thinking\n```" in launch
    after_the_command = launch.split("--format json --thinking\n```", 1)[1]
    assert SAID in _flat(after_the_command.split("Without `--auto`", 1)[0])


def test_it_is_said_once_and_with_the_version_he_agreed():
    shipped = {str(path.relative_to(skills.packaged_dir())): _flat(path.read_text())
               for path in skills.packaged_dir().rglob("*.md")}
    said_in = [name for name, text in shipped.items() if "which OpenCode has had since" in text]
    assert said_in == ["routemark-opencode/SKILL.md"], said_in
    assert shipped["routemark-opencode/SKILL.md"].count("which OpenCode has had since") == 1
    assert not [name for name, text in shipped.items() if "1.2.15" in text], "the figure that was wrong"


def test_the_premise_holds_routemark_always_passes_thinking():
    for session in (None, "ses_abc123"):
        argv, _ = opencode.command("/somewhere/opencode", "the task", "a-provider", "a-model", session)
        assert argv[-1] == "--thinking", argv
