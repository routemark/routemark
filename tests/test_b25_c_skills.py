"""Track C of the round that becomes 0.1.0b25: the skill text that moves with the paragraph (SKILL-3).

The founder's 1 A of 2026-10-08 changed WHEN a sandboxed delegate speaks up about a denial: mid-run,
"only when a denial leaves it unable to build or test its work, once for each thing it needs", and
no longer only in its final words. The skills said the old arrangement in three places. What a
Controller does about such a question was not put to him as a decision (ROU-108 says so) and is
the round's to write. These pin the sentences that carry it, and pin that the old ones are gone:

- before any spend the Controller runs the project's checks inside the sandbox, when they are
  agreed and when they or the project's tools change, and brings what a check that did not pass was
  refused to the user (a line of refusals is printed under every sandboxed check since the same
  round, passing ones too, so "what was refused" alone is never empty);
- a Controller has three answers to a delegate that asks about a denial, and none changes the fence;
- anything that changes the fence is the user's (AUTO-4), and the run is carried on with the
  sandbox rebuilt from the project's list;
- a tool that must write into its own folder is copied into the private temporary folder and run
  from the copy: guidance, never a setting (his 1 A of the same day's second table). Since the one
  real run of the round (2026-10-09, `docs/reviews/round-b25/real-opencode-run.md`) the copy is
  nowhere given alone: with OpenCode it is not an answer to give a running delegate, whose `cp`
  names the tool's folder and is refused for the user, which ends the run. It belongs in a check
  command or in a script of the project's own;
- on a sandboxed project a check that cannot run there is not listed as one (ports stay closed,
  his 2 A), which is the user's to agree.

One rule holds over all of it: a skill sentence never has the Controller decide what is the user's
to say. (What a merge needs of a check that did not pass is track A's of the same round, in the
same files: `tests/test_b25_a_skills.py`.)

Since the fix pass of the round, `delegate` and `wait` say a question still open when the run has
ended, and the sentence that had the Controller look once with `routemark progress` says that
instead; and 5a and 5b agree about an answer its delegate never came back for.

The mechanism the two continuations rest on is pinned where it was built: a run whose delegate
asked is carried on with the answer as its instruction (`tests/test_b25_c.py`, on a sandboxed
project), and since the founder's "3 - A" of 2026-10-09 that is so whether or not the question was
answered while the run went (`tests/test_ask.py`, `tests/test_after_b25_q.py`). Until then a question
answered within the run was no reason to carry it on, and the sentences here said so. The same
round made a Controller's wait return as soon as its delegate asks (his "2 - A",
`tests/test_after_b25_q_wait.py`), so what the skills say of WHEN to answer moved with it.
"""

from __future__ import annotations

import re

from routemark import skills

SHIPPED = skills.packaged_dir()
LOOP = SHIPPED / "routemark" / "SKILL.md"
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"
FIX = SHIPPED / "routemark-fix" / "SKILL.md"
CLAUDE_CODE = SHIPPED / "routemark-claude-code" / "SKILL.md"
CODEX = SHIPPED / "routemark-codex" / "SKILL.md"
OPENCODE = SHIPPED / "routemark-opencode" / "SKILL.md"
PRIME = SHIPPED / "routemark-prime" / "SKILL.md"


def _flat(text) -> str:
    return " ".join((text if isinstance(text, str) else text.read_text()).split())


def _section_5a() -> str:
    text = REFERENCE.read_text()
    return _flat(text.split("### 5a. When a sandboxed delegate says it needed", 1)[1].split("### 5b.", 1)[0])


def _the_fix_skills_sandbox_section() -> str:
    return _flat(FIX.read_text().split("## On a sandboxed project", 1)[1].split("## Retry", 1)[0])


# --- the old arrangement is said nowhere ----------------------------------------------------------

THE_OLD_ARRANGEMENT = (
    "it must say in its final words exactly what",
    "a delegate that needed something outside says so in its final words",
    "if it needed something outside it must",
    "when it only said so in its final words",
)


