"""The words of the image round (ROU-200, track W, 2026-10-31): the shipped skills say what `containment = "image"`
fences and what it does not. Words only; the recipes are `test_image_w_recipes.py`.

The founder's decisions they say, in his words (`docs/requirements.md`, "Founder answers, 2026-10-29", the
containers sitting, and "2026-10-30", the image experiment):

- 2026-10-29, 2 A: "the harness's own settings and code read-only, the same files the Mac fence grants today (so the
  delegate has the member's MCP servers and skills); no login file ever; an exported key as the pass, swapped by the
  proxy outside";
- 2026-10-29, 5 A: "One line of words: what a delegate does through an integration (an MCP server's own authority)
  is not fenced";
- 2026-10-30, 5 A: "the login store never; an MCP server that needs a login is said as unavailable inside, in the
  run's facts, and the delegate goes on";
- 2026-10-30, 7 A: "runtimes live in the recipe; the setup skill (ROU-202) says to name the ones the user's local
  servers need (Node and uv in the starter recipe); Routemark promises nothing about any MCP server";
- 2026-10-30, 9 A: "no figure about delegations from one sample each; the rig's measurements go beside the floor as
  what this Mac measured, with their commands";
- 2026-10-30, 2 A, for the OpenCode skill: the Kimi coding plan's proxy way "MEASURED and never trusted: the proxy
  counts the requests that reach it and the run states the count (zero said in plain words)", the version it was
  measured on "stated when another is found, never a stop".

Measured for the OpenCode skill's sandbox line (2026-10-31, this worktree's code, a login-free model, scratch homes):
OpenCode 2.1.3 on a sandboxed Mac project still ends at once with macOS's `network-bind` refusal beside it, its
`--standalone` server included, so "OpenCode 2.0 runs on open projects only" still holds on the Mac and the proxy
round's line moves only for the key.
"""
from __future__ import annotations

import pytest

from routemark import skills

SHIPPED = skills.packaged_dir()
RECIPES = SHIPPED / "recipes"
CORE = SHIPPED / "routemark" / "SKILL.md"
REFERENCE = SHIPPED / "routemark" / "REFERENCE.md"
RECOMMENDATIONS = SHIPPED / "routemark" / "RECOMMENDATIONS.md"
SETUP = SHIPPED / "routemark-setup" / "SKILL.md"
OPENCODE = SHIPPED / "routemark-opencode" / "SKILL.md"
OPENCODE_REPORT = SHIPPED / "routemark-opencode" / "REPORT.md"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(path, heading: str) -> str:
    text = path.read_text()
    assert "\n" + heading + "\n" in text, f"{path.parent.name}/{path.name} has no section {heading!r}"
    return _flat(text.split("\n" + heading + "\n", 1)[1].split("\n## ", 1)[0])


IMAGE_SECTION = "### 1b. What an image project fences, and what it does not"

# --- the core skill -------------------------------------------------------------------------------------------


def test_the_core_names_no_two_containments_as_if_they_were_all():
    text = _flat(CORE.read_text())
    assert ("Do routemark-setup's \"Add the project\" yourself; the containment and the checks are the user's: ask "
            "and wait, even if told to merge.") in text
    assert "open or sandboxed, and the checks" not in text
    assert ("- The delegate works in a private copy made from a commit, fenced unless the project is open: none of "
            "the user's uncommitted or ignored work is in it, and it never writes to the real repository.") in text


# --- REFERENCE.md: section 1, 1a and the new 1b ---------------------------------------------------------------


def test_reference_says_image_where_project_add_is_explained():
    text = _flat(REFERENCE.read_text().split("### 1a.", 1)[0])
    assert ("**Image**: the delegate and the checks run in containers from an image on a container runtime the "
            "user already has: one the user builds from one of Routemark's recipes, or one the project file names by "
            "digest, tag or id (section 1b). `project add` writes the file with an `[image]` table for the user to "
            "fill; once it names a recipe whose image is not built yet, the first `delegate` stops with the exact "
            "build command, filled in; read the user that line as it stands.") in text
    assert "`project add` prints what goes in" not in text
    assert "Each containment is honoured." in text and "Either containment is honoured." not in text


