"""The pre-pilot round, item 7: the first run and the path around it (the founder's "A: Pi", "A: scratch first
run" and "Yes, all parts" of 2026-12-04 UTC, to `docs/reviews/pre-pilot-2026-12-02/WORDS-7.md`).

His two route runs on `0.1.1` showed four things the public pages did not say or said wrongly:

* the one example task was a README edit with no check, on a page that says a small task is better done directly:
  the page now gives a first task with a test command, and the README names its edit as a connection check;
* nothing said to answer `y`, that `uv` may be missing, or that Claude Code may ask to read outside the folder;
* "answers it while the delegate waits" is true only with the launcher, which the page's own path does not
  install: one table says what a question and a long run do with it, without it, and on Linux and WSL2;
* the removal steps left a launcher behind where one was installed, and no page gave an upgrade command.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from routemark import skills

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
SITE = REPO / "site" / "index.html"
DOCS_PAGE = REPO / "site" / "docs.html"
QUICKSTART = REPO / "docs" / "quickstart.md"
SETUP = skills.packaged_dir() / "routemark-setup" / "SKILL.md"

THE_FIRST_TASK = (
    "Using Routemark, delegate this to Pi: write `tabs.py`, which reads a ledger of who paid what on standard "
    "input and prints what each person is owed, in cents. Each line reads `<payer> paid <amount> for "
    "<name>,<name>,...`, for example `alice paid 30.00 for alice,bob,carol`; the amount always has two decimals, "
    "and blank lines and lines starting with `#` are ignored. The payer is owed the whole amount, shared equally "
    "among the names after `for`; when it does not divide exactly, the first names in the order written each "
    "carry one cent more. Print one line per person, sorted by name: the name, a space, and the balance in cents, "
    "with `+` before a positive balance, `-` before a negative one, and `0` for none. It is run as `python3 "
    "tabs.py < ledger.txt` and comes with tests in `test_tabs.py` that run with `python3 -m unittest`. Make that "
    "command the project's check before the run, and keep checks of your own that the delegate never sees. Review "
    "the result and merge it if it is good. Then run `routemark report` and show me what delegating cost you."
)

ASK_BEFORE_UV = ("Install it with `uv tool install routemark`; if `uv` is not on this machine, ask me before you "
                 "install it. Run `routemark skills install` and show me what it would link; link it when I say yes.")

THE_CONNECTION_CHECK = ("Using Routemark, delegate this to Pi: add a short Getting started section to README.md. "
                        "Review it and merge it if it is good.")


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


def _as_read(path: Path) -> str:
    """A page as a person reads it: code in backticks, no other markup, one space between words."""
    text = re.sub(r"</?code>", "`", path.read_text())
    text = re.sub(r"</?(?:a|strong)\b[^>]*>", "", text)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def _copied(path: Path) -> list[str]:
    """What each copy button on a page puts on the clipboard."""
    return [html.unescape(text) for text in re.findall(r'<button class="copy"[^>]*data-copy="([^"]*)"', path.read_text())]


# --- Part A: the first task --------------------------------------------------------------------------------------

def test_the_page_gives_a_first_task_with_a_check_and_asks_for_the_report():
    read = _as_read(SITE)
    assert ("Then a first task. When your Controller says the delegate is ready, paste this. It is small on "
            "purpose, so you see the whole loop once: a delegate writes it, checks run on the result, your "
            "Controller reviews it and, if it is good, merges it.") in read
    assert THE_FIRST_TASK in read
    assert ("Use a scratch folder for it (`mkdir tabs`, then `git init` inside it), and name the delegate you set "
            "up if it is not Pi.") in read


def test_the_first_task_can_be_copied_whole_and_is_what_the_page_shows():
    assert THE_FIRST_TASK in _copied(SITE)


def test_the_first_task_comes_after_the_request_and_before_the_setup_by_hand():
    page = SITE.read_text()
    assert page.index("Help me install Routemark") < page.index("Then a first task.") < page.index('id="manual-setup"')


def test_the_readme_names_its_edit_as_a_connection_check_and_points_at_the_first_task():
    readme = _flat(README).replace(" > ", " ")
    assert ("Then open a new Claude Code or Codex session in a git project and say, to check everything is "
            "connected: " + THE_CONNECTION_CHECK) in readme
    assert ("A first task with checks, and what it cost, is on [routemark.ai](https://routemark.ai/#install).") in readme
    assert "delegate this to OpenCode" not in readme
    assert 'id="install"' in SITE.read_text()


def test_pi_is_named_where_a_claude_code_user_starts_and_the_codex_example_is_as_it_was_measured():
    page = SITE.read_text()
    by_hand = page[page.index('id="manual-setup"'):page.index("</details>", page.index('id="manual-setup"'))]
    claude = page[page.index('id="panel-claude"'):page.index('id="panel-codex"')]
    codex = page[page.index('id="panel-codex"'):page.index("</div>", page.index("Approving is correct there too"))]
    assert THE_CONNECTION_CHECK in " ".join(by_hand.split())
    assert THE_CONNECTION_CHECK in " ".join(claude.split())
    assert "delegate this to OpenCode" in " ".join(codex.split()) and "delegate this to Pi" not in codex
    assert "With OpenCode as the delegate" in " ".join(codex.split())


# --- Part B: the install -----------------------------------------------------------------------------------------

def test_the_readme_says_to_answer_y():
    assert "``` routemark skills install ``` It shows what it would link. When it asks, answer `y`." in _flat(README)


def test_the_request_asks_before_uv_is_installed_on_the_page_and_in_the_quickstart():
    assert ASK_BEFORE_UV in _as_read(SITE)
    assert any(ASK_BEFORE_UV in copied for copied in _copied(SITE))
    assert ASK_BEFORE_UV in _flat(QUICKSTART).replace(" > ", " ")


def test_the_request_is_the_same_words_on_the_page_its_button_and_the_quickstart():
    button = next(copied for copied in _copied(SITE) if copied.startswith("Help me install Routemark"))
    assert button in _as_read(SITE)
    assert button in _flat(QUICKSTART).replace(" > ", " ")


def test_the_page_says_what_stays_yours_and_what_claude_code_may_ask():
    assert ("What stays yours. Logging in to the delegate's harness, in your own terminal. If Claude Code asks "
            "whether it may read outside the folder, that is it reading Routemark's skills, and yes is the answer. "
            "On a Mac, the launcher is optional (below): installing it is typing yes to `routemark launcher "
            "install` yourself.") in _as_read(SITE)
    assert "if your Controller offers Routemark's launcher" not in _flat(SITE)


# --- Part C: the launcher ----------------------------------------------------------------------------------------

def test_the_docs_page_has_one_table_for_what_the_launcher_changes():
    page = DOCS_PAGE.read_text()
    section = page[page.index('<section id="launcher">'):]
    section = " ".join(section[:section.index("</section>")].split())
    rows = re.findall(r"<tr>(.*?)</tr>", section)
    cells = [[html.unescape(re.sub(r"<[^>]+>", "", cell)).strip() for cell in re.findall(r"<td>(.*?)</td>", row)]
             for row in rows]
    assert cells == [
        ["", "A question from the delegate", "A long run"],
        ["macOS, launcher installed",
         "Your Controller sees it while the delegate waits, about a hundred seconds, and answers",
         "The run goes on after your Controller's command returns; your Controller comes back to it"],
        ["macOS, no launcher",
         "Your Controller sees it when the run has ended, with the command that carries the run on with your "
         "answer",
         "The run lives inside one command of your Controller's. With Claude Code, keep a task small enough to end, "
         "checks included, well inside ten minutes"],
        ["Linux, and Windows through WSL2",
         "As on macOS with no launcher",
         "As on macOS with no launcher: there is no launcher there yet"],
    ]


def test_the_page_says_a_question_is_answered_while_the_delegate_waits_only_with_the_launcher():
    assert ("Every task tells the delegate how to ask a question it cannot decide, and to wait. On a Mac with "
            "Routemark's launcher, your Controller sees the question and answers it while the delegate waits, about "
            "a hundred seconds. Without the launcher, and on Linux, your Controller sees the question when the run has "
            "ended, and the answer goes in when the task is carried on. Nobody has to guess.") in _as_read(SITE)


def test_the_quickstart_says_the_launcher_is_optional_and_where_its_table_is():
    assert ("What stays yours, in person: logging in to the delegate's harness in your own terminal (section 3), "
            "and on a Mac, typing yes to `routemark launcher install` yourself if you want the launcher. It is "
            "optional: what it changes is in the table at routemark.ai/docs.html#launcher.") in _flat(QUICKSTART)
    assert "if your Controller offers Routemark's launcher" not in _flat(QUICKSTART)


def test_the_setup_skill_says_what_the_launcher_adds_for_any_controller():
    assert ("Offer it when the user's Controller runs in a sandbox of its own and they have, or want, a sandboxed "
            "project. For any Controller on macOS it also gives a run that outlives one command, and lets the "
            "Controller see a delegate's question while the run is going: say that when the user asks about a "
            "long task or a delegate's questions, and leave the choice to them.") in _flat(SETUP)
    assert "Nothing else needs it" not in _flat(SETUP)
    assert "delegation works exactly as it always has" not in _flat(SETUP)


# --- Part D: removal and upgrade ---------------------------------------------------------------------------------

def test_the_removal_starts_with_the_launcher_and_says_what_routemark_does_not_remove():
    text = QUICKSTART.read_text()
    removal = text[text.index("## 9. Removing it"):]
    flat = " ".join(removal.split())
    assert ("On a Mac, first: ``` routemark launcher remove ``` It asks before it removes anything, and says so if "
            "no launcher was installed. Then: ``` routemark skills remove --yes ```") in flat
    assert flat.index("routemark launcher remove") < flat.index("routemark skills remove --yes") \
        < flat.index("uv tool uninstall routemark")
    assert ("Routemark removes only what it made: the delegate's harness and its login, `uv`, and the "
            "`routemark.toml` in each project stay until you remove them.") in flat


def test_the_quickstart_gives_an_upgrade_command_after_the_ordering_rule():
    flat = _flat(QUICKSTART)
    assert ("To upgrade, when no delegate is running: ``` uv tool upgrade routemark ``` (or `pipx upgrade "
            "routemark`), then `routemark skills install --yes`, then a new Controller session. If you installed "
            "a version by its number, install the new one by its number: `uv tool install --force "
            "routemark==VERSION`. On a Mac with the launcher, it restarts itself on the new version the first "
            "time a command asks it.") in flat
    assert flat.index("The ordering rule") < flat.index("To upgrade, when no delegate is running") \
        < flat.index("## 3. Get a delegate onto the machine")


# --- The by-hand path in Pi (his "C, let's do the by-hand Pi walk" and "Yes, both parts", 2026-12-04 UTC; ---------
# --- `docs/reviews/pre-pilot-2026-12-02/WORDS-7B.md`). The sample output is what his walk printed. ---------------

THE_WALKS_RUN = "20261204T032455-d77719"
THE_WALKS_TREE = "4d6227e8b86ea86dfc59b98c22bd598ab612e8dc"
WHAT_PI_PRINTED = f"""\
Run {THE_WALKS_RUN}. While it is going: `routemark progress --run {THE_WALKS_RUN}`.
Handing the task to pi (kimi-coding/k3.1-pro) in a private copy at /Users/you/.routemark/work/{THE_WALKS_RUN}.
pi finished in 51.6s. Its copy is at /Users/you/.routemark/work/{THE_WALKS_RUN}.
This attempt: ... tokens moved to the delegate and ... cache reads, as pi counted them.
Its session now stands at ... tokens. Every further step in this session sends all of that again.
pi's own figure for this attempt is 0.02. That is pi's sum from its own price list, not your bill.
By the same figure, this task so far is 0.02 over 1 attempt, and this machine's last 24 hours are 0.02 over 1 attempt.
Its last words: "..."
pi exited 0.
It did work: it reported a session, a finished step or some usage.
Its last step ended "stop" with ... output token(s).
The kept log: /Users/you/.routemark/runs/{THE_WALKS_RUN}/output.log
Session: 01a23f15-...
pi's own record of that session, read-only (Routemark prints this and never runs it; read it narrowly, never the whole export): ...

