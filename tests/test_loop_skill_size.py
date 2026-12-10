"""F3, the founder's decision 5 (docs/trials-macbook-0-1-0b6-triage.md), widened 2026-09-25.

The loop skill is read whole by a Controller before its first delegation and paid
for again from cache on every turn after. It was 73 KB, about 18,000 tokens, and
too large for Claude Code's Read tool in one piece. It is now a short core; the
detail sits beside it in REFERENCE.md, out of the Controller's path.

These pin the core's shape and the few sentences the round decided it must carry.
"""
from __future__ import annotations

import re

from routemark import skills

LOOP = skills.packaged_dir() / "routemark"
CORE = LOOP / "SKILL.md"
REFERENCE = LOOP / "REFERENCE.md"

OLD_HEADLINE = "approximate premium tokens saved"
NEW_HEADLINE = "Tokens moved to the delegate's plan: N"
GONE_BRACKET = "you estimated doing it yourself at"
# Decision 2 (F31) of the 0.1.0b6 triage, his "C now, A when he schedules it" of 2026-09-25, reworded at his yes of
# 2026-10-23 (docs/reviews/controller-pattern-2026-10-23/WORDS.md, row 4): the chain is carried on, before a move and
# after one (a continuation starts from the moved tip and its own merge can accept the check); his 4 B sentence after it
# stays word for word (tests/test_b25_a_skills.py).
F31 = ("A new instruction that contradicts a hidden check already on the chain still carries it on: hidden checks are "
       "only ever added to.")
OLD_F31 = "If the new instruction contradicts a hidden check already on the chain, start a new task instead"
# The founder's sentence of 2026-10-09 (DECIDE-3; the parked row of 2026-09-24, "Kinds are compared by
# exact free text"): the track record compares kinds by their exact words, so "python tests" and
# "Python tests" are two rows, each too few to compare.
SAME_KIND = "Give the same `--kind` words again for the same kind of work: the report lists the ones on record."


def _flat(text: str) -> str:
    return " ".join(text.split())


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", _flat(text))


def test_the_core_is_at_most_a_hundred_and_four_lines():
    """The cap was 100 lines. The founder's decision 1 (A) of 2026-10-09: his sentence on giving the
    same `--kind` words again (SAME_KIND) needs a 101st line wherever it goes, so "the cap moves from
    100 lines to 101 and nothing is cut". His "11 (b)" of 2026-10-13 (round 0.1.0b33's wording sheet,
    items 11 and 13): the cap rises to 103 lines, for EVERY_BLOCKING_FINDING and PORTS. His "A" of
    2026-10-14 (`docs/reviews/quiet-wait-2026-10-14/FINDING.md`): the cap rises to 104 lines, for the
    sentence that has a Controller ask once whether it may stay quiet while a delegate runs; the waiting
    paragraph is wrapped again around it and no other word changes. The skills audit of 2026-10-15
    (`docs/reviews/skills-audit-2026-10-15/WORDS.md`, his yes to the P2 and P3 rows): six rows change the
    core (8, 14, 16, 22, 25, 26), about 600 characters in their tersest forms, and the core was already
    packed to its cap, so the cap rises to 112 lines; the rise is on that words sheet for his yes, and
    nothing is cut. The wake round (2026-10-16, his design answer 7, "Yes, 113"): one sentence pointing a
    Controller at its own skill's wake ("Where your Controller skill says your host can be woken, end
    your turn as it says instead of waiting.") needs a 113th line, every paragraph already wrapped to
    the full width; nothing is cut. The night-2 round's SHEET 5 (his A of 2026-10-18 evening, "115 lines
    and 10,250 characters, my sentence word for word"): the floors sentence (FLOOR) joins the merge
    paragraph, which needs two more lines for it; nothing is cut. The review round of 2026-10-19 took the
    core to 118 lines, and his answer of 2026-10-19: "bump the limits to 120 lines and 11,000 characters -
    those are characters not even words so I am not too worried about them"; nothing in the core changes. His A of
    2026-10-23 (controller-pattern WORDS, row 4) raised it to 121 for a reworded F31 sentence; Codex then showed its last
    clause false, and his yes the same night put the shorter sentence in and "cap back to 120". His yes of
    2026-12-08 (the words sheet of his seven items, row 7): 123 lines and 11,200 characters, nothing cut, for
    the effort level asked with the model and the measured line in the estimate section. His "Yes, apply it" of
    2026-12-09 (the advice round, after his own session on the round's skills was asked which model to use and
    named no advice): 125 lines, nothing cut, for the sentence in step 1 that says what a Controller asked which
    model does; the character cap stays at 11,200."""
    lines = CORE.read_text().splitlines()
    assert len(lines) <= 125, f"the loop skill is {len(lines)} lines"


