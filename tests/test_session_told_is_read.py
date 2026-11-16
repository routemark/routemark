"""The session a Controller told the delegating command is the one READ (MEAS-7; ROU-145's own condition).

The founder's sentence (2026-10-10): "Where the Controller told the command that delegated the task which
session it is, that session is the one read and neither rule is needed; what it told is believed only for
the Controller the command names." And the issue's condition: "a task delegated on a real machine with two
sessions of the same Controller open carries its Controller figure in `report` and in `summary --json`."

`tests/test_session_told.py` holds what is RECORDED. Recording alone left the figure blank in exactly the
shape the track is for: the merge reads the Controller's session with the two rules (by directory, then by
time), two sessions spending inside one window are `ambiguous` there, and the report keeps the merge's
ambiguity over a session recorded at delegation (the fix pass of 2026-10-09, for a session the FINDER
named; `tests/test_review_1009_1.py`). So a first attempt, and a direct run, also say that the session on
them was told (`controller_session_told`), and the merge and `direct end` read that session over the
window in place of the two rules. A session the finder named at delegation is read as it was before.

One told session is NOT read (the founder's 3 B of 2026-10-10: "keep today's refusal for that one case,
blank with a reason and no new sentence"): a Claude Code session kept for a folder above the project and
not for the project itself, which is where a subagent's parent session is kept. Its figure is absent, with
the reason the finder gives for such a session, in the same words (sections 1a and 3a).

Everything here is SYNTHETIC: session files written by the test under a throwaway HOME.
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "support"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "charter"))

import routemark_driver as routemark  # noqa: E402
from conftest import Machine  # noqa: E402

from routemark import measure, skills  # noqa: E402
from test_delegate import go, ready  # noqa: E402, F401  (fixtures)
from test_discover import machine  # noqa: E402, F401  (fixtures)
from test_project import repo  # noqa: E402, F401  (fixtures)
from test_report_claude_usage import A1, _session, _turn, home  # noqa: E402, F401
from test_session_told import CLAUDE, CODEX, ONE, THREE, TWO, _rollout, _transcript  # noqa: E402

UTC = timezone.utc
BEGAN, MERGED = "2026-09-29T10:00:00+00:00", "2026-09-29T10:30:00+00:00"


def _two_open_in_the_project(home: Path) -> tuple[Path, Path]:
    """Two Claude Code sessions recorded against the project `/p`, each with one turn inside the window."""
    one = _session(home, _turn("a1", "2026-09-29T10:05:00.000Z", output=100), name=f"{ONE}.jsonl")
    two = _session(home, _turn("b1", "2026-09-29T10:10:00.000Z", output=50), name=f"{TWO}.jsonl")
    return one, two


def _a_first_attempt(**more) -> dict:
    return {"run": A1, "project": "/p", "started": BEGAN, "ended": BEGAN, "controller": "claude-code",
            "task": {"began": BEGAN, "estimate_tokens": 1000}, "usage": {"input": 300, "output": 20},
            "merge": {"at": MERGED, "commit": "0" * 40, "branch": "refs/heads/main"}, **more}


# --- 1. at the merge: the told session over the window, in place of the two rules ---------------------


def test_two_sessions_spent_inside_the_window_and_the_one_told_is_read(home):
    one, two = _two_open_in_the_project(home)
    untold = measure._controller(Path("/p"), BEGAN, MERGED, "claude-code")
    assert untold["session"] is None and "2 session records" in " ".join(untold["notes"]), untold  # as before

    part = measure._controller(Path("/p"), BEGAN, MERGED, "claude-code", str(two))
    assert part["name"] == "claude-code" and part["session"] == str(two), part
    assert part["tokens"] == 50 and part["complete"] is True, part
    assert part["notes"] == [], part["notes"]  # nothing is said: no rule matched it, by directory or by time

    part = measure._controller(Path("/p"), BEGAN, MERGED, "claude-code", str(one))
    assert part["session"] == str(one) and part["tokens"] == 100, part


def test_a_project_recorded_against_neither_of_two_live_sessions_reads_the_one_told(home):
    """The pilot's shape: the project a copy under a temporary folder, several sessions being written."""
    project = home / "T" / "copy-of-the-project"
    project.mkdir(parents=True)
    began = datetime.now(UTC) - timedelta(minutes=5)
    one, _ = _transcript(home, ONE, spent=70), _transcript(home, TWO, spent=900)
    to = datetime.now(UTC).isoformat()
    untold = measure._controller(project, began.isoformat(), to, "claude-code")
    assert untold["session"] is None and "were being written at" in " ".join(untold["notes"]), untold

    part = measure._controller(project, began.isoformat(), to, "claude-code", str(one))
    assert part["session"] == str(one) and part["tokens"] == 70, part
    assert "matched by time" not in " ".join(part["notes"]), part["notes"]