The result of run {THE_WALKS_RUN} is the tree {THE_WALKS_TREE}. Everything from here works on that tree.
"""
WHAT_THE_MERGE_PRINTED = f"""\
Recorded the review of run {THE_WALKS_RUN} on tree 4d6227e8...: pass, reviewed by by-hand/me, with 0 finding(s), as `routemark verdict` would. ...
Merging the tree 4d6227e8..., judged for run {THE_WALKS_RUN}, onto refs/heads/main in /Users/you/routemark-first.
Run {THE_WALKS_RUN} merged as bc58b09b... on refs/heads/main. What merged is the tree that was judged: 4d6227e8...
Reclaimed the working area of run {THE_WALKS_RUN}: ... Its record stays.
Tokens moved to the delegate's plan: ...
Approximate: that is what the delegate spent, counted the way the delegate's harness counts it. ...
Look at it with `git -C /Users/you/routemark-first show bc58b09b...`. The run's record stays as the track record; its working area does not.
"""


def test_the_by_hand_path_names_pi_in_every_command():
    text, flat = QUICKSTART.read_text(), _flat(QUICKSTART)
    assert "The commands name Pi and the Kimi coding plan;" in flat
    assert "(for Pi, start `pi` in your own terminal and type `/login`)" in flat
    assert "\npi 1.8.0 at /Users/you/.local/bin/pi: logins: ...\n" in text
    assert "\nroutemark try --harness pi --provider kimi-coding --model k3.1-pro\n" in text
    assert "\nPROVIDER=kimi-coding\n" in text and "\nMODEL=k3.1-pro\n" in text
    assert ('\nroutemark delegate --project "$HOME/routemark-first" --task "$HOME/routemark-first-task.txt" '
            '--harness pi --provider "$PROVIDER" --model "$MODEL"\n') in text
    for gone in ("--harness opencode", "kimi-code-plan-global", "opencode auth login", "20261001T135234"):
        assert gone not in text, gone


def test_the_by_hand_samples_are_what_the_walk_printed():
    text = QUICKSTART.read_text()
    assert "```\n" + WHAT_PI_PRINTED + "```\n" in text
    assert "```\n" + WHAT_THE_MERGE_PRINTED + "```\n" in text
    assert f"\nRUN={THE_WALKS_RUN}\n" in text and f"\nTREE={THE_WALKS_TREE}\n" in text


def test_the_quickstart_says_which_lines_carry_a_cost_figure_and_what_stands_without_one():
    assert ("Pi reports a cost figure, so two lines carry it: its own figure for the attempt (its sum from its own "
            "price list, not your bill), and the same figure for the task and for this machine's last 24 hours. "
            "Where a harness reports none, one line stands in their place: \"By the same count, this task so far "
            "is ... tokens moved to the delegate and ... cache reads over 1 attempt.\"") in _flat(QUICKSTART)


def test_the_controllers_example_names_pi_and_the_codex_line_says_what_was_measured():
    flat = _flat(QUICKSTART).replace(" > ", " ")
    assert ("Using Routemark, delegate a small task to Pi on this project: add a short \"Getting started\" section "
            "to README.md. Review the result yourself and merge it if it is clean, then tell me what it cost.") in flat
    assert ("**With Codex as the Controller**, two things to know. Codex's own sandbox stops a delegate harness "
            "writing its state and reaching the network, so start it from the project with both opened. The line "
            "below is for OpenCode as the delegate, the pair that was measured; Codex with Pi has not been: ``` "
            "codex --sandbox workspace-write") in flat


def test_the_landing_pages_check_of_a_model_names_pi_as_the_walk_ran_it():
    page = SITE.read_text()
    assert "<code>routemark try --harness pi --provider kimi-coding --model k3.1-pro</code>" in page
    assert "routemark try --harness opencode" not in page