# His "11 (b)" and item 13 of 2026-10-13: the two sentences a Controller never met in REFERENCE.md.
EVERY_BLOCKING_FINDING = "A fail names every blocking finding you found in that review, one `--blocking` each."
# The night-2 round's SHEET 5, his A of 2026-10-18 evening, word for word: a Controller that reads only the
# core is told a floor exists before it meets one's refusal. His J7 (A) of 2026-11-03 (the setup round,
# `docs/reviews/setup-round-2026-11-02/WORDS-JOIN.md` section 5): the floor can raise it to an image too.
FLOOR = ("A floor the organisation pinned can refuse a waiver or raise the delegate to sandboxed or to an image; "
         "Routemark says so, and it is the organisation's, not yours to lower.")
# His J1 (A) of 2026-11-03: the "read at most one other shipped skill" line points at the setup skill's
# readiness step before each delegation.
BEFORE_A_DELEGATION = ('routemark-setup when nothing suits, and its "Before a delegation" before each delegation; '
                       "routemark-fix after a failed run or no work;")

PORTS = ("Ports stay closed, loopback too: the lines that allow it open the Mac's own network address "
         "(measured 2026-09-29).")


def test_the_core_says_a_fail_names_every_blocking_finding_in_its_review_step():
    text = _flat(CORE.read_text())
    review = text[text.index("A fail is `routemark verdict"):text.index("Waiving a review")]
    assert EVERY_BLOCKING_FINDING in review, "the sentence is not in the review step"
    assert text.count(EVERY_BLOCKING_FINDING) == 1


def test_the_core_says_why_ports_stay_closed_straight_above_what_the_sandbox_gives():
    """The last sentence of the waiting and verdict section, straight above the heading whose first
    line is the sandbox: the only place it fits in the two lines the cap gained while the merge
    command keeps a line of its own (`test_r1008_d_skills`). Since the night-2 round's SHEET 5 (his A
    of 2026-10-18 evening) the floors sentence (FLOOR) sits between the waiver sentence and it."""
    text = _flat(CORE.read_text())
    assert text.count(PORTS) == 1
    assert (f"any other terminal you drive. {FLOOR} {PORTS} ## What the user can rely on, and the account "
            "at the end - The delegate works in a private copy made from a commit, fenced unless") in text


def test_no_line_of_the_core_is_longer_than_a_hundred_characters():
    """The body. The front matter's `description:` stays one line, as every shipped skill has it:
    a Controller finds a skill by that line, and a folded YAML value is a risk to its loader."""
    lines = CORE.read_text().splitlines()
    body_starts = lines.index("---", 1) + 1
    long = [(n, len(line)) for n, line in enumerate(lines, start=1)
            if n > body_starts and len(line) > 100]
    assert not long, f"lines over 100 characters: {long}"


def test_the_core_is_under_ten_thousand_characters():
    """Under 10,000 characters until the wake round. The founder's design answer 8 of 2026-10-16 ("Yes,
    10,100"): the pointer sentence his answer 7 covers takes the core from 9,994 to 10,096 characters, and
    the cap rises to 10,100 with it; nothing is cut. The night-2 round's SHEET 5 (his A of 2026-10-18
    evening): the floors sentence (156 characters, where the sheet had counted 146) takes the core to
    10,254 characters; his cap, the same evening: "10,300; nothing cut". The review round of 2026-10-19 took
    the core to 10,523 characters, and his answer of 2026-10-19: "bump the limits to 120 lines and 11,000
    characters - those are characters not even words so I am not too worried about them"; nothing in the
    core changes. His yes of 2026-12-08 (the words sheet of his seven items, row 7): 11,200, with 123 lines. The
    advice round's sentence (2026-12-09) takes the core to 11,192 characters and 125 lines; this cap is unchanged."""
    size = len(CORE.read_text())
    assert size < 11_200, f"the loop skill is {size} characters"



def test_the_core_says_a_floor_can_refuse_a_waiver_or_raise_the_delegate():
    """SHEET 5 (`docs/reviews/night-2-2026-10-18/SHEET.md`, item 3): the sentence sits after the in-person
    waiver sentence and before the ports sentence, in the merge paragraph."""
    text = _flat(CORE.read_text())
    assert FLOOR in text, "the floors sentence is not in the core"
    waiver = "any other terminal you drive."
    assert text.index(waiver) < text.index(FLOOR) < text.index(PORTS)