def test_the_told_session_is_kept_in_the_words_the_first_attempt_recorded_it_in(home, tmp_path, monkeypatch):
    """A home reached through a link: the file is opened where the link leads, and the record keeps the path
    as it was recorded, the way the finder writes a session, so the report reads one session once."""
    _, two = _two_open_in_the_project(home)
    through = tmp_path / "a-link-to-the-home"
    through.symlink_to(home)
    monkeypatch.setenv("HOME", str(through))
    recorded = str(through / two.relative_to(home))
    part = measure._controller(Path("/p"), BEGAN, MERGED, "claude-code", recorded)
    assert part["session"] == recorded and part["tokens"] == 50, part


def test_a_codex_rollout_told_is_read_with_the_reader_codex_has(home):
    _rollout(home, TWO)
    where = _rollout(home, THREE)
    began = datetime.now(UTC) - timedelta(minutes=5)
    part = measure._controller(Path("/p"), began.isoformat(), datetime.now(UTC).isoformat(), "codex", str(where))
    assert part["name"] == "codex" and part["session"] == str(where), part
    assert part["tokens"] == 110, part  # the rollout's one reading falls inside the window: 100 in, 10 out


@pytest.mark.parametrize("unreadable", ["a link", "outside the Controller's folders", "gone", "another name"])
def test_a_told_session_that_cannot_be_read_leaves_the_two_rules_as_they_were(home, unreadable):
    one, two = _two_open_in_the_project(home)
    told, name = str(two), "claude-code"
    if unreadable == "a link":
        link = two.parent / f"{THREE}.jsonl"
        link.symlink_to(two)
        told = str(link)
    elif unreadable == "outside the Controller's folders":
        elsewhere = home / "elsewhere" / two.name
        elsewhere.parent.mkdir()
        shutil.copy2(two, elsewhere)
        told = str(elsewhere)
    elif unreadable == "gone":
        told = str(two.parent / "ffffffff-0000-4000-8000-000000000000.jsonl")
    else:
        name = "pi"  # not a Controller whose sessions Routemark can read
    assert measure._controller(Path("/p"), BEGAN, MERGED, name, told) == \
        measure._controller(Path("/p"), BEGAN, MERGED, name)


def test_the_merge_reads_the_session_only_where_the_record_says_it_was_told(home):
    """`controller_session` alone is what the finder named at delegation, and the merge's two rules stand
    over it as before (the fix pass of 2026-10-09). With `controller_session_told`, it is the one read."""
    _, two = _two_open_in_the_project(home)
    found = measure.account_of(A1, _a_first_attempt(controller_session=str(two)), MERGED)["controller"]
    assert found["session"] is None and "2 session records" in " ".join(found["notes"]), found

    told = measure.account_of(A1, _a_first_attempt(controller_session=str(two), controller_session_told=True),
                              MERGED)["controller"]
    assert told["session"] == str(two) and told["tokens"] == 50, told

    for not_true in ("yes", 1, None, False):
        part = measure.account_of(A1, _a_first_attempt(controller_session=str(two),
                                                       controller_session_told=not_true), MERGED)["controller"]
        assert part["session"] is None, (not_true, part)