def test_no_shipped_file_says_a_sandboxed_delegate_speaks_up_only_in_its_final_words():
    files = sorted(path for path in SHIPPED.rglob("*") if path.is_file() and path.suffix in (".md", ".toml"))
    assert {LOOP, REFERENCE, FIX, CLAUDE_CODE, CODEX, OPENCODE, PRIME} <= set(files), files
    for path in files:
        text = _flat(path).lower().replace("*", "")
        for old in THE_OLD_ARRANGEMENT:
            assert old not in text, f"{path.relative_to(SHIPPED)} still says {old!r}"


# --- section 5a: when it speaks up, and what Routemark tells it -----------------------------------


def test_5a_says_when_a_sandboxed_delegate_speaks_up_in_the_founders_terms():
    section = _section_5a()
    assert ("**when a denial leaves it unable to build or test its work, it asks you now**, through its ask "
            "folder (section 5b), **once for each thing it needs**, saying **exactly what** was denied - the "
            "full path, or the tool - whether it needed to read or to write there, **and why**.") in section
    # Since 2026-10-09 (the founder's A, `tests/test_after_b25_w.py`) it is also told to wait for the
    # answer once, between the two things this sentence used to say together.
    assert ("It is told to carry on meanwhile with whatever does not need it, and to **wait for the answer "
            "once** (the founder, 2026-10-09): when none has come it is not to wait again or look for another "
            "way round, but to finish what it can and say in its final words what it could not build or test. "
            "Anything else it needed outside it is told to say the same way in its final words.") in section
    assert "nothing can be granted to a delegate until the run is carried on, and no answer of yours opens a path" \
        in section
    assert "You do not write any of that into the contract yourself" in section


def test_what_5a_says_the_delegate_is_told_is_what_it_is_told():
    """The section paraphrases the paragraph; each thing it says the delegate is told is in it."""
    from routemark import delegate
    said = delegate.SANDBOXED
    for words in ("only that action fails, not your task", "do not look for another way round it",
                  "If a denial leaves you unable to build or test your work, ask your Controller now",
                  "once for each thing you need", "the full path, or the tool",
                  "whether it needed to read or to write there", "why you need it",
                  "Carry on meanwhile with whatever does not need it", "Wait for the answer once",
                  "do not wait again and do not look for another way round", "finish what you can",
                  "say in your final words what you could not build or test", "in your final words"):
        assert words in said, words


# --- the checks, before any spend -----------------------------------------------------------------


def test_5a_has_the_controller_run_the_checks_inside_the_sandbox_before_any_spend():
    text = REFERENCE.read_text().split("### 5a. When a sandboxed delegate says it needed", 1)[1].split("### 5b.", 1)[0]
    assert "\nroutemark checks --project <the project's directory>\n" in text
    section = _flat(text)
    assert "**Before any spend, run the project's checks inside the sandbox**, where every judgement will run them:" \
        in section
    assert "It starts no delegate and records nothing." in section
    assert ("Bring that to the user before a delegate is paid to meet the same refusal: one sentence, what was "
            "refused, what it would take, and what you recommend.") in section


def test_5a_says_a_check_that_cannot_run_in_the_sandbox_is_not_listed_and_whose_list_it_is():
    section = _section_5a()
    assert "**A check that cannot run inside the sandbox is not listed as one.**" in section
    assert "Ports stay closed" in section and "listens on a local port cannot pass inside" in section
    # His "A, all six on the sheet" of 2026-10-13 (the W03 retrospective's point 3): why loopback alone
    # is not on offer, said beside the decision so the next Controller does not propose it again.
    loopback = ("Listening on the loopback address alone is not on offer either: the two profile lines that "
                "allow it also let a program listen on this Mac's own network address, where a program outside "
                "the sandbox reached it (measured on 2026-09-29).")
    assert section.count(loopback) == 1
    assert (section.index("A command like that is red on every result, so it says nothing about any of them.")
            < section.index(loopback) < section.index("The checks list is the user's"))
    # The list is the user's: the Controller proposes and waits, and never takes a check off by itself.
    assert ("The checks list is the user's (the loop's step 1): say which command it is and why, propose that "
            "it is not on the list, and wait for their yes.") in section
    assert ("That command is then yours to run, outside the sandbox, on each judged result, before your "
            "verdict.") in section


# --- the three answers ----------------------------------------------------------------------------

