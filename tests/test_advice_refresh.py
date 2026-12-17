"""The starting advice's refresh (DECIDE-2 as reworded on 2026-12-09, DECIDE-6; ROU-221).

The founder's decisions, in his words: the advice's own evidence, "I agree with A", A being "your two Macs'
records, said with their counts", and "an option where use can ask to explore new models in the market and where
they stand on a various benchmarks and what the recommendation is - this is not on routemark controller can do it
and come back with recommendation"; where the sentence that sends a Controller to that look-up goes, "A: setup
skill"; the public benchmark evidence, "A: drop score tables", A being "drop the model score tables and keep the
stack findings, each with its date".
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SHIPPED = REPO / "src" / "routemark" / "shipped"
ADVICE = SHIPPED / "routemark" / "RECOMMENDATIONS.md"
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"
SETUP = SHIPPED / "routemark-setup" / "SKILL.md"
BUILD = REPO / "scripts" / "build_and_verify_package.py"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(text: str, heading: str) -> str:
    """The text under `heading` up to the next heading of the same or a higher level."""
    assert heading in text, f"no section {heading!r}"
    level = heading.split(" ", 1)[0]
    after = text.split(heading, 1)[1]
    ends = [after.find("\n" + "#" * n + " ") for n in range(1, len(level) + 1)]
    ends = [e for e in ends if e != -1]
    return after[: min(ends)] if ends else after


def _advice() -> str:
    return ADVICE.read_text()


def _findings(section: str) -> list[str]:
    """Each bullet of a section, as one flat line."""
    found, current = [], None
    for line in section.split("\n"):
        if line.startswith("- "):
            if current is not None:
                found.append(_flat(current))
            current = line
        elif current is not None and line.startswith("  "):
            current += " " + line
        elif current is not None:
            found.append(_flat(current))
            current = None
    if current is not None:
        found.append(_flat(current))
    return found


# --- the two score tables are gone -----------------------------------------------------------------------------

DROPPED_ROWS = ("Kimi K3", "Qwen3.8-Flash-Next", "GLM-5.3", "GLM-5.3-Flash", "DeepSeek V4.1 Flash",
                "DeepSeek-V4-Pro-Max", "MiniMax M3", "Kimi K2.6")


def test_no_row_of_either_dropped_score_table_is_in_the_advice():
    lines = _advice().split("\n")
    for model in DROPPED_ROWS:
        assert not [line for line in lines if re.match(rf"\|\s*{re.escape(model)}\s*\|", line)], model
    for line in lines:
        assert not re.search(r"#\d+ of 127|top \d+ of 127", line), line
        assert not re.search(r"\d+(\.\d+)?% SWE-bench (Verified|Pro)", line), line
    assert "### Front end" not in _advice()
    assert "### Python" not in _advice()


def test_the_dropped_tables_sources_have_left_the_sources():
    sources = _section(_advice(), "## Sources")
    for gone in ("LMArena", "arena.ai/leaderboard", "SWE-bench Verified", "SWE-bench Pro", "morphllm.com",
                 "benlm.ai"):
        assert gone not in sources, gone


# --- the record ------------------------------------------------------------------------------------------------

RECORD = "## Routemark's own record"


def test_the_record_section_says_its_day_its_release_whose_it_is_and_what_it_cannot_show():
    section = _section(_advice(), RECORD)
    assert re.search(r"^Record read on \d{4}-\d{2}-\d{2} for release [0-9A-Za-z][0-9A-Za-z.+!-]*\.$", section,
                     re.M), section
    said = _flat(section)
    for words in ("the record of real delegated work on the machines Routemark's maintainer uses, two Macs today",
                  "It holds the projects the maintainer works on and the models the maintainer chose",
                  "no row is compared with another",
                  # His "A: add the sentence" of 2026-12-10: his own session showed five of the eleven rows,
                  # picked by their counts, and left out the row with the most tasks.
                  "and the rows are in alphabetical order, never best first. When you show it to a user, show every "
                  "row in this order or none: do not pick rows by their counts. A model that is not in the table",
                  "A model that is not in the table was tried on fewer than three tasks or not at all: its absence "
                  "says nothing about it.",
                  "The counts are tasks and merged as `routemark report` counts them: a task is one piece of "
                  "delegated work that was merged or abandoned and stayed on one harness, provider and model "
                  "throughout; merged is how many of those merged.",
                  "Work still in flight is not counted, and neither is abandoned work the report sets aside: stopped "
                  "by a person, a question asked and not continued, or a run that never did work."):
        assert words in said, words
    assert "not tried, not found wanting" not in said
    assert "ttempt" not in section


def test_every_row_of_the_records_table_holds_two_counts():
    section = _section(_advice(), RECORD)
    rows = [line for line in section.split("\n") if line.startswith("| ")]
    assert rows[0] == "| Harness | Provider | Model | Tasks | Merged |"
    assert rows[1:], "the record's table has no row"
    for row in rows[1:]:
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        assert len(cells) == 5 and all(re.fullmatch(r"\d+", cell) for cell in cells[3:]), row
        assert "effort" not in row, row


def _record_models() -> list[str]:
    rows = [line for line in _section(_advice(), RECORD).split("\n") if line.startswith("| ")][1:]
    return [[cell.strip() for cell in row.strip().strip("|").split("|")][2] for row in rows]


# --- the kept findings -----------------------------------------------------------------------------------------


def test_each_kept_finding_carries_its_source_and_the_day_it_was_last_checked():
    text = _advice()
    findings = (_findings(_section(text, "## Fitness by kind of work"))
                + _findings(_section(text, "## Well-specified versus long-horizon")))
    assert len(findings) >= 7, findings
    for finding in findings:
        assert "Source:" in finding and "last checked 2026-12-17" in finding, finding


def test_the_flutter_finding_says_what_was_measured_and_what_it_leaves_out():
    """Until 0.1.6 the advice said the Flutter team's benchmark held no result. Its first run is dated 2026-12-10."""
    finding = [f for f in _findings(_section(_advice(), "### Swift (iOS) and Flutter/Dart")) if "Flutter Bench" in f][0]
    for words in ("14 tasks, each run five times by 22 pairings of a coding tool and a model",
                  "No pairing passed more than 9 of the 14 even once in its five tries, and none passed every try on "
                  "more than 6.",
                  "It covers Google's, Anthropic's and OpenAI's own tools and models only.",
                  "Source: flutter.dev/flutterbench/insights (run published 2026-12-10)"):
        assert words in finding, words
    unknown = _flat(_section(_advice(), "## What is not known"))
    assert "The Flutter team's benchmark says nothing about any other maker's model or tool" in unknown
    assert "holds no result" not in _flat(_section(_advice(), "### Swift (iOS) and Flutter/Dart"))
    assert "has none yet" not in unknown