def test_a_run_delegated_by_hand_is_charged_nothing_whatever_its_record_says_of_a_session(home):
    _, two = _two_open_in_the_project(home)
    by_hand = _a_first_attempt(controller_session=str(two), controller_session_told=True)
    del by_hand["task"]
    part = measure.account_of(A1, by_hand, MERGED)["controller"]
    assert part["session"] is None and part["tokens"] is None, part  # `_delegated_by_hand`, unchanged


# --- 1a. the one told session that is not read: Claude Code's, kept for a folder above the project ----
#
# The founder's 3 B of 2026-10-10: "keep today's refusal for that one case, blank with a reason and no
# new sentence." A Claude Code subagent's command is told its PARENT's session. Before a told session
# was read at all, the finder refused a Claude Code session kept only for a folder above the project
# (it once charged a Workflow agent in a worktree its parent's 4,139 tokens and called the figure
# complete); read as told, that session got round the refusal. So where the session a Claude Code
# Controller told is kept for a folder above the project and not for the project itself, it is not
# read, the figure is absent, and the reason is the finder's own, in the same words, built in one place.

ABOVE = ("claude-code keeps no session record for this project itself. The one it kept for {above}, a folder "
         "above it, spent inside this window, and it may be another session's (a Workflow agent's parent "
         "session is kept there, for one), so what it spent is not read.")


def _slug_of(folder) -> str:
    return "".join("-" if ch in "/." else ch for ch in str(folder))


def _kept_for(home: Path, folder, session_id: str, spent: int = 70) -> Path:
    """A Claude Code session kept for `folder`: in the folder Claude Code names for it, and saying so
    itself (`cwd`). One turn a minute ago."""
    return _transcript(home, session_id, slug=_slug_of(folder), cwd=str(folder), spent=spent)


def _a_worktree_under(home: Path) -> tuple[Path, Path]:
    """A checkout, and an agent's worktree inside it: the project of the task is the worktree."""
    checkout = home / "work" / "checkout"
    worktree = checkout / ".claude" / "worktrees" / "agent-1"
    worktree.mkdir(parents=True)
    return checkout, worktree


def _the_last_five_minutes() -> tuple[str, str]:
    now = datetime.now(UTC)
    return (now - timedelta(minutes=5)).isoformat(), now.isoformat()


def _is_absent_for_the_folder_above(part: dict, above) -> None:
    assert part["name"] == "claude-code" and part["session"] is None, part
    assert part["tokens"] is None and part["counters"] is None and part["complete"] is False, part
    assert part["notes"] == [ABOVE.format(above=above)], part["notes"]


def test_a_told_claude_code_session_kept_only_for_a_folder_above_the_project_is_not_read(home):
    checkout, worktree = _a_worktree_under(home)
    the_parents = _kept_for(home, checkout, ONE, spent=4139)
    began, to = _the_last_five_minutes()
    part = measure._controller(worktree, began, to, "claude-code", str(the_parents))
    _is_absent_for_the_folder_above(part, checkout)
    # Today's reason, in the same words: what the finder says of that session where nothing was told.
    assert part == measure._controller(worktree, began, to, "claude-code")


def test_a_told_claude_code_session_kept_for_the_project_itself_is_read_whatever_is_kept_above(home):
    checkout, worktree = _a_worktree_under(home)
    _kept_for(home, checkout, TWO, spent=900)
    its_own = _kept_for(home, worktree, ONE, spent=70)
    began, to = _the_last_five_minutes()
    part = measure._controller(worktree, began, to, "claude-code", str(its_own))
    assert part["session"] == str(its_own) and part["tokens"] == 70 and part["complete"] is True, part
    assert part["notes"] == [], part["notes"]