THE_THREE = ("- **Another way inside the fence.**", "- **Go on without it.**",
             "- **Stop there while the user is asked.**")


def test_5a_gives_the_controller_three_answers_and_none_changes_the_fence():
    section = _section_5a()
    assert "You have three answers, and none of them changes the fence:" in section
    places = [section.index(answer) for answer in THE_THREE]
    assert places == sorted(places), "the three answers are not in the order the round gives them"
    assert ("Tell it to finish what it can, and to say in its final words exactly what it could not build or "
            "test. What it could not verify is then yours to verify, outside the sandbox, before your verdict: "
            "review on what you ran, never on its summary.") in section
    assert ("Anything that changes the fence is the user's, in every mode: a folder on `readable`, or "
            "the project made open.") in section


def test_5a_says_whose_the_choice_of_answer_is_and_never_hands_the_users_to_the_controller():
    section = _section_5a()
    assert ("is yours to choose only where the user has you acting without their approval or has told you to "
            "keep going; otherwise, or when you cannot tell which, put it to the user in one sentence with the "
            "answer you recommend, and wait") in section
    # What the review of the round of 2026-10-08 pinned stays: the yes is waited for in every mode.
    assert ("Then wait for their yes, whatever mode you are working in: adding to `readable` changes the "
            "project's policy.") in section
    assert "2. **On a yes, add that one folder to `readable`**" in section


def test_5a_gives_the_copy_as_guidance_with_what_was_measured_and_what_it_still_needs():
    section = _section_5a()
    assert ("a tool that must write into its own folder (an SDK that stamps or caches into itself at every "
            "start) is copied into the delegate's private temporary folder and run from the copy") in section
    assert "`cp -c -R -p`" in section and "2026-10-08" in section
    assert "It is guidance: there is no setting for it." in section
    # It is another way INSIDE the fence only where the tool's folder can already be read.
    assert "The tool's folder has to be one the delegate can read" in section
    assert "(`routemark-opencode`)" in section


def test_5a_says_what_the_one_real_run_showed_of_the_copy_and_where_the_copy_belongs():
    """The one real run of the round (2026-10-09, OpenCode 1.18.35): the Controller gave the copy as
    its answer, the delegate's `cp` named the tool's folder, OpenCode refused it for the user, and
    the run ended with the work not done. 5a gave the copy as an answer "said in your answer or in
    the next task", with the harness's rule as an aside; it says what was seen, in the bullet that
    gives the copy, and where the copy belongs. Whose the allow is stays the user's."""
    section = _section_5a()
    bullet = section[section.index("- **Another way inside the fence.**"):section.index("- **Go on without it.**")]
    assert "**With OpenCode the copy is not an answer to give a running delegate.**" in bullet
    assert ("Seen on one run (2026-10-09, OpenCode 1.18.35): a delegate told mid-run to make the copy ran a `cp` "
            "naming the tool's folder, OpenCode refused it for the user under its own rule about paths outside "
            "the project, and the run ended there with the work not done.") in bullet
    assert ("It is an answer there only when the user has already allowed that folder in their own OpenCode "
            "settings, the second half of the grant in the steps below: that is theirs to decide, so ask, and "
            "never write it yourself.") in bullet
    assert ("The copy belongs in a check command, because Routemark's checks are not under the harness's rule, "
            "or in a script of the project's own that the delegate runs by name.") in bullet
    assert ("On the same run a project script that starts an outside tool by its full path was not refused by "
            "OpenCode (it was the sandbox that refused the tool's write); a project script that makes the copy "
            "is not yet seen on a real run (`routemark-opencode`).") in bullet
    # What it said before: an answer, or the next task, with the harness's rule as something to allow.
    assert "said in your answer or in the next task" not in section
    assert "has to allow the `cp` that names it" not in section


