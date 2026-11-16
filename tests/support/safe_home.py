"""A safety net for the whole test session: the real home is never the fallback.

Every test gives itself a pretend HOME and ROUTEMARK_HOME with `monkeypatch`. But a test whose
work outlives it (a slow fake harness on a thread, say) finishes AFTER pytest has put the
environment back, and `delegate.run` ends by remembering what worked, which then lands in the
user's real `~/.routemark`. That happened on 2026-09-19.

So for the whole session, in every worker, HOME and ROUTEMARK_HOME point at a throwaway
directory BEFORE any test runs. What a test sets still wins while it runs; what it falls back to
afterwards is this, never the real thing. Anything found there is a leak: it fails a test at
the next teardown, so the test that outlived itself gets found and fixed.

**The suite itself runs inside a Controller.** A builder's shell carries `CLAUDE_CODE_SESSION_ID`, and
Codex's carries `CODEX_THREAD_ID`: the session each tells every command it starts (MEAS-7). Both are
taken out of the environment for the whole session, in every worker, so that no in-process call reads
the id of the session running the suite; a test that wants one sets it. The driver's subprocesses
never had them: their environment is the one the pretend machine builds.

**No command a test starts reaches the real team service** (the intelligence round, 2026-10-17: `delegate`
reads the organisation's briefing live). The folder `offline/` goes first on this session's `PYTHONPATH`,
which the driver carries into every command it starts, and its `sitecustomize` points the package's
service address at a loopback port where nothing listens. In this process a test that connects a machine
puts its own stand-in there (`test_organisations.local`, the senders' stand-in of TEAM-1's tests).

Loaded for every run by `-p safe_home` in pyproject.toml. Not a conftest.py on purpose: the locked
charter tests import their own `conftest` by name, and a second one would shadow it.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

_fallback: Path | None = None


def pytest_configure(config):
    global _fallback
    _fallback = Path(tempfile.mkdtemp(prefix="routemark-test-fallback-"))
    (_fallback / "home").mkdir()
    os.environ["HOME"] = str(_fallback / "home")
    os.environ["ROUTEMARK_HOME"] = str(_fallback / "state")
    for told in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID"):
        os.environ.pop(told, None)
    offline = str(Path(__file__).resolve().parent / "offline")
    os.environ["PYTHONPATH"] = os.pathsep.join([offline, *filter(None, [os.environ.get("PYTHONPATH")])])


def _leaked() -> list[str]:
    if _fallback is None:
        return []
    return sorted(str(path.relative_to(_fallback)) for path in _fallback.rglob("*") if path.is_file())


def pytest_runtest_teardown(item):
    """Checked after every test, so it shows under parallel workers too. A write that lands after its
    own test has finished is caught at the next test's teardown: the message says so."""
    leaked = _leaked()
    if leaked:
        shutil.rmtree(_fallback / "state", ignore_errors=True)
        import pytest
        pytest.fail(
            f"Something wrote outside its own pretend machine: {leaked}. Without this net it would have "
            "gone to the real ~/.routemark. It is this test or one that ran just before it on this "
            "worker: look for work that outlives its test (a thread that was not joined).", pytrace=False)


def pytest_sessionfinish(session, exitstatus):
    if _fallback is not None:
        shutil.rmtree(_fallback, ignore_errors=True)
