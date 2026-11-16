"""The key round, track A (the founder's K1 and K2 of 2026-11-10, both A).

K1, his words: "A, mask it". Where the harness's own settings point at a key file that would be inside the
container, Routemark masks that file, as the service file is masked, and the start line says so: the file stays on
this machine. No stop, no setting. The adapter states which key files its settings name; the image fence masks each
one a mount would carry inside (`image.lay_out`) and says each thing truly (`image.what_is_said`).

K2, his words: "A, stop and say". Where the fence check Routemark already runs before an image run finds no command
of the harness's name in the image, the attempt is taken back as an unmet fence's is, with a `Problem`; `discover`
marks such a harness on an image project. No new probe container before a run.

The guarantees, through the command line, are in `tests/guarantees/test_safe_1_image_guarantees.py`. Every key here
is synthetic, made in the test, with a real key's shape.
"""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

import pytest

from routemark import credentials, image, launcher, project
from routemark.errors import Problem, Refusal
from routemark.harnesses import opencode
from test_discover import install, machine  # noqa: F401  (fixture)
from test_image_containment import AN_ID, a_copy_with_its_project_file, a_fence, calls, install_the_runtime
from test_project import repo  # noqa: F401  (fixture)


def a_synthetic_key() -> str:
    return "sk-" + secrets.token_hex(24)


def the_settings(machine) -> Path:
    settings = machine / ".config" / "opencode"
    settings.mkdir(parents=True, exist_ok=True)
    return settings


def written(settings: Path, document, name: str = "opencode.json") -> Path:
    path = settings / name
    path.write_text(document if isinstance(document, str) else json.dumps(document))
    return path


def a_provider(api_key) -> dict:
    return {"provider": {"ollama-cloud": {"options": {"apiKey": api_key}}}}


def keys_of(settings: Path) -> dict:
    """What Routemark reads of the settings files the adapter names, by the adapter's own reading of one."""
    return image.keys_the_settings_name({"settings_files": [f"{settings}/{name}" for name in opencode.SETTINGS_FILES]},
                                        opencode.keys_named)


# --- K1: the adapter states the key files its settings name; Routemark reads them ------------------------------


def test_a_key_file_spelt_with_the_home_is_resolved_against_this_users_home(machine):
    settings = the_settings(machine)
    written(settings, a_provider("{file:~/.config/opencode/ollama-cloud.key}"))
    found = keys_of(settings)
    assert found == {"key_files": [str(machine / ".config" / "opencode" / "ollama-cloud.key")], "typed_keys": [],
                     "mcp_values": [], "settings_unread": []}, found


def test_a_relative_key_file_is_resolved_from_the_settings_files_own_folder_and_an_absolute_one_as_it_is(machine):
    settings = the_settings(machine)
    elsewhere = machine / "keys" / "kimi.key"
    written(settings, {"provider": {"one": {"options": {"apiKey": "{file:keys/one.key}"}},
                                    "two": {"options": {"apiKey": f"{{file:{elsewhere}}}"}}}})
    found = keys_of(settings)
    assert found["key_files"] == [str(settings / "keys" / "one.key"), str(elsewhere)], found


def test_only_a_providers_api_key_is_a_key_a_file_named_elsewhere_and_an_environment_reference_are_left_alone(
        machine):
    settings = the_settings(machine)
    written(settings, {"agent": {"build": {"prompt": "{file:./prompts/build.txt}"}},
                       "instructions": ["{file:./rules.md}"],
                       "provider": {"kimi": {"options": {"apiKey": "{env:KIMI_API_KEY}",
                                                         "baseURL": "{file:./address.txt}"}}}})
    assert keys_of(settings) == {"key_files": [], "typed_keys": [],
                                                           "mcp_values": [], "settings_unread": []}


def test_a_key_typed_into_the_settings_is_named_by_its_provider_and_its_value_is_never_kept(machine):
    settings = the_settings(machine)
    key = a_synthetic_key()
    written(settings, a_provider(key))
    found = keys_of(settings)
    assert found == {"key_files": [], "typed_keys": ["ollama-cloud"], "mcp_values": [], "settings_unread": []}, found
    assert key not in json.dumps(found)