def test_reference_says_opencode_2_still_does_not_start_in_the_mac_sandbox_and_runs_in_an_image():
    section = _flat(REFERENCE.read_text().split("### 1a.", 1)[1].split("### 1b.", 1)[0])
    assert ("Measured again on 2.1.3 (2026-10-31): its `--standalone` server's bind was refused and the run did no "
            "work.") in section
    assert "On an image project OpenCode runs in a container, where it may listen (section 1b)." in section
    # The setup round's join (2026-11-02, track B's words, ROU-204): Ollama Cloud beside the Kimi coding plan.
    assert ("For the Kimi coding plan and Ollama Cloud on OpenCode, Routemark's proxy keeps the key outside the same "
            "way where `KIMI_API_KEY` or `OLLAMA_API_KEY` is exported (`routemark-opencode`); on a sandboxed project "
            "that reaches an OpenCode 1.x only, since 2.x does not start there.") in section


def test_reference_has_the_image_section_between_1a_and_2():
    text = REFERENCE.read_text()
    assert text.index("### 1a.") < text.index(IMAGE_SECTION) < text.index("## 2. Decide whether to delegate")


def test_the_image_section_says_what_goes_in_and_nothing_else():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("The image is one the user builds on this machine from one of Routemark's recipes, or, in its place, "
            "one the project file names by digest, tag or id, or a lead's floor names by digest.") in section
    assert ("Routemark installs no runtime and never builds or pulls an image. `project add --containment image` "
            "writes the project file and copies nothing: the recipe is text in the installed package, re-read at "
            "every run. The first `delegate` on a recipe whose image is not on the machine stops with the exact "
            "build command, naming the recipe's folder inside the installed package and the image's tag, which is "
            "Routemark's own (the recipe's name and the first twelve digits of its digest, so a changed recipe is a "
            "new image); the recipe's README beside it says what it holds.") in section
    assert "the folder it copied the recipe to" not in section
    assert ("with no runtime, or without the image, work is refused with the exact step (SAFE-3), and never moved "
            "to the Mac's sandbox in its place.") in section
    assert ("**What goes in, and nothing else**: the run's copy at `/work` and a private home, read-write; the "
            "harness's own files from this machine read-only (its settings; its model catalogue does not go in), its "
            "background "
            "service's file masked, and a login file under them masked too, and so is a key file its settings name "
            "for a provider wherever a mount would carry it in, where Routemark can read the settings file that "
            "names it; where the harness says how (OpenCode does), each settings file as a copy Routemark makes when "
            "the run starts, without a provider's key or an MCP server's header and environment values typed into "
            "it, one Routemark cannot read to its shape "
            "masked whole, and every other file at the top of the settings folder that the harness does not read "
            "masked too, its folders going in as they are; each `readable` folder read-only at its "
            "own path; the run's ask folder, read-write, Routemark's own, for the delegate's questions; the pass in "
            "the key's variable where Routemark's proxy carries the key; and the name the runtime gives this "
            "machine, so the delegate reaches the proxy. Nothing of the user's environment goes in, no `GIT_*` and "
            "no other key, and no login file ever. The container's own filesystem is the image's: writable for the "
            "run and thrown away with the container, the image itself unchanged. Every image run says what went "
            "in, in one line at its start.") in section
    assert "its code" not in section and "`project add` and every image run say" not in section


def test_the_image_section_says_linux_dockers_root_owned_files_and_that_it_ships_for_macos_runtimes():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("On a Linux machine's own Docker they land as root's, and the user cannot remove a folder the delegate "
            "made there (measured 2026-10-31); Docker Desktop and OrbStack are not measured yet. So the image "
            "containment ships for macOS runtimes; running as the user's own id inside (`--user UID:GID`) is "
            "measured on a real Linux Docker in a later round before it is built.") in section


def test_the_image_section_says_the_harness_is_still_needed_on_this_machine():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("- **The harness is still needed on this machine.** Where its settings are, and whether "
            "OpenCode takes `--standalone`, are asked of the harness installed here, not of the one in the image; the "
            "version a run records is the one inside the image.") in section


def test_the_image_floors_words_say_the_first_delegation_stops_with_the_build_command():
    text = _flat(REFERENCE.read_text())
    assert ("without one the project's own `[image]` table names the image, and where a recipe's image is not built "
            "yet the first delegation stops with the exact build command.") in text
    assert "without one the image is built from a recipe as `project add` says" not in text