def test_5a_carries_the_run_on_by_what_the_run_holds():
    """A run whose delegate asked, through its folder or through its harness, is carried on with the
    answer as its instruction, whether or not the question was answered while the run went; one
    whose delegate said so only in its final words goes through a review of what was read. Both
    commands, and the sandbox rebuilt from the list. Until the founder's "3 - A" of 2026-10-09 an
    answer written while the run went left nothing open, and that run needed the review too."""
    section = _section_5a()
    assert ("**A question of its delegate's** - asked through its ask folder, whether or not it was answered "
            "while the run went, or its harness refusing the read, which is one way it asks") in section
    assert ("routemark delegate --project <the project's directory> --after <run id> --instruction <a file "
            "holding your answer>") in section
    assert ("**Otherwise** - it said so only in its final words, which is not shown as having asked - capture and "
            "review the result as sections 7 and 8 say.") in section
    assert "which leaves nothing open" not in section and "that was never answered**" not in section
    assert "never through a review" in section
    assert "The sandbox is rebuilt from the list as it stands at that moment" in section
    assert "There is no option that grants a path for one run" in section


# --- the fix skill ---------------------------------------------------------------------------------


def test_the_fix_skill_says_a_sandboxed_delegate_asks_mid_run_and_names_the_three_answers():
    section = _the_fix_skills_sandbox_section()
    assert ("- **A delegate that a denial leaves unable to build or test its work asks you mid-run**, through "
            "its ask folder, once for each thing it needs, because its contract tells it to; anything else it "
            "needed outside it says in its final words.") in section
    # The night-2 rewrite (ROU-174, 2026-10-18): the three answers are said once, in each Controller skill's
    # "stops at the delegate" section, and the fix skill sends its reader there.
    assert "your three answers, none of them changing the fence: your Controller skill's" in section
    for controller in (CLAUDE_CODE, CODEX):
        assert ("You have three answers, none changing the fence: another way inside it (a tool that writes into "
                "its own folder, run from a copy;") in _flat(controller.read_text()), controller
    assert "Anything that changes the fence is the user's. On their yes" in section
    assert "(the loop skill's REFERENCE.md, section 5a)" in section


def test_the_fix_skill_gives_the_copy_with_what_the_one_real_run_showed_of_it():
    section = _the_fix_skills_sandbox_section()
    # The night-2 rewrite (ROU-174): the run that showed it is in REFERENCE.md section 5a and the OpenCode report.
    assert ("A tool that must write into its own folder is copied into the delegate's private temporary folder "
            "and run from the copy, and **with OpenCode that copy is not an answer to give a running delegate**, "
            "unless the user has already allowed the tool's folder in their own OpenCode settings: the copy "
            "belongs in a check command, or in a script of the project's own that the delegate runs by name "
            "(`routemark-opencode`, \"Inside a sandbox\"). Anything that changes the fence is the user's.") in section


def test_the_fix_skill_says_a_check_that_cannot_pass_inside_is_not_left_on_the_list():
    section = _the_fix_skills_sandbox_section()
    assert ("A check that cannot pass inside is not left on the project's list: it is red on every result and "
            "says nothing about any of them. The list is the user's, so propose taking it off and wait for "
            "their yes") in section
    assert ("Run the same line before a delegation is paid for, whenever the checks or the project's tools "
            "have changed, and bring what it shows a check that did not pass was refused to the user "
            "first.") in section
    assert "bring what it shows refused to the user" not in section


# --- each Controller's own skill, which is read before delegating ----------------------------------

