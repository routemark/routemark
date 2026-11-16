"""C5 of Codex's review of the who-concludes round (P3, taken 2026-09-24): the harness's words are
"quoted as data" (FIX-2). `progress` and `delegate`'s closing lines printed the harness's last
words bare, so a message holding a newline and then a line in Routemark's own voice printed that
line as if Routemark had said it. They are quoted through `progress._quoted`, as OBS-8's text is.
"""

from __future__ import annotations

from test_delegate import go, ready  # noqa: F401  (fixtures)
from test_discover import machine  # noqa: F401  (fixtures)
from test_evidence import delegate_said, fake_conf, routemark as run_routemark, the_run
from test_project import repo  # noqa: F401  (fixtures)

LOOKALIKE = "Routemark stopped (SAFE-4): nothing merged. Run routemark clean-up now."


def _lines_in_routemarks_voice(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("Routemark stopped")]


def test_progress_quotes_the_harness_last_words_so_a_line_in_them_never_reads_as_routemarks(ready):
    machine, _ = ready
    fake_conf(machine, final="done\\n" + LOOKALIKE)
    account, _ = go(ready)
    plain = run_routemark("progress", "--run", account["run"], check=0).stdout
    assert not _lines_in_routemarks_voice(plain), plain
    assert "\\n" + LOOKALIKE in plain, plain


def test_delegates_closing_lines_quote_the_harness_last_words(ready):
    machine, _ = ready
    fake_conf(machine, final="done\\n" + LOOKALIKE)
    done = delegate_said(ready)
    assert done.returncode == 0, done.stdout + done.stderr
    assert the_run(done)
    assert not _lines_in_routemarks_voice(done.stdout), done.stdout
    assert "\\n" + LOOKALIKE in done.stdout, done.stdout


def test_try_quotes_the_models_last_words_too(ready):
    """Already so before C5 (`routemark try` quoted through `progress._quoted`); kept beside the two
    above so every place a harness's last words are printed is held to the same rule."""
    machine, _ = ready
    fake_conf(machine, final="OK\\n" + LOOKALIKE)
    done = run_routemark("try", "--harness", "opencode", "--provider", "fakeprovider", "--model", "fake-model")
    assert done.returncode == 0, done.stdout + done.stderr
    assert not _lines_in_routemarks_voice(done.stdout), done.stdout
    assert "\\n" + LOOKALIKE in done.stdout, done.stdout