def test_the_core_points_at_the_setup_skills_readiness_step_before_each_delegation():
    """His J1 (A) of 2026-11-03: the clause sits in the "read at most one other shipped skill" line, the
    line's other clauses kept."""
    text = _flat(CORE.read_text())
    which = text[text.index("Read at most one other shipped skill, by when:"):text.index("## The loop")]
    assert BEFORE_A_DELEGATION in which, "the clause is not in the line that says which skill to read"
    assert text.count(BEFORE_A_DELEGATION) == 1


def test_the_core_keeps_its_front_matter():
    lines = CORE.read_text().splitlines()
    assert lines[0] == "---"
    closing = lines.index("---", 1)
    front = dict(line.split(":", 1) for line in lines[1:closing])
    assert front["name"].strip() == "routemark"
    assert "delegate" in front["description"]


def test_no_shipped_file_carries_the_old_headline():
    said = [str(path.relative_to(skills.packaged_dir())) for path in skills.packaged_dir().rglob("*.md")
            if OLD_HEADLINE in _flat(path.read_text()).lower()]
    assert not said, f"still says {OLD_HEADLINE!r}: {said}"


def test_no_shipped_file_quotes_the_estimate_beside_the_figure():
    """The founder, 2026-10-07 (6b A) and 2026-10-08 (2 A): the Controller's estimate is recorded and never
    shown, so no skill tells a Controller to read it out, and none says it is shown beside the figure."""
    for gone in (GONE_BRACKET, "shown later beside the delegate's figure", "shown beside the delegate's figure"):
        said = [str(path.relative_to(skills.packaged_dir())) for path in skills.packaged_dir().rglob("*.md")
                if gone in _flat(path.read_text())]
        assert not said, f"still says {gone!r}: {said}"


def test_the_core_gives_the_new_headline_and_says_it_is_not_a_saving():
    text = _flat(CORE.read_text())
    assert NEW_HEADLINE in text
    assert GONE_BRACKET not in text
    assert "not a saving" in text.lower()
    assert "both ways" in text.lower()


def test_the_core_says_the_estimate_is_recorded_and_never_shown():
    """Without "(MEAS-7)" since the founder's yes of 2026-10-19 (ROU-189): the requirements do not ship,
    so the id meant nothing on a stranger's machine."""
    text = _flat(CORE.read_text())
    assert "It is recorded and never shown" in text
    assert "MEAS-7" not in text


def test_the_core_names_no_requirement_id_that_routemark_never_prints():
    """The founder's yes of 2026-10-19 (ROU-190): the requirements do not ship with the package, so an id in
    a skill is a tag a stranger's Controller cannot read, and one stays only where a printed line of
    Routemark's shows the same id. No line Routemark prints shows these four; each sentence that carried
    one stands without it, its meaning unchanged."""
    text = CORE.read_text()
    for gone in ("JUDGE-2", "DELEG-7", "DELEG-9", "OBS-4"):
        assert gone not in text, f"the core still names {gone}"


def test_the_core_says_poll_only_in_the_sentence_that_forbids_it():
    said = [s for s in _sentences(CORE.read_text()) if "poll" in s.lower()]
    assert len(said) == 1, f"'poll' is in {len(said)} sentences: {said}"
    assert "never poll" in said[0].lower(), said[0]
    assert "re-reads" in said[0], "the reason is not given with the rule"


def test_the_controller_skills_carry_no_instruction_to_poll():
    for name in ("routemark-claude-code", "routemark-codex", "routemark-opencode"):
        text = _flat((skills.packaged_dir() / name / "SKILL.md").read_text()).lower()
        for gone in ("once a minute", "poll `progress` rarely", "look every few minutes"):
            assert gone not in text, f"{name} still says {gone!r}"


def test_the_core_carries_the_f31_sentence():
    assert F31 in _flat(CORE.read_text())
    assert OLD_F31 not in _flat(CORE.read_text())


def test_the_core_says_to_give_the_same_kind_words_again_where_it_gives_kind():
    """His sentence, to the letter, in step 4, straight after the sentence that gives `--kind`."""
    text = _flat(CORE.read_text())
    step_4 = text[text.index("4. Delegate (waiting: below)"):text.index("5. Review the judgement")]
    assert SAME_KIND in step_4, "the sentence is not in step 4"
    # The skills audit of 2026-10-15 (row 16, his yes): the condition the code applies (`delegate.run`: with
    # neither `--began` nor `--estimate`, no Controller session is looked for) said once, in place of "optional".
    assert (f"`--kind <label>` and `--estimate <tokens>` are optional; with neither `--began` nor `--estimate` no "
            f"Controller figure is read. {SAME_KIND} 5. Review") in text
    assert text.count(SAME_KIND) == 1