def test_a_provider_whose_name_is_not_a_plain_name_is_kept_as_unnamed(machine):
    settings = the_settings(machine)
    key = a_synthetic_key()
    written(settings, {"provider": {key: {"options": {"apiKey": key}}}})
    found = keys_of(settings)
    assert found["typed_keys"] == [""] and key not in json.dumps(found), found


def test_no_settings_file_is_nothing_to_say(machine):
    assert keys_of(the_settings(machine)) == {"key_files": [], "typed_keys": [],
                                                                        "mcp_values": [], "settings_unread": []}


@pytest.mark.parametrize("how", ["not json", "a link", "too large", "a list", "a folder"])
def test_a_settings_file_that_cannot_be_read_to_its_shape_is_said_unread_and_nothing_else(machine, how):
    settings = the_settings(machine)
    path = settings / "opencode.json"
    if how == "not json":
        path.write_text('{"provider": {"x": {"options": {"apiKey": "{file:~/k}"}}},,}')
    elif how == "a link":
        real = machine / "dotfiles" / "opencode.json"
        real.parent.mkdir()
        real.write_text(json.dumps(a_provider("{file:~/k}")))
        path.symlink_to(real)
    elif how == "too large":
        path.write_text(json.dumps({**a_provider("{file:~/k}"), "pad": "x" * (image.SETTINGS_READ_AT_MOST + 1)}))
    elif how == "a list":
        path.write_text("[]")
    else:
        path.mkdir()
    assert keys_of(settings) == {"key_files": [], "typed_keys": [],
                                                           "mcp_values": [], "settings_unread": [str(path)]}


# Codex's finding 5: a settings file with comments is valid to the harness and not JSON; it is read with its comments
# and a comma before a closing bracket taken out, outside strings only.
A_COMMENTED_DOCUMENT = """{
  // the provider this machine uses, with its address
  "provider": {
    "ollama-cloud": {
      /* the key is kept in a file
         beside these settings */
      "options": {"apiKey": "{file:~/.config/opencode/ollama-cloud.key}", "baseURL": "https://ollama.example/v1",},
    },
    "notes": {"options": {"apiKey": "{env:NOTES_API_KEY}", "label": "a // not a comment, /* nor this */, \\"quoted\\""}},
  },
}
"""


def test_a_settings_file_with_comments_and_a_trailing_comma_is_read_and_its_key_file_found(machine):
    settings = the_settings(machine)
    written(settings, A_COMMENTED_DOCUMENT, "opencode.jsonc")
    assert keys_of(settings) == {"key_files": [str(settings / "ollama-cloud.key")], "typed_keys": [],
                                 "mcp_values": [], "settings_unread": []}


def test_text_inside_a_string_that_looks_like_a_comment_is_left_alone(machine):
    """A `//` in an address and a `/*` in a label are a string's own text: taken out, the document would not parse
    or would read differently. What the document holds is read back exactly."""
    held = machine / "a.jsonc"
    held.write_text(A_COMMENTED_DOCUMENT)
    document = image._a_settings_document(str(held))
    assert document is not None
    assert document["provider"]["ollama-cloud"]["options"]["baseURL"] == "https://ollama.example/v1"
    assert document["provider"]["notes"]["options"]["label"] == 'a // not a comment, /* nor this */, "quoted"'


@pytest.mark.parametrize("broken", ['{"provider": {} /* a comment never closed\n}', '{"provider": {},, }',
                                    '{"provider": {"x": {"options": {"apiKey": "KEY"}}} // the string is cut "\n'])
def test_a_commented_settings_file_that_still_does_not_parse_is_said_unread_and_no_value_is_kept(machine, broken):
    settings = the_settings(machine)
    key = a_synthetic_key()
    path = written(settings, broken.replace("KEY", key), "opencode.jsonc")
    found = keys_of(settings)
    assert found == {"key_files": [], "typed_keys": [], "mcp_values": [], "settings_unread": [str(path)]}, found
    assert key not in json.dumps(found)
    fence = laid_out(machine, a_reach(machine) | {"settings_files": [str(path)]})
    said = image.what_is_said("opencode", fence)
    assert (f"Routemark could not read {path} to its shape" in said[0]
            and not [line for line in said if key in line]), said
    assert key not in (machine / "state" / "runs" / "20261110T000000-abcdef" / image.KEPT).read_text()