# Since the round after the MacBook trial of 0.1.0b25 (2026-10-09, `tests/test_after_b25_w.py`) the
# paragraph also says how long a sandboxed delegate is told to wait for an answer about a denial,
# and so when to give one. The words were changed in place and it is no longer than it was: three
# of its sentences were shortened to make the room, saying what they said.
#
# The fix pass of that round (the same day): the paragraph said "a wait returning at its bound prints
# the question ...: answer then", which is not how Routemark works. A Controller's wait returns at
# the bound the Controller gave it, never because a question was asked, and the delegate is told to
# wait about 100 seconds, once: under a nine-minute bound the question is first printed after that
# wait is over about four times in five. The answer is then never read, and an answered question is
# closed, so the run can no longer be carried on with it. The paragraph now says when `routemark
# answer` is used and when it is not, and names the commands that print the continuation whichever
# way the run ended: `delegate`'s own closing words after a stop by hand or a hold do not, `routemark
# wait` and `routemark progress` do. Five more of its sentences were shortened to make the room,
# saying what they said.
#
# Track Q of that round (the same day, the founder's "2 - A" and "3 - A"; `tests/test_after_b25_q.py`):
# a Controller's wait now DOES return when the delegate asks, a second real run showed a delegate told
# to wait once waiting twice, and a run whose question was answered while it went is carried on with
# an instruction all the same. So the three sentences the fix pass wrote, which were true of the code
# as it then was, are gone, and the paragraph says: answer when the wait returns for the question; a
# late answer is not read; the same answer then goes as the instruction of a continuation, with no
# review. It is as long as it was, to the word. What it has no room for is said where each skill
# speaks of waiting: without the launcher a question is first printed when the run has ended, with
# the command that carries the run on with the answer (pinned against `delegate` and `wait`
# themselves in `tests/test_b25_c.py`).
IN_EACH_CONTROLLER_SKILL = (
    "**On a sandboxed project a delegate asks you mid-run when a denial leaves it unable to build or test "
    "its work**, once for each thing it needs: Routemark tells it to, and to wait once, about 100 seconds, "
    "then finish without your answer.",
    "You have three answers, none changing the fence: another way inside it (a tool that writes "
    "into its own folder, run from a copy; not an answer to give a running OpenCode delegate: "
    "`routemark-opencode`); go on without it and say exactly what it could not build or test, which you "
    "verify yourself outside the sandbox before your verdict; or stop there while the user is asked.",
    "Which one follows the points above; changing the fence is the user's (next paragraph).",
    "Before any spend, run the project's checks inside the sandbox (`routemark checks --project <dir>`) once "
    "agreed (`routemark-setup`) and whenever they or its tools change.",
    "Bring the user what a check that did not pass was refused.",
    "One that cannot run there, such as one listening on a port, is not listed: propose that to the user, "
    "whose list it is, and run it yourself outside.",
    # His "A, all six on the sheet" of 2026-10-13 (the W03 retrospective's point 1): the delegate is
    # given a way to learn what such a check printed before it finishes, not only from a failed review.
    # The skills audit of 2026-10-15 (row 9, Codex's finding 2, his yes): the tree the check runs in is named,
    # a mid-run run in the delegate's copy is provisional, and the judged export's run is the one judged by.
    "Your task names such a check and tells the delegate to ask for it before it finishes; you run it "
    "outside, in the delegate's copy (the path `routemark progress --run <run id>` prints), answer with what it "
    "printed, and say it is provisional; before your verdict run it again in the export the judgement names, "
    "`(cd \"<judged export>\" && <check>)`, and that run is the one you judge by.",
)
# The skills audit of 2026-10-15 (row 17, his yes): whether the delegate read a late answer is on no record
# (`delegate.py`), so the skills say what IS on the record, the times, and the one figure the code has.
HOW_IT_REACHES_THE_CONTROLLER = (
    "A real run waited twice. With the launcher your wait returns as soon as it asks: answer then. Whether it read "
    "your answer is on no record: `routemark progress --run <run id>` shows when it asked and when you answered, "
    "and an answer written more than about 100 seconds after the question was not read. Then carry the run on "
    "with the same answer (`--after <run id> --instruction <file>`), accepted answered or not, with no review.")
# Where each Controller's skill speaks of waiting, in its own words about its own tool: the end of
# the sentence both share.
AT_THE_END_WITHOUT_THE_LAUNCHER = (
    "first printed when the run has ended, with the command that carries the run on with your answer.")
# The paragraph is read before every delegation, on every project. What it was before the fix pass of
# the round, which made two of its sentences say more, and the one sentence his "A, all six on the
# sheet" of 2026-10-13 added: it is no longer than that. The skills audit of 2026-10-15 (rows 9 and 17,
# his yes) made two of its sentences say more again: the tree a check runs in, and what the record
# holds of a late answer; the cap follows those words and nothing else grew.
WORDS_IN_THE_PARAGRAPH = 242 + 27 + 64
WHAT_IT_SAID_UNTIL_THE_FIX_PASS = ("prints nothing of a question", "look once with `routemark progress",
                                   "bring what was refused to the user")