def test_the_core_carries_the_estimate():
    text = _flat(CORE.read_text())
    assert "--estimate" in text
    assert "cache writes" in text and "not cache reads" in text


def test_the_core_says_where_the_files_go():
    text = _flat(CORE.read_text())
    assert "$TMPDIR" in text
    assert "never under the user's home" in text


def test_the_core_names_the_reference_once_and_never_sends_the_controller_to_read_it():
    text = CORE.read_text()
    assert REFERENCE.is_file()
    assert text.count("REFERENCE.md") == 1
    # The one mention forbids the read (the three-arm test, 2026-09-25: a Controller told only
    # "the detail is in REFERENCE.md" read all of it); no other sentence sends the Controller there.
    assert "Do not read REFERENCE.md" in _flat(text)
    assert not re.search(r"read[^.]{0,40}REFERENCE\.md", _flat(text).replace("Do not read REFERENCE.md", ""),
                         re.IGNORECASE)


def test_the_core_names_the_two_in_person_commands_and_does_not_run_them():
    text = _flat(CORE.read_text())
    assert "AUTO-4" in text
    assert "--waive-review" in text and "--clear-credential" in text


def test_the_core_gives_the_verdict_on_the_merge_command():
    text = _flat(CORE.read_text())
    assert "routemark merge --run <run id> --verdict pass" in text
    assert "routemark verdict --run <run id> fail" in text


def test_the_core_tells_the_controller_to_wait_in_the_foreground_never_backgrounded():
    """MOVED with the text, 2026-09-26 (the paperwork round, Track W): the three-arm test of
    2026-09-25 found the OLD fix (a Controller's own blocking wait after backgrounding `delegate`)
    still failed on a weaker Controller -- four Sonnet Controllers ended their turn with the
    delegate in the background anyway, against the skill's plain words, and all four delegates
    died. The founder: "The waiting failure is the framework's fault. The solution is a mechanism,
    not skill text." So the core no longer tells the Controller to background `delegate` and then
    hold a wait of its own; it tells it to run `delegate` in the foreground and never touch it
    with a background facility or the Monitor tool at all -- the wait, when one is needed past a
    tool's own call-length cap, is Routemark's launcher's `--wait-up-to`, not the Controller's."""
    text = " ".join(CORE.read_text().split())
    assert "never background it" in text.lower(), "the core forbids backgrounding `delegate`"
    assert "never monitor it" in text.lower(), "the core forbids the Monitor tool for the wait too"
    assert "--wait-up-to" in text, "the core names the launcher's own bound instead"


def test_the_core_forbids_committing_or_stashing_the_users_work_for_a_merge():
    """The same test's S1 arm committed the user's half-done `--csv` change to get past MERGE-4.
    The old skill said never to do that for them; the core says it too."""
    text = " ".join(CORE.read_text().split()).lower()
    assert "never commit, stash, move or edit" in text, "the core forbids touching the user's uncommitted work"


def test_the_core_forbids_reading_the_reference_and_the_other_shipped_files():
    """The three-arm test, 2026-09-25: the S2 Routemark Controller, told only that "the detail is
    in REFERENCE.md", read all 73 KB of it in four chunks, and the OpenCode skill whole, and paid
    for both in every call after. The core says not to, with the cost as the reason."""
    text = " ".join(CORE.read_text().split())
    assert "Do not read REFERENCE.md" in text, "the core forbids the read outright"
    assert "per call" in text, "the core says what the read costs"


def test_the_core_says_how_a_check_makes_a_temporary_file():
    """Parking lot 2026-09-27 (the paperwork round's real runs): five of seven hidden commands
    failed in the judge's sandbox on `mktemp -d`, which macOS sends to its own per-user temp,
    outside the write root, whatever TMPDIR says. Only a template under TMPDIR lands inside it
    (measured 2026-10-01: `-d`, `-t` and `env -i` all land in /var/folders). The core says so
    where it says how hidden checks are written, since a Controller never reads REFERENCE.md."""
    text = _flat(CORE.read_text())
    assert 'A check makes temporary files only with `mktemp [-d] "${TMPDIR:-/tmp}/NAME.XXXXXX"`' in text
    assert "bare `mktemp` lands outside the sandbox and is refused" in text


def test_the_core_says_routemark_itself_gives_every_delegate_the_standing_rules():
    """ROU-86 decision 2 (A): Routemark tells every delegate the standing rules itself. Track Q's
    trim made the sentence passive, which hides who does the telling; the fix pass put it back."""
    text = _flat(CORE.read_text())
    assert "Routemark tells every delegate to deploy nothing live and install nothing machine-wide" in text