def test_it_is_the_session_told_that_is_asked_about_whatever_else_is_kept_for_the_project(home):
    """The rule is about the session the Controller told: kept for a folder above the project and not
    for the project itself, it is not read, whether or not the project keeps another of its own."""
    checkout, worktree = _a_worktree_under(home)
    the_parents = _kept_for(home, checkout, ONE, spent=900)
    _kept_for(home, worktree, TWO, spent=70)
    began, to = _the_last_five_minutes()
    _is_absent_for_the_folder_above(measure._controller(worktree, began, to, "claude-code", str(the_parents)),
                                    checkout)


def test_what_a_session_says_its_own_directory_was_tells_where_the_folders_name_does_not(home):
    """A space in the path: Claude Code's name for that folder is not one Routemark can spell, so the
    session is asked what its own directory was, as the finder asks it."""
    checkout = home / "my work" / "checkout"
    worktree = checkout / ".claude" / "worktrees" / "agent-1"
    worktree.mkdir(parents=True)
    the_parents = _transcript(home, ONE, slug="-a-name-not-spelt-here", cwd=str(checkout), spent=900)
    its_own = _transcript(home, TWO, slug="-another-name-not-spelt-here", cwd=str(worktree), spent=30)
    began, to = _the_last_five_minutes()
    _is_absent_for_the_folder_above(measure._controller(worktree, began, to, "claude-code", str(the_parents)),
                                    checkout)
    part = measure._controller(worktree, began, to, "claude-code", str(its_own))
    assert part["session"] == str(its_own) and part["tokens"] == 30, part


def test_a_told_session_kept_for_the_users_home_or_for_a_folder_elsewhere_is_read_as_built(home):
    """"A folder above the project" is what it always was for the finder: a folder containing the
    project, short of the user's home, which contains every project (`controller_usage._containing`).
    Everything else about a told session stays as it was built."""
    project_root = home / "work" / "app"
    project_root.mkdir(parents=True)
    in_the_home = _kept_for(home, home, ONE, spent=70)
    elsewhere = _transcript(home, TWO, spent=30)  # kept for /somewhere/else
    began, to = _the_last_five_minutes()
    for told, spent in ((in_the_home, 70), (elsewhere, 30)):
        part = measure._controller(project_root, began, to, "claude-code", str(told))
        assert part["session"] == str(told) and part["tokens"] == spent and part["notes"] == [], part


def test_a_told_codex_session_kept_for_a_folder_above_the_project_is_read_as_before(home):
    """Codex is started at a workspace root (the founder, 2026-09-22): the refusal is Claude Code's alone."""
    checkout, worktree = _a_worktree_under(home)
    where = _rollout(home, THREE, cwd=str(checkout))
    began, to = _the_last_five_minutes()
    part = measure._controller(worktree, began, to, "codex", str(where))
    assert part["name"] == "codex" and part["session"] == str(where) and part["tokens"] == 110, part
    assert "not read" not in " ".join(part["notes"]), part["notes"]


def test_the_reason_is_built_in_one_place_for_the_finder_and_for_a_told_session(home, monkeypatch):
    checkout, worktree = _a_worktree_under(home)
    the_parents = _kept_for(home, checkout, ONE)
    began, to = _the_last_five_minutes()
    monkeypatch.setattr(measure, "_kept_for_a_folder_above", lambda above: f"said in the one place of {above}")
    for told_session in (None, str(the_parents)):
        part = measure._controller(worktree, began, to, "claude-code", told_session)
        assert part["notes"] == [f"said in the one place of {checkout}"], (told_session, part["notes"])


def _begun_five_minutes_ago(project_root, **more) -> dict:
    began = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()
    return {"run": A1, "project": str(project_root), "started": began, "ended": began,
            "controller": "claude-code", "task": {"began": began, "estimate_tokens": 1000},
            "usage": {"input": 300, "output": 20}, **more}