def test_the_sandbox_answer_carries_the_key_files_beside_the_service_file(machine):
    install(machine)
    settings = the_settings(machine)
    written(settings, a_provider("{file:~/.config/opencode/ollama-cloud.key}"))
    reach = opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))
    assert image.keys_the_settings_name(reach, opencode.keys_named)["key_files"] == [
        str(settings / "ollama-cloud.key")], reach
    json.dumps(reach)  # paths and text only, as the adapter's contract says
    assert reach["unreadable"] == [str(settings / "service.json")]


def test_the_adapter_opens_no_settings_file_it_reads_a_document_it_is_handed():
    """DISC-5: the adapter has no way to read a file; it says how one of its settings files reads."""
    assert opencode.keys_named({"provider": {"x": {"options": {"apiKey": "{file:~/a.key}"}}}}, "/f", "/h") == {
        "key_files": ["/h/a.key"], "typed_keys": [], "mcp_values": []}


# --- K1: the image fence masks each one a mount carries, and says each thing truly --------------------------


def a_reach(machine, key_files=(), typed_keys=(), settings_unread=False, mcp_values=()) -> dict:
    """The adapter's answer, its settings file written to name these keys (and a `.jsonc` it cannot read), and the
    MCP servers in `mcp_values` each holding a header written as text ("" for a name of a credential's shape)."""
    settings = the_settings(machine)
    providers = {f"p{at}": {"options": {"apiKey": f"{{file:{path}}}"}} for at, path in enumerate(key_files)}
    providers.update({name or a_synthetic_key(): {"options": {"apiKey": a_synthetic_key()}} for name in typed_keys})
    servers = {name or a_synthetic_key(): {"type": "remote", "url": "https://mcp.example/v1",
                                           "headers": {"x-api-key": a_synthetic_key()}} for name in mcp_values}
    written(settings, {"provider": providers, **({"mcp": servers} if servers else {})})
    if settings_unread:
        written(settings, '{"provider": {} /* a comment never closed\n}', "opencode.jsonc")
    return {"login": [], "settings": [str(settings)], "links": {}, "unreadable": [str(settings / "service.json")],
            "environment": {}, "settings_files": [f"{settings}/{name}" for name in opencode.SETTINGS_FILES]}


def laid_out(machine, reach, readable=()):
    record_dir = machine / "state" / "runs" / "20261110T000000-abcdef"
    record_dir.mkdir(parents=True, exist_ok=True)
    (record_dir / image.KEPT).unlink(missing_ok=True)
    box = machine / "state" / "work" / "20261110T000000-abcdef.box"
    box.mkdir(parents=True, exist_ok=True)
    resolved = {"runtime": {"command": str(machine / "bin" / "docker"), "version": "29.7.2"},
                "reference": "routemark-recipe/python-node:test", "id": AN_ID}
    return image.lay_out(record_dir.name, record_dir, box, reach, readable, resolved, harness="opencode",
                         keys_named=opencode.keys_named)


def test_a_key_file_under_the_settings_is_masked_where_the_settings_put_it_inside(machine):
    key_file = the_settings(machine) / "ollama-cloud.key"
    key_file.write_text(a_synthetic_key() + "\n")
    fence = laid_out(machine, a_reach(machine, key_files=[str(key_file)]))
    inside = "/home/delegate/.config/opencode/ollama-cloud.key"
    assert inside in fence.masked and ("/dev/null", inside, True) in fence.mounts(), fence.mounts()
    assert fence.key_files == ((str(key_file), inside),)


