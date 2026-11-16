"""The settings round (ROU-213): on an image project the harness's settings go in as a copy without the typed values.

The founder's decisions, in his words (`docs/requirements.md`, "Founder answers, 2026-11-13", rows 2 to 5): "C: keep
them out" (the container gets the copy, the user's own file untouched); "B: mask the rest" (each harness's adapter
names the files it reads at the top of its folder, those go in, every other file there reads as empty inside and the
start line names them, sub-folders as they are); "A: it fits" (the copy is Routemark's own file, kept with the run,
never a file of the user's); "B: mask it whole" (a settings file Routemark cannot read to its shape reads as empty
inside, and the start line names it and says why, no stop).

The guarantees, through the command line against the fake runtime, are in
`tests/guarantees/test_safe_1_image_guarantees.py`; one against the real runtime is in
`tests/test_image_containment.py`. Every key here is synthetic, made in the test.
"""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

import pytest

from routemark import credentials, image
from routemark.harnesses import opencode
from test_discover import install, machine  # noqa: F401  (fixture)
from test_image_containment import AN_ID

RUN = "20261115T000000-abcdef"


def a_synthetic_key() -> str:
    return "sk-" + secrets.token_hex(24)


def the_settings(machine) -> Path:
    settings = machine / ".config" / "opencode"
    settings.mkdir(parents=True, exist_ok=True)
    return settings


def a_typed_document(key: str, header: str, variable: str) -> dict:
    return {"model": "ollama-cloud/glm-5.3",
            "provider": {"ollama-cloud": {"options": {"apiKey": key, "baseURL": "https://ollama.example/v1"}},
                         "kimi": {"options": {"apiKey": "{env:KIMI_API_KEY}"}}},
            "mcp": {"search": {"type": "remote", "url": "https://mcp.example/v1",
                               "headers": {"x-search-key": header, "x-kept": "{env:SEARCH_KEY}"}},
                    "files": {"type": "local", "command": ["files-server"],
                              "environment": {"FILES_SERVER_TOKEN": variable, "FILES_FROM": "{file:~/files.key}"}}}}


def a_reach(settings: Path) -> dict:
    return {"login": [], "settings": [str(settings)], "links": {}, "unreadable": [str(settings / "service.json")],
            "environment": {}, "settings_files": [f"{settings}/{name}" for name in opencode.SETTINGS_FILES],
            "read_at_the_top": {str(settings): list(opencode.READ_AT_THE_TOP)}}


def laid_out(machine, reach, readable=(), without_typed="the adapter's"):
    if without_typed == "the adapter's":
        without_typed = opencode.settings_without_typed_values
    record_dir = machine / "state" / "runs" / RUN
    record_dir.mkdir(parents=True, exist_ok=True)
    (record_dir / image.KEPT).unlink(missing_ok=True)
    box = machine / "state" / "work" / f"{RUN}.box"
    box.mkdir(parents=True, exist_ok=True)
    resolved = {"runtime": {"command": str(machine / "bin" / "docker"), "version": "29.7.2"},
                "reference": "routemark-recipe/python-node:test", "id": AN_ID}
    return image.lay_out(RUN, record_dir, box, reach, readable, resolved, harness="opencode",
                         keys_named=opencode.keys_named, without_typed=without_typed)


def mounted_at(fence, place) -> list[str]:
    return [source for source, inside, read_only in fence.mounts() if inside == place and read_only]


# --- 1: the adapter says how its settings read without the typed values -------------------------------------------


