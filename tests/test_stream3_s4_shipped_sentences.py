"""The stream 3 build's fix pass (2026-10-09, ROU-110), item S-4: the shipped sentences the round left untrue.

The round's report listed them with a candidate for each (`docs/reviews/stream-3-build/REPORT.md`,
section 7), and the founder agreed each as written (his decision 12: "yes to all the recommendations").
These pin each sentence as it was agreed, in the place it was agreed for, and pin that the words it
replaces are gone. Whitespace is joined on both sides, so a line wrap is not a difference.
"""

from __future__ import annotations

from routemark import skills
from test_stream_3_b_first_run import SETUP_PARAGRAPH  # his four sentences of track B, as that file pins them

SHIPPED = skills.packaged_dir()
SETUP = SHIPPED / "routemark-setup" / "SKILL.md"
RECOMMENDATIONS = SHIPPED / "routemark" / "RECOMMENDATIONS.md"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(path, heading: str, next_heading: str = "\n## ") -> str:
    """One section of a shipped file, whitespace joined."""
    return _flat(path.read_text().split(heading, 1)[1].split(next_heading, 1)[0])


# --- (a) the setup skill, "Add the project": what `project add` says of a project already added -------
#
# The skill said `project add` "does not itself say whether the project is already added" and prints
# the same plan. Since this round it says so, in his sentence (`tests/test_stream3_d1_project_add.py`).

ALREADY_ADDED = ("On a directory that already has the file it says so in one line, naming the file and its "
                 "checks, and changes nothing.")
NO_LONGER_SO = ("It does not itself say whether the project is already added",
                "it prints the same plan, and only `--yes` stops",
                "routemark.toml already exists.",
                "Edit it, or delete it to start again.",
                "That is why you look for the file first.")


def test_a_the_setup_skill_says_what_project_add_says_of_a_project_already_added():
    section = _section(SETUP, "## Add the project")
    assert ALREADY_ADDED in section
    # In place of the three sentences, between the two that stood on either side of them.
    assert ("and ends `Nothing was created. Run this again with --yes to create it.` "
            f"{ALREADY_ADDED} Do not give it a terminal of your own to answer at: it would then ask the "
            "containment, which is the user's to choose (step 3).") in section
    assert _flat(SETUP.read_text()).count(ALREADY_ADDED) == 1


def test_a_the_three_sentences_it_replaces_are_gone_from_every_shipped_file():
    for path in sorted(SHIPPED.rglob("*.md")):
        text = _flat(path.read_text())
        for gone in NO_LONGER_SO:
            assert gone not in text, f"{path.relative_to(SHIPPED)} still says {gone!r}"


# --- (b) the setup skill, "Help the user choose how to pay": the sentence kept after his four ---------
#
# His four sentences of 2026-10-09 (track B) end "If they do not, say the two ways forward ... whose
# terms they have not read." The sentence kept after them opened "If they do not," as well, where it
# now read as following "whose terms they have not read" (the review's finding B-2), and listed four
# kinds of provider where the recommendations file's list now has five (B-3).

HIS_FOUR = SETUP_PARAGRAPH
FOR_THE_FIRST = ("For the first, the providers section of `RECOMMENDATIONS.md` (beside the `routemark` skill) "
                 "lists common ways to get access by kind: models run on their own machine, one account that "
                 "reaches many models, a maker's own service, a subscription they already pay for; its last "
                 "entry is the hosted models that need no login.")
EVERY_WORD_AFTER_IT = (
    "Say what each would mean for them, in cost and in where their code goes, and let them choose; anything "
    "not listed can be looked up with their yes, and that lookup compares what the providers carrying the "
    "model charge for it, dated and sourced. The harness's own skill has the login command, and the harness "
    "says which providers it supports. When they have logged in, run `routemark discover --models <provider>` "
    "to see what it now lists. That list is a fact, not a gate: a model can work without being listed, and a "
    "listed one can still fail -- a name is settled by trying it (`routemark try`), not by scanning the list. "
    "Never assume a model is available because a document names it.")


def test_b_the_sentence_kept_after_his_four_opens_for_the_first_and_names_the_fifth_way():
    section = _section(SETUP, "## Help the user choose how to pay")
    assert FOR_THE_FIRST in section
    # His four sentences before it and every word after it are as they were.
    assert section.endswith(f"{HIS_FOUR} {FOR_THE_FIRST} {EVERY_WORD_AFTER_IT}"), section[-1500:]


def test_b_if_they_do_not_is_said_once_and_the_old_opening_and_ending_are_gone():
    section = _section(SETUP, "## Help the user choose how to pay")
    assert section.count("If they do not,") == 1, "the kept sentence still opens as his second one does"
    assert "If they do not, the providers section" not in section
    assert "a subscription they already pay for. Say what each" not in section, "the list still ends at four"