def test_a_key_file_under_a_readable_folder_is_masked_at_its_own_path(machine):
    tools = machine / "tools"
    (tools / "keys").mkdir(parents=True)
    key_file = tools / "keys" / "a.key"
    key_file.write_text(a_synthetic_key() + "\n")
    fence = laid_out(machine, a_reach(machine, key_files=[str(key_file)]), readable=[str(tools)])
    assert ("/dev/null", str(key_file), True) in fence.mounts(), fence.mounts()


def test_a_key_file_two_mounts_carry_is_masked_at_both_and_named_once(machine):
    """Codex's finding 1: the settings folder goes in under the private home and is also listed as `readable`."""
    settings = the_settings(machine)
    key_file = settings / "ollama-cloud.key"
    key_file.write_text(a_synthetic_key() + "\n")
    fence = laid_out(machine, a_reach(machine, key_files=[str(key_file)]), readable=[str(settings)])
    for place in ("/home/delegate/.config/opencode/ollama-cloud.key", str(key_file)):
        assert place in fence.masked and ("/dev/null", place, True) in fence.mounts(), (place, fence.mounts())
    line = image.what_is_said("opencode", fence, readable=[str(settings)])[0]
    assert line.count("they name a key file") == 1, line


def test_a_key_file_reached_through_a_linked_settings_folder_and_its_real_folder_readable_is_masked_at_both(machine):
    """Codex's probe: the settings folder is a link, and the folder it points at is listed as `readable`."""
    real = machine / "physical-settings"
    real.mkdir()
    (machine / ".config").mkdir(exist_ok=True)
    (machine / ".config" / "opencode").symlink_to(real)
    key_file = real / "provider.key"
    key_file.write_text(a_synthetic_key() + "\n")
    named = str(machine / ".config" / "opencode" / "provider.key")
    fence = laid_out(machine, a_reach(machine, key_files=[named]), readable=[str(real)])
    for place in ("/home/delegate/.config/opencode/provider.key", str(key_file)):
        assert ("/dev/null", place, True) in fence.mounts(), (place, fence.mounts())


def test_the_service_file_is_masked_at_every_place_a_mount_carries_it(machine):
    settings = the_settings(machine)
    (settings / "service.json").write_text("a marker standing for the service's file\n")
    fence = laid_out(machine, a_reach(machine), readable=[str(settings)])
    for place in ("/home/delegate/.config/opencode/service.json", str(settings / "service.json")):
        assert ("/dev/null", place, True) in fence.mounts(), (place, fence.mounts())


def test_a_login_is_masked_at_every_place_a_mount_carries_it(machine):
    settings = the_settings(machine)
    login = settings / "auth.json"
    login.write_text("a marker standing for a login file, nothing in it\n")
    fence = laid_out(machine, {**a_reach(machine), "login": [str(login)]}, readable=[str(settings)])
    for place in ("/home/delegate/.config/opencode/auth.json", str(login)):
        assert ("/dev/null", place, True) in fence.mounts(), (place, fence.mounts())


def test_only_a_regular_file_is_a_key_file_a_folder_named_by_file_dot_is_neither_masked_nor_said(machine):
    """Codex's finding 3: `apiKey = "{file:.}"` names the settings folder itself; a mask over it would take every
    setting with it. Only a regular file (followed through a link to what it is) is a key file."""
    settings = the_settings(machine)
    real = machine / "dotfiles" / "real.key"
    real.parent.mkdir()
    real.write_text(a_synthetic_key() + "\n")
    (settings / "linked.key").symlink_to(real)
    written(settings, {"provider": {"one": {"options": {"apiKey": "{file:.}"}},
                                    "two": {"options": {"apiKey": "{file:../opencode}"}},
                                    "three": {"options": {"apiKey": "{file:/dev/null}"}},
                                    "four": {"options": {"apiKey": "{file:linked.key}"}}}})
    assert keys_of(settings)["key_files"] == [str(settings / "linked.key")], keys_of(settings)
    reach = {"login": [], "settings": [str(settings)], "links": {}, "unreadable": [], "environment": {},
             "settings_files": [f"{settings}/{name}" for name in opencode.SETTINGS_FILES]}
    fence = laid_out(machine, reach)
    assert fence.masked == () and fence.unmasked == () and fence.key_files == (), fence
    (line,) = image.what_is_said("opencode", fence)
    assert "key file" not in line, line  # the linked file's real place is under no mount here


