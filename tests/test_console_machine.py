"""CON-1 as the founder reworded it on 2026-10-07: the console's document about this machine.

"... and this machine: each harness with its version, the providers and models it lists and which of
them were used here with their track record, and each Controller with the version installed for the
terminal, the version it did its last task as, and what it started ... it asks each harness what
`routemark discover` asks, and each Controller's command for the version installed, with `--version`
and nothing else; and it holds nothing of its own".

`/api/machine` is that asking: exactly what `routemark discover --json` prints, and one entry for each
Controller `skills.controllers()` finds. Its shape was agreed first, in
`tests/fixtures/console/machine.json`, which the page is built against; the first test here ties what
the server builds to it, key for key and type for type.

Everything is SYNTHETIC. The harnesses are the suite's fakes on a pretend PATH, and a Controller's
command is a small script written here: the real `claude` and `codex` are never started, and no real
Controller's home is opened. Bounded waits are 60 seconds and assert nothing about speed (AGENTS.md).
"""

from __future__ import annotations

import ast
import inspect
import json
import shutil
import threading
from pathlib import Path

import pytest

from routemark import cli, console, discover, measure, skills, state
from routemark import harnesses as adapters

from test_console import (  # noqa: F401  (helpers and fixtures)
    SECURITY,
    ask,
    control_characters,
    every_string,
    let_in,
    page,
    serving,
    snapshot,
)
from test_discover import FAKE, install, machine  # noqa: F401  (fixtures)

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "console" / "machine.json"
ADDRESS = "/api/machine"
# A synthetic key of a shape the remover knows (the one test_console plants): never a real one.
PLANTED = "sk-" + "a1B2c3D4e5F6g7H8" * 2
BELL = "\x07"


# --- the pretend machine ----------------------------------------------------------


@pytest.fixture
def here(machine, monkeypatch):
    """The pretend machine, with no Controller's home moved by the environment the suite runs in.

    Its PATH is its own `bin` and the system's two folders, which the fakes' shell needs. A real
    Controller's command in one of those would be found, so that is checked before anything is asked.
    """
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    for command in ("claude", "codex"):
        assert shutil.which(command, path="/usr/bin:/bin") is None, \
            f"a real `{command}` is on the system path this pretend machine keeps: nothing was started"
    return machine


def a_controller(here, folder: str) -> Path:
    """A Controller's own home on the pretend machine, which is what `skills.controllers()` sees."""
    home = here / folder
    home.mkdir(exist_ok=True)
    return home


def a_command(here, name: str, said: str = "2.1.288 (Claude Code)\n", code: int = 0) -> Path:
    """A stand-in for a Controller's command on the pretend PATH. It notes every start, with its arguments."""
    (here / "bin" / f"{name}.says").write_text(said)
    command = here / "bin" / name
    command.write_text("#!/bin/sh\n"
                       'here=$(dirname "$0")\n'
                       f'printf \'%s\\n\' "$#:$*" >> "$here/{name}.calls"\n'
                       f'cat "$here/{name}.says"\n'
                       f"exit {code}\n")
    command.chmod(0o755)
    return command


def starts(here, name: str) -> list[str]:
    """How the stand-in for `name` was started, one line each: how many arguments, and what they were."""
    calls = here / "bin" / f"{name}.calls"
    return calls.read_text().splitlines() if calls.exists() else []


def a_prime_that_cannot_list(here) -> None:
    """A stand-in for `prime-agent` that answers its version and fails every other question."""
    broken = here / "bin" / "prime-agent"
    broken.write_text('#!/bin/sh\n[ "$1" = "--version" ] && { echo 0.9.8; exit 0; }\nexit 3\n')
    broken.chmod(0o755)


def everything_on_it(here) -> None:
    """A machine that shows every part of the document: two harnesses, one whose list cannot be read;
    things used here that are listed, not listed, unreadable and gone; and two Controllers, one with
    its command on the PATH and one without."""
    install(here, version="1.18.34")
    a_prime_that_cannot_list(here)
    discover.remember("opencode", "fakeprovider", "fake-model")
    discover.remember("opencode", "fakeprovider", "a-model-the-list-does-not-name")
    discover.remember("prime", "openrouter", "moonshotai/kimi-k3")
    discover.remember("aider", "openai", "gpt-5.6-sol")
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    a_command(here, "claude")