def test_the_adapter_takes_each_typed_value_out_and_leaves_everything_else_as_it_was():
    key, header, variable = a_synthetic_key(), a_synthetic_key(), a_synthetic_key()
    document = a_typed_document(key, header, variable)
    before = json.dumps(document)
    cleaned = opencode.settings_without_typed_values(document)
    assert json.dumps(document) == before, "the document handed in was changed"
    for value in (key, header, variable):
        assert value not in json.dumps(cleaned), cleaned
    assert cleaned["model"] == "ollama-cloud/glm-5.3"
    assert cleaned["provider"]["ollama-cloud"]["options"] == {"baseURL": "https://ollama.example/v1"}, cleaned
    assert cleaned["provider"]["kimi"]["options"] == {"apiKey": "{env:KIMI_API_KEY}"}, cleaned
    assert cleaned["mcp"]["search"]["headers"] == {"x-kept": "{env:SEARCH_KEY}"}, cleaned
    assert cleaned["mcp"]["files"]["environment"] == {"FILES_FROM": "{file:~/files.key}"}, cleaned
    assert cleaned["mcp"]["files"]["command"] == ["files-server"], cleaned


def test_after_the_adapters_function_its_own_reading_names_no_typed_key_and_no_mcp_server():
    cleaned = opencode.settings_without_typed_values(a_typed_document(a_synthetic_key(), a_synthetic_key(),
                                                                      a_synthetic_key()))
    found = opencode.keys_named(cleaned, "/f", "/h")
    assert found["typed_keys"] == [] and found["mcp_values"] == [], found


@pytest.mark.parametrize("document", [{}, {"provider": []}, {"provider": {"a": "text"}}, {"provider": {"a": {
    "options": ["apiKey"]}}}, {"provider": {"a": {"options": {"apiKey": 7}}}}, {"mcp": "servers"},
    {"mcp": {"a": ["headers"]}}, {"mcp": {"a": {"headers": ["x", "VALUE"]}}}, {"mcp": {"a": {"environment": "VALUE"}}},
    {"mcp": {"a": {"headers": {"x": 7, "y": None, "z": ["VALUE"], "w": {"v": "VALUE"}}}}}])
def test_a_part_of_another_shape_is_left_as_it_is_and_raises_nothing(document):
    assert opencode.settings_without_typed_values(document) == document


def test_the_adapter_names_the_files_it_reads_at_the_top_of_its_settings_folder(machine):
    install(machine)
    reach = opencode.inside_a_sandbox(str(machine / "bin" / "opencode"))
    settings = str(machine / ".config" / "opencode")
    assert reach["read_at_the_top"] == {settings: ["config.json", "opencode.json", "opencode.jsonc", "AGENTS.md"]}
    assert settings in reach["settings"]
    json.dumps(reach)  # paths and text only, as the adapter's contract says


# --- 3: the copy laid over each settings file --------------------------------------------------------------------


def test_a_settings_file_goes_in_as_a_copy_without_the_typed_values_at_every_place(machine):
    settings = the_settings(machine)
    key, header, variable = a_synthetic_key(), a_synthetic_key(), a_synthetic_key()
    path = settings / "opencode.json"
    path.write_text(json.dumps(a_typed_document(key, header, variable)))
    before = path.read_bytes()
    fence = laid_out(machine, a_reach(settings), readable=[str(settings)])
    for place in ("/home/delegate/.config/opencode/opencode.json", str(path)):
        (source,) = mounted_at(fence, place)
        assert Path(source).resolve() != path.resolve(), f"the user's own file went in at {place}"
        held = Path(source).read_text()
        assert json.loads(held)["model"] == "ollama-cloud/glm-5.3", held
        assert not [value for value in (key, header, variable) if value in held], held
        assert oct(os.stat(source).st_mode & 0o777) == "0o600"
    assert path.read_bytes() == before
    box = machine / "state" / "work" / f"{RUN}.box"
    assert all(Path(source).parent == box / "settings" / RUN for source, _ in fence.copies), fence.copies


def test_a_copy_is_laid_whether_or_not_anything_was_typed(machine):
    settings = the_settings(machine)
    (settings / "opencode.jsonc").write_text('{"model": "a/b", // a comment\n}')
    fence = laid_out(machine, a_reach(settings))
    (source,) = mounted_at(fence, "/home/delegate/.config/opencode/opencode.jsonc")
    assert json.loads(Path(source).read_text()) == {"model": "a/b"}