@pytest.mark.parametrize("name", ("node", "python", "python-node"))
def test_each_readme_says_the_first_delegation_stops_with_the_build_command_and_nothing_is_copied(name):
    readme = _flat((RECIPES / name / "README.md").read_text())
    assert "the folder it copied this recipe to" not in readme and "prints the command filled in when" not in readme
    assert (f"Routemark never builds or pulls an image. On a project whose `routemark.toml` says `containment = "
            f"\"image\"` and names this recipe under `[image]` (`recipe = \"{name}\"`), the first `routemark "
            "delegate` stops with the exact command, filled in. Its TAG is Routemark's own, the recipe's name and "
            "the first twelve digits of its digest, and its FOLDER is this recipe's folder inside the installed "
            "package, which Routemark reads at every run and never copies.") in readme
    assert ("Build it with the command as that stop prints it: an image under a tag of your own is found only when "
            "the project file names it (`name = \"TAG\"` under `[image]`).") in readme


def test_the_image_section_says_the_login_never_goes_in_and_a_key_in_the_settings_is_left_out_of_the_copy():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("- **The login never goes in.** A provider or a plan that needs one is unavailable to the delegate;"
            ) in section
    assert ("A key file the harness's settings name for a provider (`{file:PATH}`) stays on this machine where "
            "Routemark can read the settings file that names it (JSON, comments allowed): it is masked inside, at "
            "every place a mount would carry it in. A key written into the settings themselves (a provider's key "
            "typed as text, a value in an MCP server's headers or environment) is left out of the copy of the "
            "settings that goes in, and the user's own file is untouched. Routemark looks nowhere else: a key in a "
            "provider's `options.headers`, in an MCP server's `url` or `command`, or in a file in a sub-folder of "
            "the settings folder that the settings do not name for a provider's key goes in as it is. The run's "
            "first line says each: a key file masked, a provider's key left out, in one sentence the MCP servers "
            "whose headers or environment hold values written as text (by name, never a value), a settings file "
            "Routemark could not read or copy, which reads as empty inside, and, by name, the other files at the "
            "top of the settings folder that read as empty.") in section
    assert "so that provider has no key inside unless the proxy carries it" not in section
    assert "goes in with them, where the delegate can read it" not in section
    assert "in which nothing was masked" not in section


def test_the_image_section_carries_his_one_line_on_integrations():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("- **The internet is open**, as on a sandboxed project, and what a delegate does through an "
            "integration, an MCP server's own authority, is not fenced.") in section


def test_the_image_section_says_mcp_servers_travel_and_logins_do_not_and_promises_nothing():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("one that needs a login said so in the harness's own log and the run went on without it; a local server "
            "ran only where its runtime was in the image (`npx` with Node, `uvx` with uv).") in section
    assert ("At the run's end Routemark says which of the user's servers the harness's own log says connected and "
            "which did not, by name.") in section
    assert "Routemark promises nothing about any MCP server and installs nothing." in section


def test_the_image_section_says_a_check_that_needs_a_service_does_not_pass_inside():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("- **A check that needs a service beside it does not pass inside**: a database the check starts with "
            "`docker` on the user's machine is not there in the container. It fails with the words any failed "
            "check has, and the merge carries it as any other (`--accept-check`).") in section


def test_the_image_section_says_readable_is_read_only_and_a_mac_program_does_not_run():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert ("`readable` brings a folder in to READ: a program built for macOS does not run in the container, so a "
            "tool the work needs belongs in the recipe.") in section


def test_the_image_section_says_an_unshared_folder_mounts_empty_and_what_the_check_does():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert "- **A folder the runtime does not share is EMPTY inside, with no error.**" in section
    assert ("So the check before work reads a file of the copy inside and compares it with the outside, and when it "
            "is not visible the stop names the runtime's shared folders and its own command to change them."
            ) in section


def test_the_image_section_says_root_inside_as_measured_on_colima_only():
    section = _section(REFERENCE, IMAGE_SECTION)
    # The setup round's join (2026-11-03, TRIAGE C1 applied to the reference too): a user's own image runs as its
    # Dockerfile's user; `image.py` passes no `--user`.
    assert ("- **The delegate runs as root inside a container from Routemark's recipes**; an image of your own runs "
            "as the user its Dockerfile sets. Root is root in the runtime's own machine, never on the Mac. On colima "
            "its files landed in the copy as the user's own. On a Linux machine's own Docker they land "
            "as root's, and the user cannot remove a folder the delegate made there (measured 2026-10-31); Docker "
            "Desktop and OrbStack are not measured yet.") in section