def test_a_key_file_no_mount_carries_is_neither_masked_nor_said(machine):
    key_file = machine / "elsewhere" / "a.key"
    key_file.parent.mkdir()
    key_file.write_text(a_synthetic_key() + "\n")
    fence = laid_out(machine, a_reach(machine, key_files=[str(key_file)]))
    assert not [one for one in fence.masked if one.endswith("a.key")] and fence.key_files == ()


def test_a_key_file_not_on_this_machine_is_not_masked_and_is_said_as_unmasked(machine):
    key_file = the_settings(machine) / "later.key"
    fence = laid_out(machine, a_reach(machine, key_files=[str(key_file)]))
    inside = "/home/delegate/.config/opencode/later.key"
    assert inside not in fence.masked and inside in fence.unmasked
    said = image.what_is_said("opencode", fence)
    assert any(line.startswith(f"The harness's file {inside} inside the container") for line in said), said
    assert "they name a key file" not in said[0]


def test_the_start_line_names_the_key_file_and_says_the_service_file_only_where_that_is_masked(machine):
    settings = the_settings(machine)
    key_file = settings / "ollama-cloud.key"
    key = a_synthetic_key()
    key_file.write_text(key + "\n")
    fence = laid_out(machine, a_reach(machine, key_files=[str(key_file)]))
    line = image.what_is_said("opencode", fence)[0]
    assert (f"As your settings stood when this run started, they name a key file, {key_file}; it stays on this "
            "machine and is not readable inside."
            in line), line
    assert "its service file masked" not in line, line  # the service file is not on this machine here
    assert key not in line and credentials.redact(line) == line
    (settings / "service.json").write_text("a marker standing for the service's file\n")
    (line,) = image.what_is_said("opencode", laid_out(machine, a_reach(machine, key_files=[str(key_file)])))
    assert "its service file masked" in line and "they name a key file" in line, line


def test_a_typed_key_and_a_settings_file_not_read_are_each_said_in_a_sentence_of_their_own(machine):
    settings = the_settings(machine)
    (settings / "service.json").write_text("a marker standing for the service's file\n")
    fence = laid_out(machine, a_reach(machine, typed_keys=["ollama-cloud", ""], settings_unread=True))
    (line,) = image.what_is_said("opencode", fence)
    # ROU-213 (the founder's "C: keep them out" and "B: mask it whole"): the words moved with what goes in.
    assert ("Your settings hold a key for the provider ollama-cloud as written text: it is not inside, "
            "and your own file is untouched.") in line, line
    assert ("Your settings hold a key for one of your providers as written text: it is not inside, and "
            "your own file is untouched.") in line, line
    assert (f"Routemark could not read {settings / 'opencode.jsonc'} to its shape, so it is not readable inside: "
            "the harness there runs without it.") in line, line


# --- ROU-212 (the founder's Q1 of 2026-11-12, "A, say them"): an MCP server's values written into the settings ------
#
# Since ROU-213 (the founder's "C: keep them out" of 2026-11-13, which replaced "A, say them") such a value is left out
# of the copy of the settings that goes in: the start line says so, in ONE sentence for all such servers, by name
# where the name is plain, and never a value, a header's or a variable's name.


def an_mcp_server(**parts) -> dict:
    return {"type": "remote", "url": "https://mcp.example/v1", **parts}


def test_an_mcp_server_with_a_header_written_as_text_is_named_and_its_value_never_kept(machine):
    settings = the_settings(machine)
    key = a_synthetic_key()
    written(settings, {"mcp": {"search": an_mcp_server(headers={"x-api-key": key})}})
    found = keys_of(settings)
    assert found == {"key_files": [], "typed_keys": [], "mcp_values": ["search"], "settings_unread": []}, found
    assert key not in json.dumps(found) and "x-api-key" not in json.dumps(found), found