def test_the_copy_goes_after_the_settings_folder_among_the_mounts(machine):
    settings = the_settings(machine)
    (settings / "opencode.json").write_text("{}")
    places = [inside for _, inside, _ in laid_out(machine, a_reach(settings)).mounts()]
    assert places.index("/home/delegate/.config/opencode") < places.index(
        "/home/delegate/.config/opencode/opencode.json"), places


def test_an_adapter_without_the_function_has_no_copy(machine):
    settings = the_settings(machine)
    (settings / "opencode.json").write_text("{}")
    fence = laid_out(machine, a_reach(settings), without_typed=None)
    assert fence.copies == () and not mounted_at(fence, "/home/delegate/.config/opencode/opencode.json")


def test_the_launchers_child_reads_back_the_same_copies_derived_from_the_box(machine):
    settings = the_settings(machine)
    (settings / "opencode.json").write_text(json.dumps({"provider": {"x": {"options": {"apiKey": "typed"}}}}))
    fence = laid_out(machine, a_reach(settings), readable=[str(settings)])
    record_dir = machine / "state" / "runs" / RUN
    box = machine / "state" / "work" / f"{RUN}.box"
    back = image.kept(RUN, record_dir, box)
    assert back is not None and back.copies == fence.copies and len(back.copies) == 2, back
    assert back.mounts() == fence.mounts()
    held = json.loads((record_dir / image.KEPT).read_text())
    assert str(box) not in json.dumps(held["copies"]), "a host path Routemark made was kept, not derived"


def test_a_kept_copy_with_a_name_of_another_shape_is_not_read_back(machine):
    settings = the_settings(machine)
    (settings / "opencode.json").write_text("{}")
    laid_out(machine, a_reach(settings))
    record_dir = machine / "state" / "runs" / RUN
    held = json.loads((record_dir / image.KEPT).read_text())
    for wrong in ("../../../../.ssh/id_rsa", "/etc/passwd", "copy-0.json\n", 7):
        held["copies"] = [[wrong, "/home/delegate/.config/opencode/opencode.json"]]
        (record_dir / image.KEPT).write_text(json.dumps(held))
        assert image.kept(RUN, record_dir, machine / "state" / "work" / f"{RUN}.box") is None, wrong


def test_an_image_json_written_before_this_round_still_reads(machine):
    settings = the_settings(machine)
    laid_out(machine, a_reach(settings))
    record_dir = machine / "state" / "runs" / RUN
    held = json.loads((record_dir / image.KEPT).read_text())
    held.pop("copies", None)
    (record_dir / image.KEPT).write_text(json.dumps(held))
    back = image.kept(RUN, record_dir, machine / "state" / "work" / f"{RUN}.box")
    assert back is not None and back.copies == ()


def test_a_kept_copy_that_is_gone_is_masked_never_the_users_file(machine):
    settings = the_settings(machine)
    (settings / "opencode.json").write_text("{}")
    fence = laid_out(machine, a_reach(settings))
    for source, _ in fence.copies:
        os.unlink(source)
    assert mounted_at(fence, "/home/delegate/.config/opencode/opencode.json") == ["/dev/null"], fence.mounts()


def test_a_copy_that_cannot_be_written_is_masked_whole_and_said(machine, monkeypatch):
    settings = the_settings(machine)
    key = a_synthetic_key()
    path = settings / "opencode.json"
    path.write_text(json.dumps({"provider": {"x": {"options": {"apiKey": key}}}}))
    monkeypatch.setattr(image, "_a_copy_written", lambda *args, **kwargs: None)
    fence = laid_out(machine, a_reach(settings))
    assert mounted_at(fence, "/home/delegate/.config/opencode/opencode.json") == ["/dev/null"], fence.mounts()
    line, *_ = image.what_is_said("opencode", fence)
    assert (f"Routemark could not write a copy of {path}, so it is not readable inside: the harness there runs "
            "without it.") in line, line
    assert key not in line


# --- 4: a settings file that cannot be read to its shape is masked whole ------------------------------------------