def test_no_kept_finding_names_a_model():
    text = _advice()
    findings = (_findings(_section(text, "## Fitness by kind of work"))
                + _findings(_section(text, "## Well-specified versus long-horizon")))
    models = _record_models()
    assert models, "the record's table has no model"
    # Each dropped row's name, the maker or family word each starts with, and each model of the record's table.
    names = set(DROPPED_ROWS) | {"Kimi", "Qwen", "GLM", "DeepSeek", "MiniMax"} | set(models)
    assert all(any(row.startswith(word) for word in ("Kimi", "Qwen", "GLM", "DeepSeek", "MiniMax"))
               for row in DROPPED_ROWS)
    for finding in findings:
        for name in names:
            assert not re.search(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", finding, re.I), (name, finding)


def test_the_terminal_bench_finding_keeps_the_point_and_no_figure():
    finding = [f for f in _findings(_section(_advice(), "## Well-specified versus long-horizon"))
               if "Terminal-Bench 4.0" in f][0]
    assert "not comparable" in finding
    assert "80s-90s" not in finding and "30s-40s" not in finding


def test_no_kept_finding_names_a_lower_cost_java_score_without_a_source():
    java = _flat(_section(_advice(), "### Java"))
    assert "roughly 60%" not in java
    assert "even the strongest agents tested achieved under 10% behavioral success" in java
    assert "not a figure for Java" in java


# --- the look-up is the Controller's ---------------------------------------------------------------------------


def test_the_advice_says_where_a_model_stands_today_is_the_controllers_to_look_up():
    section = _flat(_section(_advice(), "## Where a model stands today"))
    assert "Controller's to look up at the user's word" in section
    assert "section 2b of `REFERENCE.md`" in section


def test_the_core_skill_says_what_a_controller_asked_which_model_does():
    """The founder's "A: core skill" and "Yes, apply it" of 2026-12-09. His own session on the round's skills, asked
    in plain words which model to use, loaded the core skill alone, named no advice and offered no look-up: the
    setup skill's sentence is read before a delegation, and the question comes before one. The sentence is in
    step 1, after the words for a project with no pick, and the file it names ships beside the core."""
    core = (SHIPPED / "routemark" / "SKILL.md").read_text()
    step_one = _flat(core.split("## The loop", 1)[1].split("\n2. ", 1)[0])
    assert ("No such line or a refused launch: ask which, wait, pass all three flags. "
            "Asked which model, or what is new: say the record, what `RECOMMENDATIONS.md` holds and its date, and "
            "offer the look-up (routemark-setup's \"Before a delegation\"); name none without evidence. "
            "Before you decide, read the skill of the organisation") in step_one, step_one
    assert ADVICE.parent == (SHIPPED / "routemark") and ADVICE.is_file()
    assert "## Before a delegation" in SETUP.read_text()


def test_the_setup_skill_sends_the_controller_to_the_look_up_inside_before_a_delegation():
    section = _flat(_section(SETUP.read_text(), "## Before a delegation: what the task needs, what the machine has"))
    assert "Which model is the user's to choose" in section
    assert "`routemark discover --project`" in section
    assert "`RECOMMENDATIONS.md` beside the `routemark` skill" in section
    assert "section 2b of the `routemark` skill's `REFERENCE.md`" in section
    assert "never start it unasked" in section


def test_references_example_carries_no_fixed_date():
    decide = _flat(_section(REFERENCE.read_text(), "## 2. Decide whether to delegate at all"))
    example = decide.split("there is one Swift task on record", 1)[1][:200]
    assert not re.search(r"\d{4}-\d{2}-\d{2}", example), example


def test_the_advice_names_no_person_and_no_path_of_anyone():
    text = _advice()
    assert "Routemark's maintainer" in _flat(_section(text, RECORD))
    assert not re.search(r"/Users/|/home/|@[A-Za-z0-9-]+\.[a-z]", text)
    assert not re.search(r"\b[A-Z][a-z]+'s (Macs?|projects?|machines?)\b", text.replace("Routemark's", ""))


# --- the build's check -----------------------------------------------------------------------------------------


def _build():
    spec = importlib.util.spec_from_file_location("build_and_verify_package", BUILD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_builds_check_passes_when_the_record_names_the_release_being_built():
    said = _build().advice_record_out_of_date("Intro\n\nRecord read on 2026-12-09 for release 0.1.4.\n",
                                              "0.1.4", "2026-12-10")
    assert said is None


def test_the_builds_check_fails_naming_the_command_that_refreshes_the_record():
    said = _build().advice_record_out_of_date("Record read on 2026-12-09 for release 0.1.3.\n", "0.1.4", "2026-12-10")
    assert said is not None
    assert "0.1.3" in said and "0.1.4" in said
    assert said == (
        "RECOMMENDATIONS.md's record is not this release's: its record was read for release 0.1.3, and the release "
        "being built is 0.1.4. Refresh it. On each machine the maintainer uses, run "
        '`routemark report --json > "$REPORT"`, where REPORT is a path outside this repository for that machine\'s '
        "document (it holds project paths and is never committed). Then, here, run "
        '`.venv/bin/python scripts/advice_record.py --day 2026-12-10 --release 0.1.4 "$FIRST_REPORT" '
        '"$SECOND_REPORT"`, where FIRST_REPORT and SECOND_REPORT are the paths of those documents, and paste what it '
        "prints over the record block of src/routemark/shipped/routemark/RECOMMENDATIONS.md, from its \"Record read "
        "on\" line to its \"Not in the table\" line."), said
    assert "tools/" not in said


def test_the_builds_two_printed_commands_parse_as_shell():
    said = _build().advice_record_out_of_date("Record read on 2026-12-09 for release 0.1.3.\n", "0.1.4", "2026-12-10")
    commands = re.findall(r"`([^`]+)`", said)
    assert len(commands) == 2, commands
    for command in commands:
        done = subprocess.run(["sh", "-n", "-c", command], capture_output=True, text=True)
        assert done.returncode == 0, (command, done.stderr)


def test_the_builds_check_fails_where_there_is_no_record_line():
    said = _build().advice_record_out_of_date("no record here\n", "0.1.4", "2026-12-10")
    assert said is not None and "--release 0.1.4" in said


def test_the_builds_check_is_called_from_main():
    source = BUILD.read_text()
    main = source.split("def main(", 1)[1]
    assert "check_the_advice_record_is_this_releases(checks)" in main