def test_an_mcp_server_with_an_environment_value_written_as_text_is_named(machine):
    settings = the_settings(machine)
    written(settings, {"mcp": {"local-tools": {"type": "local", "command": ["python", "-m", "tools"],
                                               "environment": {"PYTHONPATH": "/opt/tools"}}}})
    found = keys_of(settings)
    assert found["mcp_values"] == ["local-tools"] and "PYTHONPATH" not in json.dumps(found), found


def test_an_mcp_value_that_is_wholly_a_reference_is_not_written_text(machine):
    settings = the_settings(machine)
    written(settings, {"mcp": {"one": an_mcp_server(headers={"x-api-key": "{env:ONE_API_KEY}"}),
                               "two": {"type": "local", "command": ["two"],
                                       "environment": {"TWO_KEY": "{file:~/two.key}", "EMPTY": " "}},
                               "three": an_mcp_server()}})
    assert keys_of(settings) == {"key_files": [], "typed_keys": [], "mcp_values": [], "settings_unread": []}


def test_an_mcp_server_whose_name_is_not_a_plain_name_is_kept_as_unnamed(machine):
    settings = the_settings(machine)
    key = a_synthetic_key()
    written(settings, {"mcp": {key: an_mcp_server(headers={"x-api-key": a_synthetic_key()})}})
    found = keys_of(settings)
    assert found["mcp_values"] == [""] and key not in json.dumps(found), found


@pytest.mark.parametrize("mcp", [[], "servers", {"a": "a server"}, {"a": ["headers"]},
                                 {"a": {"headers": ["x-api-key", "VALUE"]}}, {"a": {"environment": "VALUE"}},
                                 {"a": {"headers": {"x": 7, "y": None, "z": ["VALUE"], "w": {"v": "VALUE"}}}}])
def test_an_mcp_object_of_another_shape_is_nothing_and_raises_nothing(machine, mcp):
    settings = the_settings(machine)
    written(settings, {"mcp": json.loads(json.dumps(mcp).replace("VALUE", a_synthetic_key()))})
    assert keys_of(settings) == {"key_files": [], "typed_keys": [], "mcp_values": [], "settings_unread": []}


def test_one_mcp_server_named_in_two_settings_files_is_named_once(machine):
    settings = the_settings(machine)
    for name in ("config.json", "opencode.json"):
        written(settings, {"mcp": {"search": an_mcp_server(headers={"x-api-key": a_synthetic_key()})}}, name)
    assert keys_of(settings)["mcp_values"] == ["search"], keys_of(settings)


def test_the_adapter_names_mcp_servers_from_the_document_it_is_handed():
    assert opencode.keys_named({"mcp": {"s": {"environment": {"A": "text"}}}}, "/f", "/h") == {
        "key_files": [], "typed_keys": [], "mcp_values": ["s"]}


A_LINE_FOR_ONE = ("Your settings hold values as written text in the headers or environment of one MCP server "
                  "(search): those values are not inside, so a server that needs one of them may not work "
                  "there.")


def test_the_start_line_says_one_mcp_server_with_written_values_in_one_sentence_and_no_value(machine):
    reach = a_reach(machine, mcp_values=["search"])
    held = json.loads((the_settings(machine) / "opencode.json").read_text())["mcp"]["search"]["headers"]["x-api-key"]
    fence = laid_out(machine, reach)
    assert fence.mcp_values == ("search",), fence
    said = image.what_is_said("opencode", fence)
    assert A_LINE_FOR_ONE in said[0], said
    assert not [line for line in said if held in line or "x-api-key" in line], said
    kept = (machine / "state" / "runs" / "20261110T000000-abcdef" / image.KEPT).read_text()
    assert held not in kept and "search" not in kept, kept  # nothing is added to what is kept beside the record


def test_the_start_line_says_several_mcp_servers_in_one_sentence_named_where_their_names_are_plain(machine):
    line = image.what_is_said("opencode", laid_out(machine, a_reach(machine, mcp_values=["a", "b", "c", "d"])))[0]
    assert ("Your settings hold values as written text in the headers or environment of 4 MCP servers "
            "(a, b, c, d): those values are not inside, so a server that needs one of them may not work "
            "there.") in line, line
    assert line.count("MCP server") == 1, line