@pytest.mark.parametrize("how", ["not json", "too large", "a list"])
def test_a_settings_file_that_cannot_be_read_is_masked_whole_at_every_place(machine, how):
    settings = the_settings(machine)
    key = a_synthetic_key()
    path = settings / "opencode.json"
    if how == "not json":
        path.write_text('{"provider": {"x": {"options": {"apiKey": "' + key + '"}}},,')
    elif how == "too large":
        path.write_text(json.dumps({"a": key, "pad": "x" * (image.SETTINGS_READ_AT_MOST + 1)}))
    else:
        path.write_text(f'["{key}"]')
    fence = laid_out(machine, a_reach(settings), readable=[str(settings)])
    for place in ("/home/delegate/.config/opencode/opencode.json", str(path)):
        assert mounted_at(fence, place) == ["/dev/null"], (place, fence.mounts())
    line, *_ = image.what_is_said("opencode", fence, readable=[str(settings)])
    assert (f"Routemark could not read {path} to its shape, so it is not readable inside: the harness there "
            "runs without it.") in line, line
    assert "its service file masked" not in line, line  # the service file is not on this machine here


def test_a_settings_file_that_is_a_link_is_masked_where_its_target_lands_never_at_the_link(machine):
    settings = the_settings(machine)
    real = settings / "opencode.real.json"
    real.write_text(json.dumps({"provider": {"x": {"options": {"apiKey": a_synthetic_key()}}}}))
    (settings / "opencode.json").symlink_to(real)
    fence = laid_out(machine, a_reach(settings))
    assert not mounted_at(fence, "/home/delegate/.config/opencode/opencode.json"), fence.mounts()
    assert mounted_at(fence, "/home/delegate/.config/opencode/opencode.real.json") == ["/dev/null"], fence.mounts()


def test_a_settings_file_that_links_out_of_every_mount_has_nothing_masked(machine):
    settings = the_settings(machine)
    elsewhere = machine / "dotfiles" / "opencode.json"
    elsewhere.parent.mkdir()
    elsewhere.write_text("{}")
    (settings / "opencode.json").symlink_to(elsewhere)
    fence = laid_out(machine, a_reach(settings))
    assert [inside for inside in fence.masked if "opencode.json" in inside or "dotfiles" in inside] == [], fence
    assert fence.copies == ()


def test_a_settings_name_that_is_a_folder_is_not_masked(machine):
    settings = the_settings(machine)
    (settings / "opencode.json").mkdir()
    fence = laid_out(machine, a_reach(settings))
    assert not mounted_at(fence, "/home/delegate/.config/opencode/opencode.json"), fence.mounts()


# --- 5: every other file at the top of a folder the adapter listed is masked ---------------------------------------


def test_every_other_file_at_the_top_reads_as_empty_and_the_listed_ones_and_sub_folders_go_in(machine):
    settings = the_settings(machine)
    key = a_synthetic_key()
    (settings / "opencode.json").write_text(json.dumps({"provider": {"x": {"options": {"apiKey": key}}}}))
    (settings / "opencode.json.bak-20261101").write_text(json.dumps({"provider": {"x": {"options": {"apiKey": key}}}}))
    (settings / "notes.txt").write_text("a note of the user's\n")
    (settings / "AGENTS.md").write_text("rules\n")
    (settings / "skills").mkdir()
    (settings / "skills" / "a.md").write_text("a skill\n")
    (settings / "service.json").write_text("a marker standing for the service's file\n")
    elsewhere = machine / "folder-elsewhere"
    elsewhere.mkdir()
    (settings / "linked-folder").symlink_to(elsewhere)
    fence = laid_out(machine, a_reach(settings), readable=[str(settings)])
    for name in ("opencode.json.bak-20261101", "notes.txt", "service.json"):
        for place in (f"/home/delegate/.config/opencode/{name}", str(settings / name)):
            assert mounted_at(fence, place) == ["/dev/null"], (place, fence.mounts())
    for name in ("AGENTS.md", "skills", "skills/a.md", "linked-folder"):
        for place in (f"/home/delegate/.config/opencode/{name}", str(settings / name)):
            assert not mounted_at(fence, place), (place, fence.mounts())
    line, *_ = image.what_is_said("opencode", fence, readable=[str(settings)])
    assert (f"Every other file at the top of {settings} reads as empty inside (notes.txt, "
            "opencode.json.bak-20261101): opencode reads none of them there.") in line, line
    assert line.count("Every other file at the top") == 1 and "its service file masked" in line, line
    assert key not in line and credentials.redact(line) == line