# What it said for a day, which was never so (above).
WHAT_WAS_NEVER_SO = ("line: answer then", "the command `delegate` or `wait` prints")
# What the fix pass wrote, which was so until track Q of the same round (above).
WHAT_IS_NO_LONGER_SO = ("Your wait returns at its bound, not when it asks", "only within 90 seconds",
                        "a late answer may go unread and closes the question", "closes the question")


def test_each_controller_skill_says_it_where_it_speaks_of_a_delegate_that_is_refused_something():
    for path in (CLAUDE_CODE, CODEX):
        text = _flat(path)
        for said in (*IN_EACH_CONTROLLER_SKILL, HOW_IT_REACHES_THE_CONTROLLER):
            assert said in text, f"{path.parent.name} does not say {said!r}"
        # After the three points on whose decision it is, and before the list that waits for the user.
        assert (text.index("- **If you cannot tell which of the two you are in, ask.**")
                < text.index(IN_EACH_CONTROLLER_SKILL[0])
                < text.index("**In every mode, the charter's list waits for the user** (AUTO-4)")), path.parent.name
        whole = path.read_text()
        paragraph = whole[whole.index("**On a sandboxed project a delegate asks you mid-run"):]
        paragraph = paragraph[:paragraph.index("\n\n")]
        assert len(paragraph.split()) <= WORDS_IN_THE_PARAGRAPH, (path.parent.name, len(paragraph.split()))
        for old in (*WHAT_IT_SAID_UNTIL_THE_FIX_PASS, *WHAT_WAS_NEVER_SO, *WHAT_IS_NO_LONGER_SO):
            assert old not in text, f"{path.parent.name} still says {old!r}"
        assert text.count(AT_THE_END_WITHOUT_THE_LAUNCHER) == 1, path.parent.name
        before = text[:text.index(AT_THE_END_WITHOUT_THE_LAUNCHER)]
        assert "ithout the launcher" in before[-300:], f"{path.parent.name} does not say it of a run without one"


def test_no_shipped_file_says_what_was_so_before_a_wait_returned_for_a_question():
    for path in sorted(path for path in SHIPPED.rglob("*.md")):
        text = _flat(path)
        for old in (*WHAT_IS_NO_LONGER_SO, "minute and a half", "does not return when a question is asked",
                    "and the second way is then refused", "is then refused (section 5b)"):
            assert old not in text, f"{path.relative_to(SHIPPED)} still says {old!r}"


# What that last sentence rests on is pinned against the two commands themselves, in
# `tests/test_b25_c.py` ("what the controller skills say of a question at the end of a run is what
# delegate and wait print").

# --- the copy never stands alone (the one real run of the round, 2026-10-09) ----------------------
#
# `docs/reviews/round-b25/real-opencode-run.md`. Each Controller's skill gave "copy the tool" as the
# first of its three answers and nothing beside it. A Controller gave exactly that answer to a
# running delegate, whose `cp` named the tool's folder; OpenCode refused it for the user, and the
# run ended with the task's work not done. What the fake harness does with that answer is in
# `tests/test_b25_c.py`.

NOT_FOR_A_RUNNING_DELEGATE = "not an answer to give a running"
THE_COPY = re.compile(r"from (?:a|the) copy")


def test_in_each_controller_skill_the_copy_is_never_given_without_what_a_running_delegate_did_with_it():
    """Wherever a Controller's skill speaks of running a tool from a copy, the same parenthesis says it
    is not an answer to give a running OpenCode delegate and names the skill that has the detail. One
    clause, no longer than the one it replaced: the paragraph is read before every delegation."""
    for path in (CLAUDE_CODE, CODEX):
        text = _flat(path)
        places = [found.start() for found in THE_COPY.finditer(text)]
        assert places, f"{path.parent.name} no longer gives the copy at all"
        for place in places:
            opened, closed = text.rindex("(", 0, place), text.index(")", place)
            beside = text[opened:closed + 1]
            assert NOT_FOR_A_RUNNING_DELEGATE + " OpenCode delegate" in beside, (path.parent.name, beside)
            assert "`routemark-opencode`" in beside, (path.parent.name, beside)
        assert "is copied into the delegate's private temporary folder and run from the copy)" not in text