def test_the_measurements_beside_the_floor_are_this_macs_with_their_commands_and_no_figure_about_delegations():
    section = _section(REFERENCE, IMAGE_SECTION)
    assert "#### What this Mac measured, beside the floor" in REFERENCE.read_text()
    assert ("not a promise, not a limit, and nothing about what a delegation costs or how long one takes.") in section
    assert ("`docker build --no-cache -t \"TAG\" \"FOLDER\"` took 38 s for python-node, 33 s for python, 29 s for "
            "node.") in section
    assert "`docker run --rm \"TAG\" true`" in section
    assert "`docker run --rm -v \"COPY:/work\" -w /work \"TAG\" sh -c \"CHECK\"`" in section
    for unsaid in ("7 min", "minutes for the run", "faster", "slower", "cheaper"):
        assert unsaid not in section, unsaid
    assert "<" not in section.split("#### What this Mac measured", 1)[1]


def test_reference_says_three_floors_and_the_image_one():
    text = _flat(REFERENCE.read_text().split("### The team's floors", 1)[1].split("\n## ", 1)[0])
    assert "There are three." in text and "There are two." not in text
    assert ("- **An image delegate.** On a project whose file says another containment, `delegate` runs the "
            "delegate, and the run's checks, in a container from the project's image anyway, and says why.") in text
    assert "never runs under the Mac's sandbox in its place." in text


def test_reference_says_what_runs_in_an_image_among_what_is_not_here_yet():
    text = _flat(REFERENCE.read_text().split("## What is not here yet", 1)[1].split("\n## ", 1)[0])
    assert ("On an image project OpenCode runs in a container from the project's image, built from a recipe or "
            "named by digest, tag or id (section 1b); the shipped recipes hold OpenCode alone. A delegation to a "
            "harness the project's image does not hold stops before anything starts, naming the image and the two "
            "ways on, and `routemark discover --project` marks such a harness \"not in this project's image\".") in text
    assert "Pi and Prime inside an image are not measured yet" not in text


def test_recommendations_say_the_harness_in_an_image_is_the_recipes():
    text = _flat(RECOMMENDATIONS.read_text())
    assert ("On an image project the harness is the one in the image, at the version its recipe pins where it is "
            "built from one of Routemark's recipes (they hold OpenCode 2.2.5; its proxy way for the Kimi coding plan was "
            "measured on 2.1.3, and a run says both versions), or whatever an image named by digest, tag or id holds; the run records "
            "the version inside.") in text


# --- the setup skill -------------------------------------------------------------------------------------------


def test_setup_says_the_third_containment_and_where_it_is_explained():
    text = _flat(SETUP.read_text())
    assert ("Containment is the one that is a real choice here: `open`, `sandboxed` or `image`, each honoured, and "
            "the loop skill's REFERENCE.md says what sandboxed buys and what it does not (section 1a), and the same "
            "of image (section 1b).") in text
    assert "(with `--containment sandboxed` or `--containment image` before `--yes` if that is what they chose)" in text


def test_setup_says_the_build_is_the_users_yes_and_routemark_builds_nothing():
    text = _flat(SETUP.read_text())
    assert ("On an image project `project add` writes the file with an `[image]` table for the user to choose what "
            "goes in it: a recipe Routemark ships, or an image of their own by digest, tag or id. It copies nothing: "
            "the recipe is text in the installed package, re-read at every run. Once a recipe is named, the first "
            "`delegate` stops with the exact command that builds its image, filled in, under Routemark's own tag; "
            "Routemark builds and installs nothing. Building it downloads the recipe's tools: say so, as for any "
            "install, and run it only on the user's yes.") in text
    assert "`project add` also prints the command" not in text


def test_setup_says_try_on_an_image_project_runs_on_this_machine():
    text = _flat(SETUP.read_text())
    assert ("On an image project `routemark try --project` tries the harness on this machine, in a private home, "
            "not in a container of the image.") in text


def test_setup_says_the_one_sentence_on_local_mcp_servers_runtimes():
    """7 A, and nothing else of ROU-202 (the setup skill's own row is not this round)."""
    text = _flat(SETUP.read_text())
    assert ("On an image project the user's local MCP servers run inside only if their runtimes are in the recipe: "
            "ask which local servers they use and name the runtimes those need (python-node holds Node and uv, for "
            "`npx` and `uvx`); a missing one goes in the user's own copy of the recipe, and Routemark promises "
            "nothing about any server.") in text
    assert text.count("local MCP servers run inside only if") == 1


