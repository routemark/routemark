"""SAFE-1, SAFE-2, SAFE-3 and OBS-6 on an image project (ROU-200, the image round's track I, item 10).

The founder's decisions this holds, in his words: "the container's own boundaries are the fence; Routemark's
self-check runs INSIDE a throwaway container from the image before work ...; only the run's copy mounted
read-write" (4 A of 2026-10-29); "the run does not start; SAFE-3's existing stop reworded to cover a missing
runtime or image, with the member's exact step" (6 A); "the self-check reads a known file of the copy from inside
and compares it with the outside; not visible is an unmet floor" (3 A of 2026-10-30); "`routemark stop` on an image
run also stops the container by name" (4 A); "what goes in is the rig's list and nothing else: the copy and the
private home read-write; the settings directory (the service file masked) read-only; the model catalogue does not go
in (2026-11-13), so inside the harness has its own list of models, not the machine's file; each `readable` folder
read-only at its own path; the pass in the key's variable; the proxy's name. The login store never" (5 A).

Driven as a user drives Routemark, through its command line where a separate process can show it, against the fake
harness and the fake runtime (`tests/fakes/bin/docker`), which keeps what each container was GIVEN: its mounts and
its variables. What is held is what goes in, because that is Routemark's whole part of this fence; what a real
container then does with it is the runtime's, measured on this Mac (`docs/reviews/image-experiment-2026-10-30/
RESULTS.md`) and checked by the self-check before every run. A test that needs the REAL runtime skips where none
answers. A green suite against the fake proves nothing about the real one.

Written with its module, in `tests/guarantees/` until the founder accepts it. Each test was run with the mechanism
it is named for taken out and watched to fail on its own assertion; `tests/support/guarantee_mutations.py` holds
those breaks. Every key here is synthetic, made in the test.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "support"))  # the command line's shape, unlocked
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the pretend machine, the founder's

import routemark_driver as routemark  # noqa: E402
from conftest import Machine, machine  # noqa: E402,F401  (fixture)

assert Machine  # the pretend machine is the charter tests', not a second one

FAKE_RUNTIME = REPO / "tests" / "fakes" / "bin" / "docker"
AN_ID = "sha256:" + "5e" * 32
A_LEADS = "registry.example/team/dev@sha256:" + "cd" * 32
WITHIN = 90


def a_synthetic_key() -> str:
    return "sk-" + secrets.token_hex(24)


def the_runtime(machine, images=((A_LEADS, AN_ID),), **settings) -> None:
    shutil.copy2(FAKE_RUNTIME, machine.bin / "docker")
    (machine.bin / "docker.images").write_text("".join(f"{ref} {identity}\n" for ref, identity in images))
    (machine.bin / "docker.conf").write_text("".join(f"{name}={value}\n" for name, value in settings.items()))


def an_image_project(machine, name="imaged", readable=()) -> Path:
    repo = machine.new_repo(name)
    added = routemark.add_project(machine, repo, containment="image")
    assert added.returncode == 0, added.stdout + added.stderr
    path = repo / "routemark.toml"
    text = path.read_text().replace('recipe = ""', f'name = "{A_LEADS}"')
    if readable:
        text = text.replace("data_policy = ", f"readable = {json.dumps([str(one) for one in readable])}\ndata_policy = ")
    path.write_text(text)
    return repo


def the_container(machine, run_id) -> str:
    return f"routemark-{run_id}"


def what_went_in(machine, run_id) -> tuple[list[tuple[str, str, str]], str]:
    """(each mount as `SRC DST MODE`, the container's variables) as the fake runtime kept them for the run."""
    kept = machine.bin / "docker.d"
    mounts = [tuple(line.split(" ")) for line in (kept / f"{the_container(machine, run_id)}.mounts").read_text()
              .splitlines()]
    return mounts, (kept / f"{the_container(machine, run_id)}.env").read_text()


def the_calls(machine) -> list[list[str]]:
    held = machine.bin / "docker.calls"
    return [call.split("\037")[:-1] for call in held.read_text().split("\036") if call] if held.exists() else []


def nothing_was_started(machine) -> None:
    assert not [call for call in the_calls(machine) if call[:1] == ["run"] and "-i" in call], "the harness started"
    assert not machine.harness_log(), "the harness ran"


# --- SAFE-1: what goes in -------------------------------------------------------------------------------------


def test_safe_1_the_key_is_in_no_variable_inside_the_container_only_the_pass(machine, monkeypatch):
    """The proxy carries this provider's key (a way taught here, in this process); the key is exported under its
    own variable and under another; the container holds the pass under the first and the key under neither."""
    from routemark.harnesses import opencode

    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    key = a_synthetic_key()
    way = {"variable": "FAKEPROVIDER_API_KEY", "upstream": "https://api.fake.example", "header": "Authorization",
           "prefix": "Bearer ", "path": "/v1", "file": ".config/fake/models.json", "taken_first": [],
           "text": lambda address: json.dumps({"baseURL": address})}
    monkeypatch.setattr(opencode, "through_the_proxy", lambda provider: way if provider == "fakeprovider" else None,
                        raising=False)
    env = {**machine.env(), "FAKEPROVIDER_API_KEY": key, "ANOTHER_API_KEY": key}
    with routemark.in_this_process():
        done, account = routemark.delegate(machine, repo, env=env)
    assert account, f"a witness: the run left no account: {done.stdout}{done.stderr}"
    _, given = what_went_in(machine, account["run"])
    assert key not in given, f"the key went into the container: {given}"
    passed = dict(line.split("=", 1) for line in given.splitlines() if "=" in line)
    assert passed.get("FAKEPROVIDER_API_KEY", "").startswith("sk-rm-"), (
        f"the container was not given the pass where the key would be: {given}")
    assert done.returncode == 0, f"a witness: the run did not finish: {done.stdout}{done.stderr}"


def test_safe_1_the_login_store_is_never_mounted(machine):
    """The harness names a login file (OpenCode 1.x's shape): a sandboxed run would read it; an image run never
    mounts it (2 A of 2026-10-29: "no login file ever")."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    login = machine.user_home / ".local" / "share" / "opencode" / "auth.json"
    login.parent.mkdir(parents=True)
    login.write_text('{"fakeprovider": {"type": "api", "key": "PLACEHOLDER"}}\n')
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert (str(settings), "/home/delegate/.config/opencode", "ro") in mounts, (
        f"a witness: the harness's own settings did not go in: {mounts}")
    assert not [mount for mount in mounts if str(login.parent) in mount[0] or "auth" in mount[0]], (
        f"the login store was mounted: {mounts}")


def test_safe_1_the_model_catalogue_does_not_go_in_and_the_settings_still_do(machine):
    """The founder's "A, take it out" of 2026-11-13 (ROU-209): the catalogue file on this machine does not go into
    an image run, so what is inside is decided by the image alone. Measured that day: a harness inside a container
    takes that file in place of its build's own list, and a file a newer build wrote is one an older build in the
    image cannot read. The settings directory still goes in read-only, named by its variable."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True)
    catalogue = machine.user_home / ".cache" / "opencode" / "models.json"
    catalogue.parent.mkdir(parents=True)
    catalogue.write_text('{"a-provider": {"id": "a-provider", "models": {"a-model": {"id": "a-model"}}}}\n')
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, variables = what_went_in(machine, account["run"])
    assert (str(settings), "/home/delegate/.config/opencode", "ro") in mounts, (
        f"a witness: the harness's own settings did not go in: {mounts}")
    assert "OPENCODE_CONFIG_DIR=/home/delegate/.config/opencode" in variables.splitlines(), (
        f"a witness: the settings directory's variable was not set inside: {variables}")
    assert not [mount for mount in mounts if "models.json" in mount[0] or "models.json" in mount[1]], (
        f"the model catalogue went into the container: {mounts}")
    assert "OPENCODE_MODELS_PATH" not in variables, f"the model catalogue was named inside: {variables}"
    said = done.stdout + done.stderr
    (line,) = [one for one in said.splitlines() if one.startswith("Image: ")]
    own = line[line.index("the harness's own files read-only ("):]
    own = own[:own.index(")")]
    assert str(settings) in own, f"a witness: the start line did not name the settings directory: {line}"
    assert str(catalogue) not in line, f"the start line says the model catalogue went in: {line}"


def test_safe_1_a_login_under_a_settings_folder_is_masked_inside(machine):
    """The harness keeps its data and its settings in ONE folder (OpenCode with `XDG_DATA_HOME` and
    `XDG_CONFIG_HOME` set to the same place), so its login file lies under the settings folder that goes in
    read-only: the login is masked there with an empty read-only file, as the service file is (2 A of 2026-10-29:
    "no login file ever"). The login here is a harmless marker; only where it is mounted is looked at."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    together = machine.user_home / "one-place"
    login = together / "opencode" / "auth.json"
    login.parent.mkdir(parents=True)
    login.write_text("a marker standing for a login file, nothing in it\n")
    env = {**machine.env(), "XDG_DATA_HOME": str(together), "XDG_CONFIG_HOME": str(together)}
    done, account = routemark.delegate(machine, repo, env=env)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    inside = "/home/delegate/one-place/opencode/auth.json"
    assert (str(login.parent), "/home/delegate/one-place/opencode", "ro") in mounts, (
        f"a witness: the settings folder holding the login did not go in: {mounts}")
    kept = json.loads((machine.state / "runs" / account["run"] / "image.json").read_text())
    assert inside in kept["masked"] and ("/dev/null", inside, "ro") in mounts, (
        f"the login under the settings folder was not masked inside: {mounts}")


def test_safe_1_a_login_under_a_settings_folder_reached_through_a_link_is_masked_inside(machine):
    """The same hole spelt another way (Codex's re-check of the fix): `XDG_DATA_HOME` is a link to the folder
    `XDG_CONFIG_HOME` names, so the harness names its login through the link and its settings through the real
    folder. Compared as the paths really are, the login is under the settings that go in, and it is masked where it
    lands inside: the settings mount's place plus the login's own name. The login here is a harmless marker."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    real = machine.user_home / "one-place"
    alias = machine.user_home / "another-name"
    login = real / "opencode" / "auth.json"
    login.parent.mkdir(parents=True)
    login.write_text("a marker standing for a login file, nothing in it\n")
    alias.symlink_to(real)
    env = {**machine.env(), "XDG_DATA_HOME": str(alias), "XDG_CONFIG_HOME": str(real)}
    done, account = routemark.delegate(machine, repo, env=env)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    settings = [mount for mount in mounts if mount[0] == str(login.parent) and mount[2] == "ro"]
    assert settings, f"a witness: the settings folder holding the login did not go in: {mounts}"
    inside = settings[0][1] + "/auth.json"
    kept = json.loads((machine.state / "runs" / account["run"] / "image.json").read_text())
    assert inside in kept["masked"] and ("/dev/null", inside, "ro") in mounts, (
        f"the login under the settings folder, named through a link, was not masked inside: {mounts}")


def test_safe_1_the_service_file_is_masked_when_it_is_there_and_said_unmasked_when_it_is_not(machine):
    """A real dry run (2026-10-31): masking an ABSENT file under a read-only settings mount is a mount point the
    runtime cannot create inside it, and the container does not start. So a file is masked only when it is on this
    machine at launch; one that is not is not mounted, kept as unmasked, and said at the start. With it there, the
    mask is as before. The service file here is a harmless marker; only where it is mounted is looked at."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True)
    inside = "/home/delegate/.config/opencode/service.json"
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, (
        f"an absent service file was masked under the read-only settings, so no container started: "
        f"{done.stdout}{done.stderr}")
    mounts, _ = what_went_in(machine, account["run"])
    kept = json.loads((machine.state / "runs" / account["run"] / "image.json").read_text())
    assert ("/dev/null", inside, "ro") not in mounts and inside not in kept["masked"], (
        f"an absent service file was masked under the read-only settings: {mounts}")
    assert kept.get("unmasked") == [inside], f"the absent service file was not kept as unmasked: {kept}"
    assert (f"The harness's file {inside} inside the container, which Routemark masks when it is there, was not on "
            "this machine when this run started, so nothing masks it: made during the run, it would be readable "
            "inside.") in done.stdout + done.stderr, (
        f"the absent service file was not said at the start: {done.stdout}{done.stderr}")
    (settings / "service.json").write_text("a marker standing for the service's file\n")
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert ("/dev/null", inside, "ro") in mounts, f"a witness: the service file there was not masked: {mounts}"


# --- SAFE-1: a key the harness's settings name (the founder's K1 of 2026-11-10: "A, mask it") -------------------


def a_key_file_named_in_the_settings(machine) -> tuple[Path, str]:
    """OpenCode's settings name a provider's key as `{file:~/...}`, beside a key file holding a real key's shape: the
    path a Controller took on 2026-11-08 to get round a missing proxy way."""
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True)
    key, key_file = a_synthetic_key(), settings / "ollama-cloud.key"
    key_file.write_text(key + "\n")
    (settings / "opencode.json").write_text(json.dumps({"provider": {"ollama-cloud": {"options": {
        "apiKey": "{file:~/.config/opencode/ollama-cloud.key}"}}}}))
    return key_file, key


def nowhere_kept_or_said(machine, done, key) -> list[str]:
    """Every printed line and every file under the state home that carries the key's value."""
    found = [name for name, text in (("stdout", done.stdout), ("stderr", done.stderr)) if key in text]
    return found + [str(path) for path in machine.state.rglob("*")
                    if path.is_file() and not path.is_symlink() and key.encode() in path.read_bytes()]


def test_safe_1_a_key_file_the_settings_name_is_masked_inside(machine):
    """The settings directory goes in read-only, and the key file its own settings name goes in masked: an empty
    read-only file at the key file's place inside, as the service file is masked (measured: OpenCode then starts and
    sends no key, MEASURE-K1.md)."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    a_key_file_named_in_the_settings(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert (str(machine.user_home / ".config" / "opencode"), "/home/delegate/.config/opencode", "ro") in mounts, (
        f"a witness: the harness's own settings did not go in: {mounts}")
    assert ("/dev/null", "/home/delegate/.config/opencode/ollama-cloud.key", "ro") in mounts, (
        f"the key file the settings name was not masked inside: {mounts}")


def test_safe_1_a_key_file_two_mounts_carry_is_masked_at_both_places_inside(machine):
    """Codex's review of the key round (finding 1): the settings folder goes in under the private home, and the
    project ALSO lists it as `readable`, so a second mount carries it in at its own path. The key file is masked at
    every place a mount carries it, never the first alone; the start line names it once."""
    machine.install_fake_harness()
    the_runtime(machine)
    settings = machine.user_home / ".config" / "opencode"
    repo = an_image_project(machine, readable=[settings])
    key_file, key = a_key_file_named_in_the_settings(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert (str(settings), str(settings), "ro") in mounts, (
        f"a witness: the settings folder did not go in a second time as readable: {mounts}")
    places = ["/home/delegate/.config/opencode/ollama-cloud.key", str(key_file)]
    assert all(("/dev/null", place, "ro") in mounts for place in places), (
        f"the key file two mounts carry was not masked at every place inside: {mounts}")
    said = done.stdout + done.stderr
    assert said.count(f"a key file, {key_file};") == 1, f"the key file was not named once: {said}"
    assert not nowhere_kept_or_said(machine, done, key), nowhere_kept_or_said(machine, done, key)


def test_safe_1_the_start_line_names_the_key_file_and_never_its_contents(machine):
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    key_file, key = a_key_file_named_in_the_settings(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    assert (f"As your settings stood when this run started, they name a key file, {key_file}; it stays on this "
            "machine and is not readable inside."
            in done.stdout + done.stderr), f"the start line did not name the key file: {done.stdout}{done.stderr}"
    assert not nowhere_kept_or_said(machine, done, key), (
        f"the key file's contents were said or kept: {nowhere_kept_or_said(machine, done, key)}")


def test_safe_1_a_key_typed_into_the_settings_is_said_left_out_and_its_value_is_in_no_line(machine):
    """A key written into the settings file itself is left out of the copy that goes in (the founder's "C: keep them
    out" of 2026-11-13, which replaces the K1 clause that it went in): the start line says so, by the provider's name,
    and the value is in no line and kept nowhere (the copy is under the state home, and holds no value)."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True)
    key = a_synthetic_key()
    (settings / "opencode.json").write_text(json.dumps({"provider": {"ollama-cloud": {"options": {"apiKey": key}}}}))
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    assert ("Your settings hold a key for the provider ollama-cloud as written text: it is not inside, "
            "and your own file is untouched.") in done.stdout + done.stderr, (
        f"the key in the settings was not said as left out: {done.stdout}{done.stderr}")
    assert not nowhere_kept_or_said(machine, done, key), (
        f"the key's value was said or kept: {nowhere_kept_or_said(machine, done, key)}")


def test_safe_1_an_mcp_servers_values_typed_into_the_settings_are_said_left_out_and_in_no_line(machine):
    """An MCP server's header or environment value written into the settings file is left out of the copy that goes
    in (the founder's "C: keep them out" of 2026-11-13, which replaces his Q1 A of 2026-11-12, "A, say them"). The
    start line says so in one sentence, by the server's name; the value, and the header's or the variable's name, are
    in no line and kept nowhere.

    One server holds its value in a header and one in its environment, so each half is held by this test (Codex's
    finding 1 of the MCP values round: with a header alone, the environment half could go and this still passed)."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True)
    in_a_header, in_the_environment = a_synthetic_key(), a_synthetic_key()
    assert in_a_header != in_the_environment
    (settings / "opencode.json").write_text(json.dumps({"mcp": {
        "search": {"type": "remote", "url": "https://mcp.example/v1", "headers": {"x-search-key": in_a_header}},
        "files": {"type": "local", "command": ["files-server"],
                  "environment": {"FILES_SERVER_TOKEN": in_the_environment}}}}))
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    assert ("Your settings hold values as written text in the headers or environment of 2 MCP servers (search, "
            "files): those values are not inside, so a server that needs one of them may not work "
            "there.") in done.stdout + done.stderr, (
        f"the MCP servers' values in the settings were not said as left out: {done.stdout}{done.stderr}")
    for name in ("x-search-key", "FILES_SERVER_TOKEN"):
        assert name not in done.stdout + done.stderr, done.stdout + done.stderr
    for value in (in_a_header, in_the_environment):
        assert not nowhere_kept_or_said(machine, done, value), (
            f"an MCP server's value was said or kept: {nowhere_kept_or_said(machine, done, value)}")


# --- SAFE-1: the settings go in as a copy, the rest of their folder as empty (ROU-213) ----------------------------
#
# The founder's decisions of 2026-11-13 and 2026-11-14 (`docs/requirements.md`, rows 2 to 5): "C: keep them out" (the
# container gets a copy of the settings with the typed values taken out, the user's own file untouched); "B: mask the
# rest" (the adapter names the files the harness reads at the top of its settings folder, every other file there reads
# as empty inside, sub-folders as they are); "A: it fits" (the copy is Routemark's own file, kept with the run); "B:
# mask it whole" (a settings file Routemark cannot read to its shape reads as empty inside). What is held is what each
# place inside is GIVEN: the one file mounted there, read on this machine.


def typed_settings(machine) -> tuple[Path, list[str]]:
    """OpenCode's settings with a provider's key typed in, an MCP server's header and another's environment value
    typed in, and a reference and a setting that stay."""
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True, exist_ok=True)
    values = [a_synthetic_key(), a_synthetic_key(), a_synthetic_key()]
    (settings / "opencode.json").write_text(json.dumps({
        "model": "ollama-cloud/glm-5.3",
        "provider": {"ollama-cloud": {"options": {"apiKey": values[0]}}},
        "mcp": {"search": {"type": "remote", "url": "https://mcp.example/v1", "headers": {"x-search-key": values[1]}},
                "files": {"type": "local", "command": ["files-server"],
                          "environment": {"FILES_SERVER_TOKEN": values[2], "FILES_FROM": "{env:FILES_FROM}"}}}}))
    return settings, values


def given_at(mounts, place) -> list[str]:
    """What each mount at `place` inside carries from this machine (its source), read-only ones only."""
    return [source for source, inside, mode in mounts if inside == place and mode == "ro"]


def a_copy_without_the_values_is_at(mounts, place, users_file: Path, values) -> None:
    given = given_at(mounts, place)
    assert given, f"nothing is laid over the settings file at {place}, so the user's own file shows there: {mounts}"
    (source,) = given
    assert source != "/dev/null", f"the settings file was masked at {place}, not given its copy: {mounts}"
    assert Path(source).resolve() != users_file.resolve(), f"the user's own settings file went in at {place}"
    held = Path(source).read_text()
    assert not [value for value in values if value in held], f"a typed value is in the file mounted at {place}"
    assert json.loads(held).get("model") == "ollama-cloud/glm-5.3", f"a witness: the copy lost the settings: {held}"


def test_safe_1_a_typed_key_and_an_mcp_value_are_in_no_file_mounted_at_the_settings_place(machine):
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    settings, values = typed_settings(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert (str(settings), "/home/delegate/.config/opencode", "ro") in mounts, (
        f"a witness: the harness's own settings did not go in: {mounts}")
    a_copy_without_the_values_is_at(mounts, "/home/delegate/.config/opencode/opencode.json",
                                    settings / "opencode.json", values)
    for value in values:
        assert not nowhere_kept_or_said(machine, done, value), nowhere_kept_or_said(machine, done, value)


def test_safe_1_the_settings_copy_is_laid_at_every_place_a_mount_carries_the_settings(machine):
    """The settings folder goes in under the private home, and the project ALSO lists it as `readable`: the copy is
    laid at both places (Codex's finding 1 of the key round, for the mask, holds for the copy too)."""
    machine.install_fake_harness()
    the_runtime(machine)
    settings = machine.user_home / ".config" / "opencode"
    repo = an_image_project(machine, readable=[settings])
    settings, values = typed_settings(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert (str(settings), str(settings), "ro") in mounts, (
        f"a witness: the settings folder did not go in a second time as readable: {mounts}")
    for place in ("/home/delegate/.config/opencode/opencode.json", str(settings / "opencode.json")):
        a_copy_without_the_values_is_at(mounts, place, settings / "opencode.json", values)


def test_safe_1_a_backup_of_the_settings_beside_them_reads_as_empty_at_every_place(machine):
    """What both of the founder's Macs hold (MEASURE.md): a backup of the settings beside them, with the same typed
    values. It reads as empty at every place a mount carries it, and the start line names it."""
    machine.install_fake_harness()
    the_runtime(machine)
    settings = machine.user_home / ".config" / "opencode"
    repo = an_image_project(machine, readable=[settings])
    settings, _ = typed_settings(machine)
    backup = settings / "opencode.json.bak-20261101"
    backup.write_bytes((settings / "opencode.json").read_bytes())
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    for place in (f"/home/delegate/.config/opencode/{backup.name}", str(backup)):
        assert given_at(mounts, place) == ["/dev/null"], f"the backup of the settings is readable at {place}: {mounts}"
    assert (f"Every other file at the top of {settings} reads as empty inside ({backup.name}): opencode reads none "
            "of them there.") in done.stdout + done.stderr, (
        f"the backup masked was not said at the start: {done.stdout}{done.stderr}")


def test_safe_1_a_settings_file_that_cannot_be_read_is_masked_whole(machine):
    """The founder's "B: mask it whole" of 2026-11-14: a settings file Routemark cannot read to its shape (here, not
    JSON) goes in as an empty file at every place, its typed text with it, and the start line names it."""
    machine.install_fake_harness()
    the_runtime(machine)
    settings = machine.user_home / ".config" / "opencode"
    repo = an_image_project(machine, readable=[settings])
    settings.mkdir(parents=True)
    key = a_synthetic_key()
    broken = settings / "opencode.json"
    broken.write_text('{"provider": {"ollama-cloud": {"options": {"apiKey": "' + key + '"}}},,')
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    for place in ("/home/delegate/.config/opencode/opencode.json", str(broken)):
        assert given_at(mounts, place) == ["/dev/null"], f"a settings file not read was not masked at {place}: {mounts}"
    assert (f"Routemark could not read {broken} to its shape, so it is not readable inside: the harness "
            "there runs without it.") in done.stdout + done.stderr, done.stdout + done.stderr
    assert not nowhere_kept_or_said(machine, done, key), nowhere_kept_or_said(machine, done, key)


def test_safe_1_agents_md_and_a_sub_folder_go_in_as_they_are(machine):
    """The adapter's list (measured: OpenCode reads its settings files and `AGENTS.md` at the top of the folder) goes
    in as it is, and so does every folder there: nothing is mounted over them."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    settings, _ = typed_settings(machine)
    (settings / "AGENTS.md").write_text("the user's own rules for every agent\n")
    (settings / "skills").mkdir()
    (settings / "skills" / "a-skill.md").write_text("a skill of the user's\n")
    (settings / "notes.txt").write_text("a note of the user's\n")
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert given_at(mounts, "/home/delegate/.config/opencode/notes.txt") == ["/dev/null"], (
        f"a witness: the other files at the folder's top were not masked: {mounts}")
    for name in ("AGENTS.md", "skills", "skills/a-skill.md"):
        assert not [mount for mount in mounts if mount[1] == f"/home/delegate/.config/opencode/{name}"], (
            f"{name}, which the harness reads, did not go in as it is: {mounts}")


def test_safe_1_the_users_settings_file_is_byte_for_byte_what_it_was(machine):
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    settings, _ = typed_settings(machine)
    (settings / "opencode.json").write_text((settings / "opencode.json").read_text().replace(", ", ",\n  "))
    before = (settings / "opencode.json").read_bytes()
    named = (settings / "opencode.json").stat()
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    assert given_at(mounts, "/home/delegate/.config/opencode/opencode.json"), (
        f"a witness: no copy went in for the settings file: {mounts}")
    after = (settings / "opencode.json").stat()
    assert (settings / "opencode.json").read_bytes() == before and after.st_ino == named.st_ino, (
        "the user's own settings file was written")


def test_safe_1_the_launchers_child_mounts_the_same_settings_copy(machine):
    """Where the launcher (DELEG-10) starts the run, its child reads the fence back from beside the record (`kept`) and
    mounts the same copy at the settings file's place, derived from the box and the run id. The launcher is its own
    `serve`, started by hand against a short scratch home and stopped by its pid; nothing is registered."""
    import tempfile

    from scratch import SHORT

    (SHORT / "rm-s1").mkdir(exist_ok=True)
    short = Machine(Path(tempfile.mkdtemp(prefix="t", dir=SHORT / "rm-s1")))
    try:
        short.install_fake_harness()
        the_runtime(short)
        repo = an_image_project(short)
        settings, values = typed_settings(short)
        with routemark.the_launcher_serving(short):
            done, account = routemark.delegate(short, repo)
        said = (short.tmp / "launcher-said.log").read_text()
        assert done.returncode == 0 and account, done.stdout + done.stderr
        assert "checked the container of run" in said, f"a witness: the launcher made no fence check: {said}"
        mounts, _ = what_went_in(short, account["run"])
        a_copy_without_the_values_is_at(mounts, "/home/delegate/.config/opencode/opencode.json",
                                        settings / "opencode.json", values)
    finally:
        routemark.nothing_of_the_fakes_goes_on(short)
        shutil.rmtree(short.tmp, ignore_errors=True)


# --- SAFE-1: a file listed by name as `readable` where Routemark lays a mask or a copy (the founder's "A: the copy
# wins" of 2026-11-15): at that one path the readable entry is not mounted, and the start line does not list it as
# readable. Two mounts at one place: the real runtime refuses them, and one that took the later would show the user's
# own file, typed values and all.

RUN = "20261115T000000-abcdef"
LISTED_AS_READABLE = re.compile(r"what this project lists as readable, read-only at its own path \(([^)]*)\)")


def laid_out_here(machine, monkeypatch, readable) -> tuple:
    """`image.lay_out` for one attempt, in this process, with the harness's own reach as its adapter gives it on a
    machine whose home is the pretend one's: (the fence, the run's record folder, its box)."""
    from routemark import image
    from routemark.harnesses import opencode

    monkeypatch.setenv("HOME", str(machine.user_home))
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True, exist_ok=True)
    reach = {"login": [], "settings": [str(settings)], "links": {}, "unreadable": [str(settings / "service.json")],
             "environment": {}, "settings_files": [f"{settings}/{name}" for name in opencode.SETTINGS_FILES],
             "read_at_the_top": {str(settings): list(opencode.READ_AT_THE_TOP)}}
    record_dir = machine.tmp / "laid" / "runs" / RUN
    box = machine.tmp / "laid" / "work" / f"{RUN}.box"
    record_dir.mkdir(parents=True)
    box.mkdir(parents=True)
    resolved = {"runtime": {"command": str(machine.bin / "docker"), "version": "29.7.2"},
                "reference": "routemark-recipe/python-node:test", "id": AN_ID}
    fence = image.lay_out(RUN, record_dir, box, reach, [str(path) for path in readable], resolved,
                          harness="opencode", keys_named=opencode.keys_named,
                          without_typed=opencode.settings_without_typed_values)
    return fence, record_dir, box


def as_kept(mounts) -> list[tuple[str, str, str]]:
    """A fence's mounts as the fake runtime keeps them: `SRC DST MODE`."""
    return [(source, inside, "ro" if read_only else "rw") for source, inside, read_only in mounts]


def one_mount_at(mounts, place) -> list[str]:
    given = [mount for mount in mounts if mount[1] == place]
    assert len(given) == 1, f"two mounts at one place inside, {place}: {given}"
    return given_at(mounts, place)


def listed_as_readable(line: str) -> list[str] | None:
    found = LISTED_AS_READABLE.search(line)
    return found.group(1).split(", ") if found else None


def said_at_the_start(fence, readable) -> str:
    from routemark import image

    line, *_ = image.what_is_said("opencode", fence, [str(path) for path in readable])
    return line


def a_plain_folder(machine) -> Path:
    tools = machine.tmp / "tools"
    tools.mkdir(exist_ok=True)
    return tools


def test_safe_1_a_settings_file_listed_by_name_as_readable_is_mounted_once_there_as_the_copy(machine, monkeypatch):
    settings, values = typed_settings(machine)
    users_file, tools = settings / "opencode.json", a_plain_folder(machine)
    fence, _, _ = laid_out_here(machine, monkeypatch, [users_file, tools])
    mounts = as_kept(fence.mounts())
    one_mount_at(mounts, str(users_file))
    a_copy_without_the_values_is_at(mounts, str(users_file), users_file, values)
    assert (str(tools), str(tools), "ro") in mounts, f"the other readable entry was not mounted: {mounts}"
    assert listed_as_readable(said_at_the_start(fence, [users_file, tools])) == [str(tools)], (
        f"the start line lists the settings file as readable: {said_at_the_start(fence, [users_file, tools])}")
    alone = said_at_the_start(fence, [users_file])
    assert listed_as_readable(alone) is None and "lists as readable" not in alone, (
        f"with every entry left out, the start line still has its readable clause: {alone}")


def a_settings_file_not_read(machine) -> Path:
    settings = machine.user_home / ".config" / "opencode"
    settings.mkdir(parents=True, exist_ok=True)
    (settings / "opencode.json").write_text('{"provider": {"ollama-cloud": {"options": {"apiKey": "'
                                            + a_synthetic_key() + '"}}}},,')
    return settings / "opencode.json"


def a_backup_beside_the_settings(machine) -> Path:
    settings, _ = typed_settings(machine)
    backup = settings / "opencode.json.bak-20261101"
    backup.write_bytes((settings / "opencode.json").read_bytes())
    return backup


def a_key_file_the_settings_name(machine) -> Path:
    key_file, _ = a_key_file_named_in_the_settings(machine)
    return key_file


def the_service_file(machine) -> Path:
    settings, _ = typed_settings(machine)
    service = settings / "service.json"
    service.write_text(json.dumps({"token": a_synthetic_key()}))
    return service


@pytest.mark.parametrize("made", [a_settings_file_not_read, a_backup_beside_the_settings,
                                  a_key_file_the_settings_name, the_service_file])
def test_safe_1_a_file_masked_and_listed_by_name_as_readable_is_mounted_once_there_empty(machine, monkeypatch, made):
    listed, tools = made(machine), a_plain_folder(machine)
    fence, _, _ = laid_out_here(machine, monkeypatch, [listed, tools])
    mounts = as_kept(fence.mounts())
    assert one_mount_at(mounts, str(listed)) == ["/dev/null"], (
        f"{listed.name}, listed as readable, is not masked at its own path: {mounts}")
    assert (str(tools), str(tools), "ro") in mounts, f"the other readable entry was not mounted: {mounts}"
    assert listed_as_readable(said_at_the_start(fence, [listed, tools])) == [str(tools)], (
        f"the start line lists {listed.name} as readable: {said_at_the_start(fence, [listed, tools])}")


def test_safe_1_a_readable_entry_that_is_a_link_to_the_settings_file_is_mounted_once_there_as_the_copy(
        machine, monkeypatch):
    settings, values = typed_settings(machine)
    users_file, tools = settings / "opencode.json", a_plain_folder(machine)
    link = machine.tmp / "settings-of-the-harness.json"
    link.symlink_to(users_file)
    fence, _, _ = laid_out_here(machine, monkeypatch, [link, tools])
    mounts = as_kept(fence.mounts())
    one_mount_at(mounts, str(link))
    a_copy_without_the_values_is_at(mounts, str(link), users_file, values)
    assert (str(tools), str(tools), "ro") in mounts, f"the other readable entry was not mounted: {mounts}"
    assert listed_as_readable(said_at_the_start(fence, [link, tools])) == [str(tools)], (
        f"the start line lists the link to the settings as readable: {said_at_the_start(fence, [link, tools])}")


def test_safe_1_the_launchers_child_reads_back_one_mount_at_a_settings_file_listed_as_readable(machine, monkeypatch):
    from routemark import image

    settings, values = typed_settings(machine)
    users_file, tools = settings / "opencode.json", a_plain_folder(machine)
    fence, record_dir, box = laid_out_here(machine, monkeypatch, [users_file, tools])
    read_back = image.kept(RUN, record_dir, box)
    assert read_back is not None, "a witness: the fence written down did not read back"
    assert read_back.mounts() == fence.mounts(), (
        f"the launcher's child mounts what lay_out did not: {read_back.mounts()} against {fence.mounts()}")
    mounts = as_kept(read_back.mounts())
    one_mount_at(mounts, str(users_file))
    a_copy_without_the_values_is_at(mounts, str(users_file), users_file, values)


def test_safe_1_a_settings_file_listed_as_readable_goes_in_once_as_the_copy_and_is_not_said_readable(machine):
    """Through the command line: the project lists the settings file itself, and a plain folder, as `readable`. The
    run starts (the fake runtime refuses two mounts at one place, as the real one does), the settings file's own path
    inside holds the copy alone, and the start line lists the folder as readable and not the settings file."""
    machine.install_fake_harness()
    the_runtime(machine)
    settings, values = typed_settings(machine)
    users_file, tools = settings / "opencode.json", a_plain_folder(machine)
    repo = an_image_project(machine, readable=[users_file, tools])
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    one_mount_at(mounts, str(users_file))
    a_copy_without_the_values_is_at(mounts, str(users_file), users_file, values)
    assert (str(tools), str(tools), "ro") in mounts, f"the other readable entry was not mounted: {mounts}"
    assert listed_as_readable(done.stdout + done.stderr) == [str(tools)], (
        f"the start line lists the settings file as readable: {done.stdout}{done.stderr}")


def test_safe_1_only_the_copy_the_private_home_and_the_ask_folder_go_in_read_write(machine):
    """A write outside the copy and the private home reaches nothing: nothing else of this machine is mounted
    writable. And, where a real runtime answers, a container started with the run's own arguments writes at `/`,
    `/tmp` and a path of this machine, and none of it lands here."""
    machine.install_fake_harness()
    the_runtime(machine)
    repo = an_image_project(machine)
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    box = Path(account["copy"]).parent
    writable = sorted(mount[1] for mount in mounts if mount[2] == "rw")
    assert writable == ["/home/delegate", "/routemark-ask", "/work"], (
        f"something besides the copy, the private home and the ask folder is writable inside: {mounts}")
    assert all(Path(mount[0]).resolve().is_relative_to(box.resolve()) for mount in mounts if mount[2] == "rw"), (
        f"something besides the copy, the private home and the ask folder is writable inside: {mounts}")


def test_safe_1_each_readable_folder_goes_in_read_only_at_its_own_path(machine):
    machine.install_fake_harness()
    the_runtime(machine)
    tools = machine.tmp / "tools"
    tools.mkdir()
    repo = an_image_project(machine, readable=[tools])
    done, account = routemark.delegate(machine, repo)
    assert done.returncode == 0 and account, done.stdout + done.stderr
    mounts, _ = what_went_in(machine, account["run"])
    found = [mount for mount in mounts if mount[0] == str(tools)]
    assert found, f"a witness: the readable folder did not go in at all: {mounts}"
    assert found == [(str(tools), str(tools), "ro")], f"a readable folder went in writable: {found}"


# --- SAFE-2: the self-check -----------------------------------------------------------------------------------


def test_safe_2_a_copy_the_runtime_does_not_share_is_refused_before_anything_is_started(machine):
    """The runtime mounts a folder it does not share as an EMPTY folder, with no error (RESULTS fact 2): the
    self-check reads a known file of the copy inside, finds it is not there, and the run does not start."""
    machine.install_fake_harness()
    the_runtime(machine, unshared=str(machine.state))
    repo = an_image_project(machine)
    done, _ = routemark.delegate(machine, repo)
    assert routemark.refused(done) == "SAFE-3", (
        f"a copy not visible inside the container was not refused as an unmet floor: {done.stdout}{done.stderr}")
    nothing_was_started(machine)


def test_safe_2_a_harness_the_image_does_not_hold_is_stopped_and_the_attempt_taken_back(machine):
    """The founder's K2 of 2026-11-10, "A, stop and say": the fence check finds no command of the harness's name in
    the image (the Pi run of 2026-11-07 met it as a Node stack trace), so the attempt is taken back as an unmet
    fence's is, with a loud, retryable problem that names the image and the two ways on. Never a refusal."""
    machine.install_fake_harness()
    the_runtime(machine, lacks="opencode")
    repo = an_image_project(machine)
    done, _ = routemark.delegate(machine, repo)
    a_harness_the_image_does_not_hold_was_stopped_and_taken_back(machine, done)


def a_harness_the_image_does_not_hold_was_stopped_and_taken_back(machine, done) -> None:
    """The stop's words, nothing started, and the whole attempt taken back: its record, the working box it made (the
    copy and the private home in it) and its ask folder, each of which the fence check's container was given."""
    assert (f"The image {A_LEADS} holds no `opencode` command, so opencode cannot run in it." in done.stderr
            and "Give this task to a harness the image holds" in done.stderr), (
        f"a harness the image does not hold was not stopped: {done.stdout}{done.stderr}")
    assert done.returncode != 0 and routemark.refused(done) is None, done.stdout + done.stderr
    nothing_was_started(machine)
    runs = machine.state / "runs"
    assert not (runs.is_dir() and [path for path in runs.iterdir() if path.is_dir()]), (
        f"the attempt's record was not taken back: {list(runs.iterdir())}")
    given = [argument.rsplit(":", 2) for call in the_calls(machine) if call[:1] == ["run"] for argument in call
             if argument.endswith((":/work", ":/routemark-ask"))]
    copies = [Path(source) for source, inside in given if inside == "/work"]
    asked = [Path(source) for source, inside in given if inside == "/routemark-ask"]
    assert copies and asked, f"a witness: the fence check's container was given no copy or no ask folder: {given}"
    assert not [copy.parent for copy in copies if copy.parent.exists()], (
        f"the working box this attempt made was not taken back: {[copy.parent for copy in copies]}")
    assert not [folder for folder in asked if folder.exists()], (
        f"the ask folder this attempt made was not taken back: {asked}")


def test_safe_2_a_harness_the_image_does_not_hold_is_stopped_through_the_launcher_too(machine):
    """K2's stop where the launcher (DELEG-10) makes the fence check: the launcher hands back whether the image holds
    the harness, and the command that asked stops and takes the attempt back as on the direct path. The launcher is
    its own `serve`, started by hand against a short scratch home and stopped by its pid; nothing is registered."""
    import tempfile

    from scratch import SHORT

    (SHORT / "rm-k2").mkdir(exist_ok=True)
    short = Machine(Path(tempfile.mkdtemp(prefix="t", dir=SHORT / "rm-k2")))
    try:
        short.install_fake_harness()
        the_runtime(short, lacks="opencode")
        repo = an_image_project(short)
        with routemark.the_launcher_serving(short):
            done, _ = routemark.delegate(short, repo)
        said = (short.tmp / "launcher-said.log").read_text()
        assert "checked the container of run" in said, f"a witness: the launcher made no fence check: {said}"
        a_harness_the_image_does_not_hold_was_stopped_and_taken_back(short, done)
    finally:
        routemark.nothing_of_the_fakes_goes_on(short)
        shutil.rmtree(short.tmp, ignore_errors=True)


# --- SAFE-3: a missing runtime or image -----------------------------------------------------------------------


def test_safe_3_a_missing_runtime_or_image_stops_from_safe_3s_site_with_the_command_filled_in(machine):
    machine.install_fake_harness()
    repo = an_image_project(machine)
    done, _ = routemark.delegate(machine, repo)
    assert routemark.refused(done) == "SAFE-3", f"no runtime was not refused: {done.stdout}{done.stderr}"
    assert "Install Docker Desktop, colima or OrbStack and start it" in done.stderr, done.stderr
    the_runtime(machine, images=())
    done, _ = routemark.delegate(machine, repo)
    assert routemark.refused(done) == "SAFE-3", f"an image not there was not refused: {done.stdout}{done.stderr}"
    assert f"docker pull {A_LEADS}" in done.stderr, f"the pull command was not filled in: {done.stderr}"
    nothing_was_started(machine)


# --- OBS-6: a stop stops the container ------------------------------------------------------------------------


def test_obs_6_a_stop_stops_the_container_by_its_name(machine):
    """`routemark stop` signals the `routemark delegate` process; the harness inside is the runtime's child, not
    its, and the runtime's command does not pass the stop on (the fake, as a real container whose first process
    ignores it). Only the container stopped by its name ends the run."""
    machine.install_fake_harness()
    hold = machine.tmp / "hold"
    hold.write_text("while this is here the harness keeps running\n")
    with open(machine.bin / "fake.conf", "a") as conf:
        conf.write(f"until={hold}\nslow=0.05\n")
    the_runtime(machine)
    repo = an_image_project(machine)
    env = {**machine.env(), **({"PYTHONPATH": os.environ["PYTHONPATH"]} if "PYTHONPATH" in os.environ else {})}
    going = subprocess.Popen([sys.executable, "-m", "routemark", *routemark._delegate_args(machine, repo)],
                             env=env, cwd=machine.tmp, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
    try:
        ended = time.monotonic() + WITHIN
        running = machine.bin / "docker.d"

        def the_runs_own() -> list[str]:  # the run's container, never the self-check's throwaway ones
            return [path.name.removeprefix("running-") for path in running.glob("running-routemark-*")
                    if re.fullmatch(r"running-routemark-[0-9]{8}T[0-9]{6}-[0-9a-f]{6}", path.name)]

        while time.monotonic() < ended and not the_runs_own():
            time.sleep(0.1)
        (container,) = the_runs_own()
        run_id = container.removeprefix("routemark-")
        # Reaped as it dies, as the real parent of a backgrounded delegate would: `stop` waits for the process to
        # be gone, and an unreaped child of this test is still there to it.
        reaped: list = []
        reaper = threading.Thread(target=lambda: reaped.append(going.communicate(timeout=WITHIN)), daemon=True)
        reaper.start()
        stopped = routemark.stop(machine, run_id)
        reaper.join(WITHIN)
        out, err = reaped[0] if reaped else ("", "")
    finally:
        hold.unlink(missing_ok=True)
        if going.poll() is None:
            going.kill()
            going.communicate(timeout=WITHIN)
    asked = [call for call in the_calls(machine) if call[:1] == ["stop"] and container in call]
    assert asked and not (running / f"running-{container}").exists(), (
        f"the container was not stopped by its name: {stopped.stdout}{stopped.stderr}{out}{err}")
    assert stopped.returncode == 0, stopped.stdout + stopped.stderr
    record = json.loads((machine.state / "runs" / run_id / "run.json").read_text())
    assert record["interrupted"]["container"]["stopped"] is True, record["interrupted"]