def test_every_shipped_file_that_gives_the_copy_says_it_is_not_for_a_running_delegate():
    """The five places the copy is given, and no shipped file gives it without the words."""
    gives_it = set()
    for path in sorted(path for path in SHIPPED.rglob("*.md")):
        text = _flat(path)
        if THE_COPY.search(text) and "its own folder" in text:
            gives_it.add(path)
            assert NOT_FOR_A_RUNNING_DELEGATE in text, f"{path.relative_to(SHIPPED)} gives the copy alone"
    assert {CLAUDE_CODE, CODEX, FIX, REFERENCE} <= gives_it, gives_it
    assert NOT_FOR_A_RUNNING_DELEGATE in _flat(OPENCODE)


def test_5a_says_what_reaches_the_controller_while_the_run_goes_and_when_it_has_ended():
    section = _section_5a()
    # With the launcher the wait returns for the question itself (the founder's "2 - A" of 2026-10-09,
    # `tests/test_after_b25_q_wait.py`); until then it was printed when the wait returned at its bound.
    assert ("**When it asks about a denial mid-run**, with the launcher your wait returns as soon as it asks, and "
            "prints the question with the `routemark answer` line filled in (section 5b); `routemark progress` "
            "shows it as well. Without the launcher a question is first printed when the run has ended. A "
            "`delegate` or a `wait` that returns when the run has ended prints each question still open, with "
            "the command that carries the run on with your answer.") in section
    assert "prints nothing of it" not in section and "look once with" not in section
    assert "a wait that returns at its bound prints it" not in section


def test_5a_and_5b_agree_about_an_answer_its_delegate_never_came_back_for():
    """What the code does (`tests/test_ask.py`, `tests/test_after_b25_q.py`): a run whose delegate asked
    is carried on with the answer as its instruction, whether or not the question was answered while
    the run went. Until the founder's "3 - A" of 2026-10-09 a question answered while the run went was
    closed and `--after --instruction` was then refused, and both sections said so: an answer the
    delegate never read could then go back only through a `fail` review, which 5b forbids."""
    section = _section_5a()
    assert ("An answer that came too late is not read. When the run has ended, read the delegate's final words "
            "for whether it had your answer; if it did not, give the same answer again as the instruction of a "
            "continuation: `routemark delegate --after <run id> --instruction <a file holding your answer>` "
            "(step 3 below). That is accepted whether or not the question was answered while the run went, and "
            "needs no review.") in section
    assert "it may not come back for an answer" not in section
    assert "closes the question" not in section and "is then refused" not in section
    after = _flat(REFERENCE.read_text().split("### 5b. When the delegate asked something", 1)[1].split("### 5c.", 1)[0])
    assert ("**An answer goes back one of those two ways, never through a `fail` review made only to carry "
            "it.**") in after
    assert ("A question answered while its run went is not closed by that: where its delegate never came back "
            "for the answer, the second way carries the same answer to it.") in after
    assert ("It is accepted whether or not the question was answered while the run went, and needs no review: an "
            "answer written after the delegate had stopped waiting was never read, so the same answer goes again "
            "this way, and the new run then also records when the question was answered.") in after
    assert "the second way is then refused" not in after


# --- the harness skills -----------------------------------------------------------------------------


def test_the_opencode_skill_says_which_denial_a_sandboxed_delegate_can_ask_about_and_which_ends_the_run():
    section = _flat(OPENCODE.read_text().split("## Inside a sandbox", 1)[1].split("## Read progress", 1)[0])
    assert "**What a sandboxed OpenCode delegate does about a denial depends on who denied it.**" in section
    assert ("The sandbox's own refusal is ordinary tool output (`Operation not permitted`) and the run goes on: "
            "that is the denial Routemark tells a sandboxed delegate to ask you about mid-run") in section
    assert ("OpenCode's OWN refusal, of a read or of a command that names a path outside the project, comes "
            "before the sandbox is reached and by default ends the run") in section
    # The copy names the tool's folder to `cp`: OpenCode's own rule, and the user's allow, apply to it.
    assert "`cp` from a tool's own folder names a path outside the project" in section