def by_name(document: dict) -> dict:
    return {entry["name"]: entry for entry in document["controllers"]}


# --- its shape is the one agreed ----------------------------------------------------


def _kind(value) -> str:
    for kind, name in ((type(None), "null"), (bool, "bool"), (int, "int"), (float, "float"), (str, "str"),
                       (list, "list"), (dict, "dict")):
        if isinstance(value, kind):
            return name
    raise AssertionError(f"not a JSON value: {value!r}")


def shape(values: list, path: str = "") -> set[tuple[str, str]]:
    """Every key a document holds and every JSON type found at it, a list's entries read together.

    `values` is everything found at one path. For a key of a dict it also says whether every dict at
    that path has it or only some, so an optional key is optional in both documents or in neither.
    """
    found = {(path, _kind(value)) for value in values}
    dicts = [value for value in values if isinstance(value, dict)]
    for key in sorted({key for one in dicts for key in one}):
        having = [one[key] for one in dicts if key in one]
        found.add((f"{path}.{key}", "in every one" if len(having) == len(dicts) else "in some"))
        found |= shape(having, f"{path}.{key}")
    entries = [entry for value in values if isinstance(value, list) for entry in value]
    if entries:
        found |= shape(entries, path + "[]")
    return found


def test_the_served_document_has_exactly_the_keys_and_types_of_the_agreed_fixture(here, page):
    everything_on_it(here)
    # A merged task, so `versions_ran` has an entry to compare (ROU-220).
    merged = state.open_home() / "runs" / "20261101T100000-aaaaaa"
    merged.mkdir(parents=True)
    (merged / "run.json").write_text(json.dumps({
        "run": merged.name, "project": str(here / "app"), "harness": "opencode", "provider": "fakeprovider",
        "model": "fake-model", "version": "1.18.33", "started": "2026-11-01T09:00:00+00:00",
        "merge": {"at": "2026-11-01T10:00:00+00:00"}}))
    with console.start() as running:
        status, _, body = ask(running, ADDRESS, cookie=let_in(running))
    assert status == 200
    served, agreed = json.loads(body), json.loads(FIXTURE.read_text())
    assert list(served) == list(agreed), "the document's own keys, in the fixture's order"
    assert shape([served]) == shape([agreed])


# --- discover: exactly what `routemark discover --json` prints --------------------------