def test_every_list_of_containments_in_the_skills_names_the_third():
    setup, reference = _flat(SETUP.read_text()), _flat(REFERENCE.read_text())
    assert "whether the project is open, sandboxed or image (step 3)" in setup
    assert "a request to run the loop does not say open, sandboxed or image" in setup
    assert "whether the attempt whose result merged was started open, sandboxed or image." in reference


def test_setup_says_checks_run_in_a_fresh_container_on_an_image_project():
    text = _flat(SETUP.read_text())
    assert ("On an image project it runs each check in a fresh container of the project's image, where a judgement "
            "will; a check that needs a service beside it, a database say, fails there as it will at every "
            "judgement.") in text


# --- the OpenCode skill and its report -------------------------------------------------------------------------


def test_the_opencode_skill_moves_the_proxy_rounds_line_for_the_kimi_coding_plan():
    section = _section(OPENCODE, "## Inside a sandbox")
    assert "serves Pi and Prime only" not in section
    # Ollama Cloud beside the Kimi coding plan: the setup round's track B (ROU-204).
    assert ("Routemark's proxy keeps an exported key outside the fence for the Kimi coding plan and Ollama Cloud on "
            "OpenCode (`KIMI_API_KEY`, `OLLAMA_API_KEY`, \"Inside an image\" below), as it does for OpenRouter, "
            "Anthropic and OpenAI on Pi and Prime; any other provider's key is given to a sandboxed OpenCode delegate "
            "itself, where it can read it.") in section


def test_the_opencode_skill_says_2_1_3_still_does_not_start_in_the_mac_sandbox():
    section = _section(OPENCODE, "## Inside a sandbox")
    # The setup round's join (2026-11-02, track C's words): the image named beside the sandbox.
    assert ("**Pi and Prime are the harnesses that run on sandboxed projects. OpenCode 2.0 runs on open projects "
            "and, in a container, on image projects; on a sandboxed project it does not, until OpenCode offers a "
            "way to run without a listener**") in section
    assert ("Measured again on 2.1.3 (2026-10-31, a login-free model): with `--standalone` its server's bind was "
            "refused and the run did no work.") in section
    assert ("or ask whether the project should be open or an image project, where OpenCode runs in a container "
            "(\"Inside an image\", below), which is theirs to decide.") in section


def test_the_opencode_skill_says_an_image_named_instead_of_a_recipe_holds_its_own_opencode():
    section = _section(OPENCODE, "## Inside an image")
    assert ("On an image project OpenCode runs in a container from the project's image, the one the recipe pins "
            "(2.2.5 in Routemark's recipes), or whatever an image named by digest, tag or id holds instead, not the "
            "one on this machine.") in section


def test_the_opencode_skill_has_an_image_section_after_the_sandbox_one():
    text = OPENCODE.read_text()
    assert text.index("\n## Inside a sandbox\n") < text.index("\n## Inside an image\n") < text.index(
        "\n## Read progress, result and usage\n")


def test_the_image_section_says_the_kimi_coding_plans_proxy_way_and_its_measured_version():
    section = _section(OPENCODE, "## Inside an image")
    assert ("**The Kimi coding plan goes through Routemark's proxy.** With `KIMI_API_KEY` exported in the shell the "
            "user starts their Controller from, a delegate on the plan's models (provider `kimi-code-plan-global`) "
            "is given a pass in that variable, made for the run, which works nowhere else;") in section
    assert ("Measured on OpenCode 2.1.3 (2026-10-30): the requests went from the container through the proxy to "
            "Kimi and back for a whole task, and the pass was in no event of the stream.") in section
    assert ("At the run's end Routemark says both versions, side by side, on every run that used the proxy way: "
            "\"The proxy way for opencode was measured on 2.1.3; this run's harness is opencode v2.1.3.\" On an "
            "image project the second is the OpenCode inside the image, asked of it before the run starts; where it "
            "did not say, the line says so. Routemark runs it on any version: the key is never inside, so a change "
            "in the harness can only fail loudly, as the provider's refusal of the pass, never leak the key."
            ) in section
    assert ("Whether to start it with `--standalone`, and where its settings are, are still asked of "
            "the OpenCode on this machine, so an image project needs OpenCode installed here as well.") in section