def test_the_start_line_counts_an_mcp_server_whose_name_is_not_printed(machine):
    line = image.what_is_said("opencode", laid_out(machine, a_reach(machine, mcp_values=["search", "", ""])))[0]
    assert "of 3 MCP servers (search, and 2 more whose names Routemark does not print): those values" in line, line
    line = image.what_is_said("opencode", laid_out(machine, a_reach(machine, mcp_values=["search", ""])))[0]
    assert "of 2 MCP servers (search, and one more whose name Routemark does not print): those values" in line, line
    line = image.what_is_said("opencode", laid_out(machine, a_reach(machine, mcp_values=[""])))[0]
    assert ("Your settings hold values as written text in the headers or environment of one MCP server: those values "
            "are not inside") in line, line
    assert credentials.redact(line) == line, line
    line = image.what_is_said("opencode", laid_out(machine, a_reach(machine, mcp_values=["", ""])))[0]
    assert "of 2 MCP servers: those values" in line, line


def test_no_mcp_server_with_written_values_is_no_sentence(machine):
    reach = a_reach(machine, typed_keys=["ollama-cloud"])
    said = image.what_is_said("opencode", laid_out(machine, reach))
    assert "hold a key for the provider ollama-cloud" in said[0] and "MCP server" not in " ".join(said), said
    written(the_settings(machine), {"mcp": {"one": an_mcp_server(headers={"x-api-key": "{env:ONE_API_KEY}"})}})
    said = image.what_is_said("opencode", laid_out(machine, reach))
    assert "MCP server" not in " ".join(said), said


# --- K2: a harness the image does not hold -------------------------------------------------------------------


def a_checked_fence(machine, **changes):
    fence = a_fence(machine, **changes)
    a_copy_with_its_project_file(fence)
    record_dir = machine / "state" / "runs" / "r"
    record_dir.mkdir(parents=True, exist_ok=True)
    return fence, record_dir


def test_the_self_check_says_whether_the_image_holds_the_harness_by_one_probe_line(machine):
    install_the_runtime(machine, images=(("x", AN_ID),))
    install(machine)
    fence, record_dir = a_checked_fence(machine, harness="opencode")
    assert image.what_does_not_hold(fence, record_dir)["harness"] == "present"
    install_the_runtime(machine, images=(("x", AN_ID),), lacks="opencode")
    assert image.what_does_not_hold(fence, record_dir)["harness"] == "absent"
    fence, record_dir = a_checked_fence(machine)
    assert image.what_does_not_hold(fence, record_dir)["harness"] is None  # no harness named, nothing asked


def test_the_fake_runtimes_image_holds_opencode_and_not_pi_or_prime_as_the_python_node_image_measured(machine):
    install_the_runtime(machine, images=(("x", AN_ID),))
    for name in ("opencode", "pi", "prime-agent"):
        (machine / "bin" / name).write_text("#!/bin/sh\nexit 0\n")
        os.chmod(machine / "bin" / name, 0o755)
    assert image.holds(str(machine / "bin" / "docker"), AN_ID, ["opencode", "pi", "prime-agent"]) == {
        "opencode": True, "pi": False, "prime-agent": False}


def test_a_harness_the_image_does_not_hold_is_a_problem_naming_the_image_and_the_two_ways_on(machine):
    install_the_runtime(machine, images=(("x", AN_ID),), lacks="opencode")
    install(machine)
    fence, record_dir = a_checked_fence(machine, harness="opencode", reference="registry.example/me/dev:1")
    with pytest.raises(Problem) as raised:
        image.check_it_holds(fence, record_dir, said="opencode")
    assert not isinstance(raised.value, Refusal)
    assert raised.value.message == (
        "The image registry.example/me/dev:1 holds no `opencode` command, so opencode cannot run in it. Nothing "
        "was started."), raised.value.message
    assert raised.value.next_action == (
        f"Give this task to a harness the image holds, or build an image of your own that holds opencode and name "
        f"it in this project's {project.FILE}."), raised.value.next_action