def test_at_the_merge_and_at_direct_end_the_told_session_kept_above_gives_no_figure(home):
    checkout, worktree = _a_worktree_under(home)
    the_parents = _kept_for(home, checkout, ONE, spent=4139)
    told = {"controller_session": str(the_parents), "controller_session_told": True}
    to = datetime.now(UTC).isoformat()

    cost = measure.account_of(A1, _begun_five_minutes_ago(worktree, **told), to)
    _is_absent_for_the_folder_above(cost["controller"], checkout)
    assert cost["saved_tokens"] is None, "a figure that was not read was set against the estimate"

    began = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()
    direct = {"run": A1, "project": str(worktree), "direct": {"controller": "claude-code", "began": began},
              "started": began, **told}
    _is_absent_for_the_folder_above(measure.account_of(A1, direct, to)["controller"], checkout)

    # Kept for the project itself, the same two records carry the figure, as built.
    its_own = _kept_for(home, worktree, TWO, spent=70)
    told = {"controller_session": str(its_own), "controller_session_told": True}
    assert measure.account_of(A1, _begun_five_minutes_ago(worktree, **told), to)["controller"]["tokens"] == 70
    assert measure.account_of(A1, {**direct, **told}, to)["controller"]["tokens"] == 70


# --- 2. what a first attempt and a direct run say of the session on them ------------------------------