def test_a_link_at_the_top_is_masked_where_its_target_lands_and_a_broken_one_not_at_all(machine):
    settings = the_settings(machine)
    (settings / "opencode.json").write_text("{}")
    real = settings / "skills"
    real.mkdir()
    (real / "secret.txt").write_text("a file in a sub-folder\n")
    (settings / "pointer").symlink_to(real / "secret.txt")
    (settings / "nowhere").symlink_to(settings / "not-there")
    (settings / "to-the-settings").symlink_to(settings / "opencode.json")
    fence = laid_out(machine, a_reach(settings))
    assert not mounted_at(fence, "/home/delegate/.config/opencode/pointer"), fence.mounts()
    assert mounted_at(fence, "/home/delegate/.config/opencode/skills/secret.txt") == ["/dev/null"], fence.mounts()
    assert not [inside for inside in fence.masked if "not-there" in inside or "nowhere" in inside], fence.masked
    (copy,) = mounted_at(fence, "/home/delegate/.config/opencode/opencode.json")
    assert copy != "/dev/null", "a link to the settings file masked the copy"


def test_an_adapter_without_the_list_has_nothing_masked_by_it(machine):
    settings = the_settings(machine)
    (settings / "notes.txt").write_text("a note of the user's\n")
    reach = a_reach(settings)
    reach.pop("read_at_the_top")
    fence = laid_out(machine, reach)
    assert not mounted_at(fence, "/home/delegate/.config/opencode/notes.txt"), fence.mounts()
    assert "Every other file" not in image.what_is_said("opencode", fence)[0]


def test_a_listed_folder_that_is_not_among_the_settings_is_ignored(machine):
    settings = the_settings(machine)
    other = machine / "other"
    other.mkdir()
    (other / "notes.txt").write_text("a note\n")
    reach = {**a_reach(settings), "read_at_the_top": {str(other): ["AGENTS.md"]}}
    fence = laid_out(machine, reach, readable=[str(other)])
    assert not mounted_at(fence, str(other / "notes.txt")), fence.mounts()


# --- 6: the start line --------------------------------------------------------------------------------------------


def test_the_start_line_says_the_settings_went_in_as_a_copy_and_what_it_leaves_out(machine):
    settings = the_settings(machine)
    (settings / "service.json").write_text("a marker standing for the service's file\n")
    key, header = a_synthetic_key(), a_synthetic_key()
    (settings / "opencode.json").write_text(json.dumps({
        "provider": {"ollama-cloud": {"options": {"apiKey": key}}},
        "mcp": {"search": {"type": "remote", "url": "https://mcp.example/v1", "headers": {"x-search-key": header}}}}))
    line, *_ = image.what_is_said("opencode", laid_out(machine, a_reach(settings)))
    assert (f"the harness's own files read-only ({settings}, your settings in it as a copy made when this run "
            "started; its service file masked)") in line, line
    assert ("Your settings hold a key for the provider ollama-cloud as written text: it is not inside, "
            "and your own file is untouched.") in line, line
    assert ("Your settings hold values as written text in the headers or environment of one MCP server (search): "
            "those values are not inside, so a server that needs one of them may not work there.") in line
    for value in (key, header, "x-search-key"):
        assert value not in line, line


def test_no_copy_no_words_about_one(machine):
    settings = the_settings(machine)
    line, *_ = image.what_is_said("opencode", laid_out(machine, a_reach(settings)))
    assert "as a copy made when this run started" not in line, line