def test_b_the_last_entry_of_the_providers_list_is_the_hosted_models_that_need_no_login():
    """What the sentence says of the recommendations file is so."""
    providers = RECOMMENDATIONS.read_text().split("## Getting access to models: providers", 1)[1].split("\n## ", 1)[0]
    entries = [line for line in providers.splitlines() if line.startswith("- **")]
    assert len(entries) == 5
    assert entries[-1].startswith("- **A harness's own hosted models that need no login**"), entries[-1]


# --- (c) the fix skill's "Not logged in" and the same row of the OpenCode skill's table ---------------
#
# Both say `routemark discover`'s logins line "is what tells the two apart" (not logged in, or a model
# name that does not exist). On a hosted model that needs no login that line reads none either way, so
# a Controller would walk the user through a login when the fix was the model's name (finding B-1).

FIX = SHIPPED / "routemark-fix" / "SKILL.md"
OPENCODE = SHIPPED / "routemark-opencode" / "SKILL.md"
TELLS_THE_TWO_APART = ("`routemark discover`'s logins line is what tells the two apart (measured in a Debian "
                       "container, 2026-10-02)")
NO_LOGIN_EITHER_WAY = ("For a hosted model that needs no login that line says none either way, so there a trial "
                       "call settles the name (`routemark try`).")


def test_c_the_fix_skill_says_what_settles_the_name_on_a_model_that_needs_no_login():
    text = _flat(FIX.read_text())
    bullet = text[text.index("- **Not logged in.**"):text.index("- **Provider key missing or rejected.**")]
    # The night-2 rewrite (ROU-174, 2026-10-18): the fix skill names what settles it, in one sentence, and leaves
    # OpenCode 1.18.34's words to the OpenCode skill's Diagnose table (`test_c_the_same_row_...`).
    assert ("where it does not (OpenCode 1.18.34: its Diagnose table), `routemark discover`'s logins line, or for a "
            "hosted model that needs no login a trial call (`routemark try`), settles it. Run the harness's own "
            "login with the user (its skill has the exact command).") in bullet, bullet
    assert text.count(NO_LOGIN_EITHER_WAY) == 0


def test_c_the_same_row_of_the_opencode_skills_table_says_it_too():
    rows = [line for line in OPENCODE.read_text().splitlines()
            if line.startswith("| not logged in, on OpenCode 1.18.34 |")]
    assert len(rows) == 1, rows
    assert _flat(rows[0]).endswith(f"{TELLS_THE_TWO_APART}. {NO_LOGIN_EITHER_WAY} |"), rows[0]
    assert rows[0].count("|") == 3, "the row is still two cells"
    assert _flat(OPENCODE.read_text()).count(NO_LOGIN_EITHER_WAY) == 1


# --- (d) the Prime skill, the fix skill and Prime's shipped report, on what the kept log holds --------
#
# Since this round (SAFE-4, track A2), once a key block's first line has appeared in a reply under
# Prime, no later piece of that reply is written to the run's log: one line holding `[removed]` stands
# for each, its last update too when the reply never ended. Three shipped sentences on what the log
# holds of Prime's stream said nothing of that (the review's finding A-9).

PRIME = SHIPPED / "routemark-prime" / "SKILL.md"
PRIME_REPORT = SHIPPED / "routemark-prime" / "REPORT.md"
ONCE_A_KEY_BLOCK = ("Once a private key block's first line has appeared in a reply, each later update of that "
                    "reply is one line reading `[removed]`, its last update too if the reply was cut short; the "
                    "finished message is still whole, cleaned, in its `message_end`.")
EXCEPT_ONCE = ", except once a private key block's first line has appeared in that reply"


def test_d_the_prime_skill_says_what_the_log_holds_once_a_key_block_has_begun():
    text = _flat(PRIME.read_text())
    assert ("A reply that a stop or a crash cut short has no `message_end`: its last update is kept whole "
            f"instead. {ONCE_A_KEY_BLOCK} What `progress`, the run's record and `routemark report` say is "
            "unchanged.") in text
    assert text.count(ONCE_A_KEY_BLOCK) == 1


def test_d_the_fix_skill_says_it_where_it_says_what_the_kept_log_holds():
    text = _flat(FIX.read_text())
    # The night-2 rewrite (ROU-174): the fix skill's copy of what Prime's kept log holds went; it names the Prime
    # skill's section, which says it (`test_d_the_prime_skill_...`).
    assert ("What Prime's kept log holds of each reply: `routemark-prime`, \"Read progress, result and usage\". "
            "2. **The harness's own record of the session**") in text
    assert text.count(ONCE_A_KEY_BLOCK) == 0


def test_d_primes_shipped_report_says_the_exception_inside_its_own_sentence():
    text = _flat(PRIME_REPORT.read_text())
    assert ("every finished message is still kept whole, and so is the last update of a reply that a stop or a "
            f"crash cut short{EXCEPT_ONCE}. Measured on a 143 MB test stream, not yet on a real Prime run:") in text
    assert "a stop or a crash cut short. Measured" not in text, "the sentence still ends where it did"
    assert text.count(EXCEPT_ONCE) == 1