def test_a_first_attempt_says_its_session_was_told_only_when_it_was(ready, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    user, project_root = ready
    _transcript(user, ONE)
    slug = "".join("-" if ch in "/." else ch for ch in str(Path(project_root).resolve()))
    _transcript(user, "the-session-open-in-the-project", slug=slug, cwd=str(Path(project_root).resolve()))
    began = (datetime.now(UTC) - timedelta(hours=1)).isoformat()

    found, _ = go(ready, controller="claude-code", began=began)  # nothing told: the finder names one
    assert found["controller_session"].endswith("the-session-open-in-the-project.jsonl"), found
    assert "controller_session_told" not in found, found

    monkeypatch.setenv(CLAUDE, ONE)
    told, _ = go(ready, controller="claude-code", began=began)
    assert told["controller_session"].endswith(f"{ONE}.jsonl") and told["controller_session_told"] is True, told
    kept = json.loads((Path(user) / "state" / "runs" / told["run"] / "run.json").read_text())
    assert kept["controller_session_told"] is True

    by_hand, _ = go(ready, controller="claude-code")  # neither mark: nothing is looked for, told or not
    assert "controller_session" not in by_hand and "controller_session_told" not in by_hand, by_hand


def test_a_direct_run_says_its_session_was_told(ready, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    user, project_root = ready
    _transcript(user, ONE)
    monkeypatch.setenv(CLAUDE, ONE)
    account = measure.begin(project_root, say=lambda line: None, controller="claude-code")
    assert account["controller_session"].endswith(f"{ONE}.jsonl") and account["controller_session_told"] is True
    untold = measure.begin(project_root, say=lambda line: None, controller="codex")
    assert "controller_session" not in untold and "controller_session_told" not in untold, untold


# --- 2a. what the shipped skills say of it -------------------------------------------------------------


def _flat(path: Path) -> str:
    return " ".join(path.read_text().split())


def test_the_claude_code_skill_says_which_session_is_read():
    """And, since the founder's 3 B of 2026-10-10, the one told session that is not: "whatever other
    sessions are open." was the end of the sentence, which was untrue of a session kept above."""
    text = _flat(skills.packaged_dir() / "routemark-claude-code" / "SKILL.md")
    assert ("Claude Code tells each command it starts which session started it (`CLAUDE_CODE_SESSION_ID`), and "
            "Routemark believes that only for the Controller the command names: with your name on it, that "
            "session is the one read, whatever other sessions are open, unless it is kept for a folder above "
            "the project (a subagent's command is told its parent's): then it is not read and the figure is "
            "absent, with the reason. Told none, it finds your session by directory, else by time.") in text
    # The sentence before it is as it was (`tests/test_usability_a_skills.py`).
    assert "so only Claude Code's own sessions are read for your figure. Claude Code tells each command" in text


def test_the_codex_skill_says_which_session_is_read():
    # The night-2 rewrite (ROU-174): the how moved to REFERENCE.md's "What was measured: routemark-codex"; the
    # Codex skill keeps the rule and the order in one sentence, with the pointer.
    skill = _flat(skills.packaged_dir() / "routemark-codex" / "SKILL.md")
    assert ("your session is the one Codex tells the command, else the one found by the directory you were "
            "STARTED in, else by time, and the report's notes say which") in skill
    assert "Your session is found by the directory you were STARTED in, else by time." not in skill
    text = _flat(skills.packaged_dir() / "routemark" / "REFERENCE.md")
    assert ("**Your session is the one Codex tells the command, else it is found by the directory you were "
            "STARTED in, else by time.** Codex tells each command it starts which session started it "
            "(`CODEX_THREAD_ID`), and Routemark believes that only for the Controller the command names: with "
            "`--controller codex`, on a run that carries `--began` or `--estimate`, that session is the one read, "
            "whatever other Codex sessions are open. Told none, the two rules run. Where nothing is recorded "
            "against the project, the nearest folder containing it that has a session is read") in text
    assert "Your session is found by the directory you were STARTED in, else by time." not in text


def test_the_reference_says_it_of_delegate_and_gives_direct_begin_the_controllers_name():
    text = _flat(skills.packaged_dir() / "routemark" / "REFERENCE.md")
    assert ("Claude Code and Codex each tell every command they start which session started it, and Routemark "
            "believes that only for the Controller the command names: so with `--controller`, on a first attempt "
            "that carries `--began` or `--estimate`, that session is the one your figure is read from, whatever "
            "other sessions are open, unless it is a Claude Code session kept for a folder above the project (a "
            "subagent's command is told its parent's): then it is not read and the figure is absent, with the "
            "reason.") in text
    assert ("routemark direct begin --project <the project's directory> --kind <a short label for the kind of "
            "work> --controller <your own name>") in text
    assert ("`--controller` is your own name, as on `delegate` (`claude-code`, `codex`): with it, the session your "
            "Controller tells the command is the one the baseline is read from, unless it is a Claude Code "
            "session kept for a folder above the project, which is not read; left out, your session is found "
            "by directory, else by time.") in text


# --- 3. through the command line: the figure in `report` and in `summary --json` ----------------------


def _open_here(pretend, project_root, session_id, spent) -> Path:
    """A Claude Code session recorded against the project, one turn a minute ago."""
    root = str(Path(project_root).resolve())
    return _transcript(pretend.user_home, session_id, slug="".join("-" if ch in "/." else ch for ch in root),
                       cwd=root, spent=spent)


def _delegated_and_merged(pretend, project_root, env=None) -> str:
    done = routemark.delegate_said(pretend, project_root, env=env, controller="claude-code",
                                   began=datetime.now(UTC) - timedelta(minutes=10))
    assert done.returncode == 0, done.stdout + done.stderr
    run_id = routemark.run_id_said(done)
    judged, judgement = routemark.judge(pretend, run_id)
    assert judged.returncode == 0, judged.stdout + judged.stderr
    said, _ = routemark.verdict(pretend, run_id, "pass", tree=judgement["tree"])
    assert said.returncode == 0, said.stdout + said.stderr
    merged, _ = routemark.merge(pretend, run_id)
    assert merged.returncode == 0, merged.stdout + merged.stderr
    return run_id


@pytest.fixture
def pretend(tmp_path):
    made = Machine(tmp_path)
    made.install_fake_harness()
    return made


def test_with_two_sessions_open_in_the_project_a_task_told_its_session_carries_its_figure(pretend):
    project_root = pretend.new_repo()
    assert routemark.add_project(pretend, project_root).returncode == 0
    one = _open_here(pretend, project_root, ONE, spent=70)
    _open_here(pretend, project_root, TWO, spent=900)

    run_id = _delegated_and_merged(pretend, project_root, env={**pretend.env(), CLAUDE: ONE})

    cost = routemark.cost_of(pretend, run_id)["controller"]
    assert cost["name"] == "claude-code" and cost["session"] == str(one), cost
    assert cost["tokens"] == 70 and cost["complete"] is True, cost
    done, told = routemark.report(pretend)
    assert done.returncode == 0, done.stdout + done.stderr
    task = next(row for row in told["claude_usage"]["tasks"] if row["run"] == run_id)
    assert task["fresh"] == 70 and task["session"] == str(one) and task["controller"] == "claude-code", task
    done, document = routemark.summary(pretend)
    assert done.returncode == 0, done.stdout + done.stderr
    row = next(row for row in document["tasks"] if row["run"] == run_id)
    assert row["controller_usage"]["fresh"] == 70 and row["controller_usage"]["controller"] == "claude-code", row


def test_with_two_sessions_open_in_the_project_a_task_told_nothing_has_no_figure_as_before(pretend):
    project_root = pretend.new_repo()
    assert routemark.add_project(pretend, project_root).returncode == 0
    _open_here(pretend, project_root, ONE, spent=70)
    _open_here(pretend, project_root, TWO, spent=900)

    run_id = _delegated_and_merged(pretend, project_root)

    cost = routemark.cost_of(pretend, run_id)["controller"]
    assert cost["session"] is None and "2 session records" in " ".join(cost["notes"]), cost
    _, told = routemark.report(pretend)
    task = next(row for row in told["claude_usage"]["tasks"] if row["run"] == run_id)
    assert task["fresh"] is None and "2 session records" in " ".join(task["notes"]), task


def test_an_id_inherited_from_another_controller_gives_the_task_no_figure_of_that_session(pretend):
    """`--controller claude-code` with only Codex's variable set, naming a Claude Code file: not believed."""
    project_root = pretend.new_repo()
    assert routemark.add_project(pretend, project_root).returncode == 0
    _open_here(pretend, project_root, ONE, spent=70)
    _open_here(pretend, project_root, TWO, spent=900)

    run_id = _delegated_and_merged(pretend, project_root, env={**pretend.env(), CODEX: ONE})

    record = routemark.run_record(pretend, run_id)
    assert "controller_session" not in record and "controller_session_told" not in record, record
    assert record["cost"]["controller"]["session"] is None, record["cost"]["controller"]


def test_direct_work_told_its_session_is_the_baseline_read_from_that_session(pretend):
    project_root = pretend.new_repo()
    assert routemark.add_project(pretend, project_root).returncode == 0
    one = _open_here(pretend, project_root, ONE, spent=5)
    two = _open_here(pretend, project_root, TWO, spent=5)

    begun = routemark._run(pretend, "direct", "begin", "--project", str(project_root), "--json",
                           "--controller", "claude-code", env={**pretend.env(), CLAUDE: ONE})
    assert begun.returncode == 0, begun.stdout + begun.stderr
    run_id = json.loads(begun.stdout)["run"]
    for path, spent in ((one, 40), (two, 600)):  # both sessions spend inside the direct run's window
        with path.open("a") as session:
            session.write(json.dumps({"type": "assistant", "sessionId": path.stem,
                                      "timestamp": datetime.now(UTC).isoformat(),
                                      "message": {"id": "m2", "usage": {"input_tokens": spent, "output_tokens": 0}}})
                          + "\n")
    ended, _ = routemark.direct_end(pretend, run_id)
    assert ended.returncode == 0, ended.stdout + ended.stderr

    cost = routemark.cost_of(pretend, run_id)["controller"]
    assert cost["session"] == str(one) and cost["tokens"] == 40, cost
    _, told = routemark.report(pretend)
    (row,) = [row for row in told["claude_usage"]["direct"] if row["run"] == run_id]
    assert row["fresh"] == 40 and row["session"] == str(one), row
    assert told["claude_usage"]["baseline"]["tasks"] == 1, told["claude_usage"]["baseline"]


# --- 3a. through the command line: the told session kept for the folder above (the founder's 3 B) -----


def _a_project_inside_a_checkout(pretend) -> tuple[Path, Path]:
    """A project whose folder is inside another, and that folder: where the session told is kept. One
    level down from the pretend machine's own folder, which holds the user's home as well."""
    (pretend.tmp / "checkout").mkdir()
    project_root = pretend.new_repo("checkout/app")
    assert routemark.add_project(pretend, project_root).returncode == 0
    return (pretend.tmp / "checkout").resolve(), project_root


def test_a_task_told_a_session_kept_for_the_folder_above_has_no_figure_and_says_todays_reason(pretend):
    above, project_root = _a_project_inside_a_checkout(pretend)
    the_parents = _transcript(pretend.user_home, ONE, slug=_slug_of(above), cwd=str(above), spent=4139)

    run_id = _delegated_and_merged(pretend, project_root, env={**pretend.env(), CLAUDE: ONE})

    record = routemark.run_record(pretend, run_id)
    # What the Controller told is still a fact on the run (his 1 yes): it is the READING that is refused.
    assert record["controller_session"] == str(the_parents) and record["controller_session_told"] is True, record
    _is_absent_for_the_folder_above(record["cost"]["controller"], above)
    done, told = routemark.report(pretend)
    assert done.returncode == 0, done.stdout + done.stderr
    task = next(row for row in told["claude_usage"]["tasks"] if row["run"] == run_id)
    assert task["fresh"] is None and task["session"] is None, task
    assert f"No figure: {ABOVE.format(above=above).rstrip('.')}. Absent is not zero." in task["notes"], task["notes"]
    assert "more than one session" not in " ".join(task["notes"]), "the report names a reason that is not this one"
    done, document = routemark.summary(pretend)
    assert done.returncode == 0, done.stdout + done.stderr
    row = next(row for row in document["tasks"] if row["run"] == run_id)
    assert not (row["controller_usage"] or {}).get("fresh"), row["controller_usage"]
    assert "4139" not in done.stdout


def test_direct_work_told_a_session_kept_for_the_folder_above_has_no_figure_and_says_todays_reason(pretend):
    above, project_root = _a_project_inside_a_checkout(pretend)
    the_parents = _transcript(pretend.user_home, ONE, slug=_slug_of(above), cwd=str(above), spent=5)

    begun = routemark._run(pretend, "direct", "begin", "--project", str(project_root), "--json",
                           "--controller", "claude-code", env={**pretend.env(), CLAUDE: ONE})
    assert begun.returncode == 0, begun.stdout + begun.stderr
    run_id = json.loads(begun.stdout)["run"]
    with the_parents.open("a") as session:  # the session spends inside the direct run's window
        session.write(json.dumps({"type": "assistant", "sessionId": ONE, "timestamp": datetime.now(UTC).isoformat(),
                                  "message": {"id": "m2", "usage": {"input_tokens": 4139, "output_tokens": 0}}})
                      + "\n")
    ended, _ = routemark.direct_end(pretend, run_id)
    assert ended.returncode == 0, ended.stdout + ended.stderr

    record = routemark.run_record(pretend, run_id)
    assert record["controller_session"] == str(the_parents) and record["controller_session_told"] is True, record
    _is_absent_for_the_folder_above(record["cost"]["controller"], above)
    _, told = routemark.report(pretend)
    (row,) = [row for row in told["claude_usage"]["direct"] if row["run"] == run_id]
    assert row["fresh"] is None and row["session"] is None, row
    assert told["claude_usage"]["baseline"]["tasks"] == 0, told["claude_usage"]["baseline"]