def test_the_image_section_says_what_no_request_reaching_the_proxy_leaves_the_controller_to_name():
    section = _section(OPENCODE, "## Inside an image")
    assert ("**\"No request reached the proxy\" is a fact, not a cause.** At the run's end Routemark says how many "
            "requests reached the proxy and went on to the provider; zero is said in plain words and Routemark "
            "names no cause for it.") in section
    assert ("You name it from the run's other facts, and say it to the user: no work done and an error on "
            "standard error point at the start; work done with no request through the proxy means the harness "
            "reached a model some other way, a login-free one or a key in a part of its settings the copy keeps as "
            "it is (a provider's `options.headers`, say).") in section
    assert "which is inside with them" not in section


def test_the_image_section_says_other_providers_have_no_key_inside():
    section = _section(OPENCODE, "## Inside an image")
    assert ("Every other provider is as on a sandboxed project, but with nothing of the user's environment inside: "
            "a provider Routemark has no proxy way for has none of the user's exported keys in the container. "
            "A key file OpenCode's settings name for it is masked inside and stays on this machine where Routemark "
            "can read the settings file that names it; a key typed into the settings themselves is left out of the "
            "copy that goes in, and the user's own file is untouched. The run's first line says each, and names a "
            "settings file Routemark could not read, which reads as empty inside. Without a key inside, its model "
            "fails as not logged in. A login-free model needs none."
            ) in section


def test_the_image_section_tells_the_controller_never_to_write_a_key_into_the_settings():
    """The founder's K1 of 2026-11-10: the Controller asks; it does not decide for the user."""
    section = _section(OPENCODE, "## Inside an image")
    assert ("On a sandboxed or image project never write a key, or a `{file:}` path to one, into OpenCode's settings: "
            "where Routemark's proxy carries the provider (below), the way is its variable, exported by the user in "
            "the shell they start you from; for any other provider, tell the user it cannot be reached from inside "
            "and ask what they want to do, since that choice is theirs.") in section


def test_the_image_section_says_the_mcp_servers_and_the_login_store():
    section = _section(OPENCODE, "## Inside an image")
    assert ("OpenCode's own logins never go in: its database of them stays in its data directory, which is not "
            "mounted.") in section
    assert ("a remote server with an OAuth login said \"requires a login\" in OpenCode's own log and the run went "
            "on; a local one ran only where its runtime was in the image.") in section
    assert ("A value written as text in a server's headers or environment is left out of the copy: measured with "
            "stand-ins on 2.1.3 and 2.2.5, a remote server that needed one was refused, a local one exited or started "
            "with nothing in its variable, and the run went on. The run's first line names, in one sentence, the "
            "servers whose headers or environment hold values written as text, and never a value.") in section
    assert "Nothing masks them." not in section and "is inside with them" not in section


def test_the_image_section_says_the_settings_go_in_as_a_copy_and_the_rest_of_the_folder_as_empty():
    """The founder's "C: keep them out" of 2026-11-13, "B: mask the rest" and "B: mask it whole" of 2026-11-14."""
    section = _section(OPENCODE, "## Inside an image")
    assert ("Each settings file goes in as a copy Routemark makes when the run starts, with every value written into "
            "it as text in a provider's `apiKey` or an MCP server's `headers` or `environment` left out; the user's "
            "own file is never written. A settings file Routemark cannot read to its shape, or cannot copy, reads as "
            "empty inside. Every other file at the top of the settings directory, all but the settings files and "
            "`AGENTS.md`, reads as empty inside (a backup of the settings, say); its folders go in as they are. The "
            "run's first line says each file that reads as empty, by name.") in section


def test_the_opencode_report_records_the_image_runs_and_the_sandbox_bind():
    text = _flat(OPENCODE_REPORT.read_text())
    assert "### Found by a real run inside an image, 2026-10-30 (2.1.3 on colima, the user's plan through the proxy)" in (
        OPENCODE_REPORT.read_text())
    assert "### Found by a real run, 2026-10-31 (2.1.3 in the Mac sandbox, a free model, not the user's plan)" in (
        OPENCODE_REPORT.read_text())
    assert ("A bind mount from a folder the runtime does not share is an EMPTY folder inside, with no error:") in text
    assert "`network-bind local:*:0`" in text