def test_discover_is_what_routemark_discover_json_prints_and_nothing_else(here, capsys):
    everything_on_it(here)
    assert cli.main(["discover", "--json"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["harnesses"] and printed["used"], "nothing was looked at"
    assert console.machine()["discover"] == printed


def test_discover_is_handed_on_as_discover_report_gave_it(here, monkeypatch):
    """Nothing is added, cut or renamed: the document holds the very answer `discover.report` gave."""
    answer = {"harnesses": [{"name": "h", "a key this module has never heard of": 1}], "used": []}
    monkeypatch.setattr(discover, "report", lambda: answer)
    assert console.machine()["discover"] is answer


def test_a_machine_with_nothing_on_it_says_so_and_makes_nothing(here):
    told = console.machine()
    assert told["discover"] == {"harnesses": [], "used": []}
    assert told["controllers"] == [] and told["could_not_say"] == []
    assert told["now"].endswith("+00:00")
    assert not state.home().exists(), "asking about the machine made the state home"


# --- controllers ------------------------------------------------------------------------


def test_there_is_one_entry_for_each_controller_skills_finds_in_its_order(here):
    a_controller(here, ".codex")
    assert [entry["name"] for entry in console.machine()["controllers"]] == ["Codex"]
    a_controller(here, ".claude")
    told = console.machine()["controllers"]
    assert [entry["name"] for entry in told] == [who["name"] for who in skills.controllers()]
    assert [entry["name"] for entry in told] == ["Claude Code", "Codex"]
    for entry in told:
        assert list(entry) == ["name", "recorded_as", "command", "executable", "version"]


def test_a_controller_carries_the_name_its_skill_passes_and_its_commands_name(here):
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    told = by_name(console.machine())
    assert (told["Claude Code"]["recorded_as"], told["Claude Code"]["command"]) == ("claude-code", "claude")
    assert (told["Codex"]["recorded_as"], told["Codex"]["command"]) == ("codex", "codex")


def test_the_pairing_of_a_controllers_names_is_kept_in_one_place(here):
    """`skills` says what each Controller is called, the name its skill passes as `--controller` and
    its command; the console reads that and spells none of them itself. The name a record carries is
    one `measure` reads a session by and names a person's figure with, and each Controller's own
    shipped skill passes exactly it."""
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    every = skills.controllers()
    assert [who["recorded_as"] for who in every] == list(measure.WHO) == list(measure.CONTROLLERS)
    for who in every:
        passed = (skills.packaged_dir() / f"routemark-{who['recorded_as']}" / skills.SKILL_FILE).read_text()
        assert f"--controller {who['recorded_as']}" in passed, who["name"]
    spelt = {node.value for node in ast.walk(ast.parse(inspect.getsource(console)))
             if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    names = {fact for who in every for fact in (who["name"], who["recorded_as"], who["command"])}
    assert names == {"Claude Code", "claude-code", "claude", "Codex", "codex"}
    assert spelt & names == set(), "console.py spells a Controller's name itself: a second list that can drift"


def test_the_version_installed_is_the_first_line_its_command_prints_for_version(here):
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    claude = a_command(here, "claude", said="\n  2.1.288 (Claude Code)  \nsomething else it said\n")
    codex = a_command(here, "codex", said="codex-cli 0.160.0\n")
    told = by_name(console.machine())
    assert told["Claude Code"]["executable"] == str(claude)
    assert told["Claude Code"]["version"] == "2.1.288 (Claude Code)"
    assert told["Codex"]["executable"] == str(codex)
    assert told["Codex"]["version"] == "codex-cli 0.160.0", "as said: a version is a fact, never parsed (DISC-4)"


def test_a_controllers_command_is_asked_with_version_and_nothing_else(here, monkeypatch):
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    claude, codex = a_command(here, "claude"), a_command(here, "codex", said="codex-cli 0.160.0\n")
    asked = []
    asks = adapters.ask

    def noted(argv, *given, **more):
        asked.append(list(argv))
        return asks(argv, *given, **more)

    monkeypatch.setattr(adapters, "ask", noted)
    console.machine()
    assert asked == [[str(claude), "--version"], [str(codex), "--version"]], \
        "asked through `harnesses.ask`, which gives /dev/null and a timeout"
    assert starts(here, "claude") == ["1:--version"] and starts(here, "codex") == ["1:--version"]


def test_a_command_that_is_not_found_is_null_and_nothing_is_started(here):
    a_controller(here, ".claude")
    (entry,) = console.machine()["controllers"]
    assert (entry["executable"], entry["version"]) == (None, None)


def test_a_command_that_does_not_answer_has_no_version(here):
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    failing = a_command(here, "claude", said="2.1.288 (Claude Code)\n", code=3)
    silent = a_command(here, "codex", said="")
    told = console.machine()
    found = by_name(told)
    assert (found["Claude Code"]["executable"], found["Claude Code"]["version"]) == (str(failing), None)
    assert (found["Codex"]["executable"], found["Codex"]["version"]) == (str(silent), None)
    assert told["could_not_say"] == [], "a command that does not answer is null, as a harness's is"


def test_a_command_on_the_path_of_a_controller_that_is_not_here_is_never_started(here):
    """A Controller is one `skills.controllers()` finds, by its own home: its command alone is not one."""
    a_command(here, "claude")
    a_command(here, "codex")
    assert console.machine()["controllers"] == []
    assert starts(here, "claude") == [] and starts(here, "codex") == []


# --- a part that fails never takes the rest down ------------------------------------------


def test_a_machine_that_cannot_be_asked_is_null_said_and_the_controllers_stand(here, monkeypatch):
    a_controller(here, ".claude")
    a_command(here, "claude")

    def breaks():
        raise UnicodeDecodeError("utf-8", f"a harness said {PLANTED}".encode(), 0, 1, "not text")

    monkeypatch.setattr(discover, "report", breaks)
    told = console.machine()
    assert told["discover"] is None
    (line,) = told["could_not_say"]
    assert "UnicodeDecodeError" in line and "discover" in line
    assert PLANTED not in json.dumps(told) and "a harness said" not in json.dumps(told)
    assert by_name(told)["Claude Code"]["version"] == "2.1.288 (Claude Code)"


def test_controllers_that_cannot_be_found_are_an_empty_list_said_and_discover_stands(here, monkeypatch):
    install(here)

    def breaks():
        raise OSError("a home could not be looked at")

    monkeypatch.setattr(skills, "controllers", breaks)
    told = console.machine()
    assert told["controllers"] == []
    assert [entry["name"] for entry in told["discover"]["harnesses"]] == ["opencode"]
    (line,) = told["could_not_say"]
    assert "OSError" in line and "Controllers" in line and "a home could not" not in line


def test_one_command_that_cannot_be_asked_is_null_said_and_the_other_stands(here, monkeypatch):
    a_controller(here, ".claude")
    a_controller(here, ".codex")
    claude = a_command(here, "claude")
    a_command(here, "codex", said="codex-cli 0.160.0\n")
    asks = adapters.ask

    def breaks_for_one(argv, *given, **more):
        if argv[0] == str(claude):
            raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "its answer was not text")
        return asks(argv, *given, **more)

    monkeypatch.setattr(adapters, "ask", breaks_for_one)
    told = console.machine()
    found = by_name(told)
    assert found["Claude Code"]["version"] is None and found["Claude Code"]["executable"] == str(claude)
    assert found["Codex"]["version"] == "codex-cli 0.160.0"
    (line,) = told["could_not_say"]
    assert "UnicodeDecodeError" in line and "Claude Code" in line


# --- the one door out ---------------------------------------------------------------------


def test_a_credential_and_a_control_character_in_an_answer_are_dealt_with_on_the_way_out(here, page):
    """What a harness or a Controller's command prints is text somebody else chose (SAFE-4)."""
    install(here, version=f"9.9{BELL}.9 {PLANTED}")
    a_controller(here, ".claude")
    a_command(here, "claude", said=f"2.1{BELL}.288 {PLANTED}\n")
    built = json.dumps(console.machine())
    assert built.count(PLANTED) == 2 and built.count(json.dumps(BELL)[1:-1]) == 2, \
        "the answers did not reach the document, so the door was shown nothing"
    with console.start() as running:
        status, headers, body = ask(running, ADDRESS, cookie=let_in(running))
    assert status == 200 and headers["Content-Type"] == "application/json; charset=utf-8"
    assert PLANTED.encode() not in body, "a credential a command printed reached the page"
    strings = list(every_string(json.loads(body)))
    assert [text for text in strings if control_characters(text)] == []
    assert sum("9.9\\x07.9" in text for text in strings) == 1, "the harness's answer, as text"
    assert sum("2.1\\x07.288" in text for text in strings) == 1, "the Controller's answer, as text"


def test_the_machine_document_leaves_by_the_one_door(serving, monkeypatch):
    monkeypatch.setattr(console, "_now", lambda: "2026-10-07T09:00:00+00:00")
    monkeypatch.setattr(discover, "report", lambda: {"harnesses": [], "used": [f"it said {PLANTED}"]})
    status, _, body = ask(serving, ADDRESS, cookie=let_in(serving))
    assert status == 200 and body == console.out(console.machine())
    assert b"it said" in body and PLANTED.encode() not in body


# --- the same checks as every other address -------------------------------------------------


def test_it_is_behind_the_same_host_secret_and_get_checks(serving, monkeypatch):
    built = []
    monkeypatch.setattr(discover, "report", lambda: built.append(1) or {"harnesses": [], "used": []})
    assert ask(serving, ADDRESS)[0] == 403, "served without the secret"
    cookie = let_in(serving)
    assert ask(serving, ADDRESS, host="evil.example", cookie=cookie)[0] == 403
    assert ask(serving, ADDRESS, host=f"localhost:{serving.port}", cookie=cookie)[0] == 403
    assert ask(serving, ADDRESS, cookie=f"{cookie}x")[0] == 403
    for method in ("POST", "PUT", "DELETE", "HEAD"):
        status, headers, _ = ask(serving, ADDRESS, method=method, cookie=cookie)
        assert status == 405 and headers["Allow"] == "GET", method
    assert built == [], "a refused request still asked the machine"
    status, headers, _ = ask(serving, ADDRESS, cookie=cookie)
    assert status == 200 and headers["Content-Type"] == "application/json; charset=utf-8"
    for name, value in SECURITY.items():
        assert headers.get_all(name) == [value], name
    assert built == [1]


def test_it_is_one_of_the_consoles_documents_and_the_placeholder_names_it():
    assert console.DOCUMENTS[ADDRESS] is console.machine
    assert ADDRESS.encode() in console.PLACEHOLDER
    assert ADDRESS in console.__doc__


# --- it writes nothing, and keeps nothing ---------------------------------------------------


def test_nothing_is_written_anywhere_on_the_machine_or_said_while_it_is_asked(here, page, capfd):
    everything_on_it(here)
    a_command(here, "codex", said="codex-cli 0.160.0\n")
    kept = [state.home(), here / ".claude", here / ".codex"]
    before = [snapshot(root) for root in kept]
    names = sorted(path.name for path in here.iterdir())
    capfd.readouterr()
    with console.start() as running:
        cookie = let_in(running)
        for _ in range(2):
            assert ask(running, ADDRESS, cookie=cookie)[0] == 200
    assert starts(here, "claude") and starts(here, "codex"), "nothing was asked, so nothing was looked at"
    assert [snapshot(root) for root in kept] == before, "asking about the machine wrote something"
    assert sorted(path.name for path in here.iterdir()) == names, "something new is in the user's home"
    said = capfd.readouterr()
    assert (said.out, said.err) == ("", ""), "what a command printed reached the console's own terminal"


def test_a_missing_home_stays_missing(here, page):
    install(here)
    a_controller(here, ".claude")
    a_command(here, "claude")
    assert not state.home().exists()
    with console.start() as running:
        status, _, body = ask(running, ADDRESS, cookie=let_in(running))
    assert status == 200
    served = json.loads(body)
    assert [entry["name"] for entry in served["discover"]["harnesses"]] == ["opencode"]
    assert served["discover"]["used"] == []
    assert not state.home().exists(), "the console made the state home"
    assert not (here / ".claude" / skills.SKILLS).exists()


def test_every_request_asks_the_machine_again(serving, monkeypatch):
    """Nothing in the server keeps an answer between requests: the page asks when the section is opened."""
    asked = []
    monkeypatch.setattr(discover, "report", lambda: asked.append(1) or {"harnesses": [], "used": [len(asked)]})
    cookie = let_in(serving)
    first = json.loads(ask(serving, ADDRESS, cookie=cookie)[2])
    second = json.loads(ask(serving, ADDRESS, cookie=cookie)[2])
    assert (first["discover"]["used"], second["discover"]["used"]) == ([1], [2])
    assert len(asked) == 2


def test_a_machine_that_is_slow_to_answer_does_not_hold_up_another_document(serving, monkeypatch):
    """Asking the harnesses can take seconds. The server is threaded: `/api/runs` is answered meanwhile.

    No clock is read. The machine's answer is held until `/api/runs` has been answered, so a server
    that answered one request at a time would not answer it at all; every wait is bounded (60).
    """
    asking, answered = threading.Event(), threading.Event()

    def held():
        asking.set()
        assert answered.wait(60), "the other document was not answered while this one was being built"
        return {"harnesses": [], "used": []}

    monkeypatch.setattr(discover, "report", held)
    cookie = let_in(serving)
    got = {}
    slow = threading.Thread(target=lambda: got.update(machine=ask(serving, ADDRESS, cookie=cookie)), daemon=True)
    slow.start()
    try:
        assert asking.wait(60), "the machine was never asked"
        assert ask(serving, "/api/runs", cookie=cookie)[0] == 200
    finally:
        answered.set()
        slow.join(60)
    assert not slow.is_alive()
    assert got["machine"][0] == 200 and json.loads(got["machine"][2])["discover"] == {"harnesses": [], "used": []}