def test_the_recipes_words_are_said_only_where_the_image_is_a_shipped_recipes(machine):
    install_the_runtime(machine, images=(("x", AN_ID),), lacks="pi")
    (machine / "bin" / "pi").write_text("#!/bin/sh\nexit 0\n")
    os.chmod(machine / "bin" / "pi", 0o755)
    reference = image.tag_of("python-node")
    fence, record_dir = a_checked_fence(machine, harness="pi", reference=reference)
    with pytest.raises(Problem) as raised:
        image.check_it_holds(fence, record_dir, said="pi")
    assert raised.value.message == (
        f"The image {reference} holds no `pi` command, so pi cannot run in it: the recipes Routemark ships hold "
        "opencode alone. Nothing was started."), raised.value.message


def test_under_a_floor_the_project_file_is_not_offered_and_who_set_it_is_said(machine):
    install_the_runtime(machine, images=(("x", AN_ID),), lacks="opencode")
    install(machine)
    fence, record_dir = a_checked_fence(machine, harness="opencode")
    because = "Your team's floor raised this run to its image."
    with pytest.raises(Problem) as raised:
        image.check_it_holds(fence, record_dir, said="opencode", because=because)
    assert raised.value.message.endswith(f"{because} Nothing was started."), raised.value.message
    assert raised.value.next_action == "Give this task to a harness the image holds.", raised.value.next_action


def test_the_launcher_hands_back_whether_the_image_holds_the_harness_read_to_its_shape(machine, monkeypatch):
    for said, read in (("absent", "absent"), ("present", "present"), ("a key sk-x", None), (None, None)):
        monkeypatch.setattr(launcher, "_exchange", lambda *_a, said=said, **_k: {
            "ok": True, "unseen": None, "failed": [], "unchecked": [], "version": None, "harness": said})
        assert launcher.check_image(machine, "20261110T000000-abcdef", "20261110T000000-abcdef")["harness"] == read


def test_a_present_harness_or_none_named_is_no_stop(machine):
    install_the_runtime(machine, images=(("x", AN_ID),))
    install(machine)
    fence, record_dir = a_checked_fence(machine, harness="opencode")
    assert image.check_it_holds(fence, record_dir, said="opencode") == []


# --- K2: discover marks a harness an image project's image does not hold --------------------------------------


def an_image_project(root, name) -> Path:
    project.create(root, containment="image")
    path = root / project.FILE
    path.write_text(path.read_text().replace('recipe = ""', f'name = "{name}"'))
    return root


def test_discover_marks_a_harness_not_in_the_projects_image_with_one_throwaway_container(machine, repo, capsys):
    from routemark import cli

    install(machine)
    install_the_runtime(machine, images=(("my-dev:1", AN_ID),), lacks="opencode")
    root = an_image_project(repo, "my-dev:1")
    assert cli.main(["discover", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    (line,) = [one for one in out.splitlines() if one.startswith("opencode ")]
    assert line.endswith("; not in this project's image"), line
    asked = [call for call in calls(machine) if call[:1] == ["run"]]
    assert len(asked) == 1 and AN_ID in asked[0], asked


def test_discover_says_nothing_more_where_the_image_holds_it_without_a_project_or_without_an_answer(machine, repo, capsys):
    from routemark import cli

    install(machine)
    install_the_runtime(machine, images=(("my-dev:1", AN_ID),))
    root = an_image_project(repo, "my-dev:1")
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert "not in this project's image" not in capsys.readouterr().out
    install_the_runtime(machine, images=(("my-dev:1", AN_ID),), lacks="opencode")
    (machine / "bin" / "docker.calls").unlink()
    assert cli.main(["discover"]) == 0
    assert "not in this project's image" not in capsys.readouterr().out
    assert not [call for call in calls(machine) if call[:1] == ["run"]]
    install_the_runtime(machine, images=(), lacks="opencode")  # the image is not on the runtime
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert "not in this project's image" not in capsys.readouterr().out
    install_the_runtime(machine, images=(("my-dev:1", AN_ID),), server="down", lacks="opencode")
    assert cli.main(["discover", "--project", str(root)]) == 0
    assert "not in this project's image" not in capsys.readouterr().out