def test_the_opencode_skill_says_what_the_one_real_run_showed_and_marks_what_it_did_not():
    """Its paragraph on a delegate asking mid-run, and on the copy made by an OpenCode delegate, was
    marked as read from how the two work and not seen. One real run has now shown both (2026-10-09,
    OpenCode 1.18.35: `docs/reviews/round-b25/real-opencode-run.md`), so it says what was seen, as
    seen, and keeps the mark on what that run did not show."""
    section = _flat(OPENCODE.read_text().split("## Inside a sandbox", 1)[1].split("## Read progress", 1)[0])
    # The night-2 rewrite (ROU-174, 2026-10-18): what each run showed moved to the OpenCode report's "Moved from the skill:
    # what was measured"; the skill keeps the two rules (the copy is no answer to a running delegate, and where it
    # belongs) with a pointer.
    assert ("Both were seen on real runs (REPORT.md, \"Moved from the skill: what was measured\").") in section
    assert ("- **The copy is not an answer to give a running OpenCode delegate.** `cp` from a tool's own folder "
            "names a path outside the project, so OpenCode refuses it for the user, and the run ends there with "
            "the work not done.") in section
    assert ("- **Where the copy belongs.** In a check command, which Routemark runs itself and OpenCode's rule "
            "does not reach, or in a script of the project's own that the delegate runs by name.") in section
    section = _flat(OPENCODE.with_name("REPORT.md").read_text().split("## Moved from the skill: what was measured",
                                                                       1)[1])
    assert ("Each half was measured by itself (2026-09-21 and 2026-09-23), and both were seen on one real run "
            "(2026-10-09, OpenCode 1.18.35):") in section
    assert ("- **The asking.** A sandboxed delegate that a denial stopped testing its work asked about that denial "
            "mid-run, once, with the lines Routemark gives it, carried on with what it could, waited with the wait "
            "command Routemark gives it, and read its answer there. Both were `bash` calls that completed: "
            "OpenCode's own rule did not ask about the ask folder.") in section
    assert ("- **The copy is not an answer to give a running OpenCode delegate.** The answer told it to make the "
            "copy that section 5a gives as another way inside the fence. It ran a `cp` naming the tool's folder; "
            "`cp` from a tool's own folder names a path outside the project, so OpenCode refused it for the user, "
            "and the run ended there with the work not done.") in section
    assert ("Give that answer to a running delegate only when the user has already allowed the folder in their "
            "own OpenCode settings (above): that is theirs to decide, so ask them, and never write their settings "
            "yourself.") in _flat(OPENCODE.read_text())
    assert ("- **Where the copy belongs.** On the same run "
            "a project script that starts an outside tool by its full path was not refused by OpenCode: the "
            "script ran, and it was the sandbox that refused the tool's write into its own folder. A project "
            "script that itself makes the copy is not yet seen on a real run.") in section
    # How long a delegate waits when no answer comes stood first in this list until another run of
    # the same day showed it (`tests/test_after_b25_w.py`), and "a delegate given those words" until a
    # third run was given them (`tests/test_after_b25_q.py`): it waited twice, so one that waits once
    # and no more is what is not yet seen.
    assert ("Not yet seen on a real run: a delegate that waits once and no more, an answer that comes during a "
            "second wait, a second question, a run in which the copy succeeds, and a delegate that carries on to "
            "the end of its task after an answer.") in section
    assert "how long a delegate waits when no answer comes" not in section
    assert "a delegate given those words, a second question" not in section
    # What it said while none of it had been seen.
    assert "are read from how the two work and have not been seen on a real run" not in section


def test_the_prime_skill_says_what_a_sandboxed_prime_is_given_and_what_it_needs():
    """Prime runs sandboxed from the Pi round (track M, MEASURE-M.md): the skill says what the delegate
    is given inside and what it needs, in place of the sentence that said Prime arrives on open projects."""
    section = _flat(PRIME).split("On a sandboxed project", 1)[1]
    assert "`Unknown provider`" in section and "`OLLAMA_API_KEY` does nothing for Prime" in section
    assert "uv is required to set up the Python kernel" in section and "`readable` list" in section
    from routemark.harnesses import prime
    assert hasattr(prime, "inside_a_sandbox")
